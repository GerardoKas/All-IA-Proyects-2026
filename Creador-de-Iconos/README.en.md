# Icon Creator

Local web editor to convert an image into a multi-resolution PNG or ICO icon. It is built with Flask and Pillow.

## Features

- Image upload via drag and drop or file selector
- Size, padding, background, border radius, zoom and offset adjustments
- Real-time preview
- PNG or ICO export (16/24/32/48/64/128/256 px)

## Requirements

- Python 3.8+
- `flask` and `pillow`

## Installation

```bat
instalar-dependencias.bat
```

## Usage

- Executable: `IconEditor.exe` (starts the server and opens the browser)
- Script: `python app.py` and open http://127.0.0.1:5000

## Files

| File | Description |
|---|---|
| `app.py` | Flask server and preview/export API |
| `templates/index.html` | Web interface |
| `IconEditor.exe` | Launcher executable |
| `App.ico` | Application icon |
| `requirements.txt` | Dependencies |
