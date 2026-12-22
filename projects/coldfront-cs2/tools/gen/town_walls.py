"""town_walls.py: the 165 walls of mg_coldfront, the posts across roads and what stands on the edge of the map.

  walls(C)   every wall of the layout: STYLE says by a word in its note how it looks; the solid core keeps the design's height and thickness
  edge(C)    base walls, mesh fences, pasture fences behind the play line
  posts(C)   bollards, steel hedgehogs, rail posts
A wall is one mesh a layer ('wall/<id>/0' = its core). Copings, piers, hedges and wire are trim: seen, never touched. AI-generated (Claude) for skink52."""
import math, re
import shapes as S
import town_parts as T
from town_parts import Kit
from town_cover import Fr, hedgehog, tri

# word in the note: (look, core material, extra)
STYLE = (('border wall|breached', 'border', 'slabs'), ('town wall', 'stone', 'rubble'), ('fountain', 'basin', 'ashlar'), ('curb', 'plain', 'sill'),
    ('slalom', 'slalom', 'concrete'), ('sandbag', 'bags', 'sack'), ('quay|parapet|bridge', 'stone', 'ashlar'), ('grid', 'grid', 'iron'), ('pit rim', 'plain', 'concrete'),
    ('earth bank', 'bank', 'rubble'), ('concrete panel|panel|mesh and concrete', 'panel', 'slabs'), ('estate', 'brick', 'brick_r'), ('garden|orchard|brick|yard wall', 'brick',
        None), ('silage|turnip|ballast|berm', 'mound', None), ('cemetery|terrace', 'stone', 'rubble'), ('fence posts|log wall', 'logs', 'log'),
    ('dock', 'plain', 'concrete'), ('', 'auto', None))


def sweep(pts, z, sec, mats):
    """section [(d to the left, height)] moved along a line; z = height it counts from at each point. Counter-clockwise seen from the end of the line"""
    n = len(pts); off = {d: S.offsets(pts, abs(d) or 1e-6)[0 if d >= 0 else 1] for d, _ in sec}; m = mats if isinstance(mats, list) else [mats] * len(sec)
    return T.loft([[(*off[d][i], z[i] + h) for d, h in sec] for i in range(n)], m, (m[0], m[0]))


def run(line, a, b, C, t, step=128.0):
    """points of a stretch of wall with the ground under them: (points, ground at the middle, lowest ground across, lengths)"""
    s = S.stations(line, a, b, step); pts = [S.at_s(line, q) for q in s]; A, B = S.offsets(pts, t / 2); g = [C.surf(*q) for q in pts]
    return pts, g, [min(C.surf(*u), C.surf(*v), w) for u, v, w in zip(A, B, g)], s


def along(line, a, b, step):
    """(point, yaw) every `step` along a stretch, first and last at its ends"""
    n = max(1, round((b - a) / step)); q = [a + (b - a) * k / n for k in range(n + 1)]
    for s in q: u, v = S.at_s(line, max(a, s - 2)), S.at_s(line, min(b, s + 2)); yield S.at_s(line, s), math.degrees(math.atan2(v[1] - u[1], v[0] - u[0])), s


