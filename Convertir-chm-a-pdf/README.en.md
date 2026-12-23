# Convert CHM to PDF

Desktop application to convert HTML Help files (`.chm`) to PDF. Includes a tkinter GUI and a reusable conversion function in `chm2pdf.py`.

## Requirements

- Python 3.8+ with `tkinter`
- 7-Zip (`7z.exe`) in the PATH to extract the CHM
- `wkhtmltopdf` in the PATH to generate the PDF

There are no external Python dependencies in `requirements.txt`.

## Installation

```bat
instalar-dependencias.bat
```

The script checks Python, `7z` and `wkhtmltopdf` and warns if any is missing.

## Usage

- Executable: `CHMtoPDF.exe`
- Script: `python convertir_chm_a_pdf.py`
- CLI: `python chm2pdf.py entrada.chm salida.pdf`

In the GUI, choose the `.chm`, the output path, and optionally enable the conversion of accents to HTML entities for greater compatibility.

## Files

| File | Description |
|---|---|
| `convertir_chm_a_pdf.py` | tkinter graphical interface |
| `chm2pdf.py` | CHM extraction, index parsing and PDF generation |
| `CHMtoPDF.exe` | Launcher executable with the embedded script |
| `App.ico` | Application icon |
| `requirements.txt` | Dependencies (comment only: no pip packages) |
| `instalar-dependencias.bat` | Verification of external requirements |

## Notes

- The EXE is not standalone: it needs Python and the external tools in the PATH.
- Temporary extraction files are deleted automatically.
