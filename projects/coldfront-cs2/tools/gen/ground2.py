"""ground2.py: the winter ground set of 1 January 2027 (models/ground/g2_*.py) and the built transitions of seams.py in the generator. Off unless COLDFRONT_GROUND2=1; without it nothing of this file runs.

  use(C)            at the end of ground_own.use: the materials g_sett, g_fan, g_yard, g_asph, g_slab, g_base, g_ballast, g_field, g_dirt, g_mud of models/ground/out take the place of the December ones (same shader, same slots,
                    same paint); g_edge, g_lane, g_gravel, g_ash, g_ice and the pairs s_<a>_<b> are added. Everything else of winter.json stays (g_plough, roofs, tops, marks)
  plan(C, roads)    the surfaces of the Sheet (yards, tracks, railway, roads, shell holes, fords) through seams.py with the real heights and the real paint -> C.seams
  cut(C, P, look)   the Sheet's pieces after planning: every piece gets the surface that lies there now, the strips go in as triangles. mend() then joins all corners as for a road
  uv, rows, fade    texture place, paint and the fading of layer B for ground_look;  lift, normals, surf: heights of kerbs and ridges, so that C.surf is the top of the kerb where there is one
COLDFRONT_GROUND2_OUT = folder with ground2.json (g2_build.py --out), default models/ground/out/addon. Needs shapely 2.1. Not compiled, not seen in CS2. AI-generated for skink52."""
import json, math, os
import numpy as np
import ground_mesh as M
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.environ.get('COLDFRONT_GROUND2_OUT', os.path.dirname(os.path.dirname(HERE)) + '/models/ground/out/addon').replace('\\', '/')
WANT = os.environ.get('COLDFRONT_GROUND2', '0') == '1'; IN = 0; DATA = {}
SURFACE = {'sett': 'sett', 'market': 'cobble', 'yard': 'yard', 'asphalt': 'asphalt', 'slab': 'slab', 'base': 'base', 'ballast': 'ballast', 'lane': 'earth', 'gravel': 'gravel', 'bare': 'earth', 'mud': 'mud'}     # class of ground_look -> surface of seams
FREE = ('auto', 'plough', 'stubble', 'crop', 'ditch')


def use(C=None):
    """True when the new set is in"""
    global IN
    import ctx as X, ground_look as LK, ground_own as GO, winter_mats as WM
    IN = 0; DATA.clear()
    if not WANT or not GO.IN or not WM.DATA: return False
    f = OUT + '/ground2.json'
    if not os.path.exists(f):
        if C is not None: C.note('RED ground2: %s is missing (python models/ground/g2_build.py), the December ground stays' % f)
        return False
    with open(f) as h: DATA.update(json.load(h))
    for k, (p, u, px) in DATA['g'].items(): X.vmesh.TEX_SIZE[p] = (px, px); X.MATS[k] = (p, u, X.MATS[k][2] if k in X.MATS else 'floor')
    for k, (p, u, px) in DATA['m'].items(): X.vmesh.TEX_SIZE[p] = tuple(px) if isinstance(px, list) else (px, px); X.MATS['g2_' + k] = (p, u[0] if isinstance(u, list) else u, 'part')
    WM.TAB.update(DATA['table']); WM.GROUND = tuple(dict.fromkeys(WM.GROUND + tuple(DATA['g']))); grey = (GO.GREY,) * 3
    LK.CLS.update({c: (k, grey) for c, k in (('lane', 'g_lane'), ('bare', 'g_mud'), ('gravel', 'g_gravel'), ('seam', 'g_edge'))}); IN = 1; return True


# ---------------------------------------------------------------- frames of pieces
class Reg(M.Strip):
    """a piece of a planned road: texture place by the plan's own rule (so strips and surface agree), cross section by the road's line"""
    def __init__(self, P, r, old=None, mid=None): self.P, self.r, self.old, self.mid, self.road = P, r, old, mid, dict(half=r.half, sink=None)
    def uv(self, p): return tuple(float(c) for c in self.P.frame_uv(self.r, np.array([[self.mid or p, p]], float))[0, 1])                       # mid: on a ring all corners count from the same lap
    def st(self, q):
        if self.old is not None: return self.old.st(q)
        return along(self.r, q)


