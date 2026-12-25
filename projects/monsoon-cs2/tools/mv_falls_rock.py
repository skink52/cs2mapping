"""mg_monsoon: the rock the west waterfall runs over (fix round after skink52's second live test, 24 Dec 2026: "the sides of the waterfall
(from the stone texture) float - the ground doesn't meet it ... the stone sides should extend back further, the randomly placed rocks should
be placed more throughtfully to the face that it's not dirt the waterfall falls off, it's solid stone, and the edges of the stone section need
to be softened").

usage: python tools/mv_falls_rock.py sculpt     model the rock again -> tools/data/falls_rock.npz (about 20 s; needs fast_simplification)
       python tools/mv_falls_rock.py check      closed, rooted in the ground on every side, off the walkway, the ramps and the water's way

One rock from bank to bank replaces the 18-u slab, its two hanging curbs, the river-rock "pills" laid along them and the four round
boulders that stood round the fall (mv_places 1-4). It is modelled as a signed distance field (sculpt.py's primitives):
- the sill the river runs over, 16 u thick over the walkway behind the fall (its underside stays the flat z the caustics need), its front
  edge rounded, three low teeth on it where the water parts (mv_waterfall.TONGUES' gaps): part of the rock, not loose stones;
- on both sides the shoulder: from the water's edge out into the bank (|dy| 190 .. 470) and back under the gate past its pier line
  (x FALL_X + 113 .. - 340), so no edge ends in the air; its top runs into the bank's slope along a noisy line; behind the fall's ends it
  comes down as the side wall of the walkway (the way in from the pool, |dy| 190 .. 240, stays open); the banks beside the fall wear a
  skin of the same rock down into the pool;
- the crags at the gate's foot (where boulders 1 and 2 stood, inside their old footprint) stepping down toward the pool in blocks;
- bedding: hard and soft layers of 20-62 u, dipping downstream and into the bank, and joint blocks set in and out: the same rock everywhere.
The two blocks that lay on the banks (boulders 3 and 4) are blocks fallen from that cliff now, in the same places: a large one, a smaller
one against it, chips, sunk and tipped toward the pool.
The mesh is kept in tools/data (the same on every machine); MV_FALLS_BEDROCK=0: the slab, curbs and boulders as before.
Texture: laid on from the side each face looks to and on over its top (uvs()); the few parting lines lie on ridges.
Nothing here is compiled or seen in CS2. AI-generated (Claude) for skink52, 24 Dec 2026.
"""
import os, sys, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout as L

ON = os.environ.get('MV_FALLS_BEDROCK', '1') != '0'
DATA = os.path.join(HERE, 'data', 'falls_rock.npz')
MAT = 'materials/de_ancient/hr_ancient_blend_groundrock04-groundmoss02-wet-b.vmat'      # mv_places.BOULDER_MAT
REP = 300.0                 # u per texture repeat
CEIL = -18.0                # the sill's underside, relative to the river's level (mv_waterfall.caustics_mesh)
H = 6.0                     # grid
BOX = ((-346.0, -486.0, -200.0), (308.0, 486.0, 330.0))        # x from FALL_X, y from the river's line, z
TRIS = 12500
# teeth on the sill where the tongues part: (dy, x from the brink, half length, half width, top over the water)
TEETH = ((-141.0, -13.0, 27.0, 8.0, 9.0), (-66.0, -16.0, 32.0, 9.5, 13.0), (23.0, -11.0, 22.0, 7.0, 7.0), (101.0, -15.0, 29.0, 8.5, 11.0))
# crag blocks: (side, x, |dy|, half x, half y, top z, yaw, tilt x, tilt y, taper)
CRAGS = ((-1, -48, 378, 98, 84, 278, 9, 3, -4, 0.20), (-1, 6, 334, 50, 44, 196, -14, 5, 3, 0.16), (-1, 46, 392, 46, 52, 158, 20, -4, 3, 0.14),
         (1, -40, 388, 106, 80, 300, -8, -3, 4, 0.24), (1, -14, 318, 56, 38, 176, 12, 4, -4, 0.15), (1, 56, 366, 44, 50, 148, -18, -4, -4, 0.12))
# fallen blocks: (side, x, |dy|, half sizes, yaw, pitch, roll, how much of the height stands over the ground)
FALLEN = ((-1, 196, 342, (62, 46, 44), 24, 9, -13, 0.74), (-1, 254, 306, (32, 25, 22), -20, -14, 10, 0.70), (-1, 236, 392, (22, 18, 15), 50, 12, 8, 0.7),
          (1, 208, 348, (56, 50, 40), -31, 8, 14, 0.74), (1, 158, 306, (30, 22, 20), 15, 16, -8, 0.66), (1, 262, 322, (21, 17, 14), 70, -10, 12, 0.7))


def _wf():
    import mv_waterfall as WF
    return WF


def _ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t)


