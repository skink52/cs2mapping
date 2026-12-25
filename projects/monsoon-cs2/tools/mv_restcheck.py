"""mg_monsoon: does every stone rest on something? (pt9, skink52: "physics defying stone bricks")

  python mv_restcheck.py <map.vmap> [--json out.json] [--list N]

  world    every closed piece of the stone world meshes (a block, a course stone, a lintel), split by shared corners: its underside is sampled on a grid and
           each point looks 5 u down for another piece, the ground or a kit stone. The middle of the piece must lie over, or within 6 u of, what carries it.
  props    the stone kit props that stand on the ground: how far their weight hangs past the foot (the middle of each 20-u slice against the foot's hull).
A piece held by its side alone (a corbel, a trim let into a wall) is listed as 'side' and not counted: it is inside its neighbour by 8 u or more.
AI-generated (Claude) for skink52, 23 Dec 2026. Offline check of the generated map."""
import json, math, os, sys
import numpy as np

STONE = ('ancient_blend_wall', 'ancient_walls', 'ancient_wall', 'roofstone', 'roof_stone')
NOT = ('overlay', 'decal', 'trunk', 'water', 'wires', 'nearfield', 'grime', 'tiretracks', 'scorch')      # paint and vines carry nothing; everything else does
PROPS = ('aztec_walls/aztec_wall_03_rubble_corner', 'stock_lod/aztec_wall_03_rubble_corner', 'aztec_walls/aztec_wall_03_collapsed', 'aztec_walls/aztec_wall_03_stone', 'aztec_stairs_02_rock')


def split(T):
    """triangles -> the piece number of each (pieces = triangles joined by shared corners)"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    _, i = np.unique(np.round(T.reshape(-1, 3) * 20.0).astype(np.int64), axis=0, return_inverse=True); i = i.reshape(-1, 3); n = int(i.max()) + 1
    a = np.r_[i[:, 0], i[:, 1]]; b = np.r_[i[:, 1], i[:, 2]]
    return connected_components(coo_matrix((np.ones(len(a), np.int8), (a, b)), shape=(n, n)), directed=False)[1][i[:, 0]]


class Down:
    """rays straight down on triangles with owner numbers"""
    B = 64.0

    def __init__(self, T, own):
        self.T, self.own = T, own; lo = np.floor(T[:, :, :2].min(1) / self.B).astype(int); hi = np.floor(T[:, :, :2].max(1) / self.B).astype(int); self.b = {}
        w = hi - lo + 1; m = w[:, 0] * w[:, 1]; ti = np.repeat(np.arange(len(T)), m); k = np.arange(len(ti)) - np.repeat(np.cumsum(m) - m, m)
        key = (lo[ti, 0] + k % w[ti, 0]) * 100003 + lo[ti, 1] + k // w[ti, 0]; o = np.argsort(key, kind='stable'); key, ti = key[o], ti[o]; c = np.nonzero(np.diff(key))[0] + 1
        for s, e in zip(np.r_[0, c], np.r_[c, len(key)]): self.b[int(key[s])] = ti[s:e]

    def heights(self, P, me, r=0.0):
        """for points P (n, 2): lists of the z of every other piece's surface over them -> [(z, facing up?)]"""
        ks = {int(math.floor(x / self.B)) * 100003 + int(math.floor(y / self.B)) for x, y in P}; c = [self.b[k] for k in ks if k in self.b]
        if not c: return [np.zeros((0, 2))] * len(P)
        c = np.unique(np.concatenate(c)); c = c[self.own[c] != me]; T = self.T[c]; out = []
        a, b, d = T[:, 0, :2], T[:, 1, :2], T[:, 2, :2]; D = (b[:, 1] - d[:, 1]) * (a[:, 0] - d[:, 0]) + (d[:, 0] - b[:, 0]) * (a[:, 1] - d[:, 1]); ok = np.abs(D) > 1e-6
        T, a, b, d, D = T[ok], a[ok], b[ok], d[ok], D[ok]; up = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, 2] > 0
        for x, y in P:
            u = ((b[:, 1] - d[:, 1]) * (x - d[:, 0]) + (d[:, 0] - b[:, 0]) * (y - d[:, 1])) / D; v = ((d[:, 1] - a[:, 1]) * (x - d[:, 0]) + (a[:, 0] - d[:, 0]) * (y - d[:, 1])) / D; w = 1 - u - v
            q = (u > -1e-3) & (v > -1e-3) & (w > -1e-3); out.append(np.c_[u[q] * T[q, 0, 2] + v[q] * T[q, 1, 2] + w[q] * T[q, 2, 2], up[q]])
        return out


