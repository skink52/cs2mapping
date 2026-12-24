"""Far LODs for plants (and hard props): leaves become cards, stems become tubes, and a step is written only where a picture test cannot see it.

For whom: anyone with a CS2 plant whose far LODs are missing, too heavy, or pop. Ordinary decimation (lod_decimate.py) is for solid props:
it shreds leaves, because a leaf is a separate bent strip of 5-70 triangles with an alpha texture.

usage: python create/foliage_lod.py <folder>              every .vmdl in the folder: shows the LODs it would make (dry run, writes nothing)
       python create/foliage_lod.py <folder> --write      writes <name>_far1.smd .. and the new LOD list into the .vmdl; then compile the model
       python create/foliage_lod.py <plant.smd> [--tex material=colour.png,alpha.png] [--write]      one mesh, no vmdl: prints the thresholds to set
       python create/foliage_lod.py --selftest            under a minute, no other files needed
options: --only name,name      of a folder
         --kind auto|foliage|hard   auto: foliage when a material is alpha-tested, else hard (edge collapse, needs `pip install fast_simplification`)
         --distances 864,1296,1872,2592,3744   where a step may start for plants, world units at 1080p; at most --steps 3 are made
         --unit 14.4           world units per switch_threshold unit (below)
         --thin auto|on|off    may whole leaves go? auto: from 60 leaves on, where the middle leaf is under 6 pixels; the rest grow to cover for them
         --drop-old            forget the vmdl's present far LODs; without it one stays where it draws fewer triangles than ours, passing or not.
                               Try it when a present step already thins the plant: then nothing can look like that step and like LOD0 as well
         --addon <root>        the folder holding models/ and materials/ (found from the vmdl's place when it is under models/)
         --out <dir>           write only the new files there instead of beside the input; --sheets <dir>: before | after | difference pictures; --report x.json

How (plants; sizes are in pixels at the switch distance):
  leaves   every leaf (a piece connected in place and UV) keeps its place, size and its own piece of the texture. It becomes the cheaper of
           a card (1-4 quads over its drawn part, or 3-6 corners inside its outline, fitted to the bend; not where a neighbour on the atlas
           would show in it) and an edge collapse; neither may move a point of the leaf OR of the picture on it by more than the tolerance.
  stems    closed shells become tubes of 3-8 sides round their skeleton, width kept; what is no tube goes through edge collapse
           (fast_simplification; without it such pieces stay as they are, and you are told)
  thinning of k neighbouring leaves of about one size some stay and grow, so the leaf area stays
  Nine tolerances are tried from coarse to fine; the leaves are scaled a little until the covered area is right (midway
  between LOD0's and the step before's); the cheapest candidate that
  lod_gate.py cannot tell from the step before (and, more loosely, from LOD0) is taken. No candidate passes: no step there. A step has to
  save 30 %. Every step is made from LOD0, so errors don't add up.
Hard props: collapsed to 50 / 25 / 12 / 5 % from LOD0, normals remade, UVs laid on again; each starts at the first threshold that passes.

Distance: CS2 switches at threshold x K, K = 14.4 u at 1920 x 1080 (19.2 at 1440p: later in units, the same in pixels). K is read from
ValveResourceFormat's code and NOT calibrated in game. Should you measure another one, give it as --unit: plant steps stay at the same
distances and get other thresholds; compile the models and then the map (merged props carry their own distances). Don't multiply thresholds instead: the meshes are made for their distance.

Limits: SMD only, one bone: a plant skinned to several is refused, and painted wind (vertex colours) isn't in an SMD at all. One
mesh per LOD; the vmdl in the form modelio.py / lod_decimate.py write (else it is refused). A present step that ours replaces leaves the
vmdl: keep a copy, a later run can't bring it back. No step nearer than twice the model's half diagonal: give trees later --distances. Lightmapped props: every LOD costs lightmap space, use --steps 1 or 2.
Time: about 2 minutes for a bush of 8,000 triangles, much longer for a tree with thousands of different leaves.

How far checked: Unit tested on synthetic plants (--selftest). The method (these leaf, stem and gate rules, on a GPU, reading DMX as well)
was used on 40 real plants of one map: 37 got 75 new steps, for 3 none passed. Simulated only: rendered pictures and counted triangles. This
rewrite for the CPU was tried on one of them (a dry run: 669 triangles from threshold 60, 458 from 260; the GPU one had made 728 at 60 and 484 at
180). Nothing from either has been looked at in CS2.
Imports lod_gate.py and lod_decimate.py (SMD, vmdl, UV charts) from its own folder. Needs numpy, scipy, Pillow.
AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE)."""
import argparse, json, math, os, re, sys, time
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import ConvexHull, QhullError, cKDTree
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path: sys.path.insert(0, _HERE)                 # siblings from this folder, also under python -I
import lod_decimate as LD
import lod_gate as LG

DISTANCES = (864., 1296., 1872., 2592., 3744.); GAIN = .7           # a step may have this share of the step before
# leaf and stem tolerance in pixels, from the fewest triangles to the most
TOLS = ((2.6, 1.4), (2., 1.), (1.5, 1.), (1.2, .6), (1., .6), (.8, .6), (.65, .4), (.5, .4), (.35, .4)); KEEP = (.7, .5, .35)
# (cards allowed, covered area kept by moving the outline over the texture / by scaling the leaf)
MODES = ((True, True), (True, False), (False, False), (False, True))
THIN_LEAVES, THIN_PX = 60, 6.
SPILL = .04                                 # of the leaf's own drawn area may be a neighbour's texture inside a card
BIG = 400                                   # a connected leaf sheet of more faces than this goes through the edge collapse
HARD_KEEP = (.5, .25, .12, .05); HARD_MIN = 500; CREASE = 50.
TAG = '_far'
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
NOTES = set()


def note(s):
    if s not in NOTES: NOTES.add(s); print('note: ' + s)


def simplifier():
    """fast_simplification or None (told once)"""
    try: import fast_simplification; return fast_simplification
    except ImportError:
        note('fast_simplification is not installed (pip install fast_simplification): stems that are no plain tubes keep their triangles, hard props get no LODs')
        return None


# ---------------------------------------------------------------- small geometry
def cross_f(P, F): return np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
def area(P, F): return np.linalg.norm(cross_f(P, F), axis=1) / 2
def proper(F): return F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
def edges(F): return np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)


def weld(P):
    _, first, w = np.unique(np.round(P, 3), axis=0, return_index=True, return_inverse=True); return P[first], w.ravel()


def pieces(F, n):
    """connected piece of each face"""
    if not len(F): return np.zeros(0, int)
    g = coo_matrix((np.ones(F.size), (np.repeat(np.arange(len(F)), 3), F.ravel())), shape=(len(F), n)).tocsr()
    return connected_components(g @ g.T, directed=False)[1]


def clean(X, fm):
    """corner rows without broken faces, all normals unit length -> (X, fm, faces dropped, normals mended). A zero normal (opposite faces averaged
    on a thin part, or missing in the source) becomes its face's"""
    ok = np.isfinite(X).all((1, 2)); X, fm = X[ok], fm[ok]; n = LG.cross(X[:, :, :3]); l = np.linalg.norm(n, axis=1); ok2 = l > 1e-6
    X, fm, n = X[ok2].copy(), fm[ok2], unit(n[ok2])
    m = np.linalg.norm(X[:, :, 3:6], axis=2); bad = m < .5
    X[:, :, 3:6] = np.where(bad[..., None], n[:, None], X[:, :, 3:6] / np.maximum(m, 1e-9)[..., None])
    return X, fm, int((~ok).sum() + (~ok2).sum()), int(bad.sum())


def nearest(X, T, kind='dist'):
    """points X (n, d) against triangles T (m, 3, d): the least distance (n,), or with kind='where' (triangle, barycentric weights)"""
    a, e1, e2 = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; d11, d12, d22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)
    r = X[:, None] - a[None]; p1, p2 = (r * e1).sum(2), (r * e2).sum(2); det = np.maximum(d11 * d22 - d12 * d12, 1e-12)
    w1, w2 = (d22 * p1 - d12 * p2) / det, (d11 * p2 - d12 * p1) / det
    u, v = np.clip(p1 / np.maximum(d11, 1e-12), 0, 1), np.clip(p2 / np.maximum(d22, 1e-12), 0, 1)
    s = np.clip((p2 - p1 + d11 - d12) / np.maximum(d11 - 2 * d12 + d22, 1e-12), 0, 1); z = 0 * u
    # inside, and the three edges
    A, B = np.stack([w1, u, z, 1 - s]), np.stack([w2, z, v, s])
    f = (r * r).sum(2) - 2 * A * p1 - 2 * B * p2 + A * A * d11 + 2 * A * B * d12 + B * B * d22; f[0][(w1 < 0) | (w2 < 0) | (w1 + w2 > 1)] = np.inf
    if kind == 'dist': return np.sqrt(np.maximum(f.min((0, 2)), 0))
    k = f.min(0).argmin(1); i = np.arange(len(X)); q = f[:, i, k].argmin(0)
    return k, np.stack([1 - A[q, i, k] - B[q, i, k], A[q, i, k], B[q, i, k]], 1)


def uv_scale(P, U, F):
    """world units per UV unit along u and v"""
    e1, e2, a, b = P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]], U[F[:, 1]] - U[F[:, 0]], U[F[:, 2]] - U[F[:, 0]]
    d = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]; ok = abs(d) > 1e-10
    if not ok.any(): return np.ones(2)
    du, dv = (e1 * b[:, 1:] - e2 * a[:, 1:])[ok] / d[ok, None], (e2 * a[:, :1] - e1 * b[:, :1])[ok] / d[ok, None]; w = area(P, F)[ok] + 1e-9
    return np.array([(np.linalg.norm(x, axis=1) * w).sum() / w.sum() for x in (du, dv)])


# ---------------------------------------------------------------- leaves: edge collapse
def shrink(P, U, F, tols, sc):
    """half-edge collapses while every vertex of the leaf stays within tol of the new mesh, place and picture counted together (x, y, z, u, v in world
    units), so the picture doesn't slide. One run, cheapest collapse first -> {tol: faces}"""
    X = np.c_[P, U * sc]; F = F[area(P, F) > 1e-9]; tols = sorted(tols); snap = {}; tol = tols[-1]; top = 0.
    if len(F) <= 1: return {x: F for x in tols}
    # G[v]: the vertices v has swallowed
    uo = lambda f: (U[f[:, 1], 0] - U[f[:, 0], 0]) * (U[f[:, 2], 1] - U[f[:, 0], 1]) - (U[f[:, 1], 1] - U[f[:, 0], 1]) * (U[f[:, 2], 0] - U[f[:, 0], 0])
    G = [np.zeros(0, int)] * len(P); has = lambda f, a: (f == a).any(1)

    def local(a, b):
        """error near a when it goes into b"""
        t = F[has(F, a)]; g = np.where(t == a, b, t); k = (g[:, 0] != g[:, 1]) & (g[:, 1] != g[:, 2]) & (g[:, 2] != g[:, 0]); g0, g = t[k], g[k]
        if len(g):
            n0, n1 = cross_f(P, g0), cross_f(P, g)
            # a face turns over
            if ((n0 * n1).sum(1) <= .2 * np.linalg.norm(n0, axis=1) * np.linalg.norm(n1, axis=1)).any() or (uo(g0) * uo(g) < 0).any():
                return np.inf
        near = np.concatenate([g, F[has(F, b) & ~has(F, a)]]); return nearest(X[np.r_[a, G[a]].astype(int)], X[near]).max() if len(near) else np.inf
    E = np.unique(edges(F), axis=0); cost = {}
    for a, b in np.concatenate([E, E[:, ::-1]]).tolist(): cost[a, b] = local(a, b)
    while len(F) > 1 and cost:
        k = min(cost, key=cost.get); a, b = k
        if cost[k] > tol: break
        g = proper(np.where(F == a, b, F))
        if not len(g): cost[k] = np.inf; continue
        ring = np.unique(F[has(F, a)]); full = nearest(X[np.unique(np.concatenate([[a]] + [G[v] for v in ring])).astype(int)], X[g]).max()
        # worse than it looked: back into the queue
        if full > max(cost[k], 1e-6) * 1.02 + 1e-6:
            cost[k] = np.inf if full > tol else full; continue
        for x in tols:
            if x < max(full, top) and x not in snap: snap[x] = F
        top = max(top, full); F = g; G[b] = np.unique(np.r_[G[b], a, G[a]]).astype(int); ring = set(ring.tolist()) - {a}
        cost = {e: c for e, c in cost.items() if a not in e}; live = set()
        for t in F.tolist():
            for i in range(3):
                for e in ((t[i], t[i - 1]), (t[i - 1], t[i])):
                    live.add(e)
                    if (e[0] in ring or e[1] in ring): cost[e] = None
        cost = {e: local(*e) if c is None else c for e, c in cost.items() if e in live}
    for x in tols: snap.setdefault(x, F)
    return snap


