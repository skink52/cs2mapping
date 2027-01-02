"""seams.py: how the surfaces of the ground meet. Takes roads and yards with their materials, gives a plan partition without holes or overlaps in which every border has a built transition. Specification: models/ground/SEAMS.md.

  p = plan(regions, base='grass', height=None, look=None, near=None, obstacles=(), keep=None, opts=None)        p = from_layout(d)
  p.pieces     triangles of the strips: dict(xy, dz, uv, paint, tint: one row a corner; mat = material key, sg = smoothing group, lane, hard). The ground's height at a corner plus dz
  p.patches    dict(id, mat, poly, frame): ground that changed its surface against the plain painter's order (a road cut at its mouth, a rounded corner)
  p.faces      dict(id, mat, poly, frame): every surface after planning; p.surfaces: the same without the strips, outline corner for corner that of the strips
  p.cut        outline of all strips (shapely). p.overlays: dict(name, xy, uv, why), marks for csgo_static_overlay
  p.fade(x, y) 0..1: the surfaces' own layer B (paint x) times this, so that a strip finds the plain layer A at its rim
  p.borders, p.nodes, p.report(), p.meshes(height) -> [dict(v, f, mat, uv, paint, tint, smooth)] for g2_view.Scene.mesh(**m); p.ground(box) the same for the surfaces
  check(p)     -> list of faults in words, empty when all is well
  python tools/gen/seams.py [layout.json] [--at x,y] [--shot name] [--tex folder] [--bare share of snow] [--tag text]      report and pictures (models/ground/out/pics/seams_*.jpg)

Order of the work: a road that only ends in another goes under it; roads are planned (mouths square to the lesser road, rounded corners, hubs where only ends meet), painted over each other, thin leftovers go to a neighbour; borders become arcs, arcs get a treatment, hard ones run through corners as
chains; each arc gets lanes along it, higher ranks clip lower ones; all lines are noded on a grid of 1/64 u and triangulated as one mesh, so neighbours share their corners. Height, paint and texture place come from the lane a corner lies in.
Where only ends meet the place belongs to the best paved road. The rims of every row of stones are swept bare (the snow of a row lies in the row's own frame, over a rim its picture would be cut). A lane beside a surface it has no layer of becomes that surface (_foreign).
Round corners of blends the ground itself belongs to the strips ('plain'); kerbs are let down where nothing stands behind them, before doors, tank routes and where a road ends in a yard; where two strips meet they show what both have, else shovelled snow (spots).
Needs numpy, scipy, shapely 2.1. AI-generated for skink52. Rendered in software, not seen in CS2."""
import json, math, os, sys
import numpy as np
import shapely
from shapely import STRtree
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box as Box
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(os.path.dirname(HERE)); GROUND = PROJ + '/models/ground'
if GROUND not in sys.path: sys.path.append(GROUND)
import g2_pairs as GP
from g2_edge import ROWS, JOINTS
G, UNIT, GREY = 1 / 64, 512.0, .85
STONE, RIGID, PAVED = ('sett', 'cobble'), ('slab', 'base'), ('sett', 'cobble', 'slab', 'base', 'asphalt'); DRIVE = PAVED + ('gravel', 'earth', 'mud', 'yard')
SOFT = ('gravel', 'ballast', 'ash', 'earth', 'mud', 'yard', 'ice', 'grass', 'snow'); RIM = GP.RIM
KERB_H, KERB_LOW, GUTTER, KERB_W = 8.0, 1.0, 21.0, 13.9                # street to kerb top: 8.3 u at most (gutter .3 under the street)
RANK = {'kerb': 6, 'edge': 5, 'slab': 4, 'tar': 3, 'pair': 2, 'apron': 1}
OPTS = dict(step=24.0, hard_step=42.0, radius=(110, 85, 64, 44, 28), sliver=24.0, verge=84.0, domain=None, min_run=110.0, heap=True)


class Bag(dict):
    __getattr__ = dict.__getitem__
    def __setattr__(s, k, v): s[k] = v


def ss(a, b, x): t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def snap(a): return np.round(np.asarray(a, float) / G) * G
def polys(g, least=1e-9):
    """all polygons in a geometry"""
    return [] if g is None or g.is_empty else [g] if g.geom_type == 'Polygon' and g.area > least else [q for h in getattr(g, 'geoms', ()) for q in polys(h, least)]


def flat(a):
    """only the polygons of each geometry of an array"""
    a = np.asarray(a, object); k = ~np.isin(shapely.get_type_id(a), (3,))
    if k.any(): a[k] = [MultiPolygon(polys(q)) if len(polys(q)) != 1 else polys(q)[0] for q in a[k]]
    return a


def only(a): return a if a.geom_type in ('Polygon', 'MultiPolygon') else MultiPolygon(polys(a))
def minus(a, b): return only(shapely.difference(only(a), only(b), grid_size=G))
def plus(gs): gs = [only(g) for g in gs if g is not None and not g.is_empty]; return only(shapely.union_all(gs, grid_size=G)) if gs else Polygon()
def both(a, b): return only(shapely.intersection(only(a), only(b), grid_size=G))


def noise(x, y, L, seed=0):
    """smooth noise of about L units, -1..1, the same on every machine"""
    x, y = np.asarray(x, float) / L + seed * 17.13, np.asarray(y, float) / L - seed * 9.71; i, j = np.floor(x), np.floor(y); a, b = x - i, y - j; a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    def h(p, q): v = np.sin(p * 127.1 + q * 311.7 + seed * 74.7) * 43758.5453; return (v - np.floor(v)) * 2 - 1
    return (h(i, j) * (1 - a) + h(i + 1, j) * a) * (1 - b) + (h(i, j + 1) * (1 - a) + h(i + 1, j + 1) * a) * b


# ---------------------------------------------------------------- paint: share of a layer -> vertex paint
_TAB = {}
def _tables():
    if _TAB: return _TAB
    f = GROUND + '/out/addon/ground2.json'; d = json.load(open(f)) if os.path.exists(f) else {}; _TAB.update({(k, 2): v for k, v in d.get('table', {}).items()}); _TAB.update({(k, 1): v for k, v in d.get('share_b', {}).items()}); r = np.random.default_rng(3)
    import g2_vmats as VM
    h, u = r.beta(2, 2, 6000), r.beta(2, 2, 6000); _TAB[None, 1] = [float(VM.weight(p, h, u - .5, .20, 1.0).mean()) for p in np.linspace(0, 1, 41)]; _TAB[None, 2] = [float(VM.weight(p, h, u - .5, .12, 2.0).mean()) for p in np.linspace(0, 1, 41)]; return _TAB


def paint_for(key, share, which=2):
    """vertex paint that gives a share of layer C (which = 2) or B (1)"""
    T = _tables(); t = np.maximum.accumulate(np.asarray(T.get((key, which), T[None, which]), float)) + np.arange(41) * 1e-7; return np.where(np.asarray(share) <= .004, 0, np.interp(share, t, np.linspace(0, 1, 41)))


# ---------------------------------------------------------------- regions
def tape(line, half, loop=False):
    """the plan of a road: butt ends, outer corners of bends rounded"""
    q = [tuple(p[:2]) for p in line]
    if loop and math.dist(q[0], q[-1]) > 1: q.append(q[0])
    return shapely.set_precision(LineString(q).buffer(half, cap_style='flat', join_style='round', quad_segs=5), G)


def _axis(line):
    """the line the courses of a road follow: bends laid out as wide as the line lets them, so that the setts fan out instead of being stretched in one spot"""
    p = [np.array(q) for q in shapely.get_coordinates(shapely.remove_repeated_points(line, .5))]; loop = math.dist(p[0], p[-1]) < .01; n = len(p); out = [] if loop else [p[0]]
    for i in range(n - 1) if loop else range(1, n - 1):
        a, b, c = p[i - 1 if i or not loop else n - 2], p[i], p[i + 1]; l0, l1 = math.dist(a, b), math.dist(b, c); u, v = (b - a) / l0, (c - b) / l1; th = math.acos(np.clip(u @ v, -1, 1)); t = .498 * min(l0, l1)
        if th < .02: out.append(b); continue
        R = t / math.tan(th / 2); sg = 1 if u[0] * v[1] - u[1] * v[0] > 0 else -1; o = b - u * t + np.array((-u[1], u[0])) * R * sg; r = b - u * t - o; k = np.linspace(0, sg * th, max(3, math.ceil(th / .03)))[:, None]; out += list(o + r * np.cos(k) + np.array((-r[1], r[0])) * np.sin(k))
    return LineString(out + [out[0] if loop else p[-1]])


def _regions(regions):
    out = []
    for i, r in enumerate(regions):
        q = Bag(id=r.get('id', 'r%d' % i), mat=r['mat'], line=[tuple(map(float, p[:2])) for p in r['line']] if r.get('line') else None, half=float(r.get('half', 170)), loop=bool(r.get('loop')), n=i, yaw=float(r.get('yaw', 0)))
        if q.mat not in RIM: raise ValueError('seams: surface %r of %s is not known' % (q.mat, q.id))
        q.poly = tape(q.line, q.half, q.loop) if q.line else shapely.set_precision(shapely.make_valid(Polygon(r['poly'])).buffer(0), G); q.street = bool(r.get('street', q.line is not None and q.mat in DRIVE)); q.line_ = LineString(q.line + q.line[:1] * (q.loop and math.dist(q.line[0], q.line[-1]) > 1)) if q.line else None
        q.axis = _axis(q.line_) if q.line else None; q.frame = ('line', q.n) if q.line and q.mat in ('sett', 'slab', 'base') else ('world', q.yaw); out.append(q)
    return out


def _order(R):
    """a road that only ends in another one never cuts it: it goes under, whatever it is paved with"""
    for _ in range(len(R)):
        for j in range(len(R) - 1, 0, -1):
            q = R[j]
            if not q.line or q.loop or not q.street: continue
            under = [i for i in range(j) if R[i].line and R[i].street and q.line_.intersection(R[i].poly).length < q.line_.length * .6 and any(R[i].poly.distance(Point(p)) < 20 and (R[i].loop or min(math.dist(p, R[i].line[0]), math.dist(p, R[i].line[-1])) > R[i].half * 1.1) for p in (q.line[0], q.line[-1])) and not any(o.geom_type == 'LineString' and o.length > 1 and not any(o.distance(Point(p)) < 21 for p in (q.line[0], q.line[-1])) for o in shapely.get_parts(q.line_.intersection(R[i].poly)))]
            if under: R.insert(under[0], R.pop(j)); break
        else: break
    grade = lambda q: 3 if q.mat in STONE + ('asphalt',) else 2 if q.mat in RIGID else 1 if q.mat in ('gravel', 'yard') else 0
    for q in list(R):                                                             # where only ends meet the place belongs to the best paved road, not to the lane that was drawn last
        if not (q.line and q.street) or q.loop: continue
        for p in (q.line[0], q.line[-1]):
            w = [i for i, r in enumerate(R) if r.line and r.street and not r.loop and min(math.dist(p, r.line[0]), math.dist(p, r.line[-1])) < min(r.half, q.half) * .8]; i = next(k for k, r in enumerate(R) if r is q)
            if len(w) > 2 and max(w) > i and grade(q) > max(grade(R[k]) for k in w if k > i): R.insert(max(w), R.pop(i))
    for i, r in enumerate(R):
        if r.frame[0] == 'line': r.frame = ('line', i)
        r.n = i
    return R


def _hubs(R):
    """places where only road ends meet: the greatest road gets a round end there, as wide as itself, and the others stop before it"""
    ends = [(r.n, e, r.line[0 if e == 0 else -1]) for r in R if r.line and not r.loop and r.street for e in (0, 1)]; used, hubs = set(), []
    for k, (n, e, p) in enumerate(ends):
        if k in used: continue
        c = [m for m, q in enumerate(ends) if m not in used and math.dist(q[2], p) < min(R[n].half, R[q[0]].half) * .8 and (q[0] != n or m == k)]; who = [ends[m][0] for m in c]
        if len(c) < 2 or any(r.n not in who and r.street and r.line and r.n > max(who) and r.line_.distance(Point(p)) < r.half for r in R): continue
        used |= set(c); at = tuple(np.mean([ends[m][2] for m in c], 0)); g = max(who); d = []
        for m in c: r = R[ends[m][0]]; q = np.array(r.line_.interpolate(150 if ends[m][1] == 0 else r.line_.length - 150).coords[0]) - at; d.append(q / (np.linalg.norm(q) + 1e-9))
        if len(c) == 2 and d[0] @ d[1] < -.80: continue                                              # two roads in one line: a plain butt joint
        R[g].poly = plus([R[g].poly, Point(at).buffer(R[g].half, quad_segs=8)]); hubs.append(Bag(at=at, roads=[R[w].id for w in who], great=R[g].id))
    return hubs


def _mouths(R, obst, O):
    """cuts each lesser road square to its own axis just outside the greater one, rounds the corners"""
    carr = [r for r in R if r.street and r.line]; give = {r.n: [] for r in R}; log = []; fence = obst.buffer(KERB_W + 2) if not obst.is_empty else obst
    for r in carr:
        up = [q for q in R if q.n > r.n and q.street and q.poly.intersects(r.poly) and not (q.line and not q.loop and q.line_.length < 2 * q.half and q.line_.intersection(r.poly).length > .5 * q.line_.length)]                              # a patch of a few metres is no road to give way to
        if not up: continue
        U = plus([q.poly for q in up]); L = r.line_.length; S = np.arange(0, L + 4, 8.0).clip(0, L); P = shapely.get_coordinates(shapely.line_interpolate_point(r.line_, S)); A = shapely.get_coordinates(shapely.line_interpolate_point(r.line_, np.clip(S - 6, 0, L))); B = shapely.get_coordinates(shapely.line_interpolate_point(r.line_, np.clip(S + 6, 0, L))); T = B - A; T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9; N = np.stack([-T[:, 1], T[:, 0]], 1)
        ch = shapely.linestrings(np.stack([P - N * (r.half - 1), P + N * (r.half - 1)], 1)); In = U.buffer(-1); shapely.prepare(In); hit, full = shapely.intersects(In, ch), shapely.covers(In, ch); k = 0
        while k < len(S):
            if not hit[k]: k += 1; continue
            a = k
            while k < len(S) and hit[k]: k += 1
            b = k - 1; f = np.nonzero(full[a:b + 1])[0]
            for side, (e, room, ok) in enumerate(((a, S[a], a > 0), (b, L - S[b], b < len(S) - 1))):
                if not ok or room < 60: continue
                sg = -1 if side == 0 else 1; m = (f[0] if side == 0 else len(range(a, b + 1)) - 1 - f[-1]) * 8.0 if len(f) else (b - a) * 8.0; p, t, n = P[e] + T[e] * sg * 8, T[e] * sg, N[e]; great = min(up, key=lambda q: (round(q.poly.distance(Point(p)) / 24), -q.n)); skew = m > 2.3 * r.half
                W = Box(*(p - 3.2 * r.half - 260), *(p + 3.2 * r.half + 260)); H = both(plus([q.poly for q in carr + [v for v in up if not v.line]]), W); rim = both(r.poly.exterior if r.poly.geom_type == 'Polygon' else r.poly.boundary, U.boundary.buffer(1.5)); cor = [c for c in (shapely.get_coordinates(rim) if not rim.is_empty else ())]; fills, reach = [], 0.0
                for sd in (-1, 1):
                    c = [q for q in cor if ((q - p) @ n) * sd > 0 and np.linalg.norm(q - p) < 2.6 * r.half + m]
                    if not c: continue
                    c = np.array(min(c, key=lambda q: abs(np.linalg.norm(q - p) - r.half))); back = []
                    for rad in O['radius']:
                        F = [q for q in polys(minus(H.buffer(rad, quad_segs=7).buffer(-rad, quad_segs=7), H), 3.0) if q.distance(Point(c)) < max(14, .12 * rad)]
                        if F and not any(q.intersects(fence) for q in F): back = F; break
                    fills += back
                    for q in back: reach = max(reach, float((shapely.get_coordinates(q) - p).dot(t).max()))
                if skew: give[great.n] += [q for q in fills]; log.append(Bag(road=r.id, into=great.id, at=tuple(p), skew=True)); continue
                ext = min(max(reach, 0) + 6, 150.0, room * .6); ext = max(ext, 14.0); q0 = p + t * ext; back = (b - a) * 4.0 + m + r.half; zone = Polygon([q0 + n * (r.half + 240), q0 - n * (r.half + 240), q0 - n * (r.half + 240) - t * (back + ext), q0 + n * (r.half + 240) - t * (back + ext)]); give[great.n].append(both(plus([r.poly] + fills), zone)); rest = minus(plus(fills), zone) if fills else None
                if rest is not None and not rest.is_empty: give[r.n].append(rest)
                log.append(Bag(road=r.id, into=great.id, at=tuple(q0), skew=False, dir=tuple(t), half=r.half))
    for r in R:
        if give[r.n]: r.poly = plus([r.poly] + [g for g in give[r.n]])
    return log


