# creaGIFS

`creaGIFS` 是一个用于将图像合并为动画 GIF 的命令行工具。

## 要求

- Python 3.8+（推荐）
- `Pillow` 10.x

安装依赖：

```bash
pip install -r requirements.txt
```

## 用法

```bash
python app.py <ruta_imagen_o_carpeta> [otra_ruta ...] [-o salida.gif] [-d DURACION] [-l LOOP] [-s WIDTHxHEIGHT] [--optimize] [--disposal N]
```

### 示例

- 从多张图像创建 GIF：

```bash
python app.py imagen1.png imagen2.png imagen3.png -o animacion.gif
```

- 从文件夹中的所有图像创建 GIF：

```bash
python app.py carpeta_de_imagenes -o animacion.gif
```

- 更改 GIF 尺寸：

```bash
python app.py carpeta_de_imagenes -o animacion.gif -s 400x300
```

- 调整时长和重复次数：

```bash
python app.py carpeta_de_imagenes -o animacion.gif -d 120 -l 0
```

## 选项

- `-o`, `--output`：输出 GIF 的路径（默认 `output.gif`）
- `-d`, `--duration`：每帧的时长（毫秒）（默认 `100`）
- `-l`, `--loop`：GIF 的重复次数（`0` 表示无限循环）
- `-s`, `--size`：尺寸 `WIDTHxHEIGHT`；如果未指定，则使用第一帧的尺寸
- `--optimize`：优化调色板和帧
- `--disposal`：帧的处置策略（取值介于 `1` 和 `3` 之间，默认 `2`）

## 注意事项

- 处理以下扩展名的图像：`.png`、`.jpg`、`.jpeg`、`.webp`、`.bmp`、`.tiff`。
- 如果图像尺寸不同且未指定 `--size`，它们将被调整为第一张图像的尺寸。
