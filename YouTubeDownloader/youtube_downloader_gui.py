"""GUI for the YouTube Downloader - tkinter frontend for yt-dlp."""

import json
import logging
import os
import queue
import re
import shutil
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import yt_dlp

# curl_cffi permite impersonar el TLS de Chrome (evita HTTP 429 en subtitulos).
# Si no esta instalado, yt-dlp funciona igual pero sin impersonacion.
try:
    from yt_dlp.networking.impersonate import ImpersonateTarget

    _IMPERSONATE = ImpersonateTarget.from_str("chrome")
except Exception:
    _IMPERSONATE = None

try:
    from tkinterdnd2 import DND_FILES, DND_TEXT, TkinterDnD

    _BaseTk = TkinterDnD.Tk
except Exception:  # tkinterdnd2 es opcional: sin el no hay drag and drop
    _BaseTk = tk.Tk

APP_TITLE = "YouTube Downloader"
DEFAULT_OUTPUT = os.path.join(os.getcwd(), "downloads")
# Carpeta de la app: el launcher pasa la del .exe en APP_DIR; si se ejecuta como
# .py directamente, se usa la carpeta del script.
APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")
LOG_PATH = os.path.join(APP_DIR, "download_log.txt")
PROGRESS_RE = re.compile(r"\[download\]\s+\d+(?:\.\d+)?%")

