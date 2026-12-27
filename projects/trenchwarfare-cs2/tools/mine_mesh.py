"""The world geometry of the new mines from mine_plan.py: floors, hewn clay walls, board roofs, water; and the pieces that join the open cuts and the air shaft to the ground.
Everything is a list of pieces dict(name, mat, P (n,3), F [quads / polygons], N per corner, UV per corner, TI (n,3) tint, BL (n,) blend 0 mud .. 1 clay, WT (n,) wetness, solid).
27 Dec 2026: the floor is the plan's own, without a bump, along the rails and round the turning plates (P.rail_dist): rails meet without a step and wheels stand on them. AI-generated (Claude) for skink52."""
import math
import numpy as np
from scipy import ndimage as nd
import mine_paths                                   # noqa: F401
import mine_plan as P
from noise import fbm                               # noqa: E402
CLAY = 'materials/tw/mine/tw_mine_clay.vmat'; ROOF = 'materials/tw/mine/tw_mine_roof.vmat'; WATER = 'materials/de_aztec/hr_aztec/hr_aztec_water_shallow.vmat'
C = P.CELL; X0, X1, Y0, Y1 = -2208.0, 2208.0, -1936.0, -976.0
RAW_ROOF = ('L3', 'B0', 'J', 'LP', 'Z')             # no boards: the clay itself
AMP = {'L3': 3.4, 'B0': 3.4, 'J': 3.2, 'LP': 2.2, 'Z': 3.0, 'F': 2.4, 'L1a': .9, 'L1b': .9, 'K': .9, 'H': 2.6, 'V': 2.2, 'E1': 1.0, 'E2': 1.0, 'R2': 1.2, 'W': 1.2, 'Q': 1.2, 'Hs': .4, 'D': 1.0, 'S': 1.0, 'U2a': 1.3, 'U2b': 1.3, 'C': 1.4}
WET = {'L3': -.7, 'B0': -.5, 'J': -.8, 'Z': -1.4, 'H': -1.5, 'F': -1.7, 'V': -1.5, 'K': -.85, 'L1a': -.85, 'L1b': -.85}     # water level against the room's floor
f2 = lambda x, y, s, z, o, seed: fbm(np.asarray(x, float) / s, np.asarray(y, float) / s, z, o, seed=seed)
base = lambda n: n.rstrip("'")


