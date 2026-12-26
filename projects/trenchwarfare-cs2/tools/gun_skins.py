#!/usr/bin/env python3
"""The two camos and the gold skin of the six guns (skink52, 25 and 26 Dec 2026): textures, materials and the material groups in the models. AI-generated (Claude) for skink52.

usage: python tools/gun_skins.py source [gun ..]      out/step33/addon -> <work>/<gun>/<gun>_lod0.glb + tex/   (the finished guns, the rifles' bodies from out/step33/thick, as the paint tool wants them)
       python tools/gun_skins.py paint  [gun ..] [--only gold]      runs the paint tool (skin.py, recipes woodland1917, gold and mud1917) -> <work>/skins/<gun>/
       python tools/gun_skins.py look   [gun ..]      pictures on the processor -> <work>/look/<gun>_<own|camo|gold|camo2>.jpg and <work>/look/sheet_<the same>.jpg
       python tools/gun_skins.py stage  [gun ..] [--out <addon content folder>] [--check]      <gun>_<camo|gold|camo2>.vmat and textures, and the groups in the .vmdl files
  --work <folder>   default D:/work/trench_pt25/skins; the paint tool lies in <work>/weapon_skins (warfare-cloud, branch cloud/weapon-skins, design/weapon_skins)

Groups in the models, in this order: `camo` = skin 1, `gold` = skin 2, `camo2` = skin 3 (the server plugin sends the input `Skin`). Normal and occlusion maps stay the gun's own; so does the glass of the scopes.
Colour and metal 2048, roughness 1024; pistols half of that. `stage` writes to out/step50/addon unless told otherwise: never into the installed addon. Level: painted and staged; nothing compiled."""
import io, json, os, re, struct, subprocess, sys
import numpy as np
from PIL import Image
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path.insert(0, os.path.join(PROJ, '..', '..', 'tools', 'weapons'))
GUNS = ('gewehr98', 'lee_enfield', 'mondragon_m1908', 'winchester_1907', 'luger_p08', 'colt_m1911'); PISTOL = ('luger_p08', 'colt_m1911')
SKINS = (('camo', 'woodland1917'), ('gold', 'gold'), ('camo2', 'mud1917')); PICS = {'color': 'RGB', 'rough': 'L', 'metal': 'L'}      # name in the model, recipe; the order is the skin number: 1, 2, 3; never change it, the shop has sold by it
SRC = PROJ + '/out/step33/addon'; NECK = PROJ + '/out/step33/thick'; MD, TD = 'models/weapons/ww1/%s', 'materials/models/weapons/ww1/%s'; U = 39.37007874
# loose pieces the paint tool guesses wrong from their colour (steel in a straw or brown tone); numbers: skin.py <gun> --pieces. The Lee-Enfield's butt plate and marking disc are brass and stay so
METAL = {'gewehr98': [67], 'lee_enfield': [58, 61, 62], 'winchester_1907': [41], 'luger_p08': [5, 6, 7, 11, 12, 13, 32, 34, 54]}
# engraved panels of the gold skin, on both sides: (x0, z0, x1, z1) in units. Without them the tool looks for faces itself and picks the scopes and the Lee-Enfield's nose cap. The pistols stay plain (the tool refuses a panel on the Colt's slide and the Luger's ear)
PANELS = {'gewehr98': [(7.1, 5.62, 9.9, 6.38)], 'lee_enfield': [(6.7, 1.1, 7.9, 2.3), (8.2, 1.4, 9.3, 2.3)], 'mondragon_m1908': [(20.75, 6.9, 21.8, 9.8)],
          'winchester_1907': [(16.3, 4.3, 19.8, 5.55), (20.3, .1, 22.3, 2.7)]}
NODE = {'bolt_action': 'bolt', 'bolt_no_rotation': 'bolt', 'rail': 'cocking_piece', 'clip': 'magazine'}      # bone -> the node name the paint tool knows


