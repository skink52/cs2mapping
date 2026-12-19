"""Index a Source 2 VPK directory: path -> (archive index, offset, length, preload bytes).

read_dir(dir_vpk) -> {path: (archive, offset, length, preload, dir-file data offset or None)}
iter_vpk(dir_vpk, ext, limit=None) -> yields (path, bytes) for every file ending in .<ext> (e.g. 'vmat_c'), reading pak01_NNN.vpk next to the dir file
"""
import struct, sys, pickle
def read_dir(path):
    with open(path, 'rb') as f: d = f.read()
    sig, ver, tree = struct.unpack_from('<III', d, 0)
    hdr = 28 if ver == 2 else 12
    p = hdr; end = hdr + tree; out = {}
    def cstr():
        nonlocal p
        q = d.index(b'\0', p); s = d[p:q].decode('utf-8', 'replace'); p = q + 1; return s
    while True:
        ext = cstr()
        if not ext: break
        while True:
            folder = cstr()
            if not folder: break
            while True:
                name = cstr()
                if not name: break
                crc, pre, arc, off, ln, term = struct.unpack_from('<IHHIIH', d, p); p += 18
                preload = d[p:p + pre]; p += pre
                full = (folder + '/' if folder.strip() else '') + name + '.' + ext
                out[full] = (arc, off, ln, preload, hdr + tree if arc == 0x7fff else None)
    return out
def iter_vpk(path, ext, limit=None):
    """(path, file bytes) for each file whose extension is `ext`, in path order; `limit` stops after that many"""
    import os
    idx = read_dir(path)
    base = path[:-len('_dir.vpk')] if path.endswith('_dir.vpk') else os.path.splitext(path)[0]
    ext = ext.lstrip('.')
    n = 0
    for name in sorted(k for k in idx if k.endswith('.' + ext)):
        if limit is not None and n >= limit:
            return
        arc, off, ln, pre, dir_off = idx[name]
        if ln == 0:
            data = pre
        else:
            src, start = (path, dir_off + off) if arc == 0x7fff else ('%s_%03d.vpk' % (base, arc), off)
            with open(src, 'rb') as f:
                f.seek(start); data = pre + f.read(ln)
        n += 1
        yield name, data
if __name__ == '__main__':
    idx = read_dir(sys.argv[1]); pickle.dump(idx, open(sys.argv[2], 'wb')); print(len(idx))
