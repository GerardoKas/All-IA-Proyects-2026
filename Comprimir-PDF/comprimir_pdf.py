# -*- coding: utf-8 -*-
"""
Comprimir PDF.
Recomprime las imagenes incrustadas a menor resolucion/JPEG y elimina
metadatos, adjuntos y JavaScript. Incluye GUI tkinter y modo CLI.
"""

import argparse
import json
import logging
import os
import queue
import re
import sys
import threading
import time
import traceback
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    import pymupdf
except ImportError:
    pymupdf = None

# DnD opcional: tkinterdnd2 debe ser la clase base del Tk root
try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    BaseTk = TkinterDnD.Tk
    HAS_DND = True
except Exception:
    BaseTk = tk.Tk
    HAS_DND = False
    DND_FILES = None

# Carpeta de la app: junto al .py, o la del .exe si el launcher pasa PDFCOMPRESSOR_APP_DIR
APP_DIR = Path(os.environ.get("APP_DIR") or os.environ.get("PDFCOMPRESSOR_APP_DIR")
               or Path(__file__).resolve().parent)
LOG_FILE = APP_DIR / "comprimir-pdf.log"
CONFIG_FILE = APP_DIR / "config.json"

def set_app_user_model_id(app_id: str = "Gerardo.Castro.Mtz.ComprimirPDF") -> None:
    """Fija un AppUserModelID propio para que la barra de tareas muestre el icono de la app."""
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


# ---------------------------------------------------------------- logging

logging.basicConfig(
    filename=str(LOG_FILE),
    filemode="w",  # se reinicia en cada apertura
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)


def log_error(msg: str) -> None:
    logging.error(msg)


def log_info(msg: str) -> None:
    logging.info(msg)


_APP_STATE = {"fatal": False}


def excepthook(exc_type, exc, tb):
    _APP_STATE["fatal"] = True
    logging.error("CRASH no controlado", exc_info=(exc_type, exc, tb))


sys.excepthook = excepthook


def _log_shutdown():
    modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
    log_info(f"Aplicacion cerrada: {modo}")


import atexit as _atexit_app
_atexit_app.register(_log_shutdown)

log_info("Aplicacion iniciada")

# ---------------------------------------------------------------- presets / config

PRESETS = {
    "alta":  {"label": "Alta (casi sin perdida)", "dpi": 170, "jpeg": 85},
    "media": {"label": "Media (recomendado)", "dpi": 120, "jpeg": 70},
    "baja":  {"label": "Baja (maxima compresion)", "dpi": 90, "jpeg": 55},
}
PRESET_ORDER = ["alta", "media", "baja"]

DEFAULT_CONFIG = {
    "preset": "media",
    "dpi": 0,        # 0 = el del preset
    "jpeg": 0,       # 0 = el del preset
    "clean": True,   # quitar metadatos, adjuntos y JavaScript
    "out_dir": "",   # "" = misma carpeta del PDF de entrada
    "same_dir": False,  # True = salida junto al original como <nombre>-comprimido.pdf
    "image_only": False,  # True = forzar modo solo-imagenes (saltar analisis)
}


def load_config() -> dict:
    try:
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        merged = dict(DEFAULT_CONFIG)
        merged.update(cfg)
        return merged
    except Exception:
        return dict(DEFAULT_CONFIG)


def save_config(cfg: dict) -> None:
    try:
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        log_error(f"No se pudo guardar config: {e}")


# ---------------------------------------------------------------- compresion

def _to_pil(pix):
    """Convierte un pymupdf.Pixmap a PIL.Image si Pillow esta disponible."""
    try:
        from PIL import Image
        return pix.pil_image()
    except Exception:
        return None


def _save_jpeg(im, quality: int) -> bytes:
    from PIL import Image
    import io
    if im.mode not in ("RGB", "L"):
        if "A" in im.getbands():
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.getchannel("A"))
            im = bg
        else:
            im = im.convert("RGB")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def _save_png(im) -> bytes:
    from PIL import Image
    import io
    if im.mode == "P":
        im = im.convert("RGBA")
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def _has_alpha(pix) -> bool:
    # pix.n incluye el canal alpha cuando pix.alpha == 1
    return bool(pix.alpha) or pix.n == pix.colorspace.n + 1


def _process_image(doc, xref: int, target_dpi: int, jpeg_quality: int,
                   info: dict | None = None) -> bool:
    """Recomprime la imagen xref si su DPI efectivo supera target_dpi.
    info: {"w","h","smask","pages","rects"} precalculado por _collect_image_refs
    (evita re-escanear todas las paginas por imagen). Devuelve True si la toco."""
    info = info or {}
    w, h = int(info.get("w") or 0), int(info.get("h") or 0)
    rects = list(info.get("rects") or [])
    pages = list(info.get("pages") or [])

    pix = None
    if not (w and h):
        # Sin dimensiones conocidas: decodificar para obtenerlas
        try:
            pix = pymupdf.Pixmap(doc, xref)
        except Exception:
            return False
        try:
            w, h = pix.width, pix.height
        except Exception:
            return False

    if w < 8 or h < 8:
        return False

    # DPI efectivo: peor caso entre todas las paginas donde se usa
    eff_dpi = 0.0
    for r in rects:
        if r.width <= 0 or r.height <= 0:
            continue
        dw, dh = r.width / 72.0, r.height / 72.0  # pulgadas
        if dw > 0 and dh > 0:
            eff_dpi = max(eff_dpi, w / dw, h / dh)
    if eff_dpi <= 0:
        return False

    needs_resize = eff_dpi > target_dpi
    # Sin reescalado: aun asi recomprimir a la calidad objetivo
    # (sin smask, y solo si la calidad pedida es baja)
    same_size_recompress = (not needs_resize and jpeg_quality <= 90
                            and not info.get("smask"))
    if not needs_resize and not same_size_recompress:
        return False  # ya esta por debajo del objetivo (sin decodificar nada)

    scale = target_dpi / eff_dpi if needs_resize else 1.0
    nw = max(8, int(round(w * scale)))
    nh = max(8, int(round(h * scale)))
    if needs_resize and nw >= w and nh >= h:
        return False

    # Camino rapido: el stream ya es JPEG -> draft() decodifica a menor res
    if not info.get("smask"):
        data = _jpeg_stream_fast(doc, xref, w, h, nw, nh, jpeg_quality)
        if data:
            if same_size_recompress:
                # Solo reemplazar si el re-encode realmente ahorra bytes
                try:
                    if len(data) >= len(doc.xref_stream(xref) or b""):
                        return False
                except Exception:
                    pass
            if pages:
                try:
                    doc[pages[0]].replace_image(xref, stream=data)
                    return True
                except Exception:
                    pass
            # Sin pagina conocida: escaneo de respaldo
            for pno in range(doc.page_count):
                try:
                    if doc[pno].get_image_rects(xref):
                        doc[pno].replace_image(xref, stream=data)
                        return True
                except Exception:
                    continue
            return False
        # Si el stream no era JPEG (raw/FlateDecode), el camino general
        # tambien sirve para el re-encode a igual tamano.

    # Camino general: decodificar con Pixmap y recomprimir
    if pix is None:
        try:
            pix = pymupdf.Pixmap(doc, xref)
        except Exception:
            return False
    try:
        # Colores fuera de gray/RGB (CMYK, ICC...) -> RGB
        # Normalizar a RGB (convierte CMYK/ICC/etc.); si falla se conserva el original
        if pix.colorspace is None or getattr(pix.colorspace, "n", 0) != 1:
            try:
                pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
            except Exception:
                pass

        alpha = _has_alpha(pix)
        im = _to_pil(pix)
        if im is not None:
            if alpha and im.mode not in ("RGBA", "LA", "PA"):
                im = im.convert("RGBA")
            im = im.resize((nw, nh), _pil_resample())
            data = _save_png(im) if alpha else _save_jpeg(im, jpeg_quality)
        else:
            pix2 = pymupdf.Pixmap(pix, float(nw), float(nh))
            data = pix2.tobytes("png" if alpha else "jpeg", jpg_quality=jpeg_quality)
            pix2 = None

        if not data:
            return False

        if same_size_recompress:
            # Solo reemplazar si el re-encode realmente ahorra bytes
            try:
                orig = doc.xref_stream(xref)
                if orig and len(data) >= len(orig):
                    return False
            except Exception:
                pass

        # Reemplazar en la primera pagina que referencia la imagen (xref es global)
        if pages:
            try:
                doc[pages[0]].replace_image(xref, stream=data)
                return True
            except Exception:
                pass
        for pno in range(doc.page_count):
            try:
                if doc[pno].get_image_rects(xref):
                    doc[pno].replace_image(xref, stream=data)
                    return True
            except Exception:
                continue
        return False
    except Exception as e:
        log_error(f"Imagen xref {xref}: {e}")
        return False
    finally:
        try:
            pix = None
        except Exception:
            pass


