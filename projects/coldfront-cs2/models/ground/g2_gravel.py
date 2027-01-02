"""g2_gravel.py: gravel of the ford track, shoulders and depot yard; basalt ballast of the rail bed; coal ash and clinker of the steam depot.

Every stone is a body of its own: a block cut by straight planes, its edges rounded by `rd`, laid without overlap (throw) and pressed into a bed of fines whose level swings over 20 to 80 u. So size sorting, wheel marks and drifts come out of one field, and the height is true.
gravel: half of it broken, half rolled; heaps of coarse stones, lanes of fines, stones thrown up beside the wheel marks. ballast: one dark grey basalt; large and small sorted, brake dust as a film. ash: tipped clinker against trodden lanes.
The height handed to the blend is not the one of the normals: it weighs the lie of the ground (heaps, lanes) more than the single stone, and is spread evenly.
AI-generated for skink52. Rendered in software, not seen in CS2."""
import math
import numpy as np, numba as nb
from gtex import *
N, U = 2048, 512.0


@nb.njit(cache=True)
def _throw(X, Y, A, P, G, gap, U):
    """keeps the stones, first come first served, that stand `gap` times the sum of their radii from all others. P chance"""
    hd = np.full((G, G), -1, np.int64); nx = np.full(len(X), -1, np.int64); ok = np.zeros(len(X), np.bool_); c = U / G
    for k in range(len(X)):
        if P[k] <= 0: continue
        i, j = int(X[k] / c) % G, int(Y[k] / c) % G; good = True
        for di in range(-1, 2):
            for dj in range(-1, 2):
                q = hd[(j + dj) % G, (i + di) % G]
                while q >= 0 and good:
                    dx, dy = abs(X[q] - X[k]), abs(Y[q] - Y[k]); dx, dy = min(dx, U - dx), min(dy, U - dy); r = gap * (A[q] + A[k])
                    if dx * dx + dy * dy < r * r: good = False
                    q = nx[q]
                if not good: break
            if not good: break
        if good: ok[k] = True; nx[k] = hd[j, i]; hd[j, i] = k
    return ok


@nb.njit(parallel=True, fastmath=True, cache=True)
def _rocks(X, Y, A, Z, T0, TX, TY, DX, DY, RD, SL, rd, N, S, H, I, E, Q):
    """blocks cut by planes, the highest wins -> H height, I stone, E distance to its outline (units), Q which plane (0 top)"""
    for b in nb.prange(16):
        r0, r1 = b * N // 16, (b + 1) * N // 16
        for k in range(len(X)):
            R = A[k] * 1.3 * S
            for y in range(int(Y[k] - R) - 1, int(Y[k] + R) + 2):
                yy = y % N
                if yy < r0 or yy >= r1: continue
                for x in range(int(X[k] - R) - 1, int(X[k] + R) + 2):
                    u, v = (x - X[k]) / S / A[k], (y - Y[k]) / S / A[k]; h = T0[k] + TX[k] * u + TY[k] * v; m = h; f = 0; s = math.exp(-h / rd[k]); e = 9.0
                    for q in range(DX.shape[1]):
                        d = RD[k, q] - u * DX[k, q] - v * DY[k, q]; e = min(e, d); h = SL[k, q] * d; s += math.exp(-h / rd[k])
                        if h < m: m = h; f = q + 1
                    if e < 0: continue
                    z = Z[k] - rd[k] * math.log(s) * A[k]; xx = x % N
                    if z > H[yy, xx]: H[yy, xx] = z; I[yy, xx] = k; E[yy, xx] = e * A[k]; Q[yy, xx] = f


