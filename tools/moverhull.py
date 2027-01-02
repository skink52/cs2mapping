"""Mesh -> convex pieces, for tools/scriptmover.py (true slopes, holes, arches and rotated blocks in scripted movers). Geometry only, no map
access, standard library only.

  pieces(polys, cap=64) -> Result(kind, pieces, note, warn)
    polys: the mesh's faces, each a list of (x, y, z) corners wound counter-clockwise seen from outside (concave faces and faces with a
           bridge edge to a hole are fine; so is a mesh of several separate solids).
    pieces: [Piece(corners, box)]: corners of a convex solid; box = it is an axis-aligned box (corners = (mins, maxs)).
    kind: 'convex'    closed and convex: one piece per solid                      'decomposed'  closed, not convex: exact convex pieces
          'open hull' faces are missing, the ones left all lie on the convex hull  'coarse'     over `cap` pieces: neighbours fused
          'hull'      too complex or inconsistent to cut up: its convex hull       'bounds'     open and not convex, or flat: bounding box
    note: what happened, for a log line; warn: the pieces differ from the drawn mesh, tell the user.

How a closed non-convex mesh is cut (a solid-leaf BSP): start from the mesh's bounding box, clipped by every face plane the whole mesh lies
behind; then split the cell by the plane of a face that still runs through it, until no face does. Such a cell is wholly solid or wholly
empty, and the winding number of the mesh around a point in it says which. Planes that cut a finished cell off (nothing left on one side)
are used first, axis-aligned ones before slopes: a convex hole with n sides through a slab comes out as n pieces, the fewest possible.
Then neighbours whose union is convex are merged. The signed volume of all cells must match the mesh's volume, or the cut is not used.
Tolerances are for float32 vertices (0.001 u of noise far from the origin) and for script-side rounding to 3 decimals.
"""
import collections, heapq, math

WELD = 0.01            # vertices this close are one
FLAT = 0.02            # a face this far out of its plane is still flat; two faces this close to one plane share it; "behind a plane"
CLIP = 1e-4            # cell clipping
THIN = 0.05            # a cell thinner than this is a sliver (dropped)
VOL_TOL = 0.005        # volume mismatch (part of the mesh's volume) that rejects a decomposition
MAX_VERTS = 96         # corners of one piece (the script tries every triple at load: 96 take 0.2 s, 128 twice that)
MAX_RAW = 300          # more pieces than this before fusing: use the hull
BUDGET = 3000000       # face / plane tests in one mesh before it is called too complex

Piece = collections.namedtuple('Piece', 'corners box')
Result = collections.namedtuple('Result', 'kind pieces note warn')


class TooComplex(Exception): pass


def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def norm(a): return math.sqrt(dot(a, a))
def lerp(a, b, t): return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)
def mean(pts): return tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))
def bounds(pts): return tuple(min(p[k] for p in pts) for k in range(3)), tuple(max(p[k] for p in pts) for k in range(3))


def newell(pts):
    """twice the area vector of a polygon (concave too); taken about its first corner, so far-off coordinates keep their precision"""
    o = pts[0]; n = (0.0, 0.0, 0.0)
    for i in range(1, len(pts) - 1):
        c = cross(sub(pts[i], o), sub(pts[i + 1], o)); n = (n[0] + c[0], n[1] + c[1], n[2] + c[2])
    return n


def poly_volume(polys):
    """signed volume inside closed polygons (outward faces: positive)"""
    if not polys: return 0.0
    o = polys[0][0]; v = 0.0
    for p in polys:
        a = sub(p[0], o)
        for i in range(1, len(p) - 1): v += dot(a, cross(sub(p[i], o), sub(p[i + 1], o)))
    return v / 6.0


# ------------------------------------------------------------------------------------------------ mesh clean-up
class _Welder:
    def __init__(s): s.pts = []; s.grid = {}
    def add(s, p):
        c = tuple(math.floor(x / WELD) for x in p)
        for dx in (0, -1, 1):
            for dy in (0, -1, 1):
                for dz in (0, -1, 1):
                    for i in s.grid.get((c[0] + dx, c[1] + dy, c[2] + dz), ()):
                        if math.dist(s.pts[i], p) <= WELD: return i
        s.grid.setdefault(c, []).append(len(s.pts)); s.pts.append(tuple(map(float, p)))
        return len(s.pts) - 1


