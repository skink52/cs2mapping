"""Leaf cards for far LODs: every leaf keeps its place, picture and size, with far fewer triangles (round 8, 23 Dec 2026).
AI-generated (Claude) for skink52. Used by lod_foliage.py; no game, no files.

A plant's leaf is a chart: 5-70 triangles bent along the leaf. From some distance the bend is under a pixel. reduce_chart() then takes the
cheaper of two:
  strip   1-4 quads over the drawn (opaque) part of the leaf, fitted to the bent leaf by least squares; alpha cuts the outline. Where a neighbour on
          the atlas would show in that rectangle (SPILL), or where it is no dearer, a card of 3-6 corners inside the leaf's outline.
  shrink  half-edge collapses: every vertex left is an original one with its own normal, colour (wind weights) and uv.
Both are held to the same limit: no drawn point (strip) or original vertex (shrink) moves more than tol, position and texture picture counted together (5-D distance: x, y, z and
uv in world units), so the picture on the leaf does not slide either.
thin() drops whole leaves: of k neighbours of about the same size one stays and grows in its own plane, so the leaf area stays."""
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
SPILL = 0.04
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def charts(F, n):
    g = coo_matrix((np.ones(F.size), (np.repeat(np.arange(len(F)), 3), F.ravel())), shape=(len(F), n)).tocsr()
    return connected_components(g @ g.T, directed=False)[1]


def tri_dist(X, T):
    """least distance of points X (n, d) to triangles T (m, 3, d) -> (n,)"""
    a, e1, e2 = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; d11, d12, d22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)
    r = X[:, None] - a[None]; p1, p2 = (r * e1).sum(2), (r * e2).sum(2); rr = (r * r).sum(2); det = np.maximum(d11 * d22 - d12 * d12, 1e-12)
    w1, w2 = (d22 * p1 - d12 * p2) / det, (d11 * p2 - d12 * p1) / det; f = lambda u, v: rr - 2 * u * p1 - 2 * v * p2 + u * u * d11 + 2 * u * v * d12 + v * v * d22
    best = np.where((w1 >= 0) & (w2 >= 0) & (w1 + w2 <= 1), f(w1, w2), np.inf)
    u = np.clip(p1 / np.maximum(d11, 1e-12), 0, 1); best = np.minimum(best, f(u, 0)); v = np.clip(p2 / np.maximum(d22, 1e-12), 0, 1); best = np.minimum(best, f(0, v))
    s = np.clip((p2 - p1 + d11 - d12) / np.maximum(d11 - 2 * d12 + d22, 1e-12), 0, 1); best = np.minimum(best, f(1 - s, s)); return np.sqrt(np.maximum(best.min(1), 0))


def area(P, F): return np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1) / 2


def uv_scale(P, U, F):
    """world units per uv unit along u and v (area-weighted mean over the faces)"""
    e1, e2 = P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]; a, b = U[F[:, 1]] - U[F[:, 0]], U[F[:, 2]] - U[F[:, 0]]; d = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]; ok = abs(d) > 1e-10
    if not ok.any(): return np.ones(2)
    du = (e1 * b[:, 1:2] - e2 * a[:, 1:2])[ok] / d[ok, None]; dv = (e2 * a[:, 0:1] - e1 * b[:, 0:1])[ok] / d[ok, None]; w = area(P, F)[ok] + 1e-9
    return np.array([(np.linalg.norm(x, axis=1) * w).sum() / w.sum() for x in (du, dv)])


