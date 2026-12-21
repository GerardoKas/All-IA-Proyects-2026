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
APP_DIR = Path(os.environ.get("PDFCOMPRESSOR_APP_DIR", Path(__file__).resolve().parent))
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


def excepthook(exc_type, exc, tb):
    logging.error("CRASH no controlado", exc_info=(exc_type, exc, tb))


sys.excepthook = excepthook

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


def _process_image(doc, xref: int, target_dpi: int, jpeg_quality: int) -> bool:
    """Recomprime la imagen xref si su DPI efectivo supera target_dpi. Devuelve True si la toco."""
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

        w, h = pix.width, pix.height
        if w < 8 or h < 8:
            return False

        # DPI efectivo: peor caso entre todas las paginas donde se usa
        eff_dpi = 0.0
        for pno in range(doc.page_count):
            try:
                rects = doc[pno].get_image_rects(xref)
            except Exception:
                rects = []
            for r in rects:
                if r.width <= 0 or r.height <= 0:
                    continue
                dw, dh = r.width / 72.0, r.height / 72.0  # pulgadas
                if dw > 0 and dh > 0:
                    eff_dpi = max(eff_dpi, w / dw, h / dh)
        if eff_dpi <= 0 or eff_dpi <= target_dpi:
            return False  # ya esta por debajo del objetivo

        scale = target_dpi / eff_dpi
        nw = max(8, int(round(w * scale)))
        nh = max(8, int(round(h * scale)))
        if nw >= w and nh >= h:
            return False

        alpha = _has_alpha(pix)
        im = _to_pil(pix)
        if im is not None:
            if alpha and im.mode not in ("RGBA", "LA", "PA"):
                im = im.convert("RGBA")
            im = im.resize((nw, nh), _pil_lanczos())
            data = _save_png(im) if alpha else _save_jpeg(im, jpeg_quality)
        else:
            pix2 = pymupdf.Pixmap(pix, float(nw), float(nh))
            data = pix2.tobytes("png" if alpha else "jpeg", jpg_quality=jpeg_quality)
            pix2 = None

        if not data:
            return False

        # Reemplazar en la primera pagina que referencia la imagen (xref es global)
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


_PIL_LANCZOS = None


def _pil_lanczos():
    global _PIL_LANCZOS
    if _PIL_LANCZOS is None:
        try:
            from PIL import Image
            _PIL_LANCZOS = Image.LANCZOS
        except Exception:
            _PIL_LANCZOS = 1
    return _PIL_LANCZOS


def _count_javascript(doc) -> int:
    """Cuenta acciones JavaScript escaneando los xref (barato, sin API dedicada)."""
    count = 0
    try:
        for xref in range(1, doc.xref_length()):
            try:
                obj = doc.xref_object(xref, compressed=False)
            except Exception:
                continue
            if "/JavaScript" in obj or "/JS" in obj or "/JavaScript" in obj:
                count += 1
    except Exception:
        pass
    return count


def _clean_document(doc) -> dict:
    """Quita metadatos, adjuntos, JavaScript y miniaturas. Devuelve contadores."""
    stats = {"adjuntos": 0, "js": 0, "meta": 0}
    try:
        stats["adjuntos"] = doc.embfile_count()
    except Exception:
        pass
    stats["js"] = _count_javascript(doc)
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
                 clean: bool = True, progress_cb=None) -> dict:
    """Comprime src -> dst. Devuelve estadisticas."""
    if pymupdf is None:
        raise RuntimeError("PyMuPDF no esta instalado. Ejecuta instalar-dependencias.bat")

    doc = pymupdf.open(str(src))
    stats = {"imagenes": 0, "imagenes_total": 0, "adjuntos": 0, "js": 0, "meta": 0}
    try:
        if clean:
            c = _clean_document(doc)
            stats.update({k: v for k, v in c.items()})

        # Xrefs unicos de imagen en todo el documento
        xrefs = []
        seen = set()
        for pno in range(doc.page_count):
            try:
                imgs = doc[pno].get_images(full=True)
            except Exception:
                imgs = []
            for img in imgs:
                x = img[0]
                if x not in seen:
                    seen.add(x)
                    xrefs.append(x)
        stats["imagenes_total"] = len(xrefs)

        for i, xref in enumerate(xrefs):
            if _process_image(doc, xref, dpi, jpeg_quality):
                stats["imagenes"] += 1
            if progress_cb:
                progress_cb(i + 1, len(xrefs))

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
    print(f"OK {src.name} -> {dst}")
    print(f"{mb_in:.2f} MB -> {mb_out:.2f} MB ({sign}{abs(pct):.0f}%) "
          f"| imagenes recomprimidas: {stats['imagenes']}/{stats['imagenes_total']} "
          f"| adjuntos quitados: {stats['adjuntos']} | en {elapsed:.1f}s")
    log_info(f"CLI OK {src} -> {dst}: {mb_in:.2f}->{mb_out:.2f} MB, "
             f"imgs {stats['imagenes']}/{stats['imagenes_total']}")
    return 0


