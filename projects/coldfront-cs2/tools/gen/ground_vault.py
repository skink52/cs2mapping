"""ground_vault.py: what makes the two storm drains and the Vault look built: round haunches under the lid, wall ribs with plinth, impost and wedge stones, plinths and capitals for the pillars, a runnel with standing water, a pipe with clamps, salt in the hall.

  build(C)   after town.plan, which owns the rooms (C.cellar: floors, walls, lid, stairs). This adds only things that stand on those walls and floors: at most 8 u deep below head height,
             nothing on the walk line, so no way gets narrower than the plan allows. AI-generated (Claude) for skink52."""
import math
import numpy as np
import shapes as S
import ground_mesh as M

FLOOR, LID, SPRING, REACH = -200.0, -70.0, 34.0, 26.0             # floor, ceiling, how far down and out the haunch goes (free height under it: 96 u at the wall)


def runs(C):
    """[(room number, a, b)] inner wall lines of all rooms, where the wall is closed; a -> b has the room on its left"""
    R, W = C.cellar['rooms'], C.cellar['wells']; P = R + [w['poly'] for w in W]; out = []
    for i, p in enumerate(R):
        for e in range(len(p)):
            a, b = p[e - 1], p[e]; L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = max(2, int(L / 4)); free = []
            for k in range(n):
                t = (k + .5) * L / n; q = [(a[0] + u[0] * t + u[1] * s, a[1] + u[1] * t - u[0] * s) for s in (1.5, -10.0)]
                free.append(not any(j != i and (S.inside(*q[0], o) or S.inside(*q[1], o)) for j, o in enumerate(P)))
            k0 = None
            for k in range(n + 1):
                f = k < n and free[k]
                if f and k0 is None: k0 = k
                if not f and k0 is not None:
                    if (k - k0) * L / n > 40: out.append((i, (a[0] + u[0] * k0 * L / n, a[1] + u[1] * k0 * L / n), (a[0] + u[0] * k * L / n, a[1] + u[1] * k * L / n)))
                    k0 = None
    return out


def along(a, b, sec, mat):
    """solid with the cross section sec [(distance from the wall into the room, height)] from a to b"""
    L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = len(sec); v = [(c[0] - u[1] * d, c[1] + u[0] * d, z) for c in (a, b) for d, z in sec]
    f = [list(range(n)), list(range(2 * n - 1, n - 1, -1))] + [[i, n + i, n + (i + 1) % n, (i + 1) % n] for i in range(n)]; s = (v, f, [mat] * len(f))
    return s if not S.P.check(s) else (v, [q[::-1] for q in f], s[2])


def arc(w, h, n=8, o=0.0):
    """quarter of a barrel vault from the wall (0, LID - h) to the lid (w, LID): [(distance, height)]; o = how far in front of it a rib's face lies"""
    return [((w + 0.0) * (1 - math.cos(a)) + o * math.cos(a), LID + 1 - h + (h - 0.0) * math.sin(a) - o * math.sin(a)) for a in [math.pi / 2 * k / n for k in range(n + 1)]]


def rib(a, b, w, h, mat, foot=FLOOR - 1):
    """stone rib between a and b along the wall: pillar with a plinth and an impost, then the arch in wedge stones; front edges knocked off"""
    L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); at = lambda t: (a[0] + u[0] * t, a[1] + u[1] * t); out = []; sp = LID + 1 - h
    out.append(along(at(1.6), at(L - 1.6), [(-1, foot), (6, foot), (6, sp - 4), (-1, sp - 4)], mat)); out.append(along(at(-1.5), at(L + 1.5), [(-1, foot), (8, foot), (8, foot + 9), (6.4, foot + 11), (-1, foot + 11)], mat)); out.append(along(at(-1), at(L + 1), [(-1, sp - 5), (6.6, sp - 5), (8.4, sp - 2.6), (8.4, sp + .6), (-1, sp + .6)], mat))
    f, k = arc(w, h, 6, 6.0), arc(w, h, 6, -3.0)
    for i in range(6):                                                # wedge stones, every second one a little prouder
        o = .5 * (i % 2); q = [(x, z) for x, z in (k[i], k[i + 1], (f[i + 1][0] + o, f[i + 1][1] - o * .4), (f[i][0] + o, f[i][1] - o * .4))]; out.append(along(at(1.2 - o * .6), at(L - 1.2 + o * .6), q[::-1], mat))
    return out


def pillar(c, yaw, mat='g_kerb'):
    """what turns the bare 36 u post of the plan into a pillar: plinth, necking ring, capital that opens to the lid"""
    def ring(r, z, k=2.2): return [(*q, z) for q in S.ccw([v for i in range(4) for v in corner(r, i, k)])]
    def corner(r, i, k): g = ((1, 1), (-1, 1), (-1, -1), (1, -1))[i]; e = [(g[0] * r, g[1] * (r - k)), (g[0] * (r - k), g[1] * r)]; e = e if i % 2 == 0 else e[::-1]; y = math.radians(yaw); return [(c[0] + x * math.cos(y) - v * math.sin(y), c[1] + x * math.sin(y) + v * math.cos(y)) for x, v in e]
    import town_parts as T
    prof = [[(21.5, FLOOR - 1), (21.5, FLOOR + 9), (18.6, FLOOR + 12)], [(18.7, LID - 33), (20, LID - 32), (20, LID - 29.5), (18.7, LID - 28.5)], [(18.3, LID - 28)] + [(18.3 + 15 * (1 - math.cos(a)), LID - 28 + 28.9 * math.sin(a)) for a in [math.pi / 2 * k / 5 for k in range(1, 6)]]]
    return [T.loft([ring(r, z) for r, z in q], [mat] * 8, (mat, mat)) for q in prof]


