"""Interlaced RAM and transport tests, followed by optical test pattern."""
import random,sys,time
from PIL import Image,ImageDraw
from protocol import Link
from vga_image import configure
from delta import send_compressed
from capture.pip_stream import raster_hash
from pathlib import Path

def stats(link):
    return link.call(3).decode(),link.call(24).decode()

def pattern():
    im=Image.new("1",(512,576))
    d=ImageDraw.Draw(im)
    d.rectangle((24,24,487,551),outline=1,width=2)
    d.text((40,42),"512 x 576 INTERLACED / 50 FIELDS",fill=1)
    d.text((40,62),"Even / odd rows - single SPI burst",fill=1)
    for k in range(1,5):
        x=40+(k-1)*110
        for y in range(110,270):
            if (y//k)%2==0:d.line((x,y,x+94,y),fill=1)
        for i in range(0,95,k*2):
            d.rectangle((x+i,310,min(x+i+k-1,x+94),465),fill=1)
        d.text((x,275),f"{k}px",fill=1)
    d.line((40,500,471,500),fill=1,width=2)
    d.text((40,516),"Compare horizontal and vertical line detail",fill=1)
    return im

l=Link(sys.argv[1],2000000)
try:
    assert b"512x576i" in l.call(1)
    rng=random.Random(8266)
    for size in ((512,288),(512,576),(512,288),(512,576)):
        configure(l,"mono1",size)
        prev=None
        for i in range(3):
            data=bytearray(prev or rng.randbytes(size[0]*size[1]//8))
            for _ in range(256):data[rng.randrange(len(data))]=rng.randrange(256)
            data=bytes(data)
            send_compressed(l,data,size,prev)
            assert l.call(20).decode()==raster_hash(data)
            prev=data
        print(size,stats(l),flush=True)
    data=pattern().tobytes()
    send_compressed(l,data,(512,576),prev)
    assert l.call(20).decode()==raster_hash(data)
    before=stats(l)
    time.sleep(3)
    print("static 3s",before,stats(l),"retries",l.retries,flush=True)
finally:l.close()
