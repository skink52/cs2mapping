"""gtex.py: small tools for tiling ground textures. Everything is periodic: the left edge fits the right one, the top fits the bottom.

T(unit, res) is one square picture of `unit` map units and `res` pixels. Heights are in map units, so slopes in the normal map are true.
Image rows run down, map y runs up: row 0 is y = unit. Normals: OpenGL (green = up), as the other atlases of this project.
AI-generated (Claude) for skink52."""
import math, os, zlib
import numpy as np
import cv2, numba as nb
from scipy import ndimage as ndi

F = np.float32
LIN = lambda c: np.where(np.asarray(c, F) <= .04045, np.asarray(c, F) / 12.92, ((np.asarray(c, F) + .055) / 1.055) ** 2.4).astype(F)
SRGB = lambda c: np.where(np.asarray(c) <= .0031308, np.asarray(c) * 12.92, 1.055 * np.maximum(np.asarray(c), 1e-9) ** (1 / 2.4) - .055).astype(F)
HEX = lambda h: np.array([int(h.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)], F)
C = lambda h: LIN(HEX(h))                                                               # '#565149' -> linear light
sat = lambda x: np.clip(x, 0, 1)
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, t): return a + (b - a) * (t[..., None] if np.ndim(t) == 2 and max(np.ndim(a), np.ndim(b)) in (1, 3) else t)
def seed(*k): return zlib.crc32('/'.join(map(str, k)).encode())


def lab(lin):
    """linear rgb -> CIE Lab, D65"""
    M = np.array([[.4124564, .3575761, .1804375], [.2126729, .7151522, .0721750], [.0193339, .1191920, .9503041]]); X = np.asarray(lin, float) @ M.T / np.array([.95047, 1, 1.08883])
    f = np.where(X > .008856, np.cbrt(X), 7.787 * X + 16 / 116); return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


@nb.njit(parallel=True, fastmath=True, cache=True)
def _stones(polys, cnt, r, wob, warp, N, S, ncol):
    """nearest-inside distance to the edge of convex polygons (rounded corners), wrapped. polys (n, m, 2) in pixels, y down, one turning sense"""
    D = np.full((N, N), -1e9, np.float32); I = np.full((N, N), -1, np.int32); LX = np.zeros((N, N), np.float32); LY = np.zeros((N, N), np.float32)
    for col in nb.prange(ncol):                                                         # bands of rows, so that threads never share a pixel
        r0, r1 = col * N // ncol, (col + 1) * N // ncol
        for k in range(polys.shape[0]):
            m = cnt[k]; P = polys[k]; x0 = P[:m, 0].min() - 3; x1 = P[:m, 0].max() + 3; y0 = P[:m, 1].min() - 3; y1 = P[:m, 1].max() + 3; cx = P[:m, 0].mean(); cy = P[:m, 1].mean()
            for y in range(int(y0), int(y1) + 1):
                yy = y % N
                if yy < r0 or yy >= r1: continue
                for x in range(int(x0), int(x1) + 1):
                    xx = x % N; px = x + warp[yy, xx, 0] * wob[k]; py = y + warp[yy, xx, 1] * wob[k]; s = 0.0; dm = 1e9
                    for i in range(m):
                        ax, ay = P[i]; bx, by = P[(i + 1) % m]; ex, ey = bx - ax, by - ay; L = math.sqrt(ex * ex + ey * ey) + 1e-6; d = (ex * (py - ay) - ey * (px - ax)) / L; s += math.exp(-d / r[k])
                        if d < dm: dm = d
                    q = dm if dm < -6 * r[k] else -r[k] * math.log(s)
                    if q > D[yy, xx]: D[yy, xx] = q; I[yy, xx] = k; LX[yy, xx] = px - cx; LY[yy, xx] = py - cy
    return D / S, I, LX / S, LY / S