class Bed:
    """a bed of stones: add() throws them in, one size after the other"""
    def __init__(s, t): s.t = t; s.X, s.Y, s.A = [np.zeros(0)] * 3; s.P = []

    def add(s, key, n, size, spread=.2, where=None, sink=(.0, .3), top=.0, gap=.9, rd=.10, faces=7, tilt=.22, flat=.5, steep=(.7, 2.6), kind=0, level=None, lock=True):
        """n tries of stones `size` across. top: height of the crown over the bed's 0; sink: how much lower single ones lie, in radii; level a field they follow; lock: they keep clear of all stones before them"""
        t = s.t; r = t.rng('rock', key); a = np.clip(size * np.exp(r.normal(0, spread, n)), size * .6, size * 1.6) / 2; a = np.sort(a)[::-1].copy(); x, y = r.uniform(0, U, (2, n)); j, i = (y * t.S).astype(int) % N, (x * t.S).astype(int) % N; p = np.ones(n) if where is None else np.where(r.random(n) < where[j, i], 1., 0.)
        G = int(U / 7); m = len(s.X) if lock else 0; X, Y, A = (np.concatenate([u, v]) if lock else v for u, v in ((s.X, x), (s.Y, y), (s.A, a))); ok = _throw(X, Y, A, np.concatenate([np.ones(m), p]), G, gap, U)[m:]; x, y, a, i, j = x[ok], y[ok], a[ok], i[ok], j[ok]; n = len(x)
        if lock: s.X, s.Y, s.A = np.concatenate([s.X, x]), np.concatenate([s.Y, y]), np.concatenate([s.A, a])
        w = (np.arange(faces) + r.uniform(-.38, .38, (n, faces))) * 2 * math.pi / faces + r.uniform(0, 6.3, (n, 1)); el = r.uniform(.66, 1, n)[:, None]; th = r.uniform(0, math.pi, n)[:, None]; T0 = flat * r.uniform(.75, 1.3, n); RD = r.uniform(.74, 1.0, (n, faces)) * (1 - (1 - el) * np.cos(w - th) ** 2)
        s.P.append(dict(x=x, y=y, a=a, z=top - T0 * a - r.uniform(*sink, n) * a + (0 if level is None else level[j, i]), t0=T0, tx=r.normal(0, tilt, n), ty=r.normal(0, tilt, n), dx=np.cos(w), dy=np.sin(w), rdi=RD, sl=r.uniform(*steep, (n, faces)), rd=np.full(n, rd), kind=np.full(n, kind), v=r.normal(0, 1, n).clip(-2, 2), v2=r.random(n))); return s

    def draw(s):
        g = lambda k: np.concatenate([p[k] for p in s.P]); s.a, s.kind, s.v, s.v2 = g('a'), g('kind'), g('v').astype(F), g('v2').astype(F); H = np.full((N, N), -99, F); I = np.full((N, N), -1, np.int32); E = np.zeros((N, N), F); Q = np.zeros((N, N), np.int32); f = max(p['dx'].shape[1] for p in s.P)
        pad = lambda k, c: np.concatenate([np.pad(p[k], ((0, 0), (0, f - p[k].shape[1])), constant_values=c) for p in s.P]); _rocks(g('x') * s.t.S, g('y') * s.t.S, s.a, g('z'), g('t0'), g('tx'), g('ty'), pad('dx', 0), pad('dy', 0), pad('rdi', 2), pad('sl', 9), g('rd'), N, s.t.S, H, I, E, Q); s.H, s.I, s.E, s.Q = H, I, E, Q
        r = s.t.rng('facet'); s.f = r.normal(0, 1, 65536).astype(F)[(I * 13 + Q * 7919) % 65536]; return s


def pal(cols, share, v): p = np.cumsum(np.array(share, float) / sum(share)); return np.stack([C(c) for c in cols])[np.searchsorted(p, v).clip(0, len(cols) - 1)].astype(F)


def wheels(t, key, ways, half=37.5, bend=9.0):
    """pairs of wheel marks that never end: each way (p, q) runs p pictures across and q up until it meets itself, so there is no arc to find again. half = half the distance of the wheels (truck: 75 u); 0 = one lane"""
    r = t.rng('wheel', key); L = []
    for p, q in ways:
        W = np.array([p, q]) * U; l = float(np.hypot(*W)); n = int(l / 6); s = np.arange(n + 1) / n; o = np.array([-W[1], W[0]]) / l; a = r.uniform(0, U, 2); w = sum(bend / m * math.sin(r.uniform(0, 6.28)) * np.sin(2 * math.pi * m * s) + bend / m * np.cos(2 * math.pi * m * s + r.uniform(0, 6.28)) for m in (1, 2, 3))
        for h in ((-half, half) if half else (0,)):
            P = a + s[:, None] * W + (w + h)[:, None] * o
            for u, v in zip(P, P[1:]): f = np.floor(u / U) * U; L.append([tuple(u - f), tuple(v - f)])
    return L