def along(r, q):
    """way along a road's line, distance to the left of it"""
    a = r.seg_; d = np.array(q, float) - a[0]; t = np.clip((d * a[1]).sum(1), 0, a[2]); e = d - a[1] * t[:, None]; i = int((e * e).sum(1).argmin()); return float(a[3][i] + t[i]), float(a[1][i, 0] * e[i, 1] - a[1][i, 1] * e[i, 0])


def segments(r):
    ln = np.array(r.line + ([r.line[0]] if r.loop and math.dist(r.line[0], r.line[-1]) > 1 else []), float); d = np.diff(ln, axis=0); L = np.hypot(*d.T); k = L > 1e-6; r.seg_ = (ln[:-1][k], d[k] / L[k][:, None], L[k], (np.cumsum(L) - L)[k])


def road_at(P, k, pts):
    """seams joins roads of one material and one frame into one surface: the number of the road that is meant at each point"""
    import shapely
    g = [r for r in P.regions if P.same.get(r.n) == k] or [P.by[k]]; g = [r for r in g if r.line] or g
    if len(g) == 1: return np.full(len(pts), g[0].n)
    q = shapely.points(np.asarray(pts, float)); return np.array([r.n for r in g])[np.argmin([shapely.distance(r.line_, q) / r.half for r in g], 0)]


class Tri:
    """one triangle of a strip: everything at a corner that mend() puts on its edge is mixed from its own three"""
    __slots__ = ('p', 'inv')
    def __init__(self, p): self.p = p; a, b, c = p.xy; self.inv = np.linalg.inv(np.array((b - a, c - a), float).T)
    def mix(self, A, q): u, v = self.inv @ (np.array(q, float) - self.p.xy[0]); return A[0] * (1 - u - v) + A[1] * u + A[2] * v


class Paint:
    """look for seams.Plan: the paint ground_look gives each surface at a place, snow as a share"""
    def __init__(self, C): self.C, self.P = C, None

    def __call__(self, x, y):
        import shapely, winter_mats as WM, ground_look as LK
        x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel(); L = self.C.gl; at = np.full(len(x), -1); pt = shapely.points(x, y); out = dict(b=np.zeros(len(x)), snow=np.zeros(len(x)), wet=np.zeros(len(x)), tint=np.zeros((len(x), 3))); S = L.snow
        for k, f in self.P.F.items():
            if not f.is_empty: shapely.prepare(f); m = np.nonzero(shapely.intersects(f, pt))[0]; at[m] = road_at(self.P, k, np.c_[x, y][m]) if k >= 0 and len(m) else k
        keep = (list(S.seen), {k: list(v) for k, v in S.have.items()}) if S else None
        for k in np.unique(at):
            m = np.nonzero(at == k)[0]; r = self.P.by[int(k)]
            for c in (('field', 'dirt') if k < 0 else (r.cls,)):
                n = m if k >= 0 else m[(L.at(L.earth, x[m], y[m]) > .05) == (c == 'dirt')]
                if not len(n): continue
                q = M.Piece(None, None, Reg(self.P, r) if k >= 0 and r.line else None); q.z = c; B, T = L.paint([(q, [(x[i], y[i]) for i in n])], plain=True); key = LK.CLS[c][0]
                t = np.maximum.accumulate(np.array(WM.TAB[key])) + np.arange(41) * 1e-6; out['b'][n] = B[:, 0]; out['snow'][n] = np.where(B[:, 1] > .004, np.interp(B[:, 1], np.linspace(0, 1, 41), t), 0); out['wet'][n] = B[:, 2]; out['tint'][n] = T[:, :3]
        if S: S.seen, S.have = keep; S.trees.clear(); S.tree = None
        return out