_PIL_RESAMPLE = None


def _pil_resample():
    """Filtro de remuestreo rapido (BILINEAR): suficiente para imagenes
    que luego se guardan como JPEG y mucho mas rapido que LANCZOS."""
    global _PIL_RESAMPLE
    if _PIL_RESAMPLE is None:
        try:
            from PIL import Image
            _PIL_RESAMPLE = getattr(getattr(Image, "Resampling", Image), "BILINEAR", 2)
        except Exception:
            _PIL_RESAMPLE = 2
    return _PIL_RESAMPLE


def _jpeg_stream_fast(doc, xref: int, w: int, h: int, nw: int, nh: int,
                      quality: int):
    """Intenta decodificar el stream del xref directamente como JPEG con
    Image.draft() (decodifica a menor resolucion sin pasar por Pixmap).
    Devuelve bytes JPEG o None si el stream no es JPEG o falla."""
    try:
        import io
        from PIL import Image
        raw = doc.xref_stream(xref)
        if not raw:
            return None
        im = Image.open(io.BytesIO(raw))
        if im.format != "JPEG":
            return None
        if im.mode in ("L", "RGB"):
            try:
                im.draft(im.mode, (max(1, nw), max(1, nh)))
            except Exception:
                pass
        im.load()
        if im.mode == "CMYK":
            im = im.convert("RGB")
        elif im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        if im.size != (nw, nh):
            im = im.resize((nw, nh), _pil_resample())
        return _save_jpeg(im, quality)
    except Exception:
        return None


def _page_is_image_only(page) -> bool:
    """True si la pagina solo contiene imagen(es): sin texto ni dibujos vectoriales."""
    try:
        if page.get_images(full=True):
            pass
        else:
            return False
    except Exception:
        return False
    try:
        if page.get_text("text").strip():
            return False
    except Exception:
        pass
    try:
        if page.get_drawings():
            return False
    except Exception:
        pass
    return True


def _image_only_pages(doc, status_cb=None) -> list | None:
    """Devuelve la lista de paginas si TODO el documento es solo imagenes; None si no."""
    if doc.page_count == 0:
        return None
    for pno in range(doc.page_count):
        try:
            if not _page_is_image_only(doc[pno]):
                return None
        except Exception:
            return None
        if status_cb and (pno % 5 == 0 or pno == doc.page_count - 1):
            status_cb(f"Detectando PDF de solo imagenes: {pno + 1}/{doc.page_count}")
    return list(range(doc.page_count))


def _collect_image_refs(doc, status_cb=None) -> dict:
    """Mapa xref -> {"w","h","smask","pages","rects"} en UNA sola pasada por las
    paginas (antes se re-escanearon todas las paginas por cada imagen)."""
    refs = {}
    total = doc.page_count
    for pno in range(total):
        try:
            imgs = doc[pno].get_images(full=True)
        except Exception:
            imgs = []
        for img in imgs:
            xref = img[0]
            ent = refs.get(xref)
            if ent is None:
                ent = refs[xref] = {
                    "w": int(img[2] or 0), "h": int(img[3] or 0),
                    "smask": int(img[1] or 0), "pages": [], "rects": [],
                }
            if pno not in ent["pages"]:
                ent["pages"].append(pno)
            try:
                for r in doc[pno].get_image_rects(xref):
                    ent["rects"].append(r)
            except Exception:
                pass
        if status_cb and (pno % 5 == 0 or pno == total - 1):
            status_cb(f"Indexando imagenes: pagina {pno + 1}/{total}")
    return refs


