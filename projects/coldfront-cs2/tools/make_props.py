"""make_props.py: the outside props of mg_coldfront (bales, bags, logs, sleepers, tarpaulins, hedgehogs, booths, tractor, stones ...), geometry and pictures by code.

  python tools/make_props.py all                 sheets, models, materials -> <out>/addon (addon form), <out>/props.json (sizes, triangles), a check
  python tools/make_props.py sheets|models|check|draw [names]      one step; draw -> <notes>/new_<name>.jpg on the processor
Three shared picture sheets of 2048 (wood, soft, hard) painted in 2D, with colour, normal, roughness, occlusion and height; every model takes its parts from them, so 25 models share
one memory bill. Snow lies on what looks up: csgo_environment_blend by facing direction, keys as in Valve's corbel_1_snow_blend_1.vmat and tarp_snow_blend_1.vmat (de_cbble); its second layer is the
map's own snow (own/ground cf_salt). Near mesh under 6,000 triangles, two distance meshes made by the same code with fewer sides. The models' x = along the slot, y = across, z = up from the ground.
Grain and bark come from stock CS2 pictures decoded with Source2Viewer into <ref>, read only here, never into the repo. AI-generated (Claude) for skink52. Checked offline."""
import json, math, os, sys
for _k in ('OMP_NUM_THREADS', 'NUMBA_NUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ.setdefault(_k, '2')
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(os.path.dirname(ROOT)); sys.path[:0] = [REPO + '/create']
OUT = os.environ.get('COLDFRONT_PROPS', 'F:/CS2Offload/coldfront_partb_20261228/outside'); ADD = OUT + '/addon'; REF = OUT + '/ref'; NOTES = 'D:/work/warfare3/look2/outside'; GSRC = 'D:/work/warfare3/own/ground/src/stock'
GROUND = 'D:/work/warfare3/own/ground/out/'; REL = 'models/coldfront/out'; N = 2048
PPU = 15.0                                                  # pixels a unit the sheets are drawn for


# ================================================================ painting
def rng(k): return np.random.default_rng(k)


def noise(h, w, cell, seed, oct=4, gain=.5, stretch=1.0):
    """0..1, repeats both ways; cell = size of the largest blobs in px, stretch > 1 draws them out along the width"""
    out = np.zeros((h, w), 'f4'); a = 1.0; tot = 0
    for k in range(oct):
        gy, gx = max(2, round(h / max(2, cell / 2 ** k))), max(2, round(w / max(2, cell * stretch / 2 ** k)))
        if gy > h or gx > w: break
        g = rng(seed * 31 + k).random((gy, gx)).astype('f4'); y, x = np.meshgrid((np.arange(h) + .5) * gy / h - .5, (np.arange(w) + .5) * gx / w - .5, indexing='ij')
        out += a * nd.map_coordinates(g, [y, x], order=1 if k else 3, mode='grid-wrap', output='f4'); tot += a; a *= gain
    out /= tot; lo, hi = np.percentile(out[::7, ::7], (1, 99)); return np.clip((out - lo) / (hi - lo + 1e-6), 0, 1)


def stock(name, base=REF, crop=None, rot=False, size=None):
    import glob
    r = [p for p in glob.glob(base + '/**/' + name, recursive=True)]
    if not r: raise SystemExit('make_props: no picture %s under %s (decode it again with Source2Viewer-CLI)' % (name, base))
    im = Image.open(r[0]).convert('RGB')
    if rot: im = im.transpose(Image.ROTATE_90)
    if crop: im = im.crop(crop)
    if size: im = im.resize(size, Image.LANCZOS)
    return np.asarray(im, 'f4') / 255


def wrap_u(a, m=96):
    """makes a picture repeat along its width: the last m columns fade into what lies before the first"""
    w = a.shape[1] - m; t = np.linspace(0, 1, m, dtype='f4')[None, :, None] if a.ndim == 3 else np.linspace(0, 1, m, dtype='f4')[None]; b = a[:, :w].copy(); b[:, :m] = a[:, w:] * (1 - t) + a[:, :m] * t; return b


def lum(c): return c @ np.array((.3, .59, .11), 'f4')


def level(c, mean, con=1.0):
    """picture moved to a mean colour (hex), its own contrast kept or scaled"""
    m = np.array([int(mean[i:i + 2], 16) / 255 for i in (0, 2, 4)], 'f4'); return np.clip(m * (1 + (c / np.maximum(c.mean((0, 1)), 1e-3) - 1) * con), 0, 1)


def rgb(x): return np.array([int(x[i:i + 2], 16) / 255 for i in (0, 2, 4)], 'f4')


def mix(a, b, t): t = t[..., None] if np.ndim(t) == 2 and np.ndim(a) == 3 else t; return a * (1 - t) + b * t


def step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


class Sheet:
    """one 2048 picture set; put() pastes a chart and keeps its place in CH: name -> (sheet, x0, y0, w, h) in px, the inner part without the gutter"""
    CH = {}

    def __init__(self, name, base='5a5650'):
        self.name = name; self.c = np.empty((N, N, 3), 'u1'); self.c[:] = (rgb(base) * 255).astype('u1'); self.n = np.empty((N, N, 3), 'u1'); self.n[:] = (128, 128, 255)
        self.r = np.full((N, N), 200, 'u1'); self.a = np.full((N, N), 255, 'u1'); self.h = np.full((N, N), 128, 'u1'); self.t = np.zeros((N, N), 'u1'); self.m = np.zeros((N, N), 'u1')

    def put(self, name, x, y, col, hgt, rough=.85, ao=None, tint=0.0, metal=0.0, bump=1.0, tile=False, g=3):
        """hgt in px of depth; tile: repeats along the width, so the normals wrap and there is no gutter at the sides"""
        h, w = hgt.shape; Sheet.CH[name] = (self.name, x + (0 if tile else g), y + g, w - (0 if tile else 2 * g), h - 2 * g); s = np.s_[y:y + h, x:x + w]
        mode = 'wrap' if tile else 'nearest'; q = hgt * bump; dx = nd.sobel(q, 1, mode=mode) / 8; dy = nd.sobel(q, 0, mode='nearest') / 8; k = 1 / np.sqrt(dx * dx + dy * dy + 1)
        self.n[s] = np.clip((np.stack([-dx * k, dy * k, k], -1) * .5 + .5) * 255 + .5, 0, 255); low = nd.gaussian_filter(hgt, 7, mode=mode); cav = np.clip(1 - np.maximum(0, low - hgt) * .13, .35, 1)
        if ao is not None: cav = cav * ao
        lo, hi = np.percentile(hgt, (1, 99)); self.c[s] = np.clip(col, 0, 1) * 255; self.r[s] = np.clip(rough, 0, 1) * 255 if np.ndim(rough) else int(rough * 255); self.a[s] = cav * 255
        self.h[s] = np.clip((hgt - lo) / (hi - lo + 1e-6), 0, 1) * 255; self.t[s] = np.asarray(tint) * 255 if np.ndim(tint) else int(tint * 255); self.m[s] = np.asarray(metal) * 255 if np.ndim(metal) else int(metal * 255)

    def save(self):
        d = ADD + '/' + REL + '/tex'; os.makedirs(d, exist_ok=True)
        for k, v in dict(color=self.c, normal=self.n, rough=self.r, ao=self.a, height=self.h, tint=self.t, metal=self.m).items():
            im = Image.fromarray(v); im = im.resize((N // 2, N // 2), Image.BOX) if k in ('ao', 'height', 'tint', 'metal') else im; im.save('%s/cf_out_%s_%s.png' % (d, self.name, k))


# ---------------------------------------------------------------- wood
def board(i, w, h, mean, con=1.0, src=1, dark=0.0):
    """one board out of the stock plank pictures, its edges worn round and a crack or two: colour, height"""
    n = {1: 'wood_planks_1_color*Layer1Color.png', 2: 'wood_planks_2_color*Layer1Color.png', 4: 'wood_planks_4_color*Layer1Color.png'}[src]; r = rng(100 + i + src * 1000)
    g = stock(n, GSRC, rot=True); L = lum(g); prof = L.mean(1); e = [k for k in range(2, 1022) if prof[k] < prof[max(0, k - 14):k + 15].min() + 1e-6]; e = [a for a in e if prof[a] < prof.mean() * .93]      # the dark seams between boards
    gaps = [(a, b) for a, b in zip(e, e[1:]) if b - a > 40] or [(0, 64)]; a, b = gaps[i % len(gaps)]; q = g[a + 4:b - 4]; f = int(r.integers(0, 1024)); q = np.concatenate([q[:, f:], q[:, :f]], 1)
    im = Image.fromarray((np.concatenate([q, q[:, :64]], 1) * 255).astype('u1')).resize((w + 128, h), Image.LANCZOS); q = wrap_u(np.asarray(im, 'f4') / 255, 128); q = level(q, mean, con * 1.25)
    y = np.linspace(-1, 1, h, dtype='f4')[:, None]; wob = noise(8, w, 200, i + 7)[:1] * .07; edge = np.clip((1 - np.abs(y) - wob) * h / 2 / 5, 0, 1); fine = noise(h, w, 9, i + 40, 3, .6, 14.0)
    H = (lum(q) / lum(q).mean() - 1) * 7 + 5.5 * np.sqrt(edge) + fine * 1.6; crack = noise(h, w, 9, i + 90, 2, .5, 40.0); cr = step(.95, 1, crack) * step(.45, .6, noise(h, w, 60, i + 95, 2, .5, 5.0)); H -= cr * 4
    q = q * (1 - .5 * cr[..., None]) * (.72 + .28 * edge[..., None]) * (.86 + .28 * fine[..., None]); q = mix(q, q * np.array((1.18, 1.14, 1.06), 'f4'), (1 - edge) * .5 * (noise(h, w, 60, i + 5) > .45)); return q * (1 - dark * noise(h, w, 260, i + 3)[..., None]), H


def nails(q, H, xs, ys, r=2.6):
    h, w = H.shape; Y, X = np.mgrid[0:h, 0:w]
    for x in xs:
        for y in ys:
            d = np.hypot(X - x, Y - y); m = np.clip(r + .8 - d, 0, 1); run = np.clip(1 - np.abs(X - x) / 3.0, 0, 1) * np.clip((Y - y) / 5, 0, 1) * np.clip(1 - (Y - y) / 34, 0, 1); q[:] = mix(mix(q, q * rgb('8a5030') * 1.35, run * .55), np.broadcast_to(rgb('3a2a22'), q.shape), m); H += m * 1.6


def rings(s, seed, pale, dark, split=.6, bark=True, cx=0.0, freq=0, soft=.42, old=.0, thick=.1, pith=.1):
    """cut end of a log: year rings of uneven width, saw marks, cracks from the heart, bark all round. old = grey, weathered, cracked"""
    r = rng(seed); Y, X = np.mgrid[0:s, 0:s].astype('f4'); x, y = (X - s / 2) / (s / 2), (Y - s / 2) / (s / 2); px, py = x - cx - r.uniform(-pith, pith), y - r.uniform(-pith, pith); a = np.arctan2(py, px); d = np.hypot(px, py)
    w = noise(s, s, s / 3, seed + 1) * .1; f = d + w; f = f + .035 * np.sin(f * 9 + r.uniform(0, 6)); ring = .5 + .5 * np.sin(f * (freq or r.uniform(52, 66)) + np.sin(a * 3) * .7); saw = noise(s, s, 14, seed + 2, 2, .5, 9.0); grey = noise(s, s, s / 2.2, seed + 3)
    q = mix(np.broadcast_to(rgb(pale), (s, s, 3)), np.broadcast_to(rgb(dark), (s, s, 3)), np.clip(ring * soft + (saw - .5) * .3 + step(.35, .95, grey) * .55, 0, 1)); q = q * (1.12 - .3 * step(.0, .45, .45 - d))[..., None]; H = ring * 1.2 + saw * 1.6
    for k in range(3 + int(5 * old)):
        t = r.uniform(-3.1, 3.1); da = np.abs(np.angle(np.exp(1j * (a - t - .12 * np.sin(d * 9 + k))))) * d; wd = (.035 if not k else r.uniform(.010, .024)) * split * np.clip(.35 + d * .8 if old else 1.1 - d, 0, 1); c = np.clip(1 - da / np.maximum(wd, 1e-4), 0, 1) * (d > (.03 if k < 2 else r.uniform(.15, .5))); q = q * (1 - .8 * c[..., None]); H -= 8 * c
    if old: st = step(.35, .8, noise(s, s, 50, seed + 6, 4)); q = mix(q, np.repeat(lum(q)[..., None], 3, 2) * rgb('f4f2ee') * 1.05, old * (.55 + .45 * st)); q = q * (1 - .35 * old * step(.55, .9, noise(s, s, 34, seed + 7, 4)))[..., None]
    R = np.hypot(x, y) + noise(s, s, 24, seed + 9) * .045
    if bark: e = 1 - thick; b = step(e - .012, e + .014, R); q = mix(q, np.broadcast_to(rgb('3d3128'), q.shape) * (.55 + .9 * noise(s, s, 8, seed + 5))[..., None], b); q = q * (1 - .5 * np.clip(1 - np.abs(R - e + .012) / .022, 0, 1))[..., None]; H += b * 2.5 - 3 * np.clip(1 - np.abs(R - e) / .02, 0, 1)
    return q, H


ENDS = (dict(pale='d2ae74', dark='a9763f', freq=44, soft=.5, thick=.085, pith=.12), dict(pale='a09a8e', dark='6b645a', old=.9, split=1.1, thick=.05, pith=.2), dict(pale='c9a066', dark='7c4f2e', freq=70, soft=.38, thick=.13, pith=.06), dict(pale='8b8172', dark='4f463b', old=.6, split=.9, thick=.09, freq=58),
        dict(pale='dcc08c', dark='bb8a50', freq=33, soft=.62, split=.35, thick=.11, pith=.24), dict(pale='b58a5c', dark='74492c', freq=86, soft=.5, split=.8, thick=.07, pith=.3), dict(pale='b3a48c', dark='857460', old=.45, split=1.3, freq=50, thick=.10, pith=.15))          # fresh, old and grey, red heart, weathered, wide rings, crooked, cracked


def end_of(r): return 'end%d' % r.choice(7, p=(.20, .13, .17, .08, .17, .13, .12))


def sheet_wood():
    S = Sheet('wood'); y = 0
    b = np.concatenate([stock('foliage_bark_pine_01_color*_Color.png', rot=True), ], 1); im = lambda a, s: np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype('u1')).resize(s, Image.LANCZOS), 'f4') / 255
    b = im(b[:512], (N + 128, 512)); b = wrap_u(b, 128); g = lum(b); moss = np.clip((b[..., 1] - b[..., 0]) * 9, 0, 1); b = mix(np.repeat(g[..., None], 3, 2), b, .45); q = mix(level(b, '61554a', 1.5), level(b, '6d6e62', 1.1), moss * .5)     # lying logs: grey lichen instead of the bright moss
    fl = noise(512, N, 70, 3, 4, .55, 3.2); crk = np.abs(noise(512, N, 24, 5, 2, .5, 5.0) - .5) * 2; ck = 1 - step(.0, .16, crk) * 1.0; ck *= step(.3, .6, noise(512, N, 90, 6, 3, .5, 2.0)); H = (g / g.mean() - 1) * 7 + fl * 7 - ck * 7; q = q * (1 - .5 * ck)[..., None] * (.74 + .5 * fl)[..., None]
    S.put('bark', 0, 0, q, H, .93, tile=True); y = 512
    for i, (m, s) in enumerate((('8b857a', 1), ('77716a', 1), ('83786a', 4), ('6b655e', 2))): q, H = board(i, N, 96, m, 1.2, s, .25); nails(q, H, range(40, N, 512), (26, 70)); S.put('board%d' % i, 0, y, q, H, .88, tile=True); y += 96
    for i in range(2):                                      # painted boards: white, the model's colour goes on the paint only
        q, H = board(i + 7, N, 96, '7d7568', 1.1, 4); p = step(.34, .42, noise(96, N, 90, 60 + i, 5, .62, 2.4)) * step(0, .12, 1 - np.abs(np.linspace(-1, 1, 96))[:, None]); q = mix(q, np.broadcast_to(rgb('dcdad2'), q.shape) * (.84 + .2 * noise(96, N, 40, 62 + i, 3, .5, 9.0))[..., None], p)
        nails(q, H, range(40, N, 512), (26, 70)); S.put('paint%d' % i, 0, y, q, H + p * 1.4, .8 - .18 * p, tint=p, tile=True); y += 96
    for i in range(3):                                      # sleepers, beams: tarred, deep cracks along
        q, H = board(i + 11, N, 160, ('57493d', '4c423a', '62564a')[i], 1.35, (2, 1, 2)[i], .3); c = np.abs(noise(160, N, 44, 200 + i, 3, .45, 16.0) - .5) * 2; c = (1 - step(.0, .05, c)) * step(.4, .7, noise(160, N, 110, 210 + i, 2, .5, 3.0)); q *= (1 - .7 * c)[..., None]; H -= c * 9; pale = step(.62, .9, noise(160, N, 120, 230 + i, 4, .55, 3.0)); q = mix(q, level(q, '7d7466', 1.2), pale * .6)
        S.put('beam%d' % i, 0, y, q, H, .9, tile=True); y += 160
    for i in range(5): q, H = rings(256, 300 + i, **ENDS[i]); S.put('end%d' % i, i * 256, y, q, H, .9)
    for i in range(2): q, H = rings(256, 320 + i, '6b5c4c', '41362d', 1.0, False, (-.9, .8)[i]); e = np.minimum.outer(1 - np.abs(np.linspace(-1, 1, 256)), 1 - np.abs(np.linspace(-1, 1, 256))); q = q * (.62 + .38 * np.clip(np.minimum(e, e.T) * 9, 0, 1))[..., None]; S.put('bend%d' % i, 1280 + i * 256, y, q, H, .92)
    q, H = rings(256, 330, 'a08c70', '6c5c4a', .5, False, 1.4); S.put('plankend', 1792, y, q, H, .92); y += 256
    for i in (5, 6): q, H = rings(256, 300 + i, **ENDS[i]); S.put('end%d' % i, 1536 + (i - 5) * 256, y, nd.zoom(q, (224 / 256, 1, 1), order=1), nd.zoom(H, (224 / 256, 1), order=1), .9)
    for i in range(3):                                      # split firewood: pale torn grain
        g = noise(224, 512, 9, 400 + i, 3, .7, 20.0) * .6 + .4 * noise(224, 512, 30, 420 + i, 3, .6, 7.0); t = noise(224, 512, 150, 410 + i); q = mix(np.broadcast_to(rgb(('b48f60', 'a88a62', '9c8468', 'b8946a')[i]), (224, 512, 3)), np.broadcast_to(rgb('6e5238'), (224, 512, 3)), np.clip(g * 1.05 + t * .3 - .3, 0, 1)); S.put('split%d' % i, i * 512, y, q, g * 9 + t * 5, .9)
    assert y + 224 == N, y; return S


# ---------------------------------------------------------------- straw, sheets, bags
def straws(w, h, seed, n, ang=0.0, spread=.5, length=(40, 130), flakes=0, cut=False, base='6b5128', bundle=0):
    """drawn straw by straw: colour and height. flakes = the pressed slabs of a bale, in px; cut = the sawn side, stalk ends pointing out"""
    r = rng(seed); im = Image.new('RGB', (w, h), tuple(int(v * 255) for v in rgb(base))); H = Image.new('L', (w, h), 20); d, e = ImageDraw.Draw(im), ImageDraw.Draw(H); cols = [rgb(c) for c in ('c9ab68', 'b8965a', 'd8bf82', 'a27f45', '8d6c3a', 'e0cc98', 'b39a68')]
    for k in range(n):
        t = k / n; x, y = r.uniform(0, w), r.uniform(0, h); a = ang + r.normal(0, spread)
        if bundle:                                          # loose hay: short handfuls, each its own way
            if k % bundle == 0: B = (x, y, r.uniform(0, math.pi), r.uniform(9, 22))
            x, y, a = B[0] + r.normal(0, B[3]), (B[1] + r.normal(0, B[3])) % h, B[2] + r.normal(0, .22)
        l = r.uniform(*length) * (.35 if cut and r.random() < .75 else 1); c = cols[r.integers(len(cols))] * r.uniform(.72, 1.05) * (.42 + .62 * t); u, v = math.cos(a) * l / 2, math.sin(a) * l / 2; wd = int(r.choice((2, 2, 3, 3, 4)))
        for ox in (-w, 0, w):
            if -l < x + ox < w + l: d.line((x + ox - u, y - v, x + ox + u, y + v), tuple(int(min(1, q) * 255) for q in c), wd); e.line((x + ox - u, y - v, x + ox + u, y + v), int(40 + 180 * t + r.uniform(0, 30)), wd)
        if cut and k % 5 == 0: rr = r.uniform(1.6, 2.8); d.ellipse((x - rr, y - rr, x + rr, y + rr), tuple(int(q * 255) for q in np.minimum(1, c * 1.15))); d.ellipse((x - rr * .45, y - rr * .45, x + rr * .45, y + rr * .45), (52, 38, 20)); e.ellipse((x - rr, y - rr, x + rr, y + rr), 230)
    q = np.asarray(im, 'f4') / 255; H = nd.gaussian_filter(np.asarray(H, 'f4') / 255, .6) * 9
    if flakes: X = np.arange(w) + 70 * (noise(h, w, 200, seed + 1, 3, .5, .8) - .5) + 14 * (noise(h, w, 40, seed + 3) - .5); s = np.abs(((X / flakes) % 1) - .5) * 2; s = step(.78, 1, s) * (.25 + .9 * noise(h, w, 130, seed + 4)); q = q * (1 - .17 * s)[..., None]; H = H - s * 6
    return q * (.8 + .32 * noise(h, w, 170, seed + 2))[..., None], H


def string(q, H, y, seed=0, col='b06a32', w=3.4):
    h, W = H.shape; X = np.arange(W); Y = np.arange(h)[:, None]; c = y + 3 * np.sin(X * 2 * math.pi / W * 3 + seed); d = np.abs(Y - c); m = np.clip(w - d, 0, 1); tw = .75 + .35 * np.sin((X + (Y - c) * 2.2) * .9); sink = np.clip(1 - d / 26, 0, 1); q *= (1 - .3 * sink * (1 - m))[..., None]; H -= sink * 7; q[:] = mix(q, rgb(col) * tw[..., None], m); H[:] = mix(H, 6 + 3 * np.sqrt(np.clip(1 - (d / w) ** 2, 0, 1)), m)


def weave(h, w, p, seed):
    """plain weave with threads of p px, some thicker: height 0..1"""
    Y, X = np.mgrid[0:h, 0:w].astype('f4'); X += 5 * (noise(h, w, 80, seed) - .5); Y += 5 * (noise(h, w, 80, seed + 1) - .5); a, b = np.sin(X * math.pi / p), np.sin(Y * math.pi / p); s = np.sign(np.sin(X * math.pi / p / 1) * np.sin(Y * math.pi / p / 1)); th = noise(h, w, p * 2, seed + 2, 1, .5, 12)
    return np.where(s > 0, np.abs(a), np.abs(b)) * (.7 + .5 * th)


def cloth_bag(i, mean, dirty, seam=True, col2=None):
    """skin of a filled bag, 512 x 512: along the bag = width, round its girth = height; ends pinched, wrinkles run in from them"""
    s = 512; Y, X = np.mgrid[0:s, 0:s].astype('f4'); u = X / s * 2 - 1; W = weave(s, s, 3.6, 500 + i); fold = noise(s, s, 44, 510 + i, 4, .62, 2.4); rad = noise(s, s, 26, 520 + i, 3, .5, 9.0); e = step(.45, 1, np.abs(u)); big = noise(s, s, 150, 530 + i)
    H = W * 2.2 + fold * 9 + e * rad * 26 + big * 14; q = np.broadcast_to(rgb(mean), (s, s, 3)) * (.62 + .38 * W + .3 * (fold - .5) + .25 * (big - .5) + e * (rad - .55) * .5)[..., None]
    if col2: b = (np.abs(((Y / s * 2) % 1) - .5) < .19) & (np.abs(u) < .6); t = b & (noise(s, s, 10, 540 + i, 2) > .22); ln = (np.sin(Y / s * 2 * math.pi * 16) > .1) & (np.abs(u) < .55 - .2 * (np.floor(Y / 16) % 3 == 0)); q = mix(q, np.broadcast_to(rgb(col2), q.shape), (t & ln) * .7)
    d = step(.35, .95, noise(s, s, 170, 550 + i, 5, .6)) * dirty; q = mix(q, q * rgb('6c5a48') * 1.25, d)
    if seam: m = np.clip(1 - np.abs(Y - 28 - 4 * np.sin(X * .02)) / 6, 0, 1); q = q * (1 - .35 * m * (np.sin(X * .45) > 0))[..., None]; H += 5 * m
    return q, H


def sheet_soft():
    S = Sheet('soft', '7a6a48')
    for n, x, w, sd, kw in (('strawA', 0, 800, 21, dict(flakes=72, cut=True, spread=1.3)), ('strawB', 800, 800, 22, dict(flakes=78, spread=.42)), ('strawE', 1600, 448, 23, dict(spread=.35))):
        q, H = straws(w, 320, sd, 9000 if w > 500 else 5200, **kw)
        if n != 'strawA': [string(q, H, y, k) for k, y in enumerate((98, 226))]
        S.put(n, x, 0, q, H, .92)
    h, w = 768, N; Y, X = np.mgrid[0:h, 0:w].astype('f4'); v = Y / h                          # tarpaulin: hem and eyelets at the lower edge, folds hang from the load's edge (v .45) down
    hang = noise(h, w, 75, 31, 3, .5, 1.2); drape = nd.gaussian_filter1d(noise(8, w, 90, 32, 3)[3:4].repeat(h, 0), 5, axis=1, mode='wrap'); k = step(.40, 1.0, v); lay = noise(h, w, 260, 33, 4, .5); wob = 6 * noise(h, w, 120, 34, 2); cre = np.maximum(np.clip(1 - np.abs((X + wob) % 256 - 128) / 3.0, 0, 1), np.clip(1 - np.abs((Y + wob) % 192 - 96) / 3.0, 0, 1)) * (.3 + .7 * noise(h, w, 60, 39, 3))
    tw = noise(h, w, 34, 30, 3, .5, 1.3); H = drape * 40 * k + hang * 13 + tw * 7 + lay * 22 + cre * 5 + weave(h, w, 2.6, 35) * .8; q = np.full((h, w, 3), .60, 'f4') * (1 + (lay - .5) * .3 + (hang - .5) * .12 + (tw - .5) * .12 + (drape - .5) * .14 * k + cre * .13)[..., None]
    for x0 in range(256, w, 512): m = np.clip(1 - np.abs(X - x0) / 9, 0, 1) > 0; q[m] *= .93; H += m * 2.0; st = (np.abs(np.abs(X - x0) - 6) < 1.2) & (Y % 9 < 5); q[st] *= .75          # welded seams with a double stitch
    hem = v > .955; q[hem] *= .86; H += hem * 4.0; dirt = step(.55, 1.05, v + (noise(h, w, 80, 36, 4, .6) - .5) * .5); q = mix(q, np.broadcast_to(rgb('5b4e3e'), q.shape), dirt * .42); wear = step(.8, .93, noise(h, w, 34, 37, 4, .65)) * step(.3, .5, noise(h, w, 300, 38)); q = mix(q, np.full_like(q, .74), wear * .3)
    for x0 in range(64, w, 128): d = np.hypot(X - x0, Y - h * .925); ring = np.clip(2.2 - np.abs(d - 8), 0, 1); q = mix(mix(q, np.broadcast_to(rgb('8f8a7c'), q.shape), ring), np.broadcast_to(rgb('1c1a18'), q.shape), np.clip(7 - d, 0, 1)); H += ring * 3; run = np.clip(1 - np.abs(X - x0) / 7, 0, 1) * np.clip((Y - h * .93) / 20, 0, 1); q = mix(q, q * rgb('7a5236') * 1.4, run * .6)
    S.put('tarp', 0, 320, q, H, .62 + .2 * dirt, tint=1 - .55 * dirt, tile=True)
    for i, a in enumerate((('9a8360', .45), ('857152', .7), ('a48f6c', .3), ('c9c8c0', .35, True, '3f5f86'))): q, H = cloth_bag(i, *a); S.put('bag%d' % i, i * 512, 1088, q, H, .95 if i < 3 else .55)
    q, H = straws(1024, 256, 25, 11000, length=(22, 62), bundle=22); S.put('loose', 0, 1600, q, H, .95, tile=True)
    g = noise(256, 1024, 60, 41, 5, .62); p = step(.76, .82, noise(256, 1024, 26, 42, 3)); q = mix(np.broadcast_to(rgb('5a4a3a'), (256, 1024, 3)) * (.6 + .7 * g)[..., None], np.broadcast_to(rgb('8a8174'), (256, 1024, 3)), p * .8); S.put('earth', 1024, 1600, q, g * 10 + p * 5, .95, tile=True)
    Y, X = np.mgrid[0:64, 0:1024].astype('f4'); d = np.abs(Y - 32) / 30; tw = .5 + .5 * np.sin((X + (Y - 32) * 1.5) * 2 * math.pi / 32); q = np.broadcast_to(rgb('a08a62'), (64, 1024, 3)) * (.45 + .6 * tw * np.sqrt(np.clip(1 - d * d, 0, 1)))[..., None]; S.put('rope', 0, 1856, q, tw * 8 + 10 * np.sqrt(np.clip(1 - d * d, 0, 1)), .95, tile=True)
    Y, X = np.mgrid[0:192, 0:1024].astype('f4'); v = np.abs(Y - 96) / 96; lug = ((X / 1024 * 26 + v * 1.4) % 1 < .5) & (v < .93); lug2 = nd.gaussian_filter(lug.astype('f4'), 1.2, mode='wrap'); q = np.broadcast_to(rgb('2c2b2a'), (192, 1024, 3)) * (.75 + .5 * lug2 * noise(192, 1024, 30, 44))[..., None]; mud = (1 - lug2) * step(.35, .8, noise(192, 1024, 70, 45, 4)); q = mix(q, np.broadcast_to(rgb('6b5a47'), q.shape), mud * .8); S.put('tread', 1024, 1856, q, lug2 * 16, .92, tile=True)
    q = np.broadcast_to(rgb('8a8478'), (128, 1024, 3)) * (.7 + .5 * noise(128, 1024, 5, 46, 2, .5, 30.0))[..., None]; S.put('strap', 0, 1920, q, noise(128, 1024, 5, 46, 2, .5, 30.0) * 3, .85, tile=True); return S


# ---------------------------------------------------------------- iron, stone, glass
def scratch(h, w, seed, n):
    r = rng(seed); im = Image.new('L', (w, h), 0); d = ImageDraw.Draw(im)
    for _ in range(n): x, y, a, l = r.uniform(0, w), r.uniform(0, h), r.normal(0, .5) + r.choice((0, 1.4)), r.uniform(6, 60); d.line((x, y, x + math.cos(a) * l, y + math.sin(a) * l), int(r.uniform(90, 255)), 1)
    return np.asarray(im, 'f4') / 255


def rusty(h, w, seed, mean='6a4632'):
    im = stock('rust_trim_01_color*_Color2.png', crop=(0, 0, 2048, 900)); q = np.asarray(Image.fromarray((im * 255).astype('u1')).resize((w, h), Image.LANCZOS), 'f4') / 255; a, b = noise(h, w, 40, seed, 5, .65), noise(h, w, 200, seed + 1, 3); q = level(q, mean, 1.5) * (.6 + .6 * a)[..., None]; q = mix(q, q * rgb('4a4442') * 1.7, step(.5, .9, b) * .7)
    return q, a * 3.2 + step(.6, .7, noise(h, w, 16, seed + 2, 3)) * 1.2


def FontOf(px):
    from PIL import ImageFont; return ImageFont.truetype('C:/Windows/Fonts/timesbd.ttf', px)


STONES = (('sand', 'b09a72', ('JOST', 'BRACKMUND', '1868 - 1931')), ('dark', '3f4042', ('ELLERKRUG', 'HANNES 1902 - 1974', 'LIDDY 1907 - 1981')), ('sand', '9c7159', ('ALMA', 'TARNWITZER', '1874 - 1939')), ('grey', '8f8f8c', ('HOLDERAU', '1899 - 1962')))          # invented names


def grain(kind, h, w, seed, mean, sx=1.0):
    """stone: sandstone in beds with worn pits, or granite of three sorts of grains. Returns colour, height"""
    if kind == 'sand': bed = noise(h, w, 46, seed, 4, .55, 7.0 * sx); g = noise(h, w, 5, seed + 1, 3, .75, sx); big = noise(h, w, 170, seed + 2, 4, .5, sx); pit = step(.88, .97, noise(h, w, 13, seed + 3, 3, .5, sx)); q = np.broadcast_to(rgb(mean), (h, w, 3)) * (.66 + .24 * bed + .22 * g + .16 * big)[..., None]; q = mix(q, np.broadcast_to(rgb('5c5148'), q.shape), step(.6, .95, noise(h, w, 80, seed + 4, 5, .6, sx)) * .55); return q * (1 - .35 * pit)[..., None], g * 1.8 + bed * 3 - pit * 4 + big * 3
    a, b, c = noise(h, w, 4, seed, 2, .6, sx), noise(h, w, 3.4, seed + 1, 2, .6, sx), noise(h, w, 200, seed + 2, 3, .5, sx); d = kind == 'dark'; q = np.broadcast_to(rgb(mean), (h, w, 3)) * (.85 + .2 * c)[..., None]; q = mix(q, np.broadcast_to(rgb('77787a' if d else 'b9b7b0'), q.shape), step(.6, .8, a) * .8); q = mix(q, np.broadcast_to(rgb('1d1e20' if d else '3c3c3e'), q.shape), step(.66, .84, b) * .85); q = mix(q, np.broadcast_to(rgb('6a5a54' if d else 'a28f84'), q.shape), step(.78, .9, noise(h, w, 5, seed + 3, 2, .6, sx)) * .5); return q, (a - b) * (.4 if d else 1.6)


def carved(i):
    """face of a gravestone, 512 along its height x 256: frame, sign and letters cut in, moss from the foot and on the shaded side; lies on its side in the sheet (foot = left)"""
    kind, mean, T = STONES[i]; W, H = 256, 512; q, h = grain(kind, H, W, 700 + 10 * i, mean, 1.2); im = Image.new('L', (W * 3, H * 3), 0); d = ImageDraw.Draw(im)
    if i == 0: d.arc((60, 60, 708, 700), 180, 360, 255, 12); d.line((66, 380, 66, 1300), 255, 12); d.line((702, 380, 702, 1300), 255, 12); d.line((384, 170, 384, 420), 255, 30); d.line((300, 250, 468, 250), 255, 30)
    if i == 1: d.line((70, 560, 698, 560), 255, 8); d.line((70, 1190, 698, 1190), 255, 8); [d.line((384, 480, 384 + 130 * math.cos(a), 470 - 130 * math.sin(a)), 255, 12) for a in np.linspace(.35, 2.8, 5)]          # ears of corn
    if i == 2: d.ellipse((264, 210, 504, 450), None, 255, 14); [d.ellipse((384 + 62 * math.cos(a) - 36, 330 + 62 * math.sin(a) - 36, 384 + 62 * math.cos(a) + 36, 330 + 62 * math.sin(a) + 36), None, 255, 10) for a in np.arange(5) * 1.2566]; d.rectangle((80, 560, 688, 1130), None, 255, 10)
    for k, s in enumerate(T):
        m = 124 if i == 3 and not k else 108 if k < len(T) - 1 else 92
        while d.textlength(s, font=FontOf(m)) > 560: m -= 4
        d.text((384, (560, 690, 690, 560)[i] + k * 165), s, 255, font=FontOf(m), anchor='mm')
    m = nd.gaussian_filter(np.asarray(im.resize((W, H), Image.BOX), 'f4') / 255, .5) * (.65 + .35 * step(.10, .45, noise(H, W, 90, 720 + i))); Y, X = np.mgrid[0:H, 0:W].astype('f4')
    q = mix(q, np.broadcast_to(rgb('d6cfb8' if i == 1 else '2c2b29'), q.shape), np.clip(m * 1.5, 0, .9)) if i in (1, 3) else q * (1 - .55 * m)[..., None]; h = h - m * 7
    gr = noise(H, W, 60, 750 + i, 5, .62); run = noise(H, W, 26, 760 + i, 3, .5, .5); q = q * (1 - .30 * step(.55, .95, run) * step(0, .6, 1 - Y / H))[..., None]; mo = np.clip(step(.84, 1.08, Y / H * .95 + (gr - .5) * .45) + step(.93, 1.12, 1 - X / W + (gr - .5) * .45) * .85, 0, 1); fz = noise(H, W, 6, 770 + i, 3, .7); q = mix(q, np.broadcast_to(rgb('4a4f36'), q.shape) * (.55 + .8 * fz)[..., None], mo * .88); h = h + mo * (2.5 + 2 * fz)
    lich = step(.80, .86, noise(H, W, 34, 780 + i, 5, .65)); q = mix(q, np.broadcast_to(rgb('a9aa92'), q.shape), lich * .5 * (1 - mo)); return np.rot90(q, -1).copy(), np.rot90(h, -1).copy()


def sheet_hard():
    S = Sheet('hard', '5a5652'); h, w = 512, 1024
    r, Hr = rusty(h, w, 61); Y, X = np.mgrid[0:h, 0:w].astype('f4'); v = Y / h; rr = rng(62)          # painted sheet, 34 u high: rust begins at the upper rim, under the rivets and in the lowest third, few chips of every size between
    patch_, fine, mid = noise(h, w, 210, 67, 3), noise(h, w, 46, 63, 6, .7), noise(h, w, 16, 64, 4, .65); rim = np.clip(1 - v / .075, 0, 1) * (.25 + 1.1 * patch_); foot = step(.62, 1.02, v + (patch_ - .5) * .30); f = fine * .62 + mid * .38 + rim * .55 + foot * .46; chip = step(.86, .97, f)
    dots = np.zeros((h, w), 'f4')
    for _ in range(46): x, y, s = rr.uniform(0, w), rr.uniform(.1, .9) ** .8 * h, 1.2 + 9 * rr.random() ** 5; d = np.hypot((X - x + w / 2) % w - w / 2, (Y - y) * rr.uniform(.6, 1.2)) + (mid - .5) * s * 1.6; dots = np.maximum(dots, np.clip(s - d, 0, 1.5) / 1.5)
    riv = np.zeros((h, w), 'f4'); halo = np.zeros((h, w), 'f4')
    for k in range(8): x = 64 + 128 * k + rr.uniform(-4, 4); d = np.hypot((X - x + w / 2) % w - w / 2, Y - .235 * h); riv = np.maximum(riv, np.clip(5.5 - d, 0, 1)); halo = np.maximum(halo, np.clip(1 - np.abs(d - 7) / 3.5, 0, 1) * (mid > rr.uniform(.35, .75)))
    chip = np.clip(np.maximum.reduce([chip, dots, halo * .9]) + scratch(h, w, 65, 45) * .55 * (mid > .45), 0, 1); soft = nd.gaussian_filter(chip, 9, mode='wrap'); run = nd.gaussian_filter1d(np.pad(chip, ((40, 0), (0, 0)))[:h], 34, axis=0); near = nd.gaussian_filter(chip, 4, mode='wrap'); drip = nd.gaussian_filter1d(run * (.35 + 1.3 * noise(h, w, 14, 69, 3)), 2.2, axis=1, mode='wrap')
    p = np.full((h, w, 3), .80, 'f4') * (.88 + .16 * noise(h, w, 150, 66, 4))[..., None]; p = mix(p, p * rgb('a27c5e') * 1.35, np.clip(near * .9 + soft * .6 + drip * 1.5 + foot * .12, 0, .72)); p = p * (1 - .25 * np.clip(near * 2 - chip * 2, 0, 1))[..., None]; S.put('paint', 0, 0, mix(p, r, chip), (1 - chip) * 1.8 + Hr * chip * .5 + riv * 5, .55 + .3 * chip + .1 * near, tint=(1 - chip) * (1 - np.clip(near * .8 + drip * .7, 0, .6)), metal=chip * .3, tile=True)
    r1, H1 = rusty(256, w, 81); S.put('rust', 1024, 0, r1, H1, .84, metal=.35, tile=True)
    for k, (n_, kd, mean) in enumerate((('stone', 'grey', '7c7a74'), ('sand', 'sand', 'a48f6c'))): q, H = grain(kd, 256, 512, 130 + 20 * k, mean); mo = step(.60, .82, noise(256, 512, 60, 140 + k, 5, .62)); fz = noise(256, 512, 6, 145 + k, 3, .7); q = mix(q * (.8 + .3 * noise(256, 512, 120, 146 + k))[..., None], np.broadcast_to(rgb('4a4f36'), q.shape) * (.55 + .8 * fz)[..., None], mo * .4); S.put(n_, 1024 + 512 * k, 256, q, H + mo * 3 * fz, .9, tile=True)
    h = 640; c = stock('nuke_concrete_wall_002_color*.png', size=(w, w))[:h]; Y, X = np.mgrid[0:h, 0:w].astype('f4'); v = Y / h; pit = step(.9, .95, noise(h, w, 8, 71, 3)) * step(.6, .8, noise(h, w, 120, 72)); run = noise(h, w, 46, 73, 4, .55, .12); big = noise(h, w, 240, 74, 4)
    q = level(c, '92908a', 1.5) * (.8 + .32 * big)[..., None] * (1 - .09 * step(.4, 1.0, run) * (1 - v * .6))[..., None] * (1 - .45 * pit)[..., None]; dirt = step(.62, 1.0, v + (noise(h, w, 60, 75, 4, .6) - .5) * .3); q = mix(q, q * rgb('6a5e4c') * 1.35, dirt * .85)
    crk = np.clip(1 - np.abs(noise(h, w, 330, 76, 5, .55) - .5) / .004, 0, 1) * step(.5, .7, noise(h, w, 260, 78, 2)); q *= (1 - .25 * crk)[..., None]; S.put('concrete', 0, 512, q, big * 5 - pit * 4 - crk * 5 + noise(h, w, 5, 77, 2) * 1.0, .9, tile=True)
    a = stock('rock_b_color*_Color.png', GSRC, size=(w, w))[:h]; a = mix(a, a[::-1, ::-1], step(.3, .7, noise(h, w, 260, 80))); rd = 1 - np.abs(noise(h, w, 170, 81, 6, .55) * 2 - 1); st = noise(h, w, 60, 82, 5, .6, 3.5); lich = step(.72, .8, noise(h, w, 44, 83, 5, .65)); a = level(a, '77756e', 1.15) * (.55 + .55 * st + .25 * (rd - .4))[..., None]; crk = np.clip(1 - np.abs(noise(h, w, 200, 84, 5, .6, 2.0) - .5) / .008, 0, 1) * step(.45, .7, noise(h, w, 150, 86, 2)); a = mix(np.repeat(lum(a)[..., None], 3, 2), a, .5)
    a = mix(a, np.broadcast_to(rgb('a3a28c'), a.shape) * (.8 + .3 * noise(h, w, 8, 85))[..., None], lich * .5) * (1 - .55 * crk)[..., None]; S.put('rock', 1024, 512, a, rd * 16 + st * 12 - crk * 9 + lich * 1.5, .92, tile=True)
    s = 384; Y, X = np.mgrid[0:s, 0:s].astype('f4'); R = np.hypot(X - s / 2, Y - s / 2) / (s / 2); A = np.arctan2(Y - s / 2, X - s / 2); g = noise(s, s, 40, 90, 4)                    # tyre side: ribs, a raised band with marks, mud
    band = step(.70, .72, R) * step(.86, .84, R); mk = band * (np.sin(A * 46) > .1) * (np.sin(A * 5) > .35); lug = step(.88, .9, R) * (np.sin(A * 26) > -.1); H = 5 * np.sin(np.clip((R - .55) / .45, 0, 1) * math.pi) + band * 1.5 + mk * 2 + lug * 5; rib = step(.0, .5, np.sin(R * 90)) * step(.56, .6, R) * step(.7, .68, R); H += rib * 1.5; q = np.broadcast_to(rgb('34312f'), (s, s, 3)) * (.7 + .35 * g + .4 * mk + .3 * rib + .35 * lug - .5 * np.clip(1 - np.abs(R - .87) / .02, 0, 1))[..., None]; q = mix(q, np.broadcast_to(rgb('6d5d4b'), q.shape), step(.55, .95, noise(s, s, 60, 91, 4)) * .45); S.put('tyre', 0, 1152, q, H, .9)
    r2, Hh = rusty(s, s, 93); hole = np.zeros((s, s), 'f4')
    for k in range(8): t = k * math.pi / 4 + .39; d = np.hypot(X - s / 2 - math.cos(t) * .60 * s / 2, Y - s / 2 - math.sin(t) * .60 * s / 2); hole = np.maximum(hole, np.clip(17 - d, 0, 1))
    bolt = np.zeros((s, s), 'f4')
    for k in range(5): t = k * 2 * math.pi / 5; d = np.hypot(X - s / 2 - math.cos(t) * .30 * s / 2, Y - s / 2 - math.sin(t) * .30 * s / 2); bolt = np.maximum(bolt, np.clip(9 - d, 0, 1))
    dish = 14 * step(.42, .72, R) + 10 * step(.24, .2, R) + 8 * step(.86, .93, R); ch = np.clip(step(.72, .8, noise(s, s, 40, 94, 5, .65)) + bolt, 0, 1); q = mix(np.full((s, s, 3), .78, 'f4') * (.8 + .25 * noise(s, s, 70, 95))[..., None], r2, ch); q = q * (1 - .92 * hole)[..., None]; q *= (1 - .35 * np.clip(1 - np.abs(R - .57) / .13, 0, 1) * (1 - hole))[..., None]
    S.put('rim', 384, 1152, q, dish - hole * 10 + bolt * 7, .62, tint=(1 - ch) * (1 - hole), metal=ch * .3)
    h, w = 384, 512; Y, X = np.mgrid[0:h, 0:w].astype('f4'); e = np.minimum(np.minimum(X, w - X), np.minimum(Y, h - Y)) / 60; fr = step(.35, .8, 1 - np.clip(e, 0, 1) + (noise(h, w, 40, 97, 5, .65) - .5) * .9) * step(-.2, 1.0, Y / h + .25); refl = noise(h, w, 200, 98, 3, .5, .7); q = mix(np.broadcast_to(rgb('1b2226'), (h, w, 3)) * (.7 + .9 * refl + .5 * (1 - Y / h))[..., None], np.broadcast_to(rgb('b4c0c6'), (h, w, 3)), fr * .62); S.put('glass', 768, 1152, q, fr * 1.5, .16 + .5 * fr)      # a pane one cannot look through: rime from the edges, dark room behind
    w = 768; n = noise(h, w, 30, 101, 4); sp = noise(h, w, 22, 102, 2); d = step(.6, .95, noise(h, w, 110, 103, 5, .6)); q = np.broadcast_to(rgb('8b9092'), (h, w, 3)) * (.78 + .25 * n + .1 * np.round(sp * 4) / 4)[..., None]; q = mix(q, np.broadcast_to(rgb('5e5a50'), q.shape), d * .6); S.put('zinc', 1280, 1152, q, n * 1.5 + scratch(h, w, 104, 120), .5 + .25 * d, metal=.55 * (1 - d))
    y = 1536; s = 256; Y, X = np.mgrid[0:s, 0:s].astype('f4'); e = np.minimum(np.minimum(X, s - X), np.minimum(Y, s - Y)); bar = (np.sin(X / s * 2 * math.pi * 13) > -.2) & (np.abs(Y / s * 4 % 1 - .5) < .44); fr = e < 16; o = np.where(bar | fr, 1.0, 0.0); g = nd.gaussian_filter(o, 1); rr, _ = rusty(s, s, 110); q = mix(np.full((s, s, 3), .06, 'f4'), mix(np.full((s, s, 3), .72, 'f4'), rr, step(.6, .8, noise(s, s, 40, 111, 5, .65))), g); S.put('grille', 0, y, q, g * 12, .7, tint=g * .8)
    lv = (Y / s * 11) % 1; q = np.full((s, s, 3), .74, 'f4') * (.45 + .6 * lv)[..., None]; q[(X < 14) | (X > s - 14)] = .72; ch = step(.75, .82, noise(s, s, 30, 113, 5, .65)); S.put('louvre', 256, y, mix(q, rr, ch), np.where((X < 14) | (X > s - 14), 10, lv * 10), .65, tint=1 - ch)
    q = np.full((s, s, 3), .23, 'f4') * (.8 + .4 * noise(s, s, 90, 115))[..., None]; im = Image.new('RGB', (s, s)); im.paste(Image.fromarray((q * 255).astype('u1'))); d = ImageDraw.Draw(im); d.rounded_rectangle((52, 60, 196, 226), 10, (96, 98, 96)); d.rectangle((66, 72, 182, 92), (30, 30, 30)); d.ellipse((92, 112, 164, 184), (190, 188, 178)); d.ellipse((112, 132, 144, 164), (60, 60, 58))          # inside of the telephone box
    for k in range(10): t = -math.pi / 2 + k * math.pi * 2 / 11; d.ellipse((128 + 27 * math.cos(t) - 5, 148 + 27 * math.sin(t) - 5, 128 + 27 * math.cos(t) + 5, 148 + 27 * math.sin(t) + 5), (40, 40, 38))
    d.rounded_rectangle((24, 70, 46, 190), 10, (22, 22, 22)); d.line((35, 190, 40, 240, 70, 246, 74, 226), (18, 18, 18), 5); d.rectangle((92, 200, 164, 214), (24, 24, 24)); q = np.asarray(im, 'f4') / 255; S.put('phone', 512, y, q, lum(q) * 14, .45)
    im = Image.new('L', (512, 128), 0); d = ImageDraw.Draw(im)
    try:
        from PIL import ImageFont
        f = lambda n: ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', n)
        d.text((256, 31), 'TELEFON', 255, f(44), 'mm'); d.text((256, 95), 'PASSKONTROLLE', 255, f(40), 'mm')
    except OSError: pass
    t = np.asarray(im, 'f4') / 255; ch = step(.8, .88, noise(128, 512, 26, 117, 5, .65)); q = mix(np.broadcast_to(rgb('d6d2c4'), (128, 512, 3)) * (.85 + .2 * noise(128, 512, 60, 118))[..., None], np.broadcast_to(rgb('1f2224'), (128, 512, 3)), t); rr, _ = rusty(128, 512, 119); q = mix(q, rr, ch); S.put('signs', 768, y, q, t * 1.0 - ch, .5)
    Y, X = np.mgrid[0:128, 0:512].astype('f4'); st = nd.gaussian_filter((((X + Y) / 64) % 2 < 1).astype('f4'), .7); ch = step(.7, .78, noise(128, 512, 40, 121, 5, .65)); q = mix(np.broadcast_to(rgb('b8b2a4'), (128, 512, 3)), np.broadcast_to(rgb('8e3428'), (128, 512, 3)), st); q = mix(q * (.8 + .25 * noise(128, 512, 60, 122))[..., None], rr, ch); S.put('stripe', 768, y + 128, q, (1 - ch) * 2, .6, tile=True)
    for i in range(2): q = np.full((128, 128, 3), .05, 'f4'); Y, X = np.mgrid[0:128, 0:128].astype('f4'); R = np.hypot(X - 64, Y - 64) / 64; k = np.clip(1.02 - R, 0, 1) > 0; ln = .5 + .5 * np.cos(X * .5); q = np.where((R < .84)[..., None], rgb('b9c2c4') * (.45 + .5 * ln * (1 - R * .4) + .25 * (np.hypot(X - 44, Y - 40) < 14))[..., None], rgb('8d8f90') * .8); S.put('lamp%d' % i, 1280 + i * 128, y, q, np.where(R < .84, 6 * (1 - R * R) + ln, 7), .25)
    S.put('black', 1280, y + 128, np.full((128, 256, 3), .035, 'f4') * (.7 + .6 * noise(128, 256, 30, 125))[..., None], noise(128, 256, 9, 126) * 2, .97, tile=True)
    g = noise(256, 512, 26, 127, 5, .65); q = mix(np.broadcast_to(rgb('dfe0dc'), (256, 512, 3)) * (.78 + .26 * g)[..., None], np.broadcast_to(rgb('a39a8a'), (256, 512, 3)), step(.62, .9, noise(256, 512, 110, 128, 4)) * .6); S.put('salt', 1536, y, q, g * 9 + noise(256, 512, 90, 129) * 9, .8, tile=True)
    for i in range(4): q, H = carved(i); S.put('grave%d' % i, i * 512, 1792, q, H, (.88, .42, .88, .8)[i])
    return S


def sheets():
    for f in [globals()['sheet_' + k] for k in ([x for x in sys.argv[2:] if x in ('wood', 'soft', 'hard')] or ('wood', 'soft', 'hard'))]: s = f(); s.save(); print('sheet', s.name, flush=True)
    os.makedirs(ADD + '/' + REL + '/tex', exist_ok=True); p = OUT + '/charts.json'; old = json.load(open(p)) if os.path.exists(p) else {}; old.update(Sheet.CH); json.dump(old, open(p, 'w'), indent=0)


# ================================================================ geometry: triangles with their corners' normal and place in the picture
def rot(yaw=0.0, pitch=0.0, roll=0.0):
    y, p, r = map(math.radians, (yaw, pitch, roll)); cy, sy, cp, sp, cr, sr = math.cos(y), math.sin(y), math.cos(p), math.sin(p), math.cos(r), math.sin(r)
    return np.array(((cy, -sy, 0), (sy, cy, 0), (0, 0, 1.0))) @ np.array(((cp, 0, -sp), (0, 1, 0), (sp, 0, cp))) @ np.array(((1.0, 0, 0), (0, cr, -sr), (0, sr, cr)))


def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def smooth(P, ang=40.0):
    """normals of a triangle soup: corners at one point share a normal where their faces meet flatter than ang"""
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); n = unit(fn); k = np.unique(np.round(P.reshape(-1, 3), 2), axis=0, return_inverse=True)[1].reshape(-1); o = np.argsort(k, kind='stable'); c = math.cos(math.radians(ang)); out = np.empty((len(k), 3)); f = np.arange(len(k)) // 3; b = np.concatenate([[0], np.nonzero(np.diff(k[o]))[0] + 1, [len(k)]])
    for i, j in zip(b[:-1], b[1:]): g = o[i:j]; F = f[g]; w = (n[F] @ n[F].T > c); out[g] = w @ fn[F]
    return unit(out).reshape(-1, 3, 3)


