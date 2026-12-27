"""town_parts.py: the small set of building parts town.py is made of: wall slabs with recesses, windows, doors, shutters, timber frames, roofs, dormers, chimneys.

Side = one wall of a house, seen from outside, with its own coordinates: s along it, d out of it (0 = the wall face), z up.
Kit = everything of one building, collected by layer and written as one mesh a layer (few meshes, few draw calls). Shapes are (verts, faces, material keys[, grain]);
grain = the direction the wood runs. Kit gives every face texture axes that follow the house, so tile rows and bricks lie level on a turned house.
A later house kit replaces functions here one by one. Checked offline by test/gen/test_town.py. AI-generated (Claude) for skink52."""
import math
import ctx as X, primitives as P, shapes as S, vmesh

# baked and seen, but nothing touches it: men, shells and grenades slide past frames, sills, beams and plinths. A layer of its own because 'deco' throws no shadow
X.LAYERS.setdefault('trim', dict(bake=True, shadows=True, visexclude=True, physics='none'))
UPRIGHT = set()                                          # wood: its boards run up the picture, and along the piece (town_mats fills it)
BIG = 384.0                                              # no longer face: large lit faces bake blotchy


# ---------------------------------------------------------------- small geometry
def unit(v): n = math.sqrt(sum(c * c for c in v)); return tuple(c / n for c in v) if n > 1e-9 else (0.0, 0.0, 0.0)


def cross(a, b): return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def axes(v, loop, mat, along, grain=None):
    """texture axes of a face: level with the eaves on walls and slopes, along the house on floors, along the grain on wood"""
    n = unit(P.newell(v, loop))
    if grain and mat in UPRIGHT:
        g = unit(tuple(grain[i] - dot(grain, n) * n[i] for i in range(3)))
        if g != (0.0, 0.0, 0.0): o = unit(cross(n, g)); return o, g
    if abs(n[2]) > 0.999: u = (along[0], along[1], 0.0); return u, unit(cross(u, (0, 0, 1)))
    u = unit(cross((0, 0, 1), n)); w = cross(n, u); return u, (-w[0], -w[1], -w[2]) if w[2] > 0 else w


def cuts(a, b, marks=(), most=BIG):
    """a, b and every mark between them, with more cuts where a stretch is longer than most"""
    k = sorted({round(a, 3), round(b, 3)} | {round(m, 3) for m in marks if a + 0.5 < m < b - 0.5}); q = [k[0]]
    for m in k[1:]:
        if m - q[-1] < 0.25: continue
        n = math.ceil((m - q[-1]) / most); s = q[-1]; q += [s + (m - s) * i / n for i in range(1, n + 1)]
    return q


def loft(rings, mats, caps):
    """closed solid through rings of the same number of 3D points; mats = one for each edge of a ring (edge i: point i to i + 1), caps = first and last face"""
    n = len(rings[0]); v = [q for r in rings for q in r]; f, m = [], []
    for k in range(len(rings) - 1):
        for i in range(n): j = (i + 1) % n; f.append([k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i]); m.append(mats[i])
    e = (len(rings) - 1) * n; f += [list(range(n))[::-1], [e + i for i in range(n)]]; m += [caps[0], caps[1]]; s = (v, f, m)
    return s if P.volume(s) > 0 else (v, [q[::-1] for q in f], m)


def hull(v, f, m):
    """a convex solid from its corners and faces: every face is turned outward"""
    c = tuple(sum(q[i] for q in v) / len(v) for i in range(3)); out = []
    for q in f:
        n = P.newell(v, q); a = tuple(sum(v[k][i] for k in q) / len(q) - c[i] for i in range(3)); out.append(q if dot(n, a) > 0 else q[::-1])
    return v, out, m


def block(p, z0, z1, mat, top=None, bottom=None, most=BIG):
    """prism whose long sides are cut into stretches"""
    q = []
    for a, b in zip(p, p[1:] + p[:1]): k = cuts(0, math.dist(a, b), (), most); L = k[-1]; q += [(a[0] + (b[0] - a[0]) * s / L, a[1] + (b[1] - a[1]) * s / L) for s in k[:-1]]
    zs = cuts(z0, z1, (), most)
    if len(zs) == 2 and len(q) == len(p): return S.prism(p, z0, z1, mat, top, bottom)
    return loft([[(*c, z) for c in q] for z in zs], [mat] * len(q), (bottom or mat, top or mat))


