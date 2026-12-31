"""First-person hands (c_arms) as compiled Source 1 v48 models, and a check that reads them back against Valve's own.

    python3 -I srcmdl_write.py --check <c_arms.mdl> [...] [--ref c_arms_citizen.mdl] [--addon <folder with materials/>]

compile_hands()  a gmodhands.convert() result -> SMD, idle, .vrd (the Ulna / Wrist helper bones, read out of the reference's MDL) and QC in
                 src/<slug>/hands/, compiled by Garry's Mod's own studiomdl. Bone names, order, bind pose, helper bones, $ambientboost and the
                 c_arms_animations include are Valve's c_arms_citizen's. This is the way since 31 Dec 2026.
check()          every header field the game reads, .mdl / .vvd / .dx90.vtx / .dx80.vtx, against the format's rules and the reference. It
                 also runs after every compile. It would have caught the strip header with 40 in numBones ("crazy bone weight count 40").
write()          the older writer without studiomdl (a PC with no Garry's Mod): gives an existing compiled MDL a new mesh. One LOD, one
                 hardware-skinned strip group of one triangle list per material, at most 53 bones a strip; no .dx80.vtx.
"""
import argparse, glob, os, re, shutil, struct, subprocess, sys, zlib
import numpy as np

MAX_VERTS = 65535
REF_ROOT = 'F:/CS2Offload/gmod_ref'   # Valve's own files, for the $includemodel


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
        x += struct.pack('<4ihBii', len(idx), 0, n, 0, max(len(w) for w in W), 1, len(bones), bo - 25)     # a triangle list; numBones = most weights on one vertex (1-3), not the bone count: 40 there made the game drop the strip ("crazy bone weight count 40", 31 Dec 2026)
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


# ---------------------------------------------------------------- studiomdl
def euler(R):
    """Source RadianEuler (x, y, z) with R = Rz(z) Ry(y) Rx(x)"""
    y = -np.arcsin(np.clip(R[2, 0], -1, 1))
    if abs(R[2, 0]) < 0.99999: return np.arctan2(R[2, 1], R[2, 2]), y, np.arctan2(R[1, 0], R[0, 0])
    return np.arctan2(-R[1, 2], R[1, 1]), y, 0.0


def quat_euler(q):
    x, y, z, w = q
    return euler(np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                           [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]))


def helpers(a):
    """the quaternion-interpolated helper bones of a srcanim.AnimFile: [(bone, parent, control, [(tolerance rad, trigger q, pos, q)])]"""
    out = []
    for i, (t, o) in enumerate(a.proc):
        if t != 2: continue
        c, n, ti = struct.unpack_from('<3i', a.d, o); tr = []
        for k in range(n):
            x = struct.unpack_from('<12f', a.d, o + ti + 48 * k); tr.append((1 / x[0], x[1:5], x[5:8], x[8:12]))
        out.append((a.names[i], a.names[a.parent[i]], a.names[c], tr))
    return out


def idle_pose(mdl):
    """bone -> model matrices of a c_arms model's own 'idle' (not its bind pose: Valve's stands at 58 u with the arms ahead)"""
    import srcanim
    p = mdl.replace('\\', '/'); a = srcanim.AnimModel(p, [p[:p.lower().index('/models/')], REF_ROOT]); P, Q = a.pose('idle', 0.0, autoplay=False); W = [None] * a.n
    for i in range(a.n):                                         # without the helper bones' own rule: what the file stores
        M = np.vstack([np.hstack([srcanim.qmat(Q[i]), P[i][:, None]]), [0, 0, 0, 1]]); W[i] = W[a.parent[i]] @ M if a.parent[i] >= 0 else M
    return [w[:3] for w in W]


