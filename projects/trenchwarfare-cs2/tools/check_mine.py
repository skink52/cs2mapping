"""Checks of the new mines on the patched map itself (not on the plan): a standing player is walked through everything on a 4-u voxel grid of all solid triangles, prop hulls and clips; routes and times; lamps; how props sit; triangles.
usage: python check_mine.py <region.pkl of the patched map (mine_survey.py)> <out.json> [--ways]          about 5 minutes, 1.5 GB; --ways only the plan of the walkways (ways(), 2 minutes, 0.7 GB); exit code 1 with a fault
  ways(), 27 Dec 2026: every gap 20 to 40 wide at body height is a fault unless mine_plan.GAPS_OK gives its reason; a body 40 wide goes through every way the plan opens (OPEN); the rails meet, the tubs stand on them and nothing else does; one looks through
  both peek holes; the longest views; the bots' ways out of the charge room (and that src/modules/00_config.js has the same ones); nav seeds; every name the charge needs.
  hangs(), second round: a board has a wall or a beam behind it and nothing before it, a lamp has a roof or a beam over it, furniture is solid, and no slit is open to the eye but shut to a man. skink52's own props count too where they stand on the rails.
  sits(), third round: lining that leaves its wall, what stands in the clay or has a post in it, what hangs over the floor; CS2's own models in their real shape (mine_plan.stock). AI-generated (Claude) for skink52."""
import collections, heapq, json, math, os, pickle, re, sys, time
import numpy as np
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import mine_paths as MP                                    # noqa: E402
import mine_plan as P, look_lib as L                       # noqa: E402
L.ROOTS[:] = [MP.NEW, os.path.join(L.OUT, 'props', 'addon'), MP.ROOM] + L.ROOTS          # as a deploy will leave them: this step's, the mended props, the room's
P.stock(L)          # skink52's barrels, crates and wheelbarrow with their real size and shape
S = 4.0; X0, X1, Y0, Y1, Z0, Z1 = -2340.0, 2340.0, -2000.0, -560.0, -412.0, 140.0
NX, NY, NZ = int((X1 - X0) / S), int((Y1 - Y0) / S), int((Z1 - Z0) / S)
SOLID = ('blend_mud', 'tw_mine_clay', 'tw_mine_roof')


@njit(cache=True)
def vox(G, T, s, x0, y0, z0):
    for t in range(len(T)):
        a, b, c = T[t, 0], T[t, 1], T[t, 2]; e1 = np.sqrt(((b - a) ** 2).sum()); e2 = np.sqrt(((c - a) ** 2).sum()); e3 = np.sqrt(((c - b) ** 2).sum()); n = int(max(e1, e2, e3) / 2.6) + 1
        for i in range(n + 1):
            for j in range(n + 1 - i):
                u, v = i / n, j / n; p = a + (b - a) * u + (c - a) * v; x, y, z = int((p[0] - x0) / s), int((p[1] - y0) / s), int(math.floor((p[2] - z0) / s))
                if 0 <= x < G.shape[0] and 0 <= y < G.shape[1] and 0 <= z < G.shape[2]: G[x, y, z] = 1


def fill(G, V_):
    """a convex body into the grid"""
    from scipy.spatial import ConvexHull
    try: h = ConvexHull(V_)
    except Exception: return
    lo, hi = V_.min(0), V_.max(0); i0 = np.maximum(((lo - [X0, Y0, Z0]) / S).astype(int), 0); i1 = np.minimum(((hi - [X0, Y0, Z0]) / S).astype(int) + 1, [NX, NY, NZ])
    if (i1 <= i0).any(): return
    g = np.stack(np.meshgrid(*[np.arange(a, b) for a, b in zip(i0, i1)], indexing='ij'), -1).reshape(-1, 3); c = (g + .5) * S + [X0, Y0, Z0]; k = (c @ h.equations[:, :3].T + h.equations[:, 3] < .4).all(1); g = g[k]; G[g[:, 0], g[:, 1], g[:, 2]] = 2


@njit(cache=True)
def stand(B, H, up):
    """for every column the cells where a man of H cells can stand: B solid under him, free above"""
    nx, ny, nz = B.shape; O = np.zeros((nx, ny, nz), np.uint8)
    for x in range(nx):
        for y in range(ny):
            f = 0
            for z in range(nz - 1, 0, -1):
                f = 0 if B[x, y, z] else f + 1
                if f >= H and B[x, y, z - 1]: O[x, y, z] = 1
    return O


@njit(cache=True)
def walk(B, O, H, up, sx, sy, sz, D):
    """Dijkstra over standing places: D = way in units from the start; a step up of `up` cells, any drop"""
    nx, ny, nz = B.shape; heap = [(0.0, sx, sy, sz)]; D[sx, sy, sz] = 0.0
    while heap:
        d, x, y, z = heapq.heappop(heap)
        if d > D[x, y, z] + 1e-3: continue
        for i in range(-1, 2):
            for j in range(-1, 2):
                if i == 0 and j == 0: continue
                a, b = x + i, y + j
                if a < 0 or b < 0 or a >= nx or b >= ny: continue
                c = -1
                for k in range(min(z + up, nz - H - 1), 0, -1):                # highest place he can step on
                    if O[a, b, k]: c = k; break
                    if k <= z and B[a, b, k]: break
                if c < 0: continue
                ok = True
                for k in range(z, max(z, c) + H):
                    if k < nz and B[x, y, k] : ok = False; break
                if not ok: continue
                for k in range(c, max(z, c) + H):
                    if k < nz and B[a, b, k]: ok = False; break
                if not ok: continue
                n = d + S * math.sqrt(i * i + j * j)
                if n < D[a, b, c] - 1e-3: D[a, b, c] = n; heapq.heappush(heap, (n, a, b, c))


def load(path):
    d = pickle.load(open(path, 'rb')); G = np.zeros((NX, NY, NZ), np.uint8); n = collections.Counter(); T = []
    for m in d['mesh']:
        if m['P'] is None: continue
        ms = ' '.join(m['mats']); lo, hi = m['lo'], m['hi']
        if hi[0] < X0 or lo[0] > X1 or hi[1] < Y0 or lo[1] > Y1: continue
        if m['ent'] is not None or m['vg'] in ('tw_mud', 'tw_craters') or m['phys'] == 'none': continue
        if 'playerclip' in ms: fill(G, m['P'].astype(float)); n['clips'] += 1
        elif any(k in ms for k in SOLID): q = m['P'][m['T']].astype(float); k = (q[..., 0].max(1) > X0) & (q[..., 0].min(1) < X1) & (q[..., 1].max(1) > Y0) & (q[..., 1].min(1) < Y1) & (q[..., 2].min(1) < Z1); T.append(q[k]); n['world triangles'] += int(k.sum())
    vox(G, np.concatenate(T), S, X0, Y0, Z0); blk = []
    for e in d['ent']:
        o = e['o']; mo = e['kv'].get('model') or ''
        if e['cls'] not in ('prop_static', 'prop_dynamic') or e['kv'].get('solid') in ('0', 'SOLID_NONE') or not (X0 < o[0] < X1 and Y0 < o[1] < Y1 and Z0 - 40 < o[2] < Z1): continue
        if e['kv'].get('targetname') == 'undergroundopen': blk.append(o); continue
        if e['vg'] == 'tw_start': continue
        R = L.rot(e['a']); sc = np.array(e['s'], float); f = L.find(mo); hs = []
        if f:
            import re
            for x in re.findall(r'filename\s*=\s*"([^"]+\.smd)"', open(f, encoding='utf-8', errors='ignore').read()):
                if 'hull' in x or 'phys' in x: q = L.find(x); hs += [L.smd(q).reshape(-1, 3)] if q else []
        else:
            b = L.bounds(mo)
            if mo in L._H: hs = L._H[mo]
            elif b: hs = [np.array([[x, y, z] for x in (b[0][0], b[1][0]) for y in (b[0][1], b[1][1]) for z in (b[0][2], b[1][2])], float)]
        for h in hs: fill(G, (h * sc) @ R.T + o); n['prop hulls'] += 1
    return d, G, n, blk


