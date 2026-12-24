"""town_yard.py: what stands in the cover slots of the fields, yards and lanes: sandbags, sheets, clamps, stones, burnt huts, barge, digger, dog run, barriers.

Every function has the form of town_cover.py, f(K, f, L, W, h, r, note, C): K = Kit, f = Fr (s along, d across, z up), r = its own chance; it fills the slot L x W x h and stays inside it.
f.var = how many of its kind came before it: neighbours of one kind in the layout must not look the same. town_cover.KIND says which word of a note calls which function.
AI-generated (Claude) for skink52. Checked offline."""
import math
import shapes as S
import town_parts as T

BOX = [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]


def at(f, s, d, turn=0.0): return type(f)(f.at(s, d), f.yaw + turn, f.z)


def out(v, F, m):
    """a closed shape, turned outward"""
    return (v, F, m) if T.P.volume((v, F, m)) > 0 else (v, [q[::-1] for q in F], m)


def lid(f, L, W, za, zb, mat, thick=3.0):
    """flat sheet over a slot, its edge at -W/2 at height za, at +W/2 at height zb"""
    return T.hull([f.P(s, d, z + e) for e in (0, thick) for s, d, z in ((-L / 2, -W / 2, za), (L / 2, -W / 2, za), (L / 2, W / 2, zb), (-L / 2, W / 2, zb))], BOX, [mat] * 6)


# ---------------------------------------------------------------- sandbags
Q = ((.44, .0), (.525, .30), (.515, .70), (.35, .98), (-.35, .98), (-.515, .70), (-.525, .30), (-.44, .0))          # section of a sack from the right foot over the top to the left foot; the last edge is its underside


def sack(f, s, d, z, l, w, h, mat, turn=0.0, hide=0):
    """sandbag along s: round over the middle, pinched at both ends, no underside. hide = 1 / -1: its long side towards +d / -d lies against the filling and is left out"""
    a = math.radians(turn); c, n = math.cos(a), math.sin(a); v = []
    for x, e in ((-.5, .70), (-.36, .97), (.36, .97), (.5, .70)): v += [f.P(s + l * x * c - w * e * y * n, d + l * x * n + w * e * y * c, z + h * (.42 + (u - .42) * e)) for y, u in Q]
    skip = {7} | ({0, 1, 2} if hide > 0 else {4, 5, 6} if hide < 0 else set()); full = [[k * 8 + i, k * 8 + (i + 1) % 8, (k + 1) * 8 + (i + 1) % 8, (k + 1) * 8 + i] for k in range(3) for i in range(8)] + [list(range(8))[::-1], list(range(24, 32))]
    F = out(v, full, None)[1]; F = [q for i, q in enumerate(F) if i > 23 or i % 8 not in skip]; return v, F, [mat] * len(F)


def sandwall(K, place, L, W, h, r, core=True):
    """wall of sandbags in bond: sacks of about 29 x 16 x 9 u along both faces and across the ends, filling behind them. place(s) = frame at s along the wall, 0 = its middle"""
    n = max(2, round(h / 8.6)); e = h / n; mat = lambda: 'sack2' if r.random() < .3 else 'sack'
    for i in range(n):
        w = W * (1 - .24 * i / n); l = L * (1 - .03 * i / n) - (7 if i == n - 1 else 0); m = max(1, round(l / 29)); p = l / m; two = w > 27; b = w * .98 if not two else w / 2 + .6 if w <= 46 else 17.0
        z, t = (i * e - .4, e * 1.13) if i else (-6.0, e * 1.13 + 6); half = i % 2 / 2
        for q in (-1, 1) if two else (0,):
            for k in range(m + i % 2):
                u, v = max(-l / 2, -l / 2 + p * (k - half)), min(l / 2, -l / 2 + p * (k + 1 - half))
                K.add('detail', sack(place((u + v) / 2), r.uniform(-.8, .8), q * (w - b) / 2 + r.uniform(-.7, .7), z, (v - u) * 1.09, b, t + r.uniform(-.4, .5), mat(), r.uniform(-3.5, 3.5), -q if i < n - 1 else 0))
        if w > 46: K.add('detail', *[sack(place(x * (l / 2 - 8)), 0, 0, z, w - 2 * b + 7, 16, t, mat(), 90 + r.uniform(-4, 4)) for x in (-1, 1)])
    if core and W > 27: K.add('detail', place(0).bx(0, 0, -6, L * .97 - 26, W * .76 - 17, h + 4 - e * .3, 'sack', 'u'))


