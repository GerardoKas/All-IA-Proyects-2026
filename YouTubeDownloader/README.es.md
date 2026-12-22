# YouTube Downloader

Aplicación de escritorio para descargar videos y audio de YouTube usando `yt-dlp`.

## Archivos

- `youtube_downloader_gui.py`: GUI original en Python con `tkinter`.
- `YouTubeDownloader.cs`: GUI equivalente en C# WinForms.
- `YouTubeDownloader.exe`: ejecutable compilado con `csc`.
- `icono-youtube-downloader-gemini.ico`: ícono embebido en el ejecutable.
- `requirements.txt`: dependencias de Python.
- `settings.json`: configuración guardada por la app.
- `download_log.txt`: log generado por la GUI Python.
- `download_archive.txt`: se crea en la carpeta de descargas y registra los videos ya descargados para saltarlos.

## Requisitos

- Windows
- Python 3.x con `tkinter` incluido
- `yt-dlp` instalado con `requirements.txt`
- Node.js recomendado para resolver challenges JS de YouTube
- FFmpeg en el `PATH` para unir video/audio o convertir a MP3
- Para usar `YouTubeDownloader.exe`: .NET Framework 4.x, Python y `yt-dlp` instalados

## Instalación

```powershell
python -m pip install -r requirements.txt
```

## Uso con Python

```powershell
python youtube_downloader_gui.py
```

## Uso con el ejecutable

Ejecuta `YouTubeDownloader.exe`. El `.exe` no es standalone: necesita que `python` y `yt-dlp` estén instalados y disponibles en el `PATH`.

## Compilar el ejecutable con csc

```powershell
& "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:anycpu /optimize+ /out:"YouTubeDownloader.exe" /win32icon:"icono-youtube-downloader-gemini.ico" /r:System.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll "YouTubeDownloader.cs"
```

## Notas

- Las descargas se guardan por defecto en `downloads\` junto al programa.
- La configuración de la app (URLs, carpeta de salida, calidad y opciones) se guarda en `settings.json` junto al `.exe` o al script Python.
- El log de la GUI Python (incluye mensajes de `yt-dlp`) se guarda en `download_log.txt` junto al script y se reinicia en cada ejecución o descarga.
- Se puede elegir calidad, descargar playlists, extraer MP3 y cambiar la carpeta de salida.
