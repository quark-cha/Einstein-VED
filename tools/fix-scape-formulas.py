# fix_escape.py
import re
from pathlib import Path

def desescapar(contenido: str) -> str:
    # Eliminar \ antes de $$ (display math)
    contenido = re.sub(r'\\\$\$', r'$$', contenido)
    
    # Eliminar \ antes de $ (inline math) - pero no confundir con \$$
    contenido = re.sub(r'(?<!\\)\\\$([^\$]+?)\\\$', r'$\1$', contenido)
    
    return contenido

def main():
    import sys
    
    if len(sys.argv) < 2:
        print("Uso: python fix_escape.py archivo.md")
        print("      python fix_escape.py ES_*.md")
        sys.exit(1)
    
    import glob
    for patron in sys.argv[1:]:
        for archivo_path in glob.glob(patron):
            archivo = Path(archivo_path)
            contenido = archivo.read_text(encoding='utf-8')
            
            if '\\$$' in contenido or '\\$' in contenido:
                nuevo = desescapar(contenido)
                archivo.write_text(nuevo, encoding='utf-8')
                print(f"✅ Reparado: {archivo.name}")
            else:
                print(f"ℹ️ Ok: {archivo.name}")

if __name__ == "__main__":
    main()