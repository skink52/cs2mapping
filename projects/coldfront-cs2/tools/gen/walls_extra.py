"""walls_extra.py: what the short free walls of mg_coldfront are. The layout needs them for sight and cover; here each one becomes a thing somebody put there: board fence, wood shed,
splinter wall of the troops, sleepers between rails, sheet iron, site hoarding, notice board, ruin, straw. Footprint, height and body stay the design's: the same solid, a smooth clip box, a core that stops bullets.

  build(C, w)   called by town_walls.walls() for each wall: True = built here (LOOK says how), False = the plain wall of town_walls stays
  after(C)      gates in the gaps, cast end posts of the panel walls, marks on the slalom, the mill's wheel and sluice, the landing of the footbridge
Models come from props_out.py (ours) and from the game; the rest is built from town_mats' materials, so snow and caps come by themselves (winter.town). AI-generated (Claude) for skink52. Checked offline."""
import math, os
import shapes as S
import town_parts as T
import props_out as P_OUT
from town_parts import Kit
from town_cover import Fr

# id: (what, options). F = the side the good face looks to: 1 right of the line, -1 left; without it the side with more road
LOOK = {
    # the estate and its yard (west)
    'A_scr1': ('splint', {}), 'A_w3': ('boards', {}), 'A_w4': ('boards', {}), 'A_screen35': ('bales', {}), 'A_screen36': ('boards', {}), 'A_screen37': ('shed', {}), 'A_screen39': ('boards', dict(F=-1)),
    'A_screen41': ('cords', {}), 'dep_A_w2_0': ('splint', {}), 'dep_A_w2_1': ('palisade', {}), 'view_0': ('sleepers', dict(rake=1)), 'view_1': ('boards', dict(tar=1)), 'view_3': ('splint', {}),
    'view_5': ('ruin', {}), 'view_6': ('boards', dict(tar=1)), 'dep_B_w1_2': ('palisade', {}), 'dep_B_w1_3': ('palisade', {}), 'dep_B_w2_4': ('cords', {}), 'f_b3': ('shed', {}), 'berm_s': ('bales', {}),
    'f_s0': ('logs', {}), 'f_s0b': ('logs', {}), 'l_w3l_2': ('bales', {}), 'f_m5': ('piers', {}),
    'f_m4': ('ruin', {}), 'f_farm_sb': ('cords', {}), 'f_s2b': ('logs', {}),
    # the town and the building lot
    'C_scr1': ('notice', dict(papers=(('evacuate', 'mill'), ('trains', 'farm')))), 'l_s_0': ('hoarding', dict(papers=('evacuate',))), 'lot_fence_w': ('hoarding', {}), 'lot_fence_e': ('hoarding', {}),
    'ring_out_9': ('hoarding', dict(papers=('trains', None, 'evacuate', None, 'customs', 'evacuate'))), 'view_4': ('hoarding', {}), 'ring_out_4': ('ruin', {}),
    # railway, works and customs post (east)
    'E_scr1': ('sleepers', dict(rake=1)), 'E_scr2': ('corr', {}), 'E_scr3': ('splint', {}), 'E_scr4': ('blocks', {}), 'dep_E_e1_5': ('blocks', {}), 'dep_E_e2_6': ('corr', {}), 'dep_E_e2_7': ('sleepers', {}),
    'dep_E_w2_8': ('splint', {}), 'view_2': ('sleepers', dict(rake=1)), 'view_7': ('splint', {}), 'l_w2n_e_0': ('sleepers', {}), 'l_w2n_e_1': ('sleepers', {}), 'orchard_e': ('sleepers', {}),
    'f_m1_e': ('corr', {}), 'l_w1l_e_2': ('corr', {}), 'l_w1l_e_3': ('corr', {}), 'l_s2_e_0': ('corr', {}), 'l_s_e_1': ('corr', {}), 'w3_s2': ('boards', {}), 'w3_s2_e': ('corr', {}), 'w3_n_e': ('hoarding', {}),
    'l_w3r_e_3': ('hoarding', dict(papers=('border', None, None))), 'f_s1_e': ('corr', {}), 'f_s1_eb': ('corr', {})}
GATE = {'A_w1': 'farm', 'A_w2': 'farm', 'A_w3': 'farm', 'A_w4': 'farm', 'f_m3': 'farm', 'f_m5': 'farm', 'f_b1': 'farm', 'f_b4b': 'farm', 'f_b5': 'farm', 'orchard': 'farm',
    'E_n1': 'mesh', 'E_n2': 'mesh', 'E_s2': 'mesh', 'f_m3_e': 'mesh', 'f_m5_e': 'mesh', 'lot_fence_e': 'mesh'}
RUBBLE = 'models/props/de_train/hr_t/rubble_a/rubble_a.vmdl'


# ---------------------------------------------------------------- small helpers
def strip(C, line, a, b, d0, d1, z0, z1, mat, low=False):
    """a bar along a stretch of the line from d0 to d1 (to the right), z0 to z1 over the ground; low = z0 counts from the lowest ground across it"""
    import town_walls as W
    pts, g, lo, _ = W.run(line, a, b, C, max(abs(d0), abs(d1)) * 2, 110.0); off = lambda d: S.offsets(pts, abs(d) or 1e-6)[1 if d >= 0 else 0]; A, B = off(d0), off(d1); base = [min(q, e) + z0 if low else e + z0 for q, e in zip(lo, g)]
    return (*T.loft([[(*A[i], base[i]), (*B[i], base[i]), (*B[i], g[i] + z1), (*A[i], g[i] + z1)] for i in range(len(pts))], [mat] * 4, (mat, mat)), None)


def seat(C, line, s, turn=0.0):
    L = S.cum(line)[-1]; s = min(max(s, 0.0), L); u, v = S.at_s(line, max(0, s - 3)), S.at_s(line, min(L, s + 3)); c = S.at_s(line, s); return Fr(c, math.degrees(math.atan2(v[1] - u[1], v[0] - u[0])) + turn, C.surf(*c))


def box(f, F, s, d, z, l, w, h, mat, skip='', grain=None):
    """box in a frame whose good face looks to F: d and the skipped faces b (behind), f (front) turn with it"""
    return f.bx(s, F * d, z, l, w, h, mat, skip.translate(str.maketrans('bf', 'fb')) if F < 0 else skip, grain)


def lean(f, F, s, d0, z0, d1, z1, w, mat):
    """a prop across the wall from (d0, z0) to (d1, z1), w thick"""
    L = math.hypot(d1 - d0, z1 - z0); a, b = -(z1 - z0) / L * w / 2, (d1 - d0) / L * w / 2; e = w / 2
    return (*T.loft([[f.P(s + x, F * (d + a * y), z + b * y) for x, y in ((-e, -1), (e, -1), (e, 1), (-e, 1))] for d, z in ((d0, z0), (d1, z1))], [mat] * 4, (mat, mat)), None)


def legs(line, a, b):
    """straight stretches between the corners"""
    q = [a] + [s for s in S.cum(line) if a + 8 < s < b - 8] + [b]; return list(zip(q, q[1:]))


def face(C, line, a, b, o):
    if 'F' in o: return o['F']
    k = 0.0; A = C.R.road.astype(float)
    for t in (.2, .5, .8):
        f = seat(C, line, a + (b - a) * t)
        for d in range(30, 330, 30): k += (float(C._bil(A, *f.at(0, d))) - float(C._bil(A, *f.at(0, -d)))) * (1.6 - d / 300)
    return 1 if k >= 0 else -1


def body(C, pts, g, lo, h, t, layer, tag, key):
    """what the design's wall is to the game: its solids and a smooth clip box"""
    for i, p in enumerate(S.ribbon_parts(pts, t)): C.solid(p, min(lo[i], lo[i + 1]) - 24, min(g[i], g[i + 1]) + h, tag, 'world' if layer == 'world' else 'detail')
    C.mesh(S.ribbon(pts, t, [q - 20 for q in lo], [q + h for q in g], 'clip'), 'clip', key + '/clip')


