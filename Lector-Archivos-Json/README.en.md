# JSON File Viewer

Python desktop application (Tkinter) to read and visualize JSON files.

## Features

- Open `.json` files with a file dialog (Ctrl+O)
- **Structure view**: expandable tree of objects and arrays with data types and value preview
- **Text view**: formatted JSON with syntax highlighting (keys, strings, numbers, booleans, null)
- Search with match highlighting
- Syntax error detection with the exact highlighted line
- Edit and save the JSON (Ctrl+S / Save As)
- Drag and drop `.json` files onto the window
- Copy formatted JSON to the clipboard
- Switch between light mode (native Windows theme) and dark mode

## Requirements

- Python 3.10 or higher (Tkinter included by default in most Python installations)

## Installing dependencies

The project does not use external dependencies (only the standard library). Even so, an installation script is included:

```bat
instalador-de-dependencias.bat
```

## Usage

```bat
python json_viewer.py archivo.json
```

or simply double-click `json_viewer.py` if Python is associated with `.py` files.

You can also pass the path of a JSON file as a parameter to open it directly:

```bat
python json_viewer.py C:\ruta\a\archivo.json
VisorJson.exe C:\ruta\a\archivo.json
```

1. Menu **File → Open JSON file** (or Ctrl+O)
2. Navigate with the **Structure** tab (tree) or **Formatted JSON** (text)
3. Use the **Search** field to highlight text within the JSON

## Files

| File | Description |
|---|---|
| `json_viewer.py` | Main application |
| `requirements.txt` | Dependencies (empty: standard library only) |
| `instalador-de-dependencias.bat` | Checks Python and installs dependencies |
