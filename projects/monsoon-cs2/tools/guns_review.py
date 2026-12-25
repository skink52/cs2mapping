"""Fast software renderer and contact sheets for the weapon props (numba): sun shadow, sky and ground light, metal reflections, supersampled.

usage: python guns_review.py sheet <out dir> [m2 m63 dshk quad50 m60 pk howitzer launcher stores]     before / after sheets
       python guns_review.py shot <set or prop> <out.png> <eye x,y,z> <target x,y,z> <fov> [--old] [--cloud] [--debug] [--lod n] [--pitch deg]     one picture
       python guns_review.py lods <out.jpg>                                                   the LOD chains
       python guns_review.py eye <out.jpg>                                                    the gunner's real view in the game, per emplaced gun
Used for design/models/guns/. Review tool only: nothing in the build imports it (needs numba). GUNS_TEX=1024 (or 512) bakes smaller for quick looks; GUNS_CACHE = where bakes are kept. AI-generated (Claude) for skink52.
"""
import os, sys, math
import numpy as np
from numba import njit, prange
from PIL import Image, ImageDraw, ImageFont
from noise import fbm


@njit(cache=True)
def raster(S, W, H, fid, zb, bc):
    """S (n,3,3): screen x, y, 1/z per corner. Keeps the nearest face; bc = perspective-correct barycentrics"""
    for f in range(S.shape[0]):
        x0, y0, w0 = S[f, 0]; x1, y1, w1 = S[f, 1]; x2, y2, w2 = S[f, 2]
        if w0 <= 0 or w1 <= 0 or w2 <= 0: continue
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-12: continue
        a = max(int(min(x0, x1, x2)), 0); b = min(int(max(x0, x1, x2)) + 1, W - 1); c = max(int(min(y0, y1, y2)), 0); d = min(int(max(y0, y1, y2)) + 1, H - 1)
        for y in range(c, d + 1):
            for x in range(a, b + 1):
                X, Y = x + 0.5, y + 0.5; l0 = ((y1 - y2) * (X - x2) + (x2 - x1) * (Y - y2)) / den; l1 = ((y2 - y0) * (X - x2) + (x0 - x2) * (Y - y2)) / den; l2 = 1 - l0 - l1
                if l0 < 0 or l1 < 0 or l2 < 0: continue
                w = l0 * w0 + l1 * w1 + l2 * w2
                if w > zb[y, x]: zb[y, x] = w; fid[y, x] = f; bc[y, x, 0] = l0 * w0 / w; bc[y, x, 1] = l1 * w1 / w; bc[y, x, 2] = l2 * w2 / w


def project(P, eye, tgt, W, H, fov, ortho=None):
    f = np.asarray(tgt, float) - eye; f /= np.linalg.norm(f); up = np.array([0, 0, 1.0]) if abs(f[2]) < 0.99 else np.array([1.0, 0, 0]); r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f); d = P - eye
    x, y, z = d @ r, d @ u, d @ f
    if ortho: k = W / ortho; return np.stack([W / 2 + k * x, H / 2 - k * y, 1e4 - z], -1)
    k = 0.5 * W / math.tan(math.radians(fov) / 2); iz = np.where(z > 1.0, 1 / np.maximum(z, 1e-6), -1); return np.stack([W / 2 + k * x * iz, H / 2 - k * y * iz, iz], -1)


def draw(P, W, H, eye, tgt, fov=40, ortho=None):
    S = project(P, np.asarray(eye, float), tgt, W, H, fov, ortho); fid = np.full((H, W), -1, np.int64); zb = np.zeros((H, W)) if not ortho else np.full((H, W), -1e9); bc = np.zeros((H, W, 3)); raster(S, W, H, fid, zb, bc); return fid, zb, bc


SKIES = {'sun': dict(sun=(1.0, 0.93, 0.80), k=3.4, amb=0.75, zen=(0.36, 0.52, 0.80), hor=(0.80, 0.84, 0.86), gnd=(0.20, 0.17, 0.13), exp=0.95), 'cloud': dict(sun=(1.0, 1.0, 1.0), k=0.35, amb=1.15, zen=(0.80, 0.84, 0.88), hor=(0.62, 0.66, 0.69), gnd=(0.17, 0.15, 0.12), exp=1.0)}
aces = lambda x: np.clip(x * (2.51 * x + 0.03) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)


