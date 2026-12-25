"""The timber, bags, earth and rails of the new mines as models (plan: mine_plan.py, shapes: mine_geo.py), plus the mine's own materials.
usage: python build_mine.py [--out <addon folder>] [--only name,name]      about 2 minutes; writes models/tw/mine_*, materials/tw/mine/*, bounds.json and tris.json beside the addon
  machines (pump, winch, trucks, charge, lamps, signs) come from build_mine_kit.py. Three or four levels of detail each, own hulls. Files only, nothing compiled. AI-generated (Claude) for skink52."""
import argparse, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import mine_paths                                   # noqa: E402  the project's tools on the path
import mine_plan as P, mine_geo as G                # noqa: E402
from mine_geo import Soup, rot, MAT                 # noqa: E402
import layout as LY                                 # noqa: E402
B = {}                                              # name -> (builder(lod) -> Soup, lods, thresholds, surface)
def model(name, lods=3, th=(0, 14, 36, 80), surface='wood'):
    def d(f): B[name] = (f, lods, th[:lods], surface); return f
    return d


# ---------------------------------------------------------------- gallery timber
def tset(W, h, var, rough=False):
    """one timber set across +y: two pit props and a cap, x = along the passage, floor z 0, roof z h"""
    def f(lod):
        s = Soup(lod); r = np.random.RandomState(W * 7 + h * 3 + var * 101); y = W / 2 - 5.2; ch = 9.0 if W < 150 else 11.0; cw = 9.5 if W < 150 else 11.0
        for sd in (-1, 1):
            r0 = r.uniform(4.0, 4.7); s.log((r.uniform(-1, 1), sd * (y + .8), -9), (r.uniform(-1, 1), sd * (y - .6), h - ch + .6), r0, r0 * .92, int(r.randint(999)), bend=.8)
            s.beam((-7, sd * y, 1.2), (7, sd * y, 1.2), 8.5, 3.0, seed=int(r.randint(999)), mat='dark')                      # foot block
        top = h + 1.5; dz = r.uniform(-.8, .8)
        if var % 2: s.log((r.uniform(-1, 1), -W / 2 - 4, top - ch / 2 + dz), (r.uniform(-1, 1), W / 2 + 4, top - ch / 2 - dz), 5.0, 4.7, int(r.randint(999)), bend=.5)
        else: s.beam((0, -W / 2 - 4, top - ch / 2 + dz), (0, W / 2 + 4, top - ch / 2 - dz), cw, ch, seed=int(r.randint(999)), warp=.9)
        for sd in (-1, 1):
            s.beam((-5.5, sd * (y - .5), h - ch - .2), (5.5, sd * (y - .5), h - ch - .2), 7, 1.6, seed=int(r.randint(999)), mat='warm')      # head wedge
            for x in (-4.6, 4.6): s.staple((x, sd * (y - 1.5), h - ch - 6), (x, sd * (y - 7), h - ch + 3.5), (np.sign(x), 0, 0), 3)
            if var == 2 and h - 24 > 78: s.beam((0, sd * (y - 1), h - 25), (0, sd * (y - 18), h - ch), 5.0, 5.0, up=(1, 0, 0), seed=int(r.randint(999)), mat='boards')      # knee
        return s
    return f


SETS = sorted({(W, h) for W, h in ((112, 104), (112, 112), (128, 112), (160, 120), (96, 104), (176, 120))})
for W, h in SETS:
    for v in range(3): model('mine_set_%d_%d_%s' % (W, h, 'abc'[v]))(tset(W, h, v))


def lag(L, h, var):
    """wall lining behind the sets: boards along x, the room on +y, y 0 = the wall"""
    def f(lod):
        s = Soup(lod); r = np.random.RandomState(L * 3 + h + var * 57)
        if var == 2:                                     # poling boards on end
            x = -L / 2 + 1
            while x < L / 2 - 4:
                w = min(r.uniform(8, 12.5), L / 2 - x)
                if r.rand() < .87: t = r.uniform(-5, 1) if r.rand() < .3 else r.uniform(-2, 1); s.plank((x + w / 2, 2.3 + r.uniform(-.5, .5), -4), (x + w / 2 + r.uniform(-.7, .7), 2.2 + r.uniform(-.8, .8), h + t), w - .5, 1.6, (0, 1, 0), ('boards', 'boards', 'dark', 'warm')[r.randint(4)], int(r.randint(9999)))
                x += w
            for z in (h * .3, h * .8): s.beam((-L / 2, 4.2, z), (L / 2, 4.2, z + r.uniform(-1, 1)), 2.6, 4.2, (0, 0, 1), 'dark', int(r.randint(999)))
        else:
            z = -3.0; k = 0
            while z < h - 5:
                w = r.uniform(9.5, 14.5); w = min(w, h - z); gone = r.rand() < (.05, .24)[var]; a, b = -L / 2 + r.uniform(0, 1.2), L / 2 - r.uniform(0, 1.2); t = r.uniform(-.7, .7); j = (0, 0)
                if var == 1 and r.rand() < .3: c = r.uniform(.35, .7); (a, b, j) = (a, a + (b - a) * c, (0, 8)) if r.rand() < .5 else (b - (b - a) * c, b, (8, 0))
                if not gone: s.plank((a, 2.2 + r.uniform(-.5, .5), z + w / 2), (b, 2.2 + r.uniform(-.5, .5), z + w / 2 + t), w - r.uniform(.3, 1.4), 1.7, (0, 1, 0), ('boards', 'boards', 'dark', 'warm')[r.randint(4)], int(r.randint(9999)), j)
                z += w; k += 1
            for x in ([-L / 2 + 5, L / 2 - 5] + ([0.0] if L > 90 else [])): s.beam((x, 3.9, -4), (x + r.uniform(-.6, .6), 3.9, h - r.uniform(1, 8)), 4.6, 2.0, (0, 1, 0), 'dark', int(r.randint(999)))
        return s
    return f


for L in (64, 128):
    for h in (104, 120):
        for v in range(3): model('mine_lag_%d_%d_%s' % (L, h, 'abc'[v]))(lag(L, h, v))


