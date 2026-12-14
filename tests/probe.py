import serial, time, sys

s = serial.Serial(None, 115200, timeout=0.5, exclusive=True)
s.port = sys.argv[1]
s.dtr = s.rts = False
s.open()
end = time.monotonic() + 7
while time.monotonic() < end:
    line = s.readline()
    if line:
        print(repr(line[:150]))
