"""Burnt, crashed UH-1H, rebuilt inside the old hulk's box and hulls (origin on the ground under the mast, nose +x).

The airframe is first described intact: surf(x, t) is its outer mould line (x station, t 0 keel .. 1 crown of a half section). Skin,
liner, frames, stringers, floor and roof are all laid on it; then ONE crash field (crash) deforms everything fixed to it, so nothing
comes apart: belly crushed, roof sagged where the fire was, door posts bowed, nose pushed in, tail boom creased and drooping.
Fire: cabin and roof gone to grey oxide, ash and melted aluminium; paint is left on the tail boom, the blade tips and low on the nose.
The old box is 735 u long, the machine is about 503 in; body length and height are therefore about 1.5-1.7 times life size, while the
width (104 u hulls) and the rotor (292 u) are life size. The mast has to stay at x -18, so cockpit and cabin take most of the stretch."""
import numpy as np
import geo
import p_veh_lib as L
import p_veh_mat as M
from p_veh_lib import Kit, sstep, pane, lerp
from shaders import _c, mix
from noise import fbm, smoothstep

def lath(K, prof, mat, part, c, ax=(0, 1, 0), sides=16, **kw): return K.lathe(prof, mat, part, c, ax, sides=sides, out=('a', np.asarray(c, float), np.asarray(c, float) + np.asarray(ax, float)), **kw)


# x: half width, belly z, crown z, z of the greatest width, exponents of the upper and lower half (superellipse)
STATIONS = [(264.6, .01, 50, 50.2, 50.1, 2.1, 2.1), (263.8, 6.5, 43.5, 56.5, 50, 2.1, 2.1), (261, 14, 38, 62, 50, 2.1, 2.2), (256, 21.5, 33, 67, 50.5, 2.2, 2.2), (249, 28.5, 28, 71.8, 51, 2.2, 2.3), (239, 35.5, 23.5, 76.8, 52, 2.25, 2.4), (225, 42.5, 19, 82.5, 53, 2.3, 2.6), (209, 48.3, 16.5, 88, 54, 2.4, 2.8),
            (200, 50.5, 15.8, 95.5, 54, 2.5, 2.9), (185, 53.5, 14.8, 108, 54, 2.7, 3.0), (173, 55.2, 14.4, 116.5, 54, 2.9, 3.1), (163, 56.2, 14.2, 120.3, 54, 3.1, 3.2), (150, 57, 14, 122, 54, 3.4, 3.3), (120, 57.6, 14, 123, 54, 3.7, 3.4), (-62, 57.6, 14, 123, 54, 3.7, 3.4), (-92, 55, 18, 121.5, 57, 3.4, 3.2), (-122, 46.5, 29, 118.5, 65, 3.0, 2.8), (-150, 36, 43, 115, 75, 2.6, 2.5), (-175, 27.5, 54.5, 112, 82, 2.4, 2.3), (-190, 24, 59.5, 110.5, 85, 2.3, 2.25),
            (-250, 20.2, 66, 109.5, 88, 2.2, 2.2), (-320, 16.8, 73, 109, 91.5, 2.2, 2.2), (-390, 13.4, 80, 108.8, 95, 2.2, 2.2), (-440, 10.6, 85.5, 108, 97.5, 2.2, 2.2), (-453, 8, 89, 106.5, 98, 2.1, 2.1)]
FLOOR, MASTX, DECK = 34.0, -18.0, 123.0
FLOORP = dict(lines=[dict(ax='x', at=np.arange(-60, 220, 31.), al='y', st='lap', sp=5, r=.6), dict(ax='y', at=[-31, 0, 31], al='x', st='lap', sp=5, r=.6)], hatches=[dict(ax='xy', c=(x, y), s=(1.9, 1.9), r=1.9, w=.4, sp=0) for x in range(-35, 100, 31) for y in (-44, -21, 11, 21, 44)])          # panel joints and the pans of the tie-down rings


def _table():
    xs = np.unique(np.r_[np.linspace(-453, 200, 420), np.linspace(200, 250, 60), 264.6 - np.linspace(0, 1, 60) ** 2 * 14.6]); k = L.curve(STATIONS, xs); T = np.zeros((len(xs), 201, 2)); a = L.sstep(0, 1, np.linspace(0, 1, 140)) * np.pi / 2
    for i, (w, lo, hi, zm, nt, nb) in enumerate(k):
        up = np.stack([w * np.cos(a) ** (2 / nt), zm + (hi - zm) * np.sin(a) ** (2 / nt)], 1); dn = np.stack([w * np.cos(a) ** (2 / nb), zm - (zm - lo) * np.sin(a) ** (2 / nb)], 1)[::-1]
        for h, q in enumerate((dn, up)): s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; u = np.linspace(0, s[-1], 101); T[i, h * 100:h * 100 + 101] = np.stack([np.interp(u, s, q[:, 0]), np.interp(u, s, q[:, 1])], 1)
    T[:, 0, 0] = 0; T[:, -1, 0] = 0; return xs, T


_XS, _TB = _table()


def surf(x, t, side=1, off=0.0):
    """point of the intact airframe's outer mould line, moved off units outward"""
    from scipy.ndimage import map_coordinates
    x, t = np.broadcast_arrays(np.asarray(x, float), np.asarray(t, float)); sh = x.shape; x, t = x.ravel(), t.ravel()
    f = lambda x, t: np.stack([x, *(map_coordinates(_TB[..., k], [np.interp(x, _XS, np.arange(len(_XS))), t * 200], order=1, mode='nearest') for k in (0, 1))], -1)
    P = f(x, t)
    if np.any(off):
        n = np.cross(f(np.minimum(x + 1.5, 264.5), t) - f(x - 1.5, t), f(x, np.minimum(t + .008, 1)) - f(x, np.maximum(t - .008, 0))); l = np.linalg.norm(n, axis=1, keepdims=True); n = n / np.maximum(l, 1e-9); s = np.sign((n * np.stack([0 * x, P[:, 1], P[:, 2] - f(x, .5 + 0 * t)[:, 2]], 1)).sum(1, keepdims=True)); P = P + n * s * (np.broadcast_to(off, sh).ravel()[:, None] if np.ndim(off) else off)
    P = P * [1, side, 1]; return P.reshape(sh + (3,))


def tz(x, z):
    """t of the point at height z on the side"""
    i = int(np.interp(x, _XS, np.arange(len(_XS)))); return float(np.interp(z, _TB[i, :, 1], np.linspace(0, 1, 201)))


# ---------------------------------------------------------------- the crash
def _g(x, c, s): return np.exp(-((x - c) / s) ** 2)


def crash(V):
    """airframe, intact -> as it lies"""
    V = np.asarray(V, float).copy(); x, y, z = V.T; s = np.sign(y); n = [fbm(x * .022, y * .022, z * .022 + 9 * k, 3, seed=61 + k) for k in range(3)]; cab = sstep(-120, -50, x)
    low = sstep(38, 12, z) * sstep(-150, -70, x); dz = low * (5.5 * fbm(x * .03, y * .035, 0 * x, 3, seed=70) + 3.0 * np.sin(x * .085)); y2 = y * (1 + .055 * _g(z, 24, 9) * cab)
    roof = sstep(62, 118, z); sag = 17 * _g(x, 52, 62) * (.45 + .55 * _g(y, 6, 42)) + 7 * _g(x, 150, 34) * sstep(60, -40, y); dz = dz - roof * sag
    dx = -5.5 * roof * _g(x, 150, 70) - 7 * sstep(215, 250, x) * _g(z, 76, 18) * sstep(-30, 20, y)
    mid = np.sin(np.pi * np.clip((z - 34) / 74, 0, 1)); y2 = y2 + s * mid * (6.5 * _g(x, 99, 16) * np.where(s > 0, 1, -.7) + 4.5 * _g(x, -64, 20) * np.where(s > 0, -1, .6)) * (np.abs(y) > 40)
    fold = 2.6 * sstep(196, 225, x) * (np.abs((fbm(x * .035, y * .035, z * .035, 2, seed=77)) * 2) - .5); dx = dx + fold; dz = dz - .8 * fold; amp = 1.4 + 1.6 * cab; return np.stack([x + dx + .6 * amp * n[0], y2 + amp * n[1] * sstep(4, 20, np.abs(y)), z + dz + amp * n[2]], 1)


CREASE = -226.0


def boom_bend(V):
    """aft of the crease the boom droops and swings to the right; the crease itself is folded in"""
    V = np.asarray(V, float).copy(); d = V[:, 0] - CREASE; k = sstep(7, -7, d); a = np.radians(-1.9); b = np.radians(-2.6); c = np.array([CREASE, 0, 66.0]); q = V - c; Rz = geo.rot('z', -2.6); Ry = geo.rot('y', -2.4); w = q @ (Rz @ Ry).T; V = V + (w - q) * k[:, None] * 1.0
    f = _g(d, 0, 6.5); c2 = V[:, 2] - 88; low = sstep(8, -20, c2); V[:, 2] += f * low * 7.0; V[:, 1] *= 1 + f * (.16 * low - .10 * _g(c2, 4, 12)); V[:, 2] += _g(d, 13, 6) * low * -2.4 + _g(d, -13, 6) * low * -2.0; return V


POSE = geo.rot('x', -2.6) @ geo.rot('y', .7) @ geo.rot('z', 1.1)


def pose(V): return (np.asarray(V, float) - [0, 0, 14]) @ POSE.T + [0, 0, 11.0]


# ---------------------------------------------------------------- skin
#          x at t 0, .37, .72, 1
ILINES = [(264.6,) * 4, (263.4,) * 4, (260,) * 4, (254.5,) * 4, (247,) * 4, (237,) * 4, (226, 226, 225, 226), (215, 215, 212, 217), (206, 205, 200, 209), (192, 191, 188, 196), (176, 176, 174, 181), (161, 161, 159, 166), (149,) * 4, (132,) * 4, (116,) * 4, (104,) * 4, (94,) * 4,
          (83,) * 4, (71,) * 4, (59,) * 4, (47,) * 4, (35,) * 4, (23,) * 4, (11,) * 4, (-1,) * 4, (-13,) * 4, (-25,) * 4, (-37,) * 4, (-50,) * 4, (-62,) * 4, (-77,) * 4, (-93,) * 4, (-109,) * 4, (-125,) * 4, (-141,) * 4, (-157,) * 4, (-173,) * 4, (-189,) * 4]
TROW = np.array([0, .14, .26, .315, .37, .43, .50, .56, .62, .665, .70, .74, .775, .81, .845, .88, .915, .95, .982, 1.0])
IL = {k: i for i, k in enumerate(int(q[1]) for q in ILINES)}          # by x at the sill
JR = {round(float(t), 3): j for j, t in enumerate(TROW)}


def _shell(K):
    """outer skin and liner of the fuselage, both sides, with the openings of the machine and those of the fire"""
    from scipy.ndimage import map_coordinates
    X0 = np.array([np.interp(TROW, [0, .37, .72, 1], q) for q in ILINES]); T0 = np.repeat(TROW[None], len(ILINES), 0); n, m = X0.shape; J = lambda t: JR[t]
    ribs = np.arange(-180, 260, 21.0)
    lines = [dict(ax='x', at=ribs[::2], al='v', st='lap', rng=[('x', -300, 205)]), dict(ax='x', at=ribs[1::2], al='v', st='rivet', sp=2.4), dict(ax='v', at=[22, 66, 128, 168], al='x', st='lap', sp=2.8), dict(ax='v', at=[44, 88, 148], al='x', st='rivet', sp=2.8)]
    hat = {1: [dict(ax='xz', c=(-98, 48), s=(11, 8)), dict(ax='xz', c=(-128, 84), s=(9, 8)), dict(ax='yz', c=(0, 48), s=(17, 11), r=5, rng=[('x', 235, 300)])], -1: [dict(ax='xz', c=(-96, 60), s=(6, 6), r=6), dict(ax='xz', c=(-126, 76), s=(12, 9)), dict(ax='xz', c=(-84, 34), s=(8, 5)), dict(ax='yz', c=(0, 48), s=(17, 11), r=5, rng=[('x', 235, 300)])]}
    out = {}
    for side in (1, -1):
        rr = np.random.RandomState(11 + side); X, T = X0.copy(), T0.copy(); mk = np.ones((n - 1, m - 1), bool); curl = np.zeros((n, m))
        def cut(i0, i1, j0, j1, rag=0.0, sides='fatb'):
            """open cells i0..i1, j0..j1; rag: how far the fire ate the edges (f front, a aft, t top, b bottom)"""
            mk[i0:i1, j0:j1] = False
            if rag:
                for i in range(i0, i1 + 1):
                    for j, k, sg in ((j0, 'b', -1), (j1, 't', 1)):
                        if k in sides and 0 < j < m - 1: T[i, j] += sg * rag * .0035 * rr.uniform(.1, 1); curl[i, j] += rag * .32 * rr.normal(0, 1)
                for j in range(j0, j1 + 1):
                    for i, k, sg in ((i0, 'f', 1), (i1, 'a', -1)):
                        if k in sides: X[i, j] += sg * rag * rr.uniform(.05, .85); curl[i, j] += rag * .30 * rr.normal(0, 1)
                for i, si in ((i0, 1), (i1, -1)):                          # the corners burn last
                    for j, sj in ((j0, 1), (j1, -1)):
                        if j < m - 1: a = rr.uniform(.35, .6); X[i, j] += a * (X[i + si, j] - X[i, j]); T[i, j] += a * (T[i, j + sj] - T[i, j])
        W0, W1, D0, D1, C0, C1 = IL[205], IL[161], IL[205], IL[104], IL[94], IL[-62]
        cut(W0, W1, J(.74), J(.982)); cut(D0, D1, J(.37), J(.70)); cut(C0, C1, J(.37), J(.74))
        burn = [(IL[149], IL[116], J(.81), J(.95), .55, .74, .97, .1, .5), (IL[247], IL[215], J(.14), J(.315), .8, .84, 1.0, .1, .4)]                    # greenhouse pane over the pilot, chin window
        if side > 0: cut(IL[83], IL[-1], J(.775), J(1.0), 9, 'fab'); burn += [(IL[-77], IL[-125], J(.56), J(.81), .8, .45, 1.0, .35, 2.2), (IL[237], IL[215], J(.43), J(.62), .9, .3, .9, .4, 1.6), (IL[-13], IL[-50], J(.81), J(.95), .9, .4, 1.0, .4, 2.0)]
        else: cut(IL[71], IL[11], J(.88), J(1.0), 9, 'fab'); burn += [(IL[-13], IL[-50], J(.81), J(.95), .9, .45, 1.0, .35, 2.2), (IL[176], IL[149], J(.14), J(.315), .9, .4, 1., .4, 1.6), (IL[-141], IL[-173], J(.50), J(.665), .9, .35, .9, .4, 1.6), (IL[254], IL[226], J(.62), J(.81), .9, .4, .95, .4, 1.6)]
        for b in burn: mk[b[0]:b[1], b[2]:b[3]] = False
        X[:, -1] = X[:, -1] if side > 0 else out['crown'][0]; curl[:, -1] = curl[:, -1] if side > 0 else out['crown'][1]
        if side > 0: out['crown'] = (X[:, -1].copy(), curl[:, -1].copy())
        P = surf(X, T, side, curl); Q = surf(X, T, side, curl - 3.0); P[:, [0, -1], 1] = 0; Q[:, [0, -1], 1] = 0; Q[0] = Q[1].mean(0); wear = [(209, 40, 88, 18, .5), (-62, 57, 34, 30, .5)]
        p = K.part(seed=side + 3, lines=lines, hatches=hat[side], wear=wear); q = K.part(seed=side + 5); ax = ('a', (0, 0, 60), (1, 0, 60)); sg = 1
        full = mk.copy()                                                        # the farthest LOD keeps the machine's own openings only
        for b in burn: full[b[0]:b[1], b[2]:b[3]] = True
        it = K.grid(P, 'skin', p, out=ax, mask=mk, mask_low=full, fill_lod=3, crease=44, sg=out.setdefault('sg', K.sg())); im = mk.copy(); im[IL[-109]:] = False; im[:3] = False; im[IL[47 if side > 0 else 149]:, :3] = False          # (nothing under the floor, except beside the burnt hole)
        ii = K.grid(Q, 'inner', q, out=ax, mask=im, mask_low=im, crease=44, atlas='int', chart=out.get('ich'), sg=out.setdefault('sgi', K.sg()), lod=2); ii['flip'] ^= True; out['ich'] = ii['chart']
        out['rim'] = out['rim'] if 'rim' in out else K.chart(120, 3, 'edge'); rims(K, P, Q, full, p, out['rim'], outer=False)          # skin closed to liner round every hole
        S = lambda a, b, X=X, T=T, side=side: surf(map_coordinates(X, [np.ravel(a), np.ravel(b)], order=1, mode='nearest').reshape(np.shape(a)), map_coordinates(T, [np.ravel(a), np.ravel(b)], order=1, mode='nearest').reshape(np.shape(a)), side)
        for k, (i0, i1, j0, j1, r_, lo, hi, sp, cu) in enumerate(burn): pane(K, it, S, i0, i1, j0, j1, p, inset=(.06, .06), r=r_, m=6, inner=ii if i0 < IL[-93] else None, inner_off=.35, frame=False, open_=True, jag=melted(24, 50 + k + 10 * (side > 0), max(lo, .52), hi), curl=cu * .5, mirror=False, lod=2)
        out[side] = (P, Q, mk, it)
    return out


