#!/usr/bin/env python3
"""
remove_js.py - Elimina el JavaScript de archivos HTML.

Uso:
    python remove_js.py archivo.html
    python remove_js.py --in-place pagina.htm
    python remove_js.py --in-place --recursivo ./sitio_web
"""

import argparse
import logging
import os
import re
import sys
from pathlib import Path

APP_DIR = Path(os.environ.get("APP_DIR", Path(__file__).resolve().parent))
logging.basicConfig(
    filename=str(APP_DIR / "remove_js.log"),
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logging.info("Aplicacion iniciada")

import atexit as _atexit_app
import sys as _sys_app

_APP_STATE = {"fatal": False}


def _excepthook_app(exc_type, exc, tb):
    _APP_STATE["fatal"] = True
    logging.error("Error fatal no controlado", exc_info=(exc_type, exc, tb))


_sys_app.excepthook = _excepthook_app


def _log_shutdown_app():
    modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
    logging.info(f"Aplicacion cerrada: {modo}")


_atexit_app.register(_log_shutdown_app)

# Bloques <script>...</script> (con contenido o vacios, con src externo, etc.)
RE_SCRIPT_BLOQUE = re.compile(r"<script\b[^>]*>.*?</script\s*>", re.IGNORECASE | re.DOTALL)
# Etiquetas <script ... /> autocerradas
RE_SCRIPT_SELF = re.compile(r"<script\b[^>]*/>", re.IGNORECASE)
# Etiquetas <script> sueltas que hayan quedado (apertura/cierre)
RE_SCRIPT_TAG = re.compile(r"</?script\b[^>]*>", re.IGNORECASE)
# Atributos de eventos inline: onclick="...", onload='...', etc.
RE_EVENTOS = re.compile(r"\s+on\w+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE)
# Enlaces javascript: en href/src -> se reemplazan por "#"
RE_JS_URL = re.compile(r"(href|src)\s*=\s*([\"'])\s*javascript:[^\"']*\2", re.IGNORECASE)


def limpiar_js(html: str) -> str:
    """Devuelve el HTML sin JavaScript."""
    html = RE_SCRIPT_BLOQUE.sub("", html)
    html = RE_SCRIPT_SELF.sub("", html)
    html = RE_SCRIPT_TAG.sub("", html)
    html = RE_EVENTOS.sub("", html)
    html = RE_JS_URL.sub(lambda m: f'{m.group(1)}={m.group(2)}#{m.group(2)}', html)
    # Limpiar lineas que quedaron completamente vacias tras quitar scripts
    html = re.sub(r"\n\s*\n\s*\n+", "\n\n", html)
    return html


def procesar_archivo(ruta: Path, in_place: bool) -> bool:
    try:
        original = ruta.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        print(f"[ERROR] {ruta}: {e}", file=sys.stderr)
        return False

    limpio = limpiar_js(original)
    if limpio == original:
        print(f"[OK]    {ruta} (sin cambios)")
        return True

    if in_place:
        ruta.write_text(limpio, encoding="utf-8")
        print(f"[LISTO] {ruta} (modificado en el sitio)")
    else:
        salida = ruta.with_name(ruta.stem + ".sin-js" + ruta.suffix)
        salida.write_text(limpio, encoding="utf-8")
        print(f"[LISTO] {ruta} -> {salida.name}")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Elimina el JavaScript (<script>, eventos on*, javascript:) de archivos HTML.",
    )
    parser.add_argument(
        "rutas",
        nargs="+",
        help="Archivos .html/.htm o carpetas a procesar",
    )
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="Sobrescribe el archivo original (por defecto crea archivo.sin-js.html)",
    )
    parser.add_argument(
        "-r", "--recursivo",
        action="store_true",
        help="Busca .html/.htm dentro de las carpetas indicadas",
    )
    args = parser.parse_args()

    archivos = []
    for ruta_str in args.rutas:
        ruta = Path(ruta_str)
        if ruta.is_file():
            archivos.append(ruta)
        elif ruta.is_dir():
            patron = "**/*.htm*" if args.recursivo else "*.htm*"
            archivos.extend(p for p in ruta.glob(patron) if p.suffix.lower() in (".html", ".htm"))
        else:
            print(f"[AVISO] No existe: {ruta_str}", file=sys.stderr)

    if not archivos:
        print("No se encontraron archivos .html/.htm para procesar.")
        logging.warning("No se encontraron archivos para procesar")
        sys.exit(1)

    logging.info("Eliminacion de JS iniciada: %s archivos, in_place=%s",
                 len(archivos), args.in_place)
    ok = sum(procesar_archivo(p, args.in_place) for p in archivos)
    print(f"\n{ok}/{len(archivos)} archivos procesados correctamente.")
    logging.info("Eliminacion de JS finalizada: %s/%s archivos correctos",
                 ok, len(archivos))
    sys.exit(0 if ok == len(archivos) else 1)


if __name__ == "__main__":
    main()
