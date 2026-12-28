"""town_house.py: one house of mg_coldfront from the parts in town_parts.py: closed bodies, and the open ones with rooms, stairs and an upper floor.

  look(C, i)       how a house is dressed: LOOK[id] where the design has an opinion, else by use, side of the border and chance -> dict
  closed(C, i)     a house nobody enters: one solid body (hides, blocks) behind an 8 u skin with recesses, one smooth clip for men
  opened(C, i)     walls 12 u thick, ground floor, stair, upper floor, cross wall, some furniture; over the last room a solid body as above
  ruin(C, i)       walls of uneven height and rubble, from the layout's `ruin` entry
Heights in here count from the house's own floor (C.R.bz). With --own the house kit replaces skin(), roof_of() and the look table (town_own.py). AI-generated (Claude) for skink52."""
import math, re, sys
import shapes as S
import town_parts as T
import town_own as O
import props_in as I
from town_parts import Side, Kit, Roof

SKIN, WALL, STOREY, SLAB = 8.0, 12.0, 144.0, 12.0
SILL, HEAD, UP_SILL, UP_HEAD = 44.0, 92.0, 36.0, 96.0    # openings of open houses as tools/layout_core.py sees them
UP_LID = 276.0                                           # ceiling of the upper floor

# typ: timber / plaster / brick / stone / block (flat, 1960s) / barn. pat = pattern of the timber frame, rk = roof form, dorm = dormer form, sh = shutters
LOOK = {
    'N1': dict(typ='timber', wall='w_white', base='rubble', roof='r_red', sh='sh_green', pat=1, dorm='gable', sign=1), 'NW1': dict(typ='timber', wall='w_ochre', base='w_warm',
        roof='r_brown', pat=0),
    'NW2': dict(typ='plaster', wall='w_tan', roof='r_red', sh='sh_brown', dorm='shed'), 'W1': dict(typ='brick', wall='brick_r', roof='r_slate', sign=1),
    'W2': dict(typ='timber', wall='w_cream', base='rubble', tim='timber_r', roof='r_red', sh='sh_red', pat=0, dorm='shed'),
    'N3': dict(typ='timber', wall='w_white', base='rubble', roof='r_slate', sh='sh_blue', pat=2), 'N4': dict(typ='plaster', wall='e_pale', roof='r_slate', rk='half',
        sh='sh_brown', dorm='gable'),
    'N5': dict(typ='brick', wall='brick_r', roof='r_brown'), 'NE2': dict(typ='plaster', wall='e_olive', base='e_render', roof='r_eternit', shop=1),
    'NEb': dict(typ='plaster', wall='e_blue', base='ashlar', roof='r_slate', shop=1, dorm='gable'), 'E1': dict(typ='timber', wall='e_grey', base='e_render', roof='r_brown',
        sh='sh_brown', pat=1, sign=1, dorm='shed'),
    'E2': dict(typ='plaster', wall='e_render', roof='r_slate', rk='half', sh='sh_green', dorm='shed'), 'S1': dict(typ='plaster', wall='e_pale', base='ashlar', roof='r_slate',
        sh='sh_blue', dorm='gable', sign=1, quoin=1),
    'S2a': dict(typ='timber', wall='w_cream', base='w_warm', roof='r_red', pat=2, shop=1, rk='half'), 'S2b': dict(typ='plaster', wall='w_ochre', roof='r_brown', sh='sh_green',
        shop=1, quoin=1, dorm='shed'),
    'S2c': dict(typ='timber', wall='w_white', base='e_render', tim='timber_r', roof='r_slate', pat=1, shop=1), 'S3a': dict(typ='brick', wall='brick_r', roof='r_slate'),
    'S3b': dict(typ='timber', wall='w_tan', base='rubble', roof='r_red', pat=0, rk='half', dorm='shed'), 'S3c': dict(typ='plaster', wall='w_green', roof='r_red', sh='sh_brown'),
    'B1': dict(typ='stone', wall='w_warm', base='ashlar', roof='r_slate', rk='half', sh='sh_red', quoin=1, dorm='gable'), 'O1': dict(typ='timber', wall='w_cream', base='rubble',
        roof='r_red', sh='sh_green', pat=0, dorm='shed'),
    'O1e': dict(typ='plaster', wall='e_render', roof='r_eternit'), 'O2': dict(typ='plaster', wall='w_white', roof='r_brown', sh='sh_blue', dorm='shed'), 'O3': dict(typ='brick',
        wall='brick_r', roof='r_eternit', gate=2),
    'O3b': dict(typ='timber', wall='w_white', base='w_cream', roof='r_red', sh='sh_brown', pat=1, rk='half', dorm='gable'), 'O3f': dict(typ='brick', wall='brick_r',
        roof='r_slate', blind=1),
    'O4': dict(typ='brick', wall='brick_w', roof='r_red', gate=1), 'O4b': dict(typ='timber', wall='w_warm', base='rubble', roof='r_red', pat=0), 'O5': dict(typ='plaster',
        wall='w_green', base='rubble', roof='r_red', rk='half', sh='sh_brown', dorm='shed'),
    'O5e': dict(typ='brick', wall='brick_w', roof='r_eternit'), 'O6': dict(typ='brick', wall='brick_r', roof='r_slate', tall=1), 'O7': dict(typ='timber', wall='w_ochre',
        base='rubble', roof='r_brown', sh='sh_green', pat=0),
    'M1': dict(typ='timber', wall='w_white', base='rubble', roof='r_red', rk='half', sh='sh_blue', pat=1, dorm='shed'), 'M1e': dict(typ='brick', wall='brick_r', roof='r_slate',
        rk='hip', sh='sh_brown'),
    'A_house': dict(typ='timber', wall='w_white', base='rubble', roof='r_red', rk='half', sh='sh_green', pat=1, dorm='gable', chim=2), 'A_barn': dict(typ='barn', wall='rubble',
        roof='r_red', up='planks_d'),
    'A_stable': dict(typ='barn', wall='brick_r', roof='r_red'), 'A_shed': dict(typ='barn', wall='rubble', roof='r_brown', up='planks', gate=1), 'forge': dict(typ='barn',
        wall='rubble', roof='r_red', up='planks_d', gate=2, rk='half'),
    'B_mill': dict(typ='timber', wall='w_white', base='rubble', roof='r_red', sh='sh_green', pat=1, dorm='gable'), 'B_tannery': dict(typ='brick', wall='brick_r',
        roof='r_red', up='planks_d'),
    'B_sluice': dict(typ='timber', wall='w_cream', base='rubble', roof='r_brown', pat=0), 'D_goods': dict(typ='brick', wall='brick_r', roof='r_slate',
        over=30), 'D_box': dict(typ='brick', wall='brick_r', roof='r_slate', rk='hip'),
    'E_guard': dict(typ='plaster', wall='e_render', roof='r_eternit'), 'gate_w': dict(typ='stone', wall='rubble', roof='r_slate', tower=1, quoin=1), 'gate_e': dict(typ='stone',
        wall='ashlar', roof='r_slate', rk='hip', tower=1, quoin=1),
    'depot': dict(typ='block', wall='slabs', gate=3), 'depot2': dict(typ='block', wall='concrete', silo=1), 'E_hall': dict(typ='block', wall='e_grey',
        base='e_render'), 'E_garage': dict(typ='block', wall='slabs'),
    'O4e': dict(typ='block', wall='siding', base='concrete', balcony=1), 'O2e': dict(typ='block', wall='siding', base='e_render', balcony=1),
}
WEST = (('timber', 'w_white', 'rubble', 'r_red', 'sh_green'), ('plaster', 'w_cream', 'w_cream', 'r_red', 'sh_brown'), ('timber', 'w_tan', 'w_warm', 'r_brown', None),
    ('brick', 'brick_r', 'brick_r', 'r_red', None))
