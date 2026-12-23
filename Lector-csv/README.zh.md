# CSV 读取器

带 tkinter 界面的 CSV 文件查看器。读取使用 `;`、`,`、制表符或 `|` 作为分隔符的 CSV，检测 UTF-8/Latin-1 编码，并显示带金额合计的可排序表格。

![CSV 读取器](screenshot.png)

## 环境要求

仅 Python 标准库（包含 `tkinter`）。

## 安装

```bat
instalar-dependencias.bat
```

## 使用方法

- 可执行文件：`LectorCSV.exe`
- 脚本：`python lector_csv.py`

1. 使用 **浏览...** 选择一个 `.csv`，或输入路径。
2. 按 **读取 CSV**。
3. 点击表头对列进行排序。

## 文件

| 文件 | 描述 |
|---|---|
| `lector_csv.py` | GUI 应用程序 |
| `LectorCSV.exe` | 启动可执行文件 |
| `App.ico` | 应用程序图标 |
| `requirements.txt` | 无外部依赖 |
