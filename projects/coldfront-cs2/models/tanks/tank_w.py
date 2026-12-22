"""cf_tank_w: the West's tank of mg_coldfront (Leopard 1A5 class), finished model. Every part function works in its own frame: hull and gear in the
hull's (origin on the ground, middle of the 300 x 146 box), turret at the ring centre, barrel at the trunnion, roof_mg at its pivot.
Real sizes and how they were fitted: DIMENSIONS.md. Kit: tankkit.py, KIT.md; shapes and materials that only this tank has are at the top and the
bottom of this file. +x forward, +y left. Rendered with our own renderer only. AI-generated (Claude) for skink52.
"""
import numpy as np
import tankkit as K
import tankmat as M
from tankkit import rect, ring, rounded, R, S
from noise import smoothstep

NAME, SIDE = 'cf_tank_w', 'w'
MG = (11.0, 18.0, 116.0)                                       # roof gun's pivot in the hull's frame; loader's hatch, left
HATCH = (-14.0, 18.0)                                          # centre of the open hatch in the turret's frame
ROOF = 41.5                                                    # turret roof above the ring (103.5 above the ground)

# running gear, left side: 7 dual wheels, 4 return rollers, idler in front, 11-tooth sprocket behind; belt 84 links of 550 mm
TW, TY = 24.0, 58.5                                            # belt width and centre
WR, WZ, WX = 14.0, 18.1, [92.0 - 29.9 * i for i in range(7)]    # road wheels: radius, axle height, axles
ROLL = [(70.0, 39.9), (24.0, 39.9), (-24.0, 39.9), (-70.0, 39.9)]; RR = 3.6
IDLER, IR = (121.5, 31.2), 12.6
SPROCKET, TEETH = (-121.0, 33.2), 11
PR = 11.85                                                     # sprocket's pitch circle: 11 x 6.77 / 2 pi
BELT = K.BeltPath([(*IDLER, IR + 1.5)] + [(*r, RR + 1.5) for r in ROLL] + [(*SPROCKET, PR)] + [(x, WZ, WR + 1.5) for x in WX[::-1]], 84, sag=[0.7, 0.9, 0.9, 0.9, 0.7] + [0] * 8)


# ---------------------------------------------------------------- shapes this tank adds to the kit
class side:
    """`with side(k, s, name):` frame of one side: s = -1 mirrors; with a name both sides share texels"""
    def __init__(q, k, s, name=None): q.a = [k.mirror() if s < 0 else k.at()] + ([k.inst(name)] if name else [])
    def __enter__(q): [c.__enter__() for c in q.a]
    def __exit__(q, *e): [c.__exit__(*e) for c in q.a[::-1]]


def slab(k, x0, y0, x1, y1, z=0.0, h=0.6, mat='paint', bev=0.22, corner=0.0, **kw):
    """plate lying on a surface: 18 triangles, 36 with cut corners"""
    k.ext(rounded(rect(x0, y0, x1, y1), corner, 1) if corner else rect(x0, y0, x1, y1), z - 0.1, z + h, mat, 'z', bev, 0, caps=(0, 1), **kw)


def bx(k, x0, y0, z0, x1, y1, z1, mat='paint', bev=0.2, axis=None, **kw): k.box(x0, y0, z0, x1, y1, z1, mat, bev, 0, axis=axis, **kw)          # box without cut corners: 28 triangles


def grip(k, c, d=(0, 1, 0), w=4.0, h=1.5, up=(0, 0, 1), r=0.26, mat='dark', upto=0):
    """bent grab handle standing on c, w long along d"""
    c, d, u = (np.asarray(v, float) for v in (c, d, up))
    k.pipe([c - d * w / 2 - u * 0.1, c - d * w * 0.46 + u * h, c + d * w * 0.46 + u * h, c + d * w / 2 - u * 0.1], r, mat, 4, steps=1, caps=False, upto=upto)


def stud(k, p, n, r=1.45, h=0.8, mat='paint', upto=0):
    """round shock mount of the spaced armour: a washer with its bolt head printed, 21 triangles"""
    with k.at(p, K.geo.look_frame(n)), k.inst('stud%.1f' % r), k.printed([(h * 0.55, 0, 0)], r * 0.52): k.turn([(-0.2, r), (h * 0.55, r * 0.9), (h * 0.55, 0)], mat, 7, upto=upto)


def eye(k, c, d=(0, 1, 0), size=2.4, up=(0, 0, 1), upto=0):
    """lifting eye standing on c, its hole along d; 56 triangles"""
    z = np.asarray(up, float); y = np.asarray(d, float) / np.linalg.norm(d); x = np.cross(y, z)
    with k.at(c, np.stack([x, y, z], 1)), k.inst('eye%.1f' % size): k.torus(size * 0.72, size * 0.27, 'paint', 'y', (0, 0, size * 0.62), n=7, m=4, upto=upto)


def hook(k, c, yaw=0.0, size=1.0):
    """tow shackle in its lug, along +x"""
    with k.at(c, R('z', yaw)), k.inst('hookw'):
        k.ext([(-0.5, -2.6), (2.6, -2.2), (3.6, -1.2), (3.6, 1.2), (2.6, 2.2), (-0.5, 2.6)], -1.0 * size, 1.0 * size, 'paint', 'y', 0.3, 0, upto=1); k.torus(2.3 * size, 0.62 * size, 'dark', 'z', (4.8, 0, -0.2), n=9, m=4, upto=0)


def lamp(k, c, r, head=True):
    """lamp facing +x: bowl, lens, foot; head = with two guard bars, else the small black-out lamp with a slit"""
    with k.at(c), k.inst('lamp%.1f' % r):
        k.turn([(-2.8, 0), (-2.8, r * 0.35), (-1.6, r * 0.8), (0.4, r), (1.3, r), (1.1, r * 0.86)], 'paint', 12, upto=1); k.turn([(1.1, r * 0.87), (1.1, 0)], 'lens' if head else 'dark', 12, upto=1)
        k.ext(rect(-1.4, -0.7, 0.4, 0.7), -r - 1.2, -r * 0.8, 'paint', 'z', 0, 0, caps=(0, 0), upto=0)
        if head:
            for a in (-0.55, 0.55): k.pipe([(-2.0, a * r * 2.2, -r - 1.2), (2.2, a * r * 2.2, -r * 0.7), (2.2, a * r * 2.1, r * 0.8), (-2.0, a * r * 1.6, r + 0.8)], 0.26, 'paint', 4, steps=1, caps=False, upto=0)
        else: k.ext(rect(-r * 0.55, -0.3, r * 0.55, 0.3), 1.0, 1.35, 'lens', 'x', 0, 0, caps=(0, 1), upto=0)


def tail(k, c, d=(-1, 0, 0), size=(0.8, 3.0, 3.0), mat='red', upto=0):
    """marker lamp: dark body, coloured lens towards d"""
    a, b, h = size
    with k.at(c, K.geo.look_frame(d)): k.ext(rect(-b / 2, -h / 2, b / 2, h / 2), -a, 0.1, 'dark', 'x', 0.15, 0, caps=(0, 1), upto=upto); k.ext(rect(-b / 2 + 0.3, -h / 2 + 0.3, b / 2 - 0.3, h / 2 - 0.3), 0, 0.45, mat, 'x', 0.15, 0, caps=(0, 1), upto=upto)


def roll(k, p0, p1, r, seed=1, straps=2, m=8, mat='canvas', upto=1):
    """rolled tarpaulin between two points: uneven, pinched ends, straps; about 250 triangles"""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); n = np.linalg.norm(p1 - p0); g = np.random.RandomState(seed); th = np.arange(12) * np.pi / 6; a = g.uniform(-1, 1, (m, 3)); L = []
    for i in range(m):
        q = r * (1 + 0.06 * a[i, 0]) * (0.70 if i in (0, m - 1) else 1.0); w = q * (1 + 0.06 * np.sin(2 * th + 3 * a[i, 1]) + 0.04 * np.sin(5 * th + i)); w = np.where(np.sin(th) < -0.6, w * 0.92, w)
        L.append(np.column_stack([w * np.cos(th), w * np.sin(th) + 0.3 * a[i, 2], np.full(12, n * np.clip((i - 0.5) / (m - 2), 0, 1) if 0 < i < m - 1 else n * (i > 0))]))
    F = K.geo.look_frame(p1 - p0)
    with k.at(p0, F[:, [1, 2, 0]]): k.loft(np.array(L), mat, caps=(1, 1), split=2, row_lod=False, upto=upto)
    with k.at(p0, F):
        for i in range(straps): x = n * (i + 0.7) / (straps + 0.4); k.turn([(x - 0.9, r * 0.9), (x - 0.8, r * 1.12), (x + 0.8, r * 1.12), (x + 0.9, r * 0.9)], 'strap', 9, upto=0)


