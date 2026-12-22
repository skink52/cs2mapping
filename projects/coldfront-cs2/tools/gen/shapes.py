"""shapes.py: geometry for the mg_coldfront generator: plain numbers in, shapes (verts, faces, materials) or polygons out.
Nothing here knows the layout or writes to a map. Polygons are lists of (x, y), counter-clockwise, usually convex.
A shape goes to ctx.Ctx.mesh(). Checked offline by test/gen/test_shapes.py. AI-generated (Claude) for skink52."""
import math
import numpy as np
import primitives as P

EPS = 1e-6


# ---------------------------------------------------------------- polygons
def area(p):
    return 0.5 * sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p)))


def ccw(p):
    p = [(float(q[0]), float(q[1])) for q in p]
    return p if area(p) > 0 else p[::-1]


def centre(p):
    return sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p)


def rect(at, size, yaw=0.0):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); l, w = size[0] / 2.0, size[1] / 2.0
    return [(at[0] + c * a - s * b, at[1] + s * a + c * b) for a, b in ((-l, -w), (l, -w), (l, w), (-l, w))]


def strip(a, b, w, pad0=0.0, pad1=0.0):
    """rectangle round the segment a -> b, w wide, longer by pad0 / pad1 at its ends"""
    L = math.dist(a, b); ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L; m = (pad1 - pad0) / 2.0
    return rect(((a[0] + b[0]) / 2 + ux * m, (a[1] + b[1]) / 2 + uy * m), (L + pad0 + pad1, w), math.degrees(math.atan2(uy, ux)))


def ngon(at, r, n=16, a0=0.0):
    return [(at[0] + r * math.cos(a0 + 2 * math.pi * i / n), at[1] + r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def tidy(p, tol=0.02):
    out = []
    for q in p:
        if not out or math.dist(q, out[-1]) > tol: out.append(q)
    while len(out) > 1 and math.dist(out[0], out[-1]) <= tol: out.pop()
    return out


def clip(p, a, b, side=1):
    """the part of a convex polygon left (side 1) or right (side -1) of the line a -> b"""
    n = math.dist(a, b) or 1.0
    def d(q): return side * ((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])) / n
    out = []
    for i in range(len(p)):
        u, v = p[i - 1], p[i]; du, dv = d(u), d(v)
        if (du > EPS and dv < -EPS) or (du < -EPS and dv > EPS):
            t = du / (du - dv); out.append((u[0] + t * (v[0] - u[0]), u[1] + t * (v[1] - u[1])))
        if dv >= -EPS: out.append(v)
    return tidy(out)


def alive(p, least=0.25): return len(p) >= 3 and abs(area(p)) > least


def minus(p, hole):
    """convex polygon minus a convex counter-clockwise hole -> convex pieces"""
    out, cur = [], p
    for i in range(len(hole)):
        a, b = hole[i - 1], hole[i]; o = clip(cur, a, b, -1)
        if alive(o): out.append(o)
        cur = clip(cur, a, b, 1)
        if not alive(cur): return [p]                                  # they do not overlap
    return out


def minus_all(p, holes):
    ps = [p]
    for h in holes: ps = [q for r in ps for q in (minus(r, h) if touch(r, h) else [r])]
    return ps


def bounds(p):
    a = np.asarray(p, float); return a[:, 0].min(), a[:, 1].min(), a[:, 0].max(), a[:, 1].max()


def inside(x, y, p):
    r = False
    for i in range(len(p)):
        (x0, y0), (x1, y1) = p[i - 1], p[i]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0: r = not r
    return r


def edge_dist(x, y, p):
    """distance to the outline of a polygon"""
    best = 1e18
    for i in range(len(p)):
        (x0, y0), (x1, y1) = p[i - 1], p[i]; dx, dy = x1 - x0, y1 - y0; n = dx * dx + dy * dy
        t = 0.0 if n < EPS else min(1.0, max(0.0, ((x - x0) * dx + (y - y0) * dy) / n)); best = min(best, (x - x0 - t * dx) ** 2 + (y - y0 - t * dy) ** 2)
    return math.sqrt(best)


def dist(x, y, p): return 0.0 if inside(x, y, p) else edge_dist(x, y, p)


def _cross(a, b, c, d):
    def s(p, q, r): return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return s(a, b, c) * s(a, b, d) < -EPS and s(c, d, a) * s(c, d, b) < -EPS


def touch(p, q):
    """two polygons (any shape) overlap"""
    a, b = bounds(p), bounds(q)
    if a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]: return False
    if any(_cross(p[i - 1], p[i], q[j - 1], q[j]) for i in range(len(p)) for j in range(len(q))): return True
    return inside(*centre(p), q) or inside(*centre(q), p) or any(inside(x, y, q) for x, y in p) or any(inside(x, y, p) for x, y in q)


