"""ground_far.py: field plots in and round the play area, and the land between the play line and the sky box: rises, ditches, tracks, farm houses, woods, power line.

  extra(C)            -> height(X, Y) = design height, plus gentle rises beyond the play line (0 at the line, at the sky box and on the ways out)
  plots(C, L)         -> field plots [(polygon, class, direction of the furrows)], as large as roads, houses, water and banks leave room for
  ways(C)             -> far tracks and the ditches of the `edge` list, as (line, kind)
  vista(C)            houses, woods and power line of the `vista` list
No place is typed in: plots are found on a turned grid, tracks join the far houses. AI-generated (Claude) for skink52."""
import math, re
import numpy as np
from scipy import ndimage as ndi
import noise as N
import shapes as S
import ctx as X
import ground_mesh as M

DITCH_W, DITCH_D, DITCH_OFF, DITCH_WATER = 92.0, 58.0, 138.0, 34.0                 # half width, depth, distance from the play line, water line under the ground


def ss(a, b, x): t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def far_houses(C):
    """places of the far houses, moved off the water, the railway and the woods where the list puts one there"""
    if hasattr(C, 'far_at'): return C.far_at
    lines = [(q['line'], q.get('w', 460) / 2 + 330) for k in ('water', 'embankments') for q in C.d[k]] + [([q, q], 330) for v in C.d['vista'] if v['id'] == 'line' for q in v['at']]
    woods = [p for v in C.d['vista'] if v['id'] == 'woods' for p in v['poly']]; out = []
    lim = C.shell[3] - 260, C.shell[4] - 260; bd = C.d['boundary']
    def ok(x, y): return abs(x) < lim[0] and abs(y) < lim[1] and not S.inside(x, y, bd) and S.edge_dist(x, y, bd) > 400 and all(S.arc([tuple(map(float, c[:2])) for c in ln], (x,
            y))[1] > r if ln[0] != ln[1] else math.dist((x, y), ln[0]) > r for ln, r in lines) \
        and all(math.dist((x, y), c['at']) > 520 for c in C.d['crash']) and not any(S.inside(x, y, p) or S.edge_dist(x, y, p) < 220 for p in woods) and all(math.dist((x, y), c) > 420 for c in out)
    for q in [q for v in C.d['vista'] if v['id'] == 'houses' for q in v['at']]:
        out.append(next(((q[0] + r * math.cos(a), q[1] + r * math.sin(a)) for r in range(0, 1300, 40) for a in np.linspace(0, 2 * math.pi, 24, endpoint=False) if ok(q[0] + r * math.cos(a),
                q[1] + r * math.sin(a))), tuple(q)))
    m = sum(math.dist(p, q) > 1 for p, q in zip(out, [q for v in C.d['vista'] if v['id'] == 'houses' for q in v['at']])); C.far_at = out
    C.note('far houses: %d of %d moved off water, rails, wood or a mast' % (m, len(out))); return out


def extra(C):
    R = C.R; k = 8; x0, y0, _, x1, y1, _ = C.shell; xs, ys = np.arange(x0, x1 + 1, 64.0), np.arange(y0, y1 + 1, 64.0); Xs, Y = np.meshgrid(xs, ys); core = C.core
    inb = core.inside(Xs, Y, np.array(C.d['boundary'], float)); D = ndi.distance_transform_edt(~inb) * 64.0; E = np.minimum.reduce([Xs - x0, x1 - Xs, Y - y0, y1 - Y]); keep = np.ones(Xs.shape)
    def off(ln, a, b): keep[:] = np.minimum(keep, ss(a, b, core.line_dist(Xs, Y, np.array(ln, float)[:, :2])[0]))
    for e in C.d['embankments']: off(e['line'], 200, 620)
    for w in C.d['water']: off(w['line'], 330, 760)
    for q in far_houses(C) + [c['at'] for c in C.d['crash']] + [q for v in C.d['vista'] if v['id'] == 'line' for q in v['at']]: off([q, q], 220, 420)
    for o in C.d['landmarks']:
        if o.get('shape') != 'cone': c = C.core.centroid(C.core.poly_of(o)); off([c, c], 420, 700)
    for ln, kind in ways(C): off(ln, 150, 420)
    n = N.fbm(Xs / 1100, Y / 1100, np.full(Xs.shape, .5), 3, seed=21); n2 = N.fbm(Xs / 420, Y / 420, np.full(Xs.shape, .5), 3, seed=22)
    H = keep * ss(120, 700, D) * (30 * n2 + (.55 + .6 * n) * 120 * np.exp(-((E - 430) / 210) ** 2)); H *= ss(0, 200, E)
    def height(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); u, v = np.clip((x - x0) / 64, 0, H.shape[1] - 1.001), np.clip((y - y0) / 64, 0, H.shape[0] - 1.001); i, j = u.astype(int), v.astype(int)
        a, b = u - i, v - j; h = H[j, i] * (1 - a) * (1 - b) + H[j, i + 1] * a * (1 - b) + H[j + 1, i] * (1 - a) * b + H[j + 1, i + 1] * a * b; return C.ground(x, y) + h
    return height


