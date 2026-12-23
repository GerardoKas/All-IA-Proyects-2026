import fnmatch
import json
import logging
import os
import sys
import tkinter as tk
import urllib.parse
import urllib.request
from tkinter import filedialog, messagebox, simpledialog, ttk

try:
    from tkinterdnd2 import COPY, DND_FILES, Tk as DnDTk
except ImportError:
    DnDTk = DND_FILES = COPY = None

APP_DIR = os.environ.get("APP_DIR") or os.environ.get("FILERENAMER_APP_DIR") or os.path.dirname(os.path.abspath(__file__))
PRESETS_FILE = os.path.join(APP_DIR, "presets.json")
RECENT_FOLDERS_FILE = os.path.join(APP_DIR, "recent_folders.json")
LOG_FILE = os.path.join(APP_DIR, "FileRenamer.log")
MAX_RECENT_FOLDERS = 10
DEFAULT_PRESET = "default"

try:
    logging.basicConfig(
        filename=LOG_FILE,
        filemode="w",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    _APP_STATE = {"fatal": False}

    def _excepthook(exc_type, exc_value, exc_tb):
        _APP_STATE["fatal"] = True
        logging.error("Uncaught exception", exc_info=(exc_type, exc_value, exc_tb))

    sys.excepthook = _excepthook
    logging.info("Aplicacion iniciada")

    import atexit as _atexit_app

    def _log_shutdown():
        modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
        logging.info("Aplicacion cerrada: %s", modo)

    _atexit_app.register(_log_shutdown)
except OSError:
    pass


class FileRenamerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("File Renamer")
        self.root.geometry("800x600")

        # State
        self.folder_path = tk.StringVar()
        self.presets = self._load_json(PRESETS_FILE, {})
        self.recent_folders = self._load_json(RECENT_FOLDERS_FILE, [])
        self.all_files = []

        # Rename options
        self.find_replace_var = tk.BooleanVar(value=True)
        self.prefix_suffix_var = tk.BooleanVar(value=True)
        self.numbering_var = tk.BooleanVar(value=True)
        self.extension_var = tk.BooleanVar(value=False)
        self.recursive_var = tk.BooleanVar(value=True)
        self.directories_var = tk.BooleanVar(value=False)

        # Inline editing state
        self.edit_entry = None
        self.edit_index = None
        self.drag_start_index = None
        self.anchor_index = None

        self._build_widgets()
        self._restore_default()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ------------------------------------------------------------------
    # JSON helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _load_json(path, default):
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                pass
        return default

    @staticmethod
    def _save_json(path, data):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)

    # ------------------------------------------------------------------
    # GUI construction
    # ------------------------------------------------------------------
    def _build_widgets(self):
        self._build_folder_bar()
        self._build_preset_bar()
        self._build_file_list()
        self._build_rename_options()
        self._build_action_bar()
        self._build_preview()
        self.status_var = tk.StringVar(value="Listo")
        status_bar = ttk.Label(self.root, textvariable=self.status_var,
                               relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        self._setup_dnd()

    def _build_folder_bar(self):
        frame = ttk.Frame(self.root)
        frame.pack(pady=5, padx=10, fill=tk.X)

        ttk.Label(frame, text="Folder:").pack(side=tk.LEFT)
        self.folder_combobox = ttk.Combobox(
            frame, textvariable=self.folder_path, width=50, values=self.recent_folders
        )
        self.folder_combobox.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        self.folder_combobox.bind("<<ComboboxSelected>>", lambda e: self.load_files())
        self.folder_combobox.bind("<Return>", lambda e: self.load_files())
        ttk.Button(frame, text="Browse", command=self.browse_folder).pack(side=tk.LEFT)

    def _build_preset_bar(self):
        frame = ttk.Frame(self.root)
        frame.pack(pady=5, padx=10, fill=tk.X)

        ttk.Label(frame, text="Preset:").pack(side=tk.LEFT)
        self.preset_combobox = ttk.Combobox(
            frame, values=list(self.presets.keys()), state="readonly", width=40
        )
        self.preset_combobox.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        self.preset_combobox.bind("<<ComboboxSelected>>", self.on_preset_select)
        ttk.Button(frame, text="Save Preset", command=self.save_preset).pack(side=tk.LEFT, padx=5)

    def _build_file_list(self):
        frame = ttk.Frame(self.root)
        frame.pack(pady=5, padx=10, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.file_listbox = tk.Listbox(
            frame, yscrollcommand=scrollbar.set, selectmode=tk.MULTIPLE
        )
        self.file_listbox.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.file_listbox.yview)

        filter_frame = ttk.Frame(frame)
        filter_frame.pack(fill=tk.X, pady=(0, 2))
        ttk.Label(filter_frame, text="Filter:").pack(side=tk.LEFT)
        self.filter_entry = ttk.Entry(filter_frame, width=30)
        self.filter_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        self.filter_entry.bind("<Return>", lambda event: self.apply_filter())
        ttk.Button(filter_frame, text="Update", command=self.apply_filter).pack(side=tk.LEFT, padx=5)

        buttons_frame = ttk.Frame(frame)
        buttons_frame.pack(fill=tk.X, pady=(2, 0))
        ttk.Button(buttons_frame, text="Select All", command=self.select_all).pack(side=tk.LEFT, padx=5)
        ttk.Button(buttons_frame, text="Deselect All", command=self.clear_selection).pack(side=tk.LEFT, padx=5)
        ttk.Button(buttons_frame, text="Clear", command=self.clear_list).pack(side=tk.LEFT, padx=5)
        ttk.Checkbutton(buttons_frame, text="Subfolders", variable=self.recursive_var, command=self.load_files).pack(side=tk.LEFT, padx=5)
        ttk.Checkbutton(buttons_frame, text="Directories", variable=self.directories_var, command=self.load_files).pack(side=tk.LEFT, padx=5)

        self.context_menu = tk.Menu(self.root, tearoff=0)
        self.context_menu.add_command(label="Select All", command=self.select_all)
        self.context_menu.add_command(label="Deselect All", command=self.clear_selection)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Preview", command=self.preview_rename)
        self.context_menu.add_command(label="Rename", command=self.apply_rename)
        self.context_menu.add_command(label="Undo", command=self.undo_rename)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Refresh", command=self.load_files)
        self.context_menu.add_command(label="Open Folder", command=self.open_folder)

        lb = self.file_listbox
        lb.bind("<Button-3>", self.show_context_menu)
        lb.bind("<Double-Button-1>", self.start_inline_edit)
        lb.bind("<ButtonPress-1>", self.on_listbox_press)
        lb.bind("<B1-Motion>", self.on_listbox_drag)
        lb.bind("<Shift-Button-1>", self.on_shift_click)

    def _build_rename_options(self):
        frame = ttk.LabelFrame(self.root, text="Rename Options")
        frame.pack(pady=5, padx=10, fill=tk.X)

        ttk.Checkbutton(frame, text="Find/Replace", variable=self.find_replace_var).grid(
            row=0, column=0, sticky=tk.W, padx=5, pady=2
        )

        ttk.Label(frame, text="Find:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        self.find_entry = ttk.Entry(frame, width=20)
        self.find_entry.grid(row=1, column=1, padx=5, pady=2)
        ttk.Label(frame, text="Replace:").grid(row=1, column=2, sticky=tk.W, padx=5, pady=2)
        self.replace_entry = ttk.Entry(frame, width=20)
        self.replace_entry.grid(row=1, column=3, padx=5, pady=2)

        ttk.Checkbutton(frame, text="Prefix/Suffix", variable=self.prefix_suffix_var).grid(
            row=2, column=0, sticky=tk.W, padx=5, pady=2
        )

        ttk.Label(frame, text="Prefix:").grid(row=3, column=0, sticky=tk.W, padx=5, pady=2)
        self.prefix_entry = ttk.Entry(frame, width=20)
        self.prefix_entry.grid(row=3, column=1, padx=5, pady=2)
        ttk.Label(frame, text="Suffix:").grid(row=3, column=2, sticky=tk.W, padx=5, pady=2)
        self.suffix_entry = ttk.Entry(frame, width=20)
        self.suffix_entry.grid(row=3, column=3, padx=5, pady=2)

        ttk.Checkbutton(frame, text="Numbering", variable=self.numbering_var).grid(
            row=4, column=0, sticky=tk.W, padx=5, pady=2
        )
        ttk.Label(frame, text="Start:").grid(row=5, column=0, sticky=tk.W, padx=5, pady=2)
        self.start_num_entry = ttk.Entry(frame, width=10)
        self.start_num_entry.grid(row=5, column=1, padx=5, pady=2, sticky=tk.W)
        self.start_num_entry.insert(0, "1")
        ttk.Label(frame, text="Digits:").grid(row=5, column=2, sticky=tk.W, padx=5, pady=2)
        self.digits_entry = ttk.Entry(frame, width=10)
        self.digits_entry.grid(row=5, column=3, padx=5, pady=2, sticky=tk.W)
        self.digits_entry.insert(0, "3")

        ttk.Checkbutton(frame, text="Nueva Extension", variable=self.extension_var).grid(
            row=6, column=0, sticky=tk.W, padx=5, pady=2
        )
        ttk.Label(frame, text="New Extension:").grid(row=6, column=1, sticky=tk.W, padx=5, pady=2)
        self.new_ext_entry = ttk.Entry(frame, width=10)
        self.new_ext_entry.grid(row=6, column=2, padx=5, pady=2, sticky=tk.W)

        ttk.Label(frame, text="Case:").grid(row=7, column=0, sticky=tk.W, padx=5, pady=2)
        self.case_combo = ttk.Combobox(
            frame,
            values=["Original", "UPPERCASE", "lowercase", "Title Case", "Sentence case"],
            state="readonly",
            width=18,
        )
        self.case_combo.grid(row=7, column=1, padx=5, pady=2, sticky=tk.W)
        self.case_combo.set("Original")

    def _build_action_bar(self):
        frame = ttk.Frame(self.root)
        frame.pack(pady=5, padx=10, fill=tk.X)

        ttk.Button(frame, text="Select All", command=self.select_all).pack(side=tk.LEFT, padx=5)
        ttk.Button(frame, text="Preview", command=self.preview_rename).pack(side=tk.LEFT, padx=5)
        ttk.Button(frame, text="Rename", command=self.apply_rename).pack(side=tk.LEFT, padx=5)
        ttk.Button(frame, text="Undo", command=self.undo_rename).pack(side=tk.LEFT, padx=5)

    def _build_preview(self):
        frame = ttk.LabelFrame(self.root, text="Preview Window")
        frame.pack(pady=5, padx=10, fill=tk.BOTH, expand=True)

        self.preview_treeview = ttk.Treeview(frame, columns=("Original", "New"), show="headings")
        self.preview_treeview.heading("Original", text="Original Name")
        self.preview_treeview.heading("New", text="New Name")
        self.preview_treeview.column("Original", width=200, stretch=True)
        self.preview_treeview.column("New", width=200, stretch=True)
        self.preview_treeview.pack(fill=tk.BOTH, expand=True)

    # ------------------------------------------------------------------
    # Folder / file list
    # ------------------------------------------------------------------
    def browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.folder_path.set(folder)
            self.load_files()

    def open_folder(self):
        folder = self.folder_path.get().strip()
        if folder and os.path.isdir(folder) and hasattr(os, "startfile"):
            os.startfile(folder)

    def load_files(self):
        folder = self.folder_path.get().strip()
        if not folder:
            self.cancel_inline_edit()
            self.all_files = []
            self.file_listbox.delete(0, tk.END)
            return
        if not os.path.isdir(folder):
            messagebox.showerror("Error", "Please select a valid folder")
            return

        self.add_recent_folder(folder)

        files = []
        if self.directories_var.get():
            for name in sorted(os.listdir(folder)):
                if os.path.isdir(os.path.join(folder, name)):
                    files.append(name)
        elif self.recursive_var.get():
            for root_dir, dirnames, filenames in os.walk(folder):
                dirnames.sort()
                for name in sorted(filenames):
                    files.append(os.path.relpath(os.path.join(root_dir, name), folder))
        else:
            for name in sorted(os.listdir(folder)):
                if os.path.isfile(os.path.join(folder, name)):
                    files.append(name)

        self.all_files = files
        self._populate_file_list()
        self.status_var.set(f"{len(self.all_files)} archivos cargados")
        logging.info("Archivos cargados de %s: %s", folder, len(files))

    def _matches_filter(self, item, pattern):
        name = os.path.basename(item)
        candidates = {
            item,
            name,
            item.replace("\\", "/"),
            name.replace("\\", "/"),
        }
        return any(fnmatch.fnmatch(candidate, pattern) for candidate in candidates)

    def _populate_file_list(self):
        self.cancel_inline_edit()
        self.file_listbox.delete(0, tk.END)
        pattern = self.filter_entry.get().strip() if hasattr(self, "filter_entry") else ""
        for item in self.all_files:
            if not pattern or self._matches_filter(item, pattern):
                self.file_listbox.insert(tk.END, item)

    def apply_filter(self):
        self._populate_file_list()

    def get_selected_files(self):
        return [self.file_listbox.get(i) for i in self.file_listbox.curselection()]

    def select_all(self):
        self.file_listbox.selection_set(0, tk.END)

    def clear_selection(self):
        self.file_listbox.selection_clear(0, tk.END)

    def clear_list(self):
        self.cancel_inline_edit()
        self.all_files = []
        self.file_listbox.delete(0, tk.END)

    # ------------------------------------------------------------------
    # Drag and drop
    # ------------------------------------------------------------------
    def _setup_dnd(self):
        if DnDTk is None or DND_FILES is None or COPY is None:
            return
        if not isinstance(self.root, DnDTk):
            return

        def register(widget):
            try:
                widget.drop_target_register(DND_FILES)
                widget.dnd_bind("<<DropPosition>>", lambda event: COPY)
                widget.dnd_bind("<<Drop>>", self.on_drop)
            except Exception:
                pass

        def walk(widget):
            register(widget)
            for child in widget.winfo_children():
                walk(child)

        walk(self.root)

    def _parse_drop_data(self, data):
        if not data:
            return []

        try:
            items = self.root.tk.splitlist(data)
        except Exception:
            items = [data]

        if isinstance(items, str):
            items = [items]

        paths = []
        for item in items:
            path = str(item).strip().strip("\"'").strip("{}")
            if not path:
                continue
            if path.lower().startswith("file://"):
                parsed = urllib.parse.urlparse(path)
                path = urllib.request.url2pathname(urllib.parse.unquote(parsed.path))
            paths.append(os.path.normpath(path))
        return paths

    def _select_filenames(self, names):
        self.file_listbox.selection_clear(0, tk.END)
        for i in range(self.file_listbox.size()):
            item = self.file_listbox.get(i)
            if item in names or os.path.basename(item) in names:
                self.file_listbox.selection_set(i)

    def on_drop(self, event):
        paths = self._parse_drop_data(getattr(event, "data", ""))
        directories = [path for path in paths if os.path.isdir(path)]
        files = [path for path in paths if os.path.isfile(path)]

        if directories:
            self.folder_path.set(directories[0])
            self.load_files()
        elif files:
            absolute_files = [os.path.abspath(path) for path in files]
            parents = {os.path.dirname(path) for path in absolute_files}
            folder = parents.pop() if len(parents) == 1 else os.path.dirname(absolute_files[0])
            wanted = {
                os.path.basename(path)
                for path in absolute_files
                if os.path.dirname(path) == folder
            }
            self.folder_path.set(folder)
            self.load_files()
            self._select_filenames(wanted)
        elif paths:
            messagebox.showerror("Error", "Los elementos soltados no son archivos ni carpetas válidos.")
        else:
            messagebox.showerror("Error", "No se recibieron archivos o carpetas válidos.")

        return COPY

    # ------------------------------------------------------------------
    # Listbox selection (click, drag, Shift range)
    # ------------------------------------------------------------------
    def show_context_menu(self, event):
        index = self.file_listbox.nearest(event.y)
        if index >= 0 and index not in self.file_listbox.curselection():
            self.file_listbox.selection_clear(0, tk.END)
            self.file_listbox.selection_set(index)
        try:
            self.context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.context_menu.grab_release()

    def on_listbox_press(self, event):
        index = self.file_listbox.nearest(event.y)
        self.drag_start_index = index
        if index >= 0 and not event.state & 0x0001:  # ignore if Shift held
            self.anchor_index = index

    def on_listbox_drag(self, event):
        if self.drag_start_index is None:
            return
        self._select_range(self.drag_start_index, self.file_listbox.nearest(event.y))

    def on_shift_click(self, event):
        index = self.file_listbox.nearest(event.y)
        if index < 0:
            return "break"
        self._select_range(self.anchor_index or 0, index)
        return "break"

    def _select_range(self, start, end):
        if start < 0 or end < 0:
            return
        start, end = sorted((start, end))
        self.file_listbox.selection_clear(0, tk.END)
        self.file_listbox.selection_set(start, end)

    # ------------------------------------------------------------------
    # Inline editing
    # ------------------------------------------------------------------
    def start_inline_edit(self, event):
        self.cancel_inline_edit()

        index = self.file_listbox.nearest(event.y)
        if index < 0:
            return

        bbox = self.file_listbox.bbox(index)
        if not bbox:
            return

        self.edit_index = index
        self.edit_entry = tk.Entry(self.file_listbox)
        self.edit_entry.insert(0, self.file_listbox.get(index))
        self.edit_entry.select_range(0, tk.END)
        self.edit_entry.place(x=bbox[0], y=bbox[1], width=bbox[2], height=bbox[3])
        self.edit_entry.bind("<Return>", self.finish_inline_edit)
        self.edit_entry.bind("<Escape>", lambda e: self.cancel_inline_edit())
        self.edit_entry.bind("<FocusOut>", lambda e: self.cancel_inline_edit())
        self.edit_entry.focus_set()

    def finish_inline_edit(self, event):
        if self.edit_entry and self.edit_index is not None:
            new_text = self.edit_entry.get().strip()
            if new_text:
                self.file_listbox.delete(self.edit_index)
                self.file_listbox.insert(self.edit_index, new_text)
        self.cancel_inline_edit()

    def cancel_inline_edit(self):
        if self.edit_entry:
            self.edit_entry.destroy()
        self.edit_entry = None
        self.edit_index = None

    # ------------------------------------------------------------------
    # Rename logic
    # ------------------------------------------------------------------
    def generate_new_name(self, filename, index):
        rel_dir, base_name = os.path.split(filename)
        name, ext = os.path.splitext(base_name)

        if self.find_replace_var.get():
            find = self.find_entry.get()
            if find:
                name = name.replace(find, self.replace_entry.get())

        if self.prefix_suffix_var.get():
            name = self.prefix_entry.get() + name + self.suffix_entry.get()

        if self.numbering_var.get():
            try:
                start = int(self.start_num_entry.get())
                digits = int(self.digits_entry.get())
                name += f"{start + index:0{digits}d}"
            except ValueError:
                pass

        if self.extension_var.get():
            new_ext = self.new_ext_entry.get().strip()
            if new_ext:
                ext = "." + new_ext.lstrip(".")

        case = self.case_combo.get()
        if case == "UPPERCASE":
            name = name.upper()
        elif case == "lowercase":
            name = name.lower()
        elif case == "Title Case":
            name = name.title()
        elif case == "Sentence case":
            name = name[:1].upper() + name[1:].lower() if name else name

        new_name = name + ext
        return os.path.join(rel_dir, new_name) if rel_dir else new_name

    def preview_rename(self):
        selected = self.get_selected_files()
        if not selected:
            messagebox.showwarning("Warning", "Please select files to rename")
            return

        self.preview_treeview.delete(*self.preview_treeview.get_children())
        for i, file in enumerate(selected):
            self.preview_treeview.insert("", tk.END, values=(file, self.generate_new_name(file, i)))

    def apply_rename(self):
        selected = self.get_selected_files()
        if not selected:
            messagebox.showwarning("Warning", "Please select files to rename")
            return

        if not messagebox.askyesno("Confirm", f"Rename {len(selected)} files?"):
            return

        folder = self.folder_path.get().strip()
        errors = []
        logging.info("Renombrado iniciado: %s archivos en %s", len(selected), folder)
        self.status_var.set(f"Renombrando {len(selected)} archivos...")
        self.root.update_idletasks()
        for i, file in enumerate(selected):
            try:
                os.rename(
                    os.path.join(folder, file),
                    os.path.join(folder, self.generate_new_name(file, i)),
                )
                self.status_var.set(f"Renombrando {i + 1}/{len(selected)}: {file}")
                self.root.update_idletasks()
            except OSError as e:
                errors.append(f"Error renaming {file}: {e}")
                logging.error("Error renombrando %s: %s", file, e)

        logging.info("Renombrado finalizado: %s archivos, %s errores", len(selected), len(errors))
        self.status_var.set(
            f"Renombrado completado: {len(selected) - len(errors)}/{len(selected)} archivos"
        )
        if errors:
            messagebox.showerror("Errors", "\n".join(errors))
        else:
            messagebox.showinfo("Success", "Files renamed successfully")
            self.save_default()
            self.load_files()

    def undo_rename(self):
        folder = self.folder_path.get().strip()
        if not folder or not os.path.isdir(folder):
            messagebox.showerror("Error", "Please select a valid folder")
            return

        selected = self.get_selected_files()
        if not selected:
            messagebox.showwarning("Warning", "Please select files to undo rename")
            return

        batch_path = os.path.join(folder, "undo_rename.bat")
        try:
            with open(batch_path, "w", encoding="utf-8") as batch_file:
                batch_file.write("@echo off\n")
                for i, file in enumerate(selected):
                    new_name = self.generate_new_name(file, i)
                    old_path = os.path.join(folder, new_name)
                    new_path = os.path.join(folder, file)
                    batch_file.write(f'move /Y "{old_path}" "{new_path}"\n')
            messagebox.showinfo("Success", f"Undo batch file created: {batch_path}")
        except OSError as e:
            messagebox.showerror("Error", f"Failed to create undo batch file: {e}")

    # ------------------------------------------------------------------
    # Presets
    # ------------------------------------------------------------------
    def _set_entry(self, entry, value):
        entry.delete(0, tk.END)
        entry.insert(0, value)

    def _get_preset_data(self):
        try:
            start_num = int(self.start_num_entry.get() or 1)
            digits = int(self.digits_entry.get() or 3)
        except ValueError:
            start_num, digits = 1, 3

        return {
            "find": self.find_entry.get(),
            "replace": self.replace_entry.get(),
            "prefix": self.prefix_entry.get(),
            "suffix": self.suffix_entry.get(),
            "start_num": start_num,
            "digits": digits,
            "find_replace": self.find_replace_var.get(),
            "prefix_suffix": self.prefix_suffix_var.get(),
            "numbering": self.numbering_var.get(),
            "new_ext": self.new_ext_entry.get(),
            "extension": self.extension_var.get(),
            "case": self.case_combo.get(),
            "folder": self.folder_path.get(),
        }

    def _apply_preset(self, preset):
        self._set_entry(self.find_entry, preset.get("find", ""))
        self._set_entry(self.replace_entry, preset.get("replace", ""))
        self._set_entry(self.prefix_entry, preset.get("prefix", ""))
        self._set_entry(self.suffix_entry, preset.get("suffix", ""))
        self._set_entry(self.start_num_entry, str(preset.get("start_num", 1)))
        self._set_entry(self.digits_entry, str(preset.get("digits", 3)))
        self._set_entry(self.new_ext_entry, preset.get("new_ext", ""))

        self.find_replace_var.set(preset.get("find_replace", True))
        self.prefix_suffix_var.set(preset.get("prefix_suffix", True))
        self.numbering_var.set(preset.get("numbering", True))
        self.extension_var.set(preset.get("extension", False))
        self.case_combo.set(preset.get("case", "Original"))

        folder = preset.get("folder")
        if folder:
            self.folder_path.set(folder)
            if os.path.isdir(folder):
                self.load_files()

    def on_preset_select(self, event):
        name = self.preset_combobox.get()
        if name in self.presets:
            self._apply_preset(self.presets[name])

    def save_preset(self):
        name = simpledialog.askstring("Save Preset", "Enter preset name:")
        if not name:
            return
        self.presets[name] = self._get_preset_data()
        self._save_json(PRESETS_FILE, self.presets)
        self.preset_combobox["values"] = list(self.presets.keys())

    def _save_default(self):
        self.presets[DEFAULT_PRESET] = self._get_preset_data()
        self._save_json(PRESETS_FILE, self.presets)
        self.preset_combobox["values"] = list(self.presets.keys())

    def _restore_default(self):
        if DEFAULT_PRESET in self.presets:
            self._apply_preset(self.presets[DEFAULT_PRESET])

    # ------------------------------------------------------------------
    # Recent folders
    # ------------------------------------------------------------------
    def add_recent_folder(self, folder):
        folder = folder.strip()
        if not folder:
            return
        if folder in self.recent_folders:
            self.recent_folders.remove(folder)
        self.recent_folders.insert(0, folder)
        self.recent_folders = self.recent_folders[:MAX_RECENT_FOLDERS]
        self._save_json(RECENT_FOLDERS_FILE, self.recent_folders)
        self.folder_combobox["values"] = self.recent_folders

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def on_close(self):
        self._save_default()
        self.root.destroy()


if __name__ == "__main__":
    root = None
    if DnDTk is not None:
        try:
            root = DnDTk()
        except Exception:
            root = None
    if root is None:
        root = tk.Tk()
    FileRenamerApp(root)
    root.mainloop()
