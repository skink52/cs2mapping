"""Second part of p_room.py: the briefing room's timber (benches, tables, partitions, the sand table). Its cloth and stores are in p_room_men.py. AI-generated (Claude) for skink52."""
import copy, math
import numpy as np
from scipy.spatial import cKDTree
import geo, tw_kit as T, tw_gunkit as G, tw_gunmat as M
from noise import fbm, smoothstep
from p_room import surf, strap, lump, nails, rx, ry, rz, INK, PALE, G3, GR
c_, mix = T.c_, T.mix


# ---------------------------------------------------------------- cloth, hide, sand
def wool(tr, base, stripe):
    """army blanket: napped wool, one stripe a hand's width from each end of its chart"""
    inner = M.plain(tr, base, .97, .012, 9.0, .5)
    def sh(ctx):
        o = inner(ctx); s = M.S(ctx, tr); w = s.wh(); d = np.minimum(ctx.S[:, 0], w[:, 0] - ctx.S[:, 0])
        k = smoothstep(.95, .7, np.abs(d - 3.4) + .15 * s.hi) * (w[:, 0] > 12)
        o['color'] = mix(o['color'], np.asarray(stripe) * (1 + .2 * s.mid[:, None]), k * .75); o['height'] = o['height'] + .012 * s.f(4.5, 3, 611); return o
    return sh


def tick(tr, base=c_(.395, .355, .265), stripe=c_(.20, .215, .235)):
    """mattress ticking: unbleached linen with pairs of faded blue stripes, stained"""
    inner = M.canvas(tr, base)
    def sh(ctx):
        o = inner(ctx); s = M.S(ctx, tr); v = (ctx.S[:, 1] / 2.3) % 1
        k = np.maximum(smoothstep(.09, .06, np.abs(v - .3)), smoothstep(.05, .03, np.abs(v - .5)))
        o['color'] = mix(o['color'], stripe * (1 + .2 * s.mid[:, None]), k * .62 * smoothstep(-.6, .1, s.lo + .3 * s.mid)); return o
    return sh


def hide(tr):
    """cow hide with the hair on: the back of the German pack"""
    def sh(ctx):
        s = M.S(ctx, tr); h = fbm(s.x * 7, s.y * 7, s.z * 1.1, 3, seed=621); t = smoothstep(-.35, .45, s.lo + .5 * h)
        col = mix(np.tile(c_(.115, .066, .040), (s.n, 1)), c_(.250, .150, .085), t) * (1 + .22 * h)[:, None]; e = smoothstep(.3, .03, s.ed + .2 * s.mid)
        return M.finish(s, mix(col, c_(.22, .17, .12), e * .5), .74 + .1 * h, np.zeros(s.n, np.float32), .03 * h, .5)
    return sh


def sand(tr):
    """damp sand of the model: dark in the cuts, dry on the crests"""
    def sh(ctx):
        s = M.S(ctx, tr); t = smoothstep(23.0, 26.6, s.z + .5 * s.mid); g = s.f(6, 2, 631)
        col = mix(np.tile(c_(.155, .115, .075), (s.n, 1)), c_(.345, .275, .180), t) * (1 + .12 * s.hi + .10 * g)[:, None]; return M.finish(s, col, .93, np.zeros(s.n, np.float32), .02 * g, .2)
    return sh


pl = lambda *a: (lambda tr: M.plain(tr, *a))
X = {'wool_gb': lambda tr: wool(tr, c_(.225, .195, .150), c_(.115, .085, .065)), 'wool_de': lambda tr: wool(tr, c_(.205, .210, .190), c_(.30, .29, .25)), 'tick': tick, 'cow': hide, 'sand': sand,
     'straw': pl(c_(.40, .32, .175), .8, .01, 5.0, .3), 'grass': pl(c_(.105, .120, .060), .95, .02, 5.0, .2), 'loaf': pl(c_(.235, .140, .070), .8, .03, 2.0, .3), 'flag_b': pl(c_(.10, .15, .27), .8, .004),
     'flag_r': pl(c_(.36, .07, .05), .8, .004), 'tape': lambda tr: M.canvas(tr, c_(.50, .48, .42)), 'sack': lambda tr: T.web(tr, c_(.330, .280, .195), .30)}


