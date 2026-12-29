"""town_cover.py: the 220 cover pieces, rail cars and booths of mg_coldfront.

  cover(C)      every piece of the layout's `cover`: KIND says by a word in its note which function builds it; each function fills exactly the slot (L x W x h)
  railcars(C)   stock coaches and wagons, own salt tubs and works engine
A piece is one mesh ('cover/<id>/<layer>') or a stock model of the slot's size, plus one smooth clip box for men ('cover/<id>/0'); bullets hit the real shape.
Fr = a frame: s along the piece, d across it, z up from the ground. A kit replaces the functions one by one. AI-generated (Claude) for skink52."""
import math, re
import shapes as S
import town_parts as T
import town_yard as Y
import props_out as P_OUT
import ground_look as LK
from town_parts import Side, Kit, Roof

VEH, TRN, HATCH = 'models/vehicles/', 'models/props/de_train/', 'models/props/de_dust/hr_dust/dust_vehicles/dust_hatchback_'
# render colours: the stock bodies are white and take the tint. Private cars and buses go round the four; the army's lorries by side: West left of the middle line
CIVIL, ARMY, BURNT = ('214 200 160', '108 128 150', '184 144 80', '88 108 88'), ('112 118 78', '118 128 110'), '66 50 42'
# vehicle: [(stock model, place in the vehicle's own axes, yaw)], yaw that lays it along the slot, its own middle, height of the origin over the ground. The body, the glass and the
# flat bed share one origin; axles read off the wheel arches of the decoded meshes (side views), so wheels are placed by measurement, not by any Valve prefab
def _axles(path, xs, y, z, turn, along_y): return [(path, (q * y, x, z) if along_y else (x, q * y, z), (180 if q > 0 else 0) + turn) for x in xs for q in (-1, 1)]
RC, FRT, BOGIE = TRN + 'hr_train_s2/train_railcars/train_railcar_', TRN + 'hr_t/train_car_', TRN + 'hr_train_s2/train_railcars/train_railcar_wheelset_01.vmdl'      # wagons stand on the rail heads, 8 over the ballast
MODEL = {
    'bus': ([(VEH + 'bus_01/bus_01_exterior.vmdl', (0, 0, 0), 0), (VEH + 'bus_01/bus_01_glass_opaque.vmdl', (0, 0, 0), 0)] + _axles(VEH + 'bus_01/bus_01_tire_01_lp.vmdl',
        (-70, 106), 42, 21, 0, True), 90, (0, 0), 0),
    'van': ([('models/props_vehicles/van.vmdl', (0, 0, 0), 0)], 90, (0, 0), 0, .87),          # a panel van of the seventies, 232 u long: the slot has 211. No glass: van_glass names car_glass.vmat, which is not in the install
    'lorry': ([(VEH + 'truck_large_01/truck_large_01.vmdl', (0, 0, 0), 0),
        (VEH + 'truck_large_01/truck_large_trailer_01.vmdl', (0, 0, 0), 0)] + _axles(VEH + 'truck_large_01/truck_large_01_wheel_01.vmdl', (-87,), 34, 22, 0, False)
        + _axles(VEH + 'truck_large_01/truck_large_01_wheel_02.vmdl', (65,), 34, 22, 0, False), 0, (0, 0), 0),
    # small cars of the early eighties, wheels in the model or in one part of their own; the second one is 182 u long and the layout's slot 168
    'car1': ([('models/props_vehicles/cara_82hatchback.vmdl', (0, 0, 0), 0), ('models/props_vehicles/cara_82hatchback_glass.vmdl', (0, 0, 0), 0)], 0, (1, 0), 0),
    'car2': ([(HATCH + q + '.vmdl', (0, 0, 0), 0) for q in ('body', 'glass', 'interior', 'wheels')], 0, (5, 0), 0, .93),
    # the coach's body is an open shell: its doors and bogies are stock parts, ends, floor, glass and the lit inside come from rail_extra.py
    'coach': ([(RC + 'passenger_wagon_01_color_01.vmdl', (0, 0, 0), 0)] + [(RC + 'door_01_a.vmdl', (x, 65.5 * q, 43), 90 + 90 * q) for x in (-290.5, 290.5) for q in (-1, 1)] + [(BOGIE, (x, 0, 0), 0) for x in (-256, 256)], 0, (0, 0), 8),
    'hopper': ([(RC + 'hopper_car_01.vmdl', (0, 0, 0), 0)] + [(BOGIE, (x, 0, 0), 0) for x in (-149, 149)], 0, (0, 0), 8),
    'freight_a': ([(FRT + 'a/train_car_a%s.vmdl' % q, (0, 0, 0), 0) for q in ('', '_details', '_details_b')] + [(BOGIE, (0, y, -12), 90) for y in (-215, 215)], 90, (0, 0), 20),
    'freight_b': ([(FRT + 'd/train_car_d%s.vmdl' % q, (0, 0, 0), 0) for q in ('', '_details')] + [(BOGIE, (0, y, -12), 90) for y in (-215, 215)], 90, (0, 0), 20),
}


class Fr(Side):
    """frame of a thing: s along it (0 = middle), d across it, z over its ground"""

    def __init__(self, at, yaw, z): a = math.radians(yaw); super().__init__(at, (at[0] + math.cos(a), at[1] + math.sin(a)), z); self.yaw = yaw

    def bx(self, s, d, z, l, w, h, mat, skip='', grain=None, top=None): return self.box(s - l / 2, s + l / 2, d - w / 2, d + w / 2, z, z + h, mat, skip, grain, top)

    def roll(self, s0, s1, d, z, r, mat, cap=None, n=8, r1=None):
        """round bar along s"""
        q = [(math.cos(2 * math.pi * (i + .5) / n), math.sin(2 * math.pi * (i + .5) / n)) for i in range(n)]; r1 = r1 or r
        return (*T.loft([[self.P(s, d + e * a, z + e * b) for a, b in q] for s, e in ((s0, r), (s1, r1))], [mat] * n, (cap or mat, cap or mat)), (self.u[0], self.u[1], 0.0))

    def disc(self, s, z, d0, d1, r, mat, cap=None, n=12):
        """round plate across s: wheels, drums on their side"""
        q = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i in range(n)]
        return T.loft([[self.P(s + r * a, d, z + r * b) for a, b in q] for d in (d0, d1)], [mat] * n, (cap or mat, cap or mat))

    def can(self, s, d, z, r, h, mat, cap=None, n=10, r1=None):
        c = self.at(s, d); r1 = r1 or r; return T.loft([[(*q, self.z + y) for q in S.ngon(c, e, n)] for y, e in ((z, r), (z + h, r1))], [mat] * n, (mat, cap or mat))

    def bag(self, s, d, z, l, w, h, mat, r):
        """filled sack lying along s"""
        q = [(-.5, .2), (-.42, 0), (.42, 0), (.5, .2), (.5, .75), (.36, 1), (-.36, 1), (-.5, .75)]; k = ((-.5, .6), (-.3, 1), (.3, 1), (.5, .6)); j = r.uniform(-1.5, 1.5)
        return T.loft([[self.P(s + l * a, d + j + w * e * x, z + h * (.5 + (y - .5) * (e * .4 + .6))) for x, y in q] for a, e in k], [mat] * 8, (mat, mat))


