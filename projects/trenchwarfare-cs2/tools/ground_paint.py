"""What the ground's vertex paint should be, from its own shape (used by patch_ground.py for the map, by patch_ground.py --sky for the 3D skybox and by the preview). By height and slope:
hollows, craters, ruts and the water's edge are dark and wet, ridges and banks are matt, lighter and brown. Noise only varies the lightness a little. Numbers in units. AI-generated (Claude) for skink52."""
import numpy as np
from scipy import ndimage as nd
C = 16.0
S = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
KEEP = .58                                    # new darkness = old darkness x this (sRGB): the old tint had been pressed to .54 .. .62 to hide the glare of the sheen, which drowned the brown
WARM = np.array([1.0, .985, .955]); DEEP = np.array([1.0, .955, .885])       # tint of dry and of wet ground (sRGB, times the lightness)
MAXWET = dict(ring=.96, pool=.92, low=.58, rut=.74, trench=.40, trench_low=.78)


def lattice(P, tri, box):
    """top surface per 16-u cell from triangles (corner array k,3,3), galleries (below -190) left out; -> Z with holes filled from the nearest cell, covered"""
    w, h = int(round((box[2] - box[0]) / C)), int(round((box[3] - box[1]) / C)); Z = np.full((h, w), -1e4); T = tri[tri[..., 2].min(1) > -190]
    for a in range(0, 7):
        for b in range(0, 7 - a):
            p = T[:, 0] * (a / 6.) + T[:, 1] * (b / 6.) + T[:, 2] * (1 - (a + b) / 6.); i = ((p[:, 0] - box[0]) / C).astype(int); j = ((p[:, 1] - box[1]) / C).astype(int); k = (i >= 0) & (i < w) & (j >= 0) & (j < h); np.maximum.at(Z, (j[k], i[k]), p[k, 2])
    bad = Z < -9e3; ix = nd.distance_transform_edt(bad, return_distances=False, return_indices=True); return Z[tuple(ix)], ~nd.binary_closing(~bad, iterations=1, border_value=0) & bad


def flood(Z):
    """level to which rain would fill every hollow (morphological reconstruction from the map's border)"""
    F = np.full_like(Z, Z.max()); F[0], F[-1], F[:, 0], F[:, -1] = Z[0], Z[-1], Z[:, 0], Z[:, -1]
    for _ in range(4000):
        G = np.maximum(nd.grey_erosion(F, footprint=np.ones((3, 3)), mode='nearest'), Z)
        if np.abs(G - F).max() < .05: break
        F = G
    return F


def noise(shape, cells, seed):
    r = np.random.default_rng(seed); n = nd.gaussian_filter(r.standard_normal(shape), cells); return n / n.std()