def spare(k, w=24.0, p=6.84):
    """spare track link hung up: body, two pads, end connectors, guide horn; +x along the belt, +z tread; 130 triangles"""
    for e in S:
        k.ext(rect(-p * 0.44, e * w * 0.02, p * 0.44, e * w * 0.44), -1.5, 0.9, 'track', 'z', 0.25, 0, caps=(0, 1), upto=1)
        k.ext(rect(-p * 0.36, e * w * 0.07, p * 0.36, e * w * 0.38), 0.8, 2.6, 'rubber', 'z', 0.35, 0, caps=(0, 1), upto=0)
        k.ext(rect(-p * 0.5, e * w * 0.445, p * 0.25, e * w * 0.5), -1.0, 1.0, 'track', 'z', 0.25, 0, caps=(0, 1), upto=0)


def towcable(k, pts, clamps=(), r=0.62, upto=1):
    """tow cable along pts with a thimble eye at both ends"""
    q = K.smooth_path(pts, 2); k.pipe(pts, r, 'cable', 5, steps=2, caps=False, upto=upto); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    for i, j in ((0, 1), (-1, -2)):
        d = q[i] - q[j]; d /= np.linalg.norm(d)
        with k.at(q[i] + d * 1.7, K.geo.look_frame(d)), k.inst('thimble'): k.torus(1.7, 0.6, 'dark', 'z', n=8, m=3, upto=0)
    for t in clamps:
        c = [np.interp(t * s[-1], s, q[:, i]) for i in range(3)]
        with k.at(c), k.inst('clampw'): k.ext(rect(-0.9, -1.5, 0.9, 1.5), -0.8, 0.95, 'dark', 'z', 0.2, 0, caps=(0, 1), upto=0)


def jacket(k, x0, x1, r, joint, n=20):
    """thermal sleeve in two lengths with a clamp over the joint and a screwed seam along the top"""
    k.turn([(x0, r - 0.6), (x0 + 0.4, r), (x1 - 0.4, r), (x1, r - 0.6)], 'sleeve', n); x = joint
    k.turn([(x - 1.0, r - 0.05), (x - 0.7, r + 0.4), (x + 0.7, r + 0.4), (x + 1.0, r - 0.05)], 'dark', 16, upto=0); k.ext(rect(x - 0.7, -1.0, x + 0.7, 1.0), r, r + 1.3, 'dark', 'z', 0.2, 0, caps=(0, 1), upto=0)
    k.ext(rect(x0 + 1.5, -0.7, x1 - 1.5, 0.7), r - 0.3, r + 0.22, 'sleeve', 'z', 0.12, 0, caps=(0, 1), upto=0)


def peri(k, c, yaw=0.0, w=4.4, h=2.5, d=2.4, upto=1):
    """vision block, cheaper than the kit's: sloped housing with a brow, glass"""
    with k.at(c, R('z', yaw)), k.inst('pw%.1f%.1f' % (w, h)):
        k.ext([(-d / 2, -0.4), (d * 0.42, -0.4), (d * 0.42, h * 0.84), (d * 0.62, h * 0.86), (d * 0.60, h), (0, h), (-d / 2, h * 0.5)], -w / 2, w / 2, 'paint', 'y', 0.18, 0, upto=upto)
        k.box(d * 0.42 - 0.05, -w / 2 + 0.45, 0.25, d * 0.42 + 0.12, w / 2 - 0.45, h * 0.80, 'glass', 0, 0, axis='x', upto=0)


def with_dots(k, pts, f, *a, **kw):
    """f(k, ...) with bolt heads printed at pts"""
    with k.printed(pts, 0.65): f(k, *a, **kw)


def bin_(k, x0, x1, y0=55.0, y1=67.6, z0=49.5, zs=55.2, z1=60.5, latches=2):
    """stowage bin on the fender whose lid follows the sloped hull side; outside = +y"""
    sl = 4.0
    k.ext(rect(y0, z0, y1, zs + 0.2), x0, x1, 'paint', 'x', 0.3, 0, upto=2)
    k.ext([(y0, zs), (y1 + 0.45, zs), (y1 + 0.45, zs + 1.3), (y1 - sl, z1 - 0.1), (y0, z1 + 0.3)], x0 - 0.3, x1 + 0.3, 'paint', 'x', 0.35, 0)
    for i in range(latches):
        x = x0 + (x1 - x0) * (i + 0.5) / latches
        with k.at((x, y1, zs)), k.inst('binlatch'): bx(k, -0.9, -0.1, -2.7, 0.9, 0.95, 0.9, 'dark', 0.15, 'z', upto=0)
    grip(k, ((x0 + x1) / 2, y1 - sl / 2 + 0.3, (zs + 1.3 + z1) / 2), (1, 0, 0), 5.0, 1.3, (0, 0.72, 0.70))


def wheel(k, r=WR, w=5.2, gap=4.4, n=22):
    """dual road wheel round y, outer face at +y: solid tyre, rim flange, dished alloy disc, bolted hub with a flat cap"""
    rim = r - 2.5; yo, yi = (gap + w) / 2, -(gap + w) / 2; o = yo + w / 2; h = w / 2
    ci = lambda q, m, y, f=0.0: [(q * np.cos(2 * np.pi * (i + f) / m), y, q * np.sin(2 * np.pi * (i + f) / m)) for i in range(m)]
    with k.use(wear=0.8): k.turn([(-h, rim), (-h, r - 0.3), (h - 0.8, r), (h, r - 0.9), (h, rim - 0.05)], 'rubber', n, axis='y', c=(0, yo, 0), upto=3)
    k.turn([(-h, rim), (-h, r - 0.2), (h, r - 0.2), (h, rim)], 'rubber', 12, axis='y', c=(0, yi, 0), upto=0)
    with k.printed(ci(rim - 0.95, 20, o - 0.4) + ci(r * 0.385, 10, o - 3.2) + ci(r * 0.15, 6, o - 0.6), 0.5):
        k.turn([(o - 0.03, rim), (o - 0.7, rim - 1.8), (o - 3.4, r * 0.47), (o - 3.2, r * 0.30)], 'paint', n, axis='y', upto=3)
        k.turn([(o - 3.3, r * 0.315), (o - 1.1, r * 0.275), (o - 0.6, r * 0.22), (o - 0.6, 0)], 'paint', 14, axis='y', upto=2)
    with k.use(td=0.3):
        k.turn([(yi + h - 0.4, r * 0.8), (yo - h + 0.4, r * 0.8)], 'paint', 10, axis='y', upto=0)
        k.turn([(yi - h + 1.0, 0), (yi - h + 0.4, rim + 0.4)], 'paint', 8, axis='y', upto=0)


SKX = [118, 80, 42, 4, -34, -72, -108]


def skirts(k, lost=()):
    """six rubber panels with steel stiffeners, foot steps cut into two of them, the ends cut to clear idler and sprocket; outer face at y 72.6"""
    y, z1, z0 = 72.6, 49.5, 30.5; bx(k, SKX[-1], y - 1.7, z1 - 2.6, SKX[0], y - 0.8, z1 + 0.5, 'paint', 0.25, 'x', upto=1)
    for i in range(6):
        x1, x0 = SKX[i] - 0.15, SKX[i + 1] + 0.15; m = (x0 + x1) / 2; t = z1 - 0.4
        p, r = [(x0, z0), (x1, z0), (x1, t), (x0, t)], [1.2, 1.2, 0, 0]
        if i == 0: p, r = [(x0, z0), (x1 - 9, z0), (x1, z0 + 8), (x1, t), (x0, t)], [1.2, 3, 3, 0, 0]
        elif i == 5: p, r = [(x0, z0 + 6), (x0 + 7, z0), (x1, z0), (x1, t), (x0, t)], [3, 3, 1.2, 0, 0]
        elif i in (1, 4): p, r = [(x0, z0), (m - 6, z0), (m - 4.5, z0 + 4.5), (m + 4.5, z0 + 4.5), (m + 6, z0), (x1, z0), (x1, t), (x0, t)], [1.2, 1, 1, 1, 1, 1.2, 0, 0]
        if i in lost: bx(k, x0 + 1, y - 0.9, z1 - 2.8, x1 - 1, y - 0.4, z1 - 1.2, 'paint', 0.1, 'x', upto=0); continue
        a = 1.4 * (0.5 + 0.5 * np.sin(i * 2.4 + 1)); j = 0.1 * (i % 2)
        with k.at((0, y, z1), R('x', a)), k.at((0, -y, -z1)):
            k.ext(rounded(p, r, 1), y - 0.9 - j, y - j, 'skirt', 'y', 0.25, 0)
            with k.printed([(x, y + 0.45, z1 - 1.8) for x in np.arange(x0 + 2.2, x1 - 1, 5.6)], 0.55):
                k.ext(rect(x0 + 0.4, z1 - 2.8, x1 - 0.4, z1 - 0.8), y - 0.2, y + 0.45, 'paint', 'y', 0.15, 0, caps=(0, 1), upto=1)
            for q in (0.22, 0.78):          # upright stiffeners
                with k.inst('stiff'), k.at((x0 + (x1 - x0) * q, 0, 0)):
                    with k.printed([(0, y + 0.32, z) for z in (35, 40, 45)], 0.5): k.ext(rect(-1.0, z0 + 2.2, 1.0, z1 - 2.8), y - 0.2, y + 0.3, 'paint', 'y', 0.12, 0, caps=(0, 1), upto=0)


