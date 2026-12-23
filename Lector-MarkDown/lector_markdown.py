from __future__ import annotations

import base64
import html
import logging
import os
import sys
from pathlib import Path

APP_DIR = Path(os.environ.get("APP_DIR", Path(__file__).resolve().parent))
logging.basicConfig(
    filename=str(APP_DIR / "lector_markdown.log"),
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

import markdown
from pygments.formatters import HtmlFormatter
from PyQt6.QtCore import QTimer, QRectF, QSize, Qt, QUrl
from PyQt6.QtGui import (
    QAction,
    QDesktopServices,
    QIcon,
    QImage,
    QKeySequence,
    QMovie,
    QPainter,
    QPixmap,
)
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

MARKDOWN_EXTENSIONS = ["extra", "codehilite", "toc", "sane_lists"]
MARKDOWN_EXTENSION_CONFIGS = {
    "codehilite": {"css_class": "codehilite", "pygments_style": "monokai"}
}
MARKDOWN_SUFFIXES = {".md", ".markdown", ".mdown", ".mkd"}
IMAGE_TYPES = {
    ".svg": "image/svg+xml",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
}
SUPPORTED_SUFFIXES = MARKDOWN_SUFFIXES | set(IMAGE_TYPES)
OPEN_DIALOG_FILTER = (
    "Markdown and images (*.md *.markdown *.mdown *.mkd *.svg *.jpg *.jpeg *.png *.gif);;"
    "Markdown files (*.md *.markdown *.mdown *.mkd);;"
    "Image files (*.svg *.jpg *.jpeg *.png *.gif);;"
    "All files (*)"
)

PYGMENTS_CSS = HtmlFormatter(style="monokai").get_style_defs(".codehilite")

CSS = PYGMENTS_CSS + """
:root { color-scheme: light; }
body {
    max-width: 960px;
    margin: 32px auto;
    padding: 0 24px 64px;
    color: #1f2933;
    background: #ffffff;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 16px;
    line-height: 1.3;
}
h1, h2, h3, h4, h5, h6 {
    color: #111827;
    line-height: 1.25;
    margin-top: 1.6em;
    margin-bottom: 0.6em;
}
h1 { border-bottom: 1px solid #d1d5db; padding-bottom: 0.3em; font-size: 2em; }
h2 { border-bottom: 1px solid #e5e7eb; padding-bottom: 0.25em; font-size: 1.5em; }
h3 { font-size: 1.25em; }
a { color: #0366d6; text-decoration: none; }
a:hover { text-decoration: underline; }
code {
    padding: 0.15em 0.35em;
    border-radius: 4px;
    box-decoration-break: clone;
    background: #f3f4f6;
    font-family: Consolas, "Courier New", monospace;
    font-size: 0.92em;
}
pre {
    padding: 14px 16px;
    overflow-x: auto;
    border-radius: 8px;
    background: #0f172a;
    color: #e2e8f0;
}
pre code { padding: 0; background: transparent; color: inherit; }
.codehilite { background: #0f172a; }
mark {
    padding: 0 0.15em;
    box-decoration-break: clone;
    background-color: #fff3cd;
    color: #111827;
}
blockquote {
    margin: 1em 0;
    padding: 0.4em 1em;
    border-left: 4px solid #d1d5db;
    color: #4b5563;
    background: #f9fafb;
}
table { width: 100%; border-collapse: collapse; margin: 1em 0; }
th, td { border: 1px solid #d1d5db; padding: 8px 12px; text-align: left; }
th { background: #f3f4f6; }
img { max-width: 100%; height: auto; }
.image-viewer { margin-top: 48px; text-align: center; }
.image-viewer img {
    max-width: 100%;
    max-height: 75vh;
    border: 1px solid #d1d5db;
    border-radius: 8px;
    background: #ffffff;
}
hr { border: 0; border-top: 1px solid #d1d5db; margin: 2em 0; }
ul, ol { padding-left: 1.5em; }
"""


def page_html(title: str, body: str) -> str:
    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>{CSS}</style>
</head>
<body>{body}</body>
</html>"""


def _icon_path() -> str | None:
    env_icon = os.environ.get("APP_ICON") or os.environ.get("MARKDOWNVIEWER_ICON")
    candidates = [env_icon] if env_icon else []
    candidates.append(str(Path(__file__).resolve().parent / "Lector-MarkDown.ico"))
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return None


def first_supported_path(urls) -> str | None:
    local_paths = [url.toLocalFile() for url in urls if url.isLocalFile()]
    for path in local_paths:
        if Path(path).suffix.lower() in SUPPORTED_SUFFIXES:
            return path
    return local_paths[0] if local_paths else None


class UrlDrop:
    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        path = first_supported_path(event.mimeData().urls())
        if path:
            self.open_file(path)
            event.acceptProposedAction()


class MarkdownPage(QWebEnginePage):
    def __init__(self, open_markdown=None, parent=None) -> None:
        super().__init__(parent)
        self._open_markdown = open_markdown

    def acceptNavigationRequest(self, url, nav_type, is_main_frame):
        if is_main_frame and url.isLocalFile():
            path = Path(url.toLocalFile())
            if path.suffix.lower() in MARKDOWN_SUFFIXES and self._open_markdown:
                target = str(path)
                # Diferir: cargar otro documento dentro del callback de
                # navegacion puede colgar/crashear QtWebEngine.
                QTimer.singleShot(0, lambda: self._open_markdown(target))
                return False
        if (
            is_main_frame
            and nav_type == QWebEnginePage.NavigationType.NavigationTypeLinkClicked
            and url.scheme() in {"http", "https"}
        ):
            QDesktopServices.openUrl(url)
            return False
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)


class BrowserView(UrlDrop, QWebEngineView):
    def __init__(self, open_file, parent=None) -> None:
        super().__init__(parent)
        self.open_file = open_file
        self.setPage(MarkdownPage(open_file, self))
        self.settings().setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True
        )
        self.settings().setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True
        )
        self.setAcceptDrops(True)


class ImageViewer(UrlDrop, QWidget):
    def __init__(self, open_file, parent=None) -> None:
        super().__init__(parent)
        self.open_file = open_file
        self.setAcceptDrops(True)
        self.setStyleSheet("background: #f3f4f6;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.scroll_area)

        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("background: transparent;")
        self.scroll_area.setWidget(self.label)
        self._movie: QMovie | None = None

    def set_image(self, path: Path) -> bool:
        self._movie = None
        self.label.clear()
        self.label.setMovie(None)

        suffix = path.suffix.lower()
        if suffix == ".gif":
            movie = QMovie(str(path))
            if not movie.isValid():
                return False
            self._movie = movie
            self.label.setMovie(movie)
            movie.start()
            return True

        pixmap = self._svg_pixmap(path) if suffix == ".svg" else QPixmap(str(path))
        if pixmap.isNull():
            return False
        self.label.setPixmap(pixmap)
        return True

    @staticmethod
    def _svg_pixmap(path: Path) -> QPixmap:
        renderer = QSvgRenderer(str(path))
        if not renderer.isValid():
            return QPixmap()

        size = renderer.defaultSize()
        if size.width() <= 0 or size.height() <= 0:
            view_box = renderer.viewBoxF()
            size = (
                QSize(max(1, int(view_box.width())), max(1, int(view_box.height())))
                if view_box.width() > 0 and view_box.height() > 0
                else QSize(512, 512)
            )

        scale = 1024 / max(size.width(), size.height(), 1)
        width = max(1, round(size.width() * scale))
        height = max(1, round(size.height() * scale))
        image = QImage(width, height, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        renderer.render(painter, QRectF(0, 0, width, height))
        painter.end()
        return QPixmap.fromImage(image)


class LectorMarkdownViewer(UrlDrop, QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Lector-MarkDown")
        self.resize(1100, 760)
        self.setAcceptDrops(True)

        self.browser = BrowserView(self.open_file)
        self.image_viewer = ImageViewer(self.open_file)

        self.stack = QStackedWidget()
        self.stack.addWidget(self.browser)
        self.stack.addWidget(self.image_viewer)

        self._history: list[Path] = []
        self._history_index = -1

        top_bar = QWidget()
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(4, 2, 4, 2)
        top_layout.setSpacing(6)

        self.back_button = QToolButton()
        self.back_button.setText("<- Atras")
        self.back_button.setAutoRaise(True)
        self.back_button.clicked.connect(self._go_back)
        top_layout.addWidget(self.back_button)

        self.forward_button = QToolButton()
        self.forward_button.setText("Adelante ->")
        self.forward_button.setAutoRaise(True)
        self.forward_button.clicked.connect(self._go_forward)
        top_layout.addWidget(self.forward_button)

        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Ruta del archivo .md")
        self.path_edit.returnPressed.connect(self._open_path_edit)
        top_layout.addWidget(self.path_edit, 1)

        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)
        container_layout.addWidget(top_bar)
        container_layout.addWidget(self.stack, 1)
        self.setCentralWidget(container)

        self.current_file: Path | None = None
        self._current_html = ""
        self._create_actions()
        self._update_nav_buttons()
        self._show_welcome()

    def _add_action(self, menu, toolbar, text, slot, shortcut=None, in_toolbar=True) -> QAction:
        action = QAction(text, self)
        if shortcut is not None:
            action.setShortcut(shortcut)
        action.triggered.connect(slot)
        menu.addAction(action)
        if in_toolbar:
            toolbar.addAction(action)
        return action

    def _create_actions(self) -> None:
        file_menu = self.menuBar().addMenu("&File")
        toolbar = QToolBar("Main")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        self.open_action = self._add_action(
            file_menu, toolbar, "&Open", lambda: self.open_file(), QKeySequence.StandardKey.Open
        )
        self.reload_action = self._add_action(
            file_menu, toolbar, "&Reload", self.reload_file, QKeySequence("Ctrl+R")
        )
        self.reload_action.setEnabled(False)
        file_menu.addSeparator()
        self.save_action = self._add_action(
            file_menu, toolbar, "Save as &HTML", self.save_html, QKeySequence.StandardKey.Save
        )
        self.save_action.setEnabled(False)
        file_menu.addSeparator()
        self._add_action(
            file_menu, toolbar, "E&xit", self.close, QKeySequence.StandardKey.Quit, in_toolbar=False
        )

    def _show_welcome(self) -> None:
        self.browser.setHtml(
            page_html("Lector-MarkDown", "<p>Open a Markdown or image file to view it.</p>")
        )
        self.statusBar().showMessage("Ready")

    def _open_path_edit(self) -> None:
        text = self.path_edit.text().strip().strip("\"'")
        if text:
            self.open_file(text)

    def _update_nav_buttons(self) -> None:
        self.back_button.setEnabled(self._history_index > 0)
        self.forward_button.setEnabled(
            0 <= self._history_index < len(self._history) - 1
        )

    def _go_back(self) -> None:
        if self._history_index > 0:
            self._history_index -= 1
            self._load(self._history[self._history_index], record=False)

    def _go_forward(self) -> None:
        if self._history_index < len(self._history) - 1:
            self._history_index += 1
            self._load(self._history[self._history_index], record=False)

    def open_file(self, path: str | Path | None = None) -> None:
        if path is None:
            selected, _ = QFileDialog.getOpenFileName(
                self, "Open file", str(Path.home()), OPEN_DIALOG_FILTER
            )
            if not selected:
                return
            path = selected

        self._load(path, record=True)

    def _load(self, path: str | Path, record: bool = True) -> None:
        path = Path(path).expanduser().resolve()
        if path.suffix.lower() in IMAGE_TYPES:
            self._render_image(path, record=record)
            return

        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            QMessageBox.critical(self, "Cannot open file", str(exc))
            logging.error("Error abriendo %s: %s", path, exc)
            return
        logging.info("Archivo abierto: %s", path)

        self._activate_file(path, record=record)
        self._render(text)

    def _activate_file(self, path: Path, record: bool = True) -> None:
        self.current_file = path
        self.setWindowTitle(f"Lector-MarkDown - {path.name}")
        self.statusBar().showMessage(str(path))
        self.path_edit.setText(str(path))
        self.reload_action.setEnabled(True)
        self.save_action.setEnabled(True)

        if record:
            if self._history_index < len(self._history) - 1:
                self._history = self._history[: self._history_index + 1]
            if (
                not self._history
                or self._history[self._history_index] != path
            ):
                self._history.append(path)
                self._history_index += 1
        self._update_nav_buttons()

    def _render_image(self, path: Path, record: bool = True) -> None:
        try:
            data = path.read_bytes()
        except OSError as exc:
            QMessageBox.critical(self, "Cannot open file", str(exc))
            return

        if not self.image_viewer.set_image(path):
            QMessageBox.critical(self, "Cannot display image", f"Unsupported or invalid image: {path}")
            return

        mime_type = IMAGE_TYPES.get(path.suffix.lower(), "application/octet-stream")
        encoded = base64.b64encode(data).decode("ascii")
        body = f'<div class="image-viewer"><img src="data:{mime_type};base64,{encoded}"></div>'
        self._current_html = page_html(path.name, body)
        self._activate_file(path, record=record)
        self.stack.setCurrentWidget(self.image_viewer)
        self.statusBar().showMessage(f"{path} - rendered")

    def reload_file(self) -> None:
        if self.current_file is not None:
            self.open_file(self.current_file)

    def _render(self, source: str) -> None:
        try:
            body = markdown.markdown(
                source,
                extensions=MARKDOWN_EXTENSIONS,
                extension_configs=MARKDOWN_EXTENSION_CONFIGS,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Markdown error", str(exc))
            body = f"<pre>{html.escape(source)}</pre>"

        title = self.current_file.name if self.current_file else "Markdown"
        self._current_html = page_html(title, body)
        base_url = QUrl.fromLocalFile(str(self.current_file)) if self.current_file else QUrl()
        self.stack.setCurrentWidget(self.browser)
        self.browser.setHtml(self._current_html, base_url)
        self.statusBar().showMessage(f"{self.current_file} - rendered")

    def save_html(self) -> None:
        if self.current_file is None or not self._current_html:
            return

        default_name = self.current_file.with_suffix(".html").name
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Save as HTML",
            str(self.current_file.parent / default_name),
            "HTML files (*.html *.htm);;All files (*)",
        )
        if not selected:
            return

        output = Path(selected)
        if output.suffix.lower() not in {".html", ".htm"}:
            output = output.with_suffix(".html")

        try:
            output.write_text(self._current_html, encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, "Cannot save file", str(exc))
            logging.error("Error guardando %s: %s", output, exc)
            return

        self.statusBar().showMessage(f"Saved {output}")
        logging.info("HTML guardado: %s", output)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Lector-MarkDown")

    icon = _icon_path()
    if icon:
        app.setWindowIcon(QIcon(icon))

    window = LectorMarkdownViewer()

    if len(sys.argv) > 1:
        window.open_file(sys.argv[1])

    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
