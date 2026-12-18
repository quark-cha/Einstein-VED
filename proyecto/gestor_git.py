"""Gestor Git local de Víctor Estrada Díaz. https://estradad.es/licencia.php
Código HL3 y condiciones éticas del autor. Actualización automática solo mediante --actualizar, tras publica.py.
"""
from pathlib import Path, PurePosixPath
import os, re, subprocess, sys, json, importlib.util

VERSION = '2026-12-17.1'
DENIED_DIRS = {'privado','privada','private','correos','conversaciones','credenciales',
              'secrets','respaldos','backups','bck','tmp','temp','logs','__pycache__',
              'venv','env','mi_entorno_virtual','node_modules','ejecuciones','src-ved','desarrollo'}
DENIED_SUFFIXES = {'.zip','.7z','.rar','.key','.pem','.pfx','.p12','.log','.tmp','.bak','.pyc','.pyo'}

class ErrorSeguro(RuntimeError): pass

def git(root, *args, check=True):
    env = os.environ.copy()
    for k in list(env):
        if k.startswith('GIT_') and k not in {'GIT_EXEC_PATH'}: env.pop(k)
    env['GIT_OPTIONAL_LOCKS']='0'
    env['GIT_TERMINAL_PROMPT']='0'
    r=subprocess.run(['git','--literal-pathspecs','-C',str(root),*args],
                     capture_output=True,env=env)
    if check and r.returncode:
        raise ErrorSeguro(r.stderr.decode('utf-8','replace').strip() or
                          r.stdout.decode('utf-8','replace').strip() or 'Git rechazó la operación.')
    return r

def decode(r): return r.stdout.decode('utf-8','replace').strip()

def check_root(root):
    root=Path(root).resolve()
    if not (root/'.git').exists():
        raise ErrorSeguro('Este proyecto no tiene Git propio. No se utilizará el de una carpeta superior. Usa «Crear Git local».')
    top=Path(decode(git(root,'rev-parse','--show-toplevel'))).resolve()
    if top != root: raise ErrorSeguro(f'Raíz incorrecta: {top}. Se esperaba {root}. Operación bloqueada.')
    if root.name.casefold() in {'desarrollo','src-ved','proyecto','proyectos'}:
        raise ErrorSeguro('No se permite gestionar la carpeta que contiene todos los proyectos.')
    return root

def forbidden(path):
    p=PurePosixPath(path.replace('\\','/'))
    parts=[x.casefold() for x in p.parts]
    if p.is_absolute() or '..' in parts: return True
    if any(x in DENIED_DIRS or x.startswith('.git_archivo') or x == '.git' or
           (x.startswith('.') and x not in {'.gitignore','.gitattributes','.github','.gitmodules','.gitkeep'})
           for x in parts): return True
    name=p.name.casefold()
    if p.suffix.casefold() in DENIED_SUFFIXES or '.bak_' in name or name.endswith('~'): return True
    if any(s in name for s in ('credentials','credenciales','secret','token','password','contraseña')): return True
    if p.suffix.casefold() in {'.md','.txt','.json','.jsonl','.eml','.msg'} and any(x in name for x in ('conversacion','correo')): return True
    if name.endswith('linkedin.md') or name.endswith('linkedin.pdf'): return True
    return False

def paths(root,*args):
    return [s.decode('utf-8','surrogateescape') for s in git(root,*args).stdout.split(b'\0') if s]

def reject_staged(root):
    bad=[p for p in paths(root,'diff','--cached','--name-only','--diff-filter=ACMR','-z') if forbidden(p)]
    if bad: raise ErrorSeguro('Hay archivos privados o excluidos ya preparados. No se cambia su selección: '+', '.join(bad[:8]))
    for p in paths(root,'diff','--cached','--name-only','--diff-filter=ACMR','-z'):
        q=root/p
        if q.is_symlink(): raise ErrorSeguro('Enlace simbólico pendiente de revisión: '+p)

def init_local(root):
    root=Path(root).resolve()
    if (root/'.git').exists(): return check_root(root)
    if root.name.casefold() in {'desarrollo','src-ved','proyecto','proyectos'}:
        raise ErrorSeguro('Selecciona un proyecto individual.')
    # git init con ruta explícita nunca utiliza el índice del padre.
    git(root,'init','--initial-branch=main',str(root))
    return check_root(root)

