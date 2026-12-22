"""Lane layout rounds 2-3: the south extension as ONE welded ground surface per tile, trench cut in on its exact outline.
Round 1 laid 16 / 32-u grid sheets over a carved grid (slots behind the walls, folded skybox quads, ribbon under the ring). Here the ground is a
conforming triangulation: the wall line, the flat bank top and the bank toe are edges of it, so ground, wall and floor share vertices.
Own random streams; nothing of make_map's draws is touched. CT coordinates (x > 0) unless a side s is given. AI-generated (Claude) for skink52."""
import math, os, sys
sys.dont_write_bytecode = True
import numpy as np
from scipy.spatial import Delaunay
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = HERE
while not os.path.isfile(os.path.join(PROJ, 'tools', 'layout.py')): PROJ = os.path.dirname(PROJ)      # works from tools/ and from a work folder
sys.path.append(os.path.join(PROJ, 'tools'))
import layout as LY
from noise import fbm
CUT = -992.0                       # the live end wall's raster line (|x| 1572..1684, y -992): everything new lies south of it
EDGE = -6144.0; SKYEND = -30720.0
NEAR, MID = -1728.0, -3072.0       # zone A / B / C borders (props)
STRIP = (1440.0, 1824.0, -1024.0, CUT)     # per side: the piece of the live tile row that is cut out and rebuilt
WALL_OUT = 4.0                     # the earth wall stands 4 u behind the wall line (the revetments' backing ends at 3.2 u)
RINGS = (4.0, 26.0, 62.0, 114.0)   # wall top, end of the flat for the sandbags, bank mid, bank toe

def drift(y, s):
    a = np.clip((-y - 1900.0) / 2500.0, 0, 1); v = 304.0 * a * fbm(np.array([max(y, EDGE) / 3300.0]), np.array([s * 3.7]), 5.1, 2, seed=61)[0]
    if y < EDGE: b = np.clip((EDGE - y) / 4000.0, 0, 1); v += 500.0 * b * fbm(np.array([y / 9000.0]), np.array([2.2 + .15 * s]), 3.1, 2, seed=63)[0]
    return round(float(v) / 16.0) * 16.0

def fire_path(s, y_end):
    r = np.random.RandomState(1920 + (s < 0)); X, B = LY.XF, LY.XB - LY.XF
    pts = [(X, -900.0), (X, -1216.0), (X + B, -1216.0), (X + B, -1344.0)]; y = -1344.0
    while y > y_end - 400:
        bay, trav = 256.0, 128.0
        if y < NEAR: bay += 32.0 * r.randint(-2, 4); trav += 32.0 * r.randint(0, 2)
        x = X + drift(y, s); pts += [(x, y), (x, y - bay), (x + B, y - bay), (x + B, y - bay - trav)]; y -= bay + trav
    return pts

def support_path(s, y_end):
    pts = []; y = -1536.0; k = 0
    while y > y_end - 700:
        x = LY.XS + (48.0 if k % 2 else 0.0) + drift(y, s); pts += [(x, y), (x, y - 640.0)]; y -= 640.0; k += 1
    return pts

def snap(r):
    a, b, c, d = r; f = lambda v: 1300.0 + 16.0 * round((v - 1300.0) / 16.0); g = lambda v: 16.0 * round(v / 16.0); return (f(a), g(b), f(c), g(d))

def trench_rects(s, y_end, y_comm=-14000.0):
    """the dug trench, wall line to wall line, on the live map's own 16-u raster"""
    w = LY.HW; F, S = fire_path(s, y_end), support_path(s, y_end); out = []
    def add(P):
        for a, b in zip(P[:-1], P[1:]):
            if a != b: out.append((min(a[0], b[0]) - w, min(a[1], b[1]) - w, max(a[0], b[0]) + w, max(a[1], b[1]) + w))
    add(F); add(S)
    y = -1664.0
    while y > max(y_end, y_comm):
        xb = max(p[0] for p in F if abs(p[1] - y) < 420); xs = min(p[0] for p in S if abs(p[1] - y) < 660); xm = round((xb + xs) / 32.0) * 16.0
        add([(xb, y), (xm, y), (xm, y - 96.0), (xs + 24, y - 96.0)]); y -= 1920.0
    steps = [(LY.XF - w - 30, -1216.0 - w + 4, LY.XF - w, -900.0)]                       # fire steps: the stub and zone A's first bay
    P = [(p, q) for p, q in zip(F[:-1], F[1:]) if p[0] == q[0] and abs(p[0] - LY.XF) < 60 and NEAR < p[1] - 100 and p[1] < -1300 and p[1] - q[1] > 160]
    steps += [(p[0] - w - 30, q[1] - w + 4, p[0] - w, p[1] + w - 4) for p, q in P]
    return [snap(r) for r in out + steps], [snap(r) for r in steps]