def sky(D, K, rough):
    z = D[:, 2]; b = (0.03 + rough * 0.75)[:, None]; t = np.clip((z[:, None] + b) / (2 * b), 0, 1); t = t * t * (3 - 2 * t); up = np.array(K['hor']) + (np.array(K['zen']) - K['hor']) * np.clip(z, 0, 1)[:, None] ** 0.6
    return np.array(K['gnd']) * (1 - t) + up * t


def render(items, eye, tgt, W=800, H=560, fov=40, light='sun', sun=(0.45, -0.55, 0.75), ground=True, ss=2, debug=False, exposure=1.0):
    """items: [(mesh, uv, baked)]"""
    K = SKIES[light]; W, H = W * ss, H * ss; eye = np.asarray(eye, float); L = np.asarray(sun, float); L /= np.linalg.norm(L)
    P = np.concatenate([m.V[m.F] for m, _, _ in items]); N = np.concatenate([m.N[m.F] for m, _, _ in items]); UV = np.concatenate([u[m.F] for m, u, _ in items]); it = np.concatenate([np.full(len(m.F), i) for i, (m, _, _) in enumerate(items)])
    lo, hi = P.min((0, 1)), P.max((0, 1)); gz = ground if ground is not True and ground is not False else lo[2] + 0.02
    if ground is not False:
        c = (lo + hi) / 2; n = 64; gx = np.sinh(np.linspace(-1, 1, n + 1) * 6.5) / np.sinh(6.5) * 5000.0; q = [[(c[0] + gx[i + a], c[1] + gx[j + b], gz) for a, b in t] for i in range(n) for j in range(n) for t in (((0, 0), (1, 0), (1, 1)), ((0, 0), (1, 1), (0, 1)))]
        q = np.array(q); P = np.concatenate([P, q]); N = np.concatenate([N, np.tile([0, 0, 1.0], (len(q), 3, 1))]); UV = np.concatenate([UV, np.zeros((len(q), 3, 2))]); it = np.concatenate([it, np.full(len(q), -1)])
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); front = ((eye - P[:, 0]) * fn).sum(1) > 0; kp = np.flatnonzero(front) if not debug else np.arange(len(P))
    fid, zb, bc = draw(P[kp], W, H, eye, tgt, fov); hit = fid >= 0; f = kp[fid[hit]]; b = bc[hit][..., None]; X = (P[f] * b).sum(1); Nn = (N[f] * b).sum(1); Nn /= np.linalg.norm(Nn, axis=1, keepdims=True) + 1e-9; uv = (UV[f] * b).sum(1); I = it[f]
    col = np.full((len(f), 3), 0.5); ro = np.full(len(f), 0.9); me = np.zeros(len(f)); ao = np.ones(len(f)); nm = np.tile([0, 0, 1.0], (len(f), 1))
    for i, (_, _, bk) in enumerate(items):
        s = I == i; h, w = bk['color'].shape[:2]; x, y = uv[s, 0] * w - 0.5, uv[s, 1] * h - 0.5; x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int); fx, fy = x - x0, y - y0
        def smp(t):
            r = 0
            for a, b_, wt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)): v = t[np.clip(y0 + b_, 0, h - 1), np.clip(x0 + a, 0, w - 1)]; r = r + v * (wt[:, None] if v.ndim == 2 else wt)
            return r
        col[s], nm[s], ro[s], ao[s], me[s] = smp(bk['color']), smp(bk['normal']), smp(bk['rough']), smp(bk['ao']), smp(bk['metal'])
    g = I < 0
    if g.any():
        n1 = fbm(X[g, 0] * 0.02, X[g, 1] * 0.02, 0 * X[g, 0], 4, seed=5); n2 = fbm(X[g, 0] * 0.35, X[g, 1] * 0.35, 0 * X[g, 0], 4, seed=6); col[g] = np.array([0.40, 0.335, 0.26]) * (1 + 0.22 * n1 + 0.22 * n2)[:, None]; ro[g] = 0.9
        nm[g] = np.stack([0.25 * n2, 0.25 * fbm(X[g, 0] * 0.3, X[g, 1] * 0.3, 0 * X[g, 0], 3, seed=7), np.ones(g.sum())], 1)
    e1, e2 = P[f, 1] - P[f, 0], P[f, 2] - P[f, 0]; d1, d2 = UV[f, 1] - UV[f, 0], UV[f, 2] - UV[f, 0]; r = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; r = np.where(np.abs(r) < 1e-14, 1e-14, r)[:, None]
    T = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / r; B = -(e2 * d1[:, :1] - e1 * d2[:, :1]) / r; T[g] = [1, 0, 0]; B[g] = [0, 1, 0]
    for q in (T, B): q -= Nn * (q * Nn).sum(1)[:, None]; q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-9
    N2 = T * nm[:, :1] + B * nm[:, 1:2] + Nn * nm[:, 2:]; N2 /= np.linalg.norm(N2, axis=1, keepdims=True); V = eye - X; dist = np.linalg.norm(V, axis=1); V /= dist[:, None]
    # shadow map from the sun, 3x3 filtered
    cen = (lo + hi) / 2; rad = np.linalg.norm(hi - lo) * 1.15; sm = 2048; _, sz, _ = draw(P[it >= 0], sm, sm, cen + L * rad * 2, cen, ortho=rad); Q = project(X + Nn * 0.12, cen + L * rad * 2, cen, sm, sm, 0, rad); bias = rad / sm * 1.6
    vis = 0
    for a in (-1, 0, 1):
        for b_ in (-1, 0, 1): px, py = np.clip((Q[:, 0] + a * 1.2).astype(int), 0, sm - 1), np.clip((Q[:, 1] + b_ * 1.2).astype(int), 0, sm - 1); vis = vis + (Q[:, 2] >= sz[py, px] - bias)
    vis = vis / 9.0
    if g.any():      # contact shade under the model: coarse height field blur
        from scipy import ndimage
        m2 = 256; hx = np.zeros((m2, m2)); ex = (hi - lo)[:2].max() * 1.5; c = P[it >= 0].mean(1); w_ = np.exp(-np.clip(c[:, 2] - gz, 0, 99) / 7.0); ix, iy = [np.clip(((c[:, a] - cen[a]) / ex + 0.5) * m2, 0, m2 - 1).astype(int) for a in (0, 1)]; np.maximum.at(hx, (ix, iy), w_)
        hx = ndimage.gaussian_filter(ndimage.maximum_filter(hx, 3), 4); jx, jy = [((X[g, a] - cen[a]) / ex + 0.5) * m2 for a in (0, 1)]; ao[g] = 1 - 0.75 * np.clip(ndimage.map_coordinates(hx, [jx, jy], order=1) * 1.3, 0, 1)
    c = np.clip(col, 0, 1) ** 2.2; nl = np.clip(N2 @ L, 0, 1) * vis * (Nn @ L > 0); nv = np.clip((N2 * V).sum(1), 0.02, 1); Hh = L + V; Hh /= np.linalg.norm(Hh, axis=1, keepdims=True); nh = np.clip((N2 * Hh).sum(1), 0, 1); vh = np.clip((V * Hh).sum(1), 0, 1); a = np.clip(ro, 0.08, 1) ** 2
    D = a * a / (np.pi * (nh * nh * (a * a - 1) + 1) ** 2); k = a / 2; G = 1 / ((nl * (1 - k) + k) * (nv * (1 - k) + k) * 4); F0 = 0.04 * (1 - me[:, None]) + c * me[:, None]; F = F0 + (1 - F0) * ((1 - vh) ** 5)[:, None]
    sunc = np.array(K['sun']) * K['k']; irr = sky(N2, K, np.ones(len(ro))) * K['amb']; R = 2 * (N2 * V).sum(1)[:, None] * N2 - V; env = sky(R, K, ro) * K['amb']; Fe = F0 + (np.maximum(1 - ro[:, None], F0) - F0) * ((1 - nv) ** 5)[:, None]; so = np.clip((nv + ao) ** (2 * ro + 0.5) - 1 + ao, 0, 1)
    lin = c * (1 - me[:, None]) * (sunc * nl[:, None] / np.pi * 1.15 + irr * ao[:, None]) + F * (D * G * nl)[:, None] * sunc + env * Fe * so[:, None]
    if debug: bad = ~front[f]; lin[bad] = [2, 0, 2]
    yy = np.linspace(1, 0, H)[:, None, None]; img = np.empty((H, W, 3)); img[:] = np.array(K['hor']) * (1 - yy * 0.5) + np.array(K['zen']) * yy * 0.5; img *= K['amb']
    fog = (1 - np.exp(-np.maximum(dist - 1200, 0) / 2600))[:, None]; img[hit] = lin * (1 - fog) + np.array(K['hor']) * K['amb'] * fog; img = aces(img * K['exp'] * exposure * 0.8) ** (1 / 2.2)
    img = img.reshape(H // ss, ss, W // ss, ss, 3).mean((1, 3)); return (img * 255 + 0.5).astype(np.uint8)


# ---------------------------------------------------------------- props
def spec_of(name, old=False):
    import p_guns, p_arty, p_base
    for m in (p_guns, p_arty, p_base):
        t = m._specs() if old else m.specs()
        if name in t: return t[name]()
    raise KeyError(name)


_C = {}
CACHE = os.environ.get('GUNS_CACHE', os.path.join(__import__('tempfile').gettempdir(), 'guns_cache'))


def load(name, old=False, tex=0, lod=0):
    """(mesh, atlas uv, baked maps) of one prop; bakes are kept in $GUNS_CACHE until the generator files change. Decal cards of the old models
    (their small stencils) are left out"""
    import bake, build_prop, pickle, hashlib
    if (name, old) not in _C:
        s = spec_of(name, old); m0 = s['lods'][0]; main = [i for i, c in enumerate(m0.charts) if c['mat'] != 'decal']
        size = tex or int(os.environ.get('GUNS_TEX', 0)) or (s['size'] if not old else build_prop.atlas_size([m0.charts[i] for i in main], dict(size=s['size']), s)); here = os.path.dirname(os.path.abspath(__file__))
        src = b''.join(np.ascontiguousarray(np.round(a, 4)).tobytes() for a in (m0.V, m0.T, m0.F, m0.FC, m0.FP)) + repr([sorted((k, str(v)) for k, v in c.items()) for c in m0.charts]).encode() + repr([sorted((k, str(v)) for k, v in q.items()) for q in m0.parts]).encode() + open(os.path.join(here, 'mv_gunmat.py' if not old else 'mv_shaders.py'), 'rb').read()
        import p_arty2; import p_guns2; src += repr((p_arty2.STENCIL.get(name), p_guns2.DOOR.get(name))).encode()
        import p_zpu; src += repr(p_zpu.STENCIL[name]).encode() if name in p_zpu.STENCIL else b''          # a bake is reused while this model's mesh, charts, stencils and the materials are the same
        p = os.path.join(CACHE, '%s_%d_%d_%s.pkl' % (name, old, size, hashlib.md5(src).hexdigest()[:10])); os.makedirs(CACHE, exist_ok=True)
        if os.path.exists(p): b = pickle.load(open(p, 'rb'))
        else:
            sub = build_prop.submesh(m0, main); b = bake.bake(sub, dict(s['shaders']), size=size, res=s.get('res'), ground=s.get('ground'), fill=0.8)
            b = {k: b[k].astype(np.float16) for k in ('color', 'normal', 'rough', 'ao', 'metal')}; pickle.dump(b, open(p, 'wb'))
        _C[name, old] = (s, {k: v.astype(np.float32) for k, v in b.items()}, bake.pack([m0.charts[i] for i in main], size, 0.8)[1], main, size)
    s, b, rects, main, size = _C[name, old]; m = s['lods'][min(lod, len(s['lods']) - 1)]
    if len(m.charts) != len(s['lods'][0].charts): m = s['lods'][0]            # (the old M2 and DShK LOD1 had their own chart list: wrong texels in game)
    mm = build_prop.submesh(m, main); return mm, bake.atlas_uv(mm, rects, size), b


def moved(it, R=None, t=(0, 0, 0)):
    m = it[0].copy(); m.transform(R, t); return (m, it[1], it[2])


def view(kind, lo, hi, dist=None):
    c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) * 0.5
    if kind == '34': return c + np.array([0.75, 0.85, 0.5]) * r * 2.0, c, 40
    if kind == '34b': return c + np.array([-0.85, -0.8, 0.55]) * r * 2.0, c, 40
    if kind == 'side': return c + np.array([0.0, 1.0, 0.06]) * r * 2.9, c, 40
    if kind == 'sideR': return c + np.array([0.0, -1.0, 0.06]) * r * 2.9, c, 40
    if kind == 'top': return c + np.array([-0.01, 0.0, 1.0]) * r * 2.9, c, 40
    if kind == 'front': return c + np.array([1.0, 0.25, 0.12]) * r * 2.4, c, 40
    if kind == '5m': return c + np.array([0.65, 0.72, 0.22]) / 0.995 * 200.0, c, 50
    if kind == '20m': return c + np.array([0.65, 0.72, 0.16]) / 0.983 * 800.0, c, 15
    raise KeyError(kind)


