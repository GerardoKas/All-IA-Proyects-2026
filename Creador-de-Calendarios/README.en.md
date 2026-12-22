# Calendar Creator

Qt application to generate monthly and yearly calendars in HTML/PDF, with templates, portrait/landscape orientation, printing and Spanish holidays.

![Calendar Creator](screenshot.png)

## Requirements

- Python 3.8+
- PyQt5 and PyQtWebEngine (see `requirements.txt`)

## Installation

```bat
instalar.bat
```

Or manually:

```bat
pip install -r requirements.txt
```

## Usage

- Executable: `CreadorCalendarios.exe`
- Script: `python calendar_qt_renewed.py`

Select month/year, monthly/yearly view, orientation and holiday region. Use the print or export PDF buttons.

## Structure

| File | Description |
|---|---|
| `calendar_qt_renewed.py` | Main PyQt5 application |
| `holidays_es.py` | Holidays and regions of Spain |
| `templates/` | HTML calendar templates |
| `CreadorCalendarios.exe` | Launcher executable |
| `App.ico` | Application icon |
