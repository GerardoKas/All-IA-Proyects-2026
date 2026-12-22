# File + Dir Compare

File and folder comparison utilities with a tkinter interface and a CLI comparator.

![File + Dir Compare](screenshot.png)

## Tools

- `FileCompare.exe` / `file_compare_gui.py`: compares two text files and shows a unified or contextual diff.
- `DirectoryCompare.exe` / `dir_compare_gui.py`: compares two folders recursively, detects files only on one side or different, and allows viewing the diff.
- `file_compare.py`: CLI comparator with exit codes (`0` identical, `1` different, `2` error).

## Requirements

Python standard library only (`tkinter` included).

## Installation

```bat
instalar-dependencias.bat
```

## Usage

- Files GUI: `FileCompare.exe` or `python file_compare_gui.py`
- Folders GUI: `DirectoryCompare.exe` or `python dir_compare_gui.py`
- CLI: `python file_compare.py archivo_a archivo_b --unified --ignore-whitespace`

## Files

| File | Description |
|---|---|
| `file_compare_gui.py` | File comparison GUI |
| `dir_compare_gui.py` | Folder comparison GUI |
| `file_compare.py` | CLI comparator |
| `FileCompare.exe` | Files GUI executable |
| `DirectoryCompare.exe` | Folders GUI executable |
| `App.ico` | Application icon |
