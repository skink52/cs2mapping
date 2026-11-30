"""Write a Source 1 v48 model (.mdl .vvd .dx90.vtx) by giving an existing compiled MDL a new mesh; no studiomdl.

gmodhands.py uses it for GMod's first-person hands: the reference (a c_arms_citizen recompile) keeps its bones, procedural bones,
hit boxes and idle sequence byte for byte; name, checksum, texture list, skin table and body part are appended and repointed.
VVD/VTX layouts are those GMod's studiomdl wrote for togmod.py's player models (one LOD, one hardware-skinned strip group
of one triangle list per material, at most 53 bones a strip).
"""
import glob, os, re, struct, zlib
import numpy as np

MAX_VERTS = 65535


def tangents(P, N, UV, tris):
    T = np.zeros_like(P); B = np.zeros_like(P)
    a, b, c = tris.T
    e1, e2 = P[b] - P[a], P[c] - P[a]; d1, d2 = UV[b] - UV[a], UV[c] - UV[a]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    s = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det[:, None]; t = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det[:, None]
    s /= np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-12); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    for k in (a, b, c):
        np.add.at(T, k, s); np.add.at(B, k, t)
    T -= N * (T * N).sum(1, keepdims=True); ln = np.linalg.norm(T, axis=1)
    alt = np.cross(N, [0.577, 0.577, 0.578]); T[ln < 1e-6] = alt[ln < 1e-6]
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    w = np.where((np.cross(N, T) * B).sum(1) < 0, -1.0, 1.0)
    return np.hstack([T, w[:, None]]).astype('<f4')


def write(ref_mdl, out_base, name, cdmaterials, meshes, part='arms', smd='hands.smd'):
    """meshes: [(texture name, P, N, UV, W [[(bone, weight)..3]], tris)] each with its own vertices; tris counter-clockwise seen
    from the front. name: path under models/. Returns the checksum."""
    d = bytearray(open(ref_mdl, 'rb').read())
    if d[:4] != b'IDST' or struct.unpack_from('<i', d, 4)[0] != 48: raise ValueError('%s: not a v48 MDL' % ref_mdl)
    nbones, bonei = struct.unpack_from('<ii', d, 156)
    nv = sum(len(m[1]) for m in meshes)
    if nv > MAX_VERTS: raise ValueError('%d vertices: over the 65535 of one Source model' % nv)
    # ------------------------------------------------ VVD payload
    vt = np.zeros(nv, np.dtype([('w', '<f4', 3), ('b', 'u1', 3), ('nb', 'u1'), ('p', '<f4', 3), ('n', '<f4', 3), ('uv', '<f4', 2)]))
    tg = []; o = 0
    for tex, P, N, UV, W, tris in meshes:
        n = len(P); s = slice(o, o + n)
        vt['p'][s], vt['n'][s], vt['uv'][s] = P, N, UV
        for i, w in enumerate(W):
            for k, (b, x) in enumerate(w[:3]): vt['w'][o + i, k], vt['b'][o + i, k] = x, b
            vt['nb'][o + i] = len(w)
        tg.append(tangents(P, N, UV, tris)); o += n
    body = vt.tobytes() + np.vstack(tg).tobytes()
    chk = zlib.crc32(body + name.encode()) & 0x7fffffff
    vvd = b'IDSV' + struct.pack('<iii', 4, chk, 1) + struct.pack('<8i', *[nv] * 8) + struct.pack('<4i', 0, 64, 64, 64 + 48 * nv) + body
    # ------------------------------------------------ MDL
    struct.pack_into('<i', d, 8, chk)
    full = name.replace('\\', '/')
    d[12:76] = full.encode()[:63].ljust(64, b'\0')
    used = set(int(b) for m in meshes for w in m[4] for b, _ in w)      # bones that carry skin must say so (BONE_USED_BY_VERTEX_LOD0)
    for b in used:
        q = bonei + 216 * b + 160
        struct.pack_into('<i', d, q, struct.unpack_from('<i', d, q)[0] | 0x400)

    def align(k=4):
        while len(d) % k: d.append(0)

    def cstr(s):
        p = len(d); d.extend(s.encode('latin-1') + b'\0')
        return p
    h2, = struct.unpack_from('<i', d, 400)
    if struct.unpack_from('<i', d, h2 + 20)[0]: struct.pack_into('<i', d, h2 + 20, cstr(full) - h2)
    align(); names = [cstr(m[0]) for m in meshes]; pn = cstr(part); cdn = cstr(cdmaterials.replace('/', '\\'))
    align(16); ti = len(d)
    for k in range(len(meshes)): d.extend(struct.pack('<16i', names[k] - (ti + 64 * k), *[0] * 15))
    struct.pack_into('<ii', d, 204, len(meshes), ti)
    cdi = len(d); d.extend(struct.pack('<i', cdn)); struct.pack_into('<ii', d, 212, 1, cdi)
    si = len(d); d.extend(struct.pack('<%dh' % len(meshes), *range(len(meshes)))); align(); struct.pack_into('<iii', d, 220, len(meshes), 1, si)
    align(16); bi = len(d); struct.pack_into('<ii', d, 232, 1, bi)
    d.extend(struct.pack('<iiii', pn - bi, 1, 1, 16))
    mo = len(d)
    d.extend(smd.encode()[:63].ljust(64, b'\0') + struct.pack('<ifii', 0, 0.0, len(meshes), 148) + struct.pack('<3i', nv, 0, 0) +
             struct.pack('<4i', 0, 0, 0, 148 + 116 * len(meshes)) + struct.pack('<2i', 0, 0) + struct.pack('<8i', *[0] * 8))
    assert len(d) - mo == 148, len(d) - mo
    o = 0
    for k, m in enumerate(meshes):
        n = len(m[1]); here = len(d)
        d.extend(struct.pack('<9i', k, mo - here, n, o, 0, 0, 0, 0, k) + struct.pack('<3f', 0, 0, 0) + struct.pack('<i', 0) +
                 struct.pack('<8i', *[n] * 8) + struct.pack('<8i', *[0] * 8))
        assert len(d) - here == 116, len(d) - here
        o += n
    align(4); struct.pack_into('<i', d, 76, len(d))
    # ------------------------------------------------ VTX
    nm = len(meshes)
    x = bytearray(struct.pack('<iiHHiiiiii', 7, 24, 53, 9, 3, chk, 1, 0, 1, 36))
    x += struct.pack('<ii', 1, 8) + struct.pack('<ii', 1, 8) + struct.pack('<iif', nm, 12, 0.0)
    mesh_at = len(x); x += bytes(9 * nm)
    for k, (tex, P, N, UV, W, tris) in enumerate(meshes):
        me = mesh_at + 9 * k; sg = len(x)
        struct.pack_into('<iiB', x, me, 1, sg - me, 0)
        bones = sorted({int(b) for w in W for b, _ in w})
        if len(bones) > 53: raise ValueError('mesh %s uses %d bones: a strip takes 53' % (tex, len(bones)))
        slot = {b: i for i, b in enumerate(bones)}
        idx = tris[:, [0, 2, 1]].astype('<u2').ravel()                 # Source winds triangles clockwise seen from the front
        n = len(P); vo = 25 + 27; io_ = vo + 9 * n; bo = io_ + 2 * len(idx)
        x += struct.pack('<6iB', n, vo, len(idx), io_, 1, 25, 2)       # hardware skinned
        x += struct.pack('<4ihBii', len(idx), 0, n, 0, len(bones), 1, len(bones), bo - 25)     # a triangle list
        for i, w in enumerate(W):
            ids = [slot[int(b)] for b, _ in w] + [0] * (3 - len(w))
            x += struct.pack('<4BH3b', 0, 1, 2, len(w), i, *ids)
        x += idx.tobytes()
        for b in bones: x += struct.pack('<ii', slot[b], b)
    struct.pack_into('<i', x, 24, len(x)); x += struct.pack('<ii', 0, 0)      # empty material replacement list
    os.makedirs(os.path.dirname(out_base), exist_ok=True)
    for ext, data in (('.mdl', bytes(d)), ('.vvd', vvd), ('.dx90.vtx', bytes(x))):
        with open(out_base + ext, 'wb') as f: f.write(data)
    return chk