def _paint(R, dom, obst):
    """painter's order: what is seen of each region; [-1] = the free ground"""
    top, out = Polygon(), {}
    for r in reversed(R): out[r.n] = both(minus(r.poly, top), dom); top = plus([top, r.poly])
    out[-1] = minus(dom, top)
    if not obst.is_empty: out = {k: minus(v, obst) for k, v in out.items()}
    return out


def _slivers(F, w):
    """parts of a surface thinner than w go to the neighbour they share most border with"""
    moved = 0
    for _ in range(3):
        todo = []
        for k, f in F.items():
            for q in polys(f):
                o = q.buffer(-w / 2, join_style='mitre'); o = o.buffer(w / 2 + .05, join_style='mitre', mitre_limit=8) if not o.is_empty else o; todo += [(k, t) for t in (polys(minus(q, o), 40.0) if not o.is_empty else [q])]
        if not todo: break
        n0 = moved
        for k, t in todo:
            if F[k].is_empty: continue
            t = both(t, F[k]); best = max(((F[j].intersection(t.buffer(.1)).area, j) for j in F if j != k and not F[j].is_empty and F[j].intersects(t)), default=(0, None))
            if best[1] is None or t.is_empty: continue
            F[k] = minus(F[k], t); F[best[1]] = plus([F[best[1]], t]); moved += 1
        if moved == n0: break
    return moved


def _scraps(F, by, most=16000.0):
    """a corner of a road that a greater one cut off, and that no wheel of its own road reaches, goes to the neighbour: no lonely shard of slabs between asphalt and gravel"""
    n = 0
    for k in list(F):
        r = by[k]; P = polys(F[k])
        if not r.line or not r.street or len(P) < 2: continue
        big = max(q.area for q in P)
        for q in P:
            if q.area > min(most, .3 * big) or q.intersection(r.line_).length > 30: continue
            best = max(((F[j].intersection(q.buffer(.1)).area, j) for j in F if j != k and not F[j].is_empty and F[j].intersects(q)), default=(0, None))
            if best[1] is not None: F[k] = minus(F[k], q); F[best[1]] = plus([F[best[1]], q]); n += 1
    return n


def _verges(F, by, w):
    """a strip of open ground narrower than w between a street and a paved yard is paved over like the yard: nobody leaves grass behind a kerb for two feet"""
    pave = [k for k in F if k >= 0 and not by[k].street and by[k].mat in PAVED and not F[k].is_empty]; n = 0
    for k in [k for k in F if by[k].mat in ('grass', 'snow', 'earth') and not by[k].street and not F[k].is_empty] if pave else ():
        near = shapely.union_all([F[j] for j in pave]).buffer(w); wide = F[k].buffer(-w / 2, join_style='mitre').buffer(w / 2 + .05, join_style='mitre'); street = shapely.union_all([f for j, f in F.items() if by[j].street]).buffer(.2)
        for t in polys(minus(both(F[k], near), wide), 60.0):
            j = max(pave, key=lambda j: F[j].intersection(t.buffer(.1)).area)
            if F[j].intersection(t.buffer(.1)).area > 2 and t.intersects(street): F[k] = minus(F[k], t); F[j] = plus([F[j], t]); n += 1
    return n


# ---------------------------------------------------------------- borders
def _arcs(F, dom, obst):
    """borders between surfaces as arcs [(k left, k right, points)] and the free ends"""
    ks = [k for k in F for _ in polys(F[k])]; ps = [q for k in F for q in polys(F[k])]; net = shapely.node(shapely.union_all([p.boundary for p in ps], grid_size=G)); cells = shapely.get_parts(shapely.polygonize([net])); tree = STRtree(ps); edge = {}
    for c in cells:
        q = c.representative_point(); w = [i for i in tree.query(q, 'within')]
        if not w: continue
        k = ks[w[0]]
        for ring, ccw in [(c.exterior, True)] + [(r, False) for r in c.interiors]:
            v = [tuple(p) for p in np.asarray(ring.coords)]; v = v if ring.is_ccw == ccw else v[::-1]
            for a, b in zip(v, v[1:]): edge[a, b] = k
    E = {}
    for (a, b), k in edge.items():
        o = edge.get((b, a))
        if o is not None and o != k and (b, a) not in E: E[a, b] = (k, o)
    at = {}; touch = {}
    for (a, b), k in edge.items(): touch.setdefault(a, set()).add(k); touch.setdefault(b, set()).add(k); (edge.get((b, a)) is None) and (touch[a].add('x'), touch[b].add('x'))
    for (a, b) in E: at.setdefault(a, []).append((a, b)); at.setdefault(b, []).append((a, b))
    def stop(v): return len(at[v]) != 2 or len(touch[v]) > 2
    def left(e, frm): return E[e][0] if e[0] == frm else E[e][1]
    out, seen = [], set()
    for start in [v for v in at if stop(v)] + list(at):
        for e in at[start]:
            if e in seen: continue
            line, v, kl, kr = [start], start, left(e, start), None; kr = E[e][1] if E[e][0] == kl and e[0] == start else E[e][0]
            while True:
                seen.add(e); v = e[1] if e[0] == v else e[0]; line.append(v)
                if stop(v) or v == start: break
                nx = [q for q in at[v] if q not in seen]
                if not nx: break
                e = nx[0]
            out.append((kl, kr, np.array(line)))
    return out, shapely.union_all([LineString(e) for e in edge if (e[1], e[0]) not in edge])


def _clean(p, tol=.4, closed=False, wall=None):
    """fewer corners: none nearer than 5 u to the next unless the line bends there"""
    if len(p) < 3: return p
    q = np.asarray(LineString(p).simplify(tol).coords); keep = [0]
    for i in range(1, len(q) - 1):
        if math.dist(q[i], q[keep[-1]]) > 5 and (math.dist(q[i], q[-1]) > 5): keep.append(i)
    q = [q[i] for i in keep + [len(q) - 1]]
    if not closed:                                                                # a jog of a few units at the very end, where no stone finds room: left out, or cut off on the slant where a wall stands in the way
        for e in (0, 1):
            q = q[::-1] if e else q
            while len(q) > 2:
                u, v = q[1] - q[0], q[2] - q[1]; l, m = np.hypot(*u), np.hypot(*v)
                if l > 14 or u @ v > (.6 if m > 20 else .3) * l * m: break
                if wall is None or LineString([q[0], q[2]]).intersection(wall).length < 1: q.pop(1); continue
                c = q[1] + v / m * min(26, .5 * m)
                if m > 40 and LineString([q[0], c]).intersection(wall).length < 2: q[1] = c
                break
            q = q[::-1] if e else q
    return np.array(q)


def _round(p, r, closed=False, least=0.0):
    """corners of a line over 22 degrees laid out as arcs of short chords"""
    p = [np.array(q, float) for q in p]; n = len(p); out = [] if closed else [p[0]]; rng = range(n - 1) if closed else range(1, n - 1)
    for i in rng:
        a, b, c = p[i - 1 if i or not closed else n - 2], p[i], p[(i + 1)]; u, v = b - a, c - b; l0, l1 = np.linalg.norm(u), np.linalg.norm(v)
        if min(l0, l1) < 1e-6: continue
        u, v = u / l0, v / l1; th = math.acos(np.clip(u @ v, -1, 1)); t = min(r * math.tan(th / 2), .46 * l0, .46 * l1)
        if th < .38 or t < 3 or t / math.tan(th / 2) < least: out.append(b); continue
        R = t / math.tan(th / 2); sg = 1 if u[0] * v[1] - u[1] * v[0] > 0 else -1; s = b - u * t; o = s + np.array((-u[1], u[0])) * R * sg; m = max(2, math.ceil(th / .28)); a0 = math.atan2(*(s - o)[::-1]); out += [o + R * np.array((math.cos(a0 + sg * th * k / m), math.sin(a0 + sg * th * k / m))) for k in range(m + 1)]
    return np.array(out + ([out[0]] if closed else [p[-1]]))


def _blunt(p, closed=False, w=16.0):
    """sharp points of a surface (turns over 100 degrees) cut off: no stone goes round them"""
    p = [np.array(q, float) for q in p]; n = len(p); out = [] if closed else [p[0]]
    for i in range(n - 1) if closed else range(1, n - 1):
        a, b, c = p[i - 1 if i or not closed else n - 2], p[i], p[i + 1]; u, v = b - a, c - b; l0, l1 = np.linalg.norm(u), np.linalg.norm(v)
        if min(l0, l1) < 8 or (u @ v) / (l0 * l1) > -.17: out.append(b)
        else: t = min(w, .4 * l0, .4 * l1); out += [b - u / l0 * t, b + v / l1 * t]
    return np.array(out + ([out[0]] if closed else [p[-1]]))


def treatment(a, b, near):
    """a, b: region records of the two sides -> (treatment, True when a is the left side: the street, the stones, the harder one)"""
    if near and a.street != b.street and (a if a.street else b).mat in PAVED: return 'kerb', a.street
    def first(s): return (a.mat in s, b.mat in s)
    for s, name in ((STONE, 'edge'), (RIGID, 'slab')):
        x, y = first(s)
        if x or y: return name, a.n > b.n if x and y else x
    if a.mat == b.mat == 'asphalt': return 'tar', a.n > b.n                       # two lots of asphalt: a cut joint, sealed
    if 'asphalt' in (a.mat, b.mat): return 'shoulder', a.mat == 'asphalt'
    return 'blend', SOFT.index(a.mat) < SOFT.index(b.mat) or a.mat == b.mat and a.n > b.n


# a lane: key, kind, columns (d = units left of the border, height, share of the kerb's height, share of the slush ridge, paint x), row of the edge picture with the rows' places at the first and last column, smoothing group
def lane(key, kind, cols, row=None, v=None, sg=0, t=None): return Bag(key=key, kind=kind, cols=[tuple(c) + (0,) * (5 - len(c)) for c in cols], row=row, v=v, sg=sg, t=t)
def _own(m, d0, w, x0, rb=1.0, hb=0.0, open_=False):
    """the neighbour's own material beside a hard edge: trodden and dirty at the stones, plain at the rim"""
    key = {'grass': 'g_dirt', 'snow': 'g_dirt'}.get(m, RIM[m][0]); x0 = x0 if m in ('grass', 'snow', 'gravel', 'earth', 'mud', 'ballast', 'ash') else 0
    if open_ and m in ('grass', 'snow'): return [lane('s_grass_snow', 'own', [(d0, 0, 0, 0, 0), (d0 - .30 * w, 0, 0, rb, 0), (d0 - .66 * w, 0, 0, .6 * rb, 0), (d0 - w, 0, 0, 0, 0)], sg=40, t=(0, .2, .6, 1))]      # out of town: trodden snow goes over into clean snow
    return [lane(key, 'own', [(d0, 0, hb, 0, x0), (d0 - .28 * w, 0, .80 * hb, rb, .8 * x0), (d0 - .62 * w, 0, .32 * hb, .6 * rb, .4 * x0), (d0 - w, 0, 0, 0, 0)], sg=40)]


def _change(m, d0, w, sign=-1):
    """trodden snow (street side) goes over into clean snow. t runs 0..1 away from the street"""
    return lane('s_%s_snow' % ('grass' if m in ('grass', 'snow') else m), 'change', [(d0 + sign * w * t, 0, 0, 0, 0) for t in (0, .5, 1)], sg=40, t=(0, .5, 1))


def _pair(key, d0, d1, n=3, rb=(0, 0, 0, 0), rev=False): return lane(key, 'pair', [(d0 + (d1 - d0) * i / n, 0, 0, rb[min(i, len(rb) - 1)], (1 - i / n) if rev else i / n) for i in range(n + 1)], sg=40)
def _to(m, d0, at=1, rb=1.0):
    """from a gravel shoulder on to what lies beyond"""
    if m == 'gravel': return [lane('g_gravel', 'apron', [(d0, 0, 0, at * rb, 0), (d0 - 14, 0, 0, .6 * rb, .25), (d0 - 30, 0, 0, 0, 0)], sg=40)]
    g = [lane('g_gravel', 'apron', [(d0, 0, 0, at * rb, 0), (d0 - 16, 0, 0, .7 * rb, 0)], sg=40)]; d = d0 - 16
    if m in ('earth', 'mud', 'yard'): return g + [_pair('g_gravel', d, d - 54, 3, (.7 * rb, .2 * rb, 0, 0))]
    if m == 'ice': return g + [lane('g_gravel', 'bury', [(d, 0, 0, .7, 0), (d - 24, 0, 0, .8, 0)], sg=40), lane('g_ice', 'bury', [(d - 24, 0, 0, .8, 0), (d - 60, 0, 0, 0, 0)], sg=40)]
    n = 'grass' if m == 'snow' else m; return g + [_pair('s_gravel_' + n, d, d - 54, 3, (.7 * rb, .2 * rb, 0, 0)), _change(n, d - 54, 46)]


def lanes(tr, a, b, open_):
    """core (the same along a chain), left lanes, right lanes. a left, b right"""
    A, B = a.mat, b.mat; rb = 1.0 if open_ else .0
    if tr == 'kerb':
        core = [lane('g_edge', 'kerb', [(GUTTER, 0), (10, -.45), (0, -.3)], 'gutter', (0, 21), 1), lane('g_edge', 'kerb', [(0, -.3), (-1, -.9, 1)], 'kerb', (0, 8), 2), lane('g_edge', 'kerb', [(-1, -.9, 1), (-1.9, 0, 1)], 'kerb', (8, 9), 3), lane('g_edge', 'kerb', [(-1.9, 0, 1), (-KERB_W, 0, 1)], 'kerb', (9, 21), 4)]
        return core, [], _own(B, -KERB_W, 50, .75, hb=1.0, rb=0)
    if tr == 'edge':
        if B in STONE: return [lane('g_edge', 'edge', [(13, 0), (6.5, .3), (0, 0)], 'border', (0, 13), 5)], [], []
        core = [lane('g_edge', 'edge', [(17, 0), (8, .35), (0, .1)], 'course2', (0, 17), 5)]; return core, [], [lane('g_edge', 'tar', [(0, .1), (-3, 0)], 'tar', (1, 4), 6)] if B in PAVED else _own(B, 0, 64, .8, rb=rb, open_=open_)
    if tr == 'slab':
        core = [lane('g_edge', 'slab', [(14, 0), (0, 0)], 'slabedge', (0, 14), 7)]; return core, [], [lane('g_edge', 'tar', [(0, 0), (-3, 0)], 'tar', (1, 4), 6)] if B in PAVED else _own(B, 0, 46, .8, rb=rb) if B == 'gravel' else _to(B, 0, 0, rb)
    if tr == 'tar': return [lane('g_edge', 'tar', [(2.5, 0), (-2.5, 0)], 'tar', (0, 5), 6)], [], []
    if tr == 'shoulder': return [], [], [_pair('s_asphalt_gravel', 32, -8, 5, (0, .22 * rb, .45 * rb, .65 * rb, .85 * rb, rb))] + _to(B, -8, 1, rb)
    n = lambda m: 'grass' if m == 'snow' else 'earth' if m in ('mud', 'yard') else m; x, y = n(A), n(B)
    if 'ice' in (x, y): return [], [], [lane(RIM[A][0], 'bury', [(44, 0, 0, 0, 0), (20, 0, 0, .4, 0), (0, 0, 0, .9, 0)], sg=40), lane(RIM[B][0], 'bury', [(0, 0, 0, .9, 0), (-20, 0, 0, .4, 0), (-44, 0, 0, 0, 0)], sg=40)]
    if x == y: return [], [], [lane(RIM[A][0] if x != 'earth' else 'g_mud', 'apron', [(24, 0), (0, 0), (-24, 0)], sg=40)]
    if (x, y) == ('gravel', 'earth'): return [], [], [_pair('g_gravel', 36, -36, 4)]
    both_snow = RIM[A][2] == RIM[B][2] == 'snow'; out = [_pair('s_%s_%s' % (x, y), 34, -34, 4)]
    if not both_snow: out += [_change(y, -34, 46)] * (RIM[B][2] == 'snow'); out = [_change(x, 34, 46, 1)] * (RIM[A][2] == 'snow') + out
    return [], [], out


# ---------------------------------------------------------------- arcs with their lanes along chains
def _sig(ls): return tuple((l.key, l.kind, l.cols[0][0], l.cols[-1][0]) for l in ls)
def _flat(ls): return all(l.kind == 'own' for l in ls)
def _reach(ls): return max([abs(c[0]) for l in ls for c in l.cols], default=0.0)
def _near(A, p):
    from scipy.spatial import cKDTree
    return cKDTree(A).query(p)[1]
def _unit(v): return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


def _split(p, flag, least):
    """a line and a flag for places -> [(points, flag)], runs shorter than least given to their neighbours"""
    L = LineString(p); n = max(2, int(L.length / 24)); s = (np.arange(n) + .5) / n * L.length; f = np.asarray(flag(*shapely.get_coordinates(shapely.line_interpolate_point(L, s)).T), bool); runs = [[bool(f[0]), 0.0, 0.0]]
    for k in range(1, n):
        if f[k] != runs[-1][0]: runs[-1][2] = (s[k] + s[k - 1]) / 2; runs.append([bool(f[k]), runs[-1][2], 0.0])
    runs[-1][2] = L.length
    while len(runs) > 1:
        k = min(range(len(runs)), key=lambda i: runs[i][2] - runs[i][1])
        if runs[k][2] - runs[k][1] >= least: break
        runs[k][0] = not runs[k][0]; out = [runs[0]]
        for r in runs[1:]:
            if r[0] == out[-1][0]: out[-1][2] = r[2]
            else: out.append(r)
        runs = out
    cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; at = lambda v: snap(L.interpolate(v).coords[0]); out = []
    for f_, a, b in runs: q = [p[0] if a == 0 else at(a)] + [c for c, v in zip(p, cum) if a + 6 < v < b - 6] + [p[-1] if b == L.length else at(b)]; out.append((np.array(q), f_))
    return out


