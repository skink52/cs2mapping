"""Hard-surface modelling kit for the mortars, field gun and ammunition (p_mortars, p_fieldgun, p_ammo): bevelled extrusions, turned parts, pipes, sweeps,
perforated jackets, fasteners, tyres, cartridge belts, area-weighted normals, and LODs that share one chart layout.

A model is a function build(k) that calls the Kit; it runs once per LOD. Every call registers the same charts at every LOD (build_prop
packs the atlas from LOD0's chart list and indexes it from the other LODs, so a LOD that skips a part must still list its charts), but a
higher LOD gets fewer sides, simplified profiles, no bevels, and loses parts smaller than Kit.DROP[lod].

Units: game units, +x forward, +y left, +z up. Profiles are plain (x, r) or 2D polygon lists, so each dimension can be read and changed.
numpy only. Copy of mg_monsoon's mv_gunkit.py (branch cloud/models-guns-artillery). AI-generated (Claude) for skink52, 22 Dec 2026.
"""
import numpy as np
import geo

TOL = (0.0, 0.10, 0.32, 0.9)          # profile simplification per LOD (u)
CHART = 100.0                         # longest chart side round a rim or a turned part (u)
SIDE = (1.0, 0.62, 0.40, 0.26)        # share of a round part's sides per LOD
AXES = {'x': np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float),    # columns: images of the section axes a, b and the extrusion axis c
        'y': np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]], float),    # a = x, b = z, c = y (left-handed: faces are flipped)
        'z': np.eye(3)}


class Piece:
    def __init__(s):
        s.V = []; s.T = []; s.F = []; s.C = []; s.A = []; s.B = []; s.charts = []; s.n = 0

    def chart(s, w, h, mat, **kw):
        s.charts.append(dict(w=max(float(w), 0.02), h=max(float(h), 0.02), mat=mat, **kw)); return len(s.charts) - 1

    def put(s, V, T, F, c, sa=50.0, row=-1):
        F = np.asarray(F, np.int64).reshape(-1, 3)
        s.V.append(np.asarray(V, float).reshape(-1, 3)); s.T.append(np.asarray(T, float).reshape(-1, 2)); s.F.append(F + s.n)
        s.C.append(np.full(len(F), c)); s.A.append(np.full(len(F), float(sa))); s.B.append(np.broadcast_to(np.asarray(row, float), (len(F),))); s.n += len(s.V[-1])

    def done(s):
        if s.F:
            s.V, s.T, s.F, s.C, s.A, s.B = np.vstack(s.V), np.vstack(s.T), np.vstack(s.F), np.concatenate(s.C), np.concatenate(s.A), np.concatenate(s.B)
            a, b, c = s.V[s.F[:, 0]], s.V[s.F[:, 1]], s.V[s.F[:, 2]]
            live = np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-5
            s.F, s.C, s.A, s.B = s.F[live], s.C[live], s.A[live], s.B[live]
        else:
            s.V = np.zeros((0, 3)); s.T = np.zeros((0, 2)); s.F = np.zeros((0, 3), np.int64); s.C = np.zeros(0, int); s.A = np.zeros(0); s.B = np.zeros(0)
        return s


# ---------------------------------------------------------------- 2D helpers
def rect(a0, b0, a1, b1):
    a0, a1 = sorted((a0, a1)); b0, b1 = sorted((b0, b1))
    return [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]


def ring(r, n, ph=0.0, c=(0, 0)):
    t = np.radians(ph) + np.arange(n) * 2 * np.pi / n
    return [(c[0] + r * np.cos(q), c[1] + r * np.sin(q)) for q in t]


def slot(a0, b0, a1, b1, seg=4):
    """stadium: the rectangle with fully rounded ends along its longer side"""
    w, h = a1 - a0, b1 - b0
    return rounded(rect(a0, b0, a1, b1), min(w, h) * 0.4999, seg)


def rounded(poly, r, seg=2):
    """round (seg > 1) or chamfer (seg 1) the convex and concave corners of a polygon; r = one radius or one per corner"""
    p = np.asarray(poly, float); n = len(p); out = []
    rs = np.broadcast_to(np.asarray(r, float), (n,))
    for i in range(n):
        a, b, c = p[i - 1], p[i], p[(i + 1) % n]
        u, v = a - b, c - b; lu, lv = np.linalg.norm(u), np.linalg.norm(v); u, v = u / lu, v / lv
        ang = np.arccos(np.clip(u @ v, -1, 1))
        if rs[i] < 1e-6 or ang > np.radians(170): out.append(b); continue
        t = min(rs[i] / np.tan(ang / 2), lu * 0.49, lv * 0.49); rr = t * np.tan(ang / 2)
        if seg == 1: out += [b + u * t, b + v * t]; continue
        m = u + v; m /= np.linalg.norm(m); cen = b + m * rr / np.sin(ang / 2)
        p0, p1 = b + u * t - cen, b + v * t - cen
        a0, a1 = np.arctan2(p0[1], p0[0]), np.arctan2(p1[1], p1[0])
        d = (a1 - a0 + np.pi) % (2 * np.pi) - np.pi
        for k in range(seg + 1): out.append(cen + rr * np.array([np.cos(a0 + d * k / seg), np.sin(a0 + d * k / seg)]))
    return np.array(out)