def spec(build, atlas, **kw):
    """tw_kit.spec with the materials above"""
    old = T.mats
    def mats(m, marks=(), img=(), pics=()):
        mine = {c['mat'] for c in m.charts} & set(X); q = copy.copy(m); q.charts = [dict(c, mat='pine') if c['mat'] in mine else c for c in m.charts]; D = old(q, marks, img, pics)
        if mine: tr = [cKDTree(p) if len(p) else None for p in G.edge_points(m)]; D.update({n: X[n](tr) for n in mine})
        return D
    T.mats = mats
    try: return T.spec(build, atlas, 2048, **kw)
    finally: T.mats = old


def tag(k, n0, fx):
    for c in k.charts[n0:]: c['fx'] = fx


# ---------------------------------------------------------------- timber
def bench(L, seed):
    """form of two planks on cut-out legs, stretcher wedged through them; 18 high, 11 deep"""
    def b(k):
        g = np.random.RandomState(seed)
        for i, (a, c) in enumerate(((-5.5, -.12), (.1, 5.45))):
            with k.use(gx=1, seed=seed + i, tone=g.uniform(-.3, .3), hand=.5, smear=.25): k.box(-L / 2 + g.uniform(0, .7), a, 16.3, L / 2 - g.uniform(0, .7), c, 18.0, 'pine', bev=.24, axis='x')
        for i, x in enumerate([-(L / 2 - 8.5), L / 2 - 8.5] + ([0.0] if L > 80 else [])):
            leg = [(-5.2, 0), (-2.4, 0), (-1.5, 2.6), (-.7, 4.2), (.7, 4.2), (1.5, 2.6), (2.4, 0), (5.2, 0), (4.3, 15.3), (-4.3, 15.3)]
            with k.use(gx=0, gz=1, seed=seed + 5 + i, mud=4): k.ext(leg, x - .8, x + .8, 'pine', 'x', bev=.16)
            with k.use(gx=0, gy=1, seed=seed + 9 + i): k.box(x - 1.6, -4.8, 15.1, x + 1.6, 4.8, 16.3, 'pine', bev=.12, axis='y')
            nails(k, [(x + g.uniform(-.7, .7), y, 18.0) for y in (-4.1, -1.7, 1.7, 4.1)], (0, 0, 1), r=.19)
        with k.use(gx=1, seed=seed + 14, mud=2): k.box(-L / 2 + 5.4, -.7, 12.0, L / 2 - 5.4, .7, 14.6, 'pine', bev=.14, axis='x')
        for s in (-1, 1):
            with k.use(gx=0, gz=1, seed=seed + 16): k.ext([(s * (L / 2 - 7.6), 10.6), (s * (L / 2 - 6.8), 10.6), (s * (L / 2 - 6.6), 15.0), (s * (L / 2 - 7.6), 15.0)], -.32, .32, 'oak', 'y', bev=.06, upto=1)
    return b


def trestle(L, W, seed, planks=5):
    """table: rough boards on two crossed trestles, 30 high"""
    H = 30.0
    def b(k):
        g = np.random.RandomState(seed); w = W / planks
        for i in range(planks):
            with k.use(gx=1, seed=seed + i, tone=g.uniform(-.35, .35), hand=.45, smear=.15): k.box(-L / 2 + g.uniform(0, .9), -W / 2 + w * i + .07, H - 1.4, L / 2 - g.uniform(0, .9), -W / 2 + w * (i + 1) - .07, H, 'pine', bev=.16, axis='x')
        for s in (-1, 1):
            x = s * (L / 2 - 8)
            for j, q in enumerate((-1, 1)):
                a, c = np.array([q * (W / 2 - 1.6), 0.0]), np.array([-q * (W / 2 - 4.5), H - 3.6]); d = (c - a) / np.linalg.norm(c - a); e = np.array([d[1], -d[0]]) * 1.45; u = lambda p, z: p + d * ((z - p[1]) / d[1]); x0 = x + s * (.9 if j else -.75)
                with k.use(gx=0, gy=d[0], gz=d[1], seed=seed + 11 + j + s, mud=3.5): k.ext([u(a + e, 0), u(a - e, 0), u(c - e, H - 3.4), u(c + e, H - 3.4)], x0 - .75, x0 + .75, 'pine', 'x', bev=.14)
            with k.use(gx=0, gy=1, seed=seed + 15 + s): k.box(x - 1.7, -W / 2 + 1.6, H - 3.5, x + 1.7, W / 2 - 1.6, H - 1.4, 'pine', bev=.14, axis='y')
            k.bolt((x + s * 1.66, 0, 13.4), (s, 0, 0), r=.45, h=.35, mat='iron')
            nails(k, [(x + g.uniform(-1, 1), -W / 2 + w * (i + .5) + dy, H) for i in range(planks) for dy in (-w * .28, w * .28)], (0, 0, 1), r=.18)
        with k.use(gx=1, seed=seed + 21, mud=1.5): k.box(-L / 2 + 6, -.75, 14.4, L / 2 - 6, .75, 17.2, 'pine', bev=.14, axis='x')
    return b


