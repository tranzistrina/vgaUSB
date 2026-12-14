"""Check which page the CVBS ISR can read across split rectangles."""

import sys
import struct
import time
from protocol import Link
from vga_image import configure


def digest(data):
    h = 2166136261
    for v in data:
        h = ((h ^ v) * 16777619) & 0xFFFFFFFF
    return f"{h:08x}".encode()


l = Link(sys.argv[1])
try:
    assert l.call(1).startswith((b"rcaUSB 0.3",b"rcaUSB 0.4",b"rcaUSB 0.5",b"rcaUSB 0.6",b"rcaUSB 0.7"))
    configure(l, "mono1", (256, 144))
    data = bytearray(4608)
    for x in (4, 8):
        old = digest(data)
        l.call(18)
        for y, h in ((54, 8), (62, 16)):
            l.call(17, struct.pack("<HHHHB", 8 * x, y, 24, h, 0) + bytes([255]) * 3 * h)
            for row in range(y, y + h):
                data[32 * row + x : 32 * row + x + 3] = b"\xff" * 3
            time.sleep(0.06)
            assert l.call(20) == old
        l.call(19)
        assert l.call(20) == digest(data)
    l.call(25, b"\x02")
    l.call(8)
    l.call(9, ("Привет!\n" * 11).encode())
    assert b"xy=0,8" in l.call(3)
    print("Both split frames, delta preservation and large scroll OK", l.call(24))
finally:
    l.call(25, b"\x01")
    l.close()
