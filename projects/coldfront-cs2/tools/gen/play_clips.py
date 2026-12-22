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


def tops(C):
    """[(plan, z of the top, z of the clip's end, tag)]: every house roof, every roof over a place, and every other solid with a top over 96 u that nothing stands on"""
    out = []; ids = {}
    for i, b in enumerate(C.d['buildings']):
        ids[b['id']] = b.get('roof') != 'none' and b.get('state') != 'ruin'
        if ids[b['id']]: out += [(q, float(C.R.bz[i]) + b['h'], TOP, b['id']) for q in S.convex_parts(C.core.poly_of(b))]
    for c in C.d['canopies']:
        p = S.ccw(C.core.poly_of(c)); z = lid(C, c, p); out += [(q, z, TOP, c['id']) for q in S.convex_parts(p)]; ids[c['id']] = True
    for p, z0, z1, tag, kind in C.solids:
        if kind == 'clip' or ids.get(tag) or any(w in tag.lower() for w in FREE) or not S.convex(S.ccw(p)): continue
        c = S.centre(p)
        if z1 - max(C.surf(*q) for q in [*p, c]) < OVER or C.hit(*c, z1 + 2, z1 + 40, 1, ('world', 'detail')): continue
        out.append((S.ccw(p), z1, z1 + WALL_UP, tag))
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
        z = float(C.R.bz[i]); a = math.radians(st['yaw']); u = math.cos(a) * st['size'][0] / 2, math.sin(a) * st['size'][0] / 2; at = st['at']
        out.append((b['id'], (at[0] - u[0], at[1] - u[1]), (at[0] + u[0], at[1] + u[1]), st['size'][1], z + 1, z + town.STOREY, 12))
    for w in C.cellar['wells']:
        n = math.ceil((w['top'] - town.DEEP) / town.RISE); d = math.dist(w['low'], w['high']); t = min(1.0, n * w.get('tread', town.TREAD) / d)
        out.append((w['id'], tuple(w['high'][k] + (w['low'][k] - w['high'][k]) * t for k in (0, 1)), tuple(w['high']), w['w'], town.DEEP, w['top'], n))
    return out


def ramps(C):
    C.ramps = flights(C)
    for k, lo, hi, w, z0, z1, n in C.ramps: C.mesh(ramp(lo, hi, w - 1, z0, z1, n), 'clip', 'clip/stair/' + k)


def build(C): edge(C); over(C); ramps(C)
