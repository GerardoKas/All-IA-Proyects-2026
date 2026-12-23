# Lector-MarkDown

一个用于查看带格式和图片（`.svg`、`.jpg`、`.jpeg`、`.png`、`.gif`）的 Markdown 文件的小型桌面应用，支持导出为自包含的 HTML 文件。

## 安装依赖项

双击 **instalar-lector-markdown.bat**。它会检查你已安装的 Python，确认哪些所需软件包已可用，并仅安装缺失的软件包。

所需软件包：

- `PyQt6`
- `PyQt6-WebEngine`
- `markdown`
- `pygments`

## 运行

如需一个使用你已安装的 Python 和依赖项的轻量级启动器，请双击 **Lector-MarkDown.exe**。

安装依赖项后，双击 **instalar-lector-markdown.bat**。

如果依赖项已安装在你的 Python 环境中，你也可以运行：

```bash
python lector_markdown.py
```

从应用打开 Markdown 或图片文件，或直接传入文件路径：

```bash
python lector_markdown.py path/to/file.md
python lector_markdown.py path/to/image.png
```

你也可以将受支持的文件拖放到窗口上。

## 导出 HTML

使用 **File → Save as HTML** 或按 `Ctrl+S`。生成的 HTML 文件将其 CSS 包含在文档内部，图片以 data URI 形式嵌入，因此无需外部文件即可打开。