# ---------------------------------------------------------------- one wall
class Side:
    """wall from a to b of a counter-clockwise outline, so outside is on its right"""

    def __init__(self, a, b, z=0.0):
        self.a, self.b = a, b; self.L = math.dist(a, b); self.u = ((b[0] - a[0]) / self.L, (b[1] - a[1]) / self.L); self.n = (self.u[1], -self.u[0]); self.z = z

    def P(self, s, d, z): return self.a[0] + self.u[0] * s + self.n[0] * d, self.a[1] + self.u[1] * s + self.n[1] * d, self.z + z

    def at(self, s, d): return self.P(s, d, 0)[:2]

    def s_of(self, q): return (q[0] - self.a[0]) * self.u[0] + (q[1] - self.a[1]) * self.u[1]

    def box(self, s0, s1, d0, d1, z0, z1, mat, skip='b', grain=None, top=None):
        """box without the faces nobody sees. skip: b back, f front, t top, u under, l / r the two ends"""
        if 'b' in skip and type(self) is Side and (s0 < -.01 or s1 > self.L + .01): skip = skip.replace('b', '')      # runs past the corner: its back shows
        v = [self.P(s, d, z) for z in (z0, z1) for s, d in ((s0, d0), (s1, d0), (s1, d1), (s0, d1))]; q = dict(u=[0, 1, 2, 3], t=[7, 6, 5, 4], b=[4, 5, 1, 0], f=[6, 7, 3, 2],
            r=[5, 6, 2, 1], l=[7, 4, 0, 3]); k = [c for c in 'utbfrl' if c not in skip]
        g = grain or max(((s1 - s0, (self.u[0], self.u[1], 0.0)), (d1 - d0, (self.n[0], self.n[1], 0.0)), (z1 - z0, (0.0, 0.0, 1.0))))[1]
        return v, [q[c] for c in k], [top if c == 't' and top else mat for c in k], g

    def plate(self, poly, d0, d1, mat, skip='b', grain=None, edge=None):
        """convex polygon [(s, z)] on the wall, thick from d0 to d1"""
        if P._area2(poly) < 0: poly = poly[::-1]
        n = len(poly); v = [self.P(s, d, z) for d in (d0, d1) for s, z in poly]; f = [[n + i for i in range(n)]] if 'f' not in skip else []
        if 'b' not in skip: f.append(list(range(n))[::-1])
        m = [mat] * len(f)
        if 'e' not in skip:
            for i in range(n): j = (i + 1) % n; f.append([i, j, n + j, n + i]); m.append(edge or mat)
        return v, f, m, grain

    def bar(self, s0, z0, s1, z1, w, d1, mat, d0=0.0, skip='b'):
        """slanted beam from s0, z0 to s1, z1, w wide"""
        L = math.hypot(s1 - s0, z1 - z0); a, b = -(z1 - z0) / L * w / 2, (s1 - s0) / L * w / 2; g = (self.u[0] * (s1 - s0) / L, self.u[1] * (s1 - s0) / L, (z1 - z0) / L)
        return self.plate([(s0 - a, z0 - b), (s1 - a, z1 - b), (s1 + a, z1 + b), (s0 + a, z0 + b)], d0, d1, mat, skip, g)

    def solid(self, s0, s1, d0, d1): return S.ccw([self.at(s0, d0), self.at(s1, d0), self.at(s1, d1), self.at(s0, d1)])


def slab(sd, t, z0, z1, ops, mat, inner=None, q0=None, q1=None, cap=False, marks=(), reveal=None):
    """wall t thick with real openings. ops = [(s, width, z low, z high)]; mat = key or function of the height; inner = material of the inside face (None = left open,
    when a solid body stands behind); q0, q1 = inner corners. An opening that starts below z0 or ends over z1 cuts right through.
    -> (shape, solid pieces [(plan, z low, z high)])"""
    fn = mat if callable(mat) else lambda z: mat; ks = cuts(0, sd.L, [s + k * w / 2 for s, w, _, _ in ops for k in (-1, 1)])
    kz = cuts(z0, z1, [z for o in ops for z in o[2:4]] + list(marks))
    def hole(i, j): s, z = (ks[i] + ks[i + 1]) / 2, (kz[j] + kz[j + 1]) / 2; return any(abs(s - o[0]) < o[1] / 2 and o[2] < z < o[3] for o in ops)
    I, J = len(ks) - 1, len(kz) - 1; H = [[hole(i, j) for j in range(J)] for i in range(I)]; v, ids, f, m = [], {}, [], []
    def full(i, j): return 0 <= i < I and 0 <= j < J and not H[i][j]
    e0, e1 = [sd.s_of(q) if q else e for q, e in ((q0, 0.0), (q1, sd.L))]; e0, e1 = min(e0, ks[1] - 0.5), max(e1, ks[-2] + 0.5)      # an opening right in a corner
    def V(i, j, k):
        if (i, j, k) not in ids: s = ks[i] if not k else e0 if i == 0 else e1 if i == I else ks[i]; ids[(i, j, k)] = len(v); v.append(sd.P(s, -t * k, kz[j]))
        return ids[(i, j, k)]
    def add(q, mm): f.append(q); m.append(mm)
    for i in range(I):
        for j in range(J):
            if H[i][j]: continue
            mm = fn((kz[j] + kz[j + 1]) / 2); add([V(i, j, 0), V(i + 1, j, 0), V(i + 1, j + 1, 0), V(i, j + 1, 0)], mm); r = reveal or mm
            if inner: add([V(i, j + 1, 1), V(i + 1, j + 1, 1), V(i + 1, j, 1), V(i, j, 1)], inner)
            if not full(i - 1, j) and (i > 0 or inner): add([V(i, j, 1), V(i, j, 0), V(i, j + 1, 0), V(i, j + 1, 1)], r)
            if not full(i + 1, j) and (i < I - 1 or inner): add([V(i + 1, j, 0), V(i + 1, j, 1), V(i + 1, j + 1, 1), V(i + 1, j + 1, 0)], r)
            if not full(i, j - 1) and (j > 0 or inner or cap): add([V(i, j, 1), V(i + 1, j, 1), V(i + 1, j, 0), V(i, j, 0)], r)
            if not full(i, j + 1) and (j < J - 1 or inner or cap): add([V(i, j + 1, 0), V(i + 1, j + 1, 0), V(i + 1, j + 1, 1), V(i, j + 1, 1)], r)
    parts = []
    for i in range(I):
        j = 0
        while j < J:
            if H[i][j]: j += 1; continue
            k = j
            while k < J and not H[i][k]: k += 1
            a, b = (e0 if i == 0 else ks[i]), (e1 if i == I - 1 else ks[i + 1])
            parts.append((S.ccw([sd.at(ks[i], 0), sd.at(ks[i + 1], 0), sd.at(b, -t), sd.at(a, -t)]), sd.z + kz[j], sd.z + kz[k])); j = k
    return (v, f, m), parts


