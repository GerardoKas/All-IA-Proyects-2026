# Py-Save-Full-WebPage

Saves complete web pages into **a single self-contained HTML file**: all the CSS, JavaScript and images are embedded inline (base64 data URIs), so the file works offline without external dependencies.

## Features

- Downloads web pages by URL (http/https) and local files (`.html`, `file://` or Windows paths)
- Option to keep the modification date of the original file (local pages)
- Configurable suffix for the output file name (e.g. `-Compiled`)
- Embeds external stylesheets as inline `<style>` and rewrites the `url(...)` in the CSS
- Embeds external scripts as inline `<script>`
- Converts images (`<img>`, inline styles, videos, audio) to data URIs
- 15 MB per-resource limit to avoid gigantic files
- Graphical user interface (GUI) with tkinter: file picker, progress bar and settings persistence
- Settings are saved in `settings.json` next to the executable (URL, output path and window geometry)

## Requirements

- Python 3.10+
- Dependencies: `requests`, `beautifulsoup4`, `lxml` (see `requirements.txt`)

## Installation

Option 1 — automatic script (Windows):

```
dependencies-installer.bat
```

Option 2 — manual:

```
pip install -r requirements.txt
```

## Usage

### Graphical interface

```
python save_webpage_gui.py
```

1. Enter a URL (`https://example.com`) or choose a local file with **Browse...**
2. Choose where to save the result (defaults to `pagina.html`)
3. Press **Generate**

### Command line

```
python save_webpage.py [--keep-date] [--suffix TEXT] <url_or_local_file> [output.html]
```

- `--keep-date` (or `-k`): copies the modification date of the original file to the generated HTML (local pages only)
- `--suffix` (or `-s`): text appended to the file name before the extension, e.g. `--suffix "-Compiled"` generates `pagina-Compiled.html`
- `--same-name`: keeps the name and path of the original file (local pages only); the suffix is appended to that name
- `--delete-original` (or `-d`): sends the original file to the TRASH after saving (local pages only)

Examples:

```
python save_webpage.py https://ejemplo.com pagina.html
python save_webpage.py --keep-date C:\MisWebs\index.html pagina.html
python save_webpage.py --suffix "-Compilado" ./mi_pagina.html
```

## Project structure

| File | Description |
|---|---|
| `save_webpage.py` | Main logic: downloading and rewriting resources |
| `save_webpage_gui.py` | tkinter graphical interface |
| `requirements.txt` | Python dependencies |
| `dependencies-installer.bat` | Automatic dependency installer (Windows) |
| `abrir_paginas_guardadas.bat` | Batch-processes the saved pages (`*_files`/`*_archivos`): generates `-Compiled` versions and optionally deletes the originals |
| `settings.json` | Settings saved by the GUI (generated automatically) |

## Notes

- The output format is a single HTML with embedded resources (practical equivalent of MHT, but more compatible).
- Resources that cannot be downloaded (blocked, too large, etc.) keep their original URL.
- To package the GUI into an `.exe`: `pip install pyinstaller` and `pyinstaller --onefile --windowed save_webpage_gui.py` (settings will be saved next to the `.exe`).
