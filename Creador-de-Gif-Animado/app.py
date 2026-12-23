import argparse
import logging
import os
from typing import List, Optional, Tuple
from PIL import Image

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "creaGIFS.log"),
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

def natural_key(s: str) -> List:
    out = []
    buf = ""
    for ch in s:
        if ch.isdigit():
            buf += ch
        else:
            if buf:
                out.append((0, int(buf)))
                buf = ""
            out.append((1, ch.lower()))
    if buf:
        out.append((0, int(buf)))
    return out


def collect_images(inputs: List[str]) -> List[str]:
    exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}
    files = []
    for p in inputs:
        if os.path.isdir(p):
            for name in os.listdir(p):
                full = os.path.join(p, name)
                if os.path.isfile(full) and os.path.splitext(name)[1].lower() in exts:
                    files.append(full)
        elif os.path.isfile(p):
            if os.path.splitext(p)[1].lower() in exts:
                files.append(p)
    files = list(dict.fromkeys(files))
    files.sort(key=lambda x: natural_key(os.path.basename(x)))
    return files


def parse_size(size: Optional[str]) -> Optional[Tuple[int, int]]:
    if not size:
        return None
    parts = size.lower().replace("x", " ").split()
    if len(parts) != 2:
        raise ValueError("size must be WIDTHxHEIGHT")
    return int(parts[0]), int(parts[1])


def load_and_prepare(paths: List[str], size: Optional[Tuple[int, int]]) -> List[Image.Image]:
    frames = []
    base_w = None
    base_h = None
    for i, p in enumerate(paths):
        im = Image.open(p).convert("RGBA")
        if size is None and i == 0:
            base_w, base_h = im.size
        if size is not None:
            im = im.resize(size, Image.Resampling.LANCZOS)
        elif base_w is not None and base_h is not None and im.size != (base_w, base_h):
            im = im.resize((base_w, base_h), Image.Resampling.LANCZOS)
        frames.append(im.convert("P", palette=Image.ADAPTIVE))
    return frames


def save_gif(frames: List[Image.Image], output: str, duration: int, loop: int, optimize: bool, disposal: int) -> None:
    if not frames:
        raise ValueError("no images to combine")
    os.makedirs(os.path.dirname(output) or ".", exist_ok=True)
    first = frames[0]
    rest = frames[1:] if len(frames) > 1 else []
    first.save(
        output,
        save_all=True,
        append_images=rest,
        duration=duration,
        loop=loop,
        optimize=optimize,
        disposal=disposal,
        format="GIF",
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="creaGIFS", description="Combina imágenes en un GIF animado")
    p.add_argument("inputs", nargs="+", help="Rutas de imágenes o carpetas")
    p.add_argument("-o", "--output", default="output.gif", help="Ruta del GIF de salida")
    p.add_argument("-d", "--duration", type=int, default=100, help="Duración por cuadro en ms")
    p.add_argument("-l", "--loop", type=int, default=0, help="Número de repeticiones, 0 infinito")
    p.add_argument("-s", "--size", help="Tamaño WIDTHxHEIGHT; por defecto usa el del primer cuadro")
    p.add_argument("--optimize", action="store_true", help="Optimiza la paleta/frames")
    p.add_argument("--disposal", type=int, default=2, help="Estrategia de descarte de cuadros (1-3)")
    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    size = parse_size(args.size) if args.size else None
    files = collect_images(args.inputs)
    if not files:
        logging.warning("No se encontraron imagenes validas")
        raise SystemExit("No se encontraron imágenes válidas")
    logging.info("Creacion de GIF iniciada: %s imagenes -> %s", len(files), args.output)
    frames = load_and_prepare(files, size)
    save_gif(frames, args.output, args.duration, args.loop, args.optimize, args.disposal)
    print(args.output)
    logging.info("Creacion de GIF finalizada: %s (%s cuadros)", args.output, len(frames))


if __name__ == "__main__":
    main()

