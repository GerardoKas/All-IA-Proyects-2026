# Web to PDF Converter Pro 2026

![Web to PDF Converter Pro 2026](screenshot.png)

一款功能强大的图形界面 (GUI) 应用程序，可将整个网站或本地 HTML 文件转换为交互式 PDF 文档，支持递归导航、内部链接、嵌套书签以及高级内容清理。

## 主要功能

- 🌑 **深色模式**：现代且专业的界面 (Dark Mode)。
- 🔄 **递归下载**：按照链接抓取整个网站或本地文件夹。
- 📂 **文件夹检测**：如果你指定一个文件夹，它会自动查找并使用主文件（`index.html`、`default.htm`、`home.html` 等）。如果没有，则显示警告。
- 🔗 **智能链接**：本地页面之间的链接会自动转换为 PDF 内的内部跳转。
- 📑 **自动书签**：根据标题结构 (H1-H6) 生成索引（书签）。
- 🧹 **自动清理**：可选择隐藏重复的菜单、页眉和页脚，以获得更干净的 PDF。
- ⚡ **移除 JavaScript**：可在转换前移除所有 JavaScript 代码。
- 📝 **自定义规则**：通过可配置的 JSON 文件实现的高级元素移除系统。
- 💻 **本地支持**：稳健处理 Windows 路径、空格、重音符号、`%`、`#`、`&`、括号及其他特殊字符（正确的 URI 编码）。
- ✍️ **覆盖确认**：如果目标 PDF 已存在，则在替换前请求确认。
- 🗑️ **跳过空页面**：检测并跳过仅包含菜单/横幅而无实际内容的页面（段落、标题、图片或表格很少）。其链接仍会被抓取。
- 💾 **持久化**：在多次运行之间记住你的上次配置。
- 📦 **独立可执行文件**：便携版本，无需安装依赖（使用系统 Python）。

## 系统要求

- Python 3.8+（在 PATH 中）
- [Playwright](https://playwright.dev/python/docs/intro)（渲染引擎）
- [PySide6](https://doc.qt.io/qtforpython-6/)（图形界面）
- [pypdf](https://pypdf.readthedocs.io/en/stable/)（PDF 处理）

## 安装

### 选项 1：可执行文件（推荐）
1. 运行 `WebToPDF.exe` — 无需安装 Python 依赖。
2. 如果你想使用自定义规则，还请一并复制 `removal_rules.json` 文件。

### 选项 2：从源代码
1. 克隆或下载此仓库。
2. 安装所需的依赖（也可使用 `instalar-dependencias.bat`）：
   ```bash
   pip install -r requirements.txt
   ```
3. 为 Playwright 安装 Chromium 浏览器：
   ```bash
   python -m playwright install chromium
   ```
4. 运行应用程序：
   ```bash
   python web_to_pdf.py
   ```

## 用法

1. 运行应用程序：
   - **可执行文件**：双击 `WebToPDF.exe`
   - **源代码**：`python web_to_pdf.py`
2. 输入网站的 **URL**，选择一个 **本地 HTML 文件**，或指定一个 **文件夹**（将自动使用其主文件）。
3. 选择最终 PDF 的 **目标路径**。
4. 配置可用选项：
   - **深度**：抓取层级（0 = 一个页面，1+ = 子页面）
   - **仅同一域名**：将抓取限制在原始域名内
   - **同一根文件夹**：将抓取限制在初始文件/URL 所在的文件夹内
   - **嵌套书签**：根据标题生成自动索引
   - **清理菜单/页眉**：隐藏重复的元素
   - **移除 JavaScript**：移除所有 JavaScript 代码
   - **使用自定义规则**：应用 `removal_rules.json` 中的规则
   - **跳过空页面**：跳过没有有用内容的页面（默认启用）
5. 点击 **开始完整下载**。

## 高级配置

### 自定义规则 (removal_rules.json)

`removal_rules.json` 文件允许你配置在转换期间要移除的特定元素：

```json
{
  "categories": {
    "navigation": {
      "description": "导航和菜单元素",
      "selectors": ["nav", ".navbar", ".menu", ".sidebar"]
    },
    "advertisements": {
      "description": "广告和促销横幅",
      "selectors": [".ad", ".banner", ".sponsored"]
    }
  },
  "text_based_removal": {
    "keywords": ["advertisement", "subscribe", "follow us"]
  }
}
```

**可用类别：**
- `navigation`：菜单和导航
- `headers_footers`：页眉和页脚
- `advertisements`：广告
- `social_media`：社交媒体小部件
- `overlays_popups`：模态窗口
- `side_content`：侧边内容
- `forms_interactive`：表单
- `custom_selectors`：自定义选择器

### 自定义

添加你自己的选择器：
1. 编辑 `removal_rules.json`
2. 将你的选择器添加到现有类别中
3. 或根据需要创建新类别
4. 在界面中启用"使用自定义规则"

## 使用的技术

- **Python**：主要语言。
- **PySide6**：图形界面框架。
- **Playwright**：用于将网页精确渲染为 PDF。
- **pypdf**：用于合并文档和修正内部链接。
- **csc.exe**：编译独立可执行文件（带嵌入脚本的 C# 启动器）。

## 项目文件

- `web_to_pdf.py`：主应用程序
- `WebToPDF.exe`：独立可执行文件（使用 `csc.exe` 生成）
- `WebToPDFLauncher.cs`：用于编译 exe 的 C# 启动器
- `_patch_version.py`：用于写入 exe 版本元数据的脚本
- `requirements.txt`：Python 依赖
- `removal_rules.json`：移除规则配置
- `instalar-dependencias.bat`：Python 及依赖的自动安装程序
- `screenshot.png`：应用程序运行时的截图

---
*为 GerardProjects 开发 - 2026*
