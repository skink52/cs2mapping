"""banks2.py: river banks, stone faces, road ramps and the seam where stone meets ground, as smooth blended meshes made from numbers.

  bank(line, side, height, water, bed, ...)      a river bank from the flat behind it to under water          -> Patch
  face(line, side, top, height, ...)             a stone-faced bank or quay: batter, rounded coping, heap at its foot -> Patch
  ramp(bridge, road, height, ...)                joins a bridge end to a road at any height and angle without a step -> Patch
  collar(line, height, ...)                      earth and snow heaped against the foot of a wall, pier or stone  -> Patch
  blown_site(C=None), bridge_ramps(C)            all of it for the blown bridge / for every other bridge of the layout -> [Patch]
  plan(C), build(C)                              the two calls for ground.py: before the sheet is made, after it is written (see HOOK below)
  write(C, patch, key), cut(C, patch), lift(C, field)     one patch into the map, its area out of the sheet, its heights into the raster of the ground

How it works. Bank, Ramp and Heap are features that change a height: z = f(x, y, z). A Field is the ground with features laid on it, one after the other, so a ramp runs into a bank and a heap lies on
both without a seam. mesh() covers what they changed with triangles of 6 to 32 u, finer where the ground bends or its paint changes, and stops on whole 32 u cells of the terrain sheet: there height,
slope, normal and paint are the sheet's own. So the hole in the sheet is made of whole cells and no edge can show. Where a bridge stands, the ground under it keeps its own height, and a closed
wall joins the two. Face and collar are strips that lie on the ground with their rims tucked under it.
A Patch has: V (n,3), F (m,3), N normals, UV in units, W weights (earth, stone, snow, wet; the first three add up to 1), K kind of each face (GROUND, ROAD, WALL), rects (what to cut out of the sheet),
outline [polygons], hulls [(plan polygon, z0, z1)], z(x, y) the walked height (-1e9 outside), skirt() the strip under the sheet's edge, notes, kerbs.
HOOK for ground.py build(C): first line `import banks2; banks2.plan(C)`, after terrain(...) `banks2.build(C)`.
Needs numpy and scipy only; ctx, shapes and ground_* are touched only by the functions that take C. AI-generated for skink52. Checked offline, not compiled, not seen in CS2."""
import math
import numpy as np
from scipy import ndimage as ndi
from scipy.interpolate import RectBivariateSpline, PchipInterpolator
from scipy.spatial import Delaunay, cKDTree

GRID, LONG, BEND, LEAST, FADE = 32.0, 31.5, 10.0, 5.0, 62.0          # cell of the sheet; longest edge, largest turn of the normal along an edge (degrees), shortest edge that is still halved; way from the rim to the full feature
GROUND, ROAD, WALL = 0, 1, 2
EARTH, STONE, SNOW, WET = 0, 1, 2, 3
CUTS = {'asphalt': (.79, .60, .44, .28), 'sett': (.86, .60, .44, .28), 'slab': (.80, .60, .44, .28), 'lane': (.76, .44, .20)}      # as in ground.py: lines of a road's strips
SURFACE = {'asphalt': 'asphalt', 'cobble': 'sett', 'slab': 'slab', 'dirt': 'lane', 'path': 'lane', 'gravel': 'lane'}
BANK_MAT, BANK_VMAT, BANK_UNITS = 'cf_br_bank', 'materials/models/coldfront/bridge/cf_br_bank.vmat', 256


# ------------------------------------------------------------------ small tools
def ss(a, b, x): t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def unit(v): v = np.asarray(v, float); return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
def left(d): return np.array((-d[1], d[0]))
def turn(a, b): return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def noise(x, y, L, seed=0, octaves=3):
    """smooth noise, about -1..1, waves of L units and shorter"""
    out, amp, tot = 0.0, 1.0, 0.0; x, y = np.asarray(x, float), np.asarray(y, float)
    for o in range(octaves):
        u, v = x * 2 ** o / L + 37.7 * o + seed * 11.3, y * 2 ** o / L - 21.1 * o + seed * 7.9; i, j = np.floor(u), np.floor(v); a, b = u - i, v - j; a, b = a * a * a * (a * (a * 6 - 15) + 10), b * b * b * (b * (b * 6 - 15) + 10); i, j = i.astype(np.int64), j.astype(np.int64)
        def h(p, q): n = (p * 374761393 + q * 668265263 + (seed + 31 * o) * 1442695041) & 0xffffffff; n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff; return ((n ^ (n >> 16)) & 0xffff) / 32767.5 - 1
        out = out + amp * ((h(i, j) * (1 - a) + h(i + 1, j) * a) * (1 - b) + (h(i, j + 1) * (1 - a) + h(i + 1, j + 1) * a) * b); tot += amp; amp *= .5
    return np.clip(out / tot * 1.6, -1, 1)


def inside(x, y, p):
    """points in a polygon"""
    p = np.asarray(p, float); r = np.zeros(np.shape(x), bool)
    for (x0, y0), (x1, y1) in zip(p, np.roll(p, -1, 0)):
        if y0 != y1: r ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return r


def project(x, y, line, attrs=None, closed=False):
    """nearest place on a broken line -> distance, arc length, side (+1 left), and attrs (rows for each corner) there"""
    P = np.asarray(line, float)[:, :2]; A = None if attrs is None else np.asarray(attrs, float)
    if closed: P = np.vstack([P, P[:1]]); A = None if A is None else np.vstack([A, A[:1]])
    x, y = np.ravel(np.asarray(x, float)), np.ravel(np.asarray(y, float)); a, e = P[:-1], np.diff(P, axis=0); n2 = np.maximum((e ** 2).sum(1), 1e-12); s0 = np.r_[0, np.cumsum(np.sqrt(n2))]; D, I, T = np.empty(len(x)), np.empty(len(x), int), np.empty(len(x))
    if len(x) * len(a) > 40000 and len(a) > 12:                                              # many of both: only the segments with the nearest marks (a mark every 6 u) are looked at
        L = np.sqrt(n2); m = np.maximum(1, np.ceil(L / 6)).astype(int); g = np.repeat(np.arange(len(a)), m + 1); t = np.concatenate([np.linspace(0, 1, q + 1) for q in m]); c = g[cKDTree(a[g] + e[g] * t[:, None]).query(np.stack([x, y], 1), k=3)[1]]; dx, dy = x[:, None] - a[c, 0], y[:, None] - a[c, 1]; ex, ey = e[c, 0], e[c, 1]
        t = np.clip((dx * ex + dy * ey) / n2[c], 0, 1); d = np.hypot(dx - t * ex, dy - t * ey); i = d.argmin(1); r = np.arange(len(x)); D, I, T = d[r, i], c[r, i], t[r, i]
    else:
        for k in range(0, len(x), 20000):
            q = slice(k, k + 20000); dx, dy = x[q, None] - a[None, :, 0], y[q, None] - a[None, :, 1]; t = np.clip((dx * e[:, 0] + dy * e[:, 1]) / n2, 0, 1); d = np.hypot(dx - t * e[:, 0], dy - t * e[:, 1]); i = d.argmin(1); r = np.arange(len(i)); D[q], I[q], T[q] = d[r, i], i, t[r, i]
    sd = np.sign(e[I, 0] * (y - a[I, 1]) - e[I, 1] * (x - a[I, 0])); sd[sd == 0] = 1; s = s0[I] + T * np.sqrt(n2[I]); return (D, s, sd) if A is None else (D, s, sd, A[I] + (A[I + 1] - A[I]) * T[:, None])


def arcs(line): return np.r_[0, np.cumsum(np.hypot(*np.diff(np.asarray(line, float)[:, :2], axis=0).T))]


def at_arc(line, s):
    """place and direction at an arc length; the direction is the mean over 24 u each way, past the ends the line goes on straight"""
    P = np.asarray(line, float)[:, :2]; q = arcs(P)
    def p(s): return np.array([np.interp(s, q, P[:, 0]), np.interp(s, q, P[:, 1])]) if 0 <= s <= q[-1] else P[0] - unit(P[1] - P[0]) * -s if s < 0 else P[-1] + unit(P[-1] - P[-2]) * (s - q[-1])
    return p(s), unit(p(s + 24) - p(s - 24))


def round_line(line, step=24.0, soft=60.0):
    """a broken line as a smooth one with corners step apart; the ends stay"""
    P = np.asarray(line, float)[:, :2]; q = arcs(P); n = max(3, int(round(q[-1] / 6)) + 1); s = np.linspace(0, q[-1], n); p = np.stack([np.interp(s, q, P[:, k]) for k in (0, 1)], 1); k = soft / (s[1] - s[0]); pad = int(3 * k) + 1
    ext = np.vstack([2 * p[0] - p[pad:0:-1] if n > pad else np.repeat(p[:1], pad, 0), p, 2 * p[-1] - p[-2:-pad - 2:-1] if n > pad else np.repeat(p[-1:], pad, 0)]); p = np.stack([ndi.gaussian_filter1d(ext[:, k_], k)[pad:pad + n] for k_ in (0, 1)], 1); q = arcs(p); m = max(2, int(math.ceil(q[-1] / step)) + 1); s = np.linspace(0, q[-1], m)
    return np.stack([np.interp(s, q, p[:, k]) for k in (0, 1)], 1)


