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

APP_TITLE = "YouTube Downloader"
DEFAULT_OUTPUT = os.path.join(os.getcwd(), "downloads")
APP_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")
LOG_PATH = os.path.join(APP_DIR, "download_log.txt")
ARCHIVE_NAME = "download_archive.txt"
PROGRESS_RE = re.compile(r"\[download\]\s+\d+(?:\.\d+)?%")

logging.basicConfig(
    filename=os.path.join(APP_DIR, "youtube-downloader.log"),
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logging.info("Aplicacion iniciada")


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


class DownloaderGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("640x520")
        self.minsize(560, 460)

        self.msg_queue = queue.Queue()
        self.ydl = None
        self.log_file = None
        self._loading_settings = False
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
            values=["Best", "2160p", "1440p", "1080p", "720p", "480p", "360p", "Audio only (MP3)"],
            state="readonly",
            width=18,
        )
        self.quality_box.pack(side="left", padx=6)

        self.playlist_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row1, text="Download playlist", variable=self.playlist_var).pack(side="left", padx=10)

        self.keep_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row1, text="Keep video+audio separate", variable=self.keep_var).pack(side="left")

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
        ttk.Button(btn_row, text="Clear Log", command=self._clear_log).pack(side="left", padx=8)
        ttk.Button(btn_row, text="Open Output Folder", command=self._open_output).pack(side="right")

        self.quality_var.trace_add("write", lambda *args: self._save_settings())
        self.playlist_var.trace_add("write", lambda *args: self._save_settings())
        self.keep_var.trace_add("write", lambda *args: self._save_settings())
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
            if quality in self.quality_box.cget("values"):
                self.quality_var.set(quality)
            else:
                self.quality_var.set("Best")
            self.playlist_var.set(bool(data.get("playlist", False)))
            self.keep_var.set(bool(data.get("keepSeparate", False)))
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
                "keepSeparate": self.keep_var.get(),
            }
            with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _on_close(self):
        self._save_settings()
        self._close_log_file()
        self.destroy()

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
                elif kind == "done":
                    self._on_finished(payload)
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    # ---------- Download ----------

    def _quality_to_format(self):
        q = self.quality_var.get()
        if q == "Audio only (MP3)":
            return "bestaudio/best", [
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}
            ]
        if q == "Best":
            fmt = "bestvideo*+bestaudio/best"
        else:
            height = q.replace("p", "")
            fmt = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
        post = [] if self.keep_var.get() else [
            {"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}
        ]
        return fmt, post

    def _build_opts(self, urls):
        fmt, postprocessors = self._quality_to_format()
        output = self.output_var.get().strip() or DEFAULT_OUTPUT
        opts = {
            "format": fmt,
            "outtmpl": os.path.join(output, "%(title)s [%(id)s].%(ext)s"),
            "noplaylist": not self.playlist_var.get(),
            "restrictfilenames": True,
            "ignoreerrors": "only_download",
            "download_archive": os.path.join(output, ARCHIVE_NAME),
            "postprocessors": postprocessors,
            "progress_hooks": [self._progress_hook],
            "logger": _QueueLogger(self.msg_queue),
        }
        if shutil.which("node"):
            opts["js_runtimes"] = {"node": {}}
            opts["remote_components"] = {"ejs:github"}
        return opts

    def _progress_hook(self, d):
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

        self.download_btn.configure(state="disabled")
        self.progress["value"] = 0
        self._clear_log()
        self._open_log_file()
        threading.Thread(target=self._download_worker, args=(urls,), daemon=True).start()

    def _download_worker(self, urls):
        try:
            opts = self._build_opts(urls)
            with yt_dlp.YoutubeDL(opts) as ydl:
                self.ydl = ydl
                ydl.download(urls)
            self.msg_queue.put(("done", True))
        except Exception as e:  # noqa: BLE001 - surface any yt-dlp error to the user
            self.msg_queue.put(("log", f"ERROR: {e}"))
            self.msg_queue.put(("done", False))

    def _on_finished(self, success):
        self.download_btn.configure(state="normal")
        self._set_status("Done" if success else "Failed")
        if not success:
            messagebox.showerror("Download failed", "See the log for details.")


if __name__ == "__main__":
    try:
        app = DownloaderGUI()
        app.mainloop()
    except Exception:
        logging.error("Error fatal en la aplicacion", exc_info=True)
        raise