def core(C, K, key, line, a, b, h, t, layer, mat, d0, d1, top, tag):
    """body, and a core that closes every joint and stops bullets"""
    import town_walls as W
    pts, g, lo, _ = W.run(line, a, b, C, t); body(C, pts, g, lo, h, t, layer, tag, key); K.add(layer, strip(C, line, a, b, d0, d1, -24, top, mat, True))


def posters(C, key, f, F, d, s0, s1, names, z=46.0):
    """bills pasted on a wall from s0 to s1, None = an empty place"""
    import ground_mesh as GM, notices as NO
    if not names or not os.path.exists(NO.OUT + '/' + P_OUT.PAPER): return
    r = C.rng('town/bills/' + key); n = len(names)
    for i, k in enumerate(names):
        if not k: continue
        a, b = (q * 1.25 for q in NO.CELL[k][2:]); u0, v0, u1, v1 = NO.uv(k); s = s0 + (s1 - s0) * (i + .5) / n - a / 2 + r.uniform(-4, 4); e = r.uniform(-1.4, 1.4); y = z + r.uniform(-4, 4)
        V = [(*f.at(s + x, F * (d + .35)), f.z + y + w + (x / a - .5) * e) for x, w in ((0, 0), (a, 0), (a, b), (0, b))]; U = [(u0, v1), (u1, v1), (u1, v0), (u0, v0)] if F > 0 else [(u1, v1), (u0, v1), (u0, v0), (u1, v0)]
        X_ = [[0, 1, 2, 3]] if F > 0 else [[3, 2, 1, 0]]; GM.write(C, V, X_, [P_OUT.PAPER], [[U[j] for j in c] for c in X_], None, 'detail/papers/%s_%d' % (key.replace('/', '_'), i), layer='deco')


def snowtop(C, line, a, b, h, half, d=0.0, tall=3.4):
    """snow along a narrow top"""
    for u, v in legs(line, a, b):
        n = max(1, round((v - u) / 130)); q = [seat(C, line, u + (v - u) * k / n) for k in range(n + 1)]
        for x, y in zip(q, q[1:]): C.__dict__.setdefault('snow_bars', []).append((x.P(0, d, h), y.P(0, d, h), half, tall))


