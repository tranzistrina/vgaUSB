from pathlib import Path
from PIL import Image, ImageDraw

Path("test_images").mkdir(exist_ok=True)
for name in ["gradient", "bars", "geometry", "chess", "fine", "dither"]:
    im = Image.new("RGB", (256, 144))
    d = ImageDraw.Draw(im)
    if name == "geometry":
        d.rectangle((1, 1, 254, 142), outline="white")
        d.ellipse((64, 8, 191, 135), outline="cyan", width=3)
        d.line((0, 0, 255, 143), "red")
    else:
        for y in range(144):
            for x in range(256):
                v = {
                    "gradient": x,
                    "bars": 255,
                    "chess": 255 * ((x // 8 + y // 8) % 2),
                    "fine": 255 * ((x + y) % 2),
                    "dither": 16 + 32 * (x // 32),
                }[name]
                im.putpixel(
                    (x, y),
                    (
                        tuple(255 * ((x // 32 >> i) & 1) for i in range(3))
                        if name == "bars"
                        else (v, v, v)
                    ),
                )
    im.save("test_images/" + name + ".png")