def top_map(P, soft=1.0, g=1.5):
    """height of the highest surface over (x, y) of triangles P, a little softened: what snow falls on. Returns (function, grid x, grid y, heights, -1000 where nothing is)"""
    lo, hi = P.min((0, 1))[:2] - g, P.max((0, 1))[:2] + g; nx, ny = (int(v / g) + 2 for v in hi - lo); Z = np.full((nx, ny), -1e3)
    for a, b, c in P:
        D = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if D < 1e-6: continue
        t = (np.array((a, b, c))[:, :2] - lo) / g; i0, j0 = np.floor(t.min(0)).astype(int); i1, j1 = np.ceil(t.max(0)).astype(int); X, Y = np.meshgrid(lo[0] + np.arange(i0, i1 + 1) * g, lo[1] + np.arange(j0, j1 + 1) * g, indexing='ij')
        u = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / D; v = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / D; ok = (u > -.02) & (v > -.02) & (u + v < 1.02); s = np.s_[i0:i1 + 1, j0:j1 + 1]; Z[s] = np.where(ok, np.maximum(Z[s], a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2])), Z[s])
    out = Z < -900; Z = Z[tuple(nd.distance_transform_edt(out, return_distances=False, return_indices=True))]; F = nd.gaussian_filter(Z, soft / g); look = lambda x, y: nd.map_coordinates(F, [np.atleast_1d((np.asarray(x, float) - lo[0]) / g), np.atleast_1d((np.asarray(y, float) - lo[1]) / g)], order=1, mode='nearest').reshape(np.shape(x)); return look, lo[0] + np.arange(nx) * g, lo[1] + np.arange(ny) * g, np.where(out, -1e3, F)


def grid_normals(G):
    """soft normals of a closed ring grid [up, round, 3], pointing out"""
    e = np.empty_like(G); e[:, 1:-1] = G[:, 2:] - G[:, :-2]; e[:, 0] = e[:, -1] = G[:, 1] - G[:, -2]; n = np.cross(e, np.gradient(G, axis=0)); n[-1] = (0, 0, 1); n = unit(n); s = np.sign(((G - G.mean((0, 1))) * n).sum(-1).mean()); n[:-1] *= s; return n


EVEN = ('stone', 'sand', 'concrete', 'paint', 'rust')


def there_back(al, w):
    """places 0..1 along a chart about w units long for points al along a way: forward, back, forward; every turn sits on a point, so the picture never runs past its edge"""
    k = max(1, round(al[-1] / w)); t = al * k / al[-1]; i = sorted({int(np.abs(t - j).argmin()) for j in range(k + 1)}); t = np.interp(al, al[i], np.arange(len(i))); return .01 + .98 * np.abs((t + 1) % 2 - 1)