ry = lambda deg: np.array([[math.cos(math.radians(deg)), 0, math.sin(math.radians(deg))], [0, 1, 0], [-math.sin(math.radians(deg)), 0, math.cos(math.radians(deg))]])
# sheet: parts (name, offset, pitch), the player's eye (eye, target, fov), the close view, half size used by the other views
SETS = {
    'm2': ([('m3_tripod', (0, 0, 0), 0), ('m2_gun', (0, 0, 30), 0)], ((-46, 0, 46), (20, 0, 26), 68), ((-26, 34, 50), (-6, 3, 29), 48)),
    'm63': ([('m63_mount', (0, 0, 0), 0), ('m2_gun', (0, 0, 62.9), 0)], ((-46, 0, 79), (20, 0, 59), 68), ((-40, 44, 66), (0, 0, 38), 52)),
    'dshk': ([('dshk_mount', (0, 0, 0), 0), ('dshk_gun', (0, 0, 58), -4)], ((-42, 0, 72), (20, 0, 58), 68), ((-30, 36, 76), (-8, 0, 59), 48)),
    'quad50': ([('quad50_mount', (0, 0, 0), 0), ('quad50_gun', (0, 0, 66), -6)], ((-42, 0, 80), (30, 0, 68), 78), ((52, 60, 98), (0, 18, 66), 48)),
    'zpu4': ([('zpu4_mount', (0, 0, 0), 0), ('zpu4_gun', (0, 0, 66), -6)], ((-40, 0, 94), (30, 0, 88), 78), ((52, 60, 98), (0, 18, 66), 48)),
    'm60': ([('m60_gun', (0, 0, 40), 0)], ((-40, 0, 53), (20, 0, 43), 55), ((12, 34, 52), (-1, 2, 43), 48)),
    'pk': ([('pk_gun', (0, 0, 40), 0)], ((-40, 0, 53), (20, 0, 43), 55), ((12, 34, 52), (-1, 2, 43), 48)),
    'howitzer': ([('howitzer_m102', (0, 0, 0), 0), ('howitzer_m102_gun', (0, 0, 44), -8)], ((-100, 34, 80), (30, 4, 44), 70), ((-86, 46, 78), (-20, 8, 42), 50)),
    'launcher': ([('rocket_tripod', (0, 0, 0), 0), ('rocket_rail', (0, 0, 46), -20), ('rocket_122', (18.8, 0, 52.84), -20)], ((-74, -22, 74), (30, 0, 54), 70), ((-34, 52, 66), (-2, 2, 42), 52)),
    'stores': ([('ammo_rack_105', (0, 60, 0), 0), ('rocket_crate', (0, -8, 0), 0), ('ammo_crate', (-26, -60, 0), 0), ('shell_105', (12, -54, 2.6), 0), ('rocket_122', (12, -74, 4.0), 0)], ((-120, -60, 64), (0, -5, 16), 60), ((-46, -112, 40), (-8, -52, 8), 48)),
}


