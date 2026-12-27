"""prints.py: the framed pictures in the houses of mg_coldfront, painted here on one picture: landscapes, brown photographs, a saint, an embroidered motto, a doctor's diploma, an old map.

  python tools/gen/prints.py [preview.jpg]      writes <inside>/addon/materials/coldfront/props/cf_prints.*, which tools/own_addon.py stages with the furniture. Without it no picture hangs
CELL: name -> (x, y, width, height in pixels, width and height of the picture in units, its frame). frame() gives the faces of one: a mitred moulding of four boards and the picture, 26 triangles,
all houses share one material. They took the place of the game's three frames, whose panels are blank. People, places and the doctor are invented. AI-generated (Claude) for skink52. Not seen in CS2."""
import math, os, random, sys
OUT = os.environ.get('COLDFRONT_PROPS_IN', 'F:/CS2Offload/coldfront_partb_20261228/inside') + '/addon'; NAME = 'materials/coldfront/props/cf_prints'; W, H = 2048, 1024
VMAT = '''// AI-generated (Claude) for skink52
Layer0
{
	shader "csgo_complex.vfx"
	TextureColor "%s_color.png"
	TextureRoughness "[0.620000 0.620000 0.620000 0.000000]"
	g_vColorTint "[1.000000 1.000000 1.000000 0.000000]"
	g_flModelTintAmount "0.000"
	g_bFogEnabled "1"
	SystemAttributes
	{
		PhysicsSurfaceProperties "paper"
	}
}
''' % NAME
CELL = {'lake': (4, 4, 600, 424, 34, 24, 'gilt'), 'winter': (612, 4, 578, 424, 30, 22, 'dark'), 'oldmap': (1198, 4, 530, 424, 30, 24, 'black'), 'motto': (1736, 4, 308, 142, 26, 12, 'dark'), 'class': (1736, 154, 308, 232, 20, 15, 'black'),
        'watermill': (4, 436, 700, 490, 30, 21, 'gilt'), 'family': (712, 436, 368, 490, 15, 20, 'black'), 'wedding': (1088, 436, 344, 470, 11, 15, 'gilt'), 'saint': (1440, 436, 300, 412, 16, 22, 'gilt'), 'diploma': (1748, 436, 296, 388, 16, 21, 'black')}
STRIP = {'dark': (4, 936), 'gilt': (4, 966), 'black': (4, 996)}; SLEN, SHIGH = 1400, 24                     # mouldings, 24 pixels from the outer edge to the picture


def size(name): w, h = CELL[name][4:6]; return w + 5.0, h + 5.0


def frame(name):
    """-> [(points (x along the wall, d away from it, z) round the middle, uv)]"""
    x, y, a, b, w, h, k = CELL[name]; e = 1.5; out = [([(-w / 2, .9, -h / 2), (w / 2, .9, -h / 2), (w / 2, .9, h / 2), (-w / 2, .9, h / 2)], [((x + i) / W, (y + j) / H) for i, j in ((e, b - e), (a - e, b - e), (a - e, e), (e, e))])]
    sx, sy = STRIP[k]; I = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]; g = lambda t: [(c + math.copysign(t, c), d + math.copysign(t, d)) for c, d in I]; R = [(g(2.5), 0, 0.0), (g(2.4), 1.9, .16), (g(1.1), 2.1, .6), (g(0), .9, 1.0)]
    for i in range(4):
        j = (i + 1) % 4; L = math.dist(I[i], I[j]) * 24; o = 40 * i
        for (p, d0, v0), (q, d1, v1) in zip(R, R[1:]): out.append(([(p[i][0], d0, p[i][1]), (p[j][0], d0, p[j][1]), (q[j][0], d1, q[j][1]), (q[i][0], d1, q[i][1])], [((sx + o + s) / W, (sy + 1 + v * (SHIGH - 2)) / H) for s, v in ((0, v0), (L, v0), (L, v1), (0, v1))]))
    return out