def _weld(polys):
    """-> (points, loops of point numbers); corners welded together are dropped, and faces with no area"""
    w = _Welder(); faces = []
    for p in polys:
        ids = [w.add(q) for q in p]
        ids = [v for i, v in enumerate(ids) if v != ids[i - 1]]
        if len(ids) >= 3 and norm(newell([w.pts[i] for i in ids])) > 1e-6: faces.append(ids)
    return w.pts, faces


def _open_edges(faces):
    """directed edges with no partner running the other way (Counter)"""
    c = collections.Counter()
    for f in faces:
        for i in range(len(f)): c[(f[i - 1], f[i])] += 1
    return collections.Counter({e: n - c.get((e[1], e[0]), 0) for e, n in c.items() if n > c.get((e[1], e[0]), 0)})


def _fix_tjunctions(pts, faces):
    """put vertices that lie on an unpaired edge into that edge (one face's corner halfway along another's side is closed all the same)"""
    op = _open_edges(faces)
    if not op: return faces, op
    vs = sorted({v for e in op for v in e}); extra = {}
    for a, b in op:
        A, B = pts[a], pts[b]; d = sub(B, A); L = norm(d); on = []
        for v in vs:
            if v in (a, b): continue
            t = dot(sub(pts[v], A), d) / (L * L)
            if 0 < t < 1 and math.dist(pts[v], lerp(A, B, t)) <= WELD: on.append((t, v))
        if on: extra[(a, b)] = [v for _, v in sorted(on)]
    if not extra: return faces, op
    out = []
    for f in faces:
        g = []
        for i in range(len(f)): g += extra.get((f[i - 1], f[i]), []) + [f[i]]
        out.append(g)
    return out, _open_edges(out)


