# 日历创建器

用于生成 HTML/PDF 月度与年度日历的 Qt 应用程序，具有模板、纵向/横向方向、打印和西班牙节假日。

![日历创建器](screenshot.png)

## 要求

- Python 3.8+
- PyQt5 和 PyQtWebEngine（参见 `requirements.txt`）

## 安装

```bat
instalar.bat
```

或手动：

```bat
pip install -r requirements.txt
```

## 用法

- 可执行文件：`CreadorCalendarios.exe`
- 脚本：`python calendar_qt_renewed.py`

选择月/年、月度/年度视图、方向和节假日地区。使用打印或导出 PDF 按钮。

## 结构

| 文件 | 说明 |
|---|---|
| `calendar_qt_renewed.py` | 主 PyQt5 应用程序 |
| `holidays_es.py` | 西班牙的节假日和地区 |
| `templates/` | 日历 HTML 模板 |
| `CreadorCalendarios.exe` | 启动器可执行文件 |
| `App.ico` | 应用程序图标 |