class Grid:
    def __init__(s, zt=None):
        """zt: {1: British trench floor at (sap A, sap B), -1: German}"""
        s.zt = zt or {1: dict(E1=-80.0, E2=-80.0), -1: dict(E1=-80.0, E2=-80.0)}
        s.gx = np.arange(X0, X1 + 1, C); s.gy = np.arange(Y0, Y1 + 1, C); s.nx, s.ny = len(s.gx) - 1, len(s.gy) - 1; s.R = P.rooms(); s.names = list(P.MID) + [n for n in s.R if n not in P.MID]; s.id = np.full((s.nx, s.ny), -1)
        cx, cy = (s.gx[:-1] + s.gx[1:]) / 2, (s.gy[:-1] + s.gy[1:]) / 2
        for k, n in enumerate(s.names):
            r = s.R[n]; s.id[np.ix_((cx > r[0]) & (cx < r[2]), (cy > r[1]) & (cy < r[3]))] = k
        a = np.zeros((s.nx, s.ny)); w = s.id >= 0
        for k, n in enumerate(s.names): a[s.id == k] = AMP.get(base(n), 1.2)
        g = nd.uniform_filter(a * w, 5) / np.maximum(nd.uniform_filter(w.astype(float), 5), 1e-6); s.amp = np.zeros((s.nx + 1, s.ny + 1)); c = np.zeros_like(s.amp)
        for di in (0, 1):
            for dj in (0, 1): s.amp[di:s.nx + di, dj:s.ny + dj] += g * w; c[di:s.nx + di, dj:s.ny + dj] += w
        s.amp /= np.maximum(c, 1); X, Y = np.meshgrid(s.gx, s.gy, indexing='ij'); s.rd = np.minimum(P.rail_dist(X, Y), np.minimum.reduce([np.hypot(X - x, Y - y) - 22 for x, y in P.TABLES] + [np.hypot(np.maximum(0, np.abs(X) - 14), np.maximum(0, np.abs(Y + 1436) - 108))])); s.amp *= np.clip((s.rd - 26) / 22.0, 0, 1); s.n0 = f2(X, Y, 95.0, 2.2, 3, 61) * 1.6 + .4 * f2(X, Y, 33.0, 5.1, 2, 62); s.n0 = np.clip(s.n0, -1.3, 1.3); s.X, s.Y = X, Y; s.lev = np.ones((s.nx + 1, s.ny + 1))
        for i, j in zip(*np.nonzero(s.id >= 0)):
            if base(s.names[s.id[i, j]]) not in RAW_ROOF: s.lev[i:i + 2, j:j + 2] = 0          # a clay roof ends level with the board roof beside it
    def zfloor(s, k, i, j):
        n = s.names[k]; r = s.R[n]; z = s.zt[1 if s.gx[i] > 0 else -1].get(base(n), -80.0); return P.floor_at(r, s.gx[i], s.gy[j], z) + s.amp[i, j] * s.n0[i, j]
    def noise(s, x, y):
        """how far the trodden floor is over (or under) the plan's at a point"""
        u, v = np.clip((np.asarray(x, float) - X0) / C, 0, s.nx - 1e-6), np.clip((np.asarray(y, float) - Y0) / C, 0, s.ny - 1e-6); i, j = u.astype(int), v.astype(int); a, b = u - i, v - j; q = s.amp * s.n0; return (q[i, j] * (1 - a) + q[i + 1, j] * a) * (1 - b) + (q[i, j + 1] * (1 - a) + q[i + 1, j + 1] * a) * b
    def zroof(s, k, i, j):
        n = s.names[k]; r = s.R[n]
        if base(n) in ('H', 'Hs'): return P.HALL_ROOF
        z = s.zt[1 if s.gx[i] > 0 else -1].get(base(n), -80.0); f = P.floor_at(r, s.gx[i], s.gy[j], z) + r[5]
        return f + (3.0 * abs(s.n0[i, j]) * s.lev[i, j] if base(n) in RAW_ROOF else 0)


def corner_normals(P_, F, deg=50.0):
    """a normal per face corner: the mean of the faces round the vertex that turn less than deg from this one"""
    fn = []
    for f in F: q = P_[f]; n = np.cross(q[1] - q[0], q[2] - q[0]) if len(f) == 3 else np.cross(q[2] - q[0], q[3] - q[1]); fn.append(n)
    fn = np.array(fn); ar = np.linalg.norm(fn, axis=1, keepdims=True); un = fn / np.maximum(ar, 1e-9); at = {}; c = math.cos(math.radians(deg)); O = []
    for k, f in enumerate(F):
        for v in f: at.setdefault(v, []).append(k)
    at = {v: np.array(l) for v, l in at.items()}
    for k, f in enumerate(F):
        o = []
        for v in f: l = at[v]; m = l[(un[l] @ un[k]) > c]; n = fn[m].sum(0); o.append(n / max(np.linalg.norm(n), 1e-9))
        O.append(np.array(o))
    return O


def tidy(q):
    """makes a piece writable as half edges: no corner twice in a face, no edge used twice in one direction (the later face gets its own vertices)"""
    n = len(q['P']); F, N, U, seen, ex = [], [], [], set(), []
    for f, a, b in zip(q['F'], q['N'], q['UV']):
        f = np.asarray(f); k = [i for i in range(len(f)) if f[i] != f[i - 1]]
        if len(k) < 3 or len({int(f[i]) for i in k}) != len(k): continue
        f, a, b = f[k], np.asarray(a)[k], np.asarray(b)[k]
        if any((int(f[i - 1]), int(f[i])) in seen for i in range(len(f))): ex += list(map(int, f)); f = np.arange(n, n + len(f)); n += len(f)
        seen |= {(int(f[i - 1]), int(f[i])) for i in range(len(f))}; F.append(f); N.append(a); U.append(b)
    I = np.r_[np.arange(len(q['P'])), np.array(ex, int)]; used = np.zeros(len(I), bool)
    for f in F: used[f] = True
    re_ = np.cumsum(used) - 1; I = I[used]; return dict(q, P=np.asarray(q['P'])[I], TI=np.asarray(q['TI'])[I], BL=np.asarray(q['BL'])[I], WT=np.asarray(q['WT'])[I], F=[re_[f] for f in F], N=N, UV=U)