def _chain(A, nodes):
    """joins arcs of one treatment through their common ends, the straightest first; a kerb before a course before a slab edge"""
    nxt, prv = {}, {}
    for v, ends in nodes.items():
        arr, dep = [i for i, e in ends if e == 1], [i for i, e in ends if e == 0]; c = []
        for i in arr:
            for j in dep:
                a, b = A[i], A[j]
                if a.tr != b.tr or _sig(a.core) != _sig(b.core) or not (a.core or _sig(a.left) == _sig(b.left) or _sig(a.right) == _sig(b.right)): continue
                u, w = _unit(a.p[-1] - a.p[-2]), _unit(b.p[1] - b.p[0]); th = math.degrees(math.acos(np.clip(u @ w, -1, 1)))
                if th < (118 if a.core else 50): c.append((-RANK.get(a.tr, 0), th, i, j))
        for _, th, i, j in sorted(c):
            if i not in nxt and j not in prv: nxt[i] = j; prv[j] = i
    out, seen = [], set()
    for i in [i for i in range(len(A)) if i not in prv] + list(range(len(A))):
        if i in seen: continue
        c = [i]; seen.add(i)
        while c[-1] in nxt and nxt[c[-1]] not in seen: c.append(nxt[c[-1]]); seen.add(c[-1])
        out.append((c, c[-1] in nxt and nxt[c[-1]] == c[0]))
    return out


def _turn(n_in, n_out):
    """mitred normal of a corner"""
    m = n_in + n_out; return m * (2 / np.maximum(.6, (m * m).sum(-1, keepdims=True)))


class Strips:
    """quads of all lanes, as columns of numbers"""
    def __init__(s): s.cut = []; s.xy, s.dz, s.x, s.e, s.u, s.v, s.t, s.info = ([] for _ in range(8))

    def put(s, xy, dz, x, e, u, v, t, info): s.xy.append(xy); s.dz.append(dz); s.x.append(x); s.e.append(e); s.u.append(u); s.v.append(v); s.t.append(t); s.info += info


def _rows(base, L, r, seed):
    """which row of the picture a run of stones takes"""
    if base == 'kerb': return ('kerb_r', 'kerb_r2')[seed % 2] if r < 190 else 'kerb_' + 'abcde'[seed % 5]
    if base == 'gutter': return 'gutter_' + 'abcd'[seed % 4]
    if base == 'border': return 'border_' + 'abcd'[seed % 4]
    return (base, base + '_b')[seed % 2]


