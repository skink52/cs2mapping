"""church_in.py: the inside of the parish church of mg_coldfront: a small Lutheran town church, used as a dressing station since this morning.

  build(C, i, b, p, z, h, by)   called by town_marks.church when the walls stand
Fixed work: timber dado, stone pilasters and cornice, boarded ceiling on beams, chancel arch, stone round doors and windows, tracery and leaded glass, pulpit, hymn board.
Loose work: pews in two blocks, cots, stretchers, stove, medicine cupboard, sandbags at the windows. No sign, no badge.
Every solid thing asks C.may_dress first: the ways the design keeps free and the places men start from stay free. AI-generated (Claude) for skink52."""
import math
import shapes as S, props_in as I, town_house as H, town_parts as T
from town_parts import Side, Kit
from town_cover import Fr

WOOD, DARK, STONE, TRIM = 'sh_brown', 'timber', 'ashlar', 'sill'
CEIL = 299.0                                             # under the boards that ceil the walls
BEAMS, STAND = (-109.0, -43.0, 23.0, 89.0, 155.0, 221.0), (-43.0, 155.0)      # beams over the nave; those two stand on pilasters, between the windows


def inner(C, i, p, z, by):
    """[(side seen from the room, [(s, w, lo, hi, kind)])]: the walls with everything that is cut into them"""
    q = S.grow(p, -12.0); out = []
    for sd in H.sides(C, i, p, z):
        ops = [tuple(o) for o in by.get(sd.k, [])]; cut = [o[:4] for o in ops]
        for s in H.bays(sd, 124.0, 40.0) if sd.L > 100 else H.bays(sd, 60.0, 10.0):
            if H.alone(cut, s, 46.0, 136.0, 286.0, 10) and H.way_out(C, i, sd, s, 60) > 50: ops.append((s, 46.0, 136.0, 286.0, 'tall')); cut.append(ops[-1][:4])
        e = Side(q[sd.k], q[sd.k - 1], z); out.append((e, [(e.s_of(sd.at(o[0], 0)), *o[1:]) for o in ops]))
    return out


def field(e, s0, s1, z0, z1, d, mat):
    """raised panel: flat middle, sloping edge"""
    k, u = min(2.4, (s1 - s0) / 5), d + 1.1; o = [(s0, z0), (s1, z0), (s1, z1), (s0, z1)]; m = [(s0 + k, z0 + k), (s1 - k, z0 + k), (s1 - k, z1 - k), (s0 + k, z1 - k)]
    v = [e.P(s, d, y) for s, y in o] + [e.P(s, u, y) for s, y in m]; f = [[4, 5, 6, 7]] + [[j, (j + 1) % 4, 4 + (j + 1) % 4, 4 + j] for j in range(4)]; return v, f, [mat] * 5, (0.0, 0.0, 1.0)


def dado(K, e, ops):
    """timber panelling 38 high, under the windows and up to the doors"""
    for a, b in S.spans(e.L, [(o[0], o[1] + 18) for o in ops if o[2] < 36]):
        if b - a < 8: continue
        K.add('trim', e.box(a, b, 0, .8, 0, 35, WOOD, 'btu', (0, 0, 1)), e.box(a, b, .8, 2.4, 0, 6, WOOD, 'bu'), e.box(a, b, .8, 2.0, 30.5, 35, WOOD, 'b'), e.box(a, b, 0, 3.4, 35, 37.4, DARK, 'b'), e.box(a, b, 0, 2.6, 34, 35, DARK, 'bt'))
        n = max(1, round((b - a) / 46)); w = (b - a) / n
        for k in range(n + 1): s = min(max(a + k * w, a + 1.7), b - 1.7); K.add('trim', e.box(s - 1.7, s + 1.7, .8, 2.0, 6, 30.5, WOOD, 'btu'))
        if w > 14: K.add('trim', *[field(e, a + k * w + 3.2, a + (k + 1) * w - 3.2, 7.4, 29.2, .8, WOOD) for k in range(n)])


