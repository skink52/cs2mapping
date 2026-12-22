"""Software renderer and contact sheets of the mg_coldfront guns and launchers (renderer from mg_monsoon's guns_review.py; needs numba).
usage: python review.py eye|sheet|lods|wire|hold|shot ... (see main). AA_TEX=512 / 1024 bakes smaller for quick looks. AI-generated (Claude) for skink52.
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
    k = 0.5 * W / math.tan(math.radians(fov) / 2); iz = np.where(z > 0.2, 1 / np.maximum(z, 1e-6), -1); return np.stack([W / 2 + k * x * iz, H / 2 - k * y * iz, iz], -1)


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
        n1 = fbm(X[g, 0] * 0.02, X[g, 1] * 0.02, 0 * X[g, 0], 4, seed=5); n2 = fbm(X[g, 0] * 0.35, X[g, 1] * 0.35, 0 * X[g, 0], 4, seed=6); col[g] = np.array([0.36, 0.345, 0.29]) * (1 + 0.22 * n1 + 0.22 * n2)[:, None]; ro[g] = 0.9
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


import core
from models import MODELS
import geo

TEX = int(os.environ.get('AA_TEX', 0))
_A = {}
ry = lambda d: geo.rot('y', d); rz = lambda d: geo.rot('z', d)


def item(model, part, lod=0):
    D = MODELS[model]; t = D['parts'][part]['tex']
    if (model, t) not in _A: _A[model, t] = core.atlas(D, t, min(TEX, D['tex'][t]) if TEX else None)
    a = _A[model, t]; L = core.lods(D['parts'][part]); l = min(lod, len(L) - 1); return L[l], a['uv'][part][l], a['maps']


def moved(it, R=None, t=(0, 0, 0)):
    m = it[0].copy(); m.transform(R, t); return (m, it[1], it[2])


def posed(model, pitch=0.0, yaw=0.0, lod=0, parts=None):
    """an AA gun with its barrels at pitch (degrees up) and yaw"""
    out = []
    for n, p in MODELS[model]['parts'].items():
        if n.startswith('wreck') or (parts and n not in parts): continue
        el = pitch if 'guns' in (n, p.get('follow')) else 0.0; y = 0.0 if n == 'base' else yaw; out.append(moved(item(model, n, lod), rz(y) @ ry(-el), p['pivot']))
    return out


def near_cut(it, eye, f, near):
    """the item cut by the camera's near plane, as the game does"""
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


HFOV = 2 * math.degrees(math.atan(0.75 * 16 / 9))          # CS2: 90 degrees at 4:3


def gunner(model, pitch, back=30.0, up=24.0, W=960, H=540, light='sun', near=4.0, fov=HFOV):
    """the script's camera: back behind and up above the trunnions in the gun's own frame"""
    a = math.radians(pitch); f = np.array([math.cos(a), 0, math.sin(a)]); u = np.array([-math.sin(a), 0, math.cos(a)]); piv = np.array(MODELS[model]['parts']['guns']['pivot'], float); e = piv - f * back + u * up
    return render([near_cut(i, e, f, near) for i in posed(model, pitch)], e, e + f * 100, W, H, fov, light, ground=0.0)


def font(n): return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', n) if os.path.exists('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') else ImageFont.load_default()


_JOBS = []


def _run(i): t, f = _JOBS[i]; return t, f()


def tiles_(jobs):
    """draw [(title, function)] on all cores; the bakes are loaded before the fork"""
    import multiprocessing as mp, numba
    global _JOBS; _JOBS = jobs; numba.set_num_threads(1)
    with mp.get_context('fork').Pool(min(4, os.cpu_count())) as p: return p.map(_run, range(len(jobs)), chunksize=1)


def warm(*models):
    """bake what is missing, one process an atlas"""
    import multiprocessing as mp
    js = [(m, t) for m in models for t in MODELS[m]['tex']]
    with mp.get_context('fork').Pool(min(4, os.cpu_count())) as p: p.map(_warm, js, chunksize=1)
    for m, t in js: _warm((m, t), True)


