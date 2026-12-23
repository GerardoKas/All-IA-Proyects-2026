# Python Drum

Секвенсор барабанов (drum machine) с графическим интерфейсом. Включает синтезированные звуки в `sounds/`, звуковые эффекты и сохранение паттернов.

![Python Drum](screenshot.png)

## Возможности

- Сетка секвенсора с пэдами для бочки, малого барабана, хай-хэта, тарелок, томов, rimshot, шейкера и cowbell
- Воспроизведение в реальном времени с `pygame`
- Звуковые эффекты в `audio_effects.py`
- Генерация звуков WAV с помощью `generate_sounds.py`
- Сохранение/загрузка паттернов в `pattern_session.json`

## Требования

- Python 3.8+
- `pygame` и `numpy` (см. `requirements.txt`)

## Установка

```bat
instalar-dependencias.bat
```

Если папки `sounds/` нет, пересоздайте её с помощью:

```bat
python generate_sounds.py
```

## Использование

- Исполняемый файл: `PythonDrum.exe`
- Скрипт: `python python_drum.py`

Приложению нужна папка `sounds/` рядом с исполняемым файлом/скриптом.

## Файлы

| Файл | Описание |
|---|---|
| `python_drum.py` | Основное приложение секвенсора |
| `audio_effects.py` | Звуковые эффекты |
| `generate_sounds.py` | Генерирует WAV-файлы в `sounds/` |
| `sounds/` | Аудиосэмплы WAV |
| `PythonDrum.exe` | Исполняемый файл запуска |
| `App.ico` | Значок приложения |
