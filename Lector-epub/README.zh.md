# My EPUB Reader By GCM

一个简单、依赖极少的 Windows EPUB 阅读器，使用 Python 和 tkinter 构建。

## 功能

- 通过 **File > Open EPUB** (`Ctrl+O`)、命令行参数或**拖放**到窗口来打开 `.epub` 文件
- 使用 **Prev / Next** 按钮或 **Left / Right** 方向键进行章节导航
- 使用**鼠标滚轮**、**Up / Down** 方向键或 **PgUp / PgDn** 滚动
- 目录侧边栏（`Ctrl+T`）
- 每本书可保存/恢复书签（`Ctrl+B`）
- 可调整字体大小（`Ctrl+` / `Ctrl-`）
- 封面图片显示（JPEG 封面需要 Pillow；PNG/GIF 开箱即用）

## 使用 EXE

`My_EPUB_Reader_By_GCM.exe` 内嵌了 Python 代码（`epub_reader.py`）
——你只需分发这一个文件即可。它**不**包含
Python 解释器：它会使用电脑上已安装的 Python 来启动脚本
（它会依次在 PATH 中查找 `pythonw.exe`、`python.exe`、`pyw.exe` 和 `py.exe`）。

首次运行时，如果 EXE 旁边没有 `epub_reader.py`，它会自动
解压出来（书签和设置就存放在它旁边）。如果 EXE 旁边
已经存在 `epub_reader.py`，则使用该文件——删除它即可
从内嵌副本中刷新。

- 双击 EXE 打开阅读器。
- 你也可以直接传入 EPUB：

```powershell
.\My_EPUB_Reader_By_GCM.exe "C:\path\to\book.epub"
```

或将 `.epub` 文件拖放到阅读器窗口上。

## 环境要求

- 已安装 Python 3.10+（推荐 3.13）——EXE 和从源代码运行都需要它
- `requirements.txt` 中列出的依赖项：
  - `tkinterdnd2` 用于拖放支持（可选——没有它应用也能正常降级运行）
  - `Pillow` 用于 JPEG 封面图片

如果未安装 Python，请先运行 `instalar_python.bat`。然后双击
`instalar_dependencias.bat` 安装依赖项，或手动安装：

```powershell
pip install -r requirements.txt
```

## 从源代码运行

```powershell
python epub_reader.py
```

或双击 `iniciar_reader.bat`。

你也可以直接传入 EPUB：

```powershell
python epub_reader.py "C:\path\to\book.epub"
```

## 重新构建 EXE

构建过程会将 `epub_reader.py`（gzip + Base64）嵌入到 `embedded_script.cs`，
并使用 .NET Framework 编译器（`csc.exe`，Windows 自带）
编译 `launcher.cs`。双击 `compilar_exe.bat`，或运行：

```powershell
powershell -ExecutionPolicy Bypass -File compilar_exe.ps1
```

## 键盘快捷键

| 快捷键 | 操作 |
|---|---|
| `Ctrl+O` | 打开 EPUB |
| `Ctrl+B` | 添加书签 |
| `Ctrl+T` | 切换目录 |
| `Ctrl+` / `Ctrl-` | 增大 / 减小字体大小 |
| `Up` / `Down` | 滚动一行 |
| `PgUp` / `PgDn` | 滚动一页 |
| `Left` / `Right` | 上一章 / 下一章 |
| 鼠标滚轮 | 滚动 |

## 说明

- 书签存储在脚本/可执行文件旁边的 `epub_bookmarks.json` 中。
- EPUB 文件仅使用 Python 标准库解析（它们是 XHTML 的 ZIP 压缩包）；不需要任何电子书框架依赖项。