@nb.njit(parallel=True, fastmath=True, cache=True)
def _pebbles(X, Y, A, B, AN, Z, H, SQ, N, S, ncol):
    """super-ellipsoids pressed into the ground; the highest wins. Sizes in units, places in pixels"""
    D = np.full((N, N), -1e9, np.float32); I = np.full((N, N), -1, np.int32); E = np.zeros((N, N), np.float32)
    for col in nb.prange(ncol):
        r0, r1 = col * N // ncol, (col + 1) * N // ncol
        for k in range(len(X)):
            R = max(A[k], B[k]) * S; c, s = math.cos(AN[k]), math.sin(AN[k])
            for y in range(int(Y[k] - R) - 1, int(Y[k] + R) + 2):
                yy = y % N
                if yy < r0 or yy >= r1: continue
                for x in range(int(X[k] - R) - 1, int(X[k] + R) + 2):
                    dx, dy = (x - X[k]) / S, (y - Y[k]) / S; u, v = (dx * c + dy * s) / A[k], (-dx * s + dy * c) / B[k]; q = (abs(u) ** SQ[k] + abs(v) ** SQ[k]) ** (1 / SQ[k])
                    if q < 1:
                        h = Z[k] + H[k] * (1 - q ** 2.4) ** .5; xx = x % N
                        if h > D[yy, xx]: D[yy, xx] = h; I[yy, xx] = k; E[yy, xx] = q
    return D, I, E


@nb.njit(parallel=True, fastmath=True, cache=True)
def _chips(X, Y, A, Z, TX, TY, DX, DY, RD, SL, N, S, ncol):
    """broken stone: a flat, tilted top cut off by straight, sloping faces; the highest wins"""
    D = np.full((N, N), -1e9, np.float32); I = np.full((N, N), -1, np.int32)
    for col in nb.prange(ncol):
        r0, r1 = col * N // ncol, (col + 1) * N // ncol
        for k in range(len(X)):
            R = A[k] * 1.35 * S
            for y in range(int(Y[k] - R) - 1, int(Y[k] + R) + 2):
                yy = y % N
                if yy < r0 or yy >= r1: continue
                for x in range(int(X[k] - R) - 1, int(X[k] + R) + 2):
                    u, v = (x - X[k]) / S / A[k], (y - Y[k]) / S / A[k]; h = .55 + TX[k] * u + TY[k] * v
                    for q in range(DX.shape[1]): h = min(h, SL[k, q] * (RD[k, q] - u * DX[k, q] - v * DY[k, q]))
                    if h > -.5:
                        z = Z[k] + h * A[k]; xx = x % N
                        if z > D[yy, xx]: D[yy, xx] = z; I[yy, xx] = k
    return D, I


