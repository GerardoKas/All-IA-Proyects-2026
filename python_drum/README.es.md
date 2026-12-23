# Python Drum

Secuenciador de batería (drum machine) con interfaz gráfica. Incluye sonidos sintetizados en `sounds/`, efectos de audio y guardado de patrones.

![Python Drum](screenshot.png)

## Características

- Grid de secuenciador con pads para bombo, caja, hi-hat, platillos, toms, rimshot, shaker y cowbell
- Reproducción en tiempo real con `pygame`
- Efectos de audio en `audio_effects.py`
- Generación de sonidos WAV con `generate_sounds.py`
- Guardado/carga de patrones en `pattern_session.json`

## Requisitos

- Python 3.8+
- `pygame` y `numpy` (ver `requirements.txt`)

## Instalación

```bat
instalar-dependencias.bat
```

Si la carpeta `sounds/` no existe, regenerarla con:

```bat
python generate_sounds.py
```

## Uso

- Ejecutable: `PythonDrum.exe`
- Script: `python python_drum.py`

La app necesita la carpeta `sounds/` junto al ejecutable/script.

## Archivos

| Archivo | Descripción |
|---|---|
| `python_drum.py` | Aplicación principal del secuenciador |
| `audio_effects.py` | Efectos de audio |
| `generate_sounds.py` | Genera los WAV de `sounds/` |
| `sounds/` | Muestras de audio WAV |
| `PythonDrum.exe` | Ejecutable launcher |
| `App.ico` | Icono de la aplicación |
