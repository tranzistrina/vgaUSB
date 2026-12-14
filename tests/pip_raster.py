"""Offline checks for PiP 4:3 placement and spatial Bayer at all three rasters."""
import random
from capture.pip_stream import mono_raster, raster_hash

def reference(data, size, bayer, raster):
    w, h = size
    stride = raster // 8
    out = bytearray(stride*h)
    left = (stride*8-w)//2
    for y in range(h):
        for x in range(w):
            rank, k = 0, 1
            while k < bayer:
                rank = 4*rank + 2*bool((x^y)&k) + bool(y&k)
                k *= 2
            t = (2*rank+1)*255//(2*bayer*bayer) if bayer else 127
            if data[y*w+x] > t:
                pos = x+left
                out[y*stride+pos//8] |= 128>>(pos%8)
    return bytes(out)

for w,h,raster in ((192,144,256),(384,288,512),(480,288,640),(384,576,512)):
    stride = raster//8
    side = (stride-w//8)//2
    black = bytes(stride*h)
    white = (bytes(side) + bytes([255])*(w//8) + bytes(side))*h
    data = random.Random(8266).randbytes(w*h)
    for n in (0,2,4,8):
        assert mono_raster(bytes(w*h),n,(w,h),raster) == black
        assert mono_raster(bytes([255])*(w*h),n,(w,h),raster) == white
        assert mono_raster(data,n,(w,h),raster) == reference(data,(w,h),n,raster)
        gray = mono_raster(bytes([128])*(w*h),n,(w,h),raster)
        assert sum(v.bit_count() for v in gray) == (w*h if n==0 else w*h//2)
    assert raster_hash(black) == f"{2166136261 * pow(16777619, len(black), 2**32) % 2**32:08x}"
print("PiP 256x144 / 512x288 / 640x288 / 512x576: random reference, sidebars and half-tone OK")