class Mesh:
    CH = None

    def __init__(self, q=0, seed=1): self.q = q; self.r = rng(seed); self.P, self.N, self.U, self.S = [], [], [], []; self.hulls = []

    def add(self, P, U, slot, N=None, ang=40.0): P = np.asarray(P, float).reshape(-1, 3, 3); self.P.append(P); self.U.append(np.asarray(U, float).reshape(-1, 3, 2)); self.N.append(smooth(P, ang) if N is None else np.asarray(N, float).reshape(-1, 3, 3)); self.S += [slot] * len(P)

    def uv(self, ch, u, v): s, x, y, w, h = self.CH[ch]; return np.stack([(x + np.asarray(u) * w) / N, (y + np.asarray(v) * h) / N], -1)

    def span(self, ch, a, b, ppu=PPU):
        """origin and size (in shares of the chart) of a patch a x b units: (u0, du, v0, dv)"""
        s, x, y, w, h = self.CH[ch]; du, dv = a * ppu / w, min(1.0, b * ppu / h); du = du if w == N else min(du, 1.0); return self.r.random() * (1 - du if w < N else 1), du, self.r.random() * (1 - dv), dv

    def quads(self, G, U, ch, ang=40.0, flip=False, N=None):
        """grid of points [a, b, 3] with chart places [a, b, 2] (shares)"""
        a, b = G.shape[:2]; i = np.arange(a * b).reshape(a, b); q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); t = t[:, ::-1] if flip else t
        P = G.reshape(-1, 3)[t]; ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 1e-4; UV = (self.uv(ch, U[..., 0], U[..., 1]) if ch != 'snow' else U).reshape(-1, 2)[t]
        self.add(P[ok], UV[ok], self.CH[ch][0] if ch != 'snow' else 'snow', None if N is None else N.reshape(-1, 3)[t][ok], ang)

    # ------------------------------------------------ parts
    def box(self, c, size, side='board0', end='plankend', R=None, bev=0.0, skip='', v=None, ppu=PPU):
        """beam or board round its middle c, long along its own x. bev = worn edge, near mesh only. skip: letters of faces left out: x X y Y z Z (small = the minus side)"""
        R = np.eye(3) if R is None else R; h = np.array(size, float) / 2; b = min(bev, h.min() * .45) if self.q == 0 else 0.0; c = np.array(c, float); q0 = R @ np.array((0, 0, 1.0))
        for ax in range(3):
            for sg in (-1, 1):
                if 'xyz'[ax] in skip and sg < 0 or 'XYZ'[ax] in skip and sg > 0: continue
                i, j = [(1, 2), (0, 2), (0, 1)][ax]; ch = end if ax == 0 else side; e = [h[i] - b, h[j] - b]; q = []
                for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)): p = np.zeros(3); p[ax] = sg * h[ax]; p[i] = x * e[0]; p[j] = y * e[1]; q.append(p)
                if ax: u0, du, v0, dv = self.span(ch, 2 * h[i], 2 * h[j], ppu); uv = [(u0, v0 + dv), (u0 + du, v0 + dv), (u0 + du, v0), (u0, v0)]
                elif self.CH[ch][3] == N or self.CH[ch][3] > 700: u0, du, v0, dv = self.span(ch, 2 * h[1], 2 * h[2], ppu); uv = [(u0, v0 + dv), (u0 + du, v0 + dv), (u0 + du, v0), (u0, v0)]
                else: m = max(h[1], h[2]) * 2.05; du, dv = h[1] * 2 / m, h[2] * 2 / m; uv = [((1 - du) / 2, (1 + dv) / 2), ((1 + du) / 2, (1 + dv) / 2), ((1 + du) / 2, (1 - dv) / 2), ((1 - du) / 2, (1 - dv) / 2)]
                if ax and ch in EVEN and (2 * h[j] * ppu > .96 * self.CH[ch][4] or 2 * h[i] * ppu > .96 * self.CH[ch][3]): g_ = min(.96 * self.CH[ch][4] / (2 * h[j]), .96 * self.CH[ch][3] / (2 * h[i]), ppu); u0, du, v0, dv = self.span(ch, 2 * h[i], 2 * h[j], g_); uv = [(u0, v0 + dv), (u0 + du, v0 + dv), (u0 + du, v0), (u0, v0)]
                if ax and ch == 'paint': dv = uv[0][1] - uv[2][1]; v0 = .985 - dv if dv > .3 else self.r.uniform(.12, .56 - dv); uv = [(a_, v0 + dv if k < 2 else v0) for k, (a_, _) in enumerate(uv)]          # large sheets rust from below, narrow bars at their worn edges
                n = np.zeros(3); n[ax] = sg; P = np.array(q) @ R.T + c; UV = np.array(uv); o = [0, 1, 2, 3] if np.cross(P[1] - P[0], P[2] - P[0]) @ (R @ n) > 0 else [3, 2, 1, 0]
                T = np.array([[o[0], o[1], o[2]], [o[0], o[2], o[3]]]); U = self.uv(ch, UV[:, 0], UV[:, 1]); self.add(P[T], U[T], self.CH[ch][0], np.broadcast_to(R @ n, (2, 3, 3)))
        if b:
            for ax in range(3):                               # the twelve worn edges, light from both faces
                i, j = [(1, 2), (2, 0), (0, 1)][ax]
                for a in (-1, 1):
                    for d in (-1, 1):
                        v4, n4 = [], []
                        for t, w in ((-1, 0), (1, 0), (1, 1), (-1, 1)):
                            p, n = np.zeros(3), np.zeros(3); p[ax] = t * (h[ax] - b)
                            if w: p[i], p[j] = a * (h[i] - b), d * h[j]; n[j] = d
                            else: p[i], p[j] = a * h[i], d * (h[j] - b); n[i] = a
                            v4.append(R @ p + c); n4.append(R @ n)
                        P, n_ = np.array(v4), np.array(n4); m = n_[0] + n_[2]; o = [0, 1, 2, 3] if np.cross(P[1] - P[0], P[2] - P[0]) @ m > 0 else [3, 2, 1, 0]; ch = side; u0, du, v0, dv = self.span(ch, 2 * h[ax], b, ppu)
                        T = np.array([[o[0], o[1], o[2]], [o[0], o[2], o[3]]]); U = self.uv(ch, np.array((u0, u0 + du, u0 + du, u0)), np.array((.02, .02, .06, .06))); self.add(P[T], U[T], self.CH[ch][0], n_[T])

    def tube(self, p0, p1, r0, r1=None, n=12, seg=1, side='bark', cap='end0', wob=.0, bend=0.0, caps=(1, 1), rep=1, inset=.0, up=None):
        """round bar from p0 to p1: a log, a pipe, a post. wob = uneven round, bend = crooked, rep = how often the picture goes round (every second one mirrored)"""
        r1 = r0 if r1 is None else r1; p0, p1 = np.array(p0, float), np.array(p1, float); d = p1 - p0; L = np.linalg.norm(d); d /= L; a = np.cross(d, (0, 0, 1.0) if abs(d[2]) < .9 else (1.0, 0, 0)); a /= np.linalg.norm(a); b = np.cross(a, d); r = self.r
        n = max(5, int(n * (1, .62, .45)[self.q])); seg = max(1, int(seg * (1, .5, 0)[self.q])); t = np.linspace(0, 2 * math.pi, n + 1); f, g = r.uniform(0, 6.28, 2); w = 1 + wob * (.6 * np.sin(2 * t + f) + .4 * np.sin(3 * t + g)); k = np.linspace(0, 1, seg + 1); off = bend * np.sin(k * math.pi)[:, None] * (a * math.cos(f) + b * math.sin(f)); rr = (r0 + (r1 - r0) * k) * (1 + wob * .5 * np.sin(k * 7 + g))
        G = p0 + d * (k * L)[:, None, None] + off[:, None] + (rr[:, None] * w)[..., None] * (np.cos(t)[:, None] * a + np.sin(t)[:, None] * b); s, x, y, W, H = self.CH[side]; u0 = r.random(); du = L * PPU / W; du, u0 = (du, u0) if W == N else (min(1, du), r.random() * max(0, 1 - du))
        v = np.abs(((np.arange(n + 1) / n * rep * 2 + f) % 2) - 1); v = v if rep else np.linspace(0, 1, n + 1); U = np.stack(np.broadcast_arrays((u0 + du * k)[:, None], v[None]), -1); self.quads(G, U, side, 75)
        for e, z in ((0, -1), (1, 1)):
            if not caps[e]: continue
            ring = G[-1 if e else 0]; c = ring[:-1].mean(0) + d * z * inset; i = np.arange(n); P = np.stack([np.broadcast_to(c, (n, 3)), ring[i], ring[i + 1]], 1); o = r.uniform(0, 6.28); uv = lambda t_: np.stack([.5 + .485 * np.cos(t_ + o), .5 + .485 * np.sin(t_ + o)], -1)
            if self.CH[cap][3] > 600 or self.CH[cap][4] < 110: u0, v0 = r.random() * .6, r.random() * .5; m = r0 * PPU; uv = lambda t_, u0=u0, v0=v0: np.stack([u0 + .02 + m / self.CH[cap][3] * (1 + np.cos(t_)) % 1, v0 + .02 + min(.45, m / self.CH[cap][4]) * (1 + np.sin(t_))], -1); cc = np.array([u0 + .02 + m / self.CH[cap][3], v0 + .02 + min(.45, m / self.CH[cap][4])])
            else: cc = np.array((.5, .5))
            U = np.stack([np.broadcast_to(cc, (n, 2)), uv(t[i]), uv(t[i + 1])], 1)
            if np.cross(P[0, 1] - P[0, 0], P[0, 2] - P[0, 0]) @ (d * z) < 0: P, U = P[:, ::-1], U[:, ::-1]
            self.add(P, self.uv(cap, U[..., 0], U[..., 1]), self.CH[cap][0], np.broadcast_to(d * z, P.shape))

    def lathe(self, prof, n=16, side='zinc', at=(0, 0, 0), R=None, ang=45.0, sq=1.0, around=None, along=False):
        """body of revolution about its own z: prof [(radius, height)] from the foot up; the picture goes round once"""
        n = max(6, int(n * (1, .6, .4)[self.q])); t = np.linspace(0, 2 * math.pi, n + 1); q = np.array(prof, float); G = np.stack([q[:, :1] * np.cos(t), q[:, :1] * np.sin(t) * sq, np.repeat(q[:, 1:], n + 1, 1)], -1); l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); s, x, y, W, H = self.CH[side]
        dv = min(.98, l[-1] * PPU / H); v0 = self.r.random() * (.98 - dv) + .01; U = np.stack(np.broadcast_arrays(np.linspace(.01, .99, n + 1)[None] * (around or min(1, 2 * math.pi * q[:, 0].max() * PPU / W)), (v0 + dv * (1 - l / l[-1]))[:, None]), -1); U = np.stack(np.broadcast_arrays((.01 + .98 * (np.abs(q[:, 1]) + np.abs(q[:, 0] - q[0, 0])) / 160)[:, None], (v0 * 0 + np.abs(np.linspace(-1, 1, n + 1)) * .56 + .02)[None]), -1) if along else U; G = G @ (np.eye(3) if R is None else R).T + np.array(at, float); self.quads(G, U, side, ang, flip=True)

    def disc(self, c, r, R, ch, n=16, r_in=0.0, dish=0.0):
        """round plate or ring facing its own +z; the chart is a round picture. dish = the middle lies deeper"""
        n = max(6, int(n * (1, .6, .4)[self.q])); t = np.linspace(0, 2 * math.pi, n + 1); k = np.array((r_in / r, 1.0) if not dish else (0, .42, .72, .86, 1.0) if self.q == 0 else (0, .5, 1)); z = -dish * np.interp(k, (0, .3, .72, .86, 1), (.55, .5, 1, .2, 0)) if dish else np.zeros(len(k))
        G = np.stack([k[:, None] * r * np.cos(t), k[:, None] * r * np.sin(t), np.repeat(z[:, None], n + 1, 1)], -1) @ R.T + np.array(c, float); U = np.stack([.5 + .49 * k[:, None] * np.cos(t), .5 - .49 * k[:, None] * np.sin(t)], -1); self.quads(G, U, ch, 50, flip=False)

    def wheel(self, c, r, w, rim=.56, tint=True, turn=0.0, steer=0.0):
        """rubber tyre on a pressed rim, axle along y"""
        c = np.array(c, float); Z = rot(steer)
        for z in (-1, 1): R = Z @ np.array(((1.0, 0, 0), (0, 0, z), (0, -z, 0))).T; R = np.stack([Z @ (1, 0, 0), np.cross(Z @ (0, z, 0), Z @ (1, 0, 0)), Z @ (0.0, z, 0)], -1); self.disc(c + Z @ (0, z * w * .5, 0), r * .95, R, 'tyre', 24, r * rim); self.disc(c + Z @ (0, z * w * .40, 0), r * rim * 1.02, R, 'rim', 20, 0, w * .16)
        n = max(8, int(24 * (1, .6, .4)[self.q])); t = np.linspace(0, 2 * math.pi, n + 1); q = [(.95, -.5), (1.0, -.38), (1.0, .38), (.95, .5)] if self.q < 2 else [(.97, -.5), (.97, .5)]
        G = np.stack([np.stack([r * a * np.cos(t), np.full(n + 1, w * y), r * a * np.sin(t)], -1) for a, y in q]) @ Z.T + c; U = np.stack(np.broadcast_arrays(np.linspace(0, 1, n + 1)[None], np.linspace(.02, .98, len(q))[:, None]), -1); self.quads(G, U, 'tread', 60)

    def bag(self, c, l, w, h, ch='bag0', yaw=0.0, hide=0, pitch=0.0):
        """filled bag lying along its x: flat below, round above, pinched ends. hide = +1/-1: the half towards +y/-y lies inside the pile and is left out"""
        if self.q == 2: self.box((c[0], c[1], c[2] + h * .5), (l * .94, w * .9, h * .9), ch, ch, rot(yaw, pitch), 0, 'z' + ('' if not hide else 'Y' if (hide > 0) == (math.cos(math.radians(yaw)) > 0) else 'y')); return
        nx, na = ((6, 8), (4, 6))[self.q]; r = self.r; hide = -hide if math.cos(math.radians(yaw)) < 0 else hide; k = np.sin(np.linspace(-1, 1, nx + 1) * math.pi / 2); k = np.sign(k) * np.abs(k) ** .9; t = np.linspace(-math.pi, math.pi, na + 1) + math.pi / 2; e = np.maximum(.10, (1 - np.abs(k) ** 5) ** .55); f, g = r.uniform(0, 6.28, 2); lump = 1 + .05 * np.sin(k * 3.1 + f)
        cs, sn = np.cos(t), np.sin(t); y = np.sign(cs) * np.abs(cs) ** .72; z = np.where(sn > 0, np.abs(sn) ** .85, -np.abs(sn) ** .55 * .92); G = np.stack([np.repeat((k * l / 2 * (1 - .02 * np.abs(k)))[:, None], na + 1, 1) - .0, (e * lump)[:, None] * y * w / 2, h / 2 * (e ** .9 * lump)[:, None] * z * (1 + .05 * np.sin(k * 5 + g))[:, None] - h * .06 * (np.abs(k) ** 4)[:, None]], -1)
        U = np.stack(np.broadcast_arrays((k[:, None] + 1) / 2 * .94 + .03, (np.linspace(0, 1, na + 1)[None] + .25 * r.integers(0, 2)) * .78 + .01), -1); G = G @ rot(yaw, pitch).T + np.array(c, float) + (0, 0, h / 2)
        i = np.arange(na + 1)
        if hide: m = na // 2; sel = i[m:] if hide > 0 else i[:m + 1]; G, U = G[:, sel], U[:, sel]          # t runs from below over the +y side up to the top, then down the -y side
        self.quads(G, U, ch, 80, flip=True)

    def bale(self, c, l, w, h, yaw=0.0, skip='', t=1.4):
        """pressed bale: soft edges, bulging between its strings"""
        g = (4, 2, 1)[self.q]; R = rot(yaw); r = self.r; f = r.uniform(0, 6.28, 6); H = np.array((l, w, h)) / 2; rad = 2.4
        def warp(p): q = np.clip(p, -H + rad, H - rad); d = p - q; n = np.linalg.norm(d, axis=-1, keepdims=True); p = q + d / np.maximum(n, 1e-6) * np.minimum(n, rad); b = np.sin(p[..., 0] / l * 6.3 + f[0]) * np.sin(p[..., 1] / w * 5 + f[1] + p[..., 2] / h * 4) * t * .6; return p * (1 + b[..., None] / np.array((60, 26, 34)))
        for ax in range(3):
            for sg in (-1, 1):
                if 'xyz'[ax] in skip and sg < 0 or 'XYZ'[ax] in skip and sg > 0: continue
                i, j = [(1, 2), (0, 2), (0, 1)][ax]; a = np.concatenate([[-1], np.linspace(-1 + rad / H[i], 1 - rad / H[i], g + 1), [1]]) if self.q < 2 else np.array((-1.0, 1)); b = np.concatenate([[-1], np.linspace(-1 + rad / H[j], 1 - rad / H[j], max(1, g // 2) + 1), [1]]) if self.q < 2 else np.array((-1.0, 1))
                G = np.zeros((len(a), len(b), 3)); G[..., ax] = sg * H[ax]; G[..., i] = a[:, None] * H[i]; G[..., j] = b[None] * H[j]; ch = 'strawE' if ax == 0 else 'strawA' if ax == 1 else 'strawB'; U = np.stack(np.broadcast_arrays((a[:, None] + 1) / 2 if r.random() < .5 else (1 - a[:, None]) / 2, (1 - b[None]) / 2), -1); fl = (sg > 0) == (ax == 1)
                self.quads(warp(G) @ R.T + np.array(c, float) + (0, 0, h / 2), U, ch, 70, flip=fl)

    def rock(self, c, size, seed, sub=3, flat=.0):
        """boulder: a ball cut by planes, its breaks worn, stone grain by box projection"""
        sub = max(1, sub - self.q); r = rng(seed); g = (1 + 5 ** .5) / 2; V = unit(np.array([(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]))
        F = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]); P = V[F]
        for _ in range(sub): a, b, d = P[:, 0], P[:, 1], P[:, 2]; ab, bd, da = unit(a + b), unit(b + d), unit(d + a); P = np.concatenate([np.stack(q, 1) for q in ((a, ab, da), (ab, b, bd), (da, bd, d), (ab, bd, da))])
        D = P.reshape(-1, 3); rad = np.ones(len(D)); cuts = [(unit(np.array((r.normal(), r.normal(), r.normal() * .7 + .15))), r.uniform(.62, .9)) for _ in range(15)]
        for n, d in cuts: q = D @ n; rad = np.minimum(rad, np.where(q > .05, d / np.maximum(q, .05), 9))
        ph = r.uniform(0, 6.28, (5, 3)); rad *= 1 + sum(a * np.sin(D @ (rng(seed + 7 + i).normal(size=3) * f_) + ph[i, 0]) for i, (a, f_) in enumerate(((.05, 2.2), (.035, 4.5), (.02, 9), (.013, 15)))); q = D * rad[:, None]; lo, hi = q.min(0), q.max(0); q = (q - (lo + hi) / 2) / (hi - lo) * np.array(size) + (0, 0, size[2] * (.5 - .0)); q[:, 2] = (q[:, 2] - size[2]) * (1 + .22) + size[2]      # a fifth of it lies in the earth
        q = q @ rot(0).T + np.array(c, float); P = q.reshape(-1, 3, 3); fn = unit(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])); ax = np.abs(fn).argmax(1); ij = np.array([(1, 2), (0, 2), (0, 1)])[ax]; s, x, y, W, H = self.CH['rock']; k = min(11.0, .92 * H / max(size[2] * 1.3, size[1], 1)); k = min(k, .96 * W / max(size)); o = r.random(2) * .02
        U = np.stack([(np.take_along_axis(P, ij[:, None, :1], 2)[..., 0] - q.min(0).min()) * k / W % 1, (np.take_along_axis(P, ij[:, None, 1:], 2)[..., 0] - q.min(0)[1 if False else 2]) * k / H], -1); U[..., 0] = np.clip((np.take_along_axis(P, ij[:, None, :1], 2)[..., 0] + max(size) / 2 + 2 - np.array(c)[ij[:, 0]][:, None]) * k / W, .005, .995); lo2 = np.where(ax == 2, c[1] - size[1] / 2, c[2] - size[2] * .25)[:, None]; U[..., 1] = np.clip(1 - (np.take_along_axis(P, ij[:, None, 1:], 2)[..., 0] - lo2) * k / H, .01, .99)
        self.add(P, self.uv('rock', U[..., 0], U[..., 1]), 'hard', smooth(P, 38)); self.hulls.append(q[r.permutation(len(q))[:400]]); return q

    # ------------------------------------------------ snow, ropes, loads
    def snow(self, c, l, w, t=2.6, yaw=0.0, n=(7, 5), hf=None, over=.6, R=None, lip=0.0, pw=7.0):
        """a pillow of settled snow: its edge 4 to 7 u thick, bulging and round, the back of it soft. hf(x, y) = height of what lies under it; lip = thickness at the edge; pw = how square the outline is"""
        r = self.r; R = rot(yaw) if R is None else R; a, b = l / 2 + over, w / 2 + over; T = lip or min(7.0, max(4.2, t * 1.55), .62 * min(l, w)); m = (int(np.clip((l + w) / 5, 14, 32)), int(np.clip((l + w) / 11, 8, 14)), 5 if l < 40 else 8)[self.q]; f = r.uniform(0, 6.28, 6); big = min(1.0, max(0.0, (min(l, w) - 9) / 14)); hf = hf or (lambda x, y: 0.0 * x)
        ring = lambda th: (np.cos(th), np.sin(th), 1 / np.maximum(np.abs(np.cos(th)) ** pw + np.abs(np.sin(th)) ** pw, 1e-9) ** (1 / pw)); th = np.linspace(0, 2 * math.pi, 721); cx, cy, k = ring(th); s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(a * k * cx), np.diff(b * k * cy)))]); th = np.interp(np.linspace(0, s[-1], m + 1), s, th); cx, cy, k = ring(th)
        wob = 1 - .030 * (1 + np.sin(3 * th + f[0])) - .022 * (1 + np.sin(5 * th + f[1])); thick = 1 + .14 * np.sin(2 * th + f[2]) + .10 * np.sin(5 * th + f[3]); e = min(a, b)
        rows = ((.7, -.25), (-.55, .26), (-.45, .58), (.22 * T, .86), (.62 * T, 1.0)) if self.q == 0 else ((.4, -.25), (-.4, .42), (.45 * T, .97)) if self.q == 1 else ((0, -.15), (.4 * T, .95)); inner = ((.80, .55, .28), (.5,), ())[self.q]; G, UV = [], []; last = rows[-1][0]; way = [sum(math.hypot(rows[j + 1][0] - rows[j][0], (rows[j + 1][1] - rows[j][1]) * T) for j in range(i, len(rows) - 1)) for i in range(len(rows))]
        for i, (d, h) in enumerate(rows):
            d = min(d, .72 * e); X, Y = (a * k * wob - d) * cx, (b * k * wob - d) * cy; G.append(np.stack([X, Y, hf(np.clip(X, -a, a) * .985, np.clip(Y, -b, b) * .985) + T * h * (thick if i else 1)], -1)); UV.append(np.stack([(a * k + way[i] - last) * cx, (b * k + way[i] - last) * cy], -1))
        E = G[-1]
        for q in inner + (0.0,): X, Y = E[:, 0] * q, E[:, 1] * q; G.append(np.stack([X, Y, hf(X, Y) + T * (q * thick + (1 - q) * 1.05) + big * t * .55 * (1 - q * q) - (1 - big) * .10 * T * (1 - q) + big * (1 - q) * .35 * T * np.sin(X / 11 + f[4]) * np.sin(Y / 8 + f[5])], -1)); UV.append(np.stack([X, Y], -1))
        G = np.array(G) @ R.T + np.array(c, float); self.quads(G, np.array(UV) / 256 + f[:2], 'snow', 80, flip=True)

    def snowbar(self, p0, p1, r, t=1.6, a=52.0):
        """on the back of a lying log or pipe: thick and round at its lower edges"""
        if self.q == 2: return
        p0, p1 = np.array(p0, float), np.array(p1, float); d = unit(p1 - p0); s = unit(np.cross((0, 0, 1.0), d)); u = np.cross(d, s); L = np.linalg.norm(p1 - p0); e0 = min(.03, 1.6 / L); k = np.concatenate([[0, e0], np.linspace(.08, .92, 7), [1 - e0, 1]]) if self.q == 0 else np.linspace(0, 1, 4); f = self.r.uniform(0, 6.28, 2); w = (-1, -.93, -.6, 0, .6, .93, 1) if self.q == 0 else (-1, 0, 1); T = min(5.0, max(3.0, t * 1.9), .55 * r); G = []
        for i, x in enumerate(k):
            end = i in (0, len(k) - 1); e = math.radians(a) * (1 + .16 * math.sin(x * 11 + f[0])) * (.9 if end else 1); h = T * (1 + .25 * math.sin(x * 9 + f[1])) * (.12 if end else 1); G.append([p0 + d * x * L + (s * math.sin(e * v) + u * math.cos(e * v)) * (r - .3 + h * max(0, 1 - abs(v) ** 5) ** .5) for v in w])
        G = np.array(G); self.quads(G, np.stack([G[..., 0] / 256 + f[0], G[..., 1] / 256], -1), 'snow', 80, flip=False)

    def rope(self, pts, r=.55):
        if self.q == 2: return
        pts = [np.array(p, float) for p in pts]
        for a, b in zip(pts, pts[1:]): self.tube(a, b, r, n=6 if self.q == 0 else 5, side='rope', cap='black', caps=(0, 0), rep=0)

    def tarp(self, L, W, z0, h, top=None, seed=5, fold=2.6, tail=0.0, sag=5.0, tint=True):
        """sheet over a load L x W: hangs in folds to z0, lies over the load's lumps on top (top(x, y) = height). Returns the surface as a function of the way round and up"""
        nu, ns, nt = ((60, 6, 5), (32, 3, 3), (16, 2, 1))[self.q]; r = rng(seed); f = r.uniform(0, 6.28, 6); t = np.linspace(0, 1, nu + 1); per = 2 * (L + W); s = t * per; x = np.empty(nu + 1); y = np.empty(nu + 1); nx = np.zeros(nu + 1); ny = np.zeros(nu + 1); c = 7.0
        th = t * 2 * math.pi; pp = min(PPU * .8, 700 / max(1, h - 6 - z0)); cx, cy = np.cos(th), np.sin(th); k = 1 / np.maximum(np.abs(cx) ** 9 + np.abs(cy) ** 9, 1e-9) ** (1 / 9); x, y = L / 2 * k * cx, W / 2 * k * cy; al = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))]); nx, ny = unit(np.stack([np.sign(cx) * np.abs(cx * k) ** 8 / L, np.sign(cy) * np.abs(cy * k) ** 8 / W], -1)).T
        wave = np.sin(al / al[-1] * 2 * math.pi * 13 + f[0]) * .6 + np.sin(al / al[-1] * 2 * math.pi * 21 + f[1]) * .4; corner = np.clip((k - 1.12) / .25, 0, 1); hz = top or (lambda a, b: 0 * a); G, V = [], []; H = h - 8; rows = [(i / ns) for i in range(ns + 1)]; vv = 0
        for i in rows:                                       # from the hem up to the shoulder
            out = fold * wave * (1 - i) ** .8 - fold * (1 - i) - 1.0 + (1 - i) * corner * 1.2; q = i ** .9; zz = z0 + (H - z0) * q + (1 - i) * (tail * np.sin(al / al[-1] * 2 * math.pi * 3 + f[2]) + 1.1 * wave) - (1 - i) * corner * 5; sh = (0 if i < .8 else -1.0 if i < 1 else -3.4); px, py = x + nx * (out + sh), y + ny * (out + sh); zz = zz + i ** 3 * hz(px, py); G.append(np.stack([px, py, zz], -1))
        G = np.array(G); dz = np.linspace(0, 1, ns + 1); U = np.stack(np.broadcast_arrays(al[None] * pp / N, (.995 - np.minimum(.97, dz * (H - z0) * pp / 762))[:, None]), -1); self.quads(G, U, 'tarp', 62, flip=True); last = G[-1]; T = [last]
        for j in range(1, nt + 1): e = 1 - j / nt; e1 = e ** .9; px, py = last[:, 0] * (e1 * .985 if e else 0), last[:, 1] * (e1 * .96 if e else 0); T.append(np.stack([px, py, H + 8 * (1 - e ** 3) + hz(px, py) + .5 * np.sin(px / 8 + f[3]) * np.sin(py / 6 + f[4])], -1))
        T = np.array(T); U = np.stack([(T[..., 0] + L / 2) * PPU * .8 / N + .3, .02 + (T[..., 1] + W / 2) / W * .85], -1); self.quads(T, U, 'tarp', 62, flip=True); return G, T, al

    def skirt(self, L, W, w=7.0, h=3.6, seed=3):
        """snow blown against the foot of a thing that stands alone"""
        if self.q == 2: return
        n = (36, 16)[self.q]; r = rng(seed); f = r.uniform(0, 6.28, 4); th = np.linspace(0, 2 * math.pi, n + 1); cx, cy = np.cos(th), np.sin(th); k = 1 / np.maximum(np.abs(cx) ** 7 + np.abs(cy) ** 7, 1e-9) ** (1 / 7); e = 1 + .35 * np.sin(th * 3 + f[0]) + .25 * np.sin(th * 5 + f[1]); G = []
        for a, z in ((1.0, -14), (.72, -.6), (.30, .62), (-.12, 1.0), (-.5, 1.02)): G.append(np.stack([(L / 2 + a * w * e) * k * cx, (W / 2 + a * w * e) * k * cy, np.where(z > 0, z * h * e, z)], -1))
        G = np.array(G); self.quads(G, np.stack([G[..., 0] / 256, G[..., 1] / 256], -1), 'snow', 70, flip=True)

    def hull(self, *P): self.hulls.append(np.concatenate([np.asarray(p, float).reshape(-1, 3) for p in P]))

    def hbox(self, x0, x1, y0, y1, z0, z1): self.hulls.append(np.array([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float))

    def done(self): return np.concatenate(self.P), np.concatenate(self.N), np.concatenate(self.U), np.array(self.S)


def mesh(name, q):
    if Mesh.CH is None: Mesh.CH = dict(json.load(open(OUT + '/charts.json')), ember=('ember', 0, 0, N, N), straw=('straw', 0, 0, N, N), hay=('hay', 0, 0, N, N))
    M = Mesh(q, sum(map(ord, name))); MODELS[name][0](M); return M


# ================================================================ the models. x = along the slot, y = across, z from the ground; what stands on slopes reaches 8 u down
GREYS = ('board0', 'board1', 'board2', 'board3')


def pick(r, *a): return a[r.integers(len(a))]


def logs(M):
    """round wood between four posts, thick and thin, three ends sticking out"""
    r = M.r; rows = [(4, 0), (3, 1), (4, 2), (3, 3)]; z = 0; R = 7.6
    for i, (n, k) in enumerate([(4, 0), (3, 1), (4, 2), (3, 3)]):
        for j in range(n):
            a = R * r.uniform(.80, 1.04) * (1 if (i + j) % 5 else .8); y = (j - (n - 1) / 2) * 14.3 + r.uniform(-.6, .6); c = a + i * 13.0 if i else a - .5; l = 74 + r.uniform(-5, 1.0); s = r.uniform(-2, 2); e = end_of(r)
            M.tube((-l + s, y, c + r.uniform(-.6, .6)), (l + s, y + r.uniform(-1.2, 1.2), c + r.uniform(-.6, .6)), a, a * r.uniform(.8, .95), 14, 4, 'bark', e, .045, r.uniform(0, 1.6), (1, 1))
            if i == 3 or i == 2 and j in (0, 3): M.snowbar((-l + s + 2, y, c), (l + s - 2, y, c), a * .93, 1.8)
    for x in (-46, 46):
        for y in (-1, 1): M.tube((x, y * 28.2, -8), (x + r.uniform(-1, 1), y * 28.6, 60 + r.uniform(0, 4)), 2.3, 2.0, 8, 1, 'bark', 'end3', .05)
        M.box((x, 0, 29.5), (3.0, 56, 1.0), 'strap', 'strap', rot(0)) if M.q < 2 else None
    M.hull([(x, y, z) for x in (-74, 74) for y, z in ((-28, -4), (28, -4), (-28, 46), (28, 46), (-21, 55), (21, 55))])


def wood_face(M, x0, x1, z0, z1, y, dy, r, R=3.6, deep=20):
    """front of a pile of split firewood: ends of billets, round, half and quarter, set close; behind them it is dark"""
    M.box(((x0 + x1) / 2, y - dy * 2.6, (z0 + z1) / 2), (x1 - x0, .4, z1 - z0), 'black', 'black', skip='xXzZ')
    st = (1, 1.35, 2.0)[M.q]; z = z0 + R * st * .9; i = 0
    while z < z1 - R * .3:
        x = x0 + R * st * (1 if i % 2 else .55); a = R * st
        while x < x1 - R * st * .3:
            b = a * r.uniform(.88, 1.2); k = r.integers(0, 4); hw = (.80, 1.25)[k % 2]; g = b * (1.85, 1.5)[k % 2]; n = (9, 7, 5)[M.q]; o = r.uniform(0, 6.28); j = r.uniform(-1.6, 1.4) if M.q < 2 else 0
            if k < 2: t = np.linspace(0, 2 * math.pi, n, endpoint=False) + o; ring = np.stack([np.cos(t) * b, np.sin(t) * b * .96], -1); full = True
            else: t = np.linspace(-hw, hw, n - 2) + o; h0 = np.array((math.cos(o), math.sin(o))) * -.62 * g; ring = np.concatenate([np.stack([np.cos(t), np.sin(t)], -1) * g + h0, [h0]]); full = False          # a quarter or a half: the heart at its point, bark on the round side
            at = np.array((x + r.uniform(-.4, .4), z + r.uniform(-.4, .4))); heart, rad = (at, b) if full else (at + h0, g); ring = np.clip(ring + at, (x0, z0 - .5), (x1, z1 + 1.2)); m = len(ring); c = ring.mean(0); tu = r.uniform(0, 6.28); cu, su = math.cos(tu), math.sin(tu); Y = y + dy * j; F = np.array([(p[0], Y, p[1]) for p in ring]); B = F - (0, dy * (4.0 + j), 0); C = np.array((c[0], Y, c[1])); ii = np.arange(m); jj = (ii + 1) % m
            P = np.stack([np.broadcast_to(C, (m, 3)), F[ii], F[jj]], 1); u = lambda p: np.clip(np.stack([.5 + ((p[..., 0] - heart[0]) * cu + (p[..., 2] - heart[1]) * su) / rad * .485, .5 + ((p[..., 0] - heart[0]) * su - (p[..., 2] - heart[1]) * cu) / rad * .485], -1), .01, .99); U = u(P); nrm = np.array((0, dy, 0.0)); P, U = (P, U) if np.cross(P[0, 1] - P[0, 0], P[0, 2] - P[0, 0]) @ nrm > 0 else (P[:, ::-1], U[:, ::-1])
            e = end_of(r); M.add(P, M.uv(e, U[..., 0], U[..., 1]), 'wood', np.broadcast_to(nrm, P.shape))
            if M.q < 2: ch = 'bark' if full else 'split%d' % r.integers(3); G = np.stack([np.concatenate([F, F[:1]]), np.concatenate([B, B[:1]])]); v0 = r.random() * .5; U = np.stack(np.broadcast_arrays(np.array((.1, .1 + .06))[:, None] + r.random() * .5, (v0 + np.linspace(0, .45, m + 1))[None]), -1); M.quads(G, U, ch, 40, flip=dy > 0)
            x += a * 1.86
        z += a * 1.68; i += 1


def billets(M, L, W, z0, h, r, R=4.5):
    """pile of firewood L x W: two rows of billets back to back, end stakes, bark lying on top"""
    for d in (-1, 1): wood_face(M, -L / 2 + 3, L / 2 - 3, z0, h, d * (W / 2 - 1.6), d, r, R)
    for s in (-1, 1):
        m = max(4, int((h - z0) / (7.6 if M.q == 0 else 14))); e = (h - z0) / m; [M.tube((s * (L / 2 - 4.6 + r.uniform(-.6, .4)), -W / 2 + 2.4, z0 + (k + .5) * e), (s * (L / 2 - 4.6 + r.uniform(-.6, .4)), W / 2 - 2.4, z0 + (k + .5) * e), e * .56, e * .52, 9, 0, pick(r, 'bark', 'bark', 'split1', 'split2'), end_of(r), .08) for k in range(m)]
        [M.tube((s * (L / 2 - 2.2), d * (W / 2 - 5), -8), (s * (L / 2 - 2.6), d * (W / 2 - 5.5), h + 5 + r.uniform(-1, 3)), 1.9, 1.7, 8, 1, 'bark', 'end3', .05) for d in (-1, 1)]
    M.box((0, 0, h - 1.8), (L - 7, W - 4, 1.0), 'split0', 'plankend', skip='z')
    if M.q < 2:
        for k in range(int(L / 7.6)): x = -L / 2 + 7 + k * 7.5; e = r.uniform(3.0, 4.3); M.tube((x, -W / 2 + r.uniform(1, 3), h + e * .3), (x + r.uniform(-1.5, 1.5), W / 2 - r.uniform(1, 3), h + e * .3), e, e * .95, 9, 1, pick(r, 'bark', 'bark', 'split1', 'split0'), end_of(r), .1)
    else: M.box((0, 0, h + 1.4), (L - 8, W - 5, 5), 'bark', 'end0', skip='z')


def firewood(M):
    r = M.r; [M.tube((-50, y, 2.2), (50, y, 2.2), 2.6, 2.4, 7, 1, 'bark', 'end3') for y in (-15, 0, 15)]; billets(M, 104, 44, 4.5, 61, r); M.snow((1, 0, 65.2), 96, 41, 3.4, n=(12, 6), hf=lambda x, y: 1.0 * np.cos(x * 2 * math.pi / 7.5) * .8); M.hbox(-51, 51, -21, 21, -6, 66)


def woodshed(M):
    """firewood under a little roof of boards and felt: hides a standing man"""
    r = M.r; billets(M, 92, 42, 4.5, 90, r, 6.4); [M.tube((-44, y, 2.2), (44, y, 2.2), 2.6, 2.4, 7, 1, 'bark', 'end3') for y in (-14, 14)]
    for s in (-1, 1):
        M.box((s * 47.5, 21.5, 52), (124, 5, 5), 'beam2', 'bend0', rot(0, 90), .7); M.box((s * 47.5, -21.5, 46.5), (113, 5, 5), 'beam2', 'bend1', rot(0, 90), .7); M.box((s * 47.5, 0, 108), (54, 4, 5), 'beam2', 'bend0', rot(90, 0) @ rot(0, 11.8), .6)
        if M.q < 2: M.box((s * 47.4, 0, 60), (92, 3.6, 1.2), 'board1', 'plankend', rot(90, 0) @ rot(0, 62 * s))
    M.box((0, 0, 101), (96, 40, 13), 'black', 'black'); Rf = rot(90) @ rot(0, 11.8)
    for k in range(13): x = -48 + k * 8.0; M.box((x, 0 + r.uniform(-1, 1), 112.4 + r.uniform(-.3, .3)), (57, 7.6, 1.3), GREYS[k % 4], 'plankend', Rf @ rot(r.uniform(-.8, .8)), 0)
    M.snow((0, 0, 113.4), 55, 102, 4.6, n=(6, 11), R=Rf, over=.3); M.hbox(-48, 48, -24, 24, -6, 104); M.hull([(x, y, z) for x in (-50, 50) for y, z in ((-28, 105), (-28, 109), (28, 116), (28, 121))]); M.skirt(94, 44, 6, 3.4)


def bales(M):
    """straw bales in bond, one pulled forward, loose straw at the foot"""
    r = M.r; l, w, h = 49.5, 30.4, 20.4
    for i in range(3):
        for j in (-1, 1):
            if i == 1:
                for x, ln in ((-62, 24.6), (-24.8, 49), (24.8, 49), (62, 24.6)): M.bale((x + r.uniform(-.5, .5), j * 15.3 + r.uniform(-.8, .8), i * h), ln, w, h, r.uniform(-.8, .8), 'z' + ('Y' if j < 0 else 'y'))
            else:
                for k in (-1, 0, 1): M.bale((k * 50 + r.uniform(-.6, .6), j * 15.3 + r.uniform(-1.0, 1.0), i * h - (.6 if not i else 0)), l, w, h, r.uniform(-1.2, 1.2), ('z' if i else '') + ('Y' if j < 0 else 'y'))
    M.box((0, 0, 29), (147, 1.6, 57), 'black', 'black'); [M.box((s * 25, 0, 30), (56, .6, 57), 'black', 'black', rot(90)) for s in (-1, 1)]
    for k in (-1, 0, 1):
        for j in (-1, 1): M.snow((k * 50, j * 15.3, 61.0), 47, 28.5, 3.0, r.uniform(-1, 1), (5, 4))
    M.hbox(-75, 75, -31, 31, -6, 62.5)


def sleepers(M):
    """railway sleepers, tarred, laid crosswise on two bearers"""
    r = M.r; z = 0.0
    for i in range(5):
        n = 5 if i % 2 == 0 else 0; h = 11.6
        if i % 2 == 0:
            for j in range(5): M.box((r.uniform(-1.6, 1.6), (j - 2) * 11.2, z + h / 2 - (1 if not i else 0)), (118 + r.uniform(-3, 2), 10.6, h - .3 + (2 if not i else 0)), 'beam%d' % r.integers(3), 'bend%d' % r.integers(2), rot(r.uniform(-.5, .5)), 1.0, 'z' if i else '')
        else:
            h = 12.0
            for k in range(3 if i == 1 else 4): x = (k - (1 if i == 1 else 1.5)) * (46 if i == 1 else 33); M.box((x + r.uniform(-1, 1), 0, z + h / 2), (56 + r.uniform(-2, 0), 10.4, h - .3), 'beam%d' % r.integers(3), 'bend%d' % r.integers(2), rot(90 + r.uniform(-1, 1)), 1.0, 'zZ')
        z += h
    M.box((0, 0, 30), (100, 38, 40), 'black', 'black')
    if M.q == 0:
        for j in (-2, 0, 1): [M.box((s * 38 + r.uniform(-2, 2), j * 11.2, z + .5), (13, 7, 1.0), 'rust', 'rust', rot(r.uniform(-3, 3)), .3) for s in (-1, 1)]          # chair plates still screwed on
    for j in range(5): M.snow((r.uniform(-2, 2), (j - 2) * 11.2, z - .3), 114, 9.4, 2.2, 0, (9, 3))
    M.hbox(-59, 59, -28, 28, -4, 58.6)


def bagwall(M, L, W, rows, l=30.0, w=17.0, h=9.0, core=True, lean=.8):
    r = M.r; z = -2.0; step_ = h * .93
    for i in range(rows):
        wi = W - lean * 2 * i * h * .12; li = L - i * 1.0 - (6 if i == rows - 1 else 0); two = wi > 27; n = max(2, round((li - (w * .0)) / l)); p = li / n; half = i % 2; top = i == rows - 1
        for s in ((-1, 1) if two else (0,)):
            for k in range(n + half):
                a, b = max(-li / 2, -li / 2 + (k - half * .5) * p), min(li / 2, -li / 2 + (k + 1 - half * .5) * p); y = s * (wi - w) / 2
                M.bag(((a + b) / 2, y + r.uniform(-.7, .7), z + r.uniform(-.3, .3)), (b - a) * 1.08, w * 1.04, h * 1.12 + (2 if not i else 0), 'bag%d' % pick(r, 0, 0, 1, 2), r.uniform(-4, 4) + (180 if r.random() < .5 else 0), 0, r.uniform(-1.5, 1.5)) if top or not two or k in (0, n + half - 1) else M.bag(((a + b) / 2, y + r.uniform(-.7, .7), z + r.uniform(-.3, .3)), (b - a) * 1.08, w * 1.04, h * 1.12 + (2 if not i else 0), 'bag%d' % pick(r, 0, 0, 1, 2), r.uniform(-4, 4), -s and (1 if s < 0 else -1), r.uniform(-1.5, 1.5))
        if wi > 46: [M.bag((s * (li / 2 - 9), 0, z), wi - 2 * w + 6, w, h * 1.12, 'bag%d' % pick(r, 0, 1, 2), 90 + r.uniform(-4, 4), 0) for s in (-1, 1)]
        z += step_
    top = z - step_ + h * 1.05
    if core and W > 27: M.box((0, 0, (top - 9) / 2), (L - 22, W - 22, top - 7), 'black', 'black') if W - 22 > 4 else M.box((0, 0, (top - 9) / 2), (L - 22, 4, top - 7), 'black', 'black')
    return top


def bags_a(M): t = bagwall(M, 84, 44, 7, 28); M.snow((0, 0, t - 2.0), 66, 28, 2.6, n=(8, 5), over=0); M.hull([(x, y, z) for z, x, y in ((-4, 42, 22), (t - 5, 39, 18), (t, 34, 13)) for x in (-x, x) for y in (-y, y)])


def bags_b(M): t = bagwall(M, 154, 56, 6, 34, 18, 10.6); M.snow((0, 0, t - 3.4), 132, 30, 3.8, n=(12, 5), over=0); M.hull([(x, y, z) for z, x, y in ((-4, 77, 28), (t - 5, 74, 24), (t, 68, 19)) for x in (-x, x) for y in (-y, y)])


def bagrow(M):
    """three courses for the top of a bank, 64 along"""
    if M.q == 2:                                            # sixty stand on the banks: from 1,000 u away two long bags a course are enough
        [M.box((s * 16.2 + (k % 2) * 2 - 1, 0, 3.6 + 7.9 * k), (32, 33 - k * 1.6, 7.7), 'bag%d' % ((k + (s > 0)) % 3), 'bag0', None, 0, 'z') for k in range(4) for s in (-1, 1)]; M.hull([(x, y, z) for z in (0, 32) for x in (-33, 33) for y in (-16, 16)]); return
    t = bagwall(M, 66, 36, 4, 31, 17, core=False); M.hull([(x, y, z) for z, x, y in ((-4, 33, 18), (t, 30, 14)) for x in (-x, x) for y in (-y, y)])


def ropes_over(M, G, T, L, W, xs):
    """ropes across the load, pulled down to the hem"""
    if M.q == 2: return
    for x in xs:
        side = [];
        for s in (-1, 1):
            i = min(range(G.shape[1] - 1), key=lambda k: abs(G[0, k, 0] - x) + (0 if G[0, k, 1] * s > 0 else 1e3)); side.append([G[k, i] + (0, s * .5, 0) for k in range(G.shape[0])] + [T[j, i] + (0, 0, .5) for j in range(1, T.shape[0] - 1)])
        M.rope([p for k, p in enumerate(side[0]) if k % 2 == 0] + [p for k, p in enumerate(side[1][::-1]) if k % 2 == 0], .7)


def saltsacks(M):
    """salt in white sacks on pallets, half under a sheet: 170 x 70 x 80"""
    r = M.r; pallet(M, -42, 0, 0, 80, 66); pallet(M, 42, 0, 0, 80, 66)
    for i in range(3):
        for k in range(5): x = (k - 2) * 32.4 + (3 if i % 2 else -2); [M.bag((x + r.uniform(-.8, .8), s * 24.0 + r.uniform(-.8, .8), 6 + i * 11), 33, 17.5, 12.6, 'bag3', r.uniform(-3, 3) + (180 if r.random() < .5 else 0), 0 if k in (0, 4) else 1 if s < 0 else -1) for s in (-1, 1)]
        [M.bag((s * 72, 0, 6 + i * 11), 34, 18, 12.6, 'bag3', 90 + r.uniform(-3, 3), 0) for s in (-1, 1)]
    M.box((0, 0, 24), (134, 36, 38), 'black', 'black'); hz = lambda x, y: -1.6 + 1.6 * np.cos(x * 2 * math.pi / 32.4) * np.cos(np.clip(y / 30, -1, 1) * 1.2) - 2.2 * (np.abs(x) > 60)
    G, T, al = M.tarp(168, 69, 33, 80, hz, 8, 2.2, 3.0); ropes_over(M, G, T, 168, 69, (-46, 40)); M.snow((0, 0, 77.6), 152, 56, 4.2, n=(13, 6), hf=lambda x, y: hz(x, y) + .5, over=0); M.hbox(-83, 83, -34, 34, -5, 40); M.hull([(x * a, y * a, z) for a, z in ((1, 40), (.99, 72), (.9, 80)) for x in (-83.5, 83.5) for y in (-34, 34)])


def pallet(M, x, y, z, l, w):
    r = M.r; n = max(3, int(w / 9)); 
    for k in (-1, 0, 1): M.box((x, y + k * (w / 2 - 2.4), z + 2.1), (l, 4.6, 3.4), 'board%d' % r.integers(4), 'plankend', None, .3)
    m = max(5, int(l / 9.5))
    if M.q < 2: [M.box((x + (k - (m - 1) / 2) * l / m, y, z + 4.9), (w, l / m * .8, 1.1), 'board%d' % r.integers(4), 'plankend', rot(90), 0) for k in range(m)]
    else: M.box((x, y, z + 4.9), (l, w, 1.1), 'board1', 'plankend')


def tarpload(M):
    """crates on pallets under a sheet, 124 x 56 x 120: hides a standing man"""
    r = M.r; pallet(M, -31, 0, 0, 60, 54); pallet(M, 31, 0, 0, 60, 54)
    for x, w, h in ((-31, 57, 26), (30, 59, 22)):
        M.box((x, 0, 5.5 + h / 2), (w - 3, 50, h), 'board3', 'board3')
        for s in (-1, 1): [M.box((x, s * 25.6, 8.5 + k * 8.6), (w - 1.5, 7.8, 1.2), pick(r, *GREYS), 'plankend', rot(0, 0, 90)) for k in range(2 if h < 25 else 3)]; [M.box((x + e * (w / 2 - 3.5), s * 26.6, 18), (24, 4.5, 1.2), 'board2', 'plankend', rot(0, 90) @ rot(0, 0, 90)) for e in (-1, 1)]
    hz = lambda x, y: -3.5 * step(-6, 6, x) * (x < 200) + 1.4 * np.sin(x / 10) * np.sin(y / 9) - 5 * np.clip(1 - np.abs(x - 1) / 7, 0, 1); G, T, al = M.tarp(122, 55, 20, 119, hz, 5, 3.0, 4.5); ropes_over(M, G, T, 122, 55, (-34, 32))
    M.snow((0, 0, 117.0), 106, 44, 4.4, n=(10, 6), hf=lambda x, y: hz(x, y) + .6, over=0); M.hbox(-61, 61, -27, 27, -5, 30); M.hull([(x * a, y * a, z) for a, z in ((1, 30), (.985, 108), (.88, 117)) for x in (-61, 61) for y in (-27, 27)])


def angle_iron(M, p0, p1, up, w=6.4, t=.95):
    """L section from p0 to p1; its corner line runs along the middle"""
    p0, p1 = np.array(p0, float), np.array(p1, float); d = unit(p1 - p0); s = unit(np.cross(up, d)); u = np.cross(d, s); L = np.linalg.norm(p1 - p0); R = np.stack([d, s, u], -1); c = (p0 + p1) / 2
    if M.q == 2: M.box(c + (s + u) * w * .3, (L, w * .8, w * .5), 'rust', 'rust', R @ rot(0, 0, 45), 0); return
    M.box(c + s * w * .5 - u * 0, (L, w, t), 'rust', 'rust', R, .18); M.box(c + u * w * .5, (L, t, w), 'rust', 'rust', R, .18)


def hedgehog(M):
    """three angle irons, plates and bolts at the crossing: 62 across, 57 high"""
    c = np.array((0, 0, 27.0)); D = []
    for k in range(3):
        a = 2 * math.pi * k / 3; e = np.array((math.cos(a) * .735, math.sin(a) * .735, .678)); o = np.array((-math.sin(a), math.cos(a), 0)) * 3.0; D.append((e, o)); p, q = c + o - e * 40.5, c + o + e * 42.5; angle_iron(M, p, q, (0, 0, 1.0)); s = unit(np.cross((0, 0, 1.0), e)); u = np.cross(e, s); M.hull([w + s * a_ + u * b_ for w in (p, q) for a_, b_ in ((-1, -1), (6, -1), (-1, 6), (3, 3))])
    for k in range(3):
        e, o = D[k]; e2, o2 = D[(k + 1) % 3]; n = unit(np.cross(e, e2)); R = np.stack([unit(e + e2), np.cross(n, unit(e + e2)), n], -1); m = c + n * 4.6
        if M.q < 2: M.box(m, (19, 13, .9), 'rust', 'rust', R, .2)
        if M.q == 0:
            for x, y in ((-6.5, -3.6), (6.5, -3.6), (-6.5, 3.6), (6.5, 3.6)): M.lathe([(1.25, 0), (1.25, .8), (.7, 1.1), (0, 1.1)], 6, 'rust', m + R @ (x, y, .45), R)
    if M.q == 0: M.snow(c + (0, 0, 8.6), 13, 11, 2.0, 20, (4, 4))


def panel_steel(M, c, L, H, R, ch='paint'): M.box(c, (L, H, 1.0), ch, ch, R @ rot(0, 0, 90), .2)


def booth(M):
    """passport booth, 120 x 44 x 100 (roof 104): steel frame on a concrete foot, sheet below, panes all round, sliding hatch with a shelf, lamp, sign"""
    M.box((0, 0, -1), (120, 44, 14), 'concrete', 'concrete', None, .9); g = 45.0
    for s in (-1, 1):
        for d in (-1, 1): M.box((s * 57, d * 19, 53), (94, 3.6, 3.6), 'paint', 'paint', rot(0, 90), .5)
        panel_steel(M, (0, s * 18.7, 26), 111, 39, np.eye(3)); panel_steel(M, (s * 57.0, 0, 26), 35, 39, rot(90))
        for k in range(6): M.box((-46.5 + k * 18.6, s * 19.5, 26), (35, 2.0, .7), 'paint', 'paint', rot(0, 90) @ rot(0, 0, 90), 0) if M.q < 2 else None            # pressed ribs
        for z, h in ((g + .8, 2.6), (95.5, 4.0)): M.box((0, s * 19, z), (111, 3.4, h), 'paint', 'paint', None, .4); M.box((s * 57, 0, z), (35, 3.4, h), 'paint', 'paint', rot(90), .4)
        for x in (-19, 19): M.box((x, s * 19, 70.5), (48, 2.8, 2.6), 'paint', 'paint', rot(0, 90), .3)
        for k in (-1, 0, 1): M.box((k * 37.8, s * 18.0, 70.5), (35.5, .3, 49), 'glass', 'glass', None, 0, 'xXzZ')
        M.box((s * 56, 0, 70.5), (.3, 34, 49), 'glass', 'glass', None, 0, 'yYzZ')
    M.box((0, 0, 51), (108, 34, 84), 'black', 'black')
    M.box((0, 0, 99.3), (128, 52, 3.4), 'paint', 'paint', None, .7); M.box((0, 0, 101.6), (124, 48, 1.4), 'zinc', 'zinc', None, .3); M.snow((0, 0, 102.2), 119, 44, 4.2, n=(11, 6))
    M.box((0, -23.5, 48.4), (34, 9, 1.2), 'zinc', 'zinc', None, .3)                       # shelf under the hatch
    if M.q < 2:
        [M.box((x, -21.8, 45.4), (6, 1.0, 5), 'rust', 'rust', rot(90) @ rot(0, -40)) for x in (-13, 13)]; M.box((0, -20.7, 62), (36, .8, 2.2), 'paint', 'paint', None, .2); M.box((9.5, -20.6, 55.5), (1.6, .8, 13), 'paint', 'paint')
        P = np.array([(-30, -26.3, 97.4), (30, -26.3, 97.4), (30, -26.3, 106.4), (-30, -26.3, 106.4)]); M.box((0, -25.9, 101.8), (62, .6, 10), 'paint', 'paint', None, .15); U = M.uv('signs', np.array((.02, .98, .98, .02)), np.array((.98, .98, .53, .53))); T = np.array(((0, 1, 2), (0, 2, 3))); M.add(P[T], U[T], 'hard', np.broadcast_to((0, -1.0, 0), (2, 3, 3)))
        M.lathe([(4.6, 0), (4.2, 1.2), (1.2, 3.6), (1.2, 5)], 12, 'zinc', (44, -23.6, 91.5)); M.box((44, -21.2, 95), (1.4, 5, 1.4), 'rust', 'rust')
        M.box((57.2, 0, 47), (1.1, 25, 81), 'paint', 'paint', None, .3); M.box((58.0, 0, 70), (.3, 17, 32), 'glass', 'glass', None, 0, 'yYzZx'); M.tube((58.8, 9, 44), (58.8, 9, 49), .55, n=6, side='zinc', cap='zinc', rep=0); [M.box((58.1, -12.4, z), (1.0, 1.2, 5), 'rust', 'rust') for z in (18, 50, 80)]
    M.hbox(-60, 60, -22, 22, -7, 98); M.hbox(-64, 64, -26, 26, 98, 103); M.skirt(120, 44, 6, 3.6)


def phone(M):
    """telephone box, 48 x 48 x 116: four posts, bars over the panes, roof with an edge; the paint takes the side's colour"""
    M.box((0, 0, -2), (47, 47, 12), 'concrete', 'concrete', None, .8)
    for a in (0, 90, 180, 270):
        R = rot(a); M.box(R @ (21.4, 21.4, 55), (104, 4.0, 4.0), 'paint', 'paint', R @ rot(0, 90), .6)
        for z, h in ((7, 7), (31, 2.4), (57, 1.6), (80, 1.6), (99, 3.4)): M.box(R @ (0, -21.6, z), (39, 2.6 if h > 2 else 1.8, h), 'paint', 'paint', R, .3 if h > 2 else 0)
        if a != 180: M.box(R @ (0, -20.6, 56), (39, .3, 86), 'glass', 'glass', R, 0, 'xXzZY'); M.box(R @ (0, -21.4, 65), (66, 1.6, 1.6), 'paint', 'paint', R @ rot(0, 90)) if M.q < 2 else None
        else: M.box(R @ (0, -21.0, 54), (39, 1.0, 90), 'paint', 'paint', R, 0)
        P = np.array([R @ q for q in ((-18.5, -23.5, 102.2), (18.5, -23.5, 102.2), (18.5, -23.5, 110), (-18.5, -23.5, 110))]); U = M.uv('signs', np.array((.12, .88, .88, .12)), np.array((.47, .47, .03, .03))); T = np.array(((0, 1, 2), (0, 2, 3))); M.add(P[T], U[T], 'hard', np.broadcast_to(R @ (0, -1.0, 0), (2, 3, 3)))
    M.box((0, 0, 53), (38, 38, 92), 'black', 'black'); M.box((0, 0, 106), (46.6, 46.6, 10), 'paint', 'paint', None, .7); M.box((0, 0, 112), (50, 50, 3), 'paint', 'paint', None, 1.0)
    if M.q < 2: M.tube((13, -24, 50), (13, -24, 62), .8, n=8, side='zinc', cap='zinc', rep=0); [M.box((13, -23, z), (1.4, 2.4, 1.4), 'zinc', 'zinc') for z in (51, 61)]; M.box((-19.4, -23.1, 80), (1.2, 1.2, 6), 'rust', 'rust'); M.box((-19.4, -23.1, 26), (1.2, 1.2, 6), 'rust', 'rust')
    M.snow((0, 0, 113.4), 47, 47, 4.4, n=(7, 7)); M.hbox(-23.5, 23.5, -23.5, 23.5, -7, 111); M.hbox(-25, 25, -25, 25, 111, 115); M.skirt(46, 46, 6, 3.6)


def tractor(M):
    """small farm tractor of the fifties, 130 x 60, bonnet 58, wheel and exhaust to 84; +x = front. The paint takes the colour"""
    for s in (-1, 1): M.wheel((-32, s * 22.2, 25), 27, 13, .52); M.wheel((44, s * 20, 14.4), 15.6, 7.5, .52, steer=8)
    G = [];                                                                    # bonnet: a rounded box drawn out towards the grille
    for x, w, z0, z1 in ((-10, 11.5, 33, 58), (0, 11.5, 31, 58.5), (30, 10.6, 30, 57), (52, 9.8, 28, 55), (57, 9.0, 29, 52.5)): G.append([(x, w * a, z0 + (z1 - z0) * b) for a, b in ((-1, 0), (-1, .45), (-.97, .78), (-.72, .96), (0, 1), (.72, .96), (.97, .78), (1, .45), (1, 0))])
    G = np.array(G, float); G = G[::2] if M.q == 2 else G; n = G.shape[1]; U = np.stack(np.broadcast_arrays(((G[..., 0] + 12) / 70 * .95), (.93 - .6 * (1 - np.abs(np.linspace(-1, 1, n))) ** .8)[None]), -1); M.quads(G, U, 'paint', 50); e = G[-1]; c = e.mean(0); P = np.array([(c, e[i], e[(i + 1) % n]) for i in range(n)]); P = P if np.cross(P[0, 1] - P[0, 0], P[0, 2] - P[0, 0])[0] > 0 else P[:, ::-1]; u = np.stack([(P[..., 1] + 10) / 20, 1 - (P[..., 2] - 28) / 26], -1); M.add(P, M.uv('grille', np.clip(u[..., 0], 0, 1), np.clip(u[..., 1], 0, 1)), 'hard')
    M.box((12, 0, 27), (92, 11, 12), 'rust', 'rust', None, .8); M.box((-30, 0, 30), (34, 20, 22), 'paint', 'paint', None, 1.2); M.box((44, 0, 15.5), (5, 32, 4), 'rust', 'rust', None, .5); M.tube((-32, -17, 25), (-32, 17, 25), 6, n=10, side='rust', cap='rust', rep=0); M.box((-52, 0, 20), (10, 4, 3), 'rust', 'rust')
    M.box((30, 10.4, 38), (24, 1.2, 9), 'louvre', 'louvre'); M.box((30, -10.4, 38), (24, 1.2, 9), 'louvre', 'louvre')
    for s in (-1, 1):                                                          # mudguards over the big wheels
        t = np.radians(np.linspace(20, 172, (9, 6, 4)[M.q])); q = np.stack([-32 + 29.8 * np.cos(t), 0 * t, 25 + 29.8 * np.sin(t)], -1); a = np.stack([q + (0, s * y, 0) for y in (15.0, 29.5)]); U = np.stack(np.broadcast_arrays(np.linspace(0, .8, len(t))[None], np.array((.47, .03))[:, None]), -1); M.quads(a, U, 'paint', 60, flip=s < 0); M.quads(a - (0, 0, .5), U, 'rust', 60, flip=s > 0)
        ring = q + (0, s * 15.0, 0); cc = np.array((-32, s * 15.0, 40.0)); P = np.stack([np.broadcast_to(cc, (len(t) - 1, 3)), ring[:-1], ring[1:]], 1); u = np.stack([(P[..., 0] + 62) / 62, 1 - (P[..., 2] - 25) / 34], -1)
        for f in (1, -1): M.add(P if f == s * -1 else P[:, ::-1], M.uv('paint', *(np.clip((u if f == s * -1 else u[:, ::-1])[..., i], 0, 1) for i in (0, 1))), 'hard')
        if M.q < 2: M.lathe([(4.6, 0), (4.8, 2.2), (3.2, 5), (0, 6.4)], 12, 'paint', (47, s * 13.6, 50), rot(0, -90)); M.disc((47.1, s * 13.6, 50), 4.5, np.stack([(0, 1.0, 0), (0, 0, 1.0), (1.0, 0, 0)], -1), 'lamp0', 14); M.box((-8, s * 15, 22), (20, 11, 1.4), 'rust', 'rust', None, .3)
    M.lathe([(0, 0), (8, 0), (9.5, 2), (10, 4.5), (8.6, 5.2), (5, 3.2), (0, 2.8)], 14, 'rust', (-34, 0, 45.5)); M.box((-34, 0, 43), (3, 3, 8), 'rust', 'rust'); M.box((-43.5, 0, 53.5), (1.2, 17, 10), 'rust', 'rust', rot(0, -12), .4)
    if M.q < 2:
        c, R = np.array((-13, 0, 66.0)), rot(0, 32); t = np.linspace(0, 2 * math.pi, (13, 9)[M.q]); [M.tube(c + R @ (8.6 * math.cos(a), 8.6 * math.sin(a), 0), c + R @ (8.6 * math.cos(b), 8.6 * math.sin(b), 0), .75, n=5, side='black', cap='black', caps=(0, 0), rep=0) for a, b in zip(t, t[1:])]; [M.box(c, (17, 1.2, .6), 'zinc', 'zinc', R @ rot(a)) for a in (0, 60, 120)]; M.tube(c, (-4, 0, 53), .9, n=6, side='rust', cap='rust', rep=0)
    M.tube((22, 6, 56), (22, 6, 76), 1.7, n=10, side='rust', cap='black', rep=0); M.lathe([(2.0, 0), (3.1, 2), (3.1, 11), (1.6, 13)], 10, 'rust', (22, 6, 62)); M.tube((8, -5, 57), (8, -5, 66), 1.6, n=8, side='rust', cap='rust', rep=0); M.lathe([(3.8, 0), (3.8, 2.4), (0, 4)], 10, 'paint', (8, -5, 66))
    M.snow((22, 0, 57.0), 58, 14, 2.2, n=(7, 5), hf=lambda x, y: -.02 * y * y - .05 * np.maximum(0, x)); M.snow((-34, 0, 48.8), 13, 13, 2.6, n=(4, 4)); [M.snowbar((-46, s * 22, 25 + 27), (-20, s * 22, 25 + 27.4), 2.5, 1.8, 80) for s in (-1, 1)]
    M.hull([(x, y, z) for x, z in ((-60, 10), (-60, 42), (-44, 54), (-20, 54), (-5, 38), (-5, 10)) for y in (-29.5, 29.5)]); M.hbox(-10, 57, -12, 12, 8, 57); M.hbox(29, 59, -24, 24, 0, 29); M.hbox(-45, -24, -9, 9, 44, 62)


def loader_e(M):
    """small wheel loader of the eastern sort: square bonnet, cab of flat sheets and panes, straight arms, shovel carried low; 218 x 88, roof 109; +x = front. The paint takes the colour"""
    P_ = 'paint'
    for x in (-62, 42): [M.wheel((x, s * 34.5, 21.6), 23.4, 17, .50) for s in (-1, 1)]; M.tube((x, -27, 21.6), (x, 27, 21.6), 6.4, n=10, side='rust', cap='rust', rep=0)
    M.box((-58, 0, 31), (92, 34, 15), 'rust', 'rust'); M.box((36, 0, 31), (74, 30, 15), 'rust', 'rust'); M.box((-9, 0, 29), (14, 13, 20), 'black', 'black')
    for x in (-62, 42) if M.q < 2 else ():                                    # the tyre's inner wall down to the rim: without it one looks through the wheel
        for s in (-1, 1): t = np.linspace(0, 2 * math.pi, 15); G = np.stack([np.stack([x + 11.75 * np.cos(t), np.full(15, s * (34.5 + e)), 21.6 + 11.75 * np.sin(t)], -1) for e in (8.5, 6.2)]); M.quads(G, np.stack(np.broadcast_arrays(np.linspace(0, 1, 15)[None], np.array((.1, .3))[:, None]), -1), 'black', 80, flip=s < 0)          # two frames and the joint between them
    M.box((-99, 0, 33), (15, 80, 24), P_, P_, None, 1.4); M.box((-107.2, 0, 27), (2.6, 14, 6), 'rust', 'rust', None)          # counterweight, towing jaw
    M.box((-64, 0, 55), (62, 50, 33), P_, P_, None, 1.6); M.box((-96.2, 0, 57), (3.2, 42, 24), 'grille', 'grille', None); M.box((-64, 0, 72.4), (56, 30, 2.2), P_, P_, None, .5) if M.q < 2 else None          # bonnet with a raised lid
    for s in (-1, 1):
        [M.box((x, s * 25.4, 57), (22, 1.2, 19), 'louvre', 'louvre', None, 0, 'y' if s > 0 else 'Y') for x in (-80, -54)] if M.q < 2 else None; M.box((-62, s * 35, 47.2), (58, 19, 1.8), P_, P_); M.box((-90.4, s * 35, 39.6), (1.8, 19, 16), P_, P_) if M.q < 2 else None; M.box((42, s * 34, 47.0), (46, 18, 1.8), P_, P_, None); M.box((18.6, s * 34, 40), (1.8, 18, 15), P_, P_) if M.q < 2 else None          # guards of flat sheet
        M.box((-106.8, s * 32, 37), (1.4, 8, 5), 'lamp1', 'lamp1') if M.q < 2 else None
    # cab
    x0, x1, w, z0, z1 = -33.0, 13.0, 27.0, 36.0, 105.0; c = (x0 + x1) / 2; l = x1 - x0; M.box((c, 0, 47), (l, 2 * w, 23), P_, P_, None, 1.0); M.box((c, 0, 80), (l - 5, 2 * w - 5, 44), 'black', 'black')
    for sx in (x0 + 2, x1 - 2, c + 3)[:2 if M.q == 2 else 3]: [M.box((sx, s * (w - 1.6), 81), (48, 3.6, 3.6), P_, P_, rot(0, 90)) for s in (-1, 1)]
    for s in (-1, 1): M.box((c, s * (w - 1.2), 60), (l, 2.8, 4), P_, P_) if M.q < 2 else None; M.box((c, s * (w - 1.2), 103), (l, 2.8, 4), P_, P_) if M.q < 2 else None; [M.box((a, s * (w - 2.0), 81.4), (b, .4, 39), 'glass', 'glass', None, 0, 'xXzZ' + ('y' if s > 0 else 'Y')) for a, b in ((-19.6, 18.6), (2.2, 15.4))]
    for sx, e in ((x0 + 1.6, -1), (x1 - 1.6, 1)): M.box((sx, 0, 60), (2.8, 2 * w - 6, 4), P_, P_) if M.q < 2 else None; M.box((sx, 0, 103), (2.8, 2 * w - 6, 4), P_, P_) if M.q < 2 else None; M.box((sx, 0, 81.4), (.4, 2 * w - 8, 39), 'glass', 'glass', None, 0, 'yYzZ' + ('x' if e > 0 else 'X')); M.box((sx, 0, 81.4), (2.2, 1.8, 40), P_, P_, None) if e < 0 else None
    M.box((c + 1, 0, 107.4), (l + 9, 2 * w + 6, 3.4), P_, P_, None, 1.0); M.snow((c + 1, 0, 108.9), l + 4, 2 * w + 1, 3.0, n=(6, 6)); M.snow((-65, 0, 73.3), 57, 44, 3.0, n=(7, 5), hf=lambda x, y: -1.4 * (np.abs(y) > 15.5)); M.snow((-99.4, 0, 44.8), 12, 74, 2.4, n=(3, 7), over=0) if M.q < 2 else None
    for s in (-1, 1) if M.q < 2 else (): M.snow((-61, s * 35, 48.0), 52, 15, 2.2, n=(6, 3), over=0); M.snow((42, s * 34, 47.8), 40, 14, 2.2, n=(5, 3), over=0)
    if M.q < 2:
        for s in (-1, 1):
            M.lathe([(4.2, 0), (4.4, 2), (3.0, 4.6), (0, 5.6)], 12, P_, (12.6, s * 21, 99), rot(0, -90)); M.disc((13.0, s * 21, 99), 4.1, np.stack([(0, 1.0, 0), (0, 0, 1.0), (1.0, 0, 0)], -1), 'lamp0', 14)
            [M.box((c + 4, s * (w + 3.4), z), (14, 7, 1.4), 'rust', 'rust', None) for z in (20, 31)]; [M.box((c + 4 + e * 6.4, s * (w + 1.2), 29), (24, 1.8, 1.4), 'rust', 'rust', rot(0, 90)) for e in (-1, 1)]; M.tube((c + 17, s * (w + 1.2), 64), (c + 17, s * (w + 1.2), 96), .7, n=6, side='zinc', cap='zinc', rep=0)          # steps, hand rail
            M.tube((x1 - 2, s * w, 96), (x1 + 4, s * (w + 8), 96), .6, n=5, side='black', cap='black', rep=0); M.box((x1 + 4, s * (w + 8.5), 91), (1.2, 6, 11), 'black', 'black', None)
        M.tube((-52, 17, 72), (-52, 17, 98), 2.2, n=10, side='rust', cap='black', rep=0); M.lathe([(3.0, 0), (3.9, 1.6), (3.9, 13), (2.4, 15)], 10, 'rust', (-52, 17, 76)); M.lathe([(4.4, 0), (4.4, 6), (5.0, 6.4), (0, 9)], 10, 'black', (-76, -14, 73))
    # tower, arms, rams, shovel
    for s in (-1, 1):
        M.box((26, s * 13.5, 53), (13, 5, 32), P_, P_, None, .6); a, b, e = np.array((25.0, s * 19.0, 66)), np.array((60.0, s * 19.0, 58)), np.array((84.0, s * 19.0, 21)); d = b - a; M.box((a + b) / 2, (np.linalg.norm(d) + 8, 4.6, 10), P_, P_, rot(0, math.degrees(math.atan2(d[2], d[0])))); d = e - b; M.box((b + e) / 2, (np.linalg.norm(d) + 7, 4.6, 9), P_, P_, rot(0, math.degrees(math.atan2(d[2], d[0]))))
        if M.q == 2: continue
        M.tube((25, s * 19, 66), (25, s * 11, 66), 3.2, n=8, side='rust', cap='rust', rep=0); M.tube((24, s * 19, 42), (46, s * 19, 53), 2.9, n=9, side='rust', cap='rust', rep=0); M.tube((44, s * 19, 52), (57, s * 19, 57.6), 1.6, n=8, side='zinc', cap='zinc', rep=0)
    if M.q < 2: M.box((58, 0, 57), (6, 40, 6), P_, P_, None); M.tube((27, 0, 68), (52, 0, 62), 3.0, n=9, side='rust', cap='rust', rep=0); M.tube((50, 0, 62.4), (72, 0, 50), 1.7, n=8, side='zinc', cap='zinc', rep=0); M.box((79, 0, 41), (4.6, 5, 24), P_, P_, None)
    q = np.array([(109, 6.0), (92, 4.0), (84, 7.5), (80, 15), (80.5, 30), (86, 42)], float); inn = np.array([(88, 40), (83.4, 29), (83.2, 16.5), (87, 10.4), (93, 7.2), (107, 7.6)], float); W = 44.0          # outer skin from the edge round the back to the upper lip, then the inside
    for z, sg in ((q, 1), (inn, 1)):
        l_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(z, axis=0), axis=1))]) / 60; G = np.stack([np.stack([z[:, 0], np.full(len(z), y), z[:, 1]], -1) for y in (-W, W)]); U = np.stack(np.broadcast_arrays(np.array((.03, .95))[:, None], (.04 + .5 * l_)[None]), -1); M.quads(G, U, 'rust', 40, flip=True)
    for s in (-1, 1):                                                          # cheeks
        f = np.concatenate([q, [(104, 30)]]); cc = f.mean(0); n = len(f)
        for y, d in ((s * W, s), (s * (W - 1.6), -s)):
            T = np.array([[(cc[0], y, cc[1]), (f[i][0], y, f[i][1]), (f[(i + 1) % n][0], y, f[(i + 1) % n][1])] for i in range(n)]); T = T if np.cross(T[0, 1] - T[0, 0], T[0, 2] - T[0, 0])[1] * d > 0 else T[:, ::-1]; M.add(T, M.uv('rust', (T[..., 0] - 78) / 70 + .2, .9 - T[..., 2] / 60), 'hard')
    M.box((87.0, 0, 41.4), (3.4, 2 * W, 2.6), 'rust', 'rust', None); M.box((106, 0, 6.8), (8, 2 * W, 1.8), 'zinc', 'zinc', None); [M.box((110, y, 6.4), (8, 4.4, 2.2), 'zinc', 'zinc', None) for y in np.linspace(-38, 38, 7)] if M.q < 2 else None
    M.snow((95, 0, 9.5), 20, 82, 7.0, n=(4, 7), over=0, hf=lambda x, y: -.12 * x)
    M.hbox(-107, -33, -40, 40, 8, 73); M.hbox(-35, 16, -28, 28, 8, 109); M.hbox(16, 66, -42, 42, 0, 48); M.hbox(16, 64, -22, 22, 44, 71); M.hull([(x, y, z) for x, z in ((64, 48), (80, 42), (88, 42), (112, 6), (84, 5), (66, 20)) for y in (-44, 44)])


