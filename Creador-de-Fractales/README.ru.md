# Создатель фракталов

Генератор фракталов на Python с режимом командной строки и GUI на tkinter.

![Создатель фракталов](screenshot.png)

## Возможности

- Фракталы побега: Mandelbrot, Julia и пользовательские формулы (`z = f(z,c)`)
- Фракталы из каталога: папоротник, Серпинский и Кох
- Предпросмотр, итерации, параметры Julia и сохранение в PNG

## Требования

- Python 3.8+
- `numpy` и `pillow`

## Установка

```bat
instalar-dependencias.bat
```

## Использование

- GUI: `CreadorFractales.exe` или `python gui_fractales.py`
- CLI: `python fractales.py mandelbrot salida.png`

Примеры CLI:

```bat
python fractales.py julia salida.png --cx -0.7 --cy 0.27
python fractales.py helecho helecho.png --iteraciones 200000
python fractales.py sierpinski sierpinski.png --profundidad 7
python fractales.py koch koch.png --profundidad 5
```

## Файлы

| Файл | Описание |
|---|---|
| `gui_fractales.py` | Графический интерфейс tkinter |
| `fractales.py` | Движок рендеринга и CLI |
| `CreadorFractales.exe` | Исполняемый файл-лаунчер |
| `App.ico` | Иконка приложения |
