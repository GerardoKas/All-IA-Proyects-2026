# MyAudioPlayer

Desktop audio player in Python with a dark interface. A single `.py` file (~1400 lines) with all the features: playback, persistent playlist, lyrics, YouTube videos, and file details.

## Features

- **Full playback**: play/pause/stop/previous/next, automatic advance between songs
- **Progress bar** with current/total times and **volume control**
- **Drag & drop** of files or folders directly into the window
- **Formats**: `.mp3`, `.wav`, `.ogg`, `.flac`, `.m4a`
- **Persistent playlist**: saved automatically between sessions (JSON in `~`)
- **Keyboard shortcuts**: Space (pause), ↑/↓ (volume ±5), PgUp/PgDn (previous/next)
- **Details window**: table with title, artist, date, size and duration; sortable by columns and with a button to apply the order to the main playlist
- **Lyrics window**: load/save `.lrc`, online search (4 sources with fallback) and local cache
- **Videos window**: YouTube search (by title, artist, official, lyrics)
- **Context menu** (right-click): delete, open in Explorer, select all
- **Caches**: file metadata, lyrics and window geometry are saved in `~`

## Requirements

- Python 3.8+ (tested with 3.13)
- Dependencies: `pygame`, `mutagen`, `tkinterdnd2`

## Installation

```bat
instalar-MyAudioPlayer.bat
```

The installer:
1. Detects Python (`py` or `python`); if it doesn't exist, installs it with **winget** (Python 3.12)
2. Installs the dependencies in the system Python (`pip install -r requirements.txt`)

It doesn't use a virtual environment — everything is installed in the global Python.

### Manual

```bat
pip install -r requirements.txt
```

## Usage

```bat
:: Option 1: batch (uses .venv if it exists, otherwise system python)
ejecuta.bat

:: Option 2: direct
python audio_player.py

:: Option 3: executable (requires Python + dependencies installed)
MyAudioPlayer.exe
```

> **Note about `MyAudioPlayer.exe`**: it is a single executable (~150 KB) that carries the embedded Python code and runs it with the system's `pythonw.exe`. If you modify `audio_player.py`, it must be recompiled.

## Project structure

```
MyAudioPlayer-New-Version/
├── audio_player.py              # Full application (everything in one file)
├── MyAudioPlayer.exe            # Single executable with embedded code
├── requirements.txt             # Dependencies
├── ejecutar.bat                 # Launcher (python or .venv)
├── instalar-MyAudioPlayer.bat   # Python + dependencies installer
├── icono_videor.ico             # Application icon
├── build_exe.spec               # PyInstaller spec (build alternative)
└── README.md
```

## Configuration files (in `~`)

| File | Content |
|---|---|
| `.audio_player_playlist.json` | Playlist, current song, volume, pause position |
| `.audio_player_lyrics_cache.json` | Lyrics found online (max ~4 MB) |
| `.audio_player_metadata_cache.json` | File metadata and durations |
| `.audio_player_geometry.json` | Size/position of the windows |
| `.audio_player_details_order.json` | Order of the details table |

## Troubleshooting

- **No audio**: check that `pygame` is installed and the file isn't corrupted
- **No duration/metadata**: install `mutagen` (`pip install mutagen`)
- **Drag & drop doesn't work**: install `tkinterdnd2`
- **The exe won't open**: requires Python in the PATH — run `instalar-MyAudioPlayer.bat`
