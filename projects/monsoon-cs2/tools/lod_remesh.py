"""Far LODs for mg_monsoon's heaviest trees (round 7 K2, 22 Dec 2026): the six banyan copies and the bamboo clump, re-meshed.

usage: python lod_remesh.py [--addon out/addon] [--out <addon>] [--report out/remesh_lods.json] [names...]
         names: small_01 small_02 medium_01 medium_02 medium_03 large_01 bamboo (default all). --out defaults to --addon.
         MV_REMESH=0: nothing is written.
       run AFTER lod_banyan.py (step 1d; its plain and --far runs rewrite the vmdls and drop these steps) and gmod_assets.py: it appends to the
       chain it finds; its own meshes (_fa, _fb; bamboo _lod1d - _lod3d) are replaced, so a second run gives the same files. About 1 minute.

Why: beyond 2,300 u a banyan still drew 2.0-17 k triangles and the bamboo clump 11,230 at any distance. Edge collapse cannot go lower: it
eats whole branches (overhaul 3, perf round). So the far meshes are built again instead, on the SAME materials (no new texture, no colour,
wind or alpha change at the switch):
  - every branch / culm becomes one closed tube of 3-8 sides round a skeleton (flat bark cards stay as they are): bands of equal walking distance from the butt, each band's centre and hull
    radius, the path simplified to a share of a pixel, the circumradius raised so the mean projected width stays; radial normals; uv, colour
    (wind weights) and uv1 taken from the nearest original face (lod_banyan.transfer);
  - the banyans' 4-triangle leaf fans become quads (moved a third of the fan's depth), the 24-triangle sprays shrink by half-edge collapses that
    may not slide the picture more than half a pixel. No leaf goes: a banyan leaf card is 42 u, 6 px at 4,600 u, and is missed;
  - the bamboo's leaf cards are 16 u, so far away some of every few neighbours go and the rest grow to cover for them (stochastic
    simplification, Cook et al. 2007).
Baked card clusters (a billboard cloud on one atlas) were built and dropped: at the same triangles they changed 10-45 % of the pixels
where these change 1-3 % (r7 K2 report; 16 samples per pixel). At 4 samples: banyans 1.5-3 %, bamboo 5-7 %. At 1 sample, lod_banyan --pixel's own
gate (PIX_GATE 1.5 %) reads 9-36 %, and 5-22 % for a 1 u strafe of the unchanged tree: these steps do not pass that gate.
Sizes are in pixels at the switch (one pixel = threshold / 50 u at any resolution, OVERHAUL_5_LODS.md).
Levels: generated and compared offline on the GPU; not compiled, not seen in game.
AI-generated (Claude) for skink52.
"""
import os, sys, re, json
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree, ConvexHull
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import lod_banyan as LB
from lod_banyan import weld, charts, transfer, read_mesh, write_mesh, vmdl_text, LEAF_KEY, PREFIX
OUT = LB.OUT
BAM = 'models/mv/ext/rs_bamboo_bundle/'
# steps per tree: (threshold, path tolerance px, smallest limb px, tube-side radii px, share of the leaf cards kept, their growth beside the
# 1 / sqrt(share) that keeps the area)
_BAN = [(160., .7, .2, (2., 4., 8.), 1., 1.), (320., 1., .3, (1.5, 3., 8.), 1., 1.)]
CFG = {n: _BAN for n in ('small_01', 'small_02', 'medium_01', 'medium_02', 'medium_03', 'large_01')}
CFG['bamboo'] = [(60., .5, 0., (.5, .8, 8.), 1., 1.), (160., 1., .1, (.2, 2., 12.), .5, .91), (320., 1., .1, (.15, 3., 12.), .25, .82)]
TAGS = ('_fa', '_fb', '_fc')
BTAGS = ('_lod1d', '_lod2d', '_lod3d')       # the bamboo's SMDs: hull_fit, mv_mesh_audit and prop_lint know a far LOD by this name


