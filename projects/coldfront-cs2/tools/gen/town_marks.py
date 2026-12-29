"""town_marks.py: the buildings and shapes of mg_coldfront that exist once: gate rooms with their outer stairs, church and tower, roundhouse, mill wheel, town hall on
columns, roofs over places, watchtower, water tower, chimneys, headframes, trees.

  SPECIAL      house id -> function that builds it instead of town_house.opened / closed
  gate_room, canopies, landmarks, trees, wheel_at_mill   called by town.build
Heights from the layout; anything put here on top of it is said in a C.note. AI-generated (Claude) for skink52."""
import math, re
import shapes as S, ground_look as LK
import church_in, props_in, props_out as P_OUT, town_house as H, town_parts as T
from town_parts import Side, Kit, Roof
from town_cover import Fr, tri

TANK_WAY = 120.0                                         # no roof post nearer than this to the middle of a street tanks use


# ---------------------------------------------------------------- gate rooms
def turn(p, back): return [(-q[0], -q[1]) for q in p] if back else list(p)


def gate_room(C, r):
    """room over the street between the gate tower and the house opposite, under one roof, with arches on both street faces and an outer stair down to the lane inside the wall"""
    p = S.ccw(C.core.poly_of(r)); key = 'town/' + r['id']; f, c = float(r['floor']), float(r['ceil']); can = next(q for q in C.d['canopies'] if q['id'] == r['id'])
    under, top = float(can['clear']), float(can['clear'] + can['t']); K = Kit(C, key, (0.0, 1.0)); back = r['id'].endswith('_e')
    wall = 'rubble' if not back else 'ashlar'; W = next(b for b in C.d['buildings'] if b['id'] == ('E2' if back else 'W2')); q = S.grow(p, -12)
    land = turn([(-1060, -196), (-982, -222), (-926, -228), (-926, -140), (-1060, -140)], back); door = turn([(-1060, -168)], back)[0]; moved = []
    ops = {}
    for w in r['windows']: k, s = H.on_edge(p, w); ops.setdefault(k, []).append([s, float(w[2]), 40.0, 88.0, 'open'])
    for d in C.gate_doors:
        if d['room'] == r['id']: k, s = H.on_edge(p, (d['x'], d['y'])); ops.setdefault(k, []).append([s, 64.0, -9.0, 104.0, 'way'])
    ways = set()
    for d in getattr(C, 'way_doors', ()):                             # the covered way over the ring road (town_way.py)
        if d.get('room') == r['id']: k, s = H.on_edge(p, (d['x'], d['y'])); ops.setdefault(k, []).append([s, d['w'], -9.0, 104.0, 'way']); ways.add(k)
    k, s = H.on_edge(p, door); L = math.dist(p[k - 1], p[k]); s = min(max(s, 40.0), L - 40.0)
    for o in ops.get(k, []):                                          # the slit stands where the outer door has to be: it moves along the wall
        if abs(o[0] - s) < (o[1] + 56) / 2 + 6: o[0] = s + math.copysign((o[1] + 56) / 2 + 8, o[0] - s); moved.append(o)
    if moved:
        C.note('%s: window slit moved %d u along its wall, the outer stair needs the place' % (r['id'],
            round(abs(moved[0][0] - H.on_edge(p, min(r['windows'], key=lambda w: w[2]))[1]))))
    ops.setdefault(k, []).append([s, 56.0, -9.0, 100.0, 'way'])
    for k in range(4):
        sd = Side(p[k - 1], p[k], f); l = sorted(ops.get(k, [])); o = [t[:4] for t in l]; street = l and any(t[4] == 'open' for t in l) or k in ways or k == H.on_edge(p, door)[0]
        shp, parts = T.slab(sd, 12, under - f, top - f, o, wall, 'inside', q[k - 1], q[k], True); K.add('world', shp)
        for a, u, v in parts: C.solid(a, u, v, r['id'])
        for t in l:
            K.add('trim', T.casing(sd, t[0], t[1], max(t[2], 0), t[3], 'sill', 6, 2.4, t[4] == 'open'))
        if street:
            K.add('trim', T.level(sd, top - f - 14, top - f - 4, 4, 'sill'), T.level(sd, under - f, under - f + 8, 4, 'sill')); w = sd.L; g = Side(p[k - 1], p[k], 0)
            K.add('trim', T.arch(g, w / 2, w - 2, under + .5, 34, 12, wall, n=6))
    K.add('world', S.prism(q, under + .1, f, 'planks', 'floor_w', 'boards'), S.prism(q, c, top, 'inside', 'r_felt', 'boards')); C.solid(p, under, f, r['id'])
    C.solid(p, c, top, r['id']); C.floor(p, f, r['id'])
    R = Roof(p, top, 70, over=6, verge=0); K.add('world', R.body('r_slate', wall)); K.add('trim', R.trims('r_slate', 'fascia', 'gutter', (False, False)))
    T.mesh(C, S.prism(p, f - .6, f - .1, 'floor_w'), 'detail', key + '/floor')
    # landing and stair
    u = (math.cos(math.radians(W['yaw'])), math.sin(math.radians(W['yaw']))); sg = -1 if back else 1; hi = turn([(-953, -229)], back)[0]
    lo = (hi[0] - sg * u[0] * 208, hi[1] - sg * u[1] * 208); land = S.ccw(land); g0 = min(C.surf(*lo), C.surf(*hi)); g = C.surf(*lo); n = 13
    K.add('detail', S.prism(land, f - 12, f, 'timber', 'planks', 'boards')); C.solid(land, f - 12, f, r['id'] + ' stair', 'detail'); C.floor(land, f, r['id'] + ' landing')
    T.mesh(C, S.stair(lo, hi, 56, g, f, wall, steps=n, foot=g0 - 10), 'detail', key + '/stair'); C.solid(S.strip(lo, hi, 56), g0 - 10, f, r['id'] + ' stair', 'detail')
    sl = S.ccw(S.strip(lo, hi, 56)); C._count('town/outer stairs')
    out = min((Side(sl[j - 1], sl[j]) for j in range(4)), key=lambda e: -math.dist(e.at(e.L / 2, 0), C.core.centroid(C.core.np.array(C.core.poly_of(W)))) if e.L > 100 else 1e9)
    up = math.dist(out.a, lo) > math.dist(out.a, hi)
    za, zb = (f, g) if up else (g, f)                                   # rail along the free side of the flight, and round the landing
    for y0, y1, t in ((38, 42, 3), (18, 21, 2)):
        v = [out.P(s, d, z + y) for s, z in ((0, za), (out.L, zb)) for d, y in ((0, y0), (-t, y0), (-t, y1), (0, y1))]
        K.add('detail', T.hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], ['timber'] * 6))
    K.add('detail', *[out.box(s - 2, s + 2, -3, 0, za + (zb - za) * s / out.L - 12, za + (zb - za) * s / out.L + 42, 'timber', '') for s in (4, out.L * .33,
        out.L * .66, out.L - 4)])
    T.mesh(C, S.prism(out.solid(0, out.L, -2, 0), g - 8, f + 44, 'clip'), 'clip', key + '/stair_clip')
    for j in range(len(land)):
        e = Side(land[j - 1], land[j], f); m = e.at(e.L / 2, 0)
        if e.L < 60 or S.dist(*m, p) < 8 or S.dist(*m, C.core.poly_of(W)) < 12 or S.dist(*m, sl) < 12: continue
        K.add('detail', e.box(0, e.L, -3, 0, 38, 42, 'timber', ''), e.box(0, e.L, -3, 0, 18, 21, 'timber', ''), *[e.box(s - 2, s + 2, -3, 0, -12, 42, 'timber', '') for s in (3, e.L / 2, e.L - 3)])
        C.solid(e.solid(0, e.L, -3, 0), f, f + 44, r['id'] + ' rail', 'detail'); T.mesh(C, S.prism(e.solid(0, e.L, -3, 0), f, f + 44, 'clip'), 'clip', key + '/rail_clip')
    K.write({'world': 'room', 'detail': 'landing'})
    C.inner = getattr(C, 'inner', []) + [dict(id=r['id'], p=p, q=q, by={k: [tuple(o) for o in l] for k, l in ops.items()}, base=f, z=(f,), high=(c - f - 1,), wells=[], ends=[])]      # for town_rooms.py


