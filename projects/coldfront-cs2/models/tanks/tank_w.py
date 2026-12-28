"""cf_tank_w: the West's tank of mg_coldfront (Leopard 1A5 class), finished model. Every part function works in its own frame: hull and gear in the
hull's (origin on the ground, middle of the 300 x 146 box), turret at the ring centre, barrel at the trunnion, roof_mg at its pivot.
Real sizes and how they were fitted: DIMENSIONS.md. Kit: tankkit.py, KIT.md; shapes and materials that only this tank has are at the top and the
bottom of this file. +x forward, +y left. Rendered with our own renderer only. AI-generated (Claude) for skink52.

LOD_BLOCKS (build.py): every LOD has its own shapes, charts and texels, so a function may ask k.lod. Hull and turret have two states, '' and 'dmg' (body
group "damage"); both list the same pieces, `with only(k, state)` hides those the other state has. The wreck has functions of its own (hull_w, turret_w).
"""
import numpy as np
from scipy import ndimage
import tankkit as K
import tankmat as M
import tankpaint as TP
from tankkit import rect, ring, rounded, R, S, finer
from noise import smoothstep

NAME, SIDE = 'cf_tank_w', 'w'
MG = (11.0, 18.0, 118.0)                                       # roof gun's pivot in the hull's frame; loader's hatch, left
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


def eye(k, c, d=(0, 1, 0), size=2.4, up=(0, 0, 1), upto=0, n=10, m=4):
    """lifting eye standing on c, its hole along d; 2 n m triangles"""
    z = np.asarray(up, float); y = np.asarray(d, float) / np.linalg.norm(d); x = np.cross(y, z)
    with k.at(c, np.stack([x, y, z], 1)), k.inst('eye%.1f' % size): k.torus(size * 0.72, size * 0.27, 'paint', 'y', (0, 0, size * 0.62), n=n, m=m, upto=upto)


def hook(k, c, yaw=0.0, size=1.0):
    """tow shackle in its lug, along +x"""
    with k.at(c, R('z', yaw)), k.inst('hookw'):
        k.ext([(-0.5, -2.6), (2.6, -2.2), (3.6, -1.2), (3.6, 1.2), (2.6, 2.2), (-0.5, 2.6)], -1.0 * size, 1.0 * size, 'paint', 'y', 0.3, 0, upto=1); k.torus(2.3 * size, 0.62 * size, 'dark', 'z', (4.8, 0, -0.2), n=9, m=4, upto=0)


def lamp(k, c, r, head=True):
    """lamp facing +x: bowl, lens, foot; head = with two guard bars, else the small black-out lamp with a slit"""
    if k.lod == 2:          # far off: a short drum with its glass
        if head: k.at(c).__enter__(); k.turn([(-1.6, r * 0.8), (1.2, r)], 'paint', 7, upto=2); k.turn([(1.2, r), (1.2, 0)], 'lens', 7, upto=2); k.stack.pop()
        return
    with k.at(c), k.inst('lamp%.1f' % r):
        k.turn([(-2.8, 0), (-2.8, r * 0.35), (-1.6, r * 0.8), (0.4, r), (1.3, r), (1.1, r * 0.86)], 'paint', 12 if head else 9, upto=1); k.turn([(1.1, r * 0.87), (1.1, 0)], 'lens' if head else 'dark', 12 if head else 9, upto=1)
        k.ext(rect(-1.4, -0.7, 0.4, 0.7), -r - 1.2, -r * 0.8, 'paint', 'z', 0, 0, caps=(0, 0), upto=0)
        if head:
            for a in (-0.55, 0.55): k.pipe([(-2.0, a * r * 2.2, -r - 1.2), (2.2, a * r * 2.2, -r * 0.7), (2.2, a * r * 2.1, r * 0.8), (-2.0, a * r * 1.6, r + 0.8)], 0.26, 'paint', 4, steps=1, caps=False, upto=0)
        else: k.ext(rect(-r * 0.55, -0.3, r * 0.55, 0.3), 1.0, 1.35, 'lens', 'x', 0, 0, caps=(0, 1), upto=0)


def tail(k, c, d=(-1, 0, 0), size=(0.8, 3.0, 3.0), mat='red', upto=0):
    """marker lamp: dark body, coloured lens towards d. LOD1 and 2: the lens as one flat quad, for the colour is seen further than the shape; a lamp that stands
    free (deeper than 1 u) keeps its dark box"""
    a, b, h = size
    if k.lod in (1, 2):
        y, z = b / 2 - 0.3, h / 2 - 0.3; V = np.array([(0.6, -y, -z), (0.6, y, -z), (0.6, y, z), (0.6, -y, z)]); pc = K.Piece(); pc.put(V, [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)], pc.chart(2 * y, 2 * z, mat), 45.0)
        with k.at(c, K.geo.look_frame(d)):
            if a > 1: k.ext(rect(-b / 2, -h / 2, b / 2, h / 2), -a, 0.55, 'dark', 'x', 0, 0, caps=(0, 1), upto=2)
            k.emit(pc, 2)
        return
    with k.at(c, K.geo.look_frame(d)): k.ext(rect(-b / 2, -h / 2, b / 2, h / 2), -a, 0.25, 'dark', 'x', 0.15, 0, caps=(0, 1), upto=upto); k.ext(rect(-b / 2 + 0.3, -h / 2 + 0.3, b / 2 - 0.3, h / 2 - 0.3), 0, 0.6, mat, 'x', 0.15, 0, caps=(0, 1), upto=upto)


def roll(k, p0, p1, r, seed=1, straps=2, m=8, mat='canvas', upto=1):
    """rolled tarpaulin between two points: uneven, pinched ends, straps; about 250 triangles"""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); n = np.linalg.norm(p1 - p0); g = np.random.RandomState(seed); th = np.arange(12) * np.pi / 6; a = g.uniform(-1, 1, (m, 3)); L = []
    for i in range(m):
        q = r * (1 + 0.06 * a[i, 0]) * (0.70 if i in (0, m - 1) else 1.0); w = q * (1 + 0.06 * np.sin(2 * th + 3 * a[i, 1]) + 0.04 * np.sin(5 * th + i)); w = np.where(np.sin(th) < -0.6, w * 0.92, w)
        L.append(np.column_stack([w * np.cos(th), w * np.sin(th) + 0.3 * a[i, 2], np.full(12, n * np.clip((i - 0.5) / (m - 2), 0, 1) if 0 < i < m - 1 else n * (i > 0))]))
    F = K.geo.look_frame(p1 - p0)
    with k.at(p0, F[:, [1, 2, 0]]): k.loft(np.array(L), mat, caps=(1, 1), split=2, row_lod=False, upto=upto)
    with k.at(p0, F):
        for i in range(straps): x = n * (i + 0.7) / (straps + 0.4); k.turn([(x - 0.9, r * 0.8), (x - 0.8, r * 1.2), (x + 0.8, r * 1.2), (x + 0.9, r * 0.8)], 'strap', 8, upto=0)


def spare(k, w=24.0, p=6.84):
    """spare track link hung up: body, two pads, end connectors, guide horn; +x along the belt, +z tread; 130 triangles"""
    for e in S:
        k.ext(rect(-p * 0.44, e * w * 0.02, p * 0.44, e * w * 0.44), -1.5, 0.9, 'track', 'z', 0.25, 0, caps=(0, 1), upto=1)
        k.ext(rect(-p * 0.36, e * w * 0.07, p * 0.36, e * w * 0.38), 0.8, 2.6, 'rubber', 'z', 0.35, 0, caps=(0, 1), upto=1)
        k.ext(rect(-p * 0.5, e * w * 0.445, p * 0.25, e * w * 0.5), -1.0, 1.0, 'track', 'z', 0.25, 0, caps=(0, 1), upto=0)


class only:
    """`with only(k, show):` the pieces inside list their charts, but are drawn only when show is true: the two states of a part share one chart list"""
    def __init__(q, k, show): q.k, q.show = k, show
    def __enter__(q):
        q.old = q.k.__dict__.get('emit'); f = q.k.emit
        if not q.show: q.k.emit = lambda pc, upto=None, share=None: f(pc, -1, share)
        return q.k
    def __exit__(q, *e):
        if q.old is None: q.k.__dict__.pop('emit', None)
        else: q.k.emit = q.old


def sheet(k, G, th=0.5, mat='paint', out=(0, 0, 1), upto=1, back=None, rim=True):
    """thin plate through a grid of points G (rows, columns, 3), `th` thick away from `out`: buckled plates, torn rubber, bent mudguards. LOD1 takes every other
    point, LOD2+ the ends and the middle"""
    G = np.asarray(G, float); r, c = G.shape[:2]; L = k.lod
    pick = lambda n: list(range(n)) if L == 0 else sorted({0, n - 1} | (set(range(0, n, 2)) if L == 1 else {n // 2} if n > 2 and L == 2 else set()))
    G = G[np.ix_(pick(r), pick(c))]; r, c = G.shape[:2]; n = np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0)); n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    s = 1.0 if (n.reshape(-1, 3) @ np.asarray(out, float)).sum() > 0 else -1.0; n = n * s; B = G - n * th; pc = K.Piece(); w, h = np.linalg.norm(np.diff(G, axis=1), axis=2).sum(1).max(), np.linalg.norm(np.diff(G, axis=0), axis=2).sum(0).max()
    T = np.stack(np.meshgrid(np.linspace(0, 1, c), np.linspace(0, 1, r)), -1).reshape(-1, 2); i = (np.arange(r - 1)[:, None] * c + np.arange(c - 1)).ravel(); F = np.vstack([np.column_stack([i, i + 1, i + c + 1]), np.column_stack([i, i + c + 1, i + c])])
    F = F if s > 0 else F[:, ::-1]; pc.put(G.reshape(-1, 3), T, F, pc.chart(w, h, mat), 60.0); pc.put(B.reshape(-1, 3), T, F[:, ::-1], pc.chart(w * 0.6, h * 0.6, back or mat), 60.0)
    q = np.r_[np.arange(c), (np.arange(1, r) * c + c - 1), ((r - 1) * c + np.arange(c - 2, -1, -1)), (np.arange(r - 2, -1, -1) * c)]; m = len(q); a, b = G.reshape(-1, 3)[q], B.reshape(-1, 3)[q]; u = np.linspace(0, 1, m); j = np.arange(m - 1); ch = pc.chart(2 * (w + h), th, mat)
    F = np.vstack([np.column_stack([j, j + m, j + 1]), np.column_stack([j + 1, j + m, j + m + 1])]); F = F if s > 0 else F[:, ::-1]
    if rim: pc.put(np.vstack([a, b]), np.vstack([np.column_stack([u, np.zeros(m)]), np.column_stack([u, np.ones(m)])]), F, ch, 60.0)
    k.emit(pc, upto)


def grid(p00, p01, p10, p11, r, c, f=None):
    """(r, c, 3) points between four corners; f(u, v, P) -> P bends them (u across, v down)"""
    v, u = np.meshgrid(np.linspace(0, 1, r), np.linspace(0, 1, c), indexing='ij'); a, b, d, e = (np.asarray(p, float) for p in (p00, p01, p10, p11)); U, V_ = u[..., None], v[..., None]
    P = (a * (1 - U) + b * U) * (1 - V_) + (d * (1 - U) + e * U) * V_; return P if f is None else f(u, v, P)


def crater(k, p, n, r, seed=1, lit=150.0, upto=1):
    """hole of a shot through thick armour: a torn crown of metal round a black throat (the plate under it is not cut). lit: angle on the plate (0 = the frame's
    +y, 90 = up) from which the shot came: that third of the crown is freshly broken and bright"""
    g = np.random.RandomState(seed); m = 14 if k.lod == 0 else 8; t = np.arange(m) * 2 * np.pi / m; a = g.uniform(-1, 1, (4, 12)); J = lambda i: np.interp(t / (2 * np.pi) * 12, np.arange(13), np.r_[a[i], a[i][:1]])
    rr = [r * (2.1 + 0.45 * J(0)), r * (1.38 + 0.20 * J(1)), r * (1.02 + 0.16 * J(1)), r * (0.84 + 0.14 * J(2))]; x = [np.full(m, -0.45), r * (0.26 + 0.17 * J(3)), r * (0.20 + 0.15 * J(3)), np.full(m, 0.12)]
    V = np.vstack([np.column_stack([x_, q * np.cos(t), q * np.sin(t)]) for x_, q in zip(x, rr)]); T = np.clip(0.5 + V[:, 1:] / (5.4 * r), 0, 1); i = np.arange(m); j = (i + 1) % m; pc = K.Piece()
    F = np.vstack([np.vstack([np.column_stack([i, j, j + m]), np.column_stack([i, j + m, i + m])]) + m * q for q in range(3)]); pc.put(V, T, F, pc.chart(5.4 * r, 5.4 * r, 'torn'), 45.0)
    D = np.vstack([V[3 * m:], [[0.12, 0, 0]]]); pc.put(D, 0.5 + D[:, 1:] / (2.4 * r), np.column_stack([i, j, np.full(m, m)]), pc.chart(2.4 * r, 2.4 * r, 'pit'), 45.0)
    with k.at(p, K.geo.look_frame(n)), k.use(lit=np.radians(lit)): k.emit(pc, upto)


def gouge(k, p, n, r, d, seed=1, upto=1):
    """a shot that struck too flat to go in: a long furrow along d with a crest of metal pushed up at its far end. No hole"""
    g = np.random.RandomState(seed); m = 16 if k.lod == 0 else 8; t = np.arange(m) * 2 * np.pi / m; j = g.uniform(-1, 1, (3, m)); c, s_ = np.cos(t), np.sin(t); wd = 0.72 + 0.34 * c; far = np.clip(0.5 + 0.5 * c, 0, 1) ** 2
    L = lambda q, up, i, a: np.column_stack([up, r * (0.35 + 3.3 * q * c + a * j[i]), r * (1.25 * q * s_ * wd + a * 0.7 * j[i - 1])]); V = np.vstack([L(1.0, np.full(m, -0.3), 0, 0.22), L(0.80, r * (0.05 + 0.40 * far * (1 + 0.5 * j[2])), 1, 0.12), L(0.60, r * (0.03 + 0.05 * far), 1, 0.08), [[0.02 * r, 0.5 * r, 0]]])
    T = np.clip(0.5 + V[:, 1:] / (np.array([8.4, 3.4]) * r), 0, 1); i = np.arange(m); q = (i + 1) % m; pc = K.Piece(); F = [np.vstack([np.column_stack([i, q, q + m]), np.column_stack([i, q + m, i + m])]) + m * e for e in range(2)] + [np.column_stack([i + 2 * m, q + 2 * m, np.full(m, 3 * m)])]
    pc.put(V, T, np.vstack(F), pc.chart(8.4 * r, 3.4 * r, 'gouged'), 45.0); x = np.asarray(n, float) / np.linalg.norm(n); y = np.asarray(d, float); y = y - x * (x @ y); y /= np.linalg.norm(y)
    with k.at(p, np.stack([x, y, np.cross(x, y)], 1)): k.emit(pc, upto)


def ragged(p0, p1, n, amp, seed):
    """points of a torn edge from p0 to p1 (2D), both ends left out"""
    g = np.random.RandomState(seed); p0, p1 = np.asarray(p0, float), np.asarray(p1, float); d = p1 - p0; q = np.array([-d[1], d[0]]) / np.linalg.norm(d); t = (np.arange(1, n) + g.uniform(-0.25, 0.25, n - 1)) / n
    return [tuple(p0 + d * a + q * amp * ((-1) ** i * 0.6 + b)) for i, (a, b) in enumerate(zip(t, g.uniform(-0.6, 0.6, n - 1)))]


def turned(p, deg):
    """warp: turned round the upright axis through p"""
    p = np.append(np.asarray(p, float)[:2], 0.0); Q = R('z', deg); return lambda V: (V - p) @ Q.T + p


def crumple(c, r, amp, seed=3, f=0.16):
    """warp: buckled within r of c, up to amp"""
    c = np.asarray(c, float)
    def fn(V): w = np.exp(-(np.linalg.norm(V - c, axis=1) / r) ** 2 * 1.6)[:, None]; return V + w * amp * np.column_stack([K.nfbm(V[:, 0] * f, V[:, 1] * f, V[:, 2] * f, 2, seed=seed + i) for i in range(3)]) * 2.4
    return fn


def flatslats(k, c, w, h, n, mat='slats', upto=3):
    """grille or louvre from LOD2 on: one flat panel whose slats are painted; c = middle in the current frame, w along x, h along y. slats run along x, slats2 along y"""
    with k.use(sn=n): k.ext(rect(-w / 2 + c[0], -h / 2 + c[1], w / 2 + c[0], h / 2 + c[1]), c[2] - 0.2, c[2] + 0.9, mat, 'z', 0, 0, caps=(0, 1), upto=upto)


def intake(k, x0, y0, x1, y1, h=1.5, n=8, w=1.0):
    """air intake in the deck: dark pit, frame, n upright bars along y. From 40 degrees above, from the front and from behind alike, two fifths of it show the dark
    between them; the kit's slats lean forward and close up when one looks from the rear"""
    f = 1.4; k.ext(rect(x0 + 0.4, y0 + 0.4, x1 - 0.4, y1 - 0.4), 0.05, h * 0.36, 'pit', 'z', 0, 0, caps=(0, 1), upto=0)
    for a in ((x0, y0, x1, y0 + f), (x0, y1 - f, x1, y1), (x0, y0 + f, x0 + f, y1 - f), (x1 - f, y0 + f, x1, y1 - f)): k.ext(rect(*a), 0, h * (1.0 if a[0] == x0 and a[2] == x1 else 0.96), 'paint', 'z', 0.2, 0, caps=(0, 1), upto=0)
    p = (x1 - x0 - 2 * f) / n
    for i in range(n):
        q = x0 + f + (i + 0.5) * p
        with k.inst('bar'): k.ext([(q - w / 2 - 0.12, h * 0.33), (q + w / 2 + 0.12, h * 0.33), (q + w / 2, h * 0.90), (q - w / 2, h * 0.90)], y0 + f, y1 - f, 'bar', 'y', 0, 0, caps=(0, 0), upto=0)


def axe(k, p, d, up, n):
    """the kit's axe with a haft that stands clear of the head's cheeks"""
    with k.at(p, K.geo.look_frame(d, up)):
        k.ext([(-1.0, -2.2), (1.2, -1.8), (1.4, 1.4), (2.2, 5.6), (-1.8, 5.6), (-1.0, 1.4)], -0.02, 1.38, 'dark', 'z', 0.25, 0, upto=1); k.pipe([(-1.6, 0, 0.9), (n * 0.5, 0.3, 0.9), (n - 3, -0.3, 0.9), (n, -0.9, 0.9)], 0.78, 'wood', 6, steps=1, upto=1)


def towcable(k, pts, clamps=(), r=0.62, upto=1, up=(0, 0, 1), ends=(1, 1)):
    """tow cable along pts; at both ends a thimble eye that lies flat on the plate (normal up), hung over a stud with a washer"""
    q = K.smooth_path(pts, 2); k.pipe(pts, r, 'cable', 5, steps=2, caps=False, upto=upto); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    for e, i, j in ((0, 0, 1), (1, -1, -2)):
        if not ends[e]: continue
        d = q[i] - q[j]; d /= np.linalg.norm(d)
        with k.at(q[i], K.geo.look_frame(d, up)), k.inst('thimble'):
            k.turn([(-3.4, 0.7), (-3.0, 1.0), (0.2, 1.0), (0.7, 0.75)], 'dark', 6, upto=0); k.torus(1.75, 0.52, 'dark', 'z', (2.1, 0, 0), n=10, m=4, upto=0)
            k.turn([(-1.3, 0.8), (0.55, 0.8), (0.7, 0.6), (0.7, 0)], 'paint', 8, axis='z', c=(2.1, 0, 0), upto=0)
    for t in clamps:
        c = [np.interp(t * s[-1], s, q[:, i]) for i in range(3)]; a, b = [np.array([np.interp(np.clip(t * s[-1] + e, 0, s[-1]), s, q[:, i]) for i in range(3)]) for e in (-0.6, 0.6)]
        with k.at(c, K.geo.look_frame(b - a, up)), k.inst('clampw'): k.ext(rect(-0.9, -1.5, 0.9, 1.5), -0.8, 0.95, 'dark', 'z', 0.2, 0, caps=(0, 1), upto=0)


def jacket(k, x0, x1, r, joint, n=20):
    """thermal sleeve in two lengths with a clamp over the joint and a screwed seam along the top"""
    k.turn([(x0, r - 0.6), (x0 + 0.4, r), (x1 - 0.4, r), (x1, r - 0.6)], 'sleeve', n); x = joint
    k.turn([(x - 1.0, r - 0.05), (x - 0.7, r + 0.4), (x + 0.7, r + 0.4), (x + 1.0, r - 0.05)], 'dark', 16, upto=0); k.ext(rect(x - 0.7, -1.0, x + 0.7, 1.0), r, r + 1.3, 'dark', 'z', 0.2, 0, caps=(0, 1), upto=0)
    k.ext(rect(x0 + 1.5, -0.7, x1 - 1.5, 0.7), r - 0.3, r + 0.22, 'sleeve', 'z', 0.12, 0, caps=(0, 1), upto=0)


def peri(k, c, yaw=0.0, w=4.4, h=2.5, d=2.4, upto=1):
    """vision block, cheaper than the kit's: sloped housing with a brow, glass"""
    with k.at(c, R('z', yaw)), k.inst('pw%.1f%.1f' % (w, h)):
        k.ext([(-d / 2, -0.4), (d * 0.42, -0.4), (d * 0.42, h * 0.84), (d * 0.62, h * 0.86), (d * 0.60, h), (0, h), (-d / 2, h * 0.5)], -w / 2, w / 2, 'paint', 'y', 0.18, 0, upto=upto)
        k.box(d * 0.42 - 0.05, -w / 2 + 0.45, 0.25, d * 0.42 + 0.2, w / 2 - 0.45, h * 0.80, 'glass', 0, 0, axis='x', upto=0)


def with_dots(k, pts, f, *a, **kw):
    """f(k, ...) with bolt heads printed at pts"""
    with k.printed(pts, 0.65): f(k, *a, **kw)


def bin_(k, x0, x1, y0=55.0, y1=67.6, z0=49.5, zs=55.2, z1=60.5, latches=2, lid=True):
    """stowage bin on the fender whose lid follows the sloped hull side; outside = +y"""
    sl = 4.0
    k.ext(rect(y0, z0 - 0.4, y1, zs + 0.2), x0, x1, 'paint', 'x', 0.3, 0, upto=2)
    with only(k, lid):
        k.ext([(y0 + 2.4, zs), (y1 + 0.45, zs), (y1 + 0.45, zs + 1.3), (y1 - sl, z1 - 0.1), (y0 + 2.4, z1 + 0.3)], x0 - 0.3, x1 + 0.3, 'paint', 'x', 0.35, 0, upto=2)
        for i in range(latches):
            x = x0 + (x1 - x0) * (i + 0.5) / latches
            with k.at((x, y1, zs)), k.inst('binlatch'): bx(k, -0.9, -0.1, -2.7, 0.9, 0.95, 0.9, 'dark', 0.15, 'z', upto=0)
        grip(k, ((x0 + x1) / 2, y1 - sl / 2 + 0.3, (zs + 1.3 + z1) / 2), (1, 0, 0), 5.0, 1.3, (0, 0.72, 0.70))


def openlid(k, x0, x1, deg, y0=55.0, y1=67.6, zs=55.2, z1=60.5, seed=4, mat='paint', up=1):
    """the bin's lid torn up round its inner edge and buckled, the dark inside of the box"""
    k.ext(rect(x0 + 0.8, y0 + 0.8, x1 - 0.8, y1 - 0.8), zs - 0.2, zs + 0.27, 'pit', 'z', 0, 0, caps=(0, 1), upto=min(up, 2)); hinge = np.array([0, y0 + 1.0, z1 + 0.2]); Q = R('x', deg)
    g = np.random.RandomState(seed); q = np.array([(y0, z1 + 0.3), (y1 - 4.0, z1), (y1 + 0.5, zs + 1.3), (y1 + 0.5, zs - 0.6)]); G = np.array([[(x, y, z) for x in np.linspace(x0 - 0.3, x1 + 0.3, 5)] for y, z in q]); G += g.uniform(-1, 1, G.shape) * [0.3, 0.8, 0.9]
    sheet(k, (G - hinge) @ Q.T + hinge, 0.5, mat, Q @ np.array([0, 0.5, 0.8]), upto=up)


def wheel(k, r=WR, w=5.2, gap=4.4, n=22):
    """dual road wheel round y, outer face at +y: solid tyre, rim flange, dished alloy disc, bolted hub with a flat cap. From LOD1 on the far tyre is one
    drum with a closed dark back, so that no wheel is ever a hoop with daylight in it"""
    rim = r - 2.5; yo, yi = (gap + w) / 2, -(gap + w) / 2; o = yo + w / 2; h = w / 2; L = k.lod
    ci = lambda q, m, y, f=0.0: [(q * np.cos(2 * np.pi * (i + f) / m), y, q * np.sin(2 * np.pi * (i + f) / m)) for i in range(m)]
    if L == 3:
        with finer(k, 0):
            with k.use(td=0.3, wf=rim / r): k.turn([(yi - h, r), (o, r)], 'rubber', 7, axis='y'); k.turn([(yi - h, 0), (yi - h, r)], 'wheelface', 6, axis='y')
            with k.use(wf=rim / r): k.turn([(o, r), (o - 1.4, 0)], 'wheelface', 7, axis='y')
        return
    if L == 0:
        with k.use(wear=0.8): k.turn([(-h, rim), (-h, r - 0.3), (h - 0.8, r), (h, r - 0.9), (h, rim - 0.05)], 'rubber', n, axis='y', c=(0, yo, 0))
        k.turn([(-h, rim), (-h, r - 0.2), (h, r - 0.2), (h, rim)], 'rubber', 12, axis='y', c=(0, yi, 0))
        with k.printed(ci(rim - 0.95, 20, o - 0.4) + ci(r * 0.385, 10, o - 3.2) + ci(r * 0.15, 6, o - 0.6), 0.5):
            k.turn([(o - 0.03, rim), (o - 0.7, rim - 1.8), (o - 3.4, r * 0.47), (o - 3.2, r * 0.30)], 'paint', n, axis='y'); k.turn([(o - 3.3, r * 0.315), (o - 1.1, r * 0.275), (o - 0.6, r * 0.22), (o - 0.6, 0)], 'paint', 14, axis='y')
        with k.use(td=0.3): k.turn([(yi + h - 0.4, r * 0.8), (yo - h + 0.4, r * 0.8)], 'paint', 8, axis='y'); k.turn([(yi - h + 1.0, 0), (yi - h + 0.4, rim + 0.4)], 'paint', 8, axis='y')
        return
    m = 14 if L == 1 else 10
    with finer(k, 0):
        with k.use(wear=0.8): k.turn([(-h, r - 0.2), (h - 0.4, r), (h, rim - 0.05)] if L == 1 else [(-h, r - 0.1), (h, r), (h, rim - 0.05)], 'rubber', m, axis='y', c=(0, yo, 0))
        with k.printed(ci(rim - 0.95, 20, o - 0.4) + ci(r * 0.15, 6, o - 0.6), 0.5):
            k.turn([(o - 0.03, rim), (o - 0.7, rim - 1.8), (o - 3.3, r * 0.30)] if L == 1 else [(o - 0.03, rim), (o - 3.0, r * 0.28)], 'paint', m, axis='y')
            k.turn([(o - 3.3, r * 0.315), (o - 0.7, r * 0.25), (o - 0.6, 0)] if L == 1 else [(o - 3.0, r * 0.29), (o - 0.7, 0)], 'paint', 8 if L == 1 else 5, axis='y')
        with k.use(td=0.35, wf=rim / r): k.turn([(yi - h, 0), (yi - h, r - 0.2)], 'wheelface', 8, axis='y'); k.turn([(yi - h, r - 0.2), (yo - h, r - 0.2)], 'rubber', 8 if L == 1 else 6, axis='y')


SKX = [118, 80, 42, 4, -34, -72, -108]


def panel(i, z1=49.5, z0=30.5):
    """outline (x, z) and corner radii of skirt panel i"""
    x1, x0 = SKX[i] - 0.15, SKX[i + 1] + 0.15; m = (x0 + x1) / 2; t = z1 - 0.4
    if i == 0: return [(x0, z0), (x1 - 9, z0), (x1, z0 + 8), (x1, t), (x0, t)], [1.2, 3, 3, 0, 0]
    if i == 5: return [(x0, z0 + 6), (x0 + 7, z0), (x1, z0), (x1, t), (x0, t)], [3, 3, 1.2, 0, 0]
    if i in (1, 4): return [(x0, z0), (m - 6, z0), (m - 4.5, z0 + 4.5), (m + 4.5, z0 + 4.5), (m + 6, z0), (x1, z0), (x1, t), (x0, t)], [1.2, 1, 1, 1, 1, 1.2, 0, 0]
    return [(x0, z0), (x1, z0), (x1, t), (x0, t)], [1.2, 1.2, 0, 0]


def skirts(k, st='', lost=(), torn=(), hang=()):
    """six rubber panels with steel stiffeners, foot steps cut into two of them, the ends cut to clear idler and sprocket; outer face at y 72.6. Damaged: panels
    lost (a bent stiffener stays), torn off halfway, or hanging by their front corner"""
    y, z1, z0 = 72.6, 49.5, 30.5; d = st == 'dmg'
    if k.lod == 3:          # one sheet a side; damaged: what is left of it
        with only(k, not d), k.inst('sheet3'): k.ext([(-108, 37), (-101, 30.5), (109, 30.5), (118, 38.5), (118, 50.6), (-108, 50.6)], y - 1.2, y - 0.1, 'skirt', 'y', 0, 0)
        with only(k, d): [k.ext(rect(SKX[i + 1], 41 if i in torn else 31, SKX[i], 50.6), y - 1.2, y - 0.1, 'skirt', 'y', 0, 0, caps=(0, 1), upto=-1 if i in lost else 3) for i in range(6)]
        return
    with k.inst('rail'): bx(k, SKX[-1], y - 1.7, z1 - 2.6, SKX[0] - 0.5, y - 0.8, z1 + 0.5, 'paint', 0.25, 'x', upto=1)
    flat = lambda V: V; bend = lambda V: V + np.column_stack([0.10 * (47 - V[:, 2]), -0.012 * (47 - V[:, 2]) ** 2, 0 * V[:, 2]]) * (V[:, 2:3] < 47)
    for i in range(6):
        x1, x0 = SKX[i] - 0.15, SKX[i + 1] + 0.15; p, r = panel(i); a = 1.1 * (0.5 + 0.5 * np.sin(i * 2.4 + 1)); j = 0.1 * (i % 2); whole = not d or i not in tuple(lost) + tuple(torn) + tuple(hang); dots = [(x, y + 0.45, z1 - 1.8) for x in np.arange(x0 + 2.2, x1 - 1, 5.6)]
        with k.at((0, y, z1), R('x', a)), k.at((0, -y, -z1)):
            with only(k, whole), k.inst('panel%d' % i): k.ext(rounded(p, r, 1), y - 0.9 - j, y - j, 'skirt', 'y', 0.25, 0, upto=3)
            with only(k, not d or i not in hang), k.inst('strip%d' % i), k.printed(dots, 0.55): k.ext(rect(x0 + 0.4, z1 - 2.8, x1 - 0.4, z1 - 0.8), y - 0.2, y + 0.40, 'paint', 'y', 0.15, 0, caps=(0, 1), upto=1)
            for e, q in enumerate((0.22, 0.78)):          # upright stiffeners
                bent = d and i in lost and e
                with only(k, whole or bent), k.at((x0 + (x1 - x0) * q, 0, 0)), k.inst('stiff'), k.warp(bend if bent else flat):
                    with k.printed([(0, y + 0.32, z) for z in (35, 40, 45)], 0.5): k.ext(rect(-1.0, z0 + 2.2, 1.0, z1 - 2.8), y - 0.2, y + 0.3, 'paint', 'y', 0.12, 0, caps=(0, 1), upto=0)
        if i in torn:          # the lower half is ripped away
            q = [(x1, z1 - 0.4), (x0, z1 - 0.4), (x0, z1 - 7)]; e = ragged(q[2], (x1 - 7, z0 + 1), 9, 1.7, 40 + i)
            with only(k, d), k.warp(lambda V: V + np.column_stack([0 * V[:, 0], 0.013 * np.clip(47 - V[:, 2], 0, 30) ** 2 * np.sin(V[:, 0] * 0.16 + i), 0 * V[:, 0]])): k.ext(np.array(q + e + [(x1 - 5, z0 + 0.4), (x1 - 0.4, z0 + 2)]), y - 0.9, y, 'skirt', 'y', 0.12, 0, upto=2)
        if i in hang:
            with only(k, d), k.at((x1 - 1.5, y - 0.4, z1 - 1.5), R('y', -17) @ R('x', 6)), k.at((-x1 + 1.5, -y + 0.4, -z1 + 1.5)):
                k.ext(rounded(p, r, 1), y - 0.9, y, 'skirt', 'y', 0.25, 0, upto=2)
                with k.printed(dots, 0.55): k.ext(rect(x0 + 0.4, z1 - 2.8, x1 - 0.4, z1 - 0.8), y - 0.2, y + 0.40, 'paint', 'y', 0.15, 0, caps=(0, 1), upto=1)


def flap(k, x, z1, z0, seed, upto=2, torn=False):
    """rubber mudflap across the track at x: hangs on a bolted strip, its lower edge curls out, one corner has gone"""
    if k.lod == 3: return k.ext(rect(47, z0 + (z1 - z0) * 0.5 if torn else z0 + 1, 71.6, z1), x - 1.6, x - 0.8, 'skirt', 'x', 0, 0, upto=3)
    j = np.random.RandomState(seed).uniform(-1, 1, 5)
    def f(u, v, P):
        P[..., 0] -= 2.2 * v ** 2 * (0.6 + 0.4 * np.sin(3 * u + seed)) + 0.35 * np.sin(5 * u + seed) * v; q = np.clip(u - 0.62, 0, 1) / 0.38 * smoothstep(0.55, 1.0, v); P[..., 2] += 4.2 * q + 0.7 * v * np.interp(u, np.linspace(0, 1, 5), j)
        if torn: P[..., 2] += smoothstep(0.3, 1.0, v) * (z1 - z0) * 0.62 * smoothstep(0.75, 0.2, u) * (1 + 0.3 * np.sin(17 * u))
        return P
    sheet(k, grid((x, 47, z1), (x, 71.6, z1), (x, 47, z0), (x, 71.6, z0), 5, 5, f), 0.7, 'skirt', (-1, 0, 0), upto=upto)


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
                with k.at((x, TY, z)), k.inst('roller'): k.turn([(-7.0, 0), (-7.0, RR), (7.0, RR), (7.0, 0)], 'rubber', 8, axis='y', upto=0)
        with k.tag('idler'), k.use(mud=0, spin=1.0), k.at((IDLER[0], TY, IDLER[1])): wheel(k, IR, 5.0, 4.8, 20)
        with k.tag('sprocket'), k.at((SPROCKET[0], TY, SPROCKET[1])):
            if k.lod < 3: k.sprocket(TEETH, PR, 4.0, 18.6)
            else:
                with finer(k, 0), k.use(wf=0.72): k.turn([(-11, PR), (10.5, PR)], 'track', 7, axis='y'); k.turn([(10.5, PR), (9.6, 0)], 'wheelface', 7, axis='y'); k.turn([(-11, 0), (-11, PR)], 'wheelback', 5, axis='y')


# ---------------------------------------------------------------- hull
GLACIS = ((124.5, 0, 49.95), R('y', 26.4))                     # frame on the glacis: x down the slope to the nose, z out of the plate
DECK = ((100, 0, 62.0), R('y', -0.592))                        # frame on the deck, which falls 2.5 u to the rear; x = hull x - 100
UPRIGHT = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float)  # a track link hung on the rear plate, tread outward
SLOPE = np.array([0, 11.9, 11.0]) / np.hypot(11.9, 11.0)       # outward normal of the sloped side plate, left
BAY = (-138.0, -58.0, 50.0)                                    # opening of the engine bay in the wreck's deck: x from, x to, half width
REARN = np.array([-9.9, 0, 4.0]) / np.hypot(9.9, 4.0)          # outward normal of the plate above the tail
LOUVRE = ((-112, 62.75, 54.95), R('z', 90) @ R('y', -47.1))     # exhaust louvre, left
FACE = LOUVRE[1] @ np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float)          # the same plane with z outward, x along the louvre
GUARD = [(118, 49.75), (135, 49.75), (142.5, 47.6), (148.6, 42.0), (147.7, 41.3), (141.8, 46.5), (134.8, 48.5), (118, 48.5)]          # mudguard's section (x, z)
# where shots went through (damaged state): on plates that own their texels
HIT = dict(side=(66, 62.4, 55.66), glacis=tuple(np.array(GLACIS[0]) + GLACIS[1] @ [-1.0, 13.9, 0.0]), deck=tuple(np.array(DECK[0]) + DECK[1] @ [-203, -27, 0.7]))
RAKE = dict(glacis=GLACIS[1] @ [-0.93, 0.36, 0.0], turret=(-0.96, 0.1, 0.27))          # two of them only raked the armour: the way they went


