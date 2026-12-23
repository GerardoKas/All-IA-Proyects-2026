"""
GUI para leer archivos .doc (formato binario antiguo de Microsoft Word).

Uso:
    python gui_doc.py

Requiere Microsoft Word o LibreOffice instalado (ver leer_doc.py).
"""

import logging
import os
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from tkinterdnd2 import DND_FILES, TkinterDnD

from leer_doc import extraer_texto

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "gui_doc.log"),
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

def texto_a_markdown(ruta, texto):
    """Convierte texto plano extraido de un .doc a Markdown basico."""
    nombre = os.path.splitext(os.path.basename(ruta))[0]
    lineas = [f"# {nombre}", ""]
    for parrafo in re.split(r"\n\s*\n", texto.strip()):
        parrafo = parrafo.strip()
        if not parrafo:
            continue
        ls = parrafo.split("\n")
        # Una sola linea corta en mayusculas o terminada en ':' -> subtitulo
        if (len(ls) == 1 and len(ls[0]) < 80
                and (ls[0].rstrip().endswith(":") or ls[0].isupper())):
            lineas += [f"## {ls[0].rstrip(':')}", ""]
        else:
            ls_limpias = [x.strip() for x in ls if x.strip()]
            if any(re.match(r"^([-*+]|\d+[.)])\s", x) for x in ls_limpias):
                # Bloque con listas: cada linea es una entrada markdown
                lineas.extend(ls_limpias)
            else:
                # Unir saltos de linea simples (markdown los trata como espacio)
                lineas.append(" ".join(ls_limpias))
            lineas.append("")
    return "\n".join(lineas)


