#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quita sobrantes de paginas web locales: javascript, reglas de removal_rules.json y tppabs."""

import json
import logging
import os
import queue
import re
import shutil
import sys
import threading
import time
import traceback
from urllib.parse import unquote, urlsplit, urlunsplit

import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    HAS_DND = True
except Exception:
    DND_FILES = None
    TkinterDnD = None
    HAS_DND = False

try:
    import soupsieve as _soupsieve
    from bs4 import BeautifulSoup, Comment
except Exception as exc:  # pragma: no cover
    raise SystemExit(f"Falta beautifulsoup4: {exc}")


def get_app_dir():
    env = os.environ.get("APP_DIR") or os.environ.get("WEB_QUITAR_SOBRANTES_DIR")
    if env:
        return os.path.abspath(env)
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


APP_DIR = get_app_dir()
RULES_PATH = os.path.join(APP_DIR, "removal_rules.json")
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")
LOG_PATH = os.path.join(APP_DIR, "web_quitar_sobrantes.log")

HTML_EXTS = {".html", ".htm", ".xhtml", ".shtml", ".dhtml"}
URL_ATTRS = {
    "href", "src", "action", "formaction", "poster", "data", "cite",
    "longdesc", "background", "dynsrc", "lowsrc", "profile", "manifest",
    "usemap", "codebase", "archive", "classid",
}
JS_URL_RE = re.compile(r"^\s*(?:javascript|vbscript)\s*:", re.IGNORECASE)
EVENT_ATTR_RE = re.compile(r"^on[a-z]{3,}$", re.IGNORECASE)
TPPABS_NAMES = {"tppabs"}

TEXT_SKIP_TAGS = {
    "html", "body", "head", "main", "article", "nav", "header", "footer",
    "aside", "form", "table", "select", "script", "style", "title", "meta",
    "link", "base", "br", "hr", "img", "input", "textarea", "option",
    "iframe", "object", "embed", "canvas", "svg", "math", "template",
    "noscript", "picture", "source", "track", "area", "map", "col",
    "colgroup", "datalist", "fieldset", "legend",
}
TEXT_MAX_DESCENDANTS = 40
TEXT_MAX_CHARS = 600
LOG_EVERY = 10

logger = logging.getLogger("web_quitar_sobrantes")
_LXML_SELECTOR_CACHE = {}


def is_within(path, parent):
    try:
        p = os.path.normcase(os.path.abspath(path))
        q = os.path.normcase(os.path.abspath(parent))
        return p != q and os.path.commonpath([p, q]) == q
    except Exception:
        return False


def load_rules(path):
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    selectors = []
    keywords = []
    tags = []

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "selectors" and isinstance(value, list):
                    for item in value:
                        if isinstance(item, str) and item.strip():
                            selectors.append(item.strip())
                elif key == "keywords" and isinstance(value, list):
                    for item in value:
                        if isinstance(item, str) and item.strip():
                            keywords.append(item.strip())
                elif key == "tags" and isinstance(value, list):
                    for item in value:
                        if isinstance(item, str) and item.strip():
                            tags.append(item.strip())
                else:
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(data)
    seen = set()
    uniq_selectors = []
    for sel in selectors:
        if sel not in seen:
            seen.add(sel)
            uniq_selectors.append(sel)
    seen_kw = set()
    uniq_keywords = []
    for kw in keywords:
        low = kw.lower()
        if low not in seen_kw:
            seen_kw.add(low)
            uniq_keywords.append(kw)
    seen_tags = set()
    uniq_tags = []
    for tag in tags:
        low = tag.lower()
        if low not in seen_tags:
            seen_tags.add(low)
            uniq_tags.append(tag)
    return uniq_selectors, uniq_keywords, uniq_tags


def load_settings():
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_settings(data):
    try:
        tmp = SETTINGS_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, SETTINGS_PATH)
    except Exception as exc:
        logger.error("No se pudo guardar settings.json: %s", exc, exc_info=True)


def _is_tppabs_name(name):
    name = unquote(name).strip().lower()
    return name in TPPABS_NAMES or name.startswith("tppabs[")


def remove_tppabs_param(url):
    if not url or "tppabs" not in url.lower():
        return url
    try:
        parts = urlsplit(url)
    except Exception:
        return url
    if not parts.query:
        return url
    kept = []
    changed = False
    for pair in parts.query.split("&"):
        if pair == "":
            continue
        name = pair.split("=", 1)[0]
        if _is_tppabs_name(name):
            changed = True
            continue
        kept.append(pair)
    if not changed:
        return url
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "&".join(kept), parts.fragment))


