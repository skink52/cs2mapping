"""Painted marks of the tanks as thin overlays: stencils, plates, badges and small text with texels of their own (the tank's atlas has 5 to 6 a unit).

    marks = decalkit.build(MARKS, P, UV, maps, piv, skins)     P, UV, maps, piv as in build.py -> dict(mesh={part: [mesh for LOD0, LOD1]}, tex={skin: maps}, info=...)
    decalkit.stencils(MARKS, piv)                              the big marks (upto >= 2) as stencils for the tank's own atlas, LOD2 and further only
    decalkit.report(MARKS, marks, P, piv)                      [(fail or warn, text)] for check.py
    decalkit.write_vmat(out, rel, name, m, shared)             CS2 material of one skin (csgo_complex, blended, depth bias)

A mark is cut out of the part's own triangles, lifted LIFT along the normals and laid out by arc length, so it follows castings and tubes. What the tank wears shows on the
paint: chips, soot, dust, whitewash and shade are read from the tank's own maps under every texel. The contract of a mark is in METHOD.md; since then also art_winter (drawing for winter='repaint'),
soot=(right, up, strength) for the damaged skins, art_gold (drawing for a paint with `full`, tankpaint.py), brush (0..1: how ragged the green field of winter='keep' is), fresh (tone of that green, below 1 where it had no dust yet) field=(r, g, b), its colour from LOD2 on,
and hug=1: that field follows the outline of the paint, not its rectangle (a round sign).
Rendered with our own renderer only, never seen in CS2. AI-generated (Claude) for skink52.
"""
import os
import numpy as np
from PIL import Image
from scipy import ndimage
import tankpaint as TP

LIFT, REACH, RISE, GUT, MODE = 0.10, 3.0, 1.2, 4, 'blend'          # MODE 'test' = the fallback material; u over the paint; u the surface may fall away from the mark's plane or rise over it (bolts, welds); texels round a tile
MAX = (1200, 400)                                   # triangles of all overlays of a tank at LOD0, LOD1
ATLAS = {'hull': 'a'}                               # every other part is on atlas b
WASH = np.array([0.745, 0.745, 0.715])              # tankmat's whitewash
unit = lambda v: np.asarray(v, float) / np.linalg.norm(v)
step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


class Cut:          # one mark on one mesh: V, N, T (0..1 in the mark, v up), B (the tank's uv), each (n, 3, .); src = before flat ones became two triangles; base = on the main surface
    pass


def frame(n, up): n = unit(n); up = unit(np.asarray(up, float) - n * np.dot(up, n)); return np.stack([np.cross(up, n), up, n])


def heights(q, L):
    """height of triangles L (in the mark's frame) over the points q (k, 2): (k, t), nan beside them"""
    a, b, c = L[:, 0, :2], L[:, 1, :2], L[:, 2, :2]; d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]); d = np.where(np.abs(d) < 1e-9, np.nan, d)
    p = q[:, None] - a[None]; u = (p[..., 0] * (c - a)[:, 1] - p[..., 1] * (c - a)[:, 0]) / d; v = ((b - a)[:, 0] * p[..., 1] - (b - a)[:, 1] * p[..., 0]) / d
    z = L[:, 0, 2] + u * (L[:, 1, 2] - L[:, 0, 2]) + v * (L[:, 2, 2] - L[:, 0, 2]); return np.where((u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6), z, np.nan)


def grid(w, h, nx=24, ny=12, k=0.98): x, y = np.meshgrid((np.arange(nx) + 0.5) / nx - 0.5, (np.arange(ny) + 0.5) / ny - 0.5); return np.stack([x.ravel() * w, y.ravel() * h], 1) * k


def clip(poly):
    """polygon (k, 2 + attributes) against the unit square of its first two columns"""
    for i, s, o in ((0, 1, 0), (0, -1, 1), (1, 1, 0), (1, -1, 1)):
        if not len(poly): return poly
        d = o + s * poly[:, i]; e = np.roll(d, -1); q = np.roll(poly, -1, 0); out = []
        for a, b, x, y in zip(poly, q, d, e):
            if x >= 0: out.append(a)
            if (x > 0) != (y > 0) and x != y: out.append(a + (b - a) * x / (x - y))
        poly = np.array(out)
    return poly


