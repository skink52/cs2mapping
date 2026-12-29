"""town_walls.py: the 165 walls of mg_coldfront, the posts across roads and what stands on the edge of the map.

  walls(C)   every wall of the layout: STYLE says by a word in its note how it looks; the solid core keeps the design's height and thickness
  edge(C)    base walls, mesh fences, pasture fences behind the play line
  posts(C)   bollards, steel hedgehogs, rail posts
A wall is one mesh a layer ('wall/<id>/0' = its core). Copings, piers, hedges and wire are trim: seen, never touched. AI-generated (Claude) for skink52."""
import math, re
import shapes as S
import town_parts as T
import town_yard as Y
import props_out as P_OUT
import ground_look as LK
from town_parts import Kit
from town_cover import Fr, hedgehog, tri

# word in the note: (look, core material, extra)
STYLE = (('border wall|breached', 'border', 'slabs'), ('town wall', 'stone', 'rubble'), ('fountain', 'basin', 'ashlar'), ('curb', 'plain', 'sill'),
    ('slalom', 'slalom', 'concrete'), ('sandbag', 'bags', 'sack'), ('quay|parapet|bridge', 'stone', 'ashlar'), ('grid', 'grid', 'iron'), ('pit rim', 'plain', 'concrete'),
    ('earth bank', 'bank', 'rubble'), ('concrete panel|panel|mesh and concrete|silage wall', 'panel', 'slabs'), ('estate', 'brick', 'brick_r'), ('garden|orchard|brick|yard wall', 'brick',
        None), ('silage|turnip|ballast|berm', 'mound', None), ('cemetery|terrace', 'stone', 'rubble'), ('fence posts|log wall', 'logs', 'log'),
    ('dock', 'plain', 'concrete'), ('', 'auto', None))


def past(pts, e):
    """the line with both ends moved out by e"""
    out = [tuple(q[:2]) for q in pts]
    for i, j in ((0, 1), (-1, -2)): L = math.dist(out[i], out[j]) or 1.0; out[i] = tuple(out[i][k] + (out[i][k] - out[j][k]) * e / L for k in (0, 1))
    return out


