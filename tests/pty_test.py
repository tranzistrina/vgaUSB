import os, pty, sys, threading, subprocess
from protocol import packet, unpack
from vga_image import pack, MODES
from PIL import Image


def test():
    for m, n in zip(MODES, [4608, 36864, 18432, 36864]):
        assert len(pack(Image.new("RGB", (256, 144)), m)) == n
    data = bytes(range(256)) * 4
    assert unpack(packet(5, 65535, data)[1:-1]) == (5, 65535, data)
    a, b = pty.openpty()
    got = []

    def device():
        buf = b""
        while True:
            c = os.read(a, 1)
            if c != b"~":
                buf += c
            elif buf:
                cmd, seq, payload = unpack(buf)
                got.append((cmd, payload))
                os.write(a, packet(128, seq))
                buf = b""
                if cmd == 9:
                    return

    t = threading.Thread(target=device, daemon=True)
    t.start()
    subprocess.run(
        [
            sys.executable,
            "host/vga_terminal.py",
            "--port",
            os.ttyname(b),
            "--clear",
            "--text",
            "Ёж~}",
        ],
        check=True,
        timeout=5,
    )
    t.join(1)
    assert got == [(1, b""), (8, b""), (9, "Ёж~}".encode())]
    print("PTY and payload sizes OK")


if __name__ == "__main__":
    test()
