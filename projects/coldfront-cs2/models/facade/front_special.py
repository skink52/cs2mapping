"""front_special.py: the pieces of mg_coldfront's fronts that belong to one place: what lies under the outside stairs, scars of the war, the bridge's corbels, the entrance of the customs hall.

Same frame as front_kit.py: x right along the wall, y into the wall (the street is at negative y), z up; origin on the ground at the wall unless the text says otherwise. The names of the reviewed
list (details.json) stand in brackets. AI-generated (Claude) for skink52."""
import importlib.util, math, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))


def bind(kit):
    """takes the names of front_kit.py, loaded once by whoever uses both"""
    g = globals(); [g.setdefault(k, v) for k, v in vars(kit).items() if not k.startswith('__')]; return g


# ---------------------------------------------------------------- the stair itself (its own frame: x along the wall away from the house's corner is the caller's business)
def hatch(K, w=38.0, h=58.0, ring=True):
    """[stair_joinery] hatch in the board front: ledges, a diagonal, strap hinges, latch; origin at its lower middle on the boards"""
    x = w / 2; K.box(-x, x, -1.4, 0, 0, h, PLANK, .3, 'z', skip='b'); [K.box(-x + 1, x - 1, -2.3, -1.3, z, z + 4.4, WOOD, .3, skip='b') for z in (6, h - 11)]
    if K.lod: return
    a, c = np.array([-x + 3, -2.2, 10.6]), np.array([x - 3, -2.2, h - 11.2]); d = (c - a) / np.linalg.norm(c - a); n = np.array([-d[2], 0, d[0]]) * 2; K.face([a - n, c - n, c + n, a + n], WOOD, d, (0, -1, 0)); [K.face([p, q, q + (0, 1, 0), p + (0, 1, 0)], WOOD, d, o) for p, q, o in ((a - n, c - n, -n), (a + n, c + n, n))]
    for z in (7.2, h - 9.8): K.plate([(-x - 3, z), (x * .35, z + .5), (x * .5, z + 1.1), (x * .35, z + 1.7), (-x - 3, z + 2.2)], -2.9, -2.2, IRON, .15)
    K.box(x - 7, x + 3, -2.6, -1.3, h * .5, h * .5 + 1.6, IRON, .2, skip='b'); K.tube([(x - 9, -2.4, h * .5 + .8), (x - 9, -3.9, h * .5 + .8), (x - 9, -3.9, h * .5 - 4), (x - 9, -2.4, h * .5 - 4)], .4, IRON, 5) if ring else None


def brace(K, l=24.0, t=5.4):
    """[stair_feet] knee brace: from a post (x = 0) at z = -l up to a beam at z = 0, x = l"""
    d = np.array([1, 0, 1]) / 2 ** .5; n = np.array([1, 0, -1]) / 2 ** .5 * t / 2; a, c = np.array([0, 0, -l]), np.array([l, 0, 0.0]); y = t / 2
    for s in (-1, 1): K.face([a + n + (0, s * y, 0), c + n + (0, s * y, 0), c - n + (0, s * y, 0), a - n + (0, s * y, 0)], WOOD, d, (0, s, 0)); K.face([a + n * s + (0, -y, 0), a + n * s + (0, y, 0), c + n * s + (0, y, 0), c + n * s + (0, -y, 0)], WOOD, d, n * s)
    for q, o in ((a, -d), (c, d)): K.face([q + n + (0, -y, 0), q + n + (0, y, 0), q - n + (0, y, 0), q - n + (0, -y, 0)], WOOD, n, o)
    if K.lod == 0: [K.at(p, -y, p - l).at(0, 0, 0, pitch=-90).lathe([(1.0, -.2), (1.0, .7), (0, .8)], f('split'), 6) for p in (3.5, l - 3.5)]


def pad(K):
    """[stair_feet] iron shoe and dressed stone under a post; origin in the post's middle on the ground"""
    K.box(-6.5, 6.5, -6.5, 6.5, -5, 7.4, STONE, .7, skip='d'); K.box(-4.7, 4.7, -4.7, 4.7, 7.4, 12, IRON, .3, skip='d')
    if K.lod == 0: [K.at(x, y, 9.7).at(0, 0, 0, yaw=a).at(0, 0, 0, pitch=-90).lathe([(.9, 0), (.9, .6), (0, .8)], IRON, 6) for x, y, a in ((0, -4.7, 0), (0, 4.7, 180), (4.7, 0, 90), (-4.7, 0, -90))]


def strewn(K, w, d, m, seed=0):
    """[stair_treads] ash, sand, grit or bran thrown on a step: a ragged, flat patch; origin in its middle"""
    if K.lod: return
    g = np.random.default_rng(seed); n = 11; K.face([(math.cos(a) * w / 2 * g.uniform(.72, 1.05), math.sin(a) * d / 2 * g.uniform(.8, 1.0), .18) for a in [2 * math.pi * i / n for i in range(n)]], m, (1, 0, 0), (0, 0, 1), u0=float(g.uniform(0, 200)))


# ---------------------------------------------------------------- what lies under it (bays 56 wide and deep, frame of the wall: x in the middle of the bay, y = 0 the house wall)
def block(K):
    """chopping block with a split log on it and chips round it [stair_N1]"""
    K.lathe([(7.4, -1), (7.2, 8), (7.0, 16)], f('bark'), 12); c = f('log1'); n = 12 if K.lod == 0 else 7 if K.lod == 1 else 4; K.add([(7.0 * math.cos(2 * math.pi * i / n), 7.0 * math.sin(2 * math.pi * i / n), 16) for i in range(n)], [cuv(c, .5 + .46 * math.cos(2 * math.pi * i / n), .5 + .46 * math.sin(2 * math.pi * i / n)) for i in range(n)], c)
    if K.lod: return
    billet(K.at(1, -1, 16, yaw=25), 8, True)
    for i in range(16): a, r = K.g.uniform(0, 6.28), K.g.uniform(8, 19); K.at(r * math.cos(a), r * math.sin(a) * .7, .1, yaw=float(K.g.uniform(0, 180))).box(-1.8, 1.8, -.6, .6, 0, .5, f('split'), 0, skip='d')


def billet(K, l=15.0, stand=False, r=3.6):
    """one quarter log, lying along x or standing"""
    P = [(0, 0), (r * 1.3, 0), (r * 1.05, r * .75), (r * .5, r * 1.15), (0, r * 1.3)]; k = K if not stand else K.at(0, 0, 0, roll=-90); c = f('log2')
    for i in range(5): a, b_ = P[i], P[(i + 1) % 5]; k.face([(0, *a), (l, *a), (l, *b_), (0, *b_)], f('split') if i in (0, 4) else f('bark'), (1, 0, 0), (0, b_[1] - a[1], -(b_[0] - a[0])))
    for x, o in ((0, -1), (l, 1)): q = P if o < 0 else P[::-1]; k.add([(x, *p) for p in q][::-1], [cuv(c, .5 + p[0] / r * .33, .5 + p[1] / r * .33) for p in q][::-1], c)


def slats(K, w=56.0, h=104.0):
    """slatted gate with a padlock [stair_S1]; origin at its lower middle"""
    x = w / 2; [K.box(-x, x, -1.6, .6, z, z + 4, WOOD, .3) for z in (5, h * .5, h - 9)]
    if K.lod == 2: return
    n = 6; [K.box(-x + 1 + i * (w - 5) / (n - 1), -x + 4 + i * (w - 5) / (n - 1), -2.6, -1.5, 1.5, h - (0 if i != 4 else 1.5), f('split') if i == 4 else PLANK, .25, 'z') for i in range(n)]
    if K.lod == 0: K.box(x - 9, x - 3, -4.2, -2.6, h * .5 - 3, h * .5 + 2.4, f('brass'), .3); K.tube([(x - 8, -3.4, h * .5 + 2), (x - 8, -3.4, h * .5 + 5), (x - 4, -3.4, h * .5 + 5), (x - 4, -3.4, h * .5 + 2)], .45, IRON, 5, (True, True))


def carboy(K, h=22.0, r=8.0):
    """glass balloon in its basket [stair_S1]"""
    K.lathe([(r, 0), (r * 1.12, h * .30), (r * 1.05, h * .52)], f('burlap'), 12, grain='x'); K.lathe([(r * 1.05, h * .50), (r * .80, h * .66), (r * .30, h * .82), (r * .24, h * .97), (r * .34, h), (0, h)], f('iron'), 12)
    if K.lod == 0: K.lathe([(r * 1.05, h * .5), (r * 1.14, h * .52), (r * 1.14, h * .57), (r * .95, h * .57)], f('split'), 12)