def bags(K, f, L, W, h, r, note, C):
    """courses of sacks; under a sheet only their foot shows"""
    tarp = 'sheet' in note; sandwall(K, lambda s: at(f, s, 0), L, W, h - (6 if tarp else 0), r)
    if tarp: sheet(K, f, L * .94, W * .94, h * .42, h, r)


# ---------------------------------------------------------------- heaps
def mound(K, f, L, W, prof, r, mats, n=14, jag=.05, layer='detail'):
    """long rounded body through rings [(share of the length, share of the width, height)]; mats = one key a band, the last one again for the top"""
    sg = lambda c: math.copysign(abs(c) ** .5, c); q = [2 * math.pi * (k + .5) / n for k in range(n)]; wob = [r.uniform(1 - jag, 1) for _ in q]
    v = [f.P(L / 2 * a * sg(math.cos(t)) * o, W / 2 * b * sg(math.sin(t)) * o, z * r.uniform(1 - jag, 1)) for a, b, z in prof for t, o in zip(q, wob)]; F, M = [list(range(n))[::-1]], [mats[0]]; e = (len(prof) - 1) * n
    for k in range(len(prof) - 1):
        for i in range(n): j = (i + 1) % n; a, b, c, d = k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i; F += [[a, b, c], [a, c, d]]; M += [mats[min(k, len(mats) - 1)]] * 2
    if n: c = [sum(p[i] for p in v[:n]) / n for i in range(3)]; v[:n] = [(x, y, c[2]) for x, y, _ in v[:n]]                             # the underside is one face
    v.append(tuple(sum(p[i] for p in v[e:e + n]) / n for i in range(3))); F += [[e + i, e + (i + 1) % n, len(v) - 1] for i in range(n)]; M += [mats[-1]] * n; K.add(layer, out(v, F, M))


def sheet(K, f, L, W, z0, h, r, tyres=True):
    """tarpaulin over a load from z0 up: soft edges, two ropes, old tyres on top"""
    mound(K, f, L, W, [(1.0, 1.0, z0), (.995, .99, z0 + (h - z0) * .5), (.96, .93, h - 7), (.84, .74, h - 1.5), (.4, .3, h - .5)], r, ['canvas'], 16, .035)
    K.add('trim', *[f.bx(s * L, 0, z0 + 2, 1.6, W + 1.6, 2, 'planks', 'tu') for s in (-.3, .3)])
    if tyres: K.add('trim', *[f.can(s * L, d * W, h - 2, 11, 6, 'soot', None, 10, 9) for s, d in ((-.26, .08), (.02, -.12), (.27, .1))])


def clamp(K, f, L, W, h, r, note, C):
    """beet clamp in the three states a farm has them in: earthed up with straw at the foot, under a sheet, opened between boards"""
    k = f.var % 3
    if k == 0: mound(K, f, L, W, [(1, 1, -8), (.99, .99, h * .34), (.96, .92, h * .62), (.9, .74, h * .88), (.7, .3, h)], r, ['straw', 'straw', 'earth', 'earth'], 16, .06)
    elif k == 1: mound(K, f, L, W, [(1, 1, -8), (1.0, 1.0, h * .3), (.97, .95, h * .46)], r, ['earth']); sheet(K, f, L * .98, W * .97, h * .34, h, r)
    else:
        K.add('detail', *[f.bx(0, d * (W / 2 - 3), z, L, 4, 13, m, '') for d in (-1, 1) for z, m in ((-8, 'planks_d'), (6.5, 'planks'), (21, 'planks_d'))],
            *[f.bx(s * L, d * (W / 2 - 7), -8, 7, 6, h * .72 + 8, 'timber') for s in (-.47, -.16, .16, .47) for d in (-1, 1)], *[f.bx(s * (L / 2 - 3), 0, -8, 4, W - 8, h * .6 + 8, 'planks') for s in (-1, 1)])
        mound(K, f, L - 12, W - 12, [(1, 1, 2), (1, 1, h * .52), (.93, .84, h * .8), (.7, .4, h)], r, ['earth', 'straw', 'straw'], 16, .09)