def melted(n, seed, lo, hi):
    """radius factors of a hole the fire ate: scalloped, a few drawn-out tongues; n + 1 values, closed"""
    r = np.random.RandomState(seed); a = np.linspace(0, 2 * np.pi, n + 1); k = sum(np.sin(a * f + r.uniform(0, 6.3)) * w for f, w in ((2, .5), (3, .45), (5, .4), (8, .3))); k = (k - k.min()) / np.ptp(k) + np.r_[r.uniform(-.10, .10, n), 0]; k[-1] = k[0]; return lo + (hi - lo) * np.clip(k, 0, 1)


def rims(K, P, Q, mk, part, chart, outer=True, lod=1, mat='edge'):
    """close the front P to the back Q along every edge of the mask (and of the sheet itself)"""
    n, m = mk.shape; F = np.pad(mk, 1); it = None
    for i in range(n + 1):
        for j in range(m):
            a, b = F[i, j + 1], F[i + 1, j + 1]
            if a != b and (outer or 0 < i < n): d = P[max(i - 1, 0), j] - P[i, j] if b and i else P[min(i + 1, n), j] - P[i, j] if i < n else P[i, j] - P[i - 1, j]; d = d if i else P[0, j] - P[1, j]; K.grid(np.stack([P[i, j:j + 2], Q[i, j:j + 2]], 1), mat, part, T=np.array([[[j / m, 0], [j / m, 1]], [[(j + 1) / m, 0], [(j + 1) / m, 1]]]), chart=chart, out=d, lod=lod)
    for j in range(m + 1):
        for i in range(n):
            a, b = F[i + 1, j], F[i + 1, j + 1]
            if a != b and (outer or 0 < j < m): d = P[i, min(j + 1, m)] - P[i, max(j - 1, 0)]; d = d if a else -d; K.grid(np.stack([P[i:i + 2, j], Q[i:i + 2, j]], 1), mat, part, T=np.array([[[i / n, 0], [i / n, 1]], [[(i + 1) / n, 0], [(i + 1) / n, 1]]]), chart=chart, out=d, lod=lod)


def msheet(K, P, mk, mat, part, th, out, lod=3, back=None, atlas=None):
    """thin plate with missing cells: front, back and all edges"""
    P = np.asarray(P, float); N = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)); N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-9; a = K.grid(P, mat, part, out=out, mask=mk, mask_low=mk, lod=lod, atlas=atlas); Q = P - (-N if a['flip'] else N) * th
    b = K.grid(Q, back or mat, part, T=a['T'], chart=None if back else a['chart'], mask=mk, mask_low=mk, lod=min(lod, 2), atlas='int' if back else atlas); b['flip'] = not a['flip']; rims(K, P, Q, mk, part, K.chart(60, 1.5, 'edge')); return a


def follow(K, x, t0, t1, side, w, dep, mat, part, off=-3.0, n=9, **kw):
    """frame segment along the girth, standing inward from the liner"""
    t = np.linspace(t0, t1, n); P = surf(np.full(n, float(x)), t, side, off); I = surf(np.full(n, float(x)), t, side, off - 1) - P; kw.setdefault('sides', 'tlr'); kw.setdefault('ends', False); return K.strap(P, w, dep, mat, part, up=I, atlas='int', **kw)


def stringer(K, t, x0, x1, side, w, dep, mat, part, off=-3.0, n=7, **kw):
    x = np.linspace(x0, x1, n); tt = np.full(n, t); P = surf(x, tt, side, off); I = surf(x, tt, side, off - 1) - P; kw.setdefault('sides', 'tlr'); kw.setdefault('ends', False); return K.strap(P, w, dep, mat, part, up=I, atlas='int', **kw)


def floor_grid():
    """rows x of the cabin floor, columns as shares of its half width, and its points: cratered ash over the honeycomb"""
    X = np.r_[216, np.linspace(204, -40, 14), -62.]; Y = np.linspace(-1, 1, 13); G = np.zeros((len(X), 13, 3))
    for i, x in enumerate(X):
        k = _TB[int(np.interp(x, _XS, np.arange(len(_XS))))][:101]; G[i, :, 0] = x; G[i, :, 1] = Y * (float(np.interp(FLOOR, k[:, 1], k[:, 0])) - 2.6)
    a = fbm(G[..., 0] * .035, G[..., 1] * .035, 0 * G[..., 0], 3, seed=81); G[..., 2] = FLOOR + np.clip(a * 5 + 1.4, 0, 5) * (np.abs(Y) < .99) * sstep(214, 195, G[..., 0]); return X, Y, G


def on_floor(x, y, _c=[]):
    """height of the drawn floor triangles at the points x, y"""
    if not _c: _c.append(floor_grid())
    X, _, G = _c[0]; x, y = np.clip(x, -61.9, 215.9), np.asarray(y, float); i = np.clip(np.searchsorted(-X, -x, side='right') - 1, 0, len(X) - 2); u = (X[i] - x) / (X[i] - X[i + 1]); w = lerp(G[i, -1, 1], G[i + 1, -1, 1], u); q = np.clip((y / w + 1) * 6, 0, 11.999); j = q.astype(int); v = q - j; a, b, c, d = G[i, j, 2], G[i + 1, j, 2], G[i + 1, j + 1, 2], G[i, j + 1, 2]; return np.where(u > v, a + (b - a) * u + (c - b) * v, a + (d - a) * v + (c - d) * u)


def _structure(K):
    """what the fire left of the roof, the lower frames, floor, bulkheads and the transmission's box"""
    p = K.part(seed=20); rr = np.random.RandomState(5)
    # two roof beams from the windscreen to the engine deck, cross frames, stringers over the holes
    for s in (-1, 1):
        L.ibeam(K, (158, s * 22, 113.5), (99, s * 22, 115.5), 7, 4.2, 'beam', p, t=.7, atlas='int', lod=2); L.ibeam(K, (99, s * 22, 115), (-60, s * 22, 115), 8.5, 4.6, 'beam', p, t=.7, atlas='int', lod=2)
    fr = [158, 130, 99, 77, 56, 35, 14, -7, -49]
    for k, x in enumerate(fr):
        for s in (-1, 1): follow(K, x, .75, 1.0, s, 2.6 if x != 99 else 6, 3.6, 'beam', p, off=-2.6, n=6, lod=1 if k % 2 else 2)
    for t in (.80, .855, .925):
        for s in (-1, 1): stringer(K, t, 92, -20, s, 1.5, 1.6, 'beam', p, off=-1.2, n=6, lod=1)
    for s in (-1, 1):
        follow(K, 99, .375, .75, s, 6.4, 3.0, 'beam', p, n=7, lod=2); stringer(K, .72, 204, 162, s, 4.4, 2.6, 'beam', p, n=6, lod=2); follow(K, -57.2, .375, .75, s, 2.6, 3.4, 'beam', p, n=6, lod=1)
    V = surf(np.linspace(206, 164, 7), np.full(7, 1.0), 1, -3.0); V[:, 1] = 0; K.strap(V, 3.4, 2.6, 'beam', p, up=(-.6, 0, -.8), sides='tlr', ends=False, atlas='int', lod=2)
    for s in (-1, 1):                                                   # lower frames of the cockpit, door sill, header tracks
        for x in (214, 236): follow(K, x, .16, .70, s, 2.2, 3, 'beam', p, n=8, lod=1)
        stringer(K, .745, 156, -60, s, 3, 2.6, 'beam', p, n=10, lod=1)
        P = surf(np.linspace(96, -150, 9), np.full(9, .758), s, .1); K.strap(P, 2.2, 1.5, 'beamo', p, up=surf(np.linspace(96, -150, 9), np.full(9, .758), s, 1.) - surf(np.linspace(96, -150, 9), np.full(9, .758), s, 0.), lod=3)          # the cargo door's upper track
    # floor: cratered ash over the honeycomb, a burnt hole down to the belly beams
    X, Y, G = floor_grid(); mk = np.ones((len(X) - 1, 12), bool); mk[6:8, 8:10] = False; mk[7, 7] = False
    f = K.part(seed=21, **FLOORP); fl = K.grid(G, 'floor', f, out=(0, 0, 1), atlas='int', mask=mk, mask_low=np.ones_like(mk), fill_lod=1, hard_i=range(len(X)), lod=1); K.grid(G, 'floor', f, T=fl['T'], chart=fl['chart'], out=(0, 0, 1), minlod=2); g = G[5:10, 6:12].copy(); g[..., 2] = FLOOR - 9; K.grid(g, 'inner', f, out=(0, 0, 1), atlas='int', lod=0)
    for s in (-1, 1):                                                   # its long edges turn down behind the door sill, so that no light comes through; deeper from afar, where the sill has no thickness
        ch = None
        for a, b, l0, l1 in (((.7, -2.0), (-2.2, -4.6), 0, 1), ((1.7, -2.2), (-5.0, -6.5), 2, 3)): e = G[:, 0 if s < 0 else -1]; P = np.stack([e + [0, s * -1.4, -.8], e] + [e + [0, s * y, z] for y, z in (a, b)], 1); ch = K.grid(P, 'floor', f, out=(0, s, 0), atlas='int', chart=ch, minlod=l0, lod=l1, hard_i=range(len(X)) if l1 < 2 else (), hard_j=(1, 2))['chart']
    for y in (12, 26): K.strap([(118, y, FLOOR - 9), (56, y, FLOOR - 9)], 1.6, 8.0, 'beam', p, atlas='int', lod=0)
    for x in (103, 90): K.strap([(x, 6, FLOOR - 9), (x, 44, FLOOR - 9)], 1.4, 7.4, 'beam', p, atlas='int', lod=0)
    # aft bulkhead with its stiffeners, and the box the transmission stands in, its front panels burnt out
    yy = np.linspace(-1, 1, 9); B = np.zeros((9, 5, 3)); zz = np.linspace(FLOOR, 119, 5)
    for j, z in enumerate(zz): w = np.interp(z, _TB[int(np.interp(-61, _XS, np.arange(len(_XS))))][:, 1], _TB[int(np.interp(-61, _XS, np.arange(len(_XS))))][:, 0]) - 2.7; B[:, j] = np.stack([np.full(9, -61.0), yy * (w + 1.2 * (np.abs(yy) > .99)), np.full(9, z)], 1)
    q = K.part(seed=22, lines=[dict(ax='y', at=np.arange(-50, 51, 12.5), al='z', st='rivet', sp=2.6), dict(ax='z', at=[60, 86], al='y', st='lap', sp=2.6)]); mb = np.ones((8, 4), bool); mb[2:6, 1:3] = False; K.grid(B, 'inner', q, out=(1, 0, 0), atlas='int', mask=mb, mask_low=np.ones_like(mb), fill_lod=1); K.grid(B - [1.6, 0, 0], 'inner', q, out=(-1, 0, 0), atlas='int', lod=2)
    for y in (-46, 46): K.strap([(-60.8, y, 36), (-60.8, y, 112)], 2, 2, 'beam', p, up=(1, 0, 0), atlas='int', lod=1)
    x0, x1, w = -60, -2, 21
    for s in (-1, 1):
        for x in (x0 + 2, (x0 + x1) / 2, x1): K.strap([(x, s * w, FLOOR), (x, s * w, 112)], 3.2, 3.2, 'beam', p, up=(0, -s, 0), sides='tblr', atlas='int', lod=2)
        for z in (62, 88, 109): K.strap([(x0 + .2, s * (w + .3), z), (x1 + 1, s * (w + .3), z)], 2.6, 2.4, 'beam', p, up=(0, -s, 0), sides='tblr', atlas='int', lod=1)
        K.tube([(x0 + 3, s * (w - 1.6), 40), (-31, s * (w - 1.6), 86)], 1.1, 'beam', p, sides=6, caps=False, atlas='int', lod=1); K.tube([(-31, s * (w - 1.6), 86), (x1, s * (w - 1.6), 40)], 1.1, 'beam', p, sides=6, caps=False, atlas='int', lod=1)
        h = 40 if s > 0 else 66; e = np.linspace(x0 + 1, x1 - 1, 7); z = FLOOR + h + 6 * rr.normal(0, 1, 7); K.sheet(np.array([[[a, s * (w + 1.2), FLOOR], [a, s * (w + 2.0 + .7 * np.sin(a * .2)), (FLOOR + b) / 2], [a + rr.normal(0, 1), s * (w + 1.9 + 1.6 * rr.normal()), b]] for a, b in zip(e, z)]), 'inner', q, th=.5, out=(0, s, 0), atlas='int', lod=2)
    for z in (62, 109): K.strap([(x1, -w, z), (x1, w, z)], 2.8, 2.4, 'beam', p, up=(-1, 0, 0), sides='tblr', atlas='int', lod=1)
    e = np.linspace(-w, w, 6); K.sheet(np.array([[[x1 + 1.2, a, FLOOR], [x1 + 2 + rr.normal(0, .5), a, 48], [x1 + 1.6 + 2 * rr.normal(), a, 60 + 5 * rr.normal()]] for a in e]), 'inner', q, th=.5, out=(1, 0, 0), atlas='int', lod=2)
    # honeycomb of the roof panels hanging in rags
    for k, (x, y, w_, h, a) in enumerate(((62, 34, 24, 15, 20), (24, 38, 20, 22, -15), (40, -20, 22, 13, 70), (84, 8, 26, 12, 95), (6, 14, 16, 20, 30), (120, -30, 20, 14, 10))):
        u, v = np.meshgrid(np.linspace(-.5, .5, 5), np.linspace(0, 1, 4), indexing='ij'); d = np.array([np.cos(np.radians(a)), np.sin(np.radians(a)), 0]); o = np.array([-d[1], d[0], 0]); l = h * (1 - .45 * rr.rand(5))[:, None]; Q = np.array([x, y, 119.4 - 11.0 * (abs(y) / 57.6) ** 3.4 * 2.2]) + d * (u * w_ * (1 - .2 * v))[..., None] + o * (6 * v * v + 1.5 * np.sin(6 * u + k) * v)[..., None] - np.array([0, 0, 1.]) * (l * v)[..., None]; K.sheet(Q, 'rag', p, th=.3, edge=False, atlas='int', lod=1)


