# Markdown Viewer

A small desktop app for viewing Markdown files with formatting and images (`.svg`, `.jpg`, `.jpeg`, `.png`, `.gif`), with export to self-contained HTML files.

## Install dependencies

Double-click **Install Dependencies.bat**. It checks your installed Python, verifies which required packages are already available, and installs only the missing ones.

Required packages:

- `PyQt6`
- `PyQt6-WebEngine`
- `markdown`
- `pygments`

## Run

For a lightweight launcher that uses your installed Python and dependencies, double-click **MarkdownViewer.exe**.

After installing dependencies, double-click **Run Markdown Viewer.bat**.

If the dependencies are installed in your Python environment, you can also run:

```bash
python markdown_viewer.py
```

Open a Markdown or image file from the app, or pass a file path directly:

```bash
python markdown_viewer.py path/to/file.md
python markdown_viewer.py path/to/image.png
```

You can also drag and drop a supported file onto the window.

## Export HTML

Use **File → Save as HTML** or press `Ctrl+S`. The generated HTML file contains its CSS inside the document, and images are embedded as data URIs, so it can be opened without external files.
