# PDF Editor

基于 tkinter 界面的桌面 PDF 编辑器：页面缩略图、页面删除/排序、书签、合并以及无文本页面的 OCR。

## 功能特性

- 所有页面的缩略图视图
- 选择/删除/重新排序页面
- 书签和文档元数据
- 拖放 PDF 文件
- 使用 Windows.Media.Ocr 对扫描页面进行 OCR（仅限 Windows 10/11）
- 配置持久化保存在 `settings.json` 中
- 应用程序日志保存在 `pdf_editor.log` 中

## 系统要求

- Python 3.8+ 带 `tkinter`
- `PyPDF2`、`Pillow`、`pdf2image`、`ttkwidgets`、`tkinterdnd2`
- `pymupdf`（可选，推荐）
- Poppler（`pdftoppm`/`pdfinfo`）用于通过 `pdf2image` 生成缩略图
- Windows 10/11 用于 OCR 功能

## 安装

```bat
instalar-dependencias.bat
```

## 使用方法

- 可执行文件：`PDF Editor.exe`
- 脚本：`python pdf_editor.py`

配置和日志保存在应用程序文件夹中。

## 文件

| 文件 | 描述 |
|---|---|
| `pdf_editor.py` | 主应用程序 |
| `settings.json` | 应用程序配置 |
| `PDF Editor.exe` | 可执行文件 |
| `pdf_editor.ico` | 应用程序图标 |
| `requirements.txt` | 依赖项 |