# ---------------------------------------------------------------- families: f(K, fr, L, W, h, r, note, C)
def column(K, f, L, W, h, r, note, C):
    c = f.at(0, 0); a = L / 2
    K.add('world', f.bx(0, 0, -8, L, W, 20, 'ashlar'), T.loft([[(*q, f.z + z) for q in S.ngon(c, x, 8, math.pi / 8)] for z, x in ((12, a * .86), (h - 14, a * .76))],
        ['ashlar'] * 8, ('ashlar', 'ashlar')), f.bx(0, 0, h - 14, L, W, 14, 'sill'))


def rolls(K, f, L, W, h, r, note, C):
    """logs, pipes, posts, sleepers' round cousins: lying in rows"""
    pipe = 'pipe' in note; post = 'post' in note; a = 9.0 if post else 13.0 if pipe else 12.0; mat, cap = ('concrete', 'soot') if pipe else ('log', 'planks')
    if 'log stack' in note and f.var % 3 == 1: Y.sawn(K, f, L, W, h, r); return
    if 'log stack' in note and f.var % 3 == 2: Y.sheet(K, f, L * .7, W * .96, h * .62, h, r, False); h -= 7
    rows = max(1, round((h - 2 * a) / (1.74 * a)) + 1); dz = (h - 2 * a) / max(1, rows - 1); n = max(1, int(W / (2 * a)))
    for i in range(rows):
        m = n - (i % 2 if n > 1 else 0)
        for k in range(m):
            j = r.uniform(0, 7); q = a * r.uniform(.9, 1.0) if not pipe else a
            K.add('detail', f.roll(-L / 2 + j, L / 2 - r.uniform(0, 7), (k - (m - 1) / 2) * W / n, a + i * dz, q, mat, cap))
    for s in (-L * .36, L * .36):
        for d in (-1, 1): K.add('detail', f.bx(s, d * (W / 2 - 2), -8, 5, 5, h + 4, 'timber'))


def stack(K, f, L, W, h, r, note, C):
    """sleepers, planks, panels, slabs, kerbs, rails: layers on bearers; every second and third panel stack is stored another way"""
    if 'panel' in note and f.var % 3: (Y.racked if f.var % 3 == 1 else Y.covered)(K, f, L, W, h, r); return
    pw, ph, mat = next(v for k, v in (('sleeper', (20, 12, 'timber')), ('rail stack', (11, 12, 'iron')), ('panel', (W, 14, 'slabs')), ('paving', (W / 2, 7, 'sill')),
        ('kerb', (14, 12, 'sill')), ('border posts', (12, 12, 'white')), ('pallet', (W, 16, 'planks')),
        ('', (24, 9, 'planks'))) if k in note)
    if 'pallet' in note:
        for s in range(max(1, int(L / 62))): pallets(K, f, (s - (max(1, int(L / 62)) - 1) / 2) * 66, h * (1 if s % 2 == 0 else .72), W, r)
        return
    z = 5.0; K.add('detail', *[f.bx(s, 0, -8, 8, W * .94, 13, 'timber') for s in (-L * .34, L * .34)]); lay = max(1, round((h - 5) / (ph + 2))); e = (h - 5) / lay
    for i in range(lay):
        n = max(1, int(W / pw)) - (1 if i == lay - 1 and pw < W / 2 else 0)
        for k in range(max(1, n)):
            j = r.uniform(-4, 4)
            K.add('detail', f.bx(j, (k - (n - 1) / 2) * W / max(1, int(W / pw)), z, L - 9, min(pw, W) - 1.2, e - (1.5 if i < lay - 1 else 0), mat, '', (*f.u, 0.0)))
        if i < lay - 1 and ph > 10: K.add('detail', *[f.bx(s, 0, z + e - 2, 5, W * .9, 2.2, 'timber', 'tu') for s in (-L * .3, L * .3)])
        z += e


def pallets(K, f, s, h, W, r):
    n = max(2, round(h / 15))
    for i in range(n):
        z = i * h / n; a = r.uniform(-3, 3); g = (*f.u, 0.0)
        K.add('detail', *[f.bx(s + a, d, z - (6 if not i else 0), 58, 9, 10 + (6 if not i else 0), 'timber', 'tu') for d in (-W / 2 + 6, 0, W / 2 - 6)],
            *[f.bx(s + a + x, 0, z + 10, 13, W - 2, h / n - 10, 'planks', '', (*f.n, 0.0)) for x in (-22, -7.5, 7.5, 22)])


def heap(K, f, L, W, h, r, note, C):
    """dung, ballast, coal, ash, rubble, beet: a long mound"""
    mat = next(v for k, v in (('ballast', 'debris'), ('coal', 'soot'), ('ash', 'e_render'), ('rubble', 'debris'), ('beet', 'straw'), ('dung', 'earth'), ('', 'heap')) if k in note)
    n = 10
    ring = lambda e, z: [f.P(L / 2 * e * math.copysign(abs(math.cos(a)) ** .6, math.cos(a)) * r.uniform(.93, 1.03),
        W / 2 * e * math.copysign(abs(math.sin(a)) ** .6, math.sin(a)) * r.uniform(.93, 1.03), z * r.uniform(.93, 1.06)) for a in [2 * math.pi * (k + .5) / n for k in range(n)]]
    tri(K, 'detail', [ring(1.0, 0.0001), ring(.9, h * .45), ring(.62, h * .8), ring(.3, h * .97)], -10, f.z, mat)


def tri(K, layer, rings, foot, z, mat):
    """mound through rings, faces split so that uneven rings stay flat"""
    n = len(rings[0]); rings = [[(x, y, z + foot) for x, y, _ in rings[0]]] + rings; v = [q for g in rings for q in g]; f = [list(range(n))[::-1]]; e = (len(rings) - 1) * n
    for k in range(len(rings) - 1):
        for i in range(n): j = (i + 1) % n; a, b, c, d = k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i; f += [[a, b, c, d]] if k == 0 else [[a, b, c], [a, c, d]]
    v.append(tuple(sum(q[i] for q in rings[-1]) / n for i in range(3))); f += [[e + i, e + (i + 1) % n, len(v) - 1] for i in range(n)]; sh = (v, f, [mat] * len(f))
    K.add(layer, sh if T.P.volume(sh) > 0 else (v, [q[::-1] for q in f], sh[2]))


def crate(K, f, s, d, z, l, w, h, mat='planks', edge='timber'):
    K.add('detail', f.bx(s, d, z, l - 2, w - 2, h - 1, mat))
    K.add('trim', *[f.bx(s + x * (l / 2 - 2.5), d + y * (w / 2 - 2.5), z, 5, 5, h, edge, 'u') for x in (-1, 1) for y in (-1, 1)],
        *[f.bx(s, d + y * (w / 2 - .5), z + q, l - 10, 1.6, 5, edge, '') for y in (-1, 1) for q in (0, h - 6)])


def crates(K, f, L, W, h, r, note, C):
    x = -L / 2
    while x < L / 2 - 20:
        l = min(L / 2 - x, r.uniform(38, 58)); l = L / 2 - x if L / 2 - x - l < 24 else l; q = r.uniform(.45, .62) * h; w = W * r.uniform(.8, 1)
        crate(K, f, x + l / 2, 0, 0, l, w, q, r.choice(('planks', 'planks', 'sh_green'))); lid = l * r.uniform(.75, 1)
        crate(K, f, x + l / 2, 0, q, lid, w * .86, h - q, r.choice(('planks', 'boards'))); x += l + 1
    if 'tarp' in note or 'sheet' in note: K.add('trim', f.bx(0, 0, h - 9, L + 2, W + 3, 11, 'canvas'))


