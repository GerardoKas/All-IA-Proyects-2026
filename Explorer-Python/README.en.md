# Windows Explorer Clone (Python)

File explorer in *Windows Explorer* style, made in Python with **PyQt6**: tabs, folder tree, thumbnail view, detailed list, complete file operations and **full drag and drop** in all directions.

> Note: on the first launch it may **download icons from the Internet** and save them locally.

## Features

### Navigation
- **Folder tree** (left panel) with full drag and drop
- **File view** (right panel) with multiple modes
- **Breadcrumb navigation** for quick navigation
- Buttons: **back**, **forward**, **up**, **home**.
- Double click: enters folders / opens files with the system's default app.

### Multiple Views
- **ThumbnailView**: Thumbnail view with full drag and drop
- **FileTreeWidget**: Detailed list view with sortable columns
- **TreeWidget**: Expandable folder tree
- **Quick toggle**: Switch between list view and thumbnails

### Tabs
- **New tab**: `Ctrl+T`
- **Close tab**: `Ctrl+W`
- Each tab keeps its own independent navigation
- Support for multiple simultaneous views

### File operations
- **Copy** `Ctrl+C`, **cut** `Ctrl+X`, **paste** `Ctrl+V`
- **Delete** `Del`
- **Rename** `F2` with an improved dialog
- **Properties** from the native Windows context menu
- **Automatic conflict handling** with `get_next_available_filename()`

### Full Drag and Drop
- **From/to TreeWidget**: Drag files to the folder tree
- **From/to ThumbnailView**: Full drag in the thumbnail view
- **From/to FileTreeWidget**: Drag in the list view
- **To BreadcrumbWidget**: Drag files to the breadcrumb
- **External drag**: Drag files from Windows Explorer
- **Internal drag**: Drag between folders within the application
- **Multi-selection support**: Drag multiple files
- **Smart modifiers**: Ctrl to copy, without modifier to move
- **Visual highlight**: Feedback during drag operations
- **Conflict handling**: Automatic renaming of duplicate files

### Advanced UI
- **Native Windows context menu** (full right click)
- **Background context menu** for empty spaces with full options
- **Column sorting** (name, size, type, modified date)
- **Native Windows icons** using Shell API
- **Thumbnails for images** using Windows Thumbnail API
- **Compact view** optimized to maximize space
- **Visual feedback** during all operations

## Requirements

- **Python 3.10+ recommended** (should work on 3.8+, but 3.10+ avoids common dependency issues).
- **PyQt6** for the modern and native graphical interface.
- Dependencies (non-standard) used by the project:
  - `PyQt6` (graphical interface)
  - `PyQt6-sip` (support for PyQt6)
  - `pillow` (icon loading and resize)

## Installation (Windows)

Create and activate a virtual environment:

```bash
py -m venv .venv
.\.venv\Scripts\activate
```

Install dependencies:

```bash
python -m pip install -U pip
python -m pip install PyQt6 PyQt6-sip pillow
```

## Running

```bash
python file_explorer_pyqt6.py
```

## First launch (icons)

The app tries to download icons and save them in an `icons/` folder next to `file_explorer_pyqt6.py`.

- If the folder **does not exist**, create it manually:
  - `icons/` next to `file_explorer_pyqt6.py`
- If your PC has no Internet, the icons may not download and fallbacks will be used.

## Using Drag and Drop

### Drag and Drop in All Directions

#### From Thumbnail View (ThumbnailView)
1. Select files in the thumbnail view
2. Drag to any folder in the folder tree
3. Drag to the breadcrumb to navigate to that folder
4. Drag to another folder in the same view
5. Drag outside the application to copy to the desktop/Explorer

#### From List View (FileTreeWidget)
1. Select files in the detailed list view
2. Drag to folders in the folder tree
3. Drag to the breadcrumb
4. Drag to other folders within the same view
5. Drag to the thumbnail view to change folder

#### From Folder Tree (TreeWidget)
1. Drag folders from the tree to other views
2. Drag files from other views to the tree to move them
3. Drag files from Windows Explorer to the tree

#### To Breadcrumb (BreadcrumbWidget)
1. Drag files from any view to the breadcrumb
2. The files will be moved to the folder selected in the breadcrumb
3. Works with dragging from Windows Explorer