def spoil(K, f, L, W, h, r, note, C): mound(K, f, L, W, [(1, 1, -10), (.98, .97, h * .2), (.84, .8, h * .6), (.58, .5, h * .9), (.25, .2, h)], r, ['heap'], 14, .1)


# ---------------------------------------------------------------- timber and panels
def sawn(K, f, L, W, h, r):
    """boards from the mill, drying on laths under a lid of sheet iron"""
    n = max(3, int((h - 12) / 7.5)); e = (h - 12) / n; g = (*f.u, 0.0); K.add('detail', *[f.bx(s * L, 0, -8, 9, W - 4, 14, 'timber') for s in (-.38, 0, .38)])
    for i in range(n):
        K.add('detail', f.bx(r.uniform(-3, 3), 0, 6 + i * e, L - 8, W - 4 - r.uniform(0, 4), e - 1.6, ('planks', 'planks', 'boards')[i % 3], '', g))
        if i < n - 1: K.add('trim', *[f.bx(s * L, 0, 6 + (i + 1) * e - 1.7, 3, W - 5, 1.8, 'timber', 'tu') for s in (-.4, -.13, .13, .4)])
    K.add('detail', lid(f, L, W, h - 5, h - 2, 'r_tin', 2.0)); K.add('trim', *[f.bx(s * L, d, h - 3, 13, 9, 5, 'sill', 'u') for s, d in ((-.3, -8), (.24, 6))])


def racked(K, f, L, W, h, r):
    """wall panels as the works store them: on edge, leaning from both sides against a steel frame"""
    K.add('detail', *[f.bx(s * L, 0, -8, 8, W, 13, 'iron') for s in (-.36, 0, .36)], *[f.bx(s * L, 0, 5, 7, 7, h - 5, 'iron') for s in (-.36, 0, .36)], f.bx(0, 0, 5, L * .96, W * .2, h * .8, 'soot'))
    for e in (-1, 1):
        for k in range(3):
            t = 6.4; a, l, z = W / 2 - 1 - k * (t + 1.2), L * r.uniform(.9, .97), h * r.uniform(.88, .97) - 4; j = r.uniform(-.013, .013) * L; q = [(a, 5), (a - 11, 5 + z), (a - 11 - t, 5 + z), (a - t, 5)]
            K.add('detail', out([f.P(j + s * l / 2, e * x, y) for s in (-1, 1) for x, y in q], [[0, 1, 2, 3], [7, 6, 5, 4]] + [[i, i + 4, (i + 1) % 4 + 4, (i + 1) % 4] for i in range(4)], ['slabs'] * 6))


def covered(K, f, L, W, h, r):
    """panels lying down under a sheet, three edges of them showing at the foot"""
    n = 3; e = h * .5 / n; K.add('detail', *[f.bx(s * L, 0, -8, 9, W * .94, 13, 'timber') for s in (-.34, .34)], *[f.bx(r.uniform(-3, 3), 0, 5 + i * e, L - 9, W - 5, e - 1.6, 'slabs') for i in range(n)])
    sheet(K, f, L * .99, W * .99, h * .46, h, r)