@model('mine_crumbs', 2, (0, 10), 'mud')
def crumbs(lod):
    """clay that fell from the wall, along its foot (x), the room on +y"""
    s = Soup(lod); r = np.random.RandomState(5); L = 124; n = (26, 13)[lod]; X = np.linspace(-L / 2, L / 2, n + 1); d = 9 + 5 * G.smooth_noise(X / 17, 3); hh = np.clip(5.5 + 4.5 * G.smooth_noise(X / 23, 4), 1.2, 12); e = np.minimum(1, (L / 2 - np.abs(X)) / 14); prof = [(0, 1), (.28, .72), (.62, .26), (1, 0)]
    Pn = np.array([(x, y * dd * q - .5, z * h * q - .6 * (y > .9)) for x, dd, h, q in zip(X, d, hh, e) for y, z in prof]); F = [f for i in range(n) for k in range(3) for f in ((i * 4 + k, i * 4 + k + 1, i * 4 + k + 5), (i * 4 + k, i * 4 + k + 5, i * 4 + k + 4))]; N = G._normals(Pn, np.array(F), np.array([0, -60, -60.])); s.put('mud', Pn, N, Pn[:, :2] / 60, G._face(Pn, F, N))
    for i in range(16): s.clod((r.uniform(-58, 58), r.uniform(4, 20) if i % 3 else r.uniform(18, 27), .6), (r.uniform(1, 3.4), r.uniform(1, 3), r.uniform(.8, 2)), i)
    return s


# ---------------------------------------------------------------- cover
for nm, L, H, sd in (('mine_screen_64', 64, 76, 1), ('mine_screen_128', 128, 76, 2), ('mine_low_96', 96, 50, 3)):
    model(nm, 4, (0, 9, 22, 50), 'sand')(lambda lod, L=L, H=H, sd=sd: (lambda s: (s.bagwall(L, H, sd), s)[1])(Soup(lod)))


@model('mine_bags', 4, (0, 9, 22, 50), 'sand')
def bags(lod):
    """spoil in bags, stacked against a wall (the wall at y -26): 60 x 52 x 74, crosswise courses, one slid down"""
    s = Soup(lod); r = np.random.RandomState(8); z = 0; k = 0
    while z < 70:
        c = k % 2; n, m = (3, 5) if not c else (5, 3); a, b = 60 - z * .12, 50 - z * .1; sq = .4 * (1 - z / 74)
        for i in range(n):
            for j in range(m):
                if 0 < i < n - 1 and 0 < j < m - 1 and z < 62: continue          # nobody sees the core
                if j == 0 and z < 62 and 0 < i < n - 1: continue
                if z > 60 and r.rand() < .3: continue
                s.bag((-a / 2 + (i + .5) * a / n + r.uniform(-.8, .8), -b / 2 + (j + .5) * b / m + r.uniform(-.8, .8), z), (90 if c else 0) + r.uniform(-6, 6) + 180 * r.randint(2), 20.5, 11.2, 6.8, k * 41 + i * 7 + j, r.uniform(-2, 2), r.uniform(-3, 3), sq)
        z += 6.8 * (1 - sq * .3) - .95; k += 1
    s.beam((-20, -2, 32), (20, -2, 32), 30, 62, mat='hess_c', bev=0, warp=0, seed=8)
    s.bag((35, 12, 0), 62, 20, 10.5, 6.6, 901, 0, 4, .3); s.bag((20, 33, 0), 12, 20, 10.5, 6.6, 902, 3, 0, .3); s.box_hull(-30, -26, 0, 30, 25, 71); return s


@model('mine_timber')
def timber(lod):
    """stack of pit props waiting to go in, along y: 46 x 64 x 56"""
    s = Soup(lod); r = np.random.RandomState(4); z = 0; k = 0
    for y in (-22, 22): s.beam((-23, y, 1.8), (23, y, 1.8), 5, 3.6, mat='dark', seed=k + int(y))
    z = 3.6
    for n in (5, 4, 5, 4, 5, 3):
        for i in range(n): x = (i - (n - 1) / 2) * 9.0; q = r.uniform(3.9, 4.5); a = r.uniform(29, 34); s.log((x, -a, z + 4.4), (x + r.uniform(-.8, .8), 64 - a, z + 4.4), q, q * .95, k * 9 + i, bend=.5)
        z += 7.9; k += 1
    for x in (-24.5, 24.5):
        for y in (-20, 20): s.beam((x, y, -4), (x * 1.02, y, 58), 3.4, 3.4, (0, 1, 0), 'warm', int(x + y) + 90)
    s.box_hull(-26, -32, 0, 26, 32, 54); return s


@model('mine_fall', 3, (0, 18, 45), 'mud')
def fall(lod):
    """the roof came down here: a cone of clay up to the roof (z 112), snapped sets sticking out of it. 104 x 128, a man walks round it on both sides"""
    s = Soup(lod); r = np.random.RandomState(17); s.heap(50, 63, 112, 3, (26, 15, 8)[lod], 'mud', 2.1, .15, uv=80)
    with s.at((4, -6, 117), rot('x', 180)): s.heap(47, 56, 34, 9, (16, 9, 5)[lod], 'mud', 1.5, .2, uv=80)          # what still hangs from the hole in the roof
    s.log((-44, -30, -6), (-20, -12, 92), 4.8, 4.2, 1, split=12); s.log((40, 34, -6), (47, 38, 74), 4.6, 4.2, 2, split=14); s.log((-34, 50, 8), (22, 20, 84), 5, 4.4, 3, split=10); s.beam((-52, 12, 40), (26, -34, 66), 9, 9, seed=4, mat='boards', warp=1.4); s.log((20, -58, 6), (46, -8, 70), 4.4, 4, 5, split=12)
    for i in range(9): a = r.uniform(0, 6.28); c = np.array([42 * math.cos(a), 52 * math.sin(a), r.uniform(6, 34)]); d = G.unit((r.normal(), r.normal(), r.uniform(-.2, .7))); s.plank(c * (.8, .8, 1), c * (.8, .8, 1) + d * r.uniform(16, 26), r.uniform(8, 11), 1.6, G.unit(np.cross(d, (.3, .2, .9))), ('boards', 'dark', 'warm')[i % 3], 60 + i, (0, 9))
    for i in range(26): a = r.uniform(0, 6.28); q = r.uniform(.8, 1.12); s.clod((50 * q * math.cos(a), 62 * q * math.sin(a), r.uniform(0, 3)), (r.uniform(2, 6.5), r.uniform(2, 6), r.uniform(1.6, 4.5)), 30 + i)
    s.hull([(x, y, z) for x, y, z in ((-46, -40, 0), (46, -40, 0), (46, 40, 0), (-46, 40, 0), (-30, -58, 0), (30, -58, 0), (30, 58, 0), (-30, 58, 0), (-24, -30, 112), (24, -30, 112), (24, 30, 112), (-24, 30, 112))]); return s


