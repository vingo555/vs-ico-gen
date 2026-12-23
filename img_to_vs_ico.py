import argparse
import os
import struct
import sys
from PIL import Image

SUPPORTED_SIZES = {16, 24, 32, 48, 64, 256}
DEFAULT_SIZES = [16, 32, 48]


def parse_size(size_str: str) -> int:
    """解析 '256x256' 或 '256×256' 格式并校验是否在支持列表中"""
    normalized = size_str.lower().replace("×", "x")
    parts = normalized.split("x")
    if len(parts) != 2 or parts[0] != parts[1] or not parts[0].isdigit():
        raise argparse.ArgumentTypeError(
            f"无效的尺寸格式: '{size_str}'，请使用如 16x16 或 256x256"
        )
    val = int(parts[0])
    if val not in SUPPORTED_SIZES:
        raise argparse.ArgumentTypeError(
            f"不支持的尺寸: {size_str}。仅支持: {', '.join(f'{s}x{s}' for s in sorted(SUPPORTED_SIZES))}"
        )
    return val


def pad_to_square(img: Image.Image) -> Image.Image:
    """将非正方形图片等比缩放并居中放置于透明正方形画布中，避免拉伸变形"""
    rgba_img = img.convert("RGBA")
    w, h = rgba_img.size
    if w == h:
        return rgba_img

    max_side = max(w, h)
    # 创建全透明正方形画布 (Alpha = 0)
    square_canvas = Image.new("RGBA", (max_side, max_side), (0, 0, 0, 0))
    offset_x = (max_side - w) // 2
    offset_y = (max_side - h) // 2
    square_canvas.paste(rgba_img, (offset_x, offset_y))
    return square_canvas


def create_24bit_dib(img: Image.Image) -> bytes:
    """将正方形 PIL Image 转换为符合 Windows ICO 规范的 24-bit DIB + 1-bit AND 掩码"""
    width, height = img.size
    rgba_img = img.convert("RGBA")
    pixels = rgba_img.load()

    # Windows DIB 每行字节数必须 4 字节对齐
    xor_row_stride = (width * 3 + 3) & ~3
    and_row_stride = ((width + 31) // 32) * 4

    xor_data = bytearray()
    and_data = bytearray()

    # 从下到上（Bottom-Up）扫描像素
    for y in range(height - 1, -1, -1):
        xor_row = bytearray()
        and_row = bytearray(and_row_stride)

        for x in range(width):
            r, g, b, a = pixels[x, y]
            # Alpha < 128 判定为透明：AND 掩码对应位置 1，XOR 置黑
            if a < 128:
                xor_row.extend((0, 0, 0))
                and_row[x // 8] |= 1 << (7 - (x % 8))
            else:
                # 24-bit 按 BGR 顺序写入，AND 掩码保持为 0（不透明）
                xor_row.extend((b, g, r))

        xor_row.extend(b"\x00" * (xor_row_stride - len(xor_row)))
        xor_data.extend(xor_row)
        and_data.extend(and_row)

    bi_size_image = len(xor_data) + len(and_data)
    bmp_header = struct.pack(
        "<IiiHHIIiiII",
        40,  # biSize
        width,  # biWidth
        height * 2,  # biHeight (XOR + AND 高度之和)
        1,  # biPlanes
        24,  # biBitCount (严格 24-bit)
        0,  # biCompression (BI_RGB 无压缩)
        bi_size_image,  # biSizeImage
        0,
        0,
        0,
        0,
    )

    return bmp_header + xor_data + and_data


def convert_to_vs_ico(input_path: str, output_path: str, sizes: list[int]) -> None:
    """将主流格式图片转换为包含指定 24-bit 图层的 .ico 文件"""
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"找不到输入文件: {input_path}")

    # 去重并按尺寸从小到大排序
    target_sizes = sorted(set(sizes))

    with Image.open(input_path) as src_img:
        # 非正方形先居中补全为正方形（留白区域透明）
        square_img = pad_to_square(src_img)

        dib_blocks = []
        for size in target_sizes:
            resized = square_img.resize((size, size), Image.Resampling.LANCZOS)
            dib_blocks.append((size, create_24bit_dib(resized)))

    # 构建 ICONDIR 文件头 (6 字节)
    count = len(dib_blocks)
    icondir = struct.pack("<HHH", 0, 1, count)

    # 构建 ICONDIRENTRY 目录项 (每项 16 字节)
    offset = 6 + count * 16
    entries = bytearray()

    for size, dib in dib_blocks:
        dib_size = len(dib)
        # Windows ICO 规范中，256 像素在目录项中用 0 表示
        dim_byte = 0 if size == 256 else size
        entry = struct.pack(
            "<BBBBHHII",
            dim_byte,  # bWidth
            dim_byte,  # bHeight
            0,  # bColorCount (24-bit 填 0)
            0,  # bReserved
            1,  # wPlanes
            24,  # wBitCount (24-bit)
            dib_size,  # dwBytesInRes
            offset,  # dwImageOffset
        )
        entries.extend(entry)
        offset += dib_size

    with open(output_path, "wb") as f:
        f.write(icondir)
        f.write(entries)
        for _, dib in dib_blocks:
            f.write(dib)

    layer_desc = ", ".join(f"{s}x{s} 24-bit" for s in target_sizes)
    print(f"转换成功: {output_path} -> 包含图层: [{layer_desc}]")


def main():
    parser = argparse.ArgumentParser(
        description="将主流格式图片转换为 Visual Studio C++ 兼容的 24-bit ICO 文件"
    )
    parser.add_argument("input", help="输入图片路径 (支持 PNG, JPG, BMP, WEBP 等)")
    parser.add_argument(
        "-o", "--output", help="输出 .ico 文件路径 (默认与输入文件同名)"
    )
    parser.add_argument(
        "-f",
        "--format",
        nargs="+",
        type=parse_size,
        default=DEFAULT_SIZES,
        help="指定输出图层尺寸，支持 16x16 24x24 32x32 48x48 64x64 256x256 (默认: 16x16 32x32 48x48)",
    )

    # 不带任何参数直接运行时，自动显示完整帮助信息
    if len(sys.argv) == 1:
        parser.print_help()
        sys.exit(0)

    args = parser.parse_args()
    out_file = args.output or (os.path.splitext(args.input)[0] + ".ico")

    try:
        convert_to_vs_ico(args.input, out_file, args.format)
    except Exception as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