def decompose_outermost(elements, soup):
    uniq = []
    seen = set()
    for el in elements:
        key = id(el)
        if key not in seen:
            seen.add(key)
            uniq.append(el)
    cand_ids = set(id(el) for el in uniq)
    to_remove = []
    for el in uniq:
        parent = el.parent
        skip = False
        while parent is not None and parent is not soup:
            if id(parent) in cand_ids:
                skip = True
                break
            parent = parent.parent
        if not skip:
            to_remove.append(el)
    removed = 0
    for el in to_remove:
        try:
            el.decompose()
            removed += 1
        except Exception:
            logger.debug("No se pudo eliminar un elemento", exc_info=True)
    return removed


def remove_by_selectors(soup, selectors):
    if not selectors:
        return 0
    valid = []
    for sel in selectors:
        try:
            _soupsieve.compile(sel)
            valid.append(sel)
        except Exception:
            logger.warning("Selector invalido en removal_rules.json: %r", sel)
    if not valid:
        return 0
    matches = []
    try:
        matches = soup.select(",".join(valid))
    except Exception:
        logger.warning("Fallo select() combinado; se usara selector por selector", exc_info=True)
        for sel in valid:
            try:
                matches.extend(soup.select(sel))
            except Exception:
                logger.warning("Selector fallo en select(): %r", sel)
    return decompose_outermost(matches, soup)


def _text_candidate(el):
    if el is None or getattr(el, "name", None) in (None, "[document]"):
        return False
    name = el.name
    if name in TEXT_SKIP_TAGS:
        return False
    try:
        descendants = el.find_all(True)
    except Exception:
        return False
    if len(descendants) > TEXT_MAX_DESCENDANTS:
        return False
    try:
        text = el.get_text(" ", strip=True)
    except Exception:
        return False
    if not text or len(text) > TEXT_MAX_CHARS:
        return False
    return True


def remove_by_keywords(soup, keywords):
    kws = [k.lower() for k in keywords if k and k.strip()]
    if not kws:
        return 0
    targets = {}
    for string in soup.find_all(string=True):
        if isinstance(string, Comment):
            continue
        try:
            low = str(string).lower()
        except Exception:
            continue
        if not any(k in low for k in kws):
            continue
        node = string.parent
        if node is not None and _text_candidate(node):
            targets[id(node)] = node
    return decompose_outermost(list(targets.values()), soup)


def clean_urls_and_js_attrs(soup, remove_js=True):
    params_removed = 0
    js_attrs_removed = 0
    js_urls_removed = 0
    for tag in soup.find_all(True):
        for attr in list(tag.attrs.keys()):
            a = attr.lower()
            if EVENT_ATTR_RE.match(a):
                if remove_js:
                    try:
                        del tag[attr]
                        js_attrs_removed += 1
                    except Exception:
                        pass
                continue
            if _is_tppabs_name(a):
                try:
                    del tag[attr]
                    params_removed += 1
                except Exception:
                    pass
                continue
            if a not in URL_ATTRS:
                continue
            value = tag.get(attr)
            values = value if isinstance(value, list) else [value]
            new_values = []
            drop_attr = False
            for item in values:
                if not isinstance(item, str):
                    new_values.append(item)
                    continue
                stripped = item.strip()
                if remove_js and JS_URL_RE.match(stripped):
                    js_urls_removed += 1
                    drop_attr = True
                    continue
                new_item = remove_tppabs_param(item)
                if new_item != item:
                    params_removed += 1
                new_values.append(new_item)
            if drop_attr:
                try:
                    del tag[attr]
                except Exception:
                    pass
            elif new_values:
                try:
                    tag[attr] = new_values if isinstance(value, list) else new_values[0]
                except Exception:
                    pass
    return params_removed, js_attrs_removed, js_urls_removed


def _ensure_meta_utf8(soup):
    meta = soup.find("meta", charset=True)
    if meta is not None:
        try:
            meta["charset"] = "utf-8"
        except Exception:
            pass
        return
    meta = soup.find("meta", attrs={"http-equiv": re.compile("content-type", re.IGNORECASE)})
    if meta is not None and meta.get("content"):
        try:
            meta["content"] = re.sub(
                r"charset=[^;\s]+", "charset=utf-8", meta["content"], flags=re.IGNORECASE
            )
        except Exception:
            pass


