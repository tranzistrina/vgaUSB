"""Offline checks for PiP 4:3 placement and spatial Bayer."""
from capture.pip_stream import mono_raster, raster_hash, N

black = bytes(32 * 144)
white = (bytes(4) + bytes([255]) * 24 + bytes(4)) * 144
for n in (0, 2, 4, 8):
    assert mono_raster(bytes(N), n) == black
    assert mono_raster(bytes([255]) * N, n) == white
    gray = mono_raster(bytes([128]) * N, n)
    assert all(gray[y * 32:y * 32 + 4] == bytes(4) and
               gray[y * 32 + 28:y * 32 + 32] == bytes(4) for y in range(144))
    lit = sum(v.bit_count() for v in gray)
    assert lit == (N if n == 0 else N // 2), (n, lit)
assert raster_hash(black) == f"{2166136261 * pow(16777619, len(black), 2**32) % 2**32:08x}"
print("PiP raster, black sidebars, black/white and half-tone OK")
