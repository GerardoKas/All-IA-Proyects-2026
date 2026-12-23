# ArchiveInsight

Indexing and search within the contents of compressed files (zip, 7z, rar, tar, gz, bz2, iso).

It indexes the internal content of the archives in a SQLite database (`archives.db`)
and allows searching by name, extension, size, dates and internal folder.

![ArchiveInsight](screenshot.png)

## Requirements

- Python 3.8+ (with `tkinter`, included in the official Python installer for Windows)
- [7-Zip](https://www.7-zip.org/) installed (needed to scan; the app looks for `7z.exe`
  in `C:\Program Files\7-Zip\` or in the PATH)

Optional dependencies (the app works without them):

- `tkinterdnd2` -> drag and drop folders into the GUI

To install them: `pip install -r requirements.txt` or run `instalar-dependencias.bat`.

## Usage

### Graphical interface

```
python archive_insight.py
```

or from `ejecutar.bat` -> option 1.

- **Scan** tab: select a folder (the Browse button or drag it into the window),
  choose the archive types to index (zip, 7z, rar, iso, tar, gz, bz2) and press
  Scan to index their contents into `archives.db`.
- **Search** tab: filter by name, extension, internal folder, size (bytes)
  and date range.
- Context menu in results: open the archive's folder, copy path/name.
- Errors are logged in `archive_insight.log` (it is reset on each launch).
- The parameters (scan folder and search filters) are saved in
  `archive_insight_config.json` and restored when opening the app.

### Dedicated graphical searcher

```
python buscar.py
```

or from `ejecutar.bat` -> option 2.

![Buscador](screenshot-buscar.png)

- All the filters, with sizes in Bytes/KB/MB/GB and a results limit.
- Results sortable by clicking the table headers.
- Export results to CSV, open the archive or its folder, copy paths.
- Extract the entire archive or only the selected item (via 7-Zip).
- Drag a file or folder into the window to filter by its name.
- Errors are logged in `buscar.log` (it is reset on each launch).
- Shares `archive_insight_config.json` with the main GUI (its own section).

### Interactive menu

Double-click `ejecutar.bat` to open a menu with the two graphical interfaces.

## Notes

- Re-scanning a folder updates the record without duplicating results.
- Password-protected archives cannot be read (7-Zip returns an error and it is logged).
