# -*- coding: utf-8 -*-
"""
Compresor de video a MP4.
GUI tkinter que usa ffmpeg para recodificar (H.264/HEVC/AV1) o copiar streams.
"""

import json
import logging
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

# DnD opcional: tkinterdnd2 debe ser la clase base del Tk root
try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    BaseTk = TkinterDnD.Tk
    HAS_DND = True
except Exception:
    BaseTk = tk.Tk
    HAS_DND = False
    DND_FILES = None

# Carpeta de la app: junto al .py, o la del .exe si el launcher pasa COMPRESOR_APP_DIR
APP_DIR = Path(os.environ.get("APP_DIR") or os.environ.get("COMPRESOR_APP_DIR")
               or Path(__file__).resolve().parent)
LOG_FILE = APP_DIR / "compresor-de-video.log"
SETTINGS_FILE = APP_DIR / "settings.json"
CONFIG_FILE = APP_DIR / "config.json"   # legado: solo se usa una vez para migrar
RESULTS_FILE = APP_DIR / "resultados.json"

# Icono (PNG 128x128, fondo transparente) embebido en base64 para la ventana/barra de tareas
ICON_PNG_B64 = (
    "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"
)


def _find_tool(name: str):
    """Busca la herramienta en el PATH; si no, en <app>/ffmpeg/bin/ (instalado por el .bat)."""
    w = shutil.which(name)
    if w:
        return w
    cand = APP_DIR / "ffmpeg" / "bin" / f"{name}.exe"
    return str(cand) if cand.exists() else None


FFMPEG = _find_tool("ffmpeg")
FFPROBE = _find_tool("ffprobe")

VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".ts", ".mts", ".mpg", ".mpeg", ".vob", ".3gp", ".ogv"}

# ---------------------------------------------------------------- logging

# El log se reinicia (modo escritura) en cada apertura de la app
logging.basicConfig(
    filename=str(LOG_FILE),
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)


def log_error(msg: str) -> None:
    logging.error(msg)


def log_info(msg: str) -> None:
    logging.info(msg)


# ---------------------------------------------------------------- config

DEFAULT_CONFIG = {
    "codec": "h264_cpu",
    "quality": 28,
    "audio": "aac",          # "aac" | "aac96" | "copy"
    "max_height": 0,         # 0 = original
    "suffix": "_comprimido",
    "out_dir": "",           # "" = misma carpeta del video
    "use_cmp": False,        # True = carpeta original + sufijo "-cmp"
    "all_streams": True,     # True = conservar todas las pistas de audio y subtítulos
    # Efectos de video (solo se aplican al re-codificar)
    "fx_enabled": False,     # interruptor general: si esta apagado no se aplica ningun efecto
    "fx_contrast": 1.0,      # eq contrast  (1.0 = sin cambio)
    "fx_brightness": 0.0,    # eq brightness (-1..1, 0 = sin cambio)
    "fx_saturation": 1.0,    # eq saturation (1.0 = sin cambio)
    "fx_sharpen": 0.0,       # unsharp cantidad (0 = desactivado)
    "fx_blur": 0.0,          # gblur sigma (0 = desactivado)
    "fx_rot90": False,       # rotar 90 grados
    "fx_rot180": False,      # rotar 180 grados
    "fx_flipv": False,       # voltear vertical
}

CODECS = {
    "h264_cpu":  {"label": "H.264 (CPU - alta calidad)", "vcodec": "libx264", "extra": ["-preset", "medium"]},
    "h264_gpu":  {"label": "H.264 GPU (auto)", "vcodec": None},  # se resuelve por sondeo
    "hevc":      {"label": "HEVC/H.265 (CPU)", "vcodec": "libx265", "extra": ["-preset", "medium", "-tag:v", "hvc1"]},
    "av1":       {"label": "AV1 (SVT-AV1 - mejor compresion)", "vcodec": "libsvtav1", "extra": ["-preset", "8"]},
}

# Encoders H.264 por hardware, en orden de preferencia
HW_ENCODERS = {
    "h264_nvenc": {"extra": ["-preset", "p5"], "qarg": "-cq", "pix": "yuv420p"},
    "h264_qsv":   {"extra": ["-preset", "veryfast"], "qarg": "-global_quality", "pix": "nv12"},
    "h264_amf":   {"extra": ["-quality", "quality"], "qarg": "-qp_i", "pix": "yuv420p"},
}
HW_ENCODER = None  # resultado del sondeo: nombre del encoder disponible


def probe_hw_encoder() -> str | None:
    """Prueba cada encoder H.264 por hardware con un micro-encode; devuelve el primero que funcione."""
    global HW_ENCODER
    if HW_ENCODER is not None:
        return HW_ENCODER
    for enc in HW_ENCODERS:
        try:
            r = subprocess.run(
                [FFMPEG or "ffmpeg", "-hide_banner", "-loglevel", "error",
                 "-f", "lavfi", "-i", "color=black:size=128x128:rate=5:duration=0.2",
                 "-c:v", enc, "-f", "null", "-"],
                capture_output=True, timeout=30,
            )
            if r.returncode == 0:
                HW_ENCODER = enc
                return enc
        except Exception:
            continue
    HW_ENCODER = ""
    return None


def resolve_codec(cfg: dict) -> dict:
    """Devuelve {'vcodec','extra','qarg','pix'} segun el codec elegido."""
    key = cfg.get("codec", "h264_cpu")
    if key in ("h264_gpu", "h264_nvenc"):  # alias por compatibilidad
        enc = probe_hw_encoder()
        if not enc:
            raise RuntimeError("No hay ningun encoder H.264 por GPU disponible (NVENC/QSV/AMF)")
        hw = HW_ENCODERS[enc]
        return {"vcodec": enc, "extra": hw["extra"], "qarg": hw["qarg"], "pix": hw["pix"]}
    c = CODECS.get(key, CODECS["h264_cpu"])
    return {"vcodec": c["vcodec"], "extra": c["extra"],
            "qarg": "-crf", "pix": "yuv420p"}
AUDIO_MODES = {"aac": ["-c:a", "aac", "-b:a", "128k"],
               "aac96": ["-c:a", "aac", "-b:a", "96k"],
               "aac64": ["-c:a", "aac", "-b:a", "64k"],
               "copy": ["-c:a", "copy"]}
HEIGHTS = {"Original": 0, "1080p": 1080, "720p": 720, "480p": 480, "360p": 360, "240p": 240, "144p": 144}


def load_settings() -> tuple[dict, list]:
    """Lee settings.json -> (cfg, lista de archivos de entrada existentes).
    Si settings.json no existe pero config.json si, migra desde el formato antiguo."""
    path = SETTINGS_FILE
    if not path.exists() and CONFIG_FILE.exists():
        path = CONFIG_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    cfg = dict(DEFAULT_CONFIG)
    cfg.update({k: v for k, v in data.items() if k != "files"})
    files = []
    for s in data.get("files", []) or []:
        try:
            p = Path(s)
            if p.is_file():
                files.append(p.resolve())
        except Exception:
            continue
    return cfg, files


def save_results(results: list) -> None:
    try:
        RESULTS_FILE.write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        log_error(f"No se pudo guardar resultados.json: {e}")


def save_settings(data: dict) -> None:
    try:
        SETTINGS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        log_error(f"No se pudo guardar settings.json: {e}")


# ---------------------------------------------------------------- ffmpeg

