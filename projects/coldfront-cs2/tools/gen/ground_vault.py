"""ground_vault.py: what makes the two storm drains and the Vault look built: round haunches under the lid, wall ribs with plinth, impost and wedge stones, plinths and capitals for the pillars, a runnel with standing water, a pipe with clamps, salt in the hall.

  build(C)   after town.plan, which owns the rooms (C.cellar: floors, walls, lid, stairs). This adds only things that stand on those walls and floors: at most 8 u deep below head height,
             nothing on the walk line, so no way gets narrower than the plan allows. AI-generated (Claude) for skink52."""
import math
import numpy as np
import shapes as S
import ctx as X
import ground_mesh as M

FLOOR, LID, SPRING, REACH = -200.0, -70.0, 34.0, 26.0             # floor, ceiling, how far down and out the haunch goes (free height under it: 96 u at the wall)


def region(C):
    """the free space under the ground as one outline: loops [[(x, y)]] with the space on their left. Rooms and wells overlap; walls made room by room left slits where they met"""
    if 'loops' in C.cellar: return C.cellar['loops']
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union
    P = [Polygon(p) for p in C.cellar['rooms'] + [w['poly'] for w in C.cellar['wells']]]; k = dict(join_style='mitre', mitre_limit=8)
    U = unary_union(P).buffer(7, **k).buffer(-7, **k).simplify(.6); out = []           # notches under 14 u are filled with space, never with wall: no way gets narrower
    for g in getattr(U, 'geoms', [U]):
        g = orient(g, 1.0)
        for r in [g.exterior, *g.interiors]:
            q = [(float(x), float(y)) for x, y in r.coords[:-1]]; n = len(q); q = [q[i] for i in range(n) if math.dist(q[i], q[i - 1]) > .4]
            q = [b for a, b, c in zip(q[-1:] + q, q, q[1:] + q[:1]) if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > .02 * math.dist(a, b) * math.dist(b, c)]; out.append(q)
    C.cellar['loops'] = out; C.cellar['region'] = U; return out


def frame(a, b): L = math.dist(a, b); return L, ((b[0] - a[0]) / L, (b[1] - a[1]) / L)


def skin(C, things, key, layer='detail', smooth=None):
    """things [[(corners, material, u axis, v axis)]] in one mesh with the texture along the thing, 1 picture = the material's size; corners of one thing in one place are one"""
    ids, f, m, uv, used = {}, [], [], [], set()
    for g, p, mat, u, w in ((g, *q) for g, t in enumerate(things) for q in t):
        p = [tuple(round(float(c), 3) for c in q) for q in p]; p = [q for i, q in enumerate(p) if q != p[i - 1]]; k = [ids.setdefault((g, q), len(ids)) for q in p]
        if any(e in used for e in zip(k, k[1:] + k[:1])): k = [ids.setdefault((g, len(f), q), len(ids)) for q in p]                    # touches another face along one edge the same way round: corners of its own
        if len(k) < 3 or len(set(k)) < len(k) or math.sqrt(sum(c * c for c in S.P.newell(p, range(len(p))))) < .02: continue
        used |= set(zip(k, k[1:] + k[:1])); size = X.MATS[mat][1]; f.append(k); m.append(mat); uv.append([((sum(a * b for a, b in zip(q, u[:3])) + (u[3] if len(u) > 3 else 0)) / size, (sum(a * b for a, b in zip(q, w[:3])) + (w[3] if len(w) > 3 else 0)) / size) for q in p])
    v = [q[-1] for q in ids]
    return M.write(C, v, f, m, uv, None, key, layer=layer, smooth=smooth)


