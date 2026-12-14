"""Measure identical deterministic 640x288 frame changes over real UART."""
import sys,time,random
from protocol import Link
from vga_image import configure,frame
from delta import send_native
from capture.pip_stream import raster_hash
size=(640,288)
w,h=size
rng=random.Random(8266)
data=rng.randbytes(w*h//8)
frames=[data]
for i in range(1,31):
    b=bytearray(data)
    for _ in range(50):
        b[rng.randrange(len(b))]=rng.randrange(256)
    data=bytes(b)
    frames.append(data)

l=Link(sys.argv[1],2000000)
try:
    assert b"delta26" in l.call(1)
    for adaptive in (False,True):
        configure(l,"mono1",size)
        prev=None
        tx=l.sent; retries=l.retries
        t=time.monotonic()
        for data in frames:
            if adaptive: send_native(l,data,size,prev)
            else: frame(l,data,size,prev)
            prev=data
        elapsed=time.monotonic()-t
        assert l.call(20).decode()==raster_hash(data)
        print("adaptive",adaptive,"frames",len(frames),"wire",l.sent-tx,
              "sec",round(elapsed,3),"fps",round(len(frames)/elapsed,2),
              "retries",l.retries-retries,"hash",raster_hash(data),flush=True)
        print(l.call(3),l.call(24),flush=True)
finally: l.close()
