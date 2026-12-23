"""The wrecked German field gun of mg_trenchwarfare (wreck_fieldgun): a 7.7 cm Feldkanone 96 n.A., life size, abandoned after a shell burst on its right:
right wheel torn open, gun settled to that side, shield holed and bent, breech left open. Muzzle +x, origin on the ground near the axle.
Outline measured from the side elevation in Bulgarian Artillery (design/trench_guns/README.md). Built with tw_gunkit / tw_gunmat.
AI-generated (Claude) for skink52, 22 Dec 2026.
"""
import math
import numpy as np
import geo
import tw_gunkit as G
import tw_gunmat as M
from p_mortars import frame3, wheel4, spec, cube

NAMES = ['wreck_fieldgun']
R = 27.2                                   # wheel, 1.36 m
AX = 5.0                                   # the axle's x: the old collision hull has it there
TW = 30.6                                  # half the track, 1.53 m
ROLL = 3.6                                 # degrees the gun leans to its right
cs = lambda a: (math.cos(math.radians(a)), math.sin(math.radians(a)))


def wheel(k, broken=False):
    """wooden wheel round the y axis at the origin, outside = +y: nave with bronze flanges, 12 spokes in shoes, six felloes, steel tyre"""
    gap = (58.0, 134.0) if broken else None
    pr = [(-1.45, R - 3.0), (-1.45, R - 0.55), (1.45, R - 0.55), (1.45, R - 3.0), (1.25, R - 3.2), (-1.25, R - 3.2), (-1.45, R - 3.0)]; ty = [(-1.5, R - 0.6), (-1.5, R - 0.12), (-1.35, R), (1.35, R), (1.5, R - 0.12), (1.5, R - 0.6)]
    f = lambda a: 90 - a          # turn's angle runs from z to x about y
    arcs = [(0, 360)] if not broken else [(f(gap[0]), f(gap[1]) + 360)]
    for a0, a1 in arcs:
        k.turn(pr, 'wheel', 62, axis='y', a0=a0, a1=a1, sa=40)
        with k.use(wear=1.6, rust=0.9): k.turn(ty, 'tyre', 62, axis='y', a0=a0, a1=a1, sa=50)
    for i in range(6):          # felloe joints with their plates
        a = 15 + 60 * i
        if broken and gap[0] - 4 < a < gap[1] + 4: continue
        c, s = cs(a)
        with k.at((0, 0, 0), geo.rot('y', -a)), k.inst('joint'): k.box(R - 3.1, 1.4, -1.6, R - 0.7, 1.6, 1.6, 'dark', bev=0.05); riv(k, (R - 1.9, 1.6, 0.9), (0, 1, 0), mat='iron'); riv(k, (R - 1.9, 1.6, -0.9), (0, 1, 0), mat='iron')
    rg = np.random.RandomState(5)
    for i in range(12):
        a = 30 * i; L = R - 3.1; cut = broken and gap[0] - 6 < a < gap[1] + 6; bent = 0
        if cut: L = 4.6 + (13.5, 7.5, 16.5)[i % 3]
        with k.at((0, -0.35, 0), geo.rot('y', -a)), k.use(gx=cs(a)[0], gy=0, gz=cs(a)[1], seed=i + (40 if broken else 0)):
            sec = [(1.15 * math.cos(t), 0.8 * math.sin(t)) for t in np.radians(np.arange(0, 360, 60))]          # oval spoke, thin at mid length
            pts = [(3.6, 0, 0), (L * 0.55, 0.12, 0), (L, 0.3, 0)]
            k.pipe(pts, 1, 'wheel', steps=1, sec=sec, up=(0, 1, 0), scale=(1.12, 0.92, 1.0), sa=80)
            if cut:
                for q in range(6):          # torn end: flat slivers of uneven length round the stump
                    c, s = cs(60 * q + 20); g = rg.uniform(0.8, 4.2); k.pipe([(L - 1.0, 0.3 + 0.55 * s, 0.75 * c), (L + g * 0.5, 0.3 + 0.55 * s + rg.uniform(-0.15, 0.15), 0.75 * c), (L + g, 0.3 + 0.7 * s + rg.uniform(-0.4, 0.4), 0.9 * c + rg.uniform(-0.4, 0.4))], 0.3, 'splint', steps=1, sec=G.rect(-0.38, -0.14, 0.38, 0.14), up=(0, c, -s), scale=(1, 0.8, 0.12), upto=1)
            else:
                with k.inst('shoe'): k.pipe([(R - 5.4, 0.28, 0), (R - 3.0, 0.32, 0)], 1, 'dark', steps=1, sec=[(1.25 * math.cos(t), 0.95 * math.sin(t)) for t in np.radians(np.arange(0, 360, 60))], up=(0, 1, 0), sa=80)
    if broken:          # the tyre sprung off over the gap
        t = [(R * cs(a)[0] * f_, o, R * cs(a)[1] * f_) for a, f_, o in ((134.2, 0.989, 0), (127, 1.012, 0.2), (118, 1.07, 0.9), (108, 1.11, 2.2), (100, 1.10, 3.8))]
        with k.use(rust=1.0): k.pipe(t, 0.5, 'tyre', steps=2, sec=G.rect(-1.5, -0.28, 1.5, 0.28), up=(0, 1, 0))
        for a0, d in ((gap[0], 1), (gap[1], -1)):
            for q in range(4): c, s = cs(a0 + d * 0.3); c1, s1 = cs(a0 + d * (3.5 + 3 * (q % 2))); r_ = R - 2.6 + 0.55 * q; k.pipe([(r_ * c, -0.9 + 0.6 * q, r_ * s), (r_ * c1, -0.9 + 0.55 * q, r_ * s1)], 0.5, 'splint', steps=1, sec=G.rect(-0.45, -0.2, 0.45, 0.2), up=(0, 1, 0), scale=(1, 0.15), upto=1)
            with k.at((0, 0, 0), geo.rot('y', -a0)): k.box(R - 3.1, -1.4, -0.12, R - 0.6, 1.4, 0.12, 'splint', bev=0.02, axis='z')
    # nave: flanges with bolts, hub, dust cap with its pin
    with k.use(wear=1.3): k.turn([(-3.6, 2.0), (-3.6, 2.9), (-3.2, 3.1), (-1.5, 3.3), (-1.3, 5.3), (-0.9, 5.45), (0.75, 5.45), (1.05, 5.2), (1.25, 3.5), (2.6, 3.1), (4.2, 2.9), (4.5, 2.7), (4.6, 2.3), (6.0, 2.2), (6.3, 1.9), (6.3, 0)], 'feld', 26, axis='y')
    for i in range(6): c, s = cs(60 * i + 15); k.bolt((4.55 * c, 1.08, 4.55 * s), (0, 1, 0), r=0.42, h=0.42, mat='iron')
    k.rod((0.0, 5.3, -2.9), (0.0, 5.3, 2.9), 0.36, 'steel', n=8, bev=0.06)


