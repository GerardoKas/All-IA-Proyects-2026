"""Lector-visor de archivos JSON.

Aplicación de escritorio (Tkinter) que permite:
- Abrir archivos .json
- Visualizar la estructura en un árbol expandible
- Ver el JSON formateado con colores de sintaxis
- Buscar texto dentro del JSON
- Detectar y mostrar errores de sintaxis
"""

import json
import logging
import os
import re
import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path

APP_DIR = Path(os.environ.get("APP_DIR", Path(__file__).resolve().parent))
logging.basicConfig(
    filename=str(APP_DIR / "json_viewer.log"),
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

try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
except ImportError:
    TkinterDnD = None
    DND_FILES = None


class JsonViewer(TkinterDnD.Tk if TkinterDnD else tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Visor de Archivos JSON")
        self.geometry("950x620")
        self.minsize(700, 450)

        self.current_path: Path | None = None
        self.data = None
        self.tree_items: dict[str, str] = {}  # iid -> json path
        self.dark_var = tk.BooleanVar(value=False)
        self.font_size = 9

        self._build_menu()
        self._build_ui()
        self._apply_theme()
        self._apply_font_size()

        # Cargar el archivo pasado como parámetro (si existe)
        if len(sys.argv) > 1:
            self._load_path(Path(sys.argv[1]))

        self._enable_drag_and_drop()
        attach_text_context_menu(self)

    def _enable_drag_and_drop(self):
        if not TkinterDnD:
            return
        self._register_dnd(self)

    def _register_dnd(self, widget):
        try:
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", self._on_drop)
        except tk.TclError:
            pass  # algunos widgets (p.ej. ttk.Frame) no aceptan DnD
        for child in widget.winfo_children():
            self._register_dnd(child)

    def _on_drop(self, event):
        raw = event.data.strip()
        # tkinterdnd2 devuelve rutas entre llaves si tienen espacios, o separadas por espacio
        paths = re.findall(r"\{([^{}]*)\}", raw)
        if not paths:
            paths = raw.split()
        for p in paths:
            path = Path(p.strip("{}"))
            if path.suffix.lower() == ".json" and path.exists():
                self._load_path(path)
                return
        if paths:
            messagebox.showwarning("Archivo no válido",
                                   "El archivo arrastrado no es un .json válido.")

    def _load_path(self, path: Path):
        logging.info("Cargando JSON: %s", path)
        self.status_var.set(f"Cargando {path.name}...")
        try:
            raw = path.read_text(encoding="utf-8-sig")
        except OSError as exc:
            self.status_var.set("Error al leer el archivo")
            messagebox.showerror("Error de lectura", f"No se pudo leer el archivo:\n{exc}")
            logging.error("Error leyendo %s: %s", path, exc)
            return

        try:
            self.data = json.loads(self._strip_comments(raw))
        except json.JSONDecodeError as exc:
            self.data = None
            self.current_path = path
            self.path_label.config(text=f"{path}  (JSON inválido: línea {exc.lineno}, col {exc.colno})")
            self._render_invalid(raw, exc)
            self.status_var.set(f"JSON inválido: {path.name} (línea {exc.lineno})")
            logging.warning("JSON invalido en %s: linea %s col %s", path, exc.lineno, exc.colno)
            return

        self.current_path = path
        self.path_label.config(text=str(path))
        self._render_tree()
        self._render_text(raw)
        self.status_var.set(f"Listo — {path.name} cargado")
        logging.info("JSON cargado correctamente: %s", path)

    # ------------------------------------------------------------------ UI

    def _build_menu(self):
        menubar = tk.Menu(self)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Abrir archivo JSON...", accelerator="Ctrl+O",
                              command=self.open_file)
        file_menu.add_command(label="Guardar", accelerator="Ctrl+S", command=self.save_file)
        file_menu.add_command(label="Guardar como...", command=self.save_file_as)
        file_menu.add_command(label="Recargar desde disco", accelerator="F5",
                              command=self.reload_file)
        file_menu.add_separator()
        file_menu.add_command(label="Salir", command=self.destroy)
        menubar.add_cascade(label="Archivo", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(label="Deshacer", accelerator="Ctrl+Z",
                              command=self._edit_undo)
        edit_menu.add_command(label="Rehacer", accelerator="Ctrl+Y",
                              command=self._edit_redo)
        edit_menu.add_separator()
        edit_menu.add_command(label="Expandir todo", command=lambda: self._expand_all(True))
        edit_menu.add_command(label="Colapsar todo", command=lambda: self._expand_all(False))
        edit_menu.add_separator()
        edit_menu.add_command(label="Copiar JSON formateado", command=self.copy_json)
        edit_menu.add_separator()
        edit_menu.add_command(label="Comentar / descomentar líneas", accelerator="Ctrl+/",
                              command=self._toggle_comment)
        menubar.add_cascade(label="Edición", menu=edit_menu)

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_checkbutton(label="Modo oscuro", variable=self.dark_var,
                                  command=self._apply_theme)
        view_menu.add_separator()
        view_menu.add_command(label="Aumentar fuente", accelerator="Ctrl++",
                              command=self._zoom_in)
        view_menu.add_command(label="Reducer fuente", accelerator="Ctrl+-",
                              command=self._zoom_out)
        view_menu.add_command(label="Restablecer fuente", accelerator="Ctrl+0",
                              command=self._zoom_reset)
        menubar.add_cascade(label="Ver", menu=view_menu)

        self.bind("<Control-o>", lambda e: self.open_file())
        self.bind("<Control-s>", lambda e: self.save_file())
        self.bind("<F5>", lambda e: self.reload_file())
        self.bind("<Control-plus>", lambda e: self._zoom_in())
        self.bind("<Control-equal>", lambda e: self._zoom_in())
        self.bind("<Control-Shift-equal>", lambda e: self._zoom_in())
        self.bind("<Control-minus>", lambda e: self._zoom_out())
        self.bind("<Control-0>", lambda e: self._zoom_reset())
        self.bind("<Control-slash>", lambda e: self._toggle_comment())
        self.config(menu=menubar)

    def _build_ui(self):
        # --- Barra de herramientas ---
        toolbar = ttk.Frame(self, padding=(6, 4))
        toolbar.pack(fill="x")

        self.path_label = ttk.Label(toolbar, text="Sin archivo abierto")
        self.path_label.pack(side="left", padx=(10, 0))

        # --- Buscador ---
        ttk.Label(toolbar, text="Buscar:").pack(side="right", padx=(0, 3))
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(toolbar, textvariable=self.search_var, width=20)
        search_entry.pack(side="right")
        self.search_var.trace_add("write", lambda *_: self._highlight_search())

        # Barra de estado (siempre visible)
        self.status_var = tk.StringVar(value="Listo")
        ttk.Label(self, textvariable=self.status_var, anchor="w",
                  relief="sunken", padding=(6, 3)).pack(side="bottom", fill="x")

        # --- Panel principal con pestañas ---
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=4, pady=(0, 4))

        # Pestaña: Árbol
        tree_frame = ttk.Frame(notebook)
        notebook.add(tree_frame, text=" Estructura ")

        tree_scroll = ttk.Scrollbar(tree_frame)
        tree_scroll.pack(side="right", fill="y")

        self.tree = ttk.Treeview(tree_frame, columns=("type", "value"),
                                 show="tree headings",
                                 selectmode="browse")
        self.tree.heading("#0", text="Clave / Índice")
        self.tree.heading("type", text="Tipo")
        self.tree.heading("value", text="Valor (vista previa)")
        self.tree.column("#0", width=220, anchor="w")
        self.tree.column("type", width=75, anchor="center")
        self.tree.column("value", width=340, anchor="w")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", self._on_tree_double_click)

        # Pestaña: Texto formateado
        text_frame = ttk.Frame(notebook)
        notebook.add(text_frame, text=" JSON formateado ")

        text_scroll = ttk.Scrollbar(text_frame)
        text_scroll.pack(side="right", fill="y")

        self.text_font = tkfont.Font(family="Consolas", size=self.font_size)
        self.text = tk.Text(text_frame, wrap="none", font=self.text_font,
                            yscrollcommand=text_scroll.set, undo=True)
        self.text.pack(fill="both", expand=True)
        text_scroll.config(command=self.text.yview)

        # Colores de sintaxis (se aplican en _apply_theme según el modo)
        self.text.tag_configure("search_hit", background="#FFD700", foreground="#000000")

        # Deshacer / rehacer
        self.text.bind("<Control-z>", lambda e: self._edit_undo())
        self.text.bind("<Control-y>", lambda e: self._edit_redo())
        self.text.bind("<Control-Shift-z>", lambda e: self._edit_redo())

    # ------------------------------------------------------------ Temas

    # Colores de sintaxis por tema
    SYNTAX_LIGHT = {
        "key": "#0000CC", "string": "#A31515", "number": "#098658",
        "bool": "#0000CC", "null": "#0000CC",
    }
    SYNTAX_DARK = {
        "key": "#569CD6", "string": "#CE9178", "number": "#B5CEA8",
        "bool": "#569CD6", "null": "#569CD6",
    }

    def _apply_syntax_colors(self, dark: bool):
        colors = self.SYNTAX_DARK if dark else self.SYNTAX_LIGHT
        for tag, color in colors.items():
            kwargs = {"foreground": color}
            if tag == "null":
                kwargs["overstrike"] = 1
            self.text.tag_configure(tag, **kwargs)

    def _apply_theme(self):
        dark = self.dark_var.get()
        style = ttk.Style(self)

        if dark:
            # Paleta estilo Windows 11 modo oscuro
            WIN_BG = "#202020"        # fondo de ventana
            WIN_PANEL = "#2D2D2D"     # paneles / controles secundarios
            WIN_STROKE = "#383838"    # bordes
            WIN_TEXT = "#FFFFFF"
            WIN_TEXT_DIM = "#CCCCCC"
            WIN_SELECTION = "#4A4A4A"
            WIN_HOVER = "#383838"

            if "clam" in style.theme_names():
                style.theme_use("clam")
            else:
                style.theme_use("default")
            style.configure("TFrame", background=WIN_BG)
            style.configure("TNotebook", background=WIN_BG, padding=2)
            style.configure("TNotebook.Tab", background=WIN_PANEL,
                            foreground=WIN_TEXT_DIM, padding=(10, 3))
            style.map("TNotebook.Tab",
                      background=[("selected", WIN_BG), ("active", WIN_HOVER)])
            style.configure("TButton", background=WIN_PANEL, foreground=WIN_TEXT,
                            padding=(8, 3), borderwidth=1)
            style.map("TButton",
                      background=[("active", WIN_HOVER), ("pressed", WIN_SELECTION)])
            style.configure("Treeview", background=WIN_BG, fieldbackground=WIN_BG,
                            foreground=WIN_TEXT, rowheight=self._tree_rowheight())
            style.map("Treeview",
                      background=[("selected", WIN_SELECTION)],
                      foreground=[("selected", WIN_TEXT)])
            style.configure("Treeview.Heading", background=WIN_PANEL,
                            foreground=WIN_TEXT)
            style.configure("TEntry", fieldbackground=WIN_PANEL, foreground=WIN_TEXT)
            style.configure("Vertical.TScrollbar", background=WIN_PANEL,
                            troughcolor=WIN_BG, bordercolor=WIN_BG,
                            arrowcolor=WIN_TEXT, darkcolor=WIN_PANEL,
                            lightcolor=WIN_PANEL)

            # Indicador de expandir/contraer con estilo nativo de Windows.
            # Se redefine el elemento conservando su nombre para que el
            # clic simple siga alternando expandir/contraer.
            for src_theme in ("vista", "xpnative"):
                try:
                    style.element_create("Treeitem.indicator", "from",
                                         src_theme, "Treeitem.indicator")
                    break
                except tk.TclError:
                    continue

            bg, fg = "#1B1B1B", "#FFFFFF"
        else:
            for theme in ("vista", "xpnative", "clam", "default"):
                if theme in style.theme_names():
                    style.theme_use(theme)
                    break
            style.configure("Treeview", rowheight=self._tree_rowheight())
            style.configure("TNotebook", padding=2)
            style.configure("TNotebook.Tab", padding=(8, 2))
            style.configure("TButton", padding=(6, 2))
            bg, fg = "#FFFFFF", "#000000"

        self.text.config(background=bg, foreground=fg,
                         insertbackground="#D4D4D4" if dark else "#000000")
        self.configure(background="#202020" if dark else "#F0F0F0")
        self._apply_syntax_colors(dark)

    # ------------------------------------------------------------- Zoom

    FONT_MIN, FONT_MAX, FONT_DEFAULT = 6, 40, 9

    def _zoom_in(self):
        if self.font_size < self.FONT_MAX:
            self.font_size += 1
            self._apply_font_size()

    def _zoom_out(self):
        if self.font_size > self.FONT_MIN:
            self.font_size -= 1
            self._apply_font_size()

    def _zoom_reset(self):
        self.font_size = self.FONT_DEFAULT
        self._apply_font_size()

    def _tree_rowheight(self):
        return tkfont.Font(family="Segoe UI", size=self.font_size).metrics("linespace") + 6

    def _apply_font_size(self):
        self.text_font.configure(size=self.font_size)
        style = ttk.Style(self)
        style.configure("Treeview", font=("Segoe UI", self.font_size),
                        rowheight=self._tree_rowheight())
        style.configure("Treeview.Heading", font=("Segoe UI", self.font_size))

    # --------------------------------------------------------- Carga data

    def open_file(self):
        path_str = filedialog.askopenfilename(
            title="Seleccionar archivo JSON",
            filetypes=[("Archivos JSON", "*.json"), ("Todos los archivos", "*.*")],
        )
        if not path_str:
            return

        if path_str:
            self._load_path(Path(path_str))

    # ------------------------------------------------------- Render árbol

    def _render_tree(self):
        self.tree.delete(*self.tree.get_children())
        self.tree_items.clear()
        self._insert_node("$", "$", "(raíz)", self.data, parent="")
        self.tree.item("$", open=True)

    def _insert_node(self, iid, path, label, value, parent=""):
        vtype = self._json_type(value)
        preview = ""

        if isinstance(value, dict):
            preview = f"{{...}} {len(value)} claves"
        elif isinstance(value, list):
            preview = f"[...] {len(value)} elementos"
        elif value is None:
            preview = "null"
        elif isinstance(value, bool):
            preview = "true" if value else "false"
        else:
            s = repr(value)
            preview = s if len(s) <= 60 else s[:57] + "..."

        self.tree.insert(parent, "end", iid=iid, text=label,
                         values=(vtype, preview))
        self.tree_items[iid] = path

        if isinstance(value, dict):
            for i, (k, v) in enumerate(value.items()):
                child_path = f"{path}/{k}"
                self._insert_node(f"{iid}/{i}", child_path, str(k), v, parent=iid)
        elif isinstance(value, list):
            for i, v in enumerate(value):
                child_path = f"{path}[{i}]"
                self._insert_node(f"{iid}/{i}", child_path, f"[{i}]", v, parent=iid)

    @staticmethod
    def _json_type(value) -> str:
        if value is None:
            return "null"
        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, dict):
            return "object"
        if isinstance(value, list):
            return "array"
        if isinstance(value, (int, float)):
            return "number"
        return "string"

    def _expand_all(self, expand: bool):
        for iid in self.tree.get_children():
            self.tree.item(iid, open=expand)
        if expand:
            self._expand_recursive(self.tree.get_children(""))

    def _expand_recursive(self, children):
        for iid in children:
            self.tree.item(iid, open=True)
            self._expand_recursive(self.tree.get_children(iid))

    # ------------------------------------------------------ Render texto

    @staticmethod
    def _strip_comments(text: str) -> str:
        """Devuelve el texto sin comentarios // ni /* */, conservando las
        posiciones (los comentarios se sustituyen por espacios, manteniendo
        los saltos de línea) para que los números de línea sigan coincidiendo."""
        out = []
        i, n = 0, len(text)
        in_str = esc = False
        while i < n:
            c = text[i]
            if in_str:
                out.append(c)
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
                i += 1
            elif c == '"':
                in_str = True
                out.append(c)
                i += 1
            elif c == "/" and i + 1 < n and text[i + 1] == "/":
                j = text.find("\n", i)
                j = n if j == -1 else j
                out.append(" " * (j - i))
                i = j
            elif c == "/" and i + 1 < n and text[i + 1] == "*":
                j = text.find("*/", i + 2)
                j = n if j == -1 else j + 2
                out.append("".join("\n" if ch == "\n" else " " for ch in text[i:j]))
                i = j
            else:
                out.append(c)
                i += 1
        return "".join(out)

    def _toggle_comment(self):
        """Añade o quita el prefijo // en las líneas seleccionadas
        (o en la línea actual si no hay selección)."""
        try:
            first = int(self.text.index("sel.first").split(".")[0])
            last = int(self.text.index("sel.last").split(".")[0])
        except tk.TclError:
            first = last = int(self.text.index("insert").split(".")[0])

        self.text.edit_separator()
        for ln in range(first, last + 1):
            line_text = self.text.get(f"{ln}.0", f"{ln}.end")
            stripped = line_text.lstrip()
            if not stripped:
                continue
            indent = line_text[:len(line_text) - len(stripped)]
            if stripped.startswith("//"):
                rest = stripped[2:]
                if rest.startswith(" "):
                    rest = rest[1:]
                new_line = indent + rest
            else:
                new_line = indent + "// " + stripped
            self.text.delete(f"{ln}.0", f"{ln}.end")
            self.text.insert(f"{ln}.0", new_line)
        self.text.edit_separator()

    def _render_text(self, raw: str):
        stripped = self._strip_comments(raw)
        try:
            data = json.loads(stripped)
            # Si hay comentarios se muestra el texto original para conservarlos;
            # si no, se muestra el JSON formateado.
            formatted = raw if stripped != raw else json.dumps(
                data, indent=2, ensure_ascii=False)
        except (json.JSONDecodeError, TypeError):
            formatted = raw

        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", formatted + "\n")
        self.text.edit_reset()
        self._highlight_json(formatted)
        self._highlight_search()

    def _highlight_json(self, text: str):
        self.text.tag_remove("key", "1.0", "end")
        self.text.tag_remove("string", "1.0", "end")
        self.text.tag_remove("number", "1.0", "end")
        self.text.tag_remove("bool", "1.0", "end")
        self.text.tag_remove("null", "1.0", "end")

        for i, line in enumerate(text.splitlines(), start=1):
            # Clave: "algo":
            key_match = re.match(r'^(\s*)"((?:[^"\\]|\\.)*)"(\s*:)', line)
            if key_match:
                start = key_match.start(2) - 1
                end = key_match.end(2) + 1
                self.text.tag_add("key", f"{i}.{start}", f"{i}.{end}")
                rest = line[key_match.end():]
            else:
                rest = line

            for m in re.finditer(r'"(?:[^"\\]|\\.)*"|\b(?:true|false)\b|\bnull\b|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?', rest):
                token = m.group()
                start = m.start() + (len(line) - len(rest))
                end = m.end() + (len(line) - len(rest))
                tag = ("string" if token.startswith('"')
                       else "bool" if token in ("true", "false")
                       else "null" if token == "null"
                       else "number")
                self.text.tag_add(tag, f"{i}.{start}", f"{i}.{end}")

    def _render_invalid(self, raw: str, exc: json.JSONDecodeError):
        self.tree.delete(*self.tree.get_children())
        self.tree_items.clear()
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        lines = raw.splitlines()
        for i, line in enumerate(lines, start=1):
            self.text.insert("end", line + "\n")
            if i == exc.lineno:
                self.text.tag_add("search_hit", f"{i}.0", f"{i}.end")
        self.text.edit_reset()

    # ------------------------------------------------- Edición en el árbol

    def _resolve(self, path: str):
        """Devuelve (contenedor, clave) para la ruta JSON tipo '$/a/b[0]'."""
        tokens = []
        pos = 1  # saltar '$'
        while pos < len(path):
            if path[pos] == "/":
                j = pos + 1
                while j < len(path) and path[j] not in "/[":
                    j += 1
                tokens.append(path[pos + 1:j])
                pos = j
            elif path[pos] == "[":
                j = path.index("]", pos)
                tokens.append(int(path[pos + 1:j]))
                pos = j + 1
            else:
                pos += 1
        node = self.data
        for t in tokens[:-1]:
            node = node[t]
        return node, tokens[-1]

    def _get_value(self, path: str):
        node, key = self._resolve(path)
        return node[key]

    def _on_tree_double_click(self, event):
        iid = self.tree.identify_row(event.y)
        if not iid or iid == "$" or iid not in self.tree_items:
            return
        path = self.tree_items[iid]
        if self.data is None:
            return
        try:
            value = self._get_value(path)
        except (KeyError, IndexError, TypeError):
            return
        # Solo valores escalares (no objetos ni arrays)
        if isinstance(value, (dict, list)):
            return
        self._edit_value(iid, path, value)

    def _edit_value(self, iid, path, value):
        label = self.tree.item(iid, "text")
        if isinstance(value, bool):
            initial = "true" if value else "false"
            hint = "true / false"
        elif value is None:
            initial = ""
            hint = "null (o un literal JSON)"
        else:
            initial = str(value)
            hint = ""

        new_text = simpledialog.askstring(
            "Editar valor", f"{label} ({self._json_type(value)}):\n{hint}",
            initialvalue=initial, parent=self)
        if new_text is None:
            return

        new_value = self._parse_value(new_text, value)
        if new_value is _INVALID:
            return

        try:
            container, key = self._resolve(path)
            container[key] = new_value
        except (KeyError, IndexError, TypeError):
            return

        self._render_tree()
        formatted = json.dumps(self.data, indent=2, ensure_ascii=False)
        self._render_text(formatted)

    _INVALID = object()

    @classmethod
    def _parse_value(cls, text, old_value):
        """Convierte el texto del diálogo al tipo del valor original."""
        if isinstance(old_value, bool):
            t = text.strip().lower()
            if t in ("true", "1", "si", "sí", "yes"):
                return True
            if t in ("false", "0", "no"):
                return False
            messagebox.showerror("Valor inválido", "Usa true o false.")
            return cls._INVALID
        if isinstance(old_value, (int, float)) and not isinstance(old_value, bool):
            t = text.strip()
            try:
                if "." in t or "e" in t.lower():
                    return float(t)
                return int(t)
            except ValueError:
                messagebox.showerror("Valor inválido", "Debe ser un número.")
                return cls._INVALID
        if old_value is None:
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return text  # texto libre se guarda como string
        return text  # string

    def _edit_undo(self):
        try:
            self.text.edit("undo")
        except tk.TclError:
            pass

    def _edit_redo(self):
        try:
            self.text.edit("redo")
        except tk.TclError:
            pass

    def copy_json(self):
        if self.data is None:
            return
        self.clipboard_clear()
        self.clipboard_append(json.dumps(self.data, indent=2, ensure_ascii=False))

    def reload_file(self):
        if self.current_path is None:
            messagebox.showinfo("Sin archivo", "No hay ningún archivo abierto.")
            return
        self._load_path(self.current_path)

    def save_file(self):
        if self.current_path is None:
            self.save_file_as()
            return
        self._write_json(self.current_path)

    def save_file_as(self):
        path_str = filedialog.asksaveasfilename(
            title="Guardar JSON como",
            defaultextension=".json",
            filetypes=[("Archivos JSON", "*.json"), ("Todos los archivos", "*.*")],
        )
        if path_str:
            self._write_json(Path(path_str))

    def _write_json(self, path: Path):
        content = self.text.get("1.0", "end-1c")
        try:
            self.data = json.loads(self._strip_comments(content))
        except json.JSONDecodeError as exc:
            self.text.tag_remove("search_hit", "1.0", "end")
            self.text.tag_add("search_hit", f"{exc.lineno}.0", f"{exc.lineno}.end")
            self.text.see(f"{exc.lineno}.0")
            messagebox.showerror(
                "JSON inválido",
                f"No se puede guardar: error de sintaxis en la línea {exc.lineno}, "
                f"columna {exc.colno}.\n{exc.msg}")
            return

        try:
            self.status_var.set(f"Guardando {path.name}...")
            path.write_text(content if content.endswith("\n") else content + "\n",
                            encoding="utf-8")
        except OSError as exc:
            self.status_var.set("Error al guardar el archivo")
            messagebox.showerror("Error de escritura", f"No se pudo guardar el archivo:\n{exc}")
            return

        self.current_path = path
        self.path_label.config(text=str(path))
        self._render_tree()
        self._highlight_json(content)
        self.status_var.set(f"Listo — guardado {path.name}")

    def _highlight_search(self):
        self.text.tag_remove("search_hit", "1.0", "end")
        query = self.search_var.get().strip()
        if not query:
            return
        idx = "1.0"
        first = None
        count = 0
        while True:
            idx = self.text.search(query, idx, nocase=True, stopindex="end")
            if not idx:
                break
            line, col = map(int, idx.split("."))
            end_idx = f"{line}.{col + len(query)}"
            self.text.tag_add("search_hit", idx, end_idx)
            if first is None:
                first = idx
            idx = end_idx
            count += 1
            if count > 500:  # límite de seguridad
                break
        if first:
            self.text.see(first)


if __name__ == "__main__":
    app = JsonViewer()
    app.mainloop()