# ---------------------------------------------------------------- ditches and tracks
def ways(C):
    if hasattr(C, 'far_ways'): return C.far_ways
    out = []; b = C.d['boundary']; core = C.core; sg = 1 if S.area(b) > 0 else -1; runs = []
    for e in C.d['edge']:
        if 'ditch' not in e['looks']: continue
        p, q = tuple(e['a']), tuple(e['b'])
        if runs and runs[-1][-1] == p: runs[-1].append(q)
        else: runs.append([p, q])
    for r in runs: A, B = S.offsets(r, DITCH_OFF); out.append((B if sg > 0 else A, 'ditch'))
    H = sorted(far_houses(C), key=lambda q: math.atan2(q[1], q[0])); bd = [(float(x), float(y)) for x, y in b]; rail = [e['line'] for e in C.d['embankments']] + [w['line'] for w in C.d['water']]
    for p, q in zip(H, H[1:] + H[:1]):                                     # a track from each far house to the next, where nothing lies between
        L = math.dist(p, q); u = ((q[0] - p[0]) / L, (q[1] - p[1]) / L); n = (-u[1], u[0]); pts = [(p[0] + u[0] * s, p[1] + u[1] * s) for s in np.linspace(150, L - 150, 9)]
        bow = min(60.0, (L - 300) * .12) * (1 if (p[0] * n[0] + p[1] * n[1]) > 0 else -1)      # neighbours close together: a nearly straight track, or its edge folds over itself
        pts = [(x + n[0] * bow * math.sin(k * math.pi / 8), y + n[1] * bow * math.sin(k * math.pi / 8)) for k, (x, y) in enumerate(pts)]
        if L < 420 or L > 2600 or any(S.inside(*c, bd) or S.edge_dist(*c, bd) < 260 for c in pts): continue
        if any(float(core.line_dist(np.array([c[0]]), np.array([c[1]]), np.array(ln, float)[:, :2])[0][0]) < 330 for c in pts for ln in rail): continue
        out.append((pts, 'track'))
    # the old main road goes on east
    x1 = C.shell[3]; E = C.d['roads']; pat = next(r for r in E if r['id'] == 'patrol_road'); main = next(r for r in E if r['id'] == 'border_road'); y = main['line'][0][1]
    a = min((q for q in pat['line']), key=lambda q: abs(q[1] - y)); out.append(([(a[0], a[1]), (a[0] + 420, y + 10), (x1, y + 150)], 'main')); C.far_ways = out; return out


# ---------------------------------------------------------------- field plots
def largest(free, most):
    """largest rectangle of free cells (i0, j0, i1, j1), at most `most` cells (long, wide)"""
    best = (0, None); h = np.zeros(free.shape[1], int)
    for j in range(free.shape[0]):
        h = np.where(free[j], h + 1, 0); st = []
        if not h.any() or most[0] * int(h.max()) <= best[0]: continue
        for i, c in enumerate(np.minimum(h, most[1]).tolist() + [0]):
            i0 = i
            while st and st[-1][1] >= c:
                i0, c0 = st.pop(); w = min(i - i0, most[0]); a = w * c0
                if a > best[0]: best = (a, (i0, j - c0 + 1, i0 + w, j + 1))
            st.append((i0, c))
    return best


