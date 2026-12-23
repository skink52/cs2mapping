"""Paints the two atlases from nothing (numpy, Pillow, scipy): colour, normal (OpenGL, Y up), roughness, metalness, AO, tint mask, glow.
python tex.py [names...]  -> out/textures/cf_house_{a,b}_*.png. Heights are in units, so relief is true to scale. AI-generated (Claude) for skink52."""
import os, sys, zlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi
from atlas import N, PAD, STRIPS, CELLS

OUT = os.environ.get('HOUSES_OUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')); F32 = np.float32


def rs(*k): return np.random.RandomState(zlib.crc32(repr(k).encode()) & 0x7fffffff)
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, t): t = t[..., None] if np.ndim(a) == 3 or np.ndim(b) in (1, 3) else t; return a * (1 - t) + np.asarray(b, F32) * t
def C(*c): return np.array(c, F32)


def noise(h, w, wl, seed, beta=1.6, ax=1.0, ay=1.0, lo=None):
    """periodic noise, unit variance: wavelengths from wl px down, falling off with beta; ax, ay under 1 stretch it along x or y"""
    r = rs('n', seed, h, w); f = np.fft.rfft2(r.standard_normal((h, w)).astype(F32)); ky = np.fft.fftfreq(h)[:, None] / ay; kx = np.fft.rfftfreq(w)[None] / ax; k = np.sqrt(kx * kx + ky * ky) * wl
    g = np.where(k < .5, 0, 1 / np.maximum(k, 1) ** beta) * np.exp(-np.maximum(.5 - k, 0) * 9)
    if lo: g = g * np.exp(-(k / wl * lo) ** 2)
    x = np.fft.irfft2(f * g, s=(h, w)); return ((x - x.mean()) / (x.std() + 1e-9)).astype(F32)