def torn(pts):
    """ragged outlines of splinter holes (y, z, radius)"""
    rg = np.random.RandomState(4); n = 7; return [[(y + r * f * cs(q)[0], z + r * f * cs(q)[1]) for q, f in zip(np.arange(n) * 360 / n + rg.uniform(-14, 14, n), rg.uniform(0.7, 1.1, n))] for y, z, r in pts]


def holes(k, pts, th=0.2):
    """the bent petals round the holes torn(pts) in a plate lying in x = 0: they stand proud on the far side"""
    rg = np.random.RandomState(3)
    for p, (y, z, r) in zip(torn(pts), pts):
        n = len(p)
        for i in range(n):
            q0, q1 = np.array(p[i]), np.array(p[(i + 1) % n]); m = (q0 + q1) / 2; o = m - [y, z]; o = o / np.linalg.norm(o); t = m + o * r * 0.25; pc = G.Piece(); c = pc.chart(r, r * 0.6, 'steel')
            V = [(-th, *q0), (-th, *q1), (-th - r * rg.uniform(0.35, 0.8), *t)]; pc.put(V + V, [(0, 0), (1, 0), (0.5, 1)] * 2, [(0, 1, 2), (3, 5, 4)], c, 20.0); k.emit(pc, 0)


def riv(k, p, d, r=0.36, h=0.26, mat='feld'):
    """a cheap rivet head for the long rows: a low five-sided cone frustum"""
    with k.at(p, geo.look_frame(d)): k.turn([(-0.02, r), (h, r * 0.62), (h, 0)], mat, 6, upto=0, share=('riv', mat, r), sa=80)