def plots(C, L):
    """L = ground_look.Look: its distance rasters say what is free"""
    d = C.d; out = []; core = C.core; bd = np.array(d['boundary'], float); water = L.rel; bank = np.full(L.X.shape, 1e6)
    for e in d['embankments']: s = core.line_dist(L.X, L.Y, np.array(e['line'], float))[0]; bank = np.minimum(bank, s)
    line = core.line_dist(L.X, L.Y, bd, True)[0]; far = np.full(L.X.shape, 1e6)
    for q in far_houses(C) + [core.centroid(core.poly_of(o)) for o in d['landmarks'] if o.get('shape') != 'cone']: far = np.minimum(far, np.hypot(L.X - q[0], L.Y - q[1]))
    trees = np.zeros(L.X.shape, bool)
    for v in d['vista']:
        for p in v.get('poly', []) if v['id'] == 'woods' else []: trees |= core.inside(L.X, L.Y, np.array(p, float))
    grounds = np.zeros(L.X.shape, bool)
    for g in d['grounds']:
        if g['poly']: grounds |= core.inside(L.X, L.Y, np.array(g['poly'], float))
    gy, gx = np.gradient(ndi.gaussian_filter(L.sheet.astype(float), 2), L.c); slope = np.hypot(gx, gy); ditch = np.full(L.X.shape, 1e6)
    for ln, kind in ways(C): ditch = np.minimum(ditch, core.line_dist(L.X, L.Y, np.array(ln, float))[0] - (DITCH_W if kind == 'ditch' else 70))
    common = (L.road > 72) & (water > 60) & (bank > 215) & ~grounds & (ditch > 26); free_in = common & L.inb & (line > 40) & (L.solid > 58) & (L.track > 160) & (L.foot > 46)
    free_out = common & ~L.inb & (line > 60) & (far > 300) & ~trees & (slope < .34) & (L.salt < .02); r = C.rng('plots')
    for name, free, yaw, east, cell, most, least in (('w', free_in & (L.X < 0), 98, 0, 32, (28, 14), 40), ('e', free_in & (L.X > 0), 14, 1, 32, (40, 26), 40), ('ow', free_out & (L.X < 0),
            98, 0, 64, (26, 11), 24),
            ('oe', free_out & (L.X >= 0), 14, 1, 64, (32, 18), 24)):
        a = math.radians(yaw); c, s = math.cos(a), math.sin(a); U = 6400 if name[0] == 'o' else 4600; g = np.arange(-U, U, cell) + cell / 2; A, B = np.meshgrid(g, g)
        xs, ys = A * c - B * s, A * s + B * c
        F = L.at(ndi.minimum_filter(free, 1).astype(float), xs, ys) > .99; F &= (np.abs(xs) < C.shell[3] - 40) & (np.abs(ys) < C.shell[4] - 40)
        for k in range(90):
            n, q = largest(F, most)
            if not q or n < least or min(q[2] - q[0], q[3] - q[1]) < (6 if cell == 32 else 3): break
            F[q[1]:q[3], q[0]:q[2]] = False; m = 11.0 if cell == 32 else 16.0; lo, hi = (g[q[0]] - cell / 2 + m, g[q[1]] - cell / 2 + m), (g[q[2] - 1] + cell / 2 - m, g[q[3] - 1] + cell / 2 - m)
            wide = hi[1] - lo[1]; cut = [(lo[1], hi[1])]
            if not east and wide > 300: z = max(2, round(wide / 210)); cut = [(lo[1] + wide * i / z, lo[1] + wide * (i + 1) / z) for i in range(z)]            # west: strips of about 200 u
            t0 = r.randrange(3)
            for i, (v0, v1) in enumerate(cut):
                cls = ('stubble', 'plough', 'crop')[(i + t0) % 3] if not east else ('plough' if name == 'e' or r.random() < .62 else r.choice(('stubble', 'crop')))
                out.append((S.ccw([(u * c - v * s, u * s + v * c) for u, v in ((lo[0], v0), (hi[0], v0), (hi[0], v1), (lo[0], v1))]), cls, yaw))
    return out