@model('mine_spoil', 3, (0, 12, 30), 'mud')
def spoil(lod):
    """small heap of spoil in a corner"""
    s = Soup(lod); r = np.random.RandomState(6); s.heap(34, 28, 21, 5, None, 'mud', 1.2, .2, uv=60)
    for i in range(12): a = r.uniform(0, 6.28); s.clod((34 * math.cos(a), 28 * math.sin(a), .5), (r.uniform(1.6, 4), r.uniform(1.6, 4), r.uniform(1, 3)), i)
    return s


# ---------------------------------------------------------------- the haulage line
def rail(L, sl):
    def f(lod):
        s = Soup(lod); r = np.random.RandomState(L)
        for i in range(sl): x = (i + .5) * L / sl - L / 2; s.beam((x + r.uniform(-1.5, 1.5), -19, .6), (x + r.uniform(-1.5, 1.5), 19, .6), 7.5, 3.4, seed=i + L, mat='dark')
        for y in (-11, 11):
            pr = [(-1.7, 2.3), (1.7, 2.3), (1.7, 2.8), (.45, 3.2), (.45, 4.6), (.95, 4.9), (.95, 5.7), (-.95, 5.7), (-.95, 4.9), (-.45, 4.6), (-.45, 3.2), (-1.7, 2.8)] if lod == 0 else [(-1.2, 2.3), (1.2, 2.3), (.9, 5.7), (-.9, 5.7)]
            for i in range(len(pr)):
                a, b = np.array(pr[i]), np.array(pr[(i + 1) % len(pr)]); e = b - a; n = (0, e[1], -e[0]); n = G.unit(n)
                if n[2] < -.5: continue
                Q = [(-L / 2, y + a[0], a[1]), (L / 2, y + a[0], a[1]), (L / 2, y + b[0], b[1]), (-L / 2, y + b[0], b[1])]; top = a[1] == b[1] == 5.7; s.put('steel' if top else 'rust', Q, [n] * 4, [(0, 0), (L / 40, 0), (L / 40, .05), (0, .05)], G._face(Q, [(0, 1, 2), (0, 2, 3)], [n] * 4))
            for i in range(sl):
                x = (i + .5) * L / sl - L / 2; s.nails([(x + 2, y + q, 2.5) for q in (-2.4, 2.4)], (0, 0, 1))
        return s
    return f
model('mine_rail_128', 3, (0, 10, 26), 'metal')(rail(128, 5)); model('mine_rail_64', 3, (0, 10, 26), 'metal')(rail(64, 3))


@model('mine_turnplate', 3, (0, 12, 30), 'metal')
def turnplate(lod):
    """iron turning plate where the line changes direction, 68 across"""
    s = Soup(lod); s.turn([(34, -1), (34, 2.2), (33, 2.8), (6, 3.0), (0, 3.0)], 'rust', 26, uv=(50, 50)); s.turn([(4.5, 2.6), (4.2, 3.9), (0, 4.2)], 'steel', 14)
    for a in (0, 90):
        for y in (-11, 11):
            with s.at((0, 0, 0), rot('z', a)): s.beam((-31, y, 3.5), (31, y, 3.5), 2.2, 1.3, mat='steel', bev=.2, warp=0)
    return s


# ---------------------------------------------------------------- small things
def curtain(lod, tied=True):
    """blanket against gas over a doorway 96 wide, rolled aside: hung on a pole at z 92, x = through the door"""
    s = Soup(lod); s.log((0, -50, 91), (0, 50, 90), 1.7, 1.5, 3, n=8); s.tube([(0, -40, 91), (1.8, -38, 66), (2.2, -33, 52)], .5)
    def f(u, v):
        z = 90 - 82 * v; pull = math.exp(-((v - .46) / .2) ** 2) * .55 + .12 * v; w = 40 * (1 - pull); y = -48 + w * u + 3 * v * u; fo = math.sin(u * 21 + v * 1.5) * (1.6 + 1.2 * v) * (1 - .5 * pull) + math.sin(u * 9.3 + 1) * 1.2; return (fo, y, z + 1.6 * math.sin(u * 15) * v)
    s.cloth(f, 26, 12, 'hess_c', 26, (46, 84)); return s
model('mine_curtain', 3, (0, 12, 30), 'cloth')(curtain)


def cable(lod, L=128):
    """electric cable along a wall (y 0) at z 0, on nails and china reels, sagging"""
    s = Soup(lod); p = []
    for i in range(5): x = -L / 2 + i * L / 4; p.append((x, 2.4, 0));
    q = [v for i in range(4) for v in (p[i], ((p[i][0] + p[i + 1][0]) / 2, 1.8, -3.2 - (i % 2) * 1.4))] + [p[-1]]; s.tube(q, .55, 'iron', 5, 3, 20, drop=2); s.tube([(x, y + .5, z - 2.2) for x, y, z in q], .4, 'iron', 4, 3, 20, drop=0)
    for x, y, z in p[:-1]:
        if lod == 0: s.turn([(1.1, 0), (1.1, .7), (.7, 1), (.7, 1.9), (1.1, 2.2), (1.1, 2.9), (0, 3)], 'hess', 9, (x, 0, z - .2), 'y')
    return s
model('mine_cable', 3, (0, 8, 22), 'metal')(cable)


@model('mine_pipe_128', 3, (0, 10, 26), 'metal')
def pipe(lod):
    """pump main along a wall: 5 across, flanged, on brackets"""
    s = Soup(lod)
    for x in (-32, 32): s.beam((x, -1, -3.6), (x, 5.8, -3.6), 2.6, 1.6, mat='rust', seed=int(x), bev=0, warp=0)
    s.turn([(2.5, -64), (2.5, 64)], 'rust', 12, (0, 3.2, 0), 'x', (20, 60))
    for x in (-63, 0, 61): s.turn([(2.5, x - 1), (4.3, x - .9), (4.3, x + .9), (2.5, x + 1)], 'rust', 12, (0, 3.2, 0), 'x')
    return s


@model('mine_shelf')
def shelf(lod):
    """bomb store shelving along y, 128 long, 26 deep, 76 high, back to the wall at x 0; the boxes on it are props"""
    s = Soup(lod)
    for y in (-62, 0, 62):
        for x in (2.5, 24): s.beam((x, y, -3), (x, y, 76), 4.2, 4.2, (0, 1, 0), 'boards', int(y + x))
        for z in (12, 41, 70): s.beam((0, y, z), (27, y, z), 3.4, 3.2, mat='dark', seed=int(z + y))
    for z in (14.4, 43.4, 72.4):
        for i in range(3): s.plank((4.6 + i * 8.6, -66, z), (4.6 + i * 8.6, 66, z + .3), 8.2, 1.5, (0, 0, 1), ('boards', 'warm', 'dark')[i], int(z) + i)
    s.box_hull(0, -66, 0, 27, 66, 74); return s


