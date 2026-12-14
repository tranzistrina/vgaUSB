"""Stream an explicitly selected macOS PiP or display to RCA."""
import argparse
import select
from collections import deque
from functools import lru_cache
from PIL import Image
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "host"))
from protocol import Link
from delta import send_native, send_compressed
from vga_image import configure, frame
from serial.tools.list_ports import comports

SIZE = (192, 144)
N = SIZE[0] * SIZE[1]


@lru_cache(maxsize=8)
def bayer_tables(bayer):
    n = bayer or 1
    tables = []
    for y in range(n):
        row = []
        for x in range(n):
            rank, k = 0, 1
            while k < bayer:
                rank = 4 * rank + 2 * bool((x ^ y) & k) + bool(y & k)
                k *= 2
            t = (2 * rank + 1) * 255 // (2 * bayer * bayer) if bayer else 127
            row.append(bytes(255 if v > t else 0 for v in range(256)))
        tables.append(row)
    return tables


def mono_raster(data, bayer, size=SIZE, raster_width=None):
    """Apply Bayer and center 4:3 pixels in the native 16:9 raster."""
    w, h = size
    assert w>0 and h>0 and len(data)==w*h and (raster_width is None or raster_width>=w)
    out_w = raster_width or h * 16 // 9
    left = (out_w - w) // 2
    tables = bayer_tables(bayer)
    n = len(tables)
    gray = bytearray(data)
    for y in range(n):
        for x in range(n):
            for j in range(y, h, n):
                offset = j*w+x
                gray[offset:(j+1)*w:n] = data[offset:(j+1)*w:n].translate(tables[y][x])
    packed = Image.frombytes("L", size, bytes(gray)).convert("1", dither=Image.Dither.NONE)
    result = Image.new("1", (out_w,h))
    result.paste(packed, (left,0))
    return result.tobytes()