def wall_run(C, key, line, h, t, look, mat, gaps=(), layer=None, tag=None, wire=False):
    """a wall that follows the ground, in stretches between its gaps [(x, y, width)]"""
    line = [q[:2] for q in line]; L = S.cum(line)[-1]; layer = layer or ('world' if h >= 110 else 'detail'); r = C.rng('town/' + key)
    ns = S.spans(L, [(S.arc(line, g)[0], g[2]) for g in gaps]); d0 = Fr(line[0], math.degrees(math.atan2(line[1][1] - line[0][1], line[1][0] - line[0][0])), 0).u
    K = Kit(C, key, d0)
    for a, b in ns:
        pts, g, lo, _ = run(line, a, b, C, t); w = t / 2
        for i, p in enumerate(S.ribbon_parts(pts, t)): C.solid(p, min(lo[i], lo[i + 1]) - 24, min(g[i], g[i + 1]) + h, tag or key, 'world' if layer == 'world' else 'detail')
        if look == 'bags': sacks(K, C, line, a, b, h, t, r); continue
        if look == 'mound':
            K.add(layer, sweep(pts, g, [(w, -20), (w * .98, h * .35), (w * .7, h * .8), (w * .25, h), (-w * .25, h), (-w * .7, h * .8), (-w * .98, h * .35), (-w, -20)], mat))
            C.mesh(S.ribbon(pts, t, [q - 20 for q in lo], [q + h for q in g], 'clip'), 'clip', key + '/clip'); continue
        if look == 'logs': logs(K, C, line, a, b, h, t, r, layer); C.mesh(S.ribbon(pts, t, [q - 20 for q in lo], [q + h for q in g], 'clip'), 'clip', key + '/clip'); continue
        if look == 'grid':
            K.add(layer, *[sweep(pts, g, [(w, z), (w, z + 7), (-w, z + 7), (-w, z)], 'iron') for z in (8, h - 7)])
            K.add(layer, *[Fr(q, y, C.surf(*q)).bx(0, 0, -20, 4, 4, h + 18, 'iron') for q, y, s in along(line, a, b, 11)])
            C.mesh(S.ribbon(pts, t, [q - 20 for q in lo], [q + h for q in g], 'clip'), 'clip', key + '/clip'); continue
        K.add(layer, S.ribbon(pts, t, [q - 24 for q in lo], [q + h for q in g], mat, None))
        if look == 'plain': continue
        if look == 'border':                                            # segments with a pipe on top, joints every 60
            q = w + 7; K.add('trim', sweep(pts, g, [(q * math.cos(x), h - 5 + 11 * math.sin(x)) for x in [math.pi * k / 4 for k in range(8)]], 'concrete'))
            [K.add('trim', *[Fr(c, y, C.surf(*c)).bx(0, e * (w + .15), -16, 1.3, .5, h + 10, 'soot', 'tu') for e in (-1, 1)]) for c, y, s in along(line, a, b, 60)]
        elif look == 'slalom':
            K.add('trim', sweep(pts, g, [(w + 14, -8), (w + 14, 7), (-w - 14, 7), (-w - 14, -8)], 'concrete'),
                sweep(pts, g, [(w + .6, h - 34), (w + .6, h - 22), (-w - .6, h - 22), (-w - .6, h - 34)], 'red'),
                sweep(pts, g, [(w + .6, h - 22), (w + .6, h - 10), (-w - .6, h - 10), (-w - .6, h - 22)], 'white'))
        elif look == 'panel':
            K.add('trim', sweep(pts, g, [(w + 1.5, h - 4), (w + 1.5, h + 3), (-w - 1.5, h + 3), (-w - 1.5, h - 4)], 'concrete'))
            [K.add('trim', Fr(c, y, C.surf(*c)).bx(0, 0, -20, 12, t + 7, h + 26, 'concrete', 'u')) for c, y, s in along(line, a, b, 100)]
        elif look == 'bank':
            hedge(K, C, line, a, b, h, t, r)
            K.add('trim', sweep(pts, g, [(w + 2.5, h - 7), (w + 2.5, h + 2), (-w - 2.5, h + 2), (-w - 2.5, h - 7)], ['rubble', 'earth', 'rubble', 'rubble']))
        else:
            cope = 'sill' if look != 'brick' or r.random() < .5 else 'r_brown'
            K.add('trim', sweep(pts, g, [(w + 3, h - 1), (w + 3, h + 3), (0, h + 7), (-w - 3, h + 3), (-w - 3, h - 1)], cope),
                sweep(pts, g, [(w + 2.5, -20), (w + 2.5, 12), (-w - 2.5, 12), (-w - 2.5, -20)], 'plinth' if look != 'basin' else 'sill'))
            if look == 'brick' or h > 150:
                for c, y, s in along(line, a + 9, b - 9, 124) if b - a > 60 else ():
                    f = Fr(c, y, C.surf(*c)); K.add('trim', f.bx(0, 0, -20, 20, t + 8, h + 27, mat, 'ut'), f.bx(0, 0, h + 7, 25, t + 13, 4, cope))
        if wire: wire_top(K, C, line, a, b, h)
    K.write({layer: '0'})
    return K


def sacks(K, C, line, a, b, h, t, r):
    n = max(3, round(h / 11.0)); e = h / n
    for i in range(n):
        w = t * (1 - .3 * i / n); m = max(1, round((b - a) / 30)); p = (b - a) / m
        for k in range(m):
            s = a + p * (k + .5) + (p * .4 if i % 2 else 0)
            if s > b - p * .3: continue
            c, u, v = S.at_s(line, s), S.at_s(line, max(a, s - 6)), S.at_s(line, min(b, s + 6)); f = Fr(c, math.degrees(math.atan2(v[1] - u[1], v[0] - u[0])), C.surf(*c))
            K.add('detail', f.bag(0, 0, i * e - (0 if i else 6), p * 1.12, w, e * 1.18 + (0 if i else 6), 'sack', r))


