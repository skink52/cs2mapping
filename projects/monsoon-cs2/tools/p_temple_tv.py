"""Khmer ruins rebuilt (22 Dec 2026): gopura, prasat, naga balustrade, fallen lintel, pillars, fallen blocks. Names, origins, bounds,
doorways and hulls are p_temple.py's; its switch (MV_TV_TEMPLE=0) brings the old ones back.
How the real things are made: sandstone blocks laid dry in courses with broken joints, ground against each other so the joints are thin;
the ornament is carved in place afterwards and runs across the joints. Late 12th century work (Bayon, Banteay Kdei) is hurried and deep.
It breaks along the bedding, corners first; rain takes the crests, moss follows the ledges and joints, black algae the runs.
Here: 1. a carver's library (Carve: figures, kala, garlands, flame leaves drawn as height images); 2. tin(): such an image as an
adaptive triangle mesh, so silhouettes and deep cuts are real and every LOD keeps the same uv; 3. two tiling materials whose joints are
the joints of the block geometry (tv_kh_wall, tv_kh_lat), a trim sheet (tv_kh_trim) and a sheet of loose stone: sides, tops, breaks
(tv_kh_stone). Growth and stains follow water: joints, cracks and hollows first, a film without an edge; every run starts at a joint and no two
are alike; 4. the models. The far LODs keep what makes the outline: fallen cornice stones, broken corners, buds, rings, roots.
AI-generated (Claude) for skink52. Not compiled, not seen in game.
"""
import numpy as np
from scipy import ndimage
from scipy.spatial import Delaunay
import geo, tv_kit as K, tv_shade as H
from tv_kit import named, bevel_box, frame, rot, euler, Relief
from tv_shade import c3, mix, n3
from noise import fbm, ridged, cells, hash01, smoothstep as ss
from mv_tiles import tnoise


# ================================================================ 1. the carver's library
def smax(a, b, k):
    """union with a soft seam of width k (flesh, cloth); k small = a crisp valley"""
    h = np.clip(k - np.abs(a - b), 0, None) / max(k, 1e-6); return np.maximum(a, b) + h * h * k * 0.25


class Carve(Relief):
    """a height image built like a bas-relief: bodies as ellipsoids and limbs with a depth axis, melted together on their own layer,
    then set on the ground. x right, y up, units. A new layer starts far below the ground"""
    def __init__(s, w, h, ppu=12.0, layer=False):
        super().__init__(w, h, ppu); s.org = (0.0, 0.0, 1.0, 1.0)
        if layer: s.H[:] = -50.0

    def at(s, x, y, k=1.0, mirror=False): s.org = (x, y, k, -1.0 if mirror else 1.0); return s

    def _t(s, p):
        p = np.atleast_2d(np.asarray(p, float)); q = p.copy(); ox, oy, k, mi = s.org; q[:, 0] = ox + p[:, 0] * k * mi; q[:, 1] = oy + p[:, 1] * k
        if p.shape[1] > 2: q[:, 2] = p[:, 2] * k
        return q

    def ell(s, x, y, rx, ry, zc, rz, a=0.0, k=0.4):
        """front of an ellipsoid centred at depth zc"""
        ox, oy, K_, mi = s.org; (x, y), = s._t((x, y)); rx, ry, zc, rz, k = (q * K_ for q in (rx, ry, zc, rz, k)); a = a * mi; m = 1.05 + k / (3 * rz); r = max(rx, ry) * m; w = s._win(x - r, x + r, y - r, y + r)
        if w is None: return s
        c, q = np.cos(np.radians(a)), np.sin(np.radians(a)); X, Y = s.x[w] - x, s.y[w] - y; d = np.sqrt(((X * c + Y * q) / rx) ** 2 + ((-X * q + Y * c) / ry) ** 2)
        f = np.where(d < 1, zc + rz * np.sqrt(np.clip(1 - d * d, 0, 1)), zc - 3 * rz * (d - 1)); s.H[w] = np.where(d < m, smax(s.H[w], f, k), s.H[w]); return s

    def limb(s, pts, r, k=0.4, flat=1.0):
        """a tapering limb through (x, y, depth) points, radii r; flat < 1 squashes its front"""
        p = s._t(pts); K_ = s.org[2]; r = np.broadcast_to(np.asarray(r, float) * K_, (len(p),)); k = k * K_; m = r.max() * 1.1 + k; w = s._win(p[:, 0].min() - m, p[:, 0].max() + m, p[:, 1].min() - m, p[:, 1].max() + m)
        if w is None: return s
        X, Y = s.x[w], s.y[w]; best = np.full(X.shape, -60.0, np.float32)
        for i in range(len(p) - 1):
            a, b = p[i], p[i + 1]; d = b[:2] - a[:2]; l = max(float(d @ d), 1e-9); t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1]) / l, 0, 1); R = r[i] + (r[i + 1] - r[i]) * t
            e = np.hypot(X - a[0] - t * d[0], Y - a[1] - t * d[1]) / R; z = a[2] + (b[2] - a[2]) * t; best = np.maximum(best, np.where(e < 1, z + flat * R * np.sqrt(np.clip(1 - e * e, 0, 1)), z - 3 * R * (e - 1)))
        s.H[w] = smax(s.H[w], best, k); return s

    def groove(s, pts, r, dep):
        """an engraved line"""
        p = s._t(np.asarray(pts, float)[:, :2]); r, dep = r * s.org[2], dep * s.org[2]; w = s._win(p[:, 0].min() - r, p[:, 0].max() + r, p[:, 1].min() - r, p[:, 1].max() + r)
        if w is None: return s
        X, Y = s.x[w], s.y[w]; best = np.full(X.shape, 9.0, np.float32)
        for a, b in zip(p[:-1], p[1:]): d = b - a; l = max(float(d @ d), 1e-9); t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1]) / l, 0, 1); best = np.minimum(best, np.hypot(X - a[0] - t * d[0], Y - a[1] - t * d[1]) / r)
        s.H[w] -= dep * np.clip(1 - best ** 2, 0, 1); return s

    def ridge(s, pts, r, z, base=0.0, p=0.5, r1=None): q = s._t(np.asarray(pts, float)[:, :2]); k = s.org[2]; return Relief.stroke(s, q, r * k, z * k, base * k, p, None if r1 is None else r1 * k)
    def dot(s, x, y, r, z, base=0.0): (x, y), = s._t((x, y)); k = s.org[2]; return Relief.blob(s, x, y, r * k, r * k, z * k, base * k)

    def band(s, pts, r, lift):
        """a jewel or hem laid over the body: follows what is under it (armlet, belt, necklace)"""
        p = s._t(np.asarray(pts, float)[:, :2]); r, lift = r * s.org[2], lift * s.org[2]; w = s._win(p[:, 0].min() - r, p[:, 0].max() + r, p[:, 1].min() - r, p[:, 1].max() + r)
        if w is None: return s
        X, Y = s.x[w], s.y[w]; best = np.full(X.shape, 9.0, np.float32)
        for a, b in zip(p[:-1], p[1:]): d = b - a; l = max(float(d @ d), 1e-9); t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1]) / l, 0, 1); best = np.minimum(best, np.hypot(X - a[0] - t * d[0], Y - a[1] - t * d[1]) / r)
        s.H[w] += np.where(s.H[w] > -5, lift * np.clip(1.6 * (1 - best ** 2), 0, 1) ** 0.5 * (best < 1), 0); return s

    def flame(s, x, y, L, W, a, z, base=0.0, curl=0.35, veins=3):
        """the flame leaf of Khmer borders: a broad foot, an S-curved pointed tip, a raised rim, veins that follow the curve. curl > 0 bends
        the tip to the left of its direction a (degrees)"""
        ox, oy, k, mi = s.org; (x, y), = s._t((x, y)); L, W, z, base = L * k, W * k, z * k, base * k; r = 1.25 * L
        if mi < 0: a, curl = 180 - a, -curl
        w = s._win(x - r, x + r, y - r, y + r)
        if w is None: return s
        c, q = np.cos(np.radians(a)), np.sin(np.radians(a)); X, Y = s.x[w] - x, s.y[w] - y; l = (X * c + Y * q) / L; v = (-X * q + Y * c) - curl * L * np.clip(l, 0, 1.2) ** 2 * 0.8 + 0.22 * curl * L * np.sin(np.pi * np.clip(l, 0, 1))
        t = np.clip(l, 0, 1); hw = W / 2 * (1 - t) ** 0.62 * (0.50 + 1.55 * t * np.exp(-2.2 * t) * 2.0) * 1.02 + 1e-6; e = np.abs(v) / hw; m = (l > 0) & (l < 1) & (e < 1); rim = np.clip(1 - np.abs(e - 0.80) / 0.20, 0, 1) ** 0.7; f = 0.52 + 0.20 * (1 - e ** 2) + 0.40 * rim * ss(0, 0.12, t)
        for i in range(veins): e0 = (i - (veins - 1) / 2) / max(veins, 1) * 1.25; f = np.maximum(f, 0.62 + 0.34 * np.clip(1 - ((v / hw - e0) / 0.13) ** 2, 0, 1) ** 0.5 * (1 - t) ** 0.4)
        s._put(w, base + z * f * np.clip((1 - e) * 6, 0, 1) ** 0.5 * (0.82 + 0.3 * np.sin(np.pi * t)), m, 'max'); return s

    def volute(s, x, y, r, turns, a0, rr, z, base=0.0, cw=1, eye=True):
        """spiral stem ending in a bud, small hooks on its outside"""
        ox, oy, k, mi = s.org; (x, y), = s._t((x, y)); r, rr, z, base = r * k, rr * k, z * k, base * k
        if mi < 0: a0, cw = 180 - a0, -cw
        t = np.linspace(0, 1, 30); a = np.radians(a0) + cw * t * turns * 2 * np.pi; q = r * (1 - 0.80 * t); Relief.stroke(s, np.stack([x + q * np.cos(a), y + q * np.sin(a)], 1), rr, z, base, r1=rr * 0.65)
        if eye: Relief.blob(s, x, y, rr * 1.5, rr * 1.5, z * 1.12, base)
        return s

    def rosette(s, x, y, r, n, z, base=0.0):
        for i in range(n): a = 2 * np.pi * i / n; s.petal(x + 0.55 * r * np.cos(a), y + 0.55 * r * np.sin(a), 0.48 * r, 0.30 * r, np.degrees(a), z * .8, base)
        return s.dot(x, y, 0.34 * r, z, base)

    def petal(s, x, y, rx, ry, a, z, base=0.0):
        ox, oy, k, mi = s.org; (x, y), = s._t((x, y)); return Relief.blob(s, x, y, rx * k, ry * k, z * k, base * k, a if mi > 0 else 180 - a)

    def lotus_row(s, x0, x1, y0, h, n, z, base=0.0, up=1):
        """a band of lotus petals: double rim, a midrib, the second row's points between"""
        W = (x1 - x0) / n
        for i in range(-1, n + 1):
            for j, q in ((0.5, 0.72), (0.0, 1.0)):
                cx = x0 + (i + 0.5 + j) * W; w = s._win(max(x0, cx - W / 2), min(x1, cx + W / 2), y0, y0 + h)
                if w is None: continue
                X, Y = (s.x[w] - cx) / (W / 2), (s.y[w] - y0) / h; Y = Y if up > 0 else 1 - Y; top = 0.98 - 0.0 * j; hw = np.where(Y < 0.45, 1.0 - 0.10 * (0.45 - Y), np.clip((top - Y) / (top - 0.45), 0, 1) ** 0.55) * 0.97; e = np.abs(X) / np.maximum(hw, 1e-5); m = (e < 1) & (Y < top) & (Y >= 0)
                f = 0.55 + 0.25 * (1 - e * e) + 0.35 * np.clip(1 - np.abs(e - 0.84) / 0.16, 0, 1) ** 0.6 - 0.25 * np.clip(1 - np.abs(e - 0.60) / 0.10, 0, 1); f = np.maximum(f, 0.95 * np.clip(1 - (X / 0.10) ** 2, 0, 1) ** 0.5 * (Y < 0.78)); s._put(w, base + z * q * f * np.clip((1 - e) * 7, 0, 1) ** 0.5 * (0.62 + 0.38 * Y), m, 'max')
        return s

    def pearls(s, pts, r, z, base=0.0, gap=2.15):
        p = np.asarray(pts, float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); n = max(1, int(L[-1] / (gap * r)))
        for t in (np.arange(n) + 0.5) / n * L[-1]: s.dot(np.interp(t, L, p[:, 0]), np.interp(t, L, p[:, 1]), r, z, base)
        return s

    def over(s, layer, z=0.0, floor=None):
        """set a figure layer on this ground at height z"""
        s.H = np.maximum(s.H, np.where(layer.H > (-0.4 if floor is None else floor), layer.H + z, -50)); return s

    def inside(s, line, y0):
        """mask of the field under an arch line, down to y0"""
        from PIL import Image, ImageDraw
        p = [(line[0][0], y0), *map(tuple, line), (line[-1][0], y0)]; im = Image.new('L', s.H.shape[::-1]); ImageDraw.Draw(im).polygon([(x * s.p, (s.h - y) * s.p) for x, y in p], fill=1); return np.asarray(im) > 0

    def stand(s): s.H = np.maximum(s.H, 0); return s


def spline(p, n=24):
    """Catmull-Rom through points"""
    p = np.asarray(p, float); q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); t = np.linspace(0, len(p) - 1 - 1e-6, n); i = t.astype(int); u = (t - i)[:, None]; a, b, c, d = q[i], q[i + 1], q[i + 2], q[i + 3]
    return 0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3)


def head(L, x, y, k=1.0, z=1.6, crown=True, tall=9.0):
    """a frontal head as the Bayon carvers cut it: broad face, lowered lids, the wide closed smile, long ears with pendants, diadem and
    conical mukuta. (x, y) = the chin, head 5.4 high before k"""
    ox, oy, k0, mi = L.org; L.org = (ox + x * k0 * mi, oy + y * k0, k0 * k, mi); z = z / k
    L.ell(0, 2.55, 2.05, 2.55, z - 0.9, 1.75, k=.3).ell(0, 1.5, 1.75, 1.45, z - .5, 1.25, k=.7)                       # skull, jaw
    for s in (-1, 1):
        L.ell(s * .98, 1.95, .75, .75, z - .1, .75, k=.7)                                                              # cheeks
        L.limb([(s * .25, 3.35, z + .55), (s * .95, 3.55, z + .5), (s * 1.75, 3.2, z - .1)], .22, k=.25)               # brow
        L.ell(s * .92, 2.85, .62, .34, z + .25, .5, a=-s * 6, k=.10); L.groove([(s * .35, 2.68), (s * .92, 2.55), (s * 1.5, 2.72)], .13, .30)     # lowered lid
        L.limb([(s * 2.15, 3.3, z - .7), (s * 2.3, 2.2, z - .6), (s * 2.35, .9, z - .5)], [.42, .38, .45], k=.1); L.limb([(s * 2.4, .7, z - .5), (s * 2.6, -1.1, z - .7)], [.42, .62], k=.1)    # ear and pendant
    L.limb([(0, 3.3, z + .55), (0, 2.1, z + .95)], [.24, .36], k=.25).ell(0, 2.0, .62, .30, z + .5, .62, k=.2)            # nose
    L.limb([(-1.05, 1.42, z + .25), (-.4, 1.22, z + .72), (0, 1.27, z + .76), (.4, 1.22, z + .72), (1.05, 1.42, z + .25)], .20, k=.1); L.limb([(-.6, .92, z + .55), (0, .82, z + .72), (.6, .92, z + .55)], .22, k=.1); L.groove([(-1.15, 1.34), (-.45, 1.08), (0, 1.1), (.45, 1.08), (1.15, 1.34)], .10, .32)    # smile
    if crown:
        L.limb([(-2.15, 4.0, z - .55), (-1.1, 4.35, z + .3), (0, 4.45, z + .5), (1.1, 4.35, z + .3), (2.15, 4.0, z - .55)], .45, k=.05)                  # diadem
        for i in range(7): t = (i - 3) / 3.2; L.ell(t * 2.05, 4.42 - .4 * t * t, .2, .2, z + .65 - 1.0 * t * t, .28, k=.05)
        for q, (r, h) in enumerate(((1.95, 5.2), (1.55, 6.2), (1.15, 7.2), (.8, 8.2))): h = 4.4 + (h - 4.4) * (tall / 9.0) * 1.05; L.ell(0, h, r, .75, z - .7 - .1 * q, 1.35 - .15 * q, k=.08)
        L.limb([(0, 4.4 + 4.0 * tall / 9, z - .5), (0, 4.8 + 5.6 * tall / 9, z - .5)], [.62, .12], k=.1)
    L.org = (ox, oy, k0, mi)


def dancer_arm(L, pts, r=(1.05, .85, .62), k=.35):
    """upper arm, forearm, wrist, with armlet and bracelets"""
    p = np.asarray(pts, float); L.limb(p, r, k=k); f = lambda a, b, t: a + (b - a) * t
    for a, b, t, w in ((p[0], p[1], .42, 1.05), (p[1], p[2], .82, .8), (p[1], p[2], .95, .74)):
        c = f(a, b, t)[:2]; d = (b - a)[:2]; d = d / np.linalg.norm(d); n = np.array([-d[1], d[0]]); L.band([c - n * w, c + n * w], .22, .20)


def devata_figure(w, h, x, y, k=1.0, kind=0, ppu=14.0):
    """a standing devata on her own layer: feet turned out, flowered sampot with a pleated front fold and its two fish tails, belt with
    pendants, bare torso with necklaces, one hand low with the scarf's end, the other raised with a lotus; kind 1: hand to her hair"""
    L = Carve(w, h, ppu, layer=True); L.at(x, y, k, mirror=bool(kind % 2)); V = kind
    for s in (-1, 1): L.ell(s * 2.35, .75, 2.1, .72, .9, .9, a=s * 4, k=.2); L.limb([(s * 1.35, 1.2, 1.0), (s * 1.3, 3.8, 1.0)], .78, k=.2); L.band([(s * 1.35 - .9, 2.2), (s * 1.35 + .9, 2.2)], .28, .22)
    # legs under the cloth, hip thrown to one side
    L.limb([(-1.5, 3.7, .6), (-1.75, 12, .8), (-1.7, 21.5, .5)], [1.75, 1.95, 2.75], k=1.1); L.limb([(1.45, 3.7, .7), (1.95, 12, 1.1), (1.75, 21.5, .6)], [1.75, 2.0, 2.75], k=1.1); L.ell(0, 22.2, 4.35, 3.3, .2, 2.3, k=1.2)
    # torso
    L.ell(-.15, 26.6, 2.45, 3.0, .3, 1.75, k=1.0); L.ell(-.1, 30.9, 2.95, 3.6, .1, 1.9, k=1.2); L.limb([(-3.5, 33.7, .2), (0, 34.3, .5), (3.5, 33.7, .2)], 1.15, k=.9); L.limb([(0, 34, .7), (0, 37.2, .9)], 1.0, k=.4)
    for s in (-1, 1): L.ell(s * 1.5, 31.0, 1.38, 1.38, 1.15, 1.35, k=.30)
    L.groove([(0, 25.0), (0, 25.45)], .22, .4); L.groove([(-.2, 33.2), (0, 28.0)], .22, .16)
    # sampot: hem, flowers, front fold with its pleats, fish tails, sash
    for yy in (4.3, 5.2): L.band([(-3.4, yy), (3.4, yy)], .22, .16)
    for i in range(7):
        for j in (-3, -2, -1, 1, 2, 3):
            xx = j * 1.3 + .3 * np.sign(j); yy = 7.0 + i * 2.1 + .9 * (j % 2)
            for a in range(4): q = np.pi / 4 + a * np.pi / 2; L.band([(xx + .30 * np.cos(q) - .01, yy + .30 * np.sin(q)), (xx + .30 * np.cos(q) + .01, yy + .30 * np.sin(q))], .24, .13)
    f = Carve(w, h, ppu, layer=True); f.at(x, y, k, mirror=bool(kind % 2)); f.limb([(.2, 23.6, 2.1), (.1, 14, 1.95), (.2, 6.2, 1.9)], [.85, 1.15, 1.75], k=.1, flat=.55)
    for s in (-1, 1): f.limb([(s * .5, 9.6, 1.8), (s * 1.9, 7.0, 1.7), (s * 2.9, 4.7, 1.4)], [.85, .7, .14], k=.15, flat=.6); f.limb([(s * 1.6, 23.2, 1.7), (s * 3.6, 19.5, 1.5), (s * 5.4, 15.4, .7), (s * 6.4, 13.0, .4)], [.8, 1.0, .75, .12], k=.15, flat=.6); f.groove([(s * 1.6, 23.0), (s * 3.7, 19.3), (s * 5.7, 14.8)], .13, .22)
    for j in (-.62, 0.0, .62): f.groove([(.2 + j * .9, 23), (.1 + j * 1.2, 14), (.2 + j * 2.0, 5.2)], .14, .22)
    L.H = np.maximum(L.H, f.H)
    for yy, r, l in ((24.35, .5, .34), (23.35, .34, .26)): L.band([(-4.1, yy + .35), (0, yy - .45), (4.1, yy + .35)], r, l)
    for i in range(7): t = (i - 3) / 3.0; L.ell(t * 3.4, 22.2 + .7 * t * t, .32, .62, 2.55 - 1.6 * t * t, .32, k=.05)
    # arms
    if V < 2: dancer_arm(L, [(-3.75, 33.6, .6), (-5.5, 28.0, .7), (-4.9, 22.6, 1.4)]); L.ell(-4.75, 21.6, .85, 1.1, 1.3, .7, k=.2); L.limb([(-4.9, 21, 1.1), (-5.6, 15, .7), (-5.1, 9.5, .5)], [.5, .75, .2], k=.1, flat=.7)
    if V == 0:
        dancer_arm(L, [(3.75, 33.6, .6), (6.1, 28.7, .7), (4.3, 31.9, 2.0)]); L.ell(4.0, 32.9, .72, .95, 2.0, .6, k=.2); L.limb([(4.1, 31.5, 2.1), (4.8, 34.5, 1.6), (6.4, 37.4, .7)], .24, k=.05)
        for a in (-52, -26, 0, 26, 52): c, q = np.cos(np.radians(75 + a)), np.sin(np.radians(75 + a)); L.ell(6.7 + 1.35 * c, 38.0 + 1.35 * q, .95, .42, .9, .6, a=75 + a, k=.05)
        L.ell(6.65, 38.0, .7, .7, 1.1, .7, k=.05)
    else: dancer_arm(L, [(3.75, 33.6, .6), (6.6, 31.4, .6), (4.1, 36.6, .9)]); L.ell(3.5, 37.5, .75, .95, 1.0, .6, k=.2)
    # necklaces
    L.band([(-2.0, 34.5), (-1.2, 33.4), (0, 32.95), (1.2, 33.4), (2.0, 34.5)], .42, .30); L.band([(-2.6, 34.4), (-1.5, 32.6), (0, 31.7), (1.5, 32.6), (2.6, 34.4)], .16, .22); L.ell(0, 31.5, .32, .45, 1.9, .5, k=.05)
    head(L, 0, 36.5, 1.10, 1.6, tall=10.5)
    for s in (-1, 1):
        L.ell(s * 1.75, 42.3, .75, .75, .5, .6, k=.05)
        for i, (a, l) in enumerate(((74, 5.2), (56, 4.2), (36, 3.2)) if V == 0 else ((66, 5.8), (40, 3.6))): L.flame(s * 1.45, 41.4 + (2 - i) * .3, l, 1.8, 90 - s * (90 - a), 1.15, .1, curl=-.30 * s)
    return L


def arch_line(cx, y0, rx, ry, ogee=2.0, n=61, lobes=3, cusp=.10):
    """the Khmer polylobed arch from its left foot to its right: `lobes` lobes that meet in inward cusps, an ogee point on top"""
    t = np.linspace(0, np.pi, n); k = 1 - cusp * (1 - np.abs(np.sin(lobes * t))) ** 2.2; k[0] = k[-1] = 1; return np.stack([cx - rx * k * np.cos(t), y0 + ry * k * np.sin(t) + ogee * np.sin(t) ** 14], 1)


def border_flames(c, a, n, L0, L1, W, z, base=.1, spread=1.0):
    """flame leaves standing on an arch line, tips turned up to the apex, the tallest at the top; every second one set behind"""
    d = np.gradient(a, axis=0); cx = a[:, 0].mean()
    for j in (1, 0):
        for k in range(1 - j, n - j if j else n):
            q = (k + .5 * j) / (n - 1); i = q * (len(a) - 1); p = np.array([np.interp(i, np.arange(len(a)), a[:, m]) for m in (0, 1)]); t = np.array([np.interp(i, np.arange(len(a)), d[:, m]) for m in (0, 1)]); g = np.degrees(np.arctan2(t[0], -t[1])); side = np.sign(cx - p[0]) if abs(p[0] - cx) > .5 else 0
            g = 90 + (g - 90) * .92 * spread; L = L0 + (L1 - L0) * np.sin(np.pi * q) ** 6; c.flame(p[0], p[1], L * (.86 if j else 1), W, g, z * (.72 if j else 1), base, curl=.32 * side)
    return c


def wear(c, amt=.4, seed=1, spall=.5, keep=()):
    """weathering of a carving: the crests are rained soft; here and there the skin has spalled off along the bedding and leaves a low,
    slightly hollow scar with a crisp edge. keep = (x, y, r) discs where the skin has held (a face)"""
    n = fbm(c.x * .11, c.y * .11, seed * 1.7, 4, seed=seed % 97); w = np.clip(.45 + n, 0, 1) * amt; B = ndimage.gaussian_filter(c.H, .42 * c.p); c.H = c.H * (1 - w) + np.minimum(B, c.H * 1.03) * w
    f = fbm(c.x * .055, c.y * .085, seed * 2.3 + 9, 4, seed=(seed + 31) % 97) + .10 * fbm(c.x * .5, c.y * .5, seed, 3, seed=5); lo = ndimage.gaussian_filter(c.H, 1.6 * c.p); hold = np.zeros_like(c.H)
    for x, y, r in keep: hold = np.maximum(hold, ss(1.0, .55, np.hypot(c.x - x, c.y - y) / r))
    th = np.quantile(f, 1 - .10 * spall); k = ss(th, th + .035, f - .25 * hold); c.H = c.H * (1 - k) + np.minimum(c.H, .55 * lo + .10 * fbm(c.x * .7, c.y * 1.6, seed, 3, seed=8)) * k; c.scar = k
    c.H = c.H + .035 * fbm(c.x * 1.6, c.y * 1.6, seed, 3, seed=17); return c


def niche(c, w, h, x0, depth=2.5):
    """the carved frame of a figure niche: colonnettes with rings, a cusped arch, flames over it; x0 = half width of the opening"""
    cx = w / 2; top = h - 12.0; c.H[(np.abs(c.x - cx) > x0) | (c.y > top + 8)] = 0
    for s in (-1, 1):
        x = cx + s * (x0 + 1.25); c.rect(x - 1.15, 3.5, x + 1.15, top - 4, depth * .55, .3); c.ridge([(x, 4.5), (x, top - 5)], .62, depth * .42, depth * .5)
        for y in np.linspace(5, top - 5.5, 5): c.rect(x - 1.5, y - .8, x + 1.5, y + .8, depth * .95, .45); c.pearls([(x - 1.2, y), (x + 1.2, y)], .33, .3, depth * .9)
        c.rect(x - 1.7, top - 5.4, x + 1.7, top - 3.2, depth, .4)
    c.lotus_row(cx - x0 - 2.6, cx + x0 + 2.6, .3, 3.0, max(5, int(2 * x0 / 2.6)), depth * .95); c.rect(cx - x0 - 2.8, 3.1, cx + x0 + 2.8, 4.2, depth, .3)
    t = np.linspace(0, np.pi, 41); q = x0 + 1.5; a = arch_line(cx, top - 3.6, q, .80 * q, 1.9, 41)
    border_flames(c, a, 13, 4.2, 6.4, 3.1, depth * .8)
    c.ridge(a, 1.25, depth * .55, depth * .5, .35); c.groove(a, .28, depth * .22)
    for s in (-1, 1): c.volute(cx + s * (q + .2), top - 2.4, 1.7, 1.2, 90 - s * 90, .5, depth * .55, depth * .5, cw=s)
    return a


DEV = (24.0, 66.0)      # devata panel, units


def devata(kind=0, ppu=14.0):
    """niche with a standing devata, 24 x 66 u, 4 u deep at the most"""
    w, h = DEV; c = Carve(w, h, ppu); cx = w / 2
    for i in range(-1, 14):                      # tapestry ground: lozenges with a flower, barely cut
        for j in range(-2, 3): c.rosette(cx + j * 4.0 + 2.0 * (i % 2), 6 + i * 3.6, 1.3, 4, .22)
    L = devata_figure(w, h, cx, 5.2, 1.0, kind, ppu); niche(c, w, h, 8.4); c.over(L, .35); wear(c, .38, 11 + kind * 7, .55, keep=[(cx, 45, 6), (cx, 36, 5)]); return c


def kala(L, x, y, k=1.0):
    """the lintel's monster: a lion-like mask without a lower jaw, bulging eyes under flame brows, flat nose, curled moustache, a row of
    teeth with fangs, tongue; its two hands hold the garland that comes out of its mouth. 20 u wide, (x, y) = middle of the upper lip"""
    L.at(x, y, k); L.ell(0, 4.2, 8.2, 6.2, .2, 3.2, k=.6); L.ell(0, 1.4, 6.6, 3.0, .9, 2.6, k=.9)                     # skull, muzzle
    for s in (-1, 1):
        L.ell(s * 5.6, 2.6, 2.6, 2.3, 1.0, 2.0, k=.7); L.ell(s * 3.15, 5.7, 2.15, 1.9, 2.2, 2.3, k=.12); L.ell(s * 3.15, 5.5, .85, .85, 4.05, .6, k=.05); L.groove([(s * 3.15 + .95 * np.cos(q), 5.5 + .85 * np.sin(q)) for q in np.linspace(0, 6.284, 13)], .20, .45)
        p = spline([(s * .7, 6.6, 3.2), (s * 2.2, 8.3, 3.3), (s * 5.2, 8.3, 2.5), (s * 7.6, 9.4, 1.5), (s * 7.4, 11.2, 1.1), (s * 6.2, 10.9, 1.1)], 16); L.limb(p, np.linspace(1.0, .42, 16), k=.15)                                       # brow ending in a curl
        L.ell(s * 1.35, 2.9, 1.15, .95, 3.0, 1.35, k=.25); L.ell(s * 1.5, 2.55, .42, .38, 2.6, .2, k=.05); L.groove([(s * 1.1, 2.35), (s * 1.75, 2.5)], .42, .7)                                                  # nostril
        L.limb(spline([(s * 1.4, 1.5, 3.2), (s * 4.0, 1.9, 2.8), (s * 6.4, 1.2, 2.2), (s * 7.9, 2.6, 1.3), (s * 7.0, 3.6, 1.3)], 14), np.linspace(.75, .35, 14), k=.12)                                            # moustache
        L.limb([(s * 5.4, .6, 2.4), (s * 5.7, -2.3, 2.2)], [.85, .15], k=.05)                                            # fang
        L.flame(s * 8.0, 5.2, 5.6, 3.2, 90 - s * 62, 1.8, .4, curl=.35 * s); L.flame(s * 7.4, 7.6, 5.0, 3.0, 90 - s * 38, 1.8, .4, curl=.3 * s)              # mane
        L.limb([(s * 9.6, -1.6, .8), (s * 8.1, -3.0, 1.6)], [1.5, 1.35], k=.4)
        for j in range(4): L.limb([(s * (7.1 + j * .72), -2.3 + .12 * j, 2.0), (s * (6.7 + j * .75), -4.4 + .15 * j, 1.6)], [.44, .32], k=.08)           # the hand on the garland
    L.limb([(0, 7.2, 3.0), (0, 3.4, 4.1)], [.75, 1.25], k=.5); L.limb([(-5.6, .9, 2.7), (0, 1.25, 3.7), (5.6, .9, 2.7)], .62, k=.15)                    # nose, lip
    for i in range(8): t = (i - 3.5) / 3.5; L.ell(t * 4.4, -.25 + .1 * t * t, .60, .95, 2.4 - .9 * t * t, .8, k=.06)                                         # teeth
    L.limb([(0, -.8, 1.7), (0, -2.6, 2.1), (0, -3.9, 1.6)], [1.9, 1.7, .9], k=.2, flat=.6); L.groove([(0, -1), (0, -3.6)], .16, .3)
    L.limb([(-4.6, 9.9, 1.9), (0, 10.5, 2.9), (4.6, 9.9, 1.9)], .62, k=.1)
    for i in range(7): t = (i - 3) / 3.0; L.flame(t * 4.2, 10.4 - .3 * t * t, 3.4 - .9 * abs(t), 1.9, 90 - t * 34, 1.6, 1.0, curl=-.2 * np.sign(t))


def seated(L, x, y, k=1.0, tall=9.0):
    """a figure seated in meditation: legs folded, hands in the lap, straight back. (x, y) = middle of the seat; about 25 u high before k"""
    L.at(x, y, k)
    for s in (-1, 1): L.limb([(s * 2.0, 2.4, .6), (s * 7.0, 1.7, .9), (s * 1.8, 1.0, 2.1)], [2.1, 1.7, 1.1], k=.5)
    L.ell(0, 1.3, 2.3, .85, 2.1, .8, k=.2); L.ell(0, 6.0, 3.0, 3.8, .3, 1.9, k=1.0); L.ell(0, 10.2, 3.6, 3.4, .2, 2.0, k=1.1); L.limb([(-4.0, 12.4, .2), (0, 13.0, .5), (4.0, 12.4, .2)], 1.2, k=.9); L.limb([(0, 13, .7), (0, 15.6, .9)], 1.1, k=.4)
    for s in (-1, 1): dancer_arm(L, [(s * 4.2, 12.3, .5), (s * 5.5, 7.2, .7), (s * 1.2, 3.4, 2.1)], (1.15, 1.0, .75)); L.ell(s * .9, 3.2, 1.3, .6, 2.4, .7, k=.15)
    L.band([(-2.2, 13.2), (0, 11.6), (2.2, 13.2)], .40, .3); L.band([(-3.4, 4.0), (0, 3.7), (3.4, 4.0)], .3, .25); head(L, 0, 15.0, 1.12, 1.7, tall=tall)


def kneeler(L, x, y, k=1.0, mirror=False, small=False):
    """a worshipper kneeling in profile, facing right (mirror: left), hands joined before the breast. 17 u high before k"""
    L.at(x, y, k, mirror); L.limb([(-2.2, 1.2, .8), (3.6, 1.3, 1.0), (4.0, 1.3, 1.0)], [1.0, 1.25, 1.2], k=.3); L.limb([(-1.6, 2.6, 1.0), (3.6, 1.8, 1.4)], [2.0, 1.45], k=.5); L.ell(-2.0, .8, 1.5, .7, 1.0, .7, k=.2)
    L.ell(-.9, 5.0, 1.8, 2.6, .8, 1.5, k=.9); L.ell(-.4, 8.2, 2.1, 2.5, .8, 1.6, k=.9); L.limb([(-.4, 9.9, 1.0), (.2, 12.2, 1.0)], .8, k=.4)
    dancer_arm(L, [(-.6, 9.4, 1.9), (.9, 6.6, 2.0), (3.5, 9.4, 1.8)], (.85, .75, .5)) if not small else L.limb([(-.6, 9.4, 1.9), (.9, 6.6, 2.0), (3.5, 9.4, 1.8)], (.85, .75, .5), k=.3)
    L.limb([(3.4, 9.0, 1.6), (4.3, 11.4, 1.3)], [.55, .25], k=.1); L.ell(.7, 13.6, 1.55, 1.75, .8, 1.3, k=.3); L.limb([(2.0, 13.7, .9), (2.55, 13.2, .9)], [.35, .22], k=.2); L.ell(1.5, 12.7, .7, .55, .9, .7, k=.3); L.groove([(1.35, 14.05), (1.95, 13.95)], .14, .3)
    L.limb([(-.5, 15.0, 1.0), (1.9, 14.8, 1.0)], .42, k=.1); L.limb([(.2, 15.4, .8), (-.5, 17.6, .7), (-.9, 19.0, .6)], [1.15, .7, .12], k=.1); L.limb([(-.4, 13.6, 1.4), (-.5, 11.6, 1.3)], [.45, .5], k=.1); L.band([(-2.0, 10.0), (-.2, 9.2), (1.5, 9.8)], .3, .25)