# ---------------------------------------------------------------- church and tower
def church(C, i):
    def more(C, K, b, p, z, h, lk, sds, by):
        nave = [q for q in p if q[0] <= 290.5]; nave = S.ccw([(-210, 420), (290, 420), (290, 880), (-210, 880)]) if b['id'] == 'church' else nave
        R = Roof(nave, z + h, float(C.core.roof_ridge(b, C.core.np.array(p))), over=11, verge=6); K.add('world', R.body('r_slate', 'ashlar'))
        K.add('trim', R.trims('r_slate', 'sill', 'gutter', (False, True))); zr = z + h + 150 * R.k
        e = S.grow([(290, 500), (430, 500), (470, 570), (470, 730), (430, 800), (290, 800)], 8); e[0], e[5] = (284, e[0][1]), (284, e[5][1])
        v = [(*q, z + h - 4) for q in e] + [(284, 650, zr), (392, 650, zr)]
        K.add('world', T.hull(v, [[0, 1, 2, 3, 4, 5], [0, 1, 7, 6], [1, 2, 7], [2, 3, 7], [3, 4, 7], [4, 5, 6, 7], [0, 6, 5]], ['boards'] + ['r_slate'] * 6))
        K.add('trim', Fr((400, 650), 0, zr).bx(0, 0, -8, 3, 3, 50, 'iron'), Fr((400, 650), 0, zr).bx(0, 0, 26, 3, 18, 3, 'iron'))
        sd = Side(R.p[1], R.p[2], z)                                    # round window high in the east gable
        for sd in sds:
            for s in [x for x in H.bays(sd, 124, 40)] if sd.L > 100 else []:
                for q in (s - 62, s + 62): buttress(K, C, sd, q, by, h)
        for w in altar(C, b, z): K.add('detail', *w)
        church_in.build(C, i, b, p, z, h, by)
    lk = dict(typ='stone', wall='w_warm', base='w_warm', roof='r_slate', quoin=1, stone='ashlar', floor='ashlar', tall_glass=(136.0, 286.0)); H.LOOK['church'] = lk; return H.opened(C, i, more)


def buttress(K, C, sd, s, by, h):
    """stepped pillar against the wall: solid, 20 u deep; none at doors, windows or where a path needs the ground"""
    if s < 12 or s > sd.L - 12 or any(abs(s - o[0]) < o[1] / 2 + 34 for o in by.get(sd.k, [])): return
    q = sd.solid(s - 11, s + 11, 0, 22)
    if C.may_dress(sd.solid(s - 11, s + 11, .5, 22), 120, sd.z): return
    v = [sd.P(x, d, y) for x in (s - 11, s + 11) for d, y in ((0, -20), (22, -20), (22, h * .52), (12, h * .6), (12, h * .8), (0, h * .88))]
    f = [[0, 1, 2, 3, 4, 5], [6, 7, 8, 9, 10, 11]] + [[a, (a + 1) % 6, (a + 1) % 6 + 6, a + 6] for a in range(6)]
    c = [(v[a][0] - sd.a[0]) * sd.u[0] + (v[a][1] - sd.a[1]) * sd.u[1] for a in (0, 6)]; m = ['ashlar'] * 8; sh = (v, f, m); K.add('detail', orient(sh, sd, s))
    C.solid(q, sd.z - 20, sd.z + h * .5, 'buttress', 'detail')


def orient(sh, sd, s):
    """turns the two ends of a profile body outward; its sides are listed end by end and follow"""
    v, f, m = sh; good = [f[0][::-1], f[1]] + f[2:]; t = (v, good, m); return t if T.P.volume(t) > 0 else (v, [q[::-1] for q in good], m)


def altar(C, b, z):
    """the altar against the east wall of the choir, its back panel to the wall (18 deep: the way round the cellar stair stays 46 wide)"""
    if not props_in.ready(C): return []
    import room_sets as Q
    f = Fr((449, 650), -90, z); C.solid(S.rect((449, 650), (18, 72)), z, z + 42, 'altar', 'detail'); out = [[f.bx(0, -1, 0, 66, 15, 4, 'ashlar'), f.bx(0, -.5, 4, 56, 13, 32, 'ashlar'), f.bx(0, 0, 36, 68, 16, 2, 'sill'), f.bx(0, 0, 38, 72, 18, 4, 'sill'), f.bx(0, 6.3, 10, 40, 1.2, 20, 'plaster'),
        f.bx(0, -7.4, 42, 62, 2.6, 28, 'planks_d'), f.bx(0, -6.6, 70, 66, 4.2, 3, 'timber'), f.bx(0, -6.6, 42, 66, 4, 2.4, 'timber'), f.bx(0, -6.4, 73, 3, 3, 40, 'timber'), f.bx(0, -6.4, 98, 24, 3, 3, 'timber')] + [f.bx(x, -6.6, 44.4, 3, 4, 25.6, 'timber') for x in (-31.5, -10.5, 10.5, 31.5)] + [f.bx(0, .8, 42, 44, 17.4, .4, 'white'), f.bx(0, 9.2, 30, 44, .4, 12.4, 'white')]]
    def put(name, x, y, h, yaw=0.0, scale=1.0, tilt=(0.0, 0.0)):
        lo, hi, _ = Q.facts()[name]; a = math.radians(yaw); mx, my = (lo[0] + hi[0]) / 2 * scale, (lo[1] + hi[1]) / 2 * scale; C.prop('models/%s.vmdl' % Q.PROPS[name][0], (x - mx * math.cos(a) + my * math.sin(a), y - mx * math.sin(a) - my * math.cos(a), z + h - lo[2] * scale), yaw, scale, 'church/' + name, '0', tilt=tilt, disableshadows='1')
    put('candles', 449, 628, 42.4, 20); put('candles', 449, 673, 42, 200); put('papers', 446, 648, 42.6, 85)
    return out


