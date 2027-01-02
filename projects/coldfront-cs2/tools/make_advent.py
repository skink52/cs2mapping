"""make_advent.py: the Advent market of mg_coldfront, shut when the town was cleared: the spruce on the square with its electric candles, closed wooden stalls, bulbs and fir garland over the streets, the tree seller's rail,
wreaths, candle arches and paper stars. Geometry and pictures by code.

  python tools/make_advent.py all                  sheets, materials, models -> <out>/addon (addon form), <out>/advent.json (sizes, triangles), a check
  python tools/make_advent.py sheets|models|check|draw [names] [q=1] [yaw=-62]      one step; draw -> <out>/look/adv_<names>.jpg on the graphics card
Three materials of our own: cf_adv (canvas, painted boards, signs; snow on what looks up, keys as cf_yard), cf_adv_cut (fir boughs, garland, nets, straw stars; cut-outs) and cf_adv_glow (lamps and paper, lit and dead).
Fir sprigs come from the sheet of tools/make_green.py, wood, zinc and loose snow from tools/make_props.py. x = along the thing, y = across (its front looks to -y), z up from the ground. What hangs on a wall has it at x = 0 and
looks to +x, like the signs of tools/make_shops.py. AI-generated (Claude) for skink52. Checked offline, not compiled."""
import json, math, os, re, sys
for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ.setdefault(_k, '2')
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_props as MP, make_yard as MY
from make_props import noise, mix, step, rgb, rng, rot, unit, nd, lum, N, PPU, Image, ImageDraw

OUT = os.environ.get('COLDFRONT_ADVENT', 'F:/CS2Offload/coldfront_extras_20261229/advent'); ADD = OUT + '/addon'; REL = 'models/coldfront/advent'; GREEN = os.environ.get('COLDFRONT_GREEN', 'F:/CS2Offload/coldfront_extras_20261229/green') + '/addon/models/coldfront/green'
FIR = (0, 512, 512, 512)          # the spruce sprig on the sheet of make_green.py (CH['fir'] of green_sprigs.py): foot at the lower edge, 34 u high


# ================================================================ pictures
class Sheet(MP.Sheet):
    def save(self):
        d = ADD + '/' + REL + '/tex'; os.makedirs(d, exist_ok=True)
        for k, v in dict(color=self.c, normal=self.n, rough=self.r, ao=self.a, height=self.h, metal=self.m).items(): im = Image.fromarray(v); n = N if k == 'color' else N // 2 if k == 'normal' else N // 4; im.resize((n, n), Image.BOX).save('%s/cf_adv_%s.png' % (d, k))


def canvas(h, w, seed, a, b=None, n=9):
    """tent cloth: stripes that run up and down, weave, water marks, dirt along the lower edge"""
    Y, X = np.mgrid[0:h, 0:w].astype('f4'); st = ((X / w * n) % 1 < .5) if b else np.ones((h, w), bool); q = np.where(st[..., None], rgb(a), rgb(b or a)); f, g, big = noise(h, w, 60, seed, 5, .6), noise(h, w, 3, seed + 1, 2, .7), noise(h, w, 300, seed + 2, 3)
    q = q * (.66 + .16 * g + .22 * f + .18 * big)[..., None]; e = np.clip(1 - (h - 1 - Y) / 120, 0, 1) * (.4 + .8 * f); q = mix(q, np.broadcast_to(rgb('4d4437'), q.shape), np.clip(e * .5, 0, .5)); m = np.abs(f - .56) < .012; q = mix(q, q * .78, m * .8); return q, f * 6 + g * 1.2, .93


def boards(h, w, seed, paint, n=5, wear=.70):
    """painted boards side by side, the paint gone thin along edges and grain"""
    Y, X = np.mgrid[0:h, 0:w].astype('f4'); b = X / w * n; k = b.astype(int); e = np.minimum(b % 1, 1 - b % 1) * w / n; g = noise(h, w, 5, seed, 4, .65, 14.0).T; f = noise(h, w, 70, seed + 1, 5, .62); tone = rng(seed).uniform(.86, 1.12, n + 1)[k]
    q = np.broadcast_to(rgb(paint), (h, w, 3)) * ((.72 + .22 * g + .18 * f) * tone)[..., None]; wood = np.broadcast_to(rgb('7d7264'), (h, w, 3)) * (.55 + .6 * g)[..., None]; bare = step(wear, wear + .07, f * .62 + g * .30 + .22 * np.clip(1 - e / 7, 0, 1) + .12 * np.clip(1 - np.minimum(Y, h - Y) / 22, 0, 1)); q = mix(q, wood, bare); s = np.clip(1 - e / 2.6, 0, 1); q = q * (1 - .75 * s)[..., None]
    return q, g * 1.4 - s * 5 + (1 - bare) * .8, .62 + .25 * bare


def sign(w, h, text, back, fore, seed, f='BRLNSDB.TTF', frame=None):
    """a painted board: letters by a sign writer's brush with a shadow, brush marks, paint gone here and there"""
    k = 2; im = Image.new('RGB', (w * k, h * k), back); D = ImageDraw.Draw(im); s = int(h * .62)
    if frame: D.rounded_rectangle((8 * k, 8 * k, (w - 9) * k, (h - 9) * k), 14 * k, None, frame, 4 * k)
    while D.textlength(text, font=MY.font(s * k, f)) > (w - 60) * k: s -= 1
    for o, c in ((3 * k, tuple(int(v * .45) for v in back)), (0, fore)): D.text((w * k / 2 + o, h * k / 2 + o), text, c, font=MY.font(s * k, f), anchor='mm')
    q = np.asarray(im.resize((w, h), Image.LANCZOS), 'f4') / 255; g, n_ = noise(h, w, 4, seed, 3, .6, .06), noise(h, w, 46, seed + 1, 5, .64); Y, X = np.mgrid[0:h, 0:w]; e = np.minimum(np.minimum(X, w - X), np.minimum(Y, h - Y)); bare = step(.78, .84, n_ * .8 + g * .16 + .22 * np.clip(1 - e / 9, 0, 1)); q = q * (.80 + .14 * g + .12 * n_)[..., None]
    return mix(q, np.broadcast_to(rgb('74695a'), q.shape) * (.6 + .5 * g)[..., None], bare), (1 - bare) * 1.4 + g, .55 + .3 * bare


def paper(w, h, draw, seed):
    k = 2; im = Image.new('RGB', (w * k, h * k), (226, 220, 200)); draw(ImageDraw.Draw(im), k); q = np.asarray(im.resize((w, h), Image.LANCZOS), 'f4') / 255; f = noise(h, w, 60, seed, 5); return mix(q * (.84 + .16 * f)[..., None], np.broadcast_to(rgb('9c8a66'), q.shape), step(.66, .92, f) * .45), f * 3, .9


