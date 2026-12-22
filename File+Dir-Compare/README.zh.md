# File + Dir Compare

带有 tkinter 界面和 CLI 比较器的文件和文件夹比较工具。

![File + Dir Compare](screenshot.png)

## 工具

- `FileCompare.exe` / `file_compare_gui.py`：比较两个文本文件并显示统一或上下文 diff。
- `DirectoryCompare.exe` / `dir_compare_gui.py`：递归比较两个文件夹，检测仅存在于一侧或不同的文件，并允许查看 diff。
- `file_compare.py`：带退出代码的 CLI 比较器（`0` 相同，`1` 不同，`2` 错误）。

## 要求

仅需 Python 标准库（包含 `tkinter`）。

## 安装

```bat
instalar-dependencias.bat
```

## 用法

- 文件 GUI：`FileCompare.exe` 或 `python file_compare_gui.py`
- 文件夹 GUI：`DirectoryCompare.exe` 或 `python dir_compare_gui.py`
- CLI：`python file_compare.py archivo_a archivo_b --unified --ignore-whitespace`

## 文件

| 文件 | 说明 |
|---|---|
| `file_compare_gui.py` | 文件比较 GUI |
| `dir_compare_gui.py` | 文件夹比较 GUI |
| `file_compare.py` | CLI 比较器 |
| `FileCompare.exe` | 文件 GUI 可执行文件 |
| `DirectoryCompare.exe` | 文件夹 GUI 可执行文件 |
| `App.ico` | 应用程序图标 |