# ================================================================ the re-mesher
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def subdivide(P, F, h):
    """conforming: every edge longer than h is halved in all its faces at once"""
    for _ in range(12):
        e = np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2); es = np.sort(e, 1); ue, inv = np.unique(es, axis=0, return_inverse=True); inv = inv.ravel().reshape(-1, 3)
        long_ = np.linalg.norm(P[ue[:, 0]] - P[ue[:, 1]], axis=1) > h
        if not long_.any(): break
        mid = np.full(len(ue), -1); mid[long_] = len(P) + np.arange(long_.sum()); P = np.concatenate([P, (P[ue[long_, 0]] + P[ue[long_, 1]]) / 2]); M = mid[inv]; k = (M >= 0).sum(1); out = [F[k == 0]]
        f, m = F[k == 3], M[k == 3]
        out += [np.stack([f[:, 0], m[:, 0], m[:, 2]], 1), np.stack([m[:, 0], f[:, 1], m[:, 1]], 1), np.stack([m[:, 2], m[:, 1], f[:, 2]], 1), m]
        f, m = F[k == 1], M[k == 1]; r = (m >= 0).argmax(1); g = lambda x, i: x[np.arange(len(x)), (r + i) % 3]
        out += [np.stack([g(f, 0), g(m, 0), g(f, 2)], 1), np.stack([g(m, 0), g(f, 1), g(f, 2)], 1)]
        f, m = F[k == 2], M[k == 2]; r = (m < 0).argmax(1); g = lambda x, i: x[np.arange(len(x)), (r + i) % 3]      # edge r whole: r, r+1 | mids on r+1, r+2
        out += [np.stack([g(m, 1), g(f, 2), g(m, 2)], 1), np.stack([g(f, 0), g(f, 1), g(m, 1)], 1), np.stack([g(f, 0), g(m, 1), g(m, 2)], 1)]
        F = np.concatenate(out)
    return P, F


