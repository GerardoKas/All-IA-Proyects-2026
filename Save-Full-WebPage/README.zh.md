# Py-Save-Full-WebPage

将完整网页保存为**单个自包含的 HTML 文件**：所有 CSS、JavaScript 和图片都以内联方式嵌入（base64 data URI），因此该文件无需外部依赖即可离线运行。

## 功能

- 按 URL（http/https）下载网页，以及本地文件（`.html`、`file://` 或 Windows 路径）
- 可选择保留原始文件的修改日期（本地页面）
- 可为输出文件名设置后缀（例如 `-Compiled`）
- 将外部样式表内联嵌入为 `<style>`，并重写 CSS 中的 `url(...)`
- 将外部脚本内联嵌入为 `<script>`
- 将图片（`<img>`、内联样式、视频、音频）转换为 data URI
- 每个资源限制 15 MB，以避免文件过大
- 基于 tkinter 的图形界面（GUI）：文件选择器、进度条和设置持久化
- 设置保存在可执行文件旁的 `settings.json` 中（URL、输出路径和窗口几何尺寸）

## 要求

- Python 3.10+
- 依赖项：`requests`、`beautifulsoup4`、`lxml`（见 `requirements.txt`）

## 安装

选项 1 — 自动脚本（Windows）：

```
dependencies-installer.bat
```

选项 2 — 手动：

```
pip install -r requirements.txt
```

## 使用

### 图形界面

```
python save_webpage_gui.py
```

1. 输入 URL（`https://example.com`）或通过**浏览...**选择一个本地文件
2. 选择保存结果的位置（默认 `pagina.html`）
3. 点击**生成**

### 命令行

```
python save_webpage.py [--keep-date] [--suffix TEXT] <url_或_本地文件> [输出.html]
```

- `--keep-date`（或 `-k`）：将原始文件的修改日期复制到生成的 HTML（仅本地页面）
- `--suffix`（或 `-s`）：在扩展名之前添加到文件名中的文本，例如 `--suffix "-Compiled"` 会生成 `pagina-Compiled.html`
- `--same-name`：保留原始文件的名称和路径（仅本地页面）；后缀会添加到该名称上
- `--delete-original`（或 `-d`）：保存后将原始文件送入回收站（仅本地页面）

示例：

```
python save_webpage.py https://ejemplo.com pagina.html
python save_webpage.py --keep-date C:\MisWebs\index.html pagina.html
python save_webpage.py --suffix "-Compilado" ./mi_pagina.html
```

## 项目结构

| 文件 | 描述 |
|---|---|
| `save_webpage.py` | 主要逻辑：下载并重写资源 |
| `save_webpage_gui.py` | tkinter 图形界面 |
| `requirements.txt` | Python 依赖项 |
| `dependencies-installer.bat` | 自动依赖安装程序（Windows） |
| `abrir_paginas_guardadas.bat` | 批量处理已保存的页面（`*_files`/`*_archivos`）：生成 `-Compiled` 版本并可选择删除原始文件 |
| `settings.json` | GUI 保存的设置（自动生成） |

## 说明

- 输出格式为包含嵌入资源的单个 HTML（等效于 MHT，但兼容性更好）。
- 无法下载的资源（被阻止、过大等）会保留其原始 URL。
- 要将 GUI 打包为 `.exe`：`pip install pyinstaller` 和 `pyinstaller --onefile --windowed save_webpage_gui.py`（设置将保存在 `.exe` 旁边）。