def rear_x(z): return -146 + (z - 49.6) * 0.404                # surface of the plate above the tail at height z


def tub(k, bay=False):
    """welded hull: tub between the tracks, upper hull over the full width, fender strips, weld beads. bay: the rear deck plate is open, down to the tub's floor plate"""
    # nose at x 147, belly at 20; the glacis runs on over the full width above z 50
    sa = 48.0 if k.lod == 0 else 20.0; P = [(147, 39), (124.5, 50), (-144, 50), (-141, 28), (-133, 20), (113, 20)]; n = len(P)
    k.armour([(x, -44, z) for x, z in P] + [(x, 44, z) for x, z in P], [list(range(n)), [n + i for i in range(n)][::-1]] + [[(i + 1) % n, i, n + i, n + (i + 1) % n]
        for i in range(n)], 'paint', 0.8, td={0: 0.16, 1: 0.16, 3: 0.05, 6: 0.2}, sa=sa)
    # upper hull with sloped sides, deck at 62, falling to 59.5 (three deck plates: the one under the turret gets few texels)
    D = [(100, 62.0), (58, 61.566), (-54, 60.409), (-142, 59.5)]; V = [(124.5, -68, 49.6), (124.5, 68, 49.6), (-146, 68, 49.6), (-146, -68, 49.6)] + [(x, y, z) for y in (57, -57) for x, z in D]
    F = [(0, 1, 4, 8), (1, 2, 7, 6, 5, 4), (2, 3, 11, 7), (3, 0, 8, 9, 10, 11), (4, 5, 9, 8), (5, 6, 10, 9), (6, 7, 11, 10), (3, 2, 1, 0)]; td = {5: 0.45, 7: 0.05}; mt = None
    if bay: V += [(x, y, z) for zz in (0, 1) for x, y in ((BAY[1], BAY[2]), (BAY[0], BAY[2]), (BAY[0], -BAY[2]), (BAY[1], -BAY[2])) for z in ((62.0 - (100 - x) * 0.01033, 50.3)[zz],)]; F[6:7] = [(6, 7, 13, 12), (7, 11, 14, 13), (11, 10, 15, 14), (10, 6, 12, 15)]; F += [(12, 13, 17, 16), (13, 14, 18, 17), (14, 15, 19, 18), (15, 12, 16, 19), (16, 17, 18, 19)]; td = {5: 0.45, 10: 0.05}; mt = {i: 'bay' for i in range(11, 16)}
    k.armour(V, F, 'paint', 0.8, td=td, sa=sa, mats=mt)
    with k.use(td=0.45): [bx(k, -146, s * 66, 48.4, 118, s * 71.5, 49.55, 'paint', 0.25, 'x', upto=3) for s in S]
    for s in S:
        with side(k, s, 'welds'):
            # beads end inside the corners and lie sunk into the chamfer, so that no end stands clear against the sky
            k.seam((122.0, 66.68, 50.55), (101.4, 57.45, 61.0), (0.5, 0.6, 0.7), 0.5); k.seam((145.2, 43.95, 39.78), (126, 43.95, 49.17), (0.3, 1, 0.4), 0.5)
            k.seam((-138.6, 56.48, 59.26), (96.8, 56.48, 61.69), (0, 0.5, 0.8), 0.45); k.seam((123.6, 8.2, 50.15), (123.6, 65.6, 50.15), (0.5, 0, 0.9), 0.45)


def bentguard(k, seed=7, mat='paint', amp=1.0, upto=2):
    """left mudguard hit from below: rolled up at its outer front corner, creased"""
    q = np.array([(118, 49.75), (127, 49.75), (135, 49.75), (142.5, 47.6), (148.6, 42.0)]); G = np.array([[(x, y, z) for y in np.linspace(43.8, 72.0, 5)] for x, z in q]); g = np.random.RandomState(seed); v, u = np.meshgrid(np.linspace(0, 1, 5), np.linspace(0, 1, 5), indexing='ij')
    w = (u * v) ** 1.5 * amp; G[..., 2] += 9.5 * w + g.uniform(-0.8, 0.8, G.shape[:2]) * v; G[..., 0] -= 5.0 * w; G[..., 1] -= 2.0 * w; sheet(k, G, 0.6, mat, (0, 0, 1), upto=upto)


def blownlouvre(k, mat='burn'):
    """left-hand form of the louvre with its middle blown out: slats torn and curled outward, a black hole behind"""
    w, h, n = 50, 12.4, 7; g = np.random.RandomState(5)
    with k.at(*LOUVRE):
        bx(k, 0.05, -w / 2 + 0.3, -h / 2 + 0.3, 0.6, w / 2 - 0.3, h / 2 - 0.3, 'pit', 0, 'x', upto=2)
        for a in ((-w / 2, -h / 2, w / 2, -h / 2 + 1), (-w / 2, h / 2 - 1, w / 2, h / 2), (-w / 2, -h / 2 + 1, -w / 2 + 1, h / 2 - 1), (w / 2 - 1, -h / 2 + 1, w / 2, h / 2 - 1)): k.ext(rect(*a), 0, 1.3, 'paint', 'x', 0.2, 0, caps=(0, 1), upto=2)
        for i in range(n):
            z = -h / 2 + 1 + (h - 2) * (i + 0.5) / n; c = 5 * g.uniform(-1, 1); m = 5 + 4 * np.sin(np.pi * (i + 0.5) / n) + g.uniform(0, 2)
            for a, b in ((-w / 2 + 1, c - m), (w / 2 - 1, c + m)):
                ys = np.linspace(a, b, 4); t = np.linspace(0, 1, 4) ** 2; q = g.uniform(2.0, 4.6), g.uniform(-2.5, 2.5)
                sheet(k, np.array([[(0.62 + o + t[j] * q[0], ys[j], z + e + t[j] * q[1]) for j in range(4)] for o, e in ((0.0, 0.5), (0.7, -0.5))]), 0.18, mat, (1, 0, 0.6), upto=1, rim=False)


def hull(k, st=''):
    d = st == 'dmg'; L = k.lod
    with k.tag('armour'), k.use(mud=22, wear=1.0): tub(k)
    with k.tag('ring'): k.turn([(58.8, 48.6), (61.9, 48.2), (61.9, 40)], 'paint', 40, axis='z', c=(*K.RING[:2], 0), upto=2)
    with k.tag('front'):
        for s in S:
            # mudguard that dips over the idler, rubber flap, lamp cluster on its bracket
            with only(k, not d or s < 0), side(k, s, 'guard'):
                if L == 3: k.ext([(118, 49.75), (135, 49.75), (147.8, 42.6), (147.8, 32), (146.6, 32), (145.6, 42.4), (134, 48.4), (118, 48.5)], 43.6, 72.0, 'paint', 'y', 0, 0, upto=3)
                else: k.ext(GUARD, 43.6, 72.0, 'paint', 'y', 0.25, 0, upto=3)
                with k.use(mud=30): k.mudflap(146.9, 47, 71.5, 31.5, 42.8, 1, 3)
            with side(k, s, 'front'):
                k.ext([(123, 49.4), (146.4, 38.8), (147.2, 41.2), (141.9, 46.6), (134.6, 48.8)], 43.85, 44.6, 'paint', 'y', 0, 0, upto=2)          # cheek down to the glacis
                bx(k, 124.5, 48.0, 49.6, 127.0, 66.5, 51.4, 'paint', 0.2, 'y', upto=2); lamp(k, (128.4, 52, 55.2), 3.1); lamp(k, (128.0, 59.6, 53.9), 1.9, False)
                tail(k, (127.4, 65.0, 52.9), (1, 0, 0), (1.4, 2.4, 2.4), 'amber'); hook(k, (141, 29, 35.2), 0, 1.15); eye(k, (117, 45, 53.4), (0, 1, 0), 2.8); eye(k, (110, 60.5, 56.0), (1, 0, 0), 2.6)
        with only(k, d): bentguard(k)
        with k.at(*GLACIS):
            for s in S:                                        # snow grousers in two racks: crossed bars under two straps
                with side(k, s, 'rack'):
                    if k.lod == 2: flatslats(k, (-3, 26, 0), 35, 12, 6, 'slats2', 2)          # far off: one panel with painted bars, else the glacis goes blank at 1700 u
                    for i in range(4):
                        with k.at((-15.5 + 8.4 * i, 26.0, 0)), k.inst('grouser'):
                            for a in (35, -35):
                                with k.at((0, 0, 0.1 if a > 0 else 0.75), R('z', a)): k.ext(rect(-0.75, -6.4, 0.75, 6.4), 0, 0.9, 'dark', 'z', 0, 0, caps=(0, 1), upto=1)
                    for y in (20.4, 31.6): bx(k, -20.5, y - 0.5, 0, 14.5, y + 0.5, 1.95, 'paint', 0.15, 'x', upto=1)
            with k.printed([(x, y, 0.55) for x in (-4.4, 7.4) for y in (-5.9, 0, 5.9)], 0.6): slab(k, -6, -7.5, 9, 7.5, 0, 0.55, corner=1.2, upto=1)          # access plate
        with k.at((84.5, -26, 61.6)):                          # driver's hatch, front right: lid that swings aside, three vision blocks before it
            k.ext(rounded(rect(-14.5, -13.5, 14.0, 13.5), 5.5, 2), 0, 1.0, 'paint', 'z', 0.3, 0, caps=(0, 1), upto=2)
            with k.use(scuff=0.7): k.hatch((0, 0, 0.9), 12, 1.5, yaw=90, shape=rounded(rect(-11.6, -12.2, 11.6, 12.2), 4.5, 2))
            for y, a in ((-8.4, -28), (0, 0), (8.4, 28)): peri(k, (18.4 - abs(y) * 0.16, y, -0.5), a, 6.2, 3.1, 3.0)
        with k.at(*DECK):                                      # left of the driver: filter unit's cover and a round cap
            with k.printed([(x, y, 0.7) for x in (-28.4, -17, -5.6) for y in (13.6, 25, 36.4)], 0.6): slab(k, -30, 12, -4, 38, 0, 0.7, corner=1.5, upto=1)
            [grip(k, (x, 25, 0.7), (0, 1, 0), 4.5) for x in (-26, -8)]
            k.turn([(0, 4.0), (0.9, 3.8), (1.0, 2.8), (1.6, 2.5), (1.6, 0)], 'paint', 12, axis='z', c=(-10, 46.5, 0), upto=1)
    with k.tag('deck'), k.use(oil=0.55, scuff=0.35), k.at(*DECK):
        # air intakes beside the turret's tail, hinged covers, the small grille in the middle of the rear deck
        for s in S:
            with side(k, s, 'intake%d' % s):          # own texels a side: only one side burns
                with k.tag('grilles'):          # a tag of their own: build.match_lods tones them apart from the covers beside them
                    if L < 1: intake(k, -190, 20, -160, 50)
                    else: flatslats(k, (-175, 35, 0), 30, 30, 8, 'slats2')
                with k.printed([(x, y, 0.7) for x in (-214.4, -194.6) for y in np.linspace(5.6, 48.4, 6)], 0.65): slab(k, -216, 4, -193, 50, 0, 0.7, corner=1.0, upto=1)
                for x in (-209, -200): bx(k, x - 1.6, 50.0, 0, x + 1.6, 52.4, 1.3, 'dark', 0.15, 'x', upto=0)
                grip(k, (-204.5, 14, 0.7), (1, 0, 0), 5); grip(k, (-204.5, 40, 0.7), (1, 0, 0), 5)
                k.turn([(0, 4.4), (1.0, 4.2), (1.2, 3.0), (2.0, 2.7), (2.0, 0)], 'paint', 12, axis='z', c=(-223.5, 44, 0), upto=1); grip(k, (-223.5, 44, 2.0), (1, 0, 0), 3.4, 0.9)
                with_dots(k, [(x, y, 0.7) for x in (-236.5, -220.5) for y in (21.5, 28.5, 35.5)], slab, -238, 20, -219, 37, 0, 0.7, corner=1.0, upto=1)
        with_dots(k, [(x, y, 0.7) for x in (-188.4, -161.6) for y in (-15.4, 0, 15.4)], slab, -190, -17, -160, 17, 0, 0.7, corner=1.0, upto=1)
        with k.tag('grilles'):
            if L < 1: k.grille(-238, -16, -219, 16, 0, 9, 'x', upto=0)
            else: flatslats(k, (-228.5, 0, 0), 19, 32, 9)
        for s in S: k.rod((-240.5, s * 9.5, 1.3), (-222.5, s * 3.2, 2.0), 0.75, 'paint', n=6, upto=1)          # gun crutch, folded forward
        bx(k, -224.5, -4.6, 0.75, -221, 4.6, 2.9, 'dark', 0.3, 'y', upto=1); k.rod((-240.5, -12, 1.3), (-240.5, 12, 1.3), 0.9, 'dark', n=7, upto=0)
        with only(k, d): crater(k, (-203, -27, 1.0), (0, 0, 1), 3.0, 12, lit=200)
    with k.tag('exhaust'), k.use(oil=0.3):
        for s in S:                                            # exhaust and cooling air leave through louvres high on both rear sides
            with only(k, not d or s > 0), side(k, s, 'exh'), k.use(heat=0.7):
                if L < 2: k.louvre(LOUVRE[0], 50, 12.4, 7, LOUVRE[1], 1.3)
                else:
                    with k.at(LOUVRE[0], FACE): flatslats(k, (0, 0, 0.3), 50, 12.4, 7)
        with only(k, d), k.mirror(), k.use(heat=0.9): blownlouvre(k)
    with k.tag('rear'):
        for s in S:
            with only(k, not d or s > 0), k.use(mud=30), side(k, s, 'rflap'): flap(k, -146.35, 48.9, 31.5, 3)
            with side(k, s, 'rear'):
                hook(k, (-142.2, 31, 33), 180, 1.15); bx(k, -148.4, 52.5, 50.3, -143, 64.5, 55.2, 'paint', 0.3, 'y', upto=2)
                with k.printed([(-148.2, y, 48.6) for y in (50, 56, 62, 68.5)], 0.55): bx(k, -148.1, 47.2, 47.4, -147.05, 71.3, 49.85, 'paint', 0.2, 'y', upto=0)          # strip that holds the flap
                tail(k, (-148.55, 56.0, 52.8), size=(0.3, 3.0, 3.0)); tail(k, (-148.55, 61.0, 52.8), size=(0.3, 3.0, 3.0), mat='amber'); eye(k, (rear_x(56.6), 48.6, 56.6), (0, 1, 0), 2.4, REARN)
        with only(k, d), k.use(mud=30), k.mirror(): flap(k, -146.35, 48.9, 31.5, 8, torn=True)
        k.stowbox(-149.0, 9, 35, -143, 37, 48.5, latches=0); [bx(k, -149.95, y - 1, 43.6, -149.2, y + 1, 47.7, 'dark', 0.15, 'z', upto=0) for y in (16, 30)]
        bx(k, -148.6, 38.5, 39, -143, 43.5, 48, 'paint', 0.3, 'z', upto=1)          # infantry telephone
        towcable(k, [tuple(np.array([rear_x(z), y, z]) + REARN * 0.75) for y, z in ((-37.5, 55.6), (-20, 53.6), (0, 52.6), (20, 53.6), (37.5, 55.6))], (0.12, 0.5, 0.88), upto=1, up=REARN)          # second cable, across the tail
        bx(k, -147.3, -5, 55.4, -143.4, 5, 58.0, 'paint', 0.25, 'y', upto=1); tail(k, (-147.5, 0, 56.7), size=(0.3, 6.0, 1.4), mat='lens')          # lamp over the number
        for z0, z1 in ((36.2, 38.6), (31.0, 33.0)):            # towing jaw in the middle, spare links on the right
            k.ext(rounded([(-149.4, -5), (-143, -6.5), (-143, 6.5), (-149.4, 5)], [2, 0, 0, 2], 2), z0, z1, 'paint', 'z', 0.3, 0, upto=1)
        k.rod((-147.4, 0, 30), (-147.4, 0, 40.4), 0.9, 'dark', n=8, upto=1)
        for i in range(2):
            with k.at((-145.5, -23, 35.6 + 6.9 * i), UPRIGHT), k.inst('spare'): spare(k)
        if k.lod == 2: bx(k, -148.2, -35.5, 32.4, -144.5, -10.5, 45.8, 'rubber', 0, 'x', upto=2)          # the four links as one dark block
        for z in (31.4, 46.2): bx(k, -149.0, -24.5, z, -143, -21.5, z + 1.2, 'dark', 0.2, 'x', upto=0)
    with k.tag('skirts'), k.use(mud=30):
        for s in S:
            with side(k, s): skirts(k, st, *(((1,), (2, 5), ()) if s > 0 else ((4,), (3,), (0,))))
    with k.tag('stowage'):
        if L == 3:
            for x0, x1, s in ((-84, 36, 1), (-84, -46, -1), (12, 50, -1)):
                with side(k, s): k.ext([(56, 49.5), (68, 49.5), (68, 56), (63.6, 60.4), (56, 60.8)], x0, x1, 'paint', 'x', 0, 0)
        else:
            for n, (x0, s) in enumerate(((-84, 1), (-43, 1), (-2, 1), (-84, -1), (12, -1))):
                with side(k, s), k.at((x0, 0, 0)):
                    with k.inst('bin%d' % (n % 2)), k.use(wear=(0.7, 1.6)[n % 2], rust=(0.35, 0.6)[n % 2]): bin_(k, 0, 38, lid=not (d and n == 1))
                    if n == 0 and L == 0: x = 23.6; k.pipe([(x, 68.35, 50.6), (x, 68.40, 56.6), (x, 63.7, 60.75), (x, 56.5, 61.1)], 0, 'strap', steps=1, sec=rect(-0.2, -1.1, 0.2, 1.1), up=(1, 0, 0), upto=0)          # webbing strap for a broken latch
        with only(k, d): openlid(k, -43, -5, 62, up=2)
        for s in S:
            with only(k, not d or s < 0), side(k, s, 'cable'): towcable(k, [(104, 65.6, 50.2), (88, 69.0, 50.2), (20, 69.8, 50.2), (-86, 69.6, 50.2)], (0.10, 0.42, 0.72))
        with only(k, d): towcable(k, [(58, 69.6, 50.2), (20, 69.8, 50.2), (-20, 69.8, 50.2), (-60, 70.2, 50.4), (-72, 73.4, 49.0), (-78, 74.0, 40.0), (-83, 73.8, 31.0)], (0.10, 0.45), ends=(0, 1), up=(0, 1, 0.01))          # parted, its end hangs over the skirts
        with k.at((-20, -62.6, 55.9), R('x', 48.4)):           # tools on the right side between the bins, on the sloped plate
            k.shovel((-24, 2.2, 0.4), (1, 0, 0), (0, 0, 1), 34); axe(k, (26, -3.6, 0.4), (-1, 0, 0), (0, 0, 1), 28); k.crowbar((-22, -5.7, 0.3), (1, 0, 0), (0, 0, 1), 44)
        with k.at((70, 62.6, 55.9), R('x', -48.4)):          # sledge hammer; damaged: its head and a splintered stub are left in the clip
            with only(k, not d): k.sledge((-14, 0, 0.4), (1, 0, 0), (0, 0, 1), 30)
            with k.at((2.8, 0, 0)): bx(k, -0.8, -1.4, 0, 0.8, 1.4, 2.6, 'dark', 0.2, 'y', upto=0)
            with only(k, d): k.box(-15.3, -3.2, 0.4, -12.7, 3.2, 3.0, 'dark', 0.5, axis='y', upto=1); k.pipe([(-13, 0, 1.7), (-9.5, 0.2, 1.7), (-8.2, 0.5, 1.6)], 0.62, 'wood', 6, steps=1, upto=1, scale=(1, 1, 0.35))
    with k.tag('hits'), only(k, d): crater(k, HIT['side'] + 0.2 * np.asarray(SLOPE), SLOPE, 2.5, 5, lit=165); gouge(k, HIT['glacis'] + GLACIS[1] @ [0, 0, 0.65 if k.lod == 0 else 0.05], GLACIS[1] @ [0, 0, 1.0], 2.9, RAKE['glacis'], 6)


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


