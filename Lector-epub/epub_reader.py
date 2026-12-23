"""A simple EPUB reader built with tkinter.

No third-party dependencies: EPUB files are ZIP archives containing XHTML,
so we parse them with the standard library.
"""

import json
import logging
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from html.parser import HTMLParser

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "epub_reader.log"),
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

try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    _HAS_DND = True
except ImportError:
    _HAS_DND = False

NS = {
    "container": "urn:oasis:names:tc:opendocument:xmlns:container",
    "opf": "http://www.idpf.org/2007/opf",
    "dc": "http://purl.org/dc/elements/1.1/",
}

XHTML_NS = "http://www.w3.org/1999/xhtml"

BOOKMARKS_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "epub_bookmarks.json"
)


class ChapterParser(HTMLParser):
    """Convert one XHTML chapter into ('text', str) / ('img', bytes) blocks."""

    SKIP = {"script", "style"}
    BLOCK = {"p", "div", "br", "h1", "h2", "h3", "h4", "h5", "h6", "li",
             "tr", "section", "article", "blockquote", "pre", "hr",
             "table", "ul", "ol"}

    def __init__(self, get_image):
        super().__init__(convert_charrefs=True)
        self.get_image = get_image  # callable(src) -> bytes | None
        self.blocks = []
        self.buf = []
        self.skip = 0

    def _flush(self):
        text = re.sub(r"\s+", " ", "".join(self.buf)).strip()
        self.buf = []
        if text:
            self.blocks.append(("text", text))

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if tag == "img":
            self._flush()
            attrs = dict(attrs)
            src = attrs.get("src", "")
            data = self.get_image(src) if src else None
            if data:
                self.blocks.append(("img", data))
            else:
                label = attrs.get("alt") or src
                if label:
                    self.buf.append(f"[image: {label}]")
            return
        if tag in self.BLOCK:
            self._flush()
            if tag == "li":
                self.buf.append("• ")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in self.BLOCK:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            if self.skip:
                self.skip -= 1
            return
        if self.skip:
            return
        if tag in self.BLOCK:
            self._flush()

    def handle_data(self, data):
        if not self.skip:
            self.buf.append(data)

    def close(self):
        super().close()
        self._flush()
        return self.blocks