def blocker(lod):
    """boards nailed across a mouth 92 wide, x = through it, z 0 the trench floor; to be taken down when the mines open"""
    s = Soup(lod); r = np.random.RandomState(12)
    for y in (-41, 0, 41): s.log((3, y, -10), (3, y + r.uniform(-2, 2), 92), 3.6, 3.2, int(y) + 60, bend=.6)
    for i, z in enumerate((9, 21, 33, 46, 59, 72, 84)): s.plank((-1.4 - (i % 2) * .5, -47 + r.uniform(-2, 2), z + r.uniform(-2, 2)), (-1.4 - (i % 2) * .5, 47 + r.uniform(-2, 2), z + r.uniform(-2.5, 2.5)), r.uniform(9, 11.6), 1.7, (1, 0, 0), ('boards', 'dark', 'warm')[i % 3], i, ((0, 6)[i % 2], (5, 0)[i % 2]))
    s.plank((-3.4, -44, 14), (-3.4, 42, 84), 9, 1.7, (1, 0, 0), 'warm', 40); s.box_hull(-5, -47, -4, 7, 47, 92); return s
model('mine_blocker', 2, (0, 25))(blocker)


# ---------------------------------------------------------------- the rooms' own timber (origin: the middle of the room, on its floor)
def openings(name):
    """stretches of this room's four walls that open into other rooms: {'x-': [(y0, y1)], 'x+':, 'y-': [(x0, x1)], 'y+':}"""
    R = P.rooms(); r = R[name]; o = {k: [] for k in ('x-', 'x+', 'y-', 'y+')}
    for k, q in R.items():
        if k == name: continue
        for side, touch, a, b in (('x-', q[2] == r[0], max(q[1], r[1]), min(q[3], r[3])), ('x+', q[0] == r[2], max(q[1], r[1]), min(q[3], r[3])), ('y-', q[3] == r[1], max(q[0], r[0]), min(q[2], r[2])), ('y+', q[1] == r[3], max(q[0], r[0]), min(q[2], r[2]))):
            if touch and b > a: o[side].append((a, b))
    return o


def frame(name, axis, lines, posts=(), h=None, size=10.0, beam=(10.0, 11.0), seed=0):
    """heavy timber of a room: beams across `axis` at the given world lines, a post under each end where there is wall, centre posts (world x, y)"""
    def f(lod):
        s = Soup(lod); r = P.rooms()[name]; cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2; H = h or r[5]; op = openings(name); g = np.random.RandomState(seed + 50); bw, bh = beam
        for i, l in enumerate(lines):
            if axis == 'x': a, b = (r[0] - cx - 4, l - cy), (r[2] - cx + 4, l - cy); wl = (('x-', l), ('x+', l))
            else: a, b = (l - cx, r[1] - cy - 4), (l - cx, r[3] - cy + 4); wl = (('y-', l), ('y+', l))
            s.beam((*a, H - bh / 2 + 1), (*b, H - bh / 2 + 1), bw, bh, seed=seed * 31 + i, warp=1.0, mat='boards')
            for (w, t), e, sg in zip(wl, (a, b), (1, -1)):
                if any(p - 7 < t < q + 7 for p, q in op[w]): continue
                d = np.array([sg, 0]) if axis == 'x' else np.array([0, sg]); p = np.array(e) + d * (4 + size / 2 + .8); s.beam((*p, -6), (*p, H - bh + .4), size - 1, size - 1, up=(1, 0, 0), seed=seed * 37 + i + (sg > 0) * 11, mat='dark' if g.rand() < .3 else 'boards')
                k = d * 17; s.beam((*(p + d * 2), H - bh - 17), (*(p + k), H - bh + .5), 5.4, 5.4, up=(d[1], d[0], 0), seed=seed + i + 70, mat='boards')
        for i, (x, y) in enumerate(posts):
            q = np.array([x - cx, y - cy]); s.beam((*q, -6), (*q, H - bh - 3), size, size, up=(1, 0, 0), seed=seed * 41 + i, mat='boards'); s.beam((*(q - (0, 13)), H - bh - 1.4), (*(q + (0, 13)), H - bh - 1.4), size, 4.0, seed=seed + 80 + i, mat='dark') if axis == 'y' else s.beam((*(q - (13, 0)), H - bh - 1.4), (*(q + (13, 0)), H - bh - 1.4), size, 4.0, seed=seed + 80 + i, mat='dark')
            s.beam((*(q - (9, 0)), 1.6), (*(q + (9, 0)), 1.6), 13, 3.2, seed=seed + 90 + i, mat='dark'); s.box_hull(q[0] - size / 2, q[1] - size / 2, 0, q[0] + size / 2, q[1] + size / 2, H)
            e = np.array([1, 0]) if axis == 'x' else np.array([0, 1])
            for sg in (-1, 1): s.beam((*(q + e * sg * 3), H - bh - 24), (*(q + e * sg * 22), H - bh - 2), 5.0, 5.0, up=(e[1], e[0], 0), seed=seed + 95 + i, mat='boards'); s.staple((*(q + e * sg * 2 + np.array([-e[1], e[0]]) * 5), H - bh - 9), (*(q + e * sg * 8 + np.array([-e[1], e[0]]) * 5), H - bh - 1), (-e[1], e[0], 0))
        return s
    return f


FRAMES = {'D': dict(axis='x', lines=(-1481, -1570, -1659, -1746, -1831), posts=((2032, -1570), (2032, -1746)), seed=1), 'C': dict(axis='y', lines=(1033, 1120, 1200, 1280, 1367), posts=((1120, -1346), (1280, -1246)), seed=2),
          'S': dict(axis='y', lines=(938, 1024, 1120, 1206), posts=(), seed=3), 'K': dict(axis='x', lines=(-1671, -1590, -1500, -1420, -1337), posts=(), seed=4), 'Z': dict(axis='y', lines=(-119, -64, 64, 119), posts=(), seed=5)}
for nm, kw in FRAMES.items():
    if nm == 'Z': model('mine_frame_z')(frame(nm, **kw)); continue
    f_ = frame(nm, **kw); model('mine_frame_%s_ct' % nm.lower())(f_); model('mine_frame_%s_t' % nm.lower())(lambda lod, f_=f_: f_(lod).mirror())