def _rot(yaw, pitch, roll):
    a, b, c = (math.radians(v) for v in (yaw, pitch, roll))
    Z = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.0]])
    Y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1.0, 0], [-math.sin(b), 0, math.cos(b)]])
    X = np.array([[1.0, 0, 0], [0, math.cos(c), -math.sin(c)], [0, math.sin(c), math.cos(c)]])
    return Z @ Y @ X


def _ground(X, S):
    lp = _wf().lip(); return L.height(lp['x'] + np.asarray(X, float), lp['y'] + np.asarray(S, float))


def _layers(b, seed):
    """hard and soft beds: -> offset (-1 .. 1) at bedding height b"""
    rng = np.random.RandomState(seed); z = -260.0; edges, off = [z], []
    while z < 420.0: w = rng.uniform(20.0, 62.0); z += w; edges.append(z); off.append(rng.uniform(-1.0, 1.0))
    edges = np.array(edges); off = np.array(off); k = np.clip(np.searchsorted(edges, b) - 1, 0, len(off) - 1)
    t = (b - edges[k]) / (edges[k + 1] - edges[k])
    return off[k] + 0.55 * (1.0 - (2.0 * t - 1.0) ** 2) - 0.35 - 0.9 * np.exp(-((np.minimum(t, 1.0 - t)) * (edges[k + 1] - edges[k]) / 2.6) ** 2)


def _joints(P, seed, size=(92.0, 70.0, 104.0)):
    """joint blocks: a value (-1 .. 1) per cell of a stretched, jittered lattice, with a groove along the joints"""
    from scipy.spatial import cKDTree
    rng = np.random.RandomState(seed); lo, hi = np.array(BOX[0]), np.array(BOX[1]); s = np.array(size)
    n = np.ceil((hi - lo) / s).astype(int) + 1; g = np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing='ij'), -1).reshape(-1, 3)
    C = (lo + (g + rng.uniform(0.12, 0.88, g.shape)) * s) / s; val = rng.uniform(-1, 1, len(C))
    d, i = cKDTree(C).query(P / s, k=2, workers=1); return val[i[:, 0]], np.exp(-((d[:, 1] - d[:, 0]) * s.mean() / 5.0) ** 2)


def beds(P, seed=5):
    """how far the rock's faces step out (+) or in (-) at P, in u"""
    from noise import fbm
    X, S, Z = P.T; w = fbm(X / 170.0, S / 170.0, Z / 170.0, 3, seed=11)
    b = Z + 0.24 * X + 0.16 * np.abs(S) + 34.0 * w
    jv, jg = _joints(P + 7.0 * np.stack([w, -w, w], 1), 77 + seed)
    keep = np.clip(0.75 + 1.1 * fbm(X / 95.0, S / 95.0, Z / 240.0, 2, seed=23), 0.15, 1.25)        # a bed does not run the same all along
    return 6.5 * keep * _layers(b, 31 + seed) + 8.0 * jv - 4.5 * jg + 4.4 * fbm(X / 44.0, S / 44.0, Z / 30.0, 3, seed=37)


