# Compresor de Video a MP4

![Compresor de Video a MP4](screenshot.png)

Aplicacion de escritorio (Python + tkinter) para comprimir videos a MP4 usando **ffmpeg**.

## Caracteristicas

- **Re-codificar**: H.264 (CPU), H.264 NVENC (GPU, rapido), HEVC/H.265, AV1 (SVT-AV1)
- **Copiar streams**: reempaqueta a MP4 sin recomprimir (instantaneo, sin perdida)
- Calidad ajustable (CRF/CQ), resolucion maxima, audio AAC o copia
- Drag-and-drop de videos (requiere `tkinterdnd2`, opcional)
- Menu contextual y seleccion multiple
- Barra de progreso en tiempo real por archivo
- Config y lista de entrada guardadas en `settings.json` junto a la app
- Log de errores en `compresor-de-video.log` (se reinicia en cada apertura)
- Salida con sufijo `_comprimido.mp4` en la misma carpeta o carpeta elegida

## Requisitos

- Python 3.10+
- **ffmpeg y ffprobe**: `instalar-dependencias.bat` verifica el PATH y, si no estan,
  descarga automaticamente el build essentials en `ffmpeg\bin` del proyecto
  (la app tambien busca ahi si no estan en el PATH).
- Opcional: `pip install -r requirements.txt` para habilitar drag-and-drop

## Uso

```
python compresor_video.py
```

1. Agrega videos (boton "Agregar..." o arrastralos a la ventana).
2. Elige codec, calidad, audio, resolucion y modo.
3. Pulsa **Comprimir**.

## Build EXE

```
%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:anycpu /optimize+ /win32icon:app.ico /out:CompresorVideo.exe /reference:System.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /resource:compresor_video.py,compresor_video.py CompresorVideoLauncher.cs AssemblyInfo.cs
python _patch_version.py CompresorVideo.exe
```

- `CompresorVideoLauncher.cs` embebe `compresor_video.py` como recurso, lo extrae a `%TEMP%\CompresorVideo\` y lo ejecuta con `pythonw.exe`/`python.exe` del PATH (no incluye Python en el EXE).
- `COMPRESOR_APP_DIR` hace que `settings.json`, `compresor-de-video.log` y demas se guarden junto al EXE.
- `app.ico` (icono con fondo transparente, multi-resolucion) se embebe con `/win32icon` y tambien se usa como icono de la ventana; debe estar junto al EXE.
- `_patch_version.py` reescribe `RT_VERSION` con pywin32 para agregar `ProductDescription` (csc no lo emite).
- Requiere ffmpeg/ffprobe en el PATH y Python 3 en el PATH del usuario.