# ---------------------------------------------------------------- what stands out there
def vista(C):
    r = C.rng('vista')
    for v in C.d['vista']:
        for i, at in enumerate(far_houses(C) if v['id'] == 'houses' else []): farm(C, 'vista/house%d' % i, at, r)
        for i, p in enumerate(v.get('poly', []) if v['id'] == 'woods' else []): wood(C, 'vista/wood%d' % i, S.ccw([tuple(q) for q in p]), r)
        if v['id'] == 'line': power(C, v['at'])


def farm(C, key, at, r):
    """house and barn round a yard: plain bodies under real roofs, a chimney"""
    import town_parts as T; roof = r.choice((('r_brown', 'r_eternit'), ('r_slate', 'r_tin'), ('r_brown', 'r_brown'))); yaw = r.choice((0, 15, 30, 75, 90)); a = math.radians(yaw); c, s = math.cos(a), math.sin(a)
    for k, (u, v, L, w, h, ridge, wall) in enumerate(((0, 0, r.choice((260, 300, 330)), r.choice((150, 170)), 176, 92, r.choice(('w_cream', 'e_grey', 'w_ochre', 'plaster_b'))), (r.choice((-190, 190)), r.choice((-30, 40)),
            r.choice((230, 280)), 130, 140, 80, r.choice(('brick', 'boards'))))):
        q = S.rect((at[0] + u * c - v * s, at[1] + u * s + v * c), (L, w), yaw + (90 if k else 0)); lo, hi = C.low(q); kk = '%s/%d' % (key, k); C.block(q, lo - 16, hi + h, wall, 'detail', kk)
        C.mesh(S.roof(S.grow(q, 10), hi + h, 'gable', ridge, roof[k], wall), 'detail', kk + '/roof'); K = T.Kit(C, kk + '/openings')
        for i in range(4):                                                                    # windows in two rows on the house, a gate and slits on the barn: flat, they are seen from 400 u and more
            sd = T.Side(q[i - 1], q[i], hi); n = max(1, int(sd.L / (74 if not k else 110)))
            for j in range(n):
                x = sd.L * (j + .5) / n
                if k: K.add('deco', sd.box(x - 26, x + 26, -1, .8, -14, 92, 'planks_d', 'btulr') if i == 0 and j == n // 2 else sd.box(x - 7, x + 7, -1, .8, 96, 116, 'soot', 'btulr')); continue
                door = i % 2 == 0 and j == n // 2 and sd.L > 200
                for z0, z1 in ((-4, 82) if door else (34, 80), (112, 154)): K.add('deco', sd.box(x - 19, x + 19, -1, .7, z0 - 3, z1 + 3, 'frame', 'btulr'), sd.box(x - 15, x + 15, -1, 1.3, z0, z1, 'planks_d' if door and z0 < 0 else 'pane', 'btulr'))
        K.write()
        if not k: p = S.rect((at[0] + c * L * .28, at[1] + s * L * .28), (26, 26), yaw); C.mesh(S.prism(p, hi + h + 30, hi + h + ridge + 34, 'brick'), 'detail', kk + '/chimney')


CARD = ('models/props/de_nuke/hr_nuke/foliage/cedar_tree_card_01.vmdl', 580)                # the same conifer as crossed cards, 8 triangles: third row and behind
NEAR_WOOD = 1500.0                                       # u from the play line: nearer than this a wood shows real trees


def wood(C, key, p, r):
    """spruces: the stock conifer of the map's own trees in the front rows that face the play area, whole cones along the other edges, inside one cone each, close enough to hide the ground"""
    from town_marks import TREE, WINTER
    import ground_look as LK
    bd = C.d['boundary']; stock = (WINTER if LK.SNOW and C.own else TREE)['dark'][0] if C.look != 'grey' else None; props = 0
    sh = C.shell; p = S.grow(p, -60); b = S.bounds(p); T = []; n = 118.0; row = 0; y = b[1]
    while y < b[3]:
        for i in range(int((b[2] - b[0]) / n) + 1):
            q = (b[0] + (i + .5 * (row % 2)) * n + r.uniform(-26, 26), y + r.uniform(-26, 26))
            if S.inside(*q, p) and abs(q[0]) < sh[3] - 80 and abs(q[1]) < sh[4] - 80: T.append((q, S.edge_dist(*q, p)))
        y += n * .87; row += 1
    s = []
    for q, e in T:
        z = C.surf(*q); h = r.uniform(330, 500)
        if stock and e < 330 and S.edge_dist(*q, bd) < NEAR_WOOD:
            m = stock if e < 150 else CARD; k = h * r.uniform(.8, 1.04) / m[1]; g = r.uniform(.78, 1.0); C.prop(m[0], (*q, z - 6), r.uniform(0, 360), k, '%s/tree%d' % (key, props), '0', rendercolor=' '.join('%d' % (int(v) * g) for v in stock[4].split())); props += 1
            continue
        c = r.uniform(.8, 1.15) * (1.0 if e > 90 else 1.12); lay = ((.06, .50, .21), (.34, .78, .15), (.60, 1.0, .10)) if e < 130 else ((.12, 1.0, .25),)
        s += [(cone8(q, z + h * a, z + h * b_, w * h, 7 if e < 130 else 6), c * (.72 + .4 * a)) for a, b_, w in lay]
    for k in range(0, len(s), 60): dark(C, s[k:k + 60], '%s/trees%d' % (key, k // 60))
    if props: C.note('%s: %d stock conifers in the front rows, %d cones behind' % (key, props, len(T) - props))


def dark(C, shapes, key, layer='deco'):
    v, f, _ = S.P.merge(*[s for s, _ in shapes]); T = 40.0 * X.GREY['floor'][2] if C.look == 'grey' else 200.0; uv, tint = [], []
    for s, c in shapes: tint += [(.46 * c, .62 * c, .54 * c, 1.0)] * sum(len(q) for q in s[1])
    for q in f: a = [v[i] for i in q]; uv.append([((c[0] + c[1]) / T, (c[1] - c[2]) / T) for c in a])
    M.write(C, v, f, ['g_field'] * len(f), uv, ([(.8, 0, 0, 0)] * len(tint), tint), key, layer=layer)


def cone8(at, z0, z1, r, n=7):
    v = [(*q, z0) for q in S.ngon(at, r, n, at[0] * .01)] + [(at[0], at[1], z1)]; f = [list(range(n - 1, -1, -1))] + [[i, (i + 1) % n, n] for i in range(n)]; return v, f, ['crown'] * len(f)


def power(C, pts):
    """steel masts with three cables: a lattice stands in as four legs and arms"""
    tops = []
    for i, q in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]; yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        z = min(C.surf(q[0] + u, q[1] + v) for u in (-40, 40) for v in (-40, 40)); s = []
        n = (-math.sin(math.radians(yaw)), math.cos(math.radians(yaw)))
        for u in (-1, 1):
            for v in (-1, 1): lo, hi = S.rect((q[0] + 34 * u, q[1] + 34 * v), (8, 8)), S.rect((q[0] + 7 * u, q[1] + 7 * v), (8, 8)); s.append(loft(lo, hi, z - 12, z + 620))
        for k, h in enumerate((430, 520, 600)): s.append(S.prism(S.rect(q, (10, (230, 190, 130)[k]), yaw), z + h, z + h + 10, 'corrugated'))
        C.mesh(S.P.merge(*s), 'detail', 'vista/mast%d' % i); tops.append([(q[0] + n[0] * w, q[1] + n[1] * w, z + h - 14) for h, w in ((430, 110), (430, -110), (520, 90), (520, -90), (600, 0))])
    for i, (a, b) in enumerate(zip(tops, tops[1:])):
        for k, (p, q) in enumerate(zip(a, b)):
            st = np.linspace(0, 1, 9); ln = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for t in st]; z = [p[2] + (q[2] - p[2]) * t - 70 * 4 * t * (1 - t) for t in st]
            C.mesh(S.ribbon(ln, 2.5, z, [c + 2.5 for c in z], 'black'), 'deco', 'vista/cable%d_%d' % (i, k))


def loft(lo, hi, z0, z1, m='corrugated'):
    n = len(lo); return [(*q, z0) for q in lo] + [(*q, z1) for q in hi], [list(range(n - 1, -1, -1)), list(range(n, 2 * n))] + [[i, (i + 1) % n, n + (i + 1) % n,
            n + i] for i in range(n)], [m] * (n + 2)
