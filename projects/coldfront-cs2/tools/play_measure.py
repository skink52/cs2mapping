"""play_measure.py: how the finished map plays, measured on its own geometry (simulated; nothing here runs CS2). AI-generated (Claude) for skink52.

  python tools/play_measure.py <map.vmap> --out DIR [--layout data/layout_blockout.json] [--threads 4]

Reads the .vmap (tools/faceindex.py), builds the walk grid of create/check_play.py (16 u cells, several floors, steps of 18 u) and a ray tree over everything drawn, then writes
  measure.npz    places (one each 96 u and floor), who sees whom, traffic
  measure.json   routes between bases and flags (how many, length, narrowest place, what they share), posts that lock ways, long sight lines, head-only posts, houses with one way out, ground nobody uses
A place sees another when a line from the eye (64 u) to the chest (40 u) or the head (60 u) is free. Doors of the script, smoke, gunship: not in it. Stock props are boxes of their real size.
"""
import argparse, json, math, os, sys, time
os.environ.setdefault('OMP_NUM_THREADS', '2')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REPO = os.path.normpath(os.path.join(ROOT, '..', '..'))
sys.path[:0] = [HERE, os.path.join(REPO, 'tools'), os.path.join(REPO, 'create')]
import numpy as np, numba as nb
from scipy import ndimage as ndi, sparse
from scipy.sparse import csgraph
import faceindex as FI, check_play as CP

SPEED, STEPJ = 225.0, 55.0
EYE, HEAD, CHEST, GUN = 64.0, 60.0, 40.0, 95.0
NOT_SEEN = ('chainlink', 'cf_d_', 'cf_m_meadow', 'toolslightmapres')                     # drawn, but one sees through or it lies on the ground
FOL = ('tree', 'bush', 'shrub', 'grass', 'weed', 'foliage', 'ivy', 'leaves', 'fern', 'paper', 'decal', 'light', 'lamp', 'cable', 'wire', 'cf_cache')


def inside(X, Y, p):
    p = np.asarray(p, float)[:, :2]; q = np.roll(p, -1, 0); r = np.zeros(np.shape(X), bool)
    for (x0, y0), (x1, y1) in zip(p, q):
        with np.errstate(divide='ignore', invalid='ignore'): r ^= ((y0 > Y) != (y1 > Y)) & (X < (x1 - x0) * (Y - y0) / (y1 - y0) + x0)
    return r


def poly(o):
    if 'poly' in o: return np.array(o['poly'], float)[:, :2]
    if 'box' in o: x0, y0, x1, y1 = o['box']; return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)
    a = math.radians(o.get('yaw', 0)); w, d = o['size'][0] / 2, o['size'][1] / 2; c, s = math.cos(a), math.sin(a)
    return np.array([(o['at'][0] + x * c - y * s, o['at'][1] + x * s + y * c) for x, y in ((-w, -d), (w, -d), (w, d), (-w, d))])


BOX = np.array([[0, 2, 3], [0, 3, 1], [4, 5, 7], [4, 7, 6], [0, 1, 5], [0, 5, 4], [2, 6, 7], [2, 7, 3], [0, 4, 6], [0, 6, 2], [1, 3, 7], [1, 7, 5]])


def box_tris(q, z0, z1):
    """a standing box over the four corners q"""
    v = np.array([(q[k][0], q[k][1], z) for k in range(4) for z in (z0, z1)]); T = []
    for k in range(4): a, b = 2 * k, 2 * ((k + 1) % 4); T += [(v[a], v[b], v[b + 1]), (v[a], v[b + 1], v[a + 1])]
    T += [(v[0], v[4], v[2]), (v[0], v[6], v[4]), (v[1], v[3], v[5]), (v[1], v[5], v[7])]; return np.array(T)