# ---------------------------------------------------------------- things on a wall
def window(sd, s, w, z0, z1, mat='frame', back=8.0, bars=(1, 1), glass=None, sill='sill', open_=False):
    """casing, bars and sill in a recess. back = depth of the recess; open_ = only a slim casing (men shoot through): where glass.py sets a frame it disappears inside that one"""
    if open_:
        e, d0, d1 = 2.6, -back + 2.1, -back + 5.9; o = [sd.box(s - w / 2, s - w / 2 + e, d0, d1, z0, z1, mat, 'tul'), sd.box(s + w / 2 - e, s + w / 2, d0, d1, z0, z1, mat, 'tur'),
            sd.box(s - w / 2 + e, s + w / 2 - e, d0, d1, z1 - e, z1, mat, 'tlr'), sd.box(s - w / 2 + e, s + w / 2 - e, d0, d1, z0, z0 + e, mat, 'ulr')]
    else:
        o = [sd.box(s - w / 2, s - w / 2 + 3.5, -back + 1, -back + 4.5, z0, z1, mat, 'btul'), sd.box(s + w / 2 - 3.5, s + w / 2, -back + 1, -back + 4.5, z0, z1, mat, 'btur'),
            sd.box(s - w / 2 + 3.5, s + w / 2 - 3.5, -back + 1, -back + 4.5, z1 - 3.5, z1, mat, 'btlr'), sd.box(s - w / 2 + 3.5, s + w / 2 - 3.5, -back + 1, -back + 4.5, z0,
                z0 + 3.5, mat, 'bulr')]
    if not open_:
        x0, x1 = s - w / 2 + 3.5, s + w / 2 - 3.5; y = z0 + (z1 - z0) * 0.68; nx, nz = bars
        for i in range(1, nx + 1): c = x0 + (x1 - x0) * i / (nx + 1); o.append(sd.box(c - 1.75, c + 1.75, -back + 1, -back + 4, z0 + 3.5, z1 - 3.5, mat, 'btu'))
        for i in range(nz): c = y if nz == 1 else z0 + (z1 - z0) * (i + 1) / (nz + 1); o.append(sd.box(x0, x1, -back + 1, -back + 3.5, c - 1.5, c + 1.5, mat, 'blr'))
        if glass: o.append(sd.box(x0, x1, -back, -back + 0.6, z0 + 3.5, z1 - 3.5, glass, 'btulr'))
    if sill: o.append(sd.box(s - w / 2 - 4, s + w / 2 + 4, -back + 4, 3.5, z0 - 3.5, z0 + 0.4, sill, 'b'))
    return o


def flat_window(sd, s, w, z0, z1, d=0.0, mat='frame', glass='pane', bars=(1, 1)):
    """window laid on a wall without a recess: gables, dormers, far houses"""
    o = [sd.box(s - w / 2 - 4, s - w / 2, d, d + 2.6, z0 - 4, z1 + 4, mat, 'b'), sd.box(s + w / 2, s + w / 2 + 4, d, d + 2.6, z0 - 4, z1 + 4, mat, 'b'),
        sd.box(s - w / 2, s + w / 2, d, d + 2.6, z1, z1 + 4, mat, 'blr'), sd.box(s - w / 2, s + w / 2, d, d + 3.6, z0 - 4, z0, mat, 'blr'),
            sd.box(s - w / 2, s + w / 2, d, d + 0.6, z0, z1, glass, 'btulr')]
    for i in range(1, bars[0] + 1): c = s - w / 2 + w * i / (bars[0] + 1); o.append(sd.box(c - 1.5, c + 1.5, d, d + 1.8, z0, z1, mat, 'btu'))
    if bars[1]: c = z0 + (z1 - z0) * 0.66; o.append(sd.box(s - w / 2, s + w / 2, d, d + 1.6, c - 1.25, c + 1.25, mat, 'blr'))
    return o