def _lxml_xpaths(selectors):
    key = tuple(selectors)
    cached = _LXML_SELECTOR_CACHE.get(key)
    if cached is not None:
        return cached
    try:
        import lxml.cssselect as cs
    except Exception:
        return None
    xpaths = []
    for sel in selectors:
        try:
            xpaths.append(cs.CSSSelector(sel).path)
        except Exception:
            logger.warning("Selector invalido para cssselect: %r", sel)
            return None
    _LXML_SELECTOR_CACHE[key] = xpaths
    return xpaths


def remove_by_selectors_lxml(data, selectors):
    try:
        import lxml.html
        import lxml.cssselect  # noqa: F401
    except Exception:
        return None
    xpaths = _lxml_xpaths(selectors)
    if xpaths is None:
        return None
    try:
        doc = lxml.html.document_fromstring(data)
    except Exception:
        try:
            doc = lxml.html.fromstring(data)
        except Exception:
            return None
    if doc is None:
        return None
    doctype_m = re.search(br"<!DOCTYPE[^>]*>", data[:8192], re.IGNORECASE)
    doctype = doctype_m.group(0) if doctype_m else b""
    matches = []
    seen_paths = set()
    try:
        for xp in xpaths:
            for el in doc.xpath(xp):
                path = el.getroottree().getpath(el)
                if path in seen_paths:
                    continue
                seen_paths.add(path)
                matches.append((path, el))
    except Exception:
        return None
    paths = set(p for p, _ in matches)
    to_remove = []
    for path, el in matches:
        anc = path
        inner = False
        while "/" in anc:
            anc = anc.rsplit("/", 1)[0]
            if anc in paths:
                inner = True
                break
        if not inner:
            to_remove.append(el)
    removed = 0
    for el in to_remove:
        parent = el.getparent()
        if parent is None:
            continue
        tail = el.tail
        if tail:
            prev = el.getprevious()
            if prev is not None:
                prev.tail = (prev.tail or "") + tail
            else:
                parent.text = (parent.text or "") + tail
        try:
            parent.remove(el)
            removed += 1
        except Exception:
            pass
    try:
        enc = doc.docinfo.encoding or "utf-8"
    except Exception:
        enc = "utf-8"
    try:
        out = lxml.html.tostring(doc, encoding=enc, method="html")
    except Exception:
        try:
            out = lxml.html.tostring(doc, encoding="UTF-8", method="html")
        except Exception:
            return None
    if isinstance(out, str):
        try:
            out = out.encode(enc, errors="replace")
        except Exception:
            out = out.encode("utf-8", errors="replace")
    if doctype and not out.lstrip()[:9].lower().startswith(b"<!doctype"):
        out = doctype + b"\n" + out
    return out, removed


def resolve_tppabs_to_href(soup):
    """Sustituye el href original por el valor de tppabs (la URL correcta)."""
    resolved = 0
    for tag in soup.find_all(True):
        tpp_attr = None
        for attr in list(tag.attrs.keys()):
            if _is_tppabs_name(attr):
                tpp_attr = attr
                break
        if tpp_attr is None or "href" not in tag.attrs:
            continue
        try:
            tag["href"] = tag[tpp_attr]
            del tag[tpp_attr]
            resolved += 1
        except Exception:
            pass
    return resolved


def process_html_bytes(data, selectors, keywords, tags, remove_tags, remove_js=True, tppabs_to_href=True):
    used_lxml = False
    selectors_removed = 0
    work = data
    if selectors:
        res = remove_by_selectors_lxml(data, selectors)
        if res is not None:
            work, selectors_removed = res
            used_lxml = True
    soup = BeautifulSoup(work, "html.parser")
    stats = {
        "scripts": 0,
        "selectors_removed": selectors_removed,
        "keywords_removed": 0,
        "params": 0,
        "js_attrs": 0,
        "js_urls": 0,
        "tags": 0,
    }
    if remove_js:
        for script in soup.find_all("script"):
            try:
                script.decompose()
                stats["scripts"] += 1
            except Exception:
                pass
    if remove_tags:
        for tag_name in tags:
            for el in soup.find_all(tag_name):
                try:
                    el.decompose()
                    stats["tags"] += 1
                except Exception:
                    pass
    if not used_lxml:
        stats["selectors_removed"] = remove_by_selectors(soup, selectors)
    stats["keywords_removed"] = remove_by_keywords(soup, keywords)
    if tppabs_to_href:
        resolve_tppabs_to_href(soup)
    stats["params"], stats["js_attrs"], stats["js_urls"] = clean_urls_and_js_attrs(soup, remove_js)

    original_encoding = getattr(soup, "original_encoding", None) or "utf-8"
    text = str(soup)
    try:
        out = text.encode(original_encoding)
    except Exception:
        _ensure_meta_utf8(soup)
        text = str(soup)
        out = text.encode("utf-8", errors="replace")
    return out, stats


