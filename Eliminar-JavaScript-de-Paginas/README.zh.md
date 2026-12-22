# Py-Eliminar-JavaScript-de-Paginas

一个用于从 HTML 文件中删除 JavaScript 的简单 Python 工具（CLI），外加一个 `.bat`，它会自动查找文件夹中所有 `.html`/`.htm` 并将其传递给脚本。

## 删除内容

- `<script>...</script>` 标签（内联以及带外部 `src`）
- 自闭合 `<script ... />` 标签
- 内联事件属性：`onclick`、`onload`、`onmouseover` 等
- `href`/`src` 中的 `javascript:` URL（会被替换为 `#`）

## 文件

| 文件 | 说明 |
|---|---|
| `remove_js.py` | 主 CLI 脚本 |
| `limpiar_web.bat` | 递归查找 `.html`/`.htm` 并就地清理 |
| `dependencies-installer.bat` | 使用 pip 安装依赖 |
| `requirements.txt` | 依赖项（无：仅使用标准库） |

## 用法

### 选项 1：直接运行 Python 脚本

```bash
# 在原文件旁创建 archivo.sin-js.html
python remove_js.py pagina.html

# 覆盖原始文件
python remove_js.py --in-place pagina.html

# 处理整个文件夹（递归）
python remove_js.py --in-place --recursivo ./mi_sitio

# 多个文件
python remove_js.py --in-place a.html b.htm c.html
```

### 选项 2：批处理文件（双击）

运行 `limpiar_web.bat`。它接受一个可选目录作为参数：

```bat
limpiar_web.bat                      REM 处理 .bat 所在的文件夹
limpiar_web.bat "C:\ruta\mi_sitio"   REM 处理指定的目录
```

它查找目录内（包括子文件夹）的所有 `.html`/`.htm` 并直接就地修改。

> **注意：** `.bat` 会修改原始文件。如有需要，请在使用前做好备份。

## 安装依赖

该脚本不需要外部库。即便如此，你仍可以运行 `dependencies-installer.bat`（或 `pip install -r requirements.txt`）来准备好环境。
