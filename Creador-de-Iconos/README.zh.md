# 图标创建器

本地 Web 编辑器，用于将图像转换为多分辨率的 PNG 或 ICO 图标。使用 Flask 和 Pillow 构建。

## 功能

- 通过拖放或文件选择器上传图像
- 尺寸、内边距、背景、圆角半径、缩放和平移调整
- 实时预览
- 导出 PNG 或 ICO（16/24/32/48/64/128/256 px）

## 要求

- Python 3.8+
- `flask` 和 `pillow`

## 安装

```bat
instalar-dependencias.bat
```

## 用法

- 可执行文件：`IconEditor.exe`（启动服务器并打开浏览器）
- 脚本：`python app.py` 并打开 http://127.0.0.1:5000

## 文件

| 文件 | 说明 |
|---|---|
| `app.py` | Flask 服务器和预览/导出 API |
| `templates/index.html` | Web 界面 |
| `IconEditor.exe` | 启动器可执行文件 |
| `App.ico` | 应用程序图标 |
| `requirements.txt` | 依赖项 |