### Keyboard Modifiers
- **No modifier**: Move files (default)
- **Ctrl + Drag**: Copy files
- **Shift + Drag**: Move files (explicit)

### Advanced Drag and Drop Tips
- **Multi-selection**: Use Ctrl+click or Shift+click before dragging
- **Whole folders**: Works by dragging entire folders
- **Automatic conflicts**: `get_next_available_filename()` renames duplicate files
- **Visual feedback**: Highlight during drag operations
- **Cross-application**: Drag between this app and Windows Explorer
- **Cancelled drag**: Drop outside valid areas to cancel the operation

## Context Menus

### File Context Menu (Native Windows)
- **Full integration with shell32.dll**: Native Windows menu for files and folders
- **Standard operations**: Open, copy, cut, paste, delete, rename
- **Properties**: Access to the native Windows properties dialog
- **Third-party applications**: Menus from antivirus software, compression tools, etc.
- **Works in all widgets**: ThumbnailView, FileTreeWidget, TreeWidget

### Background Context Menu
- **New Folder**: Create new folders with a name dialog
- **Paste**: Paste files from the system clipboard
- **Refresh**: Refresh the current view
- **Properties**: Properties of the current directory
- **Personalize**: Access to Windows personalization
- **New**: Submenu with additional creation options
- **Available in empty spaces**: Right click in areas without files

### Technical Implementation
- **shell32.dll**: Direct integration with the Windows Shell API
- **ctypes**: Calls to native Windows functions
- **COM Interfaces**: IContextMenu, IShellFolder
- **Robust error handling**: Automatic fallbacks if the native menu fails
- **Cross-platform**: Works on Windows and other operating systems

## Keyboard shortcuts

| Shortcut | Function |
|------|---------|
| Ctrl+T | New tab |
| Ctrl+W | Close tab |
| Ctrl+C | Copy |
| Ctrl+X | Cut |
| Ctrl+V | Paste |
| Ctrl+A | Select all |
| Del | Delete |
| F2 | Rename |
| F5 | Refresh |
| Backspace | Up one folder |
| Alt+<- | Back |
| Alt+-> | Forward |

## Architecture and Components

### Main Classes
- **DragDropMixin**: Shared mixin for DND functionality in all widgets
- **ThumbnailView**: Thumbnail view with full DND
- **FileTreeWidget**: Detailed list view with sortable columns
- **TreeWidget**: Expandable folder tree with DND
- **BreadcrumbWidget**: Breadcrumb navigation with drop support
- **IconProvider**: Provider of native Windows icons
- **FileExplorerWindow**: Main window and coordinator

### DND Features
- **get_next_available_filename()**: Automatic handling of name conflicts
- **dragEnterEvent/dragMoveEvent/dropEvent**: Full DND events
- **mousePressEvent/mouseMoveEvent**: Drag start detection
- **start_drag()**: Initialization of the drag operation
- **Smart modifiers**: Ctrl to copy, no modifier to move

### Windows Integration
- **Windows Shell API**: Native icons and full context menu
- **IShellItemImageFactory**: Thumbnails for images
- **COM Interfaces**: IContextMenu, IShellFolder, IShellItemImageFactory
- **shell32.dll**: Direct integration for native context menus
- **ctypes**: Calls to native Windows functions
- **Background context menu**: Specific implementation for empty spaces
- **Recycle Bin API**: Integration with the Windows Recycle Bin
- **Cross-platform**: Works on Windows and other operating systems

## Project structure

```
.
|-- file_explorer_pyqt6.py    # Main application (PyQt6) - 2500+ lines
|-- requirements.txt
|-- README.md
|-- readme.html
`-- icons/                   # Icons downloaded automatically
```

## Troubleshooting

### Error downloading icons (timeout / SSL / no Internet)
- The UI should keep working; if you want to avoid it, run with Internet or leave the `icons/` folder with previously downloaded icons.

### Error: `ModuleNotFoundError: PyQt6`
- Install PyQt6:

```bash
python -m pip install PyQt6 PyQt6-sip
```

### On Linux: problems with PyQt6
- Make sure you have the system dependencies installed:

```bash
# Ubuntu/Debian
sudo apt-get install python3-pyqt6 python3-pyqt6.qtwidgets

# Or install from pip
pip install PyQt6
```

## License

MIT.
