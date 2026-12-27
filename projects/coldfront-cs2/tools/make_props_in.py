"""make_props_in.py: the furniture of mg_coldfront the game has no model for: beds, bunks, wardrobe, tile stove, counters, filled shelves, travel trunk, switchboard, medicine cabinet, sacks.

  python tools/make_props_in.py all | sheet | models | check | draw [names] [q=1]      -> <out>/addon (addon form), <out>/props_in.json (bounds, triangles); draw -> <notes>/in_<names>.jpg, processor only
One picture sheet of 2048 for all of them (oak, pine, painted board, iron, enamel, hammered steel, vulcan fibre, glazed tiles, wool, linen, dials, labels, file backs): colour, normal, roughness, occlusion.
The painter's and mesh builder's tools are those of tools/make_props.py. A model's x = along the wall, y = away from it (0 = the wall, the front looks to +y), z = up from the floor; three meshes each.
Used by tools/gen/props_in.py. AI-generated (Claude) for skink52. Checked offline."""
import json, math, os, sys
os.environ['COLDFRONT_PROPS'] = os.environ.get('COLDFRONT_PROPS_IN', 'F:/CS2Offload/coldfront_partb_20261228/inside')
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); sys.path.insert(0, HERE)
import make_props as B
from make_props import noise, step, mix, rgb, rng, rot, level, N
OUT, ADD, REL, NOTES = B.OUT, B.ADD, 'models/coldfront/in', 'D:/work/warfare3/look2/inside'; B.REL = REL
FACTS = OUT + '/props_in.json'; CHARTS = OUT + '/charts_in.json'


# ================================================================ the sheet
def flat(col, h, w): return np.broadcast_to(rgb(col), (h, w, 3)).astype('f4').copy()


def grime(q, seed, k=.35, cell=150): h, w = q.shape[:2]; return q * (1 - k * step(.45, 1, noise(h, w, cell, seed, 4, .6)))[..., None]


def polished(i, h, mean, con=1.1):
    """planed and varnished board: the plank picture, its cracks filled, varnish gone where hands and shoes come"""
    q, H = B.board(i, N, h, mean, con, (1, 4, 2)[i % 3], .12); wear = step(.62, .9, noise(h, N, 70, 700 + i, 4, .6, 3.0)); return mix(q, level(q, 'a98a62', 1.0), wear * .35), H * .35, .42 + .35 * wear


def text(d, xy, s, size, fill):
    try: f = ImageFont.truetype('C:/Windows/Fonts/georgiab.ttf', size)
    except OSError: f = ImageFont.load_default()
    d.text(xy, s, fill, f, anchor='mm')


def ink(c): return tuple(int(x * 255) for x in rgb(c))