def tower(C, i):
    """church tower: open porch, belfry with louvres, clock stopped at 5:47, broach spire"""
    H.LOOK['church_tower'] = dict(typ='stone', wall='w_warm', base='ashlar', roof='r_slate', tower=1, quoin=1, stone='ashlar', own_roof=1)
    def more(C, K, b, p, z, h, lk, sds, by):
        c = S.centre(p); e = S.grow(p, 9); a = S.grow(p, -34); q = S.rect(c, (124, 124)); top = z + h
        K.add('world', T.loft([[(*w, y) for w in g] for g, y in ((e, top - 4), (a, top + 62))], ['r_slate'] * 4, ('boards', 'r_slate')), S.cone(c, 60, top + 40, top + 290, 8, 'r_slate'))
        f = Fr(c, 0, top + 284)
        K.add('trim', f.bx(0, 0, 0, 3, 3, 46, 'iron'), f.bx(0, 0, 22, 3, 24, 3, 'iron'), f.can(0, 0, 4, 6, 9, 'yellow', n=8))
        for sd in sds:
            for s in (sd.L * .32, sd.L * .68):                         # belfry
                for u in range(6):
                    K.add('trim', T.hull([sd.P(x, d, h - 150 + u * 15 + y) for x in (s - 19, s + 19) for d, y in ((.4, 0), (5, -7), (5, -5), (.4, 11))],
                        [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6]], ['planks_d'] * 5))
                K.add('trim', sd.box(s - 19, s + 19, 0, .4, h - 156, h - 62, 'soot', 'btulr'), T.casing(sd, s, 38, h - 158, h - 62, 'sill', 6, 3, True))
            K.add('trim', T.level(sd, h - 186, h - 176, 5, 'sill')); z0 = h - 240
            ring = lambda r0, n=20: [(sd.L / 2 + r0 * math.cos(2 * math.pi * k / n), z0 + r0 * math.sin(2 * math.pi * k / n)) for k in range(n)]
            K.add('trim', sd.plate(ring(40), 0, 3, 'iron'), sd.plate(ring(35), 3, 4, 'white')); ang = lambda t: math.pi / 2 - 2 * math.pi * t
            for t, L, w in ((47 / 60, 30, 3), ((5 + 47 / 60) / 12, 20, 4.5)):
                K.add('trim', sd.bar(sd.L / 2, z0, sd.L / 2 + L * math.cos(ang(t)), z0 + L * math.sin(ang(t)), w, 5.4, 'soot', 4))
            K.add('trim', *[sd.bar(sd.L / 2 + 27 * math.cos(x), z0 + 27 * math.sin(x), sd.L / 2 + 33 * math.cos(x), z0 + 33 * math.sin(x), 2.4, 4.6, 'soot',
                4) for x in [math.pi * k / 6 for k in range(12)]])
    return H.opened(C, i, more)


# ---------------------------------------------------------------- roundhouse, mill
def roundhouse(C, i):
    H.LOOK['D_roundhouse'] = dict(typ='block', wall='brick_r', base='brick_r')
    def more(C, K, b, p, z, h, lk, sds, by):
        for sd in sds:
            o = by.get(sd.k, [])
            K.add('trim', T.level(sd, h - 22, h - 8, 5, 'brick_r'),
                *[sd.box(max(0, s - 10), min(sd.L, s + 10), 0, 4, -20, h - 22, 'brick_r', 'b') for s in [10, sd.L - 10] if all(abs(s - q[0]) > q[1] / 2 + 12 for q in o)])
            for s, w, lo, hi, kind in o:
                if w > 100: K.add('trim', sd.box(s - w / 2 - 10, s + w / 2 + 10, 0, 5, hi + 4, hi + 18, 'sill', 'b')); vent(K, sd, s, h)
    return H.opened(C, i, more)


def vent(K, sd, s, h):
    """smoke vent on the roof over a stall"""
    for a, b, z, y, m in ((-15, 15, -2, 40, 'planks_d'), (-22, 22, 40, 46, 'r_tin')):
        K.add('detail', sd.box(s + a, s + b, -70 - (8 if m == 'r_tin' else 0), -40 + (8 if m == 'r_tin' else 0), h + z, h + y, m, ''))


