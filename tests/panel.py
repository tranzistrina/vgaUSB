"""Offline route/security and uncompressed MONO1 transport checks."""
import random
import struct
import sys
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"host/panel"),str(ROOT/"host")]
from app import app,TOKEN,DEFAULTS,controller
from vga_image import frame

c=app.test_client()
headers={"X-RCA-Token":TOKEN}
assert c.get("/").status_code==200
assert c.get("/api/health").json["service"]=="rca-control"
assert c.post("/api/start",json=DEFAULTS).status_code==403
assert c.post("/api/start",json=DEFAULTS,headers=dict(headers,Origin="https://example.com")).status_code==403
assert c.post("/api/start",json=dict(DEFAULTS,baud=123),headers=headers).status_code==400
with patch.object(controller,"schedule",return_value=True) as schedule:
    assert c.post("/api/start",json=DEFAULTS,headers=headers).status_code==202
    schedule.assert_called_once_with("start",DEFAULTS)
    assert c.post("/api/pause",json={},headers=headers).status_code==202
    assert c.post("/api/stop",json={},headers=headers).status_code==202
print("Panel routes, auth, settings validation OK")

class Sink:
    def __init__(self,w,h):self.buf=bytearray(w*h//8);self.stride=w//8
    def call(self,cmd,p=b""):
        if cmd in (18,19):return
        assert cmd==17
        x,y,w,h,enc=struct.unpack_from("<HHHHB",p)
        assert enc==0 and len(p)==9+w*h//8 and len(p)<=1024
        for j in range(h):
            start=(y+j)*self.stride+x//8
            self.buf[start:start+w//8]=p[9+j*w//8:9+(j+1)*w//8]

rng=random.Random(8266)
for size in ((256,144),(512,288),(512,576)):
    w,h=size
    sink=Sink(w,h);prev=None
    for i in range(10):
        data=bytearray(prev or rng.randbytes(w*h//8))
        for _ in range(200):data[rng.randrange(len(data))]=rng.randrange(256)
        frame(sink,data,size,prev,raw=True)
        assert sink.buf==data
        prev=bytes(data)
    frame(sink,bytes(len(data)),size,raw=True)
    assert not any(sink.buf)
print("RAW changed rectangles + whole frame; 3 rasters, no RLE flag OK")