def assembly(key, old, lod=0):
    if old and key == 'm63': key = 'm2'          # the M63 mount is new: before = the old gun on the old tripod
    return [moved(load(n, old, 0, lod), ry(p), t) for n, t, p in SETS[key][0]]


def font(n):
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', r'C:\Windows\Fonts\arialbd.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, n)
    return ImageFont.load_default()


def near_cut(it, eye, f, near):
    """the item cut by the camera's near plane, as the game does (long triangles that reach behind the eye keep their front part)"""
    m, uv, b = it; m = m.copy(); d = (m.V - eye) @ f - near; s = d[m.F] > 0; n = s.sum(1); F = [m.F[n == 3]]; A = [m.V, m.N, uv]; new = [[], [], []]; k = len(m.V)
    for t, q in zip(m.F[(n == 1) | (n == 2)], s[(n == 1) | (n == 2)]):
        poly = []
        for i in range(3):
            a, c = t[i], t[(i + 1) % 3]
            if q[i]: poly.append(a)
            if q[i] != q[(i + 1) % 3]:
                w = d[a] / (d[a] - d[c]); poly.append(k); k += 1
                for o, src in zip(new, A): o.append(src[a] * (1 - w) + src[c] * w)
        F.append(np.array([[poly[0], poly[i], poly[i + 1]] for i in range(1, len(poly) - 1)]))
    m.F = np.concatenate(F); V, N, U = [np.concatenate([x, np.array(o).reshape(-1, x.shape[1])]) for x, o in zip(A, new)]; m.V, m.N = V, N; return m, U, b


