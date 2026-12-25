"""Our own tiling materials of the village: rice-straw thatch, its ragged fringe (cut-out), twill-woven bamboo matting, split-bamboo
slats. Generated once, shared by every hut (tv_kit.tile). They replace the CS2 stock textures the old huts used.
AI-generated (Claude) for skink52, 22 Dec 2026. Not seen in game."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
import tv_kit as K
from mv_tiles import tnoise, ss

STRAW = np.array([[0.51, 0.445, 0.31], [0.455, 0.41, 0.31], [0.575, 0.50, 0.345], [0.40, 0.37, 0.295], [0.51, 0.48, 0.395], [0.325, 0.28, 0.205]])


def strands(w, h, n, L, spread, seed, wd=(2, 4), y0=None, wrap_y=True):
    """straws painted back to front, running down the picture: -> (colour, height, coverage, how deep 0..1). wraps in x (and y)"""
    r = np.random.RandomState(seed); col = Image.new('RGB', (w, h)); z = Image.new('L', (w, h), 0); m = Image.new('L', (w, h), 0); D = [ImageDraw.Draw(i) for i in (col, z, m)]
    for i in range(n):
        t = i / n; x = r.uniform(0, w); y = r.uniform(0, h) if y0 is None else y0(r); l = r.uniform(*L); a = np.radians(r.normal(0, spread)); c = STRAW[r.randint(6)] * r.uniform(0.78, 1.18) * (0.55 + 0.45 * t); q = r.randint(wd[0], wd[1] + 1)
        b = l * 0.12 * r.uniform(-1, 1); p = [(x, y), (x + np.sin(a) * l * .5 + b, y + np.cos(a) * l * .5), (x + np.sin(a) * l, y + np.cos(a) * l)]
        for ox in (-w, 0, w):
            for oy in (-h, 0, h) if wrap_y else (0,):
                g = [(u + ox, v + oy) for u, v in p]
                if max(v for _, v in g) < 0 or min(v for _, v in g) > h or max(u for u, _ in g) < -4 or min(u for u, _ in g) > w + 4: continue
                D[0].line(g, tuple(int(255 * min(1, k)) for k in c), q); D[1].line(g, int(60 + 195 * t), q); D[2].line(g, 255, q)
    return np.asarray(col, np.float32) / 255, np.asarray(z, np.float32) / 255, np.asarray(m, np.float32) / 255


def thatch(res=1024):
    c, z, m = strands(res, res, 15000, (90, 260), 5.0, 5); big = tnoise(res, 3, 3, 5, 6); mid = tnoise(res, 14, 5, 4, 7); c = np.where(m[..., None] > 0, c, 0.10)
    c = c * (0.94 + 0.09 * big[..., None]) * (0.96 + 0.07 * mid[..., None]); wet = ss(0.5, 1.7, big + 0.5 * mid)[..., None]; c = c * (1 - 0.32 * wet) + np.array([0.20, 0.21, 0.10]) * 0.14 * wet
    sh = ndimage.gaussian_filter(z, 5, mode='wrap'); ao = np.clip(1 - 1.5 * np.clip(sh - z, 0, 1), 0.3, 1); f = ndimage.gaussian_filter(z, 0.6, mode='wrap')
    return dict(color=np.clip(c * (0.55 + 0.45 * ao)[..., None], 0, 1), rough=np.clip(0.88 - 0.1 * wet[..., 0], 0, 1), height=0.55 * f + 0.18 * mid * 0.5, ao=ao, d=res / 64.0, strength=0.8)


def fringe(w=1024, h=256):
    """96 x 24 u: straw ends hanging from the top edge, thinning out to loose stalks"""
    c, z, m = strands(w, h, 2600, (0.42 * h, 0.98 * h), 5.0, 9, wd=(2, 4), y0=lambda r: r.uniform(-0.35 * h, 0.02 * h), wrap_y=False)
    m[:int(0.12 * h)] = 1; g = np.linspace(1, 0.72, h)[:, None]; bg = ndimage.gaussian_filter(np.where(m[..., None] > 0, c, 0), (6, 6, 0), mode='wrap') / np.maximum(ndimage.gaussian_filter((m > 0).astype(np.float32), 6, mode='wrap'), 0.05)[..., None]
    c = np.where((m > 0)[..., None], c, bg); sh = ndimage.gaussian_filter(z, 4, mode='wrap'); ao = np.clip(1 - 1.3 * np.clip(sh - z, 0, 1), 0.35, 1)
    return dict(color=np.clip(c * g[..., None] * (0.6 + 0.4 * ao)[..., None], 0, 1), rough=np.full((h, w), 0.9), height=0.5 * z, ao=ao, alpha=(m > 0).astype(np.float32), d=w / 96.0, strength=0.7)


def weave(res=1024, S=40.0, n=20):
    """2/2 twill of split bamboo, strips 2 u wide; every strip its own piece: colour, bow, gaps; smoke- and rain-stained"""
    r = np.random.RandomState(12); y, x = np.mgrid[0:res, 0:res] / res * n; i, j = np.floor(x).astype(int), np.floor(y).astype(int); u, v = x - i - .5, y - j - .5; over = ((i + j) % 4) < 2
    tw, tf = r.uniform(0.72, 1.12, n), r.uniform(0.72, 1.12, n); hw, hf = r.uniform(0.40, 0.475, n), r.uniform(0.40, 0.475, n); fa, fb = tnoise(res, 200, 3, 3, 13), tnoise(res, 3, 200, 3, 14)
    ph = ((i + j) % 4 - 0.5) / 1.0; arch = 0.30 * np.cos(np.pi * np.where(over, v + ((i + j) % 4) - 0.5, 0) / 2.0); arcf = 0.30 * np.cos(np.pi * np.where(~over, u + ((i + j) % 4 - 2) - 0.5, 0) / 2.0); del ph
    mw, mf = np.abs(u) < hw[i % n], np.abs(v) < hf[j % n]; zw = np.where(mw, 0.40 + np.where(over, arch, -0.32) + 0.10 * (1 - (u / 0.45) ** 2), 0); zf = np.where(mf, 0.40 + np.where(over, -0.32, arcf) + 0.10 * (1 - (v / 0.45) ** 2), 0)
    z = np.maximum(zw, zf); w = zw >= zf; base = np.array([0.62, 0.52, 0.33]); t = np.where(w, tw[i % n], tf[j % n]); fib = np.where(w, fa, fb); c = base * (t * (0.95 + 0.055 * fib))[..., None]
    nod = np.where(w, np.abs(((y + 7.3 * (i % n)) % 9.0) - 4.5), np.abs(((x + 5.1 * (j % n)) % 9.0) - 4.5)); nd = np.exp(-(nod / 0.07) ** 2); c = c * (1 - 0.25 * nd)[..., None]; big, mid = tnoise(res, 2, 2, 5, 15), tnoise(res, 24, 2, 4, 16)
    c = c * (1 - 0.20 * ss(0.2, 1.6, big))[..., None]; c = c * (1 - 0.16 * ss(0.4, 1.8, mid))[..., None]; hole = z <= 0; c = np.where(hole[..., None], np.array([0.07, 0.055, 0.04]), c); b = ndimage.gaussian_filter(z, 6, mode='wrap'); ao = np.clip(1 - 1.4 * np.clip(b - z, 0, 1), 0.2, 1)
    return dict(color=np.clip(c * (0.45 + 0.55 * ao)[..., None], 0, 1), rough=np.clip(0.70 + 0.08 * fib + 0.1 * ss(0, 1, big), 0, 1), height=0.75 * ndimage.gaussian_filter(z, 0.8, mode='wrap') + 0.015 * fib + 0.06 * nd, ao=ao, d=res / S, strength=0.9)


def slats(res=512, S=32.0, n=16):
    """split-bamboo floor: slats 2 u wide along u, worn bright on their crowns, dirt between them"""
    r = np.random.RandomState(22); y, x = np.mgrid[0:res, 0:res] / res; j = np.floor(y * n).astype(int); v = y * n - j - .5; t = r.uniform(0.7, 1.1, n)[j % n]; o = r.uniform(0, 1, n)[j % n]; fib = tnoise(res, 2, 220, 3, 23); big = tnoise(res, 3, 3, 4, 24)
    nd = np.exp(-((((x + o) % 0.5) - 0.25) / 0.012) ** 2); m = np.abs(v) < 0.46; z = np.where(m, 0.5 + 0.35 * np.sqrt(np.clip(1 - (v / 0.5) ** 2, 0, 1)) + 0.12 * nd, 0); c = np.array([0.57, 0.475, 0.305]) * (t * (0.95 + 0.06 * fib) * (1 - 0.3 * nd))[..., None]
    c = c * (1 - 0.22 * ss(0, 1.6, big))[..., None]; c = np.where(m[..., None], c, 0.06); ao = np.clip(0.35 + 0.9 * (z - 0.35), 0.2, 1); return dict(color=np.clip(c * (0.5 + 0.5 * ao)[..., None], 0, 1), rough=np.clip(0.62 + 0.08 * fib + 0.1 * ss(0, 1.5, big), 0, 1), height=0.7 * z + 0.02 * fib, ao=ao, d=res / S, strength=0.9)


K.tile('tv_thatch', thatch); K.tile('tv_fringe', fringe, alpha=True, backfaces=True); K.tile('tv_weave', weave); K.tile('tv_slats', slats)

if __name__ == '__main__':
    import sys
    r = []
    for f in (thatch, fringe, weave, slats):
        o = f(); c = o['color'].copy()
        if 'alpha' in o: c[o['alpha'] < .5] = (0.2, 0.3, 0.5)
        im = np.zeros((512, 512, 3), np.uint8); q = (c[:512, :512] * 255).astype(np.uint8); im[:q.shape[0], :q.shape[1]] = q; r.append(im)
    Image.fromarray(np.hstack(r)).save(sys.argv[1])
