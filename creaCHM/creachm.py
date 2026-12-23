import argparse
import html
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

logger = logging.getLogger("creachm")


def find_hhc():
    candidates = []
    env_path = os.environ.get("HHC_PATH")
    env_home = os.environ.get("HHC_HOME")
    if env_path:
        candidates.append(Path(env_path))
    if env_home:
        candidates.append(Path(env_home) / "hhc.exe")
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    pfx86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    candidates.append(Path(pf) / "HTML Help Workshop" / "hhc.exe")
    candidates.append(Path(pfx86) / "HTML Help Workshop" / "hhc.exe")
    for c in candidates:
        if c and c.exists():
            return c
    return None


def normalize_rel_path(base, path):
    rel = os.path.relpath(path, base)
    return rel.replace("/", "\\")

def is_unc_path(p: Path):
    try:
        s = str(p)
        return s.startswith("\\\\")
    except Exception:
        return False


PROJECT_FILE_NAMES = {"project.hhp", "project.hhc", "project.hhk"}
STAGING_DIR_NAME = "_creachm_build"


def collect_files(input_dir):
    html_exts = {".html", ".htm"}
    html_files = []
    asset_files = []
    for root, dirs, files in os.walk(input_dir):
        dirs[:] = [d for d in dirs if d != STAGING_DIR_NAME]
        for f in files:
            if f.lower() in PROJECT_FILE_NAMES:
                continue
            p = Path(root) / f
            if p.suffix.lower() in html_exts:
                html_files.append(p)
            else:
                asset_files.append(p)
    html_files.sort()
    asset_files.sort()
    return html_files, asset_files


def _decode_html_bytes(data: bytes) -> str:
    head = data[:8192]
    enc = None
    m = re.search(rb"charset\s*=\s*[\"']?\s*([A-Za-z0-9_\-]+)", head, re.IGNORECASE)
    if m:
        try:
            enc = m.group(1).decode("ascii")
        except Exception:
            enc = None
    if enc:
        try:
            return data.decode(enc, errors="replace")
        except (LookupError, UnicodeDecodeError):
            pass
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def extract_title(html_path):
    try:
        with open(html_path, "rb") as fh:
            content = _decode_html_bytes(fh.read(262144))
        m = re.search(r"<title[^>]*>(.*?)</title>", content, flags=re.IGNORECASE | re.DOTALL)
        if m:
            return html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()
    except Exception:
        pass
    return Path(html_path).stem


def pick_default_topic(html_files, base_dir):
    # Prefer an index/default at root
    root_indexes = []
    shallow_indexes = []
    for p in html_files:
        name = p.name.lower()
        rel = Path(os.path.relpath(p, base_dir))
        depth = len(rel.parts) - 1
        if name in {"index.html", "index.htm", "default.html", "default.htm"}:
            if depth == 0:
                root_indexes.append(p)
            else:
                shallow_indexes.append((depth, p))
    if root_indexes:
        return normalize_rel_path(base_dir, sorted(root_indexes, key=lambda x: x.name.lower())[0])
    if shallow_indexes:
        depth, p = sorted(shallow_indexes, key=lambda t: (t[0], t[1].name.lower()))[0]
        return normalize_rel_path(base_dir, p)
    # Else choose the shallowest html overall
    if html_files:
        by_depth = []
        for p in html_files:
            rel = Path(os.path.relpath(p, base_dir))
            depth = len(rel.parts) - 1
            by_depth.append((depth, str(rel).lower(), p))
        _, _, pick = sorted(by_depth, key=lambda t: (t[0], t[1]))[0]
        return normalize_rel_path(base_dir, pick)
    return None


def _xml_attr(text):
    return html.escape(str(text), quote=True)


def _ini_value(text):
    return re.sub(r"\s+", " ", str(text)).strip()


def build_hhp(compiled_file, contents_name, index_name, default_topic, files, base_dir, language=None, title=None, win_width=640, win_height=480, win_x=0, win_y=0):
    lines = []
    lines.append("[OPTIONS]")
    if title:
        lines.append(f"Title={_ini_value(title)}")
    lines.append("Default Window=main")
    lines.append("Binary TOC=Yes")
    if language:
        lines.append(f"Language={language}")
    lines.append(f"Compiled file={compiled_file}")
    lines.append(f"Contents file={contents_name}")
    lines.append(f"Index file={index_name}")
    if default_topic:
        lines.append(f"Default topic={default_topic}")
    win_title = _ini_value(title) if title else "creaCHM"
    win_title = win_title.replace('"', "'")
    def_file = _ini_value(default_topic) if default_topic else ""
    if not def_file:
        for f in files:
            if Path(f).suffix.lower() in {".html", ".htm"}:
                def_file = normalize_rel_path(base_dir, f)
                break
    lines.append("")
    lines.append("[WINDOWS]")
    try:
        w = max(100, int(win_width))
    except (TypeError, ValueError):
        w = 640
    try:
        h = max(80, int(win_height))
    except (TypeError, ValueError):
        h = 480
    try:
        x = int(win_x)
    except (TypeError, ValueError):
        x = 0
    try:
        y = int(win_y)
    except (TypeError, ValueError):
        y = 0
    lines.append(
        f'main="{win_title}","{contents_name}","{index_name}","{def_file}","{def_file}",'
        f",,,,0x63520,200,0x10384e,[{x},{y},{x + w},{y + h}],,,,,,,0"
    )
    lines.append("")
    lines.append("[FILES]")
    for p in files:
        rel = normalize_rel_path(base_dir, p)
        lines.append(rel)
    return "\n".join(lines)


def write_text(path, text):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)

def write_text_enc(path, text, encoding="cp1252"):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding=encoding, errors="replace") as fh:
        fh.write(text)


