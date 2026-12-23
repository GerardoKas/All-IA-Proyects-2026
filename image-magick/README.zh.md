# ImageMagick Effects Studio

一个通过 Wand 库使用 ImageMagick 来应用图像效果的 GUI 应用程序。

## 功能

### 基本效果
- **Blur**：应用可调节的模糊（0-10）
- **Brightness**：调整亮度（-100 到 +100）
- **Contrast**：修改对比度（-100 到 +100）
- **Saturation**：控制饱和度（0-200%）

### 艺术效果
- **Charcoal**：可调节的炭笔画效果
- **Oil Paint**：油画效果
- **Sketch**：将图像转换为素描
- **Emboss**：3D 浮雕效果
- **Edge Detection**：边缘检测

### 颜色效果
- **Sepia Tone**：复古棕褐色调
- **Grayscale**：转换为灰度
- **Vintage**：带暗角的复古效果
- **Polaroid**：宝丽来照片效果

## 安装

1. 安装依赖项：
```bash
pip install -r requirements.txt
```

2. 确保你的系统上安装了 ImageMagick：
- **Windows**：从 [ImageMagick.org](https://imagemagick.org/script/download.php#windows) 下载
- **macOS**：`brew install imagemagick`
- **Linux**：`sudo apt-get install imagemagick`（Ubuntu/Debian）

## 使用方法

1. 运行应用程序：
```bash
python image_magick.py
```

2. 使用 "Load Image" 按钮加载图像
3. 使用滑块调整效果
4. 使用相应的按钮应用效果
5. 使用 "Save Result" 保存结果
6. 使用 "Reset" 返回原始图像

## 系统要求

- Python 3.7+
- ImageMagick 6.9.10+ 或 7.0+
- 操作系统：Windows、macOS、Linux

## 支持的图像格式

- JPEG (.jpg, .jpeg)
- PNG (.png)
- BMP (.bmp)
- GIF (.gif)
- TIFF (.tiff)

## 说明

- 处理后的图像临时保存在系统临时目录中
- 应用程序在显示图像时保持宽高比
- 效果应用于最后处理的版本（而非原始版本）