class T:
    def __init__(s, unit, res, name): s.U, s.N, s.S, s.name = float(unit), res, res / unit, name; s._k = None

    def rng(s, *k): return np.random.default_rng(seed(s.name, *k))
    @property
    def x(s): return np.broadcast_to(((np.arange(s.N) + .5) / s.S).astype(F), (s.N, s.N))
    @property
    def y(s): return np.broadcast_to(((s.N - np.arange(s.N) - .5) / s.S).astype(F)[:, None], (s.N, s.N))

    def noise(s, key, lo, hi, beta=1.0, ax=1.0, ang=0.0):
        """normal noise (mean 0, spread 1) with waves from `hi` down to `lo` units; ax > 1 stretches it along `ang` degrees"""
        N = s.N; fy = np.fft.fftfreq(N)[:, None] * s.S; fx = np.fft.rfftfreq(N)[None] * s.S
        if ang or ax != 1: a = math.radians(ang); fx, fy = (fx * math.cos(a) - fy * math.sin(a)) * ax, (fx * math.sin(a) + fy * math.cos(a))
        k = np.sqrt(fx * fx + fy * fy).astype(F); w = np.where(k > 0, np.maximum(k, 1e-9) ** -(beta + .0), 0) * ss(.6 / hi, 1.2 / hi, k) * (1 - ss(.8 / lo, 1.6 / lo, k))
        g = np.fft.rfft2(s.rng('noise', key).standard_normal((N, N), dtype=F)); n = np.fft.irfft2(g * w, s=(N, N)).astype(F); return (n - n.mean()) / (n.std() + 1e-9)

    def grain(s, key, u=.06):
        """mineral grain: white noise, a little soft, mean 0, spread 1"""
        n = ndi.gaussian_filter(s.rng('grain', key).standard_normal((s.N, s.N), dtype=F), max(u * s.S, .45), mode='wrap'); return n / n.std()

    def blur(s, a, u): return ndi.gaussian_filter(a.astype(F), u * s.S, mode='wrap', truncate=3) if u * s.S < 24 else s._fblur(a, u)
    def _fblur(s, a, u):
        fy = np.fft.fftfreq(s.N)[:, None] * s.S; fx = np.fft.rfftfreq(s.N)[None] * s.S; return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (math.pi * u) ** 2 * (fx * fx + fy * fy)), s=a.shape).astype(F)
    def warp(s, a, dx, dy):
        """a, looked up dx, dy units away"""
        i, j = np.meshgrid(np.arange(s.N, dtype=F), np.arange(s.N, dtype=F)); return cv2.remap(a.astype(F), i + dx * s.S, j - dy * s.S, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    def ang(s, h):
        return (np.roll(h, 1, 1) - np.roll(h, -1, 1)) * (.5 * s.S), (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * (.5 * s.S)
    def normal(s, h, k=1.0): a, b = s.ang(h); n = np.stack([a * k, b * k, np.ones_like(a)], -1); return n / np.linalg.norm(n, axis=-1, keepdims=True)
    def ao(s, h, scales=(.5, 1.5, 4), k=.9):
        o = np.ones_like(h)
        for u in scales: o *= 1 - k / len(scales) * np.clip((s.blur(h, u) - h) / (u * .55), 0, 1)
        return o

    def stones(s, polys, r, wob, warp=None):
        """polys: list of (m, 2) corners in units, y up -> dict of rasters: d (distance to the edge), id, lx, ly (place on the stone)"""
        m = max(len(p) for p in polys); P = np.zeros((len(polys), m, 2)); c = np.array([len(p) for p in polys])
        for i, p in enumerate(polys):
            q = np.array(p, float); q = np.stack([q[:, 0], s.U - q[:, 1]], 1) * s.S - .5; a = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]); P[i, :len(q)] = q if a > 0 else q[::-1]
        if warp is None: warp = np.stack([s.noise('wx', .5, 6, 1.4), s.noise('wy', .5, 6, 1.4)], -1)
        n = len(polys); D, I, X, Y = _stones(P, c, np.broadcast_to(np.asarray(r, float) * s.S, n).copy(), np.broadcast_to(np.asarray(wob, float) * s.S, n).copy(), warp.astype(F), s.N, s.S, 16); return dict(d=D, id=I, lx=X, ly=-Y)

    def pebbles(s, key, n, size, spread=.35, aspect=(.6, 1), z=(-.3, .1), high=.7, sq=(1.9, 2.6), where=None):
        """n pebbles of about `size` units -> (top height or -1e9, id, 0 middle .. 1 rim, sizes)"""
        r = s.rng('peb', key); x, y = r.uniform(0, s.N, (2, n))
        if where is not None: k = r.random(n) < where[y.astype(int) % s.N, x.astype(int) % s.N]; x, y = x[k], y[k]; n = len(x)
        a = size * np.exp(r.normal(0, spread, n)) / 2; b = a * r.uniform(*aspect, n); D, I, E = _pebbles(x, y, a, b, r.uniform(0, math.pi, n), r.uniform(*z, n) * a, a * high * r.uniform(.7, 1.2, n), r.uniform(*sq, n), s.N, s.S, 16); return D, I, E, a

    def cells(s, key, n, wob=0.0, lo=1.0, hi=8.0, ax=(1, 1)):
        """n random cells -> (distance to the nearest wall in units, id)"""
        from scipy.spatial import cKDTree
        r = s.rng('cells', key); P = r.uniform(0, s.U, (n, 2)) * ax; tr = cKDTree(np.mod(P, np.array(ax) * s.U), boxsize=np.array(ax) * s.U); x, y = s.x + wob * s.noise(key + 'x', lo, hi), s.y + wob * s.noise(key + 'y', lo, hi); Q = np.stack([np.mod(x, s.U) * ax[0], np.mod(y, s.U) * ax[1]], -1).reshape(-1, 2)
        d, i = tr.query(np.minimum(Q, np.array(ax) * s.U * (1 - 1e-7)), k=2, workers=4); return ((d[:, 1] - d[:, 0]) / 2).reshape(s.N, s.N).astype(F), i[:, 0].reshape(s.N, s.N)

    def lines(s, L, far=12.0):
        """distance in units to the nearest of the lines (lists of points in units, y up), wrapped"""
        p = int(far * s.S) + 2; m = np.full((s.N + 2 * p,) * 2, 255, np.uint8); sh = 4
        for ln in L:
            q = np.array(ln, float); q = np.stack([q[:, 0], s.U - q[:, 1]], 1) * s.S + p
            for ox in (-s.N, 0, s.N):
                for oy in (-s.N, 0, s.N): cv2.polylines(m, [np.round((q + (ox, oy)) * 2 ** sh).astype(np.int32)], False, 0, 1, cv2.LINE_8, sh)
        d = cv2.distanceTransform(m, cv2.DIST_L2, 5)[p:-p, p:-p]; return (d / s.S).astype(F)

    def crack(s, key, a, b, rough=.16, n=6):
        """a broken line from a to b (midpoint displacement)"""
        r = s.rng('crack', key); P = [np.array(a, float), np.array(b, float)]
        for _ in range(n): P = [q for u, v in zip(P, P[1:]) for q in (u, (u + v) / 2 + np.array([-(v - u)[1], (v - u)[0]]) * r.normal(0, rough))] + [P[-1]]
        return P

    def chips(s, key, n, size, spread=.25, z=(-.6, .4), faces=6, tilt=.28):
        """n broken stones of about `size` units -> (top height or -1e9, id)"""
        r = s.rng('chip', key); x, y = r.uniform(0, s.N, (2, n)); a = size * np.exp(r.normal(0, spread, n)) / 2; w = (np.arange(faces) + r.uniform(-.34, .34, (n, faces))) * 2 * math.pi / faces + r.uniform(0, 6.3, (n, 1)); el = r.uniform(.68, 1, n)[:, None]; th = r.uniform(0, math.pi, n)[:, None]
        return _chips(x, y, a, r.uniform(*z, n) * a, *r.normal(0, tilt, (2, n)), np.cos(w), np.sin(w), r.uniform(.62, 1.0, (n, faces)) * np.where(np.abs(np.cos(w - th)) > .6, el, 1), np.where(r.random((n, faces)) < .35, r.uniform(.5, 1.0, (n, faces)), r.uniform(1.6, 3.2, (n, faces))), s.N, s.S, 16)

    def level(s, a, cut=.3, keep=.35):
        """takes most of the large, soft patches out of a picture: they are what shows as a repeat from the air. Large spots come from the macro picture instead"""
        for c in range(a.shape[2]) if a.ndim == 3 else (None,):
            v = a[..., c] if c is not None else a; lo = s._fblur(v, s.U * cut / 2); g = np.maximum(lo, 1e-4) / v.mean(); v *= g ** (keep - 1)
        return a

    def even(s, a, u=6.0, keep=.40):
        """takes the chance clusters of light and dark stones out (spots larger than about 2u units): the picture may repeat without showing it; the difference from stone to stone stays"""
        l = a @ np.array([.2126, .7152, .0722], F); g = np.maximum(s.blur(l, u), 1e-4) / l.mean(); a *= (g ** (keep - 1))[..., None]; return a