EAST = (('plaster', 'e_render', 'e_render', 'r_eternit', None), ('brick', 'brick_r', 'brick_r', 'r_slate', None), ('plaster', 'e_grey', 'e_render', 'r_slate', 'sh_brown'),
    ('plaster', 'e_olive', 'e_olive', 'r_eternit', None))


def house(C, i): b = C.d['buildings'][i]; return b, S.ccw(C.core.poly_of(b)), float(C.R.bz[i])


def flat(b): return b.get('roof') in ('flat', 'none')


def look(C, i):
    b = C.d['buildings'][i]; r = C.rng('town/look/' + b['id']); c = S.centre(C.core.poly_of(b)); west = c[0] < 0; h, note = b['h'], b.get('note', ''); lk = LOOK.get(b['id'])
    if lk is None:
        if flat(b): lk = dict(typ='block', wall=r.choice(('slabs', 'siding', 'concrete', 'e_render')))
        elif h <= 200 or re.search('shed|store|hut|garage|motor|cow', note):
            lk = dict(typ='barn', wall=r.choice(('rubble', 'brick_r') if west else ('brick_w', 'brick_r')),
                roof=r.choice(('r_red', 'r_brown') if west else ('r_eternit', 'r_tin')), gate=1)
            if r.random() < 0.6: lk['up'] = r.choice(('planks', 'planks_d'))
        else: t = r.choice(WEST if west else EAST); lk = dict(typ=t[0], wall=t[1], base=t[2], roof=t[3], sh=t[4], pat=r.randrange(3), dorm=r.choice(('shed', None)))
        if re.search('barrack|office|quarters', note): lk.update(typ='block' if flat(b) else 'plaster', wall='w_tan' if west else 'e_render', sh=None)
    elif flat(b) and lk['typ'] != 'block': lk = dict(typ='block', wall=lk['wall'])
    lk = dict(dict(tim='timber', sh=None, roof='r_felt'), **lk); lk.setdefault('base', lk['wall']); lk.update(west=west, rng=r, state=b.get('state', 'whole'))
    if flat(b): lk['roof'] = 'r_felt'
    lk['rk'] = 'hip' if b.get('roof') == 'hip' else lk.get('rk', 'gable'); lk['frame'] = 'frame' if lk['typ'] != 'brick' else r.choice(('frame', 'sh_green'))
    lk['pitch'] = r.uniform(84, 104)
    lk['ww'] = r.choice((44.0, 46.0, 48.0, 52.0)); lk['eave'] = 14 if flat(b) else 30; return lk


