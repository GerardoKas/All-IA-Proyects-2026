# UnTextArea - Python Text Editor

A simple text editor converted from Java Swing to Python Tkinter with additional features.

## Features

- **File operations**: New, Open, Save
- **Editing**: Undo/Redo, Copy/Paste, Select All
- **Search**: Find and replace text
- **Themes**: Light and dark mode
- **Zoom**: Increase/decrease font size
- **Command execution**: Run CMD commands with output in the editor
- **Command history**: Saves executed commands in `command_history.json`
- **Drag and drop files**: Inserts files from the explorer (requires tkinterdnd2)

## Installation

### Requirements
- Python 3.7 or higher
- tkinter (usually included with Python)

### Optional dependencies for drag and drop
```bash
pip install tkinterdnd2
```

Or install all dependencies:
```bash
pip install -r requirements.txt
```

## Usage

### Run the application
```bash
python untextarea.py
```

### Open a specific file
```bash
python untextarea.py archivo.txt
```

## Drag and Drop Features

When you drag files from the explorer into the text area, a dialog with options will appear:

- **YES**: Adds only the file link/path
- **NO**: Adds the complete file content
- **CANCEL**: Does nothing

## Keyboard Shortcuts

- `Ctrl+Shift+N`: New file
- `Ctrl+A`: Open file
- `Ctrl+G`: Save file
- `Ctrl+Z`: Undo
- `Ctrl+Y`: Redo
- `Ctrl+C`: Copy
- `Ctrl+V`: Paste
- `Ctrl+E`: Select All
- `Ctrl+F`: Find
- `Ctrl+H`: Replace
- `F3`: Find selection
- `Ctrl+Plus`: Zoom +
- `Ctrl+Minus`: Zoom -

## Configuration Files

- `command_history.json`: History of executed commands
- `requirements.txt`: Project dependencies

## Notes

- The window always stays in the foreground (like the original version)
- The command history keeps the last 50 commands
- Themes are applied instantly without restarting
- Compatible with Windows, Linux and macOS