# ---------------------------------------------------------------- the hall
HX, HY = 0.0, -1632.0                                # the model's origin: under the middle of the shaft, on the hall floor
def hall_frame(lod):
    """posts, beams and purlins 240 up, the lining and head gear of the air shaft"""
    s = Soup(lod); H = 240.0; y_ = lambda y: y - HY; ln = (-1338, -1428, -1556, -1708, -1806)
    for i, y in enumerate(ln):
        s.beam((-324, y_(y), H - 6), (324, y_(y), H - 6), 13, 14, seed=i, warp=1.6)
        for x in (-312, -200, 200, 312):
            if abs(x) == 312 and (-1808 < y < -1520 or y == -1428): continue                      # over the stairs, in the way in
            if abs(x) == 200 and y in (-1338, -1428): continue
            z0 = -6 if y != -1806 or abs(x) < 300 else 128; s.beam((x, y_(y), z0), (x, y_(y), H - 13), 12, 12, up=(1, 0, 0), seed=i * 7 + int(x), warp=.8)
            if abs(x) == 200:
                s.beam((x - 11, y_(y), 2), (x + 11, y_(y), 2), 17, 4, mat='dark', seed=i + 3); s.box_hull(x - 6, y_(y) - 6, 0, x + 6, y_(y) + 6, H)
                for sg in (-1, 1): s.beam((x + sg * 4, y_(y), H - 48), (x + sg * 36, y_(y), H - 13), 7, 7, up=(0, 1, 0), seed=i + int(x) + sg, mat='boards'); s.staple((x + sg * 3, y_(y) - 6.2, H - 24), (x + sg * 12, y_(y) - 6.2, H - 10), (0, -1, 0))
                s.beam((x - 15, y_(y), H - 15), (x + 15, y_(y), H - 15), 12, 5, mat='dark', seed=i + 9)
    for i, x in enumerate((-262, -200, -128, -56, 56, 128, 200, 262)):                          # purlins along the hall, over the beams
        s.beam((x, y_(-1934), H - .5), (x, y_(-1330), H - .5), 8, 7, seed=20 + i, mat='dark', warp=1.2)
    # shaft: corner posts, boards, head frame with a pulley over the hole
    a, z0, z1 = 48.0, H - 4, -P.DEEP + 13.0; r = np.random.RandomState(3)
    for x in (-a + 4, a - 4):
        for y in (-a + 4, a - 4): s.beam((x, y, z0), (x, y, z1), 8, 8, up=(1, 0, 0), seed=int(x + y) + 200, mat='boards')
    for k in range(4):
        with s.at((0, 0, 0), rot('z', 90 * k)):
            z = z0
            while z < z1 - 5:
                w = r.uniform(9, 14); w = min(w, z1 - z)
                if r.rand() > .05: s.plank((-a, a - .9 + r.uniform(-.4, .4), z + w / 2), (a, a - .9 + r.uniform(-.4, .4), z + w / 2 + r.uniform(-.5, .5)), w - .7, 1.7, (0, -1, 0), ('boards', 'dark', 'warm', 'boards')[r.randint(4)], int(r.randint(9999)))
                z += w
            for z in (z0 + 46, z0 + 96): s.beam((-a, a - 4, z), (a, a - 4, z), 5, 5, seed=int(z) + k, mat='dark')
            s.log((-a - 16, a + 4, z1 - 3), (a + 14, a + 4, z1 - 3), 5.4, 5, 300 + k)
    for x in (-54, 54): s.log((x, 0, z1 - 14), (x * .5, 0, z1 + 44), 4.4, 4, int(x) + 400); s.log((x, 26, z1 - 14), (x * .5, 4, z1 + 40), 3.6, 3.2, int(x) + 410)
    s.log((-34, 0, z1 + 44), (34, 0, z1 + 44), 4.6, 4.2, 420); s.turn([(1, -1.6), (7, -1.6), (5.4, -.6), (5.4, .6), (7, 1.6), (1, 1.6)], 'rust', 16, (0, 0, z1 + 35), 'y'); s.tube([(0, 5.6, z1 + 35), (0, 5.8, 200), (0, 3, 52)], .75, 'rope', 6, 6, 9)
    return s
model('mine_hall_frame', 3, (0, 30, 80))(hall_frame)


@model('mine_deck', 3, (0, 26, 70))
def deck(lod):
    """the timber balcony (top z 128 over the hall floor), its posts and rail; and the lining and treads of both stairs"""
    s = Soup(lod); y_ = lambda y: y - HY; T = P.DECK - P.DEEP; y0, y1 = P.DECK_BOX[1], P.DECK_BOX[3]; r = np.random.RandomState(9)
    for i in range(13):
        y = y0 + 5 + i * 9.9; x = -320.0
        while x < 320:
            L = r.uniform(110, 170); e = min(320, x + L) if 320 - x - L > 40 else 320.0; s.plank((x + .3, y_(y), T - .9 + r.uniform(-.25, .25)), (e - .3, y_(y), T - .9 + r.uniform(-.25, .25)), 9.3, 1.8, (0, 0, 1), ('boards', 'boards', 'dark', 'warm')[r.randint(4)], int(r.randint(9999))); x = e
    for x in range(-304, 305, 76): s.beam((x, y_(y0) - 3, T - 5.6), (x, y_(y1) - 2, T - 5.6), 6, 7.6, seed=x + 400, mat='dark')
    s.beam((-320, y_(y1) - 5, T - 7), (320, y_(y1) - 5, T - 7), 9, 11, seed=77, warp=.6)
    for x in (-132, -48, 48, 132):
        s.beam((x, y_(y1) - 5, -6), (x, y_(y1) - 5, T - 12), 9, 9, up=(1, 0, 0), seed=x + 500); s.box_hull(x - 4.5, y_(y1) - 9.5, 0, x + 4.5, y_(y1) - .5, T - 12)
        for sg in (-1, 1): s.beam((x + sg * 3, y_(y1) - 5, T - 32), (x + sg * 20, y_(y1) - 5, T - 12), 4.6, 4.6, up=(0, 1, 0), seed=x + sg, mat='dark')
    for x in np.linspace(-222, 222, 7): s.beam((x, y_(y1) - 3, T - 8), (x, y_(y1) - 3, T + 40), 4.4, 4.4, up=(1, 0, 0), seed=int(x) + 600)
    for z in (20, 38): s.beam((-224, y_(y1) - 3 + 2.6, T + z), (224, y_(y1) - 3 + 2.6, T + z + .6), 2.0, 6.0, (0, 0, 1), 'boards', int(z) + 620)
    s.box_hull(-320, y_(y0), T - 11, 320, y_(y1), T); s.box_hull(-224, y_(y1) - 5, T, 224, y_(y1), T + 40)
    # stairs: x 224..320, z T at y -1808 down to 0 at y -1520
    for sd in (-1, 1):
        n = 18
        for i in range(n):
            y = -1808 + (i + .5) * 288 / n; z = T * (1 - (i + .5) / n); s.plank((sd * 226, y_(y), z + 1.4), (sd * 318, y_(y), z + 1.4), 14.5, 2.0, (0, 0, 1), ('boards', 'warm', 'dark')[i % 3], i + 700 + sd); s.beam((sd * 226, y_(y) + 7.6, z - 2), (sd * 318, y_(y) + 7.6, z - 2), 2, 6.4, (0, 0, 1), 'dark', i + 740)
        s.beam((sd * 223, y_(-1812), T + 3), (sd * 223, y_(-1516), 3), 4, 9, (0, 0, 1), 'boards', 760 + sd)
        y = -1806.0
        while y < -1524: w = r.uniform(8, 11.5); zt = T * (1 - (y + w / 2 + 1808) / 288); s.plank((sd * 222.6, y_(y + w / 2), -5), (sd * 222.6, y_(y + w / 2), zt + 1), w - .5, 1.6, (-sd, 0, 0), ('boards', 'dark', 'boards', 'warm')[r.randint(4)], int(r.randint(9999))); y += w
        for y in (-1760, -1690, -1620, -1550): z = T * (1 - (y + 1808) / 288); s.beam((sd * 223, y_(y), z), (sd * 223, y_(y), z + 38), 3.8, 3.8, (1, 0, 0), 'boards', int(y) + 5000)
        s.beam((sd * 223, y_(-1766), T * (1 - 42 / 288.) + 37), (sd * 223, y_(-1544), T * (1 - 264 / 288.) + 37), 3.0, 4.6, (0, 0, 1), 'warm', 780 + sd)
        s.hull([(sd * x, y_(y), T * (1 - (y + 1808) / 288) + z) for x in (221, 225) for y in (-1768, -1542) for z in (2, 39)])
    return s


