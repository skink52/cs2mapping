"""make_wallart.py: what people painted on the last pieces of the border wall in the market of mg_coldfront: big sprayed letters, a door into a summer field, words, hand prints on the west side; whitewash
with a rust-stained post number on the east side. All of it is drawn here, no picture of anybody else is used.

  python tools/make_wallart.py            sheet, material, models, check   -> F:/CS2Offload/coldfront_extras_20261229/wallart/addon
Frame: x along the wall, its face at y = 0, +y away from it, z = 0 the middle of the picture. Not seen in CS2. AI-generated (Claude) for skink52."""
import json, math, os, sys
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path[:0] = [HERE, ROOT + '/test/gen', os.path.dirname(os.path.dirname(ROOT)) + '/create']
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import make_props as MP
BASE = os.environ.get('COLDFRONT_EXTRAS', 'F:/CS2Offload/coldfront_extras_20261229'); OUT = BASE + '/wallart'; ADD = OUT + '/addon'; REL = 'models/coldfront/wallart'; SHEET = (2048, 2048); step, mix, noise = MP.step, MP.mix, MP.noise
F = 'C:/Windows/Fonts/'
# chart: x, y, w, h on the sheet, width on the wall in units
CH = {'frei': (0, 0, 2048, 832, 196), 'door': (0, 832, 512, 704, 72), 'warum': (512, 832, 832, 352, 104), 'heart': (1344, 832, 352, 352, 42), 'hands': (1696, 832, 352, 352, 46), 'year': (512, 1184, 576, 352, 70), 'weg': (1088, 1184, 960, 352, 112), 'white': (0, 1536, 2048, 512, 210)}
S = 2      # drawn twice as large, then made smaller


def canvas(w, h): return Image.new('RGBA', (w * S, h * S), (0, 0, 0, 0))


def spray(im, soft): a = im.filter(ImageFilter.GaussianBlur(soft * S)); return a


def over(a, b): return Image.alpha_composite(a, b)


def text(w, h, t, font, size, at, col, stroke=0, scol=None, turn=0.0, soft=.8):
    im = canvas(w, h); d = ImageDraw.Draw(im); d.text((at[0] * S, at[1] * S), t, font=ImageFont.truetype(F + font, size * S), fill=col, anchor='mm', stroke_width=stroke * S, stroke_fill=scol or col); return spray(im.rotate(turn, center=(at[0] * S, at[1] * S)), soft)


def drips(im, col, n, seed, r=(30, 130), th=5):
    """paint that ran: from the lowest painted points down"""
    a = np.asarray(im)[..., 3]; rng = np.random.default_rng(seed); d = ImageDraw.Draw(im); xs = np.nonzero(a.max(0) > 200)[0]
    for x in rng.choice(xs, n) if len(xs) else []: y = np.nonzero(a[:, x] > 200)[0].max(); l = rng.uniform(*r) * S; d.line((x, y - 6, x, y + l), fill=col, width=int(th * S * rng.uniform(.5, 1))); d.ellipse((x - th * S * .6, y + l - 4, x + th * S * .6, y + l + th * S), fill=col)
    return im


def frei():
    w, h = CH['frei'][2:4]; o = canvas(w, h); L = 'FREIHEIT'; f = ImageFont.truetype(F + 'comicbd.ttf', 400 * S); x = 150; rng = np.random.default_rng(3); P = []
    for i, c in enumerate(L): adv = f.getlength(c) / S * .97; P.append((c, x + adv / 2, 430 + rng.uniform(-26, 26), rng.uniform(-9, 9))); x += adv
    k = (w - 230) / x; P = [(c, 100 + (q - 100) * k, y, t) for c, q, y, t in P]; size = int(400 * min(1, k * 1.02)); cloud = canvas(w, h); d = ImageDraw.Draw(cloud)
    for i in range(26): q = 90 + (w - 180) * i / 25; r = rng.uniform(130, 210); y = 440 + rng.uniform(-90, 90); d.ellipse(((q - r) * S, (y - r) * S, (q + r) * S, (y + r) * S), fill=(74, 128, 176, 255))
    o = over(o, spray(cloud, 16))
    def layer(col, st, dx=0, dy=0, soft=1.2, sz=size):
        nonlocal o
        for c, q, y, t in P: o = over(o, text(w, h, c, 'comicbd.ttf', sz, (q + dx, y + dy), col, st, None, t, soft))
    layer((24, 22, 34, 255), 36, 16, 18, 2.0); layer((24, 22, 34, 255), 30); layer((236, 226, 206, 255), 18)
    fill = canvas(w, h); m = canvas(w, h)
    for c, q, y, t in P: m = over(m, text(w, h, c, 'comicbd.ttf', size, (q, y), (255, 255, 255, 255), 10, None, t, .8))
    v = np.linspace(0, 1, h * S)[:, None, None]; c0, c1, c2 = (np.array(k, float) for k in ((246, 206, 66), (232, 112, 58), (190, 46, 92))); g = np.where(v < .5, c0 + (c1 - c0) * np.clip((v - .28) / .22, 0, 1), c1 + (c2 - c1) * np.clip((v - .5) / .22, 0, 1)); A = np.zeros((h * S, w * S, 4), 'u1'); A[..., :3] = np.broadcast_to(g, A.shape[:2] + (3,)); A[..., 3] = np.asarray(m)[..., 3]; o = over(o, Image.fromarray(A))
    d = ImageDraw.Draw(o)
    for c, q, y, t in P: d.ellipse(((q - 62) * S, (y - 128) * S, (q - 34) * S, (y - 106) * S), fill=(255, 250, 236, 235)); d.ellipse(((q - 24) * S, (y - 132) * S, (q - 14) * S, (y - 122) * S), fill=(255, 250, 236, 235))
    return drips(o, (74, 128, 176, 235), 11, 5, (20, 80), 6)


