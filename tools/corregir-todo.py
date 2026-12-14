# reparar_todo.py
import re
from pathlib import Path

def reparar_todo(contenido: str) -> str:
    # 1. REPARAR IMÁGENES: !$$descripción$$$url$ -> ![descripción](url)
    contenido = re.sub(r'!\$\$([^\$]+)\$\$\$([^\$\s]+)\$', r'![\1](\2)', contenido)
    
    # 2. REPARAR ENLACES: $$texto$$url$ -> [texto](url)
    contenido = re.sub(r'\$\$([^\$]+)\$\$([^\$\s]+)\$', r'[\1](\2)', contenido)
    
    # 3. REPARAR FÓRMULAS ESCAPADAS: \$$ -> $$
    contenido = re.sub(r'\\\$\$', r'$$', contenido)
    
    # 4. REPARAR $texto$ url$ (enlaces simples)
    contenido = re.sub(r'\$([^\$]+)\$([^\$\s]+)\$', r'[\1](\2)', contenido)
    
    # 5. QUITAR $ de texto normal (sin caracteres matemáticos)
    # Solo si contiene letras españolas, espacios, comas, puntos
    contenido = re.sub(r'\$([A-Za-záéíóúüñÁÉÍÓÚÜÑ\s,;:\.\(\)]+)\$', r'\1', contenido)
    
    return contenido

def main():
    print("=" * 60)
    print("   REPARANDO ARCHIVOS .md")
    print("=" * 60)
    
    reparados = 0
    for archivo in Path(".").glob("*.md"):
        if '_TOT_' in archivo.name:
            continue
        
        original = archivo.read_text(encoding='utf-8')
        reparado = reparar_todo(original)
        
        if reparado != original:
            archivo.write_text(reparado, encoding='utf-8')
            print(f"✅ Reparado: {archivo.name}")
            reparados += 1
        else:
            print(f"ℹ️ Sin cambios: {archivo.name}")
    
    print("=" * 60)
    print(f"✅ Reparados: {reparados} archivos")
    print("=" * 60)

if __name__ == "__main__":
    main()