def walls(C, bot, top, thick, mat='cellar'):
    """the wall round the whole region, one mitred piece for each side: [(prism, plan)]. No end of a wall stands in a room, no joint is open"""
    out = []
    for q in region(C):
        n = len(q); N = [(u[1], -u[0]) for u in (frame(q[i], q[(i + 1) % n])[1] for i in range(n))]; t = [thick] * n
        def off(i):
            a, b = N[i - 1], N[i]; k = max(.25, 1 + a[0] * b[0] + a[1] * b[1]); return q[i][0] + (a[0] + b[0]) / k * t[i], q[i][1] + (a[1] + b[1]) / k * t[i]
        for _ in range(12):                                          # where the outside of a side would turn round (a thin pier between two rooms) the wall is thinner
            o = [off(i) for i in range(n)]; bad = [i for i in range(n) for u in [frame(q[i], q[(i + 1) % n])[1]] if (o[(i + 1) % n][0] - o[i][0]) * u[0] + (o[(i + 1) % n][1] - o[i][1]) * u[1] < .5]
            if not bad: break
            for i in bad: t[i] *= .7; t[(i + 1) % n] *= .7
        for i in range(n):
            a, b, c, d = q[i], q[(i + 1) % n], o[(i + 1) % n], o[i]; k = math.ceil(math.dist(a, b) / 500); w = lambda p, r, s: (p[0] + (r[0] - p[0]) * s, p[1] + (r[1] - p[1]) * s)
            for j in range(k): p = [w(a, b, j / k), w(a, b, (j + 1) / k), w(d, c, (j + 1) / k), w(d, c, j / k)]; out.append(p[::-1])
    return out


def brickwork(C, plans, key, mat='cellar'):
    """plans [(clockwise from the wall line a, b: outside corners, z0, z1)] -> closed prisms with the courses along each wall"""
    for j in range(0, len(plans), 24):
        F = []
        for p, z0, z1 in plans[j:j + 24]:
            p = S.ccw(p); T = []; F.append(T); T += [([(*q, z1) for q in p], mat, (1, 0, 0), (0, 1, 0)), ([(*q, z0) for q in p[::-1]], mat, (1, 0, 0), (0, 1, 0))]
            for a, b in zip(p, p[1:] + p[:1]): L, u = frame(a, b); T.append(([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], mat, (*u, 0), (0, 0, -1)))
        skin(C, F, '%s%d' % (key, j // 24), 'world')


def haunches(C):
    """[(a, b, w, h, cut at a, cut at b)]: where a round haunch runs along a wall. cut = how much shorter it gets for each unit away from the wall (mitre), None = it ends free"""
    W = [w['poly'] for w in C.cellar['wells']]; hall = S.ccw(S.rect(C.d['vault']['at'], C.d['vault']['size'], C.d['vault']['yaw'])); out = []
    for q in region(C):
        n = len(q); E = [frame(q[i], q[(i + 1) % n]) for i in range(n)]; full, part = [False] * n, {}
        for i in range(n):
            L, u = E[i]; m = max(2, int(L / 4)); at = lambda t, d: (q[i][0] + u[0] * t - u[1] * d, q[i][1] + u[1] * t + u[0] * d)
            ok = [not any(S.dist(*at((k + .5) * L / m, d), w) < 1.0 for d in (1.0, 12.0, 24.0) for w in W) for k in range(m)]; k0 = None; part[i] = []
            for k in range(m + 1):
                f = k < m and ok[k]
                if f and k0 is None: k0 = k
                if not f and k0 is not None: part[i].append((k0 * L / m, k * L / m)); k0 = None
        def turn(i):                                                    # cot of half the angle of the room at corner i; the other side must have a haunch there
            a, b = E[i - 1][1], E[i][1]; t = math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1]); return math.tan(t / 2)
        mid = lambda i: S.edge_dist((q[i][0] + q[(i + 1) % n][0]) / 2, (q[i][1] + q[(i + 1) % n][1]) / 2, hall) < .1
        g = [1.3 if mid(i) else 1.0 for i in range(n)]
        for i in range(n):
            L, u = E[i]; j = (i + 1) % n
            for s0, s1 in part[i]:
                c0 = turn(i) if s0 < 1 and part[i - 1] and part[i - 1][-1][1] > E[i - 1][0] - 1 and g[i] == g[i - 1] else None; c1 = turn(j) if s1 > L - 1 and part[j] and part[j][0][0] < 1 and g[i] == g[j] else None
                if s1 - s0 < 12 or s1 - s0 < REACH * g[i] * ((c0 or 0) + (c1 or 0)) + 2: continue
                out.append(((q[i][0] + u[0] * s0, q[i][1] + u[1] * s0), (q[i][0] + u[0] * s1, q[i][1] + u[1] * s1), REACH * g[i], SPRING * g[i], c0, c1))
    return out