def _compress_image_to_jpeg(doc, xref: int, rect, target_dpi: int,
                            jpeg_quality: int, img_wh=None):
    """Extrae la imagen xref, la reescala segun su DPI efectivo en rect y la
    devuelve como JPEG. img_wh = (w, h) del xref si ya se conocen.
    Devuelve dict con datos o None si falla."""
    w = h = 0
    if img_wh:
        try:
            w, h = int(img_wh[0] or 0), int(img_wh[1] or 0)
        except Exception:
            w = h = 0

    pix = None
    if not (w and h):
        try:
            pix = pymupdf.Pixmap(doc, xref)
        except Exception as e:
            log_error(f"No se pudo abrir la imagen xref {xref}: {e}")
            return None
        try:
            w, h = pix.width, pix.height
        except Exception:
            return None

    if w < 8 or h < 8:
        return None

    # DPI efectivo en el rectangulo donde se muestra
    eff_dpi = 0.0
    if rect is not None and rect.width > 0 and rect.height > 0:
        dw, dh = rect.width / 72.0, rect.height / 72.0
        eff_dpi = max(w / dw, h / dh)

    scale = 1.0
    if eff_dpi > target_dpi > 0:
        scale = target_dpi / eff_dpi
    nw = max(8, int(round(w * scale)))
    nh = max(8, int(round(h * scale)))

    # Camino rapido: stream JPEG -> draft() a menor resolucion
    data = _jpeg_stream_fast(doc, xref, w, h, nw, nh, jpeg_quality)
    if data:
        return {
            "data": data, "w": w, "h": h, "eff_dpi": eff_dpi,
            "new_w": nw, "new_h": nh, "bytes_in": None, "bytes_out": len(data),
        }

    try:
        if pix is None:
            pix = pymupdf.Pixmap(doc, xref)
        if pix.colorspace is None or getattr(pix.colorspace, "n", 0) != 1:
            try:
                pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
            except Exception:
                pass

        alpha = _has_alpha(pix)
        im = _to_pil(pix)
        if im is not None:
            if alpha and im.mode not in ("RGBA", "LA", "PA"):
                im = im.convert("RGBA")
            if (nw, nh) != (w, h):
                im = im.resize((nw, nh), _pil_resample())
            data = _save_jpeg(im, jpeg_quality)  # _save_jpeg compone alpha sobre blanco
            out_w, out_h = im.width, im.height
        else:
            if scale < 1.0:
                pix2 = pymupdf.Pixmap(pix, float(nw), float(nh))
            else:
                pix2 = pix
            try:
                if alpha:
                    # Sin Pillow: componer sobre blanco via pixmap RGB
                    base = pymupdf.Pixmap(pymupdf.csRGB, pix2)
                    data = base.tobytes("jpeg", jpg_quality=jpeg_quality)
                else:
                    data = pix2.tobytes("jpeg", jpg_quality=jpeg_quality)
            except Exception:
                data = None
            out_w, out_h = pix2.width, pix2.height
            if pix2 is not pix:
                pix2 = None
        if not data:
            return None
        return {
            "data": data, "w": w, "h": h, "eff_dpi": eff_dpi,
            "new_w": out_w, "new_h": out_h, "bytes_in": None, "bytes_out": len(data),
        }
    except Exception as e:
        log_error(f"Imagen xref {xref}: {e}")
        return None
    finally:
        try:
            pix = None
        except Exception:
            pass


def _rebuild_image_only_pdf(doc, dst: Path, dpi: int, jpeg_quality: int,
                            progress_cb=None, status_cb=None) -> dict:
    """Reconstruye el PDF extrayendo cada imagen, recomprimiendola a JPEG y
    copiando los bookmarks. Devuelve estadisticas."""
    stats = {"imagenes": 0, "imagenes_total": 0, "adjuntos": 0, "js": 0,
             "meta": 0, "paginas": doc.page_count, "modo": "imagenes",
             "bookmarks": 0}

    toc = []
    try:
        toc = doc.get_toc(simple=True) or []
    except Exception as e:
        log_error(f"No se pudieron leer los bookmarks: {e}")
    stats["bookmarks"] = len(toc)
    log_info(f"PDF solo imagenes detectado: {doc.page_count} paginas, "
             f"{stats['bookmarks']} bookmarks. Reconstruyendo con JPEG.")

    out = pymupdf.open()
    done_xrefs = set()  # xrefs ya recomprimidos (evita doble proceso si se repiten)
    try:
        img_count = 0
        for pno in range(doc.page_count):
            page = doc[pno]
            try:
                imgs = page.get_images(full=True)
            except Exception:
                imgs = []
            stats["imagenes_total"] += len(imgs)

            if status_cb and (pno % 5 == 0 or pno == doc.page_count - 1):
                status_cb(f"Reconstruyendo PDF: pagina {pno + 1}/{doc.page_count}")

            # Salvaguarda: pagina sin imagenes o con texto -> se copia integra
            # (protege el modo forzado "solo imagenes" si el PDF tiene contenido)
            try:
                has_text = bool(page.get_text("text").strip())
            except Exception:
                has_text = False
            if not imgs or has_text:
                # Pagina con texto (p. ej. capa OCR): recomprimir sus imagenes
                # en el documento original para que insert_pdf copie ya
                # comprimidas, sin perder el texto.
                if has_text and imgs:
                    for img in imgs:
                        xref = img[0]
                        if xref in done_xrefs:
                            continue
                        done_xrefs.add(xref)
                        try:
                            rects = page.get_image_rects(xref)
                        except Exception:
                            rects = []
                        info = {"pages": [pno], "rects": rects,
                                "smask": img[1] if len(img) > 1 else 0}
                        try:
                            info["w"] = int(img[2] or 0)
                            info["h"] = int(img[3] or 0)
                        except Exception:
                            pass
                        try:
                            if _process_image(doc, xref, dpi, jpeg_quality,
                                              info=info):
                                stats["imagenes"] += 1
                                log_info(f"Pagina {pno + 1} imagen xref {xref}: "
                                         f"recomprimida (pagina con texto)")
                        except Exception as e:
                            log_error(f"Pagina {pno + 1} imagen xref {xref}: {e}")
                try:
                    out.insert_pdf(doc, from_page=pno, to_page=pno)
                    log_info(f"Pagina {pno + 1}: copiada integra "
                             f"({'sin imagenes' if not imgs else 'tiene texto'})")
                except Exception as e:
                    log_error(f"No se pudo copiar la pagina {pno + 1}: {e}")
                    try:
                        out.new_page(width=page.rect.width, height=page.rect.height)
                    except Exception:
                        pass
                continue

            new_page = out.new_page(width=page.rect.width, height=page.rect.height)
            for img in imgs:
                xref = img[0]
                img_count += 1
                try:
                    rects = page.get_image_rects(xref)
                except Exception:
                    rects = []
                # Rectangulo mas grande como referencia de tamano/DPI
                rect = None
                if rects:
                    rect = max(rects, key=lambda r: max(r.width, r.height))
                img_wh = None
                try:
                    img_wh = (int(img[2] or 0), int(img[3] or 0))
                except Exception:
                    pass
                res = _compress_image_to_jpeg(doc, xref, rect, dpi, jpeg_quality,
                                              img_wh=img_wh)
                if res is None:
                    log_info(f"Pagina {pno + 1} imagen xref {xref}: sin cambios "
                             f"(no recomprimible)")
                    continue
                if rect is not None and rect.width > 0 and rect.height > 0:
                    new_page.insert_image(rect, stream=res["data"],
                                          keep_proportion=True)
                else:
                    # Sin rect: ocupar toda la pagina manteniendo proporcion
                    new_page.insert_image(new_page.rect, stream=res["data"],
                                          keep_proportion=True)
                stats["imagenes"] += 1
                log_info(
                    f"Pagina {pno + 1} imagen xref {xref}: "
                    f"{res['w']}x{res['h']} ({res['eff_dpi']:.0f} dpi) -> "
                    f"{res['new_w']}x{res['new_h']} JPEG q{jpeg_quality}, "
                    f"{res['bytes_out'] / 1024:.1f} KB"
                )
                if progress_cb:
                    progress_cb(img_count, stats["imagenes_total"])

        if toc:
            try:
                out.set_toc(toc)
                log_info(f"Bookmarks copiados al nuevo PDF: {len(toc)}")
            except Exception as e:
                log_error(f"No se pudieron copiar los bookmarks: {e}")

        # Limpieza basica del documento nuevo (sin metadatos de todos modos)
        try:
            out.set_metadata({})
        except Exception:
            pass

        log_info("Guardando PDF...")
        if status_cb:
            status_cb("Guardando PDF...")
        out.save(
            str(dst),
            garbage=4,
            clean=True,
            deflate=True,
            deflate_images=True,
            use_objstms=True,
        )
    finally:
        out.close()
    return stats


