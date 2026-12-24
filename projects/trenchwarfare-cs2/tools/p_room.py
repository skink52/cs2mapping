"""The briefing room's own furniture (24 Dec 2026): arms racks with real rifles, cleaning kit, benches, tables, packs, straw beds, cases, partitions. Built by tools/build_room.py. AI-generated (Claude) for skink52.
Everything here replaces plain boxes that tools/room_plan.py drew as meshes. Shapes and materials come from tw_kit.py / tw_gunkit.py; the rifles are the game's own Lee-Enfield and Gewehr 98 (out/addon/models/weapons/ww1)
without telescope, so what stands in the rack is what the men carry. Units are game units (1 u = 2.54 cm), origin on the floor."""
import math, os
import numpy as np
import dmx9, geo, tw_kit as T, tw_gunkit as G, tw_gunmat as M
from noise import fbm
HERE = os.path.dirname(os.path.abspath(__file__)); WW1 = os.path.join(os.path.dirname(HERE), 'out', 'addon', 'models', 'weapons', 'ww1')
surf, disc, loft, strap, lump, bend, superell, nails, cube = T.surf, T.disc, T.loft, T.strap, T.lump, T.bend, T.superell, T.nails, T.cube
rz, rx, ry = (lambda a: geo.rot('z', a)), (lambda a: geo.rot('x', a)), (lambda a: geo.rot('y', a))
ATLAS = {}; MEMBERS = {}; GUN = {'gb': 'lee_enfield', 'de': 'gewehr98'}; _G = {}


# ---------------------------------------------------------------- the rifles
def scope(g, lo, hi):
    """is this loose part of the weapon mesh telescope or mount?"""
    if g == 'gb': return (hi[2] > 5.2 and hi[0] < 14.12 and (lo[1] + hi[1]) / 2 > .55 and lo[2] > 4.2) or (lo[1] > .66 and lo[0] > 4.85 and hi[0] < 9.15 and lo[2] > 3.85)
    return hi[0] < 13.0 and (lo[2] > 10.1 or (lo[2] > 9.24 and lo[0] > 5.4 and hi[0] < 11.8 and hi[2] > 9.6))


def gun(g, lod):
    """(points, normals, uv (v down), corner indices) of the plain rifle: barrel +x, sights +z. lod 0: the weapon's own first step (about 6,000 triangles, not to be told from the full one at arm's length)"""
    if (g, lod) in _G: return _G[g, lod]
    n = GUN[g]; d = dmx9.DMX.load(os.path.join(WW1, n, '%s_body_lod%d.dmx' % (n, min(3, lod + 1)))); V = next(e for e in d.elements if e.type == 'DmeVertexData'); a = lambda k: np.array(V.get(k + '$0'), float)[np.array(V.get(k + '$0Indices'))]
    P, N, UV = a('position'), a('normal'), a('texcoord'); J = np.array(V.get('blendindices$0')).reshape(len(P), -1)[:, 0]; F = []
    for e in d.elements:
        if e.type == 'DmeFaceSet' and 'glass' not in e.name:
            c = []
            for i in e.get('faces'):
                if i < 0: F += [(c[0], c[j], c[j + 1]) for j in range(1, len(c) - 1)]; c = []
                else: c.append(i)
    F = np.array(F); from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    _, w = np.unique(P.round(3), axis=0, return_inverse=True); w = w.ravel()[F]; m = w.max() + 1; _, c = connected_components(coo_matrix((np.ones(2 * len(w)), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), (m, m)), False); c = c[w[:, 0]]; keep = np.ones(len(F), bool)
    for i in np.unique(c):
        q = P[F[c == i].ravel()]; keep[c == i] = not scope(g, q.min(0), q.max(0))
    F = F[keep]; u, r = np.unique(F.ravel(), return_inverse=True); _G[g, lod] = P[u], N[u], UV[u], r.reshape(-1, 3); return _G[g, lod]