def cut(m, uv, q, same=None, reach=REACH):
    """mark q cut out of mesh m (part's frame, uv = the tank's); None where there is no surface within reach, or none within 0.8 u of the point `same` (damaged: the clean plate)"""
    V, F, (w, h) = np.asarray(m.V, float), m.F, q['size']; o = np.asarray(q['at'], float); A = frame(q['n'], q['up']); g = grid(w, h); r = np.hypot(w, h) / 2 + 0.5
    c = V[F]; k = np.flatnonzero((c.min(1) < o + r + reach).all(1) & (c.max(1) > o - r - reach).all(1)); c = c[k]; id_ = m.ID[k]
    if not len(k): return None
    for turn in range(3):          # the plate's own normal and height take the place of the ones given
        L = (c - o) @ A.T; f = np.cross(L[:, 1] - L[:, 0], L[:, 2] - L[:, 0]); f /= np.linalg.norm(f, axis=1, keepdims=True) + 1e-12; ok = (f[:, 2] > 0.3) & (np.abs(L[..., 2]).min(1) < reach + RISE)
        z = np.where(ok, heights(np.zeros((1, 2)), L)[0], np.nan)
        if np.isnan(z).all(): return None
        z0 = z[np.nanargmin(np.abs(z))]; H = np.where(ok, heights(g, L), np.nan); H = np.where((H > z0 - reach) & (H < z0 + RISE), H, np.nan); on = ~np.isnan(H).all(1); top = np.nanargmax(np.where(np.isnan(H[on]), -1e9, H[on]), 1)
        ids, n = np.unique(id_[top], return_counts=True); base = ids[n.argmax()]; wide = ids[(n > 0.2 * n.sum()) | (ids == base)]; mine = np.isin(id_[top], wide)          # the surfaces the mark lies on, without bolts and beads
        if turn < 2: hz = np.nanmax(np.where(np.isin(id_, wide), np.where(np.isnan(z), -1e9, z), -1e9)); q1 = g[on][mine]; h1 = H[on][mine, top[mine]]; hz = hz if hz > -1e8 else np.linalg.lstsq(np.c_[q1, np.ones(len(q1))], h1, rcond=None)[0][2]; o = o + A[2] * hz; A = frame(f[top[mine]].mean(0) @ A, A[1])
    if same is not None and np.linalg.norm(o - same) > 0.8: return None
    lo = np.nanmin(H[on][mine, top[mine]]) - 0.8
    N = np.asarray(m.N, float)[F[k]]; B = (uv[F] if uv.ndim == 2 else uv.reshape(-1, 3, 2))[k]; T = L[..., :2].copy(); t = N @ A[:2].T; s = np.maximum(np.linalg.norm(t, axis=2, keepdims=True), 1e-6); phi = np.minimum(np.arctan2(s, N @ A[2][:, None]), 2.4)
    bend = t / s * ((T * t).sum(2, keepdims=True) / s) * (1 / np.sinc(phi / np.pi) - 1) * np.isin(id_, wide)[:, None, None]          # arc length along the bend, where the normals speak true
    i, n = np.unique(top[mine], return_counts=True); T = min((T, T + bend), key=lambda t: np.average(np.abs(stretch(L[i], t[i]) - 1).max(1), weights=n)) / (w, h) + 0.5
    out = []; use = np.flatnonzero(ok & (T.max(1) > 0).all(1) & (T.min(1) < 1).all(1) & (L[..., 2].max(1) > lo) & (L[..., 2].min(1) < RISE))
    for i in use:
        p = clip(np.hstack([T[i], c[i], N[i], B[i]]))
        if len(p) < 3: continue
        x = (p[:, 2:5] - o) @ A.T; pts = np.vstack([x[:, :2].mean(0), x[:, :2] * 0.7 + x[:, :2].mean(0) * 0.3]); z = np.append(x[:, 2].mean(), x[:, 2] * 0.7 + x[:, 2].mean() * 0.3)
        up = heights(pts, L[ok]); up = np.where((up > z[:, None] + 0.02) & (up < RISE), 1, 0).any(1)
        if up.all(): continue          # under a neighbour's skin
        out += [(p[[0, j, j + 1]], id_[i] in wide) for j in range(1, len(p) - 1) if np.linalg.norm(np.cross(x[j] - x[0], x[j + 1] - x[0])) > 2e-4]
    if not out: return None
    q_ = Cut(); a = np.array([x for x, _ in out]); q_.wide = np.array([b for _, b in out]); q_.T, q_.V, q_.N, q_.B = a[..., :2], a[..., 2:5], a[..., 5:8], a[..., 8:]; q_.src = (q_.T, q_.B); q_.A, q_.o = A, o
    x = (q_.V - o) @ A.T; f = np.cross(x[:, 1] - x[:, 0], x[:, 2] - x[:, 0]); ar = np.linalg.norm(f, axis=1) / 2; q_.area = ar; b = q_.wide; fn = f / (2 * ar[:, None]); q_.stretch = stretch(x, q_.T * (w, h))
    if np.abs(x[b][..., 2]).max() < 0.02 and fn[b, 2].min() > 0.9999 and ar[b].sum() > 0.999 * w * h:          # a flat plate: two triangles do
        P = np.array([[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]], float).reshape(2, 3, 2); v = np.dstack([(P - 0.5) * (w, h), np.zeros((2, 3))]) @ A + o; e = ~b
        q_.T, q_.V, q_.N = [np.concatenate([y, z[e]]) for y, z in ((P, q_.T), (v, q_.V), (np.broadcast_to(A[2], (2, 3, 3)), q_.N))]
    fn = np.cross(q_.V[:, 1] - q_.V[:, 0], q_.V[:, 2] - q_.V[:, 0]); fn /= np.linalg.norm(fn, axis=1, keepdims=True); n = q_.N / np.linalg.norm(q_.N, axis=2, keepdims=True); q_.N = n
    q_.P = q_.V + n * (LIFT + 0.05 * q.get('over', 0)) / np.maximum((n * fn[:, None]).sum(2), 0.5)[..., None]; return q_