def refit(P, U, F, G, sc):
    """new places for the vertices G keeps, so that the surface lies on the old one on average (a collapse alone cuts every outer curve): least
    squares over samples of the old faces, each against the new face that shows its piece of the texture"""
    a = area(P, F); n = np.clip(np.ceil(a / max(a.sum() / 150, 1e-9)), 1, 12).astype(int); k = np.repeat(np.arange(len(F)), n)
    i = np.arange(len(k)) - np.repeat(np.cumsum(n) - n, n); s = np.sqrt((i + .5) / n[k]); v = (i * .618034) % 1
    W = np.stack([1 - s, s * (1 - v), s * v], 1); wt = np.sqrt(a[k] / n[k] + 1e-9); c = np.unique(F); Q = U * sc
    X = np.r_[np.einsum('ij,ijk->ik', W, P[F[k]]), P[c]]; Y = np.r_[np.einsum('ij,ijk->ik', W, Q[F[k]]), Q[c]]
    wt = np.r_[wt, np.full(len(c), .5 * np.median(wt))]; g = np.unique(G); j, B = nearest(np.c_[X, 3 * Y], np.c_[P, 3 * Q][G], 'where')
    M = np.zeros((len(X), len(g))); L = np.searchsorted(g, G)
    for q in range(3): np.add.at(M, (np.arange(len(X)), L[j, q]), B[:, q] * wt)
    lam = .15 * np.sqrt((M ** 2).sum() / len(g))
    return np.linalg.lstsq(np.r_[M, lam * np.eye(len(g))], np.r_[X * wt[:, None], lam * P[g]], rcond=None)[0]


# ---------------------------------------------------------------- leaves: cards
def rect(Q):
    """least-area rectangle round 2-D points -> (origin, long axis, short axis, long, short), right-handed"""
    best = None
    for t in np.radians(np.arange(0, 90, 2.5)):
        a, b = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)]); x, y = Q @ a, Q @ b; w, h = np.ptp(x), np.ptp(y)
        if best is None or w * h < best[0] * (1 - 1e-6): best = (w * h, a, b, x.min(), y.min(), w, h)
    _, a, b, x0, y0, w, h = best; o = a * x0 + b * y0; return (o, a, b, w, h) if w >= h else (o + a * w, b, -a, h, w)


def inside(Q, T):
    r = np.zeros(len(Q), bool); d = lambda p, q: (q[0] - p[0]) * (Q[:, 1] - p[1]) - (q[1] - p[1]) * (Q[:, 0] - p[0])
    for a, b, c in T: x, y, z = d(a, b), d(b, c), d(c, a); r |= ((x >= 0) & (y >= 0) & (z >= 0)) | ((x <= 0) & (y <= 0) & (z <= 0))
    return r


def drawn(P, N, U, F, sc, mat, n=44):
    """the drawn part of a leaf: grid points on the texture that are opaque and on it -> (UV in world units, places, normals, cell size) or None"""
    T = (U * sc)[F]; lo, hi = T.reshape(-1, 2).min(0), T.reshape(-1, 2).max(0); c = max(np.sqrt(np.prod(np.maximum(hi - lo, 1e-6)) / (n * n)), 1e-6)
    g = np.maximum(np.ceil((hi - lo) / c).astype(int), 1)
    if g.max() > 400: return None
    s, t = np.meshgrid(*[lo[k] + (np.arange(g[k]) + .5) * (hi[k] - lo[k]) / g[k] for k in (0, 1)], indexing='ij'); q = np.c_[s.ravel(), t.ravel()]
    q = q[mat.seen(q / sc)]; a, e1, e2 = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    ok = abs(det) > 1e-9
    if len(q) < 12 or not ok.any(): return None
    a, e1, e2, det, G = a[ok], e1[ok], e2[ok], det[ok], F[ok]; r = q[:, None] - a; u = (r[..., 0] * e2[:, 1] - r[..., 1] * e2[:, 0]) / det
    v = (e1[:, 0] * r[..., 1] - e1[:, 1] * r[..., 0]) / det; w = np.stack([1 - u - v, u, v], 2); m = w.min(2); k = m.argmax(1); R = np.arange(len(q))
    on = m[R, k] > -1e-6
    if on.sum() < 12 or ((m > 1e-3).sum(1)[on] > 1).mean() > .1: return None              # the leaf's texture folds over itself: left to shrink()
    w = w[R, k][on]; G = G[k[on]]; return q[on], np.einsum('ij,ijk->ik', w, P[G]), unit(np.einsum('ij,ijk->ik', w, N[G])), c


def stray(poly, U, F, sc, mat):
    """drawn texture inside a card's outline that isn't this leaf's, as a share of the leaf's own"""
    lo, hi = poly.min(0), poly.max(0); s, t = np.meshgrid(np.linspace(lo[0], hi[0], 50), np.linspace(lo[1], hi[1], 50), indexing='ij')
    q = np.c_[s.ravel(), t.ravel()]; q = q[inside(q, [(poly[0], poly[i], poly[i + 1]) for i in range(1, len(poly) - 1)])]; q = q[mat.seen(q / sc)]
    i = inside(q, (U * sc)[F]); return (~i).sum() / max(i.sum(), 1) if len(q) else 1.


def inscribed(Q, ms=(3, 4, 5, 6)):
    """convex outline of 2-D points thinned to m corners, for each m: the corner goes whose loss costs the least area"""
    h = Q[ConvexHull(Q).vertices]; out = {}
    while True:
        if len(h) in ms: out[len(h)] = h
        if len(h) <= 3: return out
        a, c = np.roll(h, 1, 0), np.roll(h, -1, 0); h = np.delete(h, abs((h - a)[:, 0] * (c - a)[:, 1] - (h - a)[:, 1] * (c - a)[:, 0]).argmin(), 0)


def cards(P, N, U, F, sc, mat):
    """-> ([(error, corners, normals, UVs, faces, is a strip)], drawn area). The error: how far the leaf's drawn points move (98 %)"""
    s0 = drawn(P, N, U, F, sc, mat)
    if s0 is None: return [], None
    Y, X, NN, cell = s0; pad = .5 * cell + .004 * np.ptp(Y, 0).max(); out = []; way = cross_f(P, F).sum(0); Ao = len(Y) * cell * cell
    try: o, a, b, w, h = rect(Y[ConvexHull(Y).vertices]); outline = inscribed(Y)
    except QhullError: return [], Ao
    o = o - pad * (a + b); w += 2 * pad; h += 2 * pad; s, t = (Y - o) @ a / w, (Y - o) @ b / h
    flat = np.linalg.lstsq(np.c_[np.ones(len(s)), s, t], X, rcond=None)[0]

    def weights(s, t, k):
        z = np.clip(s * k, 0, k - 1e-9); i = z.astype(int); f = z - i; B = np.zeros((len(s), 2 * (k + 1))); r = np.arange(len(s))
        for di, wf in ((0, 1 - f), (1, f)): B[r, 2 * (i + di)] += wf * (1 - t); B[r, 2 * (i + di) + 1] += wf * t
        return B

    def fit(k):
        """a strip of k quads over the rectangle, by least squares"""
        B = weights(s, t, k); cs, ct = np.repeat(np.arange(k + 1) / k, 2), np.tile([0., 1.], k + 1); m = 2 * k + 2; lam = .02 * np.sqrt(len(s) / m)
        I = lam * np.eye(m); C = np.linalg.lstsq(np.r_[B, I], np.r_[X, lam * (np.c_[np.ones(m), cs, ct] @ flat)], rcond=None)[0]
        CN = unit(np.linalg.lstsq(np.r_[B, 5 * I], np.r_[NN, 5 * lam * np.tile(NN.mean(0), (m, 1))], rcond=None)[0])
        return C, CN, cs, ct, np.percentile(np.linalg.norm(B @ C - X, axis=1), 98)

    def add(e, C, CN, Q, fs, strip):
        fs = np.array(fs); out.append((float(e), C, CN, Q / sc, fs[:, ::-1] if cross_f(C, fs).sum(0) @ way < 0 else fs, strip))
    if stray(np.array([o, o + a * w, o + a * w + b * h, o + b * h]), U, F, sc, mat) <= SPILL:
        for k in range(1, 5):
            if 2 * k >= len(F): break
            C, CN, cs, ct, e = fit(k); fs = []; d = lambda x, y: np.linalg.norm(C[x] - C[y])
            for j in range(k):
                p = (2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2)
                fs += [(p[0], p[1], p[2]), (p[0], p[2], p[3])] if d(p[0], p[2]) <= d(p[1], p[3]) else [(p[0], p[1], p[3]), (p[1], p[2], p[3])]
            q = C.reshape(-1, 2, 3); twist = np.linalg.norm(q[:-1, 0] - q[:-1, 1] - q[1:, 0] + q[1:, 1], axis=1).max() / 4
            add(e + .5 * twist, C, CN, o + cs[:, None] * a * w + ct[:, None] * b * h, fs, True)
    # a card of 3-6 corners inside the outline, brought to the leaf's own area: it needs no alpha to have the right size, and far away the small mips no
    # longer cut a leaf out of a rectangle (the plant would grow by half)
    X5 = np.c_[X, Y]; full = area(np.c_[U * sc, np.zeros(len(U))], F).sum()
    ar = lambda q: abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1))) / 2
    for m, hq in sorted(outline.items()):
        if m - 2 >= len(F): break
        c = hq.mean(0); hq = c + (hq - c) * (np.clip(np.sqrt(Ao / max(ar(hq), 1e-9)), .8, 1.4) if full < 1.7 * Ao else 1.)
        if stray(hq, U, F, sc, mat) > 2 * SPILL: continue
        for k in (1, 2, 3) if m > 3 else (1,):
            C, CN = fit(k)[:2]; B = weights((hq - o) @ a / w, (hq - o) @ b / h, k); G, GN = B @ C, unit(B @ CN)
            fans = [np.array([(v0, (v0 + i) % m, (v0 + i + 1) % m) for i in range(1, m - 1)]) for v0 in range(m if m > 3 else 1)]
            e = [np.percentile(nearest(X5[::3], np.c_[G, hq][f]), 98) for f in fans]; j = int(np.argmin(e)); add(e[j], G, GN, hq, fans[j], False)
    return out, Ao


