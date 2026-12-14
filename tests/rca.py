"""Independent readback verification for the physical CVBS framebuffer."""

import sys
from protocol import Link
from vga_image import configure, frame, pack
from PIL import Image


def digest(buf):
    h = 2166136261
    for v in buf:
        h = ((h ^ v) * 16777619) & 0xFFFFFFFF
    return f"{h:08x}".encode()


link = Link(sys.argv[1], 460800)
size = (256, 144)
try:
    print(link.call(1), link.call(24))
    for mode in ("mono1", "gray8", "color4", "rgb332-compat"):
        configure(link, mode, size)
        for col in ("black", "white", "red", "lime", "blue"):
            pixels = pack(Image.new("RGB", size, col), mode)
            frame(link, pixels, size)
            expected = digest(bytes([255 if col in ("lime", "white") else 0]) * 4608)
            actual = link.call(20)
            print(mode, col, actual, expected)
            assert actual == expected
    data = pack(Image.open("test_images/gradient.png"), "gray8")
    for n in (0, 2, 4, 8):
        configure(link, "gray8", size, "bayer" + str(n) if n else "threshold")
        frame(link, data, size)
        matrix = [[0]]
        while len(matrix) < n:
            m = len(matrix)
            matrix = [
                [
                    4 * matrix[y % m][x % m] + [[0, 2], [3, 1]][y // m][x // m]
                    for x in range(m * 2)
                ]
                for y in range(m * 2)
            ]
        expected = Image.new("1", size)
        for y in range(144):
            for x in range(256):
                t = (2 * matrix[y % n][x % n] + 1) * 255 // (2 * n * n) if n else 127
                expected.putpixel((x, y), int(x > t))
        print(n, link.call(20), digest(expected.tobytes()))
        assert link.call(20) == digest(expected.tobytes())
    print(link.call(24), link.call(3))
finally:
    link.close()
