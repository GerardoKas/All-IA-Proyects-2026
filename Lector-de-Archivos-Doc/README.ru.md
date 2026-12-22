# Средство чтения файлов .doc

Просмотрщик старых документов Word (`.doc`) с извлечением текста и сохранением в `.txt`.

![Средство чтения .doc](screenshot.png)

## Требования

- Python 3.8+ с `tkinter`
- `tkinterdnd2` для перетаскивания
- Для извлечения текста: Microsoft Word (через `pywin32`) или LibreOffice (`soffice`)

## Установка

```bat
instalar-dependencias.bat
```

## Использование

- Исполняемый файл: `LectorDoc.exe`
- Скрипт: `python gui_doc.py`
- CLI: `python leer_doc.py archivo.doc [salida.txt]`

Графический интерфейс позволяет открыть `.doc`, просмотреть его на экране и сохранить как текст. Также принимает файлы, перетащенные в окно.

## Файлы

| Файл | Описание |
|---|---|
| `gui_doc.py` | Графический интерфейс tkinter с drag & drop |
| `leer_doc.py` | Извлечение текста через Word COM или LibreOffice |
| `LectorDoc.exe` | Исполняемый файл лаунчера |
| `App.ico` | Значок приложения |
| `requirements.txt` | Зависимости Python |
