import gc
import io
import json
import logging
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageFilter, ImageOps, ImageStat, ImageTk
from PyPDF2 import PdfReader, PdfWriter
from pdf2image import convert_from_bytes, convert_from_path

# pdf2image lanza poppler (pdftoppm/pdfinfo) con Popen sin ocultar la consola;
# en Windows eso hace parpadear una ventana de CLI en cada lote de miniaturas.
if os.name == "nt":
    try:
        import pdf2image.pdf2image as _pdf2image_mod

        _orig_popen = _pdf2image_mod.Popen

        def _popen_no_window(*args, **kwargs):
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            kwargs.setdefault("startupinfo", startupinfo)
            kwargs.setdefault(
                "creationflags", getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            )
            return _orig_popen(*args, **kwargs)

        _pdf2image_mod.Popen = _popen_no_window
    except Exception:
        pass
from ttkwidgets import CheckboxTreeview

try:
    import pymupdf as fitz

    HAS_FITZ = True
except ImportError:
    try:
        import fitz

        HAS_FITZ = True
    except ImportError:
        fitz = None
        HAS_FITZ = False

# OCR de páginas sin capa de texto (p. ej. portadillas rasterizadas) usando
# el OCR integrado de Windows (Windows.Media.Ocr) vía proyecciones winrt.
try:
    import asyncio

    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

    HAS_OCR = True
except Exception:
    HAS_OCR = False

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    HAS_DND = True
except ImportError:
    DND_FILES = None
    TkinterDnD = None
    HAS_DND = False


LOGGER = logging.getLogger("pdf_editor")


def _get_app_dir():
    """Carpeta de la aplicación (junto al .exe)."""
    env_dir = os.environ.get("APP_DIR") or os.environ.get("PDFEDITOR_APP_DIR")
    if env_dir:
        return env_dir
    script_dir = os.path.dirname(os.path.abspath(__file__))
    if os.path.basename(script_dir) == "_runtime":
        return os.path.dirname(script_dir)
    return script_dir


def _setup_logging():
    """Configurar pdf_editor.log en la carpeta de la app (se reescribe en cada inicio)."""
    try:
        handler = logging.FileHandler(
            os.path.join(_get_app_dir(), "pdf_editor.log"), mode="w", encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        LOGGER.addHandler(handler)
        LOGGER.setLevel(logging.INFO)
    except Exception:
        pass


async def _ocr_png_bytes(png_bytes):
    """OCR de una imagen PNG en memoria con Windows.Media.Ocr.

    Devuelve {"text": str, "words": [{text,x,y,w,h}], "pw": px_w, "ph": px_h}
    donde las coordenadas de las palabras están en píxeles de la imagen.
    """
    empty = {"text": "", "words": [], "pw": 0, "ph": 0}
    stream = InMemoryRandomAccessStream()
    try:
        writer = DataWriter(stream)
        writer.write_bytes(png_bytes)
        await writer.store_async()
        await writer.flush_async()
        stream.seek(0)
        decoder = await BitmapDecoder.create_async(stream)
        bitmap = await decoder.get_software_bitmap_async()
        engine = OcrEngine.try_create_from_user_profile_languages()
        if engine is None:
            return empty
        result = await engine.recognize_async(bitmap)
        words = []
        for line in result.lines:
            for wd in line.words:
                try:
                    r = wd.bounding_rect
                    # Tupla compacta: (texto, x, y, w, h) en píxeles
                    words.append((
                        wd.text or "",
                        float(r.x), float(r.y),
                        float(r.width), float(r.height),
                    ))
                except Exception:
                    continue
        try:
            pw = int(bitmap.pixel_width)
            ph = int(bitmap.pixel_height)
        except Exception:
            pw = ph = 0
        return {"text": result.text or "", "words": words, "pw": pw, "ph": ph}
    except Exception:
        return empty
    finally:
        try:
            stream.close()
        except Exception:
            pass


# Opciones de pre-procesado OCR (Ajustes de OCR en el menu Herramientas)
OCR_SHARPEN_PRESETS = {
    "off": None,
    "suave": {"radius": 1.5, "percent": 120, "threshold": 2},
    "medio": {"radius": 2.0, "percent": 150, "threshold": 3},
    "fuerte": {"radius": 3.0, "percent": 200, "threshold": 4},
}
OCR_THRESHOLD_OPTIONS = ["otsu", "off", "100", "120", "140", "160", "180", "200"]
OCR_PRESETS = {
    "Rapido": {"dpi": 150, "gray": True, "contrast": 0, "sharpen": "off", "threshold": "otsu"},
    "Medio": {"dpi": 200, "gray": True, "contrast": 1, "sharpen": "suave", "threshold": "otsu"},
    "Lento": {"dpi": 300, "gray": True, "contrast": 1, "sharpen": "medio", "threshold": "otsu"},
}
OCR_DEFAULTS = dict(OCR_PRESETS["Medio"])


def _otsu_threshold(gray):
    """Umbral de Otsu sobre un histograma de 256 niveles (imagen 'L')."""
    hist = gray.histogram()
    total = sum(hist)
    if total == 0:
        return 128
    sum_total = sum(i * c for i, c in enumerate(hist))
    sum_b = 0.0
    weight_b = 0
    best_t, best_var = 128, -1.0
    for t in range(256):
        weight_b += hist[t]
        if weight_b == 0:
            continue
        weight_f = total - weight_b
        if weight_f == 0:
            break
        sum_b += t * hist[t]
        mean_b = sum_b / weight_b
        mean_f = (sum_total - sum_b) / weight_f
        var_between = weight_b * weight_f * (mean_b - mean_f) ** 2
        if var_between > best_var:
            best_var = var_between
            best_t = t
    return best_t


def _preprocess_for_ocr(png_bytes, opts=None):
    """Pre-procesado de la imagen de página para mejorar el OCR según opts:

    opts: {"gray": bool, "contrast": int (cutoff %), "sharpen": "off|suave|
           medio|fuerte", "threshold": "otsu|off|<0-255>"}
    Devuelve PNG; si algo falla, devuelve los bytes originales sin tocar.
    """
    opts = opts or OCR_DEFAULTS
    try:
        img = Image.open(io.BytesIO(png_bytes))
        if opts.get("gray", True):
            img = img.convert("L")
        cutoff = int(opts.get("contrast", 0) or 0)
        if cutoff > 0:
            img = ImageOps.autocontrast(img, cutoff=cutoff)
        sharpen = OCR_SHARPEN_PRESETS.get(str(opts.get("sharpen", "off")))
        if sharpen:
            img = img.filter(ImageFilter.UnsharpMask(**sharpen))
        thr = opts.get("threshold", "otsu")
        if str(thr) == "otsu":
            threshold = _otsu_threshold(img.convert("L"))
            img = img.convert("L").point(
                lambda p: 0 if p < threshold else 255, mode="L"
            )
        elif str(thr) != "off":
            try:
                t = int(thr)
                img = img.convert("L").point(
                    lambda p: 0 if p < t else 255, mode="L"
                )
            except (TypeError, ValueError):
                pass
        out = io.BytesIO()
        img.save(out, "PNG")
        return out.getvalue()
    except Exception as e:
        LOGGER.error("Pre-procesado OCR fallo, se usa imagen original: %s", e)
        return png_bytes


async def _ocr_jobs(jobs, progress_cb=None):
    """OCR de una lista de (page_idx, png_bytes); devuelve {idx: resultado}.

    progress_cb(idx, hechas_en_lote, total_lote) se llama tras cada página.
    """
    results = {}
    total = len(jobs)
    for n, (idx, png_bytes) in enumerate(jobs):
        results[idx] = await _ocr_png_bytes(png_bytes)
        if progress_cb is not None:
            try:
                progress_cb(idx, n + 1, total)
            except Exception:
                pass
    return results


def _insert_invisible_text(page, text, fontsize=10.0):
    """Inserta texto como capa OCR invisible (render_mode=3): extraíble pero no visible.

    Devuelve el número de líneas insertadas. El texto se escribe línea a línea
    desde arriba para que no se pierda aunque exceda la página.
    """
    if not text or not text.strip():
        return 0
    rect = page.rect
    x = rect.x0 + 4
    y = rect.y0 + 4
    max_y = rect.y1 - 4
    leading = fontsize * 1.25
    inserted = 0

    # Trocear líneas largas para que no se salgan del área visible
    chunks = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        while len(line) > 110:
            cut = line.rfind(" ", 0, 110)
            if cut <= 0:
                cut = 110
            chunks.append(line[:cut].strip())
            line = line[cut:].strip()
        if line:
            chunks.append(line)

    for line in chunks:
        if y + leading > max_y:
            break
        try:
            page.insert_text(
                (x, y), line, fontsize=fontsize, fontname="helv", render_mode=3
            )
            inserted += 1
        except Exception:
            pass
        y += leading
    return inserted


def _insert_ocr_words(page, entry):
    """Inserta el texto OCR palabra a palabra en su posición real (capa invisible).

    entry: {"text":..., "words":[{text,x,y,w,h}], "pw":px_w, "ph":px_h}
    Las coordenadas de words están en píxeles de la imagen renderizada;
    se escalan a puntos PDF con page.rect / (pw, ph).
    Devuelve el número de palabras insertadas.
    """
    words = entry.get("words") or []
    pw, ph = entry.get("pw") or 0, entry.get("ph") or 0
    if not words or not pw or not ph:
        return _insert_invisible_text(page, entry.get("text", ""))

    rect = page.rect
    sx = rect.width / pw
    sy = rect.height / ph
    inserted = 0
    for w in words:
        # w = (texto, x, y, w, h) en píxeles de la imagen OCR
        txt = (w[0] or "").strip() if isinstance(w, (tuple, list)) else ""
        if not txt:
            continue
        try:
            if isinstance(w, dict):  # compatibilidad con formato antiguo
                x0, y0, ww, hh = w["x"], w["y"], w["w"], w["h"]
            else:
                _t, x0, y0, ww, hh = w
            x = rect.x0 + x0 * sx
            # baseline ~= parte inferior del bounding box de la palabra
            y = rect.y0 + (y0 + hh * 0.8) * sy
            fs = max(3.0, min(72.0, hh * sy))
            page.insert_text(
                (x, y), txt, fontsize=fs, fontname="helv", render_mode=3
            )
            inserted += 1
        except Exception:
            continue
    return inserted


def _embed_ocr_text(pdf_bytes, ocr_by_page, page_mapping):
    """Devuelve pdf_bytes con el texto OCR insertado como capa invisible.

    ocr_by_page: {indice_pagina_original: entry} donde entry es un dict
    {"text","words","pw","ph"} o, como fallback, una cadena de texto.
    page_mapping: {indice_pagina_original: indice_en_nuevo_pdf}
    """
    if not HAS_FITZ or not ocr_by_page or not page_mapping:
        return pdf_bytes
    doc = None
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        pages_touched = 0
        lines_inserted = 0
        for orig_idx, entry in ocr_by_page.items():
            new_idx = page_mapping.get(orig_idx)
            if new_idx is None:
                continue
            if isinstance(entry, str):
                entry = {"text": entry}
            try:
                page = doc.load_page(new_idx)
                n = _insert_ocr_words(page, entry)
                if n:
                    pages_touched += 1
                    lines_inserted += n
            except Exception as e:
                LOGGER.error("OCR página %s: %s", orig_idx, e)
        if lines_inserted:
            out = io.BytesIO()
            doc.save(out, garbage=4, deflate=True)
            LOGGER.info(
                "Capa de texto OCR insertada: %s líneas en %s páginas",
                lines_inserted, pages_touched,
            )
            return out.getvalue()
    except Exception as e:
        LOGGER.error("No se pudo insertar la capa de texto OCR", exc_info=True)
    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception:
                pass
    return pdf_bytes


class _MenuItem:
    """Proxy que permite usar .config(text=..., state=...) sobre una entrada de menú."""

    def __init__(self, menu, index):
        self._menu = menu
        self._index = index

    def config(self, **kwargs):
        if "text" in kwargs:
            kwargs["label"] = kwargs.pop("text")
        self._menu.entryconfig(self._index, **kwargs)

    def __bool__(self):
        return True


def set_app_user_model_id():
    """Fija un AppUserModelID propio para que Windows muestre el icono de la app en la barra de tareas."""
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "Gerardo.Castro.Mtz.PDFEditor"
        )
    except Exception:
        pass


