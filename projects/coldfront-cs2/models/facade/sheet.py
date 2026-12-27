"""sheet.py: the one picture set of the house fronts of mg_coldfront (cf_front): iron, rust, ice, bare brick, undercoat, firewood, barrel staves, sacking, enamel signs, notices, numbers, grates.

  python models/facade/sheet.py [--out F:/CS2Offload/coldfront_work_20261228/front/addon] [--pic preview.jpg]     writes cf_front_{color,normal,rough,metal,ao,mask}.png, cf_front.vmat

2,048 x 2,048. Strips run the full width and repeat along U; cells do not. Everything else on a house front (sandstone, zinc, timber, tiles, boards, window wood) comes from the houses' own picture cf_house_b.
Every name on the signs is invented. AI-generated (Claude) for skink52. Not compiled when written."""
import argparse, importlib.util, os, sys
import numpy as np
N = 2048; PAD = 6; OUT = os.environ.get('COLDFRONT_FRONT', 'F:/CS2Offload/coldfront_work_20261228/front') + '/addon'; REL = 'materials/coldfront/front'

# strip: (y, height px, px a unit along U, px a unit along V)
STRIPS = {
    'iron': (0, 64, 8, 8), 'rust': (64, 64, 8, 8), 'steel': (128, 64, 8, 8), 'ice': (192, 64, 6, 6), 'bark': (256, 80, 8, 8), 'stave': (336, 96, 10, 10), 'burlap': (432, 80, 8, 8),
    'canvas': (512, 80, 8, 8), 'brass': (592, 32, 8, 8), 'lack': (624, 48, 8, 8), 'concrete': (672, 96, 6, 6), 'coal': (768, 48, 8, 8), 'milkglass': (816, 24, 8, 8), 'porcelain': (840, 24, 8, 8),
    'split': (864, 64, 8, 8), 'brick': (928, 288, 6.4, 6.4), 'coat': (1216, 256, 6, 6)}
# cell: (x, y, w, h) in pixels
CELLS = {'log%d' % i: (i * 96, 1472, 96, 96) for i in range(4)}
CELLS.update({'grate': (384, 1472, 256, 96), 'gully': (640, 1472, 96, 96), 'cellar0': (736, 1472, 192, 96), 'cellar1': (928, 1472, 192, 96), 'vent': (1120, 1472, 80, 48), 'dark': (1120, 1520, 40, 48), 'bell': (1160, 1520, 40, 48),
              'letter': (1200, 1472, 96, 72), 'meter': (1296, 1472, 96, 128), 'roofsnow': (1392, 1472, 160, 96), 'private': (1552, 1472, 160, 96), 'lamp': (1200, 1544, 24, 24), 'hot': (1224, 1544, 24, 24)})