GROUPS = [('mid', lambda n: n in P.MID or base(n) in ('Hn', 'Hs')), ('ct_low', lambda n: "'" not in n and base(n) in ('F', 'R2', 'L1a', 'L1b', 'C', 'Cs', 'Cn', 'K', 'L3', 'J', 'LP', 'V', 'Q', 'W')), ('ct_up', lambda n: "'" not in n), ('t_low', lambda n: base(n) in ('F', 'R2', 'L1a', 'L1b', 'C', 'Cs', 'Cn', 'K', 'L3', 'J', 'LP', 'V', 'Q', 'W')), ('t_up', lambda n: True)]


def build(zt=None, lamps=None):
    """[pieces] of the closed mine: clay (floor, walls, raw roofs), board roofs, water. Open at the two portals a side and at the shaft"""
    g = Grid(zt); V, ix, F, tag, own, sub = [], {}, [], [], [], []; nk = len(g.names)
    def v(key, p):
        if key not in ix: ix[key] = len(V); V.append(p)
        return ix[key]
    occ = g.id >= 0; portal = {}
    for hn, (a, b, yt, yp, t0, t1) in P.HEADS.items(): r = P.ROOMS[hn]; portal[hn] = yp
    E = ((0, 0, 1, 0, 0, -1), (1, 0, 1, 1, 1, 0), (1, 1, 0, 1, 0, 1), (0, 1, 0, 0, -1, 0))                # corner a, corner b, neighbour
    # outward direction at every wall vertex, and whether the wall may leave the straight there
    D = np.zeros((g.nx + 1, g.ny + 1, 2)); fix = np.zeros((g.nx + 1, g.ny + 1), bool); sig = {}
    for i, j in zip(*np.nonzero(occ)):
        k = g.id[i, j]
        for a, b, c, d, di, dj in E:
            q = (i + di, j + dj); inside = 0 <= q[0] < g.nx and 0 <= q[1] < g.ny and occ[q]
            for (u, w) in ((i + a, j + b), (i + c, j + d)): sig.setdefault((u, w), set()).add((round(g.zfloor(k, u, w), 1), round(g.zroof(k, u, w), 1)))
            if not inside:
                for (u, w) in ((i + a, j + b), (i + c, j + d)): D[u, w] += (di, dj)
    for (u, w), q in sig.items(): fix[u, w] = len(q) > 1
    for hn, yp in portal.items():
        j = int(round((yp - Y0) / C)); r = P.ROOMS[hn]
        for x in (r[0], r[2], -r[0], -r[2]): fix[int(round((x - X0) / C)), j] = True
    ln = np.abs(D).max(-1); D = np.where(ln[..., None] > 0, np.sign(D), 0)
    def wall_pt(k, i, j, t, z):
        x, y = g.gx[i], g.gy[j]
        if t in (0.0, 1.0) or fix[i, j]: return (x, y, z)
        w = math.sin(math.pi * min(1, max(0, t))) ** .6; q = float(fbm(np.array([(x + y * .7) / 46.0]), np.array([z / 38.0]), .3 + (x - y) / 300.0, 3, seed=64)[0]); d = w * float(np.clip(3.4 + 7.5 * q, .3, 9.0)); return (x + D[i, j, 0] * d, y + D[i, j, 1] * d, z)
    for i, j in zip(*np.nonzero(occ)):
        k = g.id[i, j]; n = g.names[k]; cs = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]; zf = [g.zfloor(k, *c) for c in cs]; zr = [g.zroof(k, *c) for c in cs]; cx, cy = g.gx[i] + C / 2, g.gy[j] + C / 2
        F.append([v(('f', c, round(z, 2)), (g.gx[c[0]], g.gy[c[1]], z)) for c, z in zip(cs, zf)]); tag.append('floor'); own.append(k)
        if not (n == 'H' and P.SHAFT[0] < cx < P.SHAFT[2] and P.SHAFT[1] < cy < P.SHAFT[3]): F.append([v(('r', c, round(z, 2)), (g.gx[c[0]], g.gy[c[1]], z)) for c, z in zip(cs, zr)][::-1]); tag.append('roof'); own.append(k)
        for a, b, c, d, di, dj in E:
            A, B = (i + a, j + b), (i + c, j + d); q = (i + di, j + dj); ins = 0 <= q[0] < g.nx and 0 <= q[1] < g.ny and occ[q]; fa, fb, ra, rb = g.zfloor(k, *A), g.zfloor(k, *B), g.zroof(k, *A), g.zroof(k, *B)
            if ins:
                k2 = g.id[q]
                if k2 == k: continue
                fa2, fb2, ra2, rb2 = g.zfloor(k2, *A), g.zfloor(k2, *B), g.zroof(k2, *A), g.zroof(k2, *B)
                for lo, hi, what in (((fa, fb), (fa2, fb2), 'riser'), ((ra2, rb2), (ra, rb), 'drop')):           # seen from this cell: the next floor is higher / the next roof is lower
                    if max(hi[0] - lo[0], hi[1] - lo[1]) < .3: continue
                    hi = (max(hi[0], lo[0]), max(hi[1], lo[1])); F.append([v(('f' if what == 'riser' else 'r', B, round(lo[1], 2)), (g.gx[B[0]], g.gy[B[1]], lo[1])), v(('f' if what == 'riser' else 'r', A, round(lo[0], 2)), (g.gx[A[0]], g.gy[A[1]], lo[0])), v(('f' if what == 'riser' else 'r', A, round(hi[0], 2)), (g.gx[A[0]], g.gy[A[1]], hi[0])), v(('f' if what == 'riser' else 'r', B, round(hi[1], 2)), (g.gx[B[0]], g.gy[B[1]], hi[1]))]); tag.append('wall'); own.append(k)
                continue
            if base(n) in portal and dj == 1 and abs(g.gy[j + 1] - portal[base(n)]) < 1: continue
            lv = 8 if base(n) in ('H', 'Hs') else 4
            for t in range(lv):
                t0, t1 = t / lv, (t + 1) / lv; pt = lambda c, z0, z1, u: v(('w', c, k if not fix[c] else -1, round(z0 + (z1 - z0) * u, 2)), wall_pt(k, c[0], c[1], u, z0 + (z1 - z0) * u)); F.append([pt(B, fb, rb, t0), pt(A, fa, ra, t0), pt(A, fa, ra, t1), pt(B, fb, rb, t1)]); tag.append('wall'); own.append(k)
    V = np.array(V, float); F = [np.array(f) for f in F]; tag = np.array(tag); own = np.array(own); bn = np.array([base(n) for n in g.names]); N = corner_normals(V, F); ax = np.array([(r[2] - r[0]) >= (r[3] - r[1]) for r in (g.R[n] for n in g.names)])
    # ---- paint
    x, y, z = V.T; n1 = f2(x + z * .6, y - z * .4, 140., 4.4, 3, 71); n2 = f2(x - z * .5, y + z * .8, 45., 8.1, 2, 72); n3 = f2(x + y, z * .25, 30., 2.2, 2, 73); vk = np.zeros(len(V), int); fl, rf, rh = np.full(len(V), 1e9), np.full(len(V), -1e9), np.zeros(len(V), bool)
    for f, t, k in zip(F, tag, own):
        vk[f] = k
        if t == 'roof': rh[f] = True
    ii, jj = np.clip(((x - X0) / C).round().astype(int), 0, g.nx), np.clip(((y - Y0) / C).round().astype(int), 0, g.ny); zf_ = np.array([g.zfloor(k, a, b) for k, a, b in zip(vk, ii, jj)]); zr_ = np.array([g.zroof(k, a, b) for k, a, b in zip(vk, ii, jj)]); h = np.clip((z - zf_) / np.maximum(zr_ - zf_, 1), 0, 1); isf = h < .02
    edge = nd.distance_transform_edt(occ) * C; ed = np.array([edge[min(a, g.nx - 1), min(b, g.ny - 1)] for a, b in zip(ii, jj)]); low = g.n0[ii, jj]; tr = np.clip(1.4 - g.rd[ii, jj] / 24.0, 0, 1) * isf          # tr: trodden and oily between the rails
    BL = np.where(isf, np.clip(.16 + .42 * n1 + .2 * n2 + .22 * (ed < 20) - .3 * tr, 0, .7) * (low > -.55), np.clip(.35 + (z - zf_) / 26.0 + .5 * n2, 0, 1)); WT = np.where(isf, np.clip(.30 - .45 * low + .25 * n1 + .22 * tr, .05, .95), np.clip(.24 + .55 * np.clip(n3, 0, 1) - .2 * h, .05, .8))
    tv = np.where(isf, .86 + .12 * n1 + .08 * n2 - .12 * np.clip(-low, 0, 1) - .10 * (ed < 12) - .13 * tr, .92 + .10 * n1 - .20 * np.clip((h - .72) / .28, 0, 1) - .16 * np.clip(n3 - .25, 0, 1) - .14 * np.clip(1 - (z - zf_) / 12., 0, 1)); tv = np.clip(tv, .42, 1.0)
    cool = np.clip(f2(x, y, 420., 9.9, 2, 77) * 1.2 + (-300 - z) / 260., 0, 1) * (~isf); TI = np.stack([tv * (1 - .10 * cool), tv * (.985 - .02 * cool), tv * (.955 + .035 * cool)], 1); sup = {}
    if lamps:                                                  # soot over the lamps with a flame
        for l in lamps:
            if l[0] in ('bulb', 'old'): continue
            d = np.hypot(x - l[1], y - l[2]); q = np.exp(-(d / 26.) ** 2) * (h > .93); TI *= (1 - .55 * q)[:, None]
    out = []; own_n = np.array([base(n) for n in g.names]); gi = np.array([next(a for a, (nm, t) in enumerate(GROUPS) if t(n)) for n in g.names])
    for a, (gn, _) in enumerate(GROUPS):
        for mat, sel in ((CLAY, [q for q in range(len(F)) if gi[own[q]] == a and not (tag[q] == 'roof' and own_n[own[q]] not in RAW_ROOF)]), (ROOF, [q for q in range(len(F)) if gi[own[q]] == a and tag[q] == 'roof' and own_n[own[q]] not in RAW_ROOF])):
            if not sel: continue
            u = np.unique(np.concatenate([F[q] for q in sel])); re_ = np.full(len(V), -1); re_[u] = np.arange(len(u)); UV = []
            for q in sel:
                p = V[F[q]]
                if tag[q] == 'wall': UV.append(np.stack([(p[:, 0] if abs(p[1, 1] - p[0, 1]) < 8 and abs(p[1, 0] - p[0, 0]) > 8 else p[:, 1]) / 128., -p[:, 2] / 128.], 1))
                elif mat == ROOF: l = ax[own[q]]; UV.append(np.stack([(p[:, 0] if l else p[:, 1]) / 128. + .37 * own[q], (p[:, 1] if l else p[:, 0]) / 64.], 1))
                else: UV.append(np.stack([p[:, 0], -p[:, 1]], 1) / (170. if tag[q] == 'floor' else 128.))
            out.append(dict(name='mine %s %s' % (gn, 'boards' if mat == ROOF else 'clay'), mat=mat, P=V[u], F=[re_[F[q]] for q in sel], N=[N[q] for q in sel], UV=UV, TI=TI[u] if mat == CLAY else np.ones((len(u), 3)), BL=BL[u] if mat == CLAY else np.zeros(len(u)), WT=WT[u] if mat == CLAY else np.zeros(len(u)), solid=True))
    # ---- water: a flat sheet per room where the floor is under it
    for a, (gn, _) in enumerate(GROUPS):
        W, wi, wf = [], {}, []
        for i, j in zip(*np.nonzero(occ)):
            k = g.id[i, j]; b = bn[k]
            if gi[k] != a or b not in WET: continue
            lv = P.DEEP + WET[b]; cs = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if min(g.zfloor(k, *c) for c in cs) > lv - .15: continue
            q = []
            for c in cs:
                if (c, lv) not in wi: wi[(c, lv)] = len(W); W.append((g.gx[c[0]], g.gy[c[1]], lv))
                q.append(wi[(c, lv)])
            wf.append(np.array(q))
        if wf: W = np.array(W); out.append(dict(name='mine water ' + gn, mat=WATER, P=W, F=wf, N=[np.tile([0, 0, 1.], (4, 1))] * len(wf), UV=[W[f][:, :2] / 128. for f in wf], TI=np.ones((len(W), 3)), BL=np.zeros(len(W)), WT=np.zeros(len(W)), solid=False))
    return out, g


