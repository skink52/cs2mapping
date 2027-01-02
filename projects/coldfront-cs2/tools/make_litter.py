"""make_litter.py: the rubbish of mg_coldfront as a few small scenes (papers against a wall, a burst suitcase, tiles under a roof, ammunition packing ...) and the marks painted on ground and walls.

  python tools/make_litter.py all                      picture sheets, models, overlay pictures -> <out>/addon (addon form), <out>/litter.json (sizes, triangles, cells), a check
  python tools/make_litter.py sheet|marks|models|check|draw|far [names]      one step; draw -> <out>/look/draw_*.jpg on the processor (far = the third mesh)
Every model is one little scene of many pieces: near mesh under 5,000 triangles, two distance meshes made by the same code from fewer pieces and sides. All pieces take their picture from one sheet of 2048
(cf_lit_sheet, both sides drawn: paper and cloth are single skins), snow lies on them as pillows of the map's own snow. Where a wall is meant, it is the plane y = 0 and the pieces lie at y > 0.
Marks: two sheets of 2048 for csgo_static_overlay, one for the ground, one for walls; GROUND and WALL say where each mark is and how large it is in units. Every name, brand, slogan and date is invented.
Geometry helpers come from tools/make_props.py. AI-generated (Claude) for skink52. Checked offline, not seen in CS2."""
import json, math, os, sys
for _k in ('OMP_NUM_THREADS', 'NUMBA_NUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ.setdefault(_k, '2')
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_props as MP
from make_props import noise, mix, step, rgb, lum, rot, unit, smooth, rng
OUT = os.environ.get('COLDFRONT_LITTER', 'F:/CS2Offload/coldfront_extras_20261229/litter'); ADD = OUT + '/addon'; REL = 'models/coldfront/litter'; MAT = 'materials/coldfront/litter'; N = 2048; PX = 22.0
F = 'C:/Windows/Fonts/'; CH = {}


def font(n, s): return ImageFont.truetype(F + n + '.ttf', max(4, int(s)))


# ================================================================ the sheet of the pieces
class Pic:
    """colour, height, roughness, metal of one sheet; put() keeps each chart's place without its gutter"""
    def __init__(self): self.c = np.full((N, N, 3), .32, 'f4'); self.h = np.zeros((N, N), 'f4'); self.r = np.full((N, N), .85, 'f4'); self.m = np.zeros((N, N), 'f4'); self.a = np.ones((N, N), 'f4')

    def put(self, name, x, y, col, hgt=None, rough=.85, metal=0.0, g=3):
        h, w = col.shape[:2]; assert x + w <= N and y + h <= N, name; CH[name] = ('lit', x + g, y + g, w - 2 * g, h - 2 * g); s = np.s_[y:y + h, x:x + w]; hgt = np.zeros((h, w), 'f4') if hgt is None else hgt
        self.c[s] = np.clip(col, 0, 1); self.h[s] = hgt; self.r[s] = rough; self.m[s] = metal; self.a[s] = np.clip(1 - np.maximum(0, nd.gaussian_filter(hgt, 6, mode='nearest') - hgt) * .11, .4, 1)

    def save(self):
        d = ADD + '/' + REL + '/tex'; os.makedirs(d, exist_ok=True); dx, dy = nd.sobel(self.h, 1) / 8, nd.sobel(self.h, 0) / 8; k = 1 / np.sqrt(dx * dx + dy * dy + 1); n = np.stack([-dx * k, dy * k, k], -1) * .5 + .5; u8 = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype('u1'))
        u8(self.c).save(d + '/cf_lit_color.png'); u8(n).save(d + '/cf_lit_normal.png'); [u8(a).resize((N // 2, N // 2), Image.BOX).save('%s/cf_lit_%s.png' % (d, f)) for a, f in ((self.r, 'rough'), (self.a, 'ao'), (self.m, 'metal'))]


def flat(c, w, h): return np.broadcast_to(rgb(c), (h, w, 3)).astype('f4').copy()
def arr(im): return np.asarray(im.convert('RGB'), 'f4') / 255


def paper(im, seed, old=.5, wet=.0, folds=((.5, 0), (0, .5))):
    """what lies outside for days makes of a printed sheet: grey, soft folds, wet edge, dirt. -> colour, height"""
    a = arr(im); h, w = a.shape[:2]; n1, n2 = noise(h, w, 120, seed, 4), noise(h, w, 28, seed + 1, 4, .6); H = n1 * 7 + n2 * 2.5; Y, X = np.mgrid[0:h, 0:w].astype('f4')
    for u, v in folds:
        d = np.abs(X - w * u) if u else np.abs(Y - h * v); m = np.clip(1 - d / 3.0, 0, 1); a = a * (1 - .20 * m)[..., None]; H = H - m * 5 + np.clip(1 - d / 24, 0, 1) * 3
    c = np.abs(noise(h, w, 60, seed + 3, 3) - .5); cr = np.clip(1 - c / .012, 0, 1) * step(.45, .7, noise(h, w, 90, seed + 4)); a = a * (1 - .16 * cr)[..., None]; H = H + cr * 3
    a = a * (1 - old * .34 * step(.3, .95, n1))[..., None] * np.array((1, 1 - .02 * old, 1 - .10 * old), 'f4'); e = np.minimum(np.minimum(X, w - X), np.minimum(Y, h - Y)); d = step(26, 0, e + 24 * (n2 - .5)); a = a * (1 - .34 * old * d)[..., None]
    if wet: q = step(1 - wet, 1.02, n1 * .5 + n2 * .5 + .2 * (Y / h)); a = a * (1 - .38 * q)[..., None]
    return a, H


def news(name, head, sub, k):
    """front page: name, date, head line over all columns, a picture and grey columns of type"""
    W, H = 704, 960; im = Image.new('RGB', (W, H), (214, 208, 190)); d = ImageDraw.Draw(im); I = (34, 32, 32); r = np.random.default_rng(700 + k); m = lambda y, t, f, c=I: d.text((W / 2, y), t, font=f, fill=c, anchor='ma'); s = 84; fn = ('timesbd', 'georgiab', 'arialbd', 'timesbd')[k]
    while d.textlength(name, font(fn, s)) > W - 60: s -= 3
    m(26 + (84 - s) // 2, name, font(fn, s)); d.line((24, 128, W - 24, 128), fill=I, width=3); d.text((28, 134), ('Montag, 21. Dezember 1987', 'Dienstag, 22. Dezember 1987', 'Sonnabend, 19. Dezember 1987', 'Donnerstag, 17. Dezember 1987')[k], font=font('times', 24), fill=I); d.text((W - 28, 134), ('40 Pf', '0,15 M', '40 Pf', '60 Pf')[k], font=font('times', 24), fill=I, anchor='ra'); d.line((24, 166, W - 24, 166), fill=I, width=2); y = 180
    for t in head:
        s = 96
        while d.textlength(t, font('arialbd' if k != 3 else 'timesbd', s)) > W - 60: s -= 4
        d.text((28, y), t, font=font('arialbd' if k != 3 else 'timesbd', s), fill=(150, 30, 26) if k == 2 and t is head[0] else I); y += int(s * 1.02)
    d.text((28, y + 6), sub, font=font('timesbd', 32), fill=I); y += 54; x0 = 28; cols = 4; cw = (W - 56 - 3 * 14) / 4; pw = cw * 2 + 14; px = 28 + (cw + 14) * (k % 3); ph = 210
    g = noise(ph, int(pw), 60, 720 + k, 4); g = (g * .6 + .4 * np.linspace(1, .2, ph)[:, None]); pic = Image.fromarray((np.clip(.16 + .62 * g, 0, 1) * 255).astype('u1')).convert('RGB'); q = ImageDraw.Draw(pic); q.polygon([(0, ph), (0, ph * .7), (pw * .2, ph * .52), (pw * .34, ph * .66), (pw * .5, ph * .6), (pw * .5, ph * .3), (pw * .55, ph * .2), (pw * .6, ph * .3), (pw * .6, ph * .62), (pw, ph * .7), (pw, ph)], fill=(38, 37, 36)); im.paste(pic, (int(px), y))
    for c in range(cols):
        x = x0 + c * (cw + 14); yy = y + (ph + 16 if px - 2 <= x < px + pw - 4 else 0)
        while yy < H - 34:
            if r.random() < .05: d.rectangle((x, yy + 2, x + cw * r.uniform(.6, .95), yy + 12), fill=(44, 42, 42)); yy += 22; continue
            z = x
            while z < x + cw * (1 if r.random() < .84 else r.uniform(.3, .8)) - 6: l = r.uniform(6, 26); l = min(l, x + cw - z); d.rectangle((z, yy + 1, z + l, yy + 5), fill=(104, 101, 97)); z += l + 4
            yy += 10
    return im.resize((W // 2, H // 2), Image.LANCZOS)


def leaflet(k):
    W, H = 384, 544; im = Image.new('RGB', (W, H), ((222, 214, 178), (206, 216, 206), (226, 222, 212))[k]); d = ImageDraw.Draw(im); I = (30, 30, 34); m = lambda y, t, f, c=I: d.text((W / 2, y), t, font=f, fill=c, anchor='ma')
    if k == 0:
        d.rectangle((0, 0, W, 96), fill=(150, 30, 26)); m(18, 'AUFRUF', font('arialbd', 62), (232, 226, 206)); y = 118
        for t in ('Bürger!', 'Verlaßt die Stadt', 'bis 24 Uhr.', '', 'Sammelplatz', 'MARKT'): m(y, t, font('arialbd', 42)); y += 54
        d.polygon([(W * .2, 470), (W * .62, 470), (W * .62, 445), (W * .82, 485), (W * .62, 525), (W * .62, 500), (W * .2, 500)], fill=(150, 30, 26))
    elif k == 1:
        m(24, 'SOLDAT !', font('arialbd', 66)); y = 122
        for t in ('Drüben stehen Leute', 'wie Du.', 'Wirf das Gewehr weg', 'und geh nach Hause.'): m(y, t, font('arial', 35)); y += 50
        d.line((30, 345, W - 30, 345), fill=I, width=4); m(362, 'Wer dieses Blatt', font('arialbd', 32)); m(402, 'vorzeigt, wird nicht', font('arialbd', 32)); m(442, 'beschossen.', font('arialbd', 32)); m(492, 'Nr. 114', font('courbd', 26))
    else:
        m(20, 'Verhalten bei Alarm', font('timesbd', 38)); d.line((30, 74, W - 30, 74), fill=I, width=3)
        for i, t in enumerate(('1. Ruhe bewahren.', '2. Licht löschen.', '3. Gas und Wasser', '    abstellen.', '4. Keller aufsuchen.', '5. Radio einschalten.')): d.text((34, 96 + i * 50), t, font=font('times', 36), fill=I)
        d.ellipse((W * .60, 410, W * .60 + 110, 520), outline=(60, 70, 140), width=6); d.text((W * .60 + 55, 465), 'KREIS', font=font('arialbd', 24), fill=(60, 70, 140), anchor='mm')
    return im.resize((W // 2, H // 2), Image.LANCZOS)


def ply(w, h, seed, mean='9a7b55', k=.8):
    """planed deal: long grain, two knots, dirty at the edges"""
    g = noise(h, w, 10, seed, 4, .6, 26.0); b = noise(h, w, 60, seed + 1, 3, .5, 9.0); q = flat(mean, w, h) * (.62 + .34 * g + .28 * b)[..., None]; Y, X = np.mgrid[0:h, 0:w].astype('f4'); r = rng(seed)
    for _ in range(2): x, y = r.uniform(.1, .9) * w, r.uniform(.25, .75) * h; d = np.hypot((X - x) / 2.4, Y - y); q = q * (1 - .5 * np.clip(1 - d / (h * .10), 0, 1))[..., None]
    grey = step(.35, .9, noise(h, w, 130, seed + 2, 4)); q = mix(q, np.repeat(lum(q)[..., None], 3, 2) * np.array((1.02, 1.0, .95), 'f4'), grey * k); return q, g * 3 + b * 2


def stamp(q, w, h, items, seed, col='1f1d1b', a=.8):
    im = Image.new('L', (w * 2, h * 2), 0); d = ImageDraw.Draw(im)
    for x, y, t, f, s in items: d.text((x * w * 2, y * h * 2), t, 255, font=font(f, s * 2), anchor='mm')
    m = np.asarray(im.resize((w, h), Image.LANCZOS), 'f4') / 255 * step(.10, .30, noise(h, w, 14, seed, 4, .6)) * a; return mix(q, np.broadcast_to(rgb(col), q.shape), m)


def cloth(kind, s, seed):
    Y, X = np.mgrid[0:s, 0:s].astype('f4'); fold = noise(s, s, 70, seed, 4, .55, 1.6); W = .5 + .25 * np.sin(X * 1.9) + .25 * np.sin(Y * 1.9); q = None
    if kind == 'plaid': a = ((X / 32).astype(int) % 2) * .5 + ((Y / 32).astype(int) % 2) * .5; q = mix(flat('4c5a48', s, s), flat('7f3a31', s, s), a) * .95; l = ((X % 64) < 3) | ((Y % 64) < 3); q[l] = rgb('b7a878')
    elif kind == 'linen': q = flat('c9c6ba', s, s); l = (np.abs(X % 86 - 10) < 2.2) | (np.abs(X % 86 - 17) < 1.2); q[l] = rgb('6c7ba0')
    elif kind == 'dress':
        q = flat('55657f', s, s); r = rng(seed)
        for _ in range(110): x, y, t = r.uniform(0, s, 2).tolist() + [r.uniform(2.5, 6)]; d = np.hypot((X - x + s / 2) % s - s / 2, (Y - y + s / 2) % s - s / 2); q[d < t] = rgb(('d9d2bd', 'b5624e', 'cfae62')[int(r.integers(3))])
    elif kind == 'knit': v = np.abs(((X / 8) % 1) - .5) * 2; W = .5 + .5 * np.sin(Y * .9 + v * 3); q = flat('7c3b36', s, s); q[((Y / 42).astype(int) % 4 == 1)] = rgb('b9ad92')
    elif kind == 'coat': q = flat('3d3a36', s, s) * (.9 + .3 * noise(s, s, 4, seed + 7, 2))[..., None]
    elif kind == 'field': q = flat('5b5d45', s, s)
    elif kind == 'sack': q = flat('8f7a57', s, s); W = np.abs(np.sin(X * .8)) * .5 + np.abs(np.sin(Y * .8)) * .5
    q = q * (.78 + .11 * W + .40 * (fold - .3))[..., None]; dirt = step(.5, .95, noise(s, s, 90, seed + 3, 4)); q = mix(q, q * rgb('6c5a48') * 1.3, dirt * .6); return q, W * 1.2 + fold * 12


def crumbs(s, seed, cols, base, size, n, w=None):
    """a heap from above, painted grain by grain: every grain light on its upper left side. -> colour, height"""
    w = w or s; r = rng(seed); fine = .4 if size[1] < 7 else 1.0; im = Image.new('RGB', (w, s), tuple(int(v * 255) for v in rgb(base))); H = Image.new('L', (w, s), 30); d, e = ImageDraw.Draw(im), ImageDraw.Draw(H); C = [rgb(c) for c in cols]
    for k in range(n):
        t = k / n; x, y = r.uniform(0, w), r.uniform(0, s); a = r.uniform(*size) * (1.5 - .6 * t); m = int(r.integers(4, 7)); th = np.sort(r.uniform(0, 6.283, m)); R = a * r.uniform(.6, 1.1, m); c = C[int(r.integers(len(C)))] * r.uniform(.7, 1.15) * (.45 + .6 * t); P = [(x + R[i] * math.cos(th[i]), y + R[i] * math.sin(th[i]) * .8) for i in range(m)]
        d.polygon(P, fill=tuple(int(min(1, v) * 255) for v in c)); e.polygon(P, fill=int(40 + 190 * t)); L = [(px * .55 + x * .45 - a * .18, py * .55 + y * .45 - a * .22) for px, py in P]; d.polygon(L, fill=tuple(int(min(1, v * 1.28) * 255) for v in c))
    return arr(im), nd.gaussian_filter(np.asarray(H, 'f4') / 255, .7) * 12 * fine


def sheet():
    """the 2048 sheet: 22 pixels a unit for papers, 16 to 30 for the rest"""
    S = Pic(); q0 = (('Der Salzbote', ('GRENZE', 'GESCHLOSSEN'), 'Räumung der Altstadt angeordnet'), ('Neue Kreiszeitung', ('Truppen an', 'der Brücke'), 'Ruhe und Ordnung sind gesichert'), ('ABENDPOST', ('ALARM !', 'Züge fallen aus'), 'Kein Verkehr über Schacht Nord'), ('Volksstimme am Fluß', ('Weihnachtsmarkt', 'abgesagt'), 'Schulen bleiben bis Januar zu'))
    for k, a in enumerate(q0): S.put('news%d' % k, k * 352, 0, *paper(news(*a, k), 20 + 9 * k, .75, .32))
    for k in range(3): S.put('leaf%d' % k, 1408 + k * 192, 0, *paper(leaflet(k), 60 + 7 * k, .55, .2, ((.5, 0),) if k else ()))
    im = Image.new('RGB', (256, 208), (212, 204, 186)); d = ImageDraw.Draw(im); [d.line((14, 40 + i * 15, 14 + 224 * (1 if i % 5 else .6), 38 + i * 15), fill=(54, 66, 118), width=2) for i in range(10)]; d.text((16, 8), 'Liebe Mutter,', font=font('segoesc', 20), fill=(54, 66, 118)); S.put('letter', 1408, 272, *paper(im, 91, .5, .1, ((.5, 0),)))
    im = Image.new('RGB', (160, 112), (218, 212, 198)); p = Image.fromarray((np.clip(.2 + .6 * noise(96, 144, 40, 95), 0, 1)[..., None] * np.array((235, 222, 196))).astype('u1')); im.paste(p, (8, 8)); d = ImageDraw.Draw(im); [(d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(196, 180, 154)), d.polygon([(x - 17, 102), (x - 12, y + 10), (x + 12, y + 10), (x + 17, 102)], fill=c)) for x, y, c in ((48, 52, (64, 58, 52)), (84, 44, (92, 84, 74)), (112, 66, (150, 136, 116)))]; S.put('photo', 1664, 272, arr(im), None, .35)
    im = Image.new('RGB', (128, 176), (206, 198, 176)); d = ImageDraw.Draw(im); d.rectangle((0, 0, 128, 70), fill=(158, 40, 34)); d.text((64, 34), 'KORNAK', font=font('arialbd', 27), fill=(230, 222, 200), anchor='mm'); d.text((64, 104), 'Filter', font=font('georgiai', 26), fill=(60, 50, 44), anchor='mm'); d.line((0, 140, 128, 140), fill=(180, 150, 80), width=6); S.put('cig', 1824, 272, arr(im), None, .5)
    a = flat('cfc5a8', 96, 176); a[:, 60:] = rgb('b9793e'); a[:, 57:60] = rgb('8a6a3a'); a = a * (.8 + .3 * noise(176, 96, 12, 97))[..., None]; a[:, :8] = rgb('2a2725'); S.put('butt', 1952, 272, a, None, .9)
    y = 480; c = flat('94764f', 512, 256) * (.76 + .3 * noise(256, 512, 90, 101, 4))[..., None]; fl = .5 + .5 * np.sin(np.arange(512) * .78)[None]; w = step(.5, .8, noise(256, 512, 120, 103, 4)); c = c * (.93 + .09 * fl)[..., None]; c = mix(c, c * .58, w); S.put('card', 0, y, c, fl * 1.4 + noise(256, 512, 60, 104) * 5)
    c = c[:, :256]; e = stamp(c, 256, 256, [(.5, .22, 'VERPFLEGUNG', 'arialbd', 29), (.5, .42, '1 Tag   Typ II', 'arial', 26), (.5, .62, '12 Packungen', 'arial', 22), (.5, .84, '10 / 86', 'courbd', 28)], 105); S.put('cardp', 512, y, e, noise(256, 256, 60, 106) * 5); c2 = flat('8a7f66', 256, 256) * (.8 + .3 * noise(256, 256, 80, 107, 4))[..., None]; S.put('ration', 768, y, stamp(c2, 256, 256, [(.5, .2, 'EISERNE', 'arialbd', 38), (.5, .38, 'RATION', 'arialbd', 38), (.5, .62, 'Kekse  Wurst  Tee', 'arial', 21), (.5, .82, 'kühl lagern', 'arial', 20)], 108, '2c3524'), noise(256, 256, 40, 109) * 6)
    a, H = ply(512, 128, 111, '8f7a55', .4); a = mix(a, a * rgb('8c9470') * 1.5, step(.3, .5, noise(128, 512, 60, 113, 4)) * .85); S.put('crate', 1024, y, stamp(a, 512, 128, [(.36, .34, '1500 PATR. 7,62', 'courbd', 34), (.36, .70, 'LOS 14-85  BRUTTO 41 KG', 'courbd', 23), (.85, .5, '▲', 'arialbd', 56)], 112, '17160f'), H)
    a, H = ply(512, 128, 114, 'a98a60', .55); S.put('plank0', 1024, y + 128, a, H); a, H = ply(512, 128, 117, '83735f', .9); S.put('plank1', 1536, y, a, H); a, H = ply(512, 128, 121, '5f4b3a', .4); S.put('plank2', 1536, y + 128, a, H)
    y = 736
    for i, k in enumerate(('plaid', 'linen', 'dress', 'knit', 'coat', 'field', 'sack')): S.put(k, i * 256, y, *cloth(k, 256, 130 + 11 * i), .95)
    c = flat('5d3c28', 256, 256) * (.66 + .4 * noise(256, 256, 50, 211, 4))[..., None]; gr = noise(256, 256, 6, 212, 3); wr = np.clip(1 - np.abs(noise(256, 256, 46, 213, 3) - .5) / .03, 0, 1); c = c * (1 - .12 * wr)[..., None]; c = mix(c, flat('8a6a4c', 256, 256), step(.80, .95, noise(256, 256, 22, 214, 4)) * .45); S.put('leather', 1792, y, c, gr * 2 - wr, .5)
    y = 992; Y, X = np.mgrid[0:256, 0:256].astype('f4')
    for i, (k, c) in enumerate((('glassg', '2c3c26'), ('glassb', '3d2413'))): a = flat(c, 128, 256) * (.6 + .9 * np.exp(-((np.arange(128) - 34) / 9.0) ** 2)[None] + .3 * np.exp(-((np.arange(128) - 92) / 14.0) ** 2)[None])[..., None]; a[120:210, :] = mix(a[120:210], np.broadcast_to(rgb(('d8cfae', 'c9b98e')[i]), (90, 128, 3)), .92); im = Image.fromarray((np.clip(a, 0, 1) * 255).astype('u1')); d = ImageDraw.Draw(im); d.text((64, 150), ('Grafen', 'Export')[i], font=font('georgiab', 26), fill=((36, 70, 44), (140, 40, 30))[i], anchor='mm'); d.text((64, 182), ('Pilsner', 'Dunkel')[i], font=font('georgiai', 24), fill=(60, 48, 40), anchor='mm'); S.put(k, i * 128, y, arr(im), None, .12)
    c = flat('8fa39f', 256, 256) * (.55 + .7 * noise(256, 256, 60, 221, 3))[..., None]; c = mix(c, flat('dfe6e6', 256, 256), step(.6, .9, noise(256, 256, 26, 222, 4)) * .6); S.put('pane', 256, y, c, noise(256, 256, 40, 223) * 2, .10)
    rib = .5 + .5 * np.sin(np.arange(256) / 256 * 2 * math.pi * 14)[:, None] * step(20, 40, np.minimum(np.arange(256), 255 - np.arange(256)))[:, None]; c = flat('a3a6a4', 256, 256) * (.55 + .4 * rib + .2 * noise(256, 256, 60, 225))[..., None]; ru = step(.55, .75, noise(256, 256, 40, 226, 5, .65)); c = mix(c, flat('6e4327', 256, 256) * (.7 + .5 * noise(256, 256, 9, 227))[..., None], ru); S.put('tin', 512, y, c, rib * 5 + np.zeros((256, 256)), .35 + .5 * ru, .8 * (1 - ru))
    im = Image.new('RGB', (256, 128), (196, 178, 128)); d = ImageDraw.Draw(im); d.rectangle((0, 0, 256, 34), fill=(44, 82, 54)); d.rectangle((0, 96, 256, 128), fill=(44, 82, 54)); [d.text((64 + 128 * i, 64), 'ERBSEN', font=font('arialbd', 28), fill=(38, 60, 40), anchor='mm') for i in (0, 1)]; a = arr(im); a = a * (.75 + .3 * noise(128, 256, 30, 228))[..., None]; S.put('label', 768, y, a, None, .6)
    c = flat('86703f', 256, 128) * (.75 + .4 * noise(128, 256, 40, 229, 4))[..., None]; c = mix(c, flat('4a4130', 256, 128), step(.6, .85, noise(128, 256, 24, 230, 4)) * .7); S.put('brass', 768, y + 128, c, None, .32, .85)
    c = flat('4b4f39', 256, 256) * (.8 + .28 * noise(256, 256, 70, 231, 4))[..., None]; ch = step(.70, .78, noise(256, 256, 34, 232, 5, .66)); c = mix(c, flat('5e4433', 256, 256) * (.7 + .5 * noise(256, 256, 10, 233))[..., None], ch); S.put('olive', 1024, y, c, (1 - ch) * 1.6, .6 + .25 * ch, .1 * ch)
    for i, (k, c, m) in enumerate((('brick', '74473a', .45), ('tile', '7a4a3b', .3), ('slate', '4a4f55', .12))):
        g = noise(256, 256, 60, 240 + 5 * i, 5, .62); f = noise(256, 256, 7, 241 + 5 * i, 3, .7); a = flat(c, 256, 256) * (.58 + .5 * g + .2 * f)[..., None]; a = mix(a, flat(('b3aa9a', '5d5a3e', '7d8482')[i], 256, 256), step(.62, .82, noise(256, 256, 46, 242 + 5 * i, 5, .62)) * (.6, .55, .4)[i]); S.put(k, 1280 + 256 * i, y, a, g * 6 + f * 3, .92)
    y = 1248
    S.put('ash', 0, y, *crumbs(512, 251, ('6d6a66', '757270', '625f5b', '7b7772', '4c4845', '6e6258'), '66625e', (1.6, 5), 15000)); S.put('coal', 512, y, *crumbs(512, 252, ('1d1c1e', '262528', '141315', '323136'), '0e0d0e', (8, 26), 1500), .42); S.put('saw', 1024, y, *crumbs(512, 253, ('a88a62', 'b0946c', '9c7f58', 'b99e78'), 'a3865e', (1.2, 3.4), 24000))
    S.put('rubble', 1536, y, *crumbs(512, 254, ('74473a', '683d32', '84564a', '8f887c', '9a9388', '6b6660'), '5f4a3e', (5, 20), 2600)); y = 1760
    S.put('saltd', 0, y, *crumbs(288, 255, ('c4c4c2', 'cdccc8', 'b9b9b8', 'd4d1ca', 'c2b3aa'), 'bdbcb9', (1.6, 5.5), 9000, 512), .55); S.put('straw', 512, y, *(lambda q, H: (q, H))(*MP.straws(512, 288, 256, 5200, 0.0, .9, (24, 90), base='5f4a26')), .95)
    v = np.abs(np.linspace(-1, 1, 288))[:, None]; X = np.arange(512)[None]; lug = nd.gaussian_filter(((((X / 512 * 16 + v * 1.3) % 1) < .5) & (v < .9)).astype('f4'), 1.2); c = flat('2a2928', 512, 288) * (.8 + .4 * lug * noise(288, 512, 30, 257))[..., None]; c = mix(c, flat('6b5c4b', 512, 288), (1 - lug) * step(.4, .9, noise(288, 512, 80, 258, 4)) * .7); S.put('tread', 1024, y, c, lug * 13, .9)
    c = flat('b2aa9a', 512, 288) * (.72 + .34 * noise(288, 512, 90, 259, 5, .6))[..., None]; S.put('plaster', 1536, y, c, noise(288, 512, 30, 260, 4) * 8, .95)
    S.save(); json.dump(CH, open(OUT + '/charts.json', 'w'), indent=0); print('sheet: %d charts' % len(CH), flush=True)


# ================================================================ pieces
class L(MP.Mesh):
    """a scene: q = 0, 1, 2 (near, middle, far). few(n) = how many of n small pieces this mesh still has"""
    def few(self, n, far=.0, mid=.45): return max(0, int(round(n * (1, mid, far)[self.q])))

    def uvr(self, ch, w, h, ppu=PX):
        """a random piece of a chart, w x h units large: corners as shares"""
        s, x, y, cw, chh = self.CH[ch]; du, dv = min(1.0, w * ppu / cw), min(1.0, h * ppu / chh); return self.r.random() * (1 - du), du, self.r.random() * (1 - dv), dv

    def skin(self, G, ch, uv=None, ang=55.0):
        """single skin (drawn from both sides) whose normal looks up"""
        a, b = G.shape[:2]; U = np.stack(np.meshgrid(np.linspace(0, 1, a), np.linspace(0, 1, b), indexing='ij'), -1)
        if uv: U = np.stack([uv[0] + U[..., 0] * uv[1], uv[2] + U[..., 1] * uv[3]], -1)
        n = np.cross(G[-1, 0] - G[0, 0], G[0, -1] - G[0, 0])[2]; self.quads(G, U, ch, ang, flip=n < 0)

    def page(self, ch, w, h, at, yaw, up=1.6, wall=None, z=.0, n=None, part=None, curl=0.0):
        """a sheet of paper lying on the ground, waved and with raised corners. wall = y of a wall's face: what would go past it stands up against it. part = (u0, du, v0, dv): only a torn piece"""
        r = self.r; a, b = n or ((6, 8), (3, 4), (1, 1))[self.q]; f = r.uniform(0, 6.28, 6); u, v = np.meshgrid(np.linspace(0, 1, a + 1), np.linspace(0, 1, b + 1), indexing='ij'); X, Y = (u - .5) * w, (.5 - v) * h; k1, k2 = r.uniform(.25, .5, 2)
        W = np.abs(np.sin(X * k1 + Y * .13 + f[0]) * .6 + np.sin(Y * k2 - X * .17 + f[1]) * .5 + .35 * np.sin(X * 1.1 + f[2]) * np.sin(Y * .9 + f[3])); e = np.maximum(np.abs(u - .5), np.abs(v - .5)) * 2; c = (np.abs(u - .5) * 2) * (np.abs(v - .5) * 2); Z = z + .22 + up * W * (.35 + .65 * e) + curl * c ** 3 * (.5 + .5 * np.sin(f[4] + 3 * (u > .5) + 5 * (v > .5))); R = rot(yaw); P = np.stack([X, Y, 0 * X], -1) @ R.T; x, y = P[..., 0] + at[0], P[..., 1] + at[1]
        if wall is not None: o = np.maximum(0, wall + .35 - y); y = np.maximum(y, wall + .35 + .10 * o); Z = Z + o * .97
        self.skin(np.stack([x, y, Z], -1), ch, part, 70)

    def ball(self, ch, c, s, seed=0):
        """a crumpled sheet: a ball with hard dents"""
        r = self.r; n = ((7, 5), (5, 3), (4, 2))[self.q]; t = np.linspace(0, 2 * math.pi, n[0] + 1); p = np.linspace(-.5, .5, n[1] + 1) * math.pi; R = s * r.uniform(.62, 1.12, (n[1] + 1, n[0] + 1)); R[:, -1] = R[:, 0]; R[0] = R[0, 0]; R[-1] = R[-1, 0]
        G = np.stack([R * np.cos(p)[:, None] * np.cos(t), R * np.cos(p)[:, None] * np.sin(t), R * .8 * np.sin(p)[:, None] + s * .62], -1) + np.array(c, float); U = np.stack(np.broadcast_arrays(np.linspace(.1, .9, n[0] + 1)[None], np.linspace(.1, .9, n[1] + 1)[:, None]), -1); self.quads(G, U, ch, 25)

    def cloth(self, ch, w, h, at, yaw, fold=2.4, wall=None, z=0.0, n=None, pull=0.0):
        """a garment thrown down: deep folds, thicker in the middle, its hem on the ground"""
        r = self.r; a, b = n or ((12, 12), (6, 6), (2, 2))[self.q]; f = r.uniform(0, 6.28, 6); u, v = np.meshgrid(np.linspace(-1, 1, a + 1), np.linspace(-1, 1, b + 1), indexing='ij'); q = 1 - .16 * np.sin(3 * u + f[0]) * v - .22 * (u * v) ** 2 - pull * v * u; X, Y = u * w / 2 * q + 1.2 * np.sin(v * 4 + f[1]), v * h / 2 * q + 1.2 * np.sin(u * 5 + f[2]); e = np.maximum(np.abs(u), np.abs(v))
        Z = fold * (.7 * np.abs(np.sin(X * .42 + Y * .15 + f[3])) + .6 * np.abs(np.sin(Y * .36 - X * .22 + f[4])) + .3 * np.abs(np.sin(X * .9 + Y * .8 + f[5]))) * (1 - .75 * e ** 3) + .2; P = np.stack([X, Y, 0 * X], -1) @ rot(yaw).T; x, y = P[..., 0] + at[0], P[..., 1] + at[1]
        if wall is not None: o = np.maximum(0, wall + .5 - y); y = np.maximum(y, wall + .5 + .15 * o); Z = Z + o * .9
        Z = Z + (z(x, y) if callable(z) else z); s = (self.uvr(ch, w, h, 11)); self.skin(np.stack([x, y, Z], -1), ch, s, 65)

    def cube(self, c, size, ch, R=None, end=None, bend=0.0, skip='', uv=None):
        """box with corners knocked about (brick, block, plank); uv = chart of the two large faces taken whole"""
        R = np.eye(3) if R is None else R; h = np.array(size, float) / 2; r = self.r; V = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) * h + r.uniform(-1, 1, (8, 3)) * bend; V = V @ R.T + np.array(c, float)
        for q, n, (i, j) in (((0, 1, 3, 2), 'x', (1, 2)), ((4, 6, 7, 5), 'X', (1, 2)), ((0, 4, 5, 1), 'y', (0, 2)), ((2, 3, 7, 6), 'Y', (0, 2)), ((0, 2, 6, 4), 'z', (0, 1)), ((1, 5, 7, 3), 'Z', (0, 1))):
            if n in skip: continue
            C = end if end and n in 'xX' else ch; P = V[list(q)]; l0 = np.linalg.norm(P[1] - P[0]); l1 = np.linalg.norm(P[2] - P[1]); s = self.CH[C]; sw = l0 < l1; a, b = max(l0, l1), min(l0, l1); u0, du, v0, dv = (0, 1, 0, 1) if uv and n in uv else self.uvr(C, a, b, min(PX, s[3] / max(a, 1), s[4] / max(b, .5))); K = [(u0, v0 + dv), (u0 + du, v0 + dv), (u0 + du, v0), (u0, v0)]; K = K[1:] + K[:1] if sw else K
            U = self.uv(C, np.array([k[0] for k in K]), np.array([k[1] for k in K])); T = [[0, 1, 2], [0, 2, 3]]; self.add(P[T], U[T], 'lit', None, 30)

    def plate(self, c, ch, size, t, R=None, n=5, edge=True, hole=False, seed=None):
        """a flat broken piece: many-cornered outline, thickness t"""
        r = self.r; n = n if self.q == 0 else min(n, 4); th = np.sort(r.uniform(0, 1, n) * .7 + np.arange(n)) / n * 2 * math.pi; q = size / 2 * r.uniform(.65, 1.15, n); P = np.stack([q * np.cos(th), q * np.sin(th) * r.uniform(.6, 1), np.full(n, t / 2)], -1); R = np.eye(3) if R is None else R; o = r.random(2) * .4 + .1; s = self.CH[ch]; U = self.uv(ch, o[0] + (P[:, 0] + size) * PX * .8 / s[3] % .5, o[1] + (P[:, 1] + size) * PX * .8 / s[4] % .5); A = P @ R.T + np.array(c, float); B = (P - (0, 0, t)) @ R.T + np.array(c, float)
        for i in range(1, n - 1): self.add(A[[0, i, i + 1]][None], U[[0, i, i + 1]][None], 'lit')
        if edge and self.q < 2:
            for i in range(n): j = (i + 1) % n; self.add(np.array([[A[i], B[i], B[j]], [A[i], B[j], A[j]]]), np.array([[U[i], U[i] + .004, U[j] + .004], [U[i], U[j] + .004, U[j]]]), 'lit')

    def lump(self, c, size, ch, sink=.25):
        """a broken stone, a piece of coal: eight to twenty faces"""
        r = self.r; V = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float); T = np.array([(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]); P = V[T]
        if self.q == 0 and max(size) > 2.2: a, b, d = P[:, 0], P[:, 1], P[:, 2]; ab, bd, da = unit(a + b), unit(b + d), unit(d + a); P = np.concatenate([np.stack(k, 1) for k in ((a, ab, da), (ab, b, bd), (da, bd, d), (ab, bd, da))])
        k = np.unique(np.round(P.reshape(-1, 3), 3), axis=0, return_inverse=True)[1].reshape(-1); m = r.uniform(.68, 1.12, k.max() + 1)[k].reshape(-1, 3, 1); P = P * m * np.array(size) / 2; P = P @ rot(*r.uniform(0, 360, 3)).T; P = P + np.array(c, float) + (0, 0, max(size) * (.5 - sink) * .8)
        if self.q == 2: P = P[P[:, :, 2].max(1) > c[2] + .3]
        o = r.random(2) * .6 + .05; s = self.CH[ch]; ax = np.abs(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])).argmax(1); ij = np.array([(1, 2), (0, 2), (0, 1)])[ax]; q = P - np.array(c, float); u = np.take_along_axis(q, np.repeat(ij[:, None, :1], 3, 1), 2)[..., 0]; v = np.take_along_axis(q, np.repeat(ij[:, None, 1:], 3, 1), 2)[..., 0]; U = self.uv(ch, np.clip(o[0] + .15 + u * 16 / s[3], .01, .99), np.clip(o[1] + .15 + v * 16 / s[4], .01, .99)); self.add(P, U, 'lit', None, 28)

    def heap(self, ch, rx, ry, h, at=(0, 0), wall=None, ppu=13.0, seed=1, rim=.7, flat_=1.7):
        """a poured heap with an uneven foot that runs into the ground. -> height as a function of the place"""
        n, m = ((40, 8), (18, 4), (9, 2))[self.q]; r = rng(seed); f = r.uniform(0, 6.28, 8); t = np.linspace(0, 2 * math.pi, n + 1); k = np.linspace(0, 1, m + 1) ** .85; e = 1 + .16 * np.sin(2 * t + f[0]) + .12 * np.sin(3 * t + f[1]) + .09 * np.sin(5 * t + f[2]); s = self.CH[ch]; jag = r.uniform(-.09, .06, n + 1); jag[-1] = jag[0]
        prof = lambda q: h * (.5 + .5 * np.cos(math.pi * np.clip(np.abs(q), 0, 1))) ** .85
        def hf(x, y): x, y = np.asarray(x, float) - at[0], np.asarray(y, float) - at[1]; a = np.arctan2(y / ry, x / rx); d = np.hypot(x / rx, y / ry) / (1 + .16 * np.sin(2 * a + f[0]) + .12 * np.sin(3 * a + f[1]) + .09 * np.sin(5 * a + f[2])); return prof(np.minimum(d, 1)) + .10 * h * np.sin(x * .33 + f[3]) * np.sin(y * .37 + f[4]) * (d < .8)
        e = e[None] * (1 + jag[None] * (k[:, None] > .8)); X, Y = at[0] + rx * k[:, None] * e * np.cos(t), at[1] + ry * k[:, None] * e * np.sin(t); Y = Y if wall is None else np.maximum(Y, wall - .4); Z = hf(X, Y); Z[-1] = -rim; p = min(ppu, .96 * s[3] / (2.8 * rx), .96 * s[4] / (2.8 * ry)); U = np.stack([.5 + (X - at[0]) * p / s[3], .5 + (Y - at[1]) * p / s[4]], -1); self.quads(np.stack([X, Y, Z], -1), U, ch, 70); return hf

    def straws(self, n, at, rx, ry, z=None, l=(4, 9), ch='straw', lift=1.2, y0=-1e9):
        """loose blades: thin skins, each its own way"""
        r = self.r
        for _ in range(self.few(n, .0, .3)):
            a, d = r.uniform(0, 6.283), math.sqrt(r.random()); x, y = at[0] + rx * d * math.cos(a), max(y0, at[1] + ry * d * math.sin(a)); y_ = r.uniform(0, 6.283); le = r.uniform(*l) / 2; w = .16; zz = (float(z(x, y)) if z else 0) + .2; u, v = np.array((math.cos(y_), math.sin(y_))), np.array((-math.sin(y_), math.cos(y_))); g = np.array([[[x + u[0] * s * le + v[0] * e * w, y + u[1] * s * le + v[1] * e * w, zz + (lift * r.random() if s > 0 else 0)] for e in (-1, 1)] for s in (-1, 1)]); q = r.random(2) * .5; self.skin(g, ch, (q[0], .3, q[1], .02))

    def bottle(self, at, yaw, ch='glassg', lie=True, broken=False, k=1.0, z=0.0):
        """half litre bottle, 9.4 units high; broken = the lower half with a jagged rim"""
        p = [(0, 0), (1.25, 0), (1.32, .4), (1.32, 5.2), (1.1, 6.3), (.55, 7.6), (.5, 9.0), (.62, 9.1), (.62, 9.4), (.3, 9.4)] if self.q == 0 else [(1.3, 0), (1.32, 5.2), (.52, 7.6), (.55, 9.4)] if self.q == 1 else [(1.3, 0), (1.2, 5.6), (.5, 9.4)]
        if broken: p = [(0, 0), (1.25, 0), (1.32, .4), (1.32, 3.6)] if self.q == 0 else [(1.3, 0), (1.32, 3.4)]
        R = rot(yaw) @ (rot(0, 2 - 90) if lie else np.eye(3)); c = np.array((at[0], at[1], z + (1.3 * k if lie else 0))); n = 9 if self.q == 0 else 8; t = np.linspace(0, 2 * math.pi, max(4, int(n * (1, .7, .5)[self.q])) + 1); q = np.array(p) * k; rr = np.repeat(q[:, 1:], len(t), 1)
        if broken and self.q == 0: rr[-1, :-1] += self.r.uniform(-1.4, 2.2, len(t) - 1); rr[-1, -1] = rr[-1, 0]
        G = np.stack([q[:, :1] * np.cos(t), q[:, :1] * np.sin(t), rr], -1) @ R.T + c; U = np.stack(np.broadcast_arrays(np.linspace(.01, .99, len(t))[None], .985 - .97 * np.clip(q[:, 1:] / (9.4 * k), 0, 1)), -1); self.quads(G, U, ch, 45)

    def can(self, at, yaw, ch='label', lie=False, crush=0.0, r_=1.65, h=4.3, z=0.0, lid=True):
        n = (12, 8, 5)[self.q]; t = np.linspace(0, 2 * math.pi, n + 1); R = rot(yaw) @ (rot(0, -88) if lie else np.eye(3)); hs = (0, .5, 1) if crush and self.q == 0 else (0, 1); G = np.array([[(r_ * math.cos(a) * (1 - crush * (.6 if k == .5 else .1) * abs(math.cos(a + 1))), r_ * math.sin(a), h * k) for a in t] for k in hs]) @ R.T + (at[0], at[1], z + (r_ if lie else 0)); U = np.stack(np.broadcast_arrays(np.linspace(.01, .99, n + 1)[None], 1 - np.array(hs)[:, None]), -1); self.quads(G, U, ch, 60)
        if self.q < 2:
            for k, e in ((0, -1), (1, 1)):
                g = G[-1 if k else 0]; c = g[:-1].mean(0) - (R @ np.array((0, 0, 1.0))) * (3.2 if k else 0); i = np.arange(n); P = np.stack([np.broadcast_to(c, (n, 3)), g[i], g[i + 1]], 1); P = P if k else P[:, ::-1]; o = np.stack([.5 + .1 * np.cos(t), .5 + .1 * np.sin(t)], -1); U = np.stack([np.full((n, 2), .5), o[i], o[i + 1]], 1); U = U if k else U[:, ::-1]; self.add(P, self.uv('tin', U[..., 0], U[..., 1]), 'lit', None, 20)
            if lid: self.plate(np.array((at[0], at[1], z)) + R @ np.array((r_ * 1.4, 0, h + .9)), 'tin', 2 * r_, .08, R @ rot(0, -68), 8, False)

    def carton(self, at, size, yaw, ch='card', face='card', crush=1.0, open_=True, z=0.0, tilt=0.0):
        """cardboard box gone soft: walls lean and buckle, flaps hang out"""
        l, w, h = size; r = self.r; R = rot(yaw, tilt); V = np.array([(x * l / 2, y * w / 2, zz * h) for zz in (0, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]); V[4:] += r.uniform(-1, 1, (4, 3)) * np.array((1.6, 1.6, .9)) * crush; T = np.array((at[0], at[1], z + (abs(math.sin(math.radians(tilt))) * l / 2)))
        for i in range(4):
            j = (i + 1) % 4; a, b, c, d = V[i], V[j], V[4 + j], V[4 + i]; m = 3 if self.q == 0 else 1; out = unit(np.cross(b - a, d - a)); G = np.array([[(a + (b - a) * u) * (1 - v) + (d + (c - d) * u) * v + out * (crush * 1.1 * math.sin(math.pi * u) * math.sin(math.pi * v) * (1 if i % 2 else -1) if m > 1 else 0) for v in np.linspace(0, 1, m + 1)] for u in np.linspace(0, 1, m + 1)]) @ R.T + T; U = np.stack(np.broadcast_arrays(np.linspace(0, 1, m + 1)[:, None], 1 - np.linspace(0, 1, m + 1)[None]), -1); C = face if i % 2 == 0 else ch
            if C == 'card': U = U * (min(1, l * 12 / 506), min(1, h * 12 / 250))
            self.quads(G, U, C, 40)
            if open_ and self.q < 2: a, b = V[4 + i], V[4 + j]; e = r.uniform(.35, .5) * (w if i % 2 == 0 else l); th = r.uniform(-.5, 1.5); f = unit(np.cross(b - a, (0, 0, 1.0))) * math.cos(th) * e - np.array((0, 0, math.sin(th) * e * .8)); G = np.array([[a, a + f], [b, b + f]]) @ R.T + T; self.skin(G, 'card', (.1, min(.8, np.linalg.norm(b - a) * 12 / 506), .1, min(.8, e * 12 / 250)))
        if not open_: self.skin(np.array([[V[4], V[7]], [V[5], V[6]]]) @ R.T + T, 'card', (0, min(1, l * 12 / 506), 0, min(1, w * 12 / 250)))
        elif self.q < 2: self.skin(np.array([[V[0], V[3]], [V[1], V[2]]]) @ R.T + T + (0, 0, .4), 'card', (0, .5, 0, .8))

    def pan(self, at, yaw, k=1.0, z=0.0, tilt=(0, 0), ch='tile', broken=0.0):
        """an S-shaped roof tile, 13 x 9 units; broken = share that is missing, with a crooked break"""
        r = self.r; n, m = ((7, 2), (4, 1), (2, 1))[self.q]; u = np.linspace(-1, 1, n + 1); v = np.linspace(-1, 1 - 2 * broken, m + 1); R = rot(yaw, *tilt); jag = r.uniform(-1.3, 1.3, n + 1) * (broken > 0); prof = 1.05 * np.sin(u * math.pi * .95) + .35
        top = np.array([[(v[j] * 6.4 * k + (jag[i] if j == m else 0), u[i] * 4.4 * k, prof[i] * k + 1.0) for j in range(m + 1)] for i in range(n + 1)]); o = r.random(2) * .4; U = np.stack(np.meshgrid(np.linspace(o[0], o[0] + .55, n + 1), np.linspace(o[1], o[1] + .55, m + 1), indexing='ij'), -1); T = np.array((at[0], at[1], z)); self.quads(top @ R.T + T, U, ch, 60, flip=np.cross(top[-1, 0] - top[0, 0], top[0, -1] - top[0, 0])[2] < 0)
        if self.q == 0:                                          # thickness at the four rims
            low = top - (0, 0, .62)
            for a, b in ((top[:, 0], low[:, 0]), (low[:, -1], top[:, -1]), (low[0], top[0]), (top[-1], low[-1])): G = np.stack([a, b]) @ R.T + T; self.quads(G, np.stack(np.broadcast_arrays(np.array((.2, .23))[:, None], np.linspace(.1, .5, G.shape[1])[None]), -1), ch, 30)

    def case(self, at, yaw, r_=.26, l=2.0, z=0.0, lie=True, ch='brass', cap=True):
        n = (12, 8, 5)[self.q] if r_ > 1 else (6, 5, 4)[self.q]; t = np.linspace(0, 2 * math.pi, n + 1); R = rot(yaw) @ (rot(0, -89) if lie else np.eye(3)); P = [(.97, 0), (1, .03), (1, .97), (.95, 1)] if r_ > 2.5 else [(1.12, 0), (1.1, .06), (1, .1), (.95, .82), (.72, .88), (.70, 1)] if r_ > 1 and self.q == 0 else [(1, 0), (.94, .82), (.7, 1)] if self.q == 0 else [(1, 0), (1 if r_ > 2.5 else .8, 1)]; q = np.array(P); G = np.stack([q[:, :1] * r_ * np.cos(t), q[:, :1] * r_ * np.sin(t), np.repeat(q[:, 1:] * l, n + 1, 1)], -1) @ R.T + (at[0], at[1], z + (r_ if lie else 0)); u = self.r.random() * .5; U = np.stack(np.broadcast_arrays(np.linspace(u, u + .45, n + 1)[None], .95 - .9 * q[:, 1:]), -1); self.quads(G, U, ch, 50)
        if cap and self.q < 2: g = G[0]; i = np.arange(1, n - 1); P = np.stack([np.broadcast_to(g[0], (n - 2, 3)), g[i + 1], g[i]], 1); self.add(P, np.broadcast_to(self.uv(ch, np.array((.3, .4, .4)), np.array((.3, .3, .4))), (n - 2, 3, 2)), 'lit', None, 20); g = G[-1]; c = g[:-1].mean(0) - (R @ np.array((0, 0, 1.0))) * r_ * .5; k = np.arange(n); P = np.stack([np.broadcast_to(c, (n, 3)), g[k], g[k + 1]], 1); self.add(P, np.broadcast_to(self.uv('coal', np.array((.5, .51, .5)), np.array((.5, .5, .51))), (n, 3, 2)), 'lit', None, 20)

    def cable(self, pts, r_=.35, ch='tread'):
        n = (6, 4, 3)[self.q]; P = np.array(pts, float)
        if self.q: P = P[::2] if len(P) % 2 else np.concatenate([P[::2], P[-1:]])
        d = unit(np.gradient(P, axis=0)); a = unit(np.cross(d, (0, 0, 1.0))); b = np.cross(a, d); t = np.linspace(0, 2 * math.pi, n + 1); G = P[:, None] + r_ * (np.cos(t)[None, :, None] * a[:, None] + np.sin(t)[None, :, None] * b[:, None]); U = np.stack(np.broadcast_arrays(np.linspace(.1, .9, len(P))[:, None], np.linspace(.42, .5, n + 1)[None]), -1); self.quads(G, U, ch, 70)

    def shoe(self, at, yaw, ch='leather', k=1.0, side=False, z=0.0):
        """a low shoe, 11.5 long, its opening dark; side = fallen over"""
        a = (9, 6, 4)[self.q]; n = (8, 6, 4)[self.q]; s = np.linspace(0, 1, a); hw = np.interp(s, (0, .1, .35, .7, .92, 1), (.9, 1.45, 1.35, 1.95, 1.4, .5)); ht = np.interp(s, (0, .08, .42, .55, .9, 1), (3.2, 3.5, 3.3, 2.5, 1.5, .9)); t = np.linspace(0, 2 * math.pi, n + 1); G = np.stack([np.repeat((s * 11.5 - 5.5)[:, None], n + 1, 1), hw[:, None] * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** .7, ht[:, None] * np.maximum(np.sin(t), 0) ** .8], -1) * k; R = rot(yaw, 0, 82 if side else 0); U = np.stack(np.broadcast_arrays(np.linspace(.05, .75, a)[:, None], np.abs(np.linspace(-1, 1, n + 1))[None] * .5 + .1), -1); c = np.array((at[0], at[1], z + (1.6 * k if side else .1))); self.quads(G @ R.T + c, U, ch, 60)
        if self.q < 2: o = np.array([(-4.6, .0, 3.45), (-3.6, 1.0, 3.62), (-1.6, 1.05, 3.5), (-.6, 0, 3.3), (-1.6, -1.05, 3.5), (-3.6, -1.0, 3.62)]) * k @ R.T + c; [self.add(o[[0, i, i + 1]][None], np.broadcast_to(self.uv('coal', np.array((.5, .51, .5)), np.array((.5, .5, .51))), (1, 3, 2)), 'lit') for i in range(1, 5)]

    def strew(self, n, rx, ry, at=(0, 0), hole=0.0, far=.0, mid=.45, y0=None):
        """n places by chance in an ellipse, thicker towards the middle"""
        r = self.r; out = []
        for _ in range(n): a, d = r.uniform(0, 6.283), max(hole, r.random() ** .62); x, y = at[0] + rx * d * math.cos(a), at[1] + ry * d * math.sin(a); out.append((x, y if y0 is None else max(y, y0), r.uniform(0, 360)))
        return out[:self.few(n, far, mid)]

    def pillow(self, x, y, l, w, t=1.7, yaw=0.0):
        """snow that has blown over the older pieces"""
        if self.q < 2: self.snow((x, y, -.9), l, w, t, yaw, over=0, pw=2.4, lip=t + .9)


# ================================================================ the scenes
def news_wall_a(M):
    """west wind lays the papers at the foot of a wall: three pages stand up against it, the others under them, a ball or two before"""
    for i, (ch, x, y, a) in enumerate((('news0', -15, 9, 8), ('news2', 3, 7.5, -14), ('news1', 19, 10, 22), ('leaf0', -4, 15, 40), ('leaf0', 10, 18, -65), ('news3', -30, 12, 78))): M.page(ch, *((16, 21.5) if 'news' in ch else (8.6, 12)), (x, y), a, 1.7, .0, .25 * i, curl=2)
    if M.q < 2: M.ball('news1', (28, 14, 0), 2.6); M.ball('news3', (-20, 20, 0), 2.2); M.page('letter', 9, 7.5, (0, 24), 25)
    M.pillow(6, 2, 40, 9, 1.8); M.hbox(-36, 32, 0, 22, -.5, 2)


def news_wall_b(M):
    """a burst bundle of the last issue, still in its string, the upper copies blown along the wall"""
    [M.cube((-14, 9, .55 + i * 1.05), (16.2, 11, 1.0), 'plaster', rot(4 + (i * 37 % 7) - 3), bend=.15, skip='z' + ('Z' if i < 4 else '')) for i in range(5)] if M.q == 0 else M.cube((-14, 9, 2.7), (16.2, 11, 5.4), 'plaster', rot(4), skip='z'); M.page('news1', 15.8, 10.6, (-14, 9), 4, .3, None, 5.4, part=(0, 1, 0, .5)); M.cable([(-14 + 0, 9 + 5.8 * s, 5.8) for s in (-1, -.3, .3, 1)], .18, 'sack') if M.q == 0 else None
    for i, (ch, x, y, a) in enumerate((('news1', 6, 8, 12), ('news1', 20, 11, -33), ('news1', 34, 7, 71), ('news1', 13, 20, 55))): M.page(ch, 16, 21.5, (x, y), a, 1.8, 0, .2 * i, curl=2.5)
    M.pillow(24, 2, 34, 8, 1.6); M.hbox(-22, 42, 1, 26, -.5, 4)


def news_wall_c(M):
    """leaflets that were thrown from a car: small sheets thick at the wall, thin away from it"""
    for i, (x, y, a) in enumerate(M.strew(16, 34, 15, (0, 9), far=.5, mid=.8, y0=3)): M.page('leaf1' if i % 5 else 'leaf0', 8.6, 12, (x, y), a, .9, 0, .12 * (i % 5), ((3, 4), (2, 2), (1, 1))[M.q], curl=1.5)
    M.pillow(-12, 1.5, 30, 6, 1.4); M.hbox(-34, 34, 0, 24, -.5, 1)


def sheets_a(M):
    """pages in the open, half snowed in"""
    for i, (ch, x, y, a) in enumerate((('news0', -8, 4, 25), ('news3', 12, -6, 110), ('leaf2', 0, -18, 60), ('leaf0', 22, 14, 15))): M.page(ch, *((16, 21.5) if 'news' in ch else (8.6, 12)), (x, y), a, 1.5, None, .1 * i, curl=2)
    M.ball('news2', (-22, -10, 0), 2.4) if M.q < 2 else None; M.pillow(-14, 8, 20, 11, 1.7, 30); M.pillow(17, -12, 15, 9, 1.4, 100); M.hbox(-24, 28, -24, 18, -.5, 1)


def sheets_b(M):
    for i, (x, y, a) in enumerate(M.strew(11, 34, 26, far=.55, mid=.8)): M.page(('leaf1', 'leaf0', 'leaf1', 'leaf2')[i % 4], 8.6, 12, (x, y), a, .8, None, .1 * (i % 4), ((3, 4), (2, 2), (1, 1))[M.q], curl=1.6)
    M.pillow(8, 5, 18, 10, 1.3, 40); M.hbox(-34, 34, -26, 26, -.5, 1)


def bench_a(M):
    """where people wait: cigarette ends trodden out in a half ring, an empty packet, a bottle, a tram ticket"""
    for x, y, a in M.strew(26, 24, 12, (0, 0), far=0, mid=.4): M.case((x, y), a, .17, 1.5 * M.r.uniform(.45, 1), .05, ch='butt', cap=False)
    M.page('cig', 3.4, 4.9, (9, 4), 30, .5, n=((3, 3), (1, 1), (1, 1))[M.q]); M.cube((-12, 5, .45), (4.9, 3.4, .9), 'cig', rot(55), skip='z', uv='Z'); M.bottle((-3, -9), 72, 'glassg'); M.page('letter', 5, 3, (3, 9), 60, .3, n=((2, 2), (1, 1), (1, 1))[M.q]); M.plate((14, -5, .1), 'tin', 1.2, .1, None, 7, False) if M.q == 0 else None; M.hbox(-24, 24, -12, 12, -.3, 1)


def bottles_a(M):
    """the last evening: beer bottles at the wall, two stand, one is broken"""
    r = M.r; [M.bottle((x, y), r.uniform(0, 360), c, l) for x, y, c, l in ((-14, 3, 'glassg', False), (-10, 3.6, 'glassg', False), (-3, 7, 'glassb', True), (6, 4, 'glassg', True), (12, 9, 'glassb', True), (-9, 10, 'glassg', True), (2.4, 3, 'glassb', False))]; M.bottle((16, 4), 0, 'glassg', False, True)
    [M.plate((x, y, .2 + .3 * r.random()), 'glassg', r.uniform(1, 2.6), .12, rot(a, r.uniform(-16, 16)), 4, False) for x, y, a in M.strew(18, 9, 6, (19, 7), mid=.4)]; M.can((-20, 5), 10, 'label', True, .5); [M.case((x, y), a, .17, 1.1, .05, ch='butt', cap=False) for x, y, a in M.strew(8, 14, 6, (-6, 10), mid=0)]; M.pillow(-14, 1.6, 22, 5, 1.2); M.hbox(-22, 28, 1, 14, -.3, 6)


def bottles_b(M):
    """a beer crate that fell off a cart: slats, bottles half out, broken glass and frozen beer"""
    r = M.r; R = rot(18, 0, 0); c = np.array((0, 0, 5.4)); q = lambda *p: c + R @ np.array(p, float)
    for s in (-1, 1): [M.cube(q(0, s * 5.8, z), (18, .7, 3.0), 'plank0', R) for z in (-3.6, .4, 4.0)]; [M.cube(q(s * 8.7, 0, z), (.8, 11.4, 3.0), 'plank0', R) for z in (-3.6, .4, 4.0)] if M.q < 2 else M.cube(q(s * 8.7, 0, 0), (.8, 11.4, 10), 'plank0', R)
    M.cube(q(0, 0, -5.0), (17, 11, .6), 'plank1', R); [M.bottle(q(x, y, 0)[:2], 0, 'glassg', False, z=.8) for x in (-6, -2, 2) for y in (-3, 0.2) if M.q < 2]; [M.bottle((x, y), a, 'glassg') for x, y, a in ((16, 6, 40), (20, -4, -70), (13, -12, 160))]; M.bottle((25, 5), 0, 'glassg', False, True)
    [M.plate((x, y, .2 + .3 * r.random()), 'glassg', r.uniform(1, 2.8), .12, rot(a, r.uniform(-20, 20)), 4, False) for x, y, a in M.strew(26, 13, 11, (21, 0), mid=.35)]; M.hbox(-10, 10, -8, 8, 0, 10.5)


def cartons_a(M):
    """boxes put out for the dustmen who did not come: soft from the snow, one squashed flat"""
    M.carton((-13, 11), (18, 14, 13), 5, face='cardp'); M.carton((9, 10), (15, 12, 10), -12, 'card', 'ration', 1.4); M.carton((-11, 11.5), (13, 11, 8), 14, z=12.6, open_=False, crush=.7) if M.q < 2 else None; M.page('card', 20, 15, (27, 14), 25, .8, part=(0, .9, 0, .9)); M.page('news2', 16, 21, (14, 25), 60, 1.6, curl=2); M.can((-28, 14), 40, 'label', True, .4); M.can((-25, 18), 0, 'tin', False); M.pillow(9, 9, 13, 10, 1.5, -12) if 0 else None; M.pillow(24, 3, 24, 7, 1.7); M.hbox(-23, 18, 2, 20, 0, 13); M.hbox(-19, -2.5, 3, 20, 13, 21)


def cartons_b(M):
    """one torn open and trodden flat, tins and packing paper out of it"""
    M.carton((0, 0), (20, 15, 11), 30, face='cardp', crush=2.2, tilt=0); M.page('card', 24, 16, (22, 10), -20, .9, part=(0, 1, 0, 1)); M.page('news0', 16, 21, (-18, 12), 200, 2.2, curl=3); [M.can((x, y), a, 'label' if i % 2 else 'tin', i % 3 > 0, .3) for i, (x, y, a) in enumerate(((16, -8, 20), (22, -4, 100), (-14, -10, 70), (12, -14, 200)))]; M.ball('news3', (-24, -3, 0), 2.6) if M.q < 2 else None; M.pillow(-10, 10, 20, 10, 1.6, 20); M.hbox(-12, 12, -11, 11, 0, 9)


def crate_a(M):
    """a goods crate broken open: two sides stand, boards and nails round it, straw out of it"""
    r = M.r; hf = M.heap('straw', 15, 11, 3.2, (2, 1), seed=5); [M.cube((-13, y, z), (.9, 7.0, 26), 'plank0', rot(90) @ rot(0, 0, 0) @ rot(r.uniform(-2, 2), 90 + r.uniform(-4, 4)) if 0 else rot(0, 0, 0), bend=.2) for y, z in ((-9, 12), (-1.5, 11.5), (6, 12.4))]; M.cube((-12.2, -1.5, 5), (1.2, 24, 3.4), 'plank2', None, bend=.1); [M.cube((-1, 10.4, z), (25, .9, 6.6), 'plank0', rot(-4 + 3 * i), bend=.2) for i, z in enumerate((3.6, 11))]
    [M.cube((x, y, z), (l, 6.4, .9), ch, rot(a, p), bend=.2) for x, y, z, l, a, p, ch in ((14, -9, 1.0, 27, 24, 1.5, 'plank0'), (24, 3, .8, 24, -50, 1, 'crate'), (2, -18, .6, 22, 172, 0, 'plank1'), (20, -20, 1.3, 25, 70, 3, 'plank0'))]; M.straws(46, (6, -4), 22, 18, hf); M.pillow(-2, 12.5, 14, 4, 1.2); M.hbox(-15, 13, -12, 12, 0, 14)


def crate_b(M):
    """boards of a fence or a stall, blown down and snowed in"""
    r = M.r; [M.cube((x, y, z), (l, w, .95), ch, rot(a, p), bend=.2) for x, y, z, l, w, a, p, ch in ((0, 0, .6, 46, 6.2, 8, 0, 'plank1'), (-3, 8, 1.2, 41, 5.6, -13, 1.0, 'plank2'), (6, -9, .7, 34, 6.4, 31, .4, 'plank1'), (-14, -8, 1.6, 28, 4, 84, 2.4, 'plank0'), (20, 6, 1.4, 21, 6, 118, 3, 'plank1'))]; M.cube((-16, 2, 1.7), (22, 3.2, 1.6), 'plank2', rot(95, 1), bend=.2); M.pillow(8, 2, 26, 11, 1.8, 10); M.pillow(-17, -13, 14, 9, 1.4); M.hbox(-24, 26, -16, 14, 0, 2.5)


def crate_c(M):
    """fruit boxes from the market, thin slats, one on its side"""
    def box(at, yaw, tilt=0.0, z=0.0, gone=()):
        R = rot(yaw, 0, tilt); c = np.array((at[0], at[1], z)); p = lambda *q: c + R @ np.array(q, float)
        for i, y in enumerate((-4.6, -1.5, 1.6, 4.7)):
            if i not in gone: M.cube(p(0, y, .3), (19, 2.6, .35), 'plank0', R)
        for s in (-1, 1): [M.cube(p(0, s * 6.3, zz), (19, .35, 2.4), 'plank0', R) for zz in ((1.9, 5.2) if M.q < 2 else (3.5,))]; M.cube(p(s * 9.3, 0, 3.4), (.7, 12.4, 6.2), 'plank1', R)
    box((-9, 3), 12, gone=(2,)); box((13, 6), -30, 88, 6.4); box((-8, 3.4), 20, 0, 6.8) if M.q < 2 else None; [M.cube((x, y, .4), (17, 2.6, .35), 'plank0', rot(a), bend=.15) for x, y, a in M.strew(6, 26, 14, (4, -8), mid=.5)]; M.page('news3', 15, 20, (20, -10), 40, 1.9, curl=2); M.straws(20, (0, -6), 20, 12); M.hbox(-20, 20, -5, 14, 0, 12)


def suitcase_a(M):
    """evacuation road: a case dropped, burst open; the lid thrown back, a dress and a coat trail out, one child's shoe, letters"""
    r = M.r; R = rot(24); c = np.array((0, 0, 0)); p = lambda *q: c + R @ np.array(q, float)
    for z, T in ((0, R),): M.cube(p(0, 0, .5), (26, 17, .8), 'leather', R); [M.cube(p(0, s * 8.3, 2.9), (26, .7, 5), 'leather', R) for s in (-1, 1)]; [M.cube(p(s * 12.8, 0, 2.9), (.7, 16, 5), 'leather', R) for s in (-1, 1)]
    Q = R @ rot(0, 0, 118); o = p(0, 8.4, 5.2); M.cube(o + Q @ np.array((0, 8.3, .3)), (26, 16.8, .7), 'leather', Q); [M.cube(o + Q @ np.array((s * 12.8, 8.3, -1.5)), (.7, 16.4, 3), 'leather', Q) for s in (-1, 1)]; M.cube(o + Q @ np.array((0, 16.5, -1.5)), (26, .7, 3), 'leather', Q)
    M.cloth('linen', 24, 15, (1, 0), 24, 3.0, z=2.6); M.cloth('dress', 30, 17, (-9, -14), 62, 2.4); M.cloth('knit', 18, 15, (13, -13), 10, 2.6); M.cloth('coat', 34, 21, (26, 4), -35, 3.0); M.shoe((-22, -4), 130, k=.62); M.shoe((21, -20), 15, side=True, k=.95); M.page('letter', 10, 8, (-18, 8), 70, .8); M.page('photo', 5, 3.6, (4, -23), 20, .3, n=((2, 2), (1, 1), (1, 1))[M.q]); M.pillow(27, 5, 16, 9, 1.5, -35); M.hbox(-13, 13, -10, 10, 0, 6)


def suitcase_b(M):
    """a case and a bundle set down at a kerb and left: one stands, one lies open on its face, a blanket roll in string"""
    R = rot(-14, 0, 3); M.cube((-14, 4, 9.2), (25, 7.4, 18), 'leather', R, bend=.12); M.cube((-14, .2, 9.2), (3.4, .5, 1.2), 'tin', R) if M.q < 2 else None; [M.cube(np.array((-14, 4, 9.2)) + R @ np.array((s * 7.5, 0, 0)), (1.5, 7.8, 18.4), 'coat', R) for s in (-1, 1)] if M.q < 2 else None; [M.cable([np.array((-14, 4, 0)) + R @ np.array(q, float) for q in ((-3, 0, 18), (-2.2, 0, 20.2), (2.2, 0, 20.2), (3, 0, 18))], .45, 'leather')]
    n = 12; [M.case((8, 5), 6, 5.0, 26, 0, True, 'plaid', True)]; [M.cable([(x, 5 + 5.2 * math.cos(a), 5 + 5.2 * math.sin(a)) for a in np.linspace(0, 6.283, 13)], .3, 'sack') for x in (13, 27)] if M.q == 0 else None
    M.cloth('field', 26, 19, (-4, -12), 20, 2.2); M.page('news1', 16, 21, (18, -13), 75, 1.8, curl=2); M.shoe((-26, -8), 60); M.pillow(-13, 4, 1, 1) if 0 else None; M.hbox(-27, -1, -1, 9, 0, 18); M.hbox(8, 34, 0, 10, 0, 10)


def clothes_a(M):
    """what fell from an overfull cart: a trail of linen, a boot, a broken pot, a doll's blanket"""
    M.cloth('linen', 32, 22, (-24, 3), 15, 2.6); M.cloth('plaid', 28, 20, (4, -6), -30, 3.2); M.cloth('knit', 13, 10, (24, 6), 40, 1.8); M.shoe((12, 9), 200); M.shoe((36, -4), 80, side=True); r = M.r; [M.plate((x, y, .5), 'plaster', r.uniform(2, 5), .35, rot(a, r.uniform(-25, 25)), 5) for x, y, a in M.strew(8, 7, 6, (30, -12), mid=.5)]; M.page('letter', 10, 8, (-4, 12), 30, .9); M.pillow(-22, 5, 22, 10, 1.7, 15); M.pillow(8, -9, 14, 8, 1.4); M.hbox(-38, 38, -16, 14, -.3, 2)


def ash_a(M):
    """the stove is emptied by the back door every morning: grey ash, clinker, a nail, burnt paper"""
    hf = M.heap('ash', 21, 15, 4.6, (0, 13), wall=0, seed=11); r = M.r; [M.lump((x, y, float(hf(x, y))), r.uniform(.9, 2.6, 3), 'coal' if i % 3 else 'rubble') for i, (x, y, a) in enumerate(M.strew(34, 22, 16, (0, 13), mid=.35, y0=1))]; M.can((15, 20), 30, 'tin', True, .6, z=.3); M.page('news3', 8, 7, (-14, 24), 30, 1.2, part=(.2, .4, .3, .3)); M.pillow(-12, 5, 15, 7, 1.3); M.hbox(-20, 20, 1, 27, -.5, 4)


def ash_b(M):
    """an ash pail tipped over, two heaps of different days, the older one under snow"""
    hf = M.heap('ash', 15, 12, 3.4, (-10, 0), seed=12); M.heap('ash', 17, 11, 4.4, (14, 3), seed=13); r = M.r; [M.lump((x, y, float(hf(x, y))), r.uniform(.8, 2.4, 3), 'coal') for x, y, a in M.strew(24, 16, 12, (-10, 0), mid=.35)]; M.pillow(15, 4, 24, 14, 1.9, 8); q = rot(30) @ rot(0, 84); n = (12, 8, 6)[M.q]; t = np.linspace(0, 6.283, n + 1)
    G = np.array([[(R_ * math.cos(a), R_ * math.sin(a), z) for a in t] for z, R_ in ((0, 4.4), (11.5, 5.9))]) @ q.T + (-27, -8, 5.0); M.quads(G, np.stack(np.broadcast_arrays(np.linspace(0, 1, n + 1)[None], np.array((.95, .05))[:, None]), -1), 'tin', 60); M.hbox(-30, 28, -11, 13, -.5, 4)


def coal_a(M):
    """spilt under the coal flap: dust against the wall, lumps that rolled off"""
    hf = M.heap('coal', 24, 14, 5.0, (0, 9), wall=0, seed=21); r = M.r; [M.lump((x, y, float(hf(x, y))), r.uniform(1.4, 4.6, 3), 'coal') for x, y, a in M.strew(58, 32, 20, (0, 11), mid=.4, far=.12, y0=1.5)]; M.pillow(15, 4, 16, 8, 1.4); M.hbox(-24, 24, 0, 22, -.5, 5)


def coal_b(M):
    """a sack that tore on the way in"""
    M.cloth('sack', 26, 15, (-10, 3), 20, 3.4); hf = M.heap('coal', 16, 13, 4.2, (9, 0), seed=22); r = M.r; [M.lump((x, y, float(hf(x, y))), r.uniform(1.4, 4.4, 3), 'coal') for x, y, a in M.strew(48, 27, 20, (10, 0), mid=.4, far=.12)]; M.hbox(-22, 25, -13, 13, -.5, 4)


def tiles_a(M):
    """under a damaged eave: whole tiles on edge against the wall, broken ones before them, red crumbs"""
    r = M.r; [M.pan((x, 4.4 + .9 * i, 0), 88 + r.uniform(-9, 9), 1.0, 5.2, (0, 0), broken=b) if 0 else M.pan((x, y), a, 1.0, .1 * i, (r.uniform(-9, 9), r.uniform(-14, 14)), broken=b) for i, (x, y, a, b) in enumerate(((-16, 6, 80, 0), (-7, 9, 30, .3), (4, 6, 100, .45), (12, 12, -20, 0), (22, 7, 60, .5), (-24, 13, 10, .55), (0, 18, 140, .35), (15, 22, 75, .6), (-12, 19, -50, .5)))]
    for x, y, a in M.strew(30, 34, 18, (0, 11), mid=.4, far=.2, y0=1.5): M.plate((x, y, .5), 'tile', r.uniform(1.6, 5), .6, rot(a, r.uniform(-20, 20)), 5)
    [M.lump((x, y, 0), r.uniform(.6, 1.5, 3), 'tile') for x, y, a in M.strew(26, 36, 20, (0, 12), mid=0, y0=1)]; M.pillow(-14, 2.5, 24, 7, 1.5); M.hbox(-32, 32, 1, 27, -.5, 3)


def tiles_b(M):
    """tiles that slid from a roof into the open: they lie as they broke, half in the snow, a batten between them"""
    r = M.r; [M.pan((x, y), a, 1.0, z, (p, q), broken=b) for x, y, a, z, p, q, b in ((-12, 2, 20, .2, 8, 10, 0), (2, -6, 75, .1, -12, 5, .4), (13, 5, 130, .4, 10, -16, .3), (-3, 12, 200, .1, 4, 8, .55), (23, -9, 300, .2, -8, 12, .5), (-22, -9, 260, 0, 6, -10, .6))]; [M.plate((x, y, .5), 'tile', r.uniform(1.6, 5), .6, rot(a, r.uniform(-22, 22)), 5) for x, y, a in M.strew(24, 30, 20, mid=.4, far=.2)]; M.cube((4, 3, 1.3), (44, 2.2, 1.6), 'plank1', rot(33, 1.2), bend=.2); M.pillow(-16, 5, 19, 10, 1.7, 20); M.pillow(15, -3, 16, 9, 1.4, 70); M.hbox(-28, 28, -16, 16, -.5, 2.5)


def tiles_c(M):
    """slates: thin, sharp, stacked where they came down"""
    r = M.r; [M.cube((x, y, z), (12.5, 7.5, .4), 'slate', rot(a, p, q), bend=.35) for x, y, z, a, p, q in ((-8, 0, .5, 10, 2, 3), (-5, 4, 1.2, 40, 5, -4), (7, -5, .5, 95, -3, 5), (15, 6, .9, 140, 6, 6), (-18, 7, .5, 70, 2, -5))]; [M.plate((x, y, .4), 'slate', r.uniform(1.8, 6.5), .3, rot(a, r.uniform(-14, 14)), 5) for x, y, a in M.strew(36, 32, 20, mid=.4, far=.25)]; M.pillow(8, 8, 18, 9, 1.5); M.hbox(-28, 28, -16, 16, -.5, 2)


def bricks_a(M):
    """a corner of a wall came down: bricks whole and half, mortar crumbs, dust"""
    r = M.r; hf = M.heap('rubble', 24, 17, 3.6, (0, 0), seed=31); [M.cube((x, y, float(hf(x, y)) + r.uniform(1.0, 2.2)), (9.4 * (1 if r.random() < .55 else r.uniform(.4, .7)), 4.5, 2.6), 'brick', rot(a, r.uniform(-26, 26), r.uniform(-30, 30)), bend=.28) for x, y, a in M.strew(26, 25, 18, mid=.75, far=.35)]; [M.lump((x, y, float(hf(x, y))), r.uniform(1.0, 3.6, 3), 'brick' if i % 3 else 'plaster') for i, (x, y, a) in enumerate(M.strew(40, 34, 24, mid=.35, far=0))]; M.pillow(-9, 5, 21, 12, 1.8, 30) if 0 else None; M.hbox(-24, 24, -16, 16, 0, 5)


def bricks_b(M):
    """fallen render and brick at the foot of a wall"""
    r = M.r; hf = M.heap('rubble', 28, 11, 3.2, (0, 7), wall=0, seed=32); [M.plate((x, y, float(hf(x, y)) + .8), 'plaster', r.uniform(3.5, 9.5), .8, rot(a, r.uniform(-24, 24), r.uniform(-10, 10)), 6) for x, y, a in M.strew(15, 27, 12, (0, 8), mid=.7, far=.4, y0=3)]; [M.cube((x, y, float(hf(x, y)) + 1.2), (9.4 * r.uniform(.45, 1), 4.5, 2.6), 'brick', rot(a, r.uniform(-20, 20), r.uniform(-20, 20)), bend=.28) for x, y, a in M.strew(11, 26, 11, (0, 9), mid=.7, far=.3, y0=4)]; [M.lump((x, y, 0), r.uniform(.9, 3, 3), 'plaster' if i % 2 else 'brick') for i, (x, y, a) in enumerate(M.strew(34, 36, 16, (0, 10), mid=.35, y0=1.5))]; M.pillow(-14, 2, 20, 6, 1.5); M.hbox(-28, 28, 0, 18, 0, 4)


def bricks_c(M):
    """burnt timber and laths out of a roof, brick between"""
    r = M.r; [M.cube((x, y, z), (l, w, h), 'plank2', rot(a, p, q), bend=.35) for x, y, z, l, w, h, a, p, q in ((-4, 0, 2.6, 58, 5.4, 4.8, 14, 2, 0), (6, 9, 2.0, 40, 4.4, 4, -24, -2, 0), (14, -10, 4.6, 34, 4.4, 4, 70, 6, 0))]; [M.cube((x, y, 1 + r.random() * 2), (r.uniform(14, 30), 1.9, .9), 'plank2', rot(a, r.uniform(-5, 8)), bend=.15) for x, y, a in M.strew(12, 27, 18, mid=.5, far=.2)]; [M.cube((x, y, 1.4), (9.4 * r.uniform(.45, 1), 4.5, 2.6), 'brick', rot(a, r.uniform(-20, 20), r.uniform(-24, 24)), bend=.28) for x, y, a in M.strew(10, 28, 19, mid=.6, far=.3)]; [M.lump((x, y, 0), r.uniform(.9, 2.6, 3), 'coal' if i % 2 else 'brick') for i, (x, y, a) in enumerate(M.strew(28, 34, 24, mid=.3))]; M.pillow(-12, 6, 24, 11, 1.7, 14); M.hbox(-32, 26, -14, 16, 0, 6)


def glass_a(M):
    """under a broken window: long splinters near the wall, crumbs farther out, a piece of the frame"""
    r = M.r; [M.plate((x, y, .25 + .5 * r.random()), 'pane', r.uniform(1.2, 6.5) * (1.3 - y / 36), .15, rot(a, r.uniform(-12, 12), r.uniform(-9, 9)), int(r.integers(3, 6)), i < 12) for i, (x, y, a) in enumerate(M.strew(60, 25, 17, (0, 8), mid=.4, far=.12, y0=1.5))]; M.cube((-6, 9, 1.0), (30, 1.8, 1.8), 'plank0', rot(16, 1.0), bend=.1); M.cube((8, 13, .9), (16, 1.6, 1.6), 'plank0', rot(-62, 1.0), bend=.1); [M.plate((3.5, 2.0 + .4 * k, 4.5), 'pane', 9, .15, rot(3 * k, 0, 78), 4) for k in range(2)] if M.q < 2 else None; M.hbox(-24, 24, 0, 22, -.5, 1.5)


def glass_b(M):
    r = M.r; [M.plate((x, y, .2 + .3 * r.random()), 'pane', r.uniform(1, 4.6), .15, rot(a, r.uniform(-9, 9), r.uniform(-9, 9)), int(r.integers(3, 6)), i < 6) for i, (x, y, a) in enumerate(M.strew(54, 30, 20, mid=.4, far=.12))]; [M.plate((x, y, .5), 'plaster', r.uniform(1.5, 4), .5, rot(a, r.uniform(-20, 20)), 5) for x, y, a in M.strew(8, 26, 18, mid=.5)]; M.hbox(-26, 26, -17, 17, -.5, 1)


def packing_a(M):
    """a machine gun was fed here: a deal case with its lid off, card packets torn open, a tin liner, spent cases"""
    r = M.r; R = rot(12); c = np.array((-6, 0, 0)); p = lambda *q: c + R @ np.array(q, float); M.cube(p(0, 0, .5), (20, 12, .8), 'plank0', R); [M.cube(p(0, s * 5.7, 4.6), (20, .8, 8.4), 'crate', R, uv='yY') for s in (-1, 1)]; [M.cube(p(s * 9.8, 0, 4.6), (.8, 12, 8.4), 'plank0', R) for s in (-1, 1)]; [M.cube(p(s * 10.7, 0, 5.4), (1.0, 8, 1.8), 'plank2', R) for s in (-1, 1)] if M.q < 2 else None; M.cube((17, -7, 1.2), (20.5, 12.5, .9), 'crate', rot(-38, 3), uv='Z')
    [M.cube(p(-6 + 4 * i, (-2.4, 2.4)[j], 2.6 + r.random()), (3.6, 4.4, 3), 'ration', R, bend=.15) for i in range(4) for j in range(2) if M.q < 2 and (i, j) != (3, 1)]; [M.page('ration', 6, 5, (x, y), a, 1.2, n=((2, 2), (1, 1), (1, 1))[M.q]) for x, y, a in M.strew(7, 24, 16, (4, -6), mid=.6, far=.3)]; [M.case((x, y), a, .27, 2.0, .05) for x, y, a in M.strew(44, 18, 12, (9, 12), mid=.35)]; M.hbox(-17, 5, -8, 8, 0, 9)


def packing_b(M):
    """fibre tubes of tank rounds and the lattice they came in"""
    r = M.r
    for i, (x, y, z, a, p) in enumerate(((-6, 0, 0, 8, 0), (-4, 6.4, 0, 12, 0), (3, 13, 0, -28, 0), (10, -8, 0, 64, 0), (-5, 3.2, 5.0, 5, 0))): M.case((x - 14, y), a, 3.0, 30, z, True, 'coat', True); M.case((x - 14 + 24 * math.cos(math.radians(a)), y + 24 * math.sin(math.radians(a))), a, 3.12, 2.2, z - .12, True, 'cardp', False) if M.q < 2 else None
    [M.cube((x, y, z), (38, 3.2, 1.2), 'plank0', rot(a, p), bend=.15) for x, y, z, a, p in ((8, 24, .8, 6, 0), (14, 28, 1.6, 60, 2.4), (-16, -9, .7, 14, 0), (24, 9, 1.0, 100, 1))]; M.cube((-12, 25, 1.6), (12, 7, 3), 'crate', rot(40), bend=.1); M.pillow(15, 26, 16, 7, 1.3, 10); M.hbox(-22, 20, -4, 12, 0, 8)


def packing_c(M):
    """steel boxes, one open and empty, a belt end, links"""
    r = M.r
    def tin(at, yaw, roll=0.0, open_=False):
        R = rot(yaw, 0, roll); c = np.array((at[0], at[1], 3.6 if not roll else 2.1)); M.cube(c, (11, 4.0, 7.0), 'olive', R, skip='Z' if open_ else ''); M.cube(c + R @ np.array((0, 0, 3.7)), (11.5, 4.5, .7), 'olive', R) if not open_ else M.cube(c + R @ np.array((-7.6, 0, 4.5)), (.6, 4.4, 10.6), 'olive', R @ rot(0, -24))
        if M.q < 2: M.cable([c + R @ np.array(q, float) for q in ((-2.4, 0, 4), (-2.2, 0, 5.1), (2.2, 0, 5.1), (2.4, 0, 4))], .28, 'olive') if not open_ else M.cube(c + R @ np.array((0, 0, -2.6)), (10.4, 3.6, .4), 'coal', R)
    tin((-10, 4), 10); tin((3, 0), 48, open_=True); tin((-4, -11), -30, 90); tin((-10.5, 9), 13); [M.case((x, y), a, .27, 2.0, .05) for x, y, a in M.strew(52, 20, 14, (8, 9), mid=.35)]; [M.case((18 + 1.05 * i, -8 + 2.2 * math.sin(i * .42)), 90 + 40 * math.cos(i * .42), .27, 2.3, .1) for i in range(22 if M.q == 0 else 8 if M.q == 1 else 0)]; M.hbox(-17, 10, -14, 12, 0, 7)


def cases_a(M):
    """rifle and machine gun brass melted into the snow at a loophole"""
    [M.case((x, y), a, .27, 2.0, M.r.uniform(-.15, .2)) for x, y, a in M.strew(90, 26, 17, (0, 8), mid=.3, far=.1, y0=1)]; M.page('ration', 6, 5, (-14, 18), 30, 1.0, n=((2, 2), (1, 1), (1, 1))[M.q]); M.page('ration', 6, 5, (12, 4), 80, 1.4, n=((2, 2), (1, 1), (1, 1))[M.q]); [M.case((x, y), a, .17, 1.2, .05, ch='butt', cap=False) for x, y, a in M.strew(6, 20, 9, (0, 14), mid=0)]; M.hbox(-22, 22, 0, 24, -.4, 1)


def cases_b(M):
    """a tank stood here and fired: four big cases, soot in their mouths"""
    [M.case((x, y), a, 2.25, 24, z, l) for x, y, a, z, l in ((-22, -3.4, 6, 0, True), (-21, 2.8, 2, 0, True), (-19, .2, 5, 4.0, True), (4, -13, -24, 0, True), (20, 9, 0, 0, False))]; M.cube((-8, -17, .7), (26, 3, 1.2), 'plank0', rot(12, .5), bend=.15); M.cloth('sack', 14, 9, (4, 16), 40, 1.6); M.pillow(-14, -9, 17, 6, 1.2, 14); M.hbox(-22, 4, -8, 6, 0, 8); M.hbox(17.5, 22.5, 6.5, 11.5, 0, 24)


def rations_a(M):
    """a squad ate here: open tins with their lids up, cartons, wrappers, a spoon, a spirit stove"""
    r = M.r; M.carton((-12, 5), (12, 9, 6), 16, face='ration', crush=1.0); [M.can((x, y), a, c, l, 0, z=0) for x, y, a, c, l in ((2, 2, 20, 'label', False), (7, -5, 200, 'tin', False), (15, 6, 60, 'label', True), (-3, -10, 100, 'tin', True))]; [M.page('ration' if i % 2 else 'cig', 5.5, 4.5, (x, y), a, 1.0, n=((2, 2), (1, 1), (1, 1))[M.q]) for i, (x, y, a) in enumerate(M.strew(9, 24, 16, mid=.6, far=.3))]; [M.cube((20 + 1.6 * math.cos(a), -8 + 1.6 * math.sin(a), 1.2), (.4, 2.2, 2.4), 'tin', rot(math.degrees(a))) for a in np.arange(3) * 2.094] if M.q < 2 else None; M.cube((8, 11, .25), (6.5, .9, .15), 'tin', rot(70), bend=.05) if M.q == 0 else None; [M.case((x, y), a, .17, 1.2, .05, ch='butt', cap=False) for x, y, a in M.strew(9, 18, 12, mid=0)]; M.hbox(-18, 18, -10, 10, 0, 5)


def rations_b(M):
    M.page('ration', 14, 11, (0, 3), 15, 1.6); M.page('cardp', 17, 13, (17, -7), -40, 1.4); [M.can((x, y), a, c, l, k) for x, y, a, c, l, k in ((-13, -4, 60, 'tin', True, .5), (-8, 11, 130, 'label', True, .2), (6, 14, 0, 'label', False, 0))]; M.ball('news2', (-20, 6, 0), 2.3); M.bottle((20, 9), 100, 'glassb'); M.pillow(-10, -2, 15, 8, 1.4, 60); M.hbox(-22, 26, -13, 16, -.3, 2)


def cans_a(M):
    """jerry cans where a hull was fuelled: two stand, one lies, a funnel, a rag black with oil"""
    def jerry(at, yaw, lie=False):
        R = rot(yaw, 0, 90 if lie else 0); c = np.array((at[0], at[1], 3.4 if lie else 9.2)); p = lambda *q: c + R @ np.array(q, float); b = 1.2; o = [(-6.6, -9 + b), (-6.6 + b, -9), (6.6 - b, -9), (6.6, -9 + b), (6.6, 6.2), (4.6, 8.6), (-5.4, 8.6), (-6.6, 7.4)]; n = len(o); A = np.array([p(x, -3.2, z) for x, z in o]); B = np.array([p(x, 3.2, z) for x, z in o]); U = lambda i: M.uv('olive', .5 + o[i][0] / 15, .5 - o[i][1] / 20); K = np.array([U(i) for i in range(n)])
        for i in range(1, n - 1): M.add(np.array([A[[0, i, i + 1]], B[[0, i + 1, i]]]), np.array([K[[0, i, i + 1]], K[[0, i + 1, i]]]), 'lit')
        for i in range(n): j = (i + 1) % n; M.add(np.array([[A[j], A[i], B[i]], [A[j], B[i], B[j]]]), np.array([[K[j], K[i], K[i] + .02], [K[j], K[i] + .02, K[j] + .02]]), 'lit')
        if M.q < 2: [M.cube(p(0, s * 3.35, -.6), (11 if a else 9, .5, .9), 'olive', R @ rot(0, a)) for s in (-1, 1) for a in (48, -48)]; [M.cube(p(-.6, y, 10.2), (8, .55, .8), 'olive', R) for y in (-1.6, 0, 1.6)]; M.cube(p(5.2, 0, 9.4), (3, 2, 2), 'olive', R @ rot(0, -40))
    jerry((-10, 3), 8); jerry((-9, 11), 14); jerry((9, 0), 40, True); M.cloth('coat', 13, 10, (7, 14), 30, 1.8); t = np.linspace(0, 6.283, (13, 9, 6)[M.q]); G = np.array([[(R_ * math.cos(a), R_ * math.sin(a), z) for a in t] for z, R_ in ((0, 3.6), (3.4, .8), (6.5, .6))]) + (22, 9, 0); M.quads(G, np.stack(np.broadcast_arrays(np.linspace(0, 1, len(t))[None], np.array((.9, .4, .1))[:, None]), -1), 'tin', 40); M.hbox(-17, -3, 0, 15, 0, 18); M.hbox(0, 18, -6, 6, 0, 7)


def bags_a(M):
    """torn sandbags: empty skins and the sand that ran out, frozen"""
    hf = M.heap('rubble', 1, 1, .1, (0, 0)) if 0 else M.heap('saw', 24, 15, 4.0, (2, 0), seed=41); M.cloth('sack', 24, 13, (-9, 5), 25, 2.0, z=lambda x, y: hf(x, y) * .9); M.cloth('sack', 22, 12, (13, -6), -20, 2.2, z=lambda x, y: hf(x, y) * .9); M.cloth('sack', 20, 12, (-18, -11), 70, 1.6); M.pillow(9, 7, 20, 10, 1.7); M.hbox(-24, 26, -14, 14, 0, 4)


def tyre_a(M):
    """what a burst lorry tyre leaves: strips of tread, wire, a bead ring"""
    r = M.r; n = (10, 6, 3)[M.q]
    for x, y, a, ln, bend, w in ((-10, 2, 20, 34, .055, 7), (14, -6, 140, 22, -.07, 6), (6, 13, 80, 15, .10, 5)):
        t = np.linspace(-.5, .5, n + 1) * ln; f = r.uniform(0, 6); G = np.array([[(s, bend * s * s * .22 + e * w / 2 * (1 - .35 * abs(2 * s / ln) ** 6), .6 + 2.6 * abs(math.sin(s * .16 + f)) + .5 * (e == 0)) for e in (-1, 0, 1)] for s in t]) @ rot(a).T + (x, y, 0); M.quads(G, np.stack(np.broadcast_arrays(np.linspace(.05, .9, n + 1)[:, None], np.array((.05, .5, .95))[None]), -1), 'tread', 60, flip=True)
    [M.plate((x, y, .5), 'tread', r.uniform(1.4, 4), .7, rot(a, r.uniform(-20, 20)), 5) for x, y, a in M.strew(9, 28, 18, mid=.4)]; M.cable([(-20 + 3.2 * i, -12 + 3 * math.sin(i * .8), .5 + .8 * abs(math.sin(i * 1.3))) for i in range(11)], .16, 'coal') if M.q < 2 else None; M.pillow(-12, 4, 16, 7, 1.3, 20); M.hbox(-28, 26, -14, 17, -.3, 2.5)


def cable_a(M):
    """field telephone wire: a coil thrown down and its cut end"""
    P = [(15 * math.cos(a) * (.55 + .035 * a) * .8, 12 * math.sin(a) * (.55 + .035 * a), .5 + .10 * a + .5 * math.sin(a * 3.1)) for a in np.linspace(0, 6.283 * 2.6, 47 if M.q == 0 else 31)]; e = P[-1]; P += [(e[0] + 4.0 * i, e[1] + 3 * math.sin(i * .9) - i, .45) for i in range(1, 9)]; M.cable(P, .34); M.cube((-20, 9, .9), (9, 1.7, 1.7), 'plank2', rot(34)); M.hbox(-14, 14, -12, 12, -.3, 2)


def straw_a(M):
    """under the loft door: trodden straw and a slab off a bale"""
    hf = M.heap('straw', 26, 18, 2.6, seed=51); M.straws(110, (0, 0), 38, 26, hf); M.cube((8, 3, 4), (20, 15, 5), 'straw', rot(24, 4), bend=.8); M.hbox(-26, 26, -18, 18, -.5, 3)


def straw_b(M):
    hf = M.heap('straw', 30, 11, 3.0, (0, 6), wall=0, seed=52); M.straws(90, (0, 9), 36, 18, hf, y0=3); M.cable([(-22 + 4 * i, 14 + 3 * math.sin(i), .7) for i in range(9)], .2, 'sack') if M.q == 0 else None; M.pillow(14, 2, 24, 6, 1.4); M.hbox(-30, 30, 0, 16, -.5, 3)


def saw_a(M):
    """sawdust and offcuts beside a saw bench"""
    r = M.r; hf = M.heap('saw', 25, 18, 6.0, seed=61); [M.cube((x, y, float(hf(x, y)) + .9), (r.uniform(4, 13), r.uniform(3, 5), 1.6), 'plank0', rot(a, r.uniform(-14, 14), r.uniform(-14, 14)), bend=.1) for x, y, a in M.strew(17, 32, 23, mid=.55, far=.2)]; M.pillow(-14, 8, 15, 9, 1.3, 30); M.hbox(-24, 24, -17, 17, -.5, 6)


def salt_a(M):
    """potash salt under a chute: caked, pinkish grey, lumps rolled away"""
    r = M.r; hf = M.heap('saltd', 27, 19, 7.0, seed=71); [M.lump((x, y, float(hf(x, y))), r.uniform(1.2, 4.6, 3), 'saltd') for x, y, a in M.strew(48, 37, 27, mid=.4, far=.1)]; M.hbox(-27, 27, -18, 18, -.5, 7)


def salt_b(M):
    """a sack of road salt torn open at the kerb"""
    r = M.r; M.cloth('sack', 25, 15, (-10, 4), 12, 3.6); hf = M.heap('saltd', 18, 12, 3.4, (9, 0), seed=72); [M.lump((x, y, float(hf(x, y))), r.uniform(.8, 2.4, 3), 'saltd') for x, y, a in M.strew(30, 28, 17, (9, 0), mid=.35)]; M.hbox(-22, 26, -12, 12, -.5, 4)


W, O = 'wall', 'open'
MODELS = {k: (globals()[k], w, s) for k, w, s in (('news_wall_a', W, 'paper'), ('news_wall_b', W, 'paper'), ('news_wall_c', W, 'paper'), ('sheets_a', O, 'paper'), ('sheets_b', O, 'paper'), ('bench_a', O, 'paper'), ('bottles_a', W, 'glass'), ('bottles_b', O, 'wood'), ('cartons_a', W, 'cardboard'), ('cartons_b', O, 'cardboard'),
    ('crate_a', O, 'wood'), ('crate_b', O, 'wood'), ('crate_c', O, 'wood'), ('suitcase_a', O, 'carpet'), ('suitcase_b', O, 'carpet'), ('clothes_a', O, 'carpet'), ('ash_a', W, 'dirt'), ('ash_b', O, 'dirt'), ('coal_a', W, 'gravel'), ('coal_b', O, 'gravel'), ('tiles_a', W, 'brick'), ('tiles_b', O, 'brick'), ('tiles_c', O, 'brick'),
    ('bricks_a', O, 'brick'), ('bricks_b', W, 'brick'), ('bricks_c', O, 'wood'), ('glass_a', W, 'glass'), ('glass_b', O, 'glass'), ('packing_a', O, 'wood'), ('packing_b', O, 'wood'), ('packing_c', O, 'metal'), ('cases_a', W, 'metal'), ('cases_b', O, 'metal'), ('rations_a', O, 'cardboard'), ('rations_b', O, 'cardboard'),
    ('cans_a', O, 'metal'), ('bags_a', O, 'sand'), ('tyre_a', O, 'rubber'), ('cable_a', O, 'rubber'), ('straw_a', O, 'dirt'), ('straw_b', W, 'dirt'), ('saw_a', O, 'dirt'), ('salt_a', O, 'gravel'), ('salt_b', O, 'gravel'))}


def mesh(name, q):
    if not CH: CH.update({k: tuple(v) for k, v in json.load(open(OUT + '/charts.json')).items()})
    L.CH = dict(CH, snow=('snow', 0, 0, N, N)); M = L(q, sum(map(ord, name))); MODELS[name][0](M); return M


# ================================================================ the marks: two sheets for csgo_static_overlay
GROUND = {'oil_a': (0, 0, 512, 512, 62, 62), 'oil_b': (512, 0, 512, 512, 74, 74), 'ice_leaf': (1024, 0, 512, 512, 76, 60), 'ice_b': (1536, 0, 512, 512, 92, 70), 'burst': (0, 512, 512, 512, 104, 104), 'coal': (512, 512, 512, 512, 110, 90), 'ash': (1024, 512, 512, 512, 100, 80), 'brick': (1536, 512, 512, 512, 124, 100),
    'trod_a': (0, 1024, 512, 512, 100, 80), 'trod_b': (512, 1024, 512, 512, 124, 90), 'grit': (1024, 1024, 512, 512, 96, 84), 'chaff': (1536, 1024, 512, 512, 110, 90), 'swept': (0, 1536, 1024, 256, 136, 34), 'sled': (1024, 1536, 1024, 256, 124, 31), 'paws': (0, 1792, 1024, 128, 120, 15), 'pram': (0, 1920, 1024, 128, 144, 18),
    'yellow': (1024, 1792, 128, 128, 17, 17), 'birds': (1024, 1920, 128, 128, 20, 20), 'arrow': (1152, 1792, 128, 256, 30, 60), 'hazard': (1280, 1792, 768, 64, 144, 12), **{'no%d' % k: (1216 + 64 * k, 1856, 64, 96, 20, 30) for k in range(1, 9)}, 'salt': (1792, 1856, 256, 192, 96, 72), 'keep': (1280, 1952, 512, 96, 110, 20.6)}
WALL = {'soot_a': (0, 0, 512, 512, 84, 100), 'soot_b': (512, 0, 512, 512, 100, 118), 'splin': (1024, 0, 512, 512, 100, 100), 'hits_a': (1536, 0, 256, 256, 40, 40), 'hits_b': (1792, 0, 256, 256, 44, 44), 'hits_c': (1536, 256, 256, 256, 34, 34), 'child': (1792, 256, 256, 256, 34, 34),
    'water_a': (0, 512, 160, 640, 22, 104), 'water_b': (160, 512, 160, 640, 26, 88), 'rust_a': (320, 512, 96, 384, 9, 36), 'rust_b': (416, 512, 96, 384, 12, 44), 'bill_a': (512, 512, 320, 448, 24, 33.6), 'bill_b': (832, 512, 320, 448, 24, 33.6), 'bill_c': (1152, 512, 320, 448, 24, 33.6), 'bill_d': (1472, 512, 320, 448, 24, 33.6), 'bill_e': (1792, 512, 256, 448, 19, 33.2),
    'salt_a': (512, 960, 640, 192, 112, 32), 'salt_b': (1152, 960, 640, 192, 128, 38), 'hydrant': (1792, 960, 128, 160, 10, 12.5), 'snowfall': (1920, 960, 128, 160, 15, 18.75), 'checked': (320, 896, 192, 256, 21, 28),
    'shelter_r': (0, 1152, 512, 128, 72, 18), 'shelter_l': (512, 1152, 512, 128, 72, 18), 'smoke': (1024, 1152, 512, 128, 64, 16), 'gate': (1536, 1152, 512, 128, 64, 16), 'ruin': (0, 1280, 512, 128, 72, 18), 'mines': (512, 1280, 512, 128, 60, 15), 'staff': (1024, 1280, 512, 128, 64, 16), 'ammo': (1536, 1280, 512, 128, 64, 16),
    'stay': (0, 1408, 512, 192, 110, 41), 'noshot': (512, 1408, 512, 192, 96, 36), 'love': (1024, 1408, 512, 192, 48, 18), 'club': (1536, 1408, 512, 192, 84, 31.5), **{'nr%d' % (k + 1): (80 * (k % 12), 1600 + 64 * (k // 12), 80, 64, 8.4, 6.7) for k in range(24)}, 'food': (960, 1600, 512, 128, 60, 15), 'shop': (1472, 1600, 512, 128, 60, 15), 'moss_a': (0, 1728, 1024, 160, 140, 22), 'moss_b': (1024, 1728, 1024, 160, 160, 26), 'grime': (0, 1888, 1024, 160, 120, 19)}
SS = 2                                                           # text and chalk are painted twice as large


def cell_uv(T, k): x, y, w, h, uw, uh = T[k]; e = .75; return (x + e) / N, (y + e) / N, (x + w - e) / N, (y + h - e) / N


def grid(w, h): Y, X = np.mgrid[0:h, 0:w].astype('f4'); return (X + .5) / w * 2 - 1, (Y + .5) / h * 2 - 1


def blot(w, h, seed, soft=.35, wob=.55, cell=90): X, Y = grid(w, h); d = np.hypot(X, Y) + (noise(h, w, cell, seed, 5, .6) - .5) * wob; return step(.92, .92 - soft, d) * step(1.0, .9, np.maximum(np.abs(X), np.abs(Y)))


def ink(w, h, f, k=SS):
    """f(draw, k) paints white on black, k times as large"""
    im = Image.new('L', (w * k, h * k), 0); f(ImageDraw.Draw(im), k); return np.asarray(im.resize((w, h), Image.LANCZOS), 'f4') / 255


def fit(d, t, fn, W, s):
    while d.textlength(t, font(fn, s)) > W: s -= 2
    return font(fn, s)


def worn(a, seed, lo=.12, hi=.34, cell=26): h, w = a.shape; return a * step(lo, hi, noise(h, w, cell, seed, 5, .65))


def paint_ground():
    """name -> colour, alpha, height, roughness"""
    o = {}; sq = lambda c: flat(c, 512, 512); n = lambda c, s, o_=4, g=.5: noise(512, 512, c, s, o_, g); X, Y = grid(512, 512); r = rng(77)
    for k, s in (('oil_a', 401), ('oil_b', 402)):
        a = blot(512, 512, s, .5, .6) * .55; im = ink(512, 512, lambda d, q: [d.ellipse([(x - e) * q, (y - e * .9) * q, (x + e) * q, (y + e * .9) * q], fill=230) for x, y, e in ((256 + np.clip(r.normal(0, 80), -200, 200), 256 + np.clip(r.normal(0, 70), -200, 200), abs(r.normal(0, 11)) + 2) for _ in range(24 if k == 'oil_a' else 40))]); a = np.maximum(a, nd.gaussian_filter(im, 2) * .85) * (.75 + .4 * n(40, s + 5)); film = step(.45, .8, n(80, s + 6)) * .25; c = sq('1a1815'); c = c + film[..., None] * np.stack([.10 + .08 * np.sin(6 * n(120, s + 7) * 3), .09 + .06 * np.sin(6 * n(120, s + 7) * 3 + 2), .12 + .08 * np.sin(6 * n(120, s + 7) * 3 + 4)], -1); o[k] = c, np.clip(a * .82, 0, .76), None, .22
    for k, s in (('ice_leaf', 411), ('ice_b', 412)):
        d = np.hypot(X, Y) * 1.16 + (n(150, s, 4, .5) - .5) * .55; a = step(.86, .80, d); rim = np.exp(-((d - .80) / .03) ** 2); rings = sum(np.exp(-((d - q) / .008) ** 2) for q in (.70, .58, .47)) * step(.35, .6, n(90, s + 2)); cr = np.clip(1 - np.abs(n(130, s + 3, 3) - .5) / .006, 0, 1) + .6 * np.clip(1 - np.abs(n(70, s + 4, 3) - .52) / .006, 0, 1); bub = step(.80, .92, n(10, s + 5, 3, .6)) * step(.5, .7, n(80, s + 6)); w = np.clip(.75 * rim + .4 * rings + .5 * cr + .5 * bub, 0, 1); c = mix(sq('33393c'), sq('5b666c'), n(110, s + 7)); hh = None
        if k == 'ice_leaf':
            L_ = Image.new('RGBA', (1024, 1024), (0, 0, 0, 0)); dr = ImageDraw.Draw(L_)
            for _ in range(46):
                x, y, t, e = r.normal(512, 190), r.normal(512, 190), r.uniform(0, 6.28), r.uniform(26, 46); u, v = np.array((math.cos(t), math.sin(t))), np.array((-math.sin(t), math.cos(t))); P = [tuple(np.array((x, y)) + u * e * (z - .5) * 2 + v * q * e * (.52 * math.sin(math.pi * min(1, z * 1.02)) ** .8 * (1 + .16 * math.sin(z * 34)))) for q, zs in ((1, np.linspace(0, 1, 16)), (-1, np.linspace(1, 0, 16))) for z in zs]; b = rgb(('6a4a2a', '7d5a30', '57402a', '8a6a3a', '4a3826')[int(r.integers(5))]) * r.uniform(.7, 1.05); dr.polygon(P, fill=tuple(int(q * 255) for q in b) + (255,)); m = np.array((x, y)); dr.line([tuple(m - u * e * 1.35), tuple(m + u * e * .9)], fill=(40, 30, 20, 255), width=3); [dr.line([tuple(m + u * e * z), tuple(m + u * e * (z + .32) + v * q * e * .36)], fill=(48, 36, 24, 200), width=2) for z in (-.55, -.2, .15) for q in (-1, 1)]
            q = np.asarray(L_.resize((512, 512), Image.LANCZOS), 'f4') / 255; c = mix(c, q[..., :3] * .8 + c * .2, q[..., 3] * .9)
        c = mix(c, sq('b9c6cc'), w * .8); o[k] = c, np.clip(a * (.80 + .2 * w), 0, 1), w * 1.5, .07 + .35 * w
    t = np.arctan2(Y, X); d = np.hypot(X, Y); q = rng(421); ray = np.zeros((512, 512), 'f4')
    for _ in range(64): a0, w_, l = q.uniform(-math.pi, math.pi), q.uniform(.02, .085), q.uniform(.35, .95); dd = np.abs((t - a0 + math.pi) % (2 * math.pi) - math.pi); ray = np.maximum(ray, np.clip(1 - dd / w_, 0, 1) * step(l, l * .5, d) * step(.05, .16, d))
    a = np.clip(step(.62, .0, d + (n(60, 422) - .5) * .4) * .92 + ray * .62 * (.2 + 1.1 * n(26, 423)), 0, .95); c = mix(sq('1d1b19'), sq('4d443a'), step(.12, .5, d) * n(18, 424)); o['burst'] = c, a, -step(.3, .0, d) * 26 + n(16, 425) * 5 * a, .95
    for k, cs, base, sz, cnt, s, al in (('coal', ('1c1b1d', '2a292b', '121113'), '1a191a', (1.5, 9), 1500, 431, .85), ('ash', ('77736e', '8a857e', '5c5853', '3c3835'), '6d6964', (1.5, 6), 1500, 432, .75), ('brick', ('74473a', '8a5a4b', '9a9388', '5e3a30'), '6d5146', (1.5, 11), 1400, 433, .7), ('grit', ('8d7c66', '6f6254', 'a39580', '544b41'), '7d6f5d', (1.2, 4), 3400, 434, .35)):
        dust = blot(512, 512, s, .85, .5) * al * (.45 + .8 * n(24, s + 1)); im = Image.new('RGBA', (1024, 1024), (0, 0, 0, 0)); dr = ImageDraw.Draw(im); q = rng(s); C = [rgb(z) for z in cs]
        for _ in range(cnt): g_, z = abs(q.normal(0, .40)), q.uniform(0, 6.28); x, y, e = 512 + 512 * g_ * math.cos(z), 512 + 512 * g_ * math.sin(z), q.uniform(*sz); m = int(q.integers(4, 7)); th = np.sort(q.uniform(0, 6.28, m)); P = [(x + e * math.cos(v) * q.uniform(.7, 1.1), y + e * math.sin(v) * q.uniform(.6, 1)) for v in th]; b = C[int(q.integers(len(C)))] * q.uniform(.75, 1.15); dr.polygon([(u + e * .22, v + e * .28) for u, v in P], fill=(16, 15, 15, 120)); dr.polygon(P, fill=tuple(int(min(1, v) * 255) for v in b) + (255,))
        g = np.asarray(im.resize((512, 512), Image.LANCZOS), 'f4') / 255; ga = g[..., 3] * step(1, .94, np.maximum(np.abs(X), np.abs(Y))); c = mix(sq(base) * (.8 + .4 * n(30, s + 2))[..., None], g[..., :3], np.clip(ga * 1.2, 0, 1)); o[k] = c, np.clip(np.maximum(dust, ga), 0, 1), ga * 4, .92
    S_, H_ = MP.straws(512, 512, 456, 900, 0.0, .9, (24, 90), base='000000'); m = step(.10, .22, lum(S_)); a = m * step(.0, .3, .95 - np.hypot(X, Y) + (n(70, 457) - .5) * .9) * step(1, .95, np.maximum(np.abs(X), np.abs(Y))); o['chaff'] = S_ / np.maximum(m, .3)[..., None] * .9, np.maximum(a, blot(512, 512, 458, .8) * .28 * n(20, 459)), H_ * .6, .95
    for k, s, cnt in (('trod_a', 441, 34), ('trod_b', 442, 52)):
        dirt = blot(512, 512, s, .85, .7) * (.34 + .5 * n(46, s + 1, 5, .6)); W_ = np.zeros((512, 512), 'f4'); q = rng(s); pr = ink(96, 192, lambda d, z: (d.rounded_rectangle((26 * z, 12 * z, 70 * z, 112 * z), 21 * z, fill=255), d.rounded_rectangle((30 * z, 126 * z, 66 * z, 178 * z), 16 * z, fill=255), [d.line((24 * z, (22 + 12 * i) * z, 72 * z, (22 + 12 * i) * z), fill=60, width=4 * z) for i in range(13) if not 7 < i < 9]))
        for _ in range(cnt):
            im = Image.fromarray((pr * 255).astype('u1')).resize((30, 60), Image.LANCZOS).rotate(q.uniform(0, 360) if k == 'trod_a' else q.normal(0, 24) + 180 * (q.random() < .5), expand=True, resample=Image.BICUBIC); z = np.asarray(im, 'f4') / 255; x, y = int(np.clip(q.normal(256, 105), 40, 470) - z.shape[1] / 2), int(np.clip(q.normal(256, 100), 40, 470) - z.shape[0] / 2); x, y = max(0, x), max(0, y); v = W_[y:y + z.shape[0], x:x + z.shape[1]]; np.maximum(v, z[:v.shape[0], :v.shape[1]] * q.uniform(.4, 1), out=v)
        c = mix(sq('5d5247'), sq('413a34'), W_); c = c * (.85 + .3 * n(18, s + 3))[..., None]; o[k] = c, np.clip(dirt + W_ * .5 * blot(512, 512, s + 9, .5, .3), 0, .92), -W_ * 5, .55 + .3 * n(50, s + 4)
    def strip(w, h, s): return grid(w, h) + (lambda c, q=0, o_=4: noise(h, w, c, s + q, o_),)
    X1, Y1, n1 = strip(1024, 256, 451); st = noise(256, 1024, 5, 452, 3, .6, 14.0); e = .70 + .20 * (n1(46, 3) - .5) * 2; soft = noise(256, 1024, 6, 453, 4, .55); a = step(e + .10, e - .16, np.abs(Y1)) * (.34 + .30 * soft) * (.8 + .2 * st); bank = np.exp(-((np.abs(Y1) - e - .10) / .09) ** 2) * (.25 + .6 * noise(256, 1024, 16, 454, 3, .6)); o['swept'] = mix(flat('4e4942', 1024, 256) * (.85 + .3 * soft)[..., None], flat('d3d9de', 1024, 256), np.clip(bank, 0, 1)), np.clip(a + bank * .55, 0, 1) * step(1, .90, np.abs(Y1)) * step(1, .70, np.abs(X1) + (n1(40, 7) - .5) * .2), soft * 2 + bank * 5, .75
    def track(w, h, f, s, col='7b8694', deep=8.0, al=.9): m = ink(w, h, f); m = m * (.6 + .5 * noise(h, w, 24, s, 3)); hh = nd.gaussian_filter(m, 1.2); lit = nd.shift(hh, (2, 1.5)) - hh; c = mix(flat(col, w, h), flat('f1f4f6', w, h), np.clip(lit * 2.2, 0, 1)); return c, np.clip(np.maximum(hh * al, np.abs(lit) * 1.3), 0, 1), -hh * deep, .75
    q = rng(461); boot = lambda d, x, y, z, side: (d.ellipse(((x - 15) * z, (y - 8 + side) * z, (x + 7) * z, (y + 8 + side) * z), fill=235), d.ellipse(((x + 6) * z, (y - 6 + side) * z, (x + 19) * z, (y + 6 + side) * z), fill=235))
    o['sled'] = track(1024, 256, lambda d, z: ([d.line([(x * z, (y0 + 5 * math.sin(x * .0123)) * z) for x in range(0, 1025, 16)], fill=230, width=9 * z) for y0 in (66, 186)], [boot(d, x + q.uniform(-5, 5), 126, z, 11 * (-1) ** i) for i, x in enumerate(range(40, 1000, 78))]), 462)
    def paw(d, x, y, z, k=1.0): d.ellipse([(x - 7 * k) * z, (y - 6 * k) * z, (x + 4 * k) * z, (y + 6 * k) * z], fill=240); [d.ellipse([(x + a - 3.2 * k) * z, (y + b - 2.6 * k) * z, (x + a + 3.6 * k) * z, (y + b + 2.6 * k) * z], fill=240) for a, b in ((5 * k, -8 * k), (10 * k, -3 * k), (10 * k, 3 * k), (5 * k, 8 * k))]
    o['paws'] = track(1024, 128, lambda d, z: [paw(d, x + dx + q.uniform(-4, 4), 64 + dy + 8 * math.sin(x * .012) + q.uniform(-3, 3), z, 1.15) for x in range(38, 1000, 98) for dx, dy in ((0, -15), (30, 13))], 463)
    o['pram'] = track(1024, 128, lambda d, z: [d.line([(x * z, (y0 + 4 * math.sin(x * .0123)) * z) for x in range(0, 1025, 16)], fill=220, width=w * z) for y0, w in ((24, 7), (40, 5), (88, 5), (104, 7))], 464)
    def crow(d, x, y, t, z): [d.line([(x * z, y * z), ((x + 13 * math.cos(t + a) * l) * z, (y + 13 * math.sin(t + a) * l) * z)], fill=235, width=2 * z) for a, l in ((0, 1.1), (.6, .9), (-.6, .9), (math.pi, .7))]
    o['birds'] = track(128, 128, lambda d, z: [crow(d, 18 + 19 * (i % 6) + q.uniform(-4, 4), 22 + 26 * (i // 6) + 8 * (i % 2) + q.uniform(-5, 5), .5 + .25 * (i // 6), z) for i in range(22)], 465, deep=3)
    X2, Y2 = grid(128, 128); b = blot(128, 128, 471, .3, .9, 40); o['yellow'] = flat('b9a23a', 128, 128) * (.75 + .4 * noise(128, 128, 20, 472))[..., None], b * .46, -b * 6, .5
    white = lambda w, h, m, s, c='c9c6bc': (flat(c, w, h) * (.75 + .3 * noise(h, w, 40, s))[..., None], worn(m, s + 1) * .92, m * .8, .75)
    o['arrow'] = white(128, 256, ink(128, 256, lambda d, z: (d.rectangle((46 * z, 104 * z, 82 * z, 246 * z), fill=255), d.polygon([(8 * z, 112 * z), (64 * z, 10 * z), (120 * z, 112 * z)], fill=255))), 481)
    m = ink(768, 64, lambda d, z: d.rectangle((6 * z, 5 * z, 762 * z, 59 * z), fill=255)); Xh, Yh = np.mgrid[0:64, 0:768][::-1]; b = ((Xh + Yh) // 32 % 2)[..., None]; c = np.where(b, flat('b8952c', 768, 64), flat('23221f', 768, 64)) * (.75 + .3 * noise(64, 768, 40, 482))[..., None]; o['hazard'] = c, worn(m, 483, .16, .36) * .92, m * .8, .7
    for k in range(1, 9): o['no%d' % k] = white(64, 96, ink(64, 96, lambda d, z: d.text((32 * z, 50 * z), str(k), 255, font=font('arialbd', 96 * z), anchor='mm')), 484 + 2 * k)
    o['keep'] = white(512, 96, ink(512, 96, lambda d, z: d.text((256 * z, 48 * z), 'ABSTAND 20 m', 255, font=fit(d, 'ABSTAND 20 m', 'arialbd', 490 * z, 84 * z), anchor='mm')), 519, 'b8952c')
    b = blot(256, 192, 521, .8, .6); o['salt'] = flat('d6d3cc', 256, 192) * (.85 + .2 * noise(192, 256, 20, 522))[..., None], b * step(.3, .75, noise(192, 256, 26, 523, 5, .65)) * .85, noise(192, 256, 12, 524) * 3 * b, .8
    return o


def torn(im, seed, keep=.5, layers=True):
    """a bill that was half pulled off: ragged gaps with a white torn rim, under it the rest of older paper and paste"""
    a = arr(im); h, w = a.shape[:2]; f = noise(h, w, 150, seed, 5, .52, .7); X, Y = grid(w, h); f = (f - f.min()) / (np.ptp(f) + 1e-6); e = np.minimum(np.minimum(X + 1, 1 - X), np.minimum(Y + 1, 1 - Y)); th = np.quantile(f, 1 - keep); rag = f + (noise(h, w, 9, seed + 1, 3, .6) - .5) * .05; top = step(th, th + .012, rag) * step(.02, .035, e + (noise(h, w, 14, seed + 2) - .5) * .012); rim = top * (1 - step(th + .012, th + .055, rag)); wr = noise(h, w, 34, seed + 3, 4, .55, .6); dirt = noise(h, w, 70, seed + 4, 4, .5, .4); c = a * (.70 + .34 * wr)[..., None] * (1 - .30 * step(.45, .95, dirt))[..., None]; c = mix(c, flat('d3cdbd', w, h), rim)
    old = step(th - .16, th - .15, rag) * step(.05, .07, e) * (1 - top) if layers else 0 * top; c = mix(flat('9d9179', w, h) * (.75 + .35 * wr)[..., None], c, top); paste = step(.06, .10, e) * (1 - top) * (1 - old) * .22 * step(.4, .7, noise(h, w, 12, seed + 5, 3, .6, .3)); A = np.clip(top + old * .92 + paste, 0, 1); return c, A, top * 2.2 + old * 1.2 + wr * 2.0 * (top + old), .85


def bills():
    o = []; W, H = 640, 896
    def page(bg, f): im = Image.new('RGB', (W, H), bg); f(ImageDraw.Draw(im)); return im.resize((W // 2, H // 2), Image.LANCZOS)
    def ct(d, y, t, fn, s, c): d.text((W / 2, y), t, font=fit(d, t, fn, W - 60, s), fill=c, anchor='ma')
    def circus(d): d.polygon([(0, 560), (W / 2, 190), (W, 560)], fill=(196, 160, 60)); [d.polygon([(W / 2, 190), (i * 80, 560), (i * 80 + 40, 560)], fill=(160, 40, 34)) for i in range(8)]; ct(d, 40, 'ZIRKUS', 'arialbd', 130, (240, 226, 190)); ct(d, 590, 'PALOMA', 'rockeb' if 0 else 'ROCKEB', 150, (240, 210, 90)); ct(d, 760, 'Festwiese am Fluß', 'arialbd', 54, (240, 226, 190)); ct(d, 824, '12. bis 20. September', 'arial', 48, (240, 226, 190))
    def dance(d): ct(d, 50, 'TANZTEE', 'ROCKB', 130, (60, 34, 40)); d.ellipse((190, 230, 450, 490), outline=(150, 60, 50), width=14); d.ellipse((290, 330, 350, 390), fill=(150, 60, 50)); [d.arc((190 + i * 14, 230 + i * 14, 450 - i * 14, 490 - i * 14), 200, 300, fill=(150, 60, 50), width=3) for i in range(1, 8)]; ct(d, 540, 'jeden Sonntag', 'georgiai', 72, (60, 34, 40)); ct(d, 640, 'ab 15 Uhr', 'georgiab', 84, (60, 34, 40)); ct(d, 770, 'Zum Salzgrafen', 'georgiab', 70, (150, 60, 50))
    def scrap(d): d.rectangle((0, 0, W, 250), fill=(44, 84, 64)); ct(d, 40, 'ALTSTOFF-', 'arialbd', 100, (232, 226, 206)); ct(d, 140, 'SAMMLUNG', 'arialbd', 100, (232, 226, 206)); [ct(d, 300 + 96 * i, t, 'arialbd', 74, (34, 40, 36)) for i, t in enumerate(('Papier', 'Flaschen', 'Lumpen'))]; ct(d, 640, 'Sonnabend, 5. Dezember', 'arial', 54, (34, 40, 36)); ct(d, 720, 'Bitte bis 8 Uhr', 'arial', 54, (34, 40, 36)); ct(d, 780, 'vor die Tür stellen', 'arial', 54, (34, 40, 36))
    def fair(d): d.rectangle((40, 40, W - 40, H - 40), outline=(40, 60, 110), width=12); ct(d, 80, 'HEIMATFEST', 'timesbd', 110, (40, 60, 110)); ct(d, 240, '750 Jahre', 'timesbd', 120, (170, 50, 40)); ct(d, 400, 'Salz und Stadt', 'timesbi', 84, (40, 60, 110)); ct(d, 560, 'Umzug  Musik  Feuerwerk', 'times', 50, (40, 40, 44)); ct(d, 680, '20. Juni 1987', 'timesbd', 76, (40, 40, 44))
    def call(d): d.rectangle((0, 0, W, 170), fill=(150, 30, 26)); ct(d, 30, 'AUFRUF', 'arialbd', 110, (232, 226, 206)); [ct(d, 210 + 92 * i, t, 'arialbd', 72, (32, 30, 32)) for i, t in enumerate(('An alle Bürger', 'der Altstadt', '', 'Räumung bis 24 Uhr', 'Handgepäck!', 'Türen offen lassen', 'Gas abstellen'))]
    for k, (bg, f, keep) in enumerate((((150, 44, 36), circus, .60), ((214, 200, 166), dance, .72), ((206, 202, 182), scrap, .45), ((216, 210, 196), fair, .58), ((214, 206, 176), call, .80))): o.append(torn(page(bg, f), 600 + 11 * k, keep))
    c, A, H_, R = o[4]; o[4] = c[:, 32:288], A[:, 32:288] * step(1, .985, np.abs(grid(256, 448)[0])), H_[:, 32:288], R; return o


def paint_wall():
    o = {}; X, Y = grid(512, 512); n = lambda c, s, o_=4, g=.5, st=1.0: noise(512, 512, c, s, o_, g, st)
    for k, s, w in (('soot_a', 701, .52), ('soot_b', 702, .58)):                   # the lintel is at the lower edge: black there, tongues of smoke above it
        up = (1 - Y) / 2; wid = w * (1 + .55 * up) * (1 + .22 * (n(130, s) - .5)); side = step(wid + .22, wid - .14, np.abs(X) + (n(60, s + 1, 5, .6) - .5) * .4); a = side * (step(1.02, .15, up + (n(100, s + 2, 4, .5, .35) - .5) * .75) * .96) * (.80 + .3 * n(40, s + 3, 4)); a = a * step(1, .94, np.abs(X)) * step(-1, -.94, Y); c = mix(flat('12100f', 512, 512), flat('4a3f37', 512, 512), step(.3, .95, up) * .8); c = mix(c, flat('7a7066', 512, 512), step(.72, .9, n(26, s + 4, 5, .65)) * step(.4, 0, up) * .5); o[k] = c, np.clip(a, 0, .97), n(20, s + 5) * 3, .97
    def hits(w, spots, s, brick=.35):
        """places where stone burst: pale broken bowl with a darker middle, a chipped rim, cracks, dust below"""
        x, y = np.meshgrid(np.arange(w) + .5, np.arange(w) + .5); col = flat('8d8478', w, w); A = np.zeros((w, w), 'f4'); H_ = np.zeros((w, w), 'f4'); j = (noise(w, w, 18, s, 4, .6) - .5); q = rng(s)
        for px, py, e in spots:
            d = np.hypot(x - px, (y - py)) / e; t = np.arctan2(y - py, x - px); f = q.uniform(0, 6.28, 3); d = d * (1 + .09 * np.sin(3 * t + f[0]) + .08 * np.sin(5 * t + f[1]) + .05 * np.sin(9 * t + f[2])) + j * .7; m = step(1.0, .90, d); inner = step(.58, .30, d); c = mix(flat('8e8174', w, w), flat('6a4438', w, w) if q.random() < brick else flat('6e665b', w, w), inner); c = mix(c, flat('26221e', w, w), step(.22, .08, d)); lit = np.clip((y - py) / e, -1, 1); c = c * (.90 + .16 * lit * step(1, .5, d))[..., None]; col = mix(col, c, m); A = np.maximum(A, m); H_ = np.minimum(H_, -np.sqrt(np.clip(1 - np.minimum(d, 1) ** 2, 0, 1)) * e * .45)
        dust = np.zeros((w, w), 'f4')
        for px, py, e in spots: dust = np.maximum(dust, np.exp(-((x - px) / (e * 1.1)) ** 2) * step(py + e * 5, py + e, y) * (y > py))
        A = np.maximum(A, dust * .28 * noise(w, w, 20, s + 1)); return col, A * step(1, .95, np.maximum(np.abs(x / w * 2 - 1), np.abs(y / w * 2 - 1))), H_, .95
    q = rng(711); o['hits_a'] = hits(256, [(50 + 44 * i + q.uniform(-8, 8), 160 - 24 * i + q.uniform(-13, 13), q.uniform(11, 17)) for i in range(4)] + [(205, 190, 9)], 712); o['hits_b'] = hits(256, [(q.uniform(36, 220), q.uniform(36, 220), q.uniform(7, 21)) for _ in range(9)], 713); o['hits_c'] = hits(256, [(128, 120, 46), (60, 196, 11), (206, 60, 9), (190, 200, 13)], 714, 1.0)
    sp = []; q = rng(715)
    for _ in range(58): a, d = q.uniform(math.pi * 1.02, math.pi * 1.98), q.uniform(40, 420) ** 1.0; x, y = 256 + d * math.cos(a) * .62, 470 + d * math.sin(a); sp.append((x, y, q.uniform(4, 10) + 10 * (q.random() < .14)))
    o['splin'] = hits(512, [z for z in sp if 26 < z[0] < 486 and 26 < z[1] < 486], 716)
    ch = lambda w, h, f, s, c='d8d5cc', lo=.30, hi=.62, al=.75: (flat(c, w, h) * (.9 + .15 * noise(h, w, 30, s))[..., None], ink(w, h, f) * step(lo, hi, noise(h, w, 4, s + 1, 3, .7)) * al, None, .95)
    def child(d, z):
        L_ = lambda *P: d.line([(x * z, y * z) for x, y in P], fill=255, width=4 * z, joint='curve')
        L_((40, 218), (40, 130), (130, 128), (132, 220), (38, 219)); L_((30, 134), (86, 74), (142, 130)); L_((72, 219), (71, 176), (98, 175), (99, 219)); L_((52, 145), (68, 144), (69, 162), (52, 162), (52, 145)); L_((112, 100), (112, 70), (124, 70), (124, 112)); d.arc((178 * z, 26 * z, 226 * z, 74 * z), 0, 360, fill=255, width=4 * z); [L_((202 + 30 * math.cos(a), 50 + 30 * math.sin(a)), (202 + 46 * math.cos(a), 50 + 45 * math.sin(a))) for a in np.arange(8) * .785]; d.arc((168 * z, 132 * z, 190 * z, 154 * z), 0, 360, fill=255, width=4 * z); L_((179, 154), (178, 192), (166, 220)); L_((178, 192), (192, 219)); L_((160, 172), (179, 164), (200, 158)); L_((14, 226), (90, 223), (160, 225), (244, 222))
    o['child'] = ch(256, 256, child, 721)
    for k, s, w, h in (('water_a', 731, 160, 640), ('water_b', 732, 160, 640), ('rust_a', 733, 96, 384), ('rust_b', 734, 96, 384)):
        x, y = grid(w, h); v = (y + 1) / 2; run = .65 * noise(h, w, w / 3, s, 2, .5, .10) + .35 * noise(h, w, w / 4, s + 9, 3, .5, .4); wd = .28 + .45 * (1 - v) + .20 * np.sin(v * 5 + s); a = step(wd + .28, wd - .25, np.abs(x) + (run - .5) * .9) * step(1.0, .55, v + (run - .5) * .5) * step(0, .02, v); a = a * (.35 + .8 * run) * step(1, .9, np.abs(x))
        if 'water' in k: alg = step(.35, .7, noise(h, w, 50, s + 1, 5, .6, .4)); c = mix(flat('35332d', w, h), flat('46502f', w, h), alg * .8); salt = np.exp(-((np.abs(x) - wd) / .05) ** 2) * run; c = mix(c, flat('b5b0a4', w, h), np.clip(salt, 0, 1) * .5); o[k] = c, np.clip(a * 1.05, 0, .82), None, .45 + .3 * run
        else: c = mix(flat('6b3a1e', w, h), flat('8a5a34', w, h), run); o[k] = c, np.clip(a * 1.1, 0, .8), None, .85
    for k, b in zip('abcde', bills()): o['bill_' + k] = b
    for k, s in (('salt_a', 741), ('salt_b', 742)):
        x, y = grid(640, 192); up = (1 - y) / 2; line = .62 + .20 * (noise(192, 640, 120, s, 3, .5, 1.0)[60][None] - .5) * 2; a = step(line, line - .12, up) * (.10 + .9 * step(.35, .75, noise(192, 640, 22, s + 1, 5, .66))) ; tide = np.exp(-((up - line + .05) / .035) ** 2); a = np.clip(a * .55 + tide * .7 * noise(192, 640, 16, s + 2, 4, .6), 0, .85) * step(1, .86, np.abs(x)); o[k] = flat('cfccc4', 640, 192) * (.86 + .2 * noise(192, 640, 14, s + 3))[..., None], a, a * 3, .95
    for k, s, w in (('moss_a', 751, 1024), ('moss_b', 752, 1024), ('grime', 753, 1024)):
        x, y = grid(w, 160); up = (1 - y) / 2; e = .10 + 1.0 * noise(160, w, 90, s, 5, .55, 1.0) * step(1, .8, np.abs(x)); a = step(e, e - .35, up) * step(1, .9, np.abs(x)); g = noise(160, w, 9, s + 1, 4, .65); c = mix(flat('272c1e', w, 160), flat('4b5136', w, 160), g) if 'moss' in k else mix(flat('3a332c', w, 160), flat('5a5046', w, 160), g); o[k] = c, np.clip(a * (.55 + .7 * step(.3, .6, g)) * (1 if 'moss' in k else .75), 0, .95), g * a * (6 if 'moss' in k else 1), .97
    def sten(t1, t2=None, arrow=0, fn='STENCIL', c='d2cfc4', s=0, lo=.08, hi=.26, frame=False):
        def f(d, z):
            x0, x1 = (20 + (100 if arrow < 0 else 0)) * z, (492 - (100 if arrow > 0 else 0)) * z
            if frame: d.rectangle((6 * z, 6 * z, 506 * z, 122 * z), outline=255, width=5 * z)
            if t2: d.text(((x0 + x1) / 2, 40 * z), t1, 255, font=fit(d, t1, fn, x1 - x0, 60 * z), anchor='mm'); d.text(((x0 + x1) / 2, 92 * z), t2, 255, font=fit(d, t2, fn, x1 - x0, 44 * z), anchor='mm')
            else: d.text(((x0 + x1) / 2, 64 * z), t1, 255, font=fit(d, t1, fn, x1 - x0, 92 * z), anchor='mm')
            if arrow: m = (446 if arrow > 0 else 66) * z; a = 1 if arrow > 0 else -1; d.rectangle((m - 38 * z, 53 * z, m + 38 * z, 75 * z), fill=255); d.polygon([(m + a * 46 * z, 64 * z), (m + a * 6 * z, 28 * z), (m + a * 6 * z, 100 * z)], fill=255)
        a = ink(512, 128, f); over = nd.gaussian_filter(a, 5) * .16 * noise(128, 512, 8, s + 3, 3); return flat(c, 512, 128) * (.8 + .25 * noise(128, 512, 40, s))[..., None], np.maximum(worn(a, s + 1, lo, hi) * .92, over), None, .85
    Z = {'shelter_r': ('SCHUTZRAUM', None, 1), 'shelter_l': ('SCHUTZRAUM', None, -1), 'smoke': ('RAUCHEN VERBOTEN', None, 0, 'arialbd', 'a8342a'), 'gate': ('EINFAHRT', 'TAG UND NACHT FREIHALTEN', 0, 'arialbd', '2b2a28'), 'ruin': ('BETRETEN VERBOTEN', 'EINSTURZGEFAHR', 0, 'arialbd', 'a8342a'), 'mines': ('GEPRÜFT 23.12.', 'KEINE MINEN', 0, 'STENCIL', '24231f'), 'staff': ('GEFECHTSSTAND', '2. KOMPANIE', 1, 'STENCIL', '24231f'), 'ammo': ('MUNITION', 'KEIN OFFENES LICHT', 0, 'STENCIL', 'c9a02e'), 'food': ('VERPFLEGUNG', None, 1), 'shop': ('WERKSTATT', None, 0)}
    for i, (k, v) in enumerate(Z.items()): o[k] = sten(*v, **({} if len(v) > 3 else {}), s=760 + 7 * i, frame=k in ('ruin', 'ammo'))
    def brush(w, h, lines, s, col, fn='segoeprb', drips=0, al=.92):
        q = rng(s)
        def f(d, z):
            for t, x, y, sz, a in lines:
                im = Image.new('L', (w * z, h * z), 0); e = ImageDraw.Draw(im); e.text((x * w * z, y * h * z), t, 255, font=fit(e, t, fn, w * z * .93, sz * z), anchor='mm', stroke_width=int(2.2 * z), stroke_fill=255); im = im.rotate(a, resample=Image.BICUBIC); d.bitmap((0, 0), im, fill=255)
                m = np.asarray(im); xs = np.where(m.max(0) > 200)[0]
                for _ in range(drips): c = int(q.choice(xs)); r_ = np.where(m[:, c] > 200)[0]; y1 = r_[-1]; d.line((c, y1 - 2 * z, c, min(h * z - 6, y1 + q.uniform(8, 44) * z)), fill=235, width=int(2.4 * z))
        a = ink(w, h, f); return flat(col, w, h) * (.85 + .2 * noise(h, w, 20, s))[..., None], a * (.65 + .35 * step(.2, .5, noise(h, w, 7, s + 1, 3, .7, 3.0))) * al, a * .6, .7
    o['stay'] = brush(512, 192, [('WIR BLEIBEN', .5, .30, 96, 2), ('HIER!', .5, .74, 96, -2)], 831, 'd6d2c6', drips=5); o['noshot'] = brush(512, 192, [('NICHT SCHIESSEN', .5, .30, 80, 1), ('KINDER IM KELLER', .5, .72, 80, -1)], 832, '7d2a22', drips=4); o['club'] = brush(512, 192, [('SV Salzgraf', .5, .36, 100, 4), ('ole ole', .55, .78, 62, 3)], 833, '2f5a86', drips=3)
    c, a, H_, R = ch(512, 192, lambda d, z: (d.text((256 * z, 96 * z), 'Uwe + Petra', 255, font=font('segoepr', 72 * z), anchor='mm'), d.line([((256 + 210 * math.sin(t) ** 3 * 1.0) * z, (100 - 62 * (1.3 * math.cos(t) - .45 * math.cos(2 * t) - .2 * math.cos(3 * t))) * z) for t in np.linspace(0, 6.283, 60)], fill=255, width=4 * z)), 834); o['love'] = c, a, H_, R
    def plate(w, h, bg, f, s, rust=True):
        k = 3; im = Image.new('RGB', (w * k, h * k), bg); f(ImageDraw.Draw(im), k); a = arr(im.resize((w, h), Image.LANCZOS)); x, y = np.meshgrid(np.arange(w), np.arange(h)); e = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)); ch_ = step(.80, .88, noise(h, w, 14, s, 4, .65) + .25 * np.clip(1 - e / 9, 0, 1)); a = mix(a * (.8 + .2 * noise(h, w, 40, s + 1))[..., None], flat('3f2a1e', w, h), ch_); A = step(1.2, 2.4, e.astype('f4')); return a, A, np.clip(e, 0, 5) * .9 - ch_, .28 + .6 * ch_
    for k in range(24): o['nr%d' % (k + 1)] = plate(80, 64, (28, 52, 104), lambda d, z: (d.rectangle((5 * z, 5 * z, 74 * z, 58 * z), outline=(226, 224, 214), width=2 * z), d.text((40 * z, 32 * z), str(k + 1), font=font('arialbd', 46 * z), fill=(230, 228, 218), anchor='mm')), 850 + 2 * k)
    o['hydrant'] = plate(128, 160, (222, 218, 206), lambda d, z: (d.rectangle((5 * z, 5 * z, 122 * z, 154 * z), outline=(168, 40, 34), width=8 * z), d.text((64 * z, 46 * z), 'H 100', font=font('arialbd', 32 * z), fill=(30, 30, 30), anchor='mm'), d.line((64 * z, 72 * z, 64 * z, 142 * z), fill=(30, 30, 30), width=4 * z), d.line((18 * z, 92 * z, 110 * z, 92 * z), fill=(30, 30, 30), width=4 * z), d.text((36 * z, 116 * z), '1,8', font=font('arialbd', 26 * z), fill=(30, 30, 30), anchor='mm'), d.text((93 * z, 116 * z), '4,2', font=font('arialbd', 26 * z), fill=(30, 30, 30), anchor='mm')), 901)
    o['snowfall'] = plate(128, 160, (212, 176, 52), lambda d, z: (d.rectangle((4 * z, 4 * z, 123 * z, 155 * z), outline=(30, 30, 30), width=3 * z), d.polygon([(64 * z, 16 * z), (28 * z, 74 * z), (100 * z, 74 * z)], outline=(30, 30, 30), width=6 * z), d.text((64 * z, 56 * z), '!', font=font('arialbd', 40 * z), fill=(30, 30, 30), anchor='mm'), d.text((64 * z, 98 * z), 'Vorsicht!', font=font('arialbd', 23 * z), fill=(30, 30, 30), anchor='mm'), d.text((64 * z, 128 * z), 'Dachlawinen', font=font('arialbd', 18.5 * z), fill=(30, 30, 30), anchor='mm')), 903)
    c, a, H_, R = ch(192, 256, lambda d, z: (d.ellipse((14 * z, 14 * z, 178 * z, 178 * z), outline=255, width=7 * z), d.line((38 * z, 38 * z, 154 * z, 154 * z), fill=255, width=7 * z), d.line((154 * z, 38 * z, 38 * z, 154 * z), fill=255, width=7 * z), d.text((96 * z, 34 * z), '23.12.', 255, font=font('segoeprb', 24 * z), anchor='mm'), d.text((52 * z, 96 * z), '2.K', 255, font=font('segoeprb', 26 * z), anchor='mm'), d.text((142 * z, 96 * z), 'leer', 255, font=font('segoeprb', 26 * z), anchor='mm'), d.text((96 * z, 216 * z), 'KELLER OK', 255, font=font('segoeprb', 30 * z), anchor='mm')), 905, 'd9d4c4', .2, .4, .9); o['checked'] = c, a, None, .9
    return o


def marks():
    d = ADD + '/' + MAT; os.makedirs(d, exist_ok=True)
    for name, T, P in (('ground', GROUND, paint_ground()), ('wall', WALL, paint_wall())):
        miss = set(T) ^ set(P); assert not miss, miss; C = np.full((N, N, 3), .3, 'f4'); A = np.zeros((N, N), 'f4'); H = np.zeros((N, N), 'f4'); R = np.full((N, N), .8, 'f4'); used = np.zeros((N, N), bool)
        for k, (c, a, h, r) in P.items(): x, y, w, h_, *_ = T[k]; s = np.s_[y:y + h_, x:x + w]; assert c.shape[:2] == (h_, w) and x + w <= N and y + h_ <= N and not used[s].any(), k; used[s] = True; C[s] = c; A[s] = a; H[s] = 0 if h is None else h; R[s] = r; A[y, x:x + w] = A[y + h_ - 1, x:x + w] = 0; A[y:y + h_, x] = A[y:y + h_, x + w - 1] = 0
        gx, gy = nd.sobel(H, 1) / 8, nd.sobel(H, 0) / 8; k = 1 / np.sqrt(gx * gx + gy * gy + 1); Nn = np.stack([-gx * k, gy * k, k], -1) * .5 + .5; u8 = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype('u1')); f = d + '/cf_lit_' + name; u8(C).save(f + '_color.png'); u8(A).save(f + '_mask.png'); u8(Nn).resize((1024, 1024), Image.BOX).save(f + '_normal.png'); u8(R).resize((1024, 1024), Image.BOX).save(f + '_rough.png'); p = '%s/cf_lit_%s_' % (MAT, name)
        open(f + '.vmat', 'w', newline='\n').write(OVERLAY.replace('@', p) % name); print('marks: %s, %d cells, %.0f %% of the sheet' % (name, len(T), 100 * used.mean()), flush=True)


OVERLAY = ('// mg_coldfront marks, %s (tools/make_litter.py, AI-generated); form as tools/gen/ground_own.py overlay()\nLayer0\n{\n\tshader "csgo_static_overlay.vfx"\n\tF_BLEND_MODE 1\n\tF_LIT 1\n\tg_flModelTintAmount "1.000"\n\tg_fTextureColorBrightness "1.000"\n\tg_fTextureColorContrast "1.000"\n'
    '\tg_fTextureColorSaturation "1.000"\n\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n\tTextureColor "@color.png"\n\tg_bFogEnabled "1"\n\tg_nTextureAddressModeU "0"\n\tg_nTextureAddressModeV "0"\n\tg_flOpacityScale "1.000"\n'
    '\tTextureTranslucency "@mask.png"\n\tTextureNormal "@normal.png"\n\tTextureRoughness "@rough.png"\n\tTextureMetalness "materials/default/default_metal.tga"\n}\n')


# ================================================================ writing
def smd(path, P, NN, U, S):
    T = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for m in ('lit', 'snow'):
        for p, n, u in zip(P[S == m], NN[S == m], U[S == m]): T.append('cf_lit_' + m); T += ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (p[j][1], -p[j][0], p[j][2], n[j][1], -n[j][0], n[j][2], u[j][0], 1 - u[j][1]) for j in (0, 1, 2)]
    open(path, 'w', newline='\n').write('\n'.join(T + ['end']) + '\n')


def material():
    import modelio; p = lambda k: '%s/tex/cf_lit_%s.png' % (REL, k); modelio.write_vmat(ADD, REL + '/cf_lit_sheet.vmat', dict(color=p('color'), normal=p('normal'), rough=p('rough'), ao=p('ao'), metal=p('metal')), 'mg_coldfront: litter, one sheet for all (tools/make_litter.py, AI-generated); keys: create/modelio.py', backfaces=True, extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "cardboard"', '}'])


SNOWMAT = 'models/coldfront/out/cf_out_snow.vmat'                 # the outside props' snow (tools/make_props.py): one white for all


def clean(P, NN, U, S): a = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1); ok = a > 2e-3; return P[ok], NN[ok], U[ok], S[ok]


def models(names=()):
    import modelio; d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); material(); j = OUT + '/litter.json'; J = json.load(open(j)) if os.path.exists(j) else {}; J.setdefault('models', {})
    for m in names or MODELS:
        tri, ms, used = [], [], set()
        for q in (0, 1, 2):
            M = mesh(m, q); P, NN, U, S = clean(*M.done()); assert np.isfinite(P).all() and np.isfinite(NN).all() and np.isfinite(U).all(), m; tri.append(len(P)); used |= set(S); n = 'cf_lit_%s_lod%d' % (m, q); ms.append(n); smd('%s/%s.smd' % (d, n), P, NN, U, S)
            if not q: H = [MP.thin(h) for h in M.hulls]; X = P.reshape(-1, 3); lo, hi = X.min(0), X.max(0)
        hs = []
        for k, h in enumerate(H): n = 'cf_lit_%s_hull%d' % (m, k); modelio.write_hull_smd('%s/%s.smd' % (d, n), [h]); hs.append(n)
        open('%s/cf_lit_%s.vmdl' % (d, m), 'w', newline='\n').write(modelio.vmdl_text('cf_lit_' + m, REL, ms, [('cf_lit_%s.vmat' % s, SNOWMAT if s == 'snow' else REL + '/cf_lit_sheet.vmat') for s in ('lit', 'snow') if s in used], hs, surface=MODELS[m][2], lod_thresholds=[v / modelio.LOD_SCALE for v in (0, 14, 34)]))
        J['models'][m] = dict(tris=tri, min=lo.round(1).tolist(), max=hi.round(1).tolist(), at=MODELS[m][1], hulls=len(H), slots=sorted(used)); print('%-13s %5d %5d %4d  x %4d..%4d y %4d..%4d z %5.1f..%4.1f' % (m, *tri, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]), flush=True)
    json.dump(J, open(j, 'w'), indent=1)


def check():
    """triangles, distance meshes, pictures, materials"""
    import re
    J = json.load(open(OUT + '/litter.json')); bad = []; d = ADD + '/' + REL
    for m in MODELS:
        v = J['models'].get(m)
        if not v: bad.append(m + ' is not written'); continue
        t = v['tris']; bad += ['%s: %d triangles near' % (m, t[0])] * (t[0] >= 5000) + ['%s: distance meshes are not lighter: %s' % (m, t)] * (not t[0] > t[1] > t[2]) + ['%s: %d far' % (m, t[2])] * (t[2] > 600) + ['%s: no hull' % m] * (v['hulls'] < 1) + ['%s: nothing below the ground, %.1f' % (m, v['min'][2])] * (v['min'][2] > .6) + ['%s: reaches behind the wall, %.1f' % (m, v['min'][1])] * (v['at'] == 'wall' and v['min'][1] < -5.5)
    n = 0; mb = 0
    for r, _, Fs in os.walk(ADD):
        for f in Fs:
            p = os.path.join(r, f)
            if f.endswith('.vmat'): n += 1; bad += ['%s: no picture %s' % (f, q) for q in re.findall(r'"((?:models|materials)/coldfront/[\w/]+\.png)"', open(p, encoding='utf8').read()) if not os.path.exists(ADD + '/' + q)]
            if f.endswith('.png'): w, h = Image.open(p).size; mb += w * h * (1.0 if 'color' in f or 'normal' in f else .5) * 4 / 3 / 1e6; bad += ['%s: %dx%d' % (f, w, h)] * (w & (w - 1) != 0 or h & (h - 1) != 0)
    print('make_litter check: %d models, %d materials, %.0f MB of pictures in video memory, near %d to %d triangles, far at most %d' % (len(J['models']), n, mb, min(v['tris'][0] for v in J['models'].values()), max(v['tris'][0] for v in J['models'].values()), max(v['tris'][2] for v in J['models'].values()))); [print('  ' + b) for b in bad]; print('ok' if not bad else 'NOT ok'); return bool(bad)


def draw(names, q=0, path=None):
    """every scene on snow, on the processor (make_props.View); a wall behind those that need one"""
    os.makedirs(OUT + '/look', exist_ok=True); V = MP.View(); d = ADD + '/' + REL + '/tex/cf_lit_'; g = lambda k: np.asarray(Image.open(d + k + '.png').resize((N, N))); V.T['lit'] = dict(color=g('color'), normal=g('normal'), ao=g('ao'), tint=np.zeros((N, N), 'u1')); z = np.full((64, 64, 3), 150, 'u1'); V.T['wall'] = dict(color=z, normal=np.broadcast_to(np.array((128, 128, 255), 'u1'), z.shape), ao=np.full((64, 64), 255, 'u1'), tint=np.zeros((64, 64), 'u1')); out = []
    for m in names or MODELS:
        P, NN, U, S = clean(*mesh(m, q).done()); hi, lo = P.max((0, 1)), P.min((0, 1)); c = (hi + lo) / 2; c[2] = 2; r = max(26, np.linalg.norm((hi - lo)[:2]) * .5); a = math.radians(58 if MODELS[m][1] == 'wall' else -62); e = c + np.array((math.cos(a), math.sin(a), .62)) * r * 2.9
        B = lit = S == 'lit'; P2, N2, U2 = P[lit][:, ::-1] - NN[lit][:, ::-1] * .02, -NN[lit][:, ::-1], U[lit][:, ::-1]; fn = np.cross(P[lit][:, 1] - P[lit][:, 0], P[lit][:, 2] - P[lit][:, 0]); Pa, Na, Ua, Sa = [np.concatenate(k) for k in ((P, P2), (NN, N2), (U, U2), (S, S[lit]))]; items = [(Pa, Na, Ua, Sa, None)]
        if MODELS[m][1] == 'wall': w = np.array([(-90, 0, -1), (90, 0, -1), (90, 0, 60), (-90, 0, 60)], float)[::-1]; items.append((w[[[0, 1, 2], [0, 2, 3]]], np.tile((0, 1.0, 0), (2, 3, 1)), np.zeros((2, 3, 2)), np.array(['wall'] * 2), None))
        im = V.draw(items, e, c, 34, facing=False); ImageDraw.Draw(im).text((6, 4), '%s  %dx%dx%d  %d tris' % (m, *(hi - lo), len(P)), fill=(20, 20, 20)); out.append(im)
    n = 3
    for k in range(0, len(out), 12):
        o = out[k:k + 12]; Wd, Hd = o[0].size; I = Image.new('RGB', (Wd * n, Hd * math.ceil(len(o) / n))); [I.paste(im, (i % n * Wd, i // n * Hd)) for i, im in enumerate(o)]; f = path or '%s/look/draw_%s%d%s.jpg' % (OUT, 'far_' if q else '', k // 12, '_' + '_'.join(names)[:40] if names else ''); I.save(f, quality=88); print(f, flush=True)


def main():
    a = sys.argv[1:] or ['all']; n = [x for x in a[1:] if x in MODELS]; os.makedirs(OUT, exist_ok=True)
    if a[0] in ('all', 'sheet'): sheet()
    if a[0] in ('all', 'marks'): marks()
    if a[0] in ('all', 'models'): models(n)
    if a[0] in ('draw', 'far'): draw(n, 2 if a[0] == 'far' else 0)
    if a[0] in ('all', 'models', 'check'): return check()


if __name__ == '__main__': sys.exit(main())
