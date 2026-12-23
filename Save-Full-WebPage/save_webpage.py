"""
Guarda una pagina web completa en UN solo archivo HTML autocontenido.

Descarga el HTML, CSS, JS e imagenes, y los incrusta inline con data URIs,
de modo que el archivo .html resultante funciona offline sin dependencias externas.

Uso:
    python save_webpage.py https://ejemplo.com pagina.html
"""

import base64
import logging
import mimetypes
import os
import sys
from urllib.parse import urljoin, urlparse, unquote
from urllib.request import url2pathname

import requests
from bs4 import BeautifulSoup

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "save_webpage.log"),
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

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)
TIMEOUT = 20
MAX_BYTES = 15 * 1024 * 1024  # no incrustar recursos de mas de 15 MB


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "es-ES,es;q=0.9"})
    return s


def fetch(sess: requests.Session, url: str) -> bytes | None:
    """Descarga un recurso (http(s) o file://); None si falla o es muy grande."""
    if urlparse(url).scheme == "file":
        try:
            path = url2pathname(unquote(urlparse(url).path))
            if os.path.getsize(path) > MAX_BYTES:
                return None
            with open(path, "rb") as f:
                return f.read()
        except (OSError, ValueError):
            return None
    try:
        r = sess.get(url, timeout=TIMEOUT, stream=True)
        r.raise_for_status()
        chunks, total = [], 0
        for chunk in r.iter_content(65536):
            total += len(chunk)
            if total > MAX_BYTES:
                return None
            chunks.append(chunk)
        return b"".join(chunks)
    except requests.RequestException:
        return None


def data_uri(content: bytes, mime: str | None) -> str | None:
    if not mime:
        mime = "application/octet-stream"
    b64 = base64.b64encode(content).decode("ascii")
    return f"data:{mime};base64,{b64}"


def inline_css(sess, css_text: str, base_url: str) -> str:
    """Reescribe url(...) dentro del CSS para incrustarlos como data URIs."""
    import re

    def replace(match):
        raw = match.group(1).strip().strip("'\"")
        if raw.startswith("data:"):
            return match.group(0)
        abs_url = urljoin(base_url, raw)
        data = fetch(sess, abs_url)
        if data is None:
            return match.group(0)
        mime = mimetypes.guess_type(urlparse(abs_url).path)[0] or "image/png"
        uri = data_uri(data, mime)
        return f"url({uri})" if uri else match.group(0)

    return re.sub(r"url\(([^)]+)\)", replace, css_text)


def inline_external_resources(soup: BeautifulSoup, sess, page_url: str) -> None:
    # 1. Hojas de estilo externas -> <style> inline
    for tag in list(soup.find_all("link")):
        rel = " ".join(tag.get("rel", [])).lower()
        href = tag.get("href")
        if "stylesheet" in rel and href:
            css_url = urljoin(page_url, href)
            css = fetch(sess, css_url)
            if css:
                css_text = css.decode("utf-8", errors="replace")
                css_text = inline_css(sess, css_text, css_url)
                style = soup.new_tag("style")
                style.string = css_text
                tag.replace_with(style)

    # 2. Estilos <style> existentes -> reescribir sus url(...)
    for tag in soup.find_all("style"):
        if tag.string:
            tag.string = inline_css(sess, tag.string, page_url)

    # 3. Scripts externos -> <script> inline
    for tag in list(soup.find_all("script")):
        src = tag.get("src")
        if not src or tag.string:
            continue
        js_url = urljoin(page_url, src)
        js = fetch(sess, js_url)
        if js:
            new_tag = soup.new_tag("script")
            for attr, val in tag.attrs.items():
                if attr != "src":
                    new_tag[attr] = val
            new_tag.string = js.decode("utf-8", errors="replace")
            tag.replace_with(new_tag)

    # 4. Imagenes -> src como data URI (con fallback a la URL original)
    for tag in soup.find_all("img"):
        src = tag.get("src")
        if src and not src.startswith("data:"):
            abs_url = urljoin(page_url, src)
            img = fetch(sess, abs_url)
            if img is not None:
                mime = tag.get("type") or mimetypes.guess_type(urlparse(abs_url).path)[0] or "image/png"
                uri = data_uri(img, mime)
                if uri:
                    tag["src"] = uri
                    tag.attrs.pop("srcset", None)

    # 5. Imagenes en CSS inline del atributo style="..."
    import re
    style_re = re.compile(r"url\(['\"]?([^)'\"]+)['\"]?\)")

    def fix_inline_style(m):
        url = m.group(1)
        if url.startswith("data:"):
            return m.group(0)
        abs_url = urljoin(page_url, url)
        data = fetch(sess, abs_url)
        if data is None:
            return m.group(0)
        mime = mimetypes.guess_type(urlparse(abs_url).path)[0] or "image/png"
        uri = data_uri(data, mime)
        return f"url({uri})" if uri else m.group(0)

    for tag in soup.find_all(attrs={"style": True}):
        tag["style"] = style_re.sub(fix_inline_style, tag["style"])

    # 6. Videos/audio/fuentes referenciados por src
    for tag in soup.find_all(attrs={"src": True}):
        if tag.name in ("script", "img", "iframe", "source") and not tag.name == "source":
            continue
        src = tag["src"]
        if src.startswith("data:") or src.startswith("blob:"):
            continue
        abs_url = urljoin(page_url, src)
        data = fetch(sess, abs_url)
        if data is not None:
            mime = mimetypes.guess_type(urlparse(abs_url).path)[0] or "application/octet-stream"
            uri = data_uri(data, mime)
            if uri:
                tag["src"] = uri