STOCKMESH = os.environ.get('COLDFRONT_STOCKMESH', 'D:/work/warfare3/gen/town/tex/cache/meshes.json')          # stock models decoded by test/gen/view_town.py; stays on the PC


def loadsnow(M): snowof(M, ['models/props/dust_massive/front_loader/front_loader_%s.vmdl' % n for n in ('back', 'front')], (3.4, 5.2, 9.0))


# parked vehicles and rail cars of the game's own: model name -> (bodies whose tops carry the snow, sizes of the net for near, middle and far, least height of a top)
SNOWED = {'snow_bus': (['vehicles/bus_01/bus_01_exterior'], (4.6, 7.4, 12.5), 60), 'snow_van': (['props_vehicles/van'], (4.0, 6.4, 10.5), 30), 'snow_lorry': (['vehicles/truck_large_01/truck_large_01', 'vehicles/truck_large_01/truck_large_trailer_01'], (4.6, 7.4, 12.5), 34),
    'snow_car1': (['props_vehicles/cara_82hatchback', 'props_vehicles/cara_82hatchback_glass'], (3.6, 5.8, 9.5), 24),
    'snow_loco': (['props/de_train/hr_train_s2/train_railcars/train_locomotive_shunter_01'], (5.6, 9.0, 15.5), 60), 'snow_coach': (['props/de_train/hr_train_s2/train_railcars/train_railcar_passenger_wagon_01_color_01'], (6.6, 10.5, 18.0), 100), 'snow_frta': (['props/de_train/hr_t/train_car_a/train_car_a'], (6.6, 10.5, 18.0), 60), 'snow_frtb': (['props/de_train/hr_t/train_car_d/train_car_d'], (6.6, 10.5, 18.0), 60)}
