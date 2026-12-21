# Creador de Fractales

Generador de fractales en Python con modo línea de comandos y GUI tkinter.

![Creador de Fractales](screenshot.png)

## Características

- Fractales de escape: Mandelbrot, Julia y fórmulas personalizadas (`z = f(z,c)`)
- Fractales de catálogo: helecho, Sierpinski y Koch
- Vista previa, iteraciones, parámetros Julia y guardado en PNG

## Requisitos

- Python 3.8+
- `numpy` y `pillow`

## Instalación

```bat
instalar-dependencias.bat
```

## Uso

- GUI: `CreadorFractales.exe` o `python gui_fractales.py`
- CLI: `python fractales.py mandelbrot salida.png`

Ejemplos CLI:

```bat
python fractales.py julia salida.png --cx -0.7 --cy 0.27
python fractales.py helecho helecho.png --iteraciones 200000
python fractales.py sierpinski sierpinski.png --profundidad 7
python fractales.py koch koch.png --profundidad 5
```

## Archivos

| Archivo | Descripción |
|---|---|
| `gui_fractales.py` | Interfaz gráfica tkinter |
| `fractales.py` | Motor de render y CLI |
| `CreadorFractales.exe` | Ejecutable launcher |
| `App.ico` | Icono de la aplicación |