def sheet():
    S = B.Sheet('in', '5a4a38'); y = 0
    for n, i, m in (('oak0', 0, '5c4029'), ('oak1', 1, '54391f'), ('oak2', 2, '66482f'), ('pine0', 3, '93775a'), ('pine1', 4, '857056')):
        q, H, R = polished(i, 96, m); S.put(n, 0, y, q, H, R + (.2 if n[0] == 'p' else 0), tile=True); y += 96
    Y, X = np.mgrid[0:96, 0:N].astype('f4'); k = (Y // 48).astype(int); w = 2048 / 15; x = (X + k * w * .37) % N; i = (x // w).astype(int); a, b = x % w, Y % 48; e = np.minimum(np.minimum(a, w - a), np.minimum(b, 47 - b)); t = rng(712).uniform(.72, 1.18, (2, 16))[k, i]; g = noise(96, N, 9, 713, 3, .6); q = flat('86503a', 96, N) * (t * (.8 + .4 * g))[..., None]; m = step(1.5, 5, e)      # two courses of loose bricks, 9 u long, 3 high
    S.put('brick', 0, y, mix(flat('2a211b', 96, N), q, m), m * 5 + g * 1.6, .92, tile=True); y += 96
    r = noise(128, N, 40, 720, 5, .62); fl = step(.7, .8, noise(128, N, 30, 721, 4, .6)); S.put('iron', 0, y, mix(flat('34322f', 128, N) * (.75 + .5 * r)[..., None], flat('5b3d29', 128, N), fl * .6), r * 2.2 + noise(128, N, 6, 722, 2) * .8, .62 + .25 * fl, tile=True); y += 128
    chip = step(.93, .95, noise(128, N, 34, 730, 5, .66)); ring = nd.gaussian_filter(chip, 5, mode='wrap'); q = grime(flat('dedcd2', 128, N), 731, .16); q = mix(q, flat('9a7048', 128, N), np.clip(ring * 1.2, 0, .6)); S.put('enam', 0, y, mix(q, flat('2b2624', 128, N), chip), (1 - chip) * 2.0, .22 + .4 * chip + .2 * ring, tile=True); y += 128
    ham = noise(256, N, 9, 740, 2, .5); chip = np.clip(step(.88, .91, noise(256, N, 40, 741, 5, .66)) + B.scratch(256, N, 742, 60) * .7, 0, 1); q = grime(flat('66706c', 256, N) * (.9 + .16 * ham)[..., None], 743, .3); S.put('steel', 0, y, mix(q, flat('6c5846', 256, N), chip), ham * 1.6 + (1 - chip) * 1.5, .48 + .3 * chip, tile=True); y += 256
    g = noise(128, N, 5, 750, 2, .5); sc = B.scratch(128, N, 751, 160); w = step(.6, .9, noise(128, N, 70, 752, 4, .6)); q = flat('553a25', 128, N) * (.8 + .3 * g)[..., None]; S.put('fibre', 0, y, mix(q, flat('9a7b58', 128, N), np.clip(sc * .8 + w * .35, 0, 1)), g * 1.6 - sc * 1.5, .6 + .2 * w, tile=True); y += 128
    # glazed stove tiles, 4 x 4, each with a raised frame and a rosette
    s = 512; Y, X = np.mgrid[0:s, 0:s].astype('f4'); u, v = X % 128 - 63.5, Y % 128 - 63.5; e = 64 - np.maximum(np.abs(u), np.abs(v)); joint = 1 - step(1.5, 4, e); fr = step(5, 9, e) * (1 - step(15, 19, e)); d = np.hypot(u, v); a = np.arctan2(v, u); ros = np.clip(1 - np.abs(d - 24 - 7 * np.cos(a * 8)) / 5, 0, 1) + np.clip(1 - d / 9, 0, 1)
    ids = (X // 128 + 4 * (Y // 128)).astype(int); tone = rng(760).uniform(.82, 1.14, 16)[ids]; H = step(1.5, 6, e) * 5 + fr * 3 + ros * 3; pool = nd.gaussian_filter(H, 5) - H; q = flat('34503f', s, s) * (tone * (1 - .10 * np.clip(pool, -3, 3)))[..., None]; q = q * (.92 + .16 * noise(s, s, 60, 761))[..., None]; cr = np.clip(1 - np.abs(noise(s, s, 30, 762, 4, .55) - .5) / .010, 0, 1); q *= (1 - .22 * cr)[..., None]
    S.put('glaze', 0, y, mix(q, flat('6e675a', s, s), joint), H, .16 + .6 * joint, g=0)
    W = B.weave(s, s, 4.0, 770); f = noise(s, s, 120, 771, 4, .55, 1.6); q = flat('5e6152', s, s) * (.55 + .5 * W + .3 * (f - .5))[..., None]; st = (np.abs(Y - 60) < 13) | (np.abs(Y - 100) < 5); q = mix(q, q * rgb('c9b9a0') * 2.2, st * .8); S.put('wool', 512, y, q, W * 2 + f * 16, .97)
    W = B.weave(s, s, 2.6, 780); f = noise(s, s, 90, 781, 4, .55); q = flat('d6d0c0', s, s) * (.8 + .2 * W + .2 * (f - .5))[..., None]; q = mix(q, flat('5f6f84', s, s), ((X % 22 < 2.5) | (np.abs(X % 22 - 4.5) < .6)) * .7); S.put('linen', 1024, y, q[:384, :256], (W * 1.2 + f * 14)[:384, :256], .95)
    W = B.weave(384, 256, 3.4, 782); f = noise(384, 256, 60, 783, 4, .6); Y2, X2 = np.mgrid[0:384, 0:256].astype('f4'); q = flat('cdbf9f', 384, 256) * (.70 + .30 * W + .34 * (f - .5) - .16 * (np.abs(X2 - 127.5) / 128) ** 4)[..., None]; q = mix(q, flat('4c5c74', 384, 256), ((np.abs(Y2 - 146) < 5) | (np.abs(Y2 - 162) < 2.5)) * (.45 + .4 * f)); S.put('jute', 1280, y, q, W * 2.2 + f * 12, .96)      # sacks: coarse, two blue threads along them
    W = B.weave(128, s, 3.0, 785); f = noise(128, s, 60, 786, 4, .55); S.put('red', 1024, y + 384, flat('7c2f24', 128, s) * (.6 + .5 * W + .2 * (f - .5))[..., None], W * 1.6 + f * 6, .95)
    q, H = B.rings(256, 790, '7a5a3a', '4a321e', .3, False, 1.3); S.put('end', 1536, y, q, H * .5, .7); Y, X = np.mgrid[0:256, 0:256].astype('f4'); d = np.hypot(X - 127.5, Y - 127.5)
    for k in range(2):
        im = Image.new('RGB', (256, 256), (226, 220, 200)); D = ImageDraw.Draw(im); D.ellipse((4, 4, 251, 251), None, (40, 38, 36), 12)
        for i in range(31): t = math.radians(-215 + i * 250 / 30); l = 20 if i % 5 == 0 else 10; D.line([128 + 104 * math.cos(t), 128 + 104 * math.sin(t), 128 + (104 - l) * math.cos(t), 128 + (104 - l) * math.sin(t)], (30, 28, 26), 4 if i % 5 == 0 else 2)
        t = math.radians((-150, -80)[k]); D.line([128, 150, 128 + 84 * math.cos(t), 150 + 84 * math.sin(t)], (150, 30, 24), 5); D.ellipse((116, 138, 140, 162), (30, 30, 30)); text(D, (128, 200), 'VA'[k], 40, (30, 28, 26)); S.put('dial%d' % k, 1792 if k else 1536, y + (0 if k else 256), grime(np.asarray(im, 'f4') / 255, 795 + k, .3), step(112, 118, d) * 6, .25)
    g = noise(256, 256, 40, 799, 4); S.put('brass', 1792, y + 256, flat('8d6f3a', 256, 256) * (.7 + .5 * g)[..., None], g * 1.5, .34); y += 512
    back = ('6b6f6a', '7d6548', '4e5b6b', '8a8674', '6e4238', '5f6b4f'); r = rng(800)
    for i in range(16):                                               # file backs
        im = Image.fromarray((flat(back[i % 6], 208, 64) * 255).astype('u1')); D = ImageDraw.Draw(im); D.rectangle((10, 34, 53, 104), (222, 214, 192), (60, 54, 46)); text(D, (32, 54), '%d' % (71 + i), 22, (40, 36, 34)); [D.line((15, 74 + 9 * j, 48 - int(r.integers(0, 14)), 74 + 9 * j), (70, 66, 80), 2) for j in range(3)]; D.ellipse((23, 146, 41, 164), (24, 22, 20), (170, 164, 150), 3)
        e = np.minimum(1, np.minimum(np.arange(64), 63 - np.arange(64)) / 5)[None] * np.ones((208, 1)); S.put('file%d' % i, i * 64, y, grime(np.asarray(im, 'f4') / 255, 810 + i, .4, 60) * (.8 + .2 * e)[..., None], (e * 3).astype('f4'), .82, g=1)
    for i, (w, a, b) in enumerate((('KAFFEE', 'a03a2c', 'e6d7a8'), ('MEHL', '3b5a80', 'e9e3d2'), ('SALZ', 'c9c3b0', '2f3b52'), ('ERBSEN', '4e7040', 'eee0b0'), ('KAKAO', '6a4228', 'e4c98a'), ('ZUCKER', 'd8cfb4', '9a3a30'), ('SENF', 'c39a3c', '3b2a1c'), ('TEE', '2f5a50', 'dcc98c'))):
        im = Image.fromarray((flat(a, 208, 128) * 255).astype('u1')); D = ImageDraw.Draw(im); c = ink(b); D.rectangle((0, 14, 127, 22), c); D.rectangle((0, 184, 127, 192), c); D.ellipse((14, 46, 113, 150), None, c, 5); text(D, (64, 98), w, 23, c); [D.line((34, 124 + 8 * j, 94, 124 + 8 * j), c, 2) for j in range(2)]
        rs = step(.78, .84, noise(208, 128, 30, 830 + i, 4, .6)); S.put('tin%d' % i, 1024 + i * 128, y, mix(grime(np.asarray(im, 'f4') / 255, 840 + i, .3, 60), flat('6a4a32', 208, 128), rs * .8), (1 - rs) * 1.2, .34 + .4 * rs, g=2)
    y += 208
    for i, (c, l) in enumerate((('4a2c18', 'd8cfb4'), ('2f4a34', 'd8cfb4'), ('b9b4a4', 'cfc6a8'), ('6a5a3c', 'e2dccb'))):      # jars seen all round, from the neck (above) to the foot, a paper label on one side
        im = Image.fromarray((flat(c, 112, 256) * 255).astype('u1')); D = ImageDraw.Draw(im); D.rectangle((60, 46, 196, 94), ink(l), (90, 80, 60)); text(D, (128, 62), ('Tinct. Iodi', 'Ol. Ricini', 'Bohnen 86', 'Honig')[i], 19, (50, 40, 34)); D.line((76, 80, 180, 80), (90, 80, 70), 2); q = np.asarray(im, 'f4') / 255; Y, X = np.mgrid[0:112, 0:256]
        q = q * (.8 + .35 * np.exp(-((X % 128 - 30) / 9.0) ** 2) * (1 - ((X > 60) & (X < 196) & (Y > 46) & (Y < 94))))[..., None]; S.put('jar%d' % i, i * 256, y, grime(q.astype('f4'), 850 + i, .3, 50), noise(112, 256, 40, 855 + i) * 1.0, .18, g=2)
    g = noise(112, 256, 30, 860); S.put('soot', 1024, y, flat('14110f', 112, 256) * (.7 + .6 * g)[..., None], g * 2, .95); S.put('paper', 1280, y, grime(flat('b7ad94', 112, 512), 861, .35, 70), noise(112, 512, 4, 862, 2, .5, 20) * 1.6, .9); q = noise(112, 256, 60, 863); S.put('leather', 1792, y, flat('3a281b', 112, 256) * (.7 + .5 * q)[..., None], noise(112, 256, 7, 864, 2) * 2.2, .55); y += 112
    assert y <= N, y; S.save(); d = ADD + '/' + REL + '/tex/'
    for f in os.listdir(d):
        if f.startswith('cf_out_in_'): os.replace(d + f, d + f.replace('cf_out_in_', 'cf_in_'))
    B.Sheet.CH['lid'] = tuple(B.Sheet.CH['brass'][:1]) + (B.Sheet.CH['brass'][1] + 8, B.Sheet.CH['brass'][2] + 8, 240, 240)
    json.dump({k: v for k, v in B.Sheet.CH.items() if v[0] == 'in'}, open(CHARTS, 'w'), indent=0); print('sheet of', len(B.Sheet.CH), 'pictures,', y, 'rows used', flush=True)


# ================================================================ parts
OAK, PINE = ('oak0', 'oak1', 'oak2'), ('pine0', 'pine1')
ALONG_Y, ALONG_Z = np.array(((0, -1, 0), (1, 0, 0), (0, 0, 1.0))), np.array(((0, 0, -1), (0, 1, 0), (1, 0, 0.0)))      # turn a board's long side to y, to z
FACE = np.stack([(-1.0, 0, 0), (0, 0, 1), (0, 1, 0)], -1)              # a round thing whose own z looks to +y


def wood(M, x0, x1, y0, y1, z0, z1, ch=None, b=.35, skip=''):
    """a board; its grain runs along its longest side"""
    s = (x1 - x0, y1 - y0, z1 - z0); c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); k = int(np.argmax(s)); ch = ch or OAK[int(M.r.integers(3))]; end = 'end' if ch[:3] in ('oak', 'pin') else ch
    if M.q == 2 and min(s) < 1.2 and max(s) < 30: return
    if k == 0: M.box(c, s, ch, end, None, b, skip)
    elif k == 1: M.box(c, (s[1], s[0], s[2]), ch, end, ALONG_Y, b)
    else: M.box(c, (s[2], s[1], s[0]), ch, end, ALONG_Z, b)


def panel(M, x0, x1, y, z0, z1, ch=OAK, st=3.4, t=1.4):
    """frame-and-panel door or front whose face is at y (looks to +y): stiles, rails, sunk board with a raised field"""
    p = lambda: ch[int(M.r.integers(len(ch)))]
    for a, b in ((x0, x0 + st), (x1 - st, x1)): wood(M, a, b, y - t, y, z0, z1, p())
    for a, b in ((z0, z0 + st + .6), (z1 - st, z1)): wood(M, x0 + st, x1 - st, y - t, y - .05, a, b, p())
    wood(M, x0 + st - .3, x1 - st + .3, y - t, y - .95, z0 + st, z1 - st, p(), 0)
    if M.q == 0 and x1 - x0 - 2 * st > 5: field(M, x0 + st + 1.2, x1 - st - 1.2, z0 + st + 1.8, z1 - st - 1.2, y - .95, y - .25, 1.5, p())


def field(M, x0, x1, z0, z1, y0, y1, w, ch):
    """raised field with bevelled rims"""
    a = np.array([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]); b = np.array([(x0 + w, y1, z0 + w), (x1 - w, y1, z0 + w), (x1 - w, y1, z1 - w), (x0 + w, y1, z1 - w)]); tall = z1 - z0 > x1 - x0; o = M.r.random(); s, X, Y, W, H = M.CH[ch]; k = min(B.PPU, (H - 4) / max(1.0, (x1 - x0) if tall else (z1 - z0)))
    for q in [b] + [np.array([a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]]) for i in range(4)]:
        q = q[::-1]; u = (q[:, 2] - z0) if tall else (q[:, 0] - x0); v = (q[:, 0] - x0) if tall else (z1 - q[:, 2]); UV = np.stack([o + u * B.PPU / N, (Y + 2 + v * k) / N], -1); T = [[0, 1, 2], [0, 2, 3]]; M.add(q[T], UV[T], 'in', ang=20)