# ---------------------------------------------------------------- painting
def paint():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    from scipy import ndimage as nd
    F = 'C:/Windows/Fonts/'; font = lambda n, s: ImageFont.truetype(F + n + '.ttf', s); whole = Image.new('RGB', (W, H), (90, 78, 60)); S = 2; hexa = lambda c: np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], float)
    def noise(h, w, s, seed, o=4, k=.55):
        r = np.random.default_rng(seed); a = np.zeros((h, w)); g = 1.0; t = 0.0
        for _ in range(o): n = r.random((int(h / s) + 3, int(w / s) + 3)); a += g * nd.zoom(n, (h / (n.shape[0] - 2), w / (n.shape[1] - 2)), order=3)[:h, :w]; t += g; g *= k; s = max(2.0, s / 2)
        a /= t; return np.clip((a - a.mean()) / (a.std() * 4.5) + .5, 0, 1)
    def grad(h, w, stops):
        y = np.linspace(0, 1, h); c = np.stack([np.interp(y, [s for s, _ in stops], [hexa(q)[i] for _, q in stops]) for i in range(3)], -1); return np.repeat(c[:, None], w, 1)
    def ridge(a, y0, amp, scale, seed, lo, hi, tex=.25, rough=.6):
        """a line of hills with light from the left; everything under it is covered"""
        h, w = a.shape[:2]; l = noise(3, w, scale, seed, 6, rough)[1]; top = h * (y0 - amp * l); Y = np.arange(h)[:, None]; m = np.clip(Y - top[None], 0, 1); n = noise(h, w, scale * .35, seed + 1, 5, .62); s = np.clip(.5 + np.gradient(nd.gaussian_filter1d(top, 3)) * .9, 0, 1)[None]
        c = hexa(lo) + (hexa(hi) - hexa(lo)) * np.clip(.5 * s + .8 * (n - .3), 0, 1)[..., None]; a[:] = a * (1 - m[..., None]) + c * (1 + tex * (n - .5))[..., None] * m[..., None]; return top
    def firs(a, line, seed, n, hmin, hmax, col, snow=0):
        """fir trees with their feet on a line: function x -> y"""
        h, w = a.shape[:2]; im = Image.fromarray(np.clip(a, 0, 255).astype('u1')); D = ImageDraw.Draw(im); r = random.Random(seed)
        for x in sorted((r.uniform(-10, w + 10) for _ in range(n)), key=lambda x: line(x)):
            y = line(x); t = r.uniform(hmin, hmax); k = r.uniform(.75, 1.2); c = tuple(int(v * k) for v in hexa(col)); q = 9
            for i in range(q):
                b = y - t * i / q; e = t * .22 * (1 - i / q) + 1; j = r.uniform(.8, 1.2); D.polygon([(x - e * j, b), (x + e / j, b + 1), (x, b - t / q * 1.9)], c)
                if snow: D.polygon([(x - e * j, b), (x - e * .1, b - t / q * .2), (x, b - t / q * 1.9)], (206, 212, 218))
        a[:] = np.asarray(im, float)
    def oil(a, seed, crack=1.0):
        """brush, varnish that has gone yellow, fine cracks, dark corners"""
        im = Image.fromarray(np.clip(a, 0, 255).astype('u1')).filter(ImageFilter.ModeFilter(7)).filter(ImageFilter.GaussianBlur(1.1)); a = np.asarray(im, float); h, w = a.shape[:2]; n = noise(h, w, 9, seed, 2); s = nd.sobel(nd.gaussian_filter(n, (1, 3)), 0); a = a * (1 + .34 * np.clip(s, -.12, .12))[..., None]
        y, x = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]; a *= (1 - .34 * (np.maximum(np.abs(x), np.abs(y)) ** 6))[..., None]; c = np.clip(1 - np.abs(noise(h, w, 60, seed + 5, 5, .65) - .5) / .008, 0, 1); return a * (1 - .2 * crack * c)[..., None] * np.array([.98, .93, .78])
    def sepia(g, seed, fade=.12):
        """grey picture 0..1 -> brown photograph with a pale edge"""
        h, w = g.shape; g = nd.gaussian_filter(g, 2.3) + np.random.default_rng(seed).normal(0, .02, g.shape) + .06 * (noise(h, w, 120, seed) - .5); g = fade + (1 - 1.6 * fade) * np.clip(g, 0, 1); a = hexa('2a1a10') + (hexa('dcc7a0') - hexa('2a1a10')) * g[..., None]
        b = int(min(h, w) * .045); m = np.ones((h, w)); m[b:-b, b:-b] = 0; m = nd.gaussian_filter(m, 1.0)[..., None]; a = a * (1 - m) + hexa('d8caa8') * m; f = noise(h, w, 50, seed + 3, 5, .6); return a * (1 - .10 * np.clip((f - .80) * 4, 0, 1))[..., None]
    def person(D, x, y, t, dark, hat=0, skirt=0, sit=0, r=None, veil=0):
        """somebody in a studio, feet at y, t tall; drawn soft, in greys 0..255"""
        k = t / 7.4; hd = y - t + k * .62; sk = 196; c = dark; cl = min(255, dark + 26); sh = k * (1.02 if not skirt else .86)
        if skirt: D.polygon([(x - k * .62, y - t * .56), (x + k * .62, y - t * .56), (x + k * (1.5 if sit else 1.2), y), (x - k * (1.5 if sit else 1.2), y)], c)
        else: [D.polygon([(x + g * k * .08, y - t * .5), (x + g * k * .72, y - t * .5), (x + g * k * (.95 if sit else .66), y), (x + g * k * .2, y)], c) for g in (-1, 1)]
        D.polygon([(x - sh, y - t * .80), (x - k * .3, y - t * .845), (x + k * .3, y - t * .845), (x + sh, y - t * .80), (x + k * .74, y - t * .47), (x - k * .74, y - t * .47)], c)
        for g in (-1, 1): D.line([(x + g * sh * .88, y - t * .785), (x + g * sh * 1.12, y - t * .62), (x + g * k * (.5 if g > 0 or sit else 1.0), y - t * .475)], cl, int(k * .42)); hx = x + g * k * (.45 if g > 0 or sit else 1.0); D.ellipse((hx - k * .2, y - t * .495, hx + k * .2, y - t * .44), sk - 10)
        D.polygon([(x - k * .2, y - t * .845), (x + k * .2, y - t * .845), (x, y - t * .69)], 226 if not veil else 240); 0 if skirt else D.line([(x, y - t * .83), (x, y - t * .7)], 40, max(1, int(k * .13)))
        D.rectangle((x - k * .16, hd + k * .3, x + k * .16, hd + k * .8), sk - 34); 0 if not veil else D.polygon([(x - k * .5, hd - k * .5), (x + k * .5, hd - k * .5), (x + k * 1.3, y - t * .1), (x - k * 1.3, y - t * .1)], 205)
        D.ellipse((x - k * .52, hd - k * .66, x + k * .52, hd + k * .5), 48 if not hat else 60); D.ellipse((x - k * .40, hd - k * .52, x + k * .40, hd + k * .58), sk); D.ellipse((x + k * .05, hd - k * .4, x + k * .40, hd + k * .5), sk - 22)      # hair, face, its shaded side
        for g in (-1, 1): D.ellipse((x + g * k * .17 - k * .07, hd - k * .06, x + g * k * .17 + k * .07, hd + k * .05), 70); D.line([(x + g * k * .27, hd - k * .15), (x + g * k * .09, hd - k * .17)], 90, max(1, int(k * .07)))
        D.line([(x, hd), (x - k * .05, hd + k * .16)], 140, max(1, int(k * .07))); D.line([(x - k * .13, hd + k * .32), (x + k * .13, hd + k * .32)], 105, max(1, int(k * .08)))
        if hat: D.ellipse((x - k * .72, hd - k * .5, x + k * .72, hd - k * .26), 38); D.rectangle((x - k * .44, hd - k * .95, x + k * .44, hd - k * .36), 38)
    def studio(w, h, seed):
        g = .46 + .26 * (noise(h, w, 170, seed, 4) - .5); y, x = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]; g = g - .24 * np.clip(np.hypot(x * .9, y) - .5, 0, 1); g[int(h * .86):] = .34 + .1 * noise(h - int(h * .86), w, 30, seed + 1); return Image.fromarray((g * 255).astype('u1'))
    def cell(n): x, y, w, h = CELL[n][:4]; return w * S, h * S
    def put(n, a): x, y, w, h = CELL[n][:4]; whole.paste((a if isinstance(a, Image.Image) else Image.fromarray(np.clip(a, 0, 255).astype('u1'))).convert('RGB').resize((w, h), Image.LANCZOS), (x, y))
    # a lake between mountains, evening
    w, h = cell('lake'); a = grad(h, w, [(0, '7d93a8'), (.3, 'c9b79a'), (.5, 'e6c48e'), (1, 'd9b98a')]); a *= (1 + .16 * (noise(h, w, 260, 1, 5) - .5))[..., None]; ridge(a, .62, .42, 420, 2, '56606c', 'c6c2bc', .3, .55); ridge(a, .60, .20, 300, 5, '3d4a42', '7f8a62', .3)
    m = int(h * .60); b = a[2 * m - h if 2 * m > h else 0:m][::-1][:h - m]; b = nd.gaussian_filter(b, (5, 1.5, 0)) * .82; y = np.arange(h - m)[:, None]; b *= (1 + .10 * np.sin(y * .28 + 8 * noise(h - m, w, 200, 7)))[..., None]; a[m:m + len(b)] = b[:h - m] * .9 + hexa('8fa3ae') * .1; a[m - 2:m + 5] = hexa('e8d9b4')
    ridge(a, 1.02, .20, 700, 9, '2c3322', '6d6a3c', .5); firs(a, lambda x: h * (1.02 - .16 * (abs(x / w - .5) * 2) ** 1.5), 3, 26, h * .08, h * .26, '26352a'); put('lake', oil(a, 11))
    # a village church in deep winter
    w, h = cell('winter'); a = grad(h, w, [(0, '5d6f86'), (.45, 'b9b6b4'), (.62, 'dcc3ae'), (1, 'cfd3d6')]); ridge(a, .60, .26, 380, 21, '7f8b98', 'dfe2e4', .15); ridge(a, .70, .14, 260, 25, '46545a', '93a0a2', .3); firs(a, lambda x: h * .70, 5, 80, h * .07, h * .16, '34443f', 1); im = Image.fromarray(np.clip(a, 0, 255).astype('u1')); D = ImageDraw.Draw(im); g = h * .80
    D.rectangle((0, g - 40, w, h), (214, 218, 222)); cx = w * .56; D.rectangle((cx - 44, g - 330, cx + 44, g), (176, 160, 138)); D.rectangle((cx + 6, g - 330, cx + 44, g), (140, 126, 112)); D.polygon([(cx - 54, g - 326), (cx + 54, g - 326), (cx, g - 560)], (92, 74, 66)); D.polygon([(cx - 54, g - 326), (cx - 12, g - 326), (cx, g - 560)], (208, 212, 216)); D.line((cx, g - 560, cx, g - 596), (40, 36, 34), 5); D.line((cx - 12, g - 582, cx + 12, g - 582), (40, 36, 34), 5)
    D.rectangle((cx + 44, g - 150, cx + 270, g), (188, 170, 146)); D.polygon([(cx + 34, g - 146), (cx + 280, g - 146), (cx + 250, g - 250), (cx + 44, g - 250)], (222, 226, 230)); [D.rectangle((cx + x, g - 112, cx + x + 22, g - 42), (236, 186, 92)) for x in (78, 138, 198)]; D.rectangle((cx - 12, g - 270, cx + 12, g - 222), (60, 54, 52))
    for x, s, c in ((.08, 1.1, (150, 118, 92)), (.24, .9, (170, 150, 120)), (.36, 1.0, (134, 104, 86)), (.90, 1.2, (158, 134, 106))):
        X = w * x; q = 100 * s; D.rectangle((X - q * .8, g - q, X + q * .8, g + 14), c); D.polygon([(X - q, g - q * .94), (X + q, g - q * .94), (X, g - q * 1.86)], (226, 229, 232)); D.polygon([(X, g - q * 1.86), (X + q, g - q * .94), (X + q * .8, g - q * .94)], (182, 190, 200)); D.rectangle((X - q * .4, g - q * .62, X - q * .1, g - q * .25), (240, 190, 96)); D.rectangle((X + q * .2, g - q * .6, X + q * .46, g - q * .25), (62, 58, 60)); D.rectangle((X + q * .3, g - q * 1.8, X + q * .46, g - q * 1.3), (110, 74, 60))
    a = np.asarray(im, float).copy(); ridge(a, 1.0, .20, 520, 31, 'aeb8c4', 'f0f0ee', .1); im = Image.fromarray(np.clip(a, 0, 255).astype('u1')); D = ImageDraw.Draw(im)
    for k in range(16): t = k / 15; y = h * (1 - .20 * t); x = w * (.40 + .10 * math.sin(t * 4)); D.ellipse((x - 34 * (1 - t) - 6, y - 5, x + 34 * (1 - t) + 6, y + 5), (150, 158, 172))
    a = np.asarray(im, float).copy(); firs(a, lambda x: h * 1.0, 8, 7, h * .2, h * .36, '2c3b36', 1); put('winter', oil(a, 33, .6))
    # the water mill, summer; the mill of the town as it was
    w, h = cell('watermill'); a = grad(h, w, [(0, '7fa0b8'), (.4, 'd8dcc8'), (1, 'b8b878')]); a = a * (1 + .30 * (np.clip(noise(h, w, 240, 41, 6) - .45, 0, 1)))[..., None]; ridge(a, .56, .16, 420, 42, '6a7d72', 'a5b08a', .2); ridge(a, .62, .10, 240, 44, '3f5a34', '8a9c4c', .5); firs(a, lambda x: h * .60, 9, 26, h * .06, h * .14, '33492c')
    ridge(a, .66, .03, 300, 46, '7d8a40', 'c4b868', .3); im = Image.fromarray(np.clip(a, 0, 255).astype('u1')); D = ImageDraw.Draw(im); g = h * .74; x = w * .60
    D.polygon([(w * .36, h * .66), (w * .44, h * .66), (w * .62, h), (w * .06, h)], (112, 140, 150)); [D.line((w * (.36 - .3 * t) + 10, h * (.66 + .34 * t), w * (.44 + .18 * t) - 10, h * (.66 + .34 * t)), (176, 196, 198), 4) for t in (.1, .2, .32, .45, .6, .76, .92)]
    D.rectangle((x - 170, g - 230, x + 190, g + 10), (222, 210, 182)); D.rectangle((x + 60, g - 230, x + 190, g + 10), (196, 182, 156)); [D.line(l, (92, 64, 44), 13) for l in ((x - 170, g - 230, x + 190, g - 230), (x - 170, g - 112, x + 190, g - 112), (x - 166, g - 230, x - 166, g + 10), (x - 50, g - 230, x - 50, g + 10), (x + 60, g - 230, x + 60, g + 10), (x + 186, g - 230, x + 186, g + 10), (x - 166, g, x - 50, g - 112), (x + 60, g - 230, x + 186, g - 112))]
    D.polygon([(x - 206, g - 226), (x + 226, g - 226), (x + 160, g - 390), (x - 140, g - 390)], (150, 74, 52)); D.polygon([(x + 226, g - 226), (x + 160, g - 390), (x + 60, g - 390), (x + 90, g - 226)], (124, 60, 44)); [D.rectangle((x + o, g - z, x + o + 44, g - z + 60), (58, 62, 66)) for o, z in ((-130, 190), (-14, 190), (104, 190), (-14, 80))]; D.rectangle((x + 96, g - 90, x + 152, g + 8), (84, 58, 42))
    c = (x - 214, g - 36); D.ellipse((c[0] - 104, c[1] - 104, c[0] + 104, c[1] + 104), None, (74, 50, 36), 16); D.ellipse((c[0] - 74, c[1] - 74, c[0] + 74, c[1] + 74), None, (74, 50, 36), 8); [D.line((c[0], c[1], c[0] + 116 * math.cos(k * math.pi / 6), c[1] + 116 * math.sin(k * math.pi / 6)), (92, 64, 44), 9) for k in range(12)]
    a = np.asarray(im, float).copy(); r = random.Random(5); im = Image.fromarray(np.clip(a, 0, 255).astype('u1')); D = ImageDraw.Draw(im); [(D.ellipse((X + r.gauss(0, 74) - 26, Y + r.gauss(0, 60) - 22, X + r.gauss(0, 74) + 30, Y + r.gauss(0, 60) + 24), tuple(int(v * r.uniform(.7, 1.25)) for v in (78, 98, 46)))) if 0 else [D.ellipse((p - 24, q - 20, p + 24, q + 20), tuple(int(v * r.uniform(.7, 1.25)) for v in (78, 98, 46))) for p, q in [(X + r.gauss(0, 66), Y + r.gauss(0, 58))]] for X, Y in ((w * .13, h * .36), (w * .90, h * .42)) for _ in range(190)]
    [D.line((X, Y + 60, X + 6, h * .80), (72, 54, 40), 26) for X, Y in ((w * .13, h * .36), (w * .90, h * .42))]; put('watermill', oil(np.asarray(im, float), 47, .8))
    # the duchy as it was: an engraved map
    w, h = cell('oldmap'); a = np.ones((h, w, 3)) * hexa('d9c79c') * (1 + .16 * (noise(h, w, 150, 51, 5) - .5))[..., None]; f = noise(h, w, 300, 52, 5, .5)
    for lv in (.38, .5, .62): e = np.clip(1 - np.abs(f - lv) / .004, 0, 1)[..., None]; a = a * (1 - e * (.75 if lv == .5 else .22)) + hexa('4a3522') * e * (.75 if lv == .5 else .22)
    a = a * (1 - .30 * np.clip(.38 - f, 0, .1)[..., None] / .1 * (1 - hexa('9fb0a4') / 255)); a[(f > .5)] *= np.array([.98, .93, .86]); im = Image.fromarray(np.clip(a, 0, 255).astype('u1')); D = ImageDraw.Draw(im); ink = (62, 42, 26); r = random.Random(3)
    for _ in range(90):
        x, y = r.uniform(50, w - 50), r.uniform(50, h - 50)
        if f[int(y), int(x)] > .60: D.line((x - 9, y + 8, x, y - 8), ink, 2); D.line((x, y - 8, x + 9, y + 8), ink, 4)
    P = [(w * x, h * y) for x, y in ((.02, .30), (.16, .42), (.30, .38), (.44, .52), (.60, .48), (.78, .62), (.98, .56))]; Q = [((1 - t) ** 3 * a_[0] + 3 * t * (1 - t) ** 2 * (a_[0] + b_[0]) / 2 + 3 * t * t * (1 - t) * (a_[0] + b_[0]) / 2 + t ** 3 * b_[0], a_[1] + (b_[1] - a_[1]) * t * t * (3 - 2 * t) + 9 * math.sin(k * 2.1 + t * 11)) for k, (a_, b_) in enumerate(zip(P, P[1:])) for t in [i / 14 for i in range(15)]]; D.line(Q, (88, 104, 110), 8, 'curve')
    for x, y, t, s in ((.44, .47, 'Kaltenbrück', 34), (.20, .62, 'Salzgrund', 25), (.70, .38, 'Schacht', 25), (.80, .74, 'Oberau', 25), (.30, .24, 'Ellerkrug', 25), (.62, .80, 'Brackmund', 25), (.84, .22, 'Tarnwitz', 25)): X, Y = w * x, h * y; D.ellipse((X - 6, Y - 6, X + 6, Y + 6), (150, 50, 36), ink, 2); D.text((X + 12, Y - s * .7), t, font=font('georgiai', s), fill=ink)
    D.rectangle((14, 14, w - 14, h - 14), None, ink, 4); D.rectangle((24, 24, w - 24, h - 24), None, ink, 2); D.rectangle((44, h - 178, 424, h - 48), (222, 208, 168), ink, 3); D.text((234, h - 164), 'Das Salzland', font=font('georgiab', 46), fill=ink, anchor='ma'); D.text((234, h - 102), 'Anno 1794', font=font('georgiai', 34), fill=ink, anchor='ma'); X, Y = w - 110, 120
    for k in range(8): t = k * math.pi / 4; l = 62 if k % 2 == 0 else 34; D.polygon([(X + l * math.sin(t), Y - l * math.cos(t)), (X + 9 * math.sin(t + .8), Y - 9 * math.cos(t + .8)), (X, Y), (X + 9 * math.sin(t - .8), Y - 9 * math.cos(t - .8))], ink if k % 2 == 0 else (130, 100, 66))
    a = np.asarray(im, float); a = a * (1 - .10 * (np.abs(np.arange(w) - w * .5) < 2))[None, :, None]; put('oldmap', a * (1 - .25 * np.clip((noise(h, w, 120, 55) - .66) * 4, 0, 1))[..., None])
    # cross-stitch over a door
    w, h = cell('motto'); r = np.random.default_rng(6); a = np.ones((h, w, 3)) * hexa('d8d0b8'); im = Image.new('RGB', (w // 4, h // 4), (216, 208, 184)); D = ImageDraw.Draw(im); D.fontmode = '1'; q, p = im.size; red = (146, 40, 34)
    D.text((q / 2, 9), 'Grüß Gott,', font=font('georgiab', 21), fill=red, anchor='ma'); D.text((q / 2, 34), 'tritt ein!', font=font('georgiab', 21), fill=red, anchor='ma'); [D.point((x, y), red if (x + y) % 3 else (58, 84, 60)) for x in range(2, q - 2) for y in (3, 4, p - 5, p - 4) if (x // 2 + y) % 2 == 0]
    for x in (13, q - 14):
        for y in (20, 38, 54): [D.point((x + i, y + j), red if abs(i) + abs(j) < 3 else (58, 84, 60)) for i in range(-4, 5) for j in range(-4, 5) if abs(i) + abs(j) in (0, 1, 2, 4)]
    a = np.asarray(im.resize((w, h), Image.NEAREST), float); Y, X = np.mgrid[0:h, 0:w]; st = np.minimum(np.abs((X - Y) % 4 - 1.5), np.abs((X + Y) % 4 - 1.5)); put('motto', a * (.80 + .16 * (st < 1))[..., None] * (.9 + .2 * noise(h, w, 90, 61))[..., None])
    # photographs
    w, h = cell('family'); im = studio(w, h, 71); D = ImageDraw.Draw(im); [person(D, *q) for q in ((w * .30, h * .84, h * .62, 52, 0, 0), (w * .72, h * .84, h * .58, 92, 0, 1), (w * .50, h * .87, h * .47, 74, 0, 0))]; person(D, w * .26, h * .93, h * .47, 60, 0, 1, 1); person(D, w * .74, h * .93, h * .49, 44, 0, 0, 1); person(D, w * .50, h * .95, h * .30, 170, 0, 1); put('family', sepia(np.asarray(im, float) / 255, 72))
    w, h = cell('wedding'); im = studio(w, h, 75); D = ImageDraw.Draw(im); person(D, w * .36, h * .93, h * .76, 36, 1); person(D, w * .64, h * .94, h * .69, 226, 0, 1, veil=1); D.ellipse((w * .55, h * .54, w * .70, h * .63), 236); r = random.Random(4); [D.ellipse((x - 7, y - 7, x + 7, y + 7), r.choice((250, 170, 90))) for x, y in ((r.uniform(w * .55, w * .70), r.uniform(h * .54, h * .64)) for _ in range(40))]; g = np.asarray(im, float) / 255; Y, X = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]; v = np.clip((np.hypot(X, Y * .98) - .90) * 9, 0, 1); put('wedding', sepia(g * (1 - v) + .92 * v, 76))
    w, h = cell('class'); im = studio(w, h, 78); D = ImageDraw.Draw(im); D.rectangle((0, 0, w, h * .55), 120); [D.line((0, y, w, y), 104, 2) for y in range(0, int(h * .55), 14)]; D.rectangle((w * .42, h * .02, w * .58, h * .4), 60); r = random.Random(12)
    for row, (y, t, n) in enumerate(((.62, .44, 9), (.76, .42, 8), (.93, .42, 9))): [person(D, w * (.09 + .82 * (k + .5 * (row % 2)) / (n - .5)), h * y + r.uniform(-4, 4), h * t * r.uniform(.92, 1.06), r.choice((50, 70, 110, 150, 190)), 0, r.random() < .5) for k in range(n)]
    put('class', sepia(np.asarray(im, float) / 255, 79))
    # saint Nicholas, who looks after those on the water; gold ground gone dull
    w, h = cell('saint'); a = np.ones((h, w, 3)) * hexa('a88238') * (.72 + .5 * noise(h, w, 60, 81, 5))[..., None]; im = Image.fromarray(np.clip(a, 0, 255).astype('u1')); D = ImageDraw.Draw(im); c = w / 2; D.rectangle((14, 14, w - 14, h - 14), None, (92, 30, 24), 14); D.ellipse((c - 150, 70, c + 150, 370), (196, 158, 72), (92, 30, 24), 6)
    D.polygon([(c - 210, h - 21), (c - 176, 470), (c - 96, 372), (c + 96, 372), (c + 176, 470), (c + 210, h - 21)], (118, 34, 30)); D.polygon([(c - 60, 380), (c + 60, 380), (c + 74, h - 21), (c - 74, h - 21)], (54, 70, 88)); [D.line((c + g * o, 400 + o, c + g * (o + 46), h - 24), (82, 22, 22), 7) for g in (-1, 1) for o in (84, 118, 146)]; D.polygon([(c - 88, 376), (c + 88, 376), (c + 26, 560), (c + 26, h - 60), (c - 26, h - 60), (c - 26, 560)], (222, 212, 184))
    for y in (450, 560, 670): D.rectangle((c - 7, y - 26, c + 7, y + 26), (50, 40, 36)); D.rectangle((c - 24, y - 7, c + 24, y + 7), (50, 40, 36))
    D.ellipse((c - 66, 138, c + 66, 316), (176, 132, 92)); D.polygon([(c - 62, 250), (c + 62, 250), (c + 44, 350), (c, 396), (c - 44, 350)], (206, 200, 186)); D.ellipse((c - 70, 126, c + 70, 214), (206, 200, 186)); D.ellipse((c - 54, 152, c + 54, 268), (184, 140, 98)); [D.ellipse((c + g * 24 - 11, 206, c + g * 24 + 11, 220), (40, 28, 22)) for g in (-1, 1)]; [D.arc((c + g * 24 - 19, 188, c + g * 24 + 19, 222), 200, 340, (74, 50, 36), 5) for g in (-1, 1)]; D.line((c, 214, c - 5, 250), (124, 84, 56), 6); D.line((c - 17, 274, c + 17, 274), (120, 54, 44), 6)
    D.rectangle((c - 178, 520, c - 82, 640), (120, 84, 40), (60, 36, 20), 6); D.rectangle((c - 146, 540, c - 114, 620), (198, 164, 84)); D.ellipse((c - 104, 560, c - 58, 612), (184, 140, 98)); D.polygon([(c + 112, 470), (c + 136, 460), (c + 150, 540), (c + 118, 560)], (184, 140, 98)); [D.line((c + 118 + 8 * k, 500, c + 112 + 13 * k, 446), (184, 140, 98), 9) for k in range(2)]; D.text((c, h - 66), 'S. Nikolaus', font=font('georgiab', 34), fill=(92, 30, 24), anchor='ma', stroke_width=5, stroke_fill=(176, 140, 62)); put('saint', oil(np.asarray(im, float), 83, 1.6))
    # the doctor's paper
    w, h = cell('diploma'); im = Image.fromarray(np.clip(np.ones((h, w, 3)) * hexa('e0d5b8') * (.94 + .1 * noise(h, w, 140, 91))[..., None], 0, 255).astype('u1')); D = ImageDraw.Draw(im); ink = (44, 36, 32); D.rectangle((20, 20, w - 20, h - 20), None, (96, 78, 48), 8); D.rectangle((36, 36, w - 36, h - 36), None, (96, 78, 48), 2)
    y = 74
    for t, f, s, g in (('Approbation', 'georgiab', 66, 100), ('als Arzt', 'georgiai', 42, 96), ('Herr Dr. med.', 'georgia', 32, 48), ('Konrad Ziemer', 'georgiab', 48, 84), ('hat die Staatsprüfung', 'georgia', 32, 46), ('mit dem Urteil', 'georgia', 32, 46), ('gut', 'georgiai', 44, 62), ('bestanden.', 'georgia', 32, 60)): D.text((w / 2, y), t, font=font(f, s), fill=ink, anchor='ma'); y += g
    D.ellipse((74, h - 196, 194, h - 76), (150, 40, 34)); D.ellipse((94, h - 176, 174, h - 96), (122, 28, 26)); D.line([(w - 300, h - 120), (w - 250, h - 160), (w - 230, h - 104), (w - 190, h - 150), (w - 150, h - 116), (w - 84, h - 140)], (40, 52, 110), 5, 'curve'); D.text((w - 190, h - 92), '14. 6. 1959', font=font('georgiai', 28), fill=ink, anchor='ma'); put('diploma', np.asarray(im, float))
    # mouldings: 0 = the outer edge
    for k, base, lite in (('dark', '3c2616', '7a5230'), ('gilt', '7a5a26', 'cda75c'), ('black', '1d1a18', '57504a')):
        x, y = STRIP[k]; v = np.linspace(0, 1, SHIGH)[:, None]; prof = .30 + .55 * np.exp(-((v - .30) / .12) ** 2) + .30 * np.exp(-((v - .66) / .10) ** 2) - .35 * np.exp(-((v - .47) / .05) ** 2) - .3 * (v > .9); n = noise(SHIGH, SLEN, 9, 95, 3); g = nd.gaussian_filter1d(noise(SHIGH, SLEN, 40, 96, 3), 20, axis=1)
        t = np.clip(prof + .30 * (n - .5) + .35 * (g - .5), 0, 1)[..., None]; a = hexa(base) + (hexa(lite) - hexa(base)) * t; a = a * (1 - .5 * (noise(SHIGH, SLEN, 22, 97, 4) > .86))[..., None] if k == 'gilt' else a; whole.paste(Image.fromarray(np.clip(a, 0, 255).astype('u1')), (x, y))
    return whole


if __name__ == '__main__':
    os.environ.setdefault('OMP_NUM_THREADS', '2'); im = paint(); os.makedirs(os.path.dirname('%s/%s' % (OUT, NAME)), exist_ok=True); im.save('%s/%s_color.png' % (OUT, NAME)); open('%s/%s.vmat' % (OUT, NAME), 'w', newline='\n').write(VMAT); print('written:', OUT, '%.1f MB on the disk' % (os.path.getsize('%s/%s_color.png' % (OUT, NAME)) / 1e6))
    if len(sys.argv) > 1: im.save(sys.argv[1], quality=88)
