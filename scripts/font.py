"""Generate a private build asset from a local monospace font."""

from PIL import Image, ImageDraw, ImageFont
import sys

font = ImageFont.truetype(sys.argv[1], 12)
print("#include <Arduino.h>")
print("static const uint8_t glyphs[][8] PROGMEM = {")
for ch in (
    "".join(map(chr, range(32, 127))) + "".join(map(chr, range(1040, 1104))) + "Ёё"
):
    im = Image.new("L", (8, 15))
    ImageDraw.Draw(im).text((0, 11), ch, fill=255, font=font, anchor="ls")
    im = im.resize((8, 8), Image.Resampling.LANCZOS)
    print(
        "{"
        + ",".join(
            str(sum(1 << x for x in range(8) if im.getpixel((x, y)) >= 65))
            for y in range(8)
        )
        + "},"
    )
print("};")

# The 16px font is independently rasterized, never a magnified 8x8 bitmap.
large = ImageFont.truetype(sys.argv[1], 17)
print("static const uint16_t glyphs16[][16] PROGMEM = {")
for ch in (
    "".join(map(chr, range(32, 127))) + "".join(map(chr, range(1040, 1104))) + "Ёё"
):
    im = Image.new("L", (16, 21))
    ImageDraw.Draw(im).text(
        (8, 16), ch, fill=255, font=large, anchor="ms", stroke_width=0
    )
    im = im.resize((20, 16), Image.Resampling.LANCZOS).crop((2, 0, 18, 16))
    print(
        "{"
        + ",".join(
            str(sum(1 << x for x in range(16) if im.getpixel((x, y)) >= 90))
            for y in range(16)
        )
        + "},"
    )
print("};")