def shrink(P, U, F, tols, sc):
    """half-edge collapses while every original vertex stays within tol (5-D) of the new mesh; one run -> {tol: faces} for all tols"""
    X = np.c_[P, U * sc]; F = F[area(P, F) > 1e-9] if len(F) > 1 else F; tols = sorted(tols); snap = {}; tol = tols[-1]; top = 0.
    if len(F) <= 1: return {x: F for x in tols}
    fn = lambda f: np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]]); uo = lambda f: (U[f[:, 1], 0] - U[f[:, 0], 0]) * (U[f[:, 2], 1] - U[f[:, 0], 1]) - (U[f[:, 1], 1] - U[f[:, 0], 1]) * (U[f[:, 2], 0] - U[f[:, 0], 0])
    bad = set(); G = [np.array([], int)] * len(P)                        # G[v]: the original vertices v has swallowed
    E = np.unique(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=0); E = np.unique(np.concatenate([E, E[:, ::-1]]), axis=0); cost = {}
    def local(a, b):
        t = F[(F == a).any(1)]; g = np.where(t == a, b, t); k = (g[:, 0] != g[:, 1]) & (g[:, 1] != g[:, 2]) & (g[:, 2] != g[:, 0]); g0, g = t[k], g[k]
        if len(g):
            n0, n1 = fn(g0), fn(g); u0, u1 = uo(g0), uo(g)
            if ((n0 * n1).sum(1) <= .2 * np.linalg.norm(n0, axis=1) * np.linalg.norm(n1, axis=1)).any() or (u0 * u1 < 0).any(): return np.inf
        near = np.concatenate([g, F[(F == b).any(1) & ~(F == a).any(1)]]) if len(g) else F[(F == b).any(1) & ~(F == a).any(1)]
        if not len(near): return np.inf
        return tri_dist(X[np.r_[a, G[a]].astype(int)], X[near]).max()
    for a, b in E: cost[a, b] = local(a, b)
    while len(F) > 1 and cost:
        k = min(cost, key=cost.get)
        if cost[k] > tol: break
        a, b = k; ck = cost[k]; g = np.where(F == a, b, F); g = g[(g[:, 0] != g[:, 1]) & (g[:, 1] != g[:, 2]) & (g[:, 2] != g[:, 0])]
        if not len(g): cost[k] = np.inf; continue
        full = tri_dist(X[np.unique(np.r_[a, G[a], np.concatenate([G[v] for v in np.unique(F[(F == a).any(1)])])]).astype(int)], X[g]).max()
        if full > max(ck, 1e-6) * 1.02 + 1e-6: cost[k] = np.inf if full > tol else full; continue
        for x in tols:
            if x < max(full, top) and x not in snap: snap[x] = F
        top = max(top, full)
        ring = np.unique(F[(F == a).any(1)]); F = g; G[b] = np.unique(np.r_[G[b], a, G[a]]).astype(int); ring = set(ring) - {a}
        cost = {e: c for e, c in cost.items() if a not in e}; near = F[np.isin(F, list(ring)).any(1)]
        for t in near:
            for i in range(3):
                for e in ((t[i], t[(i + 1) % 3]), (t[(i + 1) % 3], t[i])):
                    if e[0] in ring or e[1] in ring: cost[e] = local(*e)
        live = {(t[i], t[(i + j) % 3]) for t in F for i in range(3) for j in (1, 2)}; cost = {e: c for e, c in cost.items() if e in live}
    for x in tols: snap.setdefault(x, F)
    return snap


def nearest(X, T):
    """(triangle, barycentric weights) of the point of T (m, 3, d) nearest to each X (n, d)"""
    a, e1, e2 = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; d11, d12, d22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1); r = X[:, None] - a[None]; p1, p2 = (r * e1).sum(2), (r * e2).sum(2); det = np.maximum(d11 * d22 - d12 * d12, 1e-12)
    w1, w2 = (d22 * p1 - d12 * p2) / det, (d11 * p2 - d12 * p1) / det; u, v = np.clip(p1 / np.maximum(d11, 1e-12), 0, 1), np.clip(p2 / np.maximum(d22, 1e-12), 0, 1); s = np.clip((p2 - p1 + d11 - d12) / np.maximum(d11 - 2 * d12 + d22, 1e-12), 0, 1); z = 0 * u
    W = np.stack([np.stack([w1, w2], 2), np.stack([u, z], 2), np.stack([z, v], 2), np.stack([1 - s, s], 2)]); f = -2 * W[..., 0] * p1 - 2 * W[..., 1] * p2 + W[..., 0] ** 2 * d11 + 2 * W[..., 0] * W[..., 1] * d12 + W[..., 1] ** 2 * d22 + (r * r).sum(2)
    f[0][(w1 < 0) | (w2 < 0) | (w1 + w2 > 1)] = np.inf; k = f.min(0).argmin(1); i = np.arange(len(X)); q = f[:, i, k].argmin(0); w = W[q, i, k]; return k, np.c_[1 - w.sum(1), w]


