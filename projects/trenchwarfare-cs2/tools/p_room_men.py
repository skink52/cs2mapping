"""Third part of p_room.py: what the men brought into the briefing room (packs, straw beds, blankets, papers) and its stores (cases, shelves, bunks, barrel, reel, stretcher, filled sacks). AI-generated (Claude) for skink52."""
import math
import numpy as np
import geo, tw_kit as T, tw_gunkit as G, tw_gunmat as M, p_trenchkit_new as N
from noise import fbm, smoothstep
from p_room import surf, disc, loft, strap, bend, superell, nails, rx, ry, rz, INK, PALE, G3, GR
from p_room_furn import spec, tag
ring = lambda f, n=15: [f(a) for a in np.linspace(0, 2 * math.pi, n)]
sq = lambda q: np.sign(q - .5) * (1 - (1 - np.abs(2 * q - 1)) ** 1.6)          # 0..1 -> -1..1, points gathered at the rim


def flat_band(k, p, w, mat, up, t=.05, **kw): k.pipe(p, w, mat, sec=[(-t, -w / 2), (t, -w / 2), (t, w / 2), (-t, w / 2)], up=up, **kw)


def buckle(k, p, mat, w=.7, R=None):
    with k.at(p, R): k.pipe([(-w, 0, -.55), (w, 0, -.55), (w, 0, .55), (-w, 0, .55), (-w, 0, -.55)], .1, mat, n=5, steps=1, caps=False, upto=1)


# ---------------------------------------------------------------- packs and beds
def roll(k, a, b, r, mat, seed=0, n=16):
    """rolled blanket from a to b, a little slack, its layers showing at the ends"""
    a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); t = np.linspace(0, 4.6 * math.pi, 34)[4:]
    with k.at(a, geo.look_frame(b - a)):
        f = lambda u, v: np.stack([L * v, (1 + .05 * np.sin(v * 11 + seed)) * r * np.cos(2 * np.pi * u), (1 + .05 * np.sin(v * 9 + 2 + seed)) * r * np.sin(2 * np.pi * u)], 1)
        with k.use(smear=.3, seed=seed): surf(k, f, n, 8, mat, closed=True, upto=3, lo=(5, 1), flip=True)
        for x, s in ((.05, -1), (L - .05, 1)):
            with k.at((x, 0, 0), None if s > 0 else rz(180)): k.turn([(0, r * .97), (.1, r * .8), (.02, 0)], mat, 14, axis='x', upto=3); k.pipe([(.1, r * .93 * q / t[-1] * math.cos(q), r * .93 * q / t[-1] * math.sin(q)) for q in t], .13, mat, n=4, steps=1, upto=0)


def body_gb(k):
    """large pack of the 1908 equipment: square khaki webbing, flap with two straps and brass tips, blanket rolled on top"""
    w, d, h = 7.0, 2.9, 12.6
    def cr(V): b = np.clip(V[:, 2] / h, 0, 1); return V + np.column_stack([.22 * np.sin(V[:, 2] * .55 + 1) * b, .32 * fbm(V[:, 0] * .22, V[:, 2] * .22, V[:, 1] * .1, 3, seed=701) * np.sign(V[:, 1] + .01), .12 * np.sin(V[:, 0] * .8)])
    def flap(u, v, o=0.0):
        s = v * 13.2; q = np.abs(2 * u - 1); x = (2 * u - 1) * w * (1.005 - .02 * v); th = .16 - o; y0 = d * 1.14; dd = 2 * d * .85
        z = np.where(s < dd, h + th + .28 * np.sin(np.pi * np.clip(s / dd, 0, 1)), h + th - (s - dd) - .1); y = np.where(s < dd, d * .75 - s * (d * .75 + y0 + th) / dd, -y0 - th - .28 * np.sin((s - dd) * .36))
        return np.stack([x, y * (1 - .10 * q ** 8), z - .45 * q ** 8 * np.clip(1.3 - v, 0, 1)], 1)
    sec = lambda f, g=1.0: superell(w * g, d * f, 5.0, 44); at = lambda u, v: flap(np.array([float(u)]), np.array([float(v)]))[0]
    with bend(k, cr):
        S = [(0, sec(.72, .94)), (.3, sec(.93, .985))] + [(z, sec(1 + .13 * math.sin(z / h * math.pi), 1 + .012 * math.sin(z))) for z in (2, 4, 6, 8, 10)] + [(11.6, sec(.97)), (h - .25, sec(.80, .97)), (h, sec(.5, .93))]
        with k.use(mud=2.2, smear=.3): loft(k, S, 'khcloth', sa=60, keep=[0, 1, 3, 5, 7, 9])
        with k.use(smear=.3): surf(k, flap, 18, 16, 'khcloth', flip=True, upto=3, lo=(3, 4)); surf(k, lambda u, v: flap(u, v, .14), 12, 10, 'khcloth', upto=0); k.pipe([at(q, .995) + [0, -.04, .06] for q in np.linspace(.01, .99, 13)], .1, 'khcloth', n=5, steps=1, upto=1)
        for s in (-1, 1): k.pipe([at(.5 + .497 * s, q) for q in np.linspace(.02, .98, 14)], .09, 'khcloth', n=5, steps=1, upto=1)
    for x in (-3.6, 3.6):
        N.band(k, [(x, d * .9, 3.0), (x, d * 1.15 + .15, 6), (x, d + .2, 11.3), (x, d * .62, h + .55), (x, -d * .62, h + .55), (x, -d - .75, 11.4), (x, -d * 1.14 - .75, 8), (x, -d * 1.13 - .62, 5), (x, -d * 1.05 - .5, 2.3)], 1.0, .12, 'webk', steps=3, upto=2)
        buckle(k, (x, -d * 1.13 - .74, 5.6), 'brass'); k.box(x - .52, -d * 1.05 - .72, 2.0, x + .52, -d * 1.05 - .5, 2.7, 'brass', bev=.03, axis='x', upto=1)
        N.band(k, ring(lambda a: (x, math.cos(a) * 2.52, h + 2.72 + math.sin(a) * 2.52)), .8, .1, 'webk', steps=1, upto=2)
    for s in (-1, 1): strap(k, [(s * 6.6, d * .8, 10.8), (s * 7.4, d + .6, 9.5), (s * 7.7, d + 1.0, 5), (s * 7.1, d + .5, 1.0), (s * 6.4, d * .7, .6)], 1.9, .12, 'webk', up=(.3, 1, 0), steps=4, upto=2)
    roll(k, (-8.6, .1, h + 2.75), (8.6, -.1, h + 2.7), 2.35, 'wool_gb', 1)


