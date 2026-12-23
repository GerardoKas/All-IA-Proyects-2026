# All-IA-Proyects-2026

32 个 Python 桌面应用（tkinter、PyQt5/6、Flask）的集合，其 `.exe` 可执行文件通过 C# 启动器（`csc.exe`）生成，该启动器嵌入脚本、为窗口/任务栏应用图标，并带有版本元数据 `Gerardo.Castro.Mtz`。

每个项目都有自己的 `README.md`、`requirements.txt`、`instalar-dependencias.bat` 和 `.ico` 图标。

## 文档与阅读

| 项目 | 描述 | 可执行文件 |
|---|---|---|
| [Comprimir-PDF](Comprimir-PDF/) | 压缩 PDF：降低图像分辨率并清理 | `ComprimirPDF.exe` |
| [pdf-editor](pdf-editor/) | PDF 编辑器：缩略图、删除/排序页面、书签、OCR | `PDF Editor.exe` |
| [Convertir-chm-a-pdf](Convertir-chm-a-pdf/) | 将 CHM 文件转换为 PDF（7-Zip + wkhtmltopdf） | `CHMtoPDF.exe` |
| [creaCHM](creaCHM/) | 使用 HTML Help Workshop 生成 CHM 帮助文件 | `creaCHM.exe` |
| [Lector-de-Archivos-Doc](Lector-de-Archivos-Doc/) | 从 `.doc` 提取文本（Word/LibreOffice） | `LectorDoc.exe` |
| [Lector-epub](Lector-epub/) | EPUB 电子书阅读器 | `My_EPUB_Reader_By_GCM.exe` |
| [Lector-Archivos-Json](Lector-Archivos-Json/) | 支持拖放的 JSON 查看器 | `VisorJson.exe` |
| [Lector-csv](Lector-csv/) | 带可排序表格和总计的 CSV 查看器 | `LectorCSV.exe` |
| [Lector-Hexadecimal](Lector-Hexadecimal/) | 十六进制文件查看器 | `VisorHexadecimal.exe` |
| [Lector-MarkDown](Lector-MarkDown/) | 带预览的 Markdown 查看器 | `Lector-MarkDown.exe` |

## 文件与实用工具

| 项目 | 描述 | 可执行文件 |
|---|---|---|
| [File-renamer-Python](File-renamer-Python/) | 批量重命名文件 | `FileRenamer.exe`, `FileRenamer-csc.exe` |
| [File+Dir-Compare](File+Dir-Compare/) | 带差异比较的文件和文件夹对比工具 | `FileCompare.exe`, `DirectoryCompare.exe` |
| [Reemplazar-Texto](Reemplazar-Texto/) | 按文件夹/扩展名批量替换文本 | `ReemplazarTexto.exe` |
| [archive_insight](archive_insight/) | 压缩文件内容的索引与搜索 | `ArchiveInsight.exe`, `ArchiveInsightBuscador.exe` |
| [image-magick](image-magick/) | 图像效果工作台（Wand/ImageMagick） | `ImageMagick-Editor.exe` |
| [Explorer-Python](Explorer-Python/) | Windows 风格的文件浏览器（PyQt6） | `ExplorerPython.exe` |
| [Untextarea-Text-Editor](Untextarea-Text-Editor/) | 带主题和搜索的文本编辑器 | `Untextarea.exe` |
| [python_drum](python_drum/) | 鼓机音序器（drum machine） | `PythonDrum.exe` |

## 创建器与生成器

| 项目 | 描述 | 可执行文件 |
|---|---|---|
| [Creador-de-Fractales](Creador-de-Fractales/) | 分形渲染（Mandelbrot、Julia、escape） | `CreadorFractales.exe` |
| [Creador-de-Iconos](Creador-de-Iconos/) | 多分辨率 PNG/ICO 图标的网页编辑器 | `IconEditor.exe` |
| [Creador-de-Gif-Animado](Creador-de-Gif-Animado/) | 将图像合成为动图 GIF（CLI） | `CreadorGifAnimado.exe` |
| [Creador-de-Calendarios](Creador-de-Calendarios/) | 带西班牙节日的 HTML/PDF 日历 | `CreadorCalendarios.exe` |

## 网页

| 项目 | 描述 | 可执行文件 |
|---|---|---|
| [web-browser-(2026)](web-browser-(2026)/) | 带标签页的网页浏览器（PyQt5 + WebEngine） | `web_browser\NavegadorWeb.exe` |
| [web-to-pdf-2026](web-to-pdf-2026/) | 将网站/HTML 转换为交互式 PDF | `WebToPDF.exe` |
| [Save-Full-WebPage](Save-Full-WebPage/) | 将网页保存为单个自包含 HTML | `SaveFullWebPage.exe` |
| [web-quitar-sobrantes](web-quitar-sobrantes/) | 清理本地网页（JS、删除规则） | `web_quitar_sobrantes.exe` |
| [Eliminar-JavaScript-de-Paginas](Eliminar-JavaScript-de-Paginas/) | 从 HTML 中移除 `<script>` 和 JS 事件（CLI） | `EliminarJavaScript.exe` |

## 多媒体

| 项目 | 描述 | 可执行文件 |
|---|---|---|
| [Compresor-de-Video](Compresor-de-Video/) | 使用 ffmpeg 将视频压缩为 MP4 | `CompresorVideo.exe` |
| [MyAudioPlayer-OnMyWay](MyAudioPlayer-OnMyWay/) | 带播放列表和歌词的音频播放器 | `MyAudioPlayer.exe` |
| [YouTubeDownloader](YouTubeDownloader/) | 从 YouTube 下载视频/音频（yt-dlp） | `YouTubeDownloader.exe` |

## 说明

- `.exe` 文件**不是独立运行**的：需要 PATH 中的 Python 3 以及每个 `requirements.txt` 中的依赖（使用 `instalar-dependencias.bat` 安装）。
- EXE 会将 `.py` 解压到 `%TEMP%` 并使用系统的 `pythonw`/`python` 运行；工作目录是 `.exe` 所在的文件夹。
- 所有 GUI 应用在三个层面（文件、窗口和通过 `AppUserModelID` 的任务栏）都有图标。
- 构建脚本位于 `.build\`（`build_apps.py`、C# 启动器、`patch_version.py`、`make_icons.py`）。