def _lay(P, chains, O):
    """stations along every chain, lanes across -> Strips"""
    A, S = P.arcs, Strips(); keepers = P.keep_; segs = [LineString(a.p) for a in A]; tree = STRtree(segs); P.stations = []
    for ci, (chain, loop) in enumerate(chains):
        hard = bool(A[chain[0]].core); tr = A[chain[0]].tr; pts, own = [], []
        for i in chain: q = A[i].p; pts += list(q[:-1]); own += [i] * (len(q) - 1)
        if not loop: pts.append(A[chain[-1]].p[-1])
        V = np.array(pts); m = len(own); d = np.array([V[(k + 1) % len(V)] - V[k] for k in range(m)]); l = np.linalg.norm(d, axis=1); d /= l[:, None]; nr = np.stack([-d[:, 1], d[:, 0]], 1)
        turn = np.zeros(m + 1); turn[1:m] = np.arccos(np.clip((d[:-1] * d[1:]).sum(1), -1, 1))
        if loop: turn[0] = turn[m] = math.acos(np.clip(d[-1] @ d[0], -1, 1))
        side_ = np.zeros(m + 1); side_[1:m] = np.sign(d[:-1, 0] * d[1:, 1] - d[:-1, 1] * d[1:, 0])
        if loop: side_[0] = side_[m] = np.sign(d[-1, 0] * d[0, 1] - d[-1, 1] * d[0, 0])
        bow = np.array([side_[k] if turn[k] >= turn[k + 1] else side_[k + 1] for k in range(m)]); rad = np.array([min(l[k] / max(turn[k] + turn[k + 1], 1e-3) * (2 if (turn[k] > .02) + (turn[k + 1] > .02) == 2 else 1), 1e4) if max(turn[k], turn[k + 1]) < .5 else 1e4 for k in range(m)])
        p, n, at, arc, seg = [], [], [], [], []; s0 = 0.0; free = [not loop and not P.passes(chain[0], 0), not loop and not P.passes(chain[-1], 1)]
        for k in range(m):                                                        # stations: every corner, and between them
            n0 = nr[k] if k == 0 and not loop else _turn(nr[k - 1], nr[k]); ma, mb = (math.tan(turn[k] / 2) * 30 if turn[k] > .12 else 0), (math.tan(turn[k + 1] / 2) * 30 if turn[k + 1] > .12 else 0); step = O['hard_step'] if hard and _flat(A[own[k]].right) else O['step']; lo, hi = (ma, l[k] - mb); g = [0.0]
            if hi - lo > step * .6: c = max(1, math.ceil((hi - lo) / step)); g += [lo + (hi - lo) * i / c for i in range(0 if ma > 4 else 1, c + (1 if mb > 4 else 0))]
            if not hard or not _flat(A[own[k]].right):                            # closer together where a strip runs out
                if k == 0 and not loop: g += [q for q in (7.0, 16.0, 30.0) if q < l[k] - 8]
                if k == m - 1 and not loop: g += [l[k] - q for q in (7.0, 16.0, 30.0) if q < l[k] - 8]
            if tr == 'kerb' and keepers:                                          # a stone begins where the kerb starts to drop
                z = np.arange(0, l[k], 5.0); f_ = np.min([shapely.distance(shapely.points(V[k] + d[k] * z[:, None]), q) - r for q, r in keepers], axis=0) < 0; w_ = np.nonzero(np.diff(f_.astype(int)))[0]; w_ = [float(z[q] if f_[q + 1] else z[q + 1]) for q in w_]; g = [q for q in g if q == 0 or all(abs(q - v) > 12 for v in w_)] + [v for v in w_ if 3.5 < v < l[k] - 3.5]
            g = sorted(g); g = [q for i, q in enumerate(g) if i == 0 or (q - g[i - 1] > 3.5 and q < l[k] - 3.5)]
            for q in g: p.append(V[k] + d[k] * q); n.append(n0 if q == 0 else nr[k]); at.append(s0 + q); arc.append(own[k]); seg.append(k)
            s0 += l[k]
        p.append(V[0] if loop else V[-1]); n.append(_turn(nr[-1], nr[0]) if loop else nr[-1]); at.append(s0); p, n, at = map(np.array, (p, n, at)); arc = np.array(arc); seg = np.array(seg); N = len(p)
        H = np.zeros(N)
        if tr == 'kerb':
            far = np.full(N, 1e3)
            for g, r in keepers: far = np.minimum(far, shapely.distance(shapely.points(p), g) - r)
            H = KERB_LOW + (KERB_H - KERB_LOW) * np.clip(far / 74, 0, 1)
            for e, sgn in ((0, at), (1, s0 - at)):
                if free[e] and not P.walled(chain[0 if e == 0 else -1], e): H = np.minimum(H, KERB_H * np.clip(sgn / 44, 0, 1))
            H = np.where(H > 2, H + .28 * noise(at / 9.7, 0 * at, 4.0, ci), H)
        ext = [0.0, 0.0]
        for e in (0, 1):
            if free[e]: w = P.walled(chain[0 if e == 0 else -1], e); ag = P.against(chain[0 if e == 0 else -1], e); ext[e] = 64.0 if w else ag and max(44.0, .9 * max(_reach(A[chain[0 if e == 0 else -1]].left), _reach(A[chain[0 if e == 0 else -1]].right)))
        go = [-d[0], d[-1]]
        for e in (0, 1):                                                          # a line that a house corner interrupts for a few units goes on behind it in the same line
            i = chain[0 if e == 0 else -1]
            if ext[e] == 64.0 and hard:
                o = p[0 if e == 0 else -1]; c = [A[j].p[-f] - o for j in tree.query(Point(o).buffer(48)) if j not in chain and A[j].tr == tr and A[j].a == A[i].a for f in (1 - e,) if P.walled(j, f)]; c = [q for q in c if 4 < np.hypot(*q) < 48 and q @ go[e] > .9 * np.hypot(*q)]
                if c: go[e] = _unit(min(c, key=lambda q: np.hypot(*q)))
        if ext[0]: p = np.vstack([p[0] + go[0] * ext[0], p]); n = np.vstack([n[0], n]); at = np.r_[at[0] - ext[0], at]; H = np.r_[H[0], H]; arc = np.r_[arc[0], arc]; seg = np.r_[seg[0], seg]
        if ext[1]: p = np.vstack([p, p[-1] + go[1] * ext[1]]); n = np.vstack([n, n[-1]]); at = np.r_[at, at[-1] + ext[1]]; H = np.r_[H, H[-1]]; arc = np.r_[arc, arc[-1]]; seg = np.r_[seg, seg[-1]]
        N = len(p); late = np.zeros(N - 1); late[0] += bool(ext[0]); late[-1] += bool(ext[1]); W = {}
        for i in chain:                                                           # room for the soft lanes of each side: never nearer to another border than to its own
            on = np.nonzero(arc == i)[0]; on = np.r_[on, on[-1] + 1]; a = A[i]
            for sd, ls in ((1, a.left), (-1, a.right)):
                R = _reach(ls)
                if not ls: continue
                c = abs(ls[0].cols[0][0]) if hard else 0.0
                if ls[0].kind == 'tar': W[i, sd] = (c, R, np.full(len(on), R), on); continue
                near = [j for j in tree.query(segs[i].buffer(R * 2 + 30)) if j not in chain]; f = a.b if sd < 0 else a.a; kerbed = tr == 'kerb'; w = np.full(len(on), R); drop = set()
                if kerbed:                                                        # the run-out behind a kerb lies over its neighbours' run-outs, the higher counts; only a bend limits it
                    for k, o in enumerate(on):
                        for z in (o - 1, o):
                            if 0 <= z < N - 1 and rad[seg[z]] < 1e4 and bow[seg[z]] == sd: w[k] = min(w[k], max(c + 4, .9 * rad[seg[z]]))
                    W[i, sd] = (c, R, w, on); continue
                for j in near:
                    b = A[j]
                    if b.core and P.meet(i, j) and _flat(b.left if b.a == f else b.right): drop.add(j)
                other = [segs[j] for j in near if j not in drop] + [segs[j] for j in chain]; geo = shapely.union_all(other); shapely.prepare(geo); ok = np.ones(len(on), bool); w[:] = c
                for k in np.linspace(.08, 1, 13): r = c + (R - c) * k; ok &= shapely.distance(shapely.points(p[on] + n[on] * sd * r), geo) >= r * .965 - .8; w = np.where(ok, r, w)
                sa = at[on]; cap = np.full(len(on), R + 1e3)
                for e, k0 in ((0, at[0] + (ext[0] or 0)), (1, at[-1] - (ext[1] or 0))):
                    if P.runs_out(i, e, sd): v0 = A[i].s0 if e == 0 else A[i].s1; cap = np.minimum(cap, c + np.maximum(0, (sa - v0) if e == 0 else (v0 - sa)) * 1.0)
                w = np.minimum(w, cap)
                for k in range(1, len(w)): w[k] = min(w[k], w[k - 1] + 1.1 * (sa[k] - sa[k - 1]))
                for k in range(len(w) - 2, -1, -1): w[k] = min(w[k], w[k + 1] + 1.1 * (sa[k + 1] - sa[k]))
                W[i, sd] = (c, R, np.maximum(w, c if hard else 7.0), on)
        runs = []; k = 0                                                          # runs of stones: from sharp corner to sharp corner, arc by arc, at most 1,500 u
        if hard:
            sharp = [False] + [turn[j] > .5 for j in range(1, m)]; bend = rad < 190
            while k < N - 1:
                a = k; r0 = bend[seg[k]]
                while k + 1 < N - 1 and not (seg[k + 1] != seg[k] and sharp[seg[k + 1]]) and bend[seg[k + 1]] == r0 and at[k + 1] - at[a] < 1500: k += 1
                k += 1; runs.append((a, k, r0))
        for ls, sd in [(A[chain[0]].core, 0)] + [(q, sd) for i in chain for q, sd in ((A[i].left, 1), (A[i].right, -1))] if hard else [(q, sd) for i in chain for q, sd in ((A[i].left, 1), (A[i].right, -1))]:
            if not ls: continue
            if sd == 0: on = np.arange(N); D = lambda c: np.full(N, c[0])
            else:
                i = next(i for i in chain if (A[i].left if sd > 0 else A[i].right) is ls); c0, R, w, on = W[i, sd]
                def D(c, c0=c0, R=R, w=w, sd=sd): return sd * (c0 + (np.minimum(abs(c[0]), R) - c0) * (w - c0) / max(R - c0, 1e-6)) if c[0] * sd >= -1e-6 else np.full(len(w), c[0]) * np.minimum(1, (w - c0) / max(R - c0, 1e-6) * 2)
            o_ = [segs[j] for j in tree.query(shapely.multipoints(p[on]).envelope.buffer(190)) if A[j].core and j not in chain] if sd else []; others = shapely.union_all(o_) if o_ else None
            for li, L in enumerate(ls):
                rank = RANK['tar'] if L.kind == 'tar' else RANK[tr] if sd == 0 else RANK['apron'] if L.kind == 'own' else RANK['pair']; cols = L.cols; X, Z, EE, XX = [], [], [], []
                for j, c in enumerate(cols):
                    q = p[on] + n[on] * D(c)[:, None]; h = H[on]; X.append(q); calm = ss(20, 54, shapely.distance(shapely.points(q), others)) if others is not None and c[3] else 1.0; wid = (W[i, sd][2] - W[i, sd][0]) / max(W[i, sd][1] - W[i, sd][0], 1) if sd else 1.0; st = ss(-.05, .45, noise(q[:, 0], q[:, 1], 170, 5)) * np.minimum(1, wid * 1.5) * c[3] * calm * (np.clip(.75 + 1.5 * noise(q[:, 0], q[:, 1], 52, 9), 0, 1.3) if L.key == 's_asphalt_gravel' and 0 < j < len(cols) - 1 else 1)          # the foot of the ridge wanders on the asphalt
                    EE.append(st); z = (c[1] * np.minimum(1, h) if tr == 'kerb' else c[1]) + c[2] * h + 3.6 * st * (.75 + .25 * noise(q[:, 0], q[:, 1], 46, 8)); Z.append(z)
                    x = np.full(len(on), float(c[4]))
                    if L.kind == 'pair' and 0 < j < len(cols) - 1: x = np.clip(x + .34 * noise(q[:, 0], q[:, 1], 74, 11) + .16 * noise(q[:, 0], q[:, 1], 33, 12), .05, .95)
                    elif L.kind == 'own' and j < len(cols) - 1: x = np.clip(x * (1 + .6 * noise(q[:, 0], q[:, 1], 60, 13)), 0, 1)
                    XX.append(x)
                M = len(on) - 1; U = np.zeros((M, 2)); rows = [None] * M
                if L.row:
                    for ri, (a, b, r0) in enumerate(runs if sd == 0 else [(max(a, on[0]), min(b, on[-1]), r0) for a, b, r0 in runs if a < on[-1] and b > on[0]]):
                        row = _rows(L.row, 0, 100 if r0 else 1e4, ci * 7 + ri * 3 + a); J = np.array(JOINTS[row]); mid = (cols[0][0] + cols[-1][0]) / 2; q = p[a:b + 1] + n[a:b + 1] * mid; full = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; T = full[-1]; k_ = 1.0
                        if L.row not in ('tar', 'slabedge') and T > 20: J_ = np.concatenate([J + 512 * z for z in range(int(T // 512) + 2)]); g = J_[np.abs(J_ - T).argmin()]; k_ = g / T if abs(g / T - 1) < .06 else 1.0
                        u0 = 512 * 7 + (float(J[(ri * 5 + ci) % len(J)]) if L.row not in ('tar', 'slabedge') and k_ == 1.0 else 0)
                        for k in range(a, b):
                            if on[0] <= k < on[-1] + (sd == 0): U[k - on[0]] = (u0 + full[k - a] * k_, u0 + full[k - a + 1] * k_); rows[k - on[0]] = row
                for j in range(len(cols) - 1):
                    if L.v: q0, q1 = [L.v[0] + (L.v[1] - L.v[0]) * abs(cols[z][0] - cols[0][0]) / abs(cols[-1][0] - cols[0][0]) for z in (j, j + 1)] if L.v != (0, 8) else L.v; vv = np.array([[ROWS[r][0] * 512 + q0, ROWS[r][0] * 512 + q0, ROWS[r][0] * 512 + q1, ROWS[r][0] * 512 + q1] for r in rows]) / 512
                    else: vv = np.zeros((M, 4))
                    f = lambda c: np.stack([c[j][:-1], c[j][1:], c[j + 1][1:], c[j + 1][:-1]], 1); uu = np.stack([U[:, 0], U[:, 1], U[:, 1], U[:, 0]], 1) / 512; tt = np.broadcast_to(np.array([L.t[j], L.t[j], L.t[j + 1], L.t[j + 1]] if L.t else [0] * 4, float), (M, 4))
                    if L.row:                                                     # at a sharp corner the stones are cut along the mitre, not stretched
                        cut = np.array([max(turn[seg[k]], turn[seg[k] + 1]) > .2 or rad[seg[k]] < 125 or 7 * (turn[seg[k]] + turn[seg[k] + 1]) > .08 * (at[k + 1] - at[k]) for k in range(on[0], on[0] + M)]); q = f(X); o0, o1 = p[on[:-1]] + n[on[:-1]] * (cols[0][0] + cols[-1][0]) / 2, p[on[1:]] + n[on[1:]] * (cols[0][0] + cols[-1][0]) / 2; dr = _unit(o1 - o0); uu = uu + np.stack([((q[:, z] - o) * dr).sum(1) for z, o in enumerate((o0, o1, o1, o0))], 1) * cut[:, None] / 512
                    S.cut += cut.tolist() if L.row else [False] * M; S.put(f(X), f(Z), f(XX), f(EE), uu, vv, tt, [Bag(rank=rank, chain=ci, arc=int(arc[min(k, N - 2)]), dir=d[seg[k]], key=L.key, kind=L.kind, sg=L.sg, lane=(ci, sd, li), late=int(late[k]), seg=(ci, int(seg[k])), sharp=bool(hard and (turn[seg[k]] > .5 or turn[seg[k] + 1] > .5)), tr=tr, v=L.v, row=rows[k - on[0]], yaw=0) for k in range(on[0], on[0] + M)])
    for k in ('xy', 'dz', 'x', 'e', 'u', 'v', 't'): setattr(S, k, np.concatenate(getattr(S, k)) if getattr(S, k) else np.zeros((0, 4)))
    return S


# ---------------------------------------------------------------- one mesh of all lanes
def _weave(Q, prio, cell_of, faces):
    """quads cut by their own two surfaces and by those of higher rank, noded, triangulated -> (corners, triangles, owner of each: quad number, or -1 - k for surface k)"""
    P = shapely.polygons(snap(Q)); ok = shapely.is_valid(P) & (shapely.area(P) > .02); ids = np.nonzero(ok)[0]; P = P[ids]; pr = prio[ids]; co = cell_of[ids]
    for c in np.unique(co):                                                       # not past the two surfaces it joins
        m = np.nonzero(co == c)[0]; F = faces[c]; shapely.prepare(F); out = m[~shapely.covers(F, P[m])]
        if len(out): P[out] = flat(shapely.intersection(P[out], F, grid_size=G))
    clip0 = P.copy(); t = STRtree(P); i, j = t.query(P, predicate='intersects'); k = pr[j] < pr[i]; i, j = i[k], j[k]; a = shapely.area(shapely.intersection(P[i], P[j])) > .004; i, j = i[a], j[a]; o = np.argsort(i, kind='stable'); i, j = i[o], j[o]
    for s, e in zip(np.r_[0, np.nonzero(np.diff(i))[0] + 1], np.r_[np.nonzero(np.diff(i))[0] + 1, len(i)]) if len(i) else ():
        P[i[s]] = shapely.difference(clip0[i[s]], shapely.union_all(clip0[j[s:e]], grid_size=G), grid_size=G)
    flat(P); parts, own = [], []
    for q, k in zip(P, ids):
        if q.geom_type == 'Polygon' and not q.is_empty: parts.append(q); own.append(k)
        elif q.geom_type != 'Polygon':
            for g in polys(q, .01): parts.append(g); own.append(k)
    return ids, clip0, np.array(parts, object), np.array(own, int)


def _mesh(parts, own, surf):
    """parts (shapely, without overlap) and surfaces {k: polygon} -> corners V, triangles T, owner O"""
    allp = list(parts); who = list(own)
    U = shapely.union_all(parts, grid_size=G) if len(parts) else Polygon()
    for k, f in surf.items():
        for q in polys(minus(f, U), .004): allp.append(q); who.append(-2 - k)
    who = np.array(who); net = shapely.union_all(shapely.boundary(np.array(allp, object)), grid_size=G); cells = shapely.get_parts(shapely.polygonize([net])); cells = cells[shapely.area(cells) > 0]; rp = shapely.point_on_surface(cells); t = STRtree(allp); i, j = t.query(rp, predicate='intersects'); o = np.full(len(cells), -1)
    rank = np.where(who[j] >= 0, 1, 0); s = np.lexsort((rank, i)); o[i[s]] = j[s]; z = np.nonzero(o < 0)[0]; z = z[shapely.area(cells[z]) < 3]                                             # threads the grid left between two parts
    if len(z): nr = t.nearest(rp[z]); k = shapely.distance(rp[z], np.array(allp, object)[nr]) < .04; o[z[k]] = nr[k]
    keep = o >= 0; cells, o = cells[keep], o[keep]; tri = shapely.constrained_delaunay_triangles(cells); g, k = shapely.get_parts(tri, return_index=True); c = shapely.get_coordinates(g).reshape(-1, 4, 2)[:, :3]; key = np.round(c * 64).astype(np.int64).reshape(-1, 2)
    u, inv = np.unique(key, axis=0, return_inverse=True); T = inv.reshape(-1, 3); O = who[o[k]]; V = u / 64.0; a = (V[T[:, 1]] - V[T[:, 0]]); b = (V[T[:, 2]] - V[T[:, 0]]); z = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]; T[z < 0] = T[z < 0][:, ::-1]; ok = (T != np.roll(T, 1, 1)).all(1); return V, T[ok], O[ok]


def _tidy(V, T, O, thin=.34, short=.7, face=None):
    """short edges closed, needles given to the neighbour across their long side or closed. Corners stay shared by all. face[quad] = belongs to a kerb, whose lanes are 1 u wide"""
    T = [tuple(t) for t in T]; O = list(O); V = V.copy(); at = {}; gone = n = 0
    def area(t): (ax, ay), (bx, by), (cx, cy) = V[t[0]], V[t[1]], V[t[2]]; return ((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) / 2
    def alt(t): a, b, c = V[list(t)]; l = [math.dist(c, b), math.dist(a, c), math.dist(b, a)]; i = l.index(max(l)); return 2 * area(t) / l[i], i
    for k, t in enumerate(T):
        for v in t: at.setdefault(v, set()).add(k)
    def drop(k):
        for v in T[k]: at[v].discard(k)
        T[k] = None
    def add(t, o): T.append(t); O.append(o); [at.setdefault(v, set()).add(len(T) - 1) for v in t]; return len(T) - 1
    A = np.array(T); u_, c_ = np.unique(np.sort(np.concatenate([A[:, [0, 1]], A[:, [1, 2]], A[:, [2, 0]]]), 1), axis=0, return_counts=True); hem = {}
    for a, b in u_[c_ == 1].tolist(): hem.setdefault(a, set()).add(b); hem.setdefault(b, set()).add(a)
    def unhem(q, p, r): hem[p].discard(q); hem[r].discard(q); hem[p].add(r); hem[r].add(p); del hem[q]
    def close(p, q, need):
        """corner q goes to corner p, when no triangle turns over or gets thinner than need"""
        nonlocal gone
        ks = [k for k in at[q] if p not in T[k]]; both_ = [k for k in at[q] if p in T[k]]; r = None
        if q in hem:                                                              # on a wall only what lies in its line
            r = [w for w in hem[q] if w != p]
            if p not in hem[q] or len(both_) != 1 or len(r) != 1 or r[0] in hem[p]: return None
            r = r[0]; u = V[r] - V[p]; w = V[q] - V[p]
            if abs(u[0] * w[1] - u[1] * w[0]) > .06 * math.hypot(*u): return None
        elif len(both_) != 2: return None
        new = [(tuple(p if v == q else v for v in T[k]), O[k], alt(T[k])[0]) for k in ks]
        for t, _, old in new:
            if area(t) <= 1e-4 or alt(t)[0] < min(need, .5 * old): return None
        for k in ks + both_: drop(k)
        ks = [add(t, o) for t, o, _ in new]; gone += 1
        if r is not None: unhem(q, p, r)
        return ks
    def shorts():
        for _ in range(4):
            A = np.array([t for t in T if t]); u = np.unique(np.sort(np.concatenate([A[:, [0, 1]], A[:, [1, 2]], A[:, [2, 0]]]), 1), axis=0); l = np.linalg.norm(V[u[:, 0]] - V[u[:, 1]], axis=1); was = gone
            for i in np.argsort(l, kind='stable')[:int((l < short).sum())]:
                a, b = map(int, u[i]); need = .9 * thin if l[i] > .1 else 0
                if at.get(a) and at.get(b) and close(a, b, need) is None: close(b, a, need)
            if gone == was: break
    for turn in range(3):
        was = gone + n; shorts()
        todo = [k for k in range(len(T)) if T[k]]; P = V[np.array([T[k] for k in todo])]; l = np.linalg.norm(np.roll(P, -1, 1) - P, axis=2).max(1); z = np.abs((P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (P[:, 2, 0] - P[:, 0, 0])); todo = [k for k, h in zip(todo, z / l) if h < thin]
        for rnd in range(12):
            nxt = []
            for k in todo:
                if T[k] is None: continue
                h, i = alt(T[k])
                if h >= (thin if O[k] >= 0 else .06): continue                       # of the surfaces only what would leave a T
                v, a, b = T[k][i], T[k][(i + 1) % 3], T[k][(i + 2) % 3]; nb = [m for m in at[a] & at[b] if m != k]
                if nb:                                                                # the other diagonal
                    m = nb[0]; w = next(q for q in T[m] if q not in (a, b)); t1, t2 = (v, a, w), (v, w, b)
                    if min(area(t1), area(t2)) > 1e-3 and min(alt(t1)[0], alt(t2)[0]) > min(h, alt(T[m])[0]) * 1.02: o = O[m]; drop(k); drop(m); nxt += [add(t1, o), add(t2, o)]; n += 1; continue
                done = None                                                           # its short side closed
                for p in sorted((a, b), key=lambda q: math.dist(V[q], V[v])):
                    s_ = math.dist(V[p], V[v]); lim = .7 if face is not None and any(O[j] >= 0 and face[O[j]] for j in at[v] | at[p]) else 30.0
                    if s_ < lim: done = close(p, v, h * 1.05); done = close(v, p, h * 1.05) if done is None else done
                    if done is not None: break
                if done is not None: nxt += done; continue
                if nb or T[k] is None: continue
                if v in hem:                                                          # a splinter with two sides on the wall goes
                    c = [(q, r) for q, r in ((a, b), (b, a)) if v in hem[q] and len(hem[q]) == 2 and len(at[q]) == 1]
                    if c and h < .1: q, r = c[0]; drop(k); unhem(q, v, r); n += 1
                    elif h < .05: drop(k); hem[a].discard(b); hem[b].discard(a); [(hem[v].add(q), hem[q].add(v)) for q in (a, b)]; n += 1
                    continue
                old = V[v].copy(); d = V[b] - V[a]; V[v] = snap(V[a] + d * ((old - V[a]) @ d / (d @ d)))                                                     # along a wall: the corner goes on to the wall's line
                if any(area(T[j]) <= .01 for j in at[v] if j != k):
                    V[v] = old
                    if h > .05: continue                                              # else it is thinner than the wall that covers it
                drop(k); hem[a].discard(b); hem[b].discard(a); hem[a].add(v); hem[b].add(v); hem[v] = {a, b}; n += 1
            todo = nxt
            if not todo: break
        if turn and gone + n == was: break
    k = [i for i in range(len(T)) if T[i] and area(T[i]) > 0]; return V, np.array([T[i] for i in k]), np.array([O[i] for i in k]), (gone, n)


def _outline(V, T):
    """outline of a set of triangles, corner for corner"""
    return only(shapely.coverage_union_all(shapely.polygons(V[T]))) if len(T) else Polygon()


# ---------------------------------------------------------------- the plan
def _call(f, x, y):
    """a given function for arrays, whether or not it takes them"""
    x, y = np.asarray(x, float), np.asarray(y, float)
    try:
        r = f(x, y)
        if isinstance(r, dict): return {k: np.broadcast_to(np.asarray(v, float), x.shape + np.shape(v)[x.ndim if np.shape(v)[:x.ndim] == x.shape else 0:]) for k, v in r.items()}
        if np.shape(r) in ((), x.shape): return np.broadcast_to(np.asarray(r), x.shape)
    except (TypeError, ValueError): pass
    r = [f(float(a), float(b)) for a, b in zip(x.ravel(), y.ravel())]
    return {k: np.array([q[k] for q in r], float) for k in r[0]} if r and isinstance(r[0], dict) else np.array(r).reshape(x.shape)


def _keep(keep, r0=56.0):
    """places where a kerb is dropped: (x, y[, r]), a line, or dict(at / line / poly, r)"""
    out = []
    for k in keep or ():
        if isinstance(k, dict): g = Point(k['at'][:2]) if 'at' in k else LineString([p[:2] for p in k['line']]) if 'line' in k else Polygon(k['poly']); out.append((g, float(k.get('r', r0 if 'at' in k else 50 if 'line' in k else 0))))
        elif np.isscalar(k[0]): out.append((Point(k[0], k[1]), float(k[2]) if len(k) > 2 else r0))
        else: out.append((LineString([p[:2] for p in k]), 50.0))
    return out


class Plan:
    def __init__(s, regions, base='grass', height=None, look=None, near=None, obstacles=(), keep=None, opts=None):
        O = s.opts = {**OPTS, **(opts or {})}; R = s.regions = _order(_regions(regions)); s.base, s.height = base, height; s.near = near; obst = plus([shapely.make_valid(Polygon(q['poly'] if isinstance(q, dict) else q)) for q in obstacles]); s.obst = obst; s.keep_ = _keep(keep)
        for r in R:                                                              # a road that ends in a yard drives on into it
            for a, b in ((r.line[0], r.line[1]), (r.line[-1], r.line[-2])) if r.line and r.street and not r.loop else ():
                t = _unit(np.subtract(a, b)); far = Point(np.add(a, t * 60)); own = [q for q in R if q.n != r.n and q.poly.contains(far)]
                if own and not any(q.street for q in own): s.keep_.append((LineString([np.add(a, -t * 40), np.add(a, t * 60)]), min(r.half * .8, 100.0)))
        b = plus([r.poly for r in R]).bounds if R else (0, 0, 1, 1); s.dom = shapely.set_precision(Polygon(O['domain']) if O['domain'] else Box(b[0] - 320, b[1] - 320, b[2] + 320, b[3] + 320), G); free = Bag(id='ground', mat=base, line=None, half=0, loop=False, n=-1, yaw=0, street=False, frame=('world', 0), line_=None)
        s.by = {r.n: r for r in R}; s.by[-1] = free; O.get('begin') and O['begin'](s); naive = _paint(R, s.dom, obst); s.hubs = _hubs(R); s.mouths = _mouths(R, obst, O); F = _paint(R, s.dom, obst); s.same = {}                       # ---- planning
        for r in R + [free]:                                                     # one surface where nothing of a frame differs
            m = next((q.n for q in [free] + R if q.n != r.n and q.n in s.same and q.mat == r.mat and q.frame == r.frame and q.street == r.street and s.same[q.n] == q.n), None); s.same[r.n] = r.n if m is None else m
        for k, m in s.same.items():
            if k != m: F[m] = plus([F[m], F[k]]); naive[m] = plus([naive[m], naive[k]]); F[k] = Polygon(); naive[k] = Polygon()
        s.moved = _scraps(F, s.by) + _slivers(F, O['sliver']) + _verges(F, s.by, O['verge']) + _slivers(F, O['sliver']); s._borders(F); s._strips(O); s._attributes(look); s._finish(naive)

    # ---------------- arcs, nodes, chains
    def _borders(s, F):
        (raw, hem) = _arcs(F, s.dom, s.obst); A, near = [], s.near
        nr = (lambda x, y: np.asarray(_call(near, x, y), bool)) if near else (lambda x, y: np.zeros(np.shape(x), bool))
        wall = None if s.obst.is_empty else s.obst.buffer(1)
        for kl, kr, p in raw:
            a, b = s.by[kl], s.by[kr]; closed = np.allclose(p[0], p[-1]); tr, lf = treatment(a, b, False); ke, kf = treatment(a, b, True); r = 56.0 if tr in ('shoulder', 'blend') else 0 if tr == 'slab' and ke != 'kerb' else 72.0 if ke == 'kerb' else 44.0; p = _clean(p, closed=closed, wall=wall); q = snap(_round(p, r, closed, 40.0 if ke == 'kerb' else 24.0)) if len(p) > 2 or closed else snap(p)
            q = snap(_blunt(q, closed)) if len(q) > 2 else q
            q = q[np.r_[True, np.linalg.norm(np.diff(q, axis=0), axis=1) > .5]] if len(q) > 2 else q
            if len(q) < 2 or LineString(q).length < 1: continue
            if not np.allclose(q[-1], p[-1]): q[-1] = p[-1]
            for z, f in (_split(q, nr, s.opts['min_run']) if ke != tr and near else [(q, False)]):
                t, left = treatment(a, b, f); z = z if left else z[::-1]; A.append(Bag(p=z, a=kl if left else kr, b=kr if left else kl, tr=t, near=f))
        faces = shapely.get_parts(shapely.polygonize([shapely.union_all([LineString(a.p) for a in A] + [hem], grid_size=G)])); old = [(k, q) for k in F for q in polys(F[k])]; t = STRtree([q for _, q in old]); N = {k: [] for k in F}
        for c in faces:
            if not s.obst.is_empty and s.obst.contains(c.representative_point()): continue
            w = {}
            for i in t.query(c, 'intersects'): w[old[i][0]] = w.get(old[i][0], 0) + old[i][1].intersection(c).area
            if w: N[max(w, key=w.get)].append(c)
        s.F = {k: shapely.set_precision(shapely.union_all(v), G) if v else Polygon() for k, v in N.items()}; open_ = lambda a: not a.near
        for a in A: a.core, a.left, a.right = lanes(a.tr, s.by[a.a], s.by[a.b], open_(a)); a.len = LineString(a.p).length
        s.arcs = A; s.at = {}; key = lambda q: (round(q[0] * 64), round(q[1] * 64))
        for i, a in enumerate(A):
            for e in (0, 1): s.at.setdefault(key(a.p[-e]), []).append((i, e))
        s.key = key; s.chains = _chain(A, s.at); s.nx, s.pv, s.link = {}, {}, {}
        for ci, (c, loop) in enumerate(s.chains):
            at = 0.0
            for i, j in zip(c, c[1:] + (c[:1] if loop else [])): s.nx[i] = j; s.pv[j] = i
            for i in c: s.link[i] = ci; A[i].s0 = at; at += A[i].len; A[i].s1 = at
        s.edge_ = hem; shapely.prepare(s.edge_)

    def ends(s, i, e): return s.at[s.key(s.arcs[i].p[-e])]
    def passes(s, i, e): return i in (s.nx if e else s.pv)
    def walled(s, i, e): return bool(s.edge_.distance(Point(s.arcs[i].p[-e])) < .6)
    def meet(s, i, j): return any((j, f) in s.ends(i, e) for e in (0, 1) for f in (0, 1))
    def against(s, i, e):
        """ends at a hard line that runs through, or that has the higher rank"""
        r = RANK.get(s.arcs[i].tr, 0); return any(j != i and s.arcs[j].core and (s.passes(j, f) or RANK[s.arcs[j].tr] > r) for j, f in s.ends(i, e))

    def _next(s, i, e, sd):
        """the arc that bounds the same surface at this end on this side: (arc, end, its side, angle between them inside the surface)"""
        a = s.arcs[i]; f = a.a if sd > 0 else a.b; v = s.ends(i, e)
        def way(j, g): p = s.arcs[j].p if g == 0 else s.arcs[j].p[::-1]; q = np.asarray(LineString(p).interpolate(min(18, s.arcs[j].len * .5)).coords[0]); return math.degrees(math.atan2(*(q - p[0])[::-1]))
        w0 = way(i, e); turnl = (sd > 0) == (e == 0); best = None
        for j, g in v:
            if (j, g) == (i, e): continue
            for z, k in ((1, s.arcs[j].a), (-1, s.arcs[j].b)):
                if k != f: continue
                th = (way(j, g) - w0) % 360 if turnl else (w0 - way(j, g)) % 360
                if ((z > 0) == (g == 0)) != turnl and (best is None or th < best[3]): best = (j, g, z, th)
        return best

    def runs_out(s, i, e, sd):
        """a lane must come to nothing at this end: its neighbour there has other lanes and no corner keeps them apart"""
        a = s.arcs[i]; me = a.left if sd > 0 else a.right
        if s.walled(i, e): return False
        q = s._next(i, e, sd)
        if q is None: return len(s.ends(i, e)) < 2
        b = s.arcs[q[0]]; you = b.left if q[2] > 0 else b.right
        if a.tr == 'kerb' and _flat(me): return False
        if _sig(me) == _sig(you) or b.core and _flat(you) and not _flat(me) and b.tr != 'x' and s.against(i, e): return False
        return not (q[3] < 165 and not _flat(me) and not _flat(you))

    # ---------------- strips
    def _strips(s, O):
        S = s.Q = _lay(s, s.chains, O); n = len(S.info)
        if n:                                                                     # inside a tight bend lanes turn over: closed to a wedge, or left out
            w = (S.xy[:, 1] + S.xy[:, 2] - S.xy[:, 0] - S.xy[:, 3]) / 2; l = np.maximum((w * w).sum(1, keepdims=True), 1e-6); S.mid, S.along = S.xy.mean(1), w / l * (S.u[:, 1] + S.u[:, 2] - S.u[:, 0] - S.u[:, 3])[:, None] / 2; dr = np.array([q.dir for q in S.info]); a, b = (((S.xy[:, i] - S.xy[:, j]) * dr).sum(1) for i, j in ((1, 0), (2, 3))); k = (a < 0) & (b > 0); S.xy[k, :2] = S.xy[k, :2].mean(1, keepdims=True); k = (b < 0) & (a > 0); S.xy[k, 2:] = S.xy[k, 2:].mean(1, keepdims=True); k = (a < 0) | (b < 0) | ((S.along * dr).sum(1) < 0); S.along[k] = dr[k] / UNIT; S.cut = np.array(S.cut) | k & np.array([q.row is not None for q in S.info]) | np.array([q.row is not None for q in S.info]) & (np.abs(a - b) > .10 * np.abs(a + b)); s.void = (a <= 0) & (b <= 0); S.xy[s.void] = S.xy[s.void].mean(1, keepdims=True)
        R = np.array([q.rank for q in S.info]) if n else np.zeros(0); late = np.array([q.late for q in S.info]) if n else R; s.cells = {}; cell = np.zeros(n, int)
        for k, q in enumerate(S.info): a = s.arcs[q.arc]; cell[k] = s.cells.setdefault(tuple(sorted((a.a, a.b))), len(s.cells))
        faces = {v: plus([s.F[k] for k in ks]) for ks, v in s.cells.items()}; prio = np.zeros(n); prio[np.lexsort((np.arange(n), late, -R))] = np.arange(n)
        ids, hidden, parts, own = _weave(S.xy, prio, cell, faces) if n else (np.zeros(0, int), np.zeros(0, object), np.zeros(0, object), np.zeros(0, int)); s.prio = prio; s.plain = {}; s.hidden = (ids, hidden); parts, own = s._rests(parts, own); V, T, W = _mesh(parts, own, {k + 1: f for k, f in s.F.items() if not f.is_empty}); s.V, s.T, s.W, s.tidied = _tidy(V, T, W, face=[q.tr == 'kerb' and q.sg in (2, 3) for q in S.info])
        if n: s._again(); s._foreign()

    def _foreign(s):
        """a soft lane that ran on beside a surface whose layer it does not have: near that surface it becomes that surface itself, so that the line between two pictures lies inside the strips, where snow can cover it"""
        M = _MAT(); S = s.Q; T, W = s.T, s.W; g = W < -1
        if not g.any(): return
        E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1); w = np.tile(np.arange(len(T)), 3); o = np.lexsort((E[:, 1], E[:, 0])); E, w = E[o], w[o]; k = np.nonzero((E[1:] == E[:-1]).all(1))[0]; i, j = np.r_[w[k], w[k + 1]], np.r_[w[k + 1], w[k]]; e = np.r_[E[k], E[k]]; m = (W[i] >= 0) & (W[j] < -1); i, j, e = i[m], j[m], e[m]; hit = {}
        for a, b, q in zip(W[i], -3 - W[j], e):
            r = S.info[a]
            if r.row is None and r.rank <= 2 and b in s.by and RIM[s.by[b].mat][1] not in M[r.key][:2] and not (s.by[b].mat == 'snow' and 'grass' in M[r.key]): hit.setdefault(b, []).append(q)
        soft = np.array([q.row is None and q.rank <= 2 for q in S.info]); n0 = len(soft); mid = shapely.points(s.V[T].mean(1))
        for b, q in hit.items():
            L = shapely.multilinestrings(shapely.linestrings(s.V[np.array(q)])); f = s.F[b].buffer(1); shapely.prepare(f)
            if L.length < 1: continue
            c = np.nonzero((W >= 0) & (W < n0))[0]; c = c[soft[W[c]]]; c = c[shapely.dwithin(mid[c], L, 26)]; t = np.zeros(len(T), bool); t[c] = shapely.covers(f, mid[c]); v = {tuple(z) for z in np.array(q).tolist()}; u = np.array([any(tuple(sorted(p)) in v for p in ((a, b_), (b_, c_), (c_, a))) for a, b_, c_ in T[c].tolist()], bool); t[c[u]] = True; W[t] = s._plain(b)

    def _again(s):
        """stones that came into another triangle while tidying are measured from the stone they lie in"""
        S = s.Q; W = s.W; st = np.array([q.row is not None for q in S.info]); m = np.nonzero((W >= 0) & st[np.maximum(W, 0)])[0]; c = s.V[s.T[m]].mean(1); f, g = _place(S.xy[W[m]][:, None], c[:, None]); far = (np.maximum(np.abs(f - .5), np.abs(g - .5))[:, 0] > .56); lane_ = {}; soft = np.array([q.rank <= 2 for q in S.info]) & ~s.void
        for i, q in enumerate(S.info):
            if st[i] and not s.void[i]: lane_.setdefault(q.lane, []).append(i)
        for k, p in zip(m[far], c[far]): 
            w = np.array(lane_[S.info[W[k]].lane]); d = shapely.distance(shapely.polygons(S.xy[w]), Point(p)); W[k] = w[d.argmin()]
            if d.min() > 1:                                                       # beside the stones: part of the soft lane there
                w = np.nonzero(soft)[0]; w = w[np.abs(S.mid[w] - p).max(1) < 90]; d = shapely.distance(shapely.polygons(S.xy[w]), Point(p)) if len(w) else [9]; W[k] = w[np.argmin(d)] if min(d) < 1 else W[k]

    def _plain(s, k):
        """number of the quad that stands for surface k as it lies, without blend: the floor of a heap, a scrap between strips"""
        S = s.Q; n = s.plain.get(k)
        if n is None:
            n = s.plain[k] = len(S.info); i = next((i for i, a in enumerate(s.arcs) if k in (a.a, a.b)), 0); sd = 1 if s.arcs[i].a == k else -1
            for c in ('dz', 'x', 'e', 'u', 'v', 't'): setattr(S, c, np.vstack([getattr(S, c), np.zeros((1, 4))]))
            S.xy = np.concatenate([S.xy, np.array([[(0, 0), (1, 0), (1, 1), (0, 1)]], float)]); S.mid = np.vstack([S.mid, (0, 0)]); S.along = np.vstack([S.along, (0, 0)]); S.cut = np.r_[S.cut, False]; s.void = np.r_[s.void, False]; s.prio = np.r_[s.prio, n]
            S.info.append(Bag(rank=1, chain=-1 - k, arc=i, dir=np.array((1.0, 0)), key=RIM[s.by[k].mat][0], kind='plain', sg=40, lane=(-1 - k, sd, 0), late=0, seg=(-1, 0), sharp=False, tr='plain', v=None, row=None, yaw=0))
        return n

    def _rests(s, parts, own):
        """where blends meet in a corner the ground round it belongs to the strips, so that none runs into a point; scraps of a surface between strips and walls, too small to lie flat beside a kerb, too"""
        S = s.Q
        if not len(parts): return parts, own
        U = shapely.union_all(parts, grid_size=G); run = np.array([q.kind == 'own' for q in S.info]) & ~s.void & (shapely.area(shapely.polygons(S.xy)) > 1); side = np.array([s.arcs[q.arc].a if q.lane[1] > 0 else s.arcs[q.arc].b for q in S.info]); mid = shapely.points(S.xy.mean(1)); new, who = [], []; todo = {}
        for k in s._nodes():
            if not k.heap and not (len(k.surfaces) > 2 and k.corner != 'wall'): continue
            R = max(.72 * k.r, 27.0); o = np.array(k.at); a = np.arange(10) * math.pi / 5; c, d = o + .5 * R * np.stack([np.cos(a), np.sin(a)], 1), o + R * np.stack([np.cos(a), np.sin(a)], 1); ks = {q for i, _ in k.ends if not (k.heap and s.arcs[i].core and len(k.surfaces) < 3) for q in (s.arcs[i].a, s.arcs[i].b)}
            for q in ks: todo.setdefault(q, []).append([Polygon(c)] + [Polygon([c[i], d[i], d[(i + 1) % 10], c[(i + 1) % 10]]) for i in range(10)])
        for k, f in s.F.items():
            rest = minus(f, U)
            for cells in todo.get(k, ()):
                if rest.is_empty or s.by[k].mat in STONE + RIGID: continue
                disc = shapely.union_all(cells, grid_size=G)
                if not rest.intersects(disc): continue
                for c in cells:
                    for q in polys(both(rest, c), .004): new.append(q); who.append(s._plain(k))
                rest = minus(rest, disc)
            for q in polys(rest, .004):
                if q.area > 2600 and not q.buffer(-7).is_empty: continue
                c = np.nonzero(run & (side == k))[0]
                if len(c):
                    c = c[np.argsort(shapely.distance(mid[c], q))[:24]]; d = shapely.distance(shapely.polygons(S.xy[c]), q)
                    if d.min() < 12: new.append(q); who.append(c[d.argmin()]); continue
                if s.by[k].mat not in STONE + RIGID and q.distance(U) < 1: new.append(q); who.append(s._plain(k))
        return (np.r_[parts, np.array(new, object)], np.r_[own, who].astype(int)) if new else (parts, own)

    def _attributes(s, look, rest=6, again=4):
        """height, paint and texture place of the corners of the strips"""
        S, V, T, W = s.Q, s.V, s.T, s.W; S.across = np.array([(ROWS[k.row][0] + k.v[0] / 512, ROWS[k.row][0] + k.v[1] / 512) if k.row is not None else (0, 1) for k in S.info], float).reshape(-1, 2); on = W >= 0; s.st = T[on]; s.so = W[on]; s.ground_T = T[~on]; s.ground_W = -2 - W[~on] - 1; s.look = look or Day(s); q, t = s.so, s.st
        if not len(t): s.dz = np.zeros(len(V)); s.cut = Polygon(); s.C = None; return
        P = V[t]; f, g = _place(S.xy[q][:, None].repeat(3, 1), P); mix = lambda a: (a[q][:, None, 0] * (1 - f) + a[q][:, None, 1] * f) * (1 - g) + (a[q][:, None, 3] * (1 - f) + a[q][:, None, 2] * f) * g
        u, v = mix(S.u), mix(S.v); f, g = f.clip(0, 1), g.clip(0, 1); dz, x, e, w = (mix(a) for a in (S.dz, S.x, S.e, S.t)); cu = np.nonzero(np.array(S.cut)[q])[0]
        if len(cu): k = q[cu]; u[cu] = S.u[k].mean(1)[:, None] + ((P[cu] - S.mid[k][:, None]) * S.along[k][:, None]).sum(-1)
        m = np.nonzero([k.row is not None for k in S.info])[0]
        if len(m): lo, hi = np.zeros(len(S.info)), np.zeros(len(S.info)); lo[m], hi[m] = np.array([ROWS[S.info[k].row][:2] for k in m]).T; v = np.where(np.isin(q, m)[:, None], v.clip(lo[q][:, None], hi[q][:, None]), v)                                  # never into the next row of the picture
        dz = np.where(np.array([k.tr == 'kerb' for k in S.info])[q][:, None] & (dz > 0), dz * s._let(P), dz)
        rank = np.array([k.rank for k in S.info])[q]; hard = rank >= 3; n = len(V); Z = np.zeros(n); best = np.full(n, 1e9); soft = np.full(n, -1e9); np.maximum.at(soft, t[~hard].ravel(), dz[~hard].ravel())
        ids, hid = s.hidden; kp = np.array([S.info[k].rank == 1 and S.info[k].tr == 'kerb' for k in ids]); sv = np.unique(t[rank < 6].ravel()); apr = np.zeros(n)                  # a blend that lies over the run-out of a kerb rises with it
        if kp.any() and len(sv):
            tr = STRtree(hid[kp]); i, j = tr.query(shapely.points(V[sv]), predicate='intersects')
            if len(i): k = ids[kp][j]; f_, g_ = _place(S.xy[k][:, None], V[sv[i]][:, None]); z_ = ((S.dz[k][:, None, 0] * (1 - f_) + S.dz[k][:, None, 1] * f_) * (1 - g_) + (S.dz[k][:, None, 3] * (1 - f_) + S.dz[k][:, None, 2] * f_) * g_)[:, 0] * s._let(V[sv[i]]); np.maximum.at(apr, sv[i], z_); np.maximum.at(soft, sv[i], z_)
        has = soft > -1e8; Z[has] = soft[has]; pr = s.prio[q]; c, p_, z_ = t[hard].ravel(), np.repeat(pr[hard], 3), (dz + np.where(rank < 6, 1, 0)[:, None] * apr[t])[hard].ravel(); o = np.argsort(-p_, kind='stable'); Z[c[o]] = z_[o]; gv = np.unique(s.ground_T); hv = np.zeros(n, bool); hv[c] = True
        s.nodes = s._nodes(); heap = np.zeros(n); ps = np.unique(t)
        for k in s.nodes:
            if k.heap: d = np.hypot(V[ps, 0] - k.at[0], V[ps, 1] - k.at[1]); heap[ps] = np.maximum(heap[ps], k.heap * (1 - ss(.35 * k.r, k.r, d)))
        Z += np.where(hv, 0, 3.2 * heap); Z = np.minimum(Z, KERB_H + .4); rim = np.zeros(n, bool); rim[gv] = True; Z[rim] = 0; s._calm(Z, hv, rim)
        if rest and s._lower(Z, np.array([k.sg for k in S.info])[q], hard): return s._attributes(look, rest - 1, again)
        s.dz = Z.round(3); s.rim = rim
        xy = P.reshape(-1, 2); L = _call(s.look, xy[:, 0], xy[:, 1]); share, wet = (np.asarray(L.get(k, d), float).reshape(-1, 3) * np.ones((len(t), 3)) for k, d in (('snow', 0.0), ('wet', .1))); tint = np.asarray(L.get('tint', GREY), float); tint = (np.broadcast_to(tint[..., None], (len(xy), 3)) if tint.ndim <= 1 else tint).reshape(-1, 3, 3).copy()
        spot = np.zeros(t.shape); M = _MAT(); own_ = np.full(n, -9); own_[s.ground_T] = s.ground_W[:, None]; kk = np.array([k.key for k in S.info])[q]
        for k in np.unique(kk):                                                   # at its outer side a strip shows the surface there; where it meets another strip both show what they have in common
            if k.endswith('_snow') or k == 'g_edge': continue
            m = np.nonzero(kk == k)[0]
            for z in (0, 1):
                a = [v for v in s.pull if v[0] == k and v[1] == z] if getattr(s, 'pull', None) else []
                if a: d = np.concatenate([v[2] for v in a]); x[m] += (z - x[m]) * (1 - ss(3, 30, np.hypot(*np.moveaxis(P[m] - d[_near(d, P[m])], -1, 0))))
            for j in np.unique(own_[t[m]]):
                l = RIM[s.by[j].mat][1] if j in s.by else None
                if l in M[k][:2]: x[m] = np.where(own_[t[m]] == j, M[k].index(l), x[m])
        if getattr(s, 'spots', None) is not None: spot = 1.02 * (1 - ss(8, 34, np.hypot(*np.moveaxis(P - s.spots[_near(s.spots, P)], -1, 0))))                      # where lanes still meet without a blend somebody has shovelled snow
        hp = np.maximum(heap[t], spot) * ~rim[t]; sp = getattr(s, 'rimspots', None); hp = np.maximum(hp, 1 - ss(3, 16, np.hypot(*np.moveaxis(P - sp[_near(sp, P)], -1, 0)))) if sp is not None else hp; e = np.maximum(e * ~rim[t], 0); kind = np.array([k.kind for k in S.info])[q]; sg = np.array([k.sg for k in S.info])[q]; key = np.array([k.key for k in S.info])[q]; is_ = lambda *k: np.isin(kind, k)[:, None]; X, Y = np.zeros_like(x), np.zeros_like(x); up = np.maximum(share, np.maximum(.97 * np.minimum(1, e * 1.3), hp * 1.02).clip(0, 1)); up = np.where(is_('bury') & ~rim[t], np.maximum(up, np.minimum(1, mix(S.e) * 1.2)), up)
        ns = noise(xy[:, 0], xy[:, 1], 120, 21).reshape(-1, 3); n2 = noise(xy[:, 0], xy[:, 1], 47, 22).reshape(-1, 3); g_ = sg[:, None]
        # the snow on a row of stones lies in the row's own frame: where it ran over the row's rim its picture would be cut on a ruled line. The rims are swept bare (they stand proud, wheels and boots pass), so that there the line is a row of stone edges
        lo, hi = S.across[:, 0], S.across[:, 1]; vs = ((v - lo[q][:, None]) / np.maximum(hi - lo, 1e-6)[q][:, None]).clip(0, 1); side = np.select([g_ == 1, g_ == 4, g_ == 6], [vs, 1 - vs, 0 * vs], 1 - np.abs(2 * vs - 1)); bare = np.where(hard[:, None], np.where(g_ == 1, .32, .44) + np.where(g_ == 1, .68 * ss(.45, 1, side), .56 * ss(0, .75, side)) + .12 * n2, 1).clip(0, 1)
        st = np.select([g_ == 1, g_ == 2, g_ == 3, g_ == 4, g_ == 5, g_ == 6, g_ == 7], [np.clip((share * .95 + .1 * ns) * bare, 0, .96), share * .10, share * .35, np.clip(share * (.72 + .3 * ns) * bare, 0, .92), np.clip(share * (.86 + .25 * ns) * bare, 0, .95), np.clip(share * (.74 + .36 * ns), 0, .9), np.clip(share * (.90 + .2 * ns) * bare, 0, .96)], up); st = np.maximum(st, np.where(g_ == 2, 0, .9 * hp * bare)); st[~hard] = s._same(t[~hard], st[~hard]); _, iv = np.unique(((sg * 1000 + np.array([S.info[k].chain for k in q]) % 997)[:, None] * (n + 1) + t)[hard].ravel(), return_inverse=True); st[hard] = (np.bincount(iv, st[hard].ravel()) / np.maximum(np.bincount(iv), 1))[iv].reshape(-1, 3) if hard.any() else st[hard]; xh = np.clip(.38 + .45 * ns + .2 * n2 + .25 * (g_ == 1), 0, 1)
        X = np.where(hard[:, None], xh, x); wet = np.where(g_ == 1, np.maximum(wet, .30 + .25 * ss(.1, .6, ns)), np.where(g_ == 2, np.maximum(wet, .3), wet)); wet = np.where(hard[:, None], wet, np.maximum(wet, .35 * ss(.2, .6, e) * (1 - ss(.6, 1, e)))); wet[~hard] = s._same(t[~hard], wet[~hard])
        cg = np.char.endswith(key.astype(str), '_snow')[:, None]
        for k in np.unique(key):
            m = (key == k)[:, None]; Y = np.where(m & ~cg, paint_for(k, st), Y); c = m & cg
            if c.any(): z = np.nonzero(c[:, 0])[0]; w = np.where(rim[t], 1.0, w.clip(0, 1) * (1 - np.clip(np.maximum(hp, e) * 1.3, 0, 1))); w[z] = s._same(t[z], w[z]); y = st * (1 - (1 - w) ** 1.6); X = np.where(c, paint_for(k, (st - y) / np.maximum(1 - y, .02), 1), X); Y = np.where(c, paint_for(k, y), Y)
        sl = np.where(hard[:, None], np.where(g_ == 1, .34, np.where(g_ == 4, .10, .16)) * (1 - .6 * st), .30 * np.clip(e, 0, 1))[..., None] * (~rim[t])[..., None]; tint *= 1 - sl * (1 - np.array((.70, .69, .665)))
        line = np.isin(key, ['g_edge'])[:, None]; wu = np.stack([xy[:, 0], -xy[:, 1]], -1).reshape(-1, 3, 2) / UNIT; uv = np.stack([u, v], -1)
        for k in np.nonzero(np.isin(key, ('g_sett', 'g_slab', 'g_base', 'g_fan', 'g_yard')))[0]:                           # stones of the neighbour raised to a kerb or under a drift: in that surface's own frame
            a = s.arcs[S.info[q[k]].arc]; r = s.by[a.b] if S.info[q[k]].lane[1] < 0 else s.by[a.a]; wu[k] = s.frame_uv(r, P[k])
        uv = np.where(line[..., None], uv, wu); s.C = dict(uv=uv, paint=np.clip(np.stack([X, Y, wet], -1), 0, 1).round(4), tint=np.clip(tint, .2, 1).round(4), key=key, sg=np.where(hard, sg * 1000 + np.array([S.info[k].chain for k in q]) % 997, 40), hard=hard, kind=kind, lane=[S.info[k].lane for k in q]); s._join()
        J, pulls = _jumps(t, key, s.C['paint'], ~hard) if again else ((), [])
        if len(J):
            s.pull = getattr(s, 'pull', []) + [(k, z, V[v]) for k, z, v in pulls]; lone = J if again < 3 else np.setdiff1d(J, np.concatenate([v for *_, v in pulls]) if pulls else [])
            if len(lone): s.spots = np.vstack([s.spots, V[lone]]) if getattr(s, 'spots', None) is not None else V[lone]
            lone = J[rim[J]] if again < 3 else J[:0]
            if len(lone): s.rimspots = np.vstack([s.rimspots, V[lone]]) if getattr(s, 'rimspots', None) is not None else V[lone]                   # nothing in common with the surface there: snow on the rim itself
            return s._attributes(look, 0, again - 1)
        s.cut = _outline(V, t)

    def _same(s, t, a):
        """the greatest value of all soft lanes at a corner"""
        o = np.zeros(len(s.V)); np.maximum.at(o, t, a); return o[t]

    def _lower(s, Z, sg, hard):
        """a kerb whose back or end stands free (no room for its run-out, another kerb's gutter in its way) is let down there like at a crossing"""
        S = s.Q; z = Z[s.st]; P = s.V[s.st]; kb = np.array([q.tr == 'kerb' for q in S.info]); m = np.nonzero(~np.isin(sg, (2, 3)) & (np.ptp(z, axis=1) > .6))[0]
        if not len(m): return False
        M = np.stack([P[m, 1] - P[m, 0], P[m, 2] - P[m, 0]], 1); g = np.linalg.solve(M, np.stack([z[m, 1] - z[m, 0], z[m, 2] - z[m, 0]], 1)[..., None])[..., 0]; m = m[np.hypot(*g.T) > np.where(np.isin(sg[m], (5, 6, 7)), .3, .92)]
        if not len(m): return False
        s.low = getattr(s, 'low', []) + [tuple(q) for q in P[m, z[m].argmin(1)]] + ([tuple(q) for q in P[m, z[m].argmax(1)]] if getattr(s, 'low', []) else []); return True

    def _let(s, p):
        """share of its height a kerb keeps at points p"""
        low = getattr(s, 'low', None); p = np.asarray(p, float); return np.clip((shapely.distance(shapely.multipoints(low), shapely.points(p)) - 8) / 52, .05, 1) if low else np.ones(p.shape[:-1])

    def _calm(s, Z, hard, rim):
        """no cliff in the soft lanes: nowhere steeper than one in two against stones, kerbs and the surfaces' rim"""
        t = s.st; E = np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0); l = np.linalg.norm(s.V[E[:, 0]] - s.V[E[:, 1]], axis=1); a, b = np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]]; l = np.r_[l, l]; free = ~hard & ~rim; up = free[a]; a, b, l = a[up], b[up], l[up]; c = hard[b]
        for _ in range(14): np.maximum.at(Z, a[c], Z[b[c]] - .62 * l[c])
        for _ in range(14): np.minimum.at(Z, a, Z[b] + .55 * l)
        t = t[free[t].any(1)]; X = s.V[t]; M = np.stack([X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]], 1); M = np.linalg.inv(M)
        for _ in range(90):                                                       # and no triangle: its free corner goes to the height of the others
            z = Z[t]; g = (M @ np.stack([z[:, 1] - z[:, 0], z[:, 2] - z[:, 0]], 1)[..., None])[..., 0]; sl = np.hypot(*g.T); bad = np.nonzero((sl > .9) & (np.ptp(z, axis=1) > .5))[0]
            if not len(bad): break
            w = t[bad]; m = (Z[w].sum(1, keepdims=True) - Z[w]) / 2; f = free[w]; up = np.where(f, np.abs(Z[w] - m), -1).argmax(1); r = np.arange(len(w)); Z[w[r, up]] += .3 * (m[r, up] - Z[w[r, up]])
        for _ in range(12):
            z = Z[t]; g = (M @ np.stack([z[:, 1] - z[:, 0], z[:, 2] - z[:, 0]], 1)[..., None])[..., 0]; w = t[(np.hypot(*g.T) > .9) & (np.ptp(z, axis=1) > .5)]
            if not len(w): break
            f = free[w]; np.minimum.at(Z, w[f], (np.repeat(Z[w].min(1)[:, None], 3, 1) + .3)[f])

    def _join(s):
        """one paint for each corner of one material: lanes of the same material meet without a line"""
        C, t = s.C, s.st; ks = {k: i for i, k in enumerate(np.unique(C['key']))}; m = ~C['hard']; g = np.array([ks[k] for k in C['key']]) * len(s.V); idx = (t + g[:, None])[m].ravel(); u, inv = np.unique(idx, return_inverse=True); cnt = np.bincount(inv)
        for n in ('paint', 'tint'): a = C[n][m].reshape(-1, 3); C[n][m] = np.stack([np.bincount(inv, a[:, i]) / cnt for i in range(3)], 1)[inv].reshape(-1, 3, 3).round(4)

    def frame_uv(s, r, p):
        """texture place of a surface: stones and slabs of a road along its line (ground2.uv), all else the axes of the world"""
        u = 600.0 if r.mat in RIGID else UNIT; p = np.asarray(p, float)
        if r.frame[0] == 'line':
            pt = shapely.points(p); L = r.axis; d = shapely.line_locate_point(L, pt); a = shapely.get_coordinates(shapely.line_interpolate_point(L, np.maximum(d - 1, 0))); b = shapely.get_coordinates(shapely.line_interpolate_point(L, np.minimum(d + 1, L.length))); t = _unit(b - a).reshape(p.shape); o = shapely.get_coordinates(shapely.line_interpolate_point(L, d)).reshape(p.shape); q = p - o; d = d + np.where((d <= 0) | (d >= L.length), (q * t).sum(-1) * (not r.loop), 0)
            if r.loop and d.ndim > 1: d = d - L.length * np.round((d - d[..., :1]) / L.length)                                      # a triangle over the place where a ring begins
            if r.loop: d = d * (max(1, round(L.length / u)) * u / L.length)                                      # whole pictures round a ring: no line where it begins
            w = -q[..., 0] * t[..., 1] + q[..., 1] * t[..., 0]; return np.stack([-w / u, -d / u], -1) if r.mat == 'sett' else np.stack([w / u, d / u], -1)
        a = math.radians(r.frame[1]); c, n = math.cos(a), math.sin(a); return np.stack([(p[..., 0] * c + p[..., 1] * n) / u, (p[..., 0] * n - p[..., 1] * c) / u], -1)

    def _nodes(s):
        out = []
        for v, es in s.at.items():
            at = (v[0] / 64, v[1] / 64); ids = sorted({i for i, _ in es}); ks = sorted({k for i in ids for k in (s.arcs[i].a, s.arcs[i].b)}); th = [i for i, e in es if s.passes(i, e)]
            if len(es) == 2 and len(th) == 2 or s.walled(es[0][0], es[0][1]): kind = 'wall' if s.walled(*es[0]) else 'line'
            else: kind = None
            tr = sorted({s.arcs[i].tr for i in ids}, key=lambda t: -RANK.get(t, 0)); hard = [i for i in th if s.arcs[i].core]; heap, r = 0.0, 46.0
            if kind == 'wall' or kind == 'line' and len(ks) < 3: what = kind
            elif hard: what = '%s runs through, %s end at it' % (s.arcs[hard[0]].tr, ', '.join(sorted({s.arcs[i].tr for i in ids if i not in hard})) or 'nothing'); heap, r = (1.0, 36.0) if any(not s.arcs[i].core for i in ids) else (0, 0)
            elif any(s.arcs[i].core for i in ids): what = tr[0] + ' ends, ' + ('the rest starts there' if len(ks) > 2 else 'the other edge starts'); heap, r = 1.0, 44.0
            elif len(ks) > 2: what = 'heap of trodden snow'; heap, r = 1.0, 58.0
            else: what = 'one blend goes over into another'; heap, r = 1.0, 42.0
            out.append(Bag(at=at, surfaces=[s.by[k].id for k in ks], mats=[s.by[k].mat for k in ks], ends=es, treatments=tr, corner=what, heap=heap if s.opts['heap'] else 0, r=r))
        return out

    # ---------------- what the map takes
    def _finish(s, naive):
        V = s.V; C = s.C; s.pieces = [] if C is None else [Bag(xy=V[t], dz=s.dz[t], uv=C['uv'][k], paint=C['paint'][k], tint=C['tint'][k], mat=str(C['key'][k]), sg=int(C['sg'][k]), hard=bool(C['hard'][k]), kind=str(C['kind'][k]), lane=C['lane'][k]) for k, t in enumerate(s.st)]
        if C is None: s.nodes = s._nodes()
        s.faces = [Bag(id=s.by[k].id, mat=s.by[k].mat, n=k, frame=s.by[k].frame, street=s.by[k].street, poly=f) for k, f in s.F.items() if not f.is_empty]; s.surfaces = [Bag(id=s.by[k].id, mat=s.by[k].mat, n=k, frame=s.by[k].frame, key=RIM[s.by[k].mat][0], poly=_outline(V, s.ground_T[s.ground_W == k])) for k in np.unique(s.ground_W).tolist()]
        s.patches = [Bag(id=s.by[k].id, mat=s.by[k].mat, n=k, frame=s.by[k].frame, poly=q) for k, f in s.F.items() if k >= 0 for q in polys(minus(f, naive[k]), 30.0)]; s.borders = [Bag(a=s.by[a.a].id, b=s.by[a.b].id, mats=(s.by[a.a].mat, s.by[a.b].mat), treatment=a.tr, length=a.len, line=a.p, near=a.near, i=i) for i, a in enumerate(s.arcs)]
        e = np.sort(np.concatenate([s.st[:, [0, 1]], s.st[:, [1, 2]], s.st[:, [2, 0]]]), 1) if C is not None else np.zeros((0, 2), int); own = np.tile(np.arange(len(s.st)), 3); u, i, c = np.unique(e, axis=0, return_index=True, return_counts=True) if len(e) else (e, [], np.zeros(0)); keep = [k for k, j in enumerate(i) if c[k] == 1 and C['kind'][own[j]] in ('pair', 'change', 'bury', 'apron', 'own', 'plain')]; q = [V[a] + (V[b] - V[a]) * t for a, b in (u[keep] if len(keep) else ()) for t in (0, .33, .67, 1)]
        from scipy.spatial import cKDTree
        s.tree_ = cKDTree(np.array(q)) if q else None; s.overlays = s._marks()

    def _marks(s):
        """few marks: slush and mud the wheels carry over a mouth"""
        out = []
        for m in s.mouths:
            if m.skew: continue
            t = np.array(m.dir); n = np.array((-t[1], t[0])); c = np.array(m.at)
            for sd in (-1, 1):
                o = c + n * sd * 65; w = n * 15; a, b = o - t * 110, o + t * 96; q = np.array([a - w, b - w, b + w, a + w])
                if all(s.cut.distance(Point(p)) < 400 for p in q) and (s.obst.is_empty or not Polygon(q).intersects(s.obst)): out.append(Bag(name='print', xy=q, uv=np.array([(0, 1), (206 / 128, 1), (206 / 128, 0), (0, 0)]), why='wheels carry slush from %s over its mouth into %s' % (m.road, m.into)))
        return out

    def fade(s, x, y):
        """what the surfaces' own layer B is multiplied with: 0 at a blend, 1 from 64 u on"""
        x, y = np.asarray(x, float), np.asarray(y, float)
        if s.tree_ is None: return np.ones(x.shape)
        d, _ = s.tree_.query(np.stack([x.ravel(), y.ravel()], 1), distance_upper_bound=80.0); return ss(1, 64, np.minimum(d, 80)).reshape(x.shape)

    def meshes(s, height=None, tris=None):
        """the strips as vertex lists, one for each material, smooth normals inside each smoothing group"""
        if s.C is None: return []
        h = height or s.height; V = s.V; z = s.dz + (np.asarray(_call(h, V[:, 0], V[:, 1]), float) if h else 0); X = np.c_[V, z]; t, C = s.st, s.C; fn = np.cross(X[t[:, 1]] - X[t[:, 0]], X[t[:, 2]] - X[t[:, 0]]); sg = C['sg'].astype(np.int64); k = (sg[:, None] * (len(V) + 1) + t); u, inv = np.unique(k.ravel(), return_inverse=True); N = np.stack([np.bincount(inv, np.repeat(fn[:, i], 3)) for i in range(3)], 1); N = _unit(N)[inv].reshape(-1, 3, 3); fl = np.repeat(_unit(fn)[:, None], 3, 1); N = np.where(((N * fl).sum(-1) < .4).any(1)[:, None, None], fl, N); out = []
        for m in np.unique(C['key']):
            q = np.nonzero(C['key'] == m)[0]; n = len(q); out.append(dict(v=X[t[q]].reshape(-1, 3), f=np.arange(3 * n).reshape(-1, 3).tolist(), mat=str(m), uv=C['uv'][q].reshape(-1, 2), paint=C['paint'][q].reshape(-1, 3), tint=C['tint'][q].reshape(-1, 3), smooth=N[q].reshape(-1, 3)))
        return out

    def ground(s, box, step=32.0, height=None):
        """the surfaces inside a box (x0, y0, x1, y1) as the map paints them, corners every `step` units"""
        h = height or s.height; out = []; g = [np.arange(math.floor(box[i] / step), math.ceil(box[i + 2] / step)) * step for i in (0, 1)]; X, Y = [q.ravel() for q in np.meshgrid(*g)]; cells = shapely.box(X, Y, X + step, Y + step)
        for f in s.surfaces:
            P = both(f.poly, Box(*box)); shapely.prepare(P); inn = shapely.contains_properly(P, cells); cut = ~inn & shapely.intersects(P, cells); q = shapely.get_parts(shapely.intersection(cells[cut], P)); q = np.r_[cells[inn], q[shapely.area(q) > .01]]
            if not len(q): continue
            tr = shapely.get_parts(shapely.constrained_delaunay_triangles(q)); v = shapely.get_coordinates(tr).reshape(-1, 4, 2)[:, :3]; z = (v[:, 1, 0] - v[:, 0, 0]) * (v[:, 2, 1] - v[:, 0, 1]) - (v[:, 1, 1] - v[:, 0, 1]) * (v[:, 2, 0] - v[:, 0, 0]); v[z < 0] = v[z < 0][:, ::-1]; v = v.reshape(-1, 2); L = _call(s.look, v[:, 0], v[:, 1]); b = np.asarray(L.get('b', 0), float) * s.fade(v[:, 0], v[:, 1]) * np.ones(len(v)); t = np.asarray(L.get('tint', GREY), float); t = np.broadcast_to(t[..., None], (len(v), 3)) if t.ndim <= 1 else t
            uv = s.frame_uv(s.by[f.n], v.reshape(-1, 3, 2)).reshape(-1, 2); out.append(dict(v=np.c_[v, np.asarray(_call(h, v[:, 0], v[:, 1]), float) if h else np.zeros(len(v))], f=np.arange(len(v)).reshape(-1, 3).tolist(), mat=f.key, uv=uv, paint=np.stack([b, paint_for(f.key, np.asarray(L.get('snow', 0), float) * np.ones(len(v))), np.asarray(L.get('wet', 0), float) * np.ones(len(v))], 1), tint=t))
        return out

    def report(s):
        by = {}
        for b in s.borders: k = (b.treatment, ' | '.join(b.mats)); by[k] = by.get(k, 0) + b.length
        co = {}
        for n in s.nodes: co[n.corner] = co.get(n.corner, 0) + 1
        km = {}
        for p in s.pieces: km[p.mat] = km.get(p.mat, 0) + 1
        T = ['%d surfaces, %d borders (%.0f u), %d corners, %d triangles in the strips, %d patches, %d overlays, %d leftovers given to a neighbour, %d short edges closed, %d needles turned' % (len(s.faces), len(s.borders), sum(b.length for b in s.borders), len(s.nodes), len(s.pieces), len(s.patches), len(s.overlays), s.moved, *s.tidied)]
        return '\n'.join(T + ['  %-9s %-22s %8.0f u' % (*k, v) for k, v in sorted(by.items(), key=lambda q: (-RANK.get(q[0][0], 0), -q[1]))] + ['  corner: %-52s %4d' % q for q in sorted(co.items(), key=lambda q: -q[1])] + ['  material %-18s %6d triangles' % q for q in sorted(km.items())])