def body_de(k):
    """Tornister 95: box pack faced with cow hide, hair on, leather straps; the grey blanket goes round it as a horseshoe, the black mess kettle rides on the flap"""
    w, d, h = 6.4, 2.5, 12.2; R = 1.95; dd = 2 * d + .4
    def fl(u, v, o=0.0):
        s = v * 16.2; q = np.abs(2 * u - 1); th = .30 - o; c = np.clip(q - .8, 0, 1) * 5; x = (2 * u - 1) * (w + .22) * (1 + .01 * np.sin(v * 7))
        y = np.where(s < dd, d - s * (2 * d + th) / dd, -d - th - .5 * np.sin(np.clip((s - dd) / 11, 0, 1) * np.pi) * (1 - q ** 4)); z = np.where(s < dd, h + th + .15 * np.sin(np.pi * np.clip(s / dd, 0, 1)), h + th - (s - dd))
        return np.stack([x, y + .25 * c ** 2 * (s >= dd), z - .3 * c ** 2 * (s < dd)], 1)
    at = lambda u, v: fl(np.array([float(u)]), np.array([float(v)]))[0]
    with k.use(mud=2.0, smear=.25): k.box(-w, -d, 0, w, d, h, 'gcloth', bev=.45, axis='x')
    with k.use(smear=.2): surf(k, fl, 16, 18, 'cow', flip=True, upto=3, lo=(3, 4)); surf(k, lambda u, v: fl(u, v, .22), 10, 10, 'leather', upto=0)
    for s in (0, 1): k.pipe([at(s, q) for q in np.linspace(.02, .995, 16)], .15, 'leather', n=5, steps=1, upto=1)
    k.pipe([at(q, .997) for q in np.linspace(0, 1, 9)], .15, 'leather', n=5, steps=1, upto=1)
    for x in (-3.9, 3.9): strap(k, [(x, -d - .75, 3.2), (x, -d - .7, 1.2), (x, -d - .35, .2), (x, -d + .4, .0)], .9, .13, 'leather', up=(0, -1, .1), steps=3, upto=2); buckle(k, (x, -d - .85, 2.6), 'steel', .62)
    p = [(-w - R - .1, 0, 1.95), (-w - R - .1, 0, 5), (-w - R - .05, 0, h - 1.0), (-w - .7, 0, h + 1.6), (-w + 1.8, 0, h + R + .35), (0, 0, h + R + .45), (w - 1.8, 0, h + R + .35), (w + .7, 0, h + 1.6), (w + R + .05, 0, h - 1.0), (w + R + .1, 0, 5), (w + R + .1, 0, 1.95)]
    with k.use(smear=.3, seed=4), bend(k, lambda V: V + (.12 * np.sin(V[:, 2] * 1.1) + .1 * np.sin(V[:, 0] * 1.3))[:, None] * np.array([.4, 1, .3])): k.pipe(p, R, 'wool_de', n=16, steps=5, scale=(.93, 1, 1.02, .97, 1, 1.02, 1, .97, 1.02, 1, .93))
    for x in (-w - R - .1, w + R + .1): flat_band(k, ring(lambda a: (x + 2.12 * math.cos(a), 2.12 * math.sin(a), 6.2)), .7, 'leather', (0, 0, 1), steps=1, upto=2)
    for x in (-2.6, 2.6): flat_band(k, ring(lambda a: (x, 2.12 * math.cos(a), h + R + .42 + 2.12 * math.sin(a))), .7, 'leather', (1, 0, 0), steps=1, upto=2)
    with k.at((0, -d - 1.95, 4.0)):
        o = np.array(superell(2.9, 1.35, 3.2, 28)); o[:, 1] -= .35 * (o[:, 0] / 2.9) ** 2
        with k.use(wear=1.3): loft(k, [(0, o * .94), (.2, o), (4.3, o * 1.01), (4.35, o * 1.06), (4.6, o * 1.07), (4.7, o * 1.02), (6.1, o * 1.0), (6.35, o * .92)], 'cook', upto=3)
        strap(k, [(0, 1.2, 6.55), (0, -1.2, 6.55), (0, -1.65, 5.6), (0, -1.6, .8), (0, -1.2, -.12), (0, 1.0, -.1)], .8, .1, 'leather', up=(0, -.6, .8), steps=3, upto=2)
    for s in (-1, 1): strap(k, [(s * 2.4, d + .1, 11), (s * 3.2, d + .9, 9), (s * 4.6, d + 1.1, 4.5), (s * 5.4, d + .3, .9)], 1.5, .13, 'leather', up=(.2, 1, 0), steps=4, upto=2)


BODY = {'gb': body_gb, 'de': body_de}
def pack(g, lie=False):
    def b(k):
        if not lie: return BODY[g](k)
        with k.at((0, -7.3, 3.9 if g == 'gb' else 3.75), rx(-90)): BODY[g](k)          # on its back, flap up
    return b


