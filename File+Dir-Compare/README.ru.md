# File + Dir Compare

Утилиты для сравнения файлов и папок с интерфейсом tkinter и CLI-компаратором.

![File + Dir Compare](screenshot.png)

## Инструменты

- `FileCompare.exe` / `file_compare_gui.py`: сравнивает два текстовых файла и показывает унифицированный или контекстный diff.
- `DirectoryCompare.exe` / `dir_compare_gui.py`: рекурсивно сравнивает две папки, обнаруживает файлы только на одной стороне или отличающиеся и позволяет просмотреть diff.
- `file_compare.py`: CLI-компаратор с кодами выхода (`0` идентичны, `1` различаются, `2` ошибка).

## Требования

Только стандартная библиотека Python (включая `tkinter`).

## Установка

```bat
instalar-dependencias.bat
```

## Использование

- GUI для файлов: `FileCompare.exe` или `python file_compare_gui.py`
- GUI для папок: `DirectoryCompare.exe` или `python dir_compare_gui.py`
- CLI: `python file_compare.py archivo_a archivo_b --unified --ignore-whitespace`

## Файлы

| Файл | Описание |
|---|---|
| `file_compare_gui.py` | GUI сравнения файлов |
| `dir_compare_gui.py` | GUI сравнения папок |
| `file_compare.py` | CLI-компаратор |
| `FileCompare.exe` | Исполняемый файл GUI для файлов |
| `DirectoryCompare.exe` | Исполняемый файл GUI для папок |
| `App.ico` | Иконка приложения |
