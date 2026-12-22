# Py-Eliminar-JavaScript-de-Paginas

Простой инструмент на Python (CLI) для удаления JavaScript из HTML-файлов, плюс `.bat`, который автоматически находит все `.html`/`.htm` в папке и передаёт их скрипту.

## Что удаляет

- Теги `<script>...</script>` (встроенные и с внешним `src`)
- Самозакрывающиеся теги `<script ... />`
- Встроенные атрибуты событий: `onclick`, `onload`, `onmouseover` и т. д.
- URL `javascript:` в `href`/`src` (заменяются на `#`)

## Файлы

| Файл | Описание |
|---|---|
| `remove_js.py` | Основной скрипт CLI |
| `limpiar_web.bat` | Рекурсивно находит `.html`/`.htm` и очищает их на месте |
| `dependencies-installer.bat` | Устанавливает зависимости через pip |
| `requirements.txt` | Зависимости (нет: используется только стандартная библиотека) |

## Использование

### Вариант 1: прямой скрипт Python

```bash
# Создать archivo.sin-js.html рядом с оригиналом
python remove_js.py pagina.html

# Перезаписать исходный файл
python remove_js.py --in-place pagina.html

# Обработать всю папку (рекурсивно)
python remove_js.py --in-place --recursivo ./mi_sitio

# Несколько файлов
python remove_js.py --in-place a.html b.htm c.html
```

### Вариант 2: пакетный файл (двойной клик)

Запустите `limpiar_web.bat`. Принимает необязательный каталог в качестве параметра:

```bat
limpiar_web.bat                      REM обрабатывает папку с .bat
limpiar_web.bat "C:\ruta\mi_sitio"   REM обрабатывает указанный каталог
```

Находит все `.html`/`.htm` внутри каталога (включая подпапки) и изменяет их непосредственно на месте.

> **Примечание:** `.bat` изменяет исходные файлы. Сделайте резервную копию перед использованием, если это необходимо.

## Установка зависимостей

Скрипту не требуются внешние библиотеки. Тем не менее, вы можете запустить `dependencies-installer.bat` (или `pip install -r requirements.txt`), чтобы подготовить окружение.