def outline_n(P, counts):
    """loop with a fixed number of points on every edge of the polygon, so that several outlines loft without a twist; corners eased but for the gun port"""
    P = np.asarray(P, float); q = np.vstack([P[i] + (P[(i + 1) % len(P)] - P[i]) * np.arange(n)[:, None] / n for i, n in enumerate(counts)]); hold = np.zeros(len(q), bool)
    hold[:3] = True; hold[-10:] = True
    for _ in range(2): q = np.where(hold[:, None], q, 0.25 * np.roll(q, 1, 0) + 0.5 * q + 0.25 * np.roll(q, -1, 0))
    return q


def can(k):
    """20 litre can, light version of the kit's: pressed body, three handles, spout"""
    with k.inst('can'):
        k.ext(rounded([(-7.5, 0.1), (7.5, 0.1), (7.5, 16.8), (4.6, 18.6), (-7.5, 18.6)], [1.2, 1.2, 1.0, 0.8, 1.4], 1), -3.5, 3.5, 'paint', 'y', 0.9, 0)
        for y in (-2.0, 0, 2.0): k.pipe([(-5.4, y, 18.4), (-5.0, y, 20.2), (0.6, y, 20.2), (1.2, y, 18.4)], 0.36, 'paint', 4, steps=1, caps=False, upto=0)
        k.turn([(17.0, 1.5), (19.2, 1.5), (19.4, 1.1), (19.4, 0)], 'paint', 8, axis='z', c=(5.4, 0, 0), upto=0)


# ---------------------------------------------------------------- running gear
def gear(k):
    """everything of the left track but the belt: goes into track_l; track_r is its mirror"""
    with k.use(mud=19, dust=1.1, wear=1.0):
        with k.tag('wheels'), k.use(mud=0, spin=1.0):
            for x in WX:
                with k.at((x, TY, WZ)), k.inst('wheel'): wheel(k)
        with k.tag('rollers'):
            for x, z in ROLL:
                with k.at((x, TY, z)), k.inst('roller'): k.turn([(-7.0, 0), (-7.0, RR), (7.0, RR), (7.0, 0)], 'rubber', 10, axis='y', upto=0)
        with k.tag('idler'), k.use(mud=0, spin=1.0), k.at((IDLER[0], TY, IDLER[1])): wheel(k, IR, 5.0, 4.8, 20)
        with k.tag('sprocket'), k.at((SPROCKET[0], TY, SPROCKET[1])): k.sprocket(TEETH, PR, 4.0, 18.6)


# ---------------------------------------------------------------- hull
GLACIS = ((124.5, 0, 49.95), R('y', 26.4))                     # frame on the glacis: x down the slope to the nose, z out of the plate
DECK = ((100, 0, 62.0), R('y', -0.592))                        # frame on the deck, which falls 2.5 u to the rear; x = hull x - 100
UPRIGHT = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float)  # a track link hung on the rear plate, tread outward


