"""town_way.py: the high ways of mg_coldfront: two covered footbridges (corner house outside the ring road -> over the road -> gate room above the town gate) and the outer stairs of the
houses whose upper floor had only one way up.

  doors(C)   the doors they need in the house (upper floor) and in the gate room: town_house.given and town_marks.gate_room read C.way_doors
  build(C)   the bridges and stairs, called by town.build after the gate rooms
Layout: sky_ways [{id, house, room, from [x, y], to [x, y], w (outside), floor}], and a canopy "gate_room_way_*" of the same plan, which tells the checks and the tanks what is over the road.
A mason's and carpenter's work: two trussed beams on stone corbels, posts, boards up to the breast, open over it, slate roof. A clip stands in the openings: men look and shoot out, nobody climbs out.
Two half screens break the view along it: it is a way, not a sniper's nest.
Outer stairs: outer_stairs [{id, house, door [x, y] on the wall, dir +1 / -1 along the wall (counter-clockwise outline), w}]: timber string boards, planked underneath like a wood store, landing on
posts with a small roof, rails on every open side. 12 steps of 12 u up, 16 u deep, 60 u clear.
AI-generated (Claude) for skink52."""
import math
import shapes as S
import town_house as H, town_parts as T
from town_parts import Side, Kit, Roof

BREAST, HEAD, WALL = 48.0, 104.0, 8.0


def plan(w):
    a, b = w['from'][:2], w['to'][:2]; return S.ccw(S.strip(a, b, float(w['w'])))


def doors(C):
    out = []
    for w in C.d.get('sky_ways', []):
        out.append(dict(house=w['house'], x=w['from'][0], y=w['from'][1], w=float(w['w']) - 2 * WALL - 16, floor=float(w['floor'])))
        out.append(dict(room=w['room'], x=w['to'][0], y=w['to'][1], w=float(w['w']) - 2 * WALL - 16, floor=float(w['floor'])))
    for o in C.d.get('outer_stairs', []): out.append(dict(house=o['house'], x=o['door'][0], y=o['door'][1], w=56.0, floor=None, sill=2.0))      # a threshold: an opening that starts exactly on the floor line has no clean edge in the house models
    for o in C.d.get('breaches', []): out += [dict(house=h, x=q[0], y=q[1], w=float(o['w']), floor=None, sill=2.0) for h, q in zip(o['houses'], o['at'])]
    return out


def breach(C, o):
    """two houses wall to wall, a hole knocked through on the upper floor: planks over the joint, brick cheeks and a beam, so that no gap shows between the two walls"""
    a, b = [tuple(map(float, q)) for q in o['at']]; i = next(k for k, h in enumerate(C.d['buildings']) if h['id'] == o['houses'][0]); f = float(C.R.bz[i]) + H.STOREY; w = float(o['w']) / 2; n = math.dist(a, b)
    e = Side(a, b, 0.0) if n > 1 else None
    if not e: C.bad.append(o['id'] + ': the two walls touch'); return
    K = Kit(C, 'town/' + o['id'], e.u); q = lambda d0, d1, s0=-WALL + 1.0, s1=n + WALL - 1.0: S.ccw([e.at(s0, d0), e.at(s1, d0), e.at(s1, d1), e.at(s0, d1)])
    for d0, d1, z0, z1, m in ((-w - 1, w + 1, f - 8, f + 2.0, 'planks'), (-w - 9, -w - 1, f - 8, f + 112, 'brick'), (w + 1, w + 9, f - 8, f + 112, 'brick'), (-w - 9, w + 9, f + 103, f + 112, 'timber')):
        r = q(d0, d1) if m == 'planks' else q(d0, d1, .5, n - .5); K.add('detail', S.prism(r, z0, z1, m)); C.solid(r, z0, z1, o['id'], 'detail')
    K.write({'detail': 'lining'})


def build(C):
    for o in C.d.get('breaches', []): breach(C, o)
    for w in C.d.get('sky_ways', []): one(C, w)
    for o in C.d.get('outer_stairs', []): outer(C, o)


