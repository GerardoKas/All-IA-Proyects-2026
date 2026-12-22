# Py-Save-Full-WebPage

Guarda paginas web completas en **un solo archivo HTML autocontenido**: todo el CSS, JavaScript e imagenes se incrustan inline (data URIs en base64), de modo que el archivo funciona offline sin dependencias externas.

## Caracteristicas

- Descarga paginas web por URL (http/https) y archivos locales (`.html`, `file://` o rutas de Windows)
- Opcion para conservar la fecha de modificacion del archivo original (paginas locales)
- Sufijo configurable para el nombre del archivo de salida (ej. `-Compilado`)
- Incrusta hojas de estilo externas como `<style>` inline y reescribe los `url(...)` del CSS
- Incrusta scripts externos como `<script>` inline
- Convierte imagenes (`<img>`, estilos inline, videos, audios) a data URIs
- Limite de 15 MB por recurso para evitar archivos gigantes
- Interfaz grafica (GUI) con tkinter: selector de archivos, barra de progreso y persistencia de ajustes
- Los ajustes se guardan en `settings.json` junto al ejecutable (URL, ruta de salida y geometria de ventana)

## Requisitos

- Python 3.10+
- Dependencias: `requests`, `beautifulsoup4`, `lxml` (ver `requirements.txt`)

## Instalacion

Opcion 1 — script automatico (Windows):

```
dependencies-installer.bat
```

Opcion 2 — manual:

```
pip install -r requirements.txt
```

## Uso

### Interfaz grafica

```
python save_webpage_gui.py
```

1. Escribe una URL (`https://ejemplo.com`) o elige un archivo local con **Examinar...**
2. Elige donde guardar el resultado (por defecto `pagina.html`)
3. Pulsa **Generar**

### Linea de comandos

```
python save_webpage.py [--keep-date] [--suffix TEXTO] <url_o_archivo_local> [salida.html]
```

- `--keep-date` (o `-k`): copia la fecha de modificacion del archivo original al HTML generado (solo paginas locales)
- `--suffix` (o `-s`): texto que se anade al nombre del archivo antes de la extension, ej. `--suffix "-Compilado"` genera `pagina-Compilado.html`
- `--same-name`: conserva el nombre y la ruta del archivo original (solo paginas locales); el sufijo se anade sobre ese nombre
- `--delete-original` (o `-d`): envia el archivo original a la PAPELERA tras guardar (solo paginas locales)

Ejemplos:

```
python save_webpage.py https://ejemplo.com pagina.html
python save_webpage.py --keep-date C:\MisWebs\index.html pagina.html
python save_webpage.py --suffix "-Compilado" ./mi_pagina.html
```

## Estructura del proyecto

| Archivo | Descripcion |
|---|---|
| `save_webpage.py` | Logica principal: descarga y reescritura de recursos |
| `save_webpage_gui.py` | Interfaz grafica tkinter |
| `requirements.txt` | Dependencias de Python |
| `dependencies-installer.bat` | Instalador automatico de dependencias (Windows) |
| `abrir_paginas_guardadas.bat` | Procesa en lote las paginas guardadas (`*_files`/`*_archivos`): genera versiones `-Compilado` y opcionalmente borra los originales |
| `settings.json` | Ajustes guardados por la GUI (se genera solo) |

## Notas

- El formato de salida es HTML unico con recursos embebidos (equivalente practico a MHT, pero mas compatible).
- Recursos que no se puedan descargar (bloqueados, muy grandes, etc.) conservan su URL original.
- Para empaquetar la GUI en un `.exe`: `pip install pyinstaller` y `pyinstaller --onefile --windowed save_webpage_gui.py` (los settings se guardaran junto al `.exe`).