class Leaves:
    """the leaves of one material; equal ones (same topology, UVs and shape) are collapsed once. X: corner rows (n, 3, 8)"""
    def __init__(self, X, mat):
        # a leaf that has faces on both sides with one set of UVs is two leaves back to back: the UVs of the two sides run opposite ways round
        C = X.reshape(-1, 8); side = np.repeat(np.where(LG.uv_area2(X) < 0, -1., 1.), 3)
        _, first, w = np.unique(np.round(np.c_[C[:, :3], C[:, 6:], side], 4), axis=0, return_index=True, return_inverse=True)
        F = proper(w.ravel().reshape(-1, 3)); V = C[first]; c = pieces(F, len(V)); self.mat, self.L = mat, []
        order = np.argsort(c, kind='stable'); cut = np.searchsorted(c[order], np.arange(c.max() + 2 if len(c) else 1))
        for k in range(len(cut) - 1): f = F[order[cut[k]:cut[k + 1]]]; v = np.unique(f); self.L.append((V[v], np.searchsorted(v, f)))
        self.sc = [uv_scale(v[:, :3], v[:, 6:], f) for v, f in self.L]; self.area = np.array([area(v[:, :3], f).sum() for v, f in self.L])
        self.mid = np.array([v[:, :3].mean(0) for v, _ in self.L]).reshape(-1, 3); self.mem = {}

    def prepare(self, tols):
        self.tols = sorted(set(tols)); same = {}; self.low, self.card = [], []
        for (v, f), sc, A in zip(self.L, self.sc, self.area):
            P, U = v[:, :3], v[:, 6:]; e = np.linalg.norm(P[f] - P[np.roll(f, -1, 1)], axis=2)
            key = (f.tobytes(), np.round(U, 3).tobytes(), np.round(e / max(e.max(), 1e-9), 1).tobytes(), round(math.log(max(A, 1e-6)) * 8))
            if key not in same: same[key] = shrink(P, U, f, self.tols, sc)
            self.low.append(same[key])
            self.card.append(cards(P, v[:, 3:6], U, f, sc, self.mat) if self.mat.ref is not None and self.mat.mips is not None and len(f) > 2 else ([], None))

    def one(self, k, tol, use_cards):
        """leaf k -> (vertex rows (n, 8), faces, is a strip)"""
        key = (k, tol, use_cards)
        if key in self.mem: return self.mem[key]
        # among equals the one nearest the leaf's own area
        v, f = self.L[k]; g = self.low[k][tol]; st, Ao = self.card[k]; Ao = Ao or self.area[k]
        st = [x for x in st if x[0] <= tol] if use_cards else []
        best = min(st, key=lambda x: len(x[4]) + 1.5 * abs(math.log(max(area(x[1], x[4]).sum(), 1e-9) / Ao))) if st else None
        if best and len(best[4]) < len(g): r = np.c_[best[1], best[2], best[3]], best[4], best[5]
        else:
            u = np.unique(g); o = v[u].copy()
            if len(g) < len(f):
                Q = refit(v[:, :3], v[:, 6:], f, g, self.sc[k])
                if np.linalg.norm(Q - v[u, :3], axis=1).max() < 3 * tol: o[:, :3] = Q
                h = np.searchsorted(u, g); A1 = area(o[:, :3], h).sum(); c = o[h][:, :, :3].mean((0, 1))
                o[:, :3] = c + (o[:, :3] - c) * (np.clip(math.sqrt(self.area[k] / A1), .97, 1.06) if A1 > 0 else 1)
            r = o, np.searchsorted(u, g), False
        self.mem[key] = r; return r

    def thinned(self, keep, seed):
        """of every group of neighbours of about one size some stay -> {leaf: factor it grows by, the area of the group stays}"""
        size = np.log(np.maximum(np.sqrt(self.area), 1e-3)); n = len(size); k = int(round(1 / keep)) if keep <= .5 else 3
        d = np.median(cKDTree(self.mid).query(self.mid, k=min(n, 7))[0][:, 1:]); T = cKDTree(np.c_[self.mid, size * d * 2]); left = np.ones(n, bool)
        r = np.random.default_rng(seed); out = {}
        for i in r.permutation(n):
            if not left[i]: continue
            g = np.atleast_1d(T.query(T.data[i], k=min(n, k * 8))[1]); g = g[left[g]][:k]; left[g] = False; m = max(1, int(round(len(g) * keep)))
            A = self.area[g] + 1e-9; j = r.choice(g, m, replace=False, p=A / A.sum()); f = math.sqrt(A.sum() / (self.area[j] + 1e-9).sum())
            out.update({int(x): f for x in j})
        return out


def grown(v, f, strip, g, crop):
    """a leaf made larger or smaller about its middle, a long one (3 to 1) only in its width. crop: the outline moves over the texture and the
    picture on it keeps its size; else the picture grows with it"""
    if g == 1 or len(v) < 3: return v
    X = v[:, [0, 1, 2, 6, 7]]; p = X[:, :3]; o = v.copy()
    if strip:
        m = (X[::2] + X[1::2]) / 2; l = np.linalg.norm(np.diff(m[:, :3], axis=0), axis=1).sum(); w = np.linalg.norm(p[::2] - p[1::2], axis=1).mean()
    else: e = np.linalg.svd(p - p.mean(0), full_matrices=False); l, w = e[1][0], e[1][1]
    if l < 3 * w: c = (X.min(0) + X.max(0)) / 2; q = c + (X - c) * g
    elif strip: m = np.repeat(m, 2, 0); q = m + (X - m) * g
    else: B = np.c_[(p - p.mean(0)) @ e[2][0], np.ones(len(p))]; m = B @ np.linalg.lstsq(B, X, rcond=None)[0]; q = m + (X - m) * g
    o[:, :3] = q[:, :3]
    if crop: o[:, 6:] = q[:, 3:]
    return o


# ---------------------------------------------------------------- stems
def subdivide(P, F, h):
    """every edge longer than h halved in all its faces at once"""
    for _ in range(12):
        ue, inv = np.unique(np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1), axis=0, return_inverse=True)
        inv = inv.ravel().reshape(-1, 3); far = np.linalg.norm(P[ue[:, 0]] - P[ue[:, 1]], axis=1) > h
        if not far.any(): break
        mid = np.full(len(ue), -1); mid[far] = len(P) + np.arange(far.sum()); P = np.concatenate([P, (P[ue[far, 0]] + P[ue[far, 1]]) / 2])
        M = mid[inv]; k = (M >= 0).sum(1); out = [F[k == 0]]; tri = lambda *c: out.append(np.stack(c, 1))
        f, m = F[k == 3], M[k == 3]; tri(f[:, 0], m[:, 0], m[:, 2]); tri(m[:, 0], f[:, 1], m[:, 1]); tri(m[:, 2], m[:, 1], f[:, 2]); out.append(m)
        f, m = F[k == 1], M[k == 1]; r = (m >= 0).argmax(1); g = lambda x, i: x[np.arange(len(x)), (r + i) % 3]; tri(g(f, 0), g(m, 0), g(f, 2))
        tri(g(m, 0), g(f, 1), g(f, 2))
        f, m = F[k == 2], M[k == 2]; r = (m < 0).argmax(1); tri(g(m, 1), g(f, 2), g(m, 2)); tri(g(f, 0), g(f, 1), g(m, 1))
        tri(g(f, 0), g(m, 1), g(m, 2)); F = np.concatenate(out)
    return P, F