def skeleton(P, F, h):
    """nodes (centre, radius) and parent links of a tube mesh"""
    P0, w = weld(P); F = w[F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]; P, F = subdivide(P0, F, h * .75); n = len(P)
    E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0); 
    L = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1); G = coo_matrix((np.r_[L, L], (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(n, n)).tocsr()
    nc, cc = connected_components(G, directed=False); size = np.array([(cc == c).sum() for c in range(nc)]); order = [int(np.argmin([P[cc == c][:, 2].min() - .001 * size[c] for c in range(nc)]))]; g = np.full(n, np.inf); attach = {}
    done = np.zeros(n, bool); ed = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); ue, uc = np.unique(ed, axis=0, return_counts=True); ob = ue[uc == 1]
    _, lc = connected_components(coo_matrix((np.ones(len(ob)), (ob[:, 0], ob[:, 1])), shape=(n, n)), directed=False); on = np.unique(ob); rims = [on[lc[on] == k] for k in np.unique(lc[on])]
    while True:
        c = order[-1]; idx = np.nonzero(cc == c)[0]
        ground = P[idx, 2].min() < P[:, 2].min() + 6.
        if len(order) == 1 or ground: src = idx[P[idx, 2] < P[idx, 2].min() + 2.5]; base = 0.
        else:
            # a limb of its own: it grows from its butt, the widest open end within 5 h of the wood already done (the widest of all may be a sawn
            # tip: large_01 had a 283 u strut to one, and a gap at the real joint); without one from the point nearest that wood
            T = cKDTree(P[done]); loops = [l for l in rims if cc[l[0]] == c and T.query(P[l].mean(0))[0] < 5 * h]; d, j = T.query(P[idx]); k0 = d.argmin(); src = idx[d < d.min() + 4.]
            if loops: src = max(loops, key=lambda l: np.ptp(P[l], 0).max()); d1, j1 = cKDTree(P[done]).query(P[src].mean(0)); attach[c] = (np.nonzero(done)[0][j1], src[0])
            else: attach[c] = (np.nonzero(done)[0][j[k0]], idx[k0])
        dd = dijkstra(G, indices=src, min_only=True); g[idx] = dd[idx]; done[idx] = True
        rest = [q for q in range(nc) if q not in order]
        if not rest: break
        T = cKDTree(P[done]); order.append(min(rest, key=lambda q: T.query(P[cc == q])[0].min()))
    band = np.floor(g / h).astype(int); same = band[E[:, 0]] == band[E[:, 1]]; e = E[same]
    _, node = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False); nn = node.max() + 1
    A = np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1) / 2; va = np.zeros(n); np.add.at(va, F.ravel(), np.repeat(A / 3, 3)); va = np.maximum(va, 1e-6)
    C = np.zeros((nn, 3)); W = np.zeros(nn); np.add.at(C, node, P * va[:, None]); np.add.at(W, node, va); C /= W[:, None]; nb = np.zeros(nn, int); nb[node] = band; gm = np.zeros(nn); np.add.at(gm, node, g * va); gm /= W; comp = np.zeros(nn, int); comp[node] = cc
    x = np.unique(np.sort(np.stack([node[E[~same, 0]], node[E[~same, 1]]], 1), 1), axis=0)
    # parent: the linked node of a lower band with the most contact
    par = np.full(nn, -1); cnt = {}
    for a, b in np.stack([node[E[~same, 0]], node[E[~same, 1]]], 1):
        if nb[a] > nb[b]: a, b = b, a
        cnt[(b, a)] = cnt.get((b, a), 0) + 1
    best = {}
    for (b, a), v in cnt.items():
        if b not in best or v > best[b][0]: best[b] = (v, a)
    for b, (v, a) in best.items(): par[b] = a
    for c, (pv, cv) in attach.items():
        r = [q for q in np.nonzero(comp == c)[0] if par[q] < 0]
        for q in r: par[q] = node[pv]
    # radius: convex hull perimeter of the band's points across the local axis
    kids = [[] for _ in range(nn)]
    for q in range(nn):
        if par[q] >= 0: kids[par[q]].append(q)
    R = np.zeros(nn); order_ = np.argsort(node, kind='stable'); st = np.searchsorted(node[order_], np.arange(nn + 1))
    for q in range(nn):
        p = P[order_[st[q]:st[q + 1]]]; a = C[par[q]] if par[q] >= 0 else C[q]; k = max(kids[q], key=lambda z: W[z]) if kids[q] else q; ax = C[k] - a; ax = unit(ax) if np.linalg.norm(ax) > 1e-3 else np.array([0, 0, 1.])
        u = unit(np.cross(ax, [0.3, .9, .2])); v = np.cross(ax, u); s = np.stack([p @ u, p @ v], 1)
        try: R[q] = ConvexHull(s).area / (2 * np.pi)
        except Exception: R[q] = np.linalg.norm(s - s.mean(0), axis=1).max() if len(s) > 1 else 0.
    return C, R, par, kids, W


def chains(C, R, par, kids):
    """root-to-tip chains, the fattest child continues; every other child starts a chain at its parent"""
    # the length of the subtree below each node picks the continuation together with the radius
    sub = np.zeros(len(C)); topo = []; st = [q for q in range(len(C)) if par[q] < 0]
    while st: q = st.pop(); topo.append(q); st += kids[q]
    for q in reversed(topo): sub[q] = max([sub[k] + np.linalg.norm(C[k] - C[q]) for k in kids[q]], default=0.)
    out = []; st = [([], q) for q in range(len(C)) if par[q] < 0]
    while st:
        pre, q = st.pop(); ch = list(pre) + [q]
        while kids[q]:
            k = max(kids[q], key=lambda z: R[z] * (sub[z] + 20.))
            for z in kids[q]:
                if z != k: st.append(([q], z))
            ch.append(k); q = k
        out.append((ch, bool(pre)))
    return out


