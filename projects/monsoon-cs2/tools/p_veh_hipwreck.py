"""Shot-down, crashed and burnt Mi-8, the wreck of the flyable p_veh_hip.py (same sections, windows, cowling, gear), inside the old hulk's box
and hulls (origin on the ground under the intact mast, nose +x).

Method: the intact airframe is described first, as surfaces F(u, v) in the flyable machine's own coordinates. shell() cuts any outline into
such a surface (door, portholes, panes, what the fire ate) and closes skin to inner skin round every edge. Frames, stringers, floor and
fittings are laid on the same surfaces, then ONE field (lie) crushes, sags and sets the whole of it down, so nothing comes apart. The
boom is folded at the joint behind the cabin and lies on its tail bumper. Every chart remembers where it was on the intact machine
(Kit.rest), so the paint scheme, seams, rivets, heat and soot are painted in those coordinates and run on over the dents.
Story: flat, nose first; main legs splayed, the left wheel torn off; fire in the hold, both engines and the left tank."""
import copy
import numpy as np
import geo
import p_veh_lib as L
import p_veh_mat as M
import p_veh_hip as Hp
from p_veh_lib import sstep, curve, lerp
from shaders import _c, mix, part_param
from noise import fbm, smoothstep

def lath(K, prof, mat, part, c, ax=(0, 1, 0), sides=16, **kw): return K.lathe(prof, mat, part, c, ax, sides=sides, out=('a', np.asarray(c, float), np.asarray(c, float) + np.asarray(ax, float)), **kw)
FR = np.arange(-123, 191, 20.9)                      # the hold's frames: where the flyable machine has its lap seams
_j = np.linspace(0, Hp.NJ - 1, 1801); _p = Hp.cabin_pt(np.zeros(1801), _j); _s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(_p, axis=0), axis=1))]
LV = float(_s[-1])                                   # half girth of the hold: v runs 0 keel .. LV roof .. 2 LV keel again on the right


def vz(z, s=1): v = float(np.interp(z, _p[:, 2], _s)); return v if s > 0 else 2 * LV - v
def vy(y): v = float(np.interp(-abs(y), -_p[900:, 1], _s[900:])); return v if y > 0 else 2 * LV - v          # on the roof
def _jv(v): return np.interp(np.minimum(v, 2 * LV - v), _s, _j)


def cab(x, v): x, v = np.broadcast_arrays(np.asarray(x, float), np.asarray(v, float)); return Hp.cabin_pt(x, _jv(v)) * np.stack([1 + 0 * v, np.where(v > LV, -1., 1.), 1 + 0 * v], -1)
def tail(x, v): x, v = np.broadcast_arrays(np.asarray(x, float), np.asarray(v, float)); return Hp.tail_pt(x, _jv(v)) * np.stack([1 + 0 * v, np.where(v > LV, -1., 1.), 1 + 0 * v], -1)
def nose(a, v): a, v = np.broadcast_arrays(np.asarray(a, float), np.asarray(v, float)); return Hp.nose_th(np.minimum(a, 180 - a).clip(0, 90), np.interp(v, _s, _j)) * np.stack([1 + 0 * v, np.where(a > 90, -1., 1.), 1 + 0 * v], -1)
def hump(x, t):
    """engine and gearbox cowl: t -1 left foot .. 0 ridge .. 1 right foot"""
    x, t = np.broadcast_arrays(np.asarray(x, float), np.asarray(t, float)); k = curve(Hp.HUMP, x.ravel()).reshape(x.shape + (3,)); a = np.minimum(np.abs(t) / .86, 1) * np.pi / 2; z0 = np.where(np.abs(t) > .86, 131 - 7.5 * (np.abs(t) - .86) / .14, 131.)
    return np.stack([x, -np.sign(t) * k[..., 0] * np.sin(a) ** (2 / k[..., 2]), np.where(np.abs(t) > .86, z0, 131 + (k[..., 1] - 131) * np.cos(a).clip(0) ** (2 / k[..., 2]))], -1)
NO = np.array([46, 15.2, 147.0])                     # start of the nacelles' axes (mirrored on the right)
def nac(s):
    P = np.array([(46, 13.4), (60, 13.4), (124, 13.3), (138, 12.8), (145.6, 11.8), (148.2, 11.0)])
    def f(x, a): x, a = np.broadcast_arrays(np.asarray(x, float), np.asarray(a, float)); r = np.interp(x, P[:, 0], P[:, 1]); t = np.radians(a); return np.stack([x, s * (NO[1] + r * np.sin(t)), NO[2] + r * np.cos(t)], -1)      # a 0 on top, + outboard
    return f


# ---------------------------------------------------------------- the crash
def _g(x, c, s): return np.exp(-((x - c) / s) ** 2)
SINK, PITCH, ROLL = 32.0, 1.7, 2.3
POSE = geo.rot('x', ROLL) @ geo.rot('y', PITCH)


def crash(V):
    """airframe, intact -> bent, in its own coordinates"""
    V = np.asarray(V, float).copy(); x, y, z = V.T; s = np.sign(y); n = [fbm(x * .022, y * .022, z * .022 + 9 * k, 3, seed=61 + k) for k in range(3)]; hold = sstep(-170, -90, x)
    mid = np.sin(np.pi * np.clip((z - 43) / 80, 0, 1)); bow = mid * (np.abs(y) > 30) * (8.0 * _g(x, 100, 14) + 4.5 * _g(x, 158, 13) * np.where(s > 0, -1, 1) + 5 * _g(x, -20, 34) * np.where(s > 0, 1, -.6) + 2.5)
    roof = sstep(72, 122, z); sag = 19 * _g(x, 146, 32) * (.45 + .55 * _g(y, -8, 40)) + 9 * _g(x, 34, 32) * sstep(-20, 34, y) + 8 * _g(x, 86, 26) * sstep(20, -34, y) + 4.5 * _g(x, -30, 60)
    dz = -roof * sag * (x < 300); y2 = y + s * bow - 7 * sstep(42, 135, z) * sstep(-190, 40, x)
    y2 = y2 + s * 3.6 * _g(z, 56, 10) * sstep(-90, -40, x) * (.5 + .8 * np.abs(np.sin(x * .075 + s))) * (np.abs(y) > 30); k = sstep(205, 296, x); dx = -20 * k * _g(z, 40, 24) + 1.2 * k * _g(z, 90, 12); dz = dz + 5 * sstep(236, 298, x) * sstep(78, 42, z) - 8 * _g(x, 248, 26) * sstep(94, 130, z) * (.6 + .4 * np.sign(-y) * sstep(4, 30, np.abs(y)))
    fold = 3.4 * sstep(212, 240, x) * (np.abs(fbm(x * .03, y * .03, z * .03, 2, seed=77)) * 2 - .45); amp = 1.2 + 1.8 * hold
    return np.stack([x + dx + fold + .5 * amp * n[0], y2 + amp * n[1] * sstep(3, 16, np.abs(y)), z + dz + amp * n[2] - .5 * fold], 1)


def pose(V): return np.asarray(V, float) @ POSE.T - [0, 0, SINK]


def ground(V):
    """what would be under the soil is pushed up into the machine and the walls swell where it is"""
    V = np.asarray(V, float).copy(); z = V[:, 2]; lo, hi = -12., 15.; t = np.clip((z - lo) / (hi - lo), 0, 1); r = 1.4 * fbm(V[:, 0] * .045, V[:, 1] * .05, 0 * z, 3, seed=70); V[:, 2] = np.where(z < hi, .35 + (hi - .35) * t ** 1.45 + np.maximum(r, -.2) * (1 - t) ** 2 * 1.6, z)
    V[:, 1] *= 1 + .05 * _g(V[:, 2], 8, 7); return V


def lie(V): return ground(pose(crash(V)))


CR = np.array([-243.0, 0, 95.0]); BA, BYAW, BROLL = 13.6, 2.6, -5.0          # fold of the boom: droop, swing to the left, twist
BR = geo.rot('z', -BYAW) @ geo.rot('y', -BA) @ geo.rot('x', BROLL)


def fold(V):
    """boom: turned about the foot of the joint and driven forward into the hold's tail cone; dented where it was struck"""
    V = np.asarray(V, float).copy(); d = V[:, 0] - CR[0]; k = sstep(0, -26, d); c = V[:, 2] - 114; V[:, 2] += k * (-3.2 * _g(d, -112, 11) * sstep(-4, 14, c)) + 3.0 * _g(d, -4, 9) * sstep(4, -16, c); V[:, 1] *= 1 + .10 * _g(d, -112, 14) * _g(c, 4, 12)
    V[:, 1] += k * 1.2 * fbm(d * .02, c * .02, 0 * d, 2, seed=88); return (V - CR) @ BR.T + CR + [6.2, 0, 1.0]


def blie(V): V = pose(fold(V)); V[:, 2] = np.maximum(V[:, 2], .3); return V


# ---------------------------------------------------------------- the kit: outlines cut into surfaces
class Kit(L.Kit):
    LOOSE = dict(beam=2.3, beamr=2.0, black=2.4, stem=1.5, floor=1.7, rag=2.0, steel=1.4, rust=1.9, melt=1.6, mag=1.6, tank=1.3, gear=.75, mago=1.2, spar=1.3)       # LOD0: how much coarser than the skin a thing may be

    def _item_mesh(self, it, tol, lod): return super()._item_mesh(it, tol * (self.LOOSE.get(self.charts[it['chart']]['mat'], 1.) if lod == 0 else 1.), lod)

    def rest(self):
        """charts made since the last call remember the place of their texels"""
        for it in self.items:
            c = self.charts[it['chart']]
            if 'rest' in c or 'P' not in it: continue
            T = it['T']
            if np.ptp(T[..., 0], 1).max() < 1e-6 and np.ptp(T[..., 1], 0).max() < 1e-6 and (np.diff(T[:, 0, 0]) > 0).all() and (np.diff(T[0, :, 1]) > 0).all(): c['rest'] = (T[:, 0, 0].copy(), T[0, :, 1].copy(), it['P'].copy())


def inside(Q, p):
    a, b = p, np.roll(p, -1, 0); r = np.zeros(len(Q), bool)
    for (x0, y0), (x1, y1) in zip(a, b):
        if y0 != y1: c = (y0 > Q[:, 1]) != (y1 > Q[:, 1]); r ^= c & (Q[:, 0] < x0 + (Q[:, 1] - y0) * (x1 - x0) / (y1 - y0))
    return r


def _dist(Q, p):
    a, b = p, np.roll(p, -1, 0); d = np.full(len(Q), 1e9); e = b - a; l = np.maximum((e * e).sum(1), 1e-12)
    for i in range(len(p)): t = np.clip((Q - a[i]) @ e[i] / l[i], 0, 1); d = np.minimum(d, np.linalg.norm(Q - a[i] - t[:, None] * e[i], axis=1))
    return d


def burn(u0, u1, v0, v1, rag=3.0, seed=0, step=5.0, su=1.0, r=.35, tongues=.16, curl=1.0, keep=3):
    """outline of a hole that the fire ate into the block u0..u1, v0..v1: scalloped, with drawn-out tongues of metal. su: units per u"""
    rr = np.random.RandomState(seed); W, H = (u1 - u0) * su, v1 - v0; R = r * min(W, H); q = []
    for cx, cy, a0 in ((W - R, H - R, 0), (R, H - R, 90), (R, R, 180), (W - R, R, 270)): t = np.radians(np.linspace(a0, a0 + 90, 6)); q += [(cx + R * np.cos(a), cy + R * np.sin(a)) for a in t]
    q = np.array(q + q[:1]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; n = max(7, int(s[-1] / step / 1.4)); t = (np.arange(n) + rr.uniform(-.28, .28, n)) / n; P = np.stack([np.interp((t % 1) * s[-1], s, q[:, k]) for k in (0, 1)], 1)
    c = np.array([W / 2, H / 2]); d = np.roll(P, -1, 0) - np.roll(P, 1, 0); N = np.stack([d[:, 1], -d[:, 0]], 1); N /= np.linalg.norm(N, axis=1, keepdims=True)          # outward
    w = sum(a * np.sin(2 * np.pi * t * f + rr.uniform(0, 6.3)) for f, a in ((3, .5), (5, .5), (9, .4), (14, .3))) + rr.normal(0, .35, n); k = rr.rand(n) < tongues; w[k] -= rr.uniform(1.0, 2.6, k.sum()); P = P + N * (rag * w)[:, None]
    return dict(p=np.array([u0, v0]) + P / [su, 1], c=curl * (rr.normal(0, .5, n) + k * rr.normal(0, 1.6, n)), keep=keep)


def rrect(u0, u1, v0, v1, r, su=1.0, k=3, keep=3, bend=0.0, seed=0, mid=1):
    """rounded opening of the machine itself (door, pane)"""
    W, H = (u1 - u0) * su, v1 - v0; q = []
    for i, (cx, cy, a0) in enumerate(((W - r, H - r, 0), (r, H - r, 90), (r, r, 180), (W - r, r, 270))): t = np.radians(np.linspace(a0, a0 + 90, k + 1)); q += [(cx + r * np.cos(a), cy + r * np.sin(a)) for a in t]
    if mid: q = [p for a, b in zip(q, q[1:] + q[:1]) for p in ([a] + [tuple(lerp(np.array(a), np.array(b), f)) for f in np.linspace(0, 1, int(np.hypot(a[0] - b[0], a[1] - b[1]) / 12) + 2)[1:-1]])]
    q = np.array(q); rr = np.random.RandomState(seed); return dict(p=np.array([u0, v0]) + (q + rr.normal(0, 1, q.shape) * bend * .3) / [su, 1], c=rr.normal(0, 1, len(q)) * bend, keep=keep)


def circ(u, v, r, n=12, su=1.0, keep=1): t = np.arange(n) * 2 * np.pi / n + .1; return dict(p=np.stack([u + r / su * np.cos(t), v + r * np.sin(t)], 1), c=np.zeros(n), keep=keep, ring=1)


def normal(F, u, v, c, e=.03):
    n = np.cross(F(u + e, v) - F(u - e, v), F(u, v + e) - F(u, v - e)); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9); d = F(u, v) - c
    return n * np.where((n * d).sum(-1, keepdims=True) < 0, -1, 1)