def gun(k):
    k.par = dict(mud=13.0, smear=0.75, wear=1.6, rust=0.55); k.q = 0.74
    S1 = np.array([AX, 0, 0]); Rr = geo.rot('x', ROLL); piv = np.array([0, TW, 0])
    with k.at(S1 + piv - Rr @ piv + [0, 0, -0.6], Rr):
        for s in (1, -1):
            with k.at((0, s * TW, R), np.diag([1.0, float(s), 1.0])):
                with k.at((0, 0, 0), geo.rot('y', 11 if s > 0 else 0)), k.use(mud=19.0): wheel(k, s < 0)
        # axle and the pivot bracket under the cradle
        k.turn([(-27.6, 0), (-27.6, 1.5), (-26, 1.75), (-9, 2.0), (-8.6, 2.9), (8.6, 2.9), (9, 2.0), (26, 1.75), (27.6, 1.5), (27.6, 0)], 'feld', 18, axis='y', c=(0, 0, R))
        k.box(-6.5, -4.4, 23.0, 7.0, 4.4, 27.5, 'feld', bev=0.3, corner=0.6); k.turn([(26.5, 4.3), (28.2, 4.2), (28.4, 3.7), (30.2, 3.6)], 'dark', 22, axis='z', c=(-1.0, 0, 0))
        trail(k); shield(k); seats(k)
        # ---- cradle and barrel at two degrees of elevation
        with k.at((-1.0, 0, 33.0), geo.rot('y', -2.2)):
            O = 1.0          # local x of the axle
            with k.use(mud=6): cradle(k, O)
            with k.use(mud=6): barrel(k, O)


def trail(k):
    side = [(8.0, 29.5), (8.6, 25.0), (1.0, 20.0), (-5.0, 16.5), (-27.0, 9.6), (-92.0, 0.3), (-101.0, 0.0), (-103.5, 1.5), (-103.0, 4.4), (-66.0, 12.4), (-33.0, 19.3), (-20.0, 22.6), (-7.0, 29.5)]
    for s in (-1, 1):
        k.ext(G.rounded(side, [1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1], 1), s * 4.9 - 0.18, s * 4.9 + 0.18, 'feld', 'y', bev=0.08, sa=35)
        with k.use(td=0.8):          # flanges along the edges, riveted
            k.pipe([(-32.0, s * 5.35, 18.9), (-66.0, s * 5.35, 11.9), (-102.0, s * 5.35, 4.0)], 1, 'feld', steps=1, sec=G.rect(-0.45, -0.16, 0.45, 0.16), up=(0, 0, 1)); k.pipe([(-27.0, s * 5.35, 10.2), (-92.0, s * 5.35, 0.9)], 1, 'feld', steps=1, sec=G.rect(-0.45, -0.16, 0.45, 0.16), up=(0, 0, 1))
        for i in range(15):
            x = -34.0 - 4.7 * i; riv(k, (x, s * 5.08, 18.0 + (x + 34) * 0.2135), (0, s, 0), r=0.36, h=0.26, mat='feld')
        for i in range(9): riv(k, (-30.0 - 7.6 * i, s * 5.08, 11.6 - 7.6 * i * 0.143), (0, s, 0), r=0.36, h=0.26, mat='feld')
    # top plates: elevating gear box, tool box with its lid, open stretch, tail plate; bottom plate
    ang = math.degrees(math.atan2(19.0 - 4.6, 70.0))
    def top(x0, x1, h=0.18, y=4.75, m='feld', lift=0.0, **kw):
        with k.at((-33.0, 0, 19.15 + lift), geo.rot('y', -ang)): k.box(x1 + 33.0, -y, -h, x0 + 33.0, y, h, m, bev=0.06, axis='z', corner=0.3, **kw)
    top(-32.0, -50.5); top(-51.0, -77.0, lift=0.12); top(-93.0, -103.0)
    top(-52.5, -55.0, h=0.4, y=0.9, m='dark', lift=0.35)
    with k.at(): k.ext([(-27.0, 9.75), (-92.0, 0.45), (-92.0, 0.15), (-27.0, 9.45)], -4.8, 4.8, 'feld', 'y', bev=0)
    nx, ny = 9, 4; pc = G.Piece(); c = pc.chart(17, 9.6, 'plate'); rg = np.random.RandomState(8); V = []; T = []          # the open stretch has filled with mud
    for i in range(nx + 1):
        for j in range(ny + 1): V.append((-93.1 + 16.4 * i / nx, -4.75 + 9.5 * j / ny, 3.7 + 1.9 * i / nx + rg.uniform(-0.45, 0.45) + 0.6 * (abs(j - 2) == 2))); T.append((i / nx, j / ny))
    q = lambda i, j: i * (ny + 1) + j; pc.put(V, T, [f for i in range(nx) for j in range(ny) for f in ((q(i, j), q(i + 1, j), q(i + 1, j + 1)), (q(i, j), q(i + 1, j + 1), q(i, j + 1)))], c, 80.0)
    with k.use(mud=60.0, smear=2.0): k.emit(pc, 2)
    k.box(-93.2, -4.7, 0.8, -92.6, 4.7, 6.2, 'feld', bev=0.05); k.box(-77.4, -4.7, 1.8, -76.8, 4.7, 9.6, 'feld', bev=0.05)
    # spade, dug in: wide blade, top flange, three gussets
    with k.at((-101.0, 0, 1.6), geo.rot('y', 22)):
        k.box(-1.2, -12.5, -7.0, -0.7, 12.5, 1.0, 'feld', bev=0.08, corner=0.8, axis='x'); k.box(-1.2, -12.6, 0.8, 2.6, 12.6, 1.2, 'feld', bev=0.1, axis='z', corner=0.6)
        for y in (-7.6, 7.6): k.ext([(-0.8, 0.9), (2.3, 0.9), (-0.8, -5.0)], y - 0.2, y + 0.2, 'feld', 'y', bev=0.06)
        for y in (-10.4, -5.0, 5.0, 10.4): k.bolt((-1.2, y, -1.8), (-1, 0, 0), r=0.55, h=0.4, mat='iron', kind='rivet')
    # lunette, handles, pointing lever
    k.box(-106.5, -1.6, 2.6, -99.0, 1.6, 3.8, 'dark', bev=0.2, corner=0.4)
    with k.at((-109.0, 0, 3.2)): k.torus(2.4, 0.8, 'dark', axis='z', n=20)
    for s in (-1, 1): k.pipe([(-84.0, s * 5.1, 6.6), (-84.6, s * 8.2, 7.4), (-88.0, s * 9.2, 7.2), (-94.0, s * 9.4, 6.0), (-97.4, s * 8.6, 5.0), (-98.0, s * 5.1, 4.4)], 0.55, 'dark', steps=2, n=8)
    k.box(-97.0, -2.0, 5.0, -91.0, 2.0, 6.0, 'dark', bev=0.15)
    for y in (-1.5, 1.5): k.ext(G.rounded([(-96.0, 5.8), (-92.0, 5.8), (-93.0, 9.6), (-95.0, 9.6)], [0, 0, 0.9, 0.9], 2), y - 0.3, y + 0.3, 'dark', 'y', bev=0.08)
    k.rod((-94.0, -2.2, 8.4), (-94.0, 2.2, 8.4), 0.5, 'steel', n=9, bev=0.08)
    with k.use(mud=9, smear=0.9, hand=0.7): k.pipe([(-93.0, 0, 8.1), (-98.0, 0.2, 9.6), (-110.0, 1.0, 14.2), (-114.0, 1.3, 15.4), (-123.5, 1.8, 16.2)], 0.95, 'feld', steps=2, n=10, scale=(1.0, 1.0, 0.95, 1.0, 1.05))