def compile_hands(it, cfg, d):
    """a gmodhands.convert() result -> addons/<slug>/models/weapons/c_arms_<slug>.*, and the lua line"""
    import srcanim
    slug = it['slug']; add = os.path.join(cfg['out'], 'addons', slug); src = os.path.join(cfg['out'], 'src', slug, 'hands'); os.makedirs(src, exist_ok=True)
    cd = it.get('cdmaterials', 'models/gmport/%s/' % slug); tex = [t.split('/')[-1] for t in d['tex']]; ref = srcanim.AnimFile(cfg['hands_ref'])
    for t in tex:
        if not os.path.exists(os.path.join(add, 'materials', cd, t + '.vmt')): raise FileNotFoundError('%s: no material %s' % (slug, t))
    bones = d['ref'].bones

    def skeleton(world):
        L = ['version 1', 'nodes'] + ['%d "%s" %d' % (i, b['name'], b['parent']) for i, b in enumerate(bones)] + ['end', 'skeleton', 'time 0']
        for i, b in enumerate(bones):
            M = world[i]; R, t = M[:, :3], M[:, 3]
            if b['parent'] >= 0: Q = world[b['parent']]; R, t = Q[:, :3].T @ R, Q[:, :3].T @ (t - Q[:, 3])
            L.append('%d %s' % (i, ' '.join('%.7f' % v for v in (*t, *euler(R)))))
        return L + ['end']
    sk = skeleton([b['world'] for b in bones])
    Z = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.]])             # studiomdl turns every $sequence 90 degrees about Z (not the mesh): turned back beforehand
    from gmodhands import corner_weights
    L = sk + ['triangles']; P, N, UV, W = (d[k] for k in ('P', 'N', 'UV', 'W'))
    e1, e2 = UV[:, 1] - UV[:, 0], UV[:, 2] - UV[:, 0]; flat = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) < 1e-9
    UV = UV + flat[:, None, None] * np.array([[0, 0], [3e-4, 0], [0, 3e-4]])                 # a triangle with no texture area gets no tangent: a black speck under a normal map
    for k in range(len(P)):
        L.append(tex[d['mat'][k]])
        for c in range(3):
            w = corner_weights(W[k, c])
            L.append('%d %s %.6f %.6f %d %s' % (w[0][0], ' '.join('%.6f' % v for v in (*P[k, c], *N[k, c])), UV[k, c, 0], 1 - UV[k, c, 1], len(w), ' '.join('%d %.6f' % x for x in w)))
    out = {'hands.smd': L + ['end'], 'idle.smd': skeleton([Z @ M for M in idle_pose(cfg['hands_ref'])])}
    v = []
    for b, p, c, tr in helpers(ref):
        f = lambda n: n.replace('ValveBiped.', '')               # studiomdl finds the bones by the name after the dot
        v += ['<helper> %s %s %s %s' % (f(b), f(p), f(p), f(c)), '<basepos> 0 0 0']
        v += ['<trigger> %s' % ' '.join('%.6f' % x for x in (np.degrees(tol), *np.degrees(quat_euler(q)), *np.degrees(quat_euler(q2)), *pos)) for tol, q, pos, q2 in tr] + ['']
    out['helpers.vrd'] = v; rel = 'weapons/c_arms_%s.mdl' % slug
    out['c_arms_%s.qc' % slug] = ['// first-person hands of %s, made by create/playermodels/gmodhands.py' % it['name'], '$modelname "%s"' % rel, '$body "arms" "hands.smd"', '$cdmaterials "%s"' % cd,
                                 '$surfaceprop "default"', '$contents "solid"', '$ambientboost', '']
    q = out['c_arms_%s.qc' % slug]
    for i, b in enumerate(bones):                                # all of Valve's bones, in Valve's order, also those without skin
        x, y, z = np.degrees(quat_euler(ref.quat[i]))
        q.append('$definebone "%s" "%s" %s 0 0 0 0 0 0' % (b['name'], bones[b['parent']]['name'] if b['parent'] >= 0 else '', ' '.join('%.6f' % v for v in (*ref.pos[i], y, z, x))))
    q += ['', '$sequence "idle" "idle.smd" fps 30', '$includemodel "weapons/c_arms_animations.mdl"', '$proceduralbones "helpers.vrd"']
    for fn, ls in out.items():
        with open(os.path.join(src, fn), 'w', newline='\n') as f: f.write('\n'.join(ls) + '\n')
    from gmodview import GMOD
    exe = next((x for x in (cfg.get('studiomdl'), GMOD + '/bin/win64/studiomdl.exe') if x and os.path.exists(x)), None)
    if not exe: raise FileNotFoundError('no studiomdl.exe ("studiomdl" in gmod_ports.json)')
    g = exe.replace('\\', '/'); game = g[:g.lower().index('/bin/')] + '/garrysmod'
    base = os.path.join(game, 'models', rel[:-4]); EXT = ('.mdl', '.vvd', '.dx90.vtx', '.dx80.vtx', '.sw.vtx', '.phy')
    if any(os.path.exists(base + e) for e in EXT): raise FileExistsError('%s.* is already in the game folder: not ours to overwrite' % base)
    r = subprocess.run([exe, '-game', game, '-nop4', '-nox360', '-verbose', os.path.join(src, 'c_arms_%s.qc' % slug)], capture_output=True, text=True, encoding='latin-1', cwd=src, timeout=600)
    log = r.stdout + r.stderr; open(os.path.join(src, 'compile.log'), 'w', encoding='utf-8').write(log)
    new = [e for e in EXT if os.path.exists(base + e)]
    if '.mdl' not in new or r.returncode:
        for e in new: os.remove(base + e)
        raise RuntimeError('studiomdl failed (%d), see %s:\n%s' % (r.returncode, os.path.join(src, 'compile.log'), '\n'.join(log.splitlines()[-12:])))
    dst = os.path.join(add, 'models', rel[:-4]); os.makedirs(os.path.dirname(dst), exist_ok=True)
    for e in EXT:
        if os.path.exists(dst + e) and e not in new: os.remove(dst + e)
        if e in new: shutil.move(base + e, dst + e)
    warn = [l for l in log.splitlines() if 'WARNING' in l.upper()]
    n = set_lua(add, it['name'], rel)
    return 'models/%s: %d triangles, %d materials, lua lines %d, studiomdl %s' % (rel, len(P), len(tex), n, 'clean' if not warn else '%d warnings: %s' % (len(warn), warn[0]))