def along(a, b, sec, mat):
    """solid with the cross section sec [(distance from the wall into the room, height)] from a to b"""
    L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = len(sec); v = [(c[0] - u[1] * d, c[1] + u[0] * d, z) for c in (a, b) for d, z in sec]
    f = [list(range(n)), list(range(2 * n - 1, n - 1, -1))] + [[i, n + i, n + (i + 1) % n, (i + 1) % n] for i in range(n)]; s = (v, f, [mat] * len(f))
    return s if not S.P.check(s) else (v, [q[::-1] for q in f], s[2])


def arc(w, h, n=8):
    """quarter of a barrel vault from the wall (0, LID - h) to the lid (w, LID): [(distance, height)]"""
    return [(w * (1 - math.cos(a)), LID + .3 - h + h * math.sin(a)) for a in [math.pi / 2 * k / n for k in range(n + 1)]]


def haunch(a, b, w, h, c0, c1, mat='cellar'):
    """the round face of one haunch; behind it is only wall and lid. Its courses run on from the wall under it"""
    L, u = frame(a, b); q = arc(w, h); q[0] = (-.3, q[0][1]); at = lambda d, z, e: (*((a[k] + u[k] * (c0 or 0) * d if e == 0 else b[k] - u[k] * (c1 or 0) * d) + (-u[1], u[0])[k] * d for k in (0, 1)), z); F = []; s = 0.0
    for (d0, z0), (d1, z1) in zip(q, q[1:]):
        l = math.dist((d0, z0), (d1, z1)); t = ((-u[1]) * (d1 - d0) / l, u[0] * (d1 - d0) / l, (z1 - z0) / l); p = at(d0, z0, 0); o = -sum(x * y for x, y in zip(p, t))
        F.append(([at(d0, z0, 0), at(d1, z1, 0), at(d1, z1, 1), at(d0, z0, 1)], mat, (*u, 0), (-t[0], -t[1], -t[2], -o - s - q[0][1]))); s += l
    for e, c in ((0, c0), (1, c1)):                                    # a free end shows its cut face
        if c is None: p = [at(d, z, e) for d, z in q] + [at(-.3, LID + .3, e)]; F.append((p[::-1] if e == 0 else p, mat, (-u[1], u[0], 0), (0, 0, -1)))
    return F