def cradle(k, O):
    X0, X1 = 52.5, -36.5
    k.ext(G.rounded([(-3.9, -4.0), (3.9, -4.0), (4.2, 1.6), (5.2, 1.7), (5.2, 2.3), (-5.2, 2.3), (-5.2, 1.7), (-4.2, 1.6)], [0.9, 0.9, 0, 0.2, 0.2, 0.2, 0.2, 0], 2), X1, X0, 'feld', 'x', bev=0.15)
    for s in (-1, 1):
        for i in range(15): riv(k, (X0 - 4.5 - i * 5.8, s * 4.05, 0.3), (0, s, 0.0), r=0.36, h=0.26, mat='feld')
        for x0, x1 in ((23, 17), (-6, -11)): k.box(x1, s * 4.0, -3.2, x0, s * 4.6, 1.5, 'feld', bev=0.12, corner=0.4)
    # front cap with its bolted cover, rear cylinder cap
    k.box(X0, -4.6, -4.4, X0 + 1.4, 4.6, 2.6, 'feld', bev=0.25, corner=0.9, axis='x'); k.turn([(X0 + 1.4, 2.6), (X0 + 2.4, 2.5), (X0 + 2.7, 2.2), (X0 + 2.7, 1.5)], 'dark', 18, c=(0, 0, -0.8)); k.ext(G.ring(1.6, 6), X0 + 2.6, X0 + 4.6, 'steel', 'x', bev=0.2)
    k.turn([(X1 - 2.2, 0), (X1 - 2.2, 2.4), (X1 - 1.9, 2.7), (X1, 2.8)], 'dark', 18, c=(0, 0, -0.9)); k.ext(G.ring(1.1, 6), X1 - 3.0, X1 - 2.1, 'steel', 'x', bev=0.15)
    # travelling clamp on the shield side, elevating arc and the two hand wheels on the left, guard loop, sight post
    with k.use(smear=0.6): k.box(-14, -3.2, -9.5, -4, 3.2, -3.8, 'feld', bev=0.3, corner=0.8)
    k.pipe([(-26.0, 2.6, -3.6), (-24.6, 2.6, -8.6), (-20.4, 2.6, -12.0)], 1, 'dark', steps=3, sec=G.rect(-0.6, -0.9, 0.6, 0.9), up=(0, 1, 0))
    k.box(-29.0, 4.2, -11.5, -22.6, 8.2, -5.2, 'feld', bev=0.35, corner=1.0); k.rod((-25.8, 8.0, -7.6), (-25.8, 11.6, -7.6), 0.65, 'steel', n=10)
    with k.at((-25.8, 11.4, -7.6), geo.rot('z', 90)), k.use(hand=0.7): wheel4(k, 3.6)
    k.rod((-27.2, 7.4, -6.0), (-29.2, 10.2, -0.4), 0.6, 'steel', n=10)
    with k.at((-29.2, 10.2, -0.4), frame3((-0.30, 0.42, 0.84), (1, 0, 0))), k.use(hand=0.7): wheel4(k, 3.9)
    with k.use(hand=0.5): k.pipe([(X1 + 1.0, 5.2, 0.4), (X1 - 4.0, 6.4, 0.4), (X1 - 10.6, 6.7, 0.6), (X1 - 11.4, 6.7, 1.4), (X1 - 11.4, 6.7, 6.6), (X1 - 10.6, 6.7, 7.4), (X1 - 3.0, 6.5, 7.6), (X1 - 1.8, 6.4, 6.8), (X1 - 1.8, 6.3, 0.6)], 0.62, 'dark', steps=1, n=8)
    k.box(X1 + 3.0, 5.0, -2.8, X1 + 7.4, 7.0, 1.4, 'feld', bev=0.2, corner=0.4); k.rod((X1 + 5.2, 6.4, 0.8), (X1 + 5.2, 6.4, 12.2), 0.75, 'steel', n=10)
    k.box(X1 + 3.8, 5.6, 7.0, X1 + 7.0, 7.4, 9.4, 'brass', bev=0.2, corner=0.4); k.box(X1 + 3.2, 5.7, 12.0, X1 + 7.4, 7.1, 12.8, 'steel', bev=0.12)
    for x in (3.4, 7.2): k.box(X1 + x - 0.3, 5.7, 12.6, X1 + x + 0.3, 7.1, 15.0, 'steel', bev=0.08)          # the fork of the panoramic sight: the sight itself has been taken away


