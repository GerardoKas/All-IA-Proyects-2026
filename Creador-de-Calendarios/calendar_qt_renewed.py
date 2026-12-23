import sys
import os
import calendar
import datetime
import logging
import tempfile
import webbrowser
import warnings
import json
import html  # Para html.escape()
from pathlib import Path
from typing import Dict, Tuple, Optional, Any, List
from dataclasses import dataclass, asdict

# Suprimir advertencias de PyQt5
warnings.filterwarnings("ignore", category=DeprecationWarning, message="sipPyTypeDict")

# Configurar el entorno de Qt WebEngine antes de importar QtWebEngineWidgets
# os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-gpu"  # Removed to allow GPU rendering
# Configuración de alta resolución
os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

# Importar módulos de PyQt5 en el orden correcto
from PyQt5.QtCore import Qt, QUrl, QSize, QDate, QTimer
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, QWidget,
    QToolBar, QAction, QComboBox, QFileDialog, QPushButton,
    QLabel, QSpinBox, QCompleter, QMessageBox, QSizePolicy
)
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtPrintSupport import QPrinter, QPrintDialog

# Importar el módulo de festivos
try:
    from holidays_es import SpanishHolidays, get_holidays_for_region
    HOLIDAYS_AVAILABLE = True
except ImportError:
    HOLIDAYS_AVAILABLE = False

