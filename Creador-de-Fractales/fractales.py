"""Generador de fractales en Python.

Uso:
    python fractales.py mandelbrot [salida.png]
    python fractales.py julia [salida.png] --cx -0.7 --cy 0.27
    python fractales.py helecho [salida.png] --iteraciones 200000
    python fractales.py sierpinski [salida.png] --profundidad 7
    python fractales.py koch [salida.png] --profundidad 5
"""

import argparse
import logging
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "fractales.log"),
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

# Fórmulas seguras permitidas en el evaluador de expresiones
_NS_SEGURO = {"__builtins__": {}}
_FUNCS = {
    "abs": np.abs, "sin": np.sin, "cos": np.cos, "tan": np.tan,
    "exp": np.exp, "log": np.log, "sqrt": np.sqrt,
    "pi": np.pi, "e": np.e,
}


def hacer_paso(formula):
    """Compila una formula z_{n+1} = f(z, c) y devuelve una funcion vectorizada."""
    code = compile(formula, "<fractal>", "eval")

    def paso(z, c):
        with np.errstate(all="ignore"):
            return eval(code, _NS_SEGURO, {**_FUNCS, "z": z, "c": c})

    return paso


def iterar_escape(z0, c, max_iter, paso):
    """Itera z = paso(z, c) hasta |z| > 2. Devuelve el numero de iteraciones."""
    z = z0.astype(np.complex128).copy()
    c = np.broadcast_to(c, z.shape).astype(np.complex128)
    it = np.full(z.shape, max_iter, dtype=np.int32)
    alive = np.ones(z.shape, dtype=bool).ravel()
    itf = it.ravel()
    zf = z.ravel()
    cf = c.ravel()

    for i in range(max_iter):
        if not alive.any():
            break
        idx = np.flatnonzero(alive)
        zn = np.asarray(paso(zf[idx], cf[idx]), dtype=np.complex128)
        if zn.shape != zf[idx].shape:
            raise ValueError("la formula debe devolver un array del mismo tamaño que z")
        esc = np.abs(zn) > 2.0
        itf[idx[esc]] = i
        keep = ~esc
        zf[idx[keep]] = zn[keep]
        alive[idx[esc]] = False
    return it


def paleta(n=256):
    """Paleta HSV -> RGB para los valores de escape."""
    t = np.linspace(0, 1, n, endpoint=False)
    r = 0.5 + 0.5 * np.cos(2 * np.pi * (t + 0.00))
    g = 0.5 + 0.5 * np.cos(2 * np.pi * (t + 0.33))
    b = 0.5 + 0.5 * np.cos(2 * np.pi * (t + 0.67))
    return (np.stack([r, g, b], axis=1) * 255).astype(np.uint8)


def _a_imagen(it):
    colores = paleta()
    return Image.fromarray(colores[it % 256])


def imagen_escape(formula, size=800, max_iter=200, modo="mandelbrot", cx=-0.7, cy=0.27):
    """Fractal de tiempo de escape.

    modo='mandelbrot': z0 = 0, c = coordenada del pixel (z = z^2 + c tipico)
    modo='julia':      z0 = coordenada del pixel, c = constante (cx, cy)
    """
    paso = hacer_paso(formula)
    if modo == "julia":
        lim = (-1.8, 1.8, -1.8, 1.8)
    else:
        lim = (-2.5, 1.5, -1.25, 1.25)
    x = np.linspace(lim[0], lim[1], size)
    y = np.linspace(lim[2], lim[3], size)
    X, Y = np.meshgrid(x, y)

    if modo == "julia":
        z0 = X + 1j * Y
        c = np.full(X.shape, complex(cx, cy))
    else:
        z0 = np.zeros(X.shape, dtype=np.complex128)
        c = X + 1j * Y

    return _a_imagen(iterar_escape(z0, c, max_iter, paso))


def imagen_helecho(n=200000, semilla=42, W=800, H=800):
    """Helecho de Barnsley: sistema de funciones iteradas (IFS).

    x' = a*x + b*y + e ; y' = c*x + d*y + f   (una transformacion por punto)
    """
    t = [
        (0.00, 0.16, -0.24, -0.23, 0.85, 1.60, 0.01),   # tallo
        (0.85, 0.04, -0.04, -0.85, 0.20, 1.60, 0.85),   # foliolos derechos
        (0.20, -0.26, 0.23, 0.22, -0.15, 1.20, 0.07),   # foliolos izquierdos
        (-0.15, 0.28, 0.26, 0.24, 0.17, 0.44, 0.07),    # base
    ]
    acum = np.cumsum([p[6] for p in t])

    pts = np.empty((n, 2))
    x, y = 0.0, 0.0
    random.seed(semilla)
    for i in range(n):
        r = random.random()
        for j, (a, b, c, d, e, f, _) in enumerate(t):
            if r < acum[j]:
                x, y = a * x + b * y + e, c * x + d * y + f
                pts[i] = (x, y)
                break

    xs, ys = pts[:, 0], pts[:, 1]
    pad = 40
    img = np.zeros((H, W, 3), dtype=np.uint8)
    xi = (pad + (xs - xs.min()) / (xs.max() - xs.min()) * (W - 2 * pad)).astype(int)
    yi = (H - pad - (ys - ys.min()) / (ys.max() - ys.min()) * (H - 2 * pad)).astype(int)
    valid = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
    img[yi[valid], xi[valid]] = (0, 200, 80)
    return Image.fromarray(img)


