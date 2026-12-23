# Visor PDF

![Visor PDF](screenshot.png)

Lightweight, fast PDF viewer. Renders **only the visible page** on demand (PyMuPDF + Pillow): large documents are never fully loaded into memory — just the lazy PDF handle and the current page pixmap.

## Features

- Navigation: first/prev/next/last buttons, page number entry, arrow keys, PageUp/PageDown, Home/End.
- Zoom: `Ctrl` + `+`/`-`, `Ctrl` + mouse wheel, "Width" (fit to width) and "Page" (whole page) buttons and `Ctrl+0`.
- Bookmarks: side panel with the document outline (TOC); click to jump to a page.
- File menu with **Recent files** (last 10 PDFs, stored in config.json).
- Drag and drop: drop a `.pdf` onto the window to open it.
- Status bar showing the current page and zoom level.
- Context menu (copy/paste) on the page field.

## Requirements

- Python 3.9+
- `pymupdf`, `Pillow` and `tkinterdnd2` (optional, for drag and drop)

## Install

Run **instalar-visor-pdf.bat** (installs Python if missing and dependencies via pip).

## Usage

- `VisorPDF.exe`
- or `python visor_pdf.py [file.pdf]`

## Performance

- A single pixmap in memory (the visible page) + a 1-page cache for fast back/forward.
- Huge pages (>60 MP) are not cached to save RAM.
- The document is opened lazily with PyMuPDF: nothing is rasterized until shown.
