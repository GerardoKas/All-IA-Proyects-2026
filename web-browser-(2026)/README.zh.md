# Web Browser 2026

基于 PyQt5 和 QtWebEngine 构建的带标签页的基础网页浏览器。

![网页浏览器](screenshot.png)

应用程序位于 `web_browser/` 子文件夹中。

## 要求

- Python 3.8+
- `PyQt5`、`PyQtWebEngine`、`requests`（见 `requirements.txt`）

## 安装

```bat
instalar-dependencias.bat
```

或手动：

```bat
cd web_browser
pip install -r requirements.txt
```

## 使用

- 可执行文件：`web_browser\NavegadorWeb.exe`
- 脚本：`cd web_browser && python browser.py`

## 文件

| 文件 | 描述 |
|---|---|
| `web_browser/browser.py` | 主应用程序 |
| `web_browser/NavegadorWeb.exe` | 启动用可执行文件 |
| `web_browser/icono-webbrowser.ico` | 应用程序图标 |
| `web_browser/requirements.txt` | 依赖项 |
| `web_browser/README.md` | 应用程序的详细 README |
| `requirements.txt` | 依赖项（根目录副本） |
| `instalar-dependencias.bat` | 依赖安装程序 |