def _recycle_path(path):
    try:
        p = Path(path).resolve()
        if not p.exists():
            return True
        if os.name != "nt":
            return False
        fn = "DeleteDirectory" if p.is_dir() else "DeleteFile"
        quoted = str(p).replace("'", "''")
        script = (
            "Add-Type -AssemblyName Microsoft.VisualBasic\n"
            f"[Microsoft.VisualBasic.FileIO.FileSystem]::{fn}('{quoted}','OnlyErrorDialogs','SendToRecycleBin')\n"
        )
        with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8") as tf:
            tf.write(script)
            ps1 = tf.name
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1],
                capture_output=True, text=True, timeout=120,
            )
            return proc.returncode == 0 and not p.exists()
        finally:
            try:
                os.unlink(ps1)
            except Exception:
                pass
    except Exception:
        return False


def clear_project_files(base_dir: Path):
    for name in ("project.hhp", "project.hhc", "project.hhk"):
        _recycle_path(base_dir / name)
    staging = base_dir / STAGING_DIR_NAME
    if staging.exists():
        if not _recycle_path(staging):
            shutil.rmtree(staging, ignore_errors=True)

def compile_chm(hhc_path, hhp_path):
    try:
        proc = subprocess.run([str(hhc_path), str(hhp_path)], capture_output=True, text=True, cwd=str(Path(hhp_path).parent))
        return proc.returncode, proc.stdout + "\n" + proc.stderr
    except Exception as e:
        msg = str(e)
        try:
            import errno as _errno
            if isinstance(e, OSError) and getattr(e, "errno", None) == _errno.EINVAL:
                msg += "\nSugerencias: Verifique que la ruta del CHM y del proyecto no sea UNC, no tenga caracteres inválidos (: * ? \" < > |) y que la carpeta de salida exista. También evite rutas muy largas (>260)."
        except Exception:
            pass
        return -1, msg


def _sanitize_html(text, remove_links=False, remove_js=False, strip_targets=False):
    if strip_targets:
        # CHM/HTML Help no soporta target="_blank"/"_new": la navegacion debe
        # ocurrir en la misma ventana de ayuda. Se quita el atributo de <a>/<area>.
        def _strip(m):
            return re.sub(r"(?i)\s+target\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", "", m.group(0))
        text = re.sub(r"(?is)<a\b[^>]*>", _strip, text)
        text = re.sub(r"(?is)<area\b[^>]*>", _strip, text)
    if remove_js:
        text = re.sub(r"(?is)<script\b[^>]*>.*?</script>", "", text)
        # Remove event handler attributes like onclick="...", onload='...'
        text = re.sub(r"(?i)\s+on\w+\s*=\s*\".*?\"", "", text)
        text = re.sub(r"(?i)\s+on\w+\s*=\s*'.*?'", "", text)
        # Neutralize javascript: pseudo-URLs
        text = re.sub(r"(?i)(href|src)\s*=\s*([\"'])javascript:.*?\2", r"\1=\"#\"", text)
    if remove_links:
        # Replace anchor tags with their inner text
        def _unanchor(m):
            inner = m.group(1)
            return inner
        text = re.sub(r"(?is)<a\b[^>]*>(.*?)</a>", _unanchor, text)
    return text

def _ensure_meta_charset(text, charset="utf-8"):
    if re.search(r"(?is)<meta\s+charset=", text) or re.search(r"(?is)<meta\s+http-equiv=[\"']?content-type[\"']?\s+content=[\"'][^\"']*charset=", text):
        return text
    # Insert charset inside <head> if present, otherwise prepend in document
    meta = f'<meta charset="{charset}"/>'
    m = re.search(r"(?is)<head[^>]*>", text)
    if m:
        i = m.end()
        return text[:i] + meta + text[i:]
    return meta + text


def _preprocess_to_staging(base_dir: Path, html_files, asset_files, remove_links=False, remove_js=False, include_subset=None, progress_cb=None, strip_targets=False):
    staging = base_dir / STAGING_DIR_NAME
    if staging.exists():
        if not _recycle_path(staging):
            shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True, exist_ok=True)
    # Decide which HTMLs to include
    html_list = html_files
    if include_subset:
        # include_subset are absolute paths in original base
        html_set = {str(Path(p).resolve()) for p in include_subset}
        html_list = [p for p in html_files if str(p.resolve()) in html_set]
    total = len(html_list)
    for i, src in enumerate(html_list):
        rel = os.path.relpath(src, base_dir)
        dst = staging / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            raw = _decode_html_bytes(src.read_bytes())
        except Exception:
            continue
        cleaned = _sanitize_html(raw, remove_links=remove_links, remove_js=remove_js, strip_targets=strip_targets)
        cleaned = _ensure_meta_charset(cleaned, "utf-8")
        dst.write_text(cleaned, encoding="utf-8")
        if progress_cb:
            try:
                progress_cb(i + 1, total if total > 0 else 1)
            except Exception:
                pass
    # Copy assets preserving structure
    for src in asset_files:
        rel = os.path.relpath(src, base_dir)
        dst = staging / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(src, dst)
        except Exception:
            # Best-effort copy; skip unreadable assets
            pass
    # Map lists to staging
    staged_html = [staging / os.path.relpath(p, base_dir) for p in html_list]
    staged_assets = [staging / os.path.relpath(p, base_dir) for p in asset_files]
    return staging, staged_html, staged_assets


