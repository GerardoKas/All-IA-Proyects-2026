"""GUI file compare tool.

Usage:
    python file_compare_gui.py
"""

import difflib
import logging
import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP_DIR = Path(os.environ.get("APP_DIR", Path(__file__).resolve().parent))
logging.basicConfig(
    filename=str(APP_DIR / "file_compare.log"),
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logging.info("Aplicacion iniciada")


import atexit as _atexit_app
import sys as _sys_app

_APP_STATE = {"fatal": False}



# ---------------------------------------------------------------------------
# Menu contextual de portapapeles para campos de texto + DnD de archivos
# ---------------------------------------------------------------------------
try:
    from tkinterdnd2 import DND_FILES as _DND_FILES, TkinterDnD as _TkinterDnD
except Exception:
    _DND_FILES = _TkinterDnD = None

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
    if _TkinterDnD is None:
        return

    def _drop(event):
        path = _first_dropped_path(event.data)
        if path:
            on_drop(event, path)

    def _register(w):
        try:
            w.drop_target_register(_DND_FILES)
            w.dnd_bind("<<Drop>>", _drop)
        except tk.TclError:
            pass
        for child in w.winfo_children():
            _register(child)

    _register(root)

def _excepthook_app(exc_type, exc, tb):
    _APP_STATE["fatal"] = True
    logging.error("Error fatal no controlado", exc_info=(exc_type, exc, tb))


_sys_app.excepthook = _excepthook_app


def _log_shutdown_app():
    modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
    logging.info(f"Aplicacion cerrada: {modo}")


_atexit_app.register(_log_shutdown_app)

def read_lines(path: Path, ignore_whitespace: bool) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    if ignore_whitespace:
        lines = [" ".join(line.split()) for line in lines]
    return lines


def make_diff(a_name: str, b_name: str, a_lines: list[str], b_lines: list[str], unified: bool) -> str:
    diff_func = difflib.unified_diff if unified else difflib.context_diff
    return "\n".join(diff_func(a_lines, b_lines, fromfile=a_name, tofile=b_name, lineterm=""))


class CompareApp(_TkinterDnD.Tk if _TkinterDnD else tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("File Compare")
        self.geometry("900x650")
        self.minsize(600, 400)

        self.file_a = tk.StringVar()
        self.file_b = tk.StringVar()
        self.unified_var = tk.BooleanVar(value=True)
        self.ignore_ws_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Select two files to compare.")

        self._build_ui()
        attach_text_context_menu(self)
        enable_file_dnd(self, self._on_drop)

    def _on_drop(self, event, path: str) -> None:
        w = event.widget
        if w is self.entry_a:
            self.file_a.set(path)
        elif w is self.entry_b:
            self.file_b.set(path)
        elif not self.file_a.get():
            self.file_a.set(path)

    def _build_ui(self) -> None:
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")

        ttk.Label(top, text="File A:").grid(row=0, column=0, sticky="w")
        self.entry_a = ttk.Entry(top, textvariable=self.file_a)
        self.entry_a.grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Button(top, text="Browse...", command=lambda: self._browse(self.file_a)).grid(
            row=0, column=2
        )

        ttk.Label(top, text="File B:").grid(row=1, column=0, sticky="w")
        self.entry_b = ttk.Entry(top, textvariable=self.file_b)
        self.entry_b.grid(row=1, column=1, sticky="ew", padx=4)
        ttk.Button(top, text="Browse...", command=lambda: self._browse(self.file_b)).grid(
            row=1, column=2
        )

        top.columnconfigure(1, weight=1)

        options = ttk.Frame(self, padding=(8, 0))
        options.pack(fill="x")
        ttk.Checkbutton(options, text="Unified diff", variable=self.unified_var).pack(side="left")
        ttk.Checkbutton(
            options, text="Ignore whitespace", variable=self.ignore_ws_var
        ).pack(side="left", padx=12)
        ttk.Button(options, text="Compare", command=self.compare).pack(side="right")

        content = ttk.Frame(self)
        content.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=1)

        self.output = tk.Text(content, wrap="none", font=("Consolas", 10))
        scrollbar_y = ttk.Scrollbar(content, orient="vertical", command=self.output.yview)
        scrollbar_x = ttk.Scrollbar(content, orient="horizontal", command=self.output.xview)
        self.output.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)

        self.output.grid(row=0, column=0, sticky="nsew")
        scrollbar_y.grid(row=0, column=1, sticky="ns")
        scrollbar_x.grid(row=1, column=0, sticky="ew")

        self._tag_configure()
        ttk.Label(self, textvariable=self.status_var, padding=6).pack(fill="x")

    def _tag_configure(self) -> None:
        self.output.tag_configure("add", foreground="#1a7f37")
        self.output.tag_configure("remove", foreground="#cf222e")
        self.output.tag_configure("header", foreground="#8250df")
        self.output.tag_configure("hunk", foreground="#0550ae")
        self.output.tag_configure("meta", foreground="#57606a")

    def _browse(self, var: tk.StringVar) -> None:
        path = filedialog.askopenfilename(title="Select file")
        if path:
            var.set(path)

    def compare(self) -> None:
        path_a = Path(self.file_a.get().strip())
        path_b = Path(self.file_b.get().strip())

        if not path_a.is_file() or not path_b.is_file():
            messagebox.showerror("Error", "Please select two valid files.")
            return

        try:
            a_lines = read_lines(path_a, self.ignore_ws_var.get())
            b_lines = read_lines(path_b, self.ignore_ws_var.get())
        except OSError as exc:
            messagebox.showerror("Error", str(exc))
            logging.error("Error leyendo archivos: %s", exc)
            return

        self.output.delete("1.0", "end")

        if a_lines == b_lines:
            self.output.insert("end", "Files are identical.\n", "meta")
            self.status_var.set("Files are identical.")
            logging.info("Comparacion finalizada: archivos identicos (%s, %s)", path_a, path_b)
            return

        similarity = difflib.SequenceMatcher(None, a_lines, b_lines).ratio() * 100
        self.output.insert("end", f"Similarity: {similarity:.1f}%\n\n", "meta")

        diff_lines = make_diff(
            str(path_a), str(path_b), a_lines, b_lines, self.unified_var.get()
        ).splitlines()
        for line in diff_lines:
            tag = self._line_tag(line)
            self.output.insert("end", line + "\n", tag)

        self.status_var.set(f"Files differ ({similarity:.1f}% similar).")
        logging.info("Comparacion finalizada: %.1f%% similar (%s vs %s)", similarity, path_a, path_b)

    @staticmethod
    def _line_tag(line: str) -> str:
        if line.startswith("+++") or line.startswith("---") or line.startswith("***"):
            return "header"
        if line.startswith("@@") or line.startswith("***************"):
            return "hunk"
        if line.startswith("+"):
            return "add"
        if line.startswith("-"):
            return "remove"
        return ""


if __name__ == "__main__":
    app = CompareApp()
    app.mainloop()