logging.basicConfig(
    filename=os.path.join(APP_DIR, "youtube-downloader.log"),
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

class _QueueLogger:
    def __init__(self, msg_queue):
        self.msg_queue = msg_queue

    def _emit(self, msg):
        for line in str(msg).splitlines():
            line = line.strip()
            if not line or PROGRESS_RE.search(line):
                continue
            self.msg_queue.put(("log", line))

    def debug(self, msg):
        self._emit(msg)

    def warning(self, msg):
        self._emit(msg)

    def error(self, msg):
        self._emit(msg)


class _YoutubeDL(yt_dlp.YoutubeDL):
    """YoutubeDL que avisa y no sobrescribe: si el archivo destino ya existe se
    pide confirmacion y, si se acepta, se guarda con un sufijo (1), (2), ..."""

    def __init__(self, params=None, on_duplicate=None, **kwargs):
        super().__init__(params, **kwargs)
        self._unique_paths = {}
        self._on_duplicate = on_duplicate
        self._duplicate_checked = False

    def prepare_filename(self, info_dict, dir_type="", **kwargs):
        filename = super().prepare_filename(info_dict, dir_type, **kwargs)
        if not filename or filename == "-":
            return filename
        if filename in self._unique_paths:
            return self._unique_paths[filename]
        unique = filename
        if os.path.exists(filename):
            if self._on_duplicate and not self._duplicate_checked:
                self._duplicate_checked = True
                self._on_duplicate(filename)  # puede lanzar DownloadCancelled
            unique = self._add_counter(filename)
        self._unique_paths[filename] = unique
        return unique

    @staticmethod
    def _add_counter(path):
        if not os.path.exists(path):
            return path
        stem, ext = os.path.splitext(path)
        counter = 1
        while os.path.exists(f"{stem} ({counter}){ext}"):
            counter += 1
        return f"{stem} ({counter}){ext}"


class DownloaderGUI(_BaseTk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("640x520")
        self.minsize(560, 460)

        self.msg_queue = queue.Queue()
        self.ydl = None
        self.log_file = None
        self._loading_settings = False
        self._cancel_requested = False
        self._dup_event = threading.Event()
        self._dup_answer = True
        self._build_ui()
        self._load_settings()
        self._open_log_file()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self._poll_queue)

    # ---------- UI ----------

    def _build_ui(self):
        pad = {"padx": 10, "pady": 6}

        # URL input
        tk.Label(self, text="YouTube URL(s):", font=("Segoe UI", 10, "bold")).pack(anchor="w", **pad)
        self.url_text = tk.Text(self, height=3, wrap="word")
        self.url_text.pack(fill="x", **pad)
        self._add_context_menu(self.url_text)
        if hasattr(self.url_text, "drop_target_register"):
            self.url_text.drop_target_register(DND_FILES, DND_TEXT)
            self.url_text.dnd_bind("<<Drop>>", self._on_drop)

        # Options frame
        opt = ttk.LabelFrame(self, text="Options")
        opt.pack(fill="x", **pad)

        row1 = ttk.Frame(opt)
        row1.pack(fill="x", padx=8, pady=6)

        ttk.Label(row1, text="Quality:").pack(side="left")
        self.quality_var = tk.StringVar(value="Best")
        self.quality_box = ttk.Combobox(
            row1,
            textvariable=self.quality_var,
            values=[
                "Best",
                "webm (1080p)",
                "webm (720p)",
                "1080p",
                "720p",
                "480p",
                "360p",
                "Audio only (MP3)",
                "Audio only (AAC)",
            ],
            state="readonly",
            width=18,
        )
        self.quality_box.pack(side="left", padx=6)

        self.playlist_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row1, text="Playlist", variable=self.playlist_var).pack(side="left", padx=10)

        self.subs_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row1, text="Download subtitles", variable=self.subs_var).pack(side="left")

        ttk.Label(row1, text="  Languages:").pack(side="left", padx=(10, 2))
        self.subs_langs_var = tk.StringVar(value="en,es")
        subs_entry = ttk.Entry(row1, textvariable=self.subs_langs_var, width=14)
        subs_entry.pack(side="left")
        subs_entry.bind("<FocusOut>", lambda e: self._save_settings())
        subs_tip = tk.Label(row1, text="(en,es o 'all')", foreground="gray")
        subs_tip.pack(side="left", padx=4)

        # Output folder
        out_row = ttk.Frame(opt)
        out_row.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Label(out_row, text="Save to:").pack(side="left")
        self.output_var = tk.StringVar(value=DEFAULT_OUTPUT)
        ttk.Entry(out_row, textvariable=self.output_var).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(out_row, text="Browse...", command=self._browse_output).pack(side="left")

        # Progress
        prog_frame = ttk.Frame(self)
        prog_frame.pack(fill="x", **pad)
        self.progress = ttk.Progressbar(prog_frame, mode="determinate")
        self.progress.pack(side="left", fill="x", expand=True)
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(prog_frame, textvariable=self.status_var, width=30).pack(side="left", padx=8)

        # Log
        self.log = tk.Text(self, height=10, state="disabled", wrap="word", bg="#1e1e1e", fg="#d4d4d4")
        self.log.pack(fill="both", expand=True, **pad)

        # Buttons
        btn_row = ttk.Frame(self)
        btn_row.pack(fill="x", **pad)
        self.download_btn = ttk.Button(btn_row, text="Download", command=self._start_download)
        self.download_btn.pack(side="left")
        self.cancel_btn = ttk.Button(btn_row, text="Cancel", command=self._cancel_download, state="disabled")
        self.cancel_btn.pack(side="left", padx=8)
        ttk.Button(btn_row, text="Clear Log", command=self._clear_log).pack(side="left", padx=8)
        ttk.Button(btn_row, text="Open Output Folder", command=self._open_output).pack(side="right")

        self.quality_var.trace_add("write", lambda *args: self._save_settings())
        self.playlist_var.trace_add("write", lambda *args: self._save_settings())
        self.subs_var.trace_add("write", lambda *args: self._save_settings())
        self.subs_langs_var.trace_add("write", lambda *args: self._save_settings())
        self.output_var.trace_add("write", lambda *args: self._save_settings())
        self.url_text.bind("<FocusOut>", lambda event: self._save_settings())

    # ---------- Helpers ----------

    def _load_settings(self):
        self._loading_settings = True
        try:
            if not os.path.exists(SETTINGS_PATH):
                return
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            urls = data.get("urls")
            if isinstance(urls, list):
                clean = [str(u).strip() for u in urls if str(u).strip()]
                self.url_text.delete("1.0", "end")
                self.url_text.insert("1.0", "\n".join(clean))
            output_dir = data.get("outputDir")
            if output_dir:
                self.output_var.set(str(output_dir))
            quality = data.get("quality")
            if quality == "Original (webm)":
                quality = "webm (720p)"  # nombre antiguo del formato webm
            if quality in self.quality_box.cget("values"):
                self.quality_var.set(quality)
            else:
                self.quality_var.set("Best")
            self.playlist_var.set(bool(data.get("playlist", False)))
            self.subs_var.set(bool(data.get("subtitles", False)))
            langs = data.get("subtitleLangs")
            if langs:
                self.subs_langs_var.set(str(langs))
        except Exception:
            pass
        finally:
            self._loading_settings = False

    def _save_settings(self):
        if self._loading_settings:
            return
        try:
            urls = [u.strip() for u in self.url_text.get("1.0", "end").splitlines() if u.strip()]
            data = {
                "urls": urls,
                "outputDir": self.output_var.get().strip() or DEFAULT_OUTPUT,
                "quality": self.quality_var.get(),
                "playlist": self.playlist_var.get(),
                "subtitles": self.subs_var.get(),
                "subtitleLangs": self.subs_langs_var.get().strip(),
            }
            with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _on_close(self):
        self._save_settings()
        self._close_log_file()
        self.destroy()

    def _add_context_menu(self, widget):
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Cut", command=lambda: widget.event_generate("<<Cut>>"))
        menu.add_command(label="Copy", command=lambda: widget.event_generate("<<Copy>>"))
        menu.add_command(label="Paste", command=lambda: widget.event_generate("<<Paste>>"))
        menu.add_separator()
        menu.add_command(label="Select all", command=lambda: self._select_all(widget))

        def show(event):
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()

        widget.bind("<Button-3>", show)

    def _select_all(self, widget):
        widget.tag_add("sel", "1.0", "end-1c")
        widget.mark_set("insert", "end-1c")
        widget.focus_set()

    def _on_drop(self, event):
        data = str(event.data).strip()
        if data.startswith("{"):
            items = re.findall(r"\{([^{}]+)\}", data) or [data.strip("{}")]
        else:
            items = data.split()
        urls = []
        for item in items:
            item = item.strip()
            if not item:
                continue
            if os.path.isfile(item) and item.lower().endswith(".txt"):
                try:
                    with open(item, "r", encoding="utf-8") as fh:
                        urls.extend(line.strip() for line in fh if line.strip())
                except OSError:
                    pass
            else:
                urls.append(item)
        if not urls:
            return
        text = "\n".join(urls)
        if self.url_text.get("1.0", "end-1c").strip():
            self.url_text.insert("end-1c", "\n" + text)
        else:
            self.url_text.delete("1.0", "end")
            self.url_text.insert("1.0", text)
        self._save_settings()

    def _browse_output(self):
        path = filedialog.askdirectory(initialdir=self.output_var.get() or os.getcwd())
        if path:
            self.output_var.set(path)

    def _open_output(self):
        path = self.output_var.get()
        os.makedirs(path, exist_ok=True)
        os.startfile(path)  # Windows

    def _clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _open_log_file(self):
        self._close_log_file()
        try:
            self.log_file = open(LOG_PATH, "w", encoding="utf-8", buffering=1)
            self.log_file.write("YouTube Downloader log - " + time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
            self._log("Log file: " + LOG_PATH)
        except Exception:
            self.log_file = None

    def _close_log_file(self):
        if self.log_file is not None:
            try:
                self.log_file.close()
            except Exception:
                pass
            self.log_file = None

    def _write_log_file(self, msg):
        if self.log_file is None:
            return
        try:
            self.log_file.write(msg + "\n")
        except Exception:
            pass

    def _log(self, msg):
        self.log.configure(state="normal")
        self.log.insert("end", msg + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")
        self._write_log_file(msg)

    def _set_status(self, text):
        self.status_var.set(text)

    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.msg_queue.get_nowait()
                if kind == "log":
                    self._log(payload)
                elif kind == "status":
                    self._set_status(payload)
                elif kind == "progress":
                    self.progress["value"] = payload
                elif kind == "duplicate":
                    self._set_status("File already exists...")
                    self._dup_answer = messagebox.askyesno(
                        "File already exists",
                        f"'{os.path.basename(payload)}' already exists in the output folder.\n\n"
                        "Download it again? It will be saved with a (1), (2), ... suffix.",
                    )
                    self._dup_event.set()
                elif kind == "done":
                    self._on_finished(payload)
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    # ---------- Download ----------

    def _quality_to_format(self):
        q = self.quality_var.get()
        if q in ("Audio only (MP3)", "Audio only (AAC)"):
            codec = "mp3" if q.endswith("(MP3)") else "aac"
            fmt = "bestaudio/best"
            post = [{"key": "FFmpegExtractAudio", "preferredcodec": codec, "preferredquality": "192"}]
        elif q in ("webm (720p)", "webm (1080p)"):
            # Streams webm originales de YouTube (VP9/Opus). Solo se unen en un
            # .webm (mux), sin recodificar ni cambiar de contenedor.
            height = q.split("(")[1].rstrip(")").rstrip("p")
            fmt = (
                f"bestvideo[ext=webm][height<={height}]+bestaudio[ext=webm]"
                f"/bestvideo[ext=webm]+bestaudio[ext=webm]/best"
            )
            post = []
        elif q == "Best":
            fmt = "bestvideo*+bestaudio/best"
            post = [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}]
        else:
            height = q.replace("p", "")
            fmt = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
            post = [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}]
        return fmt, post

    def _build_opts(self, urls):
        q = self.quality_var.get()
        fmt, postprocessors = self._quality_to_format()
        output = self.output_var.get().strip() or DEFAULT_OUTPUT
        opts = {
            "format": fmt,
            "outtmpl": os.path.join(output, "%(title)s [%(id)s].%(ext)s"),
            "noplaylist": not self.playlist_var.get(),
            "restrictfilenames": True,
            "ignoreerrors": "only_download",
        }
        if self.subs_var.get() and not q.startswith("Audio only"):
            # Idiomas: lista separada por comas, o "all" para todos.
            # Pedir TODOS los subs (~170 archivos) provoca HTTP 429; por eso
            # el valor por defecto son solo en,es y se espacia cada peticion.
            langs_raw = self.subs_langs_var.get().strip()
            if langs_raw.lower() == "all":
                langs = ["all"]
            else:
                langs = [l.strip() for l in re.split(r"[,;\s]+", langs_raw) if l.strip()] or ["en"]
            # webm solo admite subtitulos WebVTT incrustados; mp4/mkv aceptan srt
            sub_format = "vtt/best" if q.startswith("webm") else "srt/best"
            opts.update(
                {
                    "writesubtitles": True,
                    "writeautomaticsub": True,
                    "subtitleslangs": langs,
                    "subtitlesformat": sub_format,
                    "sleep_interval_subtitles": 2.0,
                }
            )
            if langs != ["all"] and len(langs) > 3:
                self.msg_queue.put(("log", f"Aviso: {len(langs)} idiomas de subtitulos; puede tardar y YouTube puede limitar (429)."))
            postprocessors.append({"key": "FFmpegEmbedSubtitle"})
        opts["postprocessors"] = postprocessors
        opts["progress_hooks"] = [self._progress_hook]
        opts["logger"] = _QueueLogger(self.msg_queue)
        if shutil.which("node"):
            opts["js_runtimes"] = {"node": {}}
            opts["remote_components"] = {"ejs:github"}
        if _IMPERSONATE is not None:
            opts["impersonate"] = _IMPERSONATE
        return opts

    def _progress_hook(self, d):
        if self._cancel_requested:
            raise yt_dlp.utils.DownloadCancelled("Descarga cancelada por el usuario")
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes", 0)
            if total:
                pct = done / total * 100
                self.msg_queue.put(("progress", pct))
            self.msg_queue.put(("status", f"Downloading: {os.path.basename(d.get('filename', ''))[:28]}"))
        elif d["status"] == "finished":
            self.msg_queue.put(("progress", 100))
            self.msg_queue.put(("status", "Processing..."))

    def _start_download(self):
        urls = [u.strip() for u in self.url_text.get("1.0", "end").splitlines() if u.strip()]
        if not urls:
            messagebox.showwarning("No URL", "Please enter at least one YouTube URL.")
            return

        output = self.output_var.get().strip() or DEFAULT_OUTPUT
        os.makedirs(output, exist_ok=True)
        self._save_settings()

        self._cancel_requested = False
        self._dup_answer = True
        self._dup_event.clear()
        self.download_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.progress["value"] = 0
        self._clear_log()
        self._open_log_file()
        threading.Thread(target=self._download_worker, args=(urls,), daemon=True).start()

    def _cancel_download(self):
        self._cancel_requested = True
        self.cancel_btn.configure(state="disabled")
        self._set_status("Cancelling...")

    def _download_worker(self, urls):
        try:
            opts = self._build_opts(urls)
            with _YoutubeDL(opts, on_duplicate=self._confirm_duplicate) as ydl:
                self.ydl = ydl
                ydl.download(urls)
            self.msg_queue.put(("done", "cancelled" if self._cancel_requested else True))
        except yt_dlp.utils.DownloadCancelled:
            self.msg_queue.put(("log", "Descarga cancelada por el usuario."))
            self.msg_queue.put(("done", "cancelled"))
        except Exception as e:  # noqa: BLE001 - surface any yt-dlp error to the user
            self.msg_queue.put(("log", f"ERROR: {e}"))
            self.msg_queue.put(("done", False))

    def _confirm_duplicate(self, path):
        # Se ejecuta en el hilo de descarga: pregunta al usuario en el hilo de la UI
        # y espera su respuesta antes de continuar.
        self._dup_event.clear()
        self.msg_queue.put(("duplicate", path))
        self._dup_event.wait()
        if not self._dup_answer:
            raise yt_dlp.utils.DownloadCancelled("El usuario rechazo descargar de nuevo un archivo existente")

    def _on_finished(self, result):
        self.download_btn.configure(state="normal")
        self.cancel_btn.configure(state="disabled")
        if result == "cancelled":
            self._set_status("Cancelled")
        elif result:
            self._set_status("Done")
        else:
            self._set_status("Failed")
            messagebox.showerror("Download failed", "See the log for details.")


if __name__ == "__main__":
    try:
        app = DownloaderGUI()
        app.mainloop()
    except Exception:
        logging.error("Error fatal en la aplicacion", exc_info=True)
        raise
