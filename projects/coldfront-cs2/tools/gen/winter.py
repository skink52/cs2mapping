"""winter.py: the snow of mg_coldfront that has thickness, and what belongs to it. Everything stands behind ground_look.SNOW; with 0 nothing here does anything.

  ground(C)    at the end of ground.build: drifts at the lee foot of walls, hedges and houses, ridges ploughed to the sides of the roads and tank ways, rims of ice on the water
  town(C)      at the end of town.build: roofs get a snow layer painted slope by slope, wall tops, sills, stacks, wagons and eaves get caps with thickness, lit houses icicles,
               the closed houses frost on their windows
  play(C)      falling snow, chimney smoke, birds, papers, wind
  bay(C, at)   one corner of 600 x 600 u with all of it, for the lab map.   python tools/gen/winter.py --bay OUT    writes it as a map of its own
The wind comes from the west: snow lies on the east side of things. No piece here has a body or is walked on as a surface (layer deco), none lies on a way, a door, a flag, a rack or a spawn.
Materials: winter_mats.py. The ground's own snow is paint: ground_look.py. Not compiled, not seen in CS2. AI-generated (Claude) for skink52."""
import math, os, re, sys
import numpy as np
import ctx as X
import shapes as S
import ground_mesh as M, ground_look as LK, ground_own as GO, winter_mats as WM

vmesh = X.vmesh; WHITE = (LK.TONE.get('field', 1.0) * GO.GREY,) * 3


def on(C): return bool(LK.SNOW and WM.DATA and C.look == 'full')


def wob(r, k=5, lo=60.0, hi=420.0):
    """a smooth random curve round 0, about +-1: f(length)"""
    q = [(2 * math.pi / r.uniform(lo, hi), r.uniform(0, 6.28), r.uniform(.4, 1)) for _ in range(k)]; n = sum(c for _, _, c in q) * .62
    return lambda s: sum(c * math.sin(a * s + b) for a, b, c in q) / n


# caps and sills: the ground's own blend painted all white, not the single snow material. In the lab map (28 Dec 2026) every surface of ONE layer showed long streaks in the sun, Valve's own snow
# too, while the blended ground beside it was clean
CAP = 'g_field'


class Bag:
    """patches of quads, written as one mesh a tile of 1,024 u and material, with paint (x, y, z) and tint"""
    def __init__(self, C, name, layer='deco', cell=1024, of=None):
        """of = another bag: the patches go into its meshes (written by it alone), only the count is this one's own"""
        self.C = C; self.name = name; self.layer = layer; self.G = of.G if of else {}; self.tris = 0; self.n = 0; self.flat = of.flat if of else {}; self.cell = of.cell if of else cell; self.of = of

    def grid(self, mat, P, up=(0, 0, 1), uv=None, paint=(0, 1, 0), tint=WHITE, smooth=70.0):
        """P [n][m] = points; faces look to the side of `up`. uv, paint and tint: one value, or a function of (i, j)"""
        if mat == 'w_snow': k1 = 192.0 / X.MATS[CAP][1]; u1 = uv; mat = CAP; smooth = 85.0; uv = None if u1 is None else lambda i, j: tuple(q * k1 for q in u1(i, j))
        n, m = len(P), len(P[0]); a = np.array(P, float); c = a.reshape(-1, 3).mean(0); d1 = a[-1].mean(0) - a[0].mean(0); d2 = a[:, -1].mean(0) - a[:, 0].mean(0); f = np.cross(d1, d2) @ np.array(up, float) < 0
        T = X.MATS[mat][1]; wet = mat in WM.GROUND; o = self.G.setdefault((mat, wet, *cell_(c[0], c[1], self.cell), smooth), ([], [], [], [], [])); k = len(o[0]); o[0].extend(tuple(q) for r in P for q in r); call = lambda q, i, j: q(i, j) if callable(q) else q
        if uv is None: uv = lambda i, j: (P[i][j][0] / T, -P[i][j][1] / T)
        for i in range(n - 1):
            for j in range(m - 1):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]; q = q[::-1] if f else q
                if len({tuple(np.round(a[e], 3)) for e in q}) < 4: q = [e for x, e in enumerate(q) if tuple(np.round(a[e], 3)) not in {tuple(np.round(a[g], 3)) for g in q[:x]}]
                if len(q) < 3 or np.linalg.norm(np.cross(a[q[1]] - a[q[0]], a[q[2]] - a[q[0]])) < .02: continue
                o[1].append([k + e[0] * m + e[1] for e in q]); o[2].append([call(uv, *e) for e in q]); self.tris += len(q) - 2
                for e in q: b = call(paint, *e); t = call(tint, *e); o[3].append((*b, 0.0)); o[4].append((*t, 1.0))
        self.n += 1

    def fan(self, mat, ring, uv=None, smooth=70.0):
        """one flat face"""
        if mat == 'w_snow': k1 = 192.0 / X.MATS[CAP][1]; mat = CAP; smooth = 85.0; uv = uv and [tuple(q * k1 for q in t) for t in uv]
        T = X.MATS[mat][1]; c = np.mean(ring, 0); o = self.G.setdefault((mat, mat in WM.GROUND, *cell_(c[0], c[1], self.cell), smooth), ([], [], [], [], [])); k = len(o[0]); o[0].extend(tuple(q) for q in ring); o[1].append(list(range(k, k + len(ring))))
        o[2].append([(q[0] / T, -q[1] / T) for q in ring] if uv is None else uv); o[3].extend([(0, 1, 0, 0)] * len(ring)); o[4].extend([(*WHITE, 1.0)] * len(ring)); self.tris += len(ring) - 2

    def faces(self, mat, V, F, UV, smooth=70.0):
        """one patch from corners and faces; a None in UV = laid flat from above"""
        if mat == 'w_snow': k1 = 192.0 / X.MATS[CAP][1]; mat = CAP; smooth = 85.0; UV = [t and [tuple(q * k1 for q in e) for e in t] for t in UV]
        T = X.MATS[mat][1]; c = np.mean(V, 0); o = self.G.setdefault((mat, mat in WM.GROUND, *cell_(c[0], c[1], self.cell), smooth), ([], [], [], [], [])); k = len(o[0]); o[0].extend(tuple(q) for q in V)
        for f, u in zip(F, UV): o[1].append([k + i for i in f]); o[2].append(u or [(V[i][0] / T, -V[i][1] / T) for i in f]); o[3].extend([(0, 1, 0, 0)] * len(f)); o[4].extend([(*WHITE, 1.0)] * len(f)); self.tris += len(f) - 2

    def write(self):
        if self.of: return 0
        for (mat, wet, i, j, sm), (v, f, uv, B, T) in sorted(self.G.items(), key=lambda q: str(q[0])):
            if f: v, f = weld(v, f); M.write(self.C, v, f, [mat] * len(f), uv, (B, T) if wet else None, 'winter/%s/%s_%d,%d' % (self.name, mat, i, j), layer=self.layer, smooth=sm); self.lay() if self.flat else None
        n = len(self.G); self.G = {}; self.flat = {}; return n

    def lay(self):
        """the rim of a drift is lit as the ground it runs out on: normals of the ground there, so no straight edge shows where the sheets meet"""
        e = X.vmaplib.new_children[-1]; md = e.get('meshData'); o = np.array(e.get('origin') or (0, 0, 0), float); S_ = lambda part, n: next((s for s in md.get(part).get('streams') if s.get('semanticName') == n), None)
        p = np.array(S_('vertexData', 'position').get('data'), float) + o; hit = {i: self.flat[k] for i, k in enumerate((round(float(x)), round(float(y))) for x, y, _ in p) if k in self.flat}; s = S_('faceVertexData', 'normal')
        if not hit or s is None: return
        d = [tuple(q) for q in s.get('data')]
        for h, (v, f) in enumerate(zip(md.get('edgeVertexIndices'), md.get('edgeFaceIndices'))):
            if f < 0 or v not in hit or h >= len(d) or d[h][2] < .3: continue
            q = np.array(d[h]) * .15 + .85 * np.array(hit[v]); d[h] = tuple(float(c) for c in q / np.linalg.norm(q))
        s.attr('data')[2] = d


def weld(v, f): v = [tuple(round(float(c), 3) for c in q) for q in v]; return v, f


# ---------------------------------------------------------------- the shapes
def drift(B, surf, line, w, h, r, mat='g_field', step=30.0, tint=WHITE, ends=70.0, rim=.30):
    """snow blown against the foot of something: line = its foot, seen from the drift with the wall on the left hand; w wide, h high at the wall. mat = what it lies on: towards the rim that ground
    shows through (share rim) and the last column goes under it, so there is no edge to see"""
    ln = [tuple(map(float, q[:2])) for q in line]; L = S.cum(ln)[-1]; st = S.stations(ln, 0, L, step)
    if L < 40 or len(st) < 3: return
    if L > 150: st = sorted([*st, (st[0] + st[1]) / 2, (st[-1] + st[-2]) / 2])
    pts = [S.at_s(ln, s) for s in st]; f, g, e2 = wob(r), wob(r, lo=90, hi=300), wob(r, 5, 34, 90); P = []; E = []
    A, D = S.offsets(pts, 1.0)                                    # D = right hand, one unit out
    for s, p, d in zip(st, pts, D):
        k = min(1, s / ends, (L - s) / ends); e = math.sin(max(.0, k) * math.pi / 2) * (1 + .32 * f(s)); wide = w * (.45 + .55 * k) * (1 + .20 * g(s) + .16 * e2(s)); u = (d[0] - p[0], d[1] - p[1]); row = []
        for t, y in ((-.02, 1.0), (.25, .82 + .07 * g(s * 2.3)), (.60, .27 + .07 * f(s * 1.7)), (.94, .03), (1.10, 0)): x, z = p[0] + u[0] * wide * t, p[1] + u[1] * wide * t; row.append((x, z, surf(x, z) + (h * e * y + .45 if y else -1.6)))
        P.append(row); E.append(e2(s + 50) * .12)
    seam(B, mat, P, lambda i, j: j >= 3 or i in (0, len(P) - 1), [(0, 1 if j < 2 else float(WM.paint_for(mat, max(.7, min(1, .94 + E[i])))), 0) for i in range(len(P)) for j in range(5)], 5, tint)


def seam(B, mat, P, rim, inner, m, tint=WHITE, smooth=70.0):
    """a sheet of snow laid on the ground's sheet: same material, same mapping, and where rim(i, j) says so the very paint and tint of the ground below. So it has no edge to see, whatever the ground looks like there"""
    q = [(i, j) for i in range(len(P)) for j in range(m) if rim(i, j)]; b, t = B.C.gl.snow.fit(mat, [P[i][j][:2] for i, j in q]); at = {k: n for n, k in enumerate(q)}
    for i, j in q:
        x, y = P[i][j][:2]; k = (round(float(x)), round(float(y)))
        if k not in B.flat: v = np.array((B.C.surf(x - 16, y) - B.C.surf(x + 16, y), B.C.surf(x, y - 16) - B.C.surf(x, y + 16), 32.0)); B.flat[k] = tuple(v / np.linalg.norm(v))
    g_ = np.array([[p[:2] for p in r_] for r_ in P], float); h_ = (g_[1:] + g_[:-1]) / 2; BODY.extend([g_.reshape(-1, 2), h_.reshape(-1, 2), ((g_[:, 1:] + g_[:, :-1]) / 2).reshape(-1, 2)])
    B.grid(mat, P, paint=lambda i, j: tuple(b[at[i, j]]) if (i, j) in at else inner[i * m + j], tint=lambda i, j: tuple(t[at[i, j]]) if (i, j) in at else tint(i, j) if callable(tint) else tint, smooth=smooth)


BODY = []                                                         # where snow with thickness lies: marks of wheels and boots end there


