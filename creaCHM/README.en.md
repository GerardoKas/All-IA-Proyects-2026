# creaCHM

Generates **CHM** help files (HTML Help) from a folder with HTML documents and images, using HTML Help Workshop (`hhc.exe`).

![creaCHM](screenshot.png)

## Features

- Graphical interface (tkinter) and command-line mode.
- Hierarchical tree in the index (TOC) based on the folder structure; folders are shown with their name and are not linkable (prevents `hhc` from duplicating the name of the first child file).
- Selection of HTML files to include/exclude with lists.
- Alphabetical index (`.hhk`), configurable start topic and language (`Language=` in the `.hhp`).
- Options: no titles (use filename), verbose, project only, remove `<a>` links and/or JavaScript, and strip `target` attributes from links (`target="_blank"` doesn't work in the CHM viewer; enabled by default, can be disabled with `--conservar-target`).
- Optional sanitization: copies the site to a staging folder (`_creachm_build`) and cleans links/scripts before compiling.
- Correct XML/INI escaping in titles and paths; charset detection (`charset=` of the HTML) to avoid corrupting accents.
- Validation of UNC paths (input and output), warning for names not representable in CP1252, and real return code from `hhc.exe` (returns 1 on success).
- Drag & drop of folders/HTML files (requires `tkinterdnd2`; without it the app works the same) and context menu in the lists.
- Configurable size and position of the CHM viewer window (640×480 by default in the upper-left corner), saved in `config.json`.
- `config.json` and `creachm.log` are saved in the application folder.

## Requirements

- Python 3.x (tkinter included).
- HTML Help Workshop (`hhc.exe`) to compile; without it only the `.hhp/.hhc/.hhk` project is generated.
- `tkinterdnd2` (optional) for drag & drop: see `instalar-dependencias.bat`.

## Installing dependencies

Run `instalar-dependencias.bat` or:

```
pip install -r requirements.txt
```

## Usage

### Executable

Double-click `creaCHM.exe`. The launcher extracts `creachm.py` to `%TEMP%\creaCHM`, looks for `pythonw.exe`/`python.exe` in the PATH and runs the GUI. `config.json` and `creachm.log` are saved next to the EXE (`CREACHM_APP_DIR` variable). The app icon is `creaCHM.ico` (embedded with `/win32icon` when compiling).

### Graphical interface

```
python creachm.py
```

1. Click **Load** after choosing the HTML folder (or drag the folder into the window).
2. Move files between **Included** and **Excluded** if desired (right-click for more options).
3. Choose the `.chm` output, title, language, start topic and size/position of the viewer window (Width, Height, X, Y).
4. Click **Generate CHM**. **Stop** cancels the operation.

### Command line

```
python creachm.py CARPETA -o SALIDA.chm [opciones]
```

Options:

| Option | Description |
|---|---|
| `--language` | Language code, e.g. `0x0C0A` (Spanish) |
| `--title` | Help file title |
| `--solo-proyecto` | Only generate `.hhp/.hhc/.hhk`, without compiling |
| `--sin-titulos` | Use filename instead of `<title>` |
| `--limite N` | Process only the first N HTML files |
| `--verbose` | Show progress |
| `--gui` | Open the graphical interface |
| `--eliminar-links` | Remove `<a>` tags leaving the text |
| `--eliminar-js` | Remove `<script>` and event handlers |
| `--conservar-target` | Do not strip `target="_blank"` from links (doesn't work in CHM) |
| `--window-width N` | Viewer window width (default 640) |
| `--window-height N` | Viewer window height (default 480) |
| `--window-x N` | Window X position (default 0) |
| `--window-y N` | Window Y position (default 0) |

## Generated files

- `project.hhp`, `project.hhc`, `project.hhk`: HTML Help project (in the input folder or in `_creachm_build` if sanitized).
- `config.json`: GUI settings (paths, title, language, options, included/excluded files, start topic and viewer window geometry `win_width`/`win_height`/`win_x`/`win_y`).
- `creachm.log`: log of startup, key actions and errors (reset on each run).

## Notes

- The `project.hhp/.hhc/.hhk` files and the `_creachm_build` folder are automatically excluded from the CHM content and are sent to the Recycle Bin after a successful compilation (in *Project only* mode they are kept because they are the result).
- The Recycle Bin is used when cleaning generated files; user data is never permanently deleted.
- File names/titles with characters outside CP1252 generate a warning: the HTML Help compiler is ANSI.