def sweep(pts, z, sec, mats, end=0.0):
    """section [(d to the left, height)] moved along a line; z = height it counts from at each point. Counter-clockwise seen from the end of the line.
    end = how far it reaches past both ends: a trim must not end in the plane of its wall's end, or the two faces flicker"""
    pts = past(pts, end) if end else pts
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
    K = Kit(C, key, d0, 50.0 if look in ('bags', 'logs', 'mound', 'bank') else None); old_bank = look == 'bank' and t >= 40 and LK.SNOW and C.look == 'full' and P_OUT.ready(C)
    if not ns and L > t:                                                # an opening as wide as the wall: the stones at the foot of it stay, 3 u over the ground, nothing to trip over
        pts, g, lo, _ = run(line, 0, L, C, t); layer = 'detail'; K.add(layer, S.ribbon(pts, t, [q - 24 for q in lo], [q + 3 for q in g], mat, None))
    for a, b in ns:
        pts, g, lo, _ = run(line, a, b, C, t); w = t / 2
        for i, p in enumerate(S.ribbon_parts(pts, t)): C.solid(p, min(lo[i], lo[i + 1]) - 24, min(g[i], g[i + 1]) + h, tag or key, 'world' if layer == 'world' else 'detail')
        if look == 'bags':
            if not P_OUT.bagline(C, key, line, a, b, h, t): sacks(K, C, line, a, b, h, t, r); continue
            if t > 34: P_OUT.bank(C, '%s_%d' % (key, int(a)), pts, w, h - 36) or K.add('detail', sweep(pts, g, [(w, -20), (w * .99, 8), (w * .86, h - 40), (w * .7, h - 31), (-w * .7, h - 31), (-w * .86, h - 40), (-w * .99, 8), (-w, -20)], 'earth'))          # the bank under them
            C.mesh(S.ribbon(pts, t, [q - 20 for q in lo], [q + h for q in g], 'clip'), 'clip', key + '/clip'); continue
        if look == 'mound' and mat == 'straw' and LK.SNOW and P_OUT.ready(C):                       # bales of straw as models instead of a smooth heap with a straw picture
            for i, (f, l, up, d) in enumerate(P_OUT.frames(C, line, a, b, 150.0)): P_OUT.Slot(C, f, '%s/bales%d_%d' % (key, int(a), i)).tile('bales', l - 2, t, h + up, turn=180 * (i % 2), most=1, tiers=1)
            C.mesh(S.ribbon(pts, t, [q - 20 for q in lo], [q + h for q in g], 'clip'), 'clip', key + '/clip'); continue
        if look == 'mound':
            K.add(layer, sweep(pts, g, [(w, -20), (w * .98, h * .35), (w * .7, h * .8), (w * .25, h), (-w * .25, h), (-w * .7, h * .8), (-w * .98, h * .35), (-w, -20)], mat))
            C.mesh(S.ribbon(pts, t, [q - 20 for q in lo], [q + h for q in g], 'clip'), 'clip', key + '/clip'); continue
        if look == 'logs': P_OUT.loglines(C, key, line, a, b, h, t) or logs(K, C, line, a, b, h, t, r, layer, tag); C.mesh(S.ribbon(pts, t, [q - 20 for q in lo], [q + h for q in g], 'clip'), 'clip', key + '/clip'); continue
        if look == 'grid':
            K.add(layer, *[sweep(pts, g, [(w, z), (w, z + 7), (-w, z + 7), (-w, z)], 'iron') for z in (8, h - 7)])
            K.add(layer, *[Fr(q, y, C.surf(*q)).bx(0, 0, -20, 4, 4, h + 18, 'iron') for q, y, s in along(line, a, b, 11)])
            C.mesh(S.ribbon(pts, t, [q - 20 for q in lo], [q + h for q in g], 'clip'), 'clip', key + '/clip'); continue
        cut = P_OUT.panels(C, K, key, line, a, b, h, t, look == 'slalom') if look in ('panel', 'slalom') else None
        if cut is not None:                                             # real panels: of the wall itself only a thin core stays, inside them
            K.add(layer, S.ribbon(pts, t * .24, [q - 24 for q in lo], [q + h - cut for q in g], mat, None)); C.mesh(S.ribbon(pts, t, [q - 20 for q in lo], [q + h for q in g], 'clip'), 'clip', key + '/clip')
            if wire and not P_OUT.barbs(C, key, line, a, b, h): wire_top(K, C, line, a, b, h)
            continue
        if look == 'border': segments(K, C, line, a, b, h, t, layer, mat)
        else: K.add(layer, S.ribbon(pts, t, [q - 24 for q in lo], [q + h for q in g], mat, 'earth' if old_bank else None))      # earth: no snow cap of its own, walls_extra.turf lies over it
        if look == 'plain' or old_bank: continue
        if look == 'border':                                            # the pipe on top of the segments
            q = w + 7; K.add('trim', sweep(pts, g, [(q * math.cos(x), h - 5 + 11 * math.sin(x)) for x in [math.pi * k / 4 for k in range(8)]], 'concrete', .8))
        elif look == 'slalom':
            K.add('trim', sweep(pts, g, [(w + 14, -8), (w + 14, 7), (-w - 14, 7), (-w - 14, -8)], 'concrete', 1.6),
                sweep(pts, g, [(w + .6, h - 34), (w + .6, h - 22), (-w - .6, h - 22), (-w - .6, h - 34)], 'red', .6),
                sweep(pts, g, [(w + .6, h - 22), (w + .6, h - 10), (-w - .6, h - 10), (-w - .6, h - 22)], 'white', .6))
        elif look == 'panel':
            K.add('trim', sweep(pts, g, [(w + 1.5, h - 4), (w + 1.5, h + 3), (-w - 1.5, h + 3), (-w - 1.5, h - 4)], 'concrete', 1.5))
            [K.add('trim', Fr(c, y, C.surf(*c)).bx(0, 0, -20, 12, t + 7, h + 26, 'concrete', 'u')) for c, y, s in along(line, a, b, 100)]
        elif look == 'bank':
            hedge(K, C, line, a, b, h, t, r)
            K.add('trim', sweep(pts, g, [(w + 2.5, h - 7), (w + 2.5, h + 2), (-w - 2.5, h + 2), (-w - 2.5, h - 7)], ['rubble', 'earth', 'rubble', 'rubble'], 1.5))
        else:
            cope = 'sill' if look != 'brick' or r.random() < .5 else 'r_brown'
            K.add('trim', sweep(pts, g, [(w + 3, h - 1), (w + 3, h + 3), (0, h + 7), (-w - 3, h + 3), (-w - 3, h - 1)], cope, 2.4),
                sweep(pts, g, [(w + 2.5, -20), (w + 2.5, 12), (-w - 2.5, 12), (-w - 2.5, -20)], 'plinth' if look != 'basin' else 'sill', 1.2))
            if look == 'brick' or h > 150:
                for c, y, s in along(line, a + 9, b - 9, 124) if b - a > 60 else ():
                    f = Fr(c, y, C.surf(*c)); K.add('trim', f.bx(0, 0, -20, 20, t + 8, h + 27, mat, 'ut'), f.bx(0, 0, h + 7, 25, t + 13, 4, cope))
        if wire: wire_top(K, C, line, a, b, h)
    K.write({layer: '0'})
    return K


