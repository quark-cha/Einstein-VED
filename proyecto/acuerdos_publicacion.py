"""Política de publicación. Autor: Víctor Estrada Díaz.

https://estradad.es/licencia.php. VH: difusión pública pendiente de acuerdo
con Víctor Manuel Quezada Navarro; se permite el repositorio GitHub privado VH.
Estas comprobaciones no realizan operaciones Git ni cambian su autorización.
"""
from pathlib import Path
import re

MARCADOR_RESTRICCION = 'PUBLICAR_RESTRINGIDO.json'

def motivo_restriccion_publica(path, canal='web'):
    agreement = motivo_acuerdo(path, canal)
    if agreement:
        return agreement
    original = Path(path).absolute()
    resolved = original.resolve()
    for candidate in (original, resolved):
        if any(part.casefold() == 'vh' for part in candidate.parts):
            return 'VH: difusión pública pendiente de acuerdo con Víctor Manuel Quezada Navarro.'
        if re.search(r'(?:^|[_-])VH(?:[_\-.]|$)', candidate.name, re.IGNORECASE):
            return 'Documento o paquete identificado como VH: difusión pública restringida.'
        for parent in (candidate, *candidate.parents):
            if (parent / MARCADOR_RESTRICCION).is_file():
                return 'Proyecto con restricción expresa de difusión pública.'
    return None

def exigir_publicacion_publica_permitida(path, canal='público'):
    reason = motivo_restriccion_publica(path, 'zenodo' if canal.casefold() == 'zenodo' else 'web')
    if reason:
        raise PermissionError(f'{canal}: {reason} Se permite el trabajo local y el repositorio GitHub privado VH; no se autoriza este destino público.')

def comprobar_conjunto_publico(path, canal='público'):
    """Comprobar antes de copiar, borrar, empaquetar o conectar."""
    exigir_publicacion_publica_permitida(path, canal)
    root = Path(path)
    if root.is_dir():
        for item in root.iterdir():
            if item.is_file() and item.suffix.lower() in {'.pdf', '.zip'}:
                exigir_publicacion_publica_permitida(item, canal)

def is_internal_document(path, *, incluir_restringidos=True):
    if incluir_restringidos and motivo_restriccion_publica(path):
        return True
    name = Path(path).name.casefold()
    if name in {'registro_documentos.json', 'registro_documentos.csv', MARCADOR_RESTRICCION.casefold()}:
        return True
    name = re.sub(r'^[a-z]{2}[_-]', '', name)
    if re.match(r'^agents(?:[._-]|$)', name):
        return True
    stem = name
    while Path(stem).suffix.casefold() in {'.md', '.pdf', '.html', '.htm', '.txt', '.docx', '.odt', '.json'}:
        stem = Path(stem).stem
    return stem in {'original', 'registro_einstein_ved_limpio', 'prueba'}

def leer_acuerdos(root):
    """Leer la declaración literal de publica.py sin ejecutar ese programa."""
    import ast
    entry = Path(root) / 'publica.py'
    if not entry.is_file():
        return {}
    for node in ast.parse(entry.read_text(encoding='utf-8-sig')).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'ACUERDOS_PUBLICACION' for t in node.targets):
            data = ast.literal_eval(node.value)
            if not isinstance(data, dict):
                raise ValueError('ACUERDOS_PUBLICACION debe ser un diccionario literal.')
            for rule in data.get('restricciones', []):
                if not all(key in rule for key in ('rutas', 'canales', 'motivo')):
                    raise ValueError('Restricción incompleta en publica.py; se detiene el envío.')
            return data
    return {}

def coincide_ruta(relative, pattern):
    import fnmatch
    relative, pattern = str(relative).replace('\\', '/').casefold(), str(pattern).replace('\\', '/').casefold()
    return fnmatch.fnmatchcase(relative, pattern) or (pattern.endswith('/**') and relative == pattern[:-3])

def motivo_acuerdo(path, canal='web'):
    target = Path(path).absolute()
    for root in (target, *target.parents):
        if not (root / 'publica.py').is_file():
            continue
        data = leer_acuerdos(root)
        rel = target.relative_to(root).as_posix()
        for pattern in data.get('excluir_siempre', []):
            if coincide_ruta(rel, pattern):
                return 'Exclusión expresa en publica.py: ' + pattern
        for rule in data.get('restricciones', []):
            if canal not in rule['canales']:
                continue
            if any(coincide_ruta(rel, pattern) for pattern in rule['rutas']):
                return rule['motivo'] + ('; pendiente con ' + rule['pendiente_con'] if rule.get('pendiente_con') else '')
        break
    return None
