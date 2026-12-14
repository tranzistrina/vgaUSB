import argparse
import csv
import time
import os
from pathlib import Path
from vga_image import Link, MODES, configure, frame
from protocol import packet
from serial import SerialException

RATES = [115200, 230400, 460800, 921600, 1000000, 1500000, 2000000, 3000000]
SIZES = [
    (128, 72),
    (160, 90),
    (160, 120),
    (256, 144),
    (256, 240),
    (320, 180),
    (320, 240),
]
HEADER = "baud mode width height count seconds fps bytes_s ms retries bad rx_gap status".split()


def stats(link):
    return dict(pair.split("=") for pair in link.call(3).decode().split())


def measure(link, rate, size, mode, seconds):
    w, h = size
    n = w * h // {"mono1": 8, "color4": 2}.get(mode, 1)
    if mode != "ping":
        configure(link, mode, size, "bayer4")
    else:
        n = 1000
    data = os.urandom(n)
    first = stats(link)
    sent, retries, bad = link.sent, link.retries, link.bad
    t = time.monotonic()
    count = 0
    while time.monotonic() - t < seconds or not count:
        if mode == "ping":
            link.call(5, data)
        else:
            frame(link, data, size, raw=True)
        count += 1
    elapsed = time.monotonic() - t
    expected = link.sent - sent
    end = stats(link)
    gap = expected + len(packet(3, link.seq)) - int(end["rx"]) + int(first["rx"])
    status = ",".join(
        k + "=" + str(int(end[k]) - int(first[k]))
        for k in ["crc", "overflow", "dup", "frames"]
    )
    status += (
        ",scan_hz="
        + str(
            round(
                (int(end["scans"]) - int(first["scans"]))
                * 1000
                / (int(end["ms"]) - int(first["ms"])),
                2,
            )
        )
        + ",heap="
        + end["heap"]
        + ",reset="
        + end["reset"]
        + ",ms="
        + end["ms"]
    )
    if int(end["ms"]) <= int(first["ms"]):
        raise RuntimeError("restart")
    return [
        rate,
        mode,
        w,
        h,
        count,
        round(elapsed, 3),
        round(count / elapsed, 3) if mode != "ping" else "-",
        round(n * count / elapsed),
        round(elapsed * 1000 / count, 2),
        link.retries - retries,
        link.bad - bad,
        gap,
        status,
    ]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", required=True)
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--seconds", type=float, default=5)
    p.add_argument("--rates", action="store_true")
    p.add_argument("--output", default="benchmarks/results")
    p.add_argument("--mode", choices=MODES)
    p.add_argument("--size", choices=["256x144", "384x216", "512x288"])
    p.add_argument("--target", action="store_true")
    a = p.parse_args()
    link = Link(a.port)
    link.call(1)
    sizes = (
        [tuple(map(int, a.size.split("x")))]
        if a.size
        else ([(256, 144)] if a.target else SIZES)
    )
    modes = [a.mode] if a.mode else MODES[:4]
    rates = RATES if a.rates else [a.baud]
    path = Path(a.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".csv").open("w") as f, path.with_suffix(".md").open(
        "w"
    ) as md:

        def save(row):
            print(row, flush=True)
            csv.writer(f).writerow(row)
            print("| " + " | ".join(map(str, row)) + " |", file=md, flush=True)
            f.flush()

        save(HEADER)
        print("|---" * len(HEADER) + "|", file=md)
        for rate in rates:
            try:
                if rate != 115200:
                    link.speed(rate)
                if a.rates:
                    save(measure(link, rate, (0, 0), "ping", a.seconds))
                else:
                    for size in sizes:
                        for mode in modes:
                            save(measure(link, rate, size, mode, a.seconds))
            except (TimeoutError, SerialException, ValueError, RuntimeError) as e:
                save([rate, "failed"] + ["-"] * 10 + [str(e)])
            finally:
                if rate != 115200:
                    try:
                        link.speed(115200)
                    except (TimeoutError, SerialException, ValueError):
                        link.s.close()
                        time.sleep(2)
                        link = Link(a.port)
                        link.call(1)


if __name__ == "__main__":
    main()