def find(m, p, n):
    """for the art: the place and normal of the first surface met from outside at p, looking against n -> (at, n) to write into MARKS"""
    A = frame(n, (0, 0, 1) if abs(unit(n)[2]) < 0.9 else (1, 0, 0)); L = (np.asarray(m.V, float)[m.F] - p) @ A.T; z = heights(np.zeros((1, 2)), L)[0]; i = np.nanargmax(np.where(np.isnan(z), -1e9, z)); f = np.cross(L[i, 1] - L[i, 0], L[i, 2] - L[i, 0]) @ A
    return tuple((p + A[2] * z[i]).round(2)), tuple(unit(f).round(3))


def stretch(x, t):
    """largest and smallest scale from surface to picture, per triangle"""
    e1 = x[:, 1] - x[:, 0]; e2 = x[:, 2] - x[:, 0]; L = np.linalg.norm(e1, axis=1); a = e1 / L[:, None]; n = np.cross(e1, e2); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12; b = np.cross(n, a)
    X = np.zeros((len(x), 2, 2)); X[:, 0, 0] = L; X[:, 0, 1] = (e2 * a).sum(1); X[:, 1, 1] = (e2 * b).sum(1); T = np.stack([t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]], 2); return np.linalg.svd(T @ np.linalg.inv(X), compute_uv=False)


# ---------------------------------------------------------------- pictures
def raster(T, A, w, h):
    """attributes A (n, 3, k) of triangles T (0..1, v up) on a w x h picture (row 0 = top), and which texels they meet"""
    out = np.zeros((h, w, A.shape[2]), np.float32); hit = np.zeros((h, w), bool)
    for t, a in zip(T * (w, h), A):
        x0, y0 = np.maximum(np.floor(t.min(0) - 1).astype(int), 0); x1, y1 = np.minimum(np.ceil(t.max(0) + 1).astype(int), (w, h)); X, Y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        e, f = t[1] - t[0], t[2] - t[0]; d = e[0] * f[1] - e[1] * f[0]
        if abs(d) < 1e-9 or not X.size: continue
        u = ((X - t[0, 0]) * f[1] - (Y - t[0, 1]) * f[0]) / d; v = (e[0] * (Y - t[0, 1]) - e[1] * (X - t[0, 0])) / d; k = (u > -1e-3) & (v > -1e-3) & (u + v < 1 + 1e-3); y, x = h - 1 - np.arange(y0, y1)[:, None] + 0 * k, np.arange(x0, x1)[None] + 0 * k
        out[y[k], x[k]] = (a[0] + u[..., None] * (a[1] - a[0]) + v[..., None] * (a[2] - a[0]))[k]; hit[y[k], x[k]] = True
    return out, hit


def picture(q, w, h): a = np.asarray(q['art'](w * 2, h * 2), np.float32); a = a.reshape(h, 2, w, 2, 4); c = (a[..., :3] * a[..., 3:]).sum((1, 3)); s = a[..., 3:].sum((1, 3)); return np.dstack([np.where(s > 0.02, c / np.maximum(s, 1e-3), (c.sum((0, 1)) / max(s.sum(), 1e-3))[None, None]), s / 4])


