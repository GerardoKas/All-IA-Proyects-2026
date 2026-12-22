# creaGIFS

`creaGIFS` — утилита командной строки для объединения изображений в анимированный GIF.

## Требования

- Python 3.8+ (рекомендуется)
- `Pillow` 10.x

Установка зависимостей:

```bash
pip install -r requirements.txt
```

## Использование

```bash
python app.py <ruta_imagen_o_carpeta> [otra_ruta ...] [-o salida.gif] [-d DURACION] [-l LOOP] [-s WIDTHxHEIGHT] [--optimize] [--disposal N]
```

### Примеры

- Создать GIF из нескольких изображений:

```bash
python app.py imagen1.png imagen2.png imagen3.png -o animacion.gif
```

- Создать GIF из всех изображений в папке:

```bash
python app.py carpeta_de_imagenes -o animacion.gif
```

- Изменить размер GIF:

```bash
python app.py carpeta_de_imagenes -o animacion.gif -s 400x300
```

- Настроить длительность и повтор:

```bash
python app.py carpeta_de_imagenes -o animacion.gif -d 120 -l 0
```

## Параметры

- `-o`, `--output`: путь выходного GIF (по умолчанию `output.gif`)
- `-d`, `--duration`: длительность каждого кадра в миллисекундах (по умолчанию `100`)
- `-l`, `--loop`: число повторений GIF (`0` для бесконечного)
- `-s`, `--size`: размер `WIDTHxHEIGHT`; если не указан, используется размер первого кадра
- `--optimize`: оптимизирует палитру и кадры
- `--disposal`: стратегия удаления кадров (значение от `1` до `3`, по умолчанию `2`)

## Примечания

- Обрабатываются изображения с расширениями: `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tiff`.
- Если изображения имеют разные размеры и `--size` не указан, они будут приведены к размеру первого изображения.