def prop_boxes(props):
    """[(triangles, blocks sight)] of the solid props: the model's footprint, turned"""
    out = []
    for p in props:
        m = p['model'].lower()
        if any(k in m for k in FOL) and 'tree' not in m: continue
        f = (FI.fact(p['model']) or {}); g = (f.get('phys', {}) or {}).get('bands', {}) or {}; g = g.get('foot'); lo, hi = p['lo'], p['hi']
        if str(p['solid']) == '0' or not g and not p['foot']: continue
        t = math.radians(p['angles'][1]); c, s = math.cos(t), math.sin(t); x, y = p['origin'][:2]
        k = p.get('scale', 1.0); k = float(k if isinstance(k, (int, float)) else k[0])
        if g and abs(p['angles'][0]) < 20 and abs(p['angles'][2]) < 20: q = [(x + (u * c - v * s) * k, y + (u * s + v * c) * k) for u, v in ((g[0], g[1]), (g[2], g[1]), (g[2], g[3]), (g[0], g[3]))]
        elif p['foot']: a, b = p['foot']; q = [(a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])]
        else: continue
        out.append((box_tris(q, lo[2], hi[2]), 'tree' not in m))
    return out


def scene(vmap):
    F = FI.load(vmap); T = F.tris.astype(np.float64); names = [m.lower() for m in F.materials]; nm = np.array(names, object)
    terr = np.array([('/cf_g_' in n) for n in names]); clip = np.array(['playerclip' in n or n.endswith('toolsclip.vmat') for n in names]); water = np.array(['water' in n or 'river' in n for n in names])
    solid = (F.flags & 1) > 0; tool = (F.flags & 2) > 0; z = T[:, :, 2].max(1); here = z > -400
    bad = np.array(['grenadeclip' in n or 'skybox' in n or 'navattribute' in n for n in names])
    k = solid & here & ~bad[F.mat] & (~tool | clip[F.mat]); kinds = np.where(water[F.mat], CP.K_WATER, np.where(terr[F.mat], CP.K_TERRAIN, np.where(clip[F.mat], CP.K_CLIP, CP.K_WORLD)))[k]
    B = prop_boxes(F.props); PT = np.concatenate([b[0] for b in B]); walk = np.concatenate([T[k], PT]); kinds = np.concatenate([kinds, np.full(len(PT), CP.K_HULL)]).astype(np.int8)
    thin = np.array([any(q in n for q in NOT_SEEN) for n in names]); see = here & ~tool & ~thin[F.mat] & ~water[F.mat]
    ray = np.concatenate([T[see]] + [b[0] for b in B if b[1]])
    return dict(tris=walk, kinds=kinds, srcs=np.full(len(walk), -1, np.int64), props=[], trunks=[], ladders=[], navboxes=[], meshes=[], ents=[]), ray