# what the gunner sees in the game (src/50_mounted.js): set -> pintle height, camBack, camUp of CONFIG.GAME.MOUNT_GEOM, then the camBack this report suggests
EYE = {'m2': (30.0, 46.0, 16.0, 51.0), 'm63': (62.9, 46.0, 16.0, 51.0), 'dshk': (58.0, 42.0, 14.0, 56.0), 'quad50': (66.0, 42.0, 14.0, 42.0)}


def eye_view(key, back, pitch, W=640, H=360, light='sun', near=8.0):
    """the script's camera: camBack behind and camUp over the pintle along the view, CS2's 90 degrees (4:3) at 16:9, the bore on the view direction"""
    piv, _, up, _ = EYE[key]; a = math.radians(pitch); f = np.array([math.cos(a), 0, math.sin(a)]); e = np.array([0, 0, piv + up]) - f * back
    it = [near_cut(moved(load(n), ry(-pitch if n.endswith('_gun') else p), t), e, f, near) for n, t, p in SETS[key][0]]
    return render(it, e, e + f * 100, W, H, 2 * math.degrees(math.atan(0.75 * 16 / 9)), light, ground=0.0)


def eye_sheet(out, W=640, H=360):
    im = Image.new('RGB', (W * 3, (H + 22) * len(EYE)), (24, 24, 24)); d = ImageDraw.Draw(im); f = font(13)
    for r, key in enumerate(EYE):
        _, b0, up, b1 = EYE[key]
        for c, (b, p) in enumerate(((b0, 0), (b1, 0), (b1, 20))):
            x, y = c * W, r * (H + 22); im.paste(Image.fromarray(eye_view(key, b, p)), (x, y + 22)); d.text((x + 6, y + 4), '%s  camBack %d camUp %d, %d up%s' % (key, b, up, p, '  (script now)' if c == 0 else '  (suggested)' if b1 != b0 else ''), fill=(255, 190, 120) if c == 0 else (150, 230, 150), font=f)
    im.save(out, quality=90)