def wheel_at_mill(C, i):
    """overshot wheel on the river side of the sluice house: half in the water, a clip keeps men out of it"""
    b, p, z = H.house(C, i); R = C.R; best = None
    def wet(x, y): i, j = int((x - R.x0) / R.cell), int((y - R.y0) / R.cell); w = float(R.water[j, i]); return w if w > float(R.ground[j, i]) + 4 and w > -900 else None
    for k in range(4):
        sd = Side(p[k - 1], p[k], 0.0); w = [wet(*sd.at(s, 30)) for s in (sd.L * .3, sd.L * .5, sd.L * .7)]
        if all(q is not None for q in w) and (best is None or sd.L > best[0].L): best = (sd, w[1])
    if not best: C.note('no mill wheel: no wall of %s stands at the water' % b['id']); return
    sd, w = best; f = Fr(sd.at(sd.L / 2, 26), math.degrees(math.atan2(sd.u[1], sd.u[0])), w); r = 66.0; K = Kit(C, 'town/%s/wheel' % b['id'], sd.u); h = r * .55
    g = Fr(f.at(0, 0), f.yaw, w + h - r)
    n = 16; pts = lambda x: [(x * math.cos(2 * math.pi * k / n), r + x * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]
    for d in (-17, 17):
        for (a, b1), (c, e), (a2, b2), (c2, e2) in zip(pts(r), pts(r)[1:], pts(r - 9), pts(r - 9)[1:]):
            v = [g.P(s, d + y, q) for y in (-1.5, 1.5) for s, q in ((a, b1), (c, e), (c2, e2), (a2, b2))]
            K.add('trim', T.hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6]], ['timber'] * 4))
        for k in range(4):
            x = math.pi * k / 4
            K.add('trim', T.loft([[g.P(e * (r - 8) * math.cos(x) - q * 3 * math.sin(x), d + y * 1.5, r + e * (r - 8) * math.sin(x) + q * 3 * math.cos(x)) for q,
                y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for e in (-1, 1)], ['timber'] * 4, ('timber', 'timber')))
    for k in range(n):
        x = 2 * math.pi * (k + .5) / n; c, s = math.cos(x), math.sin(x)
        K.add('trim', T.loft([[g.P(e * c - q * s, y, r + e * s + q * c) for q, y in ((-1.2, -16), (1.2, -16), (1.2, 16), (-1.2, 16))] for e in (r - 14, r + 4)], ['planks'] * 4,
            ('planks', 'planks')))
    K.add('trim', T.loft([[g.P(5 * math.cos(q), y, r + 5 * math.sin(q)) for q in [math.pi * k / 4 for k in range(8)]] for y in (-34, 24)], ['timber'] * 8, ('timber', 'iron')))
    K.write(); q = g.solid(-r, r, -22, 22); T.mesh(C, S.prism(S.ccw(q), w - 40, w + h + r, 'clip'), 'clip', 'town/%s/wheel/clip' % b['id'])


# ---------------------------------------------------------------- roofs over places
def town_hall(C, o):
    """two storeys of timber frame on the stone columns of the market, roof with a clock turret. Its underside is the ceiling of flag C"""
    p = S.ccw(C.core.poly_of(o)); z = C.ground(*S.centre(p)) + o['clear']; h = 214.0; K = Kit(C, 'canopy/rathaus', Side(p[0], p[1]).u); r = C.rng('town/rathaus')
    lk = dict(typ='timber', wall='w_cream', base='w_cream', tim='timber_r', roof='r_red', sh=None, frame='frame', rng=r, state='whole', west=True, pat=1, dorm='gable',
        rk='gable', eave=30, chim=0)
    fl = [0.0, 104.0, h]; q = S.grow(p, -8); K.add('world', T.block(q, z + 12, z + h, 'pane', 'r_felt', 'boards')); C.solid(p, z, z + o['t'], 'rathaus')
    T.mesh(C, S.prism(p, z, z + 12, 'timber', None, 'boards'), 'world', 'canopy/rathaus')
    for k in range(4):
        sd = Side(p[k - 1], p[k], z); sd.k, sd.free, sd.wide, sd.blind, sd.g, sd.lo = k, 260, 260, False, 0.0, 0.0
        ops = [(s, 44.0, a + 30, a + 88) for a in fl[:2] for s in H.bays(sd, 76)]; T_ = dict(lk); s, _ = T.slab(sd, 8, 12, h, ops, 'w_cream'); K.add('detail', s)
        for a, b in zip(fl, fl[1:]): K.add('trim', T.framing(sd, max(a, 3.0), min(b, h - 2), [t for t in ops if a < t[2] < b], 'timber_r', r, 1 if a else 2))
        for t in ops: K.add('trim', T.window(sd, *t, 'frame', 8.0, (1, 1), 'pane_lit' if r.random() < .12 else None, 'timber_r'))
        for s in H.bays(sd, 110, 0): K.add('trim', *[sd.bar(s + e * 30, -26, s + e * 6, 2, 7, -10, 'timber', -18, '') for e in (-1, 1)])
    b = dict(roof='gable', ridge=130); sds = [Side(p[k - 1], p[k], z) for k in range(4)]
    for sd in sds: sd.free = sd.wide = 260.0
    R = H.roof_of(C, K, dict(o, roof='gable', ridge=130), p, z, h, lk, sds, 130.0); c = R.P(R.L / 2, 0, 0)[:2]; yaw = math.degrees(math.atan2(R.u[1], R.u[0]))
    f = Fr(c, yaw, R.z + R.rise)
    K.add('detail', f.bx(0, 0, -46, 58, 58, 100, 'w_cream'), T.loft([[(*w, f.z + y) for w in S.rect(c, (x, x), yaw)] for y,
        x in ((50, 74), (56, 74), (100, 30), (112, 22), (170, 1.2))], ['r_slate'] * 4, ('boards', 'r_slate')))
    K.add('trim', *[f.bx(a * 27.5, e * 27.5, -40, 6, 6, 92, 'timber_r') for a in (-1, 1) for e in (-1, 1)])
    for e in (-1, 1):
        g = Side(f.at(-29 * e, 29 * e), f.at(29 * e, 29 * e), f.z); m = 29.0; g = g if g.n[0] * (f.n[0] * e) + g.n[1] * (f.n[1] * e) > 0 else Side(g.b, g.a, f.z)
        K.add('trim', g.plate([(m + 20 * math.cos(2 * math.pi * k / 16), 24 + 20 * math.sin(2 * math.pi * k / 16)) for k in range(16)], 0, 2, 'white'),
            g.bar(m, 24, m - 13, 27, 2.5, 3.2, 'soot', 2), g.bar(m, 24, m + 2, 15, 3, 3.2, 'soot', 2))
    K.write({'world': 'body', 'detail': 'skin'})


def canopies(C):
    for o in C.d['canopies']:
        if o['id'].startswith('gate_room'): continue
        if o['id'] == 'rathaus': town_hall(C, o); continue
        import rail_extra
        if rail_extra.canopy(C, o): continue                                         # signal bridge and salt conveyor, models of their own
        p = S.ccw(C.core.poly_of(o)); z = float(o['z']) if 'z' in o else C.ground(*C.core.centroid(C.core.np.array(p))) + o['clear']; t = float(o.get('t', 12))
        K = Kit(C, 'canopy/' + o['id'], Side(p[0], p[1]).u); C.solid(p, z, z + t, o['id'])
        if o['id'].startswith('net_'):
            if P_OUT.net(C, K, o, p, z, t): pillars(C, K, dict(o), p, z, 5.0, 'planks'); K.write()
            else: net(C, K, o, p, z, t)
            continue
        note = o.get('note', ''); big = t > 40; roof = 'r_tin' if S.centre(p)[0] > 0 else 'r_brown'; parts = S.convex_parts(p)
        T.mesh(C, S.prisms(parts, z + (3 if not big else 0), z + t, 'fascia' if not big else 'siding', roof if not big else 'r_felt', 'boards'), 'world' if t >= 100 else 'detail',
            'canopy/' + o['id'])
        for k in range(len(p)):
            sd = Side(p[k - 1], p[k], z)
            if not big: K.add('trim', sd.box(-2, sd.L + 2, -1, 2.5, -2, t + 2, 'fascia' if S.centre(p)[0] < 0 else 'gutter', ''))
            else:
                K.add('trim', *[sd.box(s - 3, s + 3, -1, 3, -2, t, 'iron', '') for s in [sd.L * j / max(1, round(sd.L / 90)) for j in range(max(1, round(sd.L / 90)) + 1)]],
                    *([sd.box(18, sd.L - 18, 0, 1, t * .34, t * .7, 'pane', 'btulr')] if sd.L > 60 else []))
        if len(p) == 4:
            a, b = sorted((Side(p[k - 1], p[k], z) for k in (0, 1)), key=lambda s: -s.L); n = max(1, round(a.L / 60))
            K.add('trim', *[a.box(a.L * j / n - 3, a.L * j / n + 3, -b.L + 2, -2, -7, 3, 'timber' if not big else 'iron', 't', (*a.n, 0.0)) for j in range(1, n)])
        n = pillars(C, K, o, p, z, 14.0 if big or t > 20 else 8.0, 'iron' if big or S.centre(p)[0] > 0 else 'timber')
        if n < 3: held(C, K, o, p, z, t, n)
        K.write()


HANGS = {'D_coal': 'D_signals'}                                        # a roof under a bridge whose ground is full of ways: it hangs from the bridge


def held(C, K, o, p, z, t, n):
    """a roof that has too few posts, because men and hulls need the ground under its edge: steel rods up to the bridge over it, or raking struts from the house wall it leans on"""
    m = 'steel' if S.centre(p)[0] > 0 else 'timber'; k = 0; up = next((q for q in C.d['canopies'] if q['id'] == HANGS.get(o['id'])), None)
    if up:
        x0, y0, x1, y1 = up['box']; top = C.ground(*C.core.centroid(C.core.np.array(S.ccw(C.core.poly_of(up))))) + up['clear']; b = S.bounds(p); lo, hi = max(b[0], x0) + 12, min(b[2], x1) - 12; y = y1 - 14.0
        for x in (lo, (lo + hi) / 2, hi):
            f = Fr((x, y), 0.0, 0.0); K.add('trim', f.bx(0, 0, z + t - 1, 2.4, 2.4, top - z - t + 3, m, 'tu'), f.bx(0, 0, z + t - .5, 11, 11, 2.2, 'iron', 'u'), f.bx(0, 0, top - 2.4, 12, 12, 2.4, 'iron', 't'), f.bx(0, 0, z + t + 26, 5, 5, 11, 'iron')); k += 1
    else:
        for b in C.d['buildings']:
            if b.get('state') == 'ruin': continue
            B = S.ccw(C.core.poly_of(b)); sd = next((Side(p[i - 1], p[i], z) for i in range(len(p)) if max(S.dist(*p[i - 1], B), S.dist(*p[i], B)) < 7), None)
            if sd is None: continue
            doors = [q for q in b.get('doors') or [] if S.edge_dist(*q[:2], (sd.a, sd.at(sd.L, 0))) < 14]; g = max(C.surf(*sd.at(s, -30)) for s in (10, sd.L / 2, sd.L - 10)); drop = min(40.0, z - g - 78.0)
            if drop < 14: continue
            for j in range(max(2, round(sd.L / 75)) + 1):
                s = 8 + (sd.L - 16) * j / max(2, round(sd.L / 75)); c = sd.at(s, 0)
                if any(math.dist(c, q[:2]) < q[2] / 2 + 8 for q in doors): continue
                r = 2.6; v = [sd.P(s + e, *q) for e in (-r, r) for q in ((1.0, -drop), (1.0, -drop + 7.5), (-drop * 1.05 - 5, 1.0), (-drop * 1.05 + 2, 1.0))]; F = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 2, 6, 4], [1, 5, 7, 3], [0, 4, 5, 1], [2, 3, 7, 6]]
                np = C.core.np; q = np.array(v)
                if np.dot(np.cross(q[1] - q[0], q[3] - q[0]), q[4] - q[0]) > 0: F = [w[::-1] for w in F]
                K.add('trim', (v, F, [m] * 6), sd.box(s - 3.4, s + 3.4, -2.2, 1.0, -drop - 5, -.2, m, 'f')); k += 1
    C.note('%s: %d posts and %d %s' % (o['id'], n, k, 'rods to the bridge over it' if up else 'struts from the wall'))