def many(height):
    """a height function that may take only single numbers, for arrays"""
    def f(x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        try: z = height(x, y)
        except (TypeError, ValueError): z = None
        return np.asarray(z, float) if z is not None and np.shape(z) == x.shape else np.array([float(height(a, b)) for a, b in zip(x.ravel(), y.ravel())]).reshape(x.shape)
    return f


class Grid:
    """heights on a square grid, bilinear: z[row y][col x]"""
    def __init__(self, x0, y0, step, Z): self.x0, self.y0, self.h, self.Z = float(x0), float(y0), float(step), np.asarray(Z, float)

    def __call__(self, x, y):
        Z = self.Z; u, v = np.clip((np.asarray(x, float) - self.x0) / self.h, 0, Z.shape[1] - 1.0001), np.clip((np.asarray(y, float) - self.y0) / self.h, 0, Z.shape[0] - 1.0001); i, j = u.astype(int), v.astype(int); a, b = u - i, v - j
        return Z[j, i] * (1 - a) * (1 - b) + Z[j, i + 1] * a * (1 - b) + Z[j + 1, i] * (1 - a) * b + Z[j + 1, i + 1] * a * b


def sheet32(height, g=GRID):
    """the terrain sheet where it has been cut: bilinear between its corners on multiples of 32"""
    T = many(height)
    def f(x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); i, j = np.floor(x / g), np.floor(y / g); a, b = x / g - i, y / g - j; return (T(i * g, j * g) * (1 - a) + T(i * g + g, j * g) * a) * (1 - b) + (T(i * g, j * g + g) * (1 - a) + T(i * g + g, j * g + g) * a) * b
    return f


class Soft:
    """a height function without its kinks: the Gaussian mean over `sigma` units as a spline, so slope and curvature are smooth. At quays and walls (steeper than 1.2) it is the height itself"""
    def __init__(self, height, box, sigma=16.0, step=8.0):
        x0, y0, x1, y1 = box; m = 4 * sigma; self.xs, self.ys = (np.arange(math.floor((a - m) / step), math.ceil((b + m) / step) + 1) * step for a, b in ((x0, x1), (y0, y1))); X, Y = np.meshgrid(self.xs, self.ys); Z = height(X, Y); self.T = height
        gy, gx = np.gradient(Z, step); wall = ndi.gaussian_filter(ndi.maximum_filter((np.hypot(gx, gy) > 1.2).astype(float), 9), 1.5); self.any = wall.max() > .01; self.m = Grid(self.xs[0], self.ys[0], step, np.clip(1 - 1.4 * wall, 0, 1)); self.s = RectBivariateSpline(self.ys, self.xs, ndi.gaussian_filter(Z, sigma / step))

    def __call__(self, x, y):
        z = self.s.ev(np.asarray(y, float), np.asarray(x, float))
        if self.any: m = self.m(x, y); z = z * m + self.T(x, y) * (1 - m)
        return z


# ------------------------------------------------------------------ features: what changes the ground
class Feature:
    """z = apply(x, y, z): new height; paint(...) changes the weights; box = where it acts; low = [(polygon, cap)]: plan areas where it stands back (a bridge, the water side of a quay), cap = highest ground there;
    ledges = [(a, b)]: edges of quays, the ground on the left;
    lines = lines the mesh follows; size(x, y) = largest edge it wants; road(x, y) = True on its road"""
    low, lines, ledges = (), (), (); hulls = (); notes = (); fine = 0.0
    def apply(self, x, y, z): return z
    def paint(self, x, y, z, slope, W): return W
    def size(self, x, y): return np.full(np.shape(x), 99.0)
    def road(self, x, y): return np.zeros(np.shape(x), bool)


class Bank(Feature):
    """the bank of a river. line = middle of the river; side +1 left, -1 right of it; half = half the width of the bed. Follows `height` within `most` units (paths, clips and nav were made for that):
    rounds crest and foot, lets both wander, hangs the turf over the crest here and there"""
    def __init__(self, line, side, height, water, bed, half, slope=.42, start=0.0, end=None, fade=110.0, bays=8.0, lip=2.3, most=5.6, calm=(), back=84.0, seed=0, sigma=17.0, stones=1.0):
        self.T, self.side, self.water, self.bed, self.half, self.most, self.seed, self.back, self.stones, self.lip_, self.bays = many(height), side, water, bed, half, most, seed, back, stones, lip, bays
        P = np.asarray(line, float)[:, :2]; q = arcs(P); self.start, self.end, self.fade = start, q[-1] if end is None else end, fade; self.line = round_line(P, 32.0, 40.0); self.calm = calm; r = half + 300 + back; k = (arcs(self.line) > self.start - 60) & (arcs(self.line) < self.end + 60); L = self.line[k] if k.any() else self.line
        # the crest: where the ground behind bends down to the water, looked up in the height itself every 24 u and then drawn smooth
        ln = self.line; s = np.arange(0, arcs(ln)[-1] + 1, 24.0); d = np.arange(half - 30, half + 330, 6.0); at = [at_arc(ln, v) for v in s]; p = np.array([a for a, _ in at]); n = np.array([left(u) * side for _, u in at]); XY = p[:, None] + n[:, None] * d[None, :, None]; Z = ndi.gaussian_filter1d(self.T(XY[..., 0], XY[..., 1]), 1.6, axis=1)
        want = half + (np.median(Z[:, -12:], 1) - bed) / slope; c2 = np.gradient(np.gradient(Z, 6.0, axis=1), 6.0, axis=1); c2 = np.where(np.abs(d[None] - want[:, None]) < 70, c2, 0); c2[:, :4] = 0; crest = np.where(c2.min(1) < -.002, d[c2.argmin(1)], np.clip(want, half + 30, half + 280)); crest = ndi.gaussian_filter1d(ndi.median_filter(crest, 5, mode='nearest'), 2.5, mode='nearest')
        self.cs, self.crest = s, crest; r = half + 60 + np.abs(crest).max() - half + back; self.box = (*(L.min(0) - r), *(L.max(0) + r)); self.soft = Soft(self.T, self.box, sigma); e = crest[(s >= self.start) & (s <= self.end)]; self.notes = ['bank: crest %.0f to %.0f u from the middle of the river' % (e.min(), e.max())]
        self.lines = [np.array([at_arc(ln, v)[0] + left(at_arc(ln, v)[1]) * side * (np.interp(v, s, crest) + o) for v in np.arange(self.start + 20, self.end - 19, 22.0)]) for o in (4.0, -11.0)] if lip else []

    def where(self, x, y):
        d, s, sd = project(x, y, self.line); d = np.where(sd == self.side, d, -d); c = np.interp(s, self.cs, self.crest); w = ss(self.start, self.start + self.fade, s) * (1 - ss(self.end - self.fade, self.end, s)) * (1 - ss(c + self.back * .3, c + self.back, d)) * ss(self.half - 66, self.half - 24, d); return d, s, c, w

    def quiet(self, x, y):
        """1 on a trodden way or a ford: no lip and no bays there"""
        k = np.zeros(len(np.ravel(x)))
        for ln, r in self.calm: k = np.maximum(k, 1 - ss(r, r + 60, project(x, y, ln)[0]))
        return k

    def apply(self, x, y, z):
        d, s, c, w = self.where(x, y); on = w > 0; out = z.copy()
        if not on.any(): return out
        x, y, d, c, w, z = x[on], y[on], d[on], c[on], w[on], z[on]; t = self.soft(x, y); k = 1 - self.quiet(x, y); q = d - c                                   # q: from the crest, + inland
        f = 6.0; sl = np.minimum(np.hypot(self.soft(x + f, y) - self.soft(x - f, y), self.soft(x, y + f) - self.soft(x, y - f)) / (2 * f), .6); b = self.bays * k * (.72 * noise(x, y, 190, 3 + self.seed, 2) + .42 * noise(x, y, 74, 5 + self.seed, 2)); a = self.lip_ * k * ss(-.35, .45, noise(x, y, 150, 8 + self.seed, 2))
        v = t + b * sl + a * (np.exp(-((q - 7) / 11) ** 2) - 1.05 * np.exp(-((q + 12) / 11) ** 2)) + .9 * noise(x, y, 66, 11 + self.seed, 2) * (1 - ss(20, 60, q)); rel = t - self.water; v = v + self.stones * 1.0 * k * noise(x, y, 40, 14, 1) * np.exp(-((rel + 1) / 9) ** 2)
        e = v - self.T(x, y); g = np.abs(e); e = np.sign(e) * np.where(g < 4.2, g, 4.2 + (self.most - 4.2) * np.tanh((g - 4.2) / (self.most - 4.2))); out[on] = z + w * e; return out

    def paint(self, x, y, z, slope, W):
        d, s, c, w = self.where(x, y); on = w > 0
        if not on.any(): return W
        q = (d - c)[on]; k = 1 - self.quiet(x[on], y[on]); u = w[on] * k; w2 = W[on]; n = noise(x[on], y[on], 60, 21, 3)
        lipped = np.exp(-((q + 11) / 9) ** 2) * ss(-.35, .45, noise(x[on], y[on], 150, 8 + self.seed, 2)) * u; w2[:, SNOW] *= 1 - .8 * lipped; ledge = np.exp(-((q - 10) / 16) ** 2) * u; w2[:, SNOW] = np.maximum(w2[:, SNOW], np.clip(.9 + .15 * n, 0, 1) * ledge * (1 - lipped)); w2[:, EARTH] = 1 - w2[:, SNOW] - np.minimum(w2[:, STONE], 1 - w2[:, SNOW]); W[on] = w2; return W

    def size(self, x, y):
        d, s, c, w = self.where(x, y); r = self.soft(x, y) - self.water; return np.where(w <= 0, 99.0, np.where(np.abs(r + 1) < 11, 15.0, 24.0))


class End:
    """one edge line that a ramp starts or ends on. at = its middle, dir = plan direction from the bridge towards the road (both ends), w = width, z = height or f(t), grade = rise a unit along dir or f(t);
    t = offset to the left of dir"""
    def __init__(self, at, dir, w, z=0.0, grade=0.0): self.p, self.d, self.w = np.asarray(at, float)[:2], unit(np.asarray(dir, float)[:2]), float(w); self.z, self.g = (f if callable(f) else (lambda t, f=float(f): np.full(np.shape(t), f)) for f in (z, grade))
    def place(self, t): return self.p + left(self.d) * np.asarray(t, float)[..., None]


class Road:
    """a road to end on: line leading away from the bridge, its width, the height of its surface. end(s) = the edge line across it at arc length s, with its real heights and grades"""
    def __init__(self, line, w, height, kind='asphalt', first=0.0, id=None): self.line, self.w, self.T, self.kind, self.first, self.id = np.asarray(line, float)[:, :2], float(w), many(height), kind, first, id; self.length = arcs(self.line)[-1]
    def end(self, s, wider=0.0):
        p, d = at_arc(self.line, s); w = self.w + wider; t = np.linspace(-w / 2, w / 2, 25); q = p + left(d) * t[:, None]; z = lambda k: self.T(q[:, 0] + d[0] * k, q[:, 1] + d[1] * k); h, g = z(0.0), ndi.gaussian_filter1d((z(20.0) - z(-20.0)) / 40.0, 1.5, mode='nearest')
        return End(p, d, w, PchipInterpolator(t, h), PchipInterpolator(t, g))


class Ramp(Feature):
    """bridge = End; road = Road (the ramp grows along it until its grade is right) or End (it goes on straight, on its own plane). grade = steepest rise a unit; fall = steepest slope of the shoulders;
    low = [(polygon, cap)] where no earth may lie; run = shortest length; verge = how much wider than the road the crown is at the road's end;
    wrap = how far the shoulders reach back along the sides of the bridge (to the front of its abutment)"""
    def __init__(self, bridge, road, height, grade=.16, fall=.74, run=72.0, longest=520.0, low=(), ledges=(), verge=16.0, brow=30.0, toe=20.0, most=250.0, flat=.10, sigma=14.0, kerb=False, half=None, kind=None, soft=None, wrap=110.0):
        self.T = many(height); self.A = bridge; self.fall, self.brow, self.toe, self.low, self.ledges, self.kind = fall, brow, toe, list(low), list(ledges), kind or getattr(road, 'kind', None); self.own = getattr(road, 'id', None); self.half = half if half is not None else (road.w / 2 if isinstance(road, Road) else None); pick = None; k = max(run, .22 * max(bridge.w, road.w))
        while k <= longest:                                                                              # longer until neither the ramp nor the road under its end is too steep
            if isinstance(road, Road): B = road.end(road.first + k, verge)
            else: B = End(road.p + road.d * (k - run), road.d, road.w, lambda t, k=k: road.z(t) + road.g(t) * (k - run), road.g)
            self.set(B); g = self.steepest(); t = np.linspace(-B.w / 2, B.w / 2, 13); r = max(np.ptp(B.z(t)) / B.w, np.abs(B.g(t)).max()) if isinstance(road, Road) else 0.0; e = np.abs(np.concatenate([bridge.g(np.zeros(1)), B.g(t)])).max(); bad = max(0.0, g - max(grade, e * 1.02)) + max(0.0, r - flat) * (.5 if k < longest * .7 else .1) + .2 * max(0.0, .42 - self.fold())
            if pick is None or bad < pick[0] - 1e-6: pick = (bad, B, k)
            if bad <= 1e-6: break
            k += 16.0
        self.run = pick[2]; self.B = pick[1]; self.set(self.B); self.steep = self.steepest(); self.notes = ['ramp: %.0f u long, steepest %.3f' % (self.len, self.steep)] + (['RED ramp: %.3f is over the limit %.3f, longest length used' % (self.steep, grade)] if pick[0] > .002 and self.steep > grade * 1.02 else [])
        # rim of the crown as one closed line with its place (v, u) on the crown and the slope it leaves with
        v = np.linspace(0, 1, 49); u = np.linspace(-1, 1, 25); rim = np.concatenate([np.stack([v, -1 + 0 * v], 1), np.stack([1 + 0 * u, u], 1)[1:], np.stack([v[::-1], 1 + 0 * v], 1)[1:], np.stack([0 * u, u[::-1]], 1)[1:-1]]); P = self.place(*rim.T); h = self.crown(*rim.T); c = np.where(np.abs(rim[:, 1]) > .999, (h - self.crown(rim[:, 0], rim[:, 1] * .94)) / np.maximum(.03 * self.width(rim[:, 0]), 1e-6), 0.0)
        self.rim, self.att = P, np.stack([rim[:, 0], h, np.clip(c, -.5, .5)], 1); r = most; self.box = (*(P.min(0) - r), *(P.max(0) + r)); self.soft = Soft(self.T, self.box, sigma) if soft is None else soft; self.reach = self.reached(most); r = self.reach; self.box = (*(P.min(0) - r), *(P.max(0) + r))
        for a, b in self.ledges: q = np.array([a, b]); n = left(unit(b - a)); q = np.vstack([q - n * 160, q + n * 24]); self.box = (*np.minimum(self.box[:2], q.min(0) - 8), *np.maximum(self.box[2:], q.max(0) + 8))
        self.lines = [self.rim[np.r_[:49]], self.rim[48:73], self.rim[72:121], self.rim[np.r_[120:len(P), 0]]]; self.wrap = wrap
        if self.half: self.lines = [self.place(v, np.full(49, sg * min(self.half * f, self.B.w / 2 - 2) / (self.B.w / 2))) for f in (1.0, *CUTS.get(self.kind, (.6, .3))) for sg in (-1, 1)] + self.lines[1:2] + self.lines[3:]
        self.kerbs = [np.column_stack([self.place(v, 0 * v + sg * (1 - 14 / self.width(v))), self.crown(v, 0 * v + sg * (1 - 14 / self.width(v)))]) for sg in (-1, 1)] if kerb else []
        self.hulls = []; n = max(2, int(self.len / 64)); e = np.linspace(0, 1, n + 1); lo = float(np.min(self.T(*P.T))) - 24
        for a, b in zip(e, e[1:]): q = self.place(np.array([a, b, b, a]), np.array([-1, -1, 1, 1.])); self.hulls.append((q, lo, float(self.crown(np.array([a, b, b, a]), np.array([-1, -1, 1, 1.])).min()) - 2))

    def set(self, B):
        """both edges of the crown as cubic curves"""
        A = self.A; self.B = B; self.K = []
        for sg in (-1, 1): p, q = A.place(sg * A.w / 2), B.place(sg * B.w / 2); m = np.hypot(*(B.p - A.p)) * 1.02; self.K.append(np.array([p, m * A.d, 3 * (q - p) - 2 * m * A.d - m * B.d, 2 * (p - q) + m * A.d + m * B.d]))
        v = np.linspace(0, 1, 41); L = [np.hypot(*np.diff(self.edge(i, v), axis=0).T).sum() for i in (0, 1)]; self.len = float(np.mean(L)); self.m = m

    def edge(self, i, v): v = np.asarray(v, float)[..., None]; K = self.K[i]; return K[0] + v * (K[1] + v * (K[2] + v * K[3]))
    def slope_(self, i, v): v = np.asarray(v, float)[..., None]; K = self.K[i]; return K[1] + v * (2 * K[2] + v * 3 * K[3])
    def place(self, v, u): q = (np.asarray(u, float)[..., None] + 1) / 2; return self.edge(0, v) * (1 - q) + self.edge(1, v) * q
    def width(self, v): return np.hypot(*(self.edge(1, v) - self.edge(0, v)).T)

    def crown(self, v, u):
        """height of the crown: cubic along, from the bridge's own edge to the road's own surface, with both grades"""
        A, B = self.A, self.B; a, b, ga, gb = A.z(u * A.w / 2), B.z(u * B.w / 2), A.g(u * A.w / 2) * self.m, B.g(u * B.w / 2) * self.m; v2, v3 = v * v, v * v * v; return a * (2 * v3 - 3 * v2 + 1) + ga * (v3 - 2 * v2 + v) + b * (3 * v2 - 2 * v3) + gb * (v3 - v2)

    def fold(self):
        """how far both edges go forward everywhere: 1 = straight, below 0 = an edge turns back on itself"""
        v = np.linspace(0, 1, 21); c = unit(self.slope_(0, v) + self.slope_(1, v)); L = np.hypot(*(self.B.p - self.A.p)); return float(min((self.slope_(i, v) * c).sum(1).min() for i in (0, 1)) / L)

    def steepest(self): v, u = np.meshgrid(np.linspace(0, 1, 41), np.linspace(-1, 1, 5)); z = self.crown(v, u); P = self.place(v, u); return float((np.abs(np.diff(z, axis=1)) / np.maximum(np.hypot(*np.moveaxis(np.diff(P, axis=1), -1, 0)), 1e-6)).max())

    def find(self, x, y):
        """(v, u) of places on the crown"""
        p = np.stack([x, y], -1); g = np.linspace(0, 1, 33); C = self.place(g, 0 * g); v = g[cKDTree(C).query(p)[1]]
        for _ in range(7): R, L = self.edge(0, v), self.edge(1, v); dR, dL = self.slope_(0, v), self.slope_(1, v); w, e = L - R, p - R; f = e[:, 0] * w[:, 1] - e[:, 1] * w[:, 0]; df = -dR[:, 0] * w[:, 1] + dR[:, 1] * w[:, 0] + e[:, 0] * (dL - dR)[:, 1] - e[:, 1] * (dL - dR)[:, 0]; v = np.clip(v - np.clip(f / np.where(np.abs(df) < 1e-6, 1e-6, df), -.2, .2), 0, 1)
        R, L = self.edge(0, v), self.edge(1, v); w = L - R; return v, np.clip(2 * ((p - R) * w).sum(1) / (w * w).sum(1) - 1, -1, 1)

    def goal(self, d, att, t):
        """height beside the crown: the ground t, held between two shoulders that leave the edge level and end at the slope `fall`; smooth where they meet"""
        v, h, c = att.T; f = self.fall * (np.sqrt(d * d + self.brow ** 2) - self.brow); top = h + c * d * np.exp(-d / 28); k = self.toe * ss(0, 36, d) + 1e-6
        def smax(a, b): e = np.maximum(k - np.abs(a - b), 0); return np.maximum(a, b) + e * e / (4 * k)
        return -smax(-smax(t, top - f), -(top + f))

    def reached(self, most):
        """how far from the crown the shoulders still change the ground"""
        P, n = self.rim, np.gradient(self.rim, axis=0); n = unit(np.stack([n[:, 1], -n[:, 0]], 1)); d = np.arange(4, most, 8.0); far = 24.0
        for q in d: X = P + n * q; t = self.soft(*X.T); far = q if (np.abs(self.goal(np.full(len(P), q), self.att, t) - t) * ss(0, .2, 1 - self.att[:, 0])).max() > .1 else far
        if far > most - 12: self.notes.append('ramp: shoulders cut off at %.0f u' % most)
        return min(most, max(far * 1.2 + 30, 84.0))

    def apply(self, x, y, z):
        out = z.copy(); b = self.box; on = (x > b[0]) & (x < b[2]) & (y > b[1]) & (y < b[3])
        if not on.any(): return out
        x, y, z = x[on], y[on], z[on]; d, _, _, att = project(x, y, self.rim, self.att, True); I = inside(x, y, self.rim); d = np.where(I, 0, d); k = 1 - ss(self.reach * .72, self.reach, d); z = z + k * (self.soft(x, y) - self.T(x, y)); t = z; g = self.goal(d, att, t); v = att[:, 0]
        if I.any(): vi, u = self.find(x[I], y[I]); g[I] = self.crown(vi, u); v = v.copy(); v[I] = vi
        e = ss(0, 1, (1 - v) * self.len / min(56.0, .45 * self.len)) * k * (1 - ss(0, self.wrap, (self.A.p[0] - x) * self.A.d[0] + (self.A.p[1] - y) * self.A.d[1])); out[on] = z + e * (g - z); return out

    def rules(self, x, y):
        """on the crown and beside it: here the old road is gone"""
        d, _, _, a = project(x, y, self.rim, self.att, True); return inside(x, y, self.rim) | (a[:, 0] < .985) & (d < self.reach)

    def road(self, x, y):
        k = inside(x, y, self.rim)
        if self.half and k.any(): v, u = self.find(x[k], y[k]); k[k] = np.abs(u) * self.B.w / 2 < self.half + .5
        return k

    def size(self, x, y): d = project(x, y, self.rim, None, True)[0]; return np.where(d < self.reach * .8, np.where((d < 44) & ~inside(x, y, self.rim), 16.0, 26.0), 99.0)

    def paint(self, x, y, z, slope, W):
        """packed wheel lines on the crown, fading over its edges; the shoulders are fresh fill: a little more earth"""
        b = self.box; on = (x > b[0]) & (x < b[2]) & (y > b[1]) & (y < b[3])
        if not on.any(): return W
        x, y = x[on], y[on]; w = W[on]; I = inside(x, y, self.rim); d, _, _, att = project(x, y, self.rim, self.att, True); n = noise(x, y, 70, 33, 3); near = I | (d < 22) & (att[:, 0] < .99); d = np.where(I, -d, d)
        f = ss(4, 24, d) * (1 - ss(20, 76, d)) * ss(-.3, .4, n) * ss(0, .1, 1 - att[:, 0]); w[:, SNOW] *= 1 - .45 * f
        if near.any(): v, u = self.find(x[near], y[near]); t = np.abs(u) * self.width(v) / 2 + np.maximum(d[near], 0); m = n[near]; wheel = np.exp(-((t - 74 - 7 * m) / 27) ** 2); s = np.clip(.86 - .74 * wheel + .2 * m, 0, 1); k = (1 - ss(-16, 20, d[near])) * ss(0, .16, 1 - v); w[near, SNOW] = w[near, SNOW] * (1 - k) + s * k; w[near, STONE] *= 1 - k; w[near, WET] = w[near, WET] * (1 - k) + .4 * wheel * k
        w[:, STONE] = np.minimum(w[:, STONE], 1 - w[:, SNOW]); w[:, EARTH] = 1 - w[:, SNOW] - w[:, STONE]; W[on] = w; return W


class Heap(Feature):
    """earth and snow heaped h high and w wide against the foot of polygons (walls, piers, stones); higher and lower by turns. lee = compass vector to which the wind blows: more snow on that side. over = only where the ground is
    higher than this (water); off = ramps whose crown stays clear"""
    def __init__(self, polys, h=10.0, w=34.0, lee=(1.0, 0.0), seed=0, over=None, off=()):
        self.off = list(off); self.polys = [np.asarray(p, float)[:, :2] for p in polys]; self.h, self.w, self.seed, self.lee, self.over = h, w, seed, np.asarray(lee, float), over; a = np.vstack(self.polys); r = w * 1.5 + 8; self.box = (*(a.min(0) - r), *(a.max(0) + r)); self.lines = [np.vstack([p, p[:1]]) for p in self.polys]

    def lie(self, x, y):
        d = np.full(len(x), 1e6); sg = np.zeros(len(x))
        for p in self.polys: e = project(x, y, p, None, True)[0]; I = inside(x, y, p); c = p.mean(0); e = np.where(I, 0, e); sg = np.where(e < d, (x - c[0]) * self.lee[0] + (y - c[1]) * self.lee[1], sg); d = np.minimum(d, e)
        a = .72 + .30 * noise(x, y, 90, 41 + self.seed, 2) + .16 * np.tanh(sg / 40); w = self.w * (.95 + .35 * noise(x, y, 70, 43 + self.seed, 2) + .12 * np.tanh(sg / 40)); t = np.clip(d / w, 0, 1); k = 1.0
        for r in self.off: k = k * np.where(inside(x, y, r.rim), 0, ss(4, 40, project(x, y, r.rim, None, True)[0]))
        return self.h * a * (1 - t) ** 2 * (1 + .5 * t) * k, 1 - (1 - t) * k

    def apply(self, x, y, z):
        b = self.box; on = (x > b[0]) & (x < b[2]) & (y > b[1]) & (y < b[3]); out = z.copy()
        if on.any(): k = 1.0 if self.over is None else ss(self.over, self.over + 16, z[on]); out[on] = z[on] + self.lie(x[on], y[on])[0] * k
        return out

    def size(self, x, y): return np.where(self.lie(x, y)[1] < .98, 13.0, 99.0)

    def paint(self, x, y, z, slope, W):
        b = self.box; on = (x > b[0]) & (x < b[2]) & (y > b[1]) & (y < b[3])
        if not on.any(): return W
        x, y = x[on], y[on]; h, t = self.lie(x, y); w = W[on]; k = (1 - ss(.35, 1, t)) * ss(self.over + 2, self.over + 18, z[on]) if self.over is not None else 1 - ss(.35, 1, t); s = np.clip(.86 + .5 * noise(x, y, 48, 45, 2), 0, 1); w[:, SNOW] = w[:, SNOW] * (1 - k) + k * s; w[:, STONE] = np.minimum(w[:, STONE], 1 - w[:, SNOW]); w[:, EARTH] = 1 - w[:, SNOW] - w[:, STONE]; W[on] = w; return W


# ------------------------------------------------------------------ the ground with its features
def land_weights(x, y, z, slope, rel=None):
    """earth, stone, snow, wet of plain winter ground: snow on what is flat (patches, 55 to 65 % on the whole), bare earth where it is steep, stones at the water line, wet beside and under the water.
    rel = height over the water, None = no water near"""
    n, m = noise(x, y, 210, 51, 3), noise(x, y, 46, 52, 3); W = np.zeros((len(x), 4)); snow = np.clip(.74 + .42 * n + .20 * m, 0, 1) * (1 - ss(.34, .62, slope + .10 * m)); stone = np.zeros(len(x)); wet = .10 * (1 - snow)
    if rel is not None: r = rel + 5 * m; snow = snow * ss(5, 17, r); stone = ss(.18, .72, 1.02 - np.abs(rel + 2.5 + 3 * m) / 17 + .42 * noise(x, y, 95, 53, 2) - .12); wet = np.maximum(wet, 1 - ss(1, 13, r))
    stone = np.minimum(stone, 1 - snow); W[:, SNOW], W[:, STONE], W[:, EARTH], W[:, WET] = snow, stone, 1 - snow - stone, wet; return W


class Field:
    """height(x, y) with features on it. water = height of the water, or f(x, y), or None. roads = [dict(line, half, kind)]: where the road's own material lies"""
    def __init__(self, height, features, water=None, roads=(), look=None):
        self.T, self.feats, self.roads = many(height), list(features), list(roads); self.water = water if water is None or callable(water) else (lambda x, y, w=float(water): np.full(np.shape(x), w)); self.low = []; self.look = look or land_weights
        for f in self.feats:
            for p, c in f.low:
                p = np.asarray(p, float)[:, :2]
                if not any(np.array_equal(p, q) for q, _ in self.low): self.low.append((p, c))
        self.ledges = []
        for f in self.feats:
            for a, b in f.ledges:
                if not any(np.array_equal(a, q) for q, _ in self.ledges): self.ledges.append((a, b))

    def base(self, x, y, side):
        """the ground itself; the last 20 u behind a quay as high as the ground 20 u behind it: the raster is rounded there"""
        x, y = x.copy(), y.copy(); P = np.stack([x, y], 1)
        for a, b in self.ledges:
            L = np.hypot(*(b - a)); u = (b - a) / L; n = left(u); k = np.nonzero(near(P, np.array([a, b]), 24.0))[0]
            if not len(k): continue
            d, t = (P[k] - a) @ n, (P[k] - a) @ u; m = (d >= -.01) & (d < 20) & (t > 0) & (t < L); k, d = k[m], d[m]; x[k] += n[0] * (20 - d); y[k] += n[1] * (20 - d)
        return self.T(x, y)

    def side(self, x, y):
        """number of the low area a place lies in, -1 = none"""
        k = np.full(np.shape(x), -1)
        for i, (p, _) in enumerate(self.low): k[(k < 0) & (x >= p[:, 0].min()) & (x <= p[:, 0].max()) & (y >= p[:, 1].min()) & (y <= p[:, 1].max()) & inside(x, y, p)] = i
        return k

    def z(self, x, y, side=None):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); sh = x.shape; x, y = x.ravel(), y.ravel(); side = self.side(x, y) if side is None else np.broadcast_to(side, sh).ravel(); z = self.base(x, y, side) if self.ledges else self.T(x, y).copy()
        for f in self.feats:
            b = f.box; here = (x > b[0]) & (x < b[2]) & (y > b[1]) & (y < b[3])
            if not here.any(): continue
            lo = np.isin(side, [i for i, (p, _) in enumerate(self.low) if any(p is q or np.array_equal(p, np.asarray(q, float)[:, :2]) for q, _ in f.low)]) if len(f.low) else np.zeros(len(x), bool); hi = ~lo & here; z[hi] = f.apply(x[hi], y[hi], z[hi])
            for i, (p, cap) in enumerate(self.low):
                k = lo & (side == i)
                if k.any() and cap is not None: c = cap(x[k], y[k]) if callable(cap) else np.full(k.sum(), float(cap)); a = z[k]; e = np.maximum(8 - np.abs(a - c), 0); z[k] = np.minimum(a, c) - e * e / 32
        return z.reshape(sh)

    def grad(self, x, y, side, h=6.0):
        """slope of the height; beside a low area it is looked up on the near side of its edge"""
        x, y = x.copy(), y.copy()
        for i, (p, _) in enumerate(self.low):
            q = np.nonzero(near(np.stack([x, y], 1), p, h * 2))[0]
            if not len(q): continue
            d, s, sd = project(x[q], y[q], p, None, True); u = d < h * 1.6; q, d, s = q[u], d[u], s[u]
            if not len(q): continue
            c = np.roll(p, -1, 0) - p; I = side[q] == i; a = np.where(area(p) > 0, 1.0, -1.0); k = np.searchsorted(arcs(np.vstack([p, p[:1]])), s, 'right') - 1; k = np.clip(k, 0, len(p) - 1); n = np.stack([-c[k, 1], c[k, 0]], 1) * a; n = unit(n); real = np.where(inside(x[q], y[q], p), d, -d); need = np.where(I, h * 1.6 - real, h * 1.6 + real) * np.where(I, 1, -1); x[q] += n[:, 0] * need; y[q] += n[:, 1] * need
        f = lambda dx, dy: self.z(x + dx, y + dy, side); return (f(h, 0) - f(-h, 0)) / (2 * h), (f(0, h) - f(0, -h)) / (2 * h)

    def weights(self, x, y, z, slope):
        W = self.look(x, y, z, slope, None if self.water is None else z - self.water(x, y))
        for f in self.feats:
            b = f.box; k = (x > b[0]) & (x < b[2]) & (y > b[1]) & (y < b[3])
            if k.any(): W[k] = f.paint(x[k], y[k], z[k], slope[k], W[k])
        W = np.clip(W, 0, 1); W[:, :3] /= np.maximum(W[:, :3].sum(1, keepdims=True), 1e-9); return W

    def size(self, x, y):
        out = np.full(len(x), 25.0)
        for f in self.feats:
            b = f.box; k = (x > b[0]) & (x < b[2]) & (y > b[1]) & (y < b[3])
            if k.any(): out[k] = np.minimum(out[k], f.size(x[k], y[k]))
        return out

    def on_road(self, x, y, but=None):
        """where a road's own material lies. Beside the crown of a ramp the piece of road that it replaces is gone. but = number of a road left out (-1 - i: ramp i)"""
        k = np.zeros(len(x), bool); R = [f for f in self.feats if hasattr(f, 'rim') and f.half]; P = np.stack([x, y], 1)
        for i, r in enumerate(self.roads):
            q = np.nonzero(near(P, r['line'], r['half'] + 4))[0] if i != but else ()
            if len(q): q = q[project(x[q], y[q], r['line'])[0] < r['half'] - (.6 if but is not None else 0)]
            for f in R:
                if len(q) and f.own == r.get('id'): q = q[~f.rules(x[q], y[q])]
            if len(q): k[q] = True
        for i, f in enumerate(R):
            q = np.nonzero(near(P, f.rim, 4))[0] if -1 - i != but else ()
            if len(q): k[q] |= f.road(x[q], y[q])
        return k


