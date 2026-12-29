"""play_clips.py: what stops a man where the eye sees nothing (called by play.clips): the edge of play, tops nobody may stand on, ramps over the straight stairs.

DESIGN section 6, clip rule: no roof, wall top or wagon top is a place to stand unless it is named. Player clips only: they stop men, not bullets, grenades or the script's own traces
(docs/reference/cs_script-notes.md), so nothing here protects anybody. Ramp form: create/autoclip.py stair_clip, turned with the stair. AI-generated (Claude) for skink52."""
import math
import shapes as S

TOP = 1400.0                                       # edge and roof clips end here: nobody can stand on one
OVER = 96.0                                        # a top this far over the ground around it counts as "nobody stands there" (a crouched jump makes 66)
WALL_UP = 260.0                                    # clip over a wall, a wagon, a stack: higher than a jump from a tank deck (105 + 66) reaches
FREE = ('stair', 'cellar', 'bridge', 'gate_room', 'floor', 'weir', 'tree', 'trunk', 'pole', 'mast ')     # tags whose top is a way, or that are no place to stand


def outward(C, e, d):
    a, b = e['a'], e['b']; L = math.dist(a, b); k = d if S.area(C.d['boundary']) > 0 else -d; return (b[1] - a[1]) / L * k, -(b[0] - a[0]) / L * k


def edge(C):
    """player clip on every stretch of the play line, 24 u thick, and a grenade clip behind it that keeps throws in the map. The vehicle clip 32 u inside is data for the
    script's tank grid (tools/export_layout.py), not a brush: no stock clip stops a moved hull and lets a man through"""
    for i, e in enumerate(C.d['edge']):
        for mat, d, key in (('clip', 12, 'clip/edge/%d'), ('grenadeclip', 40, 'clip/grenade/%d')):
            n = outward(C, e, d); q = S.ccw(S.strip(*[(p[0] + n[0], p[1] + n[1]) for p in (e['a'], e['b'])], 24, d + 12, d + 12)); z = C.low(q)[0] - 64
            if mat == 'clip': C.block(q, z, TOP, 'clip', 'clip', key % i, tag='edge clip')
            else: C.mesh(S.prism(q, z, TOP, mat), 'clip', key % i)


def split(p, box, d, least=2.0):
    """[(part, d inside the box, None outside)] of a convex outline cut along the four sides of an upright box; parts thinner than `least` go to their neighbour"""
    out = []
    for ax, lim, keep in ((0, box[0], 1), (0, box[2], -1), (1, box[1], 1), (1, box[3], -1)):
        a, b = [], []
        for u, v in zip(p, [*p[1:], p[0]]):
            f, g = keep * (u[ax] - lim), keep * (v[ax] - lim); (a if f >= 0 else b).append(tuple(u))
            if f * g < 0: t = f / (f - g); m = (u[0] + (v[0] - u[0]) * t, u[1] + (v[1] - u[1]) * t); a.append(m); b.append(m)
        deep = max([keep * (lim - q[ax]) for q in b], default=0)
        if len(b) >= 3 and deep >= least and len(a) >= 3: out.append((S.ccw(b), None)); p = a
        elif len(a) < 3: return out + [(S.ccw(p), None)]
    return out + [(S.ccw(p), d)]


def tops(C):
    """[(plan, z of the top, z of the clip's end, tag)]: every house roof, every roof over a place, and every other solid with a top over 96 u that nothing stands on"""
    out = []; ids = {}
    for i, b in enumerate(C.d['buildings']):
        ids[b['id']] = b.get('roof') != 'none' and b.get('state') != 'ruin'
        if ids[b['id']]: out += [(q, float(C.R.bz[i]) + b['h'], TOP, b['id']) for q in S.convex_parts(C.core.poly_of(b))]
    ways = {o['id'] for k in ('outer_stairs', 'breaches') for o in C.d.get(k, ())}
    def inside(tag):                                   # furniture, rails and cross walls under a roof, landings of outer stairs, floors of breaches: ways, not wall tops. A stair's little roof is a top
        own, _, part = tag.partition(' '); return bool(part) and ids.get(own) or own in ways and part != 'roof'
    for c in C.d['canopies']:
        p = S.ccw(C.core.poly_of(c)); z = lid(C, c, p); out += [(q, z, TOP, c['id']) for q in S.convex_parts(p)]; ids[c['id']] = True
    for p, z0, z1, tag, kind in C.solids:
        if kind == 'clip' or ids.get(tag) or inside(tag) or any(w in tag.lower() for w in FREE) or not S.convex(S.ccw(p)): continue
        c = S.centre(p)
        if z1 - max(C.surf(*q) for q in [*p, c]) < OVER or C.hit(*c, z1 + 2, z1 + 40, 1, ('world', 'detail')): continue
        # a wall under a covered way: its clip ends below the floor there, and only there; beside it the wall is guarded to the full height
        parts = [(S.ccw(p), None)]
        for q in C.d['canopies']:
            if not q['id'].startswith('gate_room') or not S.touch(S.ccw(p), S.ccw(C.core.poly_of(q))): continue
            d, box = float(q['z']) if 'z' in q else C.surf(*c) + q['clear'], S.bounds(C.core.poly_of(q)); parts = [r for g, old in parts for r in ([(g, old)] if old is not None else split(g, box, d))]
        out += [(g, z1, z1 + WALL_UP if d is None else max(z1 + 1, min(z1 + WALL_UP, d - 1)), tag) for g, d in parts]
    return out


