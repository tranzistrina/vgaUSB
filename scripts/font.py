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
large = ImageFont.truetype(sys.argv[1], 40)
print("static const uint16_t glyphs16[][16] PROGMEM = {")
for ch in (
    "".join(map(chr, range(32, 127))) + "".join(map(chr, range(1040, 1104))) + "Ёё"
):
    # Preserve the baseline; fit accents and descenders independently.
    _, top, _, bottom = large.getbbox(ch, anchor="ms")
    ascent = max(28, -top)
    descent = max(9, bottom)
    raw = Image.new("L", (32, ascent + descent))
    ImageDraw.Draw(raw).text((16, ascent), ch, fill=255, font=large, anchor="ms")
    im = Image.new("L", (16, 16))
    im.paste(
        raw.crop((0, 0, 32, ascent)).resize((16, 12), Image.Resampling.LANCZOS), (0, 1)
    )
    im.paste(
        raw.crop((0, ascent, 32, ascent + descent)).resize(
            (16, 3), Image.Resampling.LANCZOS
        ),
        (0, 13),
    )
    print(
        "{"
        + ",".join(
            str(sum(1 << x for x in range(16) if im.getpixel((x, y)) >= 112))
            for y in range(16)
        )
        + "},"
    )
print("};")