def _place(Q, p):
    """place of points p [n, k, 2] in quads Q [n, k, 4, 2] (P00, P10, P11, P01): share along, share across, without a jump to the next quad; under 0 or over 1 outside"""
    a, b, c, d = (Q[..., i, :] for i in range(4)); mid = (a + b + c + d) / 4
    def dist(u, v, back):
        w = v - u; l = np.hypot(w[..., 0], w[..., 1]); z = lambda q: np.where(l > .05, (w[..., 0] * (q - u)[..., 1] - w[..., 1] * (q - u)[..., 0]) / np.maximum(l, 1e-9), ((q - u) * back).sum(-1)); return z(p) * np.where(z(mid) < 0, -1, 1)
    def share(s, t): q = s + t; return np.where(np.abs(q) > 1e-6, s / np.where(np.abs(q) > 1e-6, q, 1), .5)
    ax = _unit((b + c) / 2 - (a + d) / 2); ay = np.stack([-ax[..., 1], ax[..., 0]], -1); return share(dist(a, d, ax), dist(b, c, ax)).clip(-1, 2), share(dist(a, b, ay), dist(d, c, ay)).clip(-1, 2)


def plan(regions, base='grass', height=None, look=None, near=None, obstacles=(), keep=None, opts=None): return Plan(regions, base, height, look, near, obstacles, keep, opts)