def dp(X, tol):
    keep = np.zeros(len(X), bool); keep[[0, -1]] = True; st = [(0, len(X) - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2: continue
        d = X[b] - X[a]; L = d @ d; t = np.clip((X[a + 1:b] - X[a]) @ d / max(L, 1e-9), 0, 1); e = np.linalg.norm(X[a + 1:b] - X[a] - t[:, None] * d, axis=1); k = int(e.argmax())
        if e[k] > tol: keep[a + 1 + k] = True; st += [(a, a + 1 + k), (a + 1 + k, b)]
    return np.nonzero(keep)[0]

THIN = 2.                                  # twigs under half a pixel take this much more path error
SD = (2., 4., 8.)                          # tube sides 3 / 4 / 6 / 8 by radius in pixels (step() sets it)


def sides(r, px): q = r / px; return 3 if q < SD[0] else 4 if q < SD[1] else 6 if q < SD[2] else 8


def inflate(n): return 2 * np.pi / (2 * n * np.sin(np.pi / n))      # circumradius factor that keeps the mean projected width (perimeter / pi)


def smooth_path(c, r, px):
    """centres and radii averaged along the chain over about one radius (Gaussian, both ends fixed): on a fat stem the band centres jump
    sideways by up to a radius where a fork or a cut end leans, and a tube round that path folds into itself. Stems under 2 px in radius stay"""
    s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; g = np.maximum(r - 2 * px, 1e-3)
    w = np.exp(-.5 * ((s[:, None] - s[None]) / g[:, None]) ** 2); e = np.minimum(s, s[-1] - s)          # a window that is symmetric up to the ends
    w[np.abs(s[:, None] - s[None]) > e[:, None] + 1e-6] = 0.; w /= w.sum(1, keepdims=True); return w @ c, w @ r


def bridge(n, m, a, b):
    """faces between a ring of n points (first index a) and the next of m points (first index b), both starting at the same angle"""
    if n == m: return [f for s in range(n) for f in ((a + s, a + (s + 1) % n, b + (s + 1) % n), (a + s, b + (s + 1) % n, b + s))]
    i = j = 0; f = []
    while i < n or j < m:
        if j == m or (i < n and (i + 1) * m <= (j + 1) * n): f.append((a + i % n, a + (i + 1) % n, b + j % m)); i += 1
        else: f.append((a + i % n, b + (j + 1) % m, b + j % m)); j += 1
    return f


KEEP = 12                                  # shells of this many faces or fewer are flat bark cards (medium_03 has five of 4), no tubes


def trunk(V, F, px, h=None, tol=.5, minr=.0):
    """tubes() for the limbs; a shell too small to be one stays as it is"""
    el = charts(weld(V['position$0'][:, :3])[1][F], len(V['position$0'])); small = np.bincount(el)[el] <= KEEP
    if not small.any() or small.all(): return tubes(V, F, px, h, tol, minr)
    A, Fa = tubes(*own(V, F[~small]), px, h, tol, minr); B, Fb = own(V, F[small]); return {k: np.concatenate([A[k], B[k]]) for k in V}, np.concatenate([Fa, Fb + len(A['position$0'])])


def tubes(V, F, px, h=None, tol=.5, minr=.0):
    """V, F: the trunk's own vertices / faces -> (NV, NF): tubes with px-sized error at this LOD's switch"""
    P = V['position$0'][:, :3]; h = h or 8.; C, R, par, kids, W = skeleton(P, F, h); VP, VN, FF = [], [], []; b = 0
    for ch, forked in chains(C, R, par, kids):
        c, r = C[ch].copy(), R[ch].copy()
        if forked and len(ch) > 1: r[0] = min(r[0], r[1] * 1.15); r[1:] = np.minimum(r[1:], np.r_[r[1], r[1:-1]].clip(1e-3) * 1.6)
        if len(r) > 6:                                        # fork bands read too wide: a running lower quartile over 7 bands, then smoothed
            w = np.stack([np.r_[[r[0]] * max(-k, 0), r[max(k, 0):len(r) + min(k, 0)], [r[-1]] * max(k, 0)] for k in range(-3, 4)]); r = np.minimum(r, np.quantile(w, .5, axis=0)); r[1:-1] = (r[:-2] + 2 * r[1:-1] + r[2:]) / 4
            c[1:-1] = (c[:-2] + 2 * c[1:-1] + c[2:]) / 4
        if len(r) > 2: c, r = smooth_path(c, r, px)
        if not forked and len(ch) > 1:                          # trunk foot down to the mesh's lowest point
            c[0] = c[0] + (c[0] - c[1]) * ((c[0][2] - P[:, 2].min()) / max(c[1][2] - c[0][2], 1.) if c[1][2] > c[0][2] + 1 else 0)
        L = np.linalg.norm(np.diff(c, axis=0), axis=1).sum()
        if len(ch) < 2 or L < 2 * px or r.max() < minr * px: continue
        k = dp(np.c_[c, r], tol * px * (1. if r.max() > .5 * px else THIN)); c, r = c[k], r[k]; r[-1] *= .5 if r[-1] < 2 * px else 1.
        # one closed skin per chain: every ring lies across the bisector of its two segments and is shared by both, also where the side count
        # changes (separate runs with their own end planes left open slits of 1-6 px in the big trunks)
        sg = unit(np.diff(c, axis=0)); t = unit(np.r_[sg[:1], sg[:-1] + sg[1:], sg[-1:]]); u = unit(np.cross(t[0], [.31, .9, .25])); ns = [sides(max(r[max(q - 1, 0):q + 2]), px) for q in range(len(r))]; at = []
        for q, n in enumerate(ns):
            u = unit(u - (u @ t[q]) * t[q]); v = np.cross(t[q], u); a = np.arange(n) * 2 * np.pi / n; d = np.cos(a)[:, None] * u + np.sin(a)[:, None] * v
            VP.append(c[q] + d * r[q] * inflate(n)); VN.append(d); at.append(b); b += n
        for q in range(len(ns) - 1): FF += bridge(ns[q], ns[q + 1], at[q], at[q + 1])
    NP, NN, NF = np.concatenate(VP), np.concatenate(VN), np.array(FF, np.int64); V2 = {k: v for k, v in V.items() if k != 'normal$0'}; Tv, Tf = transfer(V2, F, NP, NF)
    # radial normals (transfer has no normals to drop faces by), tangents squared up to them
    d, j = cKDTree(NP).query(Tv['position$0']); nn = NN[j]; Tv['normal$0'] = nn
    if 'tangent$0' in Tv: t = Tv['tangent$0'][:, :3]; t = unit(t - (t * nn).sum(1, keepdims=True) * nn); Tv['tangent$0'] = np.c_[t, Tv['tangent$0'][:, 3:]]
    return {k: Tv[k] for k in V}, Tf


def shrink(P, U, F, tol):
    """half-edge collapses of a small card grid while every original vertex stays within tol of where the new mesh puts its uv (so the leaf
    picture does not slide); the first worst error decides, the cheapest collapse goes first"""
    def ori(f): a, b, c = U[f[:, 0]], U[f[:, 1]], U[f[:, 2]]; return (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    F = np.asarray(F); F = F[abs(ori(F)) > 1e-7]; sg = np.sign(np.median(ori(F))); both = (np.sign(ori(F)) != sg).any()
    if both: return F                                                   # folded uv: leave it
    def err(f):
        a, b, c = U[f[:, 0]], U[f[:, 1]] - U[f[:, 0]], U[f[:, 2]] - U[f[:, 0]]; det = b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0]; r = U[:, None] - a[None]
        w1 = (r[..., 0] * c[:, 1] - r[..., 1] * c[:, 0]) / det; w2 = (b[:, 0] * r[..., 1] - b[:, 1] * r[..., 0]) / det; W = np.stack([1 - w1 - w2, w1, w2], 2); k = W.min(2).argmax(1); i = np.arange(len(U)); return np.linalg.norm((W[i, k][:, :, None] * P[f[k]]).sum(1) - P, axis=1).max()
    while len(F) > 2:
        best = None; E = np.unique(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=0); E = np.unique(np.concatenate([E, E[:, ::-1]]), axis=0)
        for a, b in E:                                                  # a goes into b
            g = np.where(F == a, b, F); g = g[(g[:, 0] != g[:, 1]) & (g[:, 1] != g[:, 2]) & (g[:, 2] != g[:, 0])]
            if len(g) < 1 or (ori(g) * sg < 1e-6).any(): continue
            e = err(g)
            if e <= tol and (best is None or e < best[0]): best = (e, g)
        if best is None: break
        F = best[1]
    return F


def leaves(V, F, tol=6.):
    """4-triangle fans -> one quad (moved a third of the fan's depth), 24-triangle sprays -> a strip of `strip` quads across their uv box"""
    P = V['position$0'][:, :3]; ch = charts(F, len(P)); NV = {k: [] for k in V}; NF = []; b = 0; o = np.argsort(ch, kind='stable'); st = np.searchsorted(ch[o], np.arange(ch.max() + 2)); fn_ref = lambda f: np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]]).sum(0)
    for c in range(ch.max() + 1):
        f = F[o[st[c]:st[c + 1]]]; v = np.unique(f)
        if len(v) == 5:
            deg = np.bincount(np.searchsorted(v, f.ravel()), minlength=5); m = v[deg.argmax()]; q = [x for x in v if x != m]; e = P[q] - P[q].mean(0); nrm = unit(fn_ref(f)); u = unit(e[0]); w = np.cross(nrm, u); q = [q[i] for i in np.argsort(np.arctan2(e @ w, e @ u))]
            off = (P[m] - P[q].mean(0)) / 3
            for k in V: NV[k].append(V[k][q] + (off if k == 'position$0' else 0))
            dg = [np.linalg.norm(P[q[0]] - P[q[2]]), np.linalg.norm(P[q[1]] - P[q[3]])]
            NF += [(b, b + 1, b + 2), (b, b + 2, b + 3)] if dg[0] <= dg[1] else [(b, b + 1, b + 3), (b + 1, b + 2, b + 3)]; b += 4
        else:
            g = shrink(P[v], V['texcoord$0'][v][:, :2], np.searchsorted(v, f), tol); u = np.unique(g); r = -np.ones(len(v), int); r[u] = np.arange(len(u))
            for k in V: NV[k].append(V[k][v[u]])
            NF += [tuple(x) for x in r[g] + b]; b += len(u)
    NV = {k: np.concatenate(x) for k, x in NV.items()}; NV['normal$0'][:, :3] = unit(NV['normal$0'][:, :3])
    if 'tangent$0' in NV: NV['tangent$0'][:, :3] = unit(NV['tangent$0'][:, :3])
    return NV, np.array(NF, np.int64)