def _whole(T, ok, n):
    """False for the scraps that two holes have cut off from the sheet"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    t = T[ok]; e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]]]); lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), False)[1]; c = np.bincount(lab[t[:, 0]], minlength=lab.max() + 1); return c[lab[T[:, 0]]] > 8


def shell(K, F, us, vs, holes, mat, part, c, th=1.6, inner='inner', ipart=None, su=1.0, wh=None, dens=1.0, idens=.62, atlas=None, open_=(), levels=((1, .75, 0, 0), (2, 1.0, 1, 1), (3, 2.8, 2, 2), (6, 8., 3, 3)), crease=42, sg=None, coarse=True, far=None):
    """surface F(u, v) with outlines cut out: outer skin, inner skin th behind, torn edges. levels: (grid step, outline tolerance, first LOD, last LOD);
    holes whose keep is below the LOD are painted dark instead of cut, those with a `til` are left out beyond it. The grid step may be a pair (along u, along v).
    far: (surface, v rows of its ends) for the farthest LOD, where parts lap over each other. c: a point (or function of the points) the skin turns away from"""
    from scipy.spatial import Delaunay
    us, vs = np.asarray(us, float), np.asarray(vs, float); a0, a1, b0, b1 = us[0], us[-1], vs[0], vs[-1]; S = np.array([su, 1.]); sg = sg or K.sg(); sgi = K.sg(); ctr = c if callable(c) else (lambda P: np.asarray(c, float))
    gu, gv = np.meshgrid(np.linspace(a0, a1, 49), np.linspace(b0, b1, 61), indexing='ij'); wh = wh or ((a1 - a0) * su, b1 - b0); ch = K.chart(*wh, mat, atlas, dens); K.charts[ch]['rest'] = (np.linspace(0, 1, 49), np.linspace(0, 1, 61), F(gu, gv)); ci = None
    K.charts[ch]['cut'] = [((h['p'] - [a0, b0]) / [a1 - a0, b1 - b0] * wh, h.get('ring', 0)) for h in holes]
    if inner: ci = K.chart(*wh, inner, 'int', idens); K.charts[ci]['rest'] = K.charts[ch]['rest']
    ce = K.__dict__.setdefault('edgech', None) or K.chart(60, 1.6, 'edge', 'int'); K.edgech = ce; cd = K.__dict__.setdefault('darkch', None)
    for step, tol, l0, l1 in levels:
        su_, sv_ = step if isinstance(step, tuple) else (step, step); step = max(su_, sv_); F_, ve = (F, vs[::2]) if far is None or l0 < 3 else far
        U, V = [np.unique(np.r_[q[::k], q[-1]]) for q, k in ((us, su_), (vs, sv_))]; du, dv = np.median(np.diff(U)) * su, np.median(np.diff(V)); G = np.stack(np.meshgrid(U, V, indexing='ij'), -1).reshape(-1, 2); G = G if step < 4 else np.unique(np.vstack([G] + [np.stack([np.full(len(ve), z), ve], 1) for z in (a0, a1)]), axis=0); keep = np.ones(len(G), bool); H = []; X = []; C = []
        for h in holes:
            if h.get('til', 3) < l0: continue
            p, k = h['p'], h['c']
            if tol: i = L._dp(np.vstack([p * S, p[:1] * S])[:, None], tol, closed=True)[:-1]; p, k = p[i], k[i]
            if len(p) < 3: continue
            cut = h['keep'] >= l0 + (l0 == 3)                       # the farthest LOD has no inside: its openings are dark, only the torn ends of the shells stay cut
            H.append((p, cut)); keep &= ~inside(G, p) | (not cut); keep &= _dist(G * S, p * S) > (.36 * min(du, dv) if l0 < 3 else np.where(np.isin(G[:, 0], (a0, a1)), 5., .36 * min(du, dv)))          # (the ends keep their rows: the next part joins there)
            for i in range(len(p)):                              # clip to the sheet's border
                q0, q1 = p[i], p[(i + 1) % len(p)]; o = lambda q: (q[0] <= a0) | (q[0] >= a1) | (q[1] <= b0) | (q[1] >= b1)
                if not o(q0): X.append(q0); C.append(k[i])
                if o(q0) != o(q1):
                    A, B = (q0, q1) if o(q1) else (q1, q0); t = min([1.] + [(z - A[m]) / (B[m] - A[m]) for m, z in ((0, a0), (0, a1), (1, b0), (1, b1)) if abs(B[m] - A[m]) > 1e-9 and 0 <= (z - A[m]) / (B[m] - A[m]) <= 1]); q = A + (B - A) * t
                    for m, z in ((0, a0), (0, a1), (1, b0), (1, b1)):
                        if abs(q[m] - z) < 1e-6: q[m] = z
                    X.append(q); C.append(k[i])
        Q = np.vstack([G[keep], np.array(X).reshape(-1, 2)]); C = np.r_[np.zeros(keep.sum()), C]; T = Delaunay(Q * S, qhull_options='QJ Qbb Qc').simplices; m = Q[T].mean(1); e1, e2 = (Q[T[:, 1]] - Q[T[:, 0]]) * S, (Q[T[:, 2]] - Q[T[:, 0]]) * S; area = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]); ok = area > 1e-3; dk = np.zeros(len(T), bool)
        for p, cut in H: i = inside(m, p); ok &= ~(i & cut); dk |= i & (not cut)
        P0 = F_(Q[:, 0], Q[:, 1]); N = normal(F_, Q[:, 0].clip(a0 + .01, a1 - .01), Q[:, 1].clip(b0 + .01, b1 - .01), ctr(P0)); Po = P0 + N * C[:, None]; Pi = Po - N * th; ok &= _whole(T, ok, len(Q)); T = T[ok]; dk = dk[ok]; n = np.cross(Po[T[:, 1]] - Po[T[:, 0]], Po[T[:, 2]] - Po[T[:, 0]]); f = (n * N[T].sum(1)).sum(1) < 0; T[f] = T[f][:, ::-1]; uv = (Q - [a0, b0]) / [a1 - a0, b1 - b0]; kw = dict(lod=l1, minlod=l0, crease=crease)
        K.raw(Po, T[~dk], uv, mat, part, None, chart=ch, sg=sg, **kw)
        if inner and l0 < 1 and coarse:                           # the inner skin has the same edges, but only half the nodes between them
            g = np.zeros(len(Q), bool); g[keep.sum():] = True; iu, iv = np.isin(Q[:, 0], np.r_[U[::2], U[-1]]), np.isin(Q[:, 1], np.r_[V[::2], V[-1]]); ii = np.nonzero(g | (iu & iv) | (iu & np.isin(Q[:, 1], [b0, b1])) | (iv & np.isin(Q[:, 0], [a0, a1])))[0]; Ti = Delaunay(Q[ii] * S, qhull_options='QJ Qbb Qc').simplices; m = Q[ii][Ti].mean(1); e1, e2 = (Q[ii][Ti[:, 1]] - Q[ii][Ti[:, 0]]) * S, (Q[ii][Ti[:, 2]] - Q[ii][Ti[:, 0]]) * S; ok = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) > 1e-3
            for p, cut in H: ok &= ~inside(m, p)
            Ti = ii[Ti[ok]]; n = np.cross(Pi[Ti[:, 1]] - Pi[Ti[:, 0]], Pi[Ti[:, 2]] - Pi[Ti[:, 0]]); f = (n * N[Ti].sum(1)).sum(1) > 0; Ti[f] = Ti[f][:, ::-1]
        else: Ti = T[:, ::-1]
        if dk.any(): K.raw(Po, T[dk], uv * 0 + .5, 'dark', part, None, chart=darkchart(K), sg=sg, **kw)
        if inner and l0 < 3:
            K.raw(Pi, Ti, uv, inner, ipart if ipart is not None else part, None, chart=ci, sg=sgi, **kw)
            if l0 < 2:
                E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1); D = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); _, i, cnt = np.unique(E, axis=0, return_index=True, return_counts=True); D = D[i[cnt == 1]]; q0, q1 = Q[D[:, 0]], Q[D[:, 1]]
                for nm, m_, z in (('u0', 0, a0), ('u1', 0, a1), ('v0', 1, b0), ('v1', 1, b1)):
                    if nm not in open_: w = (np.abs(q0[:, m_] - z) < 1e-6) & (np.abs(q1[:, m_] - z) < 1e-6); D, q0, q1 = D[~w], q0[~w], q1[~w]
                if len(D):                                       # the edge itself: outer rim a-b, inner rim below it
                    a, b = D.T; n_ = len(D); VV = np.concatenate([Po[a], Po[b], Pi[b], Pi[a]]); I = np.arange(n_); FF = np.concatenate([np.stack([I + n_, I, I + 3 * n_], 1), np.stack([I + n_, I + 3 * n_, I + 2 * n_], 1)]); z = (I * .37) % .9; TT = np.concatenate([np.stack([z, 0 * z], 1), np.stack([z + .1, 0 * z], 1), np.stack([z + .1, 0 * z + 1], 1), np.stack([z, 0 * z + 1], 1)]); K.raw(VV, FF, TT, 'edge', part, None, chart=ce, sg=K.sg(), **dict(kw, crease=30))
    return ch


def darkchart(K):
    """a black tile, hidden inside the hold, that openings are drawn with from afar"""
    if K.__dict__.get('darkch') is None: K.darkch = K.chart(4, 4, 'dark'); K.grid(np.array([[[60, y, z] for z in (39.0, 41)] for y in (-2, 2)], float), 'dark', K.part(seed=99), chart=K.darkch, out=(1, 0, 0), lod=0)
    return K.darkch


LOW = 4.5                                            # the far LODs' skins cut corners: what stands behind them moves this much farther in there


def _bar(K, P, N, w, dep, mat, part, lod, kw):
    """strap along P, standing inward; its far version sits deeper, on the same texels"""
    kw.setdefault('sides', 'tlr'); kw.setdefault('ends', False)
    if kw.get('share') is None: kw['share'] = {}
    K.strap(P, w, dep, mat, part, up=-N, atlas='int', lod=0, **kw)
    if lod: K.strap(P - N * LOW, w, dep, mat, part, up=-N, atlas='int', lod=lod, minlod=1, **kw)


def rib(K, F, x, v0, v1, c, w, dep, mat, part, off=1.6, n=9, wob=0.0, seed=0, lod=3, **kw):
    """pressed frame along the girth, standing inward from the inner skin"""
    v = np.linspace(v0, v1, n); X = np.full(n, float(x)); P = F(X, v); N = normal(F, X, v, c(P) if callable(c) else np.asarray(c, float)); N[:, 0] = 0; N /= np.linalg.norm(N, axis=1, keepdims=True); rr = np.random.RandomState(seed); P = P - N * off
    if wob: P[1:-1] += rr.normal(0, wob, (n - 2, 3))
    _bar(K, P, N, w, dep, mat, part, lod, kw)


def strg(K, F, v, x0, x1, c, w, dep, mat, part, off=1.85, n=7, droop=0.0, lod=3, **kw):
    x = np.linspace(x0, x1, n); V = np.full(n, float(v)); P = F(x, V); N = normal(F, x, V, c(P) if callable(c) else np.asarray(c, float)); P = P - N * off; P[:, 2] -= droop * np.sin(np.pi * np.linspace(0, 1, n)) ** 2; _bar(K, P, N, w, dep, mat, part, lod, kw)


# ---------------------------------------------------------------- airframe
AX = lambda P: np.stack([P[..., 0], 0 * P[..., 0], 0 * P[..., 0] + 84.0], -1)
CONE = lambda P: np.stack([P[..., 0], 0 * P[..., 0], np.interp(-P[..., 0], [123, 180, 240, 300, 540], [84, 92, 112, 116, 137])], -1)
PORT = [(w, s) for w in Hp.WINS for s in (1, -1)] + [(127.0, -1)]
ROOFH = [(108.8, 186.5, 41, -43, 3.4, 11), (24.6, 84.5, 46.6, 34, 2.8, 13), (-37.5, 1.0, 45, 34.6, 2.6, 14), (45.5, 104.5, -34.6, -46.9, 2.8, 15), (-100.5, -83, 36, 6, 2.4, 16), (-80, -20, -35.5, -47, 2.6, 17)]          # x0, x1, y left, y right (on the roof), raggedness, seed


def _hold(K):
    """hold: skin from keel over the roof to keel, frames, stringers"""
    holes = [rrect(Hp.DOOR[0], Hp.DOOR[1], vz(Hp.DOOR[2]), vz(Hp.DOOR[3]), 3.5, k=2, bend=.25, seed=3)]
    for x0, x1, ya, yb, rag, sd in ROOFH: a, b = vy(ya), vy(yb); holes.append(burn(x0, x1, min(a, b), max(a, b), rag, sd, 4.6, curl=1.3))
    wall = [(-36.5, -1.5, 84, 121, -1, 3.0, 21), (46, 82, 60, 112, -1, 3.2, 22), (-76, -48.5, 88, 112, 1, 2.6, 23)]           # side walls burnt through round a porthole: x0, x1, z0, z1, side
    for x0, x1, z0, z1, s, rag, sd in wall: a, b = vz(z0, s), vz(z1, s); holes.append(burn(x0, x1, min(a, b), max(a, b), rag, sd, 4.8, r=.42, curl=1.5))
    gone = [(x, s) for x, s in PORT if any(q[4] == s and q[0] - 6 < x < q[1] + 6 for q in wall)]
    for x, s in PORT:
        if (x, s) not in gone: holes.append(circ(x, vz(Hp.WINZ, s), Hp.WINR, keep=2))
    rr = np.random.RandomState(4)
    for x, z, s, r in ((172, 58, -1, 3.2), (30, 74, 1, 0), (-92, 70, -1, 4.0), (166, 112, 1, 5.0), (-104, 104, 1, 3.4), (112, 70, -1, 2.2)):          # smaller burst and shot holes
        if r: holes.append(burn(x - r, x + r, vz(z, s) - r * 1.2, vz(z, s) + r * 1.2, r * .22, int(abs(x)), 2.0, r=.5, keep=0, curl=.6))
    us = np.linspace(-123, 190, 23); h = np.r_[0, 20, 34, 43, 55, 71, 88, 104, 117.5, 127, 137, 152]; vs = np.r_[h, LV, 2 * LV - h[::-1]]
    lines = [dict(ax='x', at=FR, al='v', st='lap', w=.10, sp=2.8, q=.10), dict(ax='x', at=(FR[1:] + FR[:-1]) / 2, al='v', st='rivet', sp=2.8, r=.34), dict(ax='v', at=[33, 58, 82, 112, 134, 2 * LV - 134, 2 * LV - 112, 2 * LV - 82, 2 * LV - 58, 2 * LV - 33], al='x', st='lap', w=.10, sp=2.8), dict(ax='v', at=[44, 70, 97, 123, 146, 2 * LV - 146, 2 * LV - 123, 2 * LV - 97, 2 * LV - 70, 2 * LV - 44], al='x', st='rivet', sp=2.8, r=.34)]
    p = K.part(seed=1, lines=lines, hatches=[dict(ax='xz', c=(-41, 72), s=(8, 6)), dict(ax='xz', c=(174, 70), s=(7, 9)), dict(ax='xz', c=(170, 121), s=(9, 4)), dict(ax='xz', c=(-83, 121), s=(7, 4))]); q = K.part(seed=2, lines=[dict(ax='x', at=(FR[1:] + FR[:-1]) / 2, al='v', st='rivet', sp=2.8, r=.4)])
    shell(K, cab, us, vs, holes, 'skin', p, AX, ipart=q, open_=(), levels=((1, .75, 0, 0), (2, 1.0, 1, 1), ((3, 2), 2.8, 2, 2), (6, 8., 3, 3)))
    # frames all round above the floor, lower stubs of them seen through the belly and door; stringers
    r = K.part(seed=5); v0, v1 = vz(48), vz(48, -1); sh = {}
    for i, x in enumerate(FR):
        if x > 188 or i == 0: continue                         # the first one is the hoop of the doors, see _cone
        bare = any(a < x < b for a, b, *_ in ROOFH[:2]); a, b = v0, v1
        if 98 < x < 156: rib(K, cab, x, vz(108), v1, AX, 2.2, 3.4, 'beam', r, n=11, lod=2, share=sh, sides='tblr' if bare else 'tlr', wob=.4 * bare, seed=i); continue
        rib(K, cab, x, a, b, AX, 2.2, 3.4, 'beam', r, n=13, lod=2, share=sh, sides='tblr' if bare or i in (7, 8, 4, 5) else 'tlr', wob=.4 * bare, seed=i)
    for x in (98.4, 155.8): rib(K, cab, x + (1.4 if x > 100 else -1.4), vz(43), vz(106), AX, 2.8, 3.8, 'beam', r, n=7, lod=2)
    sb = dict(lod=1); sh2 = {}
    for s in (1, -1):
        for k, z in enumerate((84, 114)):
            for a, b in ((-122, 96.5), (157.5, 189)) if s > 0 and z < 106 else ((-122, 189),): strg(K, cab, vz(z, s), a, b, AX, 1.5, 1.7, 'beam', r, n=int((b - a) / 26) + 2, share=sh2, sides='tl', **sb)
        for k, y in enumerate((38.5, 24, 8)):
            gap = {0: (30, 58), 1: (134, 164), 2: None}[k] if s > 0 else {0: (56, 96), 1: (150, 182), 2: (112, 150)}[k]
            for a, b in ((-122, gap[0]), (gap[1], 189)) if gap else ((-122, 189),): strg(K, cab, vy(s * y), a, b, AX, 1.5, 1.7, 'beam', r, n=max(4, int((b - a) / 17)), share=sh2, sides='tblr', **sb)
    # broken stringer ends hanging into the hold
    for x, y, d in ((58, 38.5, 1), (30, 38.5, -1), (164, 24, 1), (134, 24, -1), (150, -24, -1)):
        P = cab(np.array([x + 11. * d, x + 2 * d, x - 5 * d, x - 10 * d]), np.full(4, vy(y - 1.8))); P[:, 2] -= [2.4, 3.4, 7, 15]; K.strap(P, 1.5, 1.4, 'beam', r, atlas='int', lod=0)
    # beams of the engine deck and the gearbox deck
    for s in (-1, 1): L.ibeam(K, (156, s * 15.2, 128.0), (-112, s * 15.2, 128.5), 8.0, 4.0, 'beam', r, t=.7, atlas='int', lod=2)
    for x in (124.4, 82.6, 40.8, -56.8): L.ibeam(K, (x, -34, 126.2), (x, 34, 126.2), 6.0, 3.4, 'beam', r, t=.6, atlas='int', lod=1)
    return r


def _nose(K, r):
    """glazed nose without its glass; posts bent, two of them torn"""
    J = lambda j: float(np.interp(j, np.arange(Hp.NJ), _s[::100])); su = 1.75; rr = np.random.RandomState(6); holes = []; up0, up1, lo0, lo1 = J(7.654), J(13), J(5), J(7)
    for s in (1, -1):
        a = lambda q: q if s > 0 else 180 - q
        for q0, q1, v0, v1, sd in ((4, 22, up0, up1, 1), (24, 50.3, lo0, lo1, 2), (52.3, 88.6, lo0, lo1, 3)): b0, b1 = sorted((a(q0), a(q1))); holes.append(rrect(b0, b1, v0, v1, 3.2, su, k=2, bend=.45, seed=sd + 5 * (s > 0)))
        if s > 0:                                            # the post between windscreen and side pane is gone on the left: its two stumps stay
            v = np.array([[24, up0], [36, up0], [48.8, up0], [50.0, up0 + 5], [52.0, up0 + 9.5], [54.2, up0 + 7], [54, up0], [70, up0], [88.2, up0], [88.6, up0 + 14], [88.4, up0 + 27], [87, up1], [70, up1], [55, up1 - .6], [54.4, up1 - 8], [51.6, up1 - 14], [50.6, up1 - 7], [48.6, up1 - .5], [36, up1], [24.6, up1 - 1], [23.8, up0 + 24], [24.2, up0 + 11]]); holes.append(dict(p=v + rr.normal(0, .25, v.shape), c=rr.normal(0, .8, len(v)), keep=3))
        else:
            for q0, q1, sd in ((24, 50.3, 4), (52.3, 88.6, 5)): b0, b1 = sorted((a(q0), a(q1))); holes.append(rrect(b0, b1, up0, up1, 3.2, su, k=2, bend=.5, seed=sd))
    holes.append(burn(108, 150, J(13.6), J(16.2), 2.2, 41, 4.5, su, curl=1.0)); holes.append(burn(22, 58, J(1.2), J(3.6), 2.6, 42, 4.6, su, curl=1.8))
    us = np.array([0, 2.5, 13, 23.1, 36, 51.3, 64, 77, 90]); us = np.r_[us, 180 - us[-2::-1]]; vs = np.array([0, 18, 31, 43, 57, 66, 76.8, 84.4, 97, 109, 124.3, 131, 142, 155, LV])
    f = lambda a, v: np.where((np.minimum(a, 180 - a) < 1.0)[..., None], np.array([-1.4, 0, 0]) + np.array([0, 0, 84.]) + (nose(a, v) - [0, 0, 84]) * [1, .989, .986], nose(a, v)); C = lambda P: np.array([228., 0, 84])
    p = K.part(seed=6, lines=[dict(ax='v', at=[30, 134], al='u', st='lap', w=.10, sp=2.6), dict(ax='x', at=[206, 226, 246, 270], al='v', st='lap', w=.10, sp=2.6), dict(ax='v', at=[79, 83], al='u', st='rivet', sp=2.6, both=False, r=.34), dict(ax='v', at=[148], al='u', st='rivet', sp=2.6, r=.34)], hatches=[dict(ax='xz', c=(214, 63), s=(8, 8)), dict(ax='xa', c=(222, 13), s=(8, 5), rng=[('z', 128, 140)])]); q = K.part(seed=7)
    shell(K, f, us, vs, holes, 'skin', p, C, th=1.7, ipart=q, su=su, wh=(230, LV), levels=((1, .75, 0, 0), (2, 1.0, 1, 1), (3, 2.6, 2, 2), (6, 6.5, 3, 3)))
    # inner ribs of the nose along the posts, and the shards that stayed in the rubber
    for a, v0, v1 in ((23.1, 57, 135), (51.3, 57, 84), (90, 57, 134), (128.7, 57, 135), (156.9, 57, 135)): v = np.linspace(v0, v1, 9); A = np.full(9, a); P = f(A, v); N = normal(f, A, v, C(P)); K.strap(P - N * 1.6, 1.7, 1.7, 'beam', r, up=-N, sides='tlr', ends=False, atlas='int', lod=1)
    for v in (80.5,): A = np.linspace(4, 176, 19); P = f(A, np.full(19, v)); N = normal(f, A, np.full(19, v), C(P)); K.strap(P - N * 1.6, 2.2, 2.0, 'beam', r, up=-N, sides='tlr', ends=False, atlas='int', lod=1)
    m = K.chart(14, 12, 'shard', 'int'); g = K.part(seed=8)
    for a, v, du, dv, k in ((26.5, up0 - .6, 6, 10, 0), (84, up0 - .6, -7, 12, 2), (72, up1 + .6, 7, -8, 3), (97, up0 - .6, 5, 8, 4), (124, up1 + .6, -6, -11, 5), (134, up0 - .6, 5, 6, 6), (166, up0 - .6, 4, 9, 8), (110, lo0 - .5, 6, 6, 10), (8, up1 + .6, 5, -8, 11), (145, lo0 - 1.6, 6, 8, 12)):
        q = np.array([[a - du * .5, v], [a + du * .6, v], [a + du * .28, v + dv * .55], [a - du * .15, v + dv], [a - du * .42, v + dv * .4]]); P = f(q[:, 0], q[:, 1]); N = normal(f, q[:, 0], q[:, 1], C(P)); T = np.array([[0, 0], [1, 0], [.75, .55], [.35, 1], [.05, .4]])
        for o in (1, -1): F_ = np.array([(0, 1, 2), (0, 2, 3), (0, 3, 4)]); K.raw(P - N * (.8 - .08 * o), F_, T, 'shard', g, None, chart=m, out=N.mean(0) * o, lod=1)


def _cone(K, r):
    """clamshell doors, tapering to the joint of the boom, torn right round there; the left door has sprung out of its frame"""
    holes = [circ(-160, vz(97, 1) * 1.0, 7.4, keep=2), circ(-160, vz(97, -1), 7.4, keep=2), burn(-186, -142, vy(40), vy(12), 3.2, 51, 5.0, curl=1.6), burn(-216, -190, vz(74, -1), vz(66, -1) + 26, 2.4, 52, 4.4, curl=1.4)]
    n = 32; v = np.linspace(-4, 2 * LV + 4, n); rr = np.random.RandomState(53); z = 5.0 * fbm(v * .05, 0 * v, 0 * v, 3, seed=54) + 2.2 * rr.normal(0, 1, n) - 7 * (rr.rand(n) < .15); e = -233 + z + 13 * _g(v, LV, 60)          # torn edge: farther forward on top, where the skin parted
    holes.append(dict(p=np.vstack([np.stack([e, v], 1), [(-262, 2 * LV + 4), (-262, -4)]]), c=np.r_[rr.normal(0, 1.5, n), 0, 0], keep=4))
    us = np.array([-244, -234, -222, -208, -194, -180, -165, -151, -137, -123.0, -117]); vs = np.r_[0, 22, 45, 66, 88, 107, 124, 145, LV]; vs = np.r_[vs, 2 * LV - vs[-2::-1]]
    F = lambda x, v: (tail(np.minimum(x, -123), v) - [0, 0, 84]) * np.stack([1 + 0 * v, 1 - .035 * (x > -122.9), 1 - .035 * (x > -122.9)], -1) + np.stack([np.maximum(x + 123, 0), 0 * v, 84 + 0 * v], -1) + np.stack([0 * v, 0 * v + 3.4 * sstep(-128, -170, x) * np.where((v > 6) & (v < 120), 1, 0) * sstep(6, 26, v) * sstep(124, 96, v), 0 * v], -1)
    p = K.part(seed=9, lines=[dict(ax='x', at=[-124.2], al='v', st='gap', w=.16, sp=2.6), dict(ax='y', at=[0], al='x', st='gap', w=.24, sp=2.8, rng=[('x', -226, -124), ('z', 0, 100)], cell=False), dict(ax='x', at=[-145, -166, -187, -207], al='v', st='rivet', sp=2.6, r=.34), dict(ax='v', at=np.array([60, 88, 120, 2 * LV - 120, 2 * LV - 88, 2 * LV - 60]) * 270 / 2 / LV, al='x', st='rivet', sp=2.8, r=.34)], hatches=[dict(ax='xz', c=(-181, 80), s=(13, 16), r=4)]); q = K.part(seed=10)
    h = np.r_[0, 34, 55, 88, 117.5, 137]; shell(K, F, us, vs, holes, 'skin', p, CONE, ipart=q, wh=(127, 270), open_=('u0',), levels=((1, .75, 0, 0), ((2, 1), 1.0, 1, 1), ((3, 2), 2.8, 2, 2), (6, 8., 3, 3)), far=(F, np.r_[h, LV, 2 * LV - h[::-1]]))
    for x in (-126.6, -145, -166, -187, -207, -226): rib(K, F, x, vz(48) if x > -190 else 16, 2 * LV - (vz(48) if x > -190 else 16), CONE, 2.0 if x > -124 else 1.7, 3.0, 'beam', r, n=12, lod=1, sides='tblr' if -190 < x < -140 else 'tlr')
    for v in (88, 130): [strg(K, F, a, -124, -224, CONE, 1.4, 1.5, 'beam', r, n=8, lod=1, sides='tblr' if v > 110 else 'tlr') for a in (v, 2 * LV - v)]


def _boom(K):
    """tail boom, fin, stabiliser, bumper: the part the fire did not reach"""
    m0 = K.mark(); rr = np.random.RandomState(61); n = 30; v = np.linspace(-4, 2 * LV + 4, n); e = -232 + 3.4 * fbm(v * .06, 0 * v, 0 * v + 5, 3, seed=62) + 2.0 * rr.normal(0, 1, n) - 17 * _g(v, LV, 60)
    holes = [dict(p=np.vstack([np.stack([e, v], 1), [(-214, 2 * LV + 4), (-214, -4)]]), c=np.r_[rr.normal(0, 1.2, n) - 1.0, 0, 0], keep=4, til=2), burn(-298, -286, vz(100, 1), vz(108, 1), 1.0, 63, 2.6, keep=0, curl=.6)]
    us = np.array([-536, -522, -508, -490, -478, -464, -430, -396, -366, -355, -344, -312, -284, -266, -254, -244, -234, -224.0]); vs = np.r_[0, 21, 45, 71, 97, 122, 146, LV]; vs = np.r_[vs, 2 * LV - vs[-2::-1]]
    bl = [-262, -300, -340, -380, -420, -460, -497]; md = [(a + b) / 2 for a, b in zip(bl[:-1], bl[1:])]; p = K.part(seed=11, boom=1, lines=[dict(ax='x', at=bl, al='z', st='lap', w=.10, sp=2.2, off=(.9, 2.0)), dict(ax='x', at=md, al='z', st='rivet', sp=2.4, r=.34), dict(ax='v', at=np.array([45, 75, 2 * LV - 75, 2 * LV - 45]) * 80 / LV, al='x', st='lap', w=.10, sp=2.8)], hatches=[dict(ax='xz', c=(-320, 116), s=(9, 6)), dict(ax='xz', c=(-455, 125), s=(8, 5))], bands=((-446, 1.6), (-440, 1.6)))
    shell(K, tail, us, vs, holes, 'skin', p, CONE, th=1.3, ipart=K.part(seed=12), wh=(312, 160), idens=.5, open_=('u1',), levels=((1, .75, 0, 0), ((2, 1), 1.0, 1, 1), ((3, 2), 2.8, 2, 2), ((6, 2), 8., 3, 3)), crease=75, far=(lambda x, v: (tail(x, v) - [0, 0, 110]) * np.stack([1 + 0 * v, *2 * (1 - .22 * sstep(-250, -224, x),)], -1) + [0, 0, 110], vs[::2]))          # (far off the boom starts inside the cone)
    q = K.part(seed=13, boom=1)
    for x in (-262, -284): rib(K, tail, x, 6, 2 * LV - 6, CONE, 1.5, 2.6, 'beam', q, n=15, off=1.4, lod=1)
    for v_ in (52, 120): [strg(K, tail, a, -250, -330, CONE, 1.3, 1.4, 'beam', q, off=1.4, n=6, lod=0) for a in (v_, 2 * LV - v_)]
    K.tube([(-236, 1, 116), (-262, 0, 126), (-300, 0, 127), (-330, 0, 127.5)], 1.7, 'steel', q, sides=8, lod=1, atlas='int'); lath(K, [(1.7, -1.6), (3.0, -1.4), (3.0, 1.4), (1.7, 1.6)], 'steel', q, (-264, 0, 126.2), (1, 0, 0), 10, lod=0, atlas='int')            # tail drive shaft, broken at its coupling
    # fin, as on the flyable machine
    A = L.airfoil(6, .5); A = np.concatenate([A[:1] * [1, 0], A[1:-1], A[:1] * [1, 0]]); se = [(117.5, -484, -522, 9.0), (122, -472, -534, 16.0), (128, -464, -543, 20.5), (134, -457, -549, 19.0), (140.0, -461, -552.6, 15.2), (144.5, -479, -555, 12.6), (150, -495, -557.4, 10.4), (160, -511, -561.0, 8.6), (172, -526, -564.2, 7.2), (184, -539.5, -565.8, 5.8), (190.5, -547.5, -565.2, 4.4), (193.5, -554, -562.5, .8)]; P = np.zeros((len(A), len(se), 3))
    for j, (z, le, te, w) in enumerate(se): P[:, j] = np.stack([le + (te - le) * A[:, 0], A[:, 1] / np.abs(A[:, 1]).max() * w / 2 * 1.3 + 4.0 * sstep(150, 194, z) ** 1.5, np.full(len(A), z)], 1)
    fp = K.part(seed=14, boom=1, lines=[dict(ax='z', at=[140, 152, 164, 176, 186], al='x', st='lap', w=.10, sp=2.4), dict(ax='z', at=[146, 158, 170, 181], al='x', st='rivet', sp=2.4, r=.34)], hatches=[dict(ax='xz', c=(-512, 141), s=(6.5, 4.5)), dict(ax='xz', c=(-543, 176), s=(6, 5))], top=1); K.grid(P, 'skin', fp, out=('a', (-515, 0, 122), (-556, 0, 190)), hard_j=(9, 10)); K.fan(P[:, 0], P[:-1, 0].mean(0), 'skin', fp, (0, 0, -1), lod=1)
    # stabiliser: the left half is folded down where it hit, the right one bent up at its tip
    A = L.airfoil(6, .5); st = [(6, -424, -461, 5.6), (24, -424.7, -460.6, 5.0), (33, -425, -460.4, 4.8), (40, -425.4, -460.2, 4.6), (58, -426.6, -459.4, 4.0), (63.8, -429, -458.4, 2.8), (65.7, -434, -456, .5)]
    for s in (1, -1):
        sp = K.part(seed=15, boom=1, lines=[dict(ax='a', at=[20, 48, 61], al='x', st='lap', w=.10, sp=2.4), dict(ax='x', at=[-452, -434], al='y', st='rivet', sp=2.8, r=.34), dict(ax='x', at=[-453.5], al='y', st='gap', w=.18, sp=0)]); P = np.zeros((len(A), 7, 3))
        for j, (y, le, te, w) in enumerate(st): dz = (-.62 * np.maximum(y - 29, 0) if s > 0 else .10 * np.maximum(y - 36, 0) ** 1.3); P[:, j] = np.stack([le + (te - le) * A[:, 0], np.full(len(A), s * (y - .16 * np.maximum(y - 29, 0) * (s > 0))), 125.6 + dz + A[:, 1] / np.abs(A[:, 1]).max() * w / 2 + (y == 33) * 1.2 * np.sin(A[:, 0] * 9)], 1)
        K.grid(P, 'skin', sp, out=('a', (-440, 0, 125.6), (-440, s * 1, 125.6 - (.4 if s > 0 else 0))), crease=44)
    # tail gearbox and rotor: one blade folded round, one snapped short
    g = K.part(seed=16); h = np.array([-541.2, 3.0, 160.72]); t = np.linspace(0, 2 * np.pi, 15); Y = lambda q, y, k=1.0: np.stack([h[0] + 1.5 + q * k * np.cos(t), np.full(15, y), h[2] + q * np.sin(t)], 1)
    for s, d in ((1, (1.2, 5.6, 6.6)), (-1, (1.2, 5.2, 6.0))): P = np.stack([Y(12.5, h[1] + s * d[0], 1.35), Y(9.6, h[1] * .4 + s * d[1], 1.3), Y(7.2, h[1] * .4 + s * d[2], 1.2), np.tile([h[0] + 1.5, h[1] * .4 + s * (d[2] + .1), h[2]], (15, 1))], 1); P[-1] = P[0]; K.grid(P, 'skin', fp, out=(0, s, 0), lod=2)
    h = np.array([-541.2, 0, 160.72]); lath(K, [(6.4, 6.0), (6.4, 7.2), (5.5, 7.4), (5.2, 9.8), (2.7, 11.1), (2.7, 14.4), (0, 14.4)], 'steel', g, h, (0, 1, 0), 13, lod=2, atlas='int'); lath(K, [(0, 12.6), (4.4, 12.8), (4.8, 14), (4.8, 18.2), (3.2, 19.4), (2.0, 21.6), (0, 21.8)], 'steel', g, h, (0, 1, 0), 12, lod=2, atlas='int')
    tp = K.part(seed=17, blade=1, boom=1); d0 = np.array([.72, 0, -.69]); d0 /= np.linalg.norm(d0); ld = np.array([.69, 0, .72]); hh = h + [0, 16, 0]; u = np.linspace(0, 1, 9)
    lath(K, [(2.4, 3.6), (2.6, 5), (2.6, 11), (3.2, 11.6), (3.2, 13.4), (1.6, 14)], 'steel', g, hh, d0, 9, lod=1, atlas='int'); lath(K, [(2.4, 3.6), (2.6, 5), (2.6, 11), (3.2, 11.6), (3.2, 13.4), (1.6, 14)], 'steel', g, hh, -d0, 9, lod=1, atlas='int')
    C = hh + d0 * (12 + 56 * u[:, None] - 9 * u[:, None] ** 3) + np.array([0, 1., 0]) * (26 * sstep(.35, 1, u) ** 1.3)[:, None]; blade(K, C, np.tile(ld, (9, 1)) + np.array([0, .5, 0]) * u[:, None], tp, 'tblade', chord=10.6, t=.12, m=5, seed=5, lod=2); C = hh - d0 * (12 + 17 * u[:5, None] * 2) + np.array([0, -2.0, 0]) * u[:5, None]; blade(K, C, np.tile(ld, (5, 1)), tp, 'tblade', chord=10.6, t=.12, m=5, jag=(0, 6), seed=6, lod=2)
    # bumper with its strut pushed up through the skin, doppler box half torn off, aerial posts, their wire hanging
    K.tube([(-496, 0, 117), (-524, 0, 99), (-533, 0, 95.6)], [1.6, 1.3, 1.2], 'gearp', g, sides=8, lod=1, atlas='int'); K.tube([(-514, 0, 121), (-523.5, 0, 99.6)], .9, 'steel', g, sides=6, lod=1, atlas='int'); K.box((-538, -2.4, 93.6), (-526, 2.4, 95.2), 'steel', g, bev=.4, lod=1, atlas='int')
    d = K.part(seed=18, boom=1); m1 = K.mark(); K.box((-20, -9, -10.5), (20, 9, 0), 'skin', d, bev=1.4, lod=2); K.xform(m1, geo.rot('y', -7) @ geo.rot('x', 9), (-302, 1, 101.5))
    top = lambda x: float(curve(Hp.TAIL, np.array([float(x)]))[0][2]); z = top(-462); K.tube([(-462, 0, z - .4), (-463, .6, z + 6), (-460, 2.4, z + 11.6)], [.75, .6, .5], 'steel', g, sides=6, lod=1, atlas='int')
    cable(K, (-535.4, 3.4, 180), (-460, 2.4, z + 11.6), .2, 'black', g, sagz=9, n=7, sides=4, lod=0, atlas='int', caps=False); K.tube([(-460, 2.4, z + 11.6), (-448, 6, z + 3), (-436, 14, top(-440) - 6), (-424, 17.6, 112), (-410, 17, 98)], .2, 'black', g, sides=4, lod=0, atlas='int', caps=False)
    # what was painted on it: the plain star of the flyable machine, scorched
    def patch(s):
        def f(x, z, up): k = curve(Hp.TAIL, np.array([x]))[0]; h = (z - k[3]) / ((k[2] - k[3]) if z > k[3] else (k[3] - k[1])); return (x, k[0] * np.sqrt(max(1 - h * h, 0)) + up, z)
        ch = q = None
        for lod, up, nx, nz in ((0, .45, 4, 7), (1, .9, 3, 5), (2, 1.4, 2, 5)):          # the facets of the far skins stand out further
            P = np.array([[f(x, z, up) for z in np.linspace(112, 130, nz)] for x in np.linspace(-391, -373, nx)]) * [1, s, 1]; q = q if q is not None else K.part(seed=19, decal_o=np.array([-373. if s > 0 else -391., P[0, 0, 1], 112]), decal_u=np.array([-1. if s > 0 else 1., 0, 0]), decal_v=np.array([0, 0, 1.]), decal_s=np.array([18., 18.]))
            ch = K.grid(P, 'decal', q, out=(0, s, 0), atlas='decal', decal='star', lod=lod, minlod=lod, wh=(18, 18), chart=ch, hard_i=range(nx) if lod else (), hard_j=range(nz) if lod else ())['chart']
    for s in (1, -1): patch(s)
    return m0


# ---------------------------------------------------------------- fixed to the airframe, but too stiff to bend with it
def seat(c, b=40.0, fn=lie):
    """rigid motion (R, t) of a thing mounted round the point c of the intact machine"""
    c = np.asarray(c, float); D = np.vstack([np.eye(3), -np.eye(3)]) * [b, b * .5, b * .35]; A = c + D; B = fn(A); m = B.mean(0); U, _, Vt = np.linalg.svd((A - c).T @ (B - m)); R = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T; return R, m - R @ c


def put(K, m, c, b=40.0, R=None, d=(0, 0, 0)):
    """items since m go where the crash took the point c; R: turned about c first, d: then shifted"""
    K.rest(); Q, t = seat(c, b); R = np.eye(3) if R is None else R; c = np.asarray(c, float); W = Q @ R; K.xform(m, W, Q @ (c - R @ c) + t + np.asarray(d, float)); return W, lambda P: (np.asarray(P, float) @ W.T) + Q @ (c - R @ c) + t + np.asarray(d, float)


def _engine(K, s, e):
    """TV2 turboshaft: intake casing with the accessory box on top, ten-stage compressor with its vane rings, combustor, turbines"""
    o = (0, s * NO[1], NO[2]); I = dict(atlas='int'); A = lambda pr, mat, **k: lath(K, pr, mat, e, o, (1, 0, 0), **{**dict(sides=11, lod=2), **I, **k})
    A([(10.4, 41), (11.0, 43), (9.8, 45), (9.6, 52), (10.9, 53), (10.0, 55), (10.0, 64), (11.1, 65.2), (10.3, 67), (10.3, 81), (9.6, 84), (10.5, 85.6), (8.6, 87.6), (7.0, 91)], 'steelr'); A([(7.0, 91), (7.1, 124), (8.8, 124.6), (8.8, 126.6), (8.0, 127)], 'steel'); A([(8.0, 127), (9.4, 129), (9.6, 136), (8.4, 137), (8.2, 133), (0, 132.4)], 'mago'); A([(3.6, 132), (3.3, 135.6), (2.0, 138), (0, 138.8)], 'mago', sides=10, lod=1)
    for a in range(4): t = np.radians(45 + 90 * a); d = np.array([0, np.cos(t), np.sin(t)]); K.strap([np.array(o) + [134.4, 0, 0] + d * 3, np.array(o) + [134.4, 0, 0] + d * 8.4], 2.6, .8, 'mago', e, up=np.cross([1., 0, 0], d), lod=0, ends=False, **I)
    for x in (97, 105, 122): A([(6.9, x - .9), (7.9, x), (6.9, x + .9)], 'steel', sides=10, lod=0)
    m = K.mark(); K.box((-1.7, 7.0, -.6), (1.7, 9.0, .6), 'steel', e, lod=0, skip='-y-x', **I); K.inst(m, [(geo.rot('x', 51.4 * k + 25 * q), (x, o[1], o[2])) for q, x in enumerate((110, 116)) for k in range(7)])
    lath(K, [(11.0, 76.8), (11.9, 77.8), (11.0, 78.8)], 'steel', e, o, (1, 0, 0), 11, lod=0, **I); m = K.mark(); K.tube([(77.8, 9.8, 0), (77.8, 13.0, 0)], [1.1, .7], 'steel', e, sides=4, lod=0, **I); K.inst(m, [(geo.rot('x', 51.4 * k + 10), (0, o[1], o[2])) for k in range(7)])
    K.box((117, o[1] - 5.6, o[2] + 7.4), (134, o[1] + 5.6, o[2] + 14.6), 'mago', e, bev=1.1, lod=2, **I); q = np.array(o); K.tube([q + [117, -2, 11], q + [110, -2, 11]], 3.2, 'steel', e, sides=9, lod=1, **I); K.tube([q + [117, 3.2, 11.5], q + [112, 3.2, 11.5]], 2.2, 'steel', e, sides=8, lod=0, **I); K.tube([q + [127, 0, 14], q + [127, 0, 17.6]], 2.4, 'steel', e, sides=8, lod=0, **I)
    K.box((104, o[1] - 4, o[2] - 13), (120, o[1] + 5, o[2] - 7), 'steel', e, lod=1, **I)
    for y0, z0, y1, z1, r in ((-5, 9, -8.6, 6.4, .75), (5.4, 8.6, 9.6, 5.6, .6), (8.4, -5, 10.8, -2.4, .8)): K.tube([q + [116, y0, z0], q + [106, y0 * 1.02, z0 * 1.02], q + [92, y1 * .94, z1 * .98], q + [84, y1 * 1.08, z1 * 1.1], q + [66, y1 * 1.1, z1 * 1.12], q + [60, y1 * .98, z1]], r, 'steel', e, sides=5, lod=0, caps=False, **I)
    for x in (88, 126):
        for a in (-1, 1): K.tube([q + [x, a * 7.0, -5], (x - 3, q[1] + a * 11.6, 134)], 1.1, 'steel', e, sides=6, lod=1, caps=False, **I)


def _pipe(K, s, x):
    """jet pipe out of the engine's back to the side"""
    C = np.array([(40, 15.2, 147), (30, 18, 147), (17, 32, 147), (8.4, 40.6, 146.5), (1.4, 46, 146)], float); ds = np.array([(-1., .12, 0), (-.80, .60, 0), (-.68, .73, -.03), (-.75, .66, -.05), (-.79, .61, -.06)]); t = np.linspace(0, 2 * np.pi, 15); R = []; e2 = np.array([0, 0, 1.])
    for i, r in ((0, 10.2), (1, 9.2), (2, 8.7), (3, 8.7), (4, 9.2), (4, 8.5), (2, 7.9)): d = ds[i] / np.linalg.norm(ds[i]); a = np.cross(d, e2); a /= np.linalg.norm(a); b = np.cross(a, d); q = C[i] + r * (np.cos(t)[:, None] * a + np.sin(t)[:, None] * b) * (1 + .05 * np.sin(2 * t + i)[:, None] * (i > 1)); q[-1] = q[0]; R.append(q)
    P = np.stack(R, 1) * [1, s, 1]; C, ds = C * [1, s, 1], ds * [1, s, 1]; K.grid(P[:, :5], 'steelr', x, out=('a', C[2], C[4]), crease=50, atlas='int'); it = K.grid(P[:, 4:], 'sootp', x, out=('a', C[2], C[4]), crease=50, lod=2, atlas='int'); K.fan(P[:, 6], C[2], 'sootp', x, ds[3], lod=2, atlas='int')
    q = it['P']; n = np.cross(q[1, 1] - q[0, 1], q[0, 2] - q[0, 1]); it['flip'] = bool(n @ (q[0, 1] - (C[2] + C[4]) / 2) > 0)