def _snowed(k): return lambda M: snowof(M, ['models/%s.vmdl' % q for q in SNOWED[k][0]], SNOWED[k][1], SNOWED[k][2])
globals().update({k: _snowed(k) for k in SNOWED})


def snowof(M, names, cells, least=30.0):
    """only snow: what lies on the flat tops of stock models that share one origin, found on their own surface from above"""
    g = cells[M.q]; J = json.load(open(STOCKMESH)); T = []
    for n in names:
        for m in J[n]['meshes']: T.append(np.array(m['P'], float).reshape(-1, 3)[np.array(m['I'], int).reshape(-1, 3)])
    T = np.concatenate(T); lo = T.min((0, 1)) - 2 * g; nx, ny = (np.ptp(T[..., :2], (0, 1)) / g + 5).astype(int); Z = np.full((nx, ny), -1e9); F = np.zeros((nx, ny)); nn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nn = nn[:, 2] / np.maximum(np.linalg.norm(nn, axis=1), 1e-9)
    for t, up in zip(T, np.abs(nn)):
        a, b = np.floor((t[:, :2].min(0) - lo[:2]) / g - .5).astype(int), np.ceil((t[:, :2].max(0) - lo[:2]) / g + .5).astype(int); i, j = np.meshgrid(np.arange(a[0], b[0] + 1), np.arange(a[1], b[1] + 1), indexing='ij'); x, y = lo[0] + (i + .5) * g, lo[1] + (j + .5) * g
        d = (t[1, 1] - t[2, 1]) * (t[0, 0] - t[2, 0]) + (t[2, 0] - t[1, 0]) * (t[0, 1] - t[2, 1])
        if abs(d) < 1e-6: continue
        u = ((t[1, 1] - t[2, 1]) * (x - t[2, 0]) + (t[2, 0] - t[1, 0]) * (y - t[2, 1])) / d; v = ((t[2, 1] - t[0, 1]) * (x - t[2, 0]) + (t[0, 0] - t[2, 0]) * (y - t[2, 1])) / d; ok = (u >= -.01) & (v >= -.01) & (u + v <= 1.01); z = u * t[0, 2] + v * t[1, 2] + (1 - u - v) * t[2, 2]; i, j, z = i[ok], j[ok], z[ok]; w = z > Z[i, j]; Z[i[w], j[w]] = z[w]; F[i[w], j[w]] = up
    ok = (Z > least) & (F > .80); step_ = np.maximum(nd.maximum_filter(np.where(ok, Z, -1e9), 3) - Z, 0) < 2.4 * g; ok = nd.binary_opening(ok & step_, np.ones((2, 2))); lab, k = nd.label(ok); size = nd.sum(ok, lab, np.arange(k + 1)) * g * g; ok = size[lab] > 170; ok &= lab > 0
    dist = nd.distance_transform_edt(np.pad(ok, 1))[1:-1, 1:-1]; C = np.zeros((nx + 1, ny + 1)); n = np.zeros_like(C); full = np.zeros_like(C); D = np.zeros_like(C)
    for a in (0, 1):
        for b in (0, 1): s = np.s_[a:nx + a, b:ny + b]; C[s] += np.where(ok, Z, 0); n[s] += ok; D[s] = np.maximum(D[s], dist * ok)
    C = C / np.maximum(n, 1); rim = n < 4; X, Y = np.meshgrid(lo[0] + np.arange(nx + 1) * g, lo[1] + np.arange(ny + 1) * g, indexing='ij'); lump = 1 + .22 * np.sin(X / 7.3 + 1) * np.sin(Y / 9.1 + 2) + .10 * np.sin(X / 3.1) * np.sin(Y / 3.7); H = np.where(rim, -.5, (2.4 + 2.2 * (1 - np.exp(-np.maximum(0, D - 1) * g / 6.0))) * lump); V = np.stack([X, Y, C + H], -1)
    i, j = np.nonzero(ok); c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]; Q = np.stack([V[a, b] for a, b in c], 1); P = np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])
    gx, gy = np.gradient(np.where(n > 0, V[..., 2], np.nan), g); N_ = unit(np.stack([-np.nan_to_num(gx), -np.nan_to_num(gy), np.ones_like(gx)], -1)); q = np.stack([N_[a, b] for a, b in c], 1); NN = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); M.add(P, P[..., :2] / 256, 'snow', NN); M.hbox(-1, 1, -31, -29, 60, 62)


def marker(M):
    """roadside post of 1987: white, a black band aslant with a reflector, 40 high, snow on its head"""
    b = (.5, 0, 0)[M.q]; M.box((0, 0, 12), (4.6, 3.4, 36), 'paint', 'paint', None, b); M.box((0, 0, 33.4), (4.5, 3.3, 6.8), 'black', 'black', None, 0); M.box((0, 0, 38.6), (4.6, 3.4, 3.6), 'paint', 'paint', None, b)
    if M.q < 2: [M.box((s * 2.3, 0, 33.4), (.4, 1.7, 4.6), 'salt', 'salt', None, 0) for s in (-1, 1)]
    if M.q < 2: M.snow((0, 0, 40.2), 5.0, 3.8, 2.0, 0, (4, 3) if M.q == 0 else (2, 2), over=0)
    M.hbox(-2, 2, -1.5, 1.5, 0, 40)


def trailer(M):
    """farm trailer on rubber tyres, 160 x 62, bed at 34, sides to 52"""
    r = M.r; z = 34.0
    for x in (-46, 46): [M.wheel((x, s * 23.5, 13.6), 14.6, 8, .54) for s in (-1, 1)]; M.tube((x, -22, 13.6), (x, 22, 13.6), 1.8, n=8, side='rust', cap='rust', rep=0); [M.box((x, s * 14, 20), (22, 2.4, 3), 'rust', 'rust', None, .3) for s in (-1, 1)]
    for y in (-14, 14): M.box((0, y, 25.6), (150, 4.4, 7), 'beam2', 'bend0', None, .6)
    for x in (-70, -35, 0, 35, 70): M.box((x, 0, 30.6), (58, 4, 3.4), 'beam0', 'bend1', rot(90), .3)
    for k in range(6): M.box((0, (k - 2.5) * 9.9, z - 1.0), (156, 9.5, 1.6), GREYS[k % 4], 'plankend')
    for s in (-1, 1):
        for k in range(2): M.box((0, s * 30.0, z + 4.6 + k * 9.0), (157, 8.6, 1.5), 'paint%d' % k, 'plankend', rot(0, 0, 90), .3); M.box((s * 78.6, 0, z + 4.6 + k * 9.0), (59, 8.6, 1.5), 'paint%d' % (1 - k), 'plankend', rot(90) @ rot(0, 0, 90), .3)
        for x in (-76, -25, 25, 76): M.box((x, s * 31.0, z + 7), (22, 3.2, .8), 'rust', 'rust', rot(0, 90) @ rot(0, 0, 90))
    M.box((-90, 0, 21), (26, 3.4, 3.0), 'rust', 'rust', rot(0, 9), .3) if False else None; M.box((0, 0, 27), (140, 30, 8), 'black', 'black'); M.snow((0, 0, z), 150, 56, 3.2, n=(12, 6)) ; M.hbox(-79, 79, -31, 31, 24, 52); [M.hbox(x - 14, x + 14, -28, 28, -2, 28) for x in (-46, 46)]


def spokewheel(M, c, r, w=4.0):
    """wooden wheel with an iron tyre, axle along y"""
    c = np.array(c, float); n = (20, 12, 8)[M.q]; t = np.linspace(0, 2 * math.pi, n + 1)
    for prof, ch in ((((r, -w / 2), (r, w / 2)), 'rust'), (((r - 3.6, w / 2), (r - 3.6, -w / 2)), 'board3')): G = np.stack([np.stack([a * np.cos(t), np.full(n + 1, y), a * np.sin(t)], -1) for a, y in prof]) + c; M.quads(G, np.stack(np.broadcast_arrays(np.linspace(0, .9, n + 1)[None], np.array((.1, .3 if ch == 'rust' else .9))[:, None]), -1), ch, 50)
    for s in (-1, 1): G = np.stack([np.stack([a * np.cos(t), np.full(n + 1, s * w / 2), a * np.sin(t)], -1) for a in (r, r - 3.6)]) + c; M.quads(G, np.stack(np.broadcast_arrays(np.linspace(0, .9, n + 1)[None], np.array((.05, .9))[:, None]), -1), 'board3', 50, flip=s < 0)
    if M.q < 2: [M.box(c + (math.cos(a) * r * .5, 0, math.sin(a) * r * .5), (r * .82, 1.9, 2.4), 'board3', 'plankend', rot(0, math.degrees(a))) for a in np.arange(10) * math.pi / 5 + .1]
    else: M.box(c, (r * 1.7, 1, r * .5), 'board3', 'board3'); M.box(c, (r * .5, 1, r * 1.7), 'board3', 'board3')
    M.tube(c - (0, w * .9, 0), c + (0, w * .9, 0), 3.4, n=10, side='board3', cap='rust', rep=1)