# ---------------------------------------------------------------- the winter day, for pictures and when no look is given: shares as ground_look.paint and winter.Cover give them
def _long(L, by=500.0):
    """a line that goes straight on over both ends: wheel tracks do not turn round where a road ends"""
    p = shapely.get_coordinates(L); return LineString(np.vstack([p[0] + _unit(p[0] - p[1]) * by, p, p[-1] + _unit(p[-1] - p[-2]) * by]))


class Day:
    WHITE = np.array((.98, .98, .98)) * GREY
    def __init__(s, p, bare=1.0): s.p, s.bare = p, bare; s.fs = [(s_, k) for k, s_ in p.F.items() if not s_.is_empty]; [shapely.prepare(f) for f, _ in s.fs]

    def __call__(s, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); k = .7 * noise(x, y, 900, 31) + .6 * noise(x, y, 230, 32) + .35 * noise(x, y, 80, 33); n2, n3 = noise(x, y, 230, 34), noise(x, y, 80, 35); near = np.asarray(_call(s.p.near, x, y), bool) if s.p.near else np.zeros(x.shape, bool); at = np.full(x.shape, -1)
        sh, b, wet, sl = (np.zeros(x.shape) for _ in range(4)); pt = shapely.points(x, y)
        for f, i in s.fs: at[shapely.intersects(f, pt)] = i
        for i in np.unique(at):
            m = at == i; r = s.p.by[i]; K, N2, N3 = k[m], n2[m], n3[m]
            if r.line and r.street:
                t = shapely.distance(r.line_ if r.loop else _long(r.line_), pt[m]); g = r.mat in PAVED; wheel = np.exp(-((np.abs(t - 65) - 5 * N3) / (24 + 7 * N3)) ** 2); sh[m] = np.clip(.90 - .88 * wheel + .14 * np.exp(-(t / 34) ** 2) + .16 * K, 0, 1); sl[m] = .16 + .44 * wheel; wet[m] = .06 + .36 * wheel; e = r.half - t
                b[m] = np.clip(.16 + .5 * (1 - ss(10, 34, e)) + .34 * np.exp(-((t - 74) / 40) ** 2) + .3 * N3, 0, 1) if r.mat in STONE else np.clip(.35 + .5 * N2, 0, 1) if r.mat == 'asphalt' else np.clip((1 - ss(2, 34, e)) * .5, 0, 1) if g else np.clip(.3 + .5 * N3 + .4 * wheel, 0, 1)
            elif r.mat in STONE: sh[m] = np.clip(.72 + .18 * K, 0, 1); b[m] = np.clip(.3 + .5 * N2, 0, 1); sl[m] = .25; wet[m] = .12
            elif r.mat in RIGID: sh[m] = np.clip(.52 + .2 * K, 0, 1); b[m] = np.clip(.5 * ss(.2, .6, N2), 0, 1); sl[m] = .4; wet[m] = .22
            elif r.mat == 'yard': sh[m] = np.clip(.62 + .2 * K, 0, 1); b[m] = np.clip(.8 + .4 * N2, 0, 1); sl[m] = .3; wet[m] = .18
            elif r.mat in ('ballast', 'ash'): sh[m] = np.clip(.50 + .2 * K, 0, 1); b[m] = np.clip(.2 + .5 * N2, 0, 1); sl[m] = .2
            elif r.mat == 'grass': sh[m] = np.clip(np.where(near[m], .66, .84) + .24 * K, 0, 1); b[m] = np.clip(.5 + .6 * N2, 0, 1)
            elif r.mat == 'snow': sh[m] = 1
            else: sh[m] = np.clip(.55 + .2 * K, 0, 1); b[m] = np.clip((r.mat == 'mud') * .9 + .3 * N2, 0, 1); wet[m] = .2; sl[m] = .3
        sh = sh * s.bare; sh = np.where(sh < .06, 0, sh); v = np.clip(sh, 0, 1)[..., None]; c = np.full(3, GREY) * (1 + .05 * n2[..., None]); tint = (c * (1 - .8 * v) + s.WHITE * .8 * v) * (1 - sl[..., None] * (1 - np.array((.72, .71, .69)))); return dict(b=b, snow=sh, wet=wet, tint=tint)