def arch(a, u, W, ends, spring, crown, mat='g_kerb', half=8.0, foot=(True, True), stones=9):
    """stone arch from the point a, W wide along the direction n = left of u, 2 * half deep along u: piers with plinth and impost, wedge stones with thin joints, a keystone. One skin without backs:
    what lies in wall and vault is not drawn, for faces half in a wall came out black. ends = ((w, h), (w, h)) of the haunch at either side"""
    n = (-u[1], u[0]); P = lambda d, z, s: (a[0] + n[0] * d + u[0] * s, a[1] + n[1] * d + u[1] * s, z); F = []; A, B, c = W / 2 - 6.0, crown - spring, W / 2; un, uz = (*n, 0), (0, 0, -1)
    def lid(d):
        z = LID
        for x, (w, h) in ((d, ends[0]), (W - d, ends[1])):
            if x < w: z = min(z, LID + .3 - h + h * math.sqrt(max(0.0, 1 - (1 - max(0.0, x) / w) ** 2)))
        return z
    def out(t):                                                         # from the arch line outward until it is in the wall or the vault
        d, z = c - A * math.cos(t), spring + B * math.sin(t); e = (-math.cos(t) / A, math.sin(t) / B); l = math.hypot(*e); e = e[0] / l, e[1] / l; s = 0.0
        while s < 60 and -.4 < d + e[0] * s < W + .4 and z + e[1] * s < lid(d + e[0] * s) + .4: s += .1
        return (d, z), (d + e[0] * s, z + e[1] * s), e
    T_ = np.linspace(0, math.pi, 721); q = np.array([(c - A * math.cos(t), spring + B * math.sin(t)) for t in T_]); S_ = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; key = 1.25; one = S_[-1] / (stones - 1 + key)
    cut = [0.0]
    for i in range(stones): cut.append(cut[-1] + one * (key if i == stones // 2 else 1))
    J = .35; at = lambda s: float(np.interp(s, S_, T_))
    for i in range(stones):
        mid = i == stones // 2; s0, s1 = cut[i] + (J if i else 0), cut[i + 1] - (J if i < stones - 1 else 0); ts = [at(s0 + (s1 - s0) * k / 3) for k in range(4)]; R = [out(t) for t in ts]; pr = 1.0 if mid else 0.0; dn = 2.2 if mid else 0.0
        I = [(p[0] - e[0] * dn, p[1] - e[1] * dn) for p, _, e in R]; O_ = [o for _, o, _ in R]; H = half + pr; r = (i * 37 % 11) * 9.0
        for sg in (-1, 1):
            for k in range(3): p = [P(*I[k], sg * H), P(*I[k + 1], sg * H), P(*O_[k + 1], sg * H), P(*O_[k], sg * H)]; F.append((p if sg > 0 else p[::-1], mat, (*un, r), (*uz, r * .7)))
        for k in range(3):
            l = math.dist(I[k], I[k + 1]); g = ((I[k + 1][0] - I[k][0]) / l, (I[k + 1][1] - I[k][1]) / l); g = (n[0] * g[0], n[1] * g[0], g[1]); F.append(([P(*I[k], -H), P(*I[k + 1], -H), P(*I[k + 1], H), P(*I[k], H)], mat, (*u, 0, r), (*g, r + l * k - sum(x * y for x, y in zip(P(*I[k], 0), g)))))
        if i < stones - 1:                                              # the mortar in the joint
            a0, a1 = out(at(cut[i + 1] - J)), out(at(cut[i + 1] + J)); h = half; k0, k1 = a0[0], a1[0]
            for sg in (-1, 1): p = [P(*k0, sg * h), P(*k1, sg * h), P(*a1[1], sg * h), P(*a0[1], sg * h)]; F.append((p if sg > 0 else p[::-1], 'cellar', un, uz))
            F.append(([P(*k0, -h), P(*k1, -h), P(*k1, h), P(*k0, h)], 'cellar', (*u, 0), un))
        if mid:                                                         # the cheeks of the keystone
            for k, sg in ((0, 1), (3, -1)): p = [P(*I[k], -H), P(*I[k], H), P(*O_[k], H), P(*O_[k], -H)]; F.append((p if sg > 0 else p[::-1], mat, (*u, 0), uz))
    base = FLOOR - .3; w = .3
    for e, down in enumerate(foot):
        D = (lambda d: d) if e == 0 else (lambda d: W - d)
        def ring(prof, r=0.0):                                          # prof [(depth, half width, height)] from below: three sides, the fourth is the wall
            for (d0, h0, z0), (d1, h1, z1) in zip(prof, prof[1:]):
                f = [[P(D(d0), z0, -h0), P(D(d0), z0, h0), P(D(d1), z1, h1), P(D(d1), z1, -h1)], [P(D(-w), z0, -h0), P(D(d0), z0, -h0), P(D(d1), z1, -h1), P(D(-w), z1, -h1)], [P(D(d0), z0, h0), P(D(-w), z0, h0), P(D(-w), z1, h1), P(D(d1), z1, h1)]]
                for k, p in enumerate(f): F.append((p if e else p[::-1], mat, (*u, 0, r) if k == 0 else (*un, r), (*uz, r)))
        if down: ring([(8, half + 1.6, base), (8, half + 1.6, FLOOR + 9), (6, half, FLOOR + 11)]); ring([(6, half, FLOOR + 11), (6, half, spring - 6)], 40.0)
        ring(([(6, half, spring - 6)] if down else [(.2, half - 3, spring - 14)]) + [(8.4, half + 1.4, spring - 3), (8.4, half + 1.4, spring - .2), (6, half, spring)], 90.0)
    return F


def pillar(c, yaw, mat='g_kerb'):
    """what turns the bare 36 u post of the plan into a pillar: plinth, necking ring, capital that opens to the lid"""
    def ring(r, z, k=2.2): return [(*q, z) for q in S.ccw([v for i in range(4) for v in corner(r, i, k)])]
    def corner(r, i, k): g = ((1, 1), (-1, 1), (-1, -1), (1, -1))[i]; e = [(g[0] * r, g[1] * (r - k)), (g[0] * (r - k), g[1] * r)]; e = e if i % 2 == 0 else e[::-1]; y = math.radians(yaw); return [(c[0] + x * math.cos(y) - v * math.sin(y), c[1] + x * math.sin(y) + v * math.cos(y)) for x, v in e]
    import town_parts as T
    prof = [[(21.5, FLOOR - 1), (21.5, FLOOR + 9), (18.6, FLOOR + 12)], [(18.7, LID - 33), (20, LID - 32), (20, LID - 29.5), (18.7, LID - 28.5)], [(18.3, LID - 28)] + [(18.3 + 15 * (1 - math.cos(a)), LID - 28 + 28.9 * math.sin(a)) for a in [math.pi / 2 * k / 5 for k in range(1, 6)]]]
    return [T.loft([ring(r, z) for r, z in q], [mat] * 8, (mat, mat)) for q in prof]


def sump(C, p, u, key, r=21.0):
    """where the runnel ends: a stone frame flush with its lips round an iron grating, low enough to walk over"""
    n = (-u[1], u[0]); at = lambda s, t, z: (p[0] + u[0] * s + n[0] * t, p[1] + u[1] * s + n[1] * t, z); L = []
    import town_parts as T
    def bar(s0, s1, t0, t1, z0, z1, mat, k=.8):
        q = [(s0, t0), (s1, t0), (s1, t1), (s0, t1)]; i = [(s0 + k, t0 + k), (s1 - k, t0 + k), (s1 - k, t1 - k), (s0 + k, t1 - k)]
        L.append(T.loft([[at(*c, z0) for c in q], [at(*c, z1 - k) for c in q], [at(*c, z1) for c in i]], [mat] * 4, (mat, mat)))
    o = -2.0; bar(o, o + 6, -r, r, FLOOR - 3, FLOOR + 2.4, 'g_kerb'); bar(o + 2 * r - 6, o + 2 * r, -r, r, FLOOR - 3, FLOOR + 2.4, 'g_kerb')
    for t in (-r, r - 6): bar(o + 6, o + 2 * r - 6, t, t + 6, FLOOR - 3, FLOOR + 2.4, 'g_kerb')
    bar(o + 6, o + 2 * r - 6, -r + 6, r - 6, FLOOR - 3, FLOOR + .4, 'soot', .2)
    for k in range(7): t = -r + 6 + (2 * r - 12) * (k + .5) / 7; bar(o + 6, o + 2 * r - 6, t - 1.1, t + 1.1, FLOOR + .2, FLOOR + 1.8, 'iron', .3)
    bar(o + r - 1.2, o + r + 1.2, -r + 6, r - 6, FLOOR + .2, FLOOR + 1.5, 'iron', .3); C.mesh(C.P.merge(*L), 'detail', key)


def bays(C):
    """the arches: across the drains and passages wherever both walls stand, about 150 u apart; in the hall from wall to pillar to pillar to wall -> [(point, direction of the way, width, haunches, feet, stones)]"""
    from shapely.geometry import LineString, Point
    U = C.cellar['region']; out = []; wells = [w['poly'] for w in C.cellar['wells']]; edge = U.boundary
    def free(c, n, most):
        g = U.intersection(LineString([(c[0] - n[0] * most, c[1] - n[1] * most), (c[0] + n[0] * most, c[1] + n[1] * most)])); g = min(getattr(g, 'geoms', [g]), key=lambda k: k.distance(Point(c)))
        t = sorted((x - c[0]) * n[0] + (y - c[1]) * n[1] for x, y in g.coords); return t[0], t[-1]
    for q in C.d['passages']:
        if q['id'] == 'vault_hall': continue
        ln, z, W = q['line'], q['z'], q['w']
        for k in range(len(ln) - 1):
            if z[k] != z[k + 1]: continue
            a, b = ln[k], ln[k + 1]; L, u = frame(a, b); n = (-u[1], u[0]); ok = []
            for t in np.arange(10, L - 9, 4.0):
                c = [(a[0] + u[0] * (t + e), a[1] + u[1] * (t + e)) for e in (-10, 0, 10)]; r = [free(p, n, W) for p in c]
                ok.append((t, all(abs(x + W / 2) < .7 and abs(y - W / 2) < .7 for x, y in r) and not any(S.dist(*c[1], w) < W / 2 + 12 for w in wells)))
            t0 = None
            for t, g in ok + [(L, False)]:
                if g and t0 is None: t0 = t
                if not g and t0 is not None:
                    m = max(1, round((last - t0) / 150)); at = np.linspace(t0 + 3, last - 3, m + 1) if last - t0 > 80 else [(t0 + last) / 2] if last > t0 else []
                    out += [((a[0] + u[0] * s - n[0] * W / 2, a[1] + u[1] * s - n[1] * W / 2), u, W, ((REACH, SPRING),) * 2, (True, True), 9) for s in at]; t0 = None
                last = t
    v = C.d['vault']; y = math.radians(v['yaw']); X_, Y_ = (math.cos(y), math.sin(y)), (-math.sin(y), math.cos(y)); hw = v['size'][1] / 2; cap = (15.0, 28.9); wall = (REACH * 1.3, SPRING * 1.3)
    loc = sorted(((p[0] - v['at'][0]) * X_[0] + (p[1] - v['at'][1]) * X_[1], (p[0] - v['at'][0]) * Y_[0] + (p[1] - v['at'][1]) * Y_[1]) for p in v['pillars']); w = lambda x, t: (v['at'][0] + X_[0] * x + Y_[0] * t, v['at'][1] + X_[1] * x + Y_[1] * t)
    for x in sorted({round(p[0] / 20) for p in loc}):
        r = sorted((p for p in loc if round(p[0] / 20) == x), key=lambda p: p[1])
        if len(r) != 2: continue
        x0 = (r[0][0] + r[1][0]) / 2; out += [(w(x0, -hw), X_, r[0][1] - 18 + hw, (wall, cap), (True, False), 9), (w(x0, r[0][1] + 18), X_, r[1][1] - r[0][1] - 36, (cap, cap), (False, False), 9), (w(x0, r[1][1] + 18), X_, hw - r[1][1] - 18, (cap, wall), (False, True), 9)]
    for t in sorted({round(p[1] / 20) for p in loc}):
        r = sorted(p for p in loc if round(p[1] / 20) == t)
        if len(r) == 2: m = (-Y_[0], -Y_[1]); out.append((w(r[0][0] + 18, (r[0][1] + r[1][1]) / 2), m, r[1][0] - r[0][0] - 36, (cap, cap), (False, False), 15))
    return out


def build(C):
    if not getattr(C, 'cellar', None): return
    region(C); hall = S.ccw(S.rect(C.d['vault']['at'], C.d['vault']['size'], C.d['vault']['yaw'])); R = C.cellar['rooms']; k = R.index(hall) if hall in R else 0; H, B = haunches(C), bays(C)
    for j in range(0, len(H), 10): skin(C, [haunch(*q) for q in H[j:j + 10]], 'vault/haunch%d' % (j // 10))
    for j in range(0, len(B), 4): skin(C, [arch(a, u, w, e, -111.0, LID - 7, foot=ft, stones=n) for a, u, w, e, ft, n in B[j:j + 4]], 'vault/ribs%d' % (j // 4), smooth=30.0)
    for a, u, w, *_ in B: C.solid(S.ccw([(a[0] + u[0] * s - u[1] * d, a[1] + u[1] * s + u[0] * d) for s, d in ((-9, 0), (9, 0), (9, w), (-9, w))]), LID - 10, LID, 'cellar arch', 'detail')       # the lamps keep clear of them
    for d in [q for q in C.d['passages'] if q['id'].startswith('drain')]:
        ln = [tuple(p) for p, z in zip(d['line'], d['z']) if z == FLOOR]; q = S.stations(ln, 40, S.cum(ln)[-1] - 20, 120); pts = [S.at_s(ln, s) for s in q]
        v, f, m = S.ribbon(pts, 26, [FLOOR - 3] * len(pts), [FLOOR + .6] * len(pts), 'g_mud'); n = sum(len(p) for p in f)
        M.write(C, v, f, m, [[(v[j][0] / 200, v[j][1] / 200) for j in p] for p in f], ([(1, 0, .9, 0)] * n, [(.5, .5, .5, 1)] * n), 'vault/%s_runnel' % d['id'], layer='detail')
        for o in (-15, 15): A, B_ = S.offsets(pts, abs(o)); e = A if o > 0 else B_; C.mesh(S.ribbon(e, 6, [FLOOR - 3] * len(e), [FLOOR + 2] * len(e), 'g_kerb'), 'detail', 'vault/%s_lip%d' % (d['id'], o > 0))
        for e, (p, r) in enumerate(((pts[0], pts[1]), (pts[-1], pts[-2]))): sump(C, p, frame(r, p)[1], 'vault/%s_sump%d' % (d['id'], e))
    for w in C.cellar['wells']:                                         # a coping of worn stone on the curb round a cellar stair
        if w.get('out') or w.get('curb', 0) < 20: continue
        p, t = w['poly'], w['top'] + w['curb']; cope = []
        for e in range(len(p)):
            a, b = p[e - 1], p[e]
            if math.dist(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), w['high']) < 8: continue
            L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = max(1, round(L / 46)); ext = lambda q: 0 if math.dist(q, w['high']) < w['w'] / 2 + 8 else 12
            s0, s1 = -ext(a), L + ext(b)
            for j in range(n): q0, q1 = [s0 + (s1 - s0) * (j + f) / n for f in (0, 1)]; cope.append(along((a[0] + u[0] * q0, a[1] + u[1] * q0), (a[0] + u[0] * q1, a[1] + u[1] * q1), [(-13.4, t - .2), (1.4, t - .2), (1.4, t + 1.6), (.5, t + 2.6), (-12.5, t + 2.6), (-13.4, t + 1.6)][::-1], 'sill'))
        if cope: C.mesh(C.P.merge(*cope), 'detail', 'vault/%s_coping' % w['id'])
    posts = [q for c in C.d['vault'].get('pillars', ()) for q in pillar(c, C.d['vault']['yaw'])]
    for name, s, layer in (('pillars', posts, 'detail'),):
        for j in range(0, len(s), 24): C.mesh(C.P.merge(*s[j:j + 24]), layer, 'vault/%s%d' % (name, j // 24))
    y = math.radians(C.d['vault']['yaw']); c, s = math.cos(y), math.sin(y); hl, hw = C.d['vault']['size'][0] / 2, C.d['vault']['size'][1] / 2; r = C.rng('vault'); at = C.d['vault']['at']
    for j, (a, b) in enumerate(((hl - 34, hw - 34), (-hl + 34, hw - 34), (hl - 34, -hw + 34), (-hl + 34, -hw + 34))):       # loose salt in the corners, low enough to walk over
        p = (at[0] + a * c - b * s, at[1] + a * s + b * c)
        if any(S.dist(*p, q) < 60 for i, q in enumerate(R) if i != k) or any(S.dist(*p, w['poly']) < 60 for w in C.cellar['wells']): continue
        n = 11; ring = [(p[0] + r.uniform(26, 33) * math.cos(2 * math.pi * i / n), p[1] + r.uniform(26, 33) * math.sin(2 * math.pi * i / n)) for i in range(n)]
        v = [(*q, FLOOR - 1) for q in ring] + [(p[0] + r.uniform(-6, 6), p[1] + r.uniform(-6, 6), FLOOR + 15)]
        C.mesh((v, [list(range(n - 1, -1, -1))] + [[i, (i + 1) % n, n] for i in range(n)], ['salt'] * (n + 1)), 'detail', 'vault/salt%d' % j)
    C.note('vault: %d haunches, %d arches' % (len(H), len(B)))
