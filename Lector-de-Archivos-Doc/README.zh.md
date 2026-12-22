# 读取 .doc 文件的程序

用于查看旧版 Word 文档（`.doc`）的浏览器，支持提取文本并保存为 `.txt`。

![.doc 阅读器](screenshot.png)

## 环境要求

- Python 3.8+ 及 `tkinter`
- `tkinterdnd2` 用于拖放
- 提取文本需要：Microsoft Word（通过 `pywin32`）或 LibreOffice（`soffice`）

## 安装

```bat
instalar-dependencias.bat
```

## 使用

- 可执行文件：`LectorDoc.exe`
- 脚本：`python gui_doc.py`
- 命令行：`python leer_doc.py archivo.doc [salida.txt]`

图形界面可打开 `.doc`、在屏幕上查看并保存为文本。也支持将文件拖入窗口。

## 文件

| 文件 | 说明 |
|---|---|
| `gui_doc.py` | 带拖放功能的 tkinter 图形界面 |
| `leer_doc.py` | 通过 Word COM 或 LibreOffice 提取文本 |
| `LectorDoc.exe` | 启动器可执行文件 |
| `App.ico` | 应用程序图标 |
| `requirements.txt` | Python 依赖项 |
