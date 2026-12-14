"""Revisión local de rutas y credenciales. Víctor Estrada Díaz.
https://estradad.es/licencia.php — Código HL3 y condiciones éticas del autor.
No imprime valores sensibles y no utiliza servicios externos.
"""
from pathlib import Path, PurePosixPath
import subprocess,re,json,sys,os,hashlib

DIRECTORIOS={'privado','privada','private','correos','conversaciones','credenciales','secrets',
 'respaldos','backups','bck','tmp','temp','logs','__pycache__','venv','env','mi_entorno_virtual',
 'node_modules','ejecuciones','src-ved','desarrollo','docxs','odts','htmls','pdfs','output','outputs'}
EXTRAS_UNIHOLOG={'amazon','kdp','novela','academico','google_academico','articulos','preprints','zenodo'}
EXTENSIONES={'.zip','.7z','.rar','.key','.pem','.pfx','.p12','.log','.tmp','.bak','.pyc','.pyo','.db','.sqlite','.sqlite3','.env','.conf','.keystore','.jks','.olean','.ilean'}
PATRONES=[
 ('token_GitHub',re.compile(rb'\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b')),
 ('clave_AWS',re.compile(rb'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b')),
 ('clave_API',re.compile(rb'\bsk-[A-Za-z0-9_-]{20,}\b')),
 ('clave_privada',re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----')),
 ('credenciales_en_URL',re.compile(rb'\b(?:https?|ftps?|sftp)://[^\s/:@]{2,}:[^\s/@]{3,}@')),
]
LITERAL=re.compile(r'''(?im)^[ \t]*(?:export[ \t]+|set[ \t]+)?["']?\$?([A-Za-z_][\w.-]{0,80})["']?[ \t]*[:=][ \t]*(["'])([^\r\n]{0,4096}?)\2''')
PLAIN=re.compile(r'(?im)^[ \t]*(?:export[ \t]+|set[ \t]+)?([A-Za-z_][\w.-]{0,80})[ \t]*=[ \t]*([^\s\r\n"\']{1,4096})[ \t]*$')
SENSITIVE=re.compile(r'(?i)password|passwd|secret|token|api_?key|access_key|ftp_?(?:user|login)|zenodo_?(?:key|token)')

def excluded(name,project_name='UNIHOLOG'):
 p=PurePosixPath(name.replace('\\','/'));parts=[x.casefold() for x in p.parts];n=p.name.casefold()
 if p.is_absolute() or '..' in parts:return 'ruta fuera del proyecto'
 if any(x in DIRECTORIOS or x.startswith('.git_archivo') or x.startswith('tmp') or x.startswith('zenodo_') for x in parts[:-1]):return 'directorio local o generado'
 if project_name.casefold()=='uniholog' and any(x in EXTRAS_UNIHOLOG for x in parts):return 'salida editorial o copia de publicación'
 if project_name.casefold()=='uniholog' and parts and parts[0]=='uniholog':return 'copia histórica anidada'
 if project_name.casefold()=='demuestra' and parts and (parts[0] in {'proyectos','archivo_local','comparacion'} or parts[:2]==['documentacion','es_46_rv6']):return 'trabajos o resultados locales de la aplicación'
 if project_name.casefold()=='publicar' and len(parts)>2 and parts[0]=='documentacion' and re.search(r'20\d{6}',parts[1]):return 'copia de trabajo histórica del publicador'
 if project_name.casefold()=='v-computacion' and parts and (parts[0] in {'datos','data','distribucion'} or 'nodo' in parts[:-1]):return 'datos privados o paquetes generados'
 if project_name.casefold()=='tablet' and any('backup' in x or 'bitacora' in x or 'provisional' in x for x in parts[:-1]):return 'respaldo o registro privado del dispositivo'
 if project_name.casefold()=='bce' and n=='config.json':return 'configuración local con token de publicación'
 if project_name.casefold()=='materia_oscura' and parts[:2]==['notebooks','referencias']:return 'repositorio de referencias anidado'
 if any(x.startswith('.') and x not in {'.gitignore','.gitattributes','.github','.gitkeep','.gitmodules'} for x in parts):return 'archivo oculto local'
 if p.suffix.casefold() in EXTENSIONES or '.bak_' in n or n.endswith('~') or n.startswith(('~$','.~lock.')):return 'copia, credencial o temporal'
 if any(x in n for x in ('credentials','credenciales','password','contraseña','secrets')):return 'nombre sensible'
 if p.suffix.casefold() in {'.md','.txt','.json','.jsonl','.eml','.msg'} and any(x in n for x in ('conversacion','correo')):return 'registro privado de conversación'
 if n.endswith('linkedin.md') or n.endswith('linkedin.pdf'):return 'variante local LinkedIn'
 if n in {'google_academico.json','academico.json','zenodo_local.json','zenodo_remoto.json','zenodo_state.json'}:return 'configuración o estado de publicación'
 if n in {'publicar.txt','transicion.ps1','test_zenodo.ps1'} or n.startswith(('temporal_','numerico_')):return 'registro o herramienta local de publicación'
 return None

def placeholder(value):
 s=value.strip().casefold()
 return (not s or s in {'none','null','false','true','0'} or s.startswith(('$','%','<','os.getenv','os.environ','getenv(')) or
         any(x in s for x in ('tu_token','your_token','your_api','placeholder','changeme','dummy','example','ejemplo','test_token','secret_value')) or
         bool(re.fullmatch(r'[x*._-]+',s)))

def inspect_bytes(data):
 found=[]
 for kind,pattern in PATRONES:
  for match in pattern.finditer(data):found.append({'tipo':kind,'linea':data[:match.start()].count(b'\n')+1})
 if b'\0' not in data[:8192]:
  text=data.decode('utf-8','replace')
  for m in LITERAL.finditer(text):
   if SENSITIVE.search(m.group(1)) and not placeholder(m.group(3)):found.append({'tipo':'credencial_literal:'+m.group(1),'linea':text[:m.start()].count('\n')+1})
  for m in PLAIN.finditer(text):
   if SENSITIVE.search(m.group(1)) and not placeholder(m.group(2)):found.append({'tipo':'credencial_literal:'+m.group(1),'linea':text[:m.start()].count('\n')+1})
  if text.lstrip().startswith(('{','[')):
   try:
    obj=json.loads(text)
    def walk(v):
     if isinstance(v,dict):
      for k,val in v.items():
       if isinstance(val,str) and SENSITIVE.search(k) and not placeholder(val):found.append({'tipo':'credencial_JSON:'+k,'linea':None})
       else:walk(val)
     elif isinstance(v,list):
      for val in v:walk(val)
    walk(obj)
   except (ValueError,RecursionError):pass
 return found

def git(root,*args,check=True):
 env=os.environ.copy();env['GIT_OPTIONAL_LOCKS']='0';env['GIT_NO_LAZY_FETCH']='1'
 for k in ['GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','GIT_COMMON_DIR']:env.pop(k,None)
 r=subprocess.run(['git','--literal-pathspecs','-C',str(root),*args],capture_output=True,env=env)
 if check and r.returncode:raise RuntimeError('Git no pudo completar la comprobación local.')
 return r

def audit(root,mode='trabajo',push_input=None):
 root=Path(root).resolve()
 actual=git(root,'rev-parse','--show-toplevel').stdout.decode().strip()
 if Path(actual).resolve()!=root:raise RuntimeError('Raíz Git incorrecta. No se revisa el repositorio superior.')
 found=[];count=0;total=0;versions=[]
 if mode=='indice':
  changed={p for p in git(root,'diff','--cached','--name-only','--diff-filter=ACMR','-z').stdout.split(b'\0') if p}
  index=git(root,'ls-files','--stage','-z').stdout
  for entry in index.split(b'\0'):
   if not entry:continue
   info,p=entry.split(b'\t',1);mode_,oid,stage=info.split()
   if p not in changed:continue
   versions.append((p.decode('utf-8','surrogateescape'),oid.decode(),mode_.decode()))
 elif mode=='envio':
  commits=set()
  for line in (push_input or '').splitlines():
   fields=line.split()
   if len(fields)!=4:raise RuntimeError('Referencia de envío no reconocida.')
   local_ref,local_oid,remote_ref,remote_oid=fields
   if set(local_oid)=={'0'}:continue
   args=['rev-list',local_oid]
   if set(remote_oid)!={'0'}:
    if git(root,'cat-file','-e',remote_oid,check=False).returncode:raise RuntimeError('Consultar GitHub antes de enviar: falta la referencia remota local.')
    args.append('^'+remote_oid)
   commits.update(git(root,*args).stdout.decode().splitlines())
  seen=set()
  for commit in commits:
   changed={p for p in git(root,'-c','diff.renames=false','diff-tree','--root','-m','--no-commit-id','--name-only','-r','--no-renames','-z',commit).stdout.split(b'\0') if p}
   for entry in git(root,'ls-tree','-r','-z',commit).stdout.split(b'\0'):
    if not entry:continue
    info,p=entry.split(b'\t',1);m,t,oid=info.split();key=(p,oid)
    if p not in changed or key in seen:continue
    seen.add(key);versions.append((p.decode('utf-8','surrogateescape'),oid.decode(),m.decode()))
 elif mode=='historial':
  commits=git(root,'rev-list','--all',check=False).stdout.decode().splitlines();seen=set()
  for commit in commits:
   for entry in git(root,'ls-tree','-r','-z',commit).stdout.split(b'\0'):
    if not entry:continue
    info,p=entry.split(b'\t',1);m,t,oid=info.split();key=(p,oid)
    if key in seen:continue
    seen.add(key);versions.append((p.decode('utf-8','surrogateescape'),oid.decode(),m.decode()))
 else:
  names=git(root,'ls-files','--cached','--others','--exclude-standard','-z').stdout.split(b'\0')
  versions=[(p.decode('utf-8','surrogateescape'),None,None) for p in names if p]
 cache={}
 reviewed_path=Path(git(root,'rev-parse','--absolute-git-dir').stdout.decode().strip())/'info/ejemplos_credenciales_revisados.json'
 reviewed=json.loads(reviewed_path.read_text(encoding='utf-8')) if reviewed_path.exists() else []
 for name,oid,mode_ in versions:
  reason=excluded(name,root.name)
  if reason:found.append({'archivo':name,'tipo':reason});continue
  p=root/name
  if mode_ in {'120000','160000'} or (oid is None and (p.is_symlink() or p.is_dir())):
   found.append({'archivo':name,'tipo':'enlace o repositorio anidado'});continue
  if oid:
   if oid not in cache:cache[oid]=git(root,'cat-file','blob',oid).stdout
   data=cache[oid]
  else:
   if not p.exists():continue
   if p.stat().st_size>50*1024*1024:
    found.append({'archivo':name,'tipo':'archivo mayor de 50 MiB: revisar'});continue
   data=p.read_bytes()
  count+=1;total+=len(data)
  if len(data)>50*1024*1024:found.append({'archivo':name,'tipo':'archivo mayor de 50 MiB: revisar'});continue
  digest=hashlib.sha256(data).hexdigest()
  for f in inspect_bytes(data):
   if any(x['archivo']==name and x['sha256']==digest and x['tipo']==f['tipo'] and x['linea']==f['linea'] for x in reviewed):continue
   found.append({'archivo':name,**f})
 return {'modo':mode,'archivos_revisados':count,'bytes_revisados':total,'hallazgos':found,
         'valores_sensibles_incluidos':False,'alcance':'Detección local de rutas y patrones conocidos; no certificación absoluta de ausencia de secretos.'}

if __name__=='__main__':
 root=Path(__file__).resolve().parent.parent
 mode={'--indice':'indice','--historial':'historial','--envio':'envio'}.get(sys.argv[1] if len(sys.argv)>1 else '', 'trabajo')
 try:
  r=audit(root,mode,sys.stdin.read() if mode=='envio' else None)
  print(json.dumps(r,ensure_ascii=False,indent=2));sys.exit(1 if r['hallazgos'] else 0)
 except Exception as e:print('COMPROBACIÓN DETENIDA:',str(e));sys.exit(1)