def send_to_recycle_bin(path: str) -> None:
    """Envia un archivo a la Papelera de reciclaje de Windows."""
    import subprocess

    safe = path.replace("'", "''")
    ps = (
        "Add-Type -AssemblyName Microsoft.VisualBasic; "
        f"[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile('{safe}', 'OnlyErrorDialogs', 'SendToRecycleBin')"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)


def save_page(url: str, output: str, keep_date: bool = False, name_suffix: str = "", same_name: bool = False, delete_original: bool = False) -> str:
    logging.info("Guardado de pagina iniciado: %s -> %s", url, output)
    sess = session()
    url = url.strip().strip("\"'")
    parsed = urlparse(url)
    source_path = None

    # Soportar paginas locales: file://, rutas Windows/Unix o rutas relativas
    if parsed.scheme in ("", "file") or (len(url) > 1 and url[1] == ":"):
        if parsed.scheme == "file":
            local_path = url2pathname(unquote(parsed.path))
        else:
            local_path = url
        local_path = os.path.abspath(os.path.expanduser(local_path))
        if not os.path.isfile(local_path):
            raise FileNotFoundError(f"No existe el archivo: {local_path}")
        source_path = local_path
        page_url = "file:///" + local_path.replace("\\", "/")
        with open(local_path, "rb") as f:
            html = f.read()
        print(f"Leyendo pagina local {local_path} ...")
    else:
        page_url = url
        print(f"Descargando {url} ...")
        resp = sess.get(url, timeout=TIMEOUT)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding or "utf-8"
        html = resp.content

    # Nombre de salida: misma ruta/nombre del original (solo locales) o sufijo sobre la salida indicada
    if same_name and source_path:
        base, ext = os.path.splitext(source_path)
        output = f"{base}{name_suffix}{ext}"
        print(f"Nombre de salida: {output}")
    elif name_suffix:
        base, ext = os.path.splitext(output)
        output = f"{base}{name_suffix}{ext}"
        print(f"Nombre de salida: {output}")

    soup = BeautifulSoup(html, "lxml")
    print("Incrustando recursos (CSS, JS, imagenes)...")
    inline_external_resources(soup, sess, page_url)

    with open(output, "w", encoding="utf-8") as f:
        f.write(str(soup))

    if keep_date and source_path:
        st = os.stat(source_path)
        os.utime(output, ns=(st.st_atime_ns, st.st_mtime_ns))
        print(f"Fecha de modificacion copiada desde {source_path}")

    if delete_original and source_path and os.path.abspath(source_path) != os.path.abspath(output):
        send_to_recycle_bin(source_path)
        print(f"Original enviado a la Papelera: {source_path}")

    print(f"Listo -> {output}")
    logging.info("Guardado de pagina finalizado: %s", output)
    return output


if __name__ == "__main__":
    import argparse

    # Permitir sufijos que empiezan por "-" (ej. --suffix -Compilado)
    argv = sys.argv[1:]
    flags = {"-h", "--help", "-k", "--keep-date", "--same-name", "--delete-original", "-d"}
    for i, a in enumerate(argv[:-1]):
        if a in ("--suffix", "-s") and argv[i + 1].startswith("-") and argv[i + 1] not in flags:
            argv[i] = f"{a}={argv[i + 1]}"
            del argv[i + 1]
            break

    parser = argparse.ArgumentParser(
        description="Guarda una pagina web en un solo archivo HTML autocontenido."
    )
    parser.add_argument("url", help="URL http(s) o ruta del archivo local")
    parser.add_argument("salida", nargs="?", default="pagina.html", help="Archivo de salida (defecto: pagina.html)")
    parser.add_argument("--keep-date", "-k", action="store_true", help="Conservar la fecha del archivo original (paginas locales)")
    parser.add_argument("--suffix", "-s", default="", help='Texto a anadir al nombre, ej. "-Compilado"')
    parser.add_argument("--same-name", action="store_true", help="Conservar nombre y ruta del archivo original (paginas locales)")
    parser.add_argument("--delete-original", "-d", action="store_true", help="Enviar el archivo original a la Papelera tras guardar (paginas locales)")
    args = parser.parse_args(argv)

    out = args.salida
    if os.path.splitext(out)[1].lower() not in (".html", ".htm"):
        out += ".html"
    save_page(args.url, out, keep_date=args.keep_date, name_suffix=args.suffix, same_name=args.same_name, delete_original=args.delete_original)
