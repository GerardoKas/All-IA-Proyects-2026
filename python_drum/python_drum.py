import tkinter as tk
import customtkinter as ctk
import logging
import pygame
import os
import threading
import time
import json
import tkinter.filedialog as fd
import numpy as np
import wave
import audio_effects
import pygame.sndarray
import shutil
from tkinter import messagebox
import random

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "python_drum.log"),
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

# Initialize pygame
pygame.init()
pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)

# --- MODELS ---
class Sequence:
    def __init__(self, name="variante"):
        self.name = name
        self.patterns = [[0 for _ in range(16)] for _ in range(12)]

class InstrumentSettings:
    def __init__(self):
        self.attack = 0.01
        self.decay = 0.1
        self.sustain = 0.8
        self.release = 0.1
        self.fx = {"delay": False, "echo": False, "chorus": False, "dist": False, "filter": False}

    def to_dict(self):
        return {
            "attack": self.attack,
            "decay": self.decay,
            "sustain": self.sustain,
            "release": self.release,
            "fx": self.fx
        }

    def from_dict(self, data):
        self.attack = data.get("attack", 0.01)
        self.decay = data.get("decay", 0.1)
        self.sustain = data.get("sustain", 0.8)
        self.release = data.get("release", 0.1)
        self.fx = data.get("fx", self.fx)

# --- WINDOWS ---

