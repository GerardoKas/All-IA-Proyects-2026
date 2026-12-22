# My EPUB Reader By GCM

A simple, dependency-light EPUB reader for Windows built with Python and tkinter.

## Features

- Open `.epub` files via **File > Open EPUB** (`Ctrl+O`), command-line argument, or **drag and drop** onto the window
- Chapter navigation with **Prev / Next** buttons or **Left / Right** arrow keys
- Scroll with **mouse wheel**, **Up / Down** arrows, or **PgUp / PgDn**
- Table of contents sidebar (`Ctrl+T`)
- Bookmarks with save/restore per book (`Ctrl+B`)
- Adjustable font size (`Ctrl+` / `Ctrl-`)
- Cover image display (JPEG covers require Pillow; PNG/GIF work out of the box)

## Using the EXE

`My_EPUB_Reader_By_GCM.exe` has the Python code (`epub_reader.py`) embedded
inside it — you can distribute just this file. It does **not** include the
Python interpreter: it launches the script with the Python already installed
on the PC (it looks for `pythonw.exe`, `python.exe`, `pyw.exe` and `py.exe` on
the PATH, in that order).

On first run, if `epub_reader.py` is not next to the EXE, it is extracted
automatically (bookmarks and settings live next to it). If an `epub_reader.py`
already exists next to the EXE, that file is used instead — delete it to
refresh it from the embedded copy.

- Double-click the EXE to open the reader.
- You can also pass an EPUB directly:

```powershell
.\My_EPUB_Reader_By_GCM.exe "C:\path\to\book.epub"
```

Or drag an `.epub` file onto the reader window.

## Requirements

- Python 3.10+ installed (3.13 recommended) — required both for the EXE and to run from source
- Dependencies listed in `requirements.txt`:
  - `tkinterdnd2` for drag-and-drop support (optional — the app falls back gracefully without it)
  - `Pillow` for JPEG cover images

If Python is not installed, run `instalar_python.bat` first. Then install the
dependencies by double-clicking `instalar_dependencias.bat`, or manually:

```powershell
pip install -r requirements.txt
```

## Running from source

```powershell
python epub_reader.py
```

Or double-click `iniciar_reader.bat`.

You can also pass an EPUB directly:

```powershell
python epub_reader.py "C:\path\to\book.epub"
```

## Rebuilding the EXE

The build embeds `epub_reader.py` (gzip + Base64) into `embedded_script.cs`
and compiles `launcher.cs` with the .NET Framework compiler (`csc.exe`,
included in Windows). Double-click `compilar_exe.bat`, or run:

```powershell
powershell -ExecutionPolicy Bypass -File compilar_exe.ps1
```

## Keyboard shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+O` | Open EPUB |
| `Ctrl+B` | Add bookmark |
| `Ctrl+T` | Toggle table of contents |
| `Ctrl+` / `Ctrl-` | Increase / decrease font size |
| `Up` / `Down` | Scroll one line |
| `PgUp` / `PgDn` | Scroll one page |
| `Left` / `Right` | Previous / next chapter |
| Mouse wheel | Scroll |

## Notes

- Bookmarks are stored in `epub_bookmarks.json` next to the script/executable.
- EPUB files are parsed with the Python standard library only (they are ZIP archives of XHTML); no ebook-framework dependencies are required.
