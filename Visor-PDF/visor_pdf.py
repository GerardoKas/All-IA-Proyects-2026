# -*- coding: utf-8 -*-
"""Visor-PDF: visor de PDF ligero.

Renderiza UNICAMENTE la pagina visible bajo demanda (PyMuPDF + Pillow):
los PDFs grandes no se cargan en memoria, solo el documento (lazy) y la
pagina actual en pixmap. Zoom con Ctrl +/- y Ctrl+rueda, navegacion por
botones/flechas/entrada de pagina y panel de bookmarks (outline TOC).
"""
from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path

APP_DIR = Path(os.environ.get("APP_DIR", Path(__file__).resolve().parent))
LOG_FILE = APP_DIR / "visor-pdf.log"
CONFIG_FILE = APP_DIR / "config.json"


def set_app_user_model_id(app_id: str | None = None) -> None:
    """AUMID propio para que la barra de tareas agrupe con el icono de la app."""
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            app_id or os.environ.get("APP_AUMID", "Gerardo.Castro.Mtz.VisorPDF"))
    except Exception:
        pass


set_app_user_model_id()
logging.basicConfig(
    filename=str(LOG_FILE),
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logging.info("Aplicacion iniciada")

import atexit as _atexit_app
import json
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

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    import pymupdf
except ImportError:
    pymupdf = None

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = ImageTk = None

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except Exception:
    DND_FILES = TkinterDnD = None


# ---------------------------------------------------------------------------
# Menu contextual de portapapeles para campos de texto + DnD de archivos
# ---------------------------------------------------------------------------
_CTX_TYPES = (tk.Text, tk.Entry)
try:
    from tkinter import ttk as _ttk_ctx
    _CTX_TYPES = _CTX_TYPES + (_ttk_ctx.Entry,)
except Exception:
    pass


def attach_text_context_menu(root):
    """Menu contextual (Cortar/Copiar/Pegar/Deshacer/Seleccionar todo) en Entry/Text."""
    def _show(event):
        w = event.widget
        if w is None or not isinstance(w, _CTX_TYPES):
            return
        try:
            state = str(w.cget("state"))
        except tk.TclError:
            state = "normal"
        try:
            has_sel = bool(w.selection_present())
        except tk.TclError:
            has_sel = False
        sel_state = "normal" if has_sel else "disabled"
        menu = tk.Menu(w, tearoff=0)
        if state != "disabled":
            menu.add_command(label="Deshacer",
                             command=lambda w=w: w.event_generate("<<Undo>>"))
            menu.add_separator()
            menu.add_command(label="Cortar", state=sel_state,
                             command=lambda w=w: w.event_generate("<<Cut>>"))
            menu.add_command(label="Copiar", state=sel_state,
                             command=lambda w=w: w.event_generate("<<Copy>>"))
            menu.add_command(label="Pegar",
                             command=lambda w=w: w.event_generate("<<Paste>>"))
            menu.add_separator()
        else:
            menu.add_command(label="Copiar", state=sel_state,
                             command=lambda w=w: w.event_generate("<<Copy>>"))
            menu.add_separator()
        menu.add_command(label="Seleccionar todo",
                         command=lambda w=w: w.event_generate("<<SelectAll>>"))
        menu.tk_popup(event.x_root, event.y_root)

    root.bind_all("<Button-3>", _show)


def _first_dropped_path(data):
    import re as _re
    paths = _re.findall(r"\{([^{}]*)\}", data or "")
    if not paths:
        paths = (data or "").split()
    return paths[0].strip("{}") if paths else ""


def enable_file_dnd(root, on_drop):
    """Registra DnD de archivos en todo el arbol; on_drop(event, path) maneja la caida."""
    if TkinterDnD is None or DND_FILES is None:
        return

    def _drop(event):
        path = _first_dropped_path(event.data)
        if path:
            on_drop(event, path)

    def _register(w):
        try:
            w.drop_target_register(DND_FILES)
            w.dnd_bind("<<Drop>>", _drop)
        except tk.TclError:
            pass
        for child in w.winfo_children():
            _register(child)

    _register(root)


ZOOM_MIN = 0.2
ZOOM_MAX = 8.0
PAGE_CACHE_SIZE = 1  # solo la pagina anterior (atras/adelante rapido)
MAX_CACHE_PIXELS = 60_000_000  # no cachear paginas gigantes en RAM


class PdfViewerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Visor PDF")
        self.cfg = self._load_config()
        self._set_window_icon()
        self._restore_geometry()
        self.root.minsize(640, 480)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.doc = None            # pymupdf.Document (lazy: no carga paginas)
        self.pdf_path: Path | None = None
        self.page_count = 0
        self.page_index = 0        # 0-based
        self.zoom = 1.0            # escala respecto a 72 dpi
        self.fit_mode = ""         # "", "width" o "page" (vacio = zoom manual)
        self._photo = None         # referencia al ImageTk actual (evita GC)
        self._page_cache: dict = {}  # pixmaps recientes (LRU pequeno)
        self._render_seq = 0       # descarta renders obsoletos
        self.recent: list[str] = [p for p in self.cfg.get("recent", [])
                                  if isinstance(p, str)][:10]

        self._build_ui()
        self._build_menu()
        self._bind_shortcuts()
        self._set_status("Listo. Abre un PDF con Archivo > Abrir o arrastralo aqui.")

        if len(sys.argv) > 1 and Path(sys.argv[1]).suffix.lower() == ".pdf":
            self.open_pdf(sys.argv[1])

    # ---------------- Icono / geometria ----------------
    def _set_window_icon(self) -> None:
        candidates = []
        env_icon = os.environ.get("APP_ICON")
        if env_icon:
            candidates.append(Path(env_icon))
        candidates.append(APP_DIR / "visor_pdf.ico")
        for p in candidates:
            if p.is_file():
                try:
                    self.root.iconbitmap(str(p))
                except Exception as e:
                    logging.error("No se pudo aplicar el icono: %s", e)
                return

    def _load_config(self) -> dict:
        try:
            if CONFIG_FILE.is_file():
                return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception as e:
            logging.error("Error leyendo config: %s", e)
        return {}

    def _restore_geometry(self) -> None:
        geo = self.cfg.get("geometry") if hasattr(self, "cfg") else None
        if isinstance(geo, str) and "x" in geo:
            self.root.geometry(geo)
        else:
            self.root.geometry("1100x760")

    def _on_close(self) -> None:
        self._save_geometry()
        self.root.destroy()

    def _save_config(self) -> None:
        try:
            CONFIG_FILE.write_text(json.dumps(self.cfg, indent=2),
                                   encoding="utf-8")
        except Exception as e:
            logging.error("Error guardando config: %s", e)

    def _save_geometry(self) -> None:
        # Nunca guardar el estado maximizado: conservar el ultimo tamano normal
        if self.root.state() == "zoomed":
            return
        self.cfg["geometry"] = self.root.geometry()
        self._save_config()

    # ---------------- Menu ----------------
    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        archivo = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Archivo", menu=archivo)
        archivo.add_command(label="Abrir...", accelerator="Ctrl+O",
                            command=self._choose_pdf)
        archivo.add_command(label="Cerrar", command=self.close_pdf)
        archivo.add_separator()

        self._recent_menu = tk.Menu(archivo, tearoff=0,
                                    postcommand=self._refresh_recent_menu)
        archivo.add_cascade(label="Archivos recientes",
                            menu=self._recent_menu)

        archivo.add_separator()
        archivo.add_command(label="Salir", command=self._on_close)

    def _refresh_recent_menu(self) -> None:
        recientes = self._recent_menu
        recientes.delete(0, "end")
        if not self.recent:
            recientes.add_command(label="(vacio)", state="disabled")
            return
        for path in self.recent:
            name = Path(path).name
            recientes.add_command(
                label=name,
                command=lambda p=path: self.open_pdf(p))
        recientes.add_separator()
        recientes.add_command(label="Limpiar lista",
                              command=self._clear_recent)

    def _clear_recent(self) -> None:
        self.recent.clear()
        self.cfg["recent"] = []
        self._save_config()

    def _add_recent(self, path: Path) -> None:
        s = str(path)
        if s in self.recent:
            self.recent.remove(s)
        self.recent.insert(0, s)
        del self.recent[10:]
        self.cfg["recent"] = self.recent
        self._save_config()

    # ---------------- UI ----------------
    def _build_ui(self) -> None:
        # --- Barra superior ---
        self.bar_frame = ttk.Frame(self.root, padding=4)
        self.bar_frame.pack(fill="x", side="top")
        bar = self.bar_frame

        ttk.Button(bar, text="Abrir", command=self._choose_pdf).pack(side="left")
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=6)

        ttk.Button(bar, text="|<", width=3, command=lambda: self.goto_page(1)).pack(side="left")
        ttk.Button(bar, text="<", width=3,
                   command=lambda: self.goto_page(self.page_index)).pack(side="left")

        self.page_var = tk.StringVar(value="-")
        self.page_entry = ttk.Entry(bar, textvariable=self.page_var, width=6,
                                    justify="center")
        self.page_entry.pack(side="left", padx=3)
        self.page_entry.bind("<Return>", lambda e: self._goto_entry())
        self.page_total_var = tk.StringVar(value="/ -")
        ttk.Label(bar, textvariable=self.page_total_var).pack(side="left")

        ttk.Button(bar, text=">", width=3,
                   command=lambda: self.goto_page(self.page_index + 2)).pack(side="left")
        ttk.Button(bar, text=">|", width=3,
                   command=lambda: self.goto_page(self.page_count)).pack(side="left")

        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=8)
        ttk.Button(bar, text="-", width=3, command=lambda: self.zoom_by(0.8)).pack(side="left")
        self.zoom_var = tk.StringVar(value="100%")
        ttk.Label(bar, textvariable=self.zoom_var, width=6).pack(side="left")
        ttk.Button(bar, text="+", width=3, command=lambda: self.zoom_by(1.25)).pack(side="left")
        ttk.Button(bar, text="Ancho", command=self.fit_width).pack(side="left", padx=(4, 0))
        ttk.Button(bar, text="Pagina", command=self.fit_page).pack(side="left", padx=(2, 0))

        self.bm_btn = ttk.Button(bar, text="Bookmarks", command=self.toggle_bookmarks)
        self.bm_btn.pack(side="right")

        # --- Panel bookmarks (oculto por defecto) ---
        self.bm_frame = ttk.Frame(self.root)
        # se anade al pack solo al activarse
        self.bm_tree = ttk.Treeview(self.bm_frame, show="tree", selectmode="browse")
        sb_bm = ttk.Scrollbar(self.bm_frame, orient="vertical", command=self.bm_tree.yview)
        self.bm_tree.configure(yscrollcommand=sb_bm.set)
        self.bm_tree.pack(side="left", fill="both", expand=True)
        sb_bm.pack(side="right", fill="y")
        self.bm_tree.bind("<<TreeviewSelect>>", self._on_bookmark_select)
        self._bm_visible = False

        # --- Lienzo con scroll ---
        self.canvas_frame = ttk.Frame(self.root)
        self.canvas_frame.pack(fill="both", expand=True)
        canvas_frame = self.canvas_frame

        self.canvas = tk.Canvas(canvas_frame, bg="#525659", highlightthickness=0)
        self.vsb = ttk.Scrollbar(canvas_frame, orient="vertical",
                                 command=self.canvas.yview)
        self.hsb = ttk.Scrollbar(canvas_frame, orient="horizontal",
                                 command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.vsb.set,
                              xscrollcommand=self.hsb.set)
        self.vsb.pack(side="right", fill="y")
        self.hsb.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self._on_canvas_resize())
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind("<Button-4>", self._on_mousewheel)
        self.canvas.bind("<Button-5>", self._on_mousewheel)

        # --- Barra de estado ---
        self.status_var = tk.StringVar(value="Listo")
        self.status_frame = ttk.Label(self.root, textvariable=self.status_var,
                                      anchor="w", padding=(6, 2), relief="sunken")
        self.status_frame.pack(fill="x", side="bottom")

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Prior>", lambda e: self.goto_page(self.page_index - 1))
        self.root.bind("<Next>", lambda e: self.goto_page(self.page_index + 1))
        self.root.bind("<Left>", lambda e: self.goto_page(self.page_index - 1))
        self.root.bind("<Right>", lambda e: self.goto_page(self.page_index + 1))
        self.root.bind("<Home>", lambda e: self.goto_page(1))
        self.root.bind("<End>", lambda e: self.goto_page(self.page_count))
        self.root.bind("<Control-plus>", lambda e: self.zoom_by(1.25))
        self.root.bind("<Control-equal>", lambda e: self.zoom_by(1.25))
        self.root.bind("<Control-minus>", lambda e: self.zoom_by(0.8))
        self.root.bind("<Control-0>", lambda e: self.fit_width())
        self.root.bind("<Control-o>", lambda e: self._choose_pdf())

    # ---------------- PDF ----------------
    def open_pdf(self, path: str | Path) -> None:
        path = Path(path).expanduser().resolve()
        if not path.is_file() or path.suffix.lower() != ".pdf":
            messagebox.showwarning("PDF invalido", f"No es un archivo PDF:\n{path}")
            return
        if pymupdf is None:
            messagebox.showerror("Falta PyMuPDF",
                                 "Instala las dependencias con instalar-visor-pdf.bat")
            return

        self._set_status(f"Abriendo {path.name}...")
        self.root.update_idletasks()
        t0 = time.monotonic()
        try:
            doc = pymupdf.open(str(path))
        except Exception as exc:
            logging.error("Error abriendo PDF %s: %s", path, exc)
            messagebox.showerror("No se pudo abrir", str(exc))
            self._set_status("Error al abrir el PDF")
            return

        if self.doc is not None:
            try:
                self.doc.close()
            except Exception:
                pass
        self.doc = doc
        self.pdf_path = path
        self.page_count = doc.page_count
        self.page_index = 0
        self._page_cache.clear()
        self._photo = None
        self.canvas.delete("all")
        size_txt = self._format_size(path.stat().st_size)
        self.root.title(f"Visor PDF - {path.name} ({size_txt})")

        self._load_bookmarks()
        self.page_total_var.set(f"/ {self.page_count}")
        logging.info("PDF abierto: %s (%s paginas) en %.2fs",
                     path, self.page_count, time.monotonic() - t0)
        self._add_recent(path)
        self.fit_width()
        self._set_status(f"{path.name} - {self.page_count} paginas - {size_txt}")

    def close_pdf(self) -> None:
        if self.doc is not None:
            try:
                self.doc.close()
            except Exception:
                pass
        self.doc = None
        self.pdf_path = None
        self.page_count = 0
        self.page_index = 0
        self._page_cache.clear()
        self._photo = None
        self.canvas.delete("all")
        self.bm_tree.delete(*self.bm_tree.get_children())
        self.page_total_var.set("/ -")
        self.page_var.set("-")
        self.root.title("Visor PDF")
        self._set_status("Listo")

    def _choose_pdf(self) -> None:
        path = filedialog.askopenfilename(
            title="Abrir PDF",
            filetypes=[("PDF", "*.pdf"), ("Todos", "*.*")],
        )
        if path:
            self.open_pdf(path)

    # ---------------- Navegacion ----------------
    def goto_page(self, target: int) -> None:
        """target: 1-based; se fija a limites."""
        if self.doc is None or self.page_count == 0:
            return
        new_index = max(1, min(int(target), self.page_count)) - 1
        if new_index == self.page_index:
            return
        self.page_index = new_index
        self._render_page()

    def _goto_entry(self) -> None:
        try:
            n = int(self.page_var.get())
        except ValueError:
            messagebox.showwarning("Pagina invalida", "Escribe un numero de pagina.")
            return
        self.goto_page(n)

    # ---------------- Zoom ----------------
    def zoom_by(self, factor: float) -> None:
        # Al salir del ajuste automatico, el zoom parte del tamano visible actual
        if self.fit_mode:
            self.zoom = self._effective_zoom()
        self.fit_mode = ""
        self.zoom = max(ZOOM_MIN, min(self.zoom * factor, ZOOM_MAX))
        self._render_page()

    def fit_width(self) -> None:
        self.fit_mode = "width"
        self._render_page()

    def fit_page(self) -> None:
        self.fit_mode = "page"
        self._render_page()

    def _effective_zoom(self) -> float:
        """Escala efectiva: ajuste al ancho/alto del canvas o zoom manual."""
        if self.doc is None:
            return self.zoom
        if self.fit_mode == "":
            return self.zoom
        try:
            page = self.doc[self.page_index]
            pw, ph = page.rect.width, page.rect.height
            avail_w = max(50, self.canvas.winfo_width() - 24)
            avail_h = max(50, self.canvas.winfo_height() - 24)
            if self.fit_mode == "width":
                if pw <= 0:
                    return 1.0
                z = avail_w / pw
            else:  # "page": la pagina entera visible
                if pw <= 0 or ph <= 0:
                    return 1.0
                z = min(avail_w / pw, avail_h / ph)
            return max(ZOOM_MIN, min(z, ZOOM_MAX))
        except Exception:
            return 1.0

    # ---------------- Render ----------------
    def _render_page(self) -> None:
        if self.doc is None:
            return
        self._render_seq += 1
        seq = self._render_seq
        pno = self.page_index
        self._set_status(f"Renderizando pagina {pno + 1}/{self.page_count}...")
        self.page_var.set(str(pno + 1))
        self.root.update_idletasks()

        try:
            zoom = self._effective_zoom()
            page = self.doc[pno]
            # clip al tamano de pagina para no rasterizar de mas
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom),
                                  alpha=False)
            if Image is None or ImageTk is None:
                raise RuntimeError("Falta Pillow (instalar-visor-pdf.bat)")
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        except Exception as exc:
            logging.error("Error renderizando pagina %s: %s", pno + 1, exc)
            self._set_status(f"Error renderizando pagina {pno + 1}")
            return

        # Respuesta obsoleta (el usuario ya cambio de pagina): descartar
        if seq != self._render_seq:
            return

        # Cache de 1 pagina: la clave incluye el zoom, si no un cambio de
        # escala reutilizaria el pixmap antiguo y la imagen no se refrescaria
        cache_key = (pno, round(zoom, 3))
        cached = self._page_cache.pop(cache_key, None)
        if cached is not None:
            self._photo = cached
        else:
            self._photo = ImageTk.PhotoImage(img)
        if img.width * img.height <= MAX_CACHE_PIXELS:
            self._page_cache[cache_key] = self._photo
            while len(self._page_cache) > PAGE_CACHE_SIZE:
                self._page_cache.pop(next(iter(self._page_cache)))

        self.canvas.delete("all")
        self.canvas.create_image(8, 8, anchor="nw", image=self._photo)
        self.canvas.config(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(0.0)  # cada pagina empieza arriba

        pct = int(round(zoom * 100))
        self.zoom_var.set(f"{pct}%")
        self._set_status(f"Pagina {pno + 1}/{self.page_count} - {pct}%")

    def _on_canvas_resize(self) -> None:
        # Re-render en fit_mode solo si cambio el ANCHO disponible
        # (evita re-renderizar por cada pixel de alto durante el resize)
        if not self.fit_mode or self.doc is None:
            return
        w = self.canvas.winfo_width()
        if abs(w - getattr(self, "_last_canvas_w", -1)) > 24:
            self._last_canvas_w = w
            self._render_page()

    def _on_mousewheel(self, event) -> None:
        # Ctrl+rueda = zoom; rueda normal = scroll, y en el borde cambia de pagina
        if event.state & 0x0004:  # Ctrl presionado (Windows)
            self.zoom_by(1.1 if event.delta > 0 else 1 / 1.1)
            return "break"
        # Button-4/5 (X11) o MouseWheel (Windows)
        num = getattr(event, "num", 0)
        if num == 4:
            direction, pixels = -1, 60.0
        elif num == 5:
            direction, pixels = 1, 60.0
        elif event.delta > 0:
            direction = -1
            pixels = max(1.0, abs(event.delta) / 120.0 * 60.0)
        elif event.delta < 0:
            direction = 1
            pixels = max(1.0, abs(event.delta) / 120.0 * 60.0)
        else:
            return None
        self._wheel_scroll(direction, pixels)
        return "break"

    def _wheel_scroll(self, direction: int, pixels: float = 60.0) -> None:
        """direction: +1 abajo, -1 arriba. Scrolla 'pixels'; si ya esta en el
        borde, avanza/retrocede de pagina."""
        bbox = self.canvas.bbox("all")
        if not bbox or self.doc is None:
            return
        content_h = max(1, bbox[3] - bbox[1])
        view_h = max(1, self.canvas.winfo_height())
        top_frac, bot_frac = self.canvas.yview()
        max_top = max(0.0, 1.0 - view_h / content_h)
        step = pixels / content_h
        new_top = max(0.0, min(max_top, top_frac + direction * step))
        if abs(new_top - top_frac) < 1e-9:
            # En el borde: cambiar de pagina
            self.goto_page(self.page_index + 1 + direction)
            return
        self.canvas.yview_moveto(new_top)

    # ---------------- Bookmarks ----------------
    def _load_bookmarks(self) -> None:
        self.bm_tree.delete(*self.bm_tree.get_children())
        if self.doc is None:
            return
        try:
            toc = self.doc.get_toc(simple=True) or []
        except Exception as e:
            logging.error("Error leyendo bookmarks: %s", e)
            return
        # toc: [(lvl, titulo, page1based), ...]
        for lvl, title, pno in toc:
            self.bm_tree.insert("", "end", text="    " * (lvl - 1) + title,
                                values=(pno,))
        logging.info("Bookmarks cargados: %d", len(toc))

    def toggle_bookmarks(self) -> None:
        self._bm_visible = not self._bm_visible
        if self._bm_visible:
            self.bm_frame.pack(side="left", fill="y",
                               before=self.canvas_frame)
        else:
            self.bm_frame.pack_forget()

    def _on_bookmark_select(self, event=None) -> None:
        sel = self.bm_tree.selection()
        if not sel:
            return
        values = self.bm_tree.item(sel[0], "values")
        if values:
            try:
                self.goto_page(int(values[0]))
            except (ValueError, IndexError):
                pass

    # ---------------- varios ----------------
    @staticmethod
    def _format_size(nbytes: int) -> str:
        size = float(nbytes)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if size < 1024 or unit == "TB":
                return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
            size /= 1024
        return f"{size:.1f} TB"

    def _set_status(self, msg: str) -> None:
        self.status_var.set(msg)


def main() -> int:
    if pymupdf is None:
        # Tk mínimo para avisar sin dependencias
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror(
            "Falta PyMuPDF",
            "Visor PDF necesita PyMuPDF y Pillow.\n\n"
            "Ejecuta instalar-visor-pdf.bat para instalarlas.",
        )
        r.destroy()
        return 1

    RootClass = TkinterDnD.Tk if TkinterDnD else tk.Tk
    root = RootClass()
    app = PdfViewerApp(root)
    attach_text_context_menu(root)

    def _on_pdf_drop(event, path):
        if path.lower().endswith(".pdf"):
            app.open_pdf(path)

    enable_file_dnd(root, _on_pdf_drop)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