def _components(faces):
    par = {}
    def find(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for f in faces:
        for v in f: par.setdefault(v, v)
        for v in f[1:]: par[find(f[0])] = find(v)
    comp = {}
    for f in faces: comp.setdefault(find(f[0]), []).append(f)
    return list(comp.values())


def _plane(pts):
    """best plane of a flat polygon -> (n, d, how far a corner is off it); snapped to an axis when every corner agrees"""
    for k in range(3):
        c = sum(p[k] for p in pts) / len(pts)
        if all(abs(p[k] - c) <= WELD for p in pts):
            s = newell(pts)[k]
            if abs(s) > 1e-9:
                n = [0.0, 0.0, 0.0]; n[k] = 1.0 if s > 0 else -1.0
                return tuple(n), c * n[k], max(abs(p[k] - c) for p in pts)
    n = newell(pts); L = norm(n) or 1.0; n = (n[0] / L, n[1] / L, n[2] / L); d = dot(n, mean(pts))
    return n, d, max(abs(dot(n, p) - d) for p in pts)


def _triangulate(pts):
    """a face that isn't flat -> triangles. A quad is folded outward (keeps a convex mesh convex); others by ear clipping"""
    n = newell(pts)
    if len(pts) == 4:
        a, b, c, d = pts
        both = []
        for t1, t2, p in (((a, b, c), (a, c, d), d), ((b, c, d), (b, d, a), a)):
            n1, n2 = newell(t1), newell(t2)
            both.append((dot(n1, n) > 0 and dot(n2, n) > 0, dot(n1, sub(p, t1[0])) <= 0, [t1, t2]))
        return max(both, key=lambda x: x[:2])[2]
    ids = list(range(len(pts))); out = []
    while len(ids) > 3:
        best = None
        for i in range(len(ids)):
            a, b, c = pts[ids[i - 1]], pts[ids[i]], pts[ids[(i + 1) % len(ids)]]
            m = cross(sub(b, a), sub(c, a)); A = dot(m, n)
            if A <= 0: continue
            if any(all(dot(cross(sub(v, u), sub(pts[j], u)), n) > 0 for u, v in ((a, b), (b, c), (c, a)))
                   for j in ids if pts[j] not in (a, b, c)): continue
            q = norm(m) / (max(math.dist(a, b), math.dist(b, c), math.dist(c, a)) ** 2)     # the fattest ear
            if best is None or q > best[0]: best = (q, i, (a, b, c))
        if best is None: break
        out.append(best[2]); ids.pop(best[1])
    if len(ids) > 3: return [(pts[0], pts[i], pts[i + 1]) for i in range(1, len(pts) - 1)]      # self-crossing outline: a plain fan
    return out + [tuple(pts[i] for i in ids)]


# ------------------------------------------------------------------------------------------------ convex hull
def hull(points, eps=2e-3):
    """convex hull -> (corners, triangles as outward point triples), or None if the points are flat. Points within eps of a face, along an
    edge or inside a face are not corners. Quickhull: the farthest point first, so the big shape is settled before the noise"""
    w = _Welder()
    for p in points: w.add(p)
    P = w.pts; n = len(P)
    if n < 4: return None
    ext = sorted({f(range(n), key=lambda i: P[i][k]) for f in (min, max) for k in range(3)})
    a, b = max(((i, j) for i in ext for j in ext if i < j), key=lambda e: math.dist(P[e[0]], P[e[1]]))
    ab = sub(P[b], P[a])
    c = max(range(n), key=lambda i: norm(cross(ab, sub(P[i], P[a]))))
    m = cross(ab, sub(P[c], P[a])); L = norm(m)
    if L < 1e-6: return None
    d = max(range(n), key=lambda i: abs(dot(m, sub(P[i], P[a]))))
    h = dot(m, sub(P[d], P[a])) / L
    if abs(h) < THIN: return None
    if h > 0: b, c = c, b
    F = {}; E = {}; nxt = [0]              # face number -> [ids, normal, d, points outside it]; directed edge -> face number
    def add(i, j, k):
        q = cross(sub(P[j], P[i]), sub(P[k], P[i])); l = norm(q)
        if l < 1e-12: raise ArithmeticError
        q = (q[0] / l, q[1] / l, q[2] / l); f = nxt[0]; nxt[0] += 1
        F[f] = [(i, j, k), q, dot(q, P[i]), []]
        for e in ((i, j), (j, k), (k, i)): E[e] = f
        return f
    def give(ids, faces):
        for v in ids:
            best = max(faces, key=lambda f: dot(F[f][1], P[v]) - F[f][2])
            if dot(F[best][1], P[v]) - F[best][2] > eps: F[best][3].append(v)
    try:
        first = [add(a, b, c), add(a, d, b), add(b, d, c), add(c, d, a)]
        give([i for i in range(n) if i not in (a, b, c, d)], first)
        todo = list(first)
        while todo:
            f = todo.pop()
            if f not in F or not F[f][3]: continue
            v = max(F[f][3], key=lambda i: dot(F[f][1], P[i]) - F[f][2])
            seen = {f}; stack = [f]; rim = []
            while stack:
                i, j, k = F[stack.pop()][0]
                for e in ((i, j), (j, k), (k, i)):
                    g = E[(e[1], e[0])]
                    if g in seen: continue
                    if dot(F[g][1], P[v]) - F[g][2] > eps: seen.add(g); stack.append(g)
                    else: rim.append(e)
            rim = [e for e in rim if E[(e[1], e[0])] not in seen]
            left = sorted({i for g in seen for i in F[g][3] if i != v})
            for g in seen: del F[g]
            new = [add(e[0], e[1], v) for e in rim]
            give(left, new); todo += new
        tris = [f[0] for f in F.values()]
        if any((e[1], e[0]) not in E or E[(e[1], e[0])] not in F for t in tris for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))): return None
    except (ArithmeticError, KeyError, ValueError):
        return None
    at = {}
    for t, q, _, _ in F.values():
        if norm(newell([P[i] for i in t])) / max(math.dist(P[t[i]], P[t[i - 1]]) for i in range(3)) < WELD: continue     # a needle: no usable normal
        for i in t:
            ns = at.setdefault(i, [])
            if not any(dot(q, x) > 1 - 1e-5 for x in ns): ns.append(q)
    corners = [P[i] for i in sorted(at) if any(abs(dot(x, cross(y, z))) > 1e-5 for ix, x in enumerate(at[i]) for iy, y in enumerate(at[i][:ix])
                                               for z in at[i][:iy])]
    if len(corners) < 4: return None
    return corners, [tuple(P[i] for i in t) for t in tris]


