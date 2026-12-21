# MyAudioPlayer

Reproductor de audio de escritorio en Python con interfaz oscura. Un solo archivo `.py` (~1400 líneas) con todas las funciones: reproducción, lista persistente, letras, videos de YouTube y detalles de archivos.

## Características

- **Reproducción completa**: play/pausa/stop/anterior/siguiente, avance automático entre canciones
- **Barra de progreso** con tiempos actual/total y **control de volumen**
- **Drag & drop** de archivos o carpetas directamente a la ventana
- **Formatos**: `.mp3`, `.wav`, `.ogg`, `.flac`, `.m4a`
- **Lista persistente**: se guarda automáticamente entre sesiones (JSON en `~`)
- **Atajos de teclado**: Espacio (pausa), ↑/↓ (volumen ±5), PgUp/PgDn (anterior/siguiente)
- **Ventana de Detalles**: tabla con título, artista, fecha, tamaño y duración; ordenable por columnas y con botón para aplicar el orden a la lista principal
- **Ventana de Letras**: cargar/guardar `.lrc`, búsqueda online (4 fuentes con fallback) y caché local
- **Ventana de Videos**: búsqueda en YouTube (por título, artista, official, lyrics)
- **Menú contextual** (clic derecho): eliminar, abrir en Explorer, seleccionar todo
- **Cachés**: metadatos de archivos, letras y geometría de ventanas se guardan en `~`

## Requisitos

- Python 3.8+ (probado con 3.13)
- Dependencias: `pygame`, `mutagen`, `tkinterdnd2`

## Instalación

```bat
instalar-MyAudioPlayer.bat
```

El instalador:
1. Detecta Python (`py` o `python`); si no existe, lo instala con **winget** (Python 3.12)
2. Instala las dependencias en el Python del sistema (`pip install -r requirements.txt`)

No usa entorno virtual — todo se instala en el Python global.

### Manual

```bat
pip install -r requirements.txt
```

## Uso

```bat
:: Opción 1: batch (usa .venv si existe, si no python del sistema)
ejecuta.bat

:: Opción 2: directo
python audio_player.py

:: Opción 3: ejecutable (requiere Python + dependencias instalados)
MyAudioPlayer.exe
```

> **Nota sobre `MyAudioPlayer.exe`**: es un ejecutable único (~150 KB) que lleva el código Python embebido y lo ejecuta con `pythonw.exe` del sistema. Si modificas `audio_player.py`, hay que recompilarlo.

## Estructura del proyecto

```
MyAudioPlayer-New-Version/
├── audio_player.py              # Aplicación completa (todo en un archivo)
├── MyAudioPlayer.exe            # Ejecutable único con el código embebido
├── requirements.txt             # Dependencias
├── ejecutar.bat                 # Lanzador (python o .venv)
├── instalar-MyAudioPlayer.bat   # Instalador de Python + dependencias
├── icono_videor.ico             # Icono de la aplicación
├── build_exe.spec               # Spec de PyInstaller (alternativa de build)
└── README.md
```

## Archivos de configuración (en `~`)

| Archivo | Contenido |
|---|---|
| `.audio_player_playlist.json` | Lista, canción actual, volumen, posición de pausa |
| `.audio_player_lyrics_cache.json` | Letras encontradas online (máx. ~4 MB) |
| `.audio_player_metadata_cache.json` | Metadatos y duraciones de archivos |
| `.audio_player_geometry.json` | Tamaño/posición de las ventanas |
| `.audio_player_details_order.json` | Orden de la tabla de detalles |

## Solución de problemas

- **No suena el audio**: verifica que `pygame` esté instalado y el archivo no esté corrupto
- **Sin duración/metadatos**: instala `mutagen` (`pip install mutagen`)
- **Drag & drop no funciona**: instala `tkinterdnd2`
- **El exe no abre**: requiere Python en el PATH — ejecuta `instalar-MyAudioPlayer.bat`