def haywagon(M):
    """rack wagon loaded high with hay, 112 x 54 x 120: nothing can be seen through it from the bed up"""
    r = M.r; z = 33.0
    for x, R in ((-34, 17.5), (32, 14.5)): [spokewheel(M, (x, s * 24.0, R - .5), R) for s in (-1, 1)]; M.box((x, 0, R - .5), (44, 4.4, 4.4), 'beam0', 'bend0', rot(90), .5); M.box((x, 0, (R + z - 6) / 2 + 3), (40, 6, max(4, z - R - 4)), 'beam1', 'bend1', rot(90), .4)
    for y in (-9, 9): M.box((0, y, z - 4.5), (108, 4, 5), 'beam2', 'bend0', None, .5)
    M.box((0, 0, z - 1), (106, 36, 2), 'board1', 'plankend'); lean = 10.0
    for s in (-1, 1):                                                          # ladders leaning out
        R = rot(0, 0, -s * lean); b = np.array((0, s * 17.4, z)); f = lambda x, h: b + R @ (x, 0, h)
        for h in (3, 40): M.box(f(0, h), (110, 2.6, 3.2), 'board3', 'plankend', R, .4)
        n = 9 if M.q == 0 else 5
        for k in range(n): x = -52 + k * 104 / (n - 1); M.tube(f(x, 0), f(x, 45), 1.1, .9, 6, 0, 'board2', 'plankend', rep=1)
    a = (38, 20, 10)[M.q]; K = np.concatenate([np.linspace(0, .70, (10, 6, 4)[M.q]), np.linspace(.70, 1, (9, 5, 3)[M.q])[1:]]); b = len(K) - 1; f = r.uniform(0, 6.28, 12); th = np.linspace(0, 2 * math.pi, a + 1); G = []          # the hay: forkful on forkful, widest over the ladders' top; a man sat up there and left his hollow
    lumps = lambda x, y, h, s: 2.0 * np.sin(x / 13 + f[4 + s]) * np.sin(h / 9 + y / 15 + f[5]) + 1.5 * np.sin(x / 6.1 - h / 5.3 + f[6 + s]) + 1.1 * np.sin(y / 4.1 + h / 3.7 + x / 9 + f[7])
    for k in K:
        kn = (0, .15, .5, .7, .86, 1); h = np.interp(k, kn, (z, z + 14, z + 48, z + 70, z + 82, 116.5)); w = np.interp(k, kn, (16.2, 19, 24.2, 23.4, 15.5, .1)); l = np.interp(k, kn, (51, 52.5, 53.6, 51, 41, .1)); e = 1 / np.maximum(np.abs(np.cos(th)) ** 5 + np.abs(np.sin(th)) ** 5, 1e-9) ** .2; x, y = l * e * np.cos(th), w * e * np.sin(th); up = np.clip((k - .6) / .3, 0, 1); g = 1 + lumps(x, y, h, 0) * min(1, .25 + k * 3) * (1 - up * .6) / 38 - .05 * abs(math.sin((h - z) / 16 * math.pi)) * (k < .75)
        zz = h + up * 1.1 * lumps(x, y, x * .4, 1) - 13 * np.exp(-(((x + 17) / 13) ** 2 + (y / 11) ** 2) ** 1.5) * up; G.append(np.stack([np.clip(x * g, -55.4, 55.4), np.clip(y * g, -26.6, 26.6), zz], -1))
    G = np.array(G); G[:, -1] = G[:, 0]; G[-1] = G[-1].mean(0); al = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G[b // 2], axis=0), axis=1))]); up = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1))]); al = there_back(al, 44.0)          # by the true way round and up, 44 u a picture: straws keep their length
    nn = grid_normals(G); n0 = len(M.P)
    for j in range(b):
        v0 = up[j] / 44; dv = min(.98, (up[j + 1] - up[j]) / 44); o = min(.99, max(dv + .01, .99 - v0 % 1)); far = K[j] >= .85; U = np.stack(np.broadcast_arrays((al * (.5 if far else 1.0) + (.2 * (j % 3) if far else 0))[None], np.array((o, o - dv))[:, None]), -1); M.quads(G[j:j + 2], U, 'hay', 85, flip=True, N=nn[j:j + 2])
    F, S_ = (top_map(np.concatenate(M.P[n0:]), v)[0] for v in (.8, 5.0))
    if M.q < 2:
        def patch(p, d, l, w, o, lift=1.0):                                      # Valve's frayed straw patch: middle p, drawn out along d, its face towards o
            o = unit(np.array(o, float)); d = unit(np.array(d, float) - o * (np.array(d, float) @ o)); s = np.cross(o, d); p = np.array(p, float) + o * lift; q = np.array([p - s * w / 2 - d * l / 2, p + s * w / 2 - d * l / 2, p + s * w / 2 + d * l / 2, p - s * w / 2 + d * l / 2]); q[:, 0] = np.clip(q[:, 0], -59, 59); q[:, 1] = np.clip(q[:, 1], -29.5, 29.5); u = np.roll(np.array([(0, 1), (1, 1), (1, 0), (0, 0)], float), r.integers(4), 0); T = np.array(((0, 1, 2), (0, 2, 3))); M.add(q[T], u[T], 'straw', np.broadcast_to(unit(o + (0, 0, .4)), (2, 3, 3)))
        n = (64, 22)[M.q]
        for k in range(n):                                                       # lapped over the sides like shingles, their lower ends standing off
            i = min(b - 2, int(np.searchsorted(K, r.uniform(.18, .92)))); j = int((k + r.random()) / n * a) % a; p, o = G[i, j], nn[i, j]; patch(p, (r.uniform(-.5, .5), r.uniform(-.2, .2), -1.0), r.uniform(20, 30), r.uniform(18, 27), o + np.array((0, 0, r.uniform(.05, .5))), r.uniform(.4, 1.6))
        for k in range((30, 10)[M.q]):                                            # ragged against the sky: standing in the crown and on its rim
            a_ = r.uniform(0, 6.28); e = r.uniform(.35, .95); x, y = 44 * e * math.cos(a_), 15.5 * e * math.sin(a_); y_ = r.uniform(0, 6.28); patch((x, y, F(x, y) - r.uniform(1.5, 5)), (r.uniform(-.6, .6), r.uniform(-.6, .6), 1), r.uniform(13, 20), r.uniform(16, 26), (math.cos(y_), math.sin(y_), r.uniform(-.3, .6)), 0)
        for k in range((26, 8)[M.q]):                                            # pressed out between the rungs, hanging over the rails
            s = 1 if k % 2 else -1; h = r.uniform(4, 44); patch((-50 + 100 * (k + .5) / (26, 8)[M.q] + r.uniform(-2, 2), s * (18.0 + h * .176 + 1.6), z + h - 4), (r.uniform(-.4, .4), s * r.uniform(-.1, .4), -1), r.uniform(15, 24), r.uniform(9, 14), (r.uniform(-.4, .4), s, r.uniform(-.1, .4)), 0)
        x, y = np.meshgrid(np.linspace(-42, 42, (22, 10)[M.q]), np.linspace(-15, 15, (9, 5)[M.q]), indexing='ij'); rim = np.maximum(np.abs(x) / 42, np.abs(y) / 15) ** 4; q = S_(x, y) + 1.5 + .9 * np.sin(x / 5.3 + f[8]) * np.sin(y / 3.9 + f[9]) - 4.5 * rim + 1.6 * np.exp(-(((x + 17) / 11) ** 2 + (y / 9) ** 2)); M.quads(np.stack([x, y, q], -1), np.stack([x / 256, y / 256], -1), 'snow', 85)          # snow lies in the hollows of the hay, straw stands out of it
    M.rope([(x, 0, float(F(x, 0)) + .5) for x in (-46, -34, -26, -17, -8, 4, 18, 32, 43)] + [(55.6, 0, 80), (55.8, 0, 62), (54.4, 0, 33)], .9)
    M.hbox(-54, 54, -20, 20, 24, 36); M.hull([(x, y, h) for h, l, w in ((36, 53, 21), (81, 54, 26), (105, 48, 22), (114, 26, 9)) for x in (-l, l) for y in (-w, w)]); [M.hbox(x - 15, x + 15, -26, 26, -2, 30) for x in (-34, 32)]


def panels(M):
    """wall panels stored on edge against a steel frame, 112 x 54 x 120: hides a standing man and a tank's look at 95"""
    r = M.r
    for x in (-40, 0, 40): M.box((x, 0, -1), (54, 8, 12), 'beam0', 'bend0', rot(90), .8); M.box((x, 0, 61), (118, 5, 5), 'rust', 'rust', rot(0, 90), .4); [M.box((x, s * 11, 58), (112, 3.4, 3.4), 'rust', 'rust', rot(0, 90 - 0) @ rot(0, 0, 0) if False else np.stack([unit(np.array((0, -s * .19, 1.0))), np.array((1.0, 0, 0)), np.cross(unit(np.array((0, -s * .19, 1.0))), (1.0, 0, 0))], -1), 0) for s in (-1, 1)]
    for s in (-1, 1):
        for k in range(3):
            H = (111, 108, 104)[k] + r.uniform(-1.5, 1.5); L = (110, 107, 109)[k]; t = 5.4; u = unit(np.array((0, -s * .115, 1.0))); n = np.array((0, s * u[2], .115 * u[2] / u[2] * 1.0)); n = unit(np.array((0, s, .115))); R = np.stack([(1.0, 0, 0), u, np.cross((1.0, 0, 0), u)], -1); c = np.array((r.uniform(-1, 1), s * (12.6 + k * 6.1), 5.4)) + u * H / 2
            M.box(c, (L, H, t), 'concrete', 'concrete', R, .9, ppu=9.0)
            if M.q < 2: [M.tube(c + u * H / 2 + (x, 0, -1), c + u * H / 2 + (x, 0, 4.2), .7, n=6, side='rust', cap='rust', rep=0) for x in (-30, 30)]
            if M.q == 0: M.snow(c + u * (H / 2 - .3), L - 3, t - .8, 1.8, 0, (9, 3), over=0)
    M.box((0, 0, 54), (100, 12, 98), 'black', 'black'); M.box((0, 0, 114), (104, 12, 2), 'board1', 'plankend'); M.snow((0, 0, 115), 100, 13, 3.0, n=(9, 4)); M.hull([(x, y, z) for x in (-55, 55) for z, w in ((-6, 27), (8, 28), (116, 16)) for y in (-w, w)])


def splinter(M):
    """splinter wall, 170 x 60 x 90: posts, boards of uneven length that bulge, earth behind them, bags on top"""
    r = M.r; h = 74.0
    for s in (-1, 1):
        for x in (-79, -40, 0, 40, 79): M.tube((x, s * 27.4, -10), (x + r.uniform(-.8, .8), s * 26.6, 82 + r.uniform(-3, 5)), 2.9, 2.6, 8, 2, 'bark', 'end3', .05)
        z = -4.0; k = 0
        while z < h - 4:
            w = r.uniform(7.2, 9.6) if M.q < 2 else 19.4; cut = r.uniform(-30, 30); x0 = -84.0
            for a, b in ((x0, cut), (cut + .5, 84)): q = 23.4 + r.uniform(-.5, .6) + 1.2 * math.sin((a + b) / 40 + k) * math.sin(z / h * 3.1); M.box(((a + b) / 2, s * q, z + w / 2), (b - a, w - .5, 1.7), pick(r, *GREYS), 'plankend', rot(r.uniform(-.3, .3), r.uniform(-.35, .35)) @ rot(0, 0, 90), .3)
            z += w; k += 1
        for x in (-60, 20): M.rope([(x, s * 25, 50), (x + 1, 0, 50.6)], .4)
    for s in (-1, 1): z = 0; [M.box((s * 83, 0, 4 + i * 8.6), (45, 8.2, 1.7), pick(r, *GREYS), 'plankend', rot(90 + r.uniform(-.4, .4)) @ rot(0, 0, 90), .3) for i in range(8)]
    M.box((0, 0, 28), (163, 43, 80), 'black', 'black', skip='z'); G = np.stack([*np.meshgrid(np.linspace(-83, 83, 8 if M.q < 2 else 3), np.linspace(-23, 23, 5 if M.q < 2 else 3), indexing='ij'), np.zeros((8 if M.q < 2 else 3, 5 if M.q < 2 else 3))], -1); G[..., 2] = h + 1.5 + 4 * np.cos(G[..., 1] / 18) + 1.2 * np.sin(G[..., 0] / 11); M.quads(G, np.stack([(G[..., 0] + 84) / 170, (G[..., 1] + 24) / 50], -1), 'earth', 80)
    for k in range(6): x = -69 + k * 27.6; [M.bag((x + r.uniform(-1, 1), s * 11.6, h + 1.5), 30, 17, 9.6, 'bag%d' % pick(r, 0, 1, 2), r.uniform(-5, 5), 0) for s in (-1, 1)]
    for k in range(5): M.bag((-55 + k * 27.6 + r.uniform(-1, 1), r.uniform(-1.5, 1.5), h + 9), 30, 18, 9.4, 'bag%d' % pick(r, 0, 1, 2), r.uniform(-5, 5), 0)
    [M.snow((x, y, z), l, 12, 2.2, r.uniform(-4, 4), (5, 3), over=0) for x, y, z, l in ((-55, 0, h + 17, 26), (0, 0, h + 17, 26), (28, 0, h + 17, 26), (-68, -13, h + 9.6, 22), (62, 13, h + 9.6, 24), (30, -14, h + 9.6, 22))]
    M.hull([(x, y, z) for z, l, w in ((-6, 85, 26), (h + 2, 85, 26), (h + 9, 80, 19), (h + 17, 68, 9)) for x in (-l, l) for y in (-w, w)]); M.skirt(168, 52, 7, 4.0)


def pipes(M):
    """concrete pipes, 150 x 56 x 60: wall of 2 u, sockets, dark inside"""
    r = M.r; R = 13.6
    def pipe(y, z, s):
        x0, x1 = -74 + r.uniform(0, 2), 73 + r.uniform(-1, 1); s = 1 if s else -1; R3 = rot(0, -90 * s if s > 0 else 90); X = lambda t: (0, 0, 0)
        prof = [(R, 0), (R, 127), (R * 1.0, 130), (R * 1.0, 131), (R + .0, 147)]; o = np.array((-73.5 * s, y, z)); A = np.stack([(0, 1.0, 0), (0, 0, s * 1.0), (s * 1.0, 0, 0)], -1)
        M.lathe([(R - 1.2, 0), (R - .6, .6), (R - .6, 126), (R + .4, 131), (R + .4, 146.4), (R, 147)], 22, 'concrete', o, A, 40, along=True); M.lathe([(R - 2.4, 147), (R - 3.4, 138), (R - 3.4, 118), (R - 5, 118)][::1], 22, 'concrete', o, A, 40, along=True); M.lathe([(0.1, 118), (R - 3.2, 118)][::-1], 14, 'black', o, A)
        M.lathe([(R, 147), (R - 2.4, 147)], 22, 'concrete', o, A, along=True); M.lathe([(R - 3.4, 0), (R - 1.2, 0)], 22, 'concrete', o, A, along=True); M.lathe([(R - 3.4, 22), (R - 3.4, 0)], 22, 'concrete', o, A, along=True); M.lathe([(.1, 22), (R - 3.2, 22)], 14, 'black', o, A)
    for x in (-50, 50): M.box((x, 0, -2), (56, 8, 10), 'beam1', 'bend0', rot(90), .8)
    pipe(-14.0, 3 + R, 0); pipe(14.0, 3 + R, 1); pipe(0, 3 + R + 24.6, 0)
    for x in (-50, 50): [M.box((x, s * 26.4, 5), (9, 4.5, 5), 'beam2', 'bend1', rot(90), .5) for s in (-1, 1)]
    M.snowbar((-70, 0, 27.6 + R), (70, 0, 27.6 + R), R + .3, 2.2, 48); [M.snowbar((-70, s * 14, 3 + R), (70, s * 14, 3 + R), R + .3, 1.6, 26) for s in (-1, 1)]
    M.hull([(x, y, z) for x in (-74, 74) for y, z in ((-28, 2), (28, 2), (-28, 20), (28, 20), (-21, 30), (21, 30), (-10, 54), (10, 54), (0, 57.5))])


def trunk(M):
    """fallen trunk with its root plate, 110 x 44 x 60"""
    r = M.r; M.tube((-44, 0, 17), (55, 3, 13), 14.5, 10.5, 16, 6, 'bark', 'end3', .06, 3.0, (0, 1)); n = (15, 8, 0)[M.q]
    G = []; f = r.uniform(0, 6.28, 6); a = (22, 14, 8)[M.q]; th = np.linspace(0, 2 * math.pi, a + 1); rows = ((-47, .0), (-49.5, .34), (-52, .66), (-50, .9), (-45, 1.0), (-39, .84), (-33, .56), (-26, .36))
    for x, q in rows: e = 1 + (.15 * np.sin(th * 3 + f[0]) + .13 * np.sin(th * 7 + f[1]) + .06 * np.sin(th * 11 + f[4])) * min(1, q * 1.6); G.append(np.stack([np.full(a + 1, x) + (3.4 * np.sin(th * 4 + f[2]) + 1.8 * np.sin(th * 9 + f[3] + q * 5)) * (q > .3), np.clip(20 * q * e * np.cos(th), -21.5, 21.5), 23 + (28 if q else 0) * q * e * np.sin(th)], -1))
    G = np.array(G); M.quads(G, np.stack(np.broadcast_arrays(np.linspace(0, .98, a + 1)[None], np.linspace(.02, .98, len(rows))[:, None]), -1), 'earth', 50, flip=True)
    for k in range(n): t = k * 2 * math.pi / n + r.uniform(-.2, .2); c = np.array((-43, 11 * math.cos(t), 24 + 16 * math.sin(t))); d = np.array((-.45 + r.uniform(-.3, .5), math.cos(t) * .9, math.sin(t) * .9)); m = c + d * r.uniform(8, 13); l = m + (d + r.normal(0, .45, 3)) * r.uniform(5, 8); m[1:] = np.clip(m[1:], (-20, -4), (20, 57)); l[1:] = np.clip(l[1:], (-21, -4), (21, 59)); l[0] = max(l[0], -57); m[0] = max(m[0], -56); M.tube(c, m, 3.4, 2.1, 7, 0, 'bark', 'end3', .1, 0, (0, 0)); M.tube(m, l, 2.1, .6, 6, 0, 'bark', 'end3', .1)
    for x, s, l, h in ((-8, 1, 14, 26), (20, -1, 13, 20), (36, 1, 9, 24)): M.tube((x, 0, 17), (x + l * .7, s * min(20, 6 + l), 17 + h), 4.2, 2.6, 9, 1, 'bark', 'end1', .06)
    M.snowbar((-34, 0, 16.6), (52, 3, 13.3), 12.2, 2.4, 50); M.hull([(-44, y, z) for y in (-14, 14) for z in (2, 31)] + [(55, y, z) for y in (-8, 14) for z in (1, 23.5)]); M.hull([(x, y, z) for x in (-54, -38) for y, z in ((-20, 0), (20, 0), (-20, 38), (20, 38), (-9, 54), (9, 54))])


def rock(M):
    """field stones, 104 x 62 x 104: one tall boulder, one at its side, small ones at the foot; a snow cap"""
    q = M.rock((-8, 0, 0), (84, 58, 102), 4, 3); M.rock((33, -4, 0), (42, 48, 50), 9, 2 if M.q == 0 else 3)
    if M.q < 2: [M.rock((x, y, 0), (s, s * .8, s * .55), k, 1 if M.q == 0 else 2) for k, (x, y, s) in enumerate(((44, 22, 16), (-46, 24, 14), (-40, -25, 18), (12, -30, 13)), 20)]; M.hulls = M.hulls[:2]
    hs = M.hulls
    for q, low in zip(M.P[:2], (16, 9)):                    # a pillow on the flat of each top
        F, gx, gy, Z = top_map(q, 2.5); sx, sy = np.gradient(Z, 1.5); ok = (Z > Z.max() - low) & (np.hypot(sx, sy) < 1.0); lab, k = nd.label(ok); lab = lab == 1 + np.argmax([(lab == i + 1).sum() for i in range(k)]); X, Y = np.meshgrid(gx, gy, indexing='ij'); p = np.stack([X[lab], Y[lab]], -1); o = p.mean(0); e, V = np.linalg.eigh(np.cov(p.T)); yaw = math.atan2(V[1, 1], V[0, 1]); l, w = 3.9 * math.sqrt(e[1]), 3.9 * math.sqrt(e[0]); cs, sn = math.cos(yaw), math.sin(yaw)
        M.snow((*o, -.4), l, w, 3.0, math.degrees(yaw), hf=lambda x, y: F(o[0] + x * cs - y * sn, o[1] + x * sn + y * cs), over=0, pw=2.6)
    M.hulls = hs
    M.skirt(92, 54, 8, 4.5)


def graves(M):
    """four old gravestones, sandstone and granite, each its own shape, the first one leaning; stone edging and frozen earth before them: 92 x 46 x 60"""
    r = M.r; arch = [(-.5 * math.cos(a), .79 + .21 * math.sin(a)) for a in np.linspace(0, math.pi, (9, 7, 5)[M.q])]; goth = [(-.5, .70), (-.5, .77), (-.39, .78), (-.36, .87), (-.2, .955), (0, 1)]
    for i, (x, w, h, T, lean, back, turn, top, ch) in enumerate(((-34.0, 21.5, 53, 7.5, 4.5, 4, 3, arch, 'sand'), (-11.2, 22.0, 57, 7.0, .4, 0, -1.5, [(-.5, .87), (-.2, .93), (.2, .985), (.44, 1), (.5, .97)], 'stone'), (12.0, 21.5, 59, 7.5, -1.2, 1, 2, goth + [(-a, b) for a, b in goth[-2::-1]], 'sand'), (35.0, 21.5, 44, 10.5, 1.5, -2, -4, [(-.5, .52), (-.47, .78), (-.30, .96), (.05, 1), (.32, .93), (.47, .72), (.5, .42)], 'stone'))):
        R = rot(turn) @ rot(0, 0, back) @ rot(0, lean); c = np.array((x, 11.0, 0)); ring = [(-.5 * w, -8.0)] + [(a * w, b * h) for a, b in top] + [(.5 * w, -8.0)]; q = []
        for a, b in zip(ring, ring[1:] + ring[:1]): k = max(1, round(math.dist(a, b) / (15, 30, 60)[M.q])); q += [(a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k) for j in range(k)]
        ring = np.array(q); m = len(ring); cc = np.array((0, h * .45)); X = lambda P: P @ R.T + c; inn = lambda e: (ring - cc) * (1 - 2 * e / w, 1 - 2 * e / h) + cc; at = lambda q, y: np.stack([q[:, 0], np.full(len(q), y), q[:, 1]], -1); rough = .9 * np.sin(np.arange(m) * 2.3) if i == 3 else np.zeros(m); al = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([ring, ring[:1]]), axis=0), axis=1))])
        F, B, F2, B2 = at(ring, -T / 2 + .9), at(ring, T / 2 - .9), at(inn(1.0), -T / 2), at(inn(1.0), T / 2); F[:, 1] += rough; B[:, 1] += rough
        for Z, s in ((F2, -1), (B2, 1)):
            C = np.array((0, Z[0, 1], h * .45)); P = np.array([(C, Z[j], Z[(j + 1) % m]) for j in range(m)]); P = P if np.cross(P[0, 1] - P[0, 0], P[0, 2] - P[0, 0])[1] * s > 0 else P[:, ::-1]
            U = M.uv('grave%d' % i, np.clip((P[..., 2] + 1) / (h + 2), .01, .99), np.clip(.5 + P[..., 0] / w * .97, .01, .99)) if s < 0 else M.uv(ch, np.clip(.02 + (P[..., 2] + 8) * 7.2 / 512, 0, .99), np.clip(.5 + P[..., 0] * 7.2 / 256, .01, .99)); M.add(X(P), U, 'hard')
        G = np.stack([X(np.concatenate([q, q[:1]])) for q in (F2, F, B, B2)]); M.quads(G, np.stack(np.broadcast_arrays(there_back(al, 500 / PPU)[None], np.array((.1, .16, .58, .64))[:, None]), -1), ch, 42, flip=True); M.hulls.append(X(np.concatenate([at(ring, -T / 2), at(ring, T / 2)])))
        tx, tz = np.array([(a * w, b * h) for a, b in top]).T; M.snow(c, w * (.86, .98, .90, .80)[i], T - .4, 3.2, hf=lambda a, b: np.interp(a, tx, tz) - .5, over=.5, R=R, lip=(4.6, 5.0, 4.2, 5.4)[i], pw=4.0)
        M.box((x, 11, 1), (22.6, 13, 9), ch, ch, rot(turn), .9)
        for a, b, l, ro in ((-w / 2, -11, 26, 90), (w / 2, -11, 26, 90), (0, -23, w + 2, 0)): M.box((x + a, b + 2, 0), (l, 3, 8), ch, ch, rot(ro + r.uniform(-1.5, 1.5)), .6) if M.q < 2 or ro == 0 else None
        M.box((x, -9, -1), (w - 2, 24, 5), 'earth', 'earth', None, 0, 'z'); M.snow((x, -9, 1.0), w - 5, 20, 2.2, 0, over=0)
    if M.q < 2: M.lathe([(2.6, 0), (3.4, 1), (3.8, 7), (3.0, 8.4), (2.4, 7.4), (0, 7.2)], 10, 'zinc', (-17, -16, 3)); M.lathe([(2.4, 0), (2.8, .6), (2.6, 7), (1.2, 9), (1.2, 10), (0, 10)], 10, 'paint', (17, -12, 3))
    M.skirt(90, 40, 5, 2.6)


def cross(M):
    """wayside cross: stone steps, chamfered oak with a tin roof and two bolts, 56 x 52 x 130"""
    M.box((0, 0, -1), (46, 46, 14), 'sand', 'sand', None, 1.4); M.box((1, 0, 11), (34, 34, 11), 'sand', 'sand', rot(1.2), 1.3); M.box((0, 0, 25), (22, 22, 18), 'sand', 'sand', None, 1.6)
    M.box((0, 0, 82), (98, 7.4, 7.4), 'beam2', 'bend0', rot(0, 90.6), 1.3); M.box((0, -1.2, 100), (52, 6.8, 6.4), 'beam2', 'bend1', rot(0, .8), 1.1); M.snow((0, -1.2, 102.9), 48, 5.6, 2.0, 0, (9, 3), over=0)
    for s in (-1, 1): M.box((s * 13.5, 0, 125.4), (32, 12.5, .5), 'zinc', 'zinc', rot(0, -s * 38)); M.box((s * 13.5, 0, 124.4), (31, 10, 1.3), 'board3', 'plankend', rot(0, -s * 38)); M.snow((s * 13.2, 0, 126.1), 29, 11.5, 2.4, R=rot(0, -s * 38), n=(5, 4), over=0); M.box((s * 11.5, -.6, 112), (30, 2.4, 2.6), 'beam2', 'bend0', rot(0, -s * 128), .3) if M.q < 2 else None
    if M.q == 0: [M.lathe([(1.5, 0), (1.5, .8), (.8, 1.2), (0, 1.2)], 6, 'rust', (x, -4.4, z), rot(0, 0, 90)) for x, z in ((-1.6, 98.6), (1.6, 101.4))]; M.box((0, -4.2, 88), (12, .5, 8.5), 'signs' if False else 'paint', 'paint', None, .1); M.lathe([(3.4, 0), (4, 5), (3.6, 7), (0, 6.4)], 10, 'zinc', (9, -13, 16.5))
    M.hbox(-23, 23, -23, 23, -7, 34); M.hbox(-4.5, 4.5, -4.5, 4.5, 34, 130); M.hbox(-26, 26, -4.5, 4, 96, 104); M.skirt(46, 46, 7, 4.0)


def churns(M):
    """milk churns on a ramp of boards and stone, 84 x 44 x 62"""
    r = M.r; h = 24.0; [M.box((x, 0, h / 2 - 5), (15, 38, h + 6), 'stone', 'stone', rot(r.uniform(-2, 2)), 1.6) for x in (-30, 30)]
    for k in range(5): M.box((r.uniform(-1, 1), (k - 2) * 8.8, h - .6), (84 + r.uniform(-2, 1), 8.3, 2.4), GREYS[(k + 1) % 4], 'plankend', rot(r.uniform(-.4, .4)), .4)
    prof = [(8.0, 0), (8.6, 1), (8.6, 7), (9.0, 7.6), (9.0, 8.8), (8.6, 9.4), (8.6, 20.5), (7.6, 24), (5.2, 27), (5.2, 30.2), (6.2, 30.8), (6.2, 32.4), (5.4, 33), (5.4, 35.2), (0, 36)]
    for i, (x, y) in enumerate(((-32, -10), (-12, -11), (9, -10), (30, -11), (-22, 9), (0, 10), (21, 9))):
        a = r.uniform(0, 180); at = (x + r.uniform(-.8, .8), y + r.uniform(-.8, .8), h + .6); up = 3.0 * (i == 1)                                                  # frozen cream has lifted one lid
        if up and M.q == 0: M.lathe(prof[:10] + [(0, 30.2)], 16, 'zinc', at, rot(a), 38); M.lathe([(4.9, 30), (4.7, 33.6), (0, 33.6)], 12, 'salt', at, rot(a)); M.lathe([(5.0, 33.0), (6.2, 33.8), (6.2, 35.4), (5.4, 36), (5.4, 38.2), (0, 39)], 16, 'zinc', at, rot(a) @ rot(0, 1.5), 38)
        else: M.lathe(prof if M.q == 0 else prof[::2] + prof[-1:], 16, 'zinc', at, rot(a), 38)
        if M.q == 0:
            for s in (-1, 1): R = rot(a); p = lambda d, z: np.array(at) + R @ (s * d, 0, z); M.tube(p(8.2, 21.5), p(11, 25), .55, n=5, side='zinc', cap='zinc', rep=0); M.tube(p(11, 25), p(5.6, 30), .55, n=5, side='zinc', cap='zinc', rep=0)
        M.snow(np.array(at) + (0, 0, 35.3 + up), 9.0, 9.0, 1.9, a, (4, 4), over=0)
    [M.box((0, s * 14.4, 3.4 + k * 6.6), (46, 1.4, 6.3), 'beam%d' % ((k + (s > 0)) % 3), 'bend0', None, .2) for s in (-1, 1) for k in range(3)]; M.box((0, 0, 11), (44, 27, 19), 'black', 'black', skip='xXzZ'); M.hbox(-42, 42, -22, 22, -5, h + 1); M.hbox(-41, 39, -20, 19, h, 60)