def naga_fan(c, x, y, k, side, heads=5):
    """an arch end: the serpent rears outward and spreads its hood, the heads along the rim in profile, each with a flame crest.
    side +1 = to the right. About 13 u wide, 20 u high before k"""
    L = Carve(c.w, c.h, c.p, layer=True); L.at(x, y, k, mirror=side < 0); O = np.array([2.2, 7.6])
    L.limb(spline([(-7, 1.5, .5), (-2.5, 1.0, .9), (1.4, 2.4, 1.0), (2.2, 6.5, .9)], 12), np.linspace(1.7, 2.3, 12), k=.3); L.ell(2.4, 9.4, 5.2, 6.4, -.6, 1.9, a=-12, k=.6)
    for j in range(heads):
        t = j / (heads - 1); a = np.radians(112 - 104 * t); q = np.array([np.cos(a), np.sin(a)]); r = 7.6 + 1.2 * np.sin(np.pi * t); e = O + q * r; f = np.array([np.cos(a - .95), np.sin(a - .95)])
        L.flame(*(e - q * .6), 4.4, 2.9, np.degrees(a) + 6, 1.7, .5, curl=.22, veins=2)
    for j in range(heads):
        t = j / (heads - 1); a = np.radians(112 - 104 * t); q = np.array([np.cos(a), np.sin(a)]); r = 7.6 + 1.2 * np.sin(np.pi * t); e = O + q * r; f = np.array([np.cos(a - .95), np.sin(a - .95)]); L.limb([(*(O + q * 1.5), 1.2), (*(O + q * r * .6), 1.5), (*e, 1.5)], [.95, 1.0, 1.25], k=.12)
        L.limb([(*e, 1.5), (*(e + f * 1.8 + q * .1), 1.4), (*(e + f * 2.7 + q * .6), 1.2)], [1.35, .95, .5], k=.15); L.limb([(*(e + f * .5 - q * .7), 1.0), (*(e + f * 2.0 - q * .75), .9)], [.7, .35], k=.05); L.ell(*(e + f * .55 + q * .4), .45, .45, 2.45, .45, k=.03)
    c.over(L, 0.0)


LIN = (156.0, 34.0)


def lintel(ppu=11.0):
    """Bayon-type lintel, 156 x 34 u: a kala in the middle swallows and disgorges a garland that swings out to both ends, cut in
    quarters by pendants; leaves stand above and hang below it; over the kala a deity in a flamed niche; lotus and pearl borders"""
    w, h = LIN; c = Carve(w, h, ppu); cx = w / 2; X = lambda s, v: cx + s * v
    c.lotus_row(0, w, h - 3.4, 3.2, 52, 1.7, .5, up=1); c.rect(0, h - 4.3, w, h - 3.3, 2.0, .3); c.rect(0, 0, w, 1.0, 1.7, .3); c.pearls([(0, 2.0), (w, 2.0)], .72, 1.1, .2)
    for s in (-1, 1):
        g = spline([(6, 9.0), (13, 13.5), (22, 18.6), (31, 18.0), (40, 14.2), (49, 16.8), (57, 19.0), (65, 16.0), (71.5, 18.0)], 60); g[:, 0] = cx + s * g[:, 0]; d = np.gradient(g, axis=0) * [s, 1]
        for j in range(3):                                           # the ground is never left empty: rows of small leaves
            for i in range(19): c.flame(X(s, 4 + i * 4.0 + 2 * (j % 2)), 3.4 + j * 8.4, 9.4, 4.4, 90 - s * 8, .8, .05, curl=-.25 * s, veins=1)
        for j in (1, 0):
            for i in range(12):                                      # leaves of the garland: hanging full below, standing above, bent outward
                t = 3.5 + i * 4.8 + 2.4 * j; p = np.array([np.interp(t, np.arange(60), g[:, m]) for m in (0, 1)]); room = p[1] - 3.0
                c.flame(p[0], p[1] + 1, min(room, 14.5) * (.86 if j else 1.0), 5.6, 270 + s * 8, 1.7 if j else 2.3, .3, curl=.30 * s, veins=2)
                up = h - 4.8 - p[1]
                if abs(p[0] - cx) > 13: c.flame(p[0], p[1] - 1, (min(up, 13.0) + 1) * (.84 if j else 1.0), 5.4, 90 - s * 14, 1.6 if j else 2.2, .3, curl=-.32 * s, veins=2)
        for v, r in ((22.5, 3.9), (57.0, 3.7)): c.volute(X(s, v + 1.5), 11.2, r, 1.35, 90, .72, 2.5, .3, cw=-s); c.volute(X(s, v - 6.4), 9.0, r * .72, 1.25, 90, .62, 2.3, .3, cw=s)
        c.ridge(g, 2.3, 2.3, 1.2, .45); c.groove(g, .60, .5); n = 26
        for i in range(n): p = g[int((i + .5) * 60 / n)]; c.dot(*p, .56, .75, 2.9)
        c.rosette(X(s, 40), 14.6, 4.0, 8, 3.6, .4); c.ridge([(X(s, 40), 11), (X(s, 40), 5.0)], 1.0, 2.2, .6, r1=.5); c.dot(X(s, 40), 4.6, 1.2, 2.6, .3)      # pendant that quarters the garland
        c.volute(X(s, 73.0), 21.5, 3.6, 1.3, 270, .85, 2.7, .3, cw=s); c.flame(X(s, 71), 25.0, 6.2, 4.4, 90 - s * 30, 2.1, .2, curl=-.3 * s)
    L = Carve(w, h, ppu, layer=True); kala(L, cx, 8.6, 1.06); c.over(L, .5)
    # the deity over the mask
    a = arch_line(cx, 20.4, 6.3, 7.2, 1.3, 31); c.H[(np.abs(c.x - cx) < 6.4) & (c.y > 19) & (c.y < 27.2)] = .2; border_flames(c, a, 9, 3.0, 4.6, 3.2, 2.4, .4); c.ridge(a, .95, 1.6, 1.0); c.lotus_row(cx - 7, cx + 7, 18.6, 2.2, 7, 3.4, .8)
    L = Carve(w, h, ppu, layer=True); seated(L, cx, 20.8, .36, 6.0); c.over(L, 1.0); wear(c, .34, 23, .75, keep=[(cx, 14, 12), (cx, 27, 5)]); return c


PED = (152.0, 70.0)


def pediment(ppu=8.0):
    """fronton of a portal, 152 x 70 u: a polylobed arch whose two ends rear up as many-headed nagas, a border of flame leaves; in the
    tympanum one seated figure on a lotus under a small canopy, worshippers kneeling at both sides, a row of them below"""
    w, h = PED; c = Carve(w, h, ppu); cx = w / 2; a = arch_line(cx, 7.0, 54.5, 45.0, 5.5, 121, lobes=3, cusp=.13); g = Carve(w, h, ppu)
    c.rect(cx - 60, 0, cx + 60, 3.2, 3.0, .5); c.lotus_row(cx - 60, cx + 60, .2, 2.8, 34, 2.6, .6)
    border_flames(c, a, 27, 7.6, 13.0, 7.0, 3.0, .3, spread=.96)
    m = c.inside(a, 3.0); c.H[m] = .4
    for i in range(9):
        for j in range(-9, 10): x, y = cx + j * 5.6 + 2.8 * (i % 2), 17.5 + i * 4.0; c.rosette(x, y, 1.6, 4, .3, .3) if m[int((h - y) * ppu), int(x * ppu)] else None
    for s in (-1, 1):                                                # scrolls fill the corners of the field
        for x, y, r, t0 in ((43.5, 21.5, 3.6, 200), (32.5, 33.5, 3.6, 180)): c.volute(cx + s * x, y, r, 1.4, 90 + s * (t0 - 90), .75, 1.6, .4, cw=-s); c.flame(cx + s * (x - 2), y + 1, 6.0, 3.8, 90 - s * 48, 1.3, .4, curl=.3 * s)
    c.ridge(a, 3.6, 2.2, 1.6, .4); c.groove(a, 1.7, 1.3); c.pearls(a, .95, 1.5, 1.7, 2.25)
    q = c.H < 0; c.H[q] = 0; c.rect(cx - 50, 3.2, cx + 50, 4.2, 2.4, .3); c.rect(cx - 47, 14.0, cx + 47, 15.6, 2.3, .4)
    L = Carve(w, h, ppu, layer=True)
    for i in range(12): v = (i - 5.5) * 7.3; kneeler(L, cx + v, 4.0, .52, mirror=v > 0, small=True)
    for s in (-1, 1):
        for v, k in ((21, .98), (34, .82)): kneeler(L, cx + s * v, 15.4, k, mirror=s > 0)
    c.over(L, .3); b = arch_line(cx, 19.0, 11.0, 21.0, 2.6, 41); c.H[(np.abs(c.x - cx) < 10.6) & (c.y > 16) & (c.y < 19 + 20 * np.sqrt(np.clip(1 - ((c.x - cx) / 11) ** 2, 0, 1)))] = .5; border_flames(c, b, 11, 3.2, 5.2, 3.2, 2.2, .4); c.ridge(b, 1.2, 1.8, .9)
    c.lotus_row(cx - 11.5, cx + 11.5, 15.6, 3.6, 9, 3.6, .5); L = Carve(w, h, ppu, layer=True); seated(L, cx, 19.2, .86, 7.0); c.over(L, .8)
    for s in (-1, 1): naga_fan(c, cx + s * 61.5, 1.2, 1.12, s)
    wear(c, .34, 37, .9, keep=[(cx, 32, 10)]); return c


ANT = (52.0, 46.0)


def antefix(ppu=9.0):
    """the small fronton that stands in the middle of each tower storey, 52 x 46 u: naga-ended arch, flames, one figure in prayer"""
    w, h = ANT; c = Carve(w, h, ppu); cx = w / 2; a = arch_line(cx, 5.5, 17.2, 26.0, 4.0, 81, lobes=3, cusp=.12); border_flames(c, a, 17, 4.4, 9.0, 4.6, 2.4, .3, spread=.95); c.H[c.inside(a, 2.0)] = .3; c.lotus_row(cx - 20, cx + 20, .1, 3.2, 14, 2.6, .6); c.rect(cx - 20, 3.2, cx + 20, 4.4, 2.5, .3)
    for s in (-1, 1): c.volute(cx + s * 11.6, 13, 2.6, 1.3, 90 + s * 90, .55, 1.3, .3, cw=-s); c.volute(cx + s * 9.4, 20, 2.2, 1.3, 90 + s * 70, .5, 1.3, .3, cw=-s)
    c.ridge(a, 2.0, 1.8, 1.2, .4); c.groove(a, .8, .8); c.pearls(a, .55, 1.0, 1.6); L = Carve(w, h, ppu, layer=True); seated(L, cx, 5.2, .92, 8.0); c.over(L, .4)
    for s in (-1, 1): naga_fan(c, cx + s * 18.6, .6, .56, s, heads=3)
    wear(c, .4, 53, .9); return c


PIL = (20.0, 118.0)


# spalls on the four arrises: (from, to, depth) in carving units. P = the arrises where a face of kind 0 has its right edge, Q its left edge
CHIPS = {'P': ((6.5, 15.0, 1.4), (48.5, 65.0, 1.9), (95.0, 103.0, 1.2)), 'Q': ((24.5, 34.5, 1.5), (74.5, 96.0, 2.0))}
_CK = (0, .09, .27, .50, .74, 1.0); _CD = (0, .72, 1.0, .58, .38, 0)      # a steep step below, thinning out upward, as a flake comes off


def chip_depth(kind, z):
    """how much an arris has lost at height z"""
    z = np.asarray(z, float); d = np.zeros_like(z)
    for a, b, q in CHIPS[kind]: d = np.maximum(d, q * np.interp(z, a + (b - a) * np.array(_CK), _CD, left=0, right=0))
    return d


def pillar_face(kind=0, ppu=10.0):
    """one side of a gallery pillar, 20 x 118 u: an ascetic at prayer in a niche at the foot, above him a rinceau that fills the face from
    fillet to fillet with curls and small leaves, a fringe of leaves under the capital. kind 0 and 1 stand side by side on the shaft: the scroll
    runs the other way and the damage is elsewhere"""
    w, h = PIL; c = Carve(w, h, ppu); cx = w / 2; m = -1 if kind else 1; c.rect(-1, -1, 1.7, h + 1, .60, .2); c.rect(w - 1.7, -1, w + 1, h + 1, .60, .2)
    for s in (-1, 1): c.pearls([(cx + s * 7.6, 1), (cx + s * 7.6, h - 1)], .42, .42, .02)
    c.rect(2, 0, w - 2, 1.2, .6, .2); c.lotus_row(3.2, w - 3.2, 1.2, 3.0, 5, 1.0); L = Carve(w, h, ppu, layer=True); seated(L, cx, 4.4, .72, 8.0); L.H = np.where(L.H > -5, L.H * .80, L.H)
    y0, y1, n = 35.0, 109.4, 7; H_ = (y1 - y0) / n
    for i in range(-1, 3 * n + 2):                                         # the ground: small leaves on both sides, turned with the scroll
        for q in (-1, 1): y = y0 + (i + .5 * (q > 0)) * H_ / 3; c.flame(cx + q * 5.0, y, 3.5, 2.6, 90 - q * 52, .50, .02, curl=.35 * q, veins=1); c.flame(cx + q * 2.6, y + 1.1, 3.0, 2.2, 90 - q * 20, .42, .02, curl=-.3 * q, veins=1)
    c.H[(c.y > y1 + 1.2) | (c.y < y0 - .6)] = np.where(((c.y > y1 + 1.2) | (c.y < y0 - .6))[(c.y > y1 + 1.2) | (c.y < y0 - .6)] & (np.abs(c.x - cx) < 7.0)[(c.y > y1 + 1.2) | (c.y < y0 - .6)] & (c.y > 4.3)[(c.y > y1 + 1.2) | (c.y < y0 - .6)], 0, c.H[(c.y > y1 + 1.2) | (c.y < y0 - .6)])
    t = np.linspace(0, 1, 130); c.ridge(np.stack([cx + m * 4.5 * np.sin(t * n * np.pi), y0 + (y1 - y0) * t], 1), .72, .92, .05); c.groove(np.stack([cx + m * 4.5 * np.sin(t * n * np.pi), y0 + (y1 - y0) * t], 1), .20, .22)
    for i in range(n):
        y = y0 + H_ * (i + .5); s = m * (1 if i % 2 == 0 else -1); X = cx - s * 1.5; c.volute(X, y, 4.1, 1.45, 90 - s * 90, .66, .98, .05, cw=s, eye=False); c.rosette(X, y, 1.9, 6, 1.02, .05)
        for a_ in (100, 148, 196, 244): q = np.radians(a_ if s > 0 else 180 - a_); c.flame(X + 3.9 * np.cos(q), y + 3.9 * np.sin(q), 3.3, 2.5, np.degrees(q) - s * 34, .85, .05, curl=.4 * s, veins=2)
        for d_ in (-1, 1): c.flame(cx + s * 4.6, y + d_ * 2.4, 3.8, 2.4, 90 - s * 90 + s * d_ * 66, .86, .05, curl=.3 * d_ * s, veins=2)
        c.dot(cx + s * 6.3, y, .55, .7, .05)
    c.over(L, .1); a = arch_line(cx, 13.0, 6.2, 11.5, 2.2, 41); border_flames(c, a, 11, 2.8, 5.4, 2.8, .9, .05); c.ridge(a, .85, .75, .35)
    for s in (-1, 1): c.ridge([(cx + s * 6.2, 4.2), (cx + s * 6.2, 13)], .75, .7, .3)
    c.rect(2.4, 33.4, w - 2.4, 34.6, .8, .25); c.rect(2, h - 2, w - 2, h, .8, .2); [c.flame(cx + x, h - 1.6, 5.6, 2.8, 270, .9, .05, curl=0, veins=2) for x in (-5.2, -2.6, 0, 2.6, 5.2)]; wear(c, .36, 95 + 11 * kind, .8, keep=[(cx, 18, 6)])
    for e, k in ((c.x if not kind else w - c.x, 'Q'), (w - c.x if not kind else c.x, 'P')):      # where an arris has spalled the carving is gone beside it
        d = chip_depth(k, c.y); r_ = 1.3 * d + .5 * d * fbm(c.x * .5, c.y * .5, 3.0 + kind, 3, seed=96); q = ss(1.0, .75, e / np.maximum(r_, 1e-3)) * (d > .05); c.H = c.H * (1 - q) + q * (.25 + .16 * fbm(c.x * .7, c.y * 1.3, 2.0, 3, seed=97)); c.scar = np.maximum(c.scar, q)
    return c


LEAF = (32.0, 110.0)


def door_leaf(ppu=9.0):
    """one leaf of a false door, 32 x 110 u, cut as if of timber: frame of stiles and rails, a middle stile with bosses, sunk panels full of
    rinceaux. The right edge is the middle of the meeting stile (the other leaf is the mirror image)"""
    w, h = LEAF; c = Carve(w, h, ppu); c.rect(0, 0, w, h, 2.6, .25); f = Carve(w, h, ppu); f.H[:] = 0
    for y0, y1 in ((5, 34), (39, 69), (74, 105)):
        x0, x1 = 4.4, 23.6; q = (c.x > x0) & (c.x < x1) & (c.y > y0) & (c.y < y1); e = np.minimum(np.minimum(c.x - x0, x1 - c.x), np.minimum(c.y - y0, y1 - c.y)); c.H[q] = (2.6 - 2.1 * np.clip(e / .5, 0, 1))[q]; cx = (x0 + x1) / 2; m = (y0 + y1) / 2
        c.pearls([(x0 + 1.4, y0 + 1.4), (x1 - 1.4, y0 + 1.4), (x1 - 1.4, y1 - 1.4), (x0 + 1.4, y1 - 1.4), (x0 + 1.4, y0 + 1.4)], .55, .9, .5)
        c.rosette(cx, m, 4.6, 8, 2.2, .5)
        for t in (-1, 1):
            c.ridge(spline([(cx, m + t * 4), (cx + 1.2 * t, m + t * 8), (cx, m + t * 12.6)], 12), .55, 1.3, .5)
            for s in (-1, 1): c.volute(cx + s * 4.0, m + t * 8.6, 3.1, 1.35, 90 + s * 90, .55, 1.6, .5, cw=-s * t); c.flame(cx + s * 4.6, m + t * 3.0, 5.4, 2.6, 90 * t - s * t * 38, 1.4, .5, curl=.3 * s * t)
    c.rect(27.6, 0, w + 5, h, 4.6, .6); c.ridge([(32, 1), (32, h - 1)], 1.7, 1.0, 4.3)
    for y in np.linspace(8, h - 8, 7): c.rosette(32, y, 3.0, 8, 1.3, 4.7)
    for y in (2.4, 36.6, 71.6, 107.4): c.pearls([(1.2, y), (25.4, y)], .8, 1.0, 2.5, 2.6)
    wear(c, .34, 67, .7); return c


# ================================================================ 2. height image -> adaptive mesh
_REL = {}


def relief(name):
    """the carving `name`, drawn once per run; also registers its height function for the shader"""
    if name not in _REL:
        LAZY[name]()
    return _REL[name]


def outline(c, z=.35, close=1.4, n=720, y0=None):
    """silhouette of a free-standing carving seen from its foot: star-shaped polygon (closed over the gaps between leaves)"""
    m = ndimage.binary_closing(np.pad(c.H > z, 40), iterations=int(close * c.p / 1.4))[40:-40, 40:-40]; m = ndimage.binary_fill_holes(m); cx, cy = c.w / 2, 2.0 if y0 is None else y0; a = np.linspace(0, np.pi, n); r = np.linspace(0, np.hypot(c.w, c.h), 900)
    X, Y = cx + np.outer(np.cos(a), r), cy + np.outer(np.sin(a), r); q = ndimage.map_coordinates(m.astype(np.float32), [np.clip((c.h - Y) * c.p, 0, m.shape[0] - 1), np.clip(X * c.p, 0, m.shape[1] - 1)], order=0) > .5; q &= (X >= 0) & (X <= c.w) & (Y <= c.h); R = r[np.where(q.any(1), 899 - np.argmax(q[:, ::-1], 1), 0)]
    p = np.stack([cx + np.cos(a) * R, cy + np.sin(a) * R], 1); return np.vstack([[p[0, 0], 0], p, [p[-1, 0], 0]])


def simplify(p, tol):
    """Douglas-Peucker on an open line"""
    p = np.asarray(p, float)
    if len(p) < 3: return p
    d = p[-1] - p[0]; l = np.linalg.norm(d); e = np.abs(d[0] * (p[:, 1] - p[0, 1]) - d[1] * (p[:, 0] - p[0, 0])) / l if l > 1e-9 else np.linalg.norm(p - p[0], axis=1); i = int(np.argmax(e))
    return p[[0, -1]] if e[i] < tol else np.vstack([simplify(p[:i + 1], tol)[:-1], simplify(p[i:], tol)])


def tin(name, n, poly=None, W=None, Hh=None, box=None, zk=1.0, mat='kh', skirt=1.5, dens=1.0, part=None, smooth=.35, own=None, rim=None, edge='wall', fixed=False):
    """the carving as a triangle net of about 2 n triangles, points put where the error is greatest; x right, z up, relief toward -y,
    ground at y = 0, foot at z = 0. W, Hh: size (default its own); box (x0, y0, x1, y1): cut-out in carving units; poly: outline in carving
    units (None = the rectangle); skirt: depth of the closing edge behind the ground; own: this piece has texels
    of its own (chart name kh.<name>.<own>) instead of sharing the carving's chart; rim: height of the border points (sides that must meet);
    edge: stone of the closing edge, 'wall', 'trim' or 'self' (the carving's own skin turned over the edge); fixed: poly comes from conform(), its points
    are the border's and no others, so two nets over the same outline meet point for point"""
    c = relief(name); x0, y0, x1, y1 = box or (0, 0, c.w, c.h); W = W or (x1 - x0); Hh = Hh or (y1 - y0); sx, sy = W / (x1 - x0), Hh / (y1 - y0); H_ = ndimage.gaussian_filter(c.H, smooth * c.p); st = max(1, int(c.p / 3.0)); G = H_[::st, ::st]
    f = lambda p: ndimage.map_coordinates(H_, [np.clip((c.h - p[:, 1]) * c.p - .5, 0, H_.shape[0] - 1), np.clip(p[:, 0] * c.p - .5, 0, H_.shape[1] - 1)], order=1)
    gy, gx = np.mgrid[0:G.shape[0], 0:G.shape[1]]; Q = np.stack([(gx.ravel() * st + .5) / c.p, c.h - (gy.ravel() * st + .5) / c.p], 1); m = (Q[:, 0] > x0) & (Q[:, 0] < x1) & (Q[:, 1] > y0) & (Q[:, 1] < y1)
    if poly is None: poly = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], float)
    poly = np.asarray(poly, float)
    ip = lambda q: _inpoly(poly, q); m &= ip(Q); Q = Q[m]; z = f(Q); per = np.linalg.norm(np.roll(poly, -1, 0) - poly, axis=1); bn = max(8, int(n * .22)); step = per.sum() / bn; B = []
    for i, l in enumerate(per):                                         # the rim, its points where the relief on it changes
        a, b = poly[i], poly[(i + 1) % len(poly)]; k = max(1, int(round(l / step))) if not fixed else 1; t = np.linspace(0, 1, 60)[:, None]; e = np.column_stack([t[:, 0] * l, f(a + (b - a) * t)]); ks = [0, 59]
        while len(ks) - 1 < k: q = np.sort(ks); er = np.abs(e[:, 1] - np.interp(np.arange(60), q, e[q, 1])) + 1e-4 * np.min(np.abs(np.arange(60)[:, None] - q), 1); ks.append(int(np.argmax(er)))
        B.append(a + (b - a) * t[np.sort(ks)[:-1]])
    B = np.vstack(B); P = B.copy(); r = np.random.RandomState(3)
    if fixed: a, b = poly, np.roll(poly, -1, 0); q = np.concatenate([(np.linalg.norm(x[:, None] - (a + b)[None] / 2, axis=2) > per[None] / 2 + .02).all(1) for x in np.array_split(Q, max(1, len(Q) // 4000))]); Q, z = Q[q], z[q]      # no point may break an edge of the outline
    while len(P) < n:
        D = Delaunay(P); s = D.find_simplex(Q); ok = s >= 0; T = D.transform[s]; b = np.einsum('ijk,ik->ij', T[:, :2], Q - T[:, 2]); b = np.column_stack([b, 1 - b.sum(1)]); e = np.where(ok, np.abs((f(P)[D.simplices[s]] * b).sum(1) - z), 0); add = max(6, min(int(len(P) * .5), n - len(P)))
        o = np.argsort(-e)[:add * 12]; _, first = np.unique(s[o], return_index=True); o = o[np.sort(first)][:add]; o = o[e[o] > .02]
        if not len(o): break
        P = np.vstack([P, Q[o]])
    D = Delaunay(P); F = D.simplices; q = P[F].mean(1); F = F[ip(q)]; a = P[F]; ar = (a[:, 1, 0] - a[:, 0, 0]) * (a[:, 2, 1] - a[:, 0, 1]) - (a[:, 1, 1] - a[:, 0, 1]) * (a[:, 2, 0] - a[:, 0, 0]); F = np.where((ar > 0)[:, None], F, F[:, [0, 2, 1]])[np.abs(ar) > 1e-5]
    g = geo.Mesh(); g.V = np.column_stack([(P[:, 0] - (x0 + x1) / 2) * sx, -f(P) * zk, (P[:, 1] - y0) * sy]); g.N = np.tile([0, -1.0, 0], (len(P), 1)); g.T = np.column_stack([P[:, 0] / c.w, P[:, 1] / c.h]); g.F = F.astype(np.int64); g.FC = np.zeros(len(F), np.int64); g.FP = np.zeros(len(F), np.int64)
    g.charts = [dict(w=c.w * sx, h=c.h * sy, mat=mat)]; g.parts = [part or frame()]; named(g, 'kh.' + name, hf='kh.' + name, rh=float(np.quantile(c.H, .95)), dens=dens)
    if own:
        nm = 'kh.%s.%s' % (name, own); g.T = (P - [x0, y0]) / [x1 - x0, y1 - y0]; h0 = c.get(); K.HF[nm] = lambda u, v: h0((x0 + np.asarray(u) * (x1 - x0)) / c.w, (y0 + np.asarray(v) * (y1 - y0)) / c.h); g.charts[0].update(w=W, h=Hh, rel='kh.' + name, box=(x0, y0, x1, y1)); named(g, nm, hf=nm)
    if rim is not None: g.V[:len(B), 1] = -rim
    if skirt:                                                           # closing edge: open border edges of the net run back into the wall
        E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); key = np.sort(E, 1); _, i, k = np.unique(key, axis=0, return_index=True, return_counts=True); E = E[i[k == 1]]; A, C = g.V[E[:, 0]], g.V[E[:, 1]]; back = lambda v: np.column_stack([v[:, 0], np.full(len(v), skirt), v[:, 2]]); d = C - A; nn = np.column_stack([d[:, 2], 0 * d[:, 0], -d[:, 0]]); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9
        s = geo.Mesh(); k = len(E); s.V = np.vstack([A, C, back(C), back(A)]); s.N = np.tile(nn, (4, 1)); i = np.arange(k); s.F = np.vstack([np.column_stack([i, i + 2 * k, i + k]), np.column_stack([i, i + 3 * k, i + 2 * k])]); ta, tc = g.T[E[:, 0]], g.T[E[:, 1]]; u = np.concatenate([ta, tc, tc, ta]); s.T = u; s.FC = np.zeros(2 * k, np.int64); s.FP = s.FC.copy(); s.charts = [dict(g.charts[0])]; s.parts = g.parts
        cum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(B, axis=0), axis=1))]); la = cum[np.minimum(E.min(1), len(B) - 1)]; dl = np.linalg.norm(d, axis=1); fw = E[:, 1] > E[:, 0]; a_, c_ = np.where(fw, la, la + dl), np.where(fw, la + dl, la); y = s.V[:, 1]; s.T = suv(np.concatenate([a_, c_, c_, a_]), STRIP['top'][0] + 1 + y - y.min()); s.charts[0] = dict(w=1.0, h=1.0, mat='~tv_kh_stone')
        if edge == 'self': t = np.clip((y - y.min()) / max(np.ptp(y), 1e-6), 0, 1) * 1.6; s.T = u - np.tile(nn[:, [0, 2]], (4, 1)) * (t[:, None] + .1) / [c.w, c.h]; s.charts[0] = dict(g.charts[0])
        elif edge != 'wall': s.T = tuv(s.T[:, 0] * WALL_S, 14.8 + np.clip(y - y.min(), 0, 7)); s.charts[0]['mat'] = '~tv_kh_trim'
        g.add(s); g.parts = g.parts[:1]; g.FP[:] = 0
    return g


def conform(p, step=1e9):
    """an outline whose every edge must turn up in a Delaunay net over it: edges are halved until no other corner lies in the circle over them"""
    p = np.asarray(p, float)
    for _ in range(14):
        q = np.roll(p, -1, 0); c, r = (p + q) / 2, np.linalg.norm(q - p, axis=1) / 2; d = np.linalg.norm(p[:, None] - c[None], axis=2) - r[None]; n = len(p); i = np.arange(n); d[i, i] = d[(i + 1) % n, i] = 9; bad = ((d < .01).any(0) & (r > .15)) | (2 * r > step)
        if not bad.any(): break
        p = np.vstack([np.vstack([a, m]) if b else a[None] for a, m, b in zip(p, c, bad)])
    return p


def cdt(ring, inner=()):
    """triangles of a simple outline (counter-clockwise) with free points inside; every edge of the outline is kept: ears first, then points and flips"""
    A = np.vstack([ring, np.reshape(inner, (-1, 2))]).astype(float); n = len(ring); cr = lambda a, b, c: (A[b, 0] - A[a, 0]) * (A[c, 1] - A[a, 1]) - (A[b, 1] - A[a, 1]) * (A[c, 0] - A[a, 0]); T = [list(t) for t in geo.ear_clip(A[:n])]
    def flips():
        for _ in range(60):
            E = {}; done = True
            for i, t in enumerate(T):
                for k in range(3): E[(t[k], t[(k + 1) % 3])] = (i, t[(k + 2) % 3])
            used = set()
            for (a, b), (i, c) in list(E.items()):
                if a > b or (b, a) not in E: continue
                j, d = E[(b, a)]
                if i in used or j in used or cr(a, d, c) < 1e-7 or cr(d, b, c) < 1e-7: continue
                g = lambda p, q, r: np.arctan2(abs(cr(p, q, r)), float((A[q] - A[p]) @ (A[r] - A[p])))
                if g(c, a, b) + g(d, a, b) > np.pi + 1e-6: T[i], T[j] = [a, d, c], [d, b, c]; used |= {i, j}; done = False
            if done: break
    flips()
    for p in range(n, len(A)):
        for i, t in enumerate(T):
            if all(cr(t[k], t[(k + 1) % 3], p) > 1e-6 for k in range(3)): a, b, c = t; T[i] = [a, b, p]; T += [[b, c, p], [c, a, p]]; break
        flips()
    return np.array(T, np.int64)


def seal(m, skin, keep=lambda X: False, tol=.004, big=60, area=.004):
    """closes what is left open between nets that should meet: the free edges are followed round and every loop gets a lid. skin(points, normal) ->
    (chart, T); keep(loop points): this loop stays open. What is thinner than `area` is left alone"""
    q = np.round(m.V / tol).astype(np.int64); _, first, w = np.unique(q, axis=0, return_index=True, return_inverse=True); w = w.ravel(); F = w[m.F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]; cnt = {}
    for a, b in np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]).tolist(): cnt[(a, b)] = cnt.get((a, b), 0) + 1
    nx = {}
    for (a, b), k in cnt.items():
        for _ in range(k - cnt.get((b, a), 0)): nx.setdefault(b, []).append(a)          # the lid runs the other way round
    P = m.V[first]; o = geo.Mesh(); n = 0
    while nx:
        a = next(iter(nx)); path = [a]; at = {a: 0}
        while path[-1] in nx:
            c = path[-1]; b = nx[c].pop()
            if not nx[c]: del nx[c]
            if b in at:
                L = path[at[b]:]; [at.pop(x) for x in L[1:]]; path = path[:at[b] + 1]; X = P[L]
                if len(L) > 2 and len(L) <= big and not keep(X):
                    d = np.roll(X, -1, 0); nn = .5 * np.cross(X - X.mean(0), d - X.mean(0)).sum(0); A = np.linalg.norm(nn)
                    if A > area:
                        nn = nn / A; t = np.cross(nn, [0, 0, 1.0] if abs(nn[2]) < .8 else [0, 1.0, 0]); t /= np.linalg.norm(t); r = np.cross(nn, t); T = geo.ear_clip(np.column_stack([X @ t, X @ r])); g = geo.Mesh(); g.V = X; g.F = np.array(T, np.int64).reshape(-1, 3); f = g.face_normals() @ nn < 0; g.F[f] = g.F[f][:, ::-1]; g.N = np.tile(nn, (len(X), 1)); ch, g.T = skin(X, nn); g.charts = [ch]; g.FC = np.zeros(len(g.F), np.int64); g.FP = g.FC.copy(); g.parts = [frame()]; o.add(g); n += 1
                if path[-1] not in nx and len(path) == 1: break
            else: at[b] = len(path); path.append(b)
    if n: o.parts = [frame()]; o.FP[:] = 0; m.add(o)
    return m


def fin(m, lod, lo, hi):
    """last step of every model: faces without area out, LOD0 to the old bounds"""
    a = m.V[m.F]; q = np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1) > 6e-4; m.F, m.FC, m.FP = m.F[q], m.FC[q], m.FP[q]; return K.fit0(m, lod, lo, hi)


def _inpoly(poly, q):
    """points in polygon, even-odd"""
    x, y = q[:, 0], q[:, 1]; r = np.zeros(len(q), bool); a = poly; b = np.roll(poly, -1, 0)
    for (x0, y0), (x1, y1) in zip(a, b):
        if y0 != y1: r ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return r


# ================================================================ 3. masonry and trim materials
# ==== TILES BEGIN
BASE, GREY_, PINK, ALGAE, WHITE = c3(0.455, 0.42, 0.345), c3(0.365, 0.37, 0.325), c3(0.475, 0.39, 0.315), c3(0.135, 0.14, 0.12), c3(0.62, 0.62, 0.55)
FILM_DK, FILM, FILM_GG, CRUST = c3(0.118, 0.122, 0.082), c3(0.178, 0.186, 0.112), c3(0.268, 0.278, 0.205), c3(0.565, 0.575, 0.505)      # wet film in a joint, moss, its dry grey-green rim, crustose lichen
WALL_S, LAT_S, TRIM_W, TRIM_H, STONE_S = 160.0, 128.0, 128.0, 64.0, 128.0


def layout(S, courses, lo, hi, seed):
    """courses of a dry-laid wall that repeats every S u: [(z0, z1, [joint positions 0..S])]; joints are broken against the course below"""
    r = np.random.RandomState(seed); z = 0.0; out = []; prev = None
    for hc in courses:
        best = None
        for _ in range(60):
            n = int(round(S / r.uniform(lo, hi))); w = r.uniform(.72, 1.28, n); x = (np.cumsum(w) / w.sum() * S + r.uniform(0, S)) % S; x = np.sort(x)
            g = 9 if prev is None else np.min(np.abs((x[:, None] - prev[None] + S / 2) % S - S / 2))
            if best is None or g > best[0]: best = (g, x)
        prev = best[1]; out.append((z, z + hc, prev)); z += hc
    return out


WALL = layout(WALL_S, (15, 17, 13, 18, 16, 14, 19, 15, 17, 16), 21, 31, 8)
LAT = layout(LAT_S, (15, 17, 16, 16, 14, 18, 16, 16), 25, 38, 5)


def film_colour(col, t, dry, grain):
    """growth of thickness t (0..1) over a stone: first a damp grey halo, then the dark film, moss where it is thick, grey-green where it dries
    (dry 0..1). Nothing here has an edge: all ramps are wide"""
    col = mix(col, col * c3(.56, .57, .54), ss(.02, .55, t) * .85); mc = mix(mix(FILM_DK, FILM, ss(.35, .95, t)), FILM_GG, np.clip(dry, 0, 1) * .75); return mix(col, mc * (1 + .14 * np.clip(grain, -2, 2))[..., None], ss(.16, .95, t) * .80)


def lichen2d(shape, ppu, seed, colonies, wy=True, spread=(1.5, 7.0)):
    """crustose lichen as an opacity image that repeats sideways: colonies of round thalli, most of them tiny, a few large ones that have died
    back in the middle and only show a ring"""
    H_, W_ = shape; A = np.zeros(shape, np.float32); r = np.random.RandomState(seed)
    for _ in range(colonies):
        cx, cy, sp, a0 = r.uniform(0, W_), r.uniform(0, H_), r.uniform(*spread) * ppu, r.uniform(.5, 1)
        for _ in range(r.randint(3, 30)):
            R = min(2.3, .15 * (1 - r.rand()) ** -.70) * ppu; x, y = cx + r.normal(0, sp), cy + r.normal(0, sp * .8); m = int(R * 1.3) + 2; yy, xx = np.mgrid[-m:m + 1, -m:m + 1]; an = np.arctan2(yy, xx); p = r.uniform(0, 6.28, 3); d = np.hypot(xx, yy) / R * (1 + .09 * np.sin(3 * an + p[0]) + .07 * np.sin(5 * an + p[1]) + .05 * np.sin(11 * an + p[2]))
            f = ss(1.08, .80, d) * (.80 if R < .8 * ppu else .30 + .60 * ss(.40, .82, d)) * a0 * r.uniform(.6, 1); iy, ix = int(y) + np.arange(-m, m + 1), (int(x) + np.arange(-m, m + 1)) % W_; ok = np.ones(len(iy), bool) if wy else (iy >= 0) & (iy < H_); q = np.ix_(iy[ok] % H_, ix); A[q] = np.maximum(A[q], f[ok])
    return A


