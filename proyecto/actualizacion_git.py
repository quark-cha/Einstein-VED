"""Actualización Git autorizada desde publica.py. Víctor Estrada Díaz.
https://estradad.es/licencia.php — Código HL3 y condiciones éticas del autor.
No ejecuta nada al importar. Conserva exclusiones, historial y cambios remotos.
"""
from pathlib import Path
import importlib.util,subprocess,re

def cargar(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

def comprobar_destino(root, gestor, policy):
    url=gestor.remote(root)
    repo=re.fullmatch(r'(?:https://github\.com/|git@github\.com:)([^/]+/[^/]+?)(?:\.git)?',url)
    if not repo:raise gestor.ErrorSeguro('Destino GitHub no reconocido.')
    repo=repo.group(1)
    data=policy.leer_acuerdos(root)
    restricted=any('github_publico' in rule['canales'] or 'github_privado' in rule['canales'] for rule in data.get('restricciones',[]))
    if restricted:
        allowed=data.get('github_privado_permitido')
        if not allowed or allowed.casefold()!=repo.casefold():
            raise gestor.ErrorSeguro('Acuerdo pendiente: destino GitHub no autorizado en publica.py.')
        result=subprocess.run(['gh','api','repos/'+repo,'--jq','.private'],capture_output=True,timeout=30)
        if result.returncode or result.stdout.strip()!=b'true':
            raise gestor.ErrorSeguro('No se pudo confirmar que el repositorio autorizado sigue siendo privado. No se envía.')
    return repo,'github_privado' if restricted else 'github_publico'

def actualizar(root, gestor):
    root=gestor.check_root(root)
    policy=cargar(root/'proyecto/acuerdos_publicacion.py','acuerdos_cierre_git')
    security=cargar(root/'proyecto/seguridad_git.py','seguridad_cierre_git')
    _,channel=comprobar_destino(root,gestor,policy)
    gestor.reject_staged(root)
    def blocked(name):
        return gestor.forbidden(name) or security.excluded(name,root.name) or policy.motivo_acuerdo(root/name,channel) or (channel == 'github_publico' and policy.motivo_restriccion_publica(root/name))
    staged=gestor.paths(root,'diff','--cached','--name-only','--diff-filter=ACMR','-z')
    if any(blocked(name) for name in staged):
        raise gestor.ErrorSeguro('El índice contiene rutas excluidas o sujetas a acuerdo. Se conserva para revisión.')
    candidates=[]
    for name in sorted(set(gestor.paths(root,'ls-files','--cached','--others','--exclude-standard','-z'))):
        path=root/name
        if blocked(name):continue
        if path.is_symlink() or any((parent/'.git').exists() for parent in path.parents if parent!=root and parent.is_relative_to(root)):
            continue
        if path.is_dir():continue
        if path.exists() and path.stat().st_size>50*1024*1024:continue
        candidates.append(name)
    # Consultar primero; nunca modificar el árbol de trabajo con pull ni forzar push.
    gestor.git(root,'fetch','--no-tags','origin')
    branch=gestor.decode(gestor.git(root,'branch','--show-current'))
    if not branch:raise gestor.ErrorSeguro('No hay rama activa.')
    ref='refs/remotes/origin/'+branch
    remote_exists=gestor.git(root,'rev-parse','--verify',ref,check=False).returncode==0
    has_head=gestor.git(root,'rev-parse','--verify','HEAD',check=False).returncode==0
    if remote_exists and (not has_head or gestor.git(root,'merge-base','--is-ancestor',ref,'HEAD',check=False).returncode):
        raise gestor.ErrorSeguro('Hay cambios remotos sin integrar. No se fuerza la subida ni se sustituyen archivos.')
    for start in range(0,len(candidates),100):
        gestor.git(root,'add','-A','--',*candidates[start:start+100])
    report=security.audit(root,'indice')
    if report['hallazgos']:raise gestor.ErrorSeguro('La revisión del índice detectó material excluido o sensible. No se crea commit ni se envía.')
    if gestor.paths(root,'diff','--cached','--name-only','-z'):
        gestor.git(root,'commit','-m','Actualización tras publica.py')
    if gestor.git(root,'rev-parse','--verify','HEAD',check=False).returncode:
        print('Git: sin archivos publicables; no hay commit que enviar.');return
    revisions=[ref+'..HEAD'] if remote_exists else ['HEAD']
    commits=gestor.decode(gestor.git(root,'rev-list',*revisions)).splitlines()
    for commit in commits:
        if any(blocked(name) for name in gestor.paths(root,'ls-tree','-r','--name-only','-z',commit)):
            raise gestor.ErrorSeguro('El historial pendiente contiene rutas excluidas o sujetas a acuerdo. No se envía.')
    if not commits:print('Git: repositorio ya actualizado.');return
    local_oid=gestor.decode(gestor.git(root,'rev-parse','HEAD'))
    remote_oid=gestor.decode(gestor.git(root,'rev-parse',ref)) if remote_exists else '0'*40
    report=security.audit(root,'envio',f'refs/heads/{branch} {local_oid} refs/heads/{branch} {remote_oid}\n')
    if report['hallazgos']:raise gestor.ErrorSeguro('El historial pendiente contiene material excluido o sensible. No se envía.')
    comprobar_destino(root,gestor,policy)
    gestor.git(root,'push','--set-upstream','origin',f'HEAD:refs/heads/{branch}')
    print('Git actualizado y subida aceptada por GitHub.')