def door():
    """a door that stands open onto a summer field: painted by somebody with a ladder and house paint"""
    w, h = CH['door'][2:4]; o = canvas(w, h); d = ImageDraw.Draw(o); q = lambda *p: [v * S for v in p]; d.rectangle(q(36, 30, w - 36, h - 14), fill=(98, 58, 36, 255))
    x0, y0, x1, y1 = 66, 60, w - 66, h - 14; sky = np.linspace(0, 1, 100)
    for i, t in enumerate(sky): y = y0 + (y1 - y0) * .62 * i / 100; c = [int(a + (b - a) * t) for a, b in ((86, 214), (150, 226), (206, 232))]; d.rectangle(q(x0, y, x1, y + 5), fill=(*c, 255))
    for cx, cy, r in ((170, 170, 34), (212, 158, 42), (256, 172, 32), (330, 250, 24), (362, 244, 30)): d.ellipse(q(cx - r, cy - r * .7, cx + r, cy + r * .7), fill=(248, 248, 244, 255))
    hy = y0 + (y1 - y0) * .60; d.polygon(q(x0, hy + 10, x0 + 120, hy - 34, x0 + 250, hy - 6, x1, hy - 40, x1, y1, x0, y1), fill=(74, 124, 62, 255)); d.polygon(q(x0, hy + 60, x1, hy + 24, x1, y1, x0, y1), fill=(196, 176, 66, 255)); d.polygon(q(230, hy + 34, 262, hy + 33, 372, y1, 172, y1), fill=(206, 176, 132, 255)); d.ellipse(q(332, 84, 390, 142), fill=(250, 222, 96, 255))
    d.polygon(q(x0, y0, x0 + 78, y0 + 44, x0 + 78, y1 - 6, x0, y1), fill=(146, 44, 36, 255)); d.line(q(x0 + 78, y0 + 44, x0 + 78, y1 - 6), fill=(70, 22, 18, 255), width=6 * S); d.ellipse(q(x0 + 54, 380, x0 + 68, 396), fill=(226, 196, 92, 255)); r = np.random.default_rng(8)
    for _ in range(46): a, b = r.uniform(x0 + 90, x1 - 6), r.uniform(hy + 70, y1 - 8); d.ellipse(q(a - 5, b - 5, a + 5, b + 5), fill=(206, 54, 44, 255) if r.random() < .7 else (246, 244, 232, 255))
    return drips(spray(o, 1.2), (146, 44, 36, 220), 3, 9, (4, 10), 4)


def warum(): w, h = CH['warum'][2:4]; return drips(over(text(w, h, 'WARUM?', 'Inkfree.ttf', 178, (w / 2, 150), (26, 26, 30, 255), 9, None, 4, 2.2), text(w, h, 'seit 1961', 'Inkfree.ttf', 84, (w * .66, 292), (168, 34, 34, 255), 3, None, 3, 1.6)), (26, 26, 30, 230), 7, 11, (18, 70))


