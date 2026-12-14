#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Convierte archivos .md a DOCX y ODT usando pandoc.
Los enlaces se reescriben para que sean relativos a la carpeta de salida.
Uso: python md_a_docx_odt.py todos
"""

import re
import sys
import subprocess
import tempfile
from pathlib import Path

# ====================================================
# CONFIGURACIÓN
# ====================================================
DOCX_DIR = Path("tools/docxs")
ODT_DIR = Path("tools/odts")

# ====================================================
# FUNCIONES DE REESCRITURA DE ENLACES (igual que en md_to_pdf.py)
# ====================================================
def reescribir_enlaces(contenido_md, extension_destino, subdir_salida):
    """
    Reemplaza enlaces a .md por la extensión destino (.docx, .odt)
    y ajusta la ruta para que apunte al subdirectorio de salida.
    Ejemplo: [texto](ES_24.md) → [texto](../docxs/ES_24.docx)
    """
    patron = r'\[([^\]]+)\]\(([^)]+)\.md(?:#([^)]+))?\)'
    
    def reemplazo(match):
            ruta = match.group(2)
            ancla = match.group(3) if match.group(3) else ""
            texto = f"{ruta}{extension_destino}"
            if ancla:
                return f"[{texto}]({ruta}{extension_destino}#{ancla})"
            else:
                return f"[{texto}]({ruta}{extension_destino})"
        
    return re.sub(patron, reemplazo, contenido_md)

def strip_frontmatter(md_text: str) -> str:
    if md_text.startswith('---'):
        parts = md_text.split('---', 2)
        if len(parts) == 3:
            return parts[2].lstrip()
    return md_text

# ====================================================
# FUNCIONES DE CONVERSIÓN
# ====================================================
def convertir_md(md_path: Path, formato: str, output_dir: Path, subdir_salida: str) -> bool:
    """
    formato: 'docx' o 'odt'
    subdir_salida: 'docxs' o 'odts' (para la ruta de los enlaces)
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    out_file = output_dir / f"{md_path.stem}.{formato}"

    # Leer y procesar el contenido
    md_text = md_path.read_text(encoding="utf-8", errors="replace")
    md_text = strip_frontmatter(md_text)
    md_text = reescribir_enlaces(md_text, f".{formato}", subdir_salida)

    # Crear archivo temporal
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
        tmp_md_path = Path(f.name)
        f.write(md_text)

    # Comando pandoc
    cmd = ["pandoc", str(tmp_md_path), "-o", str(out_file), "--mathml"]
    if formato == "docx":
        cmd.append("--standalone")

    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(f"  ✅ {formato.upper()} generado: {out_file.name}")
        tmp_md_path.unlink()
        return True
    except subprocess.CalledProcessError as e:
        print(f"  ❌ Error generando {formato.upper()}: {e.stderr[:200]}")
        tmp_md_path.unlink()
        return False

# ====================================================
# MAIN
# ====================================================
def main():
    if len(sys.argv) < 2 or sys.argv[1].lower() != "todos":
        print("Uso: python md_a_docx_odt.py todos")
        sys.exit(1)

    base_dir = Path(__file__).resolve().parent
    md_dir = base_dir.parent  # Directorio donde están los .md originales

    print(f"🔍 Buscando archivos .md en: {md_dir.absolute()}")

    # Verificar pandoc
    try:
        subprocess.run(["pandoc", "--version"], capture_output=True, check=True)
    except:
        print("❌ Pandoc no instalado")
        sys.exit(1)

    md_files = list(md_dir.glob("*.md"))
    if not md_files:
        print("❌ No hay archivos .md")
        sys.exit(1)

    print(f"🎯 Procesando {len(md_files)} archivos...\n")

    docx_ok = 0
    odt_ok = 0

    for md_file in sorted(md_files):
        print(f"▶ Procesando: {md_file.name}")
        if convertir_md(md_file, "docx", DOCX_DIR, "docxs"):
            docx_ok += 1
        if convertir_md(md_file, "odt", ODT_DIR, "odts"):
            odt_ok += 1
        print()

    print("=" * 60)
    print("✅ CONVERSIÓN COMPLETADA")
    print(f"📁 DOCXs generados: {docx_ok}")
    print(f"📁 ODTs generados: {odt_ok}")
    print("=" * 60)

if __name__ == "__main__":
    main()