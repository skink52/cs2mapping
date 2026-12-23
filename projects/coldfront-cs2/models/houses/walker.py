"""A player made of voxels walks through a ruin: 32 x 32 x 72 u (54 crouched), 18 u steps, 56 u jumps that carry up to 150 u, no footing on slopes over 45 degrees.
Answers where one can get to, whether one can get out again, and how high one can climb. A model of my own, not CS2's movement code. Needs numba. AI-generated (Claude) for skink52."""
import math
import numpy as np
import numba as nb
from scipy.ndimage import maximum_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import breadth_first_order

C, ZC, M = 4.0, 2.0, 84.0; STAND, CROUCH, STEP, JUMP, REACH = 36, 27, 9, 28, 37        # the last five in voxels


@nb.njit(cache=True)
def raster(V, X0, Y0, nx, ny):
    """columns of the grid that each triangle covers: (i, j, z, upward part of the normal)"""
    out = []
    for t in V:
        n = np.cross(t[1] - t[0], t[2] - t[0]); d = n[2]
        if abs(d) < 1e-6: continue
        i0, i1 = max(int(math.ceil((t[:, 0].min() - X0) / C - .5)), 0), min(int(math.floor((t[:, 0].max() - X0) / C - .5)), nx - 1); j0, j1 = max(int(math.ceil((t[:, 1].min() - Y0) / C - .5)), 0), min(int(math.floor((t[:, 1].max() - Y0) / C - .5)), ny - 1); nz = d / np.sqrt((n * n).sum())
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                x, y = X0 + (i + .5) * C, Y0 + (j + .5) * C; a = ((t[1, 0] - x) * (t[2, 1] - y) - (t[1, 1] - y) * (t[2, 0] - x)) / d; b = ((t[2, 0] - x) * (t[0, 1] - y) - (t[2, 1] - y) * (t[0, 0] - x)) / d
                if a >= -1e-6 and b >= -1e-6 and a + b <= 1 + 1e-6: out.append((i, j, a * t[0, 2] + b * t[1, 2] + (1 - a - b) * t[2, 2], nz))
    return out


def voxels(h, size):
    L, W = size; X0, Y0 = -L / 2 - M + .013, -W / 2 - M + .017; nx, ny = int((L + 2 * M) / C) + 1, int((W + 2 * M) / C) + 1; b = h['body']; V, _, _, idx = b.triangles(); tags = np.array([b.tag[i] for i in idx]); S = np.zeros((nx, ny, int((V[..., 2].max() + 150) / ZC)), np.uint8); steep = np.zeros(S.shape, bool)
    for tg in sorted(set(tags)):
        q = V[tags == tg]; base = q[..., 2].min(); D = {}
        for i, j, z, n in raster(q, X0, Y0, nx, ny): D.setdefault((i, j), []).append((z, n))
        for (i, j), p in D.items():
            st, last = None, None
            for z, n in sorted(p):
                if last and abs(last[0] - z) < 1e-4 and (last[1] > 0) == (n > 0): continue
                last = (z, n)
                if n < 0: st = z if st is None else st
                else: S[i, j, max(int(round((base if st is None else st) / ZC)), 0):int(round(z / ZC))] = 1; steep[i, j, min(int(round(z / ZC)), S.shape[2] - 1)] |= n < .7; st = None
    e = h['extra']; Vh, _, _, ix = e.triangles(); heap = np.zeros((nx, ny))
    if len(ix):
        for i, j, z, n in raster(Vh[np.array([e.tag[i] == 'heap' for i in ix])], X0, Y0, nx, ny): heap[i, j] = max(heap[i, j], z)
    S[np.arange(S.shape[2])[None, None] < np.round(heap / ZC).astype(int)[..., None]] = 1
    return S, heap, steep, (X0, Y0)


