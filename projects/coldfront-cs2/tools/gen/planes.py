"""planes.py: no two drawn faces of different materials in one plane, or they flicker against each other in the game.

  part(d)        before the file is written: the smaller of two such pieces is moved OUT along its normal, away from the other. ctx.Ctx.finish calls it for both files
  fights(d)      what is left, for checks.py: [(material a, material b, area, middle)]
Only faces that look the same way count; tool materials, water and the thin marks on the ground (cf_d_*) do not, nor faces that look down close to the ground, which nobody sees.
House shells of the kit and the terrain never move. A wall end, a sill or a rail moves half a unit: nothing a man or a shell notices. AI-generated (Claude) for skink52."""
import re
import numpy as np

STEP, NEAR, LEAST = .5, .3, 40.0                         # how far a piece moves | planes closer than this fight | smallest common area that counts, u2
SKIP, FIXED = re.compile(r'materials/tools/|water|/cf_d_|decal|overlay'), re.compile(r'cf_house_|/cf_g_(?:field|dirt|mud|yard|fan|sett|asph|slab|base|ballast|plough|salt)\.')

GROUND = re.compile(r'/cf_g_')


def nodes(d):
    from ctx import G
    return [c for c in G.walk_nodes(G.world_of(d)) if c.type == 'CMapMesh']


def stream(md, part, name): return next((s.get('data') for s in md.get(part).get('streams') if s.get('semanticName') == name), None)


class Mesh:
    """positions, faces and connected pieces of one mesh of the map"""
    def __init__(self, c):
        md = c.get('meshData'); self.node = c; self.mats = list(md.get('materials') or []); self.o = np.array(c.get('origin') or (0, 0, 0), float); self.data = stream(md, 'vertexData', 'position')
        self.p = np.array(self.data, float).reshape(-1, 3) + self.o; fm = stream(md, 'faceData', 'materialindex'); vi, nx = md.get('edgeVertexIndices'), md.get('edgeNextIndices'); self.f, self.m = [], []
        for k, e0 in enumerate(md.get('faceEdgeIndices')):
            m = self.mats[int(fm[k])]
            if SKIP.search(m): continue
            q, e = [vi[e0]], nx[e0]
            while e != e0: q.append(vi[e]); e = nx[e]
            self.f.append(q); self.m.append(m)
        up = list(range(len(self.p)))
        def root(i):
            while up[i] != i: up[i] = up[up[i]]; i = up[i]
            return i
        for q in self.f:
            a = root(q[0])
            for i in q[1:]: up[root(i)] = a
        self.piece = [root(q[0]) for q in self.f]; self.tri = self.of = None

    def store(self):
        a = np.round(self.p - self.o, 5); old = self.data
        for i, q in enumerate(a):
            if tuple(old[i]) != tuple(q): old[i] = type(old[i])(float(v) for v in q)


def table(M):
    """all faces as triangles: corners, normal, distance, mesh, face, area"""
    T, I = [], []
    for k, m in enumerate(M):
        if m.tri is None:                                # cut into triangles once: moving a piece along its normal does not change them
            m.tri, m.of = [], []
            for j, q in enumerate(m.f):
                if len(q) == 3: m.tri.append(q); m.of.append((k, j)); continue
                a = m.p[q]; n = np.cross(a - a[0], np.roll(a, -1, 0) - a[0]).sum(0); ax = int(np.argmax(np.abs(n))); r = [i for i in range(3) if i != ax]
                for t in ears(a[:, r]): m.tri.append([q[i] for i in t]); m.of.append((k, j))
            m.tri = np.array(m.tri, int).reshape(-1, 3); m.of = np.array(m.of, int).reshape(-1, 2)
        T.append(m.p[m.tri]); I.append(m.of)
    T = np.concatenate(T); I = np.concatenate(I); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); L = np.linalg.norm(n, axis=1); ok = L > 8; T, I, n, L = T[ok], I[ok], n[ok] / L[ok][:, None], L[ok] / 2
    return T, I, n, (n * T[:, 0]).sum(1), L


