# Comprimir PDF

![Comprimir PDF](screenshot.png)

Aplicacion de escritorio (Python + tkinter) para comprimir archivos PDF.
Recomprime las imagenes incrustadas a menor resolucion/formato JPEG, elimina
metadatos, archivos adjuntos, JavaScript y objetos huerfanos, y reescribe el
documento con compresion maxima. Motor: **PyMuPDF**.

Si el PDF **solo contiene imagenes**, las extrae una a una, las recomprime a
JPEG segun los ajustes de DPI/calidad, registra todo en `comprimir-pdf.log` y
reconstruye el PDF final **conservando los bookmarks**.

## Caracteristicas

- **Entrada flexible**: parametro CLI, Examinar o drag-and-drop de un PDF.
- **Salida flexible**: `<nombre>_comprimido.pdf` por defecto, o junto al
  original como `<nombre>-comprimido.pdf`.
- **3 presets de calidad**: Alta (170 DPI / JPEG 85), Media (120 / 70,
  recomendado) y Baja (90 / 55), con sliders de DPI y calidad JPEG.
- **Modo solo imagenes**: extraccion imagen a imagen -> JPEG -> PDF nuevo con
  bookmarks; cada paso queda en el log. Se autodetecta, o se fuerza con el
  check "PDF de solo imagenes" (salta el analisis; las paginas con texto se
  copian intactas por seguridad).
- **Velocidad**: decode JPEG directo con `draft()` (sin pasar por Pixmap),
  mapa de imagenes en una sola pasada, filtro BILINEAR y barra de estado con
  la fase actual (analisis, limpieza, indexado, recompression, guardado).
- **Limpieza del PDF**: metadatos, adjuntos, JavaScript, miniaturas y campos
  de formulario (opcional, activado por defecto).
- Barra de progreso, comparacion de tamanos, menu contextual y log en
  `comprimir-pdf.log` (se reinicia en cada apertura).
- Config recordada en `config.json` junto a la app.

## Requisitos

- Python 3.10+
- `pip install -r requirements.txt` (o ejecutar `instalar-dependencias.bat`)

## Uso

### Interfaz grafica

```
python comprimir_pdf.py
# o ComprimirPDF.exe
```

1. Selecciona el PDF de entrada (o arrastralo a la ventana).
2. Elige la calidad (preset, DPI, JPEG) y si quieres la limpieza.
3. Pulsa **Comprimir**.

### Linea de comandos

```
python comprimir_pdf.py entrada.pdf [salida.pdf] [opciones]

Opciones:
  --preset alta|media|baja   Calidad (defecto: media)
  --dpi N                    DPI maximo de imagenes (anula preset)
  --jpeg N                   Calidad JPEG 1-100 (anula preset)
  --sin-limpieza             Conservar metadatos, adjuntos y JavaScript
  --solo-imagenes            Forzar modo solo-imagenes (saltar analisis)
  --info                     Mostrar paginas/imagenes/tamano sin comprimir
```

Ejemplos:

```
python comprimir_pdf.py informe.pdf
python comprimir_pdf.py informe.pdf salida.pdf --preset baja
python comprimir_pdf.py escaneos.pdf --preset media
python comprimir_pdf.py informe.pdf --info
```

## Archivos

| Archivo | Descripcion |
|---|---|
| `comprimir_pdf.py` | Aplicacion (GUI + CLI) |
| `ComprimirPDF.exe` | Ejecutable launcher |
| `App.ico` | Icono de la aplicacion |
| `requirements.txt` | Dependencias |
| `instalar-dependencias.bat` | Instalador de dependencias |
| `comprimir-pdf.log` | Log de la aplicacion |
| `config.json` | Configuracion guardada |

Versiones en otros idiomas: `README.es.md`, `README.en.md`, `README.ru.md`,
`README.zh.md`.
