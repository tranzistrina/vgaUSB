"""Read back every row, verify five subpixel patterns and raster changes."""

from vga_image import Link, configure, frame
import sys, time, random


def check(buf):
    h = 2166136261
    for v in buf:
        h = ((h ^ v) * 16777619) & 0xFFFFFFFF
    actual = l.call(20)
    print("HASH", actual, f"{h:08x}")
    assert actual == f"{h:08x}".encode()


l = Link(sys.argv[1], 2000000)
try:
    assert l.call(1).startswith((b"rcaUSB 0.4",b"rcaUSB 0.5",b"rcaUSB 0.6",b"rcaUSB 0.7"))
    for size in [(256, 144), (512, 288), (256, 144), (512, 288)]:
        configure(l, "mono1", size)
        data = random.Random(8266).randbytes(size[0] * size[1] // 8)
        frame(l, data, size, raw=True)
        check(data)
        status = l.call(24)
        print(status)
        assert (b"clk=000070c7" if size[0] == 512 else b"clk=0000f1cf") in status
    configure(l, "gray5", (256, 144))
    data = bytes(range(256)) * 144
    frame(l, data, (256, 144))

    def expected(inverted):
        upper = lower = ""
        for x in range(256):
            lit = round((255 - x if inverted else x) * 4 / 255)
            upper += ["00", "10", "10", "11", "11"][lit]
            lower += ["00", "00", "01", "01", "11"][lit]
        return int(upper + lower, 2).to_bytes(128, "big") * 144

    check(expected(False))
    l.call(13, bytes([0, 1]))
    frame(l, data, (256, 144))
    check(expected(True))
    print(l.call(3), l.call(24), l.retries)
finally:
    l.close()
