"""ground_break.py: where a hard surface ends badly on the ground of mg_coldfront: shell holes in streets, fords.

  patches(C, roads)   after the roads and before the sheet is built: lays earth into every shell hole and mud across every ford, over the roads. The sheet cuts them in, so nothing lies double
  dress(C, roads)     after the terrain: broken slabs and loose kerb stones round the holes, stones and marker posts at the fords. Drawn only, 9 u high at most, except the four thin posts of a ford
  bad(C, x, y, more)  does the place lie in a shell hole or a ford? Centre lines and kerbs ask, and stop
A hole that bends asphalt, kerb and line like cloth is what this is against. AI-generated (Claude) for skink52. Checked offline."""
import math
import shapes as S
import town_parts as T
import town_yard as Y
from town_cover import Fr

HARD = ('asphalt', 'sett', 'slab')


def places(C):
    if hasattr(C, 'broken'): return C.broken
    holes = [(tuple(map(float, h['at'][:2])), float(h['r']), float(h['h'])) for h in C.d['terrain']['hills'] if h.get('note') == 'shell hole']
    fords = [((float(q[0]), float(q[1])), w['w'] / 2.0, w) for w in C.d['water'] for q in w.get('fords') or ()]; C.broken = holes, fords; return C.broken


def bad(C, x, y, more=0.0, ford=0.0):
    H, F = places(C); return any(math.dist((x, y), a) < r * 1.04 + more for a, r, _ in H) or any(math.dist((x, y), a) < half + ford for a, half, _ in F)


def rim(C, at, r):
    """the broken edge of a hole: 23 corners at uneven distance"""
    q = C.rng('break/%d,%d' % (at[0], at[1])); n = 23; return [(at[0] + e * math.cos(a), at[1] + e * math.sin(a)) for k in range(n) for a, e in ((2 * math.pi * (k + q.uniform(-.28, .28)) / n, r * q.uniform(.86, 1.05)),)]


def patches(C, roads):
    H, F = places(C); sh = C.sheet
    def lay(quads, cls, tag):
        quads = [S.ccw(q) for q in quads]; sh.roads.append(dict(quads=[(q, None, 0, 0, i) for i, q in enumerate(quads)], outline=list(enumerate(quads)), cls=cls, tag=tag, line=[], half=0, sink=None))
    for at, r, h in H:
        P = rim(C, at, r); q = []; mix = lambda p, e: (at[0] + (p[0] - at[0]) * e, at[1] + (p[1] - at[1]) * e)
        for a, b in zip(P, P[1:] + P[:1]): q += [[at, mix(a, .34), mix(b, .34)]] + [[mix(a, u), mix(a, v), mix(b, v), mix(b, u)] for u, v in ((.34, .68), (.68, 1.0))]
        lay(q, 'dirt', 'hole')
    for at, half, w in F:
        R = [o for o in roads if S.arc(o['line'], at)[1] < o['half'] and o['kind'] in HARD + ('lane',)]
        if not R: continue
        o = R[-1]; ln = o['line']; s0 = S.arc(ln, at)[0]; L = half + 84; n = 8; q = C.rng('ford/%d' % at[0]); wide = [-(o['half'] + 18), -o['half'] * .5, 0, o['half'] * .5, o['half'] + 18]; E = [[q.uniform(-34, 34) for _ in wide] for _ in (0, 1)]
        def pt(s, t): c, u = S.at_s(ln, s), S.at_s(ln, s + 1); return c[0] - (u[1] - c[1]) * t, c[1] + (u[0] - c[0]) * t
        G = [[pt(s0 - L + 2 * L * k / n + (E[0][j] if k == 0 else E[1][j] if k == n else 0), t) for j, t in enumerate(wide)] for k in range(n + 1)]
        lay([[G[k][j], G[k + 1][j], G[k + 1][j + 1], G[k][j + 1]] for k in range(n) for j in range(4)], 'mud', 'ford')


def slab(C, c, size, yaw, tilt, thick, mat, r):
    """a broken piece of road, five corners, one side higher than the other"""
    n = 5; a0 = r.uniform(0, 6.28); P = [(size * r.uniform(.72, 1.1) * math.cos(a0 + 2 * math.pi * k / n), size * r.uniform(.55, .8) * math.sin(a0 + 2 * math.pi * k / n)) for k in range(n)]; f = Fr(c, yaw, C.surf(*c)); t = math.tan(math.radians(tilt))
    lo = min(f.z + s * t - C.surf(*f.at(s, d)) for s, d in P)                                       # rests on the ground with one corner, never floats
    return T.loft([[f.P(s, d, s * t - lo - (thick if k == 0 else 0) + (1.0 if k else 0)) for s, d in P] for k in (0, 1)], [mat] * n, (mat, mat))