# ---------------------------------------------------------------- cockpit and cabin fittings
WING = np.array([(-14, 12.), (6.5, 12), (9, 14.5), (9, 26), (6.5, 31), (-7, 41.5), (-13.4, 41.5), (-15, 39.5), (-15, 13.5)])          # outline x, z of a seat's armour plate


def _seat(K, p, o, yaw, armour):
    """pilot's seat: tube frame on its rails, wires where the net was, the pan burnt through; one kept its armoured side"""
    m0 = K.mark()
    for s in (-1, 1):
        K.box((-14, s * 8.6 - 1, -1.5), (14, s * 8.6 + 1, 2.2), 'beam', p, lod=1, atlas='int'); K.tube([(12, s * 10, 2), (11, s * 11, 15), (10, s * 12, 19), (-10, s * 12, 17), (-15, s * 11.6, 36), (-19, s * 9.4, 56)], 1.0, 'rust', p, sides=6, caps=False, lod=1, atlas='int'); K.tube([(-9, s * 10, 2), (-10, s * 12, 17)], .9, 'rust', p, sides=5, caps=False, lod=1, atlas='int'); K.tube([(12, s * 10, 3), (-10, s * 12, 16)], .7, 'rust', p, sides=5, caps=False, lod=0, atlas='int')
    for a, b, z0, z1 in ((10, 10, 19, 19), (-10, -10, 17, 17), (-19, -19, 56, 56), (-15.4, -15.4, 38, 38)): K.tube([(a, -12 if a > -19 else -9.4, z0), (a, 12 if a > -19 else 9.4, z1)], .9, 'rust', p, sides=6, caps=False, lod=1, atlas='int')
    for k in range(1 if not armour else 4, 5): z = 24 + 6.6 * k; x = -11.6 - .21 * (z - 20); w = 11.6 - .05 * (z - 30); K.tube([(x, -w, z), (x - 1.6, 0, z - 1.2), (x, w, z)], .28, 'rust', p, sides=3, caps=False, lod=0, atlas='int')
    u, v = np.meshgrid(np.linspace(-1, 1, 5), np.linspace(0, 1, 4), indexing='ij'); h = 15 + 14 * armour + (4.5 * np.sin(np.linspace(0, 4, 5) + o[1]) + 1.2 * np.random.RandomState(int(o[1]) + 90).normal(0, 1, 5))[:, None]; K.sheet(np.stack([-13.4 - .2 * v * h + 2.2 * u ** 2, u * 10.6, 19 + v * h], -1), 'rust', p, th=.7, out=(1, 0, 0), atlas='int', lod=2); K.sheet(np.stack([-12 + 20 * v + 0 * u, u * 10.6, 17.2 - 1.8 * (1 - u ** 2) + .1 * (20 * v - 12)], -1)[:, :3 if armour else 4], 'rust', p, th=.5, out=(0, 0, 1), atlas='int', lod=1)
    for s in (-1, 1): K.tube([(11, s * 10.4, -1), (9, s * 11, 17)], 1.0, 'rust', p, sides=3, caps=False, minlod=2, lod=2, atlas='int'); K.tube([(-9, s * 10.4, -1), (-13, s * 11.6, 30), (-19, s * 9.4, 56)], 1.0, 'rust', p, sides=3, caps=False, minlod=2, lod=2, atlas='int')      # posts for the far view
    q = WING[:, None] + (WING.mean(0) - WING[:, None]) * np.array([.07, 0, 0, .07])[None, :, None]; n = len(WING)
    for sd in (1, -1) if armour else ():                                    # armoured side plates with bevelled edges
        P = np.stack([q[..., 0], sd * (13.4 + .5 * np.sin(q[..., 1] * .12) + np.array([.75, .4, -.4, -.75])), q[..., 1]], -1); sg = K.sg(); K.grid(P[np.r_[:n, 0]], 'rust', p, out=('a', (*P.mean((0, 1))[:2] * [1, 0], 27), (*P.mean((0, 1))[:2] * [1, 0] + [0, 1], 27)), sg=sg, atlas='int', lod=2)
        for k, o_ in ((0, sd), (3, -sd)): K.raw(P[:, k], geo.ear_clip(WING), (WING - WING.min(0)) / np.ptp(WING, 0), 'armour', p, tuple(np.ptp(WING, 0)), out=(0, o_, 0), sg=sg, atlas='int', lod=2, dens=1.5)
    K.xform(m0, geo.rot('z', yaw), o)


# instruments as (y + 35, height, radius) on the panel: two flight groups of six, engine gauges between them, clocks and radio compasses above
DIALS = [(u0 + 8.0 * i, v, 3.3) for u0 in (5.4, 48.6) for v in (17.4, 9.2) for i in range(3)] + [(28.2 + 4.6 * i, 3.6 + 5.0 * j, 1.95) for j in range(3) for i in range(4)] + [(u, 24.0, 1.55) for u in (9.4, 17.4, 52.6, 60.6)] + [(u, 3.4, .55) for u in (3.6, 6.2, 8.8, 14, 16.6, 19.2, 50.8, 53.4, 56, 61.2, 63.8, 66.4)]


def _cockpit(K):
    p = K.part(seed=30); rr = np.random.RandomState(9)
    _seat(K, p, (128, 26, FLOOR), 4, True); _seat(K, p, (126, -26, FLOOR), -7, False)
    # instrument panel: burnt-out dial holes, glare shield warped over it; pedestal with its radios; pedals, cyclics, collective
    q = K.part(seed=31, dials=DIALS, strip=(26.5, 20.6, 17, 4.4)); m0 = K.mark(); K.box((-1.6, -35, 0), (1.6, 35, 27), 'panel', q, bev=.5, lod=2, atlas='int', dens=1.7); th = np.linspace(0, 2 * np.pi, 12)[:, None]
    for i, (a, b, r) in enumerate(DIALS[:12]):                               # cases of the flight instruments; two fell out
        if i not in (3, 8): R_ = r * np.array([1.13, .98, .85]); K.grid(np.stack([-1.6 - np.array([-.05, .95, 0]) + 0 * th, a - 35 + R_ * np.cos(th), b + R_ * np.sin(th)], -1), 'dialring', q, out=(-1, 0, 0), atlas='int', lod=0)
    for k in range(6): a, b = rr.uniform(-32, 32), rr.uniform(4, 24); y1, z1 = a + rr.normal(0, 3), b - 5 * rr.rand() - 5; K.tube([(1.6, a, b), (4.2, a + .2 * (y1 - a), b - .2), (6.4, a + .6 * (y1 - a), b - 2.5), (7.2, y1, z1)], .32, 'black', p, sides=3, caps=False, lod=0, atlas='int')
    K.xform(m0, geo.rot('y', -10), (193, 0, 60)); U = np.linspace(-1, 1, 13); gs = np.array([[[x - 3 * abs(u) ** 3, u * 36, 89.5 - 10 * abs(u) ** 3 - (x < 190) * (2.2 + 1.6 * np.sin(u * 9)) - .2 * (x - 190) - 5 * _g(u, .42, .2) * (x < 200)] for x in (183.5, 189, 197, 206)] for u in U]); gs[:, 0, 0] += rr.uniform(-1, 3.5, 13); gm = np.ones((12, 3), bool); gm[8:10, 0] = False; gm[8, 1] = False; gm[1, 0] = False; msheet(K, gs, gm, 'beam', p, .5, (0, 0, 1), lod=2, atlas='int')
    K.box((146, -9, FLOOR), (190, 9, FLOOR + 22), 'panel', K.part(seed=32, dials=[]), bev=.8, lod=2, atlas='int', skip='-z', taper=lambda Q: Q + np.stack([0 * Q[..., 0], 0 * Q[..., 0], (Q[..., 0] - 168) * .22 * (Q[..., 2] > 45)], -1))
    rad = K.part(seed=34, radio=1)
    for k, (dx, dz, a) in enumerate(((0, 0, 0), (.3, 0, 0), (1.2, 1.0, 5), (0, 0, 0))): x = 151.4 + 9.6 * k; K.box((-4.5, -7.4, -1.2), (4.5, 7.4, .8), 'panel', rad, bev=.3, R=geo.rot('z', a * 1.4) @ geo.rot('y', -12.4 + a), t=(x + dx, 0, FLOOR + 22 + (x - 168) * .22 + dz), lod=0, atlas='int', skip='-z', dens=1.7)          # radio control boxes on the sloping console, one of them sprung
    for s in (-1, 1):
        y = s * 26; K.tube([(160, y, FLOOR - 1.5), (161, y + 1, FLOOR + 14), (156, y - 1, FLOOR + 24), (153, y - 2, FLOOR + 33)], [1.1, 1, .9, .8], 'rust', p, sides=6, lod=0, atlas='int', caps=False); K.tube([(127, y + 16.5, FLOOR - 1.5), (142, y + 17, FLOOR + 10), (149, y + 17, FLOOR + 12)], .9, 'rust', p, sides=5, lod=0, atlas='int')
        m1 = K.mark(); K.tube([(153.2, y - 2, FLOOR + 32.4), (152.2, y - 2, FLOOR + 34.6), (151.7, y - 2, FLOOR + 37.2), (152.4, y - 2, FLOOR + 39.4), (153.6, y - 2, FLOOR + 40.4)], [.95, 1.15, 1.35, 1.45, .8], 'black', p, sides=6, lod=0, atlas='int'); fine(K, m1); K.lathe([(3.4, -1.5), (2.9, 1.2), (1.2, 4.2)], 'black', p, (160, y, on_floor(160., y)), (0, 0, 1), sides=8, out=('c', (160, y, FLOOR)), lod=0, atlas='int')
        for d in (-6, 6):                                                       # pedals: ribbed plates, curved to the foot, on two arms and a cross bar
            v = np.linspace(-1, 1, 4); P = np.stack([np.tile(188.2 + .9 * v + 1.1 * v * v + .1 * d * s, (2, 1)), y + d + np.array([[2.7], [-2.7]]) + 0 * v, np.tile(FLOOR + 12 + 2.2 * v, (2, 1))], -1); K.sheet(P, 'pedal', p, th=.45, out=(-1, 0, .2), lod=0, atlas='int')
            for e in (-1.5, 1.5): K.tube([(191, y + d + e, FLOOR - 1), (189, y + d + e, FLOOR + 12)], .5, 'rust', p, sides=4, caps=False, lod=0, atlas='int')
    # troop seats: bent tubes of the benches round the transmission box and one across the front of it
    def bench(o, yaw, w, dz):
        m0 = K.mark(); n = 4; k0 = rr.uniform(0, 6); g = lambda x, y, z: np.array([x, y + .8 * np.sin(x * .11 + k0 + z), z + .7 * np.sin(x * .16 + k0 + y) - dz * np.sin(np.pi * x / w) * (z < 30) * (.4 + .035 * y)])
        for y, z in ((0, 17), (17, 16), (0, 40)): K.tube([g(x, y, z) for x in w * np.array([0, .125, .375, .625, .875, 1])], .85, 'beamr', p, sides=5, caps=False, lod=1, atlas='int')
        for i in range(n):
            x = w * (i + .5) / n; a, b, c = g(x, 0, 40), g(x, 0, 17), g(x, 17, 16); l = int(i in (0, n - 1)); K.tube([c, [x + rr.normal(0, 1.5), 15 + rr.normal(0, 1), -1.5]], .75, 'beamr', p, sides=4, caps=False, lod=l, atlas='int'); K.tube([a + [0, 0, .9], b, [x, 1, -1.5]], .75, 'beamr', p, sides=4, caps=False, lod=l, atlas='int'); K.tube([b, (b + c) / 2 - [0, 0, 1.6], c], .35, 'rust', p, sides=3, caps=False, lod=0, atlas='int')
        K.xform(m0, geo.rot('z', yaw), o)
    bench((3, 46, FLOOR), -90, 92, 5); bench((-58, 24, FLOOR), 0, 52, 3); bench((-6, -24, FLOOR), 180, 52, 6)
    # molten aluminium run together on the floor and over the sill, magnesium ash
    a = K.part(seed=33, **FLOORP)
    def heap(x, y, r, m_, seed, n, prof, tongues):
        """round-lobed patch laid on the floor's own triangles; prof: [(share of the radius, height)] from the rim inwards"""
        rs = np.random.RandomState(seed); th = np.linspace(0, 2 * np.pi, n + 1); w = .74 + sum(k * np.sin(f * th + rs.uniform(0, 6.3)) for f, k in ((2, .17), (3, .13), (5, .06)))
        for t in rs.uniform(0, 6.3) + np.arange(tongues) * 2.6: w = w + rs.uniform(.35, .6) * np.exp(-(np.angle(np.exp(1j * (th - t))) / .34) ** 2)
        P = np.array([[[x + r * k * f * np.cos(b) * 1.25, y + r * k * f * np.sin(b), 0] for f, _ in prof] for b, k in zip(th, w)]); P[..., 2] = on_floor(P[..., 0], P[..., 1]) + np.array([z for _, z in prof]); P[-1] = P[0]; q = P[..., :2] - P[..., :2].min((0, 1)); e = np.ptp(P[..., :2], (0, 1))
        return K.grid(P, m_, a, out=(0, 0, 1), atlas='int', lod=1, crease=75, **(dict(T=q / e, wh=tuple(e)) if m_ == 'melt' else dict(dens=1.5)))
    m1 = K.mark()
    for k, (x, y, r, t) in enumerate(((60, -30, 15, 2), (22, 35, 14, 2), (93, -14, 10, 1))): heap(x, y, r, 'melt', 43 + k, 28, ((1, -.4), (.975, .7), (.86, 1.25), (0, .8)), t)
    fine(K, m1)
    for k, (x, y, r) in enumerate(((44, 6, 17), (150, 40, 12), (8, -42, 13))): heap(x, y, r, 'ash', 50 + k, 14, ((1, .04), (.72, .5), (.36, 1.7), (0, 2.3)), 0)
    for x, l in ((58, 15), (52, 22), (22, 12), (-20, 18)):
        s = -1 if x > 30 else 1; t = np.linspace(.375, .375 - l * .0062, 5); P = surf(np.full(5, float(x)), t, s, .5); P = np.vstack([P[0] - [0, s * 4, -1.2], P]); K.tube(P, [1.2, 1.8, 1.5, 1.2, 1.3, .4], 'meltx', a, sides=5, lod=1)


