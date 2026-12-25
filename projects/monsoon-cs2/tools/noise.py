"""Vectorised 3D value/gradient noise, fBm, ridged and cellular noise (numpy)."""
import numpy as np

_rng = np.random.RandomState(9173)
PERM = np.concatenate([_rng.permutation(256)] * 2).astype(np.int32)
GRAD = _rng.normal(size=(256, 3)).astype(np.float32)
GRAD /= np.linalg.norm(GRAD, axis=1, keepdims=True)
VALS = _rng.uniform(-1, 1, 256).astype(np.float32)


def _h(ix, iy, iz):
    return PERM[(PERM[(PERM[ix & 255] + iy) & 255] + iz) & 255]


def _fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


def perlin(x, y, z, seed=0):
    """gradient noise, roughly -1..1"""
    x = np.asarray(x, np.float32) + seed * 17.13
    y = np.asarray(y, np.float32) + seed * 31.71
    z = np.asarray(z, np.float32) + seed * 7.77
    xi = np.floor(x).astype(np.int32); yi = np.floor(y).astype(np.int32); zi = np.floor(z).astype(np.int32)
    xf = x - xi; yf = y - yi; zf = z - zi
    u = _fade(xf); v = _fade(yf); w = _fade(zf)
    out = 0
    acc = []
    for dz in (0, 1):
        for dy in (0, 1):
            for dx in (0, 1):
                g = GRAD[_h(xi + dx, yi + dy, zi + dz)]
                acc.append(g[..., 0] * (xf - dx) + g[..., 1] * (yf - dy) + g[..., 2] * (zf - dz))
    x00 = acc[0] + u * (acc[1] - acc[0]); x10 = acc[2] + u * (acc[3] - acc[2])
    x01 = acc[4] + u * (acc[5] - acc[4]); x11 = acc[6] + u * (acc[7] - acc[6])
    y0 = x00 + v * (x10 - x00); y1 = x01 + v * (x11 - x01)
    return (y0 + w * (y1 - y0)) * 1.6


def fbm(x, y, z, octaves=5, lac=2.03, gain=0.5, seed=0):
    x = np.asarray(x, np.float32); y = np.asarray(y, np.float32); z = np.asarray(z, np.float32)
    s = 0; a = 1.0; f = 1.0; norm = 0
    for o in range(octaves):
        s = s + a * perlin(x * f, y * f, z * f, seed + o * 13)
        norm += a; a *= gain; f *= lac
    return s / norm


_CX = np.array([0, 1, 0, 1, 0, 1, 0, 1]).reshape(8, 1, 1)
_CY = np.array([0, 0, 1, 1, 0, 0, 1, 1]).reshape(8, 1, 1)
_CZ = np.array([0, 0, 0, 0, 1, 1, 1, 1]).reshape(8, 1, 1)
_CXi, _CYi, _CZi = (c.astype(np.int32) for c in (_CX, _CY, _CZ))
_GX, _GY, _GZ = (GRAD[:, k].copy() for k in range(3))
_STACK = {}


