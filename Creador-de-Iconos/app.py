import io
import logging
import os
import tempfile

from flask import Flask, jsonify, render_template, request, send_file
from PIL import Image, ImageDraw

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "creador_iconos.log"),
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

app = Flask(__name__)

UPLOAD_DIR = os.path.join(tempfile.gettempdir(), "icon_editor_uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def load_source():
    """Return the currently uploaded source image as RGBA, or None."""
    path = os.path.join(UPLOAD_DIR, "source.png")
    if not os.path.exists(path):
        return None
    img = Image.open(path)
    img.load()
    return img.convert("RGBA")


def parse_params(data):
    return {
        "size": int(data.get("size", 256)),
        "padding": float(data.get("padding", 10)),      # percent of canvas
        "bg": data.get("bg"),                            # hex color or None/"" for transparent
        "radius": float(data.get("radius", 0)),          # corner radius percent 0-50
        "zoom": float(data.get("zoom", 100)),            # percent
        "offset_x": float(data.get("offset_x", 0)),      # percent of image size
        "offset_y": float(data.get("offset_y", 0)),
    }


def hex_to_rgba(hex_color):
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return None
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (r, g, b, 255)


def render_icon(src: Image.Image, p: dict) -> Image.Image:
    size = max(16, min(p["size"], 1024))
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    bg = hex_to_rgba(p["bg"]) if p["bg"] else None
    radius = int(size * min(max(p["radius"], 0), 50) / 100)

    if bg:
        mask = None
        if radius > 0:
            mask = Image.new("L", (size, size), 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                [0, 0, size - 1, size - 1], radius=radius, fill=255
            )
        layer = Image.new("RGBA", (size, size), bg)
        if mask:
            canvas.paste(layer, (0, 0), mask)
        else:
            canvas.paste(layer, (0, 0))

    # Available area after padding
    pad = size * min(max(p["padding"], 0), 45) / 100
    avail = size - 2 * pad

    # Cover-fit the source into avail x avail, then apply zoom
    sw, sh = src.size
    scale = max(avail / sw, avail / sh) * (p["zoom"] / 100.0)
    nw, nh = max(1, round(sw * scale)), max(1, round(sh * scale))
    img = src.resize((nw, nh), Image.LANCZOS)

    # Center + user offset (offset is percent of image drawn size)
    x = (size - nw) / 2 + nw * p["offset_x"] / 100.0
    y = (size - nh) / 2 + nh * p["offset_y"] / 100.0

    # Clip to rounded rect if needed
    if radius > 0:
        clip = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        clip.paste(img, (round(x), round(y)))
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            [0, 0, size - 1, size - 1], radius=radius, fill=255
        )
        canvas.paste(clip, (0, 0), mask)
    else:
        canvas.alpha_composite(img, (round(x), round(y)))

    return canvas


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/upload", methods=["POST"])
def upload():
    f = request.files.get("file")
    if not f:
        return jsonify({"error": "No file"}), 400
    try:
        img = Image.open(f.stream)
        img.load()
    except Exception as e:
        logging.error("Error subiendo imagen: %s", e)
        return jsonify({"error": f"Invalid image: {e}"}), 400
    img.convert("RGBA").save(os.path.join(UPLOAD_DIR, "source.png"))
    logging.info("Imagen subida: %sx%s", img.width, img.height)
    return jsonify({"ok": True, "width": img.width, "height": img.height})


@app.route("/api/preview")
def preview():
    src = load_source()
    if src is None:
        return jsonify({"error": "No image uploaded"}), 400
    icon = render_icon(src, parse_params(request.args))
    buf = io.BytesIO()
    icon.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


@app.route("/api/export")
def export():
    src = load_source()
    if src is None:
        return jsonify({"error": "No image uploaded"}), 400
    fmt = request.args.get("format", "png")
    p = parse_params(request.args)
    icon = render_icon(src, p)
    logging.info("Exportacion de icono: formato=%s size=%s", fmt, p["size"])

    buf = io.BytesIO()
    if fmt == "ico":
        # ICO stores its own sizes; render at max and let Pillow scale down
        big = render_icon(src, {**p, "size": 256})
        big.save(buf, format="ICO", sizes=ICO_SIZES)
        buf.seek(0)
        return send_file(buf, mimetype="image/x-icon", as_attachment=True,
                         download_name="icon.ico")
    else:
        icon.save(buf, format="PNG")
        buf.seek(0)
        return send_file(buf, mimetype="image/png", as_attachment=True,
                         download_name=f"icon-{p['size']}x{p['size']}.png")


if __name__ == "__main__":
    import threading
    import webbrowser

    url = "http://127.0.0.1:5000"
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    app.run(debug=False, port=5000)