def change(sc, ray, file):
    """try changes on the measured map without building it. File: {"mirror": true, "remove": [{box|poly|line+t, z:[lo,hi]}], "add": [{form: wall (line, h, t, gaps) | house (box, h, doors [[x, y, w, head, sill]], t) |
    slab (poly|box, z, thick) | block (poly|box, h, base)}], "links": [[x, y, z, x, y, z]]}: links are stairs too narrow for 16 u cells. mirror: all of it again at (-x, -y), but not a piece with "once". Heights over the ground, slab z absolute"""
    D = json.load(open(file, encoding='utf8')); T, K = sc['tris'], sc['kinds']; ter = T[K == CP.K_TERRAIN]; lo, hi = ter.min(1), ter.max(1); add = []; links = []; see = []
    def ground(x, y):
        z = [0.0]
        for a, b, c in ter[(lo[:, 0] <= x) & (hi[:, 0] >= x) & (lo[:, 1] <= y) & (hi[:, 1] >= y)]:
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-6: continue
            u = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d; v = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
            if u > -.01 and v > -.01 and u + v < 1.01: z.append(u * a[2] + v * b[2] + (1 - u - v) * c[2])
        return z[-1] if len(z) == 2 else max(z[1:], default=0.0)
    def strip(a, b, t):
        a, b = np.array(a, float), np.array(b, float); d = (b - a) / max(1e-9, np.linalg.norm(b - a)); n = np.array([-d[1], d[0]]) * t / 2; return [a + n, b + n, b - n, a - n]
    def cut(a, b, gaps):
        a, b = np.array(a[:2], float), np.array(b[:2], float); l = np.linalg.norm(b - a); d = (b - a) / l; s = [(0.0, l)]
        for g in gaps:
            r = np.array(g[:2], float) - a; m = r @ d
            if abs(r @ np.array([-d[1], d[0]])) > 24 or not -g[2] / 2 < m < l + g[2] / 2: continue
            s = [q for x, y in s for q in ((x, min(y, m - g[2] / 2)), (max(x, m + g[2] / 2), y)) if q[1] - q[0] > 4]
        return [(a + d * x, a + d * y) for x, y in s]
    for sg in ((1, -1) if D.get('mirror') else (1,)):
        for r in D.get('remove', []):
            ps = [strip(p, q, r.get('t', 60)) for p, q in zip(r['line'], r['line'][1:])] if 'line' in r else [poly(r)]; z0, z1 = r.get('z', (4, 900))
            for p in ps:
                p = np.array(p) * sg
                for name in ('walk', 'ray'):
                    Q = T if name == 'walk' else ray; c = Q.mean(1); k = ~inside(c[:, 0], c[:, 1], p) | (Q[:, :, 2].max(1) < z0) | (Q[:, :, 2].min(1) > z1)
                    if name == 'walk': k |= K == CP.K_TERRAIN; T, K = T[k], K[k]
                    else: ray = ray[k]
        for o in D.get('add', []):
            f = o['form']; out = []
            if o.get('once') and sg < 0: continue
            if f == 'wall':
                for p, q in zip(o['line'], o['line'][1:]):
                    for a, b in cut(p, q, o.get('gaps', [])): m = (a + b) / 2 * sg; g = ground(*m); out.append((strip(a, b, o.get('t', 20)), g - 30, g + o['h']))
            elif f == 'house':
                p = poly(o); g = ground(*(p.mean(0) * sg)); t = o.get('t', 12)
                for a, b in zip(p, np.roll(p, -1, 0)):
                    for u, v in cut(a, b, o.get('doors', [])): out.append((strip(u, v, t), g - 30, g + o['h']))
                    for d in o.get('doors', []):
                        if len(cut(a, b, [d])) != 1 or np.linalg.norm(cut(a, b, [d])[0][1] - cut(a, b, [d])[0][0]) < np.linalg.norm(b - a) - 4:
                            e = (b - a) / np.linalg.norm(b - a) * d[2] / 2
                            if len(d) > 4: out.append((strip(np.array(d[:2]) - e, np.array(d[:2]) + e, t), g - 30, g + d[4]))
                            out.append((strip(np.array(d[:2]) - e, np.array(d[:2]) + e, t), g + (d[3] if len(d) > 3 else 104), g + o['h']))
                out.append((p, g + o['h'] - 10, g + o['h']))
            elif f == 'slab': out.append((poly(o), o['z'] - o.get('thick', 16), o['z']))
            else: p = poly(o); g = ground(*(p.mean(0) * sg)) + o.get('base', 0); out.append((p, g - (0 if o.get('base') else 30), g + o['h']))
            for p, z0, z1 in out:
                B = box_tris(np.array(p, float) * sg, z0, z1); add.append(B)
                if not o.get('thin'): see.append(B)
        links += [[sg * v if i % 3 < 2 else v for i, v in enumerate(l)] for l in D.get('links', [])]
    if add: B = np.concatenate(add); T = np.concatenate([T, B]); K = np.concatenate([K, np.full(len(B), CP.K_WORLD)]).astype(np.int8)
    return dict(sc, tris=T, kinds=K, srcs=np.full(len(T), -1, np.int64)), np.concatenate([ray] + see), links


