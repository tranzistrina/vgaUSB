"""Lossless native MONO1 byte patches. Base is the last acknowledged frame."""
import struct
from protocol import packet
from vga_image import frame

def patches(data, previous, merge_gap=3):
    if len(data)!=len(previous) or len(data)>65536:
        raise ValueError("invalid native raster")
    payload=bytearray()
    start=last=None
    def records():
        nonlocal start,last
        for i,(new,old) in enumerate(zip(data,previous)):
            if new==old:
                continue
            if start is not None and (i-last>merge_gap+1 or i-start>=255):
                yield struct.pack("<HB",start,last-start+1)+data[start:last+1]
                start=None
            if start is None:
                start=i
            last=i
        if start is not None:
            yield struct.pack("<HB",start,last-start+1)+data[start:last+1]
    for record in records():
        if len(payload)+len(record)>1024:
            yield bytes(payload)
            payload.clear()
        payload.extend(record)
    if payload:
        yield bytes(payload)

class Plan:
    def __init__(self):
        self.calls=[]
    def call(self, cmd, payload=b""):
        self.calls.append((cmd,payload))
    def cost(self):
        # Wire size including escaping, plus an approximate ACK cost.
        return sum(len(packet(c,0,d))+10 for c,d in self.calls)

def send_native(link, data, size, previous=None, adaptive=True):
    """Choose exact byte patches or existing RLE/rectangle plan, commit atomically."""
    if previous is not None and data==previous:
        return "unchanged"
    regular=Plan()
    frame(regular,data,size,previous)
    chosen=regular
    kind="rect"
    if adaptive and previous is not None:
        delta=Plan()
        delta.call(18)
        for payload in patches(data,previous):
            delta.call(26,payload)
        delta.call(19)
        if delta.cost()<regular.cost():
            chosen=delta
            kind="patch"
    for cmd,payload in chosen.calls:
        link.call(cmd,payload)
    return kind