def plate(k, i, th=1.4, gap=0.35, upto=2):
    """panel i of the spaced armour (between nodes i and i + 1), bent once, standing off the casting"""
    a, b = PLATE[i], PLATE[i + 1]; d = (b - a) / np.linalg.norm(b - a, axis=1, keepdims=True); n = np.column_stack([-d[:, 1], d[:, 0]]); n *= np.sign((n * (a + b)).sum(1, keepdims=True))
    z = np.array(PZ)[:, None]; V = []
    for q in (a + d * gap, b - d * gap): V += [np.hstack([q, z]), np.hstack([q - n * th, z])]
    # 0..2 outer front end, 3..5 inner front end, 6..8 outer rear end, 9..11 inner rear end
    k.armour(np.vstack(V), [(0, 6, 7, 1), (1, 7, 8, 2), (9, 3, 4, 10), (10, 4, 5, 11), (2, 8, 11, 5), (6, 0, 3, 9), (0, 1, 2, 5, 4, 3), (7, 6, 9, 10, 11, 8)], 'paint', 0.38,
        td={2: 0.05, 3: 0.15, 5: 0.2}, upto=upto, sa=48.0 if k.lod == 0 else 20.0)


def joint(k, i, w=1.6):
    """strip behind the joint at node i of the spaced armour, its outside only: 4 triangles"""
    d = (PLATE[i + 1] - PLATE[i - 1]); d /= np.linalg.norm(d, axis=1, keepdims=True); V = np.vstack([np.column_stack([PLATE[i] * 0.957 + d * e, PZ]) for e in (-w, w)]); V[[2, 5]] += (V[[1, 4]] - V[[2, 5]]) * 0.16; T = np.array([(u, v) for u in (0, 1) for v in (0, 0.5, 1)], float); pc = K.Piece()
    F = np.array([f for j in (0, 1) for f in ((j, j + 1, j + 4), (j, j + 4, j + 3))]); n = np.cross(V[F[0, 1]] - V[F[0, 0]], V[F[0, 2]] - V[F[0, 0]]); pc.put(V, T, F if n[1] > 0 else F[:, ::-1], pc.chart(2 * w, 12, 'pit'), 60.0); k.emit(pc, 1)


def on_plate(i, t, z):
    """point and outward normal on panel i, t along it, at height z"""
    a, b = PLATE[i], PLATE[i + 1]; j = 0 if z < PZ[1] else 1; f = (z - PZ[j]) / (PZ[j + 1] - PZ[j]); q = [p[j] + (p[j + 1] - p[j]) * f for p in (a, b)]; p = q[0] + (q[1] - q[0]) * t
    u = np.append(b[j] - a[j], 0); v = np.append(a[j + 1] - a[j], PZ[j + 1] - PZ[j]); n = np.cross(v, u); n *= np.sign(n[0] * p[0] + n[1] * p[1]); return np.append(p, z), n / np.linalg.norm(n)


def casting():
    """rows of the cast turret, bottom to top: 7 loops of 72 points"""
    A, C = outline_n(BODY, EDGE), outline_n(CAP, EDGE); L = []
    for f, z, zf, sc in ((0, 0.4, 0.4, 0.87), (0, 11.0, 11.0, 1.0), (0.05, 21.0, 21.0, 0.985), (0.42, 31.0, 28.5, 1.0), (0.78, 38.2, 34.5, 1.0), (0.95, 40.9, 39.6, 1.0), (1, ROOF, ROOF, 1.0)):
        q = (A + (C - A) * f) * sc; w = np.clip((q[:, 0] - 14) / 26, 0, 1); lip = np.abs(np.abs(A[:, 1]) - 22.2) < 0.01; q[lip, 1] = np.sign(q[lip, 1]) * 22.2; back = np.abs(A[:, 0] - 36) < 0.01; q[back, 0] = 36 if z < 32 else 29 if z < 39 else q[back, 0]
        L.append(np.column_stack([q, z + (zf - z) * w]))
    return np.array(L)


CAST = casting()


def on_cast(x, r):
    """point of the casting's left side at x on row r (2 .. 5, between rows too), and its outward normal: what stands on the armour must stand on its real surface"""
    i = int(r); Q = CAST[i] + (CAST[i + 1] - CAST[i]) * (r - i); n = len(Q); c = [j for j in range(n) if Q[j, 1] > 24 and (Q[j, 0] - x) * (Q[(j + 1) % n, 0] - x) <= 0][0]
    a, b = Q[c], Q[(c + 1) % n]; t = (x - a[0]) / (b[0] - a[0]); v = np.cross(b - a, CAST[i + 1][c] - CAST[i][c]); v *= np.sign(v[1]); return a + (b - a) * t, v / np.linalg.norm(v)


LOST = {'dmg': ((-1, 3),), 'wreck': ((-1, 3), (1, 2), (-1, 0))}          # panels of the spaced armour that are gone: (side, panel)


def shell(k, st=''):
    L = k.lod; W = st == 'wreck'
    with k.tag('shell'), k.use(cast=0.6, wear=0.9, cover=1):
        if L == 3 and not W:          # one skin through the outer faces of the spaced armour: the number and the paint are where they are on the near levels
            o = lambda q: np.array(q + [(x, -y) for x, y in q[::-1]]); r = [PLATE[:, 0] * 0.87] + [PLATE[:, j] for j in range(3)] + [np.array([(31, 22.2), (21, 32), (1, 37.4), (-36, 36.6), (-56, 29)])]
            Q = [np.column_stack([o([tuple(p) for p in q]), np.full(10, z)]) for q, z in zip(r, (0.4, *PZ, ROOF))]
            with finer(k, 0): k.loft(Q, 'paint', caps=(0, 1), split=2, sa=30.0, upto=3)
            return
        with k.use(td=0.45): k.loft(CAST[:3], 'paint', caps=(0, 0), split=6, upto=3)          # behind the spaced armour
        k.loft(CAST[2:], 'paint', caps=(0, 1), split=6, hole=(*HATCH, 14.6), upto=3, row_lod=not (W and L == 1))          # the wreck keeps the edge of its roof at 700 u, or it turns bright there
        # roof plate over the port, falling to the front
        k.prism([(22, -22.6), (46.5, -22.6), (46.5, 22.6), (22, 22.6)], [(22, -22.0), (45.8, -22.0), (45.8, 22.0), (22, 22.0)], [36.5, 35.5, 35.5, 36.5], [ROOF - 0.1, 37.2, 37.2, ROOF - 0.1], 'paint', 0.6, upto=3)


def applique(k, st=''):
    L = k.lod; lost = LOST.get(st, ()); W = st == 'wreck'; bend = lambda V: V + np.column_stack([-0.02 * np.clip(V[:, 0] - 20, 0, 40) ** 1.4, 0.05 * np.clip(V[:, 0] - 18, 0, 40) ** 1.5, 0.02 * np.clip(V[:, 0] - 20, 0, 40) ** 1.4])
    with k.tag('applique'), k.use(wear=1.2):
        if L == 3 and not W: return
        for s in S:                                            # own texels a side: the number stands on panel 2
            with side(k, s, 'app%d' % s):
                for i in range(4):
                    with only(k, (s, i) not in lost), k.warp(crumple((-52, 52, 20), 26, 1.6, 9) if W and i == 3 else bend if st and s > 0 and i == 0 else lambda V: V): plate(k, i, upto=3)
        for s in S:                                            # carrier rail behind each joint: the slit is dark, and no sun falls through it on the casting
            with side(k, s, 'rails'):
                for i in (1, 2, 3):
                    with only(k, not W and not {(s, i), (s, i - 1)} & set(lost) and not (st and s > 0 and i == 1)): joint(k, i)
        P = ((0, (0.2, 0.8)), (1, (0.12, 0.88)), (2, (0.08, 0.92)), (3, (0.14, 0.84)))
        for s in S:
            with side(k, s, 'studs'):
                for i, ts in P:
                    for t in ts:
                        for z in (10.2, 25.6):
                            with only(k, not W and (s, i) not in lost and not (st and s > 0 and i == 0)): stud(k, *on_plate(i, t, z))
        for s, i in lost or LOST['dmg']:                       # the bare shock mounts of a panel that is gone
            with only(k, bool(st)), side(k, s, 'mount'):
                for t in dict(P)[i]:
                    for z in (10.2, 25.6):
                        p, n = on_plate(i, t, z)
                        with k.inst('mount'): k.rod(p - n * 7, p - n * (1.4 if z < 20 else 3.0), 1.25, 'dark', n=7, upto=0 if not W else 1)
        with only(k, st == 'dmg'), k.mirror():                 # and the armour behind it: no brush ever got there, so primer and bare steel, no paint and no lime wash
            sheet(k, np.array([[p + n * 0.55 for x in np.linspace(-37.0, -57.0, 5) for p, n in [on_cast(x, r)]] for r in (0.35, 1.0, 2.0)]), 0.8, 'primer', (0, 1, 0), upto=2)
        # hinged lid of the ammunition port, left
        p, n = on_plate(3, 0.5, 13.0); u = np.append(PLATE[4][0] - PLATE[3][0], 0); u /= np.linalg.norm(u)
        with k.at(p, np.stack([u, np.cross(n, u), n], 1)):
            k.ext(rounded(rect(-7.5, -5.4, 7.5, 5.4), 1.6, 2), -0.1, 0.8, 'paint', 'z', 0.25, 0, caps=(0, 1), upto=1); grip(k, (0, 2.5, 0.8), (1, 0, 0), 4.5)
            for x in (-4.2, 4.2): k.rod((x - 2, -5.6, 0.6), (x + 2, -5.6, 0.6), 0.6, 'dark', n=6, upto=0)


THIT = ((1, 1, 0.42, 25.5, 2.3), (-1, 2, 0.20, 20.6, 2.6), (1, 3, 0.80, 21.5, 1.9))          # shots into the spaced armour: side, panel, share along it, height, bore


def thit(i):
    """point, normal and bore of turret hit i, in the turret's frame"""
    s, j, t, z, r = THIT[i]; p, n = on_plate(j, t, z); m = np.array([1, s, 1.0]); return p * m, n * m, r


def turret(k, st=''):
    d = st == 'dmg'; L = k.lod; shell(k, st); applique(k, st); far = L == 3
    with k.tag('hits'), only(k, d):
        for i in range(3):
            p, n, r = thit(i)
            if i == 1: gouge(k, p + n * 0.05, n, r, RAKE['turret'], 21)
            else: crater(k, p + n * 0.1, n, r, 20 + i, lit=(140, 0, 190)[i])
    with k.tag('sights'):
        # EMES 18: armoured housing with a deep window under a hood
        x0, x1, x2, y0, y1, zb, zt = 8, 32, 37.5, -31, -10, 33.0, ROOF + 8.4; V = [(x0, y0, zb), (x1, y0, zb), (x1, y1, zb), (x0, y1, zb), (x0 + 1.5, y0 + 1.8, zt), (x1, y0 + 1.8, zt - 0.8), (x1, y1 - 1.8, zt - 0.8), (x0 + 1.5, y1 - 1.8, zt)]
        if far: V = [(x + 3.5 * (x > 20), y, z) for x, y, z in V]
        k.armour(V, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], 'paint', 0.7, td={1: 0.2} if not far else None, upto=3, mats={1: 'glass'} if far else None)
        if not far:
            bx(k, x1 - 0.5, y0 + 1.6, zt - 2.4, x2 + 1.2, y1 - 1.6, zt - 1.0, 'paint', 0.35, 'y', upto=2); bx(k, x1 - 0.5, y0 + 0.5, zb + 2.5, x2 - 0.4, y1 - 0.5, ROOF + 0.6, 'paint', 0.35, 'y', upto=2)
            for y in (y0 + 2.05, y1 - 3.85): bx(k, x1 - 0.25, y, ROOF - 1, x2, y + 1.8, zt - 1.6, 'paint', 0.3, 'z', upto=1)
            bx(k, x1 + 0.1, -17.2, ROOF, x2 - 1.2, -15.9, zt - 1.6, 'paint', 0.2, 'z', upto=0)
            with only(k, not d): k.box(x1 + 0.5, y0 + 3, ROOF + 0.4, x1 + 0.9, y1 - 3, zt - 2.2, 'glass', 0, 0, axis='x', upto=2)
            with only(k, d):                                   # its window is shot in: a dark box with a few splinters left in the frame
                k.box(x1 + 0.2, y0 + 3, ROOF + 0.4, x1 + 0.5, y1 - 3, zt - 2.2, 'pit', 0, 0, axis='x', upto=2)
                for q in ([(-28, 0.6), (-24.6, 0.6), (-27.9, 3.9)], [(-13, 5.7), (-13, 1.8), (-15.0, 5.7)], [(-28, 5.8), (-28, 4.6), (-22.4, 5.8)]): k.ext([(y, ROOF + z) for y, z in q], x1 + 0.6, x1 + 0.9, 'glass', 'x', 0, 0, caps=(0, 1), upto=0)
            for y in (y0 + 0.9, y1 - 0.9): bx(k, x2 - 5.5, y - 0.35, ROOF + 0.8, x2 + 1.5, y + 0.35, zt - 1.7, 'dark', 0.15, 'x', upto=0)          # shutters, open
            eye(k, (20, -20.5, zt - 0.4), (0, 1, 0), 2.0)
        with k.at((3.5, -4.5, 0)):                             # commander's panoramic periscope
            if far: bx(k, -4, -4, ROOF, 4, 4, ROOF + 10.8, 'paint', 0, 'z', upto=3)
            else:
                k.turn([(ROOF - 0.5, 5.4), (ROOF + 0.9, 5.2), (ROOF + 1.1, 4.1), (ROOF + 5.4, 3.9), (ROOF + 5.6, 3.5)], 'paint', 14, axis='z', upto=2)
                k.ext(rounded([(-3.4, -3.3), (2.6, -3.3), (3.6, -2.4), (3.6, 2.4), (2.6, 3.3), (-3.4, 3.3)], 0.8, 1), ROOF + 5.4, ROOF + 11.0, 'paint', 'z', 0.45, 0, upto=2)
                k.box(3.5, -2.1, ROOF + 6.6, 3.8, 2.1, ROOF + 10.1, 'glass', 0, 0, axis='x', upto=1); bx(k, 3.3, -2.7, ROOF + 10.2, 5.0, 2.7, ROOF + 10.7, 'paint', 0.15, 'y', upto=0)
    with k.tag('hatches'), k.use(scuff=0.6):
        c = (-14, -18, ROOF - 0.6); r = 15.5                   # commander's cupola, right
        if far:
            with finer(k, 0): k.turn([(0.0, r + 0.8), (3.0, r * 0.88), (4.6, r * 0.7), (4.6, 0)], 'paint', 8, axis='z', c=c, upto=3); k.turn([(ROOF - 0.5, 17.4), (ROOF + 2.0, 14.6)], 'paint', 8, axis='z', c=(*HATCH, 0), upto=3); k.turn([(ROOF + 0.6, 15.4), (ROOF + 0.6, 0)], 'plate', 8, axis='z', c=(*HATCH, 0), upto=3)
            k.hatch((*HATCH, ROOF + 1.8), 15.2, 1.8, open_=179, yaw=7)
        else:
            k.turn([(0.0, r + 1.0), (1.0, r + 0.6), (3.0, r * 0.88), (3.4, r * 0.82), (3.4, r * 0.66)], 'paint', 22, axis='z', c=c, upto=2)
            for i in range(8): q = np.radians(45 * i + 22.5); peri(k, (c[0] + r * 0.90 * np.cos(q), c[1] + r * 0.90 * np.sin(q), c[2] + 1.0), 45 * i + 22.5, 6.0, 2.9, 2.6)
            k.hatch((c[0], c[1], c[2] + 3.2), 11.4, 1.6, yaw=0)
            # loader's hatch, open: ring, padded rim, his station below it, lid laid flat on the roof with its cushion up
            k.turn([(ROOF - 0.5, 17.6), (ROOF + 1.6, 17.3), (ROOF + 2.2, 16.6), (ROOF + 2.2, 14.6)], 'paint', 34 if k.lod == 0 else 22, axis='z', c=(*HATCH, 0), upto=2)
            station(k); lid_open(k); peri(k, (12.5, 24, ROOF - 0.9), 20, 6.0, 3.4, 3.2)
        px, py, pz = np.array(MG) - K.RING                     # pintle of the roof gun
        if far: bx(k, px - 1.8, py - 1.8, ROOF, px + 1.8, py + 1.8, pz + 0.5, 'dark', 0, 'z', upto=3)
        else:
            k.turn([(ROOF - 0.6, 4.4), (ROOF + 0.8, 4.2), (ROOF + 1.0, 2.6), (ROOF + 5.0, 1.9), (pz - 2.6, 1.7), (pz - 2.4, 2.3), (pz - 1.7, 2.3), (pz - 1.7, 0)], 'dark', 10, axis='z', c=(px, py, 0), upto=2)
            for a in (120, 240): k.rod((px + 4.0 * np.cos(np.radians(a)), py + 4.0 * np.sin(np.radians(a)), ROOF), (px, py, ROOF + 7), 0.55, 'dark', n=6, upto=0)
    with k.tag('smoke'):
        for s in S: smoke(k, s, d and s > 0)
    with k.tag('basket'), k.warp(K.dent((-89, 24, 27), 20, 9, (0.55, -0.15, -0.8)) if d else lambda V: V): basket(k)
    with k.tag('fittings'):
        for s in S:
            with side(k, s, 'aerial'), k.at((-50, 33.0, 38.4)):
                k.turn([(-1.4, 2.3), (0.8, 2.2), (1.0, 1.4), (4.2, 1.2), (4.4, 1.7), (5.4, 1.7), (5.6, 0.8), (8.8, 0.6)], 'dark', 8, axis='z', upto=1)
                with only(k, not d or s < 0): k.pipe([(0, 0, 8.6 if L < 2 else -1.0), (-2.2, 0, 42), (-9.0, 0, 82)], 0.33, 'dark', 5, steps=2, caps=False, upto=3, scale=(0.9, 0.72, 0.5))
        with only(k, d), k.at((-50, 33.0, 38.4)): k.pipe([(0, 0, 8.6), (-0.6, 0.2, 18), (-1.6, 2.2, 23.5), (-5.5, 7.5, 22.0)], 0.30, 'dark', 5, steps=2, caps=False, upto=1)          # snapped and hanging
        for s in S:                                            # lifting eyes on weld pads, square to the armour they stand on
            for x, r in ((22, 3.45), (-46, 3.55)):
                p, n = on_cast(x, r); t = np.cross([0, 0, 1.0], n)
                with side(k, s, 'lift%d' % x): eye(k, p + n * 0.35, t, 2.9, n, n=11, m=5); pad(k, p, n)
        for x in (-46, -34): grip(k, (x, -5.6, ROOF), (0, 1, 0), 6, 1.8)
        k.turn([(ROOF - 0.4, 4.6), (ROOF + 0.8, 4.4), (ROOF + 2.4, 3.6), (ROOF + 3.0, 2.2), (ROOF + 3.0, 0)], 'paint', 11, axis='z', c=(-42, -14, 0), upto=1)          # ventilator
        k.seam((-28, 0.5, ROOF), (-54, 0.5, ROOF), (0, 0, 1), 0.45)
    with k.tag('crew'), k.warp(K.dent((-89, 24, 27), 20, 9, (0.55, -0.15, -0.8)) if d else lambda V: V): crewkit(k, not d)
    with k.tag('crew'): helmets(k, K.dent((-89, 24, 27), 20, 9, (0.55, -0.15, -0.8)) if d else lambda V: V)


def station(k):
    """what one sees through the open hatch: a padded rim, off-white walls down to the lit floor of the basket, the loader's seat, four rounds in the ready rack,
    belt boxes for the roof gun, the guard beside the breech"""
    z0 = 2.0; f = ROOF - 3.4; r = 19.6
    with k.at((*HATCH, 0)):
        if k.lod == 2: k.turn([(ROOF + 2.2, 14.6), (ROOF - 9, 14.6)], 'cabin', 14, axis='z', upto=2); k.turn([(ROOF - 9, 14.6), (ROOF - 9, 0)], 'plate', 10, axis='z', upto=2); return
        k.turn([(ROOF + 2.2, 14.6), (ROOF + 3.0, 14.3), (ROOF + 3.0, 13.2), (ROOF + 2.1, 12.5), (ROOF + 0.4, 12.6)], 'pad', 32 if k.lod == 0 else 22, axis='z', upto=1)
        with k.use(aof=0.75, dust=0.4, wear=0.5):
            k.turn([(ROOF + 0.4, 13.2), (f, 13.2)], 'cabin', 16, axis='z', upto=1); k.turn([(f, r), (z0, r)], 'cabin', 14, axis='z', upto=1)
            k.turn([(z0, r), (z0, 0)], 'plate', 14, axis='z', upto=1)
            bx(k, -13, -19.0, z0, 17, -11.0, 23.5, 'cabin', 0.4, 'x', upto=1); bx(k, -13.6, -11.4, 14, 17.4, -10.4, 17.5, 'dark', 0, 'x', caps=(1, 1), upto=0)          # guard of the recoiling gun, a rail along it
            k.turn([(15.0, 0), (15.0, 5.2), (17.0, 5.4), (17.6, 4.6), (17.6, 0)], 'pad', 12, axis='z', c=(-8.5, 10.5, 0), upto=1); k.rod((-8.5, 10.5, 2.0), (-8.5, 10.5, 15.2), 0.9, 'dark', n=6, caps=False, upto=0)
            for i, a in enumerate((58, 78, 98, 118)):          # ready rack
                q = np.radians(a)
                with k.at((15.2 * np.cos(q), 15.2 * np.sin(q), 0)), k.inst('shell'): k.turn([(2.4, 2.3), (23.0, 2.3), (24.6, 1.75)], 'brass', 8, axis='z', upto=0); k.turn([(24.6, 1.75), (33.0, 1.4), (37.0, 0.3)], 'round', 8, axis='z', upto=0)
            k.ext([(17.6 * np.cos(q), 17.6 * np.sin(q)) for q in np.radians((44, 62, 88, 114, 132))] + [(13.4 * np.cos(q), 13.4 * np.sin(q)) for q in np.radians((132, 114, 88, 62, 44))], 14.0, 15.6, 'dark', 'z', 0, 0, upto=1)          # its clamp
            for y in (-5.5, 1.2): bx(k, 11.8, y, 12.6, 17.4, y + 5.8, 19.6, 'helmet', 0.25, 'z', upto=1)
            bx(k, 11.4, -6.2, 11.6, 18.0, 8.0, 12.6, 'dark', 0, 'y', upto=0)
            # what the driver's camera meets on the front wall: the loader's box of the intercom, two knobs, a red lamp, its cable looped up to the roof
            bx(k, 9.9, -4.6, ROOF - 10.4, 13.9, 3.4, ROOF - 2.9, 'dark', 0.4, 'y', upto=1)
            for y, z, q, m_ in ((-2.7, -5.2, 0.95, 'bar'), (0.0, -5.2, 0.95, 'bar'), (2.3, -4.7, 0.5, 'red')):
                with k.at((9.9, y, ROOF + z), R('z', 180)): k.turn([(-0.1, q), (0.7, q * 0.88), (0.7, 0)], m_, 8, upto=0)
            k.pipe([(11.9, 3.2, ROOF - 8.2), (11.6, 5.4, ROOF - 9.4), (10.6, 8.0, ROOF - 9.0), (9.4, 9.5, ROOF - 5.6), (9.2, 9.9, ROOF - 2.6)], 0.42, 'dark', 5, steps=3, caps=False, upto=0)