def _limit_corners(corners):
    """at most MAX_VERTS corners: the farthest ones in evenly spread directions (a hair smaller than the real shape)"""
    if len(corners) <= MAX_VERTS: return corners, False
    keep = set(); g = math.pi * (3 - math.sqrt(5)); c = mean(corners)
    for i in range(MAX_VERTS):
        z = 1 - 2 * (i + 0.5) / MAX_VERTS; s = math.sqrt(1 - z * z); d = (s * math.cos(g * i), s * math.sin(g * i), z)
        keep.add(max(range(len(corners)), key=lambda k: dot(sub(corners[k], c), d)))
    return [corners[i] for i in sorted(keep)], True


def as_piece(corners, tol=FLAT):
    """corners of a convex solid -> Piece; an axis-aligned box is recognised"""
    lo, hi = bounds(corners)
    if len(corners) == 8 and all(min(abs(p[k] - lo[k]), abs(p[k] - hi[k])) <= tol for p in corners for k in range(3)):
        return Piece((lo, hi), True)
    return Piece(tuple(corners), False)


# ------------------------------------------------------------------------------------------------ convex cells
# a cell is [(plane number, side, corners)]: its faces; the inside is side * (n.p - d) <= 0
def _order(pts, n):
    """points of a convex polygon in a plane, sorted into a ring"""
    out = []
    for p in pts:
        if all(math.dist(p, q) > 1e-5 for q in out): out.append(p)
    if len(out) < 3: return None
    c = mean(out); u = max((sub(p, c) for p in out), key=norm); L = norm(u)
    if L < 1e-6: return None
    u = (u[0] / L, u[1] / L, u[2] / L); v = cross(n, u)
    return sorted(out, key=lambda p: math.atan2(dot(sub(p, c), v), dot(sub(p, c), u)))


def _clip(cell, n, d, side, pid):
    """the part of a cell on the inner side of a plane; None if nothing is left"""
    if side < 0: n = (-n[0], -n[1], -n[2]); d = -d
    D = [[dot(n, p) - d for p in f[2]] for f in cell]
    if max(map(max, D)) <= CLIP: return cell
    if min(map(min, D)) >= -CLIP: return None
    out = []; cut = []
    for (k, s, pts), ds in zip(cell, D):
        ring = []
        for i in range(len(pts)):
            a, b, da, db = pts[i - 1], pts[i], ds[i - 1], ds[i]
            if (da > CLIP and db < -CLIP) or (da < -CLIP and db > CLIP):
                q = lerp(a, b, da / (da - db)) if a < b else lerp(b, a, db / (db - da)); ring.append(q); cut.append(q)
            if db <= CLIP: ring.append(b)
            if abs(db) <= CLIP: cut.append(b)
        if len(ring) >= 3 and norm(newell(ring)) > 1e-9: out.append((k, s, ring))
    cap = _order(cut, n)
    if cap: out.append((pid, side, cap))
    return out if len(out) >= 4 else None


def _cell_volume(cell):
    c = mean([p for f in cell for p in f[2]])
    return sum(abs(dot(sub(f[2][0], c), cross(sub(f[2][i], c), sub(f[2][i + 1], c)))) for f in cell for i in range(1, len(f[2]) - 1)) / 6.0


def _thin(cell, planes):
    pts = [p for f in cell for p in f[2]]
    return any(max(abs(dot(planes[k][0], p) - planes[k][1]) for p in pts) < THIN for k, _, _ in cell)


def _box_cell(lo, hi, ids):
    c = [[(lo, hi)[(i >> k) & 1][k] for k in range(3)] for i in range(8)]; c = [tuple(p) for p in c]
    return [(ids[0], c, (0, 4, 6, 2)), (ids[1], c, (1, 3, 7, 5)), (ids[2], c, (0, 1, 5, 4)), (ids[3], c, (2, 6, 7, 3)),
            (ids[4], c, (0, 2, 3, 1)), (ids[5], c, (4, 5, 7, 6))]