def cut(g, x):
    """(y0, y1, z0, z1) of the rifle's section at barrel place x"""
    P, _, _, F = gun(g, 0); a, b = np.concatenate([P[F[:, i]] for i in (0, 1, 2)]), np.concatenate([P[F[:, i]] for i in (1, 2, 0)]); k = (a[:, 0] - x) * (b[:, 0] - x) < 0; a, b = a[k], b[k]; q = a + (b - a) * ((x - a[:, 0]) / (b[:, 0] - a[:, 0]))[:, None]
    return q[:, 1].min(), q[:, 1].max(), q[:, 2].min(), q[:, 2].max()


SLING = {'gb': [(22.6, .25, 2.7), (22.0, .5, 1.6), (17.5, .75, .9), (12, .8, .2), (6, .85, -1.5), (1.5, .7, -3.2), (-2.4, .45, -4.6), (-5.2, .2, -4.3), (-6.6, 0, -2.6)], 'de': [(24.3, .2, 7.3), (23.6, .5, 6.3), (18.5, .8, 6.1), (12, .85, 5.2), (6, .9, 3.7), (2, .75, 2.4), (-1, .4, 1.7), (-3.2, .1, 3.6)]}
def sling(k, g, slack=1.0, seed=0):
    """the sling of a rifle standing on its butt: it hangs from the band swivel and gathers above the butt"""
    p = np.array(SLING[g], float); s = np.linspace(0, 1, len(p)); b = np.sin(np.pi * s) ** 1.2; p[:, 2] -= b * (slack - 1) * 2.4; p[:, 1] += b * .5 * math.sin(seed * 2.1); m = 'webk' if g == 'gb' else 'leather'
    with k.use(seed=seed, smear=.2, wear=1.2):
        strap(k, p, 1.2 if g == 'gb' else 1.35, .12, m, up=(.12, .06, 1), steps=5, upto=3)
        for t in ((.13, .83) if g == 'gb' else (.12, .45, .80)):      # brass tips / leather keepers and the claw buckle
            i = t * (len(p) - 1); a = int(i); q = p[a] + (p[a + 1] - p[a]) * (i - a); d = p[a + 1] - p[a]
            with k.at(q, geo.look_frame(d)): k.box(-.38, -.72, -.15, .38, .72, .15, 'brass' if g == 'gb' else 'leather' if t != .45 else 'steel', bev=.03, axis='x', upto=1)


def cover(k):
    """canvas breech cover laced round bolt and magazine lips: what a careful man had on his rifle in the Salient"""
    def f(u, v):
        a = 2 * np.pi * u; x = 1.0 + 9.6 * v; e = np.clip(np.minimum(v, 1 - v) * 9, 0, 1) ** .5; w = 1.16 + .10 * e + .06 * np.sin(5 * a + 3 * v * 6); b = np.exp(-((x - 2.9) / 1.3) ** 2) * np.clip(-np.cos(a) * 1.4 - .1, 0, 1); y = np.cos(a) * (w + b * 1.45); z = 3.35 + np.sin(a) * (2.05 + .1 * e + .05 * np.sin(9 * v * 6)) - .35 * b
        return np.stack([x, y, z], 1)
    with k.use(mud=0, smear=.45, seed=4): surf(k, f, 20, 12, 'khcloth', closed=True, upto=3, lo=(8, 3))
    for x in (2.0, 5.2, 8.6): k.pipe([(x, *(np.array([math.cos(a) * 1.36, 3.35 + math.sin(a) * 2.2]))) for a in np.linspace(.5, 2 * math.pi + .5, 13)], .09, 'cord', n=5, steps=1, caps=False, upto=1)


# ---------------------------------------------------------------- small things
def oilcan(k, mat='green'):
    """bench oiler: a flat round can with a long thin spout, 5 high"""
    with k.use(wear=1.4, rust=.4, smear=.4): k.turn([(0, 0), (0, 1.55), (.1, 1.66), (.25, 1.62), (1.35, 1.6), (1.45, 1.5), (2.05, .8), (2.4, .42), (2.6, .42), (2.65, .34), (5.4, .1), (5.4, 0)], mat, 20, axis='z'); k.pipe([(1.58, 0, .4), (2.5, 0, .5), (2.55, 0, 1.5), (1.0, 0, 1.85)], .09, mat, n=5, steps=3, upto=1)