def fbm_stack(terms, lac=2.03, gain=0.5):
    """[fbm(x, y, z, octaves, seed=seed) for (x, y, z, octaves, seed) in terms], the same bits, in one pass over all octaves. x, y: 1-D
    arrays of one length, z a number. For short arrays the numpy call overhead of perlin() is most of its time; here it is paid once."""
    key = tuple((t[2], t[3], t[4]) for t in terms) + (lac, gain); st = _STACK.get(key)
    if st is None:
        F = []; SX = []; SY = []; Z = []
        for (_, _, z, octaves, seed) in terms:
            f = 1.0; z = np.asarray(z, np.float32)
            for o in range(octaves):
                s_ = seed + o * 13
                F.append(f); SX.append(s_ * 17.13); SY.append(s_ * 31.71); Z.append(np.asarray(z * f, np.float32) + s_ * 7.77); f *= lac
        z = np.array(Z, np.float32)[:, None]; zi = np.floor(z).astype(np.int32); zf = z - zi
        st = _STACK[key] = tuple(np.array(v, np.float32)[:, None] for v in (F, SX, SY)) + (zi + _CZi, zf - _CZ, _fade(zf))
    F, SX, SY, izc, zfc, w = st
    r = 0; X = []; Y = []
    for (x, y, _, octaves, _) in terms:
        X.append(np.asarray(x, np.float32)[None, :] * F[r:r + octaves]); Y.append(np.asarray(y, np.float32)[None, :] * F[r:r + octaves]); r += octaves
    x = (X[0] if len(X) == 1 else np.concatenate(X)) + SX; y = (Y[0] if len(Y) == 1 else np.concatenate(Y)) + SY
    xi = np.floor(x).astype(np.int32); yi = np.floor(y).astype(np.int32)
    xf = x - xi; yf = y - yi
    u = _fade(xf); v = _fade(yf)
    h = PERM.take((PERM.take((PERM.take((xi + _CXi) & 255) + (yi + _CYi)) & 255) + izc) & 255)
    acc = _GX.take(h) * (xf - _CX) + _GY.take(h) * (yf - _CY) + _GZ.take(h) * zfc
    a = acc[0::2]; a = a + u * (acc[1::2] - a)                 # x00 x10 x01 x11
    b = a[0::2]; b = b + v * (a[1::2] - b)                     # y0 y1
    P_ = (b[0] + w * (b[1] - b[0])) * 1.6
    out = []; r = 0
    for (_, _, _, octaves, _) in terms:
        s = 0; g = 1.0; norm = 0
        for o in range(octaves):
            s = s + g * P_[r]; norm += g; g *= gain; r += 1
        out.append(s / norm)
    return out


def ridged(x, y, z, octaves=4, seed=0):
    s = 0; a = 1.0; f = 1.0; norm = 0
    for o in range(octaves):
        n = 1 - np.abs(perlin(x * f, y * f, z * f, seed + o * 7))
        s = s + a * n * n; norm += a; a *= 0.5; f *= 2.1
    return s / norm


def cells(x, y, z, seed=0):
    """Worley F1 / F2 distance and cell id (3x3x3 search)."""
    x = np.asarray(x, np.float32); y = np.asarray(y, np.float32); z = np.asarray(z, np.float32)
    xi = np.floor(x).astype(np.int32); yi = np.floor(y).astype(np.int32); zi = np.floor(z).astype(np.int32)
    f1 = np.full(x.shape, 9.0, np.float32); f2 = np.full(x.shape, 9.0, np.float32); cid = np.zeros(x.shape, np.int32)
    for dz in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                cx, cy, cz = xi + dx, yi + dy, zi + dz
                h = _h(cx + seed * 3, cy, cz)
                px = cx + (PERM[h] / 255.0); py = cy + (PERM[h + 1] / 255.0); pz = cz + (PERM[h + 7] / 255.0)
                d = np.sqrt((px - x) ** 2 + (py - y) ** 2 + (pz - z) ** 2)
                closer = d < f1
                f2 = np.where(closer, f1, np.minimum(f2, d))
                cid = np.where(closer, h, cid)
                f1 = np.where(closer, d, f1)
    return f1, f2, cid


def hash01(i, seed=0):
    i = np.asarray(i, np.int64)
    v = (i * 2654435761 + seed * 40503 + 12345) & 0xffffffff
    v = (v ^ (v >> 15)) * 2246822519 & 0xffffffff
    v = (v ^ (v >> 13)) * 3266489917 & 0xffffffff
    v = v ^ (v >> 16)
    return (v & 0xffffff) / float(0xffffff)


def cross(a, b):
    """np.cross for arrays of 3-vectors (the last axis), the same bits, without its axis juggling"""
    a = np.asarray(a, float); b = np.asarray(b, float); a0, a1, a2 = a[..., 0], a[..., 1], a[..., 2]; b0, b1, b2 = b[..., 0], b[..., 1], b[..., 2]
    x = a1 * b2 - a2 * b1; out = np.empty(x.shape + (3,)); out[..., 0] = x; out[..., 1] = a2 * b0 - a0 * b2; out[..., 2] = a0 * b1 - a1 * b0
    return out


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)