def _count_javascript(doc, status_cb=None) -> int:
    """Cuenta acciones JavaScript escaneando los xref (barato, sin API dedicada)."""
    count = 0
    try:
        n = doc.xref_length()
        for i, xref in enumerate(range(1, n)):
            try:
                obj = doc.xref_object(xref, compressed=False)
            except Exception:
                continue
            if "/JavaScript" in obj or "/JS" in obj:
                count += 1
            if status_cb and i % 1000 == 999:
                status_cb(f"Limpiando documento: {i + 1}/{n} objetos")
    except Exception:
        pass
    return count


def _clean_document(doc, status_cb=None) -> dict:
    """Quita metadatos, adjuntos, JavaScript y miniaturas. Devuelve contadores."""
    stats = {"adjuntos": 0, "js": 0, "meta": 0}
    try:
        stats["adjuntos"] = doc.embfile_count()
    except Exception:
        pass
    stats["js"] = _count_javascript(doc, status_cb=status_cb)
    try:
        doc.scrub(
            attached_files=True,
            clean_pages=True,
            embedded_files=True,
            hidden_text=True,
            javascript=True,
            metadata=True,
            redactions=True,
            remove_links=False,
            reset_fields=True,
            reset_responses=True,
            thumbnails=True,
            xml_metadata=True,
        )
    except Exception as e:
        log_error(f"scrub fallo: {e}")
    try:
        md = doc.metadata or {}
        if any((md.get(k) or "").strip() for k in md if k != "format"):
            stats["meta"] = 1
    except Exception:
        pass
    return stats


def pdf_info(path: Path) -> dict:
    """Devuelve paginas, tamano, nº de imagenes unicas y adjuntos."""
    info = {"paginas": 0, "bytes": path.stat().st_size, "imagenes": 0, "adjuntos": 0}
    doc = pymupdf.open(str(path))
    try:
        info["paginas"] = doc.page_count
        xrefs = set()
        for pno in range(doc.page_count):
            for img in doc[pno].get_images(full=True):
                xrefs.add(img[0])
        info["imagenes"] = len(xrefs)
        try:
            info["adjuntos"] = doc.embfile_count()
        except Exception:
            pass
    finally:
        doc.close()
    return info


def build_output_path(src: Path, out_dir: str = "", suffix: str = "_comprimido") -> Path:
    directory = Path(out_dir) if out_dir else src.parent
    if directory.exists() and directory.is_file():
        directory = directory.parent
    directory.mkdir(parents=True, exist_ok=True)
    candidate = directory / f"{src.stem}{suffix}.pdf"
    i = 2
    while candidate.exists():
        candidate = directory / f"{src.stem}{suffix}_{i}.pdf"
        i += 1
    return candidate


def compress_pdf(src: Path, dst: Path, dpi: int, jpeg_quality: int,
                 clean: bool = True, progress_cb=None, status_cb=None,
                 image_only=None) -> dict:
    """Comprime src -> dst. Devuelve estadisticas.
    image_only: True = forzar modo solo-imagenes, False = forzar modo normal,
    None = autodetectar."""
    if pymupdf is None:
        raise RuntimeError("PyMuPDF no esta instalado. Ejecuta instalar-dependencias.bat")

    doc = pymupdf.open(str(src))
    stats = {"imagenes": 0, "imagenes_total": 0, "adjuntos": 0, "js": 0, "meta": 0,
             "modo": "normal"}
    t0 = time.monotonic()
    log_info(f"Compresion iniciada: {src} -> {dst} | dpi={dpi} jpeg={jpeg_quality} "
             f"clean={clean} image_only={image_only}")

    def _phase(msg):
        """Fase principal: va al log y a la barra de estado (sin progreso por item)."""
        log_info(msg)
        if status_cb:
            status_cb(msg)

    try:
        # Si el PDF solo contiene imagenes: extraer, recomprimir a JPEG y
        # reconstruir el documento copiando los bookmarks.
        if image_only is not False:
            _phase("Detectando tipo de PDF...")
            is_image_only = (image_only is True
                             or _image_only_pages(doc, status_cb=status_cb) is not None)
            if is_image_only:
                stats = _rebuild_image_only_pdf(
                    doc, dst, dpi, jpeg_quality,
                    progress_cb=progress_cb, status_cb=status_cb)
                log_info(f"Compresion finalizada (modo imagenes): "
                         f"{stats['imagenes']}/{stats['imagenes_total']} imagenes, "
                         f"{stats.get('bookmarks', 0)} bookmarks en "
                         f"{time.monotonic() - t0:.1f}s")
                return stats
            if image_only is None:
                log_info("PDF no es solo imagenes: modo normal")

        if clean:
            _phase("Limpiando documento...")
            c = _clean_document(doc, status_cb=status_cb)
            stats.update({k: v for k, v in c.items()})

        # Mapa xref -> paginas/rects en una sola pasada (evita O(imgs x paginas))
        _phase("Indexando imagenes...")
        refs = _collect_image_refs(doc, status_cb=status_cb)
        xrefs = list(refs.keys())
        stats["imagenes_total"] = len(xrefs)

        _phase("Recomprimiendo imagenes...")
        for i, xref in enumerate(xrefs):
            if _process_image(doc, xref, dpi, jpeg_quality, info=refs[xref]):
                stats["imagenes"] += 1
            if progress_cb:
                progress_cb(i + 1, len(xrefs))

        _phase("Guardando PDF...")
        doc.save(
            str(dst),
            garbage=4,
            clean=True,
            deflate=True,
            deflate_images=True,
            deflate_fonts=True,
            use_objstms=True,
        )
    finally:
        doc.close()
    log_info(f"Compresion finalizada (modo normal): "
             f"{stats['imagenes']}/{stats['imagenes_total']} imagenes en "
             f"{time.monotonic() - t0:.1f}s")
    return stats


