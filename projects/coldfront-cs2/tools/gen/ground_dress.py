"""ground_dress.py: what lies and grows on the ground of mg_coldfront in the full look: tank tracks, tyre marks, oil, fallen leaves, weeds at hedge feet, walls, field edges and ditches.

  build(C)    after the terrain (it cuts its marks out of the finished sheet, so they lie exactly on it) and after town, play and light (it keeps clear of what they placed; the ground pass runs first, so town pieces are known from the plan's rasters)
Marks are csgo_static_overlay meshes LIFT over the ground with the pictures of ground_own.py; without --own there are none (the stock ones show as squares or tile badly).
Plants are stock props whose material has no vertex animation (dry grass of cbble, weeds of nuke), so nothing sways beside a path. None is taller than PLANT_H, none stands on a foot route,
a tank way, a road, a flag place or a spawn, none is solid, none throws a shadow: they hide nobody and cost no light. No distance fade by default (DESIGN 13, fixed rules: a prop with a fade becomes an object
of its own and leaves the merged batch); FADE = (start, end) writes the keys if the test map says otherwise. Not seen in CS2. AI-generated (Claude) for skink52."""
import math
import numpy as np
import ctx as X
import shapes as S
import ground_mesh as M, ground_look as LK, ground_own as GO

LIFT, PLANT_H, PLANTS, FADE = .4, 30.0, 1400, None
NK = 'models/props/de_nuke/hr_nuke/foliage/'
# model: (path, height, length along its long side, which is the y axis, triangles, colour against the green of the picture)
DRY, TALL, STRIP, SHORT = (('models/de_cbble/cbble_foliage/cbble_dry_grass.vmdl', 20, 20, 114, '226 210 178'),), ((NK + 'tall_weeds_01.vmdl', 43, 47, 180, '206 176 128'),), \
    ((NK + 'weed_cluster_01.vmdl', 8, 138, 318, '205 185 140'), (NK + 'weed_cluster_04.vmdl', 8, 94, 118, '205 185 140')), ((NK + 'short_grass_01.vmdl', 12, 31, 44, '214 196 150'),)


def mid(a, b): return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2


