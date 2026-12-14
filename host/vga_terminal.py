import argparse
import sys
import os
import tty
import termios
from protocol import Link, ports


def send(link, block):
    for i in range(0, len(block), 256):
        link.call(9, block[i : i + 256])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port")
    p.add_argument("--baud", type=int, default=115200)
    for name in ("list-ports", "clear", "interactive", "status"):
        p.add_argument("--" + name, action="store_true")
    p.add_argument("--size", choices=["256x144", "512x288"])
    p.add_argument("--scale", type=int, choices=[1, 2])
    p.add_argument("--file")
    p.add_argument("--text")
    for name in ("cursor", "color"):
        p.add_argument("--" + name, type=int, nargs=2)
    a = p.parse_args()
    if a.list_ports:
        print(*ports(), sep="\n")
        return
    if not a.port:
        p.error("--port required")
    link = Link(a.port, a.baud)
    try:
        link.call(1)
        if a.size:
            from vga_image import configure

            configure(link, "mono1", tuple(map(int, a.size.split("x"))))
        if a.scale:
            link.call(25, bytes([a.scale]))
        if a.color:
            link.call(11, bytes(a.color))
        if a.clear:
            link.call(8)
        if a.cursor:
            link.call(10, bytes(a.cursor))
        if a.text is not None:
            send(link, a.text.encode())
        if a.file:
            with open(a.file, "rb") as f:
                while chunk := f.read(4096):
                    send(link, chunk)
        if a.interactive:
            old = termios.tcgetattr(0)
            try:
                tty.setcbreak(0)
                while chunk := os.read(0, 128):
                    if chunk == b"\x04":
                        break
                    send(link, chunk)
            finally:
                termios.tcsetattr(0, termios.TCSADRAIN, old)
        elif not any(
            (
                a.size,
                a.scale,
                a.status,
                a.file,
                a.clear,
                a.cursor,
                a.color,
                a.text is not None,
            )
        ):
            while chunk := sys.stdin.buffer.read1(256):
                send(link, chunk)
        if a.status:
            print(link.call(3).decode(), "retries", link.retries)
    finally:
        link.close()


if __name__ == "__main__":
    main()