def knob(M, x, y, z, r=.9, ch='brass'):
    if M.q < 2: M.lathe([(r * .5, 0), (r * .45, .9), (r, 1.3), (r * .95, 2.0), (.05, 2.4)], 10, ch, (x, y, z), FACE)


def cloth(M, x0, x1, y0, y1, z, t, ch, seed, amp=1.2, drop=(5, 5, 5)):
    """blanket or sheet that lies on something: soft lumps, hangs down at x0, x1 and y1 by drop"""
    n, m = (14, 7, 3)[M.q], (16, 8, 3)[M.q]; f = rng(seed).uniform(0, 6.28, 6); u, v = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, m + 1), indexing='ij'); W, L = x1 - x0, y1 - y0; dl, dr, de = drop
    s = u * (W + dl + dr) - dl; q = v * (L + de); xs = np.clip(s, 0, W); hx = np.maximum(0, -s) + np.maximum(0, s - W); ys = np.minimum(q, L); hy = np.maximum(0, q - L); down = np.maximum(hx, hy); hang = np.clip(down / 3, 0, 1); ed = np.clip(np.minimum(np.minimum(xs, W - xs), L - ys) / 5, 0, 1)
    lump = amp * (np.sin(xs / 7 + f[0]) * np.sin(ys / 9 + f[1]) * .5 + np.sin(xs / 3.6 + ys / 6 + f[2]) * .3 + np.sin(ys / 4.1 - xs / 9 + f[3]) * .25); X = x0 + xs + np.sign(s - W / 2) * (hx > 0) * (1.0 + .7 * np.sin(ys / 3 + f[4]) * hang); Y = y0 + ys + (hy > 0) * (1.0 + .7 * np.sin(xs / 3 + f[5]) * hang)
    G = np.stack([X, Y, z + t * (1 - .5 * (1 - ed) ** 2) + lump * (.25 + .75 * ed) * (1 - hang) + amp * .5 - down], -1); M.quads(G, np.stack([(s + dl) / (W + dl + dr), np.minimum(1, q / 60)], -1), ch, 75)


