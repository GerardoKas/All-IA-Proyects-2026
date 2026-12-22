# 视频压缩为 MP4

![视频压缩为 MP4](screenshot.png)

桌面应用（Python + tkinter），使用 **ffmpeg** 将视频压缩为 MP4。

## 功能

- **重新编码**：H.264 (CPU)、H.264 NVENC (GPU，快速)、HEVC/H.265、AV1 (SVT-AV1)
- **复制流**：重新封装为 MP4，不重新编码（即时、无损）
- 可调质量（CRF/CQ）、最大分辨率、AAC 音频或复制
- 视频拖放（需要 `tkinterdnd2`，可选）
- 右键菜单和多选
- 按文件显示实时进度条
- 配置和输入列表保存在应用旁的 `settings.json` 中
- 错误日志位于 `compresor-de-video.log`（每次打开时重置）
- 输出带后缀 `_comprimido.mp4`，保存在同一文件夹或所选文件夹

## 要求

- Python 3.10+
- **ffmpeg 和 ffprobe**：`instalar-dependencias.bat` 会检查 PATH，如果不存在，
  会自动将 essentials 构建下载到项目的 `ffmpeg\bin`
  （如果不在 PATH 中，应用也会在那里查找）。
- 可选：`pip install -r requirements.txt` 以启用拖放

## 使用

```
python compresor_video.py
```

1. 添加视频（"添加..."按钮或将它们拖入窗口）。
2. 选择编解码器、质量、音频、分辨率和模式。
3. 点击 **压缩**。

## 构建 EXE

```
%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:anycpu /optimize+ /win32icon:app.ico /out:CompresorVideo.exe /reference:System.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /resource:compresor_video.py,compresor_video.py CompresorVideoLauncher.cs AssemblyInfo.cs
python _patch_version.py CompresorVideo.exe
```

- `CompresorVideoLauncher.cs` 将 `compresor_video.py` 作为资源嵌入，将其解压到 `%TEMP%\CompresorVideo\`，并使用 PATH 中的 `pythonw.exe`/`python.exe` 运行（EXE 中不包含 Python）。
- `COMPRESOR_APP_DIR` 使 `settings.json`、`compresor-de-video.log` 等保存在 EXE 旁边。
- `app.ico`（带透明背景、多分辨率的图标）通过 `/win32icon` 嵌入，也用作窗口图标；必须位于 EXE 旁边。
- `_patch_version.py` 使用 pywin32 重写 `RT_VERSION` 以添加 `ProductDescription`（csc 不会生成它）。
- 需要 PATH 中有 ffmpeg/ffprobe，并且用户 PATH 中有 Python 3。