def may_stand(C, c, q, g, h):
    """a thin post may stand among a deploy group, as long as it is 34 u from every man's place; tank lanes, walks, doors and stairs stay free"""
    if C.hits(q, g + 1, g + max(40.0, h)) or any(S.touch(q, w) for w in C.holes): return False
    if any(r.get('tank') and C.core.line_dist(C.core.np.array([c[0]]), C.core.np.array([c[1]]), C.core.np.array(r['line'], float)[:, :2])[0][0] < min(TANK_WAY, r.get('w', 340) / 2) for r in C.d['roads']): return False
    for k in C._near(C._khash, S.bounds(q)):
        w, tag = C.keep[k]
        if S.touch(q, w) and (re.match('tank|walk|door|stair', tag) or math.dist(c, S.centre(w)) < 34): return False
    return True


def pillars(C, K, o, p, z, w, mat):
    """posts under the corners and along the sides, where the ground is free of men's and tanks' ways and of houses"""
    n = 0; done = []; sds = [Side(p[k - 1], p[k]) for k in range(len(p))]
    at = [(sd, [min(max(sd.L * j / m + off + (w if j == 0 else 0), w), sd.L - w) for off in (0, 26, -26, 52)]) for sd in sds for m in [max(1, round(sd.L / 190))] for j in range(m)]
    at += [(sd, [min(max(s, w), sd.L - w)]) for sd in sds for s in range(0, int(sd.L) + 12, 12)]        # when that leaves fewer than three: anywhere on the edge, well apart
    first = sum(max(1, round(s.L / 190)) for s in sds)
    for i, (sd, S_) in enumerate(at):
        late = i >= first
        if late and n >= 3: break
        for s_ in S_:
            c = sd.at(s_, -w); q = S.rect(c, (w, w), math.degrees(math.atan2(sd.u[1], sd.u[0]))); g = C.surf(*c)
            if any(math.dist(c, d) < (90 if late else 60) for d in done): break
            if not S.inside(*c, p) or not may_stand(C, c, S.grow(q, 3), g, z - g - 4): continue
            f = Fr(c, math.degrees(math.atan2(sd.u[1], sd.u[0])), g)
            if mat == 'iron':                                                              # rolled steel in grey-green paint on a grey footing, rust where the wet stands
                e = min(w, 10.0); q = S.rect(c, (e, e), f.yaw); K.add('detail', *[f.bx(0, k * (e / 2 - .9), 5, e, 1.8, z - g - 5, 'steel', 'u') for k in (-1, 1)], f.bx(0, 0, 5, 2, e - 3.6, z - g - 5, 'steel', 'tu'))
                K.add('trim', f.bx(0, 0, -12, e + 9, e + 9, 15, 'concrete', 'u'), f.bx(0, 0, 3, e + 3.4, e + 3.4, 2.4, 'iron', 'u'), *[f.bx(0, k * (e / 2 - .9), 5.4, e + .5, 2.3, 15 + 5 * (n % 3), 'iron', 'u') for k in (-1, 1)], f.bx(0, 0, z - g - 6, e + 3, e + 3, 5, 'steel', 't'))
            elif not P_OUT.post(C, K, f, w, z - g, mat, n): K.add('detail', f.bx(0, 0, -16, w, w, z - g + 16, mat)); K.add('trim', f.bx(0, 0, -4, w + 8, w + 8, 9, 'concrete'))
            C.solid(q, g - 16, z, o['id'] + ' post', 'detail'); done.append(c); n += 1; break
    if n < 2: C.note('%s: %d posts only, no free ground under its edge' % (o['id'], n))
    return n


def net(C, K, o, p, z, t):
    """tarpaulin or net on poles, hanging between them"""
    a, b, _, d = p; n = 6
    X = [[(a[0] + (b[0] - a[0]) * i / n + (d[0] - a[0]) * j / n, a[1] + (b[1] - a[1]) * i / n + (d[1] - a[1]) * j / n) for j in range(n + 1)] for i in range(n + 1)]
    r = C.rng('town/' + o['id']); m = 'canvas' if r.random() < .6 else 'hedge'
    def h(i, j): return z + t * (.25 + .75 * max(abs(i / n - .5), abs(j / n - .5)) * 2 * (.75 + .25 * math.cos(math.pi * 4 * i / n) * math.cos(math.pi * 4 * j / n)))
    v = [(*X[i][j], h(i, j) - e) for e in (0, 1.2) for i in range(n + 1) for j in range(n + 1)]; N = n + 1; f = []; k = N * N
    for i in range(n):
        for j in range(n):
            q = [i * N + j, (i + 1) * N + j, (i + 1) * N + j + 1, i * N + j + 1]
            f += [[q[0], q[1], q[2]], [q[0], q[2], q[3]], [k + q[2], k + q[1], k + q[0]], [k + q[3], k + q[2], k + q[0]]]
    rim = [i * N for i in range(n)] + [n * N + j for j in range(n)] + [i * N + n for i in range(n, 0, -1)] + list(range(n, 0, -1))
    f += [[k + e, k + g, g, e] for e, g in zip(rim, rim[1:] + rim[:1])]
    T.mesh(C, (v, f, [m] * len(f)), 'detail', 'canopy/' + o['id']); pillars(C, K, dict(o), p, z, 5.0, 'planks'); K.write()


