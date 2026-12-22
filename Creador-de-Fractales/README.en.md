# Fractal Creator

Fractal generator in Python with a command-line mode and tkinter GUI.

![Fractal Creator](screenshot.png)

## Features

- Escape fractals: Mandelbrot, Julia and custom formulas (`z = f(z,c)`)
- Catalog fractals: fern, Sierpinski and Koch
- Preview, iterations, Julia parameters and saving to PNG

## Requirements

- Python 3.8+
- `numpy` and `pillow`

## Installation

```bat
instalar-dependencias.bat
```

## Usage

- GUI: `CreadorFractales.exe` or `python gui_fractales.py`
- CLI: `python fractales.py mandelbrot salida.png`

CLI examples:

```bat
python fractales.py julia salida.png --cx -0.7 --cy 0.27
python fractales.py helecho helecho.png --iteraciones 200000
python fractales.py sierpinski sierpinski.png --profundidad 7
python fractales.py koch koch.png --profundidad 5
```

## Files

| File | Description |
|---|---|
| `gui_fractales.py` | tkinter graphical interface |
| `fractales.py` | Render engine and CLI |
| `CreadorFractales.exe` | Launcher executable |
| `App.ico` | Application icon |