def run(input_dir, output_chm, language=None, title=None, just_project=False, no_titles=False, limite=None, verbose=False, include_html_files=None, default_topic_override=None, progress_cb=None, remove_links=False, remove_js=False, stop_event=None, win_width=640, win_height=480, win_x=0, win_y=0, strip_targets=True):
    base_dir = Path(input_dir).resolve()
    html_files, asset_files = collect_files(base_dir)
    if not html_files:
        raise RuntimeError("No se encontraron ficheros HTML en la carpeta de entrada")
    if not language:
        language = "0x0C0A"
    if include_html_files is not None:
        html_files = [Path(p) if not isinstance(p, Path) else p for p in include_html_files]
        if not html_files:
            raise RuntimeError("No hay archivos HTML incluidos")
    elif limite is not None and limite > 0:
        html_files = html_files[:limite]
    default_topic = default_topic_override if default_topic_override else pick_default_topic(html_files, base_dir)
    project_dir = base_dir
    if remove_links or remove_js or strip_targets:
        project_dir, html_files, asset_files = _preprocess_to_staging(base_dir, html_files, asset_files, remove_links=remove_links, remove_js=remove_js, include_subset=None if not include_html_files else include_html_files, progress_cb=progress_cb, strip_targets=strip_targets)
        base_dir = project_dir
    contents_name = "project.hhc"
    index_name = "project.hhk"
    hhp_name = "project.hhp"
    def _title_for(p):
        return Path(p).stem if no_titles else extract_title(p)
    def _build_list(files):
        lines = []
        lines.append('<!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML//EN">')
        lines.append("<HTML>")
        lines.append("<HEAD>")
        lines.append('<meta name="generator" content="creachm"/>')
        lines.append("</HEAD>")
        lines.append("<BODY>")
        lines.append("<UL>")
        total = len(files)
        for i, p in enumerate(files):
            if stop_event and getattr(stop_event, "is_set", None) and stop_event.is_set():
                raise RuntimeError("CANCELADO")
            if verbose and i % 500 == 0:
                print("Procesando", i, "de", len(files))
            title = _title_for(p)
            rel = normalize_rel_path(base_dir, p)
            lines.append("<LI> <OBJECT type=\"text/sitemap\">")
            lines.append(f"<param name=\"Name\" value=\"{_xml_attr(title)}\">")
            lines.append(f"<param name=\"Local\" value=\"{_xml_attr(rel)}\">")
            lines.append("</OBJECT>")
            if progress_cb:
                try:
                    progress_cb(i + 1, total)
                except Exception:
                    pass
        lines.append("</UL>")
        lines.append("</BODY>")
        lines.append("</HTML>")
        return "\n".join(lines)
    def _build_hhc_tree(files):
        from collections import defaultdict
        files_by_dir = defaultdict(list)
        children = defaultdict(set)
        for fp in files:
            relp = Path(os.path.relpath(fp, base_dir))
            dparts = relp.parts[:-1]
            for i in range(len(dparts)):
                parent = tuple(dparts[:i])
                child = tuple(dparts[:i+1])
                children[parent].add(child)
            files_by_dir[tuple(dparts)].append(fp)
        lines = []
        lines.append('<!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML//EN">')
        lines.append("<HTML>")
        lines.append("<HEAD>")
        lines.append('<meta name="generator" content="creachm"/>')
        lines.append("</HEAD>")
        lines.append("<BODY>")
        def emit(dir_tuple):
            lines.append("<UL>")
            flist = sorted(files_by_dir.get(dir_tuple, []), key=lambda p: os.path.relpath(p, base_dir).lower())
            total_local = len(files)
            for i, p in enumerate(flist):
                if stop_event and getattr(stop_event, "is_set", None) and stop_event.is_set():
                    raise RuntimeError("CANCELADO")
                t = _title_for(p)
                rel = normalize_rel_path(base_dir, p)
                lines.append("<LI> <OBJECT type=\"text/sitemap\">")
                lines.append(f"<param name=\"Name\" value=\"{_xml_attr(t)}\">")
                lines.append(f"<param name=\"Local\" value=\"{_xml_attr(rel)}\">")
                lines.append("</OBJECT>")
                if progress_cb:
                    try:
                        progress_cb(i + 1, total_local)
                    except Exception:
                        pass
            subs = sorted(children.get(dir_tuple, []), key=lambda x: "\\".join(x).lower())
            for sub in subs:
                lbl = sub[-1] if sub else ""
                lines.append("<LI> <OBJECT type=\"text/sitemap\">")
                lines.append(f"<param name=\"Name\" value=\"{_xml_attr(lbl)}\">")
                lines.append("</OBJECT>")
                emit(sub)
            lines.append("</UL>")
        emit(tuple())
        lines.append("</BODY>")
        lines.append("</HTML>")
        return "\n".join(lines)
    hhc_text = _build_hhc_tree(html_files)
    hhk_text = _build_list(html_files)
    files_for_hhp = html_files + asset_files
    compiled_out = Path(output_chm).resolve()
    out_key = str(compiled_out).lower()
    files_for_hhp = [f for f in files_for_hhp if str(Path(f).resolve()).lower() != out_key]
    # Asegurar carpeta de salida existente para evitar errores del compilador
    compiled_out.parent.mkdir(parents=True, exist_ok=True)
    compiled_file = str(compiled_out)
    if default_topic and isinstance(default_topic, str):
        default_topic = default_topic.replace("/", "\\")
    # Validación de archivos
    missing = []
    for f in files_for_hhp:
        if not Path(f).exists():
            missing.append(str(f))
    hhp_text = build_hhp(compiled_file, contents_name, index_name, default_topic, files_for_hhp, base_dir, language=language, title=title, win_width=win_width, win_height=win_height, win_x=win_x, win_y=win_y)
    hhc_path = project_dir / contents_name
    hhk_path = project_dir / index_name
    hhp_path = project_dir / hhp_name
    warnings = []
    bad_cp1252 = []
    for f in files_for_hhp:
        rel = normalize_rel_path(base_dir, f)
        try:
            rel.encode("cp1252")
        except UnicodeEncodeError:
            bad_cp1252.append(rel)
    for f in html_files:
        t = _title_for(f)
        try:
            t.encode("cp1252")
        except UnicodeEncodeError:
            bad_cp1252.append("titulo: " + str(f))
    if bad_cp1252:
        warnings.append(
            f"{len(bad_cp1252)} nombre(s)/titulo(s) contienen caracteres no representables en CP1252; "
            "pueden no coincidir en el CHM. Ejemplos: " + ", ".join(bad_cp1252[:5])
        )
    # Escribir archivos de proyecto en CP1252 para conservar acentos en TOC/Índice
    write_text_enc(hhc_path, hhc_text, encoding="cp1252")
    write_text_enc(hhk_path, hhk_text, encoding="cp1252")
    write_text_enc(hhp_path, hhp_text, encoding="cp1252")
    if just_project:
        return {"status": "ok", "compiled": False, "hhp": str(hhp_path), "hhc": str(hhc_path), "hhk": str(hhk_path), "missing": missing, "warnings": warnings}
    hhc_exe = find_hhc()
    if not hhc_exe:
        return {"status": "no_hhc", "message": "No se encontró hhc.exe. Instale HTML Help Workshop.", "hhp": str(hhp_path), "missing": missing, "warnings": warnings}
    out_path = Path(output_chm)
    if is_unc_path(out_path):
        return {"status": "network_path", "message": "La salida apunta a una ruta de red (UNC). Windows bloquea CHM en red. Use una ruta local (p. ej. C:\\...)", "hhp": str(hhp_path), "missing": missing, "warnings": warnings}
    if is_unc_path(base_dir):
        return {"status": "network_path", "message": "La carpeta de entrada está en una ruta de red (UNC). Copie el contenido a una ruta local (p. ej. C:\\...) antes de compilar.", "hhp": str(hhp_path), "missing": missing, "warnings": warnings}
    if stop_event and getattr(stop_event, "is_set", None) and stop_event.is_set():
        return {"status": "cancelled", "hhp": str(hhp_path), "missing": missing, "warnings": warnings}
    compile_start = time.time()
    code, out = compile_chm(hhc_exe, hhp_path)
    chm_file = Path(compiled_file)
    chm_fresh = chm_file.exists() and chm_file.stat().st_mtime >= compile_start - 2
    compiled_ok = chm_fresh and code in (0, 1)
    status = "compiled" if compiled_ok else "error"
    if compiled_ok and warnings:
        out = (out or "") + "\n" + "\n".join("AVISO: " + w for w in warnings)
    if compiled_ok:
        try:
            clear_project_files(Path(input_dir).resolve())
        except Exception:
            pass
    return {"status": status, "code": code, "output": out, "chm": compiled_file, "hhp": str(hhp_path), "warnings": warnings}


class CreachmGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("creaCHM")
        self.input_dir = tk.StringVar()
        self.output_chm = tk.StringVar()
        self.title = tk.StringVar()
        self.language = tk.StringVar()
        self.default_topic = tk.StringVar()
        self.sin_titulos = tk.BooleanVar(value=True)
        self.verbose = tk.BooleanVar(value=False)
        self.solo_proyecto = tk.BooleanVar(value=False)
        self.remove_links = tk.BooleanVar(value=False)
        self.remove_js = tk.BooleanVar(value=True)
        self.strip_targets = tk.BooleanVar(value=True)
        self.win_width = tk.StringVar(value="640")
        self.win_height = tk.StringVar(value="480")
        self.win_x = tk.StringVar(value="0")
        self.win_y = tk.StringVar(value="0")
        self.included = []
        self.excluded = []
        self.app_dir = Path(os.environ.get("APP_DIR") or os.environ.get("CREACHM_APP_DIR") or Path(__file__).resolve().parent)
        self.config_path = self.app_dir / "config.json"
        self.loading = False
        self.stop_requested = False
        frm = ttk.Frame(root, padding=10)
        frm.grid(row=0, column=0, sticky="nsew")
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        frm.columnconfigure(1, weight=1)
        ttk.Label(frm, text="Carpeta HTML").grid(row=0, column=0, sticky="w")
        ent_dir = ttk.Entry(frm, textvariable=self.input_dir, width=60)
        ent_dir.grid(row=0, column=1, sticky="ew")
        btn_dir = ttk.Button(frm, text="Buscar", command=self.choose_dir)
        btn_dir.grid(row=0, column=2)
        ttk.Label(frm, text="Salida CHM").grid(row=1, column=0, sticky="w")
        ent_out = ttk.Entry(frm, textvariable=self.output_chm, width=60)
        ent_out.grid(row=1, column=1, sticky="ew")
        btn_out = ttk.Button(frm, text="Elegir", command=self.choose_output)
        btn_out.grid(row=1, column=2)
        ttk.Label(frm, text="Título").grid(row=2, column=0, sticky="w")
        ent_title = ttk.Entry(frm, textvariable=self.title, width=60)
        ent_title.grid(row=2, column=1, sticky="ew")
        ttk.Label(frm, text="Idioma").grid(row=3, column=0, sticky="w")
        ent_lang = ttk.Entry(frm, textvariable=self.language, width=20)
        ent_lang.grid(row=3, column=1, sticky="w")
        ttk.Label(frm, text="Archivo inicial").grid(row=4, column=0, sticky="w")
        self.topic_combo = ttk.Combobox(frm, textvariable=self.default_topic, width=60, state="readonly")
        self.topic_combo.grid(row=4, column=1, sticky="ew")
        ttk.Label(frm, text="Ventana CHM").grid(row=5, column=0, sticky="w")
        win_frame = ttk.Frame(frm)
        win_frame.grid(row=5, column=1, sticky="w")
        ttk.Label(win_frame, text="Ancho").grid(row=0, column=0, sticky="w")
        ttk.Entry(win_frame, textvariable=self.win_width, width=6).grid(row=0, column=1, padx=(2, 8))
        ttk.Label(win_frame, text="Alto").grid(row=0, column=2, sticky="w")
        ttk.Entry(win_frame, textvariable=self.win_height, width=6).grid(row=0, column=3, padx=(2, 8))
        ttk.Label(win_frame, text="X").grid(row=0, column=4, sticky="w")
        ttk.Entry(win_frame, textvariable=self.win_x, width=5).grid(row=0, column=5, padx=(2, 8))
        ttk.Label(win_frame, text="Y").grid(row=0, column=6, sticky="w")
        ttk.Entry(win_frame, textvariable=self.win_y, width=5).grid(row=0, column=7, padx=(2, 0))
        opt_frame = ttk.Frame(frm)
        opt_frame.grid(row=6, column=0, columnspan=3, sticky="w")
        ttk.Checkbutton(opt_frame, text="Sin títulos", variable=self.sin_titulos).grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(opt_frame, text="Verbose", variable=self.verbose).grid(row=0, column=1, sticky="w")
        ttk.Checkbutton(opt_frame, text="Solo proyecto", variable=self.solo_proyecto).grid(row=0, column=2, sticky="w")
        ttk.Checkbutton(opt_frame, text="Eliminar enlaces", variable=self.remove_links).grid(row=1, column=0, sticky="w")
        ttk.Checkbutton(opt_frame, text="Eliminar JavaScript", variable=self.remove_js).grid(row=1, column=1, sticky="w")
        ttk.Checkbutton(opt_frame, text="Quitar target=_blank", variable=self.strip_targets).grid(row=1, column=2, sticky="w")
        lists_frame = ttk.Frame(frm)
        lists_frame.grid(row=7, column=0, columnspan=3, sticky="nsew", pady=6)
        frm.rowconfigure(7, weight=1)
        lists_frame.columnconfigure(0, weight=1)
        lists_frame.columnconfigure(1, weight=0)
        lists_frame.columnconfigure(2, weight=1)
        lists_frame.rowconfigure(1, weight=1)
        ttk.Label(lists_frame, text="Incluidos").grid(row=0, column=0, sticky="w")
        ttk.Label(lists_frame, text="Excluidos").grid(row=0, column=2, sticky="w")
        inc_wrap = ttk.Frame(lists_frame)
        exc_wrap = ttk.Frame(lists_frame)
        inc_wrap.grid(row=1, column=0, sticky="nsew")
        exc_wrap.grid(row=1, column=2, sticky="nsew")
        inc_wrap.columnconfigure(0, weight=1)
        inc_wrap.rowconfigure(0, weight=1)
        exc_wrap.columnconfigure(0, weight=1)
        exc_wrap.rowconfigure(0, weight=1)
        self.list_included = tk.Listbox(inc_wrap, selectmode=tk.EXTENDED)
        self.list_excluded = tk.Listbox(exc_wrap, selectmode=tk.EXTENDED)
        inc_v = ttk.Scrollbar(inc_wrap, orient="vertical", command=self.list_included.yview)
        inc_h = ttk.Scrollbar(inc_wrap, orient="horizontal", command=self.list_included.xview)
        exc_v = ttk.Scrollbar(exc_wrap, orient="vertical", command=self.list_excluded.yview)
        exc_h = ttk.Scrollbar(exc_wrap, orient="horizontal", command=self.list_excluded.xview)
        self.list_included.configure(yscrollcommand=inc_v.set, xscrollcommand=inc_h.set)
        self.list_excluded.configure(yscrollcommand=exc_v.set, xscrollcommand=exc_h.set)
        self.list_included.grid(row=0, column=0, sticky="nsew")
        inc_v.grid(row=0, column=1, sticky="ns")
        inc_h.grid(row=1, column=0, sticky="ew")
        self.list_excluded.grid(row=0, column=0, sticky="nsew")
        exc_v.grid(row=0, column=1, sticky="ns")
        exc_h.grid(row=1, column=0, sticky="ew")
        btns = ttk.Frame(lists_frame)
        btns.grid(row=1, column=1, sticky="ns")
        ttk.Button(btns, text="Quitar →", command=self.exclude_selected).grid(row=0, column=0, pady=2)
        ttk.Button(btns, text="← Restaurar", command=self.include_selected).grid(row=1, column=0, pady=2)
        actions = ttk.Frame(frm)
        actions.grid(row=8, column=0, columnspan=3, sticky="e")
        self.btn_load = ttk.Button(actions, text="Cargar", command=self.load_dir)
        self.btn_load.grid(row=0, column=0, padx=4)
        self.btn_generate = ttk.Button(actions, text="Generar CHM", command=self.generate)
        self.btn_generate.grid(row=0, column=1, padx=4)
        self.btn_stop = ttk.Button(actions, text="Detener", command=self.request_stop)
        self.btn_stop.grid(row=0, column=2, padx=4)
        status_frame = ttk.Frame(frm)
        status_frame.grid(row=9, column=0, columnspan=3, sticky="ew", pady=6)
        self.status_var = tk.StringVar(value="Listo")
        ttk.Label(status_frame, textvariable=self.status_var).grid(row=0, column=0, sticky="w")
        status_frame.columnconfigure(1, weight=1)
        self.progress = ttk.Progressbar(status_frame, mode="determinate")
        self.progress.grid(row=0, column=1, sticky="ew")
        self.load_config()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.update_status_counts()
        self._setup_context_menus()
        self._setup_dnd()

    def _setup_context_menus(self):
        def bind_menu(widget, commands):
            menu = tk.Menu(widget, tearoff=0)
            for label, cmd in commands:
                menu.add_command(label=label, command=cmd)
            def show(event):
                try:
                    menu.tk_popup(event.x_root, event.y_root)
                finally:
                    menu.grab_release()
            widget.bind("<Button-3>", show)
        bind_menu(self.list_included, [
            ("Quitar →", self.exclude_selected),
            ("Seleccionar todo", lambda: self.list_included.selection_set(0, tk.END)),
        ])
        bind_menu(self.list_excluded, [
            ("← Restaurar", self.include_selected),
            ("Seleccionar todo", lambda: self.list_excluded.selection_set(0, tk.END)),
        ])

    def _setup_dnd(self):
        try:
            from tkinterdnd2 import DND_FILES
        except Exception:
            return
        if not hasattr(self.root, "drop_target_register"):
            return
        try:
            self.root.drop_target_register(DND_FILES)
            self.root.dnd_bind("<<Drop>>", self._on_drop)
        except Exception:
            pass

    def _on_drop(self, event):
        try:
            data = getattr(event, "data", "") or ""
            matches = re.findall(r"\{([^}]*)\}|([^\s]+)", data)
            first = next((a or b for a, b in matches), "")
            if not first:
                return None
            p = Path(first.strip().strip('"'))
            if p.is_dir():
                self.input_dir.set(str(p))
                self.load_dir()
            elif p.is_file() and p.suffix.lower() in {".html", ".htm"}:
                self.input_dir.set(str(p.parent))
                self.load_dir()
        except Exception:
            logger.exception("Error en drag & drop")
        return None

    def choose_dir(self):
        d = filedialog.askdirectory()
        if d:
            self.input_dir.set(d)
    def choose_output(self):
        initial = ""
        d = self.input_dir.get().strip()
        if d:
            try:
                initial = Path(d).name + ".chm"
            except Exception:
                initial = ""
        f = filedialog.asksaveasfilename(defaultextension=".chm", initialfile=initial or None, filetypes=[("CHM", "*.chm")])
        if f:
            self.output_chm.set(f)
    def set_loading(self, value):
        self.loading = bool(value)
        state = ("disabled" if self.loading else "normal")
        try:
            self.btn_load.configure(state=state)
            self.btn_generate.configure(state=state)
            if hasattr(self, "btn_stop"):
                self.btn_stop.configure(state=("normal" if self.loading else "disabled"))
        except Exception:
            pass
    def request_stop(self):
        self.stop_requested = True
    def load_dir(self):
        d = self.input_dir.get().strip()
        if not d:
            messagebox.showerror("Error", "Seleccione carpeta HTML")
            return
        base = Path(d)
        if not base.exists():
            messagebox.showerror("Error", "La carpeta no existe")
            return
        if self.loading:
            return
        self.set_loading(True)
        self.stop_requested = False
        self.included = []
        self.excluded = []
        self.refresh_lists()
        self.topic_combo["values"] = []
        self.default_topic.set("")
        self.status_var.set("Cargando...")
        self.progress.configure(mode="indeterminate")
        self.progress.start(10)
        def worker():
            try:
                clear_project_files(base)
                html_files = []
                image_count = 0
                html_exts = {".html", ".htm"}
                img_exts = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".bmp", ".ico", ".webp"}
                for root_dir, dirs, files in os.walk(base):
                    dirs[:] = [d for d in dirs if d != STAGING_DIR_NAME]
                    if self.stop_requested:
                        raise RuntimeError("CANCELADO")
                    for f in files:
                        if f.lower() in PROJECT_FILE_NAMES:
                            continue
                        p = Path(root_dir) / f
                        ext = p.suffix.lower()
                        if ext in html_exts:
                            html_files.append(p)
                        elif ext in img_exts:
                            image_count += 1
                html_files.sort(key=lambda p: normalize_rel_path(base, p).lower())
                all_rel = [normalize_rel_path(base, p) for p in html_files]
                def done():
                    self.progress.stop()
                    self.progress.configure(mode="determinate", value=0)
                    self.included = all_rel
                    self.excluded = []
                    self.refresh_lists()
                    self.topic_combo["values"] = self.included
                    if not self.default_topic.get() or self.default_topic.get() not in self.included:
                        if self.included:
                            self.default_topic.set(self.included[0])
                    # Mostrar conteo específico solicitado
                    self.status_var.set(f"HTML: {len(self.included)} | Imágenes: {image_count}")
                    logger.info("Carga completada: %d HTML, %d imagenes desde %s", len(self.included), image_count, base)
                    self.set_loading(False)
                self.root.after(0, done)
            except Exception as e:
                def err(exc=e):
                    try:
                        self.progress.stop()
                        self.progress.configure(mode="determinate", value=0)
                    except Exception:
                        pass
                    self.set_loading(False)
                    if str(exc) == "CANCELADO":
                        self.status_var.set("Cancelado")
                    else:
                        self.status_var.set("Error")
                        messagebox.showerror("Error al cargar", str(exc))
                self.root.after(0, err)
        threading.Thread(target=worker, daemon=True).start()
    def refresh_lists(self):
        self.list_included.delete(0, tk.END)
        for x in self.included:
            self.list_included.insert(tk.END, x)
        try:
            self.list_included.xview_moveto(0.0)
        except Exception:
            pass
        self.list_excluded.delete(0, tk.END)
        for x in self.excluded:
            self.list_excluded.insert(tk.END, x)
        try:
            self.list_excluded.xview_moveto(0.0)
        except Exception:
            pass
    def exclude_selected(self):
        sel = list(self.list_included.curselection())
        sel_items = [self.included[i] for i in sel]
        self.included = [x for i, x in enumerate(self.included) if i not in sel]
        self.excluded.extend(sel_items)
        self.refresh_lists()
        vals = self.included
        self.topic_combo["values"] = vals
        if self.default_topic.get() and self.default_topic.get() not in vals:
            self.default_topic.set(vals[0] if vals else "")
        self.update_status_counts()
    def include_selected(self):
        sel = list(self.list_excluded.curselection())
        sel_items = [self.excluded[i] for i in sel]
        self.excluded = [x for i, x in enumerate(self.excluded) if i not in sel]
        self.included.extend(sel_items)
        self.included = sorted(set(self.included))
        self.refresh_lists()
        vals = self.included
        self.topic_combo["values"] = vals
        if not self.default_topic.get() and vals:
            self.default_topic.set(vals[0])
        self.update_status_counts()
    @staticmethod
    def _win_int(var, default):
        try:
            return int(str(var.get()).strip())
        except (TypeError, ValueError):
            return default

    def generate(self):
        d = self.input_dir.get().strip()
        o = self.output_chm.get().strip()
        t = self.title.get().strip() or None
        l = self.language.get().strip() or None
        if not d or not o:
            messagebox.showerror("Error", "Seleccione carpeta y salida CHM")
            return
        if not self.included:
            messagebox.showerror("Error", "No hay archivos HTML incluidos. Pulse Cargar primero.")
            return
        base = Path(d).resolve()
        inc_paths = [base / Path(x) for x in self.included]
        topic = self.default_topic.get().strip() or None

        win_w = self._win_int(self.win_width, 640)
        win_h = self._win_int(self.win_height, 480)
        win_x = self._win_int(self.win_x, 0)
        win_y = self._win_int(self.win_y, 0)
        total = len(inc_paths) if inc_paths else 1
        self.progress.configure(mode="determinate", maximum=total, value=0)
        self.status_var.set("Generando proyecto...")
        self.set_loading(True)
        def progress_cb(current, maximum):
            def _update():
                self.progress.configure(maximum=maximum, value=current)
            self.root.after(0, _update)
        def worker():
            try:
                stop_event = threading.Event()
                self.stop_requested = False
                def monitor():
                    while not stop_event.is_set():
                        if self.stop_requested:
                            stop_event.set()
                            break
                        time.sleep(0.1)
                threading.Thread(target=monitor, daemon=True).start()
                logger.info("Generando CHM: entrada=%s salida=%s html=%d quitar_links=%s quitar_js=%s", d, o, len(inc_paths), self.remove_links.get(), self.remove_js.get())
                res = run(d, o, language=l, title=t, just_project=self.solo_proyecto.get(), no_titles=self.sin_titulos.get(), verbose=self.verbose.get(), include_html_files=inc_paths, default_topic_override=topic, progress_cb=progress_cb, remove_links=bool(self.remove_links.get()), remove_js=bool(self.remove_js.get()), stop_event=stop_event, win_width=win_w, win_height=win_h, win_x=win_x, win_y=win_y, strip_targets=bool(self.strip_targets.get()))
                def done():
                    if res.get("status") == "cancelled":
                        self.progress.configure(value=0)
                        self.status_var.set("Cancelado")
                        self.set_loading(False)
                        return
                    if res.get("status") == "no_hhc":
                        self.progress.configure(value=0)
                        self.status_var.set("Proyecto generado (sin hhc.exe)")
                        self.save_config()
                        self.set_loading(False)
                        messagebox.showinfo("Proyecto generado", "No se encontró hhc.exe.\nProyecto: " + res.get("hhp", ""))
                        return
                    if res.get("status") == "network_path":
                        self.progress.configure(value=0)
                        self.status_var.set("Proyecto generado (ruta de red)")
                        self.save_config()
                        self.set_loading(False)
                        msg = res.get("message", "Salida en ruta de red")
                        mlist = res.get("missing", [])
                        if mlist:
                            msg += "\nArchivos no encontrados: " + str(len(mlist))
                        messagebox.showwarning("Ruta de red", msg + "\nUse una ruta local (p. ej. C:\\...) y abra el CHM desde disco.")
                        return
                    if res.get("status") == "error":
                        self.progress.configure(value=0)
                        self.status_var.set("Error")
                        self.save_config()
                        self.set_loading(False)
                        messagebox.showerror("Error", res.get("output", ""))
                        return
                    self.progress.configure(value=0)
                    self.status_var.set("Listo")
                    self.set_loading(False)
                    self.save_config()
                    warn = res.get("warnings") or []
                    extra = ("\n\nAvisos:\n" + "\n".join(warn)) if warn else ""
                    logger.info("Generación finalizada: %s", res.get("status"))
                    messagebox.showinfo("Listo", "Proyecto: " + res.get("hhp", "") + "\nCHM: " + res.get("chm", "") + extra)
                    self.update_status_counts()
                self.root.after(0, done)
            except Exception as e:
                def err(exc=e):
                    try:
                        self.progress.configure(value=0)
                    except Exception:
                        pass
                    self.status_var.set("Error")
                    self.save_config()
                    self.set_loading(False)
                    logger.exception("Error durante la generación del CHM")
                    messagebox.showerror("Error", str(exc))
                self.root.after(0, err)
        threading.Thread(target=worker, daemon=True).start()
    def load_config(self):
        try:
            if self.config_path.exists():
                data = json.loads(self.config_path.read_text(encoding="utf-8"))
                self.input_dir.set(data.get("input_dir", ""))
                self.output_chm.set(data.get("output_chm", ""))
                self.title.set(data.get("title", ""))
                self.language.set(data.get("language", ""))
                self.sin_titulos.set(bool(data.get("sin_titulos", True)))
                self.verbose.set(bool(data.get("verbose", False)))
                self.solo_proyecto.set(bool(data.get("solo_proyecto", False)))
                self.remove_links.set(bool(data.get("remove_links", False)))
                self.remove_js.set(bool(data.get("remove_js", True)))
                self.strip_targets.set(bool(data.get("strip_targets", True)))
                self.win_width.set(str(data.get("win_width", 640)))
                self.win_height.set(str(data.get("win_height", 480)))
                self.win_x.set(str(data.get("win_x", 0)))
                self.win_y.set(str(data.get("win_y", 0)))
                d = self.input_dir.get().strip()
                if d and Path(d).exists():
                    base = Path(d)
                    included = data.get("included", [])
                    excluded = data.get("excluded", [])
                    self.included = included
                    self.excluded = excluded
                    self.refresh_lists()
                    self.topic_combo["values"] = self.included
                    self.default_topic.set(data.get("default_topic", self.included[0] if self.included else ""))
                    self.update_status_counts()
        except Exception:
            pass
    def save_config(self):
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "input_dir": self.input_dir.get(),
                "output_chm": self.output_chm.get(),
                "title": self.title.get(),
                "language": self.language.get(),
                "sin_titulos": bool(self.sin_titulos.get()),
                "verbose": bool(self.verbose.get()),
                "solo_proyecto": bool(self.solo_proyecto.get()),
                "remove_links": bool(self.remove_links.get()),
                "remove_js": bool(self.remove_js.get()),
                "strip_targets": bool(self.strip_targets.get()),
                "win_width": self._win_int(self.win_width, 640),
                "win_height": self._win_int(self.win_height, 480),
                "win_x": self._win_int(self.win_x, 0),
                "win_y": self._win_int(self.win_y, 0),
                "included": list(self.included),
                "excluded": list(self.excluded),
                "default_topic": self.default_topic.get(),
            }
            self.config_path.write_text(json.dumps(data), encoding="utf-8")
        except Exception:
            pass
    def on_close(self):
        self.save_config()
        self.root.destroy()
    def update_status_counts(self):
        try:
            inc_files = len(self.included)
            inc_dirs = len({str(Path(x).parent) for x in self.included})
            self.status_var.set(f"Archivos: {inc_files} | Carpetas: {inc_dirs}")
        except Exception:
            pass