def hull(k, wreck=False):
    with k.tag('armour'), k.use(mud=22, wear=1.0):
        # tub between the tracks: nose at x 147, belly at 20; the glacis runs on over the full width above z 50
        P = [(147, 39), (124.5, 50), (-144, 50), (-141, 28), (-133, 20), (113, 20)]; n = len(P)
        k.armour([(x, -44, z) for x, z in P] + [(x, 44, z) for x, z in P], [list(range(n)), [n + i for i in range(n)][::-1]] + [[(i + 1) % n, i, n + i, n + (i + 1) % n]
            for i in range(n)], 'paint', 0.8, td={0: 0.16, 1: 0.16, 3: 0.05, 6: 0.2})
        # upper hull with sloped sides, deck at 62, falling to 59.5
        # (three deck plates: the one under the turret gets few texels)
        D = [(100, 62.0), (58, 61.566), (-54, 60.409), (-142, 59.5)]; V = [(124.5, -68, 49.6), (124.5, 68, 49.6), (-146, 68, 49.6), (-146, -68, 49.6)] + [(x, y, z) for y in (57, -57) for x, z in D]
        k.armour(V, [(0, 1, 4, 8), (1, 2, 7, 6, 5, 4), (2, 3, 11, 7), (3, 0, 8, 9, 10, 11), (4, 5, 9, 8), (5, 6, 10, 9), (6, 7, 11, 10), (3, 2, 1, 0)], 'paint', 0.8, td={5: 0.45, 7: 0.05})
        with k.use(td=0.45): [bx(k, -146, s * 66, 48.4, 120, s * 71.5, 49.6, 'paint', 0.25, 'x', upto=2) for s in S]
        for s in S:
            with side(k, s, 'welds'):
                k.seam((123.6, 67.3, 50.5), (100.2, 57.0, 62.15), (0.6, 0.6, 0.7), 0.5); k.seam((146.2, 44.1, 39.9), (125, 44.1, 49.9), (0.3, 1, 0.4), 0.5)
                k.seam((-141.8, 57.2, 59.7), (99, 57.2, 62.05), (0, 0.5, 0.8), 0.45); k.seam((123.8, 0, 50.7), (123.8, 67, 50.7), (0.5, 0, 0.9), 0.45)
    with k.tag('ring'): k.turn([(58.8, 48.6), (61.9, 48.2), (61.9, 40)], 'paint', 40, axis='z', c=(*K.RING[:2], 0), upto=2)
    with k.tag('front'):
        for s in S:
            with side(k, s, 'front'):
                # mudguard that dips over the idler, rubber flap, lamp cluster on its bracket
                k.ext([(118, 49.75), (135, 49.75), (142.5, 47.6), (148.6, 42.0), (147.7, 41.3), (141.8, 46.5), (134.8, 48.5), (118, 48.5)], 43.6, 72.0, 'paint', 'y', 0.25, 0, upto=2)
                k.ext([(123, 49.6), (146.6, 38.8), (147.9, 41.6), (142.2, 47.2), (135, 49.3)], 43.7, 44.6, 'paint', 'y', 0, 0, upto=1)          # cheek down to the glacis
                with k.use(mud=30): k.mudflap(147.6, 47, 71.5, 31.5, 42.8, 1, 3)
                bx(k, 124.5, 48.0, 49.6, 127.0, 66.5, 51.4, 'paint', 0.2, 'y', upto=1); lamp(k, (128.4, 52, 55.2), 3.1); lamp(k, (128.0, 59.6, 53.9), 1.9, False)
                tail(k, (127.4, 65.0, 52.9), (1, 0, 0), (1.4, 2.4, 2.4), 'amber')
                hook(k, (141, 29, 35.2), 0, 1.15); eye(k, (117, 45, 53.4), (0, 1, 0), 2.8); eye(k, (110, 60.5, 56.0), (1, 0, 0), 2.6)
        with k.at(*GLACIS):
            for s in S:                                        # snow grousers in two racks: crossed bars under two straps
                with side(k, s, 'rack'):
                    for i in range(4):
                        with k.at((-15.5 + 8.4 * i, 26.0, 0)), k.inst('grouser'):
                            for a in (35, -35):
                                with k.at((0, 0, 0.1 if a > 0 else 0.75), R('z', a)): k.ext(rect(-0.75, -6.4, 0.75, 6.4), 0, 0.9, 'dark', 'z', 0.12, 0, caps=(0, 1), upto=0)
                    for y in (20.4, 31.6): bx(k, -20.5, y - 0.5, 0, 14.5, y + 0.5, 1.95, 'paint', 0.15, 'x', upto=1)
            with k.printed([(x, y, 0.55) for x in (-4.4, 7.4) for y in (-5.9, 0, 5.9)], 0.6): slab(k, -6, -7.5, 9, 7.5, 0, 0.55, corner=1.2, upto=1)          # access plate
        with k.at((84.5, -26, 61.6)):                          # driver's hatch, front right: lid that swings aside, three vision blocks before it
            k.ext(rounded(rect(-14.5, -13.5, 14.0, 13.5), 5.5, 2), 0, 1.0, 'paint', 'z', 0.3, 0, caps=(0, 1), upto=1)
            with k.use(scuff=0.7): k.hatch((0, 0, 0.9), 12, 1.5, yaw=90, shape=rounded(rect(-11.6, -12.2, 11.6, 12.2), 4.5, 2))
            for y, a in ((-8.4, -28), (0, 0), (8.4, 28)): peri(k, (18.4 - abs(y) * 0.16, y, -0.5), a, 6.2, 3.1, 3.0)
        with k.at(*DECK):                                      # left of the driver: filter unit's cover and a round cap
            with k.printed([(x, y, 0.7) for x in (-28.4, -17, -5.6) for y in (13.6, 25, 36.4)], 0.6): slab(k, -30, 12, -4, 38, 0, 0.7, corner=1.5, upto=1)
            [grip(k, (x, 25, 0.7), (0, 1, 0), 4.5) for x in (-26, -8)]
            k.turn([(0, 4.0), (0.9, 3.8), (1.0, 2.8), (1.6, 2.5), (1.6, 0)], 'paint', 12, axis='z', c=(-10, 46.5, 0), upto=1)
    with k.tag('deck'), k.use(oil=0.55, scuff=0.35), k.at(*DECK):
        # air intakes beside the turret's tail, hinged covers, the small grille in the middle of the rear deck
        for s in S:
            with side(k, s, 'intake'):
                k.grille(-190, 20, -160, 50, 0, 8, 'y', upto=0)
                with k.printed([(x, y, 0.7) for x in (-214.4, -194.6) for y in np.linspace(5.6, 48.4, 6)], 0.65): slab(k, -216, 4, -193, 50, 0, 0.7, corner=1.0, upto=1)
                for x in (-209, -200): bx(k, x - 1.6, 50.0, 0, x + 1.6, 52.4, 1.3, 'dark', 0.15, 'x', upto=0)
                grip(k, (-204.5, 14, 0.7), (1, 0, 0), 5); grip(k, (-204.5, 40, 0.7), (1, 0, 0), 5)
                k.turn([(0, 4.4), (1.0, 4.2), (1.2, 3.0), (2.0, 2.7), (2.0, 0)], 'paint', 12, axis='z', c=(-223.5, 44, 0), upto=1); grip(k, (-223.5, 44, 2.0), (1, 0, 0), 3.4, 0.9)
                with_dots(k, [(x, y, 0.7) for x in (-236.5, -220.5) for y in (21.5, 28.5, 35.5)], slab, -238, 20, -219, 37, 0, 0.7, corner=1.0, upto=1)
        with_dots(k, [(x, y, 0.7) for x in (-188.4, -161.6) for y in (-15.4, 0, 15.4)], slab, -190, -17, -160, 17, 0, 0.7, corner=1.0, upto=1); k.grille(-238, -16, -219, 16, 0, 9, 'x', upto=0)
        for s in S: k.rod((-240.5, s * 9.5, 1.3), (-222.5, s * 3.2, 2.0), 0.75, 'paint', n=6, upto=1)          # gun crutch, folded forward
        bx(k, -224.5, -4.6, 1.2, -221, 4.6, 2.9, 'dark', 0.3, 'y', upto=1); k.rod((-240.5, -12, 1.3), (-240.5, 12, 1.3), 0.9, 'dark', n=7, upto=0)
    with k.tag('exhaust'), k.use(oil=0.3):
        for s in S:                                            # exhaust and cooling air leave through louvres high on both rear sides
            with side(k, s, 'exh'), k.use(heat=0.7): k.louvre((-112, 62.7, 54.9), 50, 12.4, 7, R('z', 90) @ R('y', -41.5), 1.3)
    with k.tag('rear'):
        for s in S:
            with side(k, s, 'rear'):
                hook(k, (-142.6, 31, 33), 180, 1.15); k.mudflap(-147.8, 47, 71.5, 27, 49, -1); bx(k, -148.6, 53, 50.2, -145.2, 64, 55.0, 'paint', 0.3, 'y', upto=1)
                tail(k, (-148.6, 56.2, 52.6)); tail(k, (-148.6, 60.8, 52.6), mat='amber'); eye(k, (-141, 50, 58.6), (1, 0, 0), 2.6)
        k.stowbox(-149.6, 9, 35, -143, 37, 48.5, latches=0); [bx(k, -150.0, y - 1, 43.6, -149.4, y + 1, 47.6, 'dark', 0.15, 'z', upto=0) for y in (16, 30)]
        bx(k, -148.6, 38.5, 39, -143, 43.5, 48, 'paint', 0.3, 'z', upto=1)          # infantry telephone
        towcable(k, [(-146.9, -47, 55.8), (-147.3, -28, 53.4), (-147.5, 0, 52.4), (-147.3, 28, 53.4), (-146.9, 47, 55.8)], (0.06, 0.5, 0.94), upto=0)          # second cable, across the tail
        bx(k, -147.6, -5, 54.6, -144.5, 5, 57.2, 'paint', 0.25, 'y', upto=0); tail(k, (-147.4, 0, 55.9), size=(0.4, 6.0, 1.4), mat='lens')          # lamp over the number
        for z0, z1 in ((36.2, 38.6), (31.0, 33.0)):            # towing jaw in the middle, spare links on the right
            k.ext(rounded([(-149.4, -5), (-143, -6.5), (-143, 6.5), (-149.4, 5)], [2, 0, 0, 2], 2), z0, z1, 'paint', 'z', 0.3, 0, upto=1)
        k.rod((-147.4, 0, 30), (-147.4, 0, 40.4), 0.9, 'dark', n=8, upto=1)
        for i in range(2):
            with k.at((-145.5, -23, 35.6 + 6.9 * i), UPRIGHT), k.inst('spare'): spare(k)
        for z in (31.6, 46.0): bx(k, -149.0, -24.5, z, -143, -21.5, z + 1.2, 'dark', 0.2, 'x', upto=0)
    with k.tag('skirts'), k.use(mud=30):
        for s in S:
            with side(k, s, 'skirt%d' % (s if wreck else 0)): skirts(k, (1, 4) if wreck and s > 0 else ())
    with k.tag('stowage'):
        for x0, s in ((-84, 1), (-43, 1), (-2, 1), (-84, -1), (12, -1)):
            with side(k, s), k.inst('bin'), k.at((x0, 0, 0)): bin_(k, 0, 38)
        for s in S:
            with side(k, s, 'cable'): towcable(k, [(106, 62, 50.4), (88, 69.0, 50.5), (20, 69.8, 50.4), (-88, 69.6, 50.4)], (0.14, 0.42, 0.72))
        with k.at((-20, -62.6, 55.9), R('x', 48.4)):           # tools on the right side between the bins, on the sloped plate
            k.shovel((-24, 2.2, 0.4), (1, 0, 0), (0, 0, 1), 34); k.axe((26, -3.6, 0.4), (-1, 0, 0), (0, 0, 1), 28); k.crowbar((-22, -4.2, 0.3), (1, 0, 0), (0, 0, 1), 44)
        with k.at((70, 62.6, 55.9), R('x', -48.4)): k.sledge((-14, 0, 0.4), (1, 0, 0), (0, 0, 1), 30); bx(k, 2, -1.4, 0, 3.6, 1.4, 2.6, 'dark', 0.2, 'y', upto=0)


# ---------------------------------------------------------------- turret
def _h(q): return q + [(x, -y) for x, y in q[::-1]]


# outlines counter-clockwise from the left lip of the gun port; the port is 44.4 wide
BODY = _h([(52, 22.2), (52, 27), (35, 41.5), (6, 51.2), (-38, 50), (-64, 38)]) + [(36, -22.2), (36, 22.2)]
CAP = _h([(27, 22.2), (27, 25), (19, 32.5), (1, 37.4), (-36, 36.6), (-56, 29)]) + [(23, -22.2), (23, 22.2)]
EDGE = [2, 6, 6, 8, 6, 8, 6, 8, 6, 6, 2, 2, 4, 2]
# spaced armour, outer face, left side from the gun port to the tail: (x, y) at the lower edge, at the bend and at the upper edge
PLATE = np.array([[(60.0, 23.4), (60.6, 23.4), (49.5, 23.4)], [(37.0, 47.2), (37.4, 47.8), (30.8, 40.8)], [(5.0, 56.2), (5.0, 56.9), (3.6, 49.6)], [(-37.0, 55.0), (-37.6, 55.6), (-35.6, 48.4)],
    [(-67.0, 42.0), (-68.0, 42.5), (-63.0, 36.4)]], float)
PZ = (6.5, 19.0, 30.5)


def plate(k, i, th=1.4, gap=0.35, upto=3):
    """panel i of the spaced armour (between nodes i and i + 1), bent once, standing off the casting"""
    a, b = PLATE[i], PLATE[i + 1]; d = (b - a) / np.linalg.norm(b - a, axis=1, keepdims=True); n = np.column_stack([-d[:, 1], d[:, 0]]); n *= np.sign((n * (a + b)).sum(1, keepdims=True))
    z = np.array(PZ)[:, None]; V = []
    for q in (a + d * gap, b - d * gap): V += [np.hstack([q, z]), np.hstack([q - n * th, z])]
    # 0..2 outer front end, 3..5 inner front end, 6..8 outer rear end, 9..11 inner rear end
    k.armour(np.vstack(V), [(0, 6, 7, 1), (1, 7, 8, 2), (9, 3, 4, 10), (10, 4, 5, 11), (2, 8, 11, 5), (6, 0, 3, 9), (0, 1, 2, 5, 4, 3), (7, 6, 9, 10, 11, 8)], 'paint', 0.38,
        td={2: 0.05, 3: 0.15, 5: 0.2}, upto=upto)