def shutters(sd, s, w, z0, z1, mat, leaf=None):
    """two open leaves beside a window, each with two ledges"""
    o = []; b = leaf or w / 2
    for k in (-1, 1):
        a = s + k * (w / 2 + 2.5 + b / 2); o.append(sd.box(a - b / 2, a + b / 2, 0, 2.2, z0, z1, mat, 'b', (0, 0, 1)))
        for z in (z0 + 9, z1 - 13): o.append(sd.box(a - b / 2 + 2, a + b / 2 - 2, 2.2, 3.4, z, z + 4, mat, 'b'))
    return o


def boarded(sd, s, w, z0, z1, mat, back=8.0, legs=True):
    """closed leaves in a recess: shut windows and doors of houses nobody enters"""
    o = [sd.box(s - w / 2, s - 0.6, -back, -back + 3.4, z0, z1, mat, 'btul', (0, 0, 1)), sd.box(s + 0.6, s + w / 2, -back, -back + 3.4, z0, z1, mat, 'btur', (0, 0, 1))]
    for z in (z0 + 0.16 * (z1 - z0), z0 + 0.78 * (z1 - z0)): o.append(sd.box(s - w / 2 + 2, s + w / 2 - 2, -back + 3.4, -back + 5, z, z + 5, mat, 'b'))
    return o


def door(sd, s, w, z0, z1, mat, back=8.0, light=True, glass='pane'):
    """closed door leaf with two raised fields and a light over it"""
    top = z1 - 18 if light and z1 - z0 > 100 else z1; o = [sd.box(s - w / 2, s + w / 2, -back, -back + 2.4, z0, top, mat, 'btulr', (0, 0, 1))]; h = top - z0
    for a, b in ((0.08, 0.42), (0.5, 0.93)):
        for k in (-1, 1): o.append(sd.box(s + k * w * 0.25 - w * 0.17, s + k * w * 0.25 + w * 0.17, -back + 2.4, -back + 3.8, z0 + a * h, z0 + b * h, mat, 'b', (0, 0, 1)))
    if top < z1: o += [sd.box(s - w / 2, s + w / 2, -back, -back + 5, top, top + 4, mat, 'blr'), sd.box(s - w / 2, s + w / 2, -back, -back + 0.8, top + 4, z1, glass, 'btulr')]
    return o


def casing(sd, s, w, z0, z1, mat, b=7.0, d=1.8, foot=False):
    """raised band round an opening (Fasche); foot = under it too"""
    o = [sd.box(s - w / 2 - b, s - w / 2, 0, d, z0, z1 + b, mat, 'bu' if not foot else 'b'), sd.box(s + w / 2, s + w / 2 + b, 0, d, z0, z1 + b, mat, 'bu' if not foot else 'b'),
        sd.box(s - w / 2, s + w / 2, 0, d, z1, z1 + b, mat, 'blr')]
    return o + ([sd.box(s - w / 2, s + w / 2, 0, d, z0, z0 + b * 0.6, mat, 'blr')] if foot else [])


def arch(sd, s, w, z1, rise, t, mat, pointed=False, n=5, inner=None):
    """fills the two upper corners of a square opening so that its head is round (or pointed): convex pieces, flush with both wall faces"""
    pts = []
    for i in range(n + 1):
        x = i / n
        if pointed: y = math.sqrt(max(0.0, 1 - x * x * 0.75)); y = (y - 0.5) * 2
        else: y = math.sqrt(max(0.0, 1 - x * x))
        pts.append((x * w / 2, z1 - rise + rise * y))
    pts[-1] = (w / 2, z1 - rise); o = []
    for k in (-1, 1):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            q = [(s + k * x0, z1), (s + k * x0, y0), (s + k * x1, y1), (s + k * x1, z1)]; q = [a for i, a in enumerate(q) if math.dist(a, q[i - 1]) > 0.05]
            if len(q) > 2: o.append(sd.plate(q, -t, 0, mat, ''))
    return o


def level(sd, z0, z1, d, mat, ops=(), pad=0.0, s0=0.0, s1=None, ends=''):
    """band along a wall (plinth, cornice, string course), broken at openings it would run through; runs round the corners by its own depth"""
    s1 = sd.L if s1 is None else s1; gaps = [(s, w + 2 * pad) for s, w, a, b in ops if a < z1 and b > z0]; o = []
    for a, b in S.spans(s1 - s0, [(s - s0, w) for s, w in gaps]):
        l, r = s0 + a, s0 + b; o.append(sd.box(l - (d if a <= 0 else 0), r + (d if b >= s1 - s0 else 0), 0, d, z0, z1, mat, 'b' + ends))
    return o


