import tkinter as tk
from tkinter import filedialog, messagebox, ttk, scrolledtext
import threading
import os
import sys
from chm2pdf import main as convert_chm

class CHM2PDFGui:
    def __init__(self, root):
        self.root = root
        self.root.title("CHM to PDF Converter")
        self.root.geometry("700x550")
        self.root.resizable(True, True)

        # Style
        self.style = ttk.Style()
        self.style.configure('TButton', font=('Segoe UI', 10))
        self.style.configure('TLabel', font=('Segoe UI', 10))

        # Main container
        self.main_frame = ttk.Frame(root, padding="20")
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        # Title
        self.title_label = ttk.Label(self.main_frame, text="Convertidor de CHM a PDF", font=('Segoe UI', 16, 'bold'))
        self.title_label.pack(pady=(0, 20))

        # Input file
        self.input_frame = ttk.Frame(self.main_frame)
        self.input_frame.pack(fill=tk.X, pady=5)
        ttk.Label(self.input_frame, text="Archivo CHM:").pack(side=tk.LEFT)
        self.input_path = tk.StringVar()
        self.input_entry = ttk.Entry(self.input_frame, textvariable=self.input_path)
        self.input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        ttk.Button(self.input_frame, text="Buscar", command=self.browse_input).pack(side=tk.LEFT)

        # Output file
        self.output_frame = ttk.Frame(self.main_frame)
        self.output_frame.pack(fill=tk.X, pady=5)
        ttk.Label(self.output_frame, text="Guardar como:").pack(side=tk.LEFT)
        self.output_path = tk.StringVar()
        self.output_entry = ttk.Entry(self.output_frame, textvariable=self.output_path)
        self.output_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        ttk.Button(self.output_frame, text="Buscar", command=self.browse_output).pack(side=tk.LEFT)

        # Options
        self.options_frame = ttk.Frame(self.main_frame)
        self.options_frame.pack(fill=tk.X, pady=5)
        self.use_entities = tk.BooleanVar(value=False)
        self.entities_cb = ttk.Checkbutton(self.options_frame, text="Convertir acentos a entidades HTML (más compatible)", variable=self.use_entities)
        self.entities_cb.pack(side=tk.LEFT)

        # Progress
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(self.main_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.pack(fill=tk.X, pady=(20, 5))

        self.pages_var = tk.StringVar(value="Páginas procesadas: 0")
        self.pages_label = ttk.Label(self.main_frame, textvariable=self.pages_var, font=('Segoe UI', 9))
        self.pages_label.pack(pady=(0, 5))

        self.status_var = tk.StringVar(value="Listo para empezar")
        self.status_label = ttk.Label(self.main_frame, textvariable=self.status_var, foreground="gray")
        self.status_label.pack(pady=(0, 10))

        # Log Text Box
        ttk.Label(self.main_frame, text="Detalles del proceso:").pack(anchor=tk.W)
        self.log_text = scrolledtext.ScrolledText(self.main_frame, height=10, font=('Consolas', 9))
        self.log_text.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        self.log_text.config(state=tk.DISABLED)

        # Convert button
        self.convert_button = ttk.Button(self.main_frame, text="Convertir ahora", command=self.start_conversion)
        self.convert_button.pack(pady=10)

    def browse_input(self):
        filename = filedialog.askopenfilename(
            title="Seleccionar archivo CHM",
            filetypes=[("Archivos CHM", "*.chm"), ("Todos los archivos", "*.*")]
        )
        if filename:
            self.input_path.set(filename)
            # Auto-suggest output path
            if not self.output_path.get():
                suggested_output = os.path.splitext(filename)[0] + ".pdf"
                self.output_path.set(suggested_output)

    def browse_output(self):
        filename = filedialog.asksaveasfilename(
            title="Guardar PDF como",
            defaultextension=".pdf",
            filetypes=[("Archivos PDF", "*.pdf")]
        )
        if filename:
            self.output_path.set(filename)

    def update_status(self, text, color="black"):
        self.status_var.set(text)
        self.status_label.configure(foreground=color)
        self.root.update_idletasks()

    def log_message(self, message):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"{message}\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def start_conversion(self):
        chm_file = self.input_path.get()
        pdf_file = self.output_path.get()
        use_ent = self.use_entities.get()

        if not chm_file or not os.path.exists(chm_file):
            messagebox.showerror("Error", "Por favor selecciona un archivo CHM válido.")
            return
        
        if not pdf_file:
            messagebox.showerror("Error", "Por favor selecciona una ruta de destino para el PDF.")
            return

        # Clear log
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)

        self.convert_button.state(['disabled'])
        self.progress_bar.configure(mode='indeterminate')
        self.progress_bar.start(10)
        self.pages_var.set("Iniciando...")
        self.update_status("Procesando...", "blue")
        
        # Run conversion in a separate thread to keep UI responsive
        thread = threading.Thread(target=self.run_conversion, args=(chm_file, pdf_file, use_ent))
        thread.daemon = True
        thread.start()

    def update_progress(self, count, message):
        # Update UI from another thread safely using root.after
        self.root.after(0, lambda: self._update_ui_progress(count, message))

    def _update_ui_progress(self, count, message):
        if count > 0:
            self.pages_var.set(f"Páginas preparadas: {count}")
        self.log_message(message)

    def run_conversion(self, chm_file, pdf_file, use_entities):
        try:
            success = convert_chm(chm_file, pdf_file, progress_callback=self.update_progress, use_entities=use_entities)
            
            if success:
                self.root.after(0, lambda: self.finish_success(pdf_file))
            else:
                self.root.after(0, lambda: self.finish_error("No se pudo generar el archivo PDF."))
        except Exception as e:
            self.root.after(0, lambda: self.finish_error(str(e)))

    def finish_success(self, pdf_file):
        self.progress_bar.stop()
        self.progress_bar.configure(mode='determinate')
        self.progress_var.set(100)
        self.update_status("¡Completado!", "green")
        self.log_message("--- PROCESO FINALIZADO CON ÉXITO ---")
        self.convert_button.state(['!disabled'])
        messagebox.showinfo("Éxito", f"Archivo PDF creado con éxito.")

    def finish_error(self, error_msg):
        self.progress_bar.stop()
        self.progress_bar.configure(mode='determinate')
        self.progress_var.set(0)
        self.update_status("Error", "red")
        self.log_message(f"--- ERROR: {error_msg} ---")
        self.convert_button.state(['!disabled'])
        messagebox.showerror("Error", f"Ocurrió un error:\n{error_msg}")

if __name__ == "__main__":
    root = tk.Tk()
    app = CHM2PDFGui(root)
    root.mainloop()
