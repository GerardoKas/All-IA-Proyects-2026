# creaGIFS

`creaGIFS` is a command-line utility for combining images into an animated GIF.

## Requirements

- Python 3.8+ (recommended)
- `Pillow` 10.x

Install dependencies:

```bash
pip install -r requirements.txt
```

## Usage

```bash
python app.py <ruta_imagen_o_carpeta> [otra_ruta ...] [-o salida.gif] [-d DURACION] [-l LOOP] [-s WIDTHxHEIGHT] [--optimize] [--disposal N]
```

### Examples

- Create a GIF from several images:

```bash
python app.py imagen1.png imagen2.png imagen3.png -o animacion.gif
```

- Create a GIF from all the images in a folder:

```bash
python app.py carpeta_de_imagenes -o animacion.gif
```

- Change the GIF size:

```bash
python app.py carpeta_de_imagenes -o animacion.gif -s 400x300
```

- Adjust duration and looping:

```bash
python app.py carpeta_de_imagenes -o animacion.gif -d 120 -l 0
```

## Options

- `-o`, `--output`: output GIF path (default `output.gif`)
- `-d`, `--duration`: duration of each frame in milliseconds (default `100`)
- `-l`, `--loop`: number of GIF repetitions (`0` for infinite)
- `-s`, `--size`: `WIDTHxHEIGHT` size; if not specified, uses the size of the first frame
- `--optimize`: optimizes palette and frames
- `--disposal`: frame disposal strategy (value between `1` and `3`, default `2`)

## Notes

- Images with the following extensions are processed: `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tiff`.
- If the images have different sizes and `--size` is not specified, they will be resized to the size of the first image.