def rag(k, seed, r=2.6, mat='linen'):
    """an oily piece of flannelette, dropped"""
    g = np.random.RandomState(seed); o = g.uniform(0, 9, 2)
    def f(t, s): R = r * s * (1 + .22 * np.sin(4 * t + o[0]) + .12 * np.sin(7 * t + o[1])); x, y = R * np.cos(t), R * np.sin(t) * .8; z = .16 + (.85 * (1 - s) ** .7 + .35) * (.55 + .45 * fbm(x * .5 + o[0], y * .5 + o[1], 0 * x, 3, seed=seed)) * (1 - s ** 3) * 1.5; return np.stack([x, y, np.maximum(z, .12)], 1)
    with k.use(smear=.7, seed=seed): disc(k, f, 26, 7, mat, sa=75)
def clip5(k, g, n=5):
    """five rounds on their charger, lying"""
    cal = (2.2, .23, .165, 1.75, 1.9, .15, 3.0) if g == 'gb' else (2.24, .235, .165, 1.8, 1.95, .155, 3.17)
    with k.inst('clip'):
        for i in range(n):
            with k.at((0, (i - 2) * .47, .25 + (.05 if i % 2 else 0))): k.round_(cal, ('brass', 'copper'), 1, True, n=8)
        k.box(-.06, -1.2, .02, .28, 1.2, .1, 'steel', bev=.02, axis='y', upto=1); k.box(-.1, -1.2, .02, -.02, 1.2, .5, 'steel', bev=.02, axis='y', upto=1)
def pullthrough(k):
    """cord pull-through with its brass weight, coiled"""
    a = np.linspace(0, 5.4 * math.pi, 44); p = [((1.5 + .05 * t) * math.cos(t), (1.2 + .04 * t) * math.sin(t), .12 + .05 * (t % 1.3)) for t in a]; k.pipe(p, .07, 'cord', n=5, steps=1, upto=1); q = np.array(p[-1]); k.rod(q, q + [1.7, .5, 0], .13, 'brass', n=7, bev=.04, upto=1)


def oilkit(g):
    """what cleans a section's rifles: a shallow tray with oiler, flannelette, pull-through, brush and chargers"""
    def b(k):
        w = 'pwood' if g == 'gb' else 'gwood'
        with k.use(gx=1, seed=3, mud=.6, hand=.5):
            k.box(-7, -4.5, 0, 7, 4.5, .45, w, bev=.06, axis='x')
            for s in (-1, 1): k.box(-7, s * 4.5, 0, 7, s * 4.02, 2.3, w, bev=.07, axis='x')
        with k.use(gx=0, gy=1, seed=5, hand=.5):
            for s in (-1, 1): k.box(s * 7, -4.02, 0, s * 6.5, 4.02, 2.3, w, bev=.07, axis='y')
            k.box(-1.0, -4.02, .45, -.65, 4.02, 1.9, w, bev=.05, axis='y')
        nails(k, [(x, s * 4.5, z) for s in (-1, 1) for x in (-6.75, 6.75) for z in (.6, 1.7)], (0, 1, 0), r=.13)
        with k.at((-4.3, 1.4, .45), rz(35)): oilcan(k, 'green' if g == 'gb' else 'feld')
        with k.at((-3.6, -2.2, .45), rz(10)): pullthrough(k)
        for i, (x, y, r, z) in enumerate(((2.4, -2.4, 8, 0), (2.7, -1.9, -14, .6), (2.2, 2.6, 80, 0))):
            with k.at((x, y - (.5 if i == 2 else 0), .45 + z), rz(r)): clip5(k, g)
        with k.at((5.0, 2.2, 1.7), rz(20)): rag(k, 5, 2.5)
        with k.at((3.4, .6, 1.95), rz(-24)):        # brush laid across the edge
            with k.use(gx=1, seed=9, hand=.6): k.ext([(-4, -.35), (4, -.35), (4.4, 0), (4, .35), (-4, .35), (-4.4, 0)], 0, .45, 'ash', 'z', bev=.08)
            k.box(.6, -.32, -.65, 3.9, .32, 0, 'cork', bev=.05, axis='x', upto=1)
    return b