def refit(P, U, F, G, sc):
    """places for the vertices G keeps, so that the new surface lies on the old one on average (a collapse alone cuts every outer curve):
    least squares over samples of the old faces, each on the new face that shows its piece of the texture"""
    a = area(P, F); n = np.clip(np.ceil(a / max(a.sum() / 150, 1e-9)), 1, 12).astype(int); k = np.repeat(np.arange(len(F)), n); i = np.arange(len(k)) - np.repeat(np.cumsum(n) - n, n); s = np.sqrt((i + .5) / n[k]); v = (i * .618034) % 1; W = np.stack([1 - s, s * (1 - v), s * v], 1); wt = np.sqrt(a[k] / n[k] + 1e-9)
    X = np.einsum('ij,ijk->ik', W, P[F[k]]); Y = np.einsum('ij,ijk->ik', W, (U * sc)[F[k]]); c = np.unique(F); X = np.r_[X, P[c]]; Y = np.r_[Y, (U * sc)[c]]; wt = np.r_[wt, np.full(len(c), .5 * np.median(wt))]
    g = np.unique(G); T = np.c_[P, 3 * U * sc][G]; j, B = nearest(np.c_[X, 3 * Y], T); M = np.zeros((len(X), len(g))); R = np.arange(len(X)); L = np.searchsorted(g, G)
    for q in range(3): np.add.at(M, (R, L[j, q]), B[:, q] * wt)
    lam = .15 * np.sqrt((M ** 2).sum() / len(g)); Q = np.linalg.lstsq(np.r_[M, lam * np.eye(len(g))], np.r_[X * wt[:, None], lam * P[g]], rcond=None)[0]; return g, Q


def rect(Q):
    """least-area rectangle round 2-D points -> (origin, long axis, short axis, long, short)"""
    best = None
    for t in np.radians(np.arange(0, 90, 2.5)):
        a, b = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)]); x, y = Q @ a, Q @ b; w, h = np.ptp(x), np.ptp(y)
        if best is None or w * h < best[0] * (1 - 1e-6): best = (w * h, a, b, x.min(), y.min(), w, h)
    _, a, b, x0, y0, w, h = best; o = a * x0 + b * y0
    return (o, a, b, w, h) if w >= h else (o + a * w, b, -a, h, w)      # keeps the winding


def inside(Q, T):
    r = np.zeros(len(Q), bool)
    for a, b, c in T:
        d = lambda p, q: (q[0] - p[0]) * (Q[:, 1] - p[1]) - (q[1] - p[1]) * (Q[:, 0] - p[0]); x, y, z = d(a, b), d(b, c), d(c, a); r |= ((x >= 0) & (y >= 0) & (z >= 0)) | ((x <= 0) & (y <= 0) & (z <= 0))
    return r