def skeleton(P, F, h):
    """one connected shell -> (centres, radii, parent, children, reach): bands of equal walking distance from one end, each loop of a band a node;
    reach: how far a node's points go past its centre along the stem"""
    P, w = weld(P); P, F = subdivide(P, proper(w[F]), h * .75); n = len(P); E = np.unique(edges(F), axis=0)
    L = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1)
    G = coo_matrix((np.r_[L, L], (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(n, n)).tocsr()
    walk = lambda s: dijkstra(G, indices=s, min_only=True)
    # the two ends of the longest way; seen from the other end an end is a level ring, whatever its shape
    a = walk([int(P[:, 2].argmin())]); d1 = walk([int(np.where(np.isfinite(a), a, -1).argmax())]); r1 = np.nonzero(d1 > d1.max() - .5 * h)[0]
    d2 = walk(r1); r2 = np.nonzero(d2 > d2.max() - .5 * h)[0]; g = walk(r1 if P[r1, 2].mean() < P[r2, 2].mean() else r2)
    band = np.floor(g / h).astype(int); same = band[E[:, 0]] == band[E[:, 1]]; e = E[same]
    nn, node = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
    va = np.zeros(n); np.add.at(va, F.ravel(), np.repeat(area(P, F) / 3, 3)); va = np.maximum(va, 1e-6); W = np.bincount(node, va, nn)
    C = np.stack([np.bincount(node, P[:, i] * va, nn) for i in range(3)], 1) / W[:, None]; nb = np.zeros(nn, int); nb[node] = band
    par = np.full(nn, -1); links = {}
    for a, b in np.stack([node[E[~same, 0]], node[E[~same, 1]]], 1).tolist():
        if nb[a] > nb[b]: a, b = b, a
        links[b, a] = links.get((b, a), 0) + 1
    for (b, a), v in sorted(links.items(), key=lambda x: x[1]): par[b] = a                    # the lower band it touches most
    kids = [[] for _ in range(nn)]; R = np.zeros(nn); reach = np.zeros(nn); order = np.argsort(node, kind='stable')
    cut = np.searchsorted(node[order], np.arange(nn + 1))
    for q in range(nn):
        if par[q] >= 0: kids[par[q]].append(q)
    for q in range(nn):
        p = P[order[cut[q]:cut[q + 1]]]; k = max(kids[q], key=lambda z: W[z]) if kids[q] else q; ax = C[k] - C[par[q] if par[q] >= 0 else q]
        ax = unit(ax) if np.linalg.norm(ax) > 1e-3 else np.array([0, 0, 1.]); u = unit(np.cross(ax, [.3, .9, .2])); v = np.cross(ax, u)
        s = np.stack([p @ u, p @ v], 1)
        try: R[q] = ConvexHull(s).area / (2 * np.pi)                                            # .area of a 2-D hull is its perimeter
        except (QhullError, ValueError): R[q] = np.linalg.norm(s - s.mean(0), axis=1).max()
        reach[q] = np.abs((p - C[q]) @ ax).max()
    return C, R, par, kids, reach


def limbs(C, R, par, kids):
    """root-to-tip chains of nodes: the fattest, longest child goes on, every other child starts a chain at its parent -> [(nodes, starts at a fork)]"""
    sub = np.zeros(len(C)); topo = []; st = [q for q in range(len(C)) if par[q] < 0]; out = [([], q) for q in st]
    while st: q = st.pop(); topo.append(q); st += kids[q]
    for q in reversed(topo): sub[q] = max([sub[k] + np.linalg.norm(C[k] - C[q]) for k in kids[q]], default=0.)
    st, out = out, []
    while st:
        pre, q = st.pop(); ch = pre + [q]
        while kids[q]: k = max(kids[q], key=lambda z: R[z] * (sub[z] + 20)); st += [([q], z) for z in kids[q] if z != k]; ch.append(k); q = k
        out.append((ch, bool(pre)))
    return out


def polyline(X, tol):
    """indices of the points a line within tol needs (Douglas-Peucker)"""
    keep = np.zeros(len(X), bool); keep[[0, -1]] = True; st = [(0, len(X) - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2: continue
        d = X[b] - X[a]; t = np.clip((X[a + 1:b] - X[a]) @ d / max(d @ d, 1e-9), 0, 1); e = np.linalg.norm(X[a + 1:b] - X[a] - t[:, None] * d, axis=1)
        k = int(e.argmax()) + a + 1
        if e.max() > tol: keep[k] = True; st += [(a, k), (k, b)]
    return np.nonzero(keep)[0]


def bridge(n, m, a, b):
    """faces between a ring of n points (first index a) and the next of m (first index b)"""
    i = j = 0; f = []
    while i < n or j < m:
        if j == m or (i < n and (i + 1) * m <= (j + 1) * n): f.append((a + i % n, a + (i + 1) % n, b + j % m)); i += 1
        else: f.append((a + i % n, b + (j + 1) % m, b + j % m)); j += 1
    return f


def tubes(P, F, px, h, tol):
    """-> (vertices, normals, faces): a closed skin round each limb, 3-8 sides by its radius in pixels, or None"""
    C, R, par, kids, reach = skeleton(P, F, h); VP, VN, FF = [], [], []; b = 0
    sides = lambda r: 3 if r < 2 * px else 4 if r < 4 * px else 6 if r < 8 * px else 8
    for ch, fork in limbs(C, R, par, kids):
        c, r = C[ch].copy(), R[ch].copy()
        if len(ch) < 2: continue
        if fork: r[0] = min(r[0], 1.15 * r[1])
        # bands at a fork read too wide
        if len(r) > 4:
            r[1:-1] = np.minimum(r[1:-1], np.median(np.stack([r[:-2], r[1:-1], r[2:]]), 0)); c[1:-1] = (c[:-2] + 2 * c[1:-1] + c[2:]) / 4
        # out to the end of the stem, not the last band's middle
        c[-1] += unit(c[-1] - c[-2]) * reach[ch[-1]]
        if not fork: c[0] += unit(c[0] - c[1]) * reach[ch[0]]
        if np.linalg.norm(np.diff(c, axis=0), axis=1).sum() < 2 * px: continue
        k = polyline(np.c_[c, r], tol * px * (1 if r.max() > .5 * px else 2)); c, r = c[k], r[k]; sg = unit(np.diff(c, axis=0))
        t = unit(np.r_[sg[:1], sg[:-1] + sg[1:], sg[-1:]]); u = unit(np.cross(t[0], [.31, .9, .25]))
        ns = [sides(r[max(q - 1, 0):q + 2].max()) for q in range(len(r))]; at = []
        for q, n in enumerate(ns):
            # the factor keeps the mean projected width
            u = unit(u - (u @ t[q]) * t[q]); v = np.cross(t[q], u); a = np.arange(n) * 2 * np.pi / n
            d = np.cos(a)[:, None] * u + np.sin(a)[:, None] * v; VP.append(c[q] + d * r[q] * np.pi / (n * np.sin(np.pi / n))); VN.append(d)
            at.append(b); b += n
        for q in range(len(ns) - 1): FF += bridge(ns[q], ns[q + 1], at[q], at[q + 1])
        for q, s in ((0, -1), (len(ns) - 1, 1)):                                                # a lid where an open end could be seen
            if r[q] > px and not (fork and q == 0):
                VP.append(VP[len(VP) - len(ns) + q] if q else VP[len(VP) - len(ns)]); VN.append(np.tile(t[q] * s, (ns[q], 1)))
                FF += [(b, b + i, b + i + 1)[::s] for i in range(1, ns[q] - 1)]; b += ns[q]; ns = ns + [0]
    return (np.concatenate(VP), np.concatenate(VN), np.array(FF)) if FF else None


def dress(V, F, X, N=None):
    """a new mesh (V, F) gets UVs, and normals unless given, from the old one X (n, 3, 8) it lies on -> (corner rows, the old face of each new one).
    Every new face takes the UV mapping of the old face under its middle that looks the same way; UVs stay in the box of that face's UV
    piece, so nothing of a neighbour on the atlas shows"""
    n, T = cross_f(V, F), V[F]; ok = np.linalg.norm(n, axis=1) > 1e-6; F, T, n = F[ok], T[ok], n[ok]; u = unit(n); m = len(F); P = X[:, :, :3]
    u0 = unit(LG.cross(P))
    if not m: return np.zeros((0, 3, 8)), np.zeros(0, int)
    # faces round each vertex within CREASE of this one, by area
    if N is None:
        v = F.ravel(); o = np.argsort(v, kind='stable'); st = np.searchsorted(v[o], np.arange(len(V) + 1)); c = np.diff(st)[v]
        a = np.repeat(np.arange(3 * m), c); b = o[np.repeat(st[v], c) + np.arange(len(a)) - np.repeat(np.cumsum(c) - c, c)] // 3
        g = (u[a // 3] * u[b]).sum(1) > math.cos(math.radians(CREASE)); N3 = np.zeros((3 * m, 3)); np.add.at(N3, a[g], n[b[g]])
        N3 = unit(N3).reshape(m, 3, 3)
    else: N3 = N[F]
    S = np.concatenate([np.einsum('j,ijk->ik', w, P) for w in np.r_[[[1 / 3] * 3], .2 + .4 * np.eye(3)]]); sf = np.tile(np.arange(len(P)), 4)
    c = T.mean(1); k = sf[cKDTree(S).query(c, k=min(24, len(S)))[1]].reshape(m, -1)
    off = np.abs(((c[:, None] - P[k, 0]) * u0[k]).sum(2)) * 3 + .3 * np.linalg.norm(c[:, None] - P[k].mean(2), axis=2)
    s = k[np.arange(m), (np.where((u0[k] * u[:, None]).sum(2) > .5, 0, 1e6) + off).argmin(1)]
    e1, e2 = P[s, 1] - P[s, 0], P[s, 2] - P[s, 0]; d11, d12, d22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1); den = d11 * d22 - d12 * d12
    den = np.where(den < 1e-9, 1e9, den); q = X[s, :, 6:]; r = T - P[s, 0][:, None]
    r1, r2 = np.einsum('ijk,ik->ij', r, e1), np.einsum('ijk,ik->ij', r, e2)
    UV = q[:, :1] + ((d22[:, None] * r1 - d12[:, None] * r2) / den[:, None])[..., None] * (q[:, 1:2] - q[:, :1]) \
        + ((d11[:, None] * r2 - d12[:, None] * r1) / den[:, None])[..., None] * (q[:, 2:] - q[:, :1])
    piece = LD.charts(np.concatenate([P, 0 * P, X[:, :, 6:]], 2)); lo, hi = LD.uv_bounds(X, piece, piece.max() + 1)
    lo, hi = lo[piece[s]][:, None], hi[piece[s]][:, None]; UV = np.clip(UV, lo, hi)
    # one normal and UV per vertex and piece: loose corners cost lightmap space
    N3, U2 = LD.share_corners(F, LD.charts(X)[s], N3, UV, np.linalg.norm(n, axis=1))
    # not across a tube's own UV seam: the mean of 0 and 1 is neither
    seam = (np.abs(U2 - UV) > .15 * (hi - lo) + 1e-9).any(2); U2[seam] = UV[seam]
    # normals that cancelled out or point into the face
    u3 = np.repeat(u[:, None], 3, 1); bad = (np.linalg.norm(N3, axis=2) < .6) | ((N3 * u3).sum(2) < .05)
    return np.concatenate([T, np.where(bad[..., None], u3, unit(N3)), U2], 2), s


def collapse(X, keep):
    """quadric edge collapse of corner rows to about this share of the triangles -> (corner rows, old face of each)"""
    fs = simplifier(); V, w = weld(X[:, :, :3].reshape(-1, 3)); F = proper(w.reshape(-1, 3))
    for agg in (5, 7, 9):
        NV, NF = fs.simplify(V.astype('f8'), F.astype('i4'), target_reduction=float(1 - keep), agg=agg)
        if len(NF) < 1.15 * keep * len(X): break
    return dress(np.asarray(NV, float), np.asarray(NF, int), X)


def width(T):
    """mean area seen from six sides and from above; a closed shell counts once"""
    n = LG.cross(T) / 2
    return np.mean([abs(n @ np.array(d)).sum() / 2 for d in [(math.cos(a), math.sin(a), 0) for a in np.arange(0, np.pi, np.pi / 6)] + [(0, 0, 1)]])


def stem(X, px, tol):
    """one connected shell -> its cheapest stand-in within tol pixels: a tube, an edge collapse, or itself"""
    if len(X) <= 6: return X
    # (a half pipe: width() sees one side)
    V, w = weld(X[:, :, :3].reshape(-1, 3)); F = w.reshape(-1, 3); L = np.ptp(V, 0).max(); A = max(width(X[:, :, :3]), 1e-9); best = X
    ec = np.unique(edges(proper(F)), axis=0, return_counts=True)[1]; most = 2.1 if (ec == 1).sum() > .3 * len(F) else 1.3
    for h in sorted({min(8., max(L / 8, 1.)), min(8., max(L / 14, 1.))}):
        try: t = tubes(V, F, px, h, tol)
        except (ValueError, IndexError, np.linalg.LinAlgError): continue                        # no tube to be made of this shape
        if t is None: continue
        Y = dress(t[0], t[2], X, t[1])[0]; p = Y[:, :, :3].reshape(-1, 3)
        if len(Y) >= 4 and .8 < width(Y[:, :, :3]) / A < most and max(np.abs(p.min(0) - V.min(0)).max(), np.abs(p.max(0) - V.max(0)).max()) < 2.5 * px and len(Y) < len(best):
            best = Y
    if len(best) > max(12, .3 * len(X)) and simplifier():
        lo, hi = 0., 1.                                                                        # share of triangles kept: the least within tol
        for _ in range(6):
            m = (lo + hi) / 2; Y = collapse(X, m)[0]; ok = False
            if len(Y) >= 2:
                s = LG.surface(X[:, :, :3], Y[:, :, :3], max(.6, .3 * px))
                ok = s[0] <= tol * px and s[1] <= 2.5 * tol * px and width(Y[:, :, :3]) > .85 * A
            if ok: hi = m; best = Y if len(Y) < len(best) else best
            else: lo = m
    return best


# ---------------------------------------------------------------- a plant
class Plant:
    """LOD0 taken apart: leaves and stems of each material"""
    def __init__(self, X, fm, mats):
        self.leaves, self.stems, self.mem = {}, {}, {}
        for i, m in enumerate(mats):
            Y = X[fm == i]
            if not len(Y): continue
            key = Y.reshape(-1, 8)[:, [0, 1, 2, 6, 7]] if m.ref is not None else Y.reshape(-1, 8)[:, :3]
            w = np.unique(np.round(key, 3), axis=0, return_inverse=True)[1].ravel().reshape(-1, 3); c = pieces(w, w.max() + 1)
            n = LG.cross(Y[:, :, :3]); k = c.max() + 1; cnt = np.bincount(c, minlength=k)
            # a leaf faces one way; a shell of many faces that looks every way is a stem, on a leaf texture as well (vines)
            total = np.linalg.norm(np.stack([np.bincount(c, n[:, j], k) for j in range(3)], 1), axis=1) / np.maximum(np.bincount(c, np.linalg.norm(n, axis=1), k), 1e-12)
            two = np.zeros(k, bool)
            # not a leaf with faces on both sides: there the UVs run both ways round
            if m.ref is not None:
                a = LG.uv_area2(Y); two = np.minimum(np.bincount(c, a > 0, k), np.bincount(c, a < 0, k)) > .4 * cnt
            wood = ((total < .35) & (cnt >= (20 if m.ref is not None else 7)) & ~two) | (cnt > BIG)
            if (~wood[c]).any(): self.leaves[i] = Leaves(Y[~wood[c]], m)
            self.stems[i] = [Y[c == j] for j in np.nonzero(wood)[0]]
        self.n_leaves = sum(len(l.L) for l in self.leaves.values()); self.n_stems = sum(len(s) for s in self.stems.values())
        self.leaf_size = float(np.median(np.sqrt(np.concatenate([l.area for l in self.leaves.values()])))) if self.leaves else 0.

    def prepare(self, tols):
        for l in self.leaves.values(): l.prepare([round(t, 4) for t in tols])

    def build(self, px, leaf, wood, keep=1., grow=1., seed=1, use_cards=True, crop=True):
        """-> (X, fm) for this pixel size and these tolerances in pixels"""
        out, om = [], []; tol = round(leaf * px, 4)
        for i, l in self.leaves.items():
            who = l.thinned(keep, seed) if keep < 1 and len(l.L) > 8 else dict.fromkeys(range(len(l.L)), 1.)
            for k, g in who.items():
                v, f, strip = l.one(k, tol, use_cards)
                if len(f): out.append(grown(v, f, strip, g * grow, crop and keep == 1)[f]); om.append(np.full(len(f), i))
        for i, S in self.stems.items():
            if (i, px, wood) not in self.mem: self.mem[i, px, wood] = [stem(s, px, wood) for s in S]
            for s in self.mem[i, px, wood]: out.append(s); om.append(np.full(len(s), i))
        X, fm = (np.concatenate(out), np.concatenate(om)) if out else (np.zeros((0, 3, 8)), np.zeros(0, int)); return clean(X, fm)[:2]


def sized(G, plant, d, target, g, leaf, wood, keep=1., seed=1, use_cards=True, crop=True):
    """leaves scaled until the covered area is LOD0's + target % (secant inside a bracket) -> (scale, mesh); g: where to start"""
    a, b = math.log(.5), math.log(1.35); x = math.log(g); x0 = y0 = None
    for _ in range(6):
        g = math.exp(x); B = plant.build(d / LG.PX, leaf, wood, keep, g, seed, use_cards, crop)
        if not plant.leaves: break
        e = (G.cover_mean(B, d) - target) / (1 + target / 100)
        if abs(e) < .5 or b - a < .004: break
        a, b = (a, x) if e > 0 else (x, b); y = math.log(max(1 + e / 100, .05))
        k = (y - y0) / (x - x0) if x0 is not None and abs(x - x0) > 1e-4 else 1.6
        x0, y0 = x, y; x1 = x - y / (k if k > .15 else 1.6); x = x1 if a < x1 < b else (a + b) / 2
    return g, B


def step(G, plant, before, d, thin):
    """the mesh with the fewest triangles that may take over from `before` at distance d -> (candidate or None, the nearest miss)"""
    px = d / LG.PX; best = miss = None; drift = G.cover_mean(before, d) / 2             # aim midway between LOD0's area and the step before's
    for keep, (use_cards, crop) in [(1., m) for m in MODES if plant.leaves or m == MODES[0]] + [(k, MODES[1]) for k in KEEP if thin]:
        # TOLS runs from few triangles to many: the first that passes
        lo, hi = -1, len(TOLS)
        while hi - lo > 1:
            m = (lo + hi) // 2; lt, wt = TOLS[m]; B = plant.build(px, lt, wt, keep, 1., 1, use_cards, crop); n = len(B[0])
            if n > GAIN * len(before[0]) or (best and n > .95 * best['tris']): hi = m; continue        # only fewer can help
            c = None; g = 1.
            for seed in range(1, 4) if keep < 1 else (1,):
                g, B = sized(G, plant, d, drift, g, lt, wt, keep, seed, use_cards, crop)
                for again in (False, True):
                    v = G.judge(before, B, d / G.unit)
                    if c is None or v['score'] < c['verdict']['score']:
                        how = '%s, leaf %g px, stem %g px' % ('cards' if use_cards else 'edges only', lt, wt) + (', %g of the leaves' % keep if keep < 1 else '')
                        c = dict(mesh=B, tris=len(B[0]), verdict=v, how=how + ', leaves x %.2f%s' % (g, ' (outline)' if crop and keep == 1 else ''))
                    if v['ok'] or again or v['score'] > 1.6 or v['why'].split()[0] != 'cover' or not plant.leaves: break
                    # one direction is just over the limit: a second try with the leaves smaller or larger by what is over
                    w = (v['first'] if 'LOD0' in v['why'] else v['measures'])['cover']; g *= 1 - w * (1 - 1 / v['score']) * 1.2 / 160
                    B = plant.build(px, lt, wt, keep, g, seed, use_cards, crop)
                if v['ok']: break
            if c['verdict']['ok']: hi = m; best = c
            else: lo = m; miss = c if miss is None or c['verdict']['score'] < miss['verdict']['score'] else miss
    return best, miss


def make(X, fm, mats, kind='auto', unit=LG.UNIT, distances=DISTANCES, steps=3, thin='auto', old=(), say=print):
    """the LOD chain for LOD0 (X corner rows (n, 3, 8), fm material index of each face, mats: lod_gate.Material of each index)
    -> [dict(t threshold, tris, mesh (X, fm), verdict, how, old index or None)], LOD0 first. old: [(threshold, (X, fm))], the far LODs there are now"""
    mats = list(mats); kind = ('foliage' if any(m.ref is not None for m in mats) else 'hard') if kind == 'auto' else kind
    Y, ym, dropped, mended = clean(X, fm); first = (Y, ym); out = [dict(t=0., tris=len(X), mesh=first, verdict=None, how='LOD0', old=None)]
    if dropped or mended: say('  LOD0 has %d broken or empty faces and %d zero normals: not copied into the LODs' % (dropped, mended))
    if not len(Y): say('  no usable triangles: nothing made'); return out
    G = LG.Gate(mats, first, unit); old = sorted([(round(t, 1), m) for t, m in old], key=lambda x: x[0]); waiting = list(enumerate(old)); P = Y[:, :, :3]

    def add(t, mesh, v, how, o=None):
        out.append(dict(t=float(t), tris=len(mesh[0]), mesh=mesh, verdict=v, how=how, old=o)); G.keep.append(mesh)
        say('  t %-6g %6.0f u  %6d -> %-6d %s; %s' % (t, t * unit, out[-2]['tris'], len(mesh[0]), how, LG.tell(v)))
    def olds(upto):
        """today's steps up to here stay where they draw less: no distance may cost more than now"""
        while waiting and waiting[0][1][0] < upto:
            i, (t, m) = waiting.pop(0)
            if len(m[0]) >= .95 * out[-1]['tris']: continue
            if len(out) > 1 and t <= out[-1]['t']: out.pop()                                    # two steps can't share a threshold: the lighter one stays
            add(t, m, G.judge(out[-1]['mesh'], m, t, kind), 'the present step', i)
    made = 0
    if kind == 'foliage':
        plant = Plant(Y, ym, mats); say('  %d leaves (middle size %.1f u), %d stems' % (plant.n_leaves, plant.leaf_size, plant.n_stems))
        ds = sorted(distances); plant.prepare([l * d / LG.PX for d in ds for l, _ in TOLS])
        for d in ds:
            if made >= steps: break
            if d < LG.NEAR * G.R or round(d / unit, 1) <= out[-1]['t']: say('  t %-6g %6.0f u  too near for a model of this size (from %.0f u on), or a step stands there' % (round(d / unit, 1), d, LG.NEAR * G.R)); continue
            olds(round(d / unit, 1) - 1e-6); th = thin == 'on' or (thin == 'auto' and plant.n_leaves >= THIN_LEAVES and plant.leaf_size < THIN_PX * d / LG.PX)
            best, miss = step(G, plant, out[-1]['mesh'], d, th)
            if best is None:
                say('  t %-6g %6.0f u  no step%s' % (round(d / unit, 1), d, ': nearest %d triangles, %s' % (miss['tris'], LG.tell(miss['verdict'])) if miss else ' saves enough'))
                continue
            add(round(d / unit, 1), best['mesh'], best['verdict'], best['how']); made += 1
    elif len(Y) < HARD_MIN: say('  under %d triangles: left as it is' % HARD_MIN)
    elif simplifier() is None: say('  hard props are reduced by edge collapse: pip install fast_simplification (or use lod_decimate.py)')
    else:
        for keep in HARD_KEEP:
            if made >= steps: break
            Z, s = collapse(Y, keep); mesh = clean(Z, ym[s])[:2]
            if len(mesh[0]) > GAIN * out[-1]['tris'] or len(mesh[0]) < 12: continue
            s95, s99 = LG.surface(P, mesh[0][:, :, :3]); ok = None
            for d in [t * LG.UNIT for t in LG.GRID]:
                if d < max(1.4 * out[-1]['t'] * unit, LG.NEAR * G.R) or max(s95 / LG.SURFACE_PX[0], s99 / LG.SURFACE_PX[1]) > d / LG.PX: continue
                olds(round(d / unit, 1) - 1e-6)
                if len(mesh[0]) > GAIN * out[-1]['tris']: break                                 # a present step is as light already
                v = G.judge(out[-1]['mesh'], mesh, d / unit, 'hard')
                if v['ok']: ok = d; break
            if ok: add(round(ok / unit, 1), mesh, v, 'collapsed to %g %%' % (100 * keep)); made += 1
            else: say('  %d triangles: seen at every distance tried' % len(mesh[0]))
    olds(float('inf')); return out


# ---------------------------------------------------------------- files
def chain(text):
    """[(threshold, mesh name, file)] of a vmdl, LOD0 first. ValueError when it is in a form this tool would damage"""
    files = dict(re.findall(r'_class = "RenderMeshFile"\s*name = "([^"]+)"\s*filename = "([^"]+)"', text)); i = text.find('"LODGroupList"'); r = []
    for b in re.split(r'_class = "LODGroup"\s', text[i:])[1:] if i >= 0 else []:
        t = re.search(r'switch_threshold = ([\d.]+)', b); n = re.findall(r'mesh_name = "([^"]+)"', b)
        if not t or len(n) != 1: raise ValueError('a LOD group without a threshold or with more than one mesh')
        r.append((float(t.group(1)), n[0]))
    if not r and len(files) == 1: r = [(0., next(iter(files)))]
    if not r: raise ValueError('several meshes and no LOD groups' if files else 'no RenderMeshFile')
    if any(n not in files for _, n in r): raise ValueError('a LOD group names a mesh that has no file')
    if 'copy_and_simplify = true' in text: raise ValueError('a LOD that ModelDoc makes itself (copy_and_simplify)')
    if any(float(s) != 1 for s in re.findall(r'import_scale = ([\d.]+)', text)): raise ValueError('an import_scale other than 1')
    if '"RenderMeshList"\n\t\t\t\tchildren' not in text: raise ValueError('not laid out as modelio.py / lod_decimate.py write it')
    r = [(t, n, files[n]) for t, n in sorted(r)]; relist(text, r[0][1], '', [n for _, n, _ in r], [t for t, _, _ in r]); return r


def relist(text, name, rel, meshes, thresholds):
    """the vmdl with this LOD list. A mesh that was in it keeps its RenderMeshFile block, a new one gets a copy of LOD0's (offset, turn,
    import filter). ValueError when the lists aren't where they should be"""
    block = re.compile(r'\t{5}\{\n\t{6}_class = "RenderMeshFile"\n.*?\n\t{5}\},\n', re.S); key = lambda b: re.search(r'name = "([^"]+)"', b).group(1)
    for cls, item in (('RenderMeshList', 'RenderMeshFile'), ('LODGroupList', 'LODGroup')):       # the lists are written anew: nothing else may be in them
        for b in re.findall(r'\t{3}\{\n\t{4}_class = "%s"\n.*?\n\t{3}\},\n' % cls, text, re.S):
            more = set(re.findall(r'_class = "([^"]+)"', b)) - {cls, item}
            if more: raise ValueError('its %s also holds %s, which would be lost' % (cls, ', '.join(sorted(more))))
    had = {key(b): b for b in block.findall(text)}
    if len(had) != text.count('"RenderMeshFile"') or meshes[0] not in had: raise ValueError('not laid out as modelio.py / lod_decimate.py write it')

    def put(m):
        n = key(m.group(0))
        return had[n] if n in had else re.sub(r'filename = "[^"]+"', lambda _: 'filename = "%s/%s.smd"' % (rel, n), had[meshes[0]].replace('name = "%s"' % meshes[0], 'name = "%s"' % n, 1), count=1)
    try: new = block.sub(put, LD.vmdl_rewrite(text, name, rel, meshes, thresholds))
    except AssertionError as e: raise ValueError(str(e))
    if new.count('"RenderMeshList"') != 1 or new.count('"LODGroupList"') != (len(meshes) > 1) or new.count('"RenderMeshFile"') != len(meshes):
        raise ValueError('its LOD list is not laid out as modelio.py / lod_decimate.py write it')
    return new


def read(path):
    """-> (header, material names of the faces, corner rows). ValueError: no triangles, or a bone other than the first in use"""
    try: head, names, X = LD.read_smd(path)
    except IndexError: raise ValueError('%s: no triangles' % os.path.basename(path))
    except ValueError as e: raise ValueError('%s: not a mesh SMD (%s)' % (os.path.basename(path), e))
    if not len(X): raise ValueError('%s: no triangles' % os.path.basename(path))
    bones = set(); on = False; mats = set(names)
    for l in open(path):
        w = l.split() if on else ()
        if len(w) >= 9 and l.strip() not in mats: bones |= {w[0]} | set(w[10::2] if len(w) > 9 else ())                # the vertex's bone, and its weight list
        on = on or l.strip() == 'triangles'
    if len(bones) > 1: raise ValueError('%s: skinned to %d bones, which the LODs would lose' % (os.path.basename(path), len(bones)))
    if bones != {'0'}: raise ValueError('%s: hangs on bone %s, the LODs would hang on bone 0' % (os.path.basename(path), ''.join(bones)))
    return head, list(names), X


def write_mesh(path, head, names, mesh):
    # (its own UV bounds: nothing is clamped, a card may reach a little past its leaf)
    X, fm = mesh; LD.write_smd(path, head, names, X[:, :, :3], X[:, :, 3:6], X[:, :, 6:8], fm, LD.uv_bounds(X, fm, len(names)))


def one(path, a, extra):
    """one .vmdl or .smd -> its report"""
    t0 = time.time(); vmdl = path.endswith('.vmdl'); name = os.path.splitext(os.path.basename(path))[0]; here = os.path.dirname(os.path.abspath(path))
    old = []; text = None; stale = False; print(name)
    if vmdl:
        with open(path, encoding='utf-8', newline='') as f: text = f.read()
        nl = '\r\n' if '\r\n' in text else '\n'; text = text.replace('\r\n', '\n'); ch = chain(text); rel = os.path.dirname(ch[0][2])
        find = lambda f: next((p for p in (os.path.join(a.addon or LG.addon_root(path), f), os.path.join(here, os.path.basename(f))) if os.path.isfile(p)), None)
        if any(f != '%s/%s.smd' % (rel, n) for _, n, f in ch): raise ValueError('its meshes are not SMDs named like the LODs in one folder')
        # our own steps of an earlier run are made again
        all_ = ch; ch = [c for i, c in enumerate(ch) if i == 0 or not re.fullmatch(re.escape(name + TAG) + r'\d+', c[1])]; stale = len(ch) < len(all_); ps = [find(f) for _, _, f in ch]
        if None in ps: raise ValueError('%s not found' % ch[ps.index(None)][2])
        R = [read(p) for p in ps]; meshes = [n for _, n, _ in ch]
    else: R = [read(path)]; ch = [(0., name, path)]; meshes = [name]
    names = sorted({n for r in R for n in r[1]}); at = {n: i for i, n in enumerate(names)}
    M = [(r[2], np.array([at[n] for n in r[1]], int)) for r in R]
    mats = LG.vmdl_materials(text, names, a.addon or LG.addon_root(path)) if vmdl else {}; mats.update(extra)
    for n in names:
        if n not in mats:
            print('  no texture for %s: drawn with a wave pattern%s' % (n, '' if a.kind == 'hard' else '; if these are leaves: --tex %s=colour.png,alpha.png (or --kind foliage, without cards)' % n))
    if not a.drop_old: old = [(c[0], m) for c, m in zip(ch[1:], M[1:])]
    out = make(*M[0], [mats.get(n) or LG.Material(two_sided=a.kind == 'foliage') for n in names], a.kind, a.unit, a.distances, a.steps, a.thin, old)
    k = 0
    for x in out:
        x['name'] = meshes[0] if x['how'] == 'LOD0' else meshes[x['old'] + 1] if x['old'] is not None else None
        if x['name'] is None: k += 1; x['name'] = '%s%s%d' % (name, TAG, k)
    if stale and not k and (a.kind == 'hard' or a.kind == 'auto' and not any(m.ref is not None for m in mats.values())):
        # not tried is not failed: a missing package or texture must not take out good steps
        why = 'fast_simplification is not installed' if simplifier() is None else 'under %d triangles' % HARD_MIN if len(M[0][0]) < HARD_MIN else 'a texture is missing' if a.kind == 'auto' and len(mats) < len(names) else ''
        if why: raise ValueError('taken for a hard prop, but %s: the steps of the earlier run stay' % why)
    now = [(c[0], len(m[0])) for c, m in zip(ch, M)]
    rep = dict(name=name, before=now, after=[(x['t'], x['tris'], x['name']) for x in out], unit=a.unit, seconds=round(time.time() - t0, 1), written=[], level='Unit tested', manual_check_required=True)
    print('  %s  ->  %s   (triangles @ threshold, %.0f s)' % (' '.join('%d@%g' % (n, t) for t, n in now), ' '.join('%d@%g' % (x['tris'], x['t']) for x in out), rep['seconds']))
    if a.sheets:
        os.makedirs(a.sheets, exist_ok=True); G = LG.Gate([mats.get(n) or LG.Material(two_sided=a.kind == 'foliage') for n in names], M[0], a.unit)
        for b, x in zip(out, out[1:]): G.sheet(os.path.join(a.sheets, '%s_t%g.png' % (name, x['t'])), b['mesh'], x['mesh'], x['t'])
    if vmdl:
        gone = [n for n in meshes if n not in [x['name'] for x in out]]
        if gone and (k or stale): print('  no longer in the list (their files stay): %s' % ' '.join(gone))
    if not k and not stale: return rep
    if not k: print('  none of the earlier run\'s steps passes now: they are taken out')
    if not a.write: print('  dry run: nothing written (--write)'); return rep
    dst = a.out or here; os.makedirs(dst, exist_ok=True)
    for x in out:
        if x['old'] is None and x['how'] != 'LOD0':
            write_mesh(os.path.join(dst, x['name'] + '.smd'), R[0][0], names, x['mesh']); rep['written'].append(x['name'] + '.smd')
    if vmdl:
        for f in os.listdir(dst):                                                               # steps of an earlier run that this one no longer has
            if re.fullmatch(re.escape(name + TAG) + r'\d+\.smd', f) and f not in rep['written']: os.remove(os.path.join(dst, f))
        new = relist(text, name, rel, [x['name'] for x in out], [x['t'] for x in out]); p = os.path.join(dst, name + '.vmdl')
        with open(p + '.tmp', 'w', newline='', encoding='utf-8') as f: f.write(new.replace('\n', nl))
        os.replace(p + '.tmp', p); rep['written'].append(name + '.vmdl')
    else: print('  set in ModelDoc: ' + ', '.join('%s switch_threshold %g' % (x['name'], x['t']) for x in out))
    print('  written to %s: %s' % (dst, ' '.join(rep['written']))); return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], epilog='See the docstring at the top of the file.')
    ap.add_argument('path', nargs='?'); ap.add_argument('--write', action='store_true'); ap.add_argument('--only')
    ap.add_argument('--kind', choices=('auto', 'foliage', 'hard'), default='auto')
    ap.add_argument('--distances', type=lambda s: tuple(float(x) for x in s.split(',')), default=DISTANCES)
    ap.add_argument('--steps', type=int, default=3)
    ap.add_argument('--unit', type=float, default=LG.UNIT); ap.add_argument('--thin', choices=('auto', 'on', 'off'), default='auto')
    ap.add_argument('--drop-old', action='store_true'); ap.add_argument('--addon'); ap.add_argument('--tex', action='append')
    ap.add_argument('--out'); ap.add_argument('--sheets'); ap.add_argument('--report'); ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args(argv)
    if a.selftest: return selftest()
    if not a.path or a.unit <= 0 or min(a.distances) <= 0: ap.print_usage(); return 2
    if os.path.isdir(a.path):
        only = a.only.split(',') if a.only else None
        todo = [os.path.join(a.path, f) for f in sorted(os.listdir(a.path)) if f.endswith('.vmdl') and (only is None or f[:-5] in only)]
    else: todo = [a.path] if a.path.endswith(('.smd', '.vmdl')) and os.path.isfile(a.path) else []
    if not todo: print('foliage_lod: no .vmdl in this folder (or not an .smd / .vmdl): %s' % a.path); return 2
    if os.path.isdir(a.path) and only: [print('not in this folder: %s.vmdl' % n) for n in only if not os.path.isfile(os.path.join(a.path, n + '.vmdl'))]
    try: extra = LG.tex_args(a.tex)
    except (OSError, ValueError) as e: print('foliage_lod: %s' % e); return 2
    reps = []; bad = 0
    for p in todo:
        try: reps.append(one(p, a, extra))
        except (OSError, ValueError) as e: print('  LEFT ALONE: %s' % e); bad += 1
    if a.report:
        with open(a.report, 'w', newline='\n') as f: json.dump(reps, f, indent=1)
    if a.write and any(r['written'] for r in reps): print('compile these models, then walk up to one in the game: nothing here has seen it there')
    return 1 if bad else 0


# ---------------------------------------------------------------- self test
def _atlas(n=128):
    """four leaf outlines, close together, each in its own colour: RGBA"""
    y, x = np.mgrid[0:n, 0:n] + .5; im = np.zeros((n, n, 4), 'u1'); h = n / 2
    for k, col in enumerate([(70, 130, 50), (120, 150, 60), (60, 100, 70), (140, 120, 60)]):
        cx, cy = (k % 2 + .5) * h, (k // 2 + .5) * h; u, v = (x - cx) / (.46 * h), (y - cy) / (.48 * h)
        on = np.abs(u) < (1 - v * v) * (.9 + .2 * v); im[on] = (*col, 255)
        im[..., :3][(np.abs(x - cx) < h / 2) & (np.abs(y - cy) < h / 2) & ~on] = col
    return im


def _leaf(k, base, yaw, size, bend, both=False):
    """a strip of 2 x 6 quads bent outward and down, showing leaf picture k"""
    s, t = np.meshgrid(np.linspace(0, 1, 7), np.linspace(-.5, .5, 3), indexing='ij'); a = .9 - bend * s; ds = size / 6
    r = np.r_[0, np.cumsum(np.cos(a[:-1, 0]) * ds)][:, None] + 0 * t
    z = np.r_[0, np.cumsum(np.sin(a[:-1, 0]) * ds)][:, None] + .12 * size * np.abs(t); w = t * .6 * size
    c, d = math.cos(yaw), math.sin(yaw); P = np.stack([r * c - w * d, r * d + w * c, z], 2) + base
    N = np.stack([-np.sin(a) * c, -np.sin(a) * d, np.cos(a)], 2); uv = np.stack([(k % 2 + .5 + t * .96) / 2, 1 - (k // 2 + 1 - s) / 2], 2)
    V = np.concatenate([P, N, uv], 2)
    q = [V[i, j] for i in range(6) for j in range(2) for i, j in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j), (i + 1, j + 1), (i, j + 1))]
    X = np.array(q).reshape(-1, 3, 8)
    if not both: return X
    B = X[:, ::-1].copy(); B[:, :, 3:6] *= -1; return np.concatenate([X, B])


def _pipe(c, r, sides=10):
    """a closed bent stem round the points c"""
    t = unit(np.gradient(c, axis=0)); u = unit(np.cross(t, [.3, .9, .2])); v = np.cross(t, u); a = np.linspace(0, 2 * np.pi, sides + 1)
    N = np.cos(a)[None, :, None] * u[:, None] + np.sin(a)[None, :, None] * v[:, None]
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    V = np.concatenate([c[:, None] + N * np.asarray(r).reshape(-1, 1, 1), N, np.stack([np.tile(a / (2 * np.pi), (len(c), 1)), np.tile(L[:, None] / L[-1], (1, sides + 1))], 2)], 2)
    A, B, C, D = V[:-1, :-1], V[:-1, 1:], V[1:, 1:], V[1:, :-1]
    X = np.concatenate([np.stack([A, B, C], 2).reshape(-1, 3, 8), np.stack([A, C, D], 2).reshape(-1, 3, 8)])
    for i, s in ((0, -1), (len(c) - 1, 1)):
        m = np.r_[c[i], t[i] * s, .5, .5]; rim = V[i].copy(); rim[:, 3:6] = t[i] * s
        X = np.concatenate([X, np.array([[m, rim[j], rim[j + 1]][::s] for j in range(sides)])])
    return X


def _plant(n=36, both=False, seed=3):
    """-> (X, fm, stem's line): n leaves (material 0) round a bent stem (material 1), about 60 u tall"""
    r = np.random.default_rng(seed); z = np.linspace(0, 1, 13); line = np.c_[8 * z ** 2, 3 * np.sin(2 * z), 50 * z]; X = []
    for i in range(n):
        s = .25 + .75 * i / n
        X.append(_leaf(i % 4, np.array([np.interp(s, z, line[:, j]) for j in range(3)]), 2.4 * i + r.uniform(-.2, .2), r.uniform(13, 19), r.uniform(.8, 1.7), both))
    L, S = np.concatenate(X), _pipe(line, 1.6 - .8 * z); return np.concatenate([L, S]), np.r_[np.zeros(len(L), int), np.ones(len(S), int)], line


def selftest():
    import contextlib, io, tempfile
    from PIL import Image
    t0 = time.time(); bad = []; quiet = lambda *a: None

    def check(name, ok, info=''):
        print('%-4s %s%s' % ('ok' if ok else 'FAIL', name, ' (%s)' % info if info else ''), flush=True)
        if not ok: bad.append(name)
    im = _atlas(); mat = LG.textured(im, .5); bark = LG.textured(np.dstack([np.full((16, 16), v, 'u1') for v in (110, 90, 60, 255)]))
    X, fm, line = _plant(); rows = lambda v, f: v[f]

    def shown(Y, k=6):
        """points on corner rows -> (UV, place, area) where the leaf texture is drawn"""
        s, t = [q.ravel() for q in np.meshgrid((np.arange(2 * k) + .5) / (2 * k), (np.arange(2 * k) + .5) / (2 * k))]; on = s + t < 1
        W = np.stack([1 - s - t, s, t], 1)[on]; q = np.einsum('ij,njk->nik', W, Y).reshape(-1, 8)
        a = np.repeat(np.linalg.norm(LG.cross(Y[:, :, :3]), axis=1) / 2 / len(W), len(W)); m = mat.seen(q[:, 6:]); return q[m, 6:], q[m, :3], a[m]
    cell = lambda uv: np.floor(uv[:, 0] * 2).astype(int) + 2 * np.floor((1 - uv[:, 1]) * 2).astype(int)
    # ---- one leaf at a time: the picture must stay where it was, on its own piece of the texture
    L = Leaves(X[fm == 0], mat); check('36 leaves found', len(L.L) == 36, str(len(L.L))); tols = (.3, .8, 2.5); L.prepare(tols)
    slide = {t: 0. for t in tols}; n = {t: 0 for t in tols}; off = 0; ratio = []; turned = 0
    for k, (v, f) in enumerate(L.L):
        U0, P0, a0 = shown(rows(v, f), 14); T0 = cKDTree(U0 * L.sc[k]); own_cell = cell(U0)[0]
        for t in tols:
            for use in (True, False):
                o, g, _ = L.one(k, t, use); U1, P1, a1 = shown(rows(o, g), 14); d, j = T0.query(U1 * L.sc[k]); m = d < .4
                slide[t] = max(slide[t], np.percentile(np.linalg.norm(P0[j[m]] - P1[m], axis=1), 95))
                off = max(off, np.average(cell(U1) != own_cell, weights=a1)); ratio.append(a1.sum() / a0.sum())
                turned += (cross_f(o[:, :3], g).sum(0) @ cross_f(v[:, :3], f).sum(0)) <= 0
                if use: n[t] += len(g)
    e = [nearest(np.c_[v[:, :3], v[:, 6:] * c], np.c_[v[:, :3], v[:, 6:] * c][low[t]]).max() / t for (v, _), c, low in zip(L.L, L.sc, L.low) for t in tols]
    check('an edge collapse keeps every vertex and its UV within the tolerance', max(e) <= 1.001, 'most %.2f of it' % max(e))
    check('a looser tolerance needs fewer triangles', 36 * 24 > n[.3] > n[.8] > n[2.5], '%s of %d' % (list(n.values()), 36 * 24))
    check('the picture on a leaf moves no more than about the tolerance', all(s < 1.3 * t + .15 for t, s in slide.items()), ' '.join('%g: %.2f u' % x for x in slide.items()))
    check('no leaf shows its neighbour\'s texture', off <= .05, 'worst %.1f %% of a leaf' % (100 * off))
    check('the drawn leaf area stays', .8 < np.mean(ratio) < 1.15 and min(ratio) > .6, 'mean %.2f, least %.2f' % (np.mean(ratio), min(ratio)))
    check('no leaf is turned over', turned == 0)
    D = Leaves(_leaf(1, np.zeros(3), 0, 15, 1.2, True), mat); D.prepare((1.5,))
    s = [cross_f(v[:, :3], f).sum(0) for v, f, _ in (D.one(k, 1.5, True) for k in range(len(D.L)))]
    check('a leaf with faces on both sides is two, and stays so', len(s) == 2 and s[0] @ s[1] < 0)
    a0 = sum(L.area); th = [L.thinned(k, 1) for k in KEEP]; ar = [sum(L.area[k] * g * g for k, g in t.items()) / a0 for t in th]
    check('thinning drops leaves and keeps their area', all(abs(len(t) / 36 - k) < .15 and abs(a - 1) < .02 for t, k, a in zip(th, KEEP, ar)), ' '.join('%d leaves %.2f' % (len(t), a) for t, a in zip(th, ar)))
    # ---- the stem
    S = X[fm == 1]; vol = lambda Y: np.einsum('ij,ij->', Y[:, 0, :3], np.cross(Y[:, 1, :3], Y[:, 2, :3])) / 6; q = stem(S, 1.2, 1.)
    w = width(q[:, :, :3]) / width(S[:, :, :3]); s = LG.surface(S[:, :, :3], q[:, :, :3])
    check('the stem becomes a tube: few faces, same width, in place', len(q) < .3 * len(S) and .85 < w < 1.2 and s[0] < 1.3, '%d -> %d, width %.2f, p95 %.2f u' % (len(S), len(q), w, s[0]))
    check('its faces look outward and its ends are where they were', .45 < vol(q) / vol(S) < 1.3 and abs(np.ptp(q[:, :, 2]) - np.ptp(S[:, :, 2])) < 1.5, 'volume %.2f' % (vol(q) / vol(S)))
    SV, w = weld(S[:, :, :3].reshape(-1, 3)); t = tubes(SV, w.reshape(-1, 3), 1.2, 4., 1.); T = t[0][t[2]]; w = width(T) / width(S[:, :, :3])
    e = np.abs([np.ptp(T[:, :, k]) - np.ptp(S[:, :, k]) for k in (0, 1, 2)])
    check('a bare tube has the width and length of the stem', .93 < w < 1.1 and e.max() < 1.2, 'width %.2f, box off by %.2f u' % (w, e.max()))
    r = q[np.abs(q[:, :, 5]).max(1) < .7].reshape(-1, 8); k, B = nearest(r[:, :3], S[:-20, :, :3], 'where')
    d = r[:, 6:] - np.einsum('ij,ijk->ik', B, S[k, :, 6:]); d[:, 0] -= np.round(d[:, 0]); d = np.abs(d).max(0)
    span = np.ptp(r[:, 6].reshape(-1, 3), axis=1).max()
    check('its bark lies where it lay, and no face runs across the seam', d[0] < .2 and d[1] < .06 and span < .5, 'off by %.2f round, %.2f along; widest face %.2f' % (*d, span))
    check('inside the old UVs', q[:, :, 6:].min() >= S[:, :, 6:].min() - 1e-9 and q[:, :, 6:].max() <= S[:, :, 6:].max() + 1e-9)
    V = np.array([[0, 0, 0], [9, 0, 0], [9, 9, 0], [0, 9, 0.]]); F = np.array([[0, 1, 2], [0, 2, 3], [0, 2, 1], [0, 3, 2]])
    Z = np.concatenate([V[F], 0 * V[F] + (0, 0, 1), V[F][:, :, :2] / 9], 2); Y = dress(V, F, Z)[0]
    check('normals that cancel out on a thin part are made again', np.abs(np.linalg.norm(Y[:, :, 3:6], axis=2) - 1).max() < 1e-6 and np.einsum('ijk,ik->ij', Y[:, :, 3:6], LG.cross(Y[:, :, :3])).min() > 0)
    # ---- the whole way, through files
    X, fm, line = _plant(16, seed=5); L = Leaves(X[fm == 0], mat); L.prepare((.3,))
    with tempfile.TemporaryDirectory() as root:
        md = os.path.join(root, 'models', 'test', 'bush'); os.makedirs(md); os.makedirs(os.path.join(root, 'materials', 'test'))
        head = 'version 1\nnodes\n0 "root" -1\nend\nskeleton\ntime 0\n0 0 0 0 0 0 0\nend\ntriangles'.split('\n'); src = os.path.join(md, 'bush.smd')
        LD.write_smd(src, head, ['leaf', 'bark'], X[:, :, :3], X[:, :, 3:6], X[:, :, 6:], fm, LD.uv_bounds(X, fm, 2)); import modelio
        vp = os.path.join(md, 'bush.vmdl')
        vt = modelio.vmdl_text('bush', 'models/test/bush', ['bush'], [('leaf.vmat', 'materials/test/leaf.vmat'), ('bark.vmat', 'materials/test/bark.vmat')], [])
        with open(vp, 'w', newline='\n') as f: f.write(vt)
        Image.fromarray(im[..., :3]).save(os.path.join(root, 'materials/test/leaf_c.png'))
        Image.fromarray(im[..., 3]).save(os.path.join(root, 'materials/test/leaf_a.png'))
        Image.new('RGB', (16, 16), (110, 90, 60)).save(os.path.join(root, 'materials/test/bark_c.png')); tx = dict(ao='x', normal='x', rough='x')
        modelio.write_vmat(root, 'materials/test/leaf.vmat', dict(tx, color='materials/test/leaf_c.png'), alpha='materials/test/leaf_a.png', backfaces=True)
        modelio.write_vmat(root, 'materials/test/bark.vmat', dict(tx, color='materials/test/bark_c.png')); say = io.StringIO()
        ls = lambda: sorted((f, os.path.getsize(os.path.join(md, f))) for f in os.listdir(md)); was = ls()
        args = [md, '--distances', '432,1296', '--report', os.path.join(root, 'r.json')]

        def run(*more):
            with contextlib.redirect_stdout(io.StringIO()) as o: r = main(args + list(more))
            return r, o.getvalue(), json.load(open(os.path.join(root, 'r.json')))[0:1]
        r, o, _ = run('--steps', '1', '--distances', '1296')
        check('a dry run writes nothing', r == 0 and ls() == was and 'dry run: nothing written' in o)
        r, o, rep = run('--write'); print(o.rstrip()); after = rep[0]['after']; tri = [x[1] for x in after]
        check('two steps, each at least 30 % lighter, the far one under 3.5 triangles a leaf', r == 0 and len(tri) == 3 and tri[2] < 56 and all(b <= GAIN * a for a, b in zip(tri, tri[1:])), str(tri))
        ch = chain(open(vp).read())
        check('the vmdl lists them at distance / unit', [round(t * 14.4) for t, _, _ in ch] == [0, 432, 1296] and [n for _, n, _ in ch] == ['bush', 'bush_far1', 'bush_far2'], str([t for t, _, _ in ch]))
        check('and keeps the rest of the model', open(vp).read().count('materials/test/leaf.vmat') == 1 and 'static_prop_model' in open(vp).read())
        G = LG.Gate([mat, bark], (X, fm)); names = ['bark', 'leaf']; mesh = []
        for t, name, _ in ch:
            _, fn, Y = read(os.path.join(md, name + '.smd')); mesh.append((Y, np.array([0 if x == 'leaf' else 1 for x in fn])))
        lens = np.concatenate([np.linalg.norm(Y[:, :, 3:6], axis=2).ravel() for Y, _ in mesh[1:]])
        check('read back: finite, unit normals, no zero normal, no empty face', all(np.isfinite(Y).all() and np.linalg.norm(LG.cross(Y[:, :, :3]), axis=1).min() > 1e-5 for Y, _ in mesh) and abs(lens - 1).max() < 1e-3, 'normals %.4f .. %.4f' % (lens.min(), lens.max()))
        cov = lambda m, d: np.array([G.shot(m, d, *q)[1].sum() for q in ((47, 12), (160, 12), (290, 12))])
        e = [cov(m, t * 14.4) / cov(mesh[0], t * 14.4) - 1 for m, (t, _, _) in zip(mesh[1:], ch[1:])]
        check('the outline covers as much, from directions the gate did not use', np.abs(e).max() < .08, ' '.join('%+.1f %%' % (100 * x) for x in np.ravel(e)))
        mids = np.array([v[f][:, :, :3].mean((0, 1)) for v, f in L.L]); own = np.array([cell(shown(rows(v, f), 4)[0])[0] for v, f in L.L]); wrong = []
        for Y, m in mesh[1:]:
            Q = Leaves(Y[m == 0], mat)
            for v, f in Q.L:
                u, _, a = shown(rows(v, f)); j = cKDTree(mids).query(v[f][:, :, :3].mean((0, 1)), k=2)[1]
                wrong.append(min(np.average(cell(u) != own[i], weights=a) for i in j) if len(u) else 0)
        check('every leaf still shows its own piece of the texture', max(wrong) <= .05, 'worst %.1f %%' % (100 * max(wrong)))
        # 50 triangles that look like 44
        pl = Plant(X, fm, [mat, bark]); pl.prepare([l * 1.8 for l, _ in TOLS]); fat = [np.concatenate([a, a[:6]]) for a in mesh[2]]
        check('a step that would save too little is not taken', step(G, pl, fat, 1296., False)[0] is None)
        g, B = sized(G, pl, 1296., 0., 1.2, 2.6, 1., crop=False)
        e = [G.cover_mean(m, 1296.) for m in (pl.build(1.8, 2.6, 1., grow=1.2, crop=False), B)]
        check('leaves 20 % too large are brought back to LOD0\'s covered area', e[0] > 10 and abs(e[1]) < 1, '%+.1f %% -> %+.1f %%, scale %.2f' % (*e, g))
        # a vmdl as Windows and ModelDoc write it: CRLF, the mesh moved up, a filter, a skin that dresses the leaves in bark
        t = open(vp).read().replace('import_scale = 1.0', 'import_translation = [ 0.0, 0.0, 3.0 ]\n\t\t\t\t\t\timport_scale = 1.0').replace('exception_list = [  ]', 'exception_list = [ "x" ]')
        k = 'global_default_material = ""\n\t\t\t\t\t},\n'
        t = t.replace(k, k + '\t\t\t\t\t{\n\t\t\t\t\t\t_class = "MaterialGroup"\n\t\t\t\t\t\tname = "dry"\n\t\t\t\t\t\tremaps =\n\t\t\t\t\t\t[\n\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tfrom = "leaf.vmat"\n\t\t\t\t\t\t\t\tto = "materials/test/bark.vmat"\n\t\t\t\t\t\t\t},\n\t\t\t\t\t\t]\n\t\t\t\t\t},\n')
        with open(vp, 'w', newline='\r\n') as f: f.write(t)
        files = {f: open(os.path.join(md, f), 'rb').read() for f in os.listdir(md)}; r, o, rep2 = run('--write', '--unit', '7.2', '--steps', '1')
        same = {f: open(os.path.join(md, f), 'rb').read() == b for f, b in files.items() if os.path.exists(os.path.join(md, f))}
        check('a second run for another --unit, one step: the same mesh, its threshold doubled, the old second step gone',
              same == {'bush.smd': True, 'bush_far1.smd': True, 'bush.vmdl': False} and [t for t, _, _ in chain(open(vp).read())] == [0, 60], str(rep2[0]['after']))
        raw = open(vp, 'rb').read(); t = raw.decode()
        check('the leaves are judged in the first material group, not in a skin', LG.vmdl_materials(t, ['leaf'], root)['leaf'].ref == .5 and '"dry"' in t)
        check('line ends, offset and import filter of the vmdl stay, for the new mesh too', raw.count(b'\n') == raw.count(b'\r\n') and t.count('[ 0.0, 0.0, 3.0 ]') == 2 and t.count('[ "x" ]') == 2)
        # not tried is not failed; and what the lists hold besides meshes would be lost
        keep = globals()['simplifier']; globals()['simplifier'] = lambda: None
        try: r, o, _ = run('--write', '--kind', 'hard')
        finally: globals()['simplifier'] = keep
        check('without fast_simplification a hard run leaves the earlier steps', r == 1 and 'LEFT ALONE' in o and open(vp, 'rb').read() == raw and os.path.exists(os.path.join(md, 'bush_far1.smd')))
        only = LG.vmdl_materials(t.replace('from = "leaf.vmat"', 'from = "x.vmat"', 1).replace('from = "leaf.vmat"', 'from = "materials/test/leaf.vmat"'), ['materials/test/leaf'], root)
        check('a remap that only a skin has does not count', only['materials/test/leaf'].ref == .5)
        run('--write', '--distances', '30')                                                     # nearer than twice the model's size: no step
        check('steps that no longer pass are taken out of the vmdl', [n for _, n, _ in chain(open(vp).read())] == ['bush'] and not os.path.exists(os.path.join(md, 'bush_far1.smd')))
        e = []
        for t in (open(vp).read().replace('{\n\t\t\t\t_class = "RenderMeshList"', '{ \n\t\t\t\t_class = "RenderMeshList"'), files['bush.vmdl'].decode().replace('\r', '').replace('simplify = false', 'simplify = true'),
                  vt.replace('_class = "RenderMeshList"\n\t\t\t\tchildren =\n\t\t\t\t[\n', '_class = "RenderMeshList"\n\t\t\t\tchildren =\n\t\t\t\t[\n\t\t\t\t\t{\n\t\t\t\t\t\t_class = "RenderPrimitiveBox"\n\t\t\t\t\t},\n')):
            try: chain(t); e.append(False)
            except ValueError: e.append(True)
        check('a vmdl laid out otherwise, with LODs that ModelDoc makes or with more than meshes in the list, is refused before any work', all(e), str(e))
        # ---- the gate on LODs that are bad on purpose
        good = mesh[1]; d = 30.; half = np.ones(len(good[0]), bool); half[np.nonzero(good[1] == 0)[0][::2]] = False
        J = lambda m: G.judge(mesh[0], m, d); v = J(good); check('the gate passes our step', v['ok'], LG.tell(v)); swap = good[0].copy()
        swap[good[1] == 0, :, 6] += .5
        leaf = good[1] == 0; bare = (good[0][~leaf], good[1][~leaf])
        fat = [grown(v, f, False, 1.15, False)[f] for v, f in Leaves(good[0][leaf], mat).L]
        BAD = {'half the leaf faces gone': (good[0][half], good[1][half]), 'leaves showing another leaf': (swap, good[1]), 'no leaves': bare,
               'leaves larger by 15 %': (np.concatenate(fat + [bare[0]]), good[1])}
        for name, m in BAD.items():
            v = J(m); check('and stops one with ' + name, not v['ok'], LG.tell(v))
        # ---- odd input
        two = open(src).read().replace('\n0 ', '\n1 ', 9).replace('\n1 "root"', '\n0 "root"', 1); p = os.path.join(root, 'two.smd')
        open(p, 'w').write(two); e = []
        one_ = open(src).read(); at = one_.index('triangles') + 10
        far = one_[:at] + one_[at:].replace('\n0 ', '\n1 '); linked = one_[:at] + re.sub(r'(?m)^(0 .*)$', r'\1 1 2 1.0', one_[at:])
        for f, body in (('two.smd', two), ('bone1.smd', far), ('linked.smd', linked), ('empty.smd', '\n'.join(head + ['end', ''])), ('text.smd', 'hello')):
            open(os.path.join(root, f), 'w').write(body); so = io.StringIO()
            with contextlib.redirect_stdout(so): r = main([os.path.join(root, f), '--write'])
            e.append(r == 1 and 'LEFT ALONE' in so.getvalue())
        check('skinned, empty and foreign files are left alone with a reason', all(e), str(e))
        with contextlib.redirect_stdout(io.StringIO()): r = [main([src, '--tex', x]) for x in ('leaf', 'leaf=no_such.png')]
        check('a wrong --tex is a usage error', r == [2, 2])
        check('and nothing is written beside them', not [f for f in os.listdir(root) if TAG in f])
    Z = X[:200].copy(); Z[0, 0, 0] = np.nan; Z[1, 1, :3] = Z[1, 0, :3]; Z[2, :, 3:6] = 0; Y, m, dropped, mended = clean(Z, fm[:200])
    check('broken, empty and normal-less faces are cleaned', len(Y) == 198 and dropped == 2 and mended == 3 and abs(np.linalg.norm(Y[:, :, 3:6], axis=2) - 1).max() < 1e-6, '%d dropped, %d mended' % (dropped, mended))
    Z = X[:240].copy(); Z[:, :, 6:] = .25; Z[5] = Z[5, 0]; Z[6, :, 3:6] = 0; Z[7, 1, 2] = np.nan
    out = make(Z, fm[:240] * 0, [mat], distances=(5184.,), say=quiet)
    check('leaves without UVs, and a broken LOD0, do not stop it', all(np.isfinite(x['mesh'][0]).all() for x in out))
    check('no faces at all: LOD0 comes back alone', len(make(X[:0], fm[:0], [mat], say=quiet)) == 1)
    try: import fast_simplification
    except ImportError: print('skip hard props: fast_simplification is not installed')
    else:
        B, bm = LG._ball(20, 25.); B[:, :, 6:] *= 3; low, lm = LG._ball(5, 25.); low[:, :, 6:] *= 3
        out = make(B, bm, [LG.Material()], 'hard', old=[(300., (low, lm))], say=quiet)
        check('a hard prop gets steps by the same gate', len(out) >= 3 and all(x['verdict']['ok'] for x in out[1:] if x['old'] is None) and all(abs(np.linalg.norm(x['mesh'][0][:, :, 3:6], axis=2) - 1).max() < 1e-6 for x in out), ' '.join('%d@%g' % (x['tris'], x['t']) for x in out))
        check('steps get later and lighter; a present step stays only where it is lighter', all(b['t'] > a['t'] and b['tris'] < a['tris'] for a, b in zip(out, out[1:])))
        n0 = np.concatenate([x['mesh'][0].reshape(-1, 8) for x in out if x['old'] is None and x['t']])
        t = out[1]['t']; two = make(B, bm, [LG.Material()], 'hard', steps=1, old=[(t, (low, lm))], say=quiet)
        check('a lighter present step at the same threshold takes the place of ours', [x['t'] for x in two] == [0, t] and two[1]['old'] == 0, ' '.join('%d@%g' % (x['tris'], x['t']) for x in two))
        check('its normals point out', (unit(n0[:, :3]) * n0[:, 3:6]).sum(1).min() > .7)
    print('foliage_lod selftest: %s, %.0f s' % ('%d FAILED: %s' % (len(bad), '; '.join(bad)) if bad else 'all passed', time.time() - t0))
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
