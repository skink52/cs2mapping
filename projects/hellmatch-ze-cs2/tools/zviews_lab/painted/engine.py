"""2.5D painting engine for the zombie view frames.

Every frame is built at S x the Doom screen (320x200) as a height field: sculpted primitives (tubes along splines with
varying radius, ellipsoids, cones) are written into a z-buffer with smooth or hard union, each with its own displacement
(wrinkles, pores, ribs, folds) and material (albedo, specular, wrap/subsurface tint, emission). The field is then lit:
normals from the height gradient, wrapped diffuse + subsurface terminator tint + Blinn specular from one key light at the
upper left (like the Freedoom weapon renders), a dim fill, ambient occlusion from the blurred height field, screen-space
cast shadows marched through the height field, and coloured point lights (fireballs, flames). Finally the image is
box-filtered to 320x200, given hard 0/255 alpha, and error-diffused onto a creature-specific subset of PLAYPAL.

Units: x, y in Doom screen pixels (x right, y down), z in Doom pixels toward the viewer.
Canvases: a narrow canvas spans the 4:3 view, x 0..320 (claws, hands, idle frames); a wide canvas (full-view frames,
frames.is_wide) spans x WIDE_X0..WIDE_X1 = -120..440, which covers a 16:9 screen (x -53..373) and 21:9 (x -120..440):
hud.py lets those frames draw past the 4:3 panel to the real screen edges. y is 0..200 on both. Drawing code works in
screen x either way; cv.x0 / cv.x1 are the canvas bounds (window(cv.x0, 0, cv.x1, 200) covers all of it).
"""
import os, sys, math
import numpy as np
from scipy import ndimage

TOOLS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, TOOLS)
import assets  # noqa: E402

VW, VH = 320, 200
WIDE_X0, WIDE_X1 = -120, 440     # the wide canvas (full-view frames): 21:9 at 1080p, the 4:3 view centred in it
PAL = assets.PAL.astype(np.float32) / 255.0
BG = -1.0e4


# ------------------------------------------------------------------ vectors
def V(*a):
    return np.array(a, float)