class PDFEditor:
    # Altura fija de cada fila del panel de páginas (virtualizado):
    # solo se crean los widgets visibles + buffer, así escala a cualquier N.
    PAGE_ROW_HEIGHT = 240
    VIRTUAL_ROW_BUFFER = 6
    THUMBNAIL_BATCH_SIZE = 5
    THUMBNAIL_DPI = 100
    PREVIEW_DPI = 200

    def __init__(self, root):
        self.root = root
        self.root.title("PDF Editor - Eliminar Páginas y Bookmarks")
        self.root.geometry("1200x800")
        self._set_window_icon()

        # Configurar poppler path para pdf2image
        # Buscar poppler-23.11.0 junto al script y en el directorio padre
        # (el exe puede extraer el script en una subcarpeta _runtime)
        script_dir = os.path.dirname(os.path.abspath(__file__))
        if getattr(sys, "frozen", False):
            script_dir = os.path.dirname(sys.executable)

        self.poppler_path = None
        for candidate_dir in (script_dir, os.path.dirname(script_dir)):
            candidate = os.path.join(candidate_dir, "poppler-23.11.0", "Library", "bin")
            if os.path.exists(candidate):
                self.poppler_path = candidate
                os.environ["PATH"] = candidate + os.pathsep + os.environ.get("PATH", "")
                break

        self.pdf_path = None
        self.pdf_reader = None
        self.pdf_data = None
        self.pages_to_delete = set()
        self.bookmarks_to_delete = set()
        self.selected_bookmarks = set()
        self.bookmarks = []
        self.page_images = {}
        self.page_vars = {}
        self.page_frames = {}
        self.page_thumb_boxes = {}
        self.page_thumb_hints = {}
        self._thumb_single_loading = None
        self.page_entries = []
        # Panel de páginas virtualizado: page_frames solo contiene las filas
        # visibles (+ buffer); page_entries guarda (None, idx) de TODAS las páginas.
        self._total_row_height = 0
        self._last_yview = None
        self._virtual_poll_id = None
        # Scroll del panel de páginas: esperar 1 s tras el último movimiento
        # antes de cargar las miniaturas visibles en esa posición.
        self._scroll_settle_id = None
        self._auto_thumb_pending = []
        self._auto_thumb_pending_id = None
        self._fitz_doc = None
        self._fitz_doc_source = None

        # Tarea pesada en segundo plano (guardar/quitar/buscar)
        self._pdf_task_queue = None
        self._pdf_task_on_done = None

        # Controles de UI que se crean dinámicamente
        self.select_all_button = None
        self.create_thumbnails_button = None
        self.stop_thumbnails_button = None
        self.ocr_document_button = None
        self.ocr_test_button = None
        self._pending_ocr_save = None
        # Texto reconocido por OCR por página (solo páginas sin capa de texto)
        self._ocr_text_cache = {}
        # Posiciones de palabras OCR por página (para capa de texto invisible)
        self._ocr_words_cache = {}
        self.bookmarks_tree = None

        # Variables para carga de miniaturas en background
        self.thumbnail_queue = queue.Queue()
        self.thumbnail_threads = []
        self.thumbnail_generation = 0
        self.thumbnail_poll_id = None
        self.loading_thumbnails = False
        self.stop_thumbnail_loading = False

        # Variables para análisis de páginas en blanco en background
        self.blank_scan_queue = queue.Queue()
        self.blank_scan_running = False
        self.blank_scan_cancel = False
        self.blank_scan_poll_id = None

        # Variables para sistema de backup en memoria
        self.backup_state = None
        self.has_backup = False

        # Página actual de vista previa
        self.current_preview_page = None
        self._preview_pil = None
        self._preview_fit_id = None
        self._preview_zoom = 1.0  # 1.0 = ajustar al lienzo

        # Preferencias persistidas en settings.json (carpeta de la app)
        self.settings = self._load_settings()
        self.preview_dpi = self._setting_int("preview_dpi", self.PREVIEW_DPI)
        self.thumbnail_dpi = self._setting_int("thumbnail_dpi", self.THUMBNAIL_DPI)
        self.thumbnail_batch_size = self._setting_int(
            "thumbnail_batch_size", self.THUMBNAIL_BATCH_SIZE
        )
        saved_geometry = self.settings.get("window_geometry")
        if isinstance(saved_geometry, str) and saved_geometry:
            self.root.geometry(saved_geometry)

        self.ocr_preprocess_var = tk.BooleanVar(
            value=bool(self.settings.get("ocr_preprocess", False))
        )

        self.setup_ui()

        # Restaurar parámetros de búsqueda/rango guardados
        self.page_range_var.set(str(self.settings.get("page_range", "")))
        self.bookmark_search_var.set(str(self.settings.get("bookmark_search", "")))

        # Reabrir el último documento usado si sigue existiendo
        last_document = self.settings.get("last_document")
        if isinstance(last_document, str) and last_document and os.path.exists(last_document):
            self.root.after(300, lambda: self._load_pdf_from_path(last_document))

    # ------------------------------------------------------------------
    # Preferencias (settings.json)
    # ------------------------------------------------------------------
    @staticmethod
    def _app_dir():
        return _get_app_dir()

    def _settings_path(self):
        return os.path.join(self._app_dir(), "settings.json")

    def _load_settings(self):
        try:
            with open(self._settings_path(), "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _setting_int(self, key, default):
        try:
            return int(self.settings.get(key, default))
        except (TypeError, ValueError):
            return default

    def save_settings(self):
        """Guardar las preferencias actuales en settings.json."""
        # No guardar la geometría si la ventana está maximizada (zoomed):
        # se restauraría un estado que el usuario no pidió.
        if self.root.state() != "zoomed":
            self.settings["window_geometry"] = self.root.geometry()
        self.settings["last_document"] = self.pdf_path
        self.settings["preview_dpi"] = self.preview_dpi
        self.settings["thumbnail_dpi"] = self.thumbnail_dpi
        self.settings["thumbnail_batch_size"] = self.thumbnail_batch_size
        if hasattr(self, "search_pages_var"):
            self.settings["search_pages_mode"] = bool(self.search_pages_var.get())
        if hasattr(self, "ocr_preprocess_var"):
            self.settings["ocr_preprocess"] = bool(self.ocr_preprocess_var.get())
        if hasattr(self, "page_range_var"):
            self.settings["page_range"] = self.page_range_var.get()
        if hasattr(self, "bookmark_search_var"):
            self.settings["bookmark_search"] = self.bookmark_search_var.get()
        try:
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2, ensure_ascii=False)
        except Exception as e:
            LOGGER.error("No se pudo guardar settings.json", exc_info=True)
            print(f"[ERROR] No se pudo guardar settings.json: {e}")

    # ------------------------------------------------------------------
    # Ajustes de OCR (pre-procesado de imagen)
    # ------------------------------------------------------------------
    def _ocr_config(self):
        """Opciones de OCR desde settings.json (defaults = preset 'Medio')."""
        cfg = dict(OCR_DEFAULTS)
        saved = self.settings.get("ocr")
        if isinstance(saved, dict):
            for k in cfg:
                if k in saved:
                    cfg[k] = saved[k]
        try:
            cfg["dpi"] = int(cfg.get("dpi", 200))
        except (TypeError, ValueError):
            cfg["dpi"] = 200
        try:
            cfg["contrast"] = int(cfg.get("contrast", 1) or 0)
        except (TypeError, ValueError):
            cfg["contrast"] = 1
        cfg["gray"] = bool(cfg.get("gray", True))
        return cfg

    def open_ocr_settings_dialog(self):
        """Diálogo con las opciones de pre-procesado de imagen para OCR."""
        cfg = self._ocr_config()

        # Etiquetas amigables <-> valores internos
        GRAY_OPTS = [("Sí", True), ("No", False)]
        SHARPEN_OPTS = [("Desactivado", "off"), ("Suave", "suave"),
                        ("Medio", "medio"), ("Fuerte", "fuerte")]
        THRESH_OPTS = [("Automático (Otsu)", "otsu"), ("Desactivado", "off"),
                       ("100", "100"), ("120", "120"), ("140", "140"),
                       ("160", "160"), ("180", "180"), ("200", "200")]

        def label_for(options, value):
            for lab, val in options:
                if val == value:
                    return lab
            return str(options[0][0])

        win = tk.Toplevel(self.root)
        win.title("Ajustes de OCR")
        win.transient(self.root)
        win.resizable(False, False)
        win.grab_set()
        frm = ttk.Frame(win, padding=14)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text="Preset:", font=("", 10, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        preset_names = list(OCR_PRESETS) + ["Personalizado"]
        preset_var = tk.StringVar()

        def current_cfg():
            return {
                "dpi": int(dpi_var.get()),
                "gray": dict(GRAY_OPTS)[gray_var.get()],
                "contrast": int(contrast_var.get()),
                "sharpen": dict(SHARPEN_OPTS)[sharpen_var.get()],
                "threshold": dict(THRESH_OPTS)[thr_var.get()],
            }

        def preset_for(c):
            for name, p in OCR_PRESETS.items():
                if all(c.get(k) == p[k] for k in p):
                    return name
            return "Personalizado"

        def sync_preset():
            preset_var.set(preset_for(current_cfg()))

        def apply_preset(name):
            if name not in OCR_PRESETS:
                return
            p = OCR_PRESETS[name]
            dpi_var.set(str(p["dpi"]))
            gray_var.set(label_for(GRAY_OPTS, p["gray"]))
            contrast_var.set(str(p["contrast"]))
            sharpen_var.set(label_for(SHARPEN_OPTS, p["sharpen"]))
            thr_var.set(label_for(THRESH_OPTS, p["threshold"]))
            preset_var.set(name)

        preset_cb = ttk.Combobox(frm, textvariable=preset_var,
                                 values=preset_names, state="readonly",
                                 width=16)
        preset_cb.grid(row=0, column=1, sticky="w", padx=8, pady=(0, 8))
        preset_cb.bind("<<ComboboxSelected>>",
                       lambda _e: apply_preset(preset_var.get()))

        def add_row(row, text, var, options, width=16):
            ttk.Label(frm, text=text).grid(row=row, column=0, sticky="w",
                                           pady=4, padx=(0, 8))
            cb = ttk.Combobox(frm, textvariable=var,
                              values=[o[0] for o in options],
                              state="readonly", width=width)
            cb.grid(row=row, column=1, sticky="w", pady=4)
            cb.bind("<<ComboboxSelected>>", lambda _e: sync_preset())
            return cb

        dpi_var = tk.StringVar(value=str(cfg["dpi"]))
        gray_var = tk.StringVar(value=label_for(GRAY_OPTS, cfg["gray"]))
        contrast_var = tk.StringVar(value=str(cfg["contrast"]))
        sharpen_var = tk.StringVar(value=label_for(SHARPEN_OPTS, cfg["sharpen"]))
        thr_var = tk.StringVar(value=label_for(THRESH_OPTS, cfg["threshold"]))

        add_row(1, "Resolución (DPI):", dpi_var,
                [(str(d), str(d)) for d in (150, 200, 300, 400)])
        add_row(2, "Escala de grises:", gray_var, GRAY_OPTS)
        add_row(3, "Autocontraste (%):", contrast_var,
                [(str(c), str(c)) for c in (0, 1, 2)])
        add_row(4, "Enfoque (unsharp):", sharpen_var, SHARPEN_OPTS)
        add_row(5, "Umbral:", thr_var, THRESH_OPTS, width=20)

        preset_var.set(preset_for(current_cfg()))

        btns = ttk.Frame(frm)
        btns.grid(row=6, column=0, columnspan=2, pady=(12, 0))

        def accept():
            try:
                new_cfg = current_cfg()
            except (ValueError, KeyError):
                messagebox.showerror("Ajustes de OCR", "Valores no válidos.",
                                     parent=win)
                return
            self.settings["ocr"] = new_cfg
            self.settings["ocr_preset"] = preset_for(new_cfg)
            self.save_settings()
            LOGGER.info("Ajustes de OCR guardados: %s", new_cfg)
            win.destroy()

        ttk.Button(btns, text="Aceptar", command=accept).pack(side=tk.LEFT,
                                                              padx=(0, 8))
        ttk.Button(btns, text="Cancelar", command=win.destroy).pack(side=tk.LEFT)

    def open_settings_dialog(self):
        """Diálogo para editar las preferencias de la aplicación."""
        win = tk.Toplevel(self.root)
        win.title("Preferencias")
        win.transient(self.root)
        win.grab_set()
        win.resizable(False, False)

        fields = [
            ("Resolución vista previa (DPI):", "preview_dpi", 36, 600),
            ("Resolución miniaturas (DPI):", "thumbnail_dpi", 36, 300),
            ("Miniaturas por lote:", "thumbnail_batch_size", 1, 50),
        ]
        entries = {}
        for row, (label, key, minimum, maximum) in enumerate(fields):
            ttk.Label(win, text=label).grid(row=row, column=0, sticky="w", padx=10, pady=6)
            var = tk.StringVar(value=str(getattr(self, key)))
            ttk.Entry(win, textvariable=var, width=10).grid(row=row, column=1, padx=10, pady=6)
            entries[key] = (var, minimum, maximum)

        def apply():
            try:
                for key, (var, minimum, maximum) in entries.items():
                    value = int(var.get().strip())
                    if not minimum <= value <= maximum:
                        raise ValueError
                    setattr(self, key, value)
            except ValueError:
                messagebox.showerror(
                    "Error",
                    "Introduce números enteros dentro del rango permitido.",
                    parent=win,
                )
                return
            self.save_settings()
            win.destroy()
            self.status_bar.config(text="Preferencias guardadas")

        btns = ttk.Frame(win)
        btns.grid(row=len(fields), column=0, columnspan=2, pady=10)
        ttk.Button(btns, text="Aceptar", command=apply).pack(side=tk.LEFT, padx=10)
        ttk.Button(btns, text="Cancelar", command=win.destroy).pack(side=tk.LEFT, padx=10)
        win.bind("<Return>", lambda _e: apply())

    # ------------------------------------------------------------------
    # Sistema de Backup
    # ------------------------------------------------------------------
    def create_backup(self):
        """Crear backup en memoria del estado actual antes de reemplazar el PDF."""
        if self.pdf_reader:
            self.backup_state = {
                "pages_to_delete": self.pages_to_delete.copy(),
                "bookmarks_to_delete": self.bookmarks_to_delete.copy(),
                "pdf_path": self.pdf_path,
                "pdf_data": self.pdf_data,
                "timestamp": time.time(),
            }
            self.has_backup = True
            self.restore_backup_button.config(state="normal")
            self.save_backup_button.config(state="normal")

    def restore_backup(self):
        """Restaurar el estado desde un archivo JSON de backup."""
        backup_file_path = filedialog.askopenfilename(
            title="Seleccionar Backup",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not backup_file_path:
            return False
        return self._restore_backup_from_path(backup_file_path)

    def _restore_backup_from_path(self, backup_file_path):
        """Restaurar el estado desde una ruta de archivo JSON de backup."""
        if self._pdf_task_queue is not None:
            messagebox.showwarning(
                "Operación en curso",
                "Hay una operación en curso (guardar/quitar/buscar). Espera a que termine.",
            )
            return False
        try:
            with open(backup_file_path, "r", encoding="utf-8") as f:
                backup_data = json.load(f)

            required_keys = ["pages_to_delete", "bookmarks_to_delete", "pdf_path"]
            if not all(key in backup_data for key in required_keys):
                messagebox.showerror("Error", "El archivo de backup no tiene el formato correcto")
                return False

            pdf_path = backup_data["pdf_path"]
            if not os.path.exists(pdf_path):
                messagebox.showerror("Error", f"No se encuentra el archivo PDF:\n{pdf_path}")
                return False

            with open(pdf_path, "rb") as f:
                pdf_data = f.read()

            self.pdf_reader = PdfReader(io.BytesIO(pdf_data))
            self.pdf_data = pdf_data
            self.pdf_path = pdf_path
            self._stop_blank_scan()
            self.current_preview_page = None
            self._preview_pil = None
            self.preview_canvas.delete("all")
            self._update_preview_nav()

            # Recargar vistas primero para que existan los checkboxes y el treeview
            self.filename_var.set(os.path.basename(self.pdf_path))
            self._update_window_title()
            self.pages_to_delete.clear()
            self.bookmarks_to_delete.clear()
            self.selected_bookmarks.clear()

            self.display_pages()
            self.extract_bookmarks()

            # Aplicar selecciones válidas del backup
            total_pages = len(self.pdf_reader.pages)
            self.pages_to_delete = {
                int(idx) for idx in backup_data["pages_to_delete"] if 0 <= int(idx) < total_pages
            }
            total_bookmarks = len(self.bookmarks)
            self.bookmarks_to_delete = {
                int(idx) for idx in backup_data["bookmarks_to_delete"] if 0 <= int(idx) < total_bookmarks
            }

            self.restore_selections()
            self.update_select_all_button()
            self.update_status()
            self.root.after(200, lambda: self.view_page(0))

            messagebox.showinfo("Éxito", f"Backup restaurado desde:\n{backup_file_path}")
            return True

        except json.JSONDecodeError:
            messagebox.showerror("Error", "El archivo no es un JSON válido")
            return False
        except Exception as e:
            LOGGER.error("Error restaurando backup: %s", backup_file_path, exc_info=True)
            print(f"[ERROR] Error restaurando backup: {e}")
            messagebox.showerror("Error", f"No se pudo restaurar el backup: {e}")
            return False

    def check_backup_exists(self):
        """Verificar si existe backup en memoria y preguntar si se quiere conservar."""
        if self.has_backup and self.backup_state:
            timestamp = time.strftime("%H:%M:%S", time.localtime(self.backup_state["timestamp"]))
            return messagebox.askyesno(
                "Backup disponible",
                f"Se encontró un backup de las {timestamp}.\n\n"
                f"¿Desea conservar el PDF y selecciones actuales?\n\n"
                f"Páginas seleccionadas: {len(self.backup_state['pages_to_delete'])}\n"
                f"Bookmarks seleccionados: {len(self.backup_state['bookmarks_to_delete'])}",
                icon="question",
            )
        return False

    def restore_selections(self):
        """Restaurar las selecciones visuales en la UI (sin depender de las miniaturas)."""
        for page_idx in self.pages_to_delete:
            var = self.page_vars.get(page_idx)
            if var is not None:
                var.set(True)

        self.selected_bookmarks.clear()
        if self.bookmarks_tree and self.bookmarks_tree.winfo_exists():
            self.bookmarks_tree.uncheck_all()
            for bookmark in self.bookmarks:
                is_selected = bookmark["index"] in self.bookmarks_to_delete
                bookmark["selected"] = is_selected
                tree_item = bookmark.get("tree_item")
                if is_selected and tree_item and self.bookmarks_tree.exists(tree_item):
                    self.bookmarks_tree.change_state(tree_item, "checked")
                    self.selected_bookmarks.add(tree_item)

    def save_backup_to_file(self):
        """Guardar el estado actual en un archivo JSON de backup."""
        if not self.pdf_reader:
            messagebox.showwarning("Advertencia", "No hay PDF cargado para guardar backup")
            return

        pdf_name = os.path.splitext(os.path.basename(self.pdf_path))[0] if self.pdf_path else "documento"
        backup_filename = f"backup_{pdf_name}.json"

        current_state = {
            "pages_to_delete": sorted(self.pages_to_delete),
            "bookmarks_to_delete": sorted(self.bookmarks_to_delete),
            "pdf_path": self.pdf_path,
            "timestamp": time.time(),
        }

        try:
            backup_file_path = filedialog.asksaveasfilename(
                title="Guardar Backup",
                initialfile=backup_filename,
                defaultextension=".json",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            )
            if backup_file_path:
                with open(backup_file_path, "w", encoding="utf-8") as f:
                    json.dump(current_state, f, indent=2, ensure_ascii=False)
                messagebox.showinfo("Éxito", f"Backup guardado en:\n{backup_file_path}")
        except Exception as e:
            LOGGER.error("Error guardando backup: %s", backup_file_path, exc_info=True)
            print(f"[ERROR] Error guardando backup: {e}")
            messagebox.showerror("Error", f"No se pudo guardar el backup: {e}")

    # ------------------------------------------------------------------
    # Interfaz de usuario
    # ------------------------------------------------------------------
    def _scroll_canvas_mousewheel(self, canvas, event):
        if event.num == 4:
            canvas.yview_scroll(-1, "units")
        elif event.num == 5:
            canvas.yview_scroll(1, "units")
        elif event.delta:
            step = -1 if event.delta > 0 else 1
            if abs(event.delta) >= 120:
                step = int(-event.delta / 120)
            canvas.yview_scroll(step, "units")
        return "break"

    def _on_global_mousewheel(self, event):
        """Rueda global: solo actúa cuando el puntero está sobre el panel de páginas.

        Devuelve None fuera del panel para no interferir con otros widgets
        (p. ej. el árbol de bookmarks, que tiene scroll propio).
        """
        panel = getattr(self, "pages_panel", None)
        canvas = getattr(self, "pages_canvas", None)
        if panel is None or canvas is None:
            return None
        try:
            widget = self.root.winfo_containing(
                self.root.winfo_pointerx(), self.root.winfo_pointery()
            )
            node = widget
            while node is not None:
                if node is panel:
                    self._note_pages_scroll()
                    return self._scroll_canvas_mousewheel(canvas, event)
                node = getattr(node, "master", None)
        except Exception:
            pass
        return None

    def _scroll_canvas_key(self, canvas, event):
        if canvas is getattr(self, "pages_canvas", None):
            self._note_pages_scroll()
        if event.keysym == "Up":
            canvas.yview_scroll(-1, "units")
        elif event.keysym == "Down":
            canvas.yview_scroll(1, "units")
        elif event.keysym == "Prior":
            canvas.yview_scroll(-1, "pages")
        elif event.keysym == "Next":
            canvas.yview_scroll(1, "pages")
        elif event.keysym == "Home":
            canvas.yview_moveto(0)
        elif event.keysym == "End":
            canvas.yview_moveto(1)
        return "break"

    def setup_ui(self):
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.grid_rowconfigure(1, weight=1)
        main_frame.grid_columnconfigure(0, weight=1, minsize=140)
        main_frame.grid_columnconfigure(1, weight=2, minsize=250)
        main_frame.grid_columnconfigure(2, weight=1, minsize=160)

        # Menú de aplicación (antes primera fila de botones)
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Archivo", menu=file_menu)
        file_menu.add_command(label="Cargar PDF", command=self.load_pdf)
        file_menu.add_command(label="Guardar PDF", command=self.save_pdf)
        file_menu.add_separator()
        self.restore_backup_button = self._add_menu_command(
            file_menu, label="Restaurar Backup", command=self.restore_backup
        )
        self.save_backup_button = self._add_menu_command(
            file_menu, label="Guardar Backup", command=self.save_backup_to_file
        )

        selection_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Selección", menu=selection_menu)
        selection_menu.add_command(label="Limpiar Selección", command=self.clear_selection)
        self.select_all_button = self._add_menu_command(
            selection_menu, label="Marcar Todos", command=self.toggle_select_all_bookmarks
        )
        self.blank_pages_button = self._add_menu_command(
            selection_menu, label="Eliminar en Blanco", command=self.mark_blank_pages
        )

        tools_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Herramientas", menu=tools_menu)
        self.create_thumbnails_button = self._add_menu_command(
            tools_menu,
            label="Crear Miniaturas",
            command=self.generate_thumbnails,
            state="disabled",
        )
        self.stop_thumbnails_button = self._add_menu_command(
            tools_menu,
            label="Detener Miniaturas",
            command=self.stop_thumbnails,
            state="disabled",
        )
        self.ocr_document_button = self._add_menu_command(
            tools_menu,
            label="OCR del Documento",
            command=self.start_full_ocr,
            state="disabled",
        )
        self.ocr_test_button = self._add_menu_command(
            tools_menu,
            label="OCR de las Tres Primeras Páginas (para que pruebes)",
            command=lambda: self.start_full_ocr(limit=3, ask_save=False),
            state="disabled",
        )
        tools_menu.add_separator()
        tools_menu.add_checkbutton(
            label="Preprocesar imagen para OCR (contraste + umbral)",
            variable=self.ocr_preprocess_var,
        )
        tools_menu.add_command(
            label="Ajustes de OCR...",
            command=self.open_ocr_settings_dialog,
        )

        prefs_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Preferencias", menu=prefs_menu)
        prefs_menu.add_command(label="Configuración...", command=self.open_settings_dialog)

        # Barra de herramientas
        toolbar = ttk.Frame(main_frame)
        toolbar.grid(row=0, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))

        toolbar_row2 = ttk.Frame(toolbar)
        toolbar_row2.pack(side=tk.TOP, fill=tk.X, pady=(0, 5))

        self.filename_var = tk.StringVar()

        ttk.Label(toolbar_row2, text="Páginas:").pack(side=tk.LEFT, padx=(20, 5))
        self.original_pages_var = tk.StringVar(value="0")
        ttk.Label(toolbar_row2, textvariable=self.original_pages_var, width=5).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Label(toolbar_row2, text="/").pack(side=tk.LEFT, padx=(0, 2))
        self.remaining_pages_var = tk.StringVar(value="0")
        ttk.Label(toolbar_row2, textvariable=self.remaining_pages_var, width=5).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Label(toolbar_row2, text="A eliminar:").pack(side=tk.LEFT, padx=(15, 2))
        self.pages_to_delete_var = tk.StringVar(value="0")
        ttk.Label(
            toolbar_row2,
            textvariable=self.pages_to_delete_var,
            width=5,
            foreground="#CC0000",
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Label(toolbar_row2, text="Rango:").pack(side=tk.LEFT, padx=(20, 5))
        self.page_range_var = tk.StringVar()
        self.page_range_entry = ttk.Entry(toolbar_row2, textvariable=self.page_range_var, width=20)
        self.page_range_entry.pack(side=tk.LEFT, padx=(0, 5))
        self.page_range_entry.bind("<Return>", lambda _e: self.apply_page_range())

        ttk.Button(toolbar_row2, text="Aplicar Rango", command=self.apply_page_range).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Label(toolbar_row2, text="Buscar:").pack(side=tk.LEFT, padx=(20, 5))
        self.bookmark_search_var = tk.StringVar()
        self.bookmark_search_entry = ttk.Entry(toolbar_row2, textvariable=self.bookmark_search_var, width=25)
        self.bookmark_search_entry.pack(side=tk.LEFT, padx=(0, 5))
        self.bookmark_search_entry.bind("<Return>", lambda _e: self.search_and_select_bookmarks())

        ttk.Button(toolbar_row2, text="Buscar y Marcar", command=self.search_and_select_bookmarks).pack(
            side=tk.LEFT, padx=(0, 5)
        )

        self.search_pages_var = tk.BooleanVar(
            value=bool(self.settings.get("search_pages_mode", False))
        )
        ttk.Checkbutton(
            toolbar_row2,
            text="Texto exacto",
            variable=self.search_pages_var,
        ).pack(side=tk.LEFT, padx=(0, 5))

        # Panel izquierdo - Páginas
        pages_container = ttk.LabelFrame(main_frame, text="Páginas", padding="5")
        pages_container.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))
        # Sin propagación de tamaño: la columna puede encogerse por debajo del
        # ancho pedido por el canvas (230 px) al reducir la ventana.
        pages_container.pack_propagate(False)

        pages_canvas = tk.Canvas(pages_container, width=230, highlightthickness=0)
        pages_scrollbar = ttk.Scrollbar(pages_container, orient="vertical", command=pages_canvas.yview)
        pages_scrollable_frame = ttk.Frame(pages_canvas)

        pages_window_id = pages_canvas.create_window((0, 0), window=pages_scrollable_frame, anchor="nw")
        pages_canvas.configure(yscrollcommand=pages_scrollbar.set)

        self._pages_frame_size = None

        def _on_pages_frame_configure(e):
            # El canvas envía <Configure> al frame en cada scroll; si el tamaño
            # no cambió no hay que tocar scrollregion (con miles de widgets
            # winfo_reqheight()/bbox() cuestan ~300 ms por tick de rueda).
            # OJO: no fijar itemconfigure(height=...): una vez puesto, el canvas
            # deja de auto-dimensionar el window item al reqheight del frame.
            # El item sigue al reqheight solo mientras height quede sin definir,
            # así que e.height ya es la altura real del contenido.
            size = (e.width, e.height)
            if size == self._pages_frame_size:
                return
            self._pages_frame_size = size
            pages_canvas.configure(scrollregion=(0, 0, e.width, e.height))

        pages_scrollable_frame.bind("<Configure>", _on_pages_frame_configure)
        pages_canvas.bind("<Configure>", self._on_pages_canvas_configure)

        # La rueda del ratón se gestiona de forma global (_on_global_mousewheel):
        # Enter/Leave sobre el contenedor se disparan al pasar a widgets hijos
        # y dejaban la rueda desactivada sobre la zona útil del panel.
        self.pages_panel = pages_container
        self.root.bind_all("<MouseWheel>", self._on_global_mousewheel)
        self.root.bind_all("<Button-4>", self._on_global_mousewheel)
        self.root.bind_all("<Button-5>", self._on_global_mousewheel)

        # Zoom de la vista previa: Ctrl++ / Ctrl+- / Ctrl+0 (y teclado numérico)
        for _seq, _factor in (
            ("<Control-equal>", 1.25), ("<Control-plus>", 1.25),
            ("<Control-KP_Add>", 1.25),
            ("<Control-minus>", 0.8), ("<Control-KP_Subtract>", 0.8),
        ):
            self.root.bind_all(
                _seq, lambda _e, f=_factor: self._preview_zoom_by(f)
            )
        self.root.bind_all("<Control-0>", lambda _e: self._preview_zoom_reset())
        self.root.bind_all("<Control-KP_0>", lambda _e: self._preview_zoom_reset())

        # Scroll por teclado limitado al canvas de páginas (no bloquea Entry widgets)
        pages_canvas.bind("<Button-1>", lambda _e: pages_canvas.focus_set())
        for keysym in ("<Up>", "<Down>", "<Prior>", "<Next>", "<Home>", "<End>"):
            pages_canvas.bind(keysym, lambda e: self._scroll_canvas_key(pages_canvas, e))

        # Empaquetar la barra de scroll primero garantiza que siempre sea visible
        pages_scrollbar.pack(side="right", fill="y")
        pages_canvas.pack(side="left", fill="both", expand=True)
        # Al arrastrar el scroll, esperar 1 s tras el último movimiento para
        # cargar las miniaturas de la posición final.
        for seq in ("<ButtonPress-1>", "<B1-Motion>", "<ButtonRelease-1>"):
            pages_scrollbar.bind(seq, lambda _e: self._note_pages_scroll())

        self.pages_canvas = pages_canvas
        self.pages_scrollbar = pages_scrollbar
        self.pages_frame = pages_scrollable_frame
        self._pages_window_id = pages_window_id

        # Panel central - Vista previa
        preview_frame = ttk.LabelFrame(main_frame, text="Vista Previa", padding="5")
        preview_frame.grid(row=1, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))
        preview_frame.pack_propagate(False)

        preview_nav = ttk.Frame(preview_frame)
        preview_nav.pack(side=tk.TOP, fill=tk.X, pady=(0, 4))

        ttk.Button(preview_nav, text="<<", width=3, command=lambda: self._preview_step(-1)).pack(
            side=tk.LEFT
        )
        self.preview_page_label = ttk.Label(preview_nav, text="Página - / -")
        self.preview_page_label.pack(side=tk.LEFT, expand=True)
        self.preview_zoom_label = ttk.Label(preview_nav, text="100%")
        self.preview_zoom_label.pack(side=tk.LEFT, padx=(8, 0))
        ttk.Label(preview_nav, text="Ir a:").pack(side=tk.RIGHT, padx=(4, 2))
        self.preview_jump_entry = ttk.Entry(preview_nav, width=5)
        self.preview_jump_entry.pack(side=tk.RIGHT)
        self.preview_jump_entry.bind("<Return>", lambda _e: self._jump_preview())
        ttk.Button(preview_nav, text=">>", width=3, command=lambda: self._preview_step(1)).pack(
            side=tk.RIGHT, padx=(4, 0)
        )

        self.preview_canvas = tk.Canvas(preview_frame, bg="white")
        self.preview_canvas.pack(fill="both", expand=True)
        self.preview_canvas.bind("<Configure>", self._on_preview_canvas_configure)

        self.preview_canvas.bind("<MouseWheel>", self._on_mousewheel_preview)
        self.preview_canvas.bind("<Button-4>", self._on_mousewheel_preview)
        self.preview_canvas.bind("<Button-5>", self._on_mousewheel_preview)

        # Panel derecho - Bookmarks (CheckboxTreeview con su propio scrollbar)
        bookmarks_container = ttk.LabelFrame(main_frame, text="Bookmarks", padding="5")
        bookmarks_container.grid(row=1, column=2, sticky=(tk.W, tk.E, tk.N, tk.S))
        bookmarks_container.pack_propagate(False)
        self.bookmarks_frame = bookmarks_container

        # Barra de progreso
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(5, 0))
        self.progress_bar.grid_remove()

        # Barra de estado
        self.status_bar = ttk.Label(main_frame, text="Listo", relief=tk.SUNKEN)
        self.status_bar.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(5, 0))

        # Habilitar drag-and-drop en los controles principales
        self._setup_dnd()

    def _set_window_icon(self):
        """Aplicar el icono de la ventana (barra de título y barra de tareas)."""
        script_dir = os.path.dirname(os.path.abspath(__file__))
        candidates = [
            os.environ.get("APP_DIR"),
            os.environ.get("PDFEDITOR_APP_DIR"),
            script_dir,
            os.path.dirname(script_dir),
        ]
        for directory in candidates:
            if not directory:
                continue
            icon_path = os.path.join(directory, "pdf_editor.ico")
            if os.path.isfile(icon_path):
                try:
                    self.root.iconbitmap(icon_path)
                except Exception:
                    pass
                return

    # ------------------------------------------------------------------
    # Drag and Drop (archivos PDF y backups JSON)
    # ------------------------------------------------------------------
    def _add_menu_command(self, menu, **kwargs):
        """Añade un comando a un menú y devuelve un proxy con .config()."""
        menu.add_command(**kwargs)
        return _MenuItem(menu, menu.index("end"))

    def _register_drop_target(self, widget, handler):
        if not HAS_DND or widget is None:
            return
        try:
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", handler)
        except Exception as e:
            print(f"[DEBUG] No se pudo registrar DnD en {widget}: {e}")

    def _setup_dnd(self):
        if not HAS_DND:
            return
        for widget in (
            self.root,
            self.pages_canvas,
            self.pages_frame,
            self.preview_canvas,
            self.bookmarks_frame,
        ):
            self._register_drop_target(widget, self._on_file_drop)
        # restore_backup_button ahora es una entrada de menú, no un widget con DnD;
        # los archivos .json ya se aceptan en el resto de la ventana.

    def _parse_dropped_paths(self, data):
        if not data:
            return []
        try:
            return list(self.root.tk.splitlist(data))
        except tk.TclError:
            return [data.strip("{} ")]

    def _on_file_drop(self, event):
        paths = self._parse_dropped_paths(getattr(event, "data", ""))
        if not paths:
            return
        file_path = paths[0]
        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".pdf":
            self._load_pdf_from_path(file_path)
        elif ext == ".json":
            self._restore_backup_from_path(file_path)
        else:
            messagebox.showwarning(
                "Archivo no soportado",
                "Arrastre un archivo .pdf para abrirlo o un .json para restaurar un backup.",
            )

    def _on_backup_drop(self, event):
        paths = self._parse_dropped_paths(getattr(event, "data", ""))
        if not paths:
            return
        file_path = paths[0]
        if os.path.splitext(file_path)[1].lower() == ".json":
            self._restore_backup_from_path(file_path)
        else:
            messagebox.showwarning(
                "Archivo no soportado",
                "Arrastre un archivo de backup .json sobre este botón.",
            )

    # ------------------------------------------------------------------
    # Carga de PDF y miniaturas
    # ------------------------------------------------------------------
    def _stop_and_drain_thumbnails(self):
        self.stop_thumbnail_loading = True
        self.loading_thumbnails = False
        self.thumbnail_generation += 1

        if self.thumbnail_poll_id is not None:
            try:
                self.root.after_cancel(self.thumbnail_poll_id)
            except tk.TclError:
                pass
            self.thumbnail_poll_id = None

        while not self.thumbnail_queue.empty():
            try:
                self.thumbnail_queue.get_nowait()
            except queue.Empty:
                break

    def load_pdf(self):
        """Cargar un archivo PDF mediante diálogo."""
        file_path = filedialog.askopenfilename(
            title="Seleccionar archivo PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
        )
        if not file_path:
            return
        self._load_pdf_from_path(file_path)

    def _load_pdf_from_path(self, file_path):
        """Cargar un archivo PDF desde una ruta dada."""
        if not file_path or not os.path.exists(file_path):
            messagebox.showerror("Error", f"No se encuentra el archivo PDF:\n{file_path}")
            return

        if self._pdf_task_queue is not None:
            messagebox.showwarning(
                "Operación en curso",
                "Hay una operación en curso (guardar/quitar/buscar). Espera a que termine.",
            )
            return

        if self.check_backup_exists():
            return

        try:
            self.show_progress("Cargando PDF...")
            self.update_progress(10)

            # Guardar backup del estado anterior ANTES de sobrescribir self.pdf_path/pdf_data
            self.create_backup()

            with open(file_path, "rb") as file:
                pdf_data = file.read()
            self.update_progress(30)

            pdf_reader = PdfReader(io.BytesIO(pdf_data))
            self.update_progress(50)

            self.pdf_path = file_path
            self.pdf_data = pdf_data
            self.pdf_reader = pdf_reader
            LOGGER.info(
                "PDF cargado: %s (%s páginas)", file_path, len(pdf_reader.pages)
            )
            self._stop_blank_scan()
            self.current_preview_page = None
            self._preview_pil = None
            self.preview_canvas.delete("all")
            self._update_preview_nav()

            filename = os.path.basename(file_path)
            original_count = len(self.pdf_reader.pages)
            self.filename_var.set(filename)
            self._update_window_title()
            self.original_pages_var.set(str(original_count))
            self.remaining_pages_var.set(str(original_count))

            self.pages_to_delete.clear()
            self.bookmarks_to_delete.clear()
            self.selected_bookmarks.clear()

            self.display_pages()
            self.update_progress(80)

            self.extract_bookmarks()
            self.update_progress(100)

            self.hide_progress()
            self.update_select_all_button()
            self.update_status()
            self.root.after(200, lambda: self.view_page(0))

        except Exception as e:
            LOGGER.error("Error al cargar PDF: %s", file_path, exc_info=True)
            self.hide_progress()
            messagebox.showerror("Error", f"No se pudo cargar el PDF: {e}")
            self.status_bar.config(text="Error al cargar PDF")

    # ------------------------------------------------------------------
    # Panel de páginas virtualizado
    #
    # En lugar de crear un widget por página (inviable con miles de páginas),
    # el frame scrolleable tiene una altura virtual de N * PAGE_ROW_HEIGHT y
    # solo se instancian los widgets de las filas visibles + un buffer.
    # ------------------------------------------------------------------
    def _on_pages_canvas_configure(self, event):
        """Al redimensionar el canvas: ajustar ancho del window item y filas."""
        try:
            self.pages_canvas.itemconfigure(self._pages_window_id, width=event.width)
        except tk.TclError:
            pass
        self._update_virtual_rows()

    def _build_page_row(self, i):
        """Crear los widgets de la fila de la página i y posicionarla virtualmente."""
        page_frame = ttk.Frame(self.pages_frame)
        page_frame.page_index = i
        page_frame.place(
            in_=self.pages_frame,
            x=0,
            y=i * self.PAGE_ROW_HEIGHT,
            relwidth=1.0,
            height=self.PAGE_ROW_HEIGHT,
        )

        content = ttk.Frame(page_frame)
        content.pack(fill=tk.X, expand=True)

        # Columna izquierda: checkbox de selección + "Pag.N" que abre la página
        left_col = ttk.Frame(content)
        left_col.pack(side=tk.LEFT, anchor=tk.N, padx=(0, 8))

        page_var = tk.BooleanVar(value=(i in self.pages_to_delete))
        page_cb = ttk.Checkbutton(
            left_col,
            text="",
            variable=page_var,
            command=lambda idx=i, var=page_var: self.toggle_page(idx, var),
            takefocus=False,
        )
        page_cb.pack(side=tk.LEFT, anchor=tk.N)

        page_lbl = ttk.Label(
            left_col,
            text=f"Pag.{i + 1}",
            foreground="#0066CC",
            cursor="hand2",
            font=("Segoe UI", 9, "underline"),
            takefocus=False,
        )
        page_lbl.pack(side=tk.LEFT, anchor=tk.N)
        page_lbl.bind("<Button-1>", lambda _e, idx=i: self.view_page(idx))

        # Columna derecha: marco donde aparecerá la miniatura al hacer clic
        thumb_area = ttk.Frame(content)
        thumb_area.pack(side=tk.LEFT, anchor=tk.N, padx=(8, 0))

        thumb_box = tk.Frame(
            thumb_area,
            width=160,
            height=215,
            bg="#F5F5F5",
            highlightbackground="#999999",
            highlightthickness=1,
            cursor="hand2",
        )
        thumb_box.pack_propagate(False)
        thumb_box.pack()

        hint = tk.Label(
            thumb_box,
            text="Miniatura",
            bg="#F5F5F5",
            fg="#999999",
            font=("Segoe UI", 8),
        )
        hint.place(relx=0.5, rely=0.5, anchor="center")

        click_cmd = lambda _e, idx=i: self._show_page_thumbnail(idx)
        thumb_box.bind("<Button-1>", click_cmd)
        hint.bind("<Button-1>", click_cmd)

        # Si la miniatura ya fue generada, re-montarla en la fila nueva
        photo = self._get_page_photo(i)
        if photo is not None:
            hint.place_forget()
            img_label = tk.Label(thumb_box, image=photo, bg="#F5F5F5", bd=0)
            img_label.image = photo
            img_label.place(relx=0.5, rely=0.5, anchor="center")

        self.page_frames[i] = page_frame
        self.page_vars[i] = page_var
        self.page_thumb_boxes[i] = thumb_box
        self.page_thumb_hints[i] = hint

    def _visible_row_range(self):
        """Rango [first, last] de índices de fila visibles en el viewport (+ buffer)."""
        if not self.pdf_reader:
            return 0, -1
        total = len(self.pdf_reader.pages)
        view_h = self.pages_canvas.winfo_height()
        if view_h <= 1:
            # Canvas aún sin tamaño: solo unas pocas filas para no crear miles
            return 0, min(total - 1, self.VIRTUAL_ROW_BUFFER * 2 + 10)
        if self._total_row_height <= view_h:
            return 0, total - 1
        top, _bottom = self.pages_canvas.yview()
        max_offset = max(0, self._total_row_height - view_h)
        offset = top * max_offset
        buf = self.VIRTUAL_ROW_BUFFER
        first = max(0, int(offset // self.PAGE_ROW_HEIGHT) - buf)
        last = min(total - 1, int((offset + view_h) // self.PAGE_ROW_HEIGHT) + buf)
        return first, last

    def _update_virtual_rows(self):
        """Crear/destruir filas para que solo existan las visibles + buffer."""
        if not self.pdf_reader:
            return
        first, last = self._visible_row_range()
        for idx in [i for i in self.page_frames if i < first or i > last]:
            frame = self.page_frames.pop(idx, None)
            self.page_vars.pop(idx, None)
            self.page_thumb_boxes.pop(idx, None)
            self.page_thumb_hints.pop(idx, None)
            if frame is not None:
                try:
                    frame.destroy()
                except tk.TclError:
                    pass
        for idx in range(first, last + 1):
            if idx not in self.page_frames:
                self._build_page_row(idx)

    def _ensure_virtual_poll(self):
        if self._virtual_poll_id is None:
            try:
                self._virtual_poll_id = self.root.after(50, self._virtual_poll)
            except tk.TclError:
                self._virtual_poll_id = None

    def _virtual_poll(self):
        """Detectar cambios de scroll cada 50 ms y actualizar las filas visibles."""
        self._virtual_poll_id = None
        try:
            if self.pdf_reader is not None:
                yview = self.pages_canvas.yview()
                if yview != self._last_yview:
                    self._last_yview = yview
                    self._update_virtual_rows()
        except tk.TclError:
            pass
        self._ensure_virtual_poll()

    # ------------------------------------------------------------------
    # Miniaturas bajo demanda tras estabilizarse el scroll (1 s)
    # ------------------------------------------------------------------
    def _note_pages_scroll(self):
        if self._scroll_settle_id is not None:
            try:
                self.root.after_cancel(self._scroll_settle_id)
            except tk.TclError:
                pass
        try:
            self._scroll_settle_id = self.root.after(1000, self._on_scroll_settled)
        except tk.TclError:
            self._scroll_settle_id = None

    def _on_scroll_settled(self):
        self._scroll_settle_id = None
        if not self.pdf_reader or self.loading_thumbnails:
            return
        pending = sorted(idx for idx in self.page_frames if idx not in self.page_images)
        if pending:
            self._auto_thumb_pending = pending
            self._auto_thumb_tick()

    def _auto_thumb_tick(self):
        pending = getattr(self, "_auto_thumb_pending", None)
        if not pending or not self.pdf_reader:
            self._auto_thumb_pending = []
            return
        idx = pending.pop(0)
        self._auto_thumb_pending = pending
        if idx not in self.page_images and idx in self.page_thumb_boxes:
            path_before = self.pdf_path
            img = self._render_page_thumbnail_pil(idx)
            if img is not None and self.pdf_path == path_before:
                self._mount_page_thumbnail(idx, img)
        try:
            self._auto_thumb_pending_id = self.root.after(40, self._auto_thumb_tick)
        except tk.TclError:
            self._auto_thumb_pending_id = None

    @staticmethod
    def _thumb_to_jpeg(img):
        """Convertir una miniatura PIL a JPEG bytes (cache compacta ~10x menos RAM)."""
        import io
        try:
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=80, optimize=True)
            return buf.getvalue()
        except Exception:
            return None

    def _get_page_photo(self, page_idx):
        """Crear un PhotoImage desde la miniatura JPEG cacheada (None si no hay)."""
        data = self.page_images.get(page_idx)
        if data is None:
            return None
        try:
            import io
            img = Image.open(io.BytesIO(data)).convert("RGB")
            return ImageTk.PhotoImage(img)
        except Exception:
            return None

    def _mount_page_thumbnail(self, page_idx, img):
        """Registrar miniatura compacta (JPEG) y colocar PhotoImage (si la fila existe)."""
        jpeg = self._thumb_to_jpeg(img)
        if jpeg is None:
            return
        self.page_images[page_idx] = jpeg
        try:
            photo = ImageTk.PhotoImage(img)
        except Exception:
            return
        box = self.page_thumb_boxes.get(page_idx)
        if box is None or not box.winfo_exists():
            return
        hint = self.page_thumb_hints.get(page_idx)
        if hint is not None and hint.winfo_exists():
            hint.place_forget()
        for child in box.winfo_children():
            if isinstance(child, tk.Label) and child.cget("image"):
                child.destroy()
        img_label = tk.Label(box, image=photo, bg="#F5F5F5", bd=0)
        img_label.image = photo
        img_label.place(relx=0.5, rely=0.5, anchor="center")

    def display_pages(self):
        """Mostrar el panel de páginas (virtualizado: solo filas visibles)."""
        self._stop_and_drain_thumbnails()
        self._auto_thumb_pending = []

        for frame in list(self.page_frames.values()):
            try:
                frame.destroy()
            except tk.TclError:
                pass

        self.page_images.clear()
        self.page_vars.clear()
        self.page_frames.clear()
        self.page_thumb_boxes.clear()
        self.page_thumb_hints.clear()
        self.page_entries = []
        self._ocr_text_cache.clear()
        self._ocr_words_cache.clear()
        self._total_row_height = 0
        self._last_yview = None

        if not self.pdf_reader:
            try:
                self.pages_canvas.itemconfigure(self._pages_window_id, height=1)
                self.pages_canvas.configure(scrollregion=(0, 0, 1, 1))
            except tk.TclError:
                pass
            self._update_thumbnail_buttons()
            return

        total_pages = len(self.pdf_reader.pages)
        # page_entries representa TODAS las páginas para la generación por lotes
        self.page_entries = [(None, i) for i in range(total_pages)]
        self._total_row_height = total_pages * self.PAGE_ROW_HEIGHT
        try:
            self.pages_canvas.itemconfigure(
                self._pages_window_id, height=self._total_row_height
            )
            self.pages_canvas.configure(
                scrollregion=(
                    0,
                    0,
                    self.pages_canvas.winfo_width(),
                    self._total_row_height,
                )
            )
        except tk.TclError:
            pass
        self.pages_canvas.yview_moveto(0)
        self._update_virtual_rows()
        self._ensure_virtual_poll()
        self._update_thumbnail_buttons()

    def _update_thumbnail_buttons(self):
        """Actualizar el estado habilitado/deshabilitado de los botones de miniaturas."""
        if self.create_thumbnails_button:
            has_pending = bool(self.page_entries) and len(self.page_images) < len(self.page_entries)
            state = "normal" if (has_pending and not self.loading_thumbnails) else "disabled"
            self.create_thumbnails_button.config(state=state)
        if self.stop_thumbnails_button:
            self.stop_thumbnails_button.config(
                state="normal" if self.loading_thumbnails else "disabled"
            )
        ocr_buttons = [b for b in (self.ocr_document_button, getattr(self, "ocr_test_button", None)) if b is not None]
        if ocr_buttons:
            ocr_busy = self._pdf_task_queue is not None
            state = "normal" if (self.pdf_reader and HAS_OCR and not ocr_busy) else "disabled"
            for b in ocr_buttons:
                b.config(state=state)

    def generate_thumbnails(self):
        """Iniciar manualmente la generación de miniaturas pendientes."""
        if not self.pdf_data or not self.page_entries:
            messagebox.showwarning("Advertencia", "No hay PDF cargado")
            return

        if self.loading_thumbnails:
            return

        pending_entries = [
            (None, idx) for _frame, idx in self.page_entries if idx not in self.page_images
        ]
        if not pending_entries:
            self._update_thumbnail_buttons()
            self.status_bar.config(text="Todas las miniaturas ya están generadas")
            return

        for _page_frame, idx in pending_entries:
            hint = self.page_thumb_hints.get(idx)
            if hint is not None and hint.winfo_exists():
                hint.config(text="Cargando vista previa...", foreground="blue")

        self.status_bar.config(text=f"Generando {len(pending_entries)} miniatura(s)...")
        self.start_thumbnail_loading(pending_entries)
        self._update_thumbnail_buttons()

    def stop_thumbnails(self):
        """Detener la generación de miniaturas en curso."""
        if not self.loading_thumbnails:
            self._update_thumbnail_buttons()
            return

        self._stop_and_drain_thumbnails()
        for _page_frame, idx in self.page_entries:
            if idx not in self.page_images:
                hint = self.page_thumb_hints.get(idx)
                if (
                    hint is not None
                    and hint.winfo_exists()
                    and hint.cget("text") == "Cargando vista previa..."
                ):
                    hint.config(text="Miniatura", foreground="#999999")

        self._update_thumbnail_buttons()
        self.status_bar.config(
            text=f"Miniaturas detenidas ({len(self.page_images)}/{len(self.page_entries)} generadas)"
        )

    def start_thumbnail_loading(self, page_entries):
        """Generar miniaturas PIL en background por lotes; PhotoImage se crea en el hilo principal."""
        if not page_entries or not self.pdf_data:
            return

        generation = self.thumbnail_generation
        pdf_bytes = self.pdf_data
        poppler_path = self.poppler_path
        self.loading_thumbnails = True
        self.stop_thumbnail_loading = False
        self._thumb_total = len(page_entries)
        self._thumb_done = 0
        LOGGER.info("Generación de miniaturas iniciada: %s pendientes", self._thumb_total)
        self.status_bar.config(text=f"Creando miniaturas... 0/{self._thumb_total}")

        def load_thumbnails():
            total = len(page_entries)
            for start in range(0, total, self.thumbnail_batch_size):
                if self.stop_thumbnail_loading or generation != self.thumbnail_generation:
                    return

                batch = page_entries[start : start + self.thumbnail_batch_size]
                first_page = batch[0][1] + 1
                last_page = batch[-1][1] + 1

                try:
                    images = convert_from_bytes(
                        pdf_bytes,
                        first_page=first_page,
                        last_page=last_page,
                        dpi=self.thumbnail_dpi,
                        poppler_path=poppler_path,
                    )
                    for offset, (page_frame, page_idx) in enumerate(batch):
                        if self.stop_thumbnail_loading or generation != self.thumbnail_generation:
                            return
                        if offset < len(images):
                            img = images[offset]
                            img.thumbnail((150, 200), Image.Resampling.LANCZOS)
                            # Enviar PIL.Image (thread-safe); PhotoImage se crea en el hilo principal
                            self.thumbnail_queue.put(("thumbnail", generation, page_idx, img, page_frame))
                        else:
                            self.thumbnail_queue.put(("error", generation, page_idx, None, page_frame))
                except Exception as e:
                    LOGGER.error(
                        "Error generando miniaturas %s-%s", first_page, last_page, exc_info=True
                    )
                    print(f"[ERROR] Error generando miniaturas {first_page}-{last_page}: {e}")
                    for page_frame, page_idx in batch:
                        if self.stop_thumbnail_loading or generation != self.thumbnail_generation:
                            return
                        self.thumbnail_queue.put(("error", generation, page_idx, None, page_frame))

            if not self.stop_thumbnail_loading and generation == self.thumbnail_generation:
                self.thumbnail_queue.put(("done", generation, None, None, None))

        thread = threading.Thread(target=load_thumbnails, daemon=True)
        thread.start()
        self.thumbnail_threads = [t for t in self.thumbnail_threads if t.is_alive()]
        self.thumbnail_threads.append(thread)

        self.check_thumbnail_queue()

    def _update_thumbnail_progress(self):
        total = getattr(self, "_thumb_total", 0)
        done = getattr(self, "_thumb_done", 0)
        self.status_bar.config(text=f"Creando miniaturas... {done}/{total}")

    def _render_page_thumbnail_pil(self, page_idx):
        """Renderizar una página a PIL.Image ajustada a miniatura (150x200)."""
        if not self.pdf_data or not self.pdf_reader:
            return None
        if not (0 <= page_idx < len(self.pdf_reader.pages)):
            return None
        try:
            if HAS_FITZ:
                doc = self._get_fitz_doc()
                if doc is not None:
                    pix = doc.load_page(page_idx).get_pixmap(dpi=self.thumbnail_dpi)
                    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                    img.thumbnail((150, 200), Image.Resampling.LANCZOS)
                    return img
            images = convert_from_bytes(
                self.pdf_data,
                first_page=page_idx + 1,
                last_page=page_idx + 1,
                dpi=self.thumbnail_dpi,
                poppler_path=self.poppler_path,
            )
            if images:
                img = images[0]
                img.thumbnail((150, 200), Image.Resampling.LANCZOS)
                return img
        except Exception:
            LOGGER.error(
                "Error renderizando miniatura de la página %s", page_idx + 1, exc_info=True
            )
        return None

    def _show_page_thumbnail(self, page_idx):
        """Mostrar la miniatura de una página al pulsar su marco (bajo demanda)."""
        if page_idx in self.page_images:
            return
        box = self.page_thumb_boxes.get(page_idx)
        if box is None or not box.winfo_exists():
            return
        if self._thumb_single_loading == page_idx:
            return

        hint = self.page_thumb_hints.get(page_idx)
        if hint is not None and hint.winfo_exists():
            hint.config(text="Cargando...", foreground="blue")
        self._thumb_single_loading = page_idx
        img = self._render_page_thumbnail_pil(page_idx)
        self._thumb_single_loading = None

        if not box.winfo_exists():
            return
        if img is None:
            if hint is not None and hint.winfo_exists():
                hint.config(text="[Sin vista previa]", foreground="gray")
            return
        self._mount_page_thumbnail(page_idx, img)
        self.status_bar.config(text=f"Miniatura de la página {page_idx + 1} mostrada")

    def check_thumbnail_queue(self):
        """Procesar la cola de miniaturas de una en una, con 60 ms entre cada creación."""
        self.thumbnail_poll_id = None
        try:
            try:
                result_type, generation, page_idx, pil_image, page_frame = (
                    self.thumbnail_queue.get_nowait()
                )
            except queue.Empty:
                result_type = None

            if result_type is not None:
                if generation == self.thumbnail_generation:
                    if result_type == "thumbnail":
                        # PhotoImage se guarda aunque la fila no exista aún:
                        # se re-monta sola cuando esa página entre en pantalla.
                        self._mount_page_thumbnail(page_idx, pil_image)
                        self._thumb_done += 1
                        self._update_thumbnail_progress()

                    elif result_type == "error":
                        hint = self.page_thumb_hints.get(page_idx)
                        if (
                            hint is not None
                            and hint.winfo_exists()
                            and hint.cget("text") == "Cargando vista previa..."
                        ):
                            hint.config(text="[Sin vista previa]", foreground="gray")
                        self._thumb_done += 1
                        self._update_thumbnail_progress()

                    elif result_type == "done":
                        self.loading_thumbnails = False
                        LOGGER.info(
                            "Miniaturas completadas: %s/%s",
                            getattr(self, "_thumb_done", 0),
                            getattr(self, "_thumb_total", 0),
                        )
                        self.pages_frame.update_idletasks()
                        self.pages_canvas.configure(scrollregion=self.pages_canvas.bbox("all"))
                        self._update_thumbnail_buttons()
                        self.update_status()
                        return

        except Exception as e:
            LOGGER.error("Error procesando cola de miniaturas", exc_info=True)
            print(f"[ERROR] Error procesando cola de miniaturas: {e}")

        if self.loading_thumbnails:
            self.thumbnail_poll_id = self.root.after(60, self.check_thumbnail_queue)

    # ------------------------------------------------------------------
    # Bookmarks
    # ------------------------------------------------------------------
    def _get_bookmark_page(self, item):
        """Obtener el índice de página base-0 de un bookmark usando la API de PyPDF2."""
        if not self.pdf_reader:
            return None

        try:
            return self.pdf_reader.get_destination_page_number(item)
        except Exception:
            pass

        # Respaldo para destinos que almacenen un índice numérico directo
        try:
            if "/Page" in item and isinstance(item["/Page"], (int, float)):
                return int(item["/Page"])
            if "/A" in item and "/D" in item["/A"]:
                dest = item["/A"]["/D"]
                if dest and len(dest) > 0 and isinstance(dest[0], (int, float)):
                    return int(dest[0])
            if "/Dest" in item:
                dest = item["/Dest"]
                if dest and len(dest) > 0 and isinstance(dest[0], (int, float)):
                    return int(dest[0])
        except Exception as e:
            print(f"[DEBUG] No se pudo resolver la página del bookmark: {e}")
        return None

    def _create_display_bookmark_title(self, original_title, is_parent=False):
        max_len = 150 if is_parent else 120
        if len(original_title) <= max_len:
            return original_title
        return original_title[: max_len - 3] + "..."

    def extract_bookmarks(self):
        """Extraer bookmarks del PDF y construir el CheckboxTreeview jerárquico."""
        for widget in self.bookmarks_frame.winfo_children():
            widget.destroy()

        self.bookmarks.clear()
        self.selected_bookmarks.clear()
        self.bookmarks_tree = None

        if not self.pdf_reader or not self.pdf_reader.outline:
            ttk.Label(self.bookmarks_frame, text="No hay bookmarks en este PDF").pack(pady=10)
            self.update_select_all_button()
            return

        self.bookmarks_tree = CheckboxTreeview(
            self.bookmarks_frame,
            columns=("page",),
            show="tree headings",
            selectmode="browse",
        )
        self.bookmarks_tree.heading("#0", text="Título")
        self.bookmarks_tree.heading("page", text="Página")
        self.bookmarks_tree.column("#0", width=360, minwidth=180, stretch=True)
        self.bookmarks_tree.column("page", width=80, minwidth=60, stretch=False)

        bookmarks_scrollbar = ttk.Scrollbar(
            self.bookmarks_frame, orient="vertical", command=self.bookmarks_tree.yview
        )
        self.bookmarks_tree.configure(yscrollcommand=bookmarks_scrollbar.set)

        self.bookmarks_tree.pack(side="left", fill="both", expand=True, padx=(0, 2))
        bookmarks_scrollbar.pack(side="right", fill="y")

        def process_outline(outline, parent_tree_item="", parent_bookmark_index=None, level=0):
            last_bookmark_index = None
            last_tree_item = None

            for item in outline:
                if isinstance(item, list):
                    target_parent_tree = last_tree_item if last_tree_item is not None else parent_tree_item
                    target_parent_idx = (
                        last_bookmark_index if last_bookmark_index is not None else parent_bookmark_index
                    )
                    process_outline(item, target_parent_tree, target_parent_idx, level + 1)
                    continue

                if not (isinstance(item, dict) and "/Title" in item):
                    continue

                try:
                    title = str(item["/Title"])
                    page_num = self._get_bookmark_page(item)
                    is_parent = isinstance(item.get("/Count"), int) and item["/Count"] > 0
                    display_title = self._create_display_bookmark_title(title, is_parent)
                    page_text = f"Página {page_num + 1}" if page_num is not None else "Página ?"

                    tree_item = self.bookmarks_tree.insert(
                        parent_tree_item,
                        "end",
                        text=display_title,
                        values=(page_text,),
                        tags=("unchecked",),
                    )

                    bookmark_idx = len(self.bookmarks)
                    bookmark = {
                        "index": bookmark_idx,
                        "title": title,
                        "display_title": display_title,
                        "outline_item": item,
                        "level": level,
                        "tree_item": tree_item,
                        "page": page_num,
                        "selected": False,
                        "parent_index": parent_bookmark_index,
                        "children": [],
                    }
                    self.bookmarks.append(bookmark)

                    if parent_bookmark_index is not None:
                        self.bookmarks[parent_bookmark_index]["children"].append(bookmark_idx)

                    last_bookmark_index = bookmark_idx
                    last_tree_item = tree_item
                except Exception as e:
                    print(f"[DEBUG] Error procesando bookmark: {e}")

        self.bookmarks_tree.bind("<Double-Button-1>", self._on_bookmark_double_click)
        self.bookmarks_tree.bind("<Button-1>", self._on_bookmarks_click, add=True)
        self._bookmarks_context_menu = tk.Menu(self.bookmarks_tree, tearoff=0)
        self._bookmarks_context_menu.add_command(
            label="Expandir todo", command=self.expand_all_bookmarks
        )
        self._bookmarks_context_menu.add_command(
            label="Colapsar todo", command=self.collapse_all_bookmarks
        )
        self._bookmarks_context_menu.add_separator()
        self._bookmarks_menu_view_page = self._bookmarks_context_menu.add_command(
            label="Ver página", command=self._view_bookmark_page_from_menu, state="disabled"
        )
        self.bookmarks_tree.bind("<Button-3>", self._show_bookmarks_context_menu)
        self._register_drop_target(self.bookmarks_tree, self._on_file_drop)

        process_outline(self.pdf_reader.outline)
        LOGGER.info("Bookmarks extraídos: %s", len(self.bookmarks))
        self.update_select_all_button()

    def _get_bookmark_page_for_item(self, item):
        """Devuelve el índice de página (0-based) del bookmark del item del árbol, o None."""
        for bookmark in self.bookmarks:
            if bookmark.get("tree_item") == item:
                return bookmark.get("page")
        return None

    def _show_bookmarks_context_menu(self, event):
        if not self.bookmarks_tree or not self.bookmarks_tree.winfo_exists():
            return
        self._context_bookmark_page = None
        item = self.bookmarks_tree.identify_row(event.y)
        if item:
            # Seleccionar el item bajo el cursor antes de mostrar el menú
            if self.bookmarks_tree.selection() != (item,):
                self.bookmarks_tree.selection_set(item)
            self._context_bookmark_page = self._get_bookmark_page_for_item(item)
        state = "normal" if self._context_bookmark_page is not None else "disabled"
        self._bookmarks_context_menu.entryconfig(self._bookmarks_menu_view_page, state=state)
        try:
            self._bookmarks_context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._bookmarks_context_menu.grab_release()

    def _view_bookmark_page_from_menu(self):
        """Mostrar en la vista previa la página del bookmark elegido en el menú contextual."""
        page_num = getattr(self, "_context_bookmark_page", None)
        if page_num is not None:
            self.view_page(page_num)

    def _set_bookmarks_open_state(self, open_state, parent=""):
        if not self.bookmarks_tree or not self.bookmarks_tree.winfo_exists():
            return
        for item in self.bookmarks_tree.get_children(parent):
            if self.bookmarks_tree.get_children(item):
                self.bookmarks_tree.item(item, open=open_state)
                self._set_bookmarks_open_state(open_state, item)

    def expand_all_bookmarks(self):
        """Expandir todos los nodos con hijos del árbol de bookmarks."""
        self._set_bookmarks_open_state(True)

    def collapse_all_bookmarks(self):
        """Colapsar todos los nodos con hijos del árbol de bookmarks."""
        self._set_bookmarks_open_state(False)

    def _sync_bookmarks_from_tree(self):
        if not self.bookmarks_tree or not self.bookmarks_tree.winfo_exists():
            return
        self.selected_bookmarks = set(self.bookmarks_tree.get_checked())
        self.bookmarks_to_delete.clear()
        for bookmark in self.bookmarks:
            is_checked = bookmark.get("tree_item") in self.selected_bookmarks
            bookmark["selected"] = is_checked
            if is_checked:
                self.bookmarks_to_delete.add(bookmark["index"])

    def _expander_bounds(self, y):
        """Devuelve (x_ini, x_fin) de la zona del expansor '+' en la fila dada."""
        tree = self.bookmarks_tree
        width = tree.winfo_width()
        ind_start = image_start = None
        ind_end = 0
        x = 0
        while x < width:
            elem = tree.identify_element(x, y)
            if elem == "Treeitem.indicator":
                if ind_start is None:
                    ind_start = x
                ind_end = x
            elif elem == "image":
                image_start = x
                break
            elif elem == "text":
                break
            x += 1
        if ind_start is None:
            return None
        return ind_start, (image_start - 1 if image_start is not None else ind_end)

    def _on_bookmarks_click(self, event=None):
        """Gestionar clics en el árbol de bookmarks.

        - El check solo cambia pulsando directamente sobre el checkbox (lo hace
          CheckboxTreeview al detectar el elemento "image"); el resto de la fila
          solo selecciona el item.
        - La zona del expansor '+' se amplía unos píxeles hacia la izquierda
          para facilitar el despliegue de nodos con hijos.
        """
        if event is None or not self.bookmarks_tree:
            return
        try:
            item = self.bookmarks_tree.identify_row(event.y)
            if not item:
                return

            # Selección simple: solo el bookmark clicado queda marcado
            if self.bookmarks_tree.selection() != (item,):
                self.bookmarks_tree.selection_set(item)

            element = self.bookmarks_tree.identify_element(event.x, event.y)
            if (
                element not in ("Treeitem.indicator", "image")
                and self.bookmarks_tree.get_children(item)
            ):
                bounds = self._expander_bounds(event.y)
                if bounds and bounds[0] - 6 <= event.x <= bounds[1]:
                    self.bookmarks_tree.item(item, open=not self.bookmarks_tree.item(item, "open"))
                    return "break"

            self.root.after_idle(self._finish_bookmark_toggle)
        except Exception as e:
            print(f"[ERROR] Error en click de bookmarks: {e}")

    def _finish_bookmark_toggle(self):
        self._sync_bookmarks_from_tree()
        self.update_status()
        self.update_select_all_button()

    def _on_bookmark_double_click(self, event=None):
        """Navegar a la página correspondiente al hacer doble clic en un bookmark."""
        if event is None or not self.bookmarks_tree:
            return
        try:
            item = self.bookmarks_tree.identify_row(event.y)
            if not item:
                return
            page_num = self._get_bookmark_page_for_item(item)
            if page_num is not None:
                self.view_page(page_num)
        except Exception as e:
            print(f"[ERROR] Error en doble clic de bookmark: {e}")

    def toggle_select_all_bookmarks(self):
        if not self.bookmarks or not self.bookmarks_tree:
            messagebox.showinfo("Información", "No hay bookmarks para marcar")
            return
        if len(self.bookmarks_to_delete) == len(self.bookmarks):
            self.deselect_all_bookmarks()
        else:
            self.select_all_bookmarks()

    def select_all_bookmarks(self):
        if not self.bookmarks_tree:
            return
        self.bookmarks_tree.check_all()
        self._sync_bookmarks_from_tree()
        self.update_select_all_button()
        self.update_status()
        self.status_bar.config(text=f"Todos los {len(self.bookmarks)} bookmarks marcados para eliminación")

    def deselect_all_bookmarks(self):
        if not self.bookmarks_tree:
            return
        self.bookmarks_tree.uncheck_all()
        self._sync_bookmarks_from_tree()
        self.update_select_all_button()
        self.update_status()
        self.status_bar.config(text="Todos los bookmarks deseleccionados")

    def update_select_all_button(self):
        if self.select_all_button:
            if self.bookmarks and len(self.bookmarks_to_delete) == len(self.bookmarks):
                self.select_all_button.config(text="Deseleccionar Todos")
            else:
                self.select_all_button.config(text="Marcar Todos")

    def search_and_select_bookmarks(self):
        """Buscar por texto y marcar: bookmarks (y sus páginas) o solo páginas con el texto."""
        search_text = self.bookmark_search_var.get().strip()
        if not search_text:
            self.status_bar.config(text="Ingrese texto para buscar")
            return

        if self.search_pages_var.get():
            self._search_and_mark_pages_text(search_text)
            return

        if not self.bookmarks_tree or not self.bookmarks:
            self.status_bar.config(text="No hay bookmarks cargados")
            return

        search_lower = search_text.lower()
        matches_found = 0
        matched_pages = set()

        try:
            self.bookmarks_tree.uncheck_all()
            self.selected_bookmarks.clear()
            self.bookmarks_to_delete.clear()
            self.pages_to_delete.clear()

            for bookmark in self.bookmarks:
                if (
                    search_lower in bookmark["title"].lower()
                    or search_lower in bookmark["display_title"].lower()
                ):
                    tree_item = bookmark["tree_item"]
                    self.bookmarks_tree.change_state(tree_item, "checked")
                    self.selected_bookmarks.add(tree_item)
                    self.bookmarks_to_delete.add(bookmark["index"])
                    bookmark["selected"] = True
                    matches_found += 1
                    page_num = bookmark.get("page")
                    if page_num is not None and 0 <= page_num < len(self.pdf_reader.pages):
                        matched_pages.add(page_num)
                else:
                    bookmark["selected"] = False

            for page_idx in matched_pages:
                self.pages_to_delete.add(page_idx)
            for page_idx, var in self.page_vars.items():
                var.set(page_idx in self.pages_to_delete)

            self.update_select_all_button()
            self.update_status()
            if matches_found > 0:
                self.status_bar.config(
                    text=(
                        f"Se encontraron y marcaron {matches_found} bookmarks "
                        f"y {len(matched_pages)} páginas con '{search_text}'"
                    )
                )
            else:
                self.status_bar.config(text=f"No se encontraron bookmarks con '{search_text}'")
        except Exception as e:
            self.status_bar.config(text=f"Error buscando bookmarks: {e}")

    def start_full_ocr(self, limit=None, ask_save=True):
        """OCR de páginas sin capa de texto; guarda el texto en _ocr_text_cache.

        limit: procesa como máximo las N primeras páginas (prueba rápida).
        ask_save: preguntar si guardar el PDF automáticamente al terminar.
        """
        if not HAS_OCR:
            messagebox.showinfo(
                "OCR no disponible",
                "El OCR de Windows no está disponible (faltan los paquetes winrt-*).",
            )
            return
        if not self.pdf_reader:
            messagebox.showwarning("Advertencia", "No hay PDF cargado")
            return
        if not self.pdf_data:
            return

        # Ofrecer guardar el PDF nada mas terminar el OCR: son dos procesos
        # largos y encadenarlos ahorra una espera manual. En la prueba de 3
        # paginas no se pregunta.
        self._pending_ocr_save = None
        if ask_save and messagebox.askyesno(
            "OCR y guardado",
            "¿Deseas guardar el PDF al terminar el OCR?\n\n"
            "Así te liberas de tener que esperar para guardar, que son dos "
            "procesos largos.\n\nAhora te pregunto el nombre de archivo de destino.",
        ):
            destino = filedialog.asksaveasfilename(
                title="Guardar PDF tras el OCR",
                defaultextension=".pdf",
                filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
                initialfile=self._default_output_name(for_ocr=True),
            )
            if destino:
                self._pending_ocr_save = destino
                LOGGER.info("Guardado automatico tras OCR: %s", destino)
            else:
                LOGGER.info("Guardado tras OCR cancelado por el usuario")

        pdf_data = self.pdf_data
        ocr_cfg = self._ocr_config()
        preprocess = bool(self.ocr_preprocess_var.get())
        if preprocess:
            LOGGER.info("OCR con pre-procesado de imagen activado: %s", ocr_cfg)
        total_pages = len(self.pdf_reader.pages)
        scan_pages = min(total_pages, limit) if limit else total_pages
        LOGGER.info("OCR completo iniciado: %s páginas (escaneando %s)", total_pages, scan_pages)

        def work(q):
            local_doc = None
            try:
                local_doc = fitz.open(stream=pdf_data, filetype="pdf")
                jobs = []
                last_pct = -1
                for page_idx in range(scan_pages):
                    try:
                        page = local_doc.load_page(page_idx)
                        page_text = page.get_text()
                    except Exception:
                        page_text = ""
                        page = None
                    if not page_text.strip() and page is not None:
                        try:
                            png = page.get_pixmap(dpi=ocr_cfg["dpi"]).tobytes("png")
                            if preprocess:
                                png = _preprocess_for_ocr(png, ocr_cfg)
                            jobs.append((page_idx, png))
                        except Exception:
                            pass
                    pct = int((page_idx + 1) / max(scan_pages, 1) * 50)
                    if pct != last_pct:
                        last_pct = pct
                        q.put(
                            (
                                "progress",
                                pct,
                                f"OCR del documento... {page_idx + 1}/{scan_pages} (texto)",
                            )
                        )

                cache = {}
                done = 0
                chunk_size = 10
                total_jobs = max(len(jobs), 1)

                def _ocr_progress(idx, hechas, _total):
                    """Informar la página exacta que se está reconociendo."""
                    overall = done + hechas
                    pct = 50 + int(overall / total_jobs * 50)
                    q.put(
                        (
                            "progress",
                            pct,
                            f"OCR página {idx + 1}/{scan_pages} "
                            f"({overall}/{len(jobs)} páginas-imagen)",
                        )
                    )

                for start in range(0, len(jobs), chunk_size):
                    chunk = jobs[start : start + chunk_size]
                    try:
                        results = asyncio.run(_ocr_jobs(chunk, _ocr_progress))
                    except Exception as e:
                        LOGGER.error("Error en lote OCR %s-%s", start, start + len(chunk), exc_info=True)
                        results = {}
                    for idx, res in results.items():
                        if isinstance(res, dict) and (res.get("text") or "").strip():
                            cache[idx] = res
                    done += len(chunk)
                    q.put(
                        (
                            "progress",
                            50 + int(done / total_jobs * 50),
                            f"OCR página {chunk[-1][0] + 1}/{scan_pages} "
                            f"({done}/{len(jobs)} páginas-imagen)",
                        )
                    )
                q.put(("done", cache))
            except Exception as e:
                q.put(("error", f"Error en OCR del documento: {e}"))
            finally:
                if local_doc is not None:
                    try:
                        local_doc.close()
                    except Exception:
                        pass

        self._run_pdf_task(
            "OCR del documento...",
            work,
            self._finish_full_ocr,
        )

    def _finish_full_ocr(self, cache):
        """Aplicar el resultado del OCR completo: actualizar cachés y estado."""
        texts = {}
        words = {}
        for idx, res in cache.items():
            if isinstance(res, dict):
                texts[idx] = res.get("text", "")
                words[idx] = res
            else:
                texts[idx] = res
        self._ocr_text_cache.update(texts)
        self._ocr_words_cache.update(words)
        self.update_status()
        LOGGER.info("OCR del documento completado: %s páginas reconocidas", len(cache))
        self.status_bar.config(
            text=f"OCR completado: {len(cache)} páginas-imagen reconocidas "
                 f"(usa Guardar PDF para incrustar el texto)"
        )
        # Si el usuario pidio guardar al terminar el OCR, encadenar el guardado
        pendiente = getattr(self, "_pending_ocr_save", None)
        self._pending_ocr_save = None
        if pendiente:
            LOGGER.info("Iniciando guardado automatico tras OCR: %s", pendiente)
            self.status_bar.config(text="OCR completado — guardando PDF...")
            self._save_pdf_to(pendiente)

    def _search_and_mark_pages_text(self, search_text):
        """Marcar solo las páginas cuyo texto contiene search_text (sin tocar bookmarks).

        La extracción de texto se hace en un hilo secundario para no congelar la UI.
        """
        if not self.pdf_reader:
            self.status_bar.config(text="No hay PDF cargado")
            return

        if not HAS_FITZ:
            self.status_bar.config(text="Búsqueda en páginas no disponible (falta pymupdf)")
            return

        pdf_data = self.pdf_data
        total_pages = len(self.pdf_reader.pages)
        # Coincidencia exacta: el texto completo de la página (normalizado)
        # debe ser igual al término buscado; si hay más texto, no se marca.
        search_norm = " ".join(search_text.split()).lower()
        # Caché de OCR previo (menú Herramientas > OCR del Documento)
        ocr_cache = dict(getattr(self, "_ocr_text_cache", {}))
        LOGGER.info("Búsqueda de texto exacto en páginas: '%s' (%s páginas)", search_text, total_pages)

        def work(q):
            local_doc = None
            matched = []
            try:
                local_doc = fitz.open(stream=pdf_data, filetype="pdf")
                ocr_jobs = []
                last_pct = -1
                for page_idx in range(total_pages):
                    try:
                        page = local_doc.load_page(page_idx)
                        page_text = page.get_text()
                    except Exception:
                        page_text = ""
                        page = None
                    page_norm = " ".join(page_text.split()).lower()
                    if page_norm:
                        if page_norm == search_norm:
                            matched.append(page_idx)
                    else:
                        cached_text = ocr_cache.get(page_idx)
                        if cached_text:
                            if " ".join(cached_text.split()).lower() == search_norm:
                                matched.append(page_idx)
                        elif HAS_OCR and page is not None:
                            # Página sin capa de texto (portadillas/imágenes):
                            # se renderiza y se pasa por OCR de Windows.
                            try:
                                pix = page.get_pixmap(dpi=200)
                                ocr_jobs.append((page_idx, pix.tobytes("png")))
                            except Exception:
                                pass
                    pct = int((page_idx + 1) / max(total_pages, 1) * 100)
                    if pct != last_pct:
                        last_pct = pct
                        q.put(
                            (
                                "progress",
                                pct,
                                f"Buscando texto exacto en páginas... {page_idx + 1}/{total_pages}",
                            )
                        )
                if ocr_jobs:
                    q.put(
                        (
                            "progress",
                            100,
                            f"Reconociendo texto en {len(ocr_jobs)} páginas-imagen...",
                        )
                    )
                    try:
                        ocr_results = asyncio.run(_ocr_jobs(ocr_jobs))
                    except Exception as e:
                        LOGGER.error("Error en OCR de páginas", exc_info=True)
                        ocr_results = {}
                    for idx, res in ocr_results.items():
                        text = res.get("text", "") if isinstance(res, dict) else (res or "")
                        if " ".join(text.split()).lower() == search_norm:
                            matched.append(idx)
                matched.sort()
                q.put(("done", matched))
            except Exception as e:
                LOGGER.error("Error en búsqueda de texto", exc_info=True)
                q.put(("error", f"Error buscando en páginas: {e}"))
            finally:
                if local_doc is not None:
                    try:
                        local_doc.close()
                    except Exception:
                        pass

        self._run_pdf_task(
            "Buscando texto en las páginas...",
            work,
            lambda matched: self._finish_text_search(matched, search_text),
        )

    def _finish_text_search(self, matched_pages, search_text):
        """Aplicar en la UI el resultado de la búsqueda de texto en páginas."""
        self.bookmarks_to_delete.clear()
        self.selected_bookmarks.clear()
        self.pages_to_delete.clear()
        if self.bookmarks_tree and self.bookmarks_tree.winfo_exists():
            self.bookmarks_tree.uncheck_all()

        for page_idx in matched_pages:
            self.pages_to_delete.add(page_idx)
        for page_idx, var in self.page_vars.items():
            var.set(page_idx in self.pages_to_delete)

        self.update_select_all_button()
        self.update_status()
        count = len(matched_pages)
        LOGGER.info("Búsqueda de texto completada: %s páginas marcadas", count)
        if count > 0:
            self.status_bar.config(text=f"Se marcaron {count} páginas con '{search_text}'")
        else:
            self.status_bar.config(text=f"No se encontraron páginas con '{search_text}'")

    # ------------------------------------------------------------------
    # Selección de páginas
    # ------------------------------------------------------------------
    def toggle_page(self, page_idx, var):
        if var.get():
            self.pages_to_delete.add(page_idx)
        else:
            self.pages_to_delete.discard(page_idx)
        self.update_status()

    def update_page_checkbox(self, page_index, checked):
        """Actualizar el checkbox de una página específica por índice exacto."""
        var = self.page_vars.get(page_index)
        if var is not None:
            var.set(bool(checked))

    def apply_page_range(self):
        """Agregar páginas de un rango (ej. '1-5, 8, 12-15') a la selección actual."""
        if not self.pdf_reader:
            messagebox.showwarning("Advertencia", "No hay PDF cargado")
            return

        range_text = self.page_range_var.get().strip()
        if not range_text:
            messagebox.showwarning("Advertencia", "Ingrese un rango de páginas")
            return

        try:
            pages_to_select = self.parse_page_range(range_text)
            if not pages_to_select:
                messagebox.showwarning("Advertencia", "No se encontraron páginas válidas en el rango")
                return

            existing_selections = self.pages_to_delete.copy()
            total_pages = len(self.pdf_reader.pages)
            valid_pages = []
            invalid_pages = []
            newly_selected = []

            for page_num in pages_to_select:
                if 1 <= page_num <= total_pages:
                    page_index = page_num - 1
                    was_selected = page_index in existing_selections
                    self.pages_to_delete.add(page_index)
                    self.update_page_checkbox(page_index, True)
                    valid_pages.append(page_num)
                    if not was_selected:
                        newly_selected.append(page_num)
                else:
                    invalid_pages.append(page_num)

            self.update_status()

            if valid_pages:
                message = f"Páginas procesadas: {len(valid_pages)}\n"
                if newly_selected:
                    message += f"Nuevas páginas seleccionadas: {len(newly_selected)}\n"
                if existing_selections:
                    message += f"Selecciones previas mantenidas: {len(existing_selections)}\n"
                message += f"Total seleccionadas: {len(self.pages_to_delete)}"
                if invalid_pages:
                    message += f"\nPáginas inválidas (ignoradas): {', '.join(map(str, invalid_pages))}"
                messagebox.showinfo("Rango Aplicado", message)
            else:
                messagebox.showwarning("Advertencia", "No se seleccionaron páginas válidas")

        except Exception as e:
            messagebox.showerror("Error", f"Error al procesar rango: {e}")

    def parse_page_range(self, range_text):
        """Parsear texto de rango y retornar lista ordenada de números de página base-1."""
        pages = set()
        for part in range_text.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                try:
                    start, end = part.split("-", 1)
                    start_num = int(start.strip())
                    end_num = int(end.strip())
                    if start_num > end_num:
                        start_num, end_num = end_num, start_num
                    pages.update(range(start_num, end_num + 1))
                except ValueError:
                    continue
            else:
                try:
                    pages.add(int(part))
                except ValueError:
                    continue
        return sorted(pages)

    def _has_poppler(self):
        return bool(self.poppler_path) or shutil.which("pdftoppm") is not None

    def _is_image_mostly_blank(self, pil_image, white_threshold=245, max_dark_ratio=0.002):
        """Determinar si una imagen renderizada de página es prácticamente blanca."""
        gray = pil_image.convert("L")
        try:
            min_val, _max_val = ImageStat.Stat(gray).extrema[0]
            if min_val >= white_threshold:
                return True
            hist = gray.histogram()
            total_pixels = max(1, gray.width * gray.height)
            dark_pixels = sum(hist[:white_threshold])
            return (dark_pixels / total_pixels) <= max_dark_ratio
        finally:
            gray.close()

    def _classify_page_fast(self, page):
        """Clasificar página sin renderizar: True (blanca), False (con contenido), None (dudosa)."""
        has_annots = bool(page.get("/Annots"))

        # 1. Revisar el stream de contenido crudo ANTES de llamar al lento extract_text()
        raw_data = b""
        try:
            contents = page.get_contents()
            if contents is not None:
                raw_data = contents.get_data() or b""
        except Exception:
            raw_data = b""

        if not raw_data.strip() and not has_annots:
            return True

        has_xobjects = False
        try:
            resources = page.get("/Resources")
            if resources:
                resources = resources.get_object()
                xobjects = resources.get("/XObject") if hasattr(resources, "get") else None
                if xobjects:
                    xobjects = xobjects.get_object()
                    has_xobjects = bool(xobjects)
        except Exception:
            has_xobjects = True

        # 2. Solo invocar extract_text() si realmente existen operadores de texto
        has_text_ops = any(op in raw_data for op in (b"Tj", b"TJ", b"'", b'"'))
        if has_text_ops:
            try:
                if (page.extract_text() or "").strip():
                    return False
            except Exception:
                pass

        if not has_xobjects and not has_annots and not has_text_ops and not raw_data.strip():
            return True

        return None

    def _stop_blank_scan(self):
        self.blank_scan_cancel = True
        self.blank_scan_running = False
        if self.blank_scan_poll_id is not None:
            try:
                self.root.after_cancel(self.blank_scan_poll_id)
            except tk.TclError:
                pass
            self.blank_scan_poll_id = None
        while not self.blank_scan_queue.empty():
            try:
                self.blank_scan_queue.get_nowait()
            except queue.Empty:
                break
        if hasattr(self, "blank_pages_button") and self.blank_pages_button:
            self.blank_pages_button.config(text="Eliminar en Blanco", state="normal")

    def mark_blank_pages(self):
        """Detectar páginas en blanco en background y marcarlas en pages_to_delete."""
        if self.blank_scan_running:
            self._stop_blank_scan()
            self.hide_progress()
            self.status_bar.config(text="Análisis de páginas en blanco cancelado")
            return

        if not self.pdf_reader or not self.pdf_data:
            messagebox.showwarning("Advertencia", "No hay PDF cargado")
            return

        total_pages = len(self.pdf_reader.pages)
        if total_pages == 0:
            messagebox.showinfo("Información", "El PDF no tiene páginas")
            return

        self._stop_blank_scan()
        self.blank_scan_running = True
        self.blank_scan_cancel = False
        self.blank_pages_button.config(text="Cancelar Análisis", state="normal")
        LOGGER.info("Análisis de páginas en blanco iniciado (%s páginas)", total_pages)
        self.show_progress("Analizando páginas en blanco...")
        self.update_progress(0)

        pdf_bytes = self.pdf_data
        pdf_path = self.pdf_path if (self.pdf_path and os.path.exists(self.pdf_path)) else None
        poppler_path = self.poppler_path
        has_poppler = self._has_poppler()

        def worker():
            try:
                reader = PdfReader(io.BytesIO(pdf_bytes))
                blank_pages = []
                ambiguous = []

                # Fase 1: comprobación rápida de texto y estructura (sin Poppler)
                for idx, page in enumerate(reader.pages):
                    if self.blank_scan_cancel:
                        return
                    result = self._classify_page_fast(page)
                    if result is True:
                        blank_pages.append(idx)
                    elif result is None:
                        ambiguous.append(idx)
                    if (idx + 1) % 5 == 0 or idx + 1 == total_pages:
                        pct = ((idx + 1) / total_pages) * (50 if (has_poppler and ambiguous) else 100)
                        self.blank_scan_queue.put(("progress", pct, f"Analizando texto {idx + 1}/{total_pages}..."))

                # Fase 2: verificación visual por lotes solo para páginas ambiguas
                if ambiguous and has_poppler:
                    # Agrupar en rangos contiguos de hasta 10 páginas para no relanzar pdftoppm por cada página
                    ranges = []
                    start = ambiguous[0]
                    prev = ambiguous[0]
                    for idx in ambiguous[1:]:
                        if idx == prev + 1 and (idx - start + 1) <= 10:
                            prev = idx
                        else:
                            ranges.append((start, prev))
                            start = idx
                            prev = idx
                    ranges.append((start, prev))

                    ambiguous_set = set(ambiguous)
                    checked = 0
                    total_amb = len(ambiguous)

                    for r_start, r_end in ranges:
                        if self.blank_scan_cancel:
                            return
                        try:
                            if pdf_path and len(pdf_bytes) > 5 * 1024 * 1024:
                                images = convert_from_path(
                                    pdf_path,
                                    first_page=r_start + 1,
                                    last_page=r_end + 1,
                                    dpi=24,
                                    poppler_path=poppler_path,
                                    thread_count=1,
                                )
                            else:
                                images = convert_from_bytes(
                                    pdf_bytes,
                                    first_page=r_start + 1,
                                    last_page=r_end + 1,
                                    dpi=24,
                                    poppler_path=poppler_path,
                                    thread_count=1,
                                )
                            for offset, img in enumerate(images):
                                page_idx = r_start + offset
                                try:
                                    if page_idx in ambiguous_set and self._is_image_mostly_blank(img):
                                        blank_pages.append(page_idx)
                                finally:
                                    img.close()
                        except Exception as e:
                            print(f"[DEBUG] Error verificando páginas {r_start + 1}-{r_end + 1}: {e}")

                        checked += (r_end - r_start + 1)
                        pct = 50 + (min(checked, total_amb) / max(total_amb, 1)) * 50
                        self.blank_scan_queue.put(
                            ("progress", pct, f"Verificando visualmente {min(checked, total_amb)}/{total_amb}...")
                        )

                blank_pages.sort()
                self.blank_scan_queue.put(("done", blank_pages, has_poppler))
            except Exception as e:
                self.blank_scan_queue.put(("error", str(e), False))

        threading.Thread(target=worker, daemon=True).start()
        self._poll_blank_scan_queue()

    def _poll_blank_scan_queue(self):
        self.blank_scan_poll_id = None
        try:
            while True:
                try:
                    msg_type, payload, extra = self.blank_scan_queue.get_nowait()
                except queue.Empty:
                    break

                if msg_type == "progress":
                    self.progress_var.set(payload)
                    self.status_bar.config(text=extra)
                elif msg_type == "error":
                    self.blank_scan_running = False
                    self.blank_pages_button.config(text="Eliminar en Blanco", state="normal")
                    self.hide_progress()
                    LOGGER.error("Error analizando páginas en blanco: %s", payload)
                    messagebox.showerror("Error", f"Error analizando páginas en blanco: {payload}")
                    return
                elif msg_type == "done":
                    self.blank_scan_running = False
                    self.blank_pages_button.config(text="Eliminar en Blanco", state="normal")
                    self.hide_progress()
                    LOGGER.info(
                        "Análisis de páginas en blanco completado: %s en blanco", len(payload)
                    )
                    self._apply_blank_pages_result(payload, extra)
                    return
        except Exception as e:
            LOGGER.error("Error en cola de páginas en blanco", exc_info=True)
            print(f"[ERROR] Error en cola de páginas en blanco: {e}")

        if self.blank_scan_running:
            self.blank_scan_poll_id = self.root.after(100, self._poll_blank_scan_queue)

    def _apply_blank_pages_result(self, blank_pages, used_visual_check):
        if not blank_pages:
            note = (
                ""
                if used_visual_check
                else "\n\n(Poppler no está disponible: no se pudieron analizar páginas escaneadas/imagen.)"
            )
            messagebox.showinfo("Sin resultados", f"No se encontraron páginas en blanco.{note}")
            self.update_status()
            return

        newly_marked = []
        for idx in blank_pages:
            if idx not in self.pages_to_delete:
                newly_marked.append(idx)
            self.pages_to_delete.add(idx)
            self.update_page_checkbox(idx, True)

        self.update_status()

        page_list = ", ".join(str(idx + 1) for idx in blank_pages[:30])
        if len(blank_pages) > 30:
            page_list += f", ... (+{len(blank_pages) - 30} más)"

        note = (
            ""
            if used_visual_check
            else "\n\n(Nota: sin Poppler solo se detectan páginas sin texto ni imágenes.)"
        )
        messagebox.showinfo(
            "Páginas en blanco detectadas",
            f"Se encontraron {len(blank_pages)} página(s) en blanco ({len(newly_marked)} nueva(s) marcada(s)):\n"
            f"{page_list}\n\n"
            f"Se han marcado para eliminar. Pulsa \"Guardar PDF\" para guardar el resultado.{note}",
        )

    def clear_selection(self):
        """Limpiar selección de páginas y bookmarks sin destruir las vistas."""
        self.pages_to_delete.clear()
        self.bookmarks_to_delete.clear()
        self.selected_bookmarks.clear()

        for var in self.page_vars.values():
            var.set(False)

        if self.bookmarks_tree and self.bookmarks_tree.winfo_exists():
            self.bookmarks_tree.uncheck_all()

        for bookmark in self.bookmarks:
            bookmark["selected"] = False

        self.update_select_all_button()
        self.update_status()
        self.status_bar.config(text="Selección limpiada")

    # ------------------------------------------------------------------
    # Construcción y guardado del PDF modificado
    # ------------------------------------------------------------------
    def _find_closest_surviving_page(self, page_idx, total_pages, pages_to_delete=None):
        """Encontrar la página sobreviviente más cercana a page_idx."""
        if pages_to_delete is None:
            pages_to_delete = self.pages_to_delete
        for next_page in range(page_idx + 1, total_pages):
            if next_page not in pages_to_delete:
                return next_page
        for prev_page in range(page_idx - 1, -1, -1):
            if prev_page not in pages_to_delete:
                return prev_page
        return None

    def _build_modified_pdf_writer(
        self,
        progress_cb=None,
        pdf_reader=None,
        pages_to_delete=None,
        bookmarks_to_delete=None,
        bookmarks=None,
    ):
        """Construir un PdfWriter sin las páginas/bookmarks seleccionados, preservando jerarquía.

        Los parámetros opcionales permiten ejecutar la construcción en un hilo
        secundario con instantáneas de los datos (evita leer estado de UI mutante).
        """
        if pdf_reader is None:
            pdf_reader = self.pdf_reader
        if pages_to_delete is None:
            pages_to_delete = self.pages_to_delete
        if bookmarks_to_delete is None:
            bookmarks_to_delete = self.bookmarks_to_delete
        if bookmarks is None:
            bookmarks = self.bookmarks

        def _progress(pct, text=None):
            if progress_cb is not None:
                progress_cb(pct, text)
            else:
                self.update_progress(pct)
                if text:
                    self.status_bar.config(text=text)

        pdf_writer = PdfWriter()
        total_pages = len(pdf_reader.pages)
        page_mapping = {}

        for i, page in enumerate(pdf_reader.pages):
            if i not in pages_to_delete:
                page_mapping[i] = len(pdf_writer.pages)
                pdf_writer.add_page(page)
            _progress(
                20 + ((i + 1) / max(total_pages, 1)) * 60,
                f"Procesando páginas... {i + 1}/{total_pages}",
            )

        _progress(85, "Procesando bookmarks...")

        if len(pdf_writer.pages) > 0 and bookmarks:
            writer_items = {}
            max_page_idx = len(pdf_writer.pages) - 1

            # Los bookmarks están en orden de aparición (los padres siempre preceden a sus hijos)
            for bookmark in bookmarks:
                idx = bookmark["index"]
                if idx in bookmarks_to_delete:
                    continue

                original_page = bookmark.get("page")
                if original_page is None:
                    new_page_num = 0
                elif original_page in page_mapping:
                    new_page_num = page_mapping[original_page]
                else:
                    closest = self._find_closest_surviving_page(
                        original_page, total_pages, pages_to_delete
                    )
                    new_page_num = page_mapping.get(closest, 0) if closest is not None else 0

                new_page_num = max(0, min(new_page_num, max_page_idx))

                # Subir por la cadena de ancestros hasta encontrar el primer padre conservado
                parent_idx = bookmark.get("parent_index")
                writer_parent = None
                while parent_idx is not None:
                    if parent_idx in writer_items:
                        writer_parent = writer_items[parent_idx]
                        break
                    parent_idx = bookmarks[parent_idx].get("parent_index")

                writer_items[idx] = pdf_writer.add_outline_item(
                    bookmark["title"],
                    new_page_num,
                    parent=writer_parent,
                )

        return pdf_writer

    def remove_selected(self):
        """Eliminar páginas y bookmarks seleccionados del documento en memoria."""
        if not self.pdf_path or not self.pdf_reader:
            messagebox.showwarning("Advertencia", "No hay PDF cargado")
            return

        if not self.pages_to_delete and not self.bookmarks_to_delete:
            messagebox.showinfo("Información", "No hay páginas o bookmarks seleccionados para quitar")
            return

        result = messagebox.askyesno(
            "Confirmar Eliminación",
            f"¿Está seguro de quitar {len(self.pages_to_delete)} página(s) y "
            f"{len(self.bookmarks_to_delete)} bookmark(s) de la vista?\n\n"
            f"Esta acción no se puede deshacer.",
        )
        if not result:
            return

        pdf_reader_snapshot = self.pdf_reader
        pdf_data_snapshot = self.pdf_data
        pages_snapshot = set(self.pages_to_delete)
        bookmarks_snapshot = set(self.bookmarks_to_delete)
        bookmarks_list = list(self.bookmarks)
        removed_pages = len(pages_snapshot)
        removed_bookmarks = len(bookmarks_snapshot)
        words_cache = getattr(self, "_ocr_words_cache", {}) or {}
        ocr_snapshot = {}
        for i, t in (getattr(self, "_ocr_text_cache", {}) or {}).items():
            ocr_snapshot[i] = words_cache.get(i) or {"text": t}
        total_pages_snapshot = len(pdf_reader_snapshot.pages)
        kept_indices = [i for i in range(total_pages_snapshot) if i not in pages_snapshot]
        page_mapping = {orig: new for new, orig in enumerate(kept_indices)}
        new_ocr_cache = {
            page_mapping[i]: entry for i, entry in ocr_snapshot.items() if i in page_mapping
        }

        def work(q):
            q.put(("progress", 10, "Construyendo nuevo PDF..."))
            writer = self._build_modified_pdf_writer(
                progress_cb=lambda pct, text: q.put(("progress", pct, text)),
                pdf_reader=pdf_reader_snapshot,
                pages_to_delete=pages_snapshot,
                bookmarks_to_delete=bookmarks_snapshot,
                bookmarks=bookmarks_list,
            )
            q.put(("progress", 90, "Escribiendo PDF..."))
            stream = io.BytesIO()
            writer.write(stream)
            pdf_bytes = stream.getvalue()
            writer = None
            if ocr_snapshot:
                q.put(("progress", 95, "Insertando texto OCR..."))
                pdf_bytes = _embed_ocr_text(pdf_bytes, ocr_snapshot, page_mapping)
            q.put(("done", (pdf_bytes, new_ocr_cache)))

        self._run_pdf_task(
            "Quitando elementos seleccionados...",
            work,
            lambda payload: self._finish_remove_selected(
                payload[0], removed_pages, removed_bookmarks, payload[1]
            ),
        )

    def _finish_remove_selected(self, pdf_data, removed_pages, removed_bookmarks,
                                new_ocr_cache=None):
        try:
            self.pdf_data = pdf_data
            self.pdf_reader = PdfReader(io.BytesIO(self.pdf_data))
            self._close_fitz_doc()
            if new_ocr_cache is not None:
                self._ocr_text_cache = {
                    i: (e.get("text", "") if isinstance(e, dict) else e)
                    for i, e in new_ocr_cache.items()
                }
                self._ocr_words_cache = {
                    i: e for i, e in new_ocr_cache.items() if isinstance(e, dict)
                }

            self.pages_to_delete.clear()
            self.bookmarks_to_delete.clear()
            self.selected_bookmarks.clear()
            self.current_preview_page = None
            self._preview_pil = None
            self.preview_canvas.delete("all")
            self._update_preview_nav()

            self.display_pages()
            self.extract_bookmarks()
            self.update_select_all_button()
            self.update_status()
            self.root.after(200, lambda: self.view_page(0))

            LOGGER.info(
                "Elementos quitados: %s páginas, %s bookmarks; quedan %s páginas",
                removed_pages,
                removed_bookmarks,
                len(self.pdf_reader.pages),
            )
            messagebox.showinfo(
                "Éxito", f"Elementos quitados exitosamente. Quedan {len(self.pdf_reader.pages)} páginas."
            )
        except Exception as e:
            LOGGER.error("No se pudo finalizar la eliminación", exc_info=True)
            messagebox.showerror("Error", f"No se pudo quitar los elementos: {e}")
            self.status_bar.config(text="Error al quitar elementos")

    def _default_output_name(self, for_ocr=False):
        """Nombre propuesto al guardar: <nombre>[-ocr][-modificado].pdf.

        -ocr: hay (o habrá) texto OCR que incrustar.
        -modificado: además se eliminan páginas o bookmarks.
        """
        base = os.path.splitext(
            os.path.basename(self.pdf_path or "documento.pdf")
        )[0]
        has_ocr = bool(getattr(self, "_ocr_text_cache", None)) or for_ocr
        modified = bool(self.pages_to_delete or self.bookmarks_to_delete)
        suffix = ("-ocr" if has_ocr else "") + ("-modificado" if modified else "")
        if not suffix:
            suffix = "-modificado"
        return f"{base}{suffix}.pdf"

    def save_pdf(self):
        """Guardar una copia del PDF sin las páginas ni bookmarks seleccionados.
        Si hay texto OCR en caché, se incrusta como capa de texto invisible."""
        if not self.pdf_path or not self.pdf_reader:
            messagebox.showwarning("Advertencia", "No hay PDF cargado")
            return

        has_ocr = bool(getattr(self, "_ocr_text_cache", None))
        if not self.pages_to_delete and not self.bookmarks_to_delete and not has_ocr:
            messagebox.showinfo(
                "Información",
                "No hay páginas o bookmarks seleccionados para eliminar "
                "ni texto OCR pendiente de guardar.",
            )
            return

        save_path = filedialog.asksaveasfilename(
            title="Guardar PDF modificado",
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
            initialfile=self._default_output_name(),
        )
        if not save_path:
            return
        self._save_pdf_to(save_path)

    def _save_pdf_to(self, save_path):
        """Guardar el PDF (sin paginas/bookmarks seleccionados y con la capa
        OCR en cache) en save_path, sin pedir confirmacion."""
        if not self.pdf_path or not self.pdf_reader:
            return
        pdf_reader_snapshot = self.pdf_reader
        pages_snapshot = set(self.pages_to_delete)
        bookmarks_snapshot = set(self.bookmarks_to_delete)
        bookmarks_list = list(self.bookmarks)
        words_cache = getattr(self, "_ocr_words_cache", {}) or {}
        ocr_snapshot = {}
        for i, t in (getattr(self, "_ocr_text_cache", {}) or {}).items():
            ocr_snapshot[i] = words_cache.get(i) or {"text": t}
        total_pages_snapshot = len(pdf_reader_snapshot.pages)
        # Mapa pagina original -> indice en el PDF resultante
        kept_indices = [i for i in range(total_pages_snapshot) if i not in pages_snapshot]
        page_mapping = {orig: new for new, orig in enumerate(kept_indices)}

        def work(q):
            q.put(("progress", 10, "Construyendo nuevo PDF..."))
            writer = self._build_modified_pdf_writer(
                progress_cb=lambda pct, text: q.put(("progress", pct, text)),
                pdf_reader=pdf_reader_snapshot,
                pages_to_delete=pages_snapshot,
                bookmarks_to_delete=bookmarks_snapshot,
                bookmarks=bookmarks_list,
            )
            q.put(("progress", 90, "Escribiendo PDF..."))
            stream = io.BytesIO()
            writer.write(stream)
            pdf_bytes = stream.getvalue()
            writer = None
            if ocr_snapshot:
                q.put(("progress", 95, "Insertando texto OCR..."))
                pdf_bytes = _embed_ocr_text(pdf_bytes, ocr_snapshot, page_mapping)
            with open(save_path, "wb") as output_file:
                output_file.write(pdf_bytes)
            q.put(("done", save_path))

        self._run_pdf_task(
            "Guardando PDF...",
            work,
            lambda path: self._finish_save_pdf(path),
        )

    def _finish_save_pdf(self, save_path):
        try:
            LOGGER.info("PDF guardado en: %s", save_path)
            messagebox.showinfo("Éxito", f"PDF guardado en: {save_path}")
            self.status_bar.config(text=f"PDF guardado: {os.path.basename(save_path)}")
        except Exception as e:
            LOGGER.error("No se pudo finalizar el guardado", exc_info=True)
            messagebox.showerror("Error", f"No se pudo guardar el PDF: {e}")
            self.status_bar.config(text="Error al guardar PDF")

    # ------------------------------------------------------------------
    # Vista previa y barra de estado
    # ------------------------------------------------------------------
    def _get_fitz_doc(self):
        """Documento PyMuPDF cacheado del PDF actual (None si no está disponible)."""
        if not HAS_FITZ or not self.pdf_data:
            return None
        if self._fitz_doc is None or self._fitz_doc_source is not self.pdf_data:
            try:
                if self._fitz_doc is not None:
                    try:
                        self._fitz_doc.close()
                    except Exception:
                        pass
                self._fitz_doc = fitz.open(stream=self.pdf_data, filetype="pdf")
                self._fitz_doc_source = self.pdf_data
            except Exception:
                self._fitz_doc = None
                self._fitz_doc_source = None
        return self._fitz_doc

    def _close_fitz_doc(self):
        if self._fitz_doc is not None:
            try:
                self._fitz_doc.close()
            except Exception:
                pass
            self._fitz_doc = None
            self._fitz_doc_source = None

    def _render_preview_image(self, page_idx, canvas_width, canvas_height):
        """Renderizar una página ajustada al lienzo. PyMuPDF si está disponible; si no, pdf2image."""
        doc = self._get_fitz_doc()
        if doc is not None:
            page = doc.load_page(page_idx)
            avail_w = max(1, canvas_width - 20)
            avail_h = max(1, canvas_height - 20)
            zoom = min(avail_w / page.rect.width, avail_h / page.rect.height, 4.0)
            zoom = max(zoom, 0.1)
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)

        images = convert_from_bytes(
            self.pdf_data,
            first_page=page_idx + 1,
            last_page=page_idx + 1,
            dpi=self.preview_dpi,
            poppler_path=self.poppler_path,
        )
        if not images:
            return None
        img = images[0]
        img_ratio = img.width / img.height
        canvas_ratio = canvas_width / canvas_height
        if img_ratio > canvas_ratio:
            new_width = max(1, canvas_width - 20)
            new_height = max(1, int(new_width / img_ratio))
        else:
            new_height = max(1, canvas_height - 20)
            new_width = max(1, int(new_height * img_ratio))
        return img.resize((new_width, new_height), Image.Resampling.LANCZOS)

    def _render_page_pil(self, page_idx):
        """Renderizar la página a alta resolución para cachearla y reescalarla al redimensionar."""
        doc = self._get_fitz_doc()
        if doc is not None:
            page = doc.load_page(page_idx)
            max_dim = 2000
            zoom = min(max_dim / max(page.rect.width, page.rect.height), 6.0)
            zoom = max(zoom, 0.1)
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)

        images = convert_from_bytes(
            self.pdf_data,
            first_page=page_idx + 1,
            last_page=page_idx + 1,
            dpi=max(self.preview_dpi, 200),
            poppler_path=self.poppler_path,
        )
        return images[0] if images else None

    def _on_preview_canvas_configure(self, event):
        # Re-ajustar la página cacheada al nuevo tamaño del lienzo, con debounce
        # para no recalcular en cada pixel del arrastre de la ventana.
        if self._preview_fit_id is not None:
            self.root.after_cancel(self._preview_fit_id)
        self._preview_fit_id = self.root.after(120, self._fit_preview_canvas)

    def _fit_preview_canvas(self):
        self._preview_fit_id = None
        img = self._preview_pil
        if img is None:
            return
        canvas = self.preview_canvas
        canvas_width = canvas.winfo_width()
        canvas_height = canvas.winfo_height()
        if canvas_width <= 1 or canvas_height <= 1:
            return
        try:
            canvas.delete("all")
            # Márgenes proporcionales (~4% del lado menor, mínimo 8 px)
            margin = max(8, min(canvas_width, canvas_height) // 25)
            avail_w = max(1, canvas_width - 2 * margin)
            avail_h = max(1, canvas_height - 2 * margin)
            scale = min(avail_w / img.width, avail_h / img.height) * self._preview_zoom
            new_w = max(1, int(img.width * scale))
            new_h = max(1, int(img.height * scale))
            fitted = (
                img if (new_w, new_h) == img.size else img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            )
            photo = ImageTk.PhotoImage(fitted)
            x = margin + (avail_w - new_w) // 2
            y = margin + (avail_h - new_h) // 2
            # Zona desplazable: viewport + desbordamiento de la imagen ampliada
            try:
                canvas.configure(
                    scrollregion=(
                        min(0, x), min(0, y),
                        max(canvas_width, x + new_w),
                        max(canvas_height, y + new_h),
                    )
                )
            except Exception:
                pass
            canvas.create_rectangle(
                x - 1, y - 1, x + new_w, y + new_h,
                outline="#666666", width=1,
            )
            canvas.create_image(x, y, anchor="nw", image=photo)
            canvas.image = photo
        except Exception as e:
            LOGGER.error("Error ajustando vista previa: %s", e, exc_info=True)

    def _update_window_title(self):
        """Título de ventana: 'PDF Editor - <archivo>' cuando hay PDF cargado."""
        if self.pdf_path:
            self.root.title(f"PDF Editor - {os.path.basename(self.pdf_path)}")
        else:
            self.root.title("PDF Editor - Eliminar Páginas y Bookmarks")

    def _update_preview_nav(self):
        if not hasattr(self, "preview_page_label") or self.preview_page_label is None:
            return
        total = len(self.pdf_reader.pages) if self.pdf_reader else 0
        if self.current_preview_page is None or not self.pdf_reader:
            self.preview_page_label.config(text="Página - / -")
        else:
            self.preview_page_label.config(
                text=f"Página {self.current_preview_page + 1} / {total}"
            )

    def _preview_step(self, delta):
        if not self.pdf_reader:
            return
        if self.current_preview_page is None:
            self.view_page(0)
            return
        new_page = self.current_preview_page + delta
        if 0 <= new_page < len(self.pdf_reader.pages):
            self.view_page(new_page)

    def _jump_preview(self):
        try:
            n = int(self.preview_jump_entry.get().strip())
        except (ValueError, tk.TclError):
            return
        if self.pdf_reader and 1 <= n <= len(self.pdf_reader.pages):
            self.view_page(n - 1)
        self.preview_jump_entry.delete(0, tk.END)

    def view_page(self, page_idx):
        """Mostrar una vista previa grande de la página seleccionada desde self.pdf_data."""
        if not self.pdf_data or not self.pdf_reader:
            messagebox.showwarning("Advertencia", "No hay PDF cargado")
            return

        if not (0 <= page_idx < len(self.pdf_reader.pages)):
            return

        self.current_preview_page = page_idx
        self._update_preview_nav()

        try:
            img = self._render_page_pil(page_idx)
            if img is None:
                raise RuntimeError("No se pudo renderizar la página")
            self._preview_pil = img
            self._fit_preview_canvas()
            self.status_bar.config(text=f"Vista previa: Página {page_idx + 1}")
        except Exception as e:
            self._preview_pil = None
            canvas_width = self.preview_canvas.winfo_width() or 400
            canvas_height = self.preview_canvas.winfo_height() or 600
            self.preview_canvas.delete("all")
            self.preview_canvas.create_text(
                canvas_width // 2,
                canvas_height // 2,
                text=f"Error: {e}",
                font=("Arial", 10),
                fill="red",
            )
            self.status_bar.config(text="Error al cargar vista previa")

    def _preview_zoom_by(self, factor):
        """Acercar/alejar la vista previa (factor multiplicativo)."""
        if self._preview_pil is None:
            return
        self._preview_zoom = max(0.25, min(8.0, self._preview_zoom * factor))
        self._fit_preview_canvas()
        self._update_zoom_label()

    def _preview_zoom_reset(self):
        """Restaurar zoom 100% (ajustar al lienzo)."""
        if self._preview_pil is None:
            return
        self._preview_zoom = 1.0
        self._fit_preview_canvas()
        self._update_zoom_label()

    def _update_zoom_label(self):
        label = getattr(self, "preview_zoom_label", None)
        if label is not None:
            try:
                label.config(text=f"{int(round(self._preview_zoom * 100))}%")
            except Exception:
                pass

    def _on_mousewheel_preview(self, event):
        if not self.pdf_reader:
            return
        # Con zoom aplicado, la rueda desplaza la vista en lugar de cambiar de página
        if self._preview_pil is not None and abs(self._preview_zoom - 1.0) > 1e-6:
            delta = getattr(event, "delta", 0) or 0
            num = getattr(event, "num", 0) or 0
            up = delta > 0 or num == 4
            self.preview_canvas.yview_scroll(-1 if up else 1, "units")
            return "break"
        if event.delta > 0 or event.num == 4:
            self._preview_step(-1)
        else:
            self._preview_step(1)

    def update_status(self):
        pages_count = len(self.pages_to_delete)
        bookmarks_count = len(self.bookmarks_to_delete)

        if hasattr(self, "pages_to_delete_var"):
            self.pages_to_delete_var.set(str(pages_count))

        if self.pdf_reader:
            original_count = len(self.pdf_reader.pages)
            remaining_count = original_count - pages_count
            self.original_pages_var.set(str(original_count))
            self.remaining_pages_var.set(str(remaining_count))

        if pages_count > 0 or bookmarks_count > 0:
            status = f"Seleccionados: {pages_count} página(s), {bookmarks_count} bookmark(s) para eliminar"
        elif self.pdf_path and self.pdf_reader:
            status = f"PDF cargado: {os.path.basename(self.pdf_path)} - {len(self.pdf_reader.pages)} páginas"
        else:
            status = "Listo"

        self.status_bar.config(text=status)

    # ------------------------------------------------------------------
    # Tareas en segundo plano con progreso
    # ------------------------------------------------------------------
    def _run_pdf_task(self, description, work_func, on_done):
        """Ejecutar work_func(q) en un hilo; q recibe mensajes
        ('progress', pct, texto) / ('done', resultado) / ('error', mensaje).
        on_done se ejecuta en el hilo de la UI con el resultado."""
        if getattr(self, "_pdf_task_queue", None) is not None:
            messagebox.showwarning("Operación en curso", "Ya hay una operación en curso. Espera a que termine.")
            return False

        q = queue.Queue()
        self._pdf_task_queue = q
        self._pdf_task_on_done = on_done
        self.show_progress(description)
        self.status_bar.config(text=description)
        LOGGER.info("Tarea iniciada: %s", description)

        def runner():
            try:
                work_func(q)
            except Exception:
                LOGGER.error("Error en tarea en segundo plano", exc_info=True)
                try:
                    q.put(("error", "Error interno en la operación"))
                except Exception:
                    pass

        threading.Thread(target=runner, daemon=True).start()
        self._poll_pdf_task()
        return True

    def _poll_pdf_task(self):
        q = getattr(self, "_pdf_task_queue", None)
        if q is None:
            return
        try:
            while True:
                try:
                    msg = q.get_nowait()
                except queue.Empty:
                    break
                kind = msg[0]
                if kind == "progress":
                    _, pct, text = msg
                    # Actualización ligera: el poll de 80 ms ya repinta la UI;
                    # update_idletasks() por mensaje saturaría el hilo de UI.
                    self.progress_var.set(pct)
                    if text:
                        self.status_bar.config(text=text)
                elif kind == "done":
                    on_done = self._pdf_task_on_done
                    self._pdf_task_queue = None
                    self._pdf_task_on_done = None
                    self.hide_progress()
                    LOGGER.info("Tarea completada")
                    on_done(msg[1])
                    return
                elif kind == "error":
                    self._pdf_task_queue = None
                    self._pdf_task_on_done = None
                    self.hide_progress()
                    LOGGER.error("Tarea fallida: %s", msg[1])
                    messagebox.showerror("Error", str(msg[1]))
                    self.status_bar.config(text="Error en la operación")
                    return
        except Exception:
            LOGGER.error("Error procesando cola de tarea", exc_info=True)
        self.root.after(80, self._poll_pdf_task)

    def show_progress(self, message=""):
        self.progress_bar.grid()
        self.status_bar.config(text=message)
        self.root.update_idletasks()

    def hide_progress(self):
        self.progress_bar.grid_remove()
        self.root.update_idletasks()

    def update_progress(self, value):
        self.progress_var.set(value)
        self.root.update_idletasks()


def main():
    _setup_logging()
    LOGGER.info("Aplicación iniciada")
    import atexit as _atexit_app
    import sys as _sys_app
    
    _APP_STATE = {"fatal": False}
    
    
    def _excepthook_app(exc_type, exc, tb):
        _APP_STATE["fatal"] = True
        LOGGER.error("Error fatal no controlado", exc_info=(exc_type, exc, tb))
    
    
    _sys_app.excepthook = _excepthook_app
    
    
    def _log_shutdown_app():
        modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
        LOGGER.info(f"Aplicacion cerrada: {modo}")
    
    
    _atexit_app.register(_log_shutdown_app)

    set_app_user_model_id()
    root = TkinterDnD.Tk() if HAS_DND else tk.Tk()
    app = PDFEditor(root)

    def on_closing():
        try:
            app._stop_and_drain_thumbnails()
            for timer_attr in (
                "_scroll_settle_id",
                "_virtual_poll_id",
                "_auto_thumb_pending_id",
                "_preview_fit_id",
            ):
                timer_id = getattr(app, timer_attr, None)
                if timer_id is not None:
                    try:
                        root.after_cancel(timer_id)
                    except tk.TclError:
                        pass
                    setattr(app, timer_attr, None)
            app._auto_thumb_pending = []
            app._stop_blank_scan()
            app._close_fitz_doc()
            app.save_settings()
            for thread in app.thumbnail_threads:
                if thread.is_alive():
                    thread.join(timeout=2.0)

            app.page_images.clear()
            app.page_vars.clear()
            app.page_frames.clear()
            app.pdf_data = None
            app.pdf_reader = None
            gc.collect()
            LOGGER.info("Aplicación cerrada")
        except Exception as e:
            LOGGER.error("Error durante el cierre", exc_info=True)
            print(f"[ERROR] Error durante el cierre: {e}")
            print(traceback.format_exc())
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass

    root.protocol("WM_DELETE_WINDOW", on_closing)

    try:
        root.mainloop()
    except KeyboardInterrupt:
        on_closing()
    except Exception as e:
        LOGGER.error("Error fatal en la aplicación", exc_info=True)
        print(f"[ERROR] Error en la aplicación: {e}")
        print(traceback.format_exc())
        on_closing()


if __name__ == "__main__":
    main()