class App(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title("Lector de archivos .doc")
        self.geometry("800x600")
        self.minsize(500, 400)

        self._build_ui()

    def _build_ui(self):
        # --- Barra superior ---
        top = ttk.Frame(self, padding=8)
        top.pack(fill=tk.X)

        self.btn_abrir = ttk.Button(top, text="Abrir .doc...", command=self.abrir_archivo)
        self.btn_abrir.pack(side=tk.LEFT)

        self.lbl_archivo = ttk.Label(top, text="Ningún archivo seleccionado", foreground="#666")
        self.lbl_archivo.pack(side=tk.LEFT, padx=10)

        self.btn_guardar = ttk.Button(top, text="Guardar como .txt...", command=self.guardar_txt, state=tk.DISABLED)
        self.btn_guardar.pack(side=tk.RIGHT)

        self.btn_md = ttk.Button(top, text="Guardar .md...", command=self.guardar_md, state=tk.DISABLED)
        self.btn_md.pack(side=tk.RIGHT, padx=(0, 6))

        self.btn_vista = ttk.Button(top, text="Ver texto original", command=self.alternar_vista, state=tk.DISABLED)
        self.btn_vista.pack(side=tk.RIGHT, padx=(0, 6))

        # --- Barra de estado ---
        self.var_estado = tk.StringVar(value="Listo")
        status = ttk.Label(self, textvariable=self.var_estado, anchor=tk.W, relief=tk.SUNKEN, padding=4)
        status.pack(fill=tk.X, side=tk.BOTTOM)

        # --- Área de texto ---
        frame_txt = ttk.Frame(self, padding=(8, 0, 8, 8))
        frame_txt.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(frame_txt)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.txt = tk.Text(
            frame_txt,
            wrap=tk.WORD,
            yscrollcommand=scrollbar.set,
            font=("Consolas", 10),
            undo=True,
        )
        self.txt.tag_configure("h1", font=("Segoe UI", 16, "bold"), spacing3=6)
        self.txt.tag_configure("h2", font=("Segoe UI", 13, "bold"), spacing1=6, spacing3=3)
        self.txt.tag_configure("h3", font=("Segoe UI", 11, "bold"), spacing1=4, spacing3=2)
        self.txt.tag_configure("bold", font=("Consolas", 10, "bold"))
        self.txt.tag_configure("italic", font=("Consolas", 10, "italic"))
        self.txt.tag_configure("code", font=("Consolas", 9), background="#2b2b2b",
                               foreground="#d4d4d4")
        self.txt.tag_configure("quote", foreground="#808080")
        self.txt.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.txt.yview)

        # Placeholder inicial
        self.txt.insert(tk.END, "Selecciona un archivo .doc para ver su contenido.\n\nTambién puedes arrastrar y soltar un .doc en esta ventana.")
        self.txt.config(state=tk.DISABLED)

        # Arrastrar y soltar: funciona sobre toda la ventana
        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<Drop>>", self._on_drop)
        attach_text_context_menu(self)

    def _on_drop(self, event):
        # tkinterdnd2 devuelve las rutas separadas por espacios;
        # se usan llaves {} para rutas con espacios.
        rutas = self.tk.splitlist(event.data)
        ruta = next((r for r in rutas if r.lower().endswith(".doc")), rutas[0] if rutas else None)
        if ruta:
            self.abrir_archivo(ruta)

    def abrir_archivo(self, ruta=None):
        if ruta is None:
            ruta = filedialog.askopenfilename(
                title="Selecciona un archivo .doc",
                filetypes=[("Documentos Word", "*.doc"), ("Todos los archivos", "*.*")],
            )
        if not ruta or not os.path.isfile(ruta):
            return
        self.cargar(ruta)

    def cargar(self, ruta):
        self.lbl_archivo.config(text=os.path.basename(ruta))
        self.btn_abrir.config(state=tk.DISABLED)
        self.btn_guardar.config(state=tk.DISABLED)
        self.var_estado.set("Extrayendo texto...")
        self._set_texto("", editable=False)
        self.update_idletasks()
        logging.info("Extraccion iniciada: %s", ruta)

        # La extracción puede tardar (Word/LibreOffice); se hace en un hilo
        # para no congelar la interfaz.
        threading.Thread(target=self._worker_extraer, args=(ruta,), daemon=True).start()

    def _worker_extraer(self, ruta):
        try:
            texto = extraer_texto(ruta)
        except Exception as e:
            logging.error("Error extrayendo texto de %s: %s", ruta, e)
            self.after(0, self._mostrar_error, str(e))
            return
        logging.info("Extraccion finalizada: %s (%s caracteres)", ruta, len(texto))
        self.after(0, self._texto_listo, ruta, texto)

    def _texto_listo(self, ruta, texto):
        self._ruta_actual = ruta
        self._texto_original = texto
        self._md = texto_a_markdown(ruta, texto)
        self._vista_md = True
        self._render_md(self._md)
        self.btn_abrir.config(state=tk.NORMAL)
        self.btn_guardar.config(state=tk.NORMAL)
        self.btn_md.config(state=tk.NORMAL)
        self.btn_vista.config(state=tk.NORMAL)
        self.btn_vista.config(text="Ver texto original")
        self.var_estado.set(
            f"Listo — {os.path.basename(ruta)} ({len(texto)} caracteres, vista Markdown)"
        )
        logging.info("Markdown generado: %s (%s caracteres)", ruta, len(self._md))

    # ---------- Vista previa Markdown ----------

    _RE_INLINE = re.compile(r"(\*\*.+?\*\*|\*[^*\n]+?\*|`[^`\n]+?`)")

    def _insert_inline(self, texto, base_tags=()):
        """Inserta texto aplicando **negrita**, *cursiva* y `codigo`."""
        pos = 0
        for m in self._RE_INLINE.finditer(texto):
            if m.start() > pos:
                self.txt.insert(tk.END, texto[pos:m.start()], base_tags)
            tok = m.group(0)
            if tok.startswith("**"):
                self.txt.insert(tk.END, tok[2:-2], base_tags + ("bold",))
            elif tok.startswith("`"):
                self.txt.insert(tk.END, tok[1:-1], base_tags + ("code",))
            else:
                self.txt.insert(tk.END, tok[1:-1], base_tags + ("italic",))
            pos = m.end()
        if pos < len(texto):
            self.txt.insert(tk.END, texto[pos:], base_tags)

    def _render_md(self, md):
        """Renderiza Markdown basico en el widget de texto."""
        self._set_texto("", editable=False)
        self.txt.config(state=tk.NORMAL)
        self.txt.delete("1.0", tk.END)
        en_codigo = False
        for linea in md.splitlines():
            if linea.strip().startswith("```"):
                en_codigo = not en_codigo
                continue
            if en_codigo:
                self.txt.insert(tk.END, linea + "\n", "code")
                continue
            s = linea.strip()
            if not s:
                self.txt.insert(tk.END, "\n")
                continue
            m = re.match(r"^(#{1,6})\s+(.*)", s)
            if m:
                nivel = min(len(m.group(1)), 3)
                self.txt.insert(tk.END, m.group(2) + "\n", f"h{nivel}")
                continue
            if s.startswith(">"):
                self._insert_inline(s.lstrip("> ").strip(), ("quote",))
                self.txt.insert(tk.END, "\n")
                continue
            m = re.match(r"^([-*+]|\d+[.)])\s+(.*)", s)
            if m:
                marca = "• " if not m.group(1)[0].isdigit() else m.group(1) + " "
                self.txt.insert(tk.END, "    " + marca)
                self._insert_inline(m.group(2))
                self.txt.insert(tk.END, "\n")
                continue
            self._insert_inline(s)
            self.txt.insert(tk.END, "\n")
        self.txt.config(state=tk.DISABLED)

    def alternar_vista(self):
        if not hasattr(self, "_md"):
            return
        self._vista_md = not self._vista_md
        if self._vista_md:
            self._render_md(self._md)
            self.btn_vista.config(text="Ver texto original")
            self.var_estado.set(
                f"Vista Markdown — {os.path.basename(self._ruta_actual)}"
            )
        else:
            self._set_texto(self._texto_original, editable=True)
            self.btn_vista.config(text="Ver vista Markdown")
            self.var_estado.set(
                f"Vista texto — {os.path.basename(self._ruta_actual)}"
            )

    def _mostrar_error(self, mensaje):
        self.btn_abrir.config(state=tk.NORMAL)
        self.var_estado.set("Error al extraer el texto")
        self._set_texto(f"Error:\n{mensaje}", editable=False)

    def guardar_txt(self):
        if not hasattr(self, "_ruta_actual"):
            return
        destino = filedialog.asksaveasfilename(
            title="Guardar como",
            defaultextension=".txt",
            initialfile=os.path.splitext(os.path.basename(self._ruta_actual))[0] + ".txt",
            filetypes=[("Texto", "*.txt")],
        )
        if not destino:
            return
        try:
            contenido = getattr(self, "_texto_original", None)
            if contenido is None:
                contenido = self.txt.get("1.0", tk.END)
            with open(destino, "w", encoding="utf-8") as f:
                f.write(contenido)
            self.var_estado.set(f"Guardado en: {destino}")
        except OSError as e:
            messagebox.showerror("Error", f"No se pudo guardar:\n{e}")

    def guardar_md(self):
        if not hasattr(self, "_md"):
            return
        destino = filedialog.asksaveasfilename(
            title="Guardar Markdown",
            defaultextension=".md",
            initialfile=os.path.splitext(os.path.basename(self._ruta_actual))[0] + ".md",
            filetypes=[("Markdown", "*.md"), ("Todos los archivos", "*.*")],
        )
        if not destino:
            return
        try:
            with open(destino, "w", encoding="utf-8") as f:
                f.write(self._md)
            self.var_estado.set(f"Markdown guardado en: {destino}")
            logging.info("Markdown guardado: %s", destino)
        except OSError as e:
            messagebox.showerror("Error", f"No se pudo guardar:\n{e}")
            logging.error("Error guardando markdown %s: %s", destino, e)

    def _set_texto(self, contenido, editable):
        self.txt.config(state=tk.NORMAL)
        self.txt.delete("1.0", tk.END)
        self.txt.insert(tk.END, contenido)
        state = tk.NORMAL if editable else tk.DISABLED
        self.txt.config(state=state)


if __name__ == "__main__":
    App().mainloop()
