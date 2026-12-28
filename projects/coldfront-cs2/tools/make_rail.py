"""make_rail.py: what the railway yard of mg_coldfront lacks, geometry and pictures by code: the inside, ends, glass and floor of the stock night coach (its body is an open shell), a lattice
signal bridge with semaphores, the salt conveyor's gallery with its transfer house and chute, and lattice legs with bracing for both.

  python tools/make_rail.py all                   sheets, materials, models -> <out>/addon (addon form), <out>/props.json (sizes, triangles), a check
  python tools/make_rail.py sheets|models|check [names]        one step
  python tools/make_rail.py draw [names] [q=0]    -> <out>/look/<name>.jpg on the graphics card, back faces left out as CS2 does; mag=1 draws them magenta
Two pictures of its own: cf_rail (cladding, coach ends, boards, signals; snow on what looks up, as make_props.py's sheets) and cf_rail_in (the lit inside of the coach, glows by itself). Steel, rust and concrete
come from the outside props' sheet cf_out_hard, which is loaded anyway. Sizes of the coach were read off the decoded stock mesh. AI-generated (Claude) for skink52. Checked offline."""
import json, math, os, sys
sys.dont_write_bytecode = True; sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import make_props as B
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from make_props import N, noise, rgb, mix, step, rusty, unit, nd, lum
OUT = os.environ.get('COLDFRONT_RAIL', 'F:/CS2Offload/coldfront_extras_20261229/rail'); ADD = OUT + '/addon'; REL = 'models/coldfront/rail'
STOCK = 'materials/models/props/de_train/hr_train_s2/train_railcars/'
SLOT = {'rail': REL + '/cf_rail.vmat', 'in': REL + '/cf_rail_in.vmat', 'glass': STOCK + 'train_locomotive_passenger_01_glass_01.vmat', 'hard': 'models/coldfront/out/cf_out_hard.vmat',
        'wood': 'models/coldfront/out/cf_out_wood.vmat', 'snow': 'models/coldfront/out/cf_out_snow.vmat'}
FONT = 'C:/Windows/Fonts/bahnschrift.ttf'                                    # DIN 1451, the lettering of German railways and works


# ================================================================ pictures
def font(px, bold=True):
    f = ImageFont.truetype(FONT, px)
    try: f.set_variation_by_name('Bold' if bold else 'Regular')
    except Exception: pass
    return f


def letters(w, h, text, px):
    im = Image.new('L', (w, h), 0); ImageDraw.Draw(im).text((w / 2, h / 2), text, 255, font(px), 'mm'); return np.asarray(im, 'f4') / 255


def flat(h, w, col): return np.broadcast_to(rgb(col), (h, w, 3)).astype('f4').copy()


def grid(h, w): Y, X = np.mgrid[0:h, 0:w].astype('f4'); return Y, X


def rim_of(X, Y, w, h): return np.minimum(np.minimum(X, w - X), np.minimum(Y, h - Y))


def worn(q, seed, chips=.86, dirt=.35):
    """paint that has stood in the weather: chips with rust, runs, dirt from below. -> picture, chip mask"""
    h, w = q.shape[:2]; r, _ = rusty(h, w, seed); n = noise(h, w, 42, seed + 1, 6, .68) * .65 + noise(h, w, 15, seed + 2, 4, .6) * .35; c = step(chips, min(1.0, chips + .09), n)
    run = nd.gaussian_filter1d(np.pad(c, ((30, 0), (0, 0)))[:h], 26, axis=0); v = np.linspace(0, 1, h, dtype='f4')[:, None]
    q = mix(q, q * rgb('9a6a48') * 1.4, np.clip(run * 1.5 + nd.gaussian_filter(c, 4) * .6, 0, .75)); q = q * (.84 + .2 * noise(h, w, 150, seed + 3, 4))[..., None]
    q = mix(q, q * rgb('6e6252') * 1.25, np.clip(step(.55, 1.05, v + (noise(h, w, 70, seed + 4, 4) - .5) * .5) * dirt, 0, 1)); return mix(q, r, c), c