def drums(K, f, L, W, h, r, note, C):
    """oil drums or milk churns, standing"""
    churn = 'churn' in note; a = 10.0 if churn else 16.0; n, m = max(1, int(L / (2 * a + 1))), max(1, int(W / (2 * a + 1))); up = h if not churn else 40.0
    if churn: K.add('detail', f.bx(0, 0, -8, L, W, h - up + 8, 'planks', '', (*f.u, 0.0)), *[f.bx(s, 0, h - up - 7, 6, W + 3, 5, 'timber') for s in (-L * .42, 0, L * .42)])
    for i in range(n):
        for k in range(m):
            s, d = (i - (n - 1) / 2) * L / n, (k - (m - 1) / 2) * W / m
            if churn:
                K.add('detail', f.can(s, d, h - up, a, up * .72, 'gutter', n=8), f.can(s, d, h - up * .28, a, up * .14, 'gutter', r1=a * .55, n=8),
                    f.can(s, d, h - up * .14, a * .62, up * .14, 'gutter', n=8))
            else:
                c = r.choice(('iron', 'canvas', 'sh_blue', 'iron')); K.add('detail', f.can(s, d, -6, a - 1, up + 6, c, 'gutter', 12))
                K.add('trim', *[f.can(s, d, z, a, 2.6, c, None, 12) for z in (up * .32, up * .65, up - 3)])


def wheel(K, f, s, d, r_, w=6.0, wood=False):
    m = 'timber' if wood else 'soot'; K.add('detail', f.disc(s, r_, d - w / 2, d + w / 2, r_, m, 'timber' if wood else 'soot', 12))
    K.add('trim', f.disc(s, r_, d - w / 2 - 1, d + w / 2 + 1, r_ * .5, 'planks' if wood else 'gutter', None, 8))


def cart(K, f, L, W, h, r, note, C):
    """hand cart, field cart, farm or army trailer, ladder cart; loaded when the note says so"""
    wood = not re.search('trailer|float', note); big = L > 145; R = min(h * .34, 22.0 if not wood else 25.0); bed = R + 6; side = min(h - bed - 4, 20.0)
    m = 'canvas' if 'army' in note else 'planks' if wood else 'sh_green' if 'farm' in note or 'beet' in note else 'white'
    K.add('detail', f.bx(0, 0, bed, L * .86, W - 12, 6, 'planks'), *[f.bx(0, d * (W / 2 - 7.5), bed + 6, L * .86, 3, side, m) for d in (-1, 1)],
        *[f.bx(s * (L * .43 - 1.5), 0, bed + 6, 3, W - 18, side, m) for s in (-1, 1)], *[f.bx(0, d, R - 2, L * .8, 5, 8, 'timber') for d in (-W * .22, W * .22)],
        f.bx(L * .46, 0, R, L * .1, 5, 5, 'timber'))
    for s in ((-L * .27, L * .27) if big else (-L * .08,)):
        for d in (-1, 1): wheel(K, f, s, d * (W / 2 - 3), R, 5, wood)
        K.add('trim', f.bx(s, 0, R - 2, 5, W - 8, 5, 'iron'))
    z = bed + 6
    if 'broken' in note: K.add('detail', f.bx(-L * .3, 0, 0, 10, W * .7, bed, 'planks'))
    top = h - z
    if 'army' in note or 'milk float' in note: K.add('detail', f.bx(0, 0, z + side * .6, L * .84, W - 13, top - side * .6, m))
    elif 'ladder' in note:
        K.add('detail', *[f.bx(0, d, z + side + 2, L * .98, 3, 4, 'planks') for d in (-12, 4)], *[f.bx(s, -4, z + side + 3, 3, 14, 2.5, 'planks') for s in range(-60, 61, 15)],
            f.bx(0, 0, z, L * .7, W - 20, top * .6, 'planks'))
    elif 'flower' in note:
        K.add('detail', f.bx(0, 0, z, L * .84, W - 16, top * .55, 'planks'))
        K.add('trim', *[f.can(s, d, z + top * .5, 7, top * .5, 'hedge' if (s + d) % 2 < 1 else 'red', n=6) for s in range(int(-L * .34), int(L * .36), 15) for d in (-9, 9)])
    else:
        n = max(2, int(L * .8 / 34)); mat = 'sack' if re.search('flour|coal', note) else None
        for k in range(n):
            s = (k - (n - 1) / 2) * L * .8 / n
            if mat: K.add('detail', f.bag(s, 0, z, 32, W * .74, top * .56, mat, r), f.bag(s, 0, z + top * .5, 30, W * .62, top * .5, mat, r))
            else: K.add('detail', f.bx(s, 0, z, L * .8 / n - 2, W - 20, top * r.uniform(.75, 1), 'straw' if wood or 'farm' in note else 'planks'))


def machine(K, f, L, W, h, r, note, C):
    """tractor (with or without trailer), combine harvester"""
    red = 'red' if 'combine' in note or r.random() < .5 else 'sh_blue'
    if 'combine' in note:
        K.add('detail', f.bx(-10, 0, 28, L * .62, W * .7, 56, red), f.bx(-L * .2, 0, 84, L * .24, W * .6, h - 84, 'gutter'), f.bx(L * .26, 0, 58, 36, W * .5, h - 60, 'pane'),
            f.bx(L * .26, 0, h - 5, 40, W * .54, 5, red), f.bx(L * .43, 0, 4, 26, W, 26, 'yellow'), f.bx(L * .33, 0, 20, 24, 30, 26, red))
        for s, R in ((L * .2, 27), (-L * .32, 17)):
            for d in (-1, 1): wheel(K, f, s, d * (W * .5 - 9), R, 14)
        return
    x = L / 2 - 65 if 'trailer' in note else 0; k = min(1.0, h / 100.0) if 'trailer' not in note else .9; R, q = 27 * k + 3, 15 * k + 2
    K.add('detail', f.bx(x + 22, 0, 22 * k, 64, 24, 34 * k, red), f.bx(x - 26, 0, 26 * k, 40, 34, 18, red), f.bx(x - 34, 0, 26 * k + 18, 16, 26, 8, 'soot'),
        f.bx(x + 55, 0, 24 * k, 3, 22, 30 * k, 'gutter'), *[f.bx(x - 30, d * (W / 2 - 9), R * 1.6, 44, 15, 5, red) for d in (-1, 1)])
    K.add('trim', f.can(x + 34, 7, 54 * k, 2.2, 20, 'iron', n=6), f.can(x - 8, 0, 60 * k, 9, 2, 'soot', n=8), f.bx(x - 8, 0, 54 * k, 2.5, 2.5, 7 * k, 'iron'),
        f.bx(x - 43, 0, 26 * k + 24, 4, 24, 15, 'soot'),
        *[f.bx(x + 55.5, d * 8, 44 * k, 3, 5, 5, 'pane') for d in (-1, 1)], *[f.bx(x - 50, d * 13, 24 * k + 18, 3, 3, 74 - 24 * k, 'iron') for d in (-1, 1)], f.bx(x - 50, 0,
            92, 3, 29, 3, 'iron'))
    for d in (-1, 1): wheel(K, f, x - 30, d * (W / 2 - 8), R, 14); wheel(K, f, x + 40, d * (W / 2 - 12), q, 8)
    if 'trailer' in note: g = Fr(f.at(-L / 2 + 48, 0), f.yaw, f.z); cart(K, g, 100, W * .8, 74, r, 'farm trailer', C)