def on_plate(i, t, z):
    """point and outward normal on panel i, t along it, at height z"""
    a, b = PLATE[i], PLATE[i + 1]; j = 0 if z < PZ[1] else 1; f = (z - PZ[j]) / (PZ[j + 1] - PZ[j]); q = [p[j] + (p[j + 1] - p[j]) * f for p in (a, b)]; p = q[0] + (q[1] - q[0]) * t
    u = np.append(b[j] - a[j], 0); v = np.append(a[j + 1] - a[j], PZ[j + 1] - PZ[j]); n = np.cross(v, u); n *= np.sign(n[0] * p[0] + n[1] * p[1]); return np.append(p, z), n / np.linalg.norm(n)


def turret(k):
    with k.tag('shell'), k.use(cast=0.6, wear=0.9):
        A, C = outline_n(BODY, EDGE), outline_n(CAP, EDGE); L = []
        for f, z, zf, sc in ((0, 0.4, 0.4, 0.87), (0, 11.0, 11.0, 1.0), (0.05, 21.0, 21.0, 0.985), (0.42, 31.0, 28.5, 1.0), (0.78, 38.2, 34.5, 1.0), (0.95, 40.9, 39.6, 1.0), (1, ROOF, ROOF, 1.0)):
            q = (A + (C - A) * f) * sc; w = np.clip((q[:, 0] - 14) / 26, 0, 1); lip = np.abs(np.abs(A[:, 1]) - 22.2) < 0.01; q[lip, 1] = np.sign(q[lip, 1]) * 22.2; back = np.abs(A[:, 0] - 36) < 0.01; q[back, 0] = 36 if z < 32 else 29 if z < 39 else q[back, 0]
            L.append(np.column_stack([q, z + (zf - z) * w]))
        with k.use(td=0.45): k.loft(L[:3], 'paint', caps=(0, 0), split=6)          # behind the spaced armour
        k.loft(L[2:], 'paint', caps=(0, 1), split=6, hole=(*HATCH, 14.6))
        # roof plate over the port, falling to the front
        k.prism([(22, -22.6), (46.5, -22.6), (46.5, 22.6), (22, 22.6)], [(22, -22.0), (45.8, -22.0), (45.8, 22.0), (22, 22.0)], [36.5, 33.4, 33.4, 36.5], [ROOF - 0.1, 37.2, 37.2, ROOF - 0.1], 'paint', 0.6)
    with k.tag('applique'), k.use(wear=1.2):
        for s in S:                                            # own texels a side: the number stands on panel 2
            with side(k, s, 'app%d' % s): [plate(k, i, upto=2) for i in range(4)]
        for s in S:
            with side(k, s, 'studs'):
                for i, ts in ((0, (0.2, 0.8)), (1, (0.12, 0.88)), (2, (0.08, 0.92)), (3, (0.14, 0.84))):
                    for t in ts:
                        for z in (10.2, 25.6): stud(k, *on_plate(i, t, z))
        # hinged lid of the ammunition port, left
        p, n = on_plate(3, 0.5, 13.0); u = np.append(PLATE[4][0] - PLATE[3][0], 0); u /= np.linalg.norm(u)
        with k.at(p, np.stack([u, np.cross(n, u), n], 1)):
            k.ext(rounded(rect(-7.5, -5.4, 7.5, 5.4), 1.6, 2), -0.1, 0.8, 'paint', 'z', 0.25, 0, caps=(0, 1), upto=1); grip(k, (0, 2.5, 0.8), (1, 0, 0), 4.5)
            for x in (-4.2, 4.2): k.rod((x - 2, -5.6, 0.6), (x + 2, -5.6, 0.6), 0.6, 'dark', n=6, upto=0)
    with k.tag('sights'):
        # EMES 18: armoured housing with a deep window under a hood
        x0, x1, x2, y0, y1, zb, zt = 8, 32, 37.5, -31, -10, 33.0, ROOF + 8.4
        k.armour([(x0, y0, zb), (x1, y0, zb), (x1, y1, zb), (x0, y1, zb), (x0 + 1.5, y0 + 1.8, zt), (x1, y0 + 1.8, zt - 0.8), (x1, y1 - 1.8, zt - 0.8), (x0 + 1.5, y1 - 1.8, zt)],
            [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], 'paint', 0.7, td={1: 0.2})
        bx(k, x1 - 0.5, y0 + 1.6, zt - 2.4, x2 + 1.2, y1 - 1.6, zt - 0.9, 'paint', 0.35, 'y', upto=2); bx(k, x1 - 0.5, y0 + 0.5, zb + 3, x2 - 0.4, y1 - 0.5, ROOF + 0.6, 'paint', 0.35, 'y', upto=2)
        for y in (y0 + 1.7, y1 - 3.5): bx(k, x1 - 0.5, y, ROOF - 1, x2, y + 1.8, zt - 1.6, 'paint', 0.3, 'z', upto=1)
        bx(k, x1 - 0.2, -17.2, ROOF, x2 - 1.2, -15.9, zt - 1.6, 'paint', 0.2, 'z', upto=0); k.box(x1 + 0.5, y0 + 3, ROOF + 0.4, x1 + 0.9, y1 - 3, zt - 2.2, 'glass', 0, 0, axis='x', upto=1)
        for y in (y0 + 0.9, y1 - 0.9): bx(k, x2 - 5.5, y - 0.35, ROOF + 0.8, x2 + 1.5, y + 0.35, zt - 1.7, 'dark', 0.15, 'x', upto=0)          # shutters, open
        eye(k, (20, -20.5, zt - 0.4), (0, 1, 0), 2.0)
        with k.at((3.5, -4.5, 0)):                             # commander's panoramic periscope
            k.turn([(ROOF - 0.5, 5.4), (ROOF + 0.9, 5.2), (ROOF + 1.1, 4.1), (ROOF + 5.4, 3.9), (ROOF + 5.6, 3.5)], 'paint', 14, axis='z')
            k.ext(rounded([(-3.4, -3.3), (2.6, -3.3), (3.6, -2.4), (3.6, 2.4), (2.6, 3.3), (-3.4, 3.3)], 0.8, 1), ROOF + 5.4, ROOF + 11.0, 'paint', 'z', 0.45, 0, upto=2)
            k.box(3.5, -2.1, ROOF + 6.6, 3.8, 2.1, ROOF + 10.2, 'glass', 0, 0, axis='x', upto=1); bx(k, 3.3, -2.7, ROOF + 10.2, 5.0, 2.7, ROOF + 10.9, 'paint', 0.15, 'y', upto=0)
    with k.tag('hatches'), k.use(scuff=0.6):
        c = (-14, -18, ROOF - 0.6); r = 15.5                   # commander's cupola, right
        k.turn([(0.0, r + 1.0), (0.9, r + 0.7), (1.2, r * 0.97), (3.0, r * 0.88), (3.4, r * 0.82), (3.4, r * 0.66)], 'paint', 24, axis='z', c=c)
        for i in range(8): q = np.radians(45 * i + 22.5); peri(k, (c[0] + r * 0.90 * np.cos(q), c[1] + r * 0.90 * np.sin(q), c[2] + 1.0), 45 * i + 22.5, 6.0, 2.9, 2.6)
        k.hatch((c[0], c[1], c[2] + 3.2), 11.4, 1.6, yaw=0)
        # loader's hatch, open: ring, throat into the dark, lid laid back on its stop
        k.turn([(ROOF - 0.5, 17.6), (ROOF + 1.6, 17.3), (ROOF + 2.2, 16.6), (ROOF + 2.2, 14.6)], 'paint', 28, axis='z', c=(*HATCH, 0))
        k.turn([(ROOF + 2.2, 14.6), (ROOF - 12, 14.6)], 'inner', 24, axis='z', c=(*HATCH, 0), upto=2); k.turn([(ROOF - 12, 14.6), (ROOF - 12, 0)], 'void', 12, axis='z', c=(*HATCH, 0), upto=2)
        k.hatch((*HATCH, ROOF + 1.8), 14.6, 1.6, open_=157, yaw=0); peri(k, (12.5, 24, ROOF - 0.9), 20, 6.0, 3.4, 3.2)
        px, py, pz = np.array(MG) - K.RING                     # pintle of the roof gun
        k.turn([(ROOF - 0.6, 4.4), (ROOF + 0.8, 4.2), (ROOF + 1.0, 2.6), (ROOF + 4.0, 1.9), (pz - 2.6, 1.7), (pz - 2.4, 2.3), (pz - 1.4, 2.3), (pz - 1.4, 0)], 'dark', 12, axis='z', c=(px, py, 0), upto=2)
        for a in (120, 240): k.rod((px + 4.0 * np.cos(np.radians(a)), py + 4.0 * np.sin(np.radians(a)), ROOF), (px, py, ROOF + 6), 0.55, 'dark', n=6, upto=0)
    with k.tag('smoke'):
        for s in S:
            with side(k, s, 'smk'):
                for i in range(4):
                    with k.at((31 - 6.4 * i, 50.6 + 1.75 * i, 20.6), R('z', 20 + 9 * i) @ R('y', -20)), k.inst('tube'), k.use(wear=1.6):
                        k.turn([(-1.0, 0), (-1.0, 1.5), (0.6, 1.95), (8.4, 2.05)], 'paint', 10, upto=1); k.turn([(8.4, 2.05), (9.0, 1.7), (9.1, 0)], 'grip', 10, upto=1)
                k.pipe([(33.5, 49.4, 18.0), (22, 53.3, 18.0), (9.5, 56.9, 18.0)], 0, 'paint', steps=1, sec=rect(-1.4, -0.9, 1.4, 0.9), upto=1)
    with k.tag('basket'):
        O = [(-58, 37), (-84, 36.5), (-89, 32), (-89, -32), (-84, -36.5), (-58, -37)]
        with k.use(td=0.4): k.ext([(-89, -32), (-84, -36.5), (-62, -36.5), (-62, 36.5), (-84, 36.5), (-89, 32)], 8.2, 9.2, 'paint', 'z', 0.2, 0, upto=2)
        with k.use(wear=1.3):
            for z in (15.5, 21.5, 27.5): k.rail([(x, y, z) for x, y in O], 0.62 if z > 27 else 0.5, n=5, upto=1 if z > 27 else 0)
            for x, y in ((-73, 38.0), (-84, 36.5), (-89, 32), (-89, 11), (-89, -11), (-89, -32), (-84, -36.5), (-73, -38.0)): k.rod((x, y, 8.4), (x, y, 27.5), 0.5, 'paint', n=5, caps=False, upto=1)
        for y0, y1 in ((-31, -11.8), (-10.2, 10.2), (11.8, 31)): k.ext(rect(y0, 8.6, y1, 14.6), -90.4, -89.4, 'paint', 'x', 0.2, 0, upto=1)          # armour over the bustle's back
        # crew's load: rolled tarpaulin, a second roll on it, two cans, a crate
        roll(k, (-77.5, -31, 15.4), (-77.5, 7, 15.4), 6.2, 5, 3); roll(k, (-79, -27, 25.2), (-78, 3, 24.8), 4.0, 9, upto=0)
        for y in (13.2, 21.4):
            with k.at((-78, y, 9.2), R('z', 180)): can(k)
        with k.use(wear=1.5): bx(k, -86.5, 26.4, 9.2, -70, 34, 19.0, 'wood', 0.3, 'x', upto=1); [bx(k, x - 0.6, 26.1, 9.2, x + 0.6, 34.3, 19.3, 'dark', 0.12, 'z', upto=0) for x in (-83, -73.5)]
    with k.tag('fittings'):
        for s in S:
            with side(k, s, 'aerial'), k.at((-50, 33.0, 38.4)):
                k.turn([(-1.4, 2.3), (0.8, 2.2), (1.0, 1.4), (4.2, 1.2), (4.4, 1.7), (5.4, 1.7), (5.6, 0.8), (8.8, 0.6)], 'dark', 8, axis='z', upto=1)
                k.pipe([(0, 0, 8.6), (-2.2, 0, 42), (-9.0, 0, 82)], 0.33, 'dark', 5, steps=2, caps=False, upto=2, scale=(0.9, 0.72, 0.5))
        for s in S:
            with side(k, s, 'lift'): eye(k, (22, 35.5, 32.4), (0.8, 0.6, 0), 3.0); eye(k, (-46, 40.5, 34.5), (0.9, -0.42, 0), 3.0)
        for x in (-46, -34): grip(k, (x, -2, ROOF), (0, 1, 0), 7, 1.8)
        k.turn([(ROOF - 0.4, 4.6), (ROOF + 0.8, 4.4), (ROOF + 2.4, 3.6), (ROOF + 3.0, 2.2), (ROOF + 3.0, 0)], 'paint', 14, axis='z', c=(-42, -14, 0), upto=1)          # ventilator
        k.seam((-28, 0.5, ROOF), (-54, 0.5, ROOF), (0, 0, 1), 0.45)