def _winding(p, tris):
    """how many times closed outward triangles go round p (1 inside, 0 outside): the sum of their solid angles"""
    t = 0.0
    for a, b, c in tris:
        a, b, c = sub(a, p), sub(b, p), sub(c, p); la, lb, lc = norm(a), norm(b), norm(c)
        t += math.atan2(dot(a, cross(b, c)), la * lb * lc + dot(a, b) * lc + dot(b, c) * la + dot(c, a) * lb)
    return t / (2 * math.pi)


def _split_poly(pts, n, d):
    """(behind, in front) parts of a polygon"""
    lo, hi = [], []
    for i in range(len(pts)):
        a, b = pts[i - 1], pts[i]; da, db = dot(n, a) - d, dot(n, b) - d
        if (da > FLAT and db < -FLAT) or (da < -FLAT and db > FLAT):
            q = lerp(a, b, da / (da - db)) if a < b else lerp(b, a, db / (db - da)); lo.append(q); hi.append(q)
        if db <= FLAT: lo.append(b)
        if db >= -FLAT: hi.append(b)
    return lo, hi


def _matters(pts):
    """a face fragment with some width (what is left along a cut line has none)"""
    if len(pts) < 3: return False
    A = norm(newell(pts)); lo, hi = bounds(pts)
    return A > 0.005 and A / max(math.dist(lo, hi), 1e-9) > 0.01


def _decompose(polys, vol):
    """closed flat polygons (volume vol > 0) -> convex cells, as corner lists, whose union is the solid. Raises TooComplex / ArithmeticError"""
    planes = []; frags = []
    def number(pts, n, d):
        for k, (m, e) in enumerate(planes):
            c = dot(m, n)
            if abs(c) > 0.999 and all(abs(dot(m, p) - e) <= FLAT for p in pts): return k
        planes.append((n, d)); return len(planes) - 1
    for p in sorted(polys, key=lambda p: -round(norm(newell(p)), 3)):         # big faces set the planes, small ones join them
        n, d, _ = _plane(p); frags.append((number(p, n, d), p))
        if len(planes) > 600: raise TooComplex('%d faces on over 600 planes' % len(polys))
    pts = sorted({q for p in polys for q in p}); lo, hi = bounds(pts)
    cell = []
    for i, (_, c, ring) in enumerate(_box_cell(lo, hi, range(6))):
        k = i // 2; n = [0.0] * 3; n[k] = 1.0; w = (lo, hi)[i % 2][k]; ring = [c[j] for j in ring]
        pid = number(ring, tuple(n), w); s = 1 if i % 2 else -1
        cell.append((pid, s if planes[pid][0][k] > 0 else -s, ring))
    for k in range(len(planes)):                                              # planes the whole mesh is on one side of: the front is empty
        n, d = planes[k]; ds = [dot(n, p) - d for p in pts]
        for s in (1, -1):
            if max(s * x for x in ds) <= FLAT and cell:
                cell = _clip(cell, n, d, s, k); frags = [f for f in frags if f[0] != k]
    if not cell: raise ArithmeticError('nothing left inside its own faces')
    tris = [(p[0], p[i], p[i + 1]) for p in polys for i in range(1, len(p) - 1)]
    work = 0; signed = 0.0; solid = []; stack = [(cell, frags)]
    while stack:
        cell, frags = stack.pop()
        if _thin(cell, planes): continue
        if not frags:
            w = _winding(mean([p for f in cell for p in f[2]]), tris); r = round(w); work += len(tris)
            if abs(w - r) > 0.1: raise ArithmeticError('its faces do not close')
            v = _cell_volume(cell); signed += r * v
            if r: solid.append(cell)
            if len(solid) > MAX_RAW * 2: raise TooComplex('over %d pieces' % (MAX_RAW * 2))
            continue
        area = collections.Counter()
        for k, p in frags: area[k] += norm(newell(p))
        cand = sorted(area, key=lambda k: (-round(area[k], 3), k))[:32]; best = None
        for k in cand:
            n, d = planes[k]; split = nf = nb = 0
            for j, p in frags:
                if j == k: continue
                ds = [dot(n, q) - d for q in p]; f = max(ds) > FLAT; b = min(ds) < -FLAT
                split += f and b; nf += f; nb += b
            score = (split - (0 if nf and nb else 3), max(abs(x) for x in n) < 1, -round(area[k], 3), k)
            if best is None or score < best: best = score
        work += len(cand) * len(frags)
        if work > BUDGET: raise TooComplex('%d faces' % len(polys))
        k = best[3]; n, d = planes[k]; back, front = [], []
        for j, p in frags:
            if j == k: continue
            b, f = _split_poly(p, n, d)
            if _matters(b): back.append((j, b))
            if _matters(f): front.append((j, f))
        for s, fr in ((-1, front), (1, back)):
            c = _clip(cell, n, d, s, k)
            if c: stack.append((c, fr))
    if abs(signed - vol) > VOL_TOL * vol + 0.01: raise ArithmeticError('its pieces hold %.1f cubic units, the mesh %.1f' % (signed, vol))
    return [[p for f in c for p in f[2]] for c in _merge(solid, planes)]