def spread(h, k=.65):
    """the height used for blending: same order as h, but the values lie evenly (k of the way), so that snow and mud climb step by step and not all at once"""
    q = np.percentile(h[::4, ::4], np.linspace(.2, 99.8, 257)); q += np.arange(257) * 1e-6; return h * (1 - k) + k * (q[0] + (q[-1] - q[0]) * np.interp(h, q, np.linspace(0, 1, 257)).astype(F))


def pack(t, c, h, ro, ao, hb, k=1.2, keep=.85): return dict(unit=512, col=t.level(c, .30, keep), nrm=t.normal(h, k), rough=np.clip(ro, .06, .98), h=spread(hb), ao=ao)


def dust(t, c, h, over, col, k, up=.5):
    """fine dust: lies on what is flat and on what is low"""
    a, b = t.ang(h); s = 1 / np.sqrt(1 + a * a + b * b); return mix(c, col, (k * (1 - ss(.0, up, over)) * ss(.55, .95, s)))


def grit(t, key, n=(90000, 150000), size=(.95, .62), top=0.0):
    """the small end of the sizes: crumbs of 2 to 4 texels"""
    B = Bed(t)
    for i, (m, s) in enumerate(zip(n, size)): B.add('%s%d' % (key, i), m, s, .18, top=top - .05 * i, sink=(0, .6), gap=.75, rd=.2, faces=5, flat=.7)
    return B.draw()


def gravel():
    t = T(512, N, 'gravel'); b, g = t.noise('b', .6, 6, 1.0), t.grain('g', .10); d = t.noise('drift', 9, 100, .9); d2 = t.noise('d2', 5, 24, .9)
    wl = t.lines(wheels(t, 'w', ((2, 1), (-1, 2))), 24) + 1.2 * d2; on = ss(-.9, 1.1, t.noise('on', 40, 200, .8)); tr = (1 - ss(3.5, 8.5, wl)) * on; side = ss(6, 9, wl) * (1 - ss(11, 18, wl)) * on      # marks, and the stones thrown up beside them
    heap = np.clip(-.95 * d - .95 * tr + .75 * side, -2, 2); fz = -.20 - .15 * heap + .06 * d2; big = sat(.34 + .36 * heap); mid = sat(.70 + .28 * heap); B = Bed(t); k = dict(tilt=.34, gap=.84)
    sharp, rolled = dict(k, rd=.045, faces=6, steep=(.9, 3.4)), dict(k, rd=.12)                       # quarry stone and river stone
    B.add('5', 9000, 3.7, .10, big * .5, (.1, .5), .85, level=-.1 * tr, **sharp)
    for q, f, sh in (('4', .5, sharp), ('4r', .4, rolled)): B.add(q, 22000, 2.9, .16, big * f, (.0, .5), .70, level=-.15 * tr, **sh)
    for q, sh in (('3', sharp), ('3r', rolled)): B.add(q, 36000, 2.0, .16, mid * .8, (.0, .5), .58, level=-.1 * tr, **sh)
    B.add('2', 70000, 1.45, .16, sat(.9 + .2 * heap), (0, .5), .47, level=.4 * fz, **sharp).add('2r', 60000, 1.4, .16, sat(.9 + .2 * heap), (0, .5), .47, level=.4 * fz, **rolled).add('1', 170000, .95, .16, None, (0, .5), .36, level=.6 * fz, **dict(rolled, gap=.82))
    B.draw(); G = grit(t, 'g'); bed = fz + (.34 - .14 * tr) * np.maximum(G.H, -.35) + .03 * b; h = np.maximum(B.H, bed); k = B.H > bed; o = h - fz; h = h + .24 * heap - .25 * tr
    st = pal(('#66645f', '#726f69', '#5b5b5a', '#7a7770', '#67605a', '#85827a'), (5, 5, 4, 3, 1.2, 1.5), B.v2[B.I]) * np.exp(.10 * B.v[B.I] + .12 * B.f + .035 * b + .04 * g - .11 * heap)[..., None]; st *= (.72 + .28 * ss(0, .30, B.E))[..., None]
    gv = np.where(G.I >= 0, G.v[G.I], -1.0); fc = C('#615f5a') * np.exp(.17 * gv + .05 * b + .05 * g - .20 * heap + .03 * tr)[..., None]; c = np.where(k[..., None], st, fc); c = dust(t, c, h, o, C('#6f6d68')[None, None] * np.exp(.06 * g - .06 * heap)[..., None], .55)
    lee = sat(t.blur(h, 1.2) - h) * 2; fr = ss(-.6, 2.2, t.noise('frost', 3, 60, .7) + .35 * d2 + .5 * b) * (1 - ss(.1, .6, o)); fr = sat(.26 * fr + .34 * fr * lee); c = mix(c, C('#8a8d92')[None, None] * np.exp(.10 * g)[..., None], fr)      # rime: pale and cold, on the fines and in the lee of stones
    low = ss(.9, 1.9, -heap + .3 * d2) * (1 - k); ao = t.ao(h, (.4, 1.1, 2.6), .95); c = c * ((.52 + .48 * ao) * (1 - .10 * low))[..., None]; ro = np.where(k, .80 - .05 * B.f, .93 - .22 * low) + .02 * b; return dict(gravel=pack(t, c, h, ro, ao, .8 * h + .24 * heap + .05 * b))


