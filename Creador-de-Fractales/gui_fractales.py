"""Interfaz grafica para el creador de fractales."""

import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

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
            self.after(0, lambda: self._mostrar(img))
        except Exception as e:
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


if __name__ == "__main__":
    App().mainloop()