def frame(C, o):
    """(side of the house wall, s of the door, ground there, floor behind it, width, direction)"""
    i = next(k for k, b in enumerate(C.d['buildings']) if b['id'] == o['house']); p = S.ccw([tuple(map(float, q[:2])) for q in C.core.poly_of(C.d['buildings'][i])]); k, s = H.on_edge(p, o['door'])
    return Side(p[k - 1], p[k], 0.0), s, float(C.R.bz[i]) + H.STOREY, float(o.get('w', 64)), 1 if o['dir'] > 0 else -1


def no_nav(C):
    """[(name, plan box, z)] where bots get no nav"""
    out = [(w['id'], S.bounds(plan(w)), w['floor'] - 8.0) for w in C.d.get('sky_ways', [])]
    for o in C.d.get('outer_stairs', []): e, s, f, w, d = frame(C, o); q = S.bounds([e.at(s + d * a, b) for a in (-LAND / 2, LAND / 2 + RUN) for b in (0, w + 2)]); out.append((o['id'], q, min(C.surf(q[0], q[1]), C.surf(q[2], q[3])) - 8.0))
    return out


LAND, RUN, STEPS = 68.0, 192.0, 12


def ends(C, e, s, f, w, d):
    at = lambda a, b: e.at(s + d * a, b); mid = LAND / 2; lo, hi = at(mid + RUN, w / 2), at(mid, w / 2); return lo, hi, min(C.surf(*lo), C.surf(*at(mid + RUN, 6)), C.surf(*at(mid + RUN, w - 6)))


def flights(C):
    """for the ramp clips: (id, low end, high end, width, z low, z high, steps)"""
    out = []
    for o in C.d.get('outer_stairs', []): e, s, f, w, d = frame(C, o); lo, hi, g = ends(C, e, s, f, w, d); out.append((o['id'], lo, hi, w, g, f, STEPS))
    return out


def behind(C, house):
    """[(x, y of the door, along the wall in the outline's direction from, to, floor)]: what a stair outside covers of the wall; no window there, or a post, a string board or the landing would stand in front of it"""
    out = []
    for o in C.d.get('outer_stairs', []):
        if o['house'] == house: e, s, f, w, d = frame(C, o); mid = LAND / 2 + 6; q = sorted((-d * mid, d * (mid + RUN))); out += [(o['door'], q[0], q[1], 0), (o['door'], -mid - 4, mid + 4, 1)]
    return out


FRONT = 26.0                                                            # the board front ends this far before the foot
CLOSED = ('up_E_hall',)                                                  # coke gets wet otherwise: the only stair with a tight board front. The others have open slats 7 u apart: what lies below is there to be seen
NEW, GONE = dict(up_N1=3, up_S1=9, up_B1=5, up_E_hall=11, up_A_house=8, up_B_mill=2), dict(up_N1=12, up_S1=2, up_B1=11, up_E_hall=8, up_A_house=2, up_B_mill=10)      # the board that was replaced last, the one that is missing: another one at every house


def string_low(f, g, a):
    """under edge of the string boards, a = distance from the middle of the door along the flight"""
    a0, a1 = LAND / 2, LAND / 2 + RUN - 16; return f - 13 + (g - 6 - f + 13) * (a - a0) / (a1 - a0)


def posts(C, o):
    """[(a, stands on the ground, goes up to the roof)] for the two posts of the landing. Where one would stand before a window or a door (24 clear at each side) a strut from the wall carries instead"""
    e, s, f, w, d = frame(C, o); i = next(k for k, b in enumerate(C.d['buildings']) if b['id'] == o['house']); b = C.d['buildings'][i]; p = S.ccw([tuple(map(float, q[:2])) for q in C.core.poly_of(b)]); k, _ = H.on_edge(p, o['door']); L = []
    if getattr(C, 'gate_doors', None) is not None: L = [(q[0], q[1], q[2], q[3]) for q in H.given(C, i, b, p).get(k, []) if abs(q[0] - s) > 4]
    out = []
    for a in (-LAND / 2 + 4, LAND / 2 - 4):
        x = s + d * a; near = lambda z0, z1: any(abs(x - q[0]) < q[1] / 2 + 28 and q[2] < z1 and q[3] > z0 for q in L); out.append((a, not near(-200, 118), not near(H.STOREY + 38, H.STOREY + 96)))
    return out