def field(P):
    """the signed distance (about, u) of the bedrock at P (x from FALL_X, y from the river's line, z)"""
    import sculpt as SC
    from noise import fbm
    X, S, Z = P.T; D = np.abs(S); zt = _wf().lip()['z_top']; bd = beds(P); G = _ground(X, S)
    n1 = fbm(X / 85.0, S / 85.0, 0.0 * X, 3, seed=3); n2 = fbm(X / 38.0, S / 38.0, 0.0 * X + 4.0, 3, seed=4)
    # ---- the sill under the river, its front edge rounded and a little broken, sagging away upstream under the water
    top = zt - 2.6 + 0.9 * n2 - 9.0 * _ss(-6.0, -34.0, X)
    front = 114.0 - 3.0 * (0.5 + 0.5 * n2) - 0.25 * np.clip(zt - 8.0 - Z, 0, None)
    sill = SC.smax(SC.smax(Z - top, X - front, 7.0), np.maximum(-36.0 + 3.0 * n1 - X, D - 214.0), 5.0)
    teeth = np.full(len(P), 1e3)
    for (dy, dx, hl, hw, th) in TEETH:                         # water-worn: long down the flow, a blunt nose upstream, steep to the brink
        q = (P - np.array([112.0 + dx, dy, zt - 6.0])) / np.array([hl, hw, th + 6.0]); q[:, 0] = np.where(q[:, 0] > 0, q[:, 0] * 1.5, q[:, 0])
        q[:, 1] += 0.35 * np.sin(q[:, 0] * 2.0 + dy); r = np.linalg.norm(q, axis=1); teeth = np.minimum(teeth, (r - 1.0) * hw * 0.9 + 1.2 * n2)
    sill = SC.smin(sill, teeth, 6.0)
    sill = np.maximum(sill, zt + CEIL - Z)                     # the flat underside over the walkway
    # ---- the shoulders
    low = _ss(-40.0, -100.0, X)                                # under the gate: a ledge along the water
    t0 = zt + 12.5 + 2.5 * n2 + (30.0 * _ss(218.0, 335.0, D) + 11.0 * n1 * _ss(212.0, 260.0, D)) * (1.0 - 0.55 * low)
    t1 = np.maximum(G + 11.0 + 15.0 * n1, t0 - 14.0)
    w = _ss(325.0, 405.0, D); T = t0 * (1.0 - w) + t1 * w - 62.0 * _ss(402.0 + 22.0 * n1, 478.0, D)
    T = T - 13.0 * _ss(60.0, 112.0, X) * _ss(232.0, 300.0, D)  # it steps down toward the pool
    F = 112.5 + 13.0 * _ss(262.0, 305.0, D) - 62.0 * _ss(345.0, 440.0, D) + 9.0 * n1 * _ss(240.0, 290.0, D) \
        + 0.30 * np.clip(T - Z, 0, 90) * _ss(262.0, 300.0, D)
    inner = 189.5 + 2.0 * n2 + low * (13.0 + 8.0 * n1)
    sm = _ss(196.0, 236.0, D)                                  # the beds show from the curb outward, not beside the water's own edge
    side = SC.smax(SC.smax(Z - T - 0.35 * bd * sm, X - F - bd * sm, 9.0), inner - D, 6.0)
    side = np.maximum(side, np.maximum(-340.0 - X, D - 480.0))
    # the way in behind the fall: open from the pool side at |dy| 190 .. 240, closing outward as the bank rises (the ground is at z 14 there)
    wall = 236.0 + 24.0 * _ss(66.0, 108.0, X) + 24.0 * _ss(58.0, 2.0, Z) + 3.0 * n1 + 0.12 * np.clip(bd, -8, 4)
    cave = np.maximum(np.maximum(Z - (zt + CEIL - 3.5), D - wall), -4.0 - X + 2.0 * n2)
    side = SC.smax(side, -cave, 11.0)
    d = SC.smin(sill, side, 5.0)
    # ---- the crags at the gate's foot
    for (sg, cx, cd, hx, hy, zc, yaw, tx, ty, tap) in CRAGS:
        zb = 30.0; h = np.array([hx, hy, (zc - zb) / 2.0 + 60.0]); R = _rot(yaw * sg, tx, ty * sg); q = (P - np.array([cx, sg * cd, zc - h[2]])) @ R
        k = 1.0 - tap * np.clip(q[:, 2] / h[2] * 0.5 + 0.5, 0, 1); q = np.stack([q[:, 0] / k, q[:, 1] / k, q[:, 2]], 1)
        b = SC.rbox(q, (0, 0, 0), h, 15.0) - 1.25 * bd - 7.0 * n1
        d = SC.smin(d, np.maximum(b, 268.0 - D), 9.0)          # (none hangs over the water or the walkway)
    d = np.maximum(d, np.where((D > 236.0) | (X < -4.0), (G - 22.0) - Z, zt + CEIL - 4.5 - Z))      # cut off well inside the ground; over the walkway and its ways in it ends at its underside
    # ---- a pillar under the sill behind each end of the fall, its foot spread out in the pool (mv_waterfall.abutments' four blocks until now)
    f = np.clip((22.0 - Z) / 80.0, 0, 1); px = np.abs(X - 110.0 - 5.0 * f ** 2) - (6.5 + 7.0 * f ** 2 + 1.5 * n2); pd = np.abs(D - 174.0) - (10.5 + 3.0 * f + 2.0 * n1)
    d = SC.smin(d, np.maximum(SC.smax(SC.smax(px, pd, 7.0) - 0.22 * bd, Z - (zt + CEIL + 3.0), 1.0), np.maximum(D - 188.5, 102.5 - X)), 5.0)
    # ---- the skin of rock on the banks beside the fall, down into the pool: the ground there is stone, not earth. It lies on the ground (3-9 u, in low
    # ledges; no more than 4 u where people walk in behind the fall) and dips under it along a ragged line
    m = _ss(258.0 + 40.0 * n1, 188.0 + 40.0 * n1, X - 34.0 * _ss(210.0, 300.0, D) * n1) * _ss(382.0 + 46.0 * n1, 318.0 + 46.0 * n1, D) * _ss(132.0, 156.0, D) * _ss(-58.0, -44.0, X)
    way = _ss(150.0, 120.0, X) * _ss(262.0, 236.0, D); st = 5.0 + 5.5 * np.clip(0.18 * bd, -0.5, 1.0) + 2.0 * n2
    a = -14.0 + m * (14.0 + np.where(D > 180.0, st * (1.0 - way) + np.minimum(st, 3.4) * way, 4.0))
    lp = _wf().lip(); Gm = np.where((np.abs(X) < 320.0) & (D < 420.0), _wf()._wet_hilo(lp['x'] + X, lp['y'] + S)[0], G)      # the terrain as built: its cells cut the corner at the drop
    Gm = np.where(X < 0.0, np.minimum(Gm, zt + CEIL - 6.0), Gm)
    skin = np.maximum((Z - (np.maximum(G, Gm) + a)) * 0.82, np.maximum((G - 22.0) - Z, np.maximum(np.where(X < 0.0, 197.0, 128.0) - D, np.maximum(X - 300.0, -60.0 - X))))
    return SC.smin(d, skin, 3.0)