# ---------------------------------------------------------------- gun
def barrel(k):
    with k.tag('mantlet'), k.use(wear=1.1):
        with k.use(td=0.6): k.ext(ring(17.0, 28), -20.5, 20.5, 'paint', 'y', 0.55)          # rotor: round its own axis, so it never cuts into the port
        # wedge-shaped cover of the add-on armour: shoulders, then a blunt nose round the tube
        V = [(x, y, z) for x, w, lo, hi in ((1, 20.3, -14.6, 15.4), (17, 20.3, -13.4, 13.6), (36, 10.5, -7.4, 7.8)) for y, z in ((-w, lo), (w, lo), (w, hi), (-w, hi))]
        with k.printed([(x, s * 20.3, z) for x in (5, 13) for z in (-10, 0, 10) for s in S] + [(6, y, 14.9) for y in (-15, 15)], 0.9): k.armour(V, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 9, 8), (5, 6, 10, 9), (6, 7, 11, 10), (7, 4, 8, 11), (8, 9, 10, 11)], 'paint', 0.7, td={0: 0.3})
        k.turn([(35.5, 7.0), (38.5, 6.6), (39.2, 5.8), (40.5, 5.6), (41, 4.6)], 'paint', 20, upto=1)
        for y, r_ in ((14.6, 1.9), (-14.6, 2.4)):              # coaxial gun's port on the left, auxiliary telescope on the right
            with k.at((26.0, y, 1.5)):
                k.turn([(-4, r_ + 0.9), (3.6, r_ + 0.9), (4.0, r_ + 0.5), (4.0, r_), (0.5, r_)], 'dark', 12, upto=0); k.turn([(0.6, r_), (0.6, 0)], 'pit' if y > 0 else 'glass', 10, upto=0)
        eye(k, (8, 0, 14.6), (0, 1, 0), 2.6)
    with k.tag('tube'):
        jacket(k, 39, 100.5, 4.7, 70); jacket(k, 134, 206, 4.2, 170)
        k.turn([(99.4, 3.6), (100.6, 5.4), (103, 6.4), (129.5, 6.4), (133, 5.2), (134.6, 3.2)], 'paint', 24, c=(0, 0, 0.9))
        k.tube(97, K.MUZZLE, 3.55, 2.28, n=22)
        k.turn([(205.5, 3.9), (207, 3.9), (207.4, 3.55)], 'dark', 20, upto=0); k.turn([(223, 3.55), (223.3, 4.4), (228.6, 4.4), (229, 3.55)], 'paint', 22, upto=1)
        bx(k, 221.5, -1.5, 3.8, 228.5, 1.5, 6.3, 'dark', 0.3, 'x', upto=1)          # collimator of the muzzle reference


