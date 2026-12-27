"""sight_cpu.py: layout_core's GLSL sight test (cell by cell over the height raster) on the processor, for times when the graphics card belongs to another program.
Same rules and numbers as the shader; threads: NUMBA_NUM_THREADS or 2. Check: python tools/sight_cpu.py (against 4 u samples). AI-generated (Claude) for skink52."""
import os
os.environ.setdefault('NUMBA_NUM_THREADS', '2')
import numpy as np
from numba import njit, prange


@njit(cache=True, fastmath=False)
def clear(F, ox, oy, cell, ax, ay, az, bx, by, bz):
    ny, nx = F.shape[0], F.shape[1]; px, py = (ax - ox) / cell, (ay - oy) / cell; dx, dy = (bx - ox) / cell - px, (by - oy) / cell - py
    ln = ((bx - ax) ** 2 + (by - ay) ** 2 + (bz - az) ** 2) ** .5; t0, t1 = 0.0, 1.0
    for p, d, m in ((px, dx, nx), (py, dy, ny)):
        if abs(d) < 1e-9:
            if p < 0 or p >= m: return True
        else:
            u, v = -p / d, (m - p) / d; t0 = max(t0, min(u, v)); t1 = min(t1, max(u, v))
    if t0 >= t1: return True
    cx = min(max(int(np.floor(px + dx * (t0 + 1e-7))), 0), nx - 1); cy = min(max(int(np.floor(py + dy * (t0 + 1e-7))), 0), ny - 1); sx = 1 if dx >= 0 else -1; sy = 1 if dy >= 0 else -1
    ix = 1e30 if abs(dx) < 1e-9 else 1 / dx; iy = 1e30 if abs(dy) < 1e-9 else 1 / dy
    tx = 1e30 if abs(dx) < 1e-9 else (cx + (1 if sx > 0 else 0) - px) * ix; ty = 1e30 if abs(dy) < 1e-9 else (cy + (1 if sy > 0 else 0) - py) * iy
    gx, gy = abs(ix), abs(iy); t = t0; sk = 6.0 / max(ln, 1.0)
    for _ in range(8192):
        n = min(tx, ty, t1)
        if n > sk and t < 1 - sk:
            z0 = az + (bz - az) * max(t, sk); z1 = az + (bz - az) * min(n, 1 - sk); l, h = min(z0, z1), max(z0, z1)
            if l < F[cy, cx, 0] - .01 or (h > F[cy, cx, 1] and l < F[cy, cx, 2]): return False
        if n >= t1: return True
        if tx < ty: cx += sx; tx += gx
        else: cy += sy; ty += gy
        t = n
        if cx < 0 or cy < 0 or cx >= nx or cy >= ny: return True
    return True


@njit(parallel=True, cache=True)
def run(F, ox, oy, cell, P, Q, M, n):
    out = np.empty(n, np.bool_)
    for g in prange(n):
        k = np.int64(g); i = k // M if M > 0 else k; j = k % M if M > 0 else k
        out[g] = clear(F, ox, oy, cell, P[i, 0], P[i, 1], P[i, 2], Q[j, 0], Q[j, 1], Q[j, 2])
    return out


if __name__ == '__main__':
    import sys, time; r = np.random.default_rng(1); F = np.zeros((400, 500, 3), 'f4'); F[..., 0] = np.where(r.random((400, 500)) < .01, 90, 0); F[..., 1] = 1e6; F[..., 2] = -1e6
    P = np.c_[r.random((20000, 2)) * (4000, 3200), np.full(20000, 64.)]; Q = P[::-1].copy(); t = time.time(); a = run(F, 0., 0., 8., P, Q, 0, len(P)); t1 = time.time(); a = run(F, 0., 0., 8., P, Q, 0, len(P)); t2 = time.time()
    w = np.linspace(0, 1, 4001); bad = 0
    for k in range(400):
        d = np.linalg.norm(Q[k] - P[k]); x = P[k][:2] + (Q[k] - P[k])[:2] * w[:, None]; c = np.clip((x // 8).astype(int), 0, (499, 399)); u = (w * d >= 6) & (w * d <= d - 6); bad += bool(a[k]) != (not (F[c[:, 1], c[:, 0], 0] > 64)[u].any())
    print('differences from dense samples: %d of 400; %.1f M rays a minute' % (bad, len(P) / (t2 - t1) * 60 / 1e6)); sys.exit(bad > 4)