# ---------------------------------------------------------------- stones
def boulder(K, f, s, d, a, b, top, r, layer='detail', n=12):
    """field stone: a broad egg with flat breaks, widest at the ground's edge, so that a good third of it seems to lie in the earth"""
    cut = []
    for _ in range(13): t, y = r.uniform(0, 6.28), r.uniform(-.1, 1.25); cut.append(((math.cos(t) * math.cos(y), math.sin(t) * math.cos(y), math.sin(y)), r.uniform(.72, .96)))
    w = r.uniform(0, 6.28); c, k = math.cos(w), math.sin(w); H = (.02, .3, .62, .95, 1.27); v = []
    for j, y in enumerate(H):
        for i in range(n):
            t = 2 * math.pi * (i + .5 * (j % 2)) / n; q = [math.copysign(abs(e) ** .8, e) for e in (math.cos(y) * math.cos(t), math.cos(y) * math.sin(t), math.sin(y))]; m = [h / T.dot(q, u) for u, h in cut if T.dot(q, u) > .05]
            e = min([1.0] + m) * r.uniform(.97, 1.0); v.append([q[0] * e, q[1] * e, q[2] * e])
    hi = max(p[2] for p in v); v = [f.P(s + a * (x * c - y * k), d + b * (x * k + y * c), z / hi * top) for x, y, z in v]; v = [(x, y, f.z - 14) for x, y, _ in v[:n]] + v; F = [list(range(n))[::-1]]
    for g in range(len(H)):
        for i in range(n): j = (i + 1) % n; p, q, x, y = g * n + i, g * n + j, (g + 1) * n + j, (g + 1) * n + i; F += [[p, q, x], [p, x, y]]
    e = len(H) * n; v.append(tuple(sum(p[i] for p in v[e:]) / n for i in range(3))); F += [[e + i, e + (i + 1) % n, len(v) - 1] for i in range(n)]; K.add(layer, out(v, F, ['rock'] * len(F)))


def rocks(K, f, L, W, h, r, note, C):
    """one large stone to the slot's height, a second one beside it, small ones round their feet"""
    e = r.choice((-1, 1)); big = L * (.62 if L > 110 else .98); boulder(K, f, e * (L - big) / 2 * .8, 0, big / 2, W * .56, h, r)
    if L > 110: boulder(K, f, -e * L * .26, r.uniform(-.1, .1) * W, L * .25, W * .42, h * r.uniform(.42, .58), r)
    for k in range(max(2, int(L / 26))): a = r.uniform(6, 13); boulder(K, f, r.uniform(-.5, .5) * L, r.choice((-1, 1)) * W * r.uniform(.42, .56), a, a * r.uniform(.7, 1), a * r.uniform(.5, .9), r, 'deco', 7)


# ---------------------------------------------------------------- ruins of small things, barriers, machines
def hut(K, f, L, W, h, r, note, C):
    """garden hut after the fire: charred boards between posts, broken at uneven heights, a stove and rubble inside"""
    m = ('timber', 'planks_d')[f.var % 2]; up = (0.0, 0.0, 1.0); low = h * .82                       # never lower than a man who crouches: the layout counts it as cover
    K.add('detail', f.bx(0, 0, -8, L, W, 12, 'sill'), *[f.bx(s * (L / 2 - 4), d * (W / 2 - 4), 4, 7, 7, h + r.uniform(0, 16), 'timber', 'u') for s in (-1, 1) for d in (-1, 1)])
    for e in (-1, 1):
        for long_ in (1, 0):
            half = (L if long_ else W) / 2 - 8; n = max(4, int(half / 4.6)); w = 2 * half / n; a = r.uniform(0, 6)
            for k in range(n):
                s = -half + (k + .5) * w; q = max(low, h * (.92 + .1 * math.sin(k * .8 + a)) - r.uniform(0, 9)) - 4; j = r.uniform(-.5, .5)
                K.add('detail', f.bx(s, e * (W / 2 - 4) + j, 4, w - .3, 3, q, m, 'u', up) if long_ else f.bx(e * (L / 2 - 4) + j, s, 4, 3, w - .3, q, m, 'u', up))
    mound(K, f, L - 14, W - 14, [(1, 1, 1), (.98, .98, h * .17), (.7, .7, h * .3), (.2, .2, h * .34)], r, ['debris'], 10, .2)
    for s, d, z, l, a in ((-L * .08, 0, h * .3, L * .6, 24), (L * .14, W * .06, h * .36, L * .42, -52)): g = at(f, s, d, a); K.add('trim', g.bx(0, 0, z, l, 5, 5, 'timber'))
    K.add('trim', f.bx(L * .28, -W * .22, h * .2, 20, 18, 26, 'iron'), f.can(L * .28, -W * .22, h * .2 + 26, 4, h * .75, 'iron', n=8))