def own(V, F): u = np.unique(F); r = -np.ones(len(V['position$0']), np.int64); r[u] = np.arange(len(u)); return {k: v[u] for k, v in V.items()}, r[F]


def thin(V, F, keep, grow, seed=5):
    """stochastic simplification of leaf cards: of every 1 / keep neighbours one stays, grown about its own centre to cover for the others"""
    P = V['position$0'][:, :3]; el = charts(F, len(P)); n = el.max() + 1; vel = np.zeros(len(P), int); vel[F.ravel()] = np.repeat(el, 3)
    cen = np.stack([np.bincount(vel, P[:, i], n) for i in range(3)], 1) / np.bincount(vel, minlength=n)[:, None]
    r = np.random.default_rng(seed); left = np.ones(n, bool); kept = np.zeros(n, bool); tree = cKDTree(cen); k = int(round(1 / keep))
    for i in r.permutation(n):
        if not left[i]: continue
        g = [q for q in np.atleast_1d(tree.query(cen[i], k=min(n, k * 6))[1]) if left[q]][:k]; left[g] = False; kept[r.choice(g)] = True
    W = {a: v.copy() for a, v in V.items()}; W['position$0'] = cen[vel] + (P - cen[vel]) * grow / np.sqrt(kept.mean()); return own(W, F[kept[el]])


