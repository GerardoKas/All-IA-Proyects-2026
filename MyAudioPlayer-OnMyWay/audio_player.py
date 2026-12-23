import logging
import os
import re
import json
import time
import webbrowser
import urllib.request
import urllib.parse
import subprocess
import platform
import threading
import queue
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from datetime import datetime
from tkinterdnd2 import DND_FILES, Tk as TkinterDnD_Tk

APP_DIR = os.environ.get("APP_DIR") or os.environ.get("MYAUDIOPLAYER_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "audio_player.log"),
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

try:
    import pygame
    PYGAME_AVAILABLE = True
except Exception:
    PYGAME_AVAILABLE = False

try:
    from mutagen import File as MutagenFile
    MUTAGEN_AVAILABLE = True
except Exception:
    MUTAGEN_AVAILABLE = False

AUDIO_EXTS = (".mp3", ".wav", ".ogg", ".flac", ".m4a")
HOME = os.path.expanduser("~")


def _config_dir():
    """Carpeta donde guardar la configuración: la del .exe (vía launcher),
    la del script, o ~ como último recurso."""
    env_dir = os.environ.get("MYAUDIOPLAYER_DIR")
    if env_dir:
        return env_dir
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except Exception:
        return HOME


CONFIG_DIR = _config_dir()


def _icon_file():
    """Ruta del .ico: el temporal que genera el launcher, o icono_videor.ico junto al programa."""
    env_icon = os.environ.get("MYAUDIOPLAYER_ICON")
    if env_icon and os.path.exists(env_icon):
        return env_icon
    for base in (CONFIG_DIR, HOME):
        path = os.path.join(base, "icono_videor.ico")
        if os.path.exists(path):
            return path
    return None

BG = "#111"
PANEL = "#171717"
FG = "#f5f5f5"
MUTED = "#9ea3ad"
ACCENT = "#4a9eff"


def json_load(path, default):
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return default


def json_save(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def http_get(url, timeout=10):
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def strip_html(html):
    return re.sub(r"<[^>]+>", "", html).replace("\\n", "\n").strip()


def format_duration(seconds):
    seconds = int(seconds)
    if seconds <= 0:
        return "0:00"
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def parse_duration(text):
    """Convierte 'mm:ss' o 'hh:mm:ss' a segundos."""
    try:
        parts = [int(p) for p in text.split(":")]
        if len(parts) == 2:
            return parts[0] * 60 + parts[1]
        if len(parts) == 3:
            return parts[0] * 3600 + parts[1] * 60 + parts[2]
    except Exception:
        pass
    return 0


class DarkAudioPlayer(TkinterDnD_Tk):
    def __init__(self):
        super().__init__()
        self.title("Reproductor de Audio - Dark Mode")
        self.geometry("610x420")
        self.resizable(True, True)
        self.minsize(400, 300)
        self.configure(bg=BG)
        self._apply_icon(self)

        global PYGAME_AVAILABLE
        if PYGAME_AVAILABLE:
            try:
                pygame.mixer.init()
            except Exception:
                PYGAME_AVAILABLE = False

        # Archivos de configuración
        self.config_file = os.path.join(CONFIG_DIR, ".audio_player_playlist.json")
        self.lyrics_cache_file = os.path.join(CONFIG_DIR, ".audio_player_lyrics_cache.json")
        self.metadata_cache_file = os.path.join(CONFIG_DIR, ".audio_player_metadata_cache.json")
        self.geometry_file = os.path.join(CONFIG_DIR, ".audio_player_geometry.json")
        self.details_order_file = os.path.join(CONFIG_DIR, ".audio_player_details_order.json")
        self._migrate_config_files()

        self.playlist = []
        self.current_index = None
        self.is_paused = False
        self.manual_stop = False
        self.volume = 0.8
        self.paused_position = None
        self.paused_track_index = None
        self._was_busy = False
        self._highlighted_index = None

        self.lyrics_cache = json_load(self.lyrics_cache_file, {})
        self.metadata_cache = json_load(self.metadata_cache_file, {})
        self.window_geometry = json_load(self.geometry_file, {})
        if "main" in self.window_geometry:
            self.geometry(self.window_geometry["main"])

        self._load_playlist()
        self._build_ui()
        self._update_progress_loop()

        self.protocol("WM_DELETE_WINDOW", self._on_closing)
        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<Drop>>", self._on_file_drop)

    # ------------------------------------------------------------------
    # Utilidades generales
    # ------------------------------------------------------------------

    def _btn(self, parent, text, command, bg="#232323", **kw):
        kw.setdefault("padx", 10)
        kw.setdefault("pady", 4)
        return tk.Button(
            parent, text=text, command=command, bg=bg, fg="#fff",
            activebackground="#333", activeforeground="#fff", bd=0,
            font=("Segoe UI", 10, "bold"), **kw,
        )

    def _select_index(self, index):
        self.playlist_box.selection_clear(0, "end")
        self.playlist_box.selection_set(index)
        self.playlist_box.activate(index)
        self.playlist_box.see(index)

    def _set_status(self, text, color=MUTED):
        self.status_label.config(text=text, fg=color)

    def _refresh_listbox(self):
        """Reconstruye el Listbox desde self.playlist y resalta la actual."""
        self.playlist = [p for p in self.playlist if os.path.exists(p)]
        if self.current_index is not None and self.current_index >= len(self.playlist):
            self.current_index = len(self.playlist) - 1 if self.playlist else None
        self.playlist_box.delete(0, "end")
        for path in self.playlist:
            self.playlist_box.insert("end", os.path.basename(path))
        if self.current_index is not None:
            self._select_index(self.current_index)
        self._highlight_current_song()
        self.update_status()

    def _open_toplevel(self, name, title, geometry):
        """Devuelve la ventana secundaria ya abierta o crea una nueva."""
        for widget in self.winfo_children():
            if isinstance(widget, tk.Toplevel) and getattr(widget, "_geometry_name", None) == name and widget.winfo_exists():
                widget.lift()
                widget.focus_force()
                return None
        win = tk.Toplevel(self)
        win.title(title)
        win.geometry(geometry)
        win.configure(bg=BG)
        win.resizable(True, True)
        win._geometry_name = name
        saved = self.window_geometry.get(name)
        if saved:
            win.geometry(saved)
        win.protocol("WM_DELETE_WINDOW", lambda: self._close_toplevel(win, name))
        self._apply_icon(win)
        return win

    @staticmethod
    def _apply_icon(win):
        path = _icon_file()
        if path:
            try:
                win.iconbitmap(path)
            except Exception:
                pass

    def _close_toplevel(self, win, name):
        self.window_geometry[name] = win.geometry()
        json_save(self.geometry_file, self.window_geometry)
        win.destroy()

    # ------------------------------------------------------------------
    # Interfaz principal
    # ------------------------------------------------------------------

    def _build_ui(self):
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=16, pady=(14, 8))
        tk.Label(top, text="Audio Player", bg=BG, fg=FG, font=("Segoe UI", 18, "bold")).pack(side="left")

        for text, cmd, color, padx in [
            ("Cargar", self.load_files, "#222", 0),
            ("Vaciar", self.clear_playlist, "#8b0000", 8),
            ("Cargar Lista", self.load_playlist_from_file, "#008080", 8),
            ("Guardar Lista", self.save_playlist_to_file, "#0066cc", 8),
            ("Videos", self.open_youtube_window, "#e74c3c", 8),
            ("Letras", self.open_lyrics_window, "#9b59b6", 8),
            ("Detalles", self.open_playlist_details, "#222", 8),
        ]:
            self._btn(top, text, cmd, bg=color, padx=padx).pack(side="right")

        self.status_label = tk.Label(self, bg=BG, fg=MUTED, font=("Segoe UI", 10))
        self.status_label.pack(fill="x", padx=16, pady=(0, 10))

        list_frame = tk.Frame(self, bg=BG)
        list_frame.pack(fill="both", expand=True, padx=16)
        scrollbar = tk.Scrollbar(list_frame, bg=BG, troughcolor=BG, activebackground="#555")
        scrollbar.pack(side="right", fill="y")

        self.playlist_box = tk.Listbox(
            list_frame, bg=PANEL, fg=FG, selectbackground="#333", selectforeground="#fff",
            bd=0, highlightthickness=0, font=("Segoe UI", 10), activestyle="none",
            yscrollcommand=scrollbar.set, relief="flat", selectmode="extended",
        )
        self.playlist_box.pack(fill="both", expand=True)
        scrollbar.config(command=self.playlist_box.yview)
        self.playlist_box.bind("<Double-Button-1>", self.on_select)
        self.playlist_box.bind("<Button-3>", self._show_context_menu)
        self.playlist_box.bind("<Delete>", lambda e: self.remove_selected_from_main())

        self.context_menu = tk.Menu(self, tearoff=0, bg="#2d2d2d", fg="#fff",
                                    activebackground="#404040", activeforeground="#fff")
        self.context_menu.add_command(label="Eliminar de la lista", command=self.remove_selected_from_main)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Abrir en Explorer", command=lambda: self._open_in_explorer(self._first_selection_index()))
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Seleccionar todo", command=self.select_all)
        self.context_menu.add_command(label="Deseleccionar todo", command=self.deselect_all)

        # Poblar lista guardada
        self._refresh_listbox()

        controls = tk.Frame(self, bg=BG)
        controls.pack(fill="x", padx=16, pady=(8, 8))
        btn_style = {"bg": "#232323", "fg": "#fff", "bd": 0, "font": ("Segoe UI", 12), "padx": 8, "pady": 4}
        tk.Button(controls, text="⏮", command=self.play_previous, **btn_style).pack(side="left", padx=4)
        self.play_pause_button = tk.Button(controls, text="▶️", command=self.toggle_play_pause, **btn_style)
        self.play_pause_button.pack(side="left", padx=4)
        tk.Button(controls, text="⏹", command=self.stop, **btn_style).pack(side="left", padx=4)
        tk.Button(controls, text="⏭", command=self.play_next, **btn_style).pack(side="left", padx=4)

        bottom = tk.Frame(self, bg=BG)
        bottom.pack(fill="x", padx=16, pady=(0, 16))

        progress_frame = tk.Frame(bottom, bg=BG)
        progress_frame.pack(fill="x", pady=(0, 8))
        self.current_time_label = tk.Label(progress_frame, text="0:00", bg=BG, fg="#c2c2c2", font=("Segoe UI", 9), width=6, anchor="w")
        self.current_time_label.pack(side="left")
        self.progress_var = tk.DoubleVar(value=0)
        self.progress = tk.Scale(
            progress_frame, variable=self.progress_var, from_=0, to=100, orient="horizontal",
            showvalue=False, bg="#1a1a1a", fg=ACCENT, troughcolor="#2d2d2d",
            highlightthickness=0, activebackground="#6bb3ff", bd=0, sliderlength=20, width=15, relief="flat",
        )
        self.progress.pack(side="left", fill="x", expand=True, padx=(8, 8))
        self.total_time_label = tk.Label(progress_frame, text="0:00", bg=BG, fg="#c2c2c2", font=("Segoe UI", 9), width=6, anchor="e")
        self.total_time_label.pack(side="right")

        volume_frame = tk.Frame(bottom, bg=BG)
        volume_frame.pack(fill="x")
        tk.Label(volume_frame, text="Volumen", bg=BG, fg="#c2c2c2", font=("Segoe UI", 9)).pack(side="left")
        self.volume_slider = tk.Scale(
            volume_frame, from_=0, to=100, orient="horizontal", bg="#1a1a1a", fg="#00d4aa",
            troughcolor="#2d2d2d", highlightthickness=0, activebackground="#00f5cc",
            bd=0, command=self.change_volume, sliderlength=18, width=12, relief="flat",
        )
        self.volume_slider.set(int(self.volume * 100))
        self.volume_slider.pack(side="right", fill="x", expand=True, padx=(12, 0))

        self.update_status()
        self._update_play_pause_button()

        self.bind("<space>", lambda e: self.toggle_pause())
        self.bind("<Up>", lambda e: self._change_volume_keys(5))
        self.bind("<Down>", lambda e: self._change_volume_keys(-5))
        self.bind("<Prior>", lambda e: self.play_previous())
        self.bind("<Next>", lambda e: self.play_next())

    # ------------------------------------------------------------------
    # Lista de reproducción
    # ------------------------------------------------------------------

    def _clamp_index(self, index):
        if index is None or not self.playlist:
            return None
        return min(index, len(self.playlist) - 1)

    def _add_files(self, paths):
        """Agrega rutas de audio válidas a la playlist sin duplicar."""
        added = 0
        for path in paths:
            if path and os.path.isfile(path) and path.lower().endswith(AUDIO_EXTS) and path not in self.playlist:
                self.playlist.append(path)
                added += 1
        if added:
            self._refresh_listbox()
            self._save_playlist()
            if self.current_index is None:
                self.current_index = 0
                self._select_index(0)
                self.play_selected()
            else:
                self.update_status()
        return added

    def _collect_audio_files(self, paths):
        files = []
        for path in paths:
            if os.path.isfile(path):
                files.append(path)
            elif os.path.isdir(path):
                for root, _, names in os.walk(path):
                    files.extend(os.path.join(root, n) for n in names)
        return files

    @staticmethod
    def _parse_dropped_paths(data):
        """Parsea el texto de tkinterdnd2 (rutas con espacios van entre llaves)."""
        paths = re.findall(r'\{([^}]*)\}|(\S+)', data)
        return [a or b for a, b in paths]

    def _on_file_drop(self, event):
        files = self._collect_audio_files(self._parse_dropped_paths(event.data))
        added = self._add_files(files)
        if added:
            messagebox.showinfo("Éxito", f"Se agregaron {added} archivo(s) de audio a la lista")
        elif files:
            messagebox.showwarning("Sin archivos válidos", "No se encontraron archivos de audio válidos en los elementos soltados")

    def load_files(self):
        paths = filedialog.askopenfilenames(
            title="Seleccionar archivos de audio",
            filetypes=[("Archivos de audio", " ".join("*" + e for e in AUDIO_EXTS)), ("Todos los archivos", "*")],
        )
        if paths:
            logging.info("Carga de archivos iniciada: %s archivos", len(paths))
            self._add_files(list(paths))
            logging.info("Carga de archivos finalizada: %s archivos en playlist", len(self.playlist))

    def on_select(self, event):
        sel = self.playlist_box.curselection()
        if sel:
            self.current_index = sel[0]
            self.play_selected()
            self._save_playlist()

    def remove_selected_from_main(self):
        sel = self.playlist_box.curselection()
        if not sel:
            messagebox.showinfo("Info", "No hay ninguna canción seleccionada.")
            return
        self._remove_indices(sorted(sel, reverse=True))

    def _remove_indices(self, indices):
        """Elimina índices de la playlist (en orden descendente)."""
        count = len(indices)
        if not messagebox.askyesno("Confirmar", f"¿Eliminar {count} archivo(s) de la lista?", icon="warning"):
            return
        current_path = self.playlist[self.current_index] if self.current_index is not None and self.current_index < len(self.playlist) else None
        for i in indices:
            if i == self.current_index:
                self.stop()
            del self.playlist[i]
        self.current_index = self.playlist.index(current_path) if current_path in self.playlist else None
        self._refresh_listbox()
        self._save_playlist()
        messagebox.showinfo("Éxito", f"{count} canción(es) eliminada(s) de la lista.")

    def clear_playlist(self):
        if not self.playlist:
            messagebox.showinfo("Info", "La lista ya está vacía.")
            return
        if messagebox.askyesno("Confirmar", f"¿Vaciar la lista?\nSe eliminarán {len(self.playlist)} canciones.", icon="warning"):
            self.stop()
            self.playlist.clear()
            self.current_index = None
            self.progress_var.set(0)
            self.current_time_label.config(text="0:00")
            self.total_time_label.config(text="0:00")
            self._refresh_listbox()
            self._save_playlist()

    def select_all(self):
        self.playlist_box.selection_set(0, "end")

    def deselect_all(self):
        self.playlist_box.selection_clear(0, "end")

    def _first_selection_index(self):
        sel = self.playlist_box.curselection()
        return sel[0] if sel else None

    def _show_context_menu(self, event):
        try:
            self.context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.context_menu.grab_release()

    def _open_in_explorer(self, index):
        if index is None or index >= len(self.playlist):
            messagebox.showinfo("Info", "No hay ninguna canción seleccionada.")
            return
        path = os.path.normpath(self.playlist[index])
        if not os.path.exists(path):
            messagebox.showwarning("Archivo no encontrado", f"El archivo ya no existe:\n{path}")
            return
        try:
            if platform.system() == "Windows":
                subprocess.run(["explorer.exe", "/select,", path])
            elif platform.system() == "Darwin":
                subprocess.run(["open", "-R", path])
            else:
                subprocess.run(["xdg-open", os.path.dirname(path)])
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir Explorer: {e}")

    def remove_from_details(self, tree, item_to_index):
        indices = sorted({item_to_index[i] for i in tree.selection() if i in item_to_index}, reverse=True)
        if not indices:
            messagebox.showinfo("Info", "No hay ningún elemento seleccionado.")
            return
        self._remove_indices(indices)
        # Recargar la ventana de detalles con la playlist actualizada
        for widget in self.winfo_children():
            if isinstance(widget, tk.Toplevel) and getattr(widget, "_geometry_name", None) == "details":
                widget.destroy()
        self.open_playlist_details()

    def select_all_details(self, tree):
        for item_id in tree.get_children():
            tree.selection_add(item_id)

    def deselect_all_details(self, tree):
        tree.selection_remove(tree.get_children())

    # ------------------------------------------------------------------
    # Listas .m3u
    # ------------------------------------------------------------------

    def save_playlist_to_file(self):
        if not self.playlist:
            messagebox.showinfo("Info", "La lista está vacía.")
            return
        path = filedialog.asksaveasfilename(title="Guardar Lista de Reproducción",
                                            defaultextension=".m3u",
                                            filetypes=[("Lista M3U", "*.m3u"), ("Todos los archivos", "*.*")])
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    for track in self.playlist:
                        if os.path.exists(track):
                            f.write(track + "\n")
                messagebox.showinfo("Éxito", f"Lista guardada en:\n{path}")
            except Exception as e:
                messagebox.showerror("Error", f"No se pudo guardar la lista:\n{e}")

    def load_playlist_from_file(self):
        path = filedialog.askopenfilename(title="Cargar Lista de Reproducción",
                                          filetypes=[("Lista M3U", "*.m3u"), ("Todos los archivos", "*.*")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                tracks = [line.strip() for line in f if line.strip()]
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo cargar la lista:\n{e}")
            return
        added = self._add_files([t for t in tracks if t.lower().endswith(AUDIO_EXTS)])
        if added:
            messagebox.showinfo("Éxito", f"Se agregaron {added} canciones desde la lista.")
        else:
            messagebox.showinfo("Info", "No se encontraron canciones válidas en el archivo.")

    # ------------------------------------------------------------------
    # Reproducción
    # ------------------------------------------------------------------

    def play_selected(self):
        if not PYGAME_AVAILABLE:
            messagebox.showerror("Error", "Pygame no está disponible. No se puede reproducir música.")
            return
        if self.current_index is None:
            if not self.playlist:
                messagebox.showinfo("Info", "Primero carga un archivo de audio.")
                return
            self.current_index = 0
        track = self.playlist[self.current_index]
        if not os.path.exists(track):
            messagebox.showerror("Error", f"El archivo no existe: {track}")
            return
        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.load(track)
            pygame.mixer.music.play(loops=0)
            pygame.mixer.music.set_volume(self.volume)
            logging.info("Reproduciendo: %s", track)

            # Restaurar posición si es la misma canción pausada
            if self.paused_track_index == self.current_index and self.paused_position is not None:
                try:
                    pygame.mixer.music.set_pos(self.paused_position)
                except Exception:
                    pass
                self.paused_position = None
                self.paused_track_index = None

            self.is_paused = False
            self.manual_stop = False
            self._select_index(self.current_index)
            self._highlight_current_song()
            self._update_details_highlight()
            self._update_play_pause_button()
            self.update_status()
            length = self._duration(track)
            self.total_time_label.config(text=format_duration(length) if length else "0:00")
            self.current_time_label.config(text="0:00")
            self.progress_var.set(0)
        except Exception as e:
            messagebox.showerror("Error", f"Error al reproducir {os.path.basename(track)}\n{e}")

    def toggle_play_pause(self):
        if not PYGAME_AVAILABLE:
            messagebox.showerror("Error", "Pygame no está disponible.")
            return
        if self.current_index is None:
            self.play_selected()
            return
        if pygame.mixer.music.get_busy():
            if self.is_paused:
                pygame.mixer.music.unpause()
                self.is_paused = False
                self._set_status("Reproduciendo...", "#a8ffb0")
            else:
                pygame.mixer.music.pause()
                self.is_paused = True
                try:
                    self.paused_position = pygame.mixer.music.get_pos() / 1000.0
                    self.paused_track_index = self.current_index
                except Exception:
                    self.paused_position = None
                    self.paused_track_index = None
                self._set_status("Pausado", "#f1c40f")
                self._save_playlist()
            self._update_play_pause_button()
        else:
            self.play_selected()

    # Alias para el atajo de teclado (Espacio)
    toggle_pause = toggle_play_pause

    def _update_play_pause_button(self):
        try:
            self.play_pause_button.config(text="▶️" if self.is_paused else "⏸")
        except Exception:
            pass

    def stop(self):
        self.manual_stop = True
        self.is_paused = False
        if PYGAME_AVAILABLE:
            try:
                pygame.mixer.music.stop()
            except Exception:
                pass
        self._set_status("Detenido", "#ff6b6b")
        self.progress_var.set(0)
        self.current_time_label.config(text="0:00")
        self._update_play_pause_button()

    def _step(self, delta):
        if not self.playlist:
            return
        if self.current_index is None:
            self.current_index = 0
        else:
            self.current_index = (self.current_index + delta) % len(self.playlist)
        self._select_index(self.current_index)
        self.play_selected()

    def play_next(self):
        self._step(1)

    def play_previous(self):
        self._step(-1)

    def change_volume(self, value):
        self.volume = float(value) / 100.0
        if PYGAME_AVAILABLE:
            try:
                pygame.mixer.music.set_volume(self.volume)
            except Exception:
                pass
        self._save_playlist()

    def _change_volume_keys(self, delta):
        self.volume_slider.set(max(0, min(100, self.volume_slider.get() + delta)))

    def update_status(self):
        if self.current_index is None or not self.playlist:
            self.title("Dark Mode")
            self._set_status("Lista vacía - Cargar audio para reproducir")
            return
        name = os.path.basename(self.playlist[self.current_index])
        self.title(f"{os.path.splitext(name)[0]} - Reproductor de Audio")
        self._set_status(f"Reproduciendo: {name}", "#a8ffb0")

    # ------------------------------------------------------------------
    # Progreso y duración
    # ------------------------------------------------------------------

    def _update_progress_loop(self):
        try:
            busy = PYGAME_AVAILABLE and pygame.mixer.music.get_busy()
            if busy and not self.is_paused and self.current_index is not None:
                pos = pygame.mixer.music.get_pos() / 1000.0
                length = self._duration(self.playlist[self.current_index])
                if pos >= 0 and length > 0:
                    self.progress_var.set(min(100, pos / length * 100))
                    self.current_time_label.config(text=format_duration(pos))
                    if pos >= length - 0.5:
                        self.play_next()
            elif self._was_busy and not busy and not self.is_paused and not self.manual_stop and self.current_index is not None:
                # La canción terminó por sí sola -> siguiente
                self.play_next()
            self._was_busy = busy
        except Exception:
            pass
        self.after(400, self._update_progress_loop)

    def _duration(self, file_path):
        """Duración en segundos con caché de metadatos."""
        cached = self._meta_cache_get(file_path)
        if cached and cached.get("duration_sec", 0) > 0:
            return cached["duration_sec"]
        duration = self._probe_duration(file_path)
        if duration > 0:
            self._meta_cache_set(file_path, duration_sec=int(duration), duration=format_duration(duration))
        return int(duration)

    def _probe_duration(self, file_path):
        probes = [self._dur_mutagen, self._dur_pygame, self._dur_eyed3, self._dur_tinytag, self._dur_ffmpeg, self._dur_estimate]
        for probe in probes:
            try:
                d = probe(file_path)
                if d > 0:
                    return int(d)
            except Exception:
                continue
        return 0

    @staticmethod
    def _dur_mutagen(path):
        if MUTAGEN_AVAILABLE:
            audio = MutagenFile(path)
            if audio and audio.info and audio.info.length:
                return audio.info.length
        return 0

    @staticmethod
    def _dur_pygame(path):
        if PYGAME_AVAILABLE:
            return pygame.mixer.Sound(path).get_length()
        return 0

    @staticmethod
    def _dur_eyed3(path):
        if path.lower().endswith(".mp3"):
            import eyed3
            audio = eyed3.load(path)
            if audio and audio.info:
                return audio.info.time_secs
        return 0

    @staticmethod
    def _dur_tinytag(path):
        from tinytag import TinyTag
        tag = TinyTag.get(path)
        return tag.duration or 0

    @staticmethod
    def _dur_ffmpeg(path):
        import ffmpeg
        probe = ffmpeg.probe(path)
        for stream in probe.get("streams", []):
            if stream.get("codec_type") == "audio" and "duration" in stream:
                return float(stream["duration"])
        return 0

    @staticmethod
    def _dur_estimate(path):
        size = os.path.getsize(path)
        return max(30, min(600, int(size / (16 * 1024))))  # ~128 kbps

    def _file_details(self, file_path):
        """Nombre, título, artista, fecha, tamaño y duración de un archivo."""
        cached = self._meta_cache_get(file_path)
        if cached and "title" in cached:
            return cached
        name = os.path.basename(file_path)
        title = artist = ""
        if MUTAGEN_AVAILABLE:
            try:
                audio = MutagenFile(file_path)
                if audio:
                    title = self._audio_tag(audio, "TIT2", "TITLE")
                    artist = self._audio_tag(audio, "TPE1", "ARTIST")
            except Exception:
                pass
        duration = self._duration(file_path)
        details = {
            "name": name,
            "title": (title or os.path.splitext(name)[0]).strip() or "Desconocido",
            "artist": (artist or "Desconocido").strip(),
            "date": datetime.fromtimestamp(os.path.getmtime(file_path)).strftime("%d/%m/%Y %H:%M"),
            "size": f"{os.path.getsize(file_path) / (1024 * 1024):.2f} MB",
            "duration": format_duration(duration),
            "duration_sec": duration,
        }
        self._meta_cache_set(file_path, **details)
        return details

    # ------------------------------------------------------------------
    # Cachés (letras y metadatos)
    # ------------------------------------------------------------------

    def _meta_cache_key(self, file_path):
        try:
            return f"{file_path}|{os.path.getmtime(file_path)}"
        except Exception:
            return file_path

    def _meta_cache_get(self, file_path):
        return self.metadata_cache.get(self._meta_cache_key(file_path))

    def _meta_cache_set(self, file_path, **fields):
        key = self._meta_cache_key(file_path)
        entry = self.metadata_cache.get(key, {})
        entry.update(fields)
        self.metadata_cache[key] = entry
        json_save(self.metadata_cache_file, self.metadata_cache)

    _lyrics_key = staticmethod(lambda artist, title: f"{artist.lower().strip()}|||{title.lower().strip()}")

    def _lyrics_cache_get(self, artist, title):
        data = self.lyrics_cache.get(self._lyrics_key(artist, title))
        return (data.get("original", ""), data.get("translated", "")) if data else (None, None)

    def _lyrics_cache_set(self, artist, title, original, translated=""):
        self.lyrics_cache[self._lyrics_key(artist, title)] = {
            "original": original, "translated": translated,
            "timestamp": int(time.time()), "artist": artist, "title": title,
        }
        self._cleanup_lyrics_cache()
        json_save(self.lyrics_cache_file, self.lyrics_cache)

    def _cleanup_lyrics_cache(self):
        """Limita la caché de letras a ~4MB eliminando las entradas más antiguas."""
        max_size = 4 * 1024 * 1024
        if len(json.dumps(self.lyrics_cache, ensure_ascii=False).encode("utf-8")) <= max_size:
            return
        items = sorted(self.lyrics_cache.items(), key=lambda kv: kv[1].get("timestamp", 0))
        removed = 0
        for key, _ in items:
            del self.lyrics_cache[key]
            removed += 1
            if len(json.dumps(self.lyrics_cache, ensure_ascii=False).encode("utf-8")) <= max_size * 0.8:
                break

    # ------------------------------------------------------------------
    # Resaltado de canción actual
    # ------------------------------------------------------------------

    def _highlight_current_song(self):
        if self._highlighted_index is not None and self._highlighted_index != self.current_index:
            try:
                self.playlist_box.itemconfig(self._highlighted_index, fg=FG)
            except Exception:
                pass
            self._highlighted_index = None
        if self.current_index is not None and self.current_index < len(self.playlist):
            try:
                self.playlist_box.itemconfig(self.current_index, fg=ACCENT)
                self._highlighted_index = self.current_index
            except Exception:
                pass

    def _update_details_highlight(self):
        for widget in self.winfo_children():
            if isinstance(widget, tk.Toplevel) and getattr(widget, "_geometry_name", None) == "details":
                mapping = getattr(widget, "_item_to_index", {})
                tree = next((c for c in widget.winfo_children() if isinstance(c, ttk.Treeview)), None)
                # el treeview puede estar anidado en un frame
                if tree is None:
                    for child in widget.winfo_children():
                        for sub in child.winfo_children():
                            if isinstance(sub, ttk.Treeview):
                                tree = sub
                                break
                if tree:
                    for item in tree.get_children():
                        tree.item(item, tags=("current",) if mapping.get(item) == self.current_index else ())
                return

    # ------------------------------------------------------------------
    # Ventana de letras
    # ------------------------------------------------------------------

    def _current_song_title(self):
        return os.path.splitext(os.path.basename(self.playlist[self.current_index]))[0]

    def _lyrics_path(self):
        return os.path.splitext(self.playlist[self.current_index])[0] + ".lrc"

    def open_lyrics_window(self):
        if not self.playlist or self.current_index is None:
            messagebox.showinfo("Info", "Selecciona una canción primero.")
            return
        win = self._open_toplevel("lyrics", "Letras de la Canción", "600x500")
        if win is None:
            return

        main = tk.Frame(win, bg=BG)
        main.pack(fill="both", expand=True, padx=16, pady=16)
        tk.Label(main, text=f"Canción: {self._current_song_title()}", bg=BG, fg=FG,
                 font=("Segoe UI", 12, "bold")).pack(pady=(0, 12))

        actions = tk.Frame(main, bg=BG)
        actions.pack(fill="x", pady=(0, 8))
        self._btn(actions, "Cargar Letra", lambda: self.load_lyrics(win), bg="#3498db").pack(side="left", padx=(0, 8))
        self._btn(actions, "Buscar Online", lambda: self.search_lyrics_online(win), bg="#9b59b6").pack(side="left", padx=(0, 8))
        self._btn(actions, "Guardar Letra", lambda: self.save_lyrics(win), bg="#27ae60").pack(side="left", padx=(0, 8))
        self._btn(actions, "Limpiar", lambda: self.clear_lyrics(win), bg="#e74c3c", width=10).pack(side="left")

        views = tk.Frame(main, bg=BG)
        views.pack(fill="x", pady=(8, 8))
        self._btn(views, "Letra Original", lambda: self.show_lyrics_view(win, "original"), bg="#34495e", width=15).pack(side="left", padx=(0, 8))
        self._btn(views, "Letra Traducida", lambda: self.show_lyrics_view(win, "translated"), bg="#16a085", width=15).pack(side="left", padx=(0, 8))
        self._btn(views, "Ambas", lambda: self.show_lyrics_view(win, "both"), bg="#8e44ad", width=10).pack(side="left")

        win.original_lyrics = ""
        win.translated_lyrics = ""
        win.current_view = "both"

        text_frame = tk.Frame(main, bg=BG)
        text_frame.pack(fill="both", expand=True)
        scrollbar = tk.Scrollbar(text_frame, bg=BG, troughcolor=BG, activebackground="#555")
        scrollbar.pack(side="right", fill="y")
        win.lyrics_text = tk.Text(
            text_frame, bg="#1a1a1a", fg=FG, font=("Segoe UI", 11), wrap=tk.WORD,
            yscrollcommand=scrollbar.set, bd=0, highlightthickness=0,
            insertbackground=FG, selectbackground="#444", selectforeground="#fff",
        )
        win.lyrics_text.pack(fill="both", expand=True)
        scrollbar.config(command=win.lyrics_text.yview)

        # Cargar .lrc existente si existe
        path = self._lyrics_path()
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    win.lyrics_text.insert("1.0", f.read())
                    win.original_lyrics = win.lyrics_text.get("1.0", "end-1c")
            except Exception:
                pass

    def show_lyrics_view(self, win, view):
        win.current_view = view
        win.lyrics_text.delete("1.0", "end")
        if view == "original":
            win.lyrics_text.insert("1.0", win.original_lyrics)
        elif view == "translated":
            win.lyrics_text.insert("1.0", win.translated_lyrics or "Esta canción no tiene traducción disponible.")
        else:
            if win.original_lyrics:
                win.lyrics_text.insert("1.0", win.original_lyrics)
                if win.translated_lyrics:
                    win.lyrics_text.insert("end", "\n\n" + "=" * 50 + "\nTRADUCCIÓN AL ESPAÑOL\n" + "=" * 50 + "\n\n")
                    win.lyrics_text.insert("end", win.translated_lyrics)
            else:
                win.lyrics_text.insert("1.0", "No hay letra disponible. Carga una letra o busca online.")

    def load_lyrics(self, win):
        path = filedialog.askopenfilename(title="Cargar Letra",
                                          filetypes=[("Archivos de texto", "*.txt"), ("Archivos LRC", "*.lrc"), ("Todos los archivos", "*.*")])
        if path:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read()
                win.lyrics_text.delete("1.0", "end")
                win.lyrics_text.insert("1.0", content)
                win.original_lyrics = content
                win.show_lyrics_view(win, win.current_view)
                messagebox.showinfo("Éxito", "Letra cargada correctamente.")
            except Exception as e:
                messagebox.showerror("Error", f"No se pudo cargar la letra:\n{e}")

    def save_lyrics(self, win):
        content = win.lyrics_text.get("1.0", "end-1c")
        if not content.strip():
            messagebox.showwarning("Advertencia", "No hay letra para guardar.")
            return
        path = self._lyrics_path()
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            messagebox.showinfo("Éxito", f"Letra guardada en:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar la letra:\n{e}")

    def clear_lyrics(self, win):
        if messagebox.askyesno("Confirmar", "¿Deseas limpiar toda la letra?"):
            win.lyrics_text.delete("1.0", "end")
            win.original_lyrics = ""
            win.translated_lyrics = ""

    # ------------------------------------------------------------------
    # Búsqueda de letras online
    # ------------------------------------------------------------------

    @staticmethod
    def _audio_tag(audio, *keys):
        """Extrae un tag de mutagen probando varios nombres (ID3 yVorbis)."""
        tags = getattr(audio, "tags", None)
        for key in keys:
            if tags and key in tags:
                return str(tags[key]).strip()
        get = getattr(audio, "get", None)
        if get:
            for key in keys:
                value = get(key)
                if value:
                    return str(value[0] if isinstance(value, list) else value).strip()
        return ""

    def _extract_artist_title(self):
        """Artista y título desde metadatos (mutagen) o nombre de archivo."""
        artist = title = ""
        path = self.playlist[self.current_index]
        if MUTAGEN_AVAILABLE:
            try:
                audio = MutagenFile(path)
                if audio:
                    artist = self._audio_tag(audio, "TPE1", "ARTIST")
                    title = self._audio_tag(audio, "TIT2", "TITLE")
            except Exception:
                pass
        if not (artist and title):
            base = os.path.splitext(os.path.basename(path))[0]
            if " - " in base:
                a, t = base.split(" - ", 1)
                artist, title = artist or a.strip(), title or t.strip()
            else:
                title = title or base.strip()
        return artist, title

    def search_lyrics_online(self, win):
        artist, title = self._extract_artist_title()
        cached_original, cached_translated = self._lyrics_cache_get(artist, title)
        if cached_original:
            win.original_lyrics = cached_original
            win.translated_lyrics = cached_translated
            win.lyrics_text.delete("1.0", "end")
            win.lyrics_text.insert("1.0", cached_original)
            messagebox.showinfo("Éxito", "Letra encontrada en caché")
            return
        sources = [self._lyrics_ovh, self._lyrics_genius, self._lyrics_chart, self._lyrics_lyricsondemand]
        for source in sources:
            try:
                lyrics = source(artist, title)
                if lyrics and len(lyrics.strip()) > 10:
                    win.original_lyrics = lyrics
                    win.translated_lyrics = ""
                    win.lyrics_text.delete("1.0", "end")
                    win.lyrics_text.insert("1.0", lyrics)
                    self._lyrics_cache_set(artist, title, lyrics)
                    messagebox.showinfo("Éxito", f"Letra encontrada ({source.__name__})")
                    return
            except Exception:
                continue
        messagebox.showinfo("No encontrada", "No se encontró la letra en ningún servidor disponible.")

    def _lyrics_ovh(self, artist, title):
        a = urllib.parse.quote(artist.lower().strip())
        t = urllib.parse.quote(title.lower().strip())
        url = f"https://api.lyrics.ovh/v1/{a}/{t}" if a else f"https://api.lyrics.ovh/suggest/{t}"
        data = json.loads(http_get(url))
        return data.get("lyrics")

    def _lyrics_genius(self, artist, title):
        q = urllib.parse.quote(f"{artist} {title}")
        data = http_get(f"https://genius.com/api/search/multi?per_page=1&q={q}")
        marker = '"url":"https://genius.com/'
        pos = data.find(marker)
        if pos < 0:
            return None
        start = pos + len('"url":"')
        end = data.find('"', start)
        song_url = data[start:end].replace("\\/", "/")
        page = http_get(song_url)
        match = re.search(r'<div class="lyrics"[^>]*>(.*?)</div>', page, re.DOTALL)
        return strip_html(match.group(1)) if match else None

    def _lyrics_chart(self, artist, title):
        url = (f"http://api.chartlyrics.com/api.php?artist={urllib.parse.quote(artist)}"
               f"&song={urllib.parse.quote(title)}")
        data = http_get(url)
        if "<lyrics>" in data and "</lyrics>" in data:
            lyrics = data.split("<lyrics>", 1)[1].split("</lyrics>", 1)[0]
            if len(lyrics.strip()) > 10:
                return lyrics
        return None

    def _lyrics_lyricsondemand(self, artist, title):
        url = (f"https://www.lyricsondemand.com/"
               f"{artist.replace(' ', '-').lower()}-lyrics/{title.replace(' ', '-').lower()}")
        page = http_get(url)
        match = re.search(r'<div id="lyrics"[^>]*>(.*?)</div>', page, re.DOTALL)
        return strip_html(match.group(1)) if match else None

    # ------------------------------------------------------------------
    # Ventana de videos de YouTube
    # ------------------------------------------------------------------

    def open_youtube_window(self):
        if not self.playlist or self.current_index is None:
            messagebox.showinfo("Info", "Selecciona una canción primero.")
            return
        artist, title = self._extract_artist_title()
        search_query = f"{artist} {title}".strip()

        win = self._open_toplevel("youtube", "Videos de YouTube", "800x600")
        if win is None:
            return

        main = tk.Frame(win, bg=BG)
        main.pack(fill="both", expand=True, padx=16, pady=16)
        tk.Label(main, text=f"Buscando videos para:\n{search_query}", bg=BG, fg=FG,
                 font=("Segoe UI", 12, "bold"), justify="left").pack(pady=(0, 12))

        buttons = tk.Frame(main, bg=BG)
        buttons.pack(fill="x", pady=(0, 12))
        for text, stype, color in [
            ("Por Título (Covers)", "simple", "#27ae60"),
            ("Por Artista", "general", "#3498db"),
            ("Buscar Official", "official", "#e74c3c"),
            ("Buscar Lyrics", "lyrics", "#9b59b6"),
        ]:
            self._btn(buttons, text, lambda s=stype: self.search_youtube_videos(win, search_query, s),
                      bg=color, width=16 if stype == "simple" else 12).pack(side="left", padx=(0, 8))

        results = tk.Frame(main, bg=BG)
        results.pack(fill="both", expand=True)
        scrollbar = tk.Scrollbar(results, bg=BG, troughcolor=BG, activebackground="#555")
        scrollbar.pack(side="right", fill="y")
        canvas = tk.Canvas(results, bg=BG, yscrollcommand=scrollbar.set, highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        scrollbar.config(command=canvas.yview)
        win.videos_frame = tk.Frame(canvas, bg=BG)
        canvas.create_window((0, 0), window=win.videos_frame, anchor="nw")
        win.videos_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        win.canvas = canvas

        tk.Label(win.videos_frame, text="Selecciona un tipo de búsqueda para encontrar videos de YouTube",
                 bg=BG, fg=MUTED, font=("Segoe UI", 10)).pack(pady=20)

    def search_youtube_videos(self, win, search_query, search_type="general"):
        for widget in win.videos_frame.winfo_children():
            widget.destroy()
        loading = tk.Label(win.videos_frame, text="Buscando videos...", bg=BG, fg=FG, font=("Segoe UI", 10))
        loading.pack(pady=20)
        win.update()

        if search_type == "simple":
            _, title = self._extract_artist_title()
            query = title or search_query
        elif search_type == "official":
            query = f"{search_query} official video"
        elif search_type == "lyrics":
            query = f"{search_query} lyrics"
        else:
            query = search_query

        # Buscar en segundo plano para no congelar la interfaz
        result_queue = queue.Queue()
        threading.Thread(target=self._youtube_search_worker, args=(result_queue, query), daemon=True).start()
        self._poll_youtube_results(win, result_queue, 0)

    def _poll_youtube_results(self, win, result_queue, attempts):
        """Recoge el resultado de la búsqueda (thread-safe vía cola)."""
        try:
            videos, error = result_queue.get_nowait()
        except queue.Empty:
            if attempts < 300 and win.winfo_exists():  # ~30s de espera máxima
                win.after(100, lambda: self._poll_youtube_results(win, result_queue, attempts + 1))
            return
        if win.winfo_exists():
            self._show_youtube_results(win, videos, error)

    def _youtube_search_worker(self, result_queue, query):
        videos, error = [], None
        try:
            videos = self._youtube_search_ytdlp(query)
        except Exception as e:
            error = str(e)
        if not videos and error is None:
            try:
                videos = self._youtube_search_scrape(query)
            except Exception as e:
                error = str(e)
        result_queue.put((videos, error))

    @staticmethod
    def _youtube_search_ytdlp(query):
        """Búsqueda usando yt-dlp (más fiable que scraping)."""
        import yt_dlp
        opts = {"extract_flat": True, "quiet": True, "no_warnings": True, "playlistend": 5}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch5:{query}", download=False)
        return [(e["id"], e.get("title") or "") for e in info.get("entries", []) if e.get("id")][:5]

    def _youtube_search_scrape(self, query):
        """Fallback: scraping de la página de resultados de YouTube."""
        html = http_get(f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}", timeout=15)
        return self._parse_youtube_results(html)[:5]

    def _show_youtube_results(self, win, videos, error):
        for widget in win.videos_frame.winfo_children():
            widget.destroy()
        if error and not videos:
            tk.Label(win.videos_frame, text=f"Error al buscar videos:\n{error}", bg=BG, fg="#e74c3c",
                     font=("Segoe UI", 10)).pack(pady=20)
            return
        if not videos:
            tk.Label(win.videos_frame, text="No se encontraron videos.", bg=BG, fg=MUTED,
                     font=("Segoe UI", 10)).pack(pady=20)
            return
        for i, (vid, title) in enumerate(videos):
            url = f"https://www.youtube.com/watch?v={vid}"
            frame = tk.Frame(win.videos_frame, bg="#1a1a1a", bd=1, relief="flat")
            frame.pack(fill="x", pady=5, padx=10)
            tk.Label(frame, text=f"{i + 1}. {title}", bg="#1a1a1a", fg=FG,
                     font=("Segoe UI", 10, "bold"), wraplength=700, justify="left").pack(anchor="w", padx=10, pady=(10, 5))
            link = tk.Label(frame, text=url, bg="#1a1a1a", fg="#3498db", font=("Segoe UI", 8), cursor="hand2")
            link.pack(anchor="w", padx=10, pady=(0, 5))
            self._btn(frame, "Ver Video", lambda u=url: webbrowser.open(u), bg="#e74c3c", width=10).pack(anchor="w", padx=10, pady=(0, 10))
            link.bind("<Button-1>", lambda e, u=url: webbrowser.open(u))
        win.canvas.configure(scrollregion=win.canvas.bbox("all"))

    @staticmethod
    def _parse_youtube_results(html):
        """Extrae (video_id, título) de cada videoRenderer de la página de resultados."""
        videos = []
        seen = set()
        for chunk in html.split('"videoRenderer"')[1:]:
            id_match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', chunk)
            title_match = re.search(r'"title":\{"runs":\[\{"text":"((?:[^"\\]|\\.)*)"', chunk)
            if not (id_match and title_match):
                continue
            vid = id_match.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            try:
                title = json.loads(f'"{title_match.group(1)}"')
            except Exception:
                title = title_match.group(1)
            videos.append((vid, title))
        return videos

    # ------------------------------------------------------------------
    # Ventana de detalles
    # ------------------------------------------------------------------

    def open_playlist_details(self):
        if not self.playlist:
            messagebox.showinfo("Info", "La lista está vacía. Carga archivos primero.")
            return
        win = self._open_toplevel("details", "Detalles de la Lista", "900x500")
        if win is None:
            return

        status_frame = tk.Frame(win, bg="#2d2d2d", relief="raised", bd=1)
        status_frame.pack(fill="x", padx=12, pady=(12, 8))
        status_label = tk.Label(status_frame, text="Cargando lista...", bg="#2d2d2d", fg="#fff",
                                font=("Segoe UI", 10, "bold"), anchor="w")
        status_label.pack(side="left", padx=12, pady=6)

        button_frame = tk.Frame(win, bg=BG)
        button_frame.pack(fill="x", padx=12, pady=(8, 8))

        tree_frame = tk.Frame(win, bg=BG)
        tree_frame.pack(fill="both", expand=True, padx=12, pady=(12, 0))
        scrollbar = ttk.Scrollbar(tree_frame)
        scrollbar.pack(side="right", fill="y")

        columns = ("Título", "Artista", "Nombre", "Fecha", "Tamaño", "Duración")
        tree = ttk.Treeview(tree_frame, columns=columns, height=20, yscrollcommand=scrollbar.set,
                            show="headings", selectmode="extended")
        widths = (200, 150, 250, 140, 80, 80)
        for col, width in zip(columns, widths):
            tree.heading(col, text=col if col != "Nombre" else "Nombre Archivo")
            tree.column(col, width=width)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background=PANEL, foreground=FG, fieldbackground=PANEL, borderwidth=0)
        style.configure("Treeview.Heading", background="#232323", foreground=FG, borderwidth=1)
        style.map("Treeview", background=[("selected", "#333")], foreground=[("selected", "#fff")])
        tree.tag_configure("current", background="#2a4a7a", foreground=ACCENT)

        scrollbar.config(command=tree.yview)
        tree.pack(fill="both", expand=True)

        files_data = []
        item_to_index = {}
        win._item_to_index = item_to_index
        sort_state = {"reverse": False}

        def total_stats():
            total_sec = sum(d["details"]["duration_sec"] for d in files_data)
            return len(files_data), format_duration(total_sec)

        def update_statusbar(done=False):
            count, dur = total_stats()
            suffix = " | Lista cargada completamente" if done else ""
            status_label.config(text=f"Canciones: {count} | Duración total: {dur}{suffix}")

        def insert_row(index, details):
            tag = ("current",) if index == self.current_index else ()
            item_id = tree.insert("", "end", values=(
                details["title"], details["artist"], details["name"],
                details["date"], details["size"], details["duration"],
            ), tags=tag)
            item_to_index[item_id] = index
            return item_id

        def process_next(i=0):
            if i >= len(self.playlist):
                update_statusbar(done=True)
                self._apply_details_order(tree, item_to_index)
                return
            path = self.playlist[i]
            details = self._file_details(path)
            files_data.append({"path": path, "index": i, "details": details})
            item_id = insert_row(i, details)
            tree.see(item_id)
            update_statusbar()
            win.after(10, lambda: process_next(i + 1))

        def on_double_click(event):
            sel = tree.selection()
            if sel and sel[0] in item_to_index:
                self.current_index = item_to_index[sel[0]]
                self.play_selected()
                self._save_playlist()
                for item in tree.get_children():
                    tree.item(item, tags=("current",) if item_to_index.get(item) == self.current_index else ())

        def sort_treeview(col):
            col_index = columns.index(col)
            sort_state["reverse"] = not sort_state["reverse"] if sort_state.get("col") == col else False
            sort_state["col"] = col
            def key(item_id):
                text = tree.set(item_id, col)
                if col == "Duración":
                    return parse_duration(text)
                if col == "Tamaño":
                    try:
                        return float(text.replace(" MB", ""))
                    except Exception:
                        return 0
                if col == "Fecha":
                    try:
                        return datetime.strptime(text, "%d/%m/%Y %H:%M")
                    except Exception:
                        return datetime.min
                return text.lower()
            for pos, item_id in enumerate(sorted(tree.get_children(), key=key, reverse=sort_state["reverse"])):
                tree.move(item_id, "", pos)

        for col in columns:
            tree.heading(col, command=lambda c=col: sort_treeview(c))

        tree.bind("<Double-Button-1>", on_double_click)
        tree.bind("<Button-3>", lambda e: self._show_details_context_menu(e, win, tree, item_to_index))
        tree.bind("<Delete>", lambda e: self.remove_from_details(tree, item_to_index))

        def apply_order():
            current_path = self.playlist[self.current_index] if self.current_index is not None and self.current_index < len(self.playlist) else None
            new_playlist = [self.playlist[item_to_index[i]] for i in tree.get_children() if i in item_to_index and item_to_index[i] < len(self.playlist)]
            self.playlist = new_playlist
            self.current_index = self.playlist.index(current_path) if current_path in self.playlist else None
            self._refresh_listbox()
            self._save_playlist()
            self._save_details_order(tree, item_to_index)
            messagebox.showinfo("Orden Actualizado", "La lista principal ha sido reordenada según el orden actual de la tabla.")

        self._btn(button_frame, "Aplicar Orden a Lista Principal", apply_order).pack(side="right")
        process_next()

    def _show_details_context_menu(self, event, win, tree, item_to_index):
        try:
            menu = tk.Menu(win, tearoff=0, bg="#2d2d2d", fg="#fff",
                           activebackground="#404040", activeforeground="#fff")
            menu.add_command(label="Eliminar de la lista", command=lambda: self.remove_from_details(tree, item_to_index))
            menu.add_separator()
            menu.add_command(label="Abrir en Explorer", command=lambda: self._open_in_explorer_from_tree(tree, item_to_index))
            menu.add_separator()
            menu.add_command(label="Seleccionar todo", command=lambda: self.select_all_details(tree))
            menu.add_command(label="Deseleccionar todo", command=lambda: self.deselect_all_details(tree))
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _open_in_explorer_from_tree(self, tree, item_to_index):
        sel = tree.selection()
        if sel and sel[0] in item_to_index:
            idx = item_to_index[sel[0]]
            if idx < len(self.playlist):
                path = self.playlist[idx]
                # Reutilizar lógica de explorer con ruta directa
                if os.path.exists(path):
                    try:
                        if platform.system() == "Windows":
                            subprocess.run(["explorer.exe", "/select,", os.path.normpath(path)])
                        elif platform.system() == "Darwin":
                            subprocess.run(["open", "-R", path])
                        else:
                            subprocess.run(["xdg-open", os.path.dirname(path)])
                    except Exception as e:
                        messagebox.showerror("Error", f"No se pudo abrir Explorer: {e}")
                else:
                    messagebox.showwarning("Archivo no encontrado", f"El archivo ya no existe:\n{path}")
        else:
            messagebox.showinfo("Info", "No hay ninguna canción seleccionada.")

    def _save_details_order(self, tree, item_to_index):
        order = [item_to_index[i] for i in tree.get_children() if i in item_to_index]
        json_save(self.details_order_file, {"order": order})

    def _apply_details_order(self, tree, item_to_index):
        data = json_load(self.details_order_file, {})
        saved = data.get("order", [])
        if not saved:
            return
        for pos, original_index in enumerate(saved):
            for item_id in tree.get_children():
                if item_to_index.get(item_id) == original_index:
                    tree.move(item_id, "", pos)
                    break

    # ------------------------------------------------------------------
    # Persistencia
    # ------------------------------------------------------------------

    def _migrate_config_files(self):
        """Copia la configuración antigua guardada en ~ a CONFIG_DIR si aún no existe."""
        import shutil
        for path in (self.config_file, self.lyrics_cache_file, self.metadata_cache_file,
                     self.geometry_file, self.details_order_file):
            old = os.path.join(HOME, os.path.basename(path))
            if CONFIG_DIR != HOME and not os.path.exists(path) and os.path.exists(old):
                try:
                    shutil.copy2(old, path)
                except Exception:
                    pass

    def _load_playlist(self):
        data = json_load(self.config_file, {})
        self.playlist = [p for p in data.get("playlist", []) if os.path.exists(p)]
        self.current_index = self._clamp_index(data.get("current_index"))
        self.volume = data.get("volume", 0.8)
        self.paused_position = data.get("paused_position")
        self.paused_track_index = data.get("paused_track_index")
        self.is_paused = data.get("is_paused", False)
        self.manual_stop = data.get("manual_stop", False)
        if self.playlist and self.current_index is not None:
            self.after(500, self._restore_playback_state)

    def _restore_playback_state(self):
        try:
            if not PYGAME_AVAILABLE or self.current_index is None or self.current_index >= len(self.playlist):
                return
            track = self.playlist[self.current_index]
            if not os.path.exists(track):
                del self.playlist[self.current_index]
                self.current_index = self._clamp_index(self.current_index)
                self._save_playlist()
                return
            pygame.mixer.music.load(track)
            pygame.mixer.music.play(loops=0)
            pygame.mixer.music.set_volume(self.volume)
            if self.paused_position is not None and self.paused_track_index == self.current_index:
                try:
                    pygame.mixer.music.set_pos(self.paused_position)
                except Exception:
                    pass
            self.is_paused = False
            self.manual_stop = False
            self._select_index(self.current_index)
            self._highlight_current_song()
            self._update_play_pause_button()
            self.update_status()
        except Exception:
            pass

    def _save_playlist(self):
        json_save(self.config_file, {
            "playlist": self.playlist,
            "current_index": self.current_index,
            "volume": self.volume,
            "paused_position": self.paused_position,
            "paused_track_index": self.paused_track_index,
            "is_paused": self.is_paused,
            "manual_stop": self.manual_stop,
        })

    def _on_closing(self):
        self._save_playlist()
        json_save(self.lyrics_cache_file, self.lyrics_cache)
        json_save(self.metadata_cache_file, self.metadata_cache)
        # Guardar geometría de ventanas secundarias abiertas
        for widget in self.winfo_children():
            if isinstance(widget, tk.Toplevel) and widget.winfo_exists():
                name = getattr(widget, "_geometry_name", None)
                if name:
                    self.window_geometry[name] = widget.geometry()
                widget.destroy()
        self.window_geometry["main"] = self.geometry()
        json_save(self.geometry_file, self.window_geometry)
        if PYGAME_AVAILABLE:
            pygame.mixer.music.stop()
        self.destroy()


if __name__ == "__main__":
    app = DarkAudioPlayer()
    app.mainloop()