# ---------------------------------------------------------------- the open cuts and the shaft
def grid_piece(name, pts, uvs, mat=CLAY, bl=1.0, ti=.86, wt=.3, solid=True, flip=False):
    """pts (a, b, 3): a grid of points; faces wound so that they look along cross(d/da, d/db)"""
    a, b = pts.shape[:2]; V = pts.reshape(-1, 3); U = uvs.reshape(-1, 2); F = [np.array([i * b + j, (i + 1) * b + j, (i + 1) * b + j + 1, i * b + j + 1]) for i in range(a - 1) for j in range(b - 1)]
    if flip: F = [f[::-1] for f in F]
    F = [f for f in F if np.linalg.norm(np.cross(V[f[2]] - V[f[0]], V[f[3]] - V[f[1]])) > .05]; ex = lambda q: np.full(len(V), float(q)) if np.isscalar(q) else np.asarray(q, float).ravel()
    return dict(name=name, mat=mat, P=V, F=F, N=corner_normals(V, F), UV=[U[f] for f in F], TI=np.repeat(ex(ti)[:, None], 3, 1), BL=ex(bl), WT=ex(wt), solid=solid)


def heads(g, top, side, name, rim=lambda ax, c, lo, hi: ()):
    """open cut `name` on one side: ramp floor, two side walls, the stubs beside the trench opening, the face over the portal. top(x, y) = height of the ground on the cut's edge;
    rim(axis, c, lo, hi) = where the cut ground has a corner on the line axis = c: the walls get a corner there too, so the two meet without a slit"""
    x0, x1, yt, yp, t0, t1 = P.HEADS[name]; r = P.ROOMS[name]; zt = g.zt[side][name]; s = side; fl = lambda y: P.floor_at(r, 0, y, zt); ys = np.arange(yt, yp - 1, -16.0); xs = np.unique(np.r_[np.arange(x0, x1 + 1, 16.0), t0, t1]); o = []; n = '%s %s ' % ('ct' if s > 0 else 't', name)
    lo, hi = r[0], r[2]
    j = int(round((yp - Y0) / C)); kr = g.names.index(name if s > 0 else name + "'")
    def zf(x, y):                                             # lands on the ramp's own first row of points
        w = min(1.0, (yt - y) / 32.0) * float(np.interp(s * x, g.gx, g.amp[:, j] * g.n0[:, j])); return fl(y) + w
    pts = np.array([[(s * x, y, zf(x, y)) for y in ys] for x in xs]); X, Y = pts[..., 0], pts[..., 1]; o.append(grid_piece(n + 'floor', pts, np.stack([X, -Y], -1) / 170., bl=np.clip(.15 + .4 * f2(X, Y, 90., 3.3, 2, 81), 0, .5), ti=.80 + .1 * f2(X, Y, 60., 1.1, 2, 82), wt=.75, flip=s > 0))
    lev = np.linspace(0, 1, 5)
    add = lambda v, extra: np.array(sorted({round(float(q), 3) for q in v} | {round(float(q), 3) for q in extra if all(abs(q - k) > .4 for k in v)}))
    for xw, sg in ((x0, 1), (x1, -1)):                        # side walls look into the cut
        yv = add(ys, rim(0, s * xw, yp, yt))[::-1]; pts = np.array([[(s * xw, y, zf(xw, y) + (top(s * xw, y) - zf(xw, y)) * t) for t in lev] for y in yv]); o.append(grid_piece(n + 'side', pts, np.stack([pts[..., 1], -pts[..., 2]], -1) / 128., bl=np.tile(np.clip(lev * 3, 0, 1), (len(yv), 1)), ti=.84, wt=.5, flip=(sg * s) > 0))
    for a, b in ((x0, t0), (t1, x1)):                         # the ends beside the trench opening: seen when coming up
        xx = add(np.linspace(a, b, max(2, int((b - a) / 16) + 2)), [s * v for v in rim(1, yt, *sorted((s * a, s * b)))]); pts = np.array([[(s * x, yt, zf(x, yt) + (top(s * x, yt) - zf(x, yt)) * t) for t in lev] for x in xx]); o.append(grid_piece(n + 'stub', pts, np.stack([pts[..., 0], -pts[..., 2]], -1) / 128., ti=.84, wt=.5, flip=s < 0))
    xx = g.gx[(g.gx * s >= lo - 1) & (g.gx * s <= hi + 1)]; xx = add(xx, rim(1, yp, *sorted((s * lo, s * hi)))); xx = xx if s > 0 else xx[::-1]          # over the portal: from the roof's edge to the grass, as wide as the incline behind
    zr = np.interp(xx, g.gx, [g.zroof(kr, i, j) if lo - 1 <= s * g.gx[i] <= hi + 1 else 0 for i in range(g.nx + 1)]); pts = np.array([[(x, yp, z + (max(top(x, yp), z + 1) - z) * t) for t in (0, .5, 1)] for x, z in zip(xx, zr)]); o.append(grid_piece(n + 'lintel', pts, np.stack([pts[..., 0], -pts[..., 2]], -1) / 128., ti=.8, wt=.4, flip=s > 0))
    for a, b, sg in ((lo, x0, 1), (x1, hi, -1)):              # where the incline is wider than the cut: its ends, seen from below
        if b - a < 1: continue
        xx = np.array([a, b]); pts = np.array([[(s * x, yp, zf(x, yp) + (min(g.zroof(kr, int(round((s * x - X0) / C)), j) if abs((x - X0) % C) < .01 else 1e9, zf(x, yp) + r[5]) - zf(x, yp)) * t) for t in lev] for x in xx]); o.append(grid_piece(n + 'jamb', pts, np.stack([pts[..., 0], -pts[..., 2]], -1) / 128., ti=.8, wt=.4, flip=s < 0))
    return o