def dress(C, roads):
    H, F = places(C); n = 0
    for i, (at, r, h) in enumerate(H):
        q = C.rng('break/dress%d' % i); out = []; P = rim(C, at, r)
        def ground(p): return next((o['kind'] for o in reversed(roads) if o['kind'] in HARD and S.arc(o['line'], p)[1] < o['half'] - 4), None)
        for a, b in zip(P, P[1:] + P[:1]):
            c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); k = ground(c)
            if not k or q.random() < .52: continue
            m = {'asphalt': 'asphalt', 'sett': 'sett', 'slab': 'slabs'}[k]; u = math.degrees(math.atan2(c[1] - at[1], c[0] - at[0])); size = q.uniform(15, 25)
            if C.may_dress(S.rect(c, (2 * size, 2 * size), u), 20): continue
            out.append(slab(C, c, size, u + q.uniform(-25, 25), q.uniform(-13, -4) if h < -20 else q.uniform(3, 8), 4.5, m, q))                 # tipped into a deep hole, thrown up round a flat one
            if q.random() < .55: e = q.uniform(1.12, 1.5); p = (at[0] + (c[0] - at[0]) * e, at[1] + (c[1] - at[1]) * e); out.append(slab(C, p, q.uniform(6, 11), q.uniform(0, 360), q.uniform(-14, 14), 3.5, m, q))
        for o in roads:                                                                             # kerb stones thrown out of their row
            if o['kind'] not in ('asphalt', 'sett') or not out: continue
            s, d = S.arc(o['line'], at)[:2]
            if abs(d - o['half']) > r + 30: continue
            for _ in range(3):
                a, e = q.uniform(0, 6.28), r * q.uniform(1.05, 1.45); p = (at[0] + e * math.cos(a), at[1] + e * math.sin(a))
                if C.may_dress(S.rect(p, (30, 30)), 20): continue
                f = Fr(p, q.uniform(0, 180), C.surf(*p)); out.append(f.bx(0, 0, -2, 28, 10, q.uniform(8, 10), 'g_kerb')[:3])
            break
        if out: C.mesh(S.P.merge(*out), 'deco', 'break/hole%d' % i, closed=False); n += 1
    for i, (at, half, w) in enumerate(F):
        R = [o for o in roads if S.arc(o['line'], at)[1] < o['half'] and o['kind'] in HARD + ('lane',)]
        if not R: continue
        o = R[-1]; ln = o['line']; s0 = S.arc(ln, at)[0]; q = C.rng('ford/dress%d' % i); K = T.Kit(C, 'break/ford%d' % i, smooth=50.0)
        def pt(s, t): c, u = S.at_s(ln, s), S.at_s(ln, s + 1); return c[0] - (u[1] - c[1]) * t, c[1] + (u[0] - c[0]) * t
        for a in (-1, 1):
            for b in (-1, 1):
                p = pt(s0 + a * (half + 66), b * (o['half'] + 20))
                if C.may_dress(S.rect(p, (10, 10)), 60): continue
                f = Fr(p, 0, C.surf(*p)); K.add('deco', f.bx(0, 0, -8, 5, 5, 40, 'timber'), f.bx(0, 0, 32, 5.6, 5.6, 9, 'white'), f.bx(0, 0, 41, 5.6, 5.6, 8, 'red'))
        for _ in range(26):
            a, b = q.choice((-1, 1)), q.choice((-1, 1)); p = pt(s0 + a * q.uniform(half - 40, half + 50), b * (o['half'] + q.uniform(-6, 70)))
            if C.may_dress(S.rect(p, (22, 22)), 20): continue
            e = q.uniform(6, 15); Y.boulder(K, Fr(p, q.uniform(0, 180), C.surf(*p)), 0, 0, e, e * .8, e * q.uniform(.3, .55), q, 'deco', 7)
        K.write()
    C.note('broken ground: %d shell holes dressed, %d fords' % (n, len(F)))