def opaque(P, N, U, F, sc, alpha, ref, n=44):
    """the drawn part of a leaf: grid points on the texture that are opaque and on it -> (uv in world units, places, normals, cell) or None"""
    Q = U * sc; T = Q[F]; lo, hi = T.reshape(-1, 2).min(0), T.reshape(-1, 2).max(0); c = max(np.sqrt(np.prod(np.maximum(hi - lo, 1e-6)) / (n * n)), 1e-6); g = np.maximum(np.ceil((hi - lo) / c).astype(int), 1)
    if g.max() > 400: return None
    s, t = np.meshgrid(lo[0] + (np.arange(g[0]) + .5) * (hi[0] - lo[0]) / g[0], lo[1] + (np.arange(g[1]) + .5) * (hi[1] - lo[1]) / g[1], indexing='ij'); q = np.c_[s.ravel(), t.ravel()]; q = q[seen(q / sc, alpha, ref)]
    if len(q) < 12: return None
    a, e1, e2 = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]; ok = abs(det) > 1e-9
    if not ok.any(): return None
    a, e1, e2, det, G = a[ok], e1[ok], e2[ok], det[ok], F[ok]; r = q[:, None] - a; u = (r[..., 0] * e2[:, 1] - r[..., 1] * e2[:, 0]) / det; v = (e1[:, 0] * r[..., 1] - e1[:, 1] * r[..., 0]) / det; m = np.minimum(np.minimum(u, v), 1 - u - v); k = m.argmax(1); R = np.arange(len(q)); on = m[R, k] > -1e-6
    if ((m > 1e-3).sum(1)[on] > 1).mean() > .1 or on.sum() < 12: return None              # the leaf's own texture folds over: leave it to shrink()
    w = np.stack([1 - u - v, u, v], 2)[R, k][on]; return q[on], np.einsum('ij,ijk->ik', w, P[G[k[on]]]), unit(np.einsum('ij,ijk->ik', w, N[G[k[on]]])), c


def seen(uv, alpha, ref): H, W = alpha.shape; return alpha[np.floor(uv[:, 1] * H).astype(int) % H, np.floor(uv[:, 0] * W).astype(int) % W] >= ref * 255


def stray(poly, U, F, sc, alpha, ref, own):
    """opaque texture inside the card's outline that is not on this leaf, as a share of the leaf's own"""
    lo, hi = poly.min(0), poly.max(0); s, t = np.meshgrid(np.linspace(lo[0], hi[0], 50), np.linspace(lo[1], hi[1], 50), indexing='ij'); q = np.c_[s.ravel(), t.ravel()]; q = q[inside(q, np.array([[poly[0], poly[i], poly[i + 1]] for i in range(1, len(poly) - 1)]))]
    if not len(q): return 1.
    q = q[seen(q / sc, alpha, ref)]; i = inside(q, (U * sc)[F]) if len(q) else np.zeros(0, bool); return (~i).sum() / max(i.sum(), 1)


def inscribed(Q, ms):
    """the convex outline of 2-D points thinned to m corners, for each m: always the corner goes whose loss costs the least area -> {m: corners}"""
    from scipy.spatial import ConvexHull
    h = Q[ConvexHull(Q).vertices]; out = {}
    while len(h) >= 3:
        if len(h) in ms: out[len(h)] = h
        if len(h) == 3: break
        a, b, c = np.roll(h, 1, 0), h, np.roll(h, -1, 0); h = np.delete(h, abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]).argmin(), 0)
    return out


