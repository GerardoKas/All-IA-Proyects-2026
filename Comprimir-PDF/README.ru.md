# Сжать PDF

![Сжать PDF](screenshot.png)

Настольное приложение (Python + tkinter) для сжатия PDF-файлов.
Повторно сжимает встроенные изображения в меньшем разрешении/формате JPEG, удаляет
метаданные, вложения, JavaScript и «осиротевшие» объекты, и перезаписывает
документ с максимальным сжатием. Движок: **PyMuPDF**.

## Возможности

- **Гибкий ввод**: параметр CLI, текстовое поле с кнопкой «Обзор» или
  **drag-and-drop** PDF в окно (требуется `tkinterdnd2`, необязательно).
- **Гибкий вывод**: параметр CLI или текстовое поле; по умолчанию создаёт
  `<nombre>_comprimido.pdf` в той же папке (во избежание перезаписи). С
  флажком **«Сохранить как <nombre>-comprimido.pdf рядом с оригиналом»** вывод
  всегда создаётся как `<nombre>-comprimido.pdf` рядом с входным PDF, а
  поле «Вывод» и его кнопка «Обзор» становятся отключёнными.
- **3 предустановки качества**: Высокое (170 DPI / JPEG 85), Среднее (120 / 70,
  рекомендуется) и Низкое (90 / 55, максимальное сжатие), с настраиваемыми
  ползунками DPI и качества JPEG.
- **Очистка PDF**: метаданные, встроенные вложения, JavaScript,
  миниатюры и поля форм (необязательно, включено по умолчанию).
- Перезапись с `garbage collection`, deflate изображений/шрифтов и
  object streams.
- Полоса прогресса по изображениям, сравнение исходного/сжатого размера,
  контекстное меню и журнал ошибок в `comprimir-pdf.log` (сбрасывается при
  каждом запуске).
- Конфигурация запоминается в `config.json` рядом с приложением.

## Требования

- Python 3.10+
- `pip install -r requirements.txt` (или запустить `instalar-dependencias.bat`)

## Использование

### Графический интерфейс

```
python comprimir_pdf.py
```

1. Выберите входной PDF (или перетащите его в окно).
2. Выберите качество (пресет, DPI, JPEG) и нужна ли вам очистка.
3. Нажмите **Сжать**.

### Командная строка

```
python comprimir_pdf.py entrada.pdf [salida.pdf] [opciones]

Параметры:
  --preset alta|media|baja   Качество (по умолчанию: media)
  --dpi N                    Максимальный DPI изображений (отменяет пресет)
  --jpeg N                   Качество JPEG 1-100 (отменяет пресет)
  --sin-limpieza             Сохранить метаданные, вложения и JavaScript
  --info                     Показать страницы/изображения/размер без сжатия
```

Примеры:

```
python comprimir_pdf.py informe.pdf
python comprimir_pdf.py informe.pdf salida.pdf --preset baja
python comprimir_pdf.py informe.pdf --info
```

## Сборка EXE

```
%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:anycpu /optimize+ /out:ComprimirPDF.exe /reference:System.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /resource:comprimir_pdf.py,comprimir_pdf.py ComprimirPDFLauncher.cs AssemblyInfo.cs
python _patch_version.py ComprimirPDF.exe
```

- `ComprimirPDFLauncher.cs` встраивает `comprimir_pdf.py` как ресурс, извлекает
  его в `%TEMP%\ComprimirPDF\` и запускает с помощью `pythonw.exe`/`python.exe` из PATH
  (Python в EXE не включается).
- `PDFCOMPRESSOR_APP_DIR` заставляет `config.json` и `comprimir-pdf.log`
  сохраняться рядом с EXE.
- `_patch_version.py` перезаписывает `RT_VERSION` с помощью pywin32, чтобы добавить
  `ProductDescription` (csc его не создаёт).
- Промежуточные файлы (`*Launcher.cs`, `AssemblyInfo.cs`,
  `_patch_version.py`) удаляются после генерации EXE.
- Требуется Python 3 с установленными зависимостями в PATH пользователя.