def bed(g, seed, L=70.0, W=26.0):
    """straw bed on the floor: striped sack, slept in, straw at its slit, the blanket thrown back, the pack for a pillow (head at -x)"""
    H = 5.4; rs = np.random.RandomState(seed); o1, o2 = rs.uniform(0, 9, 2); wm = 'wool_' + g; x0, x1 = -6.0, L / 2 - 3
    def top(x, y):
        e = np.clip(1 - (np.abs(x) / (L / 2)) ** 7, 0, 1) ** .45 * np.clip(1 - (np.abs(y) / (W / 2)) ** 5, 0, 1) ** .45
        return H * e * (.92 - .26 * np.exp(-((y - 1) / 6.5) ** 2) + .30 * fbm(x * .075 + o1, y * .10 + o2, 0 * x, 3, seed=seed) + .10 * fbm(x * .3, y * .3, 0 * x + o1, 2, seed=seed + 1))
    def sack(u, v): x, y = sq(u) * L / 2, sq(v) * W / 2; return np.stack([x * (1 + .012 * np.sin(y * .8 + o1)), y * (1 + .03 * np.sin(x * .21 + o2)), np.maximum(top(x, y), .02)], 1)
    def bl(u, v):
        x = x0 + (x1 - x0) * u + 1.8 * np.sin(v * 4 + o1) * (1 - u); s = (v - .5) * (W + 7); y = np.clip(s, -W / 2 - .5, W / 2 + .5); a = np.clip(np.abs(s) - W / 2 - .3, 0, 9)
        f = 1.3 * np.clip(fbm(x * .11 + o2, s * .16, 0 * x, 3, seed=seed + 5) + .25, 0, 1) + .35 * np.clip(np.sin(x * .35 + s * .22 + o1), 0, 1); z = top(np.clip(x, -L / 2 + 3, L / 2 - 3), np.clip(y, -W / 2 + 2, W / 2 - 2)) + .45 + f - a * 1.6
        return np.stack([x, y + np.sign(s) * a * .55, np.maximum(z, .18)], 1)
    def fold(u, v):         # the top end turned back on itself: a soft loop at its edge
        t = u * 11 / (x1 - x0); p = bl(np.clip(t, 0, 1), v); q = np.clip(u / .18, 0, 1); p[:, 2] += .25 + .95 * np.sin(np.pi / 2 * q) * (1 - .45 * u); p[:, 0] -= .7 * np.sin(np.pi * q) * (u < .18); return p
    def b(k):
        with k.use(mud=1.0, smear=.35, seed=seed): surf(k, sack, 40, 22, 'tick', upto=3, lo=(10, 6))
        rim = [(t, 0) for t in np.linspace(0, 1, 13)] + [(1, t) for t in np.linspace(0, 1, 7)[1:]] + [(t, 1) for t in np.linspace(1, 0, 13)[1:]] + [(0, t) for t in np.linspace(1, 0, 7)[1:]]
        k.pipe([sack(np.array([float(u)]), np.array([float(v)]))[0] + [0, 0, .1] for u, v in rim], .16, 'tick', n=5, steps=1, caps=False, upto=0); n0 = len(k.charts)
        with k.use(smear=.25, seed=seed + 2): surf(k, bl, 34, 26, wm, upto=3, lo=(9, 7))
        tag(k, n0, ('wool',))
        with k.use(smear=.2, seed=seed + 3): surf(k, fold, 14, 26, wm, upto=2, lo=(3, 6))
        with k.at((-L / 2 + 10.5, rs.uniform(-1, 1), 2.6), rz(90 + rs.uniform(-7, 7)) @ rx(-5)): pack(g, True)(k)
        for i in range(46):
            a = rs.uniform(0, 2 * np.pi); c = np.array([L / 2 + rs.uniform(-1, 5), rs.uniform(-9, 9), .15]) if i % 3 else np.array([rs.uniform(-L / 2, L / 2), rs.choice((-1, 1)) * (W / 2 + rs.uniform(0, 3)), .12]); q = np.array([math.cos(a), math.sin(a), .02]) * rs.uniform(1.6, 3.6)
            with k.inst('st'): k.pipe([c - q, c, c + q + [0, 0, .1]], .09, 'straw', n=3, steps=1, caps=False, upto=1)
    return b


def soft_slab(k, L, W, H, mat, seed=0, c=(0, 0, 0), nu=24, nv=14, lump_=.16, upto=3, pu=14, pv=10):
    """a folded or stuffed piece of cloth: flat top, rounded rim down to its foot"""
    def f(u, v): x, y = sq(u), sq(v); q = np.clip(1 - np.abs(x) ** pu, 0, 1) ** .5 * np.clip(1 - np.abs(y) ** pv, 0, 1) ** .5; return np.stack([c[0] + x * L / 2, c[1] + y * W / 2, c[2] + H * q * (1 - lump_ * .5 + lump_ * fbm(x * 2.2, y * 1.4, 0 * x + seed, 3, seed=711 + seed))], 1)
    with k.use(seed=seed, smear=.15): surf(k, f, nu, nv, mat, upto=upto, lo=(4, 3))


def blanket(k):
    """an army blanket folded in three, 40 x 19"""
    n0 = len(k.charts)
    for i in range(3): soft_slab(k, 40 - .5 * i, 19 - .4 * i, 1.35, 'wool_de', i, (.3 * math.sin(i * 2), .25 * math.cos(i * 3), i * .95), upto=3 if i == 2 else 2)
    tag(k, n0, ('wool',))


def small_pics():
    """the staff table's pictures at the size they get in the atlas: a sampled big picture would break its thin lines into dots"""
    from PIL import Image
    f = lambda a, w: np.asarray(Image.fromarray((np.clip(np.asarray(a), 0, 1) * 255).astype(np.uint8)).resize((w, max(8, round(w * a.shape[0] / a.shape[1]))), Image.LANCZOS), np.float32) / 255
    P = N.table_pics(); return [f(P[0], 600)] + [f(P[1], 240), f(P[2], 90)] + P[3:]


