# Creador de Iconos

Editor web local para convertir una imagen en un icono PNG o ICO multiresolución. Está construido con Flask y Pillow.

## Características

- Subida de imagen por arrastrar y soltar o selector de archivos
- Ajustes de tamaño, relleno, fondo, radio de bordes, zoom y desplazamiento
- Vista previa en tiempo real
- Exportación PNG o ICO (16/24/32/48/64/128/256 px)

## Requisitos

- Python 3.8+
- `flask` y `pillow`

## Instalación

```bat
instalar-dependencias.bat
```

## Uso

- Ejecutable: `IconEditor.exe` (inicia el servidor y abre el navegador)
- Script: `python app.py` y abrir http://127.0.0.1:5000

## Archivos

| Archivo | Descripción |
|---|---|
| `app.py` | Servidor Flask y API de preview/export |
| `templates/index.html` | Interfaz web |
| `IconEditor.exe` | Ejecutable launcher |
| `App.ico` | Icono de la aplicación |
| `requirements.txt` | Dependencias |