def _merge(cells, planes):
    """join cells that share a plane, one on each side, and whose union is convex: every other plane of each has the other cell behind it"""
    info = [(c, bounds([p for f in c for p in f[2]]), _cell_volume(c)) for c in cells]
    def join(A, B):
        (a, (alo, ahi), va), (b, (blo, bhi), vb) = A, B
        if any(alo[k] > bhi[k] + WELD or blo[k] > ahi[k] + WELD for k in range(3)): return None
        shared = {k for k, s, _ in a} & {k for k, s, _ in b if (k, -s) in {(x, y) for x, y, _ in a}}
        if not shared: return None
        pa, pb = [p for f in a for p in f[2]], [p for f in b for p in f[2]]
        for sk in sorted(shared):
            keep = {}
            for own, other in ((a, pb), (b, pa)):
                for k, s, _ in own:
                    if k == sk: continue
                    n, d = planes[k]
                    if any(s * (dot(n, p) - d) > WELD for p in other): break
                    keep[(k, s)] = 1
                else: continue
                break
            else:
                lo = tuple(min(x, y) - 1 for x, y in zip(alo, blo)); hi = tuple(max(x, y) + 1 for x, y in zip(ahi, bhi))
                c = [(-1, 1, [cc[j] for j in ring]) for _, cc, ring in _box_cell(lo, hi, range(6))]
                for k, s in keep:
                    c = _clip(c, planes[k][0], planes[k][1], s, k)
                    if not c: break
                if not c or any(f[0] == -1 for f in c): continue
                v = _cell_volume(c)
                if abs(v - va - vb) > 1e-3 * v + 0.01: continue
                return c, bounds([p for f in c for p in f[2]]), v
        return None
    changed = True
    while changed:
        changed = False; i = 0
        while i < len(info):
            j = i + 1
            while j < len(info):
                m = join(info[i], info[j])
                if m: info[i] = m; info.pop(j); changed = True; j = i + 1
                else: j += 1
            i += 1
    return [c for c, _, _ in info]


def _coarsen(sets, cap):
    """fuse corner sets into the hull of two neighbours, the pair that adds the least volume first, until there are `cap`"""
    live = {}
    def entry(pts):
        h = hull(pts)
        return h and (h[0], poly_volume(h[1]), bounds(h[0]))
    for i, s in enumerate(sets):
        e = entry(s)
        if e: live[i] = e
    heap = []; nid = len(sets)
    def push(i, j, near):
        A, B = live[i], live[j]
        if near and any(A[2][0][k] > B[2][1][k] + 1 or B[2][0][k] > A[2][1][k] + 1 for k in range(3)): return
        e = entry(A[0] + B[0])
        if e: heapq.heappush(heap, (round(e[1] - A[1] - B[1], 3), i, j, e))
    ids = sorted(live)
    for x, i in enumerate(ids):
        for j in ids[:x]: push(j, i, True)
    while len(live) > cap:
        if not heap:
            ids = sorted(live)
            for x, i in enumerate(ids):
                for j in ids[:x]: push(j, i, False)
            if not heap: raise ArithmeticError('could not be simplified')
        _, i, j, e = heapq.heappop(heap)
        if i not in live or j not in live: continue
        del live[i], live[j]
        others = sorted(live); live[nid] = e
        for k in others: push(k, nid, True)
        nid += 1
    return [live[i][0] for i in sorted(live)]


