from protocol import Link, packet
from vga_terminal import send
import sys, time

port = sys.argv[1]
link = Link(port)
print(link.call(1), link.call(3))
link.call(8)
for n in [1, 39, 40, 41, 256, 4096]:
    send(link, b"A" * n)
    print(n, link.call(3))
link.call(8)
send(link, b"abc\bX\rY\n")
assert b"xy=0,1" in link.call(3)
link.call(10, bytes([2, 4]))
link.call(11, bytes([2, 1]))
send(link, "Привет, Ёж!".encode())
assert b"xy=13,4" in link.call(3)
bad = bytearray(packet(9, 42, b"Z"))
bad[7] ^= 1
link.s.write(bad)
assert b"xy=13,4" in link.call(3)
link.s.write(packet(9, 43, b"A") * 2)
time.sleep(0.1)
assert b"xy=14,4" in link.call(3)
print(link.call(3), link.retries)
link.s.close()
time.sleep(0.4)
print("reopen", Link(port).call(3))
