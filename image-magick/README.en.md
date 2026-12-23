# ImageMagick Effects Studio

A GUI application to apply image effects using ImageMagick through the Wand library.

## Features

### Basic Effects
- **Blur**: Applies adjustable blur (0-10)
- **Brightness**: Adjusts brightness (-100 to +100)
- **Contrast**: Modifies contrast (-100 to +100)
- **Saturation**: Controls saturation (0-200%)

### Artistic Effects
- **Charcoal**: Adjustable charcoal drawing effect
- **Oil Paint**: Oil painting effect
- **Sketch**: Converts the image to a sketch
- **Emboss**: 3D emboss effect
- **Edge Detection**: Edge detection

### Color Effects
- **Sepia Tone**: Vintage sepia tone
- **Grayscale**: Converts to grayscale
- **Vintage**: Vintage effect with vignette
- **Polaroid**: Polaroid photo effect

## Installation

1. Install the requirements:
```bash
pip install -r requirements.txt
```

2. Make sure you have ImageMagick installed on your system:
- **Windows**: Download from [ImageMagick.org](https://imagemagick.org/script/download.php#windows)
- **macOS**: `brew install imagemagick`
- **Linux**: `sudo apt-get install imagemagick` (Ubuntu/Debian)

## Usage

1. Run the application:
```bash
python image_magick.py
```

2. Load an image using the "Load Image" button
3. Adjust the effects using the sliders
4. Apply the effects with the corresponding buttons
5. Save the result with "Save Result"
6. Use "Reset" to return to the original image

## System Requirements

- Python 3.7+
- ImageMagick 6.9.10+ or 7.0+
- Operating system: Windows, macOS, Linux

## Supported Image Formats

- JPEG (.jpg, .jpeg)
- PNG (.png)
- BMP (.bmp)
- GIF (.gif)
- TIFF (.tiff)

## Notes

- Processed images are temporarily saved in the system temp directory
- The application maintains the aspect ratio when displaying images
- Effects are applied on top of the last processed version (not the original)