def edges_of(F):
    """each edge of the faces once, smaller corner first"""
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1).astype(np.int64); n = int(e.max()) + 1; k = np.unique(e[:, 0] * n + e[:, 1]); return np.stack([k // n, k % n], 1)


def near(P, p, r): a, b = np.min(p, 0) - r, np.max(p, 0) + r; return (P[:, 0] > a[0]) & (P[:, 0] < b[0]) & (P[:, 1] > a[1]) & (P[:, 1] < b[1])
def area(p): x, y = np.asarray(p, float)[:, :2].T; return .5 * float(np.sum(x * np.roll(y, -1) - y * np.roll(x, -1)))


# ------------------------------------------------------------------ the mesh
class Patch:
    def __init__(self, V, F, N, UV, W, K, rects=(), outline=(), hulls=(), notes=(), rim=(), T=None, key='', kerbs=(), sheet=None, declared=()):
        self.V, self.F, self.N, self.UV, self.W, self.K, self.rects, self.outline, self.hulls, self.notes, self.rim, self.key, self.kerbs, self.sheet, self.declared = V, F, N, UV, W, K, list(rects), list(outline), list(hulls), list(notes), list(rim), key, list(kerbs), sheet, declared; self._T = None; self.box = (*V[:, :2].min(0), *V[:, :2].max(0)); self.frame = None

    def soup(self):
        """(P, N, UV, W) by face corner, as the pictures want it"""
        return self.V[self.F], self.N[self.F], self.UV[self.F], self.W[self.F]

    def z(self, x, y):
        """height of the walked surface, -1e9 outside. Numbers or arrays"""
        one = np.ndim(x) == 0; b = self.box; g = 20.0
        if one and not (b[0] <= x <= b[2] and b[1] <= y <= b[3]): return -1e9
        if self._T is None:                                                                              # a table: for each square of 20 u the faces that touch it
            f = np.nonzero(self.K != WALL)[0]; A = self.V[self.F[f]]; D = turn(A[:, 1, :2] - A[:, 0, :2], A[:, 2, :2] - A[:, 0, :2]); A, D = A[np.abs(D) > .02], D[np.abs(D) > .02]; lo, hi = np.floor((A[:, :, :2].min(1) - b[:2]) / g).astype(int), np.floor((A[:, :, :2].max(1) - b[:2]) / g).astype(int); nx, ny = hi.max(0) + 1; n = hi - lo + 1; m = n[:, 0] * n[:, 1]; i = np.repeat(np.arange(len(A)), m); k = np.arange(m.sum()) - np.repeat(np.cumsum(m) - m, m)
            c = (lo[i, 0] + k % n[i, 0]) + nx * (lo[i, 1] + k // n[i, 0]); o = np.argsort(c, kind='stable'); c, i = c[o], i[o]; cnt = np.bincount(c, minlength=nx * ny); tab = np.full((nx * ny, max(1, cnt.max())), -1, np.int32); tab[c, np.arange(len(c)) - np.repeat(np.cumsum(cnt) - cnt, cnt)] = i; self._T = A, D, tab, nx, ny
        A, D, tab, nx, ny = self._T; sh = np.shape(x); x, y = np.atleast_1d(np.asarray(x, float)).ravel(), np.atleast_1d(np.asarray(y, float)).ravel(); u, v = np.floor((x - b[0]) / g).astype(int), np.floor((y - b[1]) / g).astype(int); ok = (u >= 0) & (v >= 0) & (u < nx) & (v < ny); out = np.full(len(x), -1e9); q = np.nonzero(ok)[0]
        for r in range(0, len(q), 20000):
            w = q[r:r + 20000]; c = tab[u[w] + nx * v[w]]; t = A[c]; px, py = x[w, None] - t[..., 0, 0], y[w, None] - t[..., 0, 1]; e1, e2 = t[..., 1, :] - t[..., 0, :], t[..., 2, :] - t[..., 0, :]; a = (px * e2[..., 1] - py * e2[..., 0]) / D[c]; e = (e1[..., 0] * py - e1[..., 1] * px) / D[c]; out[w] = np.where((c >= 0) & (a > -1e-5) & (e > -1e-5) & (a + e < 1 + 2e-5), t[..., 0, 2] + a * e1[..., 2] + e * e2[..., 2], -1e9).max(1)
        return float(out[0]) if one else out.reshape(sh)

    def skirt(self, out=3.0, down=5.0):
        """a strip from the rim outwards and down, under the edge of the sheet: (V, F), corners 0..n-1 of each rim are the rim's own"""
        V, F = [], []; n = len(self.V)
        E = {}
        for a, b in self.rim: E.setdefault(a, []).append((a, b)); E.setdefault(b, []).append((a, b))
        ids = {}
        for a, e in E.items():
            m = np.zeros(2)
            for p, q in e: d = self.V[q, :2] - self.V[p, :2]; m += unit(np.array((d[1], -d[0])))
            l = np.hypot(*m); m = m / l if l > 1e-6 else m; ids[a] = len(V); V += [self.V[a], self.V[a] + (m[0] * out, m[1] * out, -down)]
        for a, b in self.rim: i, j = ids[a], ids[b]; F += [(i, i + 1, j + 1), (i, j + 1, j)]
        return np.array(V).reshape(-1, 3), np.array(F, int).reshape(-1, 3)

    def moved(self, z): self.V = self.V + (0, 0, z); return self


def cells(field, sheet, grid=GRID, eps=.04, grow=2):
    """whole cells of the sheet that the features touch -> list of sets, one for each piece of ground that hangs together"""
    B = np.array([f.box for f in field.feats]); x0, y0 = np.floor(B[:, :2].min(0) / grid).astype(int) - grow - 1; x1, y1 = np.ceil(B[:, 2:].max(0) / grid).astype(int) + grow + 1; k = 4; g = grid / k
    xs, ys = np.arange(x0 * k, x1 * k + 1) * g, np.arange(y0 * k, y1 * k + 1) * g; X, Y = np.meshgrid(xs, ys); D = np.zeros(X.shape); near = np.zeros(X.shape, bool)
    for b in B: near |= (X > b[0]) & (X < b[2]) & (Y > b[1]) & (Y < b[3])
    D[near] = np.abs(field.z(X[near], Y[near]) - field.T(X[near], Y[near])); hit = D > eps; H = hit[:-1, :-1] | hit[1:, :-1] | hit[:-1, 1:] | hit[1:, 1:]; H = H.reshape(H.shape[0] // k, k, H.shape[1] // k, k).any((1, 3)); H = ndi.binary_dilation(H, np.ones((3, 3)), grow); H = np.pad(ndi.binary_closing(np.pad(H, 3), np.ones((3, 3))), 0)[3:-3, 3:-3]; H = ndi.binary_fill_holes(H)
    # no two cells may touch at one corner only
    for _ in range(8):
        d1 = H[:-1, :-1] & H[1:, 1:] & ~H[1:, :-1] & ~H[:-1, 1:]; d2 = ~H[:-1, :-1] & ~H[1:, 1:] & H[1:, :-1] & H[:-1, 1:]
        if not (d1.any() or d2.any()): break
        H[1:, :-1] |= d1; H[:-1, :-1] |= d2
    lab, n = ndi.label(H); return [(lab == i + 1, x0, y0) for i in range(n)]


def rectangles(M, x0, y0, g):
    """a mask of cells as few rectangles"""
    M = M.copy(); out = []
    for j in range(M.shape[0]):
        i = 0
        while i < M.shape[1]:
            if not M[j, i]: i += 1; continue
            e = i
            while e < M.shape[1] and M[j, e]: e += 1
            q = j
            while q < M.shape[0] and M[q, i:e].all() and not (i > 0 and M[q, i - 1]) and not (e < M.shape[1] and M[q, e]): M[q, i:e] = False; q += 1
            if q == j: M[j, i:e] = False; q = j + 1
            out.append([((x0 + i) * g, (y0 + j) * g), ((x0 + e) * g, (y0 + j) * g), ((x0 + e) * g, (y0 + q) * g), ((x0 + i) * g, (y0 + q) * g)]); i = e
    return out


def spread(line, h):
    """points on a broken line, its corners among them, at most h apart"""
    P = np.asarray(line, float)[:, :2]; out = [P[:1]]
    for a, b in zip(P, P[1:]): n = max(1, int(math.ceil(np.hypot(*(b - a)) / h - 1e-6))); out.append(a + (b - a) * np.arange(1, n + 1)[:, None] / n)
    return np.vstack(out)


def even(line, h):
    """points on a curve, evenly h apart, without keeping its corners"""
    P = np.asarray(line, float)[:, :2]; q = arcs(P); n = max(1, int(round(q[-1] / h))); s = np.linspace(0, q[-1], n + 1); return np.stack([np.interp(s, q, P[:, k]) for k in (0, 1)], 1)


def thin(P, keep, r):
    """points of P that are at least r (array) from keep and from each other, the first wins"""
    if not len(P): return P
    if len(keep): m = cKDTree(keep).query(P)[0] > r; P, r = P[m], r[m]
    if len(P) < 2: return P
    dead = np.zeros(len(P), bool); pr = cKDTree(P).query_pairs(float(r.max()), output_type='ndarray'); pr = pr[np.argsort(pr[:, 0], kind='stable')]; d = np.hypot(*(P[pr[:, 0]] - P[pr[:, 1]]).T); pr = pr[d < r[pr].min(1)]
    for a, b in pr.tolist():
        if not dead[a]: dead[b] = True
    return P[~dead]


def mesh(field, sheet=None, normal=None, key='bank', grid=GRID):
    """triangles over everything the features of a field changed -> [Patch], one for each connected piece. sheet = f(x, y): height of the terrain mesh, which the rim keeps to (default: sheet32 of the field's ground);
    normal = f(P) -> its normals (default: slope of the ground over 24 u, as vmapgen.Terrain does)"""
    S = many(sheet) if sheet is not None else sheet32(field.T, grid); out = []
    def base_normal(P): x, y = P[:, 0], P[:, 1]; h = 24.0; return unit(np.stack([-(field.T(x + h, y) - field.T(x - h, y)) / (2 * h), -(field.T(x, y + h) - field.T(x, y - h)) / (2 * h), np.ones(len(P))], 1))
    normal = normal or base_normal
    for num, (M, x0, y0) in enumerate(cells(field, S, grid)): out.append(Sheeted(field, S, normal, M, x0, y0, grid).patch('%s%s' % (key, num if num else '')))
    return out


class Sheeted:
    """one connected piece while it is being meshed"""
    def __init__(self, field, S, normal, M, x0, y0, g):
        self.memo = None; self.f, self.S, self.nf, self.M, self.x0, self.y0, self.g = field, S, normal, M, x0, y0, g; J, I = M.shape; pad = np.pad(M, 1); E = []                 # rim edges, the cells on the left
        for dj, di, a, b in ((-1, 0, (0, 0), (1, 0)), (0, 1, (1, 0), (1, 1)), (1, 0, (1, 1), (0, 1)), (0, -1, (0, 1), (0, 0))):
            j, i = np.nonzero(M & ~pad[1 + dj:J + 1 + dj, 1 + di:I + 1 + di]); E.append(np.stack([np.stack([i + x0 + a[0], j + y0 + a[1]], 1), np.stack([i + x0 + b[0], j + y0 + b[1]], 1)], 1))
        self.edges = np.concatenate(E); self.D = ndi.distance_transform_edt(np.pad(np.kron(M, np.ones((8, 8), bool)), 1))[1:-1, 1:-1] * g / 8; a = self.edges[:, 0] * g; self.ra, self.rb = a, self.edges[:, 1] * g; self.loops = self.chain()

    def chain(self):
        nx = {}; [nx.setdefault(tuple(a), []).append(tuple(b)) for a, b in self.edges.tolist()]; out = []
        while nx:
            s = next(iter(nx)); p = [s]
            while True:
                q = nx[p[-1]].pop()
                if not nx[p[-1]]: del nx[p[-1]]
                if q == s: break
                p.append(q)
            k = [v for i, v in enumerate(p) if (p[i - 1][0] - v[0]) * (p[(i + 1) % len(p)][1] - v[1]) != (p[i - 1][1] - v[1]) * (p[(i + 1) % len(p)][0] - v[0])]; out.append(np.array(k, float) * self.g)
        return out

    def has(self, x, y): i, j = np.floor(np.asarray(x) / self.g).astype(int) - self.x0, np.floor(np.asarray(y) / self.g).astype(int) - self.y0; ok = (i >= 0) & (j >= 0) & (i < self.M.shape[1]) & (j < self.M.shape[0]); return ok & self.M[np.clip(j, 0, self.M.shape[0] - 1), np.clip(i, 0, self.M.shape[1] - 1)]

    def rim(self, x, y):
        """distance to the rim, exact near it"""
        T = self.__dict__.setdefault('kd', cKDTree((self.ra + self.rb) / 2)); d, k = T.query(np.stack([x, y], 1), k=min(6, len(self.ra))); a, e = self.ra[k], (self.rb - self.ra)[k]; q = np.stack([x, y], 1)[:, None] - a; t = np.clip((q * e).sum(-1) / self.g ** 2, 0, 1); return np.hypot(*np.moveaxis(q - t[..., None] * e, -1, 0)).min(1)

    def height(self, x, y, side):
        """field height, on the rim that of the sheet, with its slope; and the normal"""
        w = ss(0, FADE, self.rim(x, y)); s = self.S(x, y); z = s + w * (self.f.z(x, y, side) - s); gx, gy = self.f.grad(x, y, side); n = unit(np.stack([-gx, -gy, np.ones(len(x))], 1)); p = np.stack([x, y, z], 1); k = w < 1; n[k] = unit(self.nf(p[k]) * (1 - w[k, None]) + n[k] * w[k, None]); return z, n

    def start(self):
        f = self.f; A = np.unique(np.concatenate([self.ra, self.rb]), axis=0); mid = (self.ra + self.rb) / 2; za, zb = self.S(*self.ra.T), self.S(*self.rb.T); n = np.ceil(np.hypot(self.g, za - zb) / 36).astype(int); A = np.vstack([A] + [(self.ra + (self.rb - self.ra) * (q / np.maximum(n, 1))[:, None])[n > q] for q in range(1, n.max())]); self.nrim = len(A); self.segs = []; [self.segs.append((self.ra[i] + (self.rb[i] - self.ra[i]) * j / m, self.ra[i] + (self.rb[i] - self.ra[i]) * (j + 1) / m)) for i, m in enumerate(np.maximum(n, 1).tolist()) for j in range(m)]; L = []; hard = []
        for p, _ in f.low: q = spread(np.vstack([p, p[:1]]), 14.0); hard.append(q[self.has(*q.T)])
        for p in hard:
            if len(p): L.append(p)
        Q = np.vstack(L) if L else np.zeros((0, 2)); Q = Q[self.rim(*Q.T) > 7.6] if len(Q) else Q; Q = np.unique(Q.round(4), axis=0) if len(Q) else Q; self.nlow = len(Q); fix = np.vstack([A, Q])
        # the edges of the roads: the change of material must lie on edges of the mesh
        self.hard = []; ramps = [g for g in f.feats if hasattr(g, 'rim') and g.half]; edges = [(np.array(l), -1 - i, None) for i, g in enumerate(ramps) for l in g.lines[:2]] + [(l, i, [g for g in ramps if g.own == r.get('id')]) for i, r in enumerate(f.roads) for l in r.get('lines', ())[:2]]
        for l, num, gone in edges:
            q = even(l, 14.0); k = self.has(*q.T); k[k] = ~f.on_road(*q[k].T, but=num)
            for g in gone or (): k[k] = ~g.rules(*q[k].T)
            k[k] = self.rim(*q[k].T) > 8; k &= f.side(*q.T) < 0
            for c in np.split(np.arange(len(q)), np.nonzero(np.diff(k.astype(int)))[0] + 1):
                if k[c[0]] and len(c) > 1: c = q[c]; self.hard.append(c); m = cKDTree(fix).query(c)[0] > 5; fix = np.vstack([fix, c[m]])
        soft = [even(l, 22.0) for g in f.feats for l in g.lines if len(l) > 1] + [even(l, 24.0) for r in f.roads for l in r.get('lines', ())]
        for q in soft:
            q = q[self.has(*q.T)]
            if len(q): q = q[self.rim(*q.T) > 9]
            if len(q): q = q[f.side(*q.T) < 0] if len(f.low) else q
            fix = np.vstack([fix, thin(q, fix, np.full(len(q), 9.5))])
        self.fixed = len(fix); P = fix; b = np.array([self.x0, self.y0]) * self.g; X1 = b + np.array(self.M.shape[::-1]) * self.g
        for h in (12.0, 24.0):
            r = h * math.sqrt(3) / 2; ny = int((X1[1] - b[1]) / r) + 2; nx = int((X1[0] - b[0]) / h) + 2; j, i = np.meshgrid(np.arange(ny), np.arange(nx), indexing='ij'); q = np.stack([b[0] + (i + .5 * (j % 2)) * h + 3, b[1] + j * r + 5], -1).reshape(-1, 2); q = q[self.has(*q.T)]; q = q[self.rim(*q.T) > h * .45]
            if not len(q): continue
            s = f.size(*q.T); q = q[(s < 18) if h < 20 else (s >= 18)]; P = np.vstack([P, thin(q, P, np.full(len(q), h * .68))]) if len(q) else P
        self.P = P; self.clear(7.6)

    def clear(self, r):
        """takes out loose points close to the edge of a low area or to the rim: they would make slivers and bend it"""
        k = np.arange(len(self.P)) >= self.nrim; n = np.nonzero(k)[0]; d = self.low_distance(self.P[n]); bad = n[(d < r) & (d > .02) | (self.rim(*self.P[n].T) < r)]
        if len(bad): self.fixed -= int((bad < self.fixed).sum()); self.P = np.delete(self.P, bad, 0)

    def low_distance(self, P):
        d = np.full(len(P), 1e6)
        for p, _ in self.f.low:
            k = near(P, p, 30.0)
            if k.any(): d[k] = np.minimum(d[k], project(*P[k].T, p, None, True)[0])
        on = d < .02
        for c in self.hard:
            k = near(P, c, 12.0)
            if k.any(): e = project(*P[k].T, c)[0]; on[k] |= e < .02; d[k] = np.minimum(d[k], e)
        d[on] = 0; return d

    def tri(self):
        """Delaunay; where an edge of the rim is missing the points that push it away go, and if that does not help it gets a corner in its middle"""
        for r in range(6):
            self.delaunay(); at = {(round(x, 4), round(y, 4)): i for i, (x, y) in enumerate(self.P[:self.nrim].tolist())}; f = np.asarray(self.F); have = set((f[:, [0, 1, 2]] * len(self.P) + f[:, [1, 2, 0]]).ravel().tolist()); miss = []
            for a, b in self.segs:
                i, j = at[round(a[0], 4), round(a[1], 4)], at[round(b[0], 4), round(b[1], 4)]
                if i * len(self.P) + j not in have: miss.append((a, b))
            if not miss: return self.F
            Q = self.P[self.nrim:]; d = np.min([project(*Q.T, np.array(m))[0] for m in miss], 0); bad = self.nrim + np.nonzero(d < 8 + 3 * r)[0]
            if r < 4 and len(bad): self.fixed -= int((bad < self.fixed).sum()); self.P = np.delete(self.P, bad, 0)
            else: self.split_rim([(a + b) / 2 for a, b in miss])
        return self.F

    def split_rim(self, q):
        """corners more on the rim; the height of the sheet is straight between its own corners, so no gap opens"""
        q = np.array(q).reshape(-1, 2); self.P = np.vstack([self.P[:self.nrim], q, self.P[self.nrim:]]); self.nrim += len(q); self.fixed += len(q)
        for m in q:
            for i, (a, b) in enumerate(self.segs):
                if np.abs((a + b) / 2 - m).max() < 1e-4: self.segs[i:i + 1] = [(a, m), (m, b)]; break

    def delaunay(self):
        t = Delaunay(self.P, qhull_options='Qbb Qc Qz Q12'); F = t.simplices; A = self.P[F]; c = A.mean(1); a = turn(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]); F = np.where(a[:, None] < 0, F[:, ::-1], F); k = self.has(*c.T); L = ((A - np.roll(A, 1, 1)) ** 2).sum(2).max(1); thin_ = k & (np.abs(a) < .12 * np.sqrt(L)); F = F[k].tolist() if thin_.any() else F[k]; self.F = np.array(self.unsliver(F)) if thin_.any() else F; return self.F

    def unsliver(self, F):
        """a face as good as flat in plan (its middle corner lies on the long edge) goes, and the neighbour over the long edge gets that corner"""
        E = {}; P = self.P; dead = set(); todo = []
        def flat(t): p = P[list(t)]; l = [math.dist(p[i], p[(i + 1) % 3]) for i in range(3)]; i = int(np.argmax(l)); return abs(float(turn(p[1] - p[0], p[2] - p[0]))) < .12 * l[i], i
        def add(i): t = F[i]; [E.__setitem__((t[k], t[(k + 1) % 3]), i) for k in range(3)]
        for i in range(len(F)): add(i)
        todo = [i for i in range(len(F)) if flat(F[i])[0]]; n = 0
        while todo and n < 2000:
            i = todo.pop(); n += 1
            if i in dead: continue
            ok, k = flat(F[i])
            if not ok: continue
            a, c, b = F[i][k], F[i][(k + 1) % 3], F[i][(k + 2) % 3]; j = E.get((c, a))                     # a -> c is the long edge, b lies on it
            if j is None or j in dead:
                if abs(float(turn(P[c] - P[a], P[b] - P[a]))) < 1e-6: dead.add(i)
                continue
            d = next(v for v in F[j] if v not in (a, c)); F[i] = [b, a, d][::1]; F[j] = [c, b, d]
            for t in (i, j): p = P[F[t]]; F[t] = F[t] if turn(p[1] - p[0], p[2] - p[0]) > 0 else F[t][::-1]; add(t); todo += [t] if flat(F[t])[0] and n < 1500 else []
        return [t for i, t in enumerate(F) if i not in dead]

    def edge_list(self): return edges_of(self.F)

    def smooth(self, n=2):
        for _ in range(n):
            self.tri(); e = self.edge_list(); s = self.f.size(*self.P.T); w = 1 / np.minimum(s, 25.0)[e]; Q, W = np.zeros_like(self.P), np.zeros(len(self.P))
            for a, b in ((0, 1), (1, 0)): np.add.at(Q, e[:, a], self.P[e[:, b]] * w[:, b:b + 1]); np.add.at(W, e[:, a], w[:, b])
            m = np.arange(len(self.P)) >= self.fixed; m &= W > 0; q = self.P[m] * .45 + .55 * Q[m] / W[m, None]; ok = self.has(*q.T); ok[ok] = self.rim(*q[ok].T) > 7.6; self.P[np.nonzero(m)[0][ok]] = q[ok]

    def low_edge(self, P):
        """does a point lie on the edge of a low area -> number or -1"""
        k = np.full(len(P), -1)
        for i, (p, _) in enumerate(self.f.low):
            n = np.nonzero(near(P, p, 1.0))[0]; n = n[project(*P[n].T, p, None, True)[0] < .02] if len(n) else n; k[n[k[n] < 0]] = i
        return k

    def sides(self):
        """number of the low area of every face, and the points on their edges"""
        c = self.P[self.F].mean(1); return self.f.side(*c.T), self.low_edge(self.P)

    def conform(self, r=7.6):
        """every edge that crosses the edge of a low area gets a corner there"""
        self.clear(r)
        if not len(self.f.low): self.tri(); return
        for _ in range(8):
            self.tri(); e = self.edge_list(); on = self.low_edge(self.P); add = []
            for i, (p, _) in enumerate(self.f.low):
                a, b = self.P[e[:, 0]], self.P[e[:, 1]]; I = inside(*self.P.T, p) & (on != i); O = ~I & (on != i); q = np.nonzero((I[e[:, 0]] & O[e[:, 1]]) | (O[e[:, 0]] & I[e[:, 1]]))[0]; mid = (a + b) / 2; both = np.nonzero((on[e[:, 0]] == i) & (on[e[:, 1]] == i) & 0 == 1)[0]
                for k in q:
                    u, d = a[k], b[k] - a[k]
                    for c, g in zip(p, np.roll(p, -1, 0)):
                        w = g - c; D = d[0] * w[1] - d[1] * w[0]
                        if abs(D) < 1e-9: continue
                        t, r = ((c[0] - u[0]) * w[1] - (c[1] - u[1]) * w[0]) / D, ((c[0] - u[0]) * d[1] - (c[1] - u[1]) * d[0]) / D
                        if 0 < t < 1 and 0 <= r <= 1: add.append(u + d * t)                            # not on the rim: there both sides have the height of the sheet
            if not add: return
            q = np.array(add); q = q[self.rim(*q.T) > 7.6]
            if not len(q): return
            q = thin(q, self.P, np.full(len(q), .6))
            if not len(q): return
            self.insert(q, True)

    def insert(self, q, fixed=False):
        if fixed: self.P = np.vstack([self.P[:self.fixed], q, self.P[self.fixed:]]); self.fixed += len(q)
        else: self.P = np.vstack([self.P, q])

    def corners(self):
        """corners with height, normal and weights; a corner on the edge of a low area exists once for each side"""
        side, on = self.sides(); own = self.f.side(*self.P.T); s = np.where(on[self.F] >= 0, side[:, None], own[self.F]); m = len(self.f.low) + 2; k, i = np.unique(self.F.ravel().astype(np.int64) * m + s.ravel() + 1, return_inverse=True); self.C, self.G = np.stack([k // m, k % m - 1], 1), i.reshape(-1, 3); x, y = self.P[self.C[:, 0]].T; z, n, w = self.known(x, y, self.C[:, 1])
        for v in np.nonzero(np.bincount(self.C[:, 0]) > 1)[0]:                                          # the same height on both sides: one corner
            c = np.nonzero(self.C[:, 0] == v)[0]
            o = c[np.argsort(z[c])]; g = np.r_[0, np.cumsum(np.diff(z[o]) > .6)]
            for q in range(g[-1] + 1): z[o[g == q]] = z[o[g == q]].max()
        r = self.rim(x, y) < .01; z[r] = self.S(x[r], y[r]); self.z_, self.n_, self.w_ = z, n, w; return z, n, w

    def known(self, x, y, side):
        """height, normal and weights; what an earlier round has worked out is looked up"""
        h = x * 7919.1237 + y * 104729.7713 + side * 1.0e7; z, n, w = np.empty(len(x)), np.empty((len(x), 3)), np.empty((len(x), 4)); new = np.ones(len(x), bool)
        if self.memo is not None: H, *old = self.memo; i = np.minimum(np.searchsorted(H, h), len(H) - 1); hit = H[i] == h; new = ~hit; z[hit], n[hit], w[hit] = (q[i[hit]] for q in old)
        if new.any(): a, b = self.height(x[new], y[new], side[new]); z[new], n[new] = a, b; w[new] = self.f.weights(x[new], y[new], a, np.hypot(b[:, 0], b[:, 1]) / np.maximum(b[:, 2], .05))
        o = np.argsort(h); self.memo = h[o], z[o].copy(), n[o].copy(), w[o].copy(); return z, n, w

    def inward(self, q, r=8.4):
        """points close to the rim, not on it, move to r from it"""
        if not len(q): return q
        a, e = self.ra, self.rb - self.ra; k = self.kd.query(q, k=min(6, len(a)))[1]; w = q[:, None] - a[k]; t = np.clip((w * e[k]).sum(-1) / self.g ** 2, 0, 1); v = w - t[..., None] * e[k]; d = np.hypot(v[..., 0], v[..., 1]); i = d.argmin(1); o = np.arange(len(q)); d, v = d[o, i], v[o, i]; m = (d > .01) & (d < r); q = q.copy(); q[m] += v[m] * ((r - d[m]) / d[m])[:, None]; ok = ~m | self.has(*q.T) & (self.rim(*q.T) > 5); return q[ok]

    def refine(self, rounds=7):
        for r in range(rounds):
            z, n, w = self.corners(); e = edges_of(self.G); a, b = e.T; pa, pb = self.P[self.C[a, 0]], self.P[self.C[b, 0]]; L = np.hypot(*(pa - pb).T); L3 = np.hypot(L, z[a] - z[b])
            ang = np.degrees(np.arccos(np.clip((n[a] * n[b]).sum(1), -1, 1))); dw = np.abs(w[a] - w[b]).max(1); k = (L3 > LONG) | ((ang > BEND) & (L > 2 * LEAST)) | ((dw > .42) & (L > 15))
            if not k.any(): break
            o = self.rim(*((pa + pb) / 2).T) < .01; k &= ~o | (L3 > 36)                                # edges on the rim are the sheet's own: a corner more there would have no fellow
            if not k.any(): break
            m = (pa + pb)[k] / 2; i = np.argsort(-np.maximum(L3[k] / LONG, ang[k] / BEND), kind='stable'); m, l = m[i], L[k][i]; q = thin(m, self.P, np.minimum(l * .47, 8.0)); q = self.inward(q); R = self.rim(*q.T) < .01 if len(q) else np.zeros(0, bool)
            if not len(q): break
            e_ = self.low_edge(q) >= 0; self.split_rim(q[R]); h = e_ & ~R; self.insert(q[h], True); self.insert(q[~h & ~R]); self.conform(4.0)
        self.corners(); self.even_normals()

    def even_normals(self, limit=11.2, rounds=400):
        """where the surface still turns faster than the mesh can follow, the normals are drawn together until neighbours differ by less than `limit`; those of the rim stay"""
        e = edges_of(self.G); n = self.n_; free = self.rim(*self.P[self.C[:, 0]].T) > .01; c = math.cos(math.radians(limit))
        for _ in range(rounds):
            k = (n[e[:, 0]] * n[e[:, 1]]).sum(1) < c
            if not k.any(): break
            a, b = e[k].T; m = np.zeros_like(n); w = np.zeros(len(n)); d = n[b] - n[a]; np.add.at(m, a, d); np.add.at(m, b, -d); np.add.at(w, a, 1); np.add.at(w, b, 1); hot = free & (w > 0); n[hot] = unit(n[hot] + .5 * m[hot] / w[hot, None])

    def patch(self, key):
        self.start(); self.smooth(3); self.conform(); self.refine(); f = self.f; x, y = self.P[self.C[:, 0]].T; V = np.stack([x, y, self.z_], 1); F, N, W = self.G, self.n_, self.w_; side, on = self.sides(); K = np.full(len(F), GROUND); c = V[F].mean(1); K[(side < 0) & f.on_road(c[:, 0], c[:, 1])] = ROAD; UV = np.stack([x, y], 1)
        E = {}                                                                                            # walls between a low area and what stands above it
        for i, t in enumerate(F.tolist()):
            for a, b in zip(t, t[1:] + t[:1]): E[(a, b)] = i
        nx = {}; walls = []; two = {}
        for c_, (v, s) in enumerate(self.C.tolist()): two.setdefault((v, s), c_)
        P_ = self.C[:, 0]; S_ = self.C[:, 1]; plan_ = {}
        for (a, b), i in E.items(): plan_.setdefault((P_[a], P_[b]), []).append((a, b, i))
        for (a, b), i in E.items():
            if (b, a) in E: continue
            o = plan_.get((P_[b], P_[a]))
            if o and side[i] < side[o[0][2]]: walls.append((a, b, o[0][0], o[0][1]))                     # a, b: this side; then their fellows on the low side, b first
        rim = [(a, b) for (a, b), i in E.items() if (b, a) not in E and (P_[b], P_[a]) not in plan_]
        if walls: V, F, N, UV, W, K = self.wall(V, F, N, UV, W, K, walls)
        R = rectangles(self.M, self.x0, self.y0, self.g); b0, b1 = V[:, :2].min(0), V[:, :2].max(0); notes = [n for g in f.feats for n in g.notes]; hulls = [h for g in f.feats for h in g.hulls if self.has(*np.mean(h[0], 0))]; return Patch(V, F, N, UV, W, K, R, self.loops, hulls, notes, rim, None, key, [k for g in f.feats for k in getattr(g, 'kerbs', ())], self.S)

    def wall(self, V, F, N, UV, W, K, walls):
        """closed walls: every place has its own levels (the heights of all who meet there and multiples of 20 between), so that neighbours share their corners"""
        V, N, UV, W = list(map(tuple, V)), list(N), list(UV), list(W); F, K = F.tolist(), list(K); at = {}; ids = {}
        for q in walls:
            for v in q: at.setdefault(V[v][:2], set()).add(V[v][2])
        for p, z in at.items(): z = sorted(z); at[p] = sorted(z + [q for q in np.arange(math.ceil(z[0] / 20) * 20, z[-1], 20.0) if min(abs(q - a) for a in z) > 5])
        def col(a, d, nn, s):
            lo, hi = sorted((V[a][2], V[d][2])); out = []
            for z in at[V[a][:2]]:
                if lo <= z <= hi:
                    k = (V[a][:2], z, tuple(np.round(nn, 3)))
                    if k not in ids: ids[k] = len(V); V.append((*V[a][:2], z)); N.append(nn); UV.append((s, z)); W.append(np.array((0, 1.0, 0, 0)))
                    out.append(ids[k])
            return out
        for a, b, c, d in walls:                                                                       # a -> b runs with the face above on its left; the wall looks to the right
            if abs(V[a][2] - V[d][2]) < 1e-6 and abs(V[b][2] - V[c][2]) < 1e-6: continue
            u = np.array(V[b][:2]) - np.array(V[a][:2]); m = unit(np.array((u[1], -u[0], 0))); up = V[a][2] + V[b][2] > V[c][2] + V[d][2]; m = m if up else -m; t = u / max(np.hypot(*u), 1e-9); A, B_ = col(a, d, m, float(np.dot(V[a][:2], t))), col(b, c, m, float(np.dot(V[b][:2], t))); i = j = 0
            while i < len(A) - 1 or j < len(B_) - 1:
                if j == len(B_) - 1 or i < len(A) - 1 and V[A[i + 1]][2] - V[A[0]][2] * 0 <= V[B_[j + 1]][2]: q = (A[i], A[i + 1], B_[j]); i += 1
                else: q = (A[i], B_[j + 1], B_[j]); j += 1
                p = np.array([V[v] for v in q]); k = np.cross(p[1] - p[0], p[2] - p[0]) @ m
                if abs(k) > 1e-3: F.append(list(q if k > 0 else q[::-1])); K.append(WALL)
        return np.array(V), np.array(F), np.array(N), np.array(UV), np.array(W), np.array(K)


# ------------------------------------------------------------------ strips: face and collar
def loft(P, kind, W, closed=False, smooth=60.0):
    """grid of points (rows along, columns across, left hand to right hand seen along the line) -> V, F, N, UV, W, K; corners where the surface turns more than `smooth` are doubled"""
    P = np.asarray(P, float); n, m = P.shape[:2]; r = np.arange(n if closed else n - 1); I = lambda i, j: (i % n) * m + j; F = []
    for i in r:
        for j in range(m - 1): a, b, c, d = I(i, j), I(i, j + 1), I(i + 1, j + 1), I(i + 1, j); Q = P.reshape(-1, 3); F += [(a, b, c), (a, c, d)] if math.dist(Q[a], Q[c]) <= math.dist(Q[b], Q[d]) else [(a, b, d), (b, c, d)]
    F = np.array(F); V = P.reshape(-1, 3); a = V[F]; c = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); ok = np.linalg.norm(c, axis=1) > 1e-3; F, c = F[ok], c[ok]; N = np.zeros_like(V)
    for k in range(3): np.add.at(N, F[:, k], unit(c) * np.sqrt(np.linalg.norm(c, axis=1))[:, None])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, m // 2], axis=0), axis=1))]; t = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)], 1); UV = np.stack([np.repeat(s, m), t.ravel()], 1); return V, F, unit(N), UV, np.asarray(W, float).reshape(-1, 4), np.full(len(F), kind)


def collar(line, height, h=9.0, w=32.0, side=-1, closed=False, inset=3.0, step=20.0, seed=0, water=None, ends=48.0, lee=(1.0, 0.0), sink=.5):
    """seam strip where stone meets ground. line = foot of the stone (points; a polygon with closed=True); side = +1: the ground lies left of the line, -1 right. The inner edge lies `inset` inside the stone, h (4 to 14) over
    the ground, the outer edge is flush with it: same height, slope and paint, then a last column `sink` under it. Lies on the ground: nothing has to be cut out"""
    T = many(height); L = np.asarray(line, float)[:, :2]; L = np.vstack([L, L[:1]]) if closed else L; Q = arcs(L)[-1]; f = lambda v: np.stack([np.interp(np.mod(v, Q) if closed else np.clip(v, 0, Q), arcs(L), L[:, k]) for k in (0, 1)], 1)
    v = np.linspace(0, Q, int(Q / 2) + 2); d = unit(f(v + 9) - f(v - 9)); m = np.stack([-d[:, 1], d[:, 0]], 1); q = np.r_[0, np.cumsum(np.maximum(np.hypot(*np.diff(f(v) + m * w * 1.2, axis=0).T), np.maximum(np.hypot(*np.diff(f(v) - m * w * 1.2, axis=0).T), np.hypot(*np.diff(f(v), axis=0).T))))]; n = max(3, int(math.ceil(q[-1] / step))); s = np.interp(np.linspace(0, q[-1], n + 1), q, v)[:n if closed else n + 1]      # closer where it turns
    p = f(s); d = unit(f(s + 9) - f(s - 9)); m = np.stack([-d[:, 1], d[:, 0]], 1) * side
    if closed and (area(L[:-1]) > 0) == (side > 0): m = -m                                                    # a polygon: the ground is outside, whichever way it runs
    e = np.ones(len(s)) if closed else np.sin(np.clip(np.minimum(s, Q - s) / ends, 0, 1) * math.pi / 2) * .9 + .1; k = np.tanh((m @ np.asarray(lee, float)) * 1.0); hh = np.clip(h * (1 + .35 * noise(p[:, 0], p[:, 1], 80, seed + 61, 2) + .15 * k), 4, 14) * e; ww = np.clip(w * (1 + .30 * noise(p[:, 0], p[:, 1], 130, seed + 62, 1) + .12 * k), 14, 60) * (.35 + .65 * e)
    t = np.array((0, .14, .30, .48, .68, .86, 1.0, 1.10)); off = np.concatenate([[-inset], (t[1:] * 1.0)]); P, W = [], []
    for j, q in enumerate(t):
        o = ww * q if j else np.full(len(s), -inset); xy = p + m * o[:, None]; g = T(*xy.T); g0 = T(*(p + m * 2).T); r = (1 - min(q, 1)) ** 2 * (1 + .5 * min(q, 1)); z = (g if j else g0) + hh * r - (sink if j == len(t) - 1 else 0) + (.12 if 0 < q <= 1 else 0); P.append(np.column_stack([xy, z])); w0 = land_weights(*xy.T, g, slope_of(T, xy), None if water is None else g - water); b = ss(.4, 1, min(q, 1)); sn = np.clip(.84 + .4 * noise(*xy.T, 48, 45, 2), 0, 1) * (1 if water is None else ss(3, 16, z - water)); w1 = np.column_stack([1 - sn, 0 * sn, sn, w0[:, 3]]); W.append(w0 * b + w1 * (1 - b))
    P, W = np.stack(P, 1), np.stack(W, 1); flip = side > 0 if not closed else bool(turn(d[0], m[0]) > 0); P, W = (P[:, ::-1], W[:, ::-1]) if flip else (P, W); V, F, N, UV, W, K = loft(P, GROUND, W, closed); UV = V[:, :2].copy(); nt = normals_of(T, V[:, :2]); q = np.tile(np.r_[np.zeros(5), 1.0, 1.0, 1.0][::-1 if flip else 1], len(P)); q = q * 1.0; q[np.tile(np.arange(8)[::-1 if flip else 1] == 5, len(P))] = .5; N = unit(N * (1 - q[:, None]) + nt * q[:, None]); return Patch(V, F, N, UV, W, K, (), [np.vstack([P[:, 0, :2], P[::-1, -1, :2]])], (), ['collar: %.0f u long' % Q], ())


def slope_of(T, xy, h=8.0): x, y = xy[:, 0], xy[:, 1]; return np.hypot(T(x + h, y) - T(x - h, y), T(x, y + h) - T(x, y - h)) / (2 * h)
def normals_of(T, xy, h=24.0): x, y = xy[:, 0], xy[:, 1]; return unit(np.stack([-(T(x + h, y) - T(x - h, y)) / (2 * h), -(T(x, y + h) - T(x, y - h)) / (2 * h), np.ones(len(x))], 1))


def face(line, side, top, height, batter=.14, cope=5.0, back=40.0, heap=9.0, heap_w=34.0, ends='sink', run=96.0, step=18.0, wave=1.2, water=None, seed=0, deep=8.0):
    """stone-faced bank. line = foot of its front; side = +1: the front looks to the left of the line. top = height of the crest (number or f(arc length)); height = ground before and behind it. Section from behind: flush with the ground,
    up to the crest, coping rounded with radius `cope`, front leaning back by `batter`, `deep` into the ground; before it a heap (collar). ends = 'sink' (runs down into the ground over `run`) or 'open' (it goes on)"""
    T = many(height); L = round_line(line, step, 14.0); s = arcs(L); d = unit(np.gradient(L, axis=0)); m = np.stack([-d[:, 1], d[:, 0]], 1) * side; H = np.asarray(top(s) if callable(top) else np.full(len(s), float(top))); gb, gf = T(*(L - m * (back + 8)).T), T(*(L + m * 6).T); H = H + wave * noise(s, 0 * s, 120, 71 + seed, 2)
    if ends == 'sink': k = np.minimum(ss(0, run, s), ss(0, run, s[-1] - s)); lo = np.minimum(gb, gf) - 3; H = lo + (H - lo) * k
    zf = gf - deep; tall = np.maximum(H - zf, cope * 1.5); nr = max(2, int(math.ceil(tall.max() / 19))); P, W = [], []; a = np.radians((0, 22, 45, 68, 90)); crest = tall * batter; stone = np.array((0, 1.0, 0, 0)); snow = lambda k: np.array((1 - k, 0, k, 0))
    def put(o, z, w): P.append(np.column_stack([L + m * np.asarray(o, float).reshape(-1, 1), z])); W.append(np.asarray(w, float) if np.ndim(w) == 2 else np.tile(w, (len(s), 1)))
    bx = -crest - cope; q0 = L + m * (bx - back)[:, None]; g0 = T(*q0.T); put(bx - back - 4, g0 - .8, land_weights(*q0.T, g0, slope_of(T, q0))); put(bx - back, g0 + .05, land_weights(*q0.T, g0, slope_of(T, q0)))
    for t in (.25, .5, .75, .93): o = bx - back * (1 - t); q = L + m * o[:, None]; g = T(*q.T); r = ss(0, 1, t); put(o, g * (1 - r) + np.maximum(H, g if ends == 'open' else -1e9) * r, land_weights(*q.T, g, slope_of(T, q)) * (1 - t) + t * snow(.85) + 0)
    for i, b in enumerate(a): put(bx + cope * np.sin(b), H - cope * (1 - np.cos(b)), snow(.8) if i == 0 else stone * (.35 + .65 * min(1, i / 2)) + snow(1.0) * (.65 - .65 * min(1, i / 2)))
    for r in range(1, nr + 1): f = r / nr; put(-crest * (1 - f), (H - cope) * (1 - f) + zf * f, stone)
    P, W = np.stack(P, 1), np.stack(W, 1); flip = side > 0; P, W = (P[:, ::-1], W[:, ::-1]) if flip else (P, W); V, F, N, UV, W, K = loft(P, WALL, W); c = V[F].mean(1); n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); K = np.where(n[:, 2] > .75 * np.linalg.norm(n, axis=1), GROUND, WALL)
    if heap: g = T; q = L + m * (-(gf - zf) * batter)[:, None]; C = collar(q, T, heap, heap_w, side, False, 4.0, 22.0, seed, water, ends=run * .6 if ends == 'sink' else 1.0); nv = len(V); V, N, UV, W, F, K = np.vstack([V, C.V]), np.vstack([N, C.N]), np.vstack([UV, C.UV]), np.vstack([W, C.W]), np.vstack([F, C.F + nv]), np.concatenate([K, C.K])
    hulls = [(np.array([L[i] + m[i] * (-crest[i] - cope - 6), L[j] + m[j] * (-crest[j] - cope - 6), L[j], L[i]]), float(min(zf[i], zf[j])), float(min(H[i], H[j]))) for i, j in zip(range(len(s) - 1), range(1, len(s))) if min(H[i], H[j]) > min(gf[i], gf[j]) + 6]
    return Patch(V, F, N, UV, W, K, (), [np.vstack([L + m * (bx - back)[:, None], (L + m * heap_w)[::-1]])], hulls, ['face: %.0f u long, up to %.0f high' % (s[-1], (H - gf).max())], ())


# ------------------------------------------------------------------ the pure calls of one feature
def bank(line, side, height, water, bed, half, sheet=None, normal=None, key='bank', **kw):
    """-> Patch. line = middle of the river, side +1 left / -1 right, half = half the width of the bed; more: Bank"""
    b = Bank(line, side, height, water, bed, half, **kw); return mesh(Field(height, [b], water), sheet, normal, key)[0]


def ramp(bridge, road, height, sheet=None, normal=None, key='ramp', water=None, **kw):
    """-> Patch. bridge = End, road = Road or End; more: Ramp"""
    r = Ramp(bridge, road, height, **kw); p = mesh(Field(height, [r], water), sheet, normal, key)
    if not p: return None
    q = max(p, key=lambda a: len(a.F)); q.feature = r; q.all = p; return q


# ------------------------------------------------------------------ places
def strip_lines(line, half, kind, step):
    """lines of a road's strips as ground_mesh.Sheet.road lays them: same stations, same mitres"""
    P = np.asarray(line, float)[:, :2]; q = arcs(P); k = [0.0] + [s for s in q if 4 < s < q[-1] - 4] + [q[-1]]; st = [0.0]
    for a, b in zip(k, k[1:]): n = max(1, math.ceil((b - a) / step - 1e-9)); st += [a + (b - a) * i / n for i in range(1, n + 1)]
    p = np.stack([np.interp(st, q, P[:, i]) for i in (0, 1)], 1); d = unit(np.diff(p, axis=0)); a, b = np.vstack([d[:1], d]), np.vstack([d, d[-1:]]); n = np.stack([-(a + b)[:, 1], (a + b)[:, 0]], 1); n = n * (2 / np.maximum(.5, (n ** 2).sum(1)))[:, None]; return [p + n * (half * f * sg) for f in (1.0, *CUTS[kind]) for sg in (-1, 1)] + [p]


def road_of(roads, p, d):
    """the road that a bridge end stands on -> (line leading away from the bridge, road) or None"""
    best = None
    for r in roads:
        L = np.asarray(r['line'], float)[:, :2]; e, s, _ = project([p[0]], [p[1]], L); q, u = at_arc(L, float(s[0])); c = float(u @ d); last = arcs(L)[-1]
        if e[0] > r['half'] * .8 or abs(c) < .5: continue
        s = float(s[0]); far = last - s if c > 0 else s
        if far < 120: continue
        if best is None or e[0] < best[0]: k = arcs(L); best = (e[0], np.vstack([[q], L[k > s + 1]]) if c > 0 else np.vstack([[q], L[k < s - 1][::-1]]), r)
    return best and best[1:]


def deck_end(b, e):
    """a bridge's end e (0, 1): middle, direction away from the bridge, height and rise a unit in that direction, by the layout"""
    L = np.asarray(b['line'], float)[:, :2]; q = arcs(L); z = b['z'] if isinstance(b['z'], (list, tuple)) else [b['z']] * 2; g = np.linspace(0, q[-1], len(z)); return (L[0], unit(L[0] - L[1]), float(z[0]), -(z[1] - z[0]) / (g[1] - g[0])) if e == 0 else (L[-1], unit(L[-1] - L[-2]), float(z[-1]), (z[-1] - z[-2]) / (g[-1] - g[-2]))


def footprint(b, more=0.0):
    """plan of a bridge deck, right side first"""
    L = np.asarray(b['line'], float)[:, :2]; d = unit(np.diff(L, axis=0)); a, c = np.vstack([d[:1], d]), np.vstack([d, d[-1:]]); n = np.stack([-(a + c)[:, 1], (a + c)[:, 0]], 1); n = n * (2 / np.maximum(.5, (n ** 2).sum(1)))[:, None] * (b['w'] / 2 + more); return np.vstack([L - n, (L + n)[::-1]])


def roads_of(d):
    """the layout's roads as this file wants them"""
    out = []
    for r in d['roads']: k = SURFACE[r['surface']]; out.append(dict(id=r['id'], line=np.asarray(r['line'], float)[:, :2], half=r['w'] / 2.0, kind=k, step=64.0 if r['surface'] == 'asphalt' else 84.0))
    return out


def near_roads(roads, boxes):
    """only the roads that run through the boxes, with their strip lines cut to them"""
    out = []; B = np.array(boxes)
    for r in roads:
        P = even(r['line'], 40.0); k = np.zeros(len(P), bool)
        for b in B: k |= (P[:, 0] > b[0] - 250) & (P[:, 0] < b[2] + 250) & (P[:, 1] > b[1] - 250) & (P[:, 1] < b[3] + 250)
        if k.any(): out.append(dict(r, lines=strip_lines(r['line'], r['half'], r['kind'], r['step'])))
    return out


def keep_out(d, at, far=190.0):
    """where no earth may be tipped, within `far` of the places `at`: the water side of the quays and the stairs in them -> [(polygon, highest ground, edge)], edge = (a, b) of a quay, the ground on its left, or None"""
    out = []; bed = next(float(w['z'] - w['depth']) for w in d['water'] if w['id'] == 'river_town'); mid = np.array([w['line'][1] for w in d['water'] if w['id'] == 'river_town'][0], float); at = np.asarray(at, float)
    for r in d['river_parts']:
        L = np.asarray(r.get('line', ()), float)
        if r['kind'] == 'quay' and 'culvert' not in r:
            u = unit(L[-1] - L[0]); n = left(u); n = n if (mid - L[0]) @ n > 0 else -n; a = L[0] - n * 4; end = float((L[-1] - L[0]) @ u) + 40; t, e = (at - a) @ u, np.abs((at - a) @ n); I = sorted((max(-130.0, q - far), min(end, q + far)) for q in t[e < far]); m = []
            for p, q in I:
                if q - p < 40: continue
                if m and p < m[-1][1] + 60: m[-1][1] = max(m[-1][1], q)
                else: m.append([p, q])
            for p, q in m: v, w = a + u * p, a + u * q; out.append((np.array([v, w, w + n * 150, v + n * 150]), bed, (v, w) if left(u) @ n < 0 else (w, v)))
        if r['kind'] == 'steps' and np.hypot(*(at - L.mean(0)).T).min() < far: u = unit(L[-1] - L[0]); n = left(u) * (r['w'] / 2 + 2); out.append((np.array([L[0] - n - u * 30, L[-1] - n, L[-1] + n, L[0] + n - u * 30]), None, None))
    return out


def ramp_features(d, height, tested=None):
    """a ramp for every bridge end of the layout that meets the ground, the blown bridge left out -> [(name, Ramp)]"""
    out = []; roads = roads_of(d); H = many(height); keep = keep_out(d, [deck_end(b, e)[0] for b in d['bridges'] if b.get('kind') != 'blown' for e in (0, 1)])
    for b in d['bridges']:
        if b.get('kind') == 'blown': continue
        for e in (0, 1):
            p, u, z, g = deck_end(b, e); r = road_of(roads, p, u); lift_ = .4 if b.get('tank') else 0.0; low = [(footprint(b), None if b.get('tank') else (lambda x, y, z=z, t=b['thick']: np.full(np.shape(x), z - t - 2)))]
            if b.get('tank'): A = End(p, u, b['w'], z + lift_, np.clip(g, -.12, .12))
            else: A = End(p, u, b['w'], z, 0.0)
            R = Road(r[0], r[1]['half'] * 2, H, r[1]['kind'], id=r[1]['id']) if r else Road(np.array([p, p + u * 400]), b['w'] + 8, H, None); m = [k for k in keep if project(*p[:, None], k[0], None, True)[0][0] < 190 or inside(*p[:, None], k[0])[0]]
            f = Ramp(A, R, H, low=[k[:2] for k in m] + low, ledges=[k[2] for k in m if k[2]], run=96.0 if b.get('tank') else 56.0, fall=.74 if b.get('tank') else .66, most=200.0 if b.get('tank') else 90.0, longest=420.0 if b.get('tank') else 260.0, brow=30.0 if b.get('tank') else 22.0, half=None if r else 0.0); out.append(('%s_%s' % (b['id'], 'ab'[e]), f))
    return out


class Site:
    """the ground round the blown bridge from models/bridge/site_blown.json, without the generator"""
    def __init__(self, path=None):
        import json, os
        path = path or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'models/bridge/site_blown.json')
        with open(path, encoding='utf8') as f: j = json.load(f)
        self.surf = self.ground = Grid(j['x0'], j['y0'], j['step'], j['z']); w = j['water']; self.d = dict(water=[w], bridges=j['bridges'], roads=j['roads'], river_parts=j.get('parts', []), foot_routes=j.get('foot_routes', []), cover=j.get('cover', []))


def frame_b(p):
    """bridge frame of the job (models/bridge/CONTRACT.md) -> world, plan only"""
    a = math.radians(4.645); c, s = math.cos(a), math.sin(a); p = np.asarray(p, float); return np.stack([-424 + p[..., 0] * c - p[..., 1] * s, 2690 + p[..., 0] * s + p[..., 1] * c], -1)


ABUTMENT = [[(-324, -140), (-242, -140), (-242, 140), (-324, 140)], [(242, -140), (324, -140), (324, 140), (242, 140)]]      # plan of the two stone abutments in the bridge frame
def blown_features(d, height, reach=340.0, feet=None, banks=True):
    """banks on both sides, `reach` up and down the river from the bridge, both ramps, and heaps at the feet of what stands there. feet = plans of the abutments in the world (default: ABUTMENT)"""
    H = many(height); w = next(q for q in d['water'] if q['id'] == 'river_upper'); L = np.asarray(w['line'], float)[:, :2]; s0 = float(project([-424.0], [2690.0], L)[1][0]); out = []; calm = [(np.asarray(r['line'], float), r['w'] / 2.0) for r in d['roads'] if project([-420.0], [2350.0], np.asarray(r['line'], float))[0][0] < 60]; feet = [frame_b(p) for p in ABUTMENT] if feet is None else feet
    if banks: out += [('bank_' + n, Bank(L, sd, H, float(w['z']), float(w['z'] - w['depth']), w['w'] / 2.0, w['bank_slope'], s0 - reach, s0 + reach, calm=calm, seed=k)) for k, (n, sd) in enumerate((('w', 1), ('e', -1)))]
    base = Field(H, [f for _, f in out]); roads = roads_of(d)
    for n, e in (('blown_w', 0), ('blown_e', 1)):
        b = next(q for q in d['bridges'] if q['id'] == n); p, u, z, g = deck_end(b, e); r = road_of(roads, p, u) or next(((q['line'] if n == 'blown_e' else q['line'][::-1], q) for q in roads if q['id'] == 'old_road_' + n[-1])); ln = np.asarray(r[0], float); ln = np.vstack([[p], ln]) if np.hypot(*(ln[0] - p)) > 4 else ln
        f = Ramp(End(p, u, b['w'], z, g), Road(ln, r[1]['half'] * 2, base.z, r[1]['kind'], id=r[1]['id']), base.z, grade=.18, flat=.06, low=[(footprint(b), z - b['thick'] - 3)], run=120.0, most=230.0, fall=.72, longest=560.0, wrap=84.0); out.append(('ramp_' + n[-1], f))
    out.append(('feet', Heap(feet, 11.0, 36.0, over=float(w['z']), off=[f for n, f in out if n[:4] == 'ramp']))); return out


def river_banks(d, height, skip=()):
    """banks of the two reaches with natural sides, for the whole river: every piece of bank outside quays and bridges -> [(name, Bank)]"""
    H = many(height); out = []; W = {w['id']: w for w in d['water']}; paths = [(np.asarray(r['line'], float)[:, :2], r['w'] / 2.0) for r in d['roads'] if r['id'] in ('ford_track',)] + [(np.asarray(r['line'], float)[:, :2], 60.0) for r in d['foot_routes']] + [(np.asarray(b['line'], float)[:, :2], b['w'] / 2.0) for b in d['bridges'] if b.get('kind') != 'blown'] + [(np.array([f[:2], (f[0] + 1, f[1])], float), f[2] / 2.0) for w in d['water'] for f in w.get('fords', ())]
    for n, a, e in (('river_upper', 330.0, 2150.0), ('river_lower', 1700.0, 3560.0)):
        w = W[n]; L = np.asarray(w['line'], float)[:, :2]; e = min(e, arcs(L)[-1] - 40)
        for k, (m, sd) in enumerate((('l', 1), ('r', -1))): out.append(('%s_%s' % (n, m), Bank(L, sd, H, float(w['z']), float(w['z'] - w['depth']), w['w'] / 2.0, w['bank_slope'], a, e, calm=paths, seed=k + 3)))
    return out


def water_level(d):
    """f(x, y): height of the nearest water, very low where none is within 700 u"""
    L = [(np.asarray(w['line'], float)[:, :2], float(w['z'])) for w in d['water']]
    def f(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); D = np.stack([project(x, y, l)[0] for l, _ in L]); return np.where(D.min(0) < 700, np.array([z for _, z in L])[D.argmin(0)], -1e4).reshape(x.shape)
    return f


def blown_site(C=None, feet=None, reach=340.0, out=None):
    """-> [Patch] for the blown bridge. Without C from models/bridge/site_blown.json. out = path of an npz for the pictures: P, N (n,3,3), W (n,3,4), UV (n,3,2), K, world coordinates"""
    C = C or Site(); f = [q for _, q in blown_features(C.d, C.ground, reach, feet)]; F = Field(C.ground, f, water_level(C.d), near_roads(roads_of(C.d), [q.box for q in f[2:4]])); P = mesh(F, C.surf if getattr(C, 'T', None) else None, C.T.normals if getattr(C, 'T', None) else None, 'blown'); field_of(P, F)
    if out: export(P, out)
    return P


def bridge_ramps(C, which=None):
    """-> [Patch] for every other bridge of the layout; which = names of bridges"""
    out = []
    for n, r in ramp_features(C.d, C.ground):
        if which and not any(n.startswith(w) for w in which): continue
        F = Field(C.ground, [r], water_level(C.d), near_roads(roads_of(C.d), [r.box])); P = mesh(F, C.surf if C.T else None, C.T.normals if C.T else None, n); field_of(P, F); [setattr(p, 'feature', r) for p in P]; out += P
    return out


def field_of(P, F):
    for p in P: p.field = F
    return P


def export(P, path):
    """npz for models/bridge/shots.py --extra"""
    q = [p.soup() for p in P]; np.savez_compressed(path, P=np.concatenate([a[0] for a in q]).astype('f4'), N=np.concatenate([a[1] for a in q]).astype('f4'), UV=np.concatenate([a[2] for a in q]).astype('f4'), W=np.concatenate([a[3] for a in q]).astype('f4'), K=np.concatenate([p.K for p in P]).astype('i1')); return path


# ------------------------------------------------------------------ into the map
def lift(C, field):
    """the heights of a field into the 8 u raster of the ground, before the sheet is made: then C.ground, C.surf, nav, clips, roads and everything that stands on them follow. Under a bridge the ground stays"""
    R = C.R
    for f in field.feats:
        b = f.box; i0, j0 = (max(0, int((b[k] - (R.x0, R.y0)[k]) / R.cell) - 1) for k in (0, 1)); i1, j1 = min(R.nx, int((b[2] - R.x0) / R.cell) + 2), min(R.ny, int((b[3] - R.y0) / R.cell) + 2); f.win = (slice(j0, j1), slice(i0, i1))
    hit = np.zeros((R.ny, R.nx), bool)
    for f in field.feats: hit[f.win] = True
    j, i = np.nonzero(hit); x, y = R.xs[i], R.ys[j]; d = field.z(x, y) - field.T(x, y); k = np.abs(d) > .01
    for A in {id(a): a for a in (R.sheet, R.ground)}.values(): A[j[k], i[k]] += d[k].astype(A.dtype)
    C._tiles.clear(); return int(k.sum())


def cut(C, patch):
    """takes the patch's cells out of the terrain sheet: whole 32 u cells, so its cut runs along the sheet's own lines. Call it before ground_mesh.Sheet is made (the tiles then get cells of 32 u); write() takes the holes out
    of C.holes again, for a thing that stands on the bank is no thing over a hole"""
    patch.holes = [[(float(a), float(b)) for a, b in r] for r in patch.rects]; C.holes += patch.holes


def plan(C, ramps=True, blown=True, banks=True, feet=None):
    """first line of ground.build: works out all fields on the design height, lifts the raster, cuts the sheet. Keeps the fields in C.banks2"""
    G = C.ground; d = C.d; T0 = Raster(C); fs = []
    if banks: fs += river_banks(d, T0)
    if blown: fs += blown_features(d, T0 if not banks else Field(T0, [f for _, f in fs]).z, feet=feet, banks=not banks)
    if ramps: fs += ramp_features(d, T0 if not banks else Field(T0, [f for _, f in fs if isinstance(f, Bank)]).z)
    f = [q for _, q in fs]; F = Field(T0, f, water_level(d), near_roads(roads_of(d), [q.box for q in f if not isinstance(q, Bank)])); C.banks2 = types_(field=F, rects=[], patches=[])
    for M, x0, y0 in cells(F, T0): C.banks2.rects += rectangles(M, x0, y0, GRID)
    C.banks2.lifted = lift(C, F); C.banks2.holes = [[(float(a), float(b)) for a, b in r] for r in C.banks2.rects]; C.holes += C.banks2.holes; return C.banks2


def build(C, mat=BANK_MAT):
    """after ground.terrain: meshes of the fields of plan(C), rim on the finished sheet, written and registered"""
    B = C.banks2; C.holes[:] = [h for h in C.holes if not any(h is q for q in B.holes)]; B.patches = field_of(mesh(B.field, C.surf, C.T.normals, 'banks2'), B.field)
    for i, p in enumerate(B.patches): p.holes = []; write(C, p, 'banks2/%d' % i, mat)
    n = sum(len(p.F) for p in B.patches); C.note('banks2: %d patches, %d triangles, %d cells of the raster lifted; %s' % (len(B.patches), n, B.lifted, '; '.join(q for p in B.patches for q in p.notes if 'RED' in q) or 'all ramps within their grade')); return B.patches


def types_(**k): import types; return types.SimpleNamespace(**k)


class Raster:
    """a copy of the design height, so that lift() does not change what the fields were made from"""
    def __init__(self, C): R = C.R; self.g = Grid(R.x0 + R.cell / 2, R.y0 + R.cell / 2, R.cell, np.array(R.sheet, float))
    def __call__(self, x, y): return self.g(x, y)


def register(vmat=BANK_VMAT, units=BANK_UNITS):
    """call once when cf_br_bank.vmat (models/bridge/mats.py) is compiled into the addon: from then on faces with stones in them get it. Without this call the ground's own materials are used"""
    import ctx as X, vmesh; X.MATS[BANK_MAT] = (vmat, units, 'floor'); vmesh.TEX_SIZE.setdefault(vmat, (2048, 2048))


def write(C, patch, key, mat=BANK_MAT, wall='g_mason', layer='world'):
    """puts a patch into the map through ground_mesh.write: one mesh for each 1024 tile. Faces with stone in them get `mat` (blend x = stone, y = snow, z = wet, over earth); all others the ground's own material with the
    ground's own paint at the rim, which turns into the patch's weights inside; the road goes on with its own strips and paint. mat=None or not registered (register()): ground materials only. Registers C.floor and C.solid"""
    import ctx as X, ground_mesh as M; C.holes[:] = [h for h in C.holes if not any(h is q for q in getattr(patch, 'holes', ()))]
    if mat is not None and mat not in dict.keys(X.MATS): mat = None
    gl = C.gl; V, F, N, W, K = patch.V, patch.F, patch.N, patch.W, patch.K; sv, sf = patch.skirt() if len(patch.rim) else (np.zeros((0, 3)), np.zeros((0, 3), int)); fr, cls = frames(C, patch), np.array(['auto'] * len(F), object); c = V[F].mean(1)
    P = []
    for i, t in enumerate(F.tolist()):
        if K[i] == ROAD and fr[i] is not None: P.append(M.Piece([tuple(V[k, :2]) for k in t], fr[i][1], fr[i][0]))
        else: P.append(M.Piece([tuple(V[k, :2]) for k in t], 'auto', None))
    keep = [(p, t) for p, t in zip(P, F.tolist())]; count = getattr(gl, 'count', {}); gl.choose([tuple(v[:2]) for v in V], V[:, 2], keep); gl.count = count; stone = (W[F, STONE].max(1) > .04) & (K == GROUND) if mat else np.zeros(len(F), bool)
    if hasattr(patch, 'field') and patch.rects: w = ss(0, 60, rim_distance(patch, V)); bl, ti = gl.paint([(p, p.p) for p in P])
    else: w = np.ones(len(V)); bl, ti = gl.paint([(p, p.p) for p in P])
    bl, ti = np.asarray(bl).reshape(-1, 3, 4).copy(), np.asarray(ti).reshape(-1, 3, 4).copy(); name = np.array([p.cls for p in P], object); snowy = getattr(gl, 'snow', None) is not None
    if snowy: import winter_mats as WM
    if snowy or mat:                                                                                    # our weights over the ground's paint, from the rim inwards
        a = w[F] * (K == GROUND)[:, None]; raw = ss(0, .05, W[F, STONE] + ss(.0, .05, W[F, STONE].max(1, keepdims=True)) * .05)
        for m in sorted(set(name)):
            k = (name == m) & ~stone; x = {'g_dirt': 1.0, 'g_mud': 0.0, 'g_field': None}.get(m)
            if snowy and m in WM.GROUND: bl[k, :, 1] = bl[k, :, 1] * (1 - a[k]) + a[k] * WM.paint_for(m, W[F[k], SNOW])
            bl[k, :, 2] = bl[k, :, 2] * (1 - a[k]) + a[k] * W[F[k], WET] * .8
            if x is not None: r = np.maximum(a[k] * .5, a[k] * ss(0, .04, near_stone(F[k], F, W))); bl[k, :, 0] = bl[k, :, 0] * (1 - r) + r * x
        bl[stone] = np.stack([W[F[stone], STONE], WM.paint_for('g_dirt', W[F[stone], SNOW]) if snowy else W[F[stone], SNOW], W[F[stone], WET] * .8, 0 * W[F[stone], WET]], -1)
        name[stone] = mat
    name[K == WALL] = wall; bl[K == WALL] = 0; ti[K == WALL] = 1; T = np.floor(c[:, :2] / 1024).astype(int); tree = {}
    for tile in sorted(set(map(tuple, T.tolist()))):
        for part, sel in (('', (T == tile).all(1) & (K != WALL)), ('/wall', (T == tile).all(1) & (K == WALL))):
            q = np.nonzero(sel)[0]
            if not len(q): continue
            u, inv = np.unique(F[q], return_inverse=True); inv = inv.reshape(-1, 3); v = [tuple(map(float, V[i].round(5))) for i in u]; uv = [[tuple(patch.UV[k] / (X.MATS[wall][1], -X.MATS[wall][1])) for k in F[i]] if K[i] == WALL else [(V[k, 0] / BANK_UNITS, -V[k, 1] / BANK_UNITS) for k in F[i]] if name[i] == mat else [gl.uv(P[i], tuple(V[k, :2])) for k in F[i]] for i in q]
            nn = N[u]; kd = cKDTree(V[u]); M.write(C, v, [list(map(int, t)) for t in inv], [str(n) for n in name[q]], uv, (bl[q].reshape(-1, 4).round(3), ti[q].reshape(-1, 4).round(3)), '%s/%d,%d%s' % (key, *tile, part), vnormal=lambda p, kd=kd, nn=nn: nn[kd.query(np.asarray(p, float))[1]], layer=layer)
    if len(sf): f = [list(map(int, t)) for t in sf]; M.write(C, [tuple(map(float, p)) for p in sv], f, ['g_mud'] * len(f), [[(sv[k, 0] / 512, -sv[k, 1] / 512) for k in t] for t in f], (np.tile((0, .6, 0, 0), (3 * len(f), 1)), np.ones((3 * len(f), 4))), key + '/skirt', layer='deco')
    for k in patch.kerbs: kerb(C, k, key)
    for o in patch.outline: C.floor([(float(a), float(b)) for a, b in np.asarray(o)[:, :2]], lambda x, y, p=patch: p.z(x, y), key)
    for i, (p, z0, z1) in enumerate(patch.hulls): p = [(float(a), float(b)) for a, b in (p if area(p) > 0 else p[::-1])]; C.solid(p, z0, z1, key + (' face' if not patch.rects else ' ramp'), 'detail')
    patch.paint_ = (bl, ti, name); return patch


def near_stone(f, F, W):
    """1 at corners that also belong to a face with stone in it"""
    s = np.zeros(len(W)); np.maximum.at(s, F.ravel(), np.repeat(W[F, STONE].max(1), 3)); return s[f]


def rim_distance(patch, V):
    a = patch.V[[i for i, _ in patch.rim]][:, :2]; b = patch.V[[j for _, j in patch.rim]][:, :2]; T = cKDTree((a + b) / 2); d, k = T.query(V[:, :2], k=min(6, len(a))); e = (b - a)[k]; q = V[:, None, :2] - a[k]; t = np.clip((q * e).sum(-1) / np.maximum((e ** 2).sum(-1), 1e-9), 0, 1); return np.hypot(*np.moveaxis(q - t[..., None] * e, -1, 0)).min(1)


def frames(C, patch):
    """for each road face the strip of the sheet's road it lies on: (frame, class); past the end of a road its last strip goes on"""
    import ground_mesh as M; out = [None] * len(patch.F); k = np.nonzero(patch.K == ROAD)[0]
    if not len(k): return out
    c = patch.V[patch.F[k]].mean(1)[:, :2]; b = patch.box
    for r in reversed(C.sheet.roads):
        Q = {}
        for q in r['quads']:
            if isinstance(q[1], M.Strip): Q.setdefault(id(q[1]), q)
        if not Q: continue
        for _, fr, s, t, _i in Q.values():
            if not (min(fr.a[0], fr.b[0]) - 300 < b[2] and max(fr.a[0], fr.b[0]) + 300 > b[0] and min(fr.a[1], fr.b[1]) - 300 < b[3] and max(fr.a[1], fr.b[1]) + 300 > b[1]): continue
            na, nb = np.array(fr.na), np.array(fr.nb); h = r['half']; e = np.array([np.array(fr.a) - na * h, np.array(fr.b) - nb * h, np.array(fr.b) + nb * h, np.array(fr.a) + na * h]); I = inside(*c.T, e)
            for i in np.nonzero(I)[0]:
                if out[k[i]] is None: out[k[i]] = (fr, r['cls'](s, float(fr.st(c[i])[1])) if callable(r['cls']) else r['cls'])
    for f in [f for f in patch.field.feats if getattr(f, 'own', None)] if hasattr(patch, 'field') else ():      # on the crown of a ramp the strips turn with it
        I = np.nonzero(f.road(*c.T))[0]; R = next((r for r in C.sheet.roads if r.get('tag') == f.own and any(isinstance(q[1], M.Strip) for q in r['quads'])), None)
        if R is None or not len(I): continue
        q = min((q for q in R['quads'] if isinstance(q[1], M.Strip)), key=lambda q: math.dist(np.mean(q[0], 0), f.B.p))[1]; p = f.B.p; s0, t0 = q.st(p); s1, _ = q.st(p + f.B.d * 20); _, t1 = q.st(p + left(f.B.d) * 20); a, b = np.sign(s1 - s0) or 1.0, np.sign(t1 - t0) or 1.0; J = np.unique(patch.F[k[I]]); v, u = f.find(*patch.V[J, :2].T)
        memo = {tuple(patch.V[j, :2]): (float(s0 - a * (1 - vv) * f.len), float(t0 + b * uu * f.B.w / 2)) for j, vv, uu in zip(J, v, u)}
        class Along(M.Strip):
            def __init__(self, fr, memo, f, s0, t0, a, b): self.__dict__.update({q: getattr(fr, q) for q in ('a', 'b', 'na', 'nb', 'sa', 'sb', 'road')}); self.g = memo, f, s0, t0, a, b
            def st(self, q):
                memo, f, s0, t0, a, b = self.g; r = memo.get(tuple(q))
                if r is None: v, u = f.find(np.array([q[0]], float), np.array([q[1]], float)); r = memo[tuple(q)] = float(s0 - a * (1 - v[0]) * f.len), float(t0 + b * u[0] * f.B.w / 2)
                return r
        fr = Along(q, memo, f, s0, t0, a, b)
        for i in I: out[k[i]] = (fr, R['cls'](*fr.st(c[i])) if callable(R['cls']) else R['cls'])
    miss = [i for i in range(len(k)) if out[k[i]] is None]
    if miss:                                                                                            # between a road's end and the bridge
        class Past(M.Strip):
            def __init__(self, fr): self.__dict__.update({q: getattr(fr, q) for q in ('a', 'b', 'na', 'nb', 'sa', 'sb', 'road')})
            def st(self, q): L = math.dist(self.a, self.b); ux, uy = (self.b[0] - self.a[0]) / L, (self.b[1] - self.a[1]) / L; return self.sa + (self.sb - self.sa) * ((q[0] - self.a[0]) * ux + (q[1] - self.a[1]) * uy) / L, -(q[0] - self.a[0]) * uy + (q[1] - self.a[1]) * ux
        E = [(np.array(f[1].a if j == 0 else f[1].b), f, r) for r in C.sheet.roads for j, f in ((0, r['quads'][0]), (1, r['quads'][-1])) if r['quads'] and isinstance(r['quads'][0][1], M.Strip)] + [(np.mean(f[0], 0), f, r) for r in C.sheet.roads for f in r['quads'] if isinstance(f[1], M.Strip) and b[0] - 100 < f[0][0][0] < b[2] + 100 and b[1] - 100 < f[0][0][1] < b[3] + 100]
        if E:
            T = cKDTree(np.array([e[0] for e in E])); _, j = T.query(c[miss]); past = {}
            for i, n in zip(miss, j): f, r = E[n][1:]; p = past.setdefault(id(f[1]), Past(f[1])); out[k[i]] = (p, r['cls'](f[2], 99.0) if callable(r['cls']) else r['cls'])
    return out


def kerb(C, line, key, h=6.0, w=11.0):
    """a row of kerb stones along a ramp's crown: rounded top edge, ends run into the ground"""
    P = np.asarray(line, float); s = arcs(P); n = max(2, int(s[-1] / 24)); t = np.linspace(0, s[-1], n + 1); p = np.stack([np.interp(t, s, P[:, k]) for k in range(3)], 1); d = unit(np.gradient(p[:, :2], axis=0)); m = np.stack([-d[:, 1], d[:, 0]], 1); e = h * np.minimum(1, np.minimum(np.arange(n + 1), n - np.arange(n + 1)) / 1.0) - .6
    prof = [(-w / 2, -8), (-w / 2, -1.4), (-w / 2 + 1.4, 0), (w / 2 - 1.4, 0), (w / 2, -1.4), (w / 2, -8)]; G = np.stack([np.column_stack([p[:, :2] + m * a, p[:, 2] + e + b]) for a, b in prof], 1); V, F, N, UV, _, _ = loft(G[:, ::-1], WALL, np.zeros((G.shape[0] * 6, 4))); import ground_mesh as M; f = F.tolist(); M.write(C, [tuple(map(float, v)) for v in V], f, ['g_kerb'] * len(f), [[tuple(UV[k] / 192) for k in t] for t in f], None, key + '/kerb', layer='detail', smooth=50)


if __name__ == '__main__':
    import os, sys, time; t = time.time(); o = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'models/bridge/out/banks.npz'); os.makedirs(os.path.dirname(o), exist_ok=True); P = blown_site(out=o)
    print('%s: %d patches, %d triangles, %.1f s' % (o, len(P), sum(len(p.F) for p in P), time.time() - t)); [print('  ', p.key, len(p.V), 'corners', p.notes) for p in P]