class Paint:
    def __init__(s, tri, water, box, flat=False):
        """tri: ground triangles; water: [(level, triangles)] of the sheets; flat: no height terms (the 3D skybox)"""
        s.box = box; s.flat = flat
        if flat: return
        Z, gone = lattice(None, tri, box); s.gone = gone; close = nd.grey_closing(Z, footprint=np.hypot(*np.mgrid[-4:5, -4:5]) <= 4.6); s.trench = nd.binary_dilation(close - Z > 45, iterations=1); Zc = np.where(s.trench, close, Z)
        g = lambda A, u: nd.gaussian_filter(A, u / C, mode='nearest'); s.Z = Z; s.b110, s.b40 = g(Zc, 110), g(Zc, 40); gy, gx = np.gradient(g(Zc, 14), C); s.slope = np.hypot(gx, gy); f = flood(Zc); s.fill = f - Zc; s.zmin = nd.minimum_filter(Zc, 13)
        t = np.where(s.trench, Z, 1e4); s.tmin = nd.minimum_filter(t, 9); s.wd = np.full(Z.shape, 1e4); s.wl = np.full(Z.shape, -1e4); M = np.zeros(Z.shape, bool); L = np.full(Z.shape, -1e4)
        for lv, T in water:
            if lv < -190: continue
            q = T[..., :2]; n = max(2, int(np.ceil((q.max((0, 1)) - q.min((0, 1))).max() / 8))); n = min(n, 40)
            for a in range(n + 1):
                for b in range(n + 1 - a): p = q[:, 0] * (a / n) + q[:, 1] * (b / n) + q[:, 2] * (1 - (a + b) / n); i = ((p[:, 0] - box[0]) / C).astype(int); j = ((p[:, 1] - box[1]) / C).astype(int); M[j, i] = True; L[j, i] = np.maximum(L[j, i], lv)
        if M.any(): d, ix = nd.distance_transform_edt(~M, return_indices=True); s.wd, s.wl = d * C, L[tuple(ix)]
        s.edge = S(0, 700, nd.distance_transform_edt(np.pad(~gone, 1))[1:-1, 1:-1] * C); s.n1, s.n2 = noise(Z.shape, 300 / C / 2, 11), noise(Z.shape, 60 / C / 2, 12)

    def at(s, A, x, y):
        return nd.map_coordinates(A.astype(float), [(y - s.box[1]) / C - .5, (x - s.box[0]) / C - .5], order=1, mode='nearest')

    def __call__(s, P, tint, blend, forest):
        """P (n,3), tint (n,3 or 4) sRGB, blend x (n), forest (bool n): x is dirt there, grass on the battlefield. -> new tint rgb, new blend x, wetness, parts"""
        t0 = tint[:, :3].mean(1); L_ = 1 - (1 - t0) * KEEP; o = np.zeros(len(P))
        if s.flat: return np.clip(L_[:, None] * WARM, 0, 1), blend.copy(), o, dict(wet=o)
        x, y, z = P.T; a = lambda A: s.at(A, x, y); e = a(s.edge); tr = a(s.trench) > .5; r110 = np.clip(z - a(s.b110), -60, 60); r40 = z - a(s.b40); under = z < a(s.Z) - 40           # under: floors below what is seen from above (dugouts, galleries)
        steep = S(.30, .75, a(s.slope)); high = S(2, 18, r110); low = S(3, 24, -r110); rut = S(1.8, 6.5, -r40) * S(0, 8, -r110 + 4); pool = S(3, 9, a(s.fill)) * S(9, 2.5, z - a(s.zmin)); h = z - a(s.wl); ring = S(64, 14, a(s.wd)) * S(15, 2.5, h)
        # steep walls shed the water: half wet they read as grey glass under the night light (skink52's limit)
        n = a(s.n2); pool *= np.maximum(S(.15, .6, low), S(.1, 1.1, n)); rut *= .3 + .7 * S(-.7, .7, n)           # a long level strip or rut is a chain of puddles, not a canal
        wet = np.maximum.reduce([MAXWET['ring'] * ring * (1 - .55 * steep), MAXWET['pool'] * pool, MAXWET['low'] * low * (1 - .8 * steep), MAXWET['rut'] * rut * (1 - steep)]); grass = np.where(forest, 1 - blend, blend); wet *= 1 - .55 * grass * (1 - np.maximum(ring, pool))
        wt = MAXWET['trench'] + (MAXWET['trench_low'] - MAXWET['trench']) * np.maximum(S(5, 1, z - a(s.tmin)) * S(.2, .9, a(s.n2)), 0); wet = np.where(tr, wt, wet); wet = np.where(under | (z < -190), .30, wet) * e; wet[wet < .04] = 0
        dark = np.where(tr | under, .10, .17 * np.maximum(low, rut * .7) + .05 * steep) * e; lite = np.where(tr | under, 0, .05 * high) * e; v = np.clip(a(s.n1), -2, 2) * .030 + np.clip(a(s.n2), -2, 2) * .016; L_ = np.clip(L_ + lite - dark + np.where(tr | under, 0, v) * e, .42, 1); k = np.clip(np.maximum(np.maximum(low, rut), wet) * e, 0, 1)[:, None]
        die = np.where(tr | under, 0, .75 * np.maximum(pool, np.maximum(ring, .7 * low))) * e; b = np.where(forest, blend + (1 - blend) * die, blend * (1 - die)); return np.clip(L_[:, None] * (WARM * (1 - k) + DEEP * k), 0, 1), b, wet, dict(wet=wet, low=low, rut=rut, pool=pool, ring=ring, trench=tr, high=high)
