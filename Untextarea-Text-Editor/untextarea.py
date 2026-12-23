#!/usr/bin/env python3
"""
UnTextArea - Python Text Editor
Converted from Java Swing to Python Tkinter
Author: Gerardo.Castro.Mtz (Original Java Version)
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
import logging
import os
import sys
import subprocess
from tkinter.scrolledtext import ScrolledText
from tkinter.font import Font
import platform
import json

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "untextarea.log"),
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logging.info("Aplicacion iniciada")

import atexit as _atexit_app
import sys as _sys_app

_APP_STATE = {"fatal": False}


def _excepthook_app(exc_type, exc, tb):
    _APP_STATE["fatal"] = True
    logging.error("Error fatal no controlado", exc_info=(exc_type, exc, tb))


_sys_app.excepthook = _excepthook_app


def _log_shutdown_app():
    modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
    logging.info(f"Aplicacion cerrada: {modo}")


_atexit_app.register(_log_shutdown_app)

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
except ImportError:
    DND_AVAILABLE = False
    print("tkinterdnd2 no disponible. Instale con: pip install tkinterdnd2")


class MetodosLoadSave:
    """File operations class"""
    
    @staticmethod
    def leer_archivo(ruta):
        """Read file content"""
        try:
            with open(ruta, 'r', encoding='utf-8') as file:
                content = file.read()
            logging.info("Archivo leído: %s", ruta)
            return content
        except Exception as e:
            print(f"ERROR FICHERO LEYENDO: {e}")
            logging.error("Error leyendo %s: %s", ruta, e)
            return ""
    
    @staticmethod
    def salvar_archivo(ruta, texto):
        """Save content to file"""
        try:
            with open(ruta, 'w', encoding='utf-8') as file:
                file.write(texto)
            logging.info("Archivo guardado: %s", ruta)
            return True
        except Exception as e:
            print(f"ERROR D_E IO, al salvar: {ruta}")
            logging.error("Error guardando %s: %s", ruta, e)
            return False




class TextEditor:
    """Main text editor application"""
    
    def __init__(self):
        # Initialize Tk with drag and drop support if available
        if DND_AVAILABLE:
            self.root = TkinterDnD.Tk()
        else:
            self.root = tk.Tk()
        
        self.root.title("UnTextArea - Python Text Editor")
        self.root.geometry("320x240")
        self.root.resizable(True, True)
        
        # Theme colors
        self.themes = {
            'light': {
                'bg': '#ffffff',
                'fg': '#000000',
                'text_bg': '#ffffff',
                'text_fg': '#000000',
                'select_bg': '#0078d4',
                'select_fg': '#ffffff'
            },
            'dark': {
                'bg': '#2d2d2d',
                'fg': '#ffffff',
                'text_bg': '#1e1e1e',
                'text_fg': '#ffffff',
                'select_bg': '#404040',
                'select_fg': '#ffffff'
            }
        }
        self.current_theme = 'light'
        
        # Command history
        self.history_file = "command_history.json"
        self.command_history = self.load_command_history()
        
        # Use built-in undo system
        self.max_undo_levels = 10
        
        # Initialize components
        self.mls = MetodosLoadSave()
        self.setup_ui()
        self.setup_shortcuts()
        self.current_file = ""
        
        # Handle command line arguments
        if len(sys.argv) > 1:
            self.open_file(sys.argv[1])
        
        # Setup window properties
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
    def setup_ui(self):
        """Setup the user interface"""
        # Create menu bar
        self.create_menu_bar()
        
        # Create main frame
        main_frame = ttk.Frame(self.root, padding="5")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(1, weight=1)
        
        # CMD frame
        cmd_frame = ttk.Frame(main_frame)
        cmd_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 5))
        cmd_frame.columnconfigure(1, weight=1)
        
        ttk.Label(cmd_frame, text="CMD.EXE").grid(row=0, column=0, padx=(0, 5))
        
        self.cmd_combo = ttk.Combobox(cmd_frame, font=("Arial", 10), values=self.command_history)
        self.cmd_combo.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 5))
        self.cmd_combo.bind('<Return>', self.execute_command)
        self.cmd_combo.bind('<KeyRelease>', self.on_combo_key_release)
        
        self.execute_btn = ttk.Button(cmd_frame, text="Ejecutar", command=self.execute_command)
        self.execute_btn.grid(row=0, column=2)
        
        # Text area with scrollbar
        self.text_area = ScrolledText(
            main_frame, 
            wrap=tk.WORD, 
            font=("Arial", 10),
            cursor="ibeam"
        )
        self.text_area.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Status bar
        self.status_var = tk.StringVar(value="Estado Ok")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, font=("Arial", 10))
        status_bar.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(5, 0))
        
        # Setup custom undo system
        self.setup_undo_system()
        
        # Setup drag and drop (alternative approach)
        self.setup_file_menu()
        
        # Focus on text area
        self.text_area.focus_set()
        
    def create_menu_bar(self):
        """Create the menu bar"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        
        file_menu.add_command(label="Nuevo", accelerator="Ctrl+Shift+N", command=self.new_file)
        file_menu.add_command(label="Abrir", accelerator="Ctrl+A", command=self.open_file_dialog)
        file_menu.add_command(label="Guardar", accelerator="Ctrl+G", command=self.save_file_dialog)
        file_menu.add_separator()
        file_menu.add_separator()
        file_menu.add_command(label="Insertar Archivos...", command=self.insert_files_dialog)
        file_menu.add_separator()
        file_menu.add_command(label="Salir", accelerator="Alt+F4", command=self.on_closing)
        
        # Edit menu
        edit_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Edit", menu=edit_menu)
        
        edit_menu.add_command(label="Rehacer", accelerator="Ctrl+Y", command=self.redo)
        edit_menu.add_command(label="Deshacer", accelerator="Ctrl+Z", command=self.undo)
        edit_menu.add_separator()
        edit_menu.add_command(label="Copiar", accelerator="Ctrl+C", command=self.copy)
        edit_menu.add_command(label="Pegar", accelerator="Ctrl+V", command=self.paste)
        edit_menu.add_command(label="Seleccionar Todo", accelerator="Ctrl+E", command=self.select_all)
        
        # Search menu
        search_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Buscar", menu=search_menu)
        
        search_menu.add_command(label="Busca lo Seleccionado F3", accelerator="F3", command=self.find_selected)
        search_menu.add_command(label="Busca", accelerator="Ctrl+F", command=self.find_dialog)
        search_menu.add_command(label="Reemplazar", accelerator="Ctrl+H", command=self.replace_dialog)
        
        # View menu
        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Ver", menu=view_menu)
        
        view_menu.add_command(label="Color Texto", command=self.change_text_color)
        view_menu.add_command(label="Color Fondo", command=self.change_bg_color)
        view_menu.add_separator()
        view_menu.add_command(label="Dark Mode", command=self.set_dark_mode)
        view_menu.add_command(label="Light Mode", command=self.set_light_mode)
        view_menu.add_separator()
        view_menu.add_command(label="Zoom +", accelerator="Ctrl+Plus", command=self.zoom_in)
        view_menu.add_command(label="Zoom -", accelerator="Ctrl+Minus", command=self.zoom_out)
    
    def setup_shortcuts(self):
        """Setup keyboard shortcuts"""
        self.root.bind('<Control-Shift-n>', lambda e: self.new_file())
        self.root.bind('<Control-a>', lambda e: self.open_file_dialog())
        self.root.bind('<Control-g>', lambda e: self.save_file_dialog())
        self.root.bind('<Control-y>', lambda e: self.redo())
        self.root.bind('<Control-z>', lambda e: self.undo())
        self.root.bind('<Control-c>', lambda e: self.copy())
        self.root.bind('<Control-v>', lambda e: self.paste())
        self.root.bind('<Control-e>', lambda e: self.select_all())
        self.root.bind('<F3>', lambda e: self.find_selected())
        self.root.bind('<Control-f>', lambda e: self.find_dialog())
        self.root.bind('<Control-h>', lambda e: self.replace_dialog())
        self.root.bind('<Control-plus>', lambda e: self.zoom_in())
        self.root.bind('<Control-minus>', lambda e: self.zoom_out())
    
    def setup_undo_system(self):
        """Setup native Tkinter undo/redo system"""
        # Enable built-in undo/redo with exactly 10 levels
        self.text_area.configure(undo=True, maxundo=10, autoseparators=True)
    
    # File operations
    def new_file(self):
        """Create new file"""
        self.save_state()  # Save state before clearing
        self.text_area.delete(1.0, tk.END)
        self.current_file = ""
        self.status_var.set("Nuevo archivo")
        self.cmd_combo.delete(0, tk.END)
    
    def open_file_dialog(self):
        """Open file dialog"""
        file_types = [
            ("Todos los archivos", "*.*"),
            ("Documentos", "*.docx *.pdf *.rtf"),
            ("Texto Plano", "*.txt *.c *.java *.py")
        ]
        
        filename = filedialog.askopenfilename(
            title="Abrir archivo",
            initialdir=os.path.expanduser("~"),
            filetypes=file_types
        )
        
        if filename:
            self.open_file(filename)
    
    def open_file(self, filepath):
        """Open a specific file"""
        self.save_state()  # Save state before opening
        content = self.mls.leer_archivo(filepath)
        self.text_area.delete(1.0, tk.END)
        self.text_area.insert(1.0, content)
        self.current_file = filepath
        self.status_var.set(f"Archivo Abierto -> {filepath}")
        self.cmd_combo.delete(0, tk.END)
        self.cmd_combo.insert(0, filepath)
    
    def save_file_dialog(self):
        """Save file dialog"""
        file_types = [
            ("Texto Plano", "*.txt"),
            ("Todos los archivos", "*.*"),
            ("Python", "*.py"),
            ("Java", "*.java"),
            ("C", "*.c")
        ]
        
        filename = filedialog.asksaveasfilename(
            title="Guardar archivo",
            initialdir=os.path.expanduser("~"),
            filetypes=file_types,
            defaultextension=".txt"
        )
        
        if filename:
            self.save_file(filename)
    
    def save_file(self, filepath):
        """Save to specific file"""
        content = self.text_area.get(1.0, tk.END).rstrip('\n')
        if self.mls.salvar_archivo(filepath, content):
            self.current_file = filepath
            self.status_var.set(f"Guardado con éxito en: {filepath}")
            self.cmd_combo.delete(0, tk.END)
            self.cmd_combo.insert(0, filepath)
        else:
            messagebox.showerror("Error", "No se pudo guardar el archivo")
    
    # Edit operations (using native undo/redo)
    
    def undo(self):
        """Undo using native Tkinter functionality"""
        try:
            self.text_area.edit_undo()
            self.status_var.set("Deshacer")
        except:
            self.status_var.set("No hay más acciones para deshacer")
    
    def redo(self):
        """Redo using native Tkinter functionality"""
        try:
            self.text_area.edit_redo()
            self.status_var.set("Rehacer")
        except:
            self.status_var.set("No hay acciones para rehacer")
    
    def copy(self):
        """Copy selected text"""
        try:
            self.text_area.clipboard_clear()
            self.text_area.clipboard_append(self.text_area.selection_get())
            self.status_var.set("Copiado...")
        except:
            pass
    
    def paste(self):
        """Paste text from clipboard"""
        try:
            self.text_area.insert(tk.INSERT, self.text_area.clipboard_get())
            self.status_var.set("Pegado...")
        except:
            pass
    
    def select_all(self):
        """Select all text"""
        self.text_area.tag_add(tk.SEL, "1.0", tk.END)
        self.text_area.mark_set(tk.INSERT, "1.0")
        self.text_area.see(tk.INSERT)
        self.text_area.focus_set()
    
    # Search operations
    def find_selected(self):
        """Find selected text"""
        try:
            selected_text = self.text_area.selection_get()
            if selected_text:
                self.find_next(selected_text)
        except:
            pass
    
    def find_next(self, search_text):
        """Find next occurrence of text"""
        content = self.text_area.get(1.0, tk.END)
        current_pos = self.text_area.index(tk.INSERT)
        
        # Convert position to line.char format
        line, char = map(int, current_pos.split('.'))
        start_search = line * 1000 + char  # Approximate position
        
        # Find text
        pos = content.find(search_text, start_search)
        if pos == -1:
            # Search from beginning
            pos = content.find(search_text)
        
        if pos != -1:
            # Convert position back to line.char format
            lines = content[:pos].split('\n')
            line_num = len(lines) - 1
            char_num = len(lines[-1])
            
            start_index = f"{line_num}.{char_num}"
            end_index = f"{line_num}.{char_num + len(search_text)}"
            
            self.text_area.tag_remove(tk.SEL, "1.0", tk.END)
            self.text_area.tag_add(tk.SEL, start_index, end_index)
            self.text_area.mark_set(tk.INSERT, end_index)
            self.text_area.see(start_index)
    
    def find_dialog(self):
        """Show find dialog"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Buscar")
        dialog.geometry("300x100")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text="Buscar:").grid(row=0, column=0, padx=5, pady=5)
        
        search_var = tk.StringVar()
        search_entry = ttk.Entry(dialog, textvariable=search_var)
        search_entry.grid(row=0, column=1, padx=5, pady=5, sticky=(tk.W, tk.E))
        dialog.columnconfigure(1, weight=1)
        
        def do_search():
            self.find_next(search_var.get())
        
        ttk.Button(dialog, text="Buscar", command=do_search).grid(row=1, column=0, columnspan=2, pady=5)
        
        search_entry.focus_set()
        search_entry.bind('<Return>', lambda e: do_search())
    
    def replace_dialog(self):
        """Show replace dialog"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Reemplazar")
        dialog.geometry("350x150")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text="Buscar:").grid(row=0, column=0, padx=5, pady=5)
        ttk.Label(dialog, text="Reemplazar:").grid(row=1, column=0, padx=5, pady=5)
        
        search_var = tk.StringVar()
        replace_var = tk.StringVar()
        
        search_entry = ttk.Entry(dialog, textvariable=search_var)
        search_entry.grid(row=0, column=1, padx=5, pady=5, sticky=(tk.W, tk.E))
        
        replace_entry = ttk.Entry(dialog, textvariable=replace_var)
        replace_entry.grid(row=1, column=1, padx=5, pady=5, sticky=(tk.W, tk.E))
        
        dialog.columnconfigure(1, weight=1)
        
        def do_replace():
            search_text = search_var.get()
            replace_text = replace_var.get()
            if search_text:
                content = self.text_area.get(1.0, tk.END)
                new_content = content.replace(search_text, replace_text)
                self.text_area.delete(1.0, tk.END)
                self.text_area.insert(1.0, new_content)
        
        ttk.Button(dialog, text="Reemplazar", command=do_replace).grid(row=2, column=0, columnspan=2, pady=10)
        
        search_entry.focus_set()
    
    # View operations
    def change_text_color(self):
        """Change text color"""
        color = colorchooser.askcolor(title="Selecciona un color para el texto")[1]
        if color:
            self.text_area.config(fg=color)
            self.status_var.set(f"Color de texto cambiado a {color}")
    
    def change_bg_color(self):
        """Change background color"""
        color = colorchooser.askcolor(title="Selecciona un color para el fondo")[1]
        if color:
            self.text_area.config(bg=color)
            self.status_var.set(f"Color de fondo cambiado a {color}")
    
    def zoom_in(self):
        """Increase font size"""
        current_font = self.text_area.cget("font")
        if isinstance(current_font, str):
            font_name, font_size = current_font.split()
            font_size = int(font_size)
        else:
            font_name = "Arial"
            font_size = 10
        
        new_size = min(font_size + 2, 64)
        self.text_area.config(font=(font_name, new_size))
        self.status_var.set(f"Zoom: {new_size}pt")
    
    def zoom_out(self):
        """Decrease font size"""
        current_font = self.text_area.cget("font")
        if isinstance(current_font, str):
            font_name, font_size = current_font.split()
            font_size = int(font_size)
        else:
            font_name = "Arial"
            font_size = 10
        
        new_size = max(font_size - 2, 10)
        self.text_area.config(font=(font_name, new_size))
        self.status_var.set(f"Zoom: {new_size}pt")
    
    def set_dark_mode(self):
        """Apply dark theme"""
        self.apply_theme('dark')
        self.status_var.set("Modo oscuro activado")
    
    def set_light_mode(self):
        """Apply light theme"""
        self.apply_theme('light')
        self.status_var.set("Modo claro activado")
    
    def apply_theme(self, theme_name):
        """Apply a specific theme"""
        theme = self.themes[theme_name]
        self.current_theme = theme_name
        
        # Apply to root window
        self.root.config(bg=theme['bg'])
        
        # Apply to text area
        self.text_area.config(
            bg=theme['text_bg'],
            fg=theme['text_fg'],
            selectbackground=theme['select_bg'],
            selectforeground=theme['select_fg'],
            insertbackground=theme['text_fg']
        )
        
        # Apply to status bar
        self.status_var.set(self.status_var.get())  # Update status bar color
    
    # CMD execution
    def load_command_history(self):
        """Load command history from file"""
        try:
            if os.path.exists(self.history_file):
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f"Error loading command history: {e}")
        return []
    
    def save_command_history(self):
        """Save command history to file"""
        try:
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.command_history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving command history: {e}")
    
    def add_to_history(self, command):
        """Add command to history if not already present"""
        if command and command not in self.command_history:
            self.command_history.insert(0, command)  # Add to beginning
            # Keep only last 50 commands
            self.command_history = self.command_history[:50]
            self.cmd_combo['values'] = self.command_history
            self.save_command_history()
    
    def on_combo_key_release(self, event):
        """Handle key release in combobox"""
        # Allow typing while maintaining autocomplete
        pass
    
    def execute_command(self, event=None):
        """Execute command in CMD"""
        command = self.cmd_combo.get()
        if not command:
            return
        
        # Add to history
        self.add_to_history(command)
        
        try:
            if platform.system() == "Windows":
                full_command = f"cmd /c {command}"
            else:
                full_command = command
            
            # Execute command
            result = subprocess.run(
                full_command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            # Append command and output to text area
            self.text_area.insert(tk.END, f"\n\n> {command}\n")
            
            output = result.stdout
            if result.stderr:
                output += "\nERROR:\n" + result.stderr
            
            if output:
                self.text_area.insert(tk.END, output)
            else:
                self.text_area.insert(tk.END, "(Sin salida)\n")
            
            self.text_area.insert(tk.END, f"\n[Código de salida: {result.returncode}]\n")
            
            # Scroll to bottom
            self.text_area.see(tk.END)
            
            self.status_var.set(f"Comando ejecutado: {command}")
            
        except subprocess.TimeoutExpired:
            self.text_area.insert(tk.END, f"\n\n> {command}\nERROR: Comando timeout\n")
            self.text_area.see(tk.END)
            self.status_var.set("Error: Comando timeout")
        except Exception as e:
            self.text_area.insert(tk.END, f"\n\n> {command}\nERROR: {str(e)}\n")
            self.text_area.see(tk.END)
            self.status_var.set(f"Error: {str(e)}")
    
    def setup_file_menu(self):
        """Setup file menu and context menu"""
        # Add right-click context menu
        self.text_area.bind("<Button-3>", self.show_context_menu)
        
        # Setup drag and drop if available
        if DND_AVAILABLE:
            self.setup_drag_drop()
    
    def setup_drag_drop(self):
        """Setup drag and drop for text area"""
        # Register drop target for files
        self.text_area.drop_target_register(DND_FILES)
        self.text_area.dnd_bind('<<Drop>>', self.on_drop_files)
    
    def on_drop_files(self, event):
        """Handle dropped files from explorer"""
        try:
            # Get file paths from drop event
            files = self.text_area.tk.splitlist(event.data)
            
            if len(files) == 1:
                # Single file
                self.handle_single_file(files[0])
            else:
                # Multiple files
                self.handle_multiple_files(files)
        except Exception as e:
            messagebox.showerror("Error", f"Error al procesar archivos: {str(e)}")
    
    def insert_files_dialog(self):
        """Show dialog to insert files"""
        filenames = filedialog.askopenfilenames(
            title="Seleccionar archivos para insertar",
            initialdir=os.path.expanduser("~"),
            filetypes=[
                ("Todos los archivos", "*.*"),
                ("Texto", "*.txt"),
                ("Python", "*.py"),
                ("Java", "*.java"),
                ("C/C++", "*.c *.cpp *.h")
            ]
        )
        
        if filenames:
            if len(filenames) == 1:
                self.handle_single_file(filenames[0])
            else:
                self.handle_multiple_files(filenames)
    
    def handle_single_file(self, filepath):
        """Handle single file drop"""
        result = messagebox.askyesnocancel(
            "Archivo Arrastrado",
            f"¿Qué desea hacer con '{os.path.basename(filepath)}'?\n\n"
            "SÍ: Añadir enlace del archivo\n"
            "NO: Añadir contenido del archivo\n"
            "CANCELAR: No hacer nada",
            icon="question"
        )
        
        if result is True:
            # Save state before insertion
            self.save_state()
            # Add file link
            self.text_area.insert(tk.INSERT, f"{filepath}\n")
            self.status_var.set(f"Enlace añadido: {filepath}")
        elif result is False:
            # Save state before insertion
            self.save_state()
            # Add file content
            content = self.mls.leer_archivo(filepath)
            self.text_area.insert(tk.INSERT, f"\n--- Contenido de {os.path.basename(filepath)} ---\n")
            self.text_area.insert(tk.INSERT, content)
            self.text_area.insert(tk.INSERT, f"--- Fin de {os.path.basename(filepath)} ---\n\n")
            self.status_var.set(f"Contenido añadido: {filepath}")
    
    def handle_multiple_files(self, filepaths):
        """Handle multiple files drop"""
        result = messagebox.askyesnocancel(
            "Múltiples Archivos",
            f"Se arrastraron {len(filepaths)} archivos.\n\n"
            "SÍ: Añadir enlaces de los archivos\n"
            "NO: Añadir contenido de los archivos\n"
            "CANCELAR: No hacer nada",
            icon="question"
        )
        
        if result is True:
            # Save state before insertion
            self.save_state()
            # Add file links
            for filepath in filepaths:
                self.text_area.insert(tk.INSERT, f"{filepath}\n")
            self.status_var.set(f"Enlaces añadidos: {len(filepaths)} archivos")
        elif result is False:
            # Save state before insertion
            self.save_state()
            # Add file contents
            for filepath in filepaths:
                content = self.mls.leer_archivo(filepath)
                self.text_area.insert(tk.INSERT, f"\n--- Contenido de {os.path.basename(filepath)} ---\n")
                self.text_area.insert(tk.INSERT, content)
                self.text_area.insert(tk.INSERT, f"--- Fin de {os.path.basename(filepath)} ---\n\n")
            self.status_var.set(f"Contenido añadido: {len(filepaths)} archivos")
    
    def show_context_menu(self, event):
        """Show context menu on right click"""
        context_menu = tk.Menu(self.root, tearoff=0)
        context_menu.add_command(label="Copiar", command=self.copy)
        context_menu.add_command(label="Pegar", command=self.paste)
        context_menu.add_command(label="Cortar", command=lambda: self.text_area.event_generate("<<Cut>>"))
        context_menu.add_separator()
        context_menu.add_command(label="Seleccionar Todo", command=self.select_all)
        context_menu.add_separator()
        context_menu.add_command(label="Insertar Archivos...", command=self.insert_files_dialog)
        
        try:
            context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            context_menu.grab_release()
    
    def on_closing(self):
        """Handle window closing"""
        if self.current_file and self.text_area.edit_modified():
            if messagebox.askyesno("Guardar", "¿Desea guardar los cambios antes de salir?"):
                self.save_file(self.current_file)
        self.root.destroy()
    
    def run(self):
        """Start the application"""
        # Set window to always on top (like original)
        self.root.attributes('-topmost', True)
        self.root.mainloop()


def main():
    """Main entry point"""
    try:
        app = TextEditor()
        app.run()
    except Exception as e:
        logging.error("Error fatal: %s", e, exc_info=True)
        raise


if __name__ == "__main__":
    main()
