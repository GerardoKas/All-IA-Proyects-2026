# Lector de archivos .doc

Visor de documentos Word antiguos (`.doc`) con extracción de texto y guardado como `.txt`.

![Lector de .doc](screenshot.png)

## Requisitos

- Python 3.8+ con `tkinter`
- `tkinterdnd2` para arrastrar y soltar
- Para extraer el texto: Microsoft Word (vía `pywin32`) o LibreOffice (`soffice`)

## Instalación

```bat
instalar-dependencias.bat
```

## Uso

- Ejecutable: `LectorDoc.exe`
- Script: `python gui_doc.py`
- CLI: `python leer_doc.py archivo.doc [salida.txt]`

La GUI permite abrir un `.doc`, verlo en pantalla y guardarlo como texto. También acepta archivos arrastrados a la ventana.

## Archivos

| Archivo | Descripción |
|---|---|
| `gui_doc.py` | Interfaz gráfica tkinter con drag & drop |
| `leer_doc.py` | Extracción de texto mediante Word COM o LibreOffice |
| `LectorDoc.exe` | Ejecutable launcher |
| `App.ico` | Icono de la aplicación |
| `requirements.txt` | Dependencias Python |