def table(K, f, L, W, h, r, note, C):
    """market stall, counter, trestle: goods on a table with a cloth or boards to the ground; stalls get a canvas roof over it that nobody touches"""
    K.add('detail', f.bx(0, 0, 38, L, W, 4, 'planks'), f.bx(0, 0, -8, L - 12, W - 12, 46, 'boards')); cloth = r.choice(('red', 'white', 'sh_green', 'yellow'))
    if 'stall' in note:
        K.add('trim', *[f.bx(0, d * (W / 2 + .6), 12, L, 1.4, 27, cloth) for d in (-1, 1)],
            *[f.bx(s * (L / 2 - 3), d * (W / 2 - 3), 0, 3.5, 3.5, 104 if d > 0 else 94, 'planks') for s in (-1, 1) for d in (-1, 1)])
        v = [f.P(s, d, y + e) for e in (0, 2) for s, d, y in ((-L / 2 - 8, -W / 2 - 14, 92), (L / 2 + 8, -W / 2 - 14, 92), (L / 2 + 8, W / 2 + 8, 106), (-L / 2 - 8, W / 2 + 8, 106))]
        K.add('trim', T.hull(v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], [cloth] * 6))
    n = max(2, int(L / 26))
    [crate(K, f, (k - (n - 1) / 2) * L / n, r.uniform(-3, 3), 42, L / n - 3, W - 16, (h - 42) * r.uniform(.7, 1.0),
        r.choice(('planks', 'boards'))) for k in range(n)] if 'counter' not in note else K.add('detail', f.bx(0, 0, 42, L, W, h - 42, 'gutter'))


def well(K, f, L, W, h, r, note, C):
    """round stone ring with a crank and a little roof over it"""
    c = f.at(0, 0); R = min(L, W) / 2
    K.add('detail', T.loft([[(*q, f.z + z) for q in S.ngon(c, x, 10)] for z, x in ((-10, R), (h - 7, R * .96))], ['stone'] * 10, ('stone', 'soot')),
        T.loft([[(*q, f.z + z) for q in S.ngon(c, R + 2, 10)] for z in (h - 7, h)], ['sill'] * 10, ('sill', 'sill')))
    K.add('trim', f.can(0, 0, h, R * .66, .5, 'soot'), *[f.bx(s * (R - 5), 0, h, 5, 5, 58, 'timber') for s in (-1, 1)], f.roll(-R + 5, R - 5, 0, h + 34, 4, 'planks'),
        Roof(S.rect(c, (2 * R + 6, 2 * R + 2), f.yaw), f.z + h + 52, 20, over=5, verge=0).body('r_brown', 'planks'))


def memorial(K, f, L, W, h, r, note, C):
    K.add('detail', f.bx(-L * .18, 0, -8, W + 14, W, 24, 'sill'), f.bx(-L * .18, 0, 16, W - 14, W - 14, h - 16, 'ashlar'), f.bx(L * .3, 0, 0, L * .36, 20, 20, 'sill'),
        f.bx(L * .3, 0, 20, L * .4, 24, 4, 'planks'), f.bx(L * .3, W * .3, 24, L * .4, 4, h - 28, 'planks'))
    c = f.at(-L * .18, 0)
    K.add('detail', T.loft([[(*q, f.z + z) for q in S.rect(c, (x, x), f.yaw)] for z, x in ((h, 26), (h + 78, 17), (h + 90, 1.5))], ['ashlar'] * 4, ('ashlar', 'ashlar')))
    C.solid(S.rect(c, (24, 24), f.yaw), f.z + h, f.z + h + 80, 'memorial', 'detail')


def graves(K, f, L, W, h, r, note, C):
    for k in range(3):
        s = (k - 1) * L * .32; g = r.uniform(.72, 1) * h; w = r.uniform(22, 28)
        K.add('detail', f.plate([(s - w / 2, -8), (s + w / 2, -8), (s + w / 2, g * .8), (s + w * .3, g), (s - w * .3, g), (s - w / 2, g * .8)], -12, -4,
            r.choice(('sill', 'ashlar', 'stone')), ''), f.bx(s, W * .22, -8, w + 4, W * .5, 13, 'sill'))
    bush(K, f, L * .42, W * .1, 11, h * 1.25, r)


def bush(K, f, s, d, a, h, r, mat='hedge', layer='trim'):
    m = 7
    tri(K, layer, [[f.P(s + a * e * math.cos(2 * math.pi * i / m) * r.uniform(.85, 1.1), d + a * e * math.sin(2 * math.pi * i / m) * r.uniform(.85, 1.1),
        z) for i in range(m)] for e, z in ((.8, .001), (1.1, h * .25), (.9, h * .6), (.4, h * .92))], -6, f.z, mat)


def cross(K, f, L, W, h, r, note, C):
    K.add('detail', f.bx(0, 0, -8, 34, 34, 26, 'sill'), f.bx(0, 0, 18, 26, 26, 40, 'ashlar'), f.bx(0, 0, 58, 9, 9, h - 58, 'timber'), f.bx(0, 0, h - 34, 42, 8, 8, 'timber'))
    bush(K, f, L * .4, W * .24, 13, h * .95, r); bush(K, f, -L * .4, W * .2, 12, h * .7, r)


def board(K, f, L, W, h, r, note, C):
    """notice board or slogan over a planted trough"""
    m = 'red' if 'slogan' in note else 'planks'
    K.add('detail', f.bx(0, 0, -8, L, W, 46, 'sill' if 'slogan' in note else 'ashlar'), f.bx(0, 0, h - 54, L - 8, 5, 50, m),
        *[f.bx(s * (L / 2 - 6), 0, 30, 6, 7, h - 30, 'timber') for s in (-1, 1)])
    K.add('trim', f.bx(0, 0, h - 4, L + 4, 14, 4, 'fascia'), *[f.bx(s, d, h - 48, 16, 5.8, 22, 'white') for s, d in ((-L * .27, 0), (0, 0), (L * .27, 0))],
        f.bx(0, 0, 38, L - 8, W - 8, 7, 'hedge'))


def booth(K, f, L, W, h, r, note, C, roof='gutter', wall='white'):
    """small cabin: solid to the chest, glass above, flat roof. Telephone box, passport booth, kiosk"""
    g = min(52.0, h * .5); K.add('detail', f.bx(0, 0, -8, L, W, g + 8, wall), f.bx(0, 0, g, L - 7, W - 7, h - g - 6, 'pane'), f.bx(0, 0, h - 6, L + 6, W + 6, 6, roof))
    n = max(1, round(L / 42)); m = max(1, round(W / 42))
    K.add('trim', *[f.bx((k / n - .5) * (L - 4), d * (W / 2 - 2), g, 4, 4, h - g - 6, wall, 'tu') for k in range(n + 1) for d in (-1, 1)],
        *[f.bx(s * (L / 2 - 2), (k / m - .5) * (W - 4), g, 4, 4, h - g - 6, wall, 'tu') for k in range(1, m) for s in (-1, 1)])


def phone(K, f, L, W, h, r, note, C): booth(K, f, L, W, h, r, note, C, 'yellow' if f.a[0] < 0 else 'gutter', 'yellow' if f.a[0] < 0 else 'gutter')