def _simplify(p, tol, closed, keep=3):
    """indices kept when points nearer than tol to the line of their neighbours are removed, nearest first"""
    idx = list(range(len(p)))
    if tol <= 0: return idx
    while len(idx) > keep:
        best, bi = tol, None
        for j in range(0 if closed else 1, len(idx) - (0 if closed else 1)):
            a, b, c = p[idx[j - 1]], p[idx[j]], p[idx[(j + 1) % len(idx)]]
            d = c - a; L = np.linalg.norm(d)
            e = np.linalg.norm(b - a) if L < 1e-9 else np.linalg.norm((b - a) - d * np.clip((b - a) @ d / L ** 2, 0, 1))
            if e < best: best, bi = e, j
        if bi is None: break
        idx.pop(bi)
    return idx


def smooth_path(pts, n):
    """Catmull-Rom through pts, n steps per span"""
    p = np.asarray(pts, float)
    if len(p) < 3 or n < 2: return p
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); out = []
    for i in range(len(p) - 1):
        a, b, c, d = q[i:i + 4]
        for t in np.arange(n) / n:
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [p[-1]])


def pierced(outer, holes, w=0.03):
    """one outline for a plate with openings: every hole is joined to the outline by a cut w wide, too thin to see (for Kit.ext with bev=0; pass lo=outer)"""
    out = [np.array(q, float) for q in outer]
    if geo.poly_area(np.array(out)) < 0: out = out[::-1]
    cross = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    todo = [[np.array(q, float) for q in (h if geo.poly_area(np.asarray(h, float)) < 0 else h[::-1])] for h in holes]
    while todo:
        best = None; segs = [(l[i - 1], l[i]) for l in [out] + todo for i in range(len(l))]
        for n, h in enumerate(todo):
            for i, a in enumerate(out):
                for j, b in enumerate(h):
                    d = np.linalg.norm(a - b)
                    if best is not None and d >= best[0]: continue
                    if any(cross(a, b, p) * cross(a, b, q) < -1e-9 and cross(p, q, a) * cross(p, q, b) < -1e-9 for p, q in segs): continue
                    best = (d, n, i, j)
        d, n, i, j = best; h = todo.pop(n); a, b = out[i], h[j]
        out = out[:i] + [_toward(a, out[i - 1], w)] + [_toward(b, h[(j + 1) % len(h)], 0)] + h[j + 1:] + h[:j] + [_toward(b, h[j - 1], w)] + [_toward(a, out[(i + 1) % len(out)], w)] + out[i + 1:]
    return out


def _toward(a, b, w):
    v = b - a; return a + v / max(np.linalg.norm(v), 1e-9) * w