# ---------------------------------------------------------------- the open cuts: lining, steps, portal (origin: middle of the trench opening, z 0 = trench floor)
FLOOR = {('E1', 1): -70.5, ('E1', -1): -69.3, ('E2', 1): -69.9, ('E2', -1): -71.2}      # the trench floor the stage finds at each mouth (report: trench_floor)
def head(name, side):
    def f(lod):
        x0, x1, yt, yp, t0, t1 = P.HEADS[name]; r5 = P.ROOMS[name]; fz = r5[4]; cx = (t0 + t1) / 2; g0 = float(LY.ground_low(np.array([side * cx]), np.array([yt + 24]))[0]); zt = g0 + P.TRENCH_Z; s = Soup(lod); r = np.random.RandomState(ord(name[1]) + (side > 0) * 7)
        fl = lambda y: P.floor_at(r5, 0, y, zt) - zt; gz = lambda x, y: float(LY.ground_low(np.array([side * x]), np.array([y]))[0]) - zt; Y = lambda y: y - yt; X = lambda x: x - cx; L = yt - yp
        for sd, xw in ((-1, x0), (1, x1)):                                                       # side walls: boards on end behind two walings, posts
            y = yt
            while y > yp + 2:
                w = min(r.uniform(8, 12), y - yp); top = gz(xw, y) + r.uniform(1, 6); s.plank((X(xw) - sd * 1.6, Y(y - w / 2), fl(y) - 8), (X(xw) - sd * (1.6 + r.uniform(-.4, .5)), Y(y - w / 2), top), w - .5, 1.7, (-sd, 0, 0), ('boards', 'dark', 'warm', 'boards')[r.randint(4)], int(r.randint(9999))); y -= w
            for q in (.3, .8): a, b = yt - 1, yp + 1; za, zb = [fl(v) + (gz(xw, v) - fl(v)) * q for v in (a, b)]; s.beam((X(xw) - sd * 4.4, Y(a), za), (X(xw) - sd * 4.4, Y(b), zb), 4.0, 5.4, (0, 0, 1), 'dark', int(q * 10) + sd)
            for y in (yt - 6, yt - L * .36, yt - L * .68): z = fl(y); s.log((X(xw) - sd * 7.4, Y(y), z - 8), (X(xw) - sd * 7.0, Y(y), gz(xw, y) + r.uniform(3, 9)), 4, 3.7, int(r.randint(999)))
            for y in (yt - L * .36,): s.beam((X(x0) + 4, Y(y), gz(xw, y) - 2), (X(x1) - 4, Y(y), gz(xw, y) - 2), 7, 7, seed=33) if sd > 0 else None      # strut across, 78 over the floor or more
        n = int(L / 13)                                                                            # steps: a log laid across, trodden earth behind it
        for i in range(n): y = yt - 10 - i * 13.0; s.log((X(x0) + 4, Y(y), fl(y) + .4), (X(x1) - 4, Y(y), fl(y) + .4), 2.6, 2.4, i + 40, n=(8, 6, 4, 4)[lod], bend=.5, ends=False)
        # portal
        z = fl(yp); h = r5[5]; w0, w1 = r5[0], r5[2]; gp = gz((x0 + x1) / 2, yp)
        for x in (x0 + 5, x1 - 5): s.beam((X(x), Y(yp + 5), z - 8), (X(x), Y(yp + 5), z + h - 11), 10, 10, up=(1, 0, 0), seed=int(x), mat='boards')
        s.beam((X(w0) - 8, Y(yp + 5), z + h - 5.5), (X(w1) + 8, Y(yp + 5), z + h - 5.5), 12, 12, seed=71, warp=.8); s.log((X(w0) - 4, Y(yp + 3), z + h + 5), (X(w1) + 6, Y(yp + 3), z + h + 5), 5, 4.8, 72)
        k = 0; zz = z + h + 9.5                                                                     # bags on the lintel up over the grass
        while zz < gp + 9:
            for i in range(6): s.bag((X(w0) + 10 + i * 19 + (k % 2) * 8, Y(yp + 4 - k * 1.6), zz), r.uniform(-6, 6) + 180 * r.randint(2), 20, 11, 5.6, k * 17 + i, r.uniform(-3, 3), r.uniform(-3, 3), .2)
            zz += 4.9; k += 1
        for sd in (-1, 1):
            for i in range(3): s.bag((X((x0, x1)[sd > 0]) + sd * 9, Y(yt - 34 - i * 40 + r.uniform(-6, 6)), gz((x0, x1)[sd > 0], yt - 34 - i * 40) - 1), 90 + r.uniform(-14, 14), 20, 10.6, 5.6, 200 + i * 3 + sd, r.uniform(-3, 3), 0, .2)
        # two bags over the slot behind the trench's own boards, two and one on the grass behind them, at both corners. Heights read off the patched map (24 Dec, review: the old stacks hung over the slot by themselves)
        for sd, xb, yb, zb in {('E1', 1): ((-1, 2104, -887, 10.6), (1, 2192, -887, 20.6)), ('E1', -1): ((-1, 2104, -887, 11.2), (1, 2192, -887, 22.4)), ('E2', 1): ((-1, 1879, -823, 12.0), (1, 1990, -842, 23.3)), ('E2', -1): ((-1, 1879, -823, 9.4), (1, 1990, -842, 22.3))}[(name, side)]:
            z0 = zb - FLOOR[(name, side)]
            for i, (dx, dy, dz) in enumerate(((0, 0, -1.2), (2, 11.5, -1.2), (1, 6, 4.2))): s.bag((X(xb) + dx * sd, Y(yb) + (dy if name == 'E1' or sd < 0 else -dy), z0 + dz), r.uniform(-7, 7) + 180 * r.randint(2), 21, 12, 6.6, 240 + i + sd * 5, r.uniform(-3, 3), 0, .2)
            if (name, sd) != ('E2', 1):
                for i in (0, 1): s.bag((X((t0, t1)[sd > 0]) + sd * (7 - i), Y(yt - 1.5 + i), z0 - 1.4 + i * 5.3), (4, -5)[i] + 180 * i, 22, 12.5, 6.6, 260 + i + sd * 5, 0, 0, .2)
        return s if side > 0 else s.mirror()
    return f