def cabinet(K, f, L, W, h, r, note, C):
    """transformer kiosk, relay box, grit box, bee hives"""
    grit = 'grit' in note; m = 'yellow' if grit else 'e_olive'; K.add('detail', f.bx(0, 0, -8, L, W, h + 2, m))
    K.add('trim', f.bx(0, 0, h - 6, L + 5, W + 5, 6, 'gutter' if not grit else 'yellow'))
    if not grit:
        n = max(1, round(L / 34))
        K.add('trim', *[f.bx((k - (n - 1) / 2) * L / n, d * (W / 2), 8, L / n - 5, 1.6, h - 22, 'gutter') for k in range(n) for d in (-1, 1)],
            *[f.bx((k - (n - 1) / 2) * L / n, d * (W / 2 + .8), h - 34, L / n - 14, 1.6, 3, 'soot') for k in range(n) for d in (-1, 1)])


def shelter(K, f, L, W, h, r, note, C):
    """waiting shelter: three walls, bench, roof. Open to the front: its own solids"""
    m = 'concrete' if 'concrete' in note else 'planks'
    K.add('detail', f.bx(0, -W / 2 + 3, -8, L, 6, h, m), *[f.bx(s * (L / 2 - 3), 3, -8, 6, W - 6, h, m) for s in (-1, 1)],
        f.bx(0, 2, h - 8, L + 10, W + 14, 8, 'gutter' if m == 'concrete' else 'r_brown'), f.bx(0, -W / 2 + 16, 0, L - 12, 20, 20, 'planks'))
    for s, d, l, w in ((0, -W / 2 + 3, L, 6), (-L / 2 + 3, 3, 6, W - 6), (L / 2 - 3, 3, 6, W - 6)):
        C.solid(f.solid(s - l / 2, s + l / 2, d - w / 2, d + w / 2), f.z - 8, f.z + h - 8, note[:20], 'detail')
    C.solid(f.solid(-L / 2, L / 2, -W / 2, W / 2), f.z + h - 8, f.z + h, note[:20], 'detail')
    C.solid(f.solid(-L / 2 + 6, L / 2 - 6, -W / 2 + 6, -W / 2 + 26), f.z - 8, f.z + 20, note[:20], 'detail')


def hogs(K, f, L, W, h, r, note, C):
    for s, a in ((-L * .24, 20), (L * .24, 65)): hedgehog(K, Fr(f.at(s, 0), f.yaw + a, f.z), h, L * .62, r=r)
    K.add('detail', f.bx(0, 0, -6, 20, 20, 30, 'iron'))


