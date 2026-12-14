import subprocess
import threading
import time
from PIL import Image, ImageGrab
from vga_image import options, setup, frame, convert, dimensions


def run(a):
    if not 0 < a.fps <= 120 or a.key < 1:
        raise ValueError("fps or key interval")
    link = setup(a)
    width, height = dimensions(a)
    process = None
    latest = [None]
    done = threading.Event()
    ready = threading.Event()
    start = time.monotonic()
    decode_width = width*2 if (width,height)==(512,576) else width
    if a.source != ":desktop":
        fit = (
            f"increase,crop={decode_width}:{height}"
            if a.crop
            else f"decrease,pad={decode_width}:{height}:(ow-iw)/2:(oh-ih)/2"
        )
        vf = f"fps={a.fps},scale={decode_width}:{height}:force_original_aspect_ratio={fit}"
        process = subprocess.Popen(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-i",
                a.source,
                "-vf",
                vf,
                "-pix_fmt",
                "rgb24",
                "-f",
                "rawvideo",
                "-",
            ],
            stdout=subprocess.PIPE,
        )

    def decode():
        i = 0
        try:
            while not done.is_set():
                if process:
                    data = process.stdout.read(decode_width * height * 3)
                    if len(data) != decode_width * height * 3:
                        break
                    im = Image.frombytes("RGB", (decode_width, height), data)
                else:
                    im = ImageGrab.grab(xdisplay="")
                if done.wait(max(0, start + i / a.fps - time.monotonic())):
                    break
                latest[0] = (i, im)
                ready.set()
                i += 1
        finally:
            done.set()
            ready.set()

    threading.Thread(target=decode, daemon=True).start()
    prev = None
    index = -1
    count = 0
    try:
        while True:
            ready.wait()
            ready.clear()
            item = latest[0]
            if item is None or index == item[0]:
                if done.is_set() and item is latest[0]:
                    break
                continue
            index, im = item
            data = convert(im, a)
            try:
                frame(
                    link,
                    data,
                    (width, height),
                    None if count % a.key == 0 or a.raw else prev,
                    a.raw,
                )
            except TimeoutError:
                # A late partial update must be repaired even at EOF.
                link.call(5)
                frame(link, data, (width, height), None, a.raw)
            prev = data
            if done.is_set():
                ready.set()
            count += 1
            print(
                f"frames={count} fps={count/(time.monotonic()-start):.2f} dropped={index+1-count} retries={link.retries}",
                flush=True,
            )
        if process and process.wait():
            raise RuntimeError("ffmpeg failed")
        if not count:
            raise RuntimeError("no frames acknowledged")
    finally:
        done.set()
        if process and process.poll() is None:
            process.terminate()
            process.wait()
        link.close()


if __name__ == "__main__":
    p = options()
    p.add_argument("--fps", type=float, default=10)
    p.add_argument("--key", type=int, default=30)
    run(p.parse_args())