def weathered(q, im, get, skins, seed, gold=None):
    """the mark in every skin. get(skin) = the tank's maps under each texel. winter: keep = the crew washed round it, faint, gone, repaint; dmg: keep, burnt, gone"""
    c0, a0 = im[..., :3], im[..., 3]; h, w = a0.shape; rs = np.random.RandomState(seed); px = w / q['size'][0]; out = {}; g = get(skins[0]); lum = lambda x: x.mean(2)
    nz = sum(k * ndimage.zoom(rs.rand(*(max(2, int(np.ceil(s / px / f)) + 2) for s in (h, w))), px * f, order=1)[:h, :w] for k, f in ((0.6, 1.6), (0.4, 0.45))); gp = get('plain'); dust = np.clip(lum(gp['color']) / max(np.median(lum(gp['color'])), 0.02) - 1, 0, 0.8)[..., None]          # dust is read from the plain paint: on a pattern every paler patch would pass for it
    for sk in skins:
        full = TP.FULL.get(sk.replace('_dmg', '')) is not None; c0, a0 = (im if not full or gold is None else gold)[..., :3], (im if not full or gold is None else gold)[..., 3]          # a paint like gold: signs stay, what has no enamel under it goes with the metal
        x = get(sk); c = c0 * (1 - 0.08) + 0.08 * gp['color']; c = c + (gp['color'] - c) * 0.6 * dust; a = a0 * (1 - (0.95 if not full else 0 if q['name'].startswith(TP.BARE) else 1) * step(0.20, 0.55, x['metal'])) * (1 - 0.85 * step(0.80 - 0.45 * q.get('wear', 0.25), 0.95 - 0.45 * q.get('wear', 0.25), nz)) * (1 - 0.35 * q.get('wear', 0.25) * nz); wi = q.get('winter', 'keep'); new = np.broadcast_to(np.array(q.get('repaint', 0.0)), c0.shape) if 'repaint' in q else c0; a1 = a0
        if 'dmg' in sk:          # how much the fight darkened the plate under each texel: that much the paint of the mark suffers too, and no more
            ref = get(sk.replace('_dmg', '')) if sk.replace('_dmg', '') in skins else g; k = np.clip(ndimage.gaussian_filter(lum(x['color']), 1) / np.maximum(ndimage.gaussian_filter(lum(ref['color']), 1), 0.02), 0.12, 1.1); hot = np.clip((0.92 - k) / 0.6, 0, 1)
            if 'soot' in q:          # (right, up, strength): smoke blown over the mark from the nearest hit, which lies that way
                u, v = np.meshgrid(np.linspace(-1, 1, w), np.linspace(1, -1, h)); so = q['soot'][2] * step(-0.9, 1.0, (u * q['soot'][0] + v * q['soot'][1]) + 0.9 * (nz - 0.5)); k = k * (1 - so); hot = np.maximum(hot, so)
            if q.get('dmg') == 'burnt': b = 1 - hot[..., None] * np.array([0.06, 0.12, 0.20]); z = 1 - (0.30 + 0.60 * hot) * step(0.60 - 0.22 * hot, 0.72 - 0.10 * hot, nz); c, new, a, a1 = c * b, new * b, a * z, a0 * z          # only the paint of the mark yellows and blisters, not what lies round it
        if 'winter' in sk:
            wash = get('winter') if 'winter' in skins else x; cov = np.clip(((wash['color'] - g['color']) @ (WASH - g['color'].mean((0, 1)))) / np.sum((WASH - g['color'].mean((0, 1))) ** 2), 0, 1); y, z = np.mgrid[0:h, 0:w]
            if wi == 'keep':          # an olive field with a brushed edge stays round the mark
                e = np.minimum(np.minimum(y, h - 1 - y), np.minimum(z, w - 1 - z)) / px; fld = step(0.0, 0.5, e - q.get('brush', 0.9) * nz + 0.35) * cov * 0.94
                if q.get('hug'): i = int(2 * px); m = ndimage.binary_closing(np.pad(a0 > 0.3, i), iterations=int(px)); fld = step(0.55, 0.15, ndimage.distance_transform_edt(~m)[i:i + h, i:i + w] / px + 0.6 * nz - 0.3) * step(-0.05, 0.40, e - 0.25 * nz) * cov * 0.94
                b = a + fld * (1 - a); c = (c * a[..., None] + g['color'] * q.get('fresh', 1.0) * (fld * (1 - a))[..., None]) / np.maximum(b, 1e-3)[..., None]; a = b
            elif wi == 'faint': a = a * (1 - 0.9 * step(0.15, 0.8, cov) * step(0.18, 0.5, nz))
            elif wi == 'gone': a = a * 0
            elif wi == 'repaint':
                if 'art_winter' in q:          # the mark brings its own drawing for the lime: the sign on a field of paint the crew left free
                    z = picture(dict(q, art=q['art_winter']), w, h); f = c / np.maximum(c0, 1e-3) if 'dmg' in sk and q.get('dmg') == 'burnt' else 1.0; new, a1 = z[..., :3] * f, z[..., 3]
                c, a = new * 0.96 + 0.04 * wash['color'], a1 * (1 - 0.6 * step(0.3, 0.6, x['metal']))
        if 'dmg' in sk:
            c = c * k[..., None]; a = a * (q.get('dmg') != 'gone')
        ro = 0.92 - 0.55 * q.get('gloss', 0.25); out[sk] = dict(color=np.clip(c, 0.01, 0.95), alpha=np.clip(a, 0, 1), rough=np.maximum(ro, 0.0 * a) * (1 - dust[..., 0] * 0.5) + 0.92 * dust[..., 0] * 0.5, ao=x['ao'])
    return out