def runs2d(shape, ppu, S, seed, wy=True):
    """rain stains, each on its own: S = [(x, y from the top, length, half width, strength)] in units. They start hard at a joint or a drip edge,
    wander, spread and thin out downward; fibres of clean stone run through them"""
    H_, W_ = shape; A = np.zeros(shape, np.float32); r = np.random.RandomState(seed); R_ = max(shape)
    for x, y, L, w, a in S:
        n = max(4, int(L * ppu)); t = np.arange(n) / n; p = r.uniform(0, 6.28, 4); wan = w * .55 * (np.sin(t * L * .16 + p[0]) - np.sin(p[0])) + w * .3 * np.sin(t * L * .43 + p[1]); wid = w * (.60 + .75 * t ** .6) * (1 + .22 * np.sin(t * L * .31 + p[2])); env = ss(0, min(.12, .5 / L), t) * (1 - t) ** r.uniform(.55, 1.6)
        m = int(3.4 * w * ppu) + 2; xx = np.arange(-m, m + 1) / ppu; k = a * env[:, None] * np.exp(-np.abs((xx[None] - wan[:, None]) / wid[:, None]) ** 2.2); iy, ix = int(y * ppu) + np.arange(n), (int(x * ppu) + np.arange(-m, m + 1)) % W_; ok = np.ones(n, bool) if wy else (iy >= 0) & (iy < H_)
        if len(ix) > W_: continue
        q = np.ix_(iy[ok] % H_, ix); A[q] = 1 - (1 - A[q]) * (1 - k[ok])
    c = lambda fu, fv, o, s: tnoise(R_, fu, fv, o, seed + s)[:H_, :W_]; return np.clip(A * (1 + .24 * c(300, 5, 2, 1) + .26 * c(70, 4, 3, 2) + .12 * c(20, 20, 4, 3)), 0, 1)


def cracks2d(shape, ppu, seed, n, L=(6, 26), wy=True):
    """distance (units) to a few wandering cracks, periodic sideways"""
    from PIL import Image, ImageDraw
    H_, W_ = shape; im = Image.new('L', (W_, H_), 0); d = ImageDraw.Draw(im); r = np.random.RandomState(seed)
    def walk(x, y, a, l, dep=0):
        k = max(3, int(l / .8)); a = a + np.cumsum(r.normal(0, .10, k)) + r.normal(0, .55, k) * r.uniform(.5, 1, k); p = np.column_stack([x + np.cumsum(np.cos(a)) * .8, y + np.cumsum(np.sin(a)) * .8]) * ppu
        for i in range(k - 1):                                         # opens in the middle, closes to a hair at the end, never of one width
            w_ = 255 if dep == 0 and .12 < i / k < .75 and r.rand() < .8 else 120
            for o in (-W_, 0, W_): d.line([(p[i, 0] + o, p[i, 1]), (p[i + 1, 0] + o, p[i + 1, 1])], fill=w_, width=1)
        if dep < 2 and r.rand() < .6: i = r.randint(1, k); walk(p[i, 0] / ppu, p[i, 1] / ppu, a[i] + r.choice([-1, 1]) * r.uniform(.5, 1.1), l * .5, dep + 1)
    for _ in range(n): walk(r.uniform(0, W_ / ppu), r.uniform(0, H_ / ppu), r.uniform(0, 6.28), r.uniform(*L))
    pad = int(4 * ppu); m = np.pad(np.asarray(im), ((0, 0), (pad, pad)), mode='wrap'); e = lambda q: ndimage.distance_transform_edt(~q)[:, pad:-pad] / ppu; n_ = tnoise(max(shape), 60, 60, 2, seed)[:H_, :W_]; return np.minimum(e(m > 200) / np.clip(.95 + .45 * n_, .35, 1.7), e(m > 0) / np.clip(.42 + .22 * n_, .12, .8)).astype(np.float32)


def terraces(n, k, soft=.16):
    """bedding planes laid open: a smooth field cut into flat steps with crisp risers"""
    q = n * k; f = q - np.floor(q); return (np.floor(q) + ss(0, soft, f)) / k


def stone_tex(h, ppu, seed, tone=1.0, tint=0.5, wet=None, moss=0.5, laterite=False, runs=None, wy=True, lichen=30, soil=None):
    """colour of a weathered stone surface from its height image (rows down). Growth follows water: it starts in joints, cracks and hollows
    (cavity at three scales), likes surfaces that look up, needs damp ground (a slow moisture field), and leaves the ridges that rain washes.
    wet = extra dampness image (joints), runs = rain stains (runs2d), soil = washed-in dirt 0..1"""
    R_ = max(h.shape); T = lambda fu, fv, o, sd: tnoise(R_, fu, fv, o, seed + sd)[:h.shape[0], :h.shape[1]]; md = 'wrap' if wy else ('nearest', 'wrap'); G = lambda a, s: ndimage.gaussian_filter(a, s * ppu, mode=md); b1, b2, b3 = G(h, .4), G(h, 1.6), G(h, 5.0); c1, c2, c3_ = np.clip(b1 - h, 0, .5), np.clip(b2 - h, 0, .6), np.clip(b3 - h, 0, .8); cav = np.clip(c1 * 1.7 + c2 * .7, 0, 1); crest = np.clip((h - b1) * 1.6 + (h - b2) * .45, 0, 1)
    big, mid, grain, fine, vert = T(2, 2, 4, 1), T(9, 9, 5, 2), T(256, 256, 3, 3), T(110, 110, 3, 6), T(11, 4, 5, 8); damp = T(5, 5, 3, 7); up = np.clip(G(np.roll(h, -1, 0) - np.roll(h, 1, 0), .06) * ppu * .5, -1, 1); up = up if wy else up * (np.arange(len(h))[:, None] > 1) * (np.arange(len(h))[:, None] < len(h) - 2)     # up > 0: the surface looks up
    a, b, p = (BASE, GREY_, PINK) if not laterite else (c3(.300, .252, .208), c3(.252, .220, .188), c3(.335, .286, .226)); col = mix(a, b, ss(-.8, 1.1, big + .4 * mid)); col = mix(col, p, np.clip(tint, 0, 1)); col = col * (np.asarray(tone) * (.96 + .05 * grain + .05 * mid))[..., None]
    if laterite: col = mix(col, c3(.150, .140, .125) * (1 + .12 * grain)[..., None], ss(-.1, 1.5, mid + .5 * fine + .3 * big) * .62)                              # iron crust gone black
    al = ss(.2, 2.2, mid + .5 * big + .25 * fine) * .42; col = mix(col, col * c3(.50, .52, .49), al * (1 - .6 * crest)); al = ss(.65, 2.4, .8 * damp + .75 * vert + .28 * fine) * (.56 if wy and not laterite else .40); col = mix(col, ALGAE * 1.45, al * (1 - .55 * crest)); col = mix(col, col * .40, cav * .80); col = mix(col, col * 1.24 + .008, crest * .55)
    m = np.clip(.45 + .42 * damp + .25 * big, 0, 1.25); src = 2.0 * c1 + 1.7 * c2 + .9 * c3_ + .30 * np.clip(up, 0, 1) + (0 if wet is None else wet); src = .55 * src + .45 * G(src, .55); t = np.clip(src * (.35 + 1.05 * m) * (.55 + .9 * moss) - .17 + .10 * moss * (m - .5), 0, 1.4); t = t * (1 - .75 * crest); t = np.clip(t * (1 + .30 * fine + .20 * grain), 0, 1)                    # thin where the edge breaks up into specks
    if soil is not None: col = mix(col, c3(.255, .200, .145) * (1 + .10 * grain)[..., None], np.clip(soil, 0, 1) * .75)
    if runs is not None: col = mix(col, ALGAE * (1.05 + .20 * grain)[..., None], np.clip(runs * (1 - .45 * crest), 0, .82))
    col = film_colour(col, t, .5 + .5 * fine - .55 * m + .35 * crest, grain)
    if lichen: l = lichen2d(h.shape, ppu, seed + 77, lichen, wy) * (1 - np.clip(1.5 * t, 0, 1)) * (1 - .6 * np.clip(cav * 2, 0, 1)) * (1 if runs is None else 1 - .8 * runs); col = mix(col, CRUST * (.92 + .10 * grain + .06 * fine)[..., None], l * .66)
    else: l = 0
    ao = np.clip(1 - .75 * cav, .25, 1); return dict(color=np.clip(col, 0, 1), rough=np.clip(.86 + .03 * grain + .08 * t - (0 if runs is None else .10 * runs), 0, 1), ao=ao, moss=t, grain=grain, mid=mid, fine=fine, grow=.13 * t * (.55 + .30 * fine + .18 * grain) + .025 * l)


def masonry_tex(LY, S, res, seed, laterite=False):
    """the wall of layout LY as a tile: every block its own tone, dressing and slight dish, its edges worn round, corners lost first"""
    y, x = np.mgrid[0:res, 0:res].astype(np.float32); x = (x + .5) / res * S; z = S - (y + .5) / res * S; ppu = res / S; n1, n2, n3_ = tnoise(res, 10, 10, 4, seed + 11), tnoise(res, 44, 44, 4, seed + 12), tnoise(res, 200, 200, 2, seed + 13)
    d = np.full((res, res), 9, np.float32); tone = np.ones((res, res), np.float32); tint = np.zeros((res, res), np.float32); h = np.zeros((res, res), np.float32); r = np.random.RandomState(seed); runs = []; r2 = np.random.RandomState(seed + 5); cl = tnoise(res, 4, 4, 2, seed + 21)
    for z0, z1, J in LY:
        q = (z >= z0) & (z < z1); X = x[q]; n = len(J); i = np.searchsorted(J, X) % n; a = J[i - 1]; b = J[i]; L = (b - a) % S; u = (X - a) % S; du = np.minimum(u, L - u) + (.22 * n1 + .08 * n2)[q]; dz = np.minimum(z[q] - z0, z1 - z[q]) + (.18 * n1 + .07 * n2)[q]; e = np.minimum(du, dz); c = np.hypot(np.clip(2.6 - du, 0, 9), np.clip(2.6 - dz, 0, 9)); d[q] = np.minimum(e, 2.9 - c * .92)
        t = r.uniform(.80, 1.16, n); g = np.clip(r.normal(.12, .22, n), 0, .7); s1, s2, o = r.uniform(-.012, .012, n), r.uniform(-.02, .02, n), r.uniform(-.12, .12, n); tone[q] = t[i]; tint[q] = g[i]; h[q] = s1[i] * (u - L / 2) + s2[i] * (z[q] - (z0 + z1) / 2) + o[i]
        for xs in [*J, *r2.uniform(0, S, 3)]:                                # water leaves a wall at its joints: a stain here and there, crowded in wet places, none in dry ones
            c_ = cl[int((S - z1) / S * res) % res, int(xs / S * res) % res]
            for _ in range(r2.poisson(np.clip(.42 + .95 * c_, 0, 2.6))): w = float(np.clip(np.exp(r2.normal(-.35, .75)), .22, 4.2)); runs.append((xs + r2.normal(0, 1.0 + .8 * w), S - z1 + r2.choice([0, 0, r2.uniform(0, z1 - z0)]), float(np.clip(np.exp(r2.normal(2.75, .62)), 5, 74)), w, r2.uniform(.22, .85)))
    j = np.exp(-np.clip(d, 0, 9) ** 2 / .055); rnd = np.clip(1 - d / 1.5, 0, 1) ** 2; h = h + .055 * n1 * .9 + .05 * n2 + .018 * n3_ - .55 * j - .32 * rnd
    if laterite:
        f = tnoise(res, 170, 150, 2, seed + 14); f2 = tnoise(res, 95, 80, 2, seed + 17); hole = np.maximum(ss(.75, 1.7, f + .25 * n1), .8 * ss(1.35, 2.1, f2)) * (d > .3); h = h - .17 * hole + .06 * n2 + .03 * n1
    else: ck = cracks2d((res, res), ppu, seed + 31, 15, (5, 17)); sp = ss(1.15, 1.32, tnoise(res, 7, 9, 5, seed + 15) + .10 * n2); h = h - .20 * sp - .22 * np.exp(-(ck / .10) ** 2); tint = np.clip(tint + .55 * sp, 0, 1); hole = ss(1.9, 2.5, tnoise(res, 110, 110, 2, seed + 16)) * ss(0, 1, n1); h = h - .16 * hole
    o = stone_tex(h, ppu, seed, tone, tint * (1 if not laterite else .6), wet=.50 * np.exp(-np.clip(d, 0, 9) / .8) + .55 * np.exp(-np.clip(d, 0, 9) / 2.6) * ss(-.2, 1.6, cl + .45 * n1) + (0 if laterite else .25 * np.exp(-ck / .35)), moss=.50 if not laterite else .42, laterite=laterite, runs=runs2d((res, res), ppu, runs, seed + 41) * (1 if not laterite else .6), lichen=85 if not laterite else 34); o['color'] = o['color'] * (1 - .55 * j - (.32 if laterite else .35) * hole)[..., None]; o['ao'] = np.clip(o['ao'] * (1 - .5 * j), .2, 1); o['height'] = h + o['grow']; o.update(d=ppu, strength=1.0); return o


STRIP = dict(side=(0, 30), low=(30.5, 50), top=(50.5, 90), brk=(90.5, 128))        # y0, y1 on the sheet of loose stones, all of them endless sideways


def stone_sheet(res=2048):
    """dressed stone of loose blocks, four strips that repeat sideways. side / low: an upright face from its lower to its upper arris (damp and
    dirt from below, film creeping down from the top arris, drips); top: a face that lies open to the sky; brk: a break along the bedding"""
    ppu = res / STONE_S; O = {k: np.zeros((res, res, 3) if k == 'color' else (res, res), np.float32) for k in ('color', 'rough', 'ao', 'height')}
    for q, (k, (a, b)) in enumerate(STRIP.items()):
        a, b = a - .25, b + .25; r0, r1 = max(0, int((STONE_S - b) * ppu)), min(res, int((STONE_S - a) * ppu)); H_ = r1 - r0; sh = (H_, res); T = lambda fu, fv, o, s, q=q: tnoise(res, fu, fv, o, 700 + 40 * q + s)[:H_]; Y = ((H_ - np.arange(H_) - .5) / ppu)[:, None]; Hh = H_ / ppu; X = (np.arange(res) / ppu)[None]
        n0, n1, n2, n3_ = T(3, 3, 3, 1), T(9, 9, 4, 2), T(40, 40, 4, 3), T(200, 200, 2, 4); r = np.random.RandomState(900 + q); ck = cracks2d(sh, ppu, 910 + q, dict(side=4, low=3, top=7, brk=3)[k], (7, 24), False); cr = np.exp(-(ck / .11) ** 2)
        if k in ('side', 'low'):
            edge = np.minimum(Hh - Y, Y) + .25 * n1 + .1 * n2; fl = ss(1.15, 1.30, T(6, 8, 5, 5) + .12 * n2); w = ss(.7, 1.6, T(7, 7, 3, 6)); w2 = ss(.7, 1.6, T(6, 6, 3, 7)); tool = .030 * np.sin((X * .55 + Y) * 4.1 + 1.5 * n1) * w + .026 * np.sin((X * -.9 + Y) * 3.6 + 1.5 * n1) * w2; h = .13 * n0 + .06 * n1 + .045 * n2 + .016 * n3_ + tool - .22 * fl - .30 * cr - .34 * np.clip(1 - edge / 1.3, 0, 1) ** 2; pit = ss(1.8, 2.5, T(110, 110, 2, 8)) * ss(-.2, .9, n1); h = h - .15 * pit; holes = np.zeros(sh)
            for hx, hy in ((31.0, Hh * .62), (39.5, Hh * .60)) if k == 'side' else (): e = np.hypot(X - hx, (Y - hy) * 1.0) * (1 + .05 * n2) ; h = h - 1.0 * ss(1.15, .80, e) - .28 * ss(2.3, 1.0, e + .35 * n1 + .5 * np.sign(hx - 40) * (X - hx) / 2.3); holes = np.maximum(holes, ss(1.2, .8, e))        # the pair of peg holes the stone was hauled by
            S = []; cl = T(5, 5, 2, 9)[0]
            for _ in range(26): x_ = r.uniform(0, 128); wd = float(np.clip(np.exp(r.normal(-.45, .7)), .2, 3.2)); S += [(x_, -.2, float(np.clip(np.exp(r.normal(2.1, .65)), 2.5, Hh * .95)), wd, r.uniform(.2, .75))] if cl[int(x_ * ppu) % res] + r.normal(0, .5) > .1 else []
            wet = .75 * np.exp(-np.clip(Hh - Y, 0, 99) / 1.7) * ss(-1.1, .9, n0 + .7 * n1) + .30 * np.exp(-np.clip(Hh - Y, 0, 99) / 5.5) * ss(-.4, 1.2, n1) + .42 * np.exp(-ck / .4) + .38 * np.exp(-Y / 3.0) * ss(-.8, .8, n1); soil = np.exp(-Y / (2.6 + .8 * n1.clip(-1.5, 1.5))) * .9; o = stone_tex(h, ppu, 720 + 40 * q, 1.0 + .05 * n0, .12 + .5 * fl + .08 * n0, wet=wet, moss=.45, runs=runs2d(sh, ppu, S, 730 + q, False), wy=False, lichen=16, soil=soil); o['color'] = o['color'] * (1 - .30 * pit - .55 * cr - .45 * holes)[..., None]
        elif k == 'top':
            st = terraces(n0 * .5 + .22 * n1, 2.6); fl = ss(1.05, 1.2, T(6, 7, 5, 5) + .12 * n2); pool = ss(.55, 1.5, T(7, 9, 4, 6) + .2 * n2); h = .34 * st + .05 * n1 + .05 * n2 + .018 * n3_ - .30 * cr - .24 * fl - .26 * pool; pit = ss(1.6, 2.4, T(95, 95, 2, 8)); h = h - .14 * pit
            o = stone_tex(h, ppu, 720 + 40 * q, .97 + .05 * n0, .10 + .45 * fl, wet=.42 * np.exp(-ck / .5) + .26 * pool, moss=.40, wy=False, lichen=46, soil=.55 * pool * ss(-.4, 1, n2)); o['color'] = o['color'] * (1 - .30 * pit - .55 * cr)[..., None]
        else:
            b_ = terraces(T(4, 14, 4, 5) * .55 + .16 * n2, 2.2, .22); c_ = terraces(T(11, 30, 3, 6) * .5, 3.0, .3); h = .52 * b_ + .20 * c_ + .10 * n1 + .11 * n2 + .05 * T(90, 120, 3, 7) + .03 * n3_ - .35 * cr; o = stone_tex(h, ppu, 720 + 40 * q, 1.02 + .06 * n1, .55 + .16 * n0, wet=.25 * np.exp(-ck / .5) - .10, moss=.22, wy=False, lichen=9); old = ss(.1, 1.6, n0 + .5 * n1) * .45; o['color'] = mix(o['color'] * c3(1.05, 1.0, .95), o['color'] * c3(.70, .73, .72), old)
        O['color'][r0:r1] = o['color']; O['rough'][r0:r1] = o['rough']; O['ao'][r0:r1] = o['ao']; O['height'][r0:r1] = h + o['grow']
    O.update(d=ppu, strength=1.0); return O


BANDS = dict(petal=(54, 64), scroll=(43, 53), leaf=(34, 42), pearl=(29.5, 33), diam=(23, 29), plain=(14, 22), fillet=(10.7, 13.4), smooth=(.2, 9.4))      # y0, y1 on the trim sheet, foot at y = 0
_TRIM = []


def trim_carve(ppu=16.0):
    """the trim sheet's relief: bands that repeat every 128 u"""
    if _TRIM: return _TRIM[0]
    W, Hh = TRIM_W, TRIM_H; c = Carve(W, Hh, ppu); wrap = lambda f: [f(o) for o in (-W, 0, W)]
    c.lotus_row(0, W, 54.2, 9.6, 20, 1.9)
    c.rect(-9, 43, W + 9, 43.9, .9, .25); c.rect(-9, 52.1, W + 9, 53, .9, .25)
    for i in range(8):                                                     # rinceau: a waving stem, a volute with leaves in every bend
        s = 1 if i % 2 else -1; x = 8 + i * 16.0
        def one(o, x=x, s=s):
            t = np.linspace(0, 1, 14); c.ridge(np.stack([o + x - 8 + 16 * t, 48 + s * 3.0 * np.sin(np.pi * t)], 1), .60, 1.3, .1); c.volute(o + x + .4, 48 - s * .5, 2.7, 1.35, 90 * s, .55, 1.5, .1, cw=-s, eye=False); c.rosette(o + x + .4, 48 - s * .5, 1.35, 6, 1.5, .1)
            for dx, a, l in ((-5.0, 128, 5.0), (5.4, 52, 5.0), (-2.6, 160, 3.6), (3.2, 20, 3.6)): c.flame(o + x + dx, 48 + s * 1.2, l, 2.6, -s * a, 1.1, .05, curl=.3 * s * np.sign(dx), veins=2)
        wrap(one)
    c.rect(-9, 41.2, W + 9, 42, 1.3, .25)                                  # hanging leaves with garlands between tassels
    for i in range(16):
        def one(o, x=4 + i * 8.0): c.flame(o + x, 41.6, 7.4, 4.6, 270, 1.3, .05, curl=0, veins=3); c.flame(o + x + 4, 41.6, 5.2, 3.6, 270, 1.0, .02, curl=0, veins=1); t = np.linspace(-1, 1, 11); c.pearls(np.stack([o + x + 4 + 4 * t, 38.6 + 2.2 * t ** 2], 1), .40, .7, .8)
        wrap(one)
    c.rect(-9, 29.5, W + 9, 30.1, .7, .2); c.rect(-9, 32.4, W + 9, 33, .7, .2); c.pearls([(0, 31.25), (W, 31.25)], .98, 1.2, .05, 2.177)
    c.rect(-9, 23, W + 9, 23.6, .8, .2); c.rect(-9, 28.4, W + 9, 29, .8, .2)
    for i in range(16):
        x = 4 + i * 8.0; c.ridge([(x - 3.4, 26), (x, 28.3), (x + 3.4, 26), (x, 23.7), (x - 3.4, 26)], .38, .7, .1); c.rosette(x, 26, 1.7, 4, 1.1, .1); wrap(lambda o: c.dot(o + x + 4, 26, .8, .9, .1))
    c.rect(-9, 14.2, W + 9, 21.8, .5, .9); c.rect(-9, 10.8, W + 9, 13.3, .5, .6); _TRIM.append(c); return c


def trim_tex():
    """the trim sheet. No stain has a shape here: the sheet repeats every 128 u along each cornice, so only broad soft tones, dirt in the
    carving and growth in its hollows; drips belong to the wall tile"""
    c = trim_carve(); ppu = c.p; h = c.H.astype(np.float64); R_ = h.shape[1]; T = lambda fu, fv, o, sd: tnoise(R_, fu, fv, o, sd)[:h.shape[0]]; n1, n2, n3_ = T(12, 12, 4, 301), T(60, 60, 3, 302), T(256, 256, 2, 303); y = c.y; sm = y < 9.8
    B = ndimage.gaussian_filter(h, .30 * ppu, mode='wrap'); w = np.clip(.35 + .3 * n1, 0, .85); h = h * (1 - w) + np.minimum(B, h * 1.03) * w; sp = ss(1.35, 1.45, T(6, 10, 5, 305) + .08 * n2) * ~sm; h = h * (1 - .8 * sp) + sp * (.25 + .10 * n2) + (.035 * n1 + .03 * n2) * np.where(sm, .5, 1) + .012 * n3_
    o = stone_tex(h, ppu, 310, 1.0 + .05 * T(3, 3, 2, 309), .15 + .45 * sp, moss=np.where(sm, .0, .32), lichen=26); o['height'] = h + o['grow']; o.update(d=ppu, strength=1.0); return o


K.tile('tv_kh_wall', lambda: masonry_tex(WALL, WALL_S, 2048, 71)); K.tile('tv_kh_lat', lambda: masonry_tex(LAT, LAT_S, 1024, 91, True)); K.tile('tv_kh_trim', trim_tex); K.tile('tv_kh_stone', stone_sheet)
# ==== TILES END


# ================================================================ geometry helpers
def quads(P, N, UV, mat, name=None, **kw):
    """free quads: P (n, 4, 3) wound counter-clockwise seen from outside, N (n, 4, 3) or (n, 3), UV (n, 4, 2) tile coordinates"""
    P = np.asarray(P, float).reshape(-1, 4, 3); n = len(P); N = np.asarray(N, float); N = np.repeat(N[:, None], 4, 1) if N.ndim == 2 else N; m = geo.Mesh()
    if not n: return m
    m.V = P.reshape(-1, 3); m.N = N.reshape(-1, 3) / (np.linalg.norm(N.reshape(-1, 3), axis=1, keepdims=True) + 1e-9); m.T = np.asarray(UV, float).reshape(-1, 2); i = np.arange(n)[:, None] * 4; m.F = np.vstack([i + [0, 1, 2], i + [0, 2, 3]]); a = m.V[m.F]; c = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); w = np.einsum('ij,ij->i', c, m.N[m.F].sum(1)) < 0; m.F[w] = m.F[w][:, ::-1]; m.F = m.F[np.linalg.norm(c, axis=1) > 1e-7]
    m.FC = np.zeros(len(m.F), np.int64); m.FP = m.FC.copy(); m.charts = [dict(w=1.0, h=1.0, mat=mat)]; m.parts = [frame()]; return m if name is None else named(m, name, **kw)


def tuv(s, y): return np.stack(np.broadcast_arrays(np.asarray(s, float) / TRIM_W, 1 - np.asarray(y, float) / TRIM_H), -1)
def wuv(s, z, o=(0, 0)): return np.stack(np.broadcast_arrays((np.asarray(s, float) + o[0]) / WALL_S, -(np.asarray(z, float) + o[1]) / WALL_S), -1)


def cuts(L, size, seed, jitter=.25):
    """joint positions along a length L for stones of about `size`"""
    n = max(1, int(round(L / size))); r = np.random.RandomState(seed); t = np.linspace(0, L, n + 1); t[1:-1] += r.uniform(-jitter, jitter, n - 1) * L / n; return t


def mould(poly, prof, bands, stone=0.0, seed=0, shift=.5, gap=.5, skip=(), closed=True, caps=True, back=6.0, u0=0.0, tilt=.4, ends=(None, None), far=False, under=0.0, over=0.0):
    """a moulding run round the plan polygon `poly` (counter-clockwise, (x, y)): prof = [(out, z) ...] from below, bands[i] = trim band of the
    face between points i and i + 1 ('name' or 'name-' = upside down). stone > 0: laid as separate stones of about that length, each shifted
    a little out of line, corner stones in one piece; skip = {(side, stone), ('c', corner)}: stones that have fallen; back: how deep the end faces go;
    ends: mitre directions at the two ends of an open run that meets another round a corner; far: the stones that still stand side by side are
    one piece without joints, the fallen ones stay fallen (LOD1, LOD2); under / over: how far the lower / upper bed runs back into the wall: the engine
    draws no back faces, so whatever stands out over a wall needs its underside"""
    shift, gap, tilt = (0, 0, 0) if far else (shift, gap, tilt); p = np.asarray(poly, float); n = len(p); r = np.random.RandomState(seed); sides = n if closed else n - 1; d = np.roll(p, -1, 0) - p; L = np.linalg.norm(d, axis=1); d = d / np.maximum(L, 1e-9)[:, None]; nr = np.stack([d[:, 1], -d[:, 0]], 1); prof = np.asarray(prof, float); pr = np.vstack([prof, [[-back, prof[-1, 1]], [-back, prof[0, 1]]]]); Q, NN, U = [], [], []; cp = geo.Mesh(); ear = None
    mit = np.zeros((n, 2))
    for i in range(n):
        a, b = nr[i - 1], nr[i]
        if not closed and i == 0: mit[i] = b
        elif not closed and i == n - 1: mit[i] = a
        else: mit[i] = (a + b) / max(1 + a @ b, .2)
    if not closed: mit[0] = mit[0] if ends[0] is None else ends[0]; mit[-1] = mit[-1] if ends[1] is None else ends[1]
    cs = r.uniform(-1, 1, (n, 3)) * [shift, shift, shift * .5] if stone else np.zeros((n, 3)); u = u0; TT = [cuts(L[i], stone, seed * 7 + i) if stone else np.array([0, L[i]]) for i in range(sides)]
    GG = [[(k == 0 and ('c', i) in skip) or (k == len(t) - 2 and ('c', (i + 1) % n) in skip) or ((i, k) in skip and 0 < k < len(t) - 2) for k in range(len(t) - 1)] for i, t in enumerate(TT)]
    for i in range(sides):
        j = (i + 1) % n; t, gone = TT[i], GG[i]; nk = len(t) - 1; run = []
        for k in range(nk):
            if gone[k]: continue
            if far and run and run[-1][1] == k - 1: run[-1][1] = k
            else: run.append([k, k])
        for k, k1 in run:
            first, last = k == 0, k1 == nk - 1
            q0 = q1 = r.uniform(-1, 1, 3) * [shift, shift, shift * .5] if stone else np.zeros(3)
            if stone and first: q0 = q1 = cs[i]
            if stone and last: q0, q1 = (cs[i] if first else cs[j]), cs[j]          # a side of one stone belongs to both corners
            if stone and not (first or last): q1 = q0 + r.uniform(-1, 1, 3) * tilt * [.6, .6, .4]
            s0, s1 = t[k] + (0 if first else gap / 2), t[k1 + 1] - (0 if last else gap / 2)
            def ring(sv, end, q, corner, pr=pr, i=i):
                b = p[corner] + np.outer(pr[:, 0], mit[corner]) if end else p[i] + d[i] * sv + np.outer(pr[:, 0], nr[i]); return np.column_stack([b, pr[:, 1]]) + q
            A, B = ring(s0, first, q0, i), ring(s1, last, q1, j)
            for v in range(len(prof) - 1):
                bn = bands[v]; up = bn[-1] != '-'; y0, y1 = BANDS[bn.rstrip('-')]; h = np.linalg.norm(prof[v + 1] - prof[v]); sc = np.clip((y1 - y0) / max(h, .1), .6, 1.7) if bn.rstrip('-') not in ('plain', 'fillet') else 1.0
                if bn.rstrip('-') in ('plain', 'fillet') and h < y1 - y0: y0, y1 = y1 - h, y1
                y0, y1 = (y0, y1) if up else (y1, y0); f = lambda X, base: (base + (X[:, :2] - p[i]) @ d[i]) * sc; ua, ub = f(A, u), f(B, u); Q.append([A[v], B[v], B[v + 1], A[v + 1]]); e = prof[v + 1] - prof[v]; NN.append([*(nr[i] * e[1]), -e[0]]); U.append(np.array([tuv(ua[v], y0), tuv(ub[v], y0), tuv(ub[v + 1], y1), tuv(ua[v + 1], y1)]))
            for w_, v, sg in ((under, 0, -1), (over, len(prof) - 1, 1)):       # the beds
                if w_:
                    e2 = np.array([prof[v], prof[v] - [w_, 0]]); A2, B2 = ring(s0, first, q0, i, e2), ring(s1, last, q1, j, e2); ua, ub = [(u + (X[:, :2] - p[i]) @ d[i]) for X in (A2, B2)]; Q.append([A2[0], B2[0], B2[1], A2[1]]); NN.append([0, 0, sg]); U.append(np.array([tuv(ua[0], 21.9), tuv(ub[0], 21.9), tuv(ub[1], 21.9 - min(w_, 7.6)), tuv(ua[1], 21.9 - min(w_, 7.6))]))
            if caps and stone or (caps and not closed):
                for X, on, sg, q_ in ((A, not first or (not closed and i == 0) or (closed and GG[i - 1][-1]), -1, i if first else None), (B, not last or (not closed and i == sides - 1) or (closed and GG[j % sides][0]), 1, j if last else None)):
                    if on: w = geo.Mesh(); w.V = X; dn = d[i] * sg if q_ is None else np.array([mit[q_][1], -mit[q_][0]]); dn = dn * np.sign(dn @ d[i] * sg) / np.linalg.norm(dn); w.N = np.tile([*dn, 0], (len(X), 1)); w.F = np.array(ear if ear is not None else geo.ear_clip(pr), np.int64); q = w.face_normals() @ w.N[0] < 0; w.F[q] = w.F[q][:, ::-1]; ear = w.F; w.F = w.F[np.linalg.norm(w.face_normals(), axis=1) > 1e-6]; m_ = len(w.F); ww = w.V @ np.array([*nr[i], 0]); w.T = suv(ww + 23 * k + 31 * i, STRIP['brk'][0] + 2 + 11 * (k % 2) + (w.V[:, 2] - prof[0, 1]) + .12 * ww); w.FC = np.zeros(m_, np.int64); w.FP = w.FC.copy(); w.charts = [dict(w=1., h=1., mat='~tv_kh_stone')]; w.parts = [frame()]; cp.add(w)
        u += L[i]
    m = quads(Q, NN, U, '~tv_kh_trim'); m.add(cp); m.parts = [frame()]; m.FP[:] = 0; return m


def flatpoly(poly, z, up=1, o=(0, 0), key='~tv_kh_wall', S=None):
    """horizontal face over a simple plan polygon, tile coordinates from the plan"""
    p = np.asarray(poly, float); a = .5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]); p = p if a > 0 else p[::-1]; F = np.array(geo.ear_clip(p)); F = F if up > 0 else F[:, ::-1]; m = geo.Mesh(); m.V = np.column_stack([p, np.full(len(p), float(z))]); m.N = np.tile([0, 0, float(np.sign(up))], (len(p), 1)); m.T = (p + o) / (S or WALL_S); m.F = F.astype(np.int64); q = m.face_normals()[:, 2] * up < 0; m.F[q] = m.F[q][:, ::-1]; m.FC = np.zeros(len(F), np.int64); m.FP = m.FC.copy(); m.charts = [dict(w=1., h=1., mat=key)]; m.parts = [frame()]; return m


def lid(poly, z, u=0.0):
    """top of a small moulded stone: weathered top of the sheet of loose stones, at its true size"""
    m = flatpoly(poly, z); lo = m.V.min(0); m.T = suv(m.V[:, 0] - lo[0] + u, STRIP['top'][0] + .6 + (u * 7.3) % 5 + (m.V[:, 1] - lo[1])); m.charts[0]['mat'] = '~tv_kh_stone'; return m


def upright(m):
    """a flatpoly built in (x, z) stood up to face -y"""
    return m.transform(rot('x', 90))


def free_rects(L, z0, z1, holes):
    """[a, b, low, high] rectangles that cover a wall face without its holes"""
    ss_ = sorted({0.0, L} | {min(max(h[i], 0), L) for h in holes for i in (0, 1)}); zz = sorted({z0, z1} | {min(max(h[i], z0), z1) for h in holes for i in (2, 3)}); cell = []
    for a, b in zip(ss_[:-1], ss_[1:]):                                     # merged upwards
        run = None
        for q, e in zip(zz[:-1], zz[1:]):
            if any(h[0] < b - 1e-6 and h[1] > a + 1e-6 and h[2] < e - 1e-6 and h[3] > q + 1e-6 for h in holes): run = None; continue
            if run is not None: run[3] = e
            else: run = [a, b, q, e]; cell.append(run)
    out = []
    for c in cell:                                                      # and sideways
        if out and abs(out[-1][1] - c[0]) < 1e-6 and out[-1][2:] == c[2:]: out[-1][1] = c[1]
        else: out.append(list(c))
    return out


