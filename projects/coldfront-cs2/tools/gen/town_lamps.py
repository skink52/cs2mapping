"""town_lamps.py: a hanging lamp with baked light in every room men can enter: open houses (both floors), church, gate rooms, storm drains.

Why: v13 had none, and in CS2 every room was too dark to see a man in (25 Dec 2026); a higher exposure limit hardly helped. No layout names the lamps: they are placed by reach.
  light(C)     call it after the town stands (furniture, stairs and cross walls are known then)
A place is a sheet tin shade on a cord under the ceiling with two lights below it: 'baked' costs nothing in the game and gives the room its light and shadows; 'live' (stationary,
weak, short, no shadows) is there for what moves: weapons, hands, men. Strength by illuminance (docs/reference/cs2-gotchas.md, rooms lit in lumens): the bakery's oven, 900 lm at
80 u = 0.011 lm/u2, reads as bright in the game. AI-generated (Claude) for skink52."""
import math
import numpy as np
import shapes as S
import town_parts as T
from town import WALL, STOREY, SLAB, DEEP, LID

WARM, COLD = '255 220 180', '226 234 255'      # bulb in the houses (150 blue in v15 made every pale wall yellow), tube light in the drains
REACH, STEP, WANT, MOST, CORNER = 215.0, 24.0, .94, 9, 4          # u on the floor one lamp lights well, grid of the test points, share of them that has to be reached, lamps a room at most, test points (24 u apart) of a corner that gets its own


def rooms(C):
    """[(key, [polygons], floor, ceiling, kind)]"""
    import town_house as H
    out = []
    for i, b in enumerate(C.d['buildings']):
        if not b.get('enter') or b.get('state') == 'ruin': continue
        _, p, z = H.house(C, i); up = b.get('upper') and (b.get('inside') or {}).get('stair'); lid = z + H.lid_of(b); q = [S.grow(p, -WALL)]
        out.append((b['id'], q, z + 1, z + STOREY - SLAB if up else lid, 'house'))
        if up: out.append((b['id'] + '_up', q, z + STOREY, lid, 'house'))
    for r in C.d['rooms']: out.append((r['id'], [S.grow(S.ccw(C.core.poly_of(r)), -WALL)], r['floor'], r['ceil'], 'house'))
    out.append(('drains', [list(p) for p in C.cellar['rooms']], DEEP, LID, 'drain')); return out


def sees(C, a, b, z):
    n = max(2, int(math.dist(a, b) / 12)); return not any(C.hit(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, z - 4, z + 4, 1.0) for k in range(1, n))


def places(C, polys, z0, z1, reach, most, rooms=(13.0,)):
    """greedy: the place that lights most of what is still dark, until WANT of the floor is reached. rooms = free space round a lamp: the wide one first, the next only for what stays dark"""
    b = [S.bounds(p) for p in polys]; xs = np.arange(min(q[0] for q in b) + 6, max(q[2] for q in b), STEP); ys = np.arange(min(q[1] for q in b) + 6, max(q[3] for q in b), STEP)
    pts = [(float(x), float(y)) for x in xs for y in ys if any(S.inside(x, y, p) for p in polys)]; eye = z0 + 98
    pts = [q for q in pts if not C.hit(*q, eye - 4, eye + 4, 2.0)]; dark, out = set(pts), []
    for room in rooms:
        hang = [q for q in pts if not C.hit(*q, z1 - 34, z1 - 2, room) and not C.hit(*q, z0 + 84, z1 - 30, 10.0)]
        seen = {a: {b for b in pts if math.dist(a, b) < reach and sees(C, a, b, eye)} for a in hang}
        mid = {a: sum(math.dist(a, b) for b in s) / max(1, len(s)) for a, s in seen.items()}      # equal ones: the one in the middle of what it lights
        while dark and seen and len(out) < most:
            a = max(seen, key=lambda q: (len(seen[q] & dark), -mid[q])); got = seen[a] & dark
            if len(got) < CORNER: break      # goes on when WANT is reached: a dark corner gets a lamp of its own (the back room is 5 points of 146)
            out.append(a); dark -= got
    return out, 1 - len(dark) / max(1, len(pts))