def tub(M):
    """salt tub on rails, 84 x 60 x 130: riveted sheet, rolled rim, ribs, spoked wheels, crusted load"""
    L, W, H = 84.0, 60.0, 122.0; pr = [(26, 24, 15), (34, 26, 18), (60, 38, 27), (H, 41, 29.5)]
    def ring(l, w, z, n): t = np.linspace(0, 2 * math.pi, n + 1); k = 1 / np.maximum(np.abs(np.cos(t)) ** 9 + np.abs(np.sin(t)) ** 9, 1e-9) ** (1 / 9); return np.stack([l * k * np.cos(t), w * k * np.sin(t), np.full(n + 1, z)], -1)
    n = (32, 20, 12)[M.q]; G = np.array([ring(l, w, z, n) for z, l, w in pr]); M.quads(G, np.stack(np.broadcast_arrays((.98 * (1 - np.abs(np.linspace(-1, 1, n + 1))))[None], np.array((.97, .88, .62, .02))[:, None]), -1), 'paint', 32, flip=True); M.quads(np.array([ring(41, 29.5, H, n), ring(39.4, 27.9, H, n), ring(38.4, 26.9, H - 9, n)]), np.stack(np.broadcast_arrays(np.linspace(0, .98, n + 1)[None], np.array((.2, .25, .5))[:, None]), -1), 'rust', 40, flip=True)
    if M.q < 2:
        e = ring(41, 29.5, H - .6, n); [M.tube(a, b, 1.5, n=6, side='rust', cap='rust', caps=(0, 0), rep=0) for a, b in zip(e, e[1:])]
        for x in (-20, 0, 20): [M.box((x, s * 28.6, 91), (62, 2.4, 2.0), 'rust', 'rust', np.stack([unit(np.array((0, s * 2.5, 62.0))), np.array((1.0, 0, 0)), np.cross(unit(np.array((0, s * 2.5, 62.0))), (1.0, 0, 0))], -1), .2) for s in (-1, 1)]
        for s in (-1, 1): [M.box((s * 39.9, y, 91), (62, 2.4, 2.0), 'rust', 'rust', rot(0, 90 - s * 2.8), .2) for y in (-12, 12)]
    m = (12, 7, 4)[M.q]; a, b = np.meshgrid(np.linspace(-1, 1, m + 1), np.linspace(-1, 1, m // 2 + 2), indexing='ij'); d = 1 - np.maximum(np.abs(a), np.abs(b)); z = H - 7 + 12 * np.clip(d * 1.5, 0, 1) ** .8 + 1.5 * np.sin(a * 9) * np.cos(b * 7) * np.clip(d * 5, 0, 1); M.quads(np.stack([a * 38.6, b * 27.2, z], -1), np.stack([(a + 1) / 2, (b + 1) / 2], -1), 'salt', 80)
    M.box((0, 0, 24), (74, 26, 7), 'rust', 'rust', None, .6); [M.box((s * 39.5, 0, 24), (5, 30, 10), 'rust', 'rust', None, .8) for s in (-1, 1)]; [M.tube((s * 41, 0, 24), (s * 45, 0, 24), 3.6, 4.4, 10, 0, 'rust', 'rust', rep=0) for s in (-1, 1)]
    for x in (-21, 21):
        M.tube((x, -22, 13), (x, 22, 13), 2.2, n=8, side='rust', cap='rust', rep=0)
        for s in (-1, 1): R = np.stack([(1.0, 0, 0), np.cross((0, s * 1.0, 0), (1.0, 0, 0)), (0, s * 1.0, 0)], -1); M.lathe([(12.6, -4), (12.6, .8), (11.2, 1.2)], 20, 'rust', (x, s * 19, 13), R); M.disc((x, s * 20.2, 13), 11.4, R, 'rim', 18, 0, 2.2); M.disc((x, s * 15, 13), 14.4, R, 'rust', 20); M.disc((x, s * 15, 13), 14.4, np.stack([(-1.0, 0, 0), np.cross((0, -s * 1.0, 0), (-1.0, 0, 0)), (0, -s * 1.0, 0)], -1), 'rust', 20)
    M.hull([(x, y, z) for z, l, w in ((26, 26, 16), (60, 39, 28), (H, 42, 30), (H + 6, 26, 16)) for x in (-l, l) for y in (-w, w)]); M.hbox(-42, 42, -20, 20, 0, 30)


# ---------------------------------------------------------------- second round, 28 Dec 2026: details at flags, gates and yards (D:/work/warfare3/look2/front/details.json)
def bolt(M, c, R=None, r=1.3): M.lathe([(r, 0), (r, .9), (r * .5, 1.2), (0, 1.2)], 6, 'rust', c, R) if M.q == 0 else None


def icicle(M, c, l, r=.9): M.tube(c, (c[0], c[1], c[2] - l), r, .12, 5, 0, 'salt', 'salt', caps=(0, 0), rep=0) if M.q < 2 else None


def hallrod(M):
    """iron tie rod between two columns of the town hall, 172 long, its axis at z 0: turnbuckle in the middle, plate washers on the stone"""
    n = (8, 6, 4)[M.q]
    for s in (-1, 1): M.tube((s * 85, 0, 0), (s * 9, 0, 0), 1.0, n=n, side='rust', cap='rust', rep=0); M.box((s * 85.4, 0, 0), (1.4, 11, 11), 'rust', 'rust', rot(0, 0, 45), .3); bolt(M, (s * 84.5, 0, 0), rot(0, -s * 90), 2.0)
    [M.box((0, s * 2.6, 0), (20, 1.2, 2.6), 'rust', 'rust', None, .3) for s in (-1, 1)]; [M.box((s * 9.5, 0, 0), (2.4, 6.4, 3.4), 'rust', 'rust', None, .4) for s in (-1, 1)]
    if M.q < 2: [icicle(M, (x, 0, -.8), l, .7) for x, l in ((-62, 5), (-57, 8), (38, 6), (43, 3.5), (70, 7))]
    M.hbox(-85, 85, -1.5, 1.5, -1.5, 1.5)


def colguard(M):
    """iron on the foot of a stone column: angles on the four corners of a base 36 x 36 x 12, a band round the shaft, rubbed bright by cart wheels"""
    for a in (0, 90, 180, 270):
        R = rot(a); p = lambda x, y, z: R @ np.array((x, y, z), float)
        M.box(p(18.4, 13.6, 5.6), (13, .8, 9.6), 'rust', 'rust', R @ rot(0, 90) @ rot(0, 0, 90), .2); M.box(p(13.6, 18.4, 5.6), (13, .8, 9.6), 'rust', 'rust', R @ rot(90) @ rot(0, 90) @ rot(0, 0, 90), .2)
        bolt(M, p(18.8, 12.5, 6), R @ rot(0, 90), 1.2)
    t = [math.pi / 8 + k * math.pi / 4 for k in range(8)]; r = 15.9; P = [np.array((math.cos(a) * r, math.sin(a) * r, 0)) for a in t]
    if M.q == 2: M.lathe([(15.7, 17.8), (15.7, 21.2)], 8, 'rust')
    for a, b in zip(P, P[1:] + P[:1]) if M.q < 2 else (): c = (a + b) / 2; y = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])); M.box(c + (0, 0, 19.5), (np.linalg.norm(b - a) + .5, .9, 3.4), 'rust', 'rust', rot(y), .15)
    M.hbox(-19, 19, -19, 19, 0, 12); M.hull([(math.cos(a) * 17, math.sin(a) * 17, z) for a in np.arange(8) * math.pi / 4 + .39 for z in (12, 21.4)])


def basehub(M):
    """flag mast foot, estate: the nave of an old cart wheel on field stones"""
    r = M.r; n = (18, 12, 8)[M.q]
    for k in range(9): a = k * 2 * math.pi / 9 + r.uniform(-.12, .12); q = r.uniform(.85, 1.15); M.rock((math.cos(a) * 18.8, math.sin(a) * 18.8, -1.5), (16 * q, 14 * q, 14 * q), 400 + k, 2 if M.q else 1) if k % (M.q + 1) == 0 else None
    M.lathe([(16.4, 7), (17.8, 9.5), (17.8, 12), (18.6, 12.2), (18.6, 15.2), (17.8, 15.4), (16.8, 21.5), (17.4, 21.7), (17.4, 24.2), (16.6, 24.4), (15.4, 26), (12.4, 26), (12.0, 20)], n, 'beam0', (0, 0, 0), None, 38)
    if M.q == 0: [M.box((math.cos(a) * 19.4, math.sin(a) * 19.4, 13.7), (4.6, 4.2, 6.2), 'beam1', 'bend0', rot(math.degrees(a)), .5) for a in np.arange(9) * 2 * math.pi / 9 + .3]
    M.box((11.4, 5.2, 24), (7, 3, 6), 'board1', 'plankend', rot(25, 20), .3)
    M.hulls = []; M.hull([(math.cos(a) * w, math.sin(a) * w, z) for a in np.arange(8) * math.pi / 4 for w, z in ((24, -4), (23, 10))]); M.hull([(math.cos(a) * 17.6, math.sin(a) * 17.6, z) for a in np.arange(8) * math.pi / 4 for z in (10, 26)])


def basemill(M):
    """flag mast foot, line house: a millstone, chipped, iron hoop, two wedges"""
    n = (28, 18, 10)[M.q]; M.lathe([(23.4, -6), (23.6, 2), (23.6, 10.4), (22.4, 11.8)], n, 'stone', (0, 0, 0), None, 30, around=1); M.disc((0, 0, 11.8), 22.4, np.eye(3), 'stone', n, 11.6)
    M.lathe([(24.1, 3.4), (24.3, 3.6), (24.3, 7.0), (24.0, 7.2)], n, 'rust', (0, 0, 0), None, 30)
    if M.q == 0: [M.box((math.cos(a) * 17, math.sin(a) * 17, 11.9), (9.5, .9, .5), 'black', 'black', rot(math.degrees(a) + 24), 0, 'z') for a in np.arange(12) * math.pi / 6]
    M.lathe([(13.2, 11), (13.2, 13), (12.2, 13.6), (12.0, 13.6)], n, 'rust', (0, 0, 0), None, 30); [M.box((s * 12.6, s * 3, 13.5), (6, 3.4, 7), 'board%d' % (s > 0), 'plankend', rot(s * 14 + 90 * (s < 0), 14), .3) for s in (-1, 1)]
    M.snow((-11.6, 13.2, 11.5), 21, 9.5, 2.4, 41, over=0, pw=3.0); M.hull([(math.cos(a) * 23, math.sin(a) * 23, z) for a in np.arange(8) * math.pi / 4 + .39 for z in (-6, 12)])


def baserail(M):
    """flag mast foot, roundhouse: concrete poured round two cut rails, clamped to the mast"""
    M.lathe([(23.6, -8), (23.4, 9), (21.6, 11.4)], 8, 'concrete', (0, 0, 0), None, 20); M.disc((0, 0, 11.4), 21.6, np.eye(3), 'concrete', 8, 0)
    for s in (-1, 1):
        x = s * 14.6; M.box((x + s * 1.9, 0, 28), (44, 1.4, 6.6), 'rust', 'rust', rot(0, 90) @ rot(0, 0, 90), .3); M.box((x, 0, 28), (44, 3.0, .9), 'rust', 'rust', rot(0, 90), 0); M.box((x - s * 1.8, 0, 28), (44, 1.9, 3.4), 'rust', 'rust', rot(0, 90) @ rot(0, 0, 90), .5)
    for z in (30, 43): [M.box((0, s * 4.6, z), (34, 1.0, 3.2), 'rust', 'rust', None, .2) for s in (-1, 1)]; [bolt(M, (s * 11, -5.1, z), rot(0, 0, 90), 1.4) for s in (-1, 1)]
    M.snow((5, 12, 11.2), 24, 12, 2.4, 0, (5, 3), over=0); M.hbox(-17, 17, -6, 5.2, 11, 50); M.hull([(math.cos(a) * 23, math.sin(a) * 23, z) for a in np.arange(8) * math.pi / 4 + .39 for z in (-6, 12)])


def basecross(M):
    """flag mast foot on the flat roof of the crossing: two crossed girders, gussets, four concrete weights"""
    for a in (0, 90):
        R = rot(a); [M.box((0, 0, z), (56, 7, 1.0), 'paint', 'paint', R, .15) for z in (.5 + a / 900, 7.5 + a / 900)]; M.box((0, 0, 4), (56, 1.0, 6), 'paint', 'paint', R, 0)
        [M.box(R @ np.array((s * 22, 0, 10.6)), (11, 13, 5.4), 'concrete', 'concrete', R @ rot(3 * s), .7) for s in (-1, 1)]; [M.snow(R @ np.array((s * 22, 0, 13.2)), 10, 12, 1.8, a, (4, 4), over=0) for s in (-1, 1)]
    M.box((0, 0, 8.6), (24, 24, 1.1), 'rust', 'rust', rot(45), .2); [bolt(M, (x, y, 9.1), None, 1.5) for x, y in ((-13, 0), (13, 0), (0, 13), (0, -13))]; M.hbox(-28, 28, -4, 4, 0, 12); M.hbox(-4, 4, -28, 28, 0, 12)


def drum(M):
    """the sentry's fire: half a fuel drum on bricks, holes punched with a pick, embers, two charred billets. 18 x 18 x 28"""
    r = M.r; n = (18, 12, 8)[M.q]; M.lathe([(8.6, 3), (9.0, 3.4), (9.0, 11), (9.5, 11.6), (9.0, 12.2), (9.0, 19), (9.5, 19.6), (9.0, 20.2), (9.0, 27.4), (9.3, 28), (8.5, 28), (8.4, 22)], n, 'rust', (0, 0, 0), None, 32)
    M.disc((0, 0, 22.5), 8.6, np.eye(3), 'ember', n, 0)
    for k, a in enumerate((20, 95, 170, 230, 300)): M.box((math.cos(math.radians(a)) * 6, math.sin(math.radians(a)) * 6, 1.4), (8, 4, 4), 'stone', 'stone', rot(a + 90), .3) if M.q < 2 else None
    if M.q == 0:
        for k in range(14): a = k * 2 * math.pi / 7 + (.45 if k > 6 else 0); z = 7.2 if k < 7 else 15.6; d = np.array((math.cos(a), math.sin(a), 0)); M.disc(d * 9.06 + (0, 0, z), 1.0, np.stack([np.cross((0, 0, 1.0), d), (0, 0, 1.0), d], -1), 'ember', 6, 0)
    [M.tube((-3 + 5 * s, 2 * s, 20), (2 + 7 * s, 8 * s, 34 + 2 * s), 1.7, 1.4, (7, 5, 4)[M.q], 0, 'bark', 'black', rep=0) for s in (-1, 1)]
    M.hull([(math.cos(t) * 9.5, math.sin(t) * 9.5, z) for t in np.arange(8) * math.pi / 4 for z in (0, 28)])


def bars(M, seed, extra=None):
    """bent reinforcing bars out of the broken edge of a wall panel; the edge is x = 0, the gap lies towards +x, at most 20 far"""
    r = rng(seed); n = (5, 3, 3)[M.q]; tip = []
    for k, z in enumerate((22, 41, 58, 79, 97, 118)):
        if M.q == 2 and k % 2: continue
        y = (-4.6, 4.4)[k % 2]; l = r.uniform(8, 15); e = np.array((l * .55, y + r.uniform(-1, 1), z + r.uniform(-2, 2))); q = e + (l * .42, r.uniform(-3, 3), r.uniform(-9, 5)); M.tube((-5, y, z), e, .62, None, n, 0, 'rust', 'rust', caps=(0, 0), rep=0); M.tube(e, q, .62, None, n, 0, 'rust', 'rust', caps=(0, 1), rep=0); tip.append(q)
    if M.q < 1: [M.rock((r.uniform(1, 7), r.uniform(-6, 6), z), (r.uniform(4, 8), r.uniform(4, 8), r.uniform(4, 7)), seed + j, 1 - M.q) for j, z in enumerate((48, 88))]; [M.rock((r.uniform(2, 13), r.uniform(-10, 10), 1.2), (r.uniform(5, 9), r.uniform(5, 8), r.uniform(4, 6)), seed + 20 + j, 1 - M.q) for j in range(4)]
    M.hulls = []; M.hbox(-4, 1, -7, 7, 0, 120); return tip


def rebar(M): bars(M, 511)


def rebar_w(M):
    """west breach: a mitten on a bent bar, three letters behind a loose stone"""
    t = bars(M, 523)[2]; M.bag(np.array(t) + (.6, 0, 2.2), 4.4, 2.6, 6.6, 'bag2', 0) if M.q < 2 else None
    if M.q == 0: M.tube(np.array(t) + (.4, 1.2, .6), np.array(t) + (.8, 3.6, 3.2), .9, .7, 6, 0, 'strap', 'strap', rep=0); [M.box((1.2 + .5 * k, 3.4 - k, 63 + .5 * k), (7.5, 5, .14), 'strap', 'strap', rot(12 * k, 24), 0) for k in range(3)]


def rebar_e(M):
    """east breach: the wheel of a doll's pram, cut wire"""
    t = bars(M, 541)[1]; n = (16, 10, 6)[M.q]; R = rot(90, 0, 78); c = np.array((10, 9, 5.4)); M.lathe([(5.0, -.5), (5.4, 0), (5.0, .5), (4.5, 0), (5.0, -.5)], n, 'tyre' if False else 'black', c, R, 60)
    if M.q < 2: [M.tube(c, c + R @ (math.cos(a) * 4.7, math.sin(a) * 4.7, 0), .22, None, 3, 0, 'zinc', 'zinc', caps=(0, 0), rep=0) for a in np.arange(6) * math.pi / 3]; M.lathe([(0, -.8), (.9, -.8), (.9, .8), (0, .8)], 6, 'zinc', c, R)
    if M.q == 0:
        for j in range(2): q = [np.array((-2, -5 + 9 * j, 126 - 4 * j)) + (k * 2.6, 2.4 * math.sin(k * 1.4 + j), -k * k * .55 + 2 * math.cos(k * 1.7)) for k in range(7)]; [M.tube(a, b, .28, None, 3, 0, 'rust', 'rust', caps=(0, 0), rep=0) for a, b in zip(q, q[1:])]


