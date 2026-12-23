import json
import logging
import os
import re
import shutil
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

import requests

from PyQt5.QtCore import (
    QDateTime, QMarginsF, QPoint, QSize, Qt, QTimer, QUrl,
)
from PyQt5.QtGui import (
    QDesktopServices, QIcon, QKeySequence, QPageLayout, QPageSize,
    QPainter, QPixmap, QRegion, QTextCursor,
)
from PyQt5.QtWebEngineWidgets import (
    QWebEngineDownloadItem, QWebEnginePage, QWebEngineProfile,
    QWebEngineSettings, QWebEngineView,
)
from PyQt5.QtWidgets import (
    QAction, QApplication, QDialog, QDialogButtonBox, QDockWidget,
    QFileDialog, QHeaderView, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
    QPlainTextEdit, QPushButton, QShortcut, QStyle, QTabBar, QTableWidget,
    QTableWidgetItem, QTabWidget, QToolBar, QToolButton, QVBoxLayout, QWidget,
)

# Carpeta de la app: junto al .py, o la del .exe si el launcher pasa APP_DIR
APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".pyqt_browser")
SESSIONS_DIR = os.path.join(CONFIG_DIR, "sessions")
LOG_DIR = APP_DIR
LOG_FILE = os.path.join(LOG_DIR, "browser.log")
HISTORY_FILE = os.path.join(os.path.expanduser("~"), ".web_browser_history.json")
MAX_HISTORY_ENTRIES = 100
PDF_CACHE_DIR = os.path.join(CONFIG_DIR, "pdf_cache")

SUSPEND_PAGE_HTML = """
<html><body style="background-color:#f0f0f0;display:flex;justify-content:center;align-items:center;height:100vh;margin:0;">
    <div style="text-align:center;padding:20px;background:white;border-radius:8px;box-shadow:0 2px 10px rgba(0,0,0,0.1);">
        <h2 style="color:#333;">Pestaña en pausa</h2>
        <p style="color:#666;margin-bottom:20px;">Esta pestaña está inactiva para ahorrar recursos.</p>
        <button onclick="window.location.href='resume:tab'"
                style="padding:10px 20px;background:#4CAF50;color:white;border:none;border-radius:4px;cursor:pointer;font-size:16px;">
            Reanudar pestaña
        </button>
    </div>
</body></html>
"""

ICON_FILENAME = "icono-webbrowser.ico"


def find_icon_path():
    """Localiza el .ico junto al script, al ejecutable o en _MEIPASS."""
    candidates = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), ICON_FILENAME),
        os.path.join(os.path.dirname(sys.executable), ICON_FILENAME),
    ]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.insert(0, os.path.join(meipass, ICON_FILENAME))
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


class SessionManagerDialog(QDialog):
    """Diálogo para gestionar las sesiones guardadas."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_browser = parent
        self.setWindowTitle("Gestor de Sesiones")
        self.setMinimumSize(500, 400)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Sesiones guardadas:"))

        self.sessions_list = QListWidget()
        self.sessions_list.itemDoubleClicked.connect(self.load_selected_session)
        layout.addWidget(self.sessions_list)

        buttons = QHBoxLayout()
        load_btn = QPushButton("Cargar")
        load_btn.clicked.connect(self.load_selected_session)
        save_btn = QPushButton("Guardar como...")
        save_btn.clicked.connect(self.save_current_session)
        delete_btn = QPushButton("Eliminar")
        delete_btn.clicked.connect(self.delete_selected_session)
        close_btn = QPushButton("Cerrar")
        close_btn.clicked.connect(self.accept)
        for btn in (load_btn, save_btn, delete_btn):
            buttons.addWidget(btn)
        buttons.addStretch()
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

        self.refresh_sessions()

    def refresh_sessions(self):
        """Recarga la lista de sesiones guardadas."""
        self.sessions_list.clear()
        os.makedirs(SESSIONS_DIR, exist_ok=True)

        sessions = []
        for filename in os.listdir(SESSIONS_DIR):
            if not filename.endswith(".json"):
                continue
            name = os.path.splitext(filename)[0]
            path = os.path.join(SESSIONS_DIR, filename)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if "name" in data and "tabs" in data:
                    sessions.append((
                        name,
                        data.get("timestamp", ""),
                        len(data["tabs"]),
                    ))
            except (OSError, json.JSONDecodeError) as e:
                print(f"Error al leer la sesión {filename}: {e}")

        sessions.sort(key=lambda s: s[1], reverse=True)
        for name, timestamp, tab_count in sessions:
            date_str = (
                QDateTime.fromString(timestamp, Qt.ISODate).toString("dd/MM/yyyy HH:mm")
                if timestamp else "Sin fecha"
            )
            item = QListWidgetItem(f"{name} ({tab_count} pestañas) - {date_str}")
            item.setData(Qt.UserRole, name)
            self.sessions_list.addItem(item)

    def get_selected_session_name(self):
        items = self.sessions_list.selectedItems()
        return items[0].data(Qt.UserRole) if items else None

    def load_selected_session(self):
        name = self.get_selected_session_name()
        if not name:
            QMessageBox.warning(self, "Error", "Selecciona una sesión para cargar.")
            return
        if self.parent_browser:
            self.parent_browser.load_named_session(name)
            self.accept()

    def save_current_session(self):
        if not self.parent_browser or self.parent_browser.tab_widget.count() == 0:
            QMessageBox.warning(self, "Error", "No hay pestañas abiertas para guardar.")
            return

        current = getattr(self.parent_browser, "current_session_name", None)
        default_name = current or f"Sesión {datetime.now():%Y-%m-%d %H%M}"

        name, ok = QInputDialog.getText(
            self, "Guardar Sesión", "Nombre de la sesión:",
            QLineEdit.Normal, default_name,
        )
        if ok and name and self.parent_browser.save_named_session(name):
            self.refresh_sessions()
            QMessageBox.information(
                self, "Éxito", f"Sesión '{name}' guardada correctamente.")

    def delete_selected_session(self):
        name = self.get_selected_session_name()
        if not name:
            QMessageBox.warning(self, "Error", "Selecciona una sesión para eliminar.")
            return

        reply = QMessageBox.question(
            self, "Confirmar eliminación",
            f'¿Eliminar la sesión "{name}"?',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        path = os.path.join(SESSIONS_DIR, f"{name}.json")
        try:
            if os.path.exists(path):
                os.remove(path)
                self.refresh_sessions()
        except OSError as e:
            QMessageBox.critical(self, "Error", f"No se pudo eliminar la sesión: {e}")


class WebPage(QWebEnginePage):
    """Página que desvía la navegación de PDFs y de la acción 'reanudar'."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_browser = None  # instancia de Browser
        self.web_view = None        # WebView que contiene esta página

    def acceptNavigationRequest(self, url, _type, is_main_frame):
        if url.scheme() == "resume":
            if self.web_view is not None:
                self.web_view.resume()
            return False
        if (self.parent_browser is not None and url.isValid()
                and self.parent_browser.is_pdf_url(url.toString())):
            QTimer.singleShot(
                0,
                lambda: self.parent_browser.add_new_tab(
                    url, "PDF Viewer", pdf_viewer=True),
            )
            return False
        return super().acceptNavigationRequest(url, _type, is_main_frame)


class PDFViewer(QWebEngineView):
    """Pestaña que muestra un PDF con el visor integrado de Qt WebEngine."""

    def __init__(self, parent=None):
        super().__init__(parent)
        settings = self.settings()
        settings.setAttribute(QWebEngineSettings.PluginsEnabled, True)
        if hasattr(QWebEngineSettings, "PdfViewerEnabled"):
            settings.setAttribute(QWebEngineSettings.PdfViewerEnabled, True)

    def load_pdf(self, file_path):
        if not os.path.isfile(file_path):
            return False
        self.load(QUrl.fromLocalFile(file_path))
        return True


