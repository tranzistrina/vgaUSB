"""Use the ESP framebuffer as readback. The analog output is not measured."""

import sys
import struct
from PIL import Image
from vga_image import Link, MODES, configure, pack, frame


def digest(buf):
    h = 2166136261
    for v in buf:
        h = ((h ^ v) * 16777619) & 0xFFFFFFFF
    return f"{h:08x}".encode()


link = Link(sys.argv[1])
rate = int(sys.argv[2])
if rate != 115200:
    link.speed(rate)
try:
    for mode in MODES:
        size = (256, 144)
        configure(link, mode, size)
        for col, v in [
            ("black", 0),
            ("white", 15),
            ("red", 1),
            ("lime", 10),
            ("blue", 4),
        ]:
            if mode in MODES[:2] and v not in (0, 15):
                continue
            data = pack(Image.new("RGB", size, col), mode)
            frame(link, data, size)
            got = link.call(20)
            want = digest(bytes(4800) + bytes([v * 17]) * 28800 + bytes(4800))
            print(mode, col, got, want, link.retries)
            assert got == want
    configure(link, "gray8", size)
    data = pack(Image.open("test_images/gradient.png"), "gray8")
    sums = set()
    for b in [0, 2, 4, 8]:
        link.call(13, bytes([b, 0]))
        frame(link, data, size)
        sums.add(link.call(20))
    print("gradient", sums, link.call(3))
    assert len(sums) == 4
    try:
        link.call(17, struct.pack("<HHHHB", 255, 143, 10, 1, 1) + bytes([10, 1]))
        raise AssertionError("out of bounds accepted")
    except ValueError:
        pass
finally:
    if rate != 115200:
        link.speed(115200)
