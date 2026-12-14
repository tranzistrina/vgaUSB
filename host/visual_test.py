"""Interactive CVBS test cards. Keep each card until the operator advances."""

import csv
import serial
import datetime as dt
import select
import sys
import time
from pathlib import Path
from PIL import Image, ImageDraw
from protocol import Link
from vga_image import configure, frame, pack

SIZE = (256, 144)
CARDS = [
    (
        "Границы",
        "Сколько рамок видно с каждой стороны? Отступы 0, 4, 8, 12 и 16 пикселей.",
    ),
    ("Геометрия", "Круг должен быть круглым. Проверь наклон и прямые линии."),
    ("Текст", "Читаются ли Ё, Й, цифры и белые буквы на чёрном фоне?"),
    ("Резкость", "Слева направо полосы шириной 1, 2, 3, 4 пикселя. Где сливаются?"),
    ("Шахматная сетка", "Есть ли рябь, цветные пятна или дрожание?"),
    ("Чёрный и белый", "Сравни две половины, проверь ореолы у границы."),
    ("Порог", "Должна быть одна резкая граница посередине."),
    ("Bayer 2x2", "Сравни ступени яркости и мерцание."),
    ("Bayer 4x4", "Сравни ступени яркости и мерцание."),
    ("Bayer 8x8", "Сравни ступени яркости и мерцание."),
    ("Движение 10 FPS", "Следи за квадратом. Для движения лучше снять короткое видео."),
    ("Движение 15 FPS", "Сравни плавность и срывы синхронизации. Это последний тест."),
]