def lid_open(k):
    """the loader's lid laid back flat on the roof: its dished outside below, seal, head cushion, two dogs and a grip on top, hinge arms, two rubber stops under it"""
    y = np.radians(7); c = np.array([HATCH[0] - 30.0 * np.cos(y), HATCH[1] - 30.0 * np.sin(y), ROOF + 3.3]); n = 30 if k.lod == 0 else 20 if k.lod == 1 else 16
    with k.at(c, R('z', 7) @ R('y', 0.8)):
        k.turn([(-1.9, 0), (-1.7, 9.5), (-1.1, 13.9), (-0.3, 14.6), (0.0, 14.2), (0.0, 0)] if k.lod == 2 else [(-1.9, 0), (-1.7, 9.5), (-1.1, 13.9), (-0.3, 14.6), (0.0, 14.2), (0.0, 10.4)], 'paint', n, axis='z', upto=2)
        if k.lod == 2: return
        k.turn([(-0.1, 13.4), (0.5, 13.2), (0.5, 12.5), (-0.1, 12.3)], 'rubber', n, axis='z', upto=1); k.turn([(-0.2, 10.8), (0.8, 10.5), (1.25, 9.5), (1.35, 0)], 'cushion', n - 4, axis='z', upto=1)
        for a in (125, 235): q = np.radians(a); bx(k, 11.7 * np.cos(q) - 1.4, 11.7 * np.sin(q) - 0.7, -0.1, 11.7 * np.cos(q) + 1.4, 11.7 * np.sin(q) + 0.7, 1.2, 'dark', 0.2, 'x', upto=0)
        grip(k, (-11.6, 0, -0.1), (0, 1, 0), 5.0, 1.6)
        for e in (-5.2, 5.2): bx(k, 12.6, e - 1.0, -0.5, 16.6, e + 1.0, 0.7, 'paint', 0.2, 'x', upto=1); k.rod((15.9, e - 1.7, -0.6), (15.9, e + 1.7, -0.6), 0.8, 'dark', n=8, upto=0)
    for s in S: k.turn([(ROOF - 0.3, 1.5), (ROOF + 1.6, 1.3), (ROOF + 1.6, 0)], 'rubber', 7, axis='z', c=(-43, HATCH[1] - 3.6 + s * 7, 0), upto=0)


def crewkit(k, clean=True):
    """what the crew hangs on the turret: sheet with the number on the basket's rails, helmets, a rucksack, the wire to the aerials, a blue march pennant (every
    vehicle of a column carries one on its left side)"""
    if k.lod > 2: return
    with k.at((-90.4, -15.2, 21.2), R('x', 1.2)):
        with k.printed([(-0.1, y, z) for y in (-10.6, 10.6) for z in (-4.9, 4.9)], 0.5), k.use(wear=1.5): bx(k, 0, -11.8, -6.0, 0.5, 11.8, 6.0, 'paint', 0.15 if k.lod < 2 else 0, 'x', upto=2)
        for y in (-8.0, 8.0): k.pipe([(-0.25, y, 4.6), (-0.1, y, 6.9), (1.7, y, 7.0), (1.9, y, 4.6)], 0.2, 'dark', 4, steps=1, caps=False, upto=0)
    if k.lod == 2:          # the net as a plain six-sided roll
        with k.use(dust=0.7): k.rod((-66.6, -25, 33.6), (-66.0, 23, 34.2), 4.5, 'net', n=6, upto=2)
        with only(k, clean), k.at((-50, 33.0, 38.4), R('z', 142)): sheet(k, grid((0.8, 0, 33), (11.8, 0.6, 30.4), (1.0, 0, 23.8), (11.6, 0.6, 21.6), 2, 2), 0.16, 'pennant', (0, 1, 0), upto=2, rim=False)          # four triangles, or a blue dot goes out at the switch
        return
    with k.use(dust=0.7): roll(k, (-66.6, -25, 33.6), (-66.0, 23, 34.2), 4.7, 14, 4, m=10 if k.lod == 0 else 7, mat='net', upto=1)          # camouflage net, tied down behind the turret
    k.pipe([(-89.6, 8.3, 21.6), (-90.0, 10.9, 25.6), (-89.6, 12.4, 28.1), (-88.6, 13.4, 28.0), (-89.8, 15.0, 26.4), (-90.4, 18.0, 22.0)], 0, 'strap', steps=1, sec=rect(-0.4, -0.12, 0.4, 0.12), up=(1, 0, 0), upto=0)
    k.pipe([(-82.4, 30.8, 20.4), (-84.6, 31.6, 19.4), (-86.9, 31.0, 19.2), (-87.3, 30.2, 15.4)], 0, 'strap', steps=1, sec=rect(-0.4, -0.12, 0.4, 0.12), up=(0, 1, 0), upto=0)
    with k.at((-90.0, 25.6, 9.6), R('x', -2)):          # rucksack
        k.ext(rounded([(-5.8, 0.4), (-0.3, 0), (-0.3, 12.6), (-3.8, 13.0), (-5.4, 10.4)], 1.0, 1), -5.0, 5.0, 'canvas', 'y', 0.8, 0, upto=1); k.ext([(-6.5, 5.6), (-6.0, 11.0), (-3.8, 13.7), (-0.4, 13.5), (-0.4, 12.9), (-3.8, 12.9), (-5.3, 10.2), (-5.7, 5.6)], -5.3, 5.3, 'canvas', 'y', 0.2, 0, upto=0)
        for y in (-2.6, 2.6): k.pipe([(-6.55, y, 8.6), (-6.4, y, 5.4), (-6.0, y, 1.2)], 0, 'strap', steps=1, sec=rect(-0.45, -0.12, 0.45, 0.12), up=(1, 0, 0), upto=0)
        for y in (-2.6, 2.6): k.pipe([(-3.0, y, 13.3), (0.7, y, 18.5), (1.5, y, 17.6)], 0, 'strap', steps=1, sec=rect(-0.45, -0.12, 0.45, 0.12), up=(1, 0, 0), upto=0)          # over the top rail
    Q = CAST[4]; q = [p for p in Q if p[0] < -49.0 and abs(p[1]) < 34]; q = sorted(q, key=lambda p: p[1]); c = np.array([-20.0, 0, 0])
    q = [np.array(p) + (np.array(p) - c) * [1, 1, 0] / np.linalg.norm((np.array(p) - c)[:2]) * 0.25 + [0, 0, 0.55] for p in q[::2]]; k.pipe([(-50.5, -31.5, 39.6)] + q + [(-50.5, 31.5, 39.6)], 0.36, 'dark', 4, steps=1, caps=False, upto=0)
    if k.lod == 0:
        for i in (1, len(q) // 2, len(q) - 2): bx(k, q[i][0] - 0.8, q[i][1] - 0.6, q[i][2] - 0.7, q[i][0] + 0.8, q[i][1] + 0.6, q[i][2] + 0.6, 'paint', 0, 'x', upto=0)
    with only(k, clean), k.at((-50, 33.0, 38.4), R('z', 142)):
        def f(u, v, P): P[..., 1] += 1.7 * np.sin(5.5 * u + 0.8 * v) * (0.25 + u); P[..., 2] -= 2.6 * u ** 1.6 * (1 - 0.35 * v); P[..., 0] += 0.4 * np.sin(3 * v) * u; return P
        sheet(k, grid((0.8, 0, 33), (12.0, 0, 32.4), (1.0, 0, 23.8), (11.8, 0, 23.3), 4, 7, f), 0.16, 'pennant', (0, 1, 0), upto=1)


def helmets(k, bend):
    """steel helmets: one tipped over on the crate, one hung on the basket's rail by its chin strap. bend moves them with the dented basket; they keep their shape"""
    if k.lod > 1: return
    for i, (p, d) in enumerate((((-77.0, 30.4, 21.3), (-0.30, 0.16, 1)), ((-89.9, 13.2, 21.2), (-1, 0.22, 0.34)))):
        p = bend(np.array([p], float))[0]
        F = K.geo.look_frame(np.array(d, float) / np.linalg.norm(d)); oval = lambda V, F=F, p=p: (lambda q: q * [1, 1.06, 0.92] @ F.T + p)((V - p) @ F)
        with k.at(p, F), k.inst('helmet'), k.warp(oval):
            k.turn([(-1.0, 5.1), (-1.0, 5.75), (-0.6, 5.85), (0.1, 5.25), (2.4, 4.95), (4.2, 3.5), (5.1, 0)], 'helmet', 13, upto=1); k.turn([(-0.9, 0), (-0.9, 5.2)], 'pad', 9, upto=0); k.turn([(0.75, 5.05), (0.8, 5.36), (1.75, 5.24), (1.8, 4.9)], 'strap', 13, upto=0)          # brim, lining, cover band


def pad(k, p, n, r=2.7):
    with k.at(p, K.geo.look_frame(n)): k.turn([(-0.5, r), (0.4, r - 0.15), (0.4, 0)], 'paint', 8, upto=0)


def smoke(k, s, hit=False):
    """four smoke dischargers on one side: clamp cups on a bracket with two struts to the armour, tubes with a flat rubber cap, a conduit under them"""
    if k.lod == 3:
        with side(k, s, 'smk'): k.ext([(39.5, 49), (17, 58.5), (6.5, 60), (9, 55.4), (34, 48)], 18.5, 23.6, 'paint', 'z', 0, 0, upto=3)
        return
    with side(k, s, 'smk'):
        for i in range(4):
            with only(k, not (hit and i in (1, 2))), k.at((31.4 - 6.4 * i, 52.2 + 1.75 * i, 21.0), R('z', 20 + 9 * i) @ R('y', -20 if not hit or i != 3 else 8)), k.inst('tube'), k.use(wear=1.6):
                k.turn([(-1.6, 0), (-1.4, 2.15), (1.4, 2.25), (1.6, 1.85)], 'paint', 8, upto=0); k.turn([(1.2, 1.85), (8.2, 1.85)] if k.lod == 0 else [(-1.6, 0), (-1.6, 1.95), (8.2, 1.85)], 'paint', 12 if k.lod == 0 else 8, upto=2)
                k.turn([(7.7, 1.8), (7.8, 2.12), (8.9, 2.08), (8.9, 0)], 'cap', 12, upto=2)
        for i in range(4):                                     # an empty cup where a tube was shot away
            if i in (1, 2):
                with only(k, hit), k.at((31.4 - 6.4 * i, 52.2 + 1.75 * i, 21.0), R('z', 20 + 9 * i) @ R('y', -14)), k.inst('cup'): k.turn([(-1.6, 0), (-1.6, 1.7), (-1.0, 2.25), (0.9, 2.3), (0.7, 1.7), (-0.6, 1.7), (-0.6, 0)], 'burn', 9, upto=1)
        k.pipe([(34.0, 50.2, 18.2), (22.4, 54.0, 18.2), (9.5, 57.9, 18.2)], 0, 'paint', steps=1, sec=rect(-1.5, -0.45, 1.5, 0.45), upto=1)
        for t in (0.22, 0.78):          # struts to the spaced armour
            p, n = on_plate(1, t, 13.0); k.rod(p, p + n * 1.6 + [0, 0, 5.0], 0.55, 'dark', n=6, upto=0)
        k.pipe([(33.0, 49.8, 17.0), (22.0, 54.2, 16.5), (9.0, 57.7, 16.9), (6.0, 57.0, 15.6), (6.4, 56.4, 13.4)], 0.34, 'dark', 5, steps=2, caps=False, upto=0)


BASKET = [(-58, 37), (-84, 36.5), (-89, 32), (-89, -32), (-84, -36.5), (-58, -37)]


class sides3:
    """`with sides3(k):` round bars inside may have three sides"""
    def __init__(q, k): q.k = k
    def __enter__(q): q.old = q.k.__dict__.get('min_sides'); q.k.min_sides = 3
    def __exit__(q, *e): q.k.__dict__.pop('min_sides') if q.old is None else setattr(q.k, 'min_sides', q.old)


def basket(k, load=True):
    """stowage basket behind the turret and what the crew keeps in it"""
    if k.lod == 3 and load:
        k.prism([(-89.5, -34), (-60, -37), (-60, 37), (-89.5, 34)], [(-88, -31), (-62, -35), (-62, 35), (-88, 31)], 8.2, [23, 27, 27, 23], 'stow', 0, upto=3); k.rail([(-58, 37, 27.5), (-88, 34.5, 27.5), (-88, -34.5, 27.5), (-58, -37, 27.5)], 0.8, n=5, upto=3); return
    with k.use(td=0.4): k.ext([(-89, -32), (-84, -36.5), (-62, -36.5), (-62, 36.5), (-84, 36.5), (-89, 32)], 8.2, 9.2, 'paint', 'z', 0.2, 0, upto=3)
    if not load and k.lod == 2:          # the wreck's empty basket from 700 u on: the same rails and posts, three-sided
        with sides3(k), k.use(wear=1.3):
            for z in (15.5, 21.5, 27.5): k.rail([(x, y, z) for x, y in BASKET], 0.6 if z > 27 else 0.5, n=5, upto=2)
            for x, y in ((-73, 38.0), (-84, 36.5), (-89, 11), (-89, -11), (-84, -36.5), (-73, -38.0)): k.rod((x, y, 8.4), (x, y, 27.5), 0.55, 'paint', n=5, caps=False, upto=2)
            for y0, y1 in ((-31, -11.8), (-10.2, 10.2), (11.8, 31)): k.ext(rect(y0, 8.6, y1, 14.6), -90.4, -89.55, 'paint', 'x', 0.2, 0, upto=2)
        return
    with k.use(wear=1.3):
        for z in (15.5, 21.5, 27.5): k.rail([(x, y, z) for x, y in BASKET], 0.62 if z > 27 else 0.5, n=5, upto=(2 if load else 3) if z > 27 else 1 if z > 20 or not load else 2)
        for x, y in ((-73, 38.0), (-84, 36.5), (-89, 32), (-89, 11), (-89, -11), (-89, -32), (-84, -36.5), (-73, -38.0)): k.rod((x, y, 8.4), (x, y, 27.5), 0.5, 'paint', n=5, caps=False, upto=2 if load and abs(y) > 30 else 1)
    for y0, y1 in ((-31, -11.8), (-10.2, 10.2), (11.8, 31)): k.ext(rect(y0, 8.6, y1, 14.6), -90.4, -89.55, 'paint', 'x', 0.2, 0, upto=2)          # armour over the bustle's back
    if not load:
        if k.lod == 3: k.ext(rect(-31, 8.6, 31, 14.6), -90.4, -89.55, 'paint', 'x', 0, 0, upto=3)          # wreck far off: the three plates as one
        return
    # crew's load: rolled tarpaulin, a second roll on it, two cans, a crate
    roll(k, (-77.5, -31, 15.55), (-77.5, 7, 15.55), 6.2, 5, 3); roll(k, (-79, -27, 25.2), (-78, 3, 24.8), 4.0, 9, upto=0)
    for y in (13.2, 21.4):
        with k.at((-78, y, 9.25), R('z', 180)): can(k)
    with k.use(wear=1.5): bx(k, -86.5, 26.4, 9.25, -70, 34, 19.0, 'wood', 0.3, 'x', upto=2); [bx(k, x - 0.6, 25.8, 8.9, x + 0.6, 34.6, 19.6, 'dark', 0, 'z', upto=0) for x in (-83, -73.5)]


# ---------------------------------------------------------------- gun
COAX = (28.05, 14.6, 1.5)                                      # the coaxial gun's opening in the mantlet's left slope


def barrel(k, st=''):
    W = st == 'wreck'; L = k.lod
    with k.tag('mantlet'), k.use(wear=1.1), finer(k, max(L, 1) if W else L):
        if L < 3 or W:
            with k.use(td=0.6): k.ext(ring(16.7, 28), -20.5, 20.5, 'paint', 'y', 0.55, upto=3)          # rotor: round its own axis, so it never cuts into the port
        # wedge-shaped cover of the add-on armour: shoulders, then a blunt nose round the tube
        V = [(x, y, z) for x, w, lo, hi in ((1, 20.3, -14.6, 15.4), (17, 20.3, -13.4, 13.6), (36, 10.5, -7.4, 7.8)) for y, z in ((-w, lo), (w, lo), (w, hi), (-w, hi))]
        with k.printed([(x, s * 20.3, z) for x in (5, 13) for z in (-10, 0, 10) for s in S] + [(6, y, 14.9) for y in (-15, 15)], 0.9): k.armour(V, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 9, 8), (5, 6, 10, 9), (6, 7, 11, 10), (7, 4, 8, 11), (8, 9, 10, 11)], 'paint', 0.7, td={0: 0.3}, upto=3, sa=48.0 if L == 0 else 20.0)
        k.turn([(35.5, 7.0), (38.5, 6.6), (39.2, 5.8), (40.5, 5.6), (41, 4.6)], 'paint', 38 if W and L == 1 else 20, upto=1)
        for s, r_ in ((1, 1.75), (-1, 2.2)):                   # coaxial gun's port on the left, auxiliary telescope on the right: openings flush with the slope, a thin painted collar round each
            a = np.array([19.0, s * -9.8, 0]) / np.hypot(19.0, 9.8); n = np.array([9.8, s * 19.0, 0]) / np.hypot(19.0, 9.8); Q = np.stack([a, np.cross(n, a), n], 1) @ np.diag([1.75, 1, 1])
            with k.at((COAX[0], s * COAX[1], COAX[2]), Q): k.turn([(-0.1, r_ + 1.0), (0.38, r_ + 0.85), (0.5, r_ + 0.6), (0.5, r_ + 0.1), (0.2, r_)], 'paint', 14, axis='z', upto=0); k.turn([(0.2, r_ + 0.05), (0.2, 0)], 'pit' if s > 0 or W else 'glass', 14, axis='z', upto=1)
        eye(k, (8, 0, 14.6), (0, 1, 0), 2.6)
    with k.tag('tube'):
        if L == 3:          # sleeve, fume extractor and tube in one skin that starts inside the mantlet
            with finer(k, 0): k.turn([(34, 4.9), (99, 4.9), (101, 7.0), (130, 7.0), (134, 4.3), (205, 4.2), (207, 3.6), (K.MUZZLE, 3.6)], 'sleeve', 5, upto=3); k.turn([(K.MUZZLE, 3.6), (K.MUZZLE, 0)], 'pit', 5, upto=3)
            return
        q = 1.5 if W and L == 1 else 1          # the wreck's near level is the kit's LOD1, but its gun lies at eye height: round
        with k.at((0, 0, 0), np.diag([1, 1.055, 1.055] if L == 2 else [1.0, 1, 1])): jacket(k, 39 if L < 2 else 34.5, 100.5, 4.7, 70, 20 * q); jacket(k, 134, 206, 4.2, 170, 20 * q); k.turn([(99.4, 3.6), (100.6, 5.4), (103, 6.4), (129.5, 6.4), (133, 5.2), (134.6, 3.2)], 'paint', 24 * q, c=(0, 0, 0.9), upto=2); k.tube(97, K.MUZZLE, 3.55, 2.28, n=22 * (1 + q) / 2)
        k.turn([(205.5, 3.9), (207, 3.9), (207.4, 3.55)], 'dark', 20, upto=0); k.turn([(223, 3.55), (223.3, 4.4), (228.6, 4.4), (229, 3.55)], 'paint', 22 * q, upto=2)
        bx(k, 221.5, -1.5, 3.8, 228.5, 1.5, 6.3, 'dark', 0.3, 'x', upto=2)          # collimator of the muzzle reference


# ---------------------------------------------------------------- roof gun
def roof_mg(k, burnt=False):
    """MG3 type for a vehicle mount: buffer and two spade grips instead of the shoulder stock, so that it can point 60 degrees up without going through the
    roof. Drawn 1.12 times life size; pivot under the receiver, bore 4.2 above it"""
    b = 4.2; slot = K.H.slot; L = k.lod
    with k.tag('gun'), k.use(wear=1.5, rust=0.12, dust=0.45):
        if L == 3 and not burnt: bx(k, -11.5, -1.6, 1.5, 34, 1.6, 6.8, 'dark', 0, 'x', upto=3); bx(k, -1.8, -1.6, -1.8, 7.0, 7.4, 3.4, 'paint', 0, 'x', upto=3); return
        k.ext([(-1.45, 2.3), (1.45, 2.3), (1.45, 5.7), (1.05, 6.2), (-1.05, 6.2), (-1.45, 5.7)], -10, 8.4, 'dark', 'x', 0.18, 0, upto=3)
        k.ext([(-3.0, 6.0), (8.2, 6.0), (8.2, 6.7), (6.5, 7.25), (-2.0, 7.25), (-3.0, 6.6)], -1.25, 1.25, 'dark', 'y', 0.2, 0, upto=2)          # feed cover
        k.ext([(-1.25, 3.0), (-0.75, 2.55), (0.75, 2.55), (1.25, 3.0), (1.25, 5.4), (0.75, 5.9), (-0.75, 5.9), (-1.25, 5.4)], 8.2, 33, 'dark', 'x', 0.15, 0, upto=3)          # jacket
        for s in S:
            with side(k, s, 'slots'):
                for i in range(6):
                    with k.at((11.2 + 3.7 * i, 1.24, b)), k.inst('slot'): k.ext(slot(-1.25, -0.62, 1.25, 0.62, 2), 0, 0.2, 'pit', 'y', 0, 0, caps=(0, 1), upto=0)
        for i in range(6):
            with k.at((11.2 + 3.7 * i, 0, 5.89)), k.inst('slott'): k.ext(slot(-1.25, -0.4, 1.25, 0.4, 2), 0, 0.2, 'pit', 'z', 0, 0, caps=(0, 1), upto=0)
        k.turn([(32.6, 1.45), (34.2, 1.5), (34.4, 1.05), (35.2, 1.05), (37.8, 1.55), (38.0, 1.4), (37.6, 0.62), (36.0, 0.5), (36.0, 0)], 'dark', 12, c=(0, 0, b), upto=1)          # booster, flash hider
        k.ext([(31.4, 5.8), (32.8, 5.8), (32.4, 7.6), (31.9, 7.6)], -0.2, 0.2, 'dark', 'y', 0.05, 0, upto=0); k.ext([(-2.2, 7.2), (0.4, 7.2), (-1.6, 8.7), (-2.1, 8.5)], -0.7, 0.7, 'dark', 'y', 0.08, 0, upto=0)
        k.turn([(-11.6, 0), (-11.6, 1.15), (-11.2, 1.4), (-9.9, 1.4)], 'dark', 12, c=(0, 0, b), upto=1)          # buffer, then the yoke with two upright grips and the thumb trigger
        k.pipe([(-10.4, -3.1, 6.0), (-11.6, -3.1, 6.3), (-11.9, -1.4, 6.5), (-11.9, 1.4, 6.5), (-11.6, 3.1, 6.3), (-10.4, 3.1, 6.0)][1:5], 0, 'dark', steps=1, sec=rect(-0.35, -0.55, 0.35, 0.55), upto=1)
        k.pipe([(-11.6, -3.1, 1.9), (-11.9, -1.4, 1.7), (-11.9, 1.4, 1.7), (-11.6, 3.1, 1.9)], 0, 'dark', steps=1, sec=rect(-0.35, -0.55, 0.35, 0.55), upto=0)
        for s in S: k.rod((-11.7, s * 3.1, 1.2), (-11.7, s * 3.1, 7.0), 0.78, 'dark' if burnt else 'grip', n=9, bev=0.2, upto=1)
        bx(k, -12.7, -0.9, 3.6, -11.55, 0.9, 5.0, 'dark', 0.2, 'z', upto=0)
        k.rod((-6, -1.55, 4.9), (-6, -3.6, 4.9), 0.42, 'dark', n=6, upto=0); bx(k, -9.0, -1.7, 4.55, 6, -1.3, 5.25, 'dark', 0.05, 'x', upto=0)          # cocking handle and its slot
        grip(k, (13, 0, 5.8), (1, 0, 0), 6.0, 2.3, (0, -0.35, 0.94), 0.32)
    with k.tag('cradle'), k.use(wear=1.6):
        k.ext([(-6, 0.9), (6.4, 0.9), (6.4, 1.75), (-6, 1.75)], -1.05, 1.05, 'dark', 'y', 0.15, 0, upto=1); [bx(k, x - 0.7, -1.95, 1.4, x + 0.7, 1.95, 3.0, 'dark', 0.15, 'y', upto=0) for x in (-5, 5.4)]
        k.turn([(-2.5, 0), (-2.5, 1.3), (2.5, 1.3), (2.5, 0)], 'dark', 10, axis='y', upto=1); bx(k, -1.7, -1.5, -1.9, 1.7, 1.5, 0.4, 'dark', 0.2, 'z', upto=2)
        if burnt: return
        bx(k, -1.0, 1.4, -0.7, 6.6, 2.9, 0.9, 'dark', 0.15, 'x', upto=0); bx(k, -1.6, 2.6, -3.2, 7.2, 7.6, 3.6, 'paint', 0.3, 'x', upto=2); bx(k, -1.95, 2.25, 3.3, 7.55, 7.95, 4.25, 'paint', 0.2, 'x', upto=0)
        # the lid has a slot; the belt comes up out of it into the feed: cartridges on a strip of links that holds them by the rear third
        pc = K.Piece(); pc.put([(0.7, 4.75, 4.42), (5.6, 4.75, 4.42), (5.6, 6.5, 4.42), (0.7, 6.5, 4.42)], [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)], pc.chart(4.9, 1.75, 'pit'), 45.0); k.emit(pc, 0)          # flat: with sides it would be a tray on the lid
        P = K.smooth_path([(0, 5.7, 3.7), (0, 5.55, 5.2), (0, 4.6, 6.45), (0, 3.2, 6.65), (0, 2.1, 6.1), (0, 1.2, 5.5)], 5); a = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; t = np.linspace(0, a[-1], 8); Q = np.column_stack([np.interp(t, a, P[:, i]) for i in range(3)])
        sheet(k, np.array([Q + [x, 0, 0] for x in (1.75, 3.0)]), 0.12, 'dark', (0, 0.3, 1.0), upto=0, rim=False)
        for t in np.arange(0.2, a[-1], 0.72):
            c = [np.interp(t, a, P[:, i]) for i in range(3)]; u = np.array([np.interp(t + 0.1, a, P[:, i]) - np.interp(t - 0.1, a, P[:, i]) for i in range(3)]); w = np.cross([1.0, 0, 0], u); w *= np.sign(w[2] + 0.3 * w[1]) / np.linalg.norm(w)
            with k.at((1.4, *(np.array(c) + w * 0.13)[1:])), k.inst('round'): k.turn([(0, 0), (0, 0.29), (1.9, 0.28), (2.5, 0.17), (3.5, 0.05)], 'brass', 5, upto=0)


