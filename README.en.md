# All-IA-Proyects-2026

Collection of 32 desktop applications in Python (tkinter, PyQt5/6, Flask) with `.exe` executables generated through a C# launcher (`csc.exe`) that embeds the script, applies the icon to the window/taskbar and version metadata `Gerardo.Castro.Mtz`.

Each project has its own `README.md`, `requirements.txt`, `instalar-dependencias.bat` and `.ico` icon.

## Documents and reading

| Project | Description | Executable |
|---|---|---|
| [Comprimir-PDF](Comprimir-PDF/) | Compresses PDFs: images to lower resolution and cleanup | `ComprimirPDF.exe` |
| [pdf-editor](pdf-editor/) | PDF editor: thumbnails, delete/reorder pages, bookmarks, OCR | `PDF Editor.exe` |
| [Convertir-chm-a-pdf](Convertir-chm-a-pdf/) | Converts CHM files to PDF (7-Zip + wkhtmltopdf) | `CHMtoPDF.exe` |
| [creaCHM](creaCHM/) | Generates CHM help files with HTML Help Workshop | `creaCHM.exe` |
| [Lector-de-Archivos-Doc](Lector-de-Archivos-Doc/) | Extracts text from `.doc` (Word/LibreOffice) | `LectorDoc.exe` |
| [Lector-epub](Lector-epub/) | EPUB book reader | `My_EPUB_Reader_By_GCM.exe` |
| [Lector-Archivos-Json](Lector-Archivos-Json/) | JSON viewer with drag & drop | `VisorJson.exe` |
| [Lector-csv](Lector-csv/) | CSV viewer with sortable table and totals | `LectorCSV.exe` |
| [Lector-Hexadecimal](Lector-Hexadecimal/) | Hexadecimal file viewer | `VisorHexadecimal.exe` |
| [Lector-MarkDown](Lector-MarkDown/) | Markdown viewer with preview | `Lector-MarkDown.exe` |

## Files and utilities

| Project | Description | Executable(s) |
|---|---|---|
| [File-renamer-Python](File-renamer-Python/) | Batch file renaming | `FileRenamer.exe`, `FileRenamer-csc.exe` |
| [File+Dir-Compare](File+Dir-Compare/) | File and folder comparator with diff | `FileCompare.exe`, `DirectoryCompare.exe` |
| [Reemplazar-Texto](Reemplazar-Texto/) | Mass text replacement by folder/extension | `ReemplazarTexto.exe` |
| [archive_insight](archive_insight/) | Index and search inside compressed files | `ArchiveInsight.exe`, `ArchiveInsightBuscador.exe` |
| [image-magick](image-magick/) | Image effects studio (Wand/ImageMagick) | `ImageMagick-Editor.exe` |
| [Explorer-Python](Explorer-Python/) | Windows-style file explorer (PyQt6) | `ExplorerPython.exe` |
| [Untextarea-Text-Editor](Untextarea-Text-Editor/) | Text editor with themes and search | `Untextarea.exe` |
| [python_drum](python_drum/) | Drum sequencer (drum machine) | `PythonDrum.exe` |

## Creators and generators

| Project | Description | Executable |
|---|---|---|
| [Creador-de-Fractales](Creador-de-Fractales/) | Fractal rendering (Mandelbrot, Julia, escape) | `CreadorFractales.exe` |
| [Creador-de-Iconos](Creador-de-Iconos/) | Web editor for multiresolution PNG/ICO icons | `IconEditor.exe` |
| [Creador-de-Gif-Animado](Creador-de-Gif-Animado/) | Combines images into an animated GIF (CLI) | `CreadorGifAnimado.exe` |
| [Creador-de-Calendarios](Creador-de-Calendarios/) | HTML/PDF calendars with Spanish holidays | `CreadorCalendarios.exe` |

## Web

| Project | Description | Executable |
|---|---|---|
| [web-browser-(2026)](web-browser-(2026)/) | Web browser with tabs (PyQt5 + WebEngine) | `web_browser\NavegadorWeb.exe` |
| [web-to-pdf-2026](web-to-pdf-2026/) | Converts websites/HTML to interactive PDF | `WebToPDF.exe` |
| [Save-Full-WebPage](Save-Full-WebPage/) | Saves web pages into a single self-contained HTML | `SaveFullWebPage.exe` |
| [web-quitar-sobrantes](web-quitar-sobrantes/) | Cleans local web pages (JS, deletion rules) | `web_quitar_sobrantes.exe` |
| [Eliminar-JavaScript-de-Paginas](Eliminar-JavaScript-de-Paginas/) | Removes `<script>` and JS events from HTML (CLI) | `EliminarJavaScript.exe` |

## Multimedia

| Project | Description | Executable |
|---|---|---|
| [Compresor-de-Video](Compresor-de-Video/) | Compresses videos to MP4 with ffmpeg | `CompresorVideo.exe` |
| [MyAudioPlayer-OnMyWay](MyAudioPlayer-OnMyWay/) | Audio player with playlist and lyrics | `MyAudioPlayer.exe` |
| [YouTubeDownloader](YouTubeDownloader/) | Downloads videos/audio from YouTube (yt-dlp) | `YouTubeDownloader.exe` |

## Notes

- The `.exe` files are **not standalone**: they need Python 3 in the PATH and the dependencies of each `requirements.txt` (install with `instalar-dependencias.bat`).
- The EXEs extract the `.py` to `%TEMP%` and run it with the system's `pythonw`/`python`; the working folder is that of the `.exe`.
- Icon in all three layers (file, window and taskbar via `AppUserModelID`) in all GUI apps.
- The build scripts are in `.build\` (`build_apps.py`, the C# launchers, `patch_version.py`, `make_icons.py`).