def mesh(gun):
    """[(node, glass, P, N, uv with v from the bottom)] with three corners per triangle, in units, z up, muzzle +x"""
    import dmx
    d = dmx.DMX.load('%s/%s/%s_body.dmx' % (SRC if gun in PISTOL else NECK, MD % gun, gun)); vd = [e for e in d.elements if e.type == 'DmeVertexData'][0]; g = lambda k: np.array(vd.get(k))
    P, Pi, N, Ni, T, Ti = g('position$0').astype(float), g('position$0Indices'), g('normal$0').astype(float), g('normal$0Indices'), g('texcoord$0').astype(float), g('texcoord$0Indices')
    T[:, 1] = 1 - T[:, 1]      # a .dmx counts v from the top
    n = len(g('blendindices$0')) // len(P); bone = g('blendindices$0').reshape(len(P), n)[np.arange(len(P)), g('blendweights$0').reshape(len(P), n).argmax(1)]; names = [e.name for e in d.elements if e.type == 'DmeJoint']
    sets, mats, out = [e for e in d.elements if e.type == 'DmeFaceSet'], [e.get('mtlName') for e in d.elements if e.type == 'DmeMaterial'], []
    for s, m in zip(sets, mats):
        c = np.array(s.get('faces'), np.int64).reshape(-1, 4)[:, :3]; b = bone[Pi[c[:, 0]]]
        for j in np.unique(b): q = c[b == j].ravel(); out.append((NODE.get(names[j], names[j]), 'glass' in m, P[Pi[q]], N[Ni[q]], T[Ti[q]]))
    return out


def write_glb(path, parts):
    J = dict(asset=dict(version='2.0'), scene=0, scenes=[dict(nodes=list(range(len(parts))))], nodes=[], meshes=[], accessors=[], bufferViews=[], materials=[dict(name='gun'), dict(name='glass')]); B = b''
    def put(a, kind, comp):
        nonlocal B
        J['bufferViews'].append(dict(buffer=0, byteOffset=len(B), byteLength=a.nbytes)); J['accessors'].append(dict(bufferView=len(J['bufferViews']) - 1, componentType=comp, count=len(a) if kind != 'SCALAR' else a.size, type=kind, min=a.min(0).ravel().tolist(), max=a.max(0).ravel().tolist())); B += a.tobytes(); return len(J['accessors']) - 1
    for i, (nm, gl, P, N, T) in enumerate(parts):
        yup = lambda v: np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1); a = np.concatenate([yup(P) / U, yup(N), np.stack([T[:, 0], 1 - T[:, 1]], 1)], 1).astype('<f4'); q, f = np.unique(a, axis=0, return_inverse=True); q = q.astype('<f4')
        at = dict(POSITION=put(np.ascontiguousarray(q[:, :3]), 'VEC3', 5126), NORMAL=put(np.ascontiguousarray(q[:, 3:6]), 'VEC3', 5126), TEXCOORD_0=put(np.ascontiguousarray(q[:, 6:]), 'VEC2', 5126))
        J['meshes'].append(dict(primitives=[dict(attributes=at, indices=put(f.astype('<u4').ravel(), 'SCALAR', 5125), material=int(gl))])); J['nodes'].append(dict(name=nm, mesh=i))
    J['buffers'] = [dict(byteLength=len(B))]; j = json.dumps(J).encode(); j += b' ' * (-len(j) % 4)
    open(path, 'wb').write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(B)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(B), b'BIN\0') + B)


