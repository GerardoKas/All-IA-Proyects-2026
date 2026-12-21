"""
GUI para leer archivos .doc (formato binario antiguo de Microsoft Word).

Uso:
    python gui_doc.py

Requiere Microsoft Word o LibreOffice instalado (ver leer_doc.py).
"""

import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from tkinterdnd2 import DND_FILES, TkinterDnD

from leer_doc import extraer_texto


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
        self.txt.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.txt.yview)

        # Placeholder inicial
        self.txt.insert(tk.END, "Selecciona un archivo .doc para ver su contenido.\n\nTambién puedes arrastrar y soltar un .doc en esta ventana.")
        self.txt.config(state=tk.DISABLED)

        # Arrastrar y soltar: funciona sobre toda la ventana
        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<Drop>>", self._on_drop)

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

        # La extracción puede tardar (Word/LibreOffice); se hace en un hilo
        # para no congelar la interfaz.
        threading.Thread(target=self._worker_extraer, args=(ruta,), daemon=True).start()

    def _worker_extraer(self, ruta):
        try:
            texto = extraer_texto(ruta)
        except Exception as e:
            self.after(0, self._mostrar_error, str(e))
            return
        self.after(0, self._texto_listo, ruta, texto)

    def _texto_listo(self, ruta, texto):
        self._ruta_actual = ruta
        self._set_texto(texto, editable=True)
        self.btn_abrir.config(state=tk.NORMAL)
        self.btn_guardar.config(state=tk.NORMAL)
        self.var_estado.set(f"Listo — {os.path.basename(ruta)} ({len(texto)} caracteres)")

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
            with open(destino, "w", encoding="utf-8") as f:
                f.write(self.txt.get("1.0", tk.END))
            self.var_estado.set(f"Guardado en: {destino}")
        except OSError as e:
            messagebox.showerror("Error", f"No se pudo guardar:\n{e}")

    def _set_texto(self, contenido, editable):
        self.txt.config(state=tk.NORMAL)
        self.txt.delete("1.0", tk.END)
        self.txt.insert(tk.END, contenido)
        state = tk.NORMAL if editable else tk.DISABLED
        self.txt.config(state=state)


if __name__ == "__main__":
    App().mainloop()