def dist(R, x, y):
    """(distance to the trench outline: < 0 inside, front weight 0 rear .. 1 toward no man's land)"""
    x = np.asarray(x, float).ravel(); y = np.asarray(y, float).ravel(); best = np.full(len(x), 1e9); ex = np.zeros(len(x))
    for a, b, c, d in R:
        near = (x > a - 700) & (x < c + 700) & (y > b - 700) & (y < d + 700)
        if not near.any(): continue
        X, Y = x[near], y[near]; dx = np.maximum(np.maximum(a - X, X - c), 0); dy = np.maximum(np.maximum(b - Y, Y - d), 0); o = np.hypot(dx, dy)
        o = np.where(o > 0, o, -np.minimum(np.minimum(X - a, c - X), np.minimum(Y - b, d - Y))); k = o < best[near]; i = np.nonzero(near)[0][k]
        best[i] = o[k]; ex[i] = np.where(a > X, a - X, 0)[k]
    c = np.where(best > 0, ex / np.maximum(best, 1e-6), 0); t = np.clip((c - .45) / .4, 0, 1); return best, t * t * (3 - 2 * t)

def union_edges(R, w, y0, y1, ybreak=(), split=True):
    """boundary of the rectangles grown by w (a square brush: mitred, never folds), cut to y0..y1: list of (p, q) with the inside on the left"""
    G = [(a - w, max(b - w, y0), c + w, min(d + w, y1)) for a, b, c, d in R if b - w < y1 and d + w > y0]
    xs = np.unique([v for r in G for v in (r[0], r[2])]); ys = np.unique([v for r in G for v in (r[1], r[3])] + [v for v in ybreak if y0 <= v <= y1]); M = np.zeros((len(xs) + 1, len(ys) + 1), bool)
    for a, b, c, d in G: M[np.searchsorted(xs, a) + 1:np.searchsorted(xs, c) + 1, np.searchsorted(ys, b) + 1:np.searchsorted(ys, d) + 1] = True
    out = []
    for i in range(len(xs)):
        for j in range(len(ys) - 1):
            l, r = M[i, j + 1], M[i + 1, j + 1]
            if l != r: out.append(((xs[i], ys[j]), (xs[i], ys[j + 1])) if l else ((xs[i], ys[j + 1]), (xs[i], ys[j])))
    for j in range(len(ys)):
        if ys[j] <= y0 + 1e-6 or ys[j] >= y1 - 1e-6: continue                          # the open ends at the seam and the map edge are not walls
        for i in range(len(xs) - 1):
            lo, hi = M[i + 1, j], M[i + 1, j + 1]
            if lo != hi: out.append(((xs[i + 1], ys[j]), (xs[i], ys[j])) if lo else ((xs[i], ys[j]), (xs[i + 1], ys[j])))
    # join collinear pieces, then break only where a 512-u tile border crosses
    st = {}; [st.setdefault(p, []).append(q) for p, q in out]; dr = lambda p, q: (np.sign(q[0] - p[0]), np.sign(q[1] - p[1])); ends = {(q, dr(p, q)) for p, q in out}; res = []
    for p, q in out:
        d = dr(p, q)
        if (p, d) in ends: continue
        while True:
            n = [z for z in st.get(q, []) if dr(q, z) == d]
            if not n: break
            q = n[0]
        k = 1 if d[0] == 0 else 0; lo, hi = sorted((p[k], q[k])); cu = [v for v in np.arange(math.ceil(lo / 512) * 512, hi, 512.0) if lo + 1e-6 < v]; cu = (cu if d[k] > 0 else cu[::-1]) if split else []
        V = [p] + [((c, p[1]) if k == 0 else (p[0], c)) for c in cu] + [q]; res += list(zip(V[:-1], V[1:]))
    return res

def inside(R, w, x, y):
    m = np.zeros(len(x), bool)
    for a, b, c, d in R: m |= (x > a - w) & (x < c + w) & (y > b - w) & (y < d + w)
    return m