# ---------------------------------------------------------------- the arms rack
RW, BASE, RAIL, TILT, SLOTS, PITCH = 23.6, 3.7, 30.2, 13.5, 6, 7.05
slot = lambda i: (i - (SLOTS - 1) / 2) * PITCH


def frame(g, tilt=TILT, roll=0.0, lift=BASE, x=-5.2):
    """(place, turn) of a rifle standing on height `lift` with its butt's middle at x, leaning to +x; its underside looks to -x"""
    a = math.radians(tilt); s, c = math.sin(a), math.cos(a); R = np.array([[s, 0, c], [0, -1, 0], [c, 0, -s]]) @ rx(roll); P = gun(g, 0)[0]; q = P @ R.T; b = q[q[:, 2] < q[:, 2].min() + 4]; return np.array([x - (b[:, 0].min() + b[:, 0].max()) / 2, 0, lift - q[:, 2].min()]), R


def rail_poly(g, half, back):
    """the notched rail seen from above: (points, front edge x, notch floor x)"""
    o, R = frame(g); a = np.array([1, 0, 0]) @ R.T; ax = (RAIL - o[2] - (R @ [0, 0, 3.5 if g == 'gb' else 8.4])[2]) / a[2]; y0, y1, z0, z1 = cut(g, ax); w = max(abs(y0), abs(y1)) + .22; X = [(o + R @ [ax, 0, z])[0] for z in (z0, z1)]; f, d = min(X) + .3, max(X) + .12; P = [(d + back, -half), (d + back, half), (f, half)]
    for i in range(SLOTS)[::-1]: y = slot(i); P += [(f, y + w + .45), (f + .45, y + w)] + [(d - w * .8 + w * .8 * math.sin(t), y + w * math.cos(t)) for t in np.linspace(0, math.pi, 9)] + [(f + .45, y - w), (f, y - w - .45)]
    return P + [(f, -half)], f, d, w