# ---------------------------------------------------------------- roof: transmission, engine, cowlings
def _machinery(K):
    p = K.part(seed=40, wear=[]); rr = np.random.RandomState(14); ez = 141.0
    K.box((-150, -29, DECK - 2.5), (-58, 29, DECK - .6), 'cowl', p, lod=2, skip='-z');
    for s in (-1, 1): K.strap([(-60, s * 27, DECK - 1), (-148, s * 25, DECK - 2)], 3, 3.4, 'beamo', p, lod=1)
    # T53: inlet housing, axial and centrifugal compressor casing, combustor, exhaust cone; the magnesium inlet housing is half gone
    e = K.part(seed=41); A = lambda prof, mat, **k: lath(K, prof, mat, e, (0, 0, ez), (-1, 0, 0), **{**dict(sides=14, lod=2), **k})
    A([(0, 58), (4, 58), (5, 60), (5, 66), (8.4, 68), (8.6, 72)], 'mago'); A([(8.0, 71), (9.6, 72), (9.6, 74), (8.6, 74.4), (8.6, 92), (9.8, 92.6), (9.8, 94.6), (12.6, 96), (13.4, 99), (13.4, 104), (12.8, 105), (14.0, 106), (14.0, 107.4), (13.2, 108), (13.2, 127), (13.9, 127.6), (13.9, 129.4), (12, 130.5), (11.2, 135), (10.6, 141)], 'steel')
    for k in range(4): x = -76 - 3.9 * k; A([(8.6, -x), (9.1, -x + .3), (9.1, -x + .9), (8.6, -x + 1.2)], 'steel', sides=10, lod=0)
    for s in (-1, 1):
        K.tube([(-80, s * 9, ez - 5), (-94, s * 13, ez - 6), (-104, s * 15.5, ez - 4), (-122, s * 15, ez - 3), (-126, s * 13, ez + 1)], .8, 'steel', e, sides=6, caps=False, lod=0); K.tube([(-68, s * 7, ez + 7), (-86, s * 10.6, ez + 4), (-100, s * 14.6, ez + 5), (-116, s * 14, ez + 7)], .55, 'steel', e, sides=5, caps=False, lod=0); K.tube([(-96, s * 12, ez - 6), (-92, s * 19, DECK)], 1.1, 'steel', e, sides=6, lod=1); K.tube([(-96, s * 12, ez - 6), (-104, s * 20, DECK)], 1.1, 'steel', e, sides=6, lod=0)
    m0 = K.mark(); K.lathe([(5, 0), (5, 9), (3.6, 10), (0, 10)], 'steel', e, (0, 0, 0), (0, 0, 1), sides=12, out=('c', (0, 0, 5)), lod=1); K.xform(m0, None, (-70, -13, DECK)); K.box((-90, 11, DECK - 1.4), (-76, 20, DECK + 10), 'steel', e, bev=1.2, lod=1, skip='-z'); K.box((-88, -21, DECK - 1.4), (-78, -12, DECK + 7), 'mago', e, bev=1.4, lod=1, skip='-z')
    # tailpipe with its flared, scalloped shroud
    pipe = lambda **k: lath(K, [(10.0, 0), (10.4, 1), (10.6, 26), (11.4, 32), (11.2, 32.2), (10.0, 26), (9.6, 1)], 'steelr', e, (-139, 0, ez), (-1, 0, .10), 20, crease=46, **k)
    pipe(lod=3, minlod=2, chart=pipe(lod=1, hard_i=range(0, 21, 2))['chart']); lath(K, [(3.0, -2), (4.6, 4), (3.6, 14), (0, 20)], 'steelr', e, (-139, 0, ez), (-1, 0, .10), 10, lod=1)
    for k in range(3): a = np.pi / 2 + k * 2 * np.pi / 3; K.strap([(-146, 4 * np.cos(a), ez + .8 + 4 * np.sin(a)), (-146, 10 * np.cos(a), ez + .8 + 10 * np.sin(a))], 3.4, .4, 'steelr', e, up=(0, -np.sin(a), np.cos(a)), lod=0)
    K.box((-120, -27, DECK - 9), (-60, 27, 156), 'cowl', p, lod=3, minlod=3, skip='-z', taper=lambda Q: Q * np.stack([1 + 0 * Q[..., 0], 1 - .35 * (Q[..., 2] > 150), 1 + 0 * Q[..., 0]], -1))      # the engine under its cowls, for the farthest LOD
    # exhaust fairing (aft cowl): a ring open below, crumpled on the right
    cp = K.part(seed=42, lines=[dict(ax='x', at=[-128, -104, -82], al='u', st='rivet', sp=2.4)], wear=[]); h = lambda u, w, z0, z1, n_=2.9: np.stack([w * np.sign(np.cos(u)) * np.abs(np.cos(u)) ** (2 / n_), z0 + (z1 - z0) * np.abs(np.sin(u)) ** (2 / n_)], -1)
    U = np.linspace(0, np.pi, 17); C = []
    for x, w, z1 in ((-118, 27, 160), (-130, 26, 159), (-142, 24, 157.5), (-154, 20, 155), (-161, 17.5, 153.6)): q = h(U, w, DECK - 1 - .06 * (-118 - x) * 2, z1); C.append(np.column_stack([np.full(17, x), q]))
    C = np.array(C); C[0, :, 0] += 6 * np.sin(U * 5.3) * np.sin(U * 2.1 + 1) + rr.uniform(-1.5, 1.5, 17); C[..., 2] -= 9 * _g(U, .75 * np.pi, .5)[None] * _g(C[..., 0], -128, 16); K.sheet(C, 'cowl', cp, th=.7, out=('c', (-140, 0, 130)), lod=3)
    # left engine cowl door, burnt along its upper edge; the right one hangs by a hinge down the side
    D = np.array([[[x, *h(np.array([u]), 29 - .02 * (-62 - x), DECK, 160)[0]] for u in np.linspace(.0, 1.05 + .16 * np.sin(x * .3) - .5 * _g(x, -96, 9), 8)] for x in np.linspace(-63, -115, 9)]); D[..., 1] += 2.2 * np.sin(D[..., 0] * .11) * sstep(DECK, 150, D[..., 2]); K.sheet(D, 'cowl', cp, th=.6, out=(0, 1, .4), lod=2)
    D = np.array([[[x + 5 * v, -29.5 - 21 * v - 9 * v * v * (1 + .3 * np.sin(x * .15)), DECK + 1.5 - 7 * v ** 2 - 22 * np.clip(v - .55, 0, 1) ** 1.0 * 1.3 + 1.5 * np.sin(x * .2) * v] for v in np.linspace(0, 1, 7)] for x in np.linspace(-68, -114, 7)]); K.sheet(D, 'cowl', K.part(seed=45, wear=[], lines=[dict(ax='u', at=[2, 23.5, 45], al='v', st='rivet', sp=2.2), dict(ax='v', at=[2, 30], al='u', st='rivet', sp=2.2)], hatches=[dict(ax='uv', c=(x, 14), s=(7.5, 8), r=3, sp=0, w=.3) for x in (12.5, 34.5)] + [dict(ax='uv', c=(x, 26.4), s=(3, 1.5), r=1.4, sp=0, w=.25) for x in (12.5, 34.5)]), th=.6, out=(0, 0, 1), lod=2)
    # transmission fairing: front half slumped, a hole melted through, the right side open to the gearbox
    F = []
    for x, w, z1 in ((36, 8, 131), (32, 16, 137), (24, 22.5, 143), (12, 26.5, 148), (-1, 28.4, 151), (-14, 29, 152.4), (-28, 29.4, 153.6), (-44, 29.5, 155), (-59, 29.5, 156)): q = h(U, w, DECK - 1, z1); F.append(np.column_stack([np.full(17, float(x)), q]))
    F = np.array(F); k = sstep(1.9, 2.9, U)[None] * sstep(6, -8, F[..., 0]); F[..., 2] = DECK + (F[..., 2] - DECK) * (1 - .22 * _g(F[..., 0], 14, 20)); mk = np.ones((8, 16), bool); mk[3:, 8:] = False; mk[3:7, 6:8] = False; mk[4:6, 3:6] = False; mk[1:3, 10:12] = False
    j = rr.normal(0, 1, F.shape); edge = np.zeros(F.shape[:2]); pm = np.pad(mk, 1, constant_values=True); c4 = pm[:-1, :-1].astype(int) + pm[1:, :-1] + pm[:-1, 1:] + pm[1:, 1:]; edge = ((c4 > 0) & (c4 < 4)) * 1.; F = F + j * edge[..., None] * [2.6, 1.6, 1.8]
    fp = K.part(seed=43, lines=[dict(ax='x', at=[-30, 10], al='u', st='lap', sp=2.4)], hatches=[dict(ax='xz', c=(-10, 136), s=(9, 6), r=2)]); msheet(K, F, mk, 'cowl', fp, .8, ('c', (-10, 0, 122)), back='inner')
    for x in (-59, -30): V = np.column_stack([np.full(13, float(x)), h(np.linspace(0, np.pi, 13), 28, DECK, 153.5)]); K.strap(V, 1.8, 1.6, 'beamo', p, up=V - [x, 0, 130], lod=1)


def _rotor(K):
    """gearbox, mast, hub and stabiliser bar: built upright about the mast, then leaned; the blades are laid in world space"""
    p = K.part(seed=50, wear=[]); m0 = K.mark(); A = lambda prof, mat, **k: lath(K, prof, mat, p, (0, 0, 0), (0, 0, 1), **{**dict(sides=14, lod=2), **k})
    A([(0, -46), (9, -45), (12, -40), (12.6, -30), (16, -26), (16.4, -14)], 'mago'); A([(16.4, -14), (18.2, -13.4), (18.2, -10), (16.8, -9), (16.8, -4), (18, -3.4), (18, -1), (15, 0), (12.6, 5), (9.4, 10), (8.2, 16), (8.4, 17), (8.4, 19), (4, 19.6)], 'mago'); K.box((-26, -5, -36), (-12, 5, -26), 'steel', p, bev=1.4, lod=1)
    for k in range(8): a = 2 * np.pi * k / 8; K.tube([(17.3 * np.cos(a), 17.3 * np.sin(a), -10.2), (17.3 * np.cos(a), 17.3 * np.sin(a), -8.4)], .8, 'steel', p, sides=4, lod=0)
    A([(3.4, 14), (3.4, 30), (3.8, 30.4), (3.8, 33), (3.4, 33.4), (3.4, 55)], 'steel', sides=12)
    A([(4, 23), (9.4, 23), (11.4, 24), (11.4, 26.4), (9.6, 27.6), (4, 28.4)], 'steel', lod=1, sides=13)                # swash plate
    for a in (20, 140, 255): c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); K.tube([(16 * c, 16 * s, -2), (11 * c, 11 * s, 24)], 1.0, 'steel', p, sides=6, lod=1); K.box((-1.4, -1.6, -1.8), (1.4, 1.6, 1.8), 'steel', p, R=geo.rot('z', a), t=(11.6 * c, 11.6 * s, 25), lod=0)
    for a, b, r in (((0, 0, -8), (0, 0, 14), 11), ((0, 0, 12), (0, 0, 57), 4)): K.tube([a, b], r, 'steel', p, sides=4, lod=3, minlod=3, caps=False)      # stand-ins for the farthest LOD
    # hub: yoke, trunnion, grips, drag braces, pitch horns and links, stabiliser bar
    hz = 56.4; m1 = K.mark(); K.box((-9, -6.6, -3.4), (9, 6.6, 3.4), 'steel', p, bev=1.4, lod=2); K.tube([(0, -8.8, 0), (0, 8.8, 0)], 3.0, 'steel', p, sides=12, lod=1); lath(K, [(4.4, 3), (4.6, 7), (3.2, 7.8), (2.2, 8), (2.2, 10.4), (0, 10.8)], 'steel', p, (0, 0, 0), (0, 0, 1), 12, lod=1)
    for s in (-1, 1):
        m2 = K.mark(); lath(K, [(0, 7), (4.6, 7.2), (5.2, 9), (5.2, 17), (4.4, 19), (0, 19)], 'steel', p, (0, 0, 0), (1, 0, 0), 12, lod=2); K.box((17, -6, -2.8), (37, 6, 2.8), 'steel', p, bev=1.1, lod=2); K.tube([(31, 0, -4.4), (31, 0, 4.8)], 1.8, 'steel', p, sides=10, lod=1); K.strap([(22, 5.5, 0), (21, 11, .4), (15, 13.5, .6)], 2.6, 1.9, 'steel', p, lod=1)
        K.tube([(15.2, 13.2, .4), (9, 9.6, -14), (6.2, 7.2, -31)], .8, 'steel', p, sides=7, lod=1); K.tube([(34, -6, 0), (62, -12, -1)], .9, 'steel', p, sides=7, lod=1); K.xform(m2, geo.rot('z', 0 if s > 0 else 180))
    K.strap([(-46, 0, -1.5), (46, 0, -1.5)], 8, 4, 'steel', p, lod=3, minlod=3); K.strap([(0, -104, 7.2), (0, 0, 6.4), (0, 66, 6.5), (-9, 104, -3)], 2.8, 2.6, 'steel', p, lod=3, minlod=2, ends=False)
    for a, b in (((0, -99, 8.5), (0, -114, 8.5)), ((-7.6, 99, 0), (-11.5, 113, -4.4))): K.tube([a, b], 4.0, 'steel', p, sides=4, lod=3, minlod=2)
    bar = lambda s: [(0, s * 12.95, 7.6), (0, s * 48, 7.8), (-2 if s > 0 else 0, s * 70, 6.6 if s > 0 else 8), (-9 if s > 0 else 0, s * 104, -2 if s > 0 else 8.6)]
    for s in (-1, 1): q = np.array(bar(s), float); K.tube(q, [1.4, 1.2, 1.1, 1.0], 'steel', p, sides=7, lod=1, caps=False); d = q[-1] - q[-2]; d /= np.linalg.norm(d); lath(K, [(1.1, -6), (1.9, -5), (3.0, 1), (3.2, 5), (2.4, 9), (0, 11)], 'steel', p, q[-1], d, 10, lod=1)
    K.box((-3.6, -13, 5.6), (3.6, 13, 9.4), 'steel', p, bev=.8, lod=1); R0 = geo.rot('x', 5) @ geo.rot('z', YAW); K.xform(m1, R0, (0, 0, hz)); K.xform(m0, LEAN, (MASTX, 0, DECK + 3)); hub = LEAN @ np.array([0, 0, hz]) + [MASTX, 0, DECK + 3]; return hub, LEAN @ R0


TOL0 = .31            # LOD0: grid lines that move the surface by less than this are dropped
YAW = 28.4
LEAN = geo.rot('y', 6.5) @ geo.rot('x', -5.0)


def blade(K, C, D, part, mat='blade', chord=21.0, t=.125, m=6, jag=(0, 0), seed=0, lod=3):
    """airfoil blade along the spine C (quarter chord), D the directions to its leading edge; jag: torn length at either end"""
    C, D = np.asarray(C, float), np.asarray(D, float); T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); D = D - T * (D * T).sum(1, keepdims=True); D /= np.linalg.norm(D, axis=1, keepdims=True); U = np.cross(T, D); U *= np.sign(U[:, 2:3] + 1e-9) if (np.sign(U[:, 2]) == np.sign(U[0, 2])).all() else 1
    A = L.airfoil(m, t); rr = np.random.RandomState(seed); P = C[None] + D[None] * ((.25 - A[:, 0]) * chord)[:, None, None] + U[None] * (A[:, 1] * chord)[:, None, None]; e = rr.uniform(0, 1, m + 1); e = np.r_[e[::-1], e[1:]]
    for j, s, k in ((0, 1, jag[0]), (-1, -1, jag[1])):
        if k: P[:, j] += T[j] * s * (k * e)[:, None]
    it = K.grid(P, mat, part, out=None, crease=42, lod=lod); c = P.mean(0); N = np.cross(P[1, 1] - P[0, 0], P[0, 1] - P[1, 0]); d = ((P[0, 0] + P[1, 0] + P[0, 1] + P[1, 1]) / 4 - (c[0] + c[1]) / 2) @ N; it['flip'] = bool(d < 0)
    for j, s, k in ((0, -1, jag[0]), (-1, 1, jag[1])): K.fan(P[:, j], P[:, j].mean(0) + T[j] * -s * k * .4, 'comb' if k else mat, part, T[j] * s, lod=2 if k else 1)
    return P