def facade(p0, d, L, z0, z1, lod, u0=0.0, holes=(), flat=(), ends=('cut', 'cut'), seed=0, LY=None, S=WALL_S, key='~tv_kh_wall', loose=.6, miss=.02, chip=.15, zo=0.0, proud=True, ext=(0, 0)):
    """a masonry face: starts at p0 (x, y), runs L along d, looks to the right of d (outside of a counter-clockwise plan). LOD0: every block of
    the material's layout is a body of its own with worn arrises, a little in or out of line, corners broken off, one here and there gone;
    farther: one flat face, the same joints in the picture. holes = [(s0, s1, z0, z1)] stay open, flat = the same but
    closed by one plain face (behind something). ends: 'cut' = abuts something, 'own' /
    'rim' = outer corner whose chamfer this / the other face draws. zo shifts the courses; proud False: no stone stands out (passages keep
    their width). Behind the blocks stands one plain sheet, so no joint and no open end looks into the hollow wall; ext: how far it runs on past the two
    ends, behind the wall that meets this one in an inner corner"""
    LY = LY or WALL; p0 = np.asarray(p0, float); d = np.asarray(d, float); nr = np.array([d[1], -d[0]]); at = lambda s, z, o: np.array([p0[0] + d[0] * s + nr[0] * o, p0[1] + d[1] * s + nr[1] * o, z]); uv = lambda s, z: ((s + u0) / S, -(z + zo) / S); r = np.random.RandomState(seed * 13 + 5); Q, NN, U = [], [], []; tri = []; open_ = list(holes); holes = open_ + list(flat)
    cell2 = free_rects(L, z0, z1, holes); gone = []
    cell2 += [[max(h[0], 0), min(h[1], L), max(h[2], z0), min(h[3], z1), 1] for h in flat]
    N3 = np.array([nr[0], nr[1], 0.0]); D3 = np.array([d[0], d[1], 0.0])
    for a, b, q, e, *fl in cell2:
        if fl and not lod:                                                  # a plain sheet at an outer corner makes room for the worn edge
            if a < 1e-6 and ends[0] != 'cut': a = .5
            if b > L - 1e-6 and ends[1] != 'cut':
                b = L - .5
                if ends[1] == 'own': Q.append([at(b, q, 0), at(L, q, -.5), at(L, e, -.5), at(b, e, 0)]); NN.append([N3 * .8 + D3 * .6] * 4); U.append([uv(b, q), uv(L, q), uv(L, e), uv(b, e)])
        if lod or fl: Q.append([at(a, q, 0), at(b, q, 0), at(b, e, 0), at(a, e, 0)]); NN.append([N3] * 4); U.append([uv(a, q), uv(b, q), uv(b, e), uv(a, e)]); continue
        for k in range(int(np.floor((q + zo) / S)), int(np.ceil((e + zo) / S))):
            for c0, c1, J in LY:
                za, zb = max(q, c0 + k * S - zo), min(e, c1 + k * S - zo)
                if zb - za < .4: continue
                js = np.concatenate([J + n * S - u0 for n in range(int(np.floor((a + u0) / S)) - 1, int(np.ceil((b + u0) / S)) + 1)]); js = np.sort(js[(js > a + 1.2) & (js < b - 1.2)]); xs = [a, *js, b]
                for sa, sb in zip(xs[:-1], xs[1:]):
                    L_, H_ = sb - sa, zb - za; c = min(.50, .22 * min(L_, H_)); own0, own1 = (ends[0] if sa < .01 else 'cut'), (ends[1] if sb > L - .01 else 'cut'); corner = own0 != 'cut' or own1 != 'cut'; o = 0 if corner else r.normal(0, .36) * loose / .6; J_ = -.8; c = min(.50, .22 * H_) if corner else c      # both faces of a corner cut it the same
                    if not corner and r.rand() < miss and L_ > 9 and H_ > 9:                             # a block gone: the hole shows the rubble core
                        w = -6.5; b4 = [(sa, za), (sb, za), (sb, zb), (sa, zb)]; Q.append([at(x, y, w) for x, y in b4]); NN.append([N3] * 4); U.append([uv(x, y) for x, y in b4])
                        for (x0, y0), (x1, y1), n_ in ((b4[1], b4[0], (0, 0, 1.0)), (b4[3], b4[2], (0, 0, -1.0)), (b4[0], b4[3], D3), (b4[2], b4[1], -D3)): Q.append([at(x0, y0, J_), at(x1, y1, J_), at(x1, y1, w), at(x0, y0, w)][::-1]); NN.append([np.asarray(n_, float)] * 4); U.append([uv(x0, y0), uv(x1, y1), uv(x1, y1 + 3), uv(x0, y0 + 3)][::-1])
                        gone.append((sa, sb, za, zb)); continue
                    if r.rand() < .05 and not corner: o += r.uniform(.5, 1.3) * loose                                         # pushed out by a root or by the frost of time
                    tx, tz = r.normal(0, .018, 2) * (0 if corner else 1); o = o if proud or corner else -abs(o) - .5 * (abs(tx) * L_ + abs(tz) * H_); f = lambda x, y: o + tx * (x - (sa + sb) / 2) + tz * (y - (za + zb) / 2)
                    i0, i1 = sa + c, sb - c; j0, j1 = za + c, zb - c; F4 = [(i0, j0), (i1, j0), (i1, j1), (i0, j1)]; O4 = [(sa, za), (sb, za), (sb, zb), (sa, zb)]; dep = [[J_, J_], [J_, J_], [J_, J_], [J_, J_]]
                    if own0 != 'cut': O4[0], O4[3] = (sa - J_, za), (sa - J_, zb)            # the joints run round an outer corner in a mitre
                    if own1 != 'cut': O4[1], O4[2] = (sb + J_, za), (sb + J_, zb)
                    poly = [(x, y, f(x, y)) for x, y in F4]; ch = r.randint(4) if r.rand() < chip and min(L_, H_) > 8 else -1; ch = {0: 1, 3: 2}.get(ch, ch) if own0 != 'cut' else ch; ch = -1 if own1 != 'cut' and ch in (1, 2) and own0 != 'cut' else ({1: 0, 2: 3}.get(ch, ch) if own1 != 'cut' else ch)      # never on the corner of the building: two faces share it
                    for i in range(4):                                                               # worn arrises
                        i2 = (i + 1) % 4; side = {0: None, 1: own1, 2: None, 3: own0}[i]
                        if side == 'rim': continue
                        n_ = [(0, 0, -1.0), D3, (0, 0, 1.0), -D3][i]; n_ = np.asarray(n_, float) * .75 + N3 * .65; n_ /= np.linalg.norm(n_); g0, g1 = dep[i]
                        A, B = F4[i], F4[i2]
                        if side == 'own':
                            xe = sb if i == 1 else sa; Q.append([at(xe, A[1], -c), at(xe, B[1], -c), at(*B, f(*B)), at(*A, f(*A))]); NN.append([n_, n_, N3, N3]); U.append([uv(xe, A[1]), uv(xe, B[1]), uv(*B), uv(*A)])
                            for X, Y in ((A, O4[i]), (B, O4[i2])): t3 = [at(*X, f(*X)), at(xe, X[1], -c), at(*Y, J_)]; tri.append((t3, [uv(*X), uv(xe, X[1]), uv(*Y)], n_))
                            continue
                        Q.append([at(*O4[i], g0), at(*O4[i2], g1), at(*B, f(*B)), at(*A, f(*A))]); NN.append([n_, n_, N3, N3]); U.append([uv(*O4[i]), uv(*O4[i2]), uv(*B), uv(*A)])
                    if ch >= 0:                                                                     # a broken corner: the face loses a triangle, the scar slopes back to the joint
                        x, y = F4[ch]; ax, ay = r.uniform(.22, .5) * min(L_, 16), r.uniform(.2, .45) * min(H_, 14); sx, sy = (1 if ch in (0, 3) else -1), (1 if ch in (0, 1) else -1); p1, p2 = (x + sx * ax, y), (x, y + sy * ay); m_ = (x + sx * .5, y + sy * .5); dq = -r.uniform(.9, 2.0); i = ch; a_, b_ = (p2, p1) if ch in (0, 2) else (p1, p2)
                        ring = [(F4[k_] if k_ != ch else None) for k_ in range(4)]; pl = []
                        for k_ in range(4): pl += [ring[k_]] if k_ != ch else [a_, b_]
                        tri += [([at(*pl[0], f(*pl[0])), at(*pl[k_], f(*pl[k_])), at(*pl[k_ + 1], f(*pl[k_ + 1]))], [uv(*pl[0]), uv(*pl[k_]), uv(*pl[k_ + 1])], N3) for k_ in range(1, 4)]; t3 = [at(*a_, f(*a_)), at(*m_, dq), at(*b_, f(*b_))]; nn = np.cross(t3[1] - t3[0], t3[2] - t3[0]); nn /= np.linalg.norm(nn) + 1e-9; tri.append((t3, [uv(*a_), uv(*m_), uv(*b_)], nn if nn @ N3 > 0 else -nn))
                        for A_, B_ in ((a_, m_), (m_, b_)): t3 = [at(*A_, f(*A_) if A_ is not m_ else dq), at(*F4[ch], J_ - .3), at(*B_, f(*B_) if B_ is not m_ else dq)]; tri.append((t3, [uv(*A_), uv(*F4[ch]), uv(*B_)], N3))
                    else: Q.append([at(x, y, h) for x, y, h in poly]); NN.append([N3] * 4); U.append([uv(x, y) for x, y, _ in poly])
    if not lod:
        for a, b, q, e in free_rects(L, z0, z1, open_ + gone):
            a, b = a - ((ext[0] if ends[0] == 'cut' else -2.2) if a < 1e-6 else 0), b + ((ext[1] if ends[1] == 'cut' else -2.2) if b > L - 1e-6 else 0)
            if b - a < .1: continue
            Q.append([at(a, q, -2.2), at(b, q, -2.2), at(b, e, -2.2), at(a, e, -2.2)]); NN.append([N3] * 4); U.append([uv(a, q), uv(b, q), uv(b, e), uv(a, e)])
    m = quads(Q, NN, U, key) if Q else geo.Mesh()
    if tri:
        g = geo.Mesh(); g.V = np.array([t[0] for t in tri], float).reshape(-1, 3); g.T = np.array([t[1] for t in tri], float).reshape(-1, 2); g.N = np.repeat(np.array([t[2] for t in tri], float), 3, 0); g.F = np.arange(len(g.V)).reshape(-1, 3); fn = g.face_normals(); w = np.einsum('ij,ij->i', fn, g.N[::3]) < 0; g.F[w] = g.F[w][:, ::-1]; g.F = g.F[np.linalg.norm(fn, axis=1) > 1e-6]; g.FC = np.zeros(len(g.F), np.int64); g.FP = g.FC.copy(); g.charts = [dict(w=1., h=1., mat=key)]; g.parts = [frame()]; m.add(g)
    if len(m.F): m.parts = [frame()]; m.FP[:] = 0
    return m


def walls(poly, z0, z1, lod, u0=0.0, holes=None, flat=None, seed=0, sides=None, own=False, trim=(), **kw):
    """facades round a plan polygon; holes = {side: [(s0, s1, z0, z1)]}; sides = the ones to build, own: these finish their
    corners themselves, the others are plain sheets
    that stop half a unit short of the sides in trim, where those are worn round"""
    p = np.asarray(poly, float); n = len(p); m = geo.Mesh(); d = np.roll(p, -1, 0) - p; L = np.linalg.norm(d, axis=1); d = d / L[:, None]; cx = [d[i - 1][0] * d[i][1] - d[i - 1][1] * d[i][0] > .1 for i in range(n)]; u = u0; on = set(range(n)) if sides is None else set(sides)
    for i in range(n):
        j = (i + 1) % n
        t0, t1 = .5 * ((i - 1) % n in trim), .5 * (j in trim)
        if i in on: m.add(facade(p[i] + d[i] * t0, d[i], L[i] - t0 - t1, z0, z1, lod, u + t0, (holes or {}).get(i, ()), (flat or {}).get(i, ()), ('own', 'own') if own else ('rim' if cx[i] and (i - 1) % n in on else 'cut', 'own' if cx[j] and j in on else 'cut'), seed + i, **kw))
        u += L[i]
    return m


def _fill(L2, extra=None):
    """triangles of a nearly convex outline, with free points inside"""
    A = L2 if extra is None or not len(extra) else np.vstack([L2, extra]); F = Delaunay(A).simplices; return F[_inpoly(L2, A[F].mean(1))].astype(np.int64)


def suv(s, y): return np.stack(np.broadcast_arrays(np.asarray(s, float) / STONE_S, 1 - np.asarray(y, float) / STONE_S), -1)      # sheet of loose stones


def stone_face(X, n, R, kind, r, mat='kh', bed=(0, 0, 1.0)):
    """tile coordinates for one flat (or nearly flat) side of a loose stone. X its points and n its normal in the stone's own frame, R the
    stone's turn; kind 0 = dressed side, 1 = worn arris, 2 = break. A side takes the whole height of a strip, so its top arris carries the
    film and its foot the damp; what lies open to the sky takes the weathered top; breaks run with the bedding. -> (material, T)"""
    X = np.asarray(X, float); n = np.asarray(n, float); u0 = r.uniform(0, 128); v0 = r.rand(); nz = float((R @ n)[2]); up = R.T @ np.array([0, 0, 1.0]); ax = np.eye(3)
    if kind == 2: w = np.asarray(bed, float) - n * (n @ np.asarray(bed, float)); w = w if np.linalg.norm(w) > .2 else np.cross(n, [1.0, 0, 0]); w /= np.linalg.norm(w)
    else:
        a = [(ax[k] - n * n[k]) for k in range(3) if abs(n[k]) < .8]; a = [q / np.linalg.norm(q) for q in a]
        if abs(nz) > .72: w = min(a, key=lambda q: np.ptp(X @ q))                                    # long side along the strip
        else: w = max(a, key=lambda q: abs(q @ up)); w = w * np.sign(w @ up)
    t = np.cross(w, n); s, h = X @ t, X @ w; H_ = max(np.ptp(h), 1e-3)
    if mat == 'la':                                                                              # a side fits into one stone of the laterite wall
        best = [(z0, z1, a, (b - a) % LAT_S) for z0, z1, J in LAT for a, b in zip(np.roll(J, 1), J)]; z0, z1, a, L = best[int(v0 * len(best)) % len(best)]; k = min(1.15, (z1 - z0 - 1.6) / H_, (L - 1.6) / max(np.ptp(s), 1e-3)); return '~tv_kh_lat', np.column_stack([a + .8 + (s - s.min()) * k + v0 * max(0, L - 1.6 - np.ptp(s) * k), -(z0 + .8 + (h - h.min()) * k)]) / LAT_S
    if kind == 2: y0, y1 = STRIP['brk']; k = min(1.0, (y1 - y0 - 1) / H_); y = y0 + .5 + (h - h.min()) * k + v0 * max(0, y1 - y0 - 1 - H_ * k)
    elif nz > .72: y0, y1 = STRIP['top']; k = min(1.0, (y1 - y0 - 1) / H_); y = y0 + .5 + (h - h.min()) * k + v0 * max(0, y1 - y0 - 1 - H_ * k)
    elif kind == 1: y0, y1 = STRIP['side']; k = 1.0; y = (y1 - .1 - (h.max() - h) * min(1, 1.4 / H_)) if nz > .3 else (y0 + 8 + 14 * v0 + (h - h.min()) * .8)
    else: y0, y1 = STRIP['side' if H_ > 23.5 else 'low']; k = (y1 - y0) / H_; k = k if k < 1.55 else 1.2; y = y1 - (h.max() - h) * k; k = np.sqrt(k)
    return '~tv_kh_stone', suv(u0 + s * k, y)


def block(sx, sy, sz, seed=0, lod=0, ch=.9, breaks=1, R=None, c=(0, 0, 0), deep=.30, mat='kh', rough=False, chips=0):
    """a loose sandstone (or laterite) block: a box with worn arrises whose corners have broken off along slanting planes. rough: the breaks
    are real broken faces, stepped and with an uneven edge; chips: spalls off the long arrises. Every LOD breaks along the same planes; the
    far ones keep the deepest"""
    from scipy.spatial import HalfspaceIntersection
    r = np.random.RandomState(seed); rb = np.random.RandomState(seed + 7001); h = np.array([sx, sy, sz]) / 2; pl = [(np.eye(3)[a] * g, h[a], 0, a * 2 + (g > 0)) for a in range(3) for g in (-1, 1)]; R = np.eye(3) if R is None else R
    if lod == 0:
        for a, b in ((0, 1), (1, 2), (0, 2)):
            for g in (-1, 1):
                for e in (-1, 1): n = np.eye(3)[a] * g + np.eye(3)[b] * e; pl.append((n / np.sqrt(2), (h[a] + h[b] - ch * r.uniform(.6, 1.7)) / np.sqrt(2), 1, len(pl)))
    bk = []
    for k in range(breaks): g = rb.choice([-1, 1], 3).astype(float); g[2] = abs(g[2]) if k == 0 else g[2]; w = rb.uniform(.25, 1.0, 3); n = g * w / np.linalg.norm(w); dp = rb.uniform(.45, 1.0) * deep * 2 * h.min() + .1 * h.max() * w.min(); bk.append((dp, (n, float(np.abs(n) @ h) - dp, 2, 100 + k)))
    bk.sort(key=lambda q: -q[0]); pl += [q[1] for q in bk[:{0: 99, 1: 99, 2: 1, 3: 1}[lod]]]
    for k in range(chips if lod < 2 else 0):
        a, b = [(0, 1), (1, 2), (0, 2), (1, 2)][rb.randint(4)]; o = 3 - a - b; n = np.eye(3)[a] * rb.choice([-1, 1]) + np.eye(3)[b] * (rb.choice([-1, 1]) if b < 2 else 1) * rb.uniform(.6, 1.6) + np.eye(3)[o] * rb.uniform(.10, .34) * rb.choice([-1, 1]); n /= np.linalg.norm(n); pl.append((n, float(np.abs(n) @ h) - rb.uniform(1.8, 3.6) - ch, 2, 200 + k))
    A = np.array([p[0] for p in pl]); b = np.array([p[1] for p in pl]); V = HalfspaceIntersection(np.column_stack([A, -b]), np.zeros(3)).intersections; V = V[np.isfinite(V).all(1)]; V = np.unique(np.round(V, 5), axis=0); on = np.abs(V @ A.T - b) < 1e-3; big = [i for i in range(len(pl)) if pl[i][2] != 1]; loops = {}
    for i, (n, d_, kind, _) in enumerate(pl):
        q = np.nonzero(on[:, i])[0]
        if len(q) < 3: continue
        t = np.cross([0, 0, 1.0] if abs(n[2]) < .8 else [0, 1.0, 0], n); t /= np.linalg.norm(t); w = np.cross(n, t); d = V[q] - V[q].mean(0); loops[i] = (q[np.argsort(np.arctan2(d @ w, d @ t))].tolist(), t, w)
    P = [*V]; mid = {}
    if rough and lod == 0:                                                 # the edge of a break is never a straight line
        own = {}
        for i, (q, _, _) in loops.items():
            for a, e in zip(q, q[1:] + q[:1]): own.setdefault((min(a, e), max(a, e)), []).append(i)
        for (a, e), pp in own.items():
            ks = [pl[i][2] for i in pp]; L = np.linalg.norm(V[a] - V[e])
            if 2 not in ks or L < 4.0 or len(pp) != 2: continue
            m = 2 if L > 11 else 1; ed = (V[e] - V[a]) / L; new = []
            for j in range(m):
                x = V[a] + ed * L * ((j + 1) / (m + 1) + rb.uniform(-.09, .09))
                if ks == [2, 2]: x = x - (pl[pp[0]][0] + pl[pp[1]][0]) * rb.uniform(0, .5)
                else: i = pp[1 - ks.index(2)]; s = np.cross(pl[i][0], ed); s = s * np.sign(s @ (V[loops[i][0]].mean(0) - x)); x = x + s * rb.uniform(-.12, .85) * min(1.6, .13 * L) * (.25 if pl[i][2] == 1 else 1)
                new.append(len(P)); P.append(x)
            mid[(a, e)] = new; mid[(e, a)] = new[::-1]
    P = np.array(P); m = geo.Mesh()
    for i, (q, t, w) in loops.items():
        n, d_, kind, idn = pl[i]; q = [y for a, e in zip(q, q[1:] + q[:1]) for y in [a, *mid.get((a, e), [])]]; X = P[q]; L2 = np.column_stack([X @ t, X @ w]); Nn = np.tile(n, (len(q), 1)); ru = np.random.RandomState(seed * 31 + idn)
        if kind == 2 and rough and lod == 0 and np.ptp(L2, 0).min() > 3.5:
            ar = geo.poly_area(L2); k = int(np.clip(abs(ar) / 48, 1, 9)); lo, hi = L2.min(0), L2.max(0); In = []
            for _ in range(300):
                x = ru.uniform(lo, hi)
                if len(In) < k and _inpoly(L2, x[None])[0] and min(np.linalg.norm(np.array([*L2, *In]) - x, axis=1)) > 1.5: In.append(x)
            In = np.array(In).reshape(-1, 2); F = _fill(L2, In); dd = .4 + 2.9 * terraces(ru.rand(len(In)), 3) * min(1, np.sqrt(abs(ar)) / 15); X = np.vstack([X, In @ np.array([t, w]) + n * (d_ - 0) - n * dd[:, None]])
            g = geo.Mesh(); g.V = X; g.F = F.astype(np.int64); g.N = np.tile(n, (len(X), 1)); fn = g.face_normals() @ n; g.F[fn < 0] = g.F[fn < 0][:, ::-1]; g.F = g.F[np.abs(fn) > 1e-6]
        else:
            if kind == 1:
                for j, v in enumerate(q): z = [k for k in big if v < len(on) and on[v, k] and pl[k][2] == 0]; Nn[j] = pl[z[0]][0] if z else n
            g = geo.Mesh(); g.V = X; g.N = Nn; g.F = np.array([[0, k, k + 1] for k in range(1, len(q) - 1)], np.int64) if not any((a, e) in mid for a, e in zip(q, q[2:] + q[:2])) and not any(v >= len(on) for v in q) else _fill(L2); fn = g.face_normals() @ n; g.F[fn < 0] = g.F[fn < 0][:, ::-1]; g.F = g.F[np.abs(fn) > 1e-6]
        if not len(g.F): continue
        g.FC = np.zeros(len(g.F), np.int64); g.FP = g.FC.copy(); g.parts = [frame()]; key, g.T = stone_face(g.V, n, R, kind, ru, mat); g.charts = [dict(w=1., h=1., mat=key)]; m.add(g.recompute_normals(24) if len(X) > len(q) else g)
    m.parts = [frame()]; m.FP[:] = 0; return m.transform(R, c)


def splinter(sx, sy, sz, seed, lod, R, c):
    """a shard: an irregular lens of stone, thick on one side and feathering out on the other, its edges rubbed; all of it breaks along the bedding,
    one side sometimes still the old skin"""
    r = np.random.RandomState(seed); n = [8, 6, 4, 4][lod]; an = np.sort((np.arange(8) + r.uniform(-.42, .42, 8)) / 8 * 2 * np.pi)[np.round(np.linspace(0, 8, n + 1)[:-1]).astype(int)]; ph = r.uniform(0, 6, 2); rr = (1 + .30 * np.sin(an * 2 + ph[0]) + .22 * np.sin(an * 3 + ph[1])) * .5; p = np.column_stack([np.cos(an) * rr * sx, np.sin(an) * rr * sy]); tl = r.uniform(-.35, .35, 2)
    def ring(k, z): q = p * k; return np.column_stack([q, z * sz + (q @ tl) * .5])
    jg = r.uniform(-.13, .13, (3, 8))[:, np.round(np.linspace(0, 8, n + 1)[:-1]).astype(int)]; sh = r.uniform(-.16, .16, 2) * [sx, sy]; rows = [ring(.72, -.45), ring(1.0, -.12 + jg[0]), ring((.90 + jg[1])[:, None], .24 + jg[2]), ring((.52 - 1.4 * jg[2])[:, None], .46) + [*sh, 0]] if lod < 2 else [ring(.86, -.42), ring(.98, .06), ring(.55, .45) + [*sh, 0]]; P = np.stack([np.vstack([q, q[:1]]) for q in rows], 1); m = geo.surface(P, 'x', frame()); m.F = m.F if np.einsum('ij,ij->', m.face_normals()[:, :2], m.V[m.F].mean(1)[:, :2]) > 0 else m.F[:, ::-1]; u0, y0 = r.uniform(0, 128), STRIP['brk'][0] + 1 + r.uniform(0, max(1.0, STRIP['brk'][1] - STRIP['brk'][0] - 4 - 1.6 * sz - .5 * max(sx, sy)))
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, 1], axis=0), axis=1))]); h_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2).mean(0))]); m.T = suv(u0 + np.repeat(L, len(rows)), np.clip(y0 + np.tile(h_, n + 1), 0, STRIP['brk'][1] - .4)); m.charts = [dict(w=1., h=1., mat='~tv_kh_stone')]; top = rows[-1]; t = geo.Mesh(); i = np.arange(n); c0 = top.mean(0) + [0, 0, .10 * sz]
    if lod == 0 and max(sx, sy) > 8: md = c0 + (top - c0) * r.uniform(.40, .70, n)[:, None] + np.outer(r.uniform(-.10, .06, n) * sz, [0, 0, 1.0]); t.V = np.vstack([top, md, c0 - [0, 0, .06 * sz]]); j = (i + 1) % n; t.F = np.vstack([np.column_stack([i, j, n + j]), np.column_stack([i, n + j, n + i]), np.column_stack([n + i, n + j, np.full(n, 2 * n)])])      # the big face breaks in steps
    else: t.V = np.vstack([top, c0]); t.F = np.column_stack([i, (i + 1) % n, np.full(n, n)])
    t.N = np.tile([0, 0, 1.0], (len(t.V), 1)); t.F = t.F if t.face_normals()[:, 2].sum() > 0 else t.F[:, ::-1]; t.T = suv(u0 + 40 + t.V[:, 0], (STRIP['top'][0] + 20 if seed % 3 == 0 else y0) + t.V[:, 1]); t.FC = np.zeros(len(t.F), np.int64); t.FP = t.FC.copy(); t.charts = [dict(m.charts[0])]; t.parts = [frame()]; m.add(t); t = geo.Mesh(); t.V = rows[0]; t.F = np.array([[0, k + 1, k] for k in range(1, n - 1)], np.int64); t.N = np.tile([0, 0, -1.0], (n, 1)); t.F = t.F if t.face_normals()[:, 2].sum() < 0 else t.F[:, ::-1]; t.T = suv(u0 + 80 + t.V[:, 0], y0 + 5 + t.V[:, 1]); t.FC = np.zeros(len(t.F), np.int64); t.FP = t.FC.copy(); t.charts = [dict(m.charts[0])]; t.parts = [frame()]; m.add(t)      # and its foot
    m.parts = [frame()]; m.FP[:] = 0; return m.recompute_normals(18).transform(R, c)


def rubble(n, cx, cy, rad, seed, lod, zmax=0.0, size=(10, 30), fixed=(), rough=False):
    """fallen stones round a point, half sunk, the big ones first; fixed = extra (x, y, sx, sy, sz, yaw)"""
    r = np.random.RandomState(seed); m = geo.Mesh()
    for k in range(n + len(fixed)):
        a = r.uniform(0, 2 * np.pi); q = rad * np.sqrt(r.rand()); sx, sy, sz = r.uniform(*size), r.uniform(size[0], size[1] * .8), r.uniform(size[0] * .7, size[1] * .6); e = (r.uniform(0, 360), r.uniform(-16, 16), r.uniform(-16, 16)); x, y = cx + q * np.cos(a), cy + q * np.sin(a)
        if k >= n: x, y, sx, sy, sz, yw = fixed[k - n]; e = (yw, e[1] * .4, e[2] * .4); q = rad
        if lod >= 2 and max(sx, sy, sz) < size[0] + .45 * (size[1] - size[0]): continue
        m.add(block(sx, sy, sz, seed + k, lod, breaks=2, R=euler(*e), c=(x, y, zmax * max(0, 1 - q / rad) + sz / 2 - r.uniform(1.5, 4)), rough=rough and max(sx, sy) > size[0] + .5 * (size[1] - size[0]), chips=int(rough)))
    return m


def donor(lod=0):
    """not a prop: the door colonnette on its own in the open, so that its chart bakes clean for every copy"""
    return colonnette(CH, CW / 2 / np.pi / 1.1, 0).transform(None, (0, 0, 60))


def rect(x0, y0, x1, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# ---------------------------------------------------------------- sculpture: signed distance bodies sampled as lofts
def smin(a, b, k): h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)
def s_ell(P, c, r, R=None): q = (P - np.asarray(c, float)) if R is None else (P - np.asarray(c, float)) @ R; r = np.asarray(r, float); k0 = np.linalg.norm(q / r, axis=1); return k0 * (k0 - 1) / (np.linalg.norm(q / r ** 2, axis=1) + 1e-9)


def s_chain(P, pts, rr, sy=1.0):
    """tapered limb through points; sy > 1 widens it sideways (y)"""
    pts = np.asarray(pts, float) * [1, 1 / sy, 1]; P = P * [1, 1 / sy, 1]; rr = np.broadcast_to(np.asarray(rr, float), (len(pts),)); best = np.full(len(P), 99.0)
    for i in range(len(pts) - 1): a, b = pts[i], pts[i + 1]; d = b - a; t = np.clip((P - a) @ d / (d @ d), 0, 1); best = np.minimum(best, np.linalg.norm(P - a - t[:, None] * d, axis=1) - rr[i] - (rr[i + 1] - rr[i]) * t)
    return best


def sdf_loft(f, A, B, na, ns, R_, caps=2, side=(0, 1.0, 0), phase=0.0, squeeze=1.0):
    """skin of the body f (star-shaped round the axis A-B): rays leave the axis square to it, and fan over its two ends. -> P (ns + 1, k, 3)"""
    A, B = np.asarray(A, float), np.asarray(B, float); ax = (B - A) / np.linalg.norm(B - A); s = np.asarray(side, float); up = np.cross(ax, s); th = np.linspace(0, 2 * np.pi, ns + 1) + phase; rows = [(A, -x) for x in np.linspace(90, 0, caps + 1)[:-1]] + [(A + (B - A) * t, 0.0) for t in np.linspace(0, 1, na)] + [(B, x) for x in np.linspace(0, 90, caps + 1)[1:]]; P = np.zeros((ns + 1, len(rows), 3))
    for j, (o, e) in enumerate(rows):
        c, q = np.cos(np.radians(e)), np.sin(np.radians(e)); D = np.outer(np.sin(th), s) * c + np.outer(np.cos(th), up) * c + ax * q; r = np.linspace(R_, 0, 72); X = o + D[:, None] * r[:, None]; v = f(X.reshape(-1, 3)).reshape(len(th), -1); i = np.where((v < 0).any(1), np.argmax(v < 0, 1), 71); hi = r[np.maximum(i - 1, 0)]; lo = r[i]
        for _ in range(12): m = (lo + hi) / 2; w = f(o + D * m[:, None]) < 0; lo = np.where(w, m, lo); hi = np.where(w, hi, m)
        P[:, j] = o + D * lo[:, None]
    P[-1] = P[0]; return P


def net_fit(P, n, mat, part, focus=()):
    """a fine grid of sdf_loft as a net of n points, put where the net lies farthest from the skin: a plain grid folds across ridges narrower than its
    meshes. P goes once round a body that is the same left and right: one half is fitted and mirrored (y); the poles are a few points that
    coincide; focus = (point, radius, gain): where the eye rests, more points"""
    m = geo.surface(P, mat, part); a, b = P.shape[0] // 2 + 1, P.shape[1]; P = P[:a]; m.V, m.T, m.N = m.V[:a * b], m.T[:a * b], m.N[:a * b]; n = n // 2; w, h = m.charts[0]['w'], m.charts[0]['h']; V = P.reshape(-1, 3); T = m.T.copy(); X = T * [w, h]; id_ = np.arange(a * b).reshape(a, b); seam = [0, b - 1]
    while len(seam) < max(4, int(n ** .5 * .75)): q = np.sort(seam); t = np.arange(b); e = np.linalg.norm(P[0] - np.stack([np.interp(t, q, P[0][q, k]) for k in range(3)], 1), axis=1) + 1e-3 * np.min(np.abs(t[:, None] - q), 1); seam.append(int(np.argmax(e)))
    wt = 1 + (focus[2] * np.exp(-(np.linalg.norm(V - focus[0], axis=1) / focus[1]) ** 2) if len(focus) else 0); pol = np.linspace(0, a - 1, 5 if n > 40 else 3).round().astype(int); K_ = np.unique(np.concatenate([id_[0, seam], id_[-1, seam], id_[pol, 0], id_[pol, -1]]))
    while True:
        D = Delaunay(X[K_]); s = D.find_simplex(X, tol=1e-9); t = D.transform[s]; c = np.einsum('ijk,ik->ij', t[:, :2], X - t[:, 2]); c = np.column_stack([c, 1 - c.sum(1)]); e = np.linalg.norm((V[K_][D.simplices[s]] * c[..., None]).sum(1) - V, axis=1) * wt; e[s < 0] = 0; e[id_[:, [0, -1]].ravel()] = 0
        if len(K_) >= n: break
        o = np.argsort(-e)[:max(4, (n - len(K_)) // 3) * 8]; _, i = np.unique(s[o], return_index=True); o = o[np.sort(i)][:max(1, min((n - len(K_) + 2) // 3, n - len(K_)))]; K_ = np.concatenate([K_, o])
    m.V, m.T, m.N, m.F = V[K_], T[K_], m.N[K_], D.simplices.astype(np.int64); q = m.V[m.F]; k = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) > 1e-6; t = m.T[m.F]; f = (t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 1, 1] - t[:, 0, 1]) * (t[:, 2, 0] - t[:, 0, 0]) < 0; m.F[f] = m.F[f][:, ::-1]; m.F = m.F[k]; k = len(m.V); m.F = np.vstack([m.F, m.F[:, ::-1] + k]); m.V = np.vstack([m.V, m.V * [1, -1, 1]]); m.T = np.vstack([m.T, m.T * [-1, 1] + [1, 0]]); m.N = np.vstack([m.N, m.N * [1, -1, 1]]); m.FC = np.zeros(len(m.F), np.int64); m.FP = m.FC.copy(); return m


def sdf_mesh(f, P, mat, name, part=None, eps=.25, net=0, focus=(), **kw):
    """grid of sdf_loft -> mesh with the body's own smooth normals; net: number of points of a fitted net instead of the whole grid"""
    m = geo.surface(P, mat, part or frame()) if not net else net_fit(P, net, mat, part or frame(), focus); g = np.stack([f(m.V + eps * np.eye(3)[k]) - f(m.V - eps * np.eye(3)[k]) for k in range(3)], 1); m.N = g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-9)
    if np.einsum('ij,ij->', m.face_normals(), m.N[m.F].sum(1)) < 0: m.F = m.F[:, ::-1]
    return named(m, name, **kw)


# ---------------------------------------------------------------- stone shaders of the atlas
CAVITY = {}      # carving name -> (u, v) -> how deep a point lies below its surroundings, 0..1


def rel_cav(ctx):
    """hollows of a carving out of its own height image (finer than the ray-traced cavity mask), its rain-washed crests, and where its skin has
    spalled off (Carve.scar)"""
    c, r, sc = (np.zeros(ctx.n, np.float32) for _ in range(3))
    for k in np.unique(ctx.chart):
        i = ctx.chart_info[k]; n = str(i.get('rel') or i.get('hf') or '').split('.'); q = ctx.chart == k
        if len(n) < 2 or n[0] != 'kh' or n[1] not in _REL: continue
        w = _REL[n[1]]
        if n[1] not in CAVITY: g = lambda s: ndimage.gaussian_filter(w.H, s * w.p); b1, b2 = g(.35), g(1.3); fr = 1 if not hasattr(w, 'fresh') else 1 - w.fresh; CAVITY[n[1]] = (np.clip((b1 - w.H) * 2.2 + (b2 - w.H) * .9, 0, 1) * fr, np.clip((w.H - b1) * 2.0 + (w.H - b2) * .5, 0, 1), getattr(w, 'scar', 0 * w.H))
        T = ctx.T[q]; x0, y0, x1, y1 = i.get('box') or (0, 0, w.w, w.h); u, v = (x0 + T[:, 0] * (x1 - x0)) / w.w, (y0 + T[:, 1] * (y1 - y0)) / w.h; p = [np.clip(1 - v, 0, 1) * (w.H.shape[0] - 1), np.clip(u, 0, 1) * (w.H.shape[1] - 1)]
        for o, im in zip((c, r, sc), CAVITY[n[1]]): o[q] = ndimage.map_coordinates(im, p, order=1, mode='nearest')
    return c * (1 - .7 * sc), r, sc


def lichen3(ctx, off=0.0):
    """crustose lichen on a solid: thalli of three sizes in colonies, the big ones hollow"""
    P = ctx.P; o = np.zeros(ctx.n, np.float32); f = n3(ctx, .9, 3, 261) - .5; col = ss(.56, .68, n3(ctx, .055, 3, 262) + .10 * (n3(ctx, .3, 3, 263) - .5))
    for k, (s, big) in enumerate(((.30, 1), (.62, 0), (1.3, 0))): d, _, c = cells(P[:, 0] * s + off, P[:, 1] * s, P[:, 2] * s, seed=264 + k); R = .16 + .34 * hash01(c, 5) ** 2; e = d / R * (1 + .5 * f); o = np.maximum(o, ss(1.05, .82, e) * ((.30 + .7 * ss(.45, .85, e)) if big else .85) * (hash01(c, 6) > .45) * (.6 + .4 * hash01(c, 7)))
    return o * col