def framing(sd, z0, z1, ops, mat, r, pattern=0, w=7.5):
    """timber frame of one storey on a plastered wall: sill, head, posts beside every opening, rails, struts in the outer bays. Beams stand 1.4 to 2.6 u out"""
    o = [sd.box(-2.4, sd.L + 2.4, 0, 2.4, z0, z0 + w, mat, 'b'), sd.box(-2.4, sd.L + 2.4, 0, 2.4, z1 - w, z1, mat, 'b')]; here = [q for q in ops if q[2] < z1 and q[3] > z0]
    p = {round(w / 2 - 1, 2), round(sd.L - w / 2 + 1, 2)} | {round(q[0] + k * (q[1] / 2 + w / 2), 2) for q in here for k in (-1, 1)}
    p = sorted(x for x in p if w / 2 - 1.1 < x < sd.L - w / 2 + 1.1); posts = [p[0]]
    for x in p[1:]:
        mid = (x + posts[-1]) / 2; free = not any(abs(mid - q[0]) < q[1] / 2 for q in here); gap = x - posts[-1]
        if gap < w * 0.8: continue
        if free and gap > 78: n = math.ceil(gap / 66); a = posts[-1]; posts += [a + gap * i / n for i in range(1, n)]
        posts.append(x)
    for x in posts: o.append(sd.box(x - w / 2, x + w / 2, 0, 2.6, z0 + w, z1 - w, mat, 'btu'))
    for i, (a, b) in enumerate(zip(posts, posts[1:])):
        a, b = a + w / 2, b - w / 2; mid = (a + b) / 2; q = [x for x in here if abs(mid - x[0]) < x[1] / 2]
        if b - a < 6: continue
        lo, hi = z0 + w, z1 - w
        if q:
            zl, zh = q[0][2], q[0][3]
            if zl - lo > 14:
                o.append(sd.box(a, b, 0, 2.0, zl - w, zl, mat, 'blr'))
                if pattern == 1 and zl - w - lo > 18: o += [sd.bar(a, lo, b, zl - w, w * 0.75, 1.5, mat), sd.bar(a, zl - w, b, lo, w * 0.75, 1.2, mat)]
            if hi - zh > 10: o.append(sd.box(a, b, 0, 2.0, zh, zh + w, mat, 'blr'))
        else:
            z = lo + (hi - lo) * 0.52; end = i == 0 or i == len(posts) - 2; k = 1 if i < len(posts) / 2 else -1; x0, x1 = (a, b) if k > 0 else (b, a)
            if end and b - a > 22: o.append(sd.bar(x1, lo, x0, hi, w * 0.85, 1.6, mat)); o.append(sd.box(a, b, 0, 1.2, z - w / 2, z + w / 2, mat, 'blr'))
            elif pattern == 2 and b - a > 22: o += [sd.bar(a, lo, b, hi, w * 0.8, 1.6, mat), sd.bar(a, hi, b, lo, w * 0.8, 1.3, mat)]
            else: o.append(sd.box(a, b, 0, 2.0, z - w / 2, z + w / 2, mat, 'blr'))
    return o


def gable_frame(sd, ze, k, mat, holes=(), d=1.0, w=7.0, step=58.0, top=None):
    """timber frame in a gable: collars, posts and struts under the slopes. ze = eave, k = rise per unit, holes = [(s, w, z0, z1)]"""
    o, L = [], sd.L; top = ze + min(k * L / 2, top or 1e9)
    def zt(s): return min(ze + k * min(s, L - s), top) - 8
    o.append(sd.box(0, L, d, d + 2.4, ze - w / 2, ze + w / 2, mat, 'b')); z = ze + step
    while z < top - 26:
        a = (z - ze + 8) / k
        for x, y in S.spans(L - 2 * a, [(q[0] - a, q[1] + 8) for q in holes if q[2] < z + w and q[3] > z]):
            if y - x > 8: o.append(sd.box(a + x, a + y, d, d + 2.0, z, z + w, mat, 'b'))
        z += step
    n = max(2, int(L / 62)); xs = [L * i / n for i in range(1, n)]
    for x in xs:
        if any(abs(x - q[0]) < q[1] / 2 + 5 for q in holes): continue
        if zt(x) - ze > 24: o.append(sd.box(x - w / 2, x + w / 2, d, d + 2.6, ze + w / 2, zt(x), mat, 'btu'))
    for sg in (0, 1):
        x0, x1 = (L * 0.5 - 10, L * 0.24); zz = min(zt(x1) - 4, ze + step - 2)
        if zz - ze > 26 and not any(q[2] < zz for q in holes): a, b = (x0, x1) if not sg else (L - x0, L - x1); o.append(sd.bar(a, ze + w / 2, b, zz, w * 0.85, d + 1.4, mat, d))
    return o