# ---------------------------------------------------------------- wreck
# one pose for the model (wreck), its collision (HULLS) and its soot (burnt_w)
HPOSE = (np.array([0, 0, -9.0]), R('y', -2.2) @ R('x', 1.5))          # hull: down on its belly, torsion bars gone soft
TPOSE = (np.array([5.0 - 16, 8.0, 62.0 + 4.6]), R('z', -26) @ R('y', 4) @ R('x', 2))          # turret in the hull's frame: jumped off its ring; its front edge hangs in the hole, the lower half of the race came out with it and holds it up behind (looserace)
DROOP = 7.5                                                    # the gun lies on the hull's shoulder and the right fender
FALLEN = np.array([26, 101, 8.45]), R('z', 25) @ R('x', 83.4)          # the wheel torn off on the left
WZW, WRW = 14.2, WR - 2.5                                      # bare rims on the belt, whose pads are burnt too


def in_hull(p): return np.asarray(p, float) @ HPOSE[1].T + HPOSE[0]
def in_turret(p): return in_hull(np.asarray(p, float) @ TPOSE[1].T + TPOSE[0])
def in_gun(p): return in_turret(np.asarray(p, float) @ R('y', DROOP).T + K.TRUNNION)


def mound(k, c, rx, ry, h, seed=1, mat='ash', upto=2, n=10):
    """flat heap of ash: what is left of tyres, canvas and skirts; it runs out flat on the ground"""
    g = np.random.RandomState(seed); m = (18, n, 8, 6)[k.lod]; t = np.arange(m) * 2 * np.pi / m; w = 1 + 0.16 * np.sin(2 * t + g.uniform(0, 6)) + (0.05 if m > 12 else 0.13) * np.sin((3 if m > 12 else 5) * t + g.uniform(0, 6)); pc = K.Piece(); V = []; T = []
    for q, z in ((1.0, 0.0), (0.66, 0.40), (0.36, 0.90)): V.append(np.column_stack([rx * q * w * np.cos(t), ry * q * w * np.sin(t), h * z * (1 + 0.25 * g.uniform(-1, 1, m)) + 0.04 * (q == 1)])); T.append(np.column_stack([0.5 + 0.36 * q * w * np.cos(t), 0.5 + 0.36 * q * w * np.sin(t)]))
    V.append([[0, 0, h]]); T.append([[0.5, 0.5]]); i = np.arange(m); j = (i + 1) % m; F = [np.column_stack([a * m + i, a * m + j, a * m + m + j]) for a in (0, 1)] + [np.column_stack([a * m + i, a * m + m + j, a * m + m + i]) for a in (0, 1)] + [np.column_stack([2 * m + i, 2 * m + j, np.full(m, 3 * m)])]
    pc.put(np.vstack(V), np.clip(np.vstack(T), 0, 1), np.vstack(F), pc.chart(2.6 * rx, 2.6 * ry, mat), 70.0)
    with k.at(c): k.emit(pc, upto)


def rim(k, r=WRW, w=5.2, gap=4.4, near=False, n=12):
    """road wheel after the fire: two bare rims, no tyres; the far one closed at the back. near: one that players pass at arm's length: both rims closed
    towards each other and joined by the hub's drum. Round at LOD0; the faces between the discs that nobody can see go in build.trim_wreck"""
    yo, yi = (gap + w) / 2, -(gap + w) / 2; o = yo + w / 2; h = w / 2; L = k.lod; m = (30, 24 if near else 20, 12 if near else 11, 9 if n > 10 else 8)[L]
    with finer(k, 0):
        if L == 3: k.turn([(yi - h, r), (o, r)], 'burnrim', m, axis='y'); k.turn([(o, r), (o - 2.4, 0)], 'burnrim', m, axis='y'); k.turn([(yi - h, 0), (yi - h, r)], 'burnrim', m, axis='y'); return
        k.turn([(yo - h, r), (o, r)], 'burnrim', m, axis='y')
        with k.use(bolt=10): k.turn([(o, r), (o - 0.8, r - 1.7), (o - 3.4, r * 0.32)] if L == 1 else [(o - 0.1, r), (o - 3.2, r * 0.30)], 'burnrim', m, axis='y')
        with k.use(bolt=-6): k.turn([(o - 3.3, r * 0.38), (o - 0.9, r * 0.32), (o - 0.6, 0)] if L == 1 else [(o - 3.3, r * 0.38), (o - 0.7, 0)], 'burnrim', (14 if near else 10) if L == 1 else 7, axis='y')
        if near: k.turn([(yi + h, r - 0.05), ((yi + yo) / 2, r * 0.5), (yo - h, r - 0.05)], 'burnrim', m, axis='y')
        if n <= 10 and not near: m = (0, 12, 7)[L]          # the right side's inner rims: a glimpse between wheels, belt and rags
        k.turn([(yi - h, 0), (yi - h, r), (yi + h, r)], 'burnrim', m, axis='y')
        if not near: k.turn([(yi + h, r), (yi + h, 0)], 'burnrim', m, axis='y')          # closed towards the gap too: else one looks through the inner rim


def disc(k, r, m, h=1.5, pan=False):
    """round lid lying in the plane z = 0: raised pan below (where one sees it), chamfer above; m sides"""
    with finer(k, 0): k.turn([(0.55, 0), (0.55, r * 0.78), (0.1, r * 0.92), (h - 0.1, r), (h, r - 0.4), (h, 0)] if m > 20 and pan else [(0.1, 0), (0.1, r), (h - 0.35, r), (h, r - 0.4), (h, 0)] if m > 20 else [(0.25, 0), (0.25, r), (h, r), (h, 0)], 'paint', m, axis='z', upto=3)


def underside(k):
    """dark floor of the turret between its race and the lower edge of the casting, seen from below"""
    q = CAST[0][::3 if k.lod == 1 else 6]; n = len(q); a = np.arctan2(q[:, 1], q[:, 0]); c = np.column_stack([37.8 * np.cos(a), 37.8 * np.sin(a), 0 * a + 0.35]); o = np.column_stack([q[:, :2] * 0.995, 0 * a + 2.0]); i = np.arange(n); j = (i + 1) % n
    V = np.vstack([c, o]); F = np.vstack([np.column_stack([i, j, n + j]), np.column_stack([i, n + j, n + i])]); d = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 2].sum(); pc = K.Piece()
    pc.put(V, np.clip(V[:, :2] / 130.0 + 0.5, 0, 1), F if d < 0 else F[:, ::-1], pc.chart(18, 18, 'pit'), 60.0); k.emit(pc, 2)


def looserace(k):
    """lower half of the ball race, torn off the hull with the turret and still under it: a wedge of steel that fills the air between the tilted turret and the deck, so
    that the weight stands on something. In the turret's frame; its foot follows the deck"""
    R_, t = TPOSE; n = {1: 13, 2: 8}.get(k.lod, 7); A = np.radians(np.linspace(62, 262, n + 1)); Q = []
    for a in A:
        c = np.array([np.cos(a), np.sin(a), 0]); p = R_ + t @ (41.0 * c); z = (61.45 - 0.01033 * (100 - p[0]) - p[2]) / t[2, 2]; f = min(z + 1.5, -4.45); g = min(z - 0.2, -4.6)
        Q.append([c * 37.0 + [0, 0, -4.45], c * 40.0 + [0, 0, -4.45], c * 40.3 + [0, 0, f], c * 42.4 + [0, 0, f - 0.05], c * 42.4 + [0, 0, g]])
    Q = np.array(Q); m = Q.shape[1]; pc = K.Piece(); u = np.linspace(0, 1, n + 1); L_ = 40.5 * (A[-1] - A[0])
    for j, (h, sa) in enumerate(((3.0, 30.0), (4.0, 30.0), (2.1, 30.0), (1.8, 30.0))):
        V = np.vstack([Q[:, j + 1], Q[:, j]]); T = np.vstack([np.column_stack([u, np.zeros(n + 1)]), np.column_stack([u, np.ones(n + 1)])]); i = np.arange(n)
        pc.put(V, T, np.vstack([np.column_stack([i, i + 1, i + n + 2]), np.column_stack([i, i + n + 2, i + n + 1])]), pc.chart(L_, h, 'race'), sa)
    k.emit(pc, 3)


def burntskirts(k, s):
    """rubber burns: the steel strip is left, sagging between its bolts, a few bent stiffeners and on the right two charred rags"""
    y, z1 = 72.0, 49.5; g = np.random.RandomState(12 + s); n = 13 if k.lod < 3 else 5; X = np.linspace(-108, 112 if s < 0 else 58, n); a = g.uniform(-1, 1, (n, 2)); z = z1 - 1.8 + 0.9 * a[:, 0] - 1.6 * np.abs(np.sin(X * 0.045 + s)); yy = y + 0.9 * a[:, 1]
    sheet(k, np.array([[(x, q, h + e) for x, q, h in zip(X, yy, z)] for e in (1.3, -1.3)]), 0.7, 'paint', (0, 1, 0), upto=3)
    for i in range(6):
        for e, q in enumerate((0.22, 0.78)):
            x = SKX[i + 1] + (SKX[i] - SKX[i + 1]) * q
            if g.rand() < 0.35 or (s > 0 and x > 56): continue
            b, c = g.uniform(-9, 9), g.uniform(-3, 9); l = g.uniform(8, 17); P = np.array([(x, y - 0.2, z1 - 2), (x + b * 0.25, y + c * 0.3, z1 - 2 - l * 0.55), (x + b, y + c, z1 - 2 - l)])
            sheet(k, np.array([P + [-1, 0, 0], P + [1, 0, 0]]).transpose(1, 0, 2), 0.45, 'paint', (0, 1, 0), upto=1)
    if s < 0:
        for i, sd in ((2, 3), (4, 8)):
            x1, x0 = SKX[i] - 3, SKX[i + 1] + 5; m = 8; g = np.random.RandomState(sd); u = np.linspace(0, 1, m); low = z1 - 6 - 11 * np.sin(np.pi * u) ** 0.7 * g.uniform(0.5, 1.25, m); X = x0 + (x1 - x0) * u
            sheet(k, np.array([[(x, y - 0.8 + (1 - q) * 2.4 * np.sin(x * 0.2 + sd), z1 - 2.5 + (l - z1 + 2.5) * (1 - q)) for x, l in zip(X, low)] for q in (1.0, 0.5, 0.0)]), 0.7, 'char', (0, 1, 0), upto=2)


def bowl(k, c, r):
    """head lamp without its glass"""
    with k.at(c): k.turn([(-2.8, 0), (-2.8, r * 0.35), (-1.6, r * 0.8), (0.4, r), (1.1, r), (1.0, r * 0.86)], 'paint', 11, upto=2); k.turn([(1.0, r * 0.87), (-1.2, r * 0.4), (-1.2, 0)], 'pit', 11, upto=2)


def hull_w(k):
    L = k.lod; g = np.random.RandomState(6)
    with k.tag('armour'), k.use(mud=10, wear=1.0), finer(k, L - 1): tub(k, True)
    with k.tag('ring'):                                        # the turret stands off it: a black hole and the bright edge of its race
        k.turn([(58.8, 48.6), (61.9, 48.2), (61.9, 41.5), (61.2, 40.5)], 'race', 42 if L == 1 else 30, axis='z', c=(*K.RING[:2], 0), upto=3); k.turn([(61.25, 40.8), (61.25, 0)], 'pit', 28, axis='z', c=(*K.RING[:2], 0), upto=3)
    with k.tag('front'):
        bentguard(k, 7, 'paint', 1.5, upto=3)
        with k.mirror(), k.warp(lambda V: crumple((142, 60, 46), 22, 1.4, 21)(V) + np.column_stack([0 * V[:, 0], 0 * V[:, 0], 2.2 * smoothstep(119, 128, V[:, 0]) * smoothstep(-46, -56, V[:, 1])])): sheet(k, np.array([[(x, y, z) for y in np.linspace(43.8, 72, 5)] for x, z in ((118, 49.75), (127, 49.75), (135, 49.75), (142.5, 47.2), (147.6, 42.4))]), 0.6, 'paint', (0, 0, 1), upto=3)
        for s in S:
            with side(k, s):
                k.ext([(123, 49.6), (146.6, 38.8), (147.9, 41.6), (142.2, 47.2), (135, 49.3)], 43.7, 44.6, 'paint', 'y', 0, 0, upto=3)
                bx(k, 124.5, 48.0, 49.6, 127.0, 66.5, 51.4, 'paint', 0.2, 'y', upto=1); hook(k, (141, 29, 35.2), 0, 1.15); eye(k, (117, 45, 53.4), (0, 1, 0), 2.8, upto=1, n=7, m=3); eye(k, (110, 60.5, 56.0), (1, 0, 0), 2.6, upto=1, n=7, m=3)
        bowl(k, (128.4, -52, 55.2), 3.1); bowl(k, (127.6, 52, 53.2), 3.1)
        with k.at(*GLACIS):
            with side(k, 1):
                for i in (0, 1, 3):
                    for a in (35, -35):
                        with k.at((-15.5 + 8.4 * i, 26.0, 0.1 if a > 0 else 0.75), R('z', a)): k.ext(rect(-0.75, -6.4, 0.75, 6.4), 0, 0.9, 'dark', 'z', 0.12, 0, caps=(0, 1), upto=2)
            if L == 3: flatslats(k, (-3, 26, 0), 35, 12, 6, 'slats2', 3)          # from 1700 u on the rack is one barred panel, or the bow turns bright
            for s in S: [bx(k, -20.5, s * y - 0.5, 0, 14.5, s * y + 0.5, 1.95, 'paint', 0.15, 'x', upto=2) for y in (20.4, 31.6)]
        with k.at((84.5, -26, 61.6)):                          # driver's hatch, thrown open
            o = rounded(rect(-11.6, -12.2, 11.6, 12.2), 4.5, 2); k.ext(rounded(rect(-14.5, -13.5, 14.0, 13.5), 5.5, 2), 0, 1.3, 'paint', 'z', 0.3, 0, caps=(0, 1), upto=2); k.ext(o, 1.2, 1.42, 'pit', 'z', 0, 0, caps=(0, 1), upto=3)
            with k.at((22, 44, -0.6), R('y', 4) @ R('x', 7) @ R('z', 28)): k.ext(o, 0, 1.4, 'paint', 'z', 0.3, 0, upto=3); k.ext(K.geo.offset_poly(np.asarray(o), -2.6), 1.3, 1.9, 'paint', 'z', 0.35, 0, caps=(0, 1), upto=1)          # its lid, torn off, on the deck beside the gun
            for y, a in ((-8.4, -28), (8.4, 28)): bx(k, 17, y - 2.8, -0.5, 19, y + 2.8, 2.6, 'pit', 0.2, 'y', upto=1)
        with k.at(*DECK): k.ext(rect(-30, 12, -4, 38), 0, 0.3, 'pit', 'z', 0, 0, caps=(0, 1), upto=3); lid(k, (-30, -3.5), (13, 38), 0.6, (-17, 40, 0), R('x', -21) @ R('z', 9), 31, upto=3)          # far off too: the hole is a dark patch 26 u wide
    with k.tag('deck'), k.at(*DECK):                           # engine bay: covers blown up and buckled, grilles fallen in
        for a, b in (((-239, 50), (-157, 52)), ((-239, -52), (-157, -50)), ((-239.5, -50), (-237, 50)), ((-159, -50), (-156.5, 50)), ((-194, -50), (-190.5, 50))): slab(k, *a, *b, 0, 1.2, bev=0.2, upto=2)
        lid(k, (-218, -192), (-47, -3), 0.9, (-218, 0, 0.8), R('y', -17) @ R('x', 4), 41, upto=3); lid(k, (-217, -193), (3, 48), 0.9, (-217, 49, 1.0), R('x', 12) @ R('y', -4), 43, upto=3)
        lid(k, (-238, -220), (-16, 40), 0.7, (-238, 0, 0.6), R('y', 3) @ R('z', 3), 45, upto=2)
        for s in S:
            for i in range(8):          # slats of the intakes, sagging into the bay
                x = -187.5 + 3.6 * i; q = 2.0 + g.uniform(-0.6, 0.4); y0, y1 = (20, 50) if s > 0 else (-50, -20)
                if g.rand() < 0.2: continue
                sheet(k, np.array([[(x + e + g.uniform(-0.3, 0.3), y, 1.5 - q * np.sin(np.pi * u) * (0.5 + 0.5 * g.rand()) + e * 0.5) for u, y in zip(np.linspace(0, 1, 3), np.linspace(y0, y1, 3))] for e in (-0.9, 0.9)]), 0.25, 'burn', (0, 0, 1), upto=1, rim=False)
        # what is left in the bay: the engine's block with its cylinder banks and a collapsed air duct, the gearbox, the two fans' rings, a pipe; ash over it
        f = -9.6
        with k.at((-178, 1, f), R('z', 4) @ R('x', 3)): k.ext([(-13, -0.5), (13, -0.5), (12, 4.5), (6.5, 8.2), (2.0, 6.0), (-2.0, 6.0), (-6.5, 8.0), (-12, 4.5)], -17, 15, 'bay', 'x', 0.5, 0, upto=3)
        with k.warp(crumple((-212, 6, f), 20, 1.4, 48)): k.ext(rounded(rect(-223, -11, -201, 14), 4, 1), f - 0.3, f + 5.6, 'bay', 'z', 0.8, 0, caps=(0, 1), upto=2)
        for y in (-32, 33):
            with k.at((-213, y, f + 3.5), R('x', 9 if y > 0 else -6) @ R('y', 5)): k.turn([(-3.5, 11.5), (1.6, 11.5), (1.6, 9.8), (-2.0, 9.6)], 'bay', 13, axis='z', upto=1); k.turn([(-1.8, 9.8), (0.6, 3.4), (1.8, 0)], 'bay', 8, axis='z', upto=1)
        k.pipe([(-162, -36, f + 1.5), (-170, -30, f + 5.5), (-186, -27, f + 4.6), (-197, -20, f + 6.0)], 1.7, 'bay', 7, steps=2, upto=1)
        mound(k, (-178, 28, f), 14, 13, 3.4, 5); mound(k, (-205, 14, f + 4.6), 8, 10, 1.8, 6, n=7); mound(k, (-228, -6, f), 7, 24, 2.6, 26)
    with k.tag('exhaust'), k.use(heat=1.0):
        blownlouvre(k, 'burn')
        with k.mirror(), finer(k, min(L, 2)):
            if L < 3:
                with k.warp(lambda V: V - np.column_stack([0 * V[:, 0], 0.2 * np.exp(-((V[:, 0] + 118) / 13) ** 2), 1.5 * np.exp(-((V[:, 0] + 118) / 13) ** 2)])): k.louvre(LOUVRE[0], 50, 12.4, 7, LOUVRE[1], 1.3)
            else:
                with k.at(LOUVRE[0], FACE): flatslats(k, (0, 0, 0.3), 50, 12.4, 7)
    with k.tag('rear'):
        for s in S:
            with side(k, s):
                hook(k, (-142.2, 31, 33), 180, 1.15); bx(k, -148.4, 52.5, 50.3, -143, 64.5, 55.2, 'paint', 0.3, 'y', upto=2); bx(k, -148.55, 53.2, 51.0, -148.3, 63.8, 54.6, 'pit', 0, 'y', upto=1); eye(k, (rear_x(56.6), 48.6, 56.6), (0, 1, 0), 2.4, REARN, upto=1, n=7, m=3)
                with k.warp(crumple((-147, 60, 48), 12, 0.8, 15)): bx(k, -148.1, 47.2, 47.4, -147.05, 71.3, 49.85, 'paint', 0.2, 'y', upto=1)
        with k.warp(crumple((-149, 23, 42), 16, 2.2, 17)): k.stowbox(-149.0, 9, 35, -143, 37, 48.5, latches=0) if L < 3 else k.ext(rect(9, 35, 37, 48.5), -149, -143, 'paint', 'x', 0, 0, caps=(1, 0), upto=3)
        towcable(k, [tuple(np.array([rear_x(z), y, z]) + REARN * 0.75) for y, z in ((-37.5, 55.6), (-20, 53.6), (0, 52.6), (20, 53.6), (37.5, 55.6))], (), upto=1, up=REARN)
        for z0, z1 in ((36.2, 38.6), (31.0, 33.0)): k.ext(rounded([(-149.4, -5), (-143, -6.5), (-143, 6.5), (-149.4, 5)], [2, 0, 0, 2], 2), z0, z1, 'paint', 'z', 0.3, 0, upto=2)
        for i in range(2):
            for e in S:
                with k.at((-145.5, -23, 35.6 + 6.9 * i), UPRIGHT), k.inst('link'): k.ext(rect(-3.0, e * 5.5 - 5, 3.0, e * 5.5 + 5), -1.5, 0.9, 'track', 'z', 0.25, 0, caps=(0, 1), upto=1)
    with k.tag('skirts'):
        for s in S:
            with side(k, s): burntskirts(k, s)
    with k.tag('stowage'):
        for n, (x0, s) in enumerate(((-84, 1), (-2, 1), (-84, -1), (12, -1))):
            with side(k, s), k.warp(crumple((x0 + 19, 64, 57), 24, (2.2, 1.2, 1.4, 2.4)[n], 50 + n)):
                if L == 3: k.ext([(56, 49.5), (68, 49.5), (68, 56), (63.6, 60.4), (56, 60.8)], x0, x0 + 38, 'paint', 'x', 0, 0, upto=3); n in (0, 3) and openlid(k, x0, x0 + 38, (74, 0, 0, 96)[n], seed=60 + n, up=3)
                elif n in (1, 2): bin_(k, x0, x0 + 38, latches=0)
                else: k.ext(rect(55, 49.5, 67.6, 55.4), x0, x0 + 38, 'paint', 'x', 0.3, 0, upto=2); openlid(k, x0, x0 + 38, (74, 0, 0, 96)[n], seed=60 + n, up=2)
        with k.mirror(): towcable(k, [(104, 65.6, 50.2), (88, 69.0, 50.2), (20, 69.8, 50.2), (-86, 69.6, 50.2)], (0.10, 0.72))
        mound(k, (-24, 62, 49.4), 16, 5.5, 2.0, 7); mound(k, (54, -61, 49.4), 5, 5.0, 1.4, 8, n=7)
        with k.at((-20, -62.6, 55.9), R('x', 48.4)): k.crowbar((-22, -4.2, 0.3), (1, 0, 0), (0, 0, 1), 44)


def lid(k, xs, ys, th, hinge, Q, seed, upto=2):
    """thin deck cover between xs and ys, buckled, turned by Q round hinge"""
    g = np.random.RandomState(seed); h = np.asarray(hinge, float); G = np.array([[(x, y, 0.5) for y in np.linspace(*ys, 5)] for x in np.linspace(*xs, 5)]); u = np.linspace(-1, 1, 5); G[..., 2] += 2.2 * (1 - u[:, None] ** 2) * np.cos(2.2 * u[None] + seed) + g.uniform(-0.5, 0.5, (5, 5)); sheet(k, (G - h) @ Q.T + h, th, 'paint', Q @ [0, 0, 1.0], upto=upto)