def source(gun, work):
    d = '%s/%s' % (work, gun); os.makedirs(d + '/tex', exist_ok=True); p = mesh(gun); write_glb('%s/%s_lod0.glb' % (d, gun), p)
    for k in ('color', 'normal', 'rough', 'metal', 'ao'): Image.open('%s/%s/%s_%s.png' % (SRC, TD % gun, gun, k)).save('%s/tex/%s_%s.png' % (d, gun, k))
    json.dump(dict(gun=gun, classes=dict(metal=METAL.get(gun, []))), open('%s/masks.json' % d, 'w'))
    print(gun, 'parts', sorted({q[0] for q in p}), sum(len(q[2]) for q in p) // 3, 'triangles')


# ---------------------------------------------------------------- pictures
def studio(D):
    """light from direction D: grey sky, a big soft window from above in front, a strip behind, brown ground"""
    s = np.clip(D[..., 2] * .5 + .5, 0, 1)[..., None]; c = np.array([.16, .13, .10]) * (1 - s) + np.array([.50, .54, .60]) * s
    for d, w, a in (((.35, -.60, .72), .80, 2.6), ((-.7, -.65, .30), .90, 1.0), ((.1, .75, .65), .85, 1.4)): d = np.array(d) / np.linalg.norm(d); c = c + a * np.clip((D @ d - w) / (1 - w), 0, 1)[..., None] ** 1.5
    return c


def draw(parts, tex, glass, w=1800, h=640, yaw=0., pitch=8., ss=2, zoom=None):
    """one gun, seen from its left (yaw 0 = the camera looks along +y; 180 = the other side), orthographic"""
    W, H = w * ss, h * ss; ya, pi = np.radians(yaw), np.radians(pitch); f = np.array([np.sin(ya) * np.cos(pi), np.cos(ya) * np.cos(pi), -np.sin(pi)]); r = np.array([np.cos(ya), -np.sin(ya), 0]); u = np.cross(r, f)
    P = np.concatenate([q[2] for q in parts]); N = np.concatenate([q[3] for q in parts]); T = np.concatenate([q[4] for q in parts]); G = np.concatenate([np.full(len(q[2]), q[1]) for q in parts])
    X, Y, Z = P @ r, P @ u, P @ f; cx, cy, s = (X.min() + X.max()) / 2, (Y.min() + Y.max()) / 2, min(W * .95 / np.ptp(X), H * .90 / np.ptp(Y))
    if zoom: cx, cy, s = X.min() + np.ptp(X) * zoom[0], Y.min() + np.ptp(Y) * zoom[1], s * zoom[2]
    sx, sy = ((X - cx) * s + W / 2).reshape(-1, 3), (H / 2 - (Y - cy) * s).reshape(-1, 3); idx, bary = raster(sx, sy, Z.reshape(-1, 3), W, H); m = idx >= 0; t = idx[m]; b = bary[m]
    uv = np.einsum('ij,ijk->ik', b, T.reshape(-1, 3, 2)[t]); n = np.einsum('ij,ijk->ik', b, N.reshape(-1, 3, 3)[t]); n /= np.linalg.norm(n, axis=1, keepdims=True); gl = G.reshape(-1, 3)[t, 0]
    # tangents of the uv layout, for the normal map
    a, c = P.reshape(-1, 3, 3), T.reshape(-1, 3, 2); e1, e2, d1, d2 = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0], c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]; k = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; k = np.where(np.abs(k) < 1e-12, 1e-12, k)[:, None]
    ta, bi = ((e1 * d2[:, 1:] - e2 * d1[:, 1:]) / k)[t], ((e2 * d1[:, :1] - e1 * d2[:, :1]) / k)[t]; ta /= np.linalg.norm(ta, axis=1, keepdims=True) + 1e-9; bi /= np.linalg.norm(bi, axis=1, keepdims=True) + 1e-9
    def look(name):
        im = tex[name]; q = im.shape[0]; return im[np.clip(((1 - uv[:, 1]) * q).astype(int), 0, q - 1), np.clip((uv[:, 0] * q).astype(int), 0, q - 1)] / 255.
    nm = look('normal') * 2 - 1; n = ta * nm[:, :1] + bi * nm[:, 1:2] + n * np.maximum(nm[:, 2:3], .2); n /= np.linalg.norm(n, axis=1, keepdims=True); n = np.where((n @ f > 0)[:, None], n - 2 * (n @ f)[:, None] * f, n)
    col, ro, me, ao = look('color') ** 2.2, look('rough')[:, None], look('metal')[:, None], look('ao')[:, None]; col, ro, me = np.where(gl[:, None], .02, col), np.where(gl[:, None], .08, ro), np.where(gl[:, None], 0, me)
    R = f - 2 * (n @ f)[:, None] * n; F0 = .04 * (1 - me) + col * me; fr = F0 + (np.maximum(1 - ro, F0) - F0) * (1 - np.clip(-(n @ f), 0, 1))[:, None] ** 5; soft = 0
    rng = np.random.default_rng(1); K = 10
    for i in range(K): j = rng.normal(size=3); d = R + ro ** 1.6 * .95 * j / np.linalg.norm(j); soft = soft + studio(d / np.linalg.norm(d, axis=1, keepdims=True)) / K
    diff = 0
    for j in rng.normal(size=(12, 3)): d = n + j / np.linalg.norm(j); diff = diff + studio(d / (np.linalg.norm(d, axis=1, keepdims=True) + 1e-9)) / 12
    c = (col * (1 - me) * diff + fr * soft) * ao; im = np.full((H, W, 3), .30); im[m] = c * 1.25; im = im.reshape(h, ss, w, ss, 3).mean((1, 3)); im = im * (2.51 * im + .03) / (im * (2.43 * im + .59) + .14); return Image.fromarray((np.clip(im, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8))


def _raster():
    from numba import njit
    @njit(cache=False)
    def go(sx, sy, z, W, H):
        zb = np.full((H, W), 1e18); idx = np.full((H, W), -1, np.int64); ba = np.zeros((H, W, 3))
        for t in range(len(sx)):
            x0, x1, x2 = sx[t]; y0, y1, y2 = sy[t]; A = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(A) < 1e-12: continue
            for j in range(max(0, int(np.floor(min(y0, y1, y2)))), min(H - 1, int(np.ceil(max(y0, y1, y2)))) + 1):
                for i in range(max(0, int(np.floor(min(x0, x1, x2)))), min(W - 1, int(np.ceil(max(x0, x1, x2)))) + 1):
                    px, py = i + .5, j + .5; b = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / A; c = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / A; a = 1 - b - c
                    if a < -1e-6 or b < -1e-6 or c < -1e-6: continue
                    d = a * z[t, 0] + b * z[t, 1] + c * z[t, 2]
                    if d < zb[j, i]: zb[j, i] = d; idx[j, i] = t; ba[j, i, 0] = a; ba[j, i, 1] = b; ba[j, i, 2] = c
        return idx, ba
    return go


def raster(*a):
    if not hasattr(raster, 'go'): raster.go = _raster()
    return raster.go(*a)


def look(guns, work):
    from PIL import ImageDraw
    os.makedirs(work + '/look', exist_ok=True); rows = {}
    for g in guns:
        parts = mesh(g); own = {k: np.asarray(Image.open('%s/%s/tex/%s_%s.png' % (work, g, g, k)).convert('RGB' if k in ('color', 'normal') else 'L')) for k in ('color', 'normal', 'rough', 'metal', 'ao')}
        for s, r in (('own', None),) + SKINS:
            t = dict(own)
            if r:
                for k, m in PICS.items(): t[k] = np.asarray(Image.open('%s/skins/%s/%s_%s_%s.png' % (work, g, g, r, k)).convert(m))
            h = 1000 if g in PISTOL else 460; a, b = draw(parts, t, 0, h=h // (2 if g in PISTOL else 1), w=1800), draw(parts, t, 0, h=h // (2 if g in PISTOL else 1), w=1800, yaw=180); c = draw(parts, t, 0, h=620, w=1800, yaw=-18, pitch=14, zoom=(.36, .5, 1.0 if g in PISTOL else 2.6))
            S = Image.new('RGB', (1800, a.height + b.height + c.height)); S.paste(a, (0, 0)); S.paste(b, (0, a.height)); S.paste(c, (0, a.height + b.height)); ImageDraw.Draw(S).text((10, 8), '%s  %s' % (g, s), fill=(255, 240, 160)); S.save('%s/look/%s_%s.jpg' % (work, g, s), quality=90); rows.setdefault(s, []).append(a)
        print(g, 'drawn', flush=True)
    for s, l in rows.items():
        if len(l) != len(GUNS): continue
        S = Image.new('RGB', (1800, sum(a.height for a in l) // 2 + 0)); y = 0
        for i, a in enumerate(l): q = a.resize((900, a.height // 2), Image.LANCZOS); S.paste(q, (900 * (i % 2), y)); y += q.height if i % 2 else 0
        S.crop((0, 0, 1800, y)).save('%s/look/sheet_%s.jpg' % (work, s), quality=90)


# ---------------------------------------------------------------- into the addon
def groups(d, gun):
    """the .vmdl (bytes) with the material groups; unchanged when it has them"""
    if b'"MaterialGroupList"' in d: return d
    nl = b'\r\n' if b'\r\n' in d else b'\n'; m = (TD % gun) + '/' + gun; at = re.findall(rb'(?m)^([\t ]*)\{\r?\n[\t ]*_class = "RenderMeshList"', d)
    if len(at) != 1: raise SystemExit('gun_skins: %s has not exactly one RenderMeshList' % gun)
    i = at[0].decode(); t = lambda n, s: i + '\t' * n + s + '\n'
    g = t(0, '{') + t(1, '_class = "MaterialGroupList"') + t(1, 'children = ') + t(1, '[') + t(2, '{') + t(3, '_class = "DefaultMaterialGroup"') + t(3, 'remaps = [  ]') + t(3, 'use_global_default = false') + t(3, 'global_default_material = ""') + t(2, '},')
    for s, _ in SKINS: g += t(2, '{') + t(3, '_class = "MaterialGroup"') + t(3, 'name = "%s"' % s) + t(3, 'remaps = ') + t(3, '[') + t(4, '{') + t(5, 'from = "%s.vmat"' % m) + t(5, 'to = "%s_%s.vmat"' % (m, s)) + t(4, '},') + t(3, ']') + t(2, '},')
    g += t(1, ']') + t(0, '},'); k = re.search(rb'(?m)^[\t ]*\{\r?\n[\t ]*_class = "RenderMeshList"', d).start(); return d[:k] + g.encode().replace(b'\n', nl) + d[k:]


def stage(gun, work, out, check):
    want = {}; m = (TD % gun) + '/' + gun; v0 = open('%s/%s.vmat' % (SRC, m), 'rb').read()
    for s, r in SKINS:
        v = v0
        for k, mode in PICS.items():
            o, w = ('%s%s_%s.png"' % (m, x, k) for x in ('', '_' + s)); o, w = o.encode(), w.encode()
            if v.count(o) != 1: raise SystemExit('gun_skins: %s.vmat does not name %s once' % (gun, o))
            v = v.replace(o, w); im = Image.open('%s/skins/%s/%s_%s_%s.png' % (work, gun, gun, r, k)).convert(mode); n = (1024 if gun in PISTOL else 2048) // (2 if k == 'rough' else 1)
            if im.width != n: im = im.resize((n, n), Image.BOX)
            b = io.BytesIO(); im.save(b, 'PNG', compress_level=6); want['%s_%s_%s.png' % (m, s, k)] = b.getvalue()
        want['%s_%s.vmat' % (m, s)] = v
    for f in (gun, gun + '_mag'): p = '%s/%s.vmdl' % (MD % gun, f); want[p] = groups(open('%s/%s' % (SRC, p), 'rb').read(), gun)
    n = 0
    for p, d in want.items():
        q = '%s/%s' % (out, p)
        if os.path.isfile(q) and open(q, 'rb').read() == d: continue
        n += 1
        if not check: os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'wb').write(d)
    print('%-16s %2d files, %5.1f MB, %d %s' % (gun, len(want), sum(map(len, want.values())) / 1e6, n, 'differ' if check else 'written')); return n


def main(a):
    val = lambda n, z: a[a.index(n) + 1] if n in a else z
    work, out, check = val('--work', 'D:/work/trench_pt25/skins'), val('--out', PROJ + '/out/step50/addon'), '--check' in a; guns = [g for g in a[1:] if g in GUNS] or list(GUNS); odd = [x for x in a[1:] if not x.startswith('--') and x not in GUNS + (work, out, val('--only', ''))]
    if not a or a[0] not in ('source', 'paint', 'look', 'stage') or odd: raise SystemExit(__doc__)
    if a[0] == 'source': [source(g, work) for g in guns]
    if a[0] == 'paint':
        f = work + '/weapon_skins/masks/panels.json'; J = json.load(open(f)); [J.pop(g, 0) for g in GUNS]; J.update({g: [['side', [[x0, z0], [x0, z1], [x1, z1], [x1, z0]]] for x0, z0, x1, z1 in q] for g, q in PANELS.items()}); json.dump(J, open(f, 'w'))
        for g in guns: subprocess.run([sys.executable, work + '/weapon_skins/skin.py', '%s/%s' % (work, g), val('--only', ','.join(r for _, r in SKINS)), '--out', '%s/skins/%s' % (work, g), '--masks', '%s/%s/masks.json' % (work, g)], check=True)
    if a[0] == 'look': look(guns, work)
    if a[0] == 'stage' and sum([stage(g, work, out, check) for g in guns]) and check: return 1


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
