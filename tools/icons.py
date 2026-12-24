"""Check packaging/icon.png (Linux), icon.ico (Windows) and icon.icns (macOS): whole files that show the same picture.

packaging/ICON.md says where the picture comes from. Nothing here belongs to one game."""
import argparse
from pathlib import Path
import struct
import zlib

PACKAGING = Path(__file__).resolve().parents[1] / "packaging"
# Type of each image in an .icns and its size in pixels. ic11, ic12 and ic10 are the images of 16, 32 and 512 points for sharp screens.
ICNS = {b"ic11": 32, b"ic12": 64, b"ic07": 128, b"ic08": 256, b"ic09": 512, b"ic10": 1024}
GRID = 8


def png_size(data):
    """Width and height of a PNG with 8 bits a colour, with or without transparency."""
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR" or data[24:29] not in (b"\x08\x02\0\0\0", b"\x08\x06\0\0\0"):
        raise ValueError("Not a plain PNG with 8 bits a colour")
    return struct.unpack(">II", data[16:24])


def read_ico(data):
    """[(size, image)] of an .ico."""
    zero, kind, count = struct.unpack_from("<HHH", data)
    if zero or kind != 1:
        raise ValueError("Not an .ico")
    images = []
    for n in range(count):
        width, height, _, _, _, bits, length, at = struct.unpack_from("<BBBBHHII", data, 6 + 16 * n)
        image, size = data[at:at + length], width or 256
        inside = png_size(image) if image[:4] == b"\x89PNG" else (lambda w, h: (w, h // 2))(*struct.unpack_from("<ii", image, 4))
        if len(image) != length or bits != 32 or (height or 256) != size or inside != (size, size):
            raise ValueError(f"Damaged image of {size} pixels")
        images.append((size, image))
    return images


def read_icns(data):
    """[(size, image)] of an .icns made of PNG images."""
    if data[:4] != b"icns" or struct.unpack_from(">I", data, 4)[0] != len(data):
        raise ValueError("Not an .icns")
    images, at = [], 8
    while at < len(data):
        kind, length = data[at:at + 4], struct.unpack_from(">I", data, at + 4)[0]
        image = data[at + 8:at + length]
        if length < 8 or at + length > len(data) or png_size(image) != (ICNS.get(kind),) * 2:
            raise ValueError(f"Damaged image {kind}")
        images.append((ICNS[kind], image))
        at += length
    return images


def rows(image):
    """Rows of (red, green, blue) from a PNG, or from the uncompressed form in an .ico."""
    if image[:4] != b"\x89PNG":
        size = struct.unpack_from("<i", image, 4)[0]
        lines = [image[40 + 4 * size * y:40 + 4 * size * (y + 1)] for y in reversed(range(size))]
        return [[(line[x + 2], line[x + 1], line[x]) for x in range(0, 4 * size, 4)] for line in lines]
    (width, height), step = png_size(image), 4 if image[25] == 6 else 3
    packed, at = b"", 8
    while at < len(image):
        length, kind = struct.unpack_from(">I4s", image, at)
        body = image[at + 8:at + 8 + length]
        if zlib.crc32(kind + body) != struct.unpack_from(">I", image, at + 8 + length)[0]:
            raise ValueError("Damaged PNG")
        packed, at = packed + (body if kind == b"IDAT" else b""), at + 12 + length
    raw, result, above = zlib.decompress(packed), [], bytearray(width * step)
    for y in range(height):
        start = y * (width * step + 1)
        method, line = raw[start], bytearray(raw[start + 1:start + 1 + width * step])
        for i in range(len(line)) if method else ():
            a, b, c = line[i - step] if i >= step else 0, above[i], above[i - step] if i >= step else 0
            if method == 4:
                p = a + b - c
                guess = min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]
            else:
                guess = (a, b, (a + b) // 2)[method - 1]
            line[i] = (line[i] + guess) & 255
        above = line
        result.append(list(zip(line[0::step], line[1::step], line[2::step])))
    return result


def summary(image):
    """The mean colours of a grid of fields: alike for one picture in different sizes."""
    lines = rows(image)
    side = len(lines) // GRID
    fields = [[line[x] for line in lines[y * side:(y + 1) * side] for x in range(k * side, (k + 1) * side)] for y in range(GRID) for k in range(GRID)]
    return [sum(colour[c] for colour in field) / len(field) for field in fields for c in range(3)]


def check(png, ico, icns):
    """The sizes in each file, or ValueError. All images must show the picture of the PNG."""
    files = {"png": [(png_size(png)[0], png)], "ico": read_ico(ico), "icns": read_icns(icns)}
    if png_size(png) != (512, 512) or not {16, 32, 48, 256} <= {s for s, _ in files["ico"]} or not {128, 256, 512} <= {s for s, _ in files["icns"]}:
        raise ValueError("A size is missing")
    wanted = summary(png)
    for name, images in files.items():
        for size, image in images:
            if max(abs(a - b) for a, b in zip(summary(image), wanted)) > 24:
                raise ValueError(f"The image of {size} pixels in the {name} file shows another picture")
    return {name: [size for size, _ in images] for name, images in files.items()}


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(check(*((PACKAGING / f"icon.{kind}").read_bytes() for kind in ("png", "ico", "icns"))))


if __name__ == "__main__":
    main()
