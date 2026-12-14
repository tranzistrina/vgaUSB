import random,struct,sys,time
from delta import compressed, send_compressed, send_native, Plan
from vga_image import configure
from protocol import Link
from capture.pip_stream import raster_hash

def decode(buf,p):
    offset=struct.unpack_from("<H",p)[0]
    i=2
    while i<len(p):
        op=p[i]; i+=1
        n=(op&63)+1; kind=op>>6
        assert offset+n<=len(buf)
        if kind==1:
            assert i+n<=len(p)
            buf[offset:offset+n]=p[i:i+n];i+=n
        elif kind==2:
            assert i<len(p)
            buf[offset:offset+n]=bytes([p[i]])*n;i+=1
        else: assert kind==0
        offset+=n

rng=random.Random(8266)
frames=[]
for i in range(40):
    old=frames[-1] if frames else bytes(18432)
    b=bytearray(old)
    if i%10==0:b[:]=rng.randbytes(len(b))
    elif i%10==5:b[:]=bytes(len(b))
    else:
        for j in range(100): b[rng.randrange(len(b))]=rng.randrange(256)
    frames.append(bytes(b))
    for base in (None,old):
        check=bytearray(old)
        for p in compressed(b,base):
            assert 2<len(p)<=1024
            decode(check,p); decode(check,p)
        assert check==b
print("80 compressed key/delta cases + idempotence OK",flush=True)
if len(sys.argv)>1:
    l=Link(sys.argv[1],2000000)
    try:
        assert b"delta27" in l.call(1)
        for fn in (send_native,send_compressed):
            configure(l,"mono1",(512,288))
            old=None; tx=l.sent; r=l.retries;t=time.monotonic()
            for b in frames:
                fn(l,b,(512,288),old)
                assert l.call(20).decode()==raster_hash(b)
                old=b
            elapsed=time.monotonic()-t
            print(fn.__name__,len(frames),"wire",l.sent-tx,"sec",round(elapsed,3),"fps",round(len(frames)/elapsed,2),"retries",l.retries-r,flush=True)
        configure(l,"mono1",(512,288));l.call(18)
        try:
            l.call(27,b"\x00\x00\x80\xff\xc0")
            raise AssertionError("invalid accepted")
        except ValueError:pass
        l.call(19)
        assert l.call(20).decode()==raster_hash(bytes(18432))
        print("malformed patch atomic rejection OK",l.call(3),l.call(24),flush=True)
    finally:l.close()