def step(V, sets, st, leaf_key, wood=None):
    """one step of one tree -> (V', sets', {part: (triangles before, after)})"""
    global SD
    t, tol, minr, sd, keep, grow = st; px = t / 50; NV = {k: [] for k in V}; ns = []; b = 0; info = {}; old = SD; SD = sd
    try:
        for s in sets:
            Vs, Fs = own(V, s['F']); is_leaf = leaf_key in s['mat']
            if is_leaf:
                Vn, Fn = leaves(Vs, Fs, .5 * px)
                if keep < 1: Vn, Fn = thin(Vn, Fn, keep, grow)
            else: Vn, Fn = (wood or trunk)(Vs, Fs, px, None, tol, minr)
            Q = Vn['position$0'][:, :3][Fn]; Fn = Fn[np.linalg.norm(np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]), axis=1) > 1e-3]      # rings that closed on themselves
            info['leaf' if is_leaf else 'wood'] = (len(s['F']), len(Fn))
            for k in V: NV[k].append(Vn[k])
            ns.append(dict(s, F=Fn + b)); b += len(Vn['position$0'])
    finally: SD = old
    return {k: np.concatenate(x) for k, x in NV.items()}, ns, info


def chain_of(vm):
    """[(mesh, threshold)] of a vmdl without our own steps"""
    return [(a, float(b)) for a, b in re.findall(r'mesh_name = "([^"]+)".*?switch_threshold = ([0-9.]+)', vm, re.S) if not a.endswith(TAGS + BTAGS)]


