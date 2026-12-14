"""Reproducible sparse/complex changes, offline and optional board verification."""
import random, struct, sys, time
from delta import Plan, patches, send_native
from vga_image import configure, frame
from protocol import Link
from capture.pip_stream import raster_hash

class Sink:
    def __init__(self,size):
        self.size=size
        self.visible=bytes(size[0]*size[1]//8)
        self.draw=None
    def call(self,c,p=b""):
        if c==18: self.draw=bytearray(self.visible)
        elif c==19: self.visible=bytes(self.draw)
        elif c==26:
            assert self.draw is not None
            i=0
            while i<len(p):
                off,n=struct.unpack_from("<HB",p,i)
                assert n and i+3+n<=len(p) and off+n<=len(self.draw)
                self.draw[off:off+n]=p[i+3:i+3+n]; i+=3+n
        elif c==17:
            x,y,w,h,enc=struct.unpack_from("<HHHHB",p)
            raw=p[9:]
            if enc: raw=b"".join(bytes([v])*n for n,v in zip(raw[::2],raw[1::2]))
            stride=self.size[0]//8
            for j in range(h):
                off=(y+j)*stride+x//8
                self.draw[off:off+w//8]=raw[j*w//8:(j+1)*w//8]
        else: raise AssertionError(c)

def sequence(size):
    w,h=size
    rng=random.Random(8266)
    data=rng.randbytes(w*h//8)
    yield data
    for i in range(1,21):
        a=bytearray(data)
        if i%7==0: a[:]=rng.randbytes(len(a))
        elif i%5==0: a[:]=bytes(len(a))
        else:
            for _ in range(50):
                a[rng.randrange(len(a))]=rng.randrange(256)
        data=bytes(a)
        yield data

def run(size,link=None):
    prev=None; costs=[0,0]; kinds={}
    sink=Sink(size)
    if link: configure(link,"mono1",size)
    for data in sequence(size):
        old=Plan(); frame(old,data,size,prev)
        new=Plan(); kind=send_native(new,data,size,prev)
        kinds[kind]=kinds.get(kind,0)+1
        costs[0]+=old.cost(); costs[1]+=new.cost()
        for c,p in new.calls:
            sink.call(c,p)
            if link: link.call(c,p)
        assert sink.visible==data
        if link:
            assert link.call(20).decode()==raster_hash(data)
        prev=data
    print(size,"rect wire estimate",costs[0],"adaptive",costs[1],"kinds",kinds,flush=True)
    if link: print(link.call(3),link.call(24),"retries",link.retries,flush=True)

for size in ((256,144),(512,288),(640,288)): run(size)
if len(sys.argv)>1:
    l=Link(sys.argv[1],2000000)
    try:
        assert b"delta26" in l.call(1)
        for size in ((256,144),(512,288),(640,288)): run(size,l)
        # Invalid record after a valid record must not mutate draw page.
        configure(l,"mono1",(640,288))
        l.call(18)
        try:
            l.call(26,b"\x00\x00\x01\xff\x00\x00\x00")
            raise AssertionError("invalid accepted")
        except ValueError: pass
        l.call(19)
        assert l.call(20).decode()==raster_hash(bytes(640*288//8))
        print("Atomic malformed-patch rejection OK")
    finally: l.close()