# ------------------------------------------------------------------------------------------------ the entry point
def _finish(sets):
    out = []; cut = False
    for s in sets:
        h = hull(s)
        if h is None: continue
        c, short = _limit_corners(h[0]); cut |= short; out.append(as_piece(c))
    return sorted(out, key=lambda p: tuple(round(x, 2) for b in bounds(p.corners) for x in b)), cut


def _bounds(pts, note): return Result('bounds', [Piece(bounds(pts), True)], note + ': its bounding box is used', True)


def pieces(polys, cap=64):
    allp = [tuple(map(float, q)) for p in polys for q in p]
    if not allp: return Result('bounds', [], 'no faces', True)
    pts, faces = _weld(polys)
    if not faces: return _bounds(allp, 'no faces with an area')
    faces, op = _fix_tjunctions(pts, faces)
    H = hull(pts)
    if H is None: return _bounds(allp, 'flat')
    def one_hull(kind, note, warn):
        p, cut = _finish([pts])
        if not p: return _bounds(allp, note)
        return Result(kind, p, note + ('; over %d corners, simplified' % MAX_VERTS if cut else ''), warn or cut)

    if op:                                                                    # faces are missing
        area = {}
        for f in faces:
            q = [pts[i] for i in f]; n, d, off = _plane(q); ds = [dot(n, p) - d for p in H[0]]
            if off > FLAT or (max(ds) > FLAT and min(ds) < -FLAT):
                return _bounds(allp, 'open (%d unpaired edges) and not convex' % sum(op.values()))
            for k in area:
                if abs(dot(k[0], n)) > 0.999 and all(abs(dot(k[0], p) - k[1]) <= FLAT for p in q): area[k] += norm(newell(q)); break
            else: area[(n, d)] = norm(newell(q))
        part = 0
        for (n, d), a in area.items():
            full = sum(norm(newell(t)) for t in H[1] if all(abs(dot(n, p) - d) <= FLAT for p in t))
            part += a < 0.98 * full
        if part: return one_hull('open hull', 'open, %d of its flat sides only partly there: its convex hull is used, which closes any hole' % part, True)
        return one_hull('open hull', 'open (faces missing), convex: its hull is used', False)

    comps = []
    for c in _components(faces):
        P = [[pts[i] for i in f] for f in c]; comps.append([P, poly_volume(P), bounds([q for p in P for q in p])])
    if all(v <= 0 for _, v, _ in comps): comps = [[[p[::-1] for p in P], -v, b] for P, v, b in comps]        # the whole mesh is inside out
    joint = False
    for c in comps:
        if c[1] >= 0: continue
        if any(o[1] > 0 and all(o[2][0][k] <= c[2][0][k] and o[2][1][k] >= c[2][1][k] for k in range(3)) for o in comps): joint = True    # a cavity
        else: c[0] = [p[::-1] for p in c[0]]; c[1] = -c[1]
    if joint: comps = [[[p for c in comps for p in c[0]], sum(c[1] for c in comps), None]]
    comps = [c for c in comps if c[1] > 1e-3]
    if not comps: return _bounds(allp, 'no volume')

    sets = []; convex = True
    try:
        for P, vol, _ in comps:
            flat = []
            for p in P:
                if len(p) > 3 and _plane(p)[2] > FLAT: flat += _triangulate(p)
                else: flat.append(p)
            vol = poly_volume(flat); q = sorted({x for p in flat for x in p})
            if all(dot(n, x) - d <= FLAT for n, d, _ in map(_plane, flat) for x in q): sets.append(q); continue
            convex = False; sets += _decompose(flat, vol)
        if len(sets) > MAX_RAW: raise TooComplex('%d pieces' % len(sets))
        if len(sets) > cap:
            n = len(sets); p, _ = _finish(_coarsen(sets, cap))
            return Result('coarse', p, '%d pieces needed, over the limit of %d: neighbours fused, so its hollows are a little smaller' % (n, cap), True)
    except (TooComplex, ArithmeticError) as e:
        return one_hull('hull', 'can\'t be cut into convex pieces (%s): its convex hull is used, which closes any hole' % e, True)
    p, cut = _finish(sets)
    if not p: return _bounds(allp, 'thinner than %g' % THIN)
    return Result('convex' if convex else 'decomposed', p, 'a piece has over %d corners, simplified' % MAX_VERTS if cut else '', cut)
