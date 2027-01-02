"""make_yard.py: the everyday things of mg_coldfront: playground, bus stop, garden plots, yard behind the flats, civil defence point, memorial, signposts, snow heaps. Geometry and pictures by code.

  python tools/make_yard.py all                  sheets, materials, models -> <out>/addon (addon form), <out>/yard.json (sizes, triangles), a check
  python tools/make_yard.py sheets|models|check|draw|sheet [names]      one step; draw -> <out>/look/<names>.jpg; q=1 or q=2 draws a distance mesh
Two materials of our own: cf_yard (worn paint, steel, sand, signs; one 2048 sheet, snow on what looks up, keys as the outside props) and cf_yard_cut (chain, wire, spokes, kale, fir: cut-outs, 2048).
Wood, stone, rust, zinc, glass and loose snow come from the sheets of tools/make_props.py, whose Mesh and drawing are used here. x = along the thing, y = across (its front looks to -y), z up from the ground.
All names of places on the signs are invented. AI-generated (Claude) for skink52. Checked offline, not compiled."""
import json, math, os, re, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_props as MP
from make_props import noise, mix, step, rgb, rusty, scratch, rng, rot, unit, nd, lum, N, PPU, Image, ImageDraw

OUT = os.environ.get('COLDFRONT_YARD', 'F:/CS2Offload/coldfront_extras_20261229/yard'); ADD = OUT + '/addon'; REL = 'models/coldfront/yard'
FONT = 'C:/Windows/Fonts/'
ARMS = (('Oberau', '7 km'), ('Salzgrund', '4 km'), ('Tarnwitz', '12 km'), ('Schacht I', '2 km'), ('Ellerkrug', '9 km'), ('Brackmund', '18 km'), ('Bahnhof', ''), ('Holderau', '15 km'))


def font(px, f='bahnschrift.ttf'):
    from PIL import ImageFont
    for q in (f, 'arialbd.ttf'):
        try: return ImageFont.truetype(FONT + q, px)
        except OSError: pass
    return ImageFont.load_default()