def raster_hash(output):
    h = 2166136261
    for v in output:
        h = ((h ^ v) * 16777619) & 0xFFFFFFFF
    return f"{h:08x}"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", choices=("pip","display","virtual"), default="pip")
    p.add_argument("--virtual-size", choices=("512x288","1024x576","256x144"), default="512x288")
    p.add_argument("--capture-size", help="native dimensions of an existing RCA virtual display")
    p.add_argument("--display-id", type=int, help="CG display ID; default is primary")
    p.add_argument("--title", default="Bad Apple")
    p.add_argument("--port", default="/dev/cu.usbserial-1110")
    p.add_argument("--baud", type=int, default=2000000)
    p.add_argument("--dither", type=int, choices=(0, 2, 4, 8), default=4)
    p.add_argument("--dither-location", choices=("esp", "host"), default="host")
    p.add_argument("--resolution", choices=("256x144", "512x288", "640x288", "512x576"), default="512x288")
    p.add_argument("--delta", choices=("adaptive","rect","compressed","raw","raw-full"), default="adaptive")
    p.add_argument("--fps", type=float, default=25)
    p.add_argument("--keep-last-frame", action="store_true", help="do not blank display on exit")
    p.add_argument("--report-idle", action="store_true")
    p.add_argument("--dashboard", action="store_true", help="live FPS counter in Terminal")
    p.add_argument("--seconds", type=float, default=0, help="0 = until Ctrl+C/window closes")
    args = p.parse_args()
    if not args.title.strip() or not 0 < args.fps <= 25 or args.seconds < 0:
        p.error("invalid fps/duration")
    if not any(x.device == args.port and x.vid == 0x1A86 and x.pid == 0x7523 for x in comports()):
        raise RuntimeError("expected CH340 port not found")
    high = args.resolution != "256x144"
    wide = args.resolution == "640x288"
    interlace = args.resolution == "512x576"
    input_size = (384,576) if interlace else (480,288) if wide else (384,288) if high else SIZE
    raster_size = (512,576) if interlace else (640,288) if wide else (512,288) if high else (256,144)
    virtual = args.source == "virtual"
    desktop = args.source in ("display","virtual")
    if desktop: input_size = raster_size
    if args.display_id is not None and not desktop: p.error("--display-id requires display or virtual source")
    if args.capture_size and (not virtual or args.display_id is None): p.error("--capture-size requires an existing virtual display")
    if virtual and args.display_id is not None and not args.capture_size: p.error("existing virtual display requires --capture-size")
    if (desktop or wide or interlace) and args.dither_location != "host":
        p.error("experimental high modes require host MONO1")
    capture_size = ((1024,576) if desktop else (768,576)) if interlace else input_size
    owner = None
    if virtual and args.display_id is None:
        owner = subprocess.Popen([str(ROOT/"logs/virtual-display"), *args.virtual_size.split("x")], stdout=subprocess.PIPE)
        try:
            if not select.select([owner.stdout],[],[],12)[0]:
                raise RuntimeError("virtual display creation timed out")
            did, vw, vh = map(int,owner.stdout.readline().split())
            args.display_id=did
            capture_size=(vw,vh)
            print(f"Virtual source {did}: {vw}x{vh}; RCA {args.resolution}",flush=True)
        except BaseException:
            owner.terminate()
            owner.wait(timeout=5)
            raise
    if args.capture_size:
        capture_size=tuple(map(int,args.capture_size.split("x")))
        if len(capture_size)!=2 or not all(0<x<=2048 for x in capture_size): p.error("invalid capture dimensions")
    nbytes = capture_size[0] * capture_size[1]
    command = [str(ROOT / "logs/pip"), args.title, "0",
               "interlace" if interlace else "wide" if wide else "hires" if high else "low",
               args.source]
    if args.display_id is not None: command.append(str(args.display_id))
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE)
    except BaseException:
        if owner:
            owner.terminate()
            owner.wait(timeout=5)
        raise
    condition = threading.Condition()
    latest = [0, None]
    ended = False

    def capture():
        nonlocal ended
        try:
            while True:
                data = process.stdout.read(nbytes)
                if len(data) != nbytes:
                    break
                if capture_size!=input_size:
                    method=Image.Resampling.NEAREST if virtual and capture_size[0]<=input_size[0] and capture_size[1]<=input_size[1] else Image.Resampling.LANCZOS
                    data = Image.frombytes("L",capture_size,data).resize(input_size,method).tobytes()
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
    patch_count = rect_count = compressed_count = 0
    ack_times = deque()
    last_report = 0.0
    encode_total = send_total = 0.0
    max_send = 0.0
    samples = 0

    def report():
        nonlocal last_report
        now = time.monotonic()
        elapsed = max(now-start,.001)
        while ack_times and now-ack_times[0]>2:
            ack_times.popleft()
        live_fps = len(ack_times)/min(2,elapsed)
        if args.report_idle and not args.dashboard:
            if now-last_report<0.5:return
            last_report=now
        if args.dashboard:
            if now-last_report<0.25:
                return
            last_report=now
            msg = (f"RCA {args.resolution} | FPS: {live_fps:5.1f} | AVG: {count/elapsed:5.1f} "
                   f"| ACK: {count} | CAP: {latest[0]} | retries: {link.retries}"
                   f" | encode {1000*encode_total/max(samples,1):.1f}ms / send {1000*send_total/max(samples,1):.1f}ms")
            if sys.stdout.isatty():
                print("\r\x1b[2K"+msg,end="",flush=True)
                print(f"\x1b]0;RCA {args.resolution} - {live_fps:.1f} FPS\x07",end="",flush=True)
            else:
                print(msg,flush=True)
        else:
            print(f"FPS NOW={live_fps:5.1f} | AVG={count/elapsed:5.1f} | {args.resolution} | captured={index} ack={count} changed={distinct} fps={count/elapsed:.2f} retries={link.retries} patches={patch_count} compressed={compressed_count} wire={link.sent}",flush=True)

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
        if wide and "640x288" not in hello:
            raise RuntimeError("firmware does not advertise 640x288")
        if interlace and "512x576i" not in hello:
            raise RuntimeError("firmware does not advertise 512x576i")
        on_host = args.dither_location == "host"
        compressed = on_host and args.delta in ("adaptive","compressed") and "delta27" in hello
        adaptive = on_host and args.delta == "adaptive" and "delta26" in hello
        if args.delta == "compressed" and not compressed:
            raise RuntimeError("firmware does not advertise delta27")
        size = raster_size if on_host else input_size
        configure(link, "mono1" if on_host else "gray8", size,
                  "off" if on_host or not args.dither else "bayer" + str(args.dither))
        print(f"dither={args.dither} location={args.dither_location} input={size} transport={args.delta}", flush=True)
        print("before:", link.call(3).decode(), flush=True)
        start = time.monotonic()
        while not args.seconds or time.monotonic() - start < args.seconds:
            with condition:
                condition.wait_for(lambda: latest[0] != index or ended, timeout=0.5)
                if latest[0] == index:
                    if ended:
                        break
                    if args.dashboard or args.report_idle: report()
                    continue
                i, data = latest
            if time.monotonic() < next_send:
                time.sleep(max(0,next_send - time.monotonic()))
                with condition:
                    i, data = latest
            index = i
            if data == prev:
                if args.dashboard or args.report_idle: report()
                continue
            next_send = time.monotonic() + 1 / args.fps
            encode_start=time.monotonic()
            wire = mono_raster(data, args.dither, input_size, raster_size[0]) if on_host else data
            if count and wire == previous_wire:
                prev = data
                if args.dashboard or args.report_idle: report()
                continue
            encode_total += time.monotonic()-encode_start
            send_start=time.monotonic()
            base = None if count % 30 == 0 else previous_wire
            if compressed:
                send_compressed(link, wire, size, base)
                compressed_count += 1
            elif adaptive:
                kind = send_native(link, wire, size, base)
                patch_count += kind == "patch"
                rect_count += kind == "rect"
            else:
                frame(link, wire, size, None if args.delta=="raw-full" else base,
                      raw=args.delta in ("raw","raw-full"))
                rect_count += 1
            send_elapsed=time.monotonic()-send_start
            send_total+=send_elapsed; max_send=max(max_send,send_elapsed); samples+=1
            previous_wire = wire
            count += 1
            distinct += 1
            if count == 1:
                actual = link.call(20).decode().lower()
                expected = raster_hash(wire if on_host else mono_raster(data, args.dither, input_size, raster_size[0]))
                print(f"first frame hash: {actual} expected: {expected}", flush=True)
                if actual != expected:
                    raise RuntimeError("framebuffer mismatch")
            prev = data
            ack_times.append(time.monotonic())
            report()
        if ended and process.wait(timeout=3) != 0:
            raise RuntimeError("PiP capture failed")
        if not count:
            raise RuntimeError("no frames acknowledged")
    except KeyboardInterrupt:
        print("\nStopped by user", flush=True)
    finally:
        if args.dashboard: print(flush=True)
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        if owner:
            if owner.poll() is None: owner.terminate()
            try: owner.wait(timeout=5)
            except subprocess.TimeoutExpired:
                owner.kill();owner.wait()
        if link:
            try:
                print("after:", link.call(3).decode(), flush=True)
                print("video:", link.call(24).decode(), flush=True)
                if desktop and not args.keep_last_frame:
                    link.call(11,bytes([15,0]))
                    link.call(8)
                    print("Desktop output blanked",flush=True)
            finally:
                link.close()
        print(f"profile encode_ms={1000*encode_total/max(samples,1):.2f} send_ms={1000*send_total/max(samples,1):.2f} max_send_ms={1000*max_send:.2f}",flush=True)
        print(f"summary captured={latest[0]} ack={count} retries={link.retries if link else 0} patches={patch_count} rect={rect_count} compressed={compressed_count} wire={link.sent if link else 0}", flush=True)


if __name__ == "__main__":
    main()