def pilaster(K, e, s, top):
    """base, shaft with broken edges, cap; 5 deep"""
    def c(w, d, z0, z1, m, k=1.0, ends=''):
        q = [(-w, 0), (-w, d - k), (-w + k, d), (w - k, d), (w, d - k), (w, 0)]; v = [e.P(s + x, y, h) for h in (z0, z1) for x, y in q]
        f = [[j + 1, j, j + 6, j + 7] for j in range(5)] + ([[11, 10, 9, 8, 7, 6]] if 't' in ends else []) + ([[0, 1, 2, 3, 4, 5]] if 'u' in ends else []); f = [g if out(v, g, e) else g[::-1] for g in f]; return v, f, [m] * len(f), (0.0, 0.0, 1.0)
    def out(v, g, e):                                                      # does it look away from the middle of the thing?
        n = T.P.newell(v, g); mid = [sum(q[i] for q in v) / len(v) for i in range(3)]; a = [sum(v[j][i] for j in g) / len(g) - mid[i] for i in range(3)]; return sum(x * y for x, y in zip(n, a)) > 0
    K.add('trim', c(10, 6.4, 0, 10, TRIM, ends='t'), c(7.2, 4.4, 10, top - 14, STONE, 1.4), c(8.4, 5.2, top - 14, top - 11, TRIM, ends='tu'), c(7.6, 4.6, top - 11, top - 7, STONE), c(9.6, 6.6, top - 7, top, TRIM, ends='u'))


def pointed(w, z1, rise, n=5):
    """the head of a tall window as town_parts.arch cuts it, from its left foot over the point to the right"""
    q = [(x / n * w / 2, z1 - rise + rise * (math.sqrt(max(0.0, 1 - (x / n) ** 2 * .75)) - .5) * 2) for x in range(n + 1)]; return [(-a, b) for a, b in q[::-1]] + q[1:]