def strips(P, N, U, F, sc, alpha, ref, kmax=4):
    """-> [(error, corners, normals, uv, faces, is a strip)]: cards over the drawn part of the leaf. The error: how far its opaque points move (98 %)"""
    s0 = opaque(P, N, U, F, sc, alpha, ref)
    if s0 is None: return []
    Y, X, NN, cell = s0; pad = .5 * cell + .004 * np.ptp(Y, 0).max(); out = []; fnm = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]).sum(0)
    try: from scipy.spatial import ConvexHull; o, a, b, w, h = rect(Y[ConvexHull(Y).vertices])
    except Exception: return []
    o = o - pad * (a + b); w += 2 * pad; h += 2 * pad; Aw = len(Y) * cell * cell; s, t = (Y - o) @ a / w, (Y - o) @ b / h; aff = np.linalg.lstsq(np.c_[np.ones(len(s)), s, t], X, rcond=None)[0]

    def fit(k):
        z = np.clip(s * k, 0, k - 1e-9); i = z.astype(int); f = z - i; B = np.zeros((len(s), 2 * (k + 1))); r = np.arange(len(s))
        for di, wf in ((0, 1 - f), (1, f)): B[r, 2 * (i + di)] += wf * (1 - t); B[r, 2 * (i + di) + 1] += wf * t
        cs, ct = np.repeat(np.arange(k + 1) / k, 2), np.tile([0., 1.], k + 1); lam = .02 * np.sqrt(len(s) / (2 * k + 2)); I = lam * np.eye(2 * k + 2); C0 = np.c_[np.ones(2 * k + 2), cs, ct] @ aff
        C = np.linalg.lstsq(np.r_[B, I], np.r_[X, lam * C0], rcond=None)[0]; CN = unit(np.linalg.lstsq(np.r_[B, 5 * I], np.r_[NN, 5 * lam * np.tile(NN.mean(0), (2 * k + 2, 1))], rcond=None)[0]); return C, CN, cs, ct, np.percentile(np.linalg.norm(B @ C - X, axis=1), 98)

    def add(C, CN, CQ, fs, e, st):
        fs = np.array(fs); out.append((e, C, CN, CQ / sc, fs[:, ::-1] if np.cross(C[fs[:, 1]] - C[fs[:, 0]], C[fs[:, 2]] - C[fs[:, 0]]).sum(0) @ fnm < 0 else fs, st))
    if stray(np.array([o, o + a * w, o + a * w + b * h, o + b * h]), U, F, sc, alpha, ref, None) <= SPILL:
        for k in range(1, kmax + 1):
            if 2 * k >= len(F): break
            C, CN, cs, ct, e = fit(k); fs = []; d = lambda x, y: np.linalg.norm(C[x] - C[y])
            for j in range(k): p = (2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2); fs += [(p[0], p[1], p[2]), (p[0], p[2], p[3])] if d(p[0], p[2]) <= d(p[1], p[3]) else [(p[0], p[1], p[3]), (p[1], p[2], p[3])]
            q = C.reshape(-1, 2, 3); tw = np.linalg.norm(q[:-1, 0] - q[:-1, 1] - q[1:, 0] + q[1:, 1], axis=1).max() / 4; add(C, CN, o + cs[:, None] * a * w + ct[:, None] * b * h, fs, e + .5 * tw, True)
    # a flat or folded card of 3-6 corners inside the leaf's outline, brought to the leaf's own area. Unlike a rectangle it needs no alpha to have the
    # right size: far away the texture's small mips no longer cut a leaf out of its rectangle, and the plant would grow by half
    X5 = np.c_[X, Y]; Ao = len(Y) * cell * cell; A0 = area(np.c_[Q_(U, sc), np.zeros(len(U))], F).sum(); hq = inscribed(Y, (3, 4, 5, 6))
    for m, h_ in sorted(hq.items()):
        if m - 2 >= len(F): break
        ar = lambda q: abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1))) / 2; c = h_.mean(0); g = np.clip(np.sqrt(Ao / max(ar(h_), 1e-9)), .8, 1.4) if A0 < 1.7 * Ao else 1.; h2 = c + (h_ - c) * g
        if stray(h2, U, F, sc, alpha, ref, None) > 2 * SPILL: continue
        for k in (1, 2, 3):
            C, CN, *_ = fit(k); s1, t1 = (h2 - o) @ a / w, (h2 - o) @ b / h; z = np.clip(s1 * k, 0, k - 1e-9); i = z.astype(int); f = z - i; W = lambda V: ((V[2 * i] * (1 - t1)[:, None] + V[2 * i + 1] * t1[:, None]) * (1 - f)[:, None] + (V[2 * i + 2] * (1 - t1)[:, None] + V[2 * i + 3] * t1[:, None]) * f[:, None]); G, GN = W(C), unit(W(CN)); best = None
            for v0 in range(m if m > 3 else 1):
                fs = np.array([((v0) % m, (v0 + i_) % m, (v0 + i_ + 1) % m) for i_ in range(1, m - 1)]); e = np.percentile(tri_dist(X5[::3], np.c_[G, h2][fs]), 98)
                if best is None or e < best[0]: best = (e, fs)
            add(G, GN, h2, best[1], best[0], False)
            if m == 3: break
    # the same number of triangles: the card whose area is nearest the leaf's
    out.sort(key=lambda x: x[0]); return out


