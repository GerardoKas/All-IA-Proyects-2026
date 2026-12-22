# Reemplazar Texto

Utilidad de escritorio para reemplazar texto en archivos dentro de una carpeta, con filtros por subcarpetas y extensiones.

## Características

- Selección de carpeta y texto a buscar/reemplazar
- Opciones de mayúsculas/minúsculas y inclusión de subcarpetas
- Patrones de extensión tipo `*.htm *.txt .html`
- Progreso, resumen de archivos modificados y errores
- Pruebas unitarias en `test_reemplazar_texto.py`

## Requisitos

Solo biblioteca estándar de Python (`tkinter` incluido).

## Instalación

```bat
instalar-dependencias.bat
```

## Uso

- Ejecutable: `ReemplazarTexto.exe`
- Script: `python reemplazar_texto.py`
- Pruebas: `python test_reemplazar_texto.py`

## Archivos

| Archivo | Descripción |
|---|---|
| `reemplazar_texto.py` | Lógica de reemplazo y GUI tkinter |
| `test_reemplazar_texto.py` | Pruebas unitarias |
| `ReemplazarTexto.exe` | Ejecutable launcher |
| `App.ico` | Icono de la aplicación |
