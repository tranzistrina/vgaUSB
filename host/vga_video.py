import subprocess
import threading
import time
from PIL import Image, ImageGrab
from vga_image import options, setup, frame, convert


def run(a):
    if not 0 < a.fps <= 120 or a.key < 1:
        raise ValueError("fps or key interval")
    link = setup(a)
    process = None
    latest = [None]
    done = threading.Event()
    ready = threading.Event()
    start = time.monotonic()
    if a.source != ":desktop":
        fit = (
            "increase,crop=256:144"
            if a.crop
            else "decrease,pad=256:144:(ow-iw)/2:(oh-ih)/2"
        )
        vf = f"fps={a.fps},scale=256:144:force_original_aspect_ratio={fit}"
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
                    data = process.stdout.read(256 * 144 * 3)
                    if len(data) != 256 * 144 * 3:
                        break
                    im = Image.frombytes("RGB", (256, 144), data)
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
                    (256, 144),
                    None if count % a.key == 0 or a.raw else prev,
                    a.raw,
                )
            except TimeoutError:
                prev = None
                if done.is_set():
                    ready.set()
                continue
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


if __name__ == "__main__":
    p = options()
    p.add_argument("--fps", type=float, default=10)
    p.add_argument("--key", type=int, default=30)
    run(p.parse_args())