def logs(K, C, line, a, b, h, t, r, layer):
    n = max(1, int((b - a) / 170)); q = 10.5; m = int(t / (2 * q)); rows = max(1, int((h - 2 * q) / (1.75 * q)) + 1); dz = (h - 2 * q) / max(1, rows - 1)
    for k in range(n):
        s0, s1 = a + (b - a) * k / n, a + (b - a) * (k + 1) / n; A, B = S.at_s(line, s0), S.at_s(line, s1)
        f = Fr(S.centre([A, B]), math.degrees(math.atan2(B[1] - A[1], B[0] - A[0])), min(C.surf(*A), C.surf(*B), C.surf(*S.centre([A, B])))); l = math.dist(A, B) / 2
        for i in range(rows):
            for j in range(m - i % 2 if m > 1 else 1):
                K.add(layer, f.roll(-l + r.uniform(0, 7), l - r.uniform(0, 7), (j - ((m - i % 2 if m > 1 else 1) - 1) / 2) * t / m, q + i * dz, q * r.uniform(.92, 1),
                    'log', 'planks', 7))


def hedge(K, C, line, a, b, h, t, r):
    """thorn hedge on a bank: uneven and thin, seen only"""
    s = S.stations(line, a, b, 52.0); pts = [S.at_s(line, q) for q in s]; A, B = S.offsets(pts, 1.0); v = []; n = len(pts)
    for i, (p, u) in enumerate(zip(pts, A)):
        d = (u[0] - p[0], u[1] - p[1]); z = C.surf(*p) + h; w = t * r.uniform(.3, .46); e = r.uniform(26, 40) * (.6 if i in (0, n - 1) else 1)
        v.append([(p[0] + d[0] * x, p[1] + d[1] * x, z + y) for x, y in ((w * .7, -1), (w, e * .4), (w * .5, e), (-w * .5, e * .95), (-w, e * .4), (-w * .7, -1))])
    f, V = [], [q for g in v for q in g]
    for k in range(n - 1):
        for i in range(6): j = (i + 1) % 6; p, q, x, y = k * 6 + i, k * 6 + j, (k + 1) * 6 + j, (k + 1) * 6 + i; f += [[p, q, x], [p, x, y]]
    f += [[5, 4, 3, 2, 1, 0], [(n - 1) * 6 + i for i in range(6)]]; s = (V, f, ['hedge'] * len(f)); K.add('trim', s if T.P.volume(s) > 0 else (V, [q[::-1] for q in f], s[2]))


def wire_top(K, C, line, a, b, h):
    """posts leaning out with three wires"""
    q = [(c, y, C.surf(*c)) for c, y, s in along(line, a, b, 118)]; K.add('trim', *[Fr(c, y, z).bx(0, 0, h - 4, 4, 4, 34, 'iron', 'u') for c, y, z in q])
    for (c, _, z), (d, _, x) in zip(q, q[1:]):
        L = math.dist(c, d); f = Fr(c, math.degrees(math.atan2(d[1] - c[1], d[0] - c[0])), 0)
        for e in (8, 18, 28):
            v = [f.P(s, k, y + h + e + w) for s, y in ((0, z), (L, x)) for k, w in ((-.5, 0), (.5, 0), (0, .9))]
            K.add('trim', (v, [[0, 3, 4, 1], [1, 4, 5, 2], [2, 5, 3, 0]], ['iron'] * 3))


def mesh_fence(K, C, line, a, b, h, key, tag, rails=2):
    """posts, rails and wire mesh; one thin solid for shells and men"""
    pts, g, lo, _ = run(line, a, b, C, 6, 150.0); q = list(along(line, a, b, 118))
    K.add('detail', *[Fr(c, y, C.surf(*c)).bx(0, 0, -16, 5, 5, h + 18, 'gutter' if rails == 2 else 'planks') for c, y, _ in q])
    if rails == 2:
        K.add('trim', *[sweep(pts, g, [(1.5, z), (1.5, z + 3), (-1.5, z + 3), (-1.5, z)], 'gutter') for z in (4, h - 5)])
        v = [(*p, z + e) for p, z in zip(pts, g) for e in (4, h - 3)]; n = len(pts); f = [[2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1] for i in range(n - 1)]
        K.add('deco', (v, f, ['mesh'] * len(f)), (v, [k[::-1] for k in f], ['mesh'] * len(f)))
    else: K.add('detail', *[sweep(pts, g, [(4, z), (4, z + 8), (1, z + 8), (1, z)], 'planks') for z in (h * .36, h * .74)])
    for i, p in enumerate(S.ribbon_parts(pts, 6)): C.solid(p, min(lo[i], lo[i + 1]) - 16, min(g[i], g[i + 1]) + h, tag, 'detail')
    C.mesh(S.ribbon(pts, 6, [z - 16 for z in lo], [z + h for z in g], 'clip'), 'clip', key + '/clip')


