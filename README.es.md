# All-IA-Proyects-2026

Colección de 32 aplicaciones de escritorio en Python (tkinter, PyQt5/6, Flask) con ejecutables `.exe` generados mediante launcher C# (`csc.exe`) que embebe el script, aplica icono en ventana/barra de tareas y metadatos de versión `Gerardo.Castro.Mtz`.

Cada proyecto tiene su propio `README.md`, `requirements.txt`, `instalar-dependencias.bat` e icono `.ico`.

## Documentos y lectura

| Proyecto | Descripción | Ejecutable |
|---|---|---|
| [Comprimir-PDF](Comprimir-PDF/) | Comprime PDFs: imágenes a menor resolución y limpieza | `ComprimirPDF.exe` |
| [pdf-editor](pdf-editor/) | Editor de PDF: miniaturas, eliminar/ordenar páginas, marcadores, OCR | `PDF Editor.exe` |
| [Convertir-chm-a-pdf](Convertir-chm-a-pdf/) | Convierte archivos CHM a PDF (7-Zip + wkhtmltopdf) | `CHMtoPDF.exe` |
| [creaCHM](creaCHM/) | Genera archivos de ayuda CHM con HTML Help Workshop | `creaCHM.exe` |
| [Lector-de-Archivos-Doc](Lector-de-Archivos-Doc/) | Extrae texto de `.doc` (Word/LibreOffice) | `LectorDoc.exe` |
| [Lector-epub](Lector-epub/) | Lector de libros EPUB | `My_EPUB_Reader_By_GCM.exe` |
| [Lector-Archivos-Json](Lector-Archivos-Json/) | Visor de JSON con drag & drop | `VisorJson.exe` |
| [Lector-csv](Lector-csv/) | Visor de CSV con tabla ordenable y totales | `LectorCSV.exe` |
| [Lector-Hexadecimal](Lector-Hexadecimal/) | Visor hexadecimal de archivos | `VisorHexadecimal.exe` |
| [Lector-MarkDown](Lector-MarkDown/) | Visor de Markdown con vista previa | `Lector-MarkDown.exe` |

## Archivos y utilidades

| Proyecto | Descripción | Ejecutable(s) |
|---|---|---|
| [File-renamer-Python](File-renamer-Python/) | Renombrado de archivos en lote | `FileRenamer.exe`, `FileRenamer-csc.exe` |
| [File+Dir-Compare](File+Dir-Compare/) | Comparador de archivos y carpetas con diff | `FileCompare.exe`, `DirectoryCompare.exe` |
| [Reemplazar-Texto](Reemplazar-Texto/) | Reemplazo masivo de texto por carpeta/extensión | `ReemplazarTexto.exe` |
| [archive_insight](archive_insight/) | Índice y buscador dentro de comprimidos | `ArchiveInsight.exe`, `ArchiveInsightBuscador.exe` |
| [image-magick](image-magick/) | Estudio de efectos de imagen (Wand/ImageMagick) | `ImageMagick-Editor.exe` |
| [Explorer-Python](Explorer-Python/) | Explorador de archivos estilo Windows (PyQt6) | `ExplorerPython.exe` |
| [Untextarea-Text-Editor](Untextarea-Text-Editor/) | Editor de texto con temas y búsqueda | `Untextarea.exe` |
| [python_drum](python_drum/) | Secuenciador de batería (drum machine) | `PythonDrum.exe` |

## Creadores y generadores

| Proyecto | Descripción | Ejecutable |
|---|---|---|
| [Creador-de-Fractales](Creador-de-Fractales/) | Render de fractales (Mandelbrot, Julia, escape) | `CreadorFractales.exe` |
| [Creador-de-Iconos](Creador-de-Iconos/) | Editor web de iconos PNG/ICO multiresolución | `IconEditor.exe` |
| [Creador-de-Gif-Animado](Creador-de-Gif-Animado/) | Combina imágenes en GIF animado (CLI) | `CreadorGifAnimado.exe` |
| [Creador-de-Calendarios](Creador-de-Calendarios/) | Calendarios HTML/PDF con festivos de España | `CreadorCalendarios.exe` |

## Web

| Proyecto | Descripción | Ejecutable |
|---|---|---|
| [web-browser-(2026)](web-browser-(2026)/) | Navegador web con pestañas (PyQt5 + WebEngine) | `web_browser\NavegadorWeb.exe` |
| [web-to-pdf-2026](web-to-pdf-2026/) | Convierte webs/HTML a PDF interactivo | `WebToPDF.exe` |
| [Save-Full-WebPage](Save-Full-WebPage/) | Guarda páginas web en un solo HTML autocontenido | `SaveFullWebPage.exe` |
| [web-quitar-sobrantes](web-quitar-sobrantes/) | Limpia páginas web locales (JS, reglas de borrado) | `web_quitar_sobrantes.exe` |
| [Eliminar-JavaScript-de-Paginas](Eliminar-JavaScript-de-Paginas/) | Quita `<script>` y eventos JS de HTML (CLI) | `EliminarJavaScript.exe` |

## Multimedia

| Proyecto | Descripción | Ejecutable |
|---|---|---|
| [Compresor-de-Video](Compresor-de-Video/) | Comprime videos a MP4 con ffmpeg | `CompresorVideo.exe` |
| [MyAudioPlayer-OnMyWay](MyAudioPlayer-OnMyWay/) | Reproductor de audio con playlist y letras | `MyAudioPlayer.exe` |
| [YouTubeDownloader](YouTubeDownloader/) | Descarga videos/audio de YouTube (yt-dlp) | `YouTubeDownloader.exe` |

## Notas

- Los `.exe` **no son standalone**: necesitan Python 3 en el PATH y las dependencias de cada `requirements.txt` (instalar con `instalar-dependencias.bat`).
- Los EXE extraen el `.py` a `%TEMP%` y ejecutan con `pythonw`/`python` del sistema; la carpeta de trabajo es la del `.exe`.
- Icono en las tres capas (archivo, ventana y barra de tareas vía `AppUserModelID`) en todas las apps GUI.
- Los scripts de build están en `.build\` (`build_apps.py`, launchers C#, `patch_version.py`, `make_icons.py`).