# ================================================================ 27 Dec 2026: the plan of the walkways, measured on the solid shapes themselves (2 u grid and exact outlines, not voxels)
GS, GX0, GX1, GY0, GY1 = 2.0, -2320., 2320., -1960., -880.; GNX, GNY = int((GX1 - GX0) / GS), int((GY1 - GY0) / GS); LO, HI = 18.0, 72.0          # body height: over a step, under the top of the head
CX, CY = GX0 + (np.arange(GNX) + .5) * GS, GY0 + (np.arange(GNY) + .5) * GS
SKIN = ('mine_lag', 'mine_set', 'mine_crumbs', 'mine_cable', 'mine_pipe', 'mine_head', 'revet', 'tk_mine', 'sign', 'mine_blocker')          # wall skin: behind the 9 u clip
OPEN = [  # the ways the plan opens: name, window (x0, y0, x1, y1), from, to. A body 40 wide must get from one to the other inside the window
    ('hall: low wall and pump', (64, -1770, 126, -1680), (94, -1690), (94, -1755)), ('hall: tub on its side and stairs', (140, -1625, 226, -1530), (170, -1540), (170, -1615)), ('hall: along the north wall', (100, -1480, 320, -1328), (116, -1366), (295, -1360)),
    ('front: barricade and hoist', (-74, -1610, 74, -1490), (-46, -1510), (46, -1510)), ('front: hoist and pump', (-110, -1716, 110, -1666), (-60, -1692), (60, -1692)), ('front: post at the peek hole', (14, -1388, 170, -1326), (116, -1362), (40, -1361)),
    ('inner way: south of the tub', (590, -1490, 740, -1428), (605, -1455), (725, -1455)), ('inner way: north of the tub', (590, -1388, 740, -1326), (605, -1361), (725, -1361)), ('inner way: between the two screens', (430, -1488, 530, -1328), (420, -1408), (540, -1408)),
    ('bend: behind the wall with the hole', (958, -1500, 1026, -1328), (990, -1485), (990, -1400)), ('charge room: west door', (958, -1426, 1084, -1326), (985, -1380), (1050, -1380)), ('charge room: west of the charge', (1106, -1424, 1154, -1200), (1130, -1395), (1130, -1205)),
    ('charge room: east of the charge', (1246, -1424, 1302, -1190), (1274, -1395), (1274, -1210)), ('charge room: round the west low wall', (1024, -1222, 1140, -1166), (1050, -1198), (1120, -1198)), ('charge room: round the east low wall', (1270, -1426, 1376, -1370), (1290, -1397), (1345, -1397)), ('charge room: to the table', (1322, -1424, 1378, -1226), (1346, -1395), (1346, -1255)),
    ('outer way: past the pile', (1024, -1680, 1180, -1520), (1034, -1648), (1170, -1648)), ('outer way: between the pile and the tub of props', (1100, -1680, 1330, -1520), (1160, -1645), (1310, -1592)), ('outer way: past the last screen', (1340, -1680, 1410, -1520), (1330, -1610), (1420, -1610)), ('foot drive to the outer way', (1386, -1660, 1484, -1470), (1430, -1480), (1430, -1630)),
    ('gallery: first bags', (1200, -1120, 1345, -1062), (1210, -1088), (1335, -1088)), ('gallery: second bags', (960, -1066, 1105, -1006), (970, -1038), (1095, -1038)), ('gallery: third bags', (745, -1120, 880, -1062), (752, -1088), (870, -1088)),
    ('dugout: between the wall of bags and the benches', (1950, -1705, 2046, -1590), (1994, -1700), (1994, -1600))]


def outline(V, a, b):
    """outline of a convex body between two heights"""
    from scipy.spatial import ConvexHull
    V = np.asarray(V, float)
    if V[:, 2].max() <= a or V[:, 2].min() >= b: return None
    pts = [V[(V[:, 2] >= a) & (V[:, 2] <= b)][:, :2]]
    try: h = ConvexHull(V)
    except Exception: return None
    E = np.unique(np.sort(np.concatenate([h.simplices[:, [0, 1]], h.simplices[:, [1, 2]], h.simplices[:, [0, 2]]]), 1), axis=0); A, B = V[E[:, 0]], V[E[:, 1]]
    for z in (a, b): k = (A[:, 2] - z) * (B[:, 2] - z) < 0; t = ((z - A[k, 2]) / (B[k, 2] - A[k, 2]))[:, None]; pts.append((A[k] + t * (B[k] - A[k]))[:, :2])
    q = np.concatenate(pts)
    if len(q) < 3: return None
    try: return q[ConvexHull(q).vertices]
    except Exception: return None


def paint(M, poly, v):
    lo, hi = poly.min(0), poly.max(0); i0, i1 = max(0, int((lo[0] - GX0) / GS)), min(GNX, int((hi[0] - GX0) / GS) + 2); j0, j1 = max(0, int((lo[1] - GY0) / GS)), min(GNY, int((hi[1] - GY0) / GS) + 2)
    if i1 <= i0 or j1 <= j0: return
    X, Y = np.meshgrid(CX[i0:i1], CY[j0:j1], indexing='ij'); k = np.ones(X.shape, bool)
    for p, q in zip(poly, np.roll(poly, -1, 0)): k &= (q[0] - p[0]) * (Y - p[1]) - (q[1] - p[1]) * (X - p[0]) >= -.05
    M[i0:i1, j0:j1][k] = v


def floors():
    """floor height of the two levels on the grid: everything but the balcony; the balcony with the inner high drives and the stairs"""
    F, D = np.full((GNX, GNY), np.nan), np.full((GNX, GNY), np.nan)
    for n, r in sorted(P.rooms().items(), key=lambda q: q[0].startswith('Hs')):
        k = np.ix_((CX > r[0]) & (CX < r[2]), (CY > r[1]) & (CY < r[3])); X, Y = np.meshgrid(CX[k[0].ravel()], CY[k[1].ravel()], indexing='ij'); f = r[4]
        if isinstance(f, tuple): z0 = -72. if f[2] is None else f[2]; z = z0 + ((X if f[0] == 'x' else Y) - f[1]) / (f[3] - f[1]) * (f[4] - z0)
        else: z = np.full(X.shape, float(f))
        F[k] = z
        if n.startswith(('Hs', 'U2b')): D[k] = z
    x0, y0, x1, y1 = P.DECK_BOX; D[np.ix_((CX > x0) & (CX < x1), (CY > y0) & (CY < y1))] = P.DECK; return dict(floor=F, deck=D)


def cube(lo, hi): return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)
def bodies(d):
    """(solid bodies near the mines: dict(m, o, a, V = corner points of each hull), solid props without any hull in the model)"""
    O, bare = [], set()
    for m in d['mesh']:
        if m['P'] is None or m['ent'] is not None or not any('playerclip' in x for x in m['mats']) or m['hi'][2] < -420 or m['lo'][2] > 60 or m['lo'][1] > GY1 or m['hi'][1] < GY0: continue
        O.append(dict(m='clip', o=((m['lo'] + m['hi']) / 2).tolist(), V=[m['P'].astype(float)], user=False))
    for e in d['ent']:
        o = e['o']; mo = e['kv'].get('model') or ''; n = mo.split('/')[-1][:-5]
        if not e['cls'].startswith('prop_') or not (GX0 < o[0] < GX1 and GY0 < o[1] < GY1 and -430 < o[2] < -40) or e['kv'].get('targetname') == 'undergroundopen' or e['kv'].get('solid') in ('0', 'SOLID_NONE'): continue
        if o[2] > -110 and abs(o[0]) < 2050 and not (1860 < abs(o[0]) < 2000 and o[1] > -1000): continue          # the trench over the mine
        t = L.tris_of(mo); f = L.find(mo); L.hulls(dict(model=mo, s=(1, 1, 1), a=(0, 0, 0), o=(0, 0, 0))); hs = L._H[mo]
        if f and t is not None and 'hull' not in open(f, encoding='utf-8', errors='ignore').read().lower(): bare.add(n); q = t.reshape(-1, 3); hs = [cube(q.min(0), q.max(0))]
        R = L.rot(e['a']); O.append(dict(m=n, o=list(o), a=e['a'], V=[(np.asarray(h) * np.array(e['s'], float)) @ R.T + o for h in hs], user=e['vg'] in ('', 'tw_user')))
    return O, bare


def ground(F):
    from scipy import ndimage as nd
    i = nd.distance_transform_edt(~np.isfinite(F), return_distances=False, return_indices=True); return F[i[0], i[1]]
def at(G, x, y): return G[int(np.clip((x - GX0) / GS, 0, GNX - 1)), int(np.clip((y - GY0) / GS, 0, GNY - 1))]
def level(O, G, V, m): c = V.mean(0); z = at(G, *c[:2]); return max(z, V[:, 2].min()) if m == 'clip' and V[:, 2].min() < z + 60 else z
def plan_of(O, F, lo=LO, hi=HI, clips=True):
    """0 free, 1 rock, 2.. body + 2, at body height over the floor of one level"""
    M = np.ones(F.shape, np.int32); M[np.isfinite(F)] = 0; G = ground(F)
    for i, b in enumerate(O):
        if b['m'] == 'clip' and not clips: continue
        for V in b['V']:
            z = level(O, G, V, b['m']); p = outline(V, z + lo, z + hi)
            if p is not None: paint(M, p, i + 2)
    return np.where(np.isfinite(F), M, 1)
