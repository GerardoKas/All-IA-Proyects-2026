# Visor de Archivos JSON

Aplicación de escritorio en Python (Tkinter) para leer y visualizar archivos JSON.

## Características

- Abrir archivos `.json` con diálogo de archivos (Ctrl+O)
- **Vista de estructura**: árbol expandible de objetos y arrays con tipos de datos y vista previa de valores
- **Vista de texto**: JSON formateado con resaltado de sintaxis (claves, strings, números, booleanos, null)
- Buscador con resaltado de coincidencias
- Detección de errores de sintaxis con la línea exacta resaltada
- Edición y guardado del JSON (Ctrl+S / Guardar como)
- Arrastrar y soltar archivos `.json` a la ventana
- Copiar JSON formateado al portapapeles
- Cambio entre modo claro (tema nativo de Windows) y oscuro

## Requisitos

- Python 3.10 o superior (Tkinter incluido por defecto en la mayoría de instalaciones de Python)

## Instalación de dependencias

El proyecto no usa dependencias externas (solo la librería estándar). Aun así, se incluye un script de instalación:

```bat
instalador-de-dependencias.bat
```

## Uso

```bat
python json_viewer.py archivo.json
```

o simplemente haz doble clic en `json_viewer.py` si Python está asociado a los archivos `.py`.

También puedes pasar la ruta de un archivo JSON como parámetro para abrirlo directamente:

```bat
python json_viewer.py C:\ruta\a\archivo.json
VisorJson.exe C:\ruta\a\archivo.json
```

1. Menú **Archivo → Abrir archivo JSON** (o Ctrl+O)
2. Navega con la pestaña **Estructura** (árbol) o **JSON formateado** (texto)
3. Usa el campo **Buscar** para resaltar texto dentro del JSON

## Archivos

| Archivo | Descripción |
|---|---|
| `json_viewer.py` | Aplicación principal |
| `requirements.txt` | Dependencias (vacío: solo stdlib) |
| `instalador-de-dependencias.bat` | Verifica Python e instala dependencias |