def hedgehog(K, f, h, size, layer='detail', r=None):
    """three crossed rails; r: thrown down by hand, each with a lean of its own"""
    b = size / 2 * .86; w = 4.5; z = h / 2; lean = [r.uniform(0, 11) for _ in range(3)] if r else (0, 0, 0)
    for k in range(3):
        a = 2 * math.pi * k / 3; e = (math.cos(a) * b, math.sin(a) * b); A, B = (e[0], e[1], h - 2 - lean[k]), (-e[0], -e[1], 1.0 - lean[k - 1] * .6); n = (-math.sin(a) * w, math.cos(a) * w)
        K.add(layer, T.loft([[f.P(q[0] + i * n[0], q[1] + i * n[1], q[2] + j * w) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q in (B, A)],
            ['iron'] * 4, ('iron', 'iron')))


def reels(K, f, L, W, h, r, note, C):
    """cable drums or wire coils on their side"""
    n = max(1, int(L / (h * .95))); wire = 'wire' in note
    for k in range(n):
        s, R = (k - (n - 1) / 2) * L / n, min(h / 2, L / n / 2)
        K.add('detail', f.disc(s, R, -W / 2 + 4, W / 2 - 4, R * .72, 'gutter' if wire else 'soot', None, 12),
            *[f.disc(s, R, d * (W / 2 - 2) - 2, d * (W / 2 - 2) + 2, R, 'gutter' if wire else 'planks', None, 14) for d in (-1, 1)])
        if h > 2 * R + 4: K.add('detail', f.bx(s, 0, 2 * R * .9, L / n * .7, W * .8, h - 1.8 * R, 'planks'))


def wheels(K, f, L, W, h, r, note, C):
    """wheel sets, mill stones, tyres: discs across the slot"""
    stone = 'mill' in note; R = h / 2; n = 2 if not stone else 4
    for k in range(n):
        s = (k - (n - 1) / 2) * L / n * (1 if stone else .9)
        if stone: K.add('detail', f.disc(s, R * .9, -W / 2 + 6 + 5 * k, W / 2 - 14, R * .92 - k, 'sill', 'ashlar', 14))
        else:
            q = min(R, L / 4 - 1)
            K.add('detail', *[f.disc(s, q, d * (W / 2 - 8) - 4, d * (W / 2 - 8) + 4, q, 'iron', None, 14) for d in (-1, 1)], f.disc(s, q, -W / 2 + 8, W / 2 - 8, 6, 'iron', None, 8))
            K.add('detail', f.bx(s, 0, q - 4, 18, W * .5, h - q + 4, 'planks'))


def buffer_stop(K, f, L, W, h, r, note, C):
    K.add('detail', *[f.bx(s, 0, -8, 12, 14, h + 6, 'timber') for s in (-L * .32, L * .32)], f.bx(0, 0, h - 26, L, 18, 22, 'red'), f.bx(0, 0, -8, L, W, 26, 'debris'),
        *[f.bx(s, -13, h - 20, 12, 10, 12, 'iron') for s in (-L * .3, L * .3)])


def boats(K, f, L, W, h, r, note, C):
    """a punt on trestles, a second one keel up on it when the slot is high"""
    def hull_(z, up, w):
        q = [(-.5, .3, .35), (-.32, 1, 0), (.3, 1, 0), (.5, .16, .45)]
        return T.loft([[f.P(L * a, w / 2 * e * x, z + up * (26 * t if y == 0 else 26)) for x, y in ((-.72, 0), (.72, 0), (1, 1), (-1, 1))] for a, e, t in q],
            ['timber', 'planks', 'planks_d', 'planks'], ('planks', 'planks'))
    base = max(6.0, h - 54); K.add('detail', *[f.bx(s, 0, -8, 9, W * .8, base + 8, 'timber') for s in (-L * .25, L * .25)], hull_(base, 1, W * .92))
    if h - base > 40: K.add('detail', hull_(h, -1, W * .8))
    if 'reed' in note or 'willow' in note: [bush(K, f, s, W * .4 * d, 8, h * 1.3, r) for s, d in ((-L * .4, 1), (L * .36, -1), (L * .1, 1))]


def trunk(K, f, L, W, h, r, note, C):
    """fallen tree with its root plate and stubs"""
    a = min(W, h) * .36; K.add('detail', f.roll(-L / 2 + 6, L / 2, 0, a * .95, a, 'log', 'planks', 9, a * .74), f.bx(-L / 2 + 6, 0, -6, 12, W, h + 6, 'earth'))
    for s, d, x in ((-L * .1, 1, .8), (L * .16, -1, .9), (L * .34, 1, .6)):
        K.add('detail', T.loft([[f.P(s + e * 22 * x + i * w, d * (4 + e * W * .3) + j * w * .4, a + e * (h - a) * x + j * w) for i,
            j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for e, w in ((0, 5), (1, 2.2))], ['log'] * 4, ('log', 'planks')))
    if 'spruce' in note: [bush(K, f, s, d, 13, h * .8, r) for s, d in ((L * .1, 9), (L * .26, -8), (L * .42, 4))]


def bunker(K, f, L, W, h, r, note, C):
    c = f.at(0, 0); R = L / 2 / math.cos(math.pi / 8); a = math.radians(f.yaw) + math.pi / 8
    K.add('detail', *[T.loft([[(*q, f.z + z) for q in S.ngon(c, x, 8, a)] for z, x in ks], [m] * 8, (m, m)) for ks,
        m in ((((-12, R), (58, R * .97)), 'concrete'), (((58, R * .8), (70, R * .8)), 'soot'), (((70, R * .97), (84, R * .97), (h, R * .6)), 'concrete'))])


def chapel(K, f, L, W, h, r, note, C):
    p = S.ccw(S.rect(f.at(0, 0), (L, W), f.yaw)); e = h - 46
    K.add('detail', *[S.prism(S.grow(p, -2), f.z - 10, f.z + e, 'ashlar'), S.prism(S.grow(p, 2), f.z - 10, f.z + 14, 'sill')])
    R = Roof(S.grow(p, -2), f.z + e, 46, over=5, verge=3); K.add('detail', R.body('r_slate', 'ashlar')); K.add('trim', R.trims('r_slate', 'sill', None))
    sd = Side(R.p[1], R.p[2], f.z)
    K.add('trim', sd.box(sd.L / 2 - 19, sd.L / 2 + 19, -1, 1.4, 14, 82, 'planks_d', 'bu', (0, 0, 1)), T.casing(sd, sd.L / 2, 38, 14, 82, 'sill', 6, 3),
        sd.box(sd.L / 2 - 2, sd.L / 2 + 2, 2, 6, h - 4, h + 26, 'iron', ''), sd.box(sd.L / 2 - 9, sd.L / 2 + 9, 2.5, 5.5, h + 10, h + 14, 'iron', ''))


def splinter(K, f, L, W, h, r, note, C):
    """splinter wall: planks on both sides, filled, with sacks on top; or sleepers set on end"""
    if 'sleeper' in note:
        n = int(L / 20); K.add('detail', f.bx(0, 0, -8, L - 4, W * .42, h - 6, 'earth'))
        K.add('detail', *[f.bx((k - (n - 1) / 2) * L / n, d * W * .3, -8, L / n - 1, 13, h + 8 - r.uniform(0, 9), 'timber', '', (0, 0, 1)) for k in range(n) for d in (-1, 1)])
        return
    K.add('detail', f.bx(0, 0, -8, L, W * .72, h - 8, 'planks', '', None, 'earth'), *[f.bx(s, d * W * .4, -8, 8, 8, h + 2, 'timber') for s in (-L * .42, -L * .14, L * .14, L * .42) for d in (-1, 1)])
    n = int(L / 30); K.add('detail', *[Y.sack(f, (k - (n - 1) / 2) * L / n, d * W * .21, z, L / n * 1.07, W * .42, 10.5, ('sack', 'sack', 'sack2')[(k * 7 + int(z)) % 3], r.uniform(-4, 4)) for k in range(n) for d in (-1, 1) for z in (h - 18, h - 9)])


def bales(K, f, L, W, h, r, note, C):
    """straw bales, two or three courses"""
    n = max(2, round(h / 23)); e = h / n; g = (*f.u, 0.0)
    for i in range(n):
        m = max(2, round(L / 48)) - (i == n - 1 and L > 140); lk = L * (.98 if i < n - 1 else .8) / m
        for k in range(m):
            K.add('detail', f.bx((k - (m - 1) / 2) * lk + r.uniform(-1, 1), r.uniform(-2, 2), i * e - (6 if not i else 0), lk - 1.5, W * r.uniform(.9, 1),
                e + (6 if not i else 0), 'straw', '', g))


def frames(K, f, L, W, h, r, note, C):
    """cold frames, coal bunker, trough, milk ramp, hay rack, nets: low brick, board or stone boxes in a row"""
    m, top = ('brick_r', 'pane') if 'cold' in note else ('planks_d', 'soot') if 'coal' in note else ('sill', 'soot') if 'trough' in note else ('ashlar',
        'slab') if 'ramp' in note else ('planks', 'straw' if 'hay' in note else 'canvas')
    n = max(1, round(L / 50))
    K.add('detail', f.bx(0, 0, -8, L, W, h + 2, m, '', None, m))
    K.add('trim', *[f.bx((k - (n - 1) / 2) * L / n, 0, h - 5.9, L / n - 8, W - 8, 1.4, top) for k in range(n)],
        *[f.bx(s, 0, h - 6, 4, W, 6, 'timber' if m != 'sill' else 'sill') for s in [(k / n - .5) * (L - 4) for k in range(n + 1)]],
        *[f.bx(0, d * (W / 2 - 2), h - 6, L, 4, 6, 'timber' if m != 'sill' else 'sill') for d in (-1, 1)])


def luggage(K, f, L, W, h, r, note, C):
    x = -L / 2
    while x < L / 2 - 14:
        l = r.uniform(22, 34); l = min(l, L / 2 - x); q = r.uniform(.4, .6) * h
        K.add('detail', f.bx(x + l / 2, r.uniform(-4, 4), 0, l - 1, W * r.uniform(.6, .9), q, r.choice(('sh_brown', 'red', 'canvas', 'sh_blue'))),
            f.bx(x + l / 2, r.uniform(-4, 4), q, l * .8, W * r.uniform(.45, .7), h - q, r.choice(('planks_d', 'sh_brown', 'sill', 'canvas'))))
        x += l


KIND = (('^column', column), ('beet clamp', Y.clamp), ('bee ?hive', crates), ('garden hut', Y.hut), ('road closed', Y.roadblock), ('crossing hut', Y.box_hut), ('excavator', Y.excavator), ('barge', Y.barge),
    ('kennel', Y.kennels), ('tin roof', Y.open_store), ('spoil', Y.spoil), ('churns, yard', table), ('churn', drums), ('drums$|\\boil|fuel', drums), ('road sign and sandbags|sandbag|sacks|ballast bags', Y.bags),
    ('fallen', trunk), ('signal wire|cable|coils', reels), ('stall|counter', table), ('memorial', memorial),
    ('tractor|combine', machine), ('cart|trailer|float', cart), ('woodpile|firewood|log stack|post stack|pipe', rolls), ('clamp|heap|rubble', heap), ('suitcase',
        luggage), ('barrier|sleepers and|track parts|tank tracks|timber|sleeper stack|rail stack|panel stack|paving|kerb|border posts|pallet', stack),
    ('well', well), ('mill stones|wheel sets', wheels), ('buffer', buffer_stop), ('grave chapel', chapel), ('gravestones', graves), ('observation bunker', bunker), ('boulder',
        Y.rocks), ('splinter|sleeper wall', splinter), ('hay bales', bales), ('boat|punt|reeds|willow', boats),
    ('pollard', trunk), ('wayside', cross), ('hedgehog', hogs), ('board', board), ('telephone', phone), ('shelter', shelter), ('kiosk|relay|grit',
        cabinet), ('coal bunker|cold|trough|ramp|hay rack|nets', frames), ('crate', crates), ('', crates))
FREE = (heap, Y.rocks, shelter, frames)                    # no clip box: men walk on it, or into it


def slot(C, o): p = S.ccw(C.core.poly_of(o)); z = float(o['z']) if 'z' in o else C.surf(*S.centre(p)); return p, C.low(p)[0], z


def room(C, at, yaw, L, W, gap, ways='sd'):
    """what a slot has left when a wall of the layout runs through it: (s low, s high, d low, d high) of the largest rectangle that stays `gap` clear. The slot, its clip and its cover stay as they are"""
    f = Fr(at, yaw, 0.0); q = [-L / 2, L / 2, -W / 2, W / 2]
    for w in C.d['walls']:
        ln = [p[:2] for p in w['line']]; t = float(w['t']) / 2; hit = []
        for a, b in zip(ln, ln[1:]):
            l = math.dist(a, b); n = int(l / 3) + 1
            if S.edge_dist(*at, (a, b)) > L + W: continue
            for k in range(n + 1):
                x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
                if any(math.dist((x, y), g[:2]) < g[2] / 2 for g in w.get('gaps', ())): continue
                for e in (-t, 0, t):
                    u, v = x - (b[1] - a[1]) / l * e - at[0], y + (b[0] - a[0]) / l * e - at[1]; s, d = u * f.u[0] + v * f.u[1], u * f.n[0] + v * f.n[1]
                    if q[0] - gap < s < q[1] + gap and q[2] - gap < d < q[3] + gap: hit.append((s, d))
        if not hit: continue
        s0, s1, d0, d1 = min(h[0] for h in hit), max(h[0] for h in hit), min(h[1] for h in hit), max(h[1] for h in hit)
        o = [[q[0], s0 - gap, q[2], q[3]], [s1 + gap, q[1], q[2], q[3]]] + ([[q[0], q[1], q[2], d0 - gap], [q[0], q[1], d1 + gap, q[3]]] if 'd' in ways else []); o = [r for r in o if r[1] > r[0] and r[3] > r[2]]
        if o: q = max(o, key=lambda r: (r[1] - r[0]) * (r[3] - r[2]))
    return q


def paint(C, note, x):
    """render colour of a vehicle by what it is"""
    if 'burnt' in note: return BURNT
    if re.search('army|field', note): return ARMY[x > 0]
    C.civil = getattr(C, 'civil', -1) + 1; return CIVIL[C.civil % len(CIVIL)]


def tank_wreck(C, key, note, at, yaw, z):
    """burnt-out tank of the column: our own wreck, the stock hull without --own. The two lie differently and differ in soot and rust"""
    off = 'turret off' in note; C._count('town/vehicles'); y_ = (yaw + (180 if off else 0)) % 360; z_ = C.surf(*at); a, b, up = P_OUT.lie(C, Fr(at, y_, z_), 250, 120, most=.27) or (0.0, 0.0, z - z_)
    C.prop('tank_e_wreck', (*at, z_ + up - 5), y_, tilt=(-math.degrees(math.atan(a)), -math.degrees(math.atan(b))), key=key + '/prop0', rendercolor='150 118 96' if off else '104 98 94')


def vehicle(C, key, which, at, yaw, z, k=1.0, tint=None, lean=None):
    """stock vehicle or wagon in parts; light from the probes. The body keeps its own collision, wheels and glass have none. k = scale, tint = colour of the body,
    lean = (rise along yaw, rise to the right of it, up) from P_OUT.lie: on a slope all parts turn together"""
    parts, turn, mid, up, *own = MODEL[which]; k *= own[0] if own else 1.0; burnt = tint == BURNT; mix = lambda e: ' '.join(str(int(255 - (255 - int(v)) * e)) for v in tint.split())
    parts = [(p, tuple(v * k for v in q), t) for p, q, t in parts]; mid = [v * k for v in mid]; up *= k; a = math.radians(yaw + turn); c, s = math.cos(a), math.sin(a); C._count('town/vehicles')
    e = math.radians(turn); gx, gy, dz = (lean[0] * math.cos(e) - lean[1] * math.sin(e), -lean[0] * math.sin(e) - lean[1] * math.cos(e), lean[2]) if lean else (0.0, 0.0, 0.0)          # the slope in the body's own axes
    F = [(q[0] - mid[0], q[1] - mid[1]) for p, q, t in parts if re.search('wheel|tire', p)] if lean else []
    if len(F) >= 4:                                                         # it stands on its wheels, not on its outline: the plane through the ground under them, 15 degrees at most, sunk 5 u at most until none hangs
        np = C.core.np; g = np.array([C.surf(at[0] + c * x - s * y, at[1] + s * x + c * y) - z for x, y in F]); A = np.array([(x, y, 1.0) for x, y in F]); q = np.linalg.lstsq(A, g, rcond=None)[0]
        gx, gy = (float(np.clip(v, -.27, .27)) for v in q[:2]); dz = float((g - A[:, :2] @ (gx, gy)).mean()); dz -= min(5.0, max(0.0, float((A[:, :2] @ (gx, gy) + dz - g).max()) - .8))
    def on(x, y, h, t): h += up; x, y, h = x - gx * h, y - gy * h, h + gx * x + gy * y + dz; return (at[0] + c * x - s * y, at[1] + s * x + c * y, z + h), (yaw + turn + t) % 360
    def nod(t): t = math.radians(t); return (-math.degrees(math.atan(gx * math.cos(t) + gy * math.sin(t))), math.degrees(math.atan(gy * math.cos(t) - gx * math.sin(t)))) if lean else (0.0, 0.0)
    for i, (path, (x, y, h), t) in enumerate(parts):
        x, y = x - mid[0], y - mid[1]; col = {}
        if tint and (burnt or i == 0 or 'trailer' in path): col = dict(rendercolor=mix(1.0 if burnt or i == 0 else .55))          # the wooden bed keeps more of its own colour
        C.prop(path, *on(x, y, h, t), k, key='%s/prop%d' % (key, i), solid='6' if i == 0 or 'trailer' in path else '0', tilt=nod(t), **col)
    w = {'bus': 'bus', 'van': 'van', 'lorry': 'lorry', 'car1': 'car1', 'coach': 'coach', 'freight_a': 'frta', 'freight_b': 'frtb'}.get(which)          # snow on roof and bonnet, found on the model's own surface (make_props.snowof)
    if w and not burnt and LK.SNOW and P_OUT.ready(C) and 'snow_' + w in P_OUT._J: C.prop(P_OUT.ext('snow_' + w)[0], *on(-mid[0], -mid[1], 0, 0), k, key=key + '/snow', solid='0', tilt=nod(0))


def cover(C):
    seen, nth = {}, {}; C.vehicles, C.civil = [], -1
    for o in C.d['cover']:
        n = seen[o['id']] = seen.get(o['id'], 0) + 1; oid = o['id'] + ('_%d' % n if n > 1 else '')                # the layout has cf22 twice: each piece gets a key and a chance of its own
        p, lo, z = slot(C, o)
        if P_OUT.off_kerb(C, o, p, z, float(o['h'])): p, lo, z = slot(C, o)
        note = o.get('kind') or o.get('note') or ''; key = 'cover/' + oid; L, W = o.get('size') or (2 * o.get('r', 30),) * 2; h = float(o['h'])
        yaw = o.get('yaw', 0.0); r = C.rng('town/cover/' + oid); at = S.centre(p); lo = min(lo, z)
        if W > L: L, W, yaw = W, L, yaw + 90
        if 'tank of the column' in note:
            tank_wreck(C, key, note, at, yaw, lo + .5 * (z - lo)); C.mesh(S.prism(p, lo - 8, z + h, 'clip'), 'clip', key + '/0'); C.solid(p, lo - 8, z + h, o['id'], 'detail'); continue
        v = 'bus' if re.search('bus,|coach', note) else 'lorry' if 'lorry' in note else 'van' if ' van' in note else 'car' + r.choice('12') if re.search(' car\\b', note) else None
        if v:                                                           # on a slope the whole vehicle lies with it
            q = room(C, at, yaw, L, W, 13.0); k = min(1.0, (q[1] - q[0]) / L, (q[3] - q[2]) / (W * .9)); q = Fr(at, yaw, z).at((q[0] + q[1]) / 2, (q[2] + q[3]) / 2); fn = None        # it moves aside before it gets shorter
            y_ = yaw + (180 if r.random() < .5 else 0); z_ = C.surf(*q); e = P_OUT.lie(C, Fr(q, y_, z_), L * k, W * k * .8, most=.27); vehicle(C, key, v, q, y_, z_ if e else lo + .3 * (z - lo), k, paint(C, note, at[0]), e); C.vehicles.append((o['id'], S.rect(q, (L * k, W * k * .9), yaw), z + 12, z + h * .8))
            if k < .995: C.note('cover %s: a wall runs through its slot, the vehicle there is %d u long instead of %d' % (oid, L * k, L))
        else:
            fn = next(f for k, f in KIND if re.search(k, note)); q = room(C, at, yaw, L, W, .6); f = Fr(Fr(at, yaw, z).at((q[0] + q[1]) / 2, (q[2] + q[3]) / 2), yaw, z)
            word = re.sub(r'[,\d].*', '', note); f.var = nth.get(word, 0); nth[word] = f.var + 1; l, w = q[1] - q[0], q[3] - q[2]
            if l * w < L * W * .9: C.note('cover %s (%s): a wall runs through its slot, %d x %d u left of %d x %d' % (oid, word, l, w, L, W))
            real = P_OUT.put(C, note, f, float(l), float(w), h, key)       # models where there are any (props_out.py), else the piece built here
            if not real: K = Kit(C, key, f.u, 50.0); fn(K, f, float(l), float(w), h, r, note, C); K.write({'detail': '0'} if fn in FREE else None)
            elif fn in FREE and fn is not Y.rocks: fn = cover               # a model in the place of a piece men walked on gets the clip box as well
            if fn is column: C.solid(p, lo - 8, z + h, o['id'], 'world')
        if fn not in FREE: C.mesh(S.prism(p, lo - 8, z + h, 'clip'), 'clip', key + '/0')
        if fn not in (shelter, column): C.solid(p, lo - 8, z + h, o['id'], 'detail')
    P_OUT.details(C); P_OUT.details2(C)


def tub(K, f, L, W, h, r, mat='saltw'):
    """salt tub car: frame, wheels, slanted body with its load"""
    K.add('detail', f.bx(0, 0, 26, L - 14, W * .5, 12, 'iron'),
        T.loft([[f.P(s, d, z) for s, d in ((-a, -b), (a, -b), (a, b), (-a, b))] for z, a, b in ((38, L * .32, W * .28), (h - 16, L * .46, W / 2), (h - 10, L * .46, W / 2))],
        ['iron'] * 4, ('iron', mat)), f.bx(0, 0, h - 14, L * .7, W * .66, 14, mat), *[f.bx(s, 0, 22, 14, W * .4, 14, 'iron') for s in (-L / 2 + 7, L / 2 - 7)])
    K.add('detail', *[f.disc(s, 17, d * W * .3 - 4, d * W * .3 + 4, 17, 'iron', None, 12) for s in (-L * .26, L * .26) for d in (-1, 1)])


def engine(K, f, L, W, h, r):
    """works locomotive"""
    K.add('detail', f.bx(0, 0, 24, L - 20, W * .86, 16, 'red'), f.bx(L * .14, 0, 40, L * .56, W * .56, h * .42, 'e_olive'),
        f.bx(-L * .28, 0, 40, L * .26, W * .9, h - 46, 'e_olive'), f.bx(-L * .28, 0, h - 6, L * .32, W, 6, 'gutter'),
        *[f.bx(s * (L / 2 - 5), d * W * .3, 26, 10, 12, 12, 'iron') for s in (-1, 1) for d in (-1, 1)],
        *[f.disc(s, 18, d * W * .34 - 4, d * W * .34 + 4, 18, 'iron', None, 12) for s in (-L * .3, 0, L * .3) for d in (-1, 1)])
    K.add('trim', *[f.bx(-L * .28, d * W * .45, h - 40, L * .17, 1.6, 26, 'pane') for d in (-1, 1)],
        *[f.bx(-L * .28 + s * L * .13, 0, h - 40, 1.6, W * .6, 26, 'pane') for s in (-1, 1)], f.can(L * .3, 0, 40 + h * .42, 6, 14, 'iron', n=8),
        *[f.bx(L * .14 + s, d * W * .28, 48, 22, 1.6, h * .3, 'gutter') for s in (-46, -18, 10, 38) for d in (-1, 1)])


def railcars(C):
    for o in C.d['railcars']:
        p, lo, z = slot(C, o); key = 'railcars/' + o['id']; note = o.get('note', ''); L, W = o['size']; h = float(o['h']); r = C.rng('town/rail/' + o['id']); at = S.centre(p)
        f = Fr(at, o['yaw'], z); lo = min(lo, z); K = Kit(C, key, f.u)
        if 'coach' in note: vehicle(C, key, 'coach', at, o['yaw'], z)
        elif 'hopper' in note: vehicle(C, key, 'hopper', at, o['yaw'], z)
        elif 'freight' in note: vehicle(C, key, r.choice(('freight_a', 'freight_b')), at, o['yaw'], z)
        elif 'locomotive' in note: P_OUT.engine(C, Fr(at, o['yaw'], z + 7), L, W, h, key) or engine(K, f, L, W, h, r)
        elif not P_OUT.tubs(C, Fr(at, o['yaw'], z + 8), L, W, h, key): n = 3 if 'three' in note else 1; [tub(K, Fr(f.at((k - (n - 1) / 2) * L / n, 0), o['yaw'], z), L / n, W, h, r) for k in range(n)]
        K.write(); C.mesh(S.prism(p, lo - 8, z + h, 'clip'), 'clip', key + '/0'); C.solid(p, lo - 8, z + h, o['id'], 'world' if o.get('world') else 'detail')


def booths(C):
    for o in C.d['props']:
        p, lo, z = slot(C, o); f = Fr(S.centre(p), o.get('yaw', 0.0), z); K = Kit(C, 'props/' + o['id'], f.u); r = C.rng('town/props/' + o['id'])
        if not P_OUT.booth(C, f, *map(float, o['size']), float(o['h']), 'props/' + o['id']): booth(K, f, *map(float, o['size']), float(o['h']), r, o.get('kind', ''), C, 'red', 'e_grey'); K.write()
        C.mesh(S.prism(p, min(lo, z) - 8, z + o['h'], 'clip'), 'clip', 'props/' + o['id'] + '/0')
        C.solid(p, min(lo, z) - 8, z + o['h'], o['id'], 'world' if o.get('world') else 'detail')
