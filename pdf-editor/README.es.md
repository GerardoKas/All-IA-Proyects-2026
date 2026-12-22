# PDF Editor

Editor de PDF de escritorio con interfaz tkinter: miniaturas de páginas, eliminación/ordenación de páginas, marcadores, fusión y OCR de páginas sin texto.

## Características

- Vista de miniaturas de todas las páginas
- Selección/eliminación/reordenación de páginas
- Marcadores y metadatos del documento
- Arrastrar y soltar archivos PDF
- OCR de páginas escaneadas con Windows.Media.Ocr (solo Windows 10/11)
- Configuración persistente en `settings.json`
- Log de la aplicación en `pdf_editor.log`

## Requisitos

- Python 3.8+ con `tkinter`
- `PyPDF2`, `Pillow`, `pdf2image`, `ttkwidgets`, `tkinterdnd2`
- `pymupdf` (opcional, recomendado)
- Poppler (`pdftoppm`/`pdfinfo`) para miniaturas vía `pdf2image`
- Windows 10/11 para la función OCR

## Instalación

```bat
instalar-dependencias.bat
```

## Uso

- Ejecutable: `PDF Editor.exe`
- Script: `python pdf_editor.py`

La configuración y el log se guardan en la carpeta de la aplicación.

## Archivos

| Archivo | Descripción |
|---|---|
| `pdf_editor.py` | Aplicación principal |
| `settings.json` | Configuración de la app |
| `PDF Editor.exe` | Ejecutable |
| `pdf_editor.ico` | Icono de la aplicación |
| `requirements.txt` | Dependencias |