def shelves(dims, W, H):
    x = y = row = 0; at = [None] * len(dims)
    for i in sorted(range(len(dims)), key=lambda i: (-dims[i][1], -dims[i][0])):
        w, h = dims[i][0] + 2 * GUT, dims[i][1] + 2 * GUT
        if x + w > W: x, y, row = 0, y + row, 0
        if w > W or y + h > H: return None
        at[i] = (x + GUT, y + GUT); x += w; row = max(row, h)
    return at


# ---------------------------------------------------------------- build
class Mesh:
    pass


def build(marks, P, UV, maps, piv, skins, sizes=((512, 512), (1024, 512), (1024, 1024), (2048, 1024))):
    """overlay meshes per part ('hull_dmg', 'turret_dmg': of the damaged body group) and one atlas a skin; maps None = meshes only"""
    cuts = {}
    for i, q in enumerate(marks):
        p = q['part']; d = p + '_dmg'
        for l in range(min(q.get('upto', 0), 1) + 1):
            c = cut(P[p][l], UV[p][l], q)
            if c is None: continue
            cuts[(i, p, l)] = c; e = cut(P[d][l], UV[d][l], q, c.o) if d in P and q.get('dmg') != 'gone' else None
            if e is not None and e.area[e.wide].sum() > 0.5 * c.area[c.wide].sum(): cuts[(i, d, l)] = e          # on torn sheet a mark goes when half its plate is gone
    k = 1.0
    while True:
        dims = [tuple(max(8, int(round(s * q['px'] * k))) for s in q['size']) for q in marks]; fit = [(z, a) for z in sizes for a in [shelves(dims, *z)] if a]
        if fit: break
        k *= 0.96
    (W, H), at = fit[0]; mesh = {}; tex = None
    for p in {p for _, p, _ in cuts}:
        mesh[p] = []
        for l in (0, 1):
            m = Mesh(); cs = [(i, cuts[(i, p, l)]) for i in range(len(marks)) if (i, p, l) in cuts]; mesh[p].append(m); cat = lambda f, n: np.vstack([f(i, c).reshape(-1, n) for i, c in cs] or [np.zeros((0, n))])
            m.V, m.N, m.UV = cat(lambda i, c: c.P, 3), cat(lambda i, c: c.N, 3), cat(lambda i, c: (c.T * [1, -1] + [0, 1]) * dims[i] / [W, H] + np.array(at[i]) / [W, H], 2); m.F = np.arange(len(m.V)).reshape(-1, 3); m.mark = np.repeat([i for i, _ in cs], [len(c.P) for _, c in cs]) if cs else np.zeros(0, int)
    if maps:
        tex = {s: dict(color=np.full((H, W, 3), 0.3, np.float32), alpha=np.zeros((H, W), np.float32), rough=np.full((H, W), 0.8, np.float32), ao=np.ones((H, W), np.float32)) for s in skins}
        for i, q in enumerate(marks):
            if (i, q['part'], 0) not in cuts: continue
            w, h = dims[i]; T, B = cuts[(i, q['part'], 0)].src; uv, hit = raster(T, B, w, h); j = ndimage.distance_transform_edt(~hit, return_indices=True)[1]; uv = uv[j[0], j[1]]; at_ = maps[ATLAS.get(q['part'], 'b')]
            def get(sk, uv=uv, at_=at_, c={}):
                sk = sk if sk in at_ else skins[0]
                if (i, sk) not in c: z = at_[sk]['ao'].shape[0]; yx = [uv[..., 1] * z - 0.5, uv[..., 0] * z - 0.5]; s = lambda a: ndimage.map_coordinates(a.astype(np.float32) / 255, yx, order=1, mode='nearest'); c[(i, sk)] = {n: np.dstack([s(at_[sk][n][..., e]) for e in range(3)]) if n == 'color' else s(at_[sk][n]) for n in ('color', 'metal', 'ao')}
                return c[(i, sk)]
            for s, m in weathered(q, picture(q, w, h), get, skins, i, picture(dict(q, art=q['art_gold']), w, h) if 'art_gold' in q else None).items():
                x, y = at[i]
                for n, v in m.items(): tex[s][n][y - GUT:y + h + GUT, x - GUT:x + w + GUT] = np.pad(v, [(GUT, GUT)] * 2 + [(0, 0)] * (v.ndim - 2), 'edge')
        tex = {s: {n: (v * 255 + 0.5).clip(0, 255).astype(np.uint8) for n, v in m.items()} for s, m in tex.items()}
    n = [sum(len(mesh[p][l].F) for p in mesh if not p.endswith('_dmg')) for l in (0, 1)]; return dict(mesh=mesh, tex=tex, cuts=cuts, info=dict(tris=n, atlas=[W, H], px=round(k, 3), used=round(sum(a * b for a, b in dims) / (W * H), 2)))