def _warm(j, keep=False):
    D = MODELS[j[0]]; a = core.atlas(D, j[1], min(TEX, D['tex'][j[1]]) if TEX else None)
    if keep: _A[j] = a


def grid(tiles, cols, out, note=''):
    """tiles: [(title, image)] -> one sheet; saved as PNG, made smaller when over 1.5 MB"""
    H, W = tiles[0][1].shape[:2]; rows = -(-len(tiles) // cols); im = Image.new('RGB', (W * cols, (H + 20) * rows), (24, 24, 24)); d = ImageDraw.Draw(im); f = font(12)
    for i, (t, a) in enumerate(tiles): x, y = (i % cols) * W, (i // cols) * (H + 20); im.paste(Image.fromarray(a), (x, y + 20)); d.text((x + 6, y + 3), t, fill=(230, 220, 170), font=f)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); im.save(out, optimize=True)
    while os.path.getsize(out) > 1.45e6: im = im.resize((int(im.size[0] * 0.92), int(im.size[1] * 0.92)), Image.LANCZOS); im.save(out, optimize=True)
    print(out, os.path.getsize(out) // 1024, 'kB')


def fit(its):
    P = np.concatenate([i[0].V for i in its]); return P.min(0), P.max(0)


def around(its, az, el, W, H, fov=32, light='sun', k=1.0, at=None, ground=0.0, **kw):
    lo, hi = fit(its); c = (lo + hi) / 2 if at is None else np.asarray(at, float); r = np.linalg.norm(hi - lo) / 2 * k; d = r / math.sin(math.radians(fov) / 2) * 0.86; a, e = math.radians(az), math.radians(el)
    return render(its, c + d * np.array([math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)]), c, W, H, fov, light, ground=ground, **kw)


def stand(its, az, dist, W, H, fov=60, at=(0, 0, 42), light='sun'):
    """a standing player's look: eye 64 u high"""
    a = math.radians(az); return render(its, (at[0] + dist * math.cos(a), at[1] + dist * math.sin(a), 64.0), at, W, H, fov, light, ground=0.0)


def hold(model, eye, look, part='tube', W=960, H=540, light='sun', fov=HFOV * 0.84, near=1.0, tilt=(0, 0, 0)):
    """first person: the eye in the launcher's own frame (+x along the bore), at Counter-Strike's view-model angle"""
    e = np.array(eye, float); f = np.asarray(look, float) - e; f /= np.linalg.norm(f); return render([near_cut(item(model, part), e, f, near)], e, e + f * 100, W, H, fov, light, ground=-70.0)


HOLD = {'cf_at_w': ((-2.6, 1.5, 8.35), (100, 1.5, 8.35)), 'cf_at_e': ((-13.0, 2.25, 7.45), (100, 2.25, 7.45)), 'cf_aa_msl_w': ((-6.6, 1.78, 8.75), (100, 1.78, 8.75)), 'cf_aa_msl_e': ((-3.0, 1.65, 8.8), (100, 1.65, 8.8))}          # eye behind the sight
HIP = ((-14.0, 5.6, 11.4), (90, 11.0, 2.5))          # carried low on the right, like the stock shotguns


def tube_quick(model, out, W=640, H=430):
    warm(model); r = 'rocket' if 'at_' in model else 'missile'; A = [item(model, 'tube')]; E = [item(model, 'empty')]; Q = [item(model, r)]; lk = dict(ground=False)
    grid(tiles_([('carried, first person', lambda: hold(model, *HIP, W=W, H=H)), ('shouldered, eye at the sight', lambda: hold(model, *HOLD[model], W=W, H=H)), ('carried, overcast', lambda: hold(model, *HIP, W=W, H=H, light='cloud')), ('empty, carried', lambda: hold(model, *HIP, part='empty', W=W, H=H)),
          ('left', lambda: around(A, 90, 5, W, H, k=1.12, **lk)), ('right', lambda: around(A, -90, 5, W, H, k=1.12, **lk)), ('front 3/4', lambda: around(A, 48, 18, W, H, k=1.0, **lk)), ('rear 3/4', lambda: around(A, 140, 22, W, H, k=1.0, **lk)),
          ('grip, close', lambda: render(A, (-10, 21, 10), (-0.5, 0, 3.4), W, H, 55, ground=False)), ('grip, right', lambda: render(A, (13, -20, 8), (0.5, 0, 3.4), W, H, 55, ground=False)), (r, lambda: around(Q, 130, 14, W, H, k=1.05, **lk)), (r + ', front', lambda: around(Q, 40, 14, W, H, k=1.05, **lk))]), 4, out)


def rack_items(n4=('cf_at_w', 'cf_at_e', 'cf_aa_msl_w', 'cf_aa_msl_e'), lod=0):
    import tubes
    o = [item('cf_rack', 'rack', lod)]
    for i, n in enumerate(n4):
        if n: t, M_ = tubes.slot_pose(MODELS[n]['key'], i); o.append(moved(item(n, 'racked', lod), M_, t))
    return o


def rack_quick(out, W=640, H=560):
    warm('cf_rack', 'cf_at_w', 'cf_at_e', 'cf_aa_msl_w', 'cf_aa_msl_e'); A = rack_items(); B = rack_items(('cf_at_e',) * 3 + (None,)); C = [item('cf_rack', 'rack')]
    grid(tiles_([('all four kinds', lambda: around(A, 25, 12, W, H, ground=0.0)), ('side', lambda: around(A, 92, 6, W, H, ground=0.0)), ('back', lambda: around(A, 205, 14, W, H, ground=0.0)), ('three rockets, standing 70 u', lambda: stand(B, 12, 75, W, H, at=(0, 0, 30))), ('empty rack', lambda: around(C, 30, 14, W, H, ground=0.0)), ('close', lambda: render(A, (46, 18, 58), (0, 4, 34), W, H, 55, 'cloud', ground=0.0))]), 3, out)


def aa_quick(model, out, W=640, H=430):
    warm(model); A = posed(model, 0); B = posed(model, 45, 20); C = posed(model, 85)
    grid(tiles_([('gunner 0', lambda: gunner(model, 0, W=W, H=H)), ('gunner 45', lambda: gunner(model, 45, W=W, H=H)), ('front 3/4', lambda: around(A, 40, 16, W, H)), ('rear 3/4', lambda: around(A, 212, 22, W, H)), ('side', lambda: around(A, 90, 4, W, H)), ('front', lambda: around(A, 0, 6, W, H, k=0.8)),
          ('rear', lambda: around(A, 180, 10, W, H, k=0.8)), ('top', lambda: around(A, 180, 88, W, H)), ('standing 90 u, left rear', lambda: stand(A, 140, 90, W, H)), ('standing 80 u, right', lambda: stand(A, 250, 80, W, H, light='cloud')), ('45 deg, yaw 20', lambda: around(B, 60, 12, W, H)), ('85 deg', lambda: around(C, 115, 10, W, H))]), 4, out)


CLOSE = {'cf_aa_w': [('breeches and belt, 45 u', (-34, 40, 84), (-8, 6, 62), 50, 'sun'), ('box, belt, label, 60 u', (16, 92, 74), (-6, 26, 50), 52, 'sun'), ('controls and seat, 55 u', (-66, 34, 64), (-24, 4, 32), 55, 'cloud'), ('power unit, 60 u', (78, -34, 52), (14, 0, 36), 48, 'sun'), ('muzzles, 30 u', (104, 22, 66), (80, 0, 60), 40, 'sun'), ('leg and jack, 60 u', (84, 40, 40), (42, 0, 9), 45, 'cloud')],
         'cf_aa_e': [('breeches and belt, 45 u', (-36, 40, 84), (-8, 8, 62), 50, 'sun'), ('box and label, 55 u', (-8, 84, 66), (-6, 20, 56), 45, 'sun'), ('handwheels and seats, 55 u', (-70, 42, 66), (-26, 10, 36), 55, 'cloud'), ('cheeks and gear, 60 u', (64, -36, 50), (4, 0, 42), 48, 'sun'), ('flash hiders, 30 u', (108, 24, 66), (82, 0, 60), 42, 'sun'), ('wheel and jack, 60 u', (30, 96, 40), (4, 36, 10), 45, 'cloud')]}


def close(model, out, W=800, H=520):
    warm(model); A = posed(model, 0); C = posed(model, 0)
    grid(tiles_([(n, (lambda e=e, t=t, f=f, li=li: render(A, e, t, W, H, f, li, ground=0.0))) for n, e, t, f, li in CLOSE[model]]), 3, out)


def eye(out, W=960, H=540):
    """the gunner's view of both guns through the script's camera, 16:9"""
    warm('cf_aa_w', 'cf_aa_e'); grid(tiles_([('%s  %d degrees up, %s' % (m, p, li), (lambda m=m, p=p, li=li: gunner(m, p, W=W, H=H, light=li))) for m in ('cf_aa_w', 'cf_aa_e') for p, li in ((8, 'sun'), (50, 'cloud'))]), 2, out)


TUBES = ('cf_at_w', 'cf_at_e', 'cf_aa_msl_w', 'cf_aa_msl_e')


def first(out, W=960, H=540):
    """all four launchers in first person: at the sight, and carried"""
    warm(*TUBES); grid(tiles_([('%s, %s' % (m, n), (lambda m=m, e=e: hold(m, *e, W=W, H=H))) for m in TUBES for n, e in (('eye at the sight', HOLD[m]), ('carried low right', HIP))]), 2, out)


def wire(its, az, el, W, H, k=1.0):
    """hidden-line wireframe"""
    P = np.concatenate([m.V[m.F] for m, _, _ in its]); lo, hi = P.min((0, 1)), P.max((0, 1)); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) * 0.62 * k; a, e = math.radians(az), math.radians(el); d = np.array([math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)]); s = 2
    fid, _, bc = draw(P, W * s, H * s, c + d * r * 3, c, ortho=r * 2 * W / H * 0.72); S = project(P, c + d * r * 3, c, W * s, H * s, 0, r * 2 * W / H * 0.72)[..., :2]; im = np.full((H * s, W * s, 3), 236, np.uint8); hit = fid >= 0; f = fid[hit]; q = S[f]; w = bc[hit]
    n = np.cross(P[f, 1] - P[f, 0], P[f, 2] - P[f, 0]); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12; sh = 150 + 70 * np.abs(n @ d); ar = np.abs((q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 2, 0] - q[:, 0, 0]) * (q[:, 1, 1] - q[:, 0, 1])); dist = np.min([w[:, i] * ar / (np.linalg.norm(q[:, (i + 1) % 3] - q[:, (i + 2) % 3], axis=1) + 1e-9) for i in range(3)], 0)
    im[hit] = np.where((dist < 0.75)[:, None], 30, sh[:, None]).astype(np.uint8); return im.reshape(H, s, W, s, 3).mean((1, 3)).astype(np.uint8)