def barrel(k, O):
    b = 7.2          # bore axis above the cradle's origin
    mz = 59.2; C = (0, 0, b); r0 = 1.54
    with k.use(smear=0.35, wear=1.5):
        k.turn([(mz - 21.0, 4.1), (mz - 15.2, 4.2), (mz - 14.9, 4.45), (mz - 5.7, 4.42), (mz - 5.3, 4.2), (mz - 5.0, 3.3), (mz - 0.5, 3.25), (mz, 2.9), (mz, 1.7), (mz - 0.25, r0)], 'feld', 30, c=C)
        k.turn([(-24.0, 4.75), (12.0, 4.65), (12.4, 4.3), (mz - 21.0, 4.1)], 'feld', 30, c=C)
        with k.use(soot=0.6): k.turn([(mz - 0.25, r0), (mz - 5.0, r0)], 'bore', 20, c=C)
        with k.use(soot=0.95, td=0.5): k.turn([(mz - 5.0, r0), (mz - 20, r0), (mz - 20, 0)], 'bore', 20, c=C)
        # sliding claws on the cradle rails, retaining straps
        for x in (30.0, -8.0): k.box(x - 4.5, -4.9, 2.35, x + 4.5, 4.9, 4.6, 'feld', bev=0.2, corner=0.4); k.turn([(x - 1.6, 4.4), (x - 1.6, 5.1), (x + 1.6, 5.1), (x + 1.6, 4.4)], 'dark', 28, c=C)
        # breech ring: a block bored for the round, cut across for the wedge
        x0, x1, h = -38.6, -24.0, 5.6
        out = [tuple(q) for q in G.rounded([(-6.0, b - h + 1.2), (6.0, b - h + 1.2), (6.0, b + h), (-6.0, b + h)], [0.8, 0.8, 2.2, 2.2], 3)]; rh = 2.35; cir = [(rh * cs(a)[0], b + rh * cs(a)[1]) for a in np.linspace(-90.4, -449.6, 21)]
        # keyhole: the outline is opened under the hole, a slit too thin to see
        xm = x0 + 5.0; arc = [(rh * cs(a)[0], b + rh * cs(a)[1]) for a in np.linspace(90, -90, 9)]
        with k.use(wear=0.8), k.fine(0.0 if k.lod < 2 else 9):
            k.ext([(0.02, b - h + 1.2)] + [q for q in out if q[0] > 0] + [q for q in out if q[0] < 0 and q[1] > b] + [q for q in out if q[0] < 0 and q[1] < b] + [(-0.02, b - h + 1.2)] + cir, xm, x1 + 0.2, 'feld', 'x', bev=0, sa=40, lo=out)
        with k.use(wear=0.8): k.ext([q for q in out if q[0] < 0 and q[1] < b] + [q for q in out if q[0] > 0] + [q for q in out if q[0] < 0 and q[1] > b] + [(-6.0, b + rh)] + arc + [(-6.0, b - rh)], x0, xm + 0.02, 'feld', 'x', bev=0.12, sa=40)
        k.turn([(xm - 0.12, rh - 0.08), (xm - 0.12, rh + 0.9), (xm + 0.1, rh + 1.0)], 'steel', 24, c=C)
        with k.use(soot=0.5): k.turn([(xm + 3.5, rh - 0.12), (xm - 0.12, rh - 0.08)], 'bore', 20, c=C)
        with k.use(soot=0.9): k.turn([(xm + 9.0, 0), (xm + 9.0, 1.8), (xm + 3.5, rh - 0.12)], 'bore', 20, c=C)
        for z in (b + 4.6, b - 3.6): 
            for y in (-3.6, 3.6): k.bolt((x0, y, z), (-1, 0, 0), r=0.5, h=0.14, mat='steel', kind='slot')
    # the wedge, drawn out to the right and left there, with its crank
    with k.use(wear=1.2, smear=0.3): k.box(-35.0, -13.2, b - 2.4, -30.4, -5.6, b + 2.8, 'steel', bev=0.25, corner=0.5); k.rod((-32.7, -10.8, b + 2.7), (-32.7, -10.8, b + 3.8), 1.3, 'dark', n=14, bev=0.15); k.pipe([(-32.7, -10.8, b + 3.6), (-34.6, -11.6, b + 4.2), (-37.2, -12.6, b + 4.4)], 0.6, 'dark', steps=2, n=8); k.turn([(-1.0, 0), (-0.9, 0.7), (0, 1.0), (0.9, 0.7), (1.0, 0)], 'dark', 12, axis='z', c=(-37.6, -12.7, b + 5.0))