def _gearbox(K):
    g = K.part(seed=40); I = dict(atlas='int'); c = (-30.0, 0, 0); lath(K, [(13, 128.5), (17.6, 133), (18.0, 139), (20, 139.6), (20, 142), (18, 142.6), (17, 149), (13.6, 154), (9.4, 158), (8.6, 162.5), (6, 164.4)], 'mago', g, c, (0, 0, 1), 13, lod=3, **I)
    m = K.mark(); K.strap([(17.2, 0, 142.4), (17.0, 0, 149), (13.4, 0, 154), (9.0, 0, 158.4)], 1.0, 1.5, 'mago', g, up=(1, 0, .3), lod=0, ends=False, sides='tlr', **I); K.inst(m, [(geo.rot('z', 45 * k), c) for k in range(8)]); 
    for s in (-1, 1):
        for x, y in ((-62, 12), (-52, 25), (-8, 25), (4, 12)): K.tube([(-30 + (x + 30) * .5, s * y * .62, 147), (x, s * y, 131)], 1.5, 'steel', g, sides=5, lod=1, caps=False, **I); K.box((x - 3.6, s * y - 3, 129.5), (x + 3.6, s * y + 3, 132.6), 'steel', g, lod=0, skip='-z', **I) if abs(x + 30) > 24 else None
        lath(K, [(3.0, -2), (6.2, -1), (6.4, 6), (5.0, 8), (3.0, 9), (3.0, 21), (4.6, 21.4), (4.6, 23.4), (0, 23.6)], 'steel', g, (-17, s * 9.0, 144.5), (.99, s * .13, .05), 8, lod=1, **I)
    lath(K, [(4.6, 0), (4.6, 9), (3.2, 10), (0, 10.2)], 'steel', g, (-41, 6, 138), (-1, .5, 0), 9, lod=1, **I); K.box((-58, -9, 131), (-46, -1, 142), 'mago', g, bev=1, lod=1, **I)
    # cooling fan in its ring, two coolers with it
    f = np.array([15., 0, 153.]); ax = np.array([.97, 0, .22]); ax /= np.linalg.norm(ax); lath(K, [(11.5, -3.4), (12.4, -3.4), (12.4, 3.2), (13.2, 3.8), (11.6, 4.2), (11.5, -3.4)], 'cowl', g, f, ax, 14, lod=2, **I); it = K.items[-1]; lath(K, [(0, 5.4), (2.6, 4.6), (3.8, 2), (3.8, -3), (0, -3.2)], 'steel', g, f, -ax, 10, lod=1, **I); it['P'][-1] = it['P'][0]
    m = K.mark(); u = np.linspace(0, 1, 3); K.sheet(np.stack([np.stack([-1.6 + 3.2 * v + 0 * u, np.sin((v - .5) * (1.0 - .5 * u)) * 5, 2.9 + 8.3 * u], 1) for v in (0, 1)]), 'steel', g, th=.35, edge=False, lod=0, **I); B = np.stack([ax, [0, 1., 0], np.cross(ax, [0, 1., 0])], 1); K.inst(m, [(B @ geo.rot('x', 40 * k), f) for k in range(9) if k not in (2,)])
    for s in (-1, 1): K.box((9 - 7 * s, s * 13, 133.6), (18 - 7 * s, s * 24, 146), 'mago' if s > 0 else 'steel', g, lod=1, **I)
    return g