def _blades(K, hub, R):
    p = K.part(seed=60, blade=1); ax = R @ np.array([1., 0, 0]); ay = R @ np.array([0, 1., 0])
    # front left: bends down from the grip, snaps over the roof's edge, the rest leans to the ground, held by its spar
    s0 = hub + ax * 30; brk = np.array([84.0, 59.0, 137.0]); tip = np.array([152.0, 124.0, 3.0]); u = np.linspace(0, 1, 6)[:, None]; C = s0 + (brk - s0) * u + np.array([0, 0, 7.0]) * np.sin(np.pi * u) * .8; D0 = np.tile(ay, (6, 1)); blade(K, C, D0, p, jag=(0, 15), seed=1)
    b2 = brk + np.array([4.5, 5.0, -7.0]); u = np.linspace(0, 1, 8)[:, None]; bow = np.array([5.0, 9.0, 4.0]); C2 = b2 + (tip - b2) * u + bow * np.sin(np.pi * u ** .8); d = np.array([-.72, .60, .05]) * -1; blade(K, C2, np.tile(d, (8, 1)) + np.linspace(0, .35, 8)[:, None] * np.array([0, .4, .5]), p, 'bladet', jag=(17, 0), seed=2)
    l1 = ay * 3.2; sp = np.array([C[-2] + l1, C[-1] + l1 * 1.0, brk + l1 + [3, 3, -1.5], b2 + l1 + [2.5, 3, -6]]); K.strap(sp, 5.4, 1.6, 'gear', p, up=(.3, .2, 1.), sides='tblr', lod=2)
    # aft right: bent down in a long curve past the tail boom
    u = np.linspace(0, 1, 11); s1 = hub - ax * 30; r = 262 * u; drop = 3 * u + 52 * sstep(.30, 1.0, u) ** 1.5; h = -ax * [1, 1, 0]; h /= np.linalg.norm(h); C = s1 + h * (r * (1 - .06 * u))[:, None] + np.array([0, 0, -1.]) * drop[:, None]; C[:, 1] += -5 * u ** 2; tw = np.radians(18 * np.exp(-((u - .42) / .1) ** 2) + 9 * u); o = np.cross([0, 0, 1.], h); D = np.cos(tw)[:, None] * o + np.sin(tw)[:, None] * np.array([0, 0, 1.]); blade(K, C, D, p, 'bladet', jag=(0, 0), seed=3); return C, C2


# ---------------------------------------------------------------- tail
def _tail(K):
    """boom from the fuselage joint to the fin: whole skin, torn open on top at the crease, with frames and the drive shaft inside"""
    x = np.array([-187.5, -198, -208, -215, -220, -224, -228, -232, -237, -245, -258, -285, -315, -345, -376, -405, -430, -446, -453.0]); t = np.r_[0, .1, .2, .3, .4, .5, .6, .7, .8, .9, .955, 1.0]; tt = np.r_[t, t[-2::-1]]; sd = np.r_[np.ones(12), -np.ones(11)]; X = np.repeat(x[:, None], 23, 1); T = np.repeat(tt[None], len(x), 0); rr = np.random.RandomState(31)
    P = np.array([surf(X[:, j], T[:, j], sd[j]) for j in range(23)]).transpose(1, 0, 2); P[:, [0, 11, 22], 1] = 0; mk = np.ones((len(x) - 1, 22), bool); mk[4:6, 6:14] = False; mk[3, 8:11] = False; mk[6, 9:12] = False; mk[5, 5] = False; mk[5, [0, 21]] = False; mk[6, 0] = False; mk[4, 21] = False; ml = mk.copy(); ml[4:7, [0, 21]] = True; pm = np.pad(mk, 1, constant_values=True); c4 = pm[:-1, :-1].astype(int) + pm[1:, :-1] + pm[:-1, 1:] + pm[1:, 1:]; e = ((c4 > 0) & (c4 < 4)) * 1.; P = P + rr.normal(0, 1, P.shape) * e[..., None] * [1.9, .8, .8]; k = e * rr.uniform(-.8, 3.6, e.shape); cd = P - [0, 0, 86]; cd[..., 0] = 0; P = P + cd / (np.linalg.norm(cd, axis=2, keepdims=True) + 1e-9) * k[..., None]; P[:, 22] = P[:, 0]
    p = K.part(seed=62, lines=[dict(ax='x', at=[-258, -315, -376, -430], al='v', st='lap', sp=2.2), dict(ax='x', at=[-198, -238, -286, -345, -405], al='v', st='rivet', sp=2.2), dict(ax='v', at=[22, 52, 84, 112], al='x', st='rivet', sp=2.6)], hatches=[dict(ax='xz', c=(-419, 96), s=(8, 5)), dict(ax='xz', c=(-212, 84), s=(6, 8))], boom=1, txt=(np.array([-306., 0, 89.5]), geo.rot('y', 2.1))); a = ('a', (-200, 0, 85), (-440, 0, 96)); K.grid(P, 'skin', p, out=a, mask=mk, mask_low=ml, crease=44, dens=1.3)
    # the butt strap of the boom's joint: its front edge lies on the hull as the crash left it, its rear edge on the boom
    js = K.part(seed=69, lines=[dict(ax='x', at=[-187.0, -190.9], al='v', st='rivet', sp=2.2, both=False)], boom=1); t = np.r_[np.linspace(0, 1, 15), np.linspace(1, 0, 15)[1:]]; g = np.r_[np.ones(15), -np.ones(14)]
    S = []
    for xx, o, k in ((-185.4, -.5, 1), (-185.6, .75, 1), (-189.0, .8, .5), (-192.4, .75, 0), (-192.6, -.5, 0)): V = np.array([surf(np.array([xx]), np.array([a_]), b_, o)[0] for a_, b_ in zip(t, g)]); V[[0, 14, 28], 1] = 0; S.append(V + (crash(V) - V) * k)
    S = np.array(S); S[:, -1] = S[:, 0]; K.grid(S, 'skin', js, out=a, crease=60, dens=1.3, lod=1, hard_i=(1, 3), hard_j=range(0, 29, 2))
    q = K.part(seed=63); I = P - np.stack([0 * P[..., 0], np.sign(P[..., 1]) * .5, np.sign(P[..., 2] - 86) * .8], -1); it = K.grid(I[2:9], 'inner', q, out=a, mask=mk[2:8], mask_low=mk[2:8], atlas='int', lod=1, crease=44); it['flip'] ^= True
    def bar(V, w, dep, **k):                                              # frames and stringers; from LOD1 on deeper inside, as the coarser skin cuts corners
        up = [0, 0, 86] - V * [0, 1, 1]; n = up / np.linalg.norm(up, axis=1, keepdims=True); sh = {}
        for o, l in ((0, 0), (3.5, 1)): K.strap(V + n * o, w, dep, 'beam', q, up=up, sides='tlr', atlas='int', share=sh, minlod=l, lod=l, **k)
    for xx in (-211, -241):
        for s in (-1, 1): bar(surf(np.full(7, xx), np.linspace(.04, .96, 7), s, -1.0), 1.6, 3.2, ends=False)
    for s in (-1, 1):
        for tt_ in (.3, .72): bar(surf(np.linspace(-190, -250, 7), np.full(7, tt_), s, -1.0), 2, 1.8)
    K.fan(P[-1], P[-1].mean(0), 'skin', p, (-1, 0, 0), bulge=2.5, rings=2, lod=2)
    # drive shaft under its cover: gone over the crease, where the shaft with its hanger bearing shows
    top = lambda xx: float(surf(np.array([xx]), np.array([1.0]))[0, 2]); cv = K.part(seed=64, lines=[dict(ax='x', at=[-286, -330, -376], al='u', st='lap', sp=2.2)], boom=1); U = np.linspace(0, np.pi, 7)
    for x0, x1 in ((-246, -286), (-287, -330), (-331, -376), (-377, -404)): xx = np.linspace(x0, x1, 4); C = np.array([np.column_stack([np.full(7, a_), 4.6 * np.cos(U), top(a_) - .8 + 5.6 * np.sin(U)]) for a_ in xx]); C[0, :, 2] += 2.0 * (x0 == -246) * np.sin(U); K.sheet(C, 'skin', cv, th=.4, out=(0, 0, 1), lod=2)
    s_ = K.part(seed=65); K.tube([(-140, 0, 131), (-172, 0, 121), (-191, 0, 114), (-214, .4, 112.6)], 1.5, 'steel', s_, sides=8, lod=1); K.tube([(-216, .6, 112.4), (-227, 3.4, 117.5), (-240, 1, 111.6), (-250, 0, 111)], 1.5, 'steel', s_, sides=8, lod=1)
    for xx in (-190, -238): K.box((xx - 1.4, -3, top(xx) - .6), (xx + 1.4, 3, top(xx) + 3.2), 'steel', s_, bev=.5, lod=1)
    # fin: cambered, swept, its foot running through the boom into the ventral part; drive cover up the leading edge
    fk = np.array([(72, -432, -450.5, 2.0), (80, -424, -452, 3.0), (90, -414, -454, 3.8), (100, -404, -456, 4.4), (112, -413, -458.6, 4.4), (128, -422, -461.4, 4.2), (144, -431, -464, 3.9), (160, -440, -466.6, 3.5), (172, -446.6, -468.4, 3.1), (178, -451, -468.8, 2.2), (180.5, -457, -468, .5)]); A = L.airfoil(6, .5); P = np.zeros((13, len(fk), 3))
    for j, (z, le, te, w) in enumerate(fk): P[:, j] = np.column_stack([le + A[:, 0] * (te - le), A[:, 1] / A[:, 1].max() * w + 1.6 * np.sin(np.pi * A[:, 0]) * (z > 104), np.full(13, z)])
    fp = K.part(seed=66, lines=[dict(ax='z', at=[122, 146], al='x', st='lap', sp=2.2), dict(ax='z', at=[134, 160], al='x', st='rivet', sp=2.2)], hatches=[dict(ax='xz', c=(-446, 117), s=(6, 5))], boom=1); it = K.grid(P, 'skin', fp, crease=46, out=('a', (-440, 0, 80), (-458, 0, 170))); K.fan(P[:, 0], P[:, 0].mean(0), 'skin', fp, (0, 0, -1), lod=1, hard_i=range(13))
    zz = np.array([101., 112, 127, 143, 158, 166]); xx = np.interp(zz, fk[:, 0], fk[:, 1]); U = np.linspace(-np.pi / 2, np.pi / 2, 7); w = np.array([5.4, 5.2, 4.9, 4.6, 4.3, 3.8]); C = np.array([np.column_stack([a + 7.5 - 10.5 * np.cos(U) * [.75, .9, 1, 1, 1, .9, .75], b * np.sin(U), np.full(7, z)]) for a, b, z in zip(xx, w, zz)]); K.grid(C, 'skin', fp, out=(-1, 0, .2), lod=2)
    # 42-degree gearbox at the foot, 90-degree gearbox with the tail rotor on the left; one blade broken short, one folded
    lath(K, [(0, -6), (4.4, -5), (5.2, 0), (5.0, 5), (3, 7.6), (0, 8)], 'mago', s_, (-404, 0, 113), (-.6, 0, .8), 12, lod=2); lath(K, [(0, -6), (4.2, -5.4), (5.0, -1), (4.8, 3), (3.4, 6), (0, 6.6)], 'mago', s_, (-447, 1, 163), (-.45, 0, .9), 12, lod=2); lath(K, [(3.6, 0), (3.4, 5), (2.2, 6), (1.7, 7), (1.7, 17), (0, 17.4)], 'steel', s_, (-447, 3, 163.5), (0, 1, 0), 10, lod=2)
    K.box((-450.4, 14, 160), (-443.6, 19, 167), 'steel', s_, bev=1, R=None, lod=1); lath(K, [(0, 0), (3.2, .2), (3.2, 1.6), (0, 2)], 'steel', s_, (-447, 11, 163.5), (0, 1, 0), 10, lod=0)
    tp = K.part(seed=67, blade=1); u = np.linspace(0, 1, 7)[:, None]; h = np.array([-447, 17, 163.5]); C = h + np.array([.90, .06, -.43]) * (4 + 60 * u) + np.array([0, 15., -7.]) * u ** 2.2; blade(K, C, np.tile([.43, 0, .90], (7, 1)), tp, 'bladet', chord=10.5, t=.12, m=4, seed=5, lod=2); C = h + np.array([-.80, .05, .43]) * (4 + 10 * u[:4] * 2); blade(K, C, np.tile([-.43, 0, -.80], (4, 1)), tp, 'blade', chord=10.5, t=.12, m=4, jag=(0, 5), seed=6, lod=2)
    # synchronised elevator, inverted section on its tube; the left panel is bent down at the tip
    A = L.airfoil(5, .5); ep = K.part(seed=68, lines=[dict(ax='y', at=[-46, -30, 30, 46], al='x', st='rivet', sp=2.2)], boom=1)
    for s in (-1, 1):
        yy = np.array([11, 16, 26, 36, 46, 54, 59.5, 61.6]); P = np.zeros((11, 8, 3))
        for j, y in enumerate(yy): c = np.interp(y, [11, 62], [33, 25]) * (1 if j < 7 else .82); w = np.interp(y, [11, 62], [3.4, 2.0]) * (1 if j < 7 else .3); dz = -11 * sstep(36, 62, y) ** 1.4 if s > 0 else 1.5 * np.sin(y * .1); P[:, j] = np.column_stack([-361 - np.interp(y, [11, 62], [0, 4]) - A[:, 0] * c, np.full(11, s * y), 95.5 + dz - A[:, 0] * 2.4 - A[:, 1] / A[:, 1].max() * w - (.8 * np.sin(np.pi * A[:, 0]))])
        K.grid(P, 'skin', ep, crease=44, out=('a', (-376, 0, 94), (-376, s * 1., 94 - (.12 if s > 0 else 0))), lod=3); K.fan(P[:, -1], P[:, -1].mean(0), 'skin', ep, (0, s, 0), lod=1)
    K.tube([(-369, -14, 94.6), (-369, 14, 94.6)], 2.4, 'steel', s_, sides=8, lod=1)
    # tail skid out of the fin's lower edge through its collar, bent aside by the landing; nav light, antenna stubs
    K.tube([(-440.6, 0, 72.8), (-441.6, 0, 71.6), (-444, 0, 68.6), (-448.4, 1.6, 65.2), (-454.6, 4.9, 62.4), (-462, 8, 60)], [1.4, 1.4, 1.4, 1.35, 1.3, 1.2], 'steel', s_, sides=8, lod=1); K.tube([(-441.2, 0, 72.3), (-441.4, 0, 71.2), (-442.3, 0, 69.9)], [2.3, 2.3, 1.8], 'steel', s_, sides=8, lod=0)


