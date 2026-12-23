import asyncio
import io
import json
import logging
import os
import subprocess
import sys
import tempfile
from collections import deque
from pathlib import Path
from urllib.parse import unquote, urlparse

from PySide6.QtCore import QSettings, QThread, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QProgressBar, QPushButton, QSpinBox,
    QTextEdit, QVBoxLayout, QWidget,
)
from playwright.async_api import async_playwright
import pypdf

SETTINGS_APP = "GerardProjects"
SETTINGS_GROUP = "WebToPdfConverter"
RULES_FILE = "removal_rules.json"


def app_dir():
    """Folder that holds icon.ico / removal_rules.json.

    When frozen, the launcher extracts main.py to %TEMP% and sets
    WEBTOPDF_APP_DIR to the exe folder; otherwise use the script folder.
    """
    return Path(os.environ.get("APP_DIR") or os.environ.get("WEBTOPDF_APP_DIR") or Path(__file__).parent)


# Log en la carpeta de la app; se reinicia en cada apertura
LOG_FILE = app_dir() / "web-to-pdf.log"
logging.basicConfig(
    filename=str(LOG_FILE),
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

EMPTY_RULES = {
    "categories": {},
    "global_attributes": {"selectors": []},
    "text_based_removal": {"keywords": []},
}


def setup_browser_paths():
    """Point Playwright at the user's browser cache when running frozen."""
    if not getattr(sys, "frozen", False):
        return

    user_cache = os.path.join(os.path.expanduser("~"), "AppData", "Local", "ms-playwright")
    if os.path.exists(user_cache):
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = user_cache
        print(f"[INFO] Usando Playwright del perfil de usuario: {user_cache}")
        return

    exe_cache = os.path.join(os.path.dirname(sys.executable), "ms-playwright")
    os.makedirs(exe_cache, exist_ok=True)
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = exe_cache
    print(f"[INFO] Playwright browsers path: {exe_cache}")


def check_browser_availability():
    """Return (available, message) after a quick Chromium launch test."""
    setup_browser_paths()

    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        return False, f"Error al importar Playwright: {e}"

    try:
        with sync_playwright() as p:
            p.chromium.launch().close()
        return True, "Navegadores Playwright disponibles"
    except Exception as e:
        msg = str(e).lower()
        if "edge" in msg and "overwrite" in msg:
            return True, "Usando Microsoft Edge del sistema (recomendado)"
        return False, f"Error al verificar navegadores: {e}"


def clean_url_string(text):
    """Strip surrounding quotes/whitespace that file dialogs sometimes leave behind."""
    return text.strip().strip("\"'“”‘’").strip()


def normalize_url(url):
    """Canonical form for dedup/visited checks (handles local paths + web URLs)."""
    # In a well-formed URI a literal "#" is a fragment (filename "#" chars
    # arrive percent-encoded as %23). Raw local paths keep "#" as-is.
    if url.startswith("file:") or url.startswith("http"):
        url = url.split("#")[0]
    u = unquote(url)
    if u.startswith("file:") or (len(u) > 2 and u[1] == ":"):
        if u.startswith("file:"):
            u = u.replace("file:///", "").replace("file://", "").replace("file:", "")
        # file:///C:/... -> C:/...
        if u.startswith("/") and len(u) > 2 and u[2] == ":":
            u = u[1:]
        return os.path.normpath(u.replace("/", "\\")).lower()
    return u.rstrip("/").lower()


def to_file_uri(path_or_url):
    """Return a file:/// URI for existing local paths, otherwise the input."""
    if os.path.exists(path_or_url):
        return Path(os.path.abspath(path_or_url)).as_uri()
    return path_or_url


# ---------------------------------------------------------------------------
# JavaScript snippets injected into pages before printing
# ---------------------------------------------------------------------------

CLEAN_PAGE_JS = """() => {
    const selectors = [
        'nav', 'header', 'footer', 'aside',
        '.menu', '.nav', '.sidebar', '.header', '.footer',
        '#menu', '#nav', '#sidebar', '#header', '#footer',
        '.navbar', '.topbar', '.navigation', '.breadcrumb'
    ];
    selectors.forEach(sel => {
        document.querySelectorAll(sel).forEach(el => el.style.display = 'none');
    });
}"""

REMOVE_JS_JS = """() => {
    document.querySelectorAll('script').forEach(s => s.remove());

    const jsAttributes = [
        'onclick', 'onload', 'onunload', 'onchange', 'onsubmit',
        'onmouseover', 'onmouseout', 'onmousedown', 'onmouseup',
        'onkeydown', 'onkeyup', 'onkeypress', 'onfocus', 'onblur',
        'onscroll', 'onresize', 'onerror', 'ondblclick'
    ];

    document.querySelectorAll('*').forEach(element => {
        jsAttributes.forEach(attr => {
            if (element.hasAttribute(attr)) element.removeAttribute(attr);
        });
    });

    document.querySelectorAll('a[href^="javascript:"]').forEach(link => {
        link.removeAttribute('href');
        link.style.cursor = 'text';
        link.style.textDecoration = 'none';
    });
}"""

EXTRACT_LINKS_JS = """() => {
    return Array.from(document.querySelectorAll('a'))
        .map(a => a.href)
        .filter(href => href && href.length > 0 && !href.startsWith('javascript:'));
}"""

EXTRACT_HEADINGS_JS = """() => {
    const hs = Array.from(document.querySelectorAll('h1, h2, h3, h4, h5, h6'));
    const totalH = document.documentElement.scrollHeight;
    return hs.map(h => ({
        text: h.innerText.trim(),
        level: parseInt(h.tagName.substring(1)),
        y: h.getBoundingClientRect().top + window.scrollY,
        totalHeight: totalH
    })).filter(h => h.text.length > 0);
}"""

CONTENT_CHECK_JS = """() => {
    const MENU = 'nav,header,footer,aside,.nav,.navbar,.menu,.sidebar,.breadcrumb,.pagination,.top-nav,.main-nav,.menu-list,[role="navigation"],[role="banner"],[role="contentinfo"],script,style,noscript';
    const inMenu = el => !!el.closest(MENU);
    const vis = el => {
        const s = getComputedStyle(el);
        const r = el.getBoundingClientRect();
        return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0;
    };
    let chars = 0, imgs = 0, tables = 0;
    document.querySelectorAll('p,h1,h2,h3,h4,h5,h6,pre,img,table').forEach(el => {
        if (inMenu(el) || !vis(el)) return;
        const tag = el.tagName.toLowerCase();
        if (tag === 'img') { if (el.naturalWidth > 1) imgs++; return; }
        if (tag === 'table') { tables++; return; }
        chars += (el.innerText || '').trim().length;
    });
    return { chars, imgs, tables };
}"""

# A page with less real content than this is treated as "menu/banner only"
MIN_CONTENT_CHARS = 300
MIN_CONTENT_IMAGES = 2


class ConversionThread(QThread):
    progress = Signal(int)
    log = Signal(str)
    finished_status = Signal(bool, str)

    def __init__(self, url, output_path, include_bookmarks, max_depth=1,
                 same_domain=True, same_folder=False, clean_elements=True,
                 remove_js=False, use_custom_rules=False, skip_empty=True):
        super().__init__()
        self.url = clean_url_string(url)
        self.output_path = clean_url_string(output_path)
        self.include_bookmarks = include_bookmarks
        self.max_depth = max_depth
        self.same_domain = same_domain
        self.same_folder = same_folder
        self.clean_elements = clean_elements
        self.remove_js = remove_js
        self.use_custom_rules = use_custom_rules
        self.skip_empty = skip_empty
        self.removal_rules = self._load_removal_rules()
        self.is_running = True
        self.temp_files = set()
        self._detect_mode()

    # ------------------------------------------------------------------
    # Setup
    # ------------------------------------------------------------------

    def _load_removal_rules(self):
        rules_path = app_dir() / RULES_FILE
        try:
            with open(rules_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            self.log.emit(f"   Advertencia: No se pudo cargar {RULES_FILE}: {e}")
            return EMPTY_RULES

    def _find_index_file(self, directory):
        """Look for a main HTML file inside a directory."""
        for name in ("index.html", "index.htm", "default.html",
                     "default.htm", "home.html", "home.htm", "main.html"):
            candidate = os.path.join(directory, name)
            if os.path.isfile(candidate):
                return candidate
        return None

    def _detect_mode(self):
        """Determine whether the seed is a local HTML file or a web URL."""
        self.url = os.path.expanduser(self.url)
        self._seed_dir = None
        if os.path.isdir(self.url):
            index = self._find_index_file(self.url)
            if index is None:
                raise ValueError(
                    "La ruta seleccionada es una carpeta sin archivo principal.\n"
                    "Por favor, selecciona un archivo HTML específico (ej: index.html)\n"
                    f"Ruta seleccionada: {self.url}"
                )
            self._seed_dir = self.url
            self.url = index
        if os.path.exists(self.url):
            self.mode = "local"
            abs_path = os.path.abspath(os.path.expanduser(self.url))
            self.url = os.path.normpath(abs_path)
            self.base_dir = os.path.dirname(self.url).lower() + os.sep
            self.initial_folder = self.base_dir
            self.initial_domain = ""
        elif self.url.startswith("http"):
            parsed = urlparse(self.url)
            self.mode = "web"
            self.initial_domain = parsed.netloc
            self.initial_folder = parsed.path.rsplit("/", 1)[0] + "/"
            self.base_dir = ""
        else:
            self.mode = "web"
            self.initial_domain = ""
            self.initial_folder = ""
            self.base_dir = ""

    # ------------------------------------------------------------------
    # Link handling
    # ------------------------------------------------------------------

    def _map_http_to_local(self, link):
        """In local mode, try to resolve an http link to a file on disk."""
        url_path = urlparse(link).path.lstrip("/") or "index.htm"

        candidates = [url_path]
        if "." not in os.path.basename(url_path):
            candidates += [url_path + ".htm", url_path + ".html"]

        for candidate in candidates:
            local_path = os.path.join(self.base_dir, candidate.replace("/", os.sep))
            if os.path.exists(local_path):
                return to_file_uri(local_path)
        return link

    def _is_link_allowed(self, link):
        """Apply the same-domain / same-folder scope rules to one link."""
        if self.same_folder:
            if self.mode == "local":
                return normalize_url(link).startswith(self.initial_folder.lower())
            if link.startswith("http"):
                link_path = urlparse(link).path
                return link_path.rsplit("/", 1)[0] + "/" == self.initial_folder
            return False

        if self.mode == "local" and self.same_domain:
            return normalize_url(link).startswith(self.base_dir.lower())

        if self.mode == "web" and self.same_domain and self.initial_domain:
            if not link.startswith("http"):
                return False
            link_domain = urlparse(link).netloc
            return (link_domain == self.initial_domain or
                    link_domain.replace("www.", "") == self.initial_domain.replace("www.", ""))

        return link.startswith(("http", "file"))

    async def _get_links(self, page):
        links = await page.evaluate(EXTRACT_LINKS_JS)
        valid, rejected, mapped = set(), 0, 0

        for link in links:
            current = link
            if self.mode == "local" and current.startswith("http"):
                resolved = self._map_http_to_local(current)
                if resolved != current:
                    mapped += 1
                    current = resolved

            if self._is_link_allowed(current):
                valid.add(current)
            else:
                rejected += 1

        total = len(links)
        if mapped:
            self.log.emit(f"   Enlaces mapeados a local: {mapped}")
        if rejected:
            self.log.emit(f"   Enlaces encontrados: {total} ({len(valid)} válidos, {rejected} fuera de dominio/carpeta)")
        elif total:
            self.log.emit(f"   Enlaces encontrados: {total} (todos válidos)")
        return valid

    # ------------------------------------------------------------------
    # Page processing
    # ------------------------------------------------------------------

    async def _goto(self, page, url):
        """Navigate with mode-appropriate wait strategy and web retries."""
        if url.startswith("file://"):
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            except Exception:
                await page.goto(url, wait_until="load", timeout=15000)
            return

        max_retries = 2
        for attempt in range(max_retries):
            try:
                await page.goto(url, wait_until="networkidle", timeout=30000)
                return
            except Exception as e:
                retryable = "ERR_CONNECTION_TIMED_OUT" in str(e) or "net::ERR_" in str(e)
                if not retryable or attempt == max_retries - 1:
                    if retryable:
                        raise Exception(
                            f"No se pudo conectar al sitio después de {max_retries} intentos. Error: {e}"
                        )
                    raise
                self.log.emit(f"   Intento {attempt + 1} fallido, reintentando...")

    async def _apply_cleaning(self, page):
        if self.clean_elements:
            self.log.emit("   Limpiando página (menús/headers)")
            await page.evaluate(CLEAN_PAGE_JS)
        if self.use_custom_rules:
            self.log.emit("   Aplicando reglas personalizadas")
            selectors = []
            for category in self.removal_rules.get("categories", {}).values():
                selectors.extend(category.get("selectors", []))
            selectors.extend(
                self.removal_rules.get("global_attributes", {}).get("selectors", [])
            )
            keywords = self.removal_rules.get("text_based_removal", {}).get("keywords", [])

            await page.evaluate(f"""() => {{
                const customSelectors = {json.dumps(selectors)};
                const keywords = {json.dumps(keywords)};
                let removedCount = 0;

                customSelectors.forEach(selector => {{
                    try {{
                        document.querySelectorAll(selector).forEach(el => {{
                            el.remove(); removedCount++;
                        }});
                    }} catch (e) {{ /* invalid selector */ }}
                }});

                if (keywords.length > 0) {{
                    const kw = keywords.map(k => k.toLowerCase());
                    const depth = el => {{ let d = 0, n = el; while (n.parentElement) {{ d++; n = n.parentElement; }} return d; }};
                    const candidates = Array.from(
                        document.querySelectorAll('div, section, article, aside, nav, header, footer, p, li')
                    ).filter(element => {{
                        const text = (element.innerText || '').toLowerCase();
                        return text.length <= 600 && kw.some(k => text.includes(k));
                    }});
                    candidates.sort((a, b) => depth(b) - depth(a));
                    candidates.forEach(element => {{
                        if (element.isConnected) {{ element.remove(); removedCount++; }}
                    }});
                }}
                return removedCount;
            }}""")
        if self.remove_js:
            self.log.emit("   Eliminando JavaScript")
            await page.evaluate(REMOVE_JS_JS)

    async def _extract_headings(self, page):
        return await page.evaluate(EXTRACT_HEADINGS_JS) if self.include_bookmarks else []

    async def _process_page(self, context, url, depth):
        """Render one page, return (page_info|None, new_links) or raise."""
        page = await context.new_page()
        try:
            await self._goto(page, url)
            await self._apply_cleaning(page)

            new_links = await self._get_links(page) if depth < self.max_depth else set()

            if self.skip_empty:
                stats = await page.evaluate(CONTENT_CHECK_JS)
                if (stats["chars"] < MIN_CONTENT_CHARS
                        and stats["imgs"] < MIN_CONTENT_IMAGES
                        and stats["tables"] == 0):
                    self.log.emit(f"   Omitida (sin contenido útil): {url}")
                    return None, new_links

            fd, temp_path = tempfile.mkstemp(suffix=".pdf")
            os.close(fd)
            self.temp_files.add(temp_path)
            await page.pdf(path=temp_path, format="A4", print_background=True)

            if self.skip_empty:
                kept, removed = self._strip_blank_pages(temp_path)
                if removed:
                    self.log.emit(f"   Páginas en blanco eliminadas: {removed} de {url}")
                if kept == 0:
                    os.remove(temp_path)
                    self.temp_files.discard(temp_path)
                    self.log.emit(f"   Omitida (PDF en blanco): {url}")
                    return None, new_links

            return {
                "url": url,
                "path": temp_path,
                "title": await page.title() or url,
                "headings": await self._extract_headings(page),
            }, new_links
        finally:
            await page.close()

    # ------------------------------------------------------------------
    # PDF merging
    # ------------------------------------------------------------------

    @staticmethod
    def _page_is_blank(page):
        """A PDF page is blank when it has no text and no images."""
        if (page.extract_text() or "").strip():
            return False
        resources = page.get("/Resources")
        xobjects = resources.get("/XObject") if resources else None
        if xobjects:
            for ref in xobjects.get_object().values():
                if ref.get_object().get("/Subtype") == "/Image":
                    return False
        return True

    @staticmethod
    def _strip_blank_pages(path):
        """Remove blank pages from a temp PDF in place.

        Returns (kept, removed): pages kept and blank pages removed.
        kept == 0 means the whole page was blank.
        """
        try:
            with open(path, "rb") as f:
                reader = pypdf.PdfReader(io.BytesIO(f.read()))
            total = len(reader.pages)
            writer = pypdf.PdfWriter()
            kept = 0
            for page in reader.pages:
                if not ConversionThread._page_is_blank(page):
                    writer.add_page(page)
                    kept += 1
            removed = total - kept
            if removed == 0:
                return kept, 0
            if kept == 0:
                return 0, removed
            tmp_out = path + ".tmp"
            with open(tmp_out, "wb") as f:
                writer.write(f)
            os.replace(tmp_out, path)
            return kept, removed
        except Exception:
            return len(pypdf.PdfReader(path).pages), 0

    def _merge_pdfs(self, pages):
        """Merge page PDFs into the output file; returns count of fixed links."""
        writer = pypdf.PdfWriter()
        url_to_page = {}
        page_offset = 0

        for item in pages:
            reader = pypdf.PdfReader(item["path"])
            num_pages = len(reader.pages)
            url_to_page[normalize_url(item["url"])] = page_offset

            for page_obj in reader.pages:
                writer.add_page(page_obj)

            if self.include_bookmarks:
                self._add_bookmarks(writer, item, page_offset, num_pages)

            page_offset += num_pages

        links_fixed = self._fix_internal_links(writer, url_to_page)

        with open(self.output_path, "wb") as f:
            writer.write(f)
        return links_fixed

    def _add_bookmarks(self, writer, item, page_offset, num_pages):
        page_bookmark = writer.add_outline_item(item["title"], page_offset)
        if not item["headings"]:
            return

        total_h = item["headings"][0]["totalHeight"] or 1
        parents = {}

        for h in item["headings"]:
            rel_page = min(int((h["y"] / total_h) * num_pages), num_pages - 1)
            level = h["level"]

            parent = page_bookmark
            for l in range(level - 1, 0, -1):
                if l in parents:
                    parent = parents[l]
                    break

            new_item = writer.add_outline_item(h["text"], page_offset + rel_page, parent=parent)
            parents[level] = new_item
            for l in range(level + 1, 7):
                parents.pop(l, None)

    def _fix_internal_links(self, writer, url_to_page):
        """Rewrite URI link annotations that point to crawled pages into GoTo links."""
        fixed = 0
        for page_obj in writer.pages:
            for annot in page_obj.get("/Annots", []):
                annot_obj = annot.get_object()
                if annot_obj.get("/Subtype") != "/Link" or "/A" not in annot_obj:
                    continue
                action = annot_obj["/A"].get_object()
                if action.get("/S") != "/URI":
                    continue

                target = url_to_page.get(normalize_url(str(action.get("/URI"))))
                if target is None:
                    continue

                action.update({
                    pypdf.generic.NameObject("/S"): pypdf.generic.NameObject("/GoTo"),
                    pypdf.generic.NameObject("/D"): pypdf.generic.ArrayObject([
                        writer.pages[target].indirect_reference,
                        pypdf.generic.NameObject("/Fit"),
                    ]),
                })
                action.pop("/URI", None)
                fixed += 1
        return fixed

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------

    async def convert(self):
        initial_url = to_file_uri(self.url)
        self.log.emit(f"Iniciando descarga completa de: {initial_url}")
        if self._seed_dir:
            self.log.emit(
                f"   Carpeta detectada: {self._seed_dir} -> "
                f"usando archivo principal: {os.path.basename(self.url)}"
            )
        self.log.emit(
            f"Configuración: Profundidad={self.max_depth}, "
            f"Mismo Dominio={self.same_domain}, Misma Carpeta={self.same_folder}, "
            f"Limpiar={self.clean_elements}"
        )

        if self.mode == "local":
            # Warn only about characters Windows forbids in file names
            # (< > : " | ? * and control chars). Everything else — accents,
            # emoji, spaces, %, #, &, (), [] — is legal and handled via URI
            # percent-encoding by Path.as_uri().
            invalid = {c for c in self.url if c in '<>:"|?*' or ord(c) < 32}
            # Allow the drive-letter colon (e.g. C:\...)
            if len(self.url) > 1 and self.url[1] == ":":
                invalid.discard(":")
            if invalid:
                self.log.emit(
                    f"⚠️ AVISO: caracteres no válidos en la ruta de Windows "
                    f"({', '.join(sorted(invalid))})."
                )

        visited, queue = set(), deque([(initial_url, 0)])
        pages = []
        processed = 0
        skipped = 0

        async with async_playwright() as p:
            browser = await p.chromium.launch()
            context = await browser.new_context()

            while queue and self.is_running:
                url, depth = queue.popleft()
                norm = normalize_url(url)
                if norm in visited or depth > self.max_depth:
                    continue
                visited.add(norm)
                processed += 1
                self.log.emit(f"[{processed}] Procesando: {url} (Nivel {depth})")

                try:
                    info, new_links = await self._process_page(context, url, depth)
                    if info is not None:
                        pages.append(info)
                    else:
                        skipped += 1
                    for link in new_links:
                        if normalize_url(link) not in visited:
                            queue.append((link, depth + 1))
                except Exception as e:
                    self.log.emit(f"Error procesando {url}: {e}")

                self.progress.emit(int(processed / (processed + len(queue)) * 90))

            if not pages:
                await browser.close()
                self.finished_status.emit(False, "No se pudieron generar páginas.")
                return

            self.log.emit(f"Fusionando {len(pages)} páginas en el PDF final...")
            if skipped:
                self.log.emit(f"Páginas omitidas por falta de contenido: {skipped}")
            links_fixed = self._merge_pdfs(pages)
            await browser.close()

        for item in pages:
            try:
                os.remove(item["path"])
                self.temp_files.discard(item["path"])
            except OSError:
                pass

        if links_fixed:
            self.log.emit(f"Se han corregido {links_fixed} enlaces internos.")
        else:
            self.log.emit("Aviso: No se encontraron enlaces internos para corregir.")

        self.progress.emit(100)
        self.log.emit(f"¡Listo! PDF guardado en: {self.output_path}")
        self.finished_status.emit(True, f"Conversión de {len(pages)} páginas completada.")

    def run(self):
        try:
            asyncio.run(self.convert())
        except Exception as e:
            self.finished_status.emit(False, str(e))

    def stop(self):
        self.is_running = False


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

DARK_STYLE = """
    QMainWindow { background-color: #2b2b2b; color: #ffffff; }
    QLabel { color: #ffffff; }
    QLineEdit { background-color: #3c3c3c; color: #ffffff; border: 1px solid #555; padding: 5px; }
    QPushButton { background-color: #0078d7; color: white; border: none; padding: 8px 16px; border-radius: 4px; }
    QPushButton:hover { background-color: #106ebe; }
    QPushButton:pressed { background-color: #005a9e; }
    QProgressBar { background-color: #3c3c3c; border: 1px solid #555; border-radius: 10px; }
    QProgressBar::chunk { background-color: #2ea043; border-radius: 10px; }
    QTextEdit { background-color: #000000; color: #d4d4d4; font-family: 'Consolas', monospace; border: 1px solid #3c3c3c; border-radius: 4px; padding: 10px; }
    QCheckBox { color: #ffffff; }
    QCheckBox::indicator { background-color: #3c3c3c; border: 1px solid #555; }
    QCheckBox::indicator:checked { background-color: #0078d7; }
    QSpinBox { background-color: #3c3c3c; color: #ffffff; border: 1px solid #555; }
"""


CLEANUP_BAT = """@echo off
setlocal EnableDelayedExpansion
echo ============================================
echo   WebToPDF - Limpiando archivos temporales
echo ============================================
set "LIST=%~1"
set /a COUNT=0
for /f "usebackq delims=" %%F in ("%LIST%") do (
  if exist "%%F" (
    del /f /q "%%F" >nul 2>&1
    if !errorlevel! equ 0 echo   Eliminado: "%%F"
  )
  set /a COUNT+=1
)
echo.
echo Proceso finalizado. Archivos procesados: %COUNT%
echo Esta ventana se cerrara en 5 segundos...
timeout /t 5 >nul
del /f /q "%LIST%" "%~f0" >nul 2>&1
"""


class WebToPdfApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Web to PDF Converter Pro 2026")
        self.setGeometry(100, 100, 800, 600)
        self.setStyleSheet(DARK_STYLE)

        icon_path = app_dir() / "icon.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self._check_browsers()
        self._build_ui()
        self.load_settings()

    def _check_browsers(self):
        available, message = check_browser_availability()
        if available:
            print(f"[INFO] ✅ {message}")
            return

        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        QMessageBox.warning(
            self, "Configuración de Playwright",
            f"{message}\n\n"
            "Para instalar los navegadores manualmente:\n"
            "Opción 1: Copia los navegadores a la carpeta del ejecutable\n"
            f"   - Desde: %USERPROFILE%\\AppData\\Local\\ms-playwright\n"
            f"   - Hacia: {exe_dir}\\ms-playwright\n\n"
            "Opción 2: Instalar con Python\n"
            "   python -m playwright install chromium\n\n"
            "O usa 'python -m playwright install' para todos los navegadores."
        )

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(15)
        layout.setContentsMargins(25, 25, 25, 25)

        title = QLabel("Descargador de Sitios Web Completos a PDF")
        title.setStyleSheet("font-size: 22px; color: #2980b9; margin-bottom: 5px;")
        layout.addWidget(title)

        layout.addLayout(self._build_url_row())
        layout.addLayout(self._build_output_row())
        layout.addLayout(self._build_options_row())

        self.status_label = QLabel("Estado: Esperando")
        self.status_label.setStyleSheet("font-weight: normal; color: #aaaaaa;")
        self.progress_bar = QProgressBar()
        layout.addWidget(self.status_label)
        layout.addWidget(self.progress_bar)

        layout.addWidget(QLabel("Registro de Actividad:"))
        self.log_console = QTextEdit()
        self.log_console.setReadOnly(True)
        layout.addWidget(self.log_console)

        actions = QHBoxLayout()
        self.convert_btn = QPushButton("INICIAR DESCARGA COMPLETA")
        self.convert_btn.clicked.connect(self.start_conversion)
        self.stop_btn = QPushButton("DETENER")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_conversion)
        actions.addWidget(self.convert_btn, 3)
        actions.addWidget(self.stop_btn, 1)
        layout.addLayout(actions)

        # Declarative settings mapping
        self._settings_map = [
            ("url", self.url_input, "text"),
            ("output_path", self.out_input, "text"),
            ("depth", self.depth_spin, "int"),
            ("same_domain", self.domain_cb, "bool"),
            ("same_folder", self.folder_cb, "bool"),
            ("bookmarks", self.bookmarks_cb, "bool"),
            ("clean_elements", self.clean_cb, "bool"),
            ("remove_js", self.js_cb, "bool"),
            ("use_custom_rules", self.custom_rules_cb, "bool"),
            ("skip_empty", self.skip_cb, "bool"),
        ]

    def _build_url_row(self):
        row = QVBoxLayout()
        row.addWidget(QLabel("URL del Sitio (o archivo principal):"))
        h = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://docs.ejemplo.com")
        self.browse_btn = QPushButton("Local...")
        self.browse_btn.clicked.connect(self.browse_local_file)
        h.addWidget(self.url_input)
        h.addWidget(self.browse_btn)
        row.addLayout(h)
        return row

    def _build_output_row(self):
        row = QVBoxLayout()
        row.addWidget(QLabel("Guardar PDF final en:"))
        h = QHBoxLayout()
        self.out_input = QLineEdit()
        self.out_btn = QPushButton("Seleccionar...")
        self.out_btn.clicked.connect(self.browse_save_path)
        h.addWidget(self.out_input)
        h.addWidget(self.out_btn)
        row.addLayout(h)
        return row

    def _build_options_row(self):
        row = QHBoxLayout()

        depth_h = QHBoxLayout()
        depth_h.addWidget(QLabel("Profundidad:"))
        self.depth_spin = QSpinBox()
        self.depth_spin.setRange(0, 10)
        self.depth_spin.setValue(1)
        self.depth_spin.setToolTip("0 = solo una página, 1 = página y sus enlaces directos...")
        depth_h.addWidget(self.depth_spin)
        row.addLayout(depth_h)

        self.domain_cb = QCheckBox("Solo mismo dominio")
        self.domain_cb.setChecked(True)

        self.folder_cb = QCheckBox("Misma carpeta raíz")
        self.folder_cb.setChecked(False)
        self.folder_cb.setToolTip("Restringe el rastreo solo a la carpeta raíz del archivo/URL inicial y sus subcarpetas")

        self.bookmarks_cb = QCheckBox("Marcadores anidados")
        self.bookmarks_cb.setChecked(True)

        self.clean_cb = QCheckBox("Limpiar menús/headers")
        self.clean_cb.setChecked(True)
        self.clean_cb.setToolTip("Oculta navegación, cabeceras y pies de página repetitivos")

        self.js_cb = QCheckBox("Quitar JavaScript")
        self.js_cb.setChecked(False)
        self.js_cb.setToolTip("Elimina todo el código JavaScript de las páginas antes de convertir a PDF")

        self.custom_rules_cb = QCheckBox("Usar reglas personalizadas")
        self.custom_rules_cb.setChecked(False)
        self.custom_rules_cb.setToolTip("Aplica reglas de eliminación personalizadas desde removal_rules.json")

        self.skip_cb = QCheckBox("Omitir páginas vacías")
        self.skip_cb.setChecked(True)
        self.skip_cb.setToolTip("Omite páginas que solo contienen menús/banners sin contenido real (pocos párrafos, encabezados, imágenes o tablas)")

        for widget in (self.domain_cb, self.folder_cb, self.bookmarks_cb,
                       self.clean_cb, self.js_cb, self.custom_rules_cb,
                       self.skip_cb):
            row.addWidget(widget)
        row.addStretch()
        return row

    # ------------------------------------------------------------------
    # Settings persistence
    # ------------------------------------------------------------------

    def _settings(self):
        return QSettings(SETTINGS_APP, SETTINGS_GROUP)

    def load_settings(self):
        s = self._settings()
        for key, widget, kind in self._settings_map:
            if kind == "text":
                default = ""
            elif kind == "bool":
                default = "true" if widget.isChecked() else "false"
            else:
                default = widget.value()
            value = s.value(key, default)
            if kind == "text":
                widget.setText(value)
            elif kind == "bool":
                widget.setChecked(str(value).lower() == "true")
            elif kind == "int":
                try:
                    widget.setValue(int(value))
                except (ValueError, TypeError):
                    pass

    def save_settings(self):
        s = self._settings()
        for key, widget, kind in self._settings_map:
            if kind == "text":
                s.setValue(key, widget.text())
            elif kind == "bool":
                s.setValue(key, "true" if widget.isChecked() else "false")
            elif kind == "int":
                s.setValue(key, widget.value())

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def browse_local_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Seleccionar HTML", "", "Archivos HTML (*.html *.htm)")
        if path:
            self.url_input.setText(clean_url_string(path))

    def browse_save_path(self):
        path, _ = QFileDialog.getSaveFileName(self, "Guardar PDF", "", "PDF (*.pdf)")
        if path:
            self.out_input.setText(clean_url_string(path))

    def start_conversion(self):
        self.save_settings()
        url = clean_url_string(self.url_input.text())
        output = clean_url_string(self.out_input.text())
        if not url or not output:
            self.log_console.append("!!! Error: URL y Ruta de destino son obligatorias.")
            return
        if not self._ensure_output_dir(output):
            return

        if os.path.exists(output):
            reply = QMessageBox.question(
                self, "Archivo existente",
                f"Ya existe un archivo con ese nombre:\n\n{output}\n\n¿Deseas sobrescribirlo?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                self.log_console.append("Operación cancelada: el archivo ya existe.")
                return

        try:
            self.thread = ConversionThread(
                url, output,
                self.bookmarks_cb.isChecked(),
                self.depth_spin.value(),
                self.domain_cb.isChecked(),
                self.folder_cb.isChecked(),
                self.clean_cb.isChecked(),
                self.js_cb.isChecked(),
                self.custom_rules_cb.isChecked(),
                self.skip_cb.isChecked(),
            )
        except ValueError as e:
            self.log_console.append(f"\nERROR: {e}")
            QMessageBox.warning(self, "Entrada no válida", str(e))
            return

        self.convert_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("Estado: Descargando sitio...")
        self.log_console.clear()
        self.thread.progress.connect(self.progress_bar.setValue)
        self.thread.log.connect(self.log_console.append)
        self.thread.finished_status.connect(self.on_finished)
        self.thread.start()

    def _ensure_output_dir(self, output):
        output_dir = os.path.dirname(output)
        if not output_dir or os.path.exists(output_dir):
            return True

        reply = QMessageBox.question(
            self, "Crear Directorio",
            f"El directorio de destino no existe:\n\n{output_dir}\n\n¿Deseas crearlo?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes,
        )
        if reply != QMessageBox.Yes:
            self.log_console.append("❌ Operación cancelada por el usuario.")
            return False
        try:
            os.makedirs(output_dir, exist_ok=True)
            self.log_console.append(f"✅ Directorio creado: {output_dir}")
            return True
        except OSError as e:
            self.log_console.append(f"!!! Error al crear directorio: {e}")
            return False

    def stop_conversion(self):
        if hasattr(self, "thread"):
            self.thread.stop()
            self.log_console.append("\n--- Deteniendo proceso... ---")
            self.stop_btn.setEnabled(False)

    def on_finished(self, success, message):
        self.convert_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        if success:
            self.status_label.setText("Estado: ¡Éxito!")
            self.log_console.append(f"\nFINALIZADO: {message}")
        else:
            self.status_label.setText("Estado: Error")
            self.log_console.append(f"\nERROR: {message}")

        if hasattr(self, "thread"):
            try:
                self.thread.quit()
                self.thread.wait()
            except Exception:
                pass

    def _set_taskbar_icon(self, icon_path):
        """Force the taskbar icon via Win32 (pythonw.exe's own icon otherwise wins)."""
        if sys.platform != "win32" or not icon_path.exists():
            return
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            shell32 = ctypes.windll.shell32

            user32.LoadImageW.restype = wintypes.HANDLE
            user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            user32.SetClassLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
            user32.SetClassLongPtrW.restype = ctypes.c_void_p

            # Unique AppUserModelID so the taskbar doesn't group this under pythonw.exe
            shell32.SetCurrentProcessExplicitAppUserModelID("GerardProjects.WebToPdfConverter")

            LR_LOADFROMFILE = 0x00000010
            hicon = user32.LoadImageW(None, str(icon_path), 1, 0, 0, LR_LOADFROMFILE)
            if not hicon:
                return

            hwnd = wintypes.HWND(int(self.winId()))
            WM_SETICON = 0x0080
            ICON_SMALL, ICON_BIG = 0, 1
            GCLP_HICON, GCLP_HICONSM = -14, -34

            user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon)
            user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, hicon)
            user32.SetClassLongPtrW(hwnd, GCLP_HICON, hicon)
            user32.SetClassLongPtrW(hwnd, GCLP_HICONSM, hicon)
        except Exception:
            pass

    def _spawn_temp_cleanup(self):
        """Launch a detached console process that deletes leftover temp PDFs.

        The main app exits first (freeing memory/browser processes); the
        helper waits a moment, then removes only the files this run created.
        """
        paths = []
        if hasattr(self, "thread"):
            paths = [p for p in getattr(self.thread, "temp_files", set())
                     if os.path.exists(p)]
        if not paths:
            return
        try:
            tmp = tempfile.gettempdir()
            tag = f"webtopdf_cleanup_{os.getpid()}"
            manifest = os.path.join(tmp, tag + ".txt")
            bat = os.path.join(tmp, tag + ".bat")
            with open(manifest, "w", encoding="utf-8") as f:
                f.write("\n".join(sorted(paths)))
            with open(bat, "w", encoding="ascii") as f:
                f.write(CLEANUP_BAT)
            subprocess.Popen(
                ["cmd.exe", "/c", bat, manifest],
                creationflags=subprocess.CREATE_NEW_CONSOLE,
            )
        except Exception:
            pass

    def closeEvent(self, event):
        if hasattr(self, "thread") and self.thread.isRunning():
            self.log_console.append("\n--- Cerrando aplicación, deteniendo proceso... ---")
            self.thread.stop()
            self.thread.wait()
        self._spawn_temp_cleanup()
        event.accept()


if __name__ == "__main__":
    try:
        app = QApplication(sys.argv)
        icon_path = app_dir() / "icon.ico"
        if icon_path.exists():
            app_icon = QIcon(str(icon_path))
            app.setWindowIcon(app_icon)
        window = WebToPdfApp()
        window.show()
        if icon_path.exists():
            window._set_taskbar_icon(icon_path)
        sys.exit(app.exec())
    except Exception:
        logging.error("Error fatal en la aplicacion", exc_info=True)
        raise