def _setup_logging():
    try:
        app_dir = Path(os.environ.get("APP_DIR") or os.environ.get("CREACHM_APP_DIR") or Path(__file__).resolve().parent)
        app_dir.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(app_dir / "creachm.log", mode="w", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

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
    except Exception:
        pass


def _create_root():
    try:
        from tkinterdnd2 import TkinterDnD
        return TkinterDnD.Tk()
    except Exception:
        return tk.Tk()


def main():
    _setup_logging()
    parser = argparse.ArgumentParser(prog="creachm", description="Genera un archivo CHM desde una carpeta con HTML e imágenes")
    parser.add_argument("carpeta", help="Carpeta de entrada con ficheros .html/.htm e imágenes", nargs="?", default=None)
    parser.add_argument("-o", "--output", help="Ruta del .chm de salida")
    parser.add_argument("--language", help="Código de idioma, por ejemplo 0x0C0A para Español", default=None)
    parser.add_argument("--title", help="Título del archivo de ayuda", default=None)
    parser.add_argument("--solo-proyecto", help="Solo generar .hhp/.hhc/.hhk sin compilar", action="store_true")
    parser.add_argument("--sin-titulos", help="No leer los HTML para extraer <title>; usar nombre de archivo", action="store_true")
    parser.add_argument("--limite", help="Procesar solo los primeros N ficheros HTML", type=int, default=None)
    parser.add_argument("--verbose", help="Mostrar progreso durante el listado y generación", action="store_true")
    parser.add_argument("--gui", help="Abrir interfaz gráfica", action="store_true")
    parser.add_argument("--eliminar-links", help="Eliminar etiquetas de enlaces <a> dejando solo el texto", action="store_true")
    parser.add_argument("--eliminar-js", help="Eliminar scripts y manejadores de eventos JS", action="store_true")
    parser.add_argument("--conservar-target", help="Conservar atributos target de los enlaces (target=\"_blank\" no funciona en CHM)", action="store_true")
    parser.add_argument("--window-width", help="Ancho de la ventana del visor CHM en píxeles (defecto 640)", type=int, default=640)
    parser.add_argument("--window-height", help="Alto de la ventana del visor CHM en píxeles (defecto 480)", type=int, default=480)
    parser.add_argument("--window-x", help="Posición X de la ventana del visor CHM (defecto 0)", type=int, default=0)
    parser.add_argument("--window-y", help="Posición Y de la ventana del visor CHM (defecto 0)", type=int, default=0)
    args = parser.parse_args()
    try:
        logger.info("Inicio creaCHM (args: %s)", " ".join(sys.argv[1:]))
        if args.gui or len(sys.argv) == 1:
            root = _create_root()
            CreachmGUI(root)
            root.mainloop()
            logger.info("Fin sesión GUI")
            return
        if not args.carpeta or not args.output:
            print("Error: Debe indicar carpeta y salida CHM, o usar --gui para abrir la interfaz.")
            sys.exit(2)
        res = run(args.carpeta, args.output, language=args.language, title=args.title, just_project=args.solo_proyecto, no_titles=args.sin_titulos, limite=args.limite, verbose=args.verbose, remove_links=args.eliminar_links, remove_js=args.eliminar_js, win_width=args.window_width, win_height=args.window_height, win_x=args.window_x, win_y=args.window_y, strip_targets=not args.conservar_target)
        logger.info("CLI resultado: %s", res.get("status"))
        if res.get("status") == "no_hhc":
            print("No se encontró el compilador HTML Help (hhc.exe).")
            print("Se generó el proyecto en:", res.get("hhp"))
            sys.exit(2)
        if res.get("status") == "error":
            print("Error al compilar:", res.get("output"))
            sys.exit(1)
        if res.get("status") == "compiled" or res.get("status") == "ok":
            if res.get("status") == "compiled":
                print("Compilación invocada. Salida del compilador:")
                print(res.get("output", ""))
            print("Proyecto:", res.get("hhp"))
            if res.get("chm"):
                print("Salida CHM:", res.get("chm"))
            sys.exit(0)
        print("Resultado:", res)
        sys.exit(0)
    except Exception as e:
        logger.exception("Error fatal en creaCHM")
        print(str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
