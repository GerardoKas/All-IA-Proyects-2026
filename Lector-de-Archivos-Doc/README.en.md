# .doc file reader

Viewer for old Word documents (`.doc`) with text extraction and save as `.txt`.

![.doc reader](screenshot.png)

## Requirements

- Python 3.8+ with `tkinter`
- `tkinterdnd2` for drag and drop
- To extract the text: Microsoft Word (via `pywin32`) or LibreOffice (`soffice`)

## Installation

```bat
instalar-dependencias.bat
```

## Usage

- Executable: `LectorDoc.exe`
- Script: `python gui_doc.py`
- CLI: `python leer_doc.py archivo.doc [salida.txt]`

The GUI lets you open a `.doc`, view it on screen and save it as text. It also accepts files dragged onto the window.

## Files

| File | Description |
|---|---|
| `gui_doc.py` | tkinter graphical interface with drag & drop |
| `leer_doc.py` | Text extraction via Word COM or LibreOffice |
| `LectorDoc.exe` | Launcher executable |
| `App.ico` | Application icon |
| `requirements.txt` | Python dependencies |
