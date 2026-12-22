# PDF Editor

Desktop PDF editor with a tkinter interface: page thumbnails, page deletion/reordering, bookmarks, merging and OCR of pages without text.

## Features

- Thumbnail view of all pages
- Selection/deletion/reordering of pages
- Bookmarks and document metadata
- Drag and drop of PDF files
- OCR of scanned pages with Windows.Media.Ocr (Windows 10/11 only)
- Persistent configuration in `settings.json`
- Application log in `pdf_editor.log`

## Requirements

- Python 3.8+ with `tkinter`
- `PyPDF2`, `Pillow`, `pdf2image`, `ttkwidgets`, `tkinterdnd2`
- `pymupdf` (optional, recommended)
- Poppler (`pdftoppm`/`pdfinfo`) for thumbnails via `pdf2image`
- Windows 10/11 for the OCR feature

## Installation

```bat
instalar-dependencias.bat
```

## Usage

- Executable: `PDF Editor.exe`
- Script: `python pdf_editor.py`

The configuration and log are saved in the application folder.

## Files

| File | Description |
|---|---|
| `pdf_editor.py` | Main application |
| `settings.json` | App configuration |
| `PDF Editor.exe` | Executable |
| `pdf_editor.ico` | Application icon |
| `requirements.txt` | Dependencies |
