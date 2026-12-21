# File + Dir Compare

Utilidades de comparación de archivos y carpetas con interfaz tkinter y un comparador CLI.

![File + Dir Compare](screenshot.png)

## Herramientas

- `FileCompare.exe` / `file_compare_gui.py`: compara dos archivos de texto y muestra diff unificado o contextual.
- `DirectoryCompare.exe` / `dir_compare_gui.py`: compara dos carpetas recursivamente, detecta archivos solo en un lado o diferentes y permite ver diff.
- `file_compare.py`: comparador CLI con códigos de salida (`0` idénticos, `1` diferentes, `2` error).

## Requisitos

Solo biblioteca estándar de Python (`tkinter` incluido).

## Instalación

```bat
instalar-dependencias.bat
```

## Uso

- GUI archivos: `FileCompare.exe` o `python file_compare_gui.py`
- GUI carpetas: `DirectoryCompare.exe` o `python dir_compare_gui.py`
- CLI: `python file_compare.py archivo_a archivo_b --unified --ignore-whitespace`

## Archivos

| Archivo | Descripción |
|---|---|
| `file_compare_gui.py` | GUI de comparación de archivos |
| `dir_compare_gui.py` | GUI de comparación de carpetas |
| `file_compare.py` | Comparador CLI |
| `FileCompare.exe` | Ejecutable GUI de archivos |
| `DirectoryCompare.exe` | Ejecutable GUI de carpetas |
| `App.ico` | Icono de la aplicación |