def desat(c, k): g = (c @ np.array([.2126, .7152, .0722], F))[..., None]; return g + (c - g) * k


def to_mean(col, target):
    """the whole picture's mean light = the target colour, exactly; the differences between stones stay"""
    t = C(target) if isinstance(target, str) else np.asarray(target)
    for _ in range(4): col *= t / col.reshape(-1, 3).mean(0); np.clip(col, .002, .82, out=col)
    return col


def save(folder, name, col, nrm, rough, height, ao, h_range=None):
    """five pictures of one layer. height is stretched to 0..1 for blending; the range in units goes into the table"""
    os.makedirs(folder, exist_ok=True); u8 = lambda a: (sat(a) * 255 + .5).astype(np.uint8); lo, hi = h_range or np.percentile(height, [.2, 99.8]); w = lambda k, a: cv2.imwrite(os.path.join(folder, 'cf_%s_%s.png' % (name, k)), a, [cv2.IMWRITE_PNG_COMPRESSION, 3])
    w('color', u8(SRGB(col))[..., ::-1]); w('normal', u8(nrm * .5 + .5)[..., ::-1]); w('rough', u8(rough)); w('height', u8((height - lo) / (hi - lo))); w('ao', u8(ao))
    return float(lo), float(hi)


@nb.njit(fastmath=True, cache=True)
def _blades(X, Y, A, L, W, B, Z0, Z1, V, N, S, H, I, U, E):
    """bent, tapering strips drawn over each other by height. W half width in units; V: 0 blade (pointed), 1 stalk (cut off square), 2 small oval leaf, 3 fallen leaf: lobed, with a stalk"""
    for k in range(len(X)):
        n = int(L[k] * S * 1.4) + 2; x, y, a = X[k], Y[k], A[k]
        for i in range(n):
            t = i / (n - 1); a = A[k] + B[k] * t; x += math.cos(a) * L[k] * S / n; y -= math.sin(a) * L[k] * S / n; w = W[k] * S * ((1 - t ** 2.2) if V[k] == 0 else (1.0 if V[k] == 1 else (max(4 * t * (1 - t), 0) ** .7 if V[k] == 2 else (max(math.sin(math.pi * min(t / .84, 1)), 0) ** .55 * (.66 + .34 * abs(math.cos(math.pi * 3.5 * t / .84))) if t < .84 else .09)))); z = Z0[k] + (Z1[k] - Z0[k]) * (math.sin(t * 2.2) / .81 if V[k] == 0 else t); r = int(w + 1)
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    px, py = int(round(x)) + dx, int(round(y)) + dy; q = abs(-(px - x) * math.sin(a) - (py - y) * math.cos(a))
                    if q > max(w, .5) or dx * dx + dy * dy > (r + .5) ** 2 or (V[k] == 3 and abs((px - x) * math.cos(a) - (py - y) * math.sin(a)) > 1): continue
                    xx, yy = px % N, py % N; h = z - .55 * (q / max(w, .5)) ** 2 * w / S * (1 if V[k] < 2 else .3)
                    if h > H[yy, xx]: H[yy, xx] = h; I[yy, xx] = k; U[yy, xx] = t; E[yy, xx] = q / max(w, .5)