def sheet(key, out, W=480, H=330):
    """before (top of each pair) and after: player's eye, close, 3/4, side; then 5 m, 20 m, and close and 3/4 under cloud"""
    A = {o: assembly(key, o) for o in (True, False)}; P = np.concatenate([i[0].V for i in A[True] + A[False]]); lo, hi = P.min(0), P.max(0); _, ey, cl = SETS[key]; fp = key in ('m60', 'pk'); g = 0.0
    V1 = [("player's eye", ey, 'sun'), ('close', cl, 'sun'), ('3/4', view('34', lo, hi), 'sun'), ('side', view('side', lo, hi), 'sun')]; V2 = [('5 m', view('5m', lo, hi), 'sun'), ('20 m, 3x zoom', view('20m', lo, hi), 'sun'), ('close, overcast', cl, 'cloud'), ('3/4 rear, overcast', view('34b', lo, hi), 'cloud')]
    im = Image.new('RGB', (W * 4, (H + 22) * 4), (24, 24, 24)); d = ImageDraw.Draw(im); f = font(13)
    for r, (vs, old) in enumerate(((V1, True), (V1, False), (V2, True), (V2, False))):
        for c, (nm, (e, t, fo), li) in enumerate(vs):
            im.paste(Image.fromarray(render(A[old], e, t, W, H, fo, li, ground=False if fp and nm != '20 m' else g)), (c * W, r * (H + 22) + 22)); d.text((c * W + 6, r * (H + 22) + 4), ('BEFORE  ' if old else 'AFTER  ') + nm, fill=(255, 190, 120) if old else (150, 230, 150), font=f)
    im.save(out, quality=90)


