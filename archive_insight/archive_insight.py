import os
import sys
import threading
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    ROOT_CLASS = TkinterDnD.Tk
    HAS_DND = True
except ImportError:
    ROOT_CLASS = tk.Tk
    HAS_DND = False

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)

from database import ArchiveDB
from sevenzip import SevenZipWrapper
from scanner import ArchiveScanner
import settings

LOG_PATH = os.path.join(APP_DIR, "archive_insight.log")
DB_PATH = os.path.join(APP_DIR, "archives.db")

# El log se resetea (modo escritura) cada vez que se abre la app
import logging

logging.basicConfig(
    filename=LOG_PATH,
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)


def log_error(text):
    logging.error("%s", text)


def log_info(text):
    logging.info("%s", text)


def format_size(size):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024:
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} PB"


def parse_drop_path(data):
    data = data.strip()
    if data.startswith("{"):
        end = data.find("}")
        if end != -1:
            return data[1:end]
    return data.split(" ")[0] if data.split() else ""


class App:
    def __init__(self, root):
        self.root = root
        root.title("ArchiveInsight")
        root.geometry("920x620")
        root.minsize(720, 480)

        self._build_menus()
        self._build_scan_tab()
        self._build_search_tab()
        self._build_statusbar()

        if HAS_DND:
            root.drop_target_register(DND_FILES)
            root.dnd_bind("<<Drop>>", self._on_drop)

        self._load_settings()
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _load_settings(self):
        data = settings.load_settings().get("gui", {})
        self.scan_path.set(data.get("scan_path", ""))
        for var, key in (
            (self.f_name, "name"), (self.f_ext, "ext"), (self.f_folder, "folder"),
            (self.f_min, "min"), (self.f_max, "max"),
            (self.f_date_from, "date_from"), (self.f_date_to, "date_to"),
        ):
            var.set(data.get(key, ""))
        saved_exts = data.get("exts")
        if isinstance(saved_exts, list):
            for ext, var in self.scan_ext_vars.items():
                var.set(ext in saved_exts)

    def _save_settings(self):
        settings.save_settings("gui", {
            "scan_path": self.scan_path.get(),
            "name": self.f_name.get(),
            "ext": self.f_ext.get(),
            "folder": self.f_folder.get(),
            "min": self.f_min.get(),
            "max": self.f_max.get(),
            "date_from": self.f_date_from.get(),
            "date_to": self.f_date_to.get(),
            "exts": [ext for ext, var in self.scan_ext_vars.items() if var.get()],
        })

    def _on_close(self):
        self._save_settings()
        self.root.destroy()

    # ---------------- Construccion de UI ----------------

    def _build_menus(self):
        menubar = tk.Menu(self.root)
        app_menu = tk.Menu(menubar, tearoff=0)
        app_menu.add_command(label="Salir", command=self._on_close)
        menubar.add_cascade(label="Archivo", menu=app_menu)
        self.root.config(menu=menubar)

    def _build_scan_tab(self):
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=6, pady=6)

        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text="Escanear (crear/actualizar DB)")

        top = ttk.Frame(tab)
        top.pack(fill="x")
        ttk.Label(top, text="Carpeta a escanear:").grid(row=0, column=0, sticky="w")

        self.scan_path = tk.StringVar()
        entry = ttk.Entry(top, textvariable=self.scan_path)
        entry.grid(row=1, column=0, sticky="ew", pady=(2, 0))
        top.columnconfigure(0, weight=1)

        btns = ttk.Frame(top)
        btns.grid(row=1, column=1, sticky="e", padx=(6, 0), pady=(2, 0))
        ttk.Button(btns, text="Examinar...", command=self._browse).pack(side="left")
        self.scan_btn = ttk.Button(btns, text="Escanear", command=self._start_scan)
        self.scan_btn.pack(side="left", padx=(6, 0))

        hint = "Arrastra una carpeta aqui para seleccionarla." if HAS_DND else \
            "Instala tkinterdnd2 para activar arrastrar y soltar."
        ttk.Label(top, text=hint, foreground="#666666").grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))

        types_frame = ttk.LabelFrame(tab, text="Tipos de comprimido a escanear", padding=(6, 4))
        types_frame.pack(fill="x", pady=(8, 0))
        self.scan_ext_vars = {}
        for i, ext in enumerate([".zip", ".7z", ".rar", ".iso", ".tar", ".gz", ".bz2"]):
            var = tk.BooleanVar(value=True)
            self.scan_ext_vars[ext] = var
            ttk.Checkbutton(types_frame, text=ext, variable=var).grid(
                row=0, column=i, sticky="w", padx=(0, 10))

        log_frame = ttk.Frame(tab)
        log_frame.pack(fill="both", expand=True, pady=(8, 0))

        self.log_text = tk.Text(log_frame, wrap="word", state="disabled",
                                font=("Consolas", 9))
        vsb = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.config(yscrollcommand=vsb.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.log_text.tag_configure("error", foreground="#b00020")

        self._build_log_menu()

    def _build_log_menu(self):
        self.log_menu = tk.Menu(self.log_text, tearoff=0)
        self.log_menu.add_command(label="Limpiar registro", command=self._log_clear)
        self.log_menu.add_command(label="Copiar todo", command=self._log_copy_all)
        self.log_text.bind("<Button-3>", self._popup_log_menu)

    def _popup_log_menu(self, event):
        try:
            self.log_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.log_menu.grab_release()

    def _log_clear(self):
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.config(state="disabled")

    def _log_copy_all(self):
        content = self.log_text.get("1.0", "end-1c")
        self.root.clipboard_clear()
        self.root.clipboard_append(content)

    def _build_search_tab(self):
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text="Buscar")

        filters = ttk.LabelFrame(tab, text="Filtros (deja vacio lo que no uses)", padding=8)
        filters.pack(fill="x")

        self.f_name = tk.StringVar()
        self.f_ext = tk.StringVar()
        self.f_folder = tk.StringVar()
        self.f_min = tk.StringVar()
        self.f_max = tk.StringVar()
        self.f_date_from = tk.StringVar()
        self.f_date_to = tk.StringVar()

        fields = [
            ("Nombre contiene:", self.f_name),
            ("Extension (sin punto):", self.f_ext),
            ("Carpeta interna:", self.f_folder),
            ("Tamano min (bytes):", self.f_min),
            ("Tamano max (bytes):", self.f_max),
            ("Fecha desde (AAAA-MM-DD):", self.f_date_from),
            ("Fecha hasta (AAAA-MM-DD):", self.f_date_to),
        ]
        for i, (label, var) in enumerate(fields):
            r, c = divmod(i, 2)
            ttk.Label(filters, text=label).grid(row=r, column=c * 2, sticky="e", padx=(0, 6), pady=2)
            ttk.Entry(filters, textvariable=var, width=28).grid(
                row=r, column=c * 2 + 1, sticky="ew", pady=2, padx=(0, 12))
        filters.columnconfigure(1, weight=1)
        filters.columnconfigure(3, weight=1)

        btn_frame = ttk.Frame(tab)
        btn_frame.pack(fill="x", pady=(8, 0))
        self.search_btn = ttk.Button(btn_frame, text="Buscar", command=self._start_search)
        self.search_btn.pack(side="left")
        ttk.Button(btn_frame, text="Limpiar resultados", command=self._clear_results).pack(
            side="left", padx=(8, 0))

        tree_frame = ttk.Frame(tab)
        tree_frame.pack(fill="both", expand=True, pady=(8, 0))

        cols = ("name", "ipath", "ext", "size", "date", "archive")
        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings")
        headings = {
            "name": "Nombre", "ipath": "Carpeta interna", "ext": "Ext",
            "size": "Tamano", "date": "Fecha mod.", "archive": "Comprimido",
        }
        widths = {"name": 220, "ipath": 160, "ext": 50, "size": 90,
                  "date": 140, "archive": 220}
        for col in cols:
            self.tree.heading(col, text=headings[col])
            self.tree.column(col, width=widths[col], anchor="w")

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.config(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self._build_tree_menu()
        self.tree.bind("<Double-1>", self._open_archive_folder)

    def _build_tree_menu(self):
        self.tree_menu = tk.Menu(self.tree, tearoff=0)
        self.tree_menu.add_command(label="Abrir carpeta del comprimido",
                                   command=self._open_archive_folder)
        self.tree_menu.add_command(label="Copiar ruta del comprimido",
                                   command=self._copy_archive_path)
        self.tree_menu.add_command(label="Copiar nombre", command=self._copy_item_name)
        self.tree.bind("<Button-3>", self._popup_tree_menu)

    def _popup_tree_menu(self, event):
        row = self.tree.identify_row(event.y)
        if row:
            self.tree.selection_set(row)
        try:
            self.tree_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.tree_menu.grab_release()

    def _selected_archive_path(self):
        sel = self.tree.selection()
        if not sel:
            return None
        values = self.tree.item(sel[0], "values")
        return values[5] if len(values) > 5 else None

    def _open_archive_folder(self, event=None):
        archive_path = self._selected_archive_path()
        if not archive_path:
            return
        folder = os.path.dirname(archive_path)
        try:
            os.startfile(folder)
        except Exception as exc:
            log_error(traceback.format_exc())
            messagebox.showerror("Error", f"No se pudo abrir la carpeta:\n{exc}")

    def _copy_archive_path(self):
        archive_path = self._selected_archive_path()
        if archive_path:
            self.root.clipboard_clear()
            self.root.clipboard_append(archive_path)

    def _copy_item_name(self):
        sel = self.tree.selection()
        if not sel:
            return
        values = self.tree.item(sel[0], "values")
        if values:
            self.root.clipboard_clear()
            self.root.clipboard_append(values[0])

    def _build_statusbar(self):
        self.status = tk.StringVar(value="Listo")
        bar = ttk.Label(self.root, textvariable=self.status, relief="sunken",
                        anchor="w", padding=(6, 2))
        bar.pack(side="bottom", fill="x")

    # ---------------- Acciones ----------------

    def _browse(self):
        directory = filedialog.askdirectory(initialdir=APP_DIR)
        if directory:
            self.scan_path.set(directory)

    def _on_drop(self, event):
        path = parse_drop_path(event.data)
        path = path.strip().strip('"')
        if not path:
            return
        if os.path.isfile(path):
            path = os.path.dirname(path)
        self.scan_path.set(path)
        self.notebook.select(0)

    def _log_write(self, msg, tag=None):
        self.log_text.config(state="normal")
        if tag:
            self.log_text.insert("end", msg + "\n", tag)
        else:
            self.log_text.insert("end", msg + "\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def _log_threadsafe(self, msg):
        self.root.after(0, lambda: self._log_write(msg))

    def _log_error_threadsafe(self, msg):
        self.root.after(0, lambda: self._log_write(msg, "error"))

    def _start_scan(self):
        path = self.scan_path.get().strip().strip('"')
        if not path:
            messagebox.showwarning("Falta carpeta", "Selecciona una carpeta a escanear.")
            return
        if not os.path.isdir(path):
            messagebox.showerror("Ruta invalida", f"No es un directorio:\n{path}")
            return

        exts = [ext for ext, var in self.scan_ext_vars.items() if var.get()]
        if not exts:
            messagebox.showwarning("Sin tipos", "Selecciona al menos un tipo de comprimido.")
            return

        self._save_settings()
        self.scan_btn.config(state="disabled")
        self.status.set("Escaneando...")
        threading.Thread(target=self._scan_worker, args=(path, exts), daemon=True).start()

    def _scan_progress(self, index, total):
        self.root.after(0, lambda: self.status.set(f"Escaneando... {index} de {total}"))

    def _scan_worker(self, path, exts):
        try:
            db = ArchiveDB(DB_PATH)
            scanner = ArchiveScanner(db, SevenZipWrapper(), log=self._log_threadsafe)
            self._log_threadsafe(f"Iniciando escaneo de: {path}")
            self._log_threadsafe("Tipos: " + ", ".join(exts))
            scanner.scan_directory(path, progress=self._scan_progress, extensions=exts)
            self._log_threadsafe("Escaneo finalizado.")
            self.root.after(0, lambda: self.status.set("Escaneo completado"))
        except Exception:
            err = traceback.format_exc()
            log_error(err)
            self._log_error_threadsafe(err)
            self.root.after(0, lambda: self.status.set("Error en el escaneo"))
        finally:
            self.root.after(0, lambda: self.scan_btn.config(state="normal"))

    def _clear_results(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def _start_search(self):
        try:
            min_size = int(self.f_min.get().strip()) if self.f_min.get().strip() else None
            max_size = int(self.f_max.get().strip()) if self.f_max.get().strip() else None
        except ValueError:
            messagebox.showerror("Tamano invalido", "Los tamanos min/max deben ser numeros enteros (bytes).")
            return

        filters = {
            "name": self.f_name.get().strip() or None,
            "extension": self.f_ext.get().strip() or None,
            "internal_folder": self.f_folder.get().strip() or None,
            "min_size": min_size,
            "max_size": max_size,
            "date_from": self.f_date_from.get().strip() or None,
            "date_to": self.f_date_to.get().strip() or None,
        }

        self._save_settings()
        self.search_btn.config(state="disabled")
        self.status.set("Buscando...")
        threading.Thread(target=self._search_worker, args=(filters,), daemon=True).start()

    def _search_worker(self, filters):
        try:
            db = ArchiveDB(DB_PATH)
            results = db.search_items(**filters)
            rows = [
                (name, ipath, ext, format_size(size),
                 date.split(" ")[0] if date else "-", archive_path)
                for name, ipath, ext, size, date, archive_path in results
            ]
            self.root.after(0, lambda: self._fill_results(rows))
            self.root.after(0, lambda: self.status.set(f"{len(rows)} resultados"))
        except Exception:
            err = traceback.format_exc()
            log_error(err)
            self._log_error_threadsafe(err)
            self.root.after(0, lambda: self.status.set("Error en la busqueda"))
        finally:
            self.root.after(0, lambda: self.search_btn.config(state="normal"))

    def _fill_results(self, rows):
        self._clear_results()
        for row in rows:
            self.tree.insert("", "end", values=row)


def main():
    log_info("Aplicacion iniciada")
    import atexit as _atexit_app
    import sys as _sys_app
    
    _APP_STATE = {"fatal": False}
    
    
    def _excepthook_app(exc_type, exc, tb):
        _APP_STATE["fatal"] = True
        log_error(f"Error fatal no controlado: {exc_type.__name__}: {exc}")
    
    
    _sys_app.excepthook = _excepthook_app
    
    
    def _log_shutdown_app():
        modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
        log_info(f"Aplicacion cerrada: {modo}")
    
    
    _atexit_app.register(_log_shutdown_app)

    root = ROOT_CLASS()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log_error(traceback.format_exc())
        raise