def stencils(marks, piv, first=2):
    """marks that outlive the overlay, for bake_atlas: up to three colours each, assembled frame; first = the first LOD that gets them (build.py leaves the others clean)"""
    out = []
    for q in marks:
        if q.get('upto', 0) < first: continue
        A = frame(q['n'], q['up']); w, h = q['size']; o = np.asarray(q['at'], float) + piv[q['part']] - A[0] * w / 2 - A[1] * h / 2; wi = q.get('winter', 'keep')
        if first and wi == 'repaint' and 'art_winter' in q and 'repaint' in q:          # its own drawing over the lime; laid with no strength on the green skin
            im = picture(dict(q, art=q['art_winter']), max(8, int(w * 16)), max(8, int(h * 16))); red = np.abs(im[..., :3] - np.array(q['repaint'])).max(2) < 0.2; out += [dict(o=o, u=A[0] * w, v=A[1] * h, img=(im[..., 3] * m_).astype(np.float32), color=c_, winter=c_, alpha=0.0, t=REACH, first=first, last=q['upto'], part=q['part']) for m_, c_ in ((np.ones_like(red), tuple(WASH)), (red, tuple(q['repaint'])))]
        if first and wi == 'keep' and 'field' in q: out.append(dict(o=o, u=A[0] * w, v=A[1] * h, img=np.ones((8, 8), np.float32), color=q['field'], winter=q['field'], alpha=0.0, t=REACH, first=first, last=q['upto'], part=q['part']))          # the field the brooms left free, in the tank's colour
        im = picture(q, max(8, int(w * 16)), max(8, int(h * 16))); a = im[..., 3]
        p = Image.fromarray((im[..., :3].clip(0, 1) * 255).astype(np.uint8)).quantize(3, kmeans=2); ix = np.asarray(p); pal = np.array(p.getpalette(), float).reshape(-1, 3)[:3] / 255
        for i in range(len(pal)):
            if (a * (ix == i)).sum() > 0.03 * a.sum(): out.append(dict(o=o, u=A[0] * w, v=A[1] * h, img=(a * (ix == i)).astype(np.float32), color=tuple(pal[i]), t=REACH, first=first, last=q['upto'], part=q['part'], **({'winter': tuple(q.get('repaint', pal[i]))} if wi == 'keep' or wi == 'repaint' and not (first and 'art_winter' in q and 'repaint' in q) else {})))
    return out


def first_lod(s, marks, piv):
    """first LOD that bakes one of the tank's own STENCILS: 0, or 2 where a mark of the overlay lies on it, or never if that mark is baked too"""
    p = np.asarray(s['o'], float) + np.asarray(s['u']) / 2 + np.asarray(s['v']) / 2; on = [q for q in marks if (np.abs(frame(q['n'], q['up']) @ (p - q['at'] - piv[q['part']])) < [q['size'][0] / 2, q['size'][1] / 2, 4]).all()]; return max([2 if q.get('upto', 0) < 2 else 9 for q in on], default=0)