def blades(t, key, n, length, width, bend=.8, z=(0, 1.2), shape=0, ang=None, spread=.35, where=None, lay=None):
    """draws n strips -> layer dict for `over`. ang = (direction, spread) or None for all ways; lay = (heights, ...) to go on with"""
    r = t.rng('blade', key); x, y = r.uniform(0, t.N, (2, n))
    if where is not None: k = r.random(n) < where[y.astype(int) % t.N, x.astype(int) % t.N]; x, y = x[k], y[k]; n = len(x)
    a = r.uniform(0, 2 * math.pi, n) if ang is None else math.radians(ang[0]) + r.normal(0, ang[1], n); H = np.full((t.N, t.N), -9, F) if lay is None else lay.copy(); I = np.full((t.N, t.N), -1, np.int32); U, E = np.zeros_like(H), np.zeros_like(H)
    o = r.uniform(z[0], z[1], n) * .5; _blades(x, y, a, length * np.exp(r.normal(0, spread, n)), width * r.uniform(.7, 1.3, n) / 2, r.normal(0, bend, n), o * .3, o + r.uniform(.2, 1, n) * (z[1] - z[0]) * .5, np.full(n, shape), t.N, t.S, H, I, U, E); return dict(h=H, id=I, t=U, e=E, n=n, r=r)
