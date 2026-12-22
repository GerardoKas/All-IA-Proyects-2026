# creaGIFS

`creaGIFS` es una utilidad de línea de comandos para combinar imágenes en un GIF animado.

## Requisitos

- Python 3.8+ (recomendado)
- `Pillow` 10.x

Instalar dependencias:

```bash
pip install -r requirements.txt
```

## Uso

```bash
python app.py <ruta_imagen_o_carpeta> [otra_ruta ...] [-o salida.gif] [-d DURACION] [-l LOOP] [-s WIDTHxHEIGHT] [--optimize] [--disposal N]
```

### Ejemplos

- Crear un GIF desde varias imágenes:

```bash
python app.py imagen1.png imagen2.png imagen3.png -o animacion.gif
```

- Crear un GIF a partir de todas las imágenes en una carpeta:

```bash
python app.py carpeta_de_imagenes -o animacion.gif
```

- Cambiar tamaño del GIF:

```bash
python app.py carpeta_de_imagenes -o animacion.gif -s 400x300
```

- Ajustar duración y repetición:

```bash
python app.py carpeta_de_imagenes -o animacion.gif -d 120 -l 0
```

## Opciones

- `-o`, `--output`: ruta del GIF de salida (por defecto `output.gif`)
- `-d`, `--duration`: duración de cada cuadro en milisegundos (por defecto `100`)
- `-l`, `--loop`: número de repeticiones del GIF (`0` para infinito)
- `-s`, `--size`: tamaño `WIDTHxHEIGHT`; si no se especifica, usa el tamaño del primer cuadro
- `--optimize`: optimiza paleta y frames
- `--disposal`: estrategia de descarte de cuadros (valor entre `1` y `3`, por defecto `2`)

## Notas

- Se procesan imágenes con extensiones: `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tiff`.
- Si las imágenes tienen diferentes tamaños y no se especifica `--size`, se redimensionarán al tamaño de la primera imagen.
