"""mg_monsoon: a player clip that lies ON a rock tower's or boulder's own wall (playtest 10, skink52: "invisible barriers are boring").

    fit(V, F, kx, ky, z0, z1, n, dz) -> a closed (verts, faces, materials) for World.clip

Before, a 16-sided cylinder of 1.13 x the tower's radius stood round each, from 40 u over the ground: up to 130 u of empty air in front of the rock (measured).
Now the clip follows the rock's outline, LIFT u outside it in every direction and height. Only over a ledge it leaves the rock: it goes on up at SLOPE degrees from the
ledge's edge until the wall meets it again, so nobody stands on a ledge, gets over the map's edge that way or is stuck up there. AI-generated (Claude) for skink52.
"""
import math
import numpy as np

LIFT, SLOPE = 3.0, 66.0


def outline(V, F, kx, ky, zs, n):
    """the rock's greatest radius per direction (n of them) and height"""
    P = []
    for f in F:
        q = V[list(f)]
        for k in range(1, len(f) - 1):
            t = q[[0, k, k + 1]]
            for a in np.linspace(0, 1, 5):
                for b in np.linspace(0, 1 - a, 5): P.append(t[0] * (1 - a - b) + t[1] * a + t[2] * b)
    P = np.array(P); R = np.hypot(P[:, 0] - kx, P[:, 1] - ky); A = np.arctan2(P[:, 1] - ky, P[:, 0] - kx) % (2 * math.pi); da = 2 * math.pi / n; dz = zs[1] - zs[0]
    out = np.zeros((n, len(zs))); ia = np.round(A / da).astype(int) % n; iz = np.clip(np.round((P[:, 2] - zs[0]) / dz).astype(int), -1, len(zs))
    ok = (iz >= 0) & (iz < len(zs)); np.maximum.at(out, (ia[ok], iz[ok]), R[ok])
    for j in range(len(zs)):                          # a direction or height without a sample: its neighbours'
        c = out[:, j]
        if (c == 0).any() and (c > 0).any(): k = np.nonzero(c > 0)[0]; c[c == 0] = np.interp(np.nonzero(c == 0)[0], np.r_[k - n, k, k + n], np.r_[c[k], c[k], c[k]])
    for j in range(1, len(zs)): out[:, j] = np.where(out[:, j] == 0, out[:, j - 1], out[:, j])
    return out


def fit(V, F, kx, ky, z0, z1, n=44, dz=48.0, mat=None, edge=None):
    """edge: a radius kept at least where that circle comes near or over the foot line: there the tower is the map's edge and the old cylinder stays"""
    import mv_terrain as TER, layout as L
    m = max(2, int(math.ceil((z1 - z0) / dz))); zs = np.linspace(z0, z1, m + 1); r = outline(np.asarray(V, float), F, kx, ky, zs, n) + LIFT; k = (zs[1] - zs[0]) / math.tan(math.radians(SLOPE))
    for j in range(1, m + 1): r[:, j] = np.maximum(r[:, j], r[:, j - 1] - k)
    a = np.arange(n) * 2 * math.pi / n
    if edge is not None:
        out = np.asarray(L.foot_dist(kx + edge * np.cos(a), ky + edge * np.sin(a))) > -130.0; r = np.where((out | np.roll(out, 1) | np.roll(out, -1))[:, None], np.maximum(r, edge), r)
    v = [(kx + r[i, j] * math.cos(a[i]), ky + r[i, j] * math.sin(a[i]), float(zs[j])) for j in range(m + 1) for i in range(n)]; f = []
    for j in range(m):
        for i in range(n): b = (i + 1) % n; q = [j * n + i, j * n + b, (j + 1) * n + b, (j + 1) * n + i]; f += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    v += [(kx, ky, float(zs[0])), (kx, ky, float(zs[-1]))]; c0, c1 = len(v) - 2, len(v) - 1
    for i in range(n): b = (i + 1) % n; f += [[c0, b, i], [c1, m * n + i, m * n + b]]
    return v, f, [mat or TER.CLIP] * len(f)
