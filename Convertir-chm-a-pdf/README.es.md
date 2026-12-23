# Convertir CHM a PDF

Aplicación de escritorio para convertir archivos de Ayuda de HTML (`.chm`) a PDF. Incluye GUI tkinter y una función de conversión reutilizable en `chm2pdf.py`.

## Requisitos

- Python 3.8+ con `tkinter`
- 7-Zip (`7z.exe`) en el PATH para extraer el CHM
- `wkhtmltopdf` en el PATH para generar el PDF

No hay dependencias Python externas en `requirements.txt`.

## Instalación

```bat
instalar-dependencias.bat
```

El script comprueba Python, `7z` y `wkhtmltopdf` y avisa si falta alguno.

## Uso

- Ejecutable: `CHMtoPDF.exe`
- Script: `python convertir_chm_a_pdf.py`
- CLI: `python chm2pdf.py entrada.chm salida.pdf`

En la GUI elige el `.chm`, la ruta de salida y opcionalmente activa la conversión de acentos a entidades HTML para mayor compatibilidad.

## Archivos

| Archivo | Descripción |
|---|---|
| `convertir_chm_a_pdf.py` | Interfaz gráfica tkinter |
| `chm2pdf.py` | Extracción del CHM, parseo del índice y generación del PDF |
| `CHMtoPDF.exe` | Ejecutable launcher con el script embebido |
| `App.ico` | Icono de la aplicación |
| `requirements.txt` | Dependencias (solo comentario: sin paquetes pip) |
| `instalar-dependencias.bat` | Verificación de requisitos externos |

## Notas

- El EXE no es standalone: necesita Python y las herramientas externas en el PATH.
- Los archivos temporales de extracción se eliminan automáticamente.