def room(M):
    """half the side of the biggest square round a cell that touches nothing (CS2 moves an upright box)"""
    from scipy import ndimage as nd
    return nd.distance_transform_cdt(M == 0, 'chessboard') * GS
def called(b): return 'wall' if b['m'] == 'clip' else '%s(%d,%d)%s' % (b['m'], round(b['o'][0]), round(b['o'][1]), " skink52's" if b['user'] else '')


def necks(O, F, M, lo=8.0, hi=60.0):
    """every narrow place between two bodies (what touches is one body; each wall clip is its own): the side of the biggest square that passes = max(|dx|, |dy|) of the nearest points"""
    G = ground(F); B = []
    for i, b in enumerate(O):
        for V in b['V']:
            z = level(O, G, V, b['m']); p = outline(V, z + LO, z + HI)
            if p is None: continue
            q = np.roll(p, -1, 0); e = np.concatenate([a + (c - a) * np.linspace(0, 1, max(2, int(np.abs(c - a).max()) + 1))[:, None] for a, c in zip(p, q)]); ij = np.clip(((e - [GX0, GY0]) / GS).astype(int), 0, [GNX - 1, GNY - 1])
            if np.isfinite(F[ij[:, 0], ij[:, 1]]).any(): B.append(dict(i=i, p=e, lo=p.min(0), hi=p.max(0), clip=b['m'] == 'clip'))
    n = len(B); par = list(range(n))
    def root(a):
        while par[a] != a: a = par[a]
        return a
    near = lambda a, b, g: (B[a]['lo'] - g < B[b]['hi']).all() and (B[b]['lo'] - g < B[a]['hi']).all()
    def dist(a, b):
        P1, P2 = B[a]['p'], B[b]['p']; best = (1e9, None, None)
        for k in range(0, len(P1), 400): D = np.abs(P1[k:k + 400, None] - P2[None]); c = D.max(2) + .001 * D.sum(2); j = np.unravel_index(c.argmin(), c.shape); best = min(best, (float(D[j].max()), P1[k + j[0]], P2[j[1]]), key=lambda t: t[0])
        return best
    for a in range(n):
        for b in range(a):
            if not B[a]['clip'] and not B[b]['clip'] and near(a, b, 3) and dist(a, b)[0] < 3: par[root(a)] = root(b)
    cl = [a for a in range(n) if B[a]['clip']]; stuck = {(root(b), a) for a in cl for b in range(n) if not B[b]['clip'] and near(a, b, 5) and dist(a, b)[0] < 5}; pair = {}          # a body that touches a wall makes no gap with that wall
    for a in range(n):
        for b in range(a):
            if B[a]['clip'] and B[b]['clip'] or root(a) == root(b) or not near(a, b, hi) or (root(b), a) in stuck or (root(a), b) in stuck: continue
            w, u, v = dist(a, b)
            if not lo <= w < hi: continue
            t = u + (v - u) * np.linspace(.12, .88, 24)[:, None]; ij = ((t - [GX0, GY0]) / GS).astype(int)
            if (M[ij[:, 0], ij[:, 1]] > 0).any(): continue
            k = tuple(sorted(('c', q) if B[q]['clip'] else ('g', root(q)) for q in (a, b)))
            if k not in pair or w < pair[k]['w']: m = (u + v) / 2; pair[k] = dict(at=[round(float(m[0])), round(float(m[1]))], w=round(w, 1), a=called(O[B[a]['i']]), b=called(O[B[b]['i']]), rk=[B[a]['i'], B[b]['i']])
    return sorted(pair.values(), key=lambda g: (g['at'][0] < 0, abs(g['at'][0]), g['at'][1]))


@njit(cache=True)
def views(S_, A, nd_, step):
    nx, ny = S_.shape; out = []
    for i in range(0, nx, 6):
        for j in range(0, ny, 6):
            if not A[i, j]: continue
            for k in range(nd_):
                a = 6.283185307 * k / nd_; dx, dy = np.cos(a), np.sin(a); t = 0.0; last = 0.0
                while True:
                    t += step; x, y = int(i + dx * t + .5), int(j + dy * t + .5)
                    if x < 0 or y < 0 or x >= nx or y >= ny or S_[x, y]: break
                    if A[x, y]: last = t
                out.append((last, float(i), float(j), i + dx * last, j + dy * last))
    return out


def cuts_hull(p, q, V):
    """does the line from p to q go through a convex body"""
    from scipy.spatial import ConvexHull
    try: E = ConvexHull(V).equations
    except Exception: return False
    a, b = E[:, :3] @ p + E[:, 3], E[:, :3] @ q + E[:, 3]; t0, t1 = 0.0, 1.0
    for u, v in zip(a, b):
        if u > 0 and v > 0: return False
        if u * v < 0: t = u / (u - v); t0, t1 = (max(t0, t), t1) if u > 0 else (t0, min(t1, t))
    return t0 < t1 - 1e-6
def cuts_tris(p, q, T):
    d = q - p; e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; h = np.cross(d, e2); a = (e1 * h).sum(1); a = np.where(np.abs(a) < 1e-9, 1e-9, a); s = p - T[:, 0]; u = (s * h).sum(1) / a; k = np.cross(s, e1); v = (k * d).sum(1) / a; t = (e2 * k).sum(1) / a; return bool(((u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0) & (t < 1)).any())


# ================================================================ 27 Dec 2026, second round: what hangs, what lies, and slits that only look like a way
@njit(cache=True)
def ray(o, v, T):
    """distance along v to the first triangle, whichever way it faces; 1e9 = nothing"""
    b = 1e9
    for k in range(len(T)):
        e1 = T[k, 1] - T[k, 0]; e2 = T[k, 2] - T[k, 0]; h = np.cross(v, e2); a = (e1 * h).sum()
        if abs(a) < 1e-9: continue
        s = o - T[k, 0]; u = (s * h).sum() / a; q = np.cross(s, e1); w = (v * q).sum() / a; t = (e2 * q).sum() / a
        if u >= -1e-6 and w >= -1e-6 and u + w <= 1 + 1e-6 and -.6 < t < b: b = t
    return b


@njit(cache=True)
def far(V, x, y, w, lim):
    """how many u free from a cell in one direction (V: 2 u cells, True = shut)"""
    t = 0.0; dx, dy = np.cos(w), np.sin(w)
    while t < lim:
        t += .5; a, b = int(x + .5 + dx * t), int(y + .5 + dy * t)
        if a < 0 or b < 0 or a >= V.shape[0] or b >= V.shape[1] or V[a, b]: break
    return t * GS


CUBE = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
def drawn(d):
    """[(name, entity, triangles as they stand, lo, hi)] of everything seen down there (one of CS2's own models: its box)"""
    o = []
    for e in d['ent']:
        p = e['o']; mo = e['kv'].get('model') or ''; tn = e['kv'].get('targetname') or ''
        if not e['cls'].startswith('prop_') or not (GX0 < p[0] < GX1 and GY0 < p[1] < GY1 and -430 < p[2] < -40) or tn == 'undergroundopen' or tn.startswith('tw_mine_wreck'): continue
        t = L.tris_of(mo); b = None if t is not None else L.bounds(mo)
        if t is None and b is None: continue
        t = ((cube(*b)[np.array(CUBE)] if t is None else t).astype(float) * e['s']) @ L.rot(e['a']).T + p; o.append((mo.split('/')[-1][:-5], e, t, t.min((0, 1)), t.max((0, 1))))
    return o


