# CSV Reader

CSV file viewer with a tkinter interface. Reads CSV with `;`, `,`, tab or `|` separators, detects UTF-8/Latin-1 encoding and displays a sortable table with amount totals.

![CSV Reader](screenshot.png)

## Requirements

Only the Python standard library (`tkinter` included).

## Installation

```bat
instalar-dependencias.bat
```

## Usage

- Executable: `LectorCSV.exe`
- Script: `python lector_csv.py`

1. Select a `.csv` with **Browse...** or type the path.
2. Press **Read CSV**.
3. Click on the headers to sort columns.

## Files

| File | Description |
|---|---|
| `lector_csv.py` | GUI application |
| `LectorCSV.exe` | Launcher executable |
| `App.ico` | Application icon |
| `requirements.txt` | No external dependencies |