# ---------------------------------------------------------------- skids, doors, small things outside
def _gear(K):
    """the skids went flat: cross tubes spread out from under the belly, the left skid tube cracked open at the front saddle"""
    p = K.part(seed=70, wear=[]); r = 3.1
    LS = [(-128, 73, 4.2), (-124, 73, 3.8), (-60, 74, 3.7), (20, 75, 3.7), (84, 77, 3.8), (110, 81, 4.0), (138, 88, 6.5), (158, 92, 13), (170, 94, 23)]; RS = [(-130, -66, 4.0), (-126, -66, 3.7), (-40, -67, 3.7), (60, -67, 3.7), (120, -66, 3.8), (142, -66, 5), (160, -65.5, 12), (171, -65, 21), (176, -65, 28)]
    for s, S_, xs in ((1, LS, (96, -80)), (-1, RS, (100, -76))):
        K.tube(S_, r, 'gear', p, sides=10, lod=3); Q = np.array(S_, float); f = lambda x: np.array([np.interp(x, Q[:, 0], Q[:, 1]), np.interp(x, Q[:, 0], Q[:, 2])])
        K.strap([(-120, f(-120)[0], .02), (-30, f(-30)[0], .02), (60, f(60)[0], .02)], 4.4, 1.1, 'gear', p, sides='tlr', lod=0)
        for x in xs:
            y1, z1 = f(x); K.tube([(x + 1, s * 22, 13), (x, s * 38, 14.5), (x, s * 52, 14), (x - 1, y1 - s * 7, 8.6), (x - 1, y1 - s * .5, 5.4)], [3.0, 3.0, 2.9, 2.8, 2.8], 'gear', p, sides=8, lod=2); m0 = K.mark(); lath(K, [(3.2, -5), (4.1, -5), (4.1, 5), (3.2, 5)], 'gear', p, (0, 0, 0), (1, 0, 0), 8, lod=1); K.box((-4, -3.4, 2.4), (4, 3.4, 5.6), 'gear', p, bev=.8, lod=1, skip='-z'); K.xform(m0, None, (x - 1, y1, z1))
    lath(K, [(4.0, 0), (4.4, .6), (4.4, 6), (4.0, 6.6)], 'gear', p, (-131, -66, 3.8), (1, 0, 0), 10, lod=0)


def door_lines(w, h, win, z0):
    """what lies on a door's sheet, in chart units: riveted frame and mullions, doublers round the windows, pressed panels below them"""
    c = sorted({2.2, w - 2.2, *[round((a[1] + b[0]) / 2, 1) for a, b in zip(win[:-1], win[1:])]}); n = max(len(win), 2); d = (w - 6) / n
    return dict(lines=[dict(ax='u', at=c, al='v', st='rivet', sp=2.4), dict(ax='v', at=[2.2, z0, h - 2.2], al='u', st='rivet', sp=2.4)],
                hatches=[dict(ax='uv', c=((a[0] + a[1]) / 2, (a[2] + a[3]) / 2), s=((a[1] - a[0]) / 2 + 2.6, (a[3] - a[2]) / 2 + 2.6), r=3, sp=2.4, w=.16) for a in win] + [dict(ax='uv', c=(3 + d * (i + .5), z0 / 2 + .6), s=(d / 2 - 2.6, z0 / 2 - 4.4), r=4, sp=0, w=.3) for i in range(n)] + [dict(ax='uv', c=(w - 6.5, z0 + 5.5), s=(1.8, 3.4), r=1.7, sp=0, w=.25)])


def _door(K, w, h, n, seed, part, win, mat='skin'):
    """cargo door or crew door as a sheet with its window openings, x 0..w aft to front, z 0..h, outside +y; torn and buckled"""
    rr = np.random.RandomState(seed); u, v = np.linspace(0, w, n[0]), np.linspace(0, h, n[1]);
    for a in win: u = np.r_[u, a[0], a[1]]; v = np.r_[v, a[2], a[3]]
    def uq(a): a = np.unique(np.round(a, 2)); k = [a[0]]; fx = {round(float(b), 2) for q in win for b in q} | {a[0], a[-1]}; [k.append(b) if b - k[-1] > 3.2 or (b in fx and k[-1] not in fx) and not k.pop() is None else (k.append(b) if b in fx and b - k[-1] > .1 else None) for b in a[1:]]; return np.array(k)
    u, v = uq(u), uq(v); U, V = np.meshgrid(u, v, indexing='ij'); mk = np.ones((len(u) - 1, len(v) - 1), bool); cu, cv = (u[1:] + u[:-1]) / 2, (v[1:] + v[:-1]) / 2
    for a in win: mk &= ~((cu[:, None] > a[0]) & (cu[:, None] < a[1]) & (cv[None] > a[2]) & (cv[None] < a[3]))
    Y = 2.8 * np.sin(np.pi * V / h) + 3.2 * fbm(U * .03 + seed, V * .03, 0 * U, 3, seed=seed); P = np.stack([U, Y, V], -1); msheet(K, P, mk, mat, part, 2.0, (0, 1, 0))
    return P


def _gun(K, g):
    """M60D as the fire left it: muzzle +x, spade grips at -x, origin at the trunnion"""
    m = K.mark(); st = lambda prof, c, n, l=1: lath(K, prof, 'steel', g, c, (1, 0, 0), n, lod=l); bx = lambda lo, hi, **k: K.box(lo, hi, 'steel', g, **{**dict(lod=0), **k})
    K.prism([(-13, -2.0), (5.4, -2.0), (5.4, 1.4), (4.2, 2.1), (3.6, 3.0), (2.4, 3.6), (-6.8, 3.6), (-8.4, 2.6), (-12.3, 2.4), (-13, 1.8)], -1.75, 1.75, 'steel', g, lod=2); bx((-6.6, -2.1, 1.1), (2.4, 2.1, 1.8)); K.tube([(3.4, -2.2, 2.1), (3.4, 2.2, 2.1)], .6, 'steel', g, sides=6, lod=0)          # receiver, feed cover and its hinge
    bx((-11.8, -1.2, 2.3), (-10.2, 1.2, 3.0)); bx((-11.3, -.9, 3.0), (-10.9, .9, 5.4)); bx((-5.4, 1.7, .1), (1.6, 4.4, .8)); bx((-3.6, 1.7, -1.8), (-.4, 5, -1.1))                                  # rear sight, feed tray, bracket of the box
    lath(K, [(1.5, 0), (1.5, 2.8), (1.0, 3.4), (0, 3.4)], 'steel', g, (-13, 0, .3), (-1, 0, 0), 8, lod=0); bx((-18.2, -3.4, -4.1), (-16.8, 3.4, -3.4)); bx((-18.0, -3.2, 2.9), (-16.7, 3.2, 3.5)); K.tube([(-12.8, 0, -1.4), (-17.2, 0, -3.7)], .75, 'steel', g, sides=4, caps=False, lod=0); K.tube([(-16, 0, .3), (-17.3, 0, 3)], .6, 'steel', g, sides=4, caps=False, lod=0)
    for s in (-1, 1): K.tube([(-17.3, s * 2.6, -3.6), (-17.9, s * 2.7, -1.2), (-17.8, s * 2.7, 1.4), (-17.2, s * 2.6, 3.0)], [.7, .95, .95, .7], 'black', g, sides=6, caps=False, lod=0); K.tube([(31.4, s * .6, -.35), (24, s * 1.6, -2.7), (15.5, s * 1.4, -3.1)], [.4, .45, .6], 'steel', g, sides=4, lod=0)          # grips; bipod folded back
    st([(1.5, 5.2), (1.4, 8.4), (.95, 9.0), (.8, 33.4), (1.2, 34.0), (1.2, 39.6), (.6, 40), (.5, 38)], (0, 0, .3), 10, 2); st([(.55, 5.2), (.55, 19.8), (1.05, 20.4), (1.05, 28.4), (.6, 29.2), (0, 29.2)], (0, 0, -1.7), 8); bx((26.6, -.7, -2.4), (28.2, .7, 1.3)); bx((30.4, -.55, .8), (32.2, .55, 1.9)); bx((31.1, -.2, 1.8), (31.6, .2, 4.0)); K.tube([(7, -.8, 1.2), (7.2, -2.8, 2.4), (12.5, -2.9, 2.6)], .4, 'steel', g, sides=4, lod=0)
    lo, hi, e = np.array([-5.6, 5, -7.6]), np.array([1.8, 9.2, -.5]), np.array([.35, .35, .35]); bx(lo, hi, skip='+z'); m1 = K.mark(); bx(lo + e, hi - e * [1, 1, 0], skip='+z')                     # ammunition box: thin walls, open
    for it in K.items[m1:]: it['flip'] ^= True
    c = np.array([(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)]); r = lambda a, b: np.column_stack([a[0] + c[:, 0] * (b[0] - a[0]), a[1] + c[:, 1] * (b[1] - a[1]), np.full(5, hi[2])]); K.grid(np.stack([r(lo, hi), r(lo + e, hi - e)], 1), 'steel', g, out=(0, 0, 1), lod=0)
    B = np.array([(7.6, -3.0), (7.5, -1.6), (7.1, -.2), (6.3, .9), (5.2, 1.6), (3.9, 1.7), (2.7, 1.5)])                                                                              # what is left of the belt
    for y, z in B: K.tube([(-4.8, y, z), (-1.9, y, z), (.2, y, z)], [.5, .48, .015], 'brass', g, sides=5, lod=0)
    fine(K, m)


def _outside(K):
    p = K.part(seed=80)
    # acrylic left in the lower channel of the windscreen and the chin windows
    for s, x, t, w, h, k in ((1, 205, .80, 15, 6, 0), (1, 206, .90, 13, 4.5, 1), (-1, 204, .79, 13, 8, 2), (-1, 207, .93, 14, 5, 3), (-1, 163, .84, 12, -8, 4), (1, 164, .91, 9, -7, 5)):
        rr = np.random.RandomState(90 + k); a = surf(np.array([x, x + .5, x - h]), np.array([t - w * .004, t + w * .004, t + rr.uniform(-.02, .02)]), s, -1.4); m_ = (a[0] + a[1]) / 2 + (a[2] - a[1]) * .55; V = np.array([a[0], a[1], m_ + (a[1] - a[0]) * .33, a[2], m_ - (a[1] - a[0]) * .24]); T = np.array([[0, 0], [1, 0], [.8, .6], [.45, 1], [.2, .55]]); n = np.cross(V[1] - V[0], V[3] - V[0]); F = [(0, 1, 2), (0, 2, 3), (0, 3, 4)]; c = K.chart(14, 12, 'shard', 'int')
        for o in (1, -1): K.raw(V + n / np.linalg.norm(n) * .12 * o, F, T, 'shard', p, None, chart=c, out=n * o, lod=1)
    # windscreen wipers, roof pitot, antenna mast stump, nose lifting ring, FM homing loops, landing-light rim, steps of the cross tubes
    for s in (-1, 1): a = surf(np.array([208., 196, 186]), np.array([.93, .90, .86]), s, .7); K.strap(a, 1.1, .5, 'gear', p, up=(.6, 0, .8), lod=0); lath(K, [(0, 0), (1.8, 0), (1.8, 1.6), (0, 2)], 'gear', p, a[0], (.5, 0, 1), 8, lod=0)
    K.tube([(150, 14, 121), (152, 14.4, 127), (166, 15.4, 128.4)], [1.1, .9, .6], 'gear', p, sides=6, lod=1); lath(K, [(2.8, 0), (2.4, 2), (.9, 3), (.8, 20), (.5, 21), (0, 21.2)], 'gear', p, (106, 0, 119), (.26, .15, 1), 7, lod=1)
    for s in (-1, 1): a = surf(np.array([243., 224]), np.array([.62, .60]), s, 3.2); b = surf(np.array([243., 224]), np.array([.62, .60]), s, -.2); K.tube([b[0], a[0], a[1], b[1]], .55, 'gear', p, sides=5, lod=0)
    lath(K, [(5.2, -3), (5.6, 4.2), (6.4, 5.6), (6.4, 7), (5.4, 7), (4.6, 5), (0, 4.4)], 'gear', p, (236, 16, 27), (.3, 0, -1), 12, lod=1)
    # M23 mount post at the right cargo door with the burnt gun drooping over it
    g = K.part(seed=81); y = -60; K.tube([(84, -50, 19), (84, -57, 21), (84, -64, 24), (84, -65, 40), (83, -66, 60)], 1.7, 'steel', g, sides=8, lod=2); K.tube([(66, -50, 21), (84, -65, 40)], 1.2, 'steel', g, sides=7, lod=2); m0 = K.mark(); _gun(K, g); K.xform(m0, geo.euler(-34, 24, 8), (83, -66, 63)); m0 = K.mark()
    for lo, hi in (((-1.2, -2.7, -3.2), (1.2, -2.1, 1.2)), ((-1.2, 2.1, -3.2), (1.2, 2.7, 1.2)), ((-1.2, -2.7, -3.8), (1.2, 2.7, -3.2))): K.box(lo, hi, 'steel', g, lod=0)          # the fork the gun hangs in
    K.tube([(0, -3.3, -.1), (0, 3.3, -.1)], .6, 'steel', g, sides=6, lod=0); lath(K, [(2.5, -4), (2.5, -.6), (1.6, 0), (1.6, 1)], 'steel', g, (0, 0, -4.4), (0, 0, 1), 8, lod=0); K.xform(m0, geo.rot('z', -34), (83, -66, 63))


def _doors(K):
    """crash-field space: the right cargo door still on its track, slid aft and hanging; the right crew door ajar. World space: the left cargo door"""
    W = [(10, 42, 34, 60), (51, 83, 34, 60)]; p = K.part(seed=82, **door_lines(94, 68, W, 30.)); m0 = K.mark(); _door(K, 94, 68, (8, 5), 21, p, W); K.xform(m0, geo.rot('z', 180)); K.xform(m0, geo.euler(9.5, 3.5, 0), (-54, -60.5, 38.5))
    W = [(8, 47, 31, 56)]; p = K.part(seed=83, **door_lines(56, 62, W, 27.)); m0 = K.mark(); _door(K, 56, 62, (6, 5), 23, p, W); K.box((14, 3.4, 26), (20, 5.4, 28), 'gear', p, lod=0); K.xform(m0, geo.rot('z', 180)); K.xform(m0, geo.euler(-27, 0, -5), (188, -54.5, 37))


def _loose_door(K):
    W = [(10, 42, 35, 61), (52, 84, 35, 61)]; p = K.part(seed=84, loose=1, **door_lines(96, 70, W, 31.)); m0 = K.mark(); P = _door(K, 96, 70, (8, 6), 27, p, W); K.xform(m0, geo.euler(5, 4, 33), (-136, 88, 1.0))


def _jungle(K):
    v = K.part(seed=90); V = lambda P: pose(crash(P)); on = lambda x, t, s, o=1.2: V(surf(np.array([float(x)]), np.array([t]), s, o))[0]
    runs = [([(-116, -72, 0), None, (-112, .30), (-104, .5), (-112, .68), (-96, .82)], -1, 24), ([(-150, 58, 0), None, (-138, .3), (-146, .5), (-128, .72), (-134, .9), (-150, .99)], 1, 26), ([(214, 62, 0), None, (214, .3), (222, .5), (212, .66), (216, .86)], 1, 20)]
    for k, (q, s, n) in enumerate(runs): L.vine(K, [np.array(a, float) if len(a) == 3 else on(a[0], a[1], s) for a in q if a], .5, 'stem', 'leaf', v, seed=20 + k, leaves=n - 11, size=5.6, lod=1, sides=3)
    b = lambda x, t, s: pose(boom_bend(surf(np.array([float(x)]), np.array([t]), s, 1.1)))[0]; L.vine(K, [(-296, 34, 0), (-292, 24, 36), b(-296, .3, 1), b(-306, .55, 1), b(-300, .85, 1), b(-314, .97, -1), b(-322, .6, -1), (-324, -24, 60)], .5, 'stem', 'leaf', v, seed=31, leaves=16, size=5.6, lod=1, sides=3)