EDGE = (.07, .2, .35, .5, .65, .8, .93)          # across a board, edge to edge of its text
LEANS = ('rk_rifle', 'tl_tools', 'stretcher', 'rk_stretcher', 'tl_planks', 'mine_timber')          # leans on a post on purpose
SOLIDS = ('rk_bunk', 'rk_bed', 'rk_table', 'rk_bench', 'rk_stretcher', 'stretcher', 'rk_box', 'rk_case', 'rk_barrel', 'crate_', 'tl_bench', 'mine_shelf', 'mine_timber', 'mine_spoil')          # what must carry a man or stop him
def clay(d): return np.concatenate([m['P'][m['T']].astype(float) for m in d['mesh'] if m['vg'] == 'tw_mine' and m['P'] is not None and m['ent'] is None and any('tw_mine' in x for x in m['mats'])])
def hangs(d, O, F, G_, say, D, W):
    """boards with nothing behind them, lamps with nothing over them, furniture one walks through, and slits: open to the eye, shut to a man. G_ = the gaps of necks()"""
    n = collections.Counter()
    def near(c, r, skip): c = np.asarray(c, float); f = lambda t: t[((t.min(1) < c + r) & (t.max(1) > c - r)).all(1)]; return np.ascontiguousarray(np.concatenate([f(W)] + [f(t) for i, (_, _, t, lo, hi) in enumerate(D) if i != skip and (lo < c + r).all() and (hi > c - r).all()]))
    flo = lambda x, y, z: max((v for v in (float(at(f, x, y)) for f in F.values()) if np.isfinite(v) and v < z + 8), default=-9e9)
    for i, (m, e, t, lo, hi) in enumerate(D):
        R = L.rot(e['a']); o = np.array(e['o'], float)
        if m.startswith('tk_mine'):
            q = L.tris_of(e['kv']['model']); a, b = q.min((0, 1)), q.max((0, 1)); T = near(o, 60, i); n['boards'] += 1; r = [ray(R @ np.array([a[0] + .1, a[1] + (b[1] - a[1]) * y, a[2] + (b[2] - a[2]) * z]) + o, -(R @ np.array([1., 0, 0])), T) for y in (.1, .5, .9) for z in (.15, .85)]; k, k_ = (sum(v < c for v in r) for c in (10, 20)); up = lo[2] - flo(*o[:2], lo[2])
            f = [ray(R @ np.array([b[0] + .7, a[1] + (b[1] - a[1]) * y, a[2] + (b[2] - a[2]) * z]) + o, R @ np.array([1., 0, 0]), T) for z in (.2, .5, .8) for y in EDGE]
            if min(f) < 30: say('board %s at %s cannot be read: something stands %.0f in front of %d of %d points (%s from its left edge)' % (m, o[:2].round(1).tolist(), min(f), sum(v < 30 for v in f), len(f), sorted({EDGE[i % len(EDGE)] for i, v in enumerate(f) if v < 30})))
            if min(max(r[:2]), 99) > 20 and min(r[:2]) > 20 or min(r[4:]) > 20: say('board %s at %s: one end of it hangs past the wall' % (m, o[:2].round(1).tolist()))
            if k < 3 or k_ < 5 and up < 73: say('board %s at %s %s: %d of 6 points have a wall or a beam behind them, its lower edge is %.0f over the floor' % (m, o[:2].round(1).tolist(), 'hangs in the air' if k < 3 else 'stands out into the way', k if k < 3 else k_, up))
        elif m.startswith(('tl_lantern', 'mine_bulb', 'mine_lamp')):
            z0 = (lo[2] + hi[2]) / 2 if m == 'tl_lantern' else lo[2]; x, y = (lo[:2] + hi[:2]) / 2; T = near([x, y, hi[2]], 60, i); g = min(ray(np.array([x + a, y + b, z0]), np.array([0, 0, 1.]), T) for a in (-1., 0, 1.) for b in (-1., 0, 1.)) - (hi[2] - z0); n['lamps'] += 1
            if g > 5 or m == 'tl_lantern' and g < -1.5: say('lamp %s at %s: %s' % (m, o.round(1).tolist(), 'nothing over its top for %.1f' % min(g, 99) if g > 5 else 'its ring is %.1f in what it hangs from' % -g))
        elif m.startswith(SOLIDS) and e['vg'] == 'tw_mine' and lo[2] - flo(*((lo + hi) / 2)[:2], lo[2]) < 72:          # what lies higher is over a man's head
            q = L.tris_of(e['kv']['model']); a, b = q.min((0, 1)), q.max((0, 1)); n['furniture'] += 1; bod = [V for v in O if v['m'] in ('clip', 'mine_shelf') and lo[0] - 60 < v['o'][0] < hi[0] + 60 and lo[1] - 40 < v['o'][1] < hi[1] + 40 or v['m'] == m and np.abs(np.array(v['o']) - o).max() < .1 for V in v['V']]; ax = int(b[1] - a[1] > b[0] - a[0]); hit = 0
            for f in (.25, .5, .75): c = (a + b) / 2; c[ax] = a[ax] + (b[ax] - a[ax]) * f; c = R @ (c * e['s']) + o; hit += any(cuts_hull(np.array([*c[:2], hi[2] + 2]), np.array([*c[:2], lo[2] + 1]), V) for V in bod)
            if hit < 2: say('%s at %s is not solid: a man walks through it' % (m, o.round(1).tolist()))
    # a slit: hulls closer than 20, but 20 and more between what one sees at 24 to 60 over the floor, with 80 of view behind it
    from scipy import ndimage as nd
    for g in G_:
        if g['w'] >= 20 or g['ok']: continue
        f = F[g['level']]; c = np.array(g['at'], float); i0, j0 = int((c[0] - GX0) / GS) - 110, int((c[1] - GY0) / GS) - 110; X, Y = np.meshgrid(np.arange(i0, i0 + 221), np.arange(j0, j0 + 221), indexing='ij'); ins = (X >= 0) & (Y >= 0) & (X < GNX) & (Y < GNY); fz = np.full(X.shape, np.nan); fz[ins] = f[X[ins], Y[ins]]; V = ~np.isfinite(fz); n['slits looked at'] += 1
        for m, e, t, lo, hi in D:
            if m.startswith(('mine_curtain', 'mine_cable')) or (hi[:2] < c - 222).any() or (lo[:2] > c + 222).any(): continue
            z = at(ground_(F, g['level']), *((lo + hi) / 2)[:2]); t = t[(t[..., 2].max(1) > z + 24) & (t[..., 2].min(1) < z + 60)]
            if not len(t): continue
            k = np.maximum((np.ptp(t, 1).max(1) / 1.5).astype(int) + 2, 2)
            for s in np.unique(np.minimum(k, 90)): u, v = np.meshgrid(np.linspace(0, 1, s), np.linspace(0, 1, s)); h = u + v <= 1 + 1e-9; u, v = u[h], v[h]; w = t[np.minimum(k, 90) == s]; p = (w[:, None, 0] + u[None, :, None] * (w[:, None, 1] - w[:, None, 0]) + v[None, :, None] * (w[:, None, 2] - w[:, None, 0])).reshape(-1, 3); p = p[(p[:, 2] > z + 24) & (p[:, 2] < z + 60)]; a, b = ((p[:, 0] - GX0) / GS).astype(int) - i0, ((p[:, 1] - GY0) / GS).astype(int) - j0; h = (a >= 0) & (b >= 0) & (a < 221) & (b < 221); V[a[h], b[h]] = True
        Ve = nd.distance_transform_edt(~V) * GS < 9; best = None
        for x in range(103, 118):
            for y in range(103, 118):
                if Ve[x, y]: continue
                w, h = min((far(V, x, y, h, 40) + far(V, x, y, h + math.pi, 40), h) for h in np.arange(24) * math.pi / 24)
                if not 20 <= w <= 44: continue
                for k in range(-4, 5):
                    a = h + math.pi / 2 + k * math.pi / 24; p, q = far(Ve, x, y, a, 200), far(Ve, x, y, a + math.pi, 200)
                    if min(p, q) > 24 and max(p, q) > 80 and (best is None or w < best[0]): best = (w, p, q)
        if best: say('slit at %s: %.0f wide to the eye, %.0f of view one way and %.0f the other, but the hulls leave %.0f (%s | %s): fill it with something one sees' % (g['at'], *best, g['w'], g['a'], g['b']))
    print('hangs:', dict(n)); return dict(n)
def spread(T, n):
    """n points spread over triangles by area"""
    r = np.random.RandomState(1); a = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1); i = r.choice(len(T), n, p=a / a.sum()); u, v = r.rand(2, n); k = u + v > 1; u[k], v[k] = 1 - u[k], 1 - v[k]; return T[i, 0] + (T[i, 1] - T[i, 0]) * u[:, None] + (T[i, 2] - T[i, 0]) * v[:, None]