def fallen_field(P):
    """the blocks on the banks"""
    import sculpt as SC
    from noise import fbm
    X, S, Z = P.T; d = np.full(len(P), 1e3); n = fbm(X / 40.0, S / 40.0, Z / 40.0, 3, seed=8)
    for k, (sg, cx, cd, h, yaw, pi_, ro, out) in enumerate(FALLEN):
        g = float(_ground(np.array([cx]), np.array([sg * cd]))[0]); R = _rot(yaw * sg, pi_, ro * sg); c = np.array([cx, sg * cd, g + h[2] * (2.0 * out - 1.0)])
        q = (P - c) @ R; b = SC.rbox(q, (0, 0, 0), h, 0.16 * min(h))
        # two corners broken off along flat faces
        rr = np.random.RandomState(500 + k)
        for _ in range(3):
            v = np.array([rr.choice([-1, 1]) * rr.uniform(0.5, 1), rr.choice([-1, 1]) * rr.uniform(0.5, 1), rr.uniform(0.2, 1.0)]); v /= np.linalg.norm(v)
            b = SC.smax(b, q @ v - rr.uniform(0.80, 0.98) * float(np.abs(v) @ np.array(h)) * 0.86, 0.10 * min(h))
        lay = np.interp((q[:, 2] / h[2]) % 0.8, [0, .08, .4, .72, .8], [-1.0, 0.1, 0.5, 0.1, -1.0])
        d = np.minimum(d, b - 0.045 * min(h) * lay - 0.075 * min(h) * n)
    return np.maximum(d, _ground(X, S) - 16.0 - Z)