# ---------------------------------------------------------------- roof gun
def roof_mg(k):
    """MG3 type on its cradle, drawn 1.12 times life size; pivot under the receiver, bore 4.2 above it"""
    b = 4.2; slot = K.H.slot
    with k.tag('gun'), k.use(wear=1.5, rust=0.12, dust=0.45):
        k.ext([(-1.45, 2.3), (1.45, 2.3), (1.45, 5.7), (1.05, 6.2), (-1.05, 6.2), (-1.45, 5.7)], -11, 8.4, 'dark', 'x', 0.18, 0, upto=3)
        k.ext([(-3.0, 6.0), (8.2, 6.0), (8.2, 6.7), (6.5, 7.25), (-2.0, 7.25), (-3.0, 6.6)], -1.25, 1.25, 'dark', 'y', 0.2, 0, upto=1)          # feed cover
        k.ext([(-1.25, 3.0), (-0.75, 2.55), (0.75, 2.55), (1.25, 3.0), (1.25, 5.4), (0.75, 5.9), (-0.75, 5.9), (-1.25, 5.4)], 8.2, 33, 'dark', 'x', 0.15, 0, upto=2)          # jacket
        for s in S:
            with side(k, s, 'slots'):
                for i in range(6):
                    with k.at((11.2 + 3.7 * i, 1.24, b)), k.inst('slot'): k.ext(slot(-1.25, -0.62, 1.25, 0.62, 2), 0, 0.05, 'pit', 'y', 0, 0, caps=(0, 1), upto=0)
        for i in range(6):
            with k.at((11.2 + 3.7 * i, 0, 5.89)), k.inst('slott'): k.ext(slot(-1.25, -0.4, 1.25, 0.4, 2), 0, 0.05, 'pit', 'z', 0, 0, caps=(0, 1), upto=0)
        k.turn([(32.6, 1.45), (34.2, 1.5), (34.4, 1.05), (35.2, 1.05), (37.8, 1.55), (38.0, 1.4), (37.6, 0.62), (36.0, 0.5), (36.0, 0)], 'dark', 12, c=(0, 0, b), upto=1)          # booster, flash hider
        k.ext([(31.4, 5.8), (32.8, 5.8), (32.4, 7.6), (31.9, 7.6)], -0.2, 0.2, 'dark', 'y', 0.05, 0, upto=0); k.ext([(-2.2, 7.2), (0.4, 7.2), (-1.6, 8.7), (-2.1, 8.5)], -0.7, 0.7, 'dark', 'y', 0.08, 0, upto=0)
        k.ext(rounded([(-10.8, 5.7), (-10.8, 2.5), (-14.5, 2.9), (-23.6, 0.0), (-24.6, 0.4), (-24.8, 5.0), (-23.6, 5.5), (-15, 5.4)], [0, 0, 1, 0.5, 0.5, 0.6, 0.6, 0], 1), -0.95, 0.95, 'grip', 'y', 0.35, 0, upto=2)
        k.ext([(-8.8, 2.4), (-5.4, 2.4), (-6.4, -2.4), (-9.0, -2.6), (-9.8, -2.0)], -0.7, 0.7, 'grip', 'y', 0.25, 0, upto=0)
        k.pipe([(-5.6, 0, 2.3), (-5.5, 0, 0.6), (-3.0, 0, 0.5), (-2.4, 0, 2.3)], 0.2, 'dark', 4, steps=1, caps=False, upto=0)
        k.rod((-6, -1.4, 4.9), (-6, -3.6, 4.9), 0.42, 'dark', n=6, upto=0); bx(k, -9.5, -1.65, 4.6, 6, -1.4, 5.2, 'dark', 0.05, 'x', upto=0)          # cocking handle and its slot
        grip(k, (13, 0, 5.8), (1, 0, 0), 6.0, 2.3, (0, -0.35, 0.94), 0.32)
    with k.tag('cradle'), k.use(wear=1.6):
        k.ext([(-6, 1.3), (6.4, 1.3), (6.4, 2.2), (-6, 2.2)], -1.7, 1.7, 'dark', 'y', 0.15, 0, upto=1); [bx(k, x - 0.9, -1.95, 1.2, x + 0.9, 1.95, 3.0, 'dark', 0.15, 'y', upto=0) for x in (-5, 5.4)]
        k.turn([(-2.5, 0), (-2.5, 1.35), (2.5, 1.35), (2.5, 0)], 'dark', 10, axis='y', upto=1); bx(k, -1.7, -1.5, -1.6, 1.7, 1.5, 1.5, 'dark', 0.2, 'z', upto=1)
        bx(k, -1.0, 1.6, -0.4, 6.6, 2.6, 1.6, 'dark', 0.15, 'x', upto=0); bx(k, -1.6, 2.6, -3.2, 7.2, 7.6, 3.6, 'paint', 0.3, 'x', upto=2); bx(k, -1.8, 2.45, 3.3, 7.4, 7.8, 4.2, 'paint', 0.2, 'x', upto=0)
        # belt from the box into the feed
        P = K.smooth_path([(0, 5.6, 4.0), (0, 5.2, 6.0), (0, 3.6, 6.6), (0, 2.2, 6.0), (0, 1.2, 5.5)], 6); a = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        for t in np.arange(0.35, a[-1], 0.72):
            with k.at((1.4, np.interp(t, a, P[:, 1]), np.interp(t, a, P[:, 2]))), k.inst('round'): k.turn([(0, 0), (0, 0.29), (1.9, 0.28), (2.5, 0.17), (3.5, 0.05)], 'brass', 6, upto=0)


def wreck(k):
    """burnt out: turret jumped off its ring and turned, gun down, skirts lost, track run off on the left. Static, one model; runs on the kit's LOD 1..3"""
    with k.tag('hull'): hull(k, wreck=True)
    for s in S:
        with k.tag('gear'), side(k, s, 'gear'): gear(k)
    with k.at((K.RING[0] - 5, 7, 63.5), R('z', -24) @ R('x', 4) @ R('y', 3)):
        with k.tag('turret'): turret(k)
        with k.tag('barrel'), k.at(K.TRUNNION, R('y', 9)): barrel(k)


DROPS = {'hull': (0, 7.0, 9.0, 34.0, 1.6), 'turret': (0, 7.0, 9.0, 37.0, 2.4)}          # coarser from LOD1 on than the kit's DROP
PARTS = dict(hull=hull, turret=turret, barrel=barrel, roof_mg=roof_mg)


# ---------------------------------------------------------------- materials only this tank uses
def brass(s): return M.raw(M.c_(0.62, 0.47, 0.22) * (1 + 0.15 * s.mid + 0.1 * s.hi)[:, None], 0.34 + 0.1 * s.mid, 0.9, None, 0)
def polymer(s): return M.raw(M.c_(0.060, 0.060, 0.062) * (1 + 0.15 * s.mid + 0.1 * s.fine)[:, None], 0.62 + 0.06 * s.mid, 0, 0.012 * s.fine, 0)


OLIVE = M.c_(0.232, 0.241, 0.176)                              # yellow olive (RAL 6014 class, by eye), a few years of sun on it
DUST, EARTH, EARTH_WET = M.c_(0.440, 0.405, 0.335), M.c_(0.330, 0.285, 0.220), M.c_(0.170, 0.142, 0.108)
_kit = dict(M.MATS); _weather = M.weather


def paint(s, base=None, ripple=False, gloss=0.0):
    """West: thick matt olive. Edges first rub pale, bare metal only where boots, tools and branches reach; rain draws streaks, seams hold grime"""
    base = OLIVE if base is None else base; w = np.clip(s.p('wear', 1.0), 0, 3); ru = s.p('rust', 0.5); cast = s.p('cast'); scuff = s.p('scuff'); side_ = 1 - s.up
    col = base * (1 + 0.06 * s.tone() + 0.07 * s.lo + 0.05 * s.mid + 0.03 * s.hi + 0.025 * s.fine)[:, None]; pale = col * 1.22 + M.c_(0.030, 0.030, 0.024)
    col = M.mix(col, pale, np.clip(0.22 * s.up + 0.30 * smoothstep(0.0, 0.5, s.lo + 0.3 * s.mid) * (0.4 + 0.6 * s.up), 0, 0.5))
    rough = 0.66 - gloss + 0.05 * s.lo + 0.05 * s.mid + 0.03 * s.fine; h = 0.010 * s.f(1.9, 2, 410) + 0.10 * cast * (s.f(1.05, 3, 411) + 0.5 * s.f(0.30, 2, 412))
    if ripple:
        v = s.S[:, 1] / 0.62; u = np.abs(s.S[:, 0] / s.wh()[:, 0] - 0.5) * 2; r = np.abs(np.sin(np.pi * (v + 0.35 * u * u + 0.25 * s.mid))); h = h + 0.12 * r * (1 - 0.6 * u); col = col * (0.84 + 0.18 * r)[:, None]
    run2 = M.fbm(s.x * 0.9, s.y * 0.9, s.z * 0.05, 2, seed=521); col = col * (1 - 0.22 * smoothstep(0.10, 0.5, s.run) * side_)[:, None]; col = M.mix(col, pale, 0.30 * smoothstep(0.12, 0.5, run2) * side_)
    rub = smoothstep(0.75, 0.12, s.ed + 0.28 * s.hi + 0.15 * s.mid) * np.clip(0.35 + 0.35 * w, 0, 1); col = M.mix(col, pale * 1.10, rub * 0.62); rough -= 0.10 * rub          # rubbed edges
    pat = smoothstep(0.02, 0.38, s.f(0.075, 3, 413) + 0.25 * s.mid + 0.12 * (w - 1)); edge = w * smoothstep(0.52, 0.16, s.ed + 0.60 * s.hi + 0.45 * s.mid + 0.22 - 0.08 * w) * pat
    kn = smoothstep(0.43, 0.49, s.f(0.55, 3, 414) + 0.14 * s.fine + 0.03 * w) * smoothstep(0.18, 0.42, s.f(0.05, 3, 415)) * w * 0.7; sc = scuff * smoothstep(0.12, 0.5, s.f(0.42, 3, 416) + 0.40 * s.hi) * 0.62
    chip = np.clip(np.maximum(np.maximum(edge, kn), sc) * smoothstep(0.25, 0.6, s.ao), 0, 1); core = smoothstep(0.55, 0.92, chip); pol = np.clip(s.p('polish'), 0, 1)
    col = M.mix(col, M.c_(0.235, 0.200, 0.165) * (1 + 0.15 * s.hi)[:, None], smoothstep(0.15, 0.5, chip) * 0.8)
    rc, ra = M.rusty(s, ru * smoothstep(-0.1, 0.5, s.mid + 0.6 * s.hi) * (1 - pol)); col = M.mix(col, M.mix(np.tile(M.STEEL * 0.72, (s.n, 1)), rc * 0.85, ra), core)
    rough += (0.45 + 0.35 * ra - rough) * core; metal = core * (0.9 - 0.8 * ra); h -= 0.03 * smoothstep(0.2, 0.6, chip)
    scr = smoothstep(0.955, 0.98, M.ridged(s.x * 0.10 + s.z * 0.06, s.y * 0.22, s.z * 0.25 - s.x * 0.04, 2, seed=417)) * smoothstep(0.05, 0.3, s.lo) * np.clip(w, 0, 2) * 0.4; col = M.mix(col, pale * 1.15, scr)
    gr = smoothstep(1.3, 0.05, s.cv + 0.4 * s.mid); col = col * (1 - 0.42 * gr)[:, None]
    weep = ru * smoothstep(0.30, 0.62, s.run + 0.15 * s.mid) * smoothstep(3.6, 0.3, s.ed) * side_ * 0.28; return M.raw(M.mix(col, M.RUST_L * 0.60, weep * (1 - core)), rough, metal, h, 1 - core)


