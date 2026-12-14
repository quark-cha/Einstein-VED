#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
reune_md.py - Recopilación de documentos
Uso: python reune_md.py

Formato de archivo fuente: {idioma}_{orden}_{tema}.md
Ejemplo: ES_0_Einstein-VED.md, EN_11_geometria.md

El nombre del proyecto es el nombre del directorio actual.
Los archivos de salida serán: {idioma}_TOT_{PROYECTO}.md
"""

import re
from pathlib import Path

# =========================
# CONFIGURACIÓN
# =========================

# Directorio actual (donde están los .md y el script)
DIRECTORIO = Path.cwd()

# El nombre del proyecto es el nombre del directorio actual
NOMBRE_PROYECTO = DIRECTORIO.name.upper()

# Patrón para extraer idioma y número
PATRON = re.compile(r'^([A-Z]{2})_(\d+)_')

# =========================
# FUNCIONES
# =========================

def limpiar_frontmatter(contenido: str) -> str:
    """Elimina el frontmatter YAML (--- ... ---) del inicio del archivo"""
    if contenido.startswith('---'):
        lineas = contenido.split('\n')
        fin = -1
        for i, linea in enumerate(lineas[1:], start=1):
            if linea.strip() == '---':
                fin = i
                break
        if fin != -1:
            return '\n'.join(lineas[fin + 1:]).lstrip()
    return contenido

def detectar_idiomas() -> list:
    """Detecta idiomas presentes en el directorio"""
    idiomas = set()
    for archivo in DIRECTORIO.glob("*.md"):
        if '_TOT_' in archivo.name:
            continue
        match = PATRON.match(archivo.name)
        if match:
            idiomas.add(match.group(1))
    return sorted(idiomas)

def obtener_archivos_ordenados(idioma: str) -> list:
    """Devuelve lista de archivos del idioma ordenados numéricamente"""
    archivos = []
    for archivo in DIRECTORIO.glob(f"{idioma}_*.md"):
        if '_TOT_' in archivo.name:
            continue
        if archivo.name.upper().startswith(('README', 'INDEX')):
            continue
        
        match = PATRON.match(archivo.name)
        if match:
            numero = int(match.group(2))
            archivos.append((numero, archivo))
    
    archivos.sort(key=lambda x: x[0])
    return [arch for _, arch in archivos]

def main():
    print("=" * 60)
    print("   RECOPILACIÓN DE DOCUMENTOS")
    print("=" * 60)
    print(f"📁 Directorio: {DIRECTORIO}")
    print(f"📌 Proyecto: {NOMBRE_PROYECTO}")
    print(f"📌 Orden: NUMÉRICO (2 antes que 11)\n")
    
    idiomas = detectar_idiomas()
    
    if not idiomas:
        print("❌ No se encontraron archivos fuente.")
        print("   Formato esperado: ES_0_tema.md, EN_11_tema.md\n")
        return
    
    print(f"🌐 Idiomas detectados: {', '.join(idiomas)}\n")
    
    for idioma in idiomas:
        archivos = obtener_archivos_ordenados(idioma)
        
        if not archivos:
            print(f"⚠️ No hay archivos para {idioma}")
            continue
        
        nombre_salida = f"{idioma}_TOT_{NOMBRE_PROYECTO}.md"
        print(f"📄 Generando {nombre_salida}")
        print(f"   ({len(archivos)} archivos)")
        
        numeros = [int(PATRON.match(a.name).group(2)) for a in archivos]
        print(f"   Números: {numeros}")
        
        contenido = []
        for archivo in archivos:
            num = PATRON.match(archivo.name).group(2)
            print(f"      [{num:>2}] {archivo.name}")
            
            try:
                texto = archivo.read_text(encoding='utf-8', errors='replace')
                texto_limpio = limpiar_frontmatter(texto)
                contenido.append(f"\n\n---\n# Fuente: {archivo.name}\n---\n\n")
                contenido.append(texto_limpio)
            except Exception as e:
                print(f"      ❌ Error: {e}")
        
        salida = DIRECTORIO / nombre_salida
        salida.write_text("\n".join(contenido), encoding='utf-8')
        print(f"   ✅ {salida.name}\n")
    
    print("=" * 60)
    print("✅ Proceso completado")
    print("=" * 60)

if __name__ == "__main__":
    main()