def partition(L, seed, hang=None):
    """low screen of old boards nailed to two or three posts, 40 high; hang: a blanket over it"""
    H = 40.0; o = float(np.sign(math.sin(seed)) or 1)
    def b(k):
        g = np.random.RandomState(seed); xs = [-(L / 2 - 1.8), L / 2 - 1.8] + ([g.uniform(-3, 3)] if L > 75 else [])
        for i, x in enumerate(xs):
            with k.use(gx=0, gz=1, seed=seed + i, mud=4, hand=.3), k.at((x, 0, 0), rz(g.uniform(-4, 4))): k.box(-1.7, -1.7, 0, 1.7, 1.7, H + g.uniform(-.6, 1.6), 'pine', bev=.3, axis='z')
            if i < 2:
                with k.use(gx=0, gy=1, seed=seed + 5 + i, mud=2.5): k.box(x - 1.5, -5.6, 0, x + 1.5, 5.6, 1.9, 'pine', bev=.2, axis='y')
        z = 3.6
        for i in range(6):
            h = g.uniform(5.6, 7.6); z1 = min(z + h, H - .6); e = g.uniform(-1.6, 1.0, 2); a, c = -L / 2 + .2 - e[0] * .5, L / 2 - .2 + e[1] * .5; t = g.uniform(-.5, .5) if z1 < H - 3 else 0; broken = i == 3 and L < 75
            if broken: a += L * .3
            jag = [(a + .5, z), (c, z + t), (c - .3, z1 + t), (a + 1.6, z1), (a + .3, z + h * .7), (a + 2.4, z + h * .45)] if broken else [(a + .5, z), (c, z + t), (c - .3, z1 + t), (a, z1)]
            with k.use(gx=1, seed=seed + 10 + i, tone=g.uniform(-.4, .5), mud=3): k.ext(jag, o * 1.75, o * 2.75, ('pine', 'pine', 'oak')[g.randint(3)], 'y', bev=.12)
            nails(k, [(x + dx, o * 2.75, (z + z1) / 2 + dz) for x in xs if a < x < c for dx, dz in ((-.6, 1.4), (.6, -1.3))], (0, o, 0), r=.2)
            z = z1 + g.uniform(.5, 1.6)
            if z > H - 4: break
        if not hang: return
        def dr(u, v, inn=0.0):
            s = (v - .42) * 46; x = L * .16 + (u - .5) * 30 * (1 - .05 * np.abs(s) / 25); f = .42 * np.sin(u * 17 + .6) + .3 * np.sin(u * 31 + 2 + v * 3); a = np.clip(np.abs(s) - 3.2, 0, 99); bow = 1 - np.exp(-a / 6); on = np.abs(s) < 3.2
            y = np.where(on, s * (1 - inn * .05), np.sign(s) * (3.2 + (.75 + f) * bow - inn)) + o * .4
            return np.stack([x, y, np.where(on, H + 1.9 - .06 * s * s - inn, H + 1.3 - a + .5 * np.sin(u * 9) * (a > 8))], 1)
        n0 = len(k.charts)
        with k.use(smear=.35, seed=3): surf(k, dr, 30, 26, hang, upto=3, lo=(5, 5)); surf(k, lambda u, v: dr(u, v, .22), 30, 26, hang, flip=True, upto=1)
        tag(k, n0, ('wool',))
    return b