def papers(k):
    """what lies on a staff table: trench map with a curl, message pads, loose sheets, pencil, boxwood scale, a tin lid for the ends"""
    def sheet(u, v): x, y = (2 * u - 1) * 15, (2 * v - 1) * 9.6; c = np.clip(np.abs(2 * u - 1) + np.abs(2 * v - 1) - 1.74, 0, 1); f = .05 * np.exp(-np.abs(x) ** 2 / .2) + .04 * np.exp(-(np.abs(y) - 3.2) ** 2 / .2); return np.stack([x - .7 * c * np.sign(x), y, .06 + f + np.where(u > .5, 5.5, 1.2) * c ** 1.6], 1)
    with k.at((-3, 0, 0), rz(3)), k.use(td=3.0): N.mapsheet(k, sheet)
    with k.at((13.5, -4.8, .05), rz(-9)): k.box(-2.6, -3.6, 0, 2.6, 3.6, .35, 'card', bev=.03, axis='z', upto=2); k.box(-2.5, -3.5, .35, 2.5, 3.5, .40, 'rule', bev=0, axis='z', upto=1, fx=('img', 2))
    for i, (x, y, a) in enumerate(((14.5, 4.6, 14), (12.6, 5.6, -22))):
        with k.at((x, y, .05 + .06 * i), rz(a)): k.box(-3.1, -4.1, 0, 3.1, 4.1, .05, 'rule', bev=0, axis='z', upto=1, fx=('img', 2))
    with k.at((1.5, -5.2, .22), rz(-12)): k.box(-6.0, -.62, 0, 6.0, .62, .16, 'rule', bev=.03, axis='z', upto=1, fx=('img', 1))
    with k.at((-8, 3.5, .30), rz(28)): k.ext(G.ring(.16, 6), -3.4, 2.7, 'red', 'x', bev=0, upto=1); k.turn([(2.7, .15), (3.4, .03), (3.4, 0)], 'ash', 6, axis='x', upto=0)
    with k.at((-11.5, -5.5, .1)): k.turn([(0, 0), (0, 1.5), (.25, 1.55), (.3, 1.4), (.18, 1.3), (.18, 0)], 'tin', 16, axis='z', upto=2)


def stretcher(k):
    """ambulance stretcher, 92 x 24: ash poles with grips, sagging canvas laced to them, iron runners, spreaders, slings coiled on it"""
    for s in (-1, 1):
        with k.use(gx=1, seed=3 + s, hand=.7), k.at((0, s * 11, 4.3)): k.turn([(-46, 0), (-46, .75), (-45.6, .95), (-39, .95), (-38, .8), (-37, 1.05), (37, 1.05), (38, .8), (39, .95), (45.6, .95), (46, .75), (46, 0)], 'ash', 10, axis='x')
        for x in (-28, 28): flat_band(k, [(x - 3, s * 11, 3.4), (x - 2.4, s * 11, .6), (x - 1.6, s * 11, .12), (x + 1.6, s * 11, .12), (x + 2.4, s * 11, .6), (x + 3, s * 11, 3.4)], .9, 'iron', (0, 1, 0), t=.12, steps=3, upto=2)
        k.pipe([(x, s * (10.6 if i % 2 else 11.4), 5.35) for i, x in enumerate(np.linspace(-34, 34, 41))], .1, 'cord', n=4, steps=1, upto=0)
    for x in (-31, 31): k.box(x - .5, -10.6, 2.7, x + .5, 10.6, 3.1, 'iron', bev=.08, axis='y', upto=2)
    def f(u, v): x, a = (2 * u - 1) * 36, 2 * v - 1; w = 1 - a * a; return np.stack([x + .3 * np.sin(a * 9), a * 11.6, 5.38 - w * (1.7 + .5 * np.sin(x * .09)) * np.clip((36 - np.abs(x)) / 9 + .5, 0, 1) + .12 * np.sin(x * .5 + a * 6) * w], 1)
    with k.use(smear=.4, seed=6): surf(k, f, 26, 14, 'linen', upto=3, lo=(5, 4)); surf(k, lambda u, v: f(u, v) - [0, 0, .12], 26, 14, 'linen', flip=True, upto=2, lo=(5, 4))
    for i in range(3):
        with k.at((-27 + .3 * i, 5.8, 4.7 + .32 * i), rz(18 * i)): k.pipe([(2.6 * math.cos(a), 1.7 * math.sin(a), 0) for a in np.linspace(0, 2 * math.pi, 15)], 1.4, 'webk', sec=[(-.09, -.7), (.09, -.7), (.09, .7), (-.09, .7)], up=(0, 0, 1), steps=1, caps=False, upto=2)


# ---------------------------------------------------------------- stores
def crate(w, d, h, mat, seed, bands=True):
    """packing case of tongued boards: battens, screwed lid, rope handles in cleats, steel bands"""
    def b(k):
        g = np.random.RandomState(seed); t = .8; hz = h * .56; y = min(3.4, d / 2 - 4)
        for s in (-1, 1):
            for i in range(2):
                z0, z1 = .3 + i * (h - 1.5) / 2 + .03, .3 + (i + 1) * (h - 1.5) / 2 - .03
                with k.use(gx=1, seed=seed + i + s, tone=g.uniform(-.2, .2), mud=2): k.box(-w / 2, s * (d / 2 - t), z0, w / 2, s * d / 2, z1, mat, bev=.09, axis='x')
                with k.use(gx=0, gy=1, seed=seed + 4 + i + s, tone=g.uniform(-.2, .2), mud=2): k.box(s * (w / 2 - t), -d / 2 + t, z0, s * (w / 2 - .02), d / 2 - t, z1, mat, bev=.07, axis='y')
            for q in (-1, 1):
                with k.use(gx=0, gz=1, seed=seed + 8 + s, mud=2): k.box(s * w / 2, q * (d / 2 - .1), .1, s * (w / 2 + .75), q * (d / 2 - 2.6), h - 1.25, mat, bev=.12, axis='z')
            with k.use(gx=0, gy=1, seed=seed + 12 + s): k.box(s * w / 2, -d / 2 + 2.7, hz, s * (w / 2 + 1.0), d / 2 - 2.7, hz + 2.0, mat, bev=.14, axis='y')
            x = s * (w / 2 + .6)
            with k.inst('rope'), k.use(smear=.4): k.pipe([(x, -y, hz - .1), (x + s * .5, -y, hz - 1.1), (x + s * .75, -y * .55, hz - 2.6), (x + s * .8, 0, hz - 3.0), (x + s * .75, y * .55, hz - 2.6), (x + s * .5, y, hz - 1.1), (x, y, hz - .1)], .34, 'rope', n=7, steps=4, upto=2)
            for q in (-y, y): k.turn([(hz + 2.0, .55), (hz + 2.5, .5), (hz + 2.75, .25), (hz + 2.75, 0)], 'rope', 8, axis='z', c=(x, q, 0), upto=1, share='knot')
            nails(k, [(s * (w / 2 + .75), q * (d / 2 - 1.35), z) for q in (-1, 1) for z in (1.6, h * .42, h - 2.6)], (s, 0, 0), r=.17)
        for i in range(3):
            with k.use(gx=1, seed=seed + 20 + i, tone=g.uniform(-.2, .25), smear=.25): k.box(-w / 2 - .3, -d / 2 - .15 + i * (d + .3) / 3 + .03, h - 1.2, w / 2 + .3, -d / 2 - .15 + (i + 1) * (d + .3) / 3 - .03, h - .35, mat, bev=.1, axis='x')
        for x in (-w * .33, w * .33):
            with k.use(gx=0, gy=1, seed=seed + 26 + int(x > 0), smear=.2): k.box(x - 1.3, -d / 2 + .3, h - .35, x + 1.3, d / 2 - .3, h, mat, bev=.1, axis='y')
            nails(k, [(x + dx, q, h) for q in (-d * .38, -d * .12, d * .12, d * .38) for dx in (-.6, .6)], (0, 0, 1), r=.16)
        for x in (-w * .20, w * .20) if bands else ():
            with k.use(rust=1.2): flat_band(k, [(x, -d / 2 - .06, .1), (x, -d / 2 - .2, h - .4), (x, -d / 2 + .1, h - .28), (x, d / 2 - .1, h - .28), (x, d / 2 + .2, h - .4), (x, d / 2 + .06, .1)], .75, 'steel', (1, 0, 0), steps=1, upto=2)
        with k.use(gx=1, td=.3): k.box(-w / 2 + .5, -d / 2 + .5, .05, w / 2 - .5, d / 2 - .5, .45, mat, bev=.05, axis='x', caps=(2, 2))
    return b