def segments(K, C, line, a, b, h, t, layer, mat):
    """border wall: one cast segment beside the other, edges knocked off, so that each joint is a real groove with its own shadow; a thinner core closes them behind (black strips before)"""
    w, e = t / 2, 1.3; cuts = [a] + [s for s in S.cum(line) if a + 8 < s < b - 8] + [b]
    for u, v in zip(cuts, cuts[1:]):
        n = max(1, round((v - u) / 60)); q = [u + (v - u) * k / n for k in range(n + 1)]; m = 2.0 if v - u > 12 else .2; A, B = S.at_s(line, u + m), S.at_s(line, v - m)
        K.add(layer, S.ribbon([A, B], t - 2 * e - .8, [min(C.surf(*c) for c in (A, B)) - 24] * 2, [C.surf(*c) + h - 1 for c in (A, B)], mat, None))
        for s0, s1 in zip(q, q[1:]):
            A, B = S.at_s(line, s0), S.at_s(line, s1); L = math.dist(A, B); f = Fr(A, math.degrees(math.atan2(B[1] - A[1], B[0] - A[0])), 0); za, zb = C.surf(*A), C.surf(*B); lo = min(za, zb) - 24
            p = [(e, -w), (L - e, -w), (L, -w + e), (L, w - e), (L - e, w), (e, w), (0, w - e), (0, -w + e)]; K.add(layer, T.loft([[(*f.at(x, y), lo) for x, y in p], [(*f.at(x, y), za + (zb - za) * x / L + h) for x, y in p]], [mat] * 8, (mat, mat)))


def joint_posts(C):
    """where one piece of the border wall ends a hand's breadth before the next, a cast post closes the slit"""
    W_ = [w for w in C.d['walls'] if style(C, w)[0] == 'border']; done = []
    for i, w in enumerate(W_):
        for o in W_[i + 1:]:
            p, q = min(((tuple(a[:2]), tuple(b[:2])) for a in (w['line'][0], w['line'][-1]) for b in (o['line'][0], o['line'][-1])), key=lambda k: math.dist(*k)); d = math.dist(p, q)
            if not 1 < d < 24: continue
            c = S.centre([p, q]); f = Fr(c, math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])), C.surf(*c)); h, t = min(w['h'], o['h']), w['t'] + 6; l = d + 8; k = 1.6; z = f.z; key = 'wall/%s/post%d' % (w['id'], i); K = Kit(C, key, f.u)
            ring = lambda y, l_=l / 2, t_=t / 2: [(*f.at(a, b), y) for a, b in ((-l_ + k, -t_), (l_ - k, -t_), (l_, -t_ + k), (l_, t_ - k), (l_ - k, t_), (-l_ + k, t_), (-l_, t_ - k), (-l_, -t_ + k))]
            K.add('world', T.loft([ring(z - 24), ring(z + h + 9), ring(z + h + 12, l / 2 - 3, t / 2 - 3)], ['concrete'] * 8, ('concrete', 'concrete'))); C.solid(S.ccw([f.at(a, b) for a, b in ((-l / 2, -t / 2), (l / 2, -t / 2), (l / 2, t / 2), (-l / 2, t / 2))]), z - 24, z + h + 9, w['id']); K.write(); done.append(w['id'])
    C.note('border wall: %d posts in slits between two pieces' % len(done))


