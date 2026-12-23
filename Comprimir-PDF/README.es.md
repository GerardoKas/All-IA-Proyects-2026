# Comprimir PDF

![Comprimir PDF](screenshot.png)

Aplicacion de escritorio (Python + tkinter) para comprimir archivos PDF.
Recomprime las imagenes incrustadas a menor resolucion/formato JPEG, elimina
metadatos, archivos adjuntos, JavaScript y objetos huerfanos, y reescribe el
documento con compresion maxima. Motor: **PyMuPDF**.

## Caracteristicas

- **Entrada flexible**: parametro CLI, cuadro de texto con Examinar, o
  **drag-and-drop** de un PDF a la ventana (requiere `tkinterdnd2`, opcional).
- **Salida flexible**: parametro CLI o cuadro de texto; por defecto genera
  `<nombre>_comprimido.pdf` en la misma carpeta (evita sobrescribir). Con el
  check **"Guardar como <nombre>-comprimido.pdf junto al original"** la salida
  se genera siempre como `<nombre>-comprimido.pdf` junto al PDF de entrada y el
  campo Salida y su boton Examinar quedan deshabilitados.
- **3 presets de calidad**: Alta (170 DPI / JPEG 85), Media (120 / 70,
  recomendado) y Baja (90 / 55, maxima compresion), con sliders de DPI y
  calidad JPEG ajustables.
- **Limpieza del PDF**: metadatos, adjuntos embebidos, JavaScript,
  miniaturas y campos de formulario (opcional, activado por defecto).
- Reescritura con `garbage collection`, deflate de imagenes/fuentes y
  object streams.
- **Modo "solo imagenes"**: si el PDF contiene unicamente imagenes (sin texto
  ni dibujos vectoriales), cada imagen se extrae una a una, se recomprime a
  JPEG segun el DPI/calidad configurados, cada paso queda registrado en
  `comprimir-pdf.log` y el documento final se reconstruye pagina a pagina
  **conservando los bookmarks** del original.
- Barra de progreso por imagen, comparacion de tamanos original/comprimido,
  menu contextual y log de errores en `comprimir-pdf.log` (se reinicia en
  cada apertura).
- Config recordada en `config.json` junto a la app.

## Requisitos

- Python 3.10+
- `pip install -r requirements.txt` (o ejecutar `instalar-dependencias.bat`)

## Uso

### Interfaz grafica

```
python comprimir_pdf.py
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
  --info                     Mostrar paginas/imagenes/tamano sin comprimir
```

Ejemplos:

```
python comprimir_pdf.py informe.pdf
python comprimir_pdf.py informe.pdf salida.pdf --preset baja
python comprimir_pdf.py informe.pdf --info
```

## Build EXE

```
%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:anycpu /optimize+ /out:ComprimirPDF.exe /reference:System.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /resource:comprimir_pdf.py,comprimir_pdf.py ComprimirPDFLauncher.cs AssemblyInfo.cs
python _patch_version.py ComprimirPDF.exe
```

- `ComprimirPDFLauncher.cs` embebe `comprimir_pdf.py` como recurso, lo extrae
  a `%TEMP%\ComprimirPDF\` y lo ejecuta con `pythonw.exe`/`python.exe` del PATH
  (no incluye Python en el EXE).
- `PDFCOMPRESSOR_APP_DIR` hace que `config.json` y `comprimir-pdf.log` se
  guarden junto al EXE.
- `_patch_version.py` reescribe `RT_VERSION` con pywin32 para agregar
  `ProductDescription` (csc no lo emite).
- Los archivos intermedios (`*Launcher.cs`, `AssemblyInfo.cs`,
  `_patch_version.py`) se borran despues de generar el EXE.
- Requiere Python 3 con las dependencias instaladas en el PATH del usuario.