# ---------------------------------------------------------------- what stands next to it
def near(C, x, y):
    if not hasattr(C, '_houses'):
        C._houses = {}
        for i, b in enumerate(C.d['buildings']):
            p = S.ccw(C.core.poly_of(b)); q = S.bounds(p)
            for a in range(int(q[0] // 256), int(q[2] // 256) + 1):
                for c in range(int(q[1] // 256), int(q[3] // 256) + 1): C._houses.setdefault((a, c), []).append((i, p))
        for r in C.d['rooms']: p = S.ccw(C.core.poly_of(r)); q = S.centre(p); C._houses.setdefault((int(q[0] // 256), int(q[1] // 256)), []).append((-1, p))
    return C._houses.get((int(x // 256), int(y // 256)), ())


def way_out(C, i, sd, s, far=260.0):
    """how far a man looks straight out of wall sd at s before the next house"""
    for d in range(6, int(far), 10):
        x, y = sd.at(s, d)
        if any(j != i and S.inside(x, y, p) for j, p in near(C, x, y)): return float(d)
    return far


def sides(C, i, p, z):
    """walls of a house with what they look at: free / wide = shortest / middle way out of three, blind = nobody sees it, g = highest ground at its foot over the floor, lo = lowest"""
    out = []
    for k in range(len(p)):
        sd = Side(p[k - 1], p[k], z); w = sorted(way_out(C, i, sd, sd.L * t) for t in (0.12, 0.5, 0.88))
        g = [C.surf(*sd.at(sd.L * t, 14)) - z for t in (0.03, 0.25, 0.5, 0.75, 0.97)]
        sd.k, sd.free, sd.wide, sd.blind = k, w[0], w[1], w[2] < 44; sd.g, sd.lo = min(70.0, max(-24.0, max(g))), min(g); out.append(sd)
    return out


def storeys(h, first=136.0):
    """floor heights of a closed house up to its eave"""
    if h < 215: return [0.0, h]
    n = max(1, round((h - first) / 124.0)); return [0.0] + [first + (h - first) * k / n for k in range(n + 1)]


def bays(sd, pitch, ends=30.0): n = max(1, int((sd.L - ends) / pitch)); return [sd.L * (k + 0.5) / n for k in range(n)] if sd.L > 70 else []


def alone(ops, s, w, a, b, extra):
    """nothing else within `extra` of an opening at the same height"""
    return all(abs(o[0] - s) < 0.1 and abs(o[2] - a) < 0.1 or o[3] < a or o[2] > b or abs(o[0] - s) > (o[1] + w) / 2 + extra for o in ops)


# ---------------------------------------------------------------- the outside
def skin(C, K, sd, lk, fl, h, bottom, t, ops, kinds, inner=None, q0=None, q1=None, layer='detail', cap=False):
    """one outer wall: slab with its openings, plinth, floor bands, timber frame, and what fills each opening: ops = [(s, width, low, high)],
    kinds = win / shut / door / shop / gate / open / way, or mock (no hole: closed shutters laid on the wall). -> solid pieces"""
    typ, base, wall, up = lk['typ'], lk['base'], lk['wall'], lk.get('up'); holes = [o for o, k in zip(ops, kinds) if k != 'mock']
    band = fl[1] if len(fl) > 2 else h * 0.62 if up and h > 150 else 0.0
    two = band and (base != wall or up); mat = (lambda z: base if z < band else (up or wall)) if two else (lambda z: wall)
    s, parts = T.slab(sd, t, bottom, h, holes, mat, inner, q0, q1, cap, [band] if two else ()); K.add(layer, s)
    if sd.blind: return parts
    low = [o for o, k in zip(ops, kinds) if k in ('door', 'gate', 'way', 'shop')]; pl = max(sd.g + 22, 16)
    if typ != 'barn': K.add('trim', T.level(sd, bottom, pl, 3.5, 'plinth' if typ != 'block' else 'concrete', low))
    if typ == 'timber':
        for a, b in zip(fl[1:] if len(fl) > 2 else fl, fl[2:] if len(fl) > 2 else fl[1:]):
            K.add('trim', T.framing(sd, max(a, pl if not a else a), min(b, h - 2), [o for o in ops if o[3] > a and o[2] < b], lk['tim'], lk['rng'], lk.get('pat', 0)))
    elif typ in ('plaster', 'stone'):
        if len(fl) > 2: K.add('trim', T.level(sd, band - 5, band + 5, 3.0, 'sill', low, 9.0))
        K.add('trim', T.level(sd, h - 26, h - 14, 4.0, 'sill', ops))
    elif typ == 'brick':
        K.add('trim', T.level(sd, h - 30, h - 14, 4.0, wall), *[sd.box(max(0, x - 11), min(sd.L, x + 11), 0, 3.0, pl, h - 30, wall, 'b') for x in piers(sd, ops)])
        if len(fl) > 2: K.add('trim', T.level(sd, band - 6, band + 4, 2.2, wall, low, 4.0))
    elif typ == 'block':
        for z in fl[1:-1]: K.add('trim', T.level(sd, z - 5, z + 5, 1.6, 'sill', low))
    elif two: K.add('trim', T.level(sd, band - 6, band + 4, 2.6, 'fascia', low))
    if lk.get('quoin'):
        z, n = pl, 0
        while z + 20 < h - 28:
            e = 22.0 if n % 2 else 15.0
            for a, b in ((-2.2, e), (sd.L - 37 + e, sd.L + 2.2)):
                if not any(o[2] < z + 20 and o[3] > z and abs(o[0] - (a + b) / 2) < (o[1] + b - a) / 2 + 2 for o in ops) and abs(z + 10 - band) > 16:
                    K.add('trim', sd.box(a, b, 0, 2.2, z + 1, z + 20, lk.get('stone', 'sill'), 'b'))
            z += 21; n += 1
    for o, k in zip(ops, kinds): fill(K, sd, lk, *o, k, t, ops)
    return parts


def piers(sd, ops):
    """middles of the brick piers of a wall: its ends and halfway between openings that leave room"""
    e = [11.0, sd.L - 11.0]; xs = sorted({round(o[0], 1) for o in ops}); e += [(a + b) / 2 for a, b in zip(xs, xs[1:])]
    return [x for x in e if all(abs(x - o[0]) > o[1] / 2 + 13 for o in ops)]


def fill(K, sd, lk, s, w, a, b, k, t, ops):
    """what is in and round one opening"""
    r, typ, sh = lk['rng'], lk['typ'], lk['sh']; band = typ in ('plaster', 'stone'); burnt = lk['state'] == 'damaged'; q = r.random(); side = min(s, sd.L - s) - w / 2
    back = min(t, 11.0)
    leaves = sh and typ != 'timber' and side > w / 2 + 8 and alone(ops, s, w, a, b, w * 0.55 + 12)
    if k == 'win' and q < 0.10 and sh and not burnt: k = 'shut'
    if k == 'win':
        K.add('trim', T.window(sd, s, w, a, b, lk['frame'], back, (0, 0) if burnt and q < 0.5 else (1, 1), 'pane_lit' if q > 0.94 and not burnt else None,
            'sill' if typ != 'timber' else lk['tim']))
        if burnt and q < 0.6:
            K.add('trim', sd.plate([(s - w * 0.5, b), (s + w * 0.5, b), (s + w * 0.62, b + 26), (s + w * 0.2, b + 40), (s - w * 0.45, b + 30)], 0, 0.5, 'soot', 'be'))
        if leaves: K.add('trim', T.shutters(sd, s, w, a, b, sh))
        elif band: K.add('trim', T.casing(sd, s, w, a, b, 'sill'))
        elif typ == 'brick': K.add('trim', sd.box(s - w / 2 - 5, s + w / 2 + 5, 0, 1.6, b, b + 11, 'sill', 'b'))
    elif k in ('shut', 'mock'):
        m = sh or ('sh_brown' if lk['west'] else 'sh_green'); d = min(t, 8.0) if k == 'shut' else -1.0
        K.add('trim', T.boarded(sd, s, w, a, b, m, d), sd.box(s - w / 2 - 4, s + w / 2 + 4, -4 if d > 0 else 0, 3.8, a - 3.5, a + 0.4, 'sill', 'b'))
        if band or k == 'mock' and typ != 'timber': K.add('trim', T.casing(sd, s, w, a, b, 'sill'))
    elif k == 'open':                                                 # men look and shoot through: casing and open leaves only
        K.add('trim', T.window(sd, s, w, a, b, lk['frame'], 9.0, (0, 0), None, None, True), sd.box(s - w / 2 - 4, s + w / 2 + 4, -0.5, 3.5, a - 3.5, a, 'sill', 'b'))
        if leaves: K.add('trim', T.shutters(sd, s, w, a, b, sh))
        elif band: K.add('trim', T.casing(sd, s, w, a, b, 'sill'))
    elif k in ('door', 'way'):
        if a < 200:
            K.add('trim', T.casing(sd, s, w, max(a, min(sd.lo - 6, a) if a > -50 else sd.lo - 6), b,
                'sill' if typ in ('plaster', 'stone', 'block') else lk['tim'] if typ == 'timber' else 'fascia', 7.0, 2.4))
        if k == 'door':
            K.add('trim', T.door(sd, s, w, a, b, sh or r.choice(('sh_brown', 'sh_green', 'planks_d')), min(t, 8.0)))
            if a - sd.lo > 3: K.add('trim', sd.box(s - w / 2 - 6, s + w / 2 + 6, 0, 13, sd.lo - 10, a, 'sill', 'b'))
        if typ in ('plaster', 'timber') and q < 0.45 and b < 130: hood(K, sd, s, w, b + 12, lk)
    elif k == 'tall':                                                 # leaded church window: glass in the middle of the wall, to be seen from both sides
        K.add('detail', sd.box(s - w / 2, s + w / 2, -7.5, -5.5, a, b, 'pane', 'tulr')); K.add('world', T.arch(sd, s, w, b, w * .8, t, lk['wall'], True, 4))
        K.add('trim', sd.box(s - w / 2 - 6, s + w / 2 + 6, -5, 4, a - 6, a + 1, 'sill', 'b'), *[sd.box(s - 2, s + 2, -9, -4, a, b, 'sill', 'tu')],
            *[sd.box(s - w / 2, s + w / 2, -8.2, -4.8, a + (b - a) * q, a + (b - a) * q + 2.5, 'iron', 'lr') for q in (.25, .5, .74)], T.casing(sd, s, w, a,
                b - w * .8, 'sill', 5, 2)[:2])
    elif k == 'shop':
        K.add('trim', sd.box(s - w / 2, s + w / 2, -min(t, 8), -4.6, a, b, 'shutter_m', 'btulr', (0, 0, 1)), T.casing(sd, s, w, a, b, 'fascia', 6.0, 3.0),
            sd.box(s - w / 2 - 8, s + w / 2 + 8, 0, 8, b + 27, b + 31, 'fascia', 'b'),
            sd.box(s - w / 2 - 6, s + w / 2 + 6, 0, 5, b + 7, b + 27, r.choice(('sh_green', 'red', 'white', 'sh_blue')), 'b'))
    elif k == 'gate':
        K.add('trim', T.boarded(sd, s, w, a, b, 'shutter_m' if typ == 'block' else 'planks_d', min(t, 8.0)),
            T.casing(sd, s, w, a, b, 'fascia' if typ != 'block' else 'sill', 9.0, 2.8))


def hood(K, sd, s, w, z, lk):
    """little roof over a door on two brackets"""
    v = [sd.P(x, d, h) for x in (s - w / 2 - 12, s + w / 2 + 12) for d, h in ((0, z + 14), (26, z + 1), (26, z - 2), (0, z + 10))]
    K.add('trim', T.hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6]], ['fascia', 'fascia', lk['roof'], 'fascia', 'boards']))
    K.add('trim', *[sd.box(x - 2, x + 2, 0, 3, z - 24, z + 8, 'fascia', 'b') for x in (s - w / 2 - 6, s + w / 2 + 6)])


def hanging_sign(K, sd, s, z, r):
    """arm with a board across the street: inn, smithy, chemist, bakery"""
    K.add('trim', sd.box(s - 1.5, s + 1.5, 0, 40, z + 26, z + 29, 'iron', 'b'), sd.box(s - 1.2, s + 1.2, 8, 38, z, z + 24, r.choice(('red', 'yellow', 'sh_green', 'white')), ''),
        sd.box(s - 2, s + 2, 0, 2.5, z + 14, z + 40, 'iron', 'b'))


# ---------------------------------------------------------------- the roof
def roof_of(C, K, b, p, z, h, lk, sds, rise=None):
    """roof of a house with four corners: solid body, verges, ridge, gutters, dormers, chimneys, gable windows, down pipes"""
    r, typ = lk['rng'], lk['typ']; rise = rise or C.core.roof_ridge(b, C.core.np.array(p)); low = h < 200; k = rise / (min(math.dist(p[0], p[1]), math.dist(p[1], p[2])) / 2)
    over = lk.get('over') or (9.0 if low else min(20.0, 17.0 / max(0.7, k)))
    over = min(over, max(4.0, min(q.free for q in sds) - 6)) if min(q.free for q in sds) < 26 else over; R = Roof(p, z + h, rise, lk['rk'], over, 7.0 if low else 9.0)
    gm = lk.get('up') or lk['wall']
    if lk['rk'] == 'gable' and typ in ('plaster', 'brick') and not lk.get('up') and r.random() < 0.3: gm = 'planks_d' if lk['west'] else 'r_eternit'
    K.add('world', R.body(lk['roof'], gm)); ends = []; half = 0.62 if lk['rk'] == 'half' else 1.0
    for a, c in ((R.p[3], R.p[0]), (R.p[1], R.p[2])):                   # the two gables, in the order of s
        sd = Side(a, c, z); o = min(sds, key=lambda q: math.dist(q.a, a) + math.dist(q.b, c)); ends.append(o.free > R.verge + 4)
        if lk['rk'] == 'hip' or o.wide < 60: continue
        n = 2 if sd.L > 250 and rise > 100 else 1; ww = 34.0 if rise > 70 else 22.0
        holes = [(sd.L * 0.5 + (j - (n - 1) / 2) * 62, ww, h + 16, h + 16 + min(50.0, rise * 0.36)) for j in range(n)] if rise > 50 else []
        if typ == 'barn' and rise > 60:
            K.add('trim', T.casing(sd, sd.L / 2, 44, h + 10, h + 60, 'fascia', 5, 3.6), sd.box(sd.L / 2 - 22, sd.L / 2 + 22, 1, 2.2, h + 10, h + 60, 'planks', 'btulr', (0, 0, 1)))
            holes = []
        for s, w, u, v in holes: K.add('trim', T.flat_window(sd, s, w, u, v, 1.0, 'frame', 'pane', (1, 0)))
        if typ == 'timber': K.add('trim', T.gable_frame(sd, h, k, lk['tim'], [(q[0], q[1] + 10, q[2] - 4, q[3] + 4) for q in holes], top=rise * half))
    K.add('trim', R.trims(lk['roof'], 'barge' if lk['west'] else 'fascia', 'gutter', ends))
    if lk['state'] == 'damaged': burnt_roof(K, R, r)
    for j in (-1, 1):
        q = R.slope(j); sd = Side(q.a, q.b, z); s = 9.0 if j < 0 else sd.L - 9.0
        if h > 150: K.add('trim', sd.box(s - 2.5, s + 2.5, 2.5, 7.5, C.surf(*sd.at(s, 8)) - z - 4, h - 12, 'gutter', 'tu'))
    if lk.get('tower'): return R
    n = lk.get('chim', (typ != 'barn') + (R.L > 330 and typ != 'barn'))
    for j in range(n):
        s = R.L * ((j + 0.5) / n if n > 1 else r.choice((0.28, 0.36, 0.66, 0.74))) + r.uniform(-10, 10); s = min(max(s, R.c + 22), R.L - R.c - 22)
        K.add('detail', R.chimney(s, r.choice((-1, 1)) * R.w * r.uniform(0.12, 0.3), r.choice((26, 40)), 26, r.uniform(22, 40), 'brick_r', r.choice((1, 2))))
    for j in (-1, 1):
        q = R.slope(j); wide = min((o.wide for o in sds if math.dist(o.a, q.a) + math.dist(o.b, q.b) < 4), default=0.0); m = max(1, int((R.L - 2 * R.c) / 130))
        if wide < 40 or low or typ == 'barn': continue
        if lk.get('dorm'):
            for e in range(m):
                d = R.dormer(j, R.c + (R.L - 2 * R.c) * (e + 0.5) / m, 52.0, lk['wall'] if typ != 'timber' else 'planks_d', lk['roof'], style=lk['dorm'])
                if d: K.add('detail', *d[0]); K.add('trim', *d[1])
        elif R.L > 150 and r.random() < 0.6: K.add('trim', R.skylight(j, R.L * r.uniform(0.3, 0.7), 0.5))
    return R


def burnt_roof(K, R, r):
    """burnt holes in a roof: dark patches with bare rafters. The body under them stays whole, so nothing else changes"""
    for _ in range(r.choice((2, 3))):
        j = r.choice((-1, 1)); w, h = r.uniform(60, 120), r.uniform(50, 90); L = math.hypot(1, R.k); a, b = R.c + w / 2 + 12, R.L - R.c - w / 2 - 12
        s = r.uniform(a, b) if b > a else R.L / 2; t = R.w * r.uniform(0.35, 0.6)
        def pt(x, y, up): u = t - y / L; return R.P(s + x, j * u, R.top(u) + up)
        ring = [(math.cos(2 * math.pi * q / 9) * w / 2 * r.uniform(0.7, 1.1), math.sin(2 * math.pi * q / 9) * h / 2 * r.uniform(0.7, 1.1)) for q in range(9)]
        ring = ring if j < 0 else ring[::-1]
        K.add('trim', ([pt(x, y, 0.8) for x, y in ring], [list(range(9))], ['soot'])); x = -w / 2 + 14
        while x < w / 2 - 8:
            v = [pt(x + a, y, z) for z in (0.4, 3.4) for a, y in ((-3, -h * .42), (3, -h * .42), (3, h * .4), (-3, h * .4))]
            K.add('trim', T.hull(v, [[4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], ['planks'] * 5)); x += 24


def flat_top(C, K, p, z, h, lk):
    """felt roof with a low wall round it or a slab that sticks out, and a few vents"""
    r = lk['rng']; top = z + h
    if S.convex(p) and h > 200 and not lk.get('silo') and r.random() < 0.4: K.add('world', T.block(S.grow(p, 11), top, top + 9, 'sill', 'r_felt', 'sill')); top += 9
    else: K.add('detail', T.parapet(p, top, 16.0, 9.0, 'concrete' if lk['wall'] in ('slabs', 'siding', 'concrete') else lk['wall']))
    c = S.centre(p); a = Side(p[0], p[1]); n = 0
    for _ in range(12):
        u, v = r.uniform(-0.36, 0.36) * a.L, r.uniform(-60, 60); x, y = c[0] + u * a.u[0] + v * a.n[0], c[1] + u * a.u[1] + v * a.n[1]
        w = r.choice(((22, 22, 26), (40, 30, 20), (14, 14, 44)))
        if n < 3 and S.inside(x, y, p) and S.edge_dist(x, y, p) > 34:
            n += 1; K.add('detail', S.prism(S.ccw(S.rect((x, y), w[:2], math.degrees(math.atan2(a.u[1], a.u[0])))), top - 1, top + w[2], 'gutter' if w[2] < 40 else 'brick_r'))


# ---------------------------------------------------------------- closed houses
def closed(C, i):
    if O.use(C, C.d['buildings'][i]): return O.closed(C, i, sys.modules[__name__])
    lk = look(C, i); b, p, z = house(C, i); key = 'town/' + b['id']; h = float(b['h']); r = lk['rng']; lo, hi = C.low(p); K = Kit(C, key, Side(p[0], p[1]).u)
    sds = sides(C, i, p, z)
    n = max(1, round(h / 122.0)); fl = storeys(h) if lk['typ'] != 'block' else [h * k / n for k in range(n + 1)]; K.add('world', *body(S.grow(p, -SKIN), lo - 16, z + h))
    C.solid(p, lo - 16, z + h, b['id'])
    front = max(sds, key=lambda q: (q.wide > 100, q.wide + q.L * 0.3 + r.uniform(0, 60)))
    for sd in sds:
        ops, kinds = plan_wall(C, i, sd, lk, fl, h, sd is front); skin(C, K, sd, lk, fl, h, lo - 16 - z, SKIN, ops, kinds)
        if lk.get('balcony') and sd.L > 200: balconies(K, sd, ops, fl)
    if len(p) == 4 and not flat(b): roof_of(C, K, b, p, z, h, lk, sds)
    else: flat_top(C, K, p, z, h, lk)
    K.write({'world': 'body', 'detail': 'skin'}); T.mesh(C, S.prisms(S.convex_parts(p), lo - 16, z + h + (16 if flat(b) else 0), 'clip'), 'clip', key + '/clip'); return K


def body(p, z0, z1): return [T.block(p, z0, z1, 'pane', 'r_felt', 'concrete', 500.0)] if S.convex(p) else [S.prism(q, z0, z1, 'pane', 'r_felt') for q in S.convex_parts(p)]


def plan_wall(C, i, sd, lk, fl, h, front):
    """windows and doors of one closed wall"""
    r, typ = lk['rng'], lk['typ']; ops, kinds = [], []; g, g0 = sd.g, max(sd.g, 0.0); clear = h - lk['eave']
    if sd.blind or lk.get('silo'): return ops, kinds
    def add(s, w, a, b, k):
        if b - a > 25 and way_out(C, i, sd, s, 60) > 34 and s - w / 2 > 9 and s + w / 2 < sd.L - 9 and alone(ops, s, w, a, b, 12): ops.append((s, w, a, b)); kinds.append(k)
    if lk.get('blind'):
        if front: add(sd.L / 2, 56.0, -60.0, min(g + 104, clear), 'gate')
        return ops, kinds
    if typ == 'barn' or lk.get('gate'):
        if (front or lk.get('gate', 0) > 1 and sd.L > 150 and sd.wide > 90) and sd.L > 90:
            n = lk.get('gate', 1) if sd.L > 260 else 1; w = min(110.0 if h > 180 else 74.0, sd.L * 0.5 / n + 30)
            for k in range(n): add(sd.L * (k + 0.5) / n, w, -60.0, min(g + (132 if h > 200 else 100), clear), 'gate')
        for s in bays(sd, 104.0):
            if r.random() < 0.75: add(s, 34.0, *((h * 0.62 + 12, h * 0.62 + 44) if lk.get('up') and h > 220 else (g + 62, min(g + 92, clear))), 'win')
        if typ == 'barn': return ops, kinds
    xs = bays(sd, lk['pitch']); door = r.randrange(len(xs)) if xs and front and not lk.get('gate') else -1
    for n, (a, b) in enumerate(zip(fl, fl[1:])):
        for q, s in enumerate(xs):
            w = lk['ww'] if typ != 'block' else min(72.0, lk['pitch'] - 18); top = min(g0 + 104, clear, b - 14)
            if lk.get('tall'): add(s, 40.0, g0 + 60, min(clear - 20, g0 + 190), 'win') if n == 0 else None
            elif n == 0 and q == door: add(s, 54.0, max(g + 2, 0.0), top, 'door')
            elif n == 0 and lk.get('shop') and (front or sd.wide > 120): add(s, min(lk['pitch'] - 16, 84.0), g0 + 20, min(g0 + 104, b - 40), 'shop')
            elif n == 0: add(s, w, g0 + 46, min(g0 + 108, b - 22, clear), 'shut' if lk['state'] == 'whole' and r.random() < 0.8 else 'win')
            else: add(s, w, a + 34, min(a + 98, b - 12, clear), 'win')
    return ops, kinds


def balconies(K, sd, ops, fl):
    """concrete balconies in front of every other upper window of the flats"""
    for n, z in enumerate(fl[1:-1]):
        for o in [q for q in ops if z < q[2] < z + 60][::2]:
            a, b = o[0] - o[1] / 2 - 12, o[0] + o[1] / 2 + 12
            K.add('detail', sd.box(a, b, 1.6, 34, z + 5, z + 11, 'sill', 'b'), sd.box(a, b, 31, 34, z + 11, z + 44, 'sh_green' if n % 2 else 'siding', 'u'),
                *[sd.box(x, x + 3, 1.6, 31, z + 11, z + 44, 'siding', 'bf') for x in (a, b - 3)])


# ---------------------------------------------------------------- open houses
def on_edge(p, o):
    """(edge number, distance along it) of an opening on a house outline"""
    best = None
    for k in range(len(p)):
        a, b = p[k - 1], p[k]; L = math.dist(a, b); t = min(L, max(0.0, ((o[0] - a[0]) * (b[0] - a[0]) + (o[1] - a[1]) * (b[1] - a[1])) / L))
        d = math.dist(o[:2], (a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L))
        if best is None or d < best[0]: best = (d, k, t)
    return best[1], best[2]


def given(C, i, b, p):
    """the openings the layout fixes: {edge: [(s, width, low, high, kind)]}"""
    by = {}; w = b.get('windows') or []
    def put(x, y, wd, lo, hi, kind): k, s = on_edge(p, (x, y)); by.setdefault(k, []).append((s, float(wd), lo, hi, kind))
    for d in b['doors']: put(d[0], d[1], d[2], -99.0, float(d[3]), 'way')
    if w == 'auto': Q, _ = C.core.resample(p + p[:1], 176); w = [(x, y, 48) for x, y in (Q[:-1] + Q[1:]) / 2]
    for o in w:
        k, s = on_edge(p, o)
        if all(abs(s - q[0]) > (q[1] + o[2]) / 2 + 9 for q in by.get(k, []) if q[2] < HEAD): put(o[0], o[1], o[2], SILL, HEAD, 'open')
    import town_way; hide = {}
    for at, s0, s1, floor in (town_way.behind(C, b['id']) if C.d.get('outer_stairs') else ()):
        k, s = on_edge(p, at); hide.setdefault(k, []).append((floor, s + s0, s + s1))
    for k, s0, s1 in I.behind(b, p, by, C.R.bz[i]): hide.setdefault(k, []).append((0, s0, s1))      # windows our own closed stair stands before
    C.stair_hides = getattr(C, 'stair_hides', {}); C.stair_hides[b['id']] = hide
    for k, q in hide.items(): by[k] = [o for o in by.get(k, []) if o[4] == 'way' or not any(f == 0 and o[0] + o[1] / 2 > a and o[0] - o[1] / 2 < c for f, a, c in q)]
    if b.get('upper'):
        for x, y, _, k in C.R.windows:
            if k == i: put(x, y, 48, STOREY + UP_SILL, STOREY + UP_HEAD, 'open')
    for g in C.gate_doors:
        if g['house'] == b['id']: put(g['x'], g['y'], 64, g['floor'] - C.R.bz[i], g['floor'] - C.R.bz[i] + 104, 'way')
    for g in getattr(C, 'way_doors', ()):                             # the covered way over the ring road leaves from the upper floor
        if g.get('house') != b['id']: continue
        k, s = on_edge(p, (g['x'], g['y'])); by[k] = [o for o in by.get(k, []) if o[2] < STOREY - 30 or abs(o[0] - s) > (o[1] + g['w']) / 2 + 9]; put(g['x'], g['y'], g['w'], STOREY + g.get('sill', 0.0), STOREY + 104, 'way')
    return {k: sorted(v) for k, v in by.items()}


def lid_of(b):
    """height of the ceiling over the last room men can be in"""
    if b.get('upper'): return min(UP_LID, b['h'] - SLAB)
    return min(b['h'] - SLAB, max(float(b.get('ceil', 120)), max(d[3] for d in b['doors']) + 12, 164.0 if b['h'] > 225 else 0))


def opened(C, i, extra=None):
    """extra(C, K, b, p, z, h, lk, sds, by) adds what only this house has"""
    if O.use(C, C.d['buildings'][i]) and not extra: return O.opened(C, i, sys.modules[__name__])
    lk = look(C, i); b, p, z = house(C, i); key = 'town/' + b['id']; h = float(b['h']); K = Kit(C, key, Side(p[0], p[1]).u); sds = sides(C, i, p, z); q = S.grow(p, -WALL)
    lid = lid_of(b); by = given(C, i, b, p)
    fl = [0.0] + ([STOREY] if b.get('upper') else []) + ([UP_LID + 12] if b.get('upper') and h > UP_LID + 60 else []) + [h]
    inner = lk['base'] if lk['typ'] in ('barn', 'brick') else 'inside'
    if lk.get('tower'): fl = [0.0, 148.0, (148 + h) / 2, h]
    for sd in sds:
        o = by.get(sd.k, []); ops, kinds = [t[:4] for t in o], [t[4] for t in o]
        if not sd.blind and lk['typ'] != 'barn': more_windows(C, i, sd, lk, fl, h, lid, ops, kinds)
        for c, u, v in skin(C, K, sd, lk, fl, h, -24.0, WALL, ops, kinds, inner, q[sd.k - 1], q[sd.k], 'world'): C.solid(c, u, v, b['id'])
    ceil = 'boards' if lk['typ'] in ('timber', 'barn', 'brick') else inner; K.add('world', *[S.prism(t, z + lid, z + h, 'pane', 'r_felt', ceil) for t in S.convex_parts(q)])
    if ceil == 'boards': beams(K, p, q, z + lid)
    floors(C, K, b, p, q, z, by, key, lk)
    if len(p) == 4 and not flat(b) and not lk.get('own_roof'): roof_of(C, K, b, p, z, h, lk, sds)
    elif flat(b): flat_top(C, K, p, z, h, lk)
    if lk.get('sign'):
        sd = max((s for s in sds if any(t[4] == 'way' for t in by.get(s.k, []))), key=lambda s: s.wide); d = next(t for t in by[sd.k] if t[4] == 'way')
        hanging_sign(K, sd, min(max(d[0] + d[1] / 2 + 26, 12), sd.L - 12), 122.0, lk['rng'])
    if extra: extra(C, K, b, p, z, h, lk, sds, by)
    K.write({'world': 'walls', 'detail': 'inside'}); return K


def more_windows(C, i, sd, lk, fl, h, lid, ops, kinds):
    """windows nobody uses: closed leaves laid on the wall on the floors men use, glass in the storeys over them"""
    clear = h - lk['eave']
    if lk.get('tall_glass'):                                          # church: tall pointed windows between the buttresses
        for s in bays(sd, 124.0, 40.0) if sd.L > 100 else bays(sd, 60.0, 10.0):
            if alone(ops, s, 46.0, *lk['tall_glass'], 10) and way_out(C, i, sd, s, 60) > 50: ops.append((s, 46.0, *lk['tall_glass'])); kinds.append('tall')
        return
    if lk.get('own_roof'): return
    for a, b in zip(fl, fl[1:]):
        for s in bays(sd, lk['pitch']):
            w = lk['ww'] if not lk.get('tower') else 30.0; used = a < lid; lo, hi = (a + 40, a + 96) if used else (a + 26, min(a + 88, b - 12, clear))
            if used and (lk['typ'] == 'block' or lk.get('tower')) or hi > clear or hi - lo < 26 or hi > lid > lo or not alone(ops, s, w, lo, hi, 24) or way_out(C, i, sd, s,
                    60) < 34 or not w / 2 + 12 < s < sd.L - w / 2 - 12:
                continue
            ops.append((s, w, lo, hi)); kinds.append('mock' if used else 'win')


def beams(K, p, q, z):
    """ceiling beams across the short way"""
    if not S.convex(p): return
    sd = max((Side(p[k - 1], p[k]) for k in range(len(p))), key=lambda s: s.L); n = int(sd.L / 74)
    for k in range(1, n):
        s = sd.L * k / n; a, b = sd.at(s - 5, 0), sd.at(s + 5, 0); t = S.clip(S.clip(q, a, (a[0] - sd.n[0], a[1] - sd.n[1]), -1), b, (b[0] - sd.n[0], b[1] - sd.n[1]), 1)
        if S.alive(t): K.add('trim', (*S.prism(S.ccw(t), z - 9, z + 1, 'timber'), (sd.n[0], sd.n[1], 0.0)))


def floors(C, K, b, p, q, z, by, key, lk):
    """ground floor (with the cellar stair cut out), upper floor, stair, rails, cross wall, furniture"""
    st = (b.get('inside') or {}).get('stair'); wells = [w['poly'] for w in C.cellar['wells'] if w['id'] == 'cellar_' + b['id']]; up = b.get('upper') and st
    f0 = lk['floor'] if lk.get('floor') else 'slab' if lk['typ'] in ('barn', 'block', 'stone') else 'floor_w'
    T.mesh(C, S.prisms([r for t in S.convex_parts(S.grow(p, -.6) if O.use(C, b) else p) for r in S.minus_all(t, wells)], z - 14, z + 1, f0), 'world', key + '/floor'); C.floor(p, z + 1, b['id'])
    C.inner = getattr(C, 'inner', []); room = dict(id=b['id'], p=p, q=q, by=by, base=z, z=(z + 1,), high=(lid_of(b) - 1,), wells=wells, ends=[tuple(w['high'][k] + (w['high'][k] - w['low'][k]) / math.dist(w['high'], w['low']) * 26 for k in (0, 1)) for w in C.cellar['wells'] if w['id'] == 'cellar_' + b['id']])
    if b['id'] != 'church': C.inner.append(room)                      # town_rooms.py furnishes them when the town stands; the church has its pews
    if not up: return
    pl = S.stair_plan(st, z + 1, z + STOREY); holes = pl['holes']; J = I.Joinery(b['id'])
    K.add('world', *[S.prism(r, z + STOREY - SLAB, z + STOREY, 'floor_w', None, 'boards') for t in S.convex_parts(q) for r in S.minus_all(t, holes)])
    C.floor(q, z + STOREY, b['id'] + ' upper')
    a = math.radians(st['yaw']); L, W = st['size'][0] / 2, st['size'][1] / 2; u = (math.cos(a), math.sin(a)); at = st['at']; I.stairs(J, pl, q, z + 1)
    for h in pl['body']: C.solid(h, z, z + STOREY, b['id'] + ' stair', 'detail')
    for c, d, m in pl['rims']:                                        # rail round the hole: not where the stair arrives, not where a wall stands anyway
        if not S.inside((c[0] + d[0]) / 2 - m[0] * 12, (c[1] + d[1]) / 2 - m[1] * 12, q): continue
        I.fascia(J, c, d, z + STOREY - SLAB, z + STOREY, m); e, f = [(x[0] - m[0] * 2.4, x[1] - m[1] * 2.4) for x in (c, d)]; I.rail(J, e, f, z + STOREY, m)
        C.solid(S.strip(e, f, 3), z + STOREY, z + STOREY + 44, b['id'] + ' rail', 'detail')
    J.write(C, 'detail', key + '/stair')
    room.update(z=(z + 1, z + STOREY), high=(STOREY - SLAB - 1, lid_of(b) - STOREY), stair=st, holes=holes, body=pl['body'], foot=pl['foot'], top=pl['top'], cross=cross_wall(C, K, b, q, z, st, wells, by, p, u, L, W))


def seg(x, y, a, b):
    L2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2; t = min(1.0, max(0.0, ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / L2))
    return math.dist((x, y), (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))


def cross_wall(C, K, b, q, z, st, wells, by, p, u, L, W):
    """one wall beside the stair with a way of 80 u, clear of every door, window, spawn and stair well"""
    if st['form'] != 'straight' or not S.convex(q): return
    n = (-u[1], u[0]); c = S.centre(q); sg = 1 if (c[0] - st['at'][0]) * n[0] + (c[1] - st['at'][1]) * n[1] > 0 else -1; t = 8.0
    ops = [(*Side(p[k - 1], p[k]).at(o[0], -WALL / 2), o[1], o[4]) for k, l in by.items() for o in l if o[2] < 100]
    for off in (4.5, 10, 38, 46, 54, 62, 70, 78, 86, 94, 102, 110, 118, 126):
        o = (st['at'][0] + n[0] * sg * (W + off), st['at'][1] + n[1] * sg * (W + off)); cut = [clip_line(o, u, q)]
        if not cut[0]: continue
        s0, s1 = cut[0]; A, B = [(o[0] + u[0] * s, o[1] + u[1] * s) for s in (s0, s1)]
        if s1 - s0 < 150 or any(S.touch(S.grow(w, 40), S.ccw(S.strip(A, B, t))) for w in wells): continue
        sd = Side(A, B, z); whole = sd.solid(0, sd.L, -t / 2, t / 2)
        keep = [S.grow(C.keep[k][0], -14) if C.keep[k][1] == 'walk' else C.keep[k][0] for k in C._near(C._khash, S.bounds(whole)) if S.touch(whole, C.keep[k][0])]
        for way in sorted([s0 + 40, s1 - 40] + [s0 + 48 + 8 * k for k in range(int((s1 - s0 - 96) / 8) + 1)],
                key=lambda q: abs(q + L + 46)):      # first choice: at the foot of the stair
            end = L; pocket = s1 - end; cuts = [(way - s0, 80.0)]                 # the room behind the high end of the stair gets a way of its own: nothing is walled in
            if pocket > 40 and way + 40 < end: w2 = min(80.0, pocket - 6); cuts.append((min(s1 - 3 - w2 / 2, end + max(w2 / 2 + 3, pocket / 2)) - s0, w2))
            ks = [0.0] + [v for c_, w_ in cuts for v in (c_ - w_ / 2, c_ + w_ / 2)] + [s1 - s0]; f = [(a, e) for a, e in zip(ks[::2], ks[1::2]) if e - a > 6]
            if sum(e - a for a, e in f) < 90 or any(S.touch(sd.solid(a, e, -t / 2, t / 2), k) for a, e in f for k in keep): continue
            if any(seg(x, y, sd.at(a, 0), sd.at(e, 0)) < (w / 2 + 14 if k == 'way' else w / 2 + 4) for a, e in f for x, y, w, k in ops): continue
            w = Side(sd.at(0, t / 2), sd.at(sd.L, t / 2), z); s, parts = T.slab(w, t, 0, STOREY - SLAB, [(c_, w_, -20.0, 108.0) for c_, w_ in cuts], 'inside', 'inside'); K.add('detail', s)
            C._count('town/cross walls')
            for d, x, y in parts: C.solid(d, x, y, b['id'] + ' cross wall', 'detail')
            for c_, w_ in cuts: K.add('trim', T.casing(w, c_, w_, 1, 108, 'frame', 6, 1.6))
            return A, B, sd.at(way - s0, 0), t, [(sd.at(c_, 0), w_) for c_, w_ in cuts]      # for town_rooms.py


def clip_line(o, u, q):
    """(from, to) of the line o + s * u inside a convex polygon"""
    k = []
    for a, d in zip(q[-1:] + q, q):
        den = (d[0] - a[0]) * u[1] - (d[1] - a[1]) * u[0]
        if abs(den) < 1e-6: continue
        t = ((o[0] - a[0]) * u[1] - (o[1] - a[1]) * u[0]) / den
        if -1e-6 <= t <= 1 + 1e-6: x = (a[0] + (d[0] - a[0]) * t, a[1] + (d[1] - a[1]) * t); k.append((x[0] - o[0]) * u[0] + (x[1] - o[1]) * u[1])
    return (min(k), max(k)) if len(k) > 1 and max(k) - min(k) > 1 else None


# ---------------------------------------------------------------- ruins
def ruin(C, i):
    """what a burnt house leaves: walls of uneven height (ruin.walls [{line, h}]), rubble (ruin.rubble [{poly, h}]), a floor. Without a `ruin` entry the outline stands at a third to a half"""
    if O.use(C, C.d['buildings'][i]) and isinstance(C.d['buildings'][i].get('ruin'), dict): return O.ruin(C, i, sys.modules[__name__])
    lk = look(C, i); b, p, z = house(C, i); key = 'town/' + b['id']; K = Kit(C, key, Side(p[0], p[1]).u); r = lk['rng']; R = b.get('ruin') or {}; walls = R.get('walls')
    if walls is None: walls = [dict(line=[p[k - 1], p[k]], h=b['h'] * (0.28 if k % 2 else 0.5)) for k in range(len(p))]
    for w in walls:
        for a, c in zip(w['line'], w['line'][1:]):
            broken_wall(C, K, a, c, z, float(w['h']), float(w.get('t', WALL)), lk, b, list(w.get('gaps', ())) + [d[:3] for d in b.get('doors') or []])
    for q in R.get('rubble') or []: q = q if isinstance(q, dict) else dict(poly=q); heap(C, K, S.ccw([c[:2] for c in q['poly']]), float(q.get('h', 20)), r, b['id'] + ' rubble')
    T.mesh(C, S.prisms(S.convex_parts(p), z - 14, z + 1, 'debris'), 'world', key + '/floor'); C.floor(p, z + 1, b['id']); K.write({'world': 'walls', 'detail': 'rubble'}); return K


def broken_wall(C, K, a, c, z, h, t, lk, b, gaps=()):
    """wall with a jagged top and empty windows; no part of it between 24 and 44 u high"""
    r = lk['rng']; a, c = tuple(a[:2]), tuple(c[:2]); sd = Side(a, c, z); n = max(2, int(sd.L / 34)); k = [sd.L * j / n for j in range(n + 1)]
    top = [max(46.0, h * r.uniform(0.62, 1.0)) for _ in k]; top[0] = max(46.0, h)
    lo = min(C.surf(*q) for q in (a, c)) - z - 24; gp = [(sd.s_of(g), g[2]) for g in gaps if seg(g[0], g[1], a, c) < 24]
    ops = [(s, 46.0, 48.0, 100.0) for s in bays(sd, 110.0) if all(abs(s - g[0]) > g[1] / 2 + 34 for g in gp)] if h > 150 else []
    for j in range(n):
        m = (k[j] + k[j + 1]) / 2
        if any(abs(m - g[0]) < g[1] / 2 + 12 for g in gp): continue
        o = next((q for q in ops if abs(m - q[0]) < q[1] / 2), None); lev = [(lo, top[j], top[j + 1])]
        if o: lev = [(lo, o[2], o[2])] + ([(o[3], top[j], top[j + 1])] if min(top[j], top[j + 1]) > o[3] + 8 else [])
        for u, v0, v1 in lev:
            v = [sd.P(s, d, y) for d in (0, -t) for s, y in ((k[j], u), (k[j + 1], u), (k[j + 1], v1), (k[j], v0))]; mt = lk['base'] if (v0 + v1) / 2 < 150 else lk['wall']
            K.add('world', T.hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], [mt, 'inside_g', 'debris', 'debris', 'debris', 'debris']))
            C.solid(sd.solid(k[j], k[j + 1], -t, 0), z + u, z + max(v0, v1), b['id'] + ' ruin')


def heap(C, K, p, h, r, tag, mat='debris', layer='detail'):
    """heap on a polygon: a rim in the ground, a ring half way in, a top"""
    c = S.centre(p); n = len(p); q1 = [(c[0] + (q[0] - c[0]) * 0.55, c[1] + (q[1] - c[1]) * 0.55) for q in p]; g = [C.surf(*q) for q in p]; zt = C.surf(*c) + h; ids = range(n)
    v = [(*q, a - 6) for q, a in zip(p, g)] + [(*q, a + 1) for q, a in zip(p, g)] + [(*q, C.surf(*q) + h * r.uniform(0.6, 0.85)) for q in q1] + [(*c, zt)]; f = [list(ids)[::-1]]
    for i in ids: j = (i + 1) % n; f += [[i, j, n + j, n + i], [n + i, n + j, 2 * n + j], [n + i, 2 * n + j, 2 * n + i], [2 * n + i, 2 * n + j, 3 * n]]
    K.add(layer, (v, f, [mat] * len(f))); C.solid(q1, min(g), zt - h * 0.3, tag, 'detail')