def rubber(s):
    """tyres, pads: near black, chunked at the edges, pale with dust where it runs"""
    o = _kit['rubber'](s); o['color'] = np.clip(o['color'] * 0.72, 0, 1); return o


def skirt(s):
    """painted rubber sheet: the paint is gone along the lower edge and flakes in patches"""
    o = paint(s); low = smoothstep(37.0, 30.5, s.z + 2.6 * s.mid + 1.6 * s.hi); q = np.clip(np.maximum(low * 0.85, smoothstep(0.24, 0.40, s.f(0.085, 3, 432) + 0.30 * s.hi) * 0.55), 0, 1)
    o['color'] = M.mix(o['color'], M.c_(0.105, 0.102, 0.096) * (1 + 0.2 * s.mid)[:, None], q); o['rough'] += (0.86 - o['rough']) * q; o['metal'] *= 0.1; o['height'] += 0.07 * s.f(0.10, 2, 433) - 0.012 * q
    o['paint'] *= 1 - q; return o


def sleeve(s): o = paint(s, OLIVE * M.c_(0.93, 0.95, 0.97)); o['height'] += 0.10 * s.f(0.16, 2, 460); return o


def weather(o, s, lo_z=0.0):
    """dust film on what lies flat, grime in corners, oil, then mud: thrown up from below on the hull, in rings on the wheels (part parameter spin)"""
    if s.side != 'w': return _weather(o, s, lo_z)
    ao = np.clip(s.ao, 0, 1); col, rough, metal, h = o['color'], o['rough'], o['metal'], o['height']; z = np.maximum(s.z - lo_z, 0); spin, oil, top = s.p('spin'), s.p('oil'), s.p('mud')
    k = s.p('dust', 1.0) * (0.35 if 'keep' in o else 1.0) * (0.5 if 'burnt' in o else 1.0)
    q = np.clip(oil * (smoothstep(2.0, 0.2, s.cv + 0.9 * s.mid) * 0.7 + smoothstep(0.12, 0.42, s.f(0.10, 3, 500) + 0.2 * s.hi) * 0.75), 0, 0.88); col = M.mix(col, col * 0.32 + M.c_(0.008, 0.006, 0.004), q); rough += (0.32 - rough) * q
    low = smoothstep(70, 14, z + 12 * s.lo + 7 * s.mid); speck = smoothstep(0.0, 0.5, s.f(0.9, 2, 522) + 0.3 * s.fine)
    d = s.up * (0.16 + 0.26 * smoothstep(-0.1, 0.5, s.lo + 0.5 * s.mid) + 0.10 * speck) + smoothstep(2.2, 0.2, s.cv + 0.6 * s.mid) * 0.26 * (0.3 + 0.7 * s.up) + low * (1 - 0.45 * spin) * (0.14 + 0.30 * smoothstep(-0.1, 0.5, s.mid + 0.5 * s.hi))
    d = np.clip(k * d * (1 - 0.8 * q), 0, 0.72); col = M.mix(col, DUST * (0.94 + 0.10 * s.mid + 0.08 * s.hi)[:, None], d); rough += (0.92 - rough) * d; metal *= 1 - d
    col = col * (1 - 0.30 * smoothstep(0.65, 0.2, ao))[:, None]; t = np.maximum(top, 1e-3); sp = s.f(0.75, 3, 501)
    m = smoothstep(1.05, 0.40, z / t + 0.55 * s.f(0.06, 3, 502) + 0.45 * s.mid + 0.20 * s.hi) + smoothstep(0.34, 0.42, sp) * smoothstep(1.9, 0.6, z / t + 0.3 * s.lo) * 0.8; m *= top > 0
    r = smoothstep(0.02, 0.42, 0.9 * s.f(0.13, 3, 503) + 0.35 * s.hi + 0.55 * smoothstep(1.6, 0.2, s.cv) - 0.25 * smoothstep(0.9, 0.2, s.ed)); m = np.where(spin > 0, r * 0.75 * spin, m)
    m = np.clip(m, 0, 1) * (0.72 + 0.28 * smoothstep(-0.4, 0.3, s.hi)); wet = np.where(spin > 0, 0.15, smoothstep(0.55, 0.0, z / t + 0.5 * s.mid) * 0.75)
    col = M.mix(col, M.mix(EARTH * (1 + 0.16 * s.hi + 0.12 * s.mid)[:, None], EARTH_WET, wet), m); rough = rough * (1 - m) + m * (0.94 - 0.35 * wet); metal *= 1 - m; h = h * (1 - 0.6 * m) + m * (0.09 + 0.10 * s.mid + 0.05 * s.hi)
    return dict(color=np.clip(col * (0.72 + 0.28 * ao)[:, None], 0.008, 0.90), rough=np.clip(rough, 0.08, 1), metal=np.clip(metal, 0, 1), height=h)


def _west(name, fn):
    old = _kit[name]; return lambda s, *a, **kw: (fn if s.side == 'w' else old)(s, *a, **kw)


for _n, _f in dict(paint=paint, rubber=rubber, skirt=skirt, sleeve=sleeve, weld=lambda s: paint(s, ripple=True)).items(): M.MATS[_n] = _west(_n, _f)
M.weather = weather


M.MATS.update(brass=brass, grip=polymer)

# ---------------------------------------------------------------- number, hits, hulls, points
_u = np.append(PLATE[3][0] - PLATE[2][0], 0); _u /= np.linalg.norm(_u); _v = np.append(PLATE[2][1] - PLATE[2][0], PZ[1] - PZ[0]); _v /= np.linalg.norm(_v)
_c, _w, _hh, _m = on_plate(2, 0.5, 12.6)[0] + K.RING, 21.0, 10.6, np.array([1, -1, 1.0])
# invented number on panel 2 of the spaced armour, both sides; assembled frame. The left one reads from front to rear
STENCILS = {'a': [], 'b': [dict(text='214', o=tuple(_c - _u * _w / 2 - _v * _hh / 2), u=tuple(_u * _w), v=tuple(_v * _hh), t=2.5, bridge=False),
    dict(text='214', o=tuple((_c + _u * _w / 2 - _v * _hh / 2) * _m), u=tuple(-_u * _w * _m), v=tuple(_v * _hh * _m), t=2.5, bridge=False)]}
HITS = [((62, 72, 42), 7.5), ((-30, 72, 38), 6.0), ((-24, -56.3, 82), 8.0), ((112, 24, 55), 7.0), ((-70, 60, 56), 7.0), ((28, 50, 84), 6.5), ((-60, -72, 40), 7.5)]
_box = lambda xs, ys, zs: [(x, y, z) for x in xs for y in ys for z in zs]
HULLS = dict(hull=[_box((-146, 146), (-44, 44), (20, 50)), [(x, s * y, z) for s in S for x, y, z in ((124, 68, 49), (-146, 68, 49), (100, 57, 62), (-142, 57, 60))]],
             track_l=[_box((-136, 136), (46, 72), (1, 48))], track_r=[_box((-136, 136), (-46, -72), (1, 48))],
             turret=[[(x, s * y, z) for s in S for n in PLATE for (x, y), z in zip(n, PZ)] + [(x, y, ROOF) for x, y in CAP[:12]]],
             barrel=[_box((0, 232), (-5, 5), (-5, 5)), [(x, y, z) for x, a, b in ((1, 20, 15), (17, 20, 13.5), (36, 10.5, 7.5)) for y in (-a, a) for z in (-b, b)]],
             roof_mg=[_box((-24, 37), (-2, 2), (0, 7))])
POINTS = dict(mg_seat=(HATCH[0] + 5, HATCH[1], 60.0), driver_hatch=(84.5, -26, 62), exhaust=[(-112, 66, 58), (-112, -66, 58)], lamps=[(130, 52, 55), (130, -52, 55)],
    coax=(5 + 48 + 30, 14.6, 81.5), engine=(-110, 0, 62), exits=[(20, 92, 0), (20, -92, 0), (-170, 0, 0)])