# ---------------------------------------------------------------- planning
def regions(C, roads, patches):
    """the Sheet's surfaces in its own order. cls = class of ground_look"""
    import ground as GR, ground_far as FA
    out = [dict(id=g['id'], cls=GR.GROUNDS[g['id']], poly=[tuple(map(float, q)) for q in g['poly']], street=g['id'].startswith('gate_street')) for g in C.d['grounds'] if len(g['poly']) > 2 and g['id'] in GR.GROUNDS]
    for i, (ln, kind) in enumerate(FA.ways(C)):
        if kind != 'ditch': out.append(dict(id='%s%d' % (kind, i), cls='lane' if kind == 'track' else 'slab', line=[tuple(map(float, q[:2])) for q in ln], half=62.0 if kind == 'track' else 150.0))
    gravel = {r['id'] for r in C.d['roads'] if r['surface'] == 'gravel'}
    for r in roads: out.append(dict(id=r['id'], cls='gravel' if r['id'] in gravel else r['kind'], line=[tuple(map(float, q[:2])) for q in r['line']], half=float(r['half']), loop=bool(r.get('loop')), **({'street': False} if r['kind'] == 'ballast' else {})))
    for i, r in enumerate(patches): import shapely; out += [dict(id='%s%d_%d' % (r['tag'], i, j), cls='bare' if r['tag'] == 'hole' else 'mud', poly=list(q.exterior.coords)[:-1], street=False) for j, q in enumerate(shapely.get_parts(shapely.union_all([shapely.Polygon(p) for _, p in r['outline']], grid_size=1 / 64)))]
    for r in out: r['mat'] = SURFACE[r['cls']]
    return out


def plan(C, roads):
    """C.seams. Call it after the Sheet has its areas and roads and before it is built"""
    import seams as Q
    R = regions(C, roads, [r for r in C.sheet.roads if r['tag'] in ('hole', 'ford')]); look = Paint(C)

    def begin(P):
        look.P = P
        for r in P.regions:
            r.cls = R[r.n]['cls']
            if r.line: segments(r)
    def height(x, y): return np.array([C.surf(a, b) for a, b in zip(np.ravel(x), np.ravel(y))])
    P = C.seams = Q.from_layout(C.d, height, look, regions=R, begin=begin); C.note('seams: ' + P.report().split('\n')[0]); return P


def cut(C, P, look):
    """pieces of the Sheet -> pieces of the plan"""
    import shapely
    from shapely import STRtree
    p = C.seams; A = np.array([shapely.Polygon(q.p) for q in P], object); tree = STRtree(A); done = np.zeros(len(P), bool); out = []; cover = shapely.union_all([p.cut] + [f.poly for f in p.surfaces], grid_size=1 / 64); shapely.prepare(cover); home = {}
    for r in C.sheet.roads:
        for _, fr, *_ in r['quads']:
            if fr is not None: home[id(fr)] = r['tag']
    def put(q, g, k, r):
        """the polygon g, once the piece q, as surface k"""
        if k is None or k < 0 and q.cls in FREE: cls, fr = q.cls, q.fr
        elif k < 0: cls, fr = 'auto', None
        else: cls = r.cls; fr = Reg(p, r, q.fr if isinstance(q.fr, M.Strip) and home.get(id(q.fr)) == r.id else None, tuple(float(c) for c in np.mean(q.p, 0))) if r.line else r.yaw
        for h in shapely.get_parts(g):
            if h.geom_type != 'Polygon' or h.area < 2e-3: continue
            x = shapely.get_coordinates(shapely.normalize(h).exterior)[:-1][::-1]; e = np.roll(x, -1, 0) - x; f = np.roll(e, -1, 0)
            if h.interiors or ((e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]) < -1e-6 * (1 + np.hypot(*e.T) * np.hypot(*f.T))).any(): L = [np.array(t.exterior.coords)[:3] for t in shapely.get_parts(shapely.constrained_delaunay_triangles(h))]
            else: L = [x]
            for x in L:
                if ((x[:, 0] * np.roll(x[:, 1], -1) - x[:, 1] * np.roll(x[:, 0], -1)).sum()) < 0: x = x[::-1]
                out.append(M.Piece([(float(a), float(b)) for a, b in x], cls, fr))
    for f in p.surfaces:
        shapely.prepare(f.poly); i = np.sort(tree.query(f.poly, 'intersects')); inn = shapely.covers(f.poly, A[i]); G = A[i].copy(); G[~inn] = shapely.intersection(A[i][~inn], f.poly); done[i[inn]] = True
        who = road_at(p, f.n, shapely.get_coordinates(shapely.centroid(A[i]))) if f.n >= 0 and len(i) else np.full(len(i), f.n)
        for k, g, n in zip(i, G, who): put(P[k], g, n, p.by[int(n)])
    i = np.nonzero(~done & ~shapely.covers(cover, A))[0]                                                    # outside the plan, under houses and bridges
    for k, g in zip(i, shapely.difference(A[i], cover)): put(P[k], g, None, None)
    box = C.shell
    for t in p.pieces: q = M.Piece([tuple(map(float, c)) for c in t.xy], 'seam', Tri(t)); out.append(q)
    fades(C, look); return out


