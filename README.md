# vs-ico-gen

一个轻量级的 Python 命令行工具，用于将主流格式图片（PNG、JPG、BMP、WEBP 等）转换为严格符合 **Visual Studio C++ 资源编译器** 规范的 **24-bit** Windows `.ico` 图标文件。

## 功能特性

- **严格 24-bit DIB 格式**：手动构建标准 Windows 图标二进制结构（`BITMAPINFOHEADER` + 24-bit BGR 像素数据 + 1-bit AND 透明掩码），完美兼容 Visual Studio 各个版本（包括老版本 VC++ 资源编辑器），避免 32-bit PNG 压缩图标导致的预览异常或编译报错。
- **多图层自由组合**：支持 `16x16`、`24x24`、`32x32`、`48x48`、`64x64`、`256x256` 六种常用图标尺寸的任意组合（默认生成 `16x16`、`32x32`、`48x48` 三个图层）。
- **非正方形防变形**：自动以长边为基准生成透明正方形画布，将原图等比缩放并居中放置，补齐区域自动转为透明，避免图片拉伸变形。
- **透明通道保留**：自动提取原图 Alpha 通道（`Alpha < 128` 判定为透明），生成对应的 1-bit 透明掩码。

## 环境依赖

- Python 3.9+
- [Pillow](https://python-pillow.org)

安装依赖：

```bash
pip install pillow
```

## 命令行参数说明 (`--help`)

```text
usage: img_to_vs_ico.py [-h] [-o OUTPUT] [-f FORMAT [FORMAT ...]] input

将主流格式图片转换为 Visual Studio C++ 兼容的 24-bit ICO 文件

positional arguments:
  input                 输入图片路径 (支持 PNG, JPG, BMP, WEBP 等)

options:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        输出 .ico 文件路径 (默认与输入文件同名)
  -f FORMAT [FORMAT ...], --format FORMAT [FORMAT ...]
                        指定输出图层尺寸，支持 16x16 24x24 32x32 48x48 64x64 256x256
                        (默认: 16x16 32x32 48x48)
```

## 使用示例

### 1. 默认转换（生成 16x16、32x32、48x48 三个图层）
```bash
python img_to_vs_ico.py logo.png
# 输出: logo.ico
```

### 2. 指定单图层（例如仅生成 256x256）
> 提示：尺寸参数同时兼容半角 `x` 和全角 `×`。
```bash
python img_to_vs_ico.py logo.png -f 256x256
python img_to_vs_ico.py logo.png -f 256×256
```

### 3. 指定多个图层并自定义输出文件名
```bash
python img_to_vs_ico.py banner.jpg -f 48x48 64x64 -o app_icon.ico
```

### 4. 生成全套 6 种支持尺寸的图标
```bash
python img_to_vs_ico.py logo.png -f 16x16 24x24 32x32 48x48 64x64 256x256 -o full_icon.ico
```

## 在 Visual Studio C++ 中导入

1. 打开 Visual Studio 项目，进入 **资源视图（Resource View）**（快捷键 `Ctrl+Shift+E`）。
2. 右键点击项目名称 -> **添加（Add）** -> **资源（Resource...）**。
3. 在弹出窗口中选择 **Icon**，点击右侧的 **导入（Import...）**。
4. 选择生成的 `.ico` 文件即可看到对应的 24 位图层并自动绑定至 `.rc` 资源文件中。

