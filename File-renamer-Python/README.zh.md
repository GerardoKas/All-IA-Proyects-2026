# File Renamer

用于批量重命名文件的 Python GUI 应用程序（tkinter）。

## 功能

- 使用 **Browse** 打开文件夹，或从资源管理器中拖放文件和文件夹（DnD）。
- 可选的递归列表（**Subfolders**），带相对路径。
- 勾选 **Directories** 以重命名文件夹而不是文件。
- 使用通配符过滤文件（`*.txt`、`*Compilado*`、`ANALISIS\*.htm`）+ **Update** 按钮。
- **Select All**、**Deselect All**、**Clear** 以及内联编辑（双击）。
- 带应用操作的上下文菜单。
- Find/Replace、Prefix/Suffix、Numbering、更改扩展名以及 **Case** 下拉框（Original/UPPERCASE/lowercase/Title Case/Sentence case）。
- 预设和最近使用的文件夹。
- **Preview**、**Rename** 和 **Undo**（生成 `undo_rename.bat`）。
- 使用 `csc.exe` 生成的 EXE，内嵌 `FileRenamer.py`（`FileRenamer.exe` / `FileRenamer-csc.exe`）；需要在 PATH 中安装 Python。
- 项目文件夹中的 `FileRenamer.log` 记录错误，并在每次打开时重置。

## 环境要求

- Python 3.x（包含 tkinter）。
- 用于拖放的 `tkinterdnd2`（可选；没有它应用仍可运行，但没有 DnD）。

## 安装

运行 `instalar-dependencias.bat` 或 `pip install -r requirements.txt`。

## 使用方法

- `python FileRenamer.py`
- 或运行 `FileRenamer.exe` / `FileRenamer-csc.exe`（需要 Python 位于 PATH 中）。

然后：选择/拖入一个文件夹，调整选项，使用 **Preview** 和 **Rename**。

## 许可证

MIT
