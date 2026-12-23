"""GUI directory compare tool.

Recursively compares two folders and lists files that are only in one
side or differ between the two. Select a "differ" entry and click
"Show Diff" to view a line-by-line diff of that file pair.

Usage:
    python dir_compare_gui.py
"""

import difflib
import hashlib
import logging
import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP_DIR = Path(os.environ.get("APP_DIR", Path(__file__).resolve().parent))
logging.basicConfig(
    filename=str(APP_DIR / "dir_compare.log"),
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

def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_directory(root: Path) -> dict[str, Path]:
    """Return {relative_posix_path: absolute_path} for all files under root."""
    files = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            full = Path(dirpath) / name
            rel = full.relative_to(root).as_posix()
            files[rel] = full
    return files


def read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def make_diff(a_path: Path, b_path: Path) -> str:
    a_lines = read_lines(a_path)
    b_lines = read_lines(b_path)
    return "\n".join(
        difflib.unified_diff(
            a_lines, b_lines, fromfile=str(a_path), tofile=str(b_path), lineterm=""
        )
    )


class DirCompareApp(_TkinterDnD.Tk if _TkinterDnD else tk.Tk):
    STATUS_TAGS = {
        "only_a": "only_a",
        "only_b": "only_b",
        "differ": "differ",
    }

    def __init__(self) -> None:
        super().__init__()
        self.title("Directory Compare")
        self.geometry("1000x700")
        self.minsize(700, 450)

        self.dir_a = tk.StringVar()
        self.dir_b = tk.StringVar()
        self.ignore_ws_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Select two folders to compare.")
        self.results: list[tuple[str, str, Path | None, Path | None]] = []

        self._build_ui()
        attach_text_context_menu(self)
        enable_file_dnd(self, self._on_drop)

    def _on_drop(self, event, path: str) -> None:
        w = event.widget
        if w is self.entry_a:
            self.dir_a.set(path)
        elif w is self.entry_b:
            self.dir_b.set(path)
        elif not self.dir_a.get():
            self.dir_a.set(path)

    def _build_ui(self) -> None:
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")

        ttk.Label(top, text="Folder A:").grid(row=0, column=0, sticky="w")
        self.entry_a = ttk.Entry(top, textvariable=self.dir_a)
        self.entry_a.grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Button(top, text="Browse...", command=lambda: self._browse_dir(self.dir_a)).grid(
            row=0, column=2
        )

        ttk.Label(top, text="Folder B:").grid(row=1, column=0, sticky="w")
        self.entry_b = ttk.Entry(top, textvariable=self.dir_b)
        self.entry_b.grid(row=1, column=1, sticky="ew", padx=4)
        ttk.Button(top, text="Browse...", command=lambda: self._browse_dir(self.dir_b)).grid(
            row=1, column=2
        )

        top.columnconfigure(1, weight=1)

        options = ttk.Frame(self, padding=(8, 0))
        options.pack(fill="x")
        ttk.Checkbutton(
            options, text="Ignore whitespace in diffs", variable=self.ignore_ws_var
        ).pack(side="left")
        ttk.Button(options, text="Compare Directories", command=self.compare).pack(
            side="right", padx=(8, 0)
        )
        ttk.Button(options, text="Show Diff", command=self.show_diff).pack(side="right")

        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=8, pady=(4, 0))

        left = ttk.Frame(paned)
        paned.add(left, weight=1)

        columns = ("status", "path", "size_a", "size_b")
        self.tree = ttk.Treeview(left, columns=columns, show="headings")
        self.tree.heading("status", text="Status")
        self.tree.heading("path", text="Path")
        self.tree.heading("size_a", text="Size A")
        self.tree.heading("size_b", text="Size B")
        self.tree.column("status", width=90, anchor="center", stretch=False)
        self.tree.column("path", width=380)
        self.tree.column("size_a", width=80, anchor="e", stretch=False)
        self.tree.column("size_b", width=80, anchor="e", stretch=False)
        tree_scroll = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        right = ttk.Frame(paned)
        paned.add(right, weight=2)

        self.diff_text = tk.Text(right, wrap="none", font=("Consolas", 10), state="disabled")
        diff_scroll_y = ttk.Scrollbar(right, orient="vertical", command=self.diff_text.yview)
        diff_scroll_x = ttk.Scrollbar(right, orient="horizontal", command=self.diff_text.xview)
        self.diff_text.configure(
            yscrollcommand=diff_scroll_y.set, xscrollcommand=diff_scroll_x.set
        )
        self.diff_text.grid(row=0, column=0, sticky="nsew")
        diff_scroll_y.grid(row=0, column=1, sticky="ns")
        diff_scroll_x.grid(row=1, column=0, sticky="ew")
        right.grid_rowconfigure(0, weight=1)
        right.grid_columnconfigure(0, weight=1)

        self._configure_tags()
        ttk.Label(self, textvariable=self.status_var, padding=6).pack(fill="x")

    def _configure_tags(self) -> None:
        self.tree.tag_configure("only_a", foreground="#cf222e")
        self.tree.tag_configure("only_b", foreground="#1a7f37")
        self.tree.tag_configure("differ", foreground="#9a6700")

        self.diff_text.tag_configure("add", foreground="#1a7f37")
        self.diff_text.tag_configure("remove", foreground="#cf222e")
        self.diff_text.tag_configure("header", foreground="#8250df")
        self.diff_text.tag_configure("hunk", foreground="#0550ae")

    def _browse_dir(self, var: tk.StringVar) -> None:
        path = filedialog.askdirectory(title="Select folder")
        if path:
            var.set(path)

    def compare(self) -> None:
        dir_a = Path(self.dir_a.get().strip())
        dir_b = Path(self.dir_b.get().strip())

        if not dir_a.is_dir() or not dir_b.is_dir():
            messagebox.showerror("Error", "Please select two valid folders.")
            return

        self.status_var.set("Scanning and comparing...")
        self.update_idletasks()
        logging.info("Comparacion de carpetas iniciada: A=%s B=%s", dir_a, dir_b)

        try:
            files_a = scan_directory(dir_a)
            files_b = scan_directory(dir_b)
        except OSError as exc:
            messagebox.showerror("Error", str(exc))
            self.status_var.set("Comparison failed.")
            logging.error("Error comparando carpetas: %s", exc)
            return

        self.results = []
        all_paths = sorted(set(files_a) | set(files_b))
        for rel in all_paths:
            pa, pb = files_a.get(rel), files_b.get(rel)
            if pa is None:
                self.results.append(("only_b", rel, None, pb))
            elif pb is None:
                self.results.append(("only_a", rel, pa, None))
            elif file_hash(pa) != file_hash(pb):
                self.results.append(("differ", rel, pa, pb))

        self._populate_tree(files_a, files_b)
        n_a = sum(1 for r in self.results if r[0] == "only_a")
        n_b = sum(1 for r in self.results if r[0] == "only_b")
        n_d = sum(1 for r in self.results if r[0] == "differ")
        total = len(files_a) + len(files_b)
        self.status_var.set(
            f"Done: {n_a} only in A, {n_b} only in B, {n_d} differ "
            f"({total} files scanned)."
        )
        logging.info(
            "Comparacion finalizada: %s solo en A, %s solo en B, %s difieren (%s archivos)",
            n_a, n_b, n_d, total,
        )
        self._clear_diff("Select a 'differ' file and click Show Diff.")

    def _populate_tree(self, files_a: dict, files_b: dict) -> None:
        self.tree.delete(*self.tree.get_children())
        for status, rel, pa, pb in self.results:
            size_a = pa.stat().st_size if pa else ""
            size_b = pb.stat().st_size if pb else ""
            label = {"only_a": "Only in A", "only_b": "Only in B", "differ": "Differ"}[status]
            self.tree.insert(
                "", "end", values=(label, rel, size_a, size_b), tags=(status,)
            )

    def _on_select(self, _event=None) -> None:
        self.show_diff()

    def show_diff(self) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        item = self.tree.item(selection[0])
        values = item["values"]
        status, rel = values[0], values[1]

        entry = next((r for r in self.results if r[1] == rel), None)
        if entry is None:
            return
        _, _, pa, pb = entry

        self.diff_text.configure(state="normal")
        self.diff_text.delete("1.0", "end")

        if status != "differ" or pa is None or pb is None:
            self.diff_text.insert(
                "end",
                f"{status}: {rel}\n\n"
                + (f"A: {pa}" if pa else "")
                + (f"\nB: {pb}" if pb else "")
                + "\n",
            )
            self.diff_text.configure(state="disabled")
            return

        try:
            a_lines = read_lines(pa)
            b_lines = read_lines(pb)
            if self.ignore_ws_var.get():
                a_lines = [" ".join(l.split()) for l in a_lines]
                b_lines = [" ".join(l.split()) for l in b_lines]
            diff_lines = list(
                difflib.unified_diff(
                    a_lines, b_lines, fromfile=str(pa), tofile=str(pb), lineterm=""
                )
            )
        except OSError as exc:
            self.diff_text.insert("end", f"Error reading files: {exc}\n")
            self.diff_text.configure(state="disabled")
            return

        if not diff_lines:
            self.diff_text.insert("end", "No textual differences (binary or whitespace-only).\n")
        else:
            for line in diff_lines:
                tag = self._diff_tag(line)
                self.diff_text.insert("end", line + "\n", tag)
        self.diff_text.configure(state="disabled")

    @staticmethod
    def _diff_tag(line: str) -> str:
        if line.startswith("+++") or line.startswith("---"):
            return "header"
        if line.startswith("@@"):
            return "hunk"
        if line.startswith("+"):
            return "add"
        if line.startswith("-"):
            return "remove"
        return ""

    def _clear_diff(self, message: str) -> None:
        self.diff_text.configure(state="normal")
        self.diff_text.delete("1.0", "end")
        self.diff_text.insert("end", message + "\n")
        self.diff_text.configure(state="disabled")


if __name__ == "__main__":
    app = DirCompareApp()
    app.mainloop()