def sacks(K, C, line, a, b, h, t, r):
    """sandbags along a line; the filling behind the two faces follows it"""
    def place(s):
        s = min(max((a + b) / 2 + s, a), b); c, u, v = S.at_s(line, s), S.at_s(line, max(a, s - 6)), S.at_s(line, min(b, s + 6)); return Fr(c, math.degrees(math.atan2(v[1] - u[1], v[0] - u[0])), C.surf(*c))
    Y.sandwall(K, place, b - a, t, h, r, False)
    if t > 27: pts, g, lo, _ = run(line, a + 9, b - 9, C, t); K.add('detail', S.ribbon(pts, max(t * .76 - 17, 6), [q - 8 for q in lo], [q + h - 5 for q in g], 'sack', None))


def buried(C, me, p, d):
    """does the end p of a line, 12 u further on in direction d, lie in another wall or house?"""
    q = (p[0] + d[0] * 12, p[1] + d[1] * 12)
    return any(w['id'] != me and any(S.edge_dist(*q, (u[:2], v[:2])) < w['t'] / 2 + 2 for u, v in zip(w['line'], w['line'][1:])) for w in C.d['walls']) or any(S.inside(*q, C.core.poly_of(o)) for o in C.d['buildings'])


def logs(K, C, line, a, b, h, t, r, layer, me=''):
    p, q, u, v = S.at_s(line, a), S.at_s(line, b), S.at_s(line, a + 5), S.at_s(line, b - 5); d = lambda x, y: ((x[0] - y[0]) / 5, (x[1] - y[1]) / 5)       # logs stop in front of what they meet
    a, b = a + 16 * buried(C, me, p, d(p, u)), b - 16 * buried(C, me, q, d(q, v))
    n = max(1, int((b - a) / 170)); q = 10.5; m = int(t / (2 * q)); rows = max(1, int((h - 2 * q) / (1.75 * q)) + 1); dz = (h - 2 * q) / max(1, rows - 1)
    for k in range(n):
        s0, s1 = a + (b - a) * k / n, a + (b - a) * (k + 1) / n; A, B = S.at_s(line, s0), S.at_s(line, s1)
        f = Fr(S.centre([A, B]), math.degrees(math.atan2(B[1] - A[1], B[0] - A[0])), min(C.surf(*A), C.surf(*B), C.surf(*S.centre([A, B])))); l = math.dist(A, B) / 2
        for i in range(rows):
            for j in range(m - i % 2 if m > 1 else 1):
                K.add(layer, f.roll(-l + r.uniform(0, 7), l - r.uniform(0, 7), (j - ((m - i % 2 if m > 1 else 1) - 1) / 2) * t / m, q + i * dz, q * r.uniform(.92, 1),
                    'log', 'planks', 7))