def turret_w(k):
    L = k.lod
    with finer(k, L - 1): shell(k, 'wreck'); applique(k, 'wreck')
    with k.tag('shell'): k.turn([(-4.5, 0), (-4.5, 37.0), (1.0, 38.5)], 'race', 38 if L == 1 else 28, axis='z', upto=3); looserace(k); underside(k)          # closed below out to the casting's edge: else one looks through the turret and out of the gun's port
    with k.tag('sights'):
        x0, x1, x2, y0, y1, zb, zt = 8, 32, 37.5, -31, -10, 33.0, ROOF + 8.4
        with k.warp(crumple((36, -20, 48), 13, 0.7, 25)):
            k.armour([(x0, y0, zb), (x1, y0, zb), (x1, y1, zb), (x0, y1, zb), (x0 + 1.5, y0 + 1.8, zt), (x1, y0 + 1.8, zt - 0.8), (x1, y1 - 1.8, zt - 0.8), (x0 + 1.5, y1 - 1.8, zt)], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], 'paint', 0.7, td={1: 0.4}, upto=3)
            bx(k, x1 - 0.5, y0 + 1.6, zt - 2.4, x2 + 1.2, y1 - 1.6, zt - 1.0, 'paint', 0.35, 'y', upto=2); bx(k, x1 - 0.5, y0 + 0.5, zb + 3, x2 - 0.4, y1 - 0.5, ROOF + 0.6, 'paint', 0.35, 'y', upto=2); bx(k, x1 + 0.1, y0 + 3, ROOF + 0.4, x1 + 0.4, y1 - 3, zt - 2.2, 'pit', 0, 'x', upto=3)
            for y in (y0 + 1.7, y1 - 3.5): bx(k, x1 - 0.5, y, ROOF - 1, x2, y + 1.8, zt - 1.6, 'paint', 0.3, 'z', upto=1)
        with k.at((3.5, -4.5, 0)):
            k.turn([(ROOF - 0.5, 5.4), (ROOF + 0.9, 5.2), (ROOF + 1.1, 4.1), (ROOF + 4.4, 3.9)], 'paint', 14, axis='z', upto=2); L == 3 and bx(k, -3.4, -3.4, ROOF - 0.5, 3.4, 3.4, ROOF + 4.8, 'paint', 0, 'z', upto=3, caps=(0, 0))
            with k.at((-1.2, 0.8, ROOF + 4.6), R('x', 19) @ R('y', -9) @ R('z', 35)): k.ext(rounded([(-3.4, -3.3), (2.6, -3.3), (3.6, -2.4), (3.6, 2.4), (2.6, 3.3), (-3.4, 3.3)], 0.8, 1), 0, 5.6, 'paint', 'z', 0.45, 0, upto=3); bx(k, 3.5, -2.1, 1.2, 3.8, 2.1, 4.8, 'pit', 0, 'x', upto=1)
    with k.tag('hatches'):
        c = (-14, -18, ROOF - 0.6); r = 15.5
        for (x, y), q, z0 in (((c[0], c[1]), 10.4, 2.9), (HATCH, 14.6, 2.7)):          # both openings black, the commander's lid thrown back, the loader's gone
            k.turn([(ROOF - 0.6, q + 5.5), (ROOF + z0, q + 2.4), (ROOF + z0, q)], 'paint', 40 if L == 1 else 24, axis='z', c=(x, y, 0), upto=3)
            if q > 12: k.turn([(ROOF + z0, q), (ROOF - 12, q)], 'pit', 40 if L == 1 else 24, axis='z', c=(x, y, 0), upto=2); k.turn([(ROOF - 12, q), (ROOF - 12, 0)], 'pit', 10, axis='z', c=(x, y, 0), upto=2)
            if q < 12 or L == 3: k.turn([(ROOF + z0 - 0.3, q + 0.05), (ROOF + z0 - 0.3, 0)], 'pit', 40 if L == 1 else 24, axis='z', c=(x, y, 0), upto=3)
        with k.at((c[0], c[1], ROOF + 2.9), R('z', 25)):          # the commander's lid stands open on its hinge
            for y in (-4, 4): k.rod((-11.9, y - 1.5, 0.9), (-11.9, y + 1.5, 0.9), 0.75, 'paint', n=8, upto=1)
            with k.at((-11.9, 0, 0.9), R('y', -118)), k.at((11.9, 0, -0.9)): disc(k, 11.4, (28, 24, 14, 9)[L], pan=True)
        for i in (0, 2, 3, 6): q = np.radians(45 * i + 22.5); bx(k, c[0] + r * 0.9 * np.cos(q) - 1.7, c[1] + r * 0.9 * np.sin(q) - 1.7, ROOF - 0.2, c[0] + r * 0.9 * np.cos(q) + 1.7, c[1] + r * 0.9 * np.sin(q) + 1.7, ROOF + 2.6, 'pit', 0.3, 'z', upto=1)
        px, py, pz = np.array(MG) - K.RING; GP = np.array([px, py, pz - 3.2]), R('z', 118) @ R('x', 38) @ R('y', 15)
        if L < 3: k.turn([(ROOF - 0.6, 4.4), (ROOF + 0.8, 4.2), (ROOF + 1.0, 2.6), (ROOF + 5.0, 1.9), (pz - 4, 1.7), (pz - 4, 0)], 'dark', 10, axis='z', c=(px, py, 0), upto=3)
        else:          # one plain post that ends inside the receiver, for the cradle between them is not drawn this far off
            with finer(k, 1): k.rod((px, py, ROOF - 0.5), GP[0] + GP[1] @ [0, 0, 3.6], 1.9, 'dark', n=7, caps=False, upto=3)
    with k.tag('gun'), k.at(*GP):          # the roof gun, its barrel gone soft
        roof_mg(k, True)
    with k.tag('smoke'):
        for s in S:
            with side(k, s):
                for i in range(4):
                    if (s, i) in ((1, 0), (-1, 1), (-1, 2)): continue
                    with k.at((31.4 - 6.4 * i, 52.2 + 1.75 * i, 21.0), R('z', 20 + 9 * i) @ R('y', (-20, 14, -26, -4)[i])), k.inst('tube'): k.turn([(-1.6, 0), (-1.4, 2.2), (1.4, 2.25), (1.6, 1.85), (8.2, 1.85)] if L == 1 else [(-1.6, 0), (-1.6, 1.95), (8.2, 1.85)], 'paint', 8, upto=2); k.turn([(8.2, 1.9), (5.0, 1.3), (5.0, 0)] if L == 1 else [(8.2, 1.9), (7.0, 0)], 'pit', 8, upto=2)
                k.pipe([(34.0, 50.2, 18.2), (22.4, 54.0, 17.4), (9.5, 57.9, 18.2)], 0, 'paint', steps=1, sec=rect(-1.5, -0.45, 1.5, 0.45), upto=1)
    with k.tag('basket'), k.warp(lambda V: K.dent((-88, -20, 27), 26, 15, (0.55, 0.2, -0.8))(K.dent((-86, 30, 24), 20, 9, (0.2, -0.5, -0.8))(V))):
        basket(k, load=False)
        with k.warp(crumple((-78, 21, 16), 14, 2.0, 27)), k.at((-77, 20, 9.2), R('z', 160)): can(k)
        mound(k, (-76, -12, 9.0), 10, 17, 3.0, 9, n=7)
    with k.tag('fittings'):
        for s in S:
            with side(k, s): k.turn([(37.0, 2.3), (39.2, 2.2), (39.4, 1.4), (41.6, 1.0), (41.6, 0)], 'dark', 6, axis='z', c=(-50, 33, 0), upto=1)
            for x, r in ((22, 3.45), (-46, 3.55)):
                p, n = on_cast(x, r)
                with side(k, s, 'lift%d' % x): eye(k, p + n * 0.35, np.cross([0, 0, 1.0], n), 2.9, n, upto=1, n=7, m=3)
        k.turn([(ROOF - 0.4, 4.6), (ROOF + 0.8, 4.4), (ROOF + 0.9, 3.4), (ROOF + 0.3, 3.2), (ROOF + 0.3, 0)], 'pit', 8, axis='z', c=(-42, -14, 0), upto=1)


def wreck(k):
    """burnt out: belly down, turret thrown off its ring, gun on the fender, hatches and engine covers blown open, rims without rubber, left track run off.
    Static; runs on the kit's LOD 1..3 with its heavy steel one level finer"""
    L = k.lod
    with k.use(wk=1, dust=0.5, rust=1.0):
        with k.at(*HPOSE):
            with k.tag('hull'): hull_w(k)
            with k.tag('gear'):
                for s in S:
                    with side(k, s):
                        with k.at((IDLER[0], TY, IDLER[1])), k.inst('irimn' if s > 0 else 'irim'): rim(k, IR - 2.5, 5.0, 4.8, near=s > 0, n=10)
                        with k.at((SPROCKET[0], TY, SPROCKET[1])), k.inst('spr'):
                            if L < 3: k.sprocket(TEETH, PR, 4.0, 18.6, n=21 if L == 1 else 18)
                            else: rim(k, PR)
                        for x, z in ROLL:
                            with k.at((x, TY, z)), k.inst('roller'), finer(k, L - 1): k.turn([(-7.0, 0), (-7.0, RR), (7.0, RR), (6.7, 0)], 'burnrim', 11, axis='y', upto=0)
            with k.at(*TPOSE):
                with k.tag('turret'): turret_w(k)
                with k.tag('barrel'), k.at(K.TRUNNION, R('y', DROOP)), finer(k, L): barrel(k, 'wreck')
        with k.tag('gear'):
            for s in S:
                with side(k, s):
                    for i, x in enumerate(WX):
                        if s > 0 and i == 2: continue          # torn off: lies beside the tank
                        with k.at((x + (0, 2, 0, -1, 1, 0, 0)[i], TY, WZW + (0, 0, 0, 0.4, 0, 0, 0)[i]), R('x', (0, 2, 0, -3, 0, 1, 0)[i])), k.inst('rimn' if s > 0 and i < 4 else 'rim' if s > 0 else 'rimr'): rim(k, near=s > 0 and i < 4, n=12 if s > 0 else 10)          # right: seen between the skirt's rags and the slack belt only
            with k.at(*FALLEN), k.inst('rimn'): rim(k, near=True)          # the fallen one lies half on a broken link
        with k.tag('ground'):
            for x, y, a, b, h, n in ((62, 59, 19, 10, 2.4, 11), (2, 63, 24, 11, 3.0, 12), (-58, 60, 21, 10, 2.2, 13), (58, -61, 22, 10, 2.6, 14), (-14, -60, 25, 11, 2.8, 15)): mound(k, (x, y, 0), a, b, h, n, upto=2, n=10 if y < 0 else 14)
            with k.at((-52, 104, 1.7), R('x', 9) @ R('z', 40)): 
                disc(k, 14.6, (30, 26, 14, 10)[L], 1.8)          # the loader's lid
                with finer(k, L - 1): k.torus(11.9, 0.55, 'dark', 'z', (0, 0, 1.8), n=26, m=3, upto=0)
            for x, y, z, a in ((151, 96, 1.5, 25), (-30, 92, 1.5, -38), (28.6, 93.5, 1.05, 8)):
                for e in S:
                    if z < 1.5 and e > 0: continue
                    with k.at((x, y, z), R('z', a)), k.inst('link' if z > 1.4 else 'linkw'): k.ext(rect(-3.0, e * 5.5 - 5, 3.0, e * 5.5 + 5), -1.5, 0.9, 'track', 'z', 0.25, 0, caps=(0, 1), upto=1)


def ribbon(P, S_, lod, w=TW, base=0.9, inn=1.5, horn=3.6, hw=1.3):
    """open or closed run of track without its rubber pads through the pin line P (n, 3), S_ = links so far: outer face, inner face, guide horns, link ends"""
    P = np.asarray(P, float); d = np.gradient(P, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); y = np.array([0, 1.0, 0]) - d * d[:, 1:2]; y /= np.linalg.norm(y, axis=1, keepdims=True); N = np.cross(y, d); n = len(P); V, Nn, UV, F = [], [], [], []; h = w / 2; c = K.BELT
    def strip(o0, y0, o1, y1, u0, u1):
        q0, q1 = P + N * o0 + y * y0, P + N * o1 + y * y1; nn = np.cross(q1 - q0, d); nn /= np.linalg.norm(nn, axis=1, keepdims=True); i = np.arange(n - 1) + 2 * n * len(V)
        V.append(np.vstack([q0, q1])); Nn.append(np.vstack([nn, nn])); UV.append(np.vstack([np.column_stack([np.full(n, u), S_]) for u in (u0, u1)])); F.append(np.vstack([np.column_stack([i, i + n, i + n + 1]), np.column_stack([i, i + n + 1, i + 1])]))
    strip(base, -h, base, h, *c['outer']); strip(-inn, h, -inn, -h, *c['inner'][::-1])
    if lod < 3: strip(-inn, hw, -inn - horn, hw, *c['horn'][::-1]); strip(-inn - horn, -hw, -inn, -hw, *c['horn']); a = c['side']; e = a[0] + (a[1] - a[0]) * (inn + base) / 4.1; strip(base, h, -inn, h, e, a[0]); strip(-inn, -h, base, -h, a[0], e)
    else: a = c['side']; e = a[0] + (a[1] - a[0]) * (inn + base) / 4.1; strip(base, h, -inn, h, e, a[0])          # far off: the outer edge only, or one sees through between the two faces
    m = K.geo.Mesh(); m.V, m.N, m.UV, m.F = np.vstack(V), np.vstack(Nn), np.vstack(UV), np.vstack(F); a, b, e = m.V[m.F].transpose(1, 0, 2); m.F = m.F[(np.cross(b - a, e - a) * m.N[m.F].sum(1)).sum(1) > 0]; m.T = m.UV % 1.0; m.FC = m.FP = np.zeros(len(m.F), int); m.charts = []; m.parts = [K.geo.frame()]; m.ID = np.zeros(len(m.F), int); return m


def _slack():
    """the right track, still closed, hanging slack"""
    f = lambda x, z: in_hull((x, -TY, z))[[0, 2]]; C = [(*f(*IDLER), IR - 2.5 + 1.5)] + [(*f(*q), RR + 1.5) for q in ROLL] + [(*f(*SPROCKET), PR)] + [(x, WZW, WRW + 1.5) for x in WX[::-1]]; return K.BeltPath(C, 84, sag=[2.6, 3.4, 3.8, 3.4, 2.4] + [0] * 8)


def _thrown():
    """the left track: broken on top, one end hangs from the rollers, the other lies on the ground before the tank; pin line, front over the top to the rear and back"""
    f = lambda x, z: in_hull((x, TY, z)); c = f(*SPROCKET); P = [f(18, 28.5) + [0, 3, 0], f(12, 36) + [0, 2, 0], f(0, 43.0), f(-24, 45.0), f(-47, 43.2), f(-70, 45.0), f(-96, 44.6)] + [c + [PR * np.cos(np.radians(a)), 0, PR * np.sin(np.radians(a))] for a in range(82, 236, 17)]
    P += [(-97, TY, 2.6), (-86, TY, 1.2), (-40, TY, 1.2), (10, TY, 1.2), (60, TY, 1.2), (95, TY + 0.5, 1.2), (118, TY + 3, 1.2), (140, TY + 8, 1.6), (156, TY + 13, 1.3), (170, TY + 18, 2.6), (178, TY + 21, 5.8)]; return K.smooth_path([tuple(p) for p in P], 4)


def wreck_belt(lod):
    """both tracks of the wreck in one mesh"""
    b = _slack(); i = K._simplify(b.P, (0, 0.25, 0.8, 2.6)[lod], True, 6); P = np.vstack([b.P[i], b.P[i[:1]]]); r = ribbon(np.column_stack([P[:, 0], np.full(len(P), TY), P[:, 1]]), np.r_[b.S[i], b.L + b.S[i[0]]] / b.pitch, lod); r = K.mirrored(r)
    q = _thrown(); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))] / BELT.pitch; j = K._simplify(q, (0, 0.25, 0.8, 2.6)[lod], False, 6); l = ribbon(q[j], s[j], lod)
    m = l.copy(); n = len(l.V); m.V, m.N, m.UV, m.T = [np.vstack([getattr(l, a), getattr(r, a)]) for a in ('V', 'N', 'UV', 'T')]; m.F = np.vstack([l.F, r.F + n]); m.FC = m.FP = m.ID = np.zeros(len(m.F), int); m.pair = True; return m


def burnt_belt(bm):
    """the link's maps after the fire: grey-brown scale, ash in the hollows, no rubber"""
    q = {a: (v.copy() if hasattr(v, 'shape') else v) for a, v in bm.items()}; h, w = q['rough'].shape; v = np.arange(h) * 2 * np.pi / h; g, u = np.meshgrid(v, np.arange(w) * 0.03, indexing='ij'); n = M.fbm(u, np.cos(g) * 1.3, np.sin(g) * 1.3, 4, seed=611); f = M.fbm(u * 5, np.cos(g) * 6, np.sin(g) * 6, 3, seed=612)
    a = q['color'].astype(np.float32) / 255; l = a.mean(2, keepdims=True); c = M.mix(M.c_(0.27, 0.185, 0.130), M.c_(0.29, 0.265, 0.245), smoothstep(-0.2, 0.3, n)[..., None]) * (0.42 + 1.7 * l) * (1 + 0.25 * f[..., None])
    o = bm['ao'].astype(np.float32)[..., None] / 255; c = c * (0.35 + 0.65 * o); q['color'] = M.B_(c); q['rough'] = M.B_(np.full((h, w), 0.9) + 0.06 * f); q['metal'] = np.zeros_like(q['metal']); return q


LOD_BLOCKS = True                                              # build.py: every LOD has charts of its own, baked among the parts that LOD really has
BLOCK, BLOCK_W = (768, 352, 176), (640, 288)                    # squares for LOD1.. in the 2048 sheets
BUDGET = dict(turret=(10900, 3800, 1240, 320), track=(5100, 2450, 1150, 310), hull=(9500, 3400, 1180, 400), barrel=(2000, 850, 390, 120), roof_mg=(2000, 400, 100, 40))          # shares inside MODEL_SPEC's totals
_GRAIN = {}


def DETAIL(m):
    """tiling grain over the baked sheets, 3 to 4 times as fine as their texels: brush drag and dust in the paint, pores, a few bright nicks. mod2x: 0.5 = no change"""
    if not _GRAIN:
        n = 512; g = np.random.RandomState(19); f = np.hypot(*np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n))) * n
        band = lambda a, b, s=1.0: (lambda q: q / q.std())(np.fft.ifft2(np.fft.fft2(g.randn(n, n)) * np.exp(-(f / b) ** 2) * (1 - np.exp(-(f / a) ** 2))).real)
        q = 0.012 * band(12, 60) + 0.020 * band(60, 170); q -= 0.10 * (band(20, 70) > 2.6); q += 0.10 * (band(24, 90) > 2.75); _GRAIN['d'] = M.B_(np.clip(0.5 + q - q.mean(), 0, 1))
    r = m['rough'].astype(np.float32) / 255; return dict(detail=_GRAIN['d'], dmask=M.B_(smoothstep(0.22, 0.34, r)), dscale=11.0, dname='cf_tank_w_grain')


DMG_EDGE = True                                                # wear and grime of the clean tank measure to its own edges only: no ghosts of craters and torn skirts
DMG_OCC = True                                                 # pieces only the damaged state has are shaded by the damaged tank (build.bake_own)
MATCH = True                                                   # LOD1..3 get the brightness of the level before them
FAR_ROUGH = 0.11                             # LOD1 and further: this much rougher where the paint is satin, or the turret's shoulder flashes up when the level switches (0: 14 %, limit 12)
MATCH_WRECK = True                                             # the wreck's coarse levels too
TRIM, TRIM_KEEP = ('hull', 'turret', 'gear'), ('armour', 'shell', 'ring', 'applique', 'sights')          # build.trim: LOD0 and 1 without the triangles nobody can ever see
TRIM_WRECK = True                                              # build.trim_wreck: the wreck without the triangles nobody can ever see: they pay for its round wheels
TRIM_LOW, TRIM_LEAST = 65, 115                                  # undersides higher than 65 u stay (a crouching man looks up at them); paid for by dropping what shows under 115 pixels, not 100
PRUNE = True                                                   # and pieces a LOD leaves out get no texels
DROPS = {'hull': (0, 7.0, 9.0, 34.0, 1.6), 'turret': (0, 7.0, 9.0, 37.0, 2.4), 'barrel': (0, 5.0, 8.0, 30.0, 2.0), 'roof_mg': (0, 5.0, 8.0, 30.0, 2.0), 'wreck': (0, 6.0, 9.0, 34.0, 1.8)}          # coarser from LOD1 on than the kit's DROP
PARTS = dict(hull=hull, turret=turret, barrel=barrel, roof_mg=roof_mg)
DAMAGED = dict(hull=lambda k: hull(k, 'dmg'), turret=lambda k: turret(k, 'dmg'))          # body group "damage"
SPIN = ('wheels', 'rollers', 'idler', 'sprocket')              # blurred round their hubs in the tracks' blur skins 8 and 17
ALONE = dict(gear=['wheels'])                                  # wheels turn and share texels: they shade only each other


# ---------------------------------------------------------------- materials only this tank uses
def brass(s): return M.raw(M.c_(0.62, 0.47, 0.22) * (1 + 0.15 * s.mid + 0.1 * s.hi)[:, None], 0.34 + 0.1 * s.mid, 0.9, None, 0)
def leather(s, base): e = smoothstep(0.55, 0.15, s.ed + 0.3 * s.hi); c = np.asarray(base) * (1 + 0.22 * s.mid + 0.12 * s.hi)[:, None]; return M.raw(M.mix(c, c * 1.7 + 0.05, 0.35 * e), 0.56 + 0.1 * s.mid, 0, 0.05 * s.hi + 0.02 * s.fine, 0, keep=1)
def pad_(s): return leather(s, M.c_(0.150, 0.122, 0.095))          # brown leathercloth, rubbed at the seams
def cushion(s): return leather(s, M.c_(0.315, 0.300, 0.235))          # field grey


def cabin(s):
    """inside of the turret: cream paint, scuffed and greasy where men lean. Bright at the rim and quickly darker below it, or the front wall looks like a second closed lid"""
    dp = np.maximum(62 + ROOF + 0.4 - s.z, 0); g = (0.30 + 0.78 * np.exp(-dp / 7.0))[:, None]; c = M.c_(0.52, 0.51, 0.425) * g * (1 + 0.05 * s.lo + 0.05 * s.mid + 0.03 * s.hi)[:, None]; d = smoothstep(0.10, 0.45, s.f(0.16, 3, 700) + 0.35 * s.hi) * 0.45 + 0.35 * smoothstep(14.0, 2.0, s.z - 62 + 4 * s.mid); k = smoothstep(0.46, 0.52, s.f(0.9, 3, 701) + 0.15 * s.fine) * 0.55
    return M.raw(M.mix(M.mix(c, M.c_(0.30, 0.275, 0.225), np.clip(d, 0, 0.7)), M.c_(0.16, 0.15, 0.135), k), 0.55 + 0.15 * d, 0, -0.02 * k, 0, keep=1)


def net(s):
    """camouflage net rolled up: knotted cord full of cloth strips in green, brown and straw"""
    a, b, c = s.f(0.55, 3, 710), s.f(0.75, 3, 711), s.f(2.0, 2, 712); q = M.mix(M.mix(np.tile(M.c_(0.150, 0.180, 0.095), (s.n, 1)), M.c_(0.255, 0.190, 0.120), smoothstep(0.02, 0.14, a)), M.c_(0.400, 0.365, 0.225), smoothstep(0.14, 0.24, b))
    h = 0.5 + 0.5 * np.clip(2.2 * c + 0.8 * a, -1, 1); return M.raw(q * (0.45 + 0.75 * h)[:, None], 0.96, 0, 0.55 * h, 0)


def treadplate(s):
    """floor of the basket: grey paint walked through to the steel on the ridges of the tread plate"""
    a, b = (s.x + s.y) * 0.62, (s.x - s.y) * 0.62; q = np.where((np.floor(a) + np.floor(b)) % 2 > 0, np.abs(a % 1 - 0.5) * 2 + 3.0 * np.maximum(np.abs(b % 1 - 0.5) - 0.32, 0), np.abs(b % 1 - 0.5) * 2 + 3.0 * np.maximum(np.abs(a % 1 - 0.5) - 0.32, 0)); r = smoothstep(0.42, 0.24, q)
    c = M.c_(0.30, 0.285, 0.24) * (1 + 0.10 * s.mid + 0.08 * s.hi)[:, None]; w = r * smoothstep(-0.25, 0.25, s.mid + 0.4 * s.hi); return M.raw(M.mix(c, M.STEEL * 1.05, 0.7 * w), 0.62 - 0.2 * w, 0.5 * w, 0.10 * r, 0, keep=1)


def pennant(s):
    """blue march flag: thin cotton, washed out, a hem"""
    f = np.clip(s.S / np.maximum(s.wh(), 1e-6), 0, 1); h = smoothstep(0.055, 0.035, np.minimum(f.min(1), 1 - f.max(1))); return M.raw(M.c_(0.225, 0.350, 0.545) * (1 + 0.12 * s.mid + 0.06 * s.hi - 0.22 * h)[:, None], 0.92, 0, 0.03 * np.sin(s.S[:, 0] * 9), 0, keep=1)


def helmet(s): o = paint(s, OLIVE * M.c_(0.86, 0.92, 0.95)); o['paint'] *= 0.0; return o
def projectile(s): f = s.z; c = np.where(((f > 90.5) & (f < 92.0))[:, None], M.c_(0.62, 0.50, 0.12), M.c_(0.085, 0.088, 0.085)); return M.raw(c * (1 + 0.1 * s.mid)[:, None], 0.5, 0, None, 0, keep=1)          # black, a yellow band
def polymer(s): return M.raw(M.c_(0.060, 0.060, 0.062) * (1 + 0.15 * s.mid + 0.1 * s.fine)[:, None], 0.62 + 0.06 * s.mid, 0, 0.012 * s.fine, 0)
def cap(s): return M.raw(M.c_(0.165, 0.172, 0.135) * (1 + 0.18 * s.mid + 0.1 * s.fine)[:, None], 0.80 + 0.05 * s.mid, 0, 0.01 * s.fine, 0.4)          # rubber caps of the smoke dischargers, grey-green


OLIVE = M.c_(0.232, 0.241, 0.176)                              # yellow olive (RAL 6014 class, by eye), a few years of sun on it
DUST, EARTH, EARTH_WET = M.c_(0.440, 0.405, 0.335), M.c_(0.330, 0.285, 0.220), M.c_(0.170, 0.142, 0.108)
_kit = dict(M.MATS); _weather, _winter = M.weather, M.winter


def paint(s, base=None, ripple=False, gloss=0.0):
    """West: thick matt olive. Edges first rub pale, bare metal only where boots, tools and branches reach; rain draws streaks, seams hold grime"""
    base = TP.tone(s, OLIVE) if base is None else base; w = np.clip(s.p('wear', 1.0), 0, 3); ru = s.p('rust', 0.5); cast = s.p('cast'); scuff = s.p('scuff'); side_ = 1 - s.up; vf = s.f(5.5, 1, 431)
    col = base * (1 + 0.06 * s.tone() + 0.06 * s.lo + 0.04 * s.mid + 0.03 * s.hi + 0.045 * s.fine + 0.05 * vf)[:, None]; pale = col * 1.22 + M.c_(0.030, 0.030, 0.024)
    col = M.mix(col, pale, np.clip(0.22 * s.up + 0.26 * smoothstep(0.0, 0.5, s.lo + 0.3 * s.mid) * (0.4 + 0.6 * s.up), 0, 0.5))
    rough = 0.45 - gloss + 0.09 * s.lo + 0.06 * s.mid + 0.03 * s.fine; h = 0.012 * s.f(1.9, 2, 410) + 0.008 * vf + cast * (0.09 * s.f(1.05, 3, 411) + 0.05 * s.f(0.30, 2, 412) - 0.10 * smoothstep(0.30, 0.42, s.f(1.7, 2, 419)))
    if ripple:
        v = s.S[:, 1] / 0.62; u = np.abs(s.S[:, 0] / s.wh()[:, 0] - 0.5) * 2; r = np.abs(np.sin(np.pi * (v + 0.35 * u * u + 0.25 * s.mid))); h = h + 0.12 * r * (1 - 0.6 * u); col = col * (0.84 + 0.18 * r)[:, None]
    run2 = M.fbm(s.x * 0.9, s.y * 0.9, s.z * 0.05, 2, seed=521); col = col * (1 - 0.20 * smoothstep(0.14, 0.42, s.run) * side_)[:, None]; col = M.mix(col, pale, 0.26 * smoothstep(0.18, 0.42, run2) * side_)
    rub = smoothstep(0.55, 0.18, s.ed + 0.28 * s.hi + 0.15 * s.mid + 0.12 * s.fine) * np.clip(0.35 + 0.35 * w, 0, 1); col = M.mix(col, pale * 1.10, rub * 0.62); rough -= 0.10 * rub          # rubbed edges
    pat = smoothstep(0.06, 0.30, s.f(0.075, 3, 413) + 0.25 * s.mid + 0.12 * (w - 1)); edge = w * smoothstep(0.40, 0.26, s.ed + 0.60 * s.hi + 0.40 * s.mid + 0.25 * s.fine + 0.16 - 0.08 * w) * pat
    kn = smoothstep(0.455, 0.475, s.f(0.55, 3, 414) + 0.16 * s.fine + 0.08 * vf + 0.03 * w) * smoothstep(0.18, 0.42, s.f(0.05, 3, 415)) * w * 0.8; sc = scuff * smoothstep(0.22, 0.38, s.f(0.42, 3, 416) + 0.40 * s.hi + 0.15 * s.fine) * 0.62
    chip = np.clip(np.maximum(np.maximum(edge, kn), sc) * smoothstep(0.25, 0.6, s.ao), 0, 1); core = smoothstep(0.62, 0.80, chip); pol = np.clip(s.p('polish'), 0, 1); prim = smoothstep(0.24, 0.40, chip)
    col = M.mix(col, M.c_(0.235, 0.200, 0.165) * (1 + 0.15 * s.hi)[:, None], prim * 0.8)
    rc, ra = M.rusty(s, ru * smoothstep(-0.1, 0.5, s.mid + 0.6 * s.hi) * (1 - pol)); col = M.mix(col, M.mix(np.tile(M.STEEL * 0.72, (s.n, 1)), rc * 0.85, ra), core)
    rough += (0.45 + 0.35 * ra - rough) * core; metal = core * (0.9 - 0.8 * ra); h -= 0.035 * smoothstep(0.24, 0.45, chip)
    scr = smoothstep(0.962, 0.978, M.ridged(s.x * 0.10 + s.z * 0.06, s.y * 0.22, s.z * 0.25 - s.x * 0.04, 2, seed=417)) * smoothstep(0.05, 0.3, s.lo) * np.clip(w, 0, 2) * 0.4; col = M.mix(col, pale * 1.15, scr)
    gr = smoothstep(1.3, 0.05, s.cv + 0.4 * s.mid); col = col * (1 - 0.42 * gr)[:, None]
    weep = ru * smoothstep(0.30, 0.55, s.run + 0.15 * s.mid) * smoothstep(3.6, 0.3, s.ed) * side_ * 0.28; return M.raw(M.mix(col, M.RUST_L * 0.60, weep * (1 - core)), rough, metal, h, 1 - core)


