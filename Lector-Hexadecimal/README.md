# Py-Lector-Hexadecimal

Visor hexadecimal con interfaz gráfica. El proyecto contiene tres versiones de la misma herramienta:

| Archivo | Lenguaje | Descripción |
|---|---|---|
| `hexviewer.py` | Python + Tkinter | Versión original, con drag & drop |
| `VisorHexadecimal.exe` | C# / WinForms | Compilado con `csc.exe` (.NET Framework 4) |
| `VisorHexadecimalC.exe` | C / Win32 API | Compilado con `gcc` + `windres` |
| `HexViewer.cs` | C# | Código fuente del exe .NET |
| `hexviewer.c` + `hexviewer.rc` | C | Código fuente del exe C |
| `icono-lector-hexaxedecimal.ico` | — | Icono usado por ambos exe |

## Funcionalidades

- Abrir archivo (Ctrl+O, botón, drag & drop en la versión Python, o pasándolo como argumento)
- Pegar datos en hexadecimal
- Vista hex + ASCII con offsets, columnas configurables (8–32)
- Copiar selección en hex o ASCII, copiar byte en el cursor (Ctrl+C)
- "Ir a offset" en hexadecimal (`0x…`) o decimal
- Carga por páginas al hacer scroll (soporta archivos grandes en streaming)
- Barra de estado con progreso, tamaño y selección

## Requisitos

- **Python**: Python 3.8+ con Tkinter (incluido en el instalador oficial de python.org)
- **Versión C#**: `csc.exe` de .NET Framework 4 (`C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`)
- **Versión C**: `gcc` y `windres` (MinGW, p. ej. Strawberry Perl o MSYS2/MinGW-w64)

## Instalación de dependencias

Ejecuta en Windows:

```
dependencies-installer.bat
```

O manualmente:

```
pip install -r requirements.txt
```

## Uso

### Versión Python

```
python hexviewer.py [archivo]
```

### Ejecutables

```
VisorHexadecimal.exe [archivo]
VisorHexadecimalC.exe [archivo]
```

## Compilar los ejecutables

### C# (csc.exe)

```
C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:anycpu /out:VisorHexadecimal.exe /win32icon:icono-lector-hexaxedecimal.ico /r:System.Windows.Forms.dll /r:System.Drawing.dll HexViewer.cs
```

### C (gcc + windres)

```
windres -i hexviewer.rc -o hexviewer_res.o -O coff
gcc -O2 -o VisorHexadecimalC.exe hexviewer.c hexviewer_res.o -mwindows -luser32 -lgdi32 -lcomdlg32
```

## Limitaciones conocidas

- La versión C no tiene drag & drop (requiere OLE `IDropTarget`) y está limitada a archivos de ~2 GB.
- La versión C# usa streaming y no tiene límite práctico de tamaño.