def shield(k):
    """middle plate with the barrel port, folding top plate with its notch and hatches, hinged apron; rake as in the drawing"""
    z0, z1 = 17.4, 54.0; rk = math.degrees(math.atan2(7.2, 36.6)); T_ = 0.2
    with k.at((-6.3, 0, z0), geo.rot('y', -rk)), k.use(rust=0.8, sx=AX - 6, sy=-26.0, sz=40.0, sr=26.0):
        H = 37.3; w = 22.0
        arch = [(5.6 * cs(a)[0], 26.6 + 5.6 * cs(a)[1]) for a in np.linspace(180, 0, 9)]
        hs = [(-17.5, 21.0, 1.6), (-12.0, 30.5, 1.0), (-19.0, 32.0, 1.1), (-10.6, 13.0, 1.2), (9.0, 34.4, 0.7), (16.6, 9.5, 0.8)]; port = [(11.6, 24.5), (16.0, 24.5), (16.0, 31.0), (11.6, 31.0)]
        # torn corner low on the right (-y)
        outer = [(-22.0, 9.5), (-20.2, 11.0), (-18.9, 8.2), (-17.4, 7.6), (-16.8, 4.6), (-14.6, 3.8), (-14.9, 0.2), (-5.6, 0.0)] + arch + [(5.6, 0.0), (w, 0.0), (w, H), (-w, H)]
        with k.fine(0.0 if k.lod < 2 else 9): k.ext(G.pierced(outer, [port] + torn(hs)), -T_, T_, 'feld', 'x', bev=0, sa=30, lo=outer)
        k.pipe([(0, -5.9, 2.0), (0, -5.9, 26.6)] + [(0, 5.9 * cs(a)[0], 26.6 + 5.9 * cs(a)[1]) for a in np.linspace(168, 12, 7)] + [(0, 5.9, 26.6), (0, 5.9, 2.0)], 1, 'dark', steps=1, sec=G.rect(-0.45, -0.4, 0.45, 0.4), up=(1, 0, 0))          # bead round the port
        for s in (-1, 1):
            for i in range(8 if s > 0 else 6): riv(k, (-T_, s * 21.0, H - 2.5 - 4.6 * i), (-1, 0, 0), r=0.34, h=0.24, mat='feld'); riv(k, (T_, s * 21.0, H - 2.5 - 4.6 * i), (1, 0, 0), r=0.34, h=0.24, mat='feld')
            k.pipe([(-0.5, s * 9.0, H - 1.0), (-0.5, s * 9.2, 27.0), (-0.5, s * 11.4, 18.0), (-0.5, s * 11.2, 4.0)], 1, 'feld', steps=3, sec=G.rect(-0.7, -0.28, 0.7, 0.28), up=(1, 0, 0))          # stiffening ribs behind
            k.rod((0.2, s * 17.0, 26.0), (9.6, s * 17.8, 11.0), 0.55, 'dark', n=8)
        # sighting port left, open flap below it; spare holders
        with k.at((0.4, 13.8, 24.2), geo.rot('y', 28)): k.box(-0.15, -2.6, -6.6, 0.15, 2.6, 0, 'feld', bev=0.05, axis='x', corner=0.4)
        for y in (-15.5, 17.6): k.box(-1.1, y - 1.2, 14.0, -T_, y + 1.2, 15.2, 'dark', bev=0.1); k.box(-1.1, y - 1.2, 29.0, -T_, y + 1.2, 30.2, 'dark', bev=0.1)
        holes(k, hs)
        # top plate: left half stands, right half beaten back by the burst
        HT = 13.6; no = [(4.6 * cs(a)[0], 9.8 + 4.6 * cs(a)[1]) for a in np.linspace(0, -90, 6)]; tear = [(0.0, 5.2), (0.9, 4.1), (-0.5, 3.3), (0.7, 2.2), (-0.8, 1.3), (0.3, -0.5)]
        up = {1: [(4.6, HT), (21.3, HT), (21.8, -0.5)] + tear[::-1] + no[::-1][1:], -1: [(-4.6, HT), (-21.3, HT), (-21.9, 2.0), (-20.6, 1.4), (-21.0, -0.5)] + [(y - 0.12, z) for y, z in tear[::-1]] + [(-y, z) for y, z in no[::-1][1:]]}
        hr = [(-10.5, 8.6, 1.0), (-17.0, 3.4, 1.2)]
        for s, a, tw in ((1, 0, 0), (-1, -31, 7)):
            with k.at((0.25, 0, H + 0.1), geo.rot('y', a) @ geo.rot('z', tw)):
                with k.fine(0.0 if k.lod < 2 else 9): k.ext(up[s] if s > 0 else G.pierced(up[s], torn(hr)), -T_, T_, 'feld', 'x', bev=0, sa=30, lo=up[s])
                brd = [(7.4, 5.2), (20.0, 5.2), (20.0, 12.4), (7.4, 12.4)] if s < 0 else [(12.6, 5.2), (20.0, 5.2), (20.0, 12.4), (7.4, 12.4), (7.4, 10.0), (12.6, 10.0)]          # range-table boards of canvas under a riveted frame
                if s > 0: k.ext(brd, -T_ - 0.25, -T_, 'board', 'x', bev=0.05); k.ext([(y * 1.0 + (0.7 if y > 13 else -0.7), z + (0.7 if z > 9 else -0.7)) for y, z in brd], -T_ - 0.12, -T_ + 0.01, 'dark', 'x', bev=0.03)
                else: k.ext([(-19.6, 6.4), (-13.2, 5.6), (-12.4, 9.8), (-13.6, 12.4), (-19.8, 12.2)], -T_ - 0.25, -T_, 'board', 'x', bev=0.05); k.ext([(-20.7, 5.0), (-7.0, 5.0), (-7.0, 13.0), (-20.7, 13.0)], -T_ - 0.1, -T_ + 0.01, 'dark', 'x', bev=0.03, upto=-1)
                for y, z in ((8.0, 12.8), (14.0, 12.8), (20.6, 12.8), (20.6, 5.0), (13.4, 4.7)): riv(k, (-T_, s * y, z), (-1, 0, 0), mat='iron')
                for y in (6.5, 18.5): k.box(-0.7, s * y - 1.2, -1.5, -T_, s * y + 1.2, 1.6, 'dark', bev=0.08); k.rod((-0.65, s * y - 1.3, -0.1), (-0.65, s * y + 1.3, -0.1), 0.42, 'steel', n=8)
                if s < 0: holes(k, hr)
        k.box(-1.3, -1.0, H - 2.0, -T_, 1.0, H + 3.2, 'dark', bev=0.12); k.rod((-1.6, 0, H + 1.6), (-3.4, 0, H + 1.6), 0.4, 'steel', n=8)          # its catch
    # apron, hanging askew from one hinge chain
    with k.at((-6.3, 0, z0 - 0.4), geo.rot('y', 9) @ geo.rot('x', -2.0)), k.use(smear=0.9, rust=1.0):
        k.ext([(-21.0, -11.6), (21.0, -11.6), (21.0, 0), (6.0, 0), (6.0, -1.8), (-6.0, -1.8), (-6.0, 0), (-21.0, 0)], -T_, T_, 'feld', 'x', bev=0.06)
        for y in (-18, -9, 9, 18): k.rod((0, y - 1.6, 0.1), (0, y + 1.6, 0.1), 0.5, 'dark', n=8, bev=0.08)
        for i in range(8): riv(k, (-T_, -18.5 + 5.3 * i, -10.6), (-1, 0, 0), r=0.32, h=0.22, mat='feld')


