"""town.py: houses (closed bodies and the 22 open ones), gate rooms, roofs over places, walls, cover, rail cars, landmarks, trees, posts, the edge of the map
and everything under the ground of mg_coldfront (two storm drains, the Vault, two cellar stairs).

  plan(C)   works out the cellar, cuts its stair wells out of the terrain (C.holes), keeps doors free (C.reserve)
  build(C)  writes it all; every solid thing also goes into C.solid
Simple first body in plain boxes. What the builder adds is listed in PLAN.md section 9. AI-generated (Claude) for skink52."""
import math, re
import shapes as S
import town_parts as T, town_mats, town_own, town_house as H, town_marks as M, town_walls as W, town_cover as O

WALL, STOREY, SLAB = 12.0, 144.0, 12.0                   # wall of an open house, floor to floor, floor thickness
SILL, HEAD, UP_SILL, UP_HEAD = 44.0, 92.0, 36.0, 96.0    # windows: ground floor as tools/layout_core sees them, upper floor over its own floor
DEEP, LID = -200.0, -70.0                                # floor and ceiling under the ground
RISE, TREAD = 12.0, 16.0


def house(C, i): b = C.d['buildings'][i]; return b, S.ccw(C.core.poly_of(b)), float(C.R.bz[i])


# ---------------------------------------------------------------- plan
def plan(C):
    town_mats.check(C)
    C.cellar = dict(rooms=[], wells=[]); W = C.cellar['wells']; R = C.cellar['rooms']
    for p in C.d['portals']:
        a, b = p['top'], p['bottom']
        W.append(dict(id=p['id'], poly=S.ccw(S.strip(a, b, p['w'])), top=C.ground(*a), high=tuple(a), low=tuple(b), w=p['w'], curb=p['curb'], out=True))
    v = C.d['vault']; hall = S.ccw(S.rect(v['at'], v['size'], v['yaw'])); R.append(hall); ends = {}
    for q in C.d['passages']:
        ln, z = q['line'], q['z']
        if q['id'] == 'vault_hall': continue
        for k in range(len(ln) - 1):
            if z[k] == z[k + 1]: pad = [0.0 if S.inside(*ln[j], hall) else q['w'] / 2 for j in (k, k + 1)]; R.append(S.ccw(S.strip(ln[k], ln[k + 1], q['w'], *pad)))
        for e in (ln[0], ln[-1]):
            for i, b in enumerate(C.d['buildings']):
                if b.get('enter') and S.inside(*e, house(C, i)[1]): ends.setdefault(i, []).append(tuple(e))
    for i, es in sorted(ends.items()):
        w = cellar_stair(C, i, es)
        if not w: C.note('RED no room for a cellar stair in ' + C.d['buildings'][i]['id']); continue
        W.append(w); R += [S.ccw(S.strip(e, w['low'], 96, 48, 48)) for e in es if math.dist(e, w['low']) > 8]
    C.holes += [w['poly'] for w in W]
    for w in W: C.reserve(S.grow(w['poly'], 60), 'stair ' + w['id'])
    C.reserve(S.rect((967.7, -309.1), (46, 46), -6), 'free corner of E1')      # a guest sits here later (entity compile): v12 had a counter on it
    for i, b in enumerate(C.d['buildings']):
        for d in b.get('doors') or []: C.reserve(S.rect(d[:2], (d[2] + 24, d[2] + 24), b.get('yaw', 0)), 'door ' + b['id'])


def cellar_stair(C, i, ends):
    """best place for a straight stair, 64 wide, from an open house down to z -200: inside the walls, clear of doors and of the stair to the upper floor.
    Tried from comfortable to tight: (tread, landing at the top, distance to a door)"""
    b, p, z = house(C, i); n = math.ceil((z - DEEP) / RISE); w = 64.0; st = (b.get('inside') or {}).get('stair'); x0, y0, x1, y1 = S.bounds(p)
    other = S.grow(S.ccw(S.rect(st['at'], st['size'], st['yaw'])), 6) if st else None
    yaws = sorted({round(math.degrees(math.atan2(p[k][1] - p[k - 1][1], p[k][0] - p[k - 1][0])) % 360, 1) for k in range(len(p))})
    def fits(q, near):
        rim = [tuple((q[k - 1][c] * (4 - t) + q[k][c] * t) / 4 for c in (0, 1)) for k in range(4) for t in range(4)]
        return all(S.inside(*c, p) and S.edge_dist(*c, p) > WALL for c in rim) and not (other and S.touch(q, other)) and all(S.dist(d[0], d[1], q) > near for d in b['doors'])
    for tread, land, near in ((TREAD, 56, 72), (TREAD, 44, 60), (14, 44, 60), (14, 40, 48), (13, 40, 40)):
        L = n * tread; best = None
        for yaw in yaws:
            ux, uy = math.cos(math.radians(yaw)) * L / 2, math.sin(math.radians(yaw)) * L / 2
            for gx in range(int(x0), int(x1), 8):
                for gy in range(int(y0), int(y1), 8):
                    lo, hi = (gx - ux, gy - uy), (gx + ux, gy + uy); s = sum(math.dist(e, lo) for e in ends)
                    if (best is None or s < best[0] - 1e-6) and fits(S.ccw(S.strip(lo, hi, w + 24, 2, land)), near): best = (s, lo, hi)
        if best:
            if tread < TREAD: C.note('cellar stair in %s: treads of %d u only' % (b['id'], tread))
            return dict(id='cellar_' + b['id'], poly=S.ccw(S.strip(best[1], best[2], w)), top=z, high=best[2], low=best[1], w=w, curb=44.0, out=False, tread=tread)


