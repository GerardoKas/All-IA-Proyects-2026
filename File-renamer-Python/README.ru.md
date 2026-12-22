# File Renamer

GUI-приложение на Python для пакетного переименования файлов (tkinter).

## Возможности

- Открыть папку с помощью **Browse** или перетащить файлы и папки из Проводника (DnD).
- Необязательный рекурсивный список (**Subfolders**) с относительными путями.
- Установите **Directories**, чтобы переименовывать папки вместо файлов.
- Фильтр файлов по маскам (`*.txt`, `*Compilado*`, `ANALISIS\*.htm`) + кнопка **Update**.
- **Select All**, **Deselect All**, **Clear** и встроенное редактирование (двойной клик).
- Контекстное меню с действиями приложения.
- Find/Replace, Prefix/Suffix, Numbering, изменение расширения и комбо **Case** (Original/UPPERCASE/lowercase/Title Case/Sentence case).
- Пресеты и недавние папки.
- **Preview**, **Rename** и **Undo** (создаёт `undo_rename.bat`).
- EXE, созданный с помощью `csc.exe`, который встраивает `FileRenamer.py` (`FileRenamer.exe` / `FileRenamer-csc.exe`); требует установленного Python в PATH.
- `FileRenamer.log` в папке проекта регистрирует ошибки и сбрасывается при каждом открытии.

## Требования

- Python 3.x (tkinter включён).
- `tkinterdnd2` для drag-and-drop (необязательно; без него приложение работает, но без DnD).

## Установка

Выполните `instalar-dependencias.bat` или `pip install -r requirements.txt`.

## Использование

- `python FileRenamer.py`
- или запустите `FileRenamer.exe` / `FileRenamer-csc.exe` (нужен Python в PATH).

Затем: выберите/перетащите папку, настройте параметры, используйте **Preview** и **Rename**.

## Лицензия

MIT