def ears(a):
    """fan of a convex loop, ears of another"""
    n = len(a); x, y = a[:, 0], a[:, 1]; c = [(x[i] - x[i - 1]) * (y[(i + 1) % n] - y[i]) - (y[i] - y[i - 1]) * (x[(i + 1) % n] - x[i]) for i in range(n)]
    if min(c) >= -1e-6 or max(c) <= 1e-6: return [(0, i, i + 1) for i in range(1, n - 1)]
    import geo
    f = [tuple(q) for q in a]; s = sum(x[i - 1] * y[i] - x[i] * y[i - 1] for i in range(n)); return geo.ear_clip(f) if s > 0 else [tuple(n - 1 - i for i in t)[::-1] for t in geo.ear_clip(f[::-1])]


def common(P, Q):
    """(area, middle) of the overlap of two triangles in the plane, both counter-clockwise"""
    for i in range(3):
        a, b = Q[i], Q[(i + 1) % 3]; o = []; s = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        for j in range(len(P)):
            p, q = P[j], P[(j + 1) % len(P)]; u, v = s(p), s(q)
            if u >= 0: o.append(p)
            if (u >= 0) != (v >= 0): t = u / (u - v); o.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        P = o
        if len(P) < 3: return 0.0, (0.0, 0.0)
    return abs(sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(len(P)))) / 2, [sum(p[k] for p in P) / len(P) for k in (0, 1)]


