# File Renamer

Python GUI application to rename files in batch (tkinter).

## Features

- Open a folder with **Browse** or drag/drop files and folders from Explorer (DnD).
- Optional recursive list (**Subfolders**) with relative paths.
- Check **Directories** to rename folders instead of files.
- File filter by wildcards (`*.txt`, `*Compilado*`, `ANALISIS\*.htm`) + **Update** button.
- **Select All**, **Deselect All**, **Clear** and inline editing (double click).
- Context menu with app actions.
- Find/Replace, Prefix/Suffix, Numbering, extension change and **Case** combo (Original/UPPERCASE/lowercase/Title Case/Sentence case).
- Presets and recent folders.
- **Preview**, **Rename** and **Undo** (generates `undo_rename.bat`).
- EXE generated with `csc.exe` that embeds `FileRenamer.py` (`FileRenamer.exe` / `FileRenamer-csc.exe`); requires Python installed in the PATH.
- `FileRenamer.log` in the project folder logs errors and is reset on every launch.

## Requirements

- Python 3.x (tkinter included).
- `tkinterdnd2` for drag-and-drop (optional; without it the app works but without DnD).

## Install

Run `instalar-dependencias.bat` or `pip install -r requirements.txt`.

## Usage

- `python FileRenamer.py`
- or run `FileRenamer.exe` / `FileRenamer-csc.exe` (needs Python in the PATH).

Then: choose/drag a folder, adjust options, use **Preview** and **Rename**.

## License

MIT