# ================================================================ the models
def bed(M):
    """a marriage bed, slept in: the feather bed thrown back to the foot"""
    for x in (-39, 36):
        wood(M, x, x + 3.4, 0, 3.4, 0, 47); wood(M, x, x + 3.4, 89.6, 93, 0, 29)
        for y, z in ((1.7, 47), (91.3, 29)): M.q < 2 and M.lathe([(1.9, 0), (2.3, .8), (1.2, 1.8), (2.1, 3.2), (.05, 5.0)], 10, 'oak1', (x + 1.7, y, z))
    for x0, x1 in ((-35.6, -.1), (.1, 36)): panel(M, x0, x1, 2.6, 13, 43); panel(M, x0, x1, 92.4, 10, 25)
    wood(M, -36, 36.4, .4, 3.2, 43, 46.4); wood(M, -36, 36.4, 90, 93, 25, 28)
    for x0 in (-38.6, 36.4): wood(M, x0, x0 + 2.2, 3.4, 89.6, 8, 16)
    M.box((0, 46.5, 15), (73, 86, 9), 'linen', 'linen', None, 1.6); cloth(M, -36, 36, 34, 87, 19.6, 1.2, 'linen', 3, .7, (3, 3, 0)); cloth(M, -33, 35, 54, 86, 20.6, 7.5, 'wool', 5, 2.6, (6, 8, 0)); M.bag((-19, 13, 19.4), 33, 20, 7.5, 'linen', 4); M.bag((18, 14, 19.4), 32, 20, 7, 'linen', -9)
    M.hbox(-39, 39, 0, 3.4, 0, 47); M.hbox(-39, 39, 3.4, 89, 0, 22); M.hbox(-39, 39, 89, 93, 0, 29)


def cotpart(M, z, foot, seed, made):
    for x in (-18, 18): M.tube((x, 2, z - foot), (x, 2, z + 18), .9, n=8, side='iron', cap='iron'); M.tube((x, 82, z - foot - (6 if foot > 11 else 0)), (x, 82, z + 12), .9, n=8, side='iron', cap='iron'); M.box((x, 42, z), (78, .5, 2.6), 'iron', 'iron', rot(90))
    for y, h in ((2, 18), (82, 12)):
        M.tube((-18, y, z + h), (18, y, z + h), .9, n=8, side='iron', caps=(0, 0)); M.tube((-18, y, z + 1), (18, y, z + 1), .7, n=6, side='iron', caps=(0, 0))
        for x in (-12, -6, 0, 6, 12) if M.q < 2 else (): M.tube((x, y, z + 1), (x, y, z + h), .42, n=5, side='iron', caps=(0, 0))
    M.box((0, 42, z + 3.6), (78, 35, 5.2), 'linen', 'linen', rot(90), 1.2)
    if made: cloth(M, -17.5, 17.5, 22, 80.4, z + 6, .8, 'wool', seed, .5, (3.4, 3.4, 2)); M.bag((0, 12, z + 6), 26, 15, 5, 'linen', 2)
    else: cloth(M, -17.5, 16, 40, 80, z + 6, 3.2, 'wool', seed, 2.0, (3, 7, 1)); M.bag((3, 12, z + 6), 26, 15, 5, 'linen', 16)


def cot(M): cotpart(M, 11, 11, 7, False); M.hbox(-19, 19, 1, 83, 0, 19); M.hbox(-19, 19, 1, 3, 0, 30)


def bunk(M):
    cotpart(M, 11, 11, 8, True); cotpart(M, 45, 16.6, 9, False)
    for z in (20, 32, 44) if M.q < 2 else (): M.tube((18.6, 62, z), (18.6, 80, z), .6, n=6, side='iron', caps=(0, 0))
    if M.q < 2: M.tube((18.6, 62, 0), (18.6, 62, 46), .7, n=6, side='iron', caps=(0, 0))
    M.hbox(-19, 19, 1, 83, 0, 19); M.hbox(-19, 19, 1, 83, 40, 54); M.hbox(-19, 19, 1, 3, 0, 64); M.hbox(-19, 19, 81, 83, 0, 58)


def wardrobe(M):
    wood(M, -22, 22, 1, 20, 0, 5); wood(M, -23, 23, 0, 21.4, 5, 7, b=.6)
    for x in (-23, 21.4): wood(M, x, x + 1.6, .4, 20.6, 7, 82)
    M.box((0, 10, 43), (43, 1, 74), 'soot', 'soot')
    for a, b in ((-22.4, -.2), (.2, 22.4)): panel(M, a, b, 22, 8, 38); panel(M, a, b, 22, 38, 81.9)
    wood(M, -.8, .8, 21.6, 22.7, 8, 81.9, b=.4)
    for z, o, h in ((82, .6, 1.4), (83.4, 1.4, 1.4), (84.8, 2.2, 2.4)): wood(M, -23 - o, 23 + o, 0, 22 + o, z, z + h, b=.6)
    knob(M, 2.6, 22.0, 44); M.box((2.6, 22.1, 40), (1.4, .3, 2.6), 'brass', 'brass'); M.hbox(-25, 25, 0, 24, 0, 87)
    if M.q < 2: M.box((-8, 11, 90.2), (27, 15, 6), 'fibre', 'fibre', rot(7), .7); M.box((-7.1, 18.8, 90.2), (6, 1.0, 1.0), 'leather', 'leather', rot(7), .2)      # the suitcase that was not taken


