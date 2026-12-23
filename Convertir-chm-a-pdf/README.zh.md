# 将 CHM 转换为 PDF

用于将 HTML 帮助文件（`.chm`）转换为 PDF 的桌面应用程序。包含 tkinter GUI 以及 `chm2pdf.py` 中可复用的转换函数。

## 要求

- Python 3.8+ 及 `tkinter`
- PATH 中的 7-Zip（`7z.exe`）用于解压 CHM
- PATH 中的 `wkhtmltopdf` 用于生成 PDF

`requirements.txt` 中没有外部 Python 依赖。

## 安装

```bat
instalar-dependencias.bat
```

该脚本会检查 Python、`7z` 和 `wkhtmltopdf`，并在缺少某项时发出警告。

## 用法

- 可执行文件：`CHMtoPDF.exe`
- 脚本：`python convertir_chm_a_pdf.py`
- CLI：`python chm2pdf.py entrada.chm salida.pdf`

在 GUI 中选择 `.chm`、输出路径，并可选地启用将重音字符转换为 HTML 实体以提高兼容性。

## 文件

| 文件 | 说明 |
|---|---|
| `convertir_chm_a_pdf.py` | tkinter 图形界面 |
| `chm2pdf.py` | CHM 解压、索引解析和 PDF 生成 |
| `CHMtoPDF.exe` | 内嵌脚本的启动器可执行文件 |
| `App.ico` | 应用程序图标 |
| `requirements.txt` | 依赖项（仅注释：无 pip 包） |
| `instalar-dependencias.bat` | 外部要求检查 |

## 注意

- EXE 不是独立的：它需要 Python 以及 PATH 中的外部工具。
- 解压产生的临时文件会自动删除。