def hull_dist(p, Q):
    """distance of point p to the convex hull of the points Q (0 inside)"""
    from scipy.spatial import ConvexHull
    Q = np.asarray(Q, float)
    if len(Q) >= 3 and np.linalg.matrix_rank(Q - Q[0], tol=0.5) == 2:
        e = ConvexHull(Q).equations; s = e[:, :2] @ p + e[:, 2]
        if s.max() <= 0: return 0.0
        return float(s.max())
    return float(np.hypot(*(Q - p).T).min())


def world(sc, area=None, own=None):
    S = np.concatenate([np.asarray(v, float).reshape(-1, 3, np.shape(v)[-1])[:, :, :3] for k, v in sc['groups'].items() if any(q in k for q in STONE)])
    G = np.concatenate([np.asarray(v, float).reshape(-1, 3, np.shape(v)[-1])[:, :, :3] for k, v in sc['groups'].items() if not any(q in k for q in STONE + NOT)] + [np.zeros((0, 3, 3))])
    tile, own = own, split(S); import mv_strips as X
    K = X.kit_tris([p for p in sc['props'] if area is None or (area[0] < p['o'][0] < area[2] and area[1] < p['o'][1] < area[3])], S.mean(1)[::50, :2], reach=250.0) if len(sc['props']) else np.zeros((0, 3, 3))
    D = Down(np.concatenate([S, G, K]), np.r_[own, np.full(len(G), -1), np.full(len(K), -2)])
    o = np.argsort(own, kind='stable'); cut = np.nonzero(np.diff(own[o]))[0] + 1; bad = []; n = side = 0
    for ix in np.split(o, cut):
        t = S[ix]; V = t.reshape(-1, 3); lo, hi = V.min(0), V.max(0)
        if len(ix) < 8 or (hi - lo).min() < 6.0 or hi[2] - lo[2] < 8.0: continue
        if area is not None and not (area[0] < lo[0] and hi[0] < area[2] and area[1] < lo[1] and hi[1] < area[3]): continue
        if (hi - lo).max() > 190.0: continue                        # a wall's body, footings: they go down into the ground or the karst
        if tile and not (tile[0] <= (lo[0] + hi[0]) / 2 < tile[2] and tile[1] <= (lo[1] + hi[1]) / 2 < tile[3]): continue
        n += 1; low = V[V[:, 2] < lo[2] + 0.35 * (hi[2] - lo[2])]; a = np.unique(np.round(low[:, :2], 1), axis=0)
        if len(a) < 3 or np.linalg.matrix_rank(a - a[0], tol=0.5) < 2: continue
        from scipy.spatial import ConvexHull
        e = ConvexHull(a).equations; u = np.stack(np.meshgrid(np.linspace(a[:, 0].min(), a[:, 0].max(), 9), np.linspace(a[:, 1].min(), a[:, 1].max(), 9)), -1).reshape(-1, 2)
        u = u[(u @ e[:, :2].T + e[:, 2]).max(1) < -0.5]
        if not len(u): continue
        H = D.heights(u, own[ix[0]]); held = []; ins = 0; zm = 0.5 * (lo[2] + hi[2])
        for p, h in zip(u, H):
            z = h[:, 0]; ab = lambda q: bool((z > q).any()) and (h[np.argmin(np.where(z > q, z, np.inf)), 1] > 0 or float(np.sum(np.where((z > q) & (z < q + 70.0), np.where(h[:, 1] > 0, 1, -1), 0))) > 0)      # q is inside a solid: the next surface over it is a top, or tops outnumber undersides (a heap over loose blocks)
            i_ = ab(zm); ins += i_
            if ((z > lo[2] - 5.0) & (z < lo[2] + 3.0) & (h[:, 1] > 0)).any() or ab(lo[2] + 1.0) or i_: held.append(p)
        if ins >= 0.12 * len(u): side += 1; continue                 # let into its neighbour (a facing, a corbel, a band)
        c = (t.mean(1) * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)[:, None]).sum(0) / np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum()
        d = 1e3 if not held else hull_dist(c[:2], held)
        if d > 6.0: bad.append(dict(at=[round(float(v), 0) for v in c], size=[round(float(v), 0) for v in hi - lo], held=round(len(held) / len(u), 2), off=round(d, 1)))
    return n, bad