def write_hands(it, cfg, d):
    """a gmodhands.convert() result -> addons/<slug>/models/weapons/c_arms_<slug>.*, and the lua line"""
    slug = it['slug']; add = os.path.join(cfg['out'], 'addons', slug)
    meshes = []
    for m in d['meshes']:
        u = np.unique(m['tris']); re_ = -np.ones(len(d['P']), int); re_[u] = np.arange(len(u))
        W = [d['weights'][i] for i in u]
        meshes.append((m['tex'].split('/')[-1], d['P'][u], d['N'][u], d['UV'][u], W, re_[m['tris']]))
    cd = it.get('cdmaterials', 'models/gmport/%s/' % slug)
    for m in meshes:
        if not os.path.exists(os.path.join(add, 'materials', cd, m[0] + '.vmt')): raise FileNotFoundError('%s: no material %s' % (slug, m[0]))
    rel = 'weapons/c_arms_%s.mdl' % slug
    write(cfg['hands_ref'], os.path.join(add, 'models', rel[:-4]), rel, cd, meshes, smd='c_arms_%s.smd' % slug)
    n = 0
    for lua in glob.glob(os.path.join(add, 'lua', 'autorun', '*_pm.lua')):
        with open(lua, encoding='utf-8') as f: t = f.read()
        t2, k = re.subn(r'(AddValidHands\("[^"]*",\s*)"[^"]*"', lambda q: q.group(1) + '"models/%s"' % rel, t)
        n += k
        with open(lua, 'w', encoding='utf-8', newline='\n') as f: f.write(t2)
    return 'models/%s: %d vertices, %d materials, lua lines %d' % (rel, sum(len(m[1]) for m in meshes), len(meshes), n)
