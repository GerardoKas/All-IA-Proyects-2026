# Компрессор видео в MP4

![Компрессор видео в MP4](screenshot.png)

Настольное приложение (Python + tkinter) для сжатия видео в MP4 с помощью **ffmpeg**.

## Возможности

- **Перекодирование**: H.264 (CPU), H.264 NVENC (GPU, быстро), HEVC/H.265, AV1 (SVT-AV1)
- **Копирование потоков**: перепаковка в MP4 без повторного сжатия (мгновенно, без потерь)
- Настраиваемое качество (CRF/CQ), максимальное разрешение, аудио AAC или копия
- Drag-and-drop видео (требуется `tkinterdnd2`, необязательно)
- Контекстное меню и множественный выбор
- Полоса прогресса в реальном времени по каждому файлу
- Конфигурация и список входных файлов сохраняются в `settings.json` рядом с приложением
- Журнал ошибок в `compresor-de-video.log` (сбрасывается при каждом запуске)
- Вывод с суффиксом `_comprimido.mp4` в той же папке или в выбранной папке

## Требования

- Python 3.10+
- **ffmpeg и ffprobe**: `instalar-dependencias.bat` проверяет PATH и, если их нет,
  автоматически скачивает сборку essentials в `ffmpeg\bin` проекта
  (приложение также ищет там, если их нет в PATH).
- Необязательно: `pip install -r requirements.txt` для включения drag-and-drop

## Использование

```
python compresor_video.py
```

1. Добавьте видео (кнопка «Добавить...» или перетащите их в окно).
2. Выберите кодек, качество, аудио, разрешение и режим.
3. Нажмите **Сжать**.

## Сборка EXE

```
%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:anycpu /optimize+ /win32icon:app.ico /out:CompresorVideo.exe /reference:System.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /resource:compresor_video.py,compresor_video.py CompresorVideoLauncher.cs AssemblyInfo.cs
python _patch_version.py CompresorVideo.exe
```

- `CompresorVideoLauncher.cs` встраивает `compresor_video.py` как ресурс, извлекает его в `%TEMP%\CompresorVideo\` и запускает с помощью `pythonw.exe`/`python.exe` из PATH (Python в EXE не включается).
- `COMPRESOR_APP_DIR` заставляет `settings.json`, `compresor-de-video.log` и остальные сохраняться рядом с EXE.
- `app.ico` (значок с прозрачным фоном, несколько разрешений) встраивается с `/win32icon` и также используется как значок окна; должен находиться рядом с EXE.
- `_patch_version.py` перезаписывает `RT_VERSION` с помощью pywin32, чтобы добавить `ProductDescription` (csc его не создаёт).
- Требуется ffmpeg/ffprobe в PATH и Python 3 в PATH пользователя.
