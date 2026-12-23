import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import csv
import logging
import os

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "lector_csv.log"),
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

class LectorCSVApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Lector de Archivos CSV")
        self.root.geometry("1100x600")

        # Configuración de la interfaz
        self.setup_ui()

    def setup_ui(self):
        # Frame superior para entrada de archivo
        frame_superior = tk.Frame(self.root, pady=10)
        frame_superior.pack(fill=tk.X)

        tk.Label(frame_superior, text="Archivo CSV:").pack(side=tk.LEFT, padx=5)
        
        self.entry_ruta = tk.Entry(frame_superior, width=80)
        self.entry_ruta.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
        
        # Establecer archivo por defecto si existe
        default_file = "MOVIMIENTOS_ES42_2080_5040_5230_0010_0946_-_GERAR.csv"
        if os.path.exists(default_file):
            self.entry_ruta.insert(0, default_file)

        btn_buscar = tk.Button(frame_superior, text="Buscar...", command=self.buscar_archivo)
        btn_buscar.pack(side=tk.LEFT, padx=5)

        btn_leer = tk.Button(frame_superior, text="Leer CSV", command=self.leer_csv, bg="#4CAF50", fg="white")
        btn_leer.pack(side=tk.LEFT, padx=5)

        # Frame para detalles (Archivo, Periodo, Operación)
        self.frame_detalles_extra = tk.Frame(self.root, pady=5)
        self.frame_detalles_extra.pack(fill=tk.X)

        self.label_primera_linea = tk.Label(self.frame_detalles_extra, text="Archivo: -", font=("Arial", 10, "bold"))
        self.label_primera_linea.pack(side=tk.TOP, anchor=tk.W, padx=10)

        self.label_periodo = tk.Label(self.frame_detalles_extra, text="Periodo: -", font=("Arial", 9))
        self.label_periodo.pack(side=tk.TOP, anchor=tk.W, padx=10)

        self.label_operacion = tk.Label(self.frame_detalles_extra, text="Operación: -", font=("Arial", 9))
        self.label_operacion.pack(side=tk.TOP, anchor=tk.W, padx=10)

        # Frame para detalles técnicos
        self.frame_detalles = tk.Frame(self.root, pady=5)
        self.frame_detalles.pack(fill=tk.X)
        
        self.label_info = tk.Label(self.frame_detalles, text="Información del archivo: Ninguno", font=("Arial", 10, "italic"))
        self.label_info.pack(side=tk.LEFT, padx=10)

        # Campo para los totales (Positivos, Negativos y Total)
        self.label_positivos = tk.Label(self.frame_detalles, text="Ingresos (+): 0,00 €", font=("Arial", 10), fg="#2E7D32")
        self.label_positivos.pack(side=tk.RIGHT, padx=10)

        self.label_negativos = tk.Label(self.frame_detalles, text="Gastos (-): 0,00 €", font=("Arial", 10), fg="#C62828")
        self.label_negativos.pack(side=tk.RIGHT, padx=10)

        self.label_total = tk.Label(self.frame_detalles, text="Balance: 0,00 €", font=("Arial", 10, "bold"))
        self.label_total.pack(side=tk.RIGHT, padx=20)

        # Frame para la tabla (Treeview)
        frame_tabla = tk.Frame(self.root)
        frame_tabla.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Scrollbars para la tabla
        scroll_y = tk.Scrollbar(frame_tabla, orient=tk.VERTICAL)
        scroll_x = tk.Scrollbar(frame_tabla, orient=tk.HORIZONTAL)

        self.tabla = ttk.Treeview(frame_tabla, 
                                  yscrollcommand=scroll_y.set, 
                                  xscrollcommand=scroll_x.set)
        
        scroll_y.config(command=self.tabla.yview)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        
        scroll_x.config(command=self.tabla.xview)
        scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.tabla.pack(fill=tk.BOTH, expand=True)

        self.status_var = tk.StringVar(value="Listo")
        tk.Label(self.root, textvariable=self.status_var, anchor="w",
                 bd=1, relief="sunken").pack(side="bottom", fill="x")

    def treeview_sort_column(self, tv, col, reverse):
        l = [(tv.set(k, col), k) for k in tv.get_children('')]
        
        # Intentar ordenar numéricamente si es posible
        try:
            # Limpiar el formato de moneda si es necesario (ej: reemplazar ',' por '.')
            l.sort(key=lambda t: float(t[0].replace('.', '').replace(',', '.')), reverse=reverse)
        except ValueError:
            # Si falla, ordenar como texto normal
            l.sort(reverse=reverse)

        # Reorganizar los items en el nuevo orden
        for index, (val, k) in enumerate(l):
            tv.move(k, '', index)

        # Cambiar el comando del encabezado para la próxima vez que se haga clic (alternar orden)
        tv.heading(col, command=lambda _col=col: self.treeview_sort_column(tv, _col, not reverse))

    def buscar_archivo(self):
        ruta = filedialog.askopenfilename(
            title="Seleccionar archivo CSV",
            filetypes=(("Archivos CSV", "*.csv"), ("Todos los archivos", "*.*"))
        )
        if ruta:
            self.entry_ruta.delete(0, tk.END)
            self.entry_ruta.insert(0, ruta)

    def leer_csv(self):
        ruta = self.entry_ruta.get()
        if not ruta:
            messagebox.showwarning("Advertencia", "Por favor, seleccione un archivo CSV.")
            return

        if not os.path.exists(ruta):
            messagebox.showerror("Error", "El archivo no existe.")
            logging.error("Archivo CSV no encontrado: %s", ruta)
            return

        self.status_var.set(f"Leyendo {os.path.basename(ruta)}...")
        self.root.update_idletasks()
        logging.info("Lectura CSV iniciada: %s", ruta)
        try:
            # Primero intentamos leer en utf-8, si falla, probamos latin-1
            try:
                with open(ruta, newline='', encoding='utf-8') as f:
                    content = f.read()
                    encoding = 'utf-8'
            except UnicodeDecodeError:
                with open(ruta, newline='', encoding='latin-1') as f:
                    content = f.read()
                    encoding = 'latin-1'

            import io
            csvfile = io.StringIO(content)
            
            # Leer líneas de cabecera personalizadas
            primera_linea = csvfile.readline().strip().replace(';', '')
            periodo = "No encontrado"
            operacion = "No encontrado"
            
            # Buscar PERIODO y OPERACIÓN en las siguientes líneas
            csvfile.seek(0)
            lines = csvfile.readlines()
            for line in lines[:10]: # Revisar las primeras 10 líneas
                line_up = line.upper()
                if "PERIODO:" in line_up:
                    parts = line.split(';')
                    periodo = parts[1] if len(parts) > 1 else line.strip()
                elif "OPERACIÓN:" in line_up:
                    parts = line.split(';')
                    operacion = parts[1] if len(parts) > 1 else line.strip()
            
            # Buscar la cabecera real
            data_start_idx = 0
            for i, line in enumerate(lines):
                if "F. VALOR" in line or "F.VALOR" in line:
                    data_start_idx = i
                    break
            
            # Procesar los datos
            data_content = "".join(lines[data_start_idx:])
            data_stream = io.StringIO(data_content)
            
            # Detectar delimitador
            snippet = data_content[:2048]
            try:
                dialect = csv.Sniffer().sniff(snippet, delimiters=';,\t|')
            except Exception:
                if ';' in snippet:
                    dialect = csv.excel_tab
                    dialect.delimiter = ';'
                else:
                    dialect = csv.excel
            
            reader = csv.reader(data_stream, dialect)
            header = next(reader)
            
            # Limpiar tabla anterior
            self.tabla.delete(*self.tabla.get_children())
            
            # Configurar columnas dinámicamente
            self.tabla["columns"] = header
            self.tabla["show"] = "headings"
            
            for col in header:
                self.tabla.heading(col, text=col, command=lambda _col=col: self.treeview_sort_column(self.tabla, _col, False))
                width = 150 if "DESCRIPCIÓN" in col.upper() else 100
                self.tabla.column(col, width=width, anchor=tk.W)

            # Insertar datos y calcular totales
            rows_count = 0
            total_positivos = 0.0
            total_negativos = 0.0
            
            # Identificar el índice de la columna "IMPORTE"
            idx_importe = -1
            for i, col in enumerate(header):
                if "IMPORTE" in col.upper():
                    idx_importe = i
                    break

            for row in reader:
                if any(row):
                    self.tabla.insert("", tk.END, values=row)
                    rows_count += 1
                    
                    # Sumar al total si la columna existe
                    if idx_importe != -1 and len(row) > idx_importe:
                        try:
                            # Convertir formato moneda (ej: -286,47 -> -286.47)
                            val_str = row[idx_importe].replace('.', '').replace(',', '.')
                            val_float = float(val_str)
                            if val_float > 0:
                                total_positivos += val_float
                            else:
                                total_negativos += val_float
                        except (ValueError, TypeError):
                            pass
            
            total_balance = total_positivos + total_negativos
            
            # Actualizar información
            self.label_primera_linea.config(text=f"Archivo: {primera_linea}")
            self.label_periodo.config(text=f"Periodo: {periodo}")
            self.label_operacion.config(text=f"Operación: {operacion}")
            
            def format_curr(val):
                return f"{val:,.2f} €".replace(',', 'X').replace('.', ',').replace('X', '.')

            self.label_positivos.config(text=f"Ingresos (+): {format_curr(total_positivos)}")
            self.label_negativos.config(text=f"Gastos (-): {format_curr(total_negativos)}")
            self.label_total.config(text=f"Balance: {format_curr(total_balance)}", 
                                     fg="#2E7D32" if total_balance >= 0 else "#C62828")
            
            file_size = os.path.getsize(ruta) / 1024
            self.label_info.config(
                text=f"Filas: {rows_count} | Columnas: {len(header)} | Tamaño: {file_size:.2f} KB | Codificación: {encoding}"
            )
            self.status_var.set(f"Leído: {rows_count} filas de {os.path.basename(ruta)}")
            logging.info("Lectura CSV finalizada: %s (%s filas, %s columnas)",
                         ruta, rows_count, len(header))

        except Exception as e:
            messagebox.showerror("Error al leer CSV", f"No se pudo leer el archivo:\n{str(e)}")
            logging.error("Error leyendo CSV %s: %s", ruta, e)
            self.status_var.set("Error al leer el archivo")

if __name__ == "__main__":
    root = _TkinterDnD.Tk() if _TkinterDnD else tk.Tk()
    app = LectorCSVApp(root)
    attach_text_context_menu(root)

    def _on_csv_drop(event, path):
        app.entry_ruta.delete(0, tk.END)
        app.entry_ruta.insert(0, path)
        if event.widget is not app.entry_ruta and path.lower().endswith(".csv"):
            app.leer_csv()

    enable_file_dnd(root, _on_csv_drop)
    root.mainloop()
