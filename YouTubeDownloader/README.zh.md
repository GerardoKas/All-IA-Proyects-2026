# YouTube Downloader

使用 `yt-dlp` 从 YouTube 下载视频和音频的桌面应用程序。

## 文件

- `youtube_downloader_gui.py`：使用 `tkinter` 的原始 Python GUI。
- `YouTubeDownloader.cs`：C# WinForms 中等效的 GUI。
- `YouTubeDownloader.exe`：使用 `csc` 编译的可执行文件。
- `icono-youtube-downloader-gemini.ico`：嵌入可执行文件中的图标。
- `requirements.txt`：Python 依赖。
- `settings.json`：应用程序保存的配置。
- `download_log.txt`：Python GUI 生成的日志。
- `download_archive.txt`：在下载文件夹中创建，记录已下载的视频以便跳过它们。

## 要求

- Windows
- 包含 `tkinter` 的 Python 3.x
- 通过 `requirements.txt` 安装的 `yt-dlp`
- 推荐使用 Node.js 来解决 YouTube 的 JS 挑战
- `PATH` 中的 FFmpeg，用于合并视频/音频或转换为 MP3
- 要使用 `YouTubeDownloader.exe`：已安装 .NET Framework 4.x、Python 和 `yt-dlp`

## 安装

```powershell
python -m pip install -r requirements.txt
```

## 使用 Python

```powershell
python youtube_downloader_gui.py
```

## 使用可执行文件

运行 `YouTubeDownloader.exe`。`.exe` 不是独立的：它需要已安装 `python` 和 `yt-dlp`，并且在 `PATH` 中可用。

## 使用 csc 编译可执行文件

```powershell
& "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:anycpu /optimize+ /out:"YouTubeDownloader.exe" /win32icon:"icono-youtube-downloader-gemini.ico" /r:System.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll "YouTubeDownloader.cs"
```

## 说明

- 下载默认保存在程序旁边的 `downloads\` 中。
- 应用程序配置（URL、输出文件夹、质量和选项）保存在 `.exe` 或 Python 脚本旁边的 `settings.json` 中。
- Python GUI 的日志（包含 `yt-dlp` 消息）保存在脚本旁边的 `download_log.txt` 中，并在每次运行或下载时重置。
- 可以选择质量、下载播放列表、提取 MP3 以及更改输出文件夹。