def _tets(F, lo, h):
    """marching tetrahedra (six to a cell): a closed, evenly wound, two-sided surface of F = 0 whatever its shape -> V, T facing +F"""
    n = np.array(F.shape); idx = lambda q: (q[..., 0] * n[1] + q[..., 1]) * n[2] + q[..., 2]
    c = np.stack(np.meshgrid(*[np.arange(k - 1) for k in n], indexing='ij'), -1).reshape(-1, 3); f = F.ravel(); ins = f < 0
    cor = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]])
    I = np.stack([idx(c + k) for k in cor], 1); s = ins[I].sum(1); I = I[(s > 0) & (s < 8)]
    A = np.concatenate([I[:, list(t)] for t in ((0, 5, 1, 6), (0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6))])
    s = ins[A].sum(1); E = []                                  # triangles as three grid edges (inside end, outside end)
    for one in (True, False):
        B = A[s == (1 if one else 3)]
        if len(B):
            k = np.argmax(ins[B] == one, 1); o = np.array([[1, 2, 3], [0, 3, 2], [0, 1, 3], [0, 2, 1]])[k]; r = np.arange(len(B)); p = B[r, k]
            q = B[r[:, None], o]; e = np.stack([np.stack([p] * 3, 1), q], 2); E.append(e if one else e[:, :, ::-1])
    B = A[s == 2]
    if len(B):
        o = np.argsort(~ins[B], axis=1, kind='stable'); B = np.take_along_axis(B, o, 1); a, b, u, v = B.T
        q = [np.stack(t, 1) for t in ((a, u), (a, v), (b, v), (b, u))]
        E += [np.stack([q[0], q[1], q[2]], 1), np.stack([q[0], q[2], q[3]], 1)]
    E = np.concatenate(E); key = E[..., 0] * len(f) + E[..., 1]; uq, T = np.unique(key.ravel(), return_inverse=True); T = T.reshape(-1, 3)
    i, j = uq // len(f), uq % len(f); g = lambda k: np.stack([k // (n[1] * n[2]), k // n[2] % n[1], k % n[2]], 1).astype(float)
    t = np.clip(f[i] / (f[i] - f[j]), 0.08, 0.92)[:, None]; V = np.asarray(lo, float) + h * (g(i) * (1 - t) + g(j) * t)
    # each triangle faces from its inside ends to its outside ends
    d = (g(uq[T] .ravel() % len(f)) - g(uq[T].ravel() // len(f))).reshape(-1, 3, 3).sum(1); nn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    fl = np.einsum('ij,ij->i', d, nn) < 0; T[fl] = T[fl][:, ::-1]
    return V, T


def _twice(T):
    """edges a closed two-sided surface would not have -> how many"""
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); k = e[:, 0].astype(np.int64) * (int(T.max()) + 1) + e[:, 1]; r = e[:, 1].astype(np.int64) * (int(T.max()) + 1) + e[:, 0]
    return int(len(k) - len(np.unique(k)) + (~np.isin(k, r)).sum())


def _mesh(fn, lo, hi, h, tris, smooth=3):
    import sculpt as SC, fast_simplification as FS
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy import ndimage
    grid = lambda n_, s_: np.stack(np.meshgrid(*[lo[i] + np.arange(n_[i]) * s_ for i in range(3)], indexing='ij'), -1).reshape(-1, 3)
    run = lambda q: np.concatenate([fn(q[i:i + 200000]) for i in range(0, len(q), 200000)])
    lo, hi = np.asarray(lo, float), np.asarray(hi, float); n = np.ceil((hi - lo) / h).astype(int) + 1; K = 4
    nc = (n - 1) // K + 2; C = run(grid(nc, h * K)).reshape(nc)           # coarse first: the fine field only near the surface
    F = ndimage.map_coordinates(C, np.meshgrid(*[np.arange(k) / K for k in n], indexing='ij'), order=1).ravel(); near = np.abs(F) < 1.6 * K * h
    F[near] = run(grid(n, h)[near]); F = F.reshape(n); F = np.where(np.abs(F) < 1e-3, 1e-3, F)
    for a in (F[0], F[-1], F[:, 0], F[:, -1], F[:, :, 0], F[:, :, -1]): a[...] = np.maximum(a, 0.5 * h)
    V, T = _tets(F, lo, h)
    lab = connected_components(coo_matrix((np.ones(len(T)), (T[:, 0], T[:, 1])), shape=(len(V),) * 2), directed=False)[1]
    lb = lab[T[:, 0]]; cnt = np.bincount(lb); T = T[cnt[lb] >= 600]        # crumbs and closed bubbles go
    used = np.unique(T); rm = np.full(len(V), -1); rm[used] = np.arange(len(used)); V, T = V[used], rm[T]; V = SC.taubin(V, T, smooth); n0 = len(T)
    v, t = V, T
    for part in (4, 1):                                        # in two steps, folds the simplifier leaves taken out after each
        v, t = FS.simplify(v.astype('f4'), t.astype('i4'), target_count=int(tris * part), agg=5); v, t = _unfold(*_clean(*_unfold(np.asarray(v, float), np.asarray(t, int))))
    print('  %d -> %d triangles, %d bad edges' % (n0, len(t), _twice(t)))
    return v, t


def _unfold(V, T):
    """the simplifier does not look at the surface's shape: take out doubled faces (two on the same three corners) and part the sheets that
    now share an edge (the faces round such an edge paired by angle, each fan of faces gets its own corner)"""
    for it in range(14):
        T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
        u, inv, c = np.unique(np.sort(T, 1), axis=0, return_inverse=True, return_counts=True); inv = inv.ravel()
        if (c > 1).any():
            keep = c[inv] == 1; odd = np.zeros(len(u), bool); odd[c % 2 == 1] = True; first = np.zeros(len(T), bool); first[np.unique(inv, return_index=True)[1]] = True
            T = T[keep | (odd[inv] & first)]
        ed = {}
        for k, t in enumerate(T.tolist()):
            for i in range(3): a, b = t[i], t[(i + 1) % 3]; ed.setdefault((min(a, b), max(a, b)), []).append((k, a < b))
        join = {}
        for (a, b), q in ed.items():
            if len(q) == 2: join[(a, b)] = [(q[0][0], q[1][0])]; continue
            x = V[b] - V[a]; x /= np.linalg.norm(x) + 1e-12; e1 = np.cross(x, (1.0, 0, 0) if abs(x[0]) < 0.8 else (0, 1.0, 0)); e1 /= np.linalg.norm(e1); e2 = np.cross(x, e1)
            q = sorted(q, key=lambda r: math.atan2(*[(V[T[r[0]]].mean(0) - V[a]) @ e_ for e_ in (e2, e1)]))
            m = len(q); s0 = next((i for i in range(m) if q[i][1] and not q[(i + 1) % m][1]), 0); join[(a, b)] = [(q[(s0 + 2 * i) % m][0], q[(s0 + 2 * i + 1) % m][0]) for i in range(m // 2)]
        inc = {}
        for k, t in enumerate(T.tolist()):
            for i in t: inc.setdefault(i, []).append(k)
        nbr = {}
        for (a, b), js in join.items():
            for f, g in js:
                for v in (a, b): nbr.setdefault((v, f), []).append(g); nbr.setdefault((v, g), []).append(f)
        new = []; T = T.copy()
        for v, fs in inc.items():
            left = set(fs); first = True
            while left:
                st = [left.pop()]; fan = []
                while st:
                    f = st.pop(); fan.append(f)
                    for g in nbr.get((v, f), ()):
                        if g in left: left.discard(g); st.append(g)
                if not first:
                    for f in fan: T[f][T[f] == v] = len(V) + len(new)
                    new.append(V[v])
                first = False
        if new: V = np.concatenate([V, np.array(new)])
        if not _twice(T): break
        e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); fk = np.tile(np.arange(len(T)), 3)       # what is still wrong: those faces out, the hole closed by a fan
        N_ = len(V); k = e[:, 0].astype(np.int64) * N_ + e[:, 1]; u, c = np.unique(k, return_counts=True); badf = np.unique(fk[np.isin(k, u[c > 1])])
        if it > 2: badf = np.nonzero(np.isin(T, np.unique(T[badf])).any(1))[0]      # (a small hole closed the same way again: a wider one)
        T = np.delete(T, badf, 0); e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); k = set(map(tuple, e.tolist())); nx = {}
        for a, b in k:
            if (b, a) not in k: nx.setdefault(b, []).append(a)
        add = []
        while nx:
            lp = [next(iter(nx))]
            while True:
                q = nx.get(lp[-1])
                if not q: break
                c_ = q.pop()
                if not q: del nx[lp[-1]]
                if c_ in lp: i = lp.index(c_); add += [[c_, lp[j], lp[j + 1]] for j in range(i + 1, len(lp) - 1)]; lp = lp[:i + 1]
                else: lp.append(c_)
        if add: T = np.concatenate([T, np.array(add)])
    return V, T


def _clean(V, T):
    """collapse needles where that keeps the surface closed"""
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
    for _ in range(20):
        a = 0.5 * np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1); bad = np.nonzero(a < 0.5)[0]
        if not len(bad): break
        done = set(); rm = np.arange(len(V)); nb = {}
        for q in T.tolist():
            for i in q: nb.setdefault(i, set()).update(q)
        for t in bad:
            tr = [int(i) for i in T[t]]
            if any(i in done for i in tr): continue
            ring = lambda i: nb[i] - {i}
            for l, i, j in sorted((float(np.linalg.norm(V[tr[k]] - V[tr[(k + 1) % 3]])), tr[k], tr[(k + 1) % 3]) for k in range(3)):
                if len(ring(i) & ring(j)) != 2: continue       # (would pinch the surface)
                r_ = ring(i) | ring(j); V[i] = 0.5 * (V[i] + V[j]); rm[j] = i; done |= r_; break
        if not done: break
        T = rm[T]; T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
    used = np.unique(T); rm = np.full(len(V), -1); rm[used] = np.arange(len(used)); return V[used], rm[T]