def stove(M):
    """tile stove: foot, fire box, upper part set back, cornices; the iron door stands open, ash on the sheet before it"""
    x_, y_ = M.CH['glaze'][1:3]; M.CH = dict(M.CH, glazed=('in', x_ + 26, y_ + 4, 100, 9))
    def block(w, y1, z0, z1):                                         # tiled walls in whole tiles
        for a, b, c, d in ((w, y1, -w, y1), (-w, y1, -w, 0), (w, 0, w, y1)):
            L = math.hypot(c - a, d - b); nx, nz = max(1, round(L / 8.2)), max(1, round((z1 - z0) / 8.2)); n = np.array((-(d - b), c - a, 0)); n = -n / np.linalg.norm(n)
            for i in range(0, nx, 4):
                for j in range(0, nz, 4):
                    i1, j1 = min(nx, i + 4), min(nz, j + 4); q = ((i, j), (i1, j), (i1, j1), (i, j1)); P = np.array([(a + (c - a) * s / nx, b + (d - b) * s / nx, z0 + (z1 - z0) * t / nz) for s, t in q]); U = np.array([((s - i) / 4, 1 - (t - j) / 4) for s, t in q])
                    k = [0, 1, 2, 3] if np.cross(P[1] - P[0], P[2] - P[0]) @ n > 0 else [3, 2, 1, 0]; T = [[k[0], k[1], k[2]], [k[0], k[2], k[3]]]; M.add(P[T], M.uv('glaze', U[:, 0], U[:, 1])[T], 'in', np.broadcast_to(n, (2, 3, 3)))
    def corn(x, y1, z, h, o): M.box((0, (y1 + o) / 2, z + h / 2), (2 * (x + o), y1 + o, h), 'glazed', 'glazed', None, .9)
    corn(17, 27, 0, 5, .6); block(16, 26, 5, 46); corn(16, 26, 46, 2, .8); corn(16, 26, 48, 2.4, 2.0); block(13, 22, 50.4, 80); corn(13, 22, 80, 2, .8); corn(13, 22, 82, 3, 2.2)
    M.box((0, 26.2, 21), (18, 1.0, 19), 'iron', 'iron', None, .3); M.box((0, 26.8, 21.5), (13, .3, 13), 'soot', 'soot'); M.box((0, 26.6, 9), (12, 1.0, 3.2), 'iron', 'iron', None, .3)
    D = rot(38); h = np.array((-7.4, 27.4, 21.5)); M.box(h + D @ (7.2, 0, 0), (14.4, 1.0, 14.4), 'iron', 'iron', D, .3); M.tube((-7.6, 27.4, 15), (-7.6, 27.4, 28), .7, n=6, side='iron', cap='iron'); M.box((0, 36, .35), (40, 17, .7), 'iron', 'iron', None, .2)
    if M.q < 2:
        M.lathe([(3.6, .7), (4.9, 9.5), (5.2, 9.7), (5.0, 9.9), (4.6, 9.4), (3.4, 2.4), (.05, 2.4)], 14, 'iron', (14, 36, 0)); M.lathe([(6, .7), (4, 1.2), (.05, 1.6)], 12, 'paper', (2, 33, 0), sq=.6)
        for i, (x, y, z) in enumerate(((-13, 34, 2.4), (-16.2, 34, 2.4), (-14.6, 34.6, 5.0))): M.tube((x, y - 7, z), (x + 1.2 * (i - 1), y + 8, z), 1.6, n=8, side='pine1', cap='end', wob=.1)
    M.hbox(-18, 18, 0, 28, 0, 50); M.hbox(-15, 15, 0, 24, 50, 85)


def counter(M, e=48.0):
    k = 3 if e > 40 else 2; w = (2 * e - 2) / k; wood(M, -e + 1, e - 1, 2, 20.4, 0, 4.4, 'iron', 0)
    for x in (-e, e - 1.6): wood(M, x, x + 1.6, 0, 22, 0, 37)
    for i in range(k): panel(M, -e + 1 + w * i + .1, -e + 1 + w * (i + 1) - .1, 22.4, 4.4, 36.4, st=4.0)
    wood(M, -e, e, 0, 1.4, 4, 37, b=0); wood(M, -e - 1, e + 1, 0, 23.6, 37, 38, b=.3); wood(M, -e - 2.2, e + 2.2, 0, 24.8, 38, 40, 'oak2', .8); wood(M, -e, e, 22.4, 23.2, 4.4, 7.6, 'oak1', .3); M.hbox(-e - 2, e + 2, 0, 24.6, 0, 40)


def bricks(M):
    """a stack of dried bricks on two bearers, half carried off: a layer lies lengthwise, the next one across"""
    M.CH = dict(M.CH, one=('in', 6, M.CH['brick'][2] + 5, 124, 38))
    for x in (-19, 19): M.box((x, 20, 1.8), (38, 5, 3.6), 'pine0', 'end', rot(90), .4)
    z = 3.6
    for k in range(6): M.box((M.r.uniform(-.5, .5), 20 + M.r.uniform(-.4, .4), z + 3.1), (54, 38, 6.2), 'brick', 'brick', rot(M.r.uniform(-.7, .7)), .25); z += 6.2
    for x in range(-23, 27, 9) if M.q < 2 else ():
        for y in (4, 9, 14, 19, 24, 29, 34):
            if x + 1.2 * y < 14 + M.r.uniform(-12, 12): M.box((x + M.r.uniform(-.4, .4), y + 1, z + 1.45), (8.7, 4.3, 2.9), 'one', 'one', rot(M.r.uniform(-4, 4)), .2)
    if M.q < 2: M.box((23, 33, z + 1.5), (8.7, 4.3, 2.9), 'one', 'one', rot(34), .2); M.box((20, 42.6, 1.45), (8.7, 4.3, 2.9), 'one', 'one', rot(-20), .2)
    M.hbox(-27, 27, 1, 39, 0, 42)