def convex(p):
    n = len(p); return all((p[i - 1][0] - p[i - 2][0]) * (p[i][1] - p[i - 1][1]) - (p[i - 1][1] - p[i - 2][1]) * (p[i][0] - p[i - 1][0]) > -EPS for i in range(n))


def convex_parts(p):
    """triangles of a concave polygon (create/geo.ear_clip), or the polygon itself when it is convex"""
    p = ccw(p)
    if convex(p): return [p]
    import geo
    return [ccw([p[i] for i in t]) for t in geo.ear_clip(p)]


def grow(p, d):
    """convex counter-clockwise polygon moved out by d (in: negative), mitred"""
    n = len(p); out = []
    for i in range(n):
        a, b, c = p[i - 1], p[i], p[(i + 1) % n]
        def nrm(u, v): L = math.dist(u, v); return (v[1] - u[1]) / L, -(v[0] - u[0]) / L
        n0, n1 = nrm(a, b), nrm(b, c); k = d / max(0.25, 1 + n0[0] * n1[0] + n0[1] * n1[1]); out.append((b[0] + (n0[0] + n1[0]) * k, b[1] + (n0[1] + n1[1]) * k))
    return out


# ---------------------------------------------------------------- lines
def cum(line):
    s = [0.0]
    for a, b in zip(line, line[1:]): s.append(s[-1] + math.dist(a[:2], b[:2]))
    return s


def at_s(line, s, q=None):
    q = q or cum(line); s = min(max(s, 0.0), q[-1])
    for i in range(len(line) - 1):
        if s <= q[i + 1] or i == len(line) - 2:
            t = 0.0 if q[i + 1] == q[i] else (s - q[i]) / (q[i + 1] - q[i]); a, b = line[i], line[i + 1]
            return a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])


