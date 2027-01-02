import os
import numba as nb, numpy as np
nb.set_num_threads(min(int(os.environ.get('RAY_THREADS', 4)), nb.config.NUMBA_NUM_THREADS))


@nb.njit(cache=True)
def build(lo, hi, c, leaf):
    """boxes of a tree over the triangles: node = (first child or first triangle, number of triangles or 0)"""
    n = len(lo); order = np.arange(n); m = max(2 * n, 2); L = np.zeros((m, 3), np.float32); H = np.zeros((m, 3), np.float32); A = np.zeros((m, 2), np.int64); st = [(0, 0, n)]; used = 1
    while st:
        k, a, b = st.pop(); l = np.full(3, 1e30); h = np.full(3, -1e30); cl = np.full(3, 1e30); ch = np.full(3, -1e30)
        for i in range(a, b):
            t = order[i]
            for j in range(3): l[j] = min(l[j], lo[t, j]); h[j] = max(h[j], hi[t, j]); cl[j] = min(cl[j], c[t, j]); ch[j] = max(ch[j], c[t, j])
        for j in range(3): L[k, j] = l[j] - 1e-4; H[k, j] = h[j] + 1e-4
        ax = int(np.argmax(ch - cl))
        if b - a <= leaf or ch[ax] - cl[ax] < 1e-9: A[k, 0] = a; A[k, 1] = b - a; continue
        # surface area over 12 bins
        B = 12; cnt = np.zeros(B, np.int64); bl = np.full((B, 3), 1e30); bh = np.full((B, 3), -1e30); f = B / (ch[ax] - cl[ax]) * .9999
        for i in range(a, b):
            t = order[i]; q = int((c[t, ax] - cl[ax]) * f); cnt[q] += 1
            for j in range(3): bl[q, j] = min(bl[q, j], lo[t, j]); bh[q, j] = max(bh[q, j], hi[t, j])
        best, cut = 1e60, -1
        for s in range(1, B):
            cost = 0.0
            for u, v in ((0, s), (s, B)):
                x = np.full(3, 1e30); y = np.full(3, -1e30); g = 0
                for q in range(u, v):
                    if cnt[q]:
                        g += cnt[q]
                        for j in range(3): x[j] = min(x[j], bl[q, j]); y[j] = max(y[j], bh[q, j])
                if g: d = y - x; cost += g * (d[0] * d[1] + d[1] * d[2] + d[2] * d[0])
                else: cost += 1e50
            if cost < best: best = cost; cut = s
        i, j = a, b - 1
        while i <= j:
            if int((c[order[i], ax] - cl[ax]) * f) < cut: i += 1
            else: order[i], order[j] = order[j], order[i]; j -= 1
        if i == a or i == b: i = (a + b) // 2
        A[k, 0] = used; A[k, 1] = 0; st.append((used, a, i)); st.append((used + 1, i, b)); used += 2
    return L[:used], H[:used], A[:used], order


@nb.njit(cache=True, parallel=True, fastmath=False)
def cast(O, D, L, H, A, P, E1, E2, tid, any_hit, dist, prim):
    for r in nb.prange(len(O)):
        ox, oy, oz = O[r, 0], O[r, 1], O[r, 2]; dx, dy, dz = D[r, 0], D[r, 1], D[r, 2]; ix = 1 / dx if abs(dx) > 1e-12 else 1e12; iy = 1 / dy if abs(dy) > 1e-12 else 1e12; iz = 1 / dz if abs(dz) > 1e-12 else 1e12
        best = 1e30; hit = -1; st = np.empty(64, np.int64); st[0] = 0; n = 1
        while n:
            n -= 1; k = st[n]
            a = (L[k, 0] - ox) * ix; b = (H[k, 0] - ox) * ix; t0 = min(a, b); t1 = max(a, b); a = (L[k, 1] - oy) * iy; b = (H[k, 1] - oy) * iy; t0 = max(t0, min(a, b)); t1 = min(t1, max(a, b)); a = (L[k, 2] - oz) * iz; b = (H[k, 2] - oz) * iz; t0 = max(t0, min(a, b)); t1 = min(t1, max(a, b))
            if t1 < max(t0, 0.0) or t0 > best: continue
            if A[k, 1] == 0:
                if n < 62: st[n] = A[k, 0]; st[n + 1] = A[k, 0] + 1; n += 2
                continue
            for t in range(A[k, 0], A[k, 0] + A[k, 1]):
                ux, uy, uz = E1[t, 0], E1[t, 1], E1[t, 2]; vx, vy, vz = E2[t, 0], E2[t, 1], E2[t, 2]; px = dy * vz - dz * vy; py = dz * vx - dx * vz; pz = dx * vy - dy * vx; det = ux * px + uy * py + uz * pz
                if abs(det) < 1e-14: continue
                f = 1 / det; sx = ox - P[t, 0]; sy = oy - P[t, 1]; sz = oz - P[t, 2]; u = f * (sx * px + sy * py + sz * pz)
                if u < -1e-7 or u > 1 + 1e-7: continue
                qx = sy * uz - sz * uy; qy = sz * ux - sx * uz; qz = sx * uy - sy * ux; v = f * (dx * qx + dy * qy + dz * qz)
                if v < -1e-7 or u + v > 1 + 1e-7: continue
                w = f * (vx * qx + vy * qy + vz * qz)
                if 0 < w < best: best = w; hit = tid[t]
            if any_hit and hit >= 0: break
        dist[r] = best; prim[r] = hit


class EmbreeScene:
    def __init__(self, *a, **k): self.T = []; self.t = None
    def add(self, T): self.T.append(np.asarray(T, np.float64).reshape(-1, 3, 3)); self.t = None

    def run(self, O, D, dists=None, query='INTERSECT', output=None):
        """INTERSECT: number of the triangle met first or -1. DISTANCE: how far, none = 1e37 (embree's own word for it). OCCLUDED: 0 when something is met, else -1"""
        if self.t is None:
            T = np.concatenate(self.T); lo, hi = T.min(1), T.max(1); L, H, A, o = build(lo, hi, (lo + hi) / 2, 4); self.t = (L, H, A, T[o, 0], T[o, 1] - T[o, 0], T[o, 2] - T[o, 0], o)
        O, D = np.asarray(O, np.float64), np.asarray(D, np.float64); n = len(O); d = np.empty(n, np.float64); p = np.empty(n, np.int64); cast(O, np.ascontiguousarray(D), *self.t, query == 'OCCLUDED', d, p)
        if output: return dict(primID=p.astype(np.int32), tfar=d.astype(np.float32), geomID=np.where(p < 0, -1, 0))
        if query == 'DISTANCE': return np.where(p < 0, np.float32(1e37), d).astype(np.float32)
        return np.where(p < 0, -1, 0).astype(np.int32) if query == 'OCCLUDED' else p.astype(np.int32)