def stencil(w, d, h, lines, hs, col=INK): q = w * .60; return [M.mark((s * -q / 2, s * -(d / 2 + .02), h * .16), (s * q, 0, 0), (0, 0, h * .66), lines, hs, col, t=.14) for s in (-1, 1)]


def barrel(k):
    """water barrel, 21 x 30: twenty bellied staves with their joints, iron hoops with rivets, sunk head with bung and a tin mug on it"""
    n = 20; H = 30.0; R = lambda z: 8.4 + 2.1 * (1 - ((z - H / 2) / (H / 2)) ** 2); zs = np.linspace(0, H, 9); da = math.pi / n * .965
    for i in range(n):
        a = 2 * math.pi * i / n; c = np.array([math.cos(a), math.sin(a), 0]); e = np.array([-math.sin(a), math.cos(a), 0]); j = .10 * math.sin(i * 7.3)
        def st(u, v): z = H * v + .12 * math.sin(i * 3.1); r = R(z) + j; t = (2 * u - 1) * da; rr = r - .22 * np.clip(np.abs(2 * u - 1) - .86, 0, 1) / .14; return c * (rr * np.cos(t))[:, None] + e * (rr * np.sin(t))[:, None] + np.stack([0 * z, 0 * z, z], 1)
        with k.use(gx=0, gz=1, seed=i % 7 + 2, tone=.35 * math.sin(i * 2.3), mud=4), k.inst('stave%d' % (i % 7)): surf(k, st, 3, 8, 'oak', upto=3, lo=(1, 2), sa=45)
    for z in (2.0, 7.2, 22.8, 28.0):
        r0, r1 = R(z - .8) + .14, R(z + .8) + .14
        with k.use(rust=1.2): k.turn([(z - .8, r0 - .2), (z - .8, r0 + .08), (z + .8, r1 + .08), (z + .8, r1 - .2)], 'iron', 26, axis='z')
        a = z * 1.7; k.bolts([((r0 + .1) * math.cos(a + t), (r0 + .1) * math.sin(a + t), z) for t in (-.06, .06)], (math.cos(a), math.sin(a), 0), r=.3, h=.14, mat='iron', kind='rivet')
    k.turn([(.6, R(.6) - .45)] + [(z, R(z) - .45) for z in np.linspace(4, H - 4, 5)] + [(H - .4, R(H - .4) - .45)], 'oak', 20, axis='z')      # behind the joints
    k.turn([(H + .1, R(H) - .02), (H + .1, R(H) - 1.0), (H - 1.6, R(H) - 1.0)], 'oak', 26, axis='z')
    for i in range(5):
        w = 2 * 7.45 / 5; y0, y1 = -7.45 + i * w, -7.45 + (i + 1) * w; q = np.linspace(y0 + .05, y1 - .05, 5); X = np.sqrt(np.maximum(7.45 ** 2 - q ** 2, .2))
        with k.use(gx=1, seed=30 + i, tone=.25 * math.sin(i * 4), smear=.25): k.ext([(x, y) for x, y in zip(X, q)] + [(-x, y) for x, y in zip(X[::-1], q[::-1])], H - 2.4, H - 1.5, 'oak', 'z', bev=.08)
    k.turn([(H - 1.5, .9), (H - .7, .8), (H - .6, .6), (H - .6, 0)], 'ash', 12, axis='z', c=(3.6, 2.2, 0), upto=2)
    with k.at((-2.6, -1.6, H - 1.5), rz(40)): N.mug(k)


