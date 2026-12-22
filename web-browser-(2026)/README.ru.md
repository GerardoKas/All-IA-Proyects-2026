# Web Browser 2026

Простой веб-браузер с вкладками, построенный на PyQt5 и QtWebEngine.

![Веб-браузер](screenshot.png)

Приложение находится в подпапке `web_browser/`.

## Требования

- Python 3.8+
- `PyQt5`, `PyQtWebEngine`, `requests` (см. `requirements.txt`)

## Установка

```bat
instalar-dependencias.bat
```

или вручную:

```bat
cd web_browser
pip install -r requirements.txt
```

## Использование

- Исполняемый файл: `web_browser\NavegadorWeb.exe`
- Скрипт: `cd web_browser && python browser.py`

## Файлы

| Файл | Описание |
|---|---|
| `web_browser/browser.py` | Основное приложение |
| `web_browser/NavegadorWeb.exe` | Исполняемый файл-лаунчер |
| `web_browser/icono-webbrowser.ico` | Иконка приложения |
| `web_browser/requirements.txt` | Зависимости |
| `web_browser/README.md` | Подробный README приложения |
| `requirements.txt` | Зависимости (копия в корне) |
| `instalar-dependencias.bat` | Установщик зависимостей |