class InstrumentControlWindow(ctk.CTkToplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("INSTRUMENT CONTROLLER")
        self.geometry("450x700")
        self.master = master
        self.setup_ui()

    def setup_ui(self):
        self.configure(fg_color="#1a1a1a")
        ctk.CTkLabel(self, text="SOUND DESIGN", font=ctk.CTkFont(size=24, weight="bold"), text_color="#5cacee").pack(pady=20)

        # Instrument Selector
        ctk.CTkLabel(self, text="Select Instrument:").pack()
        self.instr_selector = ctk.CTkOptionMenu(self, values=self.master.instrument_names, command=self.on_switch_instr)
        self.instr_selector.pack(pady=10)

        self.test_btn = ctk.CTkButton(self, text="🔊 TEST SOUND", fg_color="#444", command=lambda: self.master.preview_sound(self.current_idx))
        self.test_btn.pack(pady=5)

        # ADSR Section
        adsr_frame = ctk.CTkFrame(self, fg_color="#2b2b2b")
        adsr_frame.pack(fill="x", padx=20, pady=10)
        ctk.CTkLabel(adsr_frame, text="ENVELOPE (ADSR)", font=ctk.CTkFont(weight="bold")).pack(pady=5)

        self.sliders = {}
        for param in ["attack", "decay", "sustain", "release"]:
            f = ctk.CTkFrame(adsr_frame, fg_color="transparent")
            f.pack(fill="x", padx=10)
            ctk.CTkLabel(f, text=param.capitalize(), width=60).pack(side="left")
            s = ctk.CTkSlider(f, from_=0.0, to=1.0, command=lambda v, p=param: self.update_param(p, v))
            s.pack(side="left", fill="x", expand=True, padx=5)
            self.sliders[param] = s

        # FX Section
        fx_frame = ctk.CTkFrame(self, fg_color="#2b2b2b")
        fx_frame.pack(fill="x", padx=20, pady=10)
        ctk.CTkLabel(fx_frame, text="EFFECTS", font=ctk.CTkFont(weight="bold")).pack(pady=5)
        
        self.fx_switches = {}
        for fx_name in ["delay", "echo", "chorus", "dist", "filter"]:
            sw = ctk.CTkSwitch(fx_frame, text=fx_name.upper(), command=lambda n=fx_name: self.toggle_fx(n))
            sw.pack(pady=5, padx=20, anchor="w")
            self.fx_switches[fx_name] = sw

        # Transport Section
        transport_frame = ctk.CTkFrame(self, fg_color="transparent")
        transport_frame.pack(fill="x", pady=20)
        
        self.play_btn = ctk.CTkButton(transport_frame, text="START SEQUENCER", fg_color="#2d8e4f", height=45, font=ctk.CTkFont(weight="bold"),
                                   command=self.master.toggle_play)
        self.play_btn.pack(padx=40, fill="x")

        self.on_switch_instr(self.master.instrument_names[0])
        self.update_sync_status()

    def update_sync_status(self):
        if self.winfo_exists():
            if self.master.is_playing:
                self.play_btn.configure(text="⏸ STOP SEQUENCER", fg_color="#cc3333")
            else:
                self.play_btn.configure(text="▶ START SEQUENCER", fg_color="#2d8e4f")
            self.after(100, self.update_sync_status)

    def on_switch_instr(self, name):
        idx = self.master.instrument_names.index(name)
        self.current_idx = idx
        settings = self.master.instr_settings[self.master.sound_keys[idx]]
        
        self.sliders["attack"].set(settings.attack)
        self.sliders["decay"].set(settings.decay)
        self.sliders["sustain"].set(settings.sustain)
        self.sliders["release"].set(settings.release)
        
        for fx, sw in self.fx_switches.items():
            if settings.fx[fx]: sw.select()
            else: sw.deselect()
        
        # Preview on switch
        self.master.preview_sound(idx)

    def update_param(self, param, val):
        key = self.master.sound_keys[self.current_idx]
        setattr(self.master.instr_settings[key], param, float(val))
        self.master.apply_fx_to_sound(key)
        # Play preview on change
        self.master.preview_sound(self.current_idx)

    def toggle_fx(self, fx_name):
        key = self.master.sound_keys[self.current_idx]
        is_on = self.fx_switches[fx_name].get() == 1
        self.master.instr_settings[key].fx[fx_name] = is_on
        self.master.apply_fx_to_sound(key)
        # Play preview on change
        self.master.preview_sound(self.current_idx)

class SequenceEditorWindow(ctk.CTkToplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("SEQUENCE EDITOR (PIANO ROLL)")
        self.geometry("820x520")
        self.resizable(False, False)
        self.master = master
        self.setup_ui()
        self.update_sync_status()

    def update_sync_status(self):
        if self.winfo_exists():
            if self.master.is_playing:
                self.play_btn.configure(text="⏸ PAUSE", fg_color="#cc3333")
            else:
                self.play_btn.configure(text="▶ PLAY", fg_color="#2d8e4f")
            self.after(100, self.update_sync_status)

    def setup_ui(self):
        self.configure(fg_color="#121212")
        
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", padx=20, pady=10)
        
        ctk.CTkLabel(top_bar, text="SEQUENCE:").pack(side="left")
        
        # Combo Box for selecting sequences
        lib_names = ["[+ NUEVA SECUENCIA]"] + list(self.master.sequence_library.keys())
        self.name_combo = ctk.CTkComboBox(top_bar, values=lib_names, width=200, command=self.on_sequence_select)
        self.name_combo.set(self.master.active_sequence.name)
        self.name_combo.pack(side="left", padx=10)
        
        ctk.CTkButton(top_bar, text="SAVE TO LIBRARY", fg_color="#2d8e4f", command=self.save_sequence).pack(side="left", padx=5)
        self.play_btn = ctk.CTkButton(top_bar, text="PLAY", fg_color="#1f538d", command=self.master.toggle_play)
        self.play_btn.pack(side="left", padx=5)

        self.grid_container = ctk.CTkFrame(self, fg_color="#121212")
        self.grid_container.pack(fill="both", expand=True, padx=20)

        self.step_buttons = []
        for i in range(12):
            row_buttons = []
            row_frame = ctk.CTkFrame(self.grid_container, fg_color="transparent")
            row_frame.pack(fill="x", pady=1)
            
            lbl = ctk.CTkButton(row_frame, text=self.master.instrument_names[i], width=90, height=30, fg_color="#333", command=lambda idx=i: self.master.preview_sound(idx))
            lbl.pack(side="left", padx=(0, 5))
            
            for j in range(16):
                bg = "#2a2a2a" if (j // 4) % 2 == 0 else "#222222"
                btn = ctk.CTkButton(row_frame, text="", width=40, height=30, corner_radius=2, fg_color=bg, border_width=0, command=lambda r=i, c=j: self.toggle_step(r, c))
                btn.pack(side="left", padx=1)
                row_buttons.append(btn)
            self.step_buttons.append(row_buttons)
        
        self.refresh_grid()

    def toggle_step(self, r, c):
        self.master.active_sequence.patterns[r][c] = 1 - self.master.active_sequence.patterns[r][c]
        self.update_button_visual(r, c, c == self.master.current_step)
        if self.master.active_sequence.patterns[r][c] == 1:
            self.master.preview_sound(r)

    def update_button_visual(self, r, c, current):
        active = self.master.active_sequence.patterns[r][c] == 1
        if active:
            color = "#5cacee" if current else "#1f538d"
            border = 2 if current else 0
        else:
            color = "#666666" if current else ("#2a2a2a" if (c // 4) % 2 == 0 else "#222222")
            border = 1 if current else 0
        self.step_buttons[r][c].configure(fg_color=color, border_width=border, border_color="white")

    def refresh_grid(self, columns=None):
        """Refreshes the grid. If columns is a list, only refreshes those columns."""
        cols_to_refresh = columns if columns is not None else range(16)
        for r in range(12):
            for c in cols_to_refresh:
                if 0 <= c < 16:
                    self.update_button_visual(r, c, c == self.master.current_step)

    def on_sequence_select(self, val):
        if val == "[+ NUEVA SECUENCIA]":
            new_name = self.generate_random_name()
            self.master.active_sequence.name = new_name
            self.master.active_sequence.patterns = [[0 for _ in range(16)] for _ in range(12)]
            self.name_combo.set(new_name)
        elif val in self.master.sequence_library:
            self.master.active_sequence.name = val
            self.master.active_sequence.patterns = [row[:] for row in self.master.sequence_library[val]]
        
        self.refresh_grid()

    def generate_random_name(self):
        vowels = "aeiou"
        consonants = "bcdfgjklmnpqrstvwxyz"
        
        def make_syllable():
            return random.choice(consonants) + random.choice(vowels)
        
        base_name = "".join([make_syllable() for _ in range(3)]) # 3 syllables
        
        # Avoid duplicates
        final_name = base_name
        count = 1
        while final_name in self.master.sequence_library:
            final_name = f"{base_name}_{count}"
            count += 1
            
        return final_name

    def update_combo_values(self):
        names = ["[+ NUEVA SECUENCIA]"] + list(self.master.sequence_library.keys())
        self.name_combo.configure(values=names)

    def save_sequence(self):
        new_name = self.name_combo.get()
        if new_name == "[+ NUEVA SECUENCIA]": 
            new_name = self.generate_random_name()
            self.name_combo.set(new_name)
            
        self.master.active_sequence.name = new_name
        self.master.sequence_library[new_name] = [row[:] for row in self.master.active_sequence.patterns]
        self.master.update_launcher_combos()
        self.update_combo_values()
        print(f"Sequence '{new_name}' saved.")

class PatternArrangerWindow(ctk.CTkToplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("SEQUENCE LAUNCHER")
        self.geometry("800x600")
        self.master = master
        self.setup_ui()

    def setup_ui(self):
        self.configure(fg_color="#050505")
        
        # Neon Color Palette for columns
        self.neon_colors = ["#00f5ff", "#ff00ff", "#39ff14", "#ffff00"]
        self.bg_colors = ["#003335", "#350035", "#103500", "#353500"]

        # Header with sleek neon glass look
        header = ctk.CTkFrame(self, fg_color="#111", height=70, corner_radius=0)
        header.pack(fill="x", side="top", pady=(0, 10))
        
        ctk.CTkLabel(header, text="NEON GROOVE MACHINE", 
                     font=ctk.CTkFont(family="Orbitron", size=20, weight="bold"), 
                     text_color="#00f5ff").pack(side="left", padx=25)

        # Global Transport
        self.master_play = ctk.CTkButton(header, text="▶ PLAY", fg_color="#1f1f1f", 
                                       hover_color="#2d8e4f", border_width=1, border_color="#00f5ff",
                                       width=100, command=self.master.toggle_play)
        self.master_play.pack(side="left", padx=10)
        
        # BPM Control
        ctk.CTkLabel(header, text="TEMPO:", font=ctk.CTkFont(size=10)).pack(side="left", padx=(15, 5))
        self.bpm_slider = ctk.CTkSlider(header, from_=40, to=240, width=120, 
                                       button_color="#00f5ff", progress_color="#00f5ff",
                                       command=self.master.update_bpm_from_arranger)
        self.bpm_slider.set(self.master.bpm)
        self.bpm_slider.pack(side="left", padx=5)
        
        self.bpm_label = ctk.CTkLabel(header, text=f"{self.master.bpm} BPM", font=ctk.CTkFont(weight="bold"))
        self.bpm_label.pack(side="left", padx=5)

        ctk.CTkButton(header, text="STOP", fg_color="#222", hover_color="#cc3333", 
                     width=80, command=self.master.stop_playback).pack(side="right", padx=25)

        # Performance Grid (Groovepad Style)
        self.slots_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.slots_frame.pack(fill="both", expand=True, padx=15, pady=5)
        
        self.pads = []
        self.combos = []
        self.pad_containers = []
        
        for i in range(12): 
            r, c = i // 4, i % 4
            neon = self.neon_colors[c]
            base_bg = self.bg_colors[c]
            
            slot_container = ctk.CTkFrame(self.slots_frame, fg_color="#111", corner_radius=12, 
                                        border_width=1, border_color="#222")
            slot_container.grid(row=r, column=c, padx=6, pady=6, sticky="nsew")
            self.slots_frame.grid_columnconfigure(c, weight=1)
            self.slots_frame.grid_rowconfigure(r, weight=1)
            self.pad_containers.append(slot_container)
            
            # Sequence selector (mini-menu)
            cb = ctk.CTkComboBox(slot_container, values=list(self.master.sequence_library.keys()), 
                                 height=22, font=ctk.CTkFont(size=10), fg_color="#000", 
                                 border_color="#333", button_color="#222",
                                 command=lambda val, idx=i: self.on_combo_change(idx, val))
            cb.set(self.master.arranger_assignments[i])
            cb.pack(fill="x", padx=10, pady=(8, 4))
            self.combos.append(cb)
            
            # Dynamic Neon Pad
            pad = ctk.CTkButton(slot_container, text=f"LOOP {i+1}", 
                               font=ctk.CTkFont(size=13, weight="bold"),
                               fg_color=base_bg, hover_color="#444",
                               text_color=neon,
                               height=100, corner_radius=8,
                               command=lambda idx=i: self.launch_slot(idx))
            pad.pack(fill="both", expand=True, padx=8, pady=(0, 8))
            self.pads.append(pad)

        self.update_arranger_status()

    def update_arranger_status(self):
        if self.winfo_exists():
            # Sync Transport visuals
            if self.master.is_playing:
                self.master_play.configure(text="⏸ PAUSE", text_color="#ff00ff", border_color="#ff00ff")
            else:
                self.master_play.configure(text="▶ PLAY", text_color="#00f5ff", border_color="#00f5ff")
            
            self.bpm_label.configure(text=f"{self.master.bpm} BPM")
            self.bpm_slider.set(self.master.bpm)
            
            active_name = self.master.active_sequence.name
            for i, cb in enumerate(self.combos):
                c = i % 4
                neon = self.neon_colors[c]
                base_bg = self.bg_colors[c]
                
                if cb.get() == active_name and self.master.is_playing:
                    # GLOW EFFECT: Inverse colors and thick neon border
                    self.pads[i].configure(fg_color=neon, text_color="#000")
                    self.pad_containers[i].configure(border_color=neon, border_width=3)
                else:
                    self.pads[i].configure(fg_color=base_bg, text_color=neon)
                    self.pad_containers[i].configure(border_color="#222", border_width=1)
            
            self.after(100, self.update_arranger_status)

    def launch_slot(self, idx):
        seq_name = self.combos[idx].get()
        if seq_name in self.master.sequence_library:
            self.master.active_sequence.name = seq_name
            self.master.active_sequence.patterns = [row[:] for row in self.master.sequence_library[seq_name]]
            
            if hasattr(self.master, "seq_editor") and self.master.seq_editor and self.master.seq_editor.winfo_exists():
                self.master.seq_editor.refresh_grid()
                self.master.seq_editor.name_combo.set(seq_name)
            
            if not self.master.is_playing:
                self.master.toggle_play()

    def on_combo_change(self, idx, val):
        self.master.arranger_assignments[idx] = val

# --- MAIN APP ---

class SequencerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("PRO AUDIO SUITE")
        self.geometry("400x500")
        
        # State
        self.sound_keys = [
            "kick.wav", "snare.wav", "hihat_closed.wav", "hihat_open.wav",
            "clap.wav", "rimshot.wav", "tom_low.wav", "tom_mid.wav",
            "tom_high.wav", "cowbell.wav", "shaker.wav", "crash.wav"
        ]
        self.instrument_names = ["KICK", "SNARE", "CHH", "OHH", "CLAP", "RIM", "TOM L", "TOM M", "TOM H", "COW", "SHAKE", "CRASH"]
        
        self.raw_sounds = {}
        self.sounds = {}
        self.instr_settings = {k: InstrumentSettings() for k in self.sound_keys}
        
        self.sequence_library = {"Default": [[0 for _ in range(16)] for _ in range(12)]}
        self.active_sequence = Sequence("variante")
        self.arranger_assignments = ["Default"] * 12 # Preserves pad assignments
        
        self.bpm = 120
        self.is_playing = False
        self.current_step = -1
        
        self.load_initial_resources()
        self.setup_main_menu()
        
        self.seq_thread = threading.Thread(target=self.run_sequencer, daemon=True)
        self.seq_thread.start()

        # Auto-load check
        self.after(500, self.check_auto_load)
        
        # Close Protocol
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

    def check_auto_load(self):
        autosave_dir = os.path.join(os.getcwd(), "autosave_project")
        if os.path.exists(os.path.join(autosave_dir, "project.json")):
            if messagebox.askyesno("Auto-Load", "Would you like to load the last project automatically saved?"):
                self.load_project(specific_path=autosave_dir)

    def on_closing(self):
        self.save_project(auto=True)
        self.destroy()

    def load_initial_resources(self):
        base_path = os.path.dirname(os.path.abspath(__file__))
        sounds_dir = os.path.join(base_path, "sounds")
        for sf in self.sound_keys:
            path = os.path.join(sounds_dir, sf)
            if os.path.exists(path):
                with wave.open(path, 'rb') as f:
                    params = f.getparams()
                    frames = f.readframes(params.nframes)
                    audio_data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32767.0
                    self.raw_sounds[sf] = audio_data
                self.apply_fx_to_sound(sf)

    def apply_fx_to_sound(self, key):
        if key not in self.raw_sounds: return
        data = np.copy(self.raw_sounds[key])
        s = self.instr_settings[key]
        
        # Envelope
        data = audio_effects.apply_adsr(data, attack=s.attack, decay=s.decay, sustain=s.sustain, release=s.release)
        
        # FX
        if s.fx["dist"]: data = audio_effects.apply_distortion(data)
        if s.fx["chorus"]: data = audio_effects.apply_chorus(data)
        if s.fx["filter"]: data = audio_effects.apply_lowpass(data)
        if s.fx["delay"]: data = audio_effects.apply_delay(data)
        if s.fx["echo"]: data = audio_effects.apply_echo(data)
        
        pcm = (data * 32767.0).astype(np.int16)
        try:
            self.sounds[key] = pygame.sndarray.make_sound(pcm)
        except:
            self.sounds[key] = pygame.sndarray.make_sound(np.column_stack((pcm, pcm)))

    def setup_main_menu(self):
        self.configure(fg_color="#121212")
        ctk.CTkLabel(self, text="AUDIO SUITE HUB", font=ctk.CTkFont(size=26, weight="bold"), text_color="#5cacee").pack(pady=30)
        
        btns = [
            ("INSTRUMENT CONTROLLER", "#1f538d", self.open_instr_ctrl),
            ("SEQUENCE EDITOR", "#2d8e4f", self.open_seq_editor),
            ("PATTERN LAUNCHER", "#8a2be2", self.open_launcher)
        ]
        
        for text, color, cmd in btns:
            ctk.CTkButton(self, text=text, fg_color=color, height=60, font=ctk.CTkFont(size=14, weight="bold"), command=cmd).pack(pady=10, padx=40, fill="x")

        # Global Session Controls
        ctk.CTkButton(self, text="LOAD PROJECT", fg_color="#444", command=self.load_project).pack(pady=(20, 5), padx=40, fill="x")
        ctk.CTkButton(self, text="SAVE PROJECT AS...", fg_color="#d4af37", text_color="black", font=ctk.CTkFont(weight="bold"), 
                     command=self.save_project).pack(pady=5, padx=40, fill="x")

    def open_instr_ctrl(self):
        InstrumentControlWindow(self)

    def open_seq_editor(self):
        self.seq_editor = SequenceEditorWindow(self)

    def open_launcher(self):
        self.arranger = PatternArrangerWindow(self)

    def update_bpm_from_arranger(self, val):
        self.bpm = int(val)

    def update_launcher_combos(self):
        # Update Arranger combos
        if hasattr(self, "arranger") and self.arranger.winfo_exists():
            names = list(self.sequence_library.keys())
            for i, cb in enumerate(self.arranger.combos):
                current = cb.get()
                cb.configure(values=names)
                if current in names:
                    cb.set(current)
                else:
                    cb.set(self.arranger_assignments[i])
        
        # Update Sequence Editor combo
        if hasattr(self, "seq_editor") and self.seq_editor and self.seq_editor.winfo_exists():
            self.seq_editor.update_combo_values()

    def preview_sound(self, idx):
        key = self.sound_keys[idx]
        if key in self.sounds:
            self.sounds[key].stop()
            self.sounds[key].play()

    def toggle_play(self):
        self.is_playing = not self.is_playing
        logging.info("Secuenciador: %s", "INICIADO" if self.is_playing else "DETENIDO")

    def stop_playback(self):
        self.is_playing = False
        self.current_step = -1
        logging.info("Reproduccion detenida")

    def run_sequencer(self):
        while True:
            if self.is_playing:
                next_step = (self.current_step + 1) % 16
                prev_step = self.current_step
                self.current_step = next_step
                
                for i in range(12):
                    if self.active_sequence.patterns[i][next_step] == 1:
                        key = self.sound_keys[i]
                        if key in self.sounds:
                            self.sounds[key].play()
                
                if hasattr(self, "seq_editor") and self.seq_editor and self.seq_editor.winfo_exists():
                    # Optimization: Only refresh the column that was active and the new active one
                    try:
                        self.after(0, lambda p=prev_step, n=next_step: 
                                   self.seq_editor.refresh_grid([p, n]) if self.seq_editor and self.seq_editor.winfo_exists() else None)
                    except:
                        pass
                
                time.sleep((60.0 / self.bpm) / 4.0)
            else:
                time.sleep(0.1)

    def save_project(self, auto=False):
        if auto:
            project_path = os.path.join(os.getcwd(), "autosave_project")
        else:
            # Use askdirectory to allow picking existing folders or creating new ones
            project_path = fd.askdirectory(title="Select or Create Project Folder")
            if not project_path: return
            
            # If folder is not empty and has a project.json, confirm overwrite
            if os.path.exists(os.path.join(project_path, "project.json")):
                if not messagebox.askyesno("Overwrite", "This folder already contains a project. Overwrite?"):
                    return
        
        try:
            # Sync assignments from UI if open before saving
            if hasattr(self, "arranger") and self.arranger.winfo_exists():
                for i, cb in enumerate(self.arranger.combos):
                    self.arranger_assignments[i] = cb.get()

            os.makedirs(project_path, exist_ok=True)
            
            # Save Project JSON
            data = {
                "library": self.sequence_library,
                "active_sequence": {
                    "name": self.active_sequence.name,
                    "patterns": self.active_sequence.patterns
                },
                "arranger_assignments": self.arranger_assignments,
                "bpm": self.bpm,
                "instrument_settings": {k: v.to_dict() for k, v in self.instr_settings.items()}
            }
            
            # Explicitly overwrite the JSON
            with open(os.path.join(project_path, "project.json"), 'w') as f:
                json.dump(data, f, indent=4)
            
            # Copy sounds to the project folder for portability
            base_dir = os.path.dirname(os.path.abspath(__file__))
            orig_sounds = os.path.join(base_dir, "sounds")
            dest_sounds = os.path.join(project_path, "sounds")
            
            if os.path.exists(orig_sounds):
                try:
                    if os.path.exists(dest_sounds):
                        shutil.rmtree(dest_sounds, ignore_errors=True)
                    shutil.copytree(orig_sounds, dest_sounds, dirs_exist_ok=True)
                except:
                    pass # Continue even if sounds fail to copy
            
            logging.info("Proyecto guardado: %s", project_path)
            if not auto:
                print(f"Project saved to folder: {project_path}")
                messagebox.showinfo("Success", f"Project saved to:\n{project_path}")
        except Exception as e:
            logging.error("Error guardando proyecto en %s: %s", project_path, e)
            if not auto:
                messagebox.showerror("Error", f"Failed to save project: {e}")

    def load_project(self, specific_path=None):
        if specific_path:
            project_dir = specific_path
        else:
            project_dir = fd.askdirectory(title="Select Project Folder")
        
        if not project_dir: return
        
        json_path = os.path.join(project_dir, "project.json")
        if not os.path.exists(json_path):
            messagebox.showerror("Error", "No project.json found in this folder.")
            return
            
        try:
            with open(json_path, 'r') as f:
                data = json.load(f)
                self.sequence_library = data.get("library", {})
                self.bpm = data.get("bpm", 120)
                self.arranger_assignments = data.get("arranger_assignments", ["Default"] * 12)
                
                # Restore Active Sequence
                act_seq = data.get("active_sequence")
                if act_seq:
                    self.active_sequence.name = act_seq.get("name", "Loaded Seq")
                    self.active_sequence.patterns = act_seq.get("patterns", [[0]*16 for _ in range(12)])
                
                # Load instrument settings
                instr_data = data.get("instrument_settings", {})
                for k, settings_dict in instr_data.items():
                    if k in self.instr_settings:
                        self.instr_settings[k].from_dict(settings_dict)
                        self.apply_fx_to_sound(k)
                
                self.update_launcher_combos()
                
                # Refresh Arranger if open
                if hasattr(self, "arranger") and self.arranger.winfo_exists():
                    for i, cb in enumerate(self.arranger.combos):
                        cb.set(self.arranger_assignments[i])
                
                # Refresh UI if windows are open
                if hasattr(self, "seq_editor") and self.seq_editor and self.seq_editor.winfo_exists():
                    self.seq_editor.update_combo_values()
                    self.seq_editor.refresh_grid()
                    self.seq_editor.name_combo.set(self.active_sequence.name)

                print(f"Project loaded from {project_dir}")
                logging.info("Proyecto cargado: %s", project_dir)
                messagebox.showinfo("Success", "Project loaded successfully.")
        except Exception as e:
            logging.error("Error cargando proyecto %s: %s", project_dir, e)
            messagebox.showerror("Error", f"Failed to load project: {e}")

if __name__ == "__main__":
    app = SequencerApp()
    app.mainloop()