def reel(k):
    """drum of field cable on its stand, 34 x 19 x 24: ply discs with iron rims, the layers of cable, crank, trestle of sawn timber"""
    R = 9.6; zc = 13.2
    with k.at((0, 0, zc)):
        for s in (-1, 1):
            with k.use(gx=1, seed=5 + s, wear=1.2): k.turn([(s * 6.2, 1.2), (s * 6.2, R), (s * 7.1, R), (s * 7.1, 1.2)][::s], 'pwood', 30, axis='y')
            k.torus(R, .28, 'iron', axis='y', c=(0, s * 6.65, 0), n=30, m=6, upto=2)
            for i in range(6): a = i * math.pi / 3 + .3; k.bolt((7.4 * math.cos(a), s * 7.1, 7.4 * math.sin(a)), (0, s, 0), r=.4, h=.2, mat='iron')
            k.turn([(s * 7.1, 1.9), (s * 7.5, 1.8), (s * 7.5, .7)][::s], 'iron', 12, axis='y', upto=2)
        th = np.linspace(0, 1, 60)
        pr = [(-6.1, 2.6)] + [(y, 6.6 + .24 * abs(math.sin(y * math.pi / .52))) for y in np.linspace(-6.0, 6.0, 47)] + [(6.1, 2.6)]; k.turn(pr, 'cable', 26, axis='y')
        k.pipe([(6.9 * math.cos(a), -5.5 + 11 * t + .8 * math.sin(t * 40), 6.9 * math.sin(a)) for t in th for a in (t * 2 * math.pi * 3.2,)], .25, 'cable', n=5, steps=1, upto=1)
        k.rod((0, -10.8, 0), (0, 10.4, 0), .62, 'iron', n=9); k.pipe([(0, 10.3, 0), (0, 11.0, .1), (1.5, 11.1, 2.6), (2.5, 11.2, 4.2), (2.6, 11.7, 4.4)], .36, 'iron', n=7, steps=3, upto=2)
        with k.use(gx=0, gy=1, seed=9, hand=.8): k.turn([(11.6, 0), (11.6, .5), (12.6, .62), (14.4, .55), (14.8, 0)], 'ash', 9, axis='y', c=(2.6, 0, 4.4), upto=2)
    k.pipe([(-6.0, 3.4, zc - 3.4), (-10, 4.6, 4.0), (-13.5, 3.0, .5), (-17, -1.5, .22), (-13, -4.2, .22), (-9.5, -1.0, .25), (-13.5, 2.0, .5), (-19, 1.0, .22)], .22, 'cable', n=5, steps=5, upto=1)
    for s in (-1, 1):
        with k.use(gx=1, seed=11 + s, mud=2.5): k.box(-10.5, s * 8.0, 0, 10.5, s * 9.8, 2.0, 'pine', bev=.18, axis='x')
        for q in (-1, 1):
            d = np.array([-q * 8.2, zc + 1.4 - 1.6]); d /= np.linalg.norm(d); e = np.array([d[1], -d[0]]) * 1.0
            a, b = np.array([q * 8.6, 1.6]), np.array([q * .5, zc + 1.4]); y0 = s * (8.2 if q > 0 else 9.0)
            with k.use(gx=d[0], gz=d[1], seed=15 + s + q, mud=2): k.ext([a + e, a - e, b - e, b + e], y0, y0 + s * .85, 'pine', 'y', bev=.12)
        k.box(-1.3, s * 10.0, zc - 1.3, 1.3, s * 9.8, zc + 1.3, 'iron', bev=.06, axis='x', upto=2)
    for x in (-8.5, 8.5):
        with k.use(gx=0, gy=1, seed=21 + int(x)): k.box(x - .9, -8.1, .5, x + .9, 8.1, 1.7, 'pine', bev=.12, axis='y')


def sacks(k):
    """five filled sandbags in two courses, 43 x 22 x 11: hessian that sags over what is under it, tied chokes, stamped"""
    def bag(x, y, z, a, seed, L=19.0, W=10.4, H=5.6):
        o = np.random.RandomState(seed).uniform(0, 9, 2)
        def shp(u, v, lo=False):
            t, p = 2 * u - 1, np.pi * (2 * v - 1); e = np.clip(1 - np.abs(t) ** 5, 0, 1) ** .42; neck = 1 - .72 * smoothstep(.80, .94, t) + .35 * smoothstep(.95, 1.0, t); c, s = np.cos(p), np.sin(p)
            r = (np.abs(c) ** 2.6 + np.abs(s) ** 2.6) ** (-1 / 2.6); f = 1 + .13 * fbm(t * 1.6 + o[0], c * 1.1 + o[1], s * 1.1, 3, seed=seed); g = np.maximum(e, .16) * neck * f; return np.stack([t * L / 2, W / 2 * r * c * g, H / 2 + H / 2 * r * s * np.minimum(g, 1.05)], 1)
        with k.at((x, y, z), rz(a)), k.use(seed=seed, smear=.45, mud=1.5 if z < 1 else 0), k.inst('bag%d' % (seed % 3)):
            surf(k, shp, 18, 16, 'sack', closed=False, upto=3, lo=(5, 6), flip=False, sa=70); k.pipe([(L * .435, .2 + 1.75 * math.cos(q), H / 2 + 1.0 * math.sin(q)) for q in np.linspace(0, 6.6, 12)], .17, 'cord', n=5, steps=1, upto=1)
            k.pipe([(-L / 2 + .7, -W * .30, H / 2 + .2), (-L / 2 + .25, 0, H / 2), (-L / 2 + .7, W * .30, H / 2 + .2)], .13, 'cord', n=4, steps=2, upto=0)
    for q in ((-10.6, -5.3, 0, 2, 1), (10.4, -5.2, 0, 183, 2), (-10.2, 5.4, 0, 184, 3), (10.7, 5.2, 0, -3, 4), (-6.5, .2, 5.1, 6, 5), (12.0, -.3, 5.0, 176, 6)): bag(*q)


