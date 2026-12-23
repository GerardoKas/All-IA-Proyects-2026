"""
GUI para guardar paginas web completas en un solo archivo HTML autocontenido.

Uso:
    python save_webpage_gui.py
"""

import json
import logging
import os
import re
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from tkinterdnd2 import DND_FILES, TkinterDnD

from save_webpage import save_page


APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "save_webpage.log"),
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

def app_dir() -> str:
    """Carpeta del ejecutable (si esta congelado) o del script."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


SETTINGS_PATH = os.path.join(app_dir(), "settings.json")


def load_settings() -> dict:
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def save_settings(data: dict) -> None:
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


class App(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title("Guardar pagina web completa")
        self.settings = load_settings()
        self.geometry(self.settings.get("geometry", "620x250"))
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        pad = {"padx": 12, "pady": 6}

        ttk.Label(self, text="URL o archivo local:").grid(row=0, column=0, sticky="w", **pad)
        self.url_var = tk.StringVar(value=self.settings.get("url", ""))
        self.url_entry = ttk.Entry(self, textvariable=self.url_var, width=52)
        self.url_entry.grid(row=1, column=0, columnspan=2, sticky="we", **pad)
        self._add_context_menu(self.url_entry)
        self.url_entry.drop_target_register(DND_FILES)
        self.url_entry.dnd_bind("<<Drop>>", self.on_drop)
        ttk.Button(self, text="Examinar...", command=self.pick_input).grid(row=1, column=2, sticky="e", **pad)

        ttk.Label(self, text="Guardar como:").grid(row=2, column=0, sticky="w", **pad)
        self.out_var = tk.StringVar(value=self.settings.get("output", "pagina.html"))
        self.out_entry = ttk.Entry(self, textvariable=self.out_var, width=55)
        self.out_entry.grid(row=2, column=1, sticky="we", **pad)
        self._add_context_menu(self.out_entry)
        self.out_btn = ttk.Button(self, text="Examinar...", command=self.pick_output)
        self.out_btn.grid(row=2, column=2, **pad)

        ttk.Label(self, text="Añadir sufijo:").grid(row=3, column=0, sticky="w", **pad)
        self.suffix_var = tk.StringVar(value=self.settings.get("suffix", ""))
        self.suffix_entry = ttk.Entry(self, textvariable=self.suffix_var, width=20)
        self.suffix_entry.grid(row=3, column=1, sticky="we", **pad)
        self._add_context_menu(self.suffix_entry)
        ttk.Label(self, text="(ej. -Compilado)", foreground="gray").grid(row=3, column=2, sticky="w", **pad)

        self.keep_date_var = tk.BooleanVar(value=self.settings.get("keep_date", False))
        ttk.Checkbutton(
            self,
            text="Conservar fecha del archivo original",
            variable=self.keep_date_var,
        ).grid(row=4, column=0, columnspan=3, sticky="w", **pad)

        self.same_name_var = tk.BooleanVar(value=self.settings.get("same_name", False))
        ttk.Checkbutton(
            self,
            text="Conservar nombre y ruta del archivo original",
            variable=self.same_name_var,
            command=self._toggle_same_name,
        ).grid(row=5, column=0, columnspan=3, sticky="w", **pad)
        self._toggle_same_name()

        self.delete_var = tk.BooleanVar(value=self.settings.get("delete_original", False))
        ttk.Checkbutton(
            self,
            text="Eliminar archivo original tras guardar (a la Papelera)",
            variable=self.delete_var,
        ).grid(row=6, column=0, columnspan=3, sticky="w", **pad)

        self.progress = ttk.Progressbar(self, mode="indeterminate", length=520)
        self.progress.grid(row=7, column=0, columnspan=3, sticky="we", padx=12, pady=4)

        self.status = ttk.Label(self, text="Listo.", foreground="gray", wraplength=520)
        self.status.grid(row=8, column=0, columnspan=3, sticky="w", **pad)

        ttk.Button(self, text="Generar", command=self.start_download).grid(row=9, column=0, columnspan=3, pady=10)

        self.columnconfigure(1, weight=1)

        # La ventana nunca debe ser mas pequena de lo que ocupan los controles
        self.update_idletasks()
        need_w = max(self.winfo_reqwidth(), 592)
        need_h = self.winfo_reqheight() + 40  # margen para barra de titulo/bordes
        w, h = self.winfo_width(), self.winfo_height()
        if w < need_w or h < need_h:
            x = max(self.winfo_x(), 0)
            y = max(self.winfo_y(), 0)
            self.geometry(f"{max(w, need_w)}x{max(h, need_h)}+{x}+{y}")

    def _toggle_same_name(self) -> None:
        state = "disabled" if self.same_name_var.get() else "normal"
        self.out_entry.config(state=state)
        self.out_btn.config(state=state)

    def on_drop(self, event) -> None:
        """Recibe archivos arrastrados (rutas locales) en el campo de entrada."""
        data = event.data.strip()
        if data.startswith("{"):
            # Formato tkdnd: {ruta1} {ruta2}; cada ruta puede tener espacios
            paths = re.findall(r"\{([^{}]+)\}", data)
            path = paths[0] if paths else data.strip("{}")
        else:
            path = data.split()[0] if data.split() else data
        if path:
            self.url_var.set(path)

    def _add_context_menu(self, entry: ttk.Entry) -> None:
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Cortar", command=lambda: entry.event_generate("<<Cut>>"))
        menu.add_command(label="Copiar", command=lambda: entry.event_generate("<<Copy>>"))
        menu.add_command(label="Pegar", command=lambda: entry.event_generate("<<Paste>>"))
        menu.add_separator()
        menu.add_command(label="Seleccionar todo", command=lambda: (entry.select_range(0, "end"), entry.icursor("end")))

        def show(event):
            menu.tk_popup(event.x_root, event.y_root)

        entry.bind("<Button-3>", show)

    def pick_input(self):
        path = filedialog.askopenfilename(
            filetypes=[("Paginas web", "*.html;*.htm"), ("Todos", "*.*")]
        )
        if path:
            self.url_var.set(path)

    def pick_output(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".html",
            filetypes=[("Pagina web", "*.html"), ("Todos", "*.*")],
            initialfile=self.out_var.get() or "pagina.html",
        )
        if path:
            self.out_var.set(path)

    def start_download(self):
        url = self.url_var.get().strip().strip("\"'")
        out = self.out_var.get().strip().strip("\"'")
        if not url:
            messagebox.showwarning("Falta la URL", "Escribe la URL de la pagina a guardar.")
            return
        if os.path.splitext(out)[1].lower() not in (".html", ".htm"):
            out += ".html"
        self.out_var.set(out)
        self.status.config(text="Descargando...", foreground="gray")
        self.progress.start(10)
        logging.info("Descarga iniciada: %s -> %s", url, out)
        suffix = self.suffix_var.get().strip().strip("\"'")
        threading.Thread(
            target=self._download,
            args=(url, out, self.keep_date_var.get(), suffix, self.same_name_var.get(), self.delete_var.get()),
            daemon=True,
        ).start()

    def _download(self, url: str, out: str, keep_date: bool, suffix: str, same_name: bool, delete_original: bool):
        try:
            actual = save_page(url, out, keep_date=keep_date, name_suffix=suffix, same_name=same_name, delete_original=delete_original) or out
            msg = f"Guardado en {os.path.abspath(actual)}"
            self.after(0, self._done, msg, "green")
        except Exception as e:
            logging.error("Error en descarga %s: %s", url, e)
            self.after(0, self._done, f"Error: {e}", "red")

    def _done(self, msg: str, color: str):
        self.progress.stop()
        self.status.config(text=msg, foreground=color)
        if color == "green":
            logging.info("Descarga completada: %s", msg)
            self.persist()

    def persist(self) -> None:
        save_settings({
            "url": self.url_var.get(),
            "output": self.out_var.get(),
            "geometry": self.geometry(),
            "keep_date": self.keep_date_var.get(),
            "same_name": self.same_name_var.get(),
            "delete_original": self.delete_var.get(),
            "suffix": self.suffix_var.get(),
        })

    def on_close(self) -> None:
        self.persist()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