# ---------------------------------------------------------------- CLI

def _cli(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="comprimir_pdf",
        description="Comprime un PDF: baja la resolucion de las imagenes y elimina elementos inutiles.",
    )
    parser.add_argument("entrada", nargs="?", help="PDF de entrada")
    parser.add_argument("salida", nargs="?", help="PDF de salida (opcional)")
    parser.add_argument("--preset", choices=PRESET_ORDER, default=None,
                        help="Preset de calidad: alta, media (defecto) o baja")
    parser.add_argument("--dpi", type=int, default=0, help="DPI maximo para imagenes (anula preset)")
    parser.add_argument("--jpeg", type=int, default=0, help="Calidad JPEG 1-100 (anula preset)")
    parser.add_argument("--sin-limpieza", action="store_true",
                        help="No quitar metadatos, adjuntos ni JavaScript")
    parser.add_argument("--solo-imagenes", action="store_true",
                        help="Forzar modo solo-imagenes (saltar el analisis)")
    parser.add_argument("--info", action="store_true",
                        help="Mostrar informacion del PDF sin comprimirlo")
    args = parser.parse_args(argv)

    if not args.entrada:
        return 2

    src = Path(args.entrada)
    if not src.is_file() or src.suffix.lower() != ".pdf":
        print(f"Error: '{src}' no es un archivo PDF valido.", file=sys.stderr)
        return 1

    if pymupdf is None:
        print("Error: PyMuPDF no esta instalado (pip install pymupdf).", file=sys.stderr)
        return 1

    if args.info:
        info = pdf_info(src)
        mb = info["bytes"] / 1e6
        print(f"{src.name}: {info['paginas']} paginas, {info['imagenes']} imagenes, "
              f"{info['adjuntos']} adjuntos, {mb:.2f} MB")
        return 0

    cfg = load_config()
    preset_key = args.preset or cfg.get("preset", "media")
    preset = PRESETS.get(preset_key, PRESETS["media"])
    dpi = args.dpi or int(cfg.get("dpi") or preset["dpi"])
    jpeg = args.jpeg or int(cfg.get("jpeg") or preset["jpeg"])
    clean = not args.sin_limpieza and bool(cfg.get("clean", True))

    if args.salida:
        dst = Path(args.salida)
        if dst.suffix.lower() != ".pdf":
            dst = dst.with_suffix(".pdf")
    else:
        out_dir = cfg.get("out_dir", "")
        if out_dir.lower().endswith(".pdf"):
            out_dir = str(Path(out_dir).parent)
        dst = build_output_path(src, out_dir)

    t0 = time.monotonic()
    try:
        stats = compress_pdf(
            src, dst, dpi=dpi, jpeg_quality=jpeg,
            clean=clean,
            progress_cb=lambda i, n: print(f"\rImagenes: {i}/{n}", end="", flush=True)
            if n else None,
            status_cb=lambda s: print(f"\n-- {s}", flush=True),
            image_only=True if args.solo_imagenes else None,
        )
    except Exception as e:
        log_error(f"CLI error {src}: {e}")
        print(f"\nError comprimiendo {src.name}: {e}", file=sys.stderr)
        return 1
    finally:
        print()

    mb_in = src.stat().st_size / 1e6
    mb_out = dst.stat().st_size / 1e6 if dst.exists() else 0
    pct = (1 - mb_out / mb_in) * 100 if mb_in else 0
    sign = "-" if pct >= 0 else "+"
    elapsed = time.monotonic() - t0
    modo = "solo imagenes (JPEG + bookmarks)" if stats.get("modo") == "imagenes" else "normal"
    print(f"OK {src.name} -> {dst}  [{modo}]")
    print(f"{mb_in:.2f} MB -> {mb_out:.2f} MB ({sign}{abs(pct):.0f}%) "
          f"| imagenes recomprimidas: {stats['imagenes']}/{stats['imagenes_total']} "
          f"| adjuntos quitados: {stats['adjuntos']} | en {elapsed:.1f}s")
    log_info(f"CLI OK {src} -> {dst}: {mb_in:.2f}->{mb_out:.2f} MB, "
             f"imgs {stats['imagenes']}/{stats['imagenes_total']}")
    return 0


# ---------------------------------------------------------------- GUI

class CompressWorker(threading.Thread):
    def __init__(self, src: Path, dst: Path, dpi: int, jpeg: int, clean: bool,
                 image_only, ui_queue: queue.Queue):
        super().__init__(daemon=True)
        self.src = src
        self.dst = dst
        self.dpi = dpi
        self.jpeg = jpeg
        self.clean = clean
        self.image_only = image_only
        self.ui_queue = ui_queue
        self.cancel_flag = threading.Event()

    def cancel(self):
        self.cancel_flag.set()

    def run(self):
        try:
            stats = compress_pdf(
                self.src, self.dst, self.dpi, self.jpeg, self.clean,
                progress_cb=lambda i, n: self.ui_queue.put(("img", (i, n)))
                if not self.cancel_flag.is_set() else None,
                status_cb=lambda s: self.ui_queue.put(("status", s))
                if not self.cancel_flag.is_set() else None,
                image_only=self.image_only,
            )
            if self.cancel_flag.is_set():
                self.ui_queue.put(("cancelled", None))
            else:
                self.ui_queue.put(("done", stats))
        except Exception as e:
            log_error(f"Worker error {self.src}: {e}\n{traceback.format_exc()}")
            self.ui_queue.put(("error", str(e)))


