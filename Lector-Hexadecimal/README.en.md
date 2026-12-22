# Py-Lector-Hexadecimal

Hexadecimal viewer with a graphical interface. The project contains three versions of the same tool:

| File | Language | Description |
|---|---|---|
| `hexviewer.py` | Python + Tkinter | Original version, with drag & drop |
| `VisorHexadecimal.exe` | C# / WinForms | Compiled with `csc.exe` (.NET Framework 4) |
| `VisorHexadecimalC.exe` | C / Win32 API | Compiled with `gcc` + `windres` |
| `HexViewer.cs` | C# | Source code of the .NET exe |
| `hexviewer.c` + `hexviewer.rc` | C | Source code of the C exe |
| `icono-lector-hexaxedecimal.ico` | — | Icon used by both exe |

## Features

- Open file (Ctrl+O, button, drag & drop in the Python version, or by passing it as an argument)
- Paste data in hexadecimal
- Hex + ASCII view with offsets, configurable columns (8–32)
- Copy selection in hex or ASCII, copy byte at the cursor (Ctrl+C)
- "Go to offset" in hexadecimal (`0x…`) or decimal
- Paged loading when scrolling (supports large files via streaming)
- Status bar with progress, size and selection

## Requirements

- **Python**: Python 3.8+ with Tkinter (included in the official python.org installer)
- **C# version**: `csc.exe` from .NET Framework 4 (`C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`)
- **C version**: `gcc` and `windres` (MinGW, e.g. Strawberry Perl or MSYS2/MinGW-w64)

## Installing dependencies

Run on Windows:

```
dependencies-installer.bat
```

Or manually:

```
pip install -r requirements.txt
```

## Usage

### Python version

```
python hexviewer.py [archivo]
```

### Executables

```
VisorHexadecimal.exe [archivo]
VisorHexadecimalC.exe [archivo]
```

## Building the executables

### C# (csc.exe)

```
C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:anycpu /out:VisorHexadecimal.exe /win32icon:icono-lector-hexaxedecimal.ico /r:System.Windows.Forms.dll /r:System.Drawing.dll HexViewer.cs
```

### C (gcc + windres)

```
windres -i hexviewer.rc -o hexviewer_res.o -O coff
gcc -O2 -o VisorHexadecimalC.exe hexviewer.c hexviewer_res.o -mwindows -luser32 -lgdi32 -lcomdlg32
```

## Known limitations

- The C version has no drag & drop (it requires OLE `IDropTarget`) and is limited to files of ~2 GB.
- The C# version uses streaming and has no practical size limit.