def khstone(ctx, base=BASE, bed=.03, grow=1.0, warm=0.0):
    """carved or dressed sandstone: a grey-green skin over a warm heart that shows where the skin has flaked off; the dirt of centuries in the
    ground of the carving, crests washed pale. Growth follows water: hollows, joints, ledges and the wet foot, as a film without an edge
    chart parameters: rh height of the relief, moss 0..1, aomin: no baked shadow darker than this (surfaces that part in far LODs)"""
    P = ctx.P; big, mid, fine, g = n3(ctx, .045, 4, 81), n3(ctx, .22, 5, 82), n3(ctx, 1.1, 3, 87) - .5, n3(ctx, 3.2, 3, 83) - .5; b = fbm(P[:, 0] * .02, P[:, 1] * .02, P[:, 2] * .9 + mid, 3, seed=84); h0 = K.hf_of(ctx); az = K.cparam(ctx, 'aoz', -99.0); am = K.cparam(ctx, 'aomin') * ss(az, az + 5, P[:, 2]); ao = np.maximum(ctx.ao, am); cav = ctx.cav * (1 - np.clip(am * 1.6, 0, 1)); rc, rr, sc = rel_cav(ctx); up = np.clip(ctx.N[:, 2], 0, 1); z = P[:, 2] - max(float(ctx.lo[2]), 0.0)
    fl = ss(.60, .655, n3(ctx, .10, 5, 85) + .03 * fine); pit = ss(.70, .84, n3(ctx, .9, 3, 86)) * ss(.4, .7, mid); col = mix(base, GREY_, ss(.34, .70, big)); col = mix(col, PINK, np.clip(fl * .60 + warm + .45 * sc, 0, 1)) * (.94 + .22 * g + .08 * b)[:, None]; col = col * (1 - .35 * pit)[:, None]
    dk = np.clip(cav * .50 + rc * .58 + .30 * (1 - ao), 0, 1); col = mix(col, col * .50, dk); col = mix(col, col * 1.22, np.clip(ctx.edge * .4 + rr * .45, 0, .8)); rh = K.cparam(ctx, 'rh'); q = rh > 0
    if q.any(): t = h0 / np.maximum(rh, .05); col = col * np.where(q, (1 - .28 * ss(.45, .0, t) * np.clip(1 - 1.2 * am, .2, 1) * (1 - sc)) * (1 + .15 * ss(.55, 1.0, t)), 1)[:, None]
    m = np.clip(.42 + 2.4 * (n3(ctx, .032, 3, 271) - .5) + .8 * (mid - .5), 0, 1.3); foot = np.clip(1 - z / 11.0, 0, 1); src = .75 * cav + 1.05 * rc + .30 * (1 - ao) + .34 * up * ss(.40, .75, mid) + .42 * foot * ss(.35, .65, mid) + .55 * pit * up; am_ = np.array([float(c.get('moss', 1.0)) for c in ctx.chart_info])[ctx.chart] * grow
    t = np.clip(src * (.25 + 1.0 * m) - .15, 0, 1.2) * am_ * (1 - .7 * np.clip(rr + .6 * ctx.edge, 0, 1)); t = np.clip(t * (1 + 1.3 * fine + .9 * g), 0, 1)
    run = ss(.57, .86, n3(ctx, .13, 4, 272, sz=.010) + .16 * fine) * ss(.42, .66, n3(ctx, .035, 3, 273)) * (1 - up) * (1 - .6 * rr) * np.minimum(am_, 1); col = mix(col, ALGAE * 1.3, run * .42); soil = np.clip(1 - z / 4.0, 0, 1) * (.4 + .9 * mid) * (ctx.lo[2] > -30); col = mix(col, c3(.27, .215, .155), np.clip(soil, 0, 1) * .5)
    col = film_colour(col, t, .55 + 1.6 * fine - .5 * m + .4 * ctx.edge, 2 * g); l = lichen3(ctx) * (1 - np.clip(1.6 * t, 0, 1)) * (1 - .7 * dk) * np.minimum(am_, 1); col = mix(col, CRUST * (1 + .3 * g)[:, None], l * .62); st = np.array([float(p.get('tone', .5)) for p in ctx.parts])[ctx.part]; col = col * (.90 + .20 * st)[:, None]
    return dict(color=np.clip(col * (.62 + .38 * ao)[:, None], 0, 1), rough=np.clip(.86 + .10 * g + .08 * t, 0, 1), metal=np.zeros(ctx.n), ao=ao, height=h0 + bed * b - .20 * pit - .16 * fl + .05 * g + .05 * fine + .10 * t * (.6 + fine) + .02 * l)


DETAIL = {}      # chart 'det' name -> f(L) in part space: fine carving on a sculpted body


def khsculpt(ctx):
    """sandstone with fine carving given as a function of the part's own space (scales, lids, teeth)"""
    h = np.zeros(ctx.n, np.float32)
    for c in np.unique(ctx.chart):
        k = ctx.chart_info[c].get('det')
        if k: q = ctx.chart == c; h[q] = DETAIL[k](ctx.L[q] / ctx.chart_info[c].get('k', 1.0))
    o = khstone(ctx, grow=0.0); o['height'] = o['height'] + h; o['color'] = o['color'] * (1 + .55 * np.clip(h, -.8, .25))[:, None]; return o


def fracture(ctx):
    """a break some centuries old: the warm heart of the stone, rough, bedded in thin steps, greying; growth only where water stands"""
    P = ctx.P; n = fbm(P[:, 0] * .10, P[:, 1] * .10, P[:, 2] * .22, 4, seed=201); s = terraces(n * 1.6 + .25 * fbm(P[:, 0] * .4, P[:, 1] * .4, P[:, 2] * .9, 3, seed=202), 2.4, .25); o = khstone(ctx, base=c3(.490, .425, .335), bed=.10, grow=.55, warm=.18); r = fbm(P[:, 0] * .8, P[:, 1] * .8, P[:, 2] * 1.6, 4, seed=203)
    o['height'] = o['height'] + .42 * s + .22 * r; o['color'] = np.clip(o['color'] * (1 + .16 * r)[:, None], 0, 1); return o


def pack_best(charts, size, fill, tries=900):
    """skyline packing over many orders: -> (px per unit, rects, turned) like tv_kit.pack"""
    G = K.bake.GUTTER; w = np.array([c['w'] for c in charts]); h = np.array([c['h'] for c in charts]); n = len(w); r = np.random.RandomState(7); best = K.pack_plain(charts, size, fill); st = 8; Z = size // st
    def lay(d, order, turn):
        A = np.maximum(3, np.ceil(np.where(turn, h, w) * d)).astype(int) + 2 * G; B = np.maximum(3, np.ceil(np.where(turn, w, h) * d)).astype(int) + 2 * G; a = -(-A // st); sky = np.zeros(Z, int); out = [None] * n
        if a.max() > Z: return None
        for i in order:
            top = np.lib.stride_tricks.sliding_window_view(sky, a[i]).max(1); k = int(np.argmin(top)); y = int(top[k])
            if y + B[i] > size: return None
            sky[k:k + a[i]] = y + B[i]; out[i] = (k * st + G, y + G, int(A[i]) - 2 * G, int(B[i]) - 2 * G)
        return out
    for t in range(tries if n < 200 else 0):
        turn = h > w; turn = np.where(r.rand(n) < (.35 if t % 2 else .1), ~turn, turn); b = np.where(turn, w, h); a = np.where(turn, h, w); order = np.argsort(-(b if t % 3 else a * b) * r.uniform(1 - .5 * r.rand(), 1, n)); d = best[0] * 1.012; q = lay(d, order, turn)
        while q is not None: best = (d, q, turn); d *= 1.008; q = lay(d, order, turn)
    return best


K.pack_plain = K.pack


class KitN(K.Kit):
    """the shared atlas, with a true high-to-low bake for sculpted charts: chart parameter 'sdf' = name in BODY; the normal map there is the
    gradient of the whole body (fine carving and all) seen from the net's own interpolated normals"""
    def layout(s):
        """tv_kit's layout with a better packing: few, large charts leave a third of the sheet empty when they are laid in one fixed order, so
        many orders and orientations are tried and the densest kept (same seed, same result)"""
        if s.lay is None:
            pk = K.pack
            try: K.pack = pack_best; super().layout()
            finally: K.pack = pk
        return s.lay

    def bake(s, verbose=True):
        import build_prop as BP
        b = super().bake(verbose); own, rects, d = s.lay; Z = s.size; nm = b['normal']
        for k, (n, l, i, _) in own.items():
            f = s.cache[n][l].charts[i].get('sdf')
            if not f: continue
            sub = BP.submesh(s.cache[n][l], [i]); t = sub.T; R = np.array(rects[k], float); uv = (R[:2] + (t[:, ::-1] if s.turn[k] else t) * R[2:]) / Z; face, w = K.rasterise(sub, uv, Z); mk = face >= 0; fi = face[mk]; w = w[mk][..., None]; Fv = sub.F[fi]; P = (sub.V[Fv] * w).sum(1); N = (sub.N[Fv] * w).sum(1); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9
            e1, e2 = sub.V[Fv[:, 1]] - sub.V[Fv[:, 0]], sub.V[Fv[:, 2]] - sub.V[Fv[:, 0]]; d1, d2 = uv[Fv[:, 1]] - uv[Fv[:, 0]], uv[Fv[:, 2]] - uv[Fv[:, 0]]; det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]; T = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det; B = -(e2 * d1[:, :1] - e1 * d2[:, :1]) / det
            T -= N * (T * N).sum(1, keepdims=True); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9; B -= N * (B * N).sum(1, keepdims=True); B /= np.linalg.norm(B, axis=1, keepdims=True) + 1e-9; p = sub.parts[sub.FP[0]]; k_ = np.linalg.norm(p['R'][:, 0]); L = (P - p['o']) @ p['R'] / k_ ** 2 / s.cache[n][l].charts[i].get('k', 1.0); G = BODY[f]; h = .07
            for _ in range(2): v = G(L); g = np.stack([G(L + h * np.eye(3)[a]) - G(L - h * np.eye(3)[a]) for a in range(3)], 1); g /= np.linalg.norm(g, axis=1, keepdims=True) + 1e-9; L = L - g * np.clip(v, -1.2, 1.2)[:, None] * .7
            g = g @ p['R'].T; q = np.stack([(g * T).sum(1), (g * B).sum(1), np.maximum((g * N).sum(1), .15)], 1); q /= np.linalg.norm(q, axis=1, keepdims=True); f0 = nm[mk]; q[:, :2] += .7 * f0[:, :2]; nm[mk] = q / np.linalg.norm(q, axis=1, keepdims=True)
        return b


BODY = {}        # chart 'sdf' name -> signed distance of the finished body


SH = dict(kh=khstone, sk=khsculpt, fr=fracture, fig=lambda c: figbark(c))
KIT = KitN('tv_khmer', 2048, SH)


# ================================================================ 4. the models
# ---------------------------------------------------------------- naga balustrade
NB_L, NB_C = 162.0, 54.0         # length of the serpent's skin along its axis, girth


def scales(s, a, W, L):
    """overlapping round scales, tips toward -s: s along, a around, both in units; W wide, L from row to row. 0..1"""
    s, a = np.broadcast_arrays(np.asarray(s, float) / L, np.asarray(a, float) / W); z = np.zeros(s.shape, np.float32); done = np.zeros(s.shape, bool); k0 = np.ceil(s)
    for j in (1, 0):
        k = k0 + j; dy = k - s; u = (a + .5 * (k % 2)) % 1 - .5; e = np.hypot(u / .54, dy / 1.42); m = (e < 1) & ~done; f = (.30 + .62 * dy / 1.42) * np.clip((1 - e) * 4.5, 0, 1) ** .5 + .20 * np.clip(1 - np.abs(e - .80) / .13, 0, 1) + .22 * np.clip(1 - np.abs(u) / .08, 0, 1) * np.clip((.75 - e) * 4, 0, 1); z = np.where(m, f, z); done |= m
    return z


def naga_skin(u, v):
    """chart of the serpent: u round (0 = belly line, .5 = back), v along from the break to the hood. Scales on back and flanks, plates under
    the belly, a dorsal line of lozenges, two carved collars, the joints between the three stones, chips"""
    a = (np.asarray(u, float) - .5) * NB_C; s = np.asarray(v, float) * NB_L; b = np.abs(a); back = b < 17.5; h = .80 * scales(s, a, 3.4, 3.0); pl = .42 * np.clip(1 - np.abs((s / 2.6) % 1 - .5) / .5, 0, 1) ** .45 - .06; h = np.where(back, h, pl); h = h + .55 * np.clip(1 - np.abs(b - 17.5) / .75, 0, 1) ** .5
    q = np.abs((s / 4.2) % 1 - .5) * 4.2; dl = np.clip(1 - (b / 1.5 + q / 1.9), 0, 1); h = np.where(b < 1.9, .25 + .55 * np.clip(dl * 3, 0, 1) ** .5, h)
    for c in (21.0, 66.0, 121.0):                             # collars: petals between two pearl strings
        d = s - c; m = np.abs(d) < 4.4; k = .55 + .35 * np.clip(1 - np.abs(np.abs(d) - 3.7) / .55, 0, 1) ** .5 * (.6 + .4 * np.cos(a * 2 * np.pi / 1.35)); e = np.hypot(((a / 2.7) % 1 - .5) / .46, d / 3.0); k = np.where(np.abs(d) < 3.0, .50 + .50 * np.clip((1 - e) * 2.4, 0, 1) ** .5 - .3 * np.clip(1 - np.abs(e - .45) / .14, 0, 1), k); h = np.where(m, k, h)
    for c in (47.0, 93.0): h = h - .85 * np.exp(-((s - c - .5 * np.sin(a * .3)) / .28) ** 2)
    n = fbm(s * .055, np.cos(u * 2 * np.pi) * 1.2, np.sin(u * 2 * np.pi) * 1.2, 4, seed=61); sp = ss(.27, .30, n); return h * (1 - .85 * sp) + .16 * sp + .05 * fbm(s * .6, a * .6, 0 * s, 3, seed=62)


K.HF['nb.skin'] = naga_skin
HOOD = (70.0, 62.0)              # hood panel: across x up; its foot is at z = 42
HC = np.array([35.0, 23.0])      # the root of the fan in panel units
FAN = [np.radians(a) for a in (-9, 24, 57, 90, 123, 156, 189)]
FR = (18.5, 19.5, 20.0, 22.5, 20.0, 19.5, 18.5)      # neck lengths


def hood_half(y):
    """half width of the hood below the root of the fan: it grows out of the throat, no wider than the neck at the bottom"""
    return np.interp(y, [0, 3, 7, 11, 14.5, 18, 21, 24, 30], [7.6, 8.4, 9.8, 12.2, 15.2, 19.4, 23.6, 26.5, 27.5])


def hood_carve(back=False, ppu=11.0):
    """the spread hood: seven necks fan out of one breast, each with its belly plates, webbed together, a jewel on the breast, a crest of
    flame leaves behind every head; the back side: seven ridges with scales"""
    w, h = HOOD; c = Carve(w, h, ppu); X, Y = c.x - HC[0], c.y - HC[1]; rr = np.hypot(X, Y); th = np.arctan2(Y, X)
    for j in (1, 0):
        for k in range(7 if not j else 6):
            a = FAN[k] if not j else (FAN[k] + FAN[k + 1]) / 2; R0 = FR[k] if not j else (FR[k] + FR[k + 1]) / 2; q = np.array([np.cos(a), np.sin(a)]); sd = np.sign(-q[0]) if abs(q[0]) > .05 else 0; mid = k == 3 and not j; L_ = (17.4 if mid else 16.4) if not j else 11.5
            for d_, l_ in (((-1, .72), (1, .72), (0, 1.0)) if not j else ((0, 1),)): b = a + d_ * .16; p = HC + (R0 - 1.0) * np.array([np.cos(b), np.sin(b)]); c.flame(p[0], p[1], L_ * l_, 7.4 if d_ == 0 else 5.2, np.degrees(a) + d_ * 14, 2.2 if not j else 1.5, .3, curl=.22 * sd, veins=3)
    body = np.where(c.y < HC[1] + 2, np.abs(X) < hood_half(c.y) - .15, rr < 22.5); web = np.interp(((th + np.pi / 2) % (2 * np.pi)) - np.pi / 2, np.array(FAN), np.array(FR)) - 1.6 * np.abs(np.sin((th - FAN[0]) / np.radians(33) * np.pi)); body &= np.where((th > FAN[0]) & (th < FAN[-1] - 2 * np.pi) | (c.y > HC[1] - 4), rr < web + 1.0, True); c.H[body] = np.maximum(c.H[body], 1.0)
    edge = ndimage.distance_transform_edt(body) / ppu; c.H = np.where(body, np.maximum(c.H, 1.0 + 1.1 * np.clip(1 - np.abs(edge - 1.1) / 1.0, 0, 1) ** .5), c.H); L = Carve(w, h, ppu, layer=True)
    if not back:
        L.ell(35, 6, 13.0, 15, -2.2, 4.8, k=1.5)
        for k in (0, 6, 1, 5, 2, 4, 3):
            a = FAN[k]; q = np.array([np.cos(a), np.sin(a)]); o = np.array([35 + q[0] * 4.5, 12 + 4.5 * q[1]]); e = HC + q * (FR[k] - 1.0); g = spline([(35 + q[0] * 3.0, 3.0), (o[0], o[1]), tuple(o * .45 + e * .55 + [0, .5]), tuple(e)], 22); z = np.linspace(1.0, 1.7, 22) + (.5 if k == 3 else 0); L.limb(np.column_stack([g, z]), np.linspace(2.0, 3.7 if k == 3 else 3.2, 22), k=.35, flat=.85)
            d = np.gradient(g, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); n_ = np.column_stack([-d[:, 1], d[:, 0]])
            for t in np.linspace(5, 21, 13): p = np.array([np.interp(t, np.arange(22), g[:, m]) for m in (0, 1)]); v = np.array([np.interp(t, np.arange(22), n_[:, m]) for m in (0, 1)]); L.groove([p - v * 2.2 + d[int(t)] * .4, p, p + v * 2.2 + d[int(t)] * .4], .50, .42)
        for r_, l in ((13.0, .7), (10.2, .55)): t = np.radians(np.linspace(200, 340, 21)); p = np.column_stack([35 + r_ * np.cos(t), 20.5 + r_ * .92 * np.sin(t)]); L.band(p, .75, .35); L.at(0, 0); [L.ell(*x, .55, .55, float(L.H[int((h - x[1]) * ppu), int(x[0] * ppu)]) - .1, .55, k=.03) for x in p[1:-1]]
        z0 = 3.6; L.ell(35, 9.2, 4.6, 4.6, z0 - 1.2, 2.4, k=.1)
        for i in range(8): a = i * np.pi / 4; L.ell(35 + 2.7 * np.cos(a), 9.2 + 2.7 * np.sin(a), 1.35, .85, z0 + .75, .8, a=np.degrees(a), k=.04)
        L.ell(35, 9.2, 1.25, 1.25, z0 + 1.0, 1.0, k=.04); [L.flame(35 + x, 5.0, l, 2.4, 270, 1.5, z0 - 1.2, curl=0) for x, l in ((-2.6, 3.4), (2.6, 3.4), (0, 4.8))]
    else:
        L.ell(35, 4, 13.0, 16, -1.6, 4.4, k=1.5)
        for k in (0, 6, 1, 5, 2, 4, 3): a = FAN[k]; q = np.array([np.cos(a), np.sin(a)]); e = HC + q * (FR[k] + 2.5); g = spline([(35 + q[0] * 2.0, 2.0), (35 + q[0] * 4.5, 12 + 4.5 * q[1]), tuple(e)], 14); L.limb(np.column_stack([g, np.linspace(.7, 1.2, 14)]), np.linspace(2.6, 3.4, 14), k=.4, flat=.75)
        L.H = L.H + .40 * scales(-rr + 60, th * 13.0, 2.7, 2.5) * (L.H > .8)
    c.fresh = np.maximum(.9 * ss(1.15, .8, np.hypot((c.x - 35) / 13, (c.y - 3) / 12)), .9 * np.max([ss(6.5, 4.0, np.hypot(X - FR[k] * np.cos(FAN[k]), Y - FR[k] * np.sin(FAN[k]))) for k in range(7)], 0)) if not back else 0 * c.x      # ground hidden in LOD0 by the jewel's setting and by the heads: not dirtied, the far LODs bare some of it
    c.over(L, 0.0, .3); wear(c, .34, 83 + back, .55, keep=[(35, 15, 9)]); return c


def _register(name, fn):
    def g():
        c = fn(); _REL[name] = c; K.HF['kh.' + name] = c.get(); return c
    LAZY[name] = g


LAZY = {}
for _n, _f in dict(devA=lambda: devata(0), devB=lambda: devata(1), lintel=lintel, ped=pediment, ant=antefix, leaf=door_leaf).items(): _register(_n, _f)
_register('pilA', lambda: pillar_face(0)); _register('pilB', lambda: pillar_face(1)); _register('hoodF', lambda: hood_carve(False)); _register('hoodB', lambda: hood_carve(True))


def nh_upper(P, s=1.0):
    """upper half of a naga head, x forward, z up: skull and cheek, square muzzle turned up at the lip, brow rolls, round eyes under them,
    nostrils, diadem. s > 1: the same with softer seams, for the net (the fine seams are in the normal map). The skull is full behind the brows, so they are rolls that lie on it, without an undercut"""
    Q = np.column_stack([P[:, 0], np.abs(P[:, 1]), P[:, 2]]); J = lambda a, b, k: smin(a, b, k * s); d = s_ell(P, (-.6, 0, 1.4), (4.6, 3.8, 3.6)); d = J(d, s_ell(Q, (-1.6, 2.9, -.4), (2.5, 1.5, 2.5)), .7); d = smin(d, s_chain(P, [(1, 0, 1.4), (5.0, 0, 1.3), (7.6, 0, 1.9)], [2.0, 1.55, 1.35], 1.55), 1.3); d = J(d, s_ell(P, (8.3, 0, 2.5), (1.7, 2.3, 1.5)), .7)
    d = J(d, s_chain(Q, [(-1.5, 3.6, .2), (2.5, 3.4, -.1), (6.0, 2.7, .3), (8.8, 1.7, 1.3), (9.6, .2, 2.3)], [.75, .72, .65, .6, .55]), .35); d = J(d, s_chain(Q, [(5.2, .8, 3.3), (4.3, 2.1, 4.25), (2.6, 3.3, 4.65), (.7, 3.75, 4.1), (-.6, 3.7, 3.1)], [.5, .8, .82, .62, .35]), .25)
    d = J(d, s_ell(Q, (2.7, 2.35, 1.0), (3.6, 1.15, 1.7)), .9); d = J(d, s_chain(Q, [(4.4, 0, 2.5), (2.8, 1.9, 3.0), (.6, 2.5, 3.0), (-1.4, 2.2, 2.3)], [1.35, 1.75, 1.85, 1.6]), .5); d = J(d, s_ell(Q, (2.95, 3.05, 2.55), (1.6, 1.5, 1.55)), .08); d = J(d, s_ell(Q, (8.5, 1.25, 3.5), (.95, .75, .7)), .3); d = J(d, s_chain(Q, [(1.4, 0, 5.3), (.4, 2.2, 4.8), (-1.2, 3.6, 3.6)], [.75, .55, .35]), .25); return J(d, s_ell(P, (-1.2, 0, 5.4), (2.6, 1.6, 3.2)), .8)


def nh_lower(P):
    """lower jaw, dropped open: chin curled up, lip roll, tongue"""
    Q = np.column_stack([P[:, 0], np.abs(P[:, 1]), P[:, 2]]); d = s_chain(P, [(-2.0, 0, -1.2), (2.0, 0, -2.6), (5.6, 0, -3.9)], [1.9, 1.35, 1.0], 1.75); d = smin(d, s_ell(P, (6.4, 0, -3.5), (1.3, 1.8, 1.2)), .6); d = smin(d, s_chain(Q, [(-1.5, 3.3, -.6), (2.0, 2.9, -1.8), (5.4, 2.0, -2.9), (7.2, .3, -2.7)], [.75, .6, .55, .55]), .3); d = smin(d, s_ell(Q, (-1.5, 3.05, -1.1), (2.3, 1.25, 1.7)), .5); return smin(d, s_chain(P, [(0, 0, -.9), (3.0, 0, -2.0), (5.0, 0, -2.3)], [.9, .75, .4], 1.6), .3)


def nh_detail(L):
    """fine carving of the head: teeth under the lip, pupil and lids, wrinkles over the muzzle, scales on the skull, pearls on the diadem"""
    x, y, z = L[:, 0], np.abs(L[:, 1]), L[:, 2]; h = np.zeros(len(L)); lipz = np.interp(x, [-1.5, 2.5, 6, 8.8, 9.6], [.2, -.1, .3, 1.3, 2.3]); t = (z < lipz - .35) & (z > lipz - 1.5) & (x > 0) & (z > -1.3); h = np.where(t, .35 * np.abs(np.sin(x * 2.9 + y * 1.2)) ** .5, h)
    e = np.hypot(x - 2.95, z - 2.55); ey = (y > 2.7) & (e < 1.6); h = np.where(ey, -.35 * np.exp(-((e - 1.35) / .16) ** 2) - .42 * np.exp(-((e - .55) / .15) ** 2), h); wr = (x > 4.2) & (x < 7.6) & (z > 1.6); h = np.where(wr, .07 * np.cos(x * 2.9 - np.sqrt(y * y + .8) * 1.3) * ss(4.2, 4.8, x) * ss(7.6, 7.0, x), h)
    sk = (x < 1.4) & (z < 4.4) & ~ey; h = np.where(sk, .34 * scales(x + 40, z * .9 + y * .5 + 30, 1.9, 1.7), h); di = np.abs(z - np.interp(y, [0, 2.4, 4], [5.3, 4.9, 3.6])) < .5; h = np.where(di & (x > -1.5) & (x < 2.6), .28 * np.abs(np.cos(y * 2.6)), h); cr = (z > 5.9); h = np.where(cr, .25 * np.cos(np.arctan2(L[:, 1], z - 3) * 16), h); return h - .28 * np.exp(-(np.hypot(x - 9.1, z - 3.6) / .35) ** 2) * (y > .6)


DETAIL['nh'] = lambda L: .26 * nh_detail(L); BODY['nh.up'] = lambda P: nh_upper(P) - .70 * nh_detail(P); BODY['nh.lo'] = lambda P: nh_lower(P) - .22 * scales(P[:, 0] + 40, np.abs(P[:, 1]) + 20 + P[:, 2] * .8, 1.9, 1.7) * (P[:, 2] < -2.6)


def naga_head(lod, k=1.0):
    """one head, about 14 u long before k"""
    m = geo.Mesh(); pt = frame(); na, ns, cap, net = [(52, 88, 12, 300), (40, 64, 9, 100), (30, 48, 7, 34), (2, 4, 1, 0)][lod]
    soft = lambda P: nh_upper(P, 2.4) + .06; m.add(sdf_mesh(soft, sdf_loft(soft, (-1.6, 0, 1.6), (7.6, 0, 2.2), na, ns, 9.5, cap, phase=np.pi), 'sk', 'nh.up', pt, net=net, focus=((2.95, -4.2, 2.55), 1.5, 2.0), det='nh', dens=2.6, sdf='nh.up', k=k, aomin=.45)); m.add(sdf_mesh(nh_lower, sdf_loft(nh_lower, (-1.0, 0, -1.6), (5.9, 0, -3.5), [5, 3, 2, 2][lod], [12, 7, 4, 3][lod], 6.0, 1, phase=np.pi), 'sk', 'nh.lo', pt, dens=2.0, sdf='nh.lo', k=k, aomin=.45))
    if lod == 0:
        for s in (-1, 1):
            for x, y, z, l in ((7.4, 2.3, .8, 2.2), (4.4, 3.2, .1, 1.9)): f = geo.tube([(x, s * y, z), (x + .1, s * y * .97, z - l)], [.42, .10], 4, 'kh', pt, caps=False); m.add(named(f, 'nh.fang'))
    m.parts = [pt]; m.FP[:] = 0; return m.transform(None, (0, 0, 0), k)


def bend(m):
    """the hood is cupped forward like a cobra's and leans over a little"""
    y, z = m.V[:, 1] / 32.0, m.V[:, 2] - 60; m.V[:, 0] += 4.6 * y ** 2 + .055 * np.clip(z, -20, 60); m.N[:, 1] -= m.N[:, 0] * 9.2 * y / 32; m.N[:, 2] -= .055 * m.N[:, 0]; m.N /= np.linalg.norm(m.N, axis=1, keepdims=True); return m