def triangulate(L, segs, border, log=print):
    """conforming Delaunay: L (n, 2) free points, segs [(p, q, max length)], border [(p, q)] lines whose points are already in L (tile edges).
    Free points nearer than 0.3 x the segment length to a segment go. -> points, triangles (ccw), number of rounds"""
    from scipy.spatial import cKDTree
    keep = np.ones(len(L), bool); S = []; pts = [L[:0]]
    onb = np.zeros(len(L), bool)
    for (p, q) in border:
        p, q = np.array(p, float), np.array(q, float); v = q - p; l = np.hypot(*v); t = ((L - p) @ v) / l; h = np.abs((L[:, 0] - p[0]) * v[1] - (L[:, 1] - p[1]) * v[0]) / l; onb |= (h < 1e-6) & (t > -1e-6) & (t < l + 1e-6)
    for p, q, ml in segs:
        p, q = np.array(p, float), np.array(q, float); v = q - p; l = np.hypot(*v); n = max(1, int(math.ceil(l / ml - 1e-6))); T = p + v * (np.arange(n + 1) / n)[:, None]; pts.append(T); S += list(zip(map(tuple, np.round(T[:-1], 3)), map(tuple, np.round(T[1:], 3))))
        lo, hi = np.minimum(p, q) - 20, np.maximum(p, q) + 20; c = np.nonzero((L[:, 0] > lo[0]) & (L[:, 0] < hi[0]) & (L[:, 1] > lo[1]) & (L[:, 1] < hi[1]))[0]
        t = np.clip(((L[c] - p) @ v) / l ** 2, 0, 1); dd = np.hypot(*(L[c] - p - t[:, None] * v).T); keep[c[(dd < min(.3 * ml, 9.0)) & ~onb[c]]] = False; keep[c[dd < 1e-3]] = False
    P = np.unique(np.round(np.concatenate([L[keep]] + pts), 3), axis=0)
    for (p, q) in border:                                      # the tile borders are edges too: nothing may straddle one
        p, q = np.array(p, float), np.array(q, float); a = 1 if p[0] == q[0] else 0; k = np.abs(P[:, 1 - a] - p[1 - a]) < 1e-6; k &= (P[:, a] > min(p[a], q[a]) - 1e-6) & (P[:, a] < max(p[a], q[a]) + 1e-6)
        Q = P[k]; Q = Q[np.argsort(Q[:, a])]; S += list(zip(map(tuple, Q[:-1]), map(tuple, Q[1:])))
    S = list({(min(a, b), max(a, b)) for a, b in S})
    for rnd in range(12):
        T = Delaunay(P).simplices; a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]; ar = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]); T[ar < 0] = T[ar < 0][:, ::-1]; T = T[np.abs(ar) > 1e-3]
        E = {tuple(e) for e in np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1).tolist()}; ix = {tuple(p): i for i, p in enumerate(P)}; bad = []; S2 = []
        for p, q in S:
            i, j = ix[p], ix[q]
            if (min(i, j), max(i, j)) in E: S2.append((p, q)); continue
            m = tuple(np.round((np.array(p) + q) / 2, 3)); bad.append(m); S2 += [(p, m), (m, q)]
        S = S2
        if not bad: return P, T, S, rnd
        P = np.unique(np.concatenate([P, np.array(bad)]), axis=0)
    raise SystemExit('triangulation: %d segments still missing' % len(bad))

def weld_quads(P, T, step=None):
    """pairs of triangles that fill an axis-aligned rectangle become one quad (fewer faces in the vmap; the same triangles drawn)"""
    E = {}; used = np.zeros(len(T), bool); F = []
    for t, tri in enumerate(T.tolist()):
        for k in range(3): E.setdefault((min(tri[k], tri[(k + 1) % 3]), max(tri[k], tri[(k + 1) % 3])), []).append((t, tri[(k + 2) % 3]))
    for (i, j), L in E.items():
        if len(L) != 2 or used[L[0][0]] or used[L[1][0]]: continue
        a, b = P[i], P[j]
        if a[0] == b[0] or a[1] == b[1]: continue
        k, l = L[0][1], L[1][1]; c = {tuple(P[k]), tuple(P[l])}
        if c == {(a[0], b[1]), (b[0], a[1])}:
            q = [i, k, j, l]; p = P[q]; A = np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]); F.append(q if A > 0 else q[::-1]); used[L[0][0]] = used[L[1][0]] = True
    return F + [t for t, u in zip(T.tolist(), used) if not u]