def _cowling(K):
    """what is left of the cowling: hump with its front gone, left nacelle open from above, the right one a tray"""
    c = lambda P: np.stack([P[..., 0], 0 * P[..., 0], 0 * P[..., 0] + 134.], -1); w = 50.0
    H = [burn(-1, 79, -.90, -.10, .045, 71, .09, su=.022, r=.3, curl=2.2), burn(26, 79, -.06, .80, .05, 72, .10, su=.022, r=.3, curl=2.2), burn(-74, -14, .10, .66, .05, 73, .09, su=.018, r=.4, curl=2.2), burn(-52, -14, -.62, -.16, .035, 74, .08, su=.018, r=.45, curl=1.8)]
    p = K.part(seed=41, lines=[dict(ax='x', at=[-92, -60, -26, 30, 56], al='v', st='gap', w=.14), dict(ax='x', at=[-76, -45], al='v', st='rivet', r=.34)], hatches=[dict(ax='xz', c=(-43, 144), s=(11, 6)), dict(ax='xz', c=(-75, 143), s=(9, 5.5))])
    us = np.array([-120, -116, -106, -92, -76, -58, -40, -22, -4, 14, 32, 50, 60, 68.0]); vs = np.array([-1, -.86, -.72, -.55, -.38, -.19, 0, .19, .38, .55, .72, .86, 1]); kw = dict(ipart=K.part(seed=42), idens=.55); shell(K, lambda x, t: hump(x, t / w), us, vs * w, [dict(h, p=h['p'] * [1, w]) for h in H], 'cowl', p, c, th=.9, wh=(190, 84), **kw)
    for s in (1, -1):
        n = K.part(seed=43 + s, lines=[dict(ax='x', at=[82, 108, 131, 143], al='v', st='gap', w=.13, sp=2.4), dict(ax='x', at=[95, 120], al='v', st='rivet', r=.34)], hatches=[dict(ax='xz', c=(120, 148), s=(8, 5), rng=[('a', 15, 40)])]); f = nac(s); q = .235
        g = lambda x, a, f=f: f(x, a / q); C = lambda P, s=s: np.stack([P[..., 0], 0 * P[..., 0] + s * NO[1], 0 * P[..., 0] + NO[2]], -1)
        ho = [burn(56, 113, -78 * q, 146 * q, 2.6, 75, 5, r=.3, curl=1.8), burn(120, 131, 30 * q, 78 * q, 1.2, 76, 3, curl=1.0, keep=1)] if s > 0 else [burn(56, 118, -140 * q, 118 * q, 2.8, 77, 5, r=.3, curl=2.0), burn(111, 136, -30 * q, 96 * q, 2.0, 78, 4, curl=1.6)]
        shell(K, g, np.array([62, 72, 82, 92, 102, 112, 120, 128, 136, 142, 148.2]), np.linspace(-180, 180, 17) * q, ho, 'cowl', n, C, th=.8, wh=(86, 84), ipart=n, idens=.55)
        o = NO * [1, s, 1]; lath(K, [(11.0, 102.2), (10.6, 103.6), (9.9, 104), (9.2, 102.4), (9.0, 96)], 'steelr', n, o, (1, 0, 0), 18, lod=3, atlas='int')
    # bed between the roof and the left nacelle; on the right only its formers
    ph = np.radians([3, 3, 3, 20, 44, 68, 92, 122]); xt = np.array([58, 100, 128, 136, 139.5, 140.5, 140.5, 140]); r = np.array([13.3, 13.3, 13.0, 12.4, 12.1, 12.0, 12.0, 12.0]); top = np.vstack([np.stack([xt, 15.2 + r * np.cos(ph), 147 - r * np.sin(ph)], 1), [(138.5, 2.8, 140), (138.5, 0, 140.6)]]); bot = np.array([(58, 34.8), (100, 34.8), (130, 34.8), (142, 33.4), (150, 28.6), (153.6, 21.5), (154.4, 14.5), (152.8, 8), (150.6, 3), (150, 0)]); bot = np.column_stack([bot, Hp.roof_z(bot[:, 1]) - .25])
    P = np.stack([np.column_stack([lerp(top[:, :2], bot[:, :2], f ** 1.8), lerp(top[:, 2], bot[:, 2], f)]) for f in (0, .4, .72, 1)], 1); x = np.array([0, .33, .66, 1, 1.5, 2, 3, 4, 5, 6, 7, 8, 9]); P = np.stack([np.stack([np.interp(x, np.arange(10), P[:, j, k]) for k in range(3)], 1) for j in range(4)], 1); rr = np.random.RandomState(45); b = K.part(seed=45, lines=[dict(ax='x', at=[82, 108, 131], al='v', st='lap', w=.1, sp=2.6)]); P[0, 1:3] += [4, 0, -2]; P[:3, 0, 2] -= [9, 5, 2]
    K.sheet(P, 'cowl', b, th=.7, out=('c', (100, 8, 125)), lod=3, crease=40)
    for x in (66, 92, 118):
        for s in (1, -1): t = np.radians(np.linspace(96, 180, 4) if s > 0 else np.linspace(70, 200, 6)); q = np.stack([np.full(len(t), x), s * (NO[1] + (11.0 if s > 0 else 13.0) * np.sin(t)), NO[2] + (11.0 if s > 0 else 13.0) * np.cos(t)], 1); K.strap(q, 1.8, 1.4, 'beam', b, up=q - [x, s * NO[1], NO[2]], sides='tblr', ends=False, atlas='int', lod=1)
        K.strap([(x + .8, -28.4, 146), (x + .8, -31, 136), (x + .8, -34, 127.5)], 1.8, 1.4, 'beam', b, up=(0, -1, .4), sides='tblr', ends=False, atlas='int', lod=0)


def _tank(s):
    x0, x1 = (-118., 31.) if s > 0 else (-118., 78.); pw = .8
    def f(x, t):
        x, t = np.broadcast_arrays(np.asarray(x, float), np.asarray(t, float)); d = np.clip(np.minimum(x - x0, x1 - x) / 13, .0004, 1); k = np.sqrt(1 - (1 - d) ** 2); a = t / 32.0; z = 65 + 19.5 * k * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** pw; y = 49.0 + 9.4 * k * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** pw; return np.stack([x, s * np.maximum(y, Hp.side_y(z) - .5), z], -1)
    return f, x0, x1