def sculpt():
    zt = _wf().lip()['z_top']; V, T = _mesh(field, *BOX, H, TRIS)
    out = dict(V=V, T=T)
    for sg, nm in ((-1, 'S'), (1, 'N')):
        out['V' + nm], out['T' + nm] = _mesh(lambda P: np.maximum(fallen_field(P), -sg * P[:, 1]), (100.0, 250.0 if sg > 0 else -450.0, -60.0), (300.0, 450.0 if sg > 0 else -250.0, 220.0), 5.0, 1100)
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    np.savez_compressed(DATA, **{k: (v.astype('f4') if k[0] == 'V' else v.astype('i4')) for k, v in out.items()})
    for k in ('', 'S', 'N'): print('falls rock %-1s %d vertices, %d triangles, z %.0f..%.0f' % (k, len(out['V' + k]), len(out['T' + k]), out['V' + k][:, 2].min(), out['V' + k][:, 2].max()))


_CACHE = {}


def shapes(world=True):
    """-> [(verts, faces, mats)]: the bedrock and the two groups of fallen blocks, in the map"""
    if 'd' not in _CACHE: _CACHE['d'] = {k: v for k, v in np.load(DATA).items()}
    lp = _wf().lip(); o = np.array([lp['x'], lp['y'], 0.0]); d = _CACHE['d']
    return [([tuple(float(c) for c in p) for p in d['V' + k].astype(float) + o], [[int(i) for i in t] for t in d['T' + k]], [MAT] * len(d['T' + k])) for k in ('', 'S', 'N')]


def top_at(x, y, zmax=1e9):
    """the highest surface of the bedrock at (x, y) under zmax, or None"""
    v, f, _ = shapes()[0]; T = np.asarray(v)[np.asarray(f)]; a, b, c = T[:, 0], T[:, 1], T[:, 2]
    k = (T[:, :, 0].min(1) <= x) & (T[:, :, 0].max(1) >= x) & (T[:, :, 1].min(1) <= y) & (T[:, :, 1].max(1) >= y); a, b, c = a[k], b[k], c[k]
    den = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1]); ok = np.abs(den) > 1e-9; den = np.where(ok, den, 1.0)
    l1 = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / den; l2 = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / den; l3 = 1 - l1 - l2
    ok &= (l1 >= 0) & (l2 >= 0) & (l3 >= 0); z = (l1 * a[:, 2] + l2 * b[:, 2] + l3 * c[:, 2])[ok]; z = z[z < zmax]
    return float(z.max()) if len(z) else None


def spills():
    """-> [(x, y, z)] two spots a side where a little water runs over the rock's edge beside the fall (mv_falls_fx trickles): just in front of
    the face at |dy| 214 and 250, at the top of the drop"""
    lp = _wf().lip(); out = []
    for sg in (-1.0, 1.0):
        for dy in (214.0, 252.0):
            y = lp['y'] + sg * dy; x = None
            for q in np.arange(150.0, 60.0, -2.0):
                t = top_at(lp['x'] + q, y)
                if t is not None and t > lp['z_top'] - 6.0: x = lp['x'] + q; break
            if x is not None: out.append((x + 5.0, y, top_at(x, y) - 3.0))
    return out