for nm in P.HEADS:
    for sd, t in ((1, 'ct'), (-1, 't')): model('mine_head_%s_%s' % (nm.lower(), t), 3, (0, 26, 70))(head(nm, sd))


# ---------------------------------------------------------------- materials
CPLX = '''// %s (mg_trenchwarfare mines, tools/build_mine.py; AI-generated for skink52)
Layer0
{
	shader "csgo_complex.vfx"
	F_SPECULAR 1
%s}
'''
def materials(out):
    from PIL import Image, ImageFilter
    from scipy import ndimage as nd
    d = os.path.join(out, 'materials', 'tw', 'mine'); os.makedirs(d, exist_ok=True); n = 1024; r = np.random.RandomState(1917); save = lambda a, f: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(d, f))
    def noise(sc, seed, sy=None): q = np.random.RandomState(seed).normal(size=(n, n)); a = nd.gaussian_filter(q, (sy or sc, sc), mode='wrap'); return a / a.std()
    # clay cut with the grafting tool: overlapping scoops, each a shallow curved facet with a sharp lower lip; streaks along the stroke
    H = np.zeros((n, n)); yy, xx = np.mgrid[0:n, 0:n]
    for i in range(3400):
        cx, cy = r.uniform(0, n, 2); an = r.normal(0, .30) + .25 * math.sin(cx / n * 6.283) + (math.pi if r.rand() < .1 else 0); w, l = r.uniform(11, 24), r.uniform(34, 84); R = int(l * 1.1); X, Y = np.meshgrid(np.arange(-R, R), np.arange(-R, R)); u = X * math.cos(an) + Y * math.sin(an); v = -X * math.sin(an) + Y * math.cos(an); q = (u / w) ** 2; m = (np.abs(u) < w) & (np.abs(v) < l * (1 - .4 * q))
        z = r.uniform(-.8, .8) + .55 * q - .5 * v / l; iy, ix = (int(cy) + Y) % n, (int(cx) + X) % n; H[iy[m], ix[m]] = H[iy[m], ix[m]] * .35 + z[m] * .65
    H = nd.gaussian_filter(H, 1.6, mode='wrap'); H = H + .10 * noise(3, 5) + .30 * noise(16, 6) + .55 * noise(70, 13); H = (H - H.min()) / np.ptp(H)
    gy, gx = np.gradient(nd.gaussian_filter(H, .9, mode='wrap')); k = 21.0; N = np.stack([-gx * k, gy * k, np.ones_like(H)], -1); N /= np.linalg.norm(N, axis=-1, keepdims=True)
    cav = np.clip((H - nd.gaussian_filter(H, 7, mode='wrap')) * 3.2 + .55, 0, 1); sh_ = (.80 + .30 * cav)[..., None]; col = np.array([.405, .350, .270]) * (1 + .07 * noise(60, 8) + .05 * noise(5, 9))[..., None] * sh_; blue = np.clip(.35 + .5 * noise(110, 10, 46), 0, 1)[..., None]; col = col * (1 - .75 * blue) + np.array([.330, .335, .315]) * sh_ * .75 * blue; col *= (1 - .10 * np.clip(noise(26, 14, 90), 0, 2))[..., None]
    ao = np.clip(.62 + .5 * cav, 0, 1); ro = np.clip(.70 + .08 * noise(30, 11) - .08 * cav, .4, .95)
    st = noise(1.4, 12); col[st > 3.4] = [.46, .42, .34] 
    save(col, 'tw_mine_clay_color.png'); save(N * .5 + .5, 'tw_mine_clay_normal.png'); save(np.repeat(ro[..., None], 3, 2), 'tw_mine_clay_roughness.png'); save(np.repeat(ao[..., None], 3, 2), 'tw_mine_clay_ambientocclusion.png'); save(np.repeat(H[..., None], 3, 2), 'tw_mine_clay_height.png')
    src = open(os.path.join(mine_paths.ADDON, 'materials', 'tw', 'ground', 'tw_blend_mud_grass.vmat'), encoding='utf-8').read(); t = src.replace('tw/ground/tw_grass_', 'tw/mine/tw_mine_clay_').replace('"PhysicsSurfaceProperties2"	"grass"', '"PhysicsSurfaceProperties2"	"mud"').split('\n', 1)[1]
    if t.count('tw_mine_clay_') != 5: sys.exit('build_mine: the ground blend material is not as expected')
    open(os.path.join(d, 'tw_mine_clay.vmat'), 'w', encoding='utf-8', newline='\n').write('// mg_trenchwarfare mines: A = the trodden mud of the battlefield, B = Ypres clay cut with the grafting tool (tools/build_mine.py)\n' + t)
    tex = lambda c, nn, ro, tint='1.000 1.000 1.000', me='0.000', ao=None: '\tTextureColor "%s"\n\tg_vColorTint "[%s 0.000000]"\n\tg_flMetalness "%s"\n\tTextureRoughness %s\n\tTextureNormal "%s"\n%s' % (c, tint, me, ro if ro.startswith('"') else '"[%s %s %s 0.000000]"' % (ro, ro, ro), nn, '\tTextureAmbientOcclusion "%s"\n' % ao if ao else '')
    M = 'materials/tw/mine/'; K = 'materials/models/tw/stock/'
    w = lambda nm, body, what: open(os.path.join(d, nm + '.vmat'), 'w', encoding='utf-8', newline='\n').write(CPLX % (what, body))
    w('tw_mine_clay_prop', tex(M + 'tw_mine_clay_color.png', M + 'tw_mine_clay_normal.png', '"%stw_mine_clay_roughness.png"' % M, ao=M + 'tw_mine_clay_ambientocclusion.png'), 'cut clay for props')
    w('tw_mine_rust', tex(K + 'metal_basic_1_color.png', K + 'metal_basic_1_normal.png', '0.620', '0.255 0.170 0.115', '0.350'), 'rusted iron')
    # roof boards on the world mesh: the room's own dark boards, wetter
    w('tw_mine_roof', tex(K + 'hrts2_wood_floor_boards_02_color.png', K + 'hrts2_wood_floor_boards_02_normal.png', '0.700', '0.560 0.500 0.420'), 'roof boards')
    # sawn end of a pit prop
    m = 256; y, x = np.mgrid[0:m, 0:m] / (m - 1) * 2 - 1; rr = np.hypot(x + .06, y - .04); th = np.arctan2(y, x); q = np.random.RandomState(3); wob = .02 * np.sin(3 * th + 1) + .012 * np.sin(7 * th); ring = .5 + .5 * np.sin((rr + wob) * 46); c = np.array([.44, .335, .215]) * (.72 + .28 * ring)[..., None] * (1 - .25 * np.clip(rr - .55, 0, 1))[..., None]; ck = np.zeros((m, m))
    for a in q.uniform(0, 6.28, 7): d_ = np.abs((th - a + np.pi) % (2 * np.pi) - np.pi) * rr; ck = np.maximum(ck, (d_ < .012 + .02 * rr) * (rr < q.uniform(.4, .95)))
    c *= (1 - .7 * nd.gaussian_filter(ck, .8))[..., None]; c *= (1 + .08 * nd.gaussian_filter(q.normal(size=(m, m)), 1.2) * 3)[..., None]; b = np.clip((np.hypot(x, y) - .86) / .04, 0, 1)[..., None]; c = c * (1 - b) + np.array([.15, .115, .08]) * b; save(c, 'tw_mine_log_end_color.png'); hz = .5 + .3 * ring - .5 * ck; g1, g0 = np.gradient(hz); N = np.stack([-g0 * 3, g1 * 3, np.ones_like(hz)], -1); N /= np.linalg.norm(N, axis=-1, keepdims=True); save(N * .5 + .5, 'tw_mine_log_end_normal.png')
    w('tw_mine_log_end', tex(M + 'tw_mine_log_end_color.png', M + 'tw_mine_log_end_normal.png', '0.860'), 'sawn end of a pit prop')
    open(os.path.join(d, 'tw_mine_bulb.vmat'), 'w', newline='\n').write('// lit bulb of the mine lamps (tools/build_mine.py)\nLayer0\n{\n\tshader "csgo_complex.vfx"\n\tF_SELF_ILLUM 1\n\tF_SPECULAR 1\n\tTextureColor "[1.000 0.780 0.480 0.000000]"\n\tg_flMetalness "0.000"\n\tTextureRoughness "[0.300 0.300 0.300 0.000000]"\n\tTextureSelfIllumMask "[1.000000 1.000000 1.000000 0.000000]"\n\tg_flSelfIllumAlbedoFactor "1.000"\n\tg_flSelfIllumBrightness "2.200"\n\tg_flSelfIllumScale "1.000"\n\tg_vSelfIllumTint "[1.000 0.800 0.500 0.000000]"\n}\n')


