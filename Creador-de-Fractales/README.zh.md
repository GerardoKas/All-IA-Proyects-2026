# 分形创建器

Python 分形生成器，具有命令行模式和 tkinter GUI。

![分形创建器](screenshot.png)

## 功能特性

- 逃逸分形：Mandelbrot、Julia 和自定义公式（`z = f(z,c)`）
- 目录分形：蕨叶、Sierpinski 和 Koch
- 预览、迭代、Julia 参数和保存为 PNG

## 要求

- Python 3.8+
- `numpy` 和 `pillow`

## 安装

```bat
instalar-dependencias.bat
```

## 用法

- GUI：`CreadorFractales.exe` 或 `python gui_fractales.py`
- CLI：`python fractales.py mandelbrot salida.png`

CLI 示例：

```bat
python fractales.py julia salida.png --cx -0.7 --cy 0.27
python fractales.py helecho helecho.png --iteraciones 200000
python fractales.py sierpinski sierpinski.png --profundidad 7
python fractales.py koch koch.png --profundidad 5
```

## 文件

| 文件 | 说明 |
|---|---|
| `gui_fractales.py` | tkinter 图形界面 |
| `fractales.py` | 渲染引擎和 CLI |
| `CreadorFractales.exe` | 启动器可执行文件 |
| `App.ico` | 应用程序图标 |