def heart():
    w, h = CH['heart'][2:4]; t = np.linspace(0, 2 * np.pi, 80); x = 16 * np.sin(t) ** 3; y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t); o = canvas(w, h); d = ImageDraw.Draw(o); p = [((w / 2 + a * 9.4) * S, (h * .46 - b * 9.4) * S) for a, b in zip(x, y)]; d.line(p + p[:2], fill=(196, 34, 44, 255), width=15 * S, joint='curve'); o = spray(o, 2.4)
    return drips(over(over(o, text(w, h, 'Anke', 'Inkfree.ttf', 76, (w / 2, 126), (28, 28, 34, 255), 3)), text(w, h, '+ Jens', 'Inkfree.ttf', 72, (w / 2, 200), (28, 28, 34, 255), 3)), (196, 34, 44, 230), 3, 13, (14, 44))


def hands():
    """hand prints of all sizes, everybody's own colour"""
    w, h = CH['hands'][2:4]; o = canvas(w, h); r = np.random.default_rng(21)
    for k, c in enumerate(((198, 48, 42), (44, 96, 168), (232, 186, 48), (52, 128, 74), (222, 116, 44), (44, 96, 168), (198, 48, 42), (240, 236, 224))):
        one = canvas(w, h); d = ImageDraw.Draw(one); s = r.uniform(.62, 1.0); cx, cy = 60 + (k % 4) * 78 + r.uniform(-12, 12), 100 + (k // 4) * 142 + r.uniform(-16, 16); mir = r.choice((-1, 1)); d.ellipse([v * S for v in (cx - 24 * s, cy - 22 * s, cx + 24 * s, cy + 30 * s)], fill=(*c, 255))
        for a, l, th in ((-22, 56, 12), (-7, 64, 13), (8, 60, 12), (23, 48, 11), (62 * mir, 42, 13)): u, v = math.sin(math.radians(a)), -math.cos(math.radians(a)); d.line([q * S for q in (cx + u * 18 * s, cy + v * 14 * s, cx + u * l * s, cy + v * l * s)], fill=(*c, 255), width=int(th * s * S)); d.ellipse([q * S for q in (cx + u * l * s - th * s / 2, cy + v * l * s - th * s / 2, cx + u * l * s + th * s / 2, cy + v * l * s + th * s / 2)], fill=(*c, 255))
        o = over(o, one.rotate(r.uniform(-24, 24), center=(cx * S, cy * S)))
    return spray(o, .8)


def year(): w, h = CH['year'][2:4]; return drips(over(text(w, h, 'Wie lange', 'segoeprb.ttf', 96, (w / 2, 96), (36, 84, 152, 255), 3, None, 2, 1.6), text(w, h, 'noch?', 'segoeprb.ttf', 128, (w * .52, 220), (36, 84, 152, 255), 4, None, -3, 1.8)), (36, 84, 152, 220), 5, 15, (16, 60))


def weg(): w, h = CH['weg'][2:4]; return drips(text(w, h, 'MAUER WEG!', 'arialbd.ttf', 142, (w / 2, 150), (178, 30, 34, 255), 3, None, 1.5, 2.0), (178, 30, 34, 235), 10, 17, (24, 110))


def white():
    """whitewash with a ragged lower edge, roller marks, rust from the joints, the number of the section"""
    w, h = CH['white'][2:4]; n, m = noise(h, w, 90, 31, 4, .6), noise(h, w, 14, 32, 3, .6); v = np.linspace(0, 1, h)[:, None]; u = np.linspace(0, 1, w)[None]; col = np.broadcast_to(MP.rgb('d3d1c6'), (h, w, 3)) * (.88 + .20 * n)[..., None]; roll = np.cos(u * w / 92 * 2 * np.pi) * .5 + .5; col = col * (1 - .05 * roll ** 6)[..., None]
    e = np.minimum(u, 1 - u) * 14; a = step(.30, .52, n * .55 + m * .45 + (1 - v) * .25 + .10) * step(0, .5, e - m * .6) * step(.0, .10, 1 - v - m * .16) * step(0, .05, v - m * .05); rust = np.zeros((h, w)); r = np.random.default_rng(4)
    for x in r.uniform(.04, .96, 9): k = np.exp(-((u - x) * w / r.uniform(6, 16)) ** 2) * step(0, .1, v - r.uniform(0, .3)) * (1 - v); rust = np.maximum(rust, k * r.uniform(.4, .9))
    col = mix(col, np.broadcast_to(MP.rgb('7a4a2c'), col.shape), np.clip(rust * (.6 + .6 * m), 0, .8)); im = Image.new('L', (w, h)); ImageDraw.Draw(im).text((w * .80, h * .40), '17 / 3', font=ImageFont.truetype(F + 'STENCIL.TTF' if os.path.exists(F + 'STENCIL.TTF') else F + 'arialbd.ttf', 170), fill=255, anchor='mm'); t = np.asarray(im) / 255.0 * step(.2, .4, m * .5 + n * .5); col = mix(col, np.broadcast_to(MP.rgb('2b2a28'), col.shape), t); a = np.maximum(a, t)
    return np.dstack([col, a])


def sheet():
    W, H = SHEET; C, A = np.full((H, W, 3), .5, 'f4'), np.zeros((H, W), 'f4')
    for k, (x, y, w, h, _) in CH.items():
        g = globals()[k]()
        if isinstance(g, Image.Image): g = np.asarray(g.resize((w, h), Image.LANCZOS), 'f4') / 255; al = g[..., 3:]; col = g[..., :3]; g = np.dstack([col, al[..., 0]])
        n, m = noise(h, w, 34, 7 + x + y, 4, .6), noise(h, w, 6, 9 + x + y, 3, .7); a = g[..., 3] * (1 if k == 'white' else step(.16, .34, n * .5 + m * .5)); a[:3] = a[-3:] = 0; a[:, :3] = a[:, -3:] = 0       # flaked: 26 winters
        c = g[..., :3] * (.84 + .26 * n)[..., None]; C[y:y + h, x:x + w] = mix(c, np.broadcast_to(c.mean(-1, keepdims=True), c.shape), .16) * .92; A[y:y + h, x:x + w] = a
    d = ADD + '/' + REL + '/tex'; os.makedirs(d, exist_ok=True); im = Image.fromarray((np.clip(C, 0, 1) * 255).astype('u1')); al = Image.fromarray((np.clip(A, 0, 1) * 255).astype('u1')); bg = im.copy()
    for r in (4, 16): bg = Image.composite(im, bg.filter(ImageFilter.GaussianBlur(r)), al.point(lambda v: 255 if v > 40 else 0))      # colour runs on under the edge, no grey rim
    bg.save(d + '/cf_wallart_color.png'); al.save(d + '/cf_wallart_mask.png'); n = np.zeros((64, 64, 3), 'u1'); n[..., :] = (128, 128, 255); Image.fromarray(n).save(d + '/cf_wallart_normal.png'); Image.new('L', (64, 64), 214).save(d + '/cf_wallart_rough.png'); Image.new('L', (64, 64), 255).save(d + '/cf_wallart_ao.png')
    p = Image.new('RGB', SHEET, (150, 148, 142)); p.paste(im, mask=al); p.resize((1024, 1024)).save(OUT + '/sheet.jpg', quality=90)
    import modelio; t = REL + '/tex/cf_wallart_%s.png'; modelio.write_vmat(ADD, REL + '/cf_wallart.vmat', {k: t % k for k in ('color', 'normal', 'rough', 'ao')}, 'mg_coldfront: paint on the border wall (tools/make_wallart.py, AI-generated)', alpha=t % 'mask', backfaces=False, extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "concrete"', '}'])


def models():
    import modelio; d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); J = {}
    for k, (x, y, w, h, wide) in CH.items():
        high = wide * h / w; ms = []; J[k] = dict(w=wide, h=round(high, 1), tris=[])
        for q, g in enumerate((4, 2, 1)):
            L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']; f = lambda s, t: (-(s - .5) * wide, .35, (.5 - t) * high, (x + 1 + s * (w - 2)) / SHEET[0], 1 - (y + 1 + t * (h - 2)) / SHEET[1])
            for i in range(g):
                a, b, c, e = f(i / g, 0), f((i + 1) / g, 0), f((i + 1) / g, 1), f(i / g, 1)
                for tri in ((a, e, c), (a, c, b)): L.append('cf_wallart'); L += ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (p[1], -p[0], p[2], 1, 0, 0, p[3], p[4]) for p in tri]
            n = 'cf_wa_%s_lod%d' % (k, q); ms.append(n); open('%s/%s.smd' % (d, n), 'w', newline='\n').write('\n'.join(L + ['end']) + '\n'); J[k]['tris'].append(2 * g)
        n = 'cf_wa_%s_hull0' % k; modelio.write_hull_smd('%s/%s.smd' % (d, n), [np.array([(a, b, c) for a in (-wide / 2, wide / 2) for b in (0, 1) for c in (-high / 2, high / 2)], float)]); open('%s/cf_wa_%s.vmdl' % (d, k), 'w', newline='\n').write(modelio.vmdl_text('cf_wa_' + k, REL, ms, [('cf_wallart.vmat', REL + '/cf_wallart.vmat')], [n], surface='concrete', lod_thresholds=[v / modelio.LOD_SCALE for v in (0, 30, 80)]))
    json.dump(J, open(OUT + '/wallart.json', 'w'), indent=1); print(J)


if __name__ == '__main__': sheet(); models()