class EpubBook:
    """Represents a parsed EPUB file."""

    def __init__(self, path):
        self.path = path
        self.title = os.path.basename(path)
        self.author = ""
        self.chapters = []  # list of {"title", "path", "blocks"}
        self.toc = []       # nested list of {"label", "href", "path", "children"}
        self.cover_data = None   # raw image bytes
        self.cover_type = ""     # media type, e.g. image/jpeg
        self._opf_dir = ""
        self._parse()

    def _parse(self):
        with zipfile.ZipFile(self.path) as zf:
            names = set(zf.namelist())

            # 1. Find the OPF package file via container.xml
            container = ET.fromstring(zf.read("META-INF/container.xml"))
            opf_path = container.find(
                ".//container:rootfile", NS
            ).get("full-path")
            opf_dir = os.path.dirname(opf_path)
            self._opf_dir = opf_dir

            opf = ET.fromstring(zf.read(opf_path))

            # 2. Metadata
            meta = opf.find("opf:metadata", NS)
            if meta is not None:
                title_el = meta.find("dc:title", NS)
                if title_el is not None and title_el.text:
                    self.title = title_el.text.strip()
                author_el = meta.find("dc:creator", NS)
                if author_el is not None and author_el.text:
                    self.author = author_el.text.strip()

            # 3. Manifest: id -> (href, media-type)
            manifest = {}
            for item in opf.find("opf:manifest", NS):
                manifest[item.get("id")] = (
                    item.get("href"),
                    item.get("media-type", ""),
                )

            # 3b. Cover image: EPUB2/3 <meta name="cover" content="id">,
            # falling back to a manifest item marked properties="cover-image"
            cover_id = None
            if meta is not None:
                for m in meta.findall("opf:meta", NS):
                    if m.get("name") == "cover" and m.get("content"):
                        cover_id = m.get("content")
                        break
            if cover_id and cover_id in manifest:
                href, media_type = manifest[cover_id]
                full = os.path.normpath(os.path.join(opf_dir, href)).replace("\\", "/")
                if full in names:
                    self.cover_data = zf.read(full)
                    self.cover_type = media_type
            if self.cover_data is None:
                for item in opf.find("opf:manifest", NS):
                    if "cover-image" in (item.get("properties") or ""):
                        href, media_type = item.get("href"), item.get("media-type", "")
                        full = os.path.normpath(os.path.join(opf_dir, href)).replace("\\", "/")
                        if full in names:
                            self.cover_data = zf.read(full)
                            self.cover_type = media_type
                            break

            # 4. Spine: ordered list of idrefs
            spine = opf.find("opf:spine", NS)
            idrefs = [el.get("idref") for el in spine] if spine is not None else []

            # 5. Read each chapter in spine order
            for idref in idrefs:
                if idref not in manifest:
                    continue
                href, media_type = manifest[idref]
                if not media_type.startswith(("application/xhtml", "text/html")):
                    continue
                full_path = os.path.normpath(os.path.join(opf_dir, href)).replace("\\", "/")
                if full_path not in names:
                    continue
                data = zf.read(full_path)
                chapter_dir = os.path.dirname(full_path)
                blocks = self._xhtml_to_blocks(
                    data,
                    lambda src, _zf=zf, _n=names, _d=chapter_dir:
                        self._read_image(_zf, _n, _d, src),
                )
                if blocks:
                    self.chapters.append({
                        "title": self.title,
                        "path": full_path,
                        "blocks": blocks,
                    })

            # Fallback: if spine gave nothing, read all xhtml files
            if not self.chapters:
                for name in sorted(names):
                    if name.endswith((".xhtml", ".html", ".htm")):
                        chapter_dir = os.path.dirname(name)
                        blocks = self._xhtml_to_blocks(
                            zf.read(name),
                            lambda src, _zf=zf, _n=names, _d=chapter_dir:
                                self._read_image(_zf, _n, _d, src),
                        )
                        if blocks:
                            self.chapters.append({
                                "title": os.path.basename(name),
                                "path": name,
                                "blocks": blocks,
                            })

            # 6. Table of contents (EPUB3 nav doc or EPUB2 NCX)
            self.toc = self._parse_toc(zf, names, opf, manifest)

    # ---------- helpers ----------

    @staticmethod
    def _local(tag):
        return tag.rsplit("}", 1)[-1]

    @staticmethod
    def _resolve(base_dir, href):
        href = (href or "").split("#")[0].split("?")[0]
        if not href:
            return ""
        if href.startswith("/"):
            return href.lstrip("/")
        return os.path.normpath(os.path.join(base_dir, href)).replace("\\", "/")

    @staticmethod
    def _read_image(zf, names, base_dir, src):
        path = EpubBook._resolve(base_dir, src)
        if path and path in names:
            return zf.read(path)
        return None

    @staticmethod
    def _xhtml_to_blocks(data: bytes, get_image) -> list:
        html = data.decode("utf-8", errors="replace")
        parser = ChapterParser(get_image)
        try:
            parser.feed(html)
        except Exception:
            pass
        return parser.close()

    def _parse_toc(self, zf, names, opf, manifest):
        items = []
        base_dir = self._opf_dir
        # EPUB3: manifest item with properties="nav"
        for item in opf.find("opf:manifest", NS):
            if "nav" in (item.get("properties") or ""):
                path = self._resolve(self._opf_dir, item.get("href"))
                if path in names:
                    try:
                        root = ET.fromstring(zf.read(path))
                        items = self._toc_from_nav(root)
                        base_dir = os.path.dirname(path)
                    except Exception:
                        pass
                break
        # EPUB2 fallback: NCX file
        if not items:
            for item in opf.find("opf:manifest", NS):
                if item.get("media-type") == "application/x-dtbncx+xml":
                    path = self._resolve(self._opf_dir, item.get("href"))
                    if path in names:
                        try:
                            root = ET.fromstring(zf.read(path))
                            items = self._toc_from_ncx(root)
                            base_dir = os.path.dirname(path)
                        except Exception:
                            pass
                    break
        self._resolve_toc_paths(items, base_dir)
        return items

    def _toc_from_nav(self, root):
        nav = None
        for el in root.iter():
            if self._local(el.tag) == "nav":
                nav_type = (el.get("{http://www.idpf.org/2007/ops}type")
                            or el.get("epub:type") or el.get("type") or "")
                if nav_type == "toc":
                    nav = el
                    break
                if nav is None:
                    nav = el
        if nav is None:
            return []

        def walk_list(ol):
            out = []
            for li in ol:
                if self._local(li.tag) != "li":
                    continue
                a = None
                sub_ols = []
                for ch in li:
                    lt = self._local(ch.tag)
                    if lt == "a" and a is None:
                        a = ch
                    elif lt == "ol":
                        sub_ols.append(ch)
                label = "".join(a.itertext()).strip() if a is not None else ""
                href = a.get("href", "") if a is not None else ""
                children = []
                for so in sub_ols:
                    children.extend(walk_list(so))
                out.append({"label": label, "href": href,
                            "path": "", "children": children})
            return out

        for el in nav.iter():
            if self._local(el.tag) == "ol":
                return walk_list(el)
        return []

    def _toc_from_ncx(self, root):
        def walk(np):
            label, href = "", ""
            for ch in np:
                lt = self._local(ch.tag)
                if lt == "navLabel":
                    label = "".join(ch.itertext()).strip()
                elif lt == "content":
                    href = ch.get("src", "")
            children = [walk(c) for c in np
                        if self._local(c.tag) == "navPoint"]
            return {"label": label, "href": href, "path": "",
                    "children": children}

        for el in root.iter():
            if self._local(el.tag) == "navMap":
                return [walk(c) for c in el
                        if self._local(c.tag) == "navPoint"]
        return []

    def _resolve_toc_paths(self, items, base_dir):
        for it in items:
            it["path"] = self._resolve(base_dir, it["href"])
            self._resolve_toc_paths(it["children"], base_dir)