# ---------------------------------------------------------------- roofs
class Roof:
    """pitched roof on a rectangle, ridge along its long side: s along the ridge, t across it (-w .. w), z absolute"""

    def __init__(self, p, z, rise, kind='gable', over=14.0, verge=8.0):
        p = S.ccw(p)
        if math.dist(p[0], p[1]) < math.dist(p[1], p[2]) - 0.01: p = p[1:] + p[:1]
        self.p = p; self.L = math.dist(p[0], p[1]); self.w = math.dist(p[1], p[2]) / 2; self.u = tuple((p[1][i] - p[0][i]) / self.L for i in (0, 1))
        self.v = (-self.u[1], self.u[0]); self.o = tuple((p[0][i] + p[3][i]) / 2 for i in (0, 1)); self.z, self.rise, self.kind, self.over, self.verge = z, rise, kind, over, verge
        self.k = rise / self.w; self.c = {'gable': 0.0, 'half': min(0.36 * self.w, self.L * 0.3), 'hip': min(self.w * 0.86, self.L / 2 - 6)}[kind]

    def P(self, s, t, z): return self.o[0] + self.u[0] * s + self.v[0] * t, self.o[1] + self.u[1] * s + self.v[1] * t, z

    def top(self, t): return self.z + self.k * (self.w - abs(t))

    def body(self, mat, gable, soffit='boards'):
        """one closed solid: slopes with their overhang, eaves boarded from below, gable ends 1 u proud of the wall under them"""
        e = self.w + self.over; ze = self.z - self.k * self.over; zb = ze - 5; R = self.z + self.rise; f, m = [], []
        if self.kind == 'hip':
            q = self.over
            v = [self.P(s, t, z) for z in (zb, ze) for s, t in ((-q, -e), (self.L + q, -e), (self.L + q, e), (-q, e))] + [self.P(self.c, 0, R), self.P(self.L - self.c, 0, R)]
            return hull(v, [[0, 1, 2, 3], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 9, 8], [6, 7, 8, 9], [5, 6, 9], [7, 4, 8]],
                [soffit] + ['fascia'] * 4 + [mat] * 4)
        a, b = -1.0, self.L + 1.0; h = 0.62 if self.kind == 'half' else 1.0; tt, zh = self.w * (1 - h), self.z + self.rise * h
        if self.kind == 'gable':
            st = cuts(a, b)
            return loft([[self.P(s, *q) for q in ((-e, zb), (e, zb), (e, ze), (0, R), (-e, ze))] for s in st], [soffit, 'fascia', mat, mat, 'fascia'], (gable, gable))
        ring = ((-e, zb), (e, zb), (e, ze), (tt, zh), (-tt, zh), (-e, ze))
        v = [self.P(s, *q) for s in (a, b) for q in ring] + [self.P(self.c, 0, R), self.P(self.L - self.c, 0, R)]
        return hull(v, [[0, 1, 2, 3, 4, 5], [6, 7, 8, 9, 10, 11], [0, 1, 7, 6], [1, 2, 8, 7], [0, 5, 11, 6], [2, 8, 9, 13, 12, 3], [5, 11, 10, 13, 12, 4], [3, 4, 12], [9, 10, 13]],
            [gable, gable, soffit, 'fascia', 'fascia', mat, mat, mat, mat])

    def trims(self, mat, barge='barge', gutter='gutter', ends=(True, True)):
        """verge boards with their row of tiles, ridge tiles, gutters. ends = which gables stand free"""
        o = []; e = self.w + self.over; R = self.z + self.rise
        if self.kind != 'hip':
            h = 0.62 if self.kind == 'half' else 1.0
            for i, on in enumerate(ends):
                if not on: continue
                s0, s1 = ((-1 - self.verge, 3.0), (self.L - 3.0, self.L + 1 + self.verge))[i]
                for k in (-1, 1):
                    q = [(e + 1, -self.k * (self.over + 1)), (self.w * (1 - h), self.rise * h)]
                    ring = [(k * t, self.z + z + c) for (t, z), c in ((q[0], -7), (q[0], 1.6), (q[1], 1.6), (q[1], -7))]
                    o.append(loft([[self.P(s, *c) for c in ring] for s in (s0, s1)], [barge, mat, barge, barge], (barge, barge)))
        a, b = (self.c - 4, self.L - self.c + 4) if self.kind != 'gable' else (-self.verge - 1, self.L + self.verge + 1)
        if b - a > 14: o.append(loft([[self.P(s, *q) for q in ((-7, R - 7 * self.k), (7, R - 7 * self.k), (3, R + 3.4), (-3, R + 3.4))] for s in (a, b)], [mat] * 4, (mat, mat)))
        if gutter:
            z = self.z - self.k * self.over
            for k in (-1, 1):
                q = [(k * (e - 0.5), z - 6), (k * (e + 4.5), z - 5), (k * (e + 5), z - 0.5), (k * (e - 0.5), z - 0.5)]
                o.append(loft([[self.P(s, *c) for c in q] for s in (-self.over * (self.kind == 'hip'), self.L + self.over * (self.kind == 'hip'))], [gutter] * 4, (gutter, gutter)))
        return o

    def slope(self, k):
        """the wall below this slope as a Side whose s runs along the ridge: k = 1 or -1 (which slope), d is measured from the eave wall"""
        a, b = self.P(0, k * self.w, 0)[:2], self.P(self.L, k * self.w, 0)[:2]; return Side(a, b) if k < 0 else Side(b, a)

    def dormer(self, k, s, w, wall, mat, tall=50.0, back=0.2, style='shed', glass='pane', frame='frame'):
        """dormer on slope k with its front `back` of the way up. None when the roof is too flat or too small"""
        if self.k < 0.62: return None
        sd = self.slope(k); s = s if k < 0 else self.L - s; t0 = self.w * (1 - back); z0 = self.top(t0); k2 = 0.3 if style == 'shed' else 0.0
        tall = min(tall, (self.k - k2) * (t0 - 12))
        if tall < 34 or s < w / 2 + 14 or s > self.L - w / 2 - 14: return None
        run = tall / (self.k - k2); d0 = t0 - self.w; z1 = z0 + tall; o = []
        def ring(x):
            return [sd.P(x, d0, z0 - 6), sd.P(x, d0, z1), sd.P(x, d0 - run - 6, z1 + k2 * run + (6 * self.k if style == 'shed' else 0)), sd.P(x, d0 - run - 6, z0 + 0.4 * tall)]
        o.append(loft([ring(s - w / 2), ring(s + w / 2)], [wall] * 4, (wall, wall)))
        if style == 'shed':
            def lid(x):
                return [sd.P(x, d0 + 9, z1 - 9 * k2), sd.P(x, d0 + 9, z1 - 9 * k2 + 5), sd.P(x, d0 - run - 8, z1 + k2 * (run + 8) + 5), sd.P(x, d0 - run - 8, z1 + k2 * (run + 8))]
            o.append(loft([lid(s - w / 2 - 6), lid(s + w / 2 + 6)], ['fascia', mat, mat, 'boards'], ('fascia', 'fascia')))
        else:
            h = w * 0.55; e = w / 2 + 7; back_ = min((tall + h) / self.k + 6, t0 - 2)
            def lid(d): return [sd.P(s - e, d, z1 - 7), sd.P(s + e, d, z1 - 7), sd.P(s + e, d, z1 - 3), sd.P(s, d, z1 + h), sd.P(s - e, d, z1 - 3)]
            o.append(loft([lid(d0 - back_), lid(d0 + 7)], ['boards', 'fascia', mat, mat, 'fascia'], (mat, wall)))
        return o, flat_window(sd, s, w - 18, z0 + 12, z1 - 9, d0, frame, glass, (1, 0))

    def chimney(self, s, t, a=26.0, b=26.0, up=30.0, mat='brick_r', pots=1):
        """stack through the roof, with a cap and pots; reaches `up` over the ridge"""
        z0, z1 = self.top(abs(t) + b / 2) - 12, self.z + self.rise + up
        R = [S.ccw([self.P(s + i * x, t + j * y, 0)[:2] for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]) for x, y in (
            (a / 2, b / 2), (a / 2 + 4, b / 2 + 4))]
        o = [S.prism(R[0], z0, z1, mat), S.prism(R[1], z1 - 14, z1 - 8, mat), S.prism(R[1], z1, z1 + 4, 'sill')]
        for i in range(pots): c = self.P(s + (i - (pots - 1) / 2) * 15, t, 0); o.append(S.prism(S.ngon(c[:2], 5, 6), z1 + 4, z1 + 15, 'r_red'))
        return o

    def skylight(self, k, s, up=0.55, w=26.0, h=34.0):
        """flat roof window on a slope"""
        L = math.hypot(1, self.k); q = []
        def pt(ds, a, lift): t = self.w * (1 - up) - a / L; return self.P(s + ds, k * t, self.z + self.k * (self.w - t) + lift)
        for x, y, c, m in ((w / 2, h / 2, 2.0, 'gutter'), (w / 2 - 3, h / 2 - 3, 2.6, 'pane')):
            r = [(-x, -y), (x, -y), (x, y), (-x, y)]; v = [pt(a, b, z) for z in (-1, c) for a, b in r]
            q.append(hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], [m] * 6))
        return q