class Marks:
    """pieces of the ground's own faces under a quad, a little higher, with texture places of their own"""
    def __init__(self, C):
        self.C = C; T = C.sheet; self.B = M.Bins(); self.out = {}; self.n = {}; self.tr = []; self.later = []
        for q, k in T.kept: v = [(T.V[i][0], T.V[i][1], T.Z[i] - T.deep.get(i, 0.0)) for i in k]; self.B.put(S.bounds([c[:2] for c in v]), (v, q.z))

    def quad(self, kind, p, uv, skip=(), thin=None):
        """p = four corners in the order of uv = their texture places. Texture places are mixed from the two sides, so a bent strip stays whole.
        thin = (k0, k1, corners): the length is drawn in to k0 of its width at its start and k1 at its end, these are its corners then; its picture is drawn in with it, from side to side"""
        a = np.array([[x, y, x * y, 1.0] for x, y in p]); c = S.centre(p); p0 = [(x - c[0], y - c[1]) for x, y in p]; a = np.array([[x / 64, y / 64, x * y / 4096, 1.0] for x, y in p0])
        W = np.linalg.lstsq(a, np.array(uv, float), rcond=None)[0]; q = S.ccw(list(thin[2] if thin else p)); b = S.bounds(q); key = (kind, int(c[0] // 1024), int(c[1] // 1024)); o = self.out.setdefault(key, ([], [], []))
        for v, cls in self.B.near(b):
            if cls in skip: continue
            w = S.bounds([c_[:2] for c_ in v])
            if not (w[0] < b[2] and w[2] > b[0] and w[1] < b[3] and w[3] > b[1]): continue
            for i in range(1, len(v) - 1):                                                          # triangles: a face of five corners need not be flat
                t = [v[0], v[i], v[i + 1]]
                if abs(S.area([k[:2] for k in t])) < .5: continue
                f = np.linalg.solve(np.array([[k[0] - c[0], k[1] - c[1], 1.0] for k in t]), np.array([k[2] for k in t])); r = S.ccw([k[:2] for k in t])
                for g, h in zip(q, q[1:] + q[:1]): r = S.clip(r, g, h)
                if not S.alive(r, 1.0): continue
                j = len(o[0]); o[0].extend((x, y, float(f @ (x - c[0], y - c[1], 1)) + LIFT) for x, y in r); o[1].append(list(range(j, j + len(r))))
                t_ = [tuple(np.array([(x - c[0]) / 64, (y - c[1]) / 64, (x - c[0]) * (y - c[1]) / 4096, 1]) @ W) for x, y in r]
                if thin: k = [max(.02, thin[0] + (thin[1] - thin[0]) * min(1, max(0, (a_ - uv[0][0]) / (uv[1][0] - uv[0][0])))) for a_, _ in t_]; t_ = [(a_, min(1.0, max(0.0, .5 + (v_ - .5) / k_))) for (a_, v_), k_ in zip(t_, k)]
                o[2].append(t_)

    def strip(self, kind, line, half, along, across, skip=(), step=48.0, keep=None):
        """a band along a line; across = (v at its right edge, v at its left edge)"""
        ln = [tuple(map(float, q[:2])) for q in line]; L = S.cum(ln)[-1]; st = S.stations(ln, 0, L, step); pts = [S.at_s(ln, s) for s in st]
        if len(pts) < 2: return
        A, B = S.offsets(pts, half); w = None
        ok = [not keep or bool(keep(*mid(pts[i], pts[i + 1]))) for i in range(len(pts) - 1)]
        if kind == 'd_edge':                                                                # earth runs out to a point where it ends: cut square it showed as a ruler's edge. One length alone is left out
            g = [0.0 if not (i and ok[i - 1]) or i == len(pts) - 1 or not ok[i] else 1.0 for i in range(len(pts))]
            if ok and all(ok) and math.dist(pts[0], pts[-1]) < 1: g = [1.0] * len(pts)
            w = [v * (1 if min(g[max(0, i - 1)], g[min(len(g) - 1, i + 1)]) else .72) for i, v in enumerate(g)]; A_, B_ = [[(p[0] + (q[0] - p[0]) * max(k, .02), p[1] + (q[1] - p[1]) * max(k, .02)) for p, q, k in zip(pts, e, w)] for e in (A, B)]; ok = [k and max(w[i], w[i + 1]) > 0 for i, k in enumerate(ok)]
        for i in range(len(pts) - 1):
            if not ok[i]: continue
            if kind == 'w_tracks': self.tr.append((A[i], A[i + 1], B[i + 1], B[i], st[i], st[i + 1], along, across, skip, id(ln))); self.n[kind] = self.n.get(kind, 0) + 1; continue
            self.quad(kind, [B[i], B[i + 1], A[i + 1], A[i]], [(st[i] / along, across[0]), (st[i + 1] / along, across[0]), (st[i + 1] / along, across[1]), (st[i] / along, across[1])], skip, (max(w[i], .02), max(w[i + 1], .02), [B_[i], B_[i + 1], A_[i + 1], A_[i]]) if w and min(w[i], w[i + 1]) < 1 else None); self.n[kind] = self.n.get(kind, 0) + 1

    def fade(self, off):
        """tank tracks in snow are laid last: none where a drift or a ridge lies, and the first and last piece of each run fades out (upper row of the picture)"""
        q = [t for t in self.tr if not (off and off([(t[0][0] + t[2][0]) / 2, (t[0][1] + t[2][1]) / 2]))]; self.tr = []
        cut = [not k or q[k - 1][9] != q[k][9] or abs(q[k - 1][5] - q[k][4]) > 1 for k in range(len(q))] + [True]; a = 0; pos = []
        for k in range(len(q)):
            if cut[k]: a = k; b = next(j for j in range(k + 1, len(q) + 1) if cut[j])
            pos.append((k - a, b - 1 - k))                                                    # pieces before and behind it in its run
        for (a0, a1, b1, b0, s0, s1, al, ac, skip, line), (i, j) in zip(q, pos):
            if i + j < 3: continue                                                             # shorter than two ends
            u, v = (s0 / al, s1 / al), ac
            if min(i, j) < 2: u = (.375 - .1875 * i, .1875 - .1875 * i) if i < 2 else (.1875 - .1875 * j, .375 - .1875 * j); v = (ac[0] - .33, ac[1] - .33)         # both ends fade over 96 u
            self.quad('w_tracks', [b0, b1, a1, a0], [(u[0], v[0]), (u[1], v[0]), (u[1], v[1]), (u[0], v[1])], skip)

    def patch(self, kind, at, size, yaw, skip=()):
        p = S.rect(at, (size, size), yaw); self.quad(kind, p, [(0, 1), (1, 1), (1, 0), (0, 0)], skip); self.n[kind] = self.n.get(kind, 0) + 1

    def cell(self, name, at, yaw, k=1.0):
        """a piece of the road picture (winter_mats.ROAD), laid when it is known where snow with thickness lies"""
        self.later.append((name, tuple(at), yaw, k))

    def lay(self, off):
        import winter_mats as WM
        for name, at, yaw, k in self.later:
            x0, y0, w, h, uw, uh = WM.ROAD[name]
            if off and off(list(at)): continue
            u0, u1, v0, v1 = (x0 + 1) / 2048, (x0 + w - 1) / 2048, (y0 + 1) / 2048, (y0 + h - 1) / 2048; self.quad('w_road', S.rect(at, (uw * k, uh * k), yaw), [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]); self.n[name] = self.n.get(name, 0) + 1
        self.later = []

    def ruts(self, line, half, skip, keep, step=64.0):
        """tyre prints in slush along a wheel line; the first and the last 128 u of each stretch fade out (lower half of the picture)"""
        ln = [tuple(map(float, q[:2])) for q in line]; st = S.stations(ln, 0, S.cum(ln)[-1], step); pts = [S.at_s(ln, s) for s in st]
        if len(pts) < 5: return
        A, B = S.offsets(pts, half); ok = [bool(keep(*mid(pts[i], pts[i + 1]))) for i in range(len(pts) - 1)] + [False]; a = None
        for i, g in enumerate(ok):
            if g and a is None: a = i
            if g or a is None: continue
            if i - a >= 5:
                for j in range(a, i):
                    u0, u1, v0, v1 = st[j] / 512, st[j + 1] / 512, 0.0, .5; e = [j - a, i - 1 - j]
                    if min(e) < 2: v0, v1 = .5, 1.0; u0, u1 = (.25 - .125 * e[0], .125 - .125 * e[0]) if e[0] < 2 else (.125 - .125 * e[1], .25 - .125 * e[1])
                    self.quad('w_ruts', [B[j], B[j + 1], A[j + 1], A[j]], [(u0, v0 + .002), (u1, v0 + .002), (u1, v1 - .002), (u0, v1 - .002)], skip); self.n['w_ruts'] = self.n.get('w_ruts', 0) + 1
            a = None

    def write(self, off=None):
        f = 0; self.fade(off); self.lay(off)
        for (kind, i, j), (v, q, uv) in sorted(self.out.items()):
            if q: M.write(self.C, v, q, [kind] * len(q), uv, None, 'mark/%s_%d,%d' % (kind, i, j), layer='deco'); f += sum(len(k) - 2 for k in q)
        self.C.note('ground marks: ' + ', '.join('%s %d' % k for k in sorted(self.n.items())) + '; %d meshes, %d triangles' % (len(self.out), f))


def marks(C):
    K = Marks(C); L = C.gl; d = C.d; r = C.rng('marks'); hard = ('sett', 'market', 'asphalt', 'slab', 'base', 'line'); bd = d['boundary']; free = lambda x, y: C.R.water[int((y - C.R.y0) / 8), int((x - C.R.x0) / 8)] < C.surf(x, y) - 4
    snow = L.snow and 'w_tracks' in X.MATS
    for t in d['tank_routes']:                                                                # two treads 112 u apart over open ground; on stone only what they carry along
        ln = [q[:2] for q in t['line']]
        for e in (-56, 56): K.strip('w_tracks' if snow else 'd_tracks', S.offsets(ln, e)[0], 21 if snow else 26, 256 if snow else 128, (.336, .664) if snow else (.29, .71), hard, keep=free)
    soft_ = [o for o in d['roads'] if o['surface'] in ('dirt', 'gravel')]; near_ = lambda x, y: any(S.arc([k[:2] for k in o['line']], (x, y))[1] < 620 for o in soft_) or any(math.dist((x, y), b['at']) < 1500 for b in d['bases'].values())
    for q in d['roads'] if not (snow and 'w_ruts' in X.MATS) else ():                          # tyres carry earth onto the hard roads near every lane and yard
        if q['surface'] not in ('asphalt', 'slab', 'cobble'): continue
        ln = [k[:2] for k in q['line']]; soft = [o for o in d['roads'] if o['surface'] in ('dirt', 'gravel')]
        def near(x, y): return free(x, y) and any(S.arc([k[:2] for k in o['line']], (x, y))[1] < 620 for o in soft) or any(math.dist((x, y), b['at']) < 1500 for b in d['bases'].values())
        for e in (-78, 78): K.strip('w_tyres' if snow else 'd_tyres', S.offsets(ln, e)[0], 48, 512 if snow else 128, (.0, 1.0), ('field', 'dirt', 'mud', 'lane', 'ditch', 'plough', 'stubble', 'crop'), step=64, keep=near)
    if snow and 'w_ruts' in X.MATS: roadwork(C, K, r, free, near_)
    for q in d['tank_parks'] + d['repair']:
        for _ in range(3): K.patch('d_oil', (q['at'][0] + r.uniform(-90, 90), q['at'][1] + r.uniform(-60, 60)), r.uniform(44, 96), r.uniform(0, 360))
    if 'd_edge' in X.MATS:                                                                    # where a yard, a street or a road ends, earth lies over the line
        for g in d['grounds']:
            if len(g['poly']) > 2 and g['id'] in ('farm_yard', 'mill_quay', 'market', 'alleys', 'rail_yard', 'crossing', 'gate_street_w', 'gate_street_e', 'base_w', 'base_e'):
                p = [tuple(map(float, k)) for k in g['poly']]; K.strip('d_edge', p + p[:1], 46, 104, (0, 1), ('line',), step=52, keep=(lambda x, y: free(x, y) and LK.thin(x, y) and float(L.at(L.road, x, y)) > 30 and float(L.at(L.steep, x, y)) < .45) if snow else free)
        for q in d['roads']:
            if q['surface'] not in ('asphalt', 'slab', 'cobble'): continue
            ln = [k[:2] for k in q['line']]
            for e in (-1, 1): K.strip('d_edge', S.offsets(ln, e * (q['w'] / 2 + 8))[0], 42, 96, (0, 1), ('line', 'market'), step=48, keep=lambda x, y: free(x, y) and float(L.at(L.rim, x, y)) > 40 and (not snow or LK.thin(x, y)) and float(L.at(L.steep, x, y)) < .45 and not any(o is not q and S.arc(o['line'], (x, y))[1] < o['w'] / 2 + 24 for o in d['roads']))      # the picture is square: 192 along and 68 across pulled it into brown streaks
    if 'd_edge' in X.MATS:                                                                    # thrown-out earth lies over the broken edge of a shell hole: no cut line
        import ground_break as GB
        for at, rad, _ in GB.places(C)[0]: p = GB.rim(C, at, rad); K.strip('d_edge', p + p[:1], 34, 80, (0, 1), step=32, keep=free)
    ruins = [S.centre(C.core.poly_of(b)) for b in d['buildings'] if b.get('state') == 'ruin']; done = []
    if snow: import winter; winter.steps(C, K, free)                                              # boot prints along the foot routes
    def leaves(x, y, s):
        if not S.inside(x, y, bd) or not free(x, y) or any(math.dist((x, y), q) < 330 for q in ruins) or any(math.dist((x, y), q) < 150 for q in done): return
        done.append((x, y))
        if snow: return                                                                      # they lie under the snow; a few brown ones at the walls below
        K.patch('d_leaves', (x, y), s, r.uniform(0, 360), ('ballast',))
    import town_marks as TM
    for t in (q for q in C.R.items if q['kind'] == 'tree' and not TM.burnt(C, q['at'])):                                   # under each tree and downwind of it (the wind comes from the west)
        x, y = t['at']; leaves(x + r.uniform(-30, 40), y + r.uniform(-30, 30), 256); leaves(x + r.uniform(150, 230), y + r.uniform(-60, 60), 230)
    for w in d['walls']:                                                                      # drifts at the foot of hedges and field walls
        if w['h'] < 110 and S.cum([q[:2] for q in w['line']])[-1] > 160 and r.random() < .45: x, y = S.at_s([q[:2] for q in w['line']], S.cum([q[:2] for q in w['line']])[-1] * r.uniform(.25, .75)); leaves(x, y, 210)
    if snow and 'w_leaves' in X.MATS:
        for w in d['walls']:
            ln = [q[:2] for q in w['line']]; T_ = S.cum(ln)[-1]
            if T_ > 160 and r.random() < .16: x, y = S.at_s(ln, T_ * r.uniform(.2, .8)); K.patch('w_leaves', (x, y), 120, r.uniform(0, 360), ('ballast',))
    if snow: L.snow.marks = K                                                                 # winter.ground() writes them when the drifts lie
    else: K.write()


def roadwork(C, K, r, free, near):
    """a street from close by: tyre prints in the slush of both wheel lines, manholes that thaw the snow round them, gullies at the kerb, tar patches, a mended trench, sealed cracks"""
    import ground_rail as RL
    L = C.gl; d = C.d; at = lambda A, x, y: float(L.at(A, x, y)); rail = L.near(list(RL.rails(C).values()), 300.0); soft = ('field', 'dirt', 'mud', 'lane', 'ditch', 'plough', 'stubble', 'crop', 'yard', 'salt', 'ballast'); hard = [q for q in d['roads'] if q['surface'] in ('asphalt', 'slab', 'cobble')]; done = []
    clear = lambda x, y: free(x, y) and S.inside(x, y, d['boundary']) and at(rail, x, y) > 124; lines = {q['id']: [tuple(k[:2]) for k in q['line']] for q in d['roads']}; other = lambda q, x, y, e=0.0: any(o['id'] != q['id'] and S.arc(lines[o['id']], (x, y))[1] < o['w'] / 2 + e for o in d['roads'])
    rank = {r_['tag']: i for i, r_ in enumerate(C.sheet.roads)}; over = lambda q, x, y: any(o['id'] != q['id'] and rank.get(o['id'], 0) > rank.get(q['id'], 0) and S.arc(lines[o['id']], (x, y))[1] < o['w'] / 2 - 8 for o in d['roads'])      # where another street lies on top the prints stop and fade: laid over each other they were dark boxes
    for q in hard:
        for e in (-74, 74): K.ruts(S.offsets(lines[q['id']], e)[0], 32, soft, lambda x, y: clear(x, y) and at(L.snow.roof, x, y) < .5 and not over(q, x, y))
    def put(name, q, s, t, turn=0.0, k=1.0, gap=90.0):
        ln = lines[q['id']]; (x, y), (x2, y2) = S.at_s(ln, s), S.at_s(ln, s + 6); a = math.atan2(y2 - y, x2 - x); p = (x - math.sin(a) * t, y + math.cos(a) * t)
        if not clear(*p) or other(q, *p, 10) or any(math.dist(p, o) < gap for o in done) or (name != 'gully' and at(L.solid, *p) < 40): return
        done.append(p); K.cell(name, p, math.degrees(a) + turn, k)
    for q in hard:
        T = S.cum(lines[q['id']])[-1]; town = lambda s: math.hypot(*S.at_s(lines[q['id']], s)) < 1750; stone = q['surface'] == 'cobble'; s = r.uniform(120, 260)
        while s < T - 80:
            if town(s) and q['surface'] != 'slab':
                put('cover', q, s, r.choice((-1, 1)) * r.uniform(4, 26), r.uniform(0, 360))
                if r.random() < .55: put('valve', q, s + r.uniform(50, 90), r.choice((-1, 1)) * r.uniform(60, 92), r.uniform(-20, 20))
                for e in (-1, 1): put('gully', q, s + r.uniform(120, 190), e * (q['w'] / 2 - 15))
            s += r.uniform(420, 600)
        if q['surface'] == 'slab': continue
        s = r.uniform(60, 200)
        while s < T - 100:
            u = r.random(); t = r.choice((-1, 1)) * r.uniform(66, 84)
            if stone: put('tar_b' if u < .5 else 'tar_a', q, s, t, r.choice((0, 180)) + r.uniform(-3, 3), 1.0, 130) if u < .7 else None
            else: put('seal' if u < .36 else 'tar_a' if u < .58 else 'tar_b' if u < .78 else 'trench', q, s, t, r.choice((0, 180)) + r.uniform(-2, 2), 1.0, 120)
            s += r.uniform(300, 620) if stone else r.uniform(170, 340)


def markers(C):
    """white posts with a black band beside the country roads, one every 300 u on both sides, as they stood on both sides of the border. Too thin to hide or to stop anyone: not solid"""
    import breaks, props_out as PO
    if not PO.ready(C) or 'marker' not in PO._J: return
    L = C.gl; d = C.d; r = C.rng('markers'); at = lambda A, x, y: float(L.at(A, x, y)); n = 0; flags = [(f['at'], f['r']) for f in d['flags']]; bases = [b['poly'] for b in d['bases'].values()]; inn = [S.ccw(C.core.poly_of(b)) for b in d['buildings']]
    for q in d['roads']:
        if q['surface'] not in ('asphalt', 'slab'): continue
        ln = [tuple(k[:2]) for k in q['line']]; T = S.cum(ln)[-1]; s = 90.0
        while s < T - 20:
            (x, y), (x2, y2) = S.at_s(ln, s), S.at_s(ln, min(T, s + 8)); a = math.atan2(y2 - y, x2 - x); s += 300
            for e in (-1, 1):
                p = (x - math.sin(a) * e * (q['w'] / 2 + 20), y + math.cos(a) * e * (q['w'] / 2 + 20))
                if math.hypot(*p) < 1350 or not S.inside(*p, d['boundary']) or at(L.road, *p) < 12 or at(L.foot, *p) < 44 or at(L.track, *p) < 100 or at(L.solid, *p) < 12 or at(L.steep, *p) > .5 or any(math.dist(p, o) < f * .8 for o, f in flags) or any(S.inside(*p, o) for o in bases + inn): continue
                if C.R.water[int((p[1] - C.R.y0) / 8), int((p[0] - C.R.x0) / 8)] > C.surf(*p) - 3 or C.may_dress(S.rect(p, (12, 12)), 24) or breaks.near(d, p, 60): continue
                C.prop(PO.ext('marker')[0], (*p, C.surf(*p) - .5), (math.degrees(a) + r.uniform(-7, 7)) % 360, 1.0, 'marker/%d' % n, '0', tilt=(r.uniform(-3.5, 3.5), r.uniform(-3.5, 3.5)), rendercolor='224 222 214'); n += 1
    C.note('road posts: %d' % n)


def plants(C):
    global DRY, TALL, STRIP, SHORT
    L = C.gl; keep_ = (DRY, TALL, STRIP, SHORT)
    if L.snow: DRY = ((*DRY[0][:4], '206 196 184'),); TALL = ((*TALL[0][:4], '150 112 80'),); STRIP = SHORT = DRY                # December: the green weeds and the short grass are gone, dry stalks stand out of the snow, brown and thin
    try: plants_(C, 520 if L.snow else PLANTS)
    finally: DRY, TALL, STRIP, SHORT = keep_


def plants_(C, most):
    L = C.gl; d = C.d; r = C.rng('plants'); n, tris, full = {}, 0, 0; seen = {}; flags = [(f['at'], f['r']) for f in d['flags']]; spawns = [s['at'] for f in d['flags'] for s in f['spawns']]; bases = [b['poly'] for b in d['bases'].values()]; inn = [S.ccw(C.core.poly_of(b)) for b in d['buildings'] if b.get('state') != 'ruin']
    at = lambda A, x, y: float(L.at(A, x, y))
    def put(what, x, y, yaw, h, wall=False):
        """h = wanted height. A strip at a wall's foot lies along it; everything else is turned by chance"""
        nonlocal tris, full
        if sum(n.values()) >= most: full += 1; return
        if not S.inside(x, y, d['boundary']) or at(L.road, x, y) < 16 or at(L.foot, x, y) < 40 or at(L.track, x, y) < 105 or (not wall and at(L.solid, x, y) < 10) or any(math.dist((x, y), a) < q * .8 for a, q in flags): return
        if any(math.dist((x, y), a) < 70 for a in spawns) or any(S.inside(x, y, p) for p in bases + inn) or C.R.water[int((y - C.R.y0) / 8), int((x - C.R.x0) / 8)] > C.surf(x, y) - 3: return
        c = (int(x // 40), int(y // 40))
        if any((c[0] + i, c[1] + j) in seen for i in (-1, 0, 1) for j in (-1, 0, 1)) and not wall: return
        m = what[r.randrange(len(what))]; s = min(PLANT_H, h) / m[1]; foot = S.rect((x, y), (12, max(12, .7 * m[2] * s)), yaw); t = C.may_dress(foot, 24)
        if t: return
        z = min(C.surf(*q) for q in foot); seen[c] = 1; dz = (C.surf(*mid(foot[2], foot[3])) - C.surf(*mid(foot[0], foot[1]))); g = r.uniform(.86, 1.0); kv = {}
        e = C.prop(m[0], (x, y, max(z, C.surf(x, y) - 5) - 1.2 * s), yaw, s, 'plant/%d' % sum(n.values()), '0', disableshadows='1', rendercolor=' '.join('%d' % (int(v) * g) for v in m[4].split()), **kv)
        if FADE: X.G.props_of(e).set('fademindist', '%g' % FADE[0]); X.G.props_of(e).set('fademaxdist', '%g' % FADE[1])
        k = m[0].split('/')[-1][:-5]; n[k] = n.get(k, 0) + 1; tris += m[3]
    for w in d['walls']:                                                                       # feet of hedges, field walls, fences: strips on both sides, taller stuff here and there
        ln = [tuple(q[:2]) for q in w['line']]; T = S.cum(ln)[-1]; s = r.uniform(20, 90); far_ = 3.0 if L.snow else 1.0
        while s < T - 10:
            (x, y), (x2, y2) = S.at_s(ln, s), S.at_s(ln, min(T, s + 8)); a = math.degrees(math.atan2(y2 - y, x2 - x)); e = r.choice((-1, 1)) * (w['t'] / 2 + r.uniform(4, 9)); q = (x - math.sin(math.radians(a)) * e, y + math.cos(math.radians(a)) * e)
            soft = at(L.rim, *q) > 0 and not any(g['poly'] and S.inside(*q, g['poly']) for g in d['grounds'] if g['id'] in ('market', 'alleys', 'mill_quay', 'crossing', 'gate_street_w', 'gate_street_e')); u = r.random()
            if soft: put(STRIP if u < .62 else DRY if u < .84 else TALL, *q, a - 90 + (0 if u < .62 else r.uniform(0, 360)), 8 if u < .62 else r.uniform(14, 24) if u < .84 else r.uniform(20, PLANT_H), u < .62)
            s += r.uniform(80, 210) * far_
    for p, cls, yaw in C.gl_plots:                                                             # the unploughed strip between two fields
        if not S.inside(*S.centre(p), d['boundary']): continue
        for a, b in zip(p, p[1:] + p[:1]):
            T = math.dist(a, b); s = r.uniform(10, 60)
            while s < T: k = s / T; put(DRY if r.random() < .6 else TALL if r.random() < .4 else SHORT, a[0] + (b[0] - a[0]) * k + r.uniform(-9, 9), a[1] + (b[1] - a[1]) * k + r.uniform(-9, 9), r.uniform(0, 360), r.uniform(12, 28)); s += r.uniform(46, 130)
    for q in d['roads'] + [dict(line=ln, w=130, surface='ditch') for ln, k in __import__('ground_far').ways(C) if k == 'ditch']:                    # verges
        ln = [tuple(k[:2]) for k in q['line']]; T = S.cum(ln)[-1]; s = 0
        while s < T: (x, y), (x2, y2) = S.at_s(ln, s), S.at_s(ln, min(T, s + 8)); u = math.atan2(y2 - y, x2 - x); e = r.choice((-1, 1)) * (q['w'] / 2 + 22 + abs(r.gauss(0, 34))); put(DRY if r.random() < .7 else SHORT, x - math.sin(u) * e, y + math.cos(u) * e, r.uniform(0, 360), r.uniform(10, 22)); s += r.uniform(60, 170)
    for _ in range(2200):                                                                      # loose tufts on open grass, thicker where the ground is worn
        b = S.bounds(d['boundary']); x, y = r.uniform(b[0], b[2]), r.uniform(b[1], b[3])
        if at(L.earth, x, y) < .85 and at(L.solid, x, y) > 30 and at(L.rim, x, y) > 60 and at(L.n2, x, y) > .08: put(SHORT if r.random() < .55 else DRY, x, y, r.uniform(0, 360), r.uniform(9, 18))
    C.note('plants: %d props, %d triangles (%s)%s' % (sum(n.values()), tris, ', '.join('%s %d' % q for q in sorted(n.items())), '; limit reached, %d left out' % full if full else ''))


def toes(C):
    """foot of the stone-faced field banks: earth washed and shovelled up against the stones, fallen stones in it, dead grass. The wall used to end in a ruled line on the snow. On the sides that look into the wind; the
    others have the drift of winter.ground(). Made of the ground's own material with the ground's own paint along its rim, so the earth goes over into the field. Solid, at most 22 u high, never steeper than a man walks"""
    import winter, town_walls as W, town_parts as T, town_yard as Y, breaks
    from town_cover import Fr
    if not winter.on(C) or not getattr(C, 'gl', None) or not C.gl.snow: return
    K = winter.Keep(C); B = winter.Bag(C, 'banktoe', 'detail'); n = m = g = 0; L = C.gl; kit = {}; have = __import__('own_addon').staged() | __import__('own_addon').built() if C.own else set(); G = ['models/coldfront/banks/cf_b_foot_%s.vmdl' % k for k in 'abc']; G = [k for k in G if k in have]
    for w in C.d['walls']:
        if W.style(C, w)[0] != 'bank': continue
        line = [tuple(map(float, p[:2])) for p in w['line']]; half = w['t'] / 2.0; r = C.rng('ground/toe/' + w['id'])
        for a, b in S.spans(S.cum(line)[-1], [(S.arc(line, q)[0], q[2]) for q in w.get('gaps', ())]):
            for sd in (-1, 1):
                ln = [S.at_s(line, s) for s in S.stations(line, a + 6, b - 6, 24)]; ln = ln if sd < 0 else ln[::-1]                # the field on its right hand
                foot = S.offsets(ln, half - 1.5)[1]
                def good(x, y):
                    i = min(range(len(foot)), key=lambda k: math.dist(foot[k], (x, y))); u = np.subtract(foot[min(i + 1, len(foot) - 1)], foot[max(i - 1, 0)]); u = u / max(1e-6, np.linalg.norm(u)); o = (u[1], -u[0])
                    return o[0] + .15 * abs(o[1]) < .10 and K.ok(x + o[0] * 24, y + o[1] * 24, 16, 34, 70, 8) and not breaks.near(C.d, (x, y), 60)
                for t in winter.runs(foot, good, 24, 70):
                    st = S.cum(t); T_ = st[-1]; f, e2, q2 = winter.wob(r, 5, 70, 260), winter.wob(r, 5, 34, 110), winter.wob(r, 4, 120, 420); O = S.offsets(t, 1.0)[1]; P = []; E = []
                    for s, p, o in zip(st, t, O):
                        k = math.sin(min(1.0, s / 46, (T_ - s) / 46) * math.pi / 2) if T_ > 0 else 0; h = k * max(3.0, min(22.0, 11.5 + 8 * f(s) + 3 * e2(s))); wide = max(20.0, h * 2.1 + 14 + 10 * q2(s)) * (.5 + .5 * k); u = (o[0] - p[0], o[1] - p[1]); row = []
                        for c, y in ((-.05, 1.0), (.18, .86 + .08 * e2(s + 9)), (.42, .52 + .10 * f(2 * s)), (.72, .17 + .05 * e2(2 * s)), (.96, .03), (1.12, 0)): x_, y_ = p[0] + u[0] * wide * c, p[1] + u[1] * wide * c; row.append((x_, y_, C.surf(x_, y_) + (h * y + .4 if y else -1.5)))
                        P.append(row); E.append(.5 + .42 * q2(s + 60) + .22 * e2(s + 20))
                    c = P[len(P) // 2][5]; mat = L.snow.under(c[0], c[1]); mat = mat if mat in ('g_field', 'g_dirt', 'g_mud') else 'g_dirt'; col = np.array(LK.CLS['dirt'][1]) * .9
                    sh = lambda i, j: max(0.0, min(1.0, E[i] + (-.42, -.28, .04, .26, .2, 0)[j]))
                    winter.seam(B, mat, P, lambda i, j: j >= 4 or i in (0, len(P) - 1), [(.95, float(winter.WM.paint_for(mat, sh(i, j))), .25 * (1 - sh(i, j)), 0)[:3] for i in range(len(P)) for j in range(6)], 6, lambda i, j: tuple(float(v) for v in col * (1 - .8 * sh(i, j)) + np.array(winter.WHITE) * .8 * sh(i, j))); n += 1
                    for _ in range(int(T_ / 58)):                                                       # stones that came out of the facing
                        i = r.randrange(1, len(P) - 1); j = r.choice((1, 2, 2, 3, 3, 4)); q = P[i][j]; e = r.uniform(4.5, 11) * (1 if j < 4 else .7); c = (int(q[0] // 1024), int(q[1] // 1024)); kk = kit.setdefault(c, T.Kit(C, 'ground/toestones%d,%d' % c, smooth=50.0)); Y.boulder(kk, Fr((q[0] + r.uniform(-6, 6), q[1] + r.uniform(-6, 6)), r.uniform(0, 180), q[2] - e * .28), 0, 0, e, e * r.uniform(.65, .9), e * r.uniform(.5, .8), r, 'deco', 7); m += 1
                    s = r.uniform(30, 70)
                    while G and s < T_ - 40:
                        p, q = S.at_s(t, s), S.at_s(t, s + 4); i = min(range(len(st)), key=lambda k: abs(st[k] - s)); z = P[i][2]; C.prop(r.choice(G), (z[0], z[1], z[2] - 2.0), math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])), r.uniform(.85, 1.1), 'toe/%s/%d' % (w['id'], g), '0', disableshadows='1'); g += 1; s += r.uniform(95, 210)
    for k in kit.values(): k.write()
    C.note('field banks: %d lengths of earth at their foot in %d meshes, %d fallen stones, %d tufts of make_banks.py' % (n, B.write(), m, g))


def build(C):
    if C.look != 'full' or not hasattr(C.sheet, 'kept'): return
    if 'd_tracks' in X.MATS: marks(C)
    else: C.note('ground marks: none without ground_own.py')
    markers(C); plants(C)