def _sides(V, F):
    """-> per triangle which way it looks (0 downstream, 1 +y, 2 upstream, 3 -y): a top goes with the side below it, so its picture runs on over
    the edge; smoothed over the neighbours, so the parting lines are few and lie on ridges"""
    from scipy.sparse import coo_matrix
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); ar = np.linalg.norm(n, axis=1); n /= ar[:, None] + 1e-9
    h = np.array([(1.0, 0), (0, 1.0), (-1.0, 0), (0, -1.0)]); m = len(F); w = np.sqrt(ar)[:, None]
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); fi = np.tile(np.arange(m), 3); k = e[:, 0] * (len(V) + 1) + e[:, 1]; o = np.argsort(k, kind='stable'); q = np.nonzero(k[o][1:] == k[o][:-1])[0]
    i, j = fi[o][q], fi[o][q + 1]; A = coo_matrix((np.ones(2 * len(i)), (np.r_[i, j], np.r_[j, i])), shape=(m, m)).tocsr()
    own = np.maximum(n[:, :2] @ h.T, 0) ** 2 * w; s = own.copy(); nb = (A @ w) + 1e-9
    for _ in range(10): s = 0.60 * own + 0.40 * w * (A @ s) / nb
    k = s.argmax(1); r = np.arange(m); c = np.maximum(n[:, :2] @ h.T, 0); bad = (c[r, k] < 0.35) & (n[:, 2] < 0.75) & (c.max(1) > c[r, k] + 0.2)
    k[bad] = c[bad].argmax(1); return k


def uvs(v, f):
    """per face the picture laid on from the side it looks to and drawn on over the top (v runs up a face and back across what lies over it):
    level beds stay level everywhere and nothing is smeared"""
    lp = _wf().lip(); V = np.asarray(v, float) - np.array([lp['x'], lp['y'], 0.0]); out = []; F = [list(t) for t in f]
    L_ = _sides(V, np.array([t[:3] for t in F])); H_ = ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))
    for t, k in zip(F, L_):
        p = V[t]; n = np.cross(p[1] - p[0], p[2] - p[0]); g = -1.0 if n[2] < -0.25 * np.linalg.norm(n) else 1.0        # (an underside: folded back the other way)
        hx, hy = H_[k]; out.append([(float((-hy * q[0] + hx * q[1]) / REP + 0.37 * k), float((g * (hx * q[0] + hy * q[1]) - q[2]) / REP)) for q in p])
    return out


def moss(v, f):
    """-> per vertex moss 0..1: on tops and ledges, in patches, thick away from the water, none where the river and its spray keep it scoured"""
    from noise import fbm
    lp = _wf().lip(); V = np.asarray(v, float); F = np.asarray(f); n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N = np.zeros_like(V)
    for k in range(3): np.add.at(N, F[:, k], n)
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9
    D = np.abs(V[:, 1] - lp['y']); up = _ss(0.45, 0.86, N[:, 2]); a = fbm(V[:, 0] / 60.0, V[:, 1] / 60.0, V[:, 2] / 60.0, 3, seed=61); b = fbm(V[:, 0] / 19.0, V[:, 1] / 19.0, V[:, 2] / 19.0, 2, seed=62)
    low = 1.0 - 0.40 * _ss(20.0, 8.0, V[:, 2] - L.height(V[:, 0], V[:, 1]))      # thinner on the skin people walk on
    m = low * up * np.clip(0.44 + 1.5 * a + 0.55 * b, 0, 0.92) + 0.34 * np.clip(a + 0.4 * b - 0.05, 0, 1) * (N[:, 2] > -0.2)
    return np.clip(m * _ss(196.0, 236.0, D) + 0.35 * up * np.clip(b, 0, 1) * _ss(185.0, 200.0, D), 0, 1)


def plants(W):
    """ferns where soil gathers: along the foot of the crags on the shoulders' tops and in front of the cliff. On the rock's own surface"""
    import mv_stock as S_
    lp = _wf().lip(); rng = np.random.RandomState(2412); n = 0
    for sg, X, d, sc in ((-1, 74, 300, 1.2), (-1, 88, 372, 0.9), (-1, 30, 262, 0.8), (1, 66, 300, 1.25), (1, 20, 262, 0.85), (1, 92, 330, 0.9), (1, 78, 268, 0.7), (-1, -78, 256, 0.8), (1, -84, 258, 0.9)):
        x, y = lp['x'] + X, lp['y'] + sg * d; q = [top_at(x + a, y + b) for a, b in ((0, 0), (9, 0), (-9, 0), (0, 9), (0, -9))]
        if any(t is None for t in q) or max(q) - min(q) > 13.0: continue
        if W.prop(None, x, y, min(q) - 1.0, float(rng.uniform(0, 360)), stock=S_.FERNS[rng.randint(len(S_.FERNS))], solid='0', reg=False, scale=sc, tag='stack', on_stone=True, ring_ok=True) is not None: n += 1
    return n