def _tstrap(K, g, us, vs, m0, x, v0, v1, C, p, tip=()):
    """strap round a tank from v0 to v1, laid on the facets that each LOD really draws, so that no part of it dips under the skin (they bend after
    the crash as well: item['lay'] is what lay_straps() still has to move the strap by);
    tip: (dv, height, width) of the points of a torn end in front of v0"""
    sh = {}; t = np.unique(np.r_[np.linspace(v0, v1, 25), vs[(vs > min(v0, v1)) & (vs < max(v0, v1))]]); t = t if v1 > v0 else t[::-1]; c = [i for i in K.items[m0:] if K.charts[i['chart']]['mat'] == 'tank']
    for lod in (0, 1):
        it = next(i for i in c if i['minlod'] <= lod <= i['lod']); A, B, D = (it['T'][it['F'][:, k]] for k in range(3)); d = (B[:, 0] - A[:, 0]) * (D[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (D[:, 0] - A[:, 0])
        Vd = lie(it['V'])
        def on(x_, v):
            q = np.stack([(x_ - us[0]) / (us[-1] - us[0]) + 0 * v, (v - vs[0]) / (vs[-1] - vs[0])], 1)[:, None]; b = ((q[..., 0] - A[:, 0]) * (D[:, 1] - A[:, 1]) - (q[..., 1] - A[:, 1]) * (D[:, 0] - A[:, 0])) / d; c_ = ((B[:, 0] - A[:, 0]) * (q[..., 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (q[..., 0] - A[:, 0])) / d
            w = np.stack([1 - b - c_, b, c_], -1); k = w.min(-1).argmax(1); w = w[np.arange(len(v)), k]; on_ = w.min(1)[:, None] > -1e-3; G = g(x_ + 0 * v, v); return [np.where(on_, (V[it['F'][k]] * w[..., None]).sum(1), G_) for V, G_ in ((it['V'], G), (Vd, lie(G)))]
        (P, Pd), (P_, Pd_) = on(x - 1.15, t), on(x + 1.15, t); i = L._dp(np.stack([P, P_, Pd, Pd_], 1), .12 if lod == 0 else .5); X = np.full(len(i), x); q = (P + P_)[i] / 2; lay = (Pd + Pd_)[i] / 2 - lie(q); N = normal(g, X, t[i], C(q)); w = np.full(len(i), 2.3); q = q - .15 * N
        if tip: a = np.array(tip); X = np.full(len(a), x); v = v0 + a[:, 0]; Pt = g(X, v); Nt = normal(g, X, v, C(Pt)); q, N, w = np.vstack([(Pt + Nt * a[:, 1:2])[::-1], q]), np.vstack([Nt[::-1], N]), np.r_[a[::-1, 2], w]; lay = np.vstack([np.repeat(lay[:1], len(a), 0), lay])
        k = K.mark(); K.strap(q, w, .75, 'beam', p, up=N, sides='tlr', ends=False, lod=lod, minlod=lod, atlas='int', share=sh)
        for i in K.items[k:]: i['hard_i'] = range(len(q)); i['lay'] = lay


def lay_straps(K):
    for i in K.items:
        if 'lay' in i: i['P'] = i['P'] + i['lay'][:, None]


def _tanks(K):
    """left tank blown open from inside, its skin turned back like petals; the right one scorched and dented"""
    for s in (1, -1):
        f, x0, x1 = _tank(s); e = np.array([0, .10, .30, .60, 1.0]) * 13; us = np.r_[x0 + e, np.linspace(x0 + 13, x1 - 13, 8 if s > 0 else 7)[1:-1], (x1 - e)[::-1]]; vs = np.linspace(-.72 * np.pi, .72 * np.pi, 13) * 32.0; C = lambda P, s=s: np.stack([P[..., 0].clip(x0 + 8, x1 - 8), 0 * P[..., 0] + s * 47., 0 * P[..., 0] + 65], -1); m0 = K.mark(); p = K.part(seed=50 + s, tank=1, lines=[dict(ax='x', at=[x0 + 13, x1 - 13], al='v', st='lap', w=.14, sp=2.2, off=(.7,)), dict(ax='x', at=[x0 + 13 + (x1 - x0 - 26) * k for k in (.33, .67)], al='v', st='lap', sp=0)])
        def g(x, t, f=f, s=s): P = f(x, t); d = 7 * _g(P[..., 0], 30, 16) * _g(P[..., 2], 70, 12) + 4 * _g(P[..., 0], -60, 20) * _g(P[..., 2], 82, 9) if s < 0 else 0; P = P.copy(); P[..., 1] -= s * d; return P
        if s > 0:
            h = burn(-82, -14, -16, 34, 5.0, 81, 5.6, r=.42, tongues=.34, curl=1.0); rr = np.random.RandomState(83); h['c'] = 3.0 + 2.6 * np.abs(rr.normal(0, 1, len(h['c']))) + np.maximum(-h['c'], 0) * 1.5
            shell(K, g, us, vs, [h, burn(6, 19, -4, 12, 1.2, 82, 3, curl=1.6, keep=1)], 'tank', p, C, th=.9, ipart=p, wh=(150, 118), idens=.6)
        else: shell(K, g, us, vs, [], 'tank', p, C, inner=None, wh=(196, 118))
        for x in ((x0 + 22, x1 - 22) if s > 0 else (x0 + 27, (x0 + x1) / 2, x1 - 27)):
            e_ = .70 * np.pi * 32.0
            if s > 0 and x > 0: _tstrap(K, g, us, vs, m0, x, 15.0, e_, C, p, ((-3.6, 2.0, 2.2), (-7.4, 5.4, 1.0))); _tstrap(K, g, us, vs, m0, x, -7.0, -e_, C, p, ((3.4, 2.2, 1.9), (5.4, 4.4, .8)))          # snapped where the small hole blew out
            else: _tstrap(K, g, us, vs, m0, x, -e_, e_, C, p)
    # its flap of skin hanging down in front
    f = _tank(1)[0]; u, v = np.meshgrid(np.linspace(-66, -30, 5), np.linspace(0, 1, 5), indexing='ij'); q = f(u, 0 * u - 16 - 6 * v); q[..., 1] += 9 * np.sin(v * 2.0) + 1.5 * np.sin(u * .3) * v; q[..., 2] -= 15 * v ** 1.5 + 2 * np.sin(u * .21) * v; K.sheet(q, 'tank', K.part(seed=52, tank=1), th=.7, out=(0, 1, .3), lod=2)
    p = K.part(seed=53, lines=[dict(ax='x', at=[86, 104], al='z', st='lap', w=.12)], hatches=[dict(ax='xz', c=(95, 66), s=(5, 7))]); th = np.linspace(-np.pi / 2, np.pi / 2, 9); P = np.zeros((6, 9, 3))           # heater fairing ahead of the right tank
    for i, (x, w, h) in enumerate([(78, 6.0, 16.5), (86, 7.0, 17.5), (104, 7.0, 17.5), (112, 5.6, 15.5), (117, 3, 10.5), (119, .3, 5)]): z = 65 + h * np.sin(th); P[i] = np.stack([np.full(9, x), -np.maximum(Hp.side_y(z) - .9, 46.4 + w * np.cos(th) ** .8), z], 1)
    K.grid(P, 'tank', p, out=(0, -1, 0))


# ---------------------------------------------------------------- inside
FL = Hp.FLOOR


def _floor(K):
    """deck under ash and slag, burnt through over the belly beams in two places"""
    f = K.part(seed=60, lines=[dict(ax='x', at=[-81, -39, 3, 45, 87, 129, 171], al='y', st='lap', w=.2, sp=4.2, r=.5), dict(ax='y', at=[-31, -10.5, 10.5, 31], al='x', st='lap', w=.2, sp=4.2, r=.5)])
    for x0, x1, n in ((-122, 190, 20), (190.4, 262, 6)):
        X = np.linspace(x0, x1, n); Y = np.linspace(-1, 1, 11); P = np.zeros((n, 11, 3))
        for i, x in enumerate(X): w = float(Hp.side_y(FL)) - 1.9 if x < 191 else max(6., Hp.nose_z(np.degrees(np.arcsin(np.clip((x - 190) / 84, 0, 1) ** 1.15)), FL)[1] - 2.2); P[i, :, 0] = x; P[i, :, 1] = Y * w
        a = fbm(P[..., 0] * .035, P[..., 1] * .035, 0 * P[..., 0], 3, seed=81); P[..., 2] = FL + np.clip(a * 7 + 1.6, 0, 6) * (np.abs(Y) < .99) * sstep(x0, x0 + 6, P[..., 0]) * sstep(x1, x1 - 6, P[..., 0]) + 6 * sstep(.6, .95, np.abs(Y)) * (np.abs(Y) < .99) * np.clip(a + .1, 0, .5) * (x1 < 200); mk = np.ones((n - 1, 10), bool)
        if n > 9: mk[8:10, 6:8] = False; mk[14, 2:4] = False; mk[13, 3] = False; j = np.random.RandomState(3).normal(0, 1, P.shape); P[8:11, 6:9] += j[8:11, 6:9] * [1.6, 1.4, .8]; P[13:16, 2:5] += j[13:16, 2:5] * [1.6, 1.2, .8]
        K.grid(P, 'floor', f, out=(0, 0, 1), atlas='int', mask=mk, mask_low=np.ones_like(mk), fill_lod=1)
    q = K.part(seed=61)
    for x in (8, 22, 36, 108, 122): K.strap([(x, 0 if x < 50 else -36, FL - 6), (x, 34 if x < 50 else 0, FL - 6)], 1.6, 5.4, 'beam', q, atlas='int', lod=0, ends=False)


def _bulkhead(K):
    """frame 190 between hold and cockpit: doorway, burst from the top"""
    F = lambda y, q: (lambda y, q: np.stack([190 - .6 + 0 * y + 1.6 * np.sin(y * .13 + q * .05) * q / 90, y, lerp(FL - .5, Hp.roof_z(np.minimum(np.abs(y), 46.5)) - 2.0, q / 90)], -1))(*np.broadcast_arrays(np.asarray(y, float), np.asarray(q, float)))
    ho = [rrect(-13, 13, -4, 73, 2.0, k=2, bend=.3, seed=7), burn(8, 41, 42, 97, 3.4, 91, 4.6, r=.4, curl=1.6), burn(-30, -10, 74, 97, 2.6, 92, 4.4, curl=1.4)]
    p = K.part(seed=62, lines=[dict(ax='z', at=[62, 88, 112], al='y', st='lap', w=.12, sp=2.8), dict(ax='a', at=[30], al='z', st='rivet', sp=2.8, r=.34)]); shell(K, F, np.array([-45.5, -37, -28, -20, -13, -4, 4, 13, 20, 28, 37, 45.5]), np.linspace(0, 90, 9), ho, 'inner', p, (400, 0, 84), th=1.2, atlas='int', dens=.7, idens=.5, levels=((1, .75, 0, 0), (2, 1.2, 1, 1), (4, 3., 2, 2)))
    for y in (-14.4, 14.4): K.strap([(189, y, FL), (189.4, y, 80), (189, y * 1.03, 113)], 3.6, 2.4, 'beam', p, up=(0, np.sign(y), 0), sides='tblr', atlas='int', lod=1)
    K.box((183.5, -38, 60), (188, -29, 68), 'rust', p, bev=.5, atlas='int', lod=0)


def cable(K, a, b, r, mat, part, sagz=0., n=5, wob=.0, seed=0, sides=5, **kw):
    """hanging line between two points"""
    t = np.linspace(0, 1, n); g = np.random.RandomState(seed); P = lerp(np.asarray(a, float)[None], np.asarray(b, float)[None], t[:, None]); P[:, 2] -= sagz * 4 * t * (1 - t); P[1:-1] += g.normal(0, 1, (n - 2, 3)) * wob; return K.tube(P, r, mat, part, sides=sides, **kw)


def _bench(K, p, x0, x1, s, dz, rr):
    """folding seat of the hold without its canvas: two rails, back rail, legs; the rails sag where it was hottest"""
    m = K.mark(); w = x1 - x0; k0 = rr.uniform(0, 6); g = lambda u, y, z: np.array([x0 + u, y + 1.0 * np.sin(u * .09 + k0 + z), FL + z + .8 * np.sin(u * .13 + k0 + y) - dz * np.sin(np.pi * u / w) ** 2 * (z < 24) * (.35 + .02 * (41 - y))]); n = max(2, int(round(w / 27))); U = np.linspace(0, w, max(4, int(w / 19)))
    for y, z in ((41, 17), (25, 16.6), (41.8, 44)): K.tube([g(u, y, z) for u in U], .85, 'beamr', p, sides=4, caps=False, lod=1, atlas='int')
    for i in range(n + 1):
        u = np.clip(w * i / n, 1, w - 1); a, b, c = g(u, 41.8, 44), g(u, 41, 17), g(u, 25, 16.6); K.tube([c, [x0 + u + rr.normal(0, 1.6), 25.6 + rr.normal(0, 1.2), FL - .5]], .7, 'beamr', p, sides=4, caps=False, lod=0, atlas='int'); K.tube([b, c], .6, 'beamr', p, sides=3, caps=False, lod=0, atlas='int')
        if i % 2 == 0: K.tube([a, b], .6, 'beamr', p, sides=4, caps=False, lod=0, atlas='int')
    if s < 0: K.xform(m, np.diag([1., -1, 1]))


def _inside(K):
    p = K.part(seed=63); rr = np.random.RandomState(64)
    for x0, x1, s, dz in ((-112, -72, 1, 3), (-70, 8, 1, 7), (12, 92, 1, 9), (-112, -32, -1, 4), (-28, 52, -1, 9), (58, 96, -1, 4), (134, 172, -1, 5)): _bench(K, p, x0, x1, s, dz, rr)
    # heating duct fallen from the roof, looms and pipes hanging in the burnt bays
    d = K.part(seed=65); q = np.array([(-116, 4, 124), (-104, 5, 116), (-92, 7, 86), (-78, 8, 53), (-60, 6, 49), (-30, -2, 48.6), (6, -9, 48.4)]); u = np.linspace(0, 1, 13); from_ = np.linspace(0, 1, 7); C = np.stack([np.interp(u, from_, q[:, k]) for k in range(3)], 1); C[1:-1] = (C[:-2] + 2 * C[1:-1] + C[2:]) / 4; r = 4.2 + .7 * np.sin(np.arange(13) * 2.4); K.tube(C, r, 'rag', d, sides=7, lod=1, atlas='int')
    for a, b, sag, sd in (((106.9, 24, 0), (169.6, 10, 0), 24, 1), ((106.9, -30, 0), (148.7, -14, 0), 16, 2), ((127.8, 6, 0), (128, 20, 66), 0, 3), ((148.7, -8, 0), (154, -14, 78), 0, 4), ((23.3, 37, 0), (65.1, 34, 0), 14, 5), ((148.7, 30, 0), (140, 34, 74), 0, 6)): cable(K, *[(x, y, z or float(Hp.roof_z(y)) - 3.6) for x, y, z in (a, b)], .34, 'black', p, sagz=sag, n=6, wob=1.2 if sag else 1.8, seed=sd, sides=3, lod=0, atlas='int')
    # slag, ash and what lies in it
    a = K.part(seed=66)
    for k, (x, y, r, m_) in enumerate(((60, -8, 15, 'melt'), (128, -8, 17, 'melt'), (150, 16, 11, 'melt'), (-20, 12, 13, 'mag'), (112, 16, 12, 'mag'), (-70, -4, 14, 'mag'), (-64, 30, 9, 'melt'), (28, 22, 10, 'mag'), (172, -20, 9, 'mag'))):
        th = np.linspace(0, 2 * np.pi, 15); w = L.ragged(14, 40 + k, .3, 1.15, .4) * r; z = FL + np.clip(fbm(x * .035, y * .035, 0., 3, seed=81) * 7 + 1.6, 0, 6); K.fan(np.stack([x + w * np.cos(th) * 1.4, y + w * np.sin(th), np.full(15, z - 1.6)], 1), (x, y, z - 1.4), m_, a, (0, 0, 1), rings=2, bulge=3.6 if m_ == 'mag' else 2.4, atlas='int', lod=1)
    for x, y, a_, b_, l in ((-40, -8, 20, 8, 30), (96, 2, -30, 5, 26), (170, 26, 70, -6, 24), (20, -20, 100, 3, 34), (140, -24, 12, 10, 38), (-90, 14, -60, 6, 26)): d_ = geo.rot('z', a_) @ np.array([l / 2, 0, 0]); K.strap([np.array([x, y, FL + 4.5]) - d_, np.array([x, y, FL + 5.4]) + [0, 0, 1.0], np.array([x, y, FL + 4.5 + b_ * .4]) + d_], 2.6, 1.6, 'beam', p, atlas='int', lod=0)
    n = 5; e = np.linspace(-1, 1, n)
    for x, y, a_, sz in ((84, 14, 35, 15), (-52, 6, -20, 17), (160, -6, 80, 14)): U, V = np.meshgrid(e, e, indexing='ij'); P = np.stack([U * sz, V * sz * .62 * (1 - .3 * np.abs(U)), FL + 7.0 + 2.6 * np.sin(U * 3 + a_) * V + 2.0 * np.sin(V * 4 + a_)], -1); P[..., :2] = P[..., :2] @ geo.rot('z', a_)[:2, :2].T + [x, y]; K.sheet(P, 'cowl', p, th=.6, out=(0, 0, 1), atlas='int', dens=.6, lod=1)          # pieces of roof skin


def _seat(K, p, o, yaw, armour):
    """pilot's seat: tube frame on its rails, wires where the net was, the pan burnt through; one kept its armoured side"""
    m0 = K.mark()
    for s in (-1, 1):
        K.box((-14, s * 8.6 - 1, -1.5), (14, s * 8.6 + 1, 2.2), 'beam', p, lod=1, atlas='int'); K.tube([(12, s * 10, 2), (11, s * 11, 15), (10, s * 12, 19), (-10, s * 12, 17), (-15, s * 11.6, 36), (-19, s * 9.4, 56)], 1.0, 'rust', p, sides=6, caps=False, lod=1, atlas='int'); K.tube([(-9, s * 10, 2), (-10, s * 12, 17)], .9, 'rust', p, sides=5, caps=False, lod=1, atlas='int'); K.tube([(12, s * 10, 3), (-10, s * 12, 16)], .7, 'rust', p, sides=5, caps=False, lod=0, atlas='int')
    for a, b, z0, z1 in ((10, 10, 19, 19), (-10, -10, 17, 17), (-19, -19, 56, 56), (-15.4, -15.4, 38, 38)): K.tube([(a, -12 if a > -19 else -9.4, z0), (a, 12 if a > -19 else 9.4, z1)], .9, 'rust', p, sides=6, caps=False, lod=1, atlas='int')
    for k in range(1 if not armour else 4, 5): z = 24 + 6.6 * k; x = -11.6 - .21 * (z - 20); w = 11.6 - .05 * (z - 30); K.tube([(x, -w, z), (x - 1.6, 0, z - 1.2), (x, w, z)], .28, 'rust', p, sides=3, caps=False, lod=0, atlas='int')
    u, v = np.meshgrid(np.linspace(-1, 1, 5), np.linspace(0, 1, 4), indexing='ij'); h = 17 + 13 * armour + 4 * np.random.RandomState(int(o[1]) + 90).normal(0, 1, 5)[:, None]; K.sheet(np.stack([-13.4 - .2 * v * h + 2.2 * u ** 2, u * 10.6, 19 + v * h], -1), 'rust', p, th=.7, out=(1, 0, 0), atlas='int', lod=2); K.sheet(np.stack([-12 + 20 * v + 0 * u, u * 10.6, 17.2 - 1.8 * (1 - u ** 2) + .1 * (20 * v - 12)], -1)[:, :3 if armour else 4], 'rust', p, th=.5, out=(0, 0, 1), atlas='int', lod=1)
    for sd in (1, -1) if armour else (): K.sheet(np.array([1., sd, 1.]) * np.array([[[x, 13.6 + .4 * np.sin(z * .2), z] for z in (12, 26, 40 + .4 * x)] for x in (-15, -6, 3, 9)]), 'rust', p, th=.9, out=(0, sd, 0), atlas='int', lod=2)
    K.xform(m0, geo.rot('z', yaw), o)


def _cockpit(K):
    p = K.part(seed=70); rr = np.random.RandomState(9); m = K.mark(); _seat(K, p, (216, 22, FL), 5, True); put(K, m, (216, 22, 60), 24, geo.rot('y', 7)); m = K.mark(); _seat(K, p, (214, -22, FL), -6, False); put(K, m, (214, -22, 60), 24, geo.rot('x', 9))
    dials = [(3.6 + 6.0 * i, 4.4 + 6.2 * j, 2.7 if (i + j) % 3 else 2.1) for i in range(5) for j in range(3)]
    for s, a in ((1, -14), (-1, -3)):                            # two panels as on the flyable machine, the left one torn off its feet
        m = K.mark(); q = K.part(seed=71 + (s > 0), dials=dials); K.box((-1.4, -15.6, 0), (1.4, 15.6, 21), 'panel', q, bev=.5, lod=2, atlas='int')
        for k in range(2): u, v = rr.uniform(-12, 12), rr.uniform(4, 18); K.tube([(1.4, u, v), (4.5, u + rr.normal(0, 1), v - 1), (7, u + rr.normal(0, 3), v - 5 * rr.rand() - 3)], .4, 'black', p, sides=4, lod=0, atlas='int')
        U = np.linspace(-1, 1, 9); G = np.array([[[x, u * 16.6, 21.6 - 1.4 * abs(u) ** 3 - (x < -5) * (1.8 + 1.4 * np.sin(u * 8 + s))] for x in (-8, -3, 3)] for u in U]); G[:, 0, 0] += rr.uniform(-1, 3, 9); K.sheet(G, 'beam', p, th=.5, out=(0, 0, 1), atlas='int', lod=1); [K.tube([(0, y, .5), (-1 + 2 * (s > 0), y, -8), (0, y + 1, -14)], .9, 'rust', p, sides=4, lod=0, caps=False, atlas='int') for y in (-11, 11)]; K.xform(m, geo.rot('z', -s * 14) @ geo.rot('y', -10 + (s > 0) * -9) @ geo.rot('x', (s > 0) * 7), (262, s * 20.5, 68)); put(K, m, (262, s * 20, 70), 20)
    m = K.mark(); K.box((236, -7, FL), (262, 7, FL + 17), 'panel', K.part(seed=73, dials=[(5 + 5.2 * i, 7, 1.7) for i in range(4)]), bev=.8, lod=2, atlas='int', skip='-z'); put(K, m, (248, 0, 50), 20)
    m = K.mark()
    for y in (22, -22): K.tube([(238, y, FL - 1), (239, y + 1, FL + 12), (235, y, FL + 22), (232, y - 1, FL + 29)], [1.1, 1, .9, .8], 'rust', p, sides=4, lod=0, atlas='int'); K.tube([(232, y - 1, FL + 28.6), (231.4, y - 1, FL + 34)], 1.4, 'black', p, sides=6, lod=0, atlas='int')
    K.rest(); K.deform(lie, m)
    m = K.mark(); K.box((-11, -10, -3.4), (11, 10, 3.4), 'panel', K.part(seed=74, dials=[(3.4 + 4.6 * i, 4 + 6 * j, 1.1) for i in range(4) for j in range(3)]), bev=.7, lod=1, atlas='int')            # overhead panel, hanging by its looms
    for a, b in (((-9, 6, 3), (-13, 4, 19)), ((-9, -6, 3), (-12, -4, 17)), ((8, 3, 3), (2, 6, 22))): K.tube([a, lerp(np.array(a, float), np.array(b, float), .5) + [2, 1, 1], b], .42, 'black', p, sides=4, lod=0, caps=False, atlas='int')
    K.xform(m, geo.euler(22, 24, 10), (224, -3, 108)); put(K, m, (224, -3, 108), 16)


# ---------------------------------------------------------------- gear, wheels
def _tyre(K, g, r, h, R, t, lo=False, burnt=False, lod=3):
    """tyre and dished rim, axis y about the origin, then placed; burnt: the rubber gone to a crust of cords on one side"""
    m = K.mark(); A = dict(atlas='int'); pr = [(r * .60, -h * .78), (r * .77, -h), (r * .93, -h * .92), (r * .992, -h * .48), (r * .992, h * .48), (r * .93, h * .92), (r * .77, h), (r * .60, h * .78)]; lath(K, pr, 'tyre', g, (0, 0, 0), (0, 1, 0), 17 if not lo else 11, lod=lod, crease=60, **A)
    if burnt: it = K.items[-1]; P = it['P']; a = np.arctan2(P[..., 2], P[..., 0]); k = _g(a, 1.2, .8); q = np.hypot(P[..., 0], P[..., 2]); f = 1 - k * .30 * sstep(r * .62, r, q) * (1 + .3 * np.sin(a * 13 + P[..., 1])); P[..., 0] *= f; P[..., 2] *= f; P[-1] = P[0]
    for s, prof in ((1, [(.64, .775), (.55, .66), (.49, .38), (.31, .36), (.26, .68), (0, .72)]), (-1, [(.64, .775), (.50, .65), (.43, 1.10), (0, 1.14)])): K.lathe(np.array(prof) * [r, h], 'gear', g, (0, 0, 0), (0, s, 0), sides=12 if not lo else 9, out=(0, s, 0), lod=1 if lo else 2, crease=40, **A)
    b = K.mark(); K.box((r * .42 - .8, h * .3, -.8), (r * .42 + .8, h * .52, .8), 'steel', g, skip='-y', lod=0, **A); K.inst(b, [(geo.rot('y', 60 * k), (0, 0, 0)) for k in range(0 if lo else 6)]); K.xform(m, R, t)


def _gear(K):
    """world space: main legs splayed flat, left wheel torn off; nose wheels shoved back up through the belly"""
    g = K.part(seed=80); A = dict(atlas='int'); W = lambda *p: lie(np.array([p], float))[0]
    def strut(a, b, short=False):
        a, b = np.asarray(a, float), np.asarray(b, float); q = lambda t: a + (b - a) * t; K.tube([q(.0), q(.34), q(.345), q(.375), q(.38), q(.66), q(.665), q(.71)], [2.8, 2.8, 3.3, 3.3, 2.8, 2.8, 3.5, 3.5], 'gear', g, sides=8, lod=3, crease=40, **A); K.tube([q(.70), q(1)], 1.9, 'steel', g, sides=9, lod=2, caps=False, **A)
        d = (b - a) / np.linalg.norm(b - a); n = np.cross(d, [1., 0, 0]); n /= np.linalg.norm(n); K.tube([q(.1) + n * 3.2, q(.5) + n * 3.6, q(.72) + n * 5, q(.86) + n * 7 + [3, 0, 0]], .4, 'black', g, sides=4, lod=0, caps=False, **A); e = np.cross(n, d); m = q(.86) - e * 7; [K.strap([p, lerp(p, m, .5), m], [3.6, 2.4, 1.8], 1.2, 'gear', g, up=n, lod=1, **A) for p in (q(.69) - e * 3, q(.97) - e * 1.6)]
    # right: still on its hinges, the wheel lying over
    top = W(-41, -47.4, 105); ax = np.array([-50, -88.0, 11.5]); strut(top, ax); c = geo.rot('x', 27); K.tube([ax + c @ [0, 4.6, 0], ax + c @ [0, -4, 0]], 3.3, 'gear', g, sides=10, lod=2, **A); _tyre(K, g, 17.0, 5.2, c @ np.diag([1., -1, -1]) @ geo.rot('y', 40), ax + c @ np.array([0, -9.6, 0]) + [0, 0, 5.4], burnt=True)
    for x in (-16, -74): K.tube([W(x, -33, 40), lerp(W(x, -33, 40), ax, .55) + [0, 0, 1.5 if x < -20 else -1.2], ax + [2 * np.sign(x + 45), 3, 0]], [2.0, 2.1, 2.4], 'gear', g, sides=8, lod=3, caps=False, **A)
    lath(K, [(4.6, 0), (4.4, .8), (3.3, 1.4), (0, 1.8)], 'gear', g, top + [0, 1.6, 1], (0, -1, 0), 9, lod=1, **A)
    # left: strut out of its fitting, one arm broken off the hull, the bare axle in the dirt
    a0, ax = np.array([-24., 64.5, 38.5]), np.array([-58, 119, 4.6]); strut(a0, ax); K.tube([ax + [1.6, -4.4, 0], ax + [-1.8, 6.6, -.6]], 3.2, 'gear', g, sides=10, lod=2, **A); K.tube([ax + [-1.8, 6.4, -.6], ax + [-2.6, 9.0, -.8]], [1.9, 1.7], 'steel', g, sides=9, lod=1, **A)
    h = W(-74, 34, 38); K.tube([h, lerp(h, ax, .5) + [-2, 0, 1.2], ax + [-3, -3, 0]], [2.0, 2.1, 2.4], 'gear', g, sides=8, lod=3, caps=False, **A); h = W(-16, 34, 38); K.tube([h, h + [6, 16, -1.6], h + [18, 30, -3.4]], [2.0, 2.0, 1.4], 'gear', g, sides=8, lod=2, **A); t = W(-41, 47.6, 105); lath(K, [(5.0, -.6), (4.8, .9), (3.4, 1.4), (3.0, 3.4), (1.6, 4.2), (0, 3.0)], 'gear', g, t, (0, 1, -.35), 10, lod=1, **A)
    _tyre(K, g, 17.0, 5.2, geo.rot('z', 20) @ geo.rot('x', 71) @ geo.rot('y', 130), np.array([-6, 137.4, 9.6]))
    # nose leg, folded back; wheels jammed in the torn belly
    n = np.array([238., 0, 9.6]); c = geo.rot('x', 10); K.tube([n + c @ [0, -8, 0], n + c @ [0, 8, 0]], 1.9, 'gear', g, sides=8, lod=1, **A); [_tyre(K, g, 12.0, 3.6, c @ geo.rot('z', 6 * s) @ np.diag([1., s, s]), n + c @ [0, 7.6 * s, 0] + [0, 0, 2.6], lo=True, burnt=s > 0, lod=2) for s in (1, -1)]
    K.tube([n + [0, 0, 1], n + [6, .6, 12]], 2.2, 'steel', g, sides=8, lod=1, caps=False, **A); K.tube([n + [5, .5, 10], n + [7, .7, 13.4], n + [15, 1.6, 29]], [3.7, 3.7, 3.1], 'gear', g, sides=10, lod=2, **A); K.tube([n + [9, 0, 17], n + [-16, -2, 22]], 1.6, 'gear', g, sides=7, lod=1, **A)


# ---------------------------------------------------------------- rotor
HL = geo.rot('x', 5.0) @ geo.rot('y', 7.0)          # lean of the mast on top of the airframe's
ARMS = (-52, 20, 92, 164, 236)


def _hub(K):
    """five-armed hub in its own coordinates, hung on the gearbox: -> hub centre and turning frame"""
    h = K.part(seed=90); I = dict(atlas='int'); Q = lie(np.array([[-30., 0, 162]]))[0]; R0, _ = seat((-30, 0, 160), 40); R = HL @ R0; c = Q + R @ np.array([0, 0, 12.0]); A = lambda pr, mat='steel', **k: lath(K, pr, mat, h, (0, 0, 0), (0, 0, 1), **{**dict(sides=16, lod=2), **I, **k}); m0 = K.mark()
    A([(5.2, -17), (5.2, -5.4)], 'steel'); K.tube([(0, 0, -17), (0, 0, 0)], 5.4, 'steel', h, sides=4, lod=3, minlod=3, caps=False, **I); A([(4.6, -5.6), (8.4, -5.6), (11, -3.6), (11, 2.2), (6.6, 5.2), (5.8, 6.3), (3.4, 7.4), (0, 8.0)], lod=3, sides=15); A([(4.9, -12.7), (11.6, -12.6), (12.6, -11.2), (12.6, -9.5), (7.2, -8.5), (5.0, -7.3)], 'mago'); it = K.items[-1]; it['P'] = it['P'] @ geo.rot('y', 6).T
    m = K.mark(); K.box((9.6, -4.2, -4.6), (21, 4.2, 3.2), 'steel', h, lod=2, **I); K.tube([(17.4, 0, -6.2), (17.4, 0, 5.2)], 2.6, 'steel', h, sides=7, lod=1, **I); K.tube([(12.4, -5.6, -.6), (12.4, 5.6, -.6)], 2.3, 'steel', h, sides=7, lod=0, **I); lath(K, [(0, 20.6), (4.7, 21.2), (4.7, 25), (4.0, 25.4), (4.0, 35.6), (4.9, 36.4), (3.6, 38.6)], 'steel', h, (0, 0, -.6), (1, 0, 0), 9, lod=2, **I)
    for s in (1, -1): K.box((37.6, -4.6, 1.0 if s > 0 else -3.4), (58, 4.6, 2.4 if s > 0 else -2.0), 'steel', h, lod=2, **I)
    for x in (46, 54): K.tube([(x, 2.3 if x > 50 else -2.0, -4.2), (x, 2.3 if x > 50 else -2.0, 3.8)], 1.2, 'steel', h, sides=5, lod=0, **I)
    K.strap([(30.5, -3.4, -.9), (30.5, -7.4, -1.4), (26, -12, -2.0)], [3.4, 2.8, 2.4], 1.7, 'steel', h, lod=1, **I)
    K.strap([(3, 0, -3), (58, 0, -3)], 9, 5.4, 'steel', h, lod=3, minlod=3, **I)                    # one bar per arm for the farthest LOD
    droop = (geo.rot('y', 9), geo.rot('y', 5), geo.rot('y', -13), geo.rot('y', 11), geo.rot('y', 14)); p = np.array([14., 0, 0]); X = [geo.rot('z', a) for a in ARMS]; K.inst(m, [(x @ d, x @ (p - d @ p)) for x, d in zip(X, droop)])
    for i, a in enumerate(ARMS):                                  # drag dampers and what is left of the pitch links
        m = K.mark()
        if i in (0, 2, 4): lath(K, [(0, 0), (2.1, .4), (1.9, 12.8), (2.3, 13.6), (.8, 15.2), (.8, 24), (0, 24.4)], 'steel', h, (8.8, 9.2, 1.2), (.98, -.09, -.10), 7, lod=1, **I)
        e = p + droop[i] @ (np.array([25., -11.4, -2.0]) - p); K.tube([e, (17 + 3 * (i == 3), -10.6, -9.0 - 3 * (i == 3))] if i in (0, 3) else [e, (10.4, -8.2, -10.0)], .75, 'steel', h, sides=6, lod=1, caps=False, **I); K.xform(m, geo.rot('z', a))
    K.xform(m0, R, c); return c, [(c + R @ x @ (p + d @ (np.array([49., 0, -.6]) - p)), R @ x @ d @ np.array([1., 0, 0]), R @ x @ d @ np.array([0, -1., 0])) for x, d in zip(X, droop)]


TOL0 = .6                       # LOD0: grid lines that move a surface by less are dropped
CH, TOP = 20.5, 192.6            # blade chord; the old hulk's height, reached by the bent spar


def blade(K, C, D, part, mat='blade', chord=20.5, t=.125, m=6, jag=(0, 0), seed=0, lod=3):
    """airfoil along the spine C (quarter chord) with its leading edge towards D; chord may change along it; jag: torn length at either end"""
    C = np.asarray(C, float); D = np.broadcast_to(np.asarray(D, float), C.shape); ch = np.broadcast_to(np.asarray(chord, float), (len(C),)); T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); D = D - T * (D * T).sum(1, keepdims=True); D /= np.linalg.norm(D, axis=1, keepdims=True); U = np.cross(T, D); A = L.airfoil(m, t); rr = np.random.RandomState(seed)
    P = C[None] + D[None] * ((.25 - A[:, 0])[:, None] * ch)[..., None] + U[None] * (A[:, 1][:, None] * np.maximum(ch, ch.max() * .8))[..., None]; e = rr.uniform(0, 1, m + 1); e = np.r_[e[::-1], e[1:]]
    for j, s, k in ((0, 1, jag[0]), (-1, -1, jag[1])):
        if k: P[:, j] += T[j] * s * (k * e)[:, None]
    it = K.grid(P, mat, part, out=None, crease=42, lod=lod); c = P.mean(0); N = np.cross(P[1, 1] - P[0, 0], P[0, 1] - P[1, 0]); it['flip'] = bool(((P[0, 0] + P[1, 0] + P[0, 1] + P[1, 1]) / 4 - (c[0] + c[1]) / 2) @ N < 0)
    for j, s, k in ((0, -1, jag[0]), (-1, 1, jag[1])): K.fan(P[:, j], P[:, j].mean(0) + T[j] * -s * k * .4, 'comb' if k else mat, part, T[j] * s, lod=2 if k else 1)
    return P


def _spar(K, C, D, part, pockets=(), seed=0, tip=(0, 3)):
    """blade burnt to its spar: the extruded leading box, with rests of the bonded pockets behind it. pockets: (from, to) along the spine 0..1"""
    C = np.asarray(C, float); blade(K, C, D, part, 'spar', chord=7.4, t=.30, m=4, jag=tip, seed=seed, lod=3); D = np.broadcast_to(np.asarray(D, float), C.shape); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; at = lambda t, A: np.stack([np.interp(t * s[-1], s, A[:, k]) for k in range(3)], -1); rr = np.random.RandomState(seed)
    for k, (a, b) in enumerate(pockets):
        t = np.linspace(a, b, 4); P, d = at(t, C), at(t, D); tg = np.gradient(P, axis=0); tg /= np.linalg.norm(tg, axis=1, keepdims=True); d = d - tg * (d * tg).sum(1, keepdims=True); d /= np.linalg.norm(d, axis=1, keepdims=True); up = np.cross(tg, d); w = rr.uniform(6, 13, 4); G = np.stack([P - d * (4.4 + w * v)[:, None] - np.array([0, 0, 1.]) * (.16 * w * v ** 2 * 1.5)[:, None] + up * (.7 * (1 - v))  for v in (0, .5, 1.)], 1); K.sheet(G, 'bladeb', part, th=.9, out=(0, 0, 1), lod=1)


def _blades(K, tips):
    p = K.part(seed=91, blade=1); from scipy.interpolate import CubicSpline
    def line(q, n): q = np.asarray(q, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; return CubicSpline(s, q, axis=0)(np.linspace(0, s[-1], n))
    # 0: front right, bends over the edge of the roof and stands with its broken end in the ground; whole towards the tip
    c, d, l = tips[0]; k = c + d * 58 + [0, 0, -9]; e = np.array([92., -152.2, 2.4]); C = line([c, c + d * 30 + [0, 0, -2.4], k, k + (e - k) * .3 + [0, 0, 1], e + (k - e) * .32 + [1.0, 0, -2.5], e], 13); v = np.linspace(0, 1, 13)[:, None]; D = l * (1 - v) + np.array([-.80, -.42, .42]) * v; blade(K, C, D, p, 'blade', chord=CH * np.interp(v[:, 0], [0, .06, .14], [.45, .62, 1]), m=5, jag=(0, 9), seed=1, lod=3)
    # 1: snapped at the cuff; the blade lies across the cockpit's roof
    c, d, l = tips[1]; blade(K, [c, c + d * 12, c + d * 26 + [0, 0, -1.0]], np.tile(l, (3, 1)), p, 'bladeb', chord=13, m=5, jag=(0, 11), seed=2, lod=2)
    y = np.array([112, 92, 70, 50, 34, 16, 0, -16, -34, -50, -72, -96.]); x = 203 - .13 * y; z = lie(np.column_stack([x, y.clip(-40, 40), Hp.roof_z(y.clip(-40, 40))]))[:, 2]; z = np.maximum(z, np.interp(np.abs(y), [0, 30], [z[6], z.min()])) ; zz = np.convolve(np.pad(z, 1, mode='edge'), [.25, .5, .25], 'valid') + 3.2; zz -= .0052 * np.maximum(np.abs(y) - 40, 0) ** 2 * np.where(y > 0, 1, .7); C = np.column_stack([x, y, zz]); blade(K, C, np.tile([1., .13, -.02], (12, 1)), p, 'bladet', chord=CH, m=5, jag=(0, 12), seed=3, lod=3); sp = C[-3:] + [3.6, 0, -.2]; sp = np.vstack([sp, sp[-1] + (sp[-1] - sp[-2]) * .62 + [0, 0, -3]]); K.strap(sp, 6, 1.8, 'spar', p, sides='tblr', lod=1)
    # 2: left, bent up by what it hit, burnt to the spar
    c, d, l = tips[2]; C = line([[*(c + d * a)[:2] - [b, 0], lerp(c[2], TOP + 1.6, k)] for a, b, k in ((0, 0, 0), (20, 0, .17), (40, 2, .46), (52, 4, .74), (59, 8, 1))], 9); _spar(K, C, np.tile(l, (9, 1)), p, ((.10, .32), (.60, .78)), 4, (0, 5))
    # 3: aft, limp over the hump and down the side of the tail cone
    c, d, l = tips[3]; rz = lambda x, y, o=2.6: lie(tail(np.array([float(x)]), np.array([vy(y)])))[0] + [0, 0, o]; q = [c, c + d * 24 + [0, 0, -6], lie(hump(np.array([-98.]), np.array([-.18])))[0] + [0, 0, 4.4], rz(-138, 23), rz(-168, 28), rz(-200, 26, 1.5) + [0, 12, 0], rz(-214, 20) + [-6, 27, -17], rz(-214, 20) + [-14, 36, -44]]; C = line(q, 13); _spar(K, C, np.tile(l, (13, 1)), p, ((.12, .24), (.52, .64), (.78, .97)), 5)
    # 4: aft right, a short stump with rags of its first pockets
    c, d, l = tips[4]; C = line([c, c + d * 26 + [0, 0, -5], c + d * 58 + [0, 0, -17]], 6); _spar(K, C, np.tile(l, (6, 1)), p, ((.05, .5), (.62, .95)), 6, (0, 7))




# ---------------------------------------------------------------- round about
def _outside(K):
    p = K.part(seed=100); A = dict(atlas='int')
    # door rails, step torn down, grab rail; burnt machine gun drooping on its mount in the doorway
    x0, x1, z0, z1 = Hp.DOOR; y = Hp.side_y(108.6); m = K.mark(); K.strap([(36.5, y, 107.7), (66, y + .4, 107.4), (98, y + 1.6, 106.4), (128, y + .4, 107.6), (159, y, 107.7)], 1.9, 1.4, 'beam', p, up=(0, 1, .12), lod=2, **A); y = Hp.side_y(40.6); K.strap([(36.5, y - .3, 40.4), (96, y - .3, 40.4), (159, y - .3, 40.4)], 1.7, 1.7, 'beam', p, up=(0, 1, -.3), lod=1, **A)
    K.box((x0 + .2, Hp.side_y(z0) - 2.6, z0 - .4), (x1 - .2, Hp.side_y(z0) + .5, z0 + .5), 'beam', p, skip='-z-x+x', lod=0, **A); K.tube([(161, Hp.side_y(66) - .2, 66), (161, Hp.side_y(66) + 2.4, 67.6), (161, Hp.side_y(90) + 2.6, 88.4), (161, Hp.side_y(90) - .2, 90)], .5, 'steel', p, sides=6, lod=0, caps=False, **A)
    K.tube([(130, 37, FL - .5), (130, 38, FL + 14), (129, 40, FL + 26)], [1.6, 1.5, 1.4], 'steel', p, sides=8, lod=1, **A); K.tube([(118, 32, FL), (130, 38, FL + 15)], 1.0, 'steel', p, sides=6, lod=0, **A); K.rest(); K.deform(lie, m)
    m = K.mark(); K.box((-9, -1.5, -2.2), (8, 1.5, 2.6), 'steel', p, bev=.4, lod=1, **A); K.tube([(8, 0, .8), (34, 0, .8)], .75, 'steel', p, sides=7, lod=1, **A); K.tube([(9, 0, -1.4), (25, 0, -1.2)], .5, 'steel', p, sides=5, lod=0, **A); K.tube([(33, 0, .8), (37, 0, .8)], [1.1, .9], 'steel', p, sides=7, lod=0, **A); K.strap([(-9, 0, .6), (-16, 0, 0), (-22, 0, -1.8)], .9, 2.2, 'rust', p, lod=0, **A); K.box((-3, 1.5, -5.5), (4, 6.5, -.6), 'rust', p, bev=.4, lod=0, **A); K.xform(m, geo.euler(64, 27, 12), lie(np.array([[129., 40, FL + 28]]))[0])
    # the door itself, thrown clear, face up
    xs = np.linspace(37.5, 95.5, 7); vs = np.linspace(vz(43.0), vz(106), 7); d = K.part(seed=101, lines=[dict(ax='x', at=[39.2, 93.8], al='z', st='rivet', sp=2.4, r=.34), dict(ax='z', at=[45, 80, 105], al='x', st='rivet', sp=2.4, r=.34)], loose=1); m = K.mark(); c = np.array([66.5, 46.5, 74.0])
    def door(x, v): P = cab(x, v); return P + np.stack([0 * v, 2.6 * np.sin(P[..., 0] * .09) * np.sin(P[..., 2] * .06) + 3.4 * _g(P[..., 0], 92, 9) * _g(P[..., 2], 100, 14), 0 * v], -1)
    shell(K, door, xs, vs, [circ(64, vz(97), Hp.WINR, keep=1)], 'skin', d, AX, th=1.5, ipart=d, open_=('u0', 'u1', 'v0', 'v1'), dens=1.2); R = geo.euler(-14, 0, 0) @ geo.rot('x', 94.8); K.xform(m, R); q = np.vstack([it['V' if 'V' in it else 'P'].reshape(-1, 3) for it in K.items[m:]]); K.xform(m, None, np.array([82, 107, 0.]) - [*(q.max(0) + q.min(0))[:2] / 2, q[:, 2].min() - .3])
    # torn cowl panel and a length of drive-shaft cover on the right, bits of skin round about, slag that ran out under the tank
    n = K.part(seed=102, loose=1); m = K.mark(); u, v = np.meshgrid(np.linspace(-24, 24, 6), np.linspace(-1, 1, 7), indexing='ij'); q = np.stack([u, 17 * np.sin(v * 1.1), 17 * np.cos(v * 1.1) - 9 + 1.2 * np.sin(u * .2 + v * 3)], -1); q[0, :, 0] += np.random.RandomState(5).uniform(-3, 5, 7); K.sheet(q, 'cowl', n, th=.7, out=(0, 0, 1), lod=2); K.xform(m, geo.euler(28, 4, 9), (96, -97, .8 + 1.4))
    rr = np.random.RandomState(103); e = np.linspace(-1, 1, 3)
    for x, y, a_, sz, mt in ((150, 84, 20, 9, 'cowl'), (18, -84, 75, 8, 'tank'), (-112, 92, 40, 10, 'tank'), (-150, -78, 10, 8, 'cowl'), (-88, 118, 140, 6, 'tank'), (205, -78, 60, 8, 'cowl')): U, V = np.meshgrid(e, e, indexing='ij'); P = np.stack([U * sz * (1 - .3 * np.abs(V)), V * sz * .7 * (1 - .25 * U), 1.5 + 1.3 * np.sin(U * 2.6 + a_) + 1.1 * np.sin(V * 3 + a_)], -1) + rr.normal(0, .7, (3, 3, 3)); P[..., 2] = np.maximum(P[..., 2], .95); P[..., :2] = P[..., :2] @ geo.rot('z', a_)[:2, :2].T + [x, y]; K.sheet(P, mt, n, th=.5, out=(0, 0, 1), dens=.7, lod=1)
    for k, (x, y, r) in enumerate(((-44, 74, 12), (-66, 86, 8), (-20, 90, 7), (128, 66, 10), (-52, -72, 8))): th = np.linspace(0, 2 * np.pi, 15); w = L.ragged(14, 140 + k, .7, 1.2, .2) * r; K.fan(np.stack([x + w * np.cos(th) * 1.4, y + w * np.sin(th), np.full(15, .3)], 1), (x, y, .3), 'melt', n, (0, 0, 1), rings=2, bulge=1.5, atlas='int', lod=1)
    # slag that ran down the wall under the burnt roof and set
    for x, z, s, l in ((40, 108, 1, 15), (52, 104, 1, 22), (-12, 82, -1, 14), (62, 60, -1, 9), (92, 112, -1, 18), (-24, 110, 1, 12)): v = vz(z, s) + np.linspace(0, -l, 5) * s; P = cab(np.full(5, float(x)), v); P = P + normal(cab, np.full(5, float(x)), v, AX(P)) * .5; q = lie(P); K.tube(q, [1.0, 1.7, 1.3, 1.6, .7], 'melt', p, sides=5, lod=1, **A)
    # cables torn out at the joint of the boom, stub aerial
    a = lie(tail(np.array([-228.]), np.array([60.])))[0]; b = lie(tail(np.array([-228.]), np.array([2 * LV - 70])))[0]
    for s_, c, w in ((a, (-14, -5, -26), 1), (a + [2, -4, 4], (-24, -6, -34), 2), (b + [0, 3, 0], (-12, 2, -28), 3)): cable(K, s_ + [10, 0, 2], s_ + np.array(c), .32, 'black', p, sagz=3, n=6, wob=.9, seed=w, sides=4, lod=0, **A)
    m = K.mark(); K.tube([(196, 14, 131), (194, 15, 141), (188, 20, 146)], [.8, .6, .4], 'steel', p, sides=6, lod=0, **A); K.deform(lie, m)


def creeper(K, pts, part, seed, leaves):
    """stem along pts with pairs of folded leaves, thicker towards its tip"""
    from scipy.interpolate import CubicSpline
    g = np.random.RandomState(seed); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; f = CubicSpline(s, pts, axis=0); n = max(4, int(s[-1] / 11)); q = f(np.linspace(0, s[-1], n + 1)); K.tube(q, .42 * (1 - .6 * np.linspace(0, 1, n + 1)), 'stem', part, sides=3, caps=False, lod=1); ch = K.__dict__.setdefault('leafch', None) or K.chart(9, 7, 'leaf'); K.leafch = ch
    for t in np.sort(g.beta(1.5, 1.1, leaves)) * s[-1]:
        c, a = f(t), g.uniform(0, 2 * np.pi)
        for b in (0, 2.3): z = 8.5 * g.uniform(.6, 1.1); d = np.array([np.cos(a + b), np.sin(a + b), g.uniform(-1.6, -.3)]); d /= np.linalg.norm(d); w = np.cross(d, [0, 0, 1.]); w /= np.linalg.norm(w); u = np.cross(w, d); V = np.array([c, c + d * z * .45 + (w * .36 + u * .10) * z, c + d * z - u * z * .14, c + d * z * .45 + (u * .10 - w * .36) * z]); T = np.array([[0, .5], [.45, 1], [1, .5], [.45, 0]]); F = np.array([[0, 2, 1], [0, 3, 2]]); sg = K.sg(); K.raw(V, F, T, 'leaf', part, None, chart=ch, lod=1, sg=sg, crease=80, out=(0, 0, 1)); K.raw(V - u * .06, F, T, 'leaf', part, None, chart=ch, lod=1, sg=sg, crease=80, out=(0, 0, -1))


def _jungle(K):
    v = K.part(seed=110); on = lambda x, z, s, o=1.2: (lambda P, n: lie(P + n * o))(cab(np.array([float(x)]), np.array([vz(z, s)])), normal(cab, np.array([float(x)]), np.array([vz(z, s)]), np.array([x, 0, 84.])))[0]
    tl = lambda x, w, o=1.0, f=blie: (lambda P, n: f(P + n * o))(tail(np.array([float(x)]), np.array([float(w)])), normal(tail, np.array([float(x)]), np.array([float(w)]), CONE(tail(np.array([float(x)]), np.array([float(w)])))))[0]
    runs = [([(-100, -66, .4), on(-104, 48, -1), on(-110, 72, -1), on(-100, 96, -1), on(-108, 116, -1), on(-96, 129, -1)], 20), ([(182, 58, .4), on(182, 48, 1), on(176, 66, 1), on(184, 88, 1), on(178, 110, 1)], 13), ([(-352, 30, .4), (-350, 24, 22), tl(-346, 60), tl(-352, 110), tl(-344, 160), tl(-356, 215), tl(-350, 262), (-352, -14, 24)], 20), ([(-214, 34, .4), (-212, 27, 12), tl(-206, 60, 1.2, lie), tl(-214, 88, 1.2, lie), tl(-206, 122, 1.2, lie)], 13)]
    for k, (q, n) in enumerate(runs): creeper(K, np.array(q, float), v, 20 + k, int(n * .50))


def hulk():
    K = Kit(); r = _hold(K); _nose(K, r); _cone(K, r); _cowling(K); _tanks(K); _floor(K); _bulkhead(K); _inside(K); K.rest(); K.deform(lie); lay_straps(K)
    n = K.mark(); _boom(K); K.rest(); K.deform(blie, n)
    for q in K.parts:
        if 'decal_o' in q: q['decal_o'] = blie(q['decal_o'][None])[0]; q['decal_u'] = POSE @ BR @ q['decal_u']; q['decal_v'] = POSE @ BR @ q['decal_v']
    m = K.mark(); _gearbox(K); x = K.part(seed=46); put(K, m, (-30, 0, 135), 40, HL)
    for s, R, d in ((1, None, (0, 0, 0)), (-1, geo.rot('z', -4) @ geo.rot('y', 7.5) @ geo.rot('x', 9), (2, -2.5, -8.0))):
        m = K.mark(); _engine(K, s, K.part(seed=48 + s)); put(K, m, (86, s * 15.2, 140), 34, R, d); m = K.mark(); _pipe(K, s, x); put(K, m, (24, s * 24, 140), 30, None if s > 0 else geo.rot('x', 26) @ geo.rot('z', 12), (0, 0, 0) if s > 0 else (4, -5, -9))
    c, tips = _hub(K); _blades(K, tips); _cockpit(K); _gear(K); _outside(K); _jungle(K); K.deform(lambda V: np.column_stack([V[:, 0], V[:, 1], np.clip(V[:, 2], .25, TOP)])); return K


# ---------------------------------------------------------------- materials
def _soot(P, S):
    o = np.zeros(len(P), np.float32); n = M.nz(P, .09, 3, 601); st = M.nz(P, (.35, .35, .05), 3, 602)
    for x, y, z, r, h, k in S:
        dz = P[:, 2] - z; w = r * (1 + .5 * np.clip(dz / h, 0, 1)) * (1 + .35 * n); d = np.hypot(P[:, 0] - x, P[:, 1] - y) / w; o = np.maximum(o, k * smoothstep(1.15, .35, d) * smoothstep(-r * .55, r * .1, dz) * smoothstep(h * (1 + .5 * st), h * .1, dz))
    return o


def scorched(c, od, heat, soot, alu=False, fields=True, chip=1.0, dirt=1.0):
    """sheet metal at the edge of a fire. heat 0..1: olive paint - browned - charred black rim - bare burnt metal (chalky aluminium, or scale and red
    rust going to buff). The borders between the stages are crisp; flakes, pits, runs under the bolts and scratches carry the close view"""
    P, N = c.P, c.N; F = M.Fields(c, c.d) if fields else None; up = np.clip(N[:, 2], 0, 1); wall = 1 - np.abs(N[:, 2]); n1 = M.nz(P, .022, 3, 611); n2 = M.nz(P, .10, 4, 612); n3 = M.nz(P, .55, 4, 613); n4 = M.nz(P, 2.4, 2, 614); drip = M.nz(P, (.45, .45, .022), 4, 615); g = F.groove if F is not None else 0 * n1; riv = F.rivet if F is not None else g
    e = M.edge_wear(c, .5) * smoothstep(-.25, .25, n3) * (1 - part_param(c, 'noedge')); h = heat + .34 * n1 + .17 * n2 + .09 * n3 + .05 * n4 + .08 * drip * wall
    # paint: chalked olive, dirt runs, chips down to the primer and metal
    pc = np.asarray(od) * (1 + .10 * n2 + .07 * n3)[:, None]; pc = mix(pc, pc * 1.22 + .045, np.clip(.35 + .5 * up + .6 * n1, 0, 1)); pc = mix(pc, pc * _c(.66, .60, .52), smoothstep(.0, .5, drip) * wall * .7 * dirt); ch = smoothstep(.34, .40, n3 * .8 + .35 * n4 + .30 * e + .10 * n1 - .05) * chip; metalc = _c(.50, .49, .46) if alu else mix(_c(.33, .19, .12), _c(.45, .29, .18), n4 + .5); pc = mix(pc, metalc, ch * .85)
    # browned and blistered, then the charred rim
    a1 = smoothstep(.27, .40, h); pc = mix(pc, mix(_c(.235, .19, .125), _c(.15, .12, .09), n3 + .5), a1 * .9); a2 = smoothstep(.40, .46, h); pc = mix(pc, _c(.085, .078, .070) * (1 + .5 * n4[:, None]), a2 * .92)
    # bare metal
    if alu:
        t = np.clip(.5 + .9 * n2 + .5 * n3, 0, 1); b = mix(_c(.385, .38, .36), _c(.595, .59, .565), t); b = mix(b, _c(.43, .375, .30), smoothstep(.05, .5, n1 + .5 * n2 + .3 * drip) * .6); fl = smoothstep(.10, .16, n3 + .35 * n4 + .3 * n2); b = mix(b, b * .70, fl * .6); b = mix(b, _c(.68, .675, .64), smoothstep(.30, .62, n3 * .6 + .55 * n4 + .35 * up) * .55); b = mix(b, _c(.20, .19, .175), smoothstep(.02, -.30, n1 + .35 * n2 + .25 * drip) * .45)
    else:
        t = np.clip(.5 + .8 * n2 + .7 * n3, 0, 1); b = mix(_c(.270, .178, .130), _c(.430, .290, .205), t); b = mix(b, _c(.535, .430, .335), smoothstep(-.05, .50, n1 * .7 + .55 * n2 + .50 * up - .06) * .70); b = mix(b, _c(.47, .275, .145), smoothstep(.22, .44, n3 + .4 * n4 - .3 * n1) * .45); fl = smoothstep(.20, .26, -n3 * .8 + .35 * n4 + .5 * n2); b = mix(b, _c(.165, .135, .118), fl * .70)          # mill scale still sitting in sharp-edged flakes
        b = mix(b, b * _c(.62, .52, .46), smoothstep(.05, .5, drip) * wall * .6)
    a3 = smoothstep(.485, .515, h + .03 * n4); col = mix(pc, b, a3); lip = smoothstep(.05, 0, np.abs(h - .485)) * (1 - a3 * .3)
    pit = smoothstep(.36, .46, n4 + .2 * n3) * a3; col = mix(col, col * .55, pit * .6)
    # joints, bolt heads and the runs below them, edges rubbed by weather and boots
    col = mix(col, col * .38, g * .85); col = mix(col, _c(.17, .115, .08), np.clip(riv * 6, 0, 1) * (1 - np.clip(riv * 2.2 - .5, 0, 1)) * .8); col = mix(col, _c(.40, .27, .19) * (1 + .3 * n4[:, None]), np.clip(riv * 2 - .7, 0, 1) * .75); col = mix(col, (_c(.66, .65, .62) if alu else _c(.47, .29, .18)) * (1 + .2 * n4[:, None]), e * .55)
    cr = smoothstep(.012, .004, np.abs(M.nz(P, (.09, .09, .5), 2, 616))) * smoothstep(.1, .3, n2); col = mix(col, col * 1.45 + .05, cr * .5)                    # scratches
    so = np.clip(soot * (1 + .55 * n2 + .3 * n3) - .06 * up, 0, 1); col = mix(col, _c(.070, .066, .062) * (1 + .45 * n3[:, None]), so * .90)
    ash = smoothstep(.72, .96, up) * smoothstep(.04, .34, n2 + .5 * n3 + .2 * n1) * a3 * (.55 if alu else .40); col = mix(col, _c(.57, .55, .51) * (1 + .12 * n4[:, None]), ash)
    ht = .05 * a3 * n3 + .05 * fl * a3 - .07 * pit + .05 * lip + .025 * n4 + (F.h + .30 * np.sqrt(np.clip(riv, 0, 1)) if F is not None else 0) - .035 * ch * (1 - a3) + .03 * ash
    met = np.clip((a3 * (.38 if alu else .06) + ch * (1 - a3) * (.5 if alu else .1)) * (1 - so) * (1 - ash), 0, 1); r = np.clip(.60 + .10 * n3 + .22 * a1 + (.05 if not alu else -.08) * a3 + .3 * so + .12 * ash, .35, 1)
    return dict(color=np.clip(M.ao_tint(col, c, .42), 0, 1), rough=r, metal=met, height=ht)


def _mixout(a, b, t):
    o = {}
    for k in ('color', 'rough', 'metal', 'height'): o[k] = a[k] * (1 - (t[:, None] if k == 'color' else t)) + b[k] * (t[:, None] if k == 'color' else t)
    return o


def _faded(im, a=.85): im = im.copy(); h, w = im.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]; im[..., 3] *= np.clip(a + .25 + .9 * fbm(xx * .03, yy * .03, 2.0, 4, seed=17), 0, 1); return im


def burnt_mats():
    """what the UH-1 wreck is made of too: chalky aluminium, burnt steel, magnesium ash, slag, ash floor, honeycomb, creeper"""
    OD = _c(.215, .212, .142); nz = M.nz; ao_tint = M.ao_tint
    fl = lambda col, r=.9, m=0.: (lambda c: dict(color=np.clip(np.asarray(col) * (1 + .5 * nz(c.P, .4, 3, 9)[:, None]), 0, 1), rough=np.full(c.n, r), metal=np.full(c.n, m), height=.05 * nz(c.P, 1.2, 2, 10)))
    def bare(c, F=None):
        """aluminium after the fire: grey oxide with brown heat stains, soot that ran up from the openings, white ash on ledges"""
        P, N = c.P, c.N; n1 = nz(P, .02, 4, 601); n2 = nz(P, .10, 4, 602); n3 = nz(P, .7, 4, 603); up = np.clip(N[:, 2], 0, 1)
        col = mix(_c(.25, .245, .237), _c(.50, .492, .475), smoothstep(-.45, .5, n1 * .7 + n2 * .6)); col = mix(col, _c(.315, .265, .215), smoothstep(.05, .5, nz(P, .045, 4, 604)) * .5); col *= (1 + .16 * n3)[:, None]
        so = smoothstep(-.12, .42, nz(P, (.045, .045, .011), 4, 605) + .10 * n2 + .0032 * (P[:, 2] - 66)) * (1 - .75 * up); so = np.maximum(so, .55 * smoothstep(.0, .5, nz(P, .16, 5, 607)) * up); col = mix(col, M.BLACK * 1.4, so * .76)
        a = smoothstep(.45, .95, up) * smoothstep(.02, .30, nz(P, .23, 5, 608) + .25 * n1); col = mix(col, _c(.54, .53, .51) * (1 + .14 * n3[:, None]), a * .38)
        fk = nz(P, (.26, .26, .17), 5, 617) * .8 + .22 * nz(P, 1.3, 3, 620) + .75 * nz(P, .033, 3, 621) - .10; fl_ = smoothstep(.17, .27, fk) * (1 - .5 * up); col = mix(col, mix(_c(.125, .115, .098), _c(.20, .185, .15), n3 * .5 + .5), fl_ * .60); lip = np.exp(-((fk - .19) / .03) ** 2); col = mix(col, _c(.56, .55, .53), lip * .22)      # scabs of blistered paint, in clusters
        sc = smoothstep(.05, .015, np.abs(nz(P, (.9, .9, .25), 2, 618))) * smoothstep(.05, .4, nz(P, .06, 3, 619)); col = mix(col, _c(.60, .60, .59), sc * .4)
        run = smoothstep(.22, .6, nz(P, (.42, .42, .022), 3, 606)) * (1 - np.abs(N[:, 2])); col = mix(col, col * _c(.60, .52, .44), run * .6); h = .06 * n3 + .05 * n2 + .07 * fl_ + .55 * np.abs(nz(P, .055, 3, 609)) + .22 * np.abs(nz(P, (.10, .10, .22), 3, 610)); g = np.zeros(c.n)
        if F is not None: h = h + F.h; g = F.groove; col = mix(col, col * .42, np.clip(g + .35 * F.rivet, 0, 1) * .8); col *= (.93 + .14 * F.tone)[:, None]
        return dict(color=np.clip(M.ao_tint(col, c, .5), 0, 1), rough=np.clip(.80 + .1 * so + .06 * n3 - .12 * smoothstep(.2, .6, n2), .3, 1), metal=np.clip(.34 * (1 - so) * (1 - a), 0, 1), height=h)
    def inner(c):
        o = bare(c, M.Fields(c, c.d)); P = c.P; s = smoothstep(-.35, .35, nz(P, .03, 4, 621) + .008 * (P[:, 2] - 62)); o['color'] = mix(o['color'], M.BLACK * (1.6 + .6 * nz(P, .5, 3, 622)[:, None]), s * .74); o['metal'] *= 1 - s; t = smoothstep(-200, -230, P[:, 0]); o['color'] = mix(o['color'], _c(.33, .34, .20), t * .7); return o
    def beam(c): o = bare(c); e = M.edge_wear(c, .5) * smoothstep(-.2, .3, nz(c.P, .5, 3, 631)); o['color'] = mix(o['color'], _c(.52, .515, .50), e * .5); return o
    def rust(c): return M.burnt(c, OD, k=1.35, ash=.35, rustc=1.1, fields=False)
    def beamr(c): return _mixout(bare(c), rust(c), smoothstep(-.1, .2, nz(c.P, .08, 3, 641)))
    def steel(c): o = M.steel(c, _c(.27, .262, .25), .55, .7, .35); r = smoothstep(-.12, .35, nz(c.P, .13, 4, 651) + .25 * nz(c.P, .9, 3, 652)); return _mixout(o, rust(c), r * .7)
    def mag(c, k=1.0): P = c.P; n = nz(P, .12, 4, 671); f = nz(P, .9, 4, 672); col = mix(_c(.30, .29, .275), _c(.79, .785, .765), smoothstep(-.2, .45, n + .45 * f)); cr = smoothstep(.06, .015, np.abs(nz(P, .5, 3, 673))); col = mix(col, col * .45, cr * .6); return dict(color=np.clip(M.ao_tint(col, c, .5), 0, 1), rough=.95 + 0 * n, metal=0 * n, height=.22 * f - .12 * cr)
    def mago(c): o = mag(c); b = bare(c); return _mixout(b, o, smoothstep(-.18, .12, nz(c.P, .07, 4, 681) + .02 * nz(c.P, 1., 2, 682)))
    def melt(c): P = c.P; n = nz(P, .22, 4, 691); f = nz(P, 1.0, 3, 692); d = smoothstep(.0, .45, f * .5 + n); return dict(color=np.clip(M.ao_tint(mix(_c(.43, .43, .425), _c(.17, .165, .155), d), c, .4), 0, 1), rough=.42 + .4 * d, metal=.6 - .45 * d, height=.16 * n + .05 * f)
    def floor(c):
        P = c.P; F = M.Fields(c, c.d); n = nz(P, .05, 4, 701); f = nz(P, .5, 4, 702); g = nz(P, 1.8, 3, 703); col = mix(_c(.085, .08, .076), _c(.40, .39, .37), smoothstep(-.25, .4, n + .45 * f)); col = mix(col, _c(.70, .69, .67), smoothstep(.32, .6, nz(P, .04, 4, 704) + .2 * f) * .8); col = mix(col, _c(.32, .20, .13), smoothstep(.25, .5, nz(P, .16, 3, 705)) * .6); col = mix(col, M.BLACK, F.groove * .4); return dict(color=np.clip(M.ao_tint(col, c, .5) * (1 + .3 * g[:, None]), 0, 1), rough=.95 + 0 * n, metal=0 * n, height=.24 * f + .12 * g + .5 * F.h)
    def comb(c): P = c.P; u, v, w, h = M.uv(c); q = np.stack([u * 1.6, v * 1.6], 1); a = np.sin(q[:, 0] * 2) * np.sin(q[:, 0] + 1.732 * q[:, 1]) * np.sin(q[:, 0] - 1.732 * q[:, 1]); k = smoothstep(-.05, .15, a); return dict(color=mix(_c(.44, .43, .40), _c(.05, .048, .045), k), rough=.8 + 0 * u, metal=.3 * (1 - k), height=-.4 * k)
    def rag(c): o = M.fabric(c, _c(.15, .143, .13), 1.4); P = c.P; o['color'] = mix(o['color'], _c(.50, .485, .46), smoothstep(.05, .4, nz(P, .15, 4, 741)) * .7); return o
    def edge(c): o = bare(c); o['color'] = mix(o['color'], _c(.50, .495, .48), .12); return o
    def leaf(c): u, v, w, h = M.uv(c); a, b = u / w, v / h - .5; n = M.nz(c.P, .25, 3, 471); col = mix(_c(.13, .20, .055), _c(.30, .36, .12), n + .5); vein = np.maximum(smoothstep(.05, .02, np.abs(b)), .7 * smoothstep(.09, .03, np.abs((a * 5 - np.abs(b) * 4) % 1 - .5) * .5)); return dict(color=mix(col, col * 1.5, vein * .5), rough=.62 + 0 * n, metal=0 * n, height=-.08 * vein)
    return dict(beam=beam, beamr=beamr, rust=rust, steel=steel, mag=mag, mago=mago, melt=melt, floor=floor, comb=comb, rag=rag, edge=edge, inner=inner, leaf=leaf, stem=fl(_c(.22, .19, .11)), black=fl((.045, .043, .041), .85))


GREEN, GREEN2, TAN, BELLY = _c(.262, .300, .195), _c(.205, .240, .155), _c(.385, .345, .225), _c(.47, .545, .56)           # the flyable machine's scheme
SOOT = [(w, s * 47, 103, 11, 34, .85) for w, s in PORT] + [(127, 47, 104, 32, 34, .9), (214, 44, 118, 24, 26, .8), (214, -44, 118, 24, 26, .8), (262, 24, 116, 26, 30, .8), (262, -24, 116, 26, 30, .8), (-160, 40, 100, 12, 34, .8), (-160, -40, 100, 12, 34, .8), (-190, 10, 118, 46, 40, .7), (-60, 54, 70, 40, 46, .9), (-20, 46, 116, 40, 20, .7), (30, 44, 118, 30, 20, .7), (90, -44, 116, 34, 22, .8)]


def rested(c):
    """the texels where they were on the intact machine"""
    P = c.P.copy()
    if not any('rest' in q for q in c.chart_info): return c
    u, v, w, h = M.uv(c)
    for k in np.unique(c.chart):
        q = c.chart_info[k].get('rest')
        if q is None: continue
        s = np.nonzero(c.chart == k)[0]; U, V, G = q; a, b = np.clip(u[s] / w[s], 0, 1), np.clip(v[s] / h[s], 0, 1); i = np.clip(np.searchsorted(U, a, side='right') - 1, 0, len(U) - 2); j = np.clip(np.searchsorted(V, b, side='right') - 1, 0, len(V) - 2); f, g = ((a - U[i]) / (U[i + 1] - U[i]))[:, None], ((b - V[j]) / (V[j + 1] - V[j]))[:, None]; P[s] = (G[i, j] * (1 - f) + G[i + 1, j] * f) * (1 - g) + (G[i, j + 1] * (1 - f) + G[i + 1, j + 1] * f) * g
    o = copy.copy(c); o.P = P.astype(np.float32); return o


def shaders():
    hs = burnt_mats(); nz = M.nz; at = lambda f: (lambda c: f(rested(c))); par = lambda c, k: np.array([p.get(k, 0.) if np.isscalar(p.get(k, 0.)) else 1. for p in c.parts], np.float32)[c.part]
    def scheme(c):
        P, N = c.P, c.N; Q = np.stack([P[:, 0], np.abs(P[:, 1]), P[:, 2]], 1); b = mix(GREEN, GREEN2, smoothstep(.02, .10, M.blotch(Q, 301))); b = mix(b, TAN, smoothstep(.19, .27, M.blotch(Q, 302))); e = smoothstep(-.42, -.60, N[:, 2] + .05 * nz(P, .05, 3, 303)) * (P[:, 2] < 130); b = mix(b, BELLY * .82, e); y = b.mean(1, keepdims=True); return (y + (b - y) * .80) * .88             # two dry seasons in the open
    def heat(P):
        x, z = P[:, 0], P[:, 2]; f = smoothstep(-320, -186, x) * .90 + .08; f *= 1 - .86 * smoothstep(182, 226, x) * smoothstep(92, 68, z); f *= 1 - .28 * smoothstep(-50, -115, x) * smoothstep(74, 46, z); return f * (1 - .22 * smoothstep(66, 42, z))
    def wash(c, o):
        """soil splashed on the lowest foot, moss on ledges: in the place where it lies now"""
        P = c.P; n = nz(P, .16, 4, 801); f = nz(P, .9, 3, 802); free = 1 - .75 * par(c, 'loose'); lo = smoothstep(20, 2, P[:, 2] + 7 * n) * .8 * free; o['color'] = mix(o['color'], mix(_c(.26, .215, .155), _c(.17, .135, .095), f + .5), lo); o['rough'] = np.maximum(o['rough'], .9 * lo); o['metal'] = o['metal'] * (1 - lo); o['height'] = o['height'] + .05 * lo * f; return M.moss(c, o, .34 * free, zref=0, h=38)
    def edges(c):
        """distance to the nearest torn or cut edge of the sheet, and the rings the portholes sat in"""
        d, g = np.full(c.n, 99., np.float32), np.full(c.n, 99., np.float32); u, v, w, h = M.uv(c)
        for k in np.unique(c.chart):
            q = c.chart_info[k].get('cut')
            if not q: continue
            s = np.nonzero(c.chart == k)[0]; Q = np.stack([u[s], v[s]], 1)
            for p, ring in q: m = np.nonzero(((Q > p.min(0) - 16) & (Q < p.max(0) + 16)).all(1))[0]; e = _dist(Q[m], p); t = s[m]; (g if ring else d)[t] = np.minimum((g if ring else d)[t], e)
        return d, g
    def alu(r, P, F, k, so, dirt=1.0):
        """bare aluminium after the fire, sheet by sheet: grey oxide, pale where it burnt clean, brown over the frames, ash on ledges"""
        N = r.N; up = np.clip(N[:, 2], 0, 1); wall = 1 - np.abs(N[:, 2]); n1, n2, n3, n4 = nz(P, .017, 4, 901), nz(P, .085, 4, 902), nz(P, .6, 4, 903), nz(P, 2.2, 2, 904); st = nz(P, (.30, .30, .02), 4, 905)
        t = np.clip(.42 + 1.1 * n1 + .55 * n2 + .55 * (F.tone - .5) + .9 * (k - .80), 0, 1); col = mix(_c(.265, .258, .247), _c(.62, .61, .585), t); col = mix(col, _c(.375, .295, .215), smoothstep(.02, .42, nz(P, .034, 4, 906) + .25 * st * wall) * .62); col = mix(col, _c(.16, .145, .125), smoothstep(.12, .22, n3 * .45 + .60 * n2 + .22 * n4 + .5 * n1 - .30 * t + .04) * (.25 + .45 * smoothstep(-.1, .3, nz(P, .03, 3, 908))))
        col = mix(col, _c(.70, .695, .67), smoothstep(.22, .55, n3 * .5 + .5 * n2 + .35 * n1 + .30 * up) * .55); col = col * (1 + .10 * n3 + .05 * n4)[:, None]; col = mix(col, col * _c(.60, .52, .42), smoothstep(.10, .5, st) * wall * .55 * dirt); return col, dict(n1=n1, n2=n2, n3=n3, n4=n4, st=st, up=up, wall=wall)
    def skin(c, h=None, base=None, sootk=1.0):
        r = rested(c); P = r.P; F = M.Fields(r, r.d); k = heat(P) if h is None else h; k = np.where((par(c, 'loose') > 0) & (h is None), .12 + .55 * smoothstep(60, 104, P[:, 2] + 14 * nz(P, .05, 3, 931)), k); b = scheme(r) if base is None else base; bm = par(c, 'boom'); d, ring = edges(c)
        for p in np.unique(c.part):
            for x, w in c.parts[p].get('bands', ()): s = c.part == p; b[s] = mix(b[s], _c(.36, .085, .06), (np.abs(P[s, 0] - x) < w) * .85)
            if c.parts[p].get('top'): s = c.part == p; b[s] = mix(b[s], _c(.36, .085, .06), (P[s, 2] > 189) * .85)
        a, n = alu(r, P, F, k, None); n1, n2, n3, n4, st, up, wall = (n[q] for q in ('n1', 'n2', 'n3', 'n4', 'st', 'up', 'wall')); g, rv = F.groove, F.rivet
        fr = np.abs((P[:, 0] + 123 + 10.45) % 20.9 - 10.45); ghost = smoothstep(2.6, .8, fr + .8 * n3) * (P[:, 0] > -125) * (P[:, 0] < 189) * (bm == 0) * (h is None)                  # paint and grime held longest over the frames
        q = k + .34 * n1 + .16 * n2 + .08 * n3 + .04 * n4 + .10 * (F.tone - .5) + .07 * st * wall - .13 * ghost + .30 * smoothstep(9, 0, d) * smoothstep(.10, .55, k) - .16 * smoothstep(3.4, 2.2, ring)
        # paint: chalked and dirty, brown and blistered next to the fire, then char, then bare metal with crisp borders
        pc = b * (1 + .09 * n2 + .06 * n3 + .10 * (F.tone - .5))[:, None]; pc = mix(pc, pc * _c(1.16, 1.13, 1.06) + .025, np.clip(.3 + .5 * up + .7 * n1, 0, 1) * .8); pc = mix(pc, pc * _c(.58, .52, .43), np.clip(smoothstep(-.05, .5, st) * wall * .8 + smoothstep(-.1, .5, nz(P, .05, 4, 907)) * .45, 0, .85)); ch = smoothstep(.40, .46, n3 * .8 + .35 * n4 + .12 * n1 + .10 * np.clip(rv + g, 0, 1)); pc = mix(pc, _c(.50, .50, .48), ch * .75)
        a1 = smoothstep(.24, .42, q); pc = mix(pc, mix(_c(.25, .195, .125), _c(.145, .115, .085), n3 + .5), a1 * .92); a2 = smoothstep(.42, .49, q); pc = mix(pc, _c(.078, .070, .062) * (1 + .5 * n4[:, None]), a2 * .94); a3 = smoothstep(.525, .555, q); col = mix(pc, a, a3); lip = smoothstep(.05, 0, np.abs(q - .53)) * (1 - a3 * .4)
        col = mix(col, _c(.20, .155, .11), ghost * a3 * .45); col = mix(col, col * .30, g * .85); col = mix(col, col * .42, np.clip(rv * 5, 0, 1) * (1 - np.clip(rv * 1.7 - .3, 0, 1)) * .75); col = mix(col, col * 1.18 + .02, np.clip(rv * 1.7 - .6, 0, 1) * .6)
        # soot: tongues that ran up from every opening, a film on the boom, black under the belly
        so = _soot(P, SOOT) * (h is None) * sootk * (1 - .6 * par(c, 'loose')); halo = smoothstep(15, 2.5, d + 7 * n2) * smoothstep(-.35, .25, n1 + .5 * n2) * .72; film = smoothstep(-410, -236, P[:, 0]) * smoothstep(-.45, .45, nz(P, (.010, .07, .07), 4, 615)) * .80 * bm; low = smoothstep(-.30, -.8, r.N[:, 2]) * .6 * (1 - bm); so = np.clip(np.max([so * 1.15, halo * (k > .3), film, low], 0) * (1 + .5 * n2 + .35 * n3) + .10 * st * wall * (so > .1), 0, 1); col = mix(col, _c(.052, .048, .044) * (1 + .5 * n3[:, None]), so * .93)
        # torn edges: melted, thin and bright, blued just behind; the rings of the portholes with their screws
        m = smoothstep(1.3, .3, d + 1.1 * np.abs(n3) + .5 * n4) * (k > .2); col = mix(col, _c(.52, .505, .475) * (1 + .4 * n3[:, None]), m * (.18 + .62 * smoothstep(-.05, .3, nz(P, .11, 3, 909)))); rg = smoothstep(2.7, 2.4, ring); u, v, w_, h_ = M.uv(c); sc = rg * smoothstep(.55, .3, np.hypot(ring - 1.35, (((u + v) * .7) % 2.2) - 1.1)); col = mix(col, col * .62 + _c(.05, .045, .04), rg * .75); col = mix(col, _c(.42, .41, .39), sc * .7); col = mix(col, col * .25, smoothstep(.35, .1, np.abs(ring - 2.65)) * .8)
        ash = smoothstep(.72, .96, up) * smoothstep(.0, .32, n2 + .5 * n3 + .2 * n1) * a3 * .5 * (1 - .5 * so); col = mix(col, _c(.62, .605, .57) * (1 + .12 * n4[:, None]), ash); e = M.edge_wear(c, .4) * smoothstep(-.2, .3, n3) * (c.n > 0) * .35; col = mix(col, _c(.55, .54, .52), e * a3)
        hgt = F.h * .9 + .05 * a3 * n3 + .05 * lip + .03 * n4 - .03 * ch + .28 * rg + .12 * sc - .06 * smoothstep(.12, .20, n3 * .45 + .6 * n2) * a3 + smoothstep(.25, .6, k) * (.55 * np.abs(nz(P, .055, 3, 609)) + .22 * np.abs(nz(P, (.10, .10, .22), 3, 610))) + .30 * m * n4; met = np.clip((a3 * .34 + ch * (1 - a3) * .5) * (1 - so) * (1 - ash) + m * .3, 0, 1); rough = np.clip(.62 + .08 * n3 + .20 * a1 - .10 * a3 + .28 * so + .10 * ash, .35, 1)
        cz = np.exp(-((P[:, 0] + 262) / 22) ** 2) * bm
        if cz.max() > .02: q1 = P[:, 0] * .36 + .26 * (P[:, 2] - 112) + 3.5 * nz(P, .05, 3, 641); q2 = P[:, 0] * .40 - .30 * (P[:, 2] - 112) + 3.5 * nz(P, .05, 3, 645); w_ = smoothstep(-.15, .15, nz(P, .04, 3, 644)); rd = (1 - np.abs(np.sin(q1))) ** 1.5 * w_ + (1 - np.abs(np.sin(q2))) ** 1.5 * (1 - w_); hgt = hgt + cz * .8 * rd; br = smoothstep(.70, .95, rd * .75 + .75 * nz(P, .35, 5, 642) + .35 * cz) * smoothstep(.02, .25, nz(P, .10, 4, 643) + .22 * cz); col = mix(col, _c(.40, .40, .385), br * .65)
        return wash(c, dict(color=np.clip(M.ao_tint(col, c, .45), 0, 1), rough=rough, metal=met, height=hgt))
    cowl = lambda c: skin(c, .66 + .22 * smoothstep(-110, 40, rested(c).P[:, 0]))
    def tank(c): P = rested(c).P; l = P[:, 1] > 0; return skin(c, np.where(l, .86, .30 + .34 * smoothstep(-90, 60, P[:, 0]) + .10 * smoothstep(60, 84, P[:, 2])))
    def gear(c):
        P = c.P; o = scorched(c, _c(.265, .295, .24), .30 + .34 * smoothstep(-20, 30, P[:, 1]) + .12 * nz(P, .06, 3, 911), .75 * smoothstep(-.2, .35, nz(P, (.07, .07, .03), 4, 912)), fields=False); y = o['color'].mean(1, keepdims=True); o['color'] = (y + (o['color'] - y) * .50) * .72; return wash(c, o)
    def hot(c):
        """engine casings: heat-tinted steel under soot, brown oxide in the flanges"""
        P = c.P; n, f, g = nz(P, .10, 4, 921), nz(P, .55, 4, 922), nz(P, 2.2, 2, 923); col = mix(_c(.205, .195, .185), _c(.36, .345, .32), np.clip(.5 + n + .5 * f, 0, 1)); col = mix(col, _c(.29, .195, .135), smoothstep(-.02, .32, nz(P, .16, 4, 924) + .3 * f) * .72); col = mix(col, _c(.23, .20, .235), smoothstep(.12, .4, nz(P, .05, 3, 925)) * .4); so = smoothstep(.0, .45, nz(P, (.06, .06, .05), 4, 926) + .2 * f - .2 * c.N[:, 2]) * .85; col = mix(col, _c(.055, .05, .046), so); e = smoothstep(.2, .7, c.edge) * smoothstep(-.2, .3, f); col = mix(col, _c(.47, .44, .40), e * .4)
        return dict(color=np.clip(M.ao_tint(col, c, .55), 0, 1), rough=np.clip(.62 + .25 * so + .08 * f, .3, 1), metal=np.clip(.5 * (1 - so), 0, 1), height=.05 * f + .03 * g)
    def panel(c):
        """instrument faces: burnt-out holes with their rims, some still with a cracked dial, ash-grey paint"""
        o = hs['beam'](c); u, v, w, h = M.uv(c); n, f = nz(c.P, .12, 4, 711), nz(c.P, .8, 3, 712); o['color'] = mix(o['color'], mix(_c(.105, .098, .09), _c(.33, .32, .30), smoothstep(.05, .4, n + .4 * f)), .8); o['metal'] = o['metal'] * .3
        for p in np.unique(c.part):
            L_ = c.parts[p].get('dials', ()); s = (c.part == p) & (np.maximum(w, h) > 17) & (np.minimum(w, h) > 9)
            for i, (a, b, q) in enumerate(L_): d = np.hypot(u - a, v - b); hole = s & (d < q * .80); rim = s & (d >= q * .80) & (d < q * 1.12); dial = i % 3 == 1; o['color'][hole] = _c(.30, .285, .255) * (1 + .4 * f[hole][:, None]) if dial else _c(.010, .010, .010); o['color'][rim] = _c(.27, .255, .235); o['height'] = np.where(hole, -.25 if dial else -.6, np.where(rim, .3, o['height'])); o['rough'] = np.where(hole, .55 if dial else 1., o['rough'])
        return o
    def shard(c): u, v, w, h = M.uv(c); n = nz(c.P, .35, 4, 731); return dict(color=mix(_c(.055, .052, .045), _c(.16, .15, .125), np.clip(.4 + n, 0, 1)), rough=.16 + .3 * np.clip(.4 + n, 0, 1), metal=0 * n, height=.15 * n)
    def tyre(c):
        P = c.P; u, v, w, h = M.uv(c); n, f, g = nz(P, .22, 4, 51), nz(P, .9, 3, 52), nz(P, 2.6, 2, 53); t = v / h; col = _c(.070, .067, .063) * (1 + .4 * n + .25 * f)[:, None]; gv = np.max([smoothstep(.022, .012, np.abs(t - q)) for q in (.44, .5, .56)], 0); sh = (np.abs(t - .5) > .13) & (np.abs(t - .5) < .215); bl = sh * smoothstep(.36, .30, np.abs((u / 1.9) % 1 - .5)); k = smoothstep(.05, .28, n + .3 * f + .12); cord = np.cos((u + v) * 5) * np.cos((u - v) * 5); col = mix(col, _c(.36, .345, .32) * (1 + .25 * g[:, None]), k * .55); col = mix(col, _c(.29, .17, .10), k * smoothstep(-.1, .5, cord) * .35); cr = smoothstep(.05, .012, np.abs(nz(P, .55, 3, 54))) * (1 - k); col = mix(col, col * .4, cr * .7)
        return (lambda o: o)(dict(color=np.clip(M.ao_tint(col, c, .5), 0, 1), rough=.92 + .05 * f, metal=0 * n, height=.05 * n - .2 * gv * (1 - k) + .09 * bl * (1 - k) - .14 * cr + .06 * cord * k + .05 * g * k))
    def rotor(c, hot):
        """blade: grey paint over the pocket seams, yellow tip, burnt towards the break"""
        P = c.P; v, u, h, w = M.uv(c); o = M.paint(c, np.broadcast_to(_c(.245, .262, .268), (c.n, 3)), rough=.6, wear=1.3, fade=.5, dirt=1.2, fields=False, chip_to=_c(.52, .53, .52)); e = np.minimum(u, w - u) if w.max() < 60 else u; big = w > 90; yel = big * smoothstep(11, 10.6, u) * (hot == .1); o['color'] = mix(o['color'], _c(.60, .45, .11) * (.8 + .3 * nz(P, .3, 3, 721)[:, None]), yel * .85); sm = big * smoothstep(.14, .06, np.abs((u / 14.) % 1 - .5) * 14 - 0) * (np.abs(v / h - .5) > .10); o['color'] = mix(o['color'], o['color'] * .45, sm * .8); o['height'] = o['height'] - .10 * sm; le = smoothstep(.07, .035, np.abs(v / h - .5)); o['color'] = mix(o['color'], _c(.42, .42, .41), le * smoothstep(-.3, .3, nz(P, .2, 3, 722)) * .8)
        t = u / w; k = (np.where(big, 1.0 * smoothstep(.45, .95, t), 0) if hot < .5 else np.full(c.n, .72)) + .45 * nz(P, .04, 4, 723) + .14 * nz(P, .5, 3, 724); o = _mixout(o, dict(color=_c(.075, .07, .064) * (1 + .5 * nz(P, .8, 3, 725)[:, None]), rough=np.full(c.n, .9), metal=np.zeros(c.n), height=.12 * nz(P, .7, 4, 726)), smoothstep(.22, .42, k)); return M.moss(c, _mixout(o, hs['beam'](c), smoothstep(.50, .58, k)), .3, h=80)
    def inner(c): return hs['inner'](rested(c))
    flat = lambda col, r: (lambda c: dict(color=np.clip(np.asarray(col) * (1 + .4 * nz(c.P, .5, 3, 9)[:, None]), 0, 1), rough=np.full(c.n, r), metal=np.zeros(c.n), height=.04 * nz(c.P, 1., 2, 10)))
    keep = {k: hs[k] for k in ('beam', 'beamr', 'rust', 'steel', 'mag', 'mago', 'melt', 'comb', 'rag', 'edge', 'black', 'stem')}
    return dict(keep, leaf=lambda c: (lambda o: dict(o, color=o['color'] * _c(.74, .66, .62)))(hs['leaf'](c)), steelr=hot, panel=panel, shard=shard, floor=at(hs['floor']), skin=skin, cowl=cowl, tank=tank, inner=inner, gear=gear, gearp=lambda c: M.paint(c, _c(.265, .295, .24), wear=1.3, fields=False, rust=.3), tyre=tyre, blade=lambda c: rotor(c, 0), bladet=lambda c: rotor(c, .1), tblade=lambda c: rotor(c, .2), bladeb=lambda c: rotor(c, 1), spar=lambda c: wash(c, hs['beam'](c)), sootp=flat(_c(.045, .043, .04), .92), dark=flat(_c(.030, .029, .027), .95))


def ladder(K, targets, drops=(1.0, .45, .25)):
    """like Kit.lods, but the far levels let go of small parts later, so that blades, fin and mast stay in the outline"""
    out = []
    for k, (tg, dr) in enumerate(zip(targets, drops)):
        lo, hi = .02, 40.0
        for _ in range(11): t = np.sqrt(lo * hi); lo, hi = (t, hi) if len(K.mesh_count(k + 1, t, dr)) > tg else (lo, t)
        out.append(K.mesh(k + 1, hi, dr))
    return out


def spec(hulls, targets=(12000, 4400, 975)):
    import mv_geo as MG
    K = hulk(); m0 = K.mesh(0, TOL0, 0.)
    return dict(lods=[m0] + (ladder(K, targets) if targets else []), lod_thresholds=[0.0, 3.0, 8.0, 19.0], size=2048, decal_size=256, ground=0.0, res=2.0, surface='metal', metal=True, shaders=shaders(), decal_imgs=dict(star=_faded(MG.red_star_img(256) * np.array([.62, .55, .5, 1.], np.float32), .32)), hulls=hulls, stock={}, normal_strength=.95, atlases={'main': dict(size=2048, fill=.86), 'int': dict(size=2048, fill=.86)})
