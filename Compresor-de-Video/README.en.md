# Video Compressor to MP4

![Video Compressor to MP4](screenshot.png)

Desktop application (Python + tkinter) to compress videos to MP4 using **ffmpeg**.

## Features

- **Re-encode**: H.264 (CPU), H.264 NVENC (GPU, fast), HEVC/H.265, AV1 (SVT-AV1)
- **Copy streams**: repackage to MP4 without re-encoding (instant, lossless)
- Adjustable quality (CRF/CQ), maximum resolution, AAC audio or copy
- Drag-and-drop of videos (requires `tkinterdnd2`, optional)
- Context menu and multiple selection
- Real-time progress bar per file
- Config and input list saved in `settings.json` next to the app
- Error log in `compresor-de-video.log` (it resets on each launch)
- Output with suffix `_comprimido.mp4` in the same folder or chosen folder

## Requirements

- Python 3.10+
- **ffmpeg and ffprobe**: `instalar-dependencias.bat` verifies the PATH and, if they are not there,
  automatically downloads the essentials build into the project's `ffmpeg\bin`
  (the app also looks there if they are not in the PATH).
- Optional: `pip install -r requirements.txt` to enable drag-and-drop

## Usage

```
python compresor_video.py
```

1. Add videos ("Add..." button or drag them into the window).
2. Choose codec, quality, audio, resolution and mode.
3. Press **Compress**.

## Build EXE

```
%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:anycpu /optimize+ /win32icon:app.ico /out:CompresorVideo.exe /reference:System.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /resource:compresor_video.py,compresor_video.py CompresorVideoLauncher.cs AssemblyInfo.cs
python _patch_version.py CompresorVideo.exe
```

- `CompresorVideoLauncher.cs` embeds `compresor_video.py` as a resource, extracts it to `%TEMP%\CompresorVideo\` and runs it with `pythonw.exe`/`python.exe` from the PATH (it does not bundle Python in the EXE).
- `COMPRESOR_APP_DIR` makes `settings.json`, `compresor-de-video.log` and the rest be saved next to the EXE.
- `app.ico` (icon with transparent background, multi-resolution) is embedded with `/win32icon` and is also used as the window icon; it must be next to the EXE.
- `_patch_version.py` rewrites `RT_VERSION` with pywin32 to add `ProductDescription` (csc does not emit it).
- Requires ffmpeg/ffprobe in the PATH and Python 3 in the user's PATH.