def nrm(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def rot(v, axis, ang):
    """Rodrigues rotation of v about unit axis by ang radians"""
    k = nrm(axis); v = np.asarray(v, float)
    return v * math.cos(ang) + np.cross(k, v) * math.sin(ang) + k * np.dot(k, v) * (1 - math.cos(ang))


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ noise (deterministic, sampled anywhere)
_LAT = {}


def _lattice(seed):
    if seed not in _LAT:
        r = np.random.default_rng(1000 + seed)
        lat = r.uniform(-1, 1, (256, 256)).astype(np.float64)
        _LAT[seed] = ndimage.spline_filter(lat, order=3, mode='grid-wrap')
    return _LAT[seed]


def noise(u, v, seed=0):
    """smooth noise in [-1, 1] (roughly), lattice spacing 1 in u, v; wraps every 256"""
    u = np.asarray(u, float); v = np.asarray(v, float)
    out = ndimage.map_coordinates(_lattice(seed), [np.mod(v, 256).ravel(), np.mod(u, 256).ravel()], order=3,
                                  mode='grid-wrap', prefilter=False)
    return out.reshape(u.shape)


def fbm(u, v, seed=0, octaves=4, gain=0.5, lac=2.03):
    tot = 0.0; amp = 1.0; s = 0.0
    for i in range(octaves):
        tot = tot + amp * noise(u * lac ** i + 17.3 * i, v * lac ** i - 9.1 * i, seed * 31 + i)
        s += amp; amp *= gain
    return tot / s


def ridged(u, v, seed=0, octaves=3):
    return 1 - np.abs(fbm(u, v, seed, octaves))


# ------------------------------------------------------------------ splines
def spline(P, per=10):
    """Catmull-Rom through the rows of P (k x d), per samples per span"""
    P = np.asarray(P, float)
    k = len(P)
    if k == 1:
        return P.copy()
    ext = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(k - 1):
        p0, p1, p2, p3 = ext[i:i + 4]
        t = np.linspace(0, 1, per + 1)[:-1 if i < k - 2 else None][:, None]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.vstack(out)


# ------------------------------------------------------------------ canvas
class Canvas:
    def __init__(self, S=6, x0=0, x1=VW):
        self.S = S
        self.x0, self.x1 = x0, x1                     # screen x of the canvas' left / right edge (Doom units)
        self.vw = x1 - x0                             # canvas width in Doom pixels (320 narrow, 560 wide)
        self.wide = (x0, x1) != (0, VW)
        self.H, self.W = VH * S, self.vw * S
        H, W = self.H, self.W
        self.Z = np.full((H, W), BG, np.float32)
        self.alb = np.zeros((H, W, 3), np.float32)
        self.ks = np.zeros((H, W), np.float32)        # specular strength
        self.pw = np.full((H, W), 20.0, np.float32)   # specular power
        self.sss = np.zeros((H, W, 3), np.float32)    # subsurface tint (added at the terminator)
        self.wrap = np.zeros((H, W), np.float32)
        self.emis = np.zeros((H, W, 3), np.float32)
        self.emit = np.zeros((H, W), np.float32)      # 1 = self-lit (fire), no shading
        self.cover = np.zeros((H, W), bool)
        self.lights = []                              # point lights: (pos3, rgb, radius)

    # window helpers --------------------------------------------------
    def window(self, x0, y0, x1, y1):
        """the canvas region covering screen x0..x1, y0..y1: (slices, X, Y) with X, Y in screen units"""
        S = self.S
        ix0 = max(0, int(math.floor((x0 - self.x0) * S))); ix1 = min(self.W, int(math.ceil((x1 - self.x0) * S)))
        iy0 = max(0, int(math.floor(y0 * S))); iy1 = min(self.H, int(math.ceil(y1 * S)))
        if ix1 <= ix0 or iy1 <= iy0:
            return None
        ys, xs = np.mgrid[iy0:iy1, ix0:ix1]
        X = (xs + 0.5) / S
        if self.x0:
            X = X + self.x0
        return (slice(iy0, iy1), slice(ix0, ix1)), X, (ys + 0.5) / S

    def index(self, x, y):
        """the canvas pixel (iy, ix) under screen point x, y, clamped to the canvas"""
        ix = int(np.clip((x - self.x0) * self.S, 0, self.W - 1)); iy = int(np.clip(y * self.S, 0, self.H - 1))
        return iy, ix

    def put(self, win, mask, h, alb, ks=0.1, pw=16.0, sss=(0, 0, 0), wrap=0.2, k=0.0, emis=None, emit=0.0):
        """z-buffer write; k > 0 blends smoothly (polynomial smooth max) with what is already there"""
        sl = win[0]
        Zw = self.Z[sl]
        hm = np.where(mask, h, BG).astype(np.float32)
        if k > 0:
            w = np.clip(0.5 + 0.5 * (hm - Zw) / k, 0, 1)
            w = np.where(mask, w, 0)
            znew = np.where(mask, hm * w + Zw * (1 - w) + k * w * (1 - w), Zw)
            znew = np.where(Zw <= BG + 1, np.where(mask, hm, Zw), znew)
            w = np.where(Zw <= BG + 1, mask.astype(np.float32), w)
        else:
            w = (mask & (hm > Zw)).astype(np.float32)
            znew = np.where(w > 0, hm, Zw)
        self.Z[sl] = znew
        w3 = w[..., None]

        def bl(buf, val):
            val = np.asarray(val, np.float32)
            if buf.ndim == 3 and val.ndim == 1:
                val = val[None, None, :]
            elif buf.ndim == 3 and val.ndim == 2:
                val = val[..., None]
            if buf.ndim == 3:
                buf[sl] = buf[sl] * (1 - w3) + val * w3
            else:
                buf[sl] = buf[sl] * (1 - w) + val * w
        bl(self.alb, alb); bl(self.ks, ks); bl(self.pw, pw); bl(self.sss, sss); bl(self.wrap, wrap)
        bl(self.emis, np.zeros(3) if emis is None else emis); bl(self.emit, emit)
        self.cover[sl] |= w > 0

    # primitives ------------------------------------------------------
    def tube(self, pts, per=10, zscale=1.0, pad=1.0):
        """pts: rows (x, y, z, r); returns a field dict or None. Fields: win, mask, h, t (0..1 along), u (-1..1
        across, signed), d, r, tx, ty (axis tangent), zc (axis depth)"""
        Q = spline(pts, per)
        Q[:, 3] = np.maximum(Q[:, 3], 1e-3)
        rmax = Q[:, 3].max() + pad
        win = self.window(Q[:, 0].min() - rmax, Q[:, 1].min() - rmax, Q[:, 0].max() + rmax, Q[:, 1].max() + rmax)
        if win is None:
            return None
        _, X, Y = win
        best = np.full(X.shape, 1e9); D = np.zeros(X.shape); R = np.zeros(X.shape); Zc = np.zeros(X.shape)
        T = np.zeros(X.shape); U = np.zeros(X.shape); TX = np.zeros(X.shape); TY = np.zeros(X.shape)
        n = len(Q)
        for i in range(n - 1):
            a, b = Q[i], Q[i + 1]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L2 = dx * dx + dy * dy
            if L2 < 1e-9:
                t = np.zeros(X.shape)
            else:
                t = np.clip(((X - a[0]) * dx + (Y - a[1]) * dy) / L2, 0, 1)
            cx, cy = a[0] + t * dx, a[1] + t * dy
            d = np.hypot(X - cx, Y - cy)
            r = a[3] + t * (b[3] - a[3])
            sc = d - r
            m = sc < best
            if not m.any():
                continue
            best = np.where(m, sc, best); D = np.where(m, d, D); R = np.where(m, r, R)
            Zc = np.where(m, a[2] + t * (b[2] - a[2]), Zc)
            T = np.where(m, (i + t) / (n - 1), T)
            ln = math.sqrt(L2) + 1e-9
            side = np.sign((X - a[0]) * dy - (Y - a[1]) * dx)
            U = np.where(m, side * d / np.maximum(r, 1e-6), U)
            TX = np.where(m, dx / ln, TX); TY = np.where(m, dy / ln, TY)
        mask = D < R
        h = Zc + zscale * np.sqrt(np.maximum(R * R - D * D, 0))
        return dict(win=win, mask=mask, h=h, t=T, u=np.clip(U, -1, 1), d=D, r=R, tx=TX, ty=TY, zc=Zc, X=X, Y=Y)

    def blob(self, c, rx, ry, rz, ang=0.0, pad=1.0, power=2.0):
        """ellipsoid (superellipsoid with power) centred c=(x,y,z), radii rx, ry in the screen plane rotated by ang"""
        R = max(rx, ry) + pad
        win = self.window(c[0] - R, c[1] - R, c[0] + R, c[1] + R)
        if win is None:
            return None
        _, X, Y = win
        ca, sa = math.cos(ang), math.sin(ang)
        lx = ((X - c[0]) * ca + (Y - c[1]) * sa) / rx
        ly = (-(X - c[0]) * sa + (Y - c[1]) * ca) / ry
        q = np.abs(lx) ** power + np.abs(ly) ** power
        mask = q < 1
        h = c[2] + rz * np.maximum(1 - q, 0) ** (1.0 / power)
        return dict(win=win, mask=mask, h=h, lx=lx, ly=ly, q=q, X=X, Y=Y)


# ------------------------------------------------------------------ lighting
KEY = nrm(V(-0.50, -0.62, 0.62))     # from the upper left and in front, like the Freedoom weapon renders
FILL = nrm(V(0.75, 0.25, 0.6))


def shade(cv, key=KEY, key_col=(1.22, 1.13, 1.0), fill_col=(0.15, 0.12, 0.11), amb=0.13, ao_str=1.0,
          shadow_soft=0.6, debug=None):
    S = cv.S
    cov = cv.cover
    Z = cv.Z
    zmin = Z[cov].min() if cov.any() else 0
    Zf = np.where(cov, Z, zmin - 40).astype(np.float32)
    gy, gx = np.gradient(Zf)
    gx = gx * S; gy = gy * S
    g = np.hypot(gx, gy)
    lim = 7.0
    f = np.where(g > lim, lim / np.maximum(g, 1e-6), 1)
    gx *= f; gy *= f
    nz = 1 / np.sqrt(1 + gx * gx + gy * gy)
    N = np.stack([-gx * nz, -gy * nz, nz], -1).astype(np.float32)

    # ambient occlusion from the height field (several radii)
    occ = np.zeros_like(Zf)
    for sig, wt in ((1.2, 0.35), (4.0, 0.4), (11.0, 0.25)):
        b = ndimage.gaussian_filter(Zf, sig * S, mode='nearest')
        occ += wt * np.clip((b - Zf) / (sig * 2.2), 0, 1)
    ao = np.clip(1 - ao_str * occ, 0.15, 1)

    # cast shadows: march toward the key light through the height field
    lxy = math.hypot(key[0], key[1])
    dirx, diry = key[0] / lxy, key[1] / lxy
    slope = key[2] / lxy
    pad = int(60 * S)
    Zp = np.pad(Zf, pad, mode='edge')
    sh = np.zeros_like(Zf)
    H, W = Zf.shape
    for s in (0.6, 1.2, 2, 3, 4, 5.5, 7, 9, 12, 15, 19, 24, 30, 38, 48):
        ox, oy = int(round(s * dirx * S)), int(round(s * diry * S))
        Zs = Zp[pad + oy:pad + oy + H, pad + ox:pad + ox + W]
        ex = Zs - (Zf + s * slope + 0.25)
        sh = np.maximum(sh, np.clip(ex / (shadow_soft + 0.12 * s), 0, 1))
    lit = 1 - sh

    ndl = N @ np.asarray(key, np.float32)
    wrap = cv.wrap
    diff = np.clip((ndl + wrap) / (1 + wrap), 0, 1) * lit
    term = np.clip(1 - np.abs(ndl - 0.05) / 0.45, 0, 1) * (0.4 + 0.6 * lit)       # terminator band
    fill = np.clip(N @ np.asarray(FILL, np.float32), 0, 1)
    sky = 0.75 + 0.25 * (-N[..., 1])
    Hh = nrm(np.asarray(key) + V(0, 0, 1)).astype(np.float32)
    ndh = np.clip(N @ Hh, 0, 1)
    spec = cv.ks * ndh ** cv.pw * lit * (cv.pw + 8) / 40.0
    fres = (1 - np.clip(N[..., 2], 0, 1)) ** 3

    kc = np.asarray(key_col, np.float32); fc = np.asarray(fill_col, np.float32)
    light = (diff[..., None] * kc + fill[..., None] * fc + (amb * sky * ao)[..., None]) * (0.55 + 0.45 * ao)[..., None]
    col = cv.alb * light + cv.sss * term[..., None] + spec[..., None] * np.array([1.0, 0.95, 0.85], np.float32)
    col += (cv.ks * 0.25 * fres * ao)[..., None] * cv.alb

    # point lights (fire): diffuse only, with a soft falloff
    if cv.lights:
        Hs, Ws = Zf.shape
        ys, xs = np.mgrid[0:Hs, 0:Ws]
        P = np.stack([(xs + 0.5) / S + cv.x0, (ys + 0.5) / S, Zf], -1)
        for pos, rgb, rad in cv.lights:
            v = np.asarray(pos, np.float32) - P
            d = np.linalg.norm(v, axis=-1) + 1e-3
            ndp = np.clip(np.einsum('ijk,ijk->ij', N, v) / d, 0, 1)
            fall = 1 / (1 + (d / rad) ** 2)
            col += cv.alb * (ndp * fall * (0.6 + 0.4 * ao))[..., None] * np.asarray(rgb, np.float32)
            col += (cv.ks * ndp ** 6 * fall)[..., None] * np.asarray(rgb, np.float32) * 0.5
    e = cv.emit[..., None]
    col = col * (1 - e) + cv.emis * e
    if debug is not None:
        debug.update(N=N, ao=ao, lit=lit)
    return np.clip(col, 0, 1.2), cov


# ------------------------------------------------------------------ downscale + palette
def downscale(col, cov, S, soft=0.42):
    """area-average to Doom pixels after a small gaussian (soft, in output px) over the covered colour: the lens/scan
    softness of the digitised originals, so sub-pixel texture turns into tone instead of noise"""
    H, W = cov.shape
    if soft > 0:
        m0 = cov.astype(np.float32)
        sg = soft * S
        num = ndimage.gaussian_filter(col * m0[..., None], (sg, sg, 0), mode='nearest')
        den = ndimage.gaussian_filter(m0, sg, mode='nearest')
        col = np.where(m0[..., None] > 0, num / np.maximum(den, 1e-4)[..., None], col)
    c = col.reshape(H // S, S, W // S, S, 3)
    m = cov.reshape(H // S, S, W // S, S).astype(np.float32)
    msum = m.sum((1, 3))
    rgb = (c * m[..., None]).sum((1, 3)) / np.maximum(msum, 1e-6)[..., None]
    alpha = msum / (S * S) >= 0.5
    # a pixel that is barely covered keeps a slightly darker tone, like the antialiased edge of a digitised photo
    edge = np.clip(msum / (S * S), 0, 1)
    rgb = rgb * (0.78 + 0.22 * edge)[..., None]
    return rgb, alpha


def _srgb_to_lab(rgb):
    rgb = np.asarray(rgb, np.float64)
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = lin @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def sprite_indices(prefixes):
    """palette indices used by every frame/rotation of the given Freedoom sprites"""
    P = (PAL * 255).round().astype(int)
    lut = {}
    for i in range(255, -1, -1):
        lut[tuple(P[i])] = i
    used = set()
    for pre in prefixes:
        for fr in 'ABCDEFGHIJKLMNOPQRSTUVW':
            for r in '012345678':
                try:
                    a, _ = assets.sprite(pre + fr + r)
                except Exception:
                    continue
                m = a[..., 3] > 0
                for c in np.unique(a[m][:, :3].astype(int), axis=0):
                    i = lut.get(tuple(c))
                    if i is not None:
                        used.add(i)
    return sorted(used)


class Quantiser:
    def __init__(self, indices, levels=48):
        self.idx = np.array(sorted(set(indices)), int)
        self.lab = _srgb_to_lab(PAL[self.idx])
        g = (np.arange(levels) + 0.5) / levels
        rr, gg, bb = np.meshgrid(g, g, g, indexing='ij')
        grid = _srgb_to_lab(np.stack([rr, gg, bb], -1).reshape(-1, 3))
        best = np.zeros(len(grid), int)
        for s in range(0, len(grid), 20000):
            d = ((grid[s:s + 20000, None, :] - self.lab[None]) ** 2)
            d[..., 0] *= 1.3      # lightness matters a little more than hue for shaded forms
            best[s:s + 20000] = d.sum(-1).argmin(1)
        self.lut = best.reshape(levels, levels, levels)
        self.levels = levels

    def __call__(self, rgb, alpha, strength=0.72, grain=0.018, seed=0):
        """serpentine Floyd-Steinberg (damped) on the opaque pixels; returns palette indices (-1 = transparent)"""
        H, W = alpha.shape
        r = np.random.default_rng(seed)
        img = rgb.astype(np.float64) + r.normal(0, grain, (H, W, 1)) * np.array([1, 0.95, 0.9])
        out = np.full((H, W), -1, int)
        L = self.levels; lut = self.lut; idx = self.idx; pal = PAL[idx].astype(np.float64)
        for y in range(H):
            xs = range(W) if y % 2 == 0 else range(W - 1, -1, -1)
            dirn = 1 if y % 2 == 0 else -1
            row = img[y]; nxt = img[y + 1] if y + 1 < H else None
            arow = alpha[y]; anext = alpha[y + 1] if y + 1 < H else None
            for x in xs:
                if not arow[x]:
                    continue
                c = row[x]
                q = np.clip((c * L).astype(int), 0, L - 1)
                k = lut[q[0], q[1], q[2]]
                out[y, x] = idx[k]
                e = (c - pal[k]) * strength
                x1 = x + dirn
                if 0 <= x1 < W and arow[x1]:
                    row[x1] += e * (7 / 16)
                if nxt is not None:
                    if 0 <= x - dirn < W and anext[x - dirn]:
                        nxt[x - dirn] += e * (3 / 16)
                    if anext[x]:
                        nxt[x] += e * (5 / 16)
                    if 0 <= x1 < W and anext[x1]:
                        nxt[x1] += e * (1 / 16)
        return out


def to_rgba(ind):
    out = np.zeros(ind.shape + (4,), np.uint8)
    m = ind >= 0
    out[m, :3] = (PAL[ind[m]] * 255).round().astype(np.uint8)
    out[m, 3] = 255
    return out