# ---- rays: a tree of boxes over triangles
def tree(T, leaf=4):
    lo, hi = T.min(1), T.max(1); c = (lo + hi) / 2; order = np.arange(len(T)); N = []; stack = [(0, len(T), -1, 0)]
    while stack:
        a, b, up, side = stack.pop(); me = len(N); q = order[a:b]; l, h = lo[q].min(0), hi[q].max(0)
        if up >= 0 and side: N[up][6] = me
        N.append([*l, *h, -1, a, b])
        if b - a <= leaf: N[me][6] = -2; continue
        s = c[q]; ax = int(np.argmax(s.max(0) - s.min(0))); m = (b - a) // 2; order[a:b] = q[np.argpartition(s[:, ax], m)]; stack.append((a + m, b, me, 1)); stack.append((a, a + m, me, 0))
    A = np.array(N, np.float64); return A[:, :6].astype(np.float32), A[:, 6:].astype(np.int32), T[order].astype(np.float32)


@nb.njit(fastmath=True)
def _free(P, Q, B, I, T, st):
    dx, dy, dz = Q[0] - P[0], Q[1] - P[1], Q[2] - P[2]
    ix = 1.0 / dx if abs(dx) > 1e-7 else 1e12; iy = 1.0 / dy if abs(dy) > 1e-7 else 1e12; iz = 1.0 / dz if abs(dz) > 1e-7 else 1e12
    n = 0; st[0] = 0; n = 1
    while n:
        n -= 1; k = st[n]
        a = (B[k, 0] - P[0]) * ix; b = (B[k, 3] - P[0]) * ix; lo = min(a, b); hi = max(a, b)
        a = (B[k, 1] - P[1]) * iy; b = (B[k, 4] - P[1]) * iy; lo = max(lo, min(a, b)); hi = min(hi, max(a, b))
        a = (B[k, 2] - P[2]) * iz; b = (B[k, 5] - P[2]) * iz; lo = max(lo, min(a, b)); hi = min(hi, max(a, b))
        if hi < max(lo, 0.0) or lo > 1.0: continue
        if I[k, 0] != -2: st[n] = I[k, 0]; st[n + 1] = k + 1; n += 2; continue
        for t in range(I[k, 1], I[k, 2]):
            ax, ay, az = T[t, 0, 0], T[t, 0, 1], T[t, 0, 2]; ux, uy, uz = T[t, 1, 0] - ax, T[t, 1, 1] - ay, T[t, 1, 2] - az; vx, vy, vz = T[t, 2, 0] - ax, T[t, 2, 1] - ay, T[t, 2, 2] - az
            px, py, pz = dy * vz - dz * vy, dz * vx - dx * vz, dx * vy - dy * vx; d = ux * px + uy * py + uz * pz
            if abs(d) < 1e-9: continue
            d = 1.0 / d; sx, sy, sz = P[0] - ax, P[1] - ay, P[2] - az; u = (sx * px + sy * py + sz * pz) * d
            if u < 0 or u > 1: continue
            qx, qy, qz = sy * uz - sz * uy, sz * ux - sx * uz, sx * uy - sy * ux; v = (dx * qx + dy * qy + dz * qz) * d
            if v < 0 or u + v > 1: continue
            w = (vx * qx + vy * qy + vz * qz) * d
            if 1e-4 < w < 0.9999: return False
    return True