def banyan(n, addon, out, rep):
    nm = 'hr_aztec_banyan_' + n; d, o = os.path.join(addon, PREFIX, nm), os.path.join(out, PREFIX, nm); os.makedirs(o, exist_ok=True); lod0 = os.path.join(d, nm + '_lod0.dmx')
    V, sets = read_mesh(lod0)[2:]; vm = open(os.path.join(d, nm + '.vmdl'), encoding='utf-8').read(); ch = [c for c in chain_of(vm) if c[1] < CFG[n][0][0]]; steps = []
    for st, tag in zip(CFG[n], TAGS):
        NV, NS, info = step(V, sets, st, LEAF_KEY); D, vd, _, s2 = read_mesh(lod0); bym = {s['el'].name: s for s in NS}
        for s in s2: s['F'] = bym[s['el'].name]['F']
        write_mesh(D, vd, NV, s2, os.path.join(o, nm + tag + '.dmx')); ch.append((nm + tag, st[0])); steps.append(dict(threshold=st[0], tris=sum(len(s['F']) for s in NS), **info))
    ph = re.search(r'PhysicsMeshFile"\s*filename = "[^"]*/([^"/]+)"\s*parent_bone = ""\s*surface_prop = "([^"]*)"', vm)
    open(os.path.join(o, nm + '.vmdl'), 'w', newline='\n').write(vmdl_text(nm, PREFIX + nm, ch, (ph.group(1), ph.group(2)) if ph else None, LB.material_groups(vm)))
    rep[n] = dict(model=PREFIX + '%s/%s.vmdl' % (nm, nm), chain=ch, steps=steps)


def read_smd(p):
    """({material: (V, F)}, header); positions and normals as written, v turned to run down the picture"""
    buf = {}; cur = None; on = False; head = []
    for l in open(p):
        t = l.split()
        if not on: head.append(l); on = l.strip() == 'triangles'; continue
        if len(t) >= 9: buf[cur].append([float(x) for x in t[1:9]])
        elif t and t[0] != 'end': cur = t[0]; buf.setdefault(cur, [])
    out = {}
    for m, r in buf.items():
        u, i = np.unique(np.array(r), axis=0, return_inverse=True)
        out[m] = ({'position$0': u[:, :3], 'normal$0': u[:, 3:6], 'texcoord$0': np.c_[u[:, 6], 1 - u[:, 7]]}, i.ravel().reshape(-1, 3))
    return out, ''.join(head)


def write_smd(p, head, V, sets):
    P, N, U = V['position$0'], V['normal$0'], V['texcoord$0']
    L = ['0 %.4f %.4f %.4f %.4f %.4f %.4f %.6f %.6f\n' % (*P[i], *N[i], U[i, 0], 1 - U[i, 1]) for i in range(len(P))]
    with open(p, 'w', newline='\n') as f:
        f.write(head)
        for s in sets:
            for t in s['F']: f.write(s['mat'] + '\n' + L[t[0]] + L[t[1]] + L[t[2]])
        f.write('end\n')


def culms(V, F, px, h, tol, minr):
    """trunk() culm by culm: each stands on its own foot"""
    P = V['position$0']; ch = charts(weld(P)[1][F], len(P)); r = []; b = 0
    for c in range(ch.max() + 1): a, f = trunk(*own(V, F[ch == c]), px, h, tol, minr); r.append((a, f + b)); b += len(a['position$0'])
    return {k: np.concatenate([a[k] for a, _ in r]) for k in V}, np.concatenate([f for _, f in r])


