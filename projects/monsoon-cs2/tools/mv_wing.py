"""mg_monsoon flag E: the C-123's torn wing leaning on the ruined wall beside the crash (pt9, skink52: "straight upright defying physics ? meant to be 90
degree rotated resting against ruins"). Until gen 11 mv_dress_mil.marker_e stood it on its root in the burnt engine, pitched 74 degrees.

solve() finds the pose: the torn root dug into the ground on the crash's side over its WHOLE width (review 24 Dec: every splinter within LIP u of
the torn end is under the ground, top side too; before, the lowest point alone was dug in and the uphill half hung up to 48 u in the air), the outer wing lying over the wall's broken crest, the span
turned until the lowest point over the crest touches the stone (BITE u in). Contact at both ends is solved on the real meshes, not guessed; what stands
between is asked through hit(x, y, z0, z1). AI-generated (Claude) for skink52, 23 Dec 2026. Offline geometry; not seen in CS2."""
import math
import numpy as np

LIP, LIP_DIG, BITE = 55.0, 1.0, 1.5
PITCH = (12.0, 38.0)
CELL = 6.0


def rot(pitch, yaw, roll):
    from check_play import rot_matrix
    return rot_matrix((pitch, yaw, roll))


def crest(tris, box):
    """the highest stone over each 6-u cell of the box (x0, y0, x1, y1), -inf = none"""
    nx, ny = int((box[2] - box[0]) / CELL) + 1, int((box[3] - box[1]) / CELL) + 1; M = np.full((nx, ny), -np.inf)
    T = np.asarray(tris, float).reshape(-1, 3, 3); T = T[(T[:, :, 0].max(1) > box[0]) & (T[:, :, 0].min(1) < box[2]) & (T[:, :, 1].max(1) > box[1]) & (T[:, :, 1].min(1) < box[3])]
    for t in T:
        i0, i1 = max(int((t[:, 0].min() - box[0]) / CELL), 0), min(int((t[:, 0].max() - box[0]) / CELL) + 1, nx - 1); j0, j1 = max(int((t[:, 1].min() - box[1]) / CELL), 0), min(int((t[:, 1].max() - box[1]) / CELL) + 1, ny - 1)
        D = (t[1, 1] - t[2, 1]) * (t[0, 0] - t[2, 0]) + (t[2, 0] - t[1, 0]) * (t[0, 1] - t[2, 1])
        if abs(D) < 1e-6 or i1 < i0 or j1 < j0: continue
        X, Y = np.meshgrid(box[0] + np.arange(i0, i1 + 1) * CELL, box[1] + np.arange(j0, j1 + 1) * CELL, indexing='ij')
        a = ((t[1, 1] - t[2, 1]) * (X - t[2, 0]) + (t[2, 0] - t[1, 0]) * (Y - t[2, 1])) / D; b = ((t[2, 1] - t[0, 1]) * (X - t[2, 0]) + (t[0, 0] - t[2, 0]) * (Y - t[2, 1])) / D; c = 1 - a - b
        z = np.where((a > -1e-3) & (b > -1e-3) & (c > -1e-3), a * t[0, 2] + b * t[1, 2] + c * t[2, 2], -np.inf); np.maximum(M[i0:i1 + 1, j0:j1 + 1], z, out=M[i0:i1 + 1, j0:j1 + 1])
    return M


def underside(T):
    """the wing's lowest point in each 12-u cell of its plan (local): (n, 3)"""
    V = np.concatenate([T.reshape(-1, 3), T.mean(1), (T[:, 0] + T[:, 1]) / 2, (T[:, 1] + T[:, 2]) / 2]); k = np.floor(V[:, :2] / 12.0).astype(int); o = np.lexsort((V[:, 2], k[:, 1], k[:, 0])); k, V = k[o], V[o]
    return V[np.r_[True, (np.diff(k, axis=0) != 0).any(1)]]