def arc(line, p):
    """(arc length, distance) of the point of a line nearest to p"""
    best = (1e18, 0.0); q = cum(line)
    for i in range(len(line) - 1):
        a, b = line[i], line[i + 1]; L = q[i + 1] - q[i]
        if L < EPS: continue
        t = min(1.0, max(0.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / (L * L)))
        d = math.dist(p[:2], (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
        if d < best[0]: best = (d, q[i] + t * L)
    return best[1], best[0]


def spans(total, gaps):
    """what is left of 0..total after the gaps [(centre, width)]"""
    out = [(0.0, total)]
    for c, w in gaps: out = [r for a, b in out for r in ((a, min(b, c - w / 2)), (max(a, c + w / 2), b)) if r[1] - r[0] > 1.0]
    return out


def stations(line, s0, s1, step=128.0):
    """arc lengths from s0 to s1: every corner of the line, and never more than step apart"""
    q = cum(line); k = [s0] + [s for s in q if s0 + 4 < s < s1 - 4] + [s1]; out = [s0]
    for a, b in zip(k, k[1:]): n = max(1, math.ceil((b - a) / step - 1e-9)); out += [a + (b - a) * i / n for i in range(1, n + 1)]
    return out


def offsets(pts, half, half_r=None):
    """left and right points of an open line, mitred"""
    n = len(pts); L, R = [], []; half_r = half if half_r is None else half_r
    def u(a, b): d = math.dist(a, b); return (b[0] - a[0]) / d, (b[1] - a[1]) / d
    for i in range(n):
        d0 = u(pts[i - 1], pts[i]) if i else u(pts[0], pts[1]); d1 = u(pts[i], pts[i + 1]) if i < n - 1 else d0
        nx, ny = -(d0[1] + d1[1]), d0[0] + d1[0]; k = 2.0 / max(0.5, nx * nx + ny * ny); nx, ny = nx * k, ny * k
        L.append((pts[i][0] + nx * half, pts[i][1] + ny * half)); R.append((pts[i][0] - nx * half_r, pts[i][1] - ny * half_r))
    return L, R


# ---------------------------------------------------------------- solids
def prism(p, z0, z1, mat, top=None, bottom=None): return P.prism(p, z0, z1, mat, top=top, bottom=bottom)


def prisms(parts, z0, z1, mat, top=None, bottom=None): return P.merge(*[prism(p, z0, z1, mat, top, bottom) for p in parts])


def ribbon(pts, t, z0, z1, mat, top=None):
    """closed solid along a line, t wide; z0 / z1 = bottom and top at each point"""
    L, R = offsets(pts, t / 2.0); n = len(pts); v, f, m = [], [], []
    for i in range(n): v += [(*R[i], z0[i]), (*L[i], z0[i]), (*L[i], z1[i]), (*R[i], z1[i])]
    for i in range(n - 1):
        a, b = 4 * i, 4 * i + 4
        f += [[a, a + 1, b + 1, b], [a + 1, a + 2, b + 2, b + 1], [a + 2, a + 3, b + 3, b + 2], [a + 3, a, b, b + 3]]; m += [mat, mat, top or mat, mat]
    e = 4 * n - 4; f += [[0, 3, 2, 1], [e, e + 1, e + 2, e + 3]]; m += [mat, mat]
    return v, f, m


def ribbon_parts(pts, t):
    """plan of a ribbon, one quad for each stretch"""
    L, R = offsets(pts, t / 2.0); return [ccw([R[i], R[i + 1], L[i + 1], L[i]]) for i in range(len(pts) - 1)]


def wall(p0, p1, q0, q1, z0, z1, ops, mat):
    """wall from p0 to p1 (outer face) with inner corners q0, q1 and openings (centre along the wall, width, z low, z high).
    -> (shape, [(plan quad, z low, z high)]), the plan for ctx.solid()"""
    L = math.dist(p0, p1); ux, uy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L; t = abs((q0[0] - p0[0]) * uy - (q0[1] - p0[1]) * ux)
    sg = 1 if (q0[0] - p0[0]) * -uy + (q0[1] - p0[1]) * ux > 0 else -1; cuts = sorted({0.0, L} | {min(L, max(0.0, c + k * w / 2)) for c, w, _, _ in ops for k in (-1, 1)}); quads = []
    def Q(s): return q0 if s < EPS else q1 if s > L - EPS else (p0[0] + ux * s - uy * t * sg, p0[1] + uy * s + ux * t * sg)
    for a, b in zip(cuts, cuts[1:]):
        if b - a < 1.0: continue
        m = (a + b) / 2; zs = [(z0, z1)]
        for c, w, lo, hi in ops:
            if abs(m - c) < w / 2: zs = [r for u, v in zs for r in ((u, min(v, lo)), (max(u, hi), v)) if r[1] - r[0] > 0.5]
        plan = ccw([(p0[0] + ux * a, p0[1] + uy * a), (p0[0] + ux * b, p0[1] + uy * b), Q(b), Q(a)]); quads += [(plan, u, v) for u, v in zs]
    return (P.merge(*[prism(p, u, v, mat) for p, u, v in quads]) if quads else None), quads


def roof(p, z, kind, ridge, mat, gable=None):
    """solid roof on a rectangle: ridge along the long side, as tools/layout_core.roof_rise measures it. None for a flat roof"""
    if kind in ('flat', 'none') or len(p) != 4: return None
    p = ccw(p)
    if math.dist(p[0], p[1]) < math.dist(p[1], p[2]): p = p[1:] + p[:1]
    a, b, c, d = p; m0 = ((a[0] + d[0]) / 2, (a[1] + d[1]) / 2); m1 = ((b[0] + c[0]) / 2, (b[1] + c[1]) / 2); L, w = math.dist(a, b), math.dist(b, c) / 2
    if kind == 'hip': k = min(w, L / 2 - 1) / L; m0, m1 = [(m0[0] + (m1[0] - m0[0]) * t, m0[1] + (m1[1] - m0[1]) * t) for t in (k, 1 - k)]
    v = [(*q, z) for q in p] + [(*m0, z + ridge), (*m1, z + ridge)]; g = gable or mat
    return v, [[3, 2, 1, 0], [0, 1, 5, 4], [2, 3, 4, 5], [1, 2, 5], [3, 0, 4]], [mat, mat, mat, g, g]


def stair(low, high, w, z0, z1, mat, steps=None, foot=None):
    """straight stair from the low end to the high end (centre line, plan); foot = z of its underside"""
    L = math.dist(low, high); n = steps or max(1, round((z1 - z0) / 12.0)); foot = z0 - 8 if foot is None else foot; run = L / n; h = (z1 - z0) / n
    prof = [(0.0, foot)] + [q for i in range(n) for q in ((run * i, z0 + h * (i + 1)), (run * (i + 1), z0 + h * (i + 1)))] + [(L, foot)]
    s = P._profile_solid(prof if P._area2(prof) > 0 else prof[::-1], 0, (-w / 2, w / 2), mat)
    return P.translate(P.rotate_z(s, math.degrees(math.atan2(high[1] - low[1], high[0] - low[0]))), (low[0], low[1], 0))


def turn_stair(at, size, yaw, z0, z1, mat, steps=12, first=0.0):
    """winding or two-flight stair in a rectangle, as solid sectors round its middle: step i covers one sector, all of them one full turn"""
    box, out = rect(at, size, yaw), []; a0 = math.radians(yaw + first)
    for i in range(steps):
        a, b = a0 + 2 * math.pi * i / steps, a0 + 2 * math.pi * (i + 1) / steps; q = [(at[0] + 4000 * math.cos(x), at[1] + 4000 * math.sin(x)) for x in (a, b)]
        s = clip(clip(ccw(box), at, q[0], 1), at, q[1], -1)
        if alive(s): out.append((ccw(s), z0 + (z1 - z0) * (i + 1) / steps))
    return P.merge(*[prism(s, z0, t, mat) for s, t in out]), out


def cone(at, r, z0, z1, n, mat, benches=0):
    """cone, or a stepped heap with benches flat rings"""
    rings = [(r, z0)]
    for i in range(1, benches + 1): t = i / (benches + 1); rings += [(r * (1 - t) + r * 0.035, z0 + (z1 - z0) * t), (r * (1 - t) - r * 0.01, z0 + (z1 - z0) * t + 1)]
    v = [(*q, z) for rr, z in rings for q in ngon(at, rr, n)] + [(at[0], at[1], z1)]; f = [list(range(n - 1, -1, -1))]
    for k in range(len(rings) - 1): f += [[k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i] for i in range(n)]
    k = (len(rings) - 1) * n; f += [[k + i, k + (i + 1) % n, len(v) - 1] for i in range(n)]
    return v, f, [mat] * len(f)


# ---------------------------------------------------------------- open sheets
def sheet(X, Y, Z, matfn, holes=(), skip=None, flip=False):
    """open sheet over a grid (X, Y, Z as (nx + 1, ny + 1) arrays) with convex holes cut out exactly: cells a hole crosses are split into convex
    pieces whose corners lie on the cell's own surface, so the sheet stays tight. skip(cell polygon) -> True leaves a cell out.
    matfn(x, y) -> material of a cell. flip = seen from below. -> (verts, faces, mats)"""
    hb = [(h, bounds(h)) for h in holes]; ids, v, f, m = {}, [], [], []
    def vid(x, y, z):
        k = (round(x, 3), round(y, 3), round(z, 2))
        if k not in ids: ids[k] = len(v); v.append((round(x, 5), round(y, 5), round(z, 5)))
        return ids[k]
    for i in range(X.shape[0] - 1):
        for j in range(X.shape[1] - 1):
            x0, y0, x1, y1 = float(X[i, j]), float(Y[i, j]), float(X[i + 1, j + 1]), float(Y[i + 1, j + 1]); cell = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            if skip is not None and skip(cell): continue
            z = [float(Z[i, j]), float(Z[i + 1, j]), float(Z[i + 1, j + 1]), float(Z[i, j + 1])]; near = [h for h, b in hb if b[0] < x1 and b[2] > x0 and b[1] < y1 and b[3] > y0 and touch(cell, h)]
            mat = matfn((x0 + x1) / 2, (y0 + y1) / 2)
            if not near: loops = [[vid(*c, zz) for c, zz in zip(cell, z)]]
            else:
                def zz(q): a, b = (q[0] - x0) / (x1 - x0), (q[1] - y0) / (y1 - y0); return z[0] * (1 - a) * (1 - b) + z[1] * a * (1 - b) + z[2] * a * b + z[3] * (1 - a) * b
                loops = []
                for p in minus_all(cell, near):
                    k = [vid(*q, zz(q)) for q in p]; k = [a for n, a in enumerate(k) if a != k[n - 1]]
                    if len(k) >= 3 and len(set(k)) == len(k): loops.append(k)
            for k in loops: f.append(k[::-1] if flip else k); m.append(mat)
    return v, f, m
