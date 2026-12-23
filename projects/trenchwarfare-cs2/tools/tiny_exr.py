"""Reads the RGB of an OpenEXR picture (scan lines, uncompressed / ZIPS / ZIP, half or float), box-shrunk while reading so a 4096 px sky needs little memory. AI-generated (Claude) for skink52."""
import struct,zlib
import numpy as np
def read(p, w=None):
    """RGB float32; w: box-shrunk to that width while reading (small memory)"""
    f=open(p,'rb'); assert f.read(4)==b'v/1\x01'; f.read(4); H={}
    def z():
        s=b''
        while (c:=f.read(1))!=b'\0': s+=c
        return s
    while (n:=z()): t=z(); k=struct.unpack('<i',f.read(4))[0]; H[n]=f.read(k)
    ch=[]; b=H[b'channels']; i=0
    while b[i]: j=b.index(0,i); ch.append((b[i:j].decode(),struct.unpack_from('<i',b,j+1)[0])); i=j+17
    c=H[b'compression'][0]; x0,y0,x1,y1=struct.unpack('<4i',H[b'dataWindow']); W,Ht=x1-x0+1,y1-y0+1; nl={0:1,2:1,3:16}[c]; nb=(Ht+nl-1)//nl; off=np.frombuffer(f.read(8*nb),'<u8'); sz={1:2,2:4}; row=sum(sz[t] for _,t in ch)*W
    q=W//w if w else 1; ow=W//q; oh=Ht//q; out=np.zeros((oh,ow,3),np.float64)
    for o in off:
        f.seek(int(o)); y,k=struct.unpack('<ii',f.read(8)); d=f.read(k); n=min(nl,Ht-(y-y0))
        if c and k<row*n:
            a=np.frombuffer(zlib.decompress(d),np.uint8); a=(np.cumsum(a.astype(np.int64)-128)+128).astype(np.uint8); m=(len(a)+1)//2; r=np.empty(len(a),np.uint8); r[0::2]=a[:m]; r[1::2]=a[m:]; d=r.tobytes()
        for l in range(n):
            s=l*row; yy=(y-y0+l)//q
            for nm,t in ch:
                v=np.frombuffer(d,'<f2' if t==1 else '<f4',W,s); s+=sz[t]*W
                if nm in 'RGB' and yy<oh: out[yy,:,'RGB'.index(nm)]+=v[:ow*q].astype(np.float64).reshape(ow,q).mean(1)/q
    return out.astype(np.float32)