def rack(g, full, open_bar=False, covers=()):
    """arms rack for six rifles: two trestle ends on sledge feet, butt board with stalls, notched rail lined with leather, iron bar with hasp and padlock, name board, flat iron cross brace.
    full: per slot None or (roll, tilt, sling slack)"""
    w = 'oak' if g == 'gb' else 'pine'; P, f, d, nw = rail_poly(g, RW - .1, 2.5); b0, b1 = -9.0, 5.8
    def b(k):
        for s in (-1, 1):
            y0, y1 = s * (RW - .1), s * (RW + 2.3); m = (y0 + y1) / 2
            with k.use(gx=1, seed=3 + s, mud=2.5): k.ext([(-9.6, 0), (8.4, 0), (8.9, .5), (8.9, 1.2), (7.6, 2.5), (-8.4, 2.5), (-10.1, 1.2), (-10.1, .5)], y0 - s * .25, y1 + s * .25, w, 'y', bev=.16)
            a = np.array([d + 2.6 - (-7.6), 0, RAIL + 2.2 - 2.4]); a /= np.linalg.norm(a)
            with k.use(gx=a[0], gz=a[2], seed=7 + s, mud=3, hand=.25): k.ext([(-8.4, 2.4), (-5.6, 2.4), (d + 1.9, RAIL + 1.6), (d - .5, RAIL + 1.6)], y0, y1, w, 'y', bev=.2)
            with k.use(gx=0, gz=1, seed=11 + s, mud=3, hand=.25): k.ext([(d + 1.4, 2.4), (d + 3.9, 2.4), (d + 3.9, RAIL + 5.3), (d + 3.2, RAIL + 6.0), (d + 2.1, RAIL + 6.0), (d + 1.4, RAIL + 5.3)], y0 + s * .12, y1 - s * .1, w, 'y', bev=.2)
            with k.use(gx=1, seed=15 + s, mud=2): k.box(-4.6, y1 - s * .1, 13.4, d + 4.4, y1 + s * .9, 16.0, w, bev=.14, axis='x')
            for x, z in ((-3.0, 14.7), (d + 2.6, 14.7), (d + 1.0, RAIL - .4), (-6.4, 4.4), (d + 2.6, 4.2)): z_ = y1 + s * (.9 if z == 14.7 else 0); k.bolt((x, z_ + s * .02, z), (0, s, 0), r=.62, h=.08, mat='iron', kind='rivet', upto=1); k.bolt((x, z_, z), (0, s, 0), r=.36, h=.32, mat='iron')
            # iron corner plate inside, foot shoes
            k.box(-9.2, y0 - s * .27, .35, -4.6, y0 - s * .45, 2.2, 'iron', bev=.05, axis='x', upto=1); k.box(d + .2, y0 - s * .02, RAIL - 4.6, d + 1.5, y0 - s * .2, RAIL - .9, 'iron', bev=.05, axis='z', upto=1); k.box(d - 2.6, y0 - s * .2, RAIL - 1.05, d + 2.2, y0 - s * 2.4, RAIL - .83, 'iron', bev=.05, axis='x', upto=1)
        # butt board, lips, stalls
        with k.use(gx=0, gy=1, seed=21, mud=3.5, smear=.3):
            k.box(b0, -RW + .1, 2.5, -1.6, RW - .1, BASE, w, bev=.14, axis='y'); k.box(-1.4, -RW + .1, 2.5, b1, RW - .1, BASE - .05, w, bev=.14, axis='y')
            k.box(b0 - .7, -RW + .1, 2.2, b0 + .1, RW - .1, 5.0, w, bev=.14, axis='y')
        for i in range(SLOTS + 1):
            y = slot(i) - PITCH / 2
            with k.use(gx=1, seed=30 + i % 3, mud=2), k.inst('stall'): k.ext([(b0 + .1, BASE), (-1.4, BASE), (-1.4, BASE + 1.0), (-2.6, BASE + 2.0), (b0 + 1.2, BASE + 2.0), (b0 + .1, BASE + 1.2)], y - .55, y + .55, w, 'y', bev=.12)
        for i in range(SLOTS):
            with k.use(seed=i), k.inst('pad'): k.box(b0 + .3, slot(i) - 2.3, BASE, -1.7, slot(i) + 2.3, BASE + .14, 'leather', bev=.04, axis='x', upto=1)
        nails(k, [(b0 - .7, slot(i) - PITCH / 2, 3.6) for i in range(1, SLOTS)], (-1, 0, 0), r=.22)
        # the rail and its lining
        with k.use(gx=0, gy=1, seed=41, hand=.8): k.ext(P, RAIL - .8, RAIL + .8, w, 'z', bev=.13)
        for i in range(SLOTS):
            with k.inst('lining'), k.use(seed=i, wear=1.6):
                pt = [(f + .3, nw + .0), (d - nw * .8, nw)] + [(d - nw * .8 + nw * .8 * math.sin(t), nw * math.cos(t)) for t in np.linspace(.2, math.pi - .2, 7)] + [(d - nw * .8, -nw), (f + .3, -nw)]
                k.pipe([(x, slot(i) + y, RAIL) for x, y in pt], .8, 'leather', sec=[(-.07, -.88), (.07, -.88), (.07, .88), (-.07, .88)], up=(0, 0, 1), steps=2, upto=2)
        # iron bar: closed in front of the forends, or hanging from its hinge
        yb = RW - 1.2
        for y in (-yb, yb): k.box(f - .95, y - .8, RAIL - .55, f + .5, y + .8, RAIL + .55, 'iron', bev=.08, axis='x', upto=2)
        with k.use(wear=1.5, rust=.8):
            if not open_bar:
                k.box(f - 1.35, -yb - .9, RAIL - .5, f - 1.08, yb + .9, RAIL + .5, 'iron', bev=.06, axis='y', upto=3); k.pipe([(f - 1.75, yb - .35, RAIL - .9), (f - 1.75, yb - .35, RAIL + .1), (f - 1.75, yb + .35, RAIL + .1), (f - 1.75, yb + .35, RAIL - .9)], .1, 'steel', n=6, steps=3, upto=1); k.box(f - 2.05, yb - .75, RAIL - 2.3, f - 1.45, yb + .75, RAIL - .85, 'brass', bev=.12, axis='z', upto=2)
            else:
                with k.at((f - 1.2, -yb, RAIL), rx(-84)): k.box(-.14, -.6, -.5, .13, 2 * yb * .54, .5, 'iron', bev=.06, axis='y', upto=3)
            k.rod((f - 1.5, -yb, RAIL - .75), (f - 1.5, -yb, RAIL + .75), .26, 'iron', n=8, upto=1)
        # name board behind the muzzles, cross brace at the back
        with k.use(gx=0, gy=1, seed=51, hand=.2): k.box(d + 1.6, -RW + .15, RAIL + 1.5, d + 2.5, RW - .15, RAIL + 5.0, 'pwood' if g == 'gb' else 'gwood', bev=.12, axis='y')
        xb = d + 4.05
        for s in (-1, 1): q = np.array([[xb + .06 * s, -s * (RW + 1), 5.0], [xb + .06 * s, s * (RW + 1), RAIL - 3]]); k.pipe(q, 1.2, 'iron', sec=[(-.09, -.65), (.09, -.65), (.09, .65), (-.09, .65)], up=(0, 0, 1), steps=1, upto=3)
        k.bolt((xb + .1, 0, (RAIL + 2) / 2), (1, 0, 0), r=.45, h=.25, mat='iron', kind='rivet', upto=1)
        for s in (-1, 1): k.bolts([(xb + .1, s * (RW + .7), 5.3), (xb + .1, s * (RW + .7), RAIL - 3.3)], (1, 0, 0), r=.32, h=.28, mat='iron')
        # on the back board: oiler, rag, tin
        with k.at((2.0, RW - 5.5, BASE - .05), rz(120)): oilcan(k, 'green' if g == 'gb' else 'feld')
        with k.at((2.3, -6.0 if open_bar else 9.0, BASE - .05), rz(30)): rag(k, 11 if open_bar else 12, 2.7)
        with k.at((2.2, -RW + 6, BASE - .05), rz(15)), k.use(rust=.5): k.turn([(0, 0), (0, 1.5), (1.5, 1.5), (1.52, 1.58), (2.2, 1.58), (2.26, 1.5), (2.26, 0)], 'buff' if g == 'gb' else 'bluegrey', 16, axis='z')
        for i, q in enumerate(full):
            if q is None: continue
            o, R = frame(g, q[1], q[0])
            with k.at(o + [0, slot(i), 0], R):
                sling(k, g, q[2], i + 1)
                if i in covers: cover(k)
    return b