def status(root):
    root=check_root(root)
    print('Proyecto:',root.name,'\nCarpeta:',root)
    print(decode(git(root,'status','--short','--branch','--untracked-files=no')))
    remotes=decode(git(root,'remote','-v'))
    print(remotes or 'Sin conexión remota. Tener Git local no crea un repositorio en GitHub.')

def commit_local(root):
    root=check_root(root)
    reject_staged(root)
    raw=paths(root,'ls-files','--cached','--others','--exclude-standard','-z')
    candidates=[]; blocked=[]; nested=[]
    checker=root/'proyecto/seguridad_git.py'
    security=None
    if checker.exists():
        spec=importlib.util.spec_from_file_location('seguridad_git_local',checker)
        security=importlib.util.module_from_spec(spec);spec.loader.exec_module(security)
    for p in sorted(set(raw)):
        q=root/p
        if forbidden(p) or (security and security.excluded(p,root.name)): blocked.append(p); continue
        if (q.is_dir() and (q/'.git').exists()) or any((parent/'.git').exists() for parent in q.parents if parent!=root and parent.is_relative_to(root)):
            nested.append(p); continue
        if q.is_symlink(): blocked.append(p); continue
        if q.is_file() and q.stat().st_size>50*1024*1024: blocked.append(p); continue
        candidates.append(p)
    print(f'Archivos candidatos: {len(candidates)}. Excluidos: {len(blocked)}. Repositorios anidados: {len(nested)}.')
    print('Se conservará cualquier selección previa permitida. No se subirá nada.')
    if input('Escribe PREPARAR para revisar los cambios: ').strip()!='PREPARAR': return
    for start in range(0,len(candidates),100):
        git(root,'add','-A','--',*candidates[start:start+100])
    reject_staged(root)
    print(decode(git(root,'diff','--cached','--stat')))
    if not paths(root,'diff','--cached','--name-only','-z'):
        print('No hay cambios preparados.'); return
    if input('Escribe COMMIT para guardar SOLO en este ordenador: ').strip()!='COMMIT':
        print('No se creó commit. La selección queda disponible para revisión.'); return
    message=input('Descripción del cambio: ').strip() or 'Actualización local'
    print(decode(git(root,'commit','-m',message)))
    print('Commit local creado. No se ha enviado nada.')

def validate_remote(root,url):
    # Únicamente repositorios de la cuenta del autor. Sin credenciales en URL.
    m=re.fullmatch(r'(?:https://github\.com/|git@github\.com:)quark-cha/([A-Za-z0-9_.-]+?)(?:\.git)?',url)
    if not m: raise ErrorSeguro('Usa una URL de repositorio de quark-cha en GitHub, sin contraseñas ni tokens.')
    expected={'orvayu':'orbayu'}.get(root.name.casefold(),root.name.casefold())
    if m.group(1).casefold()!=expected: raise ErrorSeguro('El nombre remoto no corresponde al proyecto actual.')
    return url

def remote(root):
    check_root(root)
    url=decode(git(root,'remote','get-url','--push','origin'))
    validate_remote(root,url)
    pushes=decode(git(root,'config','--get-all','remote.origin.pushurl',check=False)).splitlines()
    if len(pushes)>1: raise ErrorSeguro('Hay varios destinos de subida. Revisarlos antes de continuar.')
    # Las reglas de reescritura pueden cambiar un destino aparentemente correcto.
    rewrite=git(root,'config','--get-regexp',r'^url\..*\.(insteadof|pushinsteadof)$',check=False)
    if rewrite.returncode==0: raise ErrorSeguro('Hay reglas de reescritura de URLs. Revisarlas antes de enviar.')
    return url

def configure(root):
    root=check_root(root)
    name={'orvayu':'orbayu'}.get(root.name.casefold(),root.name)
    url=input(f'URL GitHub [https://github.com/quark-cha/{name}.git]: ').strip() or f'https://github.com/quark-cha/{name}.git'
    validate_remote(root,url)
    existing=git(root,'remote','get-url','origin',check=False)
    if existing.returncode==0 and decode(existing)!=url:
        raise ErrorSeguro('Ya existe otro origin. Se conserva; requiere revisión explícita para cambiarlo.')
    if existing.returncode!=0: git(root,'remote','add','origin',url)
    print('Conexión local configurada. No se ha creado ni publicado ningún repositorio en GitHub.')

