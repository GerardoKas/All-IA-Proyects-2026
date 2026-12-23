# Visor PDF

![Visor PDF](screenshot.png)

轻量快速的 PDF 查看器。按需**仅渲染当前可见页面**（PyMuPDF + Pillow）：大文档不会全部载入内存——只有惰性 PDF 句柄和当前页的 pixmap。

## 功能

- 翻页：首页/上一页/下一页/末页按钮、页码输入框、方向键、PageUp/PageDown、Home/End。
- 缩放：`Ctrl` + `+`/`-`、`Ctrl` + 鼠标滚轮、“适应宽度”和“整页”按钮和 `Ctrl+0`。
- 书签：侧边面板显示文档大纲（TOC），点击跳转到对应页。
- 拖放：将 `.pdf` 拖入窗口即可打开。
- 状态栏显示当前页码和缩放比例。
- 页码输入框带右键菜单（复制/粘贴等）。

## 环境要求

- Python 3.9+
- `pymupdf`、`Pillow` 和 `tkinterdnd2`（可选，用于拖放）

## 安装

运行 **instalar-visor-pdf.bat**（如缺少 Python 会自动安装，并通过 pip 安装依赖）。

## 使用

- `VisorPDF.exe`
- 或 `python visor_pdf.py [文件.pdf]`

## 性能

- 内存中只有一个 pixmap（当前页）+ 1 页缓存用于快速前后翻页。
- 超大页面（>60 兆像素）不缓存以节省内存。
- 文档以惰性模式打开：未显示的页面不会被光栅化。
