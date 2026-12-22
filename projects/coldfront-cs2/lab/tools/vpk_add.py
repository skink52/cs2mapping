"""vpk_add.py: bytes of a one-file VPK v2 with extra files added (as a Workshop package carries them). AI-generated (Claude)."""
import hashlib, struct, zlib


def tree(b):
    sig, ver, tl, dl, am, om, sg = struct.unpack_from('<7I', b); assert sig == 0x55aa1234 and ver == 2, 'not a VPK v2'
    p, out = 28, []
    def s():
        nonlocal p
        e = b.index(b'\0', p); r = b[p:e].decode('utf8'); p = e + 1; return r
    while (ext := s()):
        while (path := s()):
            while (name := s()):
                crc, pre, arc, off, ln, term = struct.unpack_from('<IHHIIH', b, p); p += 18; d = b[p:p + pre]; p += pre; assert arc == 0x7fff and term == 0xffff, 'split archive'
                o = 28 + tl + off; out.append(((ext, path, name), d + b[o:o + ln]))
    assert p == 28 + tl; return out


def add(src, extra):
    F = dict(tree(open(src, 'rb').read()))
    for full, data in extra.items():
        path, f = full.rsplit('/', 1); name, ext = f.rsplit('.', 1); k = (ext, path, name); assert k not in F, full + ' is in it already'; F[k] = data
    t, body, le, lp = bytearray(), bytearray(), None, None; z = lambda s: s.encode('utf8') + b'\0'
    for (ext, path, name), d in sorted(F.items()):
        if ext != le:
            if le is not None: t += b'\0\0'
            t += z(ext); le, lp = ext, None
        if path != lp:
            if lp is not None: t += b'\0'
            t += z(path); lp = path
        t += z(name) + struct.pack('<IHHIIH', zlib.crc32(d), 0, 0x7fff, len(body), len(d), 0xffff); body += d
    t += b'\0\0\0'; h = struct.pack('<7I', 0x55aa1234, 2, len(t), len(body), 0, 48, 0); m = lambda x: hashlib.md5(x).digest()
    a = m(bytes(t)) + m(b''); out = h + bytes(t) + bytes(body) + a; return out + m(out)
