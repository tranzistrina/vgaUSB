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

# Command 27: run-length stream with skips and byte replacements.
import re
_REPEAT = re.compile(rb"(.)\1{2,}", re.DOTALL)
_ZERO = re.compile(rb"\x00{3,}")


def compressed(data, previous=None):
    if not data or len(data)>65536 or (previous is not None and len(previous)!=len(data)):
        raise ValueError("invalid native raster")
    def literal_and_runs(a,b):
        at=a
        for match in _REPEAT.finditer(data,a,b):
            start,end=match.span()
            for i in range(at,start,64):
                n=min(64,start-i)
                yield i, n, bytes([0x40+n-1])+data[i:i+n]
            for i in range(start,end,64):
                n=min(64,end-i)
                yield i,n,bytes([0x80+n-1,data[i]])
            at=end
        for i in range(at,b,64):
            n=min(64,b-i)
            yield i,n,bytes([0x40+n-1])+data[i:i+n]
    def ops():
        if previous is None:
            yield from literal_and_runs(0,len(data))
            return
        diff=(int.from_bytes(data,"little")^int.from_bytes(previous,"little")).to_bytes(len(data),"little")
        at=0
        for match in _ZERO.finditer(diff):
            a,b=match.span()
            yield from literal_and_runs(at,a)
            # Omit long untouched spans by starting a new packet if useful.
            for i in range(a,b,64):
                n=min(64,b-i)
                yield i,n,bytes([n-1])
            at=b
        yield from literal_and_runs(at,len(data))
    payload=bytearray()
    for offset,count,op in ops():
        # A long skip at a packet boundary is free (next offset is explicit).
        if not payload and op[0]<64:
            continue
        if not payload or len(payload)+len(op)>1024:
            if payload: yield bytes(payload)
            payload=bytearray()
            if op[0]<64: continue
            payload.extend(struct.pack("<H",offset))
        payload.extend(op)
    if len(payload)>2: yield bytes(payload)


def send_compressed(link,data,size,previous=None):
    if previous is not None and data==previous:
        return "unchanged"
    link.call(18)
    for payload in compressed(data,previous):
        link.call(27,payload)
    link.call(19)
    return "compressed"
