"""CVBS cards for comparing physical resolving power and luminance textures."""

from PIL import Image, ImageDraw
from vga_image import configure, frame, pack

CARDS = [
    (
        "512×288 · детали",
        "Видно ли тонкие вертикальные и горизонтальные полосы слева? Есть ли рябь или цвет?",
    ),
    (
        "256×144 · старый шрифт",
        "Запомни форму букв и цифр. Далее тот же текст в новом режиме.",
    ),
    (
        "512×288 · новый шрифт",
        "Различимы ли в, е, ё, Й и цифры лучше, чем на предыдущем экране?",
    ),
    (
        "Пять уровней",
        "Сколько разных полос видно сверху? Середина серая или узорчатая?",
    ),
    ("Пять уровней + Bayer", "Сравни плавность нижней шкалы с предыдущим экраном."),
    (
        "Сравнение · Bayer 4×4 при 256×144",
        "Сравни с картой 5. Какой вариант выглядит лучше?",
    ),
]


def text(link, x, y, s):
    link.call(10, bytes([x, y]))
    link.call(9, s.encode())


def show(link, n):
    link.call(11, bytes([15, 0]))
    link.call(25, bytes([1]))
    if n == 1:
        size = (512, 288)
        configure(link, "mono1", size)
        im = Image.new("1", size)
        d = ImageDraw.Draw(im)
        for k in (1, 2, 3, 4):
            x0 = 32 + (k - 1) * 112
            for x in range(x0, x0 + 96, k * 2):
                d.rectangle((x, 78, x + k - 1, 151), fill=1)
            for y in range(168, 240, 2 * k):
                d.rectangle((x0, y, x0 + 95, y + k - 1), fill=1)
        d.rectangle((16, 16, 495, 271), outline=1, width=2)
        frame(link, pack(im, "mono1"), size)
        text(link, 5, 2, "01   512x288   50 Hz")
        for i in range(4):
            text(link, 4 + i * 7, 15, str(i + 1))
    elif n in (2, 3):
        size = (256, 144) if n == 2 else (512, 288)
        configure(link, "mono1", size)
        text(link, 3, 2, f"0{n}   {size[0]}x{size[1]}")
        text(link, 3, 4, "Текст ESP8266   0123456789")
        link.call(25, bytes([2]))
        try:
            for j, line in enumerate(
                ["Привет!", "Ёжик и Йод", "0123456789", "Ш Щ Ж Ы Ъ"]
            ):
                text(link, 2, 3 + j, line)
        finally:
            link.call(25, bytes([1]))
    else:
        size = (256, 144)
        mode = "gray8" if n == 6 else "gray5"
        configure(link, mode, size, "off" if n == 4 else "bayer4")
        # Identical linear input on every card. All quantization is on ESP.
        data = bytes(
            (
                (0, 64, 128, 191, 255)[5 * x // 256]
                if 28 <= y < 78
                else x if 84 <= y < 125 else 0
            )
            for y in range(144)
            for x in range(256)
        )
        frame(link, data, size)
        text(
            link, 3, 1, ["04  GRAY5", "05  GRAY5 + BAYER4", "06  GRAY8 + BAYER4"][n - 4]
        )
