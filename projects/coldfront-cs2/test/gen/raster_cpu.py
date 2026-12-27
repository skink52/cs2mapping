"""raster_cpu.py: a small textured picture maker on the processor (numba), for times when the graphics card belongs to another program.

  draw(G, eye, yaw, pitch, fov=65, size=(1600, 900), at=None, r=1500) -> PIL picture
      G {name: (tris float32 [n*3, 8] = position, normal, uv in tiles, picture (PIL or array), dict(tint=(r,g,b), glow=0, two=False, cut=False))}
      cut = holes where the picture's alpha (RGBA) is under a half. Sun with shadow map round `at` (r = half its width), sky light, haze; 2 x 2 points per pixel. Same light as view_town.py.
Back faces are magenta unless two. AI-generated (Claude) for skink52."""
import os
os.environ.setdefault('NUMBA_NUM_THREADS', '2')
import math
import numpy as np
from numba import njit, prange
from PIL import Image


@njit(cache=True)
def _near(v, z):
    """clips one triangle [3, 5] = (clip x, y, w, and two spare) at w >= z; returns up to 4 corners"""
    out = np.empty((4, v.shape[1])); n = 0
    for i in range(3):
        a, b = v[i], v[(i + 1) % 3]
        if a[2] >= z: out[n] = a; n += 1
        if (a[2] >= z) != (b[2] >= z): t = (z - a[2]) / (b[2] - a[2]); out[n] = a + (b - a) * t; n += 1
    return out, n


@njit(parallel=True, cache=True)
def _raster(T, ids, W, H, zn, ortho, Z, I, B, C, bands):
    """T [n, 3, 3] = x, y in pixels times w (or pixels when ortho), w. Fills depth, triangle number and barycentric of the front face"""
    n = len(T)
    for b in prange(bands):
        y0, y1 = b * H // bands, (b + 1) * H // bands; v = np.empty((3, 6))
        for k in range(n):
            t = T[k]
            if not ortho:
                if t[0, 2] < zn and t[1, 2] < zn and t[2, 2] < zn: continue
            for i in range(3):
                v[i, 0] = t[i, 0]; v[i, 1] = t[i, 1]; v[i, 2] = t[i, 2]; v[i, 3] = 1.0 if i == 0 else 0.0; v[i, 4] = 1.0 if i == 1 else 0.0; v[i, 5] = 1.0 if i == 2 else 0.0
            if ortho or (t[0, 2] >= zn and t[1, 2] >= zn and t[2, 2] >= zn): p = np.empty((4, 6)); p[0] = v[0]; p[1] = v[1]; p[2] = v[2]; m = 3
            else: p, m = _near(v, zn)
            for j in range(1, m - 1):
                a, q, r = p[0], p[j], p[j + 1]; wa, wq, wr = (1.0, 1.0, 1.0) if ortho else (a[2], q[2], r[2])
                ax, ay, bx, by, cx, cy = a[0] / wa, a[1] / wa, q[0] / wq, q[1] / wq, r[0] / wr, r[1] / wr; area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
                if abs(area) < 1e-9: continue
                lo, hi = max(y0, int(math.floor(min(ay, by, cy)))), min(y1 - 1, int(math.ceil(max(ay, by, cy)))); xl, xh = max(0, int(math.floor(min(ax, bx, cx)))), min(W - 1, int(math.ceil(max(ax, bx, cx))))
                for y in range(lo, hi + 1):
                    for x in range(xl, xh + 1):
                        X, Y = x + .5, y + .5; e0 = ((bx - X) * (cy - Y) - (by - Y) * (cx - X)) / area; e1 = ((cx - X) * (ay - Y) - (cy - Y) * (ax - X)) / area; e2 = 1 - e0 - e1
                        if e0 < 0 or e1 < 0 or e2 < 0: continue
                        if ortho: d = e0 * a[2] + e1 * q[2] + e2 * r[2]; g0, g1, g2 = e0, e1, e2
                        else: s = e0 / wa + e1 / wq + e2 / wr; d = 1 / s; g0, g1, g2 = e0 / wa * d, e1 / wq * d, e2 / wr * d
                        if d >= Z[y, x]: continue
                        u0 = g0 * a[3] + g1 * q[3] + g2 * r[3]; u1 = g0 * a[4] + g1 * q[4] + g2 * r[4]
                        if C is not None and C[k] >= 0: pass
                        Z[y, x] = d; I[y, x] = ids[k]; B[y, x, 0] = u0; B[y, x, 1] = u1