def parapet(p, z, h, t, mat, cope='gutter'):
    """low wall round a flat roof, mitred, with a metal cover"""
    q, a, b = S.grow(p, -t), S.grow(p, 2), S.grow(p, -t - 2); o = []; n = len(p)
    for i in range(n):
        j = i - 1; L = math.dist(p[j], p[i]); k = cuts(0, L); m = [s / L for s in k]
        def ln(r, s): return r[j][0] + (r[i][0] - r[j][0]) * s, r[j][1] + (r[i][1] - r[j][1]) * s
        for u, w in zip(m, m[1:]):
            o += [S.prism(S.ccw([ln(p, u), ln(p, w), ln(q, w), ln(q, u)]), z - 1, z + h, mat), S.prism(S.ccw([ln(a, u), ln(a, w), ln(b, w), ln(b, u)]), z + h, z + h + 3, cope)]
    return o


# ---------------------------------------------------------------- one building
class Kit:
    """collects the shapes of one thing; write() makes one mesh of every layer"""

    def __init__(self, C, key, along=(1.0, 0.0), smooth=None): self.C, self.key, self.along, self.L, self.smooth = C, key, along, {}, smooth      # smooth = degrees: edges blunter than this are shaded round

    def add(self, layer, *shapes):
        for s in shapes:
            if s is None: continue
            if isinstance(s, list): self.add(layer, *s)
            elif s[1]: self.L.setdefault(layer, []).append(s if len(s) > 3 else (*s, None))

    def count(self): return {k: sum(len(f) - 2 for s in v for f in s[1]) for k, v in self.L.items()}

    def write(self, names=None):
        for layer, sh in self.L.items(): put(self.C, sh, layer, self.key + '/' + (names or {}).get(layer, layer), self.along, self.smooth)