def bunk(g):
    """two berths of poles and slatted frames, 80 x 30 x 70: straw sacks, blankets, pillows (head at -x)"""
    def b(k):
        for i, (x, y) in enumerate(((-38, -13), (-38, 13), (38, -13), (38, 13))):
            h = 70 + (1.5, -1, .5, -2)[i]
            with k.use(gx=0, gz=1, seed=i + 3, mud=4): k.turn([(0, 0), (0, 2.1), (h * .3, 2.0), (h * .62, 1.95), (h - .3, 1.8), (h, 1.55), (h, 0)], 'bark' if i % 3 else 'log', 11, axis='z', c=(x, y, 0))
        for j, z in enumerate((14.0, 43.0)):
            o1 = 3.1 * j + 1
            for s in (-1, 1):
                with k.use(gx=1, seed=11 + j + s): k.box(-39.5, s * 11.1, z - 1.6, 39.5, s * 9.5, z + 2.0, 'pine', bev=.18, axis='x')
                with k.use(gx=0, gy=1, seed=15 + j + s): k.box(s * 36.2, -14.6, z - 2.6, s * 34.4, 14.6, z + .6, 'pine', bev=.18, axis='y')
                k.bolts([(s * 36.2, q * 13, z - 1.0) for q in (-1, 1)], (s, 0, 0), r=.4, h=.3, mat='iron')
            for i in range(9):
                with k.use(gx=0, gy=1, seed=20 + i % 3, tone=.2 * (i % 3) - .2), k.inst('slat%d' % (i % 3)): k.box(-36 + i * 8.25, -11, z + 2.0, -30 + i * 8.25, 11, z + 2.7, 'pine', bev=.08, axis='y', upto=2)
            def tp(x, y): e = np.clip(1 - (np.abs(x) / 36) ** 8, 0, 1) ** .45 * np.clip(1 - (np.abs(y) / 11.4) ** 5, 0, 1) ** .45; return 4.6 * e * (.87 + .28 * fbm(x * .08 + o1, y * .11, 0 * x, 3, seed=731 + j) - .2 * np.exp(-(y / 6) ** 2))
            def sk(u, v): x, y = sq(u) * 36, sq(v) * 11.4; return np.stack([x, y, z + 2.7 + np.maximum(tp(x, y), .02)], 1)
            def bk(u, v):
                x = -4 + 38 * u + np.sin(v * 5 + o1); q = (v - .5) * 32; y = np.clip(q, -11.7, 11.7); a = np.clip(np.abs(q) - 11.7, 0, 9); fo = 1.1 * np.clip(fbm(x * .12, q * .15, 0 * x + o1, 3, seed=735 + j) + .25, 0, 1)
                return np.stack([x, y + np.sign(q) * a * .12, z + 3.1 + tp(np.clip(x, -33, 33), np.clip(y, -9.5, 9.5)) + fo - a * .98], 1)
            with k.use(smear=.25, seed=j): surf(k, sk, 30, 14, 'tick', upto=3, lo=(7, 4))
            n0 = len(k.charts)
            with k.use(smear=.2, seed=j + 4): surf(k, bk, 26, 20, 'wool_' + g, upto=3, lo=(6, 6))
            tag(k, n0, ('wool',)); soft_slab(k, 13, 19, 3.6, 'linen', 5 + j, (-27.5, .4, z + 5.6), 16, 14, .3, 3, 4, 4)
        strap(k, [(37.8, -15.2, 62), (37.6, -15.5, 58), (37.9, -15.6, 52), (38.0, -15.4, 47)], 1.6, .14, 'webk' if g == 'gb' else 'leather', up=(0, -1, 0), steps=3, upto=1)
    return b


def shelf(g):
    """stores rack, 80 x 15 x 94, open to -y: tins, jars, boxes, folded blankets, loaves on four boards"""
    W, D, H = 40.0, 7.4, 94.0; pc = 'pwood' if g == 'gb' else 'gwood'; wm = 'wool_' + g
    def tin(k, m):
        r, h = 1.42, 3.58
        with k.use(rust=.7, wear=1.2), k.inst('t' + m): k.turn([(0, 0), (0, r), (.12, r + .07), (.25, r), (h - .25, r), (h - .12, r + .07), (h, r), (h - .1, r - .15), (h - .1, 0)], m, 13, axis='z', upto=2)
    def box(k, w, d, h, m, key):
        with k.inst(key), k.use(gx=1, seed=len(key) * 3): k.box(-w / 2, -d / 2, 0, w / 2, d / 2, h - .7, m, bev=.12, axis='x', upto=3); k.box(-w / 2 - .15, -d / 2 - .15, h - .68, w / 2 + .15, d / 2 + .15, h, m, bev=.1, axis='x', upto=2)
    def loaf(u, v): q = np.clip(1 - np.abs(2 * v - 1) ** 5, 0, 1) ** .4; return np.stack([2.9 * q * np.cos(np.pi * u), (2 * v - 1) * 5.4, 3.3 * q * np.sin(np.pi * u) ** .75], 1)
    def b(k):
        rs = np.random.RandomState(31 if g == 'gb' else 47)
        for i, x in enumerate((-W + 1, 0, W - 1)):
            for s in (-1, 1):
                with k.use(gx=0, gz=1, seed=i * 2 + s + 3, mud=3): k.box(x - 1, s * D, 0, x + 1, s * (D - 1.8), H, 'pine', bev=.15, axis='z')
            for j in range(4):
                with k.use(gx=0, gy=1, seed=12 + i), k.inst('br'): k.box(x - .9, -D + 1.8, 4.2 + j * 26, x + .9, D - 1.8, 6.0 + j * 26, 'pine', bev=.12, axis='y', upto=2)
        for j in range(4):
            for s in (-1, 1):
                with k.use(gx=1, seed=20 + 2 * j + s, tone=rs.uniform(-.3, .3), hand=.3): k.box(-W - .4, s * (D + .3), 6 + j * 26, W + .4, s * .1, 7.3 + j * 26, 'pine', bev=.15, axis='x')
        with k.use(gx=.75, gz=.66, seed=33): k.pipe([(-W + 1, D + .5, 8), (W - 1, D + .5, 80)], 2.4, 'pine', sec=[(-.45, -1.3), (.45, -1.3), (.45, 1.3), (-.45, 1.3)], up=(0, 0, 1), steps=1)
        for j in range(4):
            z = 7.3 + j * 26
            for side in (-1, 1):
                x, end = (-W + 2.6, -1.4) if side < 0 else (1.4, W - 2.6)
                while x < end - 4:
                    kind = rs.choice(['tins', 'box', 'blankets', 'jar', 'loaves', 'big'], p=[.26, .22, .16, .12, .11, .13]); w = dict(tins=9.5, box=11, blankets=14.5, jar=6.2, loaves=13, big=13.5)[kind]; c = x + w / 2
                    if x + w > end:
                        if kind == 'jar': break
                        x += 1.5; continue
                    if kind == 'tins':
                        m = rs.choice(['tin', 'buff', 'green'] if g == 'gb' else ['tin', 'bluegrey', 'feld'])
                        for a in range(3):
                            for r in range(2):
                                for l in range(1 + (a + r + j) % 2 + r):
                                    with k.at((c - 3.1 + a * 3.1 + rs.uniform(-.1, .1), -1.6 + r * 3.1, z + l * 3.6)): tin(k, m)
                    elif kind in ('box', 'big'):
                        h = 6.2 if kind == 'box' else 11.0
                        for l in range(2 if kind == 'box' else 1):
                            with k.at((c, .2 + rs.uniform(-.5, .5), z + l * h), rz(rs.uniform(-4, 4))): box(k, w - 1.2, 11.5, h, (pc, 'pine')[(l + j) % 2] if kind == 'box' else pc, '%s%d' % (kind, (l + j) % 2))
                    elif kind == 'blankets':
                        for l in range(3):
                            with k.at((c + rs.uniform(-.3, .3), .3, z + l * 2.3)), k.inst('bl'), k.use(seed=2): k.ext([(p[0], p[1] + 1.15) for p in superell(6.7, 1.12, 3.4, 20)], -5.8, 5.8, wm, 'y', bev=.35, upto=3)
                    elif kind == 'jar':
                        with k.at((c, .5, z)), k.inst('jar'), k.use(zt=6.2 + z): k.turn([(0, 0), (0, 2.5), (.3, 2.75), (6.0, 2.75), (7.4, 2.3), (8.4, 1.1), (9.0, .95), (9.6, 1.1), (9.8, .7), (9.8, 0)], 'stone', 16, axis='z')
                    else:
                        for a in range(2):
                            for l in range(2 - a * (j % 2)):
                                with k.at((c - 3.1 + a * 6.2, .3, z + l * 3.25), rz(rs.uniform(-6, 6))), k.inst('loaf'), k.use(seed=5): surf(k, loaf, 12, 10, 'loaf', upto=3, lo=(4, 3), flip=True)
                    x += w + rs.uniform(.5, 1.8)
    return b