# ---------------------------------------------------------------- files
def write_model(out, name, soups, th, surface):
    import modelio
    rel = 'models/tw/%s' % name; d = os.path.join(out, *rel.split('/')); os.makedirs(d, exist_ok=True); ms, hs, used = [], [], []
    for i, s in enumerate(soups):
        L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
        for m in sorted(s.t):
            if m not in used: used.append(m)
            for Pt, N, U in s.t[m]:
                for a, b, c in zip(Pt, N, U):
                    L.append('mine_%s.vmat' % m)
                    for k in range(3): L.append('0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (a[k][1], -a[k][0], a[k][2], b[k][1], -b[k][0], b[k][2], c[k][0], 1 - c[k][1]))
        ms.append('%s_lod%d' % (name, i)); open(os.path.join(d, ms[-1] + '.smd'), 'w', newline='\n').write('\n'.join(L + ['end', '']))
    for i, h in enumerate(soups[0].hulls): hs.append('%s_hull%d' % (name, i)); modelio.write_hull_smd(os.path.join(d, hs[-1] + '.smd'), [h])
    dyn = name == 'mine_blocker'
    for q in ([False, True] if dyn else [False]):
        t = modelio.vmdl_text(name, rel, ms, [('mine_%s.vmat' % m, MAT[m]) for m in used], hs, surface=surface, lod_thresholds=list(th), **(dict(archetype='', entity='prop_dynamic') if q else {})); open(os.path.join(d, name + ('_dyn' if q else '') + '.vmdl'), 'w', newline='\n').write(t)
    lo, hi = soups[0].bounds(); return dict(model=rel + '/' + name + '.vmdl', tris=[s.tris() for s in soups], lo=lo.round(1).tolist(), hi=hi.round(1).tolist(), hulls=len(hs))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--out', default=mine_paths.NEW); ap.add_argument('--only'); a = ap.parse_args(); only = a.only and a.only.split(','); os.makedirs(a.out, exist_ok=True); jp = os.path.join(os.path.dirname(a.out), 'models.json'); J = {}
    if not only or 'materials' in only: materials(a.out)
    for n, (f, k, th, sf) in B.items():
        if only and not any(n.startswith(o) for o in only): continue
        J[n] = write_model(a.out, n, [f(i) for i in range(k)], th, sf); print('%-26s %s %s %s hulls %d' % (n, J[n]['tris'], J[n]['lo'], J[n]['hi'], J[n]['hulls']), flush=True)
    old = json.load(open(jp)) if os.path.isfile(jp) else {}; old.update(J); json.dump(old, open(jp, 'w'), indent=1); print(len(old), 'models')


if __name__ == '__main__': main()