# ================================================================ pictures
class Sheet(MP.Sheet):
    def save(self):
        d = ADD + '/' + REL + '/tex'; os.makedirs(d, exist_ok=True)
        for k, v in dict(color=self.c, normal=self.n, rough=self.r, ao=self.a, height=self.h, metal=self.m).items():
            im = Image.fromarray(v); im = im.resize((N // 2, N // 2), Image.BOX) if k in ('ao', 'height', 'metal', 'rough') else im; im.save('%s/cf_yard_%s.png' % (d, k))


def worn(h, w, seed, mean, under, chips=.86, tile=True):
    """paint that children's hands and twenty winters went over: faded, chipped down to an older colour and to rust"""
    r, H = rusty(h, w, seed); a, b, big = noise(h, w, 34, seed + 1, 5, .66), noise(h, w, 11, seed + 2, 4, .65), noise(h, w, 260, seed + 3, 3); f = a * .62 + b * .38 + (big - .5) * .22
    old, chip = step(chips - .10, chips - .05, f), np.clip(step(chips, chips + .06, f) + scratch(h, w, seed + 4, 26) * .7 * (b > .5), 0, 1); near = nd.gaussian_filter(chip, 5, mode='wrap')
    p = np.broadcast_to(rgb(mean), (h, w, 3)) * (.80 + .30 * big)[..., None]; g = lum(p)[..., None]; p = mix(p, g * .55 + .30, .20 * noise(h, w, 90, seed + 5)); p = mix(p, np.broadcast_to(rgb(under), p.shape), old); p = mix(p, p * rgb('9a6a48') * 1.4, np.clip(near * .9, 0, .6))
    return mix(p, r, chip), (1 - chip) * 2.0 - old * .6 + H * chip * .4, .50 + .32 * chip + .1 * near, chip * .3


def plate(w, h, back, draw, seed, chips=.80, edge=None, ss=2):
    """enamel or painted sheet with letters: draw(D, k) paints at k times the size. Rust comes from the rim, from the screws and where stones hit"""
    im = Image.new('RGB', (w * ss, h * ss), back); D = ImageDraw.Draw(im)
    if edge: D.rectangle((5 * ss, 5 * ss, (w - 6) * ss, (h - 6) * ss), None, edge, 3 * ss)
    draw(D, ss); q = np.asarray(im.resize((w, h), Image.LANCZOS), 'f4') / 255; Y, X = np.mgrid[0:h, 0:w]; e = np.minimum(np.minimum(X, w - 1 - X), np.minimum(Y, h - 1 - Y)); r, H = rusty(h, w, seed)
    f = noise(h, w, 44, seed + 1, 5, .66) * .8 + .28 * np.clip(1 - e / 12, 0, 1); hit = np.zeros((h, w), 'f4'); R = rng(seed + 9)
    for x, y in ((14, 14), (w - 14, 14), (14, h - 14), (w - 14, h - 14)): hit = np.maximum(hit, np.clip(4.5 - np.hypot(X - x, Y - y), 0, 1))
    for _ in range(3): x, y, s = R.uniform(20, w - 20), R.uniform(12, h - 12), R.uniform(2, 7); hit = np.maximum(hit, np.clip(s - np.hypot(X - x, Y - y) + noise(h, w, 9, seed + 3, 2) * 3, 0, 1))
    chip = np.clip(step(chips, chips + .05, f) + hit, 0, 1); run = nd.gaussian_filter1d(np.pad(chip, ((26, 0), (0, 0)))[:h], 16, axis=0); q = q * (.80 + .20 * noise(h, w, 120, seed + 2))[..., None]; q = mix(q, q * rgb('a0704a') * 1.35, np.clip(run * 1.4, 0, .65)); return mix(q, r, chip), (1 - chip) * 1.6, .42 + .42 * chip, chip * .3


def fit(D, k, x, y, s, px, fill, most, f='bahnschrift.ttf', anchor='mm'):
    while D.textlength(s, font=font(px * k, f)) > most * k and px > 8: px -= 1
    D.text((x * k, y * k), s, fill, font=font(px * k, f), anchor=anchor)


def sheet_yard():
    S = Sheet('yard', '6a6560')
    for i, (n, m, u, c) in enumerate((('red', '9c2f25', 'c9a23e', .84), ('yellow', 'c9981f', 'a5a29a', .84), ('blue', '2f5380', '8fa0a8', .85), ('green', '3c5f44', '9a9a86', .86), ('cream', 'b8b19c', '7a8a86', .87))): q, H, r, me = worn(96, N, 11 + 10 * i, m, u, c); S.put(n, 0, i * 96, q, H, r, metal=me, tile=True)
    h, w = 256, 1024; g = noise(h, w, 14, 71, 4, .6, 9.0); n_ = noise(h, w, 200, 72, 4); q = np.broadcast_to(rgb('8f979b'), (h, w, 3)) * (.72 + .30 * g + .12 * n_)[..., None]; d = step(.62, .95, noise(h, w, 90, 73, 5, .6)); q = mix(q, np.broadcast_to(rgb('5a4a3c'), q.shape), d * .55); S.put('steel', 0, 480, q, g * 1.2 + scratch(h, w, 74, 90), .30 + .4 * d, metal=.7 * (1 - d), tile=True)
    g, f, l = noise(h, w, 5, 81, 3, .7), noise(h, w, 80, 82, 5), noise(h, w, 24, 83, 4); q = np.broadcast_to(rgb('a08758'), (h, w, 3)) * (.62 + .34 * g + .26 * f)[..., None]; s = step(.60, .78, f * .7 + l * .3); q = mix(q, np.broadcast_to(rgb('d3d7da'), q.shape), s * .85); S.put('sandpit', 1024, 480, q, g * 2 + l * 9 + s * 4, .93, tile=True)
    y = 736; black, white = (26, 26, 28), (232, 230, 220)
    def play(D, k):
        D.rectangle((0, 0, 384 * k, 70 * k), (34, 74, 128)); fit(D, k, 192, 37, 'Kinderspielplatz', 40, white, 340); fit(D, k, 192, 100, 'Benutzung auf eigene Gefahr.', 25, black, 340); fit(D, k, 192, 130, 'Für Kinder bis 12 Jahre.', 25, black, 340); fit(D, k, 192, 160, 'Hunde sind fernzuhalten.', 25, black, 340); fit(D, k, 192, 190, 'Eltern haften für ihre Kinder.', 25, black, 340); fit(D, k, 192, 226, 'Der Stadtrat', 19, (70, 70, 72), 340, 'georgiai.ttf')
    q, H, r, m = plate(384, 256, white, play, 101, .84, (34, 74, 128)); S.put('s_play', 0, y, q, H, r, metal=m)
    def bus(D, k): D.ellipse((3 * k, 3 * k, 253 * k, 253 * k), (222, 178, 38)); D.ellipse((3 * k, 3 * k, 253 * k, 253 * k), None, (30, 96, 62), 24 * k); fit(D, k, 128, 130, 'H', 176, (30, 96, 62), 200)
    q, H, r, m = plate(256, 256, (120, 112, 80), bus, 105, .88); S.put('s_bus', 384, y, q, H, r, metal=m)
    def times(D, k):
        D.rectangle((0, 0, 192 * k, 34 * k), (30, 96, 62)); fit(D, k, 96, 18, 'Fahrplan Winter 1987/88', 17, white, 180); fit(D, k, 96, 46, '4   Markt - Schacht I - Oberau', 13, black, 180); D.line((8 * k, 57 * k, 184 * k, 57 * k), black, k); R = rng(5); D.line((44 * k, 57 * k, 44 * k, 236 * k), black, k)
        for i, h_ in enumerate((5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18, 20)): D.text((36 * k, (65 + i * 12) * k), '%d' % h_, black, font=font(12 * k), anchor='rm'); D.text((52 * k, (65 + i * 12) * k), '   '.join('%02d' % v for v in sorted(R.choice(np.arange(2, 58), (1, 2, 3, 3, 2)[i % 5], replace=False))), black, font=font(11 * k, 'arial.ttf'), anchor='lm')
        fit(D, k, 96, 246, 'Kein Verkehr am 24. 12. ab 14 Uhr', 11, (150, 30, 24), 180)
    q, H, r, m = plate(192, 256, (226, 222, 206), times, 109, .97); S.put('s_times', 640, y, q, H, r, metal=0)
    def zs(D, k): D.rectangle((0, 0, 256 * k, 256 * k), (214, 112, 34)); D.polygon([(128 * k, 34 * k), (226 * k, 214 * k), (30 * k, 214 * k)], (28, 58, 118))
    q, H, r, m = plate(256, 256, (214, 112, 34), zs, 113, .86); S.put('s_zs', 832, y, q, H, r, metal=m)          # the sign of civil defence: blue triangle on orange
    for i, (n, T, bk, fg, sd) in enumerate((('s_sand', ('LÖSCHSAND',), (150, 34, 28), white, 117), ('s_carpet', ('Teppichklopfen nur werktags', '8 - 12 und 15 - 18 Uhr'), white, black, 121), ('s_dog', ('Vorsicht!', 'Bissiger Hund'), (222, 190, 60), black, 125), ('s_ash', ('KEINE HEISSE ASCHE',), (122, 126, 128), (40, 42, 44), 129), ('s_tragen', ('TRAGEN  -  3 Stück',), white, (150, 34, 28), 133), ('s_wreath', ('IN STILLEM GEDENKEN',), (128, 24, 28), (214, 178, 92), 137), ('s_plot', ('Parzelle 14', 'Fam. Holtmann'), (92, 66, 42), (226, 214, 184), 141), ('s_feed', ('Bitte nicht berühren!',), white, black, 145))):
        def d_(D, k, T=T, fg=fg): [fit(D, k, 128, 64 + (j - (len(T) - 1) / 2) * 44, t, 40, fg, 228) for j, t in enumerate(T)]
        q, H, r, m = plate(256, 128, bk, d_, sd, .87, fg if i in (1, 2, 4) else None); S.put(n, 1088 + 256 * (i % 3) if i < 6 else 1536 + 256 * (i - 6), y + 128 * (i // 3) if i < 6 else 1440, q, H, r, metal=m)
    for i, (t, km) in enumerate(ARMS):                       # yellow arms, black letters, the point towards the end of the arm (right half of the picture)
        def arm(D, k, t=t, km=km): D.rectangle((0, 0, 512 * k, 96 * k), (216, 168, 30)); D.rectangle((5 * k, 5 * k, 506 * k, 90 * k), None, black, 3 * k); fit(D, k, 26, 49, t, 58, black, 320 if km else 440, anchor='lm'); fit(D, k, 486, 50, km, 46, black, 130, anchor='rm') if km else None
        q, H, r, m = plate(512, 96, (216, 168, 30), arm, 151 + 4 * i, .86); S.put('arm%d' % i, 512 * (i % 4), 992 + 96 * (i // 4), q, H, r, metal=m)
    y = 1184
    for i, (n, T, bk, fg) in enumerate((('s_stop', ('Kaltenbrück  -  Linie 4',), (222, 178, 38), black), ('s_kgv', ('Kleingartenverein', '„Frohe Zukunft“  gegr. 1921'), (52, 82, 56), (230, 224, 200)), ('s_schutz', ('SCHUTZRAUM      ',), (214, 112, 34), black), ('s_help', ('SELBSTSCHUTZ  -  Sammelstelle',), white, black))):
        def d2(D, k, T=T, fg=fg, n=n): [fit(D, k, 256 if n != 's_schutz' else 210, 64 + (j - (len(T) - 1) / 2) * 50, t.strip(), 54, fg, 460 if n != 's_schutz' else 330) for j, t in enumerate(T)]; D.polygon([(q[0] * k, q[1] * k) for q in ((396, 54), (436, 54), (436, 36), (480, 64), (436, 92), (436, 74), (396, 74))], fg) if n == 's_schutz' else None
        q, H, r, m = plate(512, 128, bk, d2, 191 + 5 * i, .87, fg); S.put(n, 512 * i, y, q, H, r, metal=m)
    y = 1312; w, h = 512, 384; im = Image.new('L', (w * 2, h * 2), 0); D = ImageDraw.Draw(im)              # bronze plate of the miners
    for j, (t, px, f) in enumerate((('Glück auf!', 44, 'georgiai.ttf'), ('Zum Gedenken an die 23 Bergleute', 31, 'georgiab.ttf'), ('der Grube Salzgrund,', 31, 'georgiab.ttf'), ('die am 11. März 1926', 31, 'georgiab.ttf'), ('nicht mehr ausfuhren.', 31, 'georgiab.ttf'))): fit(D, 2, 256, 128 + j * 46, t, px, 255, 450, f)
    D.line((420, 60, 604, 150), 255, 14); D.line((604, 60, 420, 150), 255, 14); D.rectangle((392, 36, 452, 74), 255); D.polygon([(572, 74), (596, 36), (644, 60), (616, 84)], 255); D.rectangle((16, 16, w * 2 - 17, h * 2 - 17), None, 255, 8)          # hammer and pick
    t = nd.gaussian_filter(np.asarray(im.resize((w, h), Image.BOX), 'f4') / 255, .6); g = noise(h, w, 60, 201, 5, .6); f = noise(h, w, 9, 202, 3); q = np.broadcast_to(rgb('4e4232'), (h, w, 3)) * (.7 + .4 * f)[..., None]; q = mix(q, np.broadcast_to(rgb('5f8a78'), q.shape), step(.55, .9, g) * .7); q = mix(q, np.broadcast_to(rgb('a98b52'), q.shape), t * .85); S.put('s_mem', 0, y, q, t * 7 + f, .5, metal=.5)
    h, w = 128, 1024; Y, X = np.mgrid[0:h, 0:w].astype('f4'); kn = (np.sin(X * .55 + np.abs(Y % 10 - 5) * .8) * .5 + .5); red = ((X // 64) % 2 < 1); q = np.where(red[..., None], rgb('8e2f2c'), rgb('cfc6b0')) * (.62 + .45 * kn)[..., None]; S.put('scarf', 512, y, q, kn * 7, .96, tile=False)
    h, w = 256, 1024; q = np.empty((h, w, 3), 'f4'); q[:] = rgb('1c2a1c'); H = np.zeros((h, w), 'f4'); R = rng(211); im = Image.new('RGB', (w, h), (28, 42, 28)); D = ImageDraw.Draw(im); hi = Image.new('L', (w, h), 40); Dh = ImageDraw.Draw(hi)          # fir green, needles close together
    for i in range(9000): x, y_, a, l = R.uniform(-20, w + 20), R.uniform(-10, h + 10), R.normal(.15, .55), R.uniform(12, 24); c = rgb(('2f4a2e', '3d5c39', '4d6b40', '274034')[i % 4]) * R.uniform(.6, 1.25) * 255; e = (x + math.cos(a) * l, y_ + math.sin(a) * l * .8); D.line((x, y_, *e), tuple(int(min(255, v)) for v in c), 2); Dh.line((x, y_, *e), int(60 + 190 * i / 9000), 2)
    S.put('firs', 512, y + 128, np.asarray(im, 'f4') / 255, np.asarray(hi, 'f4') / 255 * 9, .85)
    q = np.broadcast_to(rgb('b5531c'), (128, 128, 3)) * (.7 + .4 * noise(128, 128, 9, 221, 3, .6, .25))[..., None]; S.put('carrot', 1536, y, q, noise(128, 128, 9, 221, 3, .6, .25) * 4, .7)
    q = np.broadcast_to(rgb('2c2a28'), (128, 128, 3)) * (.7 + .6 * noise(128, 128, 12, 222, 3))[..., None]; S.put('rubber', 1664, y, q, noise(128, 128, 12, 222, 3) * 2, .85)
    q = np.broadcast_to(rgb('8a2320'), (128, 128, 3)) * (.75 + .5 * noise(128, 128, 60, 223, 2))[..., None]; S.put('candle', 1792, y, q, noise(128, 128, 30, 223, 2) * 2, .25)
    return S


def sheet_cut():
    """cut-outs with alpha. Charts are for a 2048 picture: chain (whole width, 68 u), wire of a fence, fine wire of hutches, wheel with spokes, kale leaf, fir branch, towel"""
    d = ADD + '/' + REL + '/tex'; os.makedirs(d, exist_ok=True); A = np.zeros((N, N), 'f4'); C = np.empty((N, N, 3), 'f4'); C[:] = rgb('4c4a46'); H = np.zeros((N, N), 'f4'); CH = {}; Y, X = np.mgrid[0:N, 0:N].astype('f4')
    def put(n, x, y, w, h, tile=False): CH[n] = ('cut', x + (0 if tile else 2), y + 2, w - (0 if tile else 4), h - 4); return np.s_[y:y + h, x:x + w]
    s = put('chain', 0, 0, N, 48, True); im = Image.new('L', (N, 48), 0); D = ImageDraw.Draw(im); L = N / 50
    for i in range(-1, 51):
        x = i * L
        if i % 2: D.rounded_rectangle((x - 5, 9, x + L + 5, 39), 14, None, 255, 8)
        else: D.rounded_rectangle((x - 6, 20, x + L + 6, 28), 4, 200)
    a = np.asarray(im, 'f4') / 255; A[s] = np.maximum(A[s], (a > .3)); C[s] = mix(np.broadcast_to(rgb('6f6a62'), C[s].shape), np.broadcast_to(rgb('6a3f28'), C[s].shape), step(.5, .8, noise(48, N, 60, 301, 4))) * (.55 + .55 * a)[..., None]; H[s] = nd.gaussian_filter(a, 2) * 6
    s = put('wire', 0, 64, 512, 512); y, x = np.mgrid[0:512, 0:512].astype('f4'); k = 64; e = np.minimum(np.abs((x + y) % k - k / 2), np.abs((x - y) % k - k / 2)); m = e < 3.4; A[s] = m; C[s] = rgb('8a8d8c') * (.6 + .5 * noise(512, 512, 60, 302))[..., None]; H[s] = np.clip(4 - e, 0, 4)
    s = put('mesh', 512, 64, 512, 512); k = 20; e = np.minimum(np.abs(x % k - k / 2), np.abs(y % k - k / 2)); A[s] = e < 1.9; C[s] = mix(np.broadcast_to(rgb('8a8c88'), (512, 512, 3)), np.broadcast_to(rgb('6e4630'), (512, 512, 3)), step(.55, .8, noise(512, 512, 70, 303, 4))); H[s] = np.clip(3 - e, 0, 3)
    s = put('spokes', 1024, 64, 512, 512); im = Image.new('L', (1024, 1024), 0); D = ImageDraw.Draw(im); c = 512; D.ellipse((14, 14, 1010, 1010), None, 255, 34); D.ellipse((c - 44, c - 44, c + 44, c + 44), 255)
    for i in range(36): t = i * math.pi / 18; o = (.9 if i % 2 else -.9); D.line((c + 40 * math.cos(t + o), c + 40 * math.sin(t + o), c + 486 * math.cos(t), c + 486 * math.sin(t)), 255, 7)
    a = np.asarray(im.resize((512, 512), Image.BOX), 'f4') / 255; A[s] = a > .28; C[s] = rgb('a2a5a6') * (.55 + .5 * noise(512, 512, 90, 304))[..., None]; H[s] = nd.gaussian_filter(a, 1.5) * 4
    s = put('kale', 1536, 64, 512, 512); im = Image.new('L', (512, 512), 0); D = ImageDraw.Draw(im); R = rng(305); P = []          # one curled leaf, foot below
    for i in range(121): t = i / 120; v = math.sin(math.pi * min(1, t * .98 + .02)) ** .6; b = 200 * v * (.80 + .20 * math.sin(t * 74) + .1 * math.sin(t * 131)); P.append((b, 470 - 440 * t))
    D.polygon([(256 + b, y_) for b, y_ in P] + [(256 - b * .96, y_) for b, y_ in P[::-1]], 255); D.line((256, 511, 256, 60), 255, 13); a = np.asarray(im, 'f4') / 255; cu = noise(512, 512, 30, 306, 4, .65); A[s] = a > .5; q = mix(np.broadcast_to(rgb('2c4636'), (512, 512, 3)), np.broadcast_to(rgb('6e8a72'), (512, 512, 3)), step(.35, .9, cu)); vein = np.clip(1 - np.abs(x - 256) / 7, 0, 1); q = mix(q, np.broadcast_to(rgb('a3b394'), q.shape), vein * .8); q = mix(q, np.broadcast_to(rgb('d9dfe2'), q.shape), step(.70, .9, noise(512, 512, 50, 307, 4)) * .75); C[s] = q; H[s] = cu * 12 - vein * 4
    s = put('branch', 0, 576, 1024, 512); im = Image.new('RGB', (1024, 512), (40, 52, 38)); al = Image.new('L', (1024, 512), 0); D, Da = ImageDraw.Draw(im), ImageDraw.Draw(al); R = rng(308)
    def twig(x0, y0, a, l, w, dep):
        n = int(l / 5); x1, y1 = x0 + math.cos(a) * l, y0 + math.sin(a) * l
        for i in range(n):
            t = i / n; x_, y_ = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            for sg in (-1, 1):
                ln = 30 * (1 - .4 * t) * R.uniform(.8, 1.2); b = a + sg * R.uniform(.7, 1.1); c_ = tuple(int(v * 255 * R.uniform(.65, 1.2)) for v in rgb(('304a2f', '3d5a39', '4a6841')[i % 3])); e_ = (x_ + math.cos(b) * ln, y_ + math.sin(b) * ln); D.line((x_, y_, *e_), c_, 5); Da.line((x_, y_, *e_), 255, 5)
            if dep and i % 9 == 4 and t < .85: [twig(x_, y_, a + sg * .75, l * .42 * (1 - t * .7), 4, 0) for sg in (-1, 1)]
        D.line((x0, y0, x1, y1), (70, 52, 38), w); Da.line((x0, y0, x1, y1), 255, w)
    twig(10, 256, 0, 960, 9, 1); a = np.asarray(al, 'f4') / 255; A[s] = a > .4; q = np.asarray(im, 'f4') / 255; C[s] = mix(q, np.broadcast_to(rgb('dfe4e7'), q.shape), step(.72, .88, noise(512, 1024, 60, 309, 4)) * .7); H[s] = lum(q) * 8
    s = put('towel', 1024, 576, 256, 512); h, w = 512, 256; y, x = np.mgrid[0:h, 0:w].astype('f4'); st = ((y // 34) % 4 == 0); f = noise(h, w, 60, 310, 3, .5, .3); q = np.where(st[..., None], rgb('6b7f95'), rgb('c4c2b8')) * (.66 + .4 * f)[..., None]; A[s] = 1; C[s] = q; H[s] = f * 14
    s = put('twigs', 1280, 576, 512, 512); im = Image.new('L', (512, 512), 0); D = ImageDraw.Draw(im); R = rng(311)          # dead bean plants and brushwood
    for i in range(46):
        x_, y_, a = R.uniform(60, 452), 511.0, -math.pi / 2 + R.normal(0, .22)
        for j in range(12): l = R.uniform(24, 46); x1, y1 = x_ + math.cos(a) * l, y_ + math.sin(a) * l; D.line((x_, y_, x1, y1), 255, max(2, 6 - j // 2)); x_, y_, a = x1, y1, a + R.normal(0, .28)
    A[s] = np.asarray(im, 'f4') / 255 > .5; C[s] = rgb('6d5a42') * (.6 + .6 * noise(512, 512, 20, 312))[..., None]; H[s] = np.asarray(im, 'f4') / 255 * 5
    s = put('dug', 0, 1088, 512, 512); g, f = noise(512, 512, 6, 321, 3, .7), noise(512, 512, 70, 322, 5); A[s] = 1; C[s] = mix(np.broadcast_to(rgb('9c8453'), (512, 512, 3)) * (.55 + .40 * g + .30 * f)[..., None], np.broadcast_to(rgb('d6dade'), (512, 512, 3)), step(.62, .74, f * .8 + g * .2) * .9); H[s] = g * 2 + f * 8          # sand a child dug out: this material carries no snow of its own
    M_ = A > .5                                               # colour runs on under the cut, so no dark rim shows from far away
    i = nd.distance_transform_edt(~M_, return_distances=False, return_indices=True); C = C[tuple(i)]; gy, gx = np.gradient(H); n = unit(np.stack([-gx, gy, np.ones_like(gx)], -1))
    out = lambda a, f, z=N: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype('u1')).resize((z, z), Image.LANCZOS if z < N else Image.NEAREST).save('%s/cf_yard_cut_%s.png' % (d, f)); out(C, 'color'); out(nd.gaussian_filter(A, .6), 'mask'); out(n * .5 + .5, 'normal', 1024)
    for v, f in ((.8, 'rough'), (1, 'ao')): Image.new('L', (4, 4), int(v * 255)).save('%s/cf_yard_cut_%s.png' % (d, f))
    return CH


def sheets():
    MP.Sheet.CH = {}; S = sheet_yard(); S.save(); CH = dict(MP.Sheet.CH); CH.update(sheet_cut()); json.dump(CH, open(OUT + '/charts.json', 'w'), indent=0); print('sheets: %d charts' % len(CH), flush=True)


# ================================================================ geometry
class Mesh(MP.Mesh):
    def put_quad(self, p, uv, ch, N=None):
        """one flat quad, corners as seen from its front, against the clock; uv in shares of the chart"""
        p = np.array(p, float); UV = self.uv(ch, np.array([a for a, _ in uv]), np.array([b for _, b in uv])); t = np.array([[0, 1, 2], [0, 2, 3]]); n = unit(np.cross(p[1] - p[0], p[2] - p[0])) if N is None else np.array(N, float); self.add(p[t], UV[t], self.CH[ch][0], np.broadcast_to(n, (2, 3, 3)))

    def card(self, a, b, up, ch, u=(0.0, 1.0), v=(0.0, 1.0)):
        """cut-out from a to b, as high as `up`"""
        a, b, up = (np.array(q, float) for q in (a, b, up)); self.put_quad([a, b, b + up, a + up], [(u[0], v[1]), (u[1], v[1]), (u[1], v[0]), (u[0], v[0])], ch)

    def plate(self, c, w, h, ch, R=None, t=.5, both=False, back='zinc', frame=''):
        """sign: its picture looks to -y of R"""
        R = np.eye(3) if R is None else R; c = np.array(c, float); f = lambda x, y, z: R @ (x, y, z) + c; q = ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)); uv = ((0, 1), (1, 1), (1, 0), (0, 0))
        self.put_quad([f(x, -t / 2, z) for x, z in q], uv, ch); self.put_quad([f(-x, t / 2, z) for x, z in q], uv if both else ((.1, .9), (.4, .9), (.4, .4), (.1, .4)), ch if both else back)
        if self.q == 0: self.box(c, (w, t * .9, h), back, back, R, 0, 'yY')
        if frame and self.q < 2: self.pipe([f(x, 0, z) for x, z in q + q[:1]], .55, frame, (5, 4, 3))

    def pipe(self, pts, r, ch='red', n=(8, 5, 3), caps=0, ppu=PPU, r1=None):
        """round tube along any line of points; the picture runs along it and there and back round it"""
        P = np.array(pts, float); k = n[self.q]; d = np.linalg.norm(np.diff(P, axis=0), axis=1); keep = np.concatenate([[True], d > 1e-3]); P = P[keep]; T = unit(np.diff(P, axis=0)); T = np.concatenate([T[:1], unit(T[:-1] + T[1:]) if len(T) > 1 else T[:0], T[-1:]]); shut = np.allclose(P[0], P[-1])
        if shut: T[0] = T[-1] = unit(T[0] + T[-1])
        a = np.cross(T[0], (0, 0, 1.0)); a = unit(a if np.linalg.norm(a) > .1 else np.cross(T[0], (0, 1.0, 0))); t = np.linspace(0, 2 * math.pi, k + 1); G, NN = [], []; rr = np.linspace(r, r if r1 is None else r1, len(P))
        for p, v, q in zip(P, T, rr): a = unit(a - v * (a @ v)); b = np.cross(v, a); w = np.cos(t)[:, None] * a + np.sin(t)[:, None] * b; NN.append(w); G.append(p + w * q)
        G, NN = np.array(G), np.array(NN); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]) * ppu / self.CH[ch][3]; u0 = self.r.random()
        if self.CH[ch][3] < N: u0 = 0.0; s = np.abs((s + 1) % 2 - 1) if s[-1] > .98 else s
        U = np.stack(np.broadcast_arrays((u0 + s)[:, None], (.04 + .92 * np.abs(((np.arange(k + 1) / k * 2) % 2) - 1))[None]), -1); f = np.cross(G[1, 0] - G[0, 0], G[1, 1] - G[0, 0]) @ NN[0, 0] < 0; self.quads(G, U, ch, 75, flip=f, N=NN)
        for e, z in ((0, -1), (-1, 1)):
            if not caps or self.q == 2 or shut: continue
            i = np.arange(k); c = P[e]; A, B = G[e][i], G[e][i + 1]; Q = np.stack([np.broadcast_to(c, A.shape), A, B], 1); Q = Q if np.cross(Q[0, 1] - Q[0, 0], Q[0, 2] - Q[0, 0]) @ (T[e] * z) > 0 else Q[:, ::-1]; uv = self.uv(ch, np.full((k, 3), .1), np.full((k, 3), .5)); self.add(Q, uv, self.CH[ch][0], np.broadcast_to(T[e] * z, Q.shape))

    def arc(self, c, r, a0, a1, n=(12, 7, 4), ax=(1, 0, 0), ay=(0, 0, 1), ry=None):
        """points of a bow round c in the plane ax, ay; degrees"""
        t = np.radians(np.linspace(a0, a1, n[self.q] + 1)); return np.array(c, float) + np.cos(t)[:, None] * r * np.array(ax, float) + np.sin(t)[:, None] * (ry or r) * np.array(ay, float)

    def ball(self, c, r, h=None, n=(16, 10, 7), lump=.05, ch='snow'):
        """rolled snow"""
        k = n[self.q]; m = max(4, k // 2 + 1); h = h or r; f = self.r.uniform(0, 6.28, 4); t, p = np.linspace(0, 2 * math.pi, k + 1), np.linspace(-math.pi / 2, math.pi / 2, m + 1); T, P = np.meshgrid(t, p); w = 1 + lump * (np.sin(2 * T + f[0]) * np.cos(P) + .7 * np.sin(3 * T + f[1] + 2 * P) * np.cos(P) + .6 * np.sin(4 * P + f[2]))
        G = np.stack([r * w * np.cos(P) * np.cos(T), r * w * np.cos(P) * np.sin(T), h * w * np.sin(P)], -1) + np.array(c, float); U = np.stack([T * r / 256, P * r / 256], -1); U = U if ch == 'snow' else np.stack([T / (2 * math.pi) * .98 + .01, .5 - P / math.pi * .96], -1); self.quads(G, U, ch, 85, flip=True)

    def heap(self, c, l, w, h, seed=3, n=(20, 12, 8), ch='snow', sink=6.0):
        """shovelled heap: steep, lumpy, its foot runs out below the ground"""
        k = n[self.q]; r = rng(seed); f = r.uniform(0, 6.28, 8); t = np.linspace(0, 2 * math.pi, k + 1); Q = ((1.14, None), (1.0, .03), (.84, .24), (.62, .56), (.38, .85), (.16, .98), (0, 1.0)) if self.q == 0 else ((1.12, None), (.95, .08), (.6, .6), (0, 1.0)); G = []
        for i, (a, z) in enumerate(Q):
            e = a * (1 + .07 * np.sin(2 * t + f[0]) + .06 * np.sin(3 * t + f[1] + i) + .04 * np.sin(5 * t + f[2] + 2 * i)); zz = np.full(k + 1, -sink) if z is None else h * z * (1 + (.10 * np.sin(3 * t + f[3] + i * 1.3) + .07 * np.sin(5 * t + f[4] - i)) * (0 < z < 1)); G.append(np.stack([e * l / 2 * np.cos(t), e * w / 2 * np.sin(t), zz], -1))
        G = np.array(G); e = np.linalg.norm(np.diff(G[::-1], axis=0), axis=2); e = np.concatenate([np.zeros((1, k + 1)), np.cumsum(e, 0)])[::-1]          # the picture goes down the slope, not through it
        u = e * np.cos(t); v = e * np.sin(t); U = np.stack([u / 256 + f[5], v / 256], -1) if ch == 'snow' else np.stack([.5 + .48 * u / np.abs(e).max(), .5 + .48 * v / np.abs(e).max()], -1); G = G + np.array(c, float); self.quads(G, U, ch, 80, flip=True)

    def paste(self, sub, R=np.eye(3), t=(0, 0, 0)):
        """another mesh, turned and moved"""
        for P, U, NN in zip(sub.P, sub.U, sub.N): self.P.append(P @ R.T + np.array(t, float)); self.U.append(U); self.N.append(NN @ R.T)
        self.S += sub.S

    def snowy(self, *a, **k):
        if self.q < 2: self.snow(*a, **k)


def bucket(M, c, r=5.0, h=9.0, ch='red', fill='sandpit', R=None, bow=1):
    R = np.eye(3) if R is None else R; c = np.array(c, float); M.lathe([(0, .4), (r * .78, .4), (r * .78, 0), (r, h), (r * 1.06, h), (r * .95, h - .5), (r * .93, h * .8)], 14, ch, c, R, 40); M.disc(c + R @ (0, 0, h * .8), r * .94, R, fill, 12)
    if bow and M.q < 2: M.pipe([c + R @ q for q in M.arc((0, 0, h - .6), r * 1.02, 0, 180, (8, 5, 3), ay=(0, -.8, .6))], .28, 'steel', (4, 3, 3))


def post(M, x, y, h, r=1.5, ch='cream', foot=1): M.pipe([(x, y, -6), (x, y, h)], r, ch, (8, 6, 4), 1); foot and M.q < 2 and M.lathe([(5.5, -3), (5.0, 1.2), (2.4, 2.2)], 10, 'concrete', (x, y, 0))


# ---------------------------------------------------------------- playground
def swing(M):
    """steel tube frame; the second seat was thrown over the bar, as children do"""
    for x in (-68, 68):
        for y in (-34, 34): M.pipe([(x + math.copysign(5, x), y, -6), (x, 0, 91)], 1.75, 'blue', caps=0)
        M.pipe([(x + math.copysign(3.6, x), -24, 25), (x + math.copysign(3.6, x), 24, 25)], 1.2, 'blue')
    M.pipe([(-74, 0, 92), (74, 0, 92)], 2.1, 'red', caps=1)
    for x, z in ((-29, 17), (29, 41)):
        for e in (-8.6, 8.6):
            a = (x + e, 0, z + 1); L = 90.4 - z; g = M.r.random(); M.pipe(M.arc((x + e, 0, 92), 2.6, 0, 360, (8, 5, 4), (0, 1, 0)), .55, 'steel', (5, 4, 3))
            if z > 30 and M.q < 2: [M.pipe(M.arc((x + e + k, 0, 92), 2.7, 0, 360, (8, 5, 4), (0, 1, 0), (.12, 0, 1)), .5, 'steel', (4, 3, 3)) for k in (-1.4, 1.3, 2.4)]
            for up in ((1.25, 0, 0), (0, 1.25, 0)) if M.q < 2 else ((.7, .7, 0),): p, q = np.array(a) - np.array(up) / 2, np.array((x + e, 0, 90.4)) - np.array(up) / 2; M.card(p, q, up, 'chain', (g, g + L / 68))
        M.box((x, 0, z), (20, 7.4, 1.5), 'rubber', 'rubber', None, .3); M.snowy((x, 0, z + .6), 19, 6.6, 1.6, over=0)
    [M.hull([(x + d, y, z) for d in (-2, 2 + 3 * np.sign(x)) for y, z in ((-35, 0), (35, 0), (0, 93))]) for x in (-68, 68)]


def slide(M):
    """tall sheet steel slide with a ladder: 1970, too steep for anybody's mother"""
    X = np.interp(np.linspace(0, 1, (14, 8, 5)[M.q]), (0, .10, .22, .80, .90, 1), (-28, -20, -8, 52, 66, 82)); Z = np.interp(X, (-28, -20, -8, 52, 66, 82), (70, 68.5, 61, 17, 12.4, 11.4)); w = 8.6
    sec = ((-w - .9, 5.6), (-w, 5.2), (-w + .3, .8), (-w + 1.2, 0), (w - 1.2, 0), (w - .3, .8), (w, 5.2), (w + .9, 5.6)) if M.q == 0 else ((-w, 5.4), (-w, 0), (w, 0), (w, 5.4)); G = np.array([[(x, y, z + e) for y, e in sec] for x, z in zip(X, Z)]); U = np.stack(np.broadcast_arrays((np.linspace(.02, .98, len(X)))[:, None], np.linspace(.03, .97, len(sec))[None]), -1)
    M.quads(G, U, 'steel', 50, flip=True); M.quads(G - (0, 0, .5), U, 'steel', 50, flip=False)
    if M.quads and M.q < 2:
        i = [k for k in range(len(X)) if X[k] > -10]; r = M.r; S_ = np.array([[(X[k], y, Z[k] + (.5 + (1.6 if X[k] > 40 else .7) * (1 - (y / 7.4) ** 4) * (1 + .25 * math.sin(X[k] * .21)))) for y in (-7.6, -5, 0, 5, 7.6)] for k in i]); M.quads(S_, S_[..., :2] / 256, 'snow', 80, flip=False)
    for y in (-w - .7, w + .7): M.pipe([(x, y, z + 5.8) for x, z in zip(X, Z)], .9, 'red', (6, 4, 3))
    M.box((-39, 0, 69), (22, 21, 1.6), 'steel', 'steel'); M.snowy((-40, 0, 69.6), 17, 18, 1.8, over=0)
    for y in (-10.4, 10.4):
        M.pipe([(-80, y, -5), (-50, y, 68), (-48, y, 92), (-44, y, 97), (-34, y, 97), (-29.5, y, 92), (-28.6, y, 74), (-28, y, 40), (-24, y, -5)], 1.25, 'yellow', (7, 5, 3)); M.pipe([(-49, y, 82), (-29, y, 82)], .8, 'yellow', (6, 4, 3)); M.pipe([(-49.4, y, 68), (-46, y, -5)], 1.1, 'yellow', (6, 4, 3))
    for k in range(9 if M.q < 2 else 5): z = 6 + k * (7.6 if M.q < 2 else 14); x = -80 + (z + 5) * 30 / 73; M.pipe([(x, -10.4, z), (x, 10.4, z)], .75, 'steel', (6, 4, 3))
    for y in (-7, 7): M.pipe([(30, y, 33), (34, y * 1.5, -5)], 1.1, 'yellow', (6, 4, 3))
    M.pipe([(32.6, -9.6, 12), (32.6, 9.6, 12)], .8, 'yellow', (6, 4, 3)); M.pipe([(74, -7, 11.4), (74, -7, -4)], 1.0, 'yellow', (6, 4, 3)); M.pipe([(74, 7, 11.4), (74, 7, -4)], 1.0, 'yellow', (6, 4, 3))
    M.heap((90, 0, 0), 30, 30, 5, 41, (14, 9, 6)); M.hull([(x, y, z) for y in (-10, 10) for x, z in ((-28, 64), (-28, 76), (-8, 57), (-8, 67), (52, 13), (52, 23))]); M.hbox(-50, -28, -11, 11, 68, 70); [M.hull([(x + d, y, z) for d in (-1, 1) for y, x, z in ((s * 9.4, -80, 0), (s * 11.4, -80, 0), (s * 9.4, -50, 68), (s * 11.4, -50, 68))]) for s in (-1, 1)]


def globe(M):
    """climbing dome of bent tube, each bow in its own colour"""
    R, H = 60, 76; C_ = ('red', 'yellow', 'blue', 'green')
    for k in range(8): a = math.radians(k * 45 + 11); M.pipe(M.arc((0, 0, -3), R, 0, 90, (9, 5, 3), (math.cos(a), math.sin(a), 0), ry=H + 3), 1.35, C_[k % 4], (7, 4, 3))
    for i, e in enumerate((22, 44, 66)): e = math.radians(e); M.pipe(M.arc((0, 0, -3 + (H + 3) * math.sin(e)), R * math.cos(e), 11, 371, (24, 16, 8), (1, 0, 0), (0, 1, 0)), 1.15, C_[(i + 1) % 4], (6, 4, 3))
    M.lathe([(6.5, H - 1.4), (6.5, H + .6), (0, H + 1.0)], 12, 'red'); M.snowy((0, 0, H + .4), 11, 11, 2.2, over=0, pw=2.2)
    if M.q < 2: [M.lathe([(4.6, -3), (4.2, 1.0), (1.6, 1.8)], 8, 'concrete', (R * math.cos(math.radians(k * 45 + 11)), R * math.sin(math.radians(k * 45 + 11)), 0)) for k in range(8)]
    for k in range(8): a = math.radians(k * 45 + 11); c, s = math.cos(a), math.sin(a); P = [(R * math.cos(t), (H + 3) * math.sin(t) - 3) for t in (0, .55, 1.1)]; [M.hull([(c * x - s * d, s * x + c * d, z) for (x, z) in ((p[0] + 1.4, p[1]), (p[0] - 1.4, p[1]), (q[0] + 1.4, q[1]), (q[0] - 1.4, q[1])) for d in (-1.4, 1.4)]) for p, q in zip(P, P[1:])]


def seesaw(M):
    t = 11.0; R = rot(0, t); c = np.array((0, 0, 21.0)); f = lambda x, y, z: c + R @ (x, y, z)
    M.box(f(0, 0, 0), (134, 8.2, 3.6), 'paint0', 'plankend', R, .5)
    for s in (-1, 1):
        M.box(f(s * 58, 0, 2.6), (17, 9.6, 1.6), 'red', 'red', R, .3); M.pipe([f(s * 46, -7.5, 11), f(s * 46, 7.5, 11)], .8, 'yellow', (6, 4, 3), 1); M.pipe([f(s * 46, 0, 1), f(s * 46, 0, 11)], .8, 'yellow', (6, 4, 3)); M.wheel((s * 60, 0, -1.0), 10.5, 7, .62)
    M.snowy(f(-24, 0, 1.7), 60, 6.8, 1.6, R=R, over=0); M.snowy(f(30, 0, 1.7), 26, 6.8, 1.4, R=R, over=0); M.snowy((-60, 0, 8.4), 10, 6, 2, over=0)
    for y in (-9, 9): M.pipe([(-11, y, -5), (0, y, 21), (11, y, -5)], 1.5, 'green', (7, 5, 3))
    M.pipe([(0, -11, 21), (0, 11, 21)], 1.6, 'steel', (8, 5, 4), 1); M.hull([f(x, y, z) for x in (-67, 67) for y in (-4.5, 4.5) for z in (-2, 3)]); M.hbox(-8, 8, -10, 10, 0, 20)


def sandpit(M):
    """beams round it, seats in the corners; the sand looks out where the children dug on the last mild day"""
    L, W = 62, 54; r = M.r
    for s in (-1, 1): M.box((0, s * (W - 4), 4), (2 * L, 8, 11), 'beam%d' % (s > 0), 'bend0', None, .7); M.box((s * (L - 4), 0, 4.2), (2 * W - 16.4, 8, 11), 'beam2', 'bend1', rot(90), .7)
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)): M.box((sx * (L - 13), sy * (W - 13), 10.6), (32, 10, 1.6), 'board%d' % (sx + sy > 0), 'plankend', rot(-45 * sx * sy), .3); M.snowy((sx * (L - 13), sy * (W - 13), 11.2), 30, 9, 2.2, -45 * sx * sy, over=0)
    M.snowy((-6, W - 4, 9.4), 2 * L - 60, 7, 2.4, over=0); M.snowy((10, -W + 4, 9.4), 2 * L - 74, 7, 2.2, over=0); M.snowy((-L + 4, 4, 9.4), 50, 7, 2.4, 90, over=0)
    n = (15, 9, 5)[M.q]; x, y = np.meshgrid(np.linspace(-L + 7, L - 7, n), np.linspace(-W + 7, W - 7, n), indexing='ij'); d = np.hypot((x - 14) / 26, (y + 8) / 20); z = 2.6 + 1.3 * np.sin(x / 9) * np.sin(y / 8 + 1) - 3.2 * np.exp(-d * d * 1.6) + 2.6 * np.exp(-((d - 1.35) / .32) ** 2); G = np.stack([x, y, z], -1); M.quads(G, G[..., :2] / 256, 'snow', 80, flip=False)
    k = (12, 8, 6)[M.q]; t = np.linspace(0, 2 * math.pi, k + 1); f = lambda a: np.stack([14 + 24 * a * np.cos(t) * (1 + .14 * np.sin(3 * t)), -8 + 18 * a * np.sin(t) * (1 + .14 * np.sin(3 * t))], -1); hz = lambda q: 2.6 + 1.3 * np.sin(q[:, 0] / 9) * np.sin(q[:, 1] / 8 + 1) - 3.2 * np.exp(-1.6 * (((q[:, 0] - 14) / 26) ** 2 + ((q[:, 1] + 8) / 20) ** 2)) + .55
    Q = [np.concatenate([q, (hz(q) - (.9 if a == 1.0 else 0))[:, None]], 1) for a in (0.0, .55, 1.0) for q in (f(a),)]; Q = np.array(Q); M.quads(Q, np.stack([.3 + Q[..., 0] / 76, .5 + Q[..., 1] / 76], -1), 'dug', 80, flip=False)
    for cx, cy, a, h in ((8, -4, 4.6, 6.2), (17, -2, 3.8, 5.0), (13, -13, 4.2, 4.0)): M.lathe([(a * 1.25, -1), (a, .8), (a * .82, h - .2), (a * .74, h), (0, h + .3)], 10, 'sandpit', (cx, cy, .6)); M.ball((cx, cy, h + .7), a * .72, 1.0, (8, 6, 4))
    bucket(M, (24, -9, 3.4), 3.3, 5.6, 'red', 'sandpit', rot(30, 0, 72)); M.pipe([(27, 4, 1.4), (34, 9, 5.0)], .5, 'yellow', (6, 4, 3), 1); M.box((25.6, 3, 1.2), (4.6, 3.6, .5), 'yellow', 'yellow', rot(36, 26)); M.ball((-52, -34, 6.0), 4.4, None, (12, 8, 5), 0, 'red')
    [M.hbox(-L, L, s * W - 4 - 4 * s, s * W + 4 - 4 * s, -3, 9.5) for s in (-1, 1)]; [M.hbox(s * L - 4 - 4 * s, s * L + 4 - 4 * s, -W, W, -3, 9.5) for s in (-1, 1)]


def bench(M):
    """park bench on two concrete feet"""
    for x in (-24, 24): M.box((x, 1, 7.6), (4.4, 17, 19), 'concrete', 'concrete', None, .5); M.box((x, 10.2, 24), (4.0, 4.4, 20), 'concrete', 'concrete', rot(0, 0, -10), .4)
    for k, y in enumerate((-6, -.4, 5.2)): M.box((0, y, 18.1), (66, 4.9, 1.9), 'paint%d' % (k % 2), 'plankend', None, .3)
    for k, z in enumerate((25.4, 32)): M.box((0, 7.0 + k * 1.2, z), (66, 1.8, 4.9), 'paint%d' % (1 - k % 2), 'plankend', rot(0, 0, -10), .3)
    M.snowy((-3, -.3, 18.6), 58, 15, 3.0, n=(9, 4), over=0); M.snowy((4, 8.6, 34.2), 52, 2.6, 1.6, n=(8, 3), over=0); M.hbox(-33, 33, -9, 9, 0, 19); M.hull([(x, y, z) for x in (-33, 33) for y, z in ((6, 19), (8.4, 19), (8, 35), (10, 35))])


def bin_(M):
    """litter basket on a post"""
    post(M, 0, 0, 37, 1.5, 'green'); c = (0, -8.2, 0); k = (14, 9, 6)[M.q]; t = np.linspace(0, 2 * math.pi, k + 1); G = np.stack([np.stack([r * np.cos(t), -8.2 + r * np.sin(t), np.full(k + 1, z)], -1) for r, z in ((5.4, 14), (6.6, 32))]); M.quads(G, np.stack(np.broadcast_arrays(np.linspace(0, .98, k + 1)[None], np.array((.60, .02))[:, None]), -1), 'mesh', 80, flip=True)
    M.disc((0, -8.2, 14.2), 5.4, np.eye(3), 'steel', 10); [M.pipe(M.arc((0, -8.2, z), r, 0, 360, (14, 9, 6), (1, 0, 0), (0, 1, 0)), .5, 'green', (5, 4, 3)) for r, z in ((5.4, 14), (6.7, 32.2))]; M.pipe([(0, -1, 31), (0, -2, 31)], .8, 'green', (5, 4, 3)); M.lathe([(5.0, 15), (6.0, 26), (4.6, 29.5), (0, 30.6)], 10, 'black', c, None, 60); M.ball((0, -8.2, 30.2), 5.6, 2.8, (10, 7, 5)); M.hbox(-6, 6, -14, 1.5, 0, 33)


def jaeger(M, half=48.0, posts=(-46, 46)):
    """crossed half-round pickets: the fence of every German front garden"""
    e = 8.0; h0, h1 = 4.0, 33.0; H = h1 - h0; r = M.r
    for d in (-1, 1):
        for k in range(int(4 * half / e)):
            x0 = -half - H + (k + .5) * e; a, b = (x0, h0), (x0 + H, h1)
            if b[0] < -half + 3 or a[0] > half - 3: continue
            a = (-half, h0 + (-half - a[0])) if a[0] < -half else a; b = (half, h1 - (b[0] - half)) if b[0] > half else b
            if b[0] - a[0] < 4: continue
            if M.q == 2 and k % 2: continue
            M.pipe([(d * a[0], -1.9 * d - 1.2, a[1]), (d * b[0], -1.9 * d - 1.2, b[1] + r.uniform(-.4, .6))], 1.15 if M.q < 2 else 1.5, 'beam0', (6, 4, 3), M.q == 0)
    for z in (10, 27): M.pipe([(-half, 1.6, z), (half, 1.6, z)], 1.7, 'beam1', (7, 5, 3), M.q == 0)
    for x in posts: M.pipe([(x, 4.6, -8), (x, 4.6, 35)], 2.6, 'beam2', (8, 6, 4)); M.q < 2 and M.lathe([(2.9, 34.4), (2.8, 35.4), (0, 36.6)], 8, 'bend0', (x, 4.6, 0)); M.q == 0 and M.ball((x, 4.6, 36.6), 2.7, 1.8, (8, 6, 4))
    if M.q == 0: M.snowbar((-half + 1, 1.6, 27), (half - 1, 1.6, 27), 1.7, 1.2)
    M.hbox(-half, half, -4.4, 6.5, 0, 34)


def fence(M): jaeger(M)


def gate(M): jaeger(M, 22.0, (-21,)); [M.box((x, 1.6, 18), (1.0, 2.2, 26), 'rust', 'rust') for x in (-19, 19)]


def playsign(M): post(M, 0, 0, 74, 1.4, 'cream'); M.plate((0, -1.9, 62), 30, 20, 's_play', frame='blue'); M.snowy((0, -1.6, 72.0), 29, 2.6, 1.4, over=0); M.hbox(-1.6, 1.6, -1.6, 1.6, 0, 74); M.hbox(-15, 15, -2.4, .4, 52, 72)


def sledge_(M):
    """wooden sledge, 10 u high, 42 long, the bows in front at +x"""
    for s in (-1, 1):
        y = s * 6.4; M.pipe([(-20, y * 1.08, 1.0), (10, y * 1.08, .9), (16, y * 1.06, 2.4), (20, y, 6), (20.6, y, 10.2), (17.6, y, 11.6)], .85, 'split0', (6, 4, 3), 1); M.box((-3, y * 1.08, .15), (34, 1.2, .3), 'rust', 'rust') if M.q == 0 else None
        for x in (-15, 0, 12): M.box((x, y, 5.2), (1.5, 1.3, 8.6), 'split1', 'plankend', rot(0, 0, -4 * s))
    for x in (-15, 0, 12): M.box((x, 0, 9.2), (1.7, 14.6, 1.3), 'split1', 'plankend')
    for k in range(5): M.box((-1, -5.4 + 2.7 * k, 10.3), (37, 1.9, .8), 'split%d' % (k % 3), 'plankend', None, .15)
    M.pipe([(18, -6.4, 11.4), (18, 6.4, 11.4)], .7, 'split0', (6, 4, 3), 1)


def cord(M, P): M.pipe(P, .25, 'rope', (4, 3, 3)) if M.q < 2 else None


def sledge(M): sledge_(M); M.snowy((-3, 0, 10.4), 29, 11, 2.0, over=0); cord(M, [(18, -5, 11.4), (24, -4, 5), (29, 1, .5), (33, 6, .4), (29, 9, .4), (24, 6, 3), (18, 5, 11.4)]); M.hbox(-20, 20, -7, 7, 0, 11)


def sledge_up(M):
    """the same, put on its end beside a door: its bows touch the wall at y = 0, the ends of its runners stand on the ground"""
    s = Mesh(M.q, 7); sledge_(s); a = 9.0; R = rot(90) @ rot(0, 90 - a); P = np.concatenate(s.P).reshape(-1, 3) @ R.T; P0 = P @ rot(0).T; t = (0, -P0[:, 1].max(), -P0[:, 2].min() - .3); M.paste(s, R, t); cord(M, [(-5, t[1] - 0, 38), (-6, t[1] + 3, 30), (0, t[1] + 1, 24), (6, t[1] + 3, 31), (5, t[1], 38)]); M.hull(P0 + np.array(t))


def snowman(M):
    M.ball((0, 0, 14), 17.5, 16.5, (18, 11, 7), .035); M.ball((0, 0, 37), 12.5, 11.8, (16, 10, 6), .035); M.ball((0, .3, 54), 8.6, 8.2, (14, 9, 6), .03); M.pipe([(0, -7.6, 54), (0.3, -15, 53)], 1.25, 'carrot', (6, 4, 3), 0, r1=.15)
    for x, z in ((-2.9, 57), (2.9, 57.2)): M.ball((x, -7.4, z), 1.0, None, (7, 5, 4), .1, 'black')
    if M.q < 2: [M.ball((3.6 * math.sin(a), -8.1 + .5 * abs(math.sin(a)), 50.6 - 1.2 * math.cos(a) + 1.0), .62, None, (6, 4, 4), .1, 'black') for a in (-1.2, -.6, 0, .6, 1.2)]
    [M.ball((0, y, z), 1.15, None, (7, 5, 4), .1, 'black') for y, z in ((-12.3, 41), (-12.6, 36.5), (-16.6, 20))]
    M.pipe(M.arc((0, 0, 46.8), 8.4, 0, 360, (16, 10, 6), (1, 0, 0), (0, 1, .1)), 1.9, 'scarf', (7, 5, 3), 0, 8); M.box((4.4, -9.6, 39.4), (13, 4.4, 1.0), 'scarf', 'scarf', rot(90, 0) @ rot(0, 84), 0, ppu=20)
    M.lathe([(9.2, 0), (9.2, .6), (7.8, .8), (8.1, 8.8), (7.4, 9.6), (0, 9.9)], 14, 'blue', (0, .6, 59.6), rot(0, 5, 4)); M.ball((-.7, 0, 69.4), 6.6, 2.0, (10, 7, 5))          # an old enamel pot
    for s in (-1, 1): M.pipe([(s * 10, 0, 39), (s * 20, -3, 44), (s * 29, -4, 50 + 3 * s)], .8, 'bark', (6, 4, 3), 1, r1=.45); M.q < 2 and [M.pipe([(s * 25, -3.6, 47 + 2 * s), (s * (27 + d), -5 - d, 53 + 2 * d)], .35, 'bark', (4, 3, 3)) for d in (0, 3)]
    [M.hull([(w * math.cos(a), w * math.sin(a), z) for a in np.arange(8) * math.pi / 4 + .39 for w, z in q]) for q in (((15.5, 0), (17.5, 13), (15, 24), (10, 30)), ((11, 28), (12.6, 37), (9.6, 46)), ((8.8, 46), (9.2, 54), (9.6, 62), (9, 70)))]          # solid to the skin: three balls and the pot (skink52 walked through him, 1 Jan 2027). His arms are twigs


# ---------------------------------------------------------------- bus stop
def shelter(M):
    """steel posts, boards to the height of a bench back, tin roof. One looks and shoots through above the boards; its open side looks to -y"""
    L, W, B = 62, 25, 96
    for x in (-L + 2, 0, L - 2): M.box((x, W - 2, 44), (102, 3, 3), 'green', 'green', rot(0, 90), .3); M.box((x, 0, B - 4.5), (2 * W + 6, 2.4, 4), 'green', 'green', rot(90) @ rot(0, -4), .2)
    for x in (-L + 2, L - 2): M.box((x, -W + 2, 44), (106, 3, 3), 'green', 'green', rot(0, 90), .3); M.box((x, 0, 34), (2 * W - 6, 1.6, 1.8), 'green', 'green', rot(90)); M.box((x, 0, 24), (2 * W - 6, 1.2, 15), 'paint1', 'plankend', rot(90), 0)
    for k in range(4): M.box((0, W - .8, 11 + 7.4 * k), (2 * L - 2, 1.2, 7.0), 'paint%d' % (k % 2), 'plankend', None, .15)
    M.box((0, W - 2, 62), (2 * L - 4, 1.4, 1.8), 'green', 'green'); n = (26, 13, 1)[M.q]; Rf = rot(0, 0, 4.0); x = np.linspace(-L - 6, L + 6, 4 * n + 1 if n > 1 else 2); wv = 1.1 * np.sin(np.arange(len(x)) * math.pi / 2) if n > 1 else 0 * x
    for up in (1, 0): G = np.stack([np.stack([x, np.full(len(x), y), wv + (.0 if up else -.3)], -1) for y in (-W - 9, W + 7)]) @ Rf.T + (0, 0, B - 1); M.quads(G, np.stack(np.broadcast_arrays(np.linspace(.01, .99, len(x))[None], np.array((.05, .95))[:, None]), -1), 'zinc', 60, flip=bool(up))
    M.snow((0, -1, B - 0.6), 2 * L + 8, 2 * W + 12, 5.0, n=(12, 7), R=Rf, over=.4)
    for x in (-34, 34): M.pipe([(x, W - 4, 17), (x, W - 14, 17), (x, W - 14, -4)], 1.0, 'green', (6, 4, 3))
    for k in range(3): M.box((0, W - 6 - 5 * k, 18.4), (104, 4.3, 1.6), 'paint%d' % (k % 2), 'plankend', None, .25)
    M.plate((-34, W - 3.4, 62), 16, 21.3, 's_times', frame='green'); M.plate((6, W - 3.4, 82.5), 48, 12, 's_stop', back='green') if M.q < 3 else None; M.snowy((38, W - 11, 18.8), 24, 13, 2.2, over=0)
    M.hbox(-L, L, W - 2, W, 7, 37); [M.hbox(s * L - 1.5, s * L + 1.5, -W, W, 16, 35) for s in (-1, 1)]; M.hbox(-52, 52, W - 20, W - 4, 15, 19.5); M.hull([(x, y, z) for x in (-L - 6, L + 6) for y, z in ((-W - 9, B - 4), (-W - 9, B - 1), (W + 7, B + .5), (W + 7, B + 3.5))]); [M.hbox(x - 1.5, x + 1.5, y - 1.5, y + 1.5, 0, B - 6) for x in (-L + 2, L - 2) for y in (-W + 2, W - 2)]


def stop(M):
    """the pole with the H and its timetable"""
    M.lathe([(9, -3), (9, 3.4), (7.6, 5), (1.8, 5.2)], 12, 'concrete'); M.pipe([(0, 0, 4), (0, 0, 108)], 1.35, 'cream', (8, 5, 4), 1); k = (20, 12, 8)[M.q]
    for s in (-1, 1): R = rot(0 if s < 0 else 180); R = np.stack([R @ (1, 0, 0), (0, 0, 1.0), R @ (0, -1.0, 0)], -1); M.disc((0, s * 1.9, 97), 10.5, R, 's_bus', 20)
    M.lathe([(10.5, -1.85), (10.5, 1.85)], 20, 'green', (0, 0, 97), rot(0, 0, 90)); M.plate((0, -1.9, 81), 30, 7.5, 's_stop', both=True); M.plate((0, -2.2, 56), 13.5, 18, 's_times', frame='green'); M.snowy((0, 0, 5), 12, 12, 1.8, over=0, pw=2.3); M.ball((0, 0, 107.6), 3.2, 1.6, (8, 6, 4)); M.hbox(-1.6, 1.6, -1.6, 1.6, 0, 108); M.hbox(-7, 7, -7, 7, -2, 5)


# ---------------------------------------------------------------- garden plots
def hut(M):
    """tool shed on a garden plot: boards, felt roof, a little window that rime has closed; door to -y"""
    L, W, H = 34, 25, 74; r = M.r; M.box((0, 0, 33), (2 * L - 3, 2 * W - 3, 76), 'black', 'black')
    for s in (-1, 1):
        n = 9 if M.q == 0 else 5 if M.q == 1 else 3
        for k in range(n):
            w = 2 * L / n; x = -L + (k + .5) * w
            if s > 0 or abs(x + 12) > 11.5 or M.q == 2: M.box((x, s * W, (H + (12 if s < 0 else 0)) / 2 - 3), (H + (12 if s < 0 else 0) + 6, w - .5, 1.6), 'board%d' % (k % 4), 'plankend', rot(0, 90) @ rot(0, 0, 90), .2, ppu=PPU)
        m = 7 if M.q == 0 else 4 if M.q == 1 else 2
        for k in range(m): w = 2 * W / m; y = -W + (k + .5) * w; z = H + 12 * (W - y) / (2 * W); M.box((s * L, y, z / 2 - 3), (z + 6, 1.6, w - .5), 'board%d' % ((k + 1) % 4), 'plankend', rot(0, 90) @ rot(0, 0, 0), .2)
    [M.box((-22.6 + 7.6 * k, -W, 75), (23, 7.3, 1.6), 'board%d' % (k + 1), 'plankend', rot(0, 90) @ rot(0, 0, 90), .2) for k in range(3)]
    if M.q < 2:
        for k in range(4): M.box((-23.4 + 5.66 * k, -W - .7, 33), (62, 5.5, 1.5), 'paint%d' % (k % 2), 'plankend', rot(0, 90) @ rot(0, 0, 90), .2)
        for z in (14, 52): M.box((-15, -W - 1.9, z), (21.6, 1.0, 3.4), 'board1', 'plankend'); M.box((-22, -W - 2.6, z), (12, .5, 1.6), 'rust', 'rust')
        M.box((-6, -W - 2.4, 34), (1.6, 1.4, 5), 'rust', 'rust')
    M.put_quad([(9, -W - 1.2, 40), (27, -W - 1.2, 40), (27, -W - 1.2, 58), (9, -W - 1.2, 58)], [(0, 1), (1, 1), (1, 0), (0, 0)], 'glass'); [M.box((18, -W - 1.6, z), (22, 2.0, 2.2), 'paint0', 'plankend', None, .2) for z in (39, 59)]; [M.box((x, -W - 1.6, 49), (19, 1.8, 2.0), 'paint1', 'plankend', rot(0, 90), .2) for x in (8, 18, 28)] if M.q < 2 else None
    Rf = rot(0, 0, -13.5); M.box((0, 0, H + 7.4), (2 * L + 10, 2 * W + 14, 2.4), 'black', 'black', Rf); M.snow((0, 0, H + 8.4), 2 * L + 8, 2 * W + 12, 5.4, n=(9, 7), R=Rf, over=.5); M.pipe([(22, 14, 74), (22, 14, 96)], 2.3, 'rust', (8, 6, 4), 1); M.q < 2 and M.lathe([(4.6, 95), (.4, 99)], 8, 'rust', (22, 14, 0)); M.plate((18, -W - 1.5, 69), 16, 8, 's_plot') if M.q < 2 else None
    M.box((0, -W - 5, 1.5), (30, 9, 4), 'concrete', 'concrete', None, .4) if M.q < 2 else None; M.hull([(x, y, z) for x in (-L, L) for y, z in ((-W, -4), (W, -4), (-W, H + 12), (W, H))]); M.hull([(x, y, z) for x in (-L - 5, L + 5) for y, z in ((-W - 7, H + 12.5), (W + 6, H), (-W - 7, H + 19), (W + 6, H + 6))]); M.skirt(2 * L, 2 * W, 6, 3.6)


def butt(M):
    """rain water in an old drum: the ice has lifted, a stick frozen in"""
    M.box((0, 0, 1), (27, 27, 5), 'stone', 'stone', None, .6); M.lathe([(11.2, 3.4), (11.6, 4.2), (11.2, 5), (11.2, 14), (11.8, 15), (11.2, 16), (11.2, 26), (11.8, 27), (11.2, 28), (11.2, 38), (11.8, 38.6), (11.2, 39.2), (10.6, 38.6), (10.6, 35)], 18, 'blue', (0, 0, 0), None, 40); M.disc((0, 0, 36.4), 10.8, np.eye(3), 'salt', 14, 0, -.8); M.pipe([(3, 2, 34), (9, 5, 52)], .7, 'bark', (6, 4, 3), 1)
    M.snowy((-3, -2, 36.4), 12, 11, 2.0, over=0, pw=2.4); M.pipe([(0, -11, 9), (0, -14, 9), (0, -14, 7.4)], .7, 'rust', (6, 4, 3), 1); M.q < 2 and M.lathe([(.9, 7.6), (.7, 4), (.1, 0.4)], 6, 'salt', (0, -14, 0)); M.hbox(-11, 11, -11, 11, 0, 39)


def compost(M):
    """slats between four posts; the heap steams a little, so the snow on it is thin"""
    L = 24; r = M.r
    for x in (-L, L):
        for y in (-L, L): M.pipe([(x, y, -7), (x, y, 33 + r.uniform(-1, 2))], 2.0, 'bark', (7, 5, 4), 1)
    for k in range(4):
        z = 5 + 7.4 * k
        for s in (-1, 1): M.box((s * (L - 2.6), 0, z), (2 * L + 2, 1.4, 5.0), 'board%d' % (k % 4), 'plankend', rot(90 + r.uniform(-1, 1)), .2)
        M.box((0, L - 2.6, z), (2 * L + 2, 1.4, 5.0), 'board%d' % ((k + 1) % 4), 'plankend', rot(r.uniform(-1, 1)), .2)
        if k < 2: M.box((0, -L + 2.6, z), (2 * L + 2, 1.4, 5.0), 'board%d' % ((k + 2) % 4), 'plankend', rot(r.uniform(-1.4, 1.4)), .2)
    M.heap((0, 1, 0), 38, 38, 21, 61, (16, 10, 7), 'earth', 3); M.heap((3, 4, 14), 25, 23, 9.0, 62, (14, 9, 6), 'snow', 3)
    if M.q < 2: [M.card((x, y, 20), (x + 14 * math.cos(a), y + 14 * math.sin(a), 21), (0, 2, 13), 'twigs') for x, y, a in ((-12, -8, .4), (-3, -12, -.5))]
    M.hbox(-L, L, -L, L, 0, 26)


def coldframe(M):
    """boards and old windows: one pane pushed back for air and forgotten"""
    L, W, h0, h1 = 42, 20, 9.0, 17.0; Rf = rot(0, 0, math.degrees(math.atan2(h1 - h0, 2 * W)))
    M.box((0, -W, h0 / 2 - 2), (2 * L, 2, h0 + 4), 'board0', 'plankend', None, .25); M.box((0, W, h1 / 2 - 2), (2 * L, 2, h1 + 4), 'board1', 'plankend', None, .25)
    for x in (-L, L):
        for y in (-1, 1): M.put_quad([(x, y_, z) for y_, z in (((-W, -3), (W, -3), (W, h1), (-W, h0)) if x * 1 > 0 else ((W, -3), (-W, -3), (-W, h0), (W, h1)))], [(0, 1), (.12, 1), (.12, 0), (0, .1)], 'board2') if y > 0 else None
        M.box((x - math.copysign(.9, x), 0, h0 / 2), (2 * W, 1.4, h0 + 4), 'board2', 'plankend', rot(90))
    M.box((0, 0, .8), (2 * L - 3, 2 * W - 3, 3), 'earth', 'earth', None, 0, 'xXyYz')
    for k, x in enumerate((-28, 0, 28)):
        sh = np.array((0, 0, 0)) if k < 2 else np.array((2, 8, 3.2)); c = np.array((x, 0, (h0 + h1) / 2 + 1.2)) + sh; R = Rf if k < 2 else rot(4) @ Rf; f = lambda a, b, z=.0: c + R @ (a, b, z); M.put_quad([f(-12, -19), f(12, -19), f(12, 19), f(-12, 19)], [(0, 1), (1, 1), (1, 0), (0, 0)], 'glass'); M.put_quad([f(12, -19, -.6), f(-12, -19, -.6), f(-12, 19, -.6), f(12, 19, -.6)], [(0, 1), (1, 1), (1, 0), (0, 0)], 'glass')
        [M.box(f(s * 12.4, 0, .2), (41, 2.4, 1.8), 'paint0', 'plankend', R @ rot(90), .2) for s in (-1, 1)]; [M.box(f(0, s * 19.4, .2), (24, 2.4, 1.8), 'paint1', 'plankend', R, .2) for s in (-1, 1)]; M.q < 2 and M.box(f(0, 0, .3), (38, 1.0, 1.4), 'paint1', 'plankend', R @ rot(90))
        M.snowy(f((-3, 2, 0)[k], (6, -3, 8)[k], .3), (20, 22, 18)[k], (20, 27, 14)[k], 2.6, R=R, over=0)
    M.hull([(x, y, z) for x in (-L, L) for y, z in ((-W, -3), (W, -3), (-W, h0 + 2), (W, h1 + 2))])


def beans(M):
    """bean poles put together for the winter"""
    r = M.r; n = 9
    for k in range(n): a = 2 * math.pi * k / n + r.uniform(-.2, .2); R = r.uniform(15, 20); e = r.uniform(3.5, 6); M.pipe([(R * math.cos(a), R * math.sin(a), -3), (0, 0, 74), (-e * math.cos(a), -e * math.sin(a), 74 + 74 * e / R * (R / 19) + r.uniform(-3, 3))], .95, ('bark', 'split1', 'bark')[k % 3] if M.q < 2 else 'bark', (6, 4, 3), 1, r1=.7)
    M.pipe(M.arc((0, 0, 70), 2.9, 0, 360, (8, 6, 4), (1, 0, 0), (0, 1, 0)), .6, 'rope', (4, 3, 3)); M.pipe(M.arc((0, 0, 71.4), 2.7, 0, 360, (8, 6, 4), (1, 0, 0), (0, 1, .2)), .6, 'rope', (4, 3, 3)); [M.card((-14, y, 0), (14, -y, 0), (0, 0, 30), 'twigs') for y in (-5, 6)]; M.hull([(16 * math.cos(a), 16 * math.sin(a), 0) for a in np.arange(6) * 1.047] + [(2 * math.cos(a), 2 * math.sin(a), 74) for a in np.arange(6) * 1.047])


def kale(M):
    """a bed of kale after the first hard frost: better than before, says everybody's grandmother"""
    r = M.r; n = (17, 9, 5)[M.q]; x, y = np.meshgrid(np.linspace(-54, 54, n), np.linspace(-20, 20, max(5, n // 2)), indexing='ij'); e = np.minimum(1, np.minimum(54 - np.abs(x), 20 - np.abs(y)) / 5); z = -5 + 7.6 * np.sqrt(np.clip(e, 0, 1)) + .7 * np.sin(x / 3.1) * np.cos(y / 2.7); G = np.stack([x, y, z], -1); M.quads(G, np.stack([x / 115 + .5, y / 44 + .5], -1), 'earth', 80, flip=False)
    M.snowy((-26, 11, 2.4), 48, 13, 2.2, over=0, pw=3); M.snowy((24, -1, 2.4), 52, 9, 2.0, over=0, pw=3); M.snowy((-20, -12, 2.4), 36, 9, 1.8, over=0, pw=3)
    for i in range(7):
        for s in (-1, 1):
            if (i, s) in ((2, 1), (5, -1)): M.pipe([(-45 + 15 * i, s * 9.5, 1), (-45 + 15 * i, s * 9.5, 8)], .8, 'split0', (5, 4, 3), 1); continue          # cut for supper
            cx, cy, h = -45 + 15 * i + r.uniform(-1.6, 1.6), s * 9.5 + r.uniform(-1.2, 1.2), r.uniform(8, 13); M.pipe([(cx, cy, 0), (cx, cy, h)], .8, 'bark', (5, 4, 3)); m = (9, 6, 3)[M.q]
            for k in range(m):                               # leaves all up the stalk, the lower ones hang, each one bent in the middle
                e = (k + .5) / m; a = 2.4 * k + r.uniform(-.3, .3); c, q = math.cos(a), math.sin(a); l = r.uniform(8.5, 11.5) * (1.15 - .35 * e); w = l * .40; z0 = h * (.35 + .65 * e); up = (-.1 + 1.0 * e) * l; f = lambda d, z, v: (cx + c * d - q * w * v, cy + q * d + c * w * v, z)
                if M.q == 2: M.put_quad([f(0, z0, 1), f(0, z0, -1), f(l * .9, z0 + up * .6, -1), f(l * .9, z0 + up * .6, 1)], [(0, 1), (1, 1), (1, 0), (0, 0)], 'kale'); continue
                M.put_quad([f(0, z0, 1), f(0, z0, -1), f(l * .5, z0 + up * .7, -1), f(l * .5, z0 + up * .7, 1)], [(0, 1), (1, 1), (1, .5), (0, .5)], 'kale'); M.put_quad([f(l * .5, z0 + up * .7, 1), f(l * .5, z0 + up * .7, -1), f(l * .95, z0 + up * .7 - l * .12, -1), f(l * .95, z0 + up * .7 - l * .12, 1)], [(0, .5), (1, .5), (1, 0), (0, 0)], 'kale')
    M.hbox(-54, 54, -20, 20, -4, 2.5)


def plotsign(M):
    """the club's board at the garden path"""
    for x in (-29, 29): M.box((x, .9, 27), (68, 3.2, 3.2), 'beam0', 'bend0', rot(0, 90), .4); M.q < 2 and M.ball((x, .9, 61.4), 2.6, 1.6, (8, 6, 4))
    M.plate((0, -1.2, 51), 56, 14, 's_kgv', t=.8, back='board1'); M.snowy((0, -1.0, 57.8), 54, 3, 1.6, n=(9, 3), over=0); [M.hbox(x - 1.7, x + 1.7, -1, 2.6, 0, 61) for x in (-29, 29)]; M.hbox(-28, 28, -1.8, 1, 44, 58.5)


# ---------------------------------------------------------------- behind the flats
def carpetbar(M):
    for x in (-44, 44): M.pipe([(x, 0, -6), (x, 0, 68), (x - math.copysign(3, x), 0, 72), (x - math.copysign(7, x), 0, 73.4), (0, 0, 73.4)], 1.7, 'green', (8, 5, 4)); M.q < 2 and M.lathe([(6, -3), (5.6, 1), (2, 1.8)], 10, 'concrete', (x, 0, 0))
    M.pipe([(-44, 0, 40), (44, 0, 40)], 1.4, 'green', (7, 5, 4)); M.plate((44, -2.0, 57), 17, 8.5, 's_carpet'); [M.hbox(x - 1.8, x + 1.8, -1.8, 1.8, 0, 73) for x in (-44, 44)]; M.hbox(-44, 44, -1.5, 1.5, 38, 42); M.hbox(-44, 44, -1.7, 1.7, 71, 75)
    P = [(-14 + 20 * k / 10, -1.0 - .2 * math.sin(k), 0) for k in range(11)]; w = (10, 5, 2)[M.q]                                  # a runner left over the bar, stiff with frost
    for sg in (-1, 1): G = np.array([[(-20 + 22 * i, y, z) for i in (0, 1)] for y, z in ((sg * .3, 75.5), (sg * 2.0, 74.6), (sg * 2.3, 71), (sg * 2.7, 52), (sg * 3.2, 34 - 5 * sg))]); M.quads(G, np.stack(np.broadcast_arrays(np.linspace(.1, .9, 5)[:, None], np.array((.05, .95))[None]), -1), 'scarf', 50, flip=sg < 0); M.quads(G - (0, sg * .5, 0), np.stack(np.broadcast_arrays(np.linspace(.1, .9, 5)[:, None], np.array((.05, .95))[None]), -1), 'scarf', 50, flip=sg > 0)


def washline(M):
    """two posts with cross arms and four lines, pegs, two towels frozen stiff: over a man's head"""
    X = 88; r = M.r
    for s in (-1, 1): M.pipe([(s * X, 0, -6), (s * X, 0, 86)], 1.8, 'cream', (8, 5, 4), 1); M.pipe([(s * X, -19, 84), (s * X, 19, 84)], 1.2, 'cream', (7, 5, 3), 1); M.pipe([(s * X, -12, 84), (s * X, 0, 70), (s * X, 12, 84)], .8, 'cream', (6, 4, 3)); M.q < 2 and M.lathe([(6, -3), (5.6, 1), (2, 1.8)], 10, 'concrete', (s * X, 0, 0))
    k = (8, 5, 2)[M.q]; zz = lambda x, d: 85.4 - d * (1 - (x / X) ** 2)
    for y, d in ((-17, 4.5), (-6, 6), (6, 3.6), (17, 5.2)):
        M.pipe([(x, y, zz(x, d)) for x in np.linspace(-X, X, k + 1)], .22 if M.q < 2 else .35, 'rope', (4, 3, 3), 0, 60)
        if M.q == 0: [M.box((x, y, zz(x, d) - .4), (.5, .9, 2.6), 'split0', 'plankend') for x in r.uniform(-60, 60, 3)]
    for x, y, d, w in ((-46, -17, 4.5, 11), (-22, 6, 3.6, 12)):
        g = np.linspace(0, 1, (4, 3, 2)[M.q]); G = np.array([[(x + w * (a - .5) * 1.0, y + 1.6 * math.sin(b * 3) * (1 - a) + b * 1.2, zz(x, d) - .2 - 21 * b) for a in (0, .5, 1)] for b in g]); M.quads(G, np.stack(np.broadcast_arrays(np.array((.02, .5, .98))[None], np.linspace(.01, .99, len(g))[:, None]), -1), 'towel', 70, flip=True)
    [M.hbox(s * X - 1.9, s * X + 1.9, -1.9, 1.9, 0, 86) for s in (-1, 1)]


def bins(M):
    """three ash bins of ribbed tin on their slab, one lid beside its bin"""
    M.box((0, 0, 0), (86, 30, 5), 'concrete', 'concrete', None, .5)
    for i, x in enumerate((-27, 0, 27)):
        y = (0, 1.4, -.6)[i]; M.lathe([(9.2, 2.6), (9.6, 3.4), (9.2, 4.2), (9.6, 13.4), (10.2, 14.2), (9.7, 15), (9.9, 24), (10.5, 24.8), (10.1, 25.6), (10.4, 32), (11, 32.6), (10.4, 33.2)] if M.q < 2 else [(9.3, 2.6), (10.5, 33)], 18, 'zinc', (x, y, 0), rot(37 * i), 40); [M.pipe([(x + s * 10, y - 2.6, 24), (x + s * 12.4, y - 2, 25.6), (x + s * 12.4, y + 2, 25.6), (x + s * 10, y + 2.6, 24)], .5, 'steel', (5, 4, 3)) for s in (-1, 1)] if M.q < 2 else None
        if i != 2: M.lathe([(11.4, 31.6), (11.5, 33.4), (10.6, 34.4), (6, 36.2), (0, 36.8)], 18, 'zinc', (x, y, 0), rot(20 * i), 40); M.pipe(M.arc((x, y, 36.2), 3.2, 0, 180, (6, 4, 3)), .5, 'steel', (5, 4, 3)); M.snowy((x, y, 34.8), 19, 19, 3.0, over=0, pw=2.2, hf=lambda a, b: 1.6 * np.clip(1 - np.hypot(a, b) / 10, 0, 1))
        else: M.disc((x, y, 30), 10, np.eye(3), 'earth', 12); M.ball((x + 1, y, 29.4), 8.6, 3.2, (12, 8, 5)); M.lathe([(11.4, 0), (11.5, 1.8), (10.6, 2.8), (6, 4.6), (0, 5.2)], 18, 'zinc', (x + 12.6, y - 15.8, 11.6), rot(-58) @ rot(0, 0, 77), 40)          # it leans at the bin, one edge on the slab
        if M.q < 2: M.put_quad([(x + a, y - 10.9 + .06 * abs(a), z) for a, z in ((-5, 18.4), (5, 18.4), (5, 22), (-5, 22))], [(0, .75), (1, .75), (1, .25), (0, .25)], 's_ash')
    M.hbox(-38, 38, -11, 12, 0, 34)


def bikestand(M):
    """hoops on two rails for four wheels"""
    for y in (-13, 13): M.box((0, y, 1.6), (78, 2.4, 1.6), 'rust', 'rust', None, .2)
    for i in range(4):
        x = -30 + 20 * i
        for d in (-1.7, 1.7): M.pipe(np.concatenate([[(x + d, -13, 1)], M.arc((x + d, 0, 12), 13, 180, 0, (10, 6, 3), (0, 1, 0), ry=10), [(x + d, 13, 1)]]), .62, 'steel', (6, 4, 3))
    M.snowy((6, 0, -.6), 60, 24, 2.4, n=(9, 5), over=0, pw=3); M.hull([(x, y, z) for x in (-34, 34) for y, z in ((-13, 0), (13, 0), (-12, 13), (12, 13), (-7, 21), (7, 21))])


def bike_(M, ch, lady):
    """along x, front at +x, wheels on z = 0: 28 inch wheels, mudguards, carrier, lamp"""
    r = 13.6; a, b = np.array((-21.0, 0, r)), np.array((21.5, 0, r)); bb = np.array((-3.5, 0, 11.4)); seat = np.array((-10.5, 0, 31)); head = np.array((14.2, 0, 33)); low = np.array((16.2, 0, 26))
    for c in (a, b): M.pipe(M.arc(c, r - .75, 0, 360, (22, 14, 8)), .8, 'rubber', (6, 4, 3)); M.put_quad([(c[0] + x, 0, c[2] + z) for x, z in ((-r + 1, -r + 1), (r - 1, -r + 1), (r - 1, r - 1), (-r + 1, r - 1))], [(0, 1), (1, 1), (1, 0), (0, 0)], 'spokes'); M.pipe([c - (0, 2.6, 0), c + (0, 2.6, 0)], .7, 'steel', (6, 4, 3), 1)
    for c, u, v in ((a, 20, 195), (b, 50, 185)):
        P = M.arc(c, r + .9, u, v, (10, 6, 3)); G = np.stack([P + (0, y, 0) for y in (-1.3, 1.3)], 1); U = np.stack(np.broadcast_arrays(np.linspace(0, .15, len(P))[:, None], np.array((.1, .9))[None]), -1); M.quads(G, U, ch, 60, flip=False); M.quads(G - 0, U, ch, 60, flip=True)
    T = [(seat, bb), (bb, low), ((seat + bb) / 2 if lady else seat - (0, 0, 1), head if not lady else low + (-.6, 0, 2))]; [M.pipe(q, .85, ch, (7, 4, 3)) for q in T]; M.pipe([low, head + (-.5, 0, 2.4)], 1.0, ch, (7, 4, 3), 1)
    for s in (-1, 1): M.pipe([seat + (0, s * .6, -1), a + (0, s * 2.2, 0)], .45, ch, (5, 3, 3)); M.pipe([bb + (0, s * .8, 0), a + (0, s * 2.2, 0)], .5, ch, (5, 3, 3)); M.pipe([low + (.4, s * .9, -.4), (b + low) / 2 + (1.2, s * 2.0, -1), b + (0, s * 2.2, 0)], .55, ch, (5, 3, 3))
    M.pipe([seat, seat + (-1.4, 0, 6)], .6, 'steel', (6, 4, 3)); M.box(seat + (-1.6, 0, 7), (10, 6.4, 2.2), 'rubber', 'rubber', None, .7); M.snowy(seat + (-1.4, 0, 7.6), 9, 5.6, 1.6, over=0); M.pipe([head + (-.5, 0, 2), head + (-1.5, 0, 8)], .6, 'steel', (6, 4, 3)); M.pipe([head + (-9, -11, 6.8), head + (-4, -10, 8), head + (-1, -4, 8.4), head + (-1, 4, 8.4), head + (-4, 10, 8), head + (-9, 11, 6.8)], .55, 'steel', (6, 4, 3), 1); [M.pipe([head + (-10, s * 11.2, 6.6), head + (-5, s * 10.2, 7.8)], .85, 'rubber', (6, 4, 3), 1) for s in (-1, 1)]
    M.pipe([head + (2.6, 0, 1), head + (5.4, 0, .8)], 1.9, 'steel', (8, 5, 4), 1); M.pipe(M.arc(bb, 3.6, 0, 360, (12, 8, 5)), .4, 'steel', (4, 3, 3)); M.box((bb + a) / 2 + (1, -1.9, 1), (21, .5, 4.2), ch, ch, rot(0, -7)); M.pipe([bb + (0, -2.4, 0), bb + (3.4, -2.6, -5.6), bb + (3.4, -6, -5.6)], .5, 'steel', (5, 3, 3)); M.pipe([bb + (0, 2.4, 0), bb + (-3.4, 2.6, 5.6), bb + (-3.4, 6, 5.6)], .5, 'steel', (5, 3, 3))
    for y in (-2.6, 0, 2.6): M.pipe([(-29, y, 29), (-12, y, 29)], .35, 'steel', (4, 3, 3))
    M.pipe([(-29, -2.6, 29), (-29, 2.6, 29)], .35, 'steel', (4, 3, 3)); [M.pipe([(-26, s * 2.6, 29), a + (0, s * 2.4, 0)], .35, 'steel', (4, 3, 3)) for s in (-1, 1)]


def bike_a(M): bike_(M, 'blue', 0); M.hull([(x, y, z) for y in (-2.5, 2.5) for x, z in ((-34, 0), (34, 0), (-34, 30), (34, 28), (18, 42), (-16, 40))]); M.hbox(0, 16, -12, 12, 36, 42)


def bike_b(M): bike_(M, 'red', 1); M.hull([(x, y, z) for y in (-2.5, 2.5) for x, z in ((-34, 0), (34, 0), (-34, 30), (34, 28), (18, 42), (-16, 40))]); M.hbox(0, 16, -12, 12, 36, 42)


def bike_down(M):
    """fell over days ago: snow has begun to cover it"""
    s = Mesh(M.q, 9); bike_(s, 'green', 0); R = rot(0, 0, 80); P = np.concatenate(s.P).reshape(-1, 3) @ R.T; t = (0, 14, -P[:, 2].min() - 1.0); M.paste(s, R, t); M.snowy((-20, 2, .2), 26, 20, 3.0, 20, over=0, pw=2.4); M.snowy((14, -8, .2), 24, 13, 2.4, -14, over=0, pw=2.4); M.hbox(-32, 32, -26, 12, 0, 7)


def block(M):
    """chopping block with the axe in it, split wood round it"""
    r = M.r; M.tube((0, 0, -3), (0, 0, 19), 9.6, 9.0, 14, 1, 'bark', 'end3', .05); R = rot(24) @ rot(0, -32); c = np.array((1.5, .6, 19)); f = lambda x, y, z: c + R @ (x, y, z)
    M.pipe([f(0, 0, 1.2), f(12, 0, 2.0), f(25, 0, 1.0)], .85, 'split0', (6, 4, 3), 1); M.box(f(-1, 0, .4), (3.2, 1.6, 7.6), 'steel', 'steel', R, .3); M.ball((-3, -2, 19), 5.6, 1.6, (10, 7, 5))
    for k, (x, y, a) in enumerate(((-20, -4, 20), (-16, 9, 70), (16, 14, -30), (21, -8, 95), (6, -19, 10), (-25, 13, 130))): M.tube((x - 7 * math.cos(math.radians(a)), y - 7 * math.sin(math.radians(a)), 1.8), (x + 7 * math.cos(math.radians(a)), y + 7 * math.sin(math.radians(a)), 2.0), 2.9, 2.7, 7, 0, 'split%d' % (k % 3) if k % 2 else 'bark', 'end%d' % (k % 5), .12)
    M.hbox(-9, 9, -9, 9, 0, 19)


def kennel(M):
    """dog's house: felt roof, round door, bowl and chain, its owner at another man's fire"""
    L, W, H = 23, 18, 25; M.box((0, 0, 3), (2 * L, 2 * W, 4), 'beam0', 'bend0', None, .4); M.box((0, 2, 14), (2 * L - 4, 2 * W - 6, 21), 'black', 'black')
    for s in (-1, 1):
        for k in range(4): M.box((s * L, 0, 8 + 6.2 * k), (2 * W, 1.4, 5.9), 'board%d' % (k % 4), 'plankend', rot(90), .15)
    for k in range(4): M.box((0, W, 8 + 6.2 * k), (2 * L, 1.4, 5.9), 'board%d' % ((k + 1) % 4), 'plankend', None, .15); [M.box((s * 16.2, -W, 8 + 6.2 * k), (13.6, 1.4, 5.9), 'board%d' % ((k + 2) % 4), 'plankend', None, .15) for s in (-1, 1)]
    k = (9, 6, 4)[M.q]; t = np.linspace(0, math.pi, k + 1); a = np.stack([9.6 * np.cos(t), np.full(k + 1, -W - .7), 14 + 9.6 * np.sin(t)], -1); b = np.stack([np.clip(np.cos(t) * 40, -9.6, 9.6), np.full(k + 1, -W - .7), np.full(k + 1, 31.0)], -1); M.quads(np.stack([a, b]), np.stack([.5 + np.stack([a, b])[..., 0] / 140, .5 + np.stack([a, b])[..., 2] / 80], -1), 'board1', 40, flip=False)
    for s in (-1, 1): Rf = rot(0, 0, -s * 30); M.box((0, s * 11.4, 35.6), (2 * L + 8, 27, 1.5), 'board0', 'plankend', Rf, .2); M.snow((0, s * 11.4, 36.2), 2 * L + 6, 23, 3.8, n=(8, 5), R=Rf, over=.3)
    for s in (-1, 1): M.put_quad([(s * L, -s * W, 30), (s * L, s * W, 30), (s * L, 0, 41), (s * L, 0, 41.01)], [(0, 1), (.2, 1), (.1, 0), (.1, 0)], 'board2')
    M.plate((0, -W - 1.7, 29.4), 15, 7.5, 's_dog') if M.q < 2 else None; M.heap((0, -9, 5), 17, 15, 3, 71, (12, 8, 6), 'loose', 1); M.lathe([(0, .5), (5, .5), (5.4, 0), (4.8, 3.4), (4.4, 3.4), (4.2, 1.8), (0, 1.8)], 12, 'steel', (22, -29, 0)); M.disc((22, -29, 2.2), 4.4, np.eye(3), 'salt', 10)
    P = [(-10, -W - 1.4, 9), (-14, -23, 1.2), (-22, -29, .7), (-12, -36, .7), (0, -33, .7), (8, -40, .7)]; g = 0
    for p, q in zip(P, P[1:]): L_ = math.dist(p, q); d = unit(np.cross(np.subtract(q, p), (0, 0, 1.0))) * 1.4; M.card(p, q, d, 'chain', (g, g + L_ / 68)) if M.q < 2 else None; g += L_ / 68
    M.hbox(-L, L, -W, W, 0, 32); M.hull([(x, y, z) for x in (-L - 3, L + 3) for y, z in ((-22, 28), (22, 28), (0, 43))])


def hutch(M):
    """rabbit hutch, two rows of three, back to a wall at y = 12; one door stands open, straw everywhere"""
    L, W = 38, 11; r = M.r
    for x in (-L + 1.5, L - 1.5):
        for y in (-W + 1.5, W - 1.5): M.box((x, y, 27), (62, 2.8, 2.8), 'beam0', 'bend0', rot(0, 90), .3)
    M.box((0, 1, 35), (2 * L - 3, 2 * W - 5, 38), 'black', 'black')
    for z in (15, 34.5, 54): M.box((0, 0, z), (2 * L, 2 * W, 1.6), 'board%d' % (int(z) % 3), 'plankend', None, .2)
    for s in (-1, 1): M.box((s * L, 0, 34.5), (2 * W - 3, 1.2, 38), 'board%d' % (s > 0), 'plankend', rot(90), .2, ppu=5)
    M.box((0, W - .2, 34.5), (2 * L, 1.0, 38), 'board3', 'plankend', None, 0, ppu=5)
    for j, z in enumerate((16, 35.5)):
        for i in range(3):
            x0 = -L + 1 + i * (2 * L - 2) / 3; x1 = x0 + (2 * L - 2) / 3; h = 18; o = (i, j) == (2, 1); R = rot(-104) if o else np.eye(3); p = np.array((x0 + 1, -W - .6, z)); f = lambda a, b, d=0.0: p + R @ (a, d, b); w = x1 - x0 - 1.6
            M.q < 2 and M.heap(((x0 + x1) / 2, -4, z - .5), w * .9, 14, 5 + 2 * ((i + j) % 2), 80 + i + 3 * j, (10, 7, 5), 'loose', 0)
            if M.q < 2: M.put_quad([f(0, 1), f(w, 1), f(w, h), f(0, h)], [(0, .8), (1, .8), (1, 0), (0, 0)], 'mesh')
            [M.box(f(w / 2, b, -.4), (w, 1.4, 1.9), 'split%d' % (i % 3), 'plankend', R, .2) for b in (1, h - .4)]; [M.box(f(a, h / 2, -.4), (h, 1.4, 1.9), 'split1', 'plankend', R @ rot(0, 90), .2) for a in (.6, w - .6)]
            if M.q == 0 and not o: M.box(f(w - .6, h / 2, -1.6), (.8, 1.2, 3.4), 'rust', 'rust', R)
    Rf = rot(0, 0, 7); M.box((0, -2, 58.4), (2 * L + 8, 2 * W + 13, 1.8), 'black', 'black', Rf); M.snow((0, -2, 59.4), 2 * L + 6, 2 * W + 11, 4.8, n=(10, 5), R=Rf, over=.3); M.heap((8, -W - 6, 0), 40, 16, 2.2, 88, (12, 8, 6), 'loose', 1); M.hbox(-L, L, -W, W, 12, 56); [M.hbox(x - 1.5, x + 1.5, -W, W, 0, 14) for x in (-L + 1.5, L - 1.5)]


def feeder(M):
    """bird table with a roof"""
    M.pipe([(0, 0, -6), (0, 0, 52)], 1.8, 'bark', (8, 5, 4)); [M.pipe([(0, 0, 40), (s * 8, 0, 51)], .7, 'bark', (6, 4, 3)) for s in (-1, 1)]; M.box((0, 0, 52.8), (24, 18, 1.6), 'board0', 'plankend', None, .25); [M.box((0, s * 9, 54.4), (24, 1, 2.4), 'split0', 'plankend') for s in (-1, 1)]; [M.box((s * 12, 0, 54.4), (18, 1, 2.4), 'split1', 'plankend', rot(90)) for s in (-1, 1)]
    [M.pipe([(sx * 9.5, sy * 6.5, 53), (sx * 9.5, sy * 6.5, 64.5)], .6, 'bark', (6, 4, 3)) for sx in (-1, 1) for sy in (-1, 1)]; M.heap((1, 0, 53.4), 14, 10, 2.2, 91, (10, 7, 5), 'sandpit', 0)
    for s in (-1, 1): Rf = rot(0, 0, -s * 32); M.box((0, s * 6.2, 68), (28, 15, 1.2), 'board%d' % (1 + (s > 0)), 'plankend', Rf, .2); M.snow((0, s * 6.2, 68.5), 27, 13.4, 3.4, n=(6, 4), R=Rf, over=.2)
    for x, l in ((-7, 4), (6.5, 5)): M.pipe([(x, -11, 63.6), (x, -11, 63.6 - l)], .15, 'rope', (3, 3, 3)); M.ball((x, -11, 62 - l), 1.8, None, (8, 6, 4), .08, 'loose')
    M.hbox(-1.8, 1.8, -1.8, 1.8, 0, 52); M.hbox(-12, 12, -9, 9, 52, 70)


def shovel_(M, foot, R, L=48, blade=(17, 15)):
    """snow shovel: ash handle with a grip, ribbed board; foot = lower edge of the blade, R's z = up the handle"""
    c = np.array(foot, float); f = lambda x, y, z: c + R @ (x, y, z); w, h = blade; M.box(f(0, 0, h / 2), (w, 1.0, h), 'split1', 'plankend', R, .2); M.box(f(0, 0, .6), (w + .4, 1.4, 1.6), 'steel', 'steel', R); M.pipe([f(0, .9, h * .3), f(0, 1.4, h + 8), f(0, 1.4, L)], .85, 'split0', (7, 5, 3)); M.pipe([f(-3.6, 1.4, L), f(3.6, 1.4, L)], .8, 'split1', (6, 4, 3), 1)


def heap_a(M):
    """what was shovelled off the path, the shovel stuck into it"""
    M.heap((0, 0, 0), 84, 52, 27, 95, (24, 14, 9)); M.heap((30, 9, 0), 44, 40, 16, 96, (16, 10, 7)); [M.ball((x, y, z), a, a * .8, (8, 6, 4), .14) for x, y, z, a in ((-40, 14, 2, 5), (-22, -25, 2, 6), (12, -27, 1.4, 4), (48, -8, 2, 5))]; shovel_(M, (-8, -3, 16), rot(24) @ rot(0, 4, 13)); M.hull([(x, y, z) for x, y, z in ((-41, -22, 0), (-41, 22, 0), (48, -22, 0), (48, 25, 0), (-34, -14, 14), (-34, 14, 14), (40, -6, 12), (40, 17, 12), (-20, -11, 25), (-20, 11, 25), (16, -10, 24), (20, 13, 21))])


def heap_b(M): M.heap((0, 0, 0), 66, 40, 19, 97, (20, 12, 8)); [M.ball((x, y, z), a, a * .8, (8, 6, 4), .14) for x, y, z, a in ((-30, 11, 2, 5), (10, -20, 1.6, 4.4), (31, 8, 1, 4))]; M.hull([(x, y, z) for x, y, z in ((-31, -17, 0), (-31, 17, 0), (31, -17, 0), (31, 17, 0), (-22, -12, 11), (-22, 12, 11), (22, -11, 11), (22, 11, 11), (-10, -6, 18), (-10, 6, 18), (12, 0, 18))])


# ---------------------------------------------------------------- civil defence, memorial, signposts
def defence(M):
    """fire board of the block: sand box, three buckets, beater and shovel on hooks; back to a wall or on its own posts"""
    for x in (-37, 37): M.box((x, 1.6, 37), (88, 3.4, 3.4), 'beam1', 'bend0', rot(0, 90), .4)
    for k in range(6): M.box((0, 0, 31 + 8 * k), (78, 1.4, 7.7), 'board%d' % (k % 4), 'plankend', None, .15)
    [M.box((0, -.4, z), (80, 2.0, 2.4), 'red', 'red', None, .2) for z in (27, 75.6)]; [M.box((x, -.4, 51), (47, 2.0, 2.4), 'red', 'red', rot(0, 90), .2) for x in (-39, 39)]
    M.snow((0, 0, 76.6), 80, 4, 2.2, n=(10, 3), over=0); M.plate((-21, -1.2, 64), 17, 17, 's_zs'); M.plate((15, -1.2, 67), 42, 10.5, 's_help'); M.plate((0, -23.6, 13), 27, 13.5, 's_sand')
    for x in (-28, -14, 0): M.pipe([(x, -.8, 47.5), (x, -4.6, 47.0), (x, -4.8, 48.6)], .4, 'rust', (5, 4, 3)); bucket(M, (x, -5.6, 33.6), 4.8, 8.8, 'red', 'sandpit')
    M.pipe([(14, -2.2, 61), (14, -2.2, 34)], .8, 'split0', (6, 4, 3), 1); [M.pipe([(14, -2.2, 35), (14 + d, -2.0, 21)], .8, 'loose', (4, 3, 3), 0, r1=1.5) for d in (-4, -2, 0, 2, 4)] if M.q < 2 else None; M.pipe([(27, -2.4, 60), (27, -2.4, 32)], .8, 'split0', (6, 4, 3), 1); M.pipe([(24.4, -2.4, 60), (29.6, -2.4, 60)], .75, 'split0', (6, 4, 3), 1); M.box((27, -2.4, 27.4), (7.2, 1.0, 11), 'steel', 'steel', None, .4); [M.pipe([(x, -.6, 55), (x, -3.6, 55), (x, -3.6, 56.4)], .35, 'rust', (4, 3, 3)) for x in (12.6, 15.4, 25.6, 28.4)] if M.q == 0 else None
    M.box((0, -12.6, 6.5), (66, 21, 25), 'red', 'red', None, .4); M.box((0, -13, 20.4), (69, 24, 2.4), 'red', 'red', rot(0, 0, 5), .3); M.snowy((-3, -13, 21.4), 58, 20, 3.0, n=(9, 5), R=rot(0, 0, 5), over=0); M.hbox(-34, 34, -25, 0, 0, 21); M.hbox(-40, 40, -2, 3, 26, 77)


def stretchers(M):
    """a tube rack with three stretchers"""
    for x in (-26, 26):
        for y in (-13, 13): M.pipe([(x, y, -4), (x, y, 60)], 1.1, 'cream', (7, 5, 3), 1)
        for z in (12, 27, 42, 57): M.pipe([(x, -13, z), (x, 13, z)], .8, 'cream', (6, 4, 3))
    for y in (-13, 13): M.pipe([(-26, y, 5), (26, y, 5)], .8, 'cream', (6, 4, 3))
    for k, z in enumerate((14, 29, 44)):
        d = (0, 3, -2)[k]
        for y in (-9.5, 9.5): M.pipe([(-44 + d, y, z), (44 + d, y, z)], 1.1, 'split%d' % k, (7, 5, 3), 1); M.q < 2 and [M.pipe([(x, y, z), (x, y, z - 4)], .5, 'steel', (5, 3, 3)) for x in (-30 + d, 30 + d)]
        n = (7, 4, 2)[M.q]; x = np.linspace(-34 + d, 34 + d, n); G = np.array([[(a, y, z + .7 - s * (1 + .3 * math.sin(a / 7))) for y, s in ((-10.4, -.4), (-5, 1.8), (0, 2.6), (5, 1.8), (10.4, -.4))] for a in x]); U = np.stack(np.broadcast_arrays(np.linspace(.05, .55, n)[:, None], np.linspace(.03, .35, 5)[None]), -1); M.quads(G, U, 'tarp', 80, flip=False); M.quads(G - (0, 0, .4), U, 'tarp', 80, flip=True)
    M.plate((0, -14.4, 53), 24, 12, 's_tragen'); M.pipe([(-26, -13, 53), (26, -13, 53)], .7, 'cream', (6, 4, 3)); M.snowy((0, 0, 45.0), 58, 17, 2.4, n=(8, 5), over=0); M.hbox(-44, 44, -13, 13, 9, 46); [M.hbox(x - 1.4, x + 1.4, -13, 13, 0, 58) for x in (-26, 26)]


def shelterway(M): post(M, 0, 0, 80, 1.4, 'cream'); M.plate((10, -1.9, 70), 40, 10, 's_schutz', both=False); M.plate((0, -1.9, 57), 13, 13, 's_zs'); M.snowy((10, -1.8, 74.8), 39, 2.4, 1.2, over=0); M.hbox(-1.6, 1.6, -1.6, 1.6, 0, 80); M.hbox(-10, 30, -2.4, .4, 65, 75); M.hbox(-6.5, 6.5, -2.4, .4, 50, 64)


def memorial(M):
    """boulder with a bronze plate for the miners of 1926: step, fir wreath with a ribbon, two grave lights"""
    M.box((0, 0, 0), (92, 62, 8), 'stone', 'stone', None, .8); M.box((0, 3, 6.4), (74, 44, 6), 'stone', 'stone', None, .8); s = Mesh(M.q, 3); q = s.rock((0, 0, 0), (62, 34, 60), 1926, 3 if M.q < 2 else 3, 0); M.paste(s, np.eye(3), (0, 6, 7)); M.hulls += [np.asarray(h) + (0, 6, 7) for h in s.hulls]
    y = min(p[1] for p in q if abs(p[0]) < 15 and 20 < p[2] < 46) + 6; M.box((0, y + .4, 40), (31, 6, 24), 'stone', 'stone', None, .5); M.plate((0, y - 2.8, 40), 28, 21, 's_mem', t=.8); M.snow((0, 7, 62), 40, 20, 5.0, n=(9, 6), over=0, pw=2.6, hf=lambda x, y_: -5.5 * (np.abs(x) / 20) ** 2 - 2.4 * (np.abs(y_) / 10) ** 2)
    c = np.array((-19, -21.5, 18.4)); R = rot(8) @ rot(0, 0, -16); P = [c + R @ (11 * math.cos(t), 0, 11 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, (16, 10, 6)[M.q] + 1)]; M.pipe(P, 2.7, 'firs', (7, 5, 3), 0, 40)          # the wreath stands on the step and leans at the stone
    if M.q == 0:
        for k in range(18): t = k * math.pi / 9; d = R @ (math.cos(t), 0, math.sin(t)); n = R @ (0, -1.0, 0); e = R @ (-math.sin(t), 0, math.cos(t)); p = c + d * 11; M.card(p - d * 4 - e * 3 + n * 2.2, p + d * 4 - e * 1 + n * 2.6, e * 7, 'branch', (.1, .9), (.1, .9))
    M.box(c + R @ (0, -3.4, -7), (20, .4, 4.4), 's_wreath', 'candle', R) if M.q == 2 else M.plate(c + R @ (0, -3.4, -8), 19, 5.4, 's_wreath', R, .3); [M.box(c + R @ (x, -3.3, -13.4), (7, 4, .3), 'candle', 'candle', R @ rot(0, 90 + a) @ rot(0, 0, 90)) for x, a in ((-5, 10), (5, -12))] if M.q < 2 else None
    for x, yy in ((14, -25), (22, -22)): M.lathe([(2.2, 3.8), (2.5, 4.4), (2.3, 9), (1.8, 9.4)], 10, 'candle', (x, yy, 0)); M.lathe([(2.4, 9.2), (2.2, 10.4), (0, 11.2)], 10, 'steel', (x, yy, 0))
    M.snowy((30, -20, 3.8), 24, 14, 2.6, over=0, pw=2.6); M.snowy((-36, 14, 3.8), 14, 26, 2.6, over=0, pw=2.6); M.hbox(-46, 46, -31, 31, -3, 4); M.hbox(-37, 37, -19, 25, 4, 9.4)


WAYS = {}          # name: [(arm, direction it points to in degrees)]; filled from tools/gen/yard.py so that the arms point where the roads go


def way(M, arms):
    """town names on yellow arms, one over the other, on a grey tube"""
    M.pipe([(0, 0, -6), (0, 0, 116)], 1.7, 'cream', (8, 6, 4), 1); M.lathe([(6, -3), (5.6, 1), (2, 1.8)], 10, 'concrete') if M.q < 2 else None; M.ball((0, 0, 116), 3.0, 1.7, (8, 6, 4))
    for k, (i, a) in enumerate(arms):
        z = 109 - 9.6 * k; R = rot(a); f = lambda x, y, zz: R @ (x, y, zz) + (0, 0, z); L, h = 45, 8.4; x0 = 2.2
        for s in (-1, 1):
            u = (lambda x: (x - x0) / L) if s < 0 else (lambda x: 1 - (x - x0) / L); P = [(x0, -h / 2), (x0 + L, -h / 2), (x0 + L, h / 2), (x0, h / 2)]; P = P if s < 0 else [P[1], P[0], P[3], P[2]]; M.put_quad([f(x, s * .6, zz) for x, zz in P], [(u(x), .5 - zz / h) for x, zz in P], 'arm%d' % i)
            T = [(x0 + L, -h / 2), (x0 + L + 4.6, 0), (x0 + L, h / 2)]; T = T if s < 0 else T[::-1]; P3 = np.array([f(x, s * .6, zz) for x, zz in T]); M.add(P3[None], M.uv('yellow', np.array((.1, .102, .1)), np.array((.8, .5, .2)))[None], 'yard', np.broadcast_to(R @ (0, s * 1.0, 0), (1, 3, 3)))
        M.box(f(x0 + L / 2, 0, 0), (L, 1.1, h), 'yellow', 'yellow', R, 0, 'yY') if M.q < 2 else None; M.box(f(0, 0, 0), (5, 5, 3), 'steel', 'steel', R) if M.q == 0 else None; M.snowy(f(x0 + L / 2, 0, h / 2 - .3), L - 1, 2.0, 1.0, a, n=(8, 3), over=0)
    M.hbox(-1.8, 1.8, -1.8, 1.8, 0, 116)


# name: (builder, surface, small = its distance meshes come in earlier)
MODELS = {k: (f, s, z) for k, f, s, z in (('swing', swing, 'metal', 0), ('slide', slide, 'metal', 0), ('globe', globe, 'metal', 0), ('seesaw', seesaw, 'wood', 0), ('sandpit', sandpit, 'wood', 0), ('bench', bench, 'wood', 1), ('bin', bin_, 'metal', 1), ('fence', fence, 'wood', 1), ('gate', gate, 'wood', 1), ('playsign', playsign, 'metal', 1),
    ('sledge', sledge, 'wood', 1), ('sledge_up', sledge_up, 'wood', 1), ('snowman', snowman, 'snow', 1), ('shelter', shelter, 'metal', 0), ('stop', stop, 'metal', 1), ('hut', hut, 'wood', 0), ('butt', butt, 'metal', 1), ('compost', compost, 'wood', 1), ('coldframe', coldframe, 'wood', 1), ('beans', beans, 'wood', 1), ('kale', kale, 'dirt', 1), ('plotsign', plotsign, 'wood', 1),
    ('carpetbar', carpetbar, 'metal', 1), ('washline', washline, 'metal', 0), ('bins', bins, 'metal', 1), ('bikestand', bikestand, 'metal', 1), ('bike_a', bike_a, 'metal', 1), ('bike_b', bike_b, 'metal', 1), ('bike_down', bike_down, 'metal', 1), ('block', block, 'wood', 1), ('kennel', kennel, 'wood', 1), ('hutch', hutch, 'wood', 1), ('feeder', feeder, 'wood', 1),
    ('heap_a', heap_a, 'snow', 1), ('heap_b', heap_b, 'snow', 1), ('defence', defence, 'wood', 0), ('stretchers', stretchers, 'metal', 0), ('shelterway', shelterway, 'metal', 1), ('memorial', memorial, 'rock', 0))}


def ways():
    """signposts: their arms are written in tools/gen/yard.py (WAYS), because only the map knows where the roads go"""
    src = open(MP.HERE + '/gen/yard.py', encoding='utf8').read(); m = re.search(r'^WAYS = (\{.*?^\})', src, re.S | re.M)
    if m:
        import ast; W = ast.literal_eval(m[1])
        for k, v in W.items(): MODELS[k] = (lambda M, a=v['arms']: way(M, a), 'metal', 1)


SLOTS = dict(wood='models/coldfront/out/cf_out_wood.vmat', soft='models/coldfront/out/cf_out_soft.vmat', hard='models/coldfront/out/cf_out_hard.vmat', snow='models/coldfront/out/cf_out_snow.vmat', yard=REL + '/cf_yard.vmat', cut=REL + '/cf_yard_cut.vmat')


def mesh(name, q):
    if Mesh.CH is None: Mesh.CH = dict(json.load(open(MP.OUT + '/charts.json')), **json.load(open(OUT + '/charts.json')))
    M = Mesh(q, sum(map(ord, name)) + 5); MODELS[name][0](M); return M


# ================================================================ drawing
class View(MP.View):
    def __init__(self):
        super().__init__(); t = '%s/%s/tex/cf_yard_' % (ADD, REL); big = lambda f: np.asarray(Image.open(f).convert('RGB').resize((N, N))); g = lambda f: np.asarray(Image.open(f).convert('L').resize((N, N)))
        self.T['yard'] = dict(color=big(t + 'color.png'), normal=big(t + 'normal.png'), ao=g(t + 'ao.png'), tint=np.zeros((N, N), 'u1')); self.T['cut'] = dict(color=big(t + 'cut_color.png'), normal=big(t + 'cut_normal.png'), ao=np.full((N, N), 255, 'u1'), tint=np.zeros((N, N), 'u1')); self.cutmask = g(t + 'cut_mask.png')

    def draw(self, items, *a, **k):          # the cut-out material has no snow on what looks up: 'net' is one of the names the drawing leaves alone
        self.T['net'] = self.T['cut']; out = []
        for i in items: i = self.holes(i); out.append((*i[:3], np.where(i[3] == 'cut', 'net', i[3]), *i[4:]))
        return super().draw(out, *a, **k)

    def holes(self, item, k=40):
        """cut-outs for the drawing: every triangle becomes small ones, those over a hole are left out; both sides"""
        P, NN, U, S, *rest = item; s = S == 'cut'
        if not s.any(): return item
        Q = [(p, u, n) for p, u, n in zip(P[s], U[s], NN[s])]; out = [[P[~s]], [NN[~s]], [U[~s]]]
        for p, u, n in Q:
            e = max(np.linalg.norm((u - np.roll(u, 1, 0)) * N, axis=1)); m = int(np.clip(e / 5, 4, 90)); i, j = np.meshgrid(np.arange(m), np.arange(m), indexing='ij'); a, b = i[i + j < m], j[i + j < m]; c, d = i[i + j < m - 1], j[i + j < m - 1]
            B = np.concatenate([np.stack([np.stack([a, b], -1), np.stack([a + 1, b], -1), np.stack([a, b + 1], -1)], 1), np.stack([np.stack([c + 1, d], -1), np.stack([c + 1, d + 1], -1), np.stack([c, d + 1], -1)], 1)]) / m; f = lambda q: q[0] + B[..., :1] * (q[1] - q[0]) + B[..., 1:] * (q[2] - q[0]); G, V = f(p), f(u); v = V.mean(1) % 1.0; ok = self.cutmask[(v[:, 1] * N).astype(int), (v[:, 0] * N).astype(int)] > 110; G, V = G[ok], V[ok]
            for x, y in ((G, V), (G[:, ::-1], V[:, ::-1])): out[0].append(x); out[1].append(np.broadcast_to(n[0], x.shape)); out[2].append(y)
        p, n, u = (np.concatenate(q) for q in out); return (p, n, u, np.concatenate([S[~s], np.full(len(p) - (~s).sum(), 'cut', dtype=S.dtype)]), *rest)


def draw(names, q=0, path=None, yaw=-62.0, size=(620, 470)):
    V = View(); names = names or list(MODELS); os.makedirs(OUT + '/look', exist_ok=True); out = []
    for m in names:
        M = mesh(m, q); P, NN, U, S = M.done(); hi, lo = P.max((0, 1)), P.min((0, 1)); r = np.linalg.norm(hi - lo) * .5; c = (hi + lo) / 2; c[2] = max(hi[2], 0) * .46; a = math.radians(yaw); e = c + np.array((math.cos(a), math.sin(a), .30)) * r * 3.3
        im = V.draw([(P, NN, U, S, None)], e, c, 36, size); ImageDraw.Draw(im).text((6, 4), '%s  %dx%dx%d  %d tris' % (m, *(hi - lo)[:2], hi[2], len(P)), fill=(20, 20, 20)); out.append(im); print(m, len(P), flush=True)
    n = 3; W, H = out[0].size; S = Image.new('RGB', (W * min(n, len(out)), H * math.ceil(len(out) / n))); [S.paste(im, (k % n * W, k // n * H)) for k, im in enumerate(out)]; S.save(path or '%s/look/%s_q%d.jpg' % (OUT, '_'.join(names)[:50], q), quality=88)


# ================================================================ writing
def materials():
    t = REL + '/tex/cf_yard_'; o = 'models/coldfront/out/tex/cf_out_snow_'; q = lambda s: ['\t"%s" "%s"' % tuple(x.split(' ', 1)) for x in s.split('|')]; A = (('Color', 'color'), ('AmbientOcclusion', 'ao'), ('Height', 'height'), ('Normal', 'normal'), ('Roughness', 'rough'))
    L = ['// mg_coldfront yard things (tools/make_yard.py, AI-generated); keys as cf_out_hard.vmat of tools/make_props.py', '"Layer0"', '{', '\t"shader" "csgo_environment_blend.vfx"'] + q(MP.CORBEL) + q(MP.KEYS) + ['\t"g_vTexCoordScale2" "[%.3f %.3f 0.0 0.0]"' % ((N / PPU / 256,) * 2)] + ['\t"%s" "%s"' % g for g in MP.GLINT] + ['\t"Texture%s1" "%s%s.png"' % (a, t, b) for a, b in A + (('Metalness', 'metal'),)] + ['\t"Texture%s2" "%s%s.png"' % (a, o, b) for a, b in A]
    L += ['\t"TextureTintMask1" "[0.0 0.0 0.0 0.0]"', '\t"TextureTintMask2" "[0.0 0.0 0.0 0.0]"', '\t"SystemAttributes"', '\t{', '\t\t"PhysicsSurfaceProperties1" "metal"', '\t\t"PhysicsSurfaceProperties2" "snow"', '\t}', '}']; os.makedirs('%s/%s' % (ADD, REL), exist_ok=True); open('%s/%s/cf_yard.vmat' % (ADD, REL), 'w', newline='\n').write('\n'.join(L) + '\n')
    import modelio; p = lambda k: t + 'cut_%s.png' % k; modelio.write_vmat(ADD, REL + '/cf_yard_cut.vmat', dict(color=p('color'), normal=p('normal'), rough=p('rough'), ao=p('ao')), 'mg_coldfront: chain, wire, spokes, leaves (tools/make_yard.py, AI-generated)', alpha=p('mask'), backfaces=True, extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "metal"', '}'])


def smd(path, P, NN, U, S):
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for m in SLOTS:
        for p, n, u in zip(P[S == m], NN[S == m], U[S == m]): L.append(os.path.basename(SLOTS[m])[:-5]); L += ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (p[j][1], -p[j][0], p[j][2], n[j][1], -n[j][0], n[j][2], u[j][0], 1 - u[j][1]) for j in (0, 1, 2)]
    open(path, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


def models(names=()):
    import modelio; d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); j = OUT + '/yard.json'; J = json.load(open(j)) if os.path.exists(j) and names else {}
    for m in names or MODELS:
        tri, ms, used, hs = [], [], set(), []
        for q in (0, 1, 2):
            M = mesh(m, q); P, NN, U, S = M.done(); ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 2e-3; P, NN, U, S = P[ok], NN[ok], U[ok], S[ok]; assert np.isfinite(P).all() and np.isfinite(NN).all() and np.isfinite(U).all(), m; tri.append(len(P)); used |= set(S); n = 'cf_yard_%s_lod%d' % (m, q); ms.append(n); smd('%s/%s.smd' % (d, n), P, NN, U, S)
            if not q: H = [MP.thin(np.asarray(h, float)) for h in M.hulls]; X = P.reshape(-1, 3); lo, hi = X.min(0), X.max(0)
        for k, h in enumerate(H): n = 'cf_yard_%s_hull%d' % (m, k); modelio.write_hull_smd('%s/%s.smd' % (d, n), [h]); hs.append(n)
        t = (0, 18, 48) if MODELS[m][2] else (0, 32, 85); open('%s/cf_yard_%s.vmdl' % (d, m), 'w', newline='\n').write(modelio.vmdl_text('cf_yard_' + m, REL, ms, [(os.path.basename(SLOTS[s]), SLOTS[s]) for s in SLOTS if s in used], hs, surface=MODELS[m][1], lod_thresholds=[v / modelio.LOD_SCALE for v in t]))
        A = np.concatenate(H); J[m] = dict(tris=tri, min=lo.round(1).tolist(), max=hi.round(1).tolist(), solid=[A.min(0).round(1).tolist(), A.max(0).round(1).tolist()], hulls=len(H), slots=sorted(used)); print('%-10s %5d %5d %4d  %4d..%4d %4d..%4d top %4d  %d hulls  %s' % (m, *tri, lo[0], hi[0], lo[1], hi[1], hi[2], len(H), ' '.join(sorted(used))), flush=True)
    keep = {'cf_yard_%s' % m for m in J if m in MODELS}; J = {k: v for k, v in J.items() if k in MODELS}
    for f in os.listdir(d):
        if f.endswith(('.smd', '.vmdl')) and re.sub(r'(_lod\d|_hull\d+)?\.\w+$', '', f) not in keep: os.remove(d + '/' + f)
    json.dump(J, open(j, 'w'), indent=1)


def check():
    d = ADD + '/' + REL; J = json.load(open(OUT + '/yard.json')); bad = []
    for m, v in J.items():
        a, b, c = v['tris']
        if a >= 5000: bad.append('%s: %d triangles' % (m, a))
        if not a > b > c: bad.append('%s: distance meshes are not lighter: %s' % (m, v['tris']))
        if c > 600: bad.append('%s: the far mesh has %d triangles' % (m, c))
        if not v['hulls']: bad.append('%s: no hull' % m)
        if v['min'][2] > 1: bad.append('%s: its lowest point is %.1f over the ground' % (m, v['min'][2]))
    if set(J) != set(MODELS): bad.append('models written and wanted differ: %s' % sorted(set(J) ^ set(MODELS)))
    mb = 0
    for f in sorted(os.listdir(d)):
        if f.endswith('.vmat'): s = open(d + '/' + f, encoding='utf8').read(); bad += ['%s: no picture %s' % (f, p) for p in re.findall(r'"(models/[\w/]+\.png)"', s) if not os.path.exists(ADD + '/' + p) and not os.path.exists(MP.ADD + '/' + p)]
        if f.endswith('.vmdl'): s = open(d + '/' + f, encoding='utf8').read(); bad += ['%s: no %s' % (f, p) for p in re.findall(r'"(models/[\w/]+\.(?:smd|vmat))"', s) if not os.path.exists(ADD + '/' + p) and not os.path.exists(MP.ADD + '/' + p)]
    for f in sorted(os.listdir(d + '/tex')): w, h = Image.open(d + '/tex/' + f).size; mb += w * h * (1.0 if 'color' in f or 'normal' in f else .5) * 4 / 3 / 1e6; bad += ['%s: %dx%d' % (f, w, h)] * (w & (w - 1) != 0 or h & (h - 1) != 0)
    print('make_yard check: %d models, 2 materials of our own, %.0f MB of pictures in video memory' % (len(J), mb)); [print('  ', b) for b in bad]; print('ok' if not bad else 'NOT ok'); return bool(bad)


def main():
    ways(); a = sys.argv[1:] or ['all']; n = [x for x in a[1:] if x in MODELS]
    if a[0] in ('all', 'sheets'): sheets()
    if a[0] in ('all', 'sheets', 'models'): materials()
    if a[0] in ('all', 'models'): models(n)
    if a[0] == 'draw': draw(n, int(next((x[2:] for x in a if x.startswith('q=')), 0)), yaw=float(next((x[4:] for x in a if x.startswith('yaw=')), -62)))
    if a[0] in ('all', 'models', 'check'): return check()


if __name__ == '__main__': sys.exit(main())