# ---------------------------------------------------------------- landmarks
def landmarks(C):
    x0, y0, _, x1, y1, _ = C.shell
    for o in C.d['landmarks']:
        p = S.ccw(C.core.poly_of(o)); b = S.bounds(p)
        if o.get('shape') == 'cone' or b[0] < x0 or b[1] < y0 or b[2] > x1 or b[3] > y1: continue        # stands in the 3D sky (light.py)
        c = S.centre(p) if 'at' not in o else tuple(o['at']); lo = C.low(p)[0]; z = float(o['z']) if 'z' in o else C.surf(*c); h = float(o['h'])
        K = Kit(C, 'landmarks/' + o['id']); f = Fr(c, o.get('yaw', 0.0), z); r = C.rng('town/mark/' + o['id']); w = max(b[2] - b[0], b[3] - b[1]); base = min(lo, z) - 8
        host = next((H.house(C, i) for i in range(len(C.d['buildings'])) if S.inside(*c, H.house(C, i)[1])), None)
        fn = next(v for k, v in (('E_tower', watchtower), ('watertower', watertower), ('vane', turret), ('chimney', chimney), ('mast', mast), ('shaft', headframe),
            ('radome', radome), ('crane', crane), ('', works)) if k in o['id'])
        if fn in (turret, mast, chimney) and host and host[0].get('state') != 'ruin': base = host[2] + host[0]['h'] - 6                              # stands on the roof: nothing of it in the rooms
        fn(K, f, w, h, base - z, r, p); K.write()
        for q in S.convex_parts(p): C.solid(q, base, z + h, o['id'])


def watchtower(K, f, w, h, lo, r, p):
    K.add('world', f.bx(0, 0, lo, w - 14, w - 14, h - 96 - lo, 'concrete'))
    K.add('detail', f.bx(0, 0, h - 96, w + 16, w + 16, 8, 'sill'), f.bx(0, 0, h - 88, w, w, 34, 'concrete'), f.bx(0, 0, h - 54, w - 8, w - 8, 40, 'pane'),
        f.bx(0, 0, h - 14, w + 14, w + 14, 14, 'sill', '', None, 'r_felt'), f.bx(0, 0, h, 20, 20, 14, 'gutter'))
    K.add('trim', *[f.bx(a * (w / 2 - 3), e * (w / 2 - 3), h - 54, 6, 6, 40, 'concrete', 'tu') for a in (-1, 0, 1) for e in (-1, 0, 1) if a or e],
        *[f.bx(0, 0, z, w - 11, w - 11, 3, 'sill') for z in range(60, int(h - 110), 62)], *[f.bx(0, -(w / 2 - 6), z, 16, 3, 2, 'iron') for z in range(10, int(h - 100), 14)],
        f.bx(0, 0, h + 14, 3, 3, 44, 'iron'))


def watertower(K, f, w, h, lo, r, p):
    R = w / 2
    K.add('world', f.can(0, 0, lo, R * .9, h * .68 - lo, 'brick_r', None, 16, R * .78), f.can(0, 0, h * .68, R * .8, 22, 'brick_r', None, 16, R * 1.16),
        f.can(0, 0, h * .68 + 22, R * 1.16, h * .2, 'brick_r', None, 16))
    K.add('world', f.can(0, 0, h * .88 + 20, R * 1.3, h * .12 + 14, 'r_slate', None, 16, 3))
    K.add('trim', *[f.can(0, 0, z, x, 7, 'sill', None, 16) for z, x in ((16, R * .94), (h * .44, R * .86), (h * .68 + 20, R * 1.2), (h * .86 + 18, R * 1.2))],
        *[g.bx(0, 0, y, 16, 3, 34, 'pane') for k in range(8) for a in [math.pi * k / 4] for y,
        x in ((h * .74, 1.165),) for g in [Fr((f.a[0] + R * x * .985 * math.sin(a), f.a[1] - R * x * .985 * math.cos(a)), math.degrees(a), f.z)]])


def turret(K, f, w, h, lo, r, p):
    K.add('detail', f.bx(0, 0, lo, w, w, h - 62 - lo, 'planks_d'),
        T.loft([[(*q, f.z + y) for q in S.rect(f.a, (x, x), f.yaw)] for y, x in ((h - 62, w + 12), (h - 40, w * .6), (h, 1.2))], ['r_slate'] * 4, ('boards', 'r_slate')))
    K.add('trim', *[f.bx(a * w * .5, e * w * .5, h - 96, 1.6 if a else w * .6, 1.6 if e else w * .6, 26, 'soot') for a, e in ((1, 0), (-1, 0), (0, 1), (0, -1))],
        f.bx(0, 0, h - 2, 2, 2, 34, 'iron'), f.bx(4, 0, h + 20, 20, 1.5, 9, 'iron'))


def chimney(K, f, w, h, lo, r, p):
    """factory stack: square foot, tapered shaft, collar. On a house it starts at the eaves (lo > 0), so that no part of it stands in a room"""
    t = max(h * .22, lo + 62 if lo > 0 else 0); e = h * .96; K.add('world', f.bx(0, 0, lo, w, w, t - lo, 'brick_r'), f.can(0, 0, t, w * .47, e - t, 'brick_r', None, 12, w * .33),
        f.can(0, 0, e, w * .38, h - e, 'brick_r', 'soot', 12))
    K.add('trim', f.bx(0, 0, t - 8, w + 7, w + 7, 9, 'sill'), *[f.can(0, 0, t + (e - t) * k, w * (.47 - .14 * k) + 1.4, 5, 'iron', None, 12) for k in (.22, .43, .65, .84)])