STANDS = ('barrel_0', 'crate_', 'wheelbarrow', 'rk_', 'tl_', 'stretcher', 'helmet_', 'tk_', 'mine_timber', 'mine_spoil', 'mine_exploder', 'mine_geophone', 'duckboard')          # what stands or lies free (no board, no lamp)
TIMBER = ('mine_set', 'mine_frame', 'mine_lag')
def sits(D, W, F, say):
    """27 Dec 2026, third round: boards of the lining that leave their wall; what stands in the clay or has a post in it; what hangs over the floor or over what carries it. On the drawn shapes, CS2's own models too"""
    from scipy.spatial import ConvexHull
    n = collections.Counter(); worst = collections.defaultdict(float); tim = [i for i, q in enumerate(D) if q[0].startswith(TIMBER)]; pts = {}
    for i, (m, e, t, lo, hi) in enumerate(D):
        if not (e['vg'] == 'tw_mine' or e['kv']['model'] in P.STOCK): continue
        if m.startswith('mine_lag'):          # a point of its skin with no clay within 14 behind it, and not in the clay itself
            q = spread(t, 90); v = L.rot(e['a']) @ np.array([0, 1., 0]); T = np.ascontiguousarray(W[((W.min(1) < hi + 20) & (W.max(1) > lo - 20)).all(1)]); T_ = np.ascontiguousarray(W[((W.min(1) < hi + [20, 20, 250]) & (W.max(1) > lo - [20, 20, 250])).all(1)]); n['panels'] += 1
            up = np.array([0, 0, 1.]); f = np.array([bool(P.room_at(*p[:2])) and min(ray(p, v, T), ray(p, -v, T)) > 14 and max(ray(p + v * 6, up, T_), ray(p + v * 6, -up, T_)) < 200 for p in q]); worst['loose panel, %'] = max(worst['loose panel, %'], round(float(100 * f.mean()), 1))          # its foot goes 4 into the floor, its head may go into the roof: nobody sees that
            if f.mean() > .06 and np.ptp(np.percentile(q[f][:, :2], (10, 90), axis=0), axis=0).max() > 10: say('lining %s at %s stands out of its wall with %.0f %% of its skin, x %.0f..%.0f y %.0f..%.0f' % (m, np.round(e['o'], 1).tolist(), 100 * f.mean(), *np.c_[q[f].min(0), q[f].max(0)][:2].ravel()))
            continue
        if not m.startswith(STANDS) or m.startswith('tk_mine') or m == 'tl_lantern': continue
        n['pieces'] += 1; c = (lo + hi) / 2; at_ = np.round(e['o'], 1).tolist(); T = np.ascontiguousarray(W[((W.min(1) < hi + 20) & (W.max(1) > lo - 20)).all(1)]); nz = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); wall = np.ascontiguousarray(T[np.abs(nz[:, 2]) < .5 * np.linalg.norm(nz, axis=1)])
        q = spread(t, 240); r = np.linalg.norm(q - c, axis=1); b = np.array([ray(c, (p - c) / max(k, 1e-6), wall) < k - 1 for p, k in zip(q, r)]).mean() if len(wall) and not m.startswith(LEANS + ('mine_spoil',)) else 0; worst['in the clay, %'] = max(worst['in the clay, %'], round(float(100 * b), 1))
        if b > .05: say('%s at %s stands in the wall with %.0f %% of its skin' % (m, at_, 100 * b))
        mo = e['kv']['model']; H = L._H.get(mo) or [L.tris_of(mo).reshape(-1, 3)]
        if hi[2] - lo[2] > 14 and not m.startswith(LEANS + ('mine_spoil',)):          # clay heaped round a post is right
            for V in H:
                V = (V * np.array(e['s'], float)) @ L.rot(e['a']).T + e['o']
                try: E = ConvexHull(V).equations
                except Exception: continue
                for j in tim:
                    if (D[j][3] > V.max(0) - 2).any() or (D[j][4] < V.min(0) + 2).any(): continue
                    if j not in pts: a = np.linalg.norm(np.cross(D[j][2][:, 1] - D[j][2][:, 0], D[j][2][:, 2] - D[j][2][:, 0]), axis=1).sum() / 2; pts[j] = spread(D[j][2], int(min(a / 2.5, 20000)) + 50)
                    p = pts[j]; p = p[((p > V.min(0)) & (p < V.max(0))).all(1)]
                    if not len(p): continue
                    k = -(p @ E[:, :3].T + E[:, 3]).max(1).min()
                    if k > 2.5: say('%s at %s has %s %.1f deep in it' % (m, at_, D[j][0], k))
                    worst['timber in a piece'] = max(worst['timber in a piece'], round(float(k), 1))
        # its lowest points and its underside: how far to the first thing under them, clay or another piece
        v = t.reshape(-1, 3); v = v[v[:, 2] < lo[2] + 1.5]; v = v[np.unique(np.linspace(0, len(v) - 1, 40).astype(int))]; v = np.concatenate([v, q]); on = np.ascontiguousarray(np.concatenate([T] + [x[2][((x[2].min(1) < hi + 1) & (x[2].max(1) > lo - 30)).all(1)] for j, x in enumerate(D) if j != i and (x[3] < hi + 1).all() and (x[4] > lo - 30).all()]))
        g = min(min(ray(p + [0, 0, 6.], np.array([0, 0, -1.]), on) - 6 for p in v), min(ray(p + [0, 0, 16.], np.array([0, 0, -1.]), on) - 16 for p in v[:40])); worst['over what carries it'] = max(worst['over what carries it'], round(min(float(g), 99), 1))
        if g > 2: say('%s at %s hangs %.1f over what is under it' % (m, at_, min(g, 99)))
    print('sits:', dict(n), 'worst:', dict(worst)); return dict(n, worst=dict(worst))


_G = {}
def ground_(F, lv):
    if lv not in _G: _G[lv] = ground(F[lv])
    return _G[lv]