def naga_balustrade(lod=0):
    """a length of naga balustrade: three moulded posts carry the serpent's body as a rail, three stones long and broken off behind; at +x
    it rears and spreads its seven-headed hood. One outer head was struck off long ago"""
    m = geo.Mesh(); L0 = lod == 0; Z = 42.0
    for k, x in enumerate((-52, -6, 38)):                                  # posts: plinth, waisted die with petals, bearing block hollowed for the body
        pl = rect(x - 6.6, -6.2, x + 6.6, 6.2); s = 1.0 + .02 * k
        if lod < 3: m.add(mould(pl, [(2.9, 0), (2.9, 4.2), (2.3, 5.0), (1.2, 5.0), (.9, 9.2), (0, 10.2), (0, 18.2), (.5, 19.0), (1.9, 23.6), (1.9, 26.4), (1.1, 27.3)] if lod < 2 else [(2.9, 0), (2.9, 4.8), (.4, 5.4), (0, 18.2), (1.9, 23.6), (1.2, 28)], ['plain', 'fillet', 'fillet', 'petal', 'fillet', 'scroll', 'fillet', 'petal', 'pearl', 'fillet'] if lod < 2 else ['plain', 'fillet', 'scroll', 'petal', 'pearl'], u0=17.0 * k, over=1.5 * (lod == 2)).transform(rot('z', (1.6, -1.1, .7)[k]) @ rot('x', (.6, -.5, .3)[k]), (0, 0, 0)))
        if lod < 3: m.add(lid([(x + 1.6 * np.sign(q[0] - x) + q[0] - x, q[1] * 1.2) for q in pl], 27.3 if lod < 2 else 27.65, 17.0 * k).transform(rot('z', (1.6, -1.1, .7)[k]) @ rot('x', (.6, -.5, .3)[k])))
        else: m.add(mould(pl, [(2.9, 0), (2.7, 5), (0, 6), (0, 18.2), (1.7, 28)], ['plain', 'fillet', 'scroll', 'petal'], u0=17.0 * k, over=1.5)); m.add(lid(rect(x - 8, -7.6, x + 8, 7.6), 27.7, 17.0 * k))
    # the body
    n = [27, 14, 8, 4][lod]; ns = [16, 10, 7, 5][lod]; X = np.linspace(-70.6, 44, 40); ax = np.vstack([np.column_stack([X, 1.2 * np.sin(X * .07), 34.4 + .7 * np.sin(X * .11 + 1)]), [(50.5, 0, 36.6), (55.2, 0, 41.8), (57.2, 0, 48.5), (58.0, 0, 55.5), (58.4, 0, 62), (58.6, 0, 66)]]); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ax, axis=0), axis=1))]); S_ = s[-1]
    r1 = np.interp(s, [0, 40, 116, 126, 138, 146, S_], [8.3, 8.7, 8.7, 8.4, 6.8, 4.6, 1.5]); r2 = np.interp(s, [0, 40, 116, 126, 138, 146, S_], [8.3, 8.9, 8.9, 9.6, 12.5, 14.0, 12.0]); t = np.sort(np.concatenate([np.linspace(0, 112, max(2, int(n * .62))), np.linspace(112, S_, n + 1 - max(2, int(n * .62)) + 1)[1:]])); g = lambda q, y: np.interp(q, s, y); C = np.stack([g(t, ax[:, i]) for i in range(3)], 1); D = np.stack([g(t + 1.5, ax[:, i]) - g(t - 1.5, ax[:, i]) for i in range(3)], 1); D /= np.linalg.norm(D, axis=1, keepdims=True); side = np.array([0, 1.0, 0]); up = np.cross(D, side); up /= np.linalg.norm(up, axis=1, keepdims=True); up = up * np.sign(up[0, 2] or 1); th = np.linspace(0, 2 * np.pi, ns + 1)
    P = np.stack([C + np.outer(g(t, r2) * np.sin(a), side) - up * (g(t, r1) * np.cos(a) * (1 - .10 * max(np.cos(a), 0) ** 3))[:, None] for a in th]); off = np.where(t < 47, 0, np.where(t < 93, 1, 2)); J = np.array([[0, 0, 0], [0, .55, -.35], [0, -.3, .2]])[off] if L0 else 0; P = P + J; N = np.stack([np.outer(np.sin(a) / g(t, r2), side) - up * (np.cos(a) / g(t, r1))[:, None] for a in th]); N /= np.linalg.norm(N, axis=2, keepdims=True)
    b = geo.surface(P, 'kh', frame(), N=N); b.F = b.F if np.einsum('ij,ij->', b.face_normals(), b.N[b.F[:, 0]]) > 0 else b.F[:, ::-1]; b.T = np.column_stack([np.repeat(np.linspace(0, 1, ns + 1), len(t)), np.tile(t / S_, ns + 1)])
    if L0: b.V += b.N * (naga_skin(b.T[:, 0], b.T[:, 1]) - .35)[:, None] * .8; b.V.reshape(ns + 1, len(t), 3)[-1] = b.V.reshape(ns + 1, len(t), 3)[0]
    b.charts[0].update(w=NB_C, h=S_); m.add(named(b, 'nb.skin', hf='nb.skin', rh=.75, dens=1.15, aomin=.62, aoz=40.0)); ring = b.V.reshape(ns + 1, len(t), 3)[:-1, 0]; c = ring.mean(0); r_ = np.random.RandomState(4); R2 = [ring, c + (ring - c) * .62 + np.column_stack([r_.uniform(-1.8, .4, ns), np.zeros((ns, 2))])]      # the break behind
    if lod < 2: q = geo.surface(np.stack([np.vstack([x, x[:1]]) for x in R2] + [np.tile(c + [-.6, 0, 0], (ns + 1, 1))], 1), 'fr', frame()); q.F = q.F if q.face_normals()[:, 0].sum() < 0 else q.F[:, ::-1]; q.T = .5 + (q.V[:, 1:] - c[1:]) / 20.0; q.charts[0].update(w=20.0, h=20.0); m.add(named(q.recompute_normals(60), 'nb.break'))
    else: q = geo.disk(c, ring, (-1, 0, 0), 'fr', frame()); q.T = .5 + (q.V[:, 1:] - c[1:]) / 20.0; q.charts[0].update(w=20.0, h=20.0); m.add(named(q, 'nb.break'))
    # hood
    cF = relief('hoodF'); tol = [.35, .8, 1.6, 3.2][lod]; po = simplify(outline(cF, .3, 1.0, 900, 23.0)[1:-1], tol); yy = np.array([20.0, 16.0, 12.0, 8.0, 4.0, 1.0] if lod < 2 else [16.0, 9.0, 1.0]); po = np.vstack([po, np.column_stack([HOOD[0] / 2 - hood_half(yy), yy]), np.column_stack([HOOD[0] / 2 + hood_half(yy), yy])[::-1]]); po = conform(po[np.linalg.norm(po - np.roll(po, 1, 0), axis=1) > .05], (3.2, 7, 14, 30)[lod]); nf, nb = [(1350, 420), (420, 150), (110, 60), (40, 34)][lod]
    f = tin('hoodF', nf, po, skirt=3.3, dens=1.35, part=frame(), fixed=True, edge='self'); f.charts[0].update(aomin=.62); f.transform(rot('z', 90), (60.5, 0, Z)); bk = tin('hoodB', max(nb, len(po) + nb // 3), np.column_stack([HOOD[0] - po[:, 0], po[:, 1]])[::-1], skirt=0, rim=0.0, dens=.8, part=frame(), fixed=True); bk.charts[0].update(aomin=.62); bk.transform(rot('z', -90), (57.2, 0, Z)); hd = geo.Mesh(); hd.add(f); hd.add(bk)
    rr = np.hypot(hd.V[:, 1], hd.V[:, 2] - HC[1] - Z); yc = hd.V[:, 2] - Z; k = 1 - (1 - ss(-.2, 6.0, hood_half(yc) - np.abs(hd.V[:, 1]))) * ss(27, 20, yc); k = np.maximum(k * (1 - np.where(hd.V[:, 0] < 59.2, .86 * ss(20.5, 29.0, rr), .80 * ss(19.5, 33.0, rr))), .10); hd.V[:, 0] = 59.2 + (hd.V[:, 0] - 59.2) * k; m.add(bend(hd))     # the leaves thin out to a worn edge at their tips, the wings of the hood where they leave the throat
    # heads
    if True:
        for k in range(7):
            if k == 6 and L0 or k == 6: continue
            a = FAN[k]; q = np.array([0, np.cos(a), np.sin(a)]); kk = (.80 if k in (0, 6) else (.86 if k in (1, 5) else (.90 if k in (2, 4) else 1.06))) * .97; fw = np.array([1.0, 0, 0]) * .86 + q * .42 - np.array([0, 0, .10]); fw /= np.linalg.norm(fw); u_ = q * .9 + np.array([0, 0, .30]); u_ -= fw * (u_ @ fw); u_ /= np.linalg.norm(u_); R_ = np.stack([fw, np.cross(u_, fw), u_], 1); h_ = naga_head(lod, kk); pos = np.array([0, HC[0] - 35, HC[1] + Z]) + q * (FR[k] + .8); y = pos[1] / 32; pos[0] = 63.6 + 4.6 * y * y + .055 * (pos[2] - 60) + (1.0 if k == 3 else 0); m.add(h_.transform(R_, pos))
        a = FAN[6]; q = np.array([0, np.cos(a), np.sin(a)]); pos = np.array([0, 0, HC[1] + Z]) + q * (FR[6] - 1.0); y = pos[1] / 32; pos[0] = 60.5 + 4.6 * y * y + (1.3 if lod > 1 else 0); ns_ = 9 if L0 else 5; r_ = np.random.RandomState(9); a_ = np.linspace(0, 2 * np.pi, ns_ + 1)[:-1]; ring = lambda rad, x: np.array([pos + np.array([x + r_.uniform(-.5, .5), 0, 0]) + rad * (np.cos(t_) * np.array([0, -q[2], q[1]]) + np.sin(t_) * q) for t_ in a_]); g_ = [ring(4.3, -.6), ring(3.3, 3.1), ring(1.5, 2.3)]; s_ = geo.surface(np.stack([np.tile(pos - [.9, 0, 0], (ns_ + 1, 1))] + [np.vstack([x, x[:1]]) for x in g_] + [np.tile(pos + [2.6, 0, 0], (ns_ + 1, 1))], 1), 'fr', frame()); q_ = s_.V[s_.F].mean(1) - pos - [1.0, 0, 0]; s_.F = s_.F if np.einsum('ij,ij->', s_.face_normals(), q_) > 0 else s_.F[:, ::-1]; m.add(named(s_.recompute_normals(50), 'nb.stump', dens=1.4, aomin=.8, moss=.3))
    return fin(m, lod, (-72.4, -32.0, 0.0), (75.3, 32.5, 103.1))


KIT.add('_patches', donor, 1); KIT.add('naga_balustrade', naga_balustrade, 4)


# ---------------------------------------------------------------- the fallen lintel
def crack(y, z):
    """the break through the lintel: a warped plane; both halves carry the same one"""
    return 2.6 * np.sin(z * .13 + .6) + .16 * y + 2.2 * fbm(np.asarray(y) * .09, np.asarray(z) * .09, 1.7, 3, seed=33)


def lintel_fallen(lod=0):
    """a Bayon-type lintel, 156 x 34 x 30 u, that fell from its door and broke right of the mask; both halves lie half sunk, the carving
    outward; dressed back with spalled arrises, weathered top; both halves carry the same break"""
    m = geo.Mesh(); w, h = LIN; Y0 = -12.6; nt = [(860, 440), (400, 210), (130, 75), (40, 26)][lod]; nb = [(4, 5), (3, 4), (2, 2), (1, 1)][lod]; zs = np.linspace(-17, 17, nb[1] + 1)
    for k, (L, c, e) in enumerate(((94.0, (-40, 0, 12), (6, -5, 8)), (62.0, (50, 9, 10), (-15, 8, -22)))):
        g = geo.Mesh(); R_ = euler(*e); zc = np.sort(np.append(zs, [-15.3, 15.3])) if lod == 0 else zs; cr = np.column_stack([crack(np.full(len(zc), Y0), zc), zc + 17])
        po = np.vstack([[[0, 0]], cr + [94, 0], [[0, 34]]]) if not k else np.vstack([[[156, 34]], cr[::-1] + [94, 0], [[156, 0]]]); f = tin('lintel', nt[k], po, box=(0, 0, 94, 34) if not k else (94, 0, 156, 34), zk=.80, dens=1.35, skirt=.03, part=frame(), own='ab'[k]); g.add(f.transform(None, (0, Y0, -17)))
        ny, nz = nb; nx = [(13, 9), (6, 4), (2, 2), (1, 1)][lod][k]; hx = L / 2; free = -1 if not k else 1; x0, x1 = -hx, hx
        SP = [(-31, 1, 5.5, 4.2), (-6, 1, 3.5, 2.6), (19, 1, 7.0, 4.8), (31, -1, 4.5, 3.5)] if not k else [(-13, 1, 6.0, 4.4), (9, 1, 3.5, 2.8), (21, -1, 4.5, 3.4)]                     # spalls off the long back arrises: x, top or bottom, half length, depth
        def bend_(P):                                                    # worn edges: everything near two outer faces draws in; the broken end follows the crack
            x, y, z = P[:, 0], P[:, 1], P[:, 2]; ex = np.clip(free * x / hx, 0, 1) ** 40; n = np.clip(1.0 + 1.6 * fbm(x * .06, y * .06, z * .06 + k * 9, 3, seed=44), .35, 2.6) * (1.3 if lod < 2 else .6); n_ = n
            for sx, sz, sl, sd in SP if lod < 2 else (): n = n + sd * np.clip(1.25 - np.abs(x - sx) / sl, 0, 1) * (z * sz > 0)
            ey, ez = np.clip((y - 4) / 11, 0, 1) ** np.minimum(6, 9.0 / n_), np.abs(z / 17) ** np.minimum(8, 17.0 / n_)      # never steeper than the net can follow without folding
            q = P.copy(); q[:, 1] -= n * ey * np.maximum(ez, ex); q[:, 2] -= np.sign(z) * n * .8 * ez * np.maximum(ey, ex * np.clip((y + 12) / 6, 0, 1)); q[:, 0] -= free * n * ex * np.maximum(ey, ez * np.clip((y + 12) / 6, 0, 1))
            q[:, 0] += crack(q[:, 1], z) * np.clip(1 - np.abs(x + free * hx) / 12, 0, 1); return q
        def grid(u, v, at, ang=50):                                        # u, v: knots along the two edges of the side; at(u, v) -> points
            U, V = np.meshgrid(u, v, indexing='ij'); q = geo.surface(np.stack(at(U, V), -1), 'x', frame()); q.V = bend_(q.V); return q.recompute_normals(ang)
        X = np.linspace(x0, x1, nx + 1) if lod > 1 else np.unique(np.concatenate([[x0, x1, x0 + 4, x1 - 4], np.linspace(x0, x1, nx + 1)[2:-2], *[[s[0] - s[2] * .7, s[0], s[0] + s[2] * .7] if lod == 0 else [s[0]] for s in SP]])); Y = np.linspace(Y0, 15, ny + 1); end = [x1, x0][k]
        Y = np.array([Y0, -4.0, 4.6, 11.0, 13.4, 15.0]) if lod == 0 else Y; Z = np.sort(np.append(zs, [-15.3, 15.3])) if lod == 0 else zs                   # a real bevel along the arrises; every side meets the break at the break's own points
        T_, B_ = STRIP['top'], STRIP['side']; st = lambda q, uv: (setattr(q, 'T', uv), q.charts[0].update(w=1., h=1., mat='~tv_kh_stone'), g.add(q))
        q = grid(X, Y, lambda a, b: (a, b, 0 * a + 17)); st(q, suv(q.V[:, 0] + 70 * k + 8, T_[0] + 8 + q.V[:, 1] - Y0)); q = grid(X[::-1], Z, lambda a, b: (a, 0 * a + 15, b)); st(q, suv(-q.V[:, 0] + 40 + 50 * k, B_[0] + .2 + (q.V[:, 2] + 17) / 34 * 29.6)); q = geo.Mesh(); w_ = [(x, Y[0]) for x in X] + [(X[-1], y) for y in Y[1:]] + [(x, Y[-1]) for x in X[::-1][1:]] + [(X[0], y) for y in Y[::-1][1:-1]]; q.V = bend_(np.column_stack([np.array(w_), np.full(len(w_), -17.0)])); q.F = cdt(q.V[:, :2])[:, ::-1]; q.N = np.tile([0, 0, -1.0], (len(w_), 1)); q.FC = np.zeros(len(q.F), np.int64); q.FP = q.FC.copy(); q.parts = [frame()]; q.charts = [{}]      # the lower bed meets all four sides at their own points
        st(q, suv(q.V[:, 0], T_[0] + 1 + q.V[:, 1] - Y0))
        q = grid(Y if not k else Y[::-1], Z, lambda a, b: (0 * a + end, a, b), 38)
        if lod < 2:                                                        # the break: stepped along the bedding inside, its rim untouched
            y, z = q.V[:, 1], q.V[:, 2]; yg, zg = [a.ravel() for a in np.meshgrid(Y if not k else Y[::-1], Z, indexing='ij')]; e_ = np.clip(np.minimum(np.minimum(yg - Y0, 15 - yg), 17 - np.abs(zg)) / 4, 0, 1); q.V[:, 0] += e_ * (2.2 * terraces(fbm(y * .10, z * .16, 3.1, 3, seed=45) + .4, 3.0, .05) - .9); q.recompute_normals(38)
        q.T = np.column_stack([(q.V[:, 1] - Y0) / 27.6, (q.V[:, 2] + 17) / 34]); q.charts[0].update(w=27.6, h=34, mat='fr'); g.add(named(q, 'lf.break%d' % k, dens=1.0)); q = grid(Y[::-1] if not k else Y, Z, lambda a, b: (0 * a - end, a, b)); st(q, suv((q.V[:, 1] + 90) * (1 if not k else -1), B_[0] + .2 + (q.V[:, 2] + 17) / 34 * 29.6))
        g.parts = [frame()]; g.FP[:] = 0; m.add(g.transform(R_, c))
    if lod < 4:                                                            # splinters (the largest in every LOD): broken all round, a face of old skin on some
        r = np.random.RandomState(147)
        for k in range(9):
            sx, sy, sz = r.uniform(5, 13), r.uniform(4, 10), r.uniform(3, 7); R_ = euler(r.uniform(0, 360), r.uniform(-20, 20), r.uniform(-20, 20)); at = (r.uniform(-8, 26), r.uniform(-31, -14) if k % 3 else r.uniform(14, 26), r.uniform(.6, 2.4))
            if lod == 0 or sx * sy > (40, 70, 78)[lod - 1]: m.add(splinter(sx, sy, sz, 700 + k, lod, R_, at))
    return fin(m, lod, (-89.2, -33.6, -14.7), (85.6, 35.2, 34.7))


KIT.add('lintel_fallen', lintel_fallen, 4)


# ---------------------------------------------------------------- parts of a Khmer door
CW, CH = 46.0, 120.0             # colonnette chart: girth, height
CRING = (.2, .4, .6, .8)


def col_h(u, v):
    """carving of a door colonnette: pearls on the big rings, a petal collar over and under each, small rings between, fillets on the corners"""
    u, v = np.asarray(u, float), np.asarray(v, float); z = v * CH; h = .16 * np.clip(1 - np.abs((u * 8 + .5) % 1 - .5) / .10, 0, 1); n = 24
    for c in (*CRING, .055, .945):
        d = z - c * CH; p = np.hypot(((u * n) % 1 - .5) / .44, d / .95); h = np.where(np.abs(d) < 1.6, .75 * np.clip(1 - p * p, 0, 1) ** .5, h); a = np.abs(d); e = np.hypot(((u * 16) % 1 - .5) / .5, (a - 1.6) / 4.6); q = (a >= 1.6) & (a < 6.2); h = np.where(q, np.where(e < 1, .28 + .34 * np.clip(1 - np.abs(e - .8) / .2, 0, 1) ** .6 + .22 * np.clip(1 - np.abs((u * 16) % 1 - .5) / .08, 0, 1) * (e < .7), 0), h)
    for c in (.3, .5, .7, .125, .875): d = np.abs(z - c * CH); h = np.maximum(h, .55 * np.clip(1 - (d / .8) ** 2, 0, 1) ** .5); h = np.maximum(h, .35 * np.clip(1 - ((d - 1.7) / .55) ** 2, 0, 1) ** .5)
    a = u * 2 * np.pi; f = fbm(v * 4, np.cos(a) * .8, np.sin(a) * .8, 4, seed=71); sp = ss(.26, .29, f); return h * (1 - .85 * sp) + .10 * sp


K.HF['col'] = col_h


def colonnette(h, r, lod, tone=.5, foot=1.24, n=None):
    """octagonal door shaft with ring mouldings; foot = how far its base and head stand out"""
    Z, F = [0, .042, .062], [foot, foot, 1.0]
    if lod < 2:
        for c in CRING: Z += [c - .024, c - .012, c + .012, c + .024] if not lod else [c - .02, c, c + .02]; F += [1.0, 1.17, 1.17, 1.0] if not lod else [1.0, 1.17, 1.0]
    Z += [.938, .958, 1.0]; F += [1.0, foot, foot]; n = n or [8, 8, 6, 4][lod]
    if lod == 2 and n == 5: Z, F = [0, .06, .94, 1.0], [foot, 1.05, 1.05, foot]                   # upright beside a door its rings are only shading
    elif lod == 2: Z, F = [0, .06] + [q for c in CRING for q in (c - .035, c, c + .035)] + [.94, 1.0], [foot, 1.0] + [1.0, 1.14, 1.0] * 4 + [1.0, foot]
    if lod > 2: Z, F = [0, 1.0], [1.05, 1.05]
    a = np.linspace(0, 2 * np.pi, n + 1) + np.pi / 8; P = np.stack([np.stack([r * f * np.cos(a), r * f * np.sin(a), 0 * a + z * h], 1) for z, f in zip(Z, F)], 1); m = geo.surface(P, 'kh', frame(tone=tone)); m.F = m.F if np.einsum('ij,ij->', m.face_normals()[:, :2], m.V[m.F[:, 0], :2]) > 0 else m.F[:, ::-1]
    m.recompute_normals(42); m.T = np.column_stack([np.repeat(np.linspace(0, 1, n + 1), len(Z)), np.tile(Z, n + 1)]); m.charts[0].update(w=CW, h=CH); return named(m, 'col', hf='col', rh=.34)


def face(x0, x1, z0, z1, y, band=None, off=0.0, upright_=False, nrm=(0, -1.0, 0)):
    """flat rectangle facing -y: wall stone, or a trim band across it (upright_: the band runs up)"""
    P = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
    if band is None: return quads([P], [nrm], [[wuv(x, z, (off, 0)) for x, _, z in P]], '~tv_kh_wall')
    b0, b1 = BANDS[band]
    if upright_: k = (b1 - b0) / (x1 - x0); uv = [tuv(off + z * k, b1 - (x - x0) / (x1 - x0) * (b1 - b0)) for x, _, z in P]
    else: k = (b1 - b0) / (z1 - z0) if band not in ('plain', 'fillet') else 1.0; uv = [tuv(off + x * k, b0 + (z - z0) / (z1 - z0) * (b1 - b0)) for x, _, z in P]
    return quads([P], [nrm], [uv], '~tv_kh_trim')


def box_faces(x0, y0, z0, x1, y1, z1, faces, band='plain', off=0.0):
    """plain sides of a stone block, trim material; faces out of '-x +x -y +y -z +z'"""
    m = geo.Mesh(); C = {'-y': ([(x0, y0), (x1, y0)], (0, -1, 0)), '+x': ([(x1, y0), (x1, y1)], (1, 0, 0)), '+y': ([(x1, y1), (x0, y1)], (0, 1, 0)), '-x': ([(x0, y1), (x0, y0)], (-1, 0, 0))}; b0, b1 = BANDS[band]; b0 = max(b0, b1 - (z1 - z0))
    for f in faces.split():
        if f in C and z1 - z0 > 24: (a, b), n = C[f]; w0, w1 = BANDS['plain']; w1 = min(w1, w0 + np.hypot(b[0] - a[0], b[1] - a[1])); m.add(quads([[(*a, z0), (*b, z0), (*b, z1), (*a, z1)]], [n], [[tuv(off + z0, w1), tuv(off + z0, w0), tuv(off + z1, w0), tuv(off + z1, w1)]], '~tv_kh_trim'))      # a tall side: the stone's bed runs up
        elif f in C: (a, b), n = C[f]; L = np.hypot(b[0] - a[0], b[1] - a[1]); m.add(quads([[(*a, z0), (*b, z0), (*b, z1), (*a, z1)]], [n], [[tuv(off, b0), tuv(off + L, b0), tuv(off + L, b1), tuv(off, b1)]], '~tv_kh_trim'))
        else: m.add(flatpoly(rect(x0, y0, x1, y1), z1 if f == '+z' else z0, 1 if f == '+z' else -1, (off * 3, off)))
    return m


def relief_n(lod, a, b=None, c=None, d=None): return (a, b or max(12, a // 3), c or max(10, a // 9), d or 8)[lod]


def ped_slab(name, W, Hh, thick, n, lod, tol, zk=.9, dens=1.0, z0=.35, back=True):
    """a free-standing fronton: carved front, stone edge, plain dressed back"""
    c = relief(name); po = simplify(outline(c, z0, 1.6, 900), [tol, tol * 2.2, tol * 5, tol * 9][lod]); m = tin(name, n, po, W=W, Hh=Hh, zk=zk, dens=dens, skirt=thick); x = (po[:, 0] - c.w / 2) * W / c.w
    if back: m.add(upright(flatpoly(np.column_stack([-x, po[:, 1] * Hh / c.h]), 0.0)).transform(rot('z', 180)).transform(None, (0, thick, 0)))
    return m


def portal(w, h, lh, ph, lod, door=True, seed=0, nl=330, np_=380, lean=0.0, py=-12.0, nd=52, cy=-7.2, foot=1.24, ped=0.0, fill=None, jd=0.0):
    """the dressed door in front of a wall face at y = 0, looking to -y: jamb stones, two colonnettes, pilasters with a climbing rinceau, the
    lintel, the fronton over it; door False: a false door of two stone leaves. cy: axis of the colonnettes, ped: height of a square block under
    each of them (down past the plinth); fill = (y, z): courses of stone tie the fronton to the wall behind it at y, from height z up;
    jd: how far the jamb's cheek runs in behind the wall face, up to the wall's own worn corner"""
    m = geo.Mesh(); r = np.random.RandomState(seed); hw = w / 2
    for s in (-1, 1):
        m.add(colonnette(h, 6.5, max(lod, int(not door)) if lod < 2 else lod, tone=r.uniform(.35, .65), foot=foot, n=(None, 6, 5, None)[lod]).transform(rot('z', 0 if s < 0 else 180), (s * (hw + 9), cy, 0)))
        if ped: cx = s * (hw + 9.3); q = [(cx - 8.6, 0), (cx - 8.6, cy - 8.7), (cx + 8.6, cy - 8.7), (cx + 8.6, 0)]; m.add(mould(q, [(.7, -ped - 1), (.7, -4.6), (0, -3.4), (0, -.4), (-.5, .25)] if lod < 2 else [(.7, -ped - 1), (0, .25)], ['plain', 'fillet', 'fillet', 'fillet'] if lod < 2 else ['plain'], closed=False, caps=False, u0=31 * s + seed, over=1.2 * (lod > 1))); m.add(flatpoly(rect(cx - 8.2, cy - 8.3, cx + 8.2, 0), .22 if lod < 2 else .05))
        x0, x1 = sorted((s * (hw + 18), s * (hw + 30))); j0, j1 = sorted((s * hw, s * (hw + 18))); of = float(r.uniform(0, 128))
        m.add(face(x0, x1, 0, h, -10, 'scroll', of, True)); m.add(box_faces(x0, -10, 0, x1, 0, h, '-x +x', off=of))
        if lod < 3:
            q = [(x0, 0), (x0, -10), (x1, -10), (x1, 0)]; m.add(mould(q, [(1.8, 0), (1.8, 4.5), (.7, 5.6), (1.4, 9.4), (0, 11)] if lod == 0 else [(1.8, 0), (1.8, 5), (0, 10)], ['plain', 'fillet', 'petal', 'fillet'] if lod == 0 else ['plain', 'petal'], closed=False, caps=False, u0=of)); m.add(mould(q, [(0, h - 12), (1.6, h - 7), (1.6, h - 4.5), (2.0, h - 4), (2.0, h)] if lod == 0 else [(0, h - 11), (2, h - 4), (2, h)], ['petal', 'pearl', 'fillet', 'fillet'] if lod == 0 else ['petal', 'pearl'], closed=False, caps=False, u0=of))
        a, b = (j0, j0 + 4) if s > 0 else (j1 - 4, j1); m.add(face(a, b, 0, h, -2.2, 'pearl', of, True)); m.add(face(*((b, j1) if s > 0 else (j0, a)), 0, h, -1.2, off=of)); m.add(box_faces(j0, -2.2, 0, j1, jd, h, '-x' if s > 0 else '+x', off=of))
        if lod == 0: m.add(box_faces(a, -2.2, 0, b, -1.2, h, '+x' if s > 0 else '-x', off=of))
    W = w + 68; Y = -12.4; m.add(tin('lintel', relief_n(lod, nl), W=W, Hh=lh, zk=.72, skirt=.03, dens=1.0).transform(rot('y', 0 * r.uniform()), (0, Y, h))); m.add(box_faces(-W / 2 + .05, Y + .02, h, W / 2 - .05, 0, h + lh - .3, '-x +x -z', off=20.0))
    m.add(ped_slab('ped', w + 60 + 18, ph, 7.5, relief_n(lod, np_), lod, .55, zk=.85, dens=.82).transform(rot('x', lean), (0, py, h + lh - .2))); m.add(box_faces(-W / 2 + 4, py - .4, h + lh - 1.4, W / 2 - 4, 0, h + lh + .6, '-y -x +x -z +z', off=33.0))      # its bed: a ledge stone on the lintel
    if fill and lod < 3:                                                    # the fronton is bonded: courses step back from it into the wall
        ol = outline(relief('ped'), .35, 1.6, 900); hx, hy = np.abs(ol[:, 0] - PED[0] / 2) * (w + 78) / PED[0], ol[:, 1] * ph / PED[1]; ay = hy.max(); z0 = max(fill[1] - h - lh, 0); hs = (13.5, 12.0, 14.0, 12.5, 13.0); j = 0; yb = py + 7.3
        while z0 < ay * .84:
            z1 = min(z0 + hs[j % 5], ay - 3); q = hx[hy >= z1].max() - 3.6 + (.6, -.9, .3)[j % 3]; m.add(walls(rect(-q, yb, q, fill[0]), h + lh + z0, h + lh + z1, max(lod, 1), 23.0 * j + seed, sides=(1, 3))); m.add(flatpoly(rect(-q, yb, q, fill[0]), h + lh + z1, 1, (9 * j, 31 + 7 * j))); z0 = z1; j += 1
    if not door:
        for s in (-1, 1): m.add(tin('leaf', relief_n(lod, nd), W=hw, Hh=h - .4, zk=.9, skirt=.8).transform(np.diag([1.0 if s < 0 else -1.0, 1, 1]), (s * hw / 2, -.8, 0)))
    return m


def devata_panel(kind, n, lod, k=1.0, loss=()):
    """loss = (x, y, radius) in carving units: what this one has lost of its relief, broken away to a slanting scar; never the face"""
    if lod == 3: w, h = DEV[0] * k, DEV[1] * k; g = quads([[(-w / 2, -.6, 0), (w / 2, -.6, 0), (w / 2, -.6, h), (-w / 2, -.6, h)]], [(0, -1.0, 0)], [[(0, 0), (1, 0), (1, 1), (0, 1)]], 'kh'); g.V[:, 1] = -.2; g.charts[0].update(w=DEV[0], h=DEV[1]); return named(g, 'kh.dev' + 'AB'[kind], hf='kh.dev' + 'AB'[kind], dens=1.3)      # its picture
    m = tin('dev' + 'AB'[kind], relief_n(lod, n), W=DEV[0] * k, Hh=DEV[1] * k, zk=k, skirt=1.8, dens=1.3)
    for x, y, r in loss: d = np.hypot(m.V[:, 0] / k + DEV[0] / 2 - x, (m.V[:, 2] / k - y) * .8) / r; top = -(.55 + .10 * (m.V[:, 0] / k + DEV[0] / 2 - x)) - 6.0 * ss(.75, 1.15, d); q = (d < 1.15) & (m.V[:, 1] < 0); m.V[q, 1] = np.maximum(m.V[q, 1], top[q])
    return m


def smuv(s, y):
    """plain worn stone on the trim sheet's lowest band; heights beyond the band fold back, the grain has no direction"""
    y0, y1 = BANDS['smooth']; q = np.abs((np.asarray(y, float) / (y1 - y0) + 1) % 2 - 1); return tuv(s, y0 + q * (y1 - y0))


def _around(rows, uvf, ang=50, key='~tv_kh_trim', up=False):
    """skin over closed rings of points (each (n + 1, 3), first = last), outside away from the axis (up: facing up); uvf(ring index, u 0..1) -> T"""
    P = np.stack(rows, 1); n = P.shape[0]; g = geo.surface(P, key, frame()); c = P[:-1].mean((0, 1)); out = g.V[g.F].mean(1)[:, :2] - c[:2]; w = np.einsum('ij,ij->', g.face_normals()[:, :2], out) if not up else g.face_normals()[:, 2].sum(); g.F = g.F if w > 0 else g.F[:, ::-1]; u = np.linspace(0, 1, n); g.T = np.stack([uvf(j, u) for j in range(len(rows))], 1).reshape(-1, 2); return g.recompute_normals(ang)


def lotus_crown(r, h, n, lod, tiers=3, tip=True, seed=0):
    """lotus finial: rings of petals whose points stand off the stone, a bud on top. n petals a ring; two sides a petal: point, gap. The far
    LODs keep every ring as a bulge and the bud with its neck, so the outline does not change"""
    m = geo.Mesh(); b0, b1 = BANDS['petal']; z = 0.0; foot = None; pr = {1: [(1.0, .62)], 2: [(1.0, .42), (.66, .28)], 3: [(1.0, .30), (.76, .24), (.50, .20)]}[tiers]; r_ = np.random.RandomState(seed); far = lod > 1; k = 2 if lod == 0 else 1; ns = (n * k if not far else ({2: 5, 3: 4}[lod] if r < 20 else {2: 10, 3: 7}[lod])); a = np.linspace(0, 2 * np.pi, ns + 1); L = n * 6.4
    for i, (f, hh) in enumerate(pr):
        R0, H_ = r * f, h * hh; A = a + (np.pi / n * i if not far else 0); pt = np.array([1.0, 0.0] * n + [1.0])[:ns + 1] if k == 2 else np.full(ns + 1, .6); wr = 1 - .22 * r_.rand(ns + 1) * (lod == 0); wr[-1] = wr[0]; ring = lambda q, y: np.column_stack([q * np.cos(A), q * np.sin(A), y + 0 * A]); r2 = r * (pr[i + 1][0] * .80 if i + 1 < len(pr) else f * .58)
        foot = ring(R0 * (.87 if far else .86), z)[:-1] if foot is None else foot; zf = z - (h * pr[i - 1][1] * .17 if i else 0)      # an upper ring sits down into the one below
        if far: rows = [ring(R0 * .87, zf), ring(R0 * 1.03, z + H_ * .66), ring(r2, z + H_ * 1.0)]; m.add(_around(rows, lambda j, u: tuv(u * L + 12.8 * i, b0 + (.04, .62, .95)[j] * (b1 - b0)))); z += H_ * .94; continue
        lipz = z + H_ * (.84 + .34 * pt * wr); lipr = R0 * (.88 + .10 * pt * wr); m.add(_around([ring(R0 * .86, zf), ring(R0 * (1.0 + .02 * pt), z + H_ * .40), ring(lipr, lipz)], lambda j, u: tuv(u * L + 12.8 * i, b0 + (.02, .45, .93)[j] * (b1 - b0))))
        d = float(np.mean(np.hypot(lipr - r2, lipz - z - H_ * .84))); m.add(_around([ring(lipr, lipz), ring(r2, z + H_ * .84)], lambda j, u: smuv(u * 2 * np.pi * r2 + 9 * i, 8.8 - j * d), 60, up=True)); z += H_ * .96                # the hollow behind the petals: plain stone at its own size
    if tip: m.add(_bud(r * pr[-1][0] * .70, h - z, z, [8, 6, 5, 4][lod] if r < 20 else [16, 9, 7, 5][lod], lod))
    f = flatpoly(foot[:, :2], 0.0, -1); f.T = smuv(f.V[:, 0], f.V[:, 1]); f.charts[0]['mat'] = '~tv_kh_trim'; m.add(f)      # its foot: it leans, and stands out over what carries it
    m.parts = [frame()]; m.FP[:] = 0; return m


def _bud(r, h, z, n, lod):
    pr = {0: [(1, 0), (1.03, .13), (.90, .30), (.56, .42), (.54, .48), (.66, .56), (.55, .72), (.27, .87), (.04, 1)], 1: [(1, 0), (1.0, .22), (.55, .42), (.62, .56), (.32, .82), (.04, 1)], 2: [(1, 0), (.95, .28), (.56, .50), (.04, 1)], 3: [(1, 0), (.62, .50), (.04, 1)]}[lod]; P = np.array([(a * r, z + b * h) for a, b in pr]); L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))]); a = np.linspace(0, 2 * np.pi, n + 1)
    return _around([np.column_stack([q * np.cos(a), q * np.sin(a), y + 0 * a]) for q, y in P], lambda j, u: smuv(u * 2 * np.pi * r * .8, .4 + L[j]), 70)


# ---------------------------------------------------------------- the strangler fig of the tower
FIG_W, FIG_C = 100.0, 50.0       # width of the unrolled root sheet; where the tower's corner runs down it
_FIG = {}


def fig_path():
    """the way a root takes down the corner of the tower: (outward from the pier's face, z, how far behind it the stone lies). Roots hug the
    stone but bridge its small hollows. -> dense arrays by path length s, from the ledge down to the ground"""
    if 'path' not in _FIG:
        q = np.array([(-23, 187.4, 2), (-8, 187.2, 2), (3.5, 187.0, 2), (8.6, 186.3, 2), (10.6, 184.4, 2), (10.7, 181.2, 3), (8.6, 175.5, 7.5), (6.4, 169, 6.5), (4.8, 163, 2.5), (3.8, 156, 2.5), (2.2, 149, 3.4), (2.1, 141, 3.3), (2.05, 128, 3.2), (2.05, 50, 3.2), (2.1, 40, 3.0), (2.9, 33, 3.6), (3.8, 27.5, 4), (6.2, 22.6, 3.2), (9.0, 18.8, 5), (12.6, 14.8, 5.5), (16.6, 11.5, 3.8), (19.6, 7.6, 3.8), (22, 2.6, 5), (25.5, -1.6, 5), (31, -5.4, 5)], float)
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]); S = np.arange(0, s[-1], .25); f = lambda y: ndimage.gaussian_filter1d(np.interp(S, s, y), 6.0, mode='nearest'); _FIG['path'] = (S, f(q[:, 0]), f(q[:, 1]), f(q[:, 2]))
        p = np.array([(3.8, 27.5), (4.6, 23), (6.4, 20.7), (8.4, 17.6), (10.0, 13.0), (12.6, 11.0), (15.2, 10.3), (15.6, 9)], float); s2 = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))]); D, Z = _FIG['path'][1:3]; i0, i1 = np.argmax(Z < 27.5), np.argmax(Z < 11.0); t = np.clip((S - S[i0]) / (S[i1] - S[i0]), 0, 1) * s2[-1]; m = S > S[i0]; g = lambda y, o: ndimage.gaussian_filter1d(np.where(m, np.interp(t, s2, y), o), 4.0, mode='nearest'); _FIG['y'] = (g(p[:, 0], D), g(p[:, 1], Z))      # on the +y side the roots end behind the edge of the lower plinth
    return _FIG['path']


def fig_s(z):
    """path length at height z of the wall part"""
    S, _, Z, _ = fig_path(); i = np.argmax(Z < z); return float(S[i])


def fig_base(x, s):
    """unrolled sheet -> the tower's corner (-107, 107): x < FIG_C lies on the -x side, beyond it on the +y side. The sheet is a fan about a point
    30 u inside, so the roots draw together on the ledge and spread at the foot; beside the pier it steps back into the recess"""
    S, D, Z, _ = fig_path(); x, s = np.asarray(x, float), np.asarray(s, float); l = np.abs(x - FIG_C); w = ss(3, 13, x - FIG_C); D2, Z2 = _FIG['y']; z = np.interp(s, S, Z) * (1 - w) + np.interp(s, S, Z2) * w; d = np.interp(s, S, D) * (1 - w) + np.interp(s, S, D2) * w - 7.0 * ss(26.5, 33.0, l) * ss(17, 27, z) * ss(171, 160, z); a = np.clip(1 - l / 30.0, 0, 1); k = 1 / (1 + a ** 12) ** (1 / 12.0); r = (30.0 + d) * k; far = np.maximum(l - 30.0, 0)
    e = -r, r * a - far; m = x < FIG_C; X = np.where(m, -77 + e[0], -77 - e[1]); Y = np.where(m, 77 + e[1], 77 - e[0]); return np.stack([X, np.minimum(Y, 123.0), z], -1)


def fig_carve(ppu=6.0):
    """the roots drawn on the unrolled sheet: three that carry, each on its own way; they fork, meet and fuse, thin out and swell again, and split
    into toes over the plinth. The niches of the two devatas stay clear"""
    S = fig_path()[0]; h = float(S[-1]); c = Carve(FIG_W, h, ppu, layer=True); r = np.random.RandomState(12); P = lambda q: [(FIG_C + u, h - (fig_s(-t) if t < 0 else t)) for u, t in q]      # t > 0: path length from the ledge's inner edge, t < 0: height -t on the wall
    c.spines, c.roots = [], []
    def root(q, rr, k=2.2, lie=.18, n=0, spine=0, far=1):
        p = np.asarray(P(q)); n = n or 7 * len(p); p = np.stack([ndimage.gaussian_filter1d(q_, 2.6, mode='nearest') for q_ in spline(p, n).T], 1); R = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(rr)), rr); w = ndimage.gaussian_filter1d(r.normal(0, 1, n), 2.6); R = R * (1 + .24 * w); p[1:-1, 0] += .8 * ndimage.gaussian_filter1d(r.normal(0, 1, n), 2.4)[1:-1] * np.minimum(R[1:-1], 2.5); c.limb(np.column_stack([p, lie * R]), R, k=k, flat=.86); c.spines += [p] if spine else []; c.roots += [(p, R)] if far else []
    # A: down the very corner, foot like a buttress
    root([(-3, 6), (-7, 22), (-4, 34), (-1.5, -166), (1.6, -147), (-1.2, -124), (1.4, -98), (-1.0, -73), (-1.6, -50), (-3.5, -33), (-6.5, -21), (-11, -10.3), (-16, h - 19), (-19, h - 3)], [7.0, 6.2, 4.9, 4.7, 4.6, 4.2, 4.0, 4.2, 4.9, 5.8, 5.9, 4.7, 3.7, 2.4], 2.6, spine=1)
    # B: off the ledge, into the recess beside the pier of the -x side
    root([(-9, 7), (-17, 20), (-22, 33), (-26, -163), (-31, -141), (-35, -116), (-32, -92), (-36, -66), (-33, -45), (-36, -29), (-38, -20), (-41, -10.3), (-43, h - 18), (-46, h - 3)], [5.0, 4.3, 3.7, 3.7, 3.6, 3.3, 3.5, 3.1, 3.6, 4.1, 4.0, 3.1, 2.5, 1.6], spine=1)
    # C: round the corner, thinner, on the +y side
    root([(4, 7), (11, 21), (18, 33), (25, -160), (31, -136), (34, -108), (31, -80), (35, -55), (32, -35), (35, -22), (38, -14), (41, -11.2)], [4.4, 3.7, 3.0, 2.9, 2.7, 2.5, 2.8, 2.5, 3.1, 3.6, 2.8, .9], spine=1)
    # later comers along the ledge
    root([(-20, 12), (-31, 20), (-37, 32), (-42, -158), (-40, -130), (-43, -104), (-40, -78), (-35.5, -57)], [2.6, 2.6, 2.2, 2.2, 2.0, 1.7, 1.5, 1.0], 1.8)
    root([(12, 11), (24, 20), (31, 32), (41, -155), (38, -128), (42, -100), (40, -72), (36, -48)], [2.4, 2.2, 1.9, 1.9, 1.7, 1.5, 1.2, .8], 1.8)
    # crossings: over and under the niches, and small ones that wander
    root([(.5, -152), (-8, -138), (-19, -130), (-29, -117), (-34, -104)], [2.6, 2.5, 2.1, 1.9, 1.5], 1.8); root([(.8, -140), (10, -127), (21, -125), (32, -112)], [2.2, 2.0, 1.7, 1.3], 1.8)
    root([(-34, -60), (-25, -43), (-15, -37), (-4, -29)], [2.2, 2.2, 2.4, 2.8], 1.8); root([(33, -52), (22, -39), (12, -35), (0, -27)], [1.8, 1.8, 2.0, 2.4], 1.8)
    root([(-11, 18), (-15, 33), (-14, -167), (-9, -152), (-3, -139)], [1.0, 1.9, 1.8, 1.7, 2.0], 1.6); root([(-26, 19), (-29, 32), (-24, -168), (-20, -150), (-26, -132), (-32, -121)], [.9, 1.7, 1.5, 1.2, 1.1, .8], 1.4); root([(4, 19), (8, 33), (6, -166), (9, -149), (4, -131), (2.5, -112)], [1.2, 2.1, 1.9, 1.5, 1.4, .8], 1.6)
    root([(-2, -118), (-5.4, -96), (-3.6, -74), (-6.5, -52), (-13, -36)], [.9, 1.15, .95, 1.1, 1.3], 1.2); root([(2, -105), (5.2, -83), (3.6, -62), (7, -44), (14, -33)], [.8, .95, .85, 1.0, 1.1], 1.2); root([(-36, -98), (-42, -84), (-44, -60), (-41, -40), (-45, -24), (-46, -9)], [1.0, 1.3, 1.2, 1.4, 1.8, 1.9], 1.4)
    # toes over the plinth and into the earth
    e = h - 3                                                               # (on the +y side they go to ground in the joint behind the lower plinth's edge: nothing may stand out beyond y 124)
    for q, rr in (([(-4, -36), (-11, -24), (-19, -13), (-26, e - 17), (-30, e)], [3.8, 4.2, 3.7, 2.8, 1.7]), ([(-3, -32), (-1, -22), (4, -14.5), (9, -11.4)], [4.4, 4.8, 3.6, 1.0]), ([(-36, -33), (-35.5, -22), (-36, -11), (-37, e - 15), (-37, e)], [3.0, 3.4, 3.2, 2.6, 1.5]), ([(34, -34), (32, -23), (29, -14.5), (27, -11.2)], [2.4, 2.8, 2.2, .8]), ([(0, -34), (6, -24), (13, -15), (18, -11.2)], [2.2, 2.7, 2.2, .8])): root(q, rr, 2.4, far=not (-1 <= q[-1][0] <= 20))
    # the mat on the ledge
    for q, rr in (([(-2, 9), (-13, 12), (-27, 14), (-38, 21)], [4.4, 3.4, 2.6, 1.8]), ([(1, 9), (12, 13), (26, 15), (36, 22)], [4.0, 3.2, 2.4, 1.6]), ([(-26, 16), (-14, 24), (0, 27), (16, 25)], [1.6, 2.4, 2.6, 1.8]), ([(-3, 1), (-3, 12), (-2, 24)], [9.5, 8.0, 5.0])): root(q, rr, 2.6)
    c.H = np.maximum(c.H, -3.0); n = fbm(c.x * .22, c.y * .10, 1.3, 4, seed=281); c.H = np.where(c.H > -1, c.H + .30 * n + .10 * fbm(c.x * .3, c.y * 1.5, 2.0, 3, seed=282), c.H); return c