def roadblock(K, f, L, W, h, r, note, C):
    """cast block with slanted sides, lifting eyes and a barrier board"""
    b = h - 18; K.add('detail', T.loft([[f.P(s * L / 2 * a, d * W / 2 * c, z) for s, d in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, a, c in ((-8, 1, 1), (9, 1, 1), (b, .93, .62))], ['concrete'] * 4, ('concrete', 'concrete')),
        *[f.bx(s * L * .34, 0, b - 2, 5, 5, 20, 'timber') for s in (-1, 1)], *[f.bx((k - 2.5) * L / 6, 0, h - 13, L / 6, 7.5, 13, 'red' if k % 2 else 'white') for k in range(6)])
    K.add('trim', *[f.bx(s * L * .16, 0, b - 1, 9, 2, 6, 'iron') for s in (-1, 1)])


def box_hut(K, f, L, W, h, r, note, C):
    """low switch hut at the crossing: brick, concrete lid, steel doors with louvres"""
    K.add('detail', f.bx(0, 0, -8, L, W, h + 2, 'brick_r', 'u'), f.bx(0, 0, h - 6, L + 8, W + 8, 6, 'concrete'))
    K.add('trim', *[f.bx(-L * .2 + k * 30, d * (W / 2 + .4), 4, 26, 1.6, h - 16, 'gutter') for d in (-1, 1) for k in range(2)], f.bx(L * .3, W / 2 + 1.5, h * .4, 12, 4, 16, 'yellow'),
        *[f.bx(-L * .2 + k * 30, d * (W / 2 + 1), h - 26 + 4 * j, 16, 1.6, 1.6, 'soot') for d in (-1, 1) for k in range(2) for j in range(3)])


def excavator(K, f, L, W, h, r, note, C):
    """tracked digger, its arm folded and the bucket on the ground"""
    x = -L * .16; t = L * .56; tr = ((-t / 2 + 10, 0), (t / 2 - 10, 0), (t / 2, 13), (t / 2 - 8, 26), (-t / 2 + 8, 26), (-t / 2, 13))
    K.add('detail', *[T.loft([[f.P(x + s, d * W * .36 + e * W * .12, z) for s, z in tr] for e in (-1, 1)], ['soot'] * 6, ('iron', 'iron')) for d in (-1, 1)], f.bx(x, 0, 12, t * .5, W * .5, 20.5, 'iron'),
        f.bx(x - t * .12, 0, 32, t * .74, W * .84, 34, 'yellow'), f.bx(x - t * .32, 0, 66, t * .32, W * .8, 12, 'yellow'), f.bx(x + t * .06, -W * .2, 66, t * .34, W * .38, h - 74, 'pane'), f.bx(x + t * .06, -W * .2, h - 8, t * .38, W * .42, 6, 'yellow'))
    K.add('trim', *[f.bx(x + t * (.06 + .165 * a), -W * .2 + b * W * .185, 66, 4, 4, h - 74, 'yellow', 'tu') for a in (-1, 1) for b in (-1, 1)], f.can(x - t * .3, W * .22, 78, 4, 18, 'iron', n=8))

    def arm(p, q, w, a, b): return out([f.P(s, W * .14 + d * w / 2, z + e * k / 2) for (s, z), k in ((p, a), (q, b)) for d, e in ((-1, -1), (1, -1), (1, 1), (-1, 1))], BOX, ['yellow'] * 6)
    K.add('detail', arm((x + t * .16, 52), (L * .27, h - 9), 13, 20, 14), arm((L * .27 - 4, h - 8), (L * .43, 34), 11, 15, 10)); K.add('trim', arm((x + t * .3, 48), (L * .19, h - 34), 5, 6, 6))
    K.add('detail', T.loft([[f.P(s, W * .14 + d, z) for s, z in ((L * .39, 34), (L * .5, 30), (L * .49, 6), (L * .4, 0), (L * .35, 12))] for d in (-19, 19)], ['iron'] * 5, ('iron', 'iron')))


def barge(K, f, L, W, h, r, note, C):
    """work barge on the bottom: one end under, rubbing strakes, a hatch"""
    up = lambda s: h * (.62 + .38 * (s / L + .5)); q = ((-.5, .62), (-.36, .96), (.36, .96), (.5, .5))
    K.add('detail', T.loft([[f.P(L * a, W / 2 * e * x, y) for x, y in ((-.8, -12), (.8, -12), (1, up(L * a)), (-1, up(L * a)))] for a, e in q], ['timber', 'planks_d', 'boards', 'planks_d'], ('planks_d', 'planks_d')))
    K.add('trim', *[T.hull([f.P(s, d * W / 2 * .96 + e, up(s) + z) for s in (-L * .36, L * .36) for e, z in ((-2.5, -5), (2.5, -5), (2.5, 3), (-2.5, 3))], BOX, ['timber'] * 6) for d in (-1, 1)],
        f.bx(L * .1, 0, h * .7, 40, W * .5, 14, 'soot'), f.can(-L * .3, 0, h * .62, 4, 16, 'iron', n=8), f.can(L * .4, 0, h * .9, 4, 12, 'iron', n=8))


def kennels(K, f, L, W, h, r, note, C):
    """dog run of the border troops: a row of boarded cells under one roof, wire in front"""
    n = max(2, round(L / 76)); c = L / n; b = W * .56; y = -W / 2 + b
    K.add('detail', f.bx(0, 0, -8, L, W, 12, 'concrete', 'u'), f.bx(0, y - b / 2, 4, L - 2, b, h - 18, 'planks', 'u', (0, 0, 1.0)), f.bx(0, W / 2 - 2.5, 4, L - 1, 4, 34, 'sill', 'u'), lid(f, L + 8, W + 9, h - 15, h - 4, 'r_eternit'),
        *[f.bx((k / n - .5) * (L - 6), W / 2 - 2.5, 38, 5, 5, h - 44, 'gutter', 'tu') for k in range(n + 1)], *[f.bx((k / n - .5) * (L - 6), y + (W - b) / 2 - 3, 4, 3, W - b - 6, h - 24, 'planks_d', 'u') for k in range(n + 1)])
    q = [f.P(s, W / 2 - 2, z) for s, z in ((-L / 2, 38), (L / 2, 38), (L / 2, h - 6), (-L / 2, h - 6))]; K.add('deco', (q, [[0, 1, 2, 3]], ['mesh']), (q, [[3, 2, 1, 0]], ['mesh']))
    K.add('trim', *[f.bx((k + .5 - n / 2) * c, y + .5, 4, 22, 1.6, 34, 'soot', 'u') for k in range(n)], *[f.bx((k + .5 - n / 2) * c + 24, y + .5, 34, 14, 1.6, 12, ('white', 'yellow')[k % 2]) for k in range(n)])


def open_store(K, f, L, W, h, r, note, C):
    """tin roof on thin posts over what the border troops keep dry: border posts, wire, boards"""
    import town_cover as V
    n = max(1, round(L / 100)); c = (L - 12) / n; g = h - 16; K.add('detail', lid(f, L + 12, W + 12, h - 10, h - 3, 'r_tin'), *[f.bx((k / n - .5) * (L - 6), d * (W / 2 - 3), -8, 5, 5, h + 2, 'timber') for k in range(n + 1) for d in (-1, 1)])
    for k in range(n):
        q = at(f, (k + .5) * c - (L - 12) / 2, 0); q.var = 0
        if k % 3 == 0: V.stack(K, q, c - 8, W - 18, g, r, 'border posts', C)
        elif k % 3 == 1: V.reels(K, q, c - 8, W - 18, g, r, 'wire coils', C)
        else: sawn(K, q, c - 8, W - 18, g, r)


# ---------------------------------------------------------------- the bakery's oven
# against the west wall of E1, between its door and the corner that stays free (town.plan); the south wall is the way onto the stair. AT = on the face of the wall, d points into the room
OVEN = dict(house='E1', at=(960.1, -247.0), yaw=84.0, size=(56.0, 36.0), h=66.0)


def oven_spot(z):
    from town_cover import Fr                                                   # town_cover imports this module
    f = Fr(OVEN['at'], OVEN['yaw'], z); return f, f.solid(-OVEN['size'][0] / 2, OVEN['size'][0] / 2, 0, OVEN['size'][1])


def oven(C, i):
    """brick baker's oven, still lit: ash hole, mouth with coals behind an open iron door, stone shelf, breast up to the boards. The light is a small one without shadows"""
    b = C.d['buildings'][i]; z = float(C.R.bz[i]) + 1; f, foot = oven_spot(z); K = T.Kit(C, 'town/%s/oven' % b['id'], f.u); L, W, h = *OVEN['size'], OVEN['h']; e = L / 2; top = 130.0; r = C.rng('town/oven')
    K.add('detail', f.box(-e, e, 0, W, 0, 24, 'brick_r', 'bu'), *[f.box(*sorted((s * e, s * 13)), 0, W, 24, 44, 'brick_r', 'btu') for s in (-1, 1)], f.box(-13, 13, 0, 12, 24, 44, 'soot', 'btulr'),
        f.box(-e, e, 0, W, 44, h, 'brick_r', 'b'), f.box(-e - 2, e + 2, 0, W + 2, h, h + 4, 'sill', 'b'),
        T.hull([f.P(s, d, y) for y, a, w in ((h + 4, e - 3, 26), (top, e - 12, 18)) for s, d in ((-a, 0), (a, 0), (a, w), (-a, w))], [[4, 5, 6, 7], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]], ['brick_r'] * 4))
    K.add('trim', f.box(-13, 13, 12, W - 5, 24, 26.5, 'ember', 'bu'), *[f.box(*sorted((s * 13, s * 16)), W, W + 1.6, 22, 47, 'iron', 'b') for s in (-1, 1)], f.box(-13, 13, W, W + 1.6, 44, 47, 'iron', 'b'),
        f.box(-17, 17, W, W + 5, 20, 22.5, 'sill', 'b'), f.box(-9, 9, W, W + 1, 5, 14, 'soot', 'b'), f.box(-17.4, -16, W + 1, W + 25, 23, 45, 'iron', ''),          # shelf, ash hole, door leaf swung open
        *[f.bag(s, 31 - abs(s) * .1, h + 4, 11, 8, 5, 'sack', r) for s in (-17, -5, 14)])                          # loaves
    K.write(); C.solid(foot, z, z + h + 4, b['id'] + ' oven', 'detail'); C.solid(f.solid(-e + 3, e - 3, 0, 24), z + h + 4, z + top, b['id'] + ' oven', 'detail'); C._count('town/oven')
    C.ent('light_omni2', f.P(0, W + 10, 38), (90, 0, 0), key='oven/light', brightness_units='1', brightness_lumens='900', brightness='2', color='255 138 62', range='230', directlight='3', castshadows='0',
        colormode='0', enabled='1', bouncescale='1.0', shape='0')
