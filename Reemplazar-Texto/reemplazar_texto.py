import logging
import os
import re
import threading
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

DEFAULT_EXTENSIONS = ".htm? .txt"
ENCODINGS = ("utf-8", "cp1252", "latin-1")

APP_DIR = Path(os.environ.get("APP_DIR", Path(__file__).resolve().parent))
LOG_FILE = APP_DIR / "reemplazar-texto.log"
logging.basicConfig(
    filename=str(LOG_FILE),
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)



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

def log_info(msg):
    logging.info(msg)


def log_error(msg):
    logging.error(msg)


def parse_extension_patterns(raw_patterns: str) -> list[re.Pattern]:
    """Parse space/comma/semicolon-separated wildcard patterns into compiled regexes."""
    tokens = [t.strip() for t in re.split(r"[\s,;]+", raw_patterns) if t.strip()]
    patterns: list[re.Pattern] = []
    for token in tokens:
        if token.startswith("."):
            glob_pat = f"*{token}"
        elif "." not in token and "*" not in token and "?" not in token:
            glob_pat = f"*.{token}"
        else:
            glob_pat = token

        regex_parts = ["^"]
        for ch in glob_pat:
            if ch == "*":
                regex_parts.append(".*")
            elif ch == "?":
                regex_parts.append(".?")
            else:
                regex_parts.append(re.escape(ch))
        regex_parts.append("$")
        patterns.append(re.compile("".join(regex_parts), re.IGNORECASE))
    return patterns


def find_target_files(
    directory: Path,
    include_subdirs: bool = True,
    extension_patterns: str = DEFAULT_EXTENSIONS,
) -> list[Path]:
    """Return sorted list of files matching any of the wildcard extension patterns."""
    patterns = parse_extension_patterns(extension_patterns)
    if not patterns:
        return []
    iterator = directory.rglob("*") if include_subdirs else directory.glob("*")
    files = [
        p for p in iterator
        if p.is_file() and any(pat.match(p.name) for pat in patterns)
    ]
    return sorted(files)


def read_text_with_encoding(file_path: Path) -> tuple[str, str]:
    """Read file content trying common encodings, returning (content, encoding)."""
    raw = file_path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        try:
            return raw.decode("utf-8-sig"), "utf-8-sig"
        except UnicodeDecodeError:
            pass
    for enc in ENCODINGS:
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace"), "latin-1"


def replace_in_directory(
    directory: Path,
    search_text: str,
    replace_text: str,
    include_subdirs: bool = True,
    case_sensitive: bool = True,
    extension_patterns: str = DEFAULT_EXTENSIONS,
    progress_callback: Callable[[int, int, Path], None] | None = None,
) -> dict:
    """Replace search_text with replace_text in all matching files in directory."""
    files = find_target_files(
        directory,
        include_subdirs=include_subdirs,
        extension_patterns=extension_patterns,
    )
    total_files = len(files)
    modified_files = 0
    total_replacements = 0
    errors: list[tuple[Path, str]] = []

    if not case_sensitive:
        pattern = re.compile(re.escape(search_text), re.IGNORECASE)

    for index, file_path in enumerate(files, start=1):
        if progress_callback is not None:
            progress_callback(index, total_files, file_path)
        try:
            content, encoding = read_text_with_encoding(file_path)
            uses_crlf = "\r\n" in content and "\r\n" not in search_text and "\n" in search_text
            working_content = content.replace("\r\n", "\n") if uses_crlf else content
            working_replace = replace_text.replace("\r\n", "\n") if uses_crlf else replace_text

            if case_sensitive:
                count = working_content.count(search_text)
                if count > 0:
                    new_content = working_content.replace(search_text, working_replace)
            else:
                new_content, count = pattern.subn(lambda _: working_replace, working_content)

            if count > 0:
                if uses_crlf:
                    new_content = new_content.replace("\n", "\r\n")
                file_path.write_bytes(new_content.encode(encoding))
                modified_files += 1
                total_replacements += count
        except Exception as exc:
            errors.append((file_path, str(exc)))

    return {
        "scanned_files": len(files),
        "modified_files": modified_files,
        "total_replacements": total_replacements,
        "errors": errors,
    }


class ReplaceTextApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Reemplazar texto en archivos")
        self.root.geometry("820x720")
        self.root.minsize(640, 560)

        self.dir_var = tk.StringVar()
        self.ext_var = tk.StringVar(value=DEFAULT_EXTENSIONS)
        self.subdirs_var = tk.BooleanVar(value=True)
        self.case_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(value="Listo. Selecciona un directorio y escribe el texto.")

        self._build_ui()

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=14)
        main.pack(fill=tk.BOTH, expand=True)

        main.columnconfigure(0, weight=1)
        main.rowconfigure(6, weight=1)
        main.rowconfigure(8, weight=1)

        # --- Directorio ---
        dir_label = ttk.Label(main, text="Directorio:")
        dir_label.grid(row=0, column=0, sticky="w", pady=(0, 4))

        dir_frame = ttk.Frame(main)
        dir_frame.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        dir_frame.columnconfigure(0, weight=1)

        self.dir_entry = ttk.Entry(dir_frame, textvariable=self.dir_var)
        self.dir_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.browse_btn = ttk.Button(dir_frame, text="Examinar...", command=self._browse_directory)
        self.browse_btn.grid(row=0, column=1)

        # --- Extensiones / Patrones ---
        ttk.Label(
            main,
            text="Extensiones o patrones (comodines * y ?, separados por espacio o coma):",
        ).grid(row=2, column=0, sticky="w", pady=(0, 4))

        self.ext_entry = ttk.Entry(main, textvariable=self.ext_var)
        self.ext_entry.grid(row=3, column=0, sticky="ew", pady=(0, 8))

        # --- Opciones ---
        opts_frame = ttk.Frame(main)
        opts_frame.grid(row=4, column=0, sticky="w", pady=(0, 10))

        ttk.Checkbutton(
            opts_frame,
            text="Incluir subcarpetas",
            variable=self.subdirs_var,
        ).pack(side=tk.LEFT, padx=(0, 16))

        ttk.Checkbutton(
            opts_frame,
            text="Distinguir mayúsculas y minúsculas",
            variable=self.case_var,
        ).pack(side=tk.LEFT)

        # --- Textbox Buscar ---
        ttk.Label(main, text="Texto a buscar:").grid(row=5, column=0, sticky="w", pady=(0, 4))
        self.search_box = scrolledtext.ScrolledText(
            main,
            wrap=tk.WORD,
            height=10,
            font=("Consolas", 10),
            undo=True,
        )
        self.search_box.grid(row=6, column=0, sticky="nsew", pady=(0, 10))

        # --- Textbox Reemplazar ---
        ttk.Label(main, text="Reemplazar con:").grid(row=7, column=0, sticky="w", pady=(0, 4))
        self.replace_box = scrolledtext.ScrolledText(
            main,
            wrap=tk.WORD,
            height=10,
            font=("Consolas", 10),
            undo=True,
        )
        self.replace_box.grid(row=8, column=0, sticky="nsew", pady=(0, 12))

        # --- Botón Procesar y Estado ---
        bottom_frame = ttk.Frame(main)
        bottom_frame.grid(row=9, column=0, sticky="ew")
        bottom_frame.columnconfigure(0, weight=1)

        status_label = ttk.Label(bottom_frame, textvariable=self.status_var)
        status_label.grid(row=0, column=0, sticky="w", padx=(0, 12))

        self.process_btn = ttk.Button(
            bottom_frame,
            text="Procesar",
            command=self._on_process,
        )
        self.process_btn.grid(row=0, column=1, sticky="e")

    def _browse_directory(self) -> None:
        initial = self.dir_var.get().strip() or os.getcwd()
        selected = filedialog.askdirectory(
            title="Seleccionar directorio",
            initialdir=initial if os.path.isdir(initial) else os.getcwd(),
        )
        if selected:
            self.dir_var.set(selected)
            self.status_var.set(f"Directorio seleccionado: {selected}")

    def _set_busy(self, busy: bool) -> None:
        state = tk.DISABLED if busy else tk.NORMAL
        self.process_btn.config(state=state)
        self.browse_btn.config(state=state)
        self.dir_entry.config(state=state)
        self.ext_entry.config(state=state)

    def _on_process(self) -> None:
        dir_str = self.dir_var.get().strip()
        if not dir_str:
            messagebox.showwarning("Directorio requerido", "Por favor, selecciona un directorio.")
            return

        directory = Path(dir_str)
        if not directory.is_dir():
            messagebox.showerror("Directorio inválido", f"El directorio no existe:\n{directory}")
            return

        ext_patterns = self.ext_var.get().strip()
        if not parse_extension_patterns(ext_patterns):
            messagebox.showwarning(
                "Extensiones requeridas",
                "Escribe al menos una extensión o patrón (por ejemplo: .htm? .txt).",
            )
            return

        search_text = self.search_box.get("1.0", "end-1c")
        replace_text = self.replace_box.get("1.0", "end-1c")

        if not search_text:
            messagebox.showwarning("Texto vacío", "Escribe el texto que deseas buscar.")
            return

        self._set_busy(True)
        self.status_var.set("Procesando archivos...")
        log_info(
            f"Reemplazo iniciado en {directory}: buscar={search_text!r} "
            f"reemplazar={replace_text!r} subdirs={self.subdirs_var.get()} "
            f"case={self.case_var.get()} patrones={ext_patterns!r}"
        )

        worker = threading.Thread(
            target=self._run_worker,
            args=(
                directory,
                search_text,
                replace_text,
                self.subdirs_var.get(),
                self.case_var.get(),
                ext_patterns,
            ),
            daemon=True,
        )
        worker.start()

    def _run_worker(
        self,
        directory: Path,
        search_text: str,
        replace_text: str,
        include_subdirs: bool,
        case_sensitive: bool,
        extension_patterns: str,
    ) -> None:
        result = replace_in_directory(
            directory=directory,
            search_text=search_text,
            replace_text=replace_text,
            include_subdirs=include_subdirs,
            case_sensitive=case_sensitive,
            extension_patterns=extension_patterns,
            progress_callback=lambda cur, total, path: self.root.after(
                0, self._on_progress, cur, total, path
            ),
        )
        self.root.after(0, self._on_finished, result)

    def _on_progress(self, current: int, total: int, file_path: Path) -> None:
        self.status_var.set(f"Procesando archivo {current} / {total}: {file_path.name}")

    def _on_finished(self, result: dict) -> None:
        self._set_busy(False)
        scanned = result["scanned_files"]
        modified = result["modified_files"]
        total = result["total_replacements"]
        errors = result["errors"]

        summary = (
            f"Archivos analizados: {scanned}\n"
            f"Archivos modificados: {modified}\n"
            f"Reemplazos realizados: {total}"
        )
        if errors:
            summary += f"\nErrores: {len(errors)}"

        self.status_var.set(
            f"Completado: {modified}/{scanned} archivos modificados ({total} reemplazos)."
        )
        log_info(
            f"Reemplazo finalizado: {modified}/{scanned} archivos modificados, "
            f"{total} reemplazos, {len(errors)} errores"
        )
        for p, err in errors[:20]:
            log_error(f"Error en {p}: {err}")

        if errors:
            first_errors = "\n".join(f"- {p.name}: {err}" for p, err in errors[:5])
            messagebox.showwarning(
                "Proceso completado con errores",
                f"{summary}\n\nPrimeros errores:\n{first_errors}",
            )
        else:
            messagebox.showinfo("Proceso completado", summary)


def main() -> None:
    root = _TkinterDnD.Tk() if _TkinterDnD else tk.Tk()
    app = ReplaceTextApp(root)
    attach_text_context_menu(root)

    def _on_dir_drop(event, path):
        if event.widget is app.dir_entry or os.path.isdir(path):
            app.dir_var.set(path)

    enable_file_dnd(root, _on_dir_drop)
    root.mainloop()


if __name__ == "__main__":
    main()