_register('fig', fig_carve)


def loops_of(M):
    """closed outlines of a boolean image as pixel-corner polygons, inside on the left"""
    A = np.pad(M, 1); nx = {}
    for (dy, dx), (p, q) in {(0, 1): ((1, 1), (0, 1)), (0, -1): ((0, 0), (1, 0)), (1, 0): ((1, 0), (1, 1)), (-1, 0): ((0, 1), (0, 0))}.items():
        for y, x in np.argwhere(A & ~np.roll(A, (-dy, -dx), (0, 1))): nx.setdefault((y + p[0], x + p[1]), []).append((y + q[0], x + q[1]))
    out = []
    while nx:
        a = next(iter(nx)); L = [a]; b = a
        while True:
            c = nx[b]; e = c.pop()
            if not c: del nx[b]
            if e == a: break
            L.append(e); b = e
        out.append(np.array(L, float) - 1)
    return out


def simplify_n(X, tol):
    """Douglas-Peucker in any dimension: indices kept"""
    out = []; st = [(0, len(X) - 1)]; keep = {0, len(X) - 1}
    while st:
        i, j = st.pop()
        if j - i < 2: continue
        a, d = X[i], X[j] - X[i]; l = max(float(d @ d), 1e-12); Q = X[i + 1:j] - a; t = np.clip(Q @ d / l, 0, 1); e = np.linalg.norm(Q - t[:, None] * d, axis=1); k = int(np.argmax(e))
        if e[k] > tol: k += i + 1; keep.add(k); st += [(i, k), (k, j)]
    return sorted(keep)


def tin_free(name, n, tol, wrap, thr=0.0, small=6.0, smooth=.30, spine=20.0):
    """a carving cut out along its own outline (holes and all) as a triangle net: -> (points in carving units, heights, faces, border edges).
    wrap(points, heights) -> where they come to lie in space: the net is judged there, so it also follows the bends of what it is laid on. The carving's spines
    (lines of the main crowns) get a point every `spine` u in every LOD"""
    c = relief(name); H_ = ndimage.gaussian_filter(c.H, smooth * c.p); st = max(1, int(c.p / 3)); G = H_[::st, ::st]; Pt = lambda yx: np.column_stack([yx[:, 1] * st / c.p, c.h - yx[:, 0] * st / c.p]); M = G > thr; f = lambda p: ndimage.map_coordinates(H_, [np.clip((c.h - p[:, 1]) * c.p - .5, 0, H_.shape[0] - 1), np.clip(p[:, 0] * c.p - .5, 0, H_.shape[1] - 1)], order=1); LP = []
    for L in loops_of(M):
        q = Pt(L)
        if abs(geo.poly_area(q)) < small: continue
        q = np.stack([ndimage.gaussian_filter1d(q[:, k], 1.6, mode='wrap') for k in (0, 1)], 1); j = len(q) // 2; W3 = wrap(q, np.full(len(q), thr)); W3 = np.vstack([W3, W3[:1]]); q = q[simplify_n(W3[:j + 1], tol)[:-1] + [j + k_ for k_ in simplify_n(W3[j:], tol)[:-1]]]
        if len(q) > 2: LP.append(q)
    ins = lambda q: np.logical_xor.reduce([_inpoly(L, q) for L in LP]); gy, gx = np.mgrid[0:G.shape[0], 0:G.shape[1]]; Q = np.column_stack([(gx.ravel() + .5) * st / c.p, c.h - (gy.ravel() + .5) * st / c.p]); Q = Q[ins(Q)]; z = f(Q); W0 = wrap(Q, np.maximum(z, thr))
    for _ in range(6):                                                     # the outline must be made of edges of the net
        B = np.vstack(LP); D = Delaunay(B); E = {tuple(sorted((a, b))) for t in D.simplices for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))}; k = 0; N = []; miss = 0
        for L in LP:
            o = []
            for i in range(len(L)):
                o.append(L[i]); j = (i + 1) % len(L)
                if tuple(sorted((k + i, k + j))) not in E: o.append((L[i] + L[j]) / 2); miss += 1
            k += len(L); N.append(np.array(o))
        LP = N
        if not miss: break
    B = np.vstack(LP); sp = []
    for q in getattr(c, 'spines', ()): l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); t = np.arange(spine * .4, l[-1], spine); sp.append(np.column_stack([np.interp(t, l, q[:, k]) for k in (0, 1)]))
    sp = np.vstack([*sp, np.zeros((0, 2))]); sp = sp[ins(sp)] if len(sp) else sp; P = np.vstack([B, sp]); hz = lambda P: np.concatenate([np.maximum(f(P[:len(B)]), thr), f(P[len(B):])])
    far = np.min([np.min(np.hypot(Q[:, None, 0] - B[i:i + 200, 0], Q[:, None, 1] - B[i:i + 200, 1]), 1) for i in range(0, len(B), 200)], 0) > .8
    while len(P) < n:
        D = Delaunay(P); s = D.find_simplex(Q); T = D.transform[s]; b = np.einsum('ijk,ik->ij', T[:, :2], Q - T[:, 2]); b = np.column_stack([b, 1 - b.sum(1)]); e = np.where((s >= 0) & far, np.linalg.norm((wrap(P, hz(P))[D.simplices[s]] * b[..., None]).sum(1) - W0, axis=1), 0); add = max(6, min(int(len(P) * .4), n - len(P))); o = np.argsort(-e)[:add * 12]; _, first = np.unique(s[o], return_index=True); o = o[np.sort(first)][:add]; o = o[e[o] > .05]
        if not len(o): break
        P = np.vstack([P, Q[o]])
    F = Delaunay(P).simplices; F = F[ins(P[F].mean(1))]; a = P[F]; ar = (a[:, 1, 0] - a[:, 0, 0]) * (a[:, 2, 1] - a[:, 0, 1]) - (a[:, 1, 1] - a[:, 0, 1]) * (a[:, 2, 0] - a[:, 0, 0]); F = np.where((ar > 0)[:, None], F, F[:, [0, 2, 1]])[np.abs(ar) > 1e-4]
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); key = np.sort(E, 1); _, i, k = np.unique(key, axis=0, return_index=True, return_counts=True); return P, hz(P), F.astype(np.int64), E[i[k == 1]]


def fig_far(c, wrap, lod):
    """far LODs: every root that still counts as a ribbon of its own, from the stone over its crown and back, stations only where it bends"""
    H_ = ndimage.gaussian_filter(c.H, .5 * c.p); f = lambda p: ndimage.map_coordinates(H_, [np.clip((c.h - p[:, 1]) * c.p - .5, 0, H_.shape[0] - 1), np.clip(p[:, 0] * c.p - .5, 0, H_.shape[1] - 1)], order=1); PP, ZZ, FF, v0 = [], [], [], 0
    for p, R in c.roots:
        if np.sort(R)[-len(R) // 3:].mean() < (1.8, 2.5)[lod - 2]: continue
        i = simplify_n(wrap(p[:, :2], f(p[:, :2])), (1.7, 3.0)[lod - 2]); q, r = p[i, :2], R[i] * 1.03; d = np.gradient(p[:, :2], axis=0)[i]; d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9; n = np.column_stack([-d[:, 1], d[:, 0]]); off = ((-1.05, -.55, .55, 1.05), (-1.08, 0, 1.08))[lod - 2]; k = len(off)
        for o in off: x = q + n * (r * o)[:, None]; PP.append(x); ZZ.append(np.full(len(x), -10.0) if abs(o) > 1 else np.maximum(f(x), .55 * r))
        g = np.arange(len(i) - 1); FF += [np.column_stack(t) for j in range(k - 1) for t in ((v0 + j * len(i) + g, v0 + j * len(i) + g + 1, v0 + (j + 1) * len(i) + g + 1), (v0 + j * len(i) + g, v0 + (j + 1) * len(i) + g + 1, v0 + (j + 1) * len(i) + g))]; v0 += k * len(i)
    P, z, F = np.vstack(PP), np.concatenate(ZZ), np.vstack(FF); P[:, 0] = np.clip(P[:, 0], .2, c.w - .2); P[:, 1] = np.clip(P[:, 1], .2, c.h - .2); return P, z, F.astype(np.int64), np.zeros((0, 2), np.int64)


def fig_roots(lod):
    """the unrolled roots wrapped onto the tower's corner, closed down to the stone behind them, and what is left of the trunk on the ledge"""
    c = relief('fig'); S, D_, _, bk = fig_path()
    def bn(P): s = c.h - P[:, 1]; e = .6; B = fig_base(P[:, 0], s); N = np.cross(fig_base(P[:, 0] + e, s) - fig_base(P[:, 0] - e, s), fig_base(P[:, 0], s + e) - fig_base(P[:, 0], s - e)); return B, N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9)
    thin = lambda P: np.clip((30 + np.interp(c.h - P[:, 1], S, D_)) / 30.0, .25, 1) ** .8                     # where the fan draws together the roots are as much lower as they are narrower
    def wrap(P, z): B, N = bn(P); Q = B + N * (z * thin(P))[:, None]; Q[:, 1] = np.minimum(Q[:, 1], 123.9); return Q
    P, z, F, E = tin_free('fig', (735, 400)[lod], (.68, 1.0)[lod], wrap, (0, .1)[lod], small=(6, 14)[lod], spine=(11, 8)[lod]) if lod < 2 else fig_far(c, wrap, lod); s = c.h - P[:, 1]; B, N = bn(P)
    m = geo.Mesh(); m.V = wrap(P, z) if lod < 2 else np.where((z > -9)[:, None], wrap(P, z), B - N * np.interp(s, S, bk)[:, None]); m.N = N; m.T = P / [c.w, c.h]; m.F = F; m.FC = np.zeros(len(F), np.int64); m.FP = m.FC.copy(); m.charts = [dict(w=c.w, h=c.h, mat='fig')]; m.parts = [frame()]; w = np.einsum('ij,ij->i', m.face_normals(), N[F].sum(1)) < 0
    if w.mean() > .5: m.F = m.F[:, ::-1]; E = E[:, ::-1]
    if lod > 2: q = (z <= -9) & (m.V[:, 2] > 151); m.V[q] -= N[q] * 2.0                       # the coarse ribbon would lift off the stone between its few stations
    named(m, 'kh.fig', hf='kh.fig', dens=.80); a, b = E[:, 0], E[:, 1]; back = lambda i: B[i] - N[i] * np.interp(s[i], S, bk)[:, None]; k = len(E); g = geo.Mesh(); g.V = np.vstack([m.V[a], m.V[b], back(b), back(a)]); i = np.arange(k); g.F = np.vstack([np.column_stack([i, i + k * 2, i + k]), np.column_stack([i, i + k * 3, i + k * 2])]); g.F = g.F[:, ::-1] if False else g.F
    d = m.V[b] - m.V[a]; nn = np.cross(d, N[a]); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9; g.N = np.tile(nn, (4, 1)); fn = np.einsum('ij,ij->i', g.face_normals(), g.N[g.F[:, 0]]) < 0; g.F[fn] = g.F[fn][:, ::-1]; ln = np.linalg.norm(P[b] - P[a], axis=1) / 48.0; u0 = .08 + .5 * hash01((P[a][:, 0] * 7 + P[a][:, 1] * 3).astype(int), 2); dp = np.interp(s[a], S, bk) / 22.0; g.T = np.column_stack([np.concatenate([u0, u0 + ln, u0 + ln, u0]), np.concatenate([0 * ln + .72] * 2 + [.72 - dp] * 2)])          # plain bark of the trunk; the sheet's own edge has a normal that leans outward
    g.FC = np.zeros(len(g.F), np.int64); g.FP = g.FC.copy(); g.charts = [dict(w=48.0, h=22.0, mat='fig')]; g.parts = [frame()]; m.add(named(g, 'fig.stump', dens=.8))
    # the trunk, long dead and broken off low
    n = [11, 8, 6, 5][lod]; r = np.random.RandomState(77); an = np.linspace(0, 2 * np.pi, n + 1); hh = [185.5, 189, 194, 201, 207] if lod < 2 else [185.5, 194, 206]; rr = [12.5, 9.8, 8.0, 7.0, 6.6] if lod < 2 else [12.5, 8.2, 6.7]; fl = lambda a, t: 1 + .20 * (1 - t) * np.sin(a * 3 + .6) + .10 * np.sin(a * 5 + 1.0) + .06 * np.sin(a * 2); rows = []
    for j, (z_, q) in enumerate(zip(hh, rr)): t = j / (len(hh) - 1); top = t == 1; zz = z_ + (4.5 * np.sin(an + 2.2) + 2.4 * np.sin(an * 3 + .4) if top else 0 * an); R_ = q * fl(an, t); rows.append(np.column_stack([-97.5 - 2.5 * t + R_ * np.cos(an), 97.5 + 3.0 * t + R_ * np.sin(an), zz]))
    g = geo.surface(np.stack(rows, 1), 'fig', frame()); g.F = g.F if np.einsum('ij,ij->', g.face_normals()[:, :2], g.V[g.F[:, 0], :2] - [-99, 99]) > 0 else g.F[:, ::-1]; g.T = np.column_stack([np.repeat(np.linspace(0, 1, n + 1), len(hh)), np.tile((np.array(hh) - hh[0]) / (hh[-1] - hh[0]), n + 1)]); g.charts[0].update(w=48.0, h=22.0); m.add(named(g.recompute_normals(80), 'fig.stump', dens=.8)); ring = rows[-1][:-1]; cc = ring.mean(0) - [0, 0, 5.5]
    g = geo.surface(np.stack([np.vstack([ring, ring[:1]]), np.tile(cc, (n + 1, 1))], 1), 'fig', frame()); g.F = g.F if g.face_normals()[:, 2].sum() > 0 else g.F[:, ::-1]; g.T = .5 + (g.V[:, :2] - cc[:2]) / 18.0; g.charts[0].update(w=18.0, h=18.0); m.add(named(g.recompute_normals(60), 'fig.rot', dens=.8)); m.parts = m.parts[:1]; m.FP[:] = 0; return m


def figbark(ctx):
    """bark of the strangler: smooth and pale grey, finely wrinkled across the root, with lenticels; dirt and green film in the seams between roots"""
    P = ctx.P; u, v = ctx.S[:, 0], ctx.S[:, 1]; h0 = K.hf_of(ctx); mid, fine = n3(ctx, .10, 4, 291), n3(ctx, 1.4, 3, 292) - .5; wr = fbm(u * .30 + 3, v * 1.9 + 1.2 * fbm(u * .25, v * .2, 0 * u, 2, seed=293), 0 * u, 4, seed=294); lg = fbm(u * .9, v * .12, 0 * u, 3, seed=295); d1, _, ci = cells(u * .55, v * 1.6, 0 * u, seed=296); len_ = ss(.30, .16, d1) * (hash01(ci, 3) > .55); rc, rr, _ = rel_cav(ctx); lump = (ctx.chart == ctx.chart) * 1.0
    col = mix(c3(.392, .376, .330), c3(.300, .298, .270), ss(.35, .70, mid)) * (1 + .11 * wr + .07 * lg + .25 * fine)[:, None]; col = mix(col, c3(.475, .465, .42), np.clip(ss(.60, .78, n3(ctx, .07, 4, 297)) * .5 + .25 * rr, 0, 1)); col = mix(col, c3(.27, .225, .175), len_ * .45); low = ss(1.6, -.4, h0) * (np.abs(h0) > 0); dk = np.clip(.75 * rc + .55 * low + .5 * (1 - ctx.ao) + .3 * ctx.cav, 0, 1); col = mix(col, col * c3(.42, .40, .36), dk); g = np.clip(dk * 1.1 - .25 + 1.1 * (n3(ctx, .05, 3, 298) - .5) + .5 * fine, 0, 1)
    z = P[:, 2]; col = film_colour(col, g * .75, .6 + fine, 2 * fine); col = mix(col, c3(.30, .235, .165), np.clip(1 - z / 6.0, 0, 1) * (.35 + .6 * mid)); l = lichen3(ctx, 7.0) * (1 - g); col = mix(col, CRUST, l * .4); return dict(color=np.clip(col * (.60 + .40 * ctx.ao * lump)[:, None], 0, 1), rough=np.clip(.72 + .2 * fine + .15 * g, 0, 1), metal=np.zeros(ctx.n), height=h0 + .055 * wr + .05 * lg - .07 * len_ + .03 * fine)


# ---------------------------------------------------------------- gate
def khmer_gate(lod=0):
    """gopura of a laterite enclosure: two sandstone piers with a passage 72 wide, dressed as a door on both faces, a devata in a niche on
    each pier, an entablature, an upper storey with blind balustered windows, a corbelled roof with a row of finials (one has fallen, the
    fourth); stumps of the wall in laterite on both sides. Built along x, then turned so the passage runs along x"""
    m = geo.Mesh(); A = m.add; L0 = lod == 0; st = lambda v: v if L0 else 0.0
    # plinth
    A(mould(rect(-132, -40, 132, 40), [(0, -1), (0, 5.4), (-1.0, 7.0), (-2.4, 8)] if lod < 2 else [(0, -1), (0, 8)], ['plain', 'fillet', 'fillet'] if lod < 2 else ['plain'], st(46), 3, .35, back=4)); A(flatpoly(rect(-130, -38, 130, 38) if lod < 2 else rect(-132, -40, 132, 40), 7.95 if lod < 2 else 8))
    if L0: A(box_faces(-129.2, -37.2, 0, 129.2, 37.2, 7.9, '-y +y -x +x'))
    base = [(3, 8), (3, 12.4), (1.8, 13.4), (2.7, 17.4), (1.0, 19.4), (.9, 21.2), (0, 22)]; bb = ['plain', 'fillet', 'petal', 'petal-', 'fillet', 'fillet']; cap = [(0, 123), (.9, 124), (2.4, 128.4), (2.4, 131.0), (3, 131.8), (3, 138)]; cb = ['fillet', 'petal', 'pearl', 'fillet', 'plain']
    if lod: base, bb, cap, cb = [(3, 8), (3, 12.6), (1, 20), (0, 22)], ['plain', 'petal', 'fillet'], [(0, 123), (2.4, 129), (3, 138)], ['petal', 'plain']
    if lod == 3: base, bb, cap, cb = [(1.6, 8), (1.6, 22)], ['plain'], [(1.6, 123), (1.6, 138)], ['plain']
    k = 1.14; dw = DEV[0] * k / 2; dz = 29.0
    for s in (-1, 1):
        x0, x1 = (36.25, 112) if s > 0 else (-112, -36.25); po = rect(x0, -30, x1, 30); cx = s * 88.5; door = (0, 30) if s > 0 else (46, 76); dv = (cx - dw - x0, cx + dw - x0, dz, dz + DEV[1] * k); f0 = [(*door, 22, 138), dv]; f2 = [(76 - b, 76 - a, *z) for a, b, *z in f0]; lat = (15, 45, 0, 97)
        A(walls(po, 22, 123, lod, 40.0 * (s + 1), {0: f0[1:], 2: f2[1:]} if lod < 3 else None, {0: f0[:1], 2: f2[:1], (1 if s > 0 else 3): [lat]}, 21 + s, proud=False)); A(mould(po, base, bb, st(38), 31 + s, .4, u0=11, back=3, over=2.6)); A(mould(po, cap, cb, st(42), 41 + s, .4, u0=7, back=3, under=2.6 if lod < 3 else 4.2))
        if L0: [A(box_faces(x0 + 1.8, -28.2, a, x1 - 1.8, 28.2, b, '-x +x -y +y')) for a, b in ((8, 22.5), (122.5, 138))]      # behind the joints of the mouldings
        if lod == 0: A(flatpoly(rect(x0 - 2, -32, x1 + 2, 32), 137.9))
        for f in (-1, 1):
            g = devata_panel(int((s * f) > 0), 600, lod, k); g.transform(None, (0, -30.0, dz)); w = 5.6
            for e in (-1, 1) if lod < 3 else (): a, b = sorted((e * dw, e * (dw + w))); g.add(face(a, b, dz - 2, dz + DEV[1] * k + 2, -31.1, 'scroll', 30 * e + 9 * s, True)); g.add(box_faces(a, -31.1, dz - 2, b, -30, dz + DEV[1] * k + 2, '-x +x'))
            if lod < 2: g.add(mould([(-dw - w - .4, -30), (dw + w + .4, -30)], [(1.1, dz + 75), (2.2, dz + 77), (2.2, dz + 79.5), (.4, dz + 84)], ['pearl', 'fillet', 'leaf'], closed=False, back=1.5, under=2.0)); g.add(mould([(-dw - w - .4, -30), (dw + w + .4, -30)], [(1.6, dz - 5.5), (2.0, dz - 4.6), (2.0, dz - 2), (1.0, dz - 1)], ['fillet', 'pearl', 'fillet'], closed=False, back=1.5, under=2.6))
            A(g.transform(None, (cx, 0, 0)).transform(rot('z', 0 if f < 0 else 180)) if f < 0 else g.transform(None, (-cx, 0, 0)).transform(rot('z', 180)))
    # entablature and cornices, a stone gone at one corner
    en = rect(-118, -33, 118, 33); A(walls(en, 138, 158, lod, 5, flat={0: [(48, 188, 138, 158)], 2: [(48, 188, 138, 158)]}, seed=51)); [A(flatpoly(rect(*q), 138, -1)) for q in ((-118, -33, -70.2, 33), (-70.2, -30, 70.2, 30), (70.2, -33, 118, 33))]
    c1 = [(0, 157), (1.0, 158), (3.0, 162.4), (3.0, 165), (6.6, 167.4), (8, 168.4), (8, 172), (-2.4, 172.3)]; b1 = ['fillet', 'petal', 'pearl', 'leaf', 'fillet', 'plain', 'plain']
    if lod: c1, b1 = [(0, 157), (3, 163), (8, 168.4), (8, 172), (-2.4, 172.3)], ['petal', 'leaf', 'plain', 'plain']
    if lod == 3: c1, b1 = [(0, 157), (8, 168), (8, 172)], ['leaf', 'plain']
    A(mould(en, c1, b1, 43 if lod < 3 else 0, 61, .55, skip={('c', 1), (2, 3)} if lod < 3 else (), u0=3, back=5, far=not L0, under=2.6)); A(flatpoly(rect(-116.2, -31.2, 116.2, 31.2) if lod < 3 else rect(-126, -41, 126, 41), 171.3 if lod < 3 else 172))
    if lod < 3: A(box_faces(-116.2, -31.2, 156, 116.2, 31.2, 171.5, '-y +x +y -x'))
    up = rect(-98, -28, 98, 28); win = [(8, 30, 180, 204), (166, 188, 180, 204)] if lod < 2 else []; A(walls(up, 171.2 if lod < 3 else 172, 211, lod, 17, {0: win, 2: win}, {0: [(42, 154, 172, 211)], 2: [(42, 154, 172, 211)]}, 71, miss=.04))
    for f in (-1, 1) if lod < 2 else ():                                   # blind windows: turned balusters in a moulded frame
        for a, b, z0, z1 in win:
            g = geo.Mesh(); x0, x1 = a - 98, b - 98; yf = -28 + .8 * L0; g.add(face(x0, x1, z0, z1, -24.4)); g.add(quads([[(x0, yf, z0), (x0, -24.4, z0), (x0, -24.4, z1), (x0, yf, z1)], [(x1, -24.4, z0), (x1, yf, z0), (x1, yf, z1), (x1, -24.4, z1)], [(x0, yf, z0), (x1, yf, z0), (x1, -24.4, z0), (x0, -24.4, z0)], [(x0, -24.4, z1), (x1, -24.4, z1), (x1, yf, z1), (x0, yf, z1)]], [(1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)], [[wuv(z_, d_, (7 * f_, 3)) for z_, d_ in q_] for f_, q_ in ((1, ((z0, 0), (z0, 3.6), (z1, 3.6), (z1, 0))), (2, ((z0, 3.6), (z0, 0), (z1, 0), (z1, 3.6))), (3, ((x0, 0), (x1, 0), (x1, 3.6), (x0, 3.6))), (4, ((x0, 3.6), (x1, 3.6), (x1, 0), (x0, 0))))], '~tv_kh_wall'))
            for q in range(4):
                if (a > 90) == (f > 0) and q == 2: continue                          # one baluster knocked out
                x = x0 + (q + .5) * (x1 - x0) / 4; g.add(_baluster(x, -26.0, z0, z1, lod))
            A(g if f < 0 else g.transform(rot('z', 180)))
    c2 = [(0, 210), (1.2, 211), (3.4, 214.8), (6.8, 217.2), (8, 218.2), (8, 222), (-2.4, 222.3)]; b2 = ['fillet', 'petal', 'leaf', 'fillet', 'plain', 'plain']
    if lod: c2, b2 = [(0, 210), (3.4, 215), (8, 218.2), (8, 222), (-2.4, 222.3)], ['petal', 'leaf', 'plain', 'plain']
    if lod == 3: c2, b2 = [(0, 210), (8, 218), (8, 222)], ['leaf', 'plain']
    A(mould(up, c2, b2, 40 if lod < 3 else 0, 81, .6, skip={('c', 0), (2, 2)} if lod < 3 else (), back=4, u0=9, far=not L0, under=2.6)); A(flatpoly(rect(-96.2, -26.2, 96.2, 26.2) if lod < 3 else rect(-106, -36, 106, 36), 221.3 if lod < 3 else 222))
    if lod < 3: A(box_faces(-96.2, -26.2, 209, 96.2, 26.2, 221.5, '-y +y -x +x'))
    # roof: corbelled vault, courses drawn in by turns, ridge stones, finials
    t = np.linspace(0, 1, [7, 5, 4, 2][lod]); Y = 22 - 15.5 * t ** 1.9; Z = 222 + 25.5 * np.sin(t * np.pi / 2) ** .92; arc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(Y), np.diff(Z)))]); nx = [9, 4, 1, 1][lod]; X = np.linspace(-62, 62, nx + 1); r = np.random.RandomState(5)
    for f in (-1, 1):
        P = np.stack([np.stack([X, np.full(nx + 1, f * y), np.full(nx + 1, z)], 1) for y, z in zip(Y, Z)], 1)
        if L0: P[1:-1, 1:-1, 1] += f * r.uniform(-.7, .5, P[1:-1, 1:-1, 1].shape)
        g = geo.surface(P, '~tv_kh_wall', frame()); g.F = g.F if g.face_normals()[:, 2].sum() > 0 else g.F[:, ::-1]; g.T = np.stack([(np.repeat(X, len(t)) * -f + 90) / WALL_S, -(np.tile(arc, nx + 1) + 47) / WALL_S], 1); A(g.recompute_normals(35))
    for e in (-1, 1): q = np.vstack([np.column_stack([-Y, Z]), np.column_stack([Y, Z])[::-1]]); A(upright(flatpoly(q if e < 0 else q, 0.0)).transform(rot('z', 90 if e > 0 else -90), (e * 62, 0, 0)))
    for e in (-1, 1): A(tin('ant', relief_n(lod, 130), simplify(outline(relief('ant'), .35, 1.6, 500), [.8, 1.4, 3, 6][lod]), W=42, Hh=27, zk=.8, skirt=2.5, dens=.9).transform(rot('z', 90 * e), (e * 63.6, 0, 222))) if lod < 3 else None
    A(mould(rect(-61, -6.2, 61, 6.2), [(0, 245.4), (1.6, 247), (1.6, 250.6), (-1, 252)] if lod < 2 else [(1, 246), (1, 252)], ['fillet', 'diam', 'fillet'] if lod < 2 else ['diam'], st(31), 91, .5, back=5)); A(flatpoly(rect(-60, -5.6, 60, 5.6), 251.9))
    for j, x in enumerate((-52, -26, 0)): A(lotus_crown(8.5, 24.2 - .5 * j, 6, lod, 2, seed=j).transform(euler(20 * j, (0, 2, -3)[j], (1, -2, 0)[j]), (x, 0, 251.6)))
    if lod < 3: A(lotus_crown(8.5, 24, 6, lod, 2, seed=7).transform(euler(35, 97, 0), (83, 70.4, 7.0)))                # the fourth, where it fell
    # doors
    for f in (-1, 1): A(portal(72.5, 130, 30, 74, lod, True, 30 + f, 420, 520, ped=8.0, fill=(2.5, 172 - 8 + .1), jd=.5 * L0).transform(None, (0, -30, 8)).transform(rot('z', 0 if f < 0 else 180)))
    # laterite wall
    kw = dict(LY=LAT, S=LAT_S, key='~tv_kh_lat', chip=.35, loose=.9)
    for s, steps in ((1, ((112, 152, 98), (152, 176, 72), (176, 196, 40))), (-1, ((-150, -112, 98), (-168, -150, 58)))):
        for j, (xa, xb, hh) in enumerate(steps):
            po = rect(xa, -15, xb, 15); nxt = steps[j + 1][2] if j + 1 < len(steps) else 0; A(walls(po, 0, hh, lod, 30 * j, None, None, 101 + j + s, sides=() , **kw)); e = 1 if s > 0 else 3; A(facade(po[e], (0, s), 30, nxt, hh, lod, 9 * j, ends=('rim', 'own'), seed=111 + j, **kw)); [A(facade(po[i], (d_, 0), xb - xa, za, zb, lod, 30 * j + u_, ends=(('rim', 'cut') if i == (e + 1) % 4 else ('cut', 'own')) if za == nxt else ('cut', 'cut'), seed=101 + j + s + i + 9 * (za < nxt), **kw)) for i, d_, u_ in ((0, 1, 0), (2, -1, xb - xa + 30)) for za, zb in ((0, nxt), (nxt, hh)) if zb > za]; i_ = .8 if L0 else 0; ia, ib = (-1, i_) if s > 0 else (i_, -1); A(flatpoly(rect(xa + ia, -15 + i_, xb - ib, 15 - i_), hh, 1, (3 * j, 5), '~tv_kh_lat', LAT_S))
            if lod < 2:
                r = np.random.RandomState(120 + j + s)
                for q in range(int((xb - xa) / 15) if j else 0): A(block(r.uniform(13, 19), r.uniform(12, 24), r.uniform(8, 13), 130 + 5 * j + q + s, lod, 1.1, 2, euler(r.uniform(-9, 9), r.uniform(-5, 5), r.uniform(-5, 5)), (np.clip(xa + 8 + q * 16, xa + 8, xb - 9), r.uniform(-4, 4), hh + 4.6), mat='la'))
        xa, xb, hh = steps[0]; A(mould(rect(xa, -15, xb, 15), [(0, hh - .5), (3, hh + 1.5), (3, hh + 5), (0, hh + 7)] if lod < 2 else [(3, hh), (3, hh + 7)], ['fillet', 'plain', 'fillet'] if lod < 2 else ['plain'], st(24), 131 + s, .6, back=9, under=2.6 if lod < 2 else 5.6, over=2.6 if lod < 2 else 0)); e = -1 if lod < 2 else 3; A(box_faces(xa + 1.6, -13.4, hh - 1, xb - 1.6, 13.4, hh + 6.6, '-x +x -y +y')) if L0 else None; A(flatpoly(rect(xa - e, -15 - e, xb + e, 15 + e), hh + 6.6 + .4 * (lod > 1)))
    A(rubble(7, -174, 12, 26, 201, lod, 10, (10, 24), [(-184, 6, 22, 18, 14, 10), (-160, -24, 16, 13, 10, 40)])); A(rubble(3, 62, 62, 16, 211, lod, 0, (9, 19), [(60, 73.5, 19, 15, 11, 5)])); return fin(m.transform(rot('z', 90)), lod, (-84.6, -196.3, -5.4), (46.4, 196.0, 276.0))


def _baluster(x, y, z0, z1, lod):
    n = 6 if lod == 0 else 4; h = z1 - z0; pr = [(2.3, 0), (2.3, h * .10), (1.4, h * .14), (1.9, h * .30), (2.5, h * .5), (1.9, h * .70), (1.4, h * .86), (2.3, h * .90), (2.3, h)] if lod == 0 else [(2.2, 0), (1.6, h * .2), (2.4, h * .5), (1.6, h * .8), (2.2, h)]; g = geo.lathe([(a, z0 + b) for a, b in pr], n, '~tv_kh_trim').transform(None, (x, y, 0)); g.T = tuv(np.tile([b for _, b in pr], n + 1) + 7 * x, 14.6 + np.repeat(np.arange(n + 1) / n, len(pr)) * 7); return g


KIT.add('khmer_gate', khmer_gate, 4)


# ---------------------------------------------------------------- tower
def snana(lod):
    """the slab on the pedestal in which the linga stands: a rim round a shallow basin, and the spout on the north side with its channel, by which the
    water of the ablutions runs off"""
    m = geo.Mesh(); z0, zf, z1 = 37.5, 40.0, 41.4; h, i, a, b, e = 15.0, 12.4, 1.3, 3.4, 19.9
    C = [(a, h + .0), (a, e), (b - .5, e), (b, h + 1.5), (b, h), (h, h), (h, -h), (-h, -h), (-h, h), (-b, h), (-b, h + 1.5), (-b + .5, e), (-a, e), (-a, h), (-a, i), (-i, i), (-i, -i), (i, -i), (i, i), (a, i)]; p = np.array(C[::-1], float); p = p if geo.poly_area(p) > 0 else p[::-1]
    t = flatpoly(p, z1); t.T = suv(p[:, 0] + 40, 70 + p[:, 1]); t.charts[0]['mat'] = '~tv_kh_stone'; m.add(t); q = np.roll(p, -1, 0); Q, N, U = [], [], []; s = 0.0
    for (x0, y0), (x1, y1) in zip(p, q):
        L = np.hypot(x1 - x0, y1 - y0); mid = np.array([x0 + x1, y0 + y1]) / 2; inner = (abs(mid[0]) < i + .1 and abs(mid[1]) < i + .1) or (abs(mid[0]) < a + .1 and mid[1] < e - .1); zz = zf if inner else z0; Q.append([(x0, y0, zz), (x1, y1, zz), (x1, y1, z1), (x0, y0, z1)]); N.append([(y1 - y0) / L, -(x1 - x0) / L, 0]); U.append([smuv(s, 1), smuv(s + L, 1), smuv(s + L, 1 + z1 - zz), smuv(s, 1 + z1 - zz)]); s += L
    m.add(quads(Q, N, U, '~tv_kh_trim')); f = flatpoly(rect(-i, -i, i, i), zf); f.T = suv(f.V[:, 0] + 90, 70 + f.V[:, 1]); f.charts[0]['mat'] = '~tv_kh_stone'; m.add(f); sp = [(-a, i), (a, i), (a, e), (-a, e)]
    for poly, z, up, o in ((sp, zf, 1, 20), ([(-b, h - 1), (b, h - 1), (b, h + 1.5), (b - .5, e), (-b + .5, e), (-b, h + 1.5)], z0, -1, 60)): f = flatpoly(poly, z, up); f.T = suv(f.V[:, 0] + o, 70 + f.V[:, 1]); f.charts[0]['mat'] = '~tv_kh_stone'; m.add(f)
    m.add(quads([[(-a, e, z0), (-a, e, zf), (a, e, zf), (a, e, z0)]], [(0, 1.0, 0)], [[smuv(0, 0), smuv(0, 2.5), smuv(2.6, 2.5), smuv(2.6, 0)]], '~tv_kh_trim')); m.parts = [frame()]; m.FP[:] = 0; return m


