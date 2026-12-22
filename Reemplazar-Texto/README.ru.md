# Reemplazar Texto

Настольная утилита для замены текста в файлах внутри папки, с фильтрами по подпапкам и расширениям.

## Возможности

- Выбор папки и текста для поиска/замены
- Опции учёта регистра и включения подпапок
- Шаблоны расширений вида `*.htm *.txt .html`
- Прогресс, сводка изменённых файлов и ошибки
- Модульные тесты в `test_reemplazar_texto.py`

## Требования

Только стандартная библиотека Python (`tkinter` включён).

## Установка

```bat
instalar-dependencias.bat
```

## Использование

- Исполняемый файл: `ReemplazarTexto.exe`
- Скрипт: `python reemplazar_texto.py`
- Тесты: `python test_reemplazar_texto.py`

## Файлы

| Файл | Описание |
|---|---|
| `reemplazar_texto.py` | Логика замены и GUI на tkinter |
| `test_reemplazar_texto.py` | Модульные тесты |
| `ReemplazarTexto.exe` | Исполняемый файл запуска |
| `App.ico` | Значок приложения |
