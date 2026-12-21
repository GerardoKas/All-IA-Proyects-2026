# File Renamer

Aplicación GUI en Python para renombrar archivos en lote (tkinter).

## Features

- Abrir carpeta con **Browse** o arrastrar/soltar archivos y carpetas desde el Explorador (DnD).
- Lista recursiva opcional (**Subfolders**) con rutas relativas.
- Check **Directories** para renombrar carpetas en vez de archivos.
- Filtro de archivos por comodines (`*.txt`, `*Compilado*`, `ANALISIS\*.htm`) + botón **Update**.
- **Select All**, **Deselect All**, **Clear** y edición inline (doble clic).
- Menú contextual con acciones de la app.
- Find/Replace, Prefix/Suffix, Numbering, cambio de extensión y combo **Case** (Original/UPPERCASE/lowercase/Title Case/Sentence case).
- Presets y carpetas recientes.
- **Preview**, **Rename** y **Undo** (genera `undo_rename.bat`).
- EXE generado con `csc.exe` que embebe `FileRenamer.py` (`FileRenamer.exe` / `FileRenamer-csc.exe`); requiere Python instalado en el PATH.
- `FileRenamer.log` en la carpeta del proyecto registra errores y se reinicia en cada apertura.

## Requirements

- Python 3.x (tkinter incluido).
- `tkinterdnd2` para drag-and-drop (opcional; sin él la app funciona pero sin DnD).

## Install

Ejecuta `instalar-dependencias.bat` o `pip install -r requirements.txt`.

## Usage

- `python FileRenamer.py`
- o ejecuta `FileRenamer.exe` / `FileRenamer-csc.exe` (necesita Python en el PATH).

Luego: elige/arrastra una carpeta, ajusta opciones, usa **Preview** y **Rename**.

## License

MIT
