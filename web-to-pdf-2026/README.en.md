# Web to PDF Converter Pro 2026

![Web to PDF Converter Pro 2026](screenshot.png)

A powerful application with a graphical interface (GUI) to convert entire websites or local HTML files into interactive PDF documents, with support for recursive navigation, internal links, nested bookmarks and advanced content cleaning.

## Main Features

- 🌑 **Dark Mode**: Modern and professional interface (Dark Mode).
- 🔄 **Recursive Download**: Crawls entire websites or local folders following links.
- 📂 **Folder detection**: If you specify a folder, it automatically finds and uses the main file (`index.html`, `default.htm`, `home.html`, etc.). If there is none, it shows an alert.
- 🔗 **Smart Links**: Links between local pages are automatically turned into internal jumps within the PDF.
- 📑 **Automatic Bookmarks**: Generates an index (bookmarks) based on the heading structure (H1-H6).
- 🧹 **Automatic Cleaning**: Option to hide repetitive menus, headers and footers for a cleaner PDF.
- ⚡ **JavaScript Removal**: Option to remove all JavaScript code before conversion.
- 📝 **Custom Rules**: Advanced element removal system via a configurable JSON file.
- 💻 **Local Support**: Robust handling of Windows paths, spaces, accents, `%`, `#`, `&`, parentheses and other special characters (correct URI encoding).
- ✍️ **Overwrite confirmation**: If the destination PDF already exists, it asks for confirmation before replacing it.
- 🗑️ **Skip empty pages**: Detects and skips pages that only contain menus/banners without real content (few paragraphs, headings, images or tables). Their links are still crawled.
- 💾 **Persistence**: Remembers your last settings between runs.
- 📦 **Standalone Executable**: Portable version with no need to install dependencies (uses the system Python).

## System Requirements

- Python 3.8+ (in the PATH)
- [Playwright](https://playwright.dev/python/docs/intro) (Rendering engine)
- [PySide6](https://doc.qt.io/qtforpython-6/) (Graphical interface)
- [pypdf](https://pypdf.readthedocs.io/en/stable/) (PDF manipulation)

## Installation

### Option 1: Executable (Recommended)
1. Run `WebToPDF.exe` - no need to install Python dependencies.
2. Also copy the `removal_rules.json` file if you want to use custom rules.

### Option 2: From Source Code
1. Clone or download this repository.
2. Install the necessary dependencies (also with `instalar-dependencias.bat`):
   ```bash
   pip install -r requirements.txt
   ```
3. Install the Chromium browser for Playwright:
   ```bash
   python -m playwright install chromium
   ```
4. Run the application:
   ```bash
   python web_to_pdf.py
   ```

## Usage

1. Run the application:
   - **Executable**: Double-click `WebToPDF.exe`
   - **Source code**: `python web_to_pdf.py`
2. Enter the site's **URL**, select a **local HTML file**, or specify a **folder** (it will use its main file automatically).
3. Select the **destination path** for the final PDF.
4. Configure the available options:
   - **Depth**: Crawl levels (0 = one page, 1+ = subpages)
   - **Same domain only**: Limits crawling to the original domain
   - **Same root folder**: Restricts crawling to the folder of the initial file/URL
   - **Nested bookmarks**: Generates an automatic index based on headings
   - **Clean menus/headers**: Hides repetitive elements
   - **Remove JavaScript**: Removes all JavaScript code
   - **Use custom rules**: Applies rules from `removal_rules.json`
   - **Skip empty pages**: Skips pages without useful content (enabled by default)
5. Click **START FULL DOWNLOAD**.

## Advanced Configuration

### Custom Rules (removal_rules.json)

The `removal_rules.json` file allows you to configure specific elements to remove during conversion:

```json
{
  "categories": {
    "navigation": {
      "description": "Navigation and menu elements",
      "selectors": ["nav", ".navbar", ".menu", ".sidebar"]
    },
    "advertisements": {
      "description": "Advertising and promotional banners",
      "selectors": [".ad", ".banner", ".sponsored"]
    }
  },
  "text_based_removal": {
    "keywords": ["advertisement", "subscribe", "follow us"]
  }
}
```

**Available categories:**
- `navigation`: Menus and navigation
- `headers_footers`: Headers and footers
- `advertisements`: Advertising
- `social_media`: Social media widgets
- `overlays_popups`: Modal windows
- `side_content`: Side content
- `forms_interactive`: Forms
- `custom_selectors`: Custom selectors

### Customization

To add your own selectors:
1. Edit `removal_rules.json`
2. Add your selectors to the existing categories
3. Or create new categories as needed
4. Enable "Use custom rules" in the interface

## Technologies Used

- **Python**: Main language.
- **PySide6**: Framework for the graphical interface.
- **Playwright**: For exact rendering of web pages to PDF.
- **pypdf**: For merging documents and fixing internal links.
- **csc.exe**: Compilation of the standalone executable (C# launcher with the embedded script).

## Project Files

- `web_to_pdf.py`: Main application
- `WebToPDF.exe`: Standalone executable (generated with `csc.exe`)
- `WebToPDFLauncher.cs`: C# launcher used to compile the exe
- `_patch_version.py`: Script to write the exe version metadata
- `requirements.txt`: Python dependencies
- `removal_rules.json`: Removal rules configuration
- `instalar-dependencias.bat`: Automatic installer of Python and dependencies
- `screenshot.png`: Screenshot of the application running

---
*Developed for GerardProjects - 2026*
