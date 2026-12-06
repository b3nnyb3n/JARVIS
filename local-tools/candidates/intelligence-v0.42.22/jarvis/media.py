"""Explicit local PNG selection, bounded preview, no capture or provider egress."""
from dataclasses import dataclass
import hashlib
import os
import struct
import zlib
from .knowledge import safe_file, stamp
from .state import require

@dataclass(frozen=True)
class ImagePreview:
    path:str
    sha256:str
    width:int
    height:int
    data:bytes
    identity:tuple=()

def read_image(path):
    p,s=safe_file(path,extensions={'.png'},max_bytes=1024*1024)
    with p.open('rb') as f:
        before=os.fstat(f.fileno());require(stamp(before)==stamp(s),'image changed before read')
        raw=f.read(1024*1024+1);after=os.fstat(f.fileno())
    require(len(raw)==s.st_size and stamp(before)==stamp(after)==stamp(p.stat()),'image changed during read')
    require(len(raw)>=33 and raw[:8]==b'\x89PNG\r\n\x1a\n' and raw[8:16]==b'\x00\x00\x00\rIHDR','unsupported PNG')
    require(zlib.crc32(raw[12:29])==struct.unpack('>I',raw[29:33])[0],'invalid image header CRC')
    width,height=struct.unpack('>II',raw[16:24]);require(0<width<=1024 and 0<height<=1024,'preview dimensions exceed 1024 x 1024')
    require(raw[24] in (1,2,4,8,16) and raw[25] in (0,2,3,4,6) and raw[26:28]==b'\0\0' and raw[28] in (0,1),'unsupported PNG header')
    # Validate the bounded container before the UI decoder sees it.
    offset=8;seen=[]
    while offset<len(raw):
        require(offset+12<=len(raw),'truncated PNG chunk')
        size=struct.unpack('>I',raw[offset:offset+4])[0];kind=raw[offset+4:offset+8];end=offset+12+size
        require(end<=len(raw),'truncated PNG payload')
        require(zlib.crc32(raw[offset+4:end-4])==struct.unpack('>I',raw[end-4:end])[0],'invalid PNG chunk CRC')
        require(kind!=b'IHDR' or not seen,'duplicate PNG header')
        require(kind!=b'IEND' or (size==0 and end==len(raw)),'invalid PNG end')
        seen.append(kind);offset=end
    require(seen and seen[-1]==b'IEND' and b'IDAT' in seen,'incomplete PNG')
    return ImagePreview(str(p),hashlib.sha256(raw).hexdigest(),width,height,raw,stamp(after))
