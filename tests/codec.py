"""Exercise RLE and non-keyframe packed rectangle boundaries without a board."""

import random
import struct
from vga_image import frame
from protocol import packet, unpack


class Sink:
    def __init__(self, ppb):
        self.ppb = ppb
        self.stride = 256 // ppb
        self.buf = bytearray(self.stride * 144)

    def call(self, cmd, payload=b""):
        assert unpack(packet(cmd, 126, payload)[1:-1]) == (cmd, 126, payload)
        if cmd != 17:
            return
        x, y, w, h, enc = struct.unpack_from("<HHHHB", payload)
        assert x % self.ppb == w % self.ppb == 0 and x + w <= 256 and y + h <= 144
        raw = payload[9:]
        if enc:
            raw = b"".join(bytes([v]) * n for n, v in zip(raw[::2], raw[1::2]))
        width = w // self.ppb
        assert len(raw) == h * width <= 1024
        for j in range(h):
            start = (y + j) * self.stride + x // self.ppb
            self.buf[start : start + width] = raw[j * width : (j + 1) * width]


rng = random.Random(8266)
for ppb in (1, 2, 8):
    link = Sink(ppb)
    old = None
    for i in range(50):
        buf = link.buf.copy()
        if i % 10 == 0:
            buf[:] = rng.randbytes(len(buf))
        if i % 10 == 5:
            buf[:] = bytes(len(buf))
        for _ in range(i % 12):
            buf[rng.randrange(len(buf))] = rng.randrange(256)
        frame(link, bytes(buf), (256, 144), old)
        assert buf == link.buf
        old = bytes(buf)
print("150 packed full/delta round trips OK")