class App(BaseTk):
    def __init__(self):
        super().__init__()
        self.title("Comprimir PDF")
        self.geometry("720x560")
        self.minsize(620, 480)

        self.cfg = load_config()
        self.in_var = tk.StringVar()
        self.out_var = tk.StringVar()
        self.preset_var = tk.StringVar()
        self.dpi_var = tk.IntVar()
        self.jpeg_var = tk.IntVar()
        # True = el usuario movio la escala a mano; el preset no lo pisa
        self._dpi_custom = False
        self._jpeg_custom = False
        self.clean_var = tk.BooleanVar(value=True)
        self.same_dir_var = tk.BooleanVar(value=False)
        self.image_only_var = tk.BooleanVar(value=False)
        self.ui_queue: queue.Queue = queue.Queue()
        self.worker: CompressWorker | None = None
        self._last_result = None  # (src, dst)

        self._build_ui()
        self._apply_config()
        self._set_window_icon()
        self.after(100, self._poll_ui_queue)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- UI ----------
    def _build_ui(self):
        pad = {"padx": 8, "pady": 4}

        files = ttk.LabelFrame(self, text="Archivos", padding=6)
        files.pack(fill="x", **pad)

        ttk.Label(files, text="Entrada:").grid(row=0, column=0, sticky="w")
        self.in_entry = ttk.Entry(files, textvariable=self.in_var, width=60)
        self.in_entry.grid(row=0, column=1, sticky="we", padx=4)
        ttk.Button(files, text="Examinar...", command=self._choose_input).grid(row=0, column=2)

        ttk.Label(files, text="Salida:").grid(row=1, column=0, sticky="w")
        self.out_entry = ttk.Entry(files, textvariable=self.out_var, width=60)
        self.out_entry.grid(row=1, column=1, sticky="we", padx=4)
        self.out_btn = ttk.Button(files, text="Examinar...", command=self._choose_output)
        self.out_btn.grid(row=1, column=2)
        files.columnconfigure(1, weight=1)

        opts = ttk.LabelFrame(self, text="Opciones", padding=6)
        opts.pack(fill="x", **pad)

        row1 = ttk.Frame(opts)
        row1.pack(fill="x", pady=2)
        ttk.Label(row1, text="Calidad:").pack(side="left")
        self.preset_box = ttk.Combobox(
            row1, textvariable=self.preset_var, state="readonly", width=30,
            values=[PRESETS[k]["label"] for k in PRESET_ORDER] + ["Personalizado"],
        )
        self.preset_box.pack(side="left", padx=6)
        self.preset_box.bind("<<ComboboxSelected>>", self._on_preset_change)

        ttk.Label(row1, text="DPI imagenes:").pack(side="left", padx=(16, 0))
        self.dpi_scale = ttk.Scale(row1, from_=60, to=300, variable=self.dpi_var,
                                   orient="horizontal", length=110)
        self.dpi_scale.pack(side="left", padx=4)
        ttk.Label(row1, textvariable=self.dpi_var, width=4).pack(side="left")

        ttk.Label(row1, text="JPEG:").pack(side="left", padx=(16, 0))
        self.jpeg_scale = ttk.Scale(row1, from_=30, to=95, variable=self.jpeg_var,
                                    orient="horizontal", length=90)
        self.jpeg_scale.pack(side="left", padx=4)
        ttk.Label(row1, textvariable=self.jpeg_var, width=3).pack(side="left")
        # Arrastre manual de las escalas = valores personalizados
        def _mark_custom(var_name):
            setattr(self, var_name, True)
            self.preset_var.set("Personalizado")
        self.dpi_scale.bind("<ButtonRelease-1>", lambda e: _mark_custom("_dpi_custom"))
        self.dpi_scale.bind("<KeyRelease>", lambda e: _mark_custom("_dpi_custom"))
        self.jpeg_scale.bind("<ButtonRelease-1>", lambda e: _mark_custom("_jpeg_custom"))
        self.jpeg_scale.bind("<KeyRelease>", lambda e: _mark_custom("_jpeg_custom"))

        row2 = ttk.Frame(opts)
        row2.pack(fill="x", pady=2)
        ttk.Checkbutton(row2, text="Quitar metadatos, adjuntos y JavaScript",
                        variable=self.clean_var).pack(side="left")
        ttk.Checkbutton(row2, text="Guardar como <nombre>-comprimido.pdf junto al original",
                        variable=self.same_dir_var,
                        command=self._on_same_dir_change).pack(side="left", padx=(16, 0))
        ttk.Checkbutton(row2, text="PDF de solo imágenes (saltar análisis)",
                        variable=self.image_only_var).pack(side="left", padx=(16, 0))
        ttk.Label(row2, text="(0 en DPI/JPEG = valor del preset)",
                  foreground="#666").pack(side="right")

        prog = ttk.LabelFrame(self, text="Progreso", padding=6)
        prog.pack(fill="x", **pad)
        self.progress = ttk.Progressbar(prog, mode="determinate", maximum=100)
        self.progress.pack(fill="x")
        self.img_lbl = ttk.Label(prog, text="Imagenes: -/-")
        self.img_lbl.pack(anchor="w", pady=(2, 0))

        bot = ttk.Frame(self, padding=8)
        bot.pack(fill="x")
        self.start_btn = ttk.Button(bot, text="Comprimir", command=self._start)
        self.start_btn.pack(side="left")
        self.cancel_btn = ttk.Button(bot, text="Cancelar", command=self._cancel,
                                     state="disabled")
        self.cancel_btn.pack(side="left", padx=8)
        self.open_btn = ttk.Button(bot, text="Abrir PDF comprimido",
                                   command=self._open_output)
        self.open_btn.pack(side="right")
        self.open_dir_btn = ttk.Button(bot, text="Abrir carpeta", command=self._open_folder)
        self.open_dir_btn.pack(side="right", padx=8)

        self.result_lbl = ttk.Label(self, text="", anchor="w", padding=(8, 0))
        self.result_lbl.pack(fill="x")

        self.status_bar = ttk.Label(self, text="Listo", anchor="w",
                                    relief="sunken", padding=(6, 3))
        self.status_bar.pack(side="bottom", fill="x")

        # Menu contextual (clic derecho en cualquier parte)
        self.menu = tk.Menu(self, tearoff=0)
        self.menu.add_command(label="Pegar ruta de entrada", command=self._paste_input)
        self.menu.add_command(label="Examinar PDF de entrada...", command=self._choose_input)
        self.menu.add_separator()
        self.menu.add_command(label="Abrir carpeta de entrada", command=lambda: self._open_side("in"))
        self.menu.add_command(label="Abrir carpeta de salida", command=lambda: self._open_side("out"))
        self.menu.add_command(label="Abrir PDF comprimido", command=self._open_output)
        self.menu.add_separator()
        self.menu.add_command(label="Limpiar campos", command=self._clear_fields)
        self.menu.add_command(label="Acerca de", command=self._about)
        self.bind("<Button-3>", self._popup_menu)
        self.bind_all("<Button-3>", self._popup_menu)

        if HAS_DND:
            try:
                self.drop_target_register(DND_FILES)
                self.dnd_bind("<<Drop>>", self._on_drop)
            except Exception as e:
                log_error(f"DnD no disponible: {e}")

    # ---------- icono ----------
    def _set_window_icon(self):
        for name in ("App.ico", "app.ico", "icon.ico"):
            p = APP_DIR / name
            if p.is_file():
                try:
                    self.iconbitmap(str(p))
                except Exception as e:
                    log_error(f"No se pudo aplicar el icono de ventana: {e}")
                return

    # ---------- config ----------
    def _preset_key_for_label(self, label: str) -> str:
        for k in PRESET_ORDER:
            if PRESETS[k]["label"] == label:
                return k
        return "media"

    def _apply_config(self):
        key = self.cfg.get("preset", "media")
        if key not in PRESETS:
            key = "media"
        # Valores guardados != 0 = personalizados por el usuario
        self._dpi_custom = bool(int(self.cfg.get("dpi") or 0))
        self._jpeg_custom = bool(int(self.cfg.get("jpeg") or 0))
        if self._dpi_custom or self._jpeg_custom:
            self.preset_var.set("Personalizado")
        else:
            self.preset_var.set(PRESETS[key]["label"])
        dpi = int(self.cfg.get("dpi") or PRESETS[key]["dpi"])
        jpeg = int(self.cfg.get("jpeg") or PRESETS[key]["jpeg"])
        self.dpi_var.set(dpi)
        self.jpeg_var.set(jpeg)
        self.clean_var.set(bool(self.cfg.get("clean", True)))
        self.same_dir_var.set(bool(self.cfg.get("same_dir", False)))
        self.image_only_var.set(bool(self.cfg.get("image_only", False)))
        self.out_var.set(self.cfg.get("out_dir", ""))
        self._on_same_dir_change()

    def _on_preset_change(self, event=None):
        label = self.preset_var.get()
        if label == "Personalizado":
            # El usuario lo eligio a mano: conservar los valores actuales
            self._dpi_custom = True
            self._jpeg_custom = True
            return
        key = self._preset_key_for_label(label)
        p = PRESETS[key]
        # El preset manda: repone DPI/JPEG y limpia la marca de personalizado
        self.dpi_var.set(int(p["dpi"]))
        self.jpeg_var.set(int(p["jpeg"]))
        self._dpi_custom = False
        self._jpeg_custom = False

    def _collect_config(self) -> dict:
        key = self._preset_key_for_label(self.preset_var.get())
        cfg = dict(self.cfg)
        cfg["preset"] = key
        # 0 = heredar del preset; solo se guarda valor si el usuario lo toco
        cfg["dpi"] = int(self.dpi_var.get()) if self._dpi_custom else 0
        cfg["jpeg"] = int(self.jpeg_var.get()) if self._jpeg_custom else 0
        cfg["clean"] = bool(self.clean_var.get())
        cfg["same_dir"] = bool(self.same_dir_var.get())
        cfg["image_only"] = bool(self.image_only_var.get())
        out_val = self.out_var.get().strip()
        if out_val.lower().endswith(".pdf"):
            out_val = str(Path(out_val).parent)
        cfg["out_dir"] = out_val
        return cfg

    # ---------- archivos ----------
    def _choose_input(self):
        path = filedialog.askopenfilename(
            title="Seleccionar PDF",
            filetypes=[("PDF", "*.pdf"), ("Todos", "*.*")],
        )
        if path:
            self.in_var.set(path)
            self._autofill_output()

    def _choose_output(self):
        path = filedialog.asksaveasfilename(
            title="Guardar PDF comprimido como",
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
        )
        if path:
            self.out_var.set(path)

    def _out_dir(self) -> str:
        d = self.cfg.get("out_dir", "")
        if d.lower().endswith(".pdf"):
            d = str(Path(d).parent)
        return d

    def _auto_output(self, sp: Path) -> Path:
        if self.same_dir_var.get():
            return build_output_path(sp, "", suffix="-comprimido")
        return build_output_path(sp, self._out_dir())

    def _on_same_dir_change(self):
        disabled = self.same_dir_var.get()
        state = "disabled" if disabled else "normal"
        self.out_entry.config(state=state)
        self.out_btn.config(state=state)
        src = self.in_var.get().strip()
        if src:
            self._autofill_output()

    def _autofill_output(self):
        src = self.in_var.get().strip()
        if not src:
            return
        sp = Path(src)
        cur = self.out_var.get().strip()
        # Regenerar si la salida esta vacia o sigue siendo la anterior automatica
        cstem = Path(cur).stem if cur.lower().endswith(".pdf") else ""
        auto = (cstem.startswith(sp.stem + "_comprimido")
                or cstem.startswith(sp.stem + "-comprimido"))
        if not cur or auto:
            self.out_var.set(str(self._auto_output(sp)))

    def _on_drop(self, event):
        raw = event.data
        paths = []
        for m in re.finditer(r'"([^"]+)"|\{([^}]+)\}|(\S+)', raw):
            paths.append(Path(m.group(1) or m.group(2) or m.group(3)))
        for p in paths:
            p = Path(p)
            if p.is_dir():
                pdfs = sorted(p.glob("*.pdf")) + sorted(p.glob("*.PDF"))
                if pdfs:
                    self.in_var.set(str(pdfs[0]))
                    self._autofill_output()
                    break
            elif p.suffix.lower() == ".pdf" and p.is_file():
                self.in_var.set(str(p))
                self._autofill_output()
                break

    # ---------- acciones ----------
    def _params(self):
        src_s = self.in_var.get().strip()
        if not src_s or not Path(src_s).is_file():
            messagebox.showwarning("Sin entrada", "Selecciona un archivo PDF de entrada valido.")
            return None
        src = Path(src_s)
        if src.suffix.lower() != ".pdf":
            messagebox.showwarning("Entrada invalida", "El archivo de entrada debe ser un PDF.")
            return None

        if self.same_dir_var.get():
            dst = build_output_path(src, "", suffix="-comprimido")
        else:
            out_s = self.out_var.get().strip()
            if out_s:
                dst = Path(out_s)
                if dst.suffix.lower() != ".pdf":
                    dst = dst.with_suffix(".pdf")
                if dst.resolve() == src.resolve():
                    messagebox.showwarning("Salida invalida",
                                           "La salida no puede ser el mismo archivo que la entrada.")
                    return None
            else:
                dst = build_output_path(src, self._out_dir())

        cfg = self._collect_config()
        dpi = int(cfg.get("dpi") or PRESETS[cfg["preset"]]["dpi"])
        jpeg = int(cfg.get("jpeg") or PRESETS[cfg["preset"]]["jpeg"])
        clean = bool(cfg.get("clean", True))
        image_only = True if cfg.get("image_only") else None
        return src, dst, dpi, jpeg, clean, image_only

    def _start(self):
        if self.worker and self.worker.is_alive():
            return
        params = self._params()
        if params is None:
            return
        src, dst, dpi, jpeg, clean, image_only = params
        if dst.exists():
            if not messagebox.askyesno(
                "Sobrescribir",
                f"'{dst.name}' ya existe.\n\nSe sobrescribira. Continuar?",
            ):
                return

        self.cfg = self._collect_config()
        save_config(self.cfg)

        self.worker = CompressWorker(src, dst, dpi, jpeg, clean, image_only,
                                     self.ui_queue)
        self.worker.start()
        self.start_btn.config(state="disabled")
        self.cancel_btn.config(state="normal")
        self.progress["value"] = 0
        self.img_lbl.config(text="Imagenes: 0/-")
        self.result_lbl.config(text="")
        self._set_status(f"Comprimiendo {src.name}...")

    def _cancel(self):
        if self.worker:
            self.worker.cancel()
            self._set_status("Cancelando...")

    def _set_status(self, msg: str):
        self.status_bar.config(text=msg)

    def _open_output(self):
        dst = self.out_var.get().strip()
        if dst and Path(dst).is_file():
            os.startfile(str(Path(dst).resolve()))
        elif self._last_result:
            os.startfile(str(self._last_result[1]))
        else:
            messagebox.showinfo("Abrir PDF", "Todavia no hay un PDF comprimido generado.")

    def _open_folder(self):
        dst = self.out_var.get().strip()
        folder = Path(dst).parent if dst else (Path(self.in_var.get().strip()).parent
                                             if self.in_var.get().strip() else APP_DIR)
        os.startfile(str(folder))

    def _open_side(self, side: str):
        var = self.in_var if side == "in" else self.out_var
        p = var.get().strip()
        folder = Path(p).parent if p else (Path(self.in_var.get().strip()).parent
                                           if self.in_var.get().strip() else APP_DIR)
        os.startfile(str(folder))

    def _clear_fields(self):
        self.in_var.set("")
        self.out_var.set("")
        self.result_lbl.config(text="")

    def _paste_input(self):
        try:
            txt = self.clipboard_get().strip().strip('"')
        except Exception:
            return
        if txt.lower().endswith(".pdf") and Path(txt).is_file():
            self.in_var.set(txt)
            self._autofill_output()

    def _popup_menu(self, event):
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _about(self):
        messagebox.showinfo(
            "Acerca de",
            "Comprimir PDF\n\n"
            "Recomprime imagenes a menor resolucion y elimina metadatos,\n"
            "adjuntos y JavaScript. Motor: PyMuPDF.\n\n"
            "Gerardo.Castro.Mtz",
        )

    def _on_close(self):
        if self.worker and self.worker.is_alive():
            if not messagebox.askyesno("Salir", "Hay una compresion en curso. ¿Cancelar y salir?"):
                return
            self.worker.cancel()
            self.worker.join(timeout=5)
        self.destroy()

    # ---------- polling UI ----------
    def _poll_ui_queue(self):
        try:
            while True:
                kind, payload = self.ui_queue.get_nowait()
                try:
                    self._handle_ui_event(kind, payload)
                except Exception as e:
                    log_error(f"Error en evento UI '{kind}': {e}")
        except queue.Empty:
            pass
        except Exception as e:
            log_error(f"Error en _poll_ui_queue: {e}")
        self.after(100, self._poll_ui_queue)

    def _handle_ui_event(self, kind, payload):
        if kind == "img":
            i, n = payload
            if n:
                pct = min(99, int(i / n * 100))
                self.progress["value"] = pct
                self.img_lbl.config(text=f"Imagenes: {i}/{n}")
                self._set_status(f"Procesando imagenes {i}/{n}...")
        elif kind == "status":
            self._set_status(str(payload))
        elif kind == "done":
            stats = payload
            if self.worker is not None:
                src, dst = self.worker.src, self.worker.dst
            else:
                src = Path(self.in_var.get().strip())
                dst = Path(self.out_var.get().strip() or build_output_path(
                    src, "", suffix="-comprimido" if self.same_dir_var.get() else ""))
            self.progress["value"] = 100
            self.img_lbl.config(text=f"Imagenes: {stats['imagenes_total']}/{stats['imagenes_total']}")
            self._last_result = (src, dst)
            try:
                mb_in = src.stat().st_size / 1e6
                mb_out = dst.stat().st_size / 1e6
                pct = (1 - mb_out / mb_in) * 100 if mb_in else 0
                sign = "-" if pct >= 0 else "+"
                modo = "imagenes" if stats.get("modo") == "imagenes" else "normal"
                self.result_lbl.config(
                    text=f"{mb_in:.2f} MB -> {mb_out:.2f} MB  ({sign}{abs(pct):.0f}%)   "
                         f"|   modo: {modo}   "
                         f"|   imagenes: {stats['imagenes']}/{stats['imagenes_total']}   "
                         f"|   adjuntos quitados: {stats['adjuntos']}"
                )
                self._set_status(f"Listo: {dst.name}")
                log_info(
                    f"GUI OK {src} -> {dst}: {mb_in:.2f}->{mb_out:.2f} MB, "
                    f"imgs {stats['imagenes']}/{stats['imagenes_total']}, "
                    f"adjuntos {stats['adjuntos']}, js {stats['js']}, meta {stats['meta']}"
                )
            except Exception as e:
                log_error(f"No se pudo leer tamano final: {e}")
                self._set_status("Finalizado")
        elif kind == "error":
            self._set_status(f"ERROR: {payload}")
            messagebox.showerror("Error al comprimir", str(payload)[:400])
        elif kind == "cancelled":
            self._set_status("Cancelado")
        elif kind in ("finished",):
            self.start_btn.config(state="normal")
            self.cancel_btn.config(state="disabled")

    # 'done'/'error'/'cancelled' deben re-habilitar botones
    def _handle_ui_event_done(self, kind, payload):
        pass


def _wrap_events(app: App):
    """Re-habilita botones tras cualquier evento terminal."""
    orig = app._handle_ui_event

    def wrapped(kind, payload):
        orig(kind, payload)
        if kind in ("done", "error", "cancelled"):
            app.start_btn.config(state="normal")
            app.cancel_btn.config(state="disabled")
    app._handle_ui_event = wrapped


def main():
    # Modo CLI si hay argumentos
    if len(sys.argv) > 1:
        sys.exit(_cli(sys.argv[1:]))

    if pymupdf is None:
        # Sin PyMuPDF: avisar y salir (o mostrar GUI con aviso?)
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                "Comprimir PDF",
                "PyMuPDF no esta instalado.\nEjecuta instalar-dependencias.bat primero.",
            )
            root.destroy()
        except Exception:
            pass
        sys.exit(1)

    set_app_user_model_id()
    app = App()
    _wrap_events(app)
    app.mainloop()


if __name__ == "__main__":
    main()