def quern(M):
    """mill stones in a tub of staves with two hoops, the hopper on its frame over them, a spout for the flour"""
    c = (0, 29); n = (22, 14, 8)[M.q]
    for a in range(-24, 25, 12): wood(M, a - 5.8, a + 5.8, 1, 57, 18, 21)
    for x in (-27, 24):
        for y in (3, 52): wood(M, x, x + 3.4, y, y + 3.4, 0, 18)
        wood(M, x + .4, x + 3, 6, 52, 12, 18)
    for k in range(n): a = 360 / n * k; R = rot(a); M.box(np.array((*c, 31)) + R @ (26, 0, 0), (20, 2 * math.pi * 26.8 / n - .12, 1.8), OAK[int(M.r.integers(3))], 'end', R @ ALONG_Z, .15)
    for z in (24, 36): M.lathe([(27.1, 0), (27.4, .3), (27.4, 2.0), (27.1, 2.3)], n, 'iron', (*c, z))
    M.lathe([(25, 0), (25, 5.5), (24.4, 6), (6, 6.6), (.05, 6.6)], n, 'paper', (*c, 30)); M.lathe([(22, 0), (22.4, .5), (22.4, 5.4), (21.8, 6), (6.5, 6), (4, 4), (.05, 4)], n, 'paper', (*c, 37.4), rot(11))
    for x in (-20, 17.4):
        for y in (9, 46.4): wood(M, x, x + 2.6, y, y + 2.6, 21, 79)
        wood(M, x + .3, x + 2.3, 11.6, 46.4, 60, 63); wood(M, x + .3, x + 2.3, 11.6, 46.4, 76, 79)
    for y in (9.3, 46.7): wood(M, -17.4, 17.4, y, y + 2, 61, 64); wood(M, -17.4, 17.4, y, y + 2, 76, 79)
    for g in (0, 90, 180, 270):                                       # hopper: four sloping boards, open above
        R = rot(g); a = [np.array((*c, 0)) + R @ v for v in ((-16.5, 16.5, 78), (16.5, 16.5, 78), (4, 4, 52), (-4, 4, 52))]; b = [np.array((*c, 0)) + R @ v for v in ((-15.4, 15.4, 78), (15.4, 15.4, 78), (3, 3, 52), (-3, 3, 52))]
        U = M.uv('pine%d' % (g // 90 % 2), np.array((0, .06, .036, .023)), np.array((0, 0, 1.0, 1)))
        for q, o in ((a, 1), (b, 0), ([a[0], b[0], b[1], a[1]], 1)): P = np.array(q); P, V = (P[::-1], U[::-1]) if o else (P, U); T = [[0, 1, 2], [0, 2, 3]]; M.add(P[T], V[T], 'in', ang=20)
    M.box((0, 57.6, 24), (9, 8, 1.2), 'pine0', 'end', rot(0, 0, -24), .2); M.box((3, 29, 50), (1.6, 1.6, 8), 'iron', 'iron')
    M.hbox(-28, 28, 1, 57, 0, 44); M.hbox(-20, 20, 9, 49, 44, 79)


def shelf(M, w=60.0, d=15.0, h=80.0, lv=5):
    e = w / 2; s = (h - 6) / lv; p = lambda: PINE[int(M.r.integers(2))]
    for x in (-e, e - 1.8): wood(M, x, x + 1.8, 0, d, 0, h, p())
    for i in range(6): a = -e + 1.8 + (w - 3.6) * i / 6; wood(M, a + .08, a + (w - 3.6) / 6 - .08, 0, .8, 1, h - 1, p(), 0)
    for k in range(lv + 1): z = 2.4 + k * s; wood(M, -e + 1.8, e - 1.8, .8, d - .2, z, z + 1.6, p(), .4, 'xX'); M.q < 2 and k and wood(M, -e + 1.8, e - 1.8, 1, 2.2, z - 2, z, 'pine1', 0, 'xX')
    wood(M, -e + 1.8, e - 1.8, d - 1.6, d - .6, 0, 2.4, 'pine0', 0); wood(M, -e - .8, e + .8, 0, d + .8, h - .2, h + 1.2, 'pine0', .4); M.hbox(-e, e, 0, d, 0, h + 1)


def row(M, kind):
    """what stands on half a shelf board, 26 wide, 12 high at most, 10 deep: somebody took things out in a hurry"""
    x = -13.0; r = rng(41) if kind == 'files' else M.r
    if kind == 'files' and M.q == 2: M.box((0, 5, 5.6), (24, 9.4, 11.2), 'paper', 'paper', None, 0, 'z'); M.hbox(-13, 13, 1, 11, 0, 10); return
    while x < 11.0:
        if kind == 'files':
            w = r.uniform(3.0, 4.2)
            if r.random() < .08: x += r.uniform(2, 4); continue
            if x + w > 13.2: break
            t = r.uniform(-.6, .6) if r.random() < .8 else r.choice((-9.0, 9.0)); h = r.uniform(11.0, 12.2); R = rot(0, t); c = np.array((x + w / 2, 5.0 + r.uniform(-.4, .5), h / 2 + abs(math.sin(math.radians(t))) * w / 2)); M.box(c, (w, 9.4, h), 'paper', 'paper', R, 0, 'Yz')
            q = np.array([(-w / 2, 4.71, -h / 2), (w / 2, 4.71, -h / 2), (w / 2, 4.71, h / 2), (-w / 2, 4.71, h / 2)]) @ R.T + c; U = M.uv('file%d' % r.integers(16), np.array((1.0, 0, 0, 1)), np.array((1.0, 1, 0, 0))); T = [[0, 2, 1], [0, 3, 2]]; M.add(q[T], U[T], 'in', np.broadcast_to(R @ (0, 1.0, 0), (2, 3, 3))); x += w + .25 + (1.8 if abs(t) > 3 else 0); continue
        if r.random() < .15: x += r.uniform(2, 5); continue
        a = r.uniform(2.3, 3.4) if kind == 'tins' else r.uniform(1.5, 2.7)
        if x + 2 * a > 13.2: break
        if kind == 'tins':
            h = a * r.uniform(1.9, 2.6)
            for y in ((3.6, 8.4) if a < 2.9 and r.random() < .7 else (6.0 + r.uniform(-1.5, 1),)): M.lathe([(a, 0), (a * 1.03, .25), (a, .5), (a, h - .5), (a * 1.03, h - .25)], 14, 'tin%d' % r.integers(8), (x + a, y, 0), rot(r.uniform(-50, 50) - 90), 30); M.lathe([(a * 1.03, h - .25), (a * .98, h), (a * .9, h - .15), (.05, h - .15)], 14, 'lid', (x + a, y, 0))
        else:
            h = r.uniform(6, 10.4); i = int(r.integers(4)); nk = a * (.5 if a < 2.1 else .8); body = h * (.66 if a < 2.1 else .8)
            for y in ((3.4, 8.2) if r.random() < .6 else (6.4 + r.uniform(-1, 1),)): bottle(M, x + a, y, 0, a, h, body, nk, i)
        x += 2 * a + r.uniform(.3, 1.0)
    M.hbox(-13, 13, 1, 11, 0, 10)


def bottle(M, x, y, z, a, h, body, nk, i, n=12):
    M.lathe([(a * .92, 0), (a, .3), (a, body), (nk, min(h - 1.3, body + a * .5)), (nk, h - .9)], n, 'jar%d' % i, (x, y, z), rot(M.r.uniform(-40, 40) - 90), 40)
    if M.q < 2: M.lathe([(nk * 1.12, h - 1.2), (nk * 1.12, h), (.05, h)], 6, 'oak2' if i < 2 else 'paper', (x, y, z))


def jars(M): row(M, 'jars')
def tins(M): row(M, 'tins')
def files(M): row(M, 'files')


def trunk(M):
    """travel trunk of vulcan fibre: wooden laths, brass corners; the lid does not close on what was stuffed in"""
    L = rot(0, 0, 4.0); M.box((0, 10.4, 6.6), (38, 20, 11.8), 'fibre', 'fibre', None, .7); M.box((0, 10.4, 14.8), (38.8, 20.8, 4.4), 'fibre', 'fibre', L, .8); cloth(M, -11, 3, 17, 21.0, 12.2, .4, 'linen', 4, .3, (0, 0, 3.0))
    for z in (1.6, 11.2): M.box((0, 20.7, z), (38.6, .8, 1.5), 'pine0', 'end', None, .25); [M.box((x, 10.4, z), (20.6, .8, 1.5), 'pine0', 'end', rot(90), .25) for x in (-19.3, 19.3)]
    for x in (-12, 0, 12): M.box(np.array((x, 10.4, 17.2)), (21.4, 1.8, .7), 'pine1', 'end', L @ rot(90), .25)
    for x in (-18.4, 18.4):
        for y in (1.2, 20.2): M.box((x, y, 1.6), (2.8, 2.2, 3.4), 'brass', 'brass', None, .4); M.box((x, y, 11.0), (2.8, 2.2, 2.4), 'brass', 'brass', None, .4)
    for x in (-13, 9): M.box((x, 21.3, 11.6), (2.2, .6, 3.4), 'brass', 'brass', None, .2)
    M.box((19.9, 10.4, 7.2), (8, 1.0, 1.4), 'leather', 'leather', rot(90), .3); M.hbox(-19.6, 19.6, 0, 21, 0, 17)


def switchboard(M):
    """board of a small power plant: sheet steel frame, pale panels, knife switches (one pulled), dials, a row of fuses, cable tails below"""
    M.box((0, 1.6, 41), (50, 1.4, 80), 'steel', 'steel', None, .2)
    for x in (-25, 25): wood(M, x - 1, x + 1, 0, 12, 0, 82, 'steel', .4)
    for z in (81, 9): wood(M, -26, 26, 0, 12, z - 1, z + 1, 'steel', .4)
    for x in (-12.3, 12.3): M.box((x, 10.4, 59), (24, 1.6, 42), 'enam', 'enam', None, .4); M.box((x, 10.4, 23.4), (24, 1.6, 27), 'steel', 'steel', None, .5)
    for i, (x, z) in enumerate(((-18, 72), (-7, 72), (7, 72), (18, 72))): M.disc((x, 12.6, z), 4.6, FACE, 'dial%d' % (i % 2), 20); M.lathe([(4.9, 0), (4.9, 1.6), (4.5, 1.9), (4.4, 1.3)], 20, 'iron', (x, 11.0, z), FACE)
    for i, x in enumerate((-19, -11.5, -4, 4, 11.5, 19)):
        for z in (48, 58): M.box((x, 12.2, z), (4.2, 2.0, 2.4), 'soot', 'soot', None, .3)
        q = rot(0, 0, 62 if i == 3 else 0); q = q if (q @ (0, 0, 1.0))[1] >= 0 else q.T; c = np.array((x, 13.6, 48.4))
        for s in (-1.1, 1.1): M.box(c + q @ (s, 0, 5.6), (11.2, 1.0, .4), 'brass', 'brass', q @ ALONG_Z)
        M.tube(c + q @ (0, 0, 11.4), c + q @ (0, 0, 16), .8, .65, n=8, side='soot', cap='soot')
    for x in (-19, -14, -9, -4, 4, 9, 14, 19): M.lathe([(1.7, 0), (1.7, 1.2), (1.3, 1.6), (1.2, 3), (.05, 3.2)], 12, 'enam', (x, 11.2, 30), FACE)
    for x in (-15, 9): M.box((x, 11.9, 20), (15, .9, 9), 'steel', 'steel', None, .4); M.lathe([(1.1, 0), (1.0, 1.4), (.05, 1.6)], 10, 'iron', (x + 5, 12.3, 20), FACE)
    for i, x in enumerate((-20, -16.5, -13, -5, 2, 8, 12, 19)): M.tube((x, 6 + (i % 3), 9), (x + (i % 2), 4 + (i % 3), 0), .75, n=6, side='soot', caps=(0, 0))
    M.box((14, 11.5, 40.5), (8, .4, 4.6), 'paper', 'paper', rot(0, 5)); M.hbox(-26, 26, 0, 13, 0, 82)


def medcab(M):
    """white cabinet of a surgery: two glazed doors above (one stands open), two of sheet metal below"""
    for x in (-24.4, 24.4): wood(M, x - .6, x + .6, 0, 14, 1, 81, 'enam', .3)
    for z in (4, 30, 47, 63.5, 80.4): M.box((0, 7, z), (47.6, 13.6, 1.2), 'enam', 'enam', None, .2)
    M.box((0, .5, 41), (48, 1, 78), 'enam', 'enam'); M.box((0, 7.2, 82), (52, 15.4, 2), 'enam', 'enam', None, .6); [M.box((x, y, 1.8), (2.4, 2.4, 3.6), 'enam', 'enam', None, .3) for x in (-23.4, 23.4) for y in (1.6, 12.6)]
    for x in (-12.1, 12.1): M.box((x, 14.4, 17), (23.6, 1.0, 25), 'enam', 'enam', None, .4); M.box((x, 14.9, 17), (17, .5, 18), 'enam', 'enam', None, .2)
    for o, R in ((np.array((-23.9, 14.4, 0)), np.eye(3)), (np.array((23.9, 14.4, 0)), rot(118))):
        for x, z, w, h in ((1.2, 55.5, 2.4, 49), (22.4, 55.5, 2.4, 49)): M.box(o + R @ (x, 0, z), (h, .9, w), 'enam', 'enam', R @ ALONG_Z, .25)
        for x, z, w, h in ((11.8, 32.2, 19, 2.6), (11.8, 78.8, 19, 2.6), (11.8, 55.5, 19, 1.2)): M.box(o + R @ (x, 0, z), (w, .9, h), 'enam', 'enam', R, .25)
    knob(M, -1.8, 14.9, 17, .7); knob(M, 1.8, 14.9, 17, .7); r = M.r
    for z in (30.6, 47.6, 64.1):
        x = -21.0
        while x < 19:
            a = r.uniform(1.3, 2.6); h = r.uniform(5, 11)
            if r.random() < .22: x += 4; continue
            bottle(M, x + a, 7 + r.uniform(-2, 2), z, a, h, h * .66, a * .5, int(r.integers(4)), 10); x += 2 * a + r.uniform(.5, 1.6)
    M.hbox(-25, 25, 0, 14.8, 0, 83)


def sack(M):
    """a full sack of coarse cloth lying with its mouth to the room; tinted where it stands (flour pale, salt and seed like jute)"""
    M.bag((0, 12.5, 0), 25, 17, 8.4, 'jute', 90); M.box((0, 24.6, 4.6), (7.5, 2.2, 2.6), 'jute', 'jute', None, .6); M.hbox(-8, 8, 0, 25, 0, 8)


def sackpile(M):
    """ten sacks in two courses, no two lying alike; as large as the pile of the game it takes the place of, whose sacks carry a square code of our century"""
    r = M.r
    for k in range(5): M.bag((-37.4 + 18.7 * k, 15.4 + r.uniform(-.8, .8), 0), 30, 20.4, 11, 'jute', 90 + r.uniform(-4, 4) + 180 * (k % 2))
    for x, y, a in ((-29, 14.6, 93), (-10.4, 15.6, 266), (10, 9.6, 3), (9, 22.4, 183), (30, 15.2, 88)): M.bag((x + r.uniform(-.8, .8), y, 9.4), 30, 19 if abs(x) > 10.2 else 16, 10.4, 'jute', a, 0, r.uniform(-2, 2))
    M.hbox(-46, 46, 1, 30, 0, 11); M.hbox(-40, 40, 1, 30, 11, 19)


MODELS = {f.__name__: (f, sfc, None) for f, sfc in ((bed, 'wood'), (cot, 'metal'), (bunk, 'metal'), (wardrobe, 'wood'), (stove, 'tile'), (counter, 'wood'), (bricks, 'brick'), (shelf, 'wood'), (quern, 'wood'), (jars, 'glass'), (tins, 'metal'), (files, 'cardboard'), (trunk, 'wood'), (switchboard, 'metal'), (medcab, 'metal'), (sack, 'sand'), (sackpile, 'sand'))}
SMALL = ('jars', 'tins', 'files', 'sack')


def mesh(name, q):
    B.Mesh.CH = json.load(open(CHARTS)); M = B.Mesh(q, sum(map(ord, name))); MODELS[name][0](M); return M


def smd(path, P, NN, U):
    """as make_props.smd, one slot"""
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for p, n, u in zip(P, NN, U): L.append('cf_in'); L += ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (p[j][1], -p[j][0], p[j][2], n[j][1], -n[j][0], n[j][2], u[j][0], 1 - u[j][1]) for j in (0, 1, 2)]
    open(path, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


def models(names=()):
    import modelio
    d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); J = json.load(open(FACTS)) if os.path.exists(FACTS) and names else {}; t = REL + '/tex/cf_in_'
    modelio.write_vmat(ADD, REL + '/cf_in.vmat', dict(color=t + 'color.png', normal=t + 'normal.png', rough=t + 'rough.png', ao=t + 'ao.png'), 'mg_coldfront furniture (tools/make_props_in.py, AI-generated)')
    for f in ('height', 'tint', 'metal'):
        if os.path.exists(ADD + '/' + t + f + '.png'): os.remove(ADD + '/' + t + f + '.png')
    for m in names or MODELS:
        tri, ms, hs = [], [], []
        for q in (0, 1, 2):
            M = mesh(m, q); P, NN, U, S = M.done(); a = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1); k = a > 2e-3; P, NN, U = P[k], NN[k], U[k]; assert np.isfinite(P).all() and np.isfinite(NN).all() and np.isfinite(U).all(), m
            tri.append(len(P)); n = 'cf_in_%s_lod%d' % (m, q); ms.append(n); smd('%s/%s.smd' % (d, n), P, NN, U)
            if not q: H = [B.thin(h) for h in M.hulls]; X = P.reshape(-1, 3); lo, hi = X.min(0), X.max(0)
        for k, h in enumerate(H): n = 'cf_in_%s_hull%d' % (m, k); modelio.write_hull_smd('%s/%s.smd' % (d, n), [h]); hs.append(n)
        lod = (0, 26, 60) if m in SMALL else (0, 42, 110); open('%s/cf_in_%s.vmdl' % (d, m), 'w', newline='\n').write(modelio.vmdl_text('cf_in_' + m, REL, ms, [('cf_in.vmat', REL + '/cf_in.vmat')], hs, surface=MODELS[m][1], lod_thresholds=[v / modelio.LOD_SCALE for v in lod]))
        J[m] = dict(model='%s/cf_in_%s.vmdl' % (REL, m), lo=lo.round(2).tolist(), hi=hi.round(2).tolist(), tris=tri[0], lods=tri, hulls=len(H)); print('%-12s %5d %5d %4d   x %4d..%3d y %4d..%3d z %3d..%3d  %d hulls' % (m, *tri, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], len(H)), flush=True)
    json.dump(J, open(FACTS, 'w'), indent=1)