def linga(lod):
    """the linga of a Shiva shrine in its canonical three parts: square foot, octagonal middle, round shaft with a domed top; plain worn stone"""
    n = [16, 16, 8][lod]; a = np.linspace(0, 2 * np.pi, n + 1) + (np.pi / 16 if n == 16 else np.pi / 8) * 0; sq = 1 / np.maximum(np.abs(np.cos(a)), np.abs(np.sin(a))); oc = np.cos(np.pi / 8) / np.cos((a + np.pi / 8) % (np.pi / 4) - np.pi / 8) / np.cos(np.pi / 8); one = 0 * a + 1; ring = lambda k, r, z: np.column_stack([k * r * np.cos(a), k * r * np.sin(a), 0 * a + z])
    q = [(sq, 6.7, 39.6), (sq, 6.7, 46.4), (oc, 6.8, 47.2), (oc, 6.8, 54.6), (one, 6.9, 55.3), (one, 7.0, 61.4), (one, 6.2, 64.4), (one, 4.2, 66.3), (one, 1.6, 67.0)]; q = q if lod < 2 else [q[k] for k in (0, 1, 2, 3, 5, 6, 8)]; L = np.cumsum([0] + [np.hypot(b[1] - a_[1], b[2] - a_[2]) for a_, b in zip(q, q[1:])]); g = _around([ring(*x) for x in q], lambda j, u: suv(u * 44 + 57, 4 + L[j] * .75), 34, '~tv_kh_stone')
    d = geo.disk((0, 0, 67.15), ring(one, 1.6, 67.0)[:-1], (0, 0, 1), '~tv_kh_stone', frame()); d.T = suv(d.V[:, 0] + 70, 20 + d.V[:, 1]); g.add(d); g.parts = [frame()]; g.FP[:] = 0; return g


def redent(h, c, k=2):
    """plan of a storey, half side h, corners stepped in k times by c; counter-clockwise from the +x side's lower end"""
    q = [(h, h - k * c)]
    for i in range(k): q += [(h - (i + 1) * c, h - (k - i) * c), (h - (i + 1) * c, h - (k - i - 1) * c)] if i < k - 1 else [(h - (i + 1) * c, h - (k - i) * c), (h - (i + 1) * c, h)]
    q = np.array(q, float); o = []
    for a in range(4): o.append(q @ rot('z', 90 * a)[:2, :2].T)
    return np.vstack(o)


def khmer_tower(lod=0):
    """prasat: a square sanctuary on two plinths, open to +x, false doors of stone on the other three sides, a devata in a niche on both faces
    of every corner pier; four storeys that repeat the plan smaller and smaller, each with a carved fronton in the middle and a lotus bud on
    its corners; the lotus crown. A strangler fig has set its roots down one corner. Inside a pedestal with a linga"""
    m = geo.Mesh(); A = m.add; L0 = lod == 0; st = lambda v: v if L0 else 0.0; Z0, Z1 = 20.0, 170.0
    for h, z, sd in ((124, 0, 1), (114, 10, 2)):
        po = rect(-h, -h, h, h); A(mould(po, [(0, z - 1), (0, z + 7.2), (-1.0, z + 8.8), (-2.6, z + 10)] if lod < 2 else [(0, z - 1), (0, z + 10)], ['plain', 'fillet', 'fillet'] if lod < 2 else ['plain'], st(47), sd, .35, back=4)); q = h - (2.0 if lod < 2 else 0); A(flatpoly(rect(-q, -q, q, q), z + (9.95 if lod < 2 else 10)))
        if L0: A(box_faces(-h + 1.6, -h + 1.6, z, h - 1.6, h - 1.6, z + 8, '-y +y -x +x'))
    # walls: plan with the piers standing 7 u out; one side = pier, recess with the door, pier
    k = 1.0; dz = 43.0; dw = DEV[0] * k / 2; base = [(3, 20), (3, 25.4), (1.6, 26.6), (2.6, 31), (1.0, 33.4), (0, 36)]; bb = ['plain', 'fillet', 'petal', 'petal-', 'fillet']; cap = [(0, 151), (1, 152.2), (2.6, 157), (2.6, 160), (3.4, 161), (3.4, 170), (-3, 170.3)]; cb = ['fillet', 'petal', 'pearl', 'fillet', 'plain', 'plain']
    if lod: base, bb, cap, cb = [(3, 20), (3, 26), (1, 33), (0, 36)], ['plain', 'petal', 'fillet'], [(0, 151), (2.6, 158), (3.4, 170), (-3, 170.3)], ['petal', 'plain', 'plain']
    if lod == 3: base, bb, cap, cb = [(2, 20), (2, 36)], ['plain'], [(2, 151), (2, 170)], ['plain']
    for a in range(4):                                                    # a = 0: the face looking to -y; then +x, +y, -x
        g = geo.Mesh(); R_ = rot('z', 90 * a); real = a == 1; B = g.add
        for s in (-1, 1):
            x0, x1 = (-107, -78) if s < 0 else (78, 107); cx = s * 92.5
            po = [(-107, -107), (-78, -107), (-78, -100)] if s < 0 else [(78, -100), (78, -107), (107, -107)]
            hl = [(14.5 - dw, 14.5 + dw, dz, dz + 66 * k)]
            for i in range(2):
                p0, p1 = np.array(po[i], float), np.array(po[i + 1], float); L = np.linalg.norm(p1 - p0); big = L > 20; B(facade(p0, (p1 - p0) / L, L, 36, 151, lod, 31 * a + 60 * s + p0[0], hl if big and lod < 3 else (), (), ('rim' if s < 0 and i == 0 else ('rim' if i == 1 else 'cut'), 'own' if (s < 0 and i == 0) or (s > 0) else 'cut'), 300 + 7 * a + i + s, ext=(0, 3) if s < 0 and i else ((3, 0) if s > 0 and not i else (0, 0))))
            mi = ((-1, -1), None) if s < 0 else (None, (1, -1))                 # one piece of moulding per half side: pier front with its return
            B(mould(po, base, bb, st(30), 320 + a + s, .0, closed=False, caps=False, back=2, u0=5 * a, ends=mi, over=2.6)); B(mould(po, cap, cb, st(30), 330 + a + s, .0, closed=False, caps=False, back=2, u0=5 * a, ends=mi, under=2.6 if lod < 3 else 4.6))
            if L0: [B(mould(po, [(-2.4, za), (-2.4, zb)], ['smooth'], closed=False, caps=False, ends=mi, u0=9 * a)) for za, zb in ((20, 36.4), (150.6, 170))]      # behind the joints of the mouldings
            q0, q1 = ((-78, -62) if s < 0 else (62, 78)); B(facade((q0, -100), (1, 0), 16, Z0, Z1, lod, 11 * a + q0, seed=340 + a + s, ext=(4, 4)))
            B(devata_panel(int((s > 0) ^ (a % 2 == 1)), 200 if a in (0, 1) else 156, lod, k, {(1, 1): ((12, 8.5, 5.0),), (0, -1): ((4.5, 27, 3.6), (18.5, 14, 4.0)), (1, -1): ((19.5, 33, 3.4),), (3, 1): ((13, 60, 4.2), (6.5, 11, 4.5))}.get((a, s), ())).transform(None, (cx, -107, dz)))
            if lod < 2: B(mould([(cx - dw - 1.5, -107), (cx + dw + 1.5, -107)], [(1.0, dz - 4.4), (1.8, dz - 3.4), (1.8, dz - .8), (.6, dz)], ['fillet', 'pearl', 'fillet'], closed=False, back=1.5, under=2.0)); B(mould([(cx - dw - 1.5, -107), (cx + dw + 1.5, -107)], [(.8, dz + 66), (2.0, dz + 68), (2.0, dz + 70.4), (.4, dz + 74)], ['pearl', 'fillet', 'leaf'], closed=False, back=1.5, under=2.0))
        B(face(-62, 62, Z0 + 110, Z1, -100))
        if not real: B(face(-33, 33, Z0, Z0 + 112, -100.25))
        B(portal(64, 110, 26, 58, lod, real, 400 + a, 195 if a == 1 else 90, 190 if a == 1 else 116, nd=46, py=-16.4, cy=-4.6, foot=1.12, fill=(8.2, 186.1 - Z0)).transform(None, (0, -100, Z0))); A(g.transform(R_))
    # inside: flat dressed walls, the reveals of the door, ceiling slabs, pedestal
    for a in range(4):
        g = geo.Mesh(); I = facade((70, -70), (-1, 0), 140, Z0, 164, 1, 50 * a, [(38, 102, Z0, Z0 + 110)] if a == 1 else ()); g.add(I); A(g.transform(rot('z', 90 * a)))
    for s in (-1, 1): A(quads([[(70, -s * 32, Z0), (100, -s * 32, Z0), (100, -s * 32, Z0 + 110), (70, -s * 32, Z0 + 110)][:: s]], [(0, s, 0)], [[wuv(x + 40 * s, z) for x, z in ((70, Z0), (100, Z0), (100, Z0 + 110), (70, Z0 + 110))][:: s]], '~tv_kh_wall'))
    A(flatpoly(rect(70, -32, 100, 32), Z0 + 110, -1)); A(flatpoly(rect(-70, -70, 70, 70), 164, -1, (30, 11)))
    if lod < 3:
        A(mould(rect(-17, -17, 17, 17), [(3, 20), (3, 23), (1, 24), (0, 27), (0, 30), (1.4, 33), (3, 34), (3, 36), (-2, 37.6)] if lod < 2 else [(3, 20), (0, 27), (3, 35), (-2, 37.6)], ['plain', 'fillet', 'petal', 'diam', 'petal', 'fillet', 'fillet', 'plain'] if lod < 2 else ['petal', 'petal', 'plain'])); A(snana(lod)); A(linga(lod))
    # main cornice
    en = rect(-105, -105, 105, 105); c = [(0, 169), (1.4, 170.4), (4.0, 175.6), (4.0, 178.2), (9.0, 180.4), (11, 181.6), (11, 186), (-2.4, 186.3)]; b = ['fillet', 'petal', 'pearl', 'leaf', 'fillet', 'plain', 'plain']
    if lod: c, b = [(0, 169), (4, 176), (11, 181.6), (11, 186), (-2.4, 186.3)], ['petal', 'leaf', 'plain', 'plain']
    if lod == 3: c, b = [(0, 169), (11, 181), (11, 186)], ['leaf', 'plain']
    A(mould(en, c, b, 44 if lod < 3 else 0, 431, .55, skip={(0, 1), ('c', 0), (2, 3)} if lod < 3 else (), back=5, far=not L0, under=8.0)); A(flatpoly(rect(-103.2, -103.2, 103.2, 103.2) if lod < 3 else rect(-116, -116, 116, 116), 185.3 if lod < 3 else 186)); z = 186.0
    if lod < 3: A(box_faces(-103.2, -103.2, 168, 103.2, 103.2, 185.5, '-y +y -x +x -z'))
    for i, (h, hk) in enumerate(((92, 58), (74, 50), (59, 42), (47, 36))):
        cu = h * .11; po = redent(h, cu); zc = z + hk * .72; aw = h * .42 + 9; n = len(po); L = np.linalg.norm(np.roll(po, -1, 0) - po, axis=1); long_ = [j for j in range(n) if L[j] > h]; blocky = L0 and i < 1
        if lod < 3: fl = {j: [(L[j] / 2 - aw * .8, L[j] / 2 + aw * .8, z, z + hk * .62)] for j in long_}; [A(walls(po, z - .8, zc + 1, l_, 20 * i, None, fl if not l_ else None, 440 + 9 * i, sides=sd_, own=blocky and not l_, trim=long_ if blocky and l_ else (), miss=.04)) for l_, sd_ in (((0, long_), (1, [j for j in range(n) if j not in long_])) if blocky else ((max(lod, 1), None),))]
        else: A(walls(rect(-h * .96, -h * .96, h * .96, h * .96), z, zc + 1, 3, 20 * i))
        c = [(0, zc), (1.5, zc + hk * .03), (3.6, zc + hk * .12), (6.6, zc + hk * .17), (7, zc + hk * .19), (7, z + hk), (-2.4, z + hk + .2)]; b = ['fillet', 'petal', 'leaf', 'fillet', 'plain', 'plain']
        if lod or i: c, b = [(0, zc), (3.6, zc + hk * .12), (7, zc + hk * .18), (7, z + hk), (-2.4, z + hk + .2)], ['petal', 'leaf', 'plain', 'plain']
        if lod == 3: c, b, po = [(0, zc), (7, zc + hk * .18), (7, z + hk)], ['leaf', 'plain'], rect(-h * .96, -h * .96, h * .96, h * .96)
        A(mould(po, c, b, 46 if lod < 3 else 0, 460 + i, .5 if blocky else .0, gap=.5, skip={0: {(9, 1), (14, 1)}, 1: {('c', 5), ('c', 4)}, 2: {('c', 15)}, 3: {('c', 0)}}[i] if lod < 3 else (), back=4, u0=13 * i, far=not blocky, under=2.6 if lod < 3 else 0)); A(flatpoly(redent(h - 1.4, cu) if lod < 3 else rect(-h * .96 - 7, -h * .96 - 7, h * .96 + 7, h * .96 + 7), z + hk - (.65 if lod < 3 else 0)))
        if lod < 3: q = redent(h - 1.4, cu); A(quads([[(*q[j - 1], zc - 1), (*q[j], zc - 1), (*q[j], z + hk), (*q[j - 1], z + hk)] for j in range(n)], [[(q[j] - q[j - 1])[1], -(q[j] - q[j - 1])[0], 0] for j in range(n)], [[wuv(a_, zc), wuv(a_ + L[j - 1], zc), wuv(a_ + L[j - 1], z + hk), wuv(a_, z + hk)] for j, a_ in enumerate(np.concatenate([[0], np.cumsum(L)])[:-1])], '~tv_kh_wall'))
        for q, an in enumerate((0, 90, 180, 270)):
            if i == 3 and q == 1: continue                                         # one fronton has fallen from the top storey
            if lod < 3 or q % 2 == 0 or i < 2: A(ped_slab('ant', 2 * aw, hk * .94, 6.8, relief_n(lod, (84, 60, 42, 30)[i], (34, 26, 19, 15)[i], 14, 8), lod, (1.1, 1.7, 2.4, 3.0)[i], zk=.95, dens=1.0, back=False).transform(rot('x', (-1.5, 1, -2, 2)[(q + i) % 4]), (0, -h - 5.5, z + .3)).transform(rot('z', an)))
        for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            if i >= 2 and q == 0 or (i, q) == (1, 3): continue
            r_ = h * .10 + 3.2; A(lotus_crown(r_, hk * .56, 6 if i < 1 else 5, (1 if not lod or not i else 2) if lod < 2 else lod, 2, seed=i * 4 + q).transform(euler(17 * q + 30 * i, (2, -3, 1, 0)[q], (0, 2, -2, 1)[(q + i) % 4]), (sx * (h - cu + 6.7 - .707 * r_), sy * (h - cu + 6.7 - .707 * r_), z + hk - .8)))      # the whole foot on the cornice
        z += hk
    A(lotus_crown(40, 45.5, 12, lod, 3, seed=9).transform(euler(0, 2.5, -2), (1.2, -1, z - 1.3)))
    A(fig_roots(lod))                                                      # strangler fig on the -x +y corner
    A(rubble(5, 150, -122, 30, 501, lod, 6, (10, 26), [(168, -128, 27, 20, 15, 12), (140, -146, 22, 16, 13, 70)])); A(rubble(3, -148, -60, 22, 511, lod, 0, (9, 22), [(-164, -66, 22, 17, 13, 25)])); return fin(m, lod, (-176.3, -158.2, -7.4), (183.0, 124.0, 416.9))


KIT.add('khmer_tower', khmer_tower, 4)


# ---------------------------------------------------------------- pillars, fallen blocks
def _break(cap, lod, up, seed, name, amp=1.0):
    """broken end of the shaft: grown out of the very border points of the four sides (cap: (n, 3), in order), inside it steps down along the
    bedding; up +1 looks up, -1 down"""
    r = np.random.RandomState(seed); L2 = cap[:, :2]; k = (26, 9, 2, 0)[lod]; In = []
    for _ in range(900):
        x = r.uniform(-8.6, 8.6, 2)
        if len(In) < k and min(np.linalg.norm(np.array([*L2, *In]) - x, axis=1)) > (2.1, 3.4, 5, 5)[lod]: In.append(x)
    In = np.array(In).reshape(-1, 2); w = np.linalg.norm(In[:, None] - L2[None], axis=2) ** -2.0 if len(In) else np.zeros((0, len(L2))); z = (w * cap[:, 2]).sum(1) / w.sum(1) if len(In) else np.zeros(0); e = np.minimum(10 - np.abs(In[:, 0]), 10 - np.abs(In[:, 1])) if len(In) else z
    n = fbm(In[:, 0] * .16, In[:, 1] * .10, seed * 1.3, 3, seed=78) if len(In) else z; z = z - up * amp * np.clip(e / 3, 0, 1) * (1.2 + 3.4 * terraces(n + .5, 4.0, .02)); X = np.vstack([cap, np.column_stack([In, z])]); m = geo.Mesh(); m.V = X; m.F = cdt(L2, In); m.N = np.tile([0, 0, float(up)], (len(X), 1)); fn = m.face_normals()[:, 2] * up; m.F[fn < 0] = m.F[fn < 0][:, ::-1]; m.F = m.F[np.abs(fn) > 1e-6]
    m.FC = np.zeros(len(m.F), np.int64); m.FP = m.FC.copy(); m.T = .5 + X[:, :2] / 24.0; m.charts = [dict(w=24.0, h=24.0, mat='fr')]; m.parts = [frame()]; return named(m.recompute_normals(32), name, dens=1.0)


def pillar_shaft(lod, n, top=118.0, bot=0.0, seed=0, name='pil'):
    """four carved sides of a monolithic shaft 20 u square, foot of the carving at z = 0; the arrises have spalled here and there (CHIPS), the
    carving with them. top < 118 / bot > 0: snapped off there along a slanting, stepped break"""
    m = geo.Mesh(); w, h = PIL; br = (bot > 0, top < h); ends = [[], []]; fz = lambda x, y, e: (top + .42 * x - .22 * y if e else bot - .30 * x + .25 * y) + 3.0 * fbm(np.asarray(x) * .13, np.asarray(y) * .13, 2.2 + e, 3, seed=77) + 1.1 * terraces(fbm(np.asarray(x) * .35, np.asarray(y) * .35, 5.0 + e, 2, seed=79), 3.0, .1)
    for a in range(4):
        R_ = rot('z', 90 * a); kd = a % 2; lr = ('Q', 'P') if not kd else ('P', 'Q'); x = np.linspace(-10, 10, [11, 5, 3, 2][lod]); line = {}
        for e in (0, 1):
            if br[e]: q = (R_ @ np.stack([x, 0 * x - 10, 0 * x])).T; line[e] = np.column_stack([x + 10, fz(q[:, 0], q[:, 1], e)])
            else: line[e] = np.array([[0, h * e], [20, h * e]], float)
        def edge(k, z0, z1):                                               # the knots of the spalls that lie between the two ends
            z = [c0 + (c1 - c0) * t for c0, c1, _ in CHIPS[k] for t in (_CK if lod == 0 else (0, .18, .74, 1.0))] if lod < 2 else []; z += ([z0 + 3.0] if br[0] else []) + ([z1 - 3.0] if br[1] else []); return sorted(v for v in z if z0 + .6 < v < z1 - .6)
        r_, l_ = [(20.0, z) for z in edge(lr[1], line[0][-1, 1], line[1][-1, 1])], [(0.0, z) for z in edge(lr[0], line[0][0, 1], line[1][0, 1])]; po = np.vstack([line[0], *([np.array(r_)] if r_ else []), line[1][::-1], *([np.array(l_[::-1])] if l_ else [])]); nm = 'pil' + 'AB'[kd]; po = conform(po) if any(br) else po; g = tin(nm, relief_n(lod, n), po, box=(0, 0, 20, h), zk=1.0, skirt=0, rim=None, dens=1.25, fixed=any(br)); X, Z = g.V[:, 0].copy(), g.V[:, 2]
        ds = [chip_depth(k, Z) for k in lr] if lod < 2 else [0 * Z, 0 * Z]
        for s, d in ((-1, ds[0]), (1, ds[1])): on = np.abs(X - s * 10) < 1e-6; g.V[on, 1] = -.6 + d[on]; g.V[on, 0] -= s * d[on]; nr = ~on & (s * X > 6) & (d > .05); g.V[nr, 1] = np.maximum(g.V[nr, 1], -.6 + np.clip(1.25 * d[nr] - .7 * (10 - s * g.V[nr, 0]), -9, 9))
        g.V[:, 1] -= 9.4; endi = {}
        for e in (0, 1):
            if not br[e]: continue
            f_ = np.interp(X, line[e][:, 0] - 10, line[e][:, 1]); d = np.abs(f_ - Z); on = d < 1e-6; sp = 1.5 * (.45 + .9 * np.clip(.5 + fbm(X * .3, 0 * X + a, 1.0 + e, 2, seed=81), 0, 1)); inn = ~((np.abs(X) > 9.99)); g.V[inn, 1] += (sp * ss(2.8, 0, d))[inn]; cn = ~inn; q = .95 * np.clip(1 - d / 3.0, 0, 1); g.V[cn, 1] += q[cn]; g.V[cn, 0] -= q[cn] * np.sign(X[cn])              # the skin has burst off below the edge
            o = np.nonzero(on)[0]; o = o[np.argsort(X[o], kind='stable')]; endi[e] = o
        for s, k in ((-1, 0), (1, 1)):                                     # nothing beside a spalled arris may stand outside it
            on = np.abs(X - s * 10) < 1e-6; i = np.argsort(Z[on]); L = np.interp(Z, Z[on][i], 10 - s * g.V[on, 0][i])
            for o in endi.values(): L[o] = np.maximum(L[o], 10 - s * g.V[o[-1 if s > 0 else 0], 0])
            q = ~on & (s * X > 10 - 2 * L) & (L > .05); g.V[q, 0] = s * (10 - L[q] - (10 - s * X[q]) * .5)
        for o in endi.values(): q = o[1:-1]; g.V[q, 1] = np.minimum(g.V[q, 1], -10 + .9 * (10 - np.abs(g.V[q, 0])))      # two sides may not bite into each other at the corner
        for e in (0, 1):
            if br[e]: ends[e].append((R_ @ g.V[endi[e]].T).T[:-1])
        m.add(g.transform(R_))
    for e in (0, 1):
        if br[e]: m.add(_break(np.vstack(ends[e]), lod, 1 if e else -1, 31 + seed + e, '%s.break%d' % (name, e)))
    if not any(br): return m
    e = int(br[1]); return seal(m, lambda X, n_: (dict(w=24.0, h=24.0, mat='fr', name='%s.break%d.0' % (name, e), dens=1.0), .5 + X[:, :2] / 24.0), lambda X: np.ptp(X[:, 2]) < .02 and np.ptp(X[:, 0]) > 15)


def pillar_ends(lod, what, bed=False):
    """moulded base or capital, square plan of 10 u half side; z from 0. bed: the capital has fallen, so its upper bed is seen: dressed flat,
    a mortise for the dowel in the middle, a corner knocked off"""
    if what == 'base': p, b = ([(5, 0), (5, 5.6), (4.2, 6.8), (2.4, 7.4), (3, 11.0), (1.2, 12.4), (.2, 14.2)], ['plain', 'fillet', 'fillet', 'petal', 'fillet', 'fillet']) if lod < 2 else ([(5, 0), (5, 6.4), (3, 11), (.2, 14.2)], ['plain', 'petal', 'fillet'])
    else: p, b = ([(.2, -.4), (1.4, .6), (3, 4.6), (3, 6.0), (5.2, 7.0), (6, 8.2), (6, 13.2), (5.3, 14)], ['fillet', 'petal', 'pearl', 'fillet', 'fillet', 'plain', 'fillet']) if lod < 2 else ([(.2, 0), (3, 5), (6, 8), (6, 14)], ['petal', 'fillet', 'plain'])
    m = mould(rect(-10, -10, 10, 10), p, b, u0=11, **(dict(over=3.0) if what == 'base' else dict(under=3.0)))
    if what == 'base': return m
    e = 10 + (5.3 if lod < 2 else 6)
    if not bed or lod > 1: m.add(lid(rect(-e, -e, e, e), 14.0, 40))
    else:
        o = np.array(rect(-e, -e, e, e), float); an = np.linspace(0, 2 * np.pi, 9 if lod == 0 else 5)[:-1] + .4; ho = np.column_stack([3.0 * np.cos(an), 3.0 * np.sin(an)]); A = np.vstack([o, ho]); F = Delaunay(A).simplices; c = A[F].mean(1); F = F[_inpoly(o, c) & ~_inpoly(ho, c)]; k = len(o); n = len(ho)                                                    # the mortise with its own edge
        t = geo.Mesh(); t.V = np.vstack([np.column_stack([A, np.full(len(A), 14.0)]), np.column_stack([ho * .9, np.full(n, 10.4)]), [[0, 0, 10.4]]]); i = np.arange(n); j = (i + 1) % n; t.F = np.vstack([F, np.column_stack([k + i, k + j, k + n + j]), np.column_stack([k + i, k + n + j, k + n + i]), np.column_stack([k + n + i, k + n + j, np.full(n, k + 2 * n)])]).astype(np.int64); t.N = np.tile([0, 0, 1.0], (len(t.V), 1)); fn = t.face_normals(); w = fn[:, 2] < -1e-6; sd = np.abs(fn[:, 2]) < .5; inw = -(t.V[t.F].mean(1)[:, :2] * fn[:, :2]).sum(1); w = np.where(sd, inw < 0, w); t.F[w] = t.F[w][:, ::-1]
        t.T = suv(t.V[:, 0] + 24 + .3 * t.V[:, 2], STRIP['top'][0] + 19.5 + t.V[:, 1]); t.FC = np.zeros(len(t.F), np.int64); t.FP = t.FC.copy(); t.charts = [dict(w=1., h=1., mat='~tv_kh_stone')]; t.parts = [frame()]; t2 = t.copy(); hw = np.abs(t.V[t.F].mean(1)[:, :2]).max(1) < 2.9; t2.F = t.F[hw]; t2.FC = t.FC[hw]; t2.FP = t.FP[hw]; t.F = t.F[~hw]; t.FC = t.FC[~hw]; t.FP = t.FP[~hw]; m.add(t); m.add(t2.recompute_normals(40))
    if bed: q = np.linalg.norm(m.V - [16, 16, 14], axis=1) < 7.5; m.V[q] += np.array([-3.4, -2.2, -1.6]) * np.clip(1.4 - np.linalg.norm(m.V[q] - [16, 16, 14], axis=1) / 7.5, 0, 1)[:, None]
    return m


def khmer_pillar(lod=0):
    """gallery pillar, one stone, 146 u high: moulded base, four carved sides, capital"""
    m = pillar_ends(lod, 'base'); m.add(pillar_shaft(lod, 330).transform(None, (0, 0, 14))); m.add(pillar_ends(lod, 'cap').transform(None, (0, 0, 132))); return fin(m, lod, (-16, -16, 0), (16, 16, 146))


def khmer_pillar_broken(lod=0):
    """the same pillar snapped at half height; the next length of its shaft and the capital lie at the foot among splinters"""
    m = pillar_ends(lod, 'base'); m.add(pillar_shaft(lod, 196, 57.6, name='pb').transform(None, (0, 0, 14))); c = pillar_ends(lod, 'cap', True)
    g = flatpoly(rect(-10.2, -10.2, 10.2, 10.2), -.4 if lod < 2 else 0, -1); g.T = suv(g.V[:, 0] + 90, STRIP['brk'][0] + 12 + g.V[:, 1]); g.charts[0]['mat'] = '~tv_kh_stone'; c.add(g)
    m.add(c.transform(euler(24, 84, 0), (30.9, 3.4, 15.4))); s = pillar_shaft(lod, 110, 92.0, 66.0, 5, 'ps') if lod < 3 else pillar_shaft(3, 110, 92.0, 66.0, 5, 'ps'); m.add(s.transform(None, (0, 0, -79)).transform(euler(4, 83, 9), (14.5, -26.9, 6.9)))
    r = np.random.RandomState(911)
    for k, (x, y, sx, sy, sz) in enumerate(((-9, -26, 11, 8, 6.5), (33, -12, 13, 9, 7.5), (41, -17, 7, 5.5, 4), (27, -9, 6, 4.5, 3.5), (36, -22, 8, 5, 4)) if lod < 3 else ()):      # shards of the break
        if lod < 2 or sx > 9: m.add(splinter(sx, sy, sz, 921 + k, lod, euler(r.uniform(0, 360), r.uniform(-18, 18), r.uniform(-18, 18)), (x, y, sz * .22)))
    return fin(m, lod, (-15, -38.3, -5.4), (51.3, 22.7, 78.6))


def carved_block(name, box, sx, sy, sz, n, seed, lod, R_, c, zk=.7):
    """a stone of a dismantled wall that still has its share of the carving on one side"""
    m = block(sx, sy, sz, seed, lod, .8, 1); m.add(tin(name, relief_n(lod, n), box=box, W=sx - 1.6, Hh=sz - 1.6, zk=zk, skirt=1.0, dens=1.0, edge='trim').transform(None, (0, -sy / 2 - .1, -sz / 2 + .8))) if lod < 3 else None; return m.transform(R_, c)


def drum(h, r, lod, seed):
    """a length of a broken round colonnette with plain worn rings, one of them partly knocked off; its ends are breaks that grow out of the last ring
    of the shaft itself"""
    ru = np.random.RandomState(seed); k = ru.uniform(-.13, .13, (2, 2)); n_ = [12 if seed % 2 == 0 else 9, 8, 6, 4][lod]; a = np.linspace(0, 2 * np.pi, n_ + 1); w = 1.7; pr = [(0, 1.0, None)]      # (z, radius, band of the face below)
    for i, c in enumerate((.17, .50, .80)) if lod < 3 else (): c = c * h; pr += [(c - w, .99, 'plain'), (c - .55 * w, 1.15, 'fillet'), (c + .55 * w, 1.16, 'pearl' if i != 1 else 'fillet'), (c + w, .99, 'fillet')] if lod == 0 else [(c - w, 1.0, 'plain'), (c, 1.17, 'fillet'), (c + w, 1.0, 'fillet')]
    pr.append((h, .98, 'plain')); wear_ = 1 - .025 * ru.rand(n_ + 1) * (lod < 2); wear_[-1] = wear_[0]; a0 = ru.uniform(0, 6.28); gone = ss(.75, .45, np.abs((a - a0 + np.pi) % (2 * np.pi) - np.pi) / 1.6) * (lod < 2); rows = []
    for z_, f, _ in pr: f = np.where(gone * (f > 1.05) * (abs(z_ - .5 * h) < 3) > .5, 1.0, f) * wear_; rows.append(np.column_stack([r * f * np.cos(a), r * f * np.sin(a), 0 * a + z_]))
    g = geo.Mesh(); u = a * r
    for j in range(len(pr) - 1):
        q = geo.surface(np.stack(rows[j:j + 2], 1), '~tv_kh_trim', frame()); q.F = q.F if np.einsum('ij,ij->', q.face_normals()[:, :2], q.V[q.F[:, 0], :2]) > 0 else q.F[:, ::-1]; b0, b1 = BANDS[pr[j + 1][2]]; d = float(np.linalg.norm(rows[j + 1] - rows[j], axis=1).max()); b1 = min(b1, b0 + d) if pr[j + 1][2] != 'pearl' else b1; q.T = np.stack([tuv(u + 13 * j, b0), tuv(u + 13 * j, b1)], 1).reshape(-1, 2); q.charts = [dict(w=1., h=1., mat='~tv_kh_trim')]; g.add(q)
    g.parts = [frame()]; g.FP[:] = 0; g.recompute_normals(38); z = g.V[:, 2]; n = np.array([0, 0, 1.0]); V = g.V.copy()
    for e, on in ((0, z < .01), (1, z > h - .01)): g.V[on, 2] += V[on][:, :2] @ k[e]; g.V[on, :2] *= .95
    for e, s in ((0, -1), (1, 1)):
        on = np.nonzero((V[:, 2] < .01) if e == 0 else (V[:, 2] > h - .01))[0]; ring = g.V[on][:-1]; m = len(ring)
        if lod == 0: a = ru.uniform(0, 6.28); In = np.array([[.45 * r * np.cos(a + j * 2.1), .45 * r * np.sin(a + j * 2.1)] for j in range(3)]); X = np.vstack([ring, np.column_stack([In, In @ k[e] + e * h - s * np.array([1.3, .3, .8])])])
        else: X = np.vstack([ring, ring.mean(0)])
        d = geo.Mesh(); d.V = X; d.F = _fill(ring[:, :2], X[m:, :2]); d.N = np.tile(n * s, (len(X), 1)); w = d.face_normals()[:, 2] * s < 0; d.F[w] = d.F[w][:, ::-1]; d.FC = np.zeros(len(d.F), np.int64); d.FP = d.FC.copy(); d.parts = [frame()]; key, d.T = stone_face(X, n * s, np.eye(3), 2, ru, bed=(1.0, .3, 0)); d.charts = [dict(w=1., h=1., mat=key)]; g.add(d.recompute_normals(35))
    g.parts = [frame()]; g.FP[:] = 0; return g


def fallen_blocks(lod=0):
    """a heap of stones from a collapsed gallery: plain blocks, some with their part of a carving, two drums of a door colonnette"""
    m = geo.Mesh(); A = m.add; e = euler
    big = [(46, 34, 24, (12, 3, -4), (-6, 6, 9.4)), (40, 30, 22, (75, -6, 5), (34, 16, 8.6)), (38, 32, 20, (140, 7, 3), (-41, -15, 7.8)), (34, 26, 20, (33, -5, -8), (14, -34, 7.4)), (42, 28, 19, (100, 22, 6), (-8, -12, 26)), (30, 26, 20, (55, -14, 12), (16, 8, 29.5)), (36, 24, 18, (165, 9, -14), (66, 34, 6.6)), (30, 24, 17, (20, -12, 6), (-54, 34, 6))]
    for i, (sx, sy, sz, a, c) in enumerate(big): A(block(sx, sy, sz, 600 + i, lod, 1.2, 2, e(*a), c, deep=.34, rough=i < 7, chips=1 if i < 6 else 0))
    A(carved_block('lintel', (4, 0, 50, 34), 40, 26, 29, 128, 621, lod, e(-14, 4, 38), (-34, -44, 11.5))); A(carved_block('devA', (0, 34, 24, 66), 25, 17, 33, 128, 622, lod, e(38, 0, -58), (46, -22, 12))); A(carved_block('ped', (52, 34, 100, 70), 42, 15, 31, 112, 623, lod, e(-28, -5, -66), (8, 52, 8.4), .9))
    for i, (x, y, yw) in enumerate(((51, -45, 30), (-62, 10, 100))):
        A(drum(44, 8.6, lod, 650 + i).transform(rot('z', yw) @ rot('y', 86), (x, y, 8.0)))
    A(rubble(7, 0, 0, 74, 631, lod, 0, (9, 20), [(82, 62, 20, 15, 11, 20), (-70, -56, 16, 13, 10, 40)]) if lod < 3 else geo.Mesh()); return fin(m, lod, (-80.4, -65.0, -7.8), (92.3, 75.5, 47.5))


KIT.add('khmer_pillar', khmer_pillar, 4); KIT.add('khmer_pillar_broken', khmer_pillar_broken, 4); KIT.add('fallen_blocks', fallen_blocks, 4)


def shade(H_, ppu, path=None):
    """review picture of a height image: raking light and cavity"""
    from PIL import Image
    g = np.gradient(H_ * ppu); n = np.dstack([-g[1], g[0], np.ones_like(H_)]); n /= np.linalg.norm(n, axis=2, keepdims=True); l = np.array([-.5, .62, .6]); l /= np.linalg.norm(l); d = np.clip(n @ l, 0, 1); b = ndimage.gaussian_filter(H_, .7 * ppu); ao = np.clip(1 - .45 * (b - H_), .25, 1.15); im = np.clip((.22 + .85 * d) * ao * .85, 0, 1)
    im = (im[..., None] * [255, 246, 228]).astype(np.uint8); return Image.fromarray(im) if path is None else Image.fromarray(im).save(path)


THR = {None: [0, 60, 130, 280]}


def specs(old):
    """the old module's specs() -> ours. naga_balustrade is not in it any more (its place on the map is taken by stock rails): its old spec is
    made here from the old function, which has an explicit hull list"""
    import p_temple as O
    old = dict(old); old.setdefault('naga_balustrade', lambda: O._spec(O.naga_balustrade)); return KIT.specs(old, THR)