def sledge(K, l=46.0, w=17.0):
    """sledge standing upright at the wall [stair_S1]; origin on the ground at the wall"""
    k = K.at(0, -2, 1, pitch=6)
    for s in (-1, 1): k.box(s * (w / 2 - 1.5) - .9, s * (w / 2 - 1.5) + .9, -9.5, -7.8, 4, l, WOOD, .3, 'z'); k.tube([(s * (w / 2 - 1.5), -8.6, 4.5), (s * (w / 2 - 1.5), -7.5, 1.5), (s * (w / 2 - 1.5), -4, 0)], 1.0, WOOD, 6, (True, True)); k.box(s * (w / 2 - 1.5) - .9, s * (w / 2 - 1.5) + .9, -10.2, -9.5, 5, l - 1, STEEL, .15, 'z'); [k.box(s * (w / 2 - 1.5) - .8, s * (w / 2 - 1.5) + .8, -8, -2.5, z, z + 2, WOOD, .2, 'y') for z in (12, 36)] if K.lod < 2 else None
    [k.box(-w / 2, w / 2, -2.8, -1.6, 8 + i * 7.6, 12.5 + i * 7.6, PLANK, .3) for i in range(5)]


def gate(K, w=54.0, h=100.0, open_=0.0):
    """board gate bound with flat iron [stair_B1]; hinge at x = 0, leaf to +x, turned inwards by open_ degrees"""
    k = K.at(0, 0, 0, yaw=open_); n = 6; [k.box(i * w / n + .25, (i + 1) * w / n - .25, -1.0, 1.0, 3 + (i % 3) * .6, h - (i % 2), PLANK, .3, 'z') for i in range(n)] if K.lod < 2 else k.box(0, w, -1, 1, 3, h, PLANK, 0, 'z')
    if K.lod == 2: return
    for s in (-1, 1): [k.box(0, w, s * 1.0 - (.8 if s < 0 else 0), s * 1.0 + (.8 if s > 0 else 0), z, z + 3.6, IRON, .2) for z in (14, h - 18)]
    if K.lod == 0: [k.at(4 + i * (w - 8) / 4, -1.8, z + 1.8).at(0, 0, 0, pitch=-90).lathe([(1.0, -.1), (.8, .6), (0, .8)], IRON, 6) for i in range(5) for z in (14, h - 18)]; k.box(w - 7, w + .4, -2.4, -1, h * .47, h * .47 + 8, IRON, .3)


def cases(K):
    """suitcases and a tagged wireless piled up [stair_B1]"""
    for x, y, z, w, d, h, a, m in ((-6, -14, 0, 27, 18, 8, 4, 'lack'), (-4, -14, 8, 24, 16, 7, -7, 'burlap'), (-8, -13, 15, 19, 12, 6.5, 12, 'lack')):
        k = K.at(x, y, z, yaw=a); k.box(-w / 2, w / 2, -d / 2, d / 2, 0, h, f(m), .9)
        if K.lod == 0: [k.box(s * w * .3 - .8, s * w * .3 + .8, -d / 2 - .25, d / 2 + .25, -.0, h + .25, f('bark'), .1, 'z') for s in (-1, 1)]; k.tube([(-3, -d / 2, h * .62), (-3, -d / 2 - 1.8, h * .7), (3, -d / 2 - 1.8, h * .7), (3, -d / 2, h * .62)], .5, f('bark'), 5)
    k = K.at(17, -12, 0, yaw=-14); k.box(-9, 9, -5.5, 5.5, 0, 12.5, f('stave'), 1.0)
    if K.lod == 0: k.box(-7.4, 2, -5.9, -5.4, 2.4, 10.6, f('burlap'), .2, skip='b'); [k.at(5.4, -5.5, z).at(0, 0, 0, pitch=-90).lathe([(1.5, 0), (1.3, 1.0), (0, 1.1)], f('brass'), 8) for z in (3.6, 8.8)]; k.box(2.4, 6.0, -6.3, -5.9, 5.2, 7.4, f('porcelain'), .05)


def ashcan(K, r=7.6, h=22.0, papers=False):
    """ribbed zinc bin [stair_B1, stair_E_hall]; papers: half burnt files in it"""
    K.lathe([(r * .88, 0), (r * .92, h * .5), (r, h), (r + .7, h + .4), (r + .7, h + 1.2), (r - .4, h + 1.2), (r - .8, h - 3)], ZINC, 14); K.lathe([(r - .6, h - 3), (0, h - 2.2)], f('coal'), 14)
    if K.lod == 0:
        [K.lathe([(r * k - .3, z), (r * k + .55, z + .5), (r * k - .3, z + 1.0)], ZINC, 14) for k, z in ((.91, h * .3), (.95, h * .62))]; [K.tube([(s * r * .95, -2, h * .8), (s * (r + 2), -2, h * .78), (s * (r + 2), 2, h * .78), (s * r * .95, 2, h * .8)], .4, IRON, 5, (True, True)) for s in (-1, 1)]
        if papers: [K.at(float(K.g.uniform(-3, 3)), float(K.g.uniform(-3, 3)), h - 4, yaw=float(K.g.uniform(0, 180)), pitch=float(K.g.uniform(-30, 30))).box(-3.5, 3.5, -.25, .25, 0, float(K.g.uniform(5, 9)), f('porcelain' if i % 2 else 'coal'), 0) for i in range(6)]


def coke(K, w=56.0, d=52.0, h=36.0, seed=0):
    """coke bunker: slide boards with one drawn up, the heap behind, spilt lumps before them [stair_E_hall]; front of the boards at y = -d"""
    x = w / 2; k = 4; [K.box(-x + 2, x - 2, -d, -d + 2, i * 9.4 + (5.5 if i == 0 else 7), i * 9.4 + (5.5 if i == 0 else 7) + 9, PLANK, .4) for i in range(k)]; [K.box(s * (x - 3) - 2, s * (x - 3) + 2, -d - 2, -d + 4, -3, 50, WOOD, .4, 'z', skip='d') for s in (-1, 1)]
    g = np.random.default_rng(seed); n = 6 if K.lod == 0 else 3; X = np.linspace(-x + 1, x - 1, n + 1); Y = np.linspace(-d + 2, -1, n + 1); Z = lambda a, c: h + 18 * (c + d) / d - 9 * (a / x) ** 2; P = [[(a, c, Z(a, c) + (g.uniform(-2.4, 2.4) if K.lod == 0 else 0)) for a in X] for c in Y]
    [K.face([P[j][i], P[j][i + 1], P[j + 1][i + 1]], f('coal'), (1, 0, 0), (0, 0, 1)) or K.face([P[j][i], P[j + 1][i + 1], P[j + 1][i]], f('coal'), (1, 0, 0), (0, 0, 1)) for i in range(n) for j in range(n)]
    if K.lod == 0:
        for i in range(26): r = float(g.uniform(1.4, 3.0)); a, c = float(g.uniform(-x + 5, x - 5)), float(g.uniform(-d + 5, -4)); K.at(a, c, Z(a, c) - .4, yaw=float(g.uniform(0, 90)), pitch=float(g.uniform(-30, 30))).box(-r, r, -r * .8, r * .8, -r * .4, r * .9, f('coal'), .4)
        lumps(K.at(0, -d - 3, 0), x * .7, 2.5, 12, 2.0)


def scuttle(K, r=5.6, h=11.0, m=None):
    """bucket or coal scuttle"""
    m = m or ZINC; K.lathe([(r * .7, 0), (r, h), (r + .5, h + .3), (r - .3, h + .4), (r * .75, 2)], m, 12); K.lathe([(r * .75, 2), (0, 2)], f('coal'), 12)
    if K.lod == 0: K.tube([(-r, 0, h - .5), (-r * .8, -2, h + 4), (0, -2.8, h + 5.6), (r * .8, -2, h + 4), (r, 0, h - .5)], .35, IRON, 5, (True, True))


def boiler(K, r=13.0, h=19.0):
    """copper wash boiler hanging bottom out on a hook [stair_A_house]; origin on the wall at the hook"""
    k = K.at(0, -1, -r - 3, pitch=-90); k.lathe([(r + 1.4, 0), (r + 1.4, 1.2), (r, 1.4), (r * .97, h * .75), (r * .72, h * .95), (0, h)], f('brass'), 18); K.tube([(0, 1, 0), (0, -2.6, 0), (0, -3.6, -1.6), (0, -3.6, -3)], .5, IRON, 5, (False, True))