def ways(d, out):
    """gaps, opened ways, the line, the holes, the views, what the script needs: every fault as one line"""
    O, bare = bodies(d); F = floors(); bad = []; say = lambda t: (bad.append(t), print('  FAULT', t, flush=True)); g = []
    if bare: say('solid, but no hull in the model: %s' % sorted(bare))
    M = {}
    for lv, f in F.items():
        M[lv] = plan_of(O, f)
        for q in necks(O, f, M[lv]): q['level'] = lv; ok = next((w for x, y, r, w in P.GAPS_OK if abs(abs(q['at'][0]) - x) <= r and abs(q['at'][1] - y) <= r), None); q['ok'] = ok; g.append(q)
    for q in g:
        if 20 <= q['w'] < 40 and not q['ok']: say('gap %.1f wide at %s (%s): %s | %s' % (q['w'], q['at'], q['level'], q['a'], q['b']))
    print('narrow places 20 to 40 that stay:', [(q['w'], q['at'], q['ok']) for q in g if 20 <= q['w'] < 40 and q['ok']]); print('narrower than 20 (nobody tries them):', [(q['w'], q['at']) for q in g if q['w'] < 20])
    from scipy import ndimage as nd
    r = room(M['floor']); out['gaps'] = g; pas = {}
    for nm, (x0, y0, x1, y1), a, b in OPEN:
        for s in (1, -1):
            if nm.startswith('front: ') and s < 0 and 'post' not in nm: continue
            X0_, X1_ = sorted((s * x0, s * x1)); i0, i1, j0, j1 = int((X0_ - 20 - GX0) / GS), int((X1_ + 20 - GX0) / GS), int((y0 - 20 - GY0) / GS), int((y1 + 20 - GY0) / GS); w = 0
            for t in range(60, 18, -2):
                l, _ = nd.label(r[i0:i1, j0:j1] >= t / 2); c = lambda p: l[max(0, int((s * p[0] - GX0) / GS) - i0 - 6):int((s * p[0] - GX0) / GS) - i0 + 7, max(0, int((p[1] - GY0) / GS) - j0 - 6):int((p[1] - GY0) / GS) - j0 + 7]
                if set(np.unique(c(a))) & set(np.unique(c(b))) - {0}: w = t; break
            pas['%s%s' % (nm, '' if s > 0 else ' (German)')] = w
            if w < 40: say('opened way "%s" (%s half): only %d wide' % (nm, 'British' if s > 0 else 'German', w))
    out['opened'] = pas; print('opened ways, widest body that passes (60 = 60 or more):', pas)
    # a body 40 wide from the foot of sap B to everywhere on the lower level
    l, _ = nd.label(r >= 20); a = np.unique(l[int((1600 - GX0) / GS) - 5:int((1600 - GX0) / GS) + 6, int((-1352 - GY0) / GS) - 5:int((-1352 - GY0) / GS) + 6]); a = a[a > 0]; to = {'dugout': (1910, -1640), 'charge room': (1130, -1395), 'its west door': (990, -1380), 'behind the hole': (990, -1420), 'hall': (150, -1480), 'break-in': (90, -1090), 'pump': (100, -1760), 'old way down': (584, -1600), 'front hole': (45, -1361)}
    miss = [(k, s) for k, (x, y) in to.items() for s in (1, -1) if not np.isin(l[int((s * x - GX0) / GS) - 6:int((s * x - GX0) / GS) + 7, int((y - GY0) / GS) - 6:int((y - GY0) / GS) + 7], a).any()]; print('a body 40 wide from the foot of the British sap B reaches everything on the lower level' if not miss else miss)
    if miss: say('40 wide does not reach %s' % miss)
    # the bots' ways out of the charge room: a man 32 wide at every point and on the line between them
    touch = 99.0; hb = [V[:, :2] for b in O for V in b['V'] if V[:, 2].min() < -321 and V[:, 2].max() > -373.5]; from shapely.geometry import MultiPoint, box; hb = [MultiPoint(V).convex_hull for V in hb]
    def free(x, y):          # exact, off the hulls: half the side of the biggest square round him that touches none (the 2 u grid cannot tell 15 from 17)
        lo, hi = 0.0, 40.0; sq = lambda c: box(x - c, y - c, x + c, y + c); N = [g for g in hb if g.intersects(sq(hi))]
        for _ in range(12 if N else 0): c = (lo + hi) / 2; lo, hi = (lo, c) if any(g.intersects(sq(c)) for g in N) else (c, hi)
        return lo if N else hi
    for w in P.CHARGE_WAYS:
        for s in (1, -1):
            for p, q in zip(w, w[1:] or w):
                for t in np.linspace(0, 1, 12):
                    x, y = s * (p[0] + (q[0] - p[0]) * t), p[1] + (q[1] - p[1]) * t
                    f = free(x, y); touch = min(touch, f)
                    if f < 16: say('way of the bots: no room at (%d, %d), %.1f from its middle to a hull, he needs 16' % (x, y, f)); break
    js = open(os.path.join(HERE, '..', 'src', 'modules', '00_config.js'), encoding='utf-8').read(); his = [json.loads(re.search(k + r': (\[.*?\])%s' % e, js).group(1)) for k, e in (('WAY_S', r'(?=, WAY_N)'), ('WAY_N', r'(?=, WAY_W)'), ('WAY_W', r'(?=,\s)'), ('BOT_TO', ''))]; his[3] = [his[3][:2]]; print('the bots\' ways: least room %.1f for a man of 32' % (2 * touch))
    for k, a, b in zip(('WAY_S', 'WAY_N', 'WAY_W', 'BOT_TO'), P.CHARGE_WAYS, his):
        if [list(p) for p in a] != b: say('CONFIG.MINE.CHARGE.%s in 00_config.js is %s, mine_plan.CHARGE_WAYS says %s' % (k, b, a))
    for x, y, z in P.NAV_SEEDS:
        if at(r, x, y) < 16 or abs(at(F['floor'], x, y) - z) > 4 and abs(np.nan_to_num(at(F['deck'], x, y), nan=9e9) - z) > 4: say('nav seed (%d, %d, %d) does not stand free on a floor' % (x, y, z))
    # ---- the line
    E = [e for e in d['ent'] if e['cls'].startswith('prop_') and e['vg'] == 'tw_mine' and e['kv'].get('model')]; nm = lambda e: e['kv']['model'].split('/')[-1][:-5]; arc = P.BEND / 2; q_ = math.radians(arc); en = (P.RAD * math.sin(q_), -P.RAD + P.RAD * math.cos(q_)); ends = []
    for e in E:
        n = nm(e); R = L.rot(e['a']); w = lambda p, h: ((np.array([p[0], p[1], P.RAIL_TOP]) * e['s']) @ R.T + e['o'], (R @ np.array([math.cos(math.radians(h)), math.sin(math.radians(h)), 0]))); f = -1 if n.endswith('_l') else 1
        if n in ('mine_rail_128', 'mine_rail_64'): k = float(n.split('_')[-1]) / 2; ends += [(n, *w((-k, 0), 180)), (n, *w((k, 0), 0))]
        elif n.startswith('mine_rail_curve'): ends += [(n, *w((0, 0), 180)), (n, *w((en[0], f * en[1]), -f * arc))]
        elif n.startswith('mine_points'): ends += [(n, *w((0, 0), 180)), (n, *w((en[0], 0), 0)), (n, *w((en[0], f * en[1]), -f * arc))]
        elif n == 'mine_turnplate': ends += [('plate', *w((P.TABLE_R * math.cos(a_), P.TABLE_R * math.sin(a_)), math.degrees(a_))) for a_ in np.arange(4) * math.pi / 2]
    free_ok = [(872, -1632), (1920, -1632), (0, -1559 - 37), (59.4, -1559)]; step = 0.0         # the last: the short stub off the turntable
    for i, (n, p, h) in enumerate(ends):
        o = min(((max(np.abs(p - q)), float(h @ k), m) for j, (m, q, k) in enumerate(ends) if j != i), key=lambda t: t[0]); lim = 1.0 if n == 'plate' or o[2] == 'plate' else .3
        if n == 'plate' and o[0] > 3 or any(math.hypot(abs(p[0]) - x, p[1] - y) < 4 for x, y in free_ok): continue
        if o[0] > lim or o[1] > -.9: say('rail joint: end of %s at %s, next %.2f away (%s), straight on %.3f' % (n, p.round(1).tolist(), o[0], o[2], -o[1]))
        else: step = max(step, o[0] if lim < 1 else 0)
    on = 0; tubs = [e for e in E if nm(e) in ('mine_truck', 'mine_truck_props')]
    for e in tubs:
        R = L.rot(e['a'])
        for x in (-19, 19):
            p = R @ [x, 0, 0] + e['o']; dz = p[2] - (at(F['floor'], p[0], p[1]) + P.RAIL_TOP); dl = float(P.rail_dist([p[0]], [p[1]])[0]); on += 1
            if abs(dz) > .5 or dl > .7: say('axle of a tub at (%d, %d): %.2f over the rail, %.2f beside the line' % (p[0], p[1], dz, dl))
    seen = set(); own = {}
    for part, l_ in P.rails().items():
        l_ = np.array(l_); T = np.gradient(l_[:, :2], axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
        for (x, y, z), (u, v) in zip(l_, T):
            if part == 'stub': continue          # under the barricade, for show
            for s in (1, -1):
                c = np.array([s * x, y]); a_ = np.array([s * u, v]); n_ = np.array([-a_[1], a_[0]])
                for b in O:
                    if b['m'] == 'clip' or b['m'].startswith(SKIN + ('mine_truck', 'mine_barricade', 'mine_stop', 'mine_turnplate')) or abs(b['o'][0] - c[0]) > 160 or abs(b['o'][1] - y) > 160: continue
                    for V in b['V']:
                        p = outline(V, z + 6.5, z + 50)
                        if p is None: continue
                        ax = [a_, n_] + [np.array([w[1], -w[0]]) for w in np.roll(p, -1, 0) - p]; rect = np.array([c + a_ * i * 4 + n_ * j * 21.5 for i in (-1, 1) for j in (-1, 1)])
                        if all((rect @ w).max() > (p @ w).min() + 1e-6 and (p @ w).max() > (rect @ w).min() + 1e-6 for w in ax): (own if b['user'] else {}).setdefault(called(b), 0); seen.add((called(b), b['user']))
    for c, u in sorted(seen):
        if 'mine_screen' in c and abs(abs(float(c.split('(')[1].split(',')[0])) - 1944) < 3: continue          # the wall of bags in the dugout ends the line on purpose
        say('stands in the way of a tub: ' + c)
    print('the line: %d ends of rails, biggest step between two pieces %.3f; %d axles on the rails; of skink52\'s on the rails: %s' % (len(ends), step, on, sorted(c for c, u in seen if u) or 'nothing')); out['line'] = dict(ends=len(ends), step=round(step, 3), axles=on, users=sorted(c for c, u in seen if u))
    # ---- the two holes, in the hulls and in what one sees
    near = lambda x, y: [b for b in O if b['m'] != 'clip' and abs(b['o'][0] - x) < 400 and abs(b['o'][1] - y) < 260]; n = 0
    for x, y, w, z0, z1 in P.PEEKS:
        for s in ((1, -1) if x else (1,)):
            tr = [(L.tris_of(e['kv']['model']).astype(float) * e['s']) @ L.rot(e['a']).T + e['o'] for e in E if nm(e) in ('mine_screen_hole', 'mine_barricade') and abs(e['o'][0] - s * x) < 4]
            for eye in (64, 46):
                for dy in (-6, 0, 6): p, q = np.array([s * x - 34., y + dy, P.DEEP + eye]), np.array([s * x + 34., y + dy, P.DEEP + eye]); n += 1; hit = [b['m'] for b in near(s * x, y) if any(cuts_hull(p, q, V) for V in b['V'])]; vis = any(cuts_tris(p, q, t) for t in tr); (hit or vis or not tr) and say('hole at (%d, %d), eye %d, %d beside its middle: shut by %s%s' % (s * x, y, eye, dy, hit, ' and by what one sees' if vis else ''))
    print('the holes: %d lines looked along, eyes 64 and 46' % n)
    # ---- how far one sees on the lower level (standing eye to a standing man; ramps counted as level)
    f = F['floor']; deep = np.isfinite(f) & (f < -300); A = deep & (room(M['floor']) >= 16); cloth = [dict(m='cloth', o=e['o'], user=False, V=[(cube((-4, -22, 0), (4, 22, 93))) @ L.rot(e['a']).T + e['o']]) for e in E if nm(e) == 'mine_curtain_half']; out['views'] = {}
    for tag in ('open', 'holes shut'):
        o = [dict(b, V=[cube(np.concatenate(b['V']).min(0), np.concatenate(b['V']).max(0))]) if tag != 'open' and b['m'] in ('mine_barricade', 'mine_screen_hole') else b for b in O + cloth]; v = np.array(views(~deep | (plan_of(o, f, 58., 66., clips=False) > 0), A, 720, 2.5)); l_ = v[:, 0] * GS; i = int(l_.argmax()); p = (v[i, 1:] * GS + [GX0, GY0, GX0, GY0]).round().astype(int).tolist(); out['views'][tag] = dict(longest=round(float(l_.max())), at=p, over_600=round(float((l_ > 600).mean()) * 100, 3), over_800=round(float((l_ > 800).mean()) * 100, 3)); print('views, %s:' % tag, out['views'][tag], flush=True)
        if tag != 'open' and l_.max() > 1010: say('one sees %d u without the holes, %s' % (l_.max(), p))
    D_, W_ = drawn(d), clay(d); out['hangs'] = hangs(d, O, F, g, say, D_, W_); out['sits'] = sits(D_, W_, F, say)
    # ---- what the script asks for by name (docs/SCRIPT.md "The charge")
    N = collections.Counter(e['kv'].get('targetname') for e in d['ent'] if (e['kv'].get('targetname') or '').startswith('tw_mine_')); CH = P.CHARGE_FX; want = []
    for t_ in ('ct', 't'): want += ['tw_mine_' + (k.replace('*', t_) if '*' in k else k + '_' + t_) for q in ('fx', 'light', 'shake', 'snd') for k in CH[q]] + ['tw_mine_lamp_' + t_, 'tw_mine_whole_' + t_, 'tw_mine_wreck_' + t_] + ['tw_mine_near_%s_%d' % (t_, i + 1) for i in range(len(CH['near']))]
    for w in want:
        if not N[w] or N[w] > 1 and not w.startswith(('tw_mine_whole', 'tw_mine_wreck')): say('%s: %d in the map' % (w, N[w]))
    for e in d['ent']:
        n = e['kv'].get('targetname') or ''
        if n.startswith('tw_mine_wreck') and (e['kv'].get('solid') != '0' or e['kv'].get('StartDisabled') != '1') or n.startswith(('tw_mine_wreck', 'tw_mine_whole')) and e['cls'] != 'prop_dynamic': say('%s is wrong: %s solid %s' % (n, e['cls'], e['kv'].get('solid')))
    print('the charge: %d names the script asks for, %s' % (len(want), {k: v for k, v in N.items() if 'whole' in k or 'wreck' in k})); out['charge'] = dict(N); out['faults'] = bad; print('FAULTS: %d' % len(bad)); return bad


def main():
    if '--ways' in sys.argv:
        t = time.time(); out = {}; bad = ways(pickle.load(open(sys.argv[1], 'rb')), out); json.dump(out, open(sys.argv[2], 'w'), indent=1); print('%.0f s' % (time.time() - t)); sys.exit(1 if bad else 0)
    t = time.time(); d, G, n, blk = load(sys.argv[1]); print(dict(n), 'blockers taken away: %d' % len(blk), '%.0f s' % (time.time() - t), flush=True); out = dict(solid=dict(n)); w = int(16 / S)
    from scipy import ndimage as nd
    B = nd.maximum_filter(G > 0, size=(2 * w, 2 * w, 1)).astype(np.uint8); H = 18; O = stand(B, H, 4); Oc = stand(B, 14, 4); ix = lambda x, y: (int((x - X0) / S), int((y - Y0) / S))
    def place(x, y, z, r=6, O=O):
        i, j = ix(x, y); best = None
        for a in range(i - r, i + r + 1):
            for b in range(j - r, j + r + 1):
                if not (0 <= a < NX and 0 <= b < NY): continue
                for k in np.nonzero(O[a, b])[0]:
                    q = (abs(Z0 + k * S - z) > 14, math.hypot(a - i, b - j), abs(Z0 + k * S - z))
                    if best is None or q < best[0]: best = (q, (a, b, int(k)))
        return best[1] if best and not best[0][0] else None
    zt = {s: {k: None for k in P.HEADS} for s in (1, -1)}; W = {}; T = {}
    goals = {'own dugout': (2040, -1700, P.UPPER), 'own charge room': (1200, -1210, P.DEEP), 'own bomb store': (1140, -1770, P.UPPER), 'own listening post': (504, -1080, P.DEEP), 'hall floor': (150, -1420, P.DEEP), 'balcony': (150, -1880, P.DECK), 'break-in': (90, -1100, P.DEEP),
             "enemy charge room": (-1200, -1210, P.DEEP), "enemy mouth A": (-2148, -870, -72), "enemy mouth B": (-1932, -806, -72)}
    for s, sn in ((1, 'British'), (-1, 'German')):
        for hn, (x0, x1, yt, yp, t0, t1) in P.HEADS.items():
            st = place(s * (t0 + t1) / 2, yt + 26, -72, 8)
            if st is None: print('NO STANDING PLACE before mouth', sn, hn); T['%s %s' % (sn, hn)] = None; continue
            D = np.full(O.shape, 1e9, np.float32); walk(B, O, H, 4, *st, D); W[(s, hn)] = D; r = {}
            for g, (x, y, z) in goals.items(): p = place(s * x, y, z, 8); r[g] = None if p is None or D[p] > 1e8 else [round(float(D[p])), round(float(D[p]) / P.SPEED, 1)]
            T['%s, mouth %s' % (sn, 'A' if hn == 'E1' else 'B')] = r; print('%s mouth %s:' % (sn, hn), {k: v and '%d u, %.1f s' % tuple(v) for k, v in r.items()}, flush=True)
    out['routes'] = T
    # how much of every room is reached standing, and what is not
    cov = {}; D = np.minimum.reduce(list(W.values())) if W else None; gone = []
    for nm, r in P.rooms().items():
        i0, j0 = ix(r[0], r[1]); i1, j1 = ix(r[2], r[3]); fz = np.array([[P.floor_at(r, X0 + (i + .5) * S, Y0 + (j + .5) * S, -70) for j in range(j0, j1)] for i in range(i0, i1)]); near = np.abs(Z0 + np.arange(NZ) * S - fz[..., None] - 4) < 15; a = ((O[i0:i1, j0:j1] > 0) & near).any(2); b = ((D[i0:i1, j0:j1] < 1e8) & near).any(2); cov[nm] = dict(standing=int(a.sum() * 16), reached=int((a & b).sum() * 16), of_floor=round(float(b.mean()), 2)); q = np.argwhere(a & ~b)
        if len(q) > 30: gone.append((nm, len(q) * 16, [round(X0 + (i0 + q[:, 0].mean()) * S), round(Y0 + (j0 + q[:, 1].mean()) * S)]))
    out['rooms'] = cov; out['pockets'] = gone; bad = [k for k, v in cov.items() if v['reached'] < .5 * v['standing']]; print('rooms not reached standing:', bad or 'none', '; standing room nobody reaches:', gone or 'none'); print('share of the floor a standing man can use:', {k: v['of_floor'] for k, v in cov.items() if "'" not in k})
    # ---- lamps: is every place where a man can stand lit, how many lamps reach it, does one reach the grass
    E = [e for e in d['ent'] if e['cls'] == 'light_omni2' and e['vg'] == 'tw_mine']; off = [e for e in E if e['kv'].get('enabled') == '0']; E = [e for e in E if e not in off]; Lp = np.array([[*e['o'], float(e['kv']['range'])] for e in E]); shw = np.array([e['kv'].get('castshadows') == '1' for e in E]); q = np.argwhere(D[..., :80] < 1e8)[::23]; Q = q * S + [X0 + 2, Y0 + 2, Z0]; Q = Q[(Q[:, 1] < -1040) & (Q[:, 2] < -100)]; dark, many, shm, tot, worst = 0, 0, 0, 0, []
    for p in Q:
        e = p + [0, 0, 40]; v = Lp[:, :3] - e; r = np.linalg.norm(v, axis=1); k = np.nonzero(r < Lp[:, 3])[0]; hit = 0; many = max(many, len(k)); shm = max(shm, int(shw[k].sum()))
        for i in k:
            n_ = int(r[i] / 6) + 1; pts = e + v[i] * np.linspace(.05, .94, n_)[:, None]; g = np.floor((pts - [X0, Y0, Z0]) / S).astype(int); g = g[(g >= 0).all(1) & (g < [NX, NY, NZ]).all(1)]
            if not (G[g[:, 0], g[:, 1], g[:, 2]] == 1).any(): hit = 1; break
        tot += 1; dark += 1 - hit
        if not hit: worst.append(p[:2])
    top = [m for m in d['mesh'] if m['P'] is not None and m['ent'] is None and any('blend_mud' in x for x in m['mats']) and m['vg'] == 'tw_gen']; Tp = np.concatenate([m['P'][m['T']] for m in top]).reshape(-1, 3); Tp = Tp[(np.abs(Tp[:, 0]) < 2400) & (Tp[:, 1] < -800) & (Tp[:, 1] > -2200)]; leak = []
    cuts = [((x0 + x1) / 2 * sg, (yt + yp) / 2) for x0, x1, yt, yp, _, _ in P.HEADS.values() for sg in (1, -1)] + [(0, -1632)]
    for l, e in zip(Lp, E):
        if min(math.hypot(l[0] - a, l[1] - b) for a, b in cuts) < 230: continue
        if e['kv'].get('castshadows') == '1': continue
        k = Tp[:, 2] > l[2] + 40; m_ = np.linalg.norm(Tp[k] - l[:3], axis=1).min(); leak += [[round(v) for v in l]] if m_ < l[3] else []
    for e in off:          # the lights of the charge, off until the blast: one that casts no shadow must not reach the grass either
        if e['kv'].get('castshadows') != '1' and np.linalg.norm(Tp[Tp[:, 2] > e['o'][2] + 40] - e['o'], axis=1).min() < float(e['kv']['range']): leak.append([round(v) for v in e['o']] + [float(e['kv']['range'])])
    out['lamps'] = dict(n=len(E), off_until_the_blast=len(off), with_shadow=int(shw.sum()), dark_share=round(dark / max(tot, 1), 3), most_in_one_place=many, most_with_shadow=shm, reaching_the_grass=leak); print('lamps:', out['lamps'])
    if worst: w_ = np.array(worst); h_, xe, ye = np.histogram2d(np.abs(w_[:, 0]), w_[:, 1], bins=(24, 12)); i_ = np.dstack(np.unravel_index(np.argsort(-h_.ravel())[:5], h_.shape))[0]; print('  darkest places:', [(round(xe[a]), round(ye[b]), int(h_[a, b])) for a, b in i_])
    # ---- props: does everything on the floor sit on it
    import mine_dress as MD; fl = [m for m in d['mesh'] if m['vg'] == 'tw_mine' and any('clay' in x for x in m['mats'])]; T_ = np.concatenate([m['P'][m['T']] for m in fl]).astype(float); n_ = np.cross(T_[:, 1] - T_[:, 0], T_[:, 2] - T_[:, 0]); T_ = T_[n_[:, 2] > .6 * np.linalg.norm(n_, axis=1)]; Zf = L.Zs(T_); rows = []; hang = ('mine_lag', 'mine_crumbs', 'mine_cable', 'mine_pipe', 'tl_lantern', 'mine_bulb', 'tk_mine', 'mine_frame', 'mine_head', 'mine_deck', 'mine_hall', 'mine_set', 'mine_blocker', 'revet', 'mine_lamp', 'mine_curtain')
    for e in d['ent']:
        if e['vg'] != 'tw_mine' or not e['cls'].startswith('prop_'): continue
        n0 = (e['kv'].get('model') or '').split('/')[-1][:-5]; n0 = n0[:-4] if n0.endswith('_dyn') else n0; t_ = L.tris_of(e['kv']['model']); 
        if t_ is None: rows.append((n0, e, None, None)); continue
        v = (t_.reshape(-1, 3) * e['s']) @ L.rot(e['a']).T + e['o']; rows.append((n0, e, v.min(0), v.max(0)))
    bad, nofile, cnt = [], [], 0
    for n0, e, lo, hi in rows:
        if lo is None: nofile.append(n0); continue
        if n0.startswith(hang) or n0.startswith('mine_rail') and abs(e['a'][0]) > 1: continue
        cnt += 1; c = (lo + hi) / 2; z_ = [Zf.at(x, y)[0] for x in np.linspace(lo[0] * .8 + c[0] * .2, hi[0] * .8 + c[0] * .2, 3) for y in np.linspace(lo[1] * .8 + c[1] * .2, hi[1] * .8 + c[1] * .2, 3)]; z_ = [float(v[np.abs(v - lo[2]).argmin()]) for v in z_ if len(v)]; gap = lo[2] - (min(z_, key=lambda v: abs(v - lo[2])) if z_ else -9999)
        if (-20 if n0.startswith('mine_wreck') else -9) < gap < 1.6: continue          # the heaps of the blast have their skirt in the floor
        on = [q for q in rows if q[1] is not e and q[2] is not None and (q[2][:2] < c[:2] + 4).all() and (q[3][:2] > c[:2] - 4).all() and (q[2][2] - 2 < lo[2] < q[3][2] + 1.5)]
        if not on: bad.append((n0, [round(v) for v in e['o']], round(gap, 1)))
    out['props'] = dict(checked=cnt, floating_or_buried=bad, no_model_file=sorted(set(nofile))); print('props on floors and on each other: %d looked at, %d wrong %s; no file: %s' % (cnt, len(bad), bad[:20], sorted(set(nofile))))
    J = json.load(open(os.path.join(os.path.dirname(MP.NEW), 'models.json'))); tr = collections.Counter(); tl = collections.Counter()
    for n0, e, lo, hi in rows: t_ = J[n0]['tris'] if n0 in J else [len(L.tris_of(e['kv']['model']))] if lo is not None else [0]; tr[n0] += t_[0]; tl[n0] += t_[-1]
    wt = sum(len(m['T']) for m in d['mesh'] if m['vg'] == 'tw_mine' and any('tw_mine' in x or 'water' in x for x in m['mats'])); out['triangles'] = dict(world=int(wt), props_nearest=int(sum(tr.values())), props_far=int(sum(tl.values())), props=len(rows), biggest=tr.most_common(8)); print('triangles:', out['triangles'])
    # narrowest place on the way, per route pair of mouths: the widest box that still gets through
    wid = {}
    for half in (18, 22, 26, 30, 34, 38, 44):
        Bw = nd.maximum_filter(G > 0, size=(int(2 * half / S), int(2 * half / S), 1)).astype(np.uint8); Ow = stand(Bw, H, 4); st = place(2148, -870, -72, 10, Ow)
        if st is None: break
        Dw = np.full(O.shape, 1e9, np.float32); walk(Bw, Ow, H, 4, *st, Dw); ok = {}
        for g, (x, y, z) in (('hall floor', goals['hall floor']), ('balcony', goals['balcony']), ('break-in', goals['break-in']), ('own charge room', goals['own charge room']), ('enemy mouth A', goals['enemy mouth A']), ('own listening post', goals['own listening post'])): p = place(x, y, z, 10, Ow); ok[g] = bool(p is not None and Dw[p] < 1e8)
        wid[2 * half] = ok; print('a box %d wide, 72 high from British mouth A:' % (2 * half), [k for k, v in ok.items() if v])
    out['width'] = wid; bad = ways(d, out)
    json.dump(out, open(sys.argv[2], 'w'), indent=1); np.savez_compressed(os.path.splitext(sys.argv[2])[0] + '.npz', D=(D[..., :80] if D is not None else 0), G=np.packbits(G > 0), shape=G.shape); print('%.0f s' % (time.time() - t)); sys.exit(1 if bad else 0)


if __name__ == '__main__': main()