def lods(out, W=480, H=330):
    """every LOD large, with an inset of its size on a 1080p screen at the distance where the next one takes over; and its wireframe"""
    warm('cf_aa_w', 'cf_aa_e', 'cf_at_e', 'cf_aa_msl_w'); J = []
    def big(its, dist, sky):
        a = around(its, 40, 14, W, H, k=0.85, ground=False).copy(); lo, hi = fit(its); c = (lo + hi) / 2; d = np.array([0.74, 0.62, 0.24]); d /= np.linalg.norm(d); w = 132; b = render(its, c + d * dist, c, w, 84, 2 * math.degrees(math.atan(math.tan(math.radians(HFOV / 2)) * w / 1920)), 'sun', ground=False); a[-84:, -w:] = b; return a
    for m, ds in (('cf_aa_w', (650, 1580, 3460, 5000)), ('cf_aa_e', (650, 1580, 3460, 5000))):
        for l in range(4): its = posed(m, 12, 0, l); J += [('%s LOD%d  %d triangles, inset at %d u' % (m, l, sum(len(i[0].F) for i in its), ds[l]), (lambda its=its, x=ds[l]: big(its, x, 0)))]
        for l in range(4): its = posed(m, 12, 0, l); J += [('wireframe LOD%d' % l, (lambda its=its: wire(its, 40, 14, W, H)))]
    grid(tiles_(J), 4, out); J = []
    for m in ('cf_at_e', 'cf_aa_msl_w'):
        for l, x in enumerate((320, 890, 2000)): its = [item(m, 'tube', l)]; J += [('%s LOD%d  %d triangles, inset at %d u' % (m, l, len(its[0][0].F), x), (lambda its=its, x=x: big(its, x, 0)))]
        for l in range(3): its = [item(m, 'tube', l)]; J += [('wireframe LOD%d' % l, (lambda its=its: wire(its, 40, 14, W, H)))]
    grid(tiles_(J), 3, out.replace('.png', '_tubes.png'))


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'aa': aa_quick(a[1], a[2])
    elif a[0] == 'tube': tube_quick(a[1], a[2])
    elif a[0] == 'rack': rack_quick(a[1])
    elif a[0] == 'close': close(a[1], a[2])
    elif a[0] == 'eye': eye(a[1])
    elif a[0] == 'first': first(a[1])
    elif a[0] == 'lods': lods(a[1])
    elif a[0] == 'wreck':
        warm('cf_aa_w', 'cf_aa_e'); X, Y = [item('cf_aa_w', 'wreck')], [item('cf_aa_e', 'wreck')]
        grid(tiles_([(n + ' ' + v, (lambda A=A, az=az, el=el, li=li: around(A, az, el, 640, 430, k=0.85, light=li, ground=0.0))) for n, A in (('west', X), ('east', Y)) for v, az, el, li in (('front', 50, 14, 'sun'), ('rear', 215, 18, 'sun'), ('side, overcast', 110, 8, 'cloud'))]), 3, a[1])
    elif a[0] == 'tris':
        for m in a[1:] or MODELS: t = core.tris(MODELS[m]); print(m, t, 'total', [sum(v[min(i, len(v) - 1)] for n, v in t.items() if not n.startswith('wreck')) for i in range(4)])
    elif a[0] == 'cost':          # cost <model>: the kit calls that spend most LOD0 triangles
        import gunkit, traceback, collections
        o = gunkit.Kit.emit; cost = collections.Counter(); here = os.path.dirname(os.path.abspath(__file__))
        def emit(k, pc, upto=None, share=None):
            n = len(k.F); o(k, pc, upto, share)
            if len(k.F) > n: f = [x for x in traceback.extract_stack() if x.filename.startswith(here) and os.path.basename(x.filename) not in ('gunkit.py', 'review.py', 'core.py')]; cost[' < '.join('%s:%d' % (x.name, x.lineno) for x in f[-1:-3:-1])] += len(k.F[-1])
        gunkit.Kit.emit = emit
        for n, p in MODELS[a[1]]['parts'].items():
            cost.clear(); k = gunkit.Kit(int(a[2]) if len(a) > 2 else 0, p['drop']); p['fn'](k); print(n, sum(cost.values()), ' | '.join('%s %d' % q for q in cost.most_common(22)))
    elif a[0] == 'shot':          # shot <model> <out.png> <eye> <target> <fov> [--pitch d] [--yaw d] [--cloud] [--debug] [--lod n] [--parts a,b]
        g = lambda k, d: a[a.index(k) + 1] if k in a else d; p3 = lambda t: [float(v) for v in t.split(',')]; its = posed(a[1], float(g('--pitch', 0)), float(g('--yaw', 0)), int(g('--lod', 0)), g('--parts', '') and g('--parts', '').split(','))
        Image.fromarray(render(its, p3(a[3]), p3(a[4]), 1100, 740, float(a[5]), 'cloud' if '--cloud' in a else 'sun', debug='--debug' in a, ground=False if '--noground' in a else 0.0)).save(a[2])