def rifles(g, full):
    """the rack's second mesh: [(points, normals, uv, faces)] per LOD"""
    out = []
    for l in range(4):
        P, N, U, F = [], [], [], []; n = 0
        for i, q in enumerate(full):
            if q is None: continue
            o, R = frame(g, q[1], q[0]); p, nn, u, f = gun(g, l); P.append(p @ R.T + o + [0, slot(i), 0]); N.append(nn @ R.T); U.append(u); F.append(f + n); n += len(p)
        out.append((np.vstack(P), np.vstack(N), np.vstack(U), np.vstack(F)))
    return out


def lone(g, how):
    """one rifle: 'stand' leans to +x with its butt on the floor, 'lie' lies on its left side (bolt up) for a table"""
    def b(k):
        o, R = place(g, how)
        with k.at(o, R):
            if how == 'stand': sling(k, g, 1.15, 2)
            else:
                p = np.array(SLING[g], float); n = len(p); s = np.linspace(0, 1, n); p[:, 1] = 1.0; p[:, 2] = p[:, 2] - np.sin(np.pi * s) * 2.2; strap(k, p, 1.25, .12, 'webk' if g == 'gb' else 'leather', up=(.1, 1, .15), steps=5, upto=3)
    return b


def place(g, how):
    if how == 'stand': return frame(g, 14.0, 5.0, 0.0, 0.0)
    R = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float); P = gun(g, 0)[0] @ R.T; return np.array([-(P[:, 0].min() + P[:, 0].max()) / 2, -(P[:, 1].min() + P[:, 1].max()) / 2, -P[:, 2].min() + .03]), R