# ---------------------------------------------------------------- under the ground
def cellar(C):
    R, W = C.cellar['rooms'], C.cellar['wells']; rooms = [(r, None) for r in R] + [(w['poly'], w) for w in W]; polys = [r for r, _ in rooms]; out, k = [], 0
    for i, (p, w) in enumerate(rooms):
        for e in range(len(p)):
            # outside = right of a -> b
            a, b = p[e - 1], p[e]; L = math.dist(a, b); ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L; n = max(2, int(L / 4)); s = [(k + 0.5) * L / n for k in range(n)]
            free = [not any(j != i and S.inside(a[0] + ux * t + uy * 1.5, a[1] + uy * t - ux * 1.5, q) for j, q in enumerate(polys)) for t in s]; runs, t0 = [], 0
            for t in range(1, n + 1):
                if t == n or free[t] != free[t0]: runs.append((t0 * L / n, t * L / n, free[t0])); t0 = t
            entry = w and math.dist(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), w['high']) < 8
            for s0, s1, open_ in runs:
                top = LID if w is None else w['top'] - 0.3 if entry else w['top'] + w['curb']; bot = DEEP - 8 if open_ else LID
                if top - bot < 1: continue
                s0, s1 = s0 - (WALL if s0 < 1 and open_ else 0), s1 + (WALL if s1 > L - 1 and open_ else 0)
                q = S.ccw([(a[0] + ux * s + uy * t, a[1] + uy * s - ux * t) for s, t in ((s0, 0), (s1, 0), (s1, WALL), (s0, WALL))]); out.append(S.prism(q, bot, top, 'cellar'))
                C.solid(q, bot, top, 'cellar wall')
    for k in range(0, len(out), 24): T.mesh(C, C.P.merge(*out[k:k + 24]), 'world', 'cellar/walls%d' % (k // 24))
    b = [S.bounds(p) for p in polys]; x0, y0 = [math.floor(min(q[k] for q in b) / 64 - 1) * 64 for k in (0, 1)]
    x1, y1 = [math.ceil(max(q[k] for q in b) / 64 + 1) * 64 for k in (2, 3)]; np = C.core.np
    X, Y = np.meshgrid(np.arange(x0, x1 + 1, 64.0), np.arange(y0, y1 + 1, 64.0), indexing='ij')
    near = {(c, d): any(S.dist(c, d, p) < 60 for p in polys) for c in X[:, 0] + 32 for d in Y[0] + 32}
    def skip(c): return not near.get((c[0][0] + 32, c[0][1] + 32), False)
    T.mesh(C, S.sheet(X, Y, 0 * X + DEEP, lambda x, y: 'slab', (), skip), 'world', 'cellar/floor', closed=False)
    T.mesh(C, S.sheet(X, Y, 0 * X + LID, lambda x, y: 'cellar', [w['poly'] for w in W], skip, flip=True), 'world', 'cellar/lid', closed=False)
    for p in polys: C.floor(p, DEEP, 'cellar')
    for w in W:
        n = math.ceil((w['top'] - DEEP) / RISE); d = math.dist(w['low'], w['high']); t = n * w.get('tread', TREAD) / d
        low = [w['high'][k] + (w['low'][k] - w['high'][k]) * min(1.0, t) for k in (0, 1)]
        T.mesh(C, S.stair(low, w['high'], w['w'], DEEP, w['top'], 'slab', steps=n), 'world', 'cellar/%s/stair' % w['id'])
        if w['out']:                                                     # sheet roof on posts over the first steps
            far = [w['high'][k] + (w['low'][k] - w['high'][k]) * 0.6 for k in (0, 1)]; q = S.ccw(S.strip(w['high'], far, w['w'] + 40))
            C.block(q, w['top'] + 110, w['top'] + 116, 'corrugated', 'detail', 'cellar/%s/roof' % w['id'])
            for k, c in enumerate(S.grow(q, -8)): C.block(S.rect(c, (8, 8)), C.surf(*c) - 8, w['top'] + 110, 'boards', 'detail', 'cellar/%s/post%d' % (w['id'], k))
    for k, c in enumerate(C.d['vault']['pillars']): C.block(S.rect(c, (36, 36), C.d['vault']['yaw']), DEEP, LID, 'cellar', 'world', 'cellar/pillar%d' % k)


# ---------------------------------------------------------------- houses
def gate_doors(C):
    """the upper door from a gate tower into the room over the street: same place as the tower's street door"""
    out = []
    for r, h in (('gate_room_w', 'gate_w'), ('gate_room_e', 'gate_e')):
        room = next(q for q in C.d['rooms'] if q['id'] == r); b = next(q for q in C.d['buildings'] if q['id'] == h)
        d = min(b['doors'], key=lambda d: S.edge_dist(d[0], d[1], C.core.poly_of(room))); out.append(dict(room=r, house=h, x=d[0], y=d[1], floor=room['floor']))
    return out


def build(C):
    C.gate_doors = gate_doors(C); cellar(C)
    for i, b in enumerate(C.d['buildings']): (H.ruin if b.get('state') == 'ruin' else M.SPECIAL.get(b['id']) or (H.opened if b.get('enter') else H.closed))(C, i)
    for r in C.d['rooms']: M.gate_room(C, r)
    for i, b in enumerate(C.d['buildings']):
        if 'sluice' in b.get('note', ''): M.wheel_at_mill(C, i)
    W.walls(C); O.cover(C); O.railcars(C); O.booths(C); M.landmarks(C); M.canopies(C); W.posts(C); M.trees(C); W.edge(C)
    if C.own and not C.quick: town_own.finish(C)