# ---------------------------------------------------------------- tables of specs
def men():
    A = 'room_men'; S = {}
    for g in ('gb', 'de'):
        for lie in (False, True): S['rk_pack_%s%s' % (g, '_lie' if lie else '')] = lambda g=g, lie=lie: spec(pack(g, lie), A, res=.25, drop=G3, surface='cloth', inf='pack')
        S['rk_bed_' + g] = lambda g=g: spec(bed(g, 5 if g == 'gb' else 8), A, res=.35, drop=GR, surface='cloth', inf='straw bed')
    S['rk_blanket'] = lambda: spec(blanket, A, res=.3, drop=G3, surface='cloth', inf='folded blanket'); S['rk_papers'] = lambda: spec(papers, A, res=.2, drop=G3, pics=small_pics(), surface='default', inf='papers and a map')
    S['rk_stretcher'] = lambda: spec(stretcher, A, res=.35, drop=GR, surface='cloth', inf='stretcher'); S['rk_sacks'] = lambda: spec(sacks, A, res=.35, drop=GR, surface='sand', inf='filled sacks')
    return S


CASES = {'gb': (38.0, 22.0, 14.5, 'pwood', ['S.A.A. .303 INCH', 'CORDITE  MARK VII', 'LOT 211   6. 17'], (2.0, 1.5, 1.3), PALE), 'gb_s': (30.0, 19.0, 13.0, 'pine', ['A.S.C.  RATIONS', 'THIS SIDE UP'], (1.9, 1.3), INK),
         'gb_b': (38.0, 22.0, 14.5, 'pine', ['BOMBS  HAND No 5', '48  WITH FUZES', 'BASE DEPOT  CALAIS'], (2.0, 1.5, 1.2), INK), 'de_b': (38.0, 22.0, 14.5, 'pine', ['HANDGRANATEN 17', '24 ST.  B.Z. 5 1/2', 'A.O.K. 4   BRUEGGE'], (1.9, 1.5, 1.2), INK),
         'gb_t': (30.0, 19.0, 13.0, 'pwood', ['VERY LIGHTS 1 INCH', '100 CARTRIDGES'], (1.7, 1.3), PALE), 'de_t': (30.0, 19.0, 13.0, 'gwood', ['LEUCHTPATRONEN', '200 ST.  WEISS'], (1.8, 1.4), PALE),
         'de': (38.0, 22.0, 14.5, 'gwood', ['1500 PATR. S', '7,9 MM   LADESTR.', 'POLTE  5. 17'], (2.1, 1.5, 1.3), PALE), 'de_s': (30.0, 19.0, 13.0, 'pine', ['PROVIANTAMT', 'ZWIEBACK  25 KG'], (1.9, 1.4), INK)}


def stores():
    A = 'room_store'; S = {}
    for i, (n, (w, d, h, m, t, hs, col)) in enumerate(CASES.items()): S['rk_case_' + n] = lambda w=w, d=d, h=h, m=m, t=t, hs=hs, col=col, i=i, n=n: spec(crate(w, d, h, m, 5 + 7 * i, '_s' not in n), A, res=.35, drop=GR, marks=stencil(w, d, h, t, hs, col), surface='wood', inf='case')
    S['rk_barrel'] = lambda: spec(barrel, A, res=.35, drop=GR, surface='wood', inf='barrel'); S['rk_reel'] = lambda: spec(reel, A, res=.3, drop=GR, surface='wood', inf='cable drum')
    return S


def sides():
    A = 'room_bunk'; S = {}
    for g in ('gb', 'de'): S['rk_shelf_' + g] = lambda g=g: spec(shelf(g), A, res=.4, drop=GR, surface='wood', inf='stores rack'); S['rk_bunk_' + g] = lambda g=g: spec(bunk(g), A, res=.4, drop=GR, surface='wood', inf='bunk')
    return S