def sheet_adv():
    S = Sheet('adv', '6a6358'); red, cream, green, ink, gold = (150, 34, 28), (232, 222, 196), (30, 66, 46), (28, 26, 24), (206, 168, 84)
    for n, x, y, s, a, b in (('cv_red', 0, 0, 11, 'a8352c', 'd8ceb4'), ('cv_green', 1024, 0, 21, '4c6a55', 'd5ccb4')): q, H, r = canvas(512, 1024, s, a, b); S.put(n, x, y, q, H, r)
    for n, x, y, c, s, wear in (('sh_red', 1024, 512, '7d2c25', 41, .70), ('sh_green', 1536, 512, '35543f', 51, .70), ('sh_ochre', 0, 512, '8a7a5a', 61, .62)): q, H, r = boards(512, 512, s, c, 5, wear); S.put(n, x, y, q, H, r)
    for i, (n, t, bk, fg, fr) in enumerate((('s_mandeln', 'Gebrannte Mandeln', red, cream, gold), ('s_gluehwein', 'Glühwein', green, cream, gold), ('s_spielzeug', 'Holzspielzeug', (206, 184, 132), (110, 30, 24), (110, 30, 24)))): q, H, r = sign(1024, 160, t, bk, fg, 71 + 7 * i, frame=fr); S.put(n, 1024 * (i % 2), 1536 + 160 * (i // 2), q, H, r)
    def prices(D, k):
        D.rectangle((0, 0, 512 * k, 512 * k), (38, 40, 40)); f = lambda x, y, s, px, a='lm': D.text((x * k, y * k), s, (222, 220, 208), font=MY.font(px * k, 'segoesc.ttf'), anchor=a); f(256, 62, 'Christbäume', 62, 'mm'); D.line((90 * k, 108 * k, 420 * k, 104 * k), (222, 220, 208), 3 * k)
        for i, (a, b) in enumerate((('bis 1,20 m', '9,-'), ('bis 1,60 m', '14,-'), ('bis 2,00 m', '19,-'), ('Reisig, Bund', '2,50'))): f(46, 168 + 74 * i, a, 44); f(470, 168 + 74 * i, b, 46, 'rm')
        f(256, 462, 'alles frisch geschlagen', 32, 'mm')
    q, H, r = paper(512, 512, prices, 101); S.put('s_preis', 512, 1024, q, H, r)
    def shut(D, k):
        D.rectangle((0, 0, 256 * k, 46 * k), (120, 28, 24)); g = lambda y, s, px, c=ink, f='bahnschrift.ttf': D.text((128 * k, y * k), s, c, font=MY.font(px * k, f), anchor='mm'); g(24, 'Stadt Kaltenbrück', 23, (240, 234, 214)); g(82, 'Der Weihnachtsmarkt', 23); g(112, 'ist ab heute', 21); g(150, 'GESCHLOSSEN', 32); g(196, 'Standgeld wird erstattet.', 17); g(222, 'Die Buden bleiben stehen.', 17); g(272, '11. Dezember 1987', 18); g(300, 'Der Stadtrat', 18, f='segoesc.ttf')
    q, H, r = paper(256, 320, shut, 111); S.put('s_shut', 1024, 1024, q, H, r); return S


def sprig():
    x, y, w, h = FIR; t = GREEN + '/tex/cf_green_%s.png'; f = lambda k, m: Image.open(t % k).convert(m).resize((N, N), Image.LANCZOS).crop((x, y, x + w, y + h)); return np.dstack([np.asarray(f('color', 'RGB')), np.asarray(f('mask', 'L'))]), np.asarray(f('normal', 'RGB'))


class Cut:
    """colour, normal and cut-out, pasted together from many turned sprigs"""
    def __init__(self): self.c = np.zeros((N, N, 3), 'f4') + rgb('24382a'); self.n = np.zeros((N, N, 3), 'f4') + np.array((.5, .5, 1.0), 'f4'); self.a = np.zeros((N, N), 'f4'); self.C, self.Nm = sprig(); self.CH = {}; self.dark = self.shade(0); self.snow = self.shade(1)

    def shade(self, s):
        """the sprig with its snow taken away, or with more of it"""
        q = self.C[..., :3].astype('f4') / 255; g = lum(q); w = step(.36, .55, g); f = noise(512, 512, 40, 5, 4)
        out = mix(q, rgb('2c4a34') * (.45 + .75 * g)[..., None] * 1.1, w) if s == 0 else mix(q, np.broadcast_to(rgb('dfe6ea'), q.shape) * (.62 + .5 * g)[..., None], step(.45, .62, f) * .8 * (1 - w)); return np.dstack([np.clip(out, 0, 1) * 255, self.C[..., 3]]).astype('u1')

    def paste(self, box, x, y, deg, size, kind=None, tile=False, dim=1.0):
        """sprig with its foot at x, y of the box, pointing deg (0 = right, against the clock), size in px"""
        src = self.C if kind is None else (self.dark, self.snow)[kind]; s = int(size); R = Image.fromarray(src, 'RGBA').resize((s, s), Image.LANCZOS); M = Image.fromarray(self.Nm).resize((s, s), Image.LANCZOS); p = Image.new('RGBA', (2 * s, 2 * s)); p.paste(R, (s // 2, 0)); m = Image.new('RGB', (2 * s, 2 * s), (128, 128, 255)); m.paste(M, (s // 2, 0)); d = deg - 90
        p, m = np.asarray(p.rotate(d, Image.BICUBIC), 'f4') / 255, np.asarray(m.rotate(d, Image.BICUBIC), 'f4') / 255 * 2 - 1; a = math.radians(d); nx, ny = m[..., 0] * math.cos(a) - m[..., 1] * math.sin(a), m[..., 0] * math.sin(a) + m[..., 1] * math.cos(a); m = np.dstack([nx, ny, m[..., 2]]) * .5 + .5
        bx, by, bw, bh = box
        for o in ((-bw, 0, bw) if tile else (0,)):
            x0, y0 = int(x) - s + o, int(y) - s; u0, v0, u1, v1 = max(0, x0), max(0, y0), min(bw, x0 + 2 * s), min(bh, y0 + 2 * s)
            if u1 <= u0 or v1 <= v0: continue
            S = np.s_[by + v0:by + v1, bx + u0:bx + u1]; k = np.s_[v0 - y0:v1 - y0, u0 - x0:u1 - x0]; w = p[k][..., 3:]; self.c[S] = self.c[S] * (1 - w) + np.clip(p[k][..., :3] * dim, 0, 1) * w; self.n[S] = self.n[S] * (1 - w) + m[k] * w; self.a[S] = np.maximum(self.a[S], w[..., 0])

    def chart(self, name, box, tile=False): x, y, w, h = box; self.CH[name] = ('acut', x + (0 if tile else 2), y + 2, w - (0 if tile else 4), h - 4); return box

    def raw(self, name, box, col, a, hgt=None):
        x, y, w, h = self.chart(name, box); S = np.s_[y:y + h, x:x + w]; self.c[S], self.a[S] = col, a
        if hgt is not None: gy, gx = np.gradient(hgt); self.n[S] = unit(np.stack([-gx, gy, np.ones_like(gx)], -1)) * .5 + .5


def sheet_cut():
    K = Cut(); r = rng(401)
    for i, (n, x) in enumerate((('bough_a', 0), ('bough_b', 512), ('bough_c', 1024))):          # a bough of a big spruce, foot below, 100 u long: a stem, side shoots that get shorter towards the tip, needles in their real size
        b = K.chart(n, (x, 0, 512, 1024)); im = Image.new('L', (512, 1024), 0); D = ImageDraw.Draw(im); D.line((256, 1023, 252, 560, 258, 90), 255, 11); m = np.asarray(im, 'f4') / 255; S = np.s_[0:1024, x:x + 512]; K.a[S] = np.maximum(K.a[S], m); K.c[S] = mix(K.c[S], np.broadcast_to(rgb('4a3a2c'), K.c[S].shape), m)
        for j in range(17):
            t = j / 16; y = 930 - 800 * t; l = 250 * (1 - .62 * t) * (.62 + .38 * min(1, t * 5))
            for sg in ((-1, 1) if j % 2 else (1, -1)): a = 90 - sg * r.uniform(48, 66) * (1 - .35 * t); kind = (0 if r.random() < .8 else None) if i == 1 else (None, 0, 1, 1)[int(r.integers(4)) if hasattr(r, 'integers') else r.randrange(4)]; K.paste(b, 256 - sg * 6, y + r.uniform(-14, 14), a, l * r.uniform(.88, 1.12), kind, dim=r.uniform(.82, 1.1))
        K.paste(b, 257, 250, 90, 215, 1 if i != 1 else 0); K.paste(b, 257, 420, 86, 190, None if i != 1 else 0)
    b = K.chart('garland', (0, 1024, 2048, 192), True)             # fir bound round a rope, goes on at both ends; 128 u
    for j in range(92): x = 2048 * j / 92; K.paste(b, x, 96 + r.uniform(-10, 10), (22, -22, 40, -40, 158, 202)[j * 5 % 6] + r.uniform(-14, 14), r.uniform(92, 128), 0 if j % 7 not in (0, 1) else None, True, r.uniform(.8, 1.1))
    for j in range(20): x = 2048 * (j + r.random()) / 20; K.paste(b, x, 74, r.uniform(20, 160), r.uniform(70, 100), 1, True)
    b = K.chart('net', (0, 1216, 512, 512)); s = np.s_[1216:1728, 0:512]; K.c[s] = rgb('16241a')                        # a young spruce drawn through the net: branches all pointing up, white mesh over it
    for j in range(150): K.paste(b, r.uniform(0, 512), 590 - 560 * j / 150 + r.uniform(-20, 20), 90 + r.uniform(-20, 20), r.uniform(110, 170), 0 if r.random() < .8 else None, True, r.uniform(.6, 1.0))
    Y, X = np.mgrid[0:512, 0:512].astype('f4'); w = 32; e = np.minimum(np.abs((X + .7 * Y) % w - w / 2), np.abs((X - .7 * Y) % w - w / 2)); K.c[s] = mix(K.c[s], np.broadcast_to(rgb('b9bfbb'), K.c[s].shape), np.clip(1.9 - e, 0, 1) * .85); K.a[s] = 1
    q = 1024; im = Image.new('L', (q, q), 0); D = ImageDraw.Draw(im); hi = Image.new('L', (q, q), 0); Dh = ImageDraw.Draw(hi)       # straw star: sixteen bundles through the middle, tied with red thread
    for k in range(8):
        for o in range(-5, 6):
            a = math.pi * k / 8 + o * .021; L_ = q * (.485 if k % 2 == 0 else .36) * (1 - abs(o) * .012); c = 120 + (o * 37 + k * 53) % 110; [d_.line((q / 2 - math.cos(a) * L_, q / 2 - math.sin(a) * L_, q / 2 + math.cos(a) * L_, q / 2 + math.sin(a) * L_), v, 7) for d_, v in ((D, 255), (Dh, c))]
    m, g = (np.asarray(i_.resize((512, 512), Image.BOX), 'f4') / 255 for i_ in (im, hi)); R = np.hypot(X - 256, Y - 256); c = np.broadcast_to(rgb('d9b668'), (512, 512, 3)) * (.45 + .85 * g)[..., None]; c = mix(c, np.broadcast_to(rgb('9c2a22'), c.shape), ((np.abs(R - 52) < 7) | (np.abs(R - 128) < 5)) * .9); K.raw('star', (512, 1216, 512, 512), c, (m > .4) * 1.0, g * 5)
    b = K.chart('wreath', (1024, 1216, 512, 512))
    for j in range(74): a = 2 * math.pi * j / 37 + r.uniform(-.06, .06); R = 152 + 26 * (j % 3 - 1); K.paste(b, 256 + R * math.cos(a), 256 - R * math.sin(a), math.degrees(a) + 90 + (-32, 0, 34)[j * 2 % 3] + r.uniform(-10, 10), r.uniform(94, 124), 1 if j > 60 and a % 6.28 < 3.2 else (0, None, 0, 0)[j % 4], dim=r.uniform(.8, 1.1))
    im = Image.new('RGBA', (512, 512), (0, 0, 0, 0)); D = ImageDraw.Draw(im); red = (138, 26, 24, 255)
    for sg in (-1, 1): D.polygon([(256, 410), (256 + sg * 74, 370), (256 + sg * 86, 424), (256, 416)], red); D.polygon([(256, 414), (256 + sg * 22, 414), (256 + sg * 62, 506), (256 + sg * 28, 510)], (112, 20, 20, 255))
    D.ellipse((240, 394, 272, 430), (160, 36, 32, 255)); [D.ellipse((256 + 150 * math.cos(a) - 17, 256 + 150 * math.sin(a) - 17, 256 + 150 * math.cos(a) + 17, 256 + 150 * math.sin(a) + 17), (96, 66, 42, 255)) for a in (-2.5, -1.2, .1, 2.9)]
    q = np.asarray(im, 'f4') / 255; s = np.s_[1216:1728, 1024:1536]; K.c[s] = mix(K.c[s], q[..., :3] * (.75 + .4 * noise(512, 512, 14, 77, 3))[..., None], q[..., 3]); K.a[s] = np.maximum(K.a[s], q[..., 3])
    for i, (n, c, d) in enumerate((('vl_red', 'a8352c', 'd8ceb4'), ('vl_green', '4c6a55', 'd5ccb4'))):          # the scalloped edge that hangs from a stall's roof, 9 stripes like the cloth above it
        w, h = 1024, 144; Y, X = np.mgrid[0:h, 0:w].astype('f4'); u = X / w * 9; f, g = noise(h, w, 50, 501 + i, 4), noise(h, w, 3, 503 + i, 2); col = np.where(((u % 1) < .5)[..., None], rgb(c), rgb(d)) * (.62 + .22 * g + .3 * f)[..., None]; a = Y < 92 + 46 * np.abs(np.sin(u * 2 * math.pi)) ** .6; K.raw(n, (0, 1744 + 152 * i, w, h), col, a * 1.0, f * 4)
    i = nd.distance_transform_edt(K.a <= .5, return_distances=False, return_indices=True); C = K.c[tuple(i)]; d = ADD + '/' + REL + '/tex'; im = lambda q, f, z=N: Image.fromarray((np.clip(q, 0, 1) * 255 + .5).astype('u1')).resize((z, z), Image.BOX).save('%s/cf_adv_cut_%s.png' % (d, f))
    im(C, 'color'); im(K.a, 'mask'); v = K.n * 2 - 1; v[..., :2] *= .8; im(unit(v) * .5 + .5, 'normal', N // 2); im(np.zeros((8, 8)) + .86, 'rough', 8); im(np.ones((8, 8)), 'ao', 8); return K.CH


def sheet_glow():
    """512 px: warm lamps, dead lamps, wax-white candle, paper of the star. What glows is a picture of its own"""
    n = 512; C, G = np.zeros((n, n, 3), 'f4') + .1, np.zeros((n, n), 'f4'); CH = {}; Y, X = np.mgrid[0:128, 0:128].astype('f4'); dy = np.abs(Y - 64) / 64; o = np.ones((128, 128, 3), 'f4'); f = lambda s, seed, k=3: noise(128, 128, s, seed, k)
    def put(k, i, j, c, g): x, y = i * 128, j * 128; C[y:y + 128, x:x + 128] = c; G[y:y + 128, x:x + 128] = g; CH[k] = ('glow', x * 4 + 24, y * 4 + 24, 464, 464)
    put('lit', 0, 0, o * rgb('ffd89a') * (1 - .25 * dy)[..., None], 1.0); put('dead', 1, 0, o * rgb('8f8a80') * (.75 + .3 * f(20, 601))[..., None], 0); put('wax', 2, 0, o * rgb('cfc8b4') * (.8 + .2 * dy)[..., None], 0); put('wax_lit', 3, 0, o * rgb('e8d9b0') * (.65 + .35 * (1 - Y / 128))[..., None], np.clip(.42 - Y / 128 * .5, 0, 1)); put('cord', 0, 1, o * rgb('23261f') * (.8 + .4 * f(9, 603))[..., None], 0); put('ply', 1, 1, o * rgb('5a432c') * (.6 + .6 * f(5, 605))[..., None], 0)
    for i, (k, a, b) in enumerate((('paper', 'e8a03a', 'c23a1e'), ('paper_dead', 'a88a5a', '7d3a2c'))): t = np.abs(X / 128 - .5) * 2; c = np.where((t > .55 - .3 * (Y / 128))[..., None], rgb(b), rgb(a)) * (.8 + .25 * f(12, 607 + i))[..., None]; put(k, 2 + i, 1, c * (1 - .35 * t ** 6)[..., None], (.75 - .45 * Y / 128) * (1 - i))
    d = ADD + '/' + REL + '/tex'; im = lambda q, k, z=n: Image.fromarray((np.clip(q, 0, 1) * 255 + .5).astype('u1')).resize((z, z), Image.BOX).save('%s/cf_adv_glow_%s.png' % (d, k)); im(C, 'color'); im(G, 'mask', 256); im(np.broadcast_to(np.array((.5, .5, 1.0)), (8, 8, 3)), 'normal', 8); im(np.zeros((8, 8)) + .45, 'rough', 8); im(np.ones((8, 8)), 'ao', 8); return CH


def sheets():
    MP.Sheet.CH = {}; os.makedirs(ADD + '/' + REL + '/tex', exist_ok=True); sheet_adv().save(); CH = dict(MP.Sheet.CH); CH.update(sheet_cut()); CH.update(sheet_glow()); json.dump(CH, open(OUT + '/charts.json', 'w'), indent=0); print('sheets: %d charts' % len(CH), flush=True)


# ================================================================ geometry
def ring(a): return np.array((math.cos(a), math.sin(a), 0.0))


class Mesh(MY.Mesh):
    def spray(self, ch, foot, d, s, h, w=None, bend=0.0, seg=1, mid=None, up=.5):
        """bough or sprig standing on foot, growing along d, s = to its right; the tip sinks by bend. Normals point away from mid (the trunk), so a tree is lit as one body"""
        d = unit(np.array(d, float)); s = np.array(s, float); s = unit(s - d * (s @ d)); foot = np.array(foot, float); q = self.CH[ch]; w = h * q[3] / q[4] if w is None else w; seg = seg if self.q == 0 else max(1, seg - 1) if self.q == 1 else 1; t = np.linspace(0, 1, seg + 1); f = self.r.random() < .5
        G = np.array([[foot + d * h * a + s * w * b - np.array((0, 0, bend * h)) * a * a for b in (-.5, .5)] for a in t]); U = np.array([[(1 - b if f else b, 1 - a) for b in (0, 1)] for a in t]); n = np.cross(s, d); out = np.array((0, 0, 1.0)) if mid is None else unit(G.mean((0, 1)) - np.array(mid, float)); n = n if n @ out >= 0 else -n
        Nm = np.broadcast_to(unit(n + (0, 0, up)), G.shape) if mid is None else unit(unit(G - np.array(mid, float)) + n * .4 + np.array((0, 0, up))); self.quads(G, U, ch, flip=np.cross(G[1, 0] - G[0, 0], G[0, 1] - G[0, 0]) @ out < 0, N=Nm)

    def turned(self, p, prof, n, ch):
        """small body of revolution at p: prof [(radius, height)] from the foot up"""
        t = np.linspace(0, 2 * math.pi, n + 1); G = np.array([[(p[0] + R * math.cos(a), p[1] + R * math.sin(a), p[2] + z) for a in t] for R, z in prof]); self.quads(G, np.stack(np.broadcast_arrays(np.linspace(.1, .9, n + 1)[None], np.linspace(.95, .05, len(prof))[:, None]), -1), ch, 80, flip=True)

    def spot(self, p, r, z0, z1, ch):
        """a lamp from far away: three faces"""
        c = [p + (r * math.cos(a), r * math.sin(a), z0) for a in (0, 2.0944, 4.1888)]; t = p + (0, 0, z1); [self.put_tri((c[i], c[(i + 1) % 3], t), ch) for i in range(3)]

    def put_tri(self, p, ch): p = np.array(p, float); n = unit(np.cross(p[1] - p[0], p[2] - p[0])); self.add(p[None], self.uv(ch, np.array([.2, .8, .5]), np.array([.9, .9, .1]))[None], self.CH[ch][0], np.broadcast_to(n, (1, 3, 3)))

    def candle(self, p, on, h=5.4, r=.75):
        """electric candle on its clip: white tube, flame-shaped bulb"""
        p = np.array(p, float); a, b = ('wax_lit', 'lit') if on else ('wax', 'dead')
        if self.q == 2: return self.spot(p, 2 * r, h * .5, h + 4.8 * r, b)
        self.turned(p, [(r, 0), (r, h)], 3, a); self.turned(p, [(r * .55, h), (r * 1.55, h + 2 * r), (r * .15, h + 5.8 * r)] if self.q == 0 else [(r * 1.4, h), (.1, h + 5.6 * r)], (4, 3)[self.q], b)

    def bulb(self, p, on):
        """bare lamp hanging from the cable: black socket, glass"""
        p = np.array(p, float); b = 'lit' if on else 'dead'
        if self.q == 2: return self.spot(p, 1.8, -5.8, -1.4, b)
        self.turned(p, [(.95, -2.0), (.95, .4)], (6, 4)[self.q], 'cord'); self.turned(p, [(.05, -5.9), (1.25, -5.3), (1.65, -4.0), (.9, -2.0)] if self.q == 0 else [(.1, -5.8), (1.65, -4.2), (.9, -2.0)], (6, 4)[self.q], b)

    def star(self, c, r, R):
        """straw star, flat, seen from both sides"""
        c = np.array(c, float); f = lambda x, z: c + R @ (x * r, 0, z * r); self.put_quad([f(-1, -1), f(1, -1), f(1, 1), f(-1, 1)], [(0, 1), (1, 1), (1, 0), (0, 0)], 'star')


PLACES = {}          # where the candles of the tree hang: found on the near mesh, the same in every distance mesh


def tree(M):
    """the town's spruce, 10.6 m: lowest boughs sawn off for the stand, whorls that sink at the foot of the crown and rise at the top. A string of 66 candles goes round, a third are dead"""
    H, R, z0 = 424.0, 88.0, 84.0; r = M.r; T = lambda z: 7.6 * (1 - z / (H + 30)); M.pipe([(0, 0, -4), (0, 0, 40), (1, 0, z0)], 7.6, 'bark', (12, 8, 5), 0, 12, r1=6.4); M.q < 2 and M.pipe([(1, 0, z0), (.5, 1, 220), (0, 0, H - 30)], 6.4, 'bark', (8, 5, 3), 0, 12, r1=1.0); tiers = (24, 20, 11)[M.q]; tips = []
    if M.q: M.lathe([(8, z0 + 4), (R * (.56, .62)[M.q - 1], z0 + 22), (R * .30, 220), (.5, H - 20)], 14, 'firs')          # the dark inside of the crown, where the far meshes have too few boughs to hide the sky
    for i in range(tiers):
        t = i / (tiers - 1); z = z0 + (H - z0) * .93 * t ** .94; l = R * (1 - t) ** .80 * 1.02 + 13; n = max(4, int(round((9.4, 7.4, 5.6)[M.q] - (4.0, 3.0, 1.8)[M.q] * t))); rise = -.05 + .62 * t; bend = .30 * (1 - t) ** .7; mid = (0, 0, z - l * .9)
        for k in range(n):
            a = 2 * math.pi * (k + .5 * (i % 2)) / n + r.normal(0, .12); o = ring(a); L_ = l * r.uniform(.86, 1.10); s = np.cross(o, (0, 0, 1.0)); p = np.array((0, 0, z + r.uniform(-8, 8) * (1 - .5 * t))) + o * T(z) * .5; d = o + (0, 0, rise + r.normal(0, .09)); w = L_ * (.66, .84, 1.12)[M.q] * (1 + .25 * t)
            M.spray(('bough_a', 'bough_c')[(i + k) % 2], p, d, s + np.array((0, 0, r.normal(0, .26))), L_, w, bend, 3, mid)
            if M.q != 1 or k % 2: M.spray('bough_b', p - (0, 0, 1.5), d - (0, 0, .16), s * r.uniform(-.7, .7) + np.array((0, 0, 1.0)), L_ * .92, L_ * (.52 + .10 * t), bend, 2, mid, .2)          # the shoots that hang down from the bough
            if M.q == 0 and t < .66 and k % 2 == 0: q = p + unit(d) * L_ * .55 - np.array((0, 0, bend * L_ * .30)); M.spray('bough_a', q + (0, 0, 1.5), o + (0, 0, rise + .30), s, L_ * .52, None, bend, 1, mid)
            tips.append((i, a, p + unit(d) * L_ * .86 - np.array((0, 0, bend * L_ * .86 ** 2))))
    for a in (0, 1.05, 2.1)[:(3, 2, 2)[M.q]]: M.spray('bough_b', (0, 0, H - 58), (0, 0, 1), ring(a), 52, 26, up=.3); M.spray('bough_c', (0, 0, H - 34), (0, 0, 1), ring(a + .5), 36, 15, up=.3)
    g = rng(977); n = 66; turn = lambda b, a: abs((b - a + math.pi) % (2 * math.pi) - math.pi)
    for k in range(n):
        if M.q == 0: z = z0 + (H - z0) * .84 * ((k + .5) / n) ** .86; PLACES[k] = min(tips, key=lambda q: abs(q[2][2] - z) + 40 * turn(q[1], 2.39996 * k))[2] + (0, 0, 1.0)
        M.candle(PLACES[k], g.random() > .34)
    if M.q == 0:
        for j in range(9): a = j * 2.4 + .7; p = min(tips, key=lambda q: abs(q[0] - 2 - 2.0 * j) * 9 + turn(q[1], a) * 6)[2]; M.star(p - (0, 0, 7.5), 5.6, rot(math.degrees(a) + 90)); M.pipe([p - (0, 0, 2), p], .12, 'cord', (3, 3, 3))
    M.star((0, 0, H + 7), 15, rot(20)); M.star((0, 0, H + 7), 15, rot(110))
    # the stand: two beams crossed on the ground, four braces to the trunk, an iron band, wedges
    M.box((0, 0, 3.6), (96, 9, 8), 'beam0', 'bend0', None, .5); M.box((0, 0, 11.6), (96, 9, 8), 'beam1', 'bend1', rot(90), .5); [M.box((0, s * 42, 3.6), (12, 11, 8), 'beam2', 'bend0', None, .3) for s in (-1, 1)] if M.q < 2 else None
    for k in range(4): o = ring(k * math.pi / 2); A, B = o * 40 + (0, 0, 7.0 + 8 * (k % 2)), o * 6.6 + (0, 0, 52); M.box((A + B) / 2, (np.linalg.norm(B - A) + 5, 5, 5), 'beam%d' % (k % 3), 'bend%d' % (k % 2), rot(90 * k + 180, math.degrees(math.atan2(B[2] - A[2], 33.4))), .3)
    if M.q < 2: M.lathe([(9.2, 46), (9.2, 51)], 12, 'rust'); [M.box(ring(math.radians(45 + 90 * k)) * 8.5 + (0, 0, 13), (5, 4, 12), 'split%d' % k, 'plankend', rot(45 + 90 * k), .2) for k in range(4)]; [M.snow(ring(k * math.pi / 2) * 36 + (0, 0, 7.4 + 8 * (k % 2)), 20 if k % 2 == 0 else 8, 8 if k % 2 == 0 else 20, 2.2, n=(6, 4), over=0) for k in range(4)]
    M.heap((0, 0, -.5), 58, 54, 4.5, 41, (12, 8, 6)); M.hbox(-48, 48, -4.5, 4.5, 0, 7.6); M.hbox(-4.5, 4.5, -48, 48, 0, 15.6); M.hull([(math.cos(a) * w, math.sin(a) * w, z) for a in np.arange(8) * math.pi / 4 for w, z in ((13, 8), (13, 20))]); M.hull([(math.cos(a) * w, math.sin(a) * w, z) for a in np.arange(8) * math.pi / 4 + .39 for w, z in ((34, 18), (56, 30), (52, 70), (34, 190), (8, 400))])          # the boughs stop a man where they are thick, their tips give way


def stall(M, sign_, cloth, val, shut, note, seed):
    """a market stall of boards, 104 x 60, its shutter down and locked; canvas on rafters, most of the snow still on it. Buyers stood at -y"""
    L, W, r = 51.0, 27.0, rng(seed); nz = (10, 5, 2)[M.q]
    for x in (-L, L):
        for y in (-W, W): M.box((x, y, 43), (96, 4, 4), 'beam%d' % ((x > 0) + (y > 0)), 'bend0', rot(0, 90), .3)
    M.box((0, 1, 42), (2 * L - 4, 2 * W - 5, 80), 'black', 'black')
    for k in range(nz):                                            # three sides of weathered boards, one over the other
        h = 82 / nz; z = 1 + (k + .5) * h; M.box((0, W + 1.8, z), (2 * L + 4 + r.uniform(-1, 1), 1.5, h - .45), 'board%d' % (k % 4), 'plankend', rot(0, r.normal(0, .25)), .15); [M.box((s * (L + 1.8), 0, z), (2 * W + 3, 1.5, h - .45), 'board%d' % ((k + 1 + (s > 0)) % 4), 'plankend', rot(90, r.normal(0, .3)), .15) for s in (-1, 1)]
    n = (13, 7, 1)[M.q]; w = (2 * L - 3) / n
    for k in range(n): M.box((-L + 1.5 + (k + .5) * w, -W - .8, 18.5), (39, w - .4, 1.5), 'board%d' % (k % 4), 'plankend', rot(0, 90) @ rot(0, 0, 90), .15, ppu=PPU)          # under the counter: boards on end
    M.box((0, -W - 5, 39.6), (2 * L + 7, 13, 2.2), 'board2', 'plankend', None, .35); [M.box((x, -W - 5.5, 34.5), (11, 2.4, 2.6), 'split1', 'plankend', rot(90, -34), .2) for x in (-40, 0, 40)] if M.q < 2 else None
    for s in (-1, 1): M.plate((s * 25, -W - 1.0, 61.5), 48.6, 40, shut, None, 1.2, back='black')
    if M.q < 2:                                                    # the two leaves of the shutter: ledges, a bar across both and its lock
        for s in (-1, 1): [M.box((s * 25, -W - 2.2, z), (47, 1.2, 4.4), 'paint%d' % (s > 0), 'plankend', None, .2) for z in (47, 76)]
        M.box((0, -W - 3.4, 62), (2 * L + 2, 1.4, 4.2), 'board3', 'plankend', None, .25); [M.box((x, -W - 3.2, 62), (1.4, 2.6, 7), 'rust', 'rust', None, .1) for x in (-46, 46)]; M.box((2, -W - 5, 60.6), (3.4, 1.4, 4.0), 'zinc', 'zinc', None, .3); M.pipe([(.8, -W - 5, 62.4), (.8, -W - 5, 64.4), (3.2, -W - 5, 64.4), (3.2, -W - 5, 62.4)], .3, 'rust', (5, 4, 3))
    if note: M.plate((note, -W - 4.5, 66.4), 13.6, 17, 's_shut', rot(0, 1.8 if note > 0 else -2.5), .15, back='board0')
    # roof: ridge along the stall, cloth hangs a little between the rafters, longer to the front
    ys = np.array(((-43, -36, -24, -12, 0, 10, 20, 33), (-43, -22, 0, 16, 33), (-43, 0, 33))[M.q], float); xs = np.linspace(-58, 58, (15, 8, 3)[M.q])
    hz = lambda x, y: np.where(y < 0, 112 + y * .52, 112 - y * .66) - 1.7 * np.sin((x + 58) / 116 * 3 * math.pi) ** 2 * np.clip(1 - np.abs(np.abs(y) - 20) / 26, 0, 1); X, Y = np.meshgrid(xs, ys, indexing='ij'); G = np.stack([X, Y, hz(X, Y)], -1); U = np.stack([(X + 58) / 116, np.where(Y < 0, -Y / 43, Y / 33) * .97 + .015], -1); M.quads(G, U, cloth, 70, flip=False); M.quads(G - (0, 0, .5), U, cloth, 70, flip=True)
    for a, b in (((-58, -43.2), (58, -43.2)), ((58, 33.2), (-58, 33.2))): z = float(hz(np.array(0.0), np.array(a[1]))); M.put_quad([(*a, z - 9), (*b, z - 9), (*b, z + .3), (*a, z + .3)], [(0, 1), (1, 1), (1, 0), (0, 0)], val)
    for s in (-1, 1):                                              # gable cloth, both faces
        p = np.array([(s * 57.6, y, z) for y, z in ((-43, 89.6), (33, 90.2), (0, 112))]); u = M.uv(cloth, np.array([.05, .35, .2]), np.array([.95, .95, .1])); o = [0, 1, 2] if s > 0 else [1, 0, 2]; M.add(p[o][None], u[o][None], 'adv'); M.add(p[o[::-1]][None] - (s * .4, 0, 0), u[o[::-1]][None], 'adv')
    if M.q < 2: [M.box((0, y, z), (114, 2.6, 2.6), 'split%d' % k, 'plankend', None, .2) for k, (y, z) in enumerate(((0, 109.4), (-41, 88.6), (31.5, 89.2)))]
    hs = lambda x0, y0: (lambda x, y: hz(np.clip(x + x0, -58, 58), np.clip(y + y0, -43, 33)) - 100); M.snow((0, 15.5, 100), 115, 34, 5.6, n=(12, 6), hf=hs(0, 15.5), over=0); M.snow((-4, -13.5, 100), 105, 27, 4.8, n=(12, 5), hf=hs(-4, -13.5), over=0); M.snowy((8, -W - 6.4, 40.6), 74, 8.4, 2.4, n=(9, 3), over=0)
    R = rot(0, 0, 9); M.plate((0, -46.6, 97.5), 92, 14.4, sign_, R, 1.4, back='board1'); M.box((0, -45.6, 97.7), (93.4, 1.6, 15.6), 'board0', 'plankend', R, .3); [M.box((x, -44.4, 93), (14, 1.6, 1.8), 'split2', 'plankend', rot(0, 90), .2) for x in (-38, 38)] if M.q < 2 else None; M.snowy((0, -47.0, 105.0), 90, 2.4, 1.6, n=(12, 3), over=0)
    if M.q < 2:                                                    # fir twigs on the board's corners
        for x, a in ((-47, 115), (-47, -105), (47, 65), (47, -75)): d = np.array((math.cos(math.radians(a)), -.12, math.sin(math.radians(a)))); M.spray('fir', (x, -48.4, 97), d, np.cross(d, (0, -1.0, 0)), 14, mid=(x, -30, 96), up=.2)
    M.skirt(2 * L, 2 * W, 6, 3.4); M.hbox(-L - 3, L + 3, -W - 3, W + 3, -2, 88); M.hbox(-58, 58, -43, 33, 88, 108)


def stall_a(M): stall(M, 's_mandeln', 'cv_red', 'vl_red', 'sh_green', -26, 3)
def stall_b(M): stall(M, 's_gluehwein', 'cv_green', 'vl_green', 'sh_red', 25, 5)
def stall_c(M): stall(M, 's_spielzeug', 'cv_red', 'vl_red', 'sh_ochre', 0, 8)


def garland(M, S, seed):
    """from wall to wall, S units: cable, fir bound round it, bare warm bulbs every 21 u, a straw star in the middle. Ends at z = 0, sinks by 9 % of the span"""
    r = rng(seed); f = lambda x: .36 * S * ((x / S) ** 2 - .25); P = lambda x: np.stack([x, 0 * x, f(x)], -1); M.pipe(P(np.linspace(-S / 2, S / 2, int(S / (15, 30, 60)[M.q]) + 1)), .42, 'cord', (4, 3, 3))
    e = 13.0; x = np.linspace(-S / 2 + e, S / 2 - e, int(S / (14, 28, 50)[M.q]) + 1); l = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(f(x))))]) / 122
    for k, (a, w) in enumerate((((20, 11.5), (110, 11.5), (65, 10)), ((30, 13), (120, 13)), ((60, 13),))[M.q]):          # crossed strips round the cable
        o = np.array((0, math.cos(math.radians(a)), math.sin(math.radians(a)))); G = np.stack([P(x) + o * w / 2 * s for s in (-1, 1)], 1); U = np.stack([np.stack([l + k * .37, 0 * l + v], -1) for v in (1, 0)], 1); M.quads(G, U, 'garland', N=np.broadcast_to(unit(np.cross((1.0, 0, 0), o) + np.array((0, 0, .5))), G.shape))
    [M.bulb((x_, r.uniform(-.6, .6), f(x_) - 2.2), r.random() > .36) for x_ in np.linspace(-S / 2 + e + 6, S / 2 - e - 6, int((S - 2 * e) / 21))]
    z = f(0); M.star((0, 0, z - 21), 12.5, np.eye(3)); M.pipe([(0, 0, z - 9), (0, 0, z)], .2, 'cord', (3, 3, 3)) if M.q < 2 else None
    for s in (-1, 1): M.box((s * (S / 2 - .4), 0, 0), (.9, 5, 5), 'rust', 'rust') if M.q < 2 else None; M.pipe([(s * S / 2, 0, 0), (s * (S / 2 - 3.4), 0, 0)], .5, 'rust', (5, 4, 3)) if M.q == 0 else None
    M.hbox(-3, 3, -.5, .5, z - 5, z - 1)


def line_s(M): garland(M, 280.0, 1)
def line_m(M): garland(M, 340.0, 2)
def line_l(M): garland(M, 410.0, 3)


def netted(M, p, d, L, R=6.4):
    """young spruce drawn through the net: foot p, direction d"""
    p, d = np.array(p, float), unit(np.array(d, float)); a = unit(np.cross(d, (.2, .97, .1))); b = np.cross(d, a); t = np.array((0, .10, .30, .62, .88, 1.0) if M.q == 0 else (0, .16, .6, 1.0)); wf = lambda u: np.interp(u, (0, .1, .3, .62, .88, 1), (.30, .84, 1.0, .74, .34, .08)) * R; w = wf(t); n = (9, 6, 4)[M.q]; c = np.linspace(0, 2 * math.pi, n + 1); o = np.cos(c)[:, None] * a + np.sin(c)[:, None] * b; B = 7.0
    G = p + ((B + t * (L - B))[:, None] * d)[:, None] + w[:, None, None] * o[None]; M.quads(G, np.stack(np.broadcast_arrays(np.linspace(0, 1, n + 1)[None], (1 - t)[:, None]), -1), 'net', flip=np.cross(G[1, 0] - G[0, 0], G[0, 1] - G[0, 0]) @ o[0] < 0, N=np.broadcast_to(o[None], G.shape)); M.pipe([p, p + d * (B + 3)], 1.35, 'bark', (7, 5, 3), 1)
    if M.q < 2:
        for k in range((9, 4)[M.q]): u = .14 + .8 * k / 9; q = o[k * 2 % n]; M.spray('fir', p + d * (B + u * (L - B)) + q * wf(u) * .7, d + q * .35, np.cross(d, q), 13 - 5 * u, mid=p + d * L * .4, up=.2)


def seller(M):
    """the tree seller's place: a rail on two trestles, seven netted spruces against it, a heap of twigs, slate with the prices"""
    r = rng(55)
    for x in (-62, 62): M.box((x, -7, 21), (50, 3.4, 3.4), 'split0', 'plankend', rot(90, 73), .3); M.box((x, 7, 21), (50, 3.4, 3.4), 'split1', 'plankend', rot(90, 107), .3); M.box((x, 0, 14), (22, 2.4, 3), 'split2', 'plankend', rot(90), .2)
    M.pipe([(-74, 0, 46), (74, 0, 46)], 2.5, 'bark', (9, 6, 4), 1); M.snowy((14, 0, 48.0), 56, 4.2, 1.7, n=(12, 3), over=0)
    for x, s, L in ((-52, -1, 82), (-37, -1, 74), (-20, 1, 88), (-2, -1, 78), (17, 1, 70), (30, -1, 86), (47, 1, 76)): y = s * r.uniform(20, 27); netted(M, (x, y, -.3), (r.uniform(-.14, .14), -s * (abs(y) - 8.4) / 48.6, 1.0), L, r.uniform(5.6, 7.0))
    M.plate((62, -10.0, 30), 21, 21, 's_preis', rot(0, 0, 14), .7, back='board0'); M.box((62, -8.9, 30), (22.6, 1.2, 22.6), 'board1', 'plankend', rot(0, 0, 14), .2)
    for k in range((9, 4, 0)[M.q]): a = math.radians(r.uniform(-24, 24)); M.spray('bough_a' if k % 3 else 'bough_c', (-66 + r.uniform(-5, 5), -20 + r.uniform(-4, 4), 1.5 + k * .8), ring(a) + np.array((0, 0, .06)), ring(a + math.pi / 2), r.uniform(34, 46), 20, .05, 1)
    M.heap((0, 0, -.4), 150, 62, 3.4, 61, (16, 9, 7)); M.hull([(x, y, z) for x in (-64, 64) for y, z in ((-26, 0), (26, 0), (-20, 30), (20, 30), (-9, 49), (9, 49), (-4, 74), (4, 74))]); M.hbox(-74, 74, -3, 3, 43, 49)


def fallen(M):
    """two netted trees that slid from the rail and lie in the snow"""
    netted(M, (-38, -4, 5.4), (1, .10, .0), 82, 6.6); netted(M, (34, 13, 5.0), (-1, .16, .012), 70, 6.0); M.snow((4, 1, 9.6), 46, 8, 2.6, 6, n=(9, 4), over=0, pw=2.6); M.heap((0, 5, -.4), 96, 38, 3.0, 63, (12, 8, 6)); M.hbox(-44, 44, -9, 20, 0, 13)


def wreath(M):
    """fir wreath with a red bow, 22 across, on a nail; the wall at x = 0"""
    c = np.array((3.0, 0, 0)); R = rot(90); n = (14, 9, 0)[M.q]
    if n: M.pipe([c + R @ (6.9 * math.cos(t), 0, 6.9 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, n + 1)], 2.3, 'firs', (6, 4, 3), 0, 40)
    for d, s in ((1.6, 11.6), (2.8, 10.6)) if M.q == 0 else ((2.4, 11.4),): f = lambda x, z: c + R @ (x * s, -d, z * s); M.put_quad([f(-1, -1), f(1, -1), f(1, 1), f(-1, 1)], [(0, 1), (1, 1), (1, 0), (0, 0)], 'wreath')
    M.hbox(0, 5, -8, 8, -8, 8)


def arch(M):
    """candle arch on the sill, 30 wide, seen against the lit pane: two miners and a spruce cut out of plywood, seven candles on the bow"""
    R = rot(90); f = lambda x, z, y=0.0: np.array((1.0, 0, 0)) + R @ (x, y, z); M.box(f(0, .8), (30, 1.7, 1.6), 'ply', 'ply', R); M.pipe([f(14 * math.cos(a), 1.4 + 11.5 * math.sin(a)) for a in np.linspace(0, math.pi, (14, 8, 5)[M.q] + 1)], .62, 'ply', (5, 4, 3))
    for k in range(7): a = math.pi * (.06 + .88 * k / 6); M.candle(f(14 * math.cos(a), 1.6 + 11.5 * math.sin(a)), k != 5, 1.9, .42)
    if M.q < 2:
        man = [(4.8, 1), (7.6, 1), (7.2, 5.0), (7.0, 6.0), (6.9, 7.9), (5.5, 7.9), (5.4, 6.0), (4.2, 5.2)]
        for pts in ([(-1.0, 1), (1.0, 1), (.3, 2.4), (3.0, 2.4), (1.0, 5.2), (2.2, 5.2), (0, 9.6), (-2.2, 5.2), (-1.0, 5.2), (-3.0, 2.4), (-.3, 2.4)], man, [(-x, z) for x, z in man][::-1]):
            q = np.array([f(x, z, -.3) for x, z in pts]); c = q.mean(0); T = np.array([[c, q[i], q[(i + 1) % len(q)]] for i in range(len(q))]); u = M.uv('ply', np.full((len(T), 3), .5), np.full((len(T), 3), .5)); M.add(T, u, 'glow', np.broadcast_to((1.0, 0, 0), T.shape))
    M.hbox(0, 2, -15, 15, 0, 13)


def pstar(M):
    """star of folded paper with a bulb in it, 21 across, hung on its thread before a pane"""
    n = 10; R = rot(90); f = lambda r_, a, d: np.array((1.0, 0, 0)) + R @ (r_ * math.cos(a), -d, r_ * math.sin(a)); h = math.pi / n
    for k in range(n):
        a = math.pi / 2 + 2 * math.pi * k / n; o = 10.5 if k % 2 == 0 else 7.0; T = np.array([[f(0, a, 2.6), f(3.6, a - h, 1.5), f(o, a, .4)], [f(0, a, 2.6), f(o, a, .4), f(3.6, a + h, 1.5)]]); U = M.uv('paper', np.array([[.5, .95, .5], [.5, .5, .05]]), np.array([[.95, .6, .05], [.95, .05, .6]]))
        if np.cross(T[0][1] - T[0][0], T[0][2] - T[0][0])[0] < 0: T, U = T[:, ::-1], U[:, ::-1]
        M.add(T, U, 'glow', ang=20)
    if M.q < 2: M.pipe([f(0, 0, 1) + (0, 0, 10), f(0, 0, 1) + (0, 0, 17)], .15, 'cord', (4, 3, 3))
    M.hbox(0, 3, -9, 9, -9, 9)


# name: (builder, surface, small = its distance meshes come in earlier)
MODELS = {k: (f, s, z) for k, f, s, z in (('tree', tree, 'wood', 0), ('stall_a', stall_a, 'wood', 0), ('stall_b', stall_b, 'wood', 0), ('stall_c', stall_c, 'wood', 0), ('line_s', line_s, 'foliage', 0), ('line_m', line_m, 'foliage', 0), ('line_l', line_l, 'foliage', 0), ('seller', seller, 'wood', 0), ('fallen', fallen, 'foliage', 1), ('wreath', wreath, 'foliage', 1), ('arch', arch, 'wood', 1), ('pstar', pstar, 'paper', 1))}
SLOTS = dict(MY.SLOTS, green='models/coldfront/green/cf_green.vmat', adv=REL + '/cf_adv.vmat', acut=REL + '/cf_adv_cut.vmat', glow=REL + '/cf_adv_glow.vmat')


def mesh(name, q):
    if 'bough_a' not in (MP.Mesh.CH or {}): J = lambda f: {k: tuple(v) for k, v in json.load(open(f + '/charts.json')).items()}; MP.Mesh.CH = MY.Mesh.CH = Mesh.CH = dict(J(MP.OUT), **{k: v for k, v in J(MY.OUT).items()}, **J(OUT), fir=('green', FIR[0] + 2, FIR[1] + 2, FIR[2] - 4, FIR[3] - 4))
    if name == 'tree' and q and not PLACES: mesh('tree', 0)
    M = Mesh(q, sum(map(ord, name)) + 5); MODELS[name][0](M); return M


# ================================================================ drawing
VS = '''#version 330
in vec3 p, n; in vec2 t; uniform mat4 m, sm; out vec3 N, Q; out vec2 T; void main(){ N = n; T = t; vec4 q = sm * vec4(p + n, 1.); Q = q.xyz * .5 + .5; gl_Position = m * vec4(p, 1.); }'''
FS = '''#version 330
in vec3 N, Q; in vec2 T; out vec4 o; uniform sampler2D c, a, sn; uniform sampler2DShadow sh; uniform vec3 sun; uniform int kind; void main(){ vec3 n = normalize(N); if(kind == 1 && texture(a, T).r < .5) discard; vec3 k = pow(texture(c, T).rgb, vec3(2.2));
 if((kind == 0 || kind == 3) && !gl_FrontFacing){ o = vec4(1, 0, 1, 1); return; } if(kind == 0) k = mix(k, pow(texture(sn, T * 8.).rgb, vec3(2.2)), smoothstep(.55, .8, n.z));
 float s = 0.; for(int i = -1; i < 2; i++) for(int j = -1; j < 2; j++) s += texture(sh, Q + vec3(vec2(i, j) / 1500., -.003)); s /= 9.;
 vec3 l = vec3(1., .94, .85) * .55 * max(dot(n, sun), 0.) * s + mix(vec3(.22, .21, .20), vec3(.52, .57, .62), n.z * .5 + .5) * .85; vec3 e = k * l; if(kind == 3) e += texture(a, T).r * k * vec3(1., .76, .43) * 2.2; e = e * 1.25 / (1. + .25 * e); o = vec4(pow(e, vec3(1. / 2.2)), 1.); }'''


def draw(names, q=0, yaw=-62.0, size=(760, 640), dist=1.0, path=None):
    """on the graphics card: sun with shadow, sky, snow ground; the back of a one-sided face is magenta"""
    import moderngl; g = moderngl.create_standalone_context(); W, H = size[0] * 2, size[1] * 2; tx = {}; out = []
    def tex(f):
        if f not in tx: im = Image.open(f).convert('RGB'); t = g.texture(im.size, 3, im.tobytes(), alignment=1); t.build_mipmaps(); t.anisotropy = 8; tx[f] = t
        return tx[f]
    t0 = '%s/%s/tex/cf_adv_' % (ADD, REL); o_ = MP.ADD + '/models/coldfront/out/tex/cf_out_'; y_ = '%s/%s/tex/cf_yard_' % (MY.ADD, MY.REL); snow = MP.SNOWPIC + 'cf_w_snow_color.png'
    F = {k: (o_ + k + '_color.png', snow, 0) for k in ('wood', 'soft', 'hard')}; F.update(snow=(snow, snow, 2), yard=(y_ + 'color.png', snow, 0), cut=(y_ + 'cut_color.png', y_ + 'cut_mask.png', 1), green=(GREEN + '/tex/cf_green_color.png', GREEN + '/tex/cf_green_mask.png', 1), adv=(t0 + 'color.png', snow, 0), acut=(t0 + 'cut_color.png', t0 + 'cut_mask.png', 1), glow=(t0 + 'glow_color.png', t0 + 'glow_mask.png', 3), ground=(snow, snow, 2))
    pr = g.program(vertex_shader=VS, fragment_shader=FS); sp = g.program(vertex_shader='#version 330\nin vec3 p; in vec2 t; uniform mat4 m; out vec2 T; void main(){ T = t; gl_Position = m * vec4(p, 1.); }', fragment_shader='#version 330\nin vec2 T; uniform sampler2D a; uniform int kind; void main(){ if(kind == 1 && texture(a, T).r < .5) discard; }')
    for m in names or list(MODELS):
        P, NN, U, S = mesh(m, q).done(); lo, hi = P.min((0, 1)), P.max((0, 1)); small = m in ('wreath', 'arch', 'pstar'); hang = small or m.startswith('line'); lo[2] = lo[2] if hang else 0; c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) / 2; G = 2000; z = lo[2] - (40 if hang else 0); y = math.radians(24 if small else yaw); e = c + np.array((math.cos(y), math.sin(y), .16)) * r * 3.2 * dist
        B = [(s, np.concatenate([P[S == s].reshape(-1, 3), NN[S == s].reshape(-1, 3), U[S == s].reshape(-1, 2)], 1)) for s in sorted(set(S))]; gq = np.array([(-G, -G, z), (G, -G, z), (G, G, z), (-G, G, z)], float)[[0, 1, 2, 0, 2, 3]]; B.append(('ground', np.concatenate([gq, np.tile((0, 0, 1.0), (6, 1)), gq[:, :2] / 256], 1)))
        a2, p2 = y - 1.3, math.radians(38); sun = np.array((math.cos(a2) * math.cos(p2), math.sin(a2) * math.cos(p2), math.sin(p2))); ls = unit(np.cross(-sun, (0, 0, 1.0))); V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = ls, np.cross(ls, -sun), sun; V[:3, 3] = -V[:3, :3] @ c; sm = np.diag([1 / (r * 1.6), 1 / (r * 1.6), -1 / 900.0, 1]) @ V
        d = unit(c - e); s = unit(np.cross(d, (0, 0, 1.0))); V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = s, np.cross(s, d), -d; V[:3, 3] = -V[:3, :3] @ e; f = 1 / math.tan(math.radians(18)); Pm = np.zeros((4, 4)); Pm[0, 0], Pm[1, 1], Pm[2, 2], Pm[2, 3], Pm[3, 2] = f * H / W, f, -9001 / 8999, -18000 / 8999, -1; vp = Pm @ V
        dt = g.depth_texture((2048, 2048)); dt.compare_func = '<='; df = g.framebuffer(depth_attachment=dt); fb = g.framebuffer([g.renderbuffer((W, H), samples=4)], g.depth_renderbuffer((W, H), samples=4)); fin = g.framebuffer([g.renderbuffer((W, H))]); g.enable(moderngl.DEPTH_TEST)
        for pas in (0, 1):
            p_ = pr if pas else sp; (fb if pas else df).use(); fb.clear(.60, .65, .69, 1.0, 1.0) if pas else df.clear(depth=1.0); p_['m'].write((vp if pas else sm).T.astype('f4').tobytes()); p_['a'] = 1
            if pas: pr['sm'].write(sm.T.astype('f4').tobytes()); pr['sun'] = tuple(sun); tex(snow).use(2); pr['sn'] = 2; dt.use(4); pr['sh'] = 4; pr['c'] = 0
            for s_, A in B: fc, fa, kind = F[s_]; tex(fc).use(0); tex(fa).use(1); p_['kind'] = kind; b = g.buffer(A.astype('f4').tobytes()); g.vertex_array(p_, [(b, '3f 3f 2f', 'p', 'n', 't') if pas else (b, '3f 12x 2f', 'p', 't')]).render()
        g.copy_framebuffer(fin, fb); im = Image.frombytes('RGB', (W, H), fin.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM).resize(size, Image.LANCZOS); ImageDraw.Draw(im).text((6, 4), '%s  %dx%dx%d  %d triangles' % (m, *(hi - lo), len(P)), fill=(10, 10, 10)); out.append(im)
    n = min(3, len(out)); o = Image.new('RGB', (size[0] * n, size[1] * math.ceil(len(out) / n))); [o.paste(im, (k % n * size[0], k // n * size[1])) for k, im in enumerate(out)]; os.makedirs(OUT + '/look', exist_ok=True); f = path or OUT + '/look/adv_%s_q%d.jpg' % ('_'.join(names)[:50] or 'all', q); o.save(f, quality=88); print(f)


# ================================================================ writing
def materials():
    import modelio; t = REL + '/tex/cf_adv_'; d = '%s/%s' % (ADD, REL); os.makedirs(d, exist_ok=True); s = open('%s/%s/cf_yard.vmat' % (MY.ADD, MY.REL), encoding='utf8').read(); q = 'models/coldfront/yard/tex/cf_yard_'; assert s.count(q) == 6, s.count(q); s = s.replace(q, t).split('\n', 1)[1].replace('"PhysicsSurfaceProperties1" "metal"', '"PhysicsSurfaceProperties1" "wood"')
    open(d + '/cf_adv.vmat', 'w', newline='\n').write('// mg_coldfront: canvas, painted boards and signs of the Advent market (tools/make_advent.py, AI-generated); keys as cf_yard.vmat\n' + s); p = lambda k: t + 'cut_%s.png' % k
    modelio.write_vmat(ADD, REL + '/cf_adv_cut.vmat', {k: p(k) for k in ('color', 'normal', 'rough', 'ao')}, 'mg_coldfront: fir boughs, garland, straw stars (tools/make_advent.py, AI-generated)', alpha=p('mask'), backfaces=True, extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "foliage"', '}'])
    L = ['shader "csgo_complex.vfx"', '', 'F_SPECULAR 1', 'F_SELF_ILLUM 1', 'TextureSelfIllumMask "%sglow_mask.png"' % t, 'g_flSelfIllumScale "1.000"', 'g_flSelfIllumBrightness "2.200"', 'g_flSelfIllumAlbedoFactor "1.000"', 'g_vSelfIllumTint "[1.000000 0.760000 0.430000 0.000000]"', 'g_flMetalness "0.000"', 'g_bFogEnabled "1"'] + ['Texture%s "%sglow_%s.png"' % (a, t, b) for a, b in (('Color', 'color'), ('Normal', 'normal'), ('Roughness', 'rough'), ('AmbientOcclusion', 'ao'))]
    open(d + '/cf_adv_glow.vmat', 'w', newline='\n').write('// mg_coldfront: warm bulbs, candles and paper stars, lit and dead (tools/make_advent.py, AI-generated); keys as the lit panes of the houses\nLayer0\n{\n\t%s\n}\n' % '\n\t'.join(L))


def smd(path, P, NN, U, S):
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for m in SLOTS:
        for p, n, u in zip(P[S == m], NN[S == m], U[S == m]): L.append(os.path.basename(SLOTS[m])[:-5]); L += ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (p[j][1], -p[j][0], p[j][2], n[j][1], -n[j][0], n[j][2], u[j][0], 1 - u[j][1]) for j in (0, 1, 2)]
    open(path, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


def models(names=()):
    import modelio; d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); j = OUT + '/advent.json'; J = json.load(open(j)) if os.path.exists(j) and names else {}
    for m in names or MODELS:
        tri, ms, used, hs = [], [], set(), []
        for q in (0, 1, 2):
            M = mesh(m, q); P, NN, U, S = M.done(); ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 2e-3; P, NN, U, S = P[ok], NN[ok], U[ok], S[ok]; assert np.isfinite(P).all() and np.isfinite(NN).all() and np.isfinite(U).all(), m; tri.append(len(P)); used |= set(S); n = 'cf_adv_%s_lod%d' % (m, q); ms.append(n); smd('%s/%s.smd' % (d, n), P, NN, U, S)
            if not q: H = [MP.thin(np.asarray(h, float)) for h in M.hulls]; X = P.reshape(-1, 3); lo, hi = X.min(0), X.max(0)
        for k, h in enumerate(H): n = 'cf_adv_%s_hull%d' % (m, k); modelio.write_hull_smd('%s/%s.smd' % (d, n), [h]); hs.append(n)
        t = (0, 22, 60) if MODELS[m][2] else (0, 36, 95); open('%s/cf_adv_%s.vmdl' % (d, m), 'w', newline='\n').write(modelio.vmdl_text('cf_adv_' + m, REL, ms, [(os.path.basename(SLOTS[s]), SLOTS[s]) for s in SLOTS if s in used], hs, surface=MODELS[m][1], lod_thresholds=[v / modelio.LOD_SCALE for v in t]))
        A = np.concatenate(H); J[m] = dict(tris=tri, min=lo.round(1).tolist(), max=hi.round(1).tolist(), solid=[A.min(0).round(1).tolist(), A.max(0).round(1).tolist()], hulls=len(H), slots=sorted(used)); print('%-8s %5d %5d %4d  x %4d..%-4d y %4d..%-4d z %4d..%-4d %d hulls  %s' % (m, *tri, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], len(H), ' '.join(sorted(used))), flush=True)
    json.dump(J, open(j, 'w'), indent=1)


def check():
    d = ADD + '/' + REL; J = json.load(open(OUT + '/advent.json')); bad = ['models written and wanted differ: %s' % sorted(set(J) ^ set(MODELS))] * (set(J) != set(MODELS)); R = (ADD, MP.ADD, MY.ADD, GREEN.split('/models/')[0]); there = lambda p: any(os.path.exists(r + '/' + p) for r in R); mb = 0
    for m, v in J.items():
        a, b, c = v['tris']; bad += ['%s: near mesh %d' % (m, a)] * (a >= 5000) + ['%s: distance meshes not lighter %s' % (m, v['tris'])] * (not a > b > c) + ['%s: far mesh %d' % (m, c)] * (c > 600) + [m + ': no hull'] * (not v['hulls']) + ['%s: lowest point %.1f over the ground' % (m, v['min'][2])] * (v['min'][2] > 1)
    for f in sorted(os.listdir(d)):
        if f.endswith('.vmat'): bad += ['%s: no picture %s' % (f, p) for p in re.findall(r'"(models/[\w/]+\.png)"', open(d + '/' + f, encoding='utf8').read()) if not there(p)]
        if f.endswith('.vmdl'): bad += ['%s: no %s' % (f, p) for p in re.findall(r'"(models/[\w/]+\.(?:smd|vmat))"', open(d + '/' + f, encoding='utf8').read()) if not there(p)]
    for f in sorted(os.listdir(d + '/tex')): w, h = Image.open(d + '/tex/' + f).size; mb += w * h * (1.0 if 'color' in f or 'normal' in f else .5) * 4 / 3 / 1e6; bad += ['%s: %dx%d' % (f, w, h)] * (w & (w - 1) != 0 or h & (h - 1) != 0)
    print('make_advent check: %d models, 3 materials of our own, %.0f MB of pictures in video memory' % (len(J), mb)); [print('  ', b) for b in bad]; print('ok' if not bad else 'NOT ok'); return bool(bad)


def main():
    a = sys.argv[1:] or ['all']; n = [x for x in a[1:] if x in MODELS]; v = lambda k, z: float(next((x[len(k) + 1:] for x in a if x.startswith(k + '=')), z))
    if a[0] in ('all', 'sheets'): sheets()
    if a[0] in ('all', 'sheets', 'models'): materials()
    if a[0] in ('all', 'models'): models(n)
    if a[0] == 'draw': draw(n, int(v('q', 0)), v('yaw', -62), dist=v('dist', 1))
    if a[0] in ('all', 'models', 'check'): return check()


if __name__ == '__main__': sys.exit(main())
