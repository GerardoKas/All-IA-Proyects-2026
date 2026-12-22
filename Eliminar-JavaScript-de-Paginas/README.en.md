# Py-Eliminar-JavaScript-de-Paginas

A simple Python tool (CLI) to remove JavaScript from HTML files, plus a `.bat` that automatically finds all the `.html`/`.htm` files in a folder and passes them to the script.

## What it removes

- `<script>...</script>` tags (inline and with external `src`)
- Self-closing `<script ... />` tags
- Inline event attributes: `onclick`, `onload`, `onmouseover`, etc.
- `javascript:` URLs in `href`/`src` (they are replaced with `#`)

## Files

| File | Description |
|---|---|
| `remove_js.py` | Main CLI script |
| `limpiar_web.bat` | Recursively finds `.html`/`.htm` and cleans them in place |
| `dependencies-installer.bat` | Installs dependencies with pip |
| `requirements.txt` | Dependencies (none: it only uses the standard library) |

## Usage

### Option 1: Direct Python script

```bash
# Create archivo.sin-js.html next to the original
python remove_js.py pagina.html

# Overwrite the original file
python remove_js.py --in-place pagina.html

# Process a whole folder (recursive)
python remove_js.py --in-place --recursivo ./mi_sitio

# Multiple files
python remove_js.py --in-place a.html b.htm c.html
```

### Option 2: Batch file (double click)

Run `limpiar_web.bat`. It accepts an optional directory as a parameter:

```bat
limpiar_web.bat                      REM processes the folder of the .bat
limpiar_web.bat "C:\ruta\mi_sitio"   REM processes the indicated directory
```

It finds all the `.html`/`.htm` inside the directory (including subfolders) and modifies them directly in place.

> **Note:** the `.bat` modifies the original files. Make a backup before using it if you need to.

## Installing dependencies

The script does not need external libraries. Even so, you can run `dependencies-installer.bat` (or `pip install -r requirements.txt`) to get the environment ready.