def sheet_rail():
    S = B.Sheet('rail', '6a6c68'); h, w = 384, N; Y, X = grid(h, w)                      # corrugated sheet, ribs upright, 3.2 u apart at 10 px a unit; an overlap with its screws half way up
    p = 32.0; rib = .5 + .5 * np.sin(X / p * 2 * math.pi); q = flat(h, w, 'b4bab2') * (.66 + .42 * rib)[..., None]; lap = np.clip(1 - np.abs(Y - 192) / 2.5, 0, 1); q = q * (1 - .5 * lap)[..., None] * (.9 + .12 * (Y < 192))[..., None]
    q = q * (.90 + .15 * ((np.floor(X / 256) * 7919 % 13) / 13))[..., None]; q, c = worn(q, 500, .84, .5); scr = np.zeros((h, w), 'f4')
    for y in (14, 180, 366): d = np.hypot((X - p / 4 + p) % (2 * p) - p, Y - y); scr = np.maximum(scr, np.clip(3.4 - d, 0, 1))
    q = q * (1 - .55 * scr)[..., None]; run = nd.gaussian_filter1d(scr, 22, axis=0) * 3; q = mix(q, q * rgb('8a5c3c') * 1.3, np.clip(run * noise(h, w, 60, 503), 0, .7)); S.put('cor', 0, 0, q, rib * 9 + scr * 3 + (Y < 192) * 2.0, .62 + .25 * c, tint=(1 - c) * .8, tile=True)
    h = 128; Y, X = grid(h, w); a, b = (X % 32) - 16, (Y % 32) - 16; k = ((X // 32 + Y // 32) % 2) * 2 - 1; bar = np.clip(2.6 - np.abs(a - k * b) * .7, 0, 1) * np.clip(1.6 - (np.abs(a) + np.abs(b)) / 17, 0, 1)
    r, Hr = rusty(h, w, 510, '57504a'); S.put('plate', 0, 384, r * (.8 + .5 * bar)[..., None], bar * 4 + Hr * .3, .7, metal=.3, tile=True)
    h, w = 930, 970; Y, X = grid(h, w); u, v = X / w * 131.8 - 65.9, 179.9 - Y / h * 126.4                      # end wall of the coach: turquoise over white as its sides, welded seams, lamps, a plate
    q = np.where((v > 82)[..., None], rgb('3d8fa6'), rgb('c9c9c4')).astype('f4'); q = np.where((v > 148)[..., None], rgb('55585a'), q); H = np.zeros((h, w), 'f4')
    for x in (-52, -44, 44, 52): g = np.clip(1 - np.abs(u - x) / .7, 0, 1); H += g * 3; q = q * (1 - .25 * np.roll(g, 3, 1))[..., None]
    for z in (82, 148): g = np.clip(1 - np.abs(v - z) / 1.1, 0, 1); H += g * 5; q = mix(q, flat(h, w, '3a3c3c'), g * .6)
    edge = np.clip(1 - (65.9 - np.abs(u)) / 1.4, 0, 1); H += edge * 4; q = q * (1 - .3 * edge)[..., None]; q, c = worn(q, 520, .80, .75); q = mix(q, q * rgb('4c463e') * 1.4, np.clip(1 - np.abs(np.abs(u) - 38) / 9, 0, 1) * .55 * noise(h, w, 80, 523, 4))
    im = Image.fromarray((np.clip(q, 0, 1) * 255).astype('u1')); d = ImageDraw.Draw(im); P = lambda a, b: ((a + 65.9) / 131.8 * w, (179.9 - b) / 126.4 * h)
    for x in (-52, 52): cx, cy = P(x, 66); [d.ellipse((cx - r, cy - r, cx + r, cy + r), col) for r, col in ((34, (40, 40, 40)), (27, (128, 22, 18)))]; d.ellipse((cx - 14, cy - 18, cx - 2, cy - 8), (206, 120, 104))
    (x0, y1), (x1, y0) = P(-25, 57), P(25, 145); d.rectangle((x0, y0, x1, y1), (52, 54, 54)); d.rectangle((x0 + 9, y0 + 9, x1 - 9, y1), (118, 124, 122)); xm = (x0 + x1) / 2; d.line((xm, y0 + 9, xm, y1), (58, 60, 60), 4)            # the gangway's door, two leaves with their panes
    for q0 in (x0 + 34, xm + 24): d.rounded_rectangle((q0, y0 + 50, q0 + 126, y0 + 330), 18, (34, 35, 35)); d.rounded_rectangle((q0 + 8, y0 + 58, q0 + 118, y0 + 322), 12, (96, 84, 62)); d.rectangle((q0 + (108 if q0 < xm else 4), y0 + 380, q0 + (120 if q0 < xm else 16), y0 + 440), (170, 172, 168))
    x0, y0 = P(44, 136); d.rectangle((x0, y0, x0 + 116, y0 + 70), (206, 204, 194)); [d.text((x0 + 58, y0 + 17 + 18 * i), t, (30, 30, 30), font(17), 'mm') for i, t in enumerate(('2. Klasse', '51 50 21-40', 'REV 6.87'))]
    S.put('end', 0, 512, np.asarray(im, 'f4') / 255, H, .5 + .35 * c, tint=0)

    def board(name, x, y, w, h, text, px, seed, rim=7):
        t = letters(w, h, text, px); Y, X = grid(h, w); q = mix(flat(h, w, 'dedacb'), flat(h, w, '1f3a56'), t * step(.06, .22, noise(h, w, 30, seed, 5, .7))); q[rim_of(X, Y, w - 1, h - 1) < rim] = rgb('1f3a56'); q, c = worn(q, seed + 1, .86, .4); S.put(name, x, y, q, t * 1.2, .6)
    board('txt0', 1000, 512, 1040, 150, 'SALZVERLADUNG', 118, 530); board('txt1', 1000, 670, 700, 150, 'KALIWERK', 122, 533); board('txt2', 1708, 670, 330, 96, 'SCHACHT II', 56, 536, 5)
    h, w = 110, 560; Y, X = grid(h, w); dsc = np.hypot(X - (w - 55), Y - 55)                # semaphore arm of the German home signal: white with a red rim, a round disc at its end; its back white with a black bar
    on = np.where(X < w - 100, np.abs(Y - 55) < 32, (dsc < 53) | ((X < w - 60) & (np.abs(Y - 55) < 32))); ins = nd.distance_transform_edt(np.pad(on, 1))[1:-1, 1:-1]
    q = np.where((ins < 11)[..., None], rgb('a02a20'), rgb('e2e0d8')).astype('f4'); q, c = worn(q, 540, .90, .15); S.put('arm', 1000, 830, q, np.clip(ins, 0, 5), .5)
    q = np.where((np.abs(Y - 55) < 9)[..., None], rgb('26282a'), rgb('dcdad2')).astype('f4'); q, c = worn(q, 542, .90, .15); S.put('armb', 1000, 944, q, np.clip(ins, 0, 5), .5)
    h, w = 420, 210; im = Image.new('RGB', (w, h), (22, 23, 24)); d = ImageDraw.Draw(im); d.rounded_rectangle((3, 3, w - 4, h - 4), 26, (28, 30, 31), (150, 150, 144), 6)                    # light signal: red shows, the other lenses are dark
    for x, y, c, r in ((62, 92, (190, 20, 12), 34), (148, 92, (18, 48, 26), 34), (62, 270, (20, 40, 26), 26), (148, 330, (70, 54, 14), 34), (105, 190, (34, 34, 34), 14)):
        d.ellipse((x - r - 6, y - r - 6, x + r + 6, y + r + 6), (12, 12, 12)); d.ellipse((x - r, y - r, x + r, y + r), c); d.ellipse((x - r * .5, y - r * .6, x + r * .1, y - r * .1), tuple(min(255, v * 2 + 24) for v in c))
    a = np.asarray(im, 'f4') / 255; S.put('head', 1568, 830, a, lum(a) * 9, .45)
    h, w = 420, 84; q = flat(h, w, 'e0ded4'); q[140:280] = rgb('a02a20'); q, c = worn(q, 545, .9, .1); S.put('wrw', 1786, 830, q, c * 0, .55)
    for i, tx in enumerate(('E', 'F', 'P 1')): t = letters(150, 130, tx, 100 if len(tx) < 2 else 62); q = mix(flat(130, 150, 'e4e2d8'), flat(130, 150, '1c1e20'), t); Y, X = grid(130, 150); q[rim_of(X, Y, 149, 129) < 6] = rgb('1c1e20'); q, c = worn(q, 548 + i, .92, .1); S.put('let%d' % i, 1882, 830 + 136 * i, q, t, .55)
    h, w = 170, 560; Y, X = grid(h, w); gx, gy = X % 93.4, Y % 85; fr = (np.minimum(gx, 93.4 - gx) < 4) | (np.minimum(gy, 85 - gy) < 4); wire = (X % 14 < 1.2) | (Y % 14 < 1.2); cell = (X // 93.4) + 6 * (Y // 85)            # wired glass of the gallery, dull with salt; panes gone or boarded
    q = flat(h, w, '4a5458') * (.55 + .7 * noise(h, w, 90, 551, 4))[..., None]; q = mix(q, flat(h, w, '8d928e'), step(.45, .9, noise(h, w, 50, 552, 5, .65) + (Y % 85) / 85 * .25) * .7); q = q * (1 - .22 * wire)[..., None]
    q = np.where(((cell == 9) & ~fr)[..., None], rgb('66594a') * (.8 + .4 * noise(h, w, 16, 553, 3))[..., None], q); q = np.where(((cell == 4) & ~fr & (noise(h, w, 40, 554) > .45))[..., None], rgb('14171a'), q); q = np.where(fr[..., None], rgb('70736c'), q); S.put('win', 1000, 1060, q, fr * 6.0, .45 + .3 * fr)
    h, w = 400, 230; q = flat(h, w, '6d7a72'); Y, X = grid(h, w); e = rim_of(X, Y, w, h); pn = (np.abs(X - w / 2) < 78) & (((Y > 40) & (Y < 180)) | ((Y > 220) & (Y < 360))); q = q * ((.6 + .4 * step(5, 9, e)) * (.88 + .12 * pn))[..., None]; q, c = worn(q, 560, .82, .6); q[196:206, 188:214] = rgb('26282a'); S.put('door', 1568, 1256, q, step(5, 9, e) * 4 - pn * 3.0, .6)
    h, w = 200, 512; r, Hr = rusty(h, w, 565, '2f2d2b'); Y, X = grid(h, w); g = np.clip(1 - np.abs((X % 128) - 64) / 7, 0, 1); S.put('under', 1000, 1240, r * (.8 + .5 * g)[..., None], g * 9 + Hr, .85)
    S.put('gum', 1000, 1448, flat(60, 512, '2a2b2b') * (.8 + .4 * noise(60, 512, 12, 570))[..., None], noise(60, 512, 9, 571) * 1.5, .75); S.put('alu', 1000, 1512, flat(60, 512, '9b9d9b') * (.75 + .3 * noise(60, 512, 40, 572, 4))[..., None], noise(60, 512, 9, 573), .42, metal=.6)
    h, w = 440, 1000; Y, X = grid(h, w); sl = (np.minimum(X % 25, 25 - X % 25) < 3.4) | (np.minimum(Y % 88, 88 - Y % 88) < 3); r, _ = rusty(h, w, 580, '5d5650'); S.put('grat', 0, 1590, np.where(sl[..., None], r * 1.15, .035), sl * 9.0, .8, metal=.3)
    h, w = 300, 400; Y, X = grid(h, w); q = mix(flat(h, w, 'a8793f'), flat(h, w, 'e8c98a'), np.clip(1.1 - np.hypot(X - 200, (Y - 40) * 1.3) / 260, 0, 1)); q[(X < 60) | (X > 340)] = rgb('8d6b4c'); q[np.abs(Y - 112) < 9] = rgb('a9aba8'); q[rim_of(X, Y, w, h) < 13] = rgb('2a2b2b'); S.put('far', 1040, 1700, q, 0 * X, .4)       # a lit window as it looks from far
    return S


def sheet_in():
    """the inside of the night coach: laminate, plush, lino, curtains; each chart with its share of glow"""
    S = B.Sheet('in', '6e5a42'); S.g = np.full((N, N), 90, 'u1')

    def put(n, x, y, q, H, glow, rough=.6): h, w = q.shape[:2]; S.put(n, x, y, q, np.broadcast_to(np.asarray(H, 'f4'), (h, w)), rough); S.g[y:y + h, x:x + w] = np.clip(np.broadcast_to(np.asarray(glow, 'f4'), (h, w)), 0, 1) * 255
    def wood(h, w, seed, col): Y, X = grid(h, w); return flat(h, w, col) * (.80 + .16 * noise(h, w, 60, seed, 4) + .12 * np.sin(X * .31 + 9 * noise(h, w, 120, seed + 1, 3)))[..., None]
    h, w = 660, 640; Y, X = grid(h, w); q = np.where((Y < 300)[..., None], flat(h, w, 'd8cba6'), wood(h, w, 600, '8a5f38')); H = np.zeros((h, w), 'f4')                 # partition: over the seat backs a mirror between two framed views
    for i, x0 in enumerate((50, 240, 430)):
        x1 = x0 + 160; m = (X > x0) & (X < x1) & (Y > 150) & (Y < 262); a, b = (X - x0) / 160, (Y - 150) / 112
        pic = flat(h, w, 'aeb8b8') * (.7 + .5 * a)[..., None] if i == 1 else np.where((b < .45 + .13 * np.sin(a * 7 + i) + .05 * np.sin(a * 19))[..., None], rgb('b9c9d2'), rgb('5d6b4a')); q = np.where(m[..., None], pic, q)
        fr = m & (np.minimum(np.minimum(X - x0, x1 - X), np.minimum(Y - 150, 262 - Y)) < 8); q = np.where(fr[..., None], rgb('b8b4a4'), q); H += fr * 4
    q = q * (1 - .3 * np.clip(1 - np.abs(Y - 300) / 5, 0, 1))[..., None]; put('wall', 0, 0, q, H, .30 + .26 * np.clip(1 - Y / 420, 0, 1))
    h, w = 660, 480; Y, X = grid(h, w); q = wood(h, w, 610, '9a6c40'); H = np.zeros((h, w), 'f4'); dr = (X > 110) & (X < 370) & (Y > 40); e = np.minimum(np.minimum(X - 110, 370 - X), Y - 40)              # corridor wall: sliding door with its pane and curtain, a panel each side
    q = np.where((dr & (e < 9))[..., None], rgb('aaaca8'), q); gl = (X > 146) & (X < 334) & (Y > 90) & (Y < 420); q = np.where(gl[..., None], flat(h, w, '39332a') * (.7 + .9 * noise(h, w, 160, 612, 3))[..., None], q)
    cu = gl & ((X < 200) | (X > 288)); q = np.where(cu[..., None], rgb('a5763a') * (.7 + .35 * np.sin(X / 5.0))[..., None], q); H += (dr & ~gl & (e > 9)) * 3 + (dr & (e < 9)) * 5; q[470:486, 326:350] = rgb('d0d0c8'); q[60:96, 24:86] = rgb('e2dfd0'); put('corr', 648, 0, q, H, .28 + .2 * np.clip(1 - Y / 400, 0, 1))
    h, w = 300, 640; Y, X = grid(h, w); st = X // 20 % 4; q = flat(h, w, '4d5a34'); q = np.where((st == 1)[..., None], rgb('7b5a2c'), q); q = np.where((st == 3)[..., None], rgb('37402a'), q); q = q * (.75 + .4 * noise(h, w, 4, 620, 2))[..., None]
    seam = np.minimum(X % 213.4, 213.4 - X % 213.4); H = 10 * np.clip(seam / 40, 0, 1) ** .5 + 6 * np.clip(np.minimum(Y, h - Y) / 30, 0, 1) ** .5; q = q * (.6 + .4 * np.clip(seam / 9, 0, 1))[..., None]; put('seat', 0, 668, q, H, .22, .95)
    put('lino', 0, 976, flat(200, 640, '5b4a3a') * (.7 + .4 * noise(200, 640, 9, 630, 3))[..., None], noise(200, 640, 9, 631), .14)
    h, w = 300, 480; Y, X = grid(h, w); q = flat(h, w, 'd9d2bc') * (.9 + .1 * noise(h, w, 80, 640))[..., None]; ax, ay = np.abs(X - 240), np.abs(Y - 150); la = (ax < 150) & (ay < 42); q = np.where(la[..., None], rgb('fff0cc'), q); rm = ~la & (ax < 162) & (ay < 54); q = np.where(rm[..., None], rgb('9b9c98'), q)
    put('ceil', 648, 668, q, la * 4.0 + rm * 6, np.where(la, 1.0, .25 + .35 * np.clip(1 - np.maximum(ax - 150, ay - 42) / 200, 0, 1)))
    h, w = 480, 300; Y, X = grid(h, w); f = np.sin(X / 3.6 + .9 * np.sin(X / 23.0) + .25 * np.sin(Y / 90)); q = flat(h, w, 'b5803f') * (.74 + .20 * f)[..., None] * (.93 + .1 * noise(h, w, 5, 650, 2))[..., None]; q[-26:-16] *= .7; put('curt', 1136, 0, q, f * 4, .42 * (.75 + .25 * f), .95)
    h, w = 660, 600; Y, X = grid(h, w); q = flat(h, w, 'c9c2a8'); q[430:] = rgb('7e6a50'); H = np.zeros((h, w), 'f4'); d1 = (X > 60) & (X < 270) & (Y > 50); e = np.minimum(np.minimum(X - 60, 270 - X), Y - 50); q = np.where((d1 & (e < 8))[..., None], rgb('8d8f8c'), q); H += (d1 & (e < 8)) * 5; q = np.where((d1 & (e > 40) & (Y < 330))[..., None], rgb('54504a'), q)      # vestibule: door to the corridor, the timetable in its frame, a fire extinguisher
    m = (X > 350) & (X < 520) & (Y > 140) & (Y < 300); q = np.where(m[..., None], rgb('e6e2d2'), q); q = np.where((m & (Y % 8 < 2) & (X > 366) & (X < 440 + 20 * (Y // 8 % 4)) & (Y > 170))[..., None], rgb('4b4b48'), q); m = (np.abs(X - 420) < 20) & (Y > 480) & (Y < 580); q = np.where(m[..., None], rgb('a3281e'), q); H += m * 9
    put('vest', 1444, 0, q * (.88 + .14 * noise(h, w, 100, 661))[..., None], H, .34 + .15 * np.clip(1 - Y / 500, 0, 1))
    for i, c in enumerate(('6b4326', '39404a', '7a2f28')): h, w = 180, 260; Y, X = grid(h, w); q = flat(h, w, c) * (.75 + .3 * noise(h, w, 20, 670 + i, 4))[..., None]; e = rim_of(X, Y, w, h); q = np.where(((np.abs(X - 60) < 9) | (np.abs(X - 200) < 9) | (e < 7))[..., None], q * .55, q); q[80:100, 120:140] = rgb('c8b878'); put('case%d' % i, 1136 + 266 * i, 668, q, np.clip(e, 0, 9), .2)
    return S


def save(S, name):
    d = '%s/%s/tex' % (ADD, REL); os.makedirs(d, exist_ok=True); half = name == 'in'; e = dict(color=S.c, normal=S.n, rough=S.r, ao=S.a, glow=S.g) if half else dict(color=S.c, normal=S.n, rough=S.r, ao=S.a, height=S.h, tint=S.t, metal=S.m)
    for k, v in e.items():
        im = Image.fromarray(v); n = N // 2 if half or k in ('ao', 'height', 'tint', 'metal') else N; n = n // 2 if half and k in ('ao', 'rough') else n; im.resize((n, n), Image.BOX).save('%s/cf_%s_%s.png' % (d, 'rail_in' if half else 'rail', k))


def sheets():
    B.Sheet.CH = {}
    for n, f in (('rail', sheet_rail), ('in', sheet_in)): save(f(), n); print('sheet', n, flush=True)
    json.dump(B.Sheet.CH, open(OUT + '/charts.json', 'w'), indent=0)


def materials():
    """cf_rail as cf_out_hard (snow where a face looks up, the same second layer); cf_rail_in with a glow of its own, keys as in the lit panes of the houses"""
    src = open(B.ADD + '/models/coldfront/out/cf_out_hard.vmat', encoding='utf8').read(); t = '%s/tex/cf_rail_' % REL; s = src.replace('models/coldfront/out/tex/cf_out_hard_', t); assert s.count(t) == 7, s.count(t); s = s.split('\n"Layer0"', 1)[1]
    d = '%s/%s' % (ADD, REL); os.makedirs(d, exist_ok=True); open(d + '/cf_rail.vmat', 'w', newline='\n').write('// mg_coldfront: railway yard, cladding, boards and signals (tools/make_rail.py, AI-generated)\n"Layer0"' + s); p = t + 'in_'
    open(d + '/cf_rail_in.vmat', 'w', newline='\n').write('''// mg_coldfront: the lit inside of the night coach (tools/make_rail.py, AI-generated)
Layer0
{
	shader "csgo_complex.vfx"

	F_SPECULAR 1
	F_SELF_ILLUM 1
	TextureSelfIllumMask "%sglow.png"
	g_flSelfIllumScale "1.000"
	g_flSelfIllumBrightness "0.700"
	g_flSelfIllumAlbedoFactor "1.000"
	g_vSelfIllumTint "[1.000000 0.780000 0.500000 0.000000]"
	g_flMetalness "0.000"
	g_bFogEnabled "1"
	TextureColor "%scolor.png"
	TextureNormal "%snormal.png"
	TextureRoughness "%srough.png"
	TextureAmbientOcclusion "%sao.png"
}
''' % ((p,) * 5))


# ================================================================ shapes
class Mesh(B.Mesh):
    def face(self, q, ch, u=(0, 1), v=(0, 1), both=False):
        """quad: its corners counted against the clock as seen from its front, starting low left; u, v = share of the chart (v from the top)"""
        q = np.array(q, float); U = np.array(((u[0], v[1]), (u[1], v[1]), (u[1], v[0]), (u[0], v[0]))); i = np.array(((0, 1, 2), (0, 2, 3))); uv = self.uv(ch, U[:, 0], U[:, 1])
        for j in ((i, i[:, ::-1]) if both else (i,)): self.add(q[j], uv[j], self.CH[ch][0])

    def fan(self, pts, ch, uv, slot=None):
        """flat convex shape from its rim (against the clock as seen from its front); uv = a chart place a point, or atlas places when slot is given"""
        p, u = np.array(pts, float), np.array(uv, float); u = u if slot else self.uv(ch, u[:, 0], u[:, 1]); i = np.array([(0, k, k + 1) for k in range(1, len(p) - 1)]); self.add(p[i], u[i], slot or self.CH[ch][0])

    def bar(self, a, b, w, h=None, ch='paint', end='paint', up=(0, 0, 1.0), skip='xX'):
        """steel section from a to b, w wide and h high, its ends left out: they sit in other steel"""
        a, b = np.array(a, float), np.array(b, float); d = b - a; L = np.linalg.norm(d); x = d / L; up = np.array(up, float); up = np.array((1.0, 0, 0)) if abs(x @ up) > .98 else up; z = unit(up - x * (x @ up)); y = np.cross(z, x); self.box((a + b) / 2, (L, w, h or w), ch, end, np.stack([x, y, z], -1), 0, skip)

    def cor(self, a, b, z0, z1, ch='cor', ppu=10.0):
        """sheet wall from a to b (seen from its right side, as an outline that runs against the clock), its ribs upright; cut where the picture ends"""
        L = math.dist(a, b); n = max(1, math.ceil(L / 100)); u0 = self.r.random() * .4; a, b = np.array(a, float), np.array(b, float)
        for k in range(n): s, e = a + (b - a) * k / n, a + (b - a) * (k + 1) / n; w = L / n * ppu / N; o = (u0 + k * .37) % (1 - w); self.face([(*s, z0), (*e, z0), (*e, z1), (*s, z1)], ch, (o, o + w), (max(.01, .99 - (z1 - z0) / 38), .99))

    def pipe(self, a, b, r, ch='zinc', n=10, caps=(0, 0)): self.tube(a, b, r, n=n, side=ch, cap='black', caps=caps, rep=1)


# the coach: places read off the stock mesh (train_railcar_passenger_wagon_01_color_01)
WX = (-209.2, -139.35, -69.45, .45, 70.5, 140.45, 210.25); SIDE, END = 65.9, 335.4; FLOOR, CEIL = 53.0, 151.0
ARC = ((65.9, 53.5), (65.9, 141.6), (65.7, 147.0), (65.0, 153.5), (63.6, 158.5), (61.5, 162.9), (58.6, 166.6), (55.0, 169.7), (51.0, 172.1), (46.5, 173.9), (41.5, 175.4), (36.0, 176.6), (30.1, 177.7), (24.0, 178.5), (17.3, 179.1), (9.7, 179.6), (0.0, 179.9))


def rounded(w, h, r, k):
    """rim of a rounded pane round (0, 0), against the clock, k points a corner"""
    return [(cx * (w / 2 - r) + r * math.cos(a), cy * (h / 2 - r) + r * math.sin(a)) for c, (cx, cy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))) for a in [math.pi / 2 * (c + i / (k - 1)) for i in range(k)]]


def coach(M):
    q = M.q; far = q == 2; arc = ARC if not far else ARC[:1] + ARC[1::4] + ARC[-1:]; arc = [p for i, p in enumerate(arc) if not i or p != arc[i - 1]]; rim = arc + [(-y, z) for y, z in arc[::-1] if y > 0]
    for s in (-1, 1):                                            # end walls, outside and in; headstock with buffers
        x = s * END + (.7 if s > 0 else 0); M.fan([(x, y * s, z) for y, z in rim], 'end', [((y + 65.9) / 131.8 * .998, (179.9 - z) / 126.4 * .998) for y, z in rim]); M.box((s * 331, 0, 43), (9, 122, 21), 'under', 'under', None, 0, 'Z')
        if far: continue
        for y in (-49, 49): M.lathe([(5.5, 0), (5.5, 9), (3.4, 9.5), (3.4, 16), (8.6, 17), (8.6, 18.6), (0, 19.4)], (14, 8)[q], 'rust', (s * 335, y, 43), np.array(((0, 0, s), (0, 1.0, 0), (-s, 0, 0))))
        x = s * (END - 3); w = [(x, 64 * s, FLOOR), (x, -64 * s, FLOOR), (x, -64 * s, CEIL), (x, 64 * s, CEIL)]; M.face(w, 'vest')
    n = 1 if far else 8; w = 2 * (END - 1) / n
    for k in range(n): a = -END + 1 + w * k; M.face([(a, 64.5, 47), (a + w, 64.5, 47), (a + w, -64.5, 47), (a, -64.5, 47)], 'under', (0, 1) if k % 2 else (1, 0))                                     # floor from below
    for s in (-1, 1): a, b = (-END + 1, END - 1)[::-s], s * 64.5; M.face([(a[0], b, 47), (a[1], b, 47), (a[1], b, 54.5), (a[0], b, 54.5)], 'under', (0, 1), (.3, .5))
    if far:                                                      # far mesh: the windows as pictures of lit panes; doors are parts of their own
        for s in (-1, 1):
            for x, w, y in [(x, 26.4, SIDE - .9) for x in WX] + [(x, 27, SIDE - 4.9) for x in (-290.5, 290.5)]: M.face([(x + s * w, s * y, 88), (x - s * w, s * y, 88), (x - s * w, s * y, 128), (x + s * w, s * y, 128)], 'far')
            for x in (-290.5, 290.5): M.face([(x + s * 29.6, s * (SIDE - 1.8), 47), (x - s * 29.6, s * (SIDE - 1.8), 47), (x - s * 29.6, s * (SIDE - 1.8), 87), (x + s * 29.6, s * (SIDE - 1.8), 87)], 'end', (.15, .22), (.80, .97))
        return
    M.box((0, 0, 41), (560, 16, 12), 'under', 'under', None, 0, 'xXZ')
    for s in (-1, 1): a, b = (246, -246)[::s]; M.face([(b, s * 54.4, 32), (a, s * 54.4, 32), (a, s * 54.4, 39), (b, s * 54.4, 39)], 'gum')          # inner side of the stock step beams
    for x in (-256, 256): M.box((x, 0, 41), (30, 74, 13), 'under', 'under', None, 0, 'Z'); M.lathe([(13, 0), (13, 3)], 12, 'rust', (x, 0, 33.6))
    for x in ((-190, -120, -40, 40, 120, 190) if not q else (-120, 120)): M.box((x, 0, 42.5), (7, 122, 9), 'under', 'under', None, 0, 'Z')
    yc = 30.0; edges = [-246.0] + [(a + b) / 2 for a, b in zip(WX, WX[1:])] + [246.0]; M.face([(-246, -64, FLOOR), (246, -64, FLOOR), (246, 64, FLOOR), (-246, 64, FLOOR)], 'lino')        # compartments towards -y, the corridor towards +y
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        m = (a + b) / 2; M.face([(b, -64, CEIL), (a, -64, CEIL), (a, yc, CEIL), (b, yc, CEIL)], 'ceil'); M.face([(b, yc, CEIL - 3), (a, yc, CEIL - 3), (a, 64, CEIL - 3), (b, 64, CEIL - 3)], 'ceil', (0, 1), (.2, .8))
        M.face([(a, yc, FLOOR), (b, yc, FLOOR), (b, yc, CEIL), (a, yc, CEIL)], 'corr'); M.face([(b, yc + 2, FLOOR), (a, yc + 2, FLOOR), (a, yc + 2, CEIL), (b, yc + 2, CEIL)], 'corr')
        for x, s in ((a + 1, 1), (b - 1, -1)):                   # both partitions with their benches, head rests and luggage racks
            up = lambda xx, y0, y1, z0, z1, ch: M.face([(xx, y1, z0), (xx, y0, z0), (xx, y0, z1), (xx, y1, z1)] if s < 0 else [(xx, y0, z0), (xx, y1, z0), (xx, y1, z1), (xx, y0, z1)], ch)
            up(x, -64, yc, FLOOR, CEIL, 'wall'); up(x + s * 6, -62, yc, 70, 108, 'seat'); M.box((x + s * 10.5, -16, 63.5), (21, 92, 15), 'seat', 'seat', None, 0, 'z' + ('x' if s > 0 else 'X'), ppu=7.0)
            q0 = [(x, -62, 70), (x + s * 6, -62, 70), (x + s * 6, -62, 108), (x, -62, 108)]; M.face(q0 if s > 0 else [q0[1], q0[0], q0[3], q0[2]], 'seat', (0, .1)); l, k = (-62, yc)[::s]; M.face([(x, l, 108), (x + s * 6, l, 108), (x + s * 6, k, 108), (x, k, 108)], 'seat', (0, 1), (0, .1))
            if not q:
                for y in (-46, -15, 16): M.box((x + s * 7.5, y, 114), (5, 24, 11), 'seat', 'seat', None, 0, 'x' if s > 0 else 'X', ppu=9.0)
                M.bar((x + s * 15, -62, 134), (x + s * 15, yc, 134), 1.4, 1.4, 'alu', 'alu'); [M.bar((x + s * k, -62, 133.2), (x + s * k, yc, 133.2), .8, .8, 'alu', 'alu') for k in (5, 10)]; [M.bar((x, y, 132.4), (x + s * 14.5, y, 133.6), 1.2, 1.2, 'alu', 'alu') for y in (-61, -16)]
        if not q and i in (0, 2, 3, 6): k = i % 3; s = 1 if i % 2 else -1; M.box((m + s * 26, -34 + 6 * k, 141.4), (13, 26, 14), 'case%d' % k, 'case%d' % k, B.rot(4 * k - 5), 0, '', ppu=9.5)
        for k in ((0,) if i in (1, 5) else (-1, 1)): w, u = (27, (0, 1)) if not k else (6.5, (.3, .7)); c = m + k * 20.5; M.face([(c - w, -63.2, 86), (c + w, -63.2, 86), (c + w, -63.2, 129), (c - w, -63.2, 129)], 'curt', u, (0, .8), both=True)          # curtains, two compartments drawn
    for x in edges: M.face([(x - 1.2, -64, FLOOR), (x + 1.2, -64, FLOOR), (x + 1.2, -64, CEIL), (x - 1.2, -64, CEIL)], 'corr', (.02, .06))                # edges of the partitions towards the windows
    for s in (-1, 1):                                            # entries: a wall along the middle and the bulkhead, so that no door looks through
        a, b = sorted((s * 246, s * (END - 3))); M.face([(a, -2, FLOOR), (b, -2, FLOOR), (b, -2, CEIL), (a, -2, CEIL)], 'vest'); M.face([(b, 2, FLOOR), (a, 2, FLOOR), (a, 2, CEIL), (b, 2, CEIL)], 'vest'); M.face([(a, -64, FLOOR), (b, -64, FLOOR), (b, 64, FLOOR), (a, 64, FLOOR)], 'lino')
        M.face([(b, -64, CEIL), (a, -64, CEIL), (a, 64, CEIL), (b, 64, CEIL)], 'ceil'); x = s * 246.0; M.face([(x, -64, FLOOR), (x, 64, FLOOR), (x, 64, CEIL), (x, -64, CEIL)], 'vest', both=True)
    e = END - 3; M.face([(-e, -64.5, CEIL + 1), (e, -64.5, CEIL + 1), (e, 64.5, CEIL + 1), (-e, 64.5, CEIL + 1)], 'gum')                                   # dark roof space behind the slats of the stock grilles
    lin = sorted({(y * .992, z - .5) for y, z in rim if z > 145})                                                                                # and the inner side of the roof skin
    for (y0, z0), (y1, z1) in zip(lin, lin[1:]): M.face([(e, y0, z0), (-e, y0, z0), (-e, y1, z1), (e, y1, z1)], 'gum')
    k = (4, 2)[q]                                                # windows: rubber, aluminium, the bar of the upper light, and the glass
    for s in (-1, 1):
        for x in WX:
            z = 107.9; P = lambda o, d: [(x - s * a, s * (SIDE + d), z + b) for a, b in o]; R0, R1 = rounded(55.0, 41.8, 2.2, k), rounded(49.6, 36.6, 4, k); n = len(R0)
            for A, C, ch in ((P(R0, .25), P(R1, 1.3), 'gum'), (P(R1, 1.3), P(R1, -2.6), 'alu')): G = np.array([A + A[:1], C + C[:1]]); M.quads(G, np.stack(np.broadcast_arrays(np.linspace(0, 1, n + 1)[None], np.array((.1, .9))[:, None]), -1), ch, 50, flip=True)
            r = rounded(50.4, 37.4, 4, k); M.fan(P(r, -2.2), None, [(.03 + .94 * (a / 50.4 + .5), .97 - .94 * (b / 37.4 + .5)) for a, b in r], 'glass'); M.box((x, s * (SIDE - .6), z + 6.5), (50, 2.2, 2.6), 'alu', 'alu', None, 0, 'xX' + ('y' if s > 0 else 'Y'))
        for x in (-290.5, 290.5):
            h = 29.6; M.face([(x + s * h, s * (SIDE - 1.8), 47), (x - s * h, s * (SIDE - 1.8), 47), (x - s * h, s * (SIDE - 1.8), 87), (x + s * h, s * (SIDE - 1.8), 87)], 'end', (.15, .22), (.80, .97))                       # the leaves' feet: the stock door ends in a point
            for a in (-13.2, 13.2): r = rounded(19.5, 37.5, 3.5, k); M.fan([(x + a - s * u, s * (SIDE - 1.6), 110 + w) for u, w in r], None, [(.05 + .9 * (u / 19.5 + .5), .95 - .9 * (w / 37.5 + .5)) for u, w in r], 'glass')


def lattice(M, L, y, z0, z1, n, s=5.0, web=2.4, phase=0):
    """girder in the plane y: two chords, uprights, slanted bars, gusset plates"""
    M.bar((-L / 2, y, z0 + s / 2), (L / 2, y, z0 + s / 2), s, s, skip=''); M.bar((-L / 2, y, z1 - s / 2), (L / 2, y, z1 - s / 2), s, s, skip=''); x = np.linspace(-L / 2 + s / 2, L / 2 - s / 2, n + 1); a, b = z0 + s, z1 - s
    for v in x: M.bar((v, y, a), (v, y, b), web * 1.5, web, up=(0, 1.0, 0))
    for i in range(n):
        u, v = ((a, b), (b, a))[(i + phase) % 2]; M.bar((x[i], y, u), (x[i + 1], y, v), web, web, up=(0, 1.0, 0))
        if M.q == 0: M.box((x[i], y, u + (3 if u < v else -3)), (11, web + 1.6, 8), 'paint', 'paint', None, 0, '')


def plate(M, P, ch, uv, f, back, d):
    """thin plate facing y * f with its own back and rim"""
    P = [np.array(p, float) for p in P]; ok = np.cross(P[1] - P[0], P[-1] - P[0])[1] * f > 0; P, uv = (P, list(uv)) if ok else (P[::-1], list(uv)[::-1]); Q = [p - (0, f * d, 0) for p in P]; M.fan(P, ch, uv); M.fan(Q[::-1], back, uv[::-1])
    for i in range(len(P)): j = (i + 1) % len(P); M.face([Q[i], Q[j], P[j], P[i]], 'gum', (.1, .2), (.3, .6))


def semaphore(M, x, y, face, up, tall, name):
    """home signal on its lattice mast; face = the side (+1 / -1 along y) its trains see; up = the arm at clear"""
    w = 3.6; h0 = 47.0; top = h0 + tall; f = face
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)): M.bar((x + a * w, y + b * w, h0), (x + a * w * .7, y + b * w * .7, top), 1.5)
    if M.q < 2:
        n = (7, 4)[M.q]
        for i in range(n):
            z, e = h0 + tall * i / n, h0 + tall * (i + 1) / n; s = 1 if i % 2 else -1
            for d in ((1, 0), (-1, 0), (0, 1), (0, -1)): p = lambda t, zz: (x + (d[0] or t) * w * .85, y + (d[1] or t) * w * .85, zz); M.bar(p(-s, z), p(s, e), .9)
    Y = y + f * (w + 1.2); zc = top - 8; a = math.radians(45 if up else 0); L = 58.0; hh = 11.4; d = np.array((-math.cos(a) * f, 0, math.sin(a))); u = np.array((math.sin(a) * f, 0, math.cos(a))); c = np.array((x, Y, zc))        # the arm points to the right as its driver sees it
    t = np.linspace(0, 2 * math.pi, (17, 11, 7)[M.q])[:-1]
    for rim in ([(-9, -3.4), (L - 6, -3.4), (L - 6, 3.4), (-9, 3.4)], [(L - 5.6 + 5.5 * math.cos(a), 5.5 * math.sin(a)) for a in t]): plate(M, [c + d * s + u * t for s, t in rim], 'arm', [((s + 9) / (L + 9), .5 - t / hh) for s, t in rim], f, 'armb', 1.3)
    if M.q == 2: return
    M.box((x, Y - f * 5, zc), (9, 8, 9), 'black', 'black'); M.lathe([(0, 0), (4.2, 0), (4.2, 5), (2, 7), (0, 7)], 10, 'black', (x + f * 9, y + f * 2, zc - 4)); M.lathe([(0, 0), (5.4, 0), (5.4, 1.2), (0, 3)], 8, 'black', (x, y, top)); M.bar((x + f * 9, y + f * 2, zc - 3), (x, y + f * 2, zc - 3), 1.4)          # bearing, lamp, cap
    M.box((x, Y + f * .4, h0 + 30), (5.4, 1.2, 27), 'wrw', 'wrw', None, 0, ''); letter(M, x, Y + f * 1.2, h0 + 50, f, name)
    M.bar((x + 5.5, y - f * 3, h0), (x + 2.5, y - f * 3, zc), .7); [M.disc((x + 6, y - f * 4.5 + a / 900, h0 + 7), 5, B.rot(0, 0, -a), 'rim', 12) for a in (-90, 90)]                  # pull rod and its wheel
    if M.q == 0: [M.bar((x - 4.4, y - f * 5.2, h0 + 6 + 9 * i), (x + 4.4, y - f * 5.2, h0 + 6 + 9 * i), .8) for i in range(int(tall / 9) - 1)]; M.bar((x - 4.4, y - f * 5.2, h0), (x - 4.4, y - f * 5.2, top - 14), .9); M.bar((x + 4.4, y - f * 5.2, h0), (x + 4.4, y - f * 5.2, top - 14), .9)


def letter(M, x, y, z, f, name, w=10.4, h=9.0):
    c = [(x + f * w / 2, y, z - h / 2), (x - f * w / 2, y, z - h / 2), (x - f * w / 2, y, z + h / 2), (x + f * w / 2, y, z + h / 2)]; plate(M, c, name, ((0, 1), (1, 1), (1, 0), (0, 0)), f, 'gum', .8)


def light_signal(M, x, y, face, name):
    """light signal on a bracket in front of the girder: black screen, hoods, letter above, relay case behind"""
    f = face; Y = y + f * 9; w, h, z = 27, 52, 30.0; c = [(x + f * w / 2, Y, z), (x - f * w / 2, Y, z), (x - f * w / 2, Y, z + h), (x + f * w / 2, Y, z + h)]; plate(M, c, 'head', ((0, 1), (1, 1), (1, 0), (0, 0)), f, 'gum', 1.2); M.box((x, Y - f * 3.4, z + h / 2), (w - 5, 4.6, h - 8), 'black', 'black', None, 0, '')
    for zz in (z + 8, z + h - 12): M.bar((x, y, zz if zz < 47 else 47), (x, Y - f * 4, zz), 3.0, 3.0)
    if M.q == 2: return
    for px, py, r in ((62, 92, 4.7), (148, 92, 4.7), (148, 330, 4.7), (62, 270, 3.6)): dx, dz = (px / 210 - .5) * w, (1 - py / 420) * h; R = np.stack([(1.0, 0, 0), (0, 0, -f), (0, f, 0)], -1).astype(float); [M.lathe(q, (10, 7)[M.q], 'black', (x - f * dx, Y, z + dz), R) for q in ([(r, 0), (r, 5.5), (r - .5, 5.5), (r - .5, 0)],)]
    letter(M, x, Y + f * .6, z + h + 7, f, name); M.bar((x, Y - f * .8, z + h - 4), (x, Y - f * .8, z + h + 9), 1.6)


def bridge(M):
    """signal bridge, 410 x 110 x 50: two lattice girders with a walkway of chequer plate between them; its middle is the origin, z = 0 its lowest line"""
    q = M.q; n = (10, 10, 5)[q]
    for y in (-52, 52): lattice(M, 410, y, 0, 50, n, 5.0, 2.6, int(y > 0))
    M.box((0, 0, 6.6), (406, 100, 1.2), 'plate', 'plate', None, 0, '', ppu=9.0)
    for i, x in enumerate(np.linspace(-200, 200, n + 1)):
        M.bar((x, -50, 3), (x, 50, 3), 5, 5.6)
        if q < 2 and i in (1, n // 2, n): M.bar((x, -50, 47.5), (x, 50, 47.5), 3, 3)
    if q == 0:
        for y in (-50.4, 50.4): [M.bar((-204, y, z), (204, y, z), 1.3, 1.3, 'zinc') for z in (32, 20)]
        [M.bar((x, a, z), (x, b, z), 1.6) for x, a, b in ((-204, -50, -13), (-204, 13, 50), (204, -50, 50)) for z in (45, 33, 20)]; [M.bar((-204, y, 6), (-204, y, 46), 1.8) for y in (-13, 13)]      # rails across the ends, a gap for the ladder
        M.pipe((-203, 46.5, 11), (203, 46.5, 11), 1.5, 'zinc', 6, (1, 1)); M.pipe((-203, 46.5, 14.5), (120, 46.5, 14.5), 1.0, 'black', 6, (1, 1)); M.box((-150, 44, 21), (15, 6, 20), 'zinc', 'zinc', None, .5); M.box((96, 44, 21), (12, 6, 16), 'zinc', 'zinc', None, .5)
    M.bar((145, -56, -.5), (145, 54, -.5), 9, 8, skip=''); M.bar((145, -40, -40), (145, 34, 0), 5, 6); M.bar((141, -45, -44), (96, -52, 2), 4.5, 5); M.bar((149, -45, -44), (194, -52, 2), 4.5, 5)            # the single east leg carries both girders on a beam with its struts
    semaphore(M, -120, 51, 1, True, 88, 'let0'); semaphore(M, 40, 51, 1, False, 72, 'let1'); semaphore(M, 118, -51, -1, False, 88, 'let2'); light_signal(M, -46, -54, -1, 'let1'); light_signal(M, 170, 54, 1, 'let0')
    M.hbox(-205, 205, -55, 55, 0, 8); [M.hbox(-205, 205, y - 3, y + 3, z, z + 6) for y in (-52, 52) for z in (8, 44)]


LEG = 372.0; RISE = 12.0                                    # RISE: the pipes come up that far west of the gallery's end


def leg(M):
    """lattice column 17 x 17 hanging down from its head at z = 0; its foot disappears in the footing"""
    q = M.q; w = 7.2; n = (15, 11, 6)[q]; C4 = ((-1, -1), (1, -1), (1, 1), (-1, 1)); M.box((0, 0, -2), (21, 21, 4), 'paint', 'paint')
    for a, b in C4: M.box((a * w, b * w, -LEG / 2), (LEG, 3.0, 3.0), 'paint', 'paint', B.rot(0, 90), 0, 'xX')
    for i in range(n):
        z, e = -4 - (LEG - 4) * i / n, -4 - (LEG - 4) * (i + 1) / n
        for k in range(4):
            (a, b), (c, d) = C4[k], C4[(k + 1) % 4]; a, b, c, d = (a, b, c, d) if (i + k) % 2 else (c, d, a, b); M.bar((a * w, b * w, z), (c * w, d * w, e), 1.9, 1.2)
            if q == 0 and i % 2: M.bar((a * w, b * w, e), (c * w, d * w, e), 2.2, 1.4)
    M.hbox(-8, 8, -8, 8, -LEG, 0)


def brace(M):
    """crossed bars between two legs 82 apart along y, their middle at the origin, hanging down from z = 0: two bays of 84"""
    for i in range(2 if M.q < 2 else 1):
        a, b = (-6 - 84 * i, -90 - 84 * i) if M.q < 2 else (-6, -174); M.bar((0, -34, a), (0, 34, b), 2.8, 2.0, up=(1.0, 0, 0)); M.bar((1.2, 34, a), (1.2, -34, b), 2.8, 2.0, up=(1.0, 0, 0)); M.bar((0, -34, b), (0, 34, b), 4.2, 3.2)
        if M.q == 0: M.box((.6, 0, (a + b) / 2), (3.6, 13, 13), 'paint', 'paint', None, .4)
    M.hbox(-2, 2, -34, 34, -176, -172)


def ladder(M):
    """steel ladder with its back hoops, 270 high, top at z = 0; climbs along z, the climber's back towards +y"""
    q = M.q; H = 270.0
    for x in (-7.5, 7.5): M.box((x, 0, -H / 2 + 14), (H + 28, 1.8, 2.8), 'paint', 'paint', B.rot(0, 90), 0, 'xX')
    if q == 2: M.box((0, 12, -76), (18, 16, 180), 'grat', 'grat', None, 0, ''); M.hbox(-8, 8, -1.5, 1.5, -H, 0); return
    for i in range(int(H / (11, 22)[q])): z = -H + 6 + i * (11, 22)[q]; M.bar((-7.5, 0, z), (7.5, 0, z), 1.3, 1.3, 'zinc')
    P = [(12.5 * math.cos(a), 10 + 11 * math.sin(a)) for a in np.linspace(-.35, math.pi + .35, (9, 6)[q])]
    for z in np.arange(-H + 100, 14, (34.0, 68.0)[q]): [M.bar((*a, z), (*b, z), .6, 2.2) for a, b in zip(P, P[1:])]; M.bar((-7.5, 0, z), (*P[-1], z), .6, 2.2); M.bar((7.5, 0, z), (*P[0], z), .6, 2.2)
    for a in (P[1], P[len(P) // 2], P[-2]): M.bar((*a, -H + 100), (*a, 14), 1.6, .8)
    M.hbox(-8, 8, -1.5, 1.5, -H, 0)


def lamp(M, x, y, z, d):
    """yard lamp on an arm d long out of the wall"""
    M.bar((x, y, z), (x, y + d, z), 1.4); M.lathe([(7, 0), (6.5, .8), (1.5, 5), (0, 5.2)], 10, 'zinc', (x, y + d * 1.05, z - 5)); M.disc((x, y + d * 1.05, z - 4.6), 5.5, B.rot(0, 0, 180), 'lamp0', 10)


def gantry(M):
    """salt conveyor, 440 x 180 x 70: a clad gallery with a vaulted roof (y -88..4), beside it a railed service walk on brackets and the works' lagged pipes; at the east end the drive house over the full width"""
    q = M.q; y0, y1, x0, x1, xe = -88.0, 4.0, -220.0, 128.0, 220.0; wall = 47.0; n = (10, 6, 4)[q]; ym, hw = (y0 + y1) / 2, (y1 - y0) / 2; prof = lambda e=0.0: [(ym - (hw + e) * math.cos(t), wall - 2 + (22 + e) * math.sin(t)) for t in np.linspace(0, math.pi, n + 1)]
    M.cor((x0, y0), (x1, y0), 2, wall); M.cor((x1, y1), (x0, y1), 2, wall); A = prof(2.5); xs = np.linspace(x0, x1, 3); l = np.concatenate([[0], np.cumsum([math.dist(a, b) for a, b in zip(A, A[1:])])])
    for a, b in zip(xs, xs[1:]): G = np.array([[(x, y, z) for y, z in A] for x in (a, b)]); M.quads(G, np.stack(np.broadcast_arrays(np.array((0, (b - a) * 10 / N))[:, None], (.02 + .96 * l / l[-1])[None]), -1), 'cor', 60, flip=False)            # roof
    e = [(y0, 2.0), (y1, 2.0)] + prof()[::-1]; M.fan([(x0, y, z) for y, z in e][::-1], 'cor', [((y - y0) * 10 / N, .97 - z / 74) for y, z in e][::-1])      # west end, seen only where the transfer house leaves it free
    M.box(((x0 + x1) / 2, ym, 1.5), (x1 - x0, y1 - y0 + 3, 3), 'plate', 'plate', None, 0, 'Zx', ppu=9.0)                     # floor from below; under it two long beams, and cross beams that carry the walk as brackets
    for y in (y0 + 4, y1 - 4): M.bar((x0, y, 2.2), (x1, y, 2.2), 7, 4.4)
    for k, x in enumerate(np.linspace(x0 + 12, x1 - 6, (10, 10, 5)[q])):
        M.bar((x, y0 - 1, 3.4), (x, 89, 3.4), 4.6, 6.6, skip='')
        if q < 2: [M.box((x, y, 25), (3.2, 2.2, 46), 'paint', 'paint', None, 0, 'zZ') for y in (y0 - .4, y1 + .4)]
    span = (x1 - x0) / 9; bay = x0 + 12 + span * 3; L = span * 3 - 10
    for i in range(9):                                           # bands of wired glass on both sides; the board with the name takes three bays of the outer side
        a, b = x0 + 12 + span * i, x0 + span * (i + 1); k = (0, 3, 1, 2)[i % 4]; u = (k / 6 + .004, k / 6 + .496)
        if i not in (3, 4, 5): M.face([(a, y0 - .8, 21), (b, y0 - .8, 21), (b, y0 - .8, 36), (a, y0 - .8, 36)], 'win', u)
        if i != 7: M.face([(b, y1 + .8, 21), (a, y1 + .8, 21), (a, y1 + .8, 36), (b, y1 + .8, 36)], 'win', u)
    M.box((bay + L / 2, y0 - 1.8, 28), (L + 2, 1.8, L * .144 + 2), 'gum', 'gum', None, 0, ''); M.face([(bay, y0 - 2.9, 28 - L * .072), (bay + L, y0 - 2.9, 28 - L * .072), (bay + L, y0 - 2.9, 28 + L * .072), (bay, y0 - 2.9, 28 + L * .072)], 'txt0')
    d = x0 + 6 + span * 7.5; M.face([(d + 10, y1 + 1, 7), (d - 10, y1 + 1, 7), (d - 10, y1 + 1, 43), (d + 10, y1 + 1, 43)], 'door'); M.box(((x0 + x1) / 2, 24, 7.6), (x1 - x0, 38, 1.4), 'grat', 'grat', None, 0, '', ppu=7.0)              # walk with its rail
    for z in ((26, 44) if q < 2 else (44,)): M.bar((x0, 43, z), (x1, 43, z), 2.0)
    if q < 2: M.bar((x0, 43, 10.5), (x1, 43, 10.5), .8, 5.0)
    for x in np.linspace(x0 + 1, x1 - 1, (12, 7, 4)[q]): M.bar((x, 43, 5), (x, 43, 45), 2.0)
    for y, rad, z in ((56.5, 9.5, 17.5), (76.5, 7.0, 15.0)):                # lagged pipes on saddles
        k = (14, 9, 6)[q]; c = (x0 - RISE, y); M.pipe((c[0] + rad * .7, y, z), (x1 + 4, y, z), rad, 'zinc', k); M.pipe((*c, z - rad * .7), (*c, -300), rad, 'zinc', k); M.lathe([(0, -rad * 1.08), (rad * .76, -rad * .76), (rad * 1.08, 0), (rad * .76, rad * .76), (0, rad * 1.08)], k, 'zinc', (*c, z))
        if q == 0: [M.tube((x, y, z), (x + 1.6, y, z), rad + .7, n=14, side='zinc', cap='zinc', caps=(1, 1)) for x in np.linspace(x0 + 30, x1 - 20, 7)]
    if q < 2:
        for x in np.linspace(x0 + 12, x1 - 6, 10)[::3]: M.box((x, 66, 7.4), (5, 40, 2.4), 'paint', 'paint', None, 0, '')
    H = 63.0; ov = 3.0; mx = (x1 + xe) / 2                          # drive house
    for a, b in (((x1, -90), (xe, -90)), ((xe, -90), (xe, 90)), ((xe, 90), (x1, 90)), ((x1, 90), (x1, -90))): M.cor(a, b, 0, H)
    v = [(x1 - ov, -90 - ov, H - 1), (xe, -90 - ov, H - 1), (xe, 90 + ov, H + 5), (x1 - ov, 90 + ov, H + 5)]; M.face(v, 'cor', (0, .45)); M.face([(p[0], p[1], p[2] - 5) for p in v[::-1]], 'under')
    for a, b in zip(v, v[1:] + v[:1]): M.face([(a[0], a[1], a[2] - 5), (b[0], b[1], b[2] - 5), b, a], 'zinc', (0, 1), (0, .2))
    M.box((mx, 0, .6), (xe - x1, 180, 1.2), 'plate', 'plate', None, 0, 'Z', ppu=9.0); [M.bar((x, -90, 3), (x, 90, 3), 6, 6, skip='') for x in (x1 + 3, xe - 3)]
    for f in (-1, 1): M.face([(mx + f * 24, f * 90.8, 22), (mx - f * 24, f * 90.8, 22), (mx - f * 24, f * 90.8, 46), (mx + f * 24, f * 90.8, 46)], 'win', (0, .6))
    M.face([(xe + .8, -62, 28), (xe + .8, 6, 28), (xe + .8, 6, 49), (xe + .8, -62, 49)], 'win', (0, .8)); [M.face([(xe + .9, y, 26), (xe + .9, y + 20, 26), (xe + .9, y + 20, 49), (xe + .9, y, 49)], 'louvre') for y in (30, 60)]
    if q < 2: M.lathe([(9, -2), (9, 9), (13, 10), (4, 17), (0, 17.5)], 12, 'zinc', (xe - 42, 40, H + 3)); M.pipe((xe - 70, 78, H), (xe - 70, 78, H + 22), 2.4, 'rust', 8, (0, 1)); lamp(M, x1 + 30, -90, 53, -8)
    cx, cy = 204.0, -58.0; U = ((-1, -1), (1, -1), (1, 1), (-1, 1)); ring = lambda r, z, dx=1: [(cx + dx + u * r, cy + w * r, z) for u, w in U]; T, F, E = ring(13, 1, 0), ring(10.5, -28), ring(9.5, -168)            # chute down to the loading road's roof: hopper mouth, pipe with collars, a slide gate, a collar on the roof
    for P, Q in ((T, F), (F, E)):
        for i in range(4): j = (i + 1) % 4; M.face([Q[i], Q[j], P[j], P[i]], 'paint', (.1 * i, .1 * i + .06), (.2, .98))
    for z, k, t, c in ((-28, 12.6, 3.4, 'paint'), (-80, 12.2, 3.4, 'paint'), (-135, 13, 8, 'zinc')): M.box((cx + 1, cy, z), (2 * k, 2 * k, t), c, c, None, .4, '')
    M.face(E[::-1], 'black')
    if q == 0: M.bar((cx + 8, cy, -58), (cx + 19, cy, -58), 1.8, 1.8, 'zinc', skip=''); M.disc((cx + 19.2, cy, -58), 7, np.stack([(0, 1.0, 0), (0, 0, 1.0), (1.0, 0, 0)], -1), 'rim', 14); M.disc((cx + 19, cy, -58), 7, np.stack([(0, -1.0, 0), (0, 0, 1.0), (-1.0, 0, 0)], -1), 'rim', 14)
    M.hbox(x0, x1, y0, y1, 0, 66); M.hbox(x0, x1, y1, 90, 0, 9); M.hbox(x1, xe, -90, 90, 0, 68); M.hbox(x0, x1, 41, 45, 9, 45); M.hbox(cx - 11, cx + 13, cy - 12, cy + 12, -134, 0); M.hbox(x0 - RISE - 9, x0 - RISE + 9, 47, 84, -300, 9)


def house(M):
    """transfer house on the roof of the goods shed, where the band takes up the salt: 98 x 94, its walls run down through the roof (z = 0 lies level with the gallery's floor)"""
    q = M.q; a, b, z0, z1 = 49.0, 47.0, -58.0, 86.0; P = [(-a, -b), (a, -b), (a, b), (-a, b)]; [M.cor(P[i], P[(i + 1) % 4], z0, z1) for i in range(4)]
    for s in (-1, 1): M.fan([(s * a, -s * b, z1), (s * a, s * b, z1), (s * a, 0, z1 + 24)], 'cor', [(.02, .98), (.48, .98), (.25, .3)])
    for s in (-1, 1):
        A, C, D, E = (s * -(a + 5), s * (b + 5) * 1.0, z1 - 2.6), (s * (a + 5), s * (b + 5) * 1.0, z1 - 2.6), (s * (a + 5), 0, z1 + 25), (s * -(a + 5), 0, z1 + 25); v = [C, A, E, D]; M.face(v, 'cor', (0, .53)); M.face([(p[0], p[1], p[2] - 2) for p in v[::-1]], 'under'); M.face([(C[0], C[1], C[2] - 3), (A[0], A[1], A[2] - 3), A, C], 'zinc', (0, .8), (0, .1))
        for x in (-a - 5, a + 5): M.bar((x, s * (b + 5), z1 - 4), (x, 0, z1 + 23.6), 1.6, 5.5, 'zinc', 'zinc', skip='')       # verge boards
        u, v = (40, -14)[::s]; M.face([(u, s * (b + .8), 12), (v, s * (b + .8), 12), (v, s * (b + .8), 34), (u, s * (b + .8), 34)], 'win', (.01, .66))
        M.face([(s * 42, s * (b + 1), 44), (-s * 42, s * (b + 1), 44), (-s * 42, s * (b + 1), 62), (s * 42, s * (b + 1), 62)], 'txt1')
    [M.box((x, y, (z0 + z1) / 2 - 2), (3.4, 3.4, z1 - z0 - 4), 'paint', 'paint', None, 0, 'zZ') for x in (-a, a) for y in (-b, b)]; M.face([(-20, -b - 1, 66), (20, -b - 1, 66), (20, -b - 1, 77.6), (-20, -b - 1, 77.6)], 'txt2')
    M.face([(-a - .8, 30, 44), (-a - .8, -30, 44), (-a - .8, -30, 70), (-a - .8, 30, 70)], 'win', (0, .8)); M.face([(a + .8, -20, z1 - 24), (a + .8, 20, z1 - 24), (a + .8, 20, z1 - 2), (a + .8, -20, z1 - 2)], 'louvre')
    if q < 2: M.lathe([(7, -5), (7, 8), (11, 9), (3.5, 16), (0, 16.4)], 12, 'zinc', (-20, 0, z1 + 24)); M.pipe((38, 6, z1 + 16), (38, 6, z1 + 60), .9, 'rust', 5, (0, 1)); M.pipe((a - 5, -b - 2.6, z0), (a - 5, -b - 2.6, z1 - 5), 2.2, 'zinc', 7); lamp(M, -46, -b, z1 - 20, -9)      # vent, conductor, down pipe, lamp
    M.hbox(-a, a, -b, b, z0, z1); M.hull([(x, y, z) for x in (-a, a) for y, z in ((-b, z1), (b, z1), (0, z1 + 24))])


def footing(M):
    """concrete foot 34 x 34 with its base plate and bolts, top at z = 14, 40 deep"""
    M.box((0, 0, -13), (34, 34, 54), 'concrete', 'concrete', None, 1.6 if M.q < 2 else 0, 'z'); M.box((0, 0, 14.8), (25, 25, 1.8), 'rust', 'rust', None, .3 if not M.q else 0, 'z') if M.q < 2 else None
    if M.q == 0: [B.bolt(M, (x * 10, y * 10, 15.6)) for x in (-1, 1) for y in (-1, 1)]
    M.hbox(-17, 17, -17, 17, -40, 14)


# name: (maker, surface, tint for the drawings and for rail_extra.py)
STEEL = '98 112 100'
MODELS = {'coach': (coach, 'metal', None), 'bridge': (bridge, 'metal', STEEL), 'leg': (leg, 'metal', STEEL), 'brace': (brace, 'metal', STEEL), 'ladder': (ladder, 'metal', STEEL), 'gantry': (gantry, 'metal', STEEL), 'house': (house, 'metal', STEEL), 'footing': (footing, 'concrete', None)}
FAR = {'coach': (0, 50, 130), 'bridge': (0, 60, 150), 'gantry': (0, 60, 150), 'house': (0, 60, 150)}


def mesh(name, q):
    if 'cor' not in (Mesh.CH or {}): Mesh.CH = dict(json.load(open(B.OUT + '/charts.json')), **json.load(open(OUT + '/charts.json')))
    M = Mesh(q, sum(map(ord, name))); MODELS[name][0](M); return M


def clean(M):
    P, NN, U, S = M.done(); ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 2e-3; P, NN, U, S = P[ok], NN[ok], U[ok], S[ok]; assert np.isfinite(P).all() and np.isfinite(NN).all() and np.isfinite(U).all(); return P, NN, U, S


def smd(path, P, NN, U, S):
    """axes as make_props.smd: the compiler turns them back"""
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']; assert set(map(str, S)) <= set(SLOT), set(S)
    for m in SLOT:
        for p, n, u in zip(P[S == m], NN[S == m], U[S == m]): L.append('cf_rail_' + m); L += ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (p[j][1], -p[j][0], p[j][2], n[j][1], -n[j][0], n[j][2], u[j][0], 1 - u[j][1]) for j in (0, 1, 2)]
    open(path, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


def models(names=()):
    import modelio; d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); j = OUT + '/props.json'; J = json.load(open(j)) if os.path.exists(j) and names else {}
    for m in names or MODELS:
        tri, ms, used, hs = [], [], set(), []
        for q in (0, 1, 2):
            M = mesh(m, q); P, NN, U, S = clean(M); tri.append(len(P)); used |= set(map(str, S)); n = 'cf_rail_%s_lod%d' % (m, q); ms.append(n); smd('%s/%s.smd' % (d, n), P, NN, U, S)
            if not q: H = [B.thin(h) for h in M.hulls]; X = P.reshape(-1, 3); lo, hi = X.min(0), X.max(0)
        for k, h in enumerate(H): n = 'cf_rail_%s_hull%d' % (m, k); modelio.write_hull_smd('%s/%s.smd' % (d, n), [h]); hs.append(n)
        open('%s/cf_rail_%s.vmdl' % (d, m), 'w', newline='\n').write(modelio.vmdl_text('cf_rail_' + m, REL, ms, [('cf_rail_%s.vmat' % s, SLOT[s]) for s in SLOT if s in used], hs, surface=MODELS[m][1], lod_thresholds=[v / modelio.LOD_SCALE for v in FAR.get(m, (0, 40, 100))]))
        J[m] = dict(tris=tri, min=lo.round(1).tolist(), max=hi.round(1).tolist(), hulls=len(H), slots=sorted(used)); print('%-9s %5d %5d %4d  %5d..%5d %5d..%5d %5d..%5d  %d hulls %s' % (m, *tri, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], len(H), ' '.join(sorted(used))), flush=True)
    json.dump(J, open(j, 'w'), indent=1)


def check():
    import re; d = ADD + '/' + REL; J = json.load(open(OUT + '/props.json')); bad = []; mb = 0
    for m, v in J.items():
        a, b, c = v['tris']; bad += ['%s: %d triangles near' % (m, a)] * (a >= 5000) + ['%s: distance meshes are not lighter: %s' % (m, v['tris'])] * (not a > b > c) + ['%s: %d triangles far' % (m, c)] * (c > 600) + [m + ': no hull'] * (not v['hulls'] and m != 'coach')
    if set(J) != set(MODELS): bad.append('models %s' % sorted(set(J) ^ set(MODELS)))
    for f in sorted(os.listdir(d)):
        if f.endswith('.vmat'): s = open(d + '/' + f, encoding='utf8').read(); bad += ['%s: no picture %s' % (f, p) for p in re.findall(r'"(models/[\w/]+\.png)"', s) if not any(os.path.exists(r + '/' + p) for r in (ADD, B.ADD))]; ks = re.findall(r'^\t"?(Texture\w+)"?\s', s, re.M); bad += [f + ': a picture key twice'] * (len(ks) != len(set(ks)))
    for f in sorted(os.listdir(d + '/tex')): w, h = Image.open(d + '/tex/' + f).size; mb += w * h * (1.0 if 'color' in f or 'normal' in f else .5) * 4 / 3 / 1e6
    print('make_rail check: %d models, %.0f MB of pictures in video memory' % (len(J), mb)); [print(' ', b) for b in bad]; print('ok' if not bad else 'NOT ok'); return bool(bad)


# ================================================================ drawing on the graphics card
class Card:
    VS = '#version 330\nin vec3 p, n; in vec2 t; uniform mat4 m; out vec3 K, Q; out vec2 T; void main(){ K = n; T = t; Q = p; gl_Position = m * vec4(p, 1.); }'
    FS = '''#version 330
in vec3 K, Q; in vec2 T; out vec4 o; uniform sampler2D tex, msk; uniform vec3 tint, eye; uniform int mag, kind;
void main(){ if(!gl_FrontFacing && mag == 1){ o = vec4(1, 0, 1, 1); return; } vec3 n = normalize(K); vec4 k = texture(tex, T); float a = texture(msk, T).r; if(kind == 0 && k.a < .45) discard;
  vec3 c = pow(k.rgb, vec3(2.2)); if(kind != 2) c *= mix(vec3(1), pow(tint, vec3(2.2)), a); if(kind == 3) c = mix(c, vec3(.66, .71, .75), smoothstep(.66, .86, n.z) * .92);
  vec3 l = vec3(.42, .46, .52) * (.62 + .38 * n.z) + vec3(1., .92, .8) * .62 * max(0., dot(n, normalize(vec3(.45, -.7, .55)))) + .12 * max(0., dot(n, normalize(eye - Q))); c = kind == 2 ? c * (l * .55 + vec3(1., .78, .5) * a * 1.6) : c * l * 1.35; c = c * 1.15 / (1. + .25 * c); o = vec4(pow(c, vec3(1 / 2.2)), kind == 1 ? .30 : 1.); }'''

    def __init__(s, size=(1100, 660)):
        sys.path[:0] = [B.ROOT + '/test/gen', B.ROOT + '/tools/gen']; import moderngl, ground_view, view; s.G, s.V, s.gl = ground_view, view, moderngl; s.c = moderngl.create_standalone_context(require=330); s.p = s.c.program(vertex_shader=s.VS, fragment_shader=s.FS); s.W, s.H = size; s.tex = {}; s.cache = OUT + '/look/stock.json'; os.makedirs(OUT + '/look', exist_ok=True)

    def picture(s, m):
        if m not in s.tex:
            out = B.ADD + '/models/coldfront/out/tex/cf_out_'; own = {'rail': (ADD + '/' + REL + '/tex/cf_rail_', 'tint'), 'in': (ADD + '/' + REL + '/tex/cf_rail_in_', 'glow'), 'hard': (out + 'hard_', 'tint'), 'wood': (out + 'wood_', 'tint'), 'snow': (out + 'snow_', None)}.get(m)
            if own: a = np.asarray(Image.open(own[0] + 'color.png').convert('RGBA')); b = np.asarray(Image.open(own[0] + own[1] + '.png').convert('L')) if own[1] else np.zeros((4, 4), 'u1')
            else: a = s.G.cutout(m, 1024)[0]; b = np.full((4, 4), 255, 'u1')
            t = []
            for v, n in ((a, 4), (b, 1)): x = s.c.texture((v.shape[1], v.shape[0]), n, v.copy().tobytes()); x.build_mipmaps(); x.anisotropy = 8; t.append(x)
            s.tex[m] = t
        return s.tex[m]

    def stock(s, names):
        import subprocess; b = json.load(open(s.cache)) if os.path.exists(s.cache) else {}; need = [m + '_c' for m in dict.fromkeys(names) if m + '_c' not in b]
        if need: i, o = OUT + '/look/in.json', OUT + '/look/out.json'; json.dump(need, open(i, 'w')); subprocess.run(['node', B.ROOT + '/test/gen/ground_props.mjs', i, o, s.G.VPK], check=True); b.update(json.load(open(o))); json.dump(b, open(s.cache, 'w'))
        return {m: b[m + '_c'] for m in names}

    def shot(s, items, eye, tgt, fov=50, mag=0, text=''):
        """items: (own model's name or stock path, place, yaw, tint '255 255 255' or None, distance step or stock scale)"""
        c = s.c; fb = c.framebuffer([c.renderbuffer((s.W, s.H), samples=4)], c.depth_renderbuffer((s.W, s.H), samples=4)); fin = c.framebuffer([c.renderbuffer((s.W, s.H))]); fb.use(); fb.clear(.66, .70, .73, 1., 1.); c.enable(s.gl.DEPTH_TEST); (c.disable if mag else c.enable)(s.gl.CULL_FACE); c.blend_func = s.gl.SRC_ALPHA, s.gl.ONE_MINUS_SRC_ALPHA
        eye = np.array(eye, float); d = np.array(tgt, float) - eye; s.p['m'].write(s.V.matrix(tuple(map(float, eye)), math.degrees(math.atan2(d[1], d[0])), math.degrees(math.asin(d[2] / np.linalg.norm(d))), fov, s.W / s.H, 2, 20000).T.astype('f4').tobytes()); s.p['eye'] = tuple(map(float, eye)); s.p['mag'] = mag; s.p['tex'] = 0; s.p['msk'] = 1; D = []; st = s.stock([i[0] for i in items if '/' in i[0]])
        for name, at, yaw, tint, *x in items:
            R = B.rot(yaw); tint = tuple(int(v) / 255 for v in (tint or '255 255 255').split()); k = x[0] if x else 0
            if '/' in name:
                for g in st[name]: P = np.array(g['P']).reshape(-1, 3) * (k or 1); I = np.array(g['I'], int).reshape(-1, 3); T = P[I]; n = unit(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])); m = g['material']; D.append((m if m.endswith('.vmat') else m + '.vmat', T, np.repeat(n[:, None], 3, 1), np.array(g['T'] or np.zeros(len(P) * 2)).reshape(-1, 2)[I], R, at, tint))
            else: P, NN, U, S = clean(mesh(name, k)); D += [(SLOT['glass'] if m == 'glass' else str(m), P[S == m], NN[S == m], U[S == m], R, at, tint) for m in np.unique(S)]
        for m, P, NN, U, R, at, tint in sorted(D, key=lambda q: 'glass' in q[0]):
            g = 'glass' in m; kind = 1 if g else 2 if m == 'in' else 3 if m in ('rail', 'hard', 'wood') else 0; v = np.concatenate([P.reshape(-1, 3) @ R.T + np.array(at, float), NN.reshape(-1, 3) @ R.T, U.reshape(-1, 2)], 1).astype('f4'); s.p['kind'] = kind; s.p['tint'] = tint; a, b = s.picture(m); a.use(0); b.use(1); (c.enable if g else c.disable)(s.gl.BLEND); c.vertex_array(s.p, [(c.buffer(v.tobytes()), '3f 3f 2f', 'p', 'n', 't')]).render()
        c.copy_framebuffer(fin, fb); im = Image.frombytes('RGB', (s.W, s.H), fin.read(components=3)).transpose(1); ImageDraw.Draw(im).text((6, 4), text, fill=(0, 0, 0)); return im


RC = 'models/props/de_train/hr_train_s2/train_railcars/'; COACH = RC + 'train_railcar_passenger_wagon_01_color_01.vmdl'; DOOR = RC + 'train_railcar_door_01_a.vmdl'; BOGIE = RC + 'train_railcar_wheelset_01.vmdl'
def coach_set(q=0): return [(COACH, (0, 0, 0), 0, None), ('coach', (0, 0, 0), 0, None, q)] + [(DOOR, (x, s * 65.5, 43), 0 if s < 0 else 180, None) for x in (-290.5, 290.5) for s in (-1, 1)] + [(BOGIE, (x, 0, 0), 0, None) for x in (-256, 256)]


def draw(names, q=0, mag=0):
    C = Card()
    for m in names or MODELS:
        it = coach_set(q) if m == 'coach' else [(m, (0, 0, 0), 0, MODELS[m][2], q)]; P = clean(mesh(m, q))[0]; lo, hi = P.min((0, 1)), P.max((0, 1)); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) * (.80 if m != 'coach' else .62); ims = []
        for t, a, e in (('front', -80, 4), ('back', 100, 4), ('west', 200, 8), ('east', -20, 8), ('above', -50, 38), ('below', 60, -30)): a, e = math.radians(a), math.radians(e); ims.append(C.shot(it, c + np.array((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) * r, c, 58, mag, '%s %s' % (m, t)))
        S = Image.new('RGB', (C.W * 2, C.H * 3)); [S.paste(i, (k % 2 * C.W, k // 2 * C.H)) for k, i in enumerate(ims)]; S.save('%s/look/%s%s.jpg' % (OUT, m, '_mag' if mag else '_q%d' % q if q else ''), quality=88); print('drawn', m, flush=True)


def main():
    a = sys.argv[1:] or ['all']; n = [x for x in a[1:] if x in MODELS]; o = {x.split('=')[0]: int(x.split('=')[1]) for x in a if '=' in x}
    if a[0] in ('all', 'sheets'): sheets()
    if a[0] in ('all', 'sheets', 'models'): materials()
    if a[0] in ('all', 'models'): models(n)
    if a[0] == 'draw': draw(n, o.get('q', 0), o.get('mag', 0))
    if a[0] in ('all', 'models', 'check'): return check()


if __name__ == '__main__': sys.exit(main())