def mast(K, f, w, h, lo, r, p):
    q = [(-1, -1), (1, -1), (1, 1), (-1, 1)]; a = w / 2 - 2; n = max(3, int((h - lo) / 34)); K.add('detail', *[f.bx(x * a, y * a, lo, 3, 3, h - lo - 40, 'iron') for x, y in q])
    for k in range(n):
        z = lo + (h - 40 - lo) * k / n; e = (h - 40 - lo) / n
        for (x0, y0), (x1, y1) in zip(q, q[1:] + q[:1]):
            s = (x0, y0) if k % 2 else (x1, y1); t = (x1, y1) if k % 2 else (x0, y0)
            v = [f.P(u[0] * a + i, u[1] * a + j, zz) for u, zz in ((s, z), (t, z + e)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            K.add('trim', T.hull(v, [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], ['iron'] * 4))
    K.add('detail', f.bx(0, 0, h - 44, 5, 5, 44, 'iron')); K.add('trim', *[f.bx(0, 0, h - z, 60 - z, 2, 2, 'iron') for z in (4, 14, 24, 34)])


def headframe(K, f, w, h, lo, r, p):
    """winding tower of the potash mine"""
    a = w / 2 - 10; m = 'iron'; n = 7; K.add('world', f.bx(0, 0, lo, w * .7, w * .7, h * .16 - lo, 'siding', '', None, 'r_felt')); legs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    def at(k, z): e = a * (1 - .42 * z / h); return k[0] * e, k[1] * e, z
    def bar(p0, p1, t):
        flat_ = abs(p0[2] - p1[2]) < 1; n = T.unit((p0[1] - p1[1], p1[0] - p0[0], 0))
        v = [f.P(q[0] + i * t * (n[0] if flat_ else 1), q[1] + (i * n[1] if flat_ else j) * t, q[2] + (j * t if flat_ else 0)) for q in (p0, p1) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        return T.hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], [m] * 6)
    K.add('detail', *[bar(at(k, 0), at(k, h * .9), 6) for k in legs]); z = [h * .9 * k / n for k in range(n + 1)]
    for u, v in zip(z, z[1:]):
        for i in range(4): x, y = legs[i], legs[(i + 1) % 4]; K.add('trim', bar(at(x, u), at(y, v), 2.6), bar(at(y, u), at(x, v), 2.6), bar(at(x, v), at(y, v), 3.0))
    K.add('detail', f.bx(0, 0, h * .9, w * .66, w * .66, 10, 'gutter'), *[f.disc(s, h * .9 + 48, d - 4, d + 4, 42, 'iron', None, 14) for s, d in ((-14, -20), (14, 20))],
        f.bx(0, 0, h * .9 + 10, w * .4, 6, 40, 'iron'))
    K.add('detail', f.bx(0, 0, h - 14, w * .6, w * .6, 12, 'r_tin'))


def crane(K, f, w, h, lo, r, p):
    """tower crane on its concrete foot: lattice mast, slewing ring, cab, jib and counter jib held by ties from the head"""
    m = 'yellow'; a = w * .30; top = h * .84; X_ = lambda q0, q1, t, k=m: post(f, q0, q1, t, k); C_ = [(-1, -1), (1, -1), (1, 1), (-1, 1)]; n = max(6, round(top / 46)); g = Fr(f.a, f.yaw + 24.0, f.z)
    K.add('world', f.bx(0, 0, lo, w, w, 22 - lo, 'concrete')); K.add('detail', *[f.bx(x * a, y * a, 20, 5, 5, top - 20, m) for x, y in C_], f.bx(0, 0, top, w * .8, w * .8, 9, 'iron'), g.bx(0, 0, top + 9, 34, 34, 22, m))
    for i in range(n):
        z, e = 20 + (top - 20) * i / n, 20 + (top - 20) * (i + 1) / n
        for k in range(4): (x, y), (u, v) = C_[k], C_[(k + 1) % 4]; x, y, u, v = (x, y, u, v) if i % 2 else (u, v, x, y); K.add('trim', X_((x * a, y * a, z), (u * a, v * a, e), 1.5), X_((x * a, y * a, e), (u * a, v * a, e), 1.3))
    # everything that turns is only looked at (layer trim, no body): a long arm over the lot must not stop the gunship's or an AA gun's shells
    b = top + 24; J, B = 600.0, 176.0; G = lambda q0, q1, t, k=m: post(g, q0, q1, t, k); n = 22; hi = h + 14
    K.add('trim', g.bx(24, -24, top - 6, 30, 22, 34, 'pane'), g.bx(24, -24, top + 27, 33, 25, 4, m), g.bx(-B + 17, 0, b - 34, 34, 38, 52, 'concrete'), g.bx(-B / 2, 0, b, B, 22, 4, 'gutter'), G((0, 0, top + 24), (0, 0, hi), 5))
    K.add('trim', G((8, -11, b), (J, -9, b + 3), 2.6), G((8, 11, b), (J, 9, b + 3), 2.6), G((8, 0, b + 26), (J, 0, b + 16), 2.8), *[G((s, d * 10.5, b + 4), (s, d * 10.5, b + 16), 1.0, 'iron') for s in (-B + 40, -B + 80, -B + 120) for d in (-1, 1)], *[G((-B + 36, d * 10.5, b + 16), (-10, d * 10.5, b + 16), .8, 'iron') for d in (-1, 1)])
    for i in range(n): s, e = 8 + (J - 12) * i / n, 8 + (J - 12) * (i + 1) / n; y = 11 if i % 2 else -11; t = b + 26 - 10 * (s + e) / 2 / J; K.add('trim', G((s, y * .9, b), ((s + e) / 2, 0, t), 1.2), G(((s + e) / 2, 0, t), (e, -y * .9, b), 1.2), G((s, -10, b), (s, 10, b), 1.1))
    K.add('trim', G((0, 0, hi), (J * .36, 0, b + 24), 1.2, 'iron'), G((0, 0, hi), (J * .76, 0, b + 20), 1.2, 'iron'), G((0, 0, hi), (-B + 12, 0, b + 6), 1.2, 'iron'), g.bx(J * .7, 0, b - 6, 18, 16, 6, 'iron'), *[g.bx(J * .7 + d, 0, b - 190, 1.3, 1.3, 184, 'iron') for d in (-4, 4)], g.bx(J * .7, 0, b - 204, 12, 9, 14, m), g.bx(J * .7, 0, b - 212, 3, 3, 8, 'iron'))
    q = K.C.__dict__.setdefault('snow_bars', []); q += [(g.P(12, d * 11, b + 2.6), g.P(J - 4, d * 9, b + 5.4), 3.0, 2.8) for d in (-1, 1)] + [(g.P(12, 0, b + 28.6), g.P(J - 4, 0, b + 18.7), 3.2, 3.2), (g.P(-B + 36, 0, b + 4), g.P(-20, 0, b + 4), 10.4, 4.6)]          # winter.town lays snow on them: (from, to, half width, thickness)
    K.C.__dict__.setdefault('snow_pads', []).extend([([g.at(24 + x * 16, -24 + y * 12) for x, y in C_], f.z + top + 31, 5.0), ([g.at(-B + 17 + x * 16.5, y * 18.5) for x, y in C_], f.z + b + 18, 5.5), ([f.at(x * w * .38, y * w * .38) for x, y in C_], f.z + top + 9, 4.0)])


def post(f, p, q, t, mat):
    """square bar between two points of a frame, 2 t thick"""
    d = T.unit(tuple(q[i] - p[i] for i in range(3))); u = T.unit(T.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0))); w = T.cross(d, u)
    return T.hull([f.P(*[e[k] + t * (i * u[k] + j * w[k]) for k in range(3)]) for e in (p, q) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], [mat] * 6)


def radome(K, f, w, h, lo, r, p):
    R = w * .36; K.add('world', f.can(0, 0, lo, w * .5, h - 2 * R - 20 - lo, 'concrete', 'r_felt', 16, w * .42))
    K.add('trim', f.can(0, 0, h - 2 * R - 24, w * .47, 8, 'sill', None, 16)); c = h - R; q = [(-1.0, .22), (-.72, .69), (-.3, .95), (.2, .98), (.62, .78), (.9, .43), (1.0, .06)]
    n = 14
    K.add('detail', T.loft([[f.P(R * e * math.cos(2 * math.pi * k / n), R * e * math.sin(2 * math.pi * k / n), c + R * y) for k in range(n)] for y, e in q], ['white'] * n,
        ('white', 'white')))


def works(K, f, w, h, lo, r, p):
    """mill of the potash works: tall sheds in steps with bands of dull glass"""
    x0, y0, x1, y1 = S.bounds(p); L, W = x1 - x0, y1 - y0; g = Fr(((x0 + x1) / 2, (y0 + y1) / 2), 0, f.z)
    for d, k, e in ((-W * .3, 1.0, .4), (W * .06, .78, .32), (W * .36, .56, .28)):
        z1 = h * k; b = S.ccw(S.rect(g.at(0, d), (L - 8, W * e - 2))); K.add('world', T.block(b, f.z + lo, f.z + z1, 'siding' if k < 1 else 'slabs', 'r_felt', None, 460.0))
        K.add('detail', T.parapet(b, f.z + z1, 14, 8, 'concrete'))
        for sd in [Side(b[j - 1], b[j], f.z) for j in range(4)]:
            for z in range(110, int(z1) - 60, 120):
                K.add('trim', *[sd.box(s0, s1, 0, .8, z, z + 44, 'pane', 'btulr') for s0,
                    s1 in [(sd.L * (j + .12) / 4, sd.L * (j + .88) / 4) for j in range(4)]] if sd.L > 120 else [sd.box(20, sd.L - 20, 0, .8, z, z + 44, 'pane', 'btulr')],
                    sd.box(8, sd.L - 8, 0, 3, z - 5, z, 'sill', 'b'))
    K.add('detail', *[g.can(s, -W * .3, h, 13, 74, 'iron', None, 10) for s in (-L * .25, 0, L * .25)])