def crane(M):
    """water crane of the roundhouse in straw rope, arm parked along the track, fire basket at its foot. Origin = the column; arm towards +x; 130 high"""
    r = M.r; n = (14, 9, 6)[M.q]; M.lathe([(11, -6), (11, 2.4), (8.4, 3), (7.2, 9), (5.6, 10)], n, 'rust', (0, 0, 0), None, 35); [bolt(M, (math.cos(a) * 9.4, math.sin(a) * 9.4, 2.6), None, 1.3) for a in np.arange(6) * math.pi / 3 + .2]
    k = (22, 9, 2)[M.q]; pr = []; [pr.extend(((6.6 + .5 * math.sin(i * 1.7), 10 + 78 * i / k), (7.5 + .5 * math.sin(i * 1.7), 10 + 78 * (i + .5) / k))) for i in range(k)]; M.lathe([(5.4, 9.6)] + pr + [(5.4, 88)], n, 'loose', (0, 0, 0), None, 60)
    M.lathe([(5.0, 86), (5.0, 104), (6.6, 105), (6.6, 108), (5.4, 109), (5.4, 121), (6.4, 122), (6.4, 125), (3.0, 129), (0, 130)], n, 'paint', (0, 0, 0), None, 35); M.tube((4, 0, 116), (58, 0, 118), 3.9, 3.4, n, 1, 'paint', 'rust', rep=0)
    M.tube((58, 0, 118.4), (63, 0, 112), 3.9, 3.6, n, 0, 'paint', 'rust', rep=0); M.tube((3, 0, 127), (46, 0, 121), .7, None, 5, 0, 'rust', 'rust', caps=(0, 0), rep=0); M.snowbar((8, 0, 116.2), (56, 0, 118.1), 3.9, 1.6)
    h = [(63, 0, 113), (64.5, 0, 98), (61, 0, 82), (50, 0, 72), (36, 0, 77), (22, 0, 88), (8, 0, 94)]; [M.tube(a, b, 3.2 - .16 * i, 3.04 - .16 * i, (9, 6, 4)[M.q], 0, 'beam1', 'black', caps=(0, i == 5), rep=0) for i, (a, b) in enumerate(zip(h, h[1:]))]; M.tube((61, 0, 84), (57, 0, 114), .45, None, 4, 0, 'rope', 'rope', caps=(0, 0), rep=0)
    if M.q < 2: M.lathe([(6.2, -.6), (6.8, 0), (6.2, .6), (5.6, 0), (6.2, -.6)], 12, 'rust', (0, -8.6, 98), rot(0, 0, 90)); [M.box((0, -8.6, 98), (12, .9, .9), 'rust', 'rust', rot(0, a), 0) for a in (0, 60, 120)]; M.tube((0, -8.6, 98), (0, 0, 98), .9, None, 5, 0, 'rust', 'rust', rep=0)
    [icicle(M, (62 + 2.6 * math.cos(a), 2.6 * math.sin(a), 112), l, 1.0) for a, l in ((0, 15), (1.4, 9), (2.7, 12), (4.0, 19), (5.2, 7))]
    b = np.array((-19.0, 9.0, 0)); m = (12, 8, 0)[M.q]
    if m:
        [M.lathe([(q, z), (q + .2, z), (q + .2, z + 1.6), (q, z + 1.6), (q, z)], m, 'rust', b, None, 25) for q, z in ((6.4, 5), (7.2, 11), (8, 18.6))]; [M.box(b + (math.cos(a) * 7, math.sin(a) * 7, 10), (20, 1.3, .45), 'rust', 'rust', rot(math.degrees(a)) @ rot(0, -85), 0) for a in np.arange(m // 2 + 2) * 2 * math.pi / (m // 2 + 2)]
        M.lathe([(6.0, 6), (6.8, 13), (5.6, 15.6), (2.4, 17), (0, 17.2)], m, 'black', b, None, 60); M.disc(b + (0, 0, 16.4), 5.0, np.eye(3), 'ember', m, 0)
    M.snow((9, -3, -1.2), 34, 26, 2.6, 0, (6, 5), over=0) if M.q == 0 else None; M.hull([(math.cos(a) * 9, math.sin(a) * 9, z) for a in np.arange(8) * math.pi / 4 for z in (-4, 126)]); M.hbox(-27.5, -10.5, .5, 17.5, 0, 20)


def post(M):
    """concrete stop post, 24 thick, 51 high: a groove round the neck, chipped foot, snow on its head"""
    n = (16, 10, 6)[M.q]; pr = [(12.6, -10), (12.3, 2), (11.6, 4), (11.6, 38), (10.6, 39), (10.6, 41), (11.6, 42), (11.6, 46), (9.6, 48.6), (0, 49)]; M.lathe(pr if M.q == 0 else pr[2:4] + pr[-2:] if M.q == 1 else [(11.8, -4), (11.4, 48.8)], n, 'concrete', (0, 0, 0), None, 30, around=1)
    if M.q == 2: M.disc((0, 0, 48.8), 11.4, np.eye(3), 'salt', n, 0)
    else: M.snow((0, 0, 47.6), 18.5, 18.5, 2.4, over=0, pw=2.0)
    M.hull([(math.cos(a) * 11.6, math.sin(a) * 11.6, z) for a in np.arange(8) * math.pi / 4 for z in (-6, 48)])


def pump(M):
    """yard pump in straw and sacking with a stone trough, back to a wall at y = -9: 32 x 20 x 54"""
    M.box((-9, 0, 24), (54, 7.6, 7.6), 'beam1', 'bend1', rot(0, 90), .8); M.box((-9, 0, 51.6), (10.5, 10.5, 2), 'board1', 'plankend', None, .3); M.snow((-9, 0, 52.4), 10, 10, 2.8, 0, (4, 4), over=0); n = (10, 7, 5)[M.q]
    k = (11, 5, 1)[M.q]; pr = []; [pr.extend(((6.2, 6 + 26 * i / k), (7.1, 6 + 26 * (i + .5) / k))) for i in range(k)]; M.lathe([(5.2, 5)] + pr + [(5.2, 32.6)], n + 2, 'loose', (-9, 0, 0), None, 60)
    M.bag((-9, 0, 34.6), 12.5, 12.5, 6, 'bag1', 30) if M.q < 2 else None; M.tube((-9, 0, 40), (3.5, 0, 38.4), 1.9, 1.7, n, 0, 'rust', 'rust', rep=0); M.tube((3.2, 0, 38.8), (5.2, 0, 34.6), 1.8, 1.6, n, 0, 'rust', 'black', rep=0)
    h = [(-12, 0, 46), (-19, 0, 47), (-22.4, 0, 41), (-22.6, 0, 27), (-24.4, 0, 21)]; [M.tube(a, b, .95, None, (6, 4, 3)[M.q], 0, 'rust', 'rust', caps=(i == 0, i == 3), rep=0) for i, (a, b) in enumerate(zip(h, h[1:]))]
    c = (8, 0, 0)                                                              # trough: four walls and a sheet of ice
    [M.box((8, s * 6.1, 8), (30, 2.8, 17), 'stone', 'stone', None, .7) for s in (-1, 1)]; [M.box((8 + s * 13.6, 0, 8), (2.8, 11, 16.6), 'stone', 'stone', None, .5) for s in (-1, 1)]; M.box((8, 0, 11.4), (25, 10, 1), 'salt', 'salt', None, 0, 'xXyYz')
    M.disc((13, 1, 12.0), 2.8, np.eye(3), 'black', 8, 0) if M.q < 2 else None; M.lathe([(3.4, 11.8), (2.2, 14.5), (1.0, 19), (.3, 24)], 7, 'salt', (5.4, 0, 0), None, 60) if M.q < 2 else None; [icicle(M, (x, -7.6, 15.4), l, .8) for x, l in ((-2, 6), (1, 9), (4.5, 4), (15, 7), (18, 5))]; icicle(M, (5.2, 0, 34.4), 7, .8)
    M.snow((-9, 0, -.6), 20, 17, 2.4, 0, (5, 4), over=0) if M.q == 0 else None; M.hbox(-6.8, 23, -7.5, 7.5, -.5, 16.5); M.hbox(-13, -5, -4, 4, -3, 52.6)


# name: (builder, surface, colour in the drawing, distances where the next mesh takes over in units at 1080p)
WEST, EAST = '196 160 52', '150 158 160'
MODELS = {k: (globals()[k], s, t) for k, s, t in (('logs', 'wood', None), ('firewood', 'wood', None), ('woodshed', 'wood', None), ('bales', 'dirt', None), ('sleepers', 'wood', None), ('bags_a', 'sand', None), ('bags_b', 'sand', None), ('bagrow', 'sand', None),
    ('saltsacks', 'sand', '112 124 96'), ('tarpload', 'wood', '104 112 82'), ('hedgehog', 'metal', None), ('booth', 'metal', '128 142 140'), ('phone', 'metal', WEST), ('tractor', 'metal', '152 60 44'), ('trailer', 'wood', '92 112 84'), ('haywagon', 'dirt', None), ('panels', 'concrete', None),
    ('splinter', 'wood', None), ('pipes', 'concrete', None), ('trunk', 'wood', None), ('rock', 'rock', None), ('graves', 'rock', None), ('cross', 'rock', None), ('churns', 'metal', None), ('tub', 'metal', '120 104 92'),
    ('hallrod', 'metal', None), ('colguard', 'metal', None), ('basehub', 'wood', None), ('basemill', 'rock', None), ('baserail', 'concrete', None), ('basecross', 'metal', '116 124 126'), ('drum', 'metal', None), ('rebar', 'metal', None), ('rebar_w', 'metal', None), ('rebar_e', 'metal', None),
    ('crane', 'metal', '74 84 78'), ('pump', 'wood', None), ('post', 'concrete', None), ('loader_e', 'metal', '158 104 58'), ('loadsnow', 'snow', None), ('marker', 'plastic', '224 222 214'), *((k, 'snow', None) for k in SNOWED))}
SECOND = ('hallrod', 'colguard', 'basehub', 'basemill', 'baserail', 'basecross', 'drum', 'rebar', 'rebar_w', 'rebar_e', 'crane', 'pump', 'post', 'loader_e', 'loadsnow', 'marker', *SNOWED)          # small things at flags, gates and yards


# ================================================================ drawing on the processor: the sheets with their normals, sun with shadow, sky, snow on what looks up
EMBER_PIC = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/own/ember/out/materials/coldfront/props/cf_ember_color.png'


class View:
    def __init__(self):
        sys.path[:0] = [ROOT + '/test/gen']; import raster_cpu; self.R = raster_cpu; self.T = {}
        for s in ('wood', 'soft', 'hard'): self.T[s] = {k: np.asarray(Image.open('%s/%s/tex/cf_out_%s_%s.png' % (ADD, REL, s, k)).resize((N, N)) if k in ('ao', 'tint') else Image.open('%s/%s/tex/cf_out_%s_%s.png' % (ADD, REL, s, k))) for k in ('color', 'normal', 'ao', 'tint')}
        w = GROUND + 'materials/coldfront/ground/cf_salt_'; c, n = (np.asarray(Image.open(SNOWPIC + 'cf_w_snow_%s.png' % k).convert('RGB')) for k in ('color', 'normal')); self.T['snow'] = dict(color=c, normal=n, ao=np.full(c.shape[:2], 255, 'u1'), tint=np.zeros(c.shape[:2], 'u1')); c = np.asarray(Image.open(EMBER_PIC).convert('RGB')); self.T['ember'] = dict(color=c, normal=np.broadcast_to(np.array((128, 128, 255), 'u1'), c.shape), ao=np.full(c.shape[:2], 255, 'u1'), tint=np.zeros(c.shape[:2], 'u1'))
        for k, v in (('hay', 'hay_bale_color*'), ('straw', 'hay_bale_straw_color*')):
            f = OUT + '/ref/' + k + '.png'
            if not os.path.exists(f): sys.path[:0] = [ROOT + '/tools/gen']; import view_town as VT; R_ = VT.vtexread; q = next(q for q in R_.refs(R_.vpk_read(FOREIGN[k] + '_c')) if '_color_' in q); R_.decode_vtex(R_.vpk_read(q + '_c'), 0).convert('RGBA').save(f)
            a = np.asarray(Image.open(f).resize((1024, 1024))); self.T[k] = dict(color=a[..., :3], normal=np.broadcast_to(np.array((128, 128, 255), 'u1'), a[..., :3].shape), ao=np.full(a.shape[:2], 255, 'u1'), tint=np.zeros(a.shape[:2], 'u1')); self.alpha = a[..., 3]

    def holes(self, item, k=64):
        """alpha test for the drawings: a straw card becomes small squares, those over a hole are left out; both sides"""
        P, NN, U, S, *rest = item; s = S == 'straw'
        if not s.any(): return item
        A, B = P[s].reshape(-1, 2, 3, 3), U[s].reshape(-1, 2, 3, 2); out = [P[~s]], [NN[~s]], [U[~s]]; g = np.linspace(0, 1, k + 1); x, y = np.meshgrid(g, g, indexing='ij'); x, y = x[..., None], y[..., None]
        for p, u, n in zip(A, B, NN[s].reshape(-1, 2, 3, 3)[:, 0, 0]):
            f = lambda q: (q[0, 0] * (1 - x) + q[0, 1] * x) * (1 - y) + (q[1, 2] * (1 - x) + q[0, 2] * x) * y; G, V = f(p), f(u); q = lambda a: np.stack([a[:-1, :-1], a[1:, :-1], a[1:, 1:], a[:-1, :-1], a[1:, 1:], a[:-1, 1:]], 2).reshape(-1, 2, 3, a.shape[-1]); g_, v = q(G), q(V); m = v.mean((1, 2)); ok = self.alpha[np.clip((m[:, 1] * 1024).astype(int), 0, 1023), np.clip((m[:, 0] * 1024).astype(int), 0, 1023)] > 110; g_, v = g_[ok].reshape(-1, 3, 3), v[ok].reshape(-1, 3, 2)
            for a, b in ((g_, v), (g_[:, ::-1], v[:, ::-1])): out[0].append(a); out[1].append(np.broadcast_to(n, a.shape)); out[2].append(b)
        p, n, u = (np.concatenate(q) for q in out); return (p, n, u, np.concatenate([S[~s], np.full(len(p) - (~s).sum(), 'straw', dtype=S.dtype)]), *rest)

    def draw(self, items, eye, target, fov=35.0, size=(700, 520), ss=2, sun=(222.0, 34.0), facing=True, ground=True, cull=True):
        """items: [(P, N, U, S, tint or None)]"""
        items = [self.holes(i) for i in items]
        W, H = size[0] * ss, size[1] * ss; eye, target = np.array(eye, float), np.array(target, float); d = target - eye; yaw, pitch = math.degrees(math.atan2(d[1], d[0])), math.degrees(math.asin(d[2] / np.linalg.norm(d))); f, s, u = self.R._basis(yaw, pitch); k = W / 2 / math.tan(math.radians(fov) / 2)
        P = np.concatenate([i[0] for i in items]); NN = np.concatenate([i[1] for i in items]); U = np.concatenate([i[2] for i in items]); S = np.concatenate([i[3] for i in items]); tint = np.concatenate([np.tile(np.array([int(v) for v in (i[4] or '255 255 255').split()]) / 255.0, (len(i[0]), 1)) for i in items])
        if ground: g = 4000.0; q = np.array([(-g, -g, 0), (g, -g, 0), (g, g, 0), (-g, g, 0)]) + (target[0], target[1], 0); P = np.concatenate([P, q[[0, 1, 2]][None], q[[0, 2, 3]][None]]); NN = np.concatenate([NN, np.tile((0, 0, 1.0), (2, 3, 1))]); U = np.concatenate([U, (P[-2:, :, :2] / 128)]); S = np.concatenate([S, ['snow'] * 2]); tint = np.concatenate([tint, np.full((2, 3), .80)])
        D = P - eye; w = D @ f; T = np.stack([(D @ s) * k + w * W / 2, -(D @ u) * k + w * H / 2, w], -1); Z = np.full((H, W), 1e30); I = np.full((H, W), -1, np.int64); B = np.zeros((H, W, 2)); ids = np.nonzero((w > 2).any(1) & (np.einsum('ij,ij->i', np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), eye - P[:, 0]) > 0 if cull else True))[0]; self.R._raster(T[ids], ids, W, H, 2.0, False, Z, I, B, None, 32)
        sy, sp = map(math.radians, sun); L = np.array((math.cos(sy) * math.cos(sp), math.sin(sy) * math.cos(sp), math.sin(sp))); ls = unit(np.cross(-L, (0, 0, 1.0))); lu = np.cross(ls, -L); r = max(120.0, np.ptp(P[:-2 or None, :, :2], (0, 1)).max() * .75 if ground else 200); M = 2048; X = P - target; A = np.stack([(X @ ls / r + 1) * M / 2, (X @ lu / r + 1) * M / 2, -(X @ L)], -1); SZ = np.full((M, M), 1e30); self.R._raster(A, np.arange(len(P)), M, M, 0.0, True, SZ, np.full((M, M), -1, np.int64), np.zeros((M, M, 2)), None, 16)
        hit = I >= 0; i = I[hit]; b = np.c_[B[hit], 1 - B[hit].sum(1)]; pos = np.einsum('ni,nij->nj', b, P[i]); n = unit(np.einsum('ni,nij->nj', b, NN[i])); uv = np.einsum('ni,nij->nj', b, U[i]); gn = np.cross(P[i, 1] - P[i, 0], P[i, 2] - P[i, 0]); back = np.einsum('ij,ij->i', gn, eye - pos) < 0; col = np.zeros((len(i), 3), 'f4'); ao = np.ones(len(i), 'f4')
        du1, du2 = U[i, 1] - U[i, 0], U[i, 2] - U[i, 0]; e1, e2 = P[i, 1] - P[i, 0], P[i, 2] - P[i, 0]; det = du1[:, 0] * du2[:, 1] - du2[:, 0] * du1[:, 1]; det = np.where(np.abs(det) < 1e-12, 1e-12, det); tg = (e1 * du2[:, 1:2] - e2 * du1[:, 1:2]) / det[:, None]; bt = -(e2 * du1[:, :1] - e1 * du2[:, :1]) / det[:, None]; tg = unit(tg - n * np.einsum('ij,ij->i', tg, n)[:, None]); bt = unit(bt - n * np.einsum('ij,ij->i', bt, n)[:, None])
        px = Z[hit] / k; den = np.sqrt(np.abs(det) / (np.linalg.norm(gn, axis=1) + 1e-9)) * px * N
        for m in np.unique(S[i]):
            h = np.nonzero(S[i] == m)[0]; t = self.T[m]; z = t['color'].shape[0]; lv = int(np.clip(round(math.log2(max(1, np.median(den[h]) * z / N))), 0, 4)); q = 2 ** lv; pool = lambda a: a if not lv else a[:z // q * q, :z // q * q].reshape(z // q, q, z // q, q, -1).mean((1, 3)).squeeze()
            x, y = np.floor(uv[h, 0] * z / q).astype(int) % (z // q), np.floor(uv[h, 1] * z / q).astype(int) % (z // q); a = {c: pool(t[c])[y, x].astype('f4') / 255 for c in t}; c = a['color']; c = c * (1 - a['tint'][:, None] * (1 - tint[i[h]])) if m != 'snow' else c * np.where(i[h] >= len(P) - 2, .80, 1.0)[:, None]; nm = a['normal'][:, :3] * 2 - 1; col[h] = c ** 2.2; ao[h] = a['ao']; n[h] = unit(n[h] * nm[:, 2:3] + tg[h] * nm[:, :1] + bt[h] * nm[:, 1:2])
            if facing and m not in ('snow', 'ember', 'net', 'linen', 'paper', 'straw', 'hay'): v = np.clip((n[h, 2] - .66) / .20, 0, 1)[:, None] * .92; col[h] = col[h] * (1 - v) + (np.array((211, 217, 222)) / 255) ** 2.2 * v
        col[back] = (1, 0, 1); Y = pos + n * .8 - target; sx, sy_, sz = (Y @ ls / r + 1) * M / 2, (Y @ lu / r + 1) * M / 2, -(Y @ L); lit = np.zeros(len(i))
        for a_ in (-1, 0, 1):
            for b_ in (-1, 0, 1): x, y = (sx + a_ * 1.5).astype(int), (sy_ + b_ * 1.5).astype(int); ok = (x >= 0) & (y >= 0) & (x < M) & (y < M); lit += np.where(ok, sz <= SZ[np.clip(y, 0, M - 1), np.clip(x, 0, M - 1)] + 1.2, True) / 9
        dif = np.maximum(n @ L, 0) * lit; sky = (np.array((.20, .22, .25)) + np.array((.36, .42, .50)) * (n[:, 2:3] * .5 + .5)) * ao[:, None]; low = np.clip(pos[:, 2:3] / 14, 0, 1) * .3 + .7; c = col * (sky * low + np.array((1.02, .92, .78)) * 1.15 * dif[:, None]); img = np.empty((H, W, 3), 'f4'); img[:] = np.array((.62, .67, .71)) ** 2.2; img[hit] = c; img = img * 1.2 / (1 + .3 * img)
        img = img.reshape(size[1], ss, size[0], ss, 3).mean((1, 3)); return Image.fromarray((np.clip(img, 0, 1) ** (1 / 2.2) * 255).astype('u1'))


def draw(names, q=0, V=None, path=None, tall=False):
    V = V or View(); names = names or list(MODELS); os.makedirs(NOTES, exist_ok=True); out = []
    for m in names:
        M = mesh(m, q); P, NN, U, S = M.done(); hi, lo = P.max((0, 1)), P.min((0, 1)); r = np.linalg.norm(hi - lo) * .5; c = (hi + lo) / 2; c[2] = max(hi[2], 0) * .46; a = math.radians(-62); e = c + np.array((math.cos(a), math.sin(a), .38)) * r * 3.5; im = V.draw([(P, NN, U, S, MODELS[m][2])], e, c, 36); ImageDraw.Draw(im).text((6, 4), '%s  %dx%dx%d  %d tris' % (m, *(hi - lo)[:2], hi[2], len(P)), fill=(20, 20, 20)); out.append(im); print(m, [int(v) for v in lo], [int(v) for v in hi], len(P), flush=True)
    n = 3; W, H = out[0].size; S = Image.new('RGB', (W * min(n, len(out)), H * math.ceil(len(out) / n)))
    for k, im in enumerate(out): S.paste(im, (k % n * W, k // n * H))
    S.save(path or NOTES + '/new_%s.jpg' % ('_'.join(names)[:60]), quality=88)


# ================================================================ writing
KEYS = '''F_WETNESS 1|g_bFogEnabled 1|g_bModelTint2 0|g_bPuddlesOnVerticalSurfaces 0|g_bSnowLayer1 0|g_bSnowLayer2 1|g_bWetnessUseHeightmapAdjustments 0|g_nScaleTexCoord2UByModelScaleAxis 0|g_nScaleTexCoord2VByModelScaleAxis 0|g_nScaleTexCoordUByModelScaleAxis 0|g_nScaleTexCoordVByModelScaleAxis 0|g_nTextureAddressModeU 0|g_nTextureAddressModeV 0|g_nUVSet1 1|g_nUVSet2 1|g_nVertexColorMode2 2|MaterialLayerReferenceShaderId_1 -1|MaterialLayerReferenceShaderId_2 -1|g_flBlendSoftnessDistanceModifierStrength 1.0|g_flModelTintAmount 1.0|g_flTexCoordRotation1 0.0|g_flTexCoordRotation2 0.0|g_flWetnessDarkeningStrength1 1.0|g_flWetnessDarkeningStrength2 1.0|g_fPuddleRoughness 0.02|g_fPuddleSedimentHeight 0.9|g_fPuddleSedimentOpacity 0.25|g_fPuddleStrength 1.0|g_fRainStrength 0.0|g_fRippleStrength 0.0|g_fWetEdgeSpread 0.2|g_fWetEdgeStrength 0.5|g_fWetnessStrength 1.0|g_vColorTint [1.0 1.0 1.0 0.0]|g_vPuddleSedimentColor [0.619608 0.560784 0.501961 0.0]|g_vTexCoordCenter1 [0.5 0.5 0.0 0.0]|g_vTexCoordCenter2 [0.5 0.5 0.0 0.0]|g_vTexCoordOffset1 [0.0 0.0 0.0 0.0]|g_vTexCoordOffset2 [0.0 0.0 0.0 0.0]|g_vTexCoordScale1 [1.0 1.0 0.0 0.0]|TextureMetalness2 [0.0 0.0 0.0 0.0]'''
CORBEL = 'F_BLEND_BY_FACING_DIRECTION_2 1|F_USE_NEW_BLENDING 1|g_flBlendSoftness2 0.267|g_flFacingDirectionMaskSpread2 0.485|g_flNormalCombine2 1.0|g_flNormalReplace2 0.0|g_flUnderlyingHeightMapInfluence2 -1.0|g_fPuddleBlendSoftness 0.08|g_vFacingDirectionMaskSoftness2 0.2871'      # corbel_1_snow_blend_1.vmat


SNOWPIC = os.environ.get('COLDFRONT_WINTER', 'F:/CS2Offload/coldfront_partb_20261228/winter/addon') + '/materials/coldfront/winter/'; GLINT = (('g_flSnowGlintIntensity', '0.5'), ('g_flSnowGlintSparkle', '1.0'), ('g_flSnowGlintTwinkleAmount', '0.02'), ('g_flSnowGlintTwinkleSpeed', '5.0'))          # as winter_mats.GLINT


def materials():
    """the three sheets with snow on what looks up, and cf_out_snow: the slot the winter builder may swap"""
    d = ADD + '/' + REL; t = REL + '/tex/'; os.makedirs(d + '/tex', exist_ok=True); w = GROUND + 'materials/coldfront/ground/cf_salt_'; v = SNOWPIC + 'cf_w_snow_'          # the winter's own snow (tools/gen/winter_mats.py, after Valve's windy snow of cbble): caps and ground are one white, one grain, 256 u a picture
    if not os.path.exists(v + 'color.png'): raise SystemExit('make_props: no %scolor.png (tools/gen/winter_mats.py writes it)' % v)
    for k in ('color', 'normal'): Image.open(v + k + '.png').convert('RGB').resize((1024, 1024), Image.LANCZOS).save(d + '/tex/cf_out_snow_%s.png' % k)
    for k in ('rough', 'ao', 'height'): Image.open(w + k + '.png').convert('L').resize((512, 512), Image.LANCZOS).save(d + '/tex/cf_out_snow_%s.png' % k)
    q = lambda s: ['\t"%s" "%s"' % tuple(x.split(' ', 1)) for x in s.split('|')]; pics = lambda i, s, ks: ['\t"Texture%s%d" "%scf_out_%s_%s.png"' % (a, i, t, s, b) for a, b in ks]; A = (('Color', 'color'), ('AmbientOcclusion', 'ao'), ('Height', 'height'), ('Normal', 'normal'), ('Roughness', 'rough'))
    for s, snd in (('wood', 'wood'), ('soft', 'dirt'), ('hard', 'metal')):
        L = ['// mg_coldfront outside props, sheet %s (tools/make_props.py, AI-generated); keys as in models/de_cbble/exterior_architecture/corbel_1/corbel_1_snow_blend_1.vmat' % s, '"Layer0"', '{', '\t"shader" "csgo_environment_blend.vfx"'] + q(CORBEL) + q(KEYS) + ['\t"g_vTexCoordScale2" "[%.3f %.3f 0.0 0.0]"' % ((N / PPU / 256,) * 2)] + ['\t"%s" "%s"' % q_ for q_ in GLINT] + pics(1, s, A + (('TintMask', 'tint'), ('Metalness', 'metal'))) + pics(2, 'snow', A) + ['\t"TextureTintMask2" "[0.0 0.0 0.0 0.0]"', '\t"SystemAttributes"', '\t{', '\t\t"PhysicsSurfaceProperties1" "%s"' % snd, '\t\t"PhysicsSurfaceProperties2" "snow"', '\t}', '}']; open('%s/cf_out_%s.vmat' % (d, s), 'w', newline='\n').write('\n'.join(L) + '\n')
    p = lambda k: '%scf_out_snow_%s.png' % (t, k); import modelio
    modelio.write_vmat(ADD, REL + '/cf_out_snow.vmat', dict(color=p('color'), normal=p('normal'), rough=p('rough'), ao=p('ao')), 'mg_coldfront: snow lying on the outside props (tools/make_props.py, AI-generated). THE SLOT TO SWAP for another winter', extra=['"%s" "%s"' % q_ for q_ in (('g_bSnowLayer1', '1'),) + GLINT] + ['SystemAttributes', '{', '\tPhysicsSurfaceProperties "snow"', '}'])


def nets():
    """winter camouflage for world meshes: cf_out_net (knotted net with limed scrim, holes cut by alpha test, 128 u a picture) and cf_out_sheet (bed linen: across = its width with both hems, along = 64 u)"""
    import modelio; rel = 'materials/coldfront/out'; d = ADD + '/' + rel; os.makedirs(d, exist_ok=True); s = 1024; k = s // 32; r = rng(77); Y, X = np.mgrid[0:s, 0:s].astype('f4')
    a, b = (X + Y) % k, (X - Y) % k; cord = (np.minimum(a, k - a) < 1.7) | (np.minimum(b, k - b) < 1.7); knot = np.hypot(np.minimum(a, k - a), np.minimum(b, k - b)) < 4.2
    im = Image.new('L', (3 * s, 3 * s), 0); tone = Image.new('L', (3 * s, 3 * s), 0); d1, d2 = ImageDraw.Draw(im), ImageDraw.Draw(tone); n = 400                          # scrim: strips of cloth with cut lobes, woven through the net
    for q in range(n):
        x, y = r.uniform(0, s, 2); w = r.uniform(26, 58); l = r.uniform(60, 150); a = r.choice((.785, 2.356)) + r.normal(0, .35); m = 7; P = []
        for side in (1, -1):
            for j in (range(m) if side > 0 else range(m - 1, -1, -1)): u = (j / (m - 1) - .5) * l; v = side * w / 2 * (r.uniform(.25, .5) if j % 2 else r.uniform(.8, 1.15)); P.append((x + u * math.cos(a) - v * math.sin(a), y + u * math.sin(a) + v * math.cos(a)))
        c = int(60 + 190 * (q / n)) if r.random() < .8 else int(r.uniform(20, 60))
        for ox in (0, s, 2 * s):
            for oy in (0, s, 2 * s): e = [(px + ox, py + oy) for px, py in P]; d1.polygon(e, 255); d2.polygon(e, c)
    im = np.asarray(im)[s:2 * s, s:2 * s] > 0; t = np.asarray(tone, 'f4')[s:2 * s, s:2 * s] / 255; mask = im | cord | knot; g = noise(s, s, 60, 301, 5, .6); fine = noise(s, s, 7, 302, 3)
    lime = np.clip(step(.42, .60, g + (t - .5) * .5), 0, 1)[..., None]; q = mix(np.broadcast_to(rgb('6d6b5a'), (s, s, 3)), np.broadcast_to(rgb('c9ccca'), (s, s, 3)), lime[..., 0]) * (.55 + .5 * t + .2 * (fine - .5))[..., None]; q = np.where(im[..., None], q, rgb('5e5a4c') * (.8 + .5 * fine)[..., None])
    for _ in range(12): g_ = nd.maximum_filter(q * mask[..., None], (3, 3, 1), mode='wrap'); q = np.where(mask[..., None], q, g_); mask2 = nd.maximum_filter(mask, 3, mode='wrap'); mask, keep = mask2, mask if _ == 0 else keep
    H = nd.gaussian_filter(t * 5 + keep * 4 + fine * 2, 1.0, mode='wrap'); gy, gx = np.gradient(H); N_ = unit(np.stack([-gx, gy, np.ones_like(gx) * 1.0], -1)); out = lambda a, f: Image.fromarray((np.clip(a, 0, 1) * 255).astype('u1')).save('%s/%s.png' % (d, f))
    out(q, 'cf_out_net_color'); out(nd.gaussian_filter(keep.astype('f4'), .5, mode='wrap'), 'cf_out_net_mask'); out(N_ * .5 + .5, 'cf_out_net_normal'); flat = lambda v, f: Image.new('L', (4, 4), int(v * 255)).save('%s/%s.png' % (d, f)); flat(.93, 'cf_out_net_rough'); flat(1, 'cf_out_net_ao')
    w, h = 256, 512; Y, X = np.mgrid[0:h, 0:w].astype('f4'); f1 = noise(h, w, 60, 311, 4, .55, .5); f2 = noise(h, w, 18, 312, 3, .5, .4); q = np.broadcast_to(rgb('d6d7d3'), (h, w, 3)) * (.80 + .22 * f1 + .1 * f2)[..., None]; H = f1 * 16 + f2 * 5; e = np.minimum(X, w - 1 - X)
    hem = np.clip(1 - np.abs(e - 20) / 1.6, 0, 1) * (np.sin(Y * .8) > -.2); q = q * (1 - .22 * hem)[..., None]; H += (e < 20) * 2.5; bl = (np.abs(e - 30 - 4 * np.sin(Y * 2 * math.pi / 32)) < 1.8) | (np.hypot((Y % 32) - 16, e - 38) < 3); q = mix(q, np.broadcast_to(rgb('7c8ba6'), q.shape), bl * .55)
    lab = Image.new('L', (w, h), 0); ImageDraw.Draw(lab).text((150, 60), '17 B', 255, FontOf(26)); q = mix(q, np.broadcast_to(rgb('8a3b34'), q.shape), np.asarray(lab, 'f4') / 255 * .7); q = mix(q, q * rgb('a89a80') * 1.2, step(.6, .85, noise(h, w, 90, 313, 4)) * .5); gy, gx = np.gradient(H); out(q, 'cf_out_sheet_color'); out(unit(np.stack([-gx, gy, np.ones_like(gx)], -1)) * .5 + .5, 'cf_out_sheet_normal')
    for n_, a in (('net', rel + '/cf_out_net_mask.png'), ('sheet', None)): p = lambda k: '%s/cf_out_%s_%s.png' % (rel, n_ if k in ('color', 'normal') else 'net', k); modelio.write_vmat(ADD, '%s/cf_out_%s.vmat' % (rel, n_), dict(color=p('color'), normal=p('normal'), rough=p('rough'), ao=p('ao')), 'mg_coldfront: winter camouflage (tools/make_props.py, AI-generated); keys: create/modelio.py', alpha=a, backfaces=True, extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "carpet"', '}'])
    print('nets: %.0f %% of the picture is cloth or cord' % (keep.mean() * 100))


def thin(P, n=26):
    """points of a convex piece that matter: the furthest one in each of n directions"""
    from scipy.spatial import ConvexHull
    P = np.unique(np.round(P, 2), axis=0)
    if len(P) > n: i = np.arange(n) + .5; f = np.arccos(1 - 2 * i / n); g = math.pi * (1 + 5 ** .5) * i; D = np.stack([np.cos(g) * np.sin(f), np.sin(g) * np.sin(f), np.cos(f)], -1); P = P[np.unique((P @ D.T).argmax(0))]
    return P[ConvexHull(P).vertices]


def smd(path, P, NN, U, S):
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for m in ('wood', 'soft', 'hard', 'snow', 'ember', 'hay', 'straw'):
        for p, n, u in zip(P[S == m], NN[S == m], U[S == m]): L.append('cf_out_' + m); L += ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (p[j][1], -p[j][0], p[j][2], n[j][1], -n[j][0], n[j][2], u[j][0], 1 - u[j][1]) for j in (0, 1, 2)]
    open(path, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


HAY = 'materials/models/props/de_inferno/hr_i/hay_bale/hay_bale'
FOREIGN = dict(ember='materials/coldfront/props/cf_ember.vmat', hay=HAY + '.vmat', straw=HAY + '_straw.vmat')          # the glowing coals of tools/gen/ember.py; stock hay and its frayed straw patch (alpha tested, both sides) of hay_bale_a
SMALL = ('bagrow', 'hedgehog', 'graves', 'churns', 'trunk')


def models(names=()):
    import modelio; d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); j = OUT + '/props.json'; J = json.load(open(j)) if os.path.exists(j) and names else {}
    for m in names or MODELS:
        tri, ms, used, hs = [], [], set(), []
        for q in (0, 1, 2):
            M = mesh(m, q); P, NN, U, S = M.done(); a = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1); ok = a > 2e-3; P, NN, U, S = P[ok], NN[ok], U[ok], S[ok]; assert np.isfinite(P).all() and np.isfinite(NN).all() and np.isfinite(U).all(), m; tri.append(len(P)); used |= set(S); n = 'cf_out_%s_lod%d' % (m, q); ms.append(n); smd('%s/%s.smd' % (d, n), P, NN, U, S)
            if not q: H = [thin(h) for h in M.hulls]; X = P[(S != 'snow') & (S != 'straw')].reshape(-1, 3); X = X if len(X) else P.reshape(-1, 3); hi, lo = X.max(0), X.min(0); hz = P[S != 'straw'].reshape(-1, 3)[:, 2].max()
        for k, h in enumerate(H): n = 'cf_out_%s_hull%d' % (m, k); modelio.write_hull_smd('%s/%s.smd' % (d, n), [h]); hs.append(n)
        t = (0, 50, 115) if m in ('loader_e', 'loadsnow', *SNOWED) else (0, 18, 48) if m in SECOND else (0, 32, 85) if m in SMALL else (0, 50, 115); open('%s/cf_out_%s.vmdl' % (d, m), 'w', newline='\n').write(modelio.vmdl_text('cf_out_' + m, REL, ms, [('cf_out_%s.vmat' % s, FOREIGN.get(s) or '%s/cf_out_%s.vmat' % (REL, s)) for s in ('wood', 'soft', 'hard', 'snow', 'ember', 'hay', 'straw') if s in used], hs, surface=MODELS[m][1], lod_thresholds=[v / modelio.LOD_SCALE for v in t]))
        A = np.concatenate(H); J[m] = dict(tris=tri, min=lo.round(1).tolist(), max=hi.round(1).tolist(), top=round(float(hz), 1), solid=[A.min(0).round(1).tolist(), A.max(0).round(1).tolist()], hulls=len(H), slots=sorted(used)); print('%-10s %5d %5d %4d  %4d..%4d %4d..%4d top %4d  %d hulls' % (m, *tri, lo[0], hi[0], lo[1], hi[1], hz, len(H)), flush=True)
    json.dump(J, open(j, 'w'), indent=1)


def check():
    d = ADD + '/' + REL; J = json.load(open(OUT + '/props.json')); bad = []; import re
    for m, v in J.items():
        if v['tris'][0] >= 6000: bad.append('%s: %d triangles' % (m, v['tris'][0]))
        if not v['tris'][0] > v['tris'][1] > v['tris'][2]: bad.append('%s: distance meshes are not lighter: %s' % (m, v['tris']))
        if v['tris'][2] > 900: bad.append('%s: the far mesh has %d triangles' % (m, v['tris'][2]))
    if set(J) != set(MODELS) or len(J) > 25 + len(SECOND): bad.append('models: %d written, %d wanted' % (len(J), len(MODELS)))
    mb = 0
    for f in sorted(os.listdir(d)):
        if f.endswith('.vmat'):
            s = open(d + '/' + f, encoding='utf8').read(); ps = re.findall(r'"(models/[\w/]+\.png)"', s); bad += ['%s: no picture %s' % (f, p) for p in ps if not os.path.exists(ADD + '/' + p)]; ks = re.findall(r'^\t"?(Texture\w+)"?\s', s, re.M); bad += [f + ': a picture key twice'] * (len(ks) != len(set(ks)))
    for f in sorted(os.listdir(d + '/tex')): w, h = Image.open(d + '/tex/' + f).size; mb += w * h * (1.0 if 'color' in f or 'normal' in f else .5) * 4 / 3 / 1e6; bad += ['%s: %dx%d' % (f, w, h)] * (w & (w - 1) != 0 or h & (h - 1) != 0)
    if mb > 60: bad.append('pictures %.0f MB' % mb)
    print('make_props check: %d models, %.0f MB of pictures in video memory (one byte a pixel for colour and normal, half for the masks, with mips)' % (len(J), mb)); [print(' ', b) for b in bad]; print('ok' if not bad else 'NOT ok'); return bool(bad)


def main():
    a = sys.argv[1:] or ['all']; n = [x for x in a[1:] if x in MODELS]
    if a[0] in ('all', 'sheets'): sheets()
    if a[0] in ('all', 'sheets', 'models'): materials()
    if a[0] in ('all', 'nets'): nets()
    if a[0] in ('all', 'models'): models(n)
    if a[0] == 'draw': draw(n, int(next((x[2:] for x in a if x.startswith('q=')), 0)))
    if a[0] in ('all', 'models', 'nets', 'check'): return check()


if __name__ == '__main__': sys.exit(main())