def imagen_sierpinski(prof=7, W=800, H=700):
    """Triangulo de Sierpinski por recursion."""
    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)

    def tri(p1, p2, p3, prof):
        if prof == 0:
            dr.polygon([p1, p2, p3], fill="black")
            return
        m12 = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
        m23 = ((p2[0] + p3[0]) / 2, (p2[1] + p3[1]) / 2)
        m31 = ((p3[0] + p1[0]) / 2, (p3[1] + p1[1]) / 2)
        tri(p1, m12, m31, prof - 1)
        tri(m12, p2, m23, prof - 1)
        tri(m31, m23, p3, prof - 1)

    tri((W / 2, 40), (40, H - 40), (W - 40, H - 40), prof)
    return img


def imagen_koch(prof=5, W=800, H=800):
    """Copo de nieve de Koch por sustitucion de segmentos."""
    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)

    def koch(p1, p2, prof):
        if prof == 0:
            dr.line([p1, p2], fill="black", width=2)
            return
        x1, y1 = p1
        x2, y2 = p2
        dx, dy = x2 - x1, y2 - y1
        a = (x1 + dx / 3, y1 + dy / 3)
        b = (x1 + 2 * dx / 3, y1 + 2 * dy / 3)
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        px = mx + (-(b[1] - a[1])) / math.sqrt(3)
        py = my + (b[0] - a[0]) / math.sqrt(3)
        koch(p1, a, prof - 1)
        koch(a, (px, py), prof - 1)
        koch((px, py), b, prof - 1)
        koch(b, p2, prof - 1)

    cx, cy, r = W / 2, H / 2, W / 3
    p = [(cx + r * math.cos(math.radians(90 - 120 * i)),
          cy - r * math.sin(math.radians(90 - 120 * i))) for i in range(3)]
    for i in range(3):
        koch(p[i], p[(i + 1) % 3], prof)
    return img


# Nombres y descripciones usados por la GUI y el CLI
CATALOGO = {
    "mandelbrot": ("Mandelbrot — z ← z² + c", "z*z + c"),
    "julia": ("Julia — z ← z² + c", "z*z + c"),
    "helecho": ("Helecho de Barnsley — IFS afín", "x' = ax+by+e ; y' = cx+dy+f"),
    "sierpinski": ("Triángulo de Sierpinski — puntos medios", "recursión sobre medianos"),
    "koch": ("Copo de Koch — 4 subsegmentos a 60°", "sustitución de segmento"),
}


def render_catalogo(nombre, size=800, max_iter=200, cx=-0.7, cy=0.27, **kw):
    """Renderiza un fractal del catalogo y devuelve una imagen PIL."""
    if nombre == "mandelbrot":
        return imagen_escape("z*z + c", size, max_iter, "mandelbrot")
    if nombre == "julia":
        return imagen_escape("z*z + c", size, max_iter, "julia", cx, cy)
    if nombre == "helecho":
        return imagen_helecho(n=kw.get("n", 200000), W=size, H=size)
    if nombre == "sierpinski":
        return imagen_sierpinski(prof=kw.get("prof", 7), W=size, H=int(size * 0.875))
    if nombre == "koch":
        return imagen_koch(prof=kw.get("prof", 5), W=size, H=size)
    raise KeyError(nombre)


def main():
    ap = argparse.ArgumentParser(description="Generador de fractales")
    sub = ap.add_subparsers(dest="tipo", required=True)

    def comun(p, salida):
        p.add_argument("salida", nargs="?", default=salida)
        p.add_argument("--iteraciones", type=int, default=200)
        p.add_argument("--tamano", type=int, default=800)

    p = sub.add_parser("mandelbrot")
    comun(p, "mandelbrot.png")
    p.set_defaults(func=lambda a: imagen_escape("z*z + c", a.tamano, a.iteraciones))

    p = sub.add_parser("julia")
    comun(p, "julia.png")
    p.add_argument("--cx", type=float, default=-0.7)
    p.add_argument("--cy", type=float, default=0.27)
    p.set_defaults(func=lambda a: imagen_escape("z*z + c", a.tamano, a.iteraciones, "julia", a.cx, a.cy))

    p = sub.add_parser("helecho")
    p.add_argument("salida", nargs="?", default="helecho.png")
    p.add_argument("--iteraciones", type=int, default=200000)
    p.add_argument("--semilla", type=int, default=42)
    p.set_defaults(func=lambda a: imagen_helecho(a.iteraciones, a.semilla))

    p = sub.add_parser("sierpinski")
    p.add_argument("salida", nargs="?", default="sierpinski.png")
    p.add_argument("--profundidad", type=int, default=7)
    p.set_defaults(func=lambda a: imagen_sierpinski(a.profundidad))

    p = sub.add_parser("koch")
    p.add_argument("salida", nargs="?", default="koch.png")
    p.add_argument("--profundidad", type=int, default=5)
    p.set_defaults(func=lambda a: imagen_koch(a.profundidad))

    args = ap.parse_args()
    logging.info("Generacion de fractal iniciada: tipo=%s salida=%s",
                 args.tipo, args.salida)
    img = args.func(args)
    img.save(args.salida)
    print(f"Guardado: {args.salida}")
    logging.info("Generacion de fractal finalizada: %s", args.salida)


if __name__ == "__main__":
    main()