Q_ = lambda U, sc: U * sc


def pick(st, tol, Ao):
    """the cheapest card within tol, among equals the one nearest the leaf's own area"""
    ok = [x for x in st if x[0] <= tol]
    return min(ok, key=lambda x: len(x[4]) + 1.5 * abs(np.log(max(area(x[1], x[4]).sum(), 1e-9) / max(Ao, 1e-9)))) if ok else None


class Reducer:
    """reduces the leaves of one face set; equal leaves (same topology, uv and size) are worked out once"""
    def __init__(self, V, F, alpha, ref, big=160):
        P, U = V['position$0'][:, :3], V['texcoord$0'][:, :2]; self.V = V; self.alpha = alpha; self.ref = ref; _, first, w = np.unique(np.round(np.c_[P, U], 3), axis=0, return_index=True, return_inverse=True); F = first[w.ravel()[F]]
        F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]; c = charts(F, len(P)); self.L = [F[c == k] for k in range(c.max() + 1)]; self.big = big
        self.info = []
        for f in self.L:
            v = np.unique(f); r = np.searchsorted(v, f); sc = uv_scale(P[v], U[v], r); e = np.linalg.norm(P[f] - P[np.roll(f, -1, 1)], axis=2)
            self.info.append((v, r, sc, area(P, f).sum(), hash((r.tobytes(), np.round(U[v], 3).tobytes(), np.round(e / max(e.max(), 1e-9), 1).tobytes()))))
        self.mem = {}; self.lad = {}; self.st = {}; self.isst = set(); self.op = {}

    def ladder(self, tols):
        """work every leaf out at all these tolerances in one go"""
        self.tols = sorted(set(tols)); same = {}
        for k, (v, r, sc, A0, sig) in enumerate(self.info):
            P, U = self.V['position$0'][v][:, :3], self.V['texcoord$0'][v][:, :2]; key = (sig, round(float(np.log(max(A0, 1e-6))) * 8))
            if key not in same: same[key] = shrink(P, U, r, self.tols, sc) if len(r) > 1 else {x: r for x in self.tols}
            self.lad[k] = same[key]
            if self.alpha is not None and len(r) > 2: N = self.V['normal$0'][v][:, :3]; self.st[k] = strips(P, N, U, r, sc, self.alpha, self.ref); s0 = opaque(P, N, U, r, sc, self.alpha, self.ref) if self.st[k] else None; self.op[k] = len(s0[0]) * s0[3] ** 2 if s0 else A0
        self.kinds = len(same)

    def one(self, k, tol, area_keep=True, cards=True):
        """leaf k at this tolerance (one of ladder's) -> ({attribute: values}, faces)"""
        if (k, tol, cards) in self.mem: return self.mem[k, tol, cards]
        v, r, sc, A0, sig = self.info[k]; V = self.V; g = self.lad[k][tol]; st = pick(self.st.get(k, []), tol, self.op.get(k, A0)) if cards else None; U = V['texcoord$0'][v][:, :2]
        if st is not None and len(st[4]) < len(g):
            _, C, CN, CU, f, ist = st; self.isst |= {(k, tol, True)} if ist else set(); j = cKDTree(U[np.unique(r)] * sc).query(CU * sc)[1]; j = v[np.unique(r)[j]]; o = {a: V[a][j].copy() for a in V}; o['position$0'][:, :3] = C; o['normal$0'][:, :3] = CN; o['texcoord$0'][:, :2] = CU
            if 'tangent$0' in o: t = o['tangent$0'][:, :3]; o['tangent$0'][:, :3] = unit(t - (t * CN).sum(1, keepdims=True) * CN)
        else:
            P = V['position$0'][v][:, :3]; u = np.unique(g); f = np.searchsorted(u, g); o = {a: V[a][v[u]].copy() for a in V}
            if area_keep and len(g) < len(r):
                Q = refit(P, U, r, g, sc)[1]
                if np.linalg.norm(Q - P[u], axis=1).max() < 3 * tol: o['position$0'][:, :3] = Q
                p = o['position$0'][:, :3]; A1 = area(p, f).sum(); c = p[f].mean((0, 1)); o['position$0'][:, :3] = c + (p - c) * (np.clip(np.sqrt(A0 / A1), .97, 1.06) if A1 > 0 else 1)
        self.mem[k, tol, cards] = (o, f); return o, f

    def all(self, tol, **kw): return [self.one(k, tol, **kw) for k in range(len(self.L))]