def check():
    J = json.load(open(FACTS)); bad = [m + ' missing' for m in MODELS if m not in J] + ['%s: %d triangles' % (m, v['tris']) for m, v in J.items() if v['tris'] >= 5000] + ['%s: distance meshes are not lighter %s' % (m, v['lods']) for m, v in J.items() if not v['lods'][0] >= v['lods'][1] > v['lods'][2]]; mb = 0
    if len(J) > 17: bad.append('more than 17 models')
    for f in os.listdir(ADD + '/' + REL + '/tex'): w, h = Image.open(ADD + '/' + REL + '/tex/' + f).size; mb += w * h * 4 / 3 / 1e6; bad += [f + ' size'] * (w & (w - 1) != 0 or h & (h - 1) != 0)
    print('make_props_in check: %d models, %.0f MB of pictures at one byte a pixel' % (len(J), mb), *bad, 'ok' if not bad else 'NOT ok', sep='\n  '); return bool(bad or mb > 40)


class View(B.View):
    def __init__(self):
        sys.path[:0] = [B.ROOT + '/test/gen']; import raster_cpu
        self.R = raster_cpu; o = lambda k, m='RGB': np.asarray(Image.open('%s/%s/tex/cf_in_%s.png' % (ADD, REL, k)).convert(m).resize((N, N)))
        self.T = {'in': dict(color=o('color'), normal=o('normal'), ao=o('ao', 'L'), tint=np.zeros((N, N), 'u1'))}; self.T['snow'] = dict(color=np.full((64, 64, 3), 150, 'u1'), normal=np.broadcast_to(np.array((128, 128, 255), 'u1'), (64, 64, 3)), ao=np.full((64, 64), 255, 'u1'), tint=np.zeros((64, 64), 'u1'))