def clogs(K):
    """wooden shoes in pairs, mud on them [stair_A_house]; origin on whatever they stand on"""
    for i, (x, a) in enumerate(((-9, 4), (-4.4, -3), (7, 8), (11.6, 2))):
        k = K.at(x, 0, 0, yaw=a); k.lathe([(1.7, 0), (2.1, 1.4), (1.6, 3.4), (1.2, 3.6), (1.0, 2)], f('split'), 8) if K.lod else None
        if K.lod == 0: s = k.smooth(); R = [[(math.cos(t) * w_, y, max(0, zc + math.sin(t) * h_)) for t in [2 * math.pi * j / 8 for j in range(8)]] for y, w_, h_, zc in ((-6.6, .5, .5, 2.6), (-5.6, 1.7, 1.5, 1.8), (-2.6, 2.1, 2.0, 2.0), (1.0, 1.7, 1.5, 1.6), (4.2, 1.8, 1.9, 1.9), (5.4, 1.0, 1.4, 1.8))]; [k.face([R[i_][j], R[i_ + 1][j], R[i_ + 1][(j + 1) % 8], R[i_][(j + 1) % 8]], f('split'), (0, 1, 0), (math.cos(2 * math.pi * (j + .5) / 8), 0, math.sin(2 * math.pi * (j + .5) / 8)), s) for i_ in range(5) for j in range(8)]; [k.face(R[q], f('split'), (1, 0, 0), (0, o, 0)) for q, o in ((0, -1), (5, 1))]; k.face([(math.cos(2 * math.pi * j / 8) * 1.3, 2.3 + math.sin(2 * math.pi * j / 8) * 1.9, 3.75) for j in range(8)], f('coal'), out=(0, 0, 1))


def pots(K, n=4, r=5.0):
    """flower pots, one in the other"""
    m = f('rust'); K.lathe([(0, 0), (r * .66, 0), (r * .92, 7), (r * 1.08, 7.1), (r * 1.08, 9), (r * .9, 9)], m, 12, grain='x'); [K.lathe([(r * .80, 9 + i * 2.6 - .4), (r * 1.08, 9 + i * 2.6 - .4), (r * 1.08, 10.9 + i * 2.6), (r * .86, 10.9 + i * 2.6)], m, 12, grain='x') for i in range(n - 1)]; K.lathe([(r * .9, 9 + (n - 2) * 2.6 + 1.9), (r * .6, 4 + n * 2.6 - 4), (0, 4 + n * 2.6 - 4)], m, 12, grain='x')


def roots(K, w=26.0, d=18.0, h=15.0, full=.8):
    """box with straw and winter roots, sacking half over it [stair_A_house]"""
    crate(K, w, d, h, False); x, y = w / 2 - 1.4, d / 2 - 1.4; K.box(-x, x, -y, y, .6, h * full, f('split'), 0)
    if K.lod == 0: [K.at(float(K.g.uniform(-x + 2, x - 2)), float(K.g.uniform(-y + 2, y - 2)), h * full - 1).lathe([(0, -1), (2.0, .2), (2.3, 1.4), (1.3, 3.0), (.3, 3.4), (0, 3.4)], f(('rust', 'split', 'burlap')[i % 3]), 7) for i in range(15)]; [K.face([(-x, y, h + .5), (-x, -y * .1, h * full + 3.4), (x * .5, -y * .3, h * full + 3.4), (x * .8, y, h + .5)], f('burlap'), out=(0, 0, o)) for o in (1, -1)]


def paddle(K, l=44.0, w=16.0):
    """spare board of the mill wheel, two bolt holes and an iron strap [stair_B_mill]; origin at its foot, standing in the plane x z"""
    x = w / 2; K.box(-x, x, -1.5, 1.5, 0, l, WOOD, .5, 'z')
    if K.lod < 2: K.box(-x - .4, x + .4, -1.9, 1.9, l * .28, l * .28 + 3.0, IRON, .2)
    if K.lod == 0: [K.at(s * x * .45, -1.52, l * .6).face(ring3((0, 0, 0), (0, -1, 0), 1.1, 8), f('coal'), out=(0, -1, 0)) for s in (-1, 1)]; [K.box(x * .1 + i * 2.2 - .35, x * .1 + i * 2.2 + .35, -1.62, -1.5, l * .78, l * .78 + 5, f('porcelain'), 0, skip='b') for i in range(2)]


def icepole(K, l=96.0):
    """pole with hook and spike, lying along x on two forged hooks at the wall [stair_B_mill]; origin its middle"""
    K.tube([(-l / 2, -3, 0), (l / 2 - 5, -3, 0)], .9, f('split'), 6, (True, False)); K.tube([(l / 2 - 6, -3, 0), (l / 2, -3, 0), (l / 2 + 5, -3, .2)], [1.2, 1.0, .1], IRON, 6)
    if K.lod == 0: K.tube([(l / 2 - 1, -3, 0), (l / 2 + 1, -4.6, -1), (l / 2 - 1, -6.4, -1.6), (l / 2 - 3.4, -6.2, -1.6)], [.7, .6, .45, .1], IRON, 5); [K.tube([(s * l * .3, .5, -1.6), (s * l * .3, -4.2, -1.6), (s * l * .3, -4.8, .6)], .5, IRON, 5, (False, True)) for s in (-1, 1)]


def trolley(K):
    """sack barrow leaning [stair_B_mill]; origin on the ground, middle"""
    k = K.at(0, -3, 0, pitch=14); [k.tube([(s * 7, -9, 3), (s * 7, -9, 40), (s * 7.6, -11, 47)], 1.1, WOOD, 6, (True, True)) for s in (-1, 1)]; [k.box(-6.4, 6.4, -9.8, -8.4, z, z + 2.4, WOOD, .3) for z in (10, 22, 34)]; k.box(-8.5, 8.5, -16, -8.6, 1.6, 2.6, IRON, .2); k.tube([(-10, -6, 3.6), (10, -6, 3.6)], .7, IRON, 6, (True, True)) if K.lod < 2 else None; [k.at(s * 9.2, -6, 3.6, yaw=90).at(0, 0, 0, pitch=-90).lathe([(0, -.9), (3.6, -.9), (3.6, .9), (0, .9)], IRON, 12, sm=False) for s in (-1, 1)]


def folded(K, n=7):
    """folded sacks in a pile"""
    [K.at(0, 0, i * 1.7, yaw=float(K.g.uniform(-5, 5))).box(-10, 10, -7, 7, .1, 1.7, f('burlap'), .6) for i in range(n if K.lod < 2 else 1)]


# ---------------------------------------------------------------- the war on the walls
def scar(K, l=90.0, h=4.0, drop=6.0, seed=0):
    """[tank_scar] scrapes of a hull along a wall: ragged furrows of bare brick and undercoat; origin at their left end in the middle"""
    if K.lod == 2: return
    g = np.random.default_rng(seed)
    for r in range(3):
        a, c = l * g.uniform(0, .18), l * g.uniform(.7, 1.0); z = (r - 1) * 6.4 + g.uniform(-1, 1); n = 9 if K.lod == 0 else 4; t = np.linspace(0, 1, n + 1); H = [h * (.35 + .65 * math.sin(math.pi * min(1, .06 + u))) * g.uniform(.75, 1.15) / 2 for u in t]; X = a + (c - a) * t; Z = z - drop * t + g.uniform(-.4, .4, n + 1); H[0] = H[-1] = .15
        for i in range(n):
            q = [(X[i], -.30, Z[i] - H[i]), (X[i + 1], -.30, Z[i + 1] - H[i + 1]), (X[i + 1], -.30, Z[i + 1] + H[i + 1]), (X[i], -.30, Z[i] + H[i])]; K.face(q, f('brick'), (1, 0, 0), (0, -1, 0), u0=30 * r, v0=5 * r)
            if K.lod == 0: [K.face([(X[i], -.3, Z[i] + s * H[i]), (X[i + 1], -.3, Z[i + 1] + s * H[i + 1]), (X[i + 1], -1.0, Z[i + 1] + s * (H[i + 1] + .7)), (X[i], -1.0, Z[i] + s * (H[i] + .7))], f('coat'), (1, 0, 0), (0, -.2, -s)) or K.face([(X[i], -1.0, Z[i] + s * (H[i] + .7)), (X[i + 1], -1.0, Z[i + 1] + s * (H[i + 1] + .7)), (X[i + 1], -.12, Z[i + 1] + s * (H[i + 1] + 2.3)), (X[i], -.12, Z[i] + s * (H[i] + 2.3))], f('coat'), (1, 0, 0), (0, -1, 0)) for s in (-1, 1)]