def picture(n, step=0):
    im = Image.new("L", SIZE, 0)
    d = ImageDraw.Draw(im)
    if n == 1:
        for i in range(0, 17, 4):
            d.rectangle((i, i, 255 - i, 143 - i), outline=255)
        d.line((108, 72, 148, 72), 255)
        d.line((128, 52, 128, 92), 255)
    elif n == 2:
        for x in range(0, 256, 16):
            d.line((x, 0, x, 143), 255)
        for y in range(8, 144, 16):
            d.line((0, y, 255, y), 255)
        d.ellipse((80, 24, 176, 120), outline=255, width=3)
    elif n in (4, 5):
        im.putdata(
            [
                255 * ((x // k + (y // k if n == 5 else 0)) % 2)
                for y in range(144)
                for x in range(256)
                for k in [(1, 2, 3, 4)[x // 64]]
            ]
        )
    elif n == 6:
        d.rectangle((128, 0, 255, 143), fill=255)
        d.rectangle((72, 56, 103, 87), fill=255)
        d.rectangle((152, 56, 183, 87), fill=0)
    elif 7 <= n <= 10:
        im = Image.frombytes("L", SIZE, bytes(range(256)) * 144)
    elif n >= 11:
        x = 24 + abs((step * 4) % 368 - 184)
        d.rectangle((x, 54, x + 23, 77), fill=255)
        d.line((24, 84, 231, 84), 255)
    return im


def text(link, x, y, s):
    link.call(10, bytes([x, y]))
    link.call(9, s.encode())


def show(link, n):
    if n in (3, 6):
        link.call(11, bytes([15, 0]))
        link.call(8)
    if n == 3:
        for j, s in enumerate(
            [
                "03  ESP8266 RCA  256x144",
                "Hello, MacBook!",
                "Привет, телевизор!",
                "Ёжик, Й, Щ, Ж, Ъ, Ы, Я",
                "0123456789  Il1 O0 B8",
                "abcdefghijklmnopqrstuvwxyz",
                "АБВГДЕЁЖЗИЙКЛМНОПРСТУФ",
                "ХЦЧШЩЪЫЬЭЮЯ  + - / ?",
            ]
        ):
            text(link, 3, 2 + j * 2, s)
        return
    gray = 7 <= n <= 10
    mode = "gray8" if gray else "mono1"
    configure(
        link,
        mode,
        SIZE,
        ["threshold", "bayer2", "bayer4", "bayer8"][n - 7] if gray else "off",
    )
    frame(link, pack(picture(n), mode), SIZE)
    if n < 11:
        text(link, 12, 4 if n == 1 else 2, f" RCA {n:02d} ")


def review(link, n):
    if n == 1:
        show(link, 2)
        text(link, 12, 2, " КРУГ   ")
    elif n == 2:
        link.call(8)
        link.call(25, b"\x02")
        try:
            for j, line in enumerate(
                ["RCA 0.3", "Привет!", "Ёжик и Йод", "0123456789", "Ш Щ Ж Ы Ъ"]
            ):
                text(link, 2, 2 + j, line)
        finally:
            link.call(25, b"\x01")
    else:
        show(link, 11)


def motion(n, i, reviewing):
    im = picture(11, i)
    if reviewing and n == 4:
        draw = ImageDraw.Draw(im)
        draw.rectangle((8, 8, 247, 135), outline=255, width=2)
        draw.line((128, 10, 128, 26), 255)
    return pack(im, "mono1")


def main(port, reviewing=False, hires=False):
    cards = (
        CARDS
        if not reviewing
        else [
            (
                "Круг и сетка",
                "Выбери фиксированный 16:9 или Широкий экран вместо автоформата. Сравни круг.",
            ),
            ("Крупный текст", "Удобнее ли читать буквы?"),
            (
                "Квадрат без рамки",
                "Есть ли ступенька на квадрате? Меняется ли размер через 10–20 секунд?",
            ),
            (
                "Тот же квадрат с рамкой",
                "Изменяются ли пропорции при неподвижной рамке?",
            ),
        ]
    )

    display = review if reviewing else show
    if hires:
        import hires_cards

        cards = hires_cards.CARDS
        display = hires_cards.show
    folder = Path("logs")
    folder.mkdir(exist_ok=True)
    path = folder / dt.datetime.now().strftime("tv-%Y%m%d-%H%M%S.csv")
    rate = 2000000 if reviewing or hires else 1000000
    link = None

    def connect():
        nonlocal link
        if link is not None:
            link.s.close()
            link = None
        # RESET restores the firmware default. A transient timeout can also
        # leave the device running at the negotiated speed.
        candidate = Link(port)
        try:
            try:
                hello = candidate.call(1)
            except TimeoutError:
                candidate.s.baudrate = rate
                hello = candidate.call(1)
            if not hello.startswith(b"rcaUSB"):
                raise RuntimeError("Ожидалась прошивка RCA")
            if hires and b"gray5" not in hello:
                raise RuntimeError("Нужна прошивка RCA с gray5")
            if candidate.s.baudrate != rate:
                candidate.speed(rate)
            candidate.active_rate = rate
            if hello.startswith((b"rcaUSB 0.3", b"rcaUSB 0.4")):
                candidate.call(25, b"\x01")
            link = candidate
        except BaseException:
            candidate.s.close()
            raise

    try:
        with path.open("x", encoding="utf-8", newline="") as f:
            log = csv.writer(f)
            log.writerow(["time", "test", "name", "event", "data"])

            def record(event, data):
                log.writerow(
                    [
                        dt.datetime.now().isoformat(timespec="seconds"),
                        n,
                        cards[n - 1][0],
                        event,
                        data,
                    ]
                )
                f.flush()

            print("Журнал", path.resolve())
            n = 1
            failures = 0
            while True:
                try:
                    if link is None:
                        connect()
                    print(
                        f"\n{n:02d}/{len(cards)}  {cards[n-1][0]}   •   Вывод на телевизор…"
                    )
                    display(link, n)
                    record("shown", link.call(24).decode())
                    print("ГОТОВО   ", cards[n - 1][1])
                    print("Enter → дальше   - → назад   номер → перейти   q → выход")
                    print(
                        "Можно написать комментарий и нажать Enter для сохранения и перехода."
                    )
                    if not hires and n >= (3 if reviewing else 11):
                        i = 1
                        start = time.monotonic()
                        while not select.select(
                            [sys.stdin],
                            [],
                            [],
                            max(
                                0,
                                start + i / (10 if n == 11 else 15) - time.monotonic(),
                            ),
                        )[0]:
                            frame(link, motion(n, i, reviewing), SIZE, raw=True)
                            i += 1
                    line = sys.stdin.readline()
                    cmd = line.strip()
                    if (
                        cmd
                        and cmd.lower() not in ("q", "й", "-")
                        and cmd not in map(str, range(1, len(cards) + 1))
                    ):
                        record("comment", cmd)
                    record("end", link.call(24).decode())
                    failures = 0
                except (OSError, serial.SerialException) as exc:
                    record("connection_error", str(exc))
                    if link is not None:
                        link.s.close()
                        link = None
                    failures += 1
                    if failures > 1:
                        print(
                            "Нет связи с платой. После подключения нажми Enter, q — выход."
                        )
                        answer = sys.stdin.readline()
                        if not answer or answer.strip().lower() in ("q", "й"):
                            break
                        failures = 0
                    else:
                        print(
                            "Связь прервалась. Переподключаю и повторяю текущий тест…"
                        )
                        time.sleep(0.6)
                    continue
                if not line or cmd.lower() in ("q", "й"):
                    break
                if cmd == "-":
                    n = max(1, n - 1)
                elif cmd in map(str, range(1, len(cards) + 1)):
                    n = int(cmd)
                else:
                    if n == len(cards):
                        break
                    n += 1
            print("Готово. Журнал", path.resolve())
    finally:
        if link is not None:
            try:
                link.close()
            except (OSError, serial.SerialException):
                print("Порт закрыт. После RESET плата работает на 115200.")


if __name__ == "__main__":
    main(sys.argv[1], "--review" in sys.argv, "--hires" in sys.argv)
