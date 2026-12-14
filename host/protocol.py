import sys, termios
import binascii
import struct
import time
import secrets
import serial
import serial.tools.list_ports
import glob


def packet(cmd, seq, data=b""):
    if len(data) > 1024:
        raise ValueError("payload > 1024")
    raw = struct.pack("<BBHH", 1, cmd, seq, len(data)) + data
    raw += struct.pack("<H", binascii.crc_hqx(raw, 65535))
    return b"~" + raw.replace(b"}", b"}]").replace(b"~", b"}^") + b"~"


def unpack(frame):
    raw = frame.replace(b"}^", b"~").replace(b"}]", b"}")
    if len(raw) < 8:
        return
    ver, cmd, seq, n = struct.unpack_from("<BBHH", raw)
    if (
        ver == 1
        and n <= 1024
        and len(raw) == n + 8
        and binascii.crc_hqx(raw[:-2], 65535) == int.from_bytes(raw[-2:], "little")
    ):
        return cmd, seq, raw[6:-2]


def ports():
    return sorted(
        {p.device for p in serial.tools.list_ports.comports()}
        | set(glob.glob("/dev/serial/by-id/*"))
    )


class Link:
    def __init__(self, port, baud=115200):
        self.active_rate = baud
        self.seq = secrets.randbelow(65536)
        self.retries = self.bad = self.sent = 0
        self.s = serial.Serial(
            None, 115200, timeout=0.6, write_timeout=1, exclusive=True
        )
        self.s.port = port
        self.s.dtr = self.s.rts = sys.platform == "darwin"
        self.s.open()
        attrs = termios.tcgetattr(self.s)
        attrs[2] &= ~termios.HUPCL
        termios.tcsetattr(self.s, termios.TCSANOW, attrs)
        self.s.reset_input_buffer()
        if baud != 115200:
            try:
                self.speed(baud)
            except TimeoutError:
                # A previous sender may have exited at the requested rate.
                self.s.baudrate = baud
                self.call(1)

    def close(self):
        if self.s.is_open:
            try:
                if self.s.baudrate != 115200:
                    try:
                        self.speed(115200)
                    except TimeoutError:
                        self.s.baudrate = 115200
                        try:
                            self.call(1)
                        except TimeoutError:
                            self.s.baudrate = self.active_rate
                            self.speed(115200)
            finally:
                self.s.close()

    def call(self, cmd, data=b""):
        self.seq = (self.seq + 1) & 65535
        wire = packet(cmd, self.seq, data)
        for attempt in range(4):
            self.retries += bool(attempt)
            self.s.write(wire)
            self.sent += len(wire)
            end = time.monotonic() + 0.85
            while time.monotonic() < end:
                buf = self.s.read_until(b"~", 2080)
                if not buf:
                    break
                if buf == b"~":
                    continue
                reply = unpack(buf[:-1])
                if not reply or reply[1] != self.seq:
                    self.bad += 1
                    continue
                if reply[0] == 128:
                    return reply[2]
                if reply[2] == b"CRC":
                    break
                raise ValueError(reply[2])
        raise TimeoutError((cmd, self.seq))

    def speed(self, baud):
        self.call(7, struct.pack("<I", baud))
        time.sleep(0.04)
        self.s.baudrate = baud
        self.call(5)
