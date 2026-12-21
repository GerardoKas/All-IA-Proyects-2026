# Creador de Calendarios

Aplicación Qt para generar calendarios mensuales y anuales en HTML/PDF, con plantillas, orientación vertical/horizontal, impresión y festivos de España.

![Creador de Calendarios](screenshot.png)

## Requisitos

- Python 3.8+
- PyQt5 y PyQtWebEngine (ver `requirements.txt`)

## Instalación

```bat
instalar.bat
```

O manualmente:

```bat
pip install -r requirements.txt
```

## Uso

- Ejecutable: `CreadorCalendarios.exe`
- Script: `python calendar_qt_renewed.py`

Selecciona mes/año, vista mensual/anual, orientación y región de festivos. Usa los botones de imprimir o exportar PDF.

## Estructura

| Archivo | Descripción |
|---|---|
| `calendar_qt_renewed.py` | Aplicación principal PyQt5 |
| `holidays_es.py` | Festivos y regiones de España |
| `templates/` | Plantillas HTML de calendarios |
| `CreadorCalendarios.exe` | Ejecutable launcher |
| `App.ico` | Icono de la aplicación |