def draw(names, q=0):
    V = View(); out = []
    for m in names or MODELS:
        M = mesh(m, q); P, NN, U, S = M.done(); hi, lo = P.max((0, 1)), P.min((0, 1)); r = np.linalg.norm(hi - lo) * .5; c = (hi + lo) / 2; a = math.radians(58); e = c + np.array((math.cos(a), math.sin(a), .42)) * r * 3.3; im = V.draw([(P, NN, U, S, None)], e, c, 36, facing=False, sun=(100.0, 50.0)); ImageDraw.Draw(im).text((6, 4), '%s  %d tris' % (m, len(P)), fill=(20, 20, 20)); out.append(im); print(m, len(P), flush=True)
    n = 3; W, H = out[0].size; S = Image.new('RGB', (W * min(n, len(out)), H * math.ceil(len(out) / n))); [S.paste(im, (k % n * W, k // n * H)) for k, im in enumerate(out)]; S.save(NOTES + '/in_%s%s.jpg' % ('all' if not names else '_'.join(names)[:50], '_far%d' % q if q else ''), quality=88)


def main():
    a = sys.argv[1:] or ['all']; n = [x for x in a[1:] if x in MODELS]
    if a[0] in ('all', 'sheet'): sheet()
    if a[0] in ('all', 'sheet', 'models'): models(n)
    if a[0] == 'draw': draw(n, int(next((x[2:] for x in a if x.startswith('q=')), 0)))
    if a[0] in ('all', 'models', 'check'): return check()


if __name__ == '__main__': sys.exit(main())