def lid(C, c, p):
    """top of a roof over a place: what the town pass wrote for it, or the layout's numbers over the ground at its middle"""
    z = [s[2] for s in C.solids if s[3] == c['id'] and S.dist(*S.centre(s[0]), p) < 8]
    return max(z) if z else C.ground(*S.centre(p)) + c['clear'] + c.get('t', 12)


def over(C):
    C.clipped = tops(C); tile = {}
    for q, a, b, tag in C.clipped: c = S.centre(q); tile.setdefault((int(c[0] // 1024), int(c[1] // 1024)), []).append(S.prism(q, a, b, 'clip'))
    for k, v in sorted(tile.items()):
        for n in range(0, len(v), 40): C.mesh(C.P.merge(*v[n:n + 40]), 'clip', 'clip/top/%d,%d' % k)


def ramp(low, high, w, z0, z1, n):
    """solid under the line through the edges of n steps, level over the last one"""
    L = math.dist(low, high); r = L / n; prof = [(-r, z0), (L - r, z1), (L, z1), (L, z0)]; s = C_profile(prof, w)
    return S.P.translate(S.P.rotate_z(s, math.degrees(math.atan2(high[1] - low[1], high[0] - low[0]))), (low[0], low[1], 0))


def C_profile(prof, w): return S.P._profile_solid(prof if S.P._area2(prof) > 0 else prof[::-1], 0, (-w / 2, w / 2), 'clip')


def flights(C):
    """[(id, low end, high end, width, z low, z high, steps)] of every straight stair, as town.open_house and town.cellar write them"""
    import town
    out = []
    for i, b in enumerate(C.d['buildings']):
        st = (b.get('inside') or {}).get('stair')
        if not (b.get('enter') and b.get('upper') and st and st['form'] == 'straight'): continue
        z = float(C.R.bz[i]); out += [(b['id'], *l) for l in S.stair_plan(st, z + 1, z + town.STOREY)['legs']]
    for w in C.cellar['wells']:
        n = math.ceil((w['top'] - town.DEEP) / town.RISE); d = math.dist(w['low'], w['high']); t = min(1.0, n * w.get('tread', town.TREAD) / d)
        out.append((w['id'], tuple(w['high'][k] + (w['low'][k] - w['high'][k]) * t for k in (0, 1)), tuple(w['high']), w['w'], town.DEEP, w['top'], n))
    import town_way
    return out + town_way.flights(C)


def turned(C):
    """the two straight parts of every stair that turns on wedge steps; the wedge steps themselves are walked as they are (9 u each)"""
    import town
    out = []
    for i, b in enumerate(C.d['buildings']):
        st = (b.get('inside') or {}).get('stair')
        if not (b.get('enter') and b.get('upper') and st and st['form'] == 'winder'): continue
        z = float(C.R.bz[i]); out += [('%s/%d' % (b['id'], n), *l) for n, l in enumerate(S.stair_plan(st, z + 1, z + town.STOREY)['legs'])]
    return out


def ramps(C):
    C.ramps = flights(C)
    for k, lo, hi, w, z0, z1, n in turned(C): C.mesh(ramp(lo, hi, w - 1, z0, z1, n), 'clip', 'clip/stair/' + k)
    for k, lo, hi, w, z0, z1, n in C.ramps: C.mesh(ramp(lo, hi, w - 1, z0, z1, n), 'clip', 'clip/stair/' + k)


# pockets the compiled bot routes of v21 name as "dropped into with no way back" (ready/traps.py): behind and under outside stairs, between a wall and a house, in the turntable's pit. Rectangle a man's middle
# can be in, floor, height of what he falls from: filled up to there he lands level with it and walks on
POCKETS = {'mill_stair': (-2288, 1387, -2209, 1450, 0, 124), 'estate_wall': (-2670, -836, -2579, -755, 0, 128), 'estate_stair': (-2834, -1263, -2819, -1115, 0, 124), 'turntable': (1862, -1522, 1902, -1497, -44, 108),
           'gun_e': (1507, -2522, 1519, -2448, 72, 150), 'gun_w': (-1519, 2447, -1508, 2521, 72, 150), 'hall_wall': (2513, 721, 2581, 741, 0, 124)}


def pockets(C):
    for k, (x0, y0, x1, y1, z0, z1) in POCKETS.items(): C.block([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, 'clip', 'clip', 'clip/pocket/' + k, tag='pocket clip')


def build(C): edge(C); over(C); ramps(C); pockets(C)
