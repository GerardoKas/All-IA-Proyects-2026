# UnTextArea - Python Text Editor

一个从 Java Swing 转换为 Python Tkinter 的简单文本编辑器，并带有附加功能。

## 功能

- **文件操作**：新建、打开、保存
- **编辑**：撤销/重做、复制/粘贴、全选
- **搜索**：查找和替换文本
- **主题**：浅色和深色模式
- **缩放**：增大/减小字体大小
- **命令执行**：在编辑器中运行 CMD 命令并显示输出
- **命令历史**：将已执行的命令保存到 `command_history.json`
- **拖放文件**：从资源管理器插入文件（需要 tkinterdnd2）

## 安装

### 要求
- Python 3.7 或更高版本
- tkinter（通常随 Python 一起安装）

### 拖放功能的可选依赖
```bash
pip install tkinterdnd2
```

或安装所有依赖：
```bash
pip install -r requirements.txt
```

## 使用

### 运行应用程序
```bash
python untextarea.py
```

### 打开特定文件
```bash
python untextarea.py archivo.txt
```

## 拖放功能

当您将文件从资源管理器拖到文本区域时，会出现一个包含选项的对话框：

- **是**：仅添加文件的链接/路径
- **否**：添加文件的完整内容
- **取消**：不做任何操作

## 键盘快捷键

- `Ctrl+Shift+N`：新建文件
- `Ctrl+A`：打开文件
- `Ctrl+G`：保存文件
- `Ctrl+Z`：撤销
- `Ctrl+Y`：重做
- `Ctrl+C`：复制
- `Ctrl+V`：粘贴
- `Ctrl+E`：全选
- `Ctrl+F`：查找
- `Ctrl+H`：替换
- `F3`：查找所选内容
- `Ctrl+Plus`：放大 +
- `Ctrl+Minus`：缩小 -

## 配置文件

- `command_history.json`：已执行命令的历史记录
- `requirements.txt`：项目依赖项

## 说明

- 窗口始终保持在前台（与原版一致）
- 命令历史保留最近 50 条命令
- 主题即时应用，无需重启
- 兼容 Windows、Linux 和 macOS