def fixture(K, x, y, top, drop, kind):
    c = (x, y); z = top - drop; ring = lambda r, h, n=8: [(*q, h) for q in S.ngon(c, r, n)]
    if kind == 'drain': K.add('trim', S.prism(S.rect(c, (30, 7)), top - 4, top + .5, 'gutter'), S.prism(S.rect(c, (26, 4)), top - 6, top - 3.9, 'pane_lit')); return
    if kind == 'church':                                                    # wrought iron wheel on three chains, eight candle bulbs
        on = lambda r, k, n=12: (x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)); rod = lambda a, b, r: T.loft([[(q[0] + r * math.cos(t), q[1] + r * math.sin(t), q[2]) for t in (0, 2.094, 4.189)] for q in (a, b)], ['iron'] * 3, ('iron', 'iron'))
        v = [(*on(r, k), h) for k in range(12) for r, h in ((19.0, z - 4), (21.4, z - 4), (21.4, z - 1), (19.0, z - 1))]; f = [[k * 4 + j, (k * 4 + 4) % 48 + j, (k * 4 + 4) % 48 + (j + 1) % 4, k * 4 + (j + 1) % 4] for k in range(12) for j in range(4)]
        tube = lambda c, r, n, h0, h1, m, top=False, low=False: ([(*q, h) for h in (h0, h1) for q in S.ngon(c, r, n)], [[k, (k + 1) % n, n + (k + 1) % n, n + k] for k in range(n)] + ([list(range(n, 2 * n))] if top else []) + ([list(range(n))[::-1]] if low else []), [m] * (n + top + low))      # no faces nobody sees
        K.add('trim', (v, f, ['iron'] * 48), tube(c, .9, 3, z + 25, top + .5, 'iron'), S.prism(S.ngon(c, 3.2, 5), z + 22, z + 26, 'iron'), *[rod((*on(20.2, k), z - 1.6), (*on(1.6, k), z + 23), .55) for k in (1, 5, 9)])
        for j in range(6): q = on(20.2, j, 6); K.add('trim', tube(q, 2.6, 4, z - 1, z + .4, 'iron', True, True), tube(q, 1.1, 4, z + .4, z + 4.4, 'white'), tube(q, 1.0, 4, z + 4.4, z + 7.0, 'pane_lit', True))
        return
    K.add('trim', S.prism(S.rect(c, (1.2, 1.2)), z + 6, top + .5, 'iron'), S.prism(S.ngon(c, 2.6, 6), z + 3.5, z + 8, 'iron'),
        T.loft([ring(9.5, z), ring(3.0, z + 5)], ['sh_green'] * 8, ('gutter', 'iron')), S.prism(S.ngon(c, 2.6, 6), z - 3, z + .2, 'pane_lit'))


def light(C):
    n, bad, close = 0, [], []; C.room_lamps = []
    for key, polys, z0, z1, kind in rooms(C):
        high = z1 - z0; drain = kind == 'drain'
        # 40: clear of the haunches and ribs of ground_vault.py. 46: a lamp close to a wall burns a white spot on it (v15's first build); the narrower ones light what 46 leaves dark (its second: the pharmacy's back room)
        at, share = places(C, polys, z0, z1, *((200.0, 40, (40.0,)) if drain else (REACH, MOST, (46.0, 30.0, 13.0))))
        K = T.Kit(C, 'town/%s/lamps' % key); drop = 5.0 if drain else min(26.0 if high < 190 else 60.0, high - 100)
        if share < WANT - .06: bad.append('%s %.0f %%' % (key, 100 * share))
        for j, (x, y) in enumerate(at):
            fixture(K, x, y, z1, drop, 'church' if key == 'church' else kind); z = z1 - drop - (6 if not drain else 5); r = z - z0 - 40      # r = to a table under it
            lm = min(3400.0, max(1400.0, .0115 * 4 * math.pi * max(r, 78.0) ** 2)); wall = next((d for d in range(10, 60, 2) if C.hit(x, y, z - 8, z + 2, d)), 60)
            if not drain: lm = max(700.0, min(lm, .045 * 4 * math.pi * wall ** 2)); close.append((round(wall), key, round(lm)))
            kw = dict(brightness_units='1', brightness='2', color=COLD if drain else WARM, colormode='0', enabled='1', shape='0')
            C.ent('light_omni2', (x, y, z), (90, 0, 0), key='lamp/%s/%d' % (key, j), brightness_lumens='%d' % lm, range='640', directlight='1', castshadows='1', bouncescale='1.6', **kw)
            C.ent('light_omni2', (x, y, z), (90, 0, 0), key='lamp/%s/%d live' % (key, j), brightness_lumens='%d' % (lm * .3), range='%d' % (REACH + 25), directlight='3', castshadows='0', bouncescale='0', **kw)
            C.room_lamps.append((key, x, y, z, lm)); n += 1
        K.write()
    C._count('town/room lamps', n); C.note('lamps nearest to a wall (u, room, lm): ' + ', '.join('%d %s %d' % q for q in sorted(close)[:8])); C.note('room lamps: %d in %d rooms%s' % (n, len(rooms(C)), '; not lit well: ' + ', '.join(bad) if bad else ''))