def lod_sheet(out, W=400, H=250):
    """each model's four LODs, large, then at the distance where the next one takes over (1080p pixels)"""
    ks = list(SETS)[:8]; im = Image.new('RGB', (W * 4, (H + 20) * len(ks)), (24, 24, 24)); d = ImageDraw.Draw(im); f = font(12)
    for r, key in enumerate(ks):
        for l in range(4):
            A = assembly(key, False, l); P = np.concatenate([i[0].V for i in A]); lo, hi = P.min(0), P.max(0); e, t, fo = view('34', lo, hi); a = render(A, e, t, W, H, fo, 'sun', ground=False)
            dist = (650, 1580, 3460, 3460)[l] if l < 3 else 3460; q = (t - e) / np.linalg.norm(t - e); w = 120; b = render(A, t - q * dist, t, w, 76, 2 * math.degrees(math.atan(math.tan(math.radians(53.13)) * w / 1920)), 'sun', ground=False)
            im.paste(Image.fromarray(a), (l * W, r * (H + 20) + 20)); im.paste(Image.fromarray(b), (l * W + W - w, r * (H + 20) + 20 + H - 76)); d.text((l * W + 6, r * (H + 20) + 3), '%s LOD%d  %d tris  (inset: 1080p at %d u)' % (key, l, sum(len(i[0].F) for i in A), dist), fill=(220, 220, 220), font=f)
    im.save(out, quality=88)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == 'sheet':        # guns_review.py sheet <out dir> [sets ...]
        for k_ in a[2:] or list(SETS): sheet(k_, os.path.join(a[1], k_ + '.jpg')); print(k_)
    elif len(a) == 2 and a[0] == 'lods': lod_sheet(a[1])
    elif len(a) == 2 and a[0] == 'eye': eye_sheet(a[1])
    elif len(a) >= 6 and a[0] == 'shot':       # shot <set or prop> <out.png> <eye x,y,z> <target x,y,z> <fov> [--old] [--cloud] [--debug] [--lod n] [--pitch deg]
        k_ = a[1]; o_ = '--old' in a; l_ = int(a[a.index('--lod') + 1]) if '--lod' in a else 0; p3 = lambda t: [float(v) for v in t.split(',')]
        if '--pitch' in a and k_ in SETS: SETS[k_] = ([(n, t, -float(a[a.index('--pitch') + 1]) if n.endswith(('_gun', '_rail', 'rocket_122')) else p) for n, t, p in SETS[k_][0]],) + SETS[k_][1:]
        A_ = assembly(k_, o_, l_) if k_ in SETS else [load(k_, o_, 0, l_)]
        Image.fromarray(render(A_, p3(a[3]), p3(a[4]), 1000, 680, float(a[5]), 'cloud' if '--cloud' in a else 'sun', debug='--debug' in a, ground=0.0 if k_ in SETS or A_[0][0].V[:, 2].min() > -3 else False)).save(a[2])
    else: print(__doc__)