def shaft(top, rim=lambda ax, c, lo, hi: ()):
    """walls of the air shaft from the hall roof to the grass, looking inward"""
    x0, y0, x1, y1 = P.SHAFT; o = []; c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]; lev = np.linspace(0, 1, 6)
    for (a, b), (q, w) in zip(c, c[1:] + c[:1]):
        k = 0 if b == w else 1; e = rim(1 - k, (b, a)[k], *sorted(((a, q), (b, w))[k])); xs = np.linspace(0, 1, 7); ex = [(v - (a, b)[k]) / ((q, w)[k] - (a, b)[k]) for v in e]; xs = np.array(sorted(set(xs) | {v for v in ex if all(abs(v - u) > .005 for u in xs)})); pts = np.array([[(a + (q - a) * t, b + (w - b) * t, P.HALL_ROOF + (top(a + (q - a) * t, b + (w - b) * t) - P.HALL_ROOF) * l) for l in lev] for t in xs]); o.append(grid_piece('shaft', pts, np.stack([pts[..., 0] + pts[..., 1], -pts[..., 2]], -1) / 128., ti=.82, wt=.6, flip=True))
    return o


if __name__ == '__main__':
    import time; t = time.time(); o, g = build(); print('%.1f s' % (time.time() - t))
    for q in o: print(q['name'], q['mat'].split('/')[-1], len(q['P']), 'vertices', sum(len(f) - 2 for f in q['F']), 'triangles')
    print(sum(sum(len(f) - 2 for f in q['F']) for q in o), 'triangles')
