# convertir_formulas.py
import re
from pathlib import Path

def convertir_formulas(contenido: str) -> str:
    """Convierte \(...\) a $...$ y \[...\] a $$...$$"""
    
    # Convertir display math \[ ... \] a $$ ... $$
    contenido = re.sub(r'\\\[([\s\S]+?)\\\]', r'$$\1$$', contenido)
    
    # Convertir inline math \( ... \) a $ ... $
    contenido = re.sub(r'\\\(([\s\S]+?)\\\)', r'$\1$', contenido)
    
    return contenido

def main():
    import sys
    
    if len(sys.argv) < 2:
        print("Uso: python convertir_formulas.py archivo.md")
        print("      python convertir_formulas.py ES_*.md")
        sys.exit(1)
    
    import glob
    archivos = []
    for patron in sys.argv[1:]:
        archivos.extend(glob.glob(patron))
    
    for archivo_path in archivos:
        archivo = Path(archivo_path)
        if not archivo.exists():
            print(f"❌ No existe: {archivo}")
            continue
        
        contenido = archivo.read_text(encoding='utf-8')
        contenido_nuevo = convertir_formulas(contenido)
        
        if contenido != contenido_nuevo:
            archivo.write_text(contenido_nuevo, encoding='utf-8')
            print(f"✅ Convertido: {archivo.name}")
        else:
            print(f"ℹ️ Sin cambios: {archivo.name}")

if __name__ == "__main__":
    main()