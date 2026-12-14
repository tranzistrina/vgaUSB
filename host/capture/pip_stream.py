"""Stream one macOS PiP window to RCA; select ESP or host Bayer dithering."""
import argparse
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "host"))
from protocol import Link
from vga_image import configure, frame
from serial.tools.list_ports import comports

SIZE = (192, 144)
N = SIZE[0] * SIZE[1]


def mono_raster(data, bayer):
    """Independent check of 192x144 centered in the 256x144 CVBS raster."""
    output = bytearray(32 * 144)
    for y in range(144):
        for x in range(192):
            rank = 0
            k = 1
            while k < bayer:
                rank = 4 * rank + 2 * bool((x ^ y) & k) + bool(y & k)
                k *= 2
            threshold = (2 * rank + 1) * 255 // (2 * bayer * bayer) if bayer else 127
            if data[y * 192 + x] > threshold:
                pos = x + 32
                output[y * 32 + pos // 8] |= 128 >> (pos % 8)
    return bytes(output)


def raster_hash(output):
    h = 2166136261
    for v in output:
        h = ((h ^ v) * 16777619) & 0xFFFFFFFF
    return f"{h:08x}"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--title", default="Bad Apple")
    p.add_argument("--port", default="/dev/cu.usbserial-1110")
    p.add_argument("--baud", type=int, default=2000000)
    p.add_argument("--dither", type=int, choices=(0, 2, 4, 8), default=4)
    p.add_argument("--dither-location", choices=("esp", "host"), default="esp")
    p.add_argument("--fps", type=float, default=15)
    p.add_argument("--seconds", type=float, default=0, help="0 = until Ctrl+C/window closes")
    args = p.parse_args()
    if not args.title.strip() or not 0 < args.fps <= 25 or args.seconds < 0:
        p.error("invalid fps/duration")
    if not any(x.device == args.port and x.vid == 0x1A86 and x.pid == 0x7523 for x in comports()):
        raise RuntimeError("expected CH340 port not found")
    process = subprocess.Popen([str(ROOT / "logs/pip"), args.title], stdout=subprocess.PIPE)
    condition = threading.Condition()
    latest = [0, None]
    ended = False

    def capture():
        nonlocal ended
        try:
            while True:
                data = process.stdout.read(N)
                if len(data) != N:
                    break
                with condition:
                    latest[:] = [latest[0] + 1, data]
                    condition.notify()
        finally:
            with condition:
                ended = True
                condition.notify()

    reader = threading.Thread(target=capture, daemon=True)
    reader.start()
    link = None
    count = distinct = index = 0
    prev = previous_wire = None
    start = time.monotonic()
    next_send = start
    try:
        with condition:
            condition.wait_for(lambda: latest[0] or ended, timeout=12)
            if latest[1] is None:
                raise RuntimeError("no complete frames from PiP")
        link = Link(args.port, args.baud)
        hello = link.call(1).decode()
        if not hello.startswith("rcaUSB"):
            raise RuntimeError("not RCA firmware")
        print(hello, flush=True)
        on_host = args.dither_location == "host"
        size = (256, 144) if on_host else SIZE
        configure(link, "mono1" if on_host else "gray8", size,
                  "off" if on_host or not args.dither else "bayer" + str(args.dither))
        print(f"dither={args.dither} location={args.dither_location} input={size}", flush=True)
        print("before:", link.call(3).decode(), flush=True)
        start = time.monotonic()
        while not args.seconds or time.monotonic() - start < args.seconds:
            with condition:
                condition.wait_for(lambda: latest[0] != index or ended, timeout=0.5)
                if latest[0] == index:
                    if ended:
                        break
                    continue
                i, data = latest
            if time.monotonic() < next_send:
                time.sleep(next_send - time.monotonic())
                with condition:
                    i, data = latest
            index = i
            if data == prev:
                continue
            next_send = time.monotonic() + 1 / args.fps
            wire = mono_raster(data, args.dither) if on_host else data
            if count and wire == previous_wire:
                prev = data
                continue
            frame(link, wire, size, None if count % 30 == 0 else previous_wire)
            previous_wire = wire
            count += 1
            distinct += 1
            if count == 1:
                actual = link.call(20).decode().lower()
                expected = raster_hash(wire if on_host else mono_raster(data, args.dither))
                print(f"first frame hash: {actual} expected: {expected}", flush=True)
                if actual != expected:
                    raise RuntimeError("framebuffer mismatch")
            prev = data
            elapsed = time.monotonic() - start
            print(f"captured={index} ack={count} changed={distinct} fps={count/max(elapsed,.001):.2f} retries={link.retries}", flush=True)
        if ended and process.wait(timeout=3) != 0:
            raise RuntimeError("PiP capture failed")
        if not count:
            raise RuntimeError("no frames acknowledged")
    except KeyboardInterrupt:
        print("Stopped by user", flush=True)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        if link:
            try:
                print("after:", link.call(3).decode(), flush=True)
                print("video:", link.call(24).decode(), flush=True)
            finally:
                link.close()
        print(f"summary captured={latest[0]} ack={count} retries={link.retries if link else 0}", flush=True)


if __name__ == "__main__":
    main()