def on_wreck(T, marks):
    """marks of 5 u and more as stencils for the wreck's atlas; tank_x.WRECK_POSE = {part: function from the part's frame to the wreck's}, none without it. The burnt skin then chars them"""
    pose = getattr(T, 'WRECK_POSE', {}); out = []
    for q in stencils([dict(q, upto=2) for q in marks if min(q['size']) >= 5 and q.get('dmg') != 'gone' and q['part'] in pose], {p: np.zeros(3) for p in pose}, 0):
        f = lambda v: np.asarray(pose[q['part']](v), float).ravel(); o = f(q['o']); out.append(dict(q, o=o, u=f(q['o'] + q['u']) - o, v=f(q['o'] + q['v']) - o, last=3))
    return out


def report(marks, mk, P, piv):
    """what check.py says about the marks: coverage of the ink, stretch, height over the paint, cover by other pieces, overlaps, mirrored charts at LOD2 and 3, triangles"""
    R = []; say = lambda bad, t, warn=False: R.append((('warn' if warn else 'fail') if bad else 'ok', t)); rects = {}; worst = [0.0, 1e9, 0.0]
    for i, q in enumerate(marks):
        w, h = q['size']; nm = '%s (%s)' % (q['name'], q['part'])
        if (i, q['part'], 0) not in mk['cuts']: say(True, nm + ': no surface within %.0f u of its place' % REACH); continue
        W, H = [max(8, int(s * 12)) for s in (w, h)]; ink = picture(q, W, H)[..., 3] > 0.3
        for l in range(min(q.get('upto', 0), 1) + 1):
            if (i, q['part'], l) not in mk['cuts']: say(True, nm + ': gone at LOD1'); continue
            c = mk['cuts'][(i, q['part'], l)]; on = raster(c.T, np.zeros((len(c.T), 3, 1)), W, H)[1]; cov = (on & ink).sum() / max(ink.sum(), 1); say(cov < (0.985, 0.95)[l], '%s LOD%d: %.1f %% of its paint has metal under it (else it hangs over an edge)' % (nm, l, 100 * cov))
            b = c.wide; s = c.stretch[b]; o = np.argsort(np.abs(s - 1).max(1)); k = np.cumsum(c.area[b][o]); e = 100 * np.abs(s - 1).max(1)[o][np.searchsorted(k, 0.98 * k[-1])]; worst[0] = max(worst[0], e * (l == 0)); say(e > (8, 14)[l], '%s LOD%d: stretched by %.1f %%' % (nm, l, e)); say(c.area[b].sum() < 0.8 * c.area.sum(), nm + ': more than a fifth of it lies on small pieces', True)
            # independent of the cut: rays from the overlay's own points down to every triangle of the part and up
            m = P[q['part']][l]; L = (m.V[m.F] - c.o) @ c.A.T; near = (L[..., 0].min(1) < w) & (L[..., 0].max(1) > -w) & (L[..., 1].min(1) < h) & (L[..., 1].max(1) > -h); L = L[near]; bc = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4]]) / np.array([[3], [6], [6], [6]])
            x = (np.einsum('kj,fjc->fkc', bc, c.P) - c.o) @ c.A.T; x = x.reshape(-1, 3); a = np.repeat(np.linalg.norm(np.cross(c.P[:, 1] - c.P[:, 0], c.P[:, 2] - c.P[:, 0]), axis=1), 4); z = heights(x[:, :2], L) - x[:, 2:]; dn = np.nanmin(np.where(z < 0, -z, 9), 1); up = np.nanmin(np.where(z >= 0, z, 99), 1)
            gap = np.average(dn < 0.5, weights=a); say(gap < 0.97, '%s LOD%d: %.0f %% of it floats' % (nm, l, 100 - 100 * gap)); k = dn < 0.5; worst[1], worst[2] = min(worst[1], dn[k].min()), max(worst[2], np.percentile(dn[k], 99)); own = heights(x[:, :2], (c.P - c.o) @ c.A.T); own = np.nanmax(np.where(np.isnan(own), -9, own), 1); sunk = np.average((up < 0.6) & (own < x[:, 2] + up), weights=a); say(sunk > 0.06, '%s LOD%d: %.0f %% of it is under the skin' % (nm, l, 100 * sunk)); hid = np.average(up < 25, weights=a); say(hid > 0.15, '%s LOD%d: other pieces stand before %.0f %% of it' % (nm, l, 100 * hid), hid < 0.6)
        c = mk['cuts'][(i, q['part'], 0)]
        for j, d in rects.get(q['part'], []):          # two marks on one another: same height, which one wins is the compiler's choice
            y = (d.V.reshape(-1, 3) - c.o) @ c.A.T; hit = (np.abs(y[:, :2]) < np.array([w, h]) / 2 - 0.05).all(1) & (np.abs(y[:, 2]) < 0.5); y2 = (c.V.reshape(-1, 3) - d.o) @ d.A.T; hit2 = (np.abs(y2[:, :2]) < np.array(marks[j]['size']) / 2 - 0.05).all(1) & (np.abs(y2[:, 2]) < 0.5)
            say((hit.any() or hit2.any()) and q.get('over', 0) == marks[j].get('over', 0), '%s lies on %s: give the upper one over=1' % (nm, marks[j]['name']))
        rects.setdefault(q['part'], []).append((i, c))
        for l in range(2, q.get('upto', 0) + 1):          # baked: its plate must own its texels there, or the other side shows it back to front
            m = P[q['part']][l]; L = (m.V[m.F] - c.o) @ c.A.T; H = heights(grid(w, h), L); f = np.cross(L[:, 1] - L[:, 0], L[:, 2] - L[:, 0]); H = np.where((np.abs(H) < REACH) & (f[:, 2] > 0), H, np.nan); on = ~np.isnan(H).all(1)
            t = np.unique(np.nanargmax(np.where(np.isnan(H[on]), -1e9, H[on]), 1)) if on.any() else []; big = [x for x in np.unique(m.FC[t]) if m.charts[x]['w'] * m.charts[x]['h'] > 0.15 * w * h] if len(t) else []
            say(not on.any(), '%s LOD%d: no plate to bake it on' % (nm, l)); say(any(len(np.unique(m.ID[m.FC == x])) > 1 for x in big), '%s LOD%d: its texels are used twice (upto=1, or a plate of its own)' % (nm, l))
    n = mk['info']['tris']
    for l in (0, 1): say(n[l] > MAX[l], 'overlays LOD%d: %d triangles of %d' % (l, n[l], MAX[l]))
    say(False, 'worst stretch %.1f %%, height over the paint %.3f to %.3f u, atlas %s, %.0f %% used' % (*worst, mk['info']['atlas'], 100 * mk['info']['used'])); say(mk['info']['px'] < 0.95, 'the atlas is full: marks get %.0f %% of the texels they asked for' % (100 * mk['info']['px']), True); return R