APP_DIR = Path(os.environ.get("APP_DIR", Path(__file__).resolve().parent))
logging.basicConfig(
    filename=str(APP_DIR / "calendar.log"),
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

# Configuración
APP_NAME = "Calendario Qt"
APP_VERSION = "1.0.0"

# Rutas de plantillas
TEMPLATES_DIR = Path(__file__).parent / 'templates'

# Asegurarse de que el directorio de plantillas existe
TEMPLATES_DIR.mkdir(exist_ok=True)

# Plantillas
TEMPLATES = {
    'monthly': {
        'portrait': TEMPLATES_DIR / 'monthly_calendar_template_portrait.html',
        'horizontal': TEMPLATES_DIR / 'monthly_calendar_template_horizontal.html'
    },
    'yearly': {
        'portrait': TEMPLATES_DIR / 'yearly_calendar_template_portrait.html',
        'horizontal': TEMPLATES_DIR / 'yearly_calendar_template_horizontal.html'
    }
}

# Verificar que todas las plantillas existan
for view_type in TEMPLATES:
    for orientation, template_path in TEMPLATES[view_type].items():
        if not template_path.exists():
            raise FileNotFoundError(f"No se encontró la plantilla: {template_path}")

# Configuración de orientación predeterminada
DEFAULT_ORIENTATION = 'portrait'

DEFAULT_YEAR = datetime.datetime.now().year
DEFAULT_MONTH = datetime.datetime.now().month

# Estilos
STYLES = """
QMainWindow {
    background-color: #f0f0f0;
}

QToolBar {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                              stop:0 #f6f7fa, stop:1 #e3e9ff);
    border: 1px solid #a3a3a3;
    border-radius: 4px;
    padding: 2px;
    spacing: 3px;
}

QToolButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 3px;
    padding: 3px 8px;
}

QToolButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                              stop:0 #e0e0e0, stop:1 #d0d0d0);
    border: 1px solid #a0a0a0;
}

QToolButton:pressed {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                              stop:0 #d0d0d0, stop:1 #b0b0b0);
}

QComboBox, QSpinBox {
    padding: 3px;
    border: 1px solid #a3a3a3;
    border-radius: 3px;
    min-width: 80px;
}

QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                              stop:0 #f6f7fa, stop:1 #e3e9ff);
    border: 1px solid #a3a3a3;
    border-radius: 3px;
    padding: 5px 10px;
    min-width: 80px;
}

QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                              stop:0 #e0e0e0, stop:1 #d0d0d0);
}

QPushButton:pressed {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                              stop:0 #d0d0d0, stop:1 #b0b0b0);
}
"""

@dataclass
class DayInfo:
    day: int = 0
    is_today: bool = False
    is_weekend: bool = False
    is_holiday: bool = False
    holiday_name: str = ""

class TemplateEngine:
    @staticmethod
    def render_template(template_path: str, context: dict) -> str:
        """Renderiza una plantilla HTML con el contexto proporcionado."""
        try:
            print(f"[DEBUG] render_template called with path: {template_path}")
            # Validar parámetros de entrada
            if not template_path:
                raise ValueError("La ruta de la plantilla no puede estar vacía")
            if not isinstance(context, dict):
                raise TypeError("El contexto debe ser un diccionario")

            # Convertir a Path si es una cadena
            from pathlib import Path
            path = Path(template_path)
            print(f"[DEBUG] Path object: {path}")

            if not path.exists():
                raise FileNotFoundError(f"No se encontró la plantilla: {path}")
            if not path.is_file():
                raise ValueError(f"La ruta no es un archivo válido: {path}")

            # Leer el archivo con manejo de errores de codificación
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    content = f.read()
                print(f"[DEBUG] Template content length: {len(content)}")
            except UnicodeDecodeError:
                # Intentar con codificación alternativa
                with open(path, 'r', encoding='latin-1') as f:
                    content = f.read()
                print(f"[DEBUG] Template content length (latin-1): {len(content)}")

            if not content.strip():
                raise ValueError(f"La plantilla está vacía: {path}")

            # Reemplazar variables simples primero
            for key, value in context.items():
                if isinstance(value, (str, int, float, bool)):
                    placeholder1 = '{{ ' + key + ' }}'
                    placeholder2 = '{{' + key + '}}'
                    content = content.replace(placeholder1, str(value))
                    content = content.replace(placeholder2, str(value))

            # Procesar bloques de plantilla para listas
            import re

            # Procesar bloques for anidados (semanas y días)
            for_blocks = re.findall(r'{%\s*for\s+(\w+)\s+in\s+(\w+)\s*%}(.*?){%\s*endfor\s*%}', content, re.DOTALL)
            for var_name, list_name, block_content in for_blocks:
                if list_name in context and isinstance(context[list_name], list):
                    result = ''
                    for item in context[list_name]:
                        item_content = block_content
                        if isinstance(item, dict):
                            for k, v in item.items():
                                item_content = item_content.replace(f'{{{{ {k} }}}}', str(v))
                                item_content = item_content.replace(f'{{{{{k}}}}}', str(v))
                        else:
                            item_content = item_content.replace(f'{{{{ {var_name} }}}}', str(item))
                            item_content = item_content.replace(f'{{{{{var_name}}}}}', str(item))
                        result += item_content
                    # Usar re.escape para evitar problemas con caracteres especiales
                    pattern = re.escape(f'{{% for {var_name} in {list_name} %}}{block_content}{{% endfor %}}')
                    content = re.sub(pattern, result, content, count=1)

            return content

        except Exception as e:
            error_msg = f"<h1>Error al cargar la plantilla</h1><p>{html.escape(str(e))}</p>"
            return error_msg

class CalendarViewer(QMainWindow):

    def __init__(self):
        super().__init__()

        self.current_year = datetime.datetime.now().year
        self.current_month = datetime.datetime.now().month
        self.orientation = 'portrait'  # 'portrait' or 'horizontal'
        self.is_portrait = True  # For print/export orientation
        self.current_view = 'monthly'  # 'monthly' or 'yearly'

        # Configuración inicial
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.setStyleSheet(STYLES)

        # Variables para festivos
        self.holidays = {}
        if HOLIDAYS_AVAILABLE:
            self.holidays = get_holidays_for_region(self.current_year, 'galicia')

        # Configurar la interfaz
        self.setup_ui()

        # Cargar el calendario inicial después de que la UI esté lista
        # Usar un timer de un solo disparo para evitar bloqueos durante la inicialización
        QTimer.singleShot(100, self._delayed_initial_load)

        # Configurar el tamaño de la ventana
        self.resize(1000, 700)
        self.center_window()
        self.showMaximized()
    
    def center_window(self):
        """Centra la ventana en la pantalla."""
        frame_geo = self.frameGeometry()
        screen = QApplication.desktop().screenNumber(
            QApplication.desktop().cursor().pos()
        )
        center_point = QApplication.desktop().screenGeometry(screen).center()
        frame_geo.moveCenter(center_point)
        self.move(frame_geo.topLeft())
    
    
    def setup_ui(self):
        """Configura la interfaz de usuario."""
        try:
            # Deshabilitar actualizaciones de la interfaz temporalmente
            self.setUpdatesEnabled(False)
            QApplication.setOverrideCursor(Qt.WaitCursor)

            # Widget central
            central_widget = QWidget()
            self.setCentralWidget(central_widget)

            # Layout principal
            main_layout = QVBoxLayout(central_widget)
            main_layout.setContentsMargins(0, 0, 0, 0)
            main_layout.setSpacing(0)

            # Crear la barra de herramientas
            toolbar = self.setup_toolbar()  # Obtener la referencia a la barra de herramientas
            
            # Crear el visor de texto
            self.text_browser = QWebEngineView()

            # Configurar política de tamaño
            self.text_browser.setSizePolicy(
                QSizePolicy.Expanding,
                QSizePolicy.Expanding
            )

            # Añadir el visor de texto al layout principal
            main_layout.addWidget(self.text_browser)

            # Forzar una actualización de la interfaz
            self.setUpdatesEnabled(True)
            QApplication.processEvents()
            QApplication.restoreOverrideCursor()

        except Exception as e:
            if hasattr(self, 'statusBar'):
                self.statusBar().showMessage(f"Error: {str(e)}")
            raise
    
        
    def _delayed_initial_load(self):
        """Carga inicial del calendario con delay para evitar bloqueos."""
        try:
            if hasattr(self, 'text_browser') and self.text_browser:
                self.text_browser.show()
                self.update_calendar()
        except Exception as e:
            # Mostrar error pero no bloquear la aplicación
            if hasattr(self, 'statusBar'):
                self.statusBar().showMessage(f"Error al cargar calendario: {str(e)}")

        
    def force_update(self):
        """Fuerza la actualización del calendario."""
        self.update_calendar()
        
    def view_in_browser(self):
        """Abre el contenido actual en el navegador predeterminado del sistema."""
        try:
            # Usar el contenido HTML almacenado
            html_content = getattr(self, 'current_html', '')
            if html_content:
                # Crear archivo temporal
                import tempfile
                with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
                    f.write(html_content)
                    temp_file = f.name

                # Abrir en navegador
                webbrowser.open(f'file://{temp_file}')
            else:
                if hasattr(self, 'statusBar'):
                    self.statusBar().showMessage("No hay contenido para abrir en el navegador")
        except Exception as e:
            if hasattr(self, 'statusBar'):
                self.statusBar().showMessage(f"Error al abrir en navegador: {e}")
    
            
    def setup_toolbar(self):
        """Configura la barra de herramientas."""
        # Crear la barra de herramientas
        toolbar = QToolBar("Barra de herramientas")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        self.toolbar = toolbar  # Guardar la referencia a la barra de herramientas
        
        # Botón de mes anterior
        prev_action = QAction("◀ Mes anterior", self)
        prev_action.triggered.connect(self.previous_month)
        toolbar.addAction(prev_action)
        
        # Botón de mes siguiente
        next_action = QAction("Mes siguiente ▶", self)
        next_action.triggered.connect(self.next_month)
        toolbar.addAction(next_action)
        
        # Selector de mes
        self.month_combo = QComboBox()
        self.month_combo.addItems([
            "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
            "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
        ])
        self.month_combo.setCurrentIndex(self.current_month - 1)
        self.month_combo.currentIndexChanged.connect(self.on_month_selected)
        toolbar.addWidget(self.month_combo)
        
        # Selector de año
        self.year_spin = QSpinBox()
        self.year_spin.setRange(1900, 2100)
        self.year_spin.setValue(self.current_year)
        self.year_spin.valueChanged.connect(self.on_year_selected)
        toolbar.addWidget(self.year_spin)
        
        # Botón de hoy
        today_action = QAction("Hoy", self)
        today_action.triggered.connect(self.go_to_today)
        toolbar.addAction(today_action)
        
        toolbar.addSeparator()
        
        # Guardar referencia a la barra de herramientas
        self.toolbar = toolbar
        
        # Botón para cambiar entre vistas
        self.toggle_view_action = QAction('Vista Anual', self)
        self.toggle_view_action.triggered.connect(self.toggle_view)
        toolbar.addAction(self.toggle_view_action)
        
        # Botón para abrir en navegador
        self.view_in_browser_action = QAction('Abrir en Navegador', self)
        self.view_in_browser_action.triggered.connect(self.view_in_browser)
        toolbar.addAction(self.view_in_browser_action)
        
        # Botón de orientación
        self.orientation_action = QAction("Vertical", self)
        self.orientation_action.triggered.connect(self.toggle_orientation)
        toolbar.addAction(self.orientation_action)
        
        toolbar.addSeparator()
        
        # Botón de imprimir
        print_action = QAction("Imprimir", self)
        print_action.triggered.connect(self.print_calendar)
        toolbar.addAction(print_action)
        
        # Botón de exportar a PDF
        pdf_action = QAction("Exportar PDF", self)
        pdf_action.triggered.connect(self.export_to_pdf)
        toolbar.addAction(pdf_action)
    
    def ensure_temp_dir(self):
        """Asegura que el directorio temporal exista y sea accesible."""
        try:
            # Obtener la ruta del directorio del script
            script_dir = os.path.dirname(os.path.abspath(__file__))
            if not script_dir:
                raise RuntimeError("No se pudo determinar el directorio del script")

            temp_dir = os.path.join(script_dir, 'temp')

            # Crear el directorio si no existe
            if not os.path.exists(temp_dir):
                os.makedirs(temp_dir, exist_ok=True)
            elif not os.path.isdir(temp_dir):
                raise NotADirectoryError(f"La ruta existe pero no es un directorio: {temp_dir}")

            # Verificar permisos de escritura
            test_file = os.path.join(temp_dir, 'test_write.tmp')
            with open(test_file, 'w') as f:
                f.write('test')
            os.remove(test_file)

            return temp_dir

        except Exception as e:
            raise RuntimeError(f"Error al acceder al directorio temporal: {str(e)}") from e

    def create_temp_html_file(self, html_content):
        """Crea un archivo temporal con el contenido HTML proporcionado."""
        if not html_content or not isinstance(html_content, str):
            raise ValueError("El contenido HTML debe ser una cadena no vacía")

        try:
            # Usar el módulo tempfile para una gestión más segura
            import tempfile

            # Crear archivo temporal con eliminación automática cuando sea posible
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                                           suffix='.html', delete=False) as temp_file:
                temp_file.write(html_content)
                temp_file_path = temp_file.name

            # Verificar que el archivo se creó correctamente
            if not os.path.exists(temp_file_path):
                raise IOError(f"No se pudo crear el archivo temporal: {temp_file_path}")

            # Verificar que el archivo tiene contenido
            if os.path.getsize(temp_file_path) == 0:
                os.unlink(temp_file_path)  # Limpiar archivo vacío
                raise IOError(f"El archivo temporal está vacío: {temp_file_path}")

            # Almacenar la referencia para limpieza posterior
            if not hasattr(self, '_temp_files'):
                self._temp_files = []
            self._temp_files.append(temp_file_path)

            return os.path.abspath(temp_file_path)

        except Exception as e:
            raise RuntimeError(f"Error al crear archivo temporal: {str(e)}") from e
    
    def update_calendar(self):
        """Actualiza el calendario mostrado."""
        print("[DEBUG] update_calendar called")
        # Asegurarse de que el visor de texto esté listo
        if not hasattr(self, 'text_browser') or not self.text_browser:
            print("[DEBUG] text_browser not ready")
            return

        try:
            # Generar el contenido HTML
            print(f"[DEBUG] Generating calendar for view: {self.current_view}")
            logging.info("Generando calendario: vista=%s mes=%s anio=%s",
                         self.current_view, self.current_month, self.current_year)
            if self.current_view == 'yearly':
                html_content = self.generate_yearly_calendar()
            else:
                html_content = self.generate_monthly_calendar()
            print(f"[DEBUG] HTML content length: {len(html_content)}")

            # Mostrar un mensaje de carga
            if hasattr(self, 'statusBar'):
                month_name = calendar.month_name[self.current_month]
                status_msg = f"Preparando {month_name} {self.current_year}..."
                self.statusBar().showMessage(status_msg)

            # Cargar el contenido HTML directamente
            print("\n=== Cargando HTML directamente ===")
            print(f"HTML length: {len(html_content)}")
            print(f"HTML preview: {html_content[:500]}...")

            try:
                # Cargar el contenido HTML en el visor de texto
                print("[DEBUG] Calling setHtml on text_browser")
                self.text_browser.setHtml(html_content)
                self.current_html = html_content

                # Forzar un redibujado
                print("[DEBUG] Updating text browser")
                self.text_browser.update()
                QApplication.processEvents()

                # Verificar el estado después de cargar
                print(f"[DEBUG] Text browser visible: {self.text_browser.isVisible()}")
                print(f"[DEBUG] Text browser size: {self.text_browser.size()}")

            except Exception as e:
                print(f"[DEBUG] Exception during loading: {e}")
                raise

            # Actualizar la barra de estado
            if hasattr(self, 'statusBar'):
                month_name = calendar.month_name[self.current_month]
                status_msg = f"Mostrando {month_name} {self.current_year} | Vista: {'Anual' if self.current_view == 'yearly' else 'Mensual'}"
                self.statusBar().showMessage(status_msg)
            logging.info("Calendario mostrado: %s %s (%s)",
                         self.current_year, self.current_month, self.current_view)

        except Exception as e:
            error_msg = f"Error al actualizar el calendario: {str(e)}"
            print("\n!!! ERROR !!!")
            print(error_msg)
            logging.error("Error actualizando calendario: %s", error_msg)
            import traceback
            traceback.print_exc()

            # Mostrar un mensaje de error más detallado
            if hasattr(self, 'text_browser'):
                self.text_browser.setHtml(f"""
                    <html>
                    <head>
                        <style>
                            body {{
                                font-family: Arial, sans-serif;
                                padding: 20px;
                                color: #333;
                                line-height: 1.6;
                            }}
                            .error {{
                                background-color: #ffebee;
                                border-left: 5px solid #f44336;
                                padding: 15px;
                                margin: 10px 0;
                            }}
                            pre {{
                                background: #f5f5f5;
                                padding: 10px;
                                border-radius: 4px;
                                overflow-x: auto;
                                font-size: 12px;
                            }}
                        </style>
                    </head>
                    <body>
                        <h2>Error al cargar el calendario</h2>
                        <div class="error">
                            <p><strong>Error:</strong> {error_msg}</p>
                            <p>Por favor, verifica la consola para más detalles.</p>
                        </div>
                        <h3>Detalles técnicos:</h3>
                        <pre>{traceback.format_exc()}</pre>
                    </body>
                    </html>
                """)

            if hasattr(self, 'statusBar'):
                self.statusBar().showMessage(f"Error: {str(e)}")

            # Re-lanzar la excepción para que pueda ser manejada por los métodos que llaman a esta función
            raise
    
    def get_template_path(self):
        """Obtiene la ruta de la plantilla según la vista y orientación actual."""
        try:
            # Obtener el nombre del archivo de plantilla
            view_type = 'yearly' if self.current_view == 'yearly' else 'monthly'
            orientation = 'horizontal' if self.orientation == 'horizontal' else 'portrait'
            filename = f"{view_type}_calendar_template_{orientation}.html"
            
            # Obtener el directorio base de la aplicación
            base_dir = os.path.dirname(os.path.abspath(__file__))

            # Lista de ubicaciones posibles para las plantillas
            possible_paths = [
                os.path.join(base_dir, 'templates', filename),             # Segunda opción
                os.path.join(base_dir, 'templates_originales', filename),  # Primera opción
                              
            ]

            # Buscar la primera ruta que exista
            for path in possible_paths:
                if os.path.exists(path):
                    return os.path.abspath(path)
            
            # Si no se encuentra en ninguna ubicación, lanzar un error con detalles
            error_msg = (
                f"No se pudo encontrar la plantilla '{filename}'.\n"
                f"Buscado en las siguientes ubicaciones:\n"
            )
            for path in possible_paths:
                abs_path = os.path.abspath(path)
                exists = "[EXISTE]" if os.path.exists(path) else "[NO EXISTE]"
                error_msg += f"- {abs_path} {exists}\n"
                
            # Crear directorio de plantillas si no existe
            templates_dir = os.path.join(base_dir, 'templates')
            if not os.path.exists(templates_dir):
                os.makedirs(templates_dir, exist_ok=True)
                error_msg += f"\nSe ha creado el directorio: {templates_dir}\n"
                error_msg += "Por favor, asegúrate de copiar los archivos de plantilla en esta ubicación."
            
            raise FileNotFoundError(error_msg)
            
        except Exception as e:
            error_msg = f"Error al buscar la plantilla: {str(e)}"
            print(f"\n!!! ERROR: {error_msg}")
            import traceback
            traceback.print_exc()
            raise

    def generate_monthly_calendar(self):
        """Genera el HTML para el calendario mensual."""
        try:
            print("[DEBUG] generate_monthly_calendar called")
            # Obtener la plantilla primero para asegurarnos de que existe
            template_path = self.get_template_path()
            print(f"[DEBUG] Template path: {template_path}")

            # Inicializar el calendario
            cal = calendar.Calendar()
            today = datetime.date.today()
            month_days = cal.monthdays2calendar(self.current_year, self.current_month)
            
            # Generar HTML para las semanas
            weeks_html = []
            for week_num, week in enumerate(month_days, 1):
                week_html = ['<tr>']
                for day, weekday in week:
                    day_classes = []
                    day_content = ''
                    
                    if day != 0:
                        date = datetime.date(self.current_year, self.current_month, day)
                        is_today = (date == today)
                        is_weekend = (weekday >= 5)  # 5 = Sábado, 6 = Domingo
                        
                        # Verificar si es festivo
                        holiday_key = (self.current_month, day)
                        is_holiday = holiday_key in self.holidays
                        holiday_name = self.holidays.get(holiday_key, '')
                        
                        if is_weekend:
                            day_classes.append('weekend')
                        if is_today:
                            day_classes.append('today')
                        if is_holiday:
                            day_classes.append('holiday')
                        
                        day_content = f'<div class="day-number">{day}</div>'
                        
                        if is_holiday:
                            day_content += f'<div class="holiday-name">{holiday_name}</div>'
                        
                        day_content += '<div class="notes-area"></div>'
                    
                    # Crear la celda del día
                    class_attr = f' class="{" ".join(day_classes)}"' if day_classes else ''
                    week_html.append(f'<td{class_attr}>{day_content}</td>')
                
                week_html.append('</tr>')
                weeks_html.append(''.join(week_html))

            # Contexto para la plantilla
            month_name_es = [
                'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
                'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre'
            ][self.current_month - 1]

            context = {
                'MONTH_YEAR': f"{month_name_es} {self.current_year}",
                'CALENDAR_BODY': '\n'.join(weeks_html),
                'CURRENT_DATE': datetime.datetime.now().strftime('%d/%m/%Y')
            }

            # Renderizar la plantilla
            result = TemplateEngine.render_template(template_path, context)

            return result
            
        except Exception as e:
            error_msg = f"Error al generar el calendario: {str(e)}"
            print("\n!!! ERROR AL GENERAR EL CALENDARIO !!!")
            print(error_msg)
            import traceback
            traceback.print_exc()
            
            # Devolver una página de error detallada
            return f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>Error en el calendario</title>
                <style>
                    body {{ 
                        font-family: Arial, sans-serif; 
                        line-height: 1.6; 
                        margin: 20px; 
                        color: #333;
                    }}
                    .error {{ 
                        background-color: #ffebee; 
                        border-left: 5px solid #f44336; 
                        padding: 20px; 
                        margin: 20px 0;
                    }}
                    h1 {{ color: #d32f2f; }}
                    pre {{ 
                        background: #f5f5f5; 
                        padding: 10px; 
                        border-radius: 4px; 
                        overflow-x: auto;
                    }}
                </style>
            </head>
            <body>
                <h1>Error al generar el calendario</h1>
                <div class="error">
                    <p><strong>Error:</strong> {str(e)}</p>
                    <p>Por favor, verifica la consola para más detalles.</p>
                </div>
                <h2>Detalles técnicos:</h2>
                <pre>{traceback.format_exc()}</pre>
            </body>
            </html>
            """
    
    def generate_yearly_calendar(self):
        """Genera el HTML para el calendario anual."""
        cal = calendar.Calendar()
        today = datetime.date.today()

        # Generar contenido para dos semestres
        semesters_html = []

        # Primer semestre: Enero - Junio
        first_semester_html = self._generate_semester_html(1, 6, cal, today)
        semesters_html.append(first_semester_html)

        # Segundo semestre: Julio - Diciembre
        second_semester_html = self._generate_semester_html(7, 12, cal, today)
        semesters_html.append(second_semester_html)

        # Unir los semestres
        semesters_content = '\n'.join(semesters_html)

        # Contexto para la plantilla
        context = {
            'YEAR': self.current_year,
            'SEMESTERS_CONTENT': semesters_content
        }

        # Obtener la ruta de la plantilla
        template_path = self.get_template_path()

        # Renderizar la plantilla
        return TemplateEngine.render_template(template_path, context)

    def _generate_semester_html(self, start_month, end_month, cal, today):
        """Genera el HTML para un semestre (6 meses)."""
        months_html = []

        for month in range(start_month, end_month + 1):
            month_days = cal.monthdays2calendar(self.current_year, month)
            weeks_html = []

            # Generar semanas del mes
            for week in month_days:
                week_html = []
                for day, weekday in week:
                    day_classes = []
                    day_content = ''

                    if day != 0:
                        date = datetime.date(self.current_year, month, day)
                        is_today = (date == today)
                        is_weekend = (weekday >= 5)  # 5 = Sábado, 6 = Domingo

                        # Verificar si es festivo
                        holiday_key = (month, day)
                        is_holiday = holiday_key in self.holidays
                        holiday_name = self.holidays.get(holiday_key, '')

                        if is_weekend:
                            day_classes.append('weekend')
                        if is_today:
                            day_classes.append('today')
                        if is_holiday:
                            day_classes.append('holiday')

                        day_content = f'<div class="day-number">{day}</div>'

                        if is_holiday and holiday_name:
                            day_content += f'<div class="holiday-name">{holiday_name}</div>'

                    # Crear la celda del día
                    class_attr = f' class="{" ".join(day_classes)}"' if day_classes else ''
                    week_html.append(f'<td{class_attr}>{day_content}</td>')

                weeks_html.append(f'<tr>{"".join(week_html)}</tr>')

            # Crear tabla del mes
            month_name = calendar.month_name[month]
            month_html = f'''
            <table class="month-table">
                <thead>
                    <tr>
                        <th class="month-header" colspan="7">{month_name}</th>
                    </tr>
                    <tr>
                        <th class="day-header">L</th>
                        <th class="day-header">M</th>
                        <th class="day-header">X</th>
                        <th class="day-header">J</th>
                        <th class="day-header">V</th>
                        <th class="day-header">S</th>
                        <th class="day-header">D</th>
                    </tr>
                </thead>
                <tbody>
                    {"".join(weeks_html)}
                </tbody>
            </table>
            '''
            months_html.append(month_html)

        # Unir los meses en un semestre
        semester_html = f'''
        <div class="semester">
            {"".join(months_html)}
        </div>
        '''

        return semester_html
    
    def _generate_month_html(self, month):
        """Genera el HTML para un mes específico."""
        cal = calendar.monthcalendar(self.current_year, month)
        month_name = calendar.month_name[month]
        
        # Obtener los días festivos de este mes
        month_holidays = {}
        if HOLIDAYS_AVAILABLE:
            for date_obj, name in self.holidays.items():
                if date_obj.month == month:
                    month_holidays[date_obj.day] = name
        
        # Generar las filas del calendario
        weeks = []
        for week in cal:
            week_html = "<tr>"
            for i, day in enumerate(week):
                day_classes = []
                if day == 0:
                    week_html += '<td class="other-month"></td>'
                    continue
                
                # Verificar si es fin de semana
                if i >= 5:  # Sábado o domingo
                    day_classes.append("weekend")
                
                # Verificar si es hoy
                today = datetime.datetime.now()
                if (day == today.day and month == today.month and 
                    self.current_year == today.year):
                    day_classes.append("today")
                
                # Verificar si es festivo
                holiday_name = month_holidays.get(day)
                if holiday_name:
                    day_classes.append("holiday")
                
                # Construir el HTML del día
                day_class = f' class={" ".join(day_classes)}' if day_classes else ''
                week_html += f'<td{day_class}>'
                week_html += f'<div class="day-number">{day}</div>'
                
                if holiday_name:
                    week_html += f'<div class="holiday-name">{holiday_name}</div>'
                
                week_html += '</td>'
            
            week_html += "</tr>"
            weeks.append(week_html)
        
        # Unir todas las semanas
        weeks_html = "\n".join(weeks)
        
        # Cabecera de la tabla
        header = ""
        for day in ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]:
            header += f'<th>{day}</th>'
        
        return f"""
        <div class="month">
            <div class="month-title">{month_name}</div>
            <table class="month">
                <tr>{header}</tr>
                {weeks_html}
            </table>
        </div>
        """
    
    def toggle_orientation(self):
        """Cambia entre orientación vertical y horizontal."""
        self.orientation = 'horizontal' if self.orientation == 'portrait' else 'portrait'
        self.is_portrait = self.orientation == 'portrait'
        self.orientation_action.setText("Vertical" if self.orientation == 'portrait' else "Horizontal")
        self.update_calendar()
    
    def toggle_view(self):
        """Cambia entre vista mensual y anual."""
        self.current_view = 'yearly' if self.current_view == 'monthly' else 'monthly'
        if hasattr(self, 'toggle_view_action'):
            self.toggle_view_action.setText("Vista Mensual" if self.current_view == 'monthly' else "Vista Anual")
        self.update_calendar()
    
    def previous_month(self):
        """Navega al mes anterior."""
        if self.current_month > 1:
            self.current_month -= 1
        else:
            self.current_month = 12
            self.current_year -= 1
        self.update_ui()
    
    def next_month(self):
        """Navega al mes siguiente."""
        if self.current_month < 12:
            self.current_month += 1
        else:
            self.current_month = 1
            self.current_year += 1
        self.update_ui()
    
    def on_month_selected(self, index):
        """Maneja el cambio de mes en el selector."""
        self.current_month = index + 1
        self.update_calendar()
    
    def on_year_selected(self, year):
        """Maneja el cambio de año en el selector."""
        self.current_year = year
        if HOLIDAYS_AVAILABLE:
            self.holidays = get_holidays_for_region(self.current_year, 'galicia')
        self.update_calendar()
    
    def go_to_today(self):
        """Vuelve al mes y año actuales."""
        today = datetime.datetime.now()
        self.current_year = today.year
        self.current_month = today.month
        self.update_ui()
    
    def update_ui(self):
        """Actualiza los controles de la interfaz."""
        self.month_combo.setCurrentIndex(self.current_month - 1)
        self.year_spin.setValue(self.current_year)
        self.update_calendar()
    
    def print_calendar(self):
        """Abre el diálogo de impresión."""
        printer = QPrinter(QPrinter.HighResolution)
        printer.setPageSize(QPrinter.A4)
        printer.setOrientation(
            QPrinter.Portrait if self.is_portrait else QPrinter.Landscape
        )

        dialog = QPrintDialog(printer, self)
        if dialog.exec_() == QPrintDialog.Accepted:
            self.text_browser.print(printer)
    
    def print_finished(self, success):
        """Maneja la finalización de la impresión."""
        if not success:
            QMessageBox.warning(
                self, 
                "Error", 
                "No se pudo completar la impresión."
            )
    
    def export_to_pdf(self):
        """Exporta el calendario a un archivo PDF."""
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar como PDF",
            f"calendario_{self.current_year}_{self.current_month:02d}.pdf",
            "Archivos PDF (*.pdf)"
        )

        if file_name:
            if not file_name.endswith('.pdf'):
                file_name += '.pdf'

            printer = QPrinter(QPrinter.HighResolution)
            printer.setOutputFormat(QPrinter.PdfFormat)
            printer.setOutputFileName(file_name)
            printer.setPageSize(QPrinter.A4)
            printer.setOrientation(
                QPrinter.Portrait if self.is_portrait else QPrinter.Landscape
            )

            self.text_browser.print(printer)
            self.pdf_export_finished(True, file_name)
    
    def pdf_export_finished(self, success, file_path):
        """Maneja la finalización de la exportación a PDF."""
        if success:
            QMessageBox.information(
                self,
                "Exportación exitosa",
                f"El calendario se ha guardado en:\n{file_path}"
            )
        else:
            QMessageBox.warning(
                self,
                "Error",
                "No se pudo guardar el archivo PDF."
            )
    
    def closeEvent(self, event):
        """Maneja el cierre de la aplicación."""
        # Limpiar archivos temporales
        try:
            if hasattr(self, '_temp_files') and self._temp_files:
                for temp_file in self._temp_files:
                    try:
                        if os.path.exists(temp_file):
                            os.unlink(temp_file)
                    except Exception:
                        pass  # Silently ignore cleanup errors
                self._temp_files.clear()
        except Exception:
            pass  # Silently ignore cleanup errors

        event.accept()


def main():
    """Función principal para ejecutar la aplicación."""
    try:
        # Configuración de alta resolución debe ir antes de crear QApplication
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
        
        # Configurar la aplicación
        app = QApplication(sys.argv)
        app.setApplicationName(APP_NAME)
        app.setApplicationVersion(APP_VERSION)
        
        # Configurar el estilo de la aplicación
        app.setStyle('Fusion')

        # Crear y mostrar la ventana principal
        window = CalendarViewer()
        window.show()

        # Ejecutar el bucle de eventos
        sys.exit(app.exec_())

    except Exception as e:
        logging.error("Error fatal en main: %s", e, exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main() or 0)