def build(C):
    if not getattr(C, 'cellar', None): return
    W = runs(C); hall = S.ccw(S.rect(C.d['vault']['at'], C.d['vault']['size'], C.d['vault']['yaw'])); R = C.cellar['rooms']; k = R.index(hall) if hall in R else 0; haunch, ribs, pipe = [], [], []
    for i, a, b in W:
        L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); g = 1.3 if i == k else 1.0
        q = arc(REACH * g, SPRING * g); haunch.append(along(a, b, [(-1, LID + 1), (-1, q[0][1])] + q, 'cellar'))
        for t in np.linspace(20, L - 20, max(2, round((L - 40) / 150) + 1)) if L > 90 else ():
            p, q = (a[0] + u[0] * (t - 8), a[1] + u[1] * (t - 8)), (a[0] + u[0] * (t + 8), a[1] + u[1] * (t + 8))
            ribs += rib(p, q, REACH * g, SPRING * g, 'g_kerb')
    for d in [q for q in C.d['passages'] if q['id'].startswith('drain')]:
        ln = [tuple(p) for p, z in zip(d['line'], d['z']) if z == FLOOR]; q = S.stations(ln, 40, S.cum(ln)[-1] - 20, 120); pts = [S.at_s(ln, s) for s in q]
        v, f, m = S.ribbon(pts, 26, [FLOOR - 3] * len(pts), [FLOOR + .6] * len(pts), 'g_mud'); n = sum(len(p) for p in f)
        M.write(C, v, f, m, [[(v[j][0] / 200, v[j][1] / 200) for j in p] for p in f], ([(1, 0, .9, 0)] * n, [(.5, .5, .5, 1)] * n), 'vault/%s_runnel' % d['id'], layer='detail')
        for o in (-15, 15): A, B = S.offsets(pts, abs(o)); e = A if o > 0 else B; C.mesh(S.ribbon(e, 6, [FLOOR - 3] * len(e), [FLOOR + 2] * len(e), 'g_kerb'), 'detail',
                'vault/%s_lip%d' % (d['id'], o > 0))
    for w in C.cellar['wells']:                                         # a coping of worn stone on the curb round a cellar stair
        if w.get('out') or w.get('curb', 0) < 20: continue
        p, t = w['poly'], w['top'] + w['curb']; cope = []
        for e in range(len(p)):
            a, b = p[e - 1], p[e]
            if math.dist(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), w['high']) < 8: continue
            L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = max(1, round(L / 46)); ext = lambda q: 0 if math.dist(q, w['high']) < w['w'] / 2 + 8 else 12
            s0, s1 = -ext(a), L + ext(b)
            for j in range(n): q0, q1 = [s0 + (s1 - s0) * (j + f) / n for f in (.004, .996)]; cope.append(along((a[0] + u[0] * q0, a[1] + u[1] * q0), (a[0] + u[0] * q1, a[1] + u[1] * q1), [(-13.4, t - .2), (1.4, t - .2), (1.4, t + 1.6), (.5, t + 2.6), (-12.5, t + 2.6), (-13.4, t + 1.6)][::-1], 'sill'))
        if cope: C.mesh(C.P.merge(*cope), 'detail', 'vault/%s_coping' % w['id'])
    posts = [q for c in C.d['vault'].get('pillars', ()) for q in pillar(c, C.d['vault']['yaw'])]
    for name, s, layer in (('haunch', haunch, 'detail'), ('ribs', ribs, 'detail'), ('pillars', posts, 'detail')):
        for j in range(0, len(s), 24): C.mesh(C.P.merge(*s[j:j + 24]), layer, 'vault/%s%d' % (name, j // 24))
    y = math.radians(C.d['vault']['yaw']); c, s = math.cos(y), math.sin(y); hl, hw = C.d['vault']['size'][0] / 2, C.d['vault']['size'][1] / 2; r = C.rng('vault'); at = C.d['vault']['at']
    for j, (a, b) in enumerate(((hl - 34, hw - 34), (-hl + 34, hw - 34), (hl - 34, -hw + 34), (-hl + 34, -hw + 34))):       # loose salt in the corners, low enough to walk over
        p = (at[0] + a * c - b * s, at[1] + a * s + b * c)
        if any(S.dist(*p, q) < 60 for i, q in enumerate(R) if i != k) or any(S.dist(*p, w['poly']) < 60 for w in C.cellar['wells']): continue
        n = 11; ring = [(p[0] + r.uniform(26, 33) * math.cos(2 * math.pi * i / n), p[1] + r.uniform(26, 33) * math.sin(2 * math.pi * i / n)) for i in range(n)]
        v = [(*q, FLOOR - 1) for q in ring] + [(p[0] + r.uniform(-6, 6), p[1] + r.uniform(-6, 6), FLOOR + 15)]
        C.mesh((v, [list(range(n - 1, -1, -1))] + [[i, (i + 1) % n, n] for i in range(n)], ['salt'] * (n + 1)), 'detail', 'vault/salt%d' % j)
    C.note('vault: %d wall runs, %d stones of ribs' % (len(W), len(ribs)))