_BaseTk = TkinterDnD.Tk if _HAS_DND else tk.Tk


class EpubReader(_BaseTk):
    def __init__(self):
        super().__init__()
        self.title("My EPUB Reader By GCM")
        self.geometry("800x600")
        self.minsize(500, 400)

        self.book = None
        self.chapter_index = 0
        self.font_size = 12
        self.bookmarks = []  # list of {"chapter": int, "frac": float, "label": str}
        self._bookmarks_visible = False
        self._toc_visible = False
        self._toc_map = {}          # tree iid -> resolved path
        self._toc_iid_by_path = {}  # resolved path -> tree iid
        self._chapter_paths = {}    # resolved path -> chapter index
        self._img_refs = []         # keep PhotoImage refs alive

        self._build_menu()
        self._build_ui()
        self._show_welcome()
        if _HAS_DND:
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)
            self.dnd_bind("<<DropEnter>>", lambda e: self._set_drop_cursor(True))
            self.dnd_bind("<<DropLeave>>", lambda e: self._set_drop_cursor(False))
        attach_text_context_menu(self)

    def _set_drop_cursor(self, active):
        try:
            self.config(cursor="exchange" if active else "")
        except tk.TclError:
            pass

    def _on_drop(self, event):
        for path in self.tk.splitlist(event.data):
            path = path.strip("{}")
            if path.lower().endswith(".epub") and os.path.isfile(path):
                self.open_file_at(path)
                return
        self.status.config(text="Dropped file is not a valid .epub")

    # ---------- UI ----------

    def _build_menu(self):
        menubar = tk.Menu(self)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Open EPUB...", command=self.open_file,
                              accelerator="Ctrl+O")
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)
        menubar.add_cascade(label="File", menu=file_menu)

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Increase Font", command=self.increase_font,
                              accelerator="Ctrl+")
        view_menu.add_command(label="Decrease Font", command=self.decrease_font,
                              accelerator="Ctrl-")
        view_menu.add_separator()
        view_menu.add_command(label="Toggle Contents", command=self.toggle_toc,
                              accelerator="Ctrl+T")
        menubar.add_cascade(label="View", menu=view_menu)

        bm_menu = tk.Menu(menubar, tearoff=0)
        bm_menu.add_command(label="Add Bookmark", command=self.add_bookmark,
                            accelerator="Ctrl+B")
        bm_menu.add_command(label="Show/Hide Bookmarks", command=self.toggle_bookmarks)
        menubar.add_cascade(label="Bookmarks", menu=bm_menu)

        self.config(menu=menubar)
        self.bind("<Control-o>", lambda e: self.open_file())
        self.bind("<Control-plus>", lambda e: self.increase_font())
        self.bind("<Control-equal>", lambda e: self.increase_font())
        self.bind("<Control-minus>", lambda e: self.decrease_font())
        self.bind("<Control-b>", lambda e: self.add_bookmark())
        self.bind("<Control-t>", lambda e: self.toggle_toc())
        self.bind("<Up>", lambda e: self.text.yview_scroll(-1, "units"))
        self.bind("<Down>", lambda e: self.text.yview_scroll(1, "units"))
        self.bind("<Prior>", lambda e: self.text.yview_scroll(-1, "pages"))
        self.bind("<Next>", lambda e: self.text.yview_scroll(1, "pages"))
        self.bind("<Left>", lambda e: self.prev_chapter())
        self.bind("<Right>", lambda e: self.next_chapter())
        self.bind_all("<MouseWheel>", self._on_mousewheel)

    def _build_ui(self):
        # Top bar
        top = ttk.Frame(self, padding=5)
        top.pack(side=tk.TOP, fill=tk.X)

        self.btn_prev = ttk.Button(top, text="< Prev", command=self.prev_chapter)
        self.btn_prev.pack(side=tk.LEFT)

        ttk.Button(top, text="☰", width=3, command=self.toggle_toc).pack(side=tk.LEFT)
        ttk.Button(top, text="🔖", width=3, command=self.toggle_bookmarks).pack(side=tk.LEFT)

        self.cover_label = ttk.Label(top)
        self.cover_label.pack(side=tk.LEFT, padx=(10, 0))
        self._cover_img = None

        self.chapter_label = ttk.Label(top, text="No book loaded")
        self.chapter_label.pack(side=tk.LEFT, expand=True)

        self.btn_next = ttk.Button(top, text="Next >", command=self.next_chapter)
        self.btn_next.pack(side=tk.RIGHT)

        # Contents (TOC) sidebar, left side (hidden until toggled)
        self.toc_frame = ttk.Frame(self, padding=5)
        ttk.Label(self.toc_frame, text="Contents").pack(anchor=tk.W)
        self.toc_tree = ttk.Treeview(self.toc_frame, show="tree")
        self.toc_tree.pack(fill=tk.BOTH, expand=True, pady=5)
        self.toc_tree.bind("<<TreeviewSelect>>", self._on_toc_select)

        # Bookmarks sidebar (hidden until toggled)
        self.bm_frame = ttk.Frame(self, padding=5)
        ttk.Label(self.bm_frame, text="Bookmarks").pack(anchor=tk.W)
        self.bm_list = tk.Listbox(self.bm_frame, width=28, exportselection=False)
        self.bm_list.pack(fill=tk.BOTH, expand=True, pady=5)
        self.bm_list.bind("<Double-Button-1>", lambda e: self.jump_to_bookmark())
        self.bm_list.bind("<Delete>", lambda e: self.delete_bookmark())
        bm_btns = ttk.Frame(self.bm_frame)
        bm_btns.pack(fill=tk.X)
        ttk.Button(bm_btns, text="Go", command=self.jump_to_bookmark).pack(side=tk.LEFT, expand=True, fill=tk.X)
        ttk.Button(bm_btns, text="Del", command=self.delete_bookmark).pack(side=tk.LEFT, expand=True, fill=tk.X)
        ttk.Button(bm_btns, text="Close", command=self.toggle_bookmarks).pack(side=tk.LEFT, expand=True, fill=tk.X)

        # Text area with scrollbar
        container = ttk.Frame(self)
        container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.text = tk.Text(container, wrap=tk.WORD, undo=False,
                            font=("Segoe UI", self.font_size),
                            padx=10, pady=10)
        self.scroll = ttk.Scrollbar(container, command=self.text.yview)
        self.text.configure(yscrollcommand=self.scroll.set)

        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Status bar
        self.status = ttk.Label(self, text="Ready", anchor=tk.W, padding=3)
        self.status.pack(side=tk.BOTTOM, fill=tk.X)

    def _on_mousewheel(self, event):
        # Let scrollable sidebars handle their own wheel events
        if event.widget in (self.toc_tree, self.bm_list):
            return
        self.text.yview_scroll(int(-event.delta / 120) * 3, "units")

    # ---------- Actions ----------

    def open_file_at(self, path):
        logging.info("Abriendo EPUB: %s", path)
        try:
            self.book = EpubBook(path)
        except Exception as exc:
            messagebox.showerror("Error", f"Could not open EPUB:\n{exc}")
            logging.error("Error abriendo EPUB %s: %s", path, exc)
            return
        self.chapter_index = 0
        self.title(f"My EPUB Reader By GCM - {self.book.title}")
        self.status.config(text=f"{len(self.book.chapters)} chapter(s) loaded")
        self._show_cover()
        self.bookmarks = self._load_bookmarks()
        self._refresh_bookmarks()
        self._chapter_paths = {
            ch["path"]: i for i, ch in enumerate(self.book.chapters)
        }
        self._fill_toc()
        self.show_chapter()
        logging.info("EPUB cargado: %s (%s capitulos)", path, len(self.book.chapters))

    def open_file(self):
        path = filedialog.askopenfilename(
            title="Open EPUB",
            filetypes=[("EPUB files", "*.epub"), ("All files", "*.*")],
        )
        if path:
            self.open_file_at(path)

    # ---------- Bookmarks ----------

    def _load_bookmarks(self):
        try:
            with open(BOOKMARKS_FILE, encoding="utf-8") as f:
                data = json.load(f)
            return data.get(os.path.abspath(self.book.path), [])
        except Exception:
            return []

    def _save_bookmarks(self):
        try:
            data = {}
            if os.path.exists(BOOKMARKS_FILE):
                with open(BOOKMARKS_FILE, encoding="utf-8") as f:
                    data = json.load(f)
            data[os.path.abspath(self.book.path)] = self.bookmarks
            with open(BOOKMARKS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def _refresh_bookmarks(self):
        self.bm_list.delete(0, tk.END)
        for b in self.bookmarks:
            self.bm_list.insert(tk.END, f"Ch {b['chapter'] + 1}: {b['label']}")

    def toggle_bookmarks(self):
        self._bookmarks_visible = not self._bookmarks_visible
        if self._bookmarks_visible:
            self.bm_frame.pack(side=tk.RIGHT, fill=tk.Y, before=self.text.master)
        else:
            self.bm_frame.pack_forget()

    def add_bookmark(self):
        if not self.book or not self.book.chapters:
            return
        frac = self.text.yview()[0]
        chapter = self.book.chapters[self.chapter_index]
        text = " ".join(b[1] for b in chapter["blocks"] if b[0] == "text")
        snippet = " ".join(text.split())[:40]
        label = snippet or f"Chapter {self.chapter_index + 1}"
        for b in self.bookmarks:
            if (b["chapter"] == self.chapter_index
                    and abs(b["frac"] - frac) < 0.01):
                self.status.config(text="Already bookmarked here")
                return
        self.bookmarks.append({"chapter": self.chapter_index,
                               "frac": frac, "label": label})
        self._save_bookmarks()
        self._refresh_bookmarks()
        self.status.config(text="Bookmark added")

    def jump_to_bookmark(self):
        sel = self.bm_list.curselection()
        if not sel or not self.bookmarks:
            return
        b = self.bookmarks[sel[0]]
        self.chapter_index = b["chapter"]
        self.show_chapter()
        self.text.update_idletasks()
        self.text.yview_moveto(b["frac"])

    def delete_bookmark(self):
        sel = self.bm_list.curselection()
        if not sel or not self.bookmarks:
            return
        del self.bookmarks[sel[0]]
        self._save_bookmarks()
        self._refresh_bookmarks()

    # ---------- Contents (TOC) ----------

    def toggle_toc(self):
        self._toc_visible = not self._toc_visible
        if self._toc_visible:
            self.toc_frame.pack(side=tk.LEFT, fill=tk.Y,
                                before=self.text.master)
        else:
            self.toc_frame.pack_forget()

    def _fill_toc(self):
        self.toc_tree.delete(*self.toc_tree.get_children())
        self._toc_map.clear()
        self._toc_iid_by_path.clear()

        def insert(items, parent=""):
            for it in items:
                label = it["label"] or it["href"] or "(untitled)"
                iid = self.toc_tree.insert(parent, tk.END, text=label)
                path = it.get("path", "")
                self._toc_map[iid] = path
                if path:
                    self._toc_iid_by_path[path] = iid
                insert(it["children"], iid)

        insert(self.book.toc if self.book else [])

    def _on_toc_select(self, _event=None):
        sel = self.toc_tree.selection()
        if not sel or not self.book:
            return
        path = self._toc_map.get(sel[0], "")
        idx = self._chapter_paths.get(path)
        if idx is None and path:
            # Fallback: match by basename (some books use odd relative paths)
            base = os.path.basename(path)
            for i, ch in enumerate(self.book.chapters):
                if os.path.basename(ch["path"]) == base:
                    idx = i
                    break
        if idx is not None and idx != self.chapter_index:
            self.chapter_index = idx
            self.show_chapter()

    def _sync_toc(self):
        if not self.book or not self._toc_visible:
            return
        path = self.book.chapters[self.chapter_index].get("path", "")
        iid = self._toc_iid_by_path.get(path)
        if iid:
            self.toc_tree.selection_set(iid)
            self.toc_tree.see(iid)

    def _show_cover(self):
        self.cover_label.config(image="")
        self._cover_img = None
        if not self.book or not self.book.cover_data:
            return
        img = self._load_image(self.book.cover_data)
        if img is None:
            return
        self._cover_img = img
        self.cover_label.config(image=img)

    @staticmethod
    def _load_image(data, max_w=64, max_h=64):
        # PNG/GIF work natively; JPEG needs Pillow if installed
        try:
            img = tk.PhotoImage(data=data)
            w, h = img.width(), img.height()
            factor = max(1, -(-w // max_w), -(-h // max_h))
            return img.subsample(factor) if factor > 1 else img
        except tk.TclError:
            pass
        try:
            import io
            from PIL import Image, ImageTk
            im = Image.open(io.BytesIO(data))
            im.thumbnail((max_w, max_h))
            return ImageTk.PhotoImage(im)
        except Exception:
            return None

    def show_chapter(self):
        if not self.book or not self.book.chapters:
            return
        idx = self.chapter_index
        chapter = self.book.chapters[idx]
        total = len(self.book.chapters)

        self.chapter_label.config(text=f"Chapter {idx + 1} of {total}")
        self.btn_prev.config(state=tk.NORMAL if idx > 0 else tk.DISABLED)
        self.btn_next.config(state=tk.NORMAL if idx < total - 1 else tk.DISABLED)

        self.text.config(state=tk.NORMAL)
        self.text.delete("1.0", tk.END)
        self._img_refs = []
        for block in chapter["blocks"]:
            if block[0] == "text":
                self.text.insert(tk.END, block[1] + "\n\n")
            else:
                img = self._load_image(block[1], max_w=380, max_h=600)
                if img is not None:
                    self._img_refs.append(img)
                    self.text.image_create(tk.END, image=img)
                    self.text.insert(tk.END, "\n\n")
                else:
                    self.text.insert(tk.END, "[image]\n\n")
        self.text.config(state=tk.DISABLED)
        self.text.yview_moveto(0)
        self._sync_toc()

    def next_chapter(self):
        if self.book and self.chapter_index < len(self.book.chapters) - 1:
            self.chapter_index += 1
            self.show_chapter()

    def prev_chapter(self):
        if self.book and self.chapter_index > 0:
            self.chapter_index -= 1
            self.show_chapter()

    def increase_font(self):
        self.font_size = min(self.font_size + 1, 32)
        self.text.config(font=("Segoe UI", self.font_size))

    def decrease_font(self):
        self.font_size = max(self.font_size - 1, 8)
        self.text.config(font=("Segoe UI", self.font_size))

    def _show_welcome(self):
        self.text.config(state=tk.NORMAL)
        self.text.insert("1.0",
                         "My EPUB Reader By GCM\n\n"
                         "Use File > Open EPUB... (Ctrl+O) to open a book,\n"
                         "or drag and drop an .epub file onto the window.\n\n"
                         "Shortcuts:\n"
                         "  Ctrl+O   Open EPUB\n"
                         "  Ctrl+ / Ctrl-   Change font size\n"
                         "  Up / Down      Scroll line\n"
                         "  PgUp / PgDn    Scroll page\n"
                         "  Left / Right   Previous / next chapter\n")
        self.text.config(state=tk.DISABLED)


def main():
    app = EpubReader()
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith(".epub"):
        app.after(100, lambda: app.open_file_at(sys.argv[1]))
    app.mainloop()


if __name__ == "__main__":
    main()
