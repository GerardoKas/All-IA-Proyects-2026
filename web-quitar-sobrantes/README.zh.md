# Web - 移除多余内容

![Web - 移除多余内容](screenshot.png)

使用 Python (tkinter) 的应用程序，用于清理本地网页：移除所有 JavaScript、删除 `removal_rules.json` 中指定的元素，并清除链接中的 `tppabs` 参数。在输出文件夹中生成一份干净的副本，不修改原始文件。

## 功能

- 移除所有 `<script>` 标签（外部和内联）以及所有 `<meta>` 标签。
- 移除 JavaScript 事件属性（`onclick`、`onload`、`onerror` 等）。
- 移除属性（`href`、`src`、`action` 等）中的 `javascript:` / `vbscript:` URL。
- 删除与 `removal_rules.json` 中 **CSS 选择器**匹配的元素（`categories.*.selectors` 和 `global_attributes.selectors`）。
- 删除包含 `text_based_removal` 中 **关键词**的小段文本（保守处理，以免删除整个页面）。
- 从属性（`href`、`src`、`action`、`formaction`、`poster`、`data`、`cite` 等）中的 URL 移除 `tppabs` 参数，并移除任意标签中的 `tppabs="..."` 属性（包括 `tppabs[...]` 变体）。
- 将所有文件复制到输出目录；HTML/HTM/XHTML/SDHTML 会被处理并始终重新生成。`*.js` 文件 **不会被复制**。其余文件按原样复制，但 **如果目标位置已存在则不再次复制**（跳过）。
- 复选框 **"保留之前的页面"** 使输出目录中已存在的 HTML **不重新生成**（保留之前的版本）；该设置会在会话之间记住。
- 复选框 **"跳过无扩展名的文件"** 使无扩展名的文件（例如 `LICENSE`、`.htaccess`）不被复制；该设置会在会话之间记住。

## 要求

- Python 3.10+（已用 3.13 测试）。
- 依赖项：`beautifulsoup4`、`tkinterdnd2`（拖放）、`lxml` + `cssselect`（加快按 CSS 选择器删除的速度；如果缺失则使用 BeautifulSoup，速度较慢）。使用 `instalar-dependencias.bat` 或 `pip install -r requirements.txt` 安装。

## 用法

1. 运行 `web_quitar_sobrantes.exe`（或使用 Python 运行 `web_quitar_sobrantes.py`）。
2. 指定 **输入文件夹**（要清理的网站）和 **输出文件夹**。
   - 你可以将文件夹拖到输入框中，或使用 **浏览**。
   - 输入和输出必须是不同的、且不相互嵌套的文件夹。
3. 按下 **开始**。根据需要可 **暂停/继续** 和 **停止**。
4. 进度条和日志会显示进度；完成后你会看到摘要（已清理的 HTML、已复制、已删除的脚本/选择器/文本/tppabs 以及错误）。

## 说明

- `removal_rules.json` 必须与应用程序放在一起（`web_quitar_sobrantes.py` / `.exe`）。
- 设置（输入/输出文件夹以及窗口大小/位置）保存在 `settings.json` 中，与应用程序放在一起。
- 日志文件 `web_quitar_sobrantes.log` 记录带有日期和时间的重要步骤：启动、已加载的规则、每个已处理/已复制/已跳过的文件以及最终摘要（每次打开时重置）。
- 尽可能保留原始编码；否则以 UTF-8 写入并调整 `<meta charset>`。
- `text_based_removal` 的清理刻意保守：只作用于包含关键词的小段文本块，以免删除主要内容。