def bamboo(addon, out, rep):
    nm = 'rs_bamboo_bundle'; d, o = os.path.join(addon, BAM), os.path.join(out, BAM); os.makedirs(o, exist_ok=True); S, head = read_smd(os.path.join(d, nm + '.smd')); b = 0; V = {}; sets = []
    for m, (v, f) in S.items(): V = {k: np.concatenate([V[k], v[k]]) if k in V else v[k] for k in v}; sets.append(dict(mat=m, F=f + b)); b += len(v['position$0'])
    steps = []
    for st, tag in zip(CFG['bamboo'], BTAGS):
        NV, NS, info = step(V, sets, st, 'leaves', culms); write_smd(os.path.join(o, nm + tag + '.smd'), head, NV, NS); steps.append(dict(threshold=st[0], tris=sum(len(s['F']) for s in NS), **info))
    raw = open(os.path.join(d, nm + '.vmdl'), newline='', encoding='utf-8').read(); nl = '\r\n' if '\r\n' in raw else '\n'; vm = raw.replace('\r\n', '\n'); t5 = '\t' * 5; e = '\n' + t5 + '},\n'
    for tag in TAGS + BTAGS:                                       # our own blocks of an earlier run out
        for q in ('\t\tname = "%s%s"\n' % (nm, tag), 'mesh_name = "%s%s"\n' % (nm, tag)):
            while q in vm: k = vm.index(q); i = vm.rindex('\n' + t5 + '{\n', 0, k) + 1; vm = vm[:i] + vm[vm.index(e, k) + len(e):]
    if chain_of(vm) != [(nm, 0.)]: raise SystemExit('lod_remesh: %s.vmdl has a LOD chain of its own (%s): not touched' % (nm, chain_of(vm)))

    def more(vm, cls, edit):
        i = vm.rindex(t5 + '{\n', 0, vm.index('_class = "%s"\n' % cls)); j = vm.index(e, i) + len(e); return vm[:j] + ''.join(edit(vm[i:j], tag, st[0]) for tag, st in zip(BTAGS, CFG['bamboo'])) + vm[j:]
    vm = more(vm, 'RenderMeshFile', lambda b, s, t: b.replace('name = "%s"' % nm, 'name = "%s%s"' % (nm, s), 1).replace(nm + '.smd', nm + s + '.smd'))
    vm = more(vm, 'LODGroup', lambda b, s, t: b.replace('mesh_name = "%s"' % nm, 'mesh_name = "%s%s"' % (nm, s)).replace('switch_threshold = 0.0', 'switch_threshold = %.1f' % t))
    open(os.path.join(o, nm + '.vmdl'), 'w', newline='', encoding='utf-8').write(vm.replace('\n', nl))
    rep['bamboo'] = dict(model=BAM + nm + '.vmdl', chain=[(nm, 0.)] + [(nm + s, t[0]) for s, t in zip(BTAGS, CFG['bamboo'])], steps=steps)


if __name__ == '__main__':
    a = sys.argv[1:]

    def opt(k, d):
        if k in a: i = a.index(k); v = a[i + 1]; del a[i:i + 2]; return v
        return d
    addon = opt('--addon', os.environ.get('MV_OUT') or os.path.join(OUT, 'addon')); out = opt('--out', addon); rp = opt('--report', os.path.join(OUT, 'remesh_lods.json')); names = a or list(CFG); bad = [n for n in names if n not in CFG]
    if bad: raise SystemExit('lod_remesh: unknown %s (known: %s)' % (' '.join(bad), ' '.join(CFG)))
    if os.environ.get('MV_REMESH', '1') == '0': print('lod_remesh: MV_REMESH=0, nothing written'); sys.exit(0)
    rep = json.load(open(rp)) if os.path.exists(rp) else {}
    for n in names: (bamboo(addon, out, rep) if n == 'bamboo' else banyan(n, addon, out, rep)); print('%-10s %s' % (n, '  '.join('t %g: %d (%s)' % (s['threshold'], s['tris'], ', '.join('%s %d -> %d' % (k, *s[k]) for k in s if k in ('leaf', 'wood'))) for s in rep[n]['steps'])), flush=True)
    json.dump(rep, open(rp, 'w'), indent=1); print('->', rp)