class WebView(QWebEngineView):
    """Vista web de una pestaña: suspensión, menú contextual y guardado."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_browser = parent

        self._page = WebPage(self)
        self._page.parent_browser = parent
        self._page.web_view = self
        self.setPage(self._page)

        self.suspended = False
        self.last_url = None
        self.original_title = "Nueva pestaña"

        self.loadFinished.connect(self._on_load_finished)
        self.urlChanged.connect(self._on_url_changed)
        self.page().linkHovered.connect(self._on_link_hovered)

    # -- Ciclo de vida de la carga -------------------------------------

    def _on_load_finished(self, success):
        if not success or not self.url().isValid():
            return
        url = self.url().toString()
        # Ignorar URLs internas (página de suspensión, datos, blank)
        if url and not url.startswith(("data:", "about:")):
            self.last_url = url

    def _on_url_changed(self, url):
        if url.scheme() == "resume" and self.suspended:
            self.resume()

    def _on_link_hovered(self, url):
        browser = self.parent_browser
        if browser is not None and url:
            browser.statusBar().showMessage(url)
        elif browser is not None:
            browser.statusBar().clearMessage()

    # -- Suspensión / reanudación --------------------------------------

    def suspend(self):
        """Guarda la URL actual y muestra una página de 'en pausa'."""
        if self.suspended:
            return
        if self.url().isValid():
            url = self.url().toString()
            if not url.startswith("data:"):
                self.last_url = url
        browser = self.parent_browser
        if browser is not None:
            index = browser.tab_widget.indexOf(self)
            if index != -1:
                title = browser.tab_widget.tabText(index)
                if title not in ("Nueva pestaña", "Cargando..."):
                    self.original_title = title
        self.setHtml(SUSPEND_PAGE_HTML)
        self.suspended = True

    def resume(self):
        if not self.suspended or not self.last_url:
            return
        self.suspended = False
        self.setUrl(QUrl(self.last_url))

    # -- Guardar enlace / página ----------------------------------------

    def _save_link(self, url):
        file_name = os.path.basename(url) or f"enlace_{int(time.time())}.html"
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Guardar enlace como",
            os.path.join(self.parent_browser.download_dir, file_name),
            "Todos los archivos (*.*)",
        )
        if not file_path:
            return
        self.parent_browser.download_dir = os.path.dirname(file_path)
        item = self.page().profile().download(QUrl(url))
        item.setPath(file_path)
        item.accept()
        self.parent_browser.statusBar().showMessage(
            f"Descargando {os.path.basename(file_path)}...")

    def _save_page(self):
        title = self.page().title() or "pagina_sin_titulo"
        domain = self.url().host() or ""
        file_name = re.sub(r'[\\/*?:"<>|]', "_", f"{title} [{domain}]")[:100] + ".html"

        file_path, selected_filter = QFileDialog.getSaveFileName(
            self, "Guardar página como",
            os.path.join(self.parent_browser.download_dir, file_name),
            "Página web, completa (*.html);;Solo HTML (*.html);;Texto (*.txt)",
        )
        if not file_path:
            return

        if "Solo HTML" in selected_filter and not file_path.endswith(".html"):
            file_path += ".html"
        elif "*.txt" in selected_filter and not file_path.endswith(".txt"):
            file_path += ".txt"

        self.parent_browser.download_dir = os.path.dirname(file_path)

        if "Solo HTML" in selected_filter:
            save_format = QWebEngineDownloadItem.SingleHtmlSaveFormat
        elif "*.txt" in selected_filter:
            save_format = QWebEngineDownloadItem.MimeHtmlSaveFormat
        else:
            save_format = QWebEngineDownloadItem.CompleteHtmlSaveFormat

        # page().save() dispara downloadRequested en el perfil; el handler
        # de Browser lo reconoce y usa esta ruta en lugar de preguntar.
        self.parent_browser._pending_page_save = (file_path, save_format)
        self.page().save(file_path, save_format)

    # -- Menú contextual y ventanas nuevas -------------------------------

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        selected_text = self.selectedText().strip()
        context_data = self.page().contextMenuData()
        link_url = (
            context_data.linkUrl().toString()
            if context_data and context_data.isValid() else ""
        )

        if link_url:
            link_menu = menu.addMenu("Enlace")
            open_action = link_menu.addAction("Abrir en nueva pestaña")
            main_window = self.window()
            if hasattr(main_window, "add_new_tab"):
                open_action.triggered.connect(
                    lambda: main_window.add_new_tab(QUrl(link_url)))
            menu.addSeparator()

        save_menu = menu.addMenu("Guardar")
        if link_url:
            save_link_action = save_menu.addAction("Guardar enlace como...")
            save_link_action.triggered.connect(lambda: self._save_link(link_url))
            save_menu.addSeparator()
        save_page_action = save_menu.addAction("Guardar página como...")
        save_page_action.triggered.connect(self._save_page)
        menu.addSeparator()

        if self.history().canGoBack():
            menu.addAction("Atrás").triggered.connect(self.back)
        if self.history().canGoForward():
            menu.addAction("Adelante").triggered.connect(self.forward)
        if self.history().canGoBack() or self.history().canGoForward():
            menu.addSeparator()

        if selected_text:
            translate_action = menu.addAction("Traducir con Google")
            translate_action.triggered.connect(
                lambda: self.window().translate_with_google(selected_text))
            menu.addSeparator()

        menu.addAction("Recargar").triggered.connect(self.reload)
        menu.exec_(event.globalPos())

    def createWindow(self, _type):
        """Abre los enlaces con target=_blank en una nueva pestaña."""
        if self.parent_browser is not None:
            return self.parent_browser.add_new_tab()
        return None


class Browser(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setup_logging()
        self.logger.info("Iniciando navegador...")

        self.home_url = "https://www.google.com"
        self.home_title = "Google"

        self.setWindowTitle("Navegador Web")
        self.setGeometry(100, 100, 1024, 768)

        icon_path = find_icon_path()
        if icon_path:
            self.setWindowIcon(QIcon(icon_path))

        # Directorios de trabajo
        os.makedirs(CONFIG_DIR, exist_ok=True)
        os.makedirs(SESSIONS_DIR, exist_ok=True)
        os.makedirs(LOG_DIR, exist_ok=True)

        self.download_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        self.session_file = os.path.join(CONFIG_DIR, "session.json")
        self.history_file = HISTORY_FILE
        self.log_file = LOG_FILE

        self.history = self._read_history_file()
        self.current_session_name = None
        self._pending_page_save = None
        self._pdf_url_cache = {}

        # Perfil de WebEngine compartido por todas las pestañas
        cache_path = os.path.join(os.path.expanduser("~"), ".cache", "pyqt_browser")
        os.makedirs(cache_path, exist_ok=True)
        self.profile = QWebEngineProfile("browser_profile", self)
        self.profile.setCachePath(cache_path)
        self.profile.setPersistentStoragePath(cache_path)
        self.profile.setPersistentCookiesPolicy(QWebEngineProfile.NoPersistentCookies)
        self.profile.setHttpUserAgent(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        )
        self.profile.downloadRequested.connect(self.on_download_requested)

        self.init_ui()
        QTimer.singleShot(500, self._finish_startup)

    # -- Arranque --------------------------------------------------------

    def setup_logging(self):
        os.makedirs(LOG_DIR, exist_ok=True)
        self.logger = logging.getLogger("browser")
        self.logger.setLevel(logging.DEBUG)
        self.logger.propagate = False
        if self.logger.hasHandlers():
            self.logger.handlers.clear()

        formatter = logging.Formatter(
            "[%(asctime)s] [%(levelname)-8s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        file_handler = logging.FileHandler(LOG_FILE, mode="w", encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
        self.logger.info(f"Archivo de registro: {LOG_FILE}")

        import atexit as _atexit_app
        import sys as _sys_app

        _APP_STATE = {"fatal": False}

        def _excepthook_app(exc_type, exc, tb):
            _APP_STATE["fatal"] = True
            self.logger.error("Error fatal no controlado", exc_info=(exc_type, exc, tb))

        _sys_app.excepthook = _excepthook_app

        def _log_shutdown():
            modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
            self.logger.info("Aplicacion cerrada: %s", modo)

        _atexit_app.register(_log_shutdown)

    def _finish_startup(self):
        """Configuración diferida del perfil y arranque de la sesión."""
        try:
            self.profile.setHttpCacheType(QWebEngineProfile.DiskHttpCache)
            self.profile.setHttpCacheMaximumSize(100 * 1024 * 1024)
            settings = self.profile.settings()
            settings.setAttribute(settings.LocalContentCanAccessRemoteUrls, True)
            settings.setAttribute(settings.LocalContentCanAccessFileUrls, True)
            settings.setAttribute(settings.AllowRunningInsecureContent, False)
            settings.setAttribute(settings.PluginsEnabled, True)
        except Exception as e:
            self.logger.error(f"Error configurando el perfil: {e}")

        self.suspend_timer = QTimer(self)
        self.suspend_timer.timeout.connect(self.suspend_inactive_tabs)
        self.suspend_timer.start(30_000)

        QTimer.singleShot(800, self._load_initial_session)
        QTimer.singleShot(1500, self.check_initial_load)
        self.showMaximized()

    def _load_initial_session(self):
        if not os.path.isfile(self.session_file):
            self.add_initial_tab()
            return
        if not self.load_session() and self.tab_widget.count() == 0:
            self.add_initial_tab()

    def add_initial_tab(self):
        if self.tab_widget.count() == 0:
            self.add_new_tab(self.home_url, self.home_title)

    # -- Logging y errores -----------------------------------------------

    def log(self, message, level="info"):
        """Registra un mensaje en el logger, el visor y la consola."""
        level = level.lower()
        numeric = {
            "debug": logging.DEBUG, "info": logging.INFO,
            "warning": logging.WARNING, "error": logging.ERROR,
            "critical": logging.CRITICAL,
        }.get(level, logging.INFO)
        self.logger.log(numeric, str(message))

        entry = f"[{datetime.now():%H:%M:%S}] [{level.upper()}] {message}"
        if hasattr(self, "log_widget") and self.log_widget is not None:
            self.log_widget.appendPlainText(entry)
        if level in ("error", "critical"):
            self.statusBar().showMessage(str(message), 5000)
        print(entry)

    def show_error(self, message, title="Error"):
        self.statusBar().showMessage(f"Error: {message}", 10000)
        self.log(message, "error")
        QMessageBox.critical(self, title, str(message))

    def check_initial_load(self):
        if not self.is_connected():
            self.setWindowTitle("Navegador Web (Modo sin conexión)")

    def is_connected(self):
        for url in ("http://www.google.com", "http://www.cloudflare.com"):
            try:
                urllib.request.urlopen(url, timeout=5)
                return True
            except (urllib.error.URLError, socket.timeout, OSError):
                continue
        return False

    # -- Interfaz ---------------------------------------------------------

    def init_ui(self):
        # Barra de herramientas de navegación
        nav_toolbar = QToolBar("Navegación")
        nav_toolbar.setObjectName("navigationToolbar")
        nav_toolbar.setIconSize(QSize(16, 16))
        self.addToolBar(nav_toolbar)

        style = self.style()
        sp = QStyle.StandardPixmap
        self.back_btn = QAction(style.standardIcon(sp.SP_ArrowBack), "Atrás", self)
        self.back_btn.triggered.connect(self.navigate_back)
        nav_toolbar.addAction(self.back_btn)

        self.forward_btn = QAction(style.standardIcon(sp.SP_ArrowForward), "Adelante", self)
        self.forward_btn.triggered.connect(self.navigate_forward)
        nav_toolbar.addAction(self.forward_btn)

        reload_btn = QAction(style.standardIcon(sp.SP_BrowserReload), "Recargar", self)
        reload_btn.triggered.connect(self.reload_page)
        nav_toolbar.addAction(reload_btn)

        nav_toolbar.addSeparator()

        history_btn = QAction(style.standardIcon(sp.SP_ComputerIcon), "Historial", self)
        history_btn.triggered.connect(self.show_history)
        nav_toolbar.addAction(history_btn)

        shot_btn = QAction(style.standardIcon(sp.SP_DesktopIcon), "Capturar área visible", self)
        shot_btn.triggered.connect(lambda: self.take_screenshot(full_page=False))
        nav_toolbar.addAction(shot_btn)

        full_btn = QAction(style.standardIcon(sp.SP_FileDialogDetailedView), "Capturar página completa", self)
        full_btn.triggered.connect(lambda: self.take_screenshot(full_page=True))
        nav_toolbar.addAction(full_btn)

        pdf_btn = QAction(style.standardIcon(sp.SP_FileDialogContentsView), "Guardar como PDF", self)
        pdf_btn.triggered.connect(self.export_to_pdf)
        nav_toolbar.addAction(pdf_btn)

        nav_toolbar.addSeparator()

        sessions_btn = QAction(QIcon.fromTheme("document-open-recent"), "Sesiones", self)
        sessions_btn.triggered.connect(self.manage_sessions)
        nav_toolbar.addAction(sessions_btn)

        nav_toolbar.addSeparator()

        # Barra de direcciones
        self.url_bar = QLineEdit()
        self.url_bar.returnPressed.connect(self.navigate_to_url)
        nav_toolbar.addWidget(self.url_bar)

        go_btn = QAction("Ir", self)
        go_btn.triggered.connect(
            lambda: self.navigate_to_url(self.url_bar.text()))
        nav_toolbar.addAction(go_btn)

        # Pestañas
        self.tab_widget = QTabWidget()
        self.tab_widget.setTabsClosable(True)
        self.tab_widget.setMovable(True)
        self.tab_widget.setDocumentMode(True)
        self.tab_widget.tabCloseRequested.connect(self.close_tab)
        self.tab_widget.currentChanged.connect(self.tab_changed)
        self.tab_widget.tabBar().tabBarDoubleClicked.connect(self.tab_title_double_clicked)
        self.tab_widget.tabBar().setContextMenuPolicy(Qt.CustomContextMenu)
        self.tab_widget.tabBar().customContextMenuRequested.connect(self.show_tab_context_menu)
        self.tab_widget.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #c0c0c0;
                top: 1px;
                background: white;
            }
            QTabBar::tab {
                background: #f0f0f0;
                border: 1px solid #c0c0c0;
                padding: 5px 10px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background: white;
                border-bottom-color: white;
            }
        """)

        # Widget central
        central_widget = QWidget()
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(nav_toolbar)
        layout.addWidget(self.tab_widget)
        self.setCentralWidget(central_widget)

        # Barra de estado
        self.statusBar().showMessage("Listo")

        # Visor de registro (dock inferior, oculto por defecto)
        self.log_dock = QDockWidget("Registro de la aplicación", self)
        self.log_dock.setAllowedAreas(Qt.BottomDockWidgetArea | Qt.TopDockWidgetArea)
        log_container = QWidget()
        log_layout = QVBoxLayout(log_container)
        log_layout.setContentsMargins(0, 0, 0, 0)
        self.log_widget = QPlainTextEdit()
        self.log_widget.setReadOnly(True)
        self.log_widget.setStyleSheet("""
            QPlainTextEdit {
                background-color: #2b2b2b;
                color: #f0f0f0;
                font-family: 'Consolas', 'Monospace';
                font-size: 12px;
                border: 1px solid #444;
                padding: 5px;
            }
        """)
        clear_btn = QPushButton("Limpiar registro")
        clear_btn.clicked.connect(self.clear_logs)
        log_layout.addWidget(self.log_widget)
        log_layout.addWidget(clear_btn)
        self.log_dock.setWidget(log_container)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.log_dock)
        self.log_dock.hide()

        self.create_window_menu()

        # Atajos adicionales que no están en los menús
        QShortcut(QKeySequence("Ctrl+Tab"), self).activated.connect(self.next_tab)
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self).activated.connect(self.previous_tab)
        QShortcut(QKeySequence("Ctrl+Shift+L"), self).activated.connect(self.toggle_log_viewer)

    def create_window_menu(self):
        menubar = self.menuBar()

        def add(menu, text, slot, shortcut=None):
            action = QAction(text, self)
            if isinstance(shortcut, (list, tuple)):
                action.setShortcuts(list(shortcut))
            elif shortcut:
                action.setShortcut(shortcut)
            action.triggered.connect(slot)
            menu.addAction(action)
            return action

        def page_action(action_enum):
            return lambda: self._page_action(action_enum)

        # -- Archivo ----------------------------------------------------
        file_menu = menubar.addMenu("&Archivo")
        add(file_menu, "Nueva pestaña", self.add_new_tab, "Ctrl+T")
        add(file_menu, "Nueva ventana", lambda: Browser(), "Ctrl+N")
        file_menu.addSeparator()
        add(file_menu, "Cerrar pestaña", self.close_current_tab, ["Ctrl+W", "Shift+F4"])
        add(file_menu, "Cerrar ventana", self.close, "Alt+F4")

        # -- Editar -----------------------------------------------------
        edit_menu = menubar.addMenu("&Editar")
        add(edit_menu, "Cortar", page_action(QWebEnginePage.Cut), "Ctrl+X")
        add(edit_menu, "Copiar", page_action(QWebEnginePage.Copy), "Ctrl+C")
        add(edit_menu, "Pegar", page_action(QWebEnginePage.Paste), "Ctrl+V")
        edit_menu.addSeparator()
        add(edit_menu, "Seleccionar todo", page_action(QWebEnginePage.SelectAll), "Ctrl+A")
        edit_menu.addSeparator()
        add(edit_menu, "Buscar en la página", self.show_find_dialog, "Ctrl+F")

        # -- Ver ---------------------------------------------------------
        view_menu = menubar.addMenu("&Ver")
        add(view_menu, "Recargar", self.reload_page, ["F5", "Ctrl+R"])
        add(view_menu, "Detener", self.stop_loading, "Esc")
        view_menu.addSeparator()
        add(view_menu, "Acercar", self.zoom_in, "Ctrl++")
        add(view_menu, "Alejar", self.zoom_out, "Ctrl+-")
        add(view_menu, "Tamaño normal", self.reset_zoom, "Ctrl+0")
        view_menu.addSeparator()
        add(view_menu, "Pantalla completa", self.toggle_fullscreen, "F11")

        # -- Navegación ---------------------------------------------------
        nav_menu = menubar.addMenu("&Navegación")
        add(nav_menu, "Atrás", self.navigate_back, "Alt+Left")
        add(nav_menu, "Adelante", self.navigate_forward, "Alt+Right")
        add(nav_menu, "Inicio", self.navigate_home, "Alt+Home")
        nav_menu.addSeparator()
        add(nav_menu, "Ir a la barra de direcciones", self.focus_url_bar, ["Ctrl+L", "F6"])

        # -- Herramientas -------------------------------------------------
        tools_menu = menubar.addMenu("&Herramientas")
        add(tools_menu, "Historial", self.show_history, "Ctrl+H")

        capture_menu = tools_menu.addMenu("Capturas")
        add(capture_menu, "Capturar área visible",
            lambda: self.take_screenshot(full_page=False), "Ctrl+Shift+S")
        add(capture_menu, "Capturar página completa",
            lambda: self.take_screenshot(full_page=True), "Ctrl+Alt+S")

        add(tools_menu, "Guardar como PDF", self.export_to_pdf, "Ctrl+P")
        tools_menu.addSeparator()
        add(tools_menu, "Gestionar sesiones", self.manage_sessions)
        tools_menu.addSeparator()
        add(tools_menu, "Mostrar/ocultar registro", self.toggle_log_viewer, "Ctrl+Shift+L")
        add(tools_menu, "Limpiar registro", self.clear_logs)
        add(tools_menu, "Abrir archivo de registro", self.open_log_file)

        # -- Ayuda ---------------------------------------------------------
        help_menu = menubar.addMenu("A&yuda")
        add(help_menu, "Acerca de...", self.show_about)

    def _page_action(self, action):
        browser = self.current_browser()
        if browser is not None:
            browser.page().triggerAction(action)

    def stop_loading(self):
        browser = self.current_browser()
        if browser is not None:
            browser.stop()

    # -- Pestañas ---------------------------------------------------------

    def current_browser(self):
        if getattr(self, "tab_widget", None) is None:
            return None
        return self.tab_widget.currentWidget()

    def add_new_tab(self, url=None, title="Nueva pestaña", background=False, pdf_viewer=False):
        # Nota: QAction.triggered puede pasar un bool en `url`; `not url` lo cubre.
        if not url or (isinstance(url, str) and not url.strip()) \
                or (hasattr(url, "isEmpty") and url.isEmpty()):
            url = QUrl(self.home_url)
            title = self.home_title
        elif isinstance(url, str):
            url = QUrl(url)

        if not url.isValid() or url.toString() == "about:blank":
            url = QUrl(self.home_url)
            title = self.home_title

        if not pdf_viewer and url.isValid() and self.is_pdf_url(url.toString()):
            return self._load_tab_content(url, title, force_pdf=True)

        if background:
            QTimer.singleShot(
                100, lambda: self._load_tab_content(url, title, force_pdf=pdf_viewer))
            return None
        return self._load_tab_content(url, title, force_pdf=pdf_viewer)

    @staticmethod
    def _title_from_url(url):
        if url.host():
            return url.host().replace("www.", "").capitalize()
        return "Nueva pestaña"

    def _load_tab_content(self, url, title, force_pdf=False):
        if url is not None and url.isValid() \
                and (force_pdf or self.is_pdf_url(url.toString())):
            if url.isLocalFile():
                if self._open_pdf_in_viewer(url.toLocalFile(), title):
                    return None
            else:
                loading_msg = QMessageBox(
                    QMessageBox.Information, "Cargando PDF",
                    "Descargando el archivo PDF, por favor espere...",
                    QMessageBox.NoButton, self,
                )
                loading_msg.setModal(True)
                loading_msg.show()
                QTimer.singleShot(
                    100,
                    lambda: self._handle_remote_pdf(url.toString(), title, loading_msg),
                )
                return None
        return self._create_web_tab(url, title)

    def _create_web_tab(self, url, title):
        if not isinstance(url, QUrl):
            url = QUrl(url) if url else QUrl()
        if not url.isValid() or url.toString() == "about:blank":
            url = QUrl(self.home_url)
            title = self.home_title
        elif title in ("Nueva pestaña", "about:blank"):
            title = self._title_from_url(url)

        browser = WebView(self)
        browser.original_title = title
        browser.setUrl(url)

        browser.urlChanged.connect(lambda qurl, b=browser: self.update_urlbar(qurl, b))
        browser.loadStarted.connect(self.load_started)
        browser.loadProgress.connect(self.load_progress)
        browser.loadFinished.connect(
            lambda ok, b=browser: self._handle_load_finished(ok, b))

        index = self.tab_widget.addTab(browser, title)
        self.tab_widget.setCurrentIndex(index)
        close_button = self.create_tab_close_button(index)
        self.tab_widget.tabBar().setTabButton(index, QTabBar.RightSide, close_button)

        if url.toString().lower().endswith(".pdf"):
            self.tab_widget.setTabToolTip(
                index, f"Visualizando: {os.path.basename(url.toString())}")

        self.url_bar.setText(url.toString())
        self.update_navigation_buttons()
        return browser

    def create_tab_close_button(self, index):
        close_button = QToolButton()
        close_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_TitleBarCloseButton))
        close_button.setFixedSize(16, 16)
        close_button.setIconSize(QSize(12, 12))
        close_button.setCursor(Qt.CursorShape.ArrowCursor)
        close_button.setStyleSheet("""
            QToolButton {
                border: none; padding: 0px; margin: 0px; background: transparent;
            }
            QToolButton:hover {
                background: #e81123; border-radius: 8px;
            }
        """)
        close_button.clicked.connect(lambda: self.close_tab(index))
        return close_button

    def close_tab(self, index):
        if self.tab_widget.count() <= 1:
            return
        widget = self.tab_widget.widget(index)
        self.tab_widget.removeTab(index)
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        self.update_navigation_buttons()
        self.auto_save_session()

    def close_current_tab(self):
        if self.tab_widget.count() > 1:
            self.close_tab(self.tab_widget.currentIndex())

    def close_other_tabs(self, keep_index):
        for i in range(self.tab_widget.count() - 1, -1, -1):
            if i != keep_index:
                self.close_tab(i)

    def _clear_tabs(self):
        while self.tab_widget.count() > 0:
            widget = self.tab_widget.widget(0)
            self.tab_widget.removeTab(0)
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def tab_changed(self, index):
        if index < 0:
            return
        browser = self.tab_widget.widget(index)
        if browser is None:
            return
        if browser.url().isValid():
            self.url_bar.setText(browser.url().toString())
        self.update_navigation_buttons()
        self.update_title(browser)
        if getattr(browser, "suspended", False) and hasattr(browser, "resume"):
            browser.resume()
        self.suspend_inactive_tabs()

    def tab_title_double_clicked(self, index):
        if index == -1:  # doble clic en el espacio vacío de la barra
            self.add_new_tab()

    def show_tab_context_menu(self, position):
        index = self.tab_widget.tabBar().tabAt(position)
        if index == -1:
            return
        menu = QMenu()
        new_tab = menu.addAction("Nueva pestaña")
        close_tab = menu.addAction("Cerrar pestaña")
        close_others = menu.addAction("Cerrar otras pestañas")
        menu.addSeparator()
        reload = menu.addAction("Recargar")

        action = menu.exec_(self.tab_widget.tabBar().mapToGlobal(position))
        if action == new_tab:
            self.add_new_tab()
        elif action == close_tab:
            self.close_tab(index)
        elif action == close_others:
            self.close_other_tabs(index)
        elif action == reload:
            self.tab_widget.widget(index).reload()

    def suspend_inactive_tabs(self):
        """Suspende todas las pestañas que no sean la activa."""
        if getattr(self, "tab_widget", None) is None:
            return
        current = self.tab_widget.currentWidget()
        for i in range(self.tab_widget.count()):
            widget = self.tab_widget.widget(i)
            if widget is not current and hasattr(widget, "suspend"):
                widget.suspend()

    def next_tab(self):
        if self.tab_widget.count() > 1:
            current = self.tab_widget.currentIndex()
            self.tab_widget.setCurrentIndex((current + 1) % self.tab_widget.count())

    def previous_tab(self):
        if self.tab_widget.count() > 1:
            current = self.tab_widget.currentIndex()
            self.tab_widget.setCurrentIndex((current - 1) % self.tab_widget.count())

    # -- Navegación -------------------------------------------------------

    def navigate_back(self):
        browser = self.current_browser()
        if browser and browser.page().history().canGoBack():
            browser.back()

    def navigate_forward(self):
        browser = self.current_browser()
        if browser and browser.page().history().canGoForward():
            browser.forward()

    def navigate_home(self):
        browser = self.current_browser()
        if browser:
            browser.setUrl(QUrl(self.home_url))

    def reload_page(self):
        browser = self.current_browser()
        if browser:
            browser.reload()

    def update_navigation_buttons(self):
        browser = self.current_browser()
        history = browser.page().history() if browser else None
        self.back_btn.setEnabled(bool(history and history.canGoBack()))
        self.forward_btn.setEnabled(bool(history and history.canGoForward()))

    def load_started(self):
        self.statusBar().showMessage("Cargando...")
        self.setCursor(Qt.WaitCursor)

    def load_progress(self, progress):
        if progress < 100:
            self.statusBar().showMessage(f"Cargando... {progress}%")

    def _handle_load_finished(self, success, browser):
        self.setCursor(Qt.ArrowCursor)
        self.update_title(browser)
        self.update_navigation_buttons()
        if browser is self.current_browser():
            if browser.url().isValid():
                self.url_bar.setText(browser.url().toString())
        self.statusBar().showMessage(
            "Página cargada" if success else "Error al cargar la página", 3000)

    def update_urlbar(self, qurl, browser):
        if browser != self.current_browser():
            return
        self.url_bar.setText(qurl.toString())

    def update_title(self, browser):
        index = self.tab_widget.indexOf(browser)
        if index == -1:
            return

        title = browser.page().title()
        if not title or title == "about:blank":
            title = getattr(browser, "original_title", "") or "Nueva pestaña"

        short_title = title[:30] + "..." if len(title) > 30 else title
        if not getattr(browser, "suspended", False):
            self.tab_widget.setTabText(index, short_title)

        if index == self.tab_widget.currentIndex():
            session = ""
            if self.current_session_name and self.current_session_name != "default":
                session = f" | Sesión: {self.current_session_name}"
            self.setWindowTitle(f"{short_title}{session}" if session else short_title)

    def navigate_to_url(self, url_text=None):
        text = (url_text if url_text is not None else self.url_bar.text()).strip()
        if not text:
            return
        browser = self.current_browser()
        if browser is None:
            return

        self.statusBar().clearMessage()
        if self._looks_like_url(text):
            url = text if "://" in text else f"http://{text}"
            self.log(f"Navegando a: {url}", "debug")
        else:
            url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(text)
            self.log(f"Búsqueda en Google: {text}", "debug")
        self._load_url(browser, url, text)

    @staticmethod
    def _looks_like_url(text):
        lowered = text.lower()
        return (" " not in text and "." in text
                and any(p in lowered for p in ("http://", "https://", "ftp://", "www.")))

    def _load_url(self, browser, url, title=None):
        try:
            self.url_bar.setText(url)
            self.save_to_history(url, title if title != url else None)
            browser.setUrl(QUrl(url))
        except Exception as e:
            self.show_error(f"Error al cargar la URL: {e}")

    # -- Historial ---------------------------------------------------------

    def _read_history_file(self):
        try:
            if os.path.isfile(self.history_file):
                with open(self.history_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    return data
        except (OSError, json.JSONDecodeError) as e:
            self.log(f"Error al cargar el historial: {e}", "warning")
        return []

    def save_to_history(self, url, title=None):
        try:
            entry = {
                "url": url,
                "title": title or url,
                "timestamp": QDateTime.currentDateTime().toString(Qt.ISODate),
            }
            self.history = [h for h in self.history
                            if isinstance(h, dict) and h.get("url") != url]
            self.history.insert(0, entry)
            self.history = self.history[:MAX_HISTORY_ENTRIES]
            os.makedirs(os.path.dirname(self.history_file), exist_ok=True)
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump(self.history, f, ensure_ascii=False, indent=2)
        except OSError as e:
            self.log(f"Error al guardar en el historial: {e}", "error")

    def _clear_history(self):
        self.history = []
        try:
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump([], f, ensure_ascii=False, indent=2)
        except OSError as e:
            self.log(f"Error al borrar el historial: {e}", "error")

    def show_history(self):
        history = self._read_history_file()
        if not history:
            QMessageBox.information(self, "Historial", "El historial está vacío.")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Historial de Navegación")
        dialog.resize(800, 600)
        layout = QVBoxLayout(dialog)

        table = QTableWidget()
        table.setColumnCount(3)
        table.setHorizontalHeaderLabels(["Título", "URL", "Fecha"])
        table.setRowCount(len(history))
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)

        for row, entry in enumerate(history):
            if isinstance(entry, dict):
                table.setItem(row, 0, QTableWidgetItem(entry.get("title", "Sin título")))
                table.setItem(row, 1, QTableWidgetItem(entry.get("url", "")))
                table.setItem(row, 2, QTableWidgetItem(entry.get("timestamp", "")))

        def on_double_clicked(item):
            row = table.row(item)
            if 0 <= row < len(history) and isinstance(history[row], dict):
                url = history[row].get("url")
                if url:
                    self.navigate_to_url(url)
                    dialog.accept()

        table.itemDoubleClicked.connect(on_double_clicked)
        layout.addWidget(table)

        button_box = QDialogButtonBox(QDialogButtonBox.Close)
        button_box.rejected.connect(dialog.reject)

        def clear_history():
            reply = QMessageBox.question(
                self, "Confirmar", "¿Borrar todo el historial?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.Yes:
                self._clear_history()
                dialog.accept()
                QMessageBox.information(self, "Historial", "El historial ha sido borrado.")

        clear_btn = QPushButton("Limpiar Historial")
        clear_btn.clicked.connect(clear_history)
        button_box.addButton(clear_btn, QDialogButtonBox.ActionRole)
        layout.addWidget(button_box)

        dialog.setLayout(layout)
        dialog.exec_()

    # -- Sesiones -----------------------------------------------------------

    @staticmethod
    def _sanitize_session_name(name):
        if name == "default":
            return name
        name = re.sub(r'[<>:"/\\|?*]', "_", name)
        return name.strip()

    def session_path(self, session_name):
        if session_name == "default":
            return self.session_file
        return os.path.join(SESSIONS_DIR, f"{self._sanitize_session_name(session_name)}.json")

    def save_session(self):
        return self.save_named_session("default")

    def auto_save_session(self):
        if getattr(self, "tab_widget", None) is not None \
                and self.tab_widget.count() > 0:
            self.save_session()

    def save_named_session(self, session_name=None):
        if not session_name:
            current = getattr(self, "current_session_name", None)
            session_name = (current if current and current != "default"
                            else f"Sesión {datetime.now():%Y-%m-%d %H%M}")
        if self.tab_widget.count() == 0:
            return False

        try:
            safe_name = self._sanitize_session_name(session_name)
            tabs = []
            for i in range(self.tab_widget.count()):
                browser = self.tab_widget.widget(i)
                if browser is None:
                    continue
                url = self._tab_url(browser)
                if not url or url == "about:blank" or url.startswith("data:"):
                    continue
                title = browser.page().title() or ""
                if title in ("", "Nueva pestaña", "Cargando...", "about:blank"):
                    title = self._title_from_url(QUrl(url))
                tabs.append({
                    "url": url,
                    "title": title,
                    "is_pdf": isinstance(browser, PDFViewer),
                })

            if not tabs:
                tabs.append({"url": self.home_url, "title": self.home_title,
                             "is_pdf": False})

            data = {
                "name": safe_name,
                "original_name": session_name,
                "tabs": tabs,
                "current_index": self.tab_widget.currentIndex(),
                "timestamp": QDateTime.currentDateTime().toString(Qt.ISODate),
            }
            path = self.session_path(safe_name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            if safe_name != "default":
                self.current_session_name = safe_name
            self.log(f"Sesión '{session_name}' guardada ({len(tabs)} pestañas)", "debug")
            return True
        except Exception as e:
            self.log(f"Error al guardar la sesión: {e}", "error")
            return False

    @staticmethod
    def _tab_url(browser):
        if getattr(browser, "suspended", False) and getattr(browser, "last_url", None):
            return browser.last_url
        url = browser.url()
        if url.isValid():
            text = url.toString()
            if not text.startswith("data:"):
                return text
        return getattr(browser, "last_url", None) or "about:blank"

    def load_session(self):
        """Carga la sesión por defecto."""
        return self.load_named_session("default")

    def load_named_session(self, session_name):
        path = self.session_path(session_name)
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            self.log(f"Sesión '{session_name}' no encontrada", "warning")
            return False

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError:
            backup = f"{path}.corrupt.{int(time.time())}.bak"
            shutil.move(path, backup)
            self.log(f"Sesión corrupta movida a {backup}", "error")
            return False

        if not isinstance(data, dict):
            self.log(f"La sesión '{session_name}' tiene un formato inválido", "warning")
            return False

        tabs = self._session_tabs(data)
        if not tabs:
            self.log(f"La sesión '{session_name}' no contiene pestañas válidas", "warning")
            return False

        if self.tab_widget.count() > 0:
            reply = QMessageBox.question(
                self, "Cargar sesión",
                "¿Cerrar las pestañas actuales antes de cargar la sesión?\n\n"
                "Sí: cierra las actuales y carga la sesión\n"
                "No: agrega la sesión como nuevas pestañas",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
                QMessageBox.Yes,
            )
            if reply == QMessageBox.Cancel:
                return False
            if reply == QMessageBox.Yes:
                self._clear_tabs()

        for i, tab in enumerate(tabs):
            self.add_new_tab(tab["url"], tab["title"],
                             background=(i > 0), pdf_viewer=tab["is_pdf"])
        if self.tab_widget.count() > 0:
            self.tab_widget.setCurrentIndex(0)

        original = data.get("original_name")
        self.current_session_name = (
            original if original
            else (None if session_name == "default" else session_name))
        self.log(f"Sesión '{session_name}' cargada ({len(tabs)} pestañas)")
        return True

    @staticmethod
    def _session_tabs(data):
        tabs = []
        for entry in data.get("tabs", []):
            if not isinstance(entry, dict):
                continue
            url = (entry.get("url") or "").strip()
            title = (entry.get("title") or "").strip()
            if (not url or url == "about:blank" or url.startswith("data:")
                    or "Pestaña en pausa" in title):
                continue
            if title in ("Nueva pestaña", "Cargando..."):
                title = url[:50] + ("..." if len(url) > 50 else "")
            tabs.append({"url": url, "title": title or "Nueva pestaña",
                         "is_pdf": bool(entry.get("is_pdf"))})
        return tabs

    def manage_sessions(self):
        SessionManagerDialog(self).exec_()

    # -- Descargas -----------------------------------------------------------

    def on_download_requested(self, item):
        # Guarda de página completa (WebView._save_page -> page().save)
        if self._pending_page_save is not None:
            file_path, _fmt = self._pending_page_save
            self._pending_page_save = None
            item.setPath(file_path)
            item.accept()
            self.statusBar().showMessage(
                f"Guardando página como {os.path.basename(file_path)}...")
            item.finished.connect(lambda it=item: self.download_finished(it))
            return

        file_name = item.suggestedFileName() or os.path.basename(item.url().toString())
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Guardar archivo",
            os.path.join(self.download_dir, file_name or "descarga"),
            "Todos los archivos (*.*)",
        )
        if not file_path:
            item.cancel()
            self.statusBar().showMessage("Descarga cancelada", 3000)
            return

        self.download_dir = os.path.dirname(file_path)
        item.setPath(file_path)
        item.downloadProgress.connect(
            lambda received, total, it=item: self.update_download_progress(it, received, total))
        item.finished.connect(lambda it=item: self.download_finished(it))
        item.accept()
        self.statusBar().showMessage(f"Descargando {os.path.basename(file_path)}...")

    def update_download_progress(self, item, received, total):
        if total > 0:
            progress = int((received / total) * 100)
            self.statusBar().showMessage(
                f"Descargando {os.path.basename(item.path())}: {progress}%")

    def download_finished(self, item):
        name = os.path.basename(item.path())
        if item.state() == QWebEngineDownloadItem.DownloadCompleted:
            self.statusBar().showMessage(f"Descarga completada: {name}", 5000)
            self.log(f"Descarga completada: {name}")
        else:
            self.statusBar().showMessage("Descarga cancelada o fallida", 5000)
            self.log("La descarga fue cancelada o falló", "error")

    # -- PDF ------------------------------------------------------------------

    def is_pdf_url(self, url):
        if url is None:
            return False
        url_str = url.toString() if isinstance(url, QUrl) else str(url)
        if not url_str:
            return False

        lowered = url_str.lower()
        if lowered.endswith(".pdf") or "application/pdf" in lowered:
            return True
        if not lowered.startswith(("http://", "https://")):
            return False
        if url_str in self._pdf_url_cache:
            return self._pdf_url_cache[url_str]

        try:
            response = requests.head(url_str, allow_redirects=True, timeout=5)
            result = "application/pdf" in response.headers.get(
                "content-type", "").lower()
        except requests.RequestException:
            result = False
        self._pdf_url_cache[url_str] = result
        return result

    def _open_pdf_in_viewer(self, file_path, title="PDF"):
        try:
            viewer = PDFViewer(self)
            if not viewer.load_pdf(file_path):
                raise ValueError("No se pudo cargar el archivo PDF")
            index = self.tab_widget.addTab(viewer, title)
            self.tab_widget.setCurrentIndex(index)
            self.log(f"Visor de PDF abierto: {title}", "debug")
            return True
        except Exception as e:
            self.show_error(f"No se pudo abrir el PDF: {e}", "Error de PDF")
            return False

    def _handle_remote_pdf(self, url, title, loading_dialog):
        if self._download_pdf(url, title):
            loading_dialog.accept()
            return
        loading_dialog.reject()
        QMessageBox.warning(
            self, "Error al cargar PDF",
            "No se pudo descargar el PDF. Se abrirá en el navegador.")
        self._create_web_tab(QUrl(url), title)

    def _download_pdf(self, url, title="PDF"):
        """Descarga un PDF remoto a caché y lo abre en el visor."""
        try:
            os.makedirs(PDF_CACHE_DIR, exist_ok=True)
            safe_title = re.sub(r"[^\w\- ]", "", title).strip() or "documento"
            file_name = os.path.join(PDF_CACHE_DIR, f"{safe_title[:50]}.pdf")

            with requests.get(url, stream=True, timeout=30) as response:
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").lower()
                if "pdf" not in content_type:
                    raise ValueError("El archivo no parece ser un PDF válido")
                with open(file_name, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)

            if os.path.getsize(file_name) == 0:
                raise IOError("El PDF descargado está vacío")
            return self._open_pdf_in_viewer(file_name, title)
        except Exception as e:
            self.log(f"Error al descargar el PDF: {e}", "error")
            return False

    # -- Capturas de pantalla -------------------------------------------------

    def take_screenshot(self, full_page=False):
        browser = self.current_browser()
        if browser is None:
            self.show_error("No hay ninguna página web abierta")
            return
        if full_page:
            self._capture_full_page(browser)
        else:
            self._capture_visible_area(browser)

    def _capture_visible_area(self, browser):
        image = browser.grab().toImage()
        if image.isNull():
            self.show_error("No se pudo capturar la pantalla")
            return
        self._save_screenshot(image, "captura")

    def _capture_full_page(self, browser):
        self.statusBar().showMessage("Preparando captura de página completa...")
        js_code = """
        (function() {
            const body = document.body;
            const html = document.documentElement;
            let width = Math.max(body.scrollWidth, html.scrollWidth,
                                 body.offsetWidth, html.offsetWidth, html.clientWidth);
            let height = Math.max(body.scrollHeight, html.scrollHeight,
                                  body.offsetHeight, html.offsetHeight, html.clientHeight);
            width = Math.max(width, window.innerWidth);
            height = Math.max(height, window.innerHeight);
            return [width, height];
        })();
        """
        browser.page().runJavaScript(
            js_code, lambda dims: self._on_capture_dimensions(browser, dims))

    def _on_capture_dimensions(self, browser, dimensions):
        try:
            if not dimensions or len(dimensions) < 2:
                raise ValueError("No se pudieron obtener las dimensiones de la página")
            width = min(int(dimensions[0]), 10000)
            height = min(int(dimensions[1]), 10000)
            if width <= 0 or height <= 0:
                raise ValueError("Dimensiones de página no válidas")

            old_size = browser.size()
            browser.resize(width, height)
            QApplication.processEvents()
            QTimer.singleShot(
                1000, lambda: self._capture_page(browser, width, height, old_size))
        except Exception as e:
            self.statusBar().showMessage(f"Error al capturar: {e}", 5000)
            self.show_error(f"No se pudo capturar la página completa: {e}")

    def _capture_page(self, browser, width, height, old_size):
        try:
            pixmap = QPixmap(width, height)
            if pixmap.isNull():
                raise ValueError("No se pudo crear la imagen (memoria insuficiente)")
            pixmap.fill(Qt.white)

            painter = QPainter(pixmap)
            try:
                browser.render(
                    painter, QPoint(0, 0), QRegion(0, 0, width, height),
                    QWidget.RenderFlags(
                        QWidget.RenderFlag.DrawWindowBackground
                        | QWidget.RenderFlag.DrawChildren))
            finally:
                painter.end()

            image = pixmap.toImage()
            if image.isNull():
                raise ValueError("La captura resultante está vacía")
            self._save_screenshot(image, "captura_completa")
        except Exception as e:
            self.log(f"Error en captura completa: {e}", "error")
            self.show_error(f"Error al capturar la página: {e}")
        finally:
            browser.resize(old_size)
            self.statusBar().showMessage("Captura completada", 3000)

    def _save_screenshot(self, image, default_name="captura"):
        if image.isNull():
            return
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        dialog = QFileDialog(self)
        dialog.setAcceptMode(QFileDialog.AcceptSave)
        dialog.setDefaultSuffix("png")
        dialog.setDirectory(self.download_dir)
        dialog.setNameFilter(
            "PNG Image (*.png);;JPEG Image (*.jpg *.jpeg);;BMP Image (*.bmp);;"
            "Todos los archivos (*)")
        dialog.selectFile(f"{default_name}_{timestamp}.png")

        if dialog.exec_() != QFileDialog.Accepted:
            self.statusBar().showMessage("Guardado de captura cancelado", 3000)
            return

        file_path = dialog.selectedFiles()[0]
        lower = file_path.lower()
        if lower.endswith(".png"):
            file_format = "PNG"
        elif lower.endswith((".jpg", ".jpeg")):
            file_format = "JPEG"
        elif lower.endswith(".bmp"):
            file_format = "BMP"
        else:
            file_path += ".png"
            file_format = "PNG"

        if image.save(file_path, file_format):
            QApplication.clipboard().setPixmap(QPixmap.fromImage(image))
            self.statusBar().showMessage(f"Captura guardada: {file_path}", 5000)
            QMessageBox.information(
                self, "Captura guardada",
                f"La captura se ha guardado en:\n{file_path}\n\n"
                "La imagen también se ha copiado al portapapeles.")
            try:
                QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(file_path)))
            except Exception:
                pass
        else:
            self.show_error(f"No se pudo guardar la captura en:\n{file_path}")

    # -- Exportar a PDF ---------------------------------------------------------

    def export_to_pdf(self):
        browser = self.current_browser()
        if browser is None:
            QMessageBox.warning(self, "Error", "No hay ninguna pestaña abierta.")
            return

        title = re.sub(r'[\\/*?:"<>|]', "_",
                       browser.page().title() or "pagina")[:50]
        domain = urllib.parse.urlparse(browser.url().toString()).netloc.replace("www.", "")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"{title}{'_' + domain if domain else ''}_{timestamp}.pdf"
        default_path = os.path.join(self.download_dir, default_name)

        file_path, _ = QFileDialog.getSaveFileName(
            self, "Guardar página como PDF", default_path, "Archivos PDF (*.pdf)")
        if not file_path:
            return
        if not file_path.lower().endswith(".pdf"):
            file_path += ".pdf"

        page = browser.page()
        try:
            page.pdfPrintingFinished.disconnect(self._on_pdf_finished)
        except (TypeError, RuntimeError):
            pass
        page.pdfPrintingFinished.connect(self._on_pdf_finished)

        layout = QPageLayout(
            QPageSize(QPageSize.A4), QPageLayout.Portrait,
            QMarginsF(10, 10, 10, 10), QPageLayout.Millimeter)
        self.statusBar().showMessage("Generando PDF...")
        page.printToPdf(file_path, layout)

    def _on_pdf_finished(self, path, success):
        if success and os.path.isfile(path):
            self.statusBar().showMessage("PDF guardado correctamente", 5000)
            QMessageBox.information(
                self, "Exportación completada",
                f"El PDF se ha guardado correctamente en:\n{path}")
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        else:
            self.statusBar().showMessage("Error al guardar el PDF", 5000)
            QMessageBox.critical(
                self, "Error", f"No se pudo guardar el PDF en:\n{path}")

    # -- Buscar en la página ------------------------------------------------------

    def show_find_dialog(self):
        if not hasattr(self, "find_dialog"):
            self.find_dialog = QDialog(self)
            self.find_dialog.setWindowTitle("Buscar")
            layout = QHBoxLayout(self.find_dialog)
            layout.addWidget(QLabel("Buscar:"))
            self.find_text = QLineEdit()
            find_button = QPushButton("Buscar")
            find_button.clicked.connect(self.find_text_in_page)
            layout.addWidget(self.find_text)
            layout.addWidget(find_button)

            close_action = QAction(self.find_dialog)
            close_action.setShortcut(QKeySequence("Esc"))
            close_action.triggered.connect(self.find_dialog.close)
            self.find_dialog.addAction(close_action)
            self.find_text.returnPressed.connect(self.find_text_in_page)

        self.find_dialog.show()
        self.find_text.setFocus()

    def find_text_in_page(self):
        browser = self.current_browser()
        text = self.find_text.text().strip() if hasattr(self, "find_text") else ""
        if browser is not None and text:
            browser.findText(text)

    def focus_url_bar(self):
        if hasattr(self, "url_bar"):
            self.url_bar.setFocus()
            self.url_bar.selectAll()

    # -- Zoom y pantalla completa -------------------------------------------------

    def zoom_in(self):
        browser = self.current_browser()
        if browser:
            browser.setZoomFactor(min(browser.zoomFactor() + 0.1, 3.0))

    def zoom_out(self):
        browser = self.current_browser()
        if browser:
            browser.setZoomFactor(max(browser.zoomFactor() - 0.1, 0.25))

    def reset_zoom(self):
        browser = self.current_browser()
        if browser:
            browser.setZoomFactor(1.0)

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    # -- Registro en pantalla ------------------------------------------------------

    def toggle_log_viewer(self):
        if self.log_dock.isVisible():
            self.log_dock.hide()
        else:
            self.log_dock.show()
            self.log_dock.raise_()
            self.update_log_content_from_file()

    def update_log_content_from_file(self):
        try:
            with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
        except OSError as e:
            content = f"Error al leer el registro: {e}"
        self.log_widget.setPlainText(content)
        cursor = self.log_widget.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.log_widget.setTextCursor(cursor)

    def clear_logs(self):
        if self.log_widget is not None:
            self.log_widget.clear()
        try:
            with open(LOG_FILE, "w", encoding="utf-8"):
                pass
        except OSError as e:
            self.log(f"Error al limpiar el registro: {e}", "error")

    def open_log_file(self):
        if os.path.isfile(self.log_file):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.log_file))
        else:
            QMessageBox.information(
                self, "Registro", "El archivo de registro aún no existe.")

    # -- Varios ---------------------------------------------------------------------

    def translate_with_google(self, text):
        try:
            encoded = urllib.parse.quote(text)
            url = ("https://translate.google.com/?sl=auto&tl=es"
                   f"&text={encoded}&op=translate")
            self.add_new_tab(QUrl(url), "Traducción")
        except Exception as e:
            self.show_error(f"Error al abrir el traductor: {e}", "Error de traducción")

    def show_about(self):
        QMessageBox.about(
            self, "Acerca de",
            "<h2>Navegador Web</h2>"
            "<p>Versión 1.0</p>"
            "<p>Un navegador web construido con PyQt5 y QtWebEngine.</p>"
            "<p>© 2025 - Todos los derechos reservados</p>")

    def closeEvent(self, event):
        try:
            if hasattr(self, "suspend_timer") and self.suspend_timer.isActive():
                self.suspend_timer.stop()
            self.log("Guardando sesión antes de cerrar...")
            self.save_session()
            self.log("Aplicación cerrada correctamente.")
        except Exception as e:
            print(f"Error durante el cierre: {e}")
        event.accept()


def main():
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
        "--no-sandbox --disable-gpu --enable-accelerated-2d-canvas "
        "--enable-gpu-rasterization --enable-native-gpu-memory-buffers "
        "--enable-accelerated-video-decode "
        "--enable-features=NetworkService,NetworkServiceInProcess")
    os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
    os.environ.pop("QTWEBENGINE_REMOTE_DEBUGGING", None)

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)

    app = QApplication(sys.argv)
    app.setApplicationName("Navegador Web")
    app.setStyle("Fusion")

    icon_path = find_icon_path()
    if icon_path:
        app.setWindowIcon(QIcon(icon_path))

    try:
        window = Browser()
    except Exception as e:
        QMessageBox.critical(
            None, "Error al iniciar el navegador",
            f"No se pudo iniciar el navegador:\n\n{e}")
        return 1

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