def _basis(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch); f = np.array((math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p))); s = np.cross(f, (0, 0, 1)); s /= np.linalg.norm(s); return f, s, np.cross(s, f)


SUN = (205.0, 38.0)


def draw(G, eye, yaw, pitch, fov=65.0, size=(1600, 900), at=None, r=1500.0, sun=SUN, haze=1.0, zn=3.0, ss=2, shadow=2048):
    W, H = size[0] * ss, size[1] * ss; f, s, u = _basis(yaw, pitch); eye = np.array(eye, float); k = W / 2 / math.tan(math.radians(fov) / 2)
    names = list(G); P = [np.asarray(G[m][0], 'f4').reshape(-1, 3, 8) for m in names]; first = np.cumsum([0] + [len(p) for p in P]); A = np.concatenate([p[:, :, :3] for p in P]).astype(float); D = A - eye
    w = D @ f; far = (w.max(1) > zn); keep = np.nonzero(far)[0]; D, w = D[keep], w[keep]; T = np.stack([(D @ s) * k + w * W / 2, -(D @ u) * k + w * H / 2, w], -1)
    m = np.where((w > zn).all(1), 0, 1); q = T[..., :2] / np.maximum(w, 1e-6)[..., None]; vis = (m > 0) | ~((q[..., 0] < 0).all(1) | (q[..., 0] > W).all(1) | (q[..., 1] < 0).all(1) | (q[..., 1] > H).all(1)); keep, T = keep[vis], T[vis]
    Z = np.full((H, W), 1e30); I = np.full((H, W), -1, np.int64); B = np.zeros((H, W, 2)); _raster(T, keep, W, H, zn, False, Z, I, B, None, 64)
    sy, sp = map(math.radians, sun); L = np.array((math.cos(sy) * math.cos(sp), math.sin(sy) * math.cos(sp), math.sin(sp))); ls = np.cross(-L, (0, 0, 1)); ls /= np.linalg.norm(ls); lu = np.cross(ls, -L)
    c = np.array(at if at is not None else eye + f * min(1000, r * .8), float); S = np.stack([((A - c) @ ls / r + 1) * shadow / 2, ((A - c) @ lu / r + 1) * shadow / 2, -((A - c) @ L)], -1)
    o = ~((S[..., 0] < 0).all(1) | (S[..., 0] > shadow).all(1) | (S[..., 1] < 0).all(1) | (S[..., 1] > shadow).all(1)); SZ = np.full((shadow, shadow), 1e30); si = np.full((shadow, shadow), -1, np.int64); _raster(S[o], np.nonzero(o)[0], shadow, shadow, 0.0, True, SZ, si, np.zeros((shadow, shadow, 2)), None, 32)
    img = np.empty((H, W, 3), 'f4'); img[:] = np.array((.66, .70, .73)) ** 2.2; hit = I >= 0; F = np.searchsorted(first, I[hit], 'right') - 1; ii = I[hit]; b = B[hit]; b = np.c_[b, 1 - b.sum(1)]; col = np.empty((len(ii), 3), 'f4')
    N = np.empty((len(ii), 3), 'f4'); PW = np.empty((len(ii), 3)); glow = np.zeros(len(ii), 'f4'); zz = Z[hit]
    for j, m in enumerate(names):
        h = np.nonzero(F == j)[0]
        if not len(h): continue
        t = P[j][ii[h] - first[j]]; v = np.einsum('ni,nij->nj', b[h], t); PW[h] = v[:, :3]; n = v[:, 3:6]; n /= np.maximum(1e-6, np.linalg.norm(n, axis=1))[:, None]; opt = G[m][2] if len(G[m]) > 2 else {}
        g = np.cross(t[:, 1, :3] - t[:, 0, :3], t[:, 2, :3] - t[:, 0, :3]); back = np.einsum('ij,ij->i', g, eye - v[:, :3]) < 0
        pic = np.asarray(G[m][1])[..., :3]; base = pic; lv = [base]
        while min(lv[-1].shape[:2]) > 4 and len(lv) < 9: a = lv[-1].astype('f4'); a = a[:a.shape[0] // 2 * 2, :a.shape[1] // 2 * 2]; lv.append((a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4)
        e = np.abs(np.linalg.norm(g, axis=1)) + 1e-9; du = np.abs((t[:, 1, 6] - t[:, 0, 6]) * (t[:, 2, 7] - t[:, 0, 7]) - (t[:, 2, 6] - t[:, 0, 6]) * (t[:, 1, 7] - t[:, 0, 7])); den = np.sqrt(du / e) * zz[h] / k * max(pic.shape[:2]); l = np.clip(np.floor(np.log2(np.maximum(den, 1)) + .4), 0, len(lv) - 1).astype(int)
        q = np.empty((len(h), 3), 'f4')
        for z in np.unique(l):
            o = l == z; a = lv[z]; hh, ww = a.shape[:2]; x, y = v[o, 6] * ww - .5, v[o, 7] * hh - .5; x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64); fx, fy = (x - x0)[:, None], (y - y0)[:, None]
            at4 = lambda i, j_: a[(y0 + j_) % hh, (x0 + i) % ww].astype('f4'); q[o] = (at4(0, 0) * (1 - fx) + at4(1, 0) * fx) * (1 - fy) + (at4(0, 1) * (1 - fx) + at4(1, 1) * fx) * fy
        q = (q / 255) ** 2.2 * np.array(opt.get('tint', (1, 1, 1)), 'f4') ** 2.2
        if opt.get('two'): n = np.where(back[:, None], -n, n)
        else: q[back] = (1, 0, 1)
        col[h], N[h], glow[h] = q, n, opt.get('glow', 0.0)
        if not opt.get('two'): glow[h[back]] = 1.0
    X = PW + N * 1.5 - c; sx, sy_, sz = (X @ ls / r + 1) * shadow / 2, (X @ lu / r + 1) * shadow / 2, -(X @ L); lit = np.zeros(len(ii), 'f4')
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            a, d = (sx + i).astype(np.int64), (sy_ + j).astype(np.int64); ok = (a >= 0) & (d >= 0) & (a < shadow) & (d < shadow); lit += np.where(ok, sz <= SZ[np.clip(d, 0, shadow - 1), np.clip(a, 0, shadow - 1)] + 2 * r / shadow * 1.5, True)
    d = np.maximum(N @ L, 0) * lit / 9; l = np.array((1.0, .93, .82)) * 1.05 * d[:, None] + (np.array((.20, .19, .17)) + (np.array((.50, .55, .60)) - np.array((.20, .19, .17))) * (N[:, 2:3] * .5 + .5)) * .95 + glow[:, None]
    fg = (np.clip((np.linalg.norm(PW - eye, axis=1) - 900) / 10100, 0, 1) ** 1.25 * .34 * haze)[:, None]; col = col * l; col = col * (1 - fg) + np.array((.40, .45, .48)) * fg; img[hit] = col
    img = img * 1.15 / (1 + .25 * img); img = img.reshape(size[1], ss, size[0], ss, 3).mean((1, 3)); return Image.fromarray((np.clip(img, 0, 1) ** (1 / 2.2) * 255).astype('u1'))
