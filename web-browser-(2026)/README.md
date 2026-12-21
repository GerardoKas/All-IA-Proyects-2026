# Web Browser 2026

Navegador web básico con pestañas, construido con PyQt5 y QtWebEngine.

![Navegador Web](screenshot.png)

La aplicación está dentro de la subcarpeta `web_browser/`.

## Requisitos

- Python 3.8+
- `PyQt5`, `PyQtWebEngine`, `requests` (ver `requirements.txt`)

## Instalación

```bat
instalar-dependencias.bat
```

o manualmente:

```bat
cd web_browser
pip install -r requirements.txt
```

## Uso

- Ejecutable: `web_browser\NavegadorWeb.exe`
- Script: `cd web_browser && python browser.py`

## Archivos

| Archivo | Descripción |
|---|---|
| `web_browser/browser.py` | Aplicación principal |
| `web_browser/NavegadorWeb.exe` | Ejecutable launcher |
| `web_browser/icono-webbrowser.ico` | Icono de la aplicación |
| `web_browser/requirements.txt` | Dependencias |
| `web_browser/README.md` | README detallado de la app |
| `requirements.txt` | Dependencias (copia en raíz) |
| `instalar-dependencias.bat` | Instalador de dependencias |