# ---------------------------------------------------------------- trees
# stock trees: name -> (model, height, crown radius, skin, colour on the model). Poplars bring three distance steps and the skins Fall and Winter (bare); beech and cedar are light models
FO = 'models/props/de_nuke/hr_nuke/foliage/'; PO = 'models/foliage/trees/poplar/tree_poplar_'
TREE = {'gold': ((PO + 'adult_01.vmdl', 358, 55, 'Fall', '255 236 205'), (PO + 'adult_02.vmdl', 587, 72, 'Fall', '255 240 214')),
    'russet': ((FO + 'tree_small_beech_05.vmdl', 516, 152, 'default', '255 172 112'), (FO + 'tree_small_beech_01.vmdl', 352, 118, 'default', '255 190 105')),
    'small': ((FO + 'tree_small_beech_02.vmdl', 236, 66, 'default', '255 200 118'), (FO + 'tree_small_beech_03.vmdl', 189, 52, 'default', '255 182 110')),
    'dark': ((FO + 'cedar_tree_small_03.vmdl', 343, 70, 'default', '168 196 178'),),
    'burnt': ((PO + 'adult_01.vmdl', 358, 55, 'Winter', '74 68 64'), (PO + 'adult_02.vmdl', 587, 72, 'Winter', '84 78 72'))}
# winter (ground_look.SNOW): every broad-leaved tree is bare. Our own crowns with snow on the limbs (winter_trees.py, 1,900 to 2,400 triangles near, stock materials), the poplars' bare skin for the birches, a frosted cedar
WT = 'models/coldfront/winter/cf_w_tree_'; BARE = '206 204 208'
WINTER = {'gold': ((PO + 'adult_01.vmdl', 358, 55, 'Winter', '214 212 214'), (PO + 'adult_02.vmdl', 587, 72, 'Winter', '208 206 210')), 'ash': ((WT + 'ash.vmdl', 470, 140, 'default', BARE), (WT + 'broad_b.vmdl', 400, 152, 'default', BARE)),
    'russet': ((WT + 'broad_a.vmdl', 400, 165, 'default', BARE), (WT + 'broad_b.vmdl', 400, 152, 'default', BARE)), 'small': ((WT + 'orchard.vmdl', 240, 124, 'default', BARE),), 'dark': ((FO + 'cedar_tree_small_03.vmdl', 343, 70, 'default', '206 220 218'),), 'burnt': TREE['burnt'], 'slim': ((WT + 'slim.vmdl', 400, 88, 'default', BARE),)}
KINDS = (('spruce', 'dark'), ('orchard', 'small'), ('birch|willow|ash|plane', 'gold'), ('', 'russet'))
BURNT = 330.0                                                                                   # a tree this near to a burnt-out house burned with it


def burnt(C, at):
    """does a tree here stand by a burnt-out house? (the fallen leaves of ground_dress.py ask too)"""
    return any(b.get('state') == 'ruin' and S.dist(*at, p) < BURNT for b, p, _ in (H.house(C, i) for i in range(len(C.d['buildings']))))


def trees(C):
    """every tree of the layout: a trunk that stops men (clip) and tanks (solid), and a stock tree scaled to the design's height; bare and black in the burnt quarter,
    autumn elsewhere. A crown which would reach into a house gives way to a slim poplar. Grey look: stand-in bodies"""
    H_ = [H.house(C, i) for i in range(len(C.d['buildings']))]; n = {}
    for k, t in enumerate(q for q in C.R.items if q['kind'] == 'tree'):
        (x, y), h, R = t['at'], t['h'], t['r']; z = C.surf(x, y); key = 'tree/%d' % k; r = C.rng(key); far = min([1e6] + [S.dist(x, y, p) for _, p, _ in H_])
        snow = LK.SNOW and C.own and bool(__import__('winter_mats').DATA); burnt = min([1e6] + [S.dist(x, y, p) for b, p, _ in H_ if b.get('state') == 'ruin']) < BURNT; what = 'burnt' if burnt else next(v for q, v in KINDS if re.search(q, t['o'].get('id', '')))
        TR = WINTER if snow else TREE; what = 'ash' if snow and re.search('willow|ash|plane', t['o'].get('id', '')) and not burnt else what
        C.solid(S.ngon((x, y), 12, 8), z - 16, z + .45 * h, 'tree', 'detail'); T.mesh(C, S.prism(S.ngon((x, y), 12, 8), z - 16, z + 140, 'clip'), 'clip', key)
        if C.look == 'grey': stand_in(C, key, (x, y), z, h, R, r, burnt, far); continue
        q = min(TR[what], key=lambda q: abs(math.log(h / q[1]))) if r.random() < .7 else r.choice(TR[what])
        if q[2] * h / q[1] > far + 12 and not burnt: what = 'slim' if snow and what != 'gold' and 88 * h / 400 < far + 12 else 'gold'; q = TR[what][0]
        s = min(1.45, h * r.uniform(.94, 1.06) / q[1]); n[what] = n.get(what, 0) + 1; assert q[0] in C.pak or q[0].startswith(WT), q[0]
        C.ent('prop_static', (x, y, z - 3 * s), (0, r.uniform(0, 360), 0), None, key + '/prop', model=q[0], solid='6', bakelighting='0', skin=q[3], rendercolor=q[4]).attr('scales')[2] = (s,) * 3
    if n: C.note('trees: ' + ', '.join('%s %d' % q for q in sorted(n.items())))


def stand_in(C, key, at, z, h, R, r, burnt, far):
    (x, y), n = at, 9; f = Fr(at, r.uniform(0, 360), z); m = 'soot' if burnt else 'log'; K = Kit(C, key + '/crown')
    T.mesh(C, T.loft([[(x + e * math.cos(2 * math.pi * i / 8), y + e * math.sin(2 * math.pi * i / 8), z + q) for i in range(8)] for q, e in ((-16, 15), (14, 11), (h * .62, 6))],
        [m] * 8, (m, m)), 'detail', key + '/trunk')
    for a, b, c, e in ((0, 0, 1.0, 1.0), (.42, .3, .66, .62), (-.38, .1, .7, .66)):
        s, d, q0, R1 = a * R, b * R, h * (.36 + .1 * (a != 0)), min(R * .74 * e, (far + 8) / 1.13 - 8); H_ = (h - q0) * c
        if burnt:                                                                               # a bare limb instead of leaves
            v = [f.P(i * 3, j * 3, h * .3) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] + [f.P(s * .8 + i, d * .8 + j, q0 + H_ * .8) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            K.add('trim', T.hull(v, [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], ['soot'] * 6)); continue
        if R1 < 20: continue
        tri(K, 'trim', [[f.P(s + R1 * w * math.cos(2 * math.pi * i / n) * r.uniform(.82, 1.12), d + R1 * w * math.sin(2 * math.pi * i / n) * r.uniform(.82, 1.12),
            q0 + H_ * y_ * r.uniform(.95, 1.05)) for i in range(n)] for w, y_ in ((.45, .0001), (.95, .22), (1.0, .5), (.7, .8), (.3, .97))], q0 - 4, f.z, 'crown')
    K.write()


SPECIAL = {'church': church, 'church_tower': tower, 'D_roundhouse': roundhouse}