# ---------------------------------------------------------------- GUI

class CompressWorker(threading.Thread):
    def __init__(self, src: Path, dst: Path, dpi: int, jpeg: int, clean: bool, ui_queue: queue.Queue):
        super().__init__(daemon=True)
        self.src = src
        self.dst = dst
        self.dpi = dpi
        self.jpeg = jpeg
        self.clean = clean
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
        self.clean_var = tk.BooleanVar(value=True)
        self.same_dir_var = tk.BooleanVar(value=False)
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
            values=[PRESETS[k]["label"] for k in PRESET_ORDER],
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

        row2 = ttk.Frame(opts)
        row2.pack(fill="x", pady=2)
        ttk.Checkbutton(row2, text="Quitar metadatos, adjuntos y JavaScript",
                        variable=self.clean_var).pack(side="left")
        ttk.Checkbutton(row2, text="Guardar como <nombre>-comprimido.pdf junto al original",
                        variable=self.same_dir_var,
                        command=self._on_same_dir_change).pack(side="left", padx=(16, 0))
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
        self.preset_var.set(PRESETS[key]["label"])
        dpi = int(self.cfg.get("dpi") or PRESETS[key]["dpi"])
        jpeg = int(self.cfg.get("jpeg") or PRESETS[key]["jpeg"])
        self.dpi_var.set(dpi)
        self.jpeg_var.set(jpeg)
        self.clean_var.set(bool(self.cfg.get("clean", True)))
        self.same_dir_var.set(bool(self.cfg.get("same_dir", False)))
        self.out_var.set(self.cfg.get("out_dir", ""))
        self._on_same_dir_change()

    def _on_preset_change(self, event=None):
        key = self._preset_key_for_label(self.preset_var.get())
        p = PRESETS[key]
        # Solo pisar DPI/JPEG si el usuario no los personalizo (0 = heredado)
        self.dpi_var.set(int(self.cfg.get("dpi") or p["dpi"]))
        self.jpeg_var.set(int(self.cfg.get("jpeg") or p["jpeg"]))

    def _collect_config(self) -> dict:
        key = self._preset_key_for_label(self.preset_var.get())
        cfg = dict(self.cfg)
        cfg["preset"] = key
        cfg["dpi"] = int(self.dpi_var.get())
        cfg["jpeg"] = int(self.jpeg_var.get())
        cfg["clean"] = bool(self.clean_var.get())
        cfg["same_dir"] = bool(self.same_dir_var.get())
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
        return src, dst, dpi, jpeg, clean

    def _start(self):
        if self.worker and self.worker.is_alive():
            return
        params = self._params()
        if params is None:
            return
        src, dst, dpi, jpeg, clean = params
        if dst.exists():
            if not messagebox.askyesno(
                "Sobrescribir",
                f"'{dst.name}' ya existe.\n\nSe sobrescribira. Continuar?",
            ):
                return

        self.cfg = self._collect_config()
        save_config(self.cfg)

        self.worker = CompressWorker(src, dst, dpi, jpeg, clean, self.ui_queue)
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
                self.result_lbl.config(
                    text=f"{mb_in:.2f} MB -> {mb_out:.2f} MB  ({sign}{abs(pct):.0f}%)   "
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