def solve(T, stone, gz, a, b, side, hit=lambda x, y, z0, z1: False, want=None, verbose=False):
    """T: the wing's triangles (model space, +x root to tip); stone: world triangles; gz(x, y) ground; a, b: the wall's ends; side: +1 / -1, the crash's side
    of a -> b (its left normal); want: (share along the wall, turn deg, roll deg) tried first -> dict(o, pitch, yaw, roll, ...) or None"""
    a, b = np.asarray(a, float), np.asarray(b, float); l = float(np.linalg.norm(b - a)); u = (b - a) / l; n = np.array([-u[1], u[0]]) * side; U = underside(T)
    c = (a + b) / 2; box = (c[0] - l / 2 - 80, c[1] - l / 2 - 80, c[0] + l / 2 + 80, c[1] + l / 2 + 80); M = crest(stone, box); root = U[:, 0] < U[:, 0].min() + 45.0
    E = np.asarray(T, float).reshape(-1, 3); E = E[E[:, 0] < E[:, 0].min() + LIP]; k = np.floor(E / 6.0).astype(int); E = E[np.unique(k, axis=0, return_index=True)[1]]      # the torn end, thinned to a vertex per 6-u cell
    strip = np.floor(E[:, 1] / 22.0).astype(int); strips = sorted(set(strip.tolist()))
    def over(P): return P[:, 2] - np.array([gz(x, y) for x, y in P[:, :2]])
    def look(P):
        i = np.rint((P[:, 0] - box[0]) / CELL).astype(int); j = np.rint((P[:, 1] - box[1]) / CELL).astype(int); q = (i >= 0) & (i < M.shape[0]) & (j >= 0) & (j < M.shape[1]); z = np.full(len(P), -np.inf); z[q] = M[i[q], j[q]]; return z
    best = None; why = {}
    def no(k): why[k] = why.get(k, 0) + 1
    grid = [(s, t, r, x) for s in (0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74) for t in (0, 15, -15, 28, -28, 40, -40) for r in (0.0, 12.0, -12.0, 24.0, -24.0, 36.0, -36.0, 42.0, -42.0, 48.0, -48.0) for x in (130.0, 190.0)]
    if want: grid = [tuple(want)] + grid
    for (s, turn, roll, tip) in grid:
        # the point of the span `tip` u in from its outer end lies over the wall's middle line at share s; the span runs from the crash's side
        at = a + u * l * s; d = -n; ct, st = math.cos(math.radians(turn)), math.sin(math.radians(turn)); d = np.array([d[0] * ct - d[1] * st, d[0] * st + d[1] * ct]); yaw = math.degrees(math.atan2(d[1], d[0])); xt = U[:, 0].max() - tip
        def pose(p):
            R = rot(-p, yaw, roll); Q = U @ R.T; e = R @ np.array([xt, 0.0, 30.0]); o = np.array([at[0] - e[0], at[1] - e[1], 0.0]); Q = Q + o
            o[2] = -float(over(E @ R.T + o).max()) - LIP_DIG; Q[:, 2] += o[2]; return o, Q
        def clear(Q): z = look(Q); k = z > -1e8; return float((Q[k, 2] - z[k]).min()) if k.any() else None
        lo, hi = PITCH; cl, ch = clear(pose(lo)[1]), clear(pose(hi)[1])
        if cl is None or ch is None or cl > -BITE or ch < -BITE: no('pitch'); continue
        for _ in range(18):
            m = (lo + hi) / 2; q = clear(pose(m)[1])
            if q is None or q < -BITE: lo = m
            else: hi = m
        o, Q = pose(hi); z = look(Q); k = z > -1e8; touch = Q[k][(Q[k, 2] - z[k]) < 5.0]
        if len(touch) < 2: no('touch'); continue
        v = (touch[:, :2] - a) @ u; f = (Q[:, 0] - o[0]) * d[0] + (Q[:, 1] - o[1]) * d[1]; mid = (U[:, 0] > U[:, 0].min() + 190.0) & ~k
        gm = np.array([gz(x, y) for x, y in Q[mid][::6, :2]]); air = Q[mid][::6, 2] - gm
        if air.min() < -6.0: no('ground'); continue
        bad = [q for q in Q[mid][::9] if hit(q[0], q[1], q[2] + 3.0, q[2] + 26.0)] if hit else []
        if bad: no('blocked'); continue
        rh = over(Q[root]); lift = float(np.mean(rh)); lh = over(E @ rot(-hi, yaw, roll).T + o); edge = [round(float(lh[strip == k_].max())) for k_ in strips]           # the torn end's highest point over the ground, 22-u strip by strip
        sc = -max(-float(rh.min()) - 60.0, 0.0) + float(np.ptp(v)) + 0.6 * float(Q[:, 2].max() - gz(*at)) - 0.3 * abs(roll) - 0.25 * abs(turn)
        if best is None or sc > best['score']: best = dict(score=sc, o=tuple(float(q) for q in o), pitch=float(-hi), yaw=float(yaw), roll=float(roll), spot=(s, turn, roll, tip), top=float(Q[:, 2].max()), touch=len(touch), width=float(np.ptp(v)), lift=lift, edge=edge, root=float((Q[root][:, 2] - np.array([gz(x, y) for x, y in Q[root][:, :2]])).min()), crest=float((Q[k, 2] - z[k]).min()), U=Q, wall=(at, u, n))
        if want and best and best['spot'] == tuple(want): break
    if verbose: print('  wing: refused', why, '->', {k: v for k, v in (best or {}).items() if k not in ('U', 'wall')})
    return best