@nb.njit(parallel=True, fastmath=True)
def sight(E, G, up, far, B, I, T):
    """bits: 1 chest, 2 head seen, from E (eye points) to G (feet)"""
    out = np.zeros((len(E), len(G)), np.uint8)
    for i in nb.prange(len(E)):
        st = np.empty(128, np.int32); q = np.empty(3, np.float32)
        for j in range(len(G)):
            if (E[i, 0] - G[j, 0]) ** 2 + (E[i, 1] - G[j, 1]) ** 2 > far * far: continue
            q[0], q[1] = G[j, 0], G[j, 1]; r = 0
            for b in range(2):
                q[2] = G[j, 2] + up[b]
                if _free(E[i], q, B, I, T, st): r |= 1 << b
            out[i, j] = r
    return out


def xyz_of(G, n):
    c = n % CP.NC; return np.c_[CP.X0 + (c // CP.NY + .5) * CP.CELL, CP.Y0 + (c % CP.NY + .5) * CP.CELL, G.Z.ravel()[n]].astype(float)


# ---- ways
class Ways:
    def __init__(self, ctx, L, links=()):
        G = self.G = ctx.G; self.L = L; J = CP.jump_graph(G, STEPJ).tocoo(); W = G.walk.tocoo(); NC, NY = CP.NC, CP.NY; Z = G.Z.ravel()
        def cost(M, k):
            a, b = M.row, M.col; d = CP.CELL * np.hypot(a % NC // NY - b % NC // NY, a % NC % NY - b % NC % NY); dz = Z[b] - Z[a]; return a, b, d * k + np.maximum(0, -dz - 60) * 1.0
        a, b, w = cost(W, 1.0); q = Z[a] - Z[b] < 160; a, b, w = a[q], b[q], w[q]; c, d, v = cost(J, 1.0); up = (Z[d] - Z[c] > 18); c, d, v = c[up], d[up], v[up] + 60          # a jump costs as much as 60 u
        for l in links:                                                                                                         # stairs the cells are too coarse for: both ways, as long as their steps
            e = [[k for k in G.nodes_near(l[i], l[i + 1], 0, 48, 400) if abs(Z[k] - l[i + 2]) < 60] for i in (0, 3)]
            if not all(e): print('   link without ground:', l, [len(v) for v in e]); continue
            k = [min(e[i], key=lambda q: abs(Z[q] - l[3 * i + 2])) for i in (0, 1)]; h = 1.6 * abs(l[5] - l[2]) + 80; a, b, w = np.r_[a, k], np.r_[b, k[::-1]], np.r_[w, h, h]
        n = G.K * NC; M = sparse.coo_matrix((np.concatenate([w, v]) + .01, (np.concatenate([a, c]), np.concatenate([b, d]))), (n, n)).tocsr()
        home = [q for s in L['bases'].values() for q in G.nodes_near(s['at'][0], s['at'][1], 0, 200, 200)]; f = CP.reach(M, home); r = CP.reach(M, home, True); self.ok = f & r; self.stuck = f & ~r
        self.id = np.nonzero(self.ok)[0]; self.M = M[self.id][:, self.id]; self.of = np.full(n, -1, np.int64); self.of[self.id] = np.arange(len(self.id))
        self.xyz = xyz_of(G, self.id)

    def floor(self, ground):
        """0 ground, 1 over it, 2 under it"""
        h = self.xyz[:, 2] - ground; return np.where(h < -90, 2, np.where(h > 90, 1, 0))

    def near(self, x, y, r=120, z=None):
        d = np.hypot(self.xyz[:, 0] - x, self.xyz[:, 1] - y) + (0 if z is None else abs(self.xyz[:, 2] - z)); k = int(d.argmin()); return k if d[k] < r else None


def across(W, clear, x, fl, reach=400):
    """width of the way at each point: how far a man can step to the left and to the right on the same floor"""
    d = np.gradient(ndi.uniform_filter1d(x[:, :2], 9, axis=0, mode='nearest'), axis=0); d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]; w = np.full(len(x), 16.0)
    for s in (1, -1):
        on = np.ones(len(x), bool); z = x[:, 2].copy()
        for k in range(1, reach // 8):
            q = x[:, :2] + s * k * 8 * np.c_[-d[:, 1], d[:, 0]]; i = ((q[:, 0] - CP.X0) // 16).astype(int); j = ((q[:, 1] - CP.Y0) // 16).astype(int); h = np.full(len(x), 1e9)
            for f in range(W.G.K): n = f * CP.NC + i * CP.NY + j; zz = W.G.Z.ravel()[n]; ok = (W.of[n] >= 0) & (np.abs(zz - z) < 24); h = np.where(ok & (np.abs(zz - z) < np.abs(h - z)), zz, h)
            on &= h < 1e8; z = np.where(on, h, z); w += 8 * on
            if not on.any(): break
    return w


def dash(open_, x):
    """longest stretch in the open: (u, middle)"""
    best, at, a = 0.0, x[0], None; s = np.r_[0, np.cumsum(np.hypot(*np.diff(x[:, :2], axis=0).T))]
    for i, o in enumerate(np.r_[open_, False]):
        if o and a is None: a = i
        if not o and a is not None:
            if s[i - 1] - s[a] > best: best = s[i - 1] - s[a]; at = x[(a + i) // 2]
            a = None
    return round(float(best)), [round(float(v)) for v in at]


def path(pre, k):
    p = [k]
    while pre[p[-1]] >= 0: p.append(pre[p[-1]])
    return np.array(p[::-1])


def routes(W, clear, a, b, ends=420, most=7, longer=1.5):
    """ways from node a to node b that differ: each found way makes the ground within 130 u of it dearer"""
    M = W.M.copy(); base = W.M.data.copy(); rows = np.repeat(np.arange(M.shape[0]), np.diff(M.indptr)); pen = np.ones(M.shape[0]); out = []; first = None; A, Bp = W.xyz[a], W.xyz[b]
    wall = 1 + np.clip((40 - clear) / 40, 0, 1) * .25                                                                       # men keep off walls a little
    for _ in range(most * 2):
        M.data = base * (pen * wall)[M.indices]; d, pre = csgraph.dijkstra(M, indices=a, return_predecessors=True)
        if not np.isfinite(d[b]): break
        p = path(pre, b); X = W.xyz[p]; l = float(np.linalg.norm(np.diff(X[:, :2], axis=0), axis=1).sum())
        if first is None: first = l
        if l > longer * first + 150: break
        mid = (np.hypot(*(X[:, :2] - A[:2]).T) > ends) & (np.hypot(*(X[:, :2] - Bp[:2]).T) > ends); q = X[mid][::4]
        new = 1.0
        if out and len(q): old = np.concatenate([r['X'][::4] for r in out]); new = float((np.sqrt(((q[:, None] - old[None]) ** 2 * (1, 1, 4)).sum(2)).min(1) > 150).mean())
        if new > .35 or not out: out.append(dict(X=X, p=p, len=l, new=round(new, 2)))
        if len(out) >= most: break
        q = X[::3]; near = np.zeros(len(pen), bool)
        for i in range(0, len(q), 64): near |= grid_near(W.xyz, q[i:i + 64], 130)
        far = (np.hypot(*(W.xyz[:, :2] - A[:2]).T) > ends * .6) & (np.hypot(*(W.xyz[:, :2] - Bp[:2]).T) > ends * .6); pen[near & far] *= 1.9
    return out


@nb.njit(parallel=True)
def _near(P, Q, r2, out):
    for i in nb.prange(len(P)):
        for j in range(len(Q)):
            if abs(P[i, 2] - Q[j, 2]) < 90 and (P[i, 0] - Q[j, 0]) ** 2 + (P[i, 1] - Q[j, 1]) ** 2 < r2: out[i] = True; break


def grid_near(P, Q, r): o = np.zeros(len(P), np.bool_); _near(P, Q, float(r * r), o); return o


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('vmap'); ap.add_argument('--out', required=True); ap.add_argument('--changes', default='', help=change.__doc__); ap.add_argument('--layout', default=ROOT + '/data/layout_blockout.json'); ap.add_argument('--threads', type=int, default=4); ap.add_argument('--grid', type=float, default=96)
    a = ap.parse_args(argv); nb.set_num_threads(a.threads); os.makedirs(a.out, exist_ok=True); t0 = time.time(); say = lambda *x: print('%6.0f s ' % (time.time() - t0), *x, flush=True); L = json.load(open(a.layout, encoding='utf8'))
    class A(CP.Adapter): extent = (-5100, -4100, 5100, 4100); name = 'coldfront'
    sc, ray = scene(a.vmap); links = ()
    if a.changes: sc, ray, links = change(sc, ray, a.changes)
    say('scene: %d triangles to walk on, %d to look through' % (len(sc['tris']), len(ray))); CP.setup_grid(A.extent, 16.0); G = CP.Grid(sc, True); ctx = CP.Ctx(a.vmap, A(), sc, G, False)
    W = Ways(ctx, L, links); X = W.xyz; say('walk: %d cells reached and left again, %d a man gets into and not out of' % (len(X), W.stuck.sum()))
    NC, NX, NY = CP.NC, CP.NX, CP.NY; cell = W.id % NC; lay = W.id // NC
    low = np.where(np.isfinite(G.Z), G.Z, 1e9); ter = np.where(G.terr > -1e8, G.terr, 0.0); fl = W.floor(ter[cell])
    clear = np.zeros(len(X))                                                                                              # u to the next thing that stops a man
    for f in (0, 1, 2):
        m = np.zeros((NX, NY), bool); q = fl == f; m.ravel()[cell[q]] = True; e = ndi.distance_transform_edt(m) * 16; clear[q] = e.ravel()[cell[q]]
    # one place each 96 u and floor
    g = a.grid; key = ((X[:, 0] // g).astype(int) + 200) * 100000 + ((X[:, 1] // g).astype(int) + 200) * 10 + fl; o = np.lexsort((-clear, key)); first = np.r_[True, key[o][1:] != key[o][:-1]]; V = o[first]; P = X[V]; say('%d places' % len(V))
    B, I, T = tree(ray); say('ray tree: %d boxes' % len(B)); E = P.copy(); E[:, 2] += EYE; S = sight(E.astype(np.float32), P.astype(np.float32), np.array([CHEST, HEAD], np.float32), 5500.0, B, I, T); say('who sees whom: %.1f M lines, %.1f %% free' % (S.size / 1e6, 100 * (S > 0).mean()))
    # tanks: every 100 u of their roads
    tk = []
    for r in L['tank_routes']:
        l = np.array(r['line'], float)[:, :2]; d = np.r_[0, np.cumsum(np.hypot(*np.diff(l, axis=0).T))]; s = np.arange(0, d[-1], 100); tk += list(zip(np.interp(s, d, l[:, 0]), np.interp(s, d, l[:, 1])))
    tk = np.array(tk); tz = np.array([G.ground(x, y, 60) for x, y in tk]); q = np.isfinite(tz) & (np.abs(tz) < 400); tk = np.c_[tk[q], tz[q] + GUN]; TS = sight(tk.astype(np.float32), P.astype(np.float32), np.array([CHEST, HEAD], np.float32), 4000.0, B, I, T); say('tanks: %d places on their roads' % len(tk))
    np.savez_compressed(a.out + '/measure.npz', P=P, floor=fl[V], clear=clear[V], S=S, tank=tk, TS=TS, X=X, Xfloor=fl, Xclear=clear, top=G.Z[0].reshape(NX, NY), terr=ter.reshape(NX, NY), stuck=xyz_of(G, np.nonzero(W.stuck)[0]), x0=CP.X0, y0=CP.Y0)
    # ways between bases and flags, flags and flags
    N = {f['id']: W.near(f['at'][0], f['at'][1], 200, 0) for f in L['flags']}; N.update({k: W.near(v['at'][0], v['at'][1], 300, 0) for k, v in L['bases'].items()}); pairs = [('west', q) for q in 'ABCDE'] + [('east', q) for q in 'ABCDE'] + [tuple(q) for q in L['links']]; R = {}
    kd = csgraph  # names the houses a way goes through
    H = [(b['id'], poly(b)) for b in L['buildings'] if b.get('enter')]
    use = np.zeros(len(X))
    for s, t in pairs:
        rr = routes(W, clear, N[s], N[t]); out = []
        for r in rr:
            x = r['X']; p = r['p']; mid = (np.hypot(*(x[:, :2] - x[0, :2]).T) > 300) & (np.hypot(*(x[:, :2] - x[-1, :2]).T) > 250); c = across(W, clear, x, fl[p]); k = int(np.argmin(np.where(mid, c, 1e9))); op, op_at = dash(clear[p] > 110, x)
            f = fl[p]; via = [h for h, q in H if inside(x[::2, 0], x[::2, 1], q).sum() > 3]; d = np.sqrt(((x[::6, None, :2] - P[None, :, :2]) ** 2).sum(2) + (x[::6, None, 2] - P[None, :, 2]) ** 2).argmin(1)
            seen = (TS[:, d] > 0).any(0); eyes = (S[:, d] > 0).sum(0); use[p] += 1
            out.append(dict(len=round(r['len']), sec=round(r['len'] / SPEED, 1), new=r['new'], narrow=round(float(c[k])), width=round(float(np.median(c))), dash=op, dash_at=op_at, narrow_at=[round(float(q)) for q in x[k]], via=via, below=round(float((f == 2).mean()), 2), above=round(float((f == 1).mean()), 2), by_tank=round(float(seen.mean()), 2), eyes=round(float(np.median(eyes))),
                            line=[[round(float(q)) for q in v] for v in x[::8]] + [[round(float(q)) for q in x[-1]]]))
        R[s + '-' + t] = out; say('%s-%s: %s' % (s, t, ', '.join('%d (%.0f s, width %d, narrow %d%s%s, dash %d)' % (r['len'], r['sec'], r['width'], r['narrow'], ' via ' + '+'.join(r['via']) if r['via'] else '', ' tank %d %%' % (100 * r['by_tank']), r['dash']) for r in out)))
    # traffic: every pair 60 times with ground that costs a little more here and there
    rng = np.random.default_rng(7); heat = np.zeros(len(X)); rows = W.M.indices; base = W.M.data.copy(); M = W.M.copy(); flow = {}
    D = [(s['at'], f['id'], s['side']) for f in L['flags'] for s in f['spawns']]; src = [('west', 'w'), ('east', 'e')]
    for it in range(40):
        lum = rng.uniform(.75, 1.9, (CP.NX // 16 + 2, CP.NY // 16 + 2)); lum = ndi.zoom(lum, 16, order=1)[:NX, :NY].ravel()[cell]; M.data = base * lum[rows]
        for s in ('west', 'east', 'A', 'B', 'C', 'D', 'E'):
            d, pre = csgraph.dijkstra(M, indices=N[s], return_predecessors=True)
            for t in ('A', 'B', 'C', 'D', 'E'):
                if s == t or s in 'ABCDE' and [s, t] not in L['links'] and [t, s] not in L['links']: continue
                p = path(pre, N[t]); heat[p] += 1; flow.setdefault(s + '-' + t, []).append(p[::4])
    say('traffic done'); json.dump(R, open(a.out + '/routes.json', 'w'), indent=0)
    np.savez_compressed(a.out + '/traffic.npz', heat=heat, **{k.replace('-', '_'): np.concatenate([np.c_[np.full(len(p), i), p] for i, p in enumerate(v)]).astype(np.int32) for k, v in flow.items()}); say('written')


if __name__ == '__main__': sys.exit(main())