def hull(S, w=8):
    """what a 32 u wide player touches; index i stands for the cells i .. i + 7"""
    f = lambda A, s, o: maximum_filter(A, size=s, origin=o, mode='constant'); return f(f(S, (w, 1, 1), (-(w // 2), 0, 0)), (1, w, 1), (0, -(w // 2), 0))


@nb.njit(cache=True)
def nodes(B, flat):
    nx, ny, nz = B.shape; ids = -np.ones((nx, ny, nz), np.int32); pos = []
    for i in range(nx):
        for j in range(ny):
            for k in range(nz - CROUCH):
                if (k == 0 or B[i, j, k - 1]) and not B[i, j, k] and (k == 0 or flat[i, j, k] or flat[i, j, k - 1]):
                    f = 0
                    while k + f < nz and f < STAND and not B[i, j, k + f]: f += 1
                    if f >= CROUCH: ids[i, j, k] = len(pos); pos.append((i, j, k, f))
    return ids, pos


@nb.njit(cache=True)
def flood(B, ids, pos, start, H, R, tall):
    """everything reached from start: H = rise of a jump in voxels (or the step), R = how far it carries, tall = needs standing room"""
    nx, ny, nz = B.shape; seen = np.zeros(len(pos), np.bool_); q = [start]; seen[start] = True; vis = -np.ones((nx, ny), np.int32); need = STAND if tall else CROUCH; head = 0; A = []; E = []
    while head < len(q):
        n = q[head]; head += 1; i, j, k = pos[n][0], pos[n][1], pos[n][2]
        for mode in range(1 if H <= STEP else 3):               # a step; a jump at half and at full height
            up = STEP if mode == 0 else H // 2 if mode == 1 else H; lim = 1 if mode == 0 else R; c = 0
            while c < up and k + c + need < nz and not B[i, j, k + c + need]: c += 1
            cur = [(i, j)]; vis[i, j] = 3 * n + mode
            for _ in range(lim):
                nxt = [(0, 0)]; nxt.pop()
                for x, y in cur:
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        a, b = x + dx, y + dy
                        if a < 0 or b < 0 or a >= nx or b >= ny or vis[a, b] == 3 * n + mode or (a - i) ** 2 + (b - j) ** 2 > lim * lim: continue
                        ok = False; lev = 0
                        for rise in range(0 if mode == 0 else c, c + 1):        # a step takes the lowest way in, under a lintel too
                            lev = k + rise; ok = True
                            for s in range(lev, min(lev + need, nz)):
                                if B[a, b, s]: ok = False; break
                            if ok: break
                        if not ok: continue
                        vis[a, b] = 3 * n + mode; nxt.append((a, b)); f = lev
                        while f > 0 and not B[a, b, f - 1]: f -= 1
                        m = ids[a, b, f]
                        if m >= 0 and (not tall or pos[m][3] >= STAND):
                            if mode == 0: A.append(n); E.append(m)
                            if not seen[m]: seen[m] = True; q.append(m)
                cur = nxt
                if not cur: break
    return seen, A, E


def analyse(h, size):
    """-> positions (x, y, z) of every place to stand, which of them are reached on foot upright, which by jumping and crouching, which of those cannot be left again, rubble"""
    S, heap, steep, o = voxels(h, size); B = hull(S); top = np.zeros(S.shape, bool); top[:, :, 1:] = (S[:, :, :-1] > 0) & (S[:, :, 1:] == 0); top[:, :, 0] = S[:, :, 0] == 0; flat = hull((top & ~steep).astype(np.uint8)); ids, pos = nodes(B, flat); s = ids[0, 0, 0]; walk, _, _ = flood(B, ids, pos, s, STEP, 1, True); jump, _, _ = flood(B, ids, pos, s, JUMP, REACH, False); P = np.array(pos)
    # a way back: jumps of one cell are enough to prove it
    N = len(P); a, b = [], []; I = np.flatnonzero(jump)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        x, y = P[I, 0] + dx, P[I, 1] + dy; ok = (x >= 0) & (y >= 0) & (x < B.shape[0]) & (y < B.shape[1]); i, x, y, k = I[ok], x[ok], y[ok], P[I[ok], 2]
        for r in (0, 4, STEP, 14, 19, 24, JUMP):               # rise, then sideways, then down onto whatever is there
            lev = k + r; free = np.array([not B[x_, y_, l:l + CROUCH].any() and not B[P[i_, 0], P[i_, 1], k_:l + CROUCH].any() for x_, y_, l, i_, k_ in zip(x, y, lev, i, k)])
            for i_, x_, y_, l in zip(i[free], x[free], y[free], lev[free]):
                c = np.flatnonzero(B[x_, y_, :l]); m = ids[x_, y_, c[-1] + 1 if len(c) else 0]
                if m >= 0: a.append(m); b.append(i_)
    out = np.zeros(N, bool); out[breadth_first_order(coo_matrix((np.ones(len(a), np.int8), (a, b)), shape=(N, N)).tocsr(), s, return_predecessors=False)] = True
    return np.stack([o[0] + (P[:, 0] + 4) * C, o[1] + (P[:, 1] + 4) * C, P[:, 2] * ZC], 1), walk, jump, jump & ~out, heap
