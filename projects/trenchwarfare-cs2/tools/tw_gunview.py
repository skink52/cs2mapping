"""Fast software renderer for the mortars, field gun and ammunition (numba): sun shadow, sky and ground light, metal reflections, supersampled.

usage: python tw_gunview.py shot <prop[+prop@x:y:z:yaw..]> <out.jpg> <eye x,y,z> <target x,y,z> <fov> [--cloud] [--lod n] [--clay]
       python tw_gunview.py sheet <prop> <out.jpg>        six sides and a three-quarter view
       python tw_gunview.py near <prop> <out.jpg>         the prop's close-ups (its spec's 'views')
       python tw_gunview.py lods <prop> <out.jpg>         every LOD at one distance, and the outlines on top of each other
Review tool only: nothing in the build imports it. TW_TEX=1024 bakes smaller. The renderer is mg_monsoon's guns_review.py. AI-generated (Claude) for skink52.
"""
import os, sys, math, hashlib, pickle, tempfile
import numpy as np
from numba import njit, prange
from PIL import Image, ImageDraw
import noise
from noise import fbm


@njit(parallel=True, cache=True, fastmath=False)
def _perlin(x, y, z, sx, sy, sz, P, Gr, out):
    for i in prange(len(x)):
        X = np.float32(x[i] + sx); Y = np.float32(y[i] + sy); Z = np.float32(z[i] + sz); xi, yi, zi = int(math.floor(X)), int(math.floor(Y)), int(math.floor(Z)); a, b, c = X - xi, Y - yi, Z - zi
        u, v, w = a * a * a * (a * (a * 6 - 15) + 10), b * b * b * (b * (b * 6 - 15) + 10), c * c * c * (c * (c * 6 - 15) + 10); r = 0.0
        for dz in range(2):
            for dy in range(2):
                for dx in range(2):
                    g = P[(P[(P[(xi + dx) & 255] + yi + dy) & 255] + zi + dz) & 255]
                    r += (Gr[g, 0] * (a - dx) + Gr[g, 1] * (b - dy) + Gr[g, 2] * (c - dz)) * (u if dx else 1 - u) * (v if dy else 1 - v) * (w if dz else 1 - w)
        out[i] = r * 1.6


def perlin(x, y, z, seed=0):
    """noise.perlin on all cores (same values to float precision): the review bakes only"""
    x, y, z = np.broadcast_arrays(*(np.asarray(q, np.float32) for q in (x, y, z))); sh = x.shape; x, y, z = (np.ascontiguousarray(q).ravel() for q in (x, y, z)); out = np.empty(len(x), np.float32)
    _perlin(x, y, z, np.float32(seed * 17.13), np.float32(seed * 31.71), np.float32(seed * 7.77), noise.PERM, noise.GRAD, out); return out.reshape(sh)


_slow = noise.perlin; noise.perlin = perlin


@njit(cache=True, nogil=True)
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
CACHE = os.environ.get('TW_GUNCACHE', os.path.join(tempfile.gettempdir(), 'tw_guncache')); _C = {}


def spec_of(name):
    import importlib
    for mod in ('p_mortars', 'p_fieldgun', 'p_ammo'):
        try: m = importlib.import_module(mod)
        except ModuleNotFoundError as e:
            if e.name != mod: raise
            continue
        if name in m.NAMES: return m.specs([name])[name]
    raise KeyError(name)


def load(name, lod=0, clay=False):
    import bake
    if name not in _C:
        s = spec_of(name); m0 = s['lods'][0]; size = int(os.environ.get('TW_TEX', 0)) or s['size']; here = os.path.dirname(os.path.abspath(__file__))
        key = b''.join(np.ascontiguousarray(np.round(a, 4)).tobytes() for a in (m0.V, m0.T, m0.F, m0.FC, m0.FP)) + repr([sorted((k, str(v)) for k, v in c.items()) for c in m0.charts + m0.parts]).encode() + open(os.path.join(here, 'tw_gunmat.py'), 'rb').read() + str(s.get('marks')).encode()
        p = os.path.join(CACHE, '%s_%d_%s.pkl' % (name, size, hashlib.md5(key).hexdigest()[:10])); os.makedirs(CACHE, exist_ok=True)
        if os.path.exists(p): b = pickle.load(open(p, 'rb'))
        else:
            b = bake.bake(m0, dict(s['shaders']), size=size, res=s.get('res'), ground=s.get('ground'), fill=0.8); b = {k: b[k].astype(np.float16) for k in ('color', 'normal', 'rough', 'ao', 'metal')}; pickle.dump(b, open(p, 'wb'))
        _C[name] = (s, {k: v.astype(np.float32) for k, v in b.items()}, bake.pack(m0.charts, size, 0.8)[1], size)
    s, b, rects, size = _C[name]; m = s['lods'][min(lod, len(s['lods']) - 1)]
    if clay: b = dict(b, color=np.full_like(b['color'], 0.55), normal=np.zeros_like(b['normal']) + [0, 0, 1], rough=np.full_like(b['rough'], 0.7), metal=np.zeros_like(b['metal']))
    return m, bake.atlas_uv(m, rects, size), b