def spall(K, r=5.0, seed=0):
    """[war_scar] one pit of a splinter: broken render, a dark middle; origin in its middle"""
    if K.lod == 2: return
    g = np.random.default_rng(seed); n = 13 if K.lod == 0 else 6; a = [2 * math.pi * (i + .5 * float(g.random())) / n for i in range(n)]; q = [r * float(g.uniform(.62, 1.0)) for _ in a]; R = lambda k, y: [(math.cos(t) * e * k_, y, math.sin(t) * e * k_) for t, e, k_ in zip(a, q, k)]
    A, B, D = R([1.22] * n, -.02), R([float(g.uniform(1.03, 1.16)) for _ in a], -.75), R([float(g.uniform(.66, .92)) for _ in a], -.42); m = f('brick') if r > 4 else f('coal')      # thin lime at the rim, undercoat, then the brick or a dark hole
    for i in range(n): j = (i + 1) % n; K.face([A[i], A[j], B[j], B[i]], b('white2'), (1, 0, 0), (0, -1, 0)); K.face([B[i], B[j], D[j], D[i]], f('coat'), (1, 0, 0), (0, -1, 0)); K.face([D[i], D[j], (0, -.18, 0)], m, (1, 0, 0), (0, -1, 0))


def rubble(K, n=5, w=26.0, hi=4.6, seed=0):
    """broken stones at the foot of a wall, none higher than 12"""
    g = np.random.default_rng(seed); [K.at(float(g.uniform(-w / 2, w / 2)), -float(g.uniform(3, 13)), 0, yaw=float(g.uniform(0, 90)), pitch=float(g.uniform(-20, 20))).box(-r, r, -r * .75, r * .75, -1.5, r * 1.2, STONE if i % 2 else f('brick'), .7, skip='d') for i, r in enumerate(g.uniform(1.6, hi, n if K.lod == 0 else 2 if K.lod == 1 else 0))]


def boards(K, w=50.0, h=52.0, kind=0):
    """[boarded_window] a window closed with what the owner had: 0 shelves, 1 crate lids, 2 an old door laid across; origin in the middle of the window on the wall's skin"""
    x = w / 2
    if kind == 2: K.at(0, 0, 0, roll=3).box(-x - 3, x + 3, -2.6, -.4, -17, 17, PLANK, .4, skip='b'); K.lod < 2 and [K.at(0, 0, 0, roll=3).box(a, a + 5, -3.4, -2.5, -15, 15, WOOD, .3, 'z', skip='b') for a in (-x + 5, x - 10)]; [K.box(-x - 1, x + 1, -1.8, -.4, z, z + 7, f('split'), .3, skip='b') for z in (-h / 2 + 1, h / 2 - 8)]; return
    n = 6; [K.at(0, 0, -h / 2 + (i + .5) * h / n, roll=float(K.g.uniform(-3, 3))).box(-x - float(K.g.uniform(0, 4)), x + float(K.g.uniform(0, 4)), -1.6 - (i % 2) * .5, -.3, -h / n / 2 + .5, h / n / 2 - .3, (PLANK, f('split'), f('lack'))[(i + kind) % (2 if kind else 3)], .3, skip='b') for i in range(n) if K.lod < 2 or i % 2]
    if K.lod == 0: [K.box(s * x * .7 - 2, s * x * .7 + 2, -3.2, -2.0, -h / 2 + 2, h / 2 - 2, WOOD, .3, 'z', skip='b') for s in (-1, 1)]


def shut_door(K, w=52.0, h=90.0, kind=0):
    """[closed_door] over a leaf nobody opens: 0 chain and padlock, 1 crossed boards, 2 a note and post stuck in the slot; origin at the middle of the sill on the door's skin"""
    if K.lod == 2: return
    if kind == 1: [K.at(0, 0, h * .5, roll=a).box(-w * .66, w * .66, -1.6 - i * 1.2, -.4 - i * 1.2, -3.4, 3.4, PLANK if i else f('split'), .3, skip='b') for i, a in enumerate((34, -36))]; return
    if kind == 0:
        n = 14; P = [(-w * .34 + w * .68 * t, -1.6 - .5 * math.sin(9 * t), h * .47 - 9 * math.sin(math.pi * t)) for t in np.linspace(0, 1, n)]; K.tube(P, .95, IRON, 5, (True, True)); [K.tube([(s * w * .34, 0, h * .47 + 3), (s * w * .34, -2.4, h * .47 + 3), (s * w * .34, -2.4, h * .47 - 2), (s * w * .34, 0, h * .47 - 2)], .7, IRON, 5) for s in (-1, 1)]; K.box(-2.6, 2.6, -3.4, -1.4, h * .47 - 14.5, h * .47 - 9, f('brass'), .4); return
    K.at(-4, 0, h * .68, roll=-3).box(-5, 5, -.35, -.05, -7, 7, f('porcelain'), 0, skip='b')
    if K.lod == 0: [K.box(-5 + i * .5, 5 - i, -2.6 - i * .4, -.2, h * .42 + i * .55, h * .42 + i * .55 + .35, f('porcelain'), 0) for i in range(5)]


