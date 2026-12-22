# creaCHM

使用 HTML Help Workshop（`hhc.exe`）从包含 HTML 文档和图片的文件夹生成 **CHM** 帮助文件（HTML Help）。

![creaCHM](screenshot.png)

## 功能特性

- 图形界面（tkinter）和命令行模式。
- 根据文件夹结构的层级目录树（TOC）；文件夹以自身名称显示且不可链接（避免 `hhc` 重复第一个子文件的名称）。
- 通过列表选择要包含/排除的 HTML 文件。
- 字母索引（`.hhk`）、可配置的起始主题和语言（`.hhp` 中的 `Language=`）。
- 选项：无标题（使用文件名）、verbose、仅项目、删除 `<a>` 链接和/或 JavaScript，以及去除链接的 `target` 属性（`target="_blank"` 在 CHM 查看器中不起作用；默认启用，可用 `--conservar-target` 禁用）。
- 可选净化：将站点复制到暂存文件夹（`_creachm_build`），并在编译前清理链接/脚本。
- 正确转义标题和路径中的 XML/INI；检测字符集（HTML 的 `charset=`）以免损坏重音字符。
- 验证 UNC 路径（输入和输出）、对 CP1252 中无法表示的名称发出警告，以及 `hhc.exe` 的真实返回码（成功时返回 1）。
- 文件夹/HTML 文件的拖放（需要 `tkinterdnd2`；没有它应用也照常运行）以及列表中的上下文菜单。
- 可配置的 CHM 查看器窗口大小和位置（默认 640×480，位于左上角），保存在 `config.json` 中。
- `config.json` 和 `creachm.log` 保存在应用程序文件夹中。

## 要求

- Python 3.x（包含 tkinter）。
- 用于编译的 HTML Help Workshop（`hhc.exe`）；没有它则仅生成 `.hhp/.hhc/.hhk` 项目。
- `tkinterdnd2`（可选）用于拖放：参见 `instalar-dependencias.bat`。

## 安装依赖

运行 `instalar-dependencias.bat` 或：

```
pip install -r requirements.txt
```

## 用法

### 可执行文件

双击 `creaCHM.exe`。启动器将 `creachm.py` 解压到 `%TEMP%\creaCHM`，在 PATH 中查找 `pythonw.exe`/`python.exe` 并运行 GUI。`config.json` 和 `creachm.log` 保存在 EXE 旁边（变量 `CREACHM_APP_DIR`）。应用图标为 `creaCHM.ico`（编译时通过 `/win32icon` 嵌入）。

### 图形界面

```
python creachm.py
```

1. 选择 HTML 文件夹后点击 **加载**（或将文件夹拖入窗口）。
2. 如有需要，在 **已包含** 和 **已排除** 之间移动文件（右键单击查看更多选项）。
3. 选择 `.chm` 输出、标题、语言、起始主题以及查看器窗口的大小/位置（宽、高、X、Y）。
4. 点击 **生成 CHM**。**停止** 取消操作。

### 命令行

```
python creachm.py CARPETA -o SALIDA.chm [opciones]
```

选项：

| 选项 | 说明 |
|---|---|
| `--language` | 语言代码，例如 `0x0C0A`（西班牙语） |
| `--title` | 帮助文件的标题 |
| `--solo-proyecto` | 仅生成 `.hhp/.hhc/.hhk`，不编译 |
| `--sin-titulos` | 使用文件名代替 `<title>` |
| `--limite N` | 仅处理前 N 个 HTML |
| `--verbose` | 显示进度 |
| `--gui` | 打开图形界面 |
| `--eliminar-links` | 删除 `<a>` 标签但保留文本 |
| `--eliminar-js` | 删除 `<script>` 和事件处理程序 |
| `--conservar-target` | 不从链接中去除 `target="_blank"`（在 CHM 中不起作用） |
| `--window-width N` | 查看器窗口宽度（默认 640） |
| `--window-height N` | 查看器窗口高度（默认 480） |
| `--window-x N` | 窗口 X 位置（默认 0） |
| `--window-y N` | 窗口 Y 位置（默认 0） |

## 生成的文件

- `project.hhp`、`project.hhc`、`project.hhk`：HTML Help 项目（位于输入文件夹中，若进行净化则位于 `_creachm_build` 中）。
- `config.json`：GUI 设置（路径、标题、语言、选项、已包含/已排除的文件、起始主题以及查看器窗口几何参数 `win_width`/`win_height`/`win_x`/`win_y`）。
- `creachm.log`：启动、关键操作和错误的日志（每次运行时重置）。

## 注意

- `project.hhp/.hhc/.hhk` 文件和 `_creachm_build` 文件夹会自动从 CHM 内容中排除，并在编译成功后送入回收站（在*仅项目*模式下它们会被保留，因为它们是结果）。
- 清理生成的文件时使用回收站；用户数据绝不会被永久删除。
- 包含 CP1252 之外字符的文件名/标题会生成警告：HTML Help 编译器是 ANSI 的。
