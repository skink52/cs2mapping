"""ground_vault.py: what makes the two storm drains and the Vault look built: arched haunches under the lid, wall ribs, a runnel with standing water, a pipe with clamps, salt in the hall.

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


def build(C):
    if not getattr(C, 'cellar', None): return
    W = runs(C); hall = S.ccw(S.rect(C.d['vault']['at'], C.d['vault']['size'], C.d['vault']['yaw'])); R = C.cellar['rooms']; k = R.index(hall) if hall in R else 0; haunch, ribs, pipe = [], [], []
    for i, a, b in W:
        L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); g = 1.3 if i == k else 1.0
        haunch.append(along(a, b, [(-1, LID + 1), (-1, LID - SPRING * g), (REACH * g * .30, LID - SPRING * g * .42), (REACH * g, LID + 1)], 'cellar'))
        for t in np.linspace(20, L - 20, max(2, round((L - 40) / 150) + 1)) if L > 90 else ():
            p, q = (a[0] + u[0] * (t - 8), a[1] + u[1] * (t - 8)), (a[0] + u[0] * (t + 8), a[1] + u[1] * (t + 8))
            ribs.append(along(p, q, [(-1, FLOOR - 1), (6, FLOOR - 1), (6, LID - SPRING * g - 2), (REACH * g * .34 + 6, LID - SPRING * g * .42 - 4), (REACH * g + 7, LID + 1), (-1, LID + 1)],
                    'g_kerb'))
    for d in [q for q in C.d['passages'] if q['id'].startswith('drain')]:
        ln = [tuple(p) for p, z in zip(d['line'], d['z']) if z == FLOOR]; q = S.stations(ln, 40, S.cum(ln)[-1] - 20, 120); pts = [S.at_s(ln, s) for s in q]
        v, f, m = S.ribbon(pts, 26, [FLOOR - 3] * len(pts), [FLOOR + .6] * len(pts), 'g_mud'); n = sum(len(p) for p in f)
        M.write(C, v, f, m, [[(v[j][0] / 200, v[j][1] / 200) for j in p] for p in f], ([(1, 0, .9, 0)] * n, [(.5, .5, .5, 1)] * n), 'vault/%s_runnel' % d['id'], layer='detail')
        for o in (-15, 15): A, B = S.offsets(pts, abs(o)); e = A if o > 0 else B; C.mesh(S.ribbon(e, 6, [FLOOR - 3] * len(e), [FLOOR + 2] * len(e), 'g_kerb'), 'detail',
                'vault/%s_lip%d' % (d['id'], o > 0))
    for name, s, layer in (('haunch', haunch, 'detail'), ('ribs', ribs, 'detail')):
        for j in range(0, len(s), 24): C.mesh(C.P.merge(*s[j:j + 24]), layer, 'vault/%s%d' % (name, j // 24))
    y = math.radians(C.d['vault']['yaw']); c, s = math.cos(y), math.sin(y); hl, hw = C.d['vault']['size'][0] / 2, C.d['vault']['size'][1] / 2; r = C.rng('vault'); at = C.d['vault']['at']
    for j, (a, b) in enumerate(((hl - 34, hw - 34), (-hl + 34, hw - 34), (hl - 34, -hw + 34), (-hl + 34, -hw + 34))):       # loose salt in the corners, low enough to walk over
        p = (at[0] + a * c - b * s, at[1] + a * s + b * c)
        if any(S.dist(*p, q) < 60 for i, q in enumerate(R) if i != k) or any(S.dist(*p, w['poly']) < 60 for w in C.cellar['wells']): continue
        n = 11; ring = [(p[0] + r.uniform(26, 33) * math.cos(2 * math.pi * i / n), p[1] + r.uniform(26, 33) * math.sin(2 * math.pi * i / n)) for i in range(n)]
        v = [(*q, FLOOR - 1) for q in ring] + [(p[0] + r.uniform(-6, 6), p[1] + r.uniform(-6, 6), FLOOR + 15)]
        C.mesh((v, [list(range(n - 1, -1, -1))] + [[i, (i + 1) % n, n] for i in range(n)], ['salt'] * (n + 1)), 'detail', 'vault/salt%d' % j)
    C.note('vault: %d wall runs, %d ribs' % (len(W), len(ribs)))
