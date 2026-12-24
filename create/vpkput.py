"""Puts files into a single-file .vpk (a compiled CS2 map) or takes them out (AI-generated code).

    python vpkput.py <in.vpk> <out.vpk> [--add <path in the vpk>=<file on disk>] ... [--from <other.vpk>:<path>=<path in the vpk>] ... [--remove <path>] ...

Made to give a lit map the bot nav of a second build: the nav step takes long on one processor core, the light needs the graphics card, so both
can run side by side (rcompile.py with the "nav" preset in a scratch addon) and meet here: --from scratch.vpk:maps/scratch.nav=maps/mg_x.nav .
Both builds must come from the same .vmap. Reads VPK version 1 and 2, writes version 2 with all checksums; <in> and <out> may not be the same
file. Every file is compared after writing. Only .vpk files without separate archives (all data behind the directory).
"""
import argparse, hashlib, os, struct, sys, zlib

SIG = 0x55AA1234


def read(path):
    """{path in the vpk: bytes}, in the file's own order"""
    b = open(path, 'rb').read(); sig, ver, tree = struct.unpack_from('<III', b, 0)
    if sig != SIG or ver not in (1, 2): raise ValueError('%s: not a VPK of version 1 or 2' % path)
    p = 12 if ver == 1 else 28; base = p + tree; out = {}

    def text():
        nonlocal p
        e = b.index(b'\0', p); s = b[p:e].decode('utf-8'); p = e + 1; return s
    while True:
        ext = text()
        if not ext: break
        while True:
            folder = text()
            if not folder: break
            while True:
                name = text()
                if not name: break
                crc, pre, arch, off, n, end = struct.unpack_from('<IHHIIH', b, p); p += 18
                if end != 0xFFFF: raise ValueError('%s: directory damaged at %s' % (path, name))
                data = b[p:p + pre]; p += pre
                if n and arch != 0x7FFF: raise ValueError('%s: %s lies in a separate archive' % (path, name))
                data += b[base + off:base + off + n]
                if zlib.crc32(data) & 0xFFFFFFFF != crc: raise ValueError('%s: checksum of %s is wrong' % (path, name))
                out[('' if folder == ' ' else folder + '/') + name + ('' if ext == ' ' else '.' + ext)] = data
    return out


def write(path, files):
    T = {}
    for k in files:
        folder, name = k.rsplit('/', 1) if '/' in k else (' ', k); name, ext = name.rsplit('.', 1) if '.' in name else (name, ' ')
        T.setdefault(ext, {}).setdefault(folder, []).append((name, k))
    tree, data, off = bytearray(), [], 0
    for ext, F in T.items():
        tree += ext.encode() + b'\0'
        for folder, N in F.items():
            tree += folder.encode() + b'\0'
            for name, k in N:
                d = files[k]; tree += name.encode() + b'\0' + struct.pack('<IHHIIH', zlib.crc32(d) & 0xFFFFFFFF, 0, 0x7FFF, off, len(d), 0xFFFF); data.append(d); off += len(d)
            tree += b'\0'
        tree += b'\0'
    tree += b'\0'; tree = bytes(tree); head = struct.pack('<IIIIIII', SIG, 2, len(tree), off, 0, 48, 0); whole = hashlib.md5(); tmp = path + '.part'
    with open(tmp, 'wb') as f:
        def put(x): f.write(x); whole.update(x)
        put(head); put(tree)
        for d in data: put(d)
        put(hashlib.md5(tree).digest()); put(hashlib.md5(b'').digest()); f.write(whole.digest())
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src'); ap.add_argument('out'); ap.add_argument('--add', action='append', default=[]); ap.add_argument('--from', dest='other', action='append', default=[]); ap.add_argument('--remove', action='append', default=[])
    a = ap.parse_args()
    if os.path.abspath(a.src) == os.path.abspath(a.out): ap.error('write to a new file, then replace the old one yourself')
    F = read(a.src); n = len(F)
    for q in a.add: k, f = q.split('=', 1); F[k] = open(f, 'rb').read()
    for q in a.other:
        left, k = q.rsplit('=', 1); v, inner = left.rsplit(':', 1); O = read(v)
        if inner not in O: sys.exit('%s has no %s' % (v, inner))
        F[k] = O[inner]
    for k in a.remove:
        if F.pop(k, None) is None: sys.exit('nothing to remove: ' + k)
    write(a.out, F); B = read(a.out)
    if B != F: sys.exit('the written file differs: do not use it')
    print('%s: %d files (before %d), %.1f MB, read back and equal' % (a.out, len(B), n, os.path.getsize(a.out) / 2 ** 20)); return 0


if __name__ == '__main__': sys.exit(main())