def fades(C, L):
    """open ground beside a strip shows its first layer: the rasters of earth, mud and salt run out there"""
    p = C.seams
    if p.tree_ is None: return
    d = p.tree_.query(np.stack([L.X.ravel(), L.Y.ravel()], 1), distance_upper_bound=180.0)[0].reshape(L.X.shape); d = np.minimum(d, 180); ss = lambda a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((d - a) / (b - a), 0, 1))
    far = ss(90, 170); L.mud = L.mud * far; L.salt = L.salt * far; L.earth = np.maximum(L.earth * ss(4, 64), 0)


# ---------------------------------------------------------------- for ground_look
def uv(m, q, p, T, strip):
    """texture place of a corner of the piece q in pictures"""
    f = q.fr
    if isinstance(f, Tri): return tuple(float(c) for c in f.mix(f.p.uv, p))
    if isinstance(f, Reg) and f.r.frame[0] == 'line': return f.uv(p)
    if strip and m in ('g_sett', 'g_slab', 'g_base'): s, t = f.st(p); return (-t / T, -s / T) if m == 'g_sett' else (t / T, s / T)
    a = 0.0 if strip else math.radians(f or 0.0); c, s = math.cos(a), math.sin(a); return (p[0] * c + p[1] * s) / T, (p[0] * s - p[1] * c) / T


def rows(pieces):
    """paint and tint of the strips' corners"""
    B = np.array([q.fr.mix(q.fr.p.paint, p) for q, c in pieces for p in c]); T = np.array([q.fr.mix(q.fr.p.tint, p) for q, c in pieces for p in c]); return np.clip(B, 0, 1), np.clip(T, .2, 1)


def fade(C, w, x, y): return w * C.seams.fade(x, y)


# ---------------------------------------------------------------- heights
def lift(C, V, keep):
    """height of each corner over the terrain: {corner: u}. Also makes C.surf follow it"""
    up = {}
    for q, k in keep:
        if isinstance(q.fr, Tri):
            for i in k: up.setdefault(i, float(q.fr.mix(q.fr.p.dz, V[i])))
    surf(C); return up


def surf(C):
    base = C.surf; H = {}; S = 32.0
    for t in C.seams.pieces:
        if np.abs(t.dz).max() < .05: continue
        q = Tri(t); a, b = t.xy.min(0), t.xy.max(0)
        for i in range(int(a[0] // S), int(b[0] // S) + 1):
            for j in range(int(a[1] // S), int(b[1] // S) + 1): H.setdefault((i, j), []).append((float(t.xy[0][0]), float(t.xy[0][1]), *map(float, q.inv.ravel()), *map(float, t.dz)))

    def top(x, y):
        z = base(x, y)
        for ax, ay, a, b, c, d, z0, z1, z2 in H.get((int(x // S), int(y // S)), ()):
            u, v = a * (x - ax) + b * (y - ay), c * (x - ax) + d * (y - ay)
            if u >= -1e-6 and v >= -1e-6 and u + v <= 1.000001: return z + z0 * (1 - u - v) + z1 * u + z2 * v
        return z
    C.surf = top


def normals(C, V, keep):
    """the terrain's normals, leaning with what the soft strips rise; on the rim the terrain's own, so no line shows there"""
    N, flat = {}, set()
    for q, k in keep:
        if not isinstance(q.fr, Tri): flat.update(k); continue
        t = q.fr.p
        if t.hard: continue
        g = q.fr.inv.T @ np.array((t.dz[1] - t.dz[0], t.dz[2] - t.dz[0]), float); a = 1 / abs(np.linalg.det(q.fr.inv))
        for i in k: o = N.setdefault(i, [0, 0, 0]); o[0] += g[0] * a; o[1] += g[1] * a; o[2] += a
    lean = {(round(V[i][0], 2), round(V[i][1], 2)): (o[0] / o[2], o[1] / o[2]) for i, o in N.items() if i not in flat and abs(o[0]) + abs(o[1]) > 1e-3 * o[2]}

    def f(P):
        n = np.asarray(C.T.normals(P), float); n = n / n[:, 2:3]
        for i, q in enumerate(np.asarray(P)):
            g = lean.get((round(float(q[0]), 2), round(float(q[1]), 2)))
            if g: n[i, :2] -= g
        return n / np.linalg.norm(n, axis=1, keepdims=True)
    return f
