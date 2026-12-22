# Py-Lector-Hexadecimal

Шестнадцатеричный просмотрщик с графическим интерфейсом. Проект содержит три версии одного и того же инструмента:

| Файл | Язык | Описание |
|---|---|---|
| `hexviewer.py` | Python + Tkinter | Оригинальная версия, с drag & drop |
| `VisorHexadecimal.exe` | C# / WinForms | Скомпилировано с помощью `csc.exe` (.NET Framework 4) |
| `VisorHexadecimalC.exe` | C / Win32 API | Скомпилировано с помощью `gcc` + `windres` |
| `HexViewer.cs` | C# | Исходный код exe .NET |
| `hexviewer.c` + `hexviewer.rc` | C | Исходный код exe на C |
| `icono-lector-hexaxedecimal.ico` | — | Значок, используемый обоими exe |

## Возможности

- Открытие файла (Ctrl+O, кнопка, drag & drop в версии на Python, или передача его в качестве аргумента)
- Вставка данных в шестнадцатеричном виде
- Просмотр hex + ASCII со смещениями, настраиваемые столбцы (8–32)
- Копирование выделенного в hex или ASCII, копирование байта под курсором (Ctrl+C)
- "Перейти к смещению" в шестнадцатеричном (`0x…`) или десятичном виде
- Постраничная загрузка при прокрутке (поддерживает большие файлы через потоковую передачу)
- Строка состояния с прогрессом, размером и выделением

## Требования

- **Python**: Python 3.8+ с Tkinter (входит в официальный установщик с python.org)
- **Версия на C#**: `csc.exe` из .NET Framework 4 (`C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`)
- **Версия на C**: `gcc` и `windres` (MinGW, например Strawberry Perl или MSYS2/MinGW-w64)

## Установка зависимостей

Выполните в Windows:

```
dependencies-installer.bat
```

Или вручную:

```
pip install -r requirements.txt
```

## Использование

### Версия на Python

```
python hexviewer.py [archivo]
```

### Исполняемые файлы

```
VisorHexadecimal.exe [archivo]
VisorHexadecimalC.exe [archivo]
```

## Сборка исполняемых файлов

### C# (csc.exe)

```
C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:anycpu /out:VisorHexadecimal.exe /win32icon:icono-lector-hexaxedecimal.ico /r:System.Windows.Forms.dll /r:System.Drawing.dll HexViewer.cs
```

### C (gcc + windres)

```
windres -i hexviewer.rc -o hexviewer_res.o -O coff
gcc -O2 -o VisorHexadecimalC.exe hexviewer.c hexviewer_res.o -mwindows -luser32 -lgdi32 -lcomdlg32
```

## Известные ограничения

- В версии на C нет drag & drop (требуется OLE `IDropTarget`), и она ограничена файлами размером ~2 ГБ.
- Версия на C# использует потоковую передачу и не имеет практического ограничения по размеру.