def pairs(M, ground=None):
    """{(piece a, piece b) in one plane: [common area, middle, normal, faces of a, faces of b, how far b lies in front of a]}, pieces = (mesh, root)"""
    T, I, n, d, _ = table(M); names = [[m.m[j] for j in range(len(m.f))] for m in M]; key = np.round(n * 60).astype(int); out = {}
    order = np.lexsort((d, key[:, 2], key[:, 1], key[:, 0])); key, T, I, n, d = key[order], T[order], I[order], n[order], d[order]
    cut = np.flatnonzero((key[1:] != key[:-1]).any(1) | (np.diff(d) > NEAR)) + 1
    for g in np.split(np.arange(len(T)), cut):
        if len(g) < 2: continue
        mats = [names[I[i, 0]][I[i, 1]] for i in g]
        if len(set(mats)) < 2: continue
        nn = n[g[0]]; ax = int(np.argmax(np.abs(nn))); r = [i for i in range(3) if i != ax]; P = T[g][:, :, r]; s = np.sign((P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (P[:, 2, 0] - P[:, 0, 0]))
        P = np.where((s < 0)[:, None, None], P[:, ::-1], P); lo, hi = P.min(1), P.max(1); w = {m: i for i, m in enumerate(sorted(set(mats)))}; W = np.array([w[m] for m in mats]); D = d[g]; N = n[g]; o = np.argsort(lo[:, 0], kind='stable'); x0 = lo[o, 0]
        for a, i in enumerate(o):
            b = np.searchsorted(x0, hi[i, 0] - .3); c = o[a + 1:b]; c = c[(W[c] != W[i]) & (lo[c, 1] < hi[i, 1] - .3) & (hi[c, 1] > lo[i, 1] + .3) & (np.abs(N[c] - N[i]).max(1) < .005)]
            for j in c:
                A, at = common([tuple(q) for q in P[i]], [tuple(q) for q in P[j]]); A /= abs(nn[ax])
                if A < 4: continue
                gap = float((D[j] - N[j][r] @ at) / N[j][ax] - (D[i] - N[i][r] @ at) / N[i][ax]) * float(N[i][ax])          # where they meet: far from the middle of the map a hair of a slope is a lot of distance
                if abs(gap) >= NEAR - .01: continue
                mid = (T[g[i]].mean(0) + T[g[j]].mean(0)) / 2
                if nn[2] < -.9 and ground is not None and mid[2] < ground(mid[0], mid[1]) + 14: continue
                u, v = [(int(I[g[q], 0]), M[I[g[q], 0]].piece[I[g[q], 1]]) for q in (i, j)]
                if u == v or GROUND.search(mats[i]) and 'cf_house_a_gravel' in mats[j] or GROUND.search(mats[j]) and 'cf_house_a_gravel' in mats[i]: continue          # waves of rubble run out into the ground
                fu, fv = int(I[g[i], 1]), int(I[g[j], 1])
                if u > v: u, v, fu, fv, gap = v, u, fv, fu, -gap
                q = out.setdefault((u, v, tuple(key[g[0]])), [0.0, mid, N[i], set(), set(), gap]); q[0] += A; q[3].add(fu); q[4].add(fv)
    return {k: q for k, q in out.items() if q[0] >= LEAST}


def size(m, root):
    q = [m.p[i] for f, r in zip(m.f, m.piece) if r == root for i in f]; a = np.ptp(np.array(q), axis=0); return float(np.sort(a)[1:].prod() + a.sum())


def part(d, ground=None, rounds=8, log=None):
    """moves the smaller piece of every pair out; gives back (pieces moved, pairs that could not be parted)"""
    M = [m for m in map(Mesh, nodes(d)) if m.f]; moved = set(); left = []
    for _ in range(rounds):
        F = pairs(M, ground); left = []; done = set()
        for (u, v, _k), (A, mid, n, fu, fv, gap) in sorted(F.items(), key=lambda q: (-q[1][0], q[0])):
            fix = [bool(FIXED.search(M[k].m[min(f)])) for (k, _r), f in ((u, fu), (v, fv))]
            if all(fix):
                if not all('cf_house_' in M[k].m[min(f)] for (k, _r), f in ((u, fu), (v, fv))): left.append((A, mid)); continue
                fix = [False, False]                     # two pieces of the kit's houses: the small one may
            who = 0 if fix[1] else 1 if fix[0] else int(gap > 0) if abs(gap) > .05 else int(size(M[v[0]], v[1]) < size(M[u[0]], u[1]))          # the one in front goes on, else the smaller one
            (k, root), f = ((u, fu), (v, fv))[who]; m = M[k]; tag = (k, root, tuple(np.round(n, 2)))
            if tag in done: continue                     # moved a moment ago: look again in the next round
            done.add(tag); q = m.p[m.f[min(f)]]; n = np.cross(q - q[0], np.roll(q, -1, 0) - q[0]).sum(0); n = n / np.linalg.norm(n); at = q[0] @ n
            same = {i for q, r in zip(m.f, m.piece) if r == root for i in q if abs(m.p[i] @ n - at) < .02}; faces = [q for q, r in zip(m.f, m.piece) if r == root and set(q) & same and not set(q) <= same and len(q) > 3]
            m.p[sorted(same)] += n * STEP
            if any(warp(m.p[q]) > .35 for q in faces): m.p[sorted(same)] -= n * STEP; left.append((A, mid)); continue
            moved.add(tag); m.dirty = True
        if not done: break
    for m in M:
        if getattr(m, 'dirty', False): m.store()
    return len(moved), left


def warp(a):
    """how far the corners of a face stand off its mean plane"""
    n = np.cross(a - a[0], np.roll(a, -1, 0) - a[0]).sum(0); L = np.linalg.norm(n); return 0.0 if L < 1e-9 else float(np.abs((a - a.mean(0)) @ (n / L)).max())


def fights(d, ground=None):
    M = [m for m in map(Mesh, nodes(d)) if m.f]; out = []; short = lambda s: s.split('/')[-1][:-5].replace('cf_m_', '')
    for (u, v, _), (A, mid, n, fu, fv, _g) in pairs(M, ground).items(): out.append((short(M[u[0]].m[min(fu)]), short(M[v[0]].m[min(fv)]), round(A), [round(float(q)) for q in mid]))
    return sorted(out, key=lambda q: -q[2])