def place(it, t=(0, 0, 0), yaw=0.0, R=None):
    a = math.radians(yaw); Q = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]); m = it[0].copy(); m.transform(Q if R is None else Q @ R, t); return m, it[1], it[2]


def scene(txt, lod=0, clay=False):
    out = []
    for q in txt.split('+'):
        n, _, p = q.partition('@'); v = [float(a) for a in p.split(':')] if p else [0, 0, 0, 0]; out.append(place(load(n, lod, clay), v[:3], v[3] if len(v) > 3 else 0))
    return out


def label(im, t):
    im = Image.fromarray(im); ImageDraw.Draw(im).text((8, 6), t, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0)); return im


def grid(ims, cols, out):
    w, h = ims[0].size; S = Image.new('RGB', (w * cols, h * ((len(ims) + cols - 1) // cols)))
    for i, q in enumerate(ims): S.paste(q, (i % cols * w, i // cols * h))
    S.save(out, quality=88)


SIDES = [('front', (1, 0.18, 0.10)), ('rear', (-1, -0.12, 0.12)), ('left', (0.02, 1, 0.06)), ('right', (-0.02, -1, 0.06)), ('top', (-0.02, 0.0, 1)), ('three-quarter front', (0.8, 0.75, 0.42)), ('three-quarter rear', (-0.75, 0.8, 0.5)), ('three-quarter rear, right', (-0.8, -0.7, 0.4))]


def par(jobs):
    """pictures of several views at once: jobs of (args, kwargs, text) for render()"""
    from multiprocessing.pool import ThreadPool
    with ThreadPool(min(4, os.cpu_count() or 1)) as p: return p.map(lambda j: label(render(*j[0], **j[1]), j[2]), jobs, 1)


def sheet(name, out, W=640, H=480):
    A = [load(name)]; m = A[0][0]; lo, hi = m.V.min(0), m.V.max(0); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) / 2; g = 0.0 if spec_of(name).get('ground') is not None else lo[2]
    grid(par([((A, c + np.array(d) / np.linalg.norm(d) * r * 2.75, c, W, H, 44, 'sun' if i % 2 == 0 else 'cloud'), dict(sun=(0.45, 0.6, 0.75), ground=g), t) for i, (t, d) in enumerate(SIDES)]), 2, out)


def near(name, out, W=900, H=620):
    A = [load(name)]; s = _C[name][0]; g = 0.0 if s.get('ground') is not None else A[0][0].V[:, 2].min()
    grid(par([((A, e, q, W, H, f, sky_), dict(sun=(-0.35, 0.65, 0.7), ground=g), '%s: %.0f u away, eye %.0f u up' % (t, np.linalg.norm(np.subtract(e, q)), e[2])) for t, e, q, f, sky_ in s['views']]), 2, out)


def lod_sheet(name, out, W=520, H=420):
    s = spec_of(name); m = s['lods'][0]; lo, hi = m.V.min(0), m.V.max(0); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) / 2; e = c + np.array([-0.8, 0.8, 0.35]) * r * 2.3; ims = []; F = []
    for l in range(len(s['lods'])):
        A = [load(name, l)]; ims.append(label(render(A, e, c, W, H, 40, 'cloud', ground=lo[2]), 'LOD%d  %d triangles' % (l, len(s['lods'][l].F)))); q = s['lods'][l]; F.append(draw(q.V[q.F], W, H, e, c, 40)[0] >= 0)
    for l in range(1, len(F)): print('%s LOD%d: outline differs from LOD%d in %.2f %% of its area' % (name, l, l - 1, 100 * (F[l] ^ F[l - 1]).sum() / F[0].sum()))
    grid(ims, len(ims), out)


if __name__ == '__main__':
    a = sys.argv[1:]; fl = [q for q in a if q.startswith('--')]; p3 = lambda t: [float(v) for v in t.split(',')]
    if a and a[0] == 'shot': l_ = int(a[a.index('--lod') + 1]) if '--lod' in a else 0; Image.fromarray(render(scene(a[1], l_, '--clay' in fl), p3(a[3]), p3(a[4]), 1000, 680, float(a[5]), 'cloud' if '--cloud' in fl else 'sun', sun=(-0.35, 0.65, 0.7), ground=0.0)).save(a[2], quality=90)
    elif a and a[0] in ('sheet', 'near', 'lods'): dict(sheet=sheet, near=near, lods=lod_sheet)[a[0]](a[1], a[2])
    else: print(__doc__)