def fine(shape, most=512.0):
    """shape with no face longer than `most` along x, y or z: cut by planes through the whole shape, so that neighbours keep their common corners"""
    v, f, m = [tuple(map(float, q)) for q in shape[0]], [list(q) for q in shape[1]], list(shape[2])
    for x in range(3):
        while True:
            q = max(f, key=lambda q: max(v[i][x] for i in q) - min(v[i][x] for i in q)); a, b = min(v[i][x] for i in q), max(v[i][x] for i in q)
            if b - a <= most: break
            n = math.ceil((b - a) / most); at = a + (b - a) / n; new = {}; F, M = [], []
            def cut(i, j):
                k = (min(i, j), max(i, j))
                if k not in new: p, q = v[k[0]], v[k[1]]; t = (at - p[x]) / (q[x] - p[x]); new[k] = len(v); v.append(tuple(at if c == x else p[c] + (q[c] - p[c]) * t for c in range(3)))
                return new[k]
            for q, mm in zip(f, m):
                side = [0 if abs(v[i][x] - at) < 1e-3 else 1 if v[i][x] > at else -1 for i in q]
                if min(side) >= 0 or max(side) <= 0: F.append(q); M.append(mm); continue
                for s in (-1, 1):
                    r = []
                    for i in range(len(q)):
                        j = (i + 1) % len(q)
                        if side[i] in (0, s): r.append(q[i])
                        if side[i] * side[j] < 0: r.append(cut(q[i], q[j]))
                    F.append(r); M.append(mm)
            f, m = F, M
    return (v, f, m, *shape[3:])


def mesh(C, shape, *a, **k):
    """C.mesh without faces over 512 u"""
    return C.mesh(shape if not shape or not shape[1] or all(q in X.TOOL for q in shape[2]) else fine(shape), *a, **k)


def put(C, shapes, layer, key, along=(1.0, 0.0), smooth=None):
    """as C.mesh, for many shapes at once that may be open at the back, with texture axes that follow the thing. Bad shapes are left out one by one and listed in C.bad"""
    v, f, m, ax = [], [], [], []
    for k, (sv, sf, sm, g) in enumerate(map(fine, shapes)):
        sv = [tuple(round(float(c), 5) for c in q) for q in sv]; e = {}; bad = None
        for q in sf:
            if len(q) < 3 or len(set(q)) != len(q) or math.sqrt(sum(c * c for c in P.newell(sv, q))) < 1e-3: bad = 'face without area'
            for i in range(len(q)):
                if (q[i - 1], q[i]) in e: bad = 'edge used twice'
                e[(q[i - 1], q[i])] = 1
        if bad: C.bad.append('%s shape %d: %s' % (key, k, bad)); continue
        use = {i: k for k, i in enumerate(sorted({i for q in sf for i in q}))}; o = len(v)      # a corner no face uses hangs the compiler's map load
        v += [sv[i] for i in use]; f += [[use[i] + o for i in q] for q in sf]; m += sm; ax += [axes(sv, q, mm, along, g) for q, mm in zip(sf, sm)]
    if not f: return None
    w = {k: C.mat(k) for k in sorted(set(m))}; kw = dict(X.LAYERS[layer]); mesh = vmesh.polymesh_open(v, f, [w[k][0] for k in m], scale=[w[k][1] for k in m], tex_axes=ax, smooth=smooth)
    node = vmesh.mesh_node(mesh, X.GROUP, key=C.key(key), **kw); C._count('mesh/' + layer); C._count('faces/' + layer, len(f))
    C._count('triangles/town', sum(len(q) - 2 for q in f)); return node
