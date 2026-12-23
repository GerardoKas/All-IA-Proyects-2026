# PDF Editor

Editor de PDF de escritorio con interfaz tkinter: miniaturas de páginas, eliminación/ordenación de páginas, marcadores, fusión y OCR de páginas sin texto.

## Características

- Vista de miniaturas de todas las páginas
- Selección/eliminación/reordenación de páginas
- Marcadores y metadatos del documento
- Arrastrar y soltar archivos PDF
- OCR de páginas escaneadas con Windows.Media.Ocr (solo Windows 10/11).
  El texto reconocido se guarda en caché y, al usar **Guardar PDF**, se
  incrusta como **capa de texto invisible** (render_mode=3): el documento
  resultante es buscable sin cambiar su aspecto visual.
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

### OCR y guardado

1. Carga un PDF escaneado (o con páginas sin capa de texto).
2. Menú **Herramientas → OCR del Documento**: reconoce el texto de las
   páginas-imagen (progreso por lotes).
3. Menú **Archivo → Guardar PDF**: además de quitar las páginas/bookmarks
   seleccionados, incrusta el texto OCR como capa invisible, de modo que el
   PDF final se puede buscar y seleccionar texto. También funciona sin
   selecciones si hay OCR pendiente.

La misma incrustación se aplica al quitar elementos en memoria
(**Quitar seleccionados**), manteniendo el texto OCR en el documento.

## Archivos

| Archivo | Descripción |
|---|---|
| `pdf_editor.py` | Aplicación principal |
| `settings.json` | Configuración de la app |
| `PDF Editor.exe` | Ejecutable |
| `pdf_editor.ico` | Icono de la aplicación |
| `requirements.txt` | Dependencias |
