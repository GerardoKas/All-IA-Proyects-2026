# YouTube Downloader

Настольное приложение для скачивания видео и аудио с YouTube с помощью `yt-dlp`.

## Файлы

- `youtube_downloader_gui.py`: оригинальный GUI на Python с `tkinter`.
- `YouTubeDownloader.cs`: эквивалентный GUI на C# WinForms.
- `YouTubeDownloader.exe`: исполняемый файл, скомпилированный с помощью `csc`.
- `icono-youtube-downloader-gemini.ico`: иконка, встроенная в исполняемый файл.
- `requirements.txt`: зависимости Python.
- `settings.json`: конфигурация, сохраняемая приложением.
- `download_log.txt`: журнал, создаваемый GUI на Python.
- `download_archive.txt`: создаётся в папке загрузок и регистрирует уже скачанные видео, чтобы пропускать их.

## Требования

- Windows
- Python 3.x с включённым `tkinter`
- `yt-dlp`, установленный с помощью `requirements.txt`
- Node.js рекомендуется для решения JS-задач YouTube
- FFmpeg в `PATH` для объединения видео/аудио или преобразования в MP3
- Для использования `YouTubeDownloader.exe`: .NET Framework 4.x, Python и `yt-dlp` установлены

## Установка

```powershell
python -m pip install -r requirements.txt
```

## Использование с Python

```powershell
python youtube_downloader_gui.py
```

## Использование с исполняемым файлом

Запустите `YouTubeDownloader.exe`. Файл `.exe` не является автономным: требуется, чтобы `python` и `yt-dlp` были установлены и доступны в `PATH`.

## Компиляция исполняемого файла с помощью csc

```powershell
& "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:anycpu /optimize+ /out:"YouTubeDownloader.exe" /win32icon:"icono-youtube-downloader-gemini.ico" /r:System.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll "YouTubeDownloader.cs"
```

## Примечания

- Загрузки по умолчанию сохраняются в `downloads\` рядом с программой.
- Конфигурация приложения (URL-адреса, папка вывода, качество и параметры) сохраняется в `settings.json` рядом с `.exe` или скриптом Python.
- Журнал GUI на Python (включает сообщения `yt-dlp`) сохраняется в `download_log.txt` рядом со скриптом и сбрасывается при каждом запуске или загрузке.
- Можно выбрать качество, скачивать плейлисты, извлекать MP3 и менять папку вывода.