def lone_mesh(g, how): o, R = place(g, how); return [(p @ R.T + o, n @ R.T, u, f) for p, n, u, f in (gun(g, l) for l in range(4))]


FULL = {'gb_a': ((3, 13.5, 1.0), (-4, 13.2, 1.3), (2, 13.8, .8), None, (-2, 13.4, 1.2), (5, 13.6, 1.0)), 'gb_b': ((-3, 13.6, 1.2), None, (4, 13.4, 1.0), (0, 13.6, 1.35), (-5, 13.3, .9), (2, 13.5, 1.1)),
        'de_a': ((2, 13.5, 1.0), (-3, 13.7, 1.2), None, (4, 13.4, .9), (-2, 13.5, 1.3), (1, 13.3, 1.1)), 'de_b': ((-4, 13.4, 1.1), (3, 13.6, .9), (0, 13.5, 1.3), (-2, 13.3, 1.0), (4, 13.6, 1.2), None)}
INK = (.075, .065, .05); PALE = (.44, .42, .35)


def rack_marks(g):
    _, f, d, _ = rail_poly(g, RW, 2.5); t = ['2 PLATOON    B COY'] if g == 'gb' else ['7. KOMP.    II. ZUG']; L = 30.0; h = 2.0; o = [M.mark((d + 1.6, L / 2, RAIL + 2.2), (0, -L, 0), (0, 0, 2.2), t, (h,), PALE, t=.12), M.mark((d + 2.5, -L / 2, RAIL + 2.2), (0, L, 0), (0, 0, 2.2), t, (h,), PALE, t=.12)]
    return o + [M.mark((-9.7, slot(i) + 1.1, 3.0), (0, -2.2, 0), (0, 0, 1.5), [str(i + 1)], (1.35,), PALE, t=.12) for i in range(SLOTS)]


G3 = (0, .5, 1.3, 2.6, .45); GR = (0, .55, 1.6, 4.5, .5)
def arms():
    S = {}
    for g in ('gb', 'de'):
        for v in 'ab':
            key = '%s_%s' % (g, v); S['rk_rack_' + key] = lambda g=g, v=v, key=key: dict(T.spec(rack(g, FULL[key], v == 'b', (3,) if key == 'gb_b' else ()), 'room_arms', 2048, marks=rack_marks(g), res=.35, drop=GR, surface='wood', inf='arms rack'), gun=g, extra=rifles(g, FULL[key]))
        for how in ('stand', 'lie'): S['rk_rifle_%s_%s' % (g, how)] = lambda g=g, how=how: dict(T.spec(lone(g, how), 'room_arms', 2048, res=.25, drop=G3, inf='rifle'), gun=g, extra=lone_mesh(g, how))
        S['rk_oilkit_' + g] = lambda g=g: T.spec(oilkit(g), 'room_arms', 2048, res=.2, drop=G3, surface='wood', inf='cleaning kit')
    return S


def table():
    """{model: its spec, built when called}; fills MEMBERS and ATLAS (which models share a picture)"""
    import p_room_furn as F, p_room_men as P
    S = {}
    for at, size, f in (('room_arms', 2048, arms), ('room_wood', 2048, F.wood), ('room_table', 2048, F.tables), ('room_men', 2048, P.men), ('room_store', 2048, P.stores), ('room_bunk', 2048, P.sides)): q = f(); MEMBERS[at] = tuple(q); ATLAS[at] = size; S.update(q)
    return S
