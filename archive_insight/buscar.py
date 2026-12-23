import csv
import os
import shutil
import subprocess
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
import settings

LOG_PATH = os.path.join(APP_DIR, "buscar.log")
DB_PATH = os.path.join(APP_DIR, "archives.db")

# El log se resetea (modo escritura) cada vez que se abre la app
import logging

logging.basicConfig(
    filename=LOG_PATH,
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

import atexit as _atexit_app
import sys as _sys_app

_APP_STATE = {"fatal": False}


def _excepthook_app(exc_type, exc, tb):
    _APP_STATE["fatal"] = True
    logging.error("Error fatal no controlado", exc_info=(exc_type, exc, tb))


_sys_app.excepthook = _excepthook_app


def _log_shutdown():
    modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
    logging.info("Aplicacion cerrada: %s", modo)


_atexit_app.register(_log_shutdown)


def log_error(text):
    logging.error("%s", text)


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


UNITS = {"Bytes": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3}


class SearchApp:
    def __init__(self, root):
        self.root = root
        root.title("ArchiveInsight - Buscador")
        root.geometry("980x620")
        root.minsize(760, 480)

        self._rows = []
        self._sort_col = None
        self._sort_reverse = False

        self._build_menus()
        self._build_filters()
        self._build_results()
        self._build_statusbar()

        if HAS_DND:
            root.drop_target_register(DND_FILES)
            root.dnd_bind("<<Drop>>", self._on_drop)

        self._load_settings()
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _load_settings(self):
        data = settings.load_settings().get("buscar", {})
        for var, key in (
            (self.f_name, "name"), (self.f_ext, "ext"), (self.f_folder, "folder"),
            (self.f_min, "min"), (self.f_max, "max"),
            (self.f_date_from, "date_from"), (self.f_date_to, "date_to"),
        ):
            var.set(data.get(key, ""))
        self.f_unit.set(data.get("unit", "MB"))
        self.f_limit.set(data.get("limit", "500"))

    def _save_settings(self):
        settings.save_settings("buscar", {
            "name": self.f_name.get(),
            "ext": self.f_ext.get(),
            "folder": self.f_folder.get(),
            "min": self.f_min.get(),
            "max": self.f_max.get(),
            "unit": self.f_unit.get(),
            "date_from": self.f_date_from.get(),
            "date_to": self.f_date_to.get(),
            "limit": self.f_limit.get(),
        })

    def _on_close(self):
        self._save_settings()
        self.root.destroy()

    # ---------------- UI ----------------

    def _build_menus(self):
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Exportar resultados a CSV...", command=self._export_csv)
        file_menu.add_separator()
        file_menu.add_command(label="Salir", command=self._on_close)
        menubar.add_cascade(label="Archivo", menu=file_menu)
        self.root.config(menu=menubar)

    def _build_filters(self):
        frame = ttk.LabelFrame(self.root, text="Filtros (deja vacio lo que no uses)", padding=8)
        frame.pack(fill="x", padx=8, pady=(8, 0))

        self.f_name = tk.StringVar()
        self.f_ext = tk.StringVar()
        self.f_folder = tk.StringVar()
        self.f_min = tk.StringVar()
        self.f_max = tk.StringVar()
        self.f_unit = tk.StringVar(value="MB")
        self.f_date_from = tk.StringVar()
        self.f_date_to = tk.StringVar()
        self.f_limit = tk.StringVar(value="500")

        row1 = ttk.Frame(frame)
        row1.pack(fill="x")
        self._field(row1, 0, "Nombre contiene:", self.f_name)
        self._field(row1, 1, "Extension (sin punto):", self.f_ext)
        self._field(row1, 2, "Carpeta interna:", self.f_folder)

        row2 = ttk.Frame(frame)
        row2.pack(fill="x", pady=(6, 0))
        self._field(row2, 0, "Tamano min:", self.f_min)
        self._field(row2, 1, "Tamano max:", self.f_max)

        ttk.Label(row2, text="Unidad:").grid(row=0, column=4, sticky="e", padx=(0, 4))
        ttk.Combobox(row2, textvariable=self.f_unit, values=list(UNITS.keys()),
                     width=6, state="readonly").grid(row=0, column=5, sticky="w")

        self._field(row2, 2, "Fecha desde (AAAA-MM-DD):", self.f_date_from)
        self._field(row2, 3, "Fecha hasta (AAAA-MM-DD):", self.f_date_to)

        row3 = ttk.Frame(frame)
        row3.pack(fill="x", pady=(6, 0))
        ttk.Label(row3, text="Max. resultados:").grid(row=0, column=0, sticky="e", padx=(0, 4))
        ttk.Spinbox(row3, textvariable=self.f_limit, from_=1, to=100000,
                    width=8).grid(row=0, column=1, sticky="w")

        hint = "Arrastra un archivo o carpeta aqui para filtrar por su nombre." if HAS_DND else \
            "Instala tkinterdnd2 para activar arrastrar y soltar."
        ttk.Label(frame, text=hint, foreground="#666666").pack(anchor="w", pady=(6, 0))

        btns = ttk.Frame(self.root, padding=(8, 6))
        btns.pack(fill="x")
        self.search_btn = ttk.Button(btns, text="Buscar", command=self._start_search)
        self.search_btn.pack(side="left")
        ttk.Button(btns, text="Limpiar", command=self._clear_all).pack(side="left", padx=(8, 0))
        ttk.Button(btns, text="Exportar CSV", command=self._export_csv).pack(side="left", padx=(8, 0))

    def _field(self, parent, col, label, var, width=22):
        base = col * 2
        ttk.Label(parent, text=label).grid(row=0, column=base, sticky="e", padx=(0, 4))
        ttk.Entry(parent, textvariable=var, width=width).grid(row=0, column=base + 1, sticky="ew", padx=(0, 12))
        parent.columnconfigure(base + 1, weight=1)

    def _build_results(self):
        frame = ttk.Frame(self.root, padding=(8, 0, 8, 8))
        frame.pack(fill="both", expand=True)

        cols = ("name", "ipath", "ext", "size", "date", "archive")
        self.tree = ttk.Treeview(frame, columns=cols, show="headings")
        headings = {
            "name": "Nombre", "ipath": "Carpeta interna", "ext": "Ext",
            "size": "Tamano", "date": "Fecha mod.", "archive": "Comprimido",
        }
        widths = {"name": 220, "ipath": 160, "ext": 50, "size": 100,
                  "date": 150, "archive": 230}
        self._col_index = {col: i for i, col in enumerate(cols)}
        for col in cols:
            self.tree.heading(col, text=headings[col],
                              command=lambda c=col: self._sort_by(c))
            self.tree.column(col, width=widths[col], anchor="w")

        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.config(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree_menu = tk.Menu(self.tree, tearoff=0)
        self.tree_menu.add_command(label="Extraer comprimido completo...",
                                   command=lambda: self._extract(False))
        self.tree_menu.add_command(label="Extraer elemento seleccionado...",
                                   command=lambda: self._extract(True))
        self.tree_menu.add_separator()
        self.tree_menu.add_command(label="Abrir carpeta del comprimido",
                                   command=lambda: self._open_archive(False))
        self.tree_menu.add_command(label="Abrir archivo comprimido",
                                   command=lambda: self._open_archive(True))
        self.tree_menu.add_separator()
        self.tree_menu.add_command(label="Copiar ruta interna",
                                   command=lambda: self._copy_value(1))
        self.tree_menu.add_command(label="Copiar ruta del comprimido",
                                   command=lambda: self._copy_value(5))
        self.tree.bind("<Button-3>", self._popup_menu)
        self.tree.bind("<Double-1>", lambda e: self._open_archive(False))

    def _build_statusbar(self):
        self.status = tk.StringVar(value="Listo")
        ttk.Label(self.root, textvariable=self.status, relief="sunken",
                  anchor="w", padding=(6, 2)).pack(side="bottom", fill="x")

    # ---------------- Acciones ----------------

    def _on_drop(self, event):
        path = parse_drop_path(event.data).strip().strip('"')
        if not path:
            return
        self.f_name.set(os.path.basename(path))

    def _popup_menu(self, event):
        row = self.tree.identify_row(event.y)
        if row:
            self.tree.selection_set(row)
        try:
            self.tree_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.tree_menu.grab_release()

    def _selected_values(self):
        sel = self.tree.selection()
        if not sel:
            return None
        return self.tree.item(sel[0], "values")

    def _open_archive(self, open_file):
        values = self._selected_values()
        if not values:
            return
        archive_path = values[5]
        target = archive_path if open_file else os.path.dirname(archive_path)
        try:
            os.startfile(target)
        except Exception:
            log_error(traceback.format_exc())
            messagebox.showerror("Error", f"No se pudo abrir:\n{target}")

    def _copy_value(self, index):
        values = self._selected_values()
        if values and len(values) > index:
            self.root.clipboard_clear()
            self.root.clipboard_append(values[index])

    def _extract(self, only_item):
        values = self._selected_values()
        if not values:
            return
        name, ipath, archive_path = values[0], values[1], values[5]

        dest = filedialog.askdirectory(
            title="Carpeta destino para extraer",
            initialdir=os.path.dirname(archive_path) or APP_DIR)
        if not dest:
            return

        seven_z = SevenZipWrapper().exe
        seven_z_ok = os.path.exists(seven_z) if seven_z != "7z" else bool(shutil.which("7z"))
        if not seven_z_ok:
            messagebox.showerror("7-Zip no encontrado",
                                 "No se encontro 7z.exe. Instala 7-Zip para extraer.")
            return

        items = []
        if only_item:
            if ipath:
                items = [f"{ipath}\\{name}", f"{ipath}/{name}"]
            else:
                items = [name]

        self.status.set("Extrayendo...")
        threading.Thread(target=self._extract_worker,
                         args=(seven_z, archive_path, items, dest),
                         daemon=True).start()

    def _extract_worker(self, seven_z, archive_path, items, dest):
        try:
            last_error = ""
            for item in items or [None]:
                cmd = [seven_z, "x", archive_path]
                if item:
                    cmd.append(item)
                cmd += [f"-o{dest}", "-y"]
                result = subprocess.run(cmd, capture_output=True, text=True,
                                        encoding="utf-8", errors="replace")
                if result.returncode == 0:
                    self.root.after(0, lambda: self._extract_done(dest))
                    return
                last_error = (result.stderr or result.stdout or "").strip()
                log_error(f"7z error ({item}): {last_error}")

            self.root.after(0, lambda e=last_error: self._extract_failed(e))
        except Exception:
            err = traceback.format_exc()
            log_error(err)
            self.root.after(0, lambda: self._extract_failed(err))

    def _extract_done(self, dest):
        self.status.set(f"Extraccion completada en {dest}")
        if messagebox.askyesno("Extraccion", f"¿Abrir la carpeta destino?\n{dest}"):
            try:
                os.startfile(dest)
            except Exception:
                log_error(traceback.format_exc())

    def _extract_failed(self, error):
        self.status.set("Error en la extraccion")
        messagebox.showerror("Error al extraer", error or "Error desconocido de 7-Zip.")

    def _parse_size(self, text):
        text = text.strip()
        if not text:
            return None
        try:
            value = float(text)
        except ValueError:
            raise ValueError(f"Tamano invalido: '{text}'")
        if value < 0:
            raise ValueError("El tamano no puede ser negativo.")
        return int(value * UNITS[self.f_unit.get()])

    def _parse_limit(self):
        text = self.f_limit.get().strip()
        try:
            limit = int(text) if text else 500
        except ValueError:
            limit = 500
        return max(1, limit)

    def _start_search(self):
        try:
            min_size = self._parse_size(self.f_min.get())
            max_size = self._parse_size(self.f_max.get())
        except ValueError as exc:
            messagebox.showerror("Tamano invalido", str(exc))
            return
        if min_size is not None and max_size is not None and min_size > max_size:
            messagebox.showwarning("Rango invalido",
                                   "El tamano minimo es mayor que el maximo.")
            return

        filters = {
            "name": self.f_name.get().strip() or None,
            "extension": self.f_ext.get().strip() or None,
            "internal_folder": self.f_folder.get().strip() or None,
            "min_size": min_size,
            "max_size": max_size,
            "date_from": self.f_date_from.get().strip() or None,
            "date_to": self.f_date_to.get().strip() or None,
            "limit": self._parse_limit(),
        }

        self._save_settings()
        self.search_btn.config(state="disabled")
        self.status.set("Buscando...")
        threading.Thread(target=self._search_worker, args=(filters,), daemon=True).start()

    def _search_worker(self, filters):
        try:
            db = ArchiveDB(DB_PATH)
            results = db.search_items(**filters)
            self.root.after(0, lambda: self._fill_results(results))
            self.root.after(0, lambda: self.status.set(f"{len(results)} resultados"))
        except Exception:
            err = traceback.format_exc()
            log_error(err)
            self.root.after(0, lambda: self._log_and_status(err, "Error en la busqueda"))
        finally:
            self.root.after(0, lambda: self.search_btn.config(state="normal"))

    def _log_and_status(self, err, status):
        messagebox.showerror("Error", err)
        self.status.set(status)

    def _fill_results(self, results):
        self._rows = list(results)
        self._sort_col = None
        self._sort_reverse = False
        self._render()

    def _render(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for name, ipath, ext, size, date, archive_path in self._rows:
            self.tree.insert("", "end", values=(
                name, ipath, ext, format_size(size),
                date.split(" ")[0] if date else "-", archive_path))

    def _sort_by(self, col):
        idx = self._col_index[col]
        if self._sort_col == col:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_col = col
            self._sort_reverse = False
        self._rows.sort(key=lambda r: (r[idx] is None, r[idx]), reverse=self._sort_reverse)
        self._render()

    def _clear_all(self):
        self._rows = []
        self._render()
        for var in (self.f_name, self.f_ext, self.f_folder, self.f_min,
                    self.f_max, self.f_date_from, self.f_date_to):
            var.set("")
        self.f_unit.set("MB")
        self.f_limit.set("500")
        self.status.set("Listo")

    def _export_csv(self):
        if not self._rows:
            messagebox.showinfo("Sin datos", "No hay resultados para exportar.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            initialfile="resultados_busqueda.csv")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as fh:
                writer = csv.writer(fh)
                writer.writerow(["Nombre", "Carpeta interna", "Extension", "Tamano (bytes)",
                                 "Fecha mod.", "Archivo comprimido"])
                writer.writerows(self._rows)
            self.status.set(f"Exportado: {path}")
        except Exception as exc:
            log_error(traceback.format_exc())
            messagebox.showerror("Error", f"No se pudo exportar:\n{exc}")


def main():
    root = ROOT_CLASS()
    SearchApp(root)
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log_error(traceback.format_exc())
        raise