# ---------------------------------------------------------------- the kit
class Kit:
    q = 1.0                           # share of every round part's sides (a model with many turned parts sets less)
    DROP = (0.0, 1.3, 4.5, 10.0)      # a part whose bounding diagonal is under this is left out of that LOD

    def __init__(s, lod=0, drop=None):
        s.lod = lod; s.V = []; s.T = []; s.F = []; s.C = []; s.A = []; s.PT = []; s.ID = []; s.RW = []
        s.charts = []; s.parts = []; s._pk = {}; s._share = {}; s._inst = []; s.stack = [(np.eye(3), np.zeros(3))]; s.par = {}; s.nv = 0; s.nid = 0
        if drop: s.DROP = drop
        s.tol = TOL[lod] * (drop[4] if drop and len(drop) > 4 and lod > 1 else 1.0)          # drop's optional 5th value: coarser LOD2 / LOD3 profiles

    # -- state
    def at(s, t=(0, 0, 0), R=None): return _At(s, np.eye(3) if R is None else np.asarray(R, float), np.asarray(t, float))
    def mirror(s): return _At(s, np.diag([1.0, -1.0, 1.0]), np.zeros(3))
    def use(s, **kw): return _Use(s, kw)
    def fine(s, tol): return _Tol(s, tol)          # profiles in this block are simplified no further than tol, whatever the LOD
    def inst(s, key): return _Inst(s, key)          # repeated copies in this block reuse the first copy's texels

    def sides(s, r, n=None):
        n = n or (8 if r < 0.45 else 10 if r < 0.9 else 14 if r < 2.0 else 18 if r < 4.5 else 26 if r < 12 else 36)
        return max(4 if s.lod == 3 else 5, int(round(n * SIDE[s.lod] * s.q)))

    def emit(s, pc, upto=None, share=None):
        pc.done(); td = s.par.get('td', 1.0)          # td: texel share of parts nobody sees close (undersides, insides)
        for c in pc.charts: c['w'] *= td; c['h'] *= td
        R, t = s.stack[-1]
        if s._inst: g = s._inst[-1]; share = ('i', g[0], g[1]); g[1] += 1
        if share is not None and share in s._share: ids = s._share[share]
        else:
            ids = list(range(len(s.charts), len(s.charts) + len(pc.charts))); s.charts += pc.charts
            if share is not None: s._share[share] = ids
        key = tuple(sorted((a, b) for a, b in s.par.items() if a != 'td'))
        if key not in s._pk: s._pk[key] = len(s.parts); s.parts.append(geo.frame(**dict(key)))
        s.nid += 1
        if not len(pc.F): return
        lo, hi = pc.V.min(0), pc.V.max(0)
        if (s.lod > upto) if upto is not None else np.linalg.norm(hi - lo) < s.DROP[s.lod]: return
        F = pc.F[:, ::-1] if np.linalg.det(R) < 0 else pc.F
        s.V.append(pc.V @ R.T + t); s.T.append(pc.T); s.F.append(F + s.nv); s.C.append(np.array(ids)[pc.C]); s.A.append(pc.A)
        s.PT.append(np.full(len(F), s._pk[key])); s.ID.append(np.full(len(F), s.nid)); s.RW.append(pc.B); s.nv += len(pc.V)

    # -- primitives
    def ext(s, poly, c0, c1, mat, axis='y', bev=0.2, corner=0.0, seg=1, caps=(1, 1), upto=None, share=None, sa=52.0, lo=None, fx=None):
        """polygon in the plane across `axis` (y: (x, z), x: (y, z), z: (x, y)) between c0 and c1, cap edges chamfered by bev. caps: 1 = chamfered cap, 2 = flat
        cap with next to no texture (a buried underside), 0 = none"""
        c0, c1 = sorted((c0, c1)); L = s.lod
        p = np.asarray(poly, float)
        if geo.poly_area(p) < 0: p = p[::-1]
        if corner and L < 2: p = rounded(p, corner, seg if L == 0 else 1)
        if lo is not None and L >= 2:
            p = np.asarray(lo, float)
            if geo.poly_area(p) < 0: p = p[::-1]
        per = np.linalg.norm(np.roll(p, -1, 0) - p, axis=1); arc = np.concatenate([[0], np.cumsum(per)]); tot = arc[-1]
        ki = _simplify(p, s.tol, True, 3); q = p[ki]; sq = np.append(arc[ki], tot + arc[ki[0]]); n = len(q)
        b = min(bev, (c1 - c0) * 0.45) if L < 2 else 0.0
        while b > 0.02:                 # an inset that turns a short edge round would tear the cap: take a smaller bevel
            e0 = np.roll(q, -1, 0) - q; e1 = geo.offset_poly(q, -b); e1 = np.roll(e1, -1, 0) - e1
            if ((e0 * e1).sum(1) > 0).all(): break
            b *= 0.75
        M = AXES[axis]; flip = np.linalg.det(M) < 0
        pc = Piece(); w3 = lambda ab, c: np.column_stack([ab, np.full(len(ab), c)]) @ M.T
        ff = lambda F: np.asarray(F)[:, ::-1] if flip else np.asarray(F)
        base = arc / tot; cut = [0.0]                       # a rim over CHART u is split between corners: one long chart would cap the whole atlas
        for j in range(1, len(base)):
            if (base[j] - cut[-1]) * tot > CHART and base[j - 1] > cut[-1] + 1e-9: cut.append(base[j - 1])
        if lo is not None and L >= 2:                       # the far LODs' plain outline keeps the number of rim charts of the real one
            p0 = np.asarray(poly, float); p0 = p0[::-1] if geo.poly_area(p0) < 0 else p0; pr = np.linalg.norm(np.roll(p0, -1, 0) - p0, axis=1); bs = np.concatenate([[0], np.cumsum(pr)]) / pr.sum(); cut = [0.0]
            for j in range(1, len(bs)):
                if (bs[j] - cut[-1]) * pr.sum() > CHART and bs[j - 1] > cut[-1] + 1e-9: cut.append(bs[j - 1])
        cut = cut + [1.0]; cr = [pc.chart((b_ - a_) * tot, c1 - c0, mat, **({'fx': fx} if fx else {})) for a_, b_ in zip(cut[:-1], cut[1:])]
        qq = np.vstack([q, q[:1]]); lv = [c0 + b * (caps[0] == 1), c1 - b * (caps[1] == 1)]; i = np.arange(n); u = sq / max(sq[-1], tot) if sq[0] > 0 else sq / tot
        for g, (a_, b_) in enumerate(zip(cut[:-1], cut[1:])):
            um = (u[:-1] + u[1:]) / 2; ii = i[(um >= a_) & ((um < b_) | (g == len(cr) - 1))]; uu = np.clip((u - a_) / (b_ - a_), 0, 1)
            if len(ii): pc.put(np.vstack([w3(qq, lv[0]), w3(qq, lv[1])]), np.vstack([np.column_stack([uu, np.full(n + 1, (l - c0) / (c1 - c0))]) for l in lv]),
                               ff(np.vstack([np.column_stack([ii, ii + 1, ii + n + 2]), np.column_stack([ii, ii + n + 2, ii + n + 1])])), cr[g], sa)
        mn, mx = p.min(0), p.max(0); ex = np.maximum(mx - mn, 1e-3)
        inn = geo.offset_poly(q, -b) if b > 0 else q
        tr = np.array(geo.ear_clip(inn), np.int64).reshape(-1, 3) if caps[0] or caps[1] else None
        for e, (c, sg) in enumerate(((c0, -1), (c1, 1))):
            if not caps[e]: continue
            fl = caps[e] == 2; cc = pc.chart(*(ex * (0.1 if fl else 1.0)), mat, **({'fx': fx} if fx else {}))
            r_ = (sg > 0) != (flip and mat == 'plate')          # a plate's rows start at its left on every side (the 'y' frame is left-handed)
            TT = lambda ab: (ab - mn) / ex * ([1, 1] if r_ else [-1, 1]) + ([0, 0] if r_ else [1, 0])
            F = [tr if sg > 0 else tr[:, ::-1]]
            if b > 0 and not fl:
                j = (i + 1) % n; bf = np.vstack([np.column_stack([i + n, j + n, j]), np.column_stack([i + n, j, i])])
                F.append(bf if sg > 0 else bf[:, ::-1])
            pc.put(np.vstack([w3(q if fl else inn, c), w3(q, c - sg * b * (not fl))]), np.vstack([TT(q if fl else inn), TT(q)]), ff(np.vstack(F)), cc, sa)
        s.emit(pc, upto, share)

    def box(s, x0, y0, z0, x1, y1, z1, mat, bev=0.2, corner=None, axis=None, **kw):
        d = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)); axis = axis or 'xyz'[int(np.argmax(d))]
        corner = bev if corner is None else corner
        if axis == 'x': s.ext(rect(y0, z0, y1, z1), x0, x1, mat, 'x', bev, corner, **kw)
        elif axis == 'y': s.ext(rect(x0, z0, x1, z1), y0, y1, mat, 'y', bev, corner, **kw)
        else: s.ext(rect(x0, y0, x1, y1), z0, z1, mat, 'z', bev, corner, **kw)

    def turn(s, prof, mat, n=None, axis='x', c=(0, 0, 0), ph=0.0, upto=None, share=None, sa=62.0, a0=0.0, a1=360.0, fx=None, shape=None):
        """profile [(x, r)] revolved round the axis through c. Walk it with the outside above: front to back along the outside, then back
        along a bore. a0..a1: a part turn (degrees)"""
        p = np.asarray(prof, float); L = s.lod; ns = s.sides(p[:, 1].max(), n)
        if a1 - a0 < 359.9: ns = max(2, int(np.ceil(ns * (a1 - a0) / 360.0)))
        th = np.radians(ph + np.linspace(a0, a1, ns + 1))
        d = np.diff(p, axis=0); sl = np.linalg.norm(d, axis=1); rm = np.maximum(p[:-1, 1], p[1:, 1])
        disk = (np.abs(d[:, 1]) > 1.2 * np.abs(d[:, 0])) & (np.abs(d[:, 1]) > 0.45 * rm)
        grp = np.zeros(len(d), int); G = [[0]]
        for i in range(1, len(d)):
            cur = G[-1]; rs = [rm[j] for j in cur] + [rm[i]]
            back = d[i, 0] * d[cur[-1], 0] < -1e-6 and min(sl[i], sl[cur[-1]]) > 2.0          # outside, then back along the bore: two charts
            if disk[i] or disk[cur[-1]] or back or max(rs) > 1.8 * max(min(rs), 1e-3): G.append([i])
            else: cur.append(i)
            grp[i] = len(G) - 1
        pc = Piece(); arc = np.zeros(len(d)); hs = []; nsec = []; first = []
        for g in G:
            R_ = rm[g].max(); a = np.concatenate([[0], np.cumsum(sl[g])]); arc[g] = a[:-1]; hs.append(a[-1])
            f = {'fx': fx} if fx else {}
            w_ = R_ * 0.95 * np.radians(a1 - a0); m_ = 1 if disk[g[0]] else int(np.ceil(w_ / CHART)); nsec.append(m_); first.append(len(pc.charts))
            for _ in range(m_): pc.chart(*((2 * R_, 2 * R_) if disk[g[0]] else (w_ / m_, a[-1])), mat, **f)
        lcm = int(np.lcm.reduce(nsec))
        if lcm > 1: ns = int(np.ceil(ns / lcm)) * lcm; th = np.radians(ph + np.linspace(a0, a1, ns + 1))
        M = np.array({'x': [[1, 0, 0], [0, 1, 0], [0, 0, 1]], 'y': [[0, 0, 1], [1, 0, 0], [0, 1, 0]], 'z': [[0, 1, 0], [0, 0, 1], [1, 0, 0]]}[axis], float)
        if shape is not None: p = np.asarray(shape, float)          # same points moved: the charts still come from prof
        ki = _simplify(p, s.tol, False, 2); cs, sn = np.cos(th), np.sin(th)
        ki = list(ki)
        for i, j in zip(ki[:-1], ki[1:]):
            sg = np.arange(i, j); flat = abs(p[j, 0] - p[i, 0]) >= abs(p[j, 1] - p[i, 1])
            cand = [q for q in sg if disk[q] != flat] or list(sg)
            k = max(cand, key=lambda q: rm[q] if disk[q] else sl[q]); g = grp[k]; rows = []
            for e in (i, j):
                r = min(p[e, 1], rm[k])
                if disk[k]: rows.append(np.column_stack([0.5 + 0.5 * r / rm[k] * cs, 0.5 + 0.5 * r / rm[k] * sn]))
                else:
                    ref = e if e <= G[g][-1] else e - 1
                    v = 0.0 if e < G[g][0] else 1.0 if e > G[g][-1] else arc[e] / hs[g]
                    rows.append(np.column_stack([(th - th[0]) / (th[-1] - th[0]), np.full(ns + 1, np.clip(v, 0, 1))]))
            V = np.vstack([np.column_stack([np.full(ns + 1, p[e, 0]), p[e, 1] * cs, p[e, 1] * sn]) for e in (i, j)]) @ M.T + np.asarray(c, float)
            q = np.arange(ns); F = np.vstack([np.column_stack([q, q + 1, q + ns + 2]), np.column_stack([q, q + ns + 2, q + ns + 1])])
            T = np.vstack(rows)
            for z in range(nsec[g]):
                per = ns // nsec[g]; sel = (np.concatenate([q, q]) // per) == z; Tz = T.copy()
                if nsec[g] > 1: Tz[:, 0] = np.clip(T[:, 0] * nsec[g] - z, 0, 1)
                pc.put(V, Tz, F[sel], first[g] + z, sa if ns > 6 else 76.0, row=i)
        # weld slip: rows of neighbouring segments share positions, the normals pass joins them
        s.emit(pc, upto, share)

    def rod(s, p0, p1, r, mat, r1=None, n=None, caps=True, bev=0.0, **kw):
        """straight round bar between two points; bev chamfers its ends"""
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float); L = np.linalg.norm(p1 - p0); r1 = r if r1 is None else r1
        pr = [(0, r)] + [(L, r1)]
        if bev: pr = [(0, r - bev), (bev, r), (L - bev, r1), (L, r1 - bev)]
        if caps: pr = [(0, 0)] + pr + [(L, 0)]
        with s.at(p0, geo.look_frame(p1 - p0)): s.turn(pr, mat, n, **kw)

    def pipe(s, pts, r, mat, n=None, steps=5, caps=True, upto=None, share=None, sec=None, up=None, sa=62.0, scale=None):
        """round pipe (or section polygon sec, (side, up) coordinates) swept along a smoothed path"""
        full = smooth_path(pts, steps); arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(full, axis=0), axis=1))])
        ki = _simplify(full, (0.02, 0.12, 0.4, 1.2)[s.lod], False, 2); P = full[ki]; vs = arc[ki] / arc[-1]
        sc = np.ones(len(P)) if scale is None else np.interp(vs, np.linspace(0, 1, len(scale)), scale)
        Tn = np.gradient(P, axis=0) if len(P) > 2 else np.repeat(P[1:] - P[:1], 2, 0); Tn /= np.linalg.norm(Tn, axis=1, keepdims=True)
        if up is not None or sec is not None:
            U = np.asarray(up if up is not None else (0, 0, 1), float); N = np.cross(U, Tn); N /= np.linalg.norm(N, axis=1, keepdims=True); B = np.cross(Tn, N)
        else: _, N, B = geo.path_frames(P); B = np.cross(Tn, N)
        if sec is None:
            k = s.sides(r, n); t = np.linspace(0, 2 * np.pi, k + 1); S2 = np.column_stack([np.cos(t), np.sin(t)]) * r; uu = np.linspace(0, 1, k + 1); per = 2 * np.pi * r
        else:
            q = np.asarray(sec, float); q = q[::-1] if geo.poly_area(q) < 0 else q; pl = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(q, -1, 0) - q, axis=1))]); per = pl[-1]
            ii = _simplify(q, s.tol, True, 3); uu = np.append(pl[ii], per + pl[ii[0]]) / (per + pl[ii[0]]); S2 = np.vstack([q[ii], q[ii[:1]]]); k = len(ii); sa = 50.0 if sa <= 62.0 else sa
        pc = Piece(); c = pc.chart(per, arc[-1], mat)
        V = (P[:, None] + N[:, None] * (S2[None, :, 0:1] * sc[:, None, None]) + B[:, None] * (S2[None, :, 1:2] * sc[:, None, None])).reshape(-1, 3)
        T = np.column_stack([np.tile(uu, len(P)), np.repeat(vs, k + 1)])
        a = (np.arange(len(P) - 1)[:, None] * (k + 1) + np.arange(k)).ravel()
        pc.put(V, T, np.vstack([np.column_stack([a, a + 1, a + k + 2]), np.column_stack([a, a + k + 2, a + k + 1])]), c, sa, row=1 if sec is None else -1)
        ext = np.ptp(S2, axis=0) + 1e-6; lo = S2.min(0)
        for e in (0, -1):
            cc = pc.chart(ext[0], ext[1], mat)
            if not caps: continue
            R = P[e] + (N[e] * S2[:-1, :1] + B[e] * S2[:-1, 1:]) * sc[e]; tr = np.array(geo.ear_clip(S2[:-1]), np.int64).reshape(-1, 3)
            pc.put(R, (S2[:-1] - lo) / ext, tr if e else tr[:, ::-1], cc, sa)
        s.emit(pc, upto, share)

    def torus(s, R, r, mat, axis='y', c=(0, 0, 0), n=None, m=None, **kw):
        m = m or (8, 6, 4, 3)[s.lod]; n = max(s.sides(R, n), (0, 0, 12, 8)[s.lod] if R > 2 else 0); f = AXES[axis]; pc = Piece(); ch = pc.chart(2 * np.pi * R, 2 * np.pi * r, mat)
        u, v = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, m + 1), indexing='ij'); a, b = 2 * np.pi * u, 2 * np.pi * v
        V = np.stack([(R + r * np.cos(b)) * np.cos(a), (R + r * np.cos(b)) * np.sin(a), r * np.sin(b)], -1).reshape(-1, 3) @ f.T + np.asarray(c, float)
        i = (np.arange(n)[:, None] * (m + 1) + np.arange(m)).ravel(); F = np.vstack([np.column_stack([i, i + m + 1, i + m + 2]), np.column_stack([i, i + m + 2, i + 1])])
        if np.linalg.det(f) < 0: F = F[:, ::-1]
        pc.put(V, np.column_stack([u.ravel(), v.ravel()]), F, ch, 100.0, row=1); s.emit(pc, **kw)

    def jacket(s, x0, x1, r, thick, na, nx, hole, mat, share=None, upto=None, hs=8):
        """perforated tube along x: na x nx round holes of radius `hole` in staggered rows with real walls down to a floor at r - thick
        (the shader darkens the floor; LOD1+ is a plain tube on the same texels, so the holes stay visible)"""
        pc = Piece(); w = 2 * np.pi * r; c = pc.chart(w, x1 - x0, mat, fx=('floor', na, nx, hole, x1 - x0, w)); L = s.lod; dx = (x1 - x0) / nx
        pos = lambda u, v, rr: np.column_stack([x0 + v * (x1 - x0), rr * np.cos(2 * np.pi * u), rr * np.sin(2 * np.pi * u)])
        if L == 0:
            for ix in range(1, nx, 2):       # texels the staggered rows leave empty at u 0: a hidden strip under the holes fills them
                e = 0.5 / na; u_ = np.array([0, e, e, 0]); v_ = np.array([ix, ix, ix + 1, ix + 1]) / nx
                pc.put(pos(u_, v_, r - thick - 0.05), np.column_stack([u_ / (1 + e), v_]), [(0, 1, 2), (0, 2, 3)], c)
            t = np.arange(8) * np.pi / 4; sq = np.column_stack([np.cos(t), np.sin(t)]); sq /= np.abs(sq).max(1, keepdims=True); m = hs // 8; t = np.arange(hs) * 2 * np.pi / hs; o8 = np.arange(8); j = np.arange(hs); jn = (j + 1) % hs       # 8 rim points, hs = 8 or 16 round the hole
            for ix in range(nx):
                for ia in range(na):
                    cu, cv = (ia + 0.5 + 0.5 * (ix % 2)) / na, (ix + 0.5) / nx
                    o = np.array([cu, cv]) + sq * [0.5 / na, 0.5 / nx]; h = np.array([cu, cv]) + np.column_stack([np.cos(t) * hole / w, np.sin(t) * hole / (x1 - x0)])
                    wr = lambda q: np.column_stack([q[:, 0], np.clip(q[:, 1], 0, 1)]); To = wr(o); Th = wr(h)
                    if ix % 2 and ia == na - 1: pass
                    U = lambda q: np.column_stack([q[:, 0] / (1 + 0.5 / na), q[:, 1]])
                    V = np.vstack([pos(o[:, 0], o[:, 1], r), pos(h[:, 0], h[:, 1], r), pos(h[:, 0], h[:, 1], r - thick)])
                    F = [np.column_stack([o8, (o8 + 1) % 8, 8 + ((o8 + 1) * m) % hs]), np.column_stack([j // m, 8 + jn, 8 + j]), np.column_stack([j + 8, jn + 8, jn + 8 + hs]), np.column_stack([j + 8, jn + 8 + hs, j + 8 + hs]),
                         np.column_stack([np.full(hs - 2, 8 + hs), 8 + hs + np.arange(1, hs - 1), 8 + hs + np.arange(2, hs)])]
                    # the wall texels sit in a thin ring just inside the hole's outline
                    pc.put(V, np.vstack([U(To), U(Th), U(np.array([cu, cv]) + (Th - [cu, cv]) * 0.86)]), np.vstack(F), c, 48.0, row=np.r_[np.ones(8 + hs), np.full(3 * hs - 2, -1)])
        else:
            n = s.sides(r, 16); q = np.arange(n); u = np.linspace(0, 1, n + 1)
            pc.put(np.vstack([pos(u, np.zeros(n + 1), r), pos(u, np.ones(n + 1), r)]), np.vstack([np.column_stack([u / (1 + 0.5 / na), np.full(n + 1, v)]) for v in (0, 1)]),
                   np.vstack([np.column_stack([q, q + 1, q + n + 2]), np.column_stack([q, q + n + 2, q + n + 1])]), c, 80.0)
        s.emit(pc, upto, share)

    # -- fasteners and repeated small parts (one set of texels per kind)
    def bolt(s, p, d, r=0.45, h=0.35, mat='steel', kind='hex', upto=0):
        with s.at(p, geo.look_frame(d)):
            key = ('bolt', kind, mat, round(r, 2))
            if kind == 'hex':
                s.ext(ring(r, 6), -0.15, h, mat, 'x', bev=min(0.12, h * 0.3), caps=(0, 1), upto=upto, share=key)
            elif kind == 'rivet': s.turn([(-0.1, r), (h * 0.35, r * 0.93), (h * 0.8, r * 0.6), (h, 0)], mat, 7, upto=upto, share=key)
            else: s.turn([(-0.15, r), (h * 0.7, r), (h, r * 0.8), (h, 0)], mat, 9, upto=upto, share=key, fx=('slot',))

    def bolts(s, pts, d, **kw):
        for p in pts: s.bolt(p, d, **kw)

    def round_(s, cal, mats=('brass', 'copper'), upto=1, lite=False, n=None):
        """a cartridge along +x, base at x 0: cal = (case length, case r, neck r, shoulder start, shoulder end, bullet r, overall length)"""
        L, r, rn, s0, s1, rb, oal = cal; n = n or (6 if lite else 10)
        s.turn([(0, 0), (0, r), (s0, r * 0.94), (s1, rn), (L, rn)] if lite else [(0, 0), (0, r), (r * 0.18, r), (r * 0.2, r * 0.86), (r * 0.45, r * 0.86), (r * 0.6, r), (s0, r * 0.94), (s1, rn), (L, rn)], mats[0], n, upto=upto, share=('case', cal), fx=('head',))
        s.turn([(L - 0.05, rb), (L + (oal - L) * 0.35, rb), (L + (oal - L) * 0.75, rb * 0.6), (oal, rb * 0.12), (oal, 0)], mats[1], n, upto=upto, share=('ball', cal))

    def belt(s, path, x0, cal, pitch, link='park', mats=('brass', 'copper'), upto=1, lite=False, n=None):
        """rounds (axis +x, bases at x0) every `pitch` along a (y, z) path, joined by links"""
        q = smooth_path(np.column_stack([np.zeros(len(path)), np.asarray(path, float)]), 8); a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
        prev = None
        for i, t in enumerate(np.arange(pitch * 0.5, a[-1], pitch)):
            y, z = np.interp(t, a, q[:, 1]), np.interp(t, a, q[:, 2])
            with s.at((x0, y, z)):
                s.round_(cal, mats, upto, lite)
                for xx in ((cal[3] * 0.61,) if lite else (cal[3] * 0.42, cal[3] * 0.80)):
                    s.turn([(xx - cal[1] * 0.38, cal[1] * 1.0), (xx - cal[1] * 0.38, cal[1] * 1.16), (xx + cal[1] * 0.38, cal[1] * 1.16), (xx + cal[1] * 0.38, cal[1] * 1.0)], link, 8, upto=0, share=('link', cal))
            if prev is not None:
                d = np.array([0, y - prev[0], z - prev[1]]); 
                with s.at((x0 + cal[3] * 0.61, (y + prev[0]) / 2, (z + prev[1]) / 2), np.stack([[1, 0, 0], d / np.linalg.norm(d), np.cross([1, 0, 0], d / np.linalg.norm(d))], 1)):
                    s.box(-cal[1] * 0.9, -pitch * 0.42, cal[1] * 0.55, cal[1] * 0.9, pitch * 0.42, cal[1] * 0.75, link, bev=0.05, upto=0, share=('lnk', cal))
            prev = (y, z)

    def tyre(s, R, w, rim_r, mat='rubber', c=(0, 0, 0), lugs=30, depth=0.9, upto=3):
        """tyre round the y axis: carcass with rounded shoulders, sidewall steps and, up to LOD1, chevron-free military block tread"""
        x, z = 0, 0; h = w / 2; b = R - depth; sw = R - rim_r
        prof = [(-h * 0.55, rim_r - 0.3), (-h * 0.72, rim_r), (-h * 0.80, rim_r + sw * 0.10), (-h * 0.97, rim_r + sw * 0.35), (-h, rim_r + sw * 0.55), (-h * 0.93, rim_r + sw * 0.78), (-h * 0.78, b - depth * 0.1), (-h * 0.45, b),
                (h * 0.45, b), (h * 0.78, b - depth * 0.1), (h * 0.93, rim_r + sw * 0.78), (h, rim_r + sw * 0.55), (h * 0.97, rim_r + sw * 0.35), (h * 0.80, rim_r + sw * 0.10), (h * 0.72, rim_r), (h * 0.55, rim_r - 0.3)]
        s.turn(prof, mat, 36, axis='y', c=c, upto=upto, fx=('tyre',), shape=[(a, r + (depth * 0.8 if r > b - depth else 0)) for a, r in prof] if s.lod >= 2 else None)
        ph = 2 * np.pi / lugs; la = ph * 0.31
        with s.at(c):
            for i in range(lugs * 2):
                sd = 1 if i % 2 else -1; a = i * ph / 2
                pc = Piece(); dw = 2 * depth; cw, cv = h * 0.95 + dw, la * 2 * R + 2 * dw; ch = pc.chart(cw, cv, mat); V = []; T = []; va = dw / cv; ue = {0.06: dw / cw, 0.66: (dw + h * 0.6) / cw, 0.95: 1.0}
                # a block from near the centre line, out over the shoulder: 3 stations across, 2 along, raised by depth
                st = [(0.06, R, b - 0.25), (0.66, R - depth * 0.12, b - 0.25), (0.95, R - depth * 1.35, rim_r + sw * 0.70)]
                for f, ro, ri in st:
                    for e in (-1, 1):
                        sk = 0.10 * ph * (f - 0.5) * 2; q = a + e * la + sk; q2 = a + e * la * 0.86 + sk
                        V += [(ri * np.cos(q), sd * h * f, ri * np.sin(q)), (ro * np.cos(q2), sd * h * f, ro * np.sin(q2))]; T += [(ue[f], 0.5 + 0.5 * e), (ue[f], 0.5 + (0.5 - va) * e)]
                qd = lambda a_, b_, c_, d_: [(a_, b_, c_), (a_, c_, d_)]; F = []
                for k in (0, 4): F += qd(k + 1, k + 3, k + 7, k + 5) + qd(k, k + 1, k + 5, k + 4) + qd(k + 3, k + 2, k + 6, k + 7)
                F += qd(8, 9, 11, 10)            # outer end
                V += [V[0], V[2], V[3], V[1]]; T += [(0.0, 0.0), (0.0, 1.0), (ue[0.06], 1 - va), (ue[0.06], va)]; F += qd(12, 13, 14, 15)
                F = np.array(F)
                if sd > 0: F = F[:, ::-1]
                pc.put(V, T, F, ch, 35.0); s.emit(pc, 1 if s.lod < 2 else 0, share=('lug', R, w))

    # -- finish
    def mesh(s):
        m = geo.Mesh(); m.V, m.T, m.F = np.vstack(s.V), np.vstack(s.T), np.vstack(s.F)
        m.FC, m.FP = np.concatenate(s.C), np.concatenate(s.PT); m.charts = [dict(c) for c in s.charts]; m.parts = s.parts
        m.ID = np.concatenate(s.ID); m.RW = np.concatenate(s.RW); return weighted_normals(m, np.concatenate(s.A), m.ID)


class _At:
    def __init__(s, k, R, t): s.k, s.R, s.t = k, R, t
    def __enter__(s): R, t = s.k.stack[-1]; s.k.stack.append((R @ s.R, R @ s.t + t)); return s.k
    def __exit__(s, *a): s.k.stack.pop()


class _Use:
    def __init__(s, k, kw): s.k, s.kw = k, kw
    def __enter__(s): s.old = s.k.par; s.k.par = dict(s.old, **s.kw); return s.k
    def __exit__(s, *a): s.k.par = s.old


class _Tol:
    def __init__(s, k, tol): s.k, s.t = k, tol
    def __enter__(s): s.o = s.k.tol; s.k.tol = min(s.o, s.t); return s.k
    def __exit__(s, *a): s.k.tol = s.o


class _Inst:
    def __init__(s, k, key): s.k, s.key = k, key
    def __enter__(s): s.k._inst.append([s.key, 0]); return s.k
    def __exit__(s, *a): s.k._inst.pop()


def _corner_pairs(inv):
    """all ordered pairs of corners that share a welded vertex"""
    o = np.argsort(inv, kind='stable'); g = inv[o]; st = np.flatnonzero(np.r_[True, np.diff(g) > 0]); ct = np.diff(np.r_[st, len(g)])
    rep = np.repeat(ct, ct); a = np.repeat(o, rep); first = np.repeat(np.repeat(st, ct), rep)
    off = np.arange(len(a)) - np.repeat(np.r_[0, np.cumsum(rep)[:-1]], rep)
    return a, o[first + off]


def weighted_normals(m, sa, ids):
    """area x corner-angle weighted vertex normals per piece: faces within the smoothing angle sa of each other blend, so a big flat face
    keeps its own normal and its narrow bevel carries the whole turn. Splits vertices where normals differ."""
    P = m.V[m.F]; e = np.roll(P, -1, 1) - P; fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); ar = np.linalg.norm(fn, axis=1); fn = fn / ar[:, None]
    e1 = e / np.maximum(np.linalg.norm(e, axis=2, keepdims=True), 1e-12); an = np.arccos(np.clip(-(e1 * np.roll(e1, 1, 1)).sum(2), -1, 1)).ravel()
    fi = np.repeat(np.arange(len(m.F)), 3); q = np.round(P.reshape(-1, 3) * 200).astype(np.int64)
    _, inv = np.unique(np.column_stack([q, ids[fi]]), axis=0, return_inverse=True)
    a, b = _corner_pairs(inv.ravel())
    ok = (fn[fi[a]] * fn[fi[b]]).sum(1) > np.cos(np.radians(np.minimum(sa[fi[a]], sa[fi[b]]))); a, b = a[ok], b[ok]
    # a face counts with the whole flat region it belongs to: a sliver from the triangulation of a big cap must not lose to the bevel beside it
    _, rg = np.unique(np.column_stack([ids, m.FC, np.round(fn * 60).astype(np.int64)]), axis=0, return_inverse=True); ar = np.bincount(rg.ravel(), ar)[rg.ravel()]
    N = np.zeros((len(fi), 3)); w = ar[fi[b]] * np.maximum(an[b], 0.02)
    for k in range(3): N[:, k] = np.bincount(a, w * fn[fi[b], k], len(fi))
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    vi = m.F.ravel(); key = np.column_stack([vi, m.FC[fi], np.round(N * 500).astype(np.int64)])
    _, f, iv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    m.V, m.T, m.N, m.F = m.V[vi[f]], m.T[vi[f]], N[f], iv.ravel().reshape(-1, 3)
    return m


def edge_points(m, step=0.09, lo=24.0):
    """points along the convex and the concave edges (dihedral over lo degrees) of every piece: the wear and the grime masks measure to these"""
    P = m.V[m.F]; fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    q = np.round(P.reshape(-1, 3) * 200).astype(np.int64); _, inv = np.unique(np.column_stack([q, np.repeat(m.ID, 3)]), axis=0, return_inverse=True); w = inv.ravel().reshape(-1, 3)
    a = w.ravel(); b = np.roll(w, -1, 1).ravel(); f = np.repeat(np.arange(len(m.F)), 3); A = P.reshape(-1, 3); B = np.roll(P, -1, 1).reshape(-1, 3)
    o = np.lexsort([f, np.maximum(a, b), np.minimum(a, b)]); ka, kb = np.minimum(a, b)[o], np.maximum(a, b)[o]
    pr = np.flatnonzero((ka[:-1] == ka[1:]) & (kb[:-1] == kb[1:])); i, j = o[pr], o[pr + 1]
    ang = np.degrees(np.arccos(np.clip((fn[f[i]] * fn[f[j]]).sum(1), -1, 1))); cen = P.mean(1)
    side = ((cen[f[j]] - cen[f[i]]) * fn[f[i]]).sum(1); out = []
    alt = 2 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2 / np.linalg.norm(np.roll(P, -1, 1) - P, axis=2).max(1)
    ang = np.where((alt[f[i]] < 0.045) | (alt[f[j]] < 0.045), 0, ang)                         # hairline steps (paint bands) do not wear
    ang = np.where((m.RW[f[i]] == m.RW[f[j]]) & (m.RW[f[i]] >= 0), 0, ang)          # facets round one turned surface are not edges
    for sel in ((ang > lo) & (side < -1e-6), (ang > lo) & (side > 1e-6)):
        ii = i[sel]; L = np.linalg.norm(B[ii] - A[ii], axis=1); n = np.maximum(1, np.ceil(L / step).astype(int)); r = np.repeat(np.arange(len(ii)), n)
        t = (np.arange(len(r)) - np.repeat(np.r_[0, np.cumsum(n)[:-1]], n) + 0.5) / n[r] if len(r) else np.zeros(0)
        out.append(A[ii][r] + (B[ii] - A[ii])[r] * t[:, None])
    return out


def lods(build, n=4, drop=None):
    """the LOD meshes of build(k), all with LOD0's chart list"""
    ms = []
    for l in range(n):
        k = Kit(l, drop); build(k); m = k.mesh(); ms.append(m)
        assert [c['mat'] for c in m.charts] == [c['mat'] for c in ms[0].charts], 'LOD %d registers other charts than LOD0' % l
        m.charts = [dict(c) for c in ms[0].charts]; assert m.T.min() > -1e-6 and m.T.max() < 1 + 1e-6, 'LOD %d: uv outside its chart' % l
    return ms