class Tile:
    """one strip or cell while it is painted; v is counted from the foot in units"""
    def __init__(self, h, w, pu, pv, pad):
        self.h, self.w = h, w; self.v = ((h - pad - np.arange(h, dtype=F32) - .5) / pv)[:, None] * np.ones((1, w), F32); self.u = ((np.arange(w, dtype=F32) + .5) / pu)[None] * np.ones((h, 1), F32)
        self.pu, self.pv = pu, pv; self.col = np.ones((h, w, 3), F32) * .5; self.ht = np.zeros((h, w), F32); self.rough = np.ones((h, w), F32) * .8; self.metal = np.zeros((h, w), F32); self.mask = np.zeros((h, w), F32); self.glow = np.zeros((h, w, 3), F32); self.ao = np.ones((h, w), F32)

    def n(self, wl_u, seed, **k): return noise(self.h, self.w, wl_u * self.pu, seed, **k)

    def finish(self, wrap=True, strength=1.0):
        m = 'wrap' if wrap else 'nearest'; gx = ndi.correlate1d(self.ht, [-.5, 0, .5], axis=1, mode=m) * self.pu * strength; gy = ndi.correlate1d(self.ht, [-.5, 0, .5], axis=0, mode='nearest') * self.pv * strength
        n = np.stack([-gx, gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=2, keepdims=True)
        bl = ndi.gaussian_filter(self.ht, 1.2 * self.pu, mode=[('nearest'), m]) ; cav = np.clip((bl - self.ht) * .55, 0, .55); self.ao = np.clip(self.ao - cav, .25, 1); self.nrm = n; return self


def cells_noise(h, w, size, seed):
    """periodic Voronoi: (distance to nearest, second, id)"""
    from scipy.spatial import cKDTree
    r = rs('c', seed); nx, ny = max(1, round(w / size)), max(1, round(h / size)); gx, gy = np.meshgrid(np.arange(nx), np.arange(ny)); p = np.stack([(gx.ravel() + r.uniform(.05, .95, nx * ny)) * w / nx, (gy.ravel() + r.uniform(.05, .95, nx * ny)) * h / ny], 1)
    P = np.vstack([p + [dx, 0] for dx in (-w, 0, w)]); t = cKDTree(P); y, x = np.mgrid[0:h, 0:w]; d, i = t.query(np.stack([x.ravel(), y.ravel()], 1), k=2, workers=-1)
    return d[:, 0].reshape(h, w).astype(F32), d[:, 1].reshape(h, w).astype(F32), (i[:, 0] % len(p)).reshape(h, w)


def rubble(t, seed, size=15.0):
    """field stones and mortar: colour, height"""
    a, b, i = cells_noise(t.h, t.w, size * t.pu * .6, seed); r = rs(seed, 'rub'); e = ss(.6, 2.6, (b - a) / t.pu); p = r.uniform(0, 1, i.max() + 1)[i]; c = mix(np.ones((t.h, t.w, 3), F32) * C(.50, .38, .30), C(.62, .55, .45), p.astype(F32)); c = c * (1 + .10 * t.n(6, seed + 1)[..., None])
    return mix(np.ones_like(c) * C(.55, .51, .44) * (1 + .06 * t.n(2, seed)[..., None]), c, e), e * 1.1 + .12 * t.n(5, seed + 2)


def bricks(t, bl, bh, seed, joint=.45, head=True):
    row = np.floor(t.v / bh); n = max(1, round(t.w / t.pu / bl)); bl = t.w / t.pu / n; u = t.u / bl + (row % 2) * .5; k = np.floor(u); fu, fv = (u - k) * bl, t.v - row * bh; r = rs(seed, 'br'); T = r.uniform(0, 1, (600, 4)).astype(F32); I = ((k % n) * 37 + row * 101).astype(int) % 600
    wob = .12 * t.n(3, seed + 5); d = np.minimum(np.minimum(fu, bl - fu), np.minimum(fv, bh - fv)) + wob; e = ss(joint * .35, joint * .9, d); return e, T[I], fu, fv


def crack(t, wl, seed, width=.02):
    n = t.n(wl, seed, beta=1.9); m = t.n(wl * 2.5, seed + 1); g = np.abs(n); return (1 - ss(0, width, g)) * ss(.5, 1.3, m)


# ---------------------------------------------------------------- strips

def plaster(t, seed=1, ground=False):
    big, mid, fine = t.n(60, seed), t.n(14, seed + 1), t.n(.6, seed + 2, beta=.7); st = t.n(5, seed + 3, ax=1, ay=.06, beta=1.3)
    v = .925 + .009 * big + .005 * mid + .010 * fine; t.col = np.stack([v, v * .985, v * (.955 - .002 * big)], -1); t.ht = .15 * t.n(24, seed + 4, beta=2.4) + .02 * mid + .016 * fine; t.rough[:] = .86 + .02 * mid; t.mask[:] = 1
    top = ss(60, 143, t.v); s = np.clip(st - .5, 0, 2) * (.25 + .75 * top) * (1 if not ground else .7); t.col = mix(t.col, C(.62, .58, .51), np.clip(s * .13, 0, .3))
    ck = crack(t, 70, seed + 7, .012); t.col *= 1 - .42 * ck[..., None]; t.ht -= .12 * ck
    if not ground: return t
    # splash: grey-brown, highest where the wall stays wet
    edge = 20 + 9 * t.n(46, seed + 9, beta=2) + 3.0 * mid; edge = np.maximum(edge * (.62 + .38 * ss(355, 385, t.u)), 3.0); d = 1 - ss(edge * .35, edge * 1.7, t.v); t.col = mix(t.col, C(.47, .425, .36), np.clip(d * (.62 + .10 * mid), 0, .85)); al = d * ss(.3, 1.6, t.n(30, seed + 12)) * .5; t.col = mix(t.col, C(.36, .39, .27), al); t.rough += .05 * d
    tide = np.exp(-((t.v - edge * 1.45) / 1.6) ** 2) * .16; t.col = mix(t.col, C(.70, .68, .63), tide)
    # old repairs in cement, then places where the render has come off
    rep = .6 * ss(2.1, 2.3, t.n(60, seed + 20, beta=2.8) + .10 * fine) * ss(12, 24, t.v); t.col = mix(t.col, C(.76, .725, .66) * (1 + .03 * mid[..., None]), rep * .8); t.ht += rep * .22; t.mask *= 1 - .75 * rep
    f = t.n(70, seed + 21, beta=2.5) + .025 * fine - .75 + 1.75 * (1 - ss(12, 44, t.v)); f = f - 1.3 * (1 - ss(355, 385, t.u)) * ss(0, 12, t.u) - .3; off = ss(2.00, 2.10, f);          # u 0..355 is the well-kept part of the strip, the rest the neglected one
    c, h = rubble(t, seed + 30, 11)
    lay = ss(1.93, 1.97, f) * (1 - off); t.col = mix(t.col, C(.74, .67, .56) * (1 + .05 * fine[..., None]), lay * .85); t.mask *= 1 - lay * .8; t.ht -= lay * .35; t.col = mix(t.col, c * .92, off); t.mask *= 1 - off; t.ht = t.ht * (1 - off) + off * (h * .7 - 1.35)
    t.ao *= 1 - .35 * off * (1 - ss(2.07, 2.25, f))
    return t


def roughcast(t, seed=40):
    a, b, i = cells_noise(t.h, t.w, 1.05 * t.pu, seed); g = 1 - ss(0, .62, a / t.pu); fine = t.n(.5, seed + 2, beta=.6); big, mid = t.n(70, seed), t.n(12, seed + 1); v = .87 + .03 * big + .02 * mid + .05 * (g - .4) + .02 * fine
    t.col = np.stack([v, v * .995, v * .975], -1); t.ht = .30 * g + .03 * fine + .1 * t.n(26, seed + 3, beta=2.2); t.rough[:] = .93; t.mask[:] = 1; st = np.clip(t.n(6, seed + 4, ax=1, ay=.05) - .3, 0, 2) * ss(50, 144, t.v); t.col = mix(t.col, C(.42, .40, .37), np.clip(st * .15, 0, .3))
    edge = np.maximum(7.5 + 3 * t.n(40, seed + 5) + 1 * mid, 2.0); d = 1 - ss(edge * .4, edge * 1.8, t.v); t.col = mix(t.col, C(.38, .35, .30), np.clip(d * .62, 0, .8)); ck = crack(t, 60, seed + 7, .014); t.col *= 1 - .5 * ck[..., None]; t.ht -= .2 * ck; return t


def brickwall(t, seed=60, soot=False):
    e, T, fu, fv = bricks(t, 10.0, 3.2, seed); fine = t.n(.7, seed + 1, beta=.8); base = mix(np.ones((t.h, t.w, 3), F32) * C(.50, .245, .175), C(.62, .36, .25), T[..., 0]); base = mix(base, C(.33, .19, .16), ss(.8, 1, T[..., 1]) * .7) * (1 + .05 * fine[..., None]); mo = np.ones_like(base) * C(.60, .57, .51) * (1 + .05 * fine[..., None])
    t.col = mix(mo, base, e); t.ht = .22 * e + .05 * (T[..., 2] - .5) * e + .02 * fine; t.rough[:] = .88; t.mask[:] = .6; st = np.clip(t.n(8, seed + 4, ax=1, ay=.07) - .2, 0, 2); t.col = mix(t.col, C(.24, .21, .19), np.clip(st * .16, 0, .4)); bl = ss(.9, 2, t.n(26, seed + 6)); t.col = mix(t.col, C(.72, .69, .64), bl * .22)
    if soot: t.col = mix(t.col, C(.10, .09, .085), np.clip((ss(240, 262, t.u) - ss(496, 511, t.u)) * .8 + .1 * t.n(8, seed + 8), 0, .88))          # u 0..240 clean brick, 260..495 the sooty top
    else: d = 1 - ss(5, 17, t.v + 3 * t.n(30, seed + 9)); t.col = mix(t.col, C(.27, .25, .20), d * .5)
    return t


def ashlar(t, seed=80, courses=2, red=.5, dirt=1.0):
    H = (t.h - 2 * PAD) / t.pv; ch = H / courses; row = np.clip(np.floor(t.v / ch), 0, courses - 1); col = np.zeros((t.h, t.w, 3), F32); ht = np.zeros((t.h, t.w), F32); fine, mid = t.n(.6, seed, beta=.7), t.n(8, seed + 1); L = t.w / t.pu
    for q in range(courses):
        r = rs(seed, q); w = r.uniform(26, 48, 99); c = np.cumsum(w); k = np.searchsorted(c, L); c = c[:k] * L / c[k - 1]; k = len(c); i = np.searchsorted(c, t.u[0]) % k; x0 = np.r_[0, c][i]; fu = t.u[0] - x0; W = (np.diff(np.r_[0, c]))[i]; d = np.minimum(np.minimum(fu, W - fu)[None], np.minimum(t.v - q * ch, (q + 1) * ch - t.v)) + .05 * mid; e = ss(.15, 1.3, d); p = r.uniform(0, 1, (k, 2))[i].astype(F32)
        b = mix(np.ones((t.h, t.w, 3), F32) * C(.60, .47, .38), C(.55, .36, .29), (p[:, 0] * red * 1.4)[None] * np.ones((t.h, 1), F32)) * (1 + (.12 * (p[:, 1] - .5))[None, :, None]); m = row == q; col[m] = mix(np.ones_like(b) * C(.52, .48, .42), b, ss(.15, .5, d))[m]; ht[m] = (e * .9)[m]
    bed = t.n(3, seed + 5, ax=.12, ay=1); t.col = col * (1 + .05 * mid[..., None] + .04 * fine[..., None] + .05 * bed[..., None]); t.ht = ht + .06 * mid + .035 * fine + .025 * bed; t.rough[:] = .85; d = 1 - ss(3, 22, t.v + 4 * t.n(26, seed + 7)); t.col = mix(t.col, C(.23, .215, .165), np.clip(d * .7 * dirt, 0, .8)); t.col = mix(t.col, C(.27, .31, .17), np.clip(ss(.9, 2, t.n(12, seed + 8)) * .45, 0, .5) * dirt); return t


def debris(t, seed=95):
    """what a fallen house leaves: whole and broken bricks at all angles, field stone, lumps of render, splinters, shards of pantile, dust in between. The mask lets the house's own colour onto render and dust, a little onto the rest"""
    r = rs(seed, 'deb'); big, mid, fine = t.n(40, seed), t.n(5, seed + 1), t.n(.7, seed + 2, beta=.7); v = .47 + .05 * big + .05 * mid + .04 * fine; t.col = np.stack([v * 1.06, v * .98, v * .86], -1); t.ht = .25 * mid + .08 * fine; z = np.full((t.h, t.w), -9.0, F32); X, Y = np.meshgrid(np.arange(t.w, dtype=F32), np.arange(t.h, dtype=F32)); kinds = ((C(.50, .25, .18), 9.5, 4.6, .26), (C(.60, .35, .25), 5.5, 4.6, .16), (C(.55, .46, .37), 8, 6.5, .16), (C(.83, .79, .70), 7.5, 5.5, .13), (C(.27, .20, .155), 17, 1.7, .11), (C(.56, .29, .18), 7.5, 5.2, .18)); mk = np.zeros((t.h, t.w), F32) + .6; own = (.35, .35, .35, 1.0, 0.0, .3)
    for i in range(2600):
        k = int(r.choice(6, p=[q[3] for q in kinds])); c0, lw, lh, _ = kinds[k]; sc = r.uniform(.75, 1.15) * (1 if k < 2 else r.uniform(.6, 1.3)); a, b = lw * sc * t.pu / 2, lh * sc * t.pu / 2; an = r.uniform(0, np.pi) if k != 4 else r.normal() * .5; cx, cy = r.uniform(0, t.w), r.uniform(0, t.h); R = int(np.hypot(a, b)) + 2; y0, y1 = max(0, int(cy) - R), min(t.h, int(cy) + R); xs = np.arange(int(cx) - R, int(cx) + R) % t.w; sl = np.ix_(np.arange(y0, y1), xs)
        dx = np.arange(int(cx) - R, int(cx) + R)[None] - cx; dy = np.arange(y0, y1)[:, None] - cy; p, q = dx * np.cos(an) + dy * np.sin(an), -dx * np.sin(an) + dy * np.cos(an); nz = mid[sl] * (1.4 if k > 1 else .5); d = (np.minimum(a - np.abs(p), b - np.abs(q)) + nz if k != 2 else (1 - np.hypot(p / a, q / b)) * b + nz) / t.pu; tilt = (r.uniform(-.12, .12) * p + r.uniform(-.12, .12) * q) / t.pu; hh = r.uniform(-1.2, 1.4) + tilt + .5 * ss(0, .6, d); m = (d > 0) & (hh > z[sl])
        if not m.any(): continue
        Z_ = z[sl]; Z_[m] = hh[m] + (.5 * np.cos(q / b * 2.6) if k == 5 else 0 * q)[m]; z[sl] = Z_; M_ = mk[sl]; M_[m] = own[k]; mk[sl] = M_; Cc = t.col[sl]; tn = r.uniform(.78, 1.12); Cc[m] = (c0 * tn * (.62 + .38 * ss(0, .7, d))[..., None] * (1 + .06 * fine[sl])[..., None])[m]; t.col[sl] = Cc
    k = z > -8; t.ht = np.where(k, z + 1.6, t.ht); du = .22 + ss(0, 1.8, big + .5 * mid) * .5; t.col = mix(t.col, C(.60, .57, .50), du); t.mask[:] = mk * (1 - du) + .7 * du; lo = np.clip((ndi.gaussian_filter(t.ht, 5) - t.ht) * .5, 0, .6); t.col *= (1 - lo)[..., None]; t.rough[:] = .93


def sandstone(t, seed, blocks=True):
    """dressed red sandstone: flat, fine parallel tooling, a smooth margin at the edges, tone changing from block to block, light mortar"""
    H = (t.h - 2 * PAD) / t.pv; L = t.w / t.pu; fine, mid, big = t.n(.7, seed, beta=.8), t.n(7, seed + 1), t.n(55, seed + 2); r = rs(seed, 'ss')
    if blocks:
        c = np.cumsum(r.uniform(27, 46, 99)); k = np.searchsorted(c, L); c = c[:k] * L / c[k - 1]; i = np.clip(np.searchsorted(c, t.u[0]), 0, k - 1); x0 = np.r_[0, c][i]; W = np.diff(np.r_[0, c])[i]; d = np.minimum(np.minimum(t.u[0] - x0, W - (t.u[0] - x0))[None] * np.ones((t.h, 1)), np.minimum(t.v, H - t.v)); p, q = r.uniform(0, 1, k)[i][None] * np.ones((t.h, 1)), r.uniform(0, 1, k)[i][None] * np.ones((t.h, 1))
    else:                                                       # four long blocks of 80 u, six of 32 u, each of one tone: pieces start at the head of a block
        E_ = np.array([80, 160, 240, 320, 352, 384, 416, 448, 480, L + 1]); i = np.clip(np.searchsorted(E_, t.u[0], side='right'), 0, 9); d = np.minimum(t.v, H - t.v); p, q = np.array([.55, .15, .80, .38, .92, .10, .62, .30, .74, .45])[i][None] * np.ones((t.h, 1)), np.array([.35, .72, .2, .85, .3, .8, .95, .4, .1, .66])[i][None] * np.ones((t.h, 1)); p, q = p.astype(F32), q.astype(F32)
    b = mix(np.ones((t.h, t.w, 3), F32) * C(.54, .42, .345), C(.585, .505, .415), ss(.45, .9, q)); b = mix(b, C(.50, .36, .295), ss(.62, .2, 1 - p) * 0 + ss(.7, .95, p) * .6) * (.86 + .26 * p)[..., None]; wline = np.exp(-((d - .45) / .45) ** 2) * (.5 + .5 * ss(-.6, .8, mid)); b = b * (1 + .13 * wline)[..., None]; chip = ss(2.3, 2.7, t.n(3.2, seed + 8, beta=2) + 1.5 * np.exp(-d / .55)); b = mix(b, C(.66, .55, .46), chip * .6)
    worn = ss(-.5, .9, t.n(9, seed + 6, beta=2)); tool = np.sin((t.u * .94 + t.v * .34) * 2 * np.pi / .72 + 1.1 * mid) * ss(1.2, 1.9, d) * (1 - .85 * worn); bed = t.n(1.6, seed + 5, ax=.03, ay=1); t.col = b * (1 + .022 * fine + .03 * mid + .022 * bed + .012 * tool)[..., None]; t.ht = .017 * tool + .010 * fine + .03 * mid - .35 * chip; t.rough[:] = .84; t.mask[:] = 1
    if blocks: e = ss(.12, .38, d); t.col = mix(np.ones_like(t.col) * C(.60, .57, .50), t.col, e); t.ht = t.ht * e + .22 * e
    return t


def carve(t):
    """rope moulding over a row of boat-shaped hollows, as on the sill beams of the Werra towns"""
    L = 23.27; fu = (t.u % L) / L; x = np.abs(fu - .5) * 2; top = 2.1 * np.sqrt(np.clip(1 - (x / .86) ** 2.2, 0, 1)); dv = np.abs(t.v - 3.9); boat = ss(-.15, .5, top - dv) * (x < .87); t.ht -= 1.25 * boat * np.clip((top - dv) / 1.6 + .35, 0, 1); rope = (t.v > 6.7) & (t.v < 8.7); f = (t.v - 6.7) / 2; tw = .5 + .5 * np.sin((t.u * 2.7 + t.v * 2.2)); t.ht += np.where(rope, .75 * np.sqrt(np.clip(1 - (2 * f - 1) ** 2, 0, 1)) * (.55 + .45 * tw), 0)
    t.col *= (1 - .42 * boat * np.clip((t.v - 3.4) / 2 + .5, 0, 1))[..., None]; t.col *= np.where(rope, .72 + .36 * tw, 1)[..., None]; e = np.exp(-((np.abs(t.v - 7.7) - 1.05) / .22) ** 2); t.col *= (1 - .5 * e)[..., None]; return t


def pantiles(t, seed=100):
    """clay pantiles, 12 courses: the lower edge follows the roll of each tile, no two courses lie quite level"""
    ch, n = 14.0, 80; tw = t.w / t.pu / n; r = rs(seed); R = r.uniform(0, 1, (12, n, 6)).astype(F32); N12 = noise(12, n, 7, seed + 12, beta=2); k0 = np.floor(t.u / tw).astype(int) % n; f = t.u / tw - np.floor(t.u / tw)
    prof = np.interp(f.ravel(), np.array([0, .12, .3, .5, .62, .74, .86, 1.0]), np.array([.5, .15, 0, .22, .75, 1.35, 1.35, .5])).reshape(f.shape).astype(F32); prof = ndi.gaussian_filter1d(prof, 1.4, axis=1, mode='wrap'); bend = 1.35 * np.clip(prof / 1.3, 0, 1)
    row0 = np.floor((t.v - bend) / ch).astype(int) % 12; lift = (R[row0, k0, 0] - .5) * 1.3; vv = t.v - bend - lift; row = np.floor(vv / ch); ri = row.astype(int) % 12; P = R[ri, k0]; fv = np.clip((vv - row * ch) / ch, 0, 1); lowe = fv
    t.ht = prof * 1.8 + 1.25 * (1 - lowe) + (P[..., 2] - .5) * .6 * (1 - lowe); fine, mid, big = t.n(.6, seed + 1, beta=.7), t.n(5, seed + 2), t.n(60, seed + 3); wide = t.n(150, seed + 9, beta=2.2)
    c = mix(np.ones((t.h, t.w, 3), F32) * C(.555, .325, .25), C(.64, .40, .30), P[..., 3] ** 1.1); c = mix(c, C(.44, .28, .235), ss(.62, 1, P[..., 4]) * .7); c = mix(c, C(.49, .35, .29), np.clip(.35 * wide, 0, .6)); new = (N12[ri, k0] > 1.95).astype(F32); c = mix(c, C(.72, .43, .30), new * .75); c *= (1 + .04 * mid + .04 * fine + .05 * big + .03 * wide)[..., None]
    hd = ss(.94 - .16 * (1 - np.clip(prof / 1.2, 0, 1)), .995, lowe); rl = np.exp(-((f - .80) / .13) ** 2); gut = np.exp(-((f - .30) / .2) ** 2); t.col = c * (1 - .55 * hd[..., None]) * (.91 + .19 * rl)[..., None]; t.col = mix(t.col, C(.20, .155, .125), np.clip(gut * (.42 + .08 * mid + .08 * big), 0, .6))
    mo = ss(.6, 1.9, t.n(9, seed + 6) + .5 * big + .6 * (gut - .4) - .9 + 1.5 * (1 - ss(18, 62, t.v))); t.col = mix(t.col, C(.275, .265, .185), mo * .5); li = .6 * ss(2.0, 2.4, t.n(2.4, seed + 7) + .3 * big); t.col = mix(t.col, C(.62, .62, .52), li * .55); t.ht += .05 * fine + mo * .15; t.rough[:] = .74 + .1 * mo; t.mask[:] = 1; t.ao *= 1 - .5 * hd; return t


def slates(t, seed=130):
    ch = 5.07; sw = 6.4; n = round(t.w / t.pu / sw); sw = t.w / t.pu / n; row = np.floor(t.v / ch); u = t.u / sw + (row * .5) % 1 + .12 * np.sin(row * 2.3); k = np.floor(u); f = u - k; r = rs(seed); R = r.uniform(0, 1, (30, n + 2, 5)).astype(F32); P = R[(row % 30).astype(int), (k % n).astype(int)]; fv = (t.v - row * ch) / ch
    # rounded lower right corner, as in old German slating
    cx = np.clip((f - .5) / .5, 0, 1); edge = .34 * cx ** 2.4; inside = fv > edge; P2 = R[((row - 1) % 30).astype(int), ((np.floor(t.u / sw + ((row - 1) * .5) % 1 + .12 * np.sin((row - 1) * 2.3))) % n).astype(int)]; p = np.where(inside[..., None], P, P2); fv2 = np.where(inside, fv - edge, fv + 1); fine, mid, big = t.n(.5, seed + 1, beta=.7), t.n(4, seed + 2), t.n(50, seed + 3)
    t.ht = .55 * (1 - np.clip(fv2, 0, 1.4) / 1.4) + .12 * (p[..., 0] - .5) + .03 * fine + .05 * t.n(3, seed + 5, ax=.3); v = .315 + .10 * (p[..., 1] - .5) + .012 * mid + .012 * fine + .012 * big; t.col = np.stack([v * 1.03, v * 1.035, v * 1.05], -1) * 1.08; t.col = mix(t.col, C(.36, .30, .25), ss(.86, 1, p[..., 2]) * .5); side = np.minimum(f, 1 - f) * sw; g = (1 - ss(.08, .30, side)) * inside; t.ht -= g * .2; t.col *= (1 - .45 * g - .45 * ss(.86, 1.12, fv2) * (~inside | (fv2 > .8)))[..., None]; t.col = mix(t.col, C(.27, .29, .19), ss(1.2, 2.3, t.n(9, seed + 6)) * .4); t.rough[:] = .55 + .08 * mid; t.mask[:] = 1; return t


def wood(t, seed, a, b, painted=None, boards=0, wear=.5):
    g = t.n(3.0, seed, ax=.035, ay=1.0, beta=1.0); g2 = t.n(.9, seed + 1, ax=.03, ay=1, beta=.8); mid, big = t.n(6, seed + 2, ax=.3), t.n(50, seed + 3, ax=.5); kn = ss(2.3, 2.9, t.n(3.2, seed + 4, ax=.45, beta=2)); H = (t.h - 2 * PAD) / t.pv
    t.col = mix(np.ones((t.h, t.w, 3), F32) * C(*a), C(*b), np.clip(.5 + .20 * g + .32 * big, 0, 1)) * (1 + .05 * g2 + .05 * mid + .05 * big)[..., None]; t.col = mix(t.col, C(*a) * .45, kn * .7); t.ht = .055 * g + .03 * g2 + .06 * mid + .05 * kn; t.rough[:] = .84 + .03 * g
    if painted is not None:
        p = C(*painted) * (1 + .02 * mid + .012 * g2)[..., None]; w = ss(wear, wear + .25, .55 * t.n(5, seed + 7, ax=.25) + .5 * g + .3 * t.n(1.2, seed + 8, ax=.4)); t.col = mix(p, t.col * C(1.5, 1.45, 1.4), w); t.ht = t.ht * (.3 + .7 * w) + (1 - w) * .09; t.rough = .52 * (1 - w) + t.rough * w; t.mask = 1 - w
    ck = ss(1.9, 2.25, t.n(2.2, seed + 9, ax=.018, ay=1, beta=1.2)) * (1 if painted is None else .3); t.col *= (1 - .7 * ck)[..., None]; t.ht -= .32 * ck
    if boards:
        bw = H / boards; k = np.clip(np.floor(t.v / bw), 0, boards - 1); f = np.minimum(t.v - k * bw, (k + 1) * bw - t.v); e = ss(.1, .4, f + .05 * mid); r = rs(seed, 'b').uniform(-.12, .12, boards).astype(F32); t.col *= ((.25 + .75 * e) * (1 + r[k.astype(int)]))[..., None]; t.ht = t.ht - .7 * (1 - e)
        sh = rs(seed, 's').randint(0, t.w, boards)
    else: e = ss(-.3, .9, np.minimum(t.v, H - t.v)); t.col *= (.72 + .28 * e)[..., None]; t.ht -= .35 * (1 - e)
    return t


def paint_strips(name, t):
    if name == 'plaster': plaster(t, 1)
    elif name == 'plaster_g': plaster(t, 2, True)
    elif name == 'rough': roughcast(t)
    elif name == 'brick': brickwall(t)
    elif name == 'base': sandstone(t, 85); d = 1 - ss(1, 11, t.v + 3 * t.n(24, 87)); t.col = mix(t.col, C(.25, .235, .19), np.clip(d * .72, 0, .8)); t.col = mix(t.col, C(.27, .30, .18), np.clip(ss(.7, 2, t.n(10, 88)) * .5 * (1 - ss(4, 15, t.v)), 0, .5))
    elif name == 'rubble': debris(t)
    elif name == 'tile': pantiles(t)
    elif name == 'slate': slates(t)
    elif name == 'timber': wood(t, 200, (.225, .175, .142), (.36, .29, .235)); t.mask[:] = 1
    elif name == 'timber2': wood(t, 220, (.25, .20, .16), (.40, .335, .275)); t.mask[:] = 1
    elif name == 'timber_r': wood(t, 240, (.16, .11, .09), (.30, .22, .17), painted=(.40, .165, .13), wear=.85); t.mask[:] = 1
    elif name == 'boards': wood(t, 260, (.34, .30, .26), (.52, .47, .41), boards=2); t.mask[:] = 1
    elif name == 'white': wood(t, 280, (.30, .24, .19), (.46, .38, .31), painted=(.83, .815, .77), wear=1.85)
    elif name == 'white2': wood(t, 290, (.28, .22, .17), (.42, .35, .28), painted=(.73, .66, .53), wear=1.5)
    elif name == 'paint_g': wood(t, 300, (.24, .19, .15), (.40, .33, .27), painted=(.93, .93, .93), wear=1.85)
    elif name == 'zinc': m, s = t.n(9, 320), t.n(3, 321, ax=1, ay=.1); v = .50 + .05 * m; t.col = np.stack([v, v * 1.02, v * 1.05], -1); t.col = mix(t.col, C(.30, .29, .27), np.clip(.3 * ss(.3, 2, s) + .2 * ss(.5, 2, m), 0, .5)); t.rough[:] = .5 + .06 * m; t.metal[:] = .55; t.ht = .03 * m
    elif name == 'stone': sandstone(t, 340, False)
    elif name == 'carved': wood(t, 200, (.225, .175, .142), (.36, .29, .235)); t.mask[:] = 1; carve(t)
    elif name == 'brick_c': brickwall(t, 360, True)
    elif name == 'ridge': f, m, b = t.n(.6, 380, beta=.7), t.n(6, 381), t.n(40, 382); t.col = mix(np.ones((t.h, t.w, 3), F32) * C(.555, .33, .25), C(.64, .405, .305), np.clip(.45 + .3 * b, 0, 1)) * (1 + .06 * m + .04 * f)[..., None]; t.col = mix(t.col, C(.21, .20, .13), ss(.4, 1.9, m + .4 * b) * .55); t.ht = .04 * f + .06 * m; t.rough[:] = .78; t.mask[:] = 1
    return t


# ---------------------------------------------------------------- cells

def font(sz, bold=True, serif=True):
    for n in (('Caladea-Bold.ttf' if serif else 'Carlito-Bold.ttf'), 'DejaVuSerif-Bold.ttf', 'timesbd.ttf', 'arialbd.ttf'):
        for d in ('/usr/share/fonts', 'C:/Windows/Fonts'):
            for root, _, fs in os.walk(d):
                if n in fs: return ImageFont.truetype(os.path.join(root, n), sz)
    return ImageFont.load_default(sz)


def folds(w, n, seed, amp=1.0):
    """cloth hanging in folds: three widths of fold, none of them regular"""
    x = np.linspace(0, 1, w, dtype=F32); r = rs('f', seed); y = x + .035 * np.sin(x * 9 + r.uniform(0, 6)) + .02 * np.sin(x * 23 + r.uniform(0, 6)); return ((np.sin(y * n * 6.283 + r.uniform(0, 6)) * .5 + np.sin(y * n * 1.73 * 6.283 + r.uniform(0, 6)) * .28 + np.sin(y * n * .41 * 6.283 + r.uniform(0, 6)) * .5) * amp).astype(F32)


def glassback(t, x0, x1, y0, y1, seed, kind):
    """what lies behind the panes: a dark room with curtains"""
    h, w = y1 - y0, x1 - x0; gy = np.linspace(0, 1, h, dtype=F32)[:, None]; gx = np.linspace(0, 1, w, dtype=F32)[None]; c = np.ones((h, w, 3), F32) * C(.055, .058, .058); c *= (1.35 - .7 * gy)[..., None]; net = np.zeros((h, w), F32)
    if kind == 0:                                              # two nets gathered to the sides, a valance on top
        e = .30 + .16 * gy; l = ss(0, .03, e - gx); r = ss(0, .03, e - (1 - gx)); net = np.maximum(l, r); net = np.maximum(net, ss(0, .02, .17 + .018 * np.sin(gx * 60) - gy))
    elif kind == 1: net = ss(0, .015, gy - .47); pot = ((np.abs(gx - .7) < .10) & (gy > .84)); lf = 0
    elif kind == 2: net = np.ones((h, w), F32) * ss(.004, .02, np.abs(gx - .5 + .012 * np.sin(gy * 7)))
    elif kind == 3: net = ss(0, .008, .36 - gy); 
    f = folds(w, 13 if kind != 3 else 0.01, seed)[None]; lace = .9 + .1 * np.sin(np.arange(w) * .8)[None] * np.sin(np.arange(h) * .8)[:, None]; nc = C(.80, .785, .73) if kind != 3 else C(.60, .54, .42); drift = noise(h, w, 200, seed + 3, ax=.5, beta=2.4); hem = 1 - .16 * ((np.abs(gy - .955) < .004) | (np.abs(gy - .925) < .003)); sh = (.86 + .085 * f + .03 * drift) * (.985 + .03 * (lace - .9) if kind < 2 else 1) * (.97 - .26 * gy) * hem * (1 - .3 * np.exp(-((gy - .055) / .012) ** 2)); c = mix(c, nc * sh[..., None].astype(F32), net * (.86 if kind < 2 else .93))
    if kind == 1:
        c[pot] = (C(.40, .215, .14) * (1.15 - 1.4 * np.abs(gx - .66))[..., None] * np.ones_like(c))[pot]; rim = (np.abs(gx - .7) < .115) & (np.abs(gy - .845) < .012); c[rim] = C(.46, .26, .17); r = rs('leaf', seed); G = [C(.13, .21, .09), C(.20, .30, .13), C(.09, .15, .07)]
        for i in range(56):
            an = r.uniform(-2.9, .3) if i % 5 else r.uniform(-1.9, -1.1); rad = r.uniform(.2, 1); cx, cy = .7 + np.cos(an) * .125 * rad, .80 + np.sin(an) * .105 * rad; ro = an + r.normal() * .5; X, Y = (gx - cx), (gy - cy) * h / w; p, q = X * np.cos(ro) + Y * np.sin(ro), -X * np.sin(ro) + Y * np.cos(ro); e = (p / .036) ** 2 + (q / .014) ** 2; m = e < 1; c[m] = (G[i % 3] * (1.25 - .5 * e)[..., None] * (1 - .35 * (np.abs(q) < .002))[..., None])[m]
        for i in range(5): m = np.hypot(gx - .7 - r.uniform(-.09, .09), (gy - .715 - r.uniform(-.03, .04)) * h / w) < .014; c[m] = C(.55, .10, .09)
    return c.astype(F32)


def window_cell(t, kind, seed, W=40.0, H=56.0, style='old'):
    h, w = t.h, t.w; px = w / W; k = int(2.6 * px); m = int(1.5 * px); fr = np.zeros((h, w), F32); fr[:k] = fr[-k:] = 1; fr[:, :k] = fr[:, -k:] = 1; cx = w // 2 if style == 'old' else int(w * .66); fr[:, cx - m:cx + m] = 1; bars = np.zeros((h, w), F32); b = max(3, int(.62 * px))
    if style == 'old':
        for f in (.355, .665): y = int(h * f); bars[y - b:y + b] = 1
    lit = kind == 'lit'; bk = glassback(t, 0, w, 0, h, seed, {'lit': 0, 'broken': 4, 'sixty': 2}.get(kind, kind)); t.col = bk.copy(); gx, gy = np.meshgrid(np.linspace(0, 1, w, dtype=F32), np.linspace(0, 1, h, dtype=F32))
    if lit: g = np.exp(-((gx - .5) ** 2 + (gy - .35) ** 2) / .16); warm = mix(np.ones_like(bk) * C(.42, .24, .10), C(1, .74, .40), g); lum = np.clip(bk.mean(2) * 1.1 + .35, 0, 1); t.col = warm * lum[..., None]; t.glow = t.col * .8 * (1 - np.maximum(fr, bars))[..., None]
    # old glass: each pane bends its reflection a little; a faint sky veil
    t.col += (.045 + .05 * (1 - gy) + .02 * noise(h, w, 260, seed + 5, beta=2.4))[..., None] * C(.8, .95, 1.05) * (1 - .6 * lit); sl = rs('tilt', seed).uniform(-.0105, .0105, (2, 4, 4)); gi, gj = np.clip((gx * 2).astype(int), 0, 1), np.clip((gy * 3).astype(int), 0, 2); t.ht = (.03 * noise(h, w, 240, seed + 6, beta=3.2) + sl[0][gi, gj] * gx * w / px + sl[1][gi, gj] * gy * h / px).astype(F32); t.rough[:] = .13          # every pane sits a little differently; t.mask[:] = 0
    if kind == 'broken':
        r = rs('brk', seed); from_ = Image.new('L', (w, h), 0); d = ImageDraw.Draw(from_)
        for px_, py_, sx_, sy_, k_ in ((.27, .19, .24, .17, 22), (.80, .55, .10, .07, 9), (.30, .90, .20, .09, 13)):
            pts = [(w * px_ + np.cos(a) * r.choice([.35, .6, 1]) * r.uniform(.8, 1.1) * w * sx_, h * py_ + np.sin(a) * r.choice([.35, .6, 1]) * r.uniform(.8, 1.1) * h * sy_) for a in np.linspace(0, 6.28, k_)[:-1]]; d.polygon(pts, fill=255)
        ho = np.asarray(from_, F32) / 255; t.col = mix(t.col, C(.016, .016, .016), ho); t.rough = np.where(ho > .5, .95, t.rough); ed = np.clip(ndi.gaussian_filter(ho, 1.6) - ho, 0, 1) * 1.6; t.col = mix(t.col, C(.62, .70, .70), np.clip(ed, 0, .8))
    s = np.maximum(fr, bars); sh = np.clip(ndi.gaussian_filter(s, .55 * px) * 1.1 - s, 0, 1); t.col *= (1 - .62 * sh)[..., None]; p = (.825 + .012 * noise(h, w, 50, seed + 9) + .008 * noise(h, w, 5, seed + 10, beta=.8)); c = np.stack([p, p * .985, p * .935], -1); ed = np.clip(ndi.gaussian_filter(s, 2.2) - .55, 0, .45) / .45; wd = ss(2.1, 2.6, noise(h, w, 34, seed + 11) + .8 * (gy > .93)); c = mix(c, C(.42, .35, .28), wd * .8); c *= (.80 + .2 * ed)[..., None]
    seam = ((np.abs(np.arange(w) - cx) < 1.5)[None] * np.ones((h, 1))) * .65; c *= (1 - seam)[..., None]; t.col = mix(t.col, c, s); t.ht = np.where(s > 0, .55 * fr + .3 * bars * (1 - fr) + .02 * noise(h, w, 9, seed + 12), t.ht); t.rough = np.where(s > 0, .5, t.rough); t.mask = np.where(s > 0, 1 - .7 * wd, t.mask).astype(F32); t.ao *= 1 - .4 * sh; return t


def boards_cell(t, seed, horizontal=True, n=6, a=(.38, .32, .26), b=(.58, .51, .42), nails=True, gap_dark=True):
    h, w = t.h, t.w; L = h if horizontal else w; k = np.floor(np.arange(L) * n / L); f = np.abs(np.arange(L) * n / L - k - .5) * 2; e = 1 - ss(.93, .99, f); r = rs('bc', seed); tone = r.uniform(.8, 1.12, n)[k.astype(int)]; e2, tn = (e[:, None], tone[:, None]) if horizontal else (e[None], tone[None]); g = noise(h, w, 34, seed, ax=.04 if horizontal else 1, ay=1 if horizontal else .04, beta=1.0)
    c = mix(np.ones((h, w, 3), F32) * C(*a), C(*b), np.clip(.5 + .3 * g, 0, 1)) * tn[..., None]; t.col = (c * (.12 + .88 * e2)[..., None]).astype(F32); t.ht = (.09 * g + .9 * e2 + .3 * (tn - 1)).astype(F32); t.rough[:] = .85; return t


def paint_cell(name, t):
    h, w = t.h, t.w; gx, gy = np.meshgrid((np.arange(w, dtype=F32) + .5) / w, (np.arange(h, dtype=F32) + .5) / h)
    def text(lines, colr, serif=True):
        im = Image.new('L', (w, h), 0); d = ImageDraw.Draw(im)
        for s, x, y, sz, sp in lines:
            fo = font(sz, True, serif); tw = sum(d.textlength(q, font=fo) + sp for q in s) - sp; X = w * x - tw / 2
            for q in s: d.text((X, h * y), q, fill=255, font=fo, anchor='lm'); X += d.textlength(q, font=fo) + sp
        m = np.asarray(im, F32) / 255; wr = ss(-2.4, -1.6, noise(h, w, 9, 77, beta=1.4)); m = m * wr; t.col = mix(t.col, C(*colr), m * .92); t.mask *= 1 - m; t.ht += .06 * m
    if name in ('win0', 'win1', 'win2', 'win3'): window_cell(t, int(name[3]), 400 + int(name[3]) * 20)
    elif name == 'winlit': window_cell(t, 'lit', 480)
    elif name == 'winbroken': window_cell(t, 'broken', 500)
    elif name == 'win60': window_cell(t, 'sixty', 520, W=60.0, style='60')
    elif name == 'winboard':                                   # planks nailed across the frame, none of them level
        window_cell(t, 3, 545); t.col *= .55; r = rs('planks'); y = -.02; b_ = Tile(h, w, 11.6, 11.6, 0); boards_cell(b_, 540, True, 6)
        while y < 1:
            wd = r.uniform(.105, .15); an = np.tan(np.radians(r.uniform(-4.5, 4.5))); c_ = (gy - y - wd / 2) * h - (gx - .5) * w * an; dd = wd * h / 2 - np.abs(c_); q = dd > 0; e = ss(0, 4, dd); sh = (dd > -14) & (c_ > 0) & ~q; t.col[sh] *= .45; nail = np.zeros((h, w), bool)
            for nx in (.05, .955): nail |= np.hypot((gx - nx) * w, c_) < 3.4
            t.col[q] = (b_.col * r.uniform(.75, 1.15) * (.45 + .55 * e)[..., None])[q]; t.ht[q] = (1.6 * e + .3 * b_.ht)[q]; t.rough[q] = .85; t.mask[q] = 0; t.col[nail & q] = .08; y += wd + r.uniform(.01, .055)
    elif name == 'shutter':
        n = 26; fv = gy * n % 1; m = (gx > .13) & (gx < .87) & (((gy > .05) & (gy < .47)) | ((gy > .52) & (gy < .95))); g = noise(h, w, 30, 560, ax=1, ay=.05); v = .92 + .02 * g; t.col = np.stack([v] * 3, -1); lou = m * (1 - fv); t.ht = np.where(m, -1.0 + .9 * fv, .02 * g).astype(F32); t.col *= np.where(m, .45 + .55 * ss(0, .5, fv), 1)[..., None]; ed = ndi.gaussian_filter(m.astype(F32), 5) * (1 - m); t.col *= (1 - .25 * ed)[..., None]; wd = ss(2.2, 2.6, noise(h, w, 26, 561)); t.col = mix(t.col, C(.42, .37, .31), wd * .7); t.mask = (1 - .8 * wd).astype(F32); t.rough[:] = .62; t.col = t.col.astype(F32)
    elif name in ('door0', 'door1'):
        seed = 580 + int(name[-1]); g = noise(h, w, 26, seed, ax=1, ay=.04, beta=1.0); v = .92 + .02 * g; t.col = np.stack([v] * 3, -1).astype(F32); t.ht = .03 * g; t.mask[:] = 1; t.rough[:] = .5; px = w / 48.0
        def panel(x0, x1, y0, y1, glass=False):
            d = np.minimum(np.minimum(gx - x0, x1 - gx) * w, np.minimum(gy - y0, y1 - gy) * h) / px; i = d > 0; t.ht[i] = (-.9 + .9 * ss(1.0, 3.2, d) if not glass else np.full_like(d, -.8))[i]; ln = np.exp(-((d - .3) / .45) ** 2); t.col *= (1 - .5 * ln)[..., None]
            if glass: q = d > .5; t.col[q] = (np.ones((h, w, 3), F32) * C(.10, .115, .115) * (1.7 - 1.1 * gy)[..., None])[q]; t.mask[q] = 0; t.rough[q] = .12; t.ht[q] = -.8 + (.05 * noise(h, w, 60, seed + 3, beta=2.5))[q]
        if name == 'door0':
            for x0, x1 in ((.13, .46), (.54, .87)): panel(x0, x1, .07, .38, True); panel(x0, x1, .45, .62); panel(x0, x1, .68, .90)
            t.col[:, int(.495 * w):int(.505 * w)] *= .35
        else:
            r = np.abs(gx - .5) * w + np.abs(((gy - .06) * h) % (.44 * h) - .22 * h); s = (r / (px * 4.6)) % 1; t.ht -= .5 * (1 - ss(.05, .16, np.minimum(s, 1 - s))); t.col *= (.55 + .45 * ss(.03, .14, np.minimum(s, 1 - s)))[..., None]; b = (gx < .1) | (gx > .9) | (gy < .05) | (gy > .86) | (np.abs(gy - .5) < .035); t.ht[b] = .5; t.col[b] = np.stack([v] * 3, -1)[b]
            fr_ = (gx > .30) & (gx < .70) & (gy > .09) & (gy < .27); t.ht[fr_] = .9; t.col[fr_] = np.stack([v] * 3, -1)[fr_]; dd = np.minimum(np.minimum(gx - .30, .70 - gx) * w, np.minimum(gy - .09, .27 - gy) * h) / px; t.col *= (1 - .45 * np.exp(-((dd + .15) / .3) ** 2))[..., None]; panel(.345, .655, .11, .25, True)
            gr = ((np.abs((gx * w + gy * h) / px % 5.0 - 2.5) < .28) | (np.abs((gx * w - gy * h) / px % 5.0 - 2.5) < .28)) & (gx > .35) & (gx < .65) & (gy > .113) & (gy < .247); t.col[gr] = .07; t.metal[gr] = .6; t.mask[gr] = 0; t.ht[gr] = .5; t.rough[gr] = .5
        k = gy > .895; t.col[k] = C(.33, .31, .275); t.metal[k] = .6; t.mask[k] = 0; t.rough[k] = .55; t.ht[k] = .35; t.col = mix(t.col, C(.36, .32, .26), ss(.74, 1, gy) * .3 * (1 - k)); hx = .885 if name == 'door1' else .56; X, Y = (gx - hx) * w / px, (gy - .575) * h / px; br = C(.46, .37, .21)
        pl = (np.abs(X) < 1.0) & (np.abs(Y) < 4.6); lv = (np.abs(Y + 1.6 - .06 * X) < .5) & (X > -5.4) & (X < .5); kh = (np.hypot(X, Y - 1.6) < .42) | ((np.abs(X) < .2) & (Y > 1.6) & (Y < 2.6)); t.col *= (1 - .45 * np.exp(-np.maximum(np.maximum(np.abs(X) - 1, np.abs(Y) - 4.6), 0) / .5) * ~pl)[..., None]
        for q, z in ((pl, .8), (lv, 1.7)): t.col[q] = br * (1.15 if z > 1 else 1); t.metal[q] = .85; t.mask[q] = 0; t.rough[q] = .33; t.ht[q] = z
        t.col[kh] = .03; sl = (np.abs(gx - .5 if name == 'door1' else gx - .30) * w / px < 5.2) & (np.abs(gy - (.5 if name == 'door1' else .415)) * h / px < 1.1); t.col[sl] = br * .9; t.metal[sl] = .8; t.mask[sl] = 0; t.ht[sl] = .8; t.rough[sl] = .4; hg = (gx < .055) & ((np.abs(gy - .16) < .022) | (np.abs(gy - .80) < .022)); t.col[hg] = .10; t.metal[hg] = .5; t.mask[hg] = 0; t.ht[hg] = 1.1
        use = np.exp(-(X ** 2 / 14 + Y ** 2 / 60)) * .5; t.col = mix(t.col, C(.30, .26, .21), use * t.mask * .6)
        gr_ = np.clip(ndi.gaussian_filter((t.ht < -.25).astype(F32), 3) * 3, 0, 1); wmap = np.clip(.05 + .55 * gr_ + 1.0 * ss(.76, .9, gy) + 1.1 * use, 0, 1); wd = ss(1.35, 1.75, noise(h, w, 16, seed + 5, ax=1, ay=.35)) * wmap; t.col = mix(t.col, C(.38, .32, .26), wd * .7 * t.mask); t.mask *= 1 - wd * .8
    elif name in ('shop0', 'shop1'):
        # the blind is down: linen on a roller, a gap of display at the foot with a few goods and a card
        sd = 600 + int(name[-1]); fo = noise(h, w, 120, sd, ax=1, ay=.12, beta=2); y0 = .70 if name == 'shop0' else .64; bl = ss(0, .006, y0 + .012 * (gx - .4) - gy); t.col = np.ones((h, w, 3), F32) * C(.060, .056, .050) * (1.3 - .5 * gy)[..., None]; lin = np.ones((h, w, 3), F32) * C(.63, .58, .465) * (1 + .045 * fo + .02 * np.sin(np.arange(h) * 1.3)[:, None])[..., None]; lin = mix(lin, C(.44, .39, .30), ss(.93, 1, gy / y0) * .5); sun_ = noise(h, w, 300, sd + 1); lin *= (1 + .05 * sun_)[..., None]; t.col = mix(t.col, lin, bl); hem = np.exp(-((gy - y0 + .012) / .006) ** 2) * bl; t.col *= (1 - .3 * hem)[..., None]
        r = rs('goods', sd); im = Image.new('RGB', (w, h)); mk = Image.new('L', (w, h), 0); d, dm = ImageDraw.Draw(im), ImageDraw.Draw(mk); fl = int(h * .965); d.rectangle([0, fl, w, h], fill=(92, 78, 60)); dm.rectangle([0, fl, w, h], fill=255); x = 26
        while x < w - 60:
            q = r.randint(4); gw, gh = r.randint(34, 62), r.randint(60, 128); c0 = [(150, 142, 120), (112, 74, 44), (128, 44, 34), (62, 84, 70), (176, 164, 128), (52, 66, 92)][r.randint(6)]
            if q == 0:                                          # jar
                d.rounded_rectangle([x, fl - gh, x + gw, fl], 9, fill=(120, 126, 118)); d.rectangle([x + 4, fl - gh * .62, x + gw - 4, fl - 3], fill=c0); d.rectangle([x + 5, fl - gh - 9, x + gw - 5, fl - gh + 2], fill=(120, 96, 52)); d.line([x + 8, fl - gh + 8, x + 8, fl - 10], fill=(190, 200, 196), width=3)
            elif q == 1: d.rectangle([x, fl - gh, x + gw, fl], fill=c0); d.rectangle([x + 5, fl - gh * .75, x + gw - 5, fl - gh * .4], fill=(206, 196, 164)); d.line([x + gw - 2, fl - gh, x + gw - 2, fl], fill=tuple(int(v * .6) for v in c0), width=5)
            elif q == 2: gh = int(gh * .7); d.polygon([(x + 5, fl - gh), (x + gw - 5, fl - gh), (x + gw, fl), (x, fl)], fill=(186, 178, 156)); d.ellipse([x + 8, fl - gh - 12, x + gw - 8, fl - gh + 8], fill=(214, 210, 198))
            else: gh = int(gh * .55); gw += 30; d.rectangle([x, fl - gh, x + gw, fl], fill=(116, 88, 58)); [d.line([x, fl - gh + j, x + gw, fl - gh + j], fill=(66, 48, 32), width=3) for j in range(8, gh, 15)]
            dm.rectangle([x, fl - gh - 12, x + gw, fl], fill=255); x += gw + r.randint(6, 40)
        A = np.asarray(im, F32) / 255; M = (np.asarray(mk, F32) / 255) * (A.sum(2) > 0); A = np.stack([ndi.gaussian_filter(A[..., i_], 3) for i_ in range(3)], -1); M = ndi.gaussian_filter(M, 2); t.col = mix(t.col, A * .42, M * (1 - bl)); im = Image.new('RGB', (w, h)); mk = Image.new('L', (w, h), 0); d, dm = ImageDraw.Draw(im), ImageDraw.Draw(mk); X, Y = int(w * .56), int(h * .30); d.rectangle([X, Y, X + 190, Y + 118], fill=(226, 219, 198)); dm.rectangle([X, Y, X + 190, Y + 118], fill=255 if name == 'shop0' else 0); fo_ = font(31); d.text((X + 95, Y + 36), 'Heute', fill=(60, 44, 36), font=fo_, anchor='mm'); d.text((X + 95, Y + 78), 'geschlossen', fill=(60, 44, 36), font=fo_, anchor='mm'); M = np.asarray(mk.rotate(-3, center=(X + 95, Y)), F32) / 255; A = np.asarray(im.rotate(-3, center=(X + 95, Y)), F32) / 255; t.col = mix(t.col, A * .9, M)
        t.col += (.035 + .05 * (1 - gy))[..., None] * C(.85, .97, 1.05); t.rough[:] = .11; t.ht = .03 * noise(h, w, 400, sd + 8, beta=3.2); e = np.minimum(np.minimum(gx, 1 - gx) * w, np.minimum(gy, 1 - gy) * h); t.col *= (.55 + .45 * ss(20, 60, e))[..., None]
    elif name.startswith('good'):                              # fronts of tins, cartons, a crate, price cards
        i = int(name[4]); base = [C(.55, .13, .10), C(.13, .25, .36), C(.80, .73, .55), C(.62, .47, .16), C(.17, .33, .22), None, C(.90, .87, .78), C(.72, .70, .66)][i]; px_ = w / 6.0; r = rs('good', i); t.rough[:] = [.35, .35, .8, .8, .35, .85, .9, .4][i]
        if i == 5:
            t.col[:] = C(.09, .07, .055); g = noise(h, w, 20, 660 + i, ax=.1)
            for k in range(3): m = np.abs(gy - (.17 + .33 * k)) < .135; t.col[m] = (C(.55, .43, .29) * (.9 + .1 * k + .06 * g)[..., None])[m]; t.ht[m] = .5
            m = np.abs(gx - .5) > .42; t.col[m] = C(.48, .37, .25); t.ht[m] = .8; m = (np.abs(np.abs(gx - .5) - .46) < .015) & (np.abs((gy * 3) % 1 - .5) < .06); t.col[m] = .1
        else:
            t.col[:] = base; cy = 1 - .45 * np.abs(gx - .5) ** 2 * 4 if i in (0, 1, 4, 7) else np.ones_like(gx); bd = (gy > .30) & (gy < .68); t.col[bd] = [C(.90, .85, .70), C(.88, .84, .72), C(.50, .16, .12), C(.90, .84, .66), C(.86, .82, .68), None, base, C(.20, .30, .42)][i]; words = ['Salz', 'Kaffee', 'Seife', 'Senf', 'Tee', '', '0,85', 'Lack'][i]; im = Image.new('L', (w * 4, h * 4), 0); ImageDraw.Draw(im).text((w * 2, h * 1.96), words, fill=255, font=font(int(min(w * 4 / max(len(words), 3) * 1.55, h * 1.1))), anchor='mm'); m = np.asarray(im.resize((w, h), Image.LANCZOS), F32) / 255; t.col = mix(t.col, C(.12, .09, .08) if i not in (2, 7) else C(.92, .88, .76), m * .9); t.col *= cy[..., None]; e = np.minimum(gy, 1 - gy); t.col *= (.7 + .3 * ss(0, .05, e))[..., None]
    elif name.startswith('sign'):
        t.col[:] = .88; g = noise(h, w, 20, 640, ax=.05); t.col *= (1 + .025 * g)[..., None]; t.mask[:] = 1; t.rough[:] = .5; e = np.minimum(np.minimum(gx, 1 - gx) * w, np.minimum(gy, 1 - gy) * h); ln = np.exp(-((e - 11) / 2.4) ** 2); t.col = mix(t.col, C(.76, .66, .42), ln * .8); t.mask *= 1 - ln * .8; q = int(name[-1]); s, sz, sp, serif = [('KOLONIALWAREN', 46, 7, True), ('Bäckerei', 74, 3, True), ('DROGERIE', 54, 14, False), ('Schreibwaren', 62, 1, False), ('OBST  GEMÜSE', 50, 5, False), ('Schuhmacher', 60, 2, True)][q]; text([(s, .5, .52, sz, sp)], (.90, .84, .66), serif); t.col = mix(t.col, C(.4, .36, .3), ss(2.3, 2.8, noise(h, w, 30, 643)) * .5)
    elif name == 'stove':
        n = 4; fu, fv = gx * n % 1, gy * n % 1; d = np.minimum(np.minimum(fu, 1 - fu), np.minimum(fv, 1 - fv)); r = np.hypot(fu - .5, fv - .5); e = ss(.015, .05, d); t.ht = (1.0 * e + .9 * (1 - ss(.0, .36, r)) * 1.0 - .5 * ss(.36, .40, r) * (1 - ss(.40, .45, r))).astype(F32); v = noise(h, w, 60, 660); t.col = mix(np.ones((h, w, 3), F32) * C(.17, .34, .23), C(.30, .47, .30), np.clip(.5 + .25 * v, 0, 1)); t.col *= (1 - .35 * ss(.36, .40, r) * (1 - ss(.40, .45, r)))[..., None]; t.col = mix(np.ones_like(t.col) * C(.30, .28, .24), t.col, e); t.rough = (.14 + .7 * (1 - e)).astype(F32); t.glow = t.col * .10
    elif name == 'paper':
        t.col[:] = C(.84, .76, .60); s = .5 + .5 * np.sin(gx * 2 * np.pi * 20); t.col *= (.93 + .07 * s)[..., None]; r = np.hypot((gx * 20 % 1) - .5, ((gy * 20 + .5 * np.floor(gx * 20)) % 1) - .5); t.col = mix(t.col, C(.58, .38, .26), (1 - ss(.11, .2, r)) * .32); k = gy > .66; t.col[k] = (C(.40, .27, .17) * (1 + .05 * noise(h, w, 20, 680, ax=1, ay=.06))[..., None])[k]; t.col *= (1 - .55 * np.exp(-((gy - .66) / .008) ** 2))[..., None]; t.mask = (1 - k).astype(F32); t.rough[:] = .85; t.glow = t.col * .16
    elif name == 'fabric':                                     # upper half linen, lower half red check
        f = folds(w, 6, 5)[None]; lin = C(.86, .82, .70) * (.88 + .1 * f)[..., None]; a, b = np.floor(gx * 16) % 2, np.floor(gy * 32) % 2; ch = mix(np.ones((h, w, 3), F32) * C(.86, .80, .70), C(.60, .12, .10), ((a + b) * .5).astype(F32)); t.col = np.where((gy < .5)[..., None], np.ones((h, w, 3), F32) * lin, ch).astype(F32); wv = np.sin(np.arange(h) * 1.6)[:, None] * np.sin(np.arange(w) * 1.6)[None]; t.col *= (1 + .04 * wv)[..., None].astype(F32); t.ht = (.05 * wv).astype(F32); t.rough[:] = .95; t.glow = t.col * .12
    elif name == 'floor': boards_cell(t, 700, False, 5, (.36, .24, .15), (.52, .37, .24)); t.glow = t.col * .08
    elif name == 'beam_end':
        r = np.hypot(gx - .5, gy - .42); rg = np.sin(r * 90 + 2 * noise(h, w, 50, 720)) * .5 + .5; t.col = mix(np.ones((h, w, 3), F32) * C(.17, .125, .10), C(.30, .235, .185), rg * .6 + .2 * np.clip(noise(h, w, 20, 721), 0, 1)); a = np.arctan2(gy - .42, gx - .5); ck = np.exp(-(np.sin(a * 1.5 + .7) / .05) ** 2) * ss(.05, .12, r) * (1 - ss(.25, .5, r)); t.col *= (1 - .7 * ck)[..., None]; e = np.minimum(np.minimum(gx, 1 - gx), np.minimum(gy, 1 - gy)); t.col *= (.6 + .4 * ss(0, .1, e))[..., None]; t.ht = (.1 * rg - .4 * ck).astype(F32); t.rough[:] = .85; t.mask[:] = 1; gl = np.exp(-((gy - .62) / .03) ** 2); t.ht -= .4 * gl.astype(F32); t.col *= (1 - .5 * gl)[..., None]
    elif name == 'peg': r = np.hypot(gx - .5, gy - .5); a = ss(.30, .36, r); t.col = mix(np.ones((h, w, 3), F32) * C(.34, .27, .215), C(.27, .21, .17), a); t.col *= (1 - .5 * np.exp(-((r - .35) / .05) ** 2))[..., None]; t.ht = .5 * (1 - a); t.mask[:] = 1
    elif name == 'dark': t.col[:] = .03; t.rough[:] = .05
    elif name == 'char':                                       # charred timber: blocky crackle, grey ash on the edges
        a, b, i = cells_noise(h, w, 11, 740); e = ss(.6, 3.2, b - a); g = noise(h, w, 30, 741, ax=.1); v = .045 + .03 * e + .012 * g; t.col = np.stack([v, v * .97, v * .94], -1).astype(F32); ash = ss(1.1, 2.0, noise(h, w, 40, 742) + .6 * e); t.col = mix(t.col, C(.36, .35, .33), ash * .45); t.ht = (.5 * e + .05 * g).astype(F32); t.rough[:] = .72
    elif name == 'soot':                                       # flame marks over a window: fades out to plain render on every side
        fl = noise(h, w, 90, 750, ax=1, ay=.35, beta=1.8); c = np.abs(gx - .5) * 2; top = 1 - gy; s = np.clip(1.25 - top * (1.05 + .25 * fl) - c ** 2 * (1.15 - .35 * top) + .10 * fl, 0, 1); s *= ss(0, .16, gx) * ss(0, .16, 1 - gx) * ss(0, .12, gy); s = ss(.02, .95, s); v = .925 + .012 * noise(h, w, 60, 751); t.col = np.stack([v, v * .985, v * .955], -1).astype(F32); t.col = mix(t.col, C(.055, .05, .047), s * .93); t.mask = (1 - s).astype(F32); t.rough[:] = .9; t.ht = (.05 * noise(h, w, 20, 752)).astype(F32)
    elif name == 'garage':
        boards_cell(t, 760, False, 12, (.85, .85, .85), (.95, .95, .95)); t.mask[:] = 1; b = (np.abs(gy - .15) < .035) | (np.abs(gy - .85) < .035); t.col[b] = .9; t.ht[b] = 1.4; q = (np.abs(gx - .5) < .004); t.col[q] *= .2
    elif name == 'picture':                                    # a small landscape in a dark frame
        n = noise(h, w, 60, 790); hz = .55 + .06 * np.sin(gx * 7 + 1) + .03 * n; sky = mix(np.ones((h, w, 3), F32) * C(.66, .70, .68), C(.80, .74, .60), np.clip(gy / .55, 0, 1)); land = mix(np.ones((h, w, 3), F32) * C(.34, .38, .22), C(.24, .22, .13), np.clip(gy * 1.2 - .5 + .2 * n, 0, 1)); t.col = np.where((gy < hz)[..., None], sky, land).astype(F32); e = np.minimum(np.minimum(gx, 1 - gx) * w, np.minimum(gy, 1 - gy) * h); t.col = np.where((e < 11)[..., None], np.ones((h, w, 3), F32) * C(.25, .17, .10) * (.8 + .4 * ss(2, 9, e))[..., None], t.col).astype(F32); t.ht = (1.0 * (e < 11)).astype(F32); t.rough[:] = .5; t.glow = t.col * .14
    elif name == 'poster':
        t.col[:] = C(.83, .80, .70); t.col *= (1 + .03 * noise(h, w, 40, 780))[..., None]; e = np.minimum(np.minimum(gx, 1 - gx) * w, np.minimum(gy, 1 - gy) * h); t.col = mix(t.col, C(.45, .14, .11), ((e > 9) & (e < 14)).astype(F32)); t.rough[:] = .9; text([('MARKT', .5, .2, 48, 4), ('im', .5, .36, 26, 1), ('OKTOBER', .5, .5, 40, 1), ('Obst  Salz  Korb', .5, .7, 24, 0)], (.13, .11, .10))
    elif name == 'lamp': t.col[:] = C(1, .80, .48) * .95; t.glow = np.ones((h, w, 3), F32) * C(1, .72, .36) * 1.6
    return t


def build(only=None):
    d = os.path.join(OUT, 'textures'); os.makedirs(d, exist_ok=True); U8 = lambda x: (np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)
    for at in 'ab':
        A = dict(color=np.full((N, N, 3), 128, np.uint8), normal=np.full((N, N, 3), (128, 128, 255), np.uint8), rough=np.full((N, N), 200, np.uint8), metal=np.zeros((N, N), np.uint8), ao=np.full((N, N), 255, np.uint8), mask=np.zeros((N, N), np.uint8), glow=np.zeros((N, N, 3), np.uint8)); names = [n for n in list(STRIPS) + list(CELLS) if (STRIPS.get(n) or CELLS.get(n))[0] == at]
        if only and not set(only) & set(names): continue
        if only:
            for k in A: p = os.path.join(d, 'cf_house_%s_%s.png' % (at, k)); A[k] = np.array(Image.open(p).resize((N, N), Image.NEAREST) if k == 'glow' else Image.open(p))
        for n in names:
            if only and n not in only: continue
            if n in STRIPS: _, y, h, pu, pv = STRIPS[n]; x, w = 0, N; t = paint_strips(n, Tile(h, w, pu, pv, PAD)).finish(True)
            else: _, x, y, w, h = CELLS[n]; s = 11.6 if n.startswith('win') or n == 'shutter' else 9.0; t = paint_cell(n, Tile(h, w, s, s, 0)).finish(False)
            sl = np.s_[y:y + h, x:x + w]; A['color'][sl] = U8(t.col); A['normal'][sl] = U8(t.nrm * .5 + .5); A['rough'][sl] = U8(t.rough); A['metal'][sl] = U8(t.metal); A['ao'][sl] = U8(t.ao); A['mask'][sl] = U8(t.mask); A['glow'][sl] = U8(t.glow)
        for k, v in A.items():
            im = Image.fromarray(v); im = im.resize((1024, 1024), Image.BOX) if k == 'glow' else im; im.save(os.path.join(d, 'cf_house_%s_%s.png' % (at, k)), compress_level=1)


if __name__ == '__main__':
    import time; t = time.time(); build(sys.argv[1:] or None); print('textures: %.0f s' % (time.time() - t))