def iter_input_files(root, exclude_dirs):
    exclude_norm = [os.path.normcase(os.path.abspath(p)) for p in exclude_dirs]
    for dirpath, dirnames, filenames in os.walk(root):
        kept = []
        for d in dirnames:
            full = os.path.join(dirpath, d)
            norm = os.path.normcase(os.path.abspath(full))
            if norm in exclude_norm or any(is_within(full, ex) for ex in exclude_norm):
                continue
            kept.append(d)
        dirnames[:] = kept
        for filename in filenames:
            yield os.path.join(dirpath, filename)


def worker(inp, out, rules_path, q, pause_event, stop_event, keep_prev=False, skip_noext=False, remove_tags=False, remove_js=True, tppabs_to_href=True, use_rules=True):
    agg = {
        "files": 0, "html": 0, "copied": 0, "skipped": 0, "scripts": 0,
        "selectors_removed": 0, "keywords_removed": 0, "params": 0,
        "js_attrs": 0, "js_urls": 0, "tags": 0, "errors": 0,
    }
    try:
        selectors, keywords, tags = load_rules(rules_path)
        logger.info("Reglas cargadas desde %s: %d selectores, %d palabras clave, %d etiquetas", rules_path, len(selectors), len(keywords), len(tags))
        q.put(("rules", len(selectors), len(keywords), len(tags)))
    except Exception as exc:
        logger.error("No se pudieron cargar las reglas: %s", exc, exc_info=True)
        q.put(("log", f"AVISO: no se pudieron cargar las reglas ({exc}). Solo se quitara javascript y tppabs."))
        selectors, keywords, tags = [], [], []

    if not use_rules:
        selectors, keywords, tags = [], [], []
        logger.info("Uso de removal_rules.json desactivado")
        q.put(("log", "AVISO: removal_rules.json desactivado (no se aplican selectores, palabras clave ni etiquetas)."))

    try:
        os.makedirs(out, exist_ok=True)
    except Exception as exc:
        logger.error("No se pudo crear la carpeta de salida: %s", exc, exc_info=True)
        q.put(("error", "", f"No se pudo crear la carpeta de salida: {exc}"))
        q.put(("done", agg))
        return

    files = []
    try:
        files = [p for p in iter_input_files(inp, [out]) if os.path.isfile(p)]
    except Exception as exc:
        logger.error("Error leyendo carpeta de entrada: %s", exc, exc_info=True)
        q.put(("error", "", f"Error leyendo la carpeta de entrada: {exc}"))
        q.put(("done", agg))
        return

    total = len(files)
    logger.info("Proceso iniciado: entrada=%s salida=%s archivos=%d", inp, out, total)
    q.put(("progress", 0, total, ""))
    q.put(("log", f"Archivos encontrados: {total}"))

    since_log = 0
    for index, path in enumerate(files, 1):
        while not pause_event.is_set() and not stop_event.is_set():
            time.sleep(0.05)
        if stop_event.is_set():
            logger.info("Proceso detenido por el usuario tras %d/%d archivos", index - 1, total)
            q.put(("stopped", agg))
            return

        try:
            rel = os.path.relpath(path, inp)
        except Exception:
            rel = path
        q.put(("progress", index - 1, total, rel))
        try:
            dest = os.path.join(out, rel)
            ext = os.path.splitext(path)[1].lower()
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if skip_noext and not ext:
                agg["skipped"] += 1
            elif ext in HTML_EXTS and keep_prev and os.path.isfile(dest):
                agg["skipped"] += 1
                q.put(("log", f"[{index}/{total}] Procesado."))
            elif ext in HTML_EXTS:
                with open(path, "rb") as fh:
                    data = fh.read()
                out_data, st = process_html_bytes(data, selectors, keywords, tags, remove_tags, remove_js, tppabs_to_href)
                with open(dest, "wb") as fh:
                    fh.write(out_data)
                agg["html"] += 1
                for key in ("scripts", "selectors_removed", "keywords_removed", "params", "js_attrs", "js_urls", "tags"):
                    agg[key] += st[key]
            elif ext == ".js" and remove_js:
                agg["skipped"] += 1
            elif os.path.isfile(dest):
                agg["skipped"] += 1
                q.put(("log", f"[{index}/{total}] Copiado."))
            else:
                shutil.copy2(path, dest)
                agg["copied"] += 1
        except Exception as exc:
            agg["errors"] += 1
            logger.error("Error procesando %s: %s", path, exc, exc_info=True)
            q.put(("error", rel, str(exc)))

        agg["files"] = index
        q.put(("progress", index, total, rel))
        since_log += 1
        if since_log >= LOG_EVERY or index == total:
            since_log = 0
            q.put(("log", (
                f"[{index}/{total}] HTML:{agg['html']} copiados:{agg['copied']} "
                f"scripts:{agg['scripts']} etiquetas:{agg['tags']} "
                f"errores:{agg['errors']}"
            )))

    logger.info(
        "Proceso finalizado: archivos=%d html=%d copiados=%d omitidos=%d "
        "scripts=%d selectores=%d textos=%d tppabs=%d attrsJS=%d urlsJS=%d etiquetas=%d errores=%d",
        agg["files"], agg["html"], agg["copied"], agg["skipped"], agg["scripts"],
        agg["selectors_removed"], agg["keywords_removed"], agg["params"],
        agg["js_attrs"], agg["js_urls"], agg["tags"], agg["errors"],
    )
    q.put(("done", agg))