def seats(k):
    """axle seats and foot rests in front of the shield (the right one gone but for its straps), layer's and loader's seats, brake shoes"""
    for s in (1, -1):
        for y in (9.5, 19.5):
            k.box(-1.4, s * y - 0.9, 28.0, 3.2, s * y + 0.9, 32.3, 'feld', bev=0.15); k.turn([(-1.1, 1.9), (-1.1, 2.35), (1.1, 2.35), (1.1, 1.9)], 'dark', 16, axis='y', c=(0, s * y, R), upto=1)
            k.pipe([(2.0, s * y, 32.2), (13.5, s * y, 32.0), (15.4, s * y, 30.6), (14.4, s * y, 25.0), (16.8, s * y, 17.0), (20.5, s * y, 12.6)] if s > 0 or y < 10 else [(2.0, s * y, 32.2), (9.0, s * y, 31.6), (12.4, s * y - 1.0, 34.6), (13.8, s * y - 3.0, 38.4)], 1, 'feld', steps=2, sec=G.rect(-0.75, -0.2, 0.75, 0.2), up=(0.3, 0, 1))
        if s > 0:
            k.box(2.5, 8.0, 32.2, 14.4, 21.0, 32.7, 'feld', bev=0.1, axis='z', corner=0.8); k.box(3.0, 8.4, 32.7, 13.8, 20.6, 33.9, 'leather', bev=0.5, axis='z', corner=1.0); k.box(18.6, 8.6, 12.0, 23.2, 20.4, 12.5, 'feld', bev=0.1, axis='z', corner=1.6)
            k.pipe([(3.0, 21.4, 32.6), (3.6, 21.8, 40.0), (6.0, 21.9, 43.4), (11.0, 21.6, 43.6), (13.0, 21.4, 41.0), (13.2, 21.4, 32.6)], 0.5, 'dark', steps=2, n=8)
        # brake: bar from the trail to a block at the wheel
        k.pipe([(-16.0, s * 5.0, 17.0), (-21.0, s * 13.0, 17.6), (-26.0, s * 24.0, 18.2), (-26.4, s * 30.0, 18.4)], 1, 'dark', steps=2, sec=G.rect(-0.4, -1.0, 0.4, 1.0), up=(0, 0, 1))
        with k.at((-24.6, s * TW, 16.6), geo.rot('y', -24)): k.box(-1.6, -1.7, -3.4, 0.4, 1.7, 3.4, 'dark', bev=0.25, corner=0.4)
        # crew seats on braced arms: left stands, right knocked down
        with k.at((-38.0, s * 5.0, 14.5), geo.rot('x', 0 if s > 0 else 24)):
            for x in (-3.4, 3.4): k.pipe([(x, 0, 0), (x * 0.5, s * 6.0, 3.0), (x * 0.3, s * 11.5, 5.4)], 1, 'feld', steps=1, sec=G.rect(-0.6, -0.2, 0.6, 0.2), up=(0, 0, 1))
            k.rod((0, s * 11.6, 1.0), (0, s * 11.6, 5.6), 0.8, 'dark', n=10); k.turn([(5.2, 0), (5.2, 2.0), (5.5, 5.0), (6.3, 6.0), (6.6, 5.9), (6.2, 4.6), (5.8, 2.4), (5.75, 0)], 'feld', 20, axis='z', c=(0, s * 11.6, 0))


def specs(only=None):
    hulls = [cube(-12, -36, 0, 22, 36, 70), cube(-124, -9, 0, -10, 9, 30), cube(-36, -5, 34, 67, 5, 50)]
    return {'wreck_fieldgun': spec(gun, 2048, [], 0.0, hulls, [
        ('behind the breech, left', (-78, 34, 64), (-26, 2, 38), 50, 'cloud'), ('breech and gear', (-66, 26, 60), (-28, 2, 36), 40, 'sun'),
        ('shell-torn right wheel', (-6, -96, 64), (2, -26, 34), 50, 'sun'), ('front', (118, 46, 64), (14, 0, 36), 44, 'cloud'),
        ('trail and spade', (-128, 52, 64), (-88, 0, 6), 46, 'cloud'), ('left wheel, seats', (70, 70, 60), (6, 16, 32), 46, 'sun')], drop=(0.0, 1.9, 5.5, 17.0, 1.6))}