def hulk():
    K = Kit(); _shell(K); _structure(K); _cockpit(K); _doors(K); _outside(K); n1 = K.mark(); K.deform(crash)
    _machinery(K); n2 = K.mark()
    def roofdrop(V): d = crash(np.column_stack([V[:, 0], V[:, 1], np.full(len(V), 118.)])) - np.column_stack([V[:, 0], V[:, 1], np.full(len(V), 118.)]); return V + d * sstep(100, 118, V[:, 2])[:, None]
    K.deform(roofdrop, n1); hub, R = _rotor(K); n3 = K.mark(); _tail(K); K.deform(boom_bend, n3)
    for q in K.parts:                                                        # the frame the service name is painted in moves with the boom
        if 'txt' in q: q['txt'] = (pose(boom_bend(q['txt'][0][None]))[0], POSE @ geo.rot('z', -2.6) @ geo.rot('y', -2.4) @ q['txt'][1])
    K.deform(pose); n4 = K.mark(); hub = pose(hub[None])[0]; R = POSE @ R; _blades(K, hub, R); _gear(K); _loose_door(K); _jungle(K)
    K.deform(lambda V: np.column_stack([V[:, 0], V[:, 1], np.maximum(V[:, 2], 0.0)])); borrow(K); return K


def borrow(K):
    """stand-ins of the far LODs are not in LOD0, so the baker never paints their charts: they take the largest whole chart of their material"""
    key = lambda it: (K.charts[it['chart']]['mat'], K.charts[it['chart']].get('atlas')); size = lambda i: K.charts[i]['w'] * K.charts[i]['h'] * min(K.charts[i]['h'] / K.charts[i]['w'], .4); ref = {}
    for it in K.items:
        if it['minlod'] == 0 and it.get('mask') is None and it['chart'] != ref.setdefault(key(it), it['chart']): ref[key(it)] = max(ref[key(it)], it['chart'], key=size)
    own = {it['chart'] for it in K.items if it['minlod'] == 0}
    for it in K.items:
        if it['minlod'] > 0 and it['chart'] not in own: c = it['chart']; it['chart'] = ref[key(it)]; K.charts[c].update(w=.05, h=.05)


# ---------------------------------------------------------------- materials
def shaders():
    import p_veh_c123 as C; base = C.shaders(9e3, 1.0); OD = _c(.215, .212, .142); nz = M.nz
    fl = lambda col, r=.9, m=0.: (lambda c: dict(color=np.clip(np.asarray(col) * (1 + .5 * nz(c.P, .4, 3, 9)[:, None]), 0, 1), rough=np.full(c.n, r), metal=np.full(c.n, m), height=.05 * nz(c.P, 1.2, 2, 10)))
    P_ = lambda c, k: np.array([p.get(k, 0.) for p in c.parts], np.float32)[c.part]
    def heat(c):
        P = c.P; f = smoothstep(-215, -118, P[:, 0]) * (1 - .62 * smoothstep(196, 250, P[:, 0]) * smoothstep(74, 40, P[:, 2])) * (1 - .35 * smoothstep(-60, -110, P[:, 0]) * smoothstep(80, 40, P[:, 2])); f = np.where(P_(c, 'loose') > 0, .50 + .3 * smoothstep(20, 80, P[:, 2]), f); return np.clip(f, 0, 1)
    def bare(c, F=None):
        """aluminium after the fire: grey oxide with brown heat stains, soot that ran up from the openings, white ash on ledges"""
        P, N = c.P, c.N; n1 = nz(P, .02, 4, 601); n2 = nz(P, .10, 4, 602); n3 = nz(P, .7, 4, 603); up = np.clip(N[:, 2], 0, 1)
        col = mix(_c(.25, .245, .237), _c(.50, .492, .475), smoothstep(-.45, .5, n1 * .7 + n2 * .6)); col = mix(col, _c(.315, .265, .215), smoothstep(.05, .5, nz(P, .045, 4, 604)) * .5); col *= (1 + .16 * n3)[:, None]
        so = smoothstep(-.12, .42, nz(P, (.045, .045, .011), 4, 605) + .10 * n2 + .0032 * (P[:, 2] - 66)) * (1 - .75 * up); so = np.maximum(so, .55 * smoothstep(.0, .5, nz(P, .16, 5, 607)) * up); col = mix(col, M.BLACK * 1.4, so * .76)
        a = smoothstep(.45, .95, up) * smoothstep(.02, .30, nz(P, .23, 5, 608) + .25 * n1); col = mix(col, _c(.54, .53, .51) * (1 + .14 * n3[:, None]), a * .38)
        fk = nz(P, (.26, .26, .17), 3, 617) * .8 + .20 * nz(P, .9, 1, 620) + .75 * nz(P, .033, 3, 621) - .10; fl_ = smoothstep(.15, .29, fk) * (1 - .5 * up); col = mix(col, mix(_c(.125, .115, .098), _c(.20, .185, .15), n3 * .5 + .5), fl_ * .60); lip = np.exp(-((fk - .19) / .03) ** 2); col = mix(col, _c(.56, .55, .53), lip * .22)      # scabs of blistered paint, in clusters
        sc = smoothstep(.085, .02, np.abs(nz(P, (.30, .30, .09), 2, 618))) * smoothstep(.10, .45, nz(P, .06, 3, 619) + .3 * n2); col = mix(col, _c(.56, .56, .55), sc * .26)
        run = smoothstep(.22, .6, nz(P, (.42, .42, .022), 3, 606)) * (1 - np.abs(N[:, 2])); col = mix(col, col * _c(.60, .52, .44), run * .6); h = .06 * n3 + .05 * n2 + .07 * fl_ + .55 * np.abs(nz(P, .055, 3, 609)) + .22 * np.abs(nz(P, (.10, .10, .22), 3, 610)); g = np.zeros(c.n)
        if F is not None: h = h + F.h; g = F.groove; col = mix(col, col * .42, np.clip(g + .35 * F.rivet, 0, 1) * .8); col *= (.93 + .14 * F.tone)[:, None]
        return dict(color=np.clip(M.ao_tint(col, c, .5), 0, 1), rough=np.clip(.80 + .1 * so + .06 * n3 - .12 * smoothstep(.2, .6, n2), .3, 1), metal=np.clip(.34 * (1 - so) * (1 - a), 0, 1), height=h)
    def named(c):
        """olive drab with the service name on both sides of the boom, faded and flaked (no unit, no serial)"""
        col = np.tile(OD, (c.n, 1)).astype(np.float32)
        for p in np.unique(c.part):
            if 'txt' not in c.parts[p]: continue
            o, R = c.parts[p]['txt']; q = (c.P - o) @ R; u, v = -np.sign(q[:, 1]) * q[:, 0], q[:, 2]; s = np.nonzero((c.part == p) & (np.abs(u) < 50) & (np.abs(v) < 5))[0]; P = c.P[s]
            k = np.clip(.5 - stencil(u[s], v[s], 'UNITED STATES ARMY', 6.6) * c.d, 0, 1) * np.clip(.98 - .55 * smoothstep(.05, .55, nz(P, .09, 4, 631)) - .8 * smoothstep(.22, .40, nz(P, .55, 4, 637) + .25 * nz(P, .1, 3, 633)), 0, 1); col[s] = mix(col[s], _c(.050, .050, .046), k)
        return col
    def skin(c, heat_=None):
        P = c.P; f = heat(c) if heat_ is None else heat_; F = M.Fields(c, c.d); n = .5 * nz(P, .022, 4, 611) + .22 * nz(P, .11, 4, 612) + .10 * nz(P, .8, 3, 613); k = f + n * (f > .02) * (f < .995) * 1.0
        a = M.paint(c, named(c), rough=.60, wear=1.2, dirt=1.35, mud=0, fade=.5, chip_to=_c(.55, .56, .55)); so = smoothstep(-330, -200, P[:, 0]) * smoothstep(-.25, .45, nz(P, (.010, .07, .07), 4, 615)); a['color'] = mix(a['color'], M.BLACK * 1.4, so * .62 * (P_(c, 'loose') == 0)); a['rough'] = a['rough'] * (1 - so * .4) + .9 * so * .4; a['color'] = mix(a['color'], a['color'] * _c(1.35, 1.28, 1.12), smoothstep(.0, .5, nz(P, .035, 4, 616)) * .55); a = M.moss(c, a, .30, zref=60, h=50); bl = smoothstep(.16, .42, k); blis = nz(P, 1.1, 3, 614); a['color'] = mix(a['color'], mix(_c(.085, .077, .068), _c(.195, .170, .138), np.clip(.5 + blis, 0, 1)), bl * .92); a['height'] = a['height'] + bl * .10 * blis; a['rough'] = a['rough'] * (1 - bl) + .9 * bl; a['metal'] = a['metal'] * (1 - bl)
        cz = np.exp(-((P[:, 0] + 226) / 17) ** 2) * P_(c, 'boom')
        if cz.max() > .02:                                        # the creased boom: diagonal buckles, paint cracked off their ridges
            q1 = P[:, 0] * .42 + .30 * (P[:, 2] - 88) + 3.5 * nz(P, .05, 3, 641); q2 = P[:, 0] * .47 - .33 * (P[:, 2] - 88) + 3.5 * nz(P, .05, 3, 645); w_ = smoothstep(-.15, .15, nz(P, .04, 3, 644)); rd = (1 - np.abs(np.sin(q1))) ** 1.5 * w_ + (1 - np.abs(np.sin(q2))) ** 1.5 * (1 - w_); a['height'] = a['height'] + cz * 1.1 * rd
            br = smoothstep(.70, .95, rd * .75 + .75 * nz(P, .35, 5, 642) + .35 * cz) * smoothstep(.02, .25, nz(P, .10, 4, 643) + .22 * cz); a['color'] = mix(a['color'], M.PRIMER * .8, smoothstep(.0, .5, br) * .5); a['color'] = mix(a['color'], _c(.46, .465, .46), smoothstep(.35, .7, br) * .8); a['metal'] = np.maximum(a['metal'], br * .6); a['rough'] = a['rough'] * (1 - .25 * br)
        b = bare(c, F); t = smoothstep(.47, .53, k + .05 * blis); rim = np.exp(-((k - .5) / .05) ** 2) * (f > .02); o = C._mixout(a, b, t); o['color'] = mix(o['color'], o['color'] * .5, rim * .5); o['height'] = o['height'] - .06 * t; lo = smoothstep(26, 4, P[:, 2] + 6 * n); o['color'] = mix(o['color'], _c(.235, .195, .145) * (1 + .3 * blis[:, None]), lo * .7); o['metal'] *= 1 - lo; o['rough'] = np.maximum(o['rough'], .9 * lo); return M.moss(c, o, .34, zref=0, h=34)
    def cowl(c): o = skin(c, np.clip(.62 + .25 * smoothstep(-150, -60, c.P[:, 0]), 0, 1)); o['height'] = o['height'] * .6; return o
    def inner(c):
        o = bare(c, M.Fields(c, c.d)); P = c.P; s = smoothstep(-.35, .35, nz(P, .03, 4, 621) + .008 * (P[:, 2] - 62)); o['color'] = mix(o['color'], M.BLACK * (1.6 + .6 * nz(P, .5, 3, 622)[:, None]), s * .74); o['metal'] *= 1 - s; t = smoothstep(-200, -230, P[:, 0]); o['color'] = mix(o['color'], _c(.33, .34, .20), t * .7); return o
    def beam(c): o = bare(c); e = M.edge_wear(c, .5) * smoothstep(-.2, .3, nz(c.P, .5, 3, 631)); o['color'] = mix(o['color'], _c(.52, .515, .50), e * .5); return o
    def armour(c):
        o = rust(c); u, v, w, h = M.uv(c); q = WING - WING.min(0); q = q + (q.mean(0) - q) * .13; q = np.vstack([q, (q + np.roll(q, -1, 0))[[0, 2, 4, 7]] / 2]); d = np.min([np.hypot(u - a, v - b) for a, b in q], 0); k = smoothstep(.62, .5, d); o['height'] = o['height'] + .22 * k; o['color'] = mix(mix(o['color'], _c(.15, .14, .13), .35 + .35 * smoothstep(-.2, .3, nz(c.P, .09, 4, 635))), _c(.33, .30, .27), k * .5) * (1 - .5 * np.exp(-((d - .75) / .15) ** 2))[:, None]; return o
    def pedal(c): o = rust(c); u, v, w, h = M.uv(c); r = np.abs((v / .8) % 1 - .5) * 2; k = smoothstep(.75, .45, r) * (np.abs(u / w - .5) < .42); o['height'] = o['height'] + .2 * k; o['color'] = mix(o['color'] * .7, _c(.34, .30, .26), k * .5); return o
    def ash(c):
        """drift of ash: the floor's own look at its rim (v = 0), pale and matt towards the middle"""
        u, v, w, h = M.uv(c); o = mag(c); f = nz(c.P, .5, 4, 672); o['color'] = np.clip(M.ao_tint(_c(.50, .49, .47) * (1 + .22 * f + .16 * nz(c.P, 2.2, 3, 674))[:, None], c, .4), 0, 1); o['height'] = .16 * f; return C._mixout(floor(c), o, smoothstep(.10, .62, v / h + .30 * nz(c.P, .22, 4, 675)))
    def rust(c): return M.burnt(c, OD, k=1.35, ash=.35, rustc=1.1, fields=False)
    def beamr(c): return C._mixout(bare(c), rust(c), smoothstep(-.1, .2, nz(c.P, .08, 3, 641)))
    def steel(c): o = M.steel(c, _c(.27, .262, .25), .55, .7, .35); r = smoothstep(-.12, .35, nz(c.P, .13, 4, 651) + .25 * nz(c.P, .9, 3, 652)); return C._mixout(o, rust(c), r * .7)
    def steelr(c): o = rust(c); n = nz(c.P, .12, 3, 661); o['color'] = mix(o['color'], _c(.20, .15, .16), smoothstep(-.1, .4, n) * .6); return o
    def mag(c, k=1.0): P = c.P; n = nz(P, .12, 4, 671); f = nz(P, .9, 4, 672); col = mix(_c(.30, .29, .275), _c(.79, .785, .765), smoothstep(-.2, .45, n + .45 * f)); cr = smoothstep(.06, .015, np.abs(nz(P, .5, 3, 673))); col = mix(col, col * .45, cr * .6); return dict(color=np.clip(M.ao_tint(col, c, .5), 0, 1), rough=.95 + 0 * n, metal=0 * n, height=.22 * f - .12 * cr)
    def mago(c): o = mag(c); b = bare(c); return C._mixout(b, o, smoothstep(-.18, .12, nz(c.P, .07, 4, 681) + .02 * nz(c.P, 1., 2, 682)))
    def melt(c):
        """aluminium that ran and froze: dull skin with flow wrinkles, dross on it, soot in the wrinkles and round the rolled edge"""
        P = c.P; n = nz(P, .07, 3, 691); f = nz(P, .6, 3, 692); d = smoothstep(-.05, .5, n + .35 * f); w = np.abs(nz(P, .10, 2, 693)); k = smoothstep(.16, .0, w) * smoothstep(-.1, .3, nz(P, .06, 2, 694)) * .6; ed = smoothstep(.93, .55, c.N[:, 2]); top = smoothstep(.90, .97, c.N[:, 2]) * smoothstep(.999, .985, c.N[:, 2])
        col = mix(mix(_c(.36, .355, .34), _c(.20, .193, .18), d), _c(.11, .105, .10), np.clip(k * .35 + ed * .7, 0, 1)); col = mix(col, _c(.085, .08, .075), smoothstep(.12, .5, nz(P, .16, 4, 695)) * .55); col = mix(col, _c(.47, .465, .45), top * .3); return dict(color=np.clip(M.ao_tint(col, c, .4), 0, 1), rough=.46 + .3 * d + .15 * ed, metal=(.40 - .28 * d) * (1 - ed), height=.22 * n + .04 * f - .14 * k)
    def floor(c):
        P = c.P; F = M.Fields(c, c.d); n = nz(P, .05, 4, 701); f = nz(P, .5, 4, 702); g = nz(P, 1.8, 3, 703); col = mix(_c(.085, .08, .076), _c(.40, .39, .37), smoothstep(-.25, .4, n + .45 * f)); col = mix(col, _c(.70, .69, .67), smoothstep(.32, .6, nz(P, .04, 4, 704) + .2 * f) * .8); col = mix(col, _c(.32, .20, .13), smoothstep(.25, .5, nz(P, .16, 3, 705)) * .6); col = mix(col, M.BLACK, F.groove * .4); return dict(color=np.clip(M.ao_tint(col, c, .5) * (1 + .3 * g[:, None]), 0, 1), rough=.95 + 0 * n, metal=0 * n, height=.24 * f + .12 * g + .5 * F.h)
    def panel(c):
        """burnt instrument panel and radio boxes: cards, pointers and marks half gone under soot, edges soft to a texel"""
        o = beam(c); u, v, w, h = M.uv(c); P = c.P; r = smoothstep(-.2, .4, nz(P, .12, 4, 711)); n = nz(P, .7, 3, 712); o['color'] = mix(o['color'], _c(.085, .082, .077), .55 + .35 * r); o['metal'] = o['metal'] * .3; aa = .7 / (c.d * 1.7); co = lambda d: np.clip(.5 - d / (2 * aa), 0, 1)
        def put(k, col, hh=None, ro=None): o['color'] = mix(o['color'], np.asarray(col, np.float32), k); o['height'] = o['height'] if hh is None else o['height'] * (1 - k) + hh * k; o['rough'] = o['rough'] if ro is None else o['rough'] * (1 - k) + ro * k
        for p in np.unique(c.part):
            pt = c.parts[p]; s = (c.part == p) & ((c.N[:, 0] < .3) | ('radio' in pt)); bk = (c.part == p) & (c.N[:, 0] > .6) & (w > 40)
            for a, b, q in pt.get('dials', ()) if bk.any() else ():                         # from behind: the backs of the cases with their plugs
                d = np.hypot(u - a, v - b); put(co(d - q * 1.05) * bk, _c(.028, .027, .026), .1); put(co(d - q * .9) * bk, _c(.15, .145, .135) * (1 + .3 * n[:, None]), .5); put(co(d - q * .3) * bk, _c(.05, .048, .045), .7)
            for i, (a, b, q) in enumerate(pt.get('dials', ())):
                x, y = u - a, v - b; d = np.hypot(x, y); t = s & (w > 40) & (d < q * 1.4)
                if q < 1: put(co(d - q * 1.7) * t, _c(.05, .048, .045), -.05); put(co(d - q) * t, _c(.24, .23, .21), .3); continue
                kd = i % 5; th = np.arctan2(y, x); f = co(d - q * .86) * t; put(co(np.abs(d - q * .97) - q * .13) * t, _c(.19, .183, .17), .15)
                card = [_c(.030, .029, .028), _c(.27, .26, .235), _c(.045, .043, .040), _c(.010, .010, .010), _c(.17, .15, .125)][kd]; put(f, card * (1 + .5 * n[:, None]), -.45, [.55, .9, .3, 1., .9][kd])
                if kd != 3:
                    ink = _c(.40, .39, .35) if kd in (0, 2) else _c(.05, .045, .04); tick = co(np.abs(d - q * .70) - q * .10) * co(np.abs((th / (2 * np.pi) * 12 + .5) % 1 - .5) * 2 * np.pi / 12 * d - .07 * q ** .5) * t; e = i * 2.4; nd = co(np.maximum(np.abs(x * np.sin(e) - y * np.cos(e)) - .10, np.maximum(-(x * np.cos(e) + y * np.sin(e)) - .2 * q, d - .66 * q))) * t; put(np.maximum(tick, nd) * smoothstep(-.25, .10, nz(P, .45, 3, 713)) * .8, ink); put(co(d - .11 * q) * t, ink * .8, -.3)
                put(f * smoothstep(.35, .95, d / q + .35 * y / q) * .75, _c(.012, .012, .011))                                  # the case shades its own card
            if 'strip' in pt:
                a, b, W_, H_ = pt['strip']; x, y = u - a, v - b; t = s & (w > 40); put(co(np.maximum(np.abs(x - W_ / 2) - W_ / 2, np.abs(y - H_ / 2) - H_ / 2)) * t, _c(.05, .048, .045), -.1); gx, gy = (x % (W_ / 6)) - W_ / 12, (y % (H_ / 3)) - H_ / 6; put(co(np.maximum(np.abs(gx) - W_ / 12 + .28, np.abs(gy) - H_ / 6 + .22)) * t * (x > 0) * (x < W_) * (y > 0) * (y < H_), mix(_c(.24, .20, .12), _c(.09, .085, .08), smoothstep(-.1, .25, nz(P, .25, 3, 714))), -.35, .5)
            if 'radio' in pt:
                t = s & (np.minimum(w, h) > 5); put(co(np.maximum(np.abs(v - 7.4) - 2.9, np.abs(u - 6.2) - .9)) * t, _c(.012, .012, .011), -.3, .4)
                for a, b, q in ((6.2, 2.4, 1.15), (6.2, 12.4, 1.15), (2.7, 4.6, .8), (2.7, 10.2, .8), (2.7, 7.4, .6)): d = np.hypot(u - a, v - b); put(co(d - q - .3) * t, _c(.03, .029, .028), -.1); put(co(d - q) * t, _c(.17, .165, .155) * (1 + .3 * n[:, None]), .5)
                for a in (.7, 8.3):
                    for b in (.8, 14.): put(co(np.hypot(u - a, v - b) - .32) * t, _c(.30, .29, .27), .15)
        o['color'] = np.clip(M.ao_tint(o['color'], c, .3), 0, 1); return o
    def dialring(c): o = beam(c); o['color'] = mix(o['color'], _c(.13, .125, .118), .5); o['rough'] = .6 + 0 * o['rough']; return o
    def bl(c, warm):
        """rotor blade: olive over black, yellow tip band; burnt towards the hub with the bonded skin lifting"""
        P = c.P; v, u, h, w = M.uv(c); up = c.N[:, 2] > 0; s = np.hypot(P[:, 0] - MASTX, P[:, 1]); a = M.paint(c, np.where(up[:, None], OD * 1.05, _c(.075, .076, .072)), rough=.62, wear=1.3, fade=.5, dirt=1.0, fields=False, chip_to=_c(.52, .53, .52)); tip = warm * smoothstep(w - 9, w - 8.6, u) * (w > 50); tip2 = warm * smoothstep(w - 9, w - 8.6, w - u) * (w > 50); a['color'] = mix(a['color'], _c(.62, .47, .12) * (.8 + .3 * nz(P, .3, 3, 721)[:, None]), np.maximum(tip, 0) * .85); a = M.moss(c, a, .4, h=80)
        x = np.abs(v / h - .5) * 2; ln = np.maximum(np.exp(-((x - .36) * h / .7) ** 2), np.exp(-((x - .93) * h / .6) ** 2)); a['height'] = a['height'] - .10 * ln + .05 * (x < .36); a['color'] = mix(a['color'], a['color'] * .55, ln * .6)          # spar and trailing-edge bond lines
        z0 = 0 * u; f1 = fbm(u * .10, v * .9, z0, 4, seed=725); f2 = fbm(u * .8, v * .8, z0, 4, seed=726); f3 = fbm(u * .07, v * .10, z0, 3, seed=727); a['color'] = mix(a['color'], a['color'] * _c(1.32, 1.28, 1.18), smoothstep(.12, .45, f1 + .3 * f3) * .6); a['color'] = mix(a['color'], a['color'] * .62, smoothstep(.10, .5, f3 - .4 * f1) * .6)          # scuffs along the span, damp stains
        q = f2 + .20 * smoothstep(.30, .0, x) + .75 * fbm(u * .13, v * .13, z0, 3, seed=728) - .16; ch = smoothstep(.36, .42, q); rg = smoothstep(.29, .36, q) - ch; a['color'] = mix(mix(a['color'], M.PRIMER * .5, rg * .5), _c(.36, .36, .35), ch * .8)          # chips in clusters, most at the leading edge; a['height'] = a['height'] - .03 * ch
        le = smoothstep(.06, .03, np.abs(v / h - .5)); a['color'] = mix(a['color'], _c(.45, .455, .45), le * smoothstep(-.3, .3, nz(P, .2, 3, 722)) * .8); hot = smoothstep(205, 95, s) if warm else smoothstep(260, 40, s) * .6 + .45; k = hot + .5 * nz(P, .04, 4, 723) + .12 * nz(P, .5, 3, 724); return C._mixout(a, bare(c), smoothstep(.45, .55, k) * (hot > .01))
    def comb(c): P = c.P; u, v, w, h = M.uv(c); q = np.stack([u * 1.6, v * 1.6], 1); a = np.sin(q[:, 0] * 2) * np.sin(q[:, 0] + 1.732 * q[:, 1]) * np.sin(q[:, 0] - 1.732 * q[:, 1]); k = smoothstep(-.05, .15, a); return dict(color=mix(_c(.44, .43, .40), _c(.05, .048, .045), k), rough=.8 + 0 * u, metal=.3 * (1 - k), height=-.4 * k)
    def shard(c): u, v, w, h = M.uv(c); n = nz(c.P, .35, 4, 731); b = nz(c.P, 1.6, 3, 732); return dict(color=mix(_c(.075, .066, .052), _c(.42, .39, .31), np.clip(.55 + n - .5 * v / h, 0, 1)) * (1 + .3 * b[:, None]), rough=.25 + .4 * np.clip(.4 + n, 0, 1), metal=0 * n, height=.1 * n + .08 * b)
    def rag(c): o = M.fabric(c, _c(.15, .143, .13), 1.4); P = c.P; o['color'] = mix(o['color'], _c(.50, .485, .46), smoothstep(.05, .4, nz(P, .15, 4, 741)) * .7); return o
    def edge(c): o = bare(c); o['color'] = mix(o['color'], _c(.50, .495, .48), .12); return o
    def gear(c): f = np.clip(.72 - .0 * c.P[:, 0], 0, 1); return skin(c, np.full(c.n, .46, np.float32) + .16 * smoothstep(-60, 60, c.P[:, 0]))
    return {'skin': skin, 'cowl': cowl, 'inner': inner, 'beam': beam, 'beamo': beam, 'beamr': beamr, 'rust': rust, 'steel': steel, 'steelr': steelr, 'mag': mag, 'mago': mago, 'melt': melt, 'meltx': melt, 'floor': floor, 'panel': panel, 'blade': lambda c: bl(c, 0), 'bladet': lambda c: bl(c, 1), 'comb': comb, 'shard': shard, 'rag': rag, 'edge': edge, 'gear': gear, 'black': fl((.045, .043, .041), .85), 'armour': armour, 'pedal': pedal, 'ash': ash, 'dialring': dialring, 'brass': fl((.235, .185, .10), .55, .35), 'leaf': base['leaf'], 'stem': base['stem']}