def ballast():
    t = T(512, N, 'ballast'); b, g = t.noise('b', .6, 5, 1.0), t.grain('g', .10); d = t.noise('drift', 26, 90, .8); d2 = t.noise('d2', 6, 26, .9); film = ss(-.8, 2.2, t.noise('film', 24, 90, .8) + .35 * d2); B = Bed(t); lv = .30 * d2 - .10 * d      # d: + small stone, sunken; - large stone
    d = np.clip(d, -1.8, 1.5); fz = -1.05 + .14 * d + .10 * d2; k = dict(rd=.03, tilt=.5, faces=6, level=lv, flat=.62, steep=(.8, 3.2))
    B.add('5', 30000, 3.9, .08, sat(.22 - .30 * d), (0, .6), .85, gap=.74, **k).add('4', 60000, 3.2, .10, sat(.55 - .5 * d), (0, .7), .70, gap=.68, **k).add('3', 120000, 2.6, .12, sat(1.05 - .18 * d), (0, .8), .50, gap=.66, **k).add('2', 130000, 1.8, .15, None, (0, .8), .25, gap=.64, **k).add('0', 90000, 2.8, .15, None, (0, .5), -.12, gap=.60, **dict(k, lock=False))
    B.draw(); G = grit(t, 'g'); bed = fz + .34 * np.maximum(G.H, -.35) + .03 * b; h = np.maximum(B.H, bed); k = B.H > bed; dep = ss(-1.0, .7, h - lv * .6); h = h - .30 * d
    st = pal(('#383736', '#403f3d', '#302f2f', '#484643', '#423c37'), (5, 5, 4, 1.6, .7), B.v2[B.I]) * np.exp(.11 * B.v[B.I] + .25 * B.f + .04 * b + .05 * g - .14 * d)[..., None]; st *= (1 + .16 * np.exp(-((B.E - .3) / .25) ** 2) * ss(-.5, 1, B.v[B.I]))[..., None]      # broken edges, a little lighter
    gv = np.where(G.I >= 0, G.v[G.I], -1.0); fc = C('#383431') * np.exp(.14 * gv + .06 * b + .06 * g)[..., None]; c = np.where(k[..., None], st, fc)
    c = mix(c, c * .35 + C('#4e4338')[None, None] * .65 * np.exp(.08 * g)[..., None], .42 * film); c = dust(t, c, h, -np.ones_like(h), C('#474039')[None, None] * np.exp(.08 * g)[..., None], .45 * sat(.25 + .5 * d))
    ao = (.50 + .50 * dep) * t.ao(h, (.5, 1.4, 3), .95); c = c * (.45 + .55 * ao)[..., None]; ro = np.where(k, .70 - .08 * B.f + .12 * film, .93) + .02 * b; return dict(ballast=pack(t, c, h, ro, ao, .65 * h - .42 * d + .15 * d2))