def write_vmat(out, rel, name, m, shared=None, mode=MODE):
    """vmat of one skin. blend = F_TRANSLUCENT (what Valve's truck trailer and number signs use), test = the fallback (their tank monument); both with F_DEPTH_BIAS"""
    d = os.path.join(out, rel); os.makedirs(d, exist_ok=True); t = dict(shared or {})
    for k in ('color', 'alpha', 'rough', 'ao'):
        if k not in t: Image.fromarray(m[k]).save(os.path.join(d, '%s_%s.png' % (name, 'trans' if k == 'alpha' else k)), compress_level=3); t[k] = '%s/%s_%s.png' % (rel, name, 'trans' if k == 'alpha' else k)
    L = ['shader "csgo_complex.vfx"', '', 'F_TRANSLUCENT 1' if mode == 'blend' else 'F_ALPHA_TEST 1\n\tF_DO_NOT_CAST_SHADOWS 1\n\tg_flAlphaTestReference "0.400"\n\tg_flAntiAliasedEdgeStrength "1.000"', 'F_DEPTH_BIAS 1', 'F_SPECULAR 1', 'g_bFogEnabled "1"', 'g_flMetalness "0.000"', 'g_flModelTintAmount "1.000"',
         'TextureColor "%s"' % t['color'], 'TextureTranslucency "%s"' % t['alpha'], 'TextureRoughness "%s"' % t['rough'], 'TextureAmbientOcclusion "%s"' % t['ao'], 'TextureNormal "materials/default/default_normal.tga"']
    open(os.path.join(out, rel, name + '.vmat'), 'w', newline='\n').write('// %s: painted marks (all computed, AI-generated)\n\nLayer0\n{\n\t%s\n}\n' % (name, '\n\t'.join(L))); return '%s/%s.vmat' % (rel, name), {k: t[k] for k in ('rough', 'ao')}