def small_box(k):
    """an empty box stood on end as a seat, 17 high: slats with gaps, printed sides"""
    w, d, h = 15.5, 14.5, 17.0
    for s in (-1, 1):
        for i in range(3):
            with k.use(gx=0, gz=1, seed=i + s + 3, tone=.2 * i - .2, mud=2.5): k.box(-w / 2 + i * w / 3 + .12, s * d / 2, .1, -w / 2 + (i + 1) * w / 3 - .12, s * (d / 2 - .6), h - .8, 'pine', bev=.09, axis='z')
            with k.use(gx=0, gz=1, seed=i + s + 9, tone=.15 * i, mud=2.5): k.box(s * w / 2, -d / 2 + .65 + i * (d - 1.3) / 3 + .1, .1, s * (w / 2 - .6), -d / 2 + .65 + (i + 1) * (d - 1.3) / 3 - .1, h - .8, 'pine', bev=.09, axis='z')
        for z in (2.6, h - 3.4):
            with k.use(gx=1, seed=14 + s): k.box(-w / 2 - .02, s * (d / 2 + .6), z - 1, w / 2 + .02, s * d / 2, z + 1, 'pine', bev=.09, axis='x')
            nails(k, [(x, s * (d / 2 + .6), z) for x in (-w * .4, -w * .12, w * .12, w * .4)], (0, s, 0), r=.16)
    for i in range(3):
        with k.use(gx=1, seed=20 + i, hand=.6, smear=.3): k.box(-w / 2 - .2, -d / 2 - .5 + i * (d + 1) / 3 + .05, h - .8, w / 2 + .2, -d / 2 - .5 + (i + 1) * (d + 1) / 3 - .05, h, 'pine', bev=.12, axis='x')
    nails(k, [(x, y, h) for x in (-w * .44, w * .44) for y in (-5.8, -1.5, 1.5, 5.8)], (0, 0, 1), r=.16)


# ---------------------------------------------------------------- the sand table
ZIG = lambda s, a, p, y: s + a * (np.abs(((y / p) % 2) - 1) * 2 - 1)


def ground(x, y):
    """height of the sand: two trench lines that zigzag, their second lines, saps, craters, a rise with the wood in the north (+y)"""
    r = np.random.RandomState(7); z = 25.2 + 2.3 * fbm(x * .035, y * .035, 0 * x, 4, seed=741) + .25 * fbm(x * .3, y * .3, 0 * x, 2, seed=742) + 1.4 * np.exp(-(((x + 4) / 22) ** 2 + ((y - 26) / 12) ** 2))
    for s, a, p, d in ((-27, 2.4, 7.5, 1.0), (27, 2.4, 7.5, 1.0), (-46, 2.0, 9.5, .8), (46, 2.0, 9.5, .8)): q = np.abs(x - ZIG(s, a, p, y)); z = z - 2.3 * d * np.exp(-(q / 1.15) ** 4) + .75 * d * np.exp(-((q - 2.3) / 1.0) ** 2)
    for sx in (-1, 1):
        for y0 in (-22, 4, 24): q = np.abs(y - y0 - 1.6 * np.sin(x * .3)); z = z - 1.7 * np.exp(-(q / 1.0) ** 4) * ((sx * x > 27) & (sx * x < 47))
    for _ in range(46): cx, cy, R = r.uniform(-24, 24), r.uniform(-34, 34), r.uniform(1.1, 2.9); q = np.hypot(x - cx, y - cy) / R; z = z - .55 * R * np.exp(-q ** 3) + .22 * R * np.exp(-((q - 1.25) / .3) ** 2)
    return np.clip(z, 20.4, 28.6)