# ---------------------------------------------------------------- roofs' edge
def snow_guard(K, w=120.0, rows=1):
    """[snow_guard] round poles in iron hooks above an eave; origin on the tiles at the eave, middle; x along the eave. y runs up the roof with its slope left to the caller"""
    n = max(2, int(w // 34))
    for r in range(rows): K.tube([(-w / 2, 1.2, 3.4 + r * 4.4), (-w * .1, 1.2, 3.1 + r * 4.4), (w / 2, 1.2, 3.4 + r * 4.4)], 1.5, WOOD, 6, (True, True))
    if K.lod < 2: [K.tube([(-w / 2 + 8 + i * (w - 16) / (n - 1), 6, -.5), (-w / 2 + 8 + i * (w - 16) / (n - 1), -1.2, .2), (-w / 2 + 8 + i * (w - 16) / (n - 1), -1.6, 3.2 + (rows - 1) * 4.4)], .45, IRON, 4, (False, True)) for i in range(n)]


# ---------------------------------------------------------------- one place each
def oven_wall(K, w=66.0):
    """[warm_oven_wall] the back of the bakery's oven: bare warm bricks, an iron vent, a ledge with two mugs, brushwood below it"""
    patch(K.at(0, 0, 0), w, 58.0, 31); q = min(20.0, w * .4); K.box(-q, q, -5.9, -.6, 40, 42.2, PLANK, .4, skip='b'); [K.plate([(s * 15 - .8, 30), (s * 15 + .8, 30), (s * 15 + .8, 40), (s * 15 - .8, 40)], -1.6, -.6, IRON, .1) or K.tube([(s * 15, -1, 31), (s * 15, -5, 39.6)], .5, IRON, 5, (True, True)) for s in (-1, 1)] if K.lod < 2 else None
    if K.lod == 2: return
    K.box(4, 16, -1.8, -.3, 48, 57, IRON, .4, skip='b')
    if K.lod == 0: [K.box(5.4 + i * 2, 6.4 + i * 2, -1.95, -1.7, 49.4, 55.6, f('coal'), 0, skip='b') for i in range(5)]; [K.at(x, -3.8, 42.2).lathe([(1.35, 0), (1.5, 3.4), (1.2, 3.4), (1.1, .8), (0, .8)], f('porcelain'), 9, grain='x') for x in (-9, -4.4)]; [K.tube([(-17 + K.g.uniform(-2, 2), -3.4 + K.g.uniform(-2, 2), 2 + K.g.uniform(0, 4)), (3 + K.g.uniform(-2, 6), -3.4 + K.g.uniform(-2, 2), 2.5 + K.g.uniform(0, 5))], [.6, .2], f('bark'), 4, (True, True), sm=False) for i in range(16)]


def pilasters(K, w=120.0, h=128.0, d=4.0):
    """[hall_entrance] raised frame round a state door: base, two strips, a cornice; origin in the middle of the door on the ground"""
    x = w / 2; m = f('concrete')
    for s in (-1, 1): a, c = sorted((s * (x - 11), s * x)); K.box(a, c, -d, .4, 9, h, m, .5, 'z', skip='b'); K.box(a - 1.6, c + 1.6, -d - 1.6, .4, -5, 9, m, .6, skip='bd')
    K.box(-x - 1, x + 1, -d - .8, .4, h, h + 11, m, .6, skip='b'); K.box(-x - 3.5, x + 3.5, -d - 3, .4, h + 11, h + 15, m, .7, skip='b'); K.lod < 2 and K.box(-x - 4.2, x + 4.2, -d - 3.7, .4, h + 15, h + 16.2, ZINC, .2, skip='b')


def groove(K, h=200.0, w=1.8):
    """[hall_entrance] cover strip over the joint of two concrete panels, rust under its screws"""
    K.box(-w, w, -.9, .3, 0, h, f('steel'), .25, 'z', skip='b') if K.lod < 2 else None


def corbel(K, h=22.0, w=14.0, d=18.0):
    """[bridge_bearing] two-step stone under a beam, strap and bolts; origin at the top middle on the wall"""
    x = w / 2; K.box(-x, x, -d, .5, -h * .48, 0, STONE, .8, skip='b'); K.box(-x + 1, x - 1, -d * .62, .5, -h, -h * .48, STONE, .8, skip='b')
    if K.lod < 2: K.box(-1.8, 1.8, -d - .6, .2, -5, 1.2, IRON, .2, 'y', skip='b'); K.box(-1.8, 1.8, -d - .9, -d - .2, -13, 1.2, IRON, .2, 'z')
    if K.lod == 0: [K.at(0, -d - .9, z).at(0, 0, 0, pitch=-90).lathe([(1.1, 0), (1.1, .7), (0, .8)], IRON, 6) for z in (-3.4, -10)]


def strut(K, l=34.0, d=30.0):
    """[bridge_bearing] slanting strut from a stone in the wall, z = -l, up to a beam d out at z = 0"""
    a, c = np.array([0, -1.5, -l]), np.array([0, -d, 0.0]); u = (c - a) / np.linalg.norm(c - a); n = np.array([0, u[2], -u[1]]) * 3.4
    for q in (-3.4, 3.4): K.face([a + n + (q, 0, 0), c + n + (q, 0, 0), c - n + (q, 0, 0), a - n + (q, 0, 0)], WOOD, u, (q, 0, 0)); K.face([a + n * np.sign(q) + (-3.4, 0, 0), a + n * np.sign(q) + (3.4, 0, 0), c + n * np.sign(q) + (3.4, 0, 0), c + n * np.sign(q) + (-3.4, 0, 0)], WOOD, u, n * q)
    K.box(-6, 6, -6.5, .5, -l - 9, -l - .5, STONE, .7, skip='b')


def board_height(K):
    """[bridge_underside] height board on the lowest beam, hit and turned on one bolt; origin at the left bolt; red and white rim"""
    k = K.at(0, 0, 0, roll=7); k.box(-2, 28, -1.0, 0, -7, 7, f('steel'), .15); k.cell([(-1.8, -1.06, -6.8), (27.8, -1.06, -6.8), (27.8, -1.06, 6.8), (-1.8, -1.06, 6.8)], f('height')); k.cell([(27.8, .06, -6.8), (-1.8, .06, -6.8), (-1.8, .06, 6.8), (27.8, .06, 6.8)], f('height'))


def night_bell(K):
    """[stair_night_bell] enamel plate, pull and wire on the newel post; origin on the post's side at the plate"""
    K.box(-3, 3, -.8, 0, -4, 4, f('brass'), .2, skip='b'); K.cell([(-2.6, -.85, -3.6), (2.6, -.85, -3.6), (2.6, -.85, 3.6), (-2.6, -.85, 3.6)], f('bell')); K.lod == 0 and (K.tube([(4.4, -1.2, 6), (4.4, -1.2, -5)], .2, IRON, 4), K.at(4.4, -1.2, -6.6).lathe([(0, -1.4), (1.2, -.6), (1.2, .6), (0, 1.4)], f('stave'), 7))


def lath_sign(K):
    """[avalanche_lath] two laths leaned at the wall with a hung board; origin on the ground at the wall, middle"""
    for s in (-1, 1): a, c = np.array([s * 11, -5.4, 0]), np.array([s * 3, -.8, 84.0]); K.tube([a, c], 1.0, f('split'), 4, (True, True), sm=False)
    K.tube([(0, -1.8, 74), (0, -4.2, 58)], .2, IRON, 4) if K.lod == 0 else None; sign_flat(K.at(0, -3.9, 51, pitch=3), 'roofsnow', 25, 15)


def yarn(K, n=7, w=44.0):
    """[bridge_goods] hanks of dyed yarn on pegs; origin on the wall at the pegs, middle"""
    if K.lod == 2: return
    K.box(-w / 2, w / 2, -1.2, .2, -1, 2.4, WOOD, .3, skip='b')
    for i in range(n): x = (i - (n - 1) / 2) * w / n; m = f(('canvas', 'lack', 'burlap', 'lack')[i % 4]); K.tube([(x, 0, .8), (x, -4.6, 1.4)], .45, WOOD, 5, (False, True)); K.tube([(x, -3.4, 1.0), (x - 1.6, -3.4, -6), (x - 1.2, -3.4, -14), (x + 1.2, -3.4, -14), (x + 1.6, -3.4, -6), (x, -3.4, 1.0)], [1.0, 1.5, 1.7, 1.7, 1.5, 1.0], m, 6, (True, True))


def parcels(K, w=46.0):
    """[bridge_goods] tagged parcels on a narrow shelf, 8 deep; origin on the wall at the shelf's underside"""
    if K.lod == 2: return
    K.box(-w / 2, w / 2, -8, 0, 0, 1.6, PLANK, .3, skip='b'); x = -w / 2 + 2
    while x < w / 2 - 9:
        u, h = float(K.g.uniform(8, 13)), float(K.g.uniform(5, 9)); k = K.at(x + u / 2, -4, 1.6, yaw=float(K.g.uniform(-6, 6))); k.box(-u / 2, u / 2, -3.2, 3.2, 0, h, f('burlap'), .5); x += u + 1.4
        if K.lod == 0: k.box(-.2, .2, -3.35, 3.35, -.02, h + .12, f('split'), 0); k.box(-u / 2 - .1, u / 2 + .1, -.2, .2, -.02, h + .12, f('split'), 0); k.box(1, 4, -3.4, -3.2, h * .3, h * .6, f('porcelain'), 0, skip='b')


def field_wire(K, P):
    """[field_wire] telephone wire through points of the wall's frame, tied at each"""
    if K.lod < 2: K.tube(P, .45, f('coal'), 4, sm=False)


def case_(K):
    """[bridge_bench] timetable case; origin in its middle on the wall"""
    K.box(-13, 13, -2.4, 0, -17, 17, f('lack'), .4, skip='b'); K.cell([(-11, -2.46, -15), (11, -2.46, -15), (11, -2.46, 15), (-11, -2.46, 15)], f('notice'))


def ladder_boards(K, l=120.0):
    """[roof_ladder] sweep's ladder flat on a roof: x across, y up the slope is the caller's; origin at its foot"""
    [K.box(s * 6 - .9, s * 6 + .9, -2.4, -.6, 0, l, WOOD, .25, 'z') for s in (-1, 1)]; [K.box(-7, 7, -3.2, -2.2, 6 + i * 13, 8.4 + i * 13, WOOD, .2) for i in range(int((l - 8) // 13))] if K.lod < 2 else None


# ---------------------------------------------------------------- water, doors, windows
def splash(K, l=60.0):
    """[rain_chain, ice_tongue] hollowed stone below the shoe of a pipe and the ice that has run out of it: three lobes, thick where the water falls, clear at the edge. l = 0: no ice (beside a door)"""
    if K.lod == 2: return
    K.box(-7, 7, -9, 9, -4, 1.5, STONE, .6, skip='d')
    if K.lod == 0: s = K.smooth(); n = 8; R = [[(math.cos(2 * math.pi * i / n) * x, math.sin(2 * math.pi * i / n) * y - .6, z) for i in range(n)] for x, y, z in ((5.0, 6.8, 1.62), (3.4, 5.0, .95))]; [K.face([R[0][i], R[0][(i + 1) % n], R[1][(i + 1) % n], R[1][i]], STONE, (0, 1, 0), (0, 0, 1), s) for i in range(n)]; K.face(R[1], ICE, (0, 1, 0), (0, 0, 1))
    if l < 20: return
    g = K.g; n = 9 if K.lod == 0 else 5; T = np.linspace(0, 1, n); W = [(4.6 + 5.6 * math.sin(math.pi * min(1, u * .9 + .1)) ** .8 * (1 + .30 * math.sin(u * 9.4 + 1))) * float(g.uniform(.86, 1.14)) if 0 < i < n - 1 else 2.4 for i, u in enumerate(T)]; X = [2.6 * math.sin(u * 5 + float(g.random())) * u for u in T]; s = K.smooth(); Y = [-3 - l * u for u in T]; H = [1.75 - 1.2 * u for u in T]
    rows = [[(X[i] - W[i], Y[i], -.8), (X[i] - W[i] * .62, Y[i] + .4, H[i] * .8), (X[i], Y[i] - .6, H[i]), (X[i] + W[i] * .62, Y[i] + .2, H[i] * .72), (X[i] + W[i], Y[i], -.8)] for i in range(n)]
    for i in range(n - 1): [K.face([rows[i][j], rows[i][j + 1], rows[i + 1][j + 1]], ICE, (0, 1, 0), (0, 0, 1), s) or K.face([rows[i][j], rows[i + 1][j + 1], rows[i + 1][j]], ICE, (0, 1, 0), (0, 0, 1), s) for j in range(4)]
    K.face(rows[-1], ICE, (1, 0, 0), (0, -1, .6), s)


def window_sill(K, w=52.0, out=5.0, kind=0):
    """[sill_shutter] sloped sill with a drip edge, 4 thick: 0 stone, 1 oak under zinc; origin in the middle at the foot of the opening, the wall's skin at y = 0"""
    x = w / 2; m = STONE if kind == 0 else WOOD; th = 4.0 if kind == 0 else 2.6
    if K.lod == 2: return
    P = [(.4, -th), (-out + .8, -th), (-out, -th + .7), (-out, -1.1), (-out + .6, -.5), (.4, .25)]
    for (a, c), (a2, c2) in zip(P, P[1:]): K.face([(-x, a, c), (x, a, c), (x, a2, c2), (-x, a2, c2)], m if kind == 0 or c < -1 else ZINC, (1, 0, 0), (0, -(c2 - c), a2 - a))
    for s in (-1, 1): K.face([(s * x, *q) for q in P], m, (0, 1, 0), (s, 0, 0))


def shutter(K, w=20.0, h=50.0, side=0, hang=0.0):
    """[sill_shutter] leaf folded back against the wall, two pintle straps, a stay hook; origin at its lower middle on the skin; hang: a lower hinge that has given way, in degrees"""
    k = K.at(0, 0, 0, roll=hang if side else -hang); x = w / 2; c = b('shutter'); p = [(-x, -2.0, 0), (x, -2.0, 0), (x, -2.0, h), (-x, -2.0, h)]; q = [(0, 0), (1, 0), (1, 1), (0, 1)]
    k.add(p, [cuv(c, u if side else 1 - u, v) for u, v in q], c)
    if K.lod == 2: return
    for a, e, o in (((-x, 0), (-x, h), (-1, 0, 0)), ((x, 0), (x, h), (1, 0, 0)), ((-x, 0), (x, 0), (0, 0, -1)), ((-x, h), (x, h), (0, 0, 1))): k.face([(a[0], -2.0, a[1]), (e[0], -2.0, e[1]), (e[0], .2, e[1]), (a[0], .2, a[1])], WOOD, (e[0] - a[0], 0, e[1] - a[1]), o)
    if K.lod: return
    j = 1 if side else -1                                        # the pintles are at the window: right of the left leaf, left of the right one
    for z in (h * .14, h * .84): k.box(-j * x - 1.4 if j > 0 else x - 9, -j * x + 9 if j > 0 else x + 1.4, -2.7, -2.0, z, z + 1.5, IRON, 0, skip='b')
    K.at(j * (x + 1.0), -1.6, -1.4).box(-.6, .6, -1.4, 1.8, -1.6, 1.8, IRON, .15, skip='b')


def hood(K, w=66.0, d=24.0, kind=0):
    """[hood_three] door roof of the valley: 0 clay tiles on two sawn oak brackets, 1 slate on two bent irons, 2 zinc sheet on angle iron; origin on the wall in the middle, at the underside of the front edge"""
    if kind == 0:
        x = w / 2; r = 13.0; pane(K, (-x - 3, x + 3), (-d - 3, 3.2), (0, r + 3), (0, -.45, 1), 0, 1.6, b('tile'), PLANK, WOOD)
        if K.lod == 2: return
        n = 9 if K.lod == 0 else 0; [K.tube([(-x - 1 + (w + 2) * i / (n - 1), -d - 3.4, 1.4), (-x - 1 + (w + 2) * i / (n - 1), -d + 2.0, 3.8)], 1.7, b('ridge'), 6, (True, True)) for i in range(n)]; K.box(-x - 1, x + 1, -d + .4, -d + 3.6, -2.2, .8, WOOD, .4)
        for s in (-1, 1):
            k = K.at(s * (x - 5), 0, 0); k.box(-2.4, 2.4, -d + 1, .2, -2.2, 1.6, WOOD, .35, 'y', skip='b'); k.box(-2.4, 2.4, -3.6, .2, -22, 12, WOOD, .35, 'z', skip='b'); P = [(-3.4, -19), (-8.0, -13.5), (-10.5, -12.5), (-13, -8), (-d + 4, -5.0), (-d + 3, -2.0), (-3.4, -2.0)]      # sawn out in two swings
            [k.face([(t * 1.7, *q) for q in P], WOOD, (0, 1, 0), (t, 0, 0)) if False else [k.face([(t * 1.7, *P[-1]), (t * 1.7, *P[i]), (t * 1.7, *P[i + 1])], WOOD, (0, 0, 1), (t, 0, 0)) for i in range(len(P) - 2)] for t in (-1, 1)]; [k.face([(-1.7, *p), (1.7, *p), (1.7, *q), (-1.7, *q)], WOOD, (0, q[0] - p[0], q[1] - p[1]), (0, -1, -1.2)) for p, q in zip(P[:5], P[1:6])]
        return
    x = w / 2; r = 9.0 if kind == 1 else 6.0; pane(K, (-x, x), (-d, 1.2), (0, r), (0, -.35, 1), 0, 1.3 if kind == 1 else .7, b('slate') if kind == 1 else ZINC, PLANK if kind == 1 else ZINC, ZINC if kind == 1 else IRON)
    if K.lod == 2: return
    for s in (-1, 1):
        k = K.at(s * (x - 7), 0, 0)
        if kind == 1: P = [(0, -1.6, 7), (0, -d * .55, 3.0), (0, -d + 2.6, -.3), (0, -d + 1.6, -2.4), (0, -d + 4.2, -3.6), (0, -d * .5, -5.4), (0, -5.6, -11), (0, -2.0, -19), (0, -1.0, -21)]; k.tube(P, .9, IRON, 5, (True, True))
        else: k.box(-1.6, 1.6, -d + 1, -.2, -1.2, -.2, IRON, .1, 'y'); k.box(-1.6, 1.6, -1.2, .1, -20, 5, IRON, .1, 'z', skip='b'); k.tube([(0, -1, -18), (0, -d + 4, -1.2)], .8, IRON, 5)
        k.box(-1.9, 1.9, -1.3, .2, -21, -11, IRON, .15, 'z', skip='b')


def sign_body(K, body='plate', cell='sign_inn'):
    """[trade_sign] wrought arm with a scroll, under it the trade as a body: barrel, mortar, pretzel, horse shoe, shuttle; 'plate' = the painted board"""
    if body == 'plate': return sign_hang(K, cell)
    K.tube([(0, .5, 0), (0, -33, 0)], .85, IRON, 6, (False, True)); K.lod < 2 and (K.plate([(-1.8, -18), (1.8, -18), (1.8, 9), (-1.8, 9)], -.9, .2, IRON, .25), K.tube([(0, 0, 8), (0, -23, .6)], .45, IRON, 5))
    if K.lod == 0: K.tube([(0, -5 - math.cos(1.2 - 8.2 * i / 18) * 6.2 * (1 - .72 * i / 18), -7.6 + math.sin(1.2 - 8.2 * i / 18) * 6.2 * (1 - .72 * i / 18)) for i in range(19)], .42, IRON, 5, (True, True)); K.tube([(0, -33 - math.cos(2 * math.pi * i / 10) * 2.6 * (1 - .06 * i) + 2.6, math.sin(2 * math.pi * i / 10) * 2.6 * (1 - .06 * i)) for i in range(11)], .4, IRON, 5, (True, True))
    k = K.at(0, -21, 0); gold = f('brass'); [k.tube([(0, y, -.4), (0, y * .8, -5.6)], .3, IRON, 4) for y in (-5, 5)] if K.lod < 2 else None
    if body == 'barrel': q = k.at(0, 0, -11.6).at(0, 0, 0, pitch=90).at(0, 0, -8); q.lathe([(0, 0), (5.4, 0), (6.6, 4), (7.1, 8), (6.6, 12), (5.4, 16), (0, 16)], f('stave'), 14, grain='z'); K.lod < 2 and [q.lathe([(r_ - .1, z - .9), (r_ + .35, z - .9), (r_ + .35, z + .9), (r_ - .1, z + .9)], IRON, 14) for r_, z in ((5.9, 1.8), (6.85, 5.6), (6.85, 10.4), (5.9, 14.2))]
    elif body == 'mortar': k.at(0, 0, -21.5).lathe([(0, 0), (5.2, 0), (5.4, 1.4), (3.0, 3), (3.4, 5), (6.0, 11), (6.8, 15), (7.6, 15.6), (6.8, 16.4), (5.6, 15.6), (0, 12)], gold, 14); k.at(0, 3.0, -9.5, pitch=26).lathe([(0, -4), (1.6, -4), (1.1, 0), (1.0, 6), (1.8, 8), (0, 9)], gold, 8)
    elif body == 'pretzel':
        n = 34 if K.lod == 0 else 16; P = [(math.sin(3 * t) * .7, 8.6 * math.sin(t) * (1 - .30 * math.cos(2 * t)) if False else 9.0 * math.sin(t) * abs(math.cos(t * .5)) ** .3, -13.5 + 7.2 * math.cos(t)) for t in np.linspace(-2.75, 2.75, n)]; k.tube(P, [1.0 + 1.3 * math.cos(t / 2.75 * 1.5) for t in np.linspace(-2.75, 2.75, n)], gold, 8, (True, True)); [k.tube([(s * .9, s * 3.2, -20.0), (s * 1.3, -s * .8, -15.0), (s * 1.0, -s * 5.6, -9.4)], [1.4, 1.2, .8], gold, 7, (True, True)) for s in (-1, 1)]
    elif body == 'shoe': P = [(0, 7.4 * math.sin(t) * (1 - .16 * max(0, -math.cos(t))), -13.5 + 8.4 * -math.cos(t) * -1) for t in np.linspace(-2.6, 2.6, 18 if K.lod == 0 else 9)]; k.tube([(0, y, -27 - z) for _, y, z in P], 1.7, f('steel'), 5, (True, True), sm=False)
    else: k.at(0, 0, -11.5).at(0, 0, 0, pitch=90).at(0, 0, -13).lathe([(0, 0), (1.0, 2.5), (2.8, 7), (3.4, 13), (2.8, 19), (1.0, 23.5), (0, 26)], f('split'), 10); k.box(-1.8, 1.8, -6, 6, -8.4, -7.7, f('coal'), .1)


# ---------------------------------------------------------------- the rest of the stairs and their stores
def trodden(K, w, d, m):
    """[stair_treads] what boots and broom leave: the pale middle of the step laid bare, a hand of ash or sand on it; origin in the middle of the step on its top"""
    if K.lod: return
    g = K.g; n = 13; R = [(math.cos(a) * w / 2 * float(g.uniform(.74, 1.04)), math.sin(a) * d / 2 * float(g.uniform(.82, 1.0)), .32) for a in [2 * math.pi * i / n for i in range(n)]]; K.face(R, PLANK, (1, 0, 0), (0, 0, 1), u0=float(g.uniform(0, 160)))
    for i in range(3): c = float(g.uniform(-.3, .3)) * w, float(g.uniform(-.18, .18)) * d; r = float(g.uniform(.10, .2)) * w; q = min(r * .6, d * .3); K.face([(c[0] + math.cos(a) * r * float(g.uniform(.6, 1.1)), c[1] + math.sin(a) * q * float(g.uniform(.6, 1.0)), .44) for a in [2 * math.pi * j / 9 for j in range(9)]], m, (1, 0, 0), (0, 0, 1), u0=float(g.uniform(0, 160)))


def stormlamp(K):
    """[only one in town] storm lantern on a hook below the landing, not lit; origin at the hook"""
    if K.lod == 2: return
    K.tube([(0, 0, .5), (0, 0, -3.5)], .3, IRON, 4, (False, True)); k = K.at(0, 0, -17.5); k.lathe([(0, 0), (3.6, 0), (3.6, 2.6), (2.2, 3.4), (1.9, 4.2)], f('rust'), 10); k.lathe([(1.9, 4.2), (2.9, 6.4), (2.3, 9.0), (1.7, 9.8)], f('milkglass'), 10); k.lathe([(1.7, 9.8), (2.5, 10.4), (2.0, 11.8), (1.0, 12.2), (0, 12.4)], f('rust'), 10)
    if K.lod == 0: [k.tube([(s * 3.2, 0, 2.4), (s * 3.9, 0, 6), (s * 2.9, 0, 11), (s * 1.4, 0, 12)], .3, IRON, 5) for s in (-1, 1)]; k.tube([(-2.9, 0, 11), (-2.4, 0, 13.6), (0, 0, 14.6), (2.4, 0, 13.6), (2.9, 0, 11)], .2, IRON, 4)


def basket(K, r=8.5, h=11.0):
    """wood basket, half full [stair_N1]"""
    K.lathe([(0, 0), (r * .78, 0), (r * 1.0, h), (r * 1.08, h + .6), (r * .96, h + 1.2), (r * .74, 2.4), (0, 2.4)], f('burlap'), 12, grain='x')
    if K.lod == 0: K.tube([(-r, 0, h), (-r * .8, 0, h + 6), (0, 0, h + 9), (r * .8, 0, h + 6), (r, 0, h)], .7, f('bark'), 5, (True, True))
    if K.lod < 2: [billet(K.at(x, y, z, yaw=a), 11.0, r=2.8) for x, y, z, a in ((-5.5, -3, 5, 8), (-5, 2, 6, -14), (-5.5, -1, 9, 30))]


def bench_low(K, w=50.0):
    """bench for boots: a plank on two blocks, 16 high [stair_A_house]"""
    K.box(-w / 2, w / 2, -6.5, 6.5, 13.6, 16, PLANK, .5); [K.box(s * w * .36 - 3, s * w * .36 + 3, -5, 5, -1, 13.6, WOOD, .5, 'z', skip='du') for s in (-1, 1)]


def wheels(K):
    """a seized bicycle leaning on the other goods, tag on the bar [stair_B1]"""
    k = K.at(0, 0, 0, pitch=8); r = 11.6; n = 18 if K.lod == 0 else 9
    for x in (-15.5, 15.5):
        k.tube([(x + math.cos(2 * math.pi * i / n) * r, 0, r + .8 + math.sin(2 * math.pi * i / n) * r) for i in range(n + 1)], .85, f('coal'), 6)
        if K.lod == 0: [k.tube([(x, 0, r + .8), (x + math.cos(a) * r, 0, r + .8 + math.sin(a) * r)], .1, f('steel'), 3) for a in [2 * math.pi * i / 10 for i in range(10)]]; k.at(x, -1.2, r + .8).at(0, 0, 0, pitch=-90).lathe([(1.2, -2.4), (1.2, 0), (0, .2)], f('steel'), 8)
    if K.lod == 2: return
    z = r + .8; P = dict(b=(-15.5, 0, z), c=(-2.5, 0, z - .8), s=(-6.2, 0, z + 17), h=(10.2, 0, z + 16), l=(10.9, 0, z + 12.5), f=(15.5, 0, z)); [k.tube([P[a], P[c]], .75, f('lack'), 6, (True, True)) for a, c in ('bc', 'bs', 'cs', 'cl', 'sh', 'hl', 'lf')]
    k.tube([(9.6, 0, z + 16), (9.2, 0, z + 20)], .6, f('steel'), 6, (True, True)); k.tube([(6, -8, z + 19.5), (9.6, -6, z + 20.5), (9.6, 6, z + 20.5), (6, 8, z + 19.5)], .55, f('steel'), 6, (True, True)); k.at(-6.4, 0, z + 17.4).box(-5.5, 3.5, -2.2, 2.2, 0, 2.4, f('bark'), .8)
    if K.lod == 0: k.at(7.5, -5.6, z + 14, roll=12).box(-1.6, 1.6, -.1, .1, -3, 2.4, f('porcelain'), 0); k.tube([(-2.5, -1.4, z - .8), (-2.5, -1.4, z + 2.6)], .5, f('steel'), 5, (True, True)); k.at(-2.5, -1, z - .8).at(0, 0, 0, pitch=-90).lathe([(3.4, 0), (3.4, .4), (0, .5)], f('steel'), 12)


# ---------------------------------------------------------------- marks on the wall (sheet stain.py) and what the weather and the light company leave there
def mark(K, cell, w, h, flip=False, y=-.24):
    """one mark, flat on the wall's skin; origin at its lower middle. Water below a sill, a leak behind a pipe, rust below iron, a crack"""
    if K.lod == 2: return
    q = [(0, 0), (1, 0), (1, 1), (0, 1)]; m = ('s', cell); K.add([(-w / 2, y, 0), (w / 2, y, 0), (w / 2, y, h), (-w / 2, y, h)], [cuv(m, 1 - a if flip else a, b_) for a, b_ in q], m)


def hair(K, L, y=-.24):
    """hairline cracks: L = [([(x, z), ..], width of the strip at its start)]: a strip that follows the broken line and gets thinner to its end. The dark line in it is a quarter of the strip; too fine to be drawn from afar"""
    if K.lod: return
    for P, w in L:
        p = np.array(P, float); d = np.diff(p, axis=0); l = np.linalg.norm(d, axis=1); d /= l[:, None]; t = np.vstack([d[:1], d[:-1] + d[1:], d[-1:]]); t /= np.linalg.norm(t, axis=1)[:, None]; n = np.stack([-t[:, 1], t[:, 0]], 1); s = np.concatenate([[0], np.cumsum(l)]); W = w / 2 * (1 - .62 * s / s[-1]); a, b = p + n * W[:, None], p - n * W[:, None]; v = float(K.g.uniform(0, .4)); k = lambda q: min(1.0, v + q / 98.0 * .9)
        for i in range(len(d)):
            q = [(b[i], 1, s[i]), (b[i + 1], 1, s[i + 1]), (a[i + 1], 0, s[i + 1]), (a[i], 0, s[i])]; K.add([(c[0], y, c[1]) for c, _, _ in q], [cuv(('s', 'hair'), u, k(e)) for _, u, e in q], ('s', 'hair'))


def foot_mark(K, L, H=28.0):
    """splash zone along the foot of a wall. L: [(x0, x1, ground at x0, ground at x1, bottom at x0 or None, top or None, skin y, u0)]: one field each, bottom and top cut it where the plinth ends"""
    m = ('s', 'splash')
    for x0, x1, g0, g1, lo, hi, y, u in L if K.lod < 2 else ():
        z = [g0 - .5 if lo is None else lo, g1 - .5 if lo is None else lo, g1 + H if hi is None else hi, g0 + H if hi is None else hi]; g = (g0, g1, g1, g0); X = (x0, x1, x1, x0); K.add([(a, y - .26, c) for a, c in zip(X, z)], [cuv(m, (a + u) / 96.0, min(1, max(0, (c - e + .5) / (H + .5)))) for a, c, e in zip(X, z, g)], m)


def lead(K, P, clip=34.0):
    """lead-covered cable on the wall with its clips: P = [(x, y of the skin, z)] ; both ends sit in something: a box, a lamp, the porcelain tube through the wall"""
    if K.lod == 2: return
    q = [(x, y - .75, z) for x, y, z in P]; K.tube(q, .5 if K.lod == 0 else .7, STEEL, 5, (True, True), sm=K.lod == 0)
    if K.lod: return
    for a, b_ in zip(q, q[1:]):
        a, b_ = np.array(a), np.array(b_); d = b_ - a; l = np.linalg.norm(d)
        for i in range(1, int(l // clip) + 1):
            c = a + d * i / (int(l // clip) + 1); s = (1.5, .5) if abs(d[2]) > abs(d[0]) else (.5, 1.5); K.box(c[0] - s[0], c[0] + s[0], c[1] - .7, c[1] + .7, c[2] - s[1], c[2] + s[1], IRON, 0, skip='b')


def inlet(K):
    """junction box of black iron with the porcelain tube that goes through the wall; origin in its middle"""
    if K.lod == 2: return
    K.box(-3, 3, -2.6, 0, -3.4, 3.4, IRON, .4, skip='b')
    if K.lod == 0: K.tube([(0, -2, 3.2), (0, -1.9, 5.4), (0, .3, 7.0)], 1.0, f('porcelain'), 7, (True, False)); K.box(-1.0, 1.0, -3.1, -2.6, -1.0, 1.0, f('brass'), .1, skip='b')


def drips(K, w, n=7, l=12.0, y=0.0):
    """icicles along a horizontal edge: w wide, long and short ones, never two of one length together"""
    if K.lod: return
    g = K.g; [K.tube([(x, y, .3), (x + float(g.uniform(-.2, .2)), y, -q * .5), (x, y, -q)], [r, r * .55, .05], ICE, 5) for x, q, r in ((-w / 2 + w * (i + float(g.uniform(.2, .8))) / n, l * float(g.uniform(.25, 1.0)), float(g.uniform(.45, .9))) for i in range(n))]


TOWN = dict(stormlamp=lambda K: stormlamp(K.at(0, -10, 40)), leads=lambda K: (lead(K, [(0, 0, 0), (0, 0, 40), (60, 0, 40)]), inlet(K.at(60, 0, 40))), broken=lambda K: pipe(K, [(180, 0), (0, 0)], (0, -20, 200), 'broken'), endstack=lambda K: logs(K, 60, 30, 60, 3, False, False, lambda u: 50 - u * .6), hatch=hatch, brace=lambda K: brace(K.at(0, -8, 40)), pad=pad, block=block, slats=slats, carboy=carboy, sledge=sledge, gate=lambda K: gate(K.at(0, -10, 0), open_=20), cases=cases, ashcan=lambda K: ashcan(K.at(0, -12, 0), papers=True), coke=coke, scuttle=lambda K: scuttle(K.at(0, -10, 0)), boiler=lambda K: boiler(K.at(0, 0, 74)), clogs=lambda K: clogs(K.at(0, -10, 0)),
            pots=lambda K: pots(K.at(0, -10, 0)), roots=lambda K: roots(K.at(0, -12, 0)), paddle=lambda K: paddle(K.at(0, -4, 0)), icepole=lambda K: icepole(K.at(0, 0, 60)), trolley=trolley, folded=lambda K: folded(K.at(0, -10, 0)), scar=lambda K: scar(K.at(0, 0, 44)), spall=lambda K: spall(K.at(0, 0, 30), 6), rubble=rubble, boards0=lambda K: boards(K.at(0, 0, 60), kind=0), boards2=lambda K: boards(K.at(0, 0, 60), kind=2),
            shut0=lambda K: shut_door(K, kind=0), shut1=lambda K: shut_door(K, kind=1), shut2=lambda K: shut_door(K, kind=2), guard_=lambda K: snow_guard(K.at(0, -4, 60), 110, 2), oven=oven_wall, pilasters=pilasters, corbel=lambda K: corbel(K.at(0, 0, 60)), strut=lambda K: strut(K.at(0, 0, 80)), height=lambda K: board_height(K.at(0, -10, 80)), bell_=lambda K: night_bell(K.at(0, 0, 50)), lath=lath_sign, yarn=lambda K: yarn(K.at(0, 0, 60)),
            parcels=lambda K: parcels(K.at(0, 0, 40)), case_=lambda K: case_(K.at(0, 0, 50)), sweep=lambda K: ladder_boards(K, 80),
            splash=lambda K: splash(K.at(0, -12, 0)), sill0=lambda K: window_sill(K.at(0, 0, 44)), sill1=lambda K: window_sill(K.at(0, 0, 44), 46, 4, 1), shutter0=lambda K: shutter(K.at(0, 0, 44)), shutter1=lambda K: shutter(K.at(0, 0, 44), 20, 50, 1, 5.0), hood0=lambda K: hood(K.at(0, 0, 100)), hood1=lambda K: hood(K.at(0, 0, 100), kind=1), hood2=lambda K: hood(K.at(0, 0, 100), kind=2),
            sbarrel=lambda K: sign_body(K.at(0, 0, 100), 'barrel'), smortar=lambda K: sign_body(K.at(0, 0, 100), 'mortar'), spretzel=lambda K: sign_body(K.at(0, 0, 100), 'pretzel'), sshoe=lambda K: sign_body(K.at(0, 0, 100), 'shoe'), sshuttle=lambda K: sign_body(K.at(0, 0, 100), 'shuttle'), trodden=lambda K: trodden(K.at(0, -10, 0), 40, 13, f('split')), basket=lambda K: basket(K.at(0, -12, 0)), bench_low=lambda K: bench_low(K.at(0, -10, 0)), wheels=lambda K: wheels(K.at(0, -10, 0)))
