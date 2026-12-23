# ImageMagick Effects Studio

Una aplicación GUI para aplicar efectos de imagen usando ImageMagick a través de la librería Wand.

## Características

### Efectos Básicos
- **Blur**: Aplica desenfoque ajustable (0-10)
- **Brightness**: Ajusta el brillo (-100 a +100)
- **Contrast**: Modifica el contraste (-100 a +100)
- **Saturation**: Controla la saturación (0-200%)

### Efectos Artísticos
- **Charcoal**: Efecto de dibujo al carbón ajustable
- **Oil Paint**: Efecto de pintura al óleo
- **Sketch**: Convierte la imagen a un boceto
- **Emboss**: Efecto de relieve 3D
- **Edge Detection**: Detección de bordes

### Efectos de Color
- **Sepia Tone**: Tono sepia vintage
- **Grayscale**: Convierte a escala de grises
- **Vintage**: Efecto vintage con viñeta
- **Polaroid**: Efecto de foto polaroid

## Instalación

1. Instala los requisitos:
```bash
pip install -r requirements.txt
```

2. Asegúrate de tener ImageMagick instalado en tu sistema:
- **Windows**: Descarga desde [ImageMagick.org](https://imagemagick.org/script/download.php#windows)
- **macOS**: `brew install imagemagick`
- **Linux**: `sudo apt-get install imagemagick` (Ubuntu/Debian)

## Uso

1. Ejecuta la aplicación:
```bash
python image_magick.py
```

2. Carga una imagen usando el botón "Load Image"
3. Ajusta los efectos usando los controles deslizantes
4. Aplica los efectos con los botones correspondientes
5. Guarda el resultado con "Save Result"
6. Usa "Reset" para volver a la imagen original

## Requisitos del Sistema

- Python 3.7+
- ImageMagick 6.9.10+ o 7.0+
- Sistema operativo: Windows, macOS, Linux

## Formatos de Imagen Soportados

- JPEG (.jpg, .jpeg)
- PNG (.png)
- BMP (.bmp)
- GIF (.gif)
- TIFF (.tiff)

## Notas

- Las imágenes procesadas se guardan temporalmente en el directorio temp del sistema
- La aplicación mantiene la relación de aspecto al mostrar las imágenes
- Los efectos se aplican sobre la última versión procesada (no sobre el original)
