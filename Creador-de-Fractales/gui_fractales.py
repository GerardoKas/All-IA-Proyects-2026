"""Interfaz grafica para el creador de fractales."""

import logging
import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "fractales_gui.log"),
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

import fractales
from PIL import Image, ImageTk

PREVIEW = 340
BUILTINS = list(fractales.CATALOGO.items())  # (clave, (nombre, formula_desc))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Creador de Fractales")
        self.geometry("760x720")

        self.personalizadas = {}  # etiqueta -> formula
        self.img_actual = None
        self.photo = None

        self._build_ui()

    def _build_ui(self):
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")

        ttk.Label(top, text="Fractal:").grid(row=0, column=0, sticky="w")
        self.combo = ttk.Combobox(top, state="readonly", width=58)
        self.combo.grid(row=0, column=1, columnspan=4, sticky="we", padx=6)
        self.combo.bind("<<ComboboxSelected>>", self.al_seleccionar)

        ttk.Label(top, text="Fórmula:").grid(row=1, column=0, sticky="nw", pady=4)
        self.txt_formula = tk.Text(top, height=4, width=60, wrap="word",
                                   font=("Consolas", 10))
        self.txt_formula.grid(row=1, column=1, columnspan=3, sticky="we", padx=6)

        ttk.Button(top, text="＋ Añadir fórmula",
                   command=self.anadir_formula).grid(row=1, column=4, sticky="ne")

        opts = ttk.Frame(top)
        opts.grid(row=2, column=1, columnspan=4, sticky="w", pady=6)

        self.var_julia = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts, text="Julia (c constante)",
                        variable=self.var_julia).pack(side="left")
        ttk.Label(opts, text="  cx:").pack(side="left")
        self.ent_cx = ttk.Entry(opts, width=8)
        self.ent_cx.insert(0, "-0.7")
        self.ent_cx.pack(side="left")
        ttk.Label(opts, text="  cy:").pack(side="left")
        self.ent_cy = ttk.Entry(opts, width=8)
        self.ent_cy.insert(0, "0.27")
        self.ent_cy.pack(side="left")
        ttk.Label(opts, text="  Iteraciones:").pack(side="left", padx=(12, 0))
        self.ent_iter = ttk.Entry(opts, width=7)
        self.ent_iter.insert(0, "120")
        self.ent_iter.pack(side="left")

        btns = ttk.Frame(self, padding=(8, 0))
        btns.pack(fill="x")
        ttk.Button(btns, text="▶ Renderizar", command=self.renderizar).pack(side="left")
        ttk.Button(btns, text="💾 Guardar PNG", command=self.guardar).pack(side="left", padx=6)

        self.lbl_preview = ttk.Label(self, anchor="center")
        self.lbl_preview.pack(fill="both", expand=True, padx=8, pady=8)

        self.lbl_estado = ttk.Label(self, text="Selecciona un fractal y pulsa Renderizar",
                                    relief="sunken", anchor="w")
        self.lbl_estado.pack(fill="x", side="bottom")

        self.combo["values"] = [nombre for _, (nombre, _) in BUILTINS]
        self.combo.current(0)
        self.combo.event_generate("<<ComboboxSelected>>")

    # ---------- lógica ----------

    def _claves(self):
        """Devuelve {etiqueta_combo: clave_catalogo o 'personalizada'}."""
        return {nombre: clave for clave, (nombre, _) in BUILTINS}

    def al_seleccionar(self, _event=None):
        etiqueta = self.combo.get()
        mapa = self._claves()
        if etiqueta in mapa:
            clave = mapa[etiqueta]
            _nombre, desc = fractales.CATALOGO[clave]
            es_escape = clave in ("mandelbrot", "julia")
            self.var_julia.set(clave == "julia")
            texto = desc if not es_escape else "z*z + c"
        else:
            texto = self.personalizadas.get(etiqueta, "")
            es_escape = True
        self.txt_formula.delete("1.0", "end")
        self.txt_formula.insert("1.0", texto)

    def anadir_formula(self):
        f = self.txt_formula.get("1.0", "end-1c").strip()
        if "z" not in f:
            messagebox.showwarning("Fórmula inválida",
                                   "La fórmula debe contener la variable 'z'.\nEjemplo: z*z*z + c")
            return
        try:
            fractales.hacer_paso(f)  # valida que compile
        except Exception as e:
            messagebox.showerror("Error de sintaxis", str(e))
            return
        etiqueta = "Personalizada: " + (f if len(f) <= 45 else f[:42] + "...")
        # Evitar duplicados exactos
        for k, v in self.personalizadas.items():
            if v == f:
                etiqueta = k
                break
        self.personalizadas[etiqueta] = f
        valores = list(self.combo["values"]) + [etiqueta]
        self.combo["values"] = valores
        self.combo.set(etiqueta)
        self.lbl_estado.config(text=f"Fórmula añadida: {f}")

    def _params(self):
        try:
            it = max(10, int(self.ent_iter.get()))
            cx = float(self.ent_cx.get())
            cy = float(self.ent_cy.get())
        except ValueError:
            messagebox.showerror("Parámetros", "Iteraciones, cx y cy deben ser números.")
            return None
        return it, cx, cy

    def renderizar(self):
        p = self._params()
        if p is None:
            return
        it, cx, cy = p
        etiqueta = self.combo.get()
        mapa = self._claves()
        self.lbl_estado.config(text="Renderizando...")
        self.update_idletasks()
        logging.info("Renderizado iniciado: %s (iter=%s)", etiqueta, it)

        if etiqueta in mapa and mapa[etiqueta] in ("helecho", "sierpinski", "koch"):
            clave = mapa[etiqueta]
            kw = {"helecho": {"n": 120000}, "sierpinski": {"prof": 6}, "koch": {"prof": 4}}[clave]
            trabajo = lambda: fractales.render_catalogo(clave, size=PREVIEW, **kw)
        else:
            formula = self.txt_formula.get("1.0", "end-1c").strip()
            modo = "julia" if self.var_julia.get() else "mandelbrot"
            trabajo = lambda: fractales.imagen_escape(
                formula, size=PREVIEW, max_iter=it, modo=modo, cx=cx, cy=cy)

        threading.Thread(target=self._worker, args=(trabajo,), daemon=True).start()

    def _worker(self, trabajo):
        try:
            img = trabajo()
            logging.info("Renderizado finalizado: %sx%s", img.width, img.height)
            self.after(0, lambda: self._mostrar(img))
        except Exception as e:
            logging.error("Error renderizando: %s", e)
            self.after(0, lambda: self._error(e))

    def _mostrar(self, img):
        self.img_actual = img
        thumb = img.copy()
        thumb.thumbnail((PREVIEW, PREVIEW))
        self.photo = ImageTk.PhotoImage(thumb)
        self.lbl_preview.config(image=self.photo)
        self.lbl_estado.config(text=f"{img.width}x{img.height} px — {self.combo.get()}")

    def _error(self, e):
        self.lbl_estado.config(text="Error al renderizar")
        messagebox.showerror("Error", str(e))

    def guardar(self):
        if self.img_actual is None:
            messagebox.showinfo("Guardar", "Renderiza un fractal primero.")
            return
        ruta = filedialog.asksaveasfilename(
            defaultextension=".png", filetypes=[("PNG", "*.png")])
        if ruta:
            self.img_actual.save(ruta)
            self.lbl_estado.config(text=f"Guardado: {ruta}")
            logging.info("Fractal guardado: %s", ruta)


if __name__ == "__main__":
    _app = App()
    attach_text_context_menu(_app)
    _app.mainloop()