def rubber(s):
    """tyres, pads: near black, chunked at the edges, pale with dust where it runs"""
    o = _kit['rubber'](s); o['color'] = np.clip(o['color'] * 0.72, 0, 1); return o


def skirt(s):
    """painted rubber sheet: the paint is gone along the lower edge and flakes in patches"""
    o = paint(s); low = smoothstep(37.0, 30.5, s.z + 2.6 * s.mid + 1.6 * s.hi); q = np.clip(np.maximum(low * 0.85, smoothstep(0.27, 0.36, s.f(0.085, 3, 432) + 0.30 * s.hi + 0.08 * s.fine) * 0.38), 0, 1)
    o['color'] = M.mix(o['color'], M.c_(0.105, 0.102, 0.096) * (1 + 0.2 * s.mid)[:, None], q); o['rough'] += (0.86 - o['rough']) * q; o['metal'] *= 0.1; o['height'] += 0.07 * s.f(0.10, 2, 433) - 0.012 * q
    o['paint'] *= 1 - q; o['soft'] = 1; return o


def sleeve(s): o = paint(s, TP.tone(s, OLIVE) * M.c_(0.93, 0.95, 0.97)); o['height'] += 0.10 * s.f(0.16, 2, 460); return o


def _frac(s): return np.clip(s.S / np.maximum(s.wh(), 1e-6), 0, 1)


def _slats(s, u):
    """painted slats over a dark pit: grilles and louvres from LOD2 on"""
    o = paint(s); n = np.maximum(s.p('sn', 8), 1); f = _frac(s); q = np.abs((f[:, u] * n) % 1 - 0.5) * 2; e = np.minimum(f.min(1), 1 - f.max(1)); k = smoothstep(0.50, 0.72, q) * (e > 0.035) * (s.wh().min(1) > 2.5)
    o['color'] = o['color'] * (1 - 0.93 * k)[:, None]; o['metal'] *= 1 - k; o['paint'] *= 1 - k; return o


def bar(s):
    """bar of the intakes: painted on top, its flanks lost in the dark of the shaft"""
    o = paint(s); q = 0.28 + 0.72 * smoothstep(0.45, 0.85, s.up); o['color'] = o['color'] * q[:, None]; o['paint'] *= smoothstep(0.45, 0.85, s.up); return o


def slats(s): return _slats(s, 1)
def slats2(s): return _slats(s, 0)


def wheelface(s):
    """a whole wheel on one disc: tyre, rim, dish, hub"""
    q = np.linalg.norm(_frac(s) - 0.5, axis=1) * 2; wf = s.p('wf', 0.8); a, b = paint(s), rubber(s); k = smoothstep(wf - 0.02, wf + 0.02, q)
    sh = (1 - 0.55 * smoothstep(0.10, 0.0, np.abs(q - 0.42)) - 0.35 * smoothstep(0.05, 0.0, np.abs(q - wf)))[:, None]
    for n in ('color', 'rough', 'metal', 'height', 'paint'): t = k[:, None] if n == 'color' else k; a[n] = a[n] * (sh if n == 'color' else 1) * (1 - t) + b[n] * t
    return a


def wheelback(s): o = rubber(s); o['color'] *= 0.75; return o


def stow(s):
    """the basket and its load as one block: canvas above, armour strips below"""
    o = M.MATS['canvas'](s); q = smoothstep(15.2, 14.4, s.z - 62) * (s.N[:, 2] < 0.6); p = paint(s); o['color'] = M.mix(o['color'] * (0.62 + 0.38 * smoothstep(-0.2, 0.3, s.f(0.16, 2, 445)))[:, None], p['color'], q); return o


def torn(s):
    """the lips of a hole: dark steel, heat-tinted; only the third that the shot struck is broken fresh and bright (part parameter lit); black throat"""
    f = (_frac(s) - 0.5) * 5.4; r = np.linalg.norm(f, axis=1); a = np.arctan2(f[:, 1], f[:, 0]) - s.p('lit'); o = paint(s); st = smoothstep(1.95, 1.45, r + 0.3 * s.hi + 0.25 * s.mid); ins = smoothstep(1.18, 0.96, r + 0.10 * s.hi)
    br = 0.8 * smoothstep(0.52, 0.90, np.cos(a) + 0.22 * s.hi + 0.12 * s.mid) * smoothstep(1.05, 1.35, r + 0.1 * s.hi) * smoothstep(2.0, 1.65, r + 0.2 * s.hi); hot = M.mix(np.tile(M.c_(0.175, 0.150, 0.132), (s.n, 1)), M.c_(0.150, 0.158, 0.185), smoothstep(-0.2, 0.3, s.mid + 0.4 * s.hi)) * 0.82 * (1 + 0.35 * s.hi)[:, None]
    o['color'] = M.c_(0.066, 0.057, 0.050) * (1 + 0.45 * s.hi + 0.25 * s.mid)[:, None]; o['metal'] = o['metal'] * 0; o['rough'] = np.full(s.n, 0.90)          # the roots of the lips: scorched, no paint and no whitewash left, so the outline sinks into the soot round it
    o['color'] = M.mix(o['color'], M.mix(hot, M.STEEL * (0.62 + 0.25 * s.hi)[:, None], br), st); o['color'] = M.mix(o['color'], M.SOOT * 0.6, ins)
    o['metal'] = np.maximum(o['metal'], st * (0.25 + 0.65 * br)) * (1 - ins); o['rough'] = o['rough'] * (1 - st) + (0.66 - 0.26 * br) * st; o['rough'] += (0.95 - o['rough']) * ins; o['paint'] *= 0; o['height'] += 0.08 * s.hi * st; o['keep'] = 1; return o


def primer(s):
    """armour that a lost plate had covered: dull red oxide primer put on at the works, scraped to dark steel where the plate rubbed, years of dirt washed in from above,
    soot of the hit that took the plate off, thickest at the rim. No paint in it, so the winter skin finds nothing to wash"""
    n1, n2, n3 = s.f(0.09, 4, 670), s.f(0.34, 4, 671), s.f(1.2, 2, 672); c = M.mix(M.c_(0.225, 0.128, 0.094) * (1 + 0.22 * n2 + 0.10 * n3)[:, None], M.c_(0.165, 0.126, 0.106) * (1 + 0.2 * n2)[:, None], smoothstep(-0.15, 0.25, n1))
    st = smoothstep(0.16, 0.30, n2 + 0.45 * n1 + 0.12 * n3); c = M.mix(c, M.c_(0.195, 0.186, 0.178) * (1 + 0.25 * n3)[:, None], 0.85 * st)
    run = smoothstep(-0.05, 0.35, M.fbm(s.x * 0.42, s.y * 0.42, s.z * 0.045, 3, seed=673) + 0.2 * n2); c = M.mix(c, M.c_(0.275, 0.240, 0.190) * (1 + 0.15 * n3)[:, None], 0.42 * run * (1 - 0.5 * st))          # dirt in runs
    e = smoothstep(3.4, 0.3, s.ed + 2.2 * n2 + 0.8 * n3); so = np.clip(0.80 * e + 0.38 * smoothstep(0.0, 0.40, n1 - 0.3 * n2), 0, 0.86); c = M.mix(c, M.SOOT * 1.15, so)
    return M.raw(c, 0.84 - 0.14 * st + 0.06 * n3, 0.35 * st * (1 - so), 0.03 * n2 + 0.02 * n3 - 0.02 * st, 0)


def under_plate(s):
    """share of a texel of the casting that lay behind a panel the damaged tank has lost (LOST['dmg']): the crew's brush never got there. It ends well inside the panel's rear
    edge and top, so that nobody sees it past the panel on the clean tank, and not in a line: strokes of the brush run in from behind, wash dripped down from above"""
    if not s.p('cover').any(): return np.zeros(s.n, np.float32)
    P = s.P - np.asarray(K.RING, np.float32); w = np.zeros(s.n, np.float32); x, z = P[:, 0], P[:, 2]
    st = M.fbm(x * 0.05, s.y * 0.05, z * 0.36, 3, seed=675) + 0.45 * M.fbm(x * 0.12, s.y * 0.12, z * 1.1, 2, seed=676); dr = M.fbm(x * 0.34, s.y * 0.34, z * 0.05, 3, seed=677) + 0.3 * s.hi
    for q, i in LOST['dmg']:
        a = smoothstep(-0.5, 0.7, x - (PLATE[i + 1][1][0] + 9.0) + np.clip(11.0 * st, -4.5, 4.0) + 0.6 * s.hi); b = smoothstep(-0.4, 0.8, PZ[2] - 3.0 - z - 6.5 * smoothstep(0.02, 0.34, dr) + np.clip(3.0 * st, -1.2, 1.6))
        w = np.maximum(w, (P[:, 1] * q > 20) * smoothstep(PLATE[i][1][0] + 2.0, PLATE[i][1][0], x) * a * b * (1 - 0.75 * smoothstep(0.30, 0.36, st + 0.25 * s.fine)))          # the last factor: a few stray strokes
    return w * (s.p('cover') > 0)


def gouged(s):
    """furrow of a shot that glanced off: smeared, streaked steel along its way, brightest on the crest at the far end, soot in the lee of the crest"""
    f = (_frac(s) - 0.5) * M.c_(8.4, 3.4); u, v = f[:, 0], f[:, 1]; q = np.hypot((u - 0.35) / 3.3, v / (1.25 * (0.72 + 0.34 * np.clip((u - 0.35) / 3.3, -1, 1)))); o = paint(s); k = M.fbm(u * 0.35, v * 5.0, s.tone(7) * 5, 3, seed=655)
    st = smoothstep(0.96, 0.84, q + 0.10 * s.hi + 0.08 * k); br = smoothstep(-0.1, 0.35, k + 0.10 * u - 0.05) * smoothstep(0.98, 0.70, q) * 0.85; dk = smoothstep(0.35, 0.10, np.hypot((u - 2.0) / 3.2, v / 1.3)) * 0.8
    o['color'] = M.mix(o['color'], M.c_(0.085, 0.072, 0.062), 0.85 * smoothstep(1.35, 0.95, q + 0.3 * s.mid)); o['color'] = M.mix(o['color'], M.mix(np.tile(M.c_(0.190, 0.172, 0.158), (s.n, 1)), M.STEEL * (0.60 + 0.2 * k)[:, None], br), st); o['color'] = M.mix(o['color'], M.SOOT, dk * st)
    o['metal'] = np.maximum(o['metal'], st * (0.30 + 0.60 * br)) * (1 - 0.8 * dk); o['rough'] = o['rough'] * (1 - st) + (0.60 - 0.22 * br) * st; o['paint'] *= 0; o['height'] += 0.10 * k * st; o['keep'] = 1; return o          # no paint: whitewash would edge the furrow in white


def bay(s):
    """inside of the burnt-out engine bay: sooty steel with rust where water stood, ash on whatever lies flat"""
    n, g = s.f(0.12, 4, 630), s.f(0.7, 3, 631); c = M.mix(M.c_(0.058, 0.052, 0.048) * (1 + 0.5 * g)[:, None], M.c_(0.150, 0.095, 0.064) * (1 + 0.4 * g)[:, None], smoothstep(0.05, 0.40, n + 0.3 * g)); a = smoothstep(0.6, 0.95, s.up) * smoothstep(-0.12, 0.28, s.f(0.10, 4, 632) + 0.45 * g)
    return M.raw(M.mix(c, M.c_(0.300, 0.288, 0.272) * (1 + 0.3 * g)[:, None], 0.75 * a), 0.95, 0, 0.16 * g + 0.10 * a, 0, ash=1)


def burn(s):
    """thin sheet torn by a blast: blue-brown heat colours, bright broken edges, soot"""
    b = smoothstep(-0.2, 0.4, s.mid + 0.5 * s.hi); col = M.mix(np.tile(M.c_(0.20, 0.165, 0.145), (s.n, 1)), M.c_(0.115, 0.115, 0.135), b); e = smoothstep(0.35, 0.05, s.ed + 0.2 * s.hi)
    return M.raw(M.mix(col, M.STEEL * 0.75, e * 0.8), 0.62 - 0.2 * e, 0.45 + 0.4 * e, 0.03 * s.hi, 0)


def rimless(s):
    """a rim whose tyre has burnt off it: red-brown scale over dark steel, bolts round hub and dish (part parameter bolt: how many; below zero on the hub's cap), a grey
    breath of ash on what lies flat and in the corners, no more"""
    rc, _ = M.rusty(s, np.ones(s.n, np.float32)); n1, n2 = s.f(0.22, 4, 620), s.f(0.8, 3, 625); c = M.mix(rc * 0.58, M.c_(0.150, 0.128, 0.115) * (1 + 0.2 * s.hi)[:, None], smoothstep(-0.15, 0.25, n1 + 0.2 * n2))
    a = smoothstep(-0.10, 0.45, n1 + 0.5 * n2 + 0.55 * np.clip(s.N[:, 2], 0, 1) + 0.30 * smoothstep(1.4, 0.1, s.cv) - 0.12); c = M.mix(c, M.c_(0.315, 0.290, 0.265) * (1 + 0.12 * s.hi)[:, None], 0.55 * a); h = 0.05 * s.hi + 0.03 * s.fine + 0.05 * n2; b = s.p('bolt'); W = s.wh(); f = _frac(s)
    e = smoothstep(0.7, 0.1, s.ed + 0.2 * s.hi) * smoothstep(-0.1, 0.25, n2); c = M.mix(c, M.c_(0.30, 0.225, 0.180), 0.45 * e)          # rubbed rims
    if (b != 0).any():
        hub = (b < 0) & (np.abs(W[:, 0] / W[:, 1] - 1) < 0.02); d = np.full(s.n, 9.0, np.float32); m = np.maximum(np.abs(b), 1)
        x, y = (f[:, 0] - 0.5) * W[:, 0], (f[:, 1] - 0.5) * W[:, 1]; t = np.arctan2(y, x) * m / (2 * np.pi); q = np.hypot(x, y); R_ = 0.33 * W[:, 0]; d[hub] = np.hypot(q - R_, np.abs(t - np.round(t)) / m * 2 * np.pi * R_)[hub]
        dish = (b > 0) & (W[:, 0] > 2 * W[:, 1]); u = f[:, 0] * m; w_ = W[:, 0] / m * 0.62; d[dish] = np.hypot(np.abs(u - np.floor(u) - 0.5) * w_, (f[:, 1] - 0.68) * W[:, 1])[dish]
        k_ = smoothstep(0.62, 0.42, d); g = smoothstep(1.05, 0.62, d) * (1 - k_); c = M.mix(c, M.c_(0.235, 0.165, 0.125), 0.7 * k_); c = c * (1 - 0.55 * g)[:, None]; h = h + 0.35 * k_
    return M.raw(c, 0.9, 0.05, h, 0, bare=1)


def race(s): o = M.MATS['steel'](s); o['color'] = M.STEEL * (0.62 + 0.1 * s.mid)[:, None]; return o          # machined ring under the turret
def char(s): return M.raw(M.c_(0.042, 0.040, 0.038) * (1 + 0.5 * smoothstep(0.1, 0.4, s.hi))[:, None], 0.95, 0, 0.14 * s.f(0.5, 3, 621) + 0.05 * s.hi, 0, ash=1)


STREET = M.c_(0.265, 0.246, 0.222)                             # dust between the stones


def ash(s):
    """grey powder over black crumbs, thinning out to a sooty stain at the heap's edge; here and there red with rust"""
    f, g = s.f(0.22, 4, 622), s.f(1.1, 3, 623); q = np.linalg.norm(_frac(s) - 0.5, axis=1) / 0.36; col = M.mix(M.c_(0.175, 0.165, 0.155) * (1 + 0.2 * g)[:, None], M.c_(0.325, 0.312, 0.295) * (1 + 0.12 * g)[:, None], smoothstep(-0.30, 0.40, f + 0.3 * g + 0.25 * (1 - q)))
    col = M.mix(col, STREET * (1 + 0.16 * g + 0.10 * s.fine)[:, None], smoothstep(0.58, 0.72, q + 0.75 * f + 0.22 * g)); col = M.mix(col, STREET * (1 + 0.10 * g)[:, None], smoothstep(0.80, 0.92, q))          # the outer third is street already, in blotches
    return M.raw(M.mix(col, M.c_(0.30, 0.20, 0.14), 0.3 * smoothstep(0.2, 0.4, s.f(0.5, 2, 624))), 0.97, 0, 0.14 * g + 0.08 * s.hi, 0, ash=1)


def weather(o, s, lo_z=0.0):
    """dust film on what lies flat, grime in corners, oil, then mud: thrown up from below on the hull, in rings on the wheels (part parameter spin)"""
    if s.side != 'w': return _weather(o, s, lo_z)
    ao = np.clip(s.ao, 0, 1); col, rough, metal, h = o['color'], o['rough'], o['metal'], o['height']; z = np.maximum(s.z - lo_z, 0); spin, oil, top = s.p('spin'), s.p('oil'), s.p('mud')
    if 'burnt' in o: return dict(color=np.clip(col * (0.55 + 0.45 * ao)[:, None], 0.008, 0.90), rough=np.clip(rough, 0.08, 1), metal=np.clip(metal, 0, 1), height=h)          # the fire took dust, oil and mud with it
    k = s.p('dust', 1.0) * (0.35 if 'keep' in o else 1.0) * getattr(s, 'clean', 1.0); cv = s.cv
    q = np.clip(oil * (smoothstep(2.0, 0.2, cv + 0.9 * s.mid) * 0.7 + smoothstep(0.16, 0.36, s.f(0.10, 3, 500) + 0.2 * s.hi) * 0.75), 0, 0.88); col = M.mix(col, col * 0.32 + M.c_(0.008, 0.006, 0.004), q); rough += (0.32 - rough) * q
    low = smoothstep(70, 14, z + 12 * s.lo + 7 * s.mid); speck = smoothstep(0.0, 0.5, s.f(0.9, 2, 522) + 0.3 * s.fine)
    d = s.up * (0.16 + 0.26 * smoothstep(-0.1, 0.5, s.lo + 0.5 * s.mid) + 0.10 * speck) + smoothstep(2.2, 0.2, cv + 0.6 * s.mid) * 0.26 * (0.3 + 0.7 * s.up) + low * (1 - 0.45 * spin) * (0.14 + 0.30 * smoothstep(-0.1, 0.5, s.mid + 0.5 * s.hi))
    d = np.clip(k * d * (1 - 0.8 * q), 0, 0.72); col = M.mix(col, DUST * (0.94 + 0.10 * s.mid + 0.08 * s.hi + 0.06 * s.fine)[:, None], d); rough += (0.92 - rough) * smoothstep(0.10, 0.60, d); metal *= 1 - d
    col = col * (1 - 0.30 * smoothstep(0.65, 0.2, ao))[:, None]; t = np.maximum(top, 1e-3); sp = s.f(0.75, 3, 501)
    m = smoothstep(0.92, 0.50, z / t + 0.55 * s.f(0.06, 3, 502) + 0.45 * s.mid + 0.24 * s.hi + 0.08 * s.fine) + smoothstep(0.35, 0.40, sp) * smoothstep(1.9, 0.6, z / t + 0.3 * s.lo) * 0.8; m *= top > 0
    r = smoothstep(0.02, 0.42, 0.9 * s.f(0.13, 3, 503) + 0.35 * s.hi + 0.55 * smoothstep(1.6, 0.2, s.cv) - 0.25 * smoothstep(0.9, 0.2, s.ed)); m = np.where(spin > 0, r * 0.75 * spin, m)
    m = np.clip(m, 0, 1) * (0.72 + 0.28 * smoothstep(-0.4, 0.3, s.hi)); wet = np.where(spin > 0, 0.15, smoothstep(0.55, 0.0, z / t + 0.5 * s.mid) * 0.75)
    if getattr(s, 'clean', 1.0) < 0.5: m = m * (0.25 + 0.75 * s.clean)          # a paint for show: washed before it goes out
    col = M.mix(col, M.mix(EARTH * (1 + 0.16 * s.hi + 0.12 * s.mid + 0.08 * s.fine)[:, None], EARTH_WET, wet), m); rough = rough * (1 - m) + m * (0.94 - 0.35 * wet); metal *= 1 - m; h = h * (1 - 0.6 * m) + m * (0.09 + 0.10 * s.mid + 0.05 * s.hi)
    return dict(color=np.clip(col * (0.72 + 0.28 * ao)[:, None], 0.008, 0.90), rough=np.clip(rough, 0.08, 1), metal=np.clip(metal, 0, 1), height=h)


def winter(o, s):
    """lime wash brushed on by the crew: over bolts and strips, in strokes; it wears where men climb and work, thins where branches and rain reach, turns grey low
    down. The noise is one field in space, so a bent plate does not change its pattern at the bend"""
    if s.side != 'w': return _winter(o, s)
    if not (o['paint'] > 0).any(): return o
    big, mid = s.f(0.055, 3, 640), s.f(0.11, 3, 641); br = M.fbm(s.x * 0.10 + s.z * 0.05, s.y * 0.10 + s.z * 0.05, s.z * 0.55 - s.x * 0.06, 3, seed=642)          # broad strokes, a little aslant
    use = 0.50 * s.p('scuff') + 0.32 * smoothstep(43, 31, s.z + 4 * mid) * (np.abs(s.y) > 60) + 0.40 * smoothstep(3.0, 0.0, np.abs(np.abs(s.y) - 69.5)) * (s.up > 0.7) * (s.z < 53) + 0.55 * smoothstep(262, 275, s.x)
    cov = 0.62 + 0.62 * big + 0.42 * mid + 0.34 * br + 0.10 * s.hi - use - 0.16 * smoothstep(0.75, 0.15, s.ed + 0.3 * s.hi + 0.25 * mid) - 0.12 * smoothstep(0.2, 0.45, s.run) * (1 - s.up)
    cov = np.where(s.p('spin') > 0, cov - 0.62, cov); cov = smoothstep(0.30, 0.44, cov + 0.05 * s.fine) * (0.80 + 0.14 * smoothstep(-0.3, 0.3, br + 0.3 * s.hi)) * o['paint'] * (1 - under_plate(s))
    for st in STENCILS['b'] + WASHED:          # the crew washed round the number: an olive field with a brushed, ragged edge; a few strokes ran into it
        o_, u, v = (np.asarray(st[q], np.float32) for q in 'ouv'); d = s.P - o_; lu, lv = np.linalg.norm(u), np.linalg.norm(v); n = np.cross(u, v) / (lu * lv); a, b = d @ u / lu, d @ v / lv; I = (np.abs(d @ n) < 2.5) & (s.N @ n > 0.5)
        e = np.maximum(np.abs(a - lu / 2) - lu / 2, np.abs(b - lv / 2) - lv / 2); fld = smoothstep(1.5, 0.9, e + 1.5 * br + 0.5 * mid) * I; run_ = 0.75 * smoothstep(0.30, 0.42, M.fbm(s.x * 0.16, s.y * 0.16, s.z * 0.9, 3, seed=643) + 0.12 * s.hi); cov = cov * (1 - fld * (1 - run_))
    low = smoothstep(75, 28, s.z + 10 * big); w = M.mix(np.tile(M.c_(0.745, 0.745, 0.715), (s.n, 1)), M.c_(0.560, 0.545, 0.500), np.clip(0.15 + 0.60 * low + 0.35 * mid, 0, 0.9)) * (1 + 0.05 * br + 0.03 * s.fine)[:, None]
    o['color'] = M.mix(o['color'], w, cov); o['rough'] += (0.88 - o['rough']) * cov; o['metal'] *= 1 - cov; o['height'] += 0.02 * cov * (1 + br); return o


# ---------------------------------------------------------------- damage: one list for the holes in the metal and for what the paint shows round them
def _hits():
    """(point, normal, bore, where the shot came from in degrees on the plate or None, way of a glancing shot or None)"""
    H = [(HIT['side'], SLOPE, 2.5, 165, None), (HIT['glacis'], GLACIS[1] @ [0, 0, 1.0], 2.9, None, RAKE['glacis']), (HIT['deck'], DECK[1] @ [0, 0, 1.0], 3.0, 200, None)]
    for i in range(3): p, n, r = thit(i); H.append((p + K.RING, n, r, (140, None, 190)[i], RAKE['turret'] if i == 1 else None))
    # shots that did not go through (bore below zero): gouges, no hole in the mesh
    H += [(p, n, r, a, None) for p, n, r, a in (((24.0, -72.6, 40.0), (0, -1, 0), -2.2, 20), ((-52.0, 72.6, 37.5), (0, 1, 0), -1.9, 160), ((95.0, 72.6, 41.0), (0, 1, 0), -1.7, 170), ((133.0, -14.0, 45.8), GLACIS[1] @ [0, 0, 1.0], -2.6, 90), ((74.0, -17.5, 74.6), (0.458, -0.889, 0), -1.7, 30))]
    return [(np.asarray(p, float), np.asarray(n, float) / np.linalg.norm(n), r, a, d) for p, n, r, a, d in H]


HITS = _hits()