def style(C, w):
    n = w.get('note', ''); look, mat = next((a, b) for k, a, b in STYLE if re.search(k, n)); c = S.centre([q[:2] for q in w['line']]); west = c[0] < 0
    if look == 'auto': look, mat = ('panel', 'slabs') if w['h'] > 200 else ('stone', 'ashlar') if w['t'] > 40 else ('brick', None) if west else ('panel', 'slabs')
    if mat is None:
        mat = next((m for k, m in (('silage', 'canvas'), ('turnip', 'straw'), ('ballast', 'debris'), ('berm', 'earth')) if k in n),
            'brick_r' if west or C.rng('town/style/' + w['id']).random() < .4 else 'brick_w')
    return look, mat


def walls(C):
    for w in C.d['walls']:
        look, mat = style(C, w); wall_run(C, 'wall/' + w['id'], w['line'], float(w['h']), float(w['t']), look, mat, w.get('gaps', ()), tag=w['id'], wire=w['h'] > 200)


def edge(C):
    """what stands on the play line, 14 u behind it"""
    out = 1 if S.area(C.d['boundary']) > 0 else -1
    for i, e in enumerate(C.d['edge']):
        a, b, n = e['a'], e['b'], e['looks']; L = math.dist(a, b); v = ((b[1] - a[1]) / L * out, -(b[0] - a[0]) / L * out); m = re.search(r'(wall|fence|slabs)[^,]*?,? ?(\d+) u', n)
        if not m and 'fence' not in n: continue
        h = float(m[2]) if m else 150.0; t = 24.0 if h > 200 else 12.0; o = 14 + t / 2; ln = [(q[0] + v[0] * o, q[1] + v[1] * o) for q in (a, b)]; key = 'edge/%d' % i
        if 'wall' in n.split('fence')[0] and 'wall' in n:
            wall_run(C, key, ln, h, t, 'panel' if h > 200 else 'stone', 'slabs' if h > 200 else 'rubble', layer='world' if h > 200 else 'detail', tag='edge', wire=h > 200)
            continue
        K = Kit(C, key, Fr(ln[0], math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), 0).u); mesh_fence(K, C, ln, 0, L, h, key, 'edge', 1 if 'pasture' in n else 2)
        if 'double' in n:
            far = [(q[0] + v[0] * 70, q[1] + v[1] * 70) for q in ln]; pts, g, _, _ = run(far, 0, L, C, 6, 150.0); q = [(*p, z + k) for p, z in zip(pts, g) for k in (4, h - 3)]
            f = [[2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1] for k in range(len(pts) - 1)]; K.add('deco', (q, f, ['mesh'] * len(f)), (q, [k[::-1] for k in f], ['mesh'] * len(f)))
            K.add('trim', *[Fr(c, y, C.surf(*c)).bx(0, 0, -16, 5, 5, h + 16, 'gutter') for c, y, _ in along(far, 0, L, 118)])
        if 'sign' in n:
            K.add('trim', *[x for c, y, _ in along(ln, 100, L - 100, 420) for f in [Fr(c, y, C.surf(*c))] for x in (f.bx(0, 0, 84, 26, 7, 20, 'yellow'),
                f.bx(0, 0, 92, 18, 7.6, 4, 'soot'))] if L > 320 else [])
        K.write()


def posts(C):
    for o in C.d['bollards']:
        hog = 'hog' in o['id']; rail = 'rail' in o.get('note', ''); w = 48.0 if hog else 24.0; K = Kit(C, 'post/' + o['id'])
        for k, q in enumerate(C.core.resample(o['line'], o['gap'])[0]):
            q = (float(q[0]), float(q[1])); z = C.surf(*q); p = S.rect(q, (w, w), 45 if hog else 0); C.solid(p, z - 12, z + 48, o['id'], 'detail')
            C.mesh(S.prism(p, z - 12, z + 48, 'clip'), 'clip', 'post/%s/%d' % (o['id'], k)); f = Fr(q, 45.0 * (k % 2) if hog else 0.0, z)
            if hog: hedgehog(K, f, 56, 62)
            elif rail: K.add('detail', f.bx(0, 0, -20, 20, 20, 28, 'concrete'), f.bx(0, 0, 8, 13, 5, 44, 'iron'), f.bx(0, 0, 8, 4, 13, 44, 'iron'))
            else: K.add('detail', T.loft([[(*c, z + y) for c in S.ngon(q, x, 8)] for y, x in ((-16, 12), (40, 10), (48, 6))], ['ashlar'] * 8, ('ashlar', 'ashlar')))
        K.write()
