# Compress PDF

![Compress PDF](screenshot.png)

Desktop application (Python + tkinter) to compress PDF files.
It re-compresses the embedded images to a lower resolution/JPEG format, removes
metadata, attachments, JavaScript and orphan objects, and rewrites the
document with maximum compression. Engine: **PyMuPDF**.

## Features

- **Flexible input**: CLI parameter, text box with Browse, or
  **drag-and-drop** of a PDF into the window (requires `tkinterdnd2`, optional).
- **Flexible output**: CLI parameter or text box; by default it generates
  `<nombre>_comprimido.pdf` in the same folder (avoids overwriting). With the
  check **"Guardar como <nombre>-comprimido.pdf junto al original"** the output
  is always generated as `<nombre>-comprimido.pdf` next to the input PDF and the
  Output field and its Browse button are disabled.
- **3 quality presets**: High (170 DPI / JPEG 85), Medium (120 / 70,
  recommended) and Low (90 / 55, maximum compression), with adjustable DPI and
  JPEG quality sliders.
- **PDF cleanup**: metadata, embedded attachments, JavaScript,
  thumbnails and form fields (optional, enabled by default).
- Rewriting with `garbage collection`, deflate of images/fonts and
  object streams.
- Progress bar per image, comparison of original/compressed sizes,
  context menu and error log in `comprimir-pdf.log` (it resets on
  each launch).
- Config remembered in `config.json` next to the app.

## Requirements

- Python 3.10+
- `pip install -r requirements.txt` (or run `instalar-dependencias.bat`)

## Usage

### Graphical interface

```
python comprimir_pdf.py
```

1. Select the input PDF (or drag it into the window).
2. Choose the quality (preset, DPI, JPEG) and whether you want the cleanup.
3. Press **Compress**.

### Command line

```
python comprimir_pdf.py entrada.pdf [salida.pdf] [opciones]

Options:
  --preset alta|media|baja   Quality (default: media)
  --dpi N                    Maximum DPI of images (overrides preset)
  --jpeg N                   JPEG quality 1-100 (overrides preset)
  --sin-limpieza             Keep metadata, attachments and JavaScript
  --info                     Show pages/images/size without compressing
```

Examples:

```
python comprimir_pdf.py informe.pdf
python comprimir_pdf.py informe.pdf salida.pdf --preset baja
python comprimir_pdf.py informe.pdf --info
```

## Build EXE

```
%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:anycpu /optimize+ /out:ComprimirPDF.exe /reference:System.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /resource:comprimir_pdf.py,comprimir_pdf.py ComprimirPDFLauncher.cs AssemblyInfo.cs
python _patch_version.py ComprimirPDF.exe
```

- `ComprimirPDFLauncher.cs` embeds `comprimir_pdf.py` as a resource, extracts it
  to `%TEMP%\ComprimirPDF\` and runs it with `pythonw.exe`/`python.exe` from the PATH
  (it does not bundle Python in the EXE).
- `PDFCOMPRESSOR_APP_DIR` makes `config.json` and `comprimir-pdf.log` be
  saved next to the EXE.
- `_patch_version.py` rewrites `RT_VERSION` with pywin32 to add
  `ProductDescription` (csc does not emit it).
- The intermediate files (`*Launcher.cs`, `AssemblyInfo.cs`,
  `_patch_version.py`) are deleted after generating the EXE.
- Requires Python 3 with the dependencies installed in the user's PATH.