def set_lua(add, name, rel):
    """AddValidHands(name, model, skin, body groups): the name must be AddValidModel's, letter for letter"""
    n = 0
    for lua in glob.glob(os.path.join(add, 'lua', 'autorun', '*_pm.lua')):
        with open(lua, encoding='utf-8') as f: t = f.read()
        line = 'player_manager.AddValidHands("%s", "models/%s", 0, "00000000")' % (name, rel)
        if 'AddValidModel("%s"' % name not in t: raise ValueError('%s: AddValidModel has another name than "%s"' % (lua, name))
        t2, k = re.subn(r'player_manager\.AddValidHands\(.*\)', lambda q: line, t)
        if not k: t2 = t.rstrip('\n') + '\n' + line + '\n'; k = 1
        n += k
        if t2 != t:
            with open(lua, 'w', encoding='utf-8', newline='\n') as f: f.write(t2)
    return n


# ---------------------------------------------------------------- check
def check(mdl, ref=None, addon=None):
    """faults of a compiled hands model, as text (empty: none). ref: Valve's c_arms_citizen.mdl; addon: where its materials/ should be"""
    import srcanim
    from srcmdl import VVD_VERTEX
    u = struct.unpack_from; E = []; d = open(mdl, 'rb').read(); base = mdl[:-4]
    bad = lambda c, t: E.append(t) if c else None
    s = lambda o: d[o:d.index(b'\0', o)].decode('latin-1')
    if d[:4] != b'IDST' or u('<i', d, 4)[0] != 48: return ['not a v48 MDL']
    chk, = u('<i', d, 8); bad(u('<i', d, 76)[0] != len(d), 'MDL length field %d, file %d' % (u('<i', d, 76)[0], len(d)))
    rel = mdl.replace('\\', '/').lower().split('/models/')[-1]; nm = s(12).replace('\\', '/').lower(); bad(nm != rel, 'name in the header is %s, the file %s' % (nm, rel))
    a = srcanim.AnimFile(mdl); nb = len(a.names); flags, = u('<i', d, 152)
    if ref:
        r = srcanim.AnimFile(ref); fr, = u('<i', r.d, 152); bad(flags != fr, 'header flags %#x, reference %#x' % (flags, fr))
        bad(a.names != r.names, 'bones or their order differ: missing %s, extra %s' % ([x for x in r.names if x not in a.names], [x for x in a.names if x not in r.names]))
        if a.names == r.names:
            bad(a.parent != r.parent, 'bone parents differ')
            for k, tol in (('pos', .001), ('quat', .0005), ('p2b', .002)):
                x, y = getattr(a, k), getattr(r, k)
                if k == 'quat': y = y * np.where((x * y).sum(1) < 0, -1, 1)[:, None]
                x = np.abs(x - y).max(); bad(x > tol, 'bone %s off the reference by %.4f' % (k, x))
            for i in range(nb): bad(a.bflags[i] & 0x4 != r.bflags[i] & 0x4, 'bone %s: procedural flag %#x, reference %#x' % (a.names[i], a.bflags[i], r.bflags[i]))
            ha, hr = helpers(a), helpers(r); bad([x[:3] for x in ha] != [x[:3] for x in hr], 'helper bones differ')
            if [x[:3] for x in ha] == [x[:3] for x in hr]:
                for x, y in zip(ha, hr):
                    m = max([abs(len(x[3]) - len(y[3]))] + [max(abs(p[0] - q[0]), 1 - abs(np.dot(p[1], q[1])), np.abs(np.subtract(p[2], q[2])).max(), 1 - abs(np.dot(p[3], q[3]))) for p, q in zip(x[3], y[3])]); bad(m > .001, 'helper %s: triggers off by %.4f' % (x[0], m))
            for i in range(nb):
                o = u('<i', d, 160)[0] + 216 * i; bad(u('<6i', d, o + 8) != (-1,) * 6, 'bone %s has controllers' % a.names[i])
        bad([x.lower() for x in a.includes] != [x.lower() for x in r.includes], 'includes %s, reference %s' % (a.includes, r.includes))
        bad([q['name'] for q in a.seqs] != [q['name'] for q in r.seqs], 'sequences %s' % [q['name'] for q in a.seqs])
        if a.seqs and r.seqs and a.names == r.names:
            q = max(np.abs(x - y).max() for x, y in zip(idle_pose(mdl), idle_pose(ref))); bad(q > .06, 'idle pose off the reference by %.4f' % q)
        bad(u('<4i', d, 172)[0] != 1, 'hit box sets: %d' % u('<i', d, 172)[0])
    # materials
    nt, ti, nc, ci, nsr, nsf, si, nbp, bpi = u('<9i', d, 204); tex = [s(ti + 64 * k + u('<i', d, ti + 64 * k)[0]) for k in range(nt)]; cds = [s(u('<i', d, ci + 4 * k)[0]).replace('\\', '/') for k in range(nc)]
    skin = u('<%dh' % (nsr * nsf), d, si); bad(not nt or not nc or not nsf, 'no textures, folders or skins'); bad(any(not 0 <= x < nt for x in skin), 'skin table points outside the textures')
    if addon:
        for t in tex:
            f = next((f for c in cds for f in [os.path.join(addon, 'materials', c, t + '.vmt')] if os.path.exists(f)), None); bad(f is None, 'no VMT for %s' % t)
            for k, b in re.findall(r'"?\$(basetexture|bumpmap|phongexponenttexture|lightwarptexture)"?\s+"?([^"\s]+)', open(f, encoding='latin-1').read(), re.I) if f else []:
                bad(b.startswith('models/gmport') and not os.path.exists(os.path.join(addon, 'materials', b + '.vtf')), '%s: %s %s.vtf is missing' % (t, k, b))
    # body parts, models, meshes -> [(vertex start, count)]
    models = []
    for k in range(nbp):
        o = bpi + 16 * k; ni, nm_, bs, mi = u('<4i', d, o); bad(not nm_ or not bs, 'body part %d: %d models, base %d' % (k, nm_, bs)); L = []
        for j in range(nm_):
            mo = o + mi + 148 * j; nme, mei, nv, vi, tg = u('<5i', d, mo + 72); ms = []; bad(vi % 48 or tg != vi // 48 * 16, 'model %d.%d: vertex / tangent offsets %d, %d' % (k, j, vi, tg)); at = 0
            for q in range(nme):
                me = mo + mei + 116 * q; mat, mo2, n, vo = u('<4i', d, me); bad(not 0 <= mat < nsr, 'mesh %d: material %d' % (q, mat)); bad(mo2 != mo - me, 'mesh %d: model offset' % q); bad(vo != at, 'mesh %d: vertex offset %d, expected %d' % (q, vo, at)); at += n
                bad(u('<8i', d, me + 52)[0] != n, 'mesh %d: LOD 0 vertices %d of %d' % (q, u('<i', d, me + 52)[0], n)); ms.append((vi // 48 + vo, n))
            bad(at != nv, 'model %d.%d: %d vertices, its meshes %d' % (k, j, nv, at)); L.append(ms)
        models.append(L)
    # VVD
    v = open(base + '.vvd', 'rb').read(); ver, c2, nl = u('<iii', v, 4); lod = u('<8i', v, 16); nf, fi, vd, td = u('<4i', v, 48)
    bad(v[:4] != b'IDSV' or ver != 4, 'VVD id / version'); bad(c2 != chk, 'VVD checksum'); bad(nl != 1 or any(x != lod[0] for x in lod), 'VVD LODs %d %s' % (nl, lod)); bad(nf, 'VVD has %d fixups' % nf)
    n = lod[0]; bad(vd != 64 or td != vd + 48 * n or len(v) != td + 16 * n, 'VVD offsets'); bad(sum(x[1] for p in models for m in p for x in m) != n, 'VVD %d vertices, the MDL other' % n)
    V = np.frombuffer(v, VVD_VERTEX, n, vd); T = np.frombuffer(v, '<f4', 4 * n, td).reshape(-1, 4); cnt = V['nb'].astype(int); W = V['w'] * (np.arange(3) < cnt[:, None])
    bad(((cnt < 1) | (cnt > 3)).any(), 'bone counts per vertex outside 1-3'); bad(np.abs(W.sum(1) - 1).max() > .01, 'weights do not sum to 1 (off %.3f)' % np.abs(W.sum(1) - 1).max()); bad(((V['b'] >= nb) & (np.arange(3) < cnt[:, None])).any(), 'vertex bone outside the skeleton')
    bad(np.abs(np.linalg.norm(V['n'], axis=1) - 1).max() > .02, 'normals not of length 1'); bad(not (np.isfinite(V['p']).all() and np.isfinite(V['uv']).all() and np.isfinite(T).all()), 'not-a-number in the vertices'); bad(not np.isin(np.round(T[:, 3]), (-1, 1)).all(), 'tangent signs')
    q = (np.abs(np.linalg.norm(T[:, :3], axis=1) - 1) > .05).sum(); bad(q, '%d of %d tangents not of length 1' % (q, n))
    hull = np.array(u('<6f', d, 104)); bad(not (hull[3:] > hull[:3]).all(), 'empty bounds')
    if ref: q = np.abs(hull - u('<6f', r.d, 104)).max(); bad(q > 8, 'bounds %s are up to %.1f from the reference (they come from the idle pose)' % (np.round(hull, 1), q))
    used = set(np.unique(V['b'][np.arange(3) < cnt[:, None]])); bad([a.names[b] for b in used if not a.bflags[b] & 0x400], 'bones with skin not flagged: %s' % [a.names[b] for b in used if not a.bflags[b] & 0x400])
    # VTX
    for ext, most in (('.dx90.vtx', 53), ('.dx80.vtx', 16)):
        if not os.path.exists(base + ext): bad(True, 'no %s' % ext); continue
        x = open(base + ext, 'rb').read(); t = ext[1:5] + ': '; ver, cache, bs, bt, bv, c3, nl, mro, np_, bpo = u('<iiHHiiiiii', x, 0)
        bad((ver, cache, bs, bt, bv) != (7, 24, most, 9, 3), t + 'header %s' % ((ver, cache, bs, bt, bv),)); bad(c3 != chk, t + 'checksum'); bad(nl != 1 or np_ != nbp, t + 'LODs %d, body parts %d' % (nl, np_)); bad(mro + 8 > len(x), t + 'material replacement list')
        for k in range(min(np_, nbp)):
            o = bpo + 8 * k; nm_, mo = u('<ii', x, o); bad(nm_ != len(models[k]), t + 'models')
            for j in range(min(nm_, len(models[k]))):
                m = o + mo + 8 * j; nlod, lo = u('<ii', x, m); l = m + lo; nme, meo, _ = u('<iif', x, l); bad(nlod != 1 or nme != len(models[k][j]), t + 'meshes / LODs')
                for q in range(min(nme, len(models[k][j]))):
                    me = l + meo + 9 * q; nsg, sgo = u('<ii', x, me); start, count = models[k][j][q]; seen = np.zeros(count, bool); w = t + 'mesh %d: ' % q; bad(not nsg, w + 'no strip group')
                    for g in range(nsg):
                        so = me + sgo + 25 * g; nv, vo, ni, io_, ns, sto, fl = u('<6iB', x, so); bad(fl != 2, w + 'strip group flags %d' % fl)
                        if so + vo + 9 * nv > len(x) or so + io_ + 2 * ni > len(x): bad(True, w + 'data past the end'); continue
                        S = np.frombuffer(x, np.dtype([('bw', 'u1', 3), ('nb', 'u1'), ('orig', '<u2'), ('bid', 'i1', 3)]), nv, so + vo); I = np.frombuffer(x, '<u2', ni, so + io_).astype(int)
                        if S['orig'].max() >= count or I.max() >= nv: bad(True, w + 'index out of range'); continue
                        seen[S['orig']] = True; vv = V[start + S['orig'].astype(int)]; ai = av = 0; bad((S['nb'] != vv['nb']).any(), w + 'bones per vertex differ from the VVD')
                        for z in range(ns):
                            sh = so + sto + 27 * z; sni, sio, snv, svo, snb, sfl, nsc, sco = u('<4ihBii', x, sh); bad(sio != ai or svo != av, w + 'strip %d does not follow the last' % z); ai += sni; av += snv
                            r_ = slice(svo, svo + snv); mx = int(vv['nb'][r_].max()) if snv else 0
                            bad(not 1 <= snb <= 3 or snb < mx, w + 'strip %d: numBones %d (most weights on one vertex: %d)' % (z, snb, mx)); bad(sfl not in (1, 2), w + 'strip flags %d' % sfl); bad(sfl == 1 and sni % 3, w + 'triangle list of %d indices' % sni); bad(not 0 < nsc <= most, w + 'strip %d uses %d bones, at most %d' % (z, nsc, most))
                            ch = dict(u('<ii', x, sh + sco + 8 * y) for y in range(nsc)); lut = np.array([ch.get(y, -1) for y in range(128)])
                            for y in range(3):
                                on = vv['nb'][r_] > y; hw = S['bid'][r_, y][on].astype(int); src_ = S['bw'][r_, y][on].astype(int); bad((hw < 0).any() or (hw >= most).any(), w + 'hardware bone id range')
                                bad((lut[hw & 127] != vv['b'][r_][on, np.minimum(src_, 2)]).any(), w + 'strip %d: hardware bones do not lead to the vertex bones' % z)
                            ii = I[sio:sio + sni]; bad(len(ii) and (ii.min() < svo or ii.max() >= svo + snv), w + 'strip %d: indices leave its vertices' % z)
                        bad(ai != ni or av != nv, w + 'strips cover %d of %d indices, %d of %d vertices' % (ai, ni, av, nv))
                    bad(not seen.all(), w + '%d vertices in no strip' % (~seen).sum())
    return E


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', nargs='+', required=True, metavar='MDL'); ap.add_argument('--ref', default='F:/CS2Offload/gmod_ref/models/weapons/c_arms_citizen.mdl'); ap.add_argument('--addon')
    a = ap.parse_args(); n = 0
    for p in [q for x in a.check for q in (sorted(glob.glob(x)) or [x])]:
        w = p.replace('\\', '/'); e = check(p, a.ref, a.addon or w[:w.lower().index('/models/')]); n += len(e); print('%s: %s' % (p, '; '.join(e) or 'ok'))
    sys.exit(1 if n else 0)


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