def ash():
    t = T(512, N, 'ash'); b, g = t.noise('b', .6, 5, 1.0), t.grain('g', .10); d = t.noise('drift', 14, 80, .8); d2 = t.noise('d2', 6, 26, .9)
    wl = t.lines(wheels(t, 'w', ((1, 2),)), 26) + 2.6 * d2; fl = t.lines(wheels(t, 'foot', ((2, -1),), 0, 22), 30) + 5 * d2; wk = np.maximum(1 - ss(4, 11, wl), .8 * (1 - ss(7, 20, fl))) * ss(-.8, 1.5, t.noise('on', 30, 160, .8)); side = ss(7, 11, wl) * (1 - ss(13, 22, wl))      # wheel marks and footpaths: ground to dust
    tip = np.clip(.8 * d + .6 * side - 1.1 * wk, -2, 2); dip = ss(1.0, 2.6, -t.noise('pud', 24, 80, .5) - .5 * tip); B = Bed(t); base = .22 * d2 * (1 - .6 * wk) + .22 * tip - .8 * dip; k = dict(rd=.08, tilt=.45, level=base, steep=(.8, 3))
    B.add('5', 13000, 4.3, .12, sat(.10 + .60 * tip), (.0, .4), 1.15, gap=.9, **k).add('4', 34000, 3.0, .2, sat(.14 + .9 * tip), (.0, .4), .98, **k).add('3', 90000, 2.0, .22, sat(.30 + .9 * tip), (0, .45), .78, **k).add('2', 150000, 1.2, .2, sat(.55 + .6 * tip), (0, .5), .55, **k)
    B.add('coal', 14000, 1.6, .22, sat(.22 + .25 * tip) * (1 - dip), (0, .4), .42, rd=.03, tilt=.5, faces=5, kind=1, level=base); B.draw(); G = grit(t, 'g'); bed = base + (.40 - .22 * wk) * np.maximum(G.H, -.35) + .03 * b; coal = B.kind[B.I] == 1
    pores = ss(.3, 1.3, t.noise('por', .5, 1.8, .4)); knob = t.noise('knob', .8, 3, .6); H = B.H - np.where(coal, 0, .17 * pores + .10 * knob); h = np.maximum(H, bed); k = H > bed
    st = pal(('#3a3837', '#333130', '#454340', '#403632', '#48392f', '#2c2b2a'), (6, 7, 1.6, 1.9, .3, 6), B.v2[B.I]) * np.exp(.10 * B.v[B.I] + .09 * B.f + .05 * b + .05 * g - .36 * pores - .10 * tip)[..., None]; st = np.where(coal[..., None], C('#1f1f20') * np.exp(.22 * B.f)[..., None], st)
    gv = np.where(G.I >= 0, G.v[G.I], -1.0); fc = mix(C('#2a2827')[None, None], C('#333130')[None, None], sat(.40 + .34 * wk - .26 * tip)) * np.exp(-.09 * tip + (.20 - .09 * wk) * gv + .05 * b + .06 * g)[..., None]
    film = ss(.93, 1.0, dip + .05 * b + .04 * d2 - .05) * (1 - k); fc = mix(fc, C('#303134')[None, None], .35 * film); c = np.where(k[..., None], st, fc); ao = t.ao(h, (.5, 1.3, 3), .95); c = c * (.5 + .5 * ao)[..., None]; ro = np.where(k, np.where(coal, .44 - .06 * B.f, .87), mix(.93 - .06 * wk, .50 + .08 * b, film)) + .02 * b; return dict(ash=pack(t, c, h, ro, ao, .8 * h + .22 * tip + .07 * b))