def build(W):
    """called from mv_places.waterfall() instead of the slab, the curbs and boulders 1-4"""
    from scipy.spatial import cKDTree
    n = 0
    for sh in shapes():
        m = moss(sh[0], sh[1]); t = cKDTree(np.asarray(sh[0], float))
        W.shape(sh, paint=lambda p, t=t, m=m: float(m[t.query(np.asarray(p, float))[1]]), smoothing=62.0, uvmap=uvs); n += len(sh[1])
    print('falls bedrock: %d triangles in 3 meshes, %d ferns on it' % (n, plants(W)))
    return n


def check():
    """-> (problems, numbers)"""
    if not ON: return [], {}
    c_ = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'create'))
    if c_ not in sys.path: sys.path.append(c_)
    import primitives as P
    prob = []; lp = _wf().lip(); nums = {}; zt = lp['z_top']
    for nm, sh in zip(('bedrock', 'blocks S', 'blocks N'), shapes()):
        q = P.check(sh); prob += ['falls rock %s: %s' % (nm, s) for s in q[:3]]; nums[nm] = len(sh[1])
    v, f, _ = shapes()[0]; V = np.asarray(v, float); F = np.asarray(f); X = V[:, 0] - lp['x']; S = V[:, 1] - lp['y']; D = np.abs(S)
    # rooted: over the banks no underside shows (each vertex's own column reaches the ground)
    c = V[F].mean(1); n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    cd = np.abs(c[:, 1] - lp['y']); cx = c[:, 0] - lp['x']; g = L.height(c[:, 0], c[:, 1])
    hang = (n[:, 2] < -0.5) & (c[:, 2] > g + 6.0) & ((cd > 262.0) | (cx < -40.0)); ar = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    air = np.zeros(len(F), bool)                               # (a ledge's underside over more rock is rock; one with nothing under it but the ground is not)
    for i in np.nonzero(hang)[0]:
        t = top_at(c[i, 0], c[i, 1], c[i, 2] - 1.0); air[i] = (t is None or t < g[i]) and c[i, 2] - g[i] > 34.0
    nums['ledge_undersides_u2'] = round(float(ar[hang].sum())); nums['hanging_u2'] = round(float(ar[air].sum()))
    if ar[air].sum() > 1500: prob.append('falls rock: %.0f u2 of underside more than 34 u in the air' % ar[air].sum())
    # the edge all round ends in the ground: the outermost vertices of each side are buried
    for s in (-1, 1):
        for x0 in range(-300, 100, 40):
            k = (np.abs(X - x0) < 22) & (S * s > 236);
            if not k.any(): prob.append('falls rock: no rock at x %+d on side %+d' % (x0, s)); continue
            o = k & (D > D[k].max() - 45.0); lo = (V[o, 2] - L.height(V[o, 0], V[o, 1])).min()
            if lo > -6.0: prob.append('falls rock: side %+d ends %.0f u over the ground at x %+d' % (s, lo, x0))
    # clear: the walkway with 72 u of headroom over it, and the two ways in from the pool, |dy| 194 .. 226
    sx0, sx1 = lp['shelf_x'][0] - lp['x'], lp['shelf_x'][1] - lp['x']; sz = lp['shelf_z']
    gz = L.height(V[:, 0], V[:, 1]); off = V[:, 2] > np.maximum(np.maximum(gz, _wf()._wet_hilo(V[:, 0], V[:, 1])[0]), -200) + 9.0         # (not the skin on the ground)
    k = (X > sx0) & (X < sx1) & (D < 200) & (V[:, 2] > sz - 2) & (V[:, 2] < sz + 72) & off
    if k.any(): prob.append('falls rock: %d vertices in the walkway' % int(k.sum()))
    k = (X > sx0) & (X < 150) & (D > 190) & (D < 226) & off & (V[:, 2] < np.minimum(np.maximum(gz, sz) + 72, zt + CEIL - 6.0))
    if k.any(): prob.append('falls rock: %d vertices in the ways in behind the fall' % int(k.sum()))
    # nothing in front of the falling water, nothing over the river but the teeth
    k = (D < 186) & (X > 127) & off & (V[:, 2] > lp['z_pool'])
    if k.any(): prob.append('falls rock: %d vertices in the fall (x to %+.0f)' % (int(k.sum()), X[k].max()))
    k = (D < 184) & (V[:, 2] > zt - 0.5); far = np.ones(int(k.sum()), bool)
    for (dy, dx, hl, hw, th) in TEETH: far &= ~((np.abs(X[k] - 112 - dx) < hl + 9) & (np.abs(S[k] - dy) < hw + 11))
    if far.any(): prob.append('falls rock: %d vertices stand out of the water beside the teeth' % int(far.sum()))
    nums['sill'] = tuple(round(float(q), 1) for q in (V[(D < 180), 2].min(), V[(D < 180), 2].max())); nums['spills'] = len(spills())
    return prob, nums


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'check'
    if cmd == 'sculpt': sculpt(); cmd = 'check'
    if cmd == 'check':
        p, n = check(); print(n); print('\n'.join(p) or 'falls rock: OK'); sys.exit(1 if p else 0)
    raise SystemExit(__doc__)