def hedge(K, C, line, a, b, h, t, r):
    """turf on a field bank: a low uneven strip between the stones, thinning out before the end of the wall. The blades are cards of ground_dress.plants"""
    a, b = a + 4, b - 4
    if b - a < 30: return
    s = S.stations(line, a, b, 26.0); pts = [S.at_s(line, q) for q in s]; A, _ = S.offsets(pts, 1.0); v = []; n = len(pts)
    for i, (p, u) in enumerate(zip(pts, A)):
        d = (u[0] - p[0], u[1] - p[1]); z = C.surf(*p) + h + 2; end = i in (0, n - 1); w = t / 2 * (.5 if end else r.uniform(.82, .97)); e = r.uniform(3.5, 7.5) * (.4 if end else 1); m = r.uniform(-.15, .15)
        v.append([(p[0] + d[0] * w * x, p[1] + d[1] * w * x, z + y) for x, y in ((1, -1), (.93, e * .45), (.45 + m, e), (-.45 + m, e * r.uniform(.8, 1.05)), (-.93, e * .45), (-1, -1))])
    f, V = [], [q for g in v for q in g]
    for k in range(n - 1):
        for i in range(6): j = (i + 1) % 6; p, q, x, y = k * 6 + i, k * 6 + j, (k + 1) * 6 + j, (k + 1) * 6 + i; f += [[p, q, x], [p, x, y]]
    f += [[5, 4, 3, 2, 1, 0], [(n - 1) * 6 + i for i in range(6)]]; K.add('trim', Y.out(V, f, ['meadow'] * len(f)))
    if C.look == 'full' and not (LK.SNOW and C.own):                                 # under snow none; else blades: the short grass of the verges, no taller than 9 u over the strip
        for i in range(1, n - 1, 3):
            (x, y), k = pts[i], r.uniform(.5, .72); C.prop('models/props/de_nuke/hr_nuke/foliage/short_grass_01.vmdl', (x, y, C.surf(x, y) + h + 1.5), r.uniform(0, 360), k, '%s/turf%d_%d' % (K.key, int(a), i), '0', disableshadows='1', rendercolor='%d %d %d' % tuple(int(v * r.uniform(.86, 1)) for v in ((214, 216, 212) if LK.SNOW and C.own else (206, 190, 146))))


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
    import walls_extra as WX
    if w['id'] in WX.LOOK and WX.ready(C): return WX.LOOK[w['id']][0], 'planks'
    n = w.get('note', ''); look, mat = next((a, b) for k, a, b in STYLE if re.search(k, n)); c = S.centre([q[:2] for q in w['line']]); west = c[0] < 0
    if look == 'auto': look, mat = ('panel', 'slabs') if w['h'] > 200 else ('stone', 'ashlar') if w['t'] > 40 else ('brick', None) if west else ('panel', 'slabs')
    if mat is None:
        mat = next((m for k, m in (('silage', 'canvas'), ('turnip', 'straw'), ('ballast', 'debris'), ('berm', 'earth')) if k in n),
            'brick_r' if west or C.rng('town/style/' + w['id']).random() < .4 else 'brick_w')
    return look, mat