def fetch(root):
    print('Consulta de:',remote(root))
    git(root,'fetch','--no-tags','origin')
    print('Consulta completada. Los archivos de trabajo no se han sustituido.')

def push(root):
    root=check_root(root); url=remote(root)
    spec=importlib.util.spec_from_file_location('acuerdos_envio_manual', root/'proyecto/actualizacion_git.py')
    agreements=importlib.util.module_from_spec(spec);spec.loader.exec_module(agreements)
    policy=agreements.cargar(root/'proyecto/acuerdos_publicacion.py', 'politica_envio_manual')
    _, channel=agreements.comprobar_destino(root, sys.modules[__name__], policy)
    reject_staged(root)
    branch=decode(git(root,'branch','--show-current'))
    if not branch: raise ErrorSeguro('No hay una rama activa.')
    git(root,'rev-parse','--verify','HEAD')
    print('Se consultará GitHub antes de preparar la subida:',url)
    git(root,'fetch','--no-tags','origin')
    ref='refs/remotes/origin/'+branch
    exists=git(root,'rev-parse','--verify',ref,check=False).returncode==0
    if exists and git(root,'merge-base','--is-ancestor',ref,'HEAD',check=False).returncode:
        raise ErrorSeguro('GitHub contiene cambios no integrados. Se bloquea la subida; no se fuerza ni reemplaza nada.')
    revisions=[ref+'..HEAD'] if exists else ['HEAD']
    commits=decode(git(root,'rev-list',*revisions)).splitlines()
    # Examinar todos los árboles que se enviarían, no solo el último estado.
    for c in commits:
        bad=[p for p in paths(root,'ls-tree','-r','--name-only','-z',c) if forbidden(p) or policy.motivo_acuerdo(root/p, channel) or (channel == 'github_publico' and policy.motivo_restriccion_publica(root/p))]
        if bad: raise ErrorSeguro('El historial pendiente contiene material excluido: '+', '.join(bad[:5])+'. No se envía.')
    if not commits: print('No hay commits nuevos para enviar.'); return
    print(f'Destino: {url}\nRama: {branch}\nCommits pendientes: {len(commits)}')
    print(decode(git(root,'log','--oneline',*revisions)))
    if input(f'Escribe SUBIR {root.name} para autorizar este envío: ').strip()!=f'SUBIR {root.name}': return
    result=git(root,'push','--set-upstream','origin',f'HEAD:refs/heads/{branch}')
    print(result.stderr.decode('utf-8','replace'))
    print('Subida completada y aceptada por GitHub.')

def main(root=None,argv=None):
    root=Path(root or Path(__file__).resolve().parent.parent)
    args=list(sys.argv[1:] if argv is None else argv)
    if args == ['--actualizar']:
        spec=importlib.util.spec_from_file_location('actualizacion_git_autorizada', root/'proyecto/actualizacion_git.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        module.actualizar(root, sys.modules[__name__]);return 0
    if args:
        if args==['--comprobar']:
            status(root); return 0
        if args==['--version']: print(VERSION); return 0
        raise ErrorSeguro('Solo se admiten --comprobar y --version fuera del menú.')
    actions={'1':status,'2':init_local,'3':commit_local,'4':configure,'5':fetch,'6':push}
    while True:
        print(f'\nGESTOR GIT — {root.name} — {VERSION}\n{root}')
        print('1 Estado\n2 Crear Git local\n3 Revisar y guardar cambios locales\n4 Configurar conexión GitHub\n5 Consultar GitHub\n6 Subir con revisión y autorización\n0 Salir')
        op=input('Opción: ').strip()
        if op=='0': return 0
        if op not in actions: continue
        try:
            if op=='2' and input(f'Escribe CREAR {root.name} para crear Git solo en esta carpeta: ').strip()!=f'CREAR {root.name}': continue
            actions[op](root)
        except ErrorSeguro as exc: print('OPERACIÓN DETENIDA:',exc)
        except OSError as exc: print('OPERACIÓN DETENIDA:',exc)
        input('Pulsa Enter para continuar...')

if __name__=='__main__':
    try: sys.exit(main())
    except (ErrorSeguro,OSError) as exc: print('OPERACIÓN DETENIDA:',exc); sys.exit(1)
    except (KeyboardInterrupt,EOFError): print('\nCancelado.'); sys.exit(1)
