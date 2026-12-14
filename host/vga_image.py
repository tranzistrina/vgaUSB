import argparse
import struct
import time
from itertools import groupby
from PIL import Image, ImageOps
from protocol import Link

MODES = ["mono1", "gray8", "color4", "rgb332-compat", "gray5"]
DITHER = {"threshold": 0, "off": 0, "bayer2": 2, "bayer4": 4, "bayer8": 8}


def options():
    p = argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("--port", required=True)
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--mode", choices=MODES, default="mono1")
    p.add_argument("--dither", choices=DITHER, default="off")
    p.add_argument("--invert", action="store_true")
    p.add_argument("--brightness", type=int, default=0)
    p.add_argument("--contrast", type=int, default=128)
    p.add_argument("--crop", action="store_true")
    p.add_argument(
        "--size",
        choices=[
            "128x72",
            "160x90",
            "160x120",
            "256x144",
            "256x240",
            "320x180",
            "320x240",
            "384x216",
            "512x288",
            "640x288",
            "512x576",
        ],
        default="256x144",
    )
    p.add_argument("--raw", action="store_true")
    return p


def configure(link, mode, size, dither="off", invert=False, brightness=0, contrast=128):
    if mode == "gray5" and size != (256, 144):
        raise ValueError("gray5 expects 256x144 GRAY8 input")
    link.call(12, struct.pack("<BHH", MODES.index(mode), *size))
    link.call(13, bytes([DITHER[dither], invert]))
    link.call(14, struct.pack("b", brightness))
    link.call(15, bytes([contrast]))


def pack(im, mode):
    if mode in ("gray8", "gray5"):
        return im.convert("L").tobytes()
    if mode == "mono1":
        return im.convert("1", dither=Image.Dither.NONE).tobytes()
    r, g, b = im.convert("RGB").split()
    if mode == "rgb332-compat":
        return bytes(
            (x & 224) | ((y >> 3) & 28) | (z >> 6)
            for x, y, z in zip(r.tobytes(), g.tobytes(), b.tobytes())
        )
    values = bytearray()
    for x, y, z in zip(r.tobytes(), g.tobytes(), b.tobytes()):
        green = (y + 42) // 85
        values.append((x >> 7) | (green & 2) | ((green & 1) << 3) | ((z >> 7) << 2))
    return bytes(a * 16 + b for a, b in zip(values[::2], values[1::2]))


def encode(data):
    out = bytearray()
    for v, group in groupby(data):
        n = sum(1 for _ in group)
        while n:
            count = min(n, 255)
            out.extend((count, v))
            n -= count
        if len(out) >= len(data):
            return data
    return bytes(out)


def frame(link, data, size, previous=None, raw=False):
    w, h = size
    stride = len(data) // h
    ppb = w // stride
    assert stride * h == len(data) and w == ppb * stride
    link.call(18)
    rows = 1015 // stride
    for y in range(0, h, rows):
        block = data[y * stride : (y + rows) * stride]
        height = len(block) // stride
        left, right = 0, stride
        if previous is not None:
            old = previous[y * stride : (y + rows) * stride]
            if block == old:
                continue
            changed = [i % stride for i, (a, b) in enumerate(zip(block, old)) if a != b]
            left, right = min(changed), max(changed) + 1
            rows_changed = [
                i // stride for i, (a, b) in enumerate(zip(block, old)) if a != b
            ]
            first, last = min(rows_changed), max(rows_changed) + 1
            height = last - first
            y += first
            block = block[first * stride : last * stride]
            block = b"".join(
                block[i + left : i + right] for i in range(0, len(block), stride)
            )
        wire = block if raw else encode(block)
        header = struct.pack(
            "<HHHHB",
            left * ppb,
            y,
            (right - left) * ppb,
            height,
            len(wire) < len(block),
        )
        link.call(17, header + wire)
    link.call(19)


def dimensions(args):
    return tuple(map(int, args.size.split("x")))


def setup(args):
    link = Link(args.port, args.baud)
    configure(
        link,
        args.mode,
        dimensions(args),
        args.dither,
        args.invert,
        args.brightness,
        args.contrast,
    )
    return link


def convert(im, args):
    resize = ImageOps.fit if args.crop else ImageOps.pad
    size=dimensions(args)
    if size==(512,576):
        # PAL widescreen: sample an anamorphic raster rather than square pixels.
        fitted=resize(im.convert("RGB"),(1024,576))
        return pack(fitted.resize(size,Image.Resampling.LANCZOS),args.mode)
    return pack(resize(im.convert("RGB"),size),args.mode)


if __name__ == "__main__":
    args = options().parse_args()
    data = convert(ImageOps.exif_transpose(Image.open(args.source)), args)
    link = setup(args)
    try:
        start = time.monotonic()
        sent = link.sent
        frame(link, data, dimensions(args), raw=args.raw)
        elapsed = time.monotonic() - start
        print(
            f"{elapsed:.3f}s {len(data)/elapsed:.0f} input B/s {(link.sent-sent)/elapsed:.0f} wire B/s retries={link.retries}",
            link.call(3),
        )
    finally:
        link.close()
