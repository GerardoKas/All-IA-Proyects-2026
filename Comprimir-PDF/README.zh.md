# 压缩 PDF

![压缩 PDF](screenshot.png)

桌面应用（Python + tkinter），用于压缩 PDF 文件。
将嵌入的图像以更低分辨率/JPEG 格式重新压缩，移除
元数据、附件、JavaScript 和孤立对象，并以最大压缩率
重写文档。引擎：**PyMuPDF**。

## 功能

- **灵活的输入**：CLI 参数、带"浏览"的文本框，或
  将 PDF **拖放**到窗口（需要 `tkinterdnd2`，可选）。
- **灵活的输出**：CLI 参数或文本框；默认生成
  `<nombre>_comprimido.pdf` 到同一文件夹（避免覆盖）。勾选
  **"Guardar como <nombre>-comprimido.pdf junto al original"** 后，输出
  始终生成为 `<nombre>-comprimido.pdf` 并与输入 PDF 放在一起，
  输出字段及其"浏览"按钮将被禁用。
- **3 种质量预设**：高（170 DPI / JPEG 85）、中（120 / 70，
  推荐）和低（90 / 55，最大压缩），并带有可调的 DPI 和
  JPEG 质量滑块。
- **PDF 清理**：元数据、嵌入附件、JavaScript、
  缩略图和表单字段（可选，默认启用）。
- 使用 `garbage collection`、图像/字体 deflate 和
  object streams 重写。
- 按图像的进度条、原始/压缩大小对比、
  右键菜单，以及错误日志位于 `comprimir-pdf.log`（每次打开时
  重置）。
- 配置保存在应用旁的 `config.json` 中。

## 要求

- Python 3.10+
- `pip install -r requirements.txt`（或运行 `instalar-dependencias.bat`）

## 使用

### 图形界面

```
python comprimir_pdf.py
```

1. 选择输入 PDF（或将其拖入窗口）。
2. 选择质量（预设、DPI、JPEG）以及是否需要清理。
3. 点击 **压缩**。

### 命令行

```
python comprimir_pdf.py entrada.pdf [salida.pdf] [opciones]

选项：
  --preset alta|media|baja   质量（默认：media）
  --dpi N                    图像的最大 DPI（覆盖预设）
  --jpeg N                   JPEG 质量 1-100（覆盖预设）
  --sin-limpieza             保留元数据、附件和 JavaScript
  --info                     显示页数/图像/大小（不压缩）
```

示例：

```
python comprimir_pdf.py informe.pdf
python comprimir_pdf.py informe.pdf salida.pdf --preset baja
python comprimir_pdf.py informe.pdf --info
```

## 构建 EXE

```
%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:anycpu /optimize+ /out:ComprimirPDF.exe /reference:System.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /resource:comprimir_pdf.py,comprimir_pdf.py ComprimirPDFLauncher.cs AssemblyInfo.cs
python _patch_version.py ComprimirPDF.exe
```

- `ComprimirPDFLauncher.cs` 将 `comprimir_pdf.py` 作为资源嵌入，将其解压
  到 `%TEMP%\ComprimirPDF\`，并使用 PATH 中的 `pythonw.exe`/`python.exe` 运行
  （EXE 中不包含 Python）。
- `PDFCOMPRESSOR_APP_DIR` 使 `config.json` 和 `comprimir-pdf.log`
  保存在 EXE 旁边。
- `_patch_version.py` 使用 pywin32 重写 `RT_VERSION` 以添加
  `ProductDescription`（csc 不会生成它）。
- 中间文件（`*Launcher.cs`、`AssemblyInfo.cs`、
  `_patch_version.py`）在生成 EXE 后被删除。
- 需要用户 PATH 中安装有带依赖的 Python 3。