def get_duration(path: Path) -> float:
    try:
        out = subprocess.run(
            [FFPROBE or "ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=30,
        )
        return float(out.stdout.strip())
    except Exception:
        return 0.0


def get_input_info(path: Path):
    """Devuelve (formato_contenedor, codec_video, [codecs_audio]) via ffprobe."""
    try:
        out = subprocess.run(
            [FFPROBE or "ffprobe", "-v", "error",
             "-show_entries", "format=format_name:stream=codec_type,codec_name",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=30,
        )
        data = json.loads(out.stdout or "{}")
        fmt = data.get("format", {}).get("format_name", "?")
        streams = data.get("streams", [])
        v = next((s.get("codec_name", "?") for s in streams
                  if s.get("codec_type") == "video"), "?")
        audios = [s.get("codec_name", "?") for s in streams
                  if s.get("codec_type") == "audio"]
        return fmt, v, audios
    except Exception:
        return "?", "?", []


def probe_media_info(path: Path):
    """Devuelve (codec_video, codec_audio, duracion_seg, (ancho, alto)) con una
    sola llamada a ffprobe."""
    try:
        out = subprocess.run(
            [FFPROBE or "ffprobe", "-v", "error",
             "-show_entries", "format=duration:stream=codec_type,codec_name,width,height",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=30,
        )
        data = json.loads(out.stdout or "{}")
        dur = float(data.get("format", {}).get("duration", 0) or 0)
        streams = data.get("streams", [])
        vstream = next((s for s in streams if s.get("codec_type") == "video"), None)
        v = vstream.get("codec_name", "?") if vstream else "-"
        w = int(vstream.get("width") or 0) if vstream else 0
        h = int(vstream.get("height") or 0) if vstream else 0
        audios = [s.get("codec_name", "?") for s in streams
                  if s.get("codec_type") == "audio"]
        return v, ("/".join(audios) if audios else "-"), dur, (w, h)
    except Exception:
        return "-", "-", 0.0, (0, 0)


def fmt_size(n: int) -> str:
    try:
        if n >= 1_000_000_000:
            return f"{n / 1_000_000_000:.2f} GB"
        if n >= 1_000_000:
            return f"{n / 1_000_000:.1f} MB"
        return f"{n / 1_000:.0f} KB"
    except Exception:
        return "?"


def fmt_duration(seconds: float) -> str:
    if not seconds or seconds <= 0:
        return "-"
    s = int(round(seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def build_output_path(src: Path, cfg: dict) -> Path:
    stem = src.stem
    if cfg.get("use_cmp"):
        suffix = "-cmp"
        out_dir = src.parent
    else:
        suffix = cfg.get("suffix", "_comprimido")
        out_dir = Path(cfg["out_dir"]) if cfg.get("out_dir") else src.parent
    # Si el destino existe, agregar _2, _3, ...
    candidate = out_dir / f"{stem}{suffix}.mp4"
    i = 2
    while candidate.exists():
        candidate = out_dir / f"{stem}{suffix}_{i}.mp4"
        i += 1
    return candidate


def video_filters(cfg: dict) -> str:
    """Cadena -vf: escala + efectos (color, nitidez, desenfoque, rotacion/volteo).

    Solo se genera si hay algo que aplicar; los filtros son de costo bajo (punto-a-punto
    o convolucion chica) para no penalizar el tiempo de re-codificacion.
    """
    parts = []

    # Escala (resolucion maxima)
    h = int(cfg.get("max_height", 0) or 0)
    if h > 0:
        parts.append(f"scale=-2:'min({h},ih)'")

    # Interruptor general: si esta apagado no se aplica ningun efecto
    if not cfg.get("fx_enabled"):
        return ",".join(parts)

    # Color: contraste / brillo / saturacion (filtro eq)
    try:
        c = float(cfg.get("fx_contrast", 1.0))
        b = float(cfg.get("fx_brightness", 0.0))
        s = float(cfg.get("fx_saturation", 1.0))
    except Exception:
        c, b, s = 1.0, 0.0, 1.0
    if abs(c - 1.0) > 1e-3 or abs(b) > 1e-3 or abs(s - 1.0) > 1e-3:
        parts.append(f"eq=contrast={c:.2f}:brightness={b:.2f}:saturation={s:.2f}")

    # Nitidez (unsharp)
    try:
        sharp = float(cfg.get("fx_sharpen", 0.0))
    except Exception:
        sharp = 0.0
    if sharp > 1e-3:
        parts.append(f"unsharp=5:5:{sharp:.2f}")

    # Desenfoque (gblur)
    try:
        blur = float(cfg.get("fx_blur", 0.0))
    except Exception:
        blur = 0.0
    if blur > 1e-3:
        parts.append(f"gblur=sigma={blur:.2f}")

    # Rotacion (90 + 180 se combinan) y volteo vertical
    deg = 0
    if cfg.get("fx_rot90"):
        deg += 90
    if cfg.get("fx_rot180"):
        deg += 180
    deg %= 360
    if deg == 90:
        parts.append("transpose=1")
    elif deg == 180:
        parts.append("hflip,vflip")
    elif deg == 270:
        parts.append("transpose=2")
    if cfg.get("fx_flipv"):
        parts.append("vflip")

    return ",".join(parts)


def ffmpeg_args(src: Path, dst: Path, cfg: dict, mode: str, in_vcodec: str = "") -> list:
    args = [FFMPEG or "ffmpeg", "-hide_banner", "-n", "-i", str(src)]

    # Conservar metadatos globales (titulo, descripcion, comment, tags) y capitulos
    args += ["-map_metadata", "0", "-map_chapters", "0"]

    # Conservar todas las pistas de audio y subtitulos (video: solo el primero)
    all_streams = bool(cfg.get("all_streams"))
    if all_streams:
        args += ["-map", "0:v:0?", "-map", "0:a?", "-map", "0:s?"]

    # Filtros de video (escala + efectos) solo al re-codificar
    if mode == "reencode":
        vf = video_filters(cfg)
        if vf:
            args += ["-vf", vf]

    if mode == "reencode":
        # Forzar CFR: evita el aviso "Non-monotonic DTS" (timestamps duplicados/no
        # monotonos) que aparece al recomprimir entradas VFR con encoders de hardware
        # (p.ej. h264_qsv) y que puede desincronizar el audio.
        args += ["-fps_mode", "cfr"]
        codec = resolve_codec(cfg)
        args += ["-c:v", codec["vcodec"]] + codec["extra"] + \
                [codec["qarg"], str(int(cfg.get("quality", 28)))]
        args += ["-pix_fmt", codec["pix"]]
        args += AUDIO_MODES.get(cfg.get("audio", "aac"), AUDIO_MODES["aac"])
    else:  # stream copy
        args += ["-c", "copy"]
        # Xvid/DivX (mpeg4) guarda "packed B-frames" (no estandar); al copiar el stream
        # a MP4 conviene desempaquetarlos con el bitstream filter para evitar el aviso
        # "packed B-frames" / "Discarding excessive bitstream in packed xvid" y problemas
        # de compatibilidad en el reproductor.
        if in_vcodec == "mpeg4":
            args += ["-bsf:v", "mpeg4_unpack_bframes"]

    # Subtitulos: MP4 solo admite "mov_text", asi que se convierten (tanto al
    # re-codificar como al copiar streams) para que no se descarten en el contenedor.
    if all_streams:
        args += ["-c:s", "mov_text"]

    args += ["-movflags", "+faststart", str(dst)]
    return args


class CompressionWorker(threading.Thread):
    """Procesa una cola de archivos llamando a ffmpeg con -progress."""

    def __init__(self, file_queue: queue.Queue, cfg: dict, mode: str, ui_queue: queue.Queue):
        super().__init__(daemon=True)
        self.file_queue = file_queue
        self.cfg = cfg
        self.mode = mode
        self.ui_queue = ui_queue
        self.cancel_flag = threading.Event()
        self.proc: subprocess.Popen | None = None

    def cancel(self):
        self.cancel_flag.set()
        # Matar el ffmpeg en curso inmediatamente (no esperar al loop de stdout)
        if self.proc is not None:
            try:
                self.proc.terminate()
            except Exception:
                pass

    def run(self):
        while True:
            try:
                item = self.file_queue.get_nowait()
            except queue.Empty:
                break
            if self.cancel_flag.is_set():
                self.ui_queue.put(("cancelled_all", None))
                break
            src = item["path"]
            self.ui_queue.put(("start", src))
            try:
                self.compress_one(src)
            except Exception as e:
                log_error(f"Error comprimiendo {src}: {e}")
                self.ui_queue.put(("error", (src, str(e))))
            finally:
                self.file_queue.task_done()
        self.ui_queue.put(("finished", None))

    def compress_one(self, src: Path):
        dst = build_output_path(src, self.cfg)
        duration = get_duration(src)
        in_fmt, in_v, in_a = get_input_info(src)
        audios_in = "+".join(in_a) if in_a else "sin audio"
        log_info(f"Inicio {src.name}: {in_fmt}({in_v}+{audios_in}) | {src}")

        # En modo "copiar streams", si el codec no cabe en MP4 se reintenta re-codificando
        modes = ["copy", "reencode"] if self.mode == "copy" else [self.mode]
        last_mode = modes[-1]
        result = ("failed", "", 0.0)
        for m in modes:
            last_mode = m
            result = self._run_ffmpeg(src, dst, m, duration, in_v)
            if result[0] != "failed" or self.cancel_flag.is_set():
                break
            try:
                dst.unlink(missing_ok=True)  # limpiar salida parcial antes del reintento
            except Exception:
                pass
            if m == "copy":
                log_info(f"copia de streams no compatible para {src.name}; reintentando re-codificando")
                self.ui_queue.put(("status", (src, "Codec no compatible con MP4, re-codificando...")))

        status, err_tail, elapsed, _rc = result

        if status == "cancelled" or self.cancel_flag.is_set():
            try:
                dst.unlink(missing_ok=True)
            except Exception:
                pass
            self.ui_queue.put(("cancelled", src))
        elif status == "done":
            if last_mode == "copy":
                out_v, out_a = "copia", "copia"
            else:
                try:
                    out_v = resolve_codec(self.cfg)["vcodec"]
                except Exception:
                    out_v = "?"
                out_a = "AAC64" if self.cfg.get("audio") == "aac64" else \
                        ("AAC96" if self.cfg.get("audio") == "aac96" else \
                         ("AAC" if self.cfg.get("audio") == "aac" else "copia"))
            modo = "copia" if last_mode == "copy" else "re-encode"
            log_info(
                f"OK {src.name}: {in_fmt}({in_v}+{audios_in}) -> "
                f"MP4({out_v}+{out_a}) en {elapsed:.1f}s [{modo}] | {src} -> {dst}"
            )
            codec_info = (in_v, audios_in)
            self.ui_queue.put(("done", (src, dst, codec_info)))
        else:
            detail = f"ffmpeg termino con codigo {_rc}"
            if err_tail:
                detail += f": {err_tail}"
            log_error(f"{detail} | archivo: {src}")
            try:
                dst.unlink(missing_ok=True)
            except Exception:
                pass
            self.ui_queue.put(("error", (src, detail)))

    @staticmethod
    def _read_progress(prog_path: str, duration: float):
        """Lee el ultimo out_time_ms del archivo -progress de ffmpeg. Devuelve % o None."""
        try:
            raw = Path(prog_path).read_bytes()[-4000:].decode("utf-8", "replace")
        except Exception:
            return None
        ms = None
        for line in raw.splitlines():
            if line.startswith("out_time_ms=") or line.startswith("out_time_us="):
                try:
                    ms = int(line.split("=", 1)[1])
                except ValueError:
                    pass
        if ms is None or ms < 0 or duration <= 0:
            return None
        # out_time_ms puede venir en microsegundos si el campo es out_time_us;
        # ffmpeg reporta out_time_ms en microsegundos realmente -> dividir entre 1e6 da segundos
        return min(99, int(ms / 1_000_000 / duration * 100))

    def _run_ffmpeg(self, src: Path, dst: Path, mode: str, duration: float, in_vcodec: str = ""):
        """Ejecuta ffmpeg con su propia ventana de consola. Devuelve (status, err_tail, elapsed, rc)."""
        cmd = ffmpeg_args(src, dst, self.cfg, mode, in_vcodec)
        prog_fd, prog_path = tempfile.mkstemp(prefix="ffmpeg_prog_", suffix=".txt")
        os.close(prog_fd)
        cmd[1:1] = ["-progress", prog_path]  # progreso a archivo; la consola muestra ffmpeg normal

        t0 = time.monotonic()
        proc = subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_CONSOLE)
        self.proc = proc
        last_pct = -1
        try:
            while proc.poll() is None:
                if self.cancel_flag.is_set():
                    proc.terminate()
                    break
                pct = self._read_progress(prog_path, duration)
                if pct is not None and pct != last_pct:
                    last_pct = pct
                    self.ui_queue.put(("progress", (src, pct)))
                time.sleep(0.2)
            pct = self._read_progress(prog_path, duration)
            if pct is not None and pct != last_pct:
                self.ui_queue.put(("progress", (src, min(99, pct))))
        except Exception:
            proc.kill()
            raise
        finally:
            self.proc = None
            try:
                os.unlink(prog_path)
            except Exception:
                pass
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()

        elapsed = time.monotonic() - t0
        if self.cancel_flag.is_set():
            return "cancelled", "", elapsed, proc.returncode
        if proc.returncode == 0 and dst.exists() and dst.stat().st_size > 0:
            return "done", "", elapsed, 0
        return "failed", "", elapsed, proc.returncode


# ---------------------------------------------------------------- GUI

class App(BaseTk):
    def __init__(self):
        super().__init__()
        self.title("Compresor de Video a MP4")

        # Icono de la ventana/barra de tareas: iconbitmap solo cambia la barra de
        # titulo; para la taskbar de Windows hace falta iconphoto (PNG) + AppUserModelID.
        try:
            _ico = APP_DIR / "app.ico"
            if _ico.exists():
                self.iconbitmap(default=str(_ico))
        except Exception:
            pass
        try:
            self._icon_img = tk.PhotoImage(data=ICON_PNG_B64)
            self.iconphoto(True, self._icon_img)
        except Exception:
            pass

        self.cfg, self.files = load_settings()
        self.media_info: dict[Path, tuple] = {}  # path -> (codec_video, codec_audio, duracion, (ancho, alto))
        self._probing: set = set()               # paths con sondeo ffprobe en curso
        self.converted: dict[Path, Path] = {}  # origen -> destino (conversiones OK)
        self.results: list[list] = []  # [nombre, mb_in, mb_out, codec] de la sesion actual
        self.results_win = None         # Toplevel de resultados (None si esta cerrado)
        self.results_list = None        # Listbox dentro de la ventana de resultados
        self.done_count = 0
        self.err_count = 0
        self.cancel_count = 0
        self.total_files = 0
        self._status_msg = "Listo"
        self._total_pct = 0.0
        self.last_out_folder: Path | None = None
        self.ui_queue: queue.Queue = queue.Queue()
        self.worker: CompressionWorker | None = None
        self._sort_col: str | None = None   # columna de ordenacion activa
        self._sort_asc = True               # sentido (True = ascendente)

        self._build_ui()
        self._apply_config()
        # Ajustar la ventana al tamano que pide el contenido para que TODOS los
        # controles se vean a la vez, y abrirla siempre en la esquina superior
        # izquierda (posicion +0+0). El minsize evita que se pueda encoger hasta
        # ocultar controles.
        self.update_idletasks()
        w = max(self.winfo_reqwidth(), 760)
        h = max(self.winfo_reqheight(), 660)
        self.minsize(w, h)
        self.geometry(f"{w}x{h}+0+0")
        self._refresh_list()  # restaurar la lista de entrada guardada
        # Sondear encoder H.264 por GPU en segundo plano (NVENC/QSV/AMF)
        threading.Thread(target=probe_hw_encoder, daemon=True).start()
        self.after(100, self._poll_ui_queue)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- DnD ----------
    def _on_drop(self, event):
        # tkinterdnd2 devuelve rutas entrecomilladas o entre llaves {..}
        raw = event.data
        paths = []
        for m in re.finditer(r'"([^"]+)"|\{([^}]+)\}|(\S+)', raw):
            p = m.group(1) or m.group(2) or m.group(3)
            paths.append(Path(p))
        for p in paths:
            if p.is_dir():
                for f in sorted(p.iterdir()):
                    if f.suffix.lower() in VIDEO_EXTS:
                        self._add_file(f)
            elif p.suffix.lower() in VIDEO_EXTS:
                self._add_file(p)
        self._refresh_list()

    # ---------- UI ----------
    def _build_ui(self):
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")

        # Lista de archivos (ListView: nombre, codec video/audio, tamano y duracion)
        list_frame = ttk.LabelFrame(self, text="Archivos de video", padding=6)
        list_frame.pack(fill="both", expand=True, padx=8)

        cols = ("name", "vcodec", "acodec", "dims", "size", "duration")
        self.tree = ttk.Treeview(list_frame, columns=cols, show="headings",
                                 selectmode="extended")
        # Titulos base de cada columna; el encabezado anade una flecha que indica
        # el sentido de ordenacion actual (ver _update_headings).
        self._col_titles = {"name": "Archivo", "vcodec": "Video", "acodec": "Audio",
                            "dims": "Dimensiones", "size": "Tamano", "duration": "Duracion"}
        for c, t in self._col_titles.items():
            self.tree.heading(c, text=t, command=lambda cc=c: self._sort_column(cc))
        self.tree.column("name", width=300, minwidth=160, anchor="w")
        self.tree.column("vcodec", width=80, minwidth=60, anchor="center", stretch=False)
        self.tree.column("acodec", width=90, minwidth=60, anchor="center", stretch=False)
        self.tree.column("dims", width=100, minwidth=80, anchor="center", stretch=False)
        self.tree.column("size", width=90, minwidth=70, anchor="e", stretch=False)
        self.tree.column("duration", width=90, minwidth=70, anchor="center", stretch=False)
        sb = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        # DnD opcional (requiere tkinterdnd2)
        if HAS_DND:
            try:
                self.drop_target_register(DND_FILES)
                self.dnd_bind("<<Drop>>", self._on_drop)
            except Exception as e:
                log_error(f"DnD no disponible: {e}")

        btns = ttk.Frame(list_frame)
        btns.pack(side="right", fill="y", padx=(6, 0))
        ttk.Button(btns, text="Agregar...", command=self._add_dialog).pack(fill="x", pady=2)
        ttk.Button(btns, text="Quitar", command=self._remove_selected).pack(fill="x", pady=2)
        ttk.Button(btns, text="Limpiar", command=self._clear_all).pack(fill="x", pady=2)

        # Menu contextual
        self.menu = tk.Menu(self, tearoff=0)
        self.menu.add_command(label="Quitar seleccionado", command=self._remove_selected)
        self.menu.add_command(label="Abrir Video Seleccionado", command=self._open_selected_video)
        self.menu.add_command(label="Abrir carpeta", command=self._open_folder)
        self.menu.add_separator()
        self.menu.add_command(label="Seleccionar todos",
                              command=lambda: self.tree.selection_set(self.tree.get_children()))
        self.menu.add_command(label="Quitar todos", command=self._clear_all)
        self.tree.bind("<Button-3>", self._popup_menu)

        # Opciones
        opts = ttk.LabelFrame(self, text="Opciones de compresion", padding=6)
        opts.pack(fill="x", padx=8, pady=6)

        row1 = ttk.Frame(opts)
        row1.pack(fill="x", pady=2)
        ttk.Label(row1, text="Codec:").pack(side="left")
        self.codec_var = tk.StringVar()
        self.codec_box = ttk.Combobox(row1, textvariable=self.codec_var,
                                      values=[v["label"] for v in CODECS.values()],
                                      state="readonly", width=34)
        self.codec_box.pack(side="left", padx=6)

        ttk.Label(row1, text="Compresion (CRF):").pack(side="left", padx=(16, 0))
        self.quality_var = tk.IntVar(value=28)
        self.quality_scale = ttk.Scale(row1, from_=18, to=40, variable=self.quality_var,
                                       orient="horizontal", length=140)
        self.quality_scale.pack(side="left", padx=6)
        self.quality_lbl = ttk.Label(row1, textvariable=self.quality_var, width=3)
        self.quality_lbl.pack(side="left")

        row2 = ttk.Frame(opts)
        row2.pack(fill="x", pady=2)
        ttk.Label(row2, text="Audio:").pack(side="left")
        self.audio_var = tk.StringVar(value="aac")
        ttk.Combobox(row2, textvariable=self.audio_var,
                     values=["aac (128 kbps)", "aac (96 kbps)", "aac 64 kbps", "copiar original"],
                     state="readonly", width=18).pack(side="left", padx=6)

        ttk.Label(row2, text="Resolucion max:").pack(side="left", padx=(16, 0))
        self.height_var = tk.StringVar(value="Original")
        ttk.Combobox(row2, textvariable=self.height_var,
                     values=list(HEIGHTS.keys()), state="readonly",
                     width=10).pack(side="left", padx=6)

        ttk.Label(row2, text="Modo:").pack(side="left", padx=(16, 0))
        self.mode_var = tk.StringVar(value="reencode")
        ttk.Combobox(row2, textvariable=self.mode_var,
                     values=["Re-codificar (recomendado)", "Solo copiar streams (sin recomprimir)"],
                     state="readonly", width=38).pack(side="left", padx=6)

        row3 = ttk.Frame(opts)
        row3.pack(fill="x", pady=2)
        ttk.Label(row3, text="Carpeta salida:").pack(side="left")
        self.outdir_var = tk.StringVar()
        self._outdir_entry = ttk.Entry(row3, textvariable=self.outdir_var, width=40)
        self._outdir_entry.pack(side="left", padx=6)
        self._outdir_btn = ttk.Button(row3, text="Examinar...", command=self._choose_outdir)
        self._outdir_btn.pack(side="left")
        self.use_cmp_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row3, text="Carpeta original (-cmp)", variable=self.use_cmp_var,
                        command=self._toggle_cmp).pack(side="left", padx=12)

        row4 = ttk.Frame(opts)
        row4.pack(fill="x", pady=2)
        self.all_streams_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row4, text="Conservar todas las pistas de audio y subtitulos",
                        variable=self.all_streams_var).pack(side="left")

        # Efectos de video (solo al re-codificar)
        fx = ttk.LabelFrame(self, text="Efectos de video (solo Re-codificar)", padding=6)
        fx.pack(fill="x", padx=8)
        self._fx_widgets = []

        fx_row0 = ttk.Frame(fx)
        fx_row0.pack(fill="x", pady=2)
        self.fx_enabled_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(fx_row0, text="Habilitar efectos", variable=self.fx_enabled_var,
                        command=self._toggle_fx).pack(side="left")
        ttk.Label(fx_row0, text="(apagado = ningun efecto se aplica)",
                  foreground="#666666").pack(side="left", padx=8)

        fx_row1 = ttk.Frame(fx)
        fx_row1.pack(fill="x", pady=2)
        self.fx_contrast_var = tk.DoubleVar(value=1.0)
        self._fx_slider(fx_row1, "Contraste", self.fx_contrast_var, 0.5, 2.0)
        self.fx_brightness_var = tk.DoubleVar(value=0.0)
        self._fx_slider(fx_row1, "Brillo", self.fx_brightness_var, -0.5, 0.5)
        self.fx_saturation_var = tk.DoubleVar(value=1.0)
        self._fx_slider(fx_row1, "Saturacion", self.fx_saturation_var, 0.0, 2.0)

        fx_row2 = ttk.Frame(fx)
        fx_row2.pack(fill="x", pady=2)
        self.fx_sharpen_var = tk.DoubleVar(value=0.0)
        self._fx_slider(fx_row2, "Sharpen", self.fx_sharpen_var, 0.0, 3.0)
        self.fx_blur_var = tk.DoubleVar(value=0.0)
        self._fx_slider(fx_row2, "Blur", self.fx_blur_var, 0.0, 10.0)

        fx_row3 = ttk.Frame(fx)
        fx_row3.pack(fill="x", pady=2)
        ttk.Label(fx_row3, text="Geometria:").pack(side="left")
        self.fx_rot90_var = tk.BooleanVar(value=False)
        cb = ttk.Checkbutton(fx_row3, text="Rotar 90", variable=self.fx_rot90_var)
        cb.pack(side="left", padx=(8, 0))
        self._fx_widgets.append(cb)
        self.fx_rot180_var = tk.BooleanVar(value=False)
        cb = ttk.Checkbutton(fx_row3, text="Rotar 180", variable=self.fx_rot180_var)
        cb.pack(side="left", padx=(8, 0))
        self._fx_widgets.append(cb)
        self.fx_flipv_var = tk.BooleanVar(value=False)
        cb = ttk.Checkbutton(fx_row3, text="Voltear vertical", variable=self.fx_flipv_var)
        cb.pack(side="left", padx=(8, 0))
        self._fx_widgets.append(cb)
        ttk.Button(fx_row3, text="Restablecer", command=self._reset_fx).pack(side="right")

        # Progreso
        prog_frame = ttk.LabelFrame(self, text="Progreso", padding=6)
        prog_frame.pack(fill="x", padx=8, pady=6)
        prog_top = ttk.Frame(prog_frame)
        prog_top.pack(fill="x")
        ttk.Label(prog_top, text="Archivo actual:").pack(side="left")
        self.current_lbl = ttk.Label(prog_top, text="-", foreground="#0066cc")
        self.current_lbl.pack(side="left", padx=(2, 0))
        self.count_lbl = ttk.Label(prog_top, text="Archivos: 0/0")
        self.count_lbl.pack(side="right")
        self.progress = ttk.Progressbar(prog_frame, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(4, 0))
        prog_total_row = ttk.Frame(prog_frame)
        prog_total_row.pack(fill="x", pady=(4, 0))
        ttk.Label(prog_total_row, text="Total:").pack(side="left")
        self.progress_total = ttk.Progressbar(prog_total_row, mode="determinate", maximum=100)
        self.progress_total.pack(side="left", fill="x", expand=True, padx=6)

        # Botones finales
        bot = ttk.Frame(self, padding=8)
        bot.pack(fill="x")
        self.start_btn = ttk.Button(bot, text="Comprimir", command=self._start)
        self.start_btn.pack(side="left")
        self.cancel_btn = ttk.Button(bot, text="Cancelar", command=self._cancel, state="disabled")
        self.cancel_btn.pack(side="left", padx=8)
        self.open_out_btn = ttk.Button(bot, text="Abrir carpeta de salida", command=self._open_outdir)
        self.open_out_btn.pack(side="right")
        self.results_btn = ttk.Button(bot, text="Ver resultados", command=self._show_results_window)
        self.results_btn.pack(side="right", padx=8)
        self.del_btn = ttk.Button(bot, text="Borrar los ya convertidos",
                                  command=self._delete_originals, state="disabled")
        self.del_btn.pack(side="right", padx=8)

        # Barra de estado (muy abajo)
        self.status_bar = ttk.Label(self, text="Listo", anchor="w",
                                    relief="sunken", padding=(6, 3))
        self.status_bar.pack(side="bottom", fill="x")

    @staticmethod
    def _result_row_text(name: str, mb_in: float, mb_out: float, codec: str = "") -> str:
        pct = (1 - mb_out / mb_in) * 100 if mb_in else 0
        sign = "-" if pct >= 0 else "+"
        codec_txt = f"[{codec}] " if codec else ""
        return f"{name} {codec_txt} {mb_in:,.1f} MB -> {mb_out:,.1f} MB   ({sign}{abs(pct):.0f}%)"

    def _add_result_row(self, name: str, mb_in: float, mb_out: float, codec: str = ""):
        # Solo se inserta si la ventana de resultados esta abierta; al abrirla se
        # rellena desde self.results, por lo que no se pierde ningun dato.
        if self.results_list is None:
            return
        self.results_list.insert(
            tk.END, self._result_row_text(name, mb_in, mb_out, codec)
        )
        self.results_list.see(tk.END)

    def _show_results_window(self):
        """Abre (o trae al frente) la ventana aparte con la lista de resultados."""
        if self.results_win is not None and self.results_win.winfo_exists():
            self.results_win.deiconify()
            self.results_win.lift()
            self.results_win.focus_force()
            return

        win = tk.Toplevel(self)
        win.title("Resultados de compresion")
        win.geometry("640x420")
        win.minsize(480, 260)
        try:
            win.iconphoto(True, self._icon_img)
        except Exception:
            pass

        frame = ttk.LabelFrame(win, text="Comparacion original / comprimido", padding=6)
        frame.pack(fill="both", expand=True, padx=8, pady=8)
        listbox = tk.Listbox(frame, activestyle="none")
        sb = ttk.Scrollbar(frame, orient="vertical", command=listbox.yview)
        listbox.configure(yscrollcommand=sb.set)
        listbox.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        for row in self.results:
            try:
                listbox.insert(tk.END, self._result_row_text(*row))
            except Exception:
                pass
        if self.results:
            listbox.see(tk.END)

        def _on_close():
            self.results_list = None
            self.results_win = None
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", _on_close)
        self.results_win = win
        self.results_list = listbox

    def _set_status(self, msg: str):
        """Actualiza el texto de la barra de estado (con % total al final si hay cola)."""
        self._status_msg = msg
        suffix = f"   |   Total: {self._total_pct:.0f}%" if self.total_files else ""
        self.status_bar.config(text=msg + suffix)

    def _update_total_progress(self, current_pct: float = 0.0):
        """Barra de progreso total: (completados + % del actual) / total."""
        if not self.total_files:
            self.progress_total["value"] = 0
            self._total_pct = 0.0
            return
        total = (self.done_count + current_pct / 100.0) / self.total_files * 100
        self._total_pct = min(100.0, total)
        self.progress_total["value"] = self._total_pct
        self._set_status(self._status_msg)

    def _fx_slider(self, parent, text, var, frm, to):
        """Slider con etiqueta y valor numerico en vivo."""
        box = ttk.Frame(parent)
        box.pack(side="left", padx=(0, 14))
        ttk.Label(box, text=text, width=9).pack(side="left")
        sc = ttk.Scale(box, from_=frm, to=to, variable=var, orient="horizontal",
                       length=120)
        sc.pack(side="left")
        self._fx_widgets.append(sc)
        val = ttk.Label(box, width=6)
        val.pack(side="left")

        def _upd(*_):
            try:
                val.config(text=f"{var.get():.2f}")
            except Exception:
                pass

        var.trace_add("write", _upd)
        _upd()
        return box

    def _toggle_fx(self):
        """Habilita/deshabilita los controles de efectos segun el interruptor general."""
        state = "normal" if self.fx_enabled_var.get() else "disabled"
        for w in self._fx_widgets:
            try:
                w.config(state=state)
            except Exception:
                pass

    def _reset_fx(self):
        self.fx_contrast_var.set(1.0)
        self.fx_brightness_var.set(0.0)
        self.fx_saturation_var.set(1.0)
        self.fx_sharpen_var.set(0.0)
        self.fx_blur_var.set(0.0)
        self.fx_rot90_var.set(False)
        self.fx_rot180_var.set(False)
        self.fx_flipv_var.set(False)

    def _apply_config(self):
        codec_label = CODECS.get(self.cfg.get("codec", "h264_cpu"), CODECS["h264_cpu"])["label"]
        self.codec_var.set(codec_label)
        self.quality_var.set(int(self.cfg.get("quality", 28)))
        audio = self.cfg.get("audio", "aac")
        if audio == "aac96":
            self.audio_var.set("aac (96 kbps)")
        elif audio == "aac64":
            self.audio_var.set("aac 64 kbps")
        elif audio == "aac":
            self.audio_var.set("aac (128 kbps)")
        else:
            self.audio_var.set("copiar original")
        h = int(self.cfg.get("max_height", 0) or 0)
        self.height_var.set(next((k for k, v in HEIGHTS.items() if v == h), "Original"))
        self.mode_var.set("Solo copiar streams (sin recomprimir)" if self.cfg.get("mode") == "copy" else "Re-codificar (recomendado)")
        self.outdir_var.set(self.cfg.get("out_dir", ""))
        self.use_cmp_var.set(bool(self.cfg.get("use_cmp")))
        self.all_streams_var.set(bool(self.cfg.get("all_streams")))
        self.fx_enabled_var.set(bool(self.cfg.get("fx_enabled")))
        self.fx_contrast_var.set(float(self.cfg.get("fx_contrast", 1.0)))
        self.fx_brightness_var.set(float(self.cfg.get("fx_brightness", 0.0)))
        self.fx_saturation_var.set(float(self.cfg.get("fx_saturation", 1.0)))
        self.fx_sharpen_var.set(float(self.cfg.get("fx_sharpen", 0.0)))
        self.fx_blur_var.set(float(self.cfg.get("fx_blur", 0.0)))
        self.fx_rot90_var.set(bool(self.cfg.get("fx_rot90")))
        self.fx_rot180_var.set(bool(self.cfg.get("fx_rot180")))
        self.fx_flipv_var.set(bool(self.cfg.get("fx_flipv")))
        self._toggle_fx()
        self._toggle_cmp()

    def _toggle_cmp(self):
        state = "disabled" if self.use_cmp_var.get() else "normal"
        self._outdir_entry.config(state=state)
        self._outdir_btn.config(state=state)

    def _collect_config(self) -> dict:
        cfg = dict(self.cfg)
        label = self.codec_var.get()
        codec_key = next((k for k, v in CODECS.items() if v["label"] == label), "h264_cpu")
        cfg["codec"] = codec_key
        cfg["quality"] = int(self.quality_var.get())
        av = self.audio_var.get()
        if av.startswith("aac"):
            if "64" in av:
                cfg["audio"] = "aac64"
            elif "96" in av:
                cfg["audio"] = "aac96"
            else:
                cfg["audio"] = "aac"
        else:
            cfg["audio"] = "copy"
        cfg["max_height"] = HEIGHTS.get(self.height_var.get(), 0)
        cfg["out_dir"] = self.outdir_var.get().strip()
        cfg["use_cmp"] = bool(self.use_cmp_var.get())
        cfg["all_streams"] = bool(self.all_streams_var.get())
        cfg["mode"] = "copy" if self.mode_var.get().startswith("Solo") else "reencode"
        cfg["suffix"] = self.cfg.get("suffix", "_comprimido")
        cfg["fx_enabled"] = bool(self.fx_enabled_var.get())
        cfg["fx_contrast"] = round(float(self.fx_contrast_var.get()), 2)
        cfg["fx_brightness"] = round(float(self.fx_brightness_var.get()), 2)
        cfg["fx_saturation"] = round(float(self.fx_saturation_var.get()), 2)
        cfg["fx_sharpen"] = round(float(self.fx_sharpen_var.get()), 2)
        cfg["fx_blur"] = round(float(self.fx_blur_var.get()), 2)
        cfg["fx_rot90"] = bool(self.fx_rot90_var.get())
        cfg["fx_rot180"] = bool(self.fx_rot180_var.get())
        cfg["fx_flipv"] = bool(self.fx_flipv_var.get())
        return cfg

    def _save_settings(self):
        """Guarda todos los parametros y la lista de entrada en settings.json."""
        try:
            data = self._collect_config()
            data["files"] = [str(p) for p in self.files]
            save_settings(data)
        except Exception as e:
            log_error(f"No se pudo guardar settings.json: {e}")

    # ---------- acciones ----------
    def _add_file(self, p: Path):
        p = p.resolve()
        if p not in self.files:
            self.files.append(p)

    def _add_dialog(self):
        paths = filedialog.askopenfilenames(
            title="Seleccionar videos",
            filetypes=[("Videos", " ".join(f"*{e}" for e in sorted(VIDEO_EXTS))), ("Todos", "*.*")],
        )
        for s in paths:
            self._add_file(Path(s))
        self._refresh_list()

    def _refresh_list(self):
        self.tree.delete(*self.tree.get_children())
        to_probe = []
        for f in self.files:
            iid = str(f)
            try:
                size = fmt_size(f.stat().st_size)
            except Exception:
                size = "?"
            info = self.media_info.get(f)
            if info:
                v, a, dur, dims = info
                self.tree.insert("", "end", iid=iid,
                                 values=(f.name, v, a, self._fmt_dims(dims), size,
                                         fmt_duration(dur)))
            else:
                self.tree.insert("", "end", iid=iid,
                                 values=(f.name, "...", "...", "...", size, "..."))
                if f not in self._probing:
                    self._probing.add(f)
                    to_probe.append(f)
        if to_probe:
            threading.Thread(target=self._probe_worker, args=(to_probe,), daemon=True).start()
        self._apply_sort()
        self._save_settings()

    @staticmethod
    def _fmt_dims(dims) -> str:
        """Formatea (ancho, alto) como '1920x1080' (o '-' si se desconoce)."""
        try:
            w, h = dims
            return f"{w}x{h}" if w and h else "-"
        except Exception:
            return "-"

    def _sort_column(self, col: str):
        """Ordena la lista por la columna pulsada; repetir invierte el sentido."""
        if self._sort_col == col:
            self._sort_asc = not self._sort_asc
        else:
            self._sort_col = col
            self._sort_asc = True
        self._apply_sort()

    def _apply_sort(self):
        """Reordena las filas del Treeview segun la columna/sentido activos."""
        col = self._sort_col
        if not col:
            return
        items = list(self.tree.get_children(""))
        items.sort(key=lambda iid: self._sort_key(iid, col), reverse=not self._sort_asc)
        for idx, iid in enumerate(items):
            self.tree.move(iid, "", idx)
        self._update_headings()

    def _sort_key(self, iid: str, col: str):
        p = Path(iid)
        if col == "name":
            return p.name.casefold()
        if col == "size":
            try:
                return p.stat().st_size
            except Exception:
                return -1
        info = self.media_info.get(p)
        if col == "duration":
            return info[2] if info else -1.0
        if col == "dims":
            w, h = info[3] if info else (0, 0)
            return w * h
        # codecs de video/audio
        if info:
            return (info[0] if col == "vcodec" else info[1]).casefold()
        return ""

    def _update_headings(self):
        """Muestra una flecha en el encabezado de la columna de ordenacion."""
        for c, base in self._col_titles.items():
            if c == self._sort_col:
                base = f"{base} {'▲' if self._sort_asc else '▼'}"
            self.tree.heading(c, text=base)

    def _probe_worker(self, paths: list):
        """Lee codec/duracion/dimensiones de cada archivo con ffprobe (hilo aparte)."""
        for p in paths:
            try:
                v, a, dur, dims = probe_media_info(p)
            except Exception:
                v, a, dur, dims = "-", "-", 0.0, (0, 0)
            self.ui_queue.put(("media_info", (p, v, a, dur, dims)))

    def _remove_from_list(self, path: Path):
        """Quita un archivo de la lista de entrada (memoria + Treeview + settings)."""
        try:
            self.files.remove(path)
        except ValueError:
            pass
        iid = str(path)
        if self.tree.exists(iid):
            self.tree.delete(iid)
        self._save_settings()

    def _selected_paths(self):
        return [Path(i) for i in self.tree.selection()]

    def _remove_selected(self):
        sel = set(self.tree.selection())
        for iid in sel:
            self.tree.delete(iid)
        self.files = [f for f in self.files if str(f) not in sel]
        self._save_settings()

    def _clear_all(self):
        self.files.clear()
        self.tree.delete(*self.tree.get_children())
        self._save_settings()

    def _popup_menu(self, event):
        iid = self.tree.identify_row(event.y)
        if iid and iid not in self.tree.selection():
            self.tree.selection_set(iid)
        self.menu.tk_popup(event.x_root, event.y_root)

    def _open_folder(self):
        sel = self._selected_paths()
        if sel:
            folder = str(sel[0].parent)
        else:
            folder = self.outdir_var.get().strip() or str(APP_DIR)
        os.startfile(folder)

    def _open_selected_video(self):
        """Abre el/los video(s) seleccionado(s) con el reproductor predeterminado."""
        sel = self._selected_paths()
        if not sel:
            messagebox.showinfo("Abrir video", "Selecciona al menos un video de la lista.")
            return
        for p in sel:
            try:
                os.startfile(str(p))
            except Exception as e:
                log_error(f"No se pudo abrir {p}: {e}")
                messagebox.showerror("Abrir video", f"No se pudo abrir:\n{p}\n\n{e}")
                return

    def _update_del_btn(self):
        """Habilita el boton solo si hay originales convertidos por borrar."""
        has = any(s.exists() and self.converted[s].exists() for s in self.converted)
        self.del_btn.config(state="normal" if has else "disabled")

    def _delete_originals(self):
        """Envia a la Papelera los originales que se convirtieron correctamente."""
        # Solo originales convertidos OK: el MP4 destino debe existir y no estar vacio
        ok = [
            s for s in self.converted
            if s.exists()
            and self.converted[s].exists() and self.converted[s].stat().st_size > 0
        ]
        if not ok:
            self._set_status("No hay archivos convertidos por borrar")
            self._update_del_btn()
            return
        self.del_btn.config(state="disabled")
        self._set_status(f"Enviando {len(ok)} archivo(s) a la papelera...")
        threading.Thread(target=self._recycle_worker, args=(ok,), daemon=True).start()

    def _recycle_worker(self, ok: list):
        """Envia los archivos a la Papelera via PowerShell (hilo aparte)."""
        err = ""
        ps_path = None
        try:
            # Microsoft.VisualBasic FileIO -> Papelera de Windows real
            # (script .ps1 temporal para evitar limites de longitud de linea de comandos)
            escaped = ",".join("'" + str(p).replace("'", "''") + "'" for p in ok)
            ps_script = (
                "Add-Type -AssemblyName Microsoft.VisualBasic\n"
                "$OutputEncoding = [System.Text.Encoding]::UTF8\n"
                f"$files = @({escaped})\n"
                "$total = $files.Count\n"
                "$i = 0\n"
                "Write-Host ''\n"
                "Write-Host ('=== Enviando ' + $total + ' archivo(s) a la PAPELERA ===') -ForegroundColor Yellow\n"
                "Write-Host ''\n"
                "foreach($f in $files){\n"
                "  $i++\n"
                "  $name = Split-Path -Leaf $f\n"
                "  Write-Host ('[' + $i + '/' + $total + '] ' + $name) -ForegroundColor Cyan\n"
                "  try {\n"
                "    [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile("
                "$f,'OnlyErrorDialogs','SendToRecycleBin')\n"
                "    Write-Host '    -> OK' -ForegroundColor Green\n"
                "  } catch {\n"
                "    Write-Host ('    -> ERROR: ' + $_.Exception.Message) -ForegroundColor Red\n"
                "  }\n"
                "}\n"
                "Write-Host ''\n"
                "Write-Host '=== Proceso finalizado ===' -ForegroundColor Yellow\n"
                "Read-Host 'Presiona Enter para cerrar'\n"
            )
            fd, ps_path = tempfile.mkstemp(prefix="del_orig_", suffix=".ps1")
            # utf-8-sig (BOM) para que PowerShell 5.1 detecte UTF-8 y no corrompa acentos
            with os.fdopen(fd, "w", encoding="utf-8-sig") as f:
                f.write(ps_script)
            # Ventana de consola propia para que el usuario vea el progreso
            r = subprocess.run(
                ["powershell", "-NoProfile",
                 "-ExecutionPolicy", "Bypass", "-File", ps_path],
                creationflags=subprocess.CREATE_NEW_CONSOLE,
            )
            # No fiarse del returncode (0xC000013A si se cierra la consola):
            # verificar que archivos ya no existen = enviados a la Papelera
            deleted = [p for p in ok if not Path(p).exists()]
            remaining = [p for p in ok if Path(p).exists()]
            err = ""
            if r.returncode != 0:
                err = f"PowerShell codigo {r.returncode}"
                log_error(f"Codigo powershell al papelera: {r.returncode}")
            if remaining:
                err = (err + " | " if err else "") + f"{len(remaining)} archivo(s) no se eliminaron"
            self.ui_queue.put(("recycle", (deleted, remaining, err)))
        except Exception as e:
            err = str(e)[:300]
            log_error(f"Error enviando a papelera: {e}")
            self.ui_queue.put(("recycle", ([], list(ok), err)))
        finally:
            if ps_path:
                try:
                    os.unlink(ps_path)
                except Exception:
                    pass

    def _open_outdir(self):
        cfg = self._collect_config()
        sel = self._selected_paths()
        if sel:
            folder = build_output_path(sel[0], cfg).parent
        elif self.files:
            folder = build_output_path(self.files[0], cfg).parent
        elif self.last_out_folder is not None:
            folder = self.last_out_folder
        else:
            d = cfg.get("out_dir", "").strip()
            folder = Path(d) if d else APP_DIR
        os.startfile(str(folder))

    def _choose_outdir(self):
        d = filedialog.askdirectory(title="Carpeta de salida")
        if d:
            self.outdir_var.set(d)
            self.last_out_folder = Path(d)

    def _start(self):
        if self.worker and self.worker.is_alive():
            return
        sel = self._selected_paths()
        targets = sel if sel else list(self.files)
        if not targets:
            messagebox.showwarning("Sin archivos", "Agrega o selecciona videos para comprimir.")
            return
        # Vaciar la lista de comparacion al iniciar una nueva compresion
        self.results.clear()
        if self.results_list is not None:
            self.results_list.delete(0, tk.END)
        save_results(self.results)
        self.cfg = self._collect_config()
        self._save_settings()

        fq: queue.Queue = queue.Queue()
        for p in targets:
            fq.put({"path": p})

        self.worker = CompressionWorker(fq, self.cfg, self.cfg.get("mode", "reencode"), self.ui_queue)
        self.worker.start()
        self.start_btn.config(state="disabled")
        self.cancel_btn.config(state="normal")
        self.progress["value"] = 0
        self.progress_total["value"] = 0
        self.done_count = 0
        self.err_count = 0
        self.cancel_count = 0
        self.total_files = fq.qsize()
        self.count_lbl.config(text=f"Archivos: 0/{self.total_files}")
        self._set_status(f"Comprimiendo 0 de {self.total_files}...")

    def _cancel(self):
        if self.worker:
            self.worker.cancel()
            self._set_status("Cancelando...")

    def _on_close(self):
        if self.worker and self.worker.is_alive():
            if not messagebox.askyesno("Salir", "Hay una compresion en curso. ¿Cancelar y salir?"):
                return
            self.worker.cancel()
            # Esperar a que el hilo termine (ffmpeg ya fue terminado por cancel())
            self.worker.join(timeout=5)
        self._save_settings()
        self.destroy()

    # ---------- polling UI ----------
    def _poll_ui_queue(self):
        try:
            while True:
                kind, payload = self.ui_queue.get_nowait()
                try:
                    self._handle_ui_event(kind, payload)
                except Exception as e:
                    log_error(f"Error en evento UI '{kind}': {e}")
        except queue.Empty:
            pass
        except Exception as e:
            log_error(f"Error en _poll_ui_queue: {e}")
        self.after(100, self._poll_ui_queue)

    def _handle_ui_event(self, kind, payload):
        if kind == "start":
            name = Path(payload).name
            self.current_lbl.config(text=name)
            self._set_status(f"Procesando: {name}")
            self.progress["value"] = 0
            self._update_total_progress(0)
        elif kind == "progress":
            src, pct = payload
            self.progress["value"] = pct
            self._update_total_progress(pct)
            self._set_status(f"{Path(src).name}: {pct}%")
        elif kind == "done":
            src, dst, codec_info = payload
            codec_str = f"{codec_info[0]}+{codec_info[1]}" if codec_info else "?"
            self.last_out_folder = dst.parent
            self.converted[src] = dst
            self.done_count += 1
            self.count_lbl.config(text=f"Archivos: {self.done_count}/{self.total_files}")
            self._update_total_progress(0)
            try:
                mb_in = src.stat().st_size / 1e6
                mb_out = dst.stat().st_size / 1e6
                self.results.append([src.name, mb_in, mb_out, codec_str])
                self._add_result_row(src.name, mb_in, mb_out, codec_str)
                save_results(self.results)
            except Exception:
                pass
            mb_in = src.stat().st_size / 1e6
            mb_out = dst.stat().st_size / 1e6
            ratio = (1 - mb_out / mb_in) * 100 if mb_in else 0
            self._set_status(
                f"OK {Path(src).name} -> {dst.name} "
                f"({mb_in:.1f} MB -> {mb_out:.1f} MB, -{ratio:.0f}%)"
            )
            # Procesado con exito: quitarlo de la lista de entrada
            self._remove_from_list(src)
            self._update_del_btn()
        elif kind == "error":
            src, err = payload
            self.err_count += 1
            self._set_status(f"ERROR {Path(src).name}: {err}")
            log_error(f"{src}: {err}")
        elif kind == "status":
            src, msg = payload
            self._set_status(f"{Path(src).name}: {msg}")
        elif kind == "cancelled":
            self.cancel_count += 1
            self._set_status(f"Cancelado: {Path(payload).name}")
        elif kind == "cancelled_all":
            self._set_status("Cola cancelada")
        elif kind == "media_info":
            p, v, a, dur, dims = payload
            self._probing.discard(p)
            self.media_info[p] = (v, a, dur, dims)
            iid = str(p)
            if self.tree.exists(iid):
                self.tree.set(iid, "vcodec", v)
                self.tree.set(iid, "acodec", a)
                self.tree.set(iid, "dims", self._fmt_dims(dims))
                self.tree.set(iid, "duration", fmt_duration(dur))
        elif kind == "finished":
            self.current_lbl.config(text="-")
            if self.done_count == self.total_files:
                self.progress_total["value"] = 100
                self._total_pct = 100.0
            self._set_status("Finalizado")
            self.start_btn.config(state="normal")
            self.cancel_btn.config(state="disabled")
            # Los originales convertidos se borran con el boton "Borrar los ya convertidos"
            self._update_del_btn()
            self._show_final_summary()
        elif kind == "recycle":
            deleted, remaining, err = payload
            # Los convertidos OK ya salieron de la lista de entrada; solo limpiamos el mapeo
            for s in deleted:
                self.converted.pop(s, None)
            self._update_del_btn()
            if remaining:
                msg = f"{len(deleted)} enviado(s) a la papelera; {len(remaining)} NO se eliminaron."
                if err:
                    msg += f"\n\nDetalle: {err[:300]}"
                self._set_status("Paperera: algunos archivos no se eliminaron")
                messagebox.showwarning("Eliminar originales", msg)
            elif err:
                self._set_status("Error al enviar a la papelera")
                messagebox.showerror("Eliminar originales",
                                     f"Error al enviar a la papelera:\n{err[:300]}")
            else:
                self._set_status(f"{len(deleted)} original(es) enviado(s) a la papelera")
                log_info(f"Originales a papelera: {len(deleted)} archivo(s)")

    def _show_final_summary(self):
        """Mensaje informativo al terminar la cola completa."""
        total = self.total_files
        ok = self.done_count
        errs = self.err_count
        canc = self.cancel_count
        mb_in = sum(r[1] for r in self.results)
        mb_out = sum(r[2] for r in self.results)
        ahorro = (1 - mb_out / mb_in) * 100 if mb_in else 0

        lines = ["Proceso finalizado.", ""]
        lines.append(f"Convertidos: {ok} de {total}")
        if errs:
            lines.append(f"Errores: {errs}")
        if canc:
            lines.append(f"Cancelados: {canc}")
        if self.results:
            lines.append("")
            lines.append(f"Tamaño: {mb_in:,.1f} MB -> {mb_out:,.1f} MB "
                         f"({'ahorro' if ahorro >= 0 else 'aumento'} {abs(ahorro):.0f}%)")
            lines.append("La comparacion detallada esta en 'Ver resultados'.")

        if errs:
            messagebox.showwarning("Proceso finalizado", "\n".join(lines))
        else:
            messagebox.showinfo("Proceso finalizado", "\n".join(lines))


def main():
    import sys

    # AppUserModelID propio: sin el, Windows agrupa la ventana bajo "python"
    # y muestra el icono generico en la taskbar en vez del de la app.
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "Gerardo.Castro.Mtz.CompresorVideo"
        )
    except Exception:
        pass

    _APP_STATE = {"fatal": False}

    def _excepthook(exc_type, exc, tb):
        _APP_STATE["fatal"] = True
        logging.error("CRASH no controlado", exc_info=(exc_type, exc, tb))
    sys.excepthook = _excepthook

    import atexit as _atexit_app

    def _log_shutdown():
        modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
        log_info(f"Aplicacion cerrada: {modo}")

    _atexit_app.register(_log_shutdown)

    # La lista de comparacion siempre empieza vacia en cada apertura
    try:
        RESULTS_FILE.write_text("[]", encoding="utf-8")
    except Exception:
        pass

    # Buscar ffmpeg/ffprobe en PATH o en <app>/ffmpeg/bin
    global FFMPEG, FFPROBE
    FFMPEG = _find_tool("ffmpeg")
    FFPROBE = _find_tool("ffprobe")
    if not FFMPEG or not FFPROBE:
        messagebox.showerror(
            "ffmpeg no encontrado",
            "ffmpeg/ffprobe no estan en el PATH.\n"
            "Instala ffmpeg (https://ffmpeg.org/download.html) o agregalo al PATH.",
        )
        return

    try:
        app = App()
        app.mainloop()
    except Exception as e:
        log_error(f"Fallo al iniciar la app: {e}")
        raise


if __name__ == "__main__":
    main()