def sandtable(k):
    """the model of the front, 150 x 78 x 28: a stout box on six legs, both lines dug in sand, tape, flags on pins, moss for the wood, a pointer across the rim"""
    A, B = 75.0, 39.0
    for s in (-1, 1):
        with k.use(gx=1, seed=3 + s, hand=.6, smear=.15): k.box(-A, s * B, 19.6, A, s * (B - 1.9), 28.0, 'oak', bev=.22, axis='x')
        with k.use(gx=0, gy=1, seed=6 + s, hand=.6, smear=.15): k.box(s * A, -B + 1.95, 19.6, s * (A - 1.9), B - 1.95, 27.9, 'oak', bev=.22, axis='y')
        for x in (-A + 7, 0, A - 7):
            with k.use(gx=0, gz=1, seed=int(x) % 7 + 9 + s, mud=4): k.box(x - 2, s * (B - 4), 0, x + 2, s * (B - 8), 19.6, 'oak', bev=.25, axis='z')
        with k.use(gx=1, seed=14 + s, mud=1): k.box(-A + 6, s * (B - 5), 6, A - 6, s * (B - 6.5), 9, 'pine', bev=.16, axis='x')
        for q in (-1, 1):
            k.box(q * (A + .12), s * (B + .12), 20.4, q * (A - 5), s * (B - .1), 27.2, 'iron', bev=.05, axis='x', upto=2); k.box(q * (A + .12), s * (B - .1), 20.4, q * (A - .1), s * (B - 5), 27.2, 'iron', bev=.05, axis='y', upto=2)
            k.bolts([(q * (A - 3.6), s * (B + .12), z) for z in (21.8, 25.8)], (0, s, 0), r=.36, h=.16, mat='iron', kind='rivet')
    with k.use(gx=1, td=.35): k.box(-A + 1.8, -B + 1.8, 18.6, A - 1.8, B - 1.8, 19.8, 'pine', bev=0, axis='x', upto=3)
    for x in (-A + 7, 0, A - 7):
        with k.use(gx=0, gy=1, seed=int(x) % 5 + 19): k.box(x - 1.6, -B + 5, 16.2, x + 1.6, B - 5, 18.6, 'pine', bev=.16, axis='y')
    a, b = A - 1.85, B - 1.85; surf(k, lambda u, v: np.stack([(2 * u - 1) * a, (2 * v - 1) * b, ground((2 * u - 1) * a, (2 * v - 1) * b)], 1), 108, 56, 'sand', upto=3, lo=(20, 10), sa=80)
    h = lambda x, y: float(ground(np.array([float(x)]), np.array([float(y)]))[0]); r = np.random.RandomState(9)
    for s in (-1, 1):
        p = [(float(ZIG(27 * s, 2.4, 7.5, y)) - s * 3.4, y) for y in np.arange(-35, 35.1, 1.9)]; k.pipe([(x, y, h(x, y) + .12) for x, y in p], .3, 'tape', sec=[(-.02, -.22), (.02, -.22), (.02, .22), (-.02, .22)], up=(0, 0, 1), steps=1, upto=1)
    for i in range(16):
        s = 1 if i % 2 else -1; x, y = s * r.uniform(29, 64), r.uniform(-33, 33); z = h(x, y); k.rod((x, y, z - .3), (x + .12, y, z + 3.6), .05, 'steel', n=4, upto=1)
        with k.at((x + .12, y, z + 2.5), rz(r.uniform(-40, 40))): k.box(.02, -.03, 0, 1.7, .03, 1.05, 'flag_b' if s < 0 else 'flag_r', bev=0, axis='x', upto=2)
    for i in range(44):
        t = r.uniform(0, 6.3); q = r.uniform(0, 1) ** .6; x, y = -4 + 19 * q * math.cos(t), min(27 + 9.5 * q * math.sin(t), 35); lump(k, (x, y, h(x, y) + .7), r.uniform(.7, 1.35), 'grass', seed=i % 6, sq=(1, 1, 1.25), n=6, rough=.5, upto=2, share='moss%d' % (i % 6))
    for x, y in ((-50, -8), (-52, -4.5), (52, 9), (54, 5), (60, -14), (-61, 14)): z = h(x, y); k.box(x - 1.1, y - .8, z - .3, x + 1.1, y + .8, z + 1.0, 'red', bev=.08, axis='x', upto=2)
    with k.at((20, -B + 6.5, 28.45), rz(11)), k.use(gx=1, seed=41, hand=.7): k.turn([(-26, 0), (-26, .42), (-24, .45), (20, .24), (21, .1), (21, 0)], 'ash', 8, axis='x')


def wood():
    A = 'room_wood'; S = {}; bi = lambda s: M.mark((s * -5, s * -7.9, 5.4), (s * 10, 0, 0), (0, 0, 6), ['ARMY', 'BISCUITS', '1917'], (1.7, 1.7, 1.2), INK, t=.8)
    for n, L, sd in (('s', 48, 3), ('m', 58, 17), ('l', 90, 29)): S['rk_bench_' + n] = lambda L=L, sd=sd: spec(bench(L, sd), A, res=.35, drop=GR, surface='wood', inf='bench')
    for n, L, sd, h in (('s', 56, 4, None), ('m', 84, 6, None), ('h', 84, 9, 'wool_gb'), ('l', 108, 13, None)): S['rk_screen_' + n] = lambda L=L, sd=sd, h=h: spec(partition(L, sd, h), A, res=.4, drop=GR, surface='wood', inf='low partition')
    S['rk_box'] = lambda: spec(small_box, A, res=.3, drop=G3, surface='wood', marks=[bi(1), bi(-1)], inf='box as a seat')
    return S


def tables():
    A = 'room_table'; S = {}
    for n, L, W, sd in (('s', 44, 26, 5), ('m', 62, 28, 21), ('l', 78, 32, 37)): S['rk_table_' + n] = lambda L=L, W=W, sd=sd: spec(trestle(L, W, sd), A, res=.4, drop=GR, surface='wood', inf='trestle table')
    S['rk_sandtable'] = lambda: spec(sandtable, A, res=.5, drop=GR, surface='wood', inf='model of the front')
    return S