# ---------------------------------------------------------------- the things: f(C, K, key, line, a, b, h, t, layer, F, o, r, tag)
def boards(C, K, key, line, a, b, h, t, layer, F, o, r, tag, even=False, sheet=False):
    """upright boards on two rails, posts and raking struts behind them. even = site hoarding with a cap board; sheet = corrugated iron nailed on instead"""
    w = t / 2; m = 'timber' if o.get('tar') else 'planks'; back = 'timber' if o.get('tar') else 'planks_d'; d0, d1 = sorted((F * (w - 7.8), F * (w - 2.0))); core(C, K, key, line, a, b, h, t, layer, back, d0, d1, h + .3, tag); G = legs(line, a, b)
    bar = lambda u, v, p, q, z0, z1, mt: strip(C, line, u, v, *sorted((F * p, F * q)), z0, z1, mt)
    for j, (u, v) in enumerate(G):
        n = max(1, round((v - u) / 86)); L = v - u
        for k in range(n + 1):
            f = seat(C, line, min(max(u + L * k / n, u + 3), v - 3)); K.add('trim', box(f, F, 0, w - 10.2, -18, 6, 5, h + 19, 'timber', 'u'))
            if t > 16: K.add('trim', lean(f, F, 0, -w + 2.2, -7, w - 12, h * .62, 4.2, 'timber'))
        for z in (h * .2, h * .78): K.add('trim', bar(u + 1, v - 1, w - 11, w - 7.8, z, z + 5.5, 'timber'))
        s = u
        if sheet:
            while s < v - 1:                                                                    # sheets of 62 u; each ends in the next one's valley
                l = min(62.0, v - s); l = v - s if v - s - l < 24 else l; f = seat(C, line, s + l / 2); z1, e = h + r.uniform(-2, 3), r.uniform(-.4, .4); c = max(2, round(l / 7.75) * 2); x = [-l / 2 + l * i / c for i in range(c + 1)]; y = [w - .5 - (1.9 if i % 2 else 0) for i in range(c + 1)]; low = r.uniform(1, 4)
                ring = lambda z: [f.P(q, F * p, z + e * q / l) for q, p in zip(x, y)] + [f.P(q, F * (w - 3.4), z + e * q / l) for q in (x[-1], x[0])]
                K.add('trim', (*T.loft([ring(low), ring(z1)], ['r_tin' if r.random() < .8 else 'corrugated'] * (c + 3), ('iron', 'iron')), None)); s += l
            K.add('trim', *[bar(u + 2, v - 2, w - 1.4, w - .2, z, z + 3.2, 'planks') for z in (h * .3, h * .84)]); continue
        while s < v - .5:
            l = r.uniform(9.0, 12.5) if not even else 11.0; l = v - s if v - s - l < 5 else l; f = seat(C, line, s + l / 2); z0 = r.uniform(-5, 1); z = h + (0 if even else r.choice((-1.5, 0, 0, 1.5, 3.5)))
            K.add('trim', box(f, F, 0, w - 1.3 + r.uniform(-.25, .25), z0, l - .7, 1.6, z - z0, m if even or r.random() < .75 else 'fascia' if o.get('tar') else 'cover', 'b', (0, 0, 1))); s += l
        if even: K.add('trim', bar(u - .5, v + .5, w - 9.5, w + 1.2, h - .5, h + 2.0, 'timber'), bar(u, v, w - 1.4, w + .2, 3, 11, 'planks_d'))
        q = o.get('papers')
        if q: c = max(1, len(q) // len(G)); q = q[j * c:(j + 1) * c] if len(G) > 1 else q; posters(C, '%s_%d' % (key, j), seat(C, line, (u + v) / 2), F, w - .2, -L / 2 + 14, L / 2 - 14, q)
    snowtop(C, line, a, b, h + (2.0 if even else .2), 4.6 if even else 3.4, F * (w - 4.3))


def hoarding(*q): boards(*q, even=True)
def corr(*q): boards(*q, sheet=True)


def notice(C, K, key, line, a, b, h, t, layer, F, o, r, tag):
    """the town's notice board: oak panel on a stone foot under a little tiled roof, bills on both sides"""
    f = seat(C, line, (a + b) / 2); L = b - a; w = t / 2; core(C, K, key, line, a, b, h, t, layer, 'planks_d', -2.6, 2.6, h - 9, tag); K.add('detail', f.bx(0, 0, -22, L, t, 40, 'ashlar', 'u', None, 'sill')); K.add('trim', f.bx(0, 0, 18, L + 2, t + 3, 4, 'sill'))
    for s in (-L / 2 + 5, 0, L / 2 - 5): K.add('trim', f.bx(s, 0, 22, 7, 11, h - 26, 'timber', 'u'))
    for z in (26, h - 18): K.add('trim', f.bx(0, 0, z, L - 8, 8, 5, 'timber'))
    e = w + 9; z0, z1 = h - 11, h + 9; ring = lambda s: [f.P(s, d, z) for d, z in ((-e, z0), (0, z1 - 3), (e, z0), (e, z0 + 3), (0, z1), (-e, z0 + 3))]
    K.add('trim', (*T.loft([ring(-L / 2 - 9), ring(L / 2 + 9)], ['planks', 'planks', 'timber', 'r_red', 'r_red', 'timber'], ('timber', 'timber')), None))
    for s in (-L / 2 - 7, L / 2 + 7): K.add('trim', (*T.loft([[f.P(s + x, d, z) for d, z in ((-e + 3, z0 + .4), (e - 3, z0 + .4), (0, z1 - 4))] for x in (-1, 1)], ['timber'] * 3, ('planks', 'planks')), None))
    for k, names in zip((1, -1), o['papers']):
        for j, n in enumerate(names): posters(C, '%s_%d_%d' % (key, k, j), f, k, 2.6, *((-L / 2 + 10, -6) if j == 0 else (6, L / 2 - 10)), (n,), 48.0)


def sleepers(C, K, key, line, a, b, h, t, layer, F, o, r, tag):
    """old railway sleepers laid between uprights of rail"""
    w = min(5.0, t * .27); core(C, K, key, line, a, b, h, t, layer, 'timber', -w * .55, w * .55, h - 6, tag)
    for u, v in legs(line, a, b):
        n = max(1, round((v - u) / 112)); L = v - u; e = round(h / 9.8); q = h / e
        for k in range(n + 1):
            f = seat(C, line, min(max(u + L * k / n, u + 3.5), v - 3.5)); K.add('trim', *[f.bx(0, x * (w + 1.2), -18, 8.5, 1.6, h + 18 + 5, 'iron', 'u') for x in (-1, 1)], f.bx(0, 0, h - 8, 1.6, 2 * w + 1, 12, 'iron', 'u'))
            if o.get('rake'): K.add('trim', lean(f, F, 0, -t / 2 + 1.5, -8, -w - 1.5, h * .66, 3.6, 'iron'))
        for k in range(n):
            s0, s1 = u + L * k / n, u + L * (k + 1) / n; f = seat(C, line, (s0 + s1) / 2); g = [C.surf(*S.at_s(line, x)) - f.z for x in (s0 + 1, s1 - 1)]; dz = (g[1] - g[0]) / (s1 - s0)
            for i in range(-1 if abs(g[1] - g[0]) > 4 else 0, e):
                l = s1 - s0 - r.uniform(1.2, 3.2); d = r.uniform(-.7, .7); z = i * q; m = r.choice(('timber', 'timber', 'planks_d', 'cover')); y = w * r.uniform(.92, 1)
                K.add('trim', (*T.loft([[f.P(s, d + j * y, z + dz * s + c) for j, c in ((-1, .25), (1, .25), (1, q - .35), (-1, q - .35))] for s in (-l / 2, l / 2)], [m, m, m if i == e - 1 else 'fascia', m], (m, m)), (f.u[0], f.u[1], 0.0)))     # fascia: no strip of snow in every joint
    snowtop(C, line, a, b, h - .4, w, 0.0, 4.2)


def palisade(C, K, key, line, a, b, h, t, layer, F, o, r, tag):
    """round poles from the wood, stacked one on the other between pairs of stakes"""
    q = min(t / 2 - 2.6, 8.2); core(C, K, key, line, a, b, h, t, layer, 'log', -q * .45, q * .45, h - 9, tag); L = b - a; n = max(2, round((h - q) / (1.86 * q))); dz = (h - 2 * q) / (n - 1); f = seat(C, line, (a + b) / 2)
    for i in range(n): e = q * r.uniform(.93, 1.02); K.add('trim', f.roll(-L / 2 + r.uniform(0, 5), L / 2 - r.uniform(0, 5), r.uniform(-.6, .6), q + i * dz - (1.5 if i == 0 else 0), e, 'log' if i == n - 1 else 'bark', 'planks', 8, e * r.choice((1, .84))))
    for s in (-L / 2 + 13, 0, L / 2 - 13): K.add('trim', *[f.can(s, x * (q + 1.7), -14, 2.0, h + 14 + r.uniform(1, 11), 'log', 'planks', 6, 1.7) for x in (-1, 1)], f.bx(s, 0, h + 1.2, 1.0, 2 * q + 5, 1.0, 'iron'))
    snowtop(C, line, a + 6, b - 6, h - 1.6, q * .62, 0.0, 4.0)


def splint(C, K, key, line, a, b, h, t, layer, F, o, r, tag):
    """splinter wall the troops built before a door or a place where men gather: planks on both sides of posts, earth between them, sandbags on top"""
    w = t / 2; top = h - 27.0; core(C, K, key, line, a, b, h, t, layer, 'earth', -w + 4.4, w - 4.4, top - 1, tag)
    for u, v in legs(line, a, b):
        n = max(2, round((v - u) / 44)); L = v - u; e = round(top / 10.5); q = top / e
        for k in range(n + 1): f = seat(C, line, min(max(u + L * k / n, u + 2.5), v - 2.5)); K.add('trim', *[f.bx(0, x * (w - 1.4), -18, 5, 2.8, top + 18 + r.uniform(1, 6), 'log', 'u') for x in (-1, 1)])
        for x in (-1, 1):
            for i in range(e):
                s = u - .5
                while s < v - 1:
                    l = min(L / n * r.choice((2, 2, 3)), v + .5 - s); f = seat(C, line, s + l / 2); y = r.uniform(-.3, .3); z0 = -7 if i == 0 else i * q; K.add('trim', f.bx(0, x * (w - 3.5 + y), z0, l - .6, 1.7, (i + 1) * q - z0 - r.uniform(.3, 1.0), r.choice(('planks', 'planks', 'planks_d', 'cover')), '')); s += l
        for s in (u + .6, v - .6): f = seat(C, line, s); K.add('trim', *[f.bx(0, 0, i * q, 1.6, t - 5, q - .6, 'planks', '') for i in range(e)])
    rows(C, key, line, a, b, h, t, top, 27.0)


def rows(C, key, line, a, b, h, t, z, H):
    """courses of sandbags on top, at about their own shape"""
    k = max(.5, t / 38.0); n = max(1, round(H / (33.7 * k)))
    for u, v in legs(line, a, b):
        for i, (f, l, up, d) in enumerate(P_OUT.frames(C, line, u, v, 68.0 * k)):
            for q in range(n): P_OUT.Slot(C, f, '%s/bags%d_%d_%d' % (key, int(u), i, q)).fit('bagrow', 0, 0, z + up + q * H / n - 1.5, l * 1.03, t * 1.0, H / n + 1.5, 180 * ((i + q) % 2))


def blocks(C, K, key, line, a, b, h, t, layer, F, o, r, tag):
    """cast concrete blocks set by crane, sandbags on them"""
    H = h - 27.0; core(C, K, key, line, a, b, h, t, layer, 'concrete', -t * .2, t * .2, H - 3, tag); m = max(1, round(H / 48))
    for u, v in legs(line, a, b):
        for j in range(m):
            for i, (f, l, up, d) in enumerate(P_OUT.frames(C, line, u, v, 116.0)): e = 5 if j == 0 else 0; P_OUT.Slot(C, f, '%s/block%d_%d_%d' % (key, int(u), j, i)).fit('block', r.uniform(-1, 1), r.uniform(-.6, .6), j * H / m - e, l - (2.5 if j else 0), t - (.8 if j else 0), H / m + (up if j == 0 else 0) + e, 90 + 180 * (i % 2))
    rows(C, key, line, a, b, h, t, H, 27.0)


def filled(name, mat, step, top=10.0, sink=.985, **kw):
    """models of a stack along the wall"""
    def f(C, K, key, line, a, b, h, t, layer, F, o, r, tag):
        core(C, K, key, line, a, b, h, t, layer, mat, -t * .16, t * .16, h - top, tag)
        for u, v in legs(line, a, b):
            for i, (g, l, up, d) in enumerate(P_OUT.frames(C, line, u, v, step)): P_OUT.Slot(C, g, '%s/%s%d_%d' % (key, name, int(u), i)).tile(name, l - 1, t, h + up, turn=180 * ((i + (F < 0)) % 2), most=1, sink=sink, **kw)
    return f


bales, cords, logs = filled('bales', 'straw', 150.0), filled('firewood', 'planks_d', 106.0, 16.0), filled('logs', 'log', 150.0, 16.0, .80, tiers=3)


def shed(C, K, key, line, a, b, h, t, layer, F, o, r, tag):
    """split wood stacked under a sheet roof on posts"""
    w = t / 2; H = h - 17.0; core(C, K, key, line, a, b, h, t, layer, 'planks_d', -t * .16, t * .16, H - 10, tag)
    for u, v in legs(line, a, b):
        L = v - u; f = seat(C, line, (u + v) / 2); n = max(1, round(L / 100))
        for i, (g, l, up, d) in enumerate(P_OUT.frames(C, line, u + 3, v - 3, 100.0)): P_OUT.Slot(C, g, '%s/wood%d_%d' % (key, int(u), i)).tile('firewood', l - 1, t - 3, H + up, turn=180 * (i % 2), most=1, tiers=2)
        for k in range(n + 1):
            g = seat(C, line, u + 3 + (L - 6) * k / n); K.add('trim', g.bx(0, 0, h - 14, 3.2, t, 4, 'timber'), *[g.bx(0, x * (w - 1.8), -14, 5, 3.6, h + 14 - (9 if x == F else 3), 'timber', 'u') for x in (-1, 1)])
        e, za, zb = w + 7, h - 2, h - 10; p, q = (za, zb) if F > 0 else (zb, za)                   # falls to the good side
        ring = lambda s: [f.P(s, d, z) for d, z in ((-e, p), (e, q), (e, q + 2.2), (-e, p + 2.2))]
        K.add('trim', (*T.loft([ring(-L / 2 - 6), ring(L / 2 + 6)], ['planks', 'planks', 'r_tin', 'planks'], ('planks', 'planks')), None))


def ruin(C, K, key, line, a, b, h, t, layer, F, o, r, tag):
    """what stands of a house wall: ragged top, toothed ends, plaster still on in places, bricks at its foot"""
    w = t / 2; core(C, K, key, line, a, b, h, t, layer, 'brick_r', -w + .6, w - .6, h - 2, tag); L = S.cum(line)[-1]; E = 5.6
    for u, v in legs(line, a, b):
        s, z = u, r.choice((0, E))
        while s < v - 1:                                                                        # broken courses above the design's height
            l = min(r.uniform(9, 21), v - s); l = v - s if v - s - l < 7 else l; f = seat(C, line, s + l / 2); end = s < u + 14 or s > v - 26; z = max(0, min(34, z + r.choice((-2, -1, -1, 1, 1, 2)) * E)); q = r.choice((0, E)) if end else z
            K.add('trim', f.bx(0, r.uniform(-.3, .3), h - 4, l, t - r.uniform(0, 1.2), q + 4.5, 'brick_r', 'u')); s += l
        for s, k in ((u, -1), (v, 1)): f = seat(C, line, s); K.add('trim', *[f.bx(k * 1.2, 0, i * E, r.uniform(3, 9), t - .4, E - .5, 'brick_r', '') for i in range(0, int((h - 8) / E), 2)])
        f = seat(C, line, (u + v) / 2); l = v - u; d0, d1 = sorted((F * (w - .7), F * (w + .5)))
        m = max(4, round((l - 12) / 7)); lo, hi, z0, z1, bare = [], [], r.uniform(8, 30), h - r.uniform(10, 30), 0      # plaster: one skin over the wall, its edges wander, holes where it fell off
        for i in range(m + 1):
            z0 = min(max(5, z0 + r.choice((-15, -7, -3, 2, 4, 9, 17))), h * .55); z1 = max(min(h - 7, z1 + r.choice((-19, -8, -3, 2, 4, 9, 14))), h * .45); lo.append(z0); hi.append(z1)
        X = [-l / 2 + 6 + (l - 12) * i / m + (r.uniform(-2, 2) if 0 < i < m else 0) for i in range(m + 1)]
        for i in range(m):
            if bare > 0: bare -= 1; continue
            if r.random() < .10: bare = r.choice((0, 1, 2)); continue
            if hi[i] - lo[i] > 7 and hi[i + 1] - lo[i + 1] > 7: K.add('trim', f.plate([(X[i], lo[i]), (X[i + 1], lo[i + 1]), (X[i + 1], hi[i + 1]), (X[i], hi[i])], d0, d1, 'e_render', ''))
        for j, (s, x, d) in enumerate(((u, -6, r.uniform(-8, 8)), (v, 6, r.uniform(-8, 8)), ((u + v) / 2, r.uniform(-30, 30), F * (w + 15)))):
            g = seat(C, line, s); c = g.at(x, d)
            if not C.may_dress(S.rect(c, (30, 30), g.yaw), 14): C.prop(RUBBLE, (*c, C.surf(*c) - .4), r.uniform(0, 360), r.uniform(.55, .8), '%s/rubble%d_%d' % (key, int(u), j), '0', rendercolor='172 128 112', disableshadows='1')


def piers(C, K, key, line, a, b, h, t, layer, F, o, r, tag):
    """a massive gate pier of cut stone"""
    import town_walls as W
    pts, g, lo, _ = W.run(line, a, b, C, t); L = b - a; f = seat(C, line, (a + b) / 2); f.z = min(g); body(C, pts, g, lo, h, t, layer, tag, key); top = max(g) - f.z + h; low = min(lo) - f.z - 44
    K.add(layer, S.ribbon(pts, t - 5, [q - 24 for q in lo], [q + h for q in g], 'ashlar', None)); cap = [[f.P(x * (L + 3) / 2 * k, y * (t + 2) / 2 * k, top + z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, k in ((6, 1), (17, .22))]
    K.add('trim', f.bx(0, 0, low, L, t, 14 + max(g) - f.z - low, 'plinth', 'u'), f.bx(0, 0, top - 16, L - 1, t - 2, 5, 'sill'), f.bx(0, 0, top, L + 7, t + 6, 6, 'sill'), (*T.loft(cap, ['sill'] * 4, ('sill', 'sill')), None))


KIND = dict(boards=boards, hoarding=hoarding, corr=corr, notice=notice, sleepers=sleepers, palisade=palisade, splint=splint, blocks=blocks, bales=bales, cords=cords, logs=logs, shed=shed, ruin=ruin, piers=piers)


# ---------------------------------------------------------------- called by town_walls
def ready(C): return C.look == 'full' and P_OUT.ready(C)


def build(C, w):
    """one wall of the layout as the thing LOOK says. False: town_walls builds its plain wall"""
    q = LOOK.get(w['id'])
    if not q or not ready(C): return False
    line = [tuple(map(float, p[:2])) for p in w['line']]; h, t = float(w['h']), float(w['t']); L = S.cum(line)[-1]; key = 'wall/' + w['id']; layer = 'world' if h >= 110 else 'detail'; ns = S.spans(L, [(S.arc(line, g)[0], g[2]) for g in w.get('gaps', ())])
    if not ns: return False
    K = Kit(C, key, seat(C, line, L / 2).u); F = face(C, line, 0, L, q[1])
    for i, (a, b) in enumerate(ns): KIND[q[0]](C, K, key + ('' if i == 0 else '/%d' % i), line, a, b, h, t, layer, F, q[1], C.rng('town/extra/%s/%d' % (w['id'], i)), w['id'])
    K.write(); n = C.__dict__.setdefault('_wx', {}); n[q[0]] = n.get(q[0], 0) + 1; return True


def after(C):
    if not ready(C): return
    n = gates(C), end_posts(C), heaps(C), slalom(C); turf(C); mill(C); landing(C)
    C.note('walls_extra: %s; %d gate leaves, %d end posts, %d heaps of field stones, %d slalom walls marked' % (', '.join('%s %d' % q for q in sorted(C.__dict__.get('_wx', {}).items())), *n))


# ---------------------------------------------------------------- gates, ends, marks
def leaf(K, f, l, h, kind):
    """one gate leaf from its hinge (s = 0) along s"""
    if kind == 'mesh':
        m = 'gutter'; K.add('trim', *[f.bx(s, 0, 7, 2.6, 2.2, h - 7, m) for s in (1.3, l - 1.3)], *[f.bx(l / 2, 0, z, l, 2.2, 2.4, m) for z in (7, h * .52, h - 2.4)], f.bar(2, 9, l - 2, h * .5, 2, .9, m, -.9, ''))
        v = [f.P(s, 0, z) for s, z in ((2, 9), (l - 2, 9), (l - 2, h - 3), (2, h - 3))]; K.add('deco', (v, [[0, 1, 2, 3]], ['mesh']), (v, [[3, 2, 1, 0]], ['mesh']))
    else:
        m = 'planks'; K.add('trim', *[f.bx(s, 0, 6, 4.6, 3.4, h - 5, m) for s in (2.3, l - 2.3)], *[f.bx(l / 2, .1, 9 + (h - 16) * k / 4, l - 2, 1.6, 5.2 - .3 * k, m) for k in range(5)], f.bar(4, 10, l - 5, h - 6, 4.2, 2.4, m, .8, ''))
    K.add('trim', *[f.can(-1.6, 0, z, 1.5, 5, 'iron', n=6) for z in (14, h - 14)])


def gates(C):
    """a gap in a wall is a gateway: two posts, and the leaves stand open along the wall where there is room"""
    n = 0; KK = tiled(C, 'wall/gates'); W = {w['id']: w for w in C.d['walls']}
    for i, kind in GATE.items():
        w = W.get(i)
        if not w: continue
        line = [tuple(map(float, p[:2])) for p in w['line']]; L = S.cum(line)[-1]; t, h = float(w['t']), float(w['h']); K = KK(line[0]); F = -face(C, line, 0, L, {}); own = i in LOOK and LOOK[i][0] != 'piers'; bank = t > 40 and i not in LOOK
        for g in w.get('gaps', ()):
            if len(g) > 3: continue                                                                               # a section that breaks stands in it
            c = S.arc(line, g)[0]
            for e in (-1, 1):
                s = c + e * g[2] / 2; room = s if e < 0 else L - s; l = min(g[2] / 2 - 4, room - (12 if bank else 4)); H = min(h - 12, 92.0 if kind == 'mesh' else 62.0)
                if room < 8: continue
                q = seat(C, line, s + e * 5)
                if own or bank: mt, x, y = 'timber' if kind == 'farm' else 'iron', 9.5 if bank else 8, F * (t / 2 + 1.5) if bank else 0; K.add('trim', q.bx(0, y, -20, x, x, h + 26, mt, 'u'), q.bx(0, y, h + 6, x + 2.4, x + 2.4, 2.4, mt))
                if l < 34: continue
                f = Fr(q.at(e * 8.4 if bank else 0, F * (t / 2 + (5.4 if bank else 4.6))), q.yaw + (0 if e > 0 else 180), q.z); u = C.surf(*f.at(l, 0)) - f.z                  # folded back flat along the wall
                if abs(u) > 9 or C.hits(S.rect(f.at(l / 2, 0), (l, 5), f.yaw), q.z + 6, q.z + H, skip=(i,)): continue
                f.z += max(0, u); leaf(K, f, l, H, kind); K.add('trim', *[f.bx(-1.6, -e * F * 2.4, z, 2.2, 6.5, 2.2, 'iron') for z in (15, H - 13)]); n += 1
    [K.write() for K in KK.all.values()]
    return n


def tiled(C, key):
    """one kit for a square of 1,280 u, so that small things of many walls share a mesh: f(point) -> Kit"""
    D = {}
    def f(p):
        k = int(p[0] // 1280), int(p[1] // 1280)
        if k not in D: D[k] = Kit(C, '%s/%d,%d' % (key, *k), (1.0, 0.0))
        return D[k]
    f.all = D; return f


def end_posts(C):
    """a cast post where a wall of panels ends in the air"""
    import town_walls as W
    n = 0; KK = tiled(C, 'wall/ends')
    for w in C.d['walls']:
        if w['id'] in LOOK or W.style(C, w)[0] != 'panel' or 'last piece' in w.get('note', '') or w['h'] > 200: continue
        line = [tuple(map(float, p[:2])) for p in w['line']]; L = S.cum(line)[-1]; h, t = float(w['h']), float(w['t']); y = t / 2 + 2
        for s, e in ((0.0, -1), (L, 1)):
            f = seat(C, line, s); u = (f.u[0] * e, f.u[1] * e)
            if W.buried(C, w['id'], S.at_s(line, s), u): continue
            if any(abs(S.arc(line, q)[0] - s) < q[2] / 2 + 6 for q in w.get('gaps') or ()): continue          # the wall ends in a hole: its section brings its own post
            g = lambda z, q, c=1.6: [f.P(e * -3 + a, b, z) for a, b in ((-7 + c, -y + q), (7 - c, -y + q), (7, -y + q + c), (7, y - q - c), (7 - c, y - q), (-7 + c, y - q), (-7, y - q - c), (-7, -y + q + c))]
            KK(f.a).add('trim', (*T.loft([g(-20, 0), g(h + 6, 0), g(h + 9, 2)], ['concrete'] * 8, ('concrete', 'sill')), None)); n += 1
    [K.write() for K in KK.all.values()]
    return n


def heaps(C):
    """where a field bank ends in the open its facing has come loose and what the plough turned up was thrown on: boulders and stones round the end"""
    import town_walls as W
    n = 0
    for w in C.d['walls']:
        if W.style(C, w)[0] != 'bank': continue
        line = [tuple(map(float, p[:2])) for p in w['line']]; L = S.cum(line)[-1]; t = float(w['t']); r = C.rng('town/heap/' + w['id'])
        for s, e in ((0.0, -1), (L, 1)):
            f = seat(C, line, s); u = (f.u[0] * e, f.u[1] * e)
            if W.buried(C, w['id'], S.at_s(line, s), u): continue
            for j, (out, d, k) in enumerate(((9, r.uniform(-6, 6), .44), (11, r.choice((-1, 1)) * 21, .31), (-22, r.choice((-1, 1)) * (t / 2 + 8), .29), (24, r.uniform(-14, 14), .17))):
                c = f.at(e * out, d); k *= r.uniform(.88, 1.12); q = S.rect(c, (60 * k, 46 * k), f.yaw)
                if C.hits(q, C.surf(*c) + 4, C.surf(*c) + 40, skip=(w['id'],)) or C.may_dress(S.rect(f.at(e * max(out, 12 + 23 * k), d), (30 * k, 30 * k), f.yaw), 14): continue
                P_OUT.Slot(C, Fr(c, r.uniform(0, 360), C.surf(*c)), 'wall/%s/stones%d_%d' % (w['id'], e, j)).raw('rock', 0, 0, -9 * k, k, 0, (r.uniform(-9, 9), r.uniform(-9, 9)), '0', disableshadows='1'); n += j == 0
    return n


def coping(K, at, a, b, hf, h, r):
    """the top course of a field bank: flat, roughly squared stones laid along both faces and round free ends, 7 to 9 u high, their front 1 to 2.6 u proud of the wall. at(s, y, z) = place; seen, not touched. -> how many"""
    n = 0; IN = 11.0
    def stone(q, w, z0, z1):
        """q = four corners (s, y) seen from above, the front edge first; w = how far the upper edge is drawn in"""
        c = (sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4); up = [(p[0] + (c[0] - p[0]) * w, p[1] + (c[1] - p[1]) * w) for p in q]
        V = [at.free(*p, z0) for p in q] + [at.free(*p, z1 - 1.6) for p in q] + [at.free(*p, z1 + r.uniform(-.5, .5)) for p in up]; F = []
        for i in range(4):
            j = (i + 1) % 4
            if i != 2: F.append([i, j, j + 4, i + 4])                                   # not the back: it lies in the earth
            F.append([i + 4, j + 4, j + 8, i + 8])
        F += [[8, 9, 10, 11], [3, 2, 1, 0]]; import numpy as np
        A, B, D = (np.array(V[k]) for k in (8, 9, 10))
        if np.cross(B - A, D - A)[2] < 0: F = [f[::-1] for f in F]
        K.add('trim', (V, F, ['ashlar' if r.random() < .3 else 'rubble'] * len(F)))
    for y in (-1, 1):
        s = a - 1.5
        while s < b + 1.5 - 1:
            l = r.uniform(20, 44); l = b + 1.5 - s if b + 1.5 - s - l < 14 else l; o = r.uniform(1.0, 2.6); g = r.uniform(.2, .6)
            stone([(s + g, y * (hf + o)), (s + l - g, y * (hf + o + r.uniform(-.5, .5))), (s + l - g, y * (hf - IN)), (s + g, y * (hf - IN))], .035, h - r.uniform(7.0, 9.0), h + r.uniform(.8, 2.0)); s += l; n += 1
    for e, s0 in ((-1, a), (1, b)):                                                     # across the ends, between the two rows
        y = -hf + IN + .4; m = 2 * hf - 2 * IN - .8; k = max(1, round(m / 26)); l = m / k
        for i in range(k): o = r.uniform(1.0, 2.4); y0 = y + i * l; stone([(s0 + e * o, y0 + .3), (s0 + e * o, y0 + l - .3), (s0 - e * IN, y0 + l - .3), (s0 - e * IN, y0 + .3)], .035, h - r.uniform(7.0, 9.0), h + r.uniform(.8, 2.0)); n += 1
    return n


def turf(C):
    """the field banks: walls of field stones with an earth core. The stones go up to a clean top course (coping()); behind it the earth lies as a low dome under snow, which reaches over the stones here and
    there. Nothing of the earth hangs in front of the stones: that looked like a hide thrown over the wall. The first rows (detail, touched) hide behind the top course; what is higher is only seen (deco).
    Grass and thorns: green.py banks()"""
    import numpy as np, town_walls as W, winter
    if not winter.LK.SNOW: return
    B, D = winter.Bag(C, 'bankturf', 'detail'), winter.Bag(C, 'banktop', 'deco', cell=2048); T_ = winter.X.MATS['g_dirt'][1]; cl = lambda v, a=0.0, b=1.0: max(a, min(b, v)); n_ = dict(walls=0, stones=0); KK = tiled(C, 'wall/coping')

    def sheet(G, V, F, U, A, K, sm):
        """corners, faces, and for each face corner its place in the picture, paint, tint: everything in the one material, so that it stays in one mesh a tile"""
        c = np.mean(V, 0); o = G.G.setdefault(('g_dirt', True, *(int(q // G.cell) * G.cell for q in c[:2]), sm), ([], [], [], [], [])); k = len(o[0]); o[0].extend(tuple(map(float, q)) for q in V)
        for f, u, a, t in zip(F, U, A, K): o[1].append([k + i for i in f]); o[2].append(u); o[3].extend([(*q, 0.0) for q in a]); o[4].extend([(*(min(1.0, w * x) for w, x in zip(winter.WHITE, q)), 1.0) for q in t]); G.tris += len(f) - 2
        G.n += 1

    def skin(G, P, uv, paint, tint, sm=70.0, keep=None):
        """P [column][row] round the bank, the last column is the first again; faces look outwards"""
        n, m = len(P) - 1, len(P[0]); V = [q for c in P[:-1] for q in c]; F, U, A, K = [], [], [], []
        for i in range(n):
            for j in range(m - 1):
                if keep and not keep(i, j): continue
                q = []
                for e in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                    if all(math.dist(P[e[0]][e[1]], P[g[0]][g[1]]) > .05 for g in q): q.append(e)
                if len(q) < 3: continue
                a, b, c = (np.array(P[e[0]][e[1]]) for e in q[:3])
                if np.linalg.norm(np.cross(b - a, c - a)) < .05: continue
                F.append([(e[0] % n) * m + e[1] for e in q]); U.append([uv(*e) for e in q]); A.append([paint(*e) for e in q]); K.append([tint(*e) for e in q])
        if F:
            use = {i: k for k, i in enumerate(sorted({i for f in F for i in f}))}; sheet(G, [V[i] for i in use], [[use[i] for i in f] for f in F], U, A, K, sm)

    for w in C.d['walls']:
        if W.style(C, w)[0] != 'bank' or w['t'] < 40: continue
        line = [tuple(map(float, p[:2])) for p in w['line']]; L = S.cum(line)[-1]; h, hf = float(w['h']), w['t'] / 2; r = C.rng('town/bankturf/' + w['id'])
        for a, b in S.spans(L, [(S.arc(line, g)[0], g[2]) for g in w.get('gaps', ())]):
            def field(k, lo, hi):
                """uneven in two directions: f(along, across), about +-1"""
                q = [(2 * math.pi / r.uniform(lo, hi), r.uniform(0, 6.28), r.uniform(0, 6.28), r.uniform(.5, 1)) for _ in range(k)]; n = sum(e[3] for e in q) * .6; return lambda x, y: sum(c * math.sin(f * (x * math.cos(g) + y * math.sin(g)) + e) for f, g, e, c in q) / n
            big, mid, fine, white, soil, sag, torn = field(5, 90, 320), field(6, 34, 110), field(6, 17, 40), field(6, 60, 230), field(6, 40, 170), field(5, 110, 420), field(6, 26, 74); foot = [r.uniform(.56, .74) for _ in (0, 1)]; wide = [.3 if q > 1 and q < L - 1 else 1.0 for q in (a, b)]              # beside a gateway the end stays slim
            bend = [q for q in S.cum(line) if a + 24 < q < b - 24]; st = sorted({a, a + 7.0, a + 17.0, b - 17.0, b - 7.0, b, *bend, *[q for q in S.stations(line, a, b, 10.5) if a + 24 < q < b - 24 and all(abs(q - c) > 15 for c in bend)]}); Q = [S.at_s(line, q) for q in st]; Lf, _ = S.offsets(Q, 1.0); _, g0, _, s0 = W.run(line, a, b, C, w['t']); X_ = np.array([(*q, l[0] - q[0], l[1] - q[1], float(np.interp(s, s0, g0))) for s, q, l in zip(st, Q, Lf)]); n_['walls'] += 1      # bend: room, so that columns do not cross on its inner side
            def at(s, y, z):
                """s along, y to the left of the middle, z over the ground there"""
                s = cl(s, a, b); q = [float(np.interp(s, st, X_[:, k])) for k in range(5)]; return (q[0] + q[2] * y, q[1] + q[3] * y, q[4] + z)
            def free(s, y, z):
                p = at(s, y, z); e = ends[0] if s < a else ends[1] if s > b else (0.0, 0.0); q = max(a - s, s - b, 0.0); return (p[0] + e[0] * q, p[1] + e[1] * q, p[2])
            at.free = free
            ends = [tuple(np.subtract(S.at_s(line, a), S.at_s(line, a + 4)) / 4), tuple(np.subtract(S.at_s(line, b), S.at_s(line, b - 4)) / 4)]; col = []                       # (s, side -1..1, bulge of a round end, is it on an end, which end)
            col += [(s, -1.0, 0.0, None) for s in st]; col += [(b, y, 1 - y * y, 1) for y in (-.56, 0.0, .56)]; col += [(s, 1.0, 0.0, None) for s in st[::-1]]; col += [(a, y, 1 - y * y, 0) for y in (.56, 0.0, -.56)]; col.append(col[0]); P, rows, base = [], [], []
            for i, (s, y, e, k) in enumerate(col):
                corner = k is None and s in (a, b); near = min(s - a, b - s); f = foot[0] if s - a < b - s else foot[1]; lo = cl(.46 + .17 * sag(s, y * 300) + .07 * torn(s, y * 300) + .035 * mid(s, y * 300), .16, .80); t = cl(near / 52.0); t = t * t * (3 - 2 * t); lo = h * (f + .05 * y + (lo - f) * t); H = h - lo; g_ = wide[0] if s - a < b - s else wide[1]; e *= g_; heap = (1 - cl(near / 46.0)) * g_; row = []; u2 = []
                for d, z in ((-5.0, h - 7.0), (-4.8, h - 4.5), (-4.6, h - 2.0), (-4.6, h + .2), (-5.0, h + 1.6), (-6.2, h + 3.2), (-8.0, h + 4.8), (-13.0, h + 6.8), (-hf, h + 8.6)):
                    j = len(row); q = cl(-d, 0.0, (b - a) / 2) if j > 6 else 0.0; s1 = cl(s, a + q, b - q); Y = y * (hf + max(0.0, h + 2 - z)) if j < 7 else y * (hf + d); rough = 1.7 * mid(s, Y) + 1.6 * fine(s, Y)
                    if 3 <= j <= 6: d = cl(d + .55 * rough + .5 * big(s, Y), -11.0, -3.4); z += .5 * fine(s + 50, Y)      # an uneven edge behind the stones
                    elif j > 6: z = max(h + 4.2, z + (1.0 * mid(s1, Y) + 1.8 * big(s1, Y)) * (1 if near > 20 or j > 7 else .4))
                    if j < 7:
                        p = at(s, y * hf, z); o = np.array(ends[k] if k is not None else (0.0, 0.0)); m = X_[st.index(s)][2:4] * (1 if y > 0 else -1) if k is None else np.zeros(2); o = m + np.array(ends[0 if s == a else 1]) if corner else m if k is None else o + X_[0 if k == 0 else -1][2:4] * y * .35; o = o * (.55 if corner else 1.0); p = (p[0] + o[0] * d, p[1] + o[1] * d, p[2])
                    else: p = at(s1, Y, z); o = np.zeros(2)
                    row.append(p); u2.append((s1, Y, o, z))
                P.append(row); rows.append(u2); base.append((lo, h, near))
            U = [0.0]
            for i in range(1, len(P)): U.append(U[-1] + max(4.0, math.dist(P[i][5][:2], P[i - 1][5][:2])))
            k_ = 1 / (T_ * .62); flat = (0, 11, 27); uv = lambda i, j: (U[i] * k_, (-(P[i][j][2] - X_[0][4]) if j < 7 else -(h + flat[j - 6])) * k_)
            def paint(i, j):
                s, Y, _, z = rows[i][j]; q = soil(s, Y); grass = (.2, .3, .4, .5, .6, .7, .75, .7, .7)[j]; shelf = (-.25, -.12, -.10, -.08, .02, .16, .34, .45, .5)[j]; lee = rows[i][j][2][0] if j < 7 else 0
                share = cl((white(s + 20, Y) + .55 * torn(s, Y + 40) + .10 + 2.0 * shelf + .22 * lee) * 1.1, 0, .94); return cl(1.0 - grass * (.62 + 1.15 * q + .5 * fine(s + 90, Y))), float(winter.WM.paint_for('g_dirt', share)), cl(max(.55 * mid(s + 90, Y) - .05, (.55, .45, .2)[j] + .2 * fine(s, Y)) if j < 3 else .55 * mid(s + 90, Y) - .05, 0, .9)
            def tint(i, j): s, Y, _, _ = rows[i][j]; g = (.72, .95, 1.12, 1.2, 1.24, 1.28, 1.2, 1, 1)[j] * (.94 + .12 * mid(s + 33, Y)); return (g, g * .985, g * .96)
            cut = lambda j0, j1: ([p[j0:j1] for p in P], lambda i, j: uv(i, j + j0), lambda i, j: paint(i, j + j0), lambda i, j: tint(i, j + j0)); skin(B, *cut(0, 7)); skin(D, *cut(6, 9))
            SN, TH = [], []                                                              # snow: the same surface again, lifted by its thickness; below 0 it is under the earth
            for i, p in enumerate(P):
                lo, _, near = base[i]; q5, q6 = np.array(p[5]), np.array(p[6]); line_ = []; th = []
                for j, q, thick in ((4, np.array(p[4]), -.8), (5, q5, .7), (5.5, (q5 + q6) / 2, 1.7), (6, q6, 2.6), (7, np.array(p[7]), 3.8), (8, np.array(p[8]), 4.4)):
                    s, Y, o, _ = rows[i][min(8, int(j + .5))]; t = cl(thick + 4.6 * white(s, Y) + 1.7 * torn(s + 70, Y) + .9 * float(o[0]) + 1.0, -1.8, 7.0); t = min(7.0, t + 2.2 * (1 - near / 30.0)) if near < 30 and j > 5 else t; side = (.80, .62, .60, .55, .12, 0)[len(line_)]; line_.append((q[0] + o[0] * t * side, q[1] + o[1] * t * side, q[2] + t * (.45, .62, .75, .9, 1, 1)[len(line_)])); th.append(t)
                SN.append(line_); TH.append(th)
            v = [-w_ for w_ in (30, 14, 8, 0, 11, 27)]; skin(D, SN, lambda i, j: (U[i] / T_, v[j] / T_), lambda i, j: (0, 1, 0), lambda i, j: (1, 1, 1), 70.0, lambda i, j: max(TH[i][j], TH[i + 1][j], TH[i][j + 1], TH[i + 1][j + 1]) > 0)
            n_['stones'] += coping(KK(at((a + b) / 2, 0, 0)), at, a, b, hf, h, r)
    [K.write() for K in KK.all.values()]
    C.note('walls_extra: field banks: %d lengths of earth, %d stones in their top course; %d + %d triangles, %d + %d meshes' % (n_['walls'], n_['stones'], B.tris, D.tris, B.write(), D.write()))


def slalom(C):
    """the walls a car winds through at the checkpoint: striped boards at their ends and along them, lamps on the corners, the notice on the first one a driver meets"""
    n = 0
    for w in C.d['walls']:
        if not w['id'].startswith('E_sl'): continue
        line = [tuple(map(float, p[:2])) for p in w['line']]; L = S.cum(line)[-1]; h, t = float(w['h']), float(w['t']); f = seat(C, line, L / 2); K = Kit(C, 'wall/%s/marks' % w['id'], f.u); y = t / 2; q = max(4, round((L - 16) / 22)); l = (L - 16) / q; z = h - 34
        for d in (-1, 1):
            d0, d1 = sorted((d * (y - 1.5), d * (y + 1.1)))
            for k in range(q): s = -(L - 16) / 2 + l * k; a, b = 5.0 if k else 0.0, 5.0 if k < q - 1 else 0.0; K.add('trim', f.plate([(s - a, z), (s + l - b, z), (s + l + b, z + 13), (s + a, z + 13)], d0, d1, 'red' if k % 2 else 'white', ''))   # red and white by turns, slanted like on every barrier
        for e in (-1, 1):
            x = e * (L / 2 - 8); K.add('trim', *[f.bx(e * (L / 2 + 1.0), 0, 26 + k * 13, 2.2, 13, 13.05, 'white' if k % 2 else 'red') for k in range(5)], f.bx(x, 0, h, 7, 7, 3, 'iron', 'u'), f.can(x, 0, h + 3, 3.0, 7, 'yellow', 'iron', 8), f.can(x, 0, h + 10, 3.4, 1.4, 'iron', n=8))
        o = {'E_sl1': (1, 'customs'), 'E_sl2': (1, 'border'), 'E_sl3': (-1, 'customs'), 'E_sl4': (-1, 'border')}.get(w['id'])
        if o: k = 1 if f.n[0] * o[0] < 0 else -1; b = o[1] == 'border'; K.add('trim', f.bx(0, k * (y + .4), 38, 40, 1.6, 44, 'planks')); posters(C, w['id'], f, k, y + 1.2, -22, 22, (o[1],), 41 if b else 48)
        K.write(); n += 1
    return n


# ---------------------------------------------------------------- the mill
WHEEL = 'models/props/de_inferno/hr_i/water_wheel/water_wheel.vmdl'          # stock: axle along x from the wall outwards, radius 112.6, 49.8 wide


def mill(C):
    """B_sluice is the wheel house of the mill: the undershot wheel on its river side, the race walled off from the river, sluice gate and rack before it, the miller's footboard along the wall.
    (The wheel of town_marks.wheel_at_mill never came: it looks for the word 'sluice' in the note, which has 'wheel house'.)"""
    i, b = next(((k, q) for k, q in enumerate(C.d['buildings']) if q['id'] == 'B_sluice'), (0, None))
    if not b or not b.get('box'): return
    x0, y0, x1, y1 = b['box']; wl = max(q['z'] for q in C.d['water']); K = Kit(C, 'mill/race', (1.0, 0.0)); f = Fr(((x0 + x1) / 2, y0), 0.0, wl); r = C.rng('town/mill'); hw = (x1 - x0) / 2; k = .6; R = 112.6 * k; cx = -4.0; zc = R - 15.0; out = 46.0      # d counts away from the house, over the river
    C.prop(WHEEL, (*f.at(cx, 7), wl + zc), 270.0, k, 'mill/wheel', '0'); ring = lambda c, d, z, q, n: [f.P(c + q * math.cos(2 * math.pi * j / n), d, z + q * math.sin(2 * math.pi * j / n)) for j in range(n)]
    axle = lambda a, c, q, m: (*T.loft([ring(cx, a, zc, q, 10), ring(cx, c, zc, q, 10)], [m] * 10, (m, m)), None); K.add('trim', axle(-1, 50, 4.2, 'timber'), axle(36, 39, 5.4, 'iron'), axle(1.5, 4.5, 9, 'iron'))
    g = lambda s, d: C.surf(*f.at(s, d)) - wl; lo = min(g(s, out) for s in (-hw - 4, -hw / 2, 0, hw / 2, hw + 24)) - 12                       # the wall between race and river, 12 u over the water; its pier carries the axle
    K.add('detail', f.bx(10, out, lo, 2 * hw + 28, 9, 9 - lo, 'ashlar', 'u'), f.bx(cx, out, 9, 26, 10, zc - 15, 'ashlar', 'u')); K.add('trim', f.bx(10, out, 9, 2 * hw + 31, 12, 4, 'sill'), f.bx(cx, out, zc - 7, 30, 13, 4, 'timber'), f.bx(cx, out, zc + 4, 17, 9, 3, 'iron'), *[f.bx(cx + s, out, zc - 4, 3, 8, 9, 'iron') for s in (-7, 7)])
    q = f.solid(-hw - 4, hw + 24, out - 5, out + 5); C.solid(q, wl + lo, wl + 13, 'mill race', 'detail'); q = S.ccw(f.solid(cx - R * .94, cx + R * .94, 3, 40)); C.solid(q, wl - 30, wl + zc + R * .8, 'mill wheel', 'detail'); T.mesh(C, S.prism(q, wl - 40, wl + zc + R * .86, 'clip'), 'clip', 'mill/wheel/clip')
    # sluice gate upstream (east) of the wheel: two posts, head beam, a gate of planks half up in its grooves, two toothed bars and the winch between them
    s, zt, mid = hw + 13.0, 78.0, out / 2 - 1.5; K.add('trim', *[f.bx(s, d, lo, 7, 7, zt - lo, 'timber', 'u') for d in (4.0, out - 7.0)], f.bx(s, mid, zt, 9, out + 5, 7, 'timber'), f.bx(s, mid, 6, 3, out - 17, 26, 'planks'), *[f.bx(s - 2.1, mid, z, 1.4, out - 17, 3.5, 'iron') for z in (10, 25)])
    for d in (15.0, 27.0): K.add('trim', f.bx(s, d, 30, 2.6, 2.6, 82, 'iron'), *[f.bx(s + 1.8, d, 58 + 5 * j, 1.3, 2.4, 2.2, 'iron') for j in range(10)])
    hand = [[f.P(s + 8 + a, 21 + 9.5 * math.cos(math.pi * j / 6), 89 + 9.5 * math.sin(math.pi * j / 6)) for j in range(12)] for a in (0, 1.6)]; K.add('trim', f.bx(s, 21, 86, 6, 26, 5, 'timber'), f.bx(s + 5, 21, 87.8, 8, 2.2, 2.2, 'iron'), (*T.loft(hand, ['iron'] * 12, ('iron', 'iron')), None))
    for j in range(9): d = 7.5 + j * 3.7; K.add('trim', (*T.loft([[f.P(s + 12 + a + x, d + y, z) for x, y in ((-.6, -.6), (.6, -.6), (.6, .6), (-.6, .6))] for a, z in ((17, -22), (2, 27))], ['iron'] * 4, ('iron', 'iron')), None))        # rack: keeps ice and branches off the wheel
    K.add('trim', f.bx(s + 14.5, mid, 25, 3, out - 9, 3, 'iron'))
    # footboard along the house to the gate, at the sill of the wheel house's door, with a rail to the water
    e = Fr((x1, (y0 + y1) / 2), 90.0, wl); n = (y1 - y0) / 2; dz = float(C.R.bz[i]) - wl + .5; a0, a1 = -n - 1.0, n - 44.0; o = 1 if e.at(0, 10)[0] > x1 else -1; s = a0
    while s < a1 - 2: l = min(r.uniform(9, 11.5), a1 - s); K.add('trim', e.bx(s + l / 2, o * 17, dz - 3 - r.uniform(0, .5), l - .8, 32 + r.uniform(-1.5, 1.5), 3, 'planks', '', (e.n[0], e.n[1], 0.0))); s += l
    K.add('trim', *[e.bx((a0 + a1) / 2, o * d, dz - 9, a1 - a0, 4, 6, 'timber') for d in (5, 29)], *[e.bx((a0 + a1) / 2, o * 30, dz + z, a1 - a0, 2.4, 4, 'planks') for z in (18, 36)])
    for p in (a0 + 3, (a0 + a1) / 2, a1 - 3): z0 = min(C.surf(*e.at(p, o * 30)) - wl, 0) - 14; K.add('trim', e.bx(p, o * 30, z0, 5, 5, dz + 40 - z0, 'timber', 'u'))
    q = S.ccw(e.solid(a0, a1, *sorted((o * 1, o * 33)))); C.solid(q, wl + dz - 9, wl + dz, 'mill footboard', 'detail'); T.mesh(C, S.prism(q, wl + dz - 6, wl + dz, 'clip'), 'clip', 'mill/footboard/clip'); K.write()


def landing(C):
    """the mill end of the footbridge says where it goes: rails that open out, worn flags in the snow on towards the mill door"""
    b = next((q for q in C.d['bridges'] if q['id'] == 'weir'), None)
    if not b: return
    ln = [tuple(map(float, q[:2])) for q in b['line']]; L = S.cum(ln)[-1]; K = Kit(C, 'mill/landing', (1.0, 0.0)); r = C.rng('town/landing'); w = b['w'] / 2; h = float(b.get('parapet') or 36)
    for s0, u in ((L, 1), (0.0, -1)):
        f = seat(C, ln, s0)
        for d in (-1, 1):                                                                              # the hand rail turns out and ends on a post
            p, q = f.at(u, d * (w - 6)), f.at(u * 26, d * (w + 11)); zq = C.surf(*q); l = math.dist(p, q); e = Fr(p, math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])), C.surf(*p))
            K.add('trim', Fr(q, e.yaw, zq).bx(0, 0, -14, 3, 3, h + 13, 'iron', 'u'), *[e.bar(0, h * k - 1.2, l, h * k - 1.2 + zq - e.z, 2.4, 1.2, 'iron', -1.2, '') for k in (.5, .96)])
    f = seat(C, ln, L)
    for i, (s, l) in enumerate(((13, 24), (39, 25), (66, 26))):
        for d in (-23, 0, 23): c = f.at(s + r.uniform(-1.5, 1.5), d - 4 * i + r.uniform(-1, 1)); K.add('deco', Fr(c, f.yaw + r.uniform(-4, 4), C.surf(*c)).bx(0, 0, -5, l - 2, 21, 5.4 + r.uniform(0, .5), 'concrete', 'u', None, 'slab'))
    K.write()