def _spatter():
    """bursts of small-arms fire: (points, radii). A burst: middle, normal, spread across and up, rounds"""
    g = np.random.RandomState(9); P = []
    for c, n, a, b, m in (((86, 72.7, 42), (0, 1, 0), 15, 5, 16), ((-20, -72.7, 41), (0, -1, 0), 20, 5, 18), ((40, 54, 84), (0.7, 0.7, 0.2), 11, 5, 14), ((-30, -56, 80), (0, -1, 0), 14, 5, 14), ((135, 5, 45), (0.44, 0, 0.9), 22, 5, 12), ((62, 0, 77), (1, 0, 0), 14, 4, 8)):
        n = np.asarray(n, float) / np.linalg.norm(n); u = np.cross([0, 0, 1.0], n); u /= np.linalg.norm(u); q = g.normal(0, 0.5, (m, 2)) * (a, b); P.append(np.asarray(c, float) + u * q[:, :1] + np.cross(n, u) * q[:, 1:])
    P = np.vstack(P); return P, g.uniform(0.32, 0.62, len(P))


SPAT = _spatter()
# where the engine fire of the damaged tank burnt: centre, half length along x, half width, strength, share of the paint that went. The burst louvre on the right, the
# deck from there to the hole in its cover, and the plate over the tail
VENTS = [(np.array([-112, -64.0, 56.5]), 25.0, 6.5, 1.0, 0.8), (np.array([-106, -38, 60.1]), 18.0, 17.0, 1.0, 1.0), (np.array([-84, -47, 60.3]), 12.0, 7.0, 0.85, 0.3), (np.array([-134, -36, 59.8]), 8.0, 9.0, 0.8, 0.2)]


def damaged_w(o, s, hits):
    """a gun hit: black core, spall that is bright only where the shot struck, paint burst off in a ragged ring with scorched primer, soot thrown all round and drawn up
    and back. Bullets leave bright pocks in steel and dark holes in the rubber skirts; the engine fire has burnt the right rear of the deck. Texels that several
    small pieces share (bolts, cups, handles) take no part in it: a mark of one place would show on all of them"""
    if s.p('wk').max() > 0: return o          # the wreck has a fire of its own (burnt_w)
    P, N = s.P, s.N; soot = np.zeros(s.n, np.float32); bare = float('keep' not in o); soft = 'soft' in o; apart = ~(s.c.many & (s.wh().prod(1) < 160))
    for i, (p, n, r0, lit, way) in enumerate(hits):
        r = abs(r0); d = P - p.astype(np.float32); q = np.linalg.norm(d, axis=1); I = np.flatnonzero((q < 15 * r) & (N @ n.astype(np.float32) > 0.35) & apart)
        if not len(I): continue
        # frame on the plate: a across, b up the plate (to the rear on a flat one)
        d = d[I]; h = d @ n; e = np.cross([0, 0, 1.0], n) if abs(n[2]) < 0.9 else np.array([0, 1.0, 0]); e /= np.linalg.norm(e); u = np.cross(n, e); u = u * (np.sign(u[2]) if abs(n[2]) < 0.9 else -np.sign(u[0])); a, b = d @ e, d @ u
        th = np.arctan2(b, a); F = lambda k, sd, o_=3: M.fbm(np.cos(th) * k, np.sin(th) * k, np.full(len(I), i * 3.7), o_, seed=sd); near = np.abs(h) < 1.2 * r + 1.5
        if way is None: t = np.hypot(a, b) / r; front = smoothstep(0.35, 0.80, np.cos(th - np.radians(lit)))
        else: w = np.asarray(way, float); w = w - n * (n @ w); w /= np.linalg.norm(w); x, y = d @ w / r, d @ np.cross(n, w) / r; t = np.hypot(np.maximum(np.abs(x - 0.35) - 2.4, 0), y / 0.8) + 0.25; front = smoothstep(0.5, 3.0, x)
        j1, j2 = F(2.2, 650), F(5.0, 651); lip = 1.45 + 0.60 * j1 + 0.45 * j2 + 0.15 * s.hi[I]; pr = lip + 0.55 + 0.6 * np.maximum(j2, 0); ray = smoothstep(0.30, 0.42, F(9.0, 652, 2)) * smoothstep(4.2 + 2.5 * j1, 1.5, t) * front
        burst = smoothstep(pr + 0.06, pr - 0.10, t) * near; steel = np.maximum(smoothstep(lip + 0.05, lip - 0.12, t), ray * 0.75) * near; core = smoothstep(0.95, 0.60, t + 0.25 * j2) * near * (r0 < 0)
        br = np.clip(front * (0.75 + 0.5 * s.hi[I]), 0, 1) * (not soft); dark_ = M.c_(0.105, 0.100, 0.094) if soft else M.c_(0.170, 0.150, 0.138)
        c = M.mix(o['color'][I], (M.c_(0.120, 0.112, 0.102) if soft else M.c_(0.150, 0.105, 0.080)) * (1 + 0.3 * s.hi[I])[:, None], burst * 0.9 * bare); c = M.mix(c, M.mix(dark_ * (1 + 0.35 * s.hi[I])[:, None], M.STEEL * (0.84 + 0.22 * s.hi[I] + 0.12 * s.fine[I])[:, None], br), steel * bare); o['color'][I] = M.mix(c, M.c_(0.040, 0.034, 0.031), core * 0.94)
        o['metal'][I] = np.maximum(o['metal'][I] * (1 - burst), steel * (0.9 * br + 0.2 * (not soft))) * (1 - core); o['rough'][I] += (0.70 - 0.32 * br - o['rough'][I]) * steel; o['paint'][I] *= 1 - np.maximum(burst, steel)
        if r0 < 0: o['height'][I] += near * (-0.42 * r * np.exp(-(t / 0.75) ** 2) + 0.16 * r * np.exp(-((t - 1.25 - 0.3 * j2) / 0.30) ** 2) + 0.05 * s.hi[I] * steel)
        lean = -0.30 * np.sign(e[0]) if abs(e[0]) > 0.3 else 0.0; sw = r * 1.9 + 0.20 * np.maximum(b, 0)          # soot is thrown out all round, then drawn upward and to the rear
        so = np.maximum(np.exp(-(a - lean * b) ** 2 / (2 * sw ** 2)) * smoothstep(-2.2 * r, 0.3 * r, b) * smoothstep(13 * r, 2.5 * r, b + 2.5 * r * s.mid[I]), smoothstep(7.6, 1.8, t + 2.0 * j1 + 1.4 * j2 + 1.2 * s.mid[I]))
        soot[I] = np.maximum(soot[I], np.clip(so * (0.95 + 0.45 * s.mid[I] + 0.25 * j2), 0, 1) * (1 - 0.8 * steel * br) * ((0.92 if way is None else 0.55) if r0 > 0 else 0.6))
    gone = np.zeros(s.n, np.float32)
    for c, lx, ly, k_, g_ in VENTS:
        d = P - c.astype(np.float32); dz = np.maximum(d[:, 2], 0); sp = 1 + 0.045 * dz; q = np.hypot(np.maximum(np.abs(d[:, 0] + 0.25 * dz) - lx * sp, 0), np.maximum(np.abs(d[:, 1]) - ly * sp, 0)) / (5 + 0.16 * dz)
        on = smoothstep(-7, 1, d[:, 2]) * np.exp(-dz / 34) * (N[:, 2] > -0.6) * apart; soot = np.maximum(soot, k_ * smoothstep(1.7, 0.15, q + 0.7 * s.mid + 0.35 * s.lo) * on); gone = np.maximum(gone, g_ * smoothstep(0.55, 0.0, q + 0.5 * s.mid + 0.3 * s.hi) * on * (dz < 4))
    if bare and gone.any():          # in the middle of the fire the paint is gone: scale and first rust under grey ash
        c = M.mix(M.c_(0.150, 0.108, 0.082) * (1 + 0.4 * s.hi)[:, None], M.c_(0.260, 0.245, 0.228) * (1 + 0.3 * s.hi)[:, None], smoothstep(0.02, 0.30, s.f(0.16, 4, 656) + 0.3 * s.hi) * s.up); g = gone * smoothstep(-0.22, 0.10, s.f(0.10, 3, 657) + 0.2 * s.hi)
        o['color'] = M.mix(o['color'], c, g); o['rough'] += (0.92 - o['rough']) * g; o['metal'] *= 1 - g; o['paint'] *= 1 - g; o['height'] += 0.04 * s.hi * g; soot *= 1 - 0.4 * g
    q, i = M.cKDTree(SPAT[0]).query(P, distance_upper_bound=2.2, workers=2); J = np.flatnonzero(np.isfinite(q) & apart)
    if len(J):
        t = q[J] / SPAT[1][i[J]] + 0.35 * s.fine[J] + 0.25 * s.hi[J]; a, b, c = smoothstep(2.1, 1.75, t), smoothstep(1.35, 1.1, t), smoothstep(0.62, 0.40, t)
        w = M.mix(o['color'][J], M.c_(0.19, 0.145, 0.115), a * 0.8 * bare); w = M.mix(w, M.c_(0.115, 0.110, 0.104) if soft else M.STEEL * 0.80, b * bare); o['color'][J] = M.mix(w, M.c_(0.05, 0.045, 0.04), c)
        o['metal'][J] = np.maximum(o['metal'][J], 0.9 * b * (not soft)) * (1 - c); o['rough'][J] += ((0.85 if soft else 0.38) - o['rough'][J]) * b; o['height'][J] -= 0.16 * np.exp(-(t / 0.9) ** 2); o['paint'][J] *= 1 - a
    soot = np.clip(np.maximum(soot, 0.16 * smoothstep(0.0, 0.5, s.lo + 0.4 * s.mid)), 0, 0.94)
    if bare: o['color'] = M.mix(o['color'], M.SOOT * 1.25, soot); o['rough'] += (0.92 - o['rough']) * soot; o['metal'] *= 1 - 0.85 * soot
    return o


# ---------------------------------------------------------------- the wreck's fire
FIRE = [(in_hull((-98, 0, 60)), 1.15, 62.0), (in_turret((*HATCH, ROOF)), 0.75, 30.0), (in_turret((-14, -18, ROOF)), 0.6, 26.0), (in_hull((K.RING[0], 0, 62)), 0.85, 44.0), (in_hull((84.5, -26, 62)), 0.72, 36.0), (in_hull((62, 6, 56)), 0.62, 66.0)]          # where it burnt: point, heat, reach
MOUTH = [(in_hull((-112, 62.7, 54.9)), 24.0, 1.0), (in_hull((-112, -62.7, 54.9)), 24.0, 1.0), (in_hull((-90, 0, 60.5)), 40.0, 1.0), (in_turret((*HATCH, ROOF + 2)), 14.0, 1.0), (in_turret((-14, -18, ROOF + 2)), 10.0, 0.9), (in_hull((K.RING[0] + 8, 0, 62)), 40.0, 0.9), (in_hull((84.5, -26, 62.5)), 11.0, 1.0),
    (in_gun((28, 14.6, 1.5)), 3.0, 0.7), (in_turret((37, -20.5, 45)), 9.0, 0.7)]          # openings flames came out of: centre, radius, strength


_frame = lambda f: (np.asarray(f((0, 0, 0)), np.float32), np.stack([f(e) - f((0, 0, 0)) for e in np.eye(3)], 1).astype(np.float32))
IN_HULL, IN_TURRET, IN_GUN = _frame(in_hull), _frame(in_turret), _frame(in_gun)          # (origin, axes) of the parts as they lie: (P - origin) @ axes = place on the part


def licked(s):
    """heat of what burnt away from the big fires: the thrown gun lay in burning fuel up to the muzzle, the front fenders over the idlers' burning tyres, the ammunition
    flamed out along the turret's left side, the loader's lid fell with one half in the fire. And nothing of the tank stayed cool enough to keep whole paint"""
    h, t, g = [(s.P - o_) @ a for o_, a in (IN_HULL, IN_TURRET, IN_GUN)]; q = np.full(s.n, 0.27, np.float32)
    q = np.maximum(q, (0.62 - 0.30 * smoothstep(125, 205, g[:, 0] + 16 * s.mid)) * smoothstep(11, 8, np.hypot(g[:, 1], g[:, 2])) * (g[:, 0] > 5))
    q = np.maximum(q, 0.40 * smoothstep(90, 112, h[:, 0]))
    q = np.maximum(q, 0.52 * smoothstep(88, 106, h[:, 0]) * smoothstep(36, 46, np.abs(h[:, 1])) * (h[:, 2] > 30))
    q = np.maximum(q, 0.50 * smoothstep(14, 26, t[:, 1]) * smoothstep(-0.5, 0.5, t[:, 2]) * (t[:, 0] < 40))
    d = s.P - np.array([-52, 104, 0], np.float32); r = np.hypot(d[:, 0], d[:, 1]); return np.where((r < 18) & (s.P[:, 2] < 10), 0.40 + 0.46 * smoothstep(8, -9, d[:, 1] - 0.3 * d[:, 0] + 6 * s.mid) + 0.22 * smoothstep(12.0, 14.0, r + 1.2 * s.hi), q)


def burnt_w(o, s):
    """what each place went through. Hottest over the engine and at the ring: paint gone, steel scaled pale; further off brown fire rust; the bow only scorched.
    Soot stands above every opening and above the burning tyres; ash lies on what is flat; edges broken by the blast stay bright"""
    P, N = s.P, s.N; heat = np.zeros(s.n, np.float32); o['burnt'] = 1
    if 'ash' in o: o['paint'][:] = 0; return o
    for p, k, r in FIRE: heat = np.maximum(heat, k * np.exp(-((np.linalg.norm(P - p.astype(np.float32), axis=1) / r) ** 1.5) * 0.7))
    lane = np.exp(-(np.maximum(np.abs(np.abs(s.y) - 60) - 9, 0) / 9) ** 2) * smoothstep(125, 95, np.abs(s.x)) * smoothstep(52, 26, s.z + 5 * s.mid); heat = np.clip(np.maximum(np.maximum(heat, 0.72 * lane), licked(s)) + 0.16 * s.lo + 0.10 * s.mid, 0, 1.2)          # tyres and skirts burn along both sides
    n1, n2, n3 = s.f(0.07, 4, 660), s.f(0.30, 4, 661), s.f(1.3, 2, 662); rust = M.mix(M.c_(0.165, 0.110, 0.082), M.c_(0.272, 0.170, 0.112), np.clip(0.45 + 0.9 * n2 + 0.4 * n3, 0, 1)); scale = M.c_(0.345, 0.300, 0.265) * (1 + 0.16 * n2 + 0.10 * n3)[:, None]; dull = M.c_(0.205, 0.180, 0.165) * (1 + 0.2 * n2 + 0.08 * n3)[:, None]
    flat = np.clip(s.up, 0, 1); col = M.mix(dull, rust, smoothstep(-0.12, 0.10, n1 + 0.35 * n2 - 0.10 + 0.22 * flat)); col = M.mix(col, scale, smoothstep(0.60, 0.86, heat + 0.40 * n1 + 0.22 * n2))
    if 'bare' in o: col = M.mix(o['color'], col, 0.35)
    q = heat + 0.28 * n1 + 0.30 * n2 + 0.06 * n3; pt = np.clip(o['paint'], 0, 1); left = smoothstep(0.36, 0.24, q) * pt; fringe = smoothstep(0.62, 0.36, q) * (1 - left) * pt
    col = M.mix(col, M.c_(0.085, 0.074, 0.064), fringe * 0.8); col = M.mix(col, o['color'] * M.c_(0.54, 0.49, 0.43) * (1 + 0.35 * n2)[:, None], left)          # blistered brown-black fringe, then scorched olive
    soot = np.zeros(s.n, np.float32)
    for p, r, k in MOUTH:
        d = P - p.astype(np.float32); dz = d[:, 2]; up = np.maximum(dz, 0); a = np.hypot(d[:, 0] + 0.10 * up, d[:, 1]); soot = np.maximum(soot, k * smoothstep(1.55, 0.75, a / (r + 0.35 * up) + 0.45 * n1 + 0.25 * n2) * smoothstep(-0.25 * r - 2, 1.5, dz + 3 * n2) * np.exp(-up / 38))
    soot = np.maximum(soot, 0.95 * lane * smoothstep(-0.05, 0.3, n1 + 0.4 * M.fbm(s.x * 0.11, s.y * 0.1, s.z * 0.02, 3, seed=663) + 0.25 * smoothstep(20, 42, s.z)) * (np.abs(N[:, 2]) < 0.8)); soot = np.maximum(soot, smoothstep(0.42, 0.16, s.ao + 0.12 * n2) * 0.9)
    g = (P - IN_GUN[0]) @ IN_GUN[1]; soot = np.maximum(soot, 0.88 * smoothstep(-0.10, 0.20, n1 + 0.5 * n2 - 0.35 * N[:, 2] - 0.02) * smoothstep(11, 8, np.hypot(g[:, 1], g[:, 2])) * smoothstep(20, 60, g[:, 0]))          # the gun: black below and at the sides, scale on top
    burnoff = smoothstep(0.92, 1.12, heat + 0.3 * n1) * flat; soot = np.clip(soot * (1 - 0.75 * burnoff) * (1 - 0.12 * smoothstep(0.35, 0.05, s.ed + 0.2 * s.hi)), 0, 0.95); keep = 'keep' in o
    col = M.mix(col, M.SOOT * (0.75 + 0.35 * n2 + 0.2 * n3)[:, None], soot) if not keep else o['color']
    ashc = flat * smoothstep(0.55, 0.95, N[:, 2]) * smoothstep(0.02, 0.26, n1 + 0.55 * n2 + 0.55 * (heat - 0.55)) * (0.35 + 0.55 * smoothstep(-0.1, 0.3, n3)) * (not keep); col = M.mix(col, M.c_(0.345, 0.330, 0.310) * (1 + 0.20 * n3)[:, None], ashc * 0.70)
    e = smoothstep(0.32, 0.06, s.ed + 0.30 * s.hi + 0.35 * n2) * smoothstep(0.16, 0.34, s.f(0.10, 3, 664) + 0.15 * n2) * (not keep); col = M.mix(col, M.c_(0.33, 0.27, 0.225), e * 0.35)          # broken edges show only here and there, 6 to 15 u long
    run = smoothstep(0.16, 0.42, s.run + 0.1 * s.mid) * (1 - flat) * (1 - soot) * (1 - left) * (not keep); col = M.mix(col, M.c_(0.30, 0.165, 0.095), run * 0.45)          # first rain on bare steel
    if not keep:          # white paint burns pale: the number is still there, thin and eaten away in places, a shade lighter than the scale round it
        o_, u, v = GHOST; d = P - o_; a, b = d @ u / (u @ u), d @ v / (v @ v); m = np.cross(u, v); m /= np.linalg.norm(m); I = np.flatnonzero((np.abs(d @ m) < 2.5) & (N @ m > 0.5) & (a > 0) & (a < 1) & (b > 0) & (b < 1))
        if len(I):
            im = _ghost(); q = ndimage.map_coordinates(im, [(1 - b[I]) * im.shape[0] - 0.5, a[I] * im.shape[1] - 0.5], order=1, mode='constant'); q = q * (0.36 + 0.64 * smoothstep(-0.36, -0.08, n2[I] + 0.5 * n1[I] + 0.35 * (b[I] - 0.45) + 0.12 * n3[I])); col[I] = M.mix(col[I], M.c_(0.455, 0.418, 0.372) * (1 + 0.16 * n3[I] + 0.12 * n2[I])[:, None], 0.86 * q)
    o['color'] = col; o['rough'] = np.clip(0.90 + 0.05 * n2 - 0.12 * left, 0, 1); o['metal'] = np.clip(0.18 * e, 0, 1); o['height'] = o['height'] * 0.7 + 0.05 * n2 + 0.05 * n3 * (1 - left) + 0.05 * left + 0.05 * ashc; o['paint'] = left; return o


M.HOOKS[('damaged', 'w')], M.HOOKS[('burnt', 'w')] = damaged_w, burnt_w


def _west(name, fn):
    old = _kit[name]; return lambda s, *a, **kw: (fn if s.side == 'w' else old)(s, *a, **kw)


for _n, _f in dict(paint=paint, rubber=rubber, skirt=skirt, sleeve=sleeve, weld=lambda s: paint(s, ripple=True)).items(): M.MATS[_n] = _west(_n, _f)
M.weather, M.winter = weather, winter
M.MATS.update(bar=bar, brass=brass, grip=polymer, pad=pad_, cushion=cushion, cabin=cabin, net=net, plate=treadplate, pennant=pennant, helmet=helmet, round=projectile, cap=cap, slats=slats, slats2=slats2, wheelface=wheelface, wheelback=wheelback, stow=stow, torn=torn, gouged=gouged, bay=bay, burn=burn, burnrim=rimless, race=race, char=char, ash=ash, primer=primer)

# ---------------------------------------------------------------- number, hulls, points
_u = np.append(PLATE[3][0] - PLATE[2][0], 0); _u /= np.linalg.norm(_u); _v = np.append(PLATE[2][1] - PLATE[2][0], PZ[1] - PZ[0]); _v /= np.linalg.norm(_v)
_c, _w, _hh, _m = on_plate(2, 0.5, 12.65)[0] + K.RING, 26.0, 11.6, np.array([1, -1, 1.0])
# invented number on panel 2 of the spaced armour, both sides; assembled frame. The left one reads from front to rear
STENCILS = {'a': [], 'b': [dict(text='214', o=tuple(_c - _u * _w / 2 - _v * _hh / 2), u=tuple(_u * _w), v=tuple(_v * _hh), t=2.5, bridge=False),
    dict(text='214', o=tuple((_c + _u * _w / 2 - _v * _hh / 2) * _m), u=tuple(-_u * _w * _m), v=tuple(_v * _hh * _m), t=2.5, bridge=False)]}
_c2, _u2, _v2 = np.array([-90.4, -15.2, 21.2]) + K.RING, np.array([0, -0.99978, -0.02094]), np.array([0, -0.02094, 0.99978])
WASHED = [dict(o=_c2 - _u2 * 10.6 - _v2 * 5.0, u=_u2 * 21.2, v=_v2 * 10.0)]          # the number on the sheet at the basket: no lime wash there either, seen from LOD2 on
_o3, _u3, _v3 = (np.array(STENCILS['b'][1][q]) for q in 'ouv'); _o3 = _o3 - K.RING; GHOST = tuple(np.asarray(q, np.float32) for q in (in_turret(_o3), in_turret(_o3 + _u3) - in_turret(_o3), in_turret(_o3 + _v3) - in_turret(_o3)))          # the right side's number as it lies on the wreck
_GH = []


def _ghost():
    if not _GH: _GH.append(np.asarray(M.number('214', np.zeros(3), np.array([26.0, 0, 0]), np.array([0, 11.6, 0]))['img'], np.float32))
    return _GH[0]


_box = lambda xs, ys, zs: [(x, y, z) for x in xs for y in ys for z in zs]
_all = lambda f, h: [tuple(f(p)) for p in h]
_SHELL = [(x, s * y, z) for s in S for n in PLATE for (x, y), z in zip(n, PZ)] + [(x, y, ROOF) for x, y in CAP[:12]]; _MANTLET = [(x, y, z) for x, a, b in ((1, 20, 15), (17, 20, 13.5), (36, 10.5, 7.5)) for y in (-a, a) for z in (-b, b)]
_HULL = [_box((-146, 146), (-44, 44), (20, 50)), [(x, s * y, z) for s in S for x, y, z in ((124, 68, 49), (-146, 68, 49), (100, 57, 62), (-142, 57, 60))]]
_SIGHT, _BASKET = _box((8, 38), (-31, -10), (33, 50)), _box((-90, -62), (-36, 36), (8, 28))
_FOOT = [tuple(p) for p in CAST[0][::6]]          # lower edge of the casting: the wreck shows it


def _under():
    """what stands between the wreck's tilted turret and the deck (looserace): no bullet goes through under it"""
    a = np.radians(np.arange(22.5, 360, 45)); top = np.column_stack([41.5 * np.cos(a), 41.5 * np.sin(a), 0 * a + 0.4]) @ TPOSE[1].T + TPOSE[0]; low = top.copy(); low[:, 2] = 60.0; return [tuple(in_hull(p)) for p in np.vstack([top, low])]


_FALLEN = [tuple(FALLEN[1] @ np.array([1.04 * WRW * np.cos(b), y, 1.04 * WRW * np.sin(b)]) + FALLEN[0]) for y in (-7.4, 7.4) for b in np.radians(np.arange(22.5, 360, 45))]          # the wheel beside the tank
_LIDS = [_all(in_hull, [(x, y, z) for x in xs for y, z in yz]) for xs, yz in (((-84.5, -45.8), ((55, 57), (57, 57), (66.2, 70), (65.8, 72.2), (62.2, 71.5))), ((11.8, 50.2), ((-55, 59), (-57.6, 59), (-61.6, 73.5), (-58.4, 73.5))))]          # the bins' lids, torn up at eye height
HULLS = dict(hull=_HULL, track_l=[_box((-136, 136), (46, 72), (1, 48))], track_r=[_box((-136, 136), (-46, -72), (1, 48))], turret=[_SHELL, _SIGHT, _BASKET], barrel=[_box((0, 232), (-5, 5), (-5, 5)), _MANTLET], roof_mg=[_box((-12, 37), (-2, 2), (0, 7))],
    wreck=[_all(in_hull, h) for h in _HULL] + [_box((-128, 128), (s * 46, s * 71), (0, 38)) for s in S] + [_all(in_turret, h) for h in (_SHELL + _FOOT, _SIGHT, _box((-88, -62), (-34, 34), (8, 20)))] + [_all(in_gun, _box((30, 232), (-5, 5), (-5, 5))), _all(in_gun, _MANTLET), _under(), _FALLEN] + _LIDS)
POINTS = dict(mg_seat=(HATCH[0] + 5, HATCH[1], 60.0), driver_hatch=(84.5, -26, 62), exhaust=[(-112, 66, 58), (-112, -66, 58)], lamps=[(130, 52, 55), (130, -52, 55)],
    coax=(5 + 48 + COAX[0], COAX[1], 80 + COAX[2]), engine=(-110, 0, 62), exits=[(20, 92, 0), (20, -92, 0), (-170, 0, 0)])
# what the script must hold to: the roof gun's pivot stands 20 u before the man in the hatch, so further round than this the gun goes through him (yaw from the turret's front)
WRECK_JUMP = True                                             # and at the wreck's switches, and for parts that hang in the air or vanish from the outline
CLOSED = True                                                  # check.py: no open backs at any level, damaged and burnt out too
LOOK_DOWN = True                                              # check.py looks at the LOD switches from above as well (deck grilles)
LIMITS = dict(mg_yaw=[-110, 110], mg_pitch=[-12, 60], gun_pitch=[-8, 18])
