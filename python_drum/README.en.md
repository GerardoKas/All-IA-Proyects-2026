# Python Drum

Drum machine sequencer with a graphical interface. It includes synthesized sounds in `sounds/`, audio effects and pattern saving.

![Python Drum](screenshot.png)

## Features

- Sequencer grid with pads for kick, snare, hi-hat, cymbals, toms, rimshot, shaker and cowbell
- Real-time playback with `pygame`
- Audio effects in `audio_effects.py`
- WAV sound generation with `generate_sounds.py`
- Pattern save/load in `pattern_session.json`

## Requirements

- Python 3.8+
- `pygame` and `numpy` (see `requirements.txt`)

## Installation

```bat
instalar-dependencias.bat
```

If the `sounds/` folder doesn't exist, regenerate it with:

```bat
python generate_sounds.py
```

## Usage

- Executable: `PythonDrum.exe`
- Script: `python python_drum.py`

The app needs the `sounds/` folder next to the executable/script.

## Files

| File | Description |
|---|---|
| `python_drum.py` | Main sequencer application |
| `audio_effects.py` | Audio effects |
| `generate_sounds.py` | Generates the WAV files in `sounds/` |
| `sounds/` | WAV audio samples |
| `PythonDrum.exe` | Launcher executable |
| `App.ico` | Application icon |