def tiles(sc, size=1200.0, lap=240.0):
    """world() tile by tile (a tenth of the memory); a piece belongs to the tile its middle lies in"""
    G = {k: np.asarray(v, np.float32).reshape(-1, 3, np.shape(v)[-1])[:, :, :3] for k, v in sc['groups'].items() if not any(q in k for q in NOT)}; n = 0; bad = []
    for x in np.arange(-7200.0, 7200.0, size):
        for y in np.arange(-7200.0, 7200.0, size):
            box = (x - lap, y - lap, x + size + lap, y + size + lap); c = lambda T: (T[:, :, 0].max(1) > box[0]) & (T[:, :, 0].min(1) < box[2]) & (T[:, :, 1].max(1) > box[1]) & (T[:, :, 1].min(1) < box[3])
            g = {k: v[c(v)] for k, v in G.items()}
            if not sum(len(v) for k, v in g.items() if any(q in k for q in STONE)): continue
            m, b = world(dict(groups=g, props=sc['props']), box, own=(x, y, x + size, y + size)); n += m; bad += b
    return n, bad


def props(sc):
    import mv_open_edges as OE
    from check_play import rot_matrix
    L_ = [p for p in sc['props'] if any(k in p['model'] for k in PROPS)]; OE.stock_dump(sorted({OE._stock_of(p['model']) or p['model'] for p in L_})); out = []; memo = {}
    for p in L_:
        mm = OE.model_mesh(p['model'])
        if mm is None: continue
        V = (np.asarray(mm[0], float).mean(1) * np.array(p['s'])) @ rot_matrix(p['a']).T; z0 = V[:, 2].min(); H = np.ptp(V[:, 2])
        if H < 60.0: continue
        foot = V[V[:, 2] < z0 + 0.2 * H][:, :2]; mid = V[V[:, 2] > z0 + 0.6 * H][:, :2].mean(0); out.append(dict(model=os.path.basename(p['model'])[:-5], o=[round(v) for v in p['o']], yaw=round(p['a'][1]), lean=[round(float(v)) for v in mid - foot.mean(0)], off=round(hull_dist(mid, foot), 1)))
    return out


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: print(__doc__); sys.exit(2)
    import mv_shots as SH
    sc = SH.load_scene(a[0]); n, bad = tiles(sc); pr = props(sc); k = int(a[a.index('--list') + 1]) if '--list' in a else 40
    print('mv_restcheck: %d pieces of stone, %d of them on nothing or past their support; %d tall kit stones, %d lean past their foot' % (n, len(bad), len(pr), sum(q['off'] > 6 for q in pr)))
    for q in sorted(bad, key=lambda q: -q['size'][0] * q['size'][1] * q['size'][2])[:k]: print('  ', q)
    for q in pr: print('   prop', q)
    if '--json' in a: json.dump(dict(pieces=n, bad=bad, props=pr), open(a[a.index('--json') + 1], 'w'))
