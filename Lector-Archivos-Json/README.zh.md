# JSON 文件查看器

用于读取和可视化 JSON 文件的 Python 桌面应用程序（Tkinter）。

## 功能

- 使用文件对话框打开 `.json` 文件（Ctrl+O）
- **结构视图**：可展开的对象和数组树，带数据类型和值预览
- **文本视图**：带语法高亮的格式化 JSON（键、字符串、数字、布尔值、null）
- 带匹配高亮的搜索器
- 检测语法错误并高亮显示准确的行
- 编辑并保存 JSON（Ctrl+S / 另存为）
- 将 `.json` 文件拖放到窗口
- 将格式化的 JSON 复制到剪贴板
- 在浅色模式（Windows 原生主题）和深色模式之间切换

## 环境要求

- Python 3.10 或更高版本（大多数 Python 安装默认包含 Tkinter）

## 安装依赖

该项目不使用外部依赖（仅标准库）。即便如此，仍包含一个安装脚本：

```bat
instalador-de-dependencias.bat
```

## 使用方法

```bat
python json_viewer.py archivo.json
```

或者，如果 `.py` 文件已关联 Python，直接双击 `json_viewer.py` 即可。

你也可以将 JSON 文件的路径作为参数传入以直接打开它：

```bat
python json_viewer.py C:\ruta\a\archivo.json
VisorJson.exe C:\ruta\a\archivo.json
```

1. 菜单 **文件 → 打开 JSON 文件**（或 Ctrl+O）
2. 使用 **结构** 标签页（树）或 **格式化 JSON**（文本）进行浏览
3. 使用 **搜索** 字段高亮 JSON 中的文本

## 文件

| 文件 | 描述 |
|---|---|
| `json_viewer.py` | 主应用程序 |
| `requirements.txt` | 依赖项（空：仅标准库） |
| `instalador-de-dependencias.bat` | 检查 Python 并安装依赖项 |