def band(e, line, w, d, mat, d0=0.0):
    """stone band laid round an opening: line = its inner edge [(s, z)] going round with the opening on the right hand; w wide, d deep, front edge broken"""
    n = len(line); N = []
    for i in range(n):
        a, b = line[max(0, i - 1)], line[min(n - 1, i + 1)]; l = math.hypot(b[0] - a[0], b[1] - a[1]) or 1; N.append((-(b[1] - a[1]) / l, (b[0] - a[0]) / l))
    prof = [(0, d0), (0, d - .9), (.9, d), (w, d), (w, 0)]
    prof = prof if w > 3 else [(0, d0), (0, d), (w, d), (w, d0)]; k = len(prof); v = [e.P(q[0] + m[0] * x, y, q[1] + m[1] * x) for q, m in zip(line, N) for x, y in prof]      # open at the back; both ends stand on something
    return v, [[(i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1, i * k + j] for i in range(n - 1) for j in range(k - 1)], [mat] * ((n - 1) * (k - 1)), None


def tall(K, e, s, w, a, b, k):
    """leaded window from inside: stone round it, a mullion with two small arches and a ring, lead in diamonds, coloured glass along the edges"""
    rise = w * .8; sp = b - rise; hd = pointed(w, b, rise); g = -4.4; line = [(s - w / 2, a)] + [(s + x, y) for x, y in hd] + [(s + w / 2, a)]
    K.add('trim', band(e, line, 6.0, 2.6, TRIM), e.box(s - w / 2 - 9, s + w / 2 + 9, 0, 5, a - 6, a - .5, TRIM, 'b'), e.box(s - w / 2, s + w / 2, -4.4, .5, a - 1, a + .3, TRIM, 'bu'))
    arcs = []; top = lambda x: next((y0 + (y1 - y0) * (x - x0) / (x1 - x0) for (x0, y0), (x1, y1) in zip(hd, hd[1:]) if x0 <= x <= x1 and x1 > x0), sp)
    for c in (-w / 4, w / 4): r = w / 4 - 1.2; arcs.append([(s + c + r * math.cos(math.pi * (1 - j / 4)), sp - 8 + r * 1.35 * math.sin(math.pi * (1 - j / 4))) for j in range(5)])
    r = 6.6; zc = sp + 15.5; arcs.append([(s - r * math.cos(math.pi * j / 4), zc + r * math.sin(math.pi * j / 4)) for j in range(9)])
    for arc in arcs: K.add('trim', band(e, arc, 2.0, -2.4, TRIM, g))
    col = ('red', 'sh_blue', 'yellow'); lead = []; n = 7; y0, y1 = a + 1, sp - 8; hh = (y1 - y0) / n
    for c in (-1, 1):                                                      # two lights, each with a coloured edge, diamonds of lead, one lozenge in the middle
        x0, x1 = sorted((s + c * 2.6, s + c * (w / 2 - .4)))
        for j in range(n):
            for x in (x0, x1 - 2.6): K.add('trim', e.plate([(x, y0 + j * hh + .25), (x + 2.6, y0 + j * hh + .25), (x + 2.6, y0 + (j + 1) * hh - .25), (x, y0 + (j + 1) * hh - .25)], g, g + .25, col[(j + k + (x > x0)) % 3], 'be'))
        lead += [((x, y0), (x, y1)) for x in (x0 + 2.8, x1 - 2.8)]; xa, xb = x0 + 2.8, x1 - 2.8; m = xb - xa; y = y0 - m * 1.5
        while y < y1:
            for f in (0, 1):
                p, q = [(xa, y), (xb, y + m * 1.5)] if f else [(xa, y + m * 1.5), (xb, y)]; t = lambda yy: p[0] + (q[0] - p[0]) * (yy - p[1]) / (q[1] - p[1]); P = [p, q]
                P = [(t(y0), y0) if u[1] < y0 else (t(y1), y1) if u[1] > y1 else u for u in P]
                if math.dist(*P) > 2: lead.append(tuple(P))
            y += 12.4
        cx, cy = (xa + xb) / 2, y0 + (y1 - y0) * .5; K.add('trim', e.plate([(cx - 4.4, cy), (cx, cy - 7), (cx + 4.4, cy), (cx, cy + 7)], g, g + .75, col[(k + (c > 0)) % 3], 'be'))
    K.add('trim', *[e.bar(*p, *q, .7, g + .6, 'iron', g + .3, 'be') for p, q in lead], e.plate([(s + 4.6 * math.cos(math.pi * j / 4), zc + 4.6 * math.sin(math.pi * j / 4)) for j in range(8)], g, g + .3, col[k % 3], 'be'))


def chancel(K, C, z):
    """arch between nave and choir: spandrel wall, ring of wedge stones, two responds. Opening y 512 to 788"""
    x0, x1, sp, top, c = 279.0, 295.0, 176.0, 268.0, 650.0; n = 18; pt = lambda f, g=0.0: (c - (130.0 + g) * math.cos(math.pi * f), sp + (top - sp + g) * math.sin(math.pi * f)); f = Fr((287.0, c), 90, z)      # f: s along y, d to the east
    for j in range(n):
        a, b = pt(j / n, 9), pt((j + 1) / n, 9); K.add('world', f.plate([(a[0] - c, a[1]), (b[0] - c, b[1]), (b[0] - c, CEIL + 1), (a[0] - c, CEIL + 1)], -8, 8, 'inside', ''))
        g = .05 / n; K.add('trim', f.plate([(y - c, h_) for y, h_ in (pt(j / n, .7), pt((j + 1) / n, .7), pt((j + 1) / n, 11), pt(j / n, 11))], -9.8, 9.8, TRIM, '')); u, v = j / n + g * (j > 0), (j + 1) / n - g * (j < n - 1); key = j in (n // 2 - 1, n // 2); q = [pt(u), pt(v), pt(v, 12 + 2 * key), pt(u, 12 + 2 * key)]; K.add('trim', f.plate([(y - c, h) for y, h in q], -10.4 - key, 10.4 + key, STONE, ''))
    for g in (-1, 1):
        r = lambda d, w, h: [(*f.at(g * (138.0 - a), b), z + h) for a, b in ((0, -w), (d - 2.4, -w), (d, -w + 2.4), (d, w - 2.4), (d - 2.4, w), (0, w))]
        for d, w, h0, h1, m in ((11.5, 13, 0, 8, TRIM), (10, 11.6, 8, 12, TRIM), (8, 10.4, 12, sp - 14, STONE), (9.4, 11.4, sp - 14, sp - 11, TRIM), (8.4, 10.6, sp - 11, sp - 6, STONE), (11, 12.6, sp - 6, sp + .5, TRIM)):
            s = T.loft([r(d, w, h0), r(d, w, h1)], [m] * 6, (m, m)); K.add('trim', s if T.P.volume(s) > 0 else (s[0], [q[::-1] for q in s[1]], s[2]))
        K.add('world', f.box(*sorted((g * 128.0, g * 138.5)), -8, 8, sp, CEIL + 1, 'inside', ''))
    C.solid(S.ccw([f.at(a, b) for a, b in ((-138, -8), (138, -8), (138, 8), (-138, 8))]), z + top, z + CEIL, 'chancel arch', 'detail')


def pew(K, C, x, y, l, z, r):
    """oak pew, 24 deep, looks east"""
    p = S.rect((x, y), (24, l))
    if C.may_dress(S.grow(p, 6), 80, z + 1): return False
    f = Fr((x, y), 90, z); C.solid(p, z, z + 43, 'pew', 'detail')
    for g in (-1, 1):
        e = Fr((x, y + g * (l / 2 - 1.3)), 0, z)
        for q in ([(-12, 0), (11.5, 0), (11.5, 19), (9, 23.5), (4, 25.4), (-12, 26)], [(-12, 26), (-4.4, 25.7), (-6.2, 38), (-7.4, 41.6), (-9.4, 43), (-11.4, 41.8), (-12, 39)]): K.add('detail', e.plate(q, -1.3, 1.3, WOOD, '', (0, 0, 1)))
        K.add('trim', e.plate([(-8, 5), (7.5, 5), (7.5, 17), (-8, 17)], *sorted((g * -1.3, g * -1.9)), DARK, '', (0, 0, 1)))
    L = l - 5; back = T.hull([f.P(s, d, h) for s in (-L / 2, L / 2) for d, h in ((-6.4, 17), (-4.9, 17), (-8.2, 39), (-9.7, 39))], [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], [WOOD] * 6)
    K.add('detail', (*back[:3], (0.0, 1.0, 0.0)), f.bx(0, 1.6, 15.6, L, 15.4, 1.8, WOOD), f.bx(0, -9, 38.6, L + 1, 4, 2.2, DARK)); K.add('trim', f.bx(0, -5.6, 2, L, 1.4, 13.6, WOOD), f.bx(0, 8.6, 12.4, L, 1.2, 3.2, WOOD), f.bx(0, -12.0, 27.4, L, 5.4, 1.0, DARK), f.bx(0, -14.3, 28.4, L, .8, 1.6, DARK))
    s = -L / 2 + 14
    while s < L / 2 - 8:                                                   # hymn books on the ledge
        if r.random() < .42: K.add('trim', f.bx(s, -12.0, 28.4, 4.4, 3.2, 1.1, ('sh_red', 'soot', 'soot')[r.randrange(3)], 'u'))
        s += float(r.uniform(13, 21))
    C._count('town/pews'); return True


def cloth(e, s0, s1, d0, d1, top, mat, fall=0.0, n=5, r=None, t=.8):
    """blanket: a sheet over something, closed at its edges, with shallow folds; fall = how far its front edge hangs down"""
    w = lambda k, j: top + (0 if r is None else .55 * math.sin(k * 2.1 + j * 1.3 + r)); v, f = [], []; rows = [(d0, 0.0), ((d0 + d1) / 2, 0.0), (d1, 0.0)] + ([(d1 + .6, -fall)] if fall else [])
    for j, (d, dz) in enumerate(rows):
        for k in range(n + 1): s = s0 + (s1 - s0) * k / n; v += [e.P(s, d + (.5 * math.sin(k * 2.4) if dz else 0), w(k, j) + dz), e.P(s, d - (t if dz else 0), w(k, j) + dz - (0 if dz else t))]
    I_ = lambda j, k, b=0: (j * (n + 1) + k) * 2 + b; m = len(rows) - 1
    for j in range(m):
        for k in range(n): f += [[I_(j, k), I_(j + 1, k), I_(j + 1, k + 1), I_(j, k + 1)], [I_(j, k + 1, 1), I_(j + 1, k + 1, 1), I_(j + 1, k, 1), I_(j, k, 1)]]
        f += [[I_(j, 0), I_(j, 0, 1), I_(j + 1, 0, 1), I_(j + 1, 0)], [I_(j, n, 1), I_(j, n), I_(j + 1, n), I_(j + 1, n, 1)]]
    for k in range(n): f += [[I_(0, k), I_(0, k + 1), I_(0, k + 1, 1), I_(0, k, 1)], [I_(m, k + 1), I_(m, k), I_(m, k, 1), I_(m, k + 1, 1)]]
    q = [[a, b, c] for g in f for a, b, c in ((g[0], g[1], g[2]), (g[0], g[2], g[3]))]; s = (v, q, [mat] * len(q)); return s if T.P.volume(s) > 0 else (v, [g[::-1] for g in q], s[2])


def stretcher(K, C, x, y, yaw, z, r):
    """field stretcher on the floor: two poles, canvas, four iron feet, a grey blanket thrown back"""
    f = Fr((x, y), yaw, z); q = S.ccw([f.at(a, b) for a, b in ((-46, -12), (46, -12), (46, 12), (-46, 12))])
    if C.may_dress(q, 30, z + 1): return False
    for g in (-1, 1): K.add('trim', f.roll(-45, 45, g * 10.6, 6.6, 1.15, DARK, WOOD, 8), *[f.bx(s, g * 10.6, 0, 1.6, 2.2, 5.8, 'iron', '') for s in (-31, 31)])
    K.add('trim', *[f.bx(s, 0, 3.6, 1.2, 21, 1.2, 'iron', '') for s in (-31, 31)], cloth(f, -36, 36, -10.6, 10.6, 7.6, 'canvas', 0, 4, 1.0), cloth(f, -6, 38, -11.6, 11.8, 9.0, 'sack', 4.6, 5, r), cloth(f, 2, 14, -11.8, 12.2, 10.6, 'sack2', 5.6, 2, r + 2)); C.reserve(q, 'stretcher'); C._count('town/stretchers'); return True


def pulpit(K, C, z):
    """eight-sided pulpit of dark oak on a foot, steps on its west side, sounding board above; in the corner beside the chancel arch"""
    c = (250.0, 463.0); p = S.ngon(c, 22, 8)
    if C.may_dress(S.rect((236, 463), (74, 46)), 100, z + 1): C.note('church: no room for the pulpit'); return
    ring = lambda r, h, a=math.pi / 8: [(c[0] + r * math.cos(a + math.pi * k / 4), c[1] + r * math.sin(a + math.pi * k / 4), z + h) for k in range(8)]
    lay = lambda rows, m, cap=None: K.add('detail', T.loft([ring(r, h) for r, h in rows], [m] * 8, (m, cap or m)))
    lay([(11, 0), (11, 4), (7, 7)], TRIM); lay([(6, 6), (5.4, 26), (12, 34), (19, 38)], DARK); lay([(22, 38), (22, 41.5)], DARK); lay([(19.4, 41.5), (19.4, 74)], WOOD, 'soot'); lay([(21, 74), (23, 76), (23, 78.4), (21, 78.4)], DARK, WOOD)
    for k in range(8):                                                     # a raised panel on every side, a post at every edge
        a, b = ring(19.4, 0)[k][:2], ring(19.4, 0)[(k + 1) % 8][:2]; e = Side(a, b, z); K.add('trim', field(e, 2.4, e.L - 2.4, 45, 70.5, 0, WOOD)); q = ring(20.4, 0)[k][:2]; K.add('trim', S.prism(S.ngon(q, 1.5, 6), z + 41.5, z + 74, DARK))
    K.add('detail', T.loft([ring(26, 142), ring(27.5, 145), ring(27.5, 149), ring(10, 158), ring(3, 164)], [DARK] * 8, (WOOD, DARK)), S.prism(S.ngon(c, 2.4, 6), z + 164, z + 168, DARK), S.prism(S.ngon(c, .8, 6), z + 168, z + CEIL - 1, 'iron'))
    for k in range(5):                                                     # steps with a rail along the room side
        x = 199 + k * 7.0; K.add('detail', S.prism(S.rect((x + 3.6, 463), (8.4, 22)), z, z + 7.4 * (k + 1), WOOD, DARK))
    for y in (451.2, 474.8): f = Fr((c[0], y), 0, z); K.add('trim', f.bar(199 - c[0], 40, 232 - c[0], 74, 3, 1, DARK, -1, ''), *[f.box(x - 1 - c[0], x + 1 - c[0], -1, 1, 0, 39 + (x - 199) * 1.03, DARK, '') for x in (200, 215)])
    C.solid(p, z, z + 78, 'pulpit', 'detail'); C.solid(S.rect((217, 463), (36, 26)), z, z + 37, 'pulpit steps', 'detail'); C.solid(S.ngon(c, 27, 8), z + 142, z + 164, 'sounding board', 'detail'); C._count('town/pulpit')


SEG = {'0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '5': 'afgcd', '6': 'afgedc', '7': 'abc', '8': 'abcdefg', '9': 'abfgcd'}


def hymns(K, e, s, z0):
    """the board with the numbers of the last service"""
    K.add('trim', e.box(s - 15, s + 15, 0, 1.6, z0, z0 + 46, DARK, 'b'), e.box(s - 16.6, s + 16.6, 0, 2.6, z0 + 46, z0 + 49, WOOD, 'b'), e.box(s - 16.6, s + 16.6, 0, 2.6, z0 - 2, z0, WOOD, 'b'), e.plate([(s - 15, z0 + 49), (s + 15, z0 + 49), (s, z0 + 58)], 0, 1.8, WOOD))
    for j, t in enumerate(('341', '16', '528', '293')):
        y = z0 + 36 - j * 11; K.add('trim', e.box(s - 13, s + 13, 1.6, 2.4, y - 2, y - 1, WOOD, 'b'))
        for k, d in enumerate(t):
            x = s + (k - (len(t) - 1) / 2) * 7.4; K.add('trim', e.box(x - 3.1, x + 3.1, 1.6, 2.0, y - 1, y + 8, 'white', 'btulr')); w = 1.7
            for g in SEG[d]:
                a = dict(a=(-w, 6.6, w, 7.4), g=(-w, 3.1, w, 3.9), d=(-w, -.4, w, .4), f=(-w - .4, 3.4, -w + .4, 7.2), b=(w - .4, 3.4, w + .4, 7.2), e=(-w - .4, -.2, -w + .4, 3.6), c=(w - .4, -.2, w + .4, 3.6))[g]
                K.add('trim', e.box(x + a[0], x + a[2], 2.0, 2.2, y + a[1], y + a[3], 'soot', 'btulr'))


def things(C, K, z, r):
    """what the medics brought and what stood here; own models first, stock ones second"""
    import room_sets as Q
    if not I.ready(C): return
    n = [0]
    def own(name, x, y, face, scale=1.0, h=0.0, solid=True, room=None):
        """x, y = middle of its back; face = where its front looks"""
        q = I._OWN[name]; a = math.radians(face); w, d = max(-q['lo'][0], q['hi'][0]) * scale, q['hi'][1] * scale; u, v = (math.sin(a), -math.cos(a)), (math.cos(a), math.sin(a)); p = S.ccw([(x + u[0] * s + v[0] * t, y + u[1] * s + v[1] * t) for s, t in ((-w, .5), (w, .5), (w, d), (-w, d))])
        t = None if h else C.may_dress(p, (room or q['hi'][2]) * scale, z + 1)
        if t: C.note('church: no room for the %s at %d %d (%s)' % (name, x, y, t)); return False
        C.prop(q['model'], (x, y, z + h), (face - 90) % 360, scale, 'church/%s%d' % (name, n[0]), '6' if solid else '0'); n[0] += 1; C._count('town/church things')
        if solid: C.solid(p, z + h, z + h + q['hi'][2] * scale, 'church ' + name, 'detail')
        return True
    def put(name, x, y, h=0.0, yaw=0.0, scale=1.0):
        lo, hi, _ = Q.facts()[name]; a = math.radians(yaw); mx, my = (lo[0] + hi[0]) / 2 * scale, (lo[1] + hi[1]) / 2 * scale; C.prop('models/%s.vmdl' % Q.PROPS[name][0], (x - mx * math.cos(a) + my * math.sin(a), y - mx * math.sin(a) - my * math.cos(a), z + h - lo[2] * scale), yaw, scale, 'church/%s%d' % (name, n[0]), '0', disableshadows='1'); n[0] += 1; C._count('town/church things')
    if own('stove', -160, 866, -90): K.add('trim', S.prism(S.ngon((-160, 858), 4.2, 10), z + 84, z + CEIL, 'iron'), S.prism(S.ngon((-160, 858), 6.4, 10), z + CEIL - 4, z + CEIL, 'iron'), S.prism(S.rect((-160, 842), (58, 52)), z + .6, z + 1.8, 'gutter')); put('basket', -122, 854, 0, 20, .5)
    for x in (100.0, 220.0): own('sackpile', x, 867, -90, .62) and own('sackpile', x + 2, 866, -90, .56, 12.0)      # up to the sill: 24 under a window at 44
    for x, w in ((48.0, 'sack'), (160.0, 'canvas')):
        if own('cot', x, 866, -90): put('lantern' if x < 100 else 'bucket', x + 26, 852, 0, 30); K.add('trim', cloth(Fr((x, 806), 90, z), -21, 22, -18.6, 18.8, 21.2, w, 6.0, 5, x))
    own('medcab', -4, 866, -90) and put('bucket', 14, 822, 0, 40)
    put('crate_s', 262, 782, 0, 8); put('bottle1', 258, 780, 22, 0); put('bottle2', 265, 785, 22, 0); put('papers', 262, 846, 0, 40)
    put('lantern', 306, 780, 0, 10)


def build(C, i, b, p, z, h, by):
    K, G = Kit(C, 'town/church_in'), Kit(C, 'town/church_win'); W = inner(C, i, p, z, by); r = C.rng('church/inside'); fl = z + 1; k = 0
    for e, ops in W:
        free = lambda s, w, z0, z1: 0 < s - w and s + w < e.L and all(abs(s - o[0]) > w + o[1] / 2 + (6 if o[4] == 'tall' else 8) or o[2] > z1 or o[3] < z0 for o in ops)
        dado(K, e, ops); c = [e.box(s0 - (3 if s0 <= 0 else 0), s1 + (3 if s1 >= e.L else 0), 0, d, h0, h1, TRIM, 'b') for d, h0, h1 in ((3.4, 288.5, 292), (6.0, 292, CEIL)) for s0, s1 in S.spans(e.L, [(o[0], o[1] + 13) for o in ops if o[4] == 'tall' and h0 < 290])]; K.add('trim', *c)
        for s, w, lo, hi, kind in ops:
            if kind == 'tall': tall(G, e, s, w, lo, hi, k); k += 1
            else:                                                          # stone round doors and low windows, the lintel a flat arch of five
                m = 9.0 if lo < 0 else 7.0; g = 4.4 if lo > 0 else 0.0; y0 = 0 if lo < 0 else lo - 7
                for q in (-1, 1): K.add('trim', e.box(*sorted((s + q * (w / 2 + g), s + q * (w / 2 + g + m))), 0, 3.0, y0, hi + g, TRIM, 'b' if lo < 0 else 'b'))
                if lo < 0: dp = -24.4 if abs(e.a[0] + 198) < 1 and abs(e.b[0] + 198) < 1 else -12.2; K.add('trim', *[e.box(*sorted((s + q * (w / 2 - 1.4), s + q * (w / 2 + .3))), dp, .4, 0, hi, TRIM, 'u') for q in (-1, 1)], e.box(s - w / 2, s + w / 2, dp, .4, hi - 1.4, hi + .3, TRIM, ''))      # lined with stone through the wall
                L = w / 2 + g + m; K.add('trim', *[e.plate([(s - L + 2 * L * (j + .012) / 5, hi + g), (s - L + 2 * L * (j + .988) / 5, hi + g), (s - (L + 3) + 2 * (L + 3) * (j + .988) / 5, hi + g + 13 + 3 * (j == 2)), (s - (L + 3) + 2 * (L + 3) * (j + .012) / 5, hi + g + 13 + 3 * (j == 2))], 0, 3.2 + .9 * (j == 2), TRIM) for j in range(5)])
        if abs(e.u[0]) > .99 and e.L > 300:
            for x in STAND:
                s = (x - e.a[0]) / e.u[0]
                if free(s, 10, 0, 284): pilaster(K, e, s, 288.5)
        if e.L > 60:
            for s in (10.4, e.L - 10.4):
                if free(s, 10.2, 0, 284) and e.L > 150: pilaster(K, e, s, 288.5)
        if e.L < 90 and abs(e.u[1]) > .99 and (e.a[1] + e.b[1]) / 2 > 700: hymns(K, e, e.L / 2, 66)
    for q in S.convex_parts(S.grow(p, -12.0)): K.add('trim', S.prism(q, z + CEIL - .6, z + CEIL + .6, 'boards', None, 'boards'))
    for x in BEAMS + (322.0, 362.0, 402.0):
        f = Fr((x, 650.0), 90, z); L = 218.0 if x < 290 else 138.0; K.add('trim', f.bx(0, 0, CEIL - 10, 2 * L, 9, 10, DARK, 't'), f.bx(0, 0, CEIL - 11.2, 2 * L, 6, 1.2, DARK, 't'))
    chancel(K, C, z); pulpit(K, C, fl)
    n = sum(pew(K, C, x, y, l, fl, r) for x, y, l in ((-112, 535, 124), (-54, 535, 124), (-112, 755, 112), (-54, 755, 112), (4, 755, 112)))
    s = sum(stretcher(K, C, x, y, a, fl, a * .1 + x) for x, y, a in ((352, 764, 3), (206, 758, -4))); things(C, K, fl, r); C.note('church: %d pews, %d stretchers, %d leaded windows' % (n, s, k)); K.write({'world': 'arch', 'detail': 'pews', 'trim': 'work'}); G.write()