def gate_foot(C, w):
    """last piece of the town wall: what is left of a gate. A dressed pier with cap and hinge pins at the end away from the houses, torn stones at the other end, notices on the street side.
    Close to a house the pier stays below the upper windows (lo)"""
    import ground_mesh as GM, notices as NO, os
    p, q = [tuple(map(float, c[:2])) for c in (w['line'][0], w['line'][-1])]; h, t = float(w['h']), float(w['t'])
    def room(c): return min(min(_seg(c, b[i - 1], b[i]) for i in range(len(b))) for b in ([tuple(k[:2]) for k in C.core.poly_of(o)] for o in C.d['buildings']))
    if room(q) > room(p): p, q = q, p                                       # p = the street end
    L = math.dist(p, q); lo = 24 if room(p) < 60 else 0; f = Fr(p, math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])), C.surf(*p)); g = Fr(q, f.yaw, C.surf(*q)); K = Kit(C, 'gate/' + w['id'], f.u); r = C.rng('town/gate/' + w['id']); e = t + 9
    K.add('trim', f.bx(12, 0, -20, 28, e, h - lo + 38, 'ashlar', 'ut'), f.bx(12, 0, -20, 33, e + 5, 34, 'plinth', 'u'), f.bx(12, 0, h - lo - 26, 31, e + 3, 5, 'sill'), f.bx(12, 0, h - lo + 18, 35, e + 7, 6, 'sill', 't'),
        T.loft([[f.P(12 + a * k, b * k * (e + 7) / 35, h - lo + z) for a, b in ((-17.5, -17.5), (17.5, -17.5), (17.5, 17.5), (-17.5, 17.5))] for z, k in ((24, 1), (33, .3))], ['sill'] * 4, ('sill', 'sill')))
    for z in (38, h - 44): K.add('trim', f.bx(-2.4, 0, z - 6, 1.0, 5, 15, 'iron'), f.bx(-5.4, 0, z, 6, 2.6, 2.6, 'iron'), f.can(-8.6, 0, z - 1.2, 2.3, 5, 'iron', n=8), f.can(-8.6, 0, z + 3.8, 1.3, 5.5, 'iron', n=8))       # pins the gate hung on
    s0 = 2.0
    for k in range(3 if L > 60 else 2): l = r.uniform(13, 17); K.add('trim', g.bx(-s0 - l / 2, r.uniform(-1, 1), h + 1, l, t - 1.5 - k, (24, 15, 9)[k] + r.uniform(-1, 2), 'rubble', 'u')); s0 += l
    K.write()
    if not os.path.exists(NO.OUT + '/' + P_OUT.PAPER): return
    side = 1 if sum(a * b for a, b in zip(f.n, (-p[0], -p[1]))) > 0 else -1    # the face that looks at the market
    names = {'cl_nw': (('evacuate', 34, 58), ('border', 58, 52)), 'cl_ne': (('customs', 30, 60),), 'cl_sw': (('evacuate', 28, 56),), 'cl_se': (('trains', 32, 52), ('evacuate', 64, 57))}.get(w['id'], ())
    for i, (n, s1, z0) in enumerate(names):
        a, b = NO.CELL[n][2:]; u0, v0, u1, v1 = NO.uv(n)
        if s1 + a > L - 2: continue
        V = [(*f.at(s1 + x, side * (t / 2 + .3)), C.surf(*f.at(s1 + a / 2, 0)) + z0 + z + (x / a - .5) * r.uniform(-1, 1)) for x, z in ((0, 0), (a, 0), (a, b), (0, b))]; U = [(u0, v1), (u1, v1), (u1, v0), (u0, v0)] if side > 0 else [(u1, v1), (u0, v1), (u0, v0), (u1, v0)]
        F = [[0, 1, 2, 3]] if side > 0 else [[3, 2, 1, 0]]; GM.write(C, V, F, [P_OUT.PAPER], [[U[k] for k in c] for c in F], None, 'detail/papers/%s%d' % (w['id'], i), layer='deco')


def _seg(p, a, b):
    x, y = b[0] - a[0], b[1] - a[1]; t = max(0.0, min(1.0, ((p[0] - a[0]) * x + (p[1] - a[1]) * y) / max(x * x + y * y, 1e-9))); return math.dist(p, (a[0] + x * t, a[1] + y * t))


def walls(C):
    import walls_extra as WX                                                      # the short free ones become a thing somebody put there
    for w in C.d['walls']:
        if WX.build(C, w): continue
        look, mat = style(C, w); wall_run(C, 'wall/' + w['id'], w['line'], float(w['h']), float(w['t']), look, mat, w.get('gaps', ()), tag=w['id'], wire=w['h'] > 200)
        if 'last piece' in w.get('note', ''): gate_foot(C, w)
    joint_posts(C)
    WX.after(C)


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
            C.mesh(S.prism(p, z - 12, z + 48, 'clip'), 'clip', 'post/%s/%d' % (o['id'], k)); r = C.rng('town/%s/%d' % (o['id'], k)); f = Fr(q, r.uniform(0, 120) if hog else 0.0, z)
            if hog: P_OUT.hog(C, q, z, r.uniform(0, 120), 'post/%s/%d/m' % (o['id'], k)) or hedgehog(K, f, 56, 62, r=r)
            elif rail: K.add('detail', f.bx(0, 0, -20, 20, 20, 28, 'concrete'), f.bx(0, 0, 8, 13, 5, 44, 'iron'), f.bx(0, 0, 8, 4, 13, 44, 'iron'))
            elif P_OUT.bollard(C, q, z, 'post/%s/%d/m' % (o['id'], k)): pass
            else: K.add('detail', T.loft([[(*c, z + y) for c in S.ngon(q, x, 8)] for y, x in ((-16, 12), (40, 10), (48, 6))], ['ashlar'] * 8, ('ashlar', 'ashlar')))
        K.write()
