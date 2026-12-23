# All-IA-Proyects-2026

Коллекция из 32 настольных приложений на Python (tkinter, PyQt5/6, Flask) с исполняемыми файлами `.exe`, созданными с помощью лаунчера на C# (`csc.exe`), который встраивает скрипт, применяет значок к окну/панели задач и метаданные версии `Gerardo.Castro.Mtz`.

Каждый проект имеет собственный `README.md`, `requirements.txt`, `instalar-dependencias.bat` и значок `.ico`.

## Документы и чтение

| Проект | Описание | Исполняемый файл |
|---|---|---|
| [Comprimir-PDF](Comprimir-PDF/) | Сжимает PDF: изображения в меньшем разрешении и очистка | `ComprimirPDF.exe` |
| [pdf-editor](pdf-editor/) | Редактор PDF: миниатюры, удаление/упорядочивание страниц, закладки, OCR | `PDF Editor.exe` |
| [Convertir-chm-a-pdf](Convertir-chm-a-pdf/) | Конвертирует файлы CHM в PDF (7-Zip + wkhtmltopdf) | `CHMtoPDF.exe` |
| [creaCHM](creaCHM/) | Создаёт файлы справки CHM с помощью HTML Help Workshop | `creaCHM.exe` |
| [Lector-de-Archivos-Doc](Lector-de-Archivos-Doc/) | Извлекает текст из `.doc` (Word/LibreOffice) | `LectorDoc.exe` |
| [Lector-epub](Lector-epub/) | Читалка книг EPUB | `My_EPUB_Reader_By_GCM.exe` |
| [Lector-Archivos-Json](Lector-Archivos-Json/) | Просмотрщик JSON с drag & drop | `VisorJson.exe` |
| [Lector-csv](Lector-csv/) | Просмотрщик CSV с сортируемой таблицей и итогами | `LectorCSV.exe` |
| [Lector-Hexadecimal](Lector-Hexadecimal/) | Шестнадцатеричный просмотрщик файлов | `VisorHexadecimal.exe` |
| [Lector-MarkDown](Lector-MarkDown/) | Просмотрщик Markdown с предварительным просмотром | `Lector-MarkDown.exe` |

## Файлы и утилиты

| Проект | Описание | Исполняемый файл(ы) |
|---|---|---|
| [File-renamer-Python](File-renamer-Python/) | Пакетное переименование файлов | `FileRenamer.exe`, `FileRenamer-csc.exe` |
| [File+Dir-Compare](File+Dir-Compare/) | Сравнение файлов и папок с diff | `FileCompare.exe`, `DirectoryCompare.exe` |
| [Reemplazar-Texto](Reemplazar-Texto/) | Массовая замена текста по папке/расширению | `ReemplazarTexto.exe` |
| [archive_insight](archive_insight/) | Индекс и поиск внутри сжатых файлов | `ArchiveInsight.exe`, `ArchiveInsightBuscador.exe` |
| [image-magick](image-magick/) | Студия эффектов изображений (Wand/ImageMagick) | `ImageMagick-Editor.exe` |
| [Explorer-Python](Explorer-Python/) | Проводник файлов в стиле Windows (PyQt6) | `ExplorerPython.exe` |
| [Untextarea-Text-Editor](Untextarea-Text-Editor/) | Текстовый редактор с темами и поиском | `Untextarea.exe` |
| [python_drum](python_drum/) | Секвенсор барабанов (drum machine) | `PythonDrum.exe` |

## Создатели и генераторы

| Проект | Описание | Исполняемый файл |
|---|---|---|
| [Creador-de-Fractales](Creador-de-Fractales/) | Рендеринг фракталов (Mandelbrot, Julia, escape) | `CreadorFractales.exe` |
| [Creador-de-Iconos](Creador-de-Iconos/) | Веб-редактор значков PNG/ICO с несколькими разрешениями | `IconEditor.exe` |
| [Creador-de-Gif-Animado](Creador-de-Gif-Animado/) | Объединяет изображения в анимированный GIF (CLI) | `CreadorGifAnimado.exe` |
| [Creador-de-Calendarios](Creador-de-Calendarios/) | Календари HTML/PDF с праздниками Испании | `CreadorCalendarios.exe` |

## Веб

| Проект | Описание | Исполняемый файл |
|---|---|---|
| [web-browser-(2026)](web-browser-(2026)/) | Веб-браузер с вкладками (PyQt5 + WebEngine) | `web_browser\NavegadorWeb.exe` |
| [web-to-pdf-2026](web-to-pdf-2026/) | Конвертирует веб-сайты/HTML в интерактивный PDF | `WebToPDF.exe` |
| [Save-Full-WebPage](Save-Full-WebPage/) | Сохраняет веб-страницы в один самодостаточный HTML | `SaveFullWebPage.exe` |
| [web-quitar-sobrantes](web-quitar-sobrantes/) | Очищает локальные веб-страницы (JS, правила удаления) | `web_quitar_sobrantes.exe` |
| [Eliminar-JavaScript-de-Paginas](Eliminar-JavaScript-de-Paginas/) | Удаляет `<script>` и JS-события из HTML (CLI) | `EliminarJavaScript.exe` |

## Мультимедиа

| Проект | Описание | Исполняемый файл |
|---|---|---|
| [Compresor-de-Video](Compresor-de-Video/) | Сжимает видео в MP4 с помощью ffmpeg | `CompresorVideo.exe` |
| [MyAudioPlayer-OnMyWay](MyAudioPlayer-OnMyWay/) | Аудиоплеер с плейлистом и текстами песен | `MyAudioPlayer.exe` |
| [YouTubeDownloader](YouTubeDownloader/) | Скачивает видео/аудио с YouTube (yt-dlp) | `YouTubeDownloader.exe` |

## Примечания

- Файлы `.exe` **не автономны**: им нужен Python 3 в PATH и зависимости из каждого `requirements.txt` (установить с помощью `instalar-dependencias.bat`).
- EXE извлекают `.py` в `%TEMP%` и запускают его с помощью системных `pythonw`/`python`; рабочая папка — папка с `.exe`.
- Значок во всех трёх слоях (файл, окно и панель задач через `AppUserModelID`) во всех GUI-приложениях.
- Скрипты сборки находятся в `.build\` (`build_apps.py`, лаунчеры на C#, `patch_version.py`, `make_icons.py`).