CELLS['height'] = (1712, 1472, 180, 84); CELLS.update(log4=(1892, 1472, 96, 96), log5=(1796, 1700, 96, 96), log6=(1900, 1700, 96, 96)); CELLS.update({'no%d' % i: (i % 12 * 80, 1568 + i // 12 * 60, 80, 60) for i in range(48)})
STREETS = ('Marktplatz', 'Kapellengasse', 'Mühlgasse', 'Ringstraße', 'Torgasse', 'Salzgasse'); CELLS.update({'street%d' % i: (1008 + i % 4 * 256, 1616 + i // 4 * 56, 248, 52) for i in range(6)})
TRADES = ('inn', 'chemist', 'baker', 'smith', 'saddler', 'weaver', 'office', 'customs'); CELLS.update({'sign_' + k: (i * 224, 1824, 220, 220) for i, k in enumerate(TRADES)})
ADS = ('beer', 'coffee', 'soap', 'coalad'); CELLS.update({'ad_' + k: (960 + i * 144, 1728 - 0, 136, 92) for i, k in enumerate(ADS)}); CELLS['notice'] = (1792, 1824, 252, 220); CELLS['farm'] = (1552, 1728, 240, 92)
TINTED = ('lack', 'letter')                                      # these take the house's own paint colour


def uv(name, u, v, u0=0.0):
    """strip: units along and up; -> (u, v down the picture)"""
    y, h, pu, pv = STRIPS[name]; v = min(max(v, 0.0), (h - 2 * PAD) / pv); return (u + u0) * pu / N, (y + h - PAD - v * pv) / N


def cuv(name, fu, fv, e=1.5): x, y, w, h = CELLS[name]; return (x + e + fu * (w - 2 * e)) / N, (y + h - e - fv * (h - 2 * e)) / N


def strip_h(name): y, h, pu, pv = STRIPS[name]; return (h - 2 * PAD) / pv


# ---------------------------------------------------------------- painting
class Paint:
    def __init__(self):
        self.c = np.full((N, N, 3), .35, 'f4'); self.h = np.zeros((N, N), 'f4'); self.r = np.full((N, N), .8, 'f4'); self.m = np.zeros((N, N), 'f4'); self.k = np.zeros((N, N), 'f4'); self.ao = np.ones((N, N), 'f4')

    def put(self, box, col, h=0.0, r=.8, m=0.0, k=0.0, ao=1.0):
        x, y, w, q = box; s = (slice(y, y + q), slice(x, x + w)); self.c[s] = np.clip(col, 0, 1)
        for a, v in ((self.h, h), (self.r, r), (self.m, m), (self.k, k), (self.ao, ao)): a[s] = v


def noise(w, h, cx, cy, seed, octaves=4, wrap=True):
    """smooth noise 0..1 of w x h, cells of cx x cy pixels; repeats in x"""
    from PIL import Image
    g = np.random.default_rng(seed); out = np.zeros((h, w)); amp = 1.0; tot = 0.0
    for o in range(octaves):
        nx, ny = max(2, int(round(w / cx * 2 ** o))), max(2, int(round(h / cy * 2 ** o)) + 1)
        if nx > w or ny > h * 2: break
        a = g.random((ny, nx)); a = np.concatenate([a[:, -2:], a, a[:, :2]], 1); k = w / nx; im = Image.fromarray((a * 255).astype('uint8')).resize((int(round((nx + 4) * k)), h), Image.BICUBIC)
        b = np.asarray(im, float)[:, int(round(2 * k)):int(round(2 * k)) + w] / 255; out += amp * b; tot += amp; amp *= .55
    return out / tot


ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); C = lambda *a: np.array(a, float)
def mix(a, b, t): t = np.asarray(t)[..., None] if np.ndim(t) else t; return a * (1 - t) + b * t


def strips(P):
    def box(n): y, h, *_ = STRIPS[n]; return (0, y, N, h)
    def grid(n): y, h, *_ = STRIPS[n]; return np.meshgrid(np.arange(N), np.arange(h))
    def edge(n): X, Y = grid(n); h = STRIPS[n][1]; return np.minimum(Y, h - 1 - Y)
    # wrought iron, painted black long ago; rust comes through at the edges
    for n, seed, base, share in (('iron', 3, C(.075, .078, .08), .30), ('rust', 5, C(.20, .105, .06), .85), ('steel', 7, C(.30, .32, .31), .16)):
        h = STRIPS[n][1]; a, b, c = noise(N, h, 90, 40, seed), noise(N, h, 16, 14, seed + 1), noise(N, h, 5, 5, seed + 2, 2); t = ss(1 - share - .12, 1 - share + .12, a * .55 + b * .45 + .12 * ss(8, 0, edge(n)))
        ru = mix(C(.23, .11, .055), C(.42, .20, .085), c); P.put(box(n), mix(base * (1 + .5 * (c[..., None] - .5)), ru, t), h=.5 * t * c + .15 * b, r=.52 + .36 * t, m=(.55 if n == 'iron' else .8) * (1 - t))
    h = STRIPS['ice'][1]; a, b = noise(N, h, 70, 30, 11), noise(N, h, 20, 60, 12); P.put(box('ice'), mix(C(.50, .58, .62), C(.80, .85, .87), .6 * a + .4 * b), h=.8 * a + .3 * b, r=.16 + .3 * ss(.5, .8, b))
    # bark: long plates with cracks
    h = STRIPS['bark'][1]; a, b = noise(N, h, 90, 9, 21), noise(N, h, 24, 5, 22); cr = ss(.40, .52, a * .6 + b * .4); P.put(box('bark'), mix(C(.085, .065, .05), C(.33, .275, .215), cr * (.6 + .5 * b)), h=2.2 * cr + .6 * b, r=.93)
    # staves run along U: grain along, joints every 4.2 u in V
    X, Y = grid('stave'); h = STRIPS['stave'][1]; w = 14.0; j = np.abs(((Y + 1) % (w * 2)) - 0.0); j = np.minimum(j, w * 2 - j); no = (Y // (w * 2)).astype(int); g = noise(N, h, 160, 3, 31) * .6 + noise(N, h, 40, 2, 32) * .4
    t = np.array([.92, 1.08, .84, 1.0, 1.12])[no % 5]; dk = noise(N, h, 120, 60, 33); P.put(box('stave'), mix(C(.115, .08, .055), C(.36, .265, .175), g)[...] * t[..., None] * (.72 + .5 * dk[..., None]) * (1 - .75 * ss(2.6, .3, j))[..., None], h=1.8 * ss(0, 3, j) + .5 * g, r=.80)
    # sacking: weave
    X, Y = grid('burlap'); h = STRIPS['burlap'][1]; q = .5 + .25 * np.sin(X * 2 * np.pi / 4) * np.cos(Y * np.pi / 2) + .25 * np.sin(Y * 2 * np.pi / 4); a = noise(N, h, 80, 30, 41); d = noise(N, h, 200, 60, 42); P.put(box('burlap'), mix(C(.27, .235, .17), C(.50, .45, .345), .5 * q + .5 * a) * (.7 + .5 * d[..., None]), h=.55 * q + .8 * a, r=.95)
    # rolled awning: faded stripes along U
    X, Y = grid('canvas'); h = STRIPS['canvas'][1]; s = ((X // 64) % 2)[..., None]; a = noise(N, h, 100, 20, 51); d = noise(N, h, 30, 60, 52); P.put(box('canvas'), (C(.60, .57, .49) * s + C(.30, .115, .095) * (1 - s)) * (.62 + .5 * a[..., None]) * (.8 + .3 * d[..., None]), h=.8 * a, r=.92)
    h = STRIPS['brass'][1]; a = noise(N, h, 40, 16, 61); P.put(box('brass'), mix(C(.22, .165, .075), C(.52, .40, .18), a), h=.2 * a, r=.42 + .2 * a, m=.85)
    # white oil paint, takes the house's colour; chipped to grey wood
    h = STRIPS['lack'][1]; a, b = noise(N, h, 60, 18, 71), noise(N, h, 9, 5, 72, 3); t = ss(.66, .74, .55 * a + .45 * b + .16 * ss(6, 0, edge('lack'))); P.put(box('lack'), mix(C(.86, .86, .84) * (.86 + .2 * a[..., None]), C(.30, .255, .20), t), h=.5 * (1 - t), r=.55 + .35 * t, k=1 - t)
    h = STRIPS['concrete'][1]; a, b, c = noise(N, h, 160, 90, 81), noise(N, h, 14, 14, 82), noise(N, h, 3, 3, 83, 1); P.put(box('concrete'), mix(C(.33, .325, .305), C(.52, .515, .485), .55 * a + .3 * b + .15 * c), h=.6 * b + .35 * c, r=.93)
    h = STRIPS['coal'][1]; a, b = noise(N, h, 12, 12, 91), noise(N, h, 5, 5, 92, 2); P.put(box('coal'), mix(C(.02, .02, .022), C(.115, .115, .12), a * b * 1.6), h=3 * a, r=.45 + .3 * b)
    P.put(box('milkglass'), C(.80, .78, .70) * (.9 + .15 * noise(N, 24, 50, 12, 95)[..., None]), r=.25); P.put(box('porcelain'), C(.78, .78, .74) * (.85 + .2 * noise(N, 24, 30, 12, 96)[..., None]), r=.2)
    # split firewood: pale, long fibres
    h = STRIPS['split'][1]; g = noise(N, h, 200, 3, 101) * .6 + noise(N, h, 50, 2, 102) * .4; d = noise(N, h, 90, 50, 103); P.put(box('split'), mix(C(.26, .19, .125), C(.56, .44, .30), g) * (.75 + .4 * d[..., None]), h=1.1 * g, r=.86)
    # old hand-made brick behind the render: soft arrises, sandy joints partly washed out
    X, Y = grid('brick'); h = STRIPS['brick'][1]; bw, bh = 64.0, 20.571; row = (Y // bh).astype(int); g = np.random.default_rng(111); wob = noise(N, h, 26, 12, 112) - .5; xo = (X + (row % 2) * bw / 2 + wob * 5) % N; col = (xo // bw).astype(int); dx = xo % bw; dy = (Y + wob * 4) % bh; e = np.minimum(np.minimum(dx, bw - dx), np.minimum(dy, bh - dy))
    tone = g.random((32, 40))[row % 32, col % 40]; hue = g.random((32, 40))[row % 32, col % 40]; f = noise(N, h, 9, 7, 113); br = mix(mix(C(.36, .155, .10), C(.56, .29, .18), tone), C(.25, .15, .125), ss(.78, .95, hue)) * (.72 + .5 * f[..., None]); mo = C(.52, .47, .385) * (.7 + .5 * noise(N, h, 6, 6, 114)[..., None]); t = ss(1.3, 3.6, e + 2.0 * (f - .5)); wash = noise(N, h, 120, 60, 115)
    P.put(box('brick'), mix(mo * (.62 + .5 * wash[..., None]), br, t), h=3.2 * t * (.8 + .3 * tone) + .8 * f - 1.0 * wash * (1 - t), r=.93, ao=.62 + .38 * t)
    # scratched undercoat: grey lime with straw and comb marks
    X, Y = grid('coat'); h = STRIPS['coat'][1]; a, b = noise(N, h, 120, 80, 121), noise(N, h, 10, 8, 122); k = .5 + .5 * np.sin((Y + 14 * noise(N, h, 90, 50, 123)) * 2 * np.pi / 11); P.put(box('coat'), mix(C(.40, .365, .31), C(.60, .56, .485), .5 * a + .35 * b + .15 * k), h=1.1 * k * ss(.35, .6, a) + .9 * b, r=.95)
    for n, (y, h, *_ ) in STRIPS.items():                        # the pad repeats the edge
        for A in (P.c, P.h, P.r, P.m, P.k, P.ao): A[y:y + 3] = A[y + 3]; A[y + h - 3:y + h] = A[y + h - 4]


def cells(P):
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    F = 'C:/Windows/Fonts/'; font = lambda n, s: ImageFont.truetype(F + n + '.ttf', s); S = 3
    def fit(d, t, n, w, s):                                       # the largest size that fits a width
        while s > 8 and d.textlength(t, font(n, s)) > w: s -= 2
        return font(n, s)
    def lay(name, im, h=0.0, r=.8, m=0.0, k=0.0, old=.4, chips=0.0, seed=0, ao=1.0, rustc=(.27, .12, .055)):
        x, y, w, q = CELLS[name]; a = np.asarray(im.convert('RGB').resize((w, q), Image.LANCZOS), float) / 255; a = np.clip(a, 0, 1) ** 1.0; g = noise(w, q, 40, 40, 200 + seed, 4, False); a = a * (1 - old * .55 * g[..., None]); X, Y = np.meshgrid(np.arange(w), np.arange(q)); e = np.minimum(np.minimum(X, w - 1 - X), np.minimum(Y, q - 1 - Y)); a = a * (1 - .35 * old * np.exp(-e / 7.0))[..., None]
        if chips:                                                 # enamel burst off to rust, first at the edge
            t = ss(.70, .76, noise(w, q, 15, 15, 300 + seed, 3, False) * .8 + chips * np.exp(-e / 6.0)); a = mix(a, C(*rustc), t); r = r + (.9 - r) * t; h = h - 1.0 * t; run = ss(.6, .95, noise(w, q, 6, 90, 400 + seed, 2, False)) * .35; a = mix(a, C(.30, .16, .08), run * .5)
        P.put((x, y, w, q), a, h, r, m, k, ao)
    def new(name, col): x, y, w, q = CELLS[name]; im = Image.new('RGB', (w * S, q * S), col); return im, ImageDraw.Draw(im), w * S, q * S
    # sawn ends of logs: rings, a check, bark at the rim
    s_ = importlib.util.spec_from_file_location('cf_make_props', os.path.dirname(os.path.abspath(__file__)) + '/../../tools/make_props.py'); MP = importlib.util.module_from_spec(s_); s_.loader.exec_module(MP)      # the same seven kinds of wood as the outside stacks
    for i in range(7): x, y, w, q = CELLS['log%d' % i]; c, h_ = MP.rings(w * 2, 500 + i * 7, **MP.ENDS[i]); a = np.asarray(Image.fromarray((np.clip(c, 0, 1) * 255).astype('uint8')).resize((w, q), Image.LANCZOS), 'f4') / 255; P.put((x, y, w, q), a, h_[::2, ::2] * .6, .88)
    # grates over dark
    for n, step, bar in (('grate', 16, 5), ('gully', 16, 6)):
        x, y, w, q = CELLS[n]; X, Y = np.meshgrid(np.arange(w), np.arange(q)); b = (X % step) < bar; fr = (np.minimum(np.minimum(X, w - 1 - X), np.minimum(Y, q - 1 - Y)) < 9) | (np.abs(Y - q / 2) < 3) | (n == 'gully') & ((Y % 24) < 5); on = (b | fr).astype(float); f = noise(w, q, 9, 9, 540, 3, False); c = mix(C(.012, .012, .014), mix(C(.15, .10, .075), C(.32, .19, .11), f), on); P.put((x, y, w, q), c, 5 * on + .5 * f, .75, .5 * on, 0, .35 + .65 * on)
    # cellar windows: dusty panes; boards
    im, d, w, h = new('cellar0', (18, 21, 24)); d.rectangle((0, 0, w, h), outline=(96, 90, 78), width=20); d.rectangle((w / 2 - 9, 0, w / 2 + 9, h), fill=(104, 98, 84)); d.polygon([(30, 24), (190, 24), (60, h - 24), (30, h - 24)], fill=(38, 44, 48)); d.polygon([(w - 180, 24), (w - 60, 24), (w - 200, h - 24), (w - 260, h - 24)], fill=(34, 40, 44)); d.line([(w * .62, 24), (w * .72, h * .5), (w * .66, h - 24)], fill=(110, 118, 120), width=2); lay('cellar0', im, r=.35, old=.5, seed=1)
    im, d, w, h = new('cellar1', (10, 10, 11))
    for i in range(5): y0 = 6 + i * h / 5; q = ((116, 98, 74), (92, 80, 62), (128, 108, 82), (84, 72, 56), (110, 96, 76))[i]; o = (3, -5, 2, 6, -3)[i]; d.polygon([(0, y0 + o), (w, y0 - o), (w, y0 + h / 5 - 9 - o), (0, y0 + h / 5 - 9 + o)], fill=q); [d.ellipse((a, y0 + h / 10 - 8, a + 9, y0 + h / 10 + 1), fill=(48, 34, 26)) for a in (24, w - 34)]; [d.line([(0, y0 + v), (w, y0 + v + o)], fill=tuple(int(c * .8) for c in q), width=2) for v in (14, 27, 41)]
    lay('cellar1', im, r=.88, old=.7, seed=2)
    im, d, w, h = new('vent', (150, 88, 62)); [d.rounded_rectangle((18 + (i % 4) * 54, 16 + (i // 4) * 58, 18 + (i % 4) * 54 + 38, 16 + (i // 4) * 58 + 48), 6, fill=(16, 14, 13)) for i in range(8)]; lay('vent', im, r=.9, old=.6, seed=3)
    P.put(CELLS['dark'], C(.012, .012, .013), r=.9); P.put(CELLS['lamp'], C(.85, .78, .60), r=.3); P.put(CELLS['hot'], C(.9, .82, .62), r=.3)
    im, d, w, h = new('bell', (196, 168, 96)); d.rectangle((0, 0, w, h), fill=(150, 122, 62)); d.rectangle((8, 8, w - 8, h - 8), outline=(98, 76, 36), width=4); d.ellipse((w / 2 - 26, 22, w / 2 + 26, 74), fill=(86, 68, 34)); d.ellipse((w / 2 - 15, 32, w / 2 + 13, 60), fill=(226, 222, 208)); d.rectangle((20, 92, w - 20, 126), fill=(226, 220, 200)); d.text((w / 2, 109), 'Glocke', font=font('georgiab', 21), fill=(40, 34, 28), anchor='mm'); lay('bell', im, r=.4, m=.4, seed=4)
    im, d, w, h = new('letter', (232, 232, 228)); d.rectangle((4, 4, w - 4, h - 4), outline=(150, 150, 146), width=6); d.rectangle((36, 30, w - 36, 60), fill=(170, 170, 166)); d.rectangle((44, 40, w - 44, 50), fill=(16, 16, 16)); d.text((w / 2, 128), 'BRIEFE', font=font('georgiab', 44), fill=(120, 120, 116), anchor='mm'); d.ellipse((w / 2 - 9, h - 40, w / 2 + 9, h - 22), fill=(40, 38, 34)); lay('letter', im, r=.5, k=1.0, chips=.35, seed=5)
    im, d, w, h = new('meter', (104, 110, 104)); d.rectangle((8, 8, w - 8, h - 8), outline=(66, 70, 66), width=6); d.rounded_rectangle((60, 50, w - 60, 190), 12, fill=(22, 24, 26), outline=(140, 142, 136), width=7); d.rectangle((84, 84, w - 84, 118), fill=(222, 218, 202)); d.text((w / 2, 101), '0 4 7 1 9', font=font('arialbd', 24), fill=(20, 20, 20), anchor='mm'); d.ellipse((w / 2 - 34, 132, w / 2 + 34, 166), outline=(160, 160, 150), width=5); d.polygon([(w / 2, 226), (w / 2 + 52, 318), (w / 2 - 52, 318)], fill=(222, 186, 40), outline=(20, 20, 20)); d.line([(w / 2 + 5, 246), (w / 2 - 12, 280), (w / 2 + 10, 278), (w / 2 - 6, 308)], fill=(20, 20, 20), width=7); lay('meter', im, r=.55, m=.2, chips=.25, seed=6)
    def plate(name, col, ink, lines, n='georgiab', edge=None, chips=.45, seed=0, r=.22):
        im, d, w, h = new(name, col); e = edge or ink; m = max(6, int(h * .035)); d.rounded_rectangle((m, m, w - m, h - m), int(h * .06), outline=e, width=max(4, int(h * .018))); y = 0
        for t, s, f in lines: d.text((w / 2, h * f), t, font=fit(d, t, n, w - 6 * m, int(h * s)), fill=ink, anchor='mm')
        for a, b in ((2.4, 2.4), (w / m - 2.4, 2.4), (2.4, h / m - 2.4), (w / m - 2.4, h / m - 2.4)): d.ellipse((a * m - 5, b * m - 5, a * m + 5, b * m + 5), fill=(60, 50, 44))
        lay(name, im, r=r, chips=chips, seed=seed); return
    plate('roofsnow', (226, 196, 60), (28, 26, 24), [('Vorsicht', .24, .24), ('Dachlawinen', .24, .52), ('Eiszapfen!', .20, .79)], 'arialbd', seed=11); plate('private', (222, 220, 210), (150, 26, 22), [('Unbefugten ist der', .15, .24), ('ZUTRITT', .28, .50), ('verboten', .18, .78)], 'arialbd', seed=12)
    plate('height', (232, 230, 222), (24, 24, 24), [('3,6 m', .66, .52)], 'arialbd', edge=(170, 26, 22), seed=13)
    g = np.random.default_rng(9); nums = [1 + i for i in range(48)]
    for i in range(48): plate('no%d' % i, (24, 44, 92), (232, 232, 226), [(str(nums[i]), .62, .52)], seed=20 + i, chips=.38)
    for i, t in enumerate(STREETS): plate('street%d' % i, (24, 46, 94), (232, 232, 226), [(t, .56, .5)], seed=70 + i, chips=.3)
    plate('ad_beer', (28, 74, 46), (236, 214, 140), [('Salzgraf', .36, .30), ('BRÄU', .30, .66)], 'timesbi', seed=81); plate('ad_coffee', (150, 34, 26), (240, 226, 190), [('Trinkt', .18, .18), ('Kolberts', .28, .44), ('MALZKAFFEE', .22, .76)], seed=82); plate('ad_soap', (222, 214, 186), (26, 60, 104), [('Reiher', .36, .32), ('KERNSEIFE', .22, .70)], seed=83); plate('ad_coalad', (34, 34, 36), (232, 190, 60), [('Kohlen', .34, .28), ('Holz · Briketts', .22, .68)], seed=84)
    plate('farm', (206, 196, 168), (52, 42, 32), [('Gutshof', .32, .30), ('Milch · Eier · Kartoffeln', .22, .70)], seed=85, r=.7, chips=.2)
    # trade signs: painted tin, picture and name
    def sign(k, col, ink, top, bottom, pic, seed):
        im, d, w, h = new('sign_' + k, col); m = 16; d.rounded_rectangle((m, m, w - m, h - m), 40, outline=ink, width=9); d.rounded_rectangle((m + 18, m + 18, w - m - 18, h - m - 18), 30, outline=ink, width=3); d.text((w / 2, h * .19), top, font=fit(d, top, 'OLDENGL' if k in ('inn', 'baker') else 'georgiab', w * .74, int(h * .16)), fill=ink, anchor='mm'); d.text((w / 2, h * .83), bottom, font=fit(d, bottom, 'georgiab', w * .74, int(h * .12)), fill=ink, anchor='mm'); pic(d, w / 2, h * .51, h * .19, ink); lay('sign_' + k, im, r=.45, chips=.35, seed=seed)
    def p_inn(d, x, y, q, i): d.polygon([(x - q, y + q * .95), (x - q * .25, y - q * .7), (x, y - q * .35), (x + q * .35, y - q), (x + q * 1.1, y + q * .95)], fill=(228, 226, 216)); d.polygon([(x - q * .25, y - q * .7), (x, y - q * .35), (x - q * .5, y + q * .1)], fill=(180, 184, 186)); d.line([(x - q * 1.1, y + q), (x + q * 1.15, y + q)], fill=i, width=9)
    def p_chem(d, x, y, q, i): d.polygon([(x - q * .7, y - q * .2), (x + q * .7, y - q * .2), (x + q * .42, y + q * .85), (x - q * .42, y + q * .85)], fill=i); d.rectangle((x - q * .85, y - q * .34, x + q * .85, y - q * .16), fill=i); d.line([(x + q * .1, y - q * .3), (x + q * .75, y - q * 1.05)], fill=i, width=22); d.rectangle((x - q * .6, y + q * .85, x + q * .6, y + q), fill=i)
    def p_bake(d, x, y, q, i): d.arc((x - q * 1.05, y - q * .75, x + q * .1, y + q * .65), 40, 330, fill=i, width=24); d.arc((x - q * .1, y - q * .75, x + q * 1.05, y + q * .65), 210, 140, fill=i, width=24); d.line([(x - q * .62, y + q * .85), (x + q * .35, y - q * .1)], fill=i, width=24); d.line([(x + q * .62, y + q * .85), (x - q * .35, y - q * .1)], fill=i, width=24)
    def p_smith(d, x, y, q, i): d.arc((x - q * .8, y - q, x + q * .8, y + q * .9), 120, 60, fill=i, width=30); d.rectangle((x - q * .62, y + q * .62, x - q * .24, y + q * .85), fill=i); d.rectangle((x + q * .24, y + q * .62, x + q * .62, y + q * .85), fill=i)
    def p_sadd(d, x, y, q, i): d.pieslice((x - q, y - q * 1.0, x + q, y + q * .9), 200, 340, fill=i); d.polygon([(x - q * .5, y - q * .25), (x + q * .5, y - q * .25), (x + q * .34, y + q * .75), (x - q * .34, y + q * .75)], fill=i); d.ellipse((x - q * .2, y + q * .7, x + q * .2, y + q * 1.02), outline=i, width=9)
    def p_weav(d, x, y, q, i): d.polygon([(x - q * 1.2, y), (x - q * .4, y - q * .36), (x + q * .4, y - q * .36), (x + q * 1.2, y), (x + q * .4, y + q * .36), (x - q * .4, y + q * .36)], fill=i); d.rectangle((x - q * .4, y - q * .15, x + q * .4, y + q * .15), fill=(212, 204, 180)); [d.line([(x - q * .4 + k * q * .1, y - q * .15), (x - q * .4 + k * q * .1, y + q * .15)], fill=i, width=4) for k in range(9)]
    def p_text(t):
        def f(d, x, y, q, i):
            for k, a in enumerate(t): d.text((x, y + (k - (len(t) - 1) / 2) * q * .72), a, font=fit(d, a, 'georgia', q * 3.0, int(q * .52)), fill=i, anchor='mm')
        return f
    sign('inn', (38, 58, 50), (226, 196, 112), 'Gasthof', 'Zum Salzgrafen', p_inn, 91); sign('chemist', (228, 222, 204), (140, 26, 22), 'Apotheke', 'und Arzt', p_chem, 92); sign('baker', (92, 44, 26), (232, 204, 140), 'Bäckerei', 'seit 1861', p_bake, 93); sign('smith', (44, 46, 50), (206, 202, 190), 'Schmiede', 'Hufbeschlag', p_smith, 94)
    sign('saddler', (110, 78, 44), (238, 220, 176), 'Sattler', 'Polsterei', p_sadd, 95); sign('weaver', (50, 66, 92), (226, 220, 200), 'Weberei', 'Leinen · Garn', p_weav, 96); sign('office', (214, 206, 182), (44, 40, 36), 'Amtshaus', 'im 1. Stock', p_text(('Sprechstunden', 'Mo. bis Fr.', '8 bis 12 Uhr')), 97); sign('customs', (210, 208, 198), (28, 52, 92), 'Zollamt', 'Abfertigung', p_text(('Halt!', 'Papiere und Waren', 'bereithalten')), 98)
    # notice board: papers one over the other
    im, d, w, h = new('notice', (98, 78, 54)); g = np.random.default_rng(77)
    for i, (x, y, a, b, c, t) in enumerate(((20, 24, 230, 320, (224, 216, 194), 'Bekanntmachung'), (276, 16, 210, 250, (206, 196, 170), 'Holzverkauf'), (506, 34, 226, 300, (228, 222, 206), 'Ausgangssperre'), (36, 366, 210, 260, (196, 178, 150), 'Viehmarkt'), (284, 290, 200, 330, (232, 226, 210), 'Sperrgebiet'), (520, 356, 196, 270, (214, 206, 184), 'Fahrplan'))):
        d.rectangle((x + 6, y + 6, x + a + 6, y + b + 6), fill=(52, 42, 30)); d.rectangle((x, y, x + a, y + b), fill=c); d.text((x + a / 2, y + 30), t, font=fit(d, t, 'georgiab', a - 24, 34), fill=(150, 28, 22) if i in (2, 4) else (40, 34, 30), anchor='mm'); k = y + 62
        while k < y + b - 26: d.line([(x + 18, k), (x + a - 18 - (g.integers(0, 60) if g.random() < .3 else 0), k)], fill=(96, 88, 78), width=4); k += 15 if g.random() > .15 else 30
        d.ellipse((x + a / 2 - 6, y + 4, x + a / 2 + 6, y + 16), fill=(120, 116, 110))
    lay('notice', im, r=.9, old=.5, seed=99)


def finish(P):
    H = P.h; gx = np.roll(H, -1, 1) - np.roll(H, 1, 1); gy = np.zeros_like(H); gy[1:-1] = H[2:] - H[:-2]; k = .55; n = np.stack([-gx * k, gy * k * 1.0, np.ones_like(H)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); return n


def vmat(out):
    t = REL + '/cf_front_'; L = ['// AI-generated (Claude) for skink52: keys as in cf_house_trim.vmat (models/houses/export.py)', 'Layer0', '{', '\tshader "csgo_complex.vfx"', '', '\tF_SPECULAR 1', '\tF_METALNESS_TEXTURE 1', '\tF_TINT_MASK 1']
    L += ['\tTextureColor "%scolor.png"' % t, '\tTextureNormal "%snormal.png"' % t, '\tTextureRoughness "%srough.png"' % t, '\tTextureMetalness "%smetal.png"' % t, '\tTextureAmbientOcclusion "%sao.png"' % t, '\tTextureTintMask "%smask.png"' % t, '\tg_vColorTint "[1.0000 1.0000 1.0000 0.000000]"', '\tg_flModelTintAmount "1.000"', '\tg_bFogEnabled "1"', '\tSystemAttributes', '\t{', '\t\tPhysicsSurfaceProperties "wood"', '\t}', '}']
    os.makedirs(out + '/' + REL, exist_ok=True); open(out + '/' + REL + '/cf_front.vmat', 'w', newline='\n').write('\n'.join(L) + '\n')


def build(out=OUT, pic=''):
    from PIL import Image
    P = Paint(); strips(P); cells(P); n = finish(P); d = out + '/' + REL; os.makedirs(d, exist_ok=True); g = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype('uint8'))
    g(P.c).save(d + '/cf_front_color.png'); g(n * .5 + .5).save(d + '/cf_front_normal.png')
    for k, a in (('rough', P.r), ('metal', P.m), ('ao', P.ao), ('mask', P.k)): g(a).save(d + '/cf_front_%s.png' % k)
    vmat(out)
    if pic: g(P.c).resize((1400, 1400), Image.LANCZOS).save(pic, quality=90)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--out', default=OUT); ap.add_argument('--pic', default=''); a = ap.parse_args(); build(a.out, a.pic)
