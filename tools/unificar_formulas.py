# unificar_formulas.py
import re
from pathlib import Path

def unificar_formulas(contenido: str) -> str:
    # Convertir \[ ... \] a $$ ... $$
    contenido = re.sub(r'\\\[([\s\S]+?)\\\]', r'$$\1$$', contenido)
    
    # Convertir \( ... \) a $ ... $
    contenido = re.sub(r'\\\(([\s\S]+?)\\\)', r'$\1$', contenido)
    
    return contenido

def main():
    # Procesar archivos de todos los idiomas
    for archivo in Path(".").glob("*_*.md"):
        if '_TOT_' in archivo.name:
            continue
        
        contenido = archivo.read_text(encoding='utf-8')
        contenido_nuevo = unificar_formulas(contenido)
        
        if contenido != contenido_nuevo:
            archivo.write_text(contenido_nuevo, encoding='utf-8')
            print(f"✅ Unificado: {archivo.name}")

if __name__ == "__main__":
    main()