def grown(o, f, g, strip=False, crop=True):
    """a leaf made larger or smaller about its middle; a long one (3 to 1 and more) only in its width, a strip pair by pair. crop: the card's outline moves
    over the texture, the picture on it stays as large as it was (so the same small mip is drawn, and far grass neither fills in nor vanishes);
    else the picture grows with it (thin())"""
    if g == 1: return o, f
    o = {a: v.copy() for a, v in o.items()}; p = o['position$0'][:, :3]; u = o['texcoord$0'][:, :2]; X = np.c_[p, u]; c = (X.min(0) + X.max(0)) / 2
    if strip: a, b = p[::2], p[1::2]; m = (a + b) / 2; l = np.linalg.norm(np.diff(m, axis=0), axis=1).sum(); w = np.linalg.norm(a - b, axis=1).mean()
    else: e = np.linalg.svd(p - p.mean(0), full_matrices=False); l, w = e[1][0], e[1][1]
    if l < 3 * w: q = c + (X - c) * g
    elif strip: m = np.repeat((X[::2] + X[1::2]) / 2, 2, 0); q = m + (X - m) * g
    else: B = np.c_[(p - p.mean(0)) @ e[2][0], np.ones(len(p))]; s = B @ np.linalg.lstsq(B, X, rcond=None)[0]; q = s + (X - s) * g
    o['position$0'][:, :3] = q[:, :3]
    if crop: o['texcoord$0'][:, :2] = q[:, 3:]
    return o, f


def groups(cen, size, k, seed, zw=1.):
    """-> list of index arrays: neighbours of about the same size, about k each"""
    s = np.log(np.maximum(size, 1e-3)); d = np.median(cKDTree(cen).query(cen, k=min(len(cen), 7))[0][:, 1:]); Y = np.c_[cen, s[:, None] * d * 2 * zw]; T = cKDTree(Y); left = np.ones(len(cen), bool); out = []; r = np.random.default_rng(seed)
    for i in r.permutation(len(cen)):
        if left[i]: q = np.atleast_1d(T.query(Y[i], k=min(len(cen), int(np.ceil(k)) * 8))[1]); q = q[left[q]][:k]; left[q] = False; out.append(q)
    return out


def join(parts):
    """[(attributes, faces)] -> (V, F)"""
    if not parts: return None
    b = np.cumsum([0] + [len(o['position$0']) for o, _ in parts[:-1]]); return {a: np.concatenate([o[a] for o, _ in parts]) for a in parts[0][0]}, np.concatenate([f + x for (_, f), x in zip(parts, b)])