def outer(C, o):
    """built as a carpenter does it: first step of stone, two string boards let in behind it, a landing between a beam in the wall and one on posts, a ledged board front below. What hangs on it (hatch, pads, braces) and
    what lies under it is town_front.py's"""
    e, s, f, w, d = frame(C, o); key = 'town/' + o['id']; at = lambda a, b, z=None: e.at(s + d * a, b) if z is None else e.P(s + d * a, b, z); K = Kit(C, key, e.u); mid = LAND / 2; east = S.centre([e.a, e.b])[0] > 0; oid = o['id']
    lo, hi, g = ends(C, e, s, f, w, d); wood, skin, roof = 'timber', 'planks_d' if east else 'planks', 'r_tin' if east else 'r_brown'; other = 'planks' if east else 'planks_d'; up = (0.0, 0.0, 1.0)
    rise, tread = (f - g) / STEPS, RUN / STEPS; bx = lambda a0, a1, b0, b1, z0, z1, m, top=None: e.box(min(s + d * a0, s + d * a1), max(s + d * a0, s + d * a1), b0, b1, z0, z1, m, '', top=top)
    slab = lambda P, b0, b1, m, grain=None: (lambda h: (*h[:3], grain) if grain else h)(T.hull([e.P(s + d * a, b, z) for b in (b0, b1) for a, z in P], [list(range(len(P))), list(range(len(P), 2 * len(P)))] + [[i, (i + 1) % len(P), len(P) + (i + 1) % len(P), len(P) + i] for i in range(len(P))], [m] * (len(P) + 2)))
    # flight: a stone first, then treads with a nosing, risers set back, two string boards, planks below
    K.add('detail', slab([(mid + RUN - tread - 2, g - 6), (mid + RUN + 1.6, g - 6), (mid + RUN + 1.6, g + rise - 1.2), (mid + RUN + .4, g + rise), (mid + RUN - tread - 2, g + rise)], 0, w, 'ashlar'))
    for k in range(1, STEPS):
        a1 = mid + RUN - k * tread; z = g + rise * (k + 1); K.add('detail', bx(a1 - tread, a1 + 1.6, 3, w - 3, z - 2.6, z, 'planks'), bx(a1 - 2, a1 - .8, 4, w - 4, z - rise, z - 2.6, wood))
    foot = mid + RUN - tread - 1.8; zt = lambda a: g + (mid + RUN - a) / RUN * (f - g); low = lambda a: string_low(f, g, a)
    for b0, b1 in ((0.4, 3.4), (w - 3.4, w - .4)): K.add('detail', slab([(foot, g - 6), (foot, zt(foot) + 10), (mid, f + 2), (mid, f - 13)], b0, b1, wood))
    # board front: ledges behind, boards 7 to 9 wide cut to the slope 3 below the string; the wall side too where the flight stands past the end of the wall
    r = C.rng(key + '/front'); sides = [(mid + 1, w - 5.2, w - 4.0, w - 6.8, w - 5.2)]; over = (e.L - s if d > 0 else s) + 1.0
    if over < mid + RUN - 60: sides.append((max(mid + 1, over), 4.0, 5.2, 5.2, 6.8))
    for a0, b0, b1, c0, c1 in sides:
        a = a0; j = 0; end = mid + RUN - FRONT; tight = oid in CLOSED or b0 < 10
        while a < end - 4:
            u = float(r.uniform(12.5, 15.5)) if tight else float(r.uniform(3.8, 5.0)); a2 = min(a + u, end); za, zb = low(a) - 3, low(a2) - 3; m = other if j == NEW.get(oid) else skin; off = .35 * (j % 3)
            if j != GONE.get(oid) and zb > g + 4: K.add('detail', slab([(a + .2, g - 6), (a2 - .2, g - 6), (a2 - .2, zb), (a + .2, za)], b0 - off if b0 > 10 else b0, b1, m, up))
            a, j = a2 + (0 if tight else float(r.uniform(6.4, 7.6))), j + 1
        for z, y in ((g + 12, 5.0), (g + 58, 5.0)):
            a1 = min(end, next((a_ for a_ in range(int(a0), int(end), 4) if low(a_) - 5 < z + y), end))
            if a1 - a0 > 30: K.add('detail', bx(a0, a1, c0, c1, z, z + y, wood))
        a1 = end - 14; K.add('detail', slab([(a0, low(a0) - 9), (a1, low(a1) - 9), (a1, low(a1) - 4), (a0, low(a0) - 4)], c0, c1, wood))
    lh, rh = [S.ccw([at(a, b) for a, b in q]) for q in (((mid, 0), (mid + RUN, 0), (mid + RUN, w), (mid, w)), ((-mid, 0), (mid, 0), (mid, w), (-mid, w)))]
    for k in range(STEPS): a1 = mid + RUN - k * tread; C.solid(S.ccw([at(x, y) for x, y in ((a1 - tread, 0), (a1, 0), (a1, w), (a1 - tread, w))]), g - 6, g + rise * (k + 1), oid + ' stair', 'detail')
    # landing between two beams, joists across, on posts or on struts out of the wall
    K.add('detail', *[bx(-mid + j * LAND / 6 + .3, -mid + (j + 1) * LAND / 6 - .3, 0, w, f - 3, f, 'planks') for j in range(6)], bx(-mid, mid, w - 7, w - 1, f - 12, f - 3, wood), bx(-mid, mid, 0, 5, f - 12, f - 3, wood), *[bx(a - 2.5, a + 2.5, 5, w - 7, f - 9.5, f - 3, wood) for a in (-mid + 14, 0, mid - 14)]); C.solid(rh, f - 12, f, oid + ' landing', 'detail'); C.floor(rh, f, oid)
    def strut(a, z, y0, y1, l): c = 2.1; K.add('detail', T.hull([e.P(s + d * (a + q), b, h) for q in (-3, 3) for b, h in ((y0, z - l - c * 1.4), (y1, z - c * 1.4), (y1, z + c * 1.4), (y0, z - l + c * 1.4))], [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], [wood] * 6), bx(a - 4, a + 4, .3, 3.4, z - l - 9, z - l + 14, wood))
    for a, ground, high in posts(C, o):
        z0, z1 = (g + (7 if C.own else -6)) if ground else f - 14, f + (100 if high else 46); K.add('detail', bx(a - 4, a + 4, w - 8, w, z0, z1, wood))
        if ground:
            if not C.own: K.add('detail', bx(a - 6, a + 6, w - 12, w, g - 6, g + 7, 'ashlar'))
            C.solid(S.ccw([at(x, y) for x, y in ((a - 4, w - 8), (a + 4, w - 8), (a + 4, w), (a - 4, w))]), g, f, oid + ' post', 'detail')
        else: strut(a, f - 13, 1.0, w - 6, 46.0)
        if not high: strut(a, f + 95, 1.0, w - 6, 14.0); K.add('detail', bx(a - 4.6, a + 4.6, w - 8.6, w + .6, z1, z1 + 2, wood))
    # rails: landing front and end, free side of the flight; balusters every 16 u
    for y0, y1, t in ((38, 42, 4.5), (5, 8, 2.5)):
        K.add('detail', bx(-mid, mid, w - t, w, f + y0, f + y1, wood), bx(-mid, -mid + t, 0, w, f + y0, f + y1, wood))
        v = [e.P(s + d * a, b, z + y) for a, z in ((mid, f), (mid + RUN, g + rise)) for b, y in ((w - t, y0), (w, y0), (w, y1), (w - t, y1))]; K.add('detail', T.hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], [wood] * 6))
    for j in range(1, 7): a = -mid + j * LAND / 7; K.add('detail', bx(a - 1, a + 1, w - 3, w - 1, f + 8, f + 38, wood)); b = j * w / 7; K.add('detail', bx(-mid + 1, -mid + 3, b - 1, b + 1, f + 8, f + 38, wood))
    for j in range(11): a = mid + 8 + j * 17.0; z = f + (g + rise - f) * (a - mid) / RUN; K.add('detail', bx(a - 1, a + 1, w - 3, w - 1, z + 6, z + 39, wood))
    a = mid + RUN - 2; K.add('detail', bx(a - 3.5, a + 3.5, w - 7, w, g + rise - .5, g + 58, wood), bx(a - 4.5, a + 4.5, w - 8, w + 1, g + 58, g + 61, wood))
    for q, z0, z1 in ((((-mid, w - 3), (mid, w - 3), (mid, w), (-mid, w)), f, f + 46), (((-mid, 0), (-mid + 3, 0), (-mid + 3, w), (-mid, w)), f, f + 46)):
        q = S.ccw([at(*c) for c in q]); T.mesh(C, S.prism(q, z0, z1, 'clip'), 'clip', key + '/rail%d' % (len(C.solids))); C.solid(q, z0, z0 + 42, oid + ' rail', 'detail')
    v = [e.P(s + d * a, b, z) for b in (w - 3, w) for a, z in ((mid, f), (mid + RUN, g), (mid + RUN, g + rise + 46), (mid, f + 46))]
    T.mesh(C, T.hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], ['clip'] * 6), 'clip', key + '/flight_clip')
    # little roof over the landing: leans on the wall, rafters below the boards
    z0, z1 = f + 100, f + 122; v = [e.P(s + d * a, b, z) for a in (-mid - 7, mid + 7) for b, z in ((0, z1), (0, z1 + 4), (w + 10, z0 + 1), (w + 10, z0 - 3))]
    K.add('detail', T.hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], ['fascia', 'fascia', 'fascia', roof, 'fascia', 'boards']), bx(-mid, mid, w - 8, w, f + 92, f + 98, wood))
    for a in (-mid + 2, -mid / 3, mid / 3, mid - 2): K.add('detail', T.hull([e.P(s + d * (a + q), b, z) for q in (-1.6, 1.6) for b, z in ((0, z1 - 5), (0, z1 + .4), (w + 8, z0 - 1.8), (w + 8, z0 - 6.8))], [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], [wood] * 6))
    C.solid(S.ccw([at(a, b) for a, b in ((-mid - 7, 0), (mid + 7, 0), (mid + 7, w + 10), (-mid - 7, w + 10))]), z0 - 3, z1 + 4, oid + ' roof', 'detail')
    K.write({'detail': 'stair'}); C._count('town/outer stairs')