def ruin(x, y):
    n = fbm(np.asarray(x) / 210.0, np.asarray(y) / 210.0, 9.3, 2, seed=77); return np.clip((n - .18) * 3, 0, 1) * np.clip((-1150 - np.asarray(y)) / 250.0, 0, 1)

def crater_h(C, x, y):
    """shell holes: layout.crater_field's shape, without the small noise"""
    h = np.zeros(len(x))
    for cx, cy, r, dep in C:
        s = (np.abs(x - cx) < 1.9 * r) & (np.abs(y - cy) < 1.9 * r)
        if s.any(): rho = np.hypot(x[s] - cx, y[s] - cy) / r; dd = dep * r; h[s] += np.where(rho < 1, -dd * np.clip(1 - rho ** 2, 0, None) ** 1.3 + .12 * dd * rho ** 3, .12 * dd * np.exp(-(rho - 1) * 3) * np.clip((1.9 - rho) / .3, 0, 1))
    return h

def pick_craters(pools, props, RS, seed=1921):
    """new shell holes, kept off every existing pool (1.9 r + pool radius), every kept prop (1.25 r) and the new trenches' banks"""
    r = np.random.RandomState(seed); out = []; rej = dict(pool=0, prop=0, bank=0)
    def add(n, xr, yr, rr, dr):
        k = t = 0
        while k < n and t < 60 * n:
            t += 1; x, y, q, dep = r.uniform(*xr), r.uniform(*yr), r.uniform(*rr), r.uniform(*dr)
            if any(math.hypot(x - a, y - b) < 1.9 * q + c for a, b, c in pools): rej['pool'] += 1; continue
            if len(props) and (np.hypot(props[:, 0] - x, props[:, 1] - y) < 1.25 * q).any(): rej['prop'] += 1; continue
            if dist(RS[1 if x > 0 else -1], [abs(x)], [y])[0][0] < 1.35 * q + 60: rej['bank'] += 1; continue
            out.append((x, y, q, dep)); k += 1
    add(64, (-1480, 1480), (EDGE + 420, -1850), (120, 200), (.30, .42)); add(90, (-1480, 1480), (EDGE + 260, -1700), (70, 120), (.32, .48))
    for s in (-1, 1): add(24, sorted((s * 2380, s * 3250)), (EDGE + 260, -1900), (70, 150), (.25, .42))
    return np.array(out), rej

NML_MUD, NML_GRASS, NML_FADE = .30, .12, 220.0          # patch_smooth's own figures
def nml_live(x, y): return np.clip((LY.XF - LY.HW - 30 - np.abs(x)) / NML_FADE, 0, 1) * np.clip((LY.fy(3350) - np.abs(y)) / NML_FADE, 0, 1)
def nml_new(x, y):
    """patch_smooth.nml_weight without its southern end (it fades out at y -1210..-1430)"""
    return np.where(y < 0, np.clip((LY.XF - LY.HW - 30 - np.abs(x)) / NML_FADE, 0, 1), nml_live(x, y))
def paint_new(x, y, d):
    """(blend x: 0 mud .. 1 grass, grey tint) of the shelled ground: make_map.terrain_paint's battle rule with the southern limit taken out; banks as make_map's parapet sheets"""
    n1 = fbm(x / 900.0, y / 900.0, .3, 4, seed=21); n2 = fbm(x / 220.0, y / 220.0, 1.3, 3, seed=22); ax = np.abs(x)
    g = np.clip(np.maximum(ax - 2500, 0) / 1100 + .35 * n1 + .15 * n2, 0, 1); g = np.maximum(g, np.clip((ax - 3250) / 280.0, 0, 1)); t = np.clip(.86 + .12 * n1 + .06 * n2, .7, 1); t = np.where(g < .3, t * .94, t)
    n3 = fbm(x / 120.0, y / 120.0, 2.0, 3, seed=23); ew = np.clip((100 - d) / 60, 0, 1); ew = ew * ew * (3 - 2 * ew); g = g * (1 - ew) + np.clip(.15 + .35 * n3, 0, .6) * ew; t = t * (1 - ew) + np.clip(.9 + .1 * n3, .75, 1) * ew
    return g, t