def parse_drop_paths(data):
    data = (data or "").strip()
    if not data:
        return []
    tokens = re.findall(r"\{[^{}]*\}|[^\s]+", data)
    paths = []
    for token in tokens:
        path = token
        if path.startswith("{") and path.endswith("}"):
            path = path[1:-1]
        path = path.strip().strip('"').strip("'")
        if path:
            paths.append(path)
    return paths


class App:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.pause_event = None
        self.stop_event = None
        self.worker_thread = None
        self._total = 0
        self._last_done = 0
        self._set_window_icon()
        self._build_ui()
        self._setup_dnd()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._load_settings()
        self.poll_queue()

    def _set_window_icon(self):
        icon_path = os.path.join(APP_DIR, "web_quitar_sobrantes.ico")
        if os.path.isfile(icon_path):
            try:
                self.root.iconbitmap(icon_path)
            except Exception:
                logger.debug("No se pudo aplicar el icono de la ventana", exc_info=True)

    def _build_ui(self):
        root = self.root
        root.title("Web - Quitar sobrantes")
        root.geometry("860x620")
        root.minsize(720, 520)

        pad = {"padx": 8, "pady": 4}
        frm_top = ttk.Frame(root)
        frm_top.pack(fill="x", **pad)

        ttk.Label(frm_top, text="Carpeta de entrada:").grid(row=0, column=0, sticky="w")
        self.in_var = tk.StringVar()
        self.in_entry = ttk.Entry(frm_top, textvariable=self.in_var, width=70)
        self.in_entry.grid(row=0, column=1, sticky="we", padx=4)
        ttk.Button(frm_top, text="Examinar...", command=self.browse_input).grid(row=0, column=2)

        ttk.Label(frm_top, text="Carpeta de salida:").grid(row=1, column=0, sticky="w")
        self.out_var = tk.StringVar()
        self.out_entry = ttk.Entry(frm_top, textvariable=self.out_var, width=70)
        self.out_entry.grid(row=1, column=1, sticky="we", padx=4)
        ttk.Button(frm_top, text="Examinar...", command=self.browse_output).grid(row=1, column=2)

        ttk.Label(
            frm_top,
            text="Arrastra carpetas a los cuadros (o usa Examinar). Reglas: removal_rules.json junto a la app.",
        ).grid(row=2, column=0, columnspan=3, sticky="w")
        frm_top.columnconfigure(1, weight=1)

        frm_rules = ttk.Frame(root)
        frm_rules.pack(fill="x", **pad)
        self.rules_var = tk.StringVar(value="Cargando reglas...")
        ttk.Label(frm_rules, textvariable=self.rules_var).pack(side="left")

        frm_btns = ttk.Frame(root)
        frm_btns.pack(fill="x", **pad)
        self.btn_start = ttk.Button(frm_btns, text="Iniciar", command=self.start)
        self.btn_start.pack(side="left", padx=4)
        self.btn_pause = ttk.Button(frm_btns, text="Pausar", command=self.toggle_pause, state="disabled")
        self.btn_pause.pack(side="left", padx=4)
        self.btn_stop = ttk.Button(frm_btns, text="Parar", command=self.stop, state="disabled")
        self.btn_stop.pack(side="left", padx=4)
        self.keep_prev_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            frm_btns, text="Conservar páginas previas", variable=self.keep_prev_var,
            command=self._save_settings
        ).pack(side="left", padx=8)
        self.skip_noext_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            frm_btns, text="Omitir archivos sin extensión", variable=self.skip_noext_var,
            command=self._save_settings
        ).pack(side="left", padx=8)
        self.remove_tags_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            frm_btns, text="Eliminar etiquetas (meta, link)", variable=self.remove_tags_var,
            command=self._save_settings
        ).pack(side="left", padx=8)
        self.remove_js_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            frm_btns, text="Eliminar javascript y omitir *.js", variable=self.remove_js_var,
            command=self._save_settings
        ).pack(side="left", padx=8)
        self.use_rules_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            frm_btns, text="Usar removal_rules.json", variable=self.use_rules_var,
            command=self._save_settings
        ).pack(side="left", padx=8)
        self.tppabs_to_href_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            frm_btns, text="Resolver tppabs -> href", variable=self.tppabs_to_href_var,
            command=self._save_settings
        ).pack(side="left", padx=8)
        self.status_var = tk.StringVar(value="Listo")
        ttk.Label(frm_btns, textvariable=self.status_var).pack(side="left", padx=16)

        self.progress = ttk.Progressbar(root, orient="horizontal", mode="determinate")
        self.progress.pack(fill="x", **pad)
        self.counts_var = tk.StringVar(value="")
        ttk.Label(root, textvariable=self.counts_var).pack(anchor="w", **pad)

        self.log = scrolledtext.ScrolledText(root, height=16, wrap="word", state="disabled")
        self.log.pack(fill="both", expand=True, **pad)

        self.in_entry.bind("<Button-3>", lambda e: self._entry_menu(e, self.in_var, self.browse_input))
        self.out_entry.bind("<Button-3>", lambda e: self._entry_menu(e, self.out_var, self.browse_output))
        self.log.bind("<Button-3>", self._log_menu)

        self._refresh_rules_label()

    def _refresh_rules_label(self):
        try:
            selectors, keywords, tags = load_rules(RULES_PATH)
            self.rules_var.set(
                f"Reglas: {len(selectors)} selectores, {len(keywords)} palabras clave, "
                f"{len(tags)} etiquetas ({os.path.basename(RULES_PATH)})"
            )
        except Exception as exc:
            self.rules_var.set(f"Reglas: no se pudo leer removal_rules.json ({exc})")

    def _load_settings(self):
        settings = load_settings()
        if settings.get("input"):
            self.in_var.set(str(settings["input"]))
        if settings.get("output"):
            self.out_var.set(str(settings["output"]))
        geometry = settings.get("geometry")
        if geometry:
            try:
                self.root.geometry(str(geometry))
            except Exception:
                logger.debug("Geometria guardada invalida", exc_info=True)
        if "keep_prev" in settings:
            self.keep_prev_var.set(bool(settings["keep_prev"]))
        if "skip_noext" in settings:
            self.skip_noext_var.set(bool(settings["skip_noext"]))
        if "remove_tags" in settings:
            self.remove_tags_var.set(bool(settings["remove_tags"]))
        if "remove_js" in settings:
            self.remove_js_var.set(bool(settings["remove_js"]))
        if "use_rules" in settings:
            self.use_rules_var.set(bool(settings["use_rules"]))
        if "tppabs_to_href" in settings:
            self.tppabs_to_href_var.set(bool(settings["tppabs_to_href"]))

    def _save_settings(self):
        save_settings({
            "input": self.in_var.get().strip(),
            "output": self.out_var.get().strip(),
            "geometry": self.root.geometry(),
            "keep_prev": bool(self.keep_prev_var.get()),
            "skip_noext": bool(self.skip_noext_var.get()),
            "remove_tags": bool(self.remove_tags_var.get()),
            "remove_js": bool(self.remove_js_var.get()),
            "use_rules": bool(self.use_rules_var.get()),
            "tppabs_to_href": bool(self.tppabs_to_href_var.get()),
        })

    def _on_close(self):
        if self.worker_thread is not None and self.worker_thread.is_alive():
            if not messagebox.askyesno(
                "Cerrar",
                "Hay un proceso en curso.\n\nSe guardaran los settings y se cerrara la aplicacion.\n¿Continuar?",
            ):
                return
        self._save_settings()
        self.root.destroy()

    def _setup_dnd(self):
        if not HAS_DND:
            return
        for entry in (self.in_entry, self.out_entry):
            try:
                entry.drop_target_register(DND_FILES)
                entry.dnd_bind("<<Drop>>", lambda event, ent=entry: self.on_drop(event, ent))
            except Exception:
                logger.debug("No se pudo registrar DnD en una entrada", exc_info=True)

    def on_drop(self, event, entry):
        paths = parse_drop_paths(getattr(event, "data", ""))
        chosen = None
        for path in paths:
            if os.path.isdir(path):
                chosen = path
                break
            if os.path.isfile(path):
                chosen = os.path.dirname(path)
                break
        if chosen:
            var = self.in_var if entry is self.in_entry else self.out_var
            var.set(os.path.normpath(chosen))

    def browse_input(self):
        path = filedialog.askdirectory(title="Carpeta de entrada")
        if path:
            self.in_var.set(os.path.normpath(path))

    def browse_output(self):
        path = filedialog.askdirectory(title="Carpeta de salida")
        if path:
            self.out_var.set(os.path.normpath(path))

    def _entry_menu(self, event, var, browse):
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Examinar...", command=browse)
        menu.add_command(label="Pegar", command=lambda: self._paste(var))
        menu.add_separator()
        menu.add_command(label="Limpiar", command=lambda: var.set(""))
        menu.tk_popup(event.x_root, event.y_root)

    def _paste(self, var):
        try:
            text = self.root.clipboard_get()
        except Exception:
            return
        text = text.strip().strip('"').strip("'")
        if text:
            var.set(os.path.normpath(text))

    def _log_menu(self, event):
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Copiar todo", command=self._copy_log)
        menu.add_separator()
        menu.add_command(label="Limpiar registro", command=self._clear_log)
        menu.tk_popup(event.x_root, event.y_root)

    def _copy_log(self):
        try:
            text = self.log.get("1.0", "end-1c")
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
        except Exception:
            logger.debug("No se pudo copiar el registro", exc_info=True)

    def _clear_log(self):
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")

    def _validate(self):
        inp = self.in_var.get().strip().strip('"')
        out = self.out_var.get().strip().strip('"')
        if not inp or not out:
            messagebox.showerror("Faltan carpetas", "Indica la carpeta de entrada y la de salida.")
            return None
        if not os.path.isdir(inp):
            messagebox.showerror("Entrada invalida", f"La carpeta de entrada no existe:\n{inp}")
            return None
        if os.path.exists(out) and not os.path.isdir(out):
            messagebox.showerror("Salida invalida", f"La salida existe y no es una carpeta:\n{out}")
            return None
        if os.path.normcase(os.path.abspath(inp)) == os.path.normcase(os.path.abspath(out)):
            messagebox.showerror("Carpetas iguales", "La entrada y la salida no pueden ser la misma carpeta.")
            return None
        inp_abs = os.path.abspath(inp)
        out_abs = os.path.abspath(out)
        if is_within(inp_abs, out_abs) or is_within(out_abs, inp_abs):
            messagebox.showerror(
                "Carpetas anidadas",
                "La entrada y la salida no pueden estar una dentro de la otra.\nElige dos carpetas separadas.",
            )
            return None
        return inp, out

    def start(self):
        validated = self._validate()
        if not validated:
            return
        inp, out = validated
        self._save_settings()
        self.pause_event = threading.Event()
        self.pause_event.set()
        self.stop_event = threading.Event()
        self.btn_start.config(state="disabled")
        self.btn_pause.config(state="normal", text="Pausar")
        self.btn_stop.config(state="normal")
        self.status_var.set("Procesando...")
        self.progress.configure(maximum=1, value=0)
        self.counts_var.set("")
        self._total = 0
        self._last_done = 0
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")
        self._log("Inicio: " + inp + "  ->  " + out)
        self.worker_thread = threading.Thread(
            target=worker,
            args=(inp, out, RULES_PATH, self.q, self.pause_event, self.stop_event,
                  self.keep_prev_var.get(), self.skip_noext_var.get(), self.remove_tags_var.get(),
                  self.remove_js_var.get(), self.tppabs_to_href_var.get(), self.use_rules_var.get()),
            daemon=True,
        )
        self.worker_thread.start()

    def toggle_pause(self):
        if self.pause_event is None:
            return
        if self.pause_event.is_set():
            self.pause_event.clear()
            self.btn_pause.config(text="Reanudar")
            self.status_var.set("En pausa")
        else:
            self.pause_event.set()
            self.btn_pause.config(text="Pausar")
            self.status_var.set("Procesando...")

    def stop(self):
        if self.stop_event is not None:
            self.stop_event.set()
            self.status_var.set("Deteniendo...")
            self.btn_stop.config(state="disabled")

    def _log(self, text):
        self.log.config(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.config(state="disabled")

    def poll_queue(self):
        try:
            while True:
                msg = self.q.get_nowait()
                self._handle(msg)
        except queue.Empty:
            pass
        self.root.after(100, self.poll_queue)

    def _handle(self, msg):
        kind = msg[0]
        if kind == "rules":
            self._refresh_rules_label()
        elif kind == "log":
            self._log(msg[1])
        elif kind == "error":
            self._log(f"ERROR {msg[1]}: {msg[2]}")
        elif kind == "progress":
            _, done, total, current = msg
            self._total = total
            self._last_done = done
            if total > 0:
                self.progress.configure(maximum=total, value=done)
                self.status_var.set(f"{done}/{total} - {current}")
            else:
                self.progress.configure(maximum=1, value=0)
                self.status_var.set("Sin archivos")
        elif kind in ("done", "stopped"):
            agg = msg[1]
            self.btn_start.config(state="normal")
            self.btn_pause.config(state="disabled", text="Pausar")
            self.btn_stop.config(state="disabled")
            if self._total > 0:
                self.progress.configure(
                    maximum=self._total,
                    value=self._total if kind == "done" else self._last_done,
                )
            else:
                self.progress.configure(maximum=1, value=0)
            self.counts_var.set(
                f"HTML:{agg['html']} copiados:{agg['copied']} omitidos:{agg['skipped']} scripts:{agg['scripts']} "
                f"selectores:{agg['selectors_removed']} textos:{agg['keywords_removed']} "
                f"tppabs:{agg['params']} attrsJS:{agg['js_attrs']} urlsJS:{agg['js_urls']} etiquetas:{agg['tags']} errores:{agg['errors']}"
            )
            if kind == "done":
                self.status_var.set("Finalizado")
                self._log("FIN. " + self.counts_var.get())
            else:
                self.status_var.set("Detenido")
                self._log("DETENIDO por el usuario. " + self.counts_var.get())


def setup_logging():
    logger.handlers.clear()
    handler = logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    def _thread_hook(args):
        logger.error(
            "Excepcion en hilo %s",
            getattr(args.thread, "name", "?"),
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    threading.excepthook = _thread_hook

    import atexit as _atexit_app
    import sys as _sys_app

    _APP_STATE = {"fatal": False}

    def _excepthook_app(exc_type, exc, tb):
        _APP_STATE["fatal"] = True
        logger.error("Error fatal no controlado", exc_info=(exc_type, exc, tb))

    _sys_app.excepthook = _excepthook_app

    def _log_shutdown():
        modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
        logger.info("Aplicacion cerrada: %s", modo)

    _atexit_app.register(_log_shutdown)


def set_app_user_model_id():
    """Fija un AppUserModelID propio para que Windows muestre el icono de la app en la barra de tareas."""
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "Gerardo.Castro.Mtz.WebQuitarSobrantes"
        )
    except Exception:
        logger.debug("No se pudo fijar el AppUserModelID", exc_info=True)


def main():
    setup_logging()
    set_app_user_model_id()
    logger.info("Aplicacion iniciada (pid %s)", os.getpid())
    try:
        root = TkinterDnD.Tk() if HAS_DND else tk.Tk()
    except Exception:
        root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logger.error("Error fatal en la aplicacion", exc_info=True)
        traceback.print_exc()
        raise