def one(C, w):
    p = plan(w); f = float(w['floor']); key = 'town/' + w['id']; tag = 'gate_room_' + w['id']; a, b = w['from'], w['to']; L = math.dist(a[:2], b[:2]); half = float(w['w']) / 2
    west = b[0] < 0; roof, cheek, stone = ('r_slate', 'siding', 'rubble') if west else ('r_slate', 'siding', 'ashlar')
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); K = Kit(C, key, u)
    K.add('world', S.prism(p, f - 3, f, 'planks', 'floor_w', 'boards')); C.solid(p, f - 16, f, tag + ' floor'); C.floor(p, f, w['id'])
    n = max(4, round(L / 54)); step = L / n
    for sd in (Side(p[k - 1], p[k], f) for k in range(4)):
        if abs(sd.L - L) > 2: continue                                 # the two long sides; the ends are doors
        K.add('detail', sd.box(0, sd.L, -14, -1, -16, -3, 'timber', ''), sd.box(0, sd.L, -WALL, 0, HEAD, HEAD + 8, 'timber', ''))      # bearer and plate
        K.add('detail', sd.box(0, sd.L, -5.5, -3, -3, BREAST - 3, cheek, ''), sd.box(0, sd.L, -WALL - 1, 1, BREAST - 3, BREAST, 'timber', ''), sd.box(0, sd.L, -2.6, -1, 0, 5, 'timber', ''))
        for k in range(n + 1):
            s = min(max(k * step, 3.5), sd.L - 3.5); K.add('detail', sd.box(s - 3.5, s + 3.5, -7.5, -.5, -14, HEAD, 'timber', ''))
            for q in (-1, 1):
                if 0 < s + q * 20 < sd.L: K.add('detail', sd.bar(s + q * 3, HEAD - 20, s + q * 20, HEAD, 4.5, -2, 'timber', -6, ''))
        for k in range(n):
            s0, s1 = k * step + 3.5, (k + 1) * step - 3.5; K.add('trim', sd.bar(s0, 2, s1, BREAST - 4, 5, -.8, 'timber', -3) if k % 2 else sd.bar(s0, BREAST - 4, s1, 2, 5, -.8, 'timber', -3))
            if (k + (sd.n[1] > 0)) % 4 == 2:                           # every fourth bay is boarded up: the way is dark in places, and nobody is seen from end to end
                m = 5; wd = (s1 - s0 + 7) / m
                for j in range(m):
                    g = 1.2 if j != 2 else 2.6; K.add('detail', sd.box(s0 - 3.5 + j * wd + g / 2, s0 - 3.5 + (j + 1) * wd - g / 2, -5.2, -4, BREAST, HEAD - (5 if j == 3 else 0), cheek, ''))
                C.solid(sd.solid(s0, s1, -6, -3), f + BREAST, f + HEAD, tag + ' boards')
        C.solid(sd.solid(0, sd.L, -WALL, 0), f - 16, f + BREAST, tag + ' breast'); C.solid(sd.solid(0, sd.L, -WALL, 0), f + HEAD, f + HEAD + 8, tag + ' plate')
        T.mesh(C, S.prism(sd.solid(0, sd.L, -WALL, 0), f - 2, f + HEAD + 6, 'clip'), 'clip', key + '/clip%d' % (sd.n[1] > 0))
        for s in (7.0, sd.L - 7.0):                                    # corbels in the two walls: outside the road, and over a man's head
            if C.own: break                                            # dressed stones, struts and straps: town_front.bridges
            v = [(s - 7, -16), (s + 7, -16), (s + (7 if s < 9 else -7) * -1, -52)]; K.add('detail', sd.plate(v, -15, 0, stone, ''))
    for k, q in ((round(n * .36), 1), (round(n * .64), -1)):           # two half screens from opposite sides: nobody looks or shoots along the whole way, two men still pass
        c = (a[0] + u[0] * k * step, a[1] + u[1] * k * step); v = (-u[1] * q, u[0] * q); r1 = half - WALL; r0 = r1 - 42; e = Side((c[0] + v[0] * r1, c[1] + v[1] * r1), (c[0] + v[0] * r0, c[1] + v[1] * r0), f)
        K.add('detail', e.box(0, e.L - 4, -1.2, 1.2, 0, HEAD, cheek, ''), e.box(e.L - 5, e.L, -2.5, 2.5, 0, HEAD, 'timber', ''), e.box(0, e.L - 5, -2.2, 2.2, 30, 35, 'timber', ''), e.box(0, e.L - 5, -2.2, 2.2, 78, 83, 'timber', ''))
        C.solid(e.solid(0, e.L, -2, 2), f, f + HEAD, tag + ' screen')
    R = Roof(p, f + HEAD + 8, half * .8, over=9, verge=0); K.add('world', R.body(roof, cheek)); K.add('trim', R.trims(roof, 'fascia', 'gutter', (False, False))); C.solid(p, f + HEAD + 8, f + HEAD + 8 + half * .8, tag)
    for k in range(1, n): c = (a[0] + u[0] * k * step, a[1] + u[1] * k * step); K.add('detail', S.prism(S.strip((c[0] - u[1] * (half - 1), c[1] + u[0] * (half - 1)), (c[0] + u[1] * (half - 1), c[1] - u[0] * (half - 1)), 7), f + HEAD, f + HEAD + 8, 'timber'))
    K.write({'world': 'room', 'detail': 'frame'}); C._count('town/covered ways')