# ---------------------------------------------------------------- the layout
def _rect(at, size, yaw): c, n = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); return [(at[0] + c * a * size[0] / 2 - n * b * size[1] / 2, at[1] + n * a * size[0] / 2 + c * b * size[1] / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
def _foot(o): return o['poly'] if 'poly' in o else [(o['box'][0], o['box'][1]), (o['box'][2], o['box'][1]), (o['box'][2], o['box'][3]), (o['box'][0], o['box'][3])] if 'box' in o else _rect(o['at'], o['size'], o.get('yaw', 0))
GROUNDS = {'farm_yard': 'yard', 'mill_quay': 'sett', 'market': 'cobble', 'rail_yard': 'ballast', 'crossing': 'slab', 'gate_street_w': 'sett', 'gate_street_e': 'sett', 'base_w': 'base', 'base_e': 'slab'}              # as ground.GROUNDS
SURFACES = {'asphalt': 'asphalt', 'cobble': 'sett', 'slab': 'slab', 'dirt': 'earth', 'path': 'earth', 'gravel': 'gravel'}


def regions_of(d):
    """surfaces of the layout in the Sheet's order: yards, the railway's bed, roads from the least to the ring"""
    out = [dict(id=g['id'], mat=GROUNDS[g['id']], poly=g['poly'], street=g['id'].startswith('gate_street')) for g in d['grounds'] if len(g['poly']) > 2 and g['id'] in GROUNDS]; x0, y0, x1, y1 = d['shell']['box']
    for e in d['embankments']:
        p = [np.array(q[:2], float) for q in e['line']]; p = [p[0] + (p[0] - p[1]) * .5] + p[1:-1] + [p[-1] + (p[-1] - p[-2]) * .5]; q = _round(p, 900.0); out.append(dict(id=e['id'], mat='ballast', line=[tuple(k) for k in q], half=82.0))
    o = {'slab': 0, 'dirt': 1, 'asphalt': 2, 'cobble': 3}
    for r in sorted(d['roads'], key=lambda r: (r['id'] == 'ring', o.get(r['surface'], 1), r['id'])): out.append(dict(id=r['id'], mat=SURFACES[r['surface']], line=[q[:2] for q in r['line']], half=r['w'] / 2.0, loop=r['id'] == 'ring'))
    return out


def from_layout(d, height=None, look=None, opts=None, regions=None, begin=None):
    """the plan of data/layout_blockout.json. On the PC the adapter passes the terrain's height and ground_look's paint"""
    R = regions or regions_of(d); H = [Polygon(_foot(b)) for b in d['buildings']]; hu = shapely.union_all(H); grown = hu.buffer(236); br = [Polygon(tape_(b['line'], b['w'] / 2)) for b in d['bridges'] if b['kind'] in ('road', 'blown')]; off = shapely.union_all([Polygon(g['poly']) for g in d['grounds'] if g['id'] in ('base_w', 'base_e', 'crossing', 'rail_yard', 'farm_yard')]).buffer(60); town = grown.difference(off); shapely.prepare(town)
    for w in d['water']: town = town.difference(LineString([q[:2] for q in w['line']]).buffer(w.get('surface_w', w['w']) / 2 + 30))
    shapely.prepare(town)
    def near(x, y): return shapely.contains_xy(town, np.asarray(x, float), np.asarray(y, float))
    keep = []; edges = [(r.line_.parallel_offset(r.half, sd)) for r in _regions([q for q in R if q.get('line') and q['mat'] != 'ballast']) for sd in ('left', 'right')]
    for b in d['buildings']:
        for q in b.get('doors') or []:
            p = Point(q[:2]); e = min(edges, key=p.distance)
            if p.distance(e) < 190: c = e.interpolate(e.project(p)); keep.append((c.x, c.y, 46.0))
    keep += [dict(line=q['line'], r=52.0) for q in d['foot_routes']] + [dict(line=q['line'], r=80.0) for q in d['tank_routes'] if not q.get('loop')] + [dict(poly=list(q.buffer(26).exterior.coords), r=0.0) for q in br]
    x0, y0, x1, y1 = d['shell']['box']; obst = [list(h.buffer(-4, join_style='mitre').exterior.coords) for h in H] + [list(q.exterior.coords) for q in br] + [b['poly'] for b in d['blocked']] + [[(o['at'][0] + (o['r']) * math.cos(a), o['at'][1] + o['r'] * math.sin(a)) for a in np.arange(24) * math.pi / 12] for o in d.get('pits', [])]
    return plan(R, 'grass', height, look, near, obst, keep, {'domain': [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 'begin': begin, **(opts or {})})


def tape_(line, half): return list(LineString([q[:2] for q in line]).buffer(half, cap_style='flat', join_style='mitre').exterior.coords)


def _pairs(t, soft):
    """edges between two soft triangles: triangle, triangle, the edge's two corners in each"""
    k = np.nonzero(soft)[0]; e = np.concatenate([t[k][:, [0, 1]], t[k][:, [1, 2]], t[k][:, [2, 0]]]); c = np.repeat(np.array([(0, 1), (1, 2), (2, 0)]), len(k), 0); w = np.tile(k, 3); f = e[:, 0] > e[:, 1]; e[f] = e[f][:, ::-1]; c[f] = c[f][:, ::-1]; o = np.lexsort((e[:, 1], e[:, 0])); e, c, w = e[o], c[o], w[o]; m = np.nonzero((e[1:] == e[:-1]).all(1))[0] if len(e) > 1 else np.zeros(0, int); return w[m], w[m + 1], c[m], c[m + 1]


_LIKE = {'snow': 'trod', 'mud': 'earth'}
def _jumps(t, key, paint, soft, lim=.28):
    """corners where two materials of soft lanes show something else -> (corners, [(key, paint x that shows what both have, corners)])"""
    M = {k: [_LIKE.get(n, n) for n in v] for k, v in _MAT().items()}; ks = np.unique(key[soft]).tolist(); names = sorted({n for k in ks for n in M[k]}); T = _tables(); n = int(t.max()) + 1; lo, hi = np.full((n, len(names)), 9.0), np.full((n, len(names)), -9.0); has = np.zeros((n, len(ks)), bool); got = np.zeros((n, len(ks), len(names)))
    for i, k in enumerate(ks):
        m = np.nonzero(soft & (key == k))[0]; v = t[m].ravel(); x, y = (np.interp(paint[m][..., c].ravel(), np.linspace(0, 1, 41), T.get((k, c + 1), T[None, c + 1])) for c in (0, 1)); w = np.zeros((len(v), len(names)))
        for a, b in zip(M[k], ((1 - x) * (1 - y), x * (1 - y), y)): w[:, names.index(a)] += b
        np.minimum.at(lo, v, w); np.maximum.at(hi, v, w); has[v, i] = True; got[v, i] = w
    J = np.nonzero(((hi - lo).max(1) > lim) & (has.sum(1) > 1))[0]; pulls = []; hv = [{a for a in M[k][:2] if a != 'trod'} for k in ks]
    for c in np.unique(has[J], axis=0) if len(J) else ():
        w = np.nonzero(c)[0]; com = sorted(set.intersection(*(hv[i] for i in w))); v = J[(has[J] == c).all(1)]
        if not com: continue
        best = np.stack([got[v][:, w, names.index(a)].min(1) for a in com]).argmax(0)
        for z, a in enumerate(com):
            if (best == z).any(): pulls += [(ks[i], M[ks[i]].index(a), v[best == z]) for i in w]
    return J, pulls


# ---------------------------------------------------------------- the judge
def check(p, least=.34):
    """everything that is wrong with a plan, in words"""
    bad = []; Q = p.pieces; note = lambda what, at=None: bad.append(what + (' at %.0f,%.0f' % tuple(np.asarray(at, float)[:2]) if at is not None else ''))
    def few(what, where): where = list(where); where and note('%s: %d, first' % (what, len(where)), where[0])
    for b in p.borders:
        if not b.treatment: note('border %s | %s has no treatment' % (b.a, b.b), b.line[0])
    if not Q: return bad + (['%d borders and no strips' % len(p.borders)] if p.borders else [])
    X = np.array([q.xy for q in Q], float); Z = np.array([q.dz for q in Q], float); UV = np.array([q.uv for q in Q], float); PA = np.array([q.paint for q in Q], float); TI = np.array([q.tint for q in Q], float); key = np.array([q.mat for q in Q]); kind = np.array([q.kind for q in Q]); sg = np.array([q.sg for q in Q]); hard = np.array([q.hard for q in Q]); mid = X.mean(1)
    if not (np.isfinite(X).all() and np.isfinite(Z).all() and np.isfinite(UV).all() and np.isfinite(PA).all()): return bad + ['a number is not finite']
    e1, e2 = X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]; ar = (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / 2; few('triangle turned over', mid[ar <= 0]); tri = shapely.polygons(X); U = shapely.union_all(tri, grid_size=G); few('corner off the grid of 1/64 u', X[np.abs(X * 64 - np.round(X * 64)).max((1, 2)) > 1e-6][:, 0])
    over = np.abs(ar).sum() - U.area                                              # ---- no second surface, no hole
    if over > .5: t = STRtree(tri); i, j = t.query(tri, predicate='overlaps'); a = shapely.area(shapely.intersection(tri[i], tri[j])) if len(i) else np.zeros(0); note('strips lie over each other: %.1f u2' % over, mid[i[a.argmax()]] if len(a) else mid[0])
    h = [q for g in (p.cut.difference(U), U.difference(p.cut)) for q in polys(g, .05)]; n = sum(q.area for q in h)
    if n > .5: note('strips and their outline differ: %.1f u2' % n, h[0].representative_point().coords[0])
    S = [q.poly for q in p.surfaces]; A = shapely.union_all(S) if S else Polygon(); a = A.intersection(U).area; dom = p.dom.difference(p.obst) if not p.obst.is_empty else p.dom
    if a > .5: note('surfaces reach under the strips: %.1f u2' % a, A.intersection(U).representative_point().coords[0])
    h = [q for q in polys(dom.difference(U).difference(A), .05) if p.obst.is_empty or q.buffer(-.05).area > .02 or q.distance(p.obst) > .1]; n = sum(q.area for q in h)
    if n > .5: note('holes: %.1f u2' % n, max(h, key=lambda q: q.area).representative_point().coords[0])
    line = [LineString(b.line) for b in p.borders]; near = U.buffer(.8); shapely.prepare(near)          # ---- every border is built over
    for b, l in zip(p.borders, line):
        r = l.difference(near).difference(p.obst.buffer(1)) if not p.obst.is_empty else l.difference(near)
        if r.length > .5: note('border %s | %s (%s): %.0f u without a strip' % (b.a, b.b, b.treatment, r.length), r.representative_point().coords[0])
    for k in p.nodes:
        if not k.corner: note('corner of %s without treatment' % ', '.join(k.surfaces), k.at)
        elif k.corner != 'wall' and near.distance(Point(k.at)) > 1: note('corner of %s has no piece' % ', '.join(k.surfaces), k.at)
    v, t = np.unique(np.round(X.reshape(-1, 2) * 64).astype(np.int64), axis=0, return_inverse=True); t = t.reshape(-1, 3); V = v / 64.0; z = np.full(len(V), np.nan)       # ---- corners shared, no T, one height
    hi, lo = np.full(len(V), -1e9), np.full(len(V), 1e9); np.maximum.at(hi, t.ravel(), Z.ravel()); np.minimum.at(lo, t.ravel(), Z.ravel()); few('two heights at one corner', V[hi - lo > .02]); z = hi
    E = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); own = np.tile(np.arange(len(t)), 3); k = np.sort(E, 1); u, inv, cnt = np.unique(k, axis=0, return_inverse=True, return_counts=True); rim = cnt == 1; lines = shapely.linestrings(np.stack([V[u[rim][:, 0]], V[u[rim][:, 1]]], 1)); tr = STRtree(shapely.points(V)); i, j = tr.query(lines, predicate='dwithin', distance=.02); ends = u[rim][i]; m = (np.linalg.norm(V[j] - V[ends[:, 0]], axis=1) > .05) & (np.linalg.norm(V[j] - V[ends[:, 1]], axis=1) > .05); few('T-joint between strips', V[j[m]]); few('an edge with more than two triangles', V[u[cnt > 2][:, 0]])
    sv = [shapely.get_coordinates(q) for q in S]; sv = np.concatenate(sv) if sv else np.zeros((0, 2)); rv = np.unique(u[rim]); onS = shapely.points(sv); i, j = STRtree(onS).query(lines, predicate='dwithin', distance=.02) if len(sv) else (np.zeros(0, int),) * 2; q = sv[j]; a, b = V[u[rim][i][:, 0]], V[u[rim][i][:, 1]]; m = (np.abs(q - a).max(1) > .05) & (np.abs(q - b).max(1) > .05) if len(i) else np.zeros(0, bool); few('T-joint between a strip and a surface', q[m])
    sb = shapely.union_all(shapely.boundary(S)) if S else Polygon(); shapely.prepare(sb); rl = V[u[rim]]; touch = shapely.dwithin(sb, shapely.linestrings(rl), .01) & shapely.covers(sb.buffer(.02), shapely.points(rl.mean(1))); zz = np.abs(z[u[rim]]).max(1); few('step between a strip and a surface', rl[touch & (zz > .03)].mean(1))
    d3 = np.c_[V, z]; lz = np.abs(z[u[:, 0]] - z[u[:, 1]]); lxy = np.linalg.norm(V[u[:, 0]] - V[u[:, 1]], axis=1); L = np.linalg.norm(np.stack([X[:, 1] - X[:, 2], X[:, 2] - X[:, 0], X[:, 0] - X[:, 1]], 1), axis=2).max(1); alt = 2 * np.abs(ar) / np.maximum(L, 1e-9)                               # ---- steps
    face = np.isin(sg // 1000, (2, 3)); few('needle', mid[(alt < .3) & ~face]); few('needle in a kerb face', mid[(alt < .05)]); gx = np.linalg.solve(np.stack([e1, e2], 1), np.stack([Z[:, 1] - Z[:, 0], Z[:, 2] - Z[:, 0]], 1)[..., None])[..., 0] if (np.abs(ar) > 1e-9).all() else np.zeros((len(X), 2)); sl = np.hypot(*gx.T); few('slope over 45 degrees off a kerb', mid[(sl > 1.0) & ~face & (Z.max(1) - Z.min(1) > .6)]); few('higher than a kerb', mid[Z.max(1) > 8.6])
    fz = Z.max(1) - Z.min(1); few('step over 8.5 u', mid[fz > 8.5]); K = [(g, r) for g, r in p.keep_]
    for g, r in K:
        d = shapely.distance(shapely.points(mid), g); m = (d < r - 2) & face & (fz > 1.9); few('kerb not dropped at a crossing', mid[m])
    M = np.stack([e1, e2], 1); ok = np.abs(ar) > .3; J = np.zeros((len(X), 2, 2)); J[ok] = np.linalg.solve(M[ok], np.stack([UV[:, 1] - UV[:, 0], UV[:, 2] - UV[:, 0]], 1)[ok])                            # ---- texture: size, mirror. J[i] = d uv / d x, d y as rows
    unit = np.where(np.isin(key, ('g_slab', 'g_base')), 600.0, UNIT)[:, None]; sv_ = np.linalg.svd(J, compute_uv=False) * unit; stone = np.isin(key, ('g_edge', 'g_sett', 'g_fan', 'g_yard', 'g_slab', 'g_base')); tol = np.where(kind == 'tar', .4, np.where(stone, .125, .20))[:, None]; big = ok & ~face & (alt > np.where(key == 'g_edge', 3.2, 1.2)); off = (np.abs(sv_ - 1) > tol).any(1); few('texture scale off', mid[big & off]); few('texture mirrored', mid[ok & ~face & (np.linalg.det(J) > 0)])
    PX = _jumps(t, key, PA, ~hard, .33)[0]; few('jump of paint', V[PX]); i, j, c1, c2 = _pairs(t, ~hard); m = key[i] == key[j]; i, j, c1, c2 = i[m], j[m], c1[m], c2[m]; r = np.arange(len(i))[:, None]; few('jump of paint in one material', V[t[i[:, None], c1][(np.abs(PA[i[:, None], c1] - PA[j[:, None], c2]).max(2) > .02) | (np.abs(TI[i[:, None], c1] - TI[j[:, None], c2]).max(2) > .03)]])      # ---- a jump of paint or texture place over an edge that should be smooth
    m = ~np.isin(key[i], ('g_sett', 'g_slab', 'g_base')); few('jump of texture place', V[t[i[:, None], c1][(np.abs(UV[i[:, None], c1] - UV[j[:, None], c2]).max(2) > 2e-3) & m[:, None]]]); return bad


def _MAT():
    import g2_table as TB
    M = {**TB.MAT, **GP.EXTRA}; return {k: [n.replace('_long', '').replace('_old', '') for n in m['L']] for k, m in M.items()}


def _share(key, x, which): T = _tables(); return float(np.interp(x, np.linspace(0, 1, 41), T.get((key, which), T[None, which])))


# ---------------------------------------------------------------- pictures
def scene(p, at, r=1500.0, tex=(), step=32.0, height=None, houses=True, walls=()):
    """g2_view.Scene of everything round a place"""
    import g2_view as V, g2_table as TB
    TB.MAT.update(GP.EXTRA); S = V.Scene(tex); B = (at[0] - r, at[1] - r, at[0] + r, at[1] + r)
    for m in p.ground(B, step, height): S.mesh(**m)
    for m in p.meshes(height):
        v = m['v'].reshape(-1, 3, 3).mean(1); k = np.nonzero((np.abs(v[:, 0] - at[0]) < r) & (np.abs(v[:, 1] - at[1]) < r))[0]
        if len(k): i = (k[:, None] * 3 + np.arange(3)).ravel(); S.mesh(m['v'][i], np.arange(len(i)).reshape(-1, 3).tolist(), m['mat'], m['uv'][i], m['paint'][i], m['tint'][i], m['smooth'][i])
    if houses and not p.obst.is_empty:
        for q in polys(p.obst):
            if q.distance(Point(at)) > r: continue
            c = np.asarray(q.buffer(4, join_style='mitre').exterior.coords)[:-1]; c = c if Polygon(c).exterior.is_ccw else c[::-1]; n = len(c); h = 260.0 if q.area < 250000 else 30; S.mesh(np.vstack([np.c_[c, np.full(n, -20.0)], np.c_[c, np.full(n, h)]]), [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)] + [list(range(n, 2 * n))], '#a39a8b')
    return S


SHOTS = {  # name: (eye, yaw, pitch[, field of view])
    'fault': ((-1673.6, 2014.4, 66), 30.4, 21.6), 'fault_up': ((-1900, 1830, 330), 40, 42), 'fault_air': ((-1680, 2010, 1100), 90, 89), 'mirror': ((1480, -2230, 330), 48, 38), 'mouth': ((-1500, 1560, 330), 100, 40),
    'market': ((-1330, 150, 66), 70, 16), 'crossing': ((1560, 1000, 900), 90, 89), 'ring': ((-1690, -400, 66), 20, 16), 'rail': ((1100, -1000, 330), -45, 40), 'crossing_eye': ((1560, 820, 66), 90, 14), 'base_w': ((-3600, -2640, 330), 45, 38), 'base_e': ((3300, 2300, 330), 30, 40)}


def main(a):
    import time
    opt = {k: a[a.index(k) + 1] for k in ('--at', '--shot', '--tex', '--tag', '--bare') if k in a}; names = [q for i, q in enumerate(a) if q[:2] != '--' and (not i or a[i - 1][:2] != '--')]; f = names[0] if names else PROJ + '/data/layout_blockout.json'; t = time.time(); d = json.load(open(f)); p = from_layout(d); t1 = time.time(); print(p.report()); print('built in %.0f s' % (t1 - t)); bad = check(p); print('\n'.join('FAULT ' + b for b in bad) or 'clean'); print('checked in %.0f s' % (time.time() - t1)); tex = [q for q in opt.get('--tex', '').split(',') if q]
    if '--bare' in opt: p.look.bare = float(opt['--bare']); q = p.look; p._attributes(q); p._finish({k: f for k, f in p.F.items()})
    want = {k: SHOTS[k] for k in opt.get('--shot', '').split(',') if k in SHOTS}
    if '--at' in opt: x, y = map(float, opt['--at'].split(',')[:2]); want.update({'%d_%d_eye' % (x, y): ((x - 190, y - 190, 64), 45, 14), '%d_%d_roof' % (x, y): ((x - 330, y - 330, 420), 45, 40), '%d_%d_air' % (x, y): ((x, y, 1300), 90, 89)})
    for n, (e, yaw, pit, *fov) in want.items(): S = scene(p, e[:2] if pit > 30 else (e[0] + 500 * math.cos(math.radians(yaw)), e[1] + 500 * math.sin(math.radians(yaw))), 1300, tex); g = GROUND + '/out/pics/seams_%s%s.jpg' % (n, opt.get('--tag', '')); S.shot(g, e, yaw, pit, fov[0] if fov else 90, text='seams: %s, eye %.0f %.0f %.0f' % (n, *e)); print(g)
    return p


if __name__ == '__main__': main(sys.argv[1:])
