# ArchiveInsight

对压缩文件（zip、7z、rar、tar、gz、bz2、iso）内容的索引与搜索。

将压缩包的内部内容索引到 SQLite 数据库（`archives.db`）中，
并支持按名称、扩展名、大小、日期和内部文件夹进行搜索。

![ArchiveInsight](screenshot.png)

## 要求

- Python 3.8+（包含 `tkinter`，Windows 官方 Python 安装程序自带）
- 已安装 [7-Zip](https://www.7-zip.org/)（扫描所需；应用会在 `C:\Program Files\7-Zip\`
  或 PATH 中查找 `7z.exe`）

可选依赖（没有它们应用也能运行）：

- `tkinterdnd2` -> 将文件夹拖放到 GUI

安装方法：`pip install -r requirements.txt` 或运行 `instalar-dependencias.bat`。

## 使用

### 图形界面

```
python archive_insight.py
```

或从 `ejecutar.bat` -> 选项 1。

- **扫描**标签页：选择一个文件夹（"浏览"按钮或将文件夹拖入窗口），
  选择要索引的压缩包类型（zip、7z、rar、iso、tar、gz、bz2），然后按
  "扫描"将其内容索引到 `archives.db`。
- **搜索**标签页：按名称、扩展名、内部文件夹、大小（字节）
  和日期范围进行筛选。
- 结果中的右键菜单：打开压缩包所在文件夹、复制路径/名称。
- 错误记录在 `archive_insight.log` 中（每次打开时重置）。
- 参数（扫描文件夹和搜索筛选条件）保存在
  `archive_insight_config.json` 中，并在打开应用时恢复。

### 专用图形搜索器

```
python buscar.py
```

或从 `ejecutar.bat` -> 选项 2。

![Buscador](screenshot-buscar.png)

- 所有筛选条件，大小支持 Bytes/KB/MB/GB，并带结果数量限制。
- 点击表格表头可对结果排序。
- 将结果导出为 CSV，打开压缩包或其文件夹，复制路径。
- 提取整个压缩包或仅提取所选项目（通过 7-Zip）。
- 将文件或文件夹拖入窗口以按名称筛选。
- 错误记录在 `buscar.log` 中（每次打开时重置）。
- 与主 GUI 共用 `archive_insight_config.json`（独立分区）。

### 交互式菜单

双击 `ejecutar.bat` 会打开一个包含两个图形界面的菜单。

## 说明

- 重新扫描文件夹会更新记录，不会重复结果。
- 带密码的压缩包无法读取（7-Zip 返回错误并记录）。