def ridge(B, surf, line, w, h, r, mat='g_dirt', step=30.0, soft=False):
    """snow pushed aside by ploughs and tracks: line = its middle, the road on the left hand. Lumps, gaps and dirt towards the road"""
    ln = [tuple(map(float, q[:2])) for q in line]; L = S.cum(ln)[-1]; st = S.stations(ln, 0, L, step)
    if L < 60 or len(st) < 3: return
    pts = [S.at_s(ln, s) for s in st]; A, D = S.offsets(pts, w / 2); f, g, d2 = wob(r, 5, 160, 620), wob(r, lo=70, hi=240), wob(r, 5, 80, 300); P, E = [], []
    for s, p, a, d in zip(st, pts, A, D):
        k = math.sin(max(0, min(1, s / 60, (L - s) / 60)) * math.pi / 2); o = .22 * g(s); e = h * k * max(.10, min(1.5, .78 + .55 * f(s) + r.uniform(-.24, .24))); wide = .62 + .38 * min(1, e / h); row = []
        for t, y in ((-.14, 0), (0, .05), (.26 + r.uniform(-.05, .05), .84 + r.uniform(-.2, .2)), (.56 + r.uniform(-.08, .08), .80 + r.uniform(-.25, .25)), (1.0, .05), (1.14, 0)): t = .5 + (t - .5) * wide + o; x, z = a[0] + (d[0] - a[0]) * t, a[1] + (d[1] - a[1]) * t; row.append((x, z, surf(x, z) + (e * y + .3 if y else -1.4)))
        if soft:                                                                              # shovelled heap in a street: long, low, no lumps
            e = h * k * max(.45, min(1.1, .82 + .22 * f(s))); wide = .74 + .26 * min(1, e / h); o *= .4; row = []
            for t, y in ((-.14, 0), (0, .06), (.30, .88), (.62, .92), (1.0, .06), (1.14, 0)): t = .5 + (t - .5) * wide + o; x, z = a[0] + (d[0] - a[0]) * t, a[1] + (d[1] - a[1]) * t; row.append((x, z, surf(x, z) + (e * y + .3 if y else -1.4)))
        P.append(row); E.append(d2(s) * .13)
    share = (0, 0, .84, .98, 0, 0); dirt = (.86, .88, .92, .97, 1, 1) if soft else (.6, .7, .80, .93, 1, 1); m = B.C.gl.snow.under(*P[len(P) // 2][2][:2])
    seam(B, m, P, lambda i, j: j in (0, 1, 4, 5) or i in (0, len(P) - 1), [(.3, float(WM.paint_for(m, max(.3, min(1, share[j] + E[i])))), .1 if j == 2 else 0) for i in range(len(P)) for j in range(6)], 6, lambda i, j: tuple(c * min(1, dirt[j] + .5 * E[i]) for c in WHITE))


def cap(B, a, b, half, h, r, lee=(1.0, 0.0), over=1.5, step=36.0, round_=True, near=False):
    """a pillow of snow on the top of a wall from a to b (points on its middle, 3D): round over both edges, thicker to the lee, uneven, here and there hanging down"""
    L = math.dist(a, b)
    if L < 10: return
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = (-u[1], u[0]); k = n[0] * lee[0] + n[1] * lee[1]; m = max(2, int(math.ceil(L / step))); f, g, g2 = wob(r), wob(r, lo=40, hi=160), wob(r, lo=36, hi=150); P = []; near = near and L > 30; S_ = [max(0, min(L, L * i / m + (r.uniform(-.25, .25) * step if 0 < i < m else 0))) for i in range(m + 1)]; S_ = [0, 4.0] + S_[1:-1] + [L - 4.0, L] if near else S_; m = len(S_) - 1
    for i, s in enumerate(S_):
        x, y, z = (a[c] + (b[c] - a[c]) * s / L for c in range(3)); e = h * max(.7, 1 + .24 * f(s)) * ((.42 if near else .55) if round_ and i in (0, m) else 1); q = .10 * k; row = []; end = -.8 if i == 0 else .8 if i == m else 0
        for sd, w in ((-1, g), (1, g2)):
            o = over * (1 + .3 * w(s)); d = .5 + .8 * max(0, w(s * 1.4 + 30)); t = [(half + .45 * o, -d), (half + o, .42 * e), (half + o - min(3.0, .45 * half), e * (.93 + sd * q))]; t = t[:1] + [(half + o, .30 * e), (half + .5 * o, .68 * e)] + t[2:] if near else t; row += [(sd * p, v) for p, v in (t if sd < 0 else t[::-1])]
            if sd < 0: row.append((half * .14 * k, e))
        P.append([(x + n[0] * t + u[0] * end, y + n[1] * t + u[1] * end, z + v) for t, v in row])
    w = [0] + list(np.cumsum([math.dist(p, q) for p, q in zip(P[m // 2], P[m // 2][1:])])); t0 = (a[0] * .37 + a[1] * .61) / 192
    B.grid('w_snow', P, uv=lambda i, j: (t0 + S_[i] / 192, w[j] / 192), smooth=85)
    for i in (0, m): q = P[i]; B.fan('w_snow', q if i == 0 else q[::-1], uv=[(t0 + v / 192, p[2] / 192) for v, p in zip(w if i == 0 else w[::-1], q if i == 0 else q[::-1])], smooth=85)


def bank(B, pts, half, h, r, over=1.6):
    """snow along the turf of a field bank: one long cap that follows the wall's corners. pts = (x, y, z of the stones' top); high enough to cover the turf, its front edge round and 4 to 6 u thick"""
    m = len(pts) - 1; A, D = S.offsets([p[:2] for p in pts], 1.0); s = S.cum([p[:2] for p in pts]); f, g, g2 = wob(r), wob(r, lo=40, hi=160), wob(r, lo=36, hi=150); P = []
    for i, (p, a) in enumerate(zip(pts, A)):
        n = (a[0] - p[0], a[1] - p[1]); k = .5 if i in (0, m) else 1; e = h * max(.8, 1 + .16 * f(s[i])) * (.5 if k < 1 else 1); row = []
        for sd, w in ((1, g), (-1, g2)): o = over * (1 + .35 * w(s[i])); q = [(half + .45 * o, -.6 - .8 * max(0, w(s[i] + 30))), (half + o, .30 * e), (half - 1.6, .60 * e), (half * .52, .98 * e)] if half > 14 else [(half + .45 * o, -.6 - .8 * max(0, w(s[i] + 30))), (half + o, .38 * e), (half - 2.6, .94 * e)]; row += [(sd * x, v) for x, v in (q if sd > 0 else q[::-1])]
        P.append([(p[0] + n[0] * x, p[1] + n[1] * x, p[2] + v) for x, v in row])
    v = along(P); B.grid('w_snow', P, uv=lambda i, j: (s[i] / 192, v[j]), smooth=85)


def pillow(B, poly, z, h, r, over=1.4, near=False):
    """snow on a flat top of any convex outline: hangs uneven over the edge, swells, a round shoulder, a soft middle. near = seen from close by: round corners and one ring more at the rim"""
    p = S.ccw(poly); b = S.bounds(p); side = min(b[2] - b[0], b[3] - b[1])
    if near and side > 13:
        k = min(4.5, side * .2); t = []
        for i, c in enumerate(p):
            u, w = np.subtract(p[i - 1], c), np.subtract(p[(i + 1) % len(p)], c); lu, lw = np.hypot(*u), np.hypot(*w)
            if min(lu, lw) < 3 * k or u @ w / (lu * lw) < -.75: t.append(tuple(c)); continue
            u, w = u / lu, w / lw; t += [tuple(np.add(c, u * k)), tuple(np.add(c, w * k))]
        p = t
    fine = 1e9 if side <= 24 else 58.0 if near else 40.0; q = []
    for i, c in enumerate(p):
        d = p[(i + 1) % len(p)]; m = max(1, min(4, int(round(math.dist(c, d) / fine)))); q += [(c[0] + (d[0] - c[0]) * j / m, c[1] + (d[1] - c[1]) * j / m) for j in range(m)]
    zz = z if callable(z) else lambda x, y: z; c = S.centre(p); n = len(q); T = 192.0; R = []; e = [h * r.uniform(.86, 1.16) for _ in q]; o = [over * r.uniform(.75, 1.3) for _ in q]; dr = [r.uniform(.5, 1.4) for _ in q]; N = []
    for i in range(len(q)):                                         # inwards, square to the edges: on a long top a pull to the middle would run along the edge and stretch the picture
        a, b = np.subtract(q[i], q[i - 1]), np.subtract(q[(i + 1) % len(q)], q[i]); a, b = np.array((-a[1], a[0])) / max(1e-6, math.hypot(*a)), np.array((-b[1], b[0])) / max(1e-6, math.hypot(*b)); N.append((a + b) / max(.4, 1 + a @ b))
    pull = lambda i, v: (q[i][0] + N[i][0] * v, q[i][1] + N[i][1] * v)
    if n < 3 or side < 5: return
    rings = 2 if side < 26 else 3
    prof = ((lambda i: (*pull(i, -.4 * o[i]), -dr[i]), lambda i: (*pull(i, -o[i]), .28 * e[i]), lambda i: (*pull(i, -.40 * o[i]), .70 * e[i]), lambda i: (*pull(i, min(4.5, .20 * side)), .97 * e[i])) if near and side > 13 else
        (lambda i: (*pull(i, -.4 * o[i]), -dr[i]), lambda i: (*pull(i, -o[i]), .40 * e[i]), lambda i: (*pull(i, min(2.6, .12 * side)), .86 * e[i]), lambda i: (*pull(i, min(13.0, .34 * side)), 1.02 * e[i]))[:rings + 1]); rings = len(prof) - 1; nb = min(rings, 3) if near and side > 13 else 2
    for f in prof: R.append([(lambda x, y, v: (x, y, zz(x, y) + v))(*f(i)) for i in range(n)])
    s = S.cum([*q, q[0]]); V = [v for k in R for v in k] + [(c[0], c[1], zz(*c) + h * 1.08)]; F = [[k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i] for k in range(rings) for i in range(n)] + [[rings * n + i, rings * n + (i + 1) % n, (rings + 1) * n] for i in range(n)]
    g = along(list(zip(*R[:nb + 1]))); B.faces('w_snow', V, F, [[(s[i] / T, g[k]), (s[i + 1] / T, g[k]), (s[i + 1] / T, g[k + 1]), (s[i] / T, g[k + 1])] for k in range(nb) for i in range(n)] + [None] * ((rings - nb + 1) * n), smooth=85)


def shell(B, V, F, h, r, over=1.6):
    """snow over a rounded heap (bale, clamp): the faces seen from above once more, h higher, with a rolled lip all round their rim"""
    ix, P, fs = {}, [], []
    for f in F:
        l = []
        for j in f:
            k = tuple(np.round(V[j], 1))
            if k not in ix: ix[k] = len(P); P.append(np.array(V[j], float))
            l.append(ix[k])
        l = [a for a, b in zip(l, l[1:] + l[:1]) if a != b]
        if len(l) > 2: fs.append(l)
    if not fs: return
    P = np.array(P); N = np.zeros_like(P); E = {}
    for l in fs:
        nn, ar = normal(P[l])
        for a, b in zip(l, l[1:] + l[:1]): N[a] += nn * ar; E[a, b] = 1
    N /= np.maximum(1e-9, np.linalg.norm(N, axis=1))[:, None]; rim = [e for e in E if (e[1], e[0]) not in E]; O = np.zeros_like(P)
    for a, b in rim: d = P[b] - P[a]; o = np.array((d[1], -d[0], 0)) / max(1e-6, math.hypot(d[0], d[1])); O[a] += o; O[b] += o
    O /= np.maximum(1e-9, np.linalg.norm(O, axis=1))[:, None]; e = np.array([h * r.uniform(.86, 1.14) for _ in P]); on_ = np.linalg.norm(O, axis=1) > .5; T = X.MATS[CAP][1] * 192.0 / X.MATS[CAP][1]
    top_ = P + N * e[:, None] * np.where(on_, .86, 1)[:, None] - O * 1.0; lip = P + O * over + N * (.40 * e)[:, None]; low = P + O * (over * .4) - np.array((0, 0, 1.2)); VV = [tuple(q) for q in np.vstack([top_, lip, low])]; m = len(P); FF = list(fs) + [[b, a, a + m, b + m] for a, b in rim] + [[b + m, a + m, a + 2 * m, b + 2 * m] for a, b in rim]; U = []
    for l in FF:
        q = np.array([VV[i] for i in l]); nn, _ = normal(q); u = np.array((-nn[1], nn[0], 0)) if nn[2] < .85 and math.hypot(nn[0], nn[1]) > .1 else np.array((1.0, 0, 0)); u /= np.linalg.norm(u); v = np.cross(nn, u); U.append([(float(p @ u) / T, -float(p @ v) / T) for p in q])
    B.faces('w_snow', VV, FF, U, smooth=85)


def along(P, T=192.0):
    """place across a patch for the picture: mean way from row to row, so that it lies as wide across as along"""
    q = np.array(P, float); return [0.0, *np.cumsum(np.linalg.norm(np.diff(q, axis=1), axis=2).mean(0)) / T]


def sill(B, a, b, n, dep, r, e=4.2, out=3.2, h=3.8):
    """a wedge of snow on a window ledge. a, b = lower corners of the pane (left and right seen from the street), n = out of the wall, dep = how deep the pane sits"""
    L = math.dist(a, b)
    if L < 12: return
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); m = 3; hh = [h * r.uniform(.55, 1.2) for _ in range(m + 1)]; P = []
    for i in range(m + 1):
        x = L * i / m; w = (-e if i == 0 else e if i == m else 0); k = hh[i] * (.6 if i in (0, m) else 1); at = lambda s, d, z: (a[0] + u[0] * s + n[0] * d, a[1] + u[1] * s + n[1] * d, a[2] + z)
        P.append([at(x, .3, 1.0 + 1.25 * k), at(x + w * .3, dep * .75, .9 + k), at(x + w, dep + out - .8, .5 + .92 * k), at(x + w, dep + out + 1.2, .30 * k), at(x + w, dep + out + .5, -1.3)])
    v = along(P); B.grid('w_snow', P, up=(n[0], n[1], 1.2), uv=lambda i, j: (a[0] / 192 + L * i / m / 192, a[1] / 192 + v[j]), smooth=80)


def eave(B, a, b, n, slope, r, h=4.0, step=30.0):
    """the edge of the snow on a roof: it lies over gutter and eave and hangs torn. a, b = the eave's ends (3D), n = away from the house, slope = rise of the roof for each unit inwards"""
    L = math.dist(a, b)
    if L < 24: return
    m = max(2, int(L / step)); f, g = wob(r, 6, 40, 200), wob(r, 4, 90, 300); P = []; u = [(b[c] - a[c]) / L for c in range(3)]
    for i in range(m + 1):
        s = L * i / m + (0 if i in (0, m) else r.uniform(-6, 6)); q = [a[c] + u[c] * s for c in range(3)]; k = max(.75, min(1.2, .97 + .22 * g(s))) * (.6 if i in (0, m) else 1); at = lambda d, z: (q[0] + n[0] * d, q[1] + n[1] * d, q[2] + z)
        P.append([at(-15, 15 * slope + .25), at(-4, 4 * slope + h * k), at(4.6 + 1.6 * k, h * .84 * k), at(7.4 + 1.6 * k + .5 * f(s), h * .10 * k), at(5.8 + 1.2 * k, -2.2 - k * (.5 + 1.0 * max(0, f(s))))])
    v = along(P); S0 = [math.dist(q[2], P[0][2]) / 192 for q in P]; B.grid('w_snow', P, up=(n[0], n[1], 1.0), uv=lambda i, j: (S0[i] + a[0] / 192, a[1] / 192 + v[j]), smooth=75)


def comb(B, a, b, r, most=11.0, gap=5.0):
    """icicles between two points: slim three-sided cones, long and short ones in turns, thinned out by chance"""
    L = math.dist(a, b); s = r.uniform(1, 5); f = wob(r, 4, 14, 60)
    while s < L - 1:
        t = s / L; x, y, z = (a[c] + (b[c] - a[c]) * t for c in range(3)); l = most * max(.18, min(1, .5 + .45 * f(s) + r.uniform(-.15, .15))); w = .35 + l * .055; s += gap * r.uniform(.45, 1.7)
        if r.random() < .16: continue
        c0 = r.uniform(0, 2); k = [(x + w * math.cos(c0 + 2.094 * i), y + w * math.sin(c0 + 2.094 * i), z + .4) for i in range(3)]; tip = (x + r.uniform(-.3, .3), y + r.uniform(-.3, .3), z - l)
        for i in range(3): B.fan('w_icicle', [k[(i + 1) % 3], k[i], tip], uv=[((i + 1) / 3, 0), (i / 3, 0), (i / 3 + .16, l / 16)], smooth=130)


# ---------------------------------------------------------------- the ground's own snow: how much, how dirty, how wet
class Cover:
    """share of snow for the corners of the ground sheet. 55 to 65 % on open grass, in patches; never the 4 to 16 % in which soldiers vanish; streets are slush and wet stone;
    ways, tank tracks, flags and spawn places are trodden; nothing under roofs and bridges, round fires and in fresh shell holes"""
    def __init__(self, L, near):
        from scipy import ndimage as ndi
        self.GROUND = WM.GROUND
        self.L = L; self.seen = []; self.have = {}; self.trees = {}; BODY.clear(); self.tree = None; C = L.C; d = C.d; R = C.R; X_, Y = L.X, L.Y; sh = X_.shape; solid = R.foot_block[::2, ::2][:sh[0], :sh[1]] & ~(R.water[::2, ::2][:sh[0], :sh[1]] > -1e8); lee, wind = np.full(sh, 1e3, 'f4'), np.full(sh, 1e3, 'f4')
        for k in range(8, 0, -1): a = np.zeros(sh, bool); a[:, k:] = solid[:, :-k]; lee[a] = k * L.c; a = np.zeros(sh, bool); a[:, :-k] = solid[:, k:]; wind[a] = k * L.c
        g = lambda a, s=.7: ndi.gaussian_filter(a.astype('f4'), s); self.lee, self.wind = g(1 - LK.ss(24, 100, lee)), g(1 - LK.ss(10, 40, wind)); roof = np.zeros(sh, bool); poly = lambda p: C.core.inside(X_, Y, np.array(p, float))
        for q in d['canopies']: roof |= poly(C.core.poly_of(q))
        for b in d['buildings']: roof |= poly(C.core.poly_of(b)) if b.get('state') != 'ruin' else False
        self.roof = np.clip(g(roof, .6), 0, 1); warm = np.zeros(sh, 'f4')
        for b in d['buildings']:
            if b.get('state') == 'ruin' and 'garden' not in b.get('note', ''): warm = np.maximum(warm, 1 - LK.ss(10, 120, ndi.distance_transform_edt(~poly(C.core.poly_of(b))) * L.c + 70 * L.wear))
        for h in d['terrain']['hills']:
            if h.get('note') == 'shell hole': warm = np.maximum(warm, 1 - LK.ss(h['r'] * .8, h['r'] * 1.35, np.hypot(X_ - h['at'][0], Y - h['at'][1]) + 36 * L.wear))
        self.warm_ = g(warm, .5); use = np.zeros(sh, 'f4'); pts = [(f['at'], f['r'] * .55) for f in d['flags']] + [(s['at'], 60) for f in d['flags'] for s in f['spawns']] + [(r['at'], 80) for r in d['racks']] + [(s, 60) for b in d['bases'].values() for s in b['spawns']] + [(p['at'], 190) for p in d['tank_parks'] + d['repair']]
        for a, r in pts: use = np.maximum(use, 1 - LK.ss(r * .55, r * 1.25, np.hypot(X_ - a[0], Y - a[1]) + r * .35 * L.n3))
        self.use = g(use, .5); aim = [(float(x), float(y)) for q in d['roads'] for x, y in [S.at_s([k[:2] for k in q['line']], s) for s in np.arange(0, S.cum([k[:2] for k in q['line']])[-1], 48.0)]] + [(float(x), float(y)) for q in d['foot_routes'] for x, y in [S.at_s([k[:2] for k in q['line']], s) for s in np.arange(0, S.cum([k[:2] for k in q['line']])[-1], 48.0)]]; way = []
        for b in d['buildings']:                                                       # trodden: from every door that opens to the next street or footway
            for q in b.get('doors') or []:
                w = min(aim, key=lambda p: math.dist(p, q[:2]))
                if math.dist(w, q[:2]) < 520: way.append([tuple(q[:2]), w])
        self.path = g(1 - LK.ss(13, 40, near(way, 200.0) + 12 * L.n3), .4) if way else np.zeros(sh, 'f4'); turn = np.zeros(sh, 'f4'); tp = [(p['at'], 210) for p in d['tank_parks'] + d['repair']]
        for t in d['tank_routes']:
            q = [k[:2] for k in t['line']]
            for u, v, w in zip(q, q[1:], q[2:]):
                c = abs((math.degrees(math.atan2(w[1] - v[1], w[0] - v[0]) - math.atan2(v[1] - u[1], v[0] - u[0])) + 180) % 360 - 180)
                if c > 38: tp.append((v, 90 + c))
        for a, r in tp: turn = np.maximum(turn, 1 - LK.ss(r * .4, r * 1.1, np.hypot(X_ - a[0], Y - a[1]) + r * .35 * L.n3))
        self.turn = g(turn, .5); k = .34 * L.n2 + .07 * L.n3 + .60 * L.n1; self.k = (k - k.mean()) / (k.std() + 1e-9); self.drop = L.low

    def keep(self, key, x, y, B, T):
        """ground_look says what paint and tint the corners of a class got at last"""
        self.have.setdefault(key, []).append((np.stack([x, y], 1), B[:, :3].copy(), T[:, :3].copy())); self.trees.pop(key, None)

    def fit(self, key, P):
        """paint and tint of the ground's sheet at places: from its three next corners of the same material"""
        from scipy.spatial import cKDTree
        if key not in self.trees: q = self.have[key]; self.trees[key] = (cKDTree(np.vstack([a for a, _, _ in q])), np.vstack([b for _, b, _ in q]), np.vstack([c for _, _, c in q]))
        t, B, T = self.trees[key]; d, i = t.query(np.array(P, float), k=3); w = 1 / (d + 1.0); w /= w.sum(1, keepdims=True); return (B[i] * w[..., None]).sum(1).round(3), (T[i] * w[..., None]).sum(1).round(3)

    def under(self, x, y):
        """the ground's blend with snow at a place: a drift is made of it, so that its rim can fade"""
        from scipy.spatial import cKDTree
        if self.tree is None: self.keys = [k for k, a, _ in self.seen for _ in range(len(a))]; self.tree = cKDTree(np.array([np.concatenate([a for _, a, _ in self.seen]), np.concatenate([b for _, _, b in self.seen])]).T)
        k = self.keys[self.tree.query((x, y))[1]]; return k if k in WM.GROUND else 'g_dirt'

    def street(self, x, y):
        """share of snow on something flat that lies in a street (deck of a level crossing): the wheel lines of the road run on over it"""
        if not hasattr(self, 'mid_'): self.mid_ = self.L.near([[k[:2] for k in q['line']] for q in self.L.C.d['roads']], 260.0)
        D = np.minimum(self.L.at(self.mid_, x, y), 400.0); return np.clip(.86 - .84 * np.exp(-((D - 74) / 30) ** 2) + .20 * self.L.at(self.k, x, y), 0, 1)

    def paint(self, c, x, y, g, tt, hh, w3, wet, tint):
        """-> paint y, wetness, tint of the corners of one class"""
        key = LK.CLS[c][0]; self.seen.append((key, np.array(x, float), np.array(y, float))); self.tree = None
        if key not in WM.GROUND: return w3, wet, tint
        at = lambda A: self.L.at(A, x, y); ss = LK.ss; k = at(self.k); n = g['n3']; strip = hh > 0; edge = np.where(strip, hh - tt, 999.0); lane = np.abs(tt - 74); e = np.zeros(len(x)); sl, wt = e, wet * .6; soft = c in ('field', 'crop', 'stubble', 'plough', 'dirt', 'mud', 'ditch', 'bare')
        if c in ('field', 'crop', 'stubble', 'plough'): s = .88 + .22 * k - .012 * np.clip(at(self.drop), -14, 14)
        elif c in ('dirt', 'mud', 'bare'): s = (.78 if c == 'dirt' else .60 if c == 'bare' else .46) + .20 * k; wt = np.maximum(wt, .30 * ss(.3, 0, s))
        elif c == 'ditch': s = .80 - .7 * ss(44, 64, edge) + .1 * k; wt = np.maximum(wt, .85 * ss(46, 66, edge))
        elif c == 'yard': s = .66 + .20 * k; sl = .36; wt = np.maximum(wt, .18)
        elif c == 'market': tr = 1 - ss(34, 100, g['foot'] + 34 * n); s = .86 + .14 * k - .52 * tr + .15 * (1 - ss(20, 90, g['solid'])); sl = .20 + .34 * tr; wt = np.maximum(wt * .5, .20 * tr)                # where nobody drives it stays lying; along the ways of the feet it is trodden
        elif c == 'base': s = .52 + .18 * k + .26 * (1 - ss(20, 90, g['solid'])); sl = .48; wt = np.maximum(wt, .22)
        elif c == 'ballast': s = .46 + .16 * k; sl = .25
        elif c in ('lane', 'gravel'): s = .92 - (.42 + .46 * at(self.turn)) * np.exp(-((tt - 56) / 25) ** 2) - .24 * np.exp(-(tt / 26) ** 2) + .10 * k; sl = .35 * (1 - ss(6, 60, edge)); wt = np.maximum(wt, .45 * np.exp(-((tt - 56) / 24) ** 2))
        else:                                                                          # sett, asphalt, slab: streets. Wheels keep two lines wet and bare, slush lies between and in the gutters
            wheel = np.exp(-((lane - 7 * g['wear']) / (31 + 9 * n)) ** 2); s = np.where(strip, .90 - .86 * wheel + .14 * np.exp(-(tt / 34) ** 2) + .20 * k, .76 + .16 * k + .16 * (1 - ss(10, 60, g['solid']))); sl = np.where(strip, .16 + .44 * wheel, .24); wt = np.maximum(wt * .6, np.where(strip, .06 + .36 * wheel, .10))              # a packed white crown, two dark lines, snow to the kerbs
        s = s + .42 * at(self.lee) * (1 - .6 * sl) - (.50 if soft else .16) * at(self.wind)
        if not soft: q = at(self.path); s = s * (1 - .60 * q); sl = np.maximum(sl, .58 * q); wt = np.maximum(wt, .24 * q)
        if soft:
            f, t = g['foot'], at(self.L.track); path = 1 - ss(12, 34, f + 10 * n); tr = np.maximum(np.exp(-(np.abs(t - 56) / 20) ** 2), .35 * (1 - ss(30, 60, t))) * (.16 + .84 * at(self.turn)); s = s * (1 - .92 * path) * (1 - tr) + .14 * np.exp(-((f - 52) / 18) ** 2); wt = np.maximum(wt, np.maximum(.42 * tr, .25 * path)); sl = np.maximum(sl, .5 * path)
            s = np.where(at(self.L.steep) > .55, s * .5, s); wt = np.maximum(wt, .20 * ss(.15, .30, s) * (1 - ss(.94, 1.0, s)))                                 # the ground's hollows are wet where it shows: the dark rim of a bare spot
        u = at(self.use); s = s * (1 - (.62 if soft else .34) * u); sl = np.maximum(sl, (.8 if soft else .5) * u); q = at(self.warm_); s = s * (1 - q); wt = np.maximum(wt, .30 * q); r = at(self.roof); s = s * (1 - ss(.45, .9, r)); wt = wt * (1 - r); s = np.clip(s, 0, 1); s = np.where(s < .20, 0, s) if soft else np.where(s < .05, 0, s)
        v = np.clip(s, 0, 1)[:, None]; tint = tint * (1 - (np.array((-.04, .15, .12))[None] * (1 - v)) * (c in ('field', 'crop', 'meadow'))); clean = tint * (1 - .8 * v) + np.array(WHITE)[None] * .8 * v; self.share = s; return WM.paint_for(key, s), wt, clean * (1 - sl[:, None] * (1 - np.array((.60, .59, .565)))) * (1 - .25 * q[:, None])


# ---------------------------------------------------------------- snow with thickness on the ground
class Keep:
    """where nothing may lie: ways, doors, spawns, racks, flags, water, roofed places, the edge of the map"""
    def __init__(self, C):
        import breaks, yard
        self.gone = lambda p: breaks.near(C.d, p, 12)                                         # where a wall can be broken no drift leans on it
        self.C = C; self.flags = [(f['at'], f['r'] * .8) for f in C.d['flags']]; self.c = C.gl.snow; self.L = C.gl; self.bd = C.d['boundary']; self.stops = [q for q, _ in yard.STOPS]

    def ok(self, x, y, pad=20.0, foot=46.0, track=0.0, road=None):
        C, L = self.C, self.L; at = lambda A: float(L.at(A, x, y))
        if not S.inside(x, y, self.bd) or C.R.water[int((y - C.R.y0) / 8), int((x - C.R.x0) / 8)] > C.surf(x, y) - 6 or at(L.foot) < foot or at(L.track) < track or (road is not None and at(L.road) < road): return False
        if any(math.dist((x, y), q) < 80 for q in self.stops) or self.gone((x, y)): return False                     # swept floors of the bus shelters
        if at(self.c.roof) > .2 or at(self.c.warm_) > .35 or any(math.dist((x, y), a) < q for a, q in self.flags): return False
        p = S.rect((x, y), (2 * pad, 2 * pad)); b = S.bounds(p); return not any(S.touch(p, C.keep[k][0]) for k in C._near(C._khash, b) if not C.keep[k][1].startswith(('tank lane', 'walk')) or track > 0 or C.keep[k][1] == 'walk')


def runs(line, good, step=40.0, least=80.0):
    """the parts of a line that lie on good places"""
    ln = [tuple(map(float, q[:2])) for q in line]; L = S.cum(ln)[-1]; st = S.stations(ln, 0, L, step); out, now = [], []
    for s in st:
        p = S.at_s(ln, s)
        if now and math.dist(p, now[-1]) < 2: continue
        if good(*p): now.append(p)
        else: out.append(now); now = []
    return [q for q in out + [now] if len(q) > 1 and S.cum(q)[-1] >= least]


def steps(C, K, free):
    """boot prints: short pieces along the foot routes and across the open snow beside them, never one long ribbon"""
    r = C.rng('winter/steps'); L = C.gl; ok = lambda x, y: free(x, y) and S.inside(x, y, C.d['boundary']) and float(L.at(L.track, x, y)) > 90 and float(L.at(L.snow.roof, x, y)) < .2
    skip = ('sett', 'asphalt', 'slab', 'line', 'ballast')
    for q in C.d['foot_routes']:
        ln = [tuple(map(float, k[:2])) for k in q['line']]; T = S.cum(ln)[-1]; s = r.uniform(0, 80)
        while s < T - 200:
            n = r.uniform(180, 520); e = r.uniform(-26, 26); p = [S.at_s(ln, s + t) for t in np.arange(0, min(n, T - s), 64)]
            if len(p) > 2: K.strip('w_steps', S.offsets(p, e)[0], 16, 96, (0, 1) if r.random() < .5 else (1, 0), skip, step=96, keep=ok)
            if r.random() < .4: a = S.at_s(ln, s + n / 2); y = r.uniform(0, 6.283); K.strip('w_steps', [a, (a[0] + math.cos(y) * 380, a[1] + math.sin(y) * 380)], 16, 96, (0, 1), skip, step=96, keep=lambda x, y: ok(x, y) and float(L.at(L.solid, x, y)) > 24 and float(L.at(L.road, x, y)) > 10)
            s += n * r.uniform(.8, 1.7)


def waves(C, K, r, B, n, most=170):
    """low tails of blown snow on open ground, lying with the west wind: without them a white field is flat at eye height. 4 to 9 u high, so they stop nobody and hide nobody"""
    b = S.bounds(C.d['boundary']); L = C.gl; done = []
    for _ in range(9000):
        if n['wave'] >= most: return
        x, y = r.uniform(b[0], b[2]), r.uniform(b[1], b[3])
        if any(math.dist((x, y), q) < 330 for q in done) or not K.ok(x, y, 60, 90, 150, 60) or min(float(L.at(L.rim, x, y)), float(L.at(L.solid, x, y))) < 60 or float(L.at(L.steep, x, y)) > .25 or float(L.at(L.snow.k, x, y)) < -.1 or L.snow.under(x, y) not in ('g_field', 'g_dirt', 'g_plough', 'g_mud'): continue
        a = math.radians(r.gauss(0, 16)); u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)); l, w, h = r.uniform(130, 260), r.uniform(60, 120), r.uniform(4.5, 9); bend = r.uniform(-22, 22); P = []
        for i in range(8):
            t = i / 7; s = math.sin(math.pi * min(1, t * 1.25) ** .8) if t < .8 else 0; s = max(s, 0) ** .7; m = bend * math.sin(math.pi * t); row = []
            for j, e in enumerate((-1.12, -.96, -.52, .05, .52, .96, 1.12)):
                q = (max(.10, s) * w / 2 * e) + m + (r.uniform(-5, 5) if j in (1, 5) else 0); X_, Y_ = x + u[0] * (t - .5) * l + v[0] * q, y + u[1] * (t - .5) * l + v[1] * q; row.append((X_, Y_, C.surf(X_, Y_) + ((-1.6 if j in (0, 6) or i in (0, 7) else .45 if j in (1, 5) else .45 + h * s * (.62, 1.0, .56)[j - 2] * r.uniform(.88, 1.08)))))
            P.append(row)
        key = L.snow.under(x, y); seam(B, key, P, lambda i, j: j in (0, 1, 5, 6) or i in (0, 1, 6, 7), [(0, 1, 0)] * 56, 7); done.append((x, y)); n['wave'] += 1


def deck(C, v, f, m, uv, mat='g_sett'):
    """top of a stone bridge as the street before and behind it: faces cut across so that two dark wheel lines lie in packed snow -> v, f, m, uv and (paint, tint) by corner; None without snow"""
    if not on(C) or not getattr(C, 'gl', None) or not C.gl.snow: return None
    T = np.array(LK.CLS['sett'][1], float); G = LK.N.fbm; v = [tuple(map(float, q)) for q in v]; F, M_, U, B_, T_ = [], [], [], [], []; new = {}
    for q, k, t in zip(f, m, uv):
        a = np.array([v[i] for i in q]); up = k == mat and len(q) == 4 and normal(a)[0][2] > .6; w = math.dist(a[0], a[1]) if up else 0.0; cuts = [(0.0, .92), (1.0, .92)]
        if w > 260: cuts = [((d + w / 2) / w, s) for d, s in ((-w / 2, .96), (-128, .86), (-100, .55), (-74, .06), (-48, .55), (-20, .96), (20, .96), (48, .55), (74, .06), (100, .55), (128, .86), (w / 2, .96))]
        if not up: F.append(list(q)); M_.append(k); U.append(t); B_ += [(.3 if k == mat else 0.0, 0, 0, 0)] * len(q); T_ += [(*T, 1.0) if k == mat else (1.0,) * 4] * len(q); continue
        row = []; t = np.array(t, float)
        for e, s in cuts:
            for i, j in ((0, 1), (3, 2)):
                p = a[i] + (a[j] - a[i]) * e; o = tuple(np.round(p, 2)); g = float(G(*np.array([[p[0] / 150], [p[1] / 150], [.37]]), 3, seed=5)[0]); s_ = min(1.0, max(0.0, s + .22 * g)); wt = .42 * (1 - s) if w > 260 else .05
                row.append((new.setdefault(o, len(v)) if 0 < e < 1 else q[i] if e == 0 else q[j], tuple(t[i] + (t[j] - t[i]) * e), (.3, float(WM.paint_for(mat, s_)), wt, 0), (*(T * (1 - .8 * s_) + np.array(WHITE) * .8 * s_), 1.0)))
                if 0 < e < 1 and new[o] == len(v): v.append(tuple(map(float, p)))
        for i in range(0, len(row) - 2, 2):
            c = [row[i], row[i + 2], row[i + 3], row[i + 1]]; F.append([x[0] for x in c]); M_.append(k); U.append([x[1] for x in c]); B_ += [x[2] for x in c]; T_ += [x[3] for x in c]
    return v, F, M_, U, (B_, T_)


def streets(C, K, r, B, D, n):
    """town: long low heaps along the edges of the streets and round the corners of the houses; clear of wheels, tank tracks, doors, stairs, ways and flags. Seen only, never touched"""
    d = C.d; L = C.gl; wheel = L.near([q['line'] for q in d['roads']] + [q['line'] for q in d['tank_routes']], 200.0); at = lambda A, x, y: float(L.at(A, x, y)); n['heap'] = n['corner'] = 0; t0 = B.tris + D.tris
    shut = [q[:2] for b in d['buildings'] for q in b.get('doors') or []] + [q for o in d['outer_stairs'] for q in STAIR(o)]; far_ = [78.0] * sum(len(b.get('doors') or []) for b in d['buildings']); far_ += [210.0] * (len(shut) - len(far_)); free = lambda x, y: math.hypot(x, y) < 1900 and all(math.dist((x, y), q) > e for q, e in zip(shut, far_))
    for q in d['roads']:
        if q['surface'] not in ('asphalt', 'slab', 'cobble'): continue
        for e in (-1, 1):
            ln = [tuple(k[:2]) for k in q['line']]; ln = ln if e < 0 else ln[::-1]; gap = wob(r, 4, 260, 900)
            for t in runs(S.offsets(ln, q['w'] / 2 - 26)[1], lambda x, y: free(x, y) and K.ok(x, y, 14, 58) and at(wheel, x, y) > 126 and at(L.solid, x, y) < 260 and at(L.solid, x, y) > 14 and gap(x + .8 * y) > -.62, 40, 96):
                ridge(D, C.surf, t, r.uniform(30, 40), r.uniform(6.5, 9.5), r, step=56, soft=True); n['heap'] += 1
    for b in d['buildings']:
        if b.get('state') == 'ruin': continue
        p = S.ccw(C.core.poly_of(b))
        for u, c, w in zip(p[-1:] + p[:-1], p, p[1:] + p[:1]):
            a, z = np.subtract(u, c), np.subtract(w, c); la, lz = np.hypot(*a), np.hypot(*z)
            if min(la, lz) < 110 or a @ z / (la * lz) > .5 or (a[0] * z[1] - a[1] * z[0]) > 0 or r.random() > .62: continue
            a, z = a / la, z / lz; l1, l2 = r.uniform(46, 84), r.uniform(46, 84); t = [tuple(c + a * l1), tuple(c), tuple(c + z * l2)]; o = -(a + z); o /= max(1e-6, np.hypot(*o))
            if any(not free(*(np.array(q) + o * 20)) or not K.ok(*(np.array(q) + o * 24), 16, 56) or at(wheel, *(np.array(q) + o * 40)) < 126 for q in t): continue
            m = c + o * 40; drift(B, C.surf, t, r.uniform(36, 46), r.uniform(7.5, 10.5), r, C.gl.snow.under(*m), step=30, ends=48); n['corner'] += 1
    C.note('winter: %d heaps along the streets, %d at house corners, %d triangles' % (n['heap'], n['corner'], B.tris + D.tris - t0))


def STAIR(o):
    """places of an outside stair: whatever pairs of numbers its entry has"""
    return [tuple(v[:2]) for v in o.values() if isinstance(v, list) and len(v) >= 2 and all(isinstance(k, (int, float)) for k in v[:2])] + [tuple(k[:2]) for v in o.values() if isinstance(v, list) and v and isinstance(v[0], list) for k in v if len(k) >= 2]


def ground(C):
    """drifts, ploughed ridges, rims of ice"""
    if not on(C) or not getattr(C, 'gl', None) or not C.gl.snow: return
    r = C.rng('winter/ground'); K = Keep(C); d = C.d; B = Bag(C, 'drift'); n = dict(drift=0, wave=0, ridge=0, ice=0)
    def lee(a, b, half, h, w, chance=1.0, ends=70.0, step=44.0):
        """drift on the right hand of a -> b (its foot lies half beside the line), when that side looks away from the wind"""
        L = math.dist(a, b); nx = (b[1] - a[1]) / L; ny = -(b[0] - a[0]) / L; k = nx + .15 * abs(ny)
        if k < .10 or r.random() > chance: return
        k = min(1.0, .45 + .7 * k); o = lambda p: (p[0] + nx * half, p[1] + ny * half); f = lambda x, y: K.ok(x + nx * w * .4, y + ny * w * .4, 18, road=None if town(x, y) else 4)
        for q in runs([o(a), o(b)], f): m = S.at_s(q, S.cum(q)[-1] / 2); drift(B, C.surf, q, w * k * r.uniform(.8, 1.2), h * k * r.uniform(.8, 1.2), r, C.gl.snow.under(m[0] + nx * w * .8, m[1] + ny * w * .8), ends=min(ends, S.cum(q)[-1] / 3), step=step); n['drift'] += 1
    town = lambda x, y: math.hypot(x, y) < 1200
    for w in d['walls']:
        ln = [q[:2] for q in w['line']]
        for a, b in zip(ln, ln[1:]):
            m = mid(a, b); s = .7 if town(*m) else 1.0
            for p, q in ((a, b), (b, a)): lee(p, q, w['t'] / 2, min(13, 5 + w['h'] * .055) * s, 58 * s)
    for b in d['buildings']:
        if b.get('state') == 'ruin': continue
        p = S.ccw(C.core.poly_of(b)); s = .55 if town(*S.centre(p)) else 1.0
        for a, q in zip(p, p[1:] + p[:1]):
            if math.dist(a, q) > 90: lee(a, q, 1.0, 12 * s, 62 * s, .9)
    for o in d['cover'] + d['railcars']:
        if o.get('kind') in ('column',) or min(o['size']) < 20 or o['h'] < 20: continue
        p = S.ccw(S.rect(o['at'], o['size'], o.get('yaw', 0)))
        for a, q in zip(p, p[1:] + p[:1]):
            if math.dist(a, q) > 60: lee(a, q, 0.0, 9, 44, .85, 26, 26)
    waves(C, K, r, B, n); D = Bag(C, 'ridge', of=B); streets(C, K, r, B, D, n)
    for q in d['roads']:                                                                      # what the ploughs and the tanks pushed aside
        for e in (-1, 1):
            ln = [k[:2] for k in q['line']]; ln = ln if e < 0 else ln[::-1]; off = S.offsets(ln, q['w'] / 2 + 13)[1]; gap = wob(r, 4, 200, 700)
            for t in runs(off, lambda x, y: K.ok(x, y, 14, 52, 0, 6) and float(C.gl.at(C.gl.solid, x, y)) > 22 and gap(x + .7 * y) > -.62, 36, 110): ridge(D, C.surf, t, r.uniform(28, 38), r.uniform(6.5, 10), r); n['ridge'] += 1
    for t in d['tank_routes']:                                                                # ways over open ground
        if t.get('loop'): continue
        ln = [k[:2] for k in t['line']]
        for e in (-1, 1):
            q = ln if e < 0 else ln[::-1]; gap = wob(r, 4, 200, 600)
            for t2 in runs(S.offsets(q, 116)[1], lambda x, y: K.ok(x, y, 12, 48, 96, 20) and float(C.gl.at(C.gl.solid, x, y)) > 22 and gap(x - .6 * y) > -.4, 36, 110): ridge(D, C.surf, t2, 30, r.uniform(5, 8), r); n['ridge'] += 1
    I = Bag(C, 'ice', of=B)
    for w in d['water']:                                                                      # thin ice where the water stands: a torn rim along the banks
        ln = [q[:2] for q in w['line']]; half = w.get('surface_w', w['w']) / 2
        for e in (-1, 1):
            q = ln if e < 0 else ln[::-1]; gap = wob(r, 4, 260, 900); f = wob(r, 6, 40, 200)
            for t in runs(q, lambda x, y: S.inside(x, y, d['boundary']) and gap(x + y) > -.25, 30, 120):
                A, Rr = S.offsets(t, 1.0); P = []; s = S.cum(t)
                for i, (p, o) in enumerate(zip(t, Rr)):
                    u = (o[0] - p[0], o[1] - p[1]); z = w['z']; k = half
                    while k > 30 and C.surf(p[0] + u[0] * k, p[1] + u[1] * k) > z + 1: k -= 6                     # the bank itself: where the ground comes out of the water
                    wide = 5 + 15 * min(1, i / 2, (len(t) - 1 - i) / 2) * max(.15, .7 + .6 * f(s[i])); P.append([(p[0] + u[0] * v, p[1] + u[1] * v, z + .35) for v in (k + 16, k - wide * .5, k - wide * r.uniform(.8, 1.2))])
                if len(P) > 2: I.grid('w_ice', P); n['ice'] += 1
    FROZEN = 0                                                                                # none since 29 Dec: seen in CS2 they are smooth grey glass plates with a hard rim, on snow and on earth
    L_ = C.gl; b_ = S.bounds(d['boundary']); done = []; P_ = Bag(C, 'puddle', of=B)                 # frozen puddles where water stands: grey ice, a white rim that runs out into the ground's own paint
    for _ in range(26000):
        if len(done) >= FROZEN: break
        x, y = r.uniform(b_[0], b_[2]), r.uniform(b_[1], b_[3])
        if float(L_.at(L_.puddle, x, y)) < .72 or any(math.dist((x, y), q) < 260 for q in done) or not S.inside(x, y, d['boundary']) or float(L_.at(L_.steep, x, y)) > .06 or float(L_.at(L_.solid, x, y)) < 60 or float(L_.at(L_.track, x, y)) < 100 or float(L_.at(L_.snow.roof, x, y)) > .1 or C.R.water[int((y - C.R.y0) / 8), int((x - C.R.x0) / 8)] > C.surf(x, y) - 6: continue
        key = L_.snow.under(x, y)
        if key in WM.WET: continue                                                          # none on paving: on setts a flat patch looks like a sheet of paper
        ro = r.uniform(17, 38); f = wob(r, 4, 1.6, 6.5); a0 = r.uniform(0, 3.14); n_ = 22; R_ = [ro * (1 + .22 * f(6.283 * i / n_) * (1 - i / n_) + .22 * f(6.283 * (i / n_ - 1)) * (i / n_)) for i in range(n_)]
        at_ = lambda i, k, e: (x + math.cos(a0) * k * R_[i % n_] * math.cos(6.283 * i / n_) - math.sin(a0) * k * .62 * R_[i % n_] * math.sin(6.283 * i / n_), y + math.sin(a0) * k * R_[i % n_] * math.cos(6.283 * i / n_) + math.cos(a0) * k * .62 * R_[i % n_] * math.sin(6.283 * i / n_), e)
        z_ = [C.surf(*at_(i, k, 0)[:2]) for i in range(n_) for k in (.5, 1)]
        if max(z_) - min(z_) > 3.0: continue
        z0 = max(z_) + .35; P_.fan('w_ice', [at_(i, 1.0, z0) for i in range(n_)]); Q = [[(lambda q: (q[0], q[1], z0 + .25 if k == .94 else z0 + .3 if k == 1.12 else C.surf(q[0], q[1]) - 1.2))(at_(i, k, 0)) for k in (.94, 1.12, 1.5)] for i in range(n_ + 1)]
        seam(P_, key, Q, lambda i, j: j == 2, [(0, float(WM.paint_for(key, s_)), 0) for i in range(n_ + 1) for s_ in (.92, .97, 1)], 3); done.append((x, y)); n['ice'] += 1
    n['puddle'] = len(done); C.note('winter: %d frozen puddles, %d triangles' % (len(done), P_.tris))
    K_ = getattr(C.gl.snow, 'marks', None)                                                    # wheel marks and boot prints, held back until it is known where snow with thickness lies
    if K_:
        from scipy.spatial import cKDTree
        t_ = cKDTree(np.vstack(BODY)) if BODY else None; K_.write((lambda p: t_.query(p)[0] < 36) if t_ else None)
    B.write(); C.note('winter: %d drifts and %d waves in the open %d triangles, %d ploughed ridges %d, %d rims of ice %d' % (n['drift'], n['wave'], B.tris, n['ridge'], D.tris, n['ice'], I.tris))


def mid(a, b): return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2


# ---------------------------------------------------------------- the town: roofs, tops, windows
REC = {}


def record():
    """keeps what every mesh was made of (vmesh.polymesh_open), so that town() can take faces out and write them again with snow"""
    if getattr(vmesh.polymesh_open, 'winter', 0): REC.clear(); return
    old = vmesh.polymesh_open
    def f(v, faces, mats, *a, **k):
        el = old(v, faces, mats, *a, **k)
        if WM.DATA and not a and k.get('paint') is None: REC[id(el)] = (el, v, faces, mats, k)
        return el
    f.winter = 1; vmesh.polymesh_open = f; REC.clear()


def part(k, i): return {a: ([b[j] for j in i] if a in ('uvs', 'tex_axes', 'scale', 'shift') and isinstance(b, (list, tuple)) and len(b) else b) for a, b in k.items()}
def normal(a): n = np.cross(a - a[0], np.roll(a, -1, 0) - a[0]).sum(0); l = np.linalg.norm(n); return (n / l if l > 1e-9 else n), l / 2


# ---------------------------------------------------------------- for the other builders: pieces that are models, or are placed after the town, say themselves where snow may lie
def top(C, poly, z, h=None):
    """a level top that is seen from above: poly = its convex outline [(x, y), ..] in the map, z = its height, h = thickness of the snow (none = by its size, 2 to 5.5 u)"""
    if on(C): C.__dict__.setdefault('winter', []).append(('top', [tuple(map(float, q[:2])) for q in poly], float(z), h))


def edge(C, a, b, out, slope=0.0, h=4.0):
    """a lip of snow that hangs torn over an edge: a, b = its ends (x, y, z), out = (x, y) away from the house, slope = rise of the roof for each unit inwards"""
    if on(C): C.__dict__.setdefault('winter', []).append(('edge', tuple(map(float, a)), tuple(map(float, b)), tuple(out), slope, h))


def foot(C, a, b, out, w=44.0, h=9.0):
    """a bank blown against the foot of something: a, b = the ends of the foot (x, y), out = (x, y) to the open side, w wide, h high at the wall. Left out by itself on ways, at doors, flags and spawns"""
    if on(C): C.__dict__.setdefault('winter', []).append(('foot', tuple(map(float, a[:2])), tuple(map(float, b[:2])), tuple(out), w, h))


def flush(C, name, of=None):
    """writes what was registered since the last time (end of town(), end of play())"""
    L = C.__dict__.pop('winter', []); r = C.rng('winter/' + name); B = Bag(C, name, cell=512, of=of)
    if not L: return
    K = Keep(C) if getattr(C, 'gl', None) and C.gl.snow else None
    for q in L:
        if q[0] == 'top':
            b = S.bounds(q[1]); pillow(B, q[1], q[2], q[3] or min(6.5, 4.0 + .06 * min(b[2] - b[0], b[3] - b[1])), r, near=True)
        elif q[0] == 'edge':
            _, a, b, o, slope, h = q; k = math.hypot(*o); o = (o[0] / k, o[1] / k)
            if (b[0] - a[0]) * -o[1] + (b[1] - a[1]) * o[0] < 0: a, b = b, a
            eave(B, a, b, o, slope, r, h)
        elif K:
            _, a, b, o, w, h = q
            if (b[1] - a[1]) * o[0] - (b[0] - a[0]) * o[1] < 0: a, b = b, a
            for t in runs([a, b], lambda x, y: K.ok(x + o[0] * w * .4, y + o[1] * w * .4, 14), 28, 40): m = S.at_s(t, S.cum(t)[-1] / 2); drift(B, C.surf, t, w, h, r, C.gl.snow.under(m[0] + o[0] * w * .8, m[1] + o[1] * w * .8), ends=min(50, S.cum(t)[-1] / 3), step=24)
    B.write(); C.note('winter: %d registered places (%s), %d triangles' % (len(L), name, B.tris))


def town(C):
    """the finished town once more: roof faces, tops of walls and stacks, window panes and eaves get their snow"""
    if not on(C) or not REC: return
    import noise as N, town_own
    r = C.rng('winter/town'); D = WM.DATA; back = {D_[0]: k for k, D_ in ((k, X.MATS[k]) for k in [*WM.TOPS, 'heap'] if k in X.MATS)}; nodes = {id(e): k.split('/', 1)[1] for k, e in X.vmaplib.keys_used.items()}; n = dict(roof=0, top=0, small=0, pane=0, eave=0, comb=0, sill=0, cap=0); B = Bag(C, 'cap', cell=512); SI = Bag(C, 'sill', of=B); E = Bag(C, 'eave', of=B); chim = {}; global POOL; POOL = {}
    TT = {k: np.maximum.accumulate(np.array(v)) + np.arange(41) * 1e-6 for k, v in D['table'].items()}; inv = lambda key, s: np.interp(np.clip(s, 0, 1), TT[key], np.linspace(0, 1, 41))
    def nz(P, L=210.0): P = np.asarray(P, float).reshape(-1, 3) / L; return N.fbm(P[:, 0], P[:, 1], P[:, 2] + .4, 3, seed=9)                     # many places at once
    homes = [(b, S.ccw(C.core.poly_of(b))) for b in C.d['buildings']]; lids = [p for b, p in homes if b.get('state') != 'ruin'] + [S.ccw(C.core.poly_of(o)) for o in C.d['canopies']]; tops_ = [float(C.R.bz[i]) + b['h'] for i, (b, p) in enumerate(homes) if b.get('state') != 'ruin'] + [C.ground(*S.centre(S.ccw(C.core.poly_of(o)))) + o['clear'] for o in C.d['canopies']]; seen = {}
    boxes = [S.bounds(p) for p in lids]
    def covered(x, y, z):
        k = (int(x // 24), int(y // 24), int(z // 32))
        if k not in seen: seen[k] = z < C.surf(x, y) - 20 or any(b[0] <= x <= b[2] and b[1] <= y <= b[3] and z < t - 4 and S.inside(x, y, p) for p, t, b in zip(lids, tops_, boxes))
        return seen[k]
    lit = {k.split('/')[1] for e in list(X.vmaplib.new_children) for k in [nodes.get(id(e), '')] if k.startswith('town/') and e.type == 'CMapMesh' and any('_glow' in m for m in e.get('meshData').get('materials') or [])}
    ways = [d_ for b in C.d['buildings'] for d_ in b.get('doors') or []]
    for e in list(X.vmaplib.new_children):
        if e.type != 'CMapMesh' or id(e.get('meshData')) not in REC: continue
        el, v, faces, mats, kw = REC[id(e.get('meshData'))]; key = nodes.get(id(e), 'x'); mk = [('roof' if '/cf_house_b_tile_' in m else 'pane' if '/cf_house_b_glass_' in m else 'top' if m in back else '') for m in mats]
        if not any(mk) or key.startswith(('vault', 'cellar', 'winter', 'vista')): continue
        V = np.asarray(v, float); chain = []; out = set(); new = {}; house = key.split('/')[1] if key.startswith('town/') else ''; layer = 'detail' if e.get('visexclude') else 'world'; layer = 'deco' if e.get('physicsType') == 'none' else layer; straw = []; rf = []; allv = None
        for i, kind in enumerate(mk):
            if not kind: continue
            a = V[list(faces[i])]; nn, area = normal(a); c = a.mean(0)
            if kind == 'roof':
                if nn[2] < .12 or house == '': continue
                uv = np.array(kw['uvs'][i]); y = (uv[:, 1] % 1.0) * 4096 if uv[:, 1].min() >= 0 else (uv[:, 1] + 1) * 4096; ym = y.mean(); s = 'tile' if ym < 1020 else 'slate' if ym < 1430 else None
                if s is None: continue
                y0, h, pad, px = WM.HOUSE[s]; out.add(i); rf.append((i, s, nn, np.stack([uv[:, 0], (y - y0 - pad) / (h - 2 * pad)], 1), mats[i].split('_')[-1][:-5]))
            elif kind == 'pane': pane(C, D, r, e, v, faces, mats, kw, i, nn, house, lit, out, new, SI, V, n, ways)
            else:
                if nn[2] < .35: continue
                k = back[mats[i]]
                if '/crossing' in key:                                                       # driven over: painted like the road before and behind it, nothing with thickness
                    if nn[2] > .8 and 'w_m_' + k in X.MATS: out.add(i); new.setdefault(('w_m_' + k, False), []).append((i, nn, None))
                    continue
                if k == 'g_plank': continue                                                  # walkways stay swept
                if k == 'plinth' and key.startswith('town/') and c[2] < C.surf(c[0], c[1]) + 34: continue                              # the wall stands on it: a cap would stick out at its end
                if covered(c[0], c[1], c[2] + (44 if k in ('r_felt', 'roof_flat') and area > 900 and house else 0)) or c[2] < C.surf(c[0], c[1]) + 12: continue
                if k == 'straw' and nn[2] > .45: straw.append(i); continue
                if k == 'heap':
                    if nn[2] > .42 and key.startswith('cover/'): straw.append(i)          # spoil and dung lie under the same snow as all else
                    continue
                b = S.bounds(a[:, :2]); L = max(math.dist(a[j][:2], a[j - 1][:2]) for j in range(len(a))); w = area / max(L, 1); roofy = k in ('tile', 'r_red', 'r_brown', 'r_slate', 'r_scale', 'r_eternit', 'r_felt', 'roof_flat', 'r_tin', 'corrugated')
                if k == 'g_kerb' and len(a) == 4 and nn[2] > .94 and w > 7 and w < 60 and L / w > 1.2 and c[2] - C.surf(c[0], c[1]) < 170 and S.inside(c[0], c[1], C.d['boundary']):               # stones laid one after the other: joined below
                    q = [(a[j] + a[(j + 1) % 4]) / 2 for j in range(4)]; j = 0 if math.dist(q[0], q[2]) > math.dist(q[1], q[3]) else 1; chain.append((q[j], q[j + 2], w)); continue
                if nn[2] > .985 and area > 220 and w > 7 and w < 90 and not roofy and len(a) < 9 and k not in ('timber', 'debris') and c[2] - C.surf(c[0], c[1]) < (170 if area > 520 else 80) and S.inside(c[0], c[1], C.d['boundary']) and B.tris < 42000:                 # what lies higher or is small is only painted white
                    if len(a) == 4 and L > 110 and L / w > 2.2:
                        q = [mid(a[j], a[(j + 1) % 4]) for j in range(4)]; j = 0 if math.dist(q[0], q[2]) > math.dist(q[1], q[3]) else 1; p0, p1 = q[j], q[j + 2]; cap(B, (*p0, c[2]), (*p1, c[2]), w / 2, min(7.5, 5.2 + w * .10), r, over=1.5, step=88, near=c[2] - C.surf(c[0], c[1]) < 105)
                    else: pillow(B, [tuple(q[:2]) for q in a], c[2], min(7.5, 5.0 + w * .07) if w > 9 else 3.6, r, 1.5, near=c[2] - C.surf(c[0], c[1]) < 105); by = n.setdefault('by', {}); by[k] = by.get(k, 0) + 1
                    n['cap'] += 1
                elif area > 3 and 'w_m_' + k in X.MATS: out.add(i); new.setdefault(('w_m_' + k, area > 9000), []).append((i, nn, None))
                if len(a) == 4 and area < 2600 and nn[2] > .98 and house and k.startswith('brick'): pass
        while chain:
            p0, p1, w = chain.pop(); pts = [p0, p1]; go = True
            while go:
                go = False
                for i, (a, b, w2) in enumerate(chain):
                    if abs(w2 - w) > 3: continue
                    for u, x in ((a, b), (b, a)):
                        if np.linalg.norm(u - pts[-1]) < 3: pts.append(x); go = True
                        elif np.linalg.norm(u - pts[0]) < 3: pts.insert(0, x); go = True
                        if go: break
                    if go: chain.pop(i); break
            q = [pts[0]]                                                                       # a point every 56 u is enough unless the line bends
            for i in range(1, len(pts) - 1):
                u, x = pts[i] - q[-1], pts[i + 1] - pts[i]
                if np.linalg.norm(u) > 56 or u @ x < .992 * np.linalg.norm(u) * np.linalg.norm(x): q.append(pts[i])
            q.append(pts[-1]); l = sum(np.linalg.norm(x - u) for u, x in zip(q, q[1:]))
            if l > 40: bank(B, [tuple(map(float, x)) for x in q], w / 2, min(7.0, 4.6 + w * .10), r, 1.5); n['cap'] += 1; n['chain'] = n.get('chain', 0) + 1
        if straw: shell(B, V, [list(faces[i]) for i in straw], 5.6, r); n['cap'] += 1
        if rf: roof(C, D, r, V, faces, kw, rf, key, layer, inv, nz, house, lit, E, n, town_own)
        if house: stack(V, [f for f, m in zip(faces, mats) if 'cf_m_sill' in m], chim, house)
        if not out: continue
        for (m, big), L in list(new.items()):                                          # a few square units of snow are not worth a mesh of their own: such faces stay as they are
            if m[:4] == 'w_m_' and sum(normal(V[list(faces[i])])[1] for i, _, _ in L) < (700 if m != 'w_m_iron' else 2500): out -= {i for i, _, _ in L}; new.pop((m, big))
        if not out: continue
        for (m, big), L in new.items():
            if m == 'pane': mesh(C, V, [faces[i] for i, _, _ in L], [q for _, _, (q, u) in L], [u for _, _, (q, u) in L], 'winter/pane/' + key.split('town/')[-1], layer); n['pane'] += len(L); continue
            idx = [i for i, _, _ in L]; path, units = X.MATS[m][0], X.MATS[m][1]; vs = [tuple(map(float, q)) for q in V]; fs = [list(faces[i]) for i in idx]; el2 = vmesh.polymesh_open(vs, fs, [mats[i] for i in idx], **part(kw, idx)); uv = texcoords(el2, len(fs)); vv, ff, uu, mm = town_own.split(vs, fs, uv, [m] * len(fs), 128.0) if big else (vs, fs, uv, [m] * len(fs))
            used = np.unique([j for f in ff for j in f]); to = {int(j): k for k, j in enumerate(used)}; vv = [vv[j] for j in used]; ff = [[to[j] for j in f] for f in ff]; pt = np.zeros((len(vv), 4)); q = means(vv, ff)
            s = C.gl.snow.street(np.array(vv)[:, 0], np.array(vv)[:, 1]) if '/crossing' in key else (.50 + .34 * q[:, 2] + .20 * q[:, 0]) * np.clip((q[:, 2] - .28) / .4, 0, 1) + .42 * nz(vv); pt[:, 0] = inv('top_' + m[4:], s * (.3 if m == 'w_m_debris' else 1))
            mesh(C, vv, ff, [path] * len(ff), uu, 'winter/top/%s/%s' % (key, m[4:]), layer if big else 'deco' if layer == 'deco' else 'detail', paint=pt, smooth=None if kw.get('smooth') is None else 60.0); n['top' if big else 'small'] += len(ff)
        rest = [i for i in range(len(faces)) if i not in out]
        if rest: e.attr('meshData')[2] = vmesh.polymesh_open(v, [faces[i] for i in rest], [mats[i] for i in rest], **part(kw, rest))
        else: X.vmaplib.new_children.remove(e); X.vmaplib.keys_used.pop('%s/%s' % (X.GROUP, key), None)
    for a, b, w, h in getattr(C, 'snow_bars', ()): cap(B, a, b, w, h, r, over=.5, step=96); n['bars'] = n.get('bars', 0) + 1          # arm of the crane
    for p, z, h in getattr(C, 'snow_pads', ()): pillow(B, p, z, h, r, 1.0)
    import walls_extra; from scipy.spatial import cKDTree
    turf = [np.asarray(q[1], float)[sorted({j for f_, m in zip(q[2], q[3]) if m == X.MATS['meadow'][0] for j in f_})] for q in REC.values() if X.MATS['meadow'][0] in q[3]]; turf = np.vstack(turf) if turf else np.zeros((1, 3)); near = cKDTree(turf[:, :2]); n['bank'] = 0; G_ = Bag(C, 'bank', of=B)
    for w in C.d['walls']:
        if w['t'] < 40 or 'bank' not in w.get('note', '') or w['id'] in walls_extra.LOOK: continue                 # those became stacks of wood or straw with their own snow
        ln = [tuple(map(float, q[:2])) for q in w['line']]; run = []
        for q in [S.at_s(ln, s_) for s_ in S.stations(ln, 4, S.cum(ln)[-1] - 4, 44.0)] + [None]:                    # only where the turf really lies: walls have gaps
            i = near.query_ball_point(q, w['t'] * .62) if q is not None else []
            i = [k for k in i if abs(turf[k, 2] - C.surf(*q) - w['h']) < 14]                                                # not the turf of a lower wall that ends here
            if len(i) > 2: run.append((*q, float(turf[i, 2].min()) - 1.0)); continue                                       # front edge 6 to 7 u
            if len(run) > 1: bank(G_, run, w['t'] / 2, 11.0, r); n['bank'] += 1
            run = []
    lean = []                                                                       # walls whose coping falls to both sides (a face a little out of level): one cap over both slopes
    for q in REC.values():
        k_ = [i for i, m in enumerate(q[3]) if m in back and back[m] in ('sill', 'concrete', 'ashlar', 'stone', 'g_kerb', 'plinth', 'rubble', 'g_mason', 'slab', 'slabs')]
        if not k_: continue
        v_ = np.asarray(q[1], float)
        for i in k_:
            a = v_[list(q[2][i])]; nn, area = normal(a)
            if .82 < nn[2] <= .985 and area > 300: lean.append(a)
    if lean:
        P_ = np.vstack([np.vstack([a + (np.roll(a, -1, 0) - a) * f_ for f_ in np.linspace(0, .95, 12)]) for a in lean]); near = cKDTree(P_[:, :2])
        for w in C.d['walls']:
            if w['t'] > 40: continue
            ln = [tuple(map(float, q[:2])) for q in w['line']]; run = []; top_ = 0.0
            T_ = S.spans(S.cum(ln)[-1], [(S.arc(ln, g)[0], g[2]) for g in w.get('gaps', ())])                              # from gap to gap, or a cap would end in the air beside its wall
            for q in [x for u_, v_ in T_ if v_ - u_ > 12 for x in [S.at_s(ln, s_) for s_ in S.stations(ln, u_ + 2, v_ - 2, 60.0)] + [None]]:
                i = near.query_ball_point(q, w['t'] / 2 + 8) if q is not None else []; i = [k for k in i if abs(P_[k, 2] - C.surf(*q) - w['h']) < 34]; i = [k for k in i if P_[k, 2] > P_[i, 2].max() - 14]; z = P_[i, 2] if len(i) else np.zeros(1)
                if len(i) > 2 and abs(z.max() - C.surf(*q) - w['h']) < 34 and not covered(*q, z.max()): run.append((*q, float(z.min()))); top_ = max(top_, float(z.max() - z.min())); continue
                if len(run) > 1: bank(G_, run, w['t'] / 2 + 2.0, 5.5 + min(6.0, top_), r, 1.4); n['cope'] = n.get('cope', 0) + 1
                run = []; top_ = 0.0
    C.note('winter: snow on %d field banks and %d copings, %d triangles' % (n['bank'], n.get('cope', 0), G_.tris)); REC.clear(); smoke(C, chim, lit); flush(C, 'more', B); C.note('winter: snow of the town in %d meshes and %d painted ones' % (B.write(), pool(C)))
    C.note('winter: roof faces %(roof)d, painted tops %(top)d and %(small)d small ones, frosted panes %(pane)d, eaves %(eave)d, rows of icicles %(comb)d, sills %(sill)d, caps %(cap)d' % n + '; caps %d, sills %d, eaves %d triangles; caps on %s' % (B.tris, SI.tris, E.tris, n.get('by')))


def means(V, F):
    """mean normal of the faces round each corner"""
    V = np.asarray(V, float); o = np.zeros((len(V), 3)); n = np.zeros(len(V))
    for f in F: q, _ = normal(V[f]); np.add.at(o, f, q); np.add.at(n, f, 1)
    return o / np.maximum(n, 1)[:, None]


def texcoords(el, nf):
    """texture places of each face's corners, in the order of its corners"""
    uv = next(s.get('data') for s in el.get('faceVertexData').get('streams') if s.get('semanticName') == 'texcoord'); nx = el.get('edgeNextIndices'); out = []
    for e0 in el.get('faceEdgeIndices'):
        q, e = [e0], nx[e0]
        while e != e0: q.append(e); e = nx[e]
        q = q[-1:] + q[:-1]; out.append([tuple(uv[i][:2]) for i in q])
    return out


def pane(C, D, r, e, v, faces, mats, kw, i, nn, house, lit, out, new, B, V, n, ways):
    """frost on a closed window, by the side it looks to and who lives there, and snow on its ledge"""
    uv = np.array(kw['uvs'][i]); x, y = uv[:, 0] * 4096, uv[:, 1] * 4096; cell = next((c for c, q in D['panes'].items() if q['x'] - 1 <= x.min() and x.max() <= q['x'] + q['w'] + 1 and y.min() >= WM.CY - 1 and y.max() <= WM.CY + WM.CH + 1), None)
    if not cell: return
    m = mats[i].split('_glass_')[1][:-5]; home = house in lit; u = r.random(); cold = nn[1] > .5 or not home
    k = (0 if u < .5 else 1) if cold and not home else (0 if u < .25 else 1 if u < .6 else 2 if u < .8 else 3) if cold else (1 if u < .15 else 2 if u < .62 else 3)
    if not home and u > .86: k = 3 if u > .95 else 2
    if '_glow' in m or cell == 'winlit': k = 2 if u < .6 else 3
    q = D['panes'][cell]; tx, ty = q['to'][k]; U = [((a - q['x'] + tx) / 4096, (b - WM.CY + ty) / 2048) for a, b in zip(x, y)]; out.add(i); new.setdefault(('pane', 0), []).append((i, nn, (D['paneset'][m], U)))
    a = V[list(faces[i])]; lo = a[:, 2].min(); low = sorted((tuple(p) for p in a if p[2] < lo + 1), key=lambda p: p[0] * -nn[1] + p[1] * nn[0])
    if len(low) != 2: return
    g = lo - C.surf(low[0][0], low[0][1]); dep = next((w for w in (7.0, 4.0, 1.6, 1.2) if np.abs(V - (np.array(low[0]) + nn * w)).max(1).min() < .12), 4.0)
    if g < 18 or B.tris > 9000 or r.random() > (.95 if g < 170 else .5): return
    sill(B, low[0], low[1], (float(nn[0]), float(nn[1])), dep, r, 4.4 if dep > 5 else .8, 3.0, 4.2 if nn[0] > -.3 else 3.0); n['sill'] += 1


def roof(C, D, r, V, faces, kw, rf, key, layer, inv, nz, house, lit, B, n, town_own):
    """slopes of one house: lee side white, windward side half bare, steep ones too; over their lower edges the snow hangs"""
    ids = [q[0] for q in rf]; edges = {}
    for i in ids:
        f = list(faces[i])
        for a, b in zip(f, f[1:] + f[:1]): k = lambda j: tuple(np.round(V[j], 1)); edges.setdefault(frozenset((k(a), k(b))), []).append((a, b, i))
    warm = .92 if house in lit else 1.0; import light; a_ = math.radians(light.sun_angles(C)[1]); sun = (-math.cos(a_), -math.sin(a_))                 # towards the sun: the light flies along its yaw
    def share(P, q): q = np.asarray(q, float).reshape(-1, 3); st = q[:, 2]; f = np.clip((q[:, 0] * sun[0] + q[:, 1] * sun[1]) / .6, -1, 1); away = np.clip(-f, 0, 1); return np.maximum(0, (np.where(st > .5, .84, .68) - .12 * np.clip(f, 0, 1) + .26 * away + np.where(st > .97, .15, 0)) * warm + (.55 - .30 * away) * nz(P, 260) + (.25 - .13 * away) * nz(P, 70))
    for k, L in edges.items():
        if len(L) != 1 or layer == 'deco': continue
        a, b, i = L[0]; q = next(t[2] for t in rf if t[0] == i); p0, p1 = V[a], V[b]; l = math.dist(p0, p1); zs = V[list(faces[i])][:, 2]
        if l < 40 or abs(p0[2] - p1[2]) > .02 * l or p0[2] > zs.min() + 1 or q[2] > .985 or q[2] < .3: continue
        h = math.hypot(q[0], q[1]); o = (q[0] / h, q[1] / h); m = (p0 + p1) / 2; s = float(share(m, q)[0])
        if s > .30 and B.tris < 15000: eave(B, tuple(p0), tuple(p1), o, h / q[2], r, 4.2 + 2.4 * min(1, s)); n['eave'] += 1
        if (house in lit or r.random() < .22) and n['comb'] < 60:
            w = min(l - 10, r.uniform(60, 150)); t0 = r.uniform(5, l - w - 4) if l > w + 10 else 5; at = lambda t: tuple(p0[c] + (p1[c] - p0[c]) * t / l + (o[c] * 7.0 if c < 2 else -5.4) for c in range(3)); comb(B, at(t0), at(t0 + w), r, r.uniform(8, 15), 7.0); n['comb'] += 1
    for (s, tint) in sorted({(q[1], q[4]) for q in rf}):
        L = [q for q in rf if (q[1], q[4]) == (s, tint)]; vs = [tuple(map(float, q)) for q in V]; vv, ff, uu, mm = town_own.split(vs, [list(faces[q[0]]) for q in L], [[tuple(t) for t in q[3]] for q in L], [s] * len(L), 120.0); used = sorted({j for f in ff for j in f}); to = {j: k for k, j in enumerate(used)}; vv = [vv[j] for j in used]; ff = [[to[j] for j in f] for f in ff]; pt = np.zeros((len(vv), 4)); pt[:, 0] = inv('roof_' + s, share(vv, means(vv, ff))); mesh(C, vv, ff, [D['roof']['%s_%s' % (s, tint)]] * len(ff), uu, 'winter/roof/%s/%s_%s' % (key, s, tint), layer, paint=pt); n['roof'] += len(ff)


def stack(V, faces, chim, house):
    """the head of a chimney: the plate under the pots (town_parts.Roof.chimney: 34 x 34 or 34 x 48, the pots stand 11 u over it), the highest one of the house"""
    for f in faces:
        a = V[list(f)]; n, area = normal(a); b = np.ptp(a, 0)
        if n[2] > .9 and 1000 < area < 1750 and max(b[:2]) < 62 and a[0][2] > chim.get(house, (0, 0, -1e9))[2]: chim[house] = tuple(float(q) for q in a.mean(0))


def smoke(C, chim, lit):
    """from twelve houses, the lit ones first, 420 u or more apart, none with a flag in its lee: smoke there would hide the gunship"""
    k = 0; B = []; ruin = {i.lower() for q in C.d['war']['quarters'] for i in q['ruins']} | {'s2b', 'e2'}; import town_own; T = {q[0]: q[1] for q in town_own.state(C)['models']}
    for e in list(X.vmaplib.new_children):                                         # the kit's houses carry their chimney in the trim model: its highest point is the pot
        if e.type != 'CMapEntity': continue
        m = re.search(r'/(cf_house_\w+?)_trim\.vmdl', e.get('entity_properties').get('model') or ''); h = m and next((q for q in lit if 'cf_house_' + q.lower() == m[1]), m[1])
        if not h or h in chim or m[1] not in T: continue
        v = np.asarray(T[m[1]]['trim'][0].triangles()[0], float).reshape(-1, 3); v = v[v[:, 2] > v[:, 2].max() - 3]; a = math.radians(e.get('angles')[1]); q = v.mean(0); o = e.get('origin')
        if max(np.ptp(v[:, :2], 0)) < 60: chim[h] = (o[0] + q[0] * math.cos(a) - q[1] * math.sin(a), o[1] + q[0] * math.sin(a) + q[1] * math.cos(a), o[2] + q[2] - 11)
    for h in sorted(lit, key=lambda h: (h not in ('E1', 'N1', 'A_house', 'E_guard', 'base_w1', 'base_e1', 'M1', 'base_e2'), h)) + sorted(set(chim) - set(lit)):
        if h not in chim or k == 12 or h.lower().replace('cf_house_', '') in ruin: continue
        x, y, z = chim[h]
        if any(-250 < f['at'][0] - x < 900 and abs(f['at'][1] - y) < 330 for f in C.d['flags']) or any(math.dist((x, y), q) < 420 for q in B): continue
        B.append((x, y)); k += 1; C.ent('info_particle_system', (x, y, z + 12), name='cf_smoke_%d' % k, effect_name=SMOKE, start_active='1')
    C.note('winter: %d chimneys smoke; lit houses %s, chimney found on %d' % (k, ' '.join(sorted(lit)), len(chim)))


def play(C):
    """what moves: falling snow, two flights of dark birds, papers, wind"""
    if not on(C): return
    flush(C, 'late')
    C.ent('info_particle_system', (0, 0, 900), name='cf_snowfall', effect_name='particles/coldfront/cf_snowfall.vpcf', start_active='1')
    f = {q['id']: q['at'] for q in C.d['flags']}; at = lambda p, h: (p[0], p[1], C.surf(*p) + h)
    for i, (p, h, yaw) in enumerate((((f['A'][0] - 260, f['A'][1] + 300), 620, 20), ((f['D'][0] + 280, f['D'][1] - 260), 700, 200))):       # form: cs_italy's four groups
        C.dyn('cf_crows_%d' % i, 'models/props_critters/seagull_group.vmdl', at(p, h), (0, yaw, 0), rendercolor='38 38 42', disableshadows='1', StartingAnim='idle', StartingAnimationLoopMode='ANIM_LOOP_MODE_LOOPING', IdleAnimationLoopMode='ANIM_LOOP_MODE_LOOPING')
    for i, (p, fx) in enumerate(((mid(f['E'], (f['E'][0] + 300, f['E'][1])), 'ambient_paper_debris_2'), ((180, -260), 'ambient_paper_debris_2'))): C.ent('info_particle_system', at(p, 40), name='cf_loose_%d' % i, effect_name='particles/environment/%s.vpcf' % fx, start_active='1')
    C.ent('env_wind', (0, 0, 1000), name='cf_wind', minwind='5', maxwind='10', mingust='10', maxgust='15', windradius='-1')                      # de_cbble's strength, from the west


# ---------------------------------------------------------------- the corner for the lab map
def bay(C, at=(0.0, 0.0, 0.0), key='snowbay'):
    """600 x 600 u: grass under snow, a tank way, a street of setts with slush, a wall with cap and drift, a front with frosted windows, sills, eave, icicles, a roof of two slopes, stack and wagon tops,
    falling snow and a smoking chimney. Needs no other part of the generator than C.mesh, C.ent and C._count"""
    import random
    if not WM.DATA: GO.IN or GO.use(None); LK.SNOW = 1; WM.use()
    x0, y0, z0 = at; r = random.Random('coldfront/winter/bay'); n1, n2 = np.random.default_rng(1), np.random.default_rng(2); f1, f2, f3 = wob(r, 4, 180, 420), wob(r, 4, 160, 380), wob(r, 5, 60, 160); surf = lambda x, y: z0 + 3.2 + max(-2.4, min(2.4, 2.2 * f1(x - x0) * f2(y - y0))); c = 30.0; N = 20; B = Bag(C, key)
    # surf stays over z0: the floor of the lab showed through the hollows as flat white shapes (first build)
    # ground: x 0..300 grass (snow rises from 0 at the south to all white in the north), 300..420 tank way, 420..600 setts, slush in the wheel lines
    def sheet(mat, i0, i1, share, blend, tint):
        P = [[(x0 + c * i, y0 + c * j, surf(x0 + c * i, y0 + c * j)) for j in range(N + 1)] for i in range(i0, i1 + 1)]
        def b(i, j): i += i0; s = share(c * i, c * j); x, w = blend(c * i, c * j); return (x, float(WM.paint_for(mat, s)), w)
        G.grid(mat, P, paint=b, tint=lambda i, j: tuple(v * tint(c * (i + i0), c * j) for v in WHITE))
    G = Bag(C, key + '_ground', 'world'); patch = lambda x, y: .5 + .5 * f3(x + 1.7 * y) * f3(y - .6 * x + 90)
    sheet('g_field', 0, 10, lambda x, y: (lambda s: 0 if s < .2 else s)(min(1, max(0, y / 420 + .45 * (patch(x, y) - .5)))), lambda x, y: (patch(y, x), 0), lambda x, y: 1)
    rut = lambda x: max(0, 1 - abs(x - 330) / 26, 1 - abs(x - 390) / 26); sheet('g_dirt', 10, 14, lambda x, y: max(0, .66 - .9 * rut(x)), lambda x, y: (1, .5 * rut(x)), lambda x, y: 1 - .35 * rut(x))
    line = lambda x: max(0, 1 - abs(x - 470) / 30, 1 - abs(x - 540) / 30); sheet('g_sett', 14, 20, lambda x, y: max(.0, .52 - .5 * line(x)) + .2 * (patch(x, y) - .5), lambda x, y: (.3, .30 + .2 * line(x)), lambda x, y: .58); G.write()
    # the front of a closed house: 220 u long, 150 high, roof of tiles (lee) and slate (windward) over it; faces south
    wx0, wx1, wy, H = x0 + 40, x0 + 280, y0 + 470, 150.0; zb = z0 - 12; ze = z0 + H; D = 120.0; rise = 78.0; pl, ox = 'plaster', 14.0
    C.mesh(S.prism([(wx0, wy), (wx1, wy), (wx1, wy + D), (wx0, wy + D)], zb, ze - 6, pl), 'world', key + '/house')
    K = WM.DATA; gl = K['paneset'].get('ffffff'), K['paneset'].get('ffffff_glow'); W, Hh = 40.0, 56.0; put = []
    for k, (cell, kind, lit) in enumerate((('win0', 0, 0), ('win3', 1, 0), ('winlit', 3, 1), ('win1', 2, 0))):
        a = wx0 + 22 + 54 * k; lo = z0 + 52; q = K['panes'][cell]; u0, v0 = q['to'][kind]; e = 1.5; U = [(u0 + e) / 4096, (u0 + q['w'] - e) / 4096]; V = [(v0 + 648 - e) / 2048, (v0 + e) / 2048]
        mesh(C, [(a, wy - .5, lo), (a + W, wy - .5, lo), (a + W, wy - .5, lo + Hh), (a, wy - .5, lo + Hh)], [[0, 1, 2, 3]], [gl[lit]], [[(U[0], V[0]), (U[1], V[0]), (U[1], V[1]), (U[0], V[1])]], key + '/pane%d' % k, 'detail')
        C.mesh(X.P.box((a - 5, wy - 4, lo - 3.2), (a + W + 5, wy - .4, lo), 'sill'), 'detail', key + '/sill%d' % k); sill(B, (a, wy - .5, lo - .6), (a + W, wy - .5, lo - .6), (0, -1), .4, r)
    T = K['roof']; rd = (wy - ox, wy + D / 2, wy + D + ox); sl = rise / (D / 2 + ox)
    for side, n_, mat in ((0, 'tile', T['tile_ffffff']), (1, 'slate', T['slate_ffffff'])):
        wide, high = (4096 / 6, 168.0) if n_ == 'tile' else (4096 / 7, 384 / 7); V, F, UV, PT = [], [], [], []; m = 8; rows = 4; Ls = math.hypot(D / 2 + ox, rise)
        for j in range(rows + 1):
            for i in range(m + 1): t = j / rows; y = rd[0] + (rd[1] - rd[0]) * t if side == 0 else rd[2] + (rd[1] - rd[2]) * t; V.append((wx0 - 8 + (wx1 - wx0 + 16) * i / m, y, ze - 2 + rise * t)); PT.append((float(np.interp(max(0, min(1, (.55 + .30 * i / m if side == 0 else .78) - .08 * t + .14 * f3(i * 40 + j * 77 + 900 * side))), np.maximum.accumulate(K['table']['roof_' + n_]), np.linspace(0, 1, 41))), 0, 0, 0))
        for j in range(rows):
            for i in range(m):
                a = j * (m + 1) + i; q = [a, a + 1, a + m + 2, a + m + 1]; q = q if side == 0 else q[::-1]; F.append(q); UV.append([(V[k][0] / wide, 1 - (k // (m + 1)) / rows * Ls / high) for k in q])
        mesh(C, V, F, [mat] * len(F), UV, key + '/roof%d' % side, 'world', paint=PT)
    C.mesh(([(wx0, wy, ze - 6), (wx0, wy + D, ze - 6), (wx0, wy + D / 2, ze + rise - 6)], [[0, 2, 1]], [pl]), 'detail', key + '/gable0', closed=False); C.mesh(([(wx1, wy, ze - 6), (wx1, wy + D, ze - 6), (wx1, wy + D / 2, ze + rise - 6)], [[0, 1, 2]], [pl]), 'detail', key + '/gable1', closed=False)
    eave(B, (wx0 - 8, rd[0], ze - 2), (wx1 + 8, rd[0], ze - 2), (0, -1), sl, r, 5.2); eave(B, (wx1 + 8, rd[2], ze - 2), (wx0 - 8, rd[2], ze - 2), (0, 1), sl, r, 5.4); C.mesh(X.P.box((wx0 - 8, rd[0] - 7, ze - 9), (wx1 + 8, rd[0], ze - 3), 'gutter'), 'detail', key + '/gutter'); comb(B, (wx0 + 100, rd[0] - 6.2, ze - 8.6), (wx1 - 10, rd[0] - 6.2, ze - 8.6), r)
    cx, cy = wx0 + 60, wy + D / 2 + 20; C.mesh(S.prism(S.rect((cx, cy), (26, 26)), ze + 30, ze + rise + 34, 'brick'), 'world', key + '/chimney')
    # a wall with cap and drift, a stack of boards and a box with tops, a ridge beside the tank way
    a, b = (x0 + 70, y0 + 330), (x0 + 270, y0 + 250); C.mesh(S.prism(S.ccw(S.strip(a, b, 18)), z0 - 14, z0 + 84, 'rubble'), 'world', key + '/wall'); cap(B, (*a, z0 + 84), (*b, z0 + 84), 9, 5.0, r); u = np.subtract(b, a) / math.dist(a, b); nn = np.array((u[1], -u[0])); drift(B, surf, [np.subtract(b, nn * -9)[:2], np.subtract(a, nn * -9)[:2]][::-1], 62, 11, r)
    for i, (p, s, yaw, h, mat) in enumerate((((x0 + 90, y0 + 210), (84, 36), 12, 38, 'planks'), ((x0 + 200, y0 + 160), (48, 48), 30, 46, 'canvas'))): q = S.rect(p, s, yaw); C.mesh(S.prism(q, z0 - 8, z0 + h, mat), 'world', key + '/stack%d' % i); pillow(B, q, z0 + h, 4.5, r); e = S.ccw(q); k = max(range(4), key=lambda k: e[k][0] + e[(k + 1) % 4][0]); drift(B, surf, [e[k], e[(k + 1) % 4]], 40, 8, r, ends=24, step=16)
    ridge(B, surf, [(x0 + 412, y0 + 590), (x0 + 412, y0 + 10)][::-1], 34, 9, r); ridge(B, surf, [(x0 + 296, y0 + 420), (x0 + 296, y0 + 10)], 34, 8, r)
    B.write(); C.ent('info_particle_system', (x0 + 300, y0 + 300, z0 + 128), name=key + '_snowfall', effect_name='particles/coldfront/cf_snowfall.vpcf', start_active='1'); C.ent('info_particle_system', (cx, cy, ze + rise + 38), name=key + '_smoke', effect_name=SMOKE, start_active='1')
    return B.tris


SMOKE = 'particles/maps/cs_italy/italy_smokestack.vpcf'


POOL = None


def cell_(x, y, c): c = c if math.hypot(x, y) < 1450 else 1024; return int(x // c) * c, int(y // c) * c              # small cells in the town, large ones outside


def pool(C):
    """the small meshes of town() joined: one for each material, layer and cell of 512 u, instead of one for each piece of each house"""
    global POOL
    L, POOL = POOL, None; n = 0
    for (m, layer, painted, smooth, i, j), (v, f, uv, p) in sorted((L or {}).items(), key=lambda q: str(q[0])): mesh(C, v, f, [m] * len(f), uv, 'winter/town/%s_%s%s_%d,%d' % (m.split('/')[-1][:-5], layer, '' if smooth is None else '%g' % smooth, i, j), layer, p if painted else None, smooth); n += 1
    return n


def mesh(C, v, f, mats, uvs, key, layer, paint=None, smooth=None):
    """faces with ready materials and texture places, paint by corner of the list v"""
    if POOL is not None:
        c = np.mean(np.asarray(v, float), 0)
        for m in sorted(set(mats)):
            o = POOL.setdefault((m, layer, paint is not None, smooth, *cell_(c[0], c[1], 512)), ([], [], [], [])); ix = [i for i, q in enumerate(mats) if q == m]; to = {}
            for i in ix:
                for a in f[i]:
                    if a not in to: to[a] = len(o[0]); o[0].append(tuple(map(float, v[a]))); o[3].append(tuple(paint[a]) if paint is not None else 0)
                o[1].append([to[a] for a in f[i]]); o[2].append(uvs[i])
        return
    p = None if paint is None else np.array([q if len(q) == 4 else (*q, 0) for q in paint], float); el = vmesh.polymesh_open([tuple(round(float(c), 4) for c in q) for q in v], f, mats, uvs=uvs, paint=p, tint=None if paint is None else np.ones((len(v), 4)), smooth=smooth)
    C._count('mesh/' + layer); C._count('faces/' + layer, len(f)); return vmesh.mesh_node(el, X.GROUP, key=C.key(key), **X.LAYERS[layer])


def main(argv):
    """the lab corner as a map of its own (template map + bay), to look at it or to take it over by copy and paste"""
    out = argv[argv.index('--bay') + 1]; C = X.Ctx(out=out, look='full', own=True); LK.SNOW = 1; GO.use(C); WM.use(C); n = bay(C); C.quick = 1; p = C.finish('%s/cf_snowbay.vmap' % C.out); print(p, n, 'triangles of snow;', C.bad or 'nothing refused')


if __name__ == '__main__': main(sys.argv[1:])