GLYPHS = {'U': [[(0, 0), (0, 5.2), (.8, 6), (3.2, 6), (4, 5.2), (4, 0)]], 'N': [[(0, 6), (0, 0), (4, 6), (4, 0)]], 'I': [[(2, 0), (2, 6)]], 'T': [[(0, 0), (4, 0)], [(2, 0), (2, 6)]], 'E': [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3.2, 3)]], 'D': [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 1), (3, 0), (0, 0)]],
          'S': [[(4, 1), (3.2, 0), (.8, 0), (0, .8), (0, 2.2), (.8, 3), (3.2, 3), (4, 3.8), (4, 5.2), (3.2, 6), (.8, 6), (0, 5)]], 'A': [[(0, 6), (2, 0), (4, 6)], [(.8, 4), (3.2, 4)]], 'R': [[(0, 6), (0, 0), (3.2, 0), (4, .8), (4, 2.4), (3.2, 3.2), (0, 3.2)], [(2, 3.2), (4, 6)]], 'M': [[(0, 6), (0, 0), (2, 3.6), (4, 0), (4, 6)]], 'Y': [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]]}


def stencil(u, v, text, h):
    """signed distance (units, below 0 inside) of block capitals h high, centred on (0, 0); drawn from strokes, no font needed"""
    import p_veh_c123 as C; k = h / 7.15; adv = [dict(I=2.6).get(c, 3.2 if c == ' ' else 5.6) for c in text]; x = -(sum(adv) - 1.6) / 2; U, V = u / k, 3 - v / k; d = np.full(len(u), 1e3, np.float32)
    for c, a in zip(text, adv):
        for q in GLYPHS.get(c, ()):
            for a_, b_ in zip(q[:-1], q[1:]): e = (1.5 if c == 'I' else 0) - x; d = np.minimum(d, C._seg(U + e, V, a_, b_))
        x += a
    return (d - .575) * k


def lettering(text, w, h, col):
    """the same capitals as an RGBA picture w x h, for decals"""
    y, x = np.mgrid[0:h, 0:w]; out = np.zeros((h, w, 4), np.float32); out[..., :3] = col; out[..., 3] = np.clip(.5 - stencil(x.ravel() - w / 2 + .5, h / 2 - y.ravel() - .5, text, h * .7), 0, 1).reshape(h, w); return out


def lod0(K):
    """LOD0 at the tolerance TOL0; items marked fine (small round things near the eye) keep every line"""
    f = [it for it in K.items if it.get('fine') and 'P' in it]
    for it in f: it['hard_i'], it['hard_j'] = range(it['P'].shape[0]), range(it['P'].shape[1])
    m = K.mesh(0, TOL0, 0.)
    for it in f: it['hard_i'] = it['hard_j'] = ()
    return m


def fine(K, mark):
    for it in K.items[mark:]: it['fine'] = True


def ladder(K, targets, drops=(1.0, .45, .25)):
    """like Kit.lods, but the far levels let go of small parts later, so that blades, fin and mast stay in the outline"""
    out = []
    for k, (tg, dr) in enumerate(zip(targets, drops)):
        lo, hi = .02, 40.0
        for _ in range(11): t = np.sqrt(lo * hi); lo, hi = (t, hi) if len(K.mesh_count(k + 1, t, dr)) > tg else (lo, t)
        out.append(K.mesh(k + 1, hi, dr))
    return out


def spec(kind, hulls, targets=None):
    if kind != 'wreck_huey': raise NotImplementedError(kind)
    import p_veh_c123 as C; K = hulk(); m0 = lod0(K); tg = (8800, 3300, 960) if targets is None else targets
    return dict(lods=[m0] if not tg else [m0] + ladder(K, tg), lod_thresholds=[0.0, 3.0, 8.0, 19.0], size=2048, decal_size=512, ground=0.0, res=1.8, surface='metal', metal=True, shaders=C._lit(shaders(), C.Ambient(m0, 0.0)), decal_imgs={}, hulls=hulls, stock={}, normal_strength=.95, atlases={'main': dict(size=2048, fill=.86), 'int': dict(size=2048, fill=.86)})
