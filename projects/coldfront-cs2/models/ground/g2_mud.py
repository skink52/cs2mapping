"""g2_mud.py: frozen trodden earth and churned, half frozen mud with ruts. 512 u in 2048 pixels, nothing stamped twice.

earth  packed smooth by feet, crumbs left between the smooth places, lines of boot prints and horseshoes (a third still clear, the rest worn away), small sharp stones, straw in drifts, frost in the hollows.
mud    tank tracks and lorry tyres, a few broad ones: sloping walls, lips of 3 to 6 u that dried light and crumbled, a third slumped soft; ice in less than half of their length, clear in the middle, white at the rim.
Order of work in both: shape in units first (prints, ruts, clods, stones), then ice level, then frost; colour follows from the shape: high = dry and light, low = damp and dark.
AI-generated for skink52. Rendered in software, not seen in CS2."""
import math
import numpy as np
from gtex import *
FROST = '#b8b9ba'


def crumbs(t, key, sizes, dens, where=None, high=.7, sq=(1.4, 2.3)):
    """lumps of several sizes over each other -> (height over 0, tone -1..1 of each lump, 1 = lump)"""
    h = np.zeros((t.N, t.N), F); v = np.zeros_like(h)
    for i, (sz, d) in enumerate(zip(sizes, dens)):
        H, I, E, a = t.pebbles('%s%d' % (key, i), int(d * t.U ** 2 / sz ** 2), sz, where=where, high=high, sq=sq); k = (I >= 0) & (H > h); r = t.rng(key, i).normal(0, 1, len(a)).astype(F); h = np.where(k, H, h); v = np.where(k, r[I], v)
    return h, v, (h > 0)


def tones(l, cols, share, spread=.14):
    """a colour for every strip of `blades`, by share, with its own lightness"""
    r = l['r']; p = np.array(share, float); c = np.stack([C(k) for k in cols])[r.choice(len(cols), l['n'], p=p / p.sum())] * np.exp(r.normal(0, spread, l['n']))[:, None]; return c.astype(F)[l['id']], l['id'] >= 0


def bl(t, a, u):
    """t.blur for wide blurs, on a picture eight times smaller"""
    k = 8; q = cv2.resize(a.astype(F), (t.N // k,) * 2, interpolation=cv2.INTER_AREA); q = ndi.gaussian_filter(q, u * t.S / k, mode='wrap'); q = np.pad(q, 4, mode='wrap'); return cv2.resize(q, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)[4 * k:-4 * k, 4 * k:-4 * k]


def patch(t, x, y, R):
    """the square of 2R units round (x, y): index arrays (wrapped) and places in units from the middle, y up"""
    n = int(R * t.S) + 1; j0, i0 = int(round(x * t.S)), int(round((t.U - y) * t.S)); q = np.arange(-n, n + 1); return np.ix_((i0 + q) % t.N, (j0 + q) % t.N), *np.meshgrid(q / t.S, -q / t.S)


def sole(u, v, side):
    """how far inside a boot sole of 14 x 5 u, about in units; u along, toe at +; side -1 left, 1 right -> (fore part and heel, instep between them)"""
    c = .35 * side * np.sin(u * .33); fore = 1 - np.hypot((u - 2.7) / 4.4, (v - c) / 2.35); heel = 1 - np.hypot((u + 4.7) / 2.4, (v - c * .6) / 1.95); mid = 1 - np.maximum(np.abs(u + 1.4) / 4.2, np.abs(v - c) / 1.8); return np.maximum(fore * 3.2, heel * 2.3), mid * 1.9


def shoe(u, v):
    """the same for a horseshoe of 6.4 x 6 u, open at the back -> (iron, sole of the hoof)"""
    r = np.hypot(u / 1.12, v) ; return np.minimum(.95 - np.abs(r - 2.25), u + 2.3), (2.4 - r) * .9


def prints(t, h, key, walks, hooves, deep=(.9, 1.5), clear=.42, stride=31):
    """presses lines of boot prints and horse tracks into h -> (height, how much a place was trodden lately). Later ones wipe out earlier ones; `clear` of them are whole, the others nearly worn away"""
    r = t.rng('walk', key); h = h.copy(); tr = np.zeros_like(h); L = []
    for w in range(walks + hooves):
        x, y = r.uniform(0, t.U, 2); a = r.uniform(0, 2 * math.pi); k = int(w >= walks); n = r.integers(5, 12) if k == 0 else r.integers(4, 9); st, side = ((stride * .5, 4.4), (25, 5))[k]; age = r.random()
        for i in range(n): a += r.normal(0, .12); s = 1 if i % 2 else -1; q = st * r.uniform(.85, 1.15); x += math.cos(a) * q; y += math.sin(a) * q; L.append((k, x + math.sin(a) * s * side + r.normal(0, .7), y - math.cos(a) * s * side + r.normal(0, .7), a - s * .14 + r.normal(0, .12), s, .6 * r.random() + .4 * age))
    for kind, x, y, a, s, old in sorted(L, key=lambda e: -e[5]):
        ix, X, Y = patch(t, float(x) % t.U, float(y) % t.U, 12); c, q = math.cos(a), math.sin(a); u, v = X * c + Y * q, -X * q + Y * c; wob = .13 * np.sin(1.5 * u + 9 * r.random()) + .13 * np.sin(1.2 * v + 9 * r.random()); new = old < clear; d = r.uniform(*deep) * (1 if new else .32); wide = .55 if new else 1.1
        f, m = (sole(u, v, s) if kind == 0 else shoe(u, v)); g = np.maximum(ss(-wide, wide, f + wob), (.82 if kind == 0 else .45) * ss(-wide, wide, m + wob)); tread = .16 * (.5 + .5 * np.sin(u * 2 * math.pi / 2.2)) * ss(.5, 1.1, f) * new if kind == 0 else 0
        o = np.maximum(f, m); rim = np.exp(-((o + 1.25) / .75) ** 2) * (1 - g); was = h[ix]; pit = (was * np.exp(-X * X / 60 - Y * Y / 60)).sum() / np.exp(-X * X / 60 - Y * Y / 60).sum() + .25 * (was - was.mean()) - d * (1 - tread); h[ix] = was + (pit - was) * g + .26 * d * rim; tr[ix] = np.maximum(tr[ix] * (1 - g), g * (1 if new else .35))
    return h, tr


def litter(t, h, c, ro, straw=1200, leaf=170, key='l', where=1.0):
    """straw and bits of leaves: blown into loose drifts, each lying mostly one way, and into hollows; half of it pressed into the soil"""
    low = ss(.1, 1.0, (bl(t, h, 7) - h) / 1.2); d = t.noise(key + 'd', 26, 110, 1.2); cols = ('#615947', '#544b3b', '#6a604c', '#473f32')
    for i, (share, way) in enumerate(((.4, 15), (.35, 75), (.25, 140))):
        w = sat(.05 + ss(.5, 1.5, np.roll(d, i * 700, i % 2)) + .25 * low) * where; st = blades(t, '%ss%d' % (key, i), int(straw * share * 3.2), 4.4, .58, bend=.35, z=(0, .4), shape=1, spread=.42, where=w, ang=(way, .55)); sc, m = tones(st, cols, (3, 4, 1, 3), .12); b = t.blur(h, .5); up = .5 + .5 * np.sign(t.rng(key, i).random(st['n']) - .5).astype(F)[st['id']]; show = sat(.45 + .55 * up + .25 * d); h = np.where(m, np.maximum(h, b) + .03 + (.07 + .10 * (1 - st['e'] ** 2)) * up, h); c = np.where(m[..., None], c + (sc * (1 - .25 * st['e'] ** 2)[..., None] - c) * show[..., None], c); ro = np.where(m, .86, ro)
    lv = blades(t, key + 'v', leaf * 3, 3.6, 2.8, bend=.35, z=(0, .5), shape=3, spread=.25, where=sat(.10 + .5 * ss(.4, 1.5, d) + .35 * low) * where); lc, q = tones(lv, ('#48392a', '#50432f', '#3e3122', '#352a20'), (3, 2, 3, 4), .12); b = t.blur(h, 1); h = np.where(q, np.maximum(h, b) + .05 + .10 * lv['e'] ** 2, h); c = np.where(q[..., None], lc * (1.12 - .22 * lv['e'] + .2 * (lv['e'] < .14))[..., None], c); return h, c, np.where(q, .86, ro)


def stones(t, h, c, ro, key, sizes=(3.9, 2.7, 1.8), dens=(.018, .034, .055)):
    """small broken stones of 1.5 to 4 u, sharp, half in the ground, a little lighter and greyer than the earth"""
    r = t.rng(key); b = t.blur(h, 1.5); g = t.grain(key, .14)
    for i, (sz, d) in enumerate(zip(sizes, dens)):
        n = int(d * t.U ** 2 / sz ** 2); H, I = t.chips('%s%d' % (key, i), n, sz, z=(-.42, .02), tilt=.2); top = b + np.where(I >= 0, H, -9) - .05; m = top > h; col = np.stack([C(k) for k in ('#625e56', '#6d675e', '#54514b', '#6b6154')])[r.integers(0, 4, n)] * np.exp(r.normal(0, .10, n))[:, None]; h = np.where(m, top, h); c = np.where(m[..., None], col.astype(F)[I] * (1 + .06 * g)[..., None], c); ro = np.where(m, .72, ro)
    return h, c, ro


def frost(t, h, c, ro, key, amount=.6, wide=3.0, cut=(.0, 1.0), mask=None):
    """hoar frost grown in what is low and out of the wind: a sharp edge, thin at the rim, crystals of half a unit"""
    lo = (t.blur(h, wide) - h) / (.35 * wide) ; k = lo + .30 * t.noise(key + 'p', 3, 22, 1.1) + .10 * t.noise(key + 'f', .6, 2.4, .6) - .15; k = ss(*cut, k); k = k * mask if mask is not None else k; gr = t.grain(key, .13); k = k * sat(.88 + .08 * gr) * amount; return h + .05 * k * (1 + gr), mix(c, C(FROST) * (1 + .07 * gr)[..., None], k), mix(ro, .82 + .05 * gr, k), k


def pack(t, c, h, ro, large, k=1.0, ao=.95, cut=.16):
    """large: soft light and dark patches (log), put in after `level` took the chance ones out"""
    h = h.astype(F); c = t.level(c.astype(F), cut, .35) * np.exp(large)[..., None]; return dict(unit=t.U, col=np.clip(c, .004, 1).astype(F), h=h, rough=np.clip(ro, .10, .98).astype(F), nrm=t.normal(h, k), ao=t.ao(h, (.6, 1.8, 5), ao).astype(F))


def soil(t, key='s', tone='#4a4036', lump=1.0, dens=(.10, .22, .45, .8), skin=0.0):
    """bare earth: swells of 10 to 60 u and crumbs of .8 to 5 u; skin 0..1: pressed smooth there -> height, colour, medium noise, fine noise, grain"""
    a, b, g = t.noise(key + 'a', 9, 64, 1.5), t.noise(key + 'b', .8, 9, 1.25), t.grain(key + 'g', .12); H, v, m = crumbs(t, key + 'c', (4.6, 2.7, 1.6, .95), dens, high=.5, where=np.broadcast_to(1 - .93 * skin, a.shape)); rough = 1 - .62 * skin; h = lump * (.60 * a + .13 * b * rough + .75 * t.blur(H, .12)) + .012 * g; return h, C(tone) * np.exp((.08 * b + .05 * g) * rough + .09 * v * m)[..., None], a, b, g


def smooth(t, key, lo=14, hi=55, share=.5):
    """where the ground is pressed to a skin: patches with a clear, ragged edge, `share` of the area"""
    n = t.noise(key, lo, hi, 1.3) + .16 * t.noise(key + 'e', 1.5, 9, 1); q = float(np.quantile(n[::4, ::4], 1 - share)); return ss(q - .28, q + .28, n)


def relief(t, c, h, wide=5.0, k=.26):
    """high places dry and light, low ones damp and dark"""
    q = h - (bl(t, h, wide) if wide > 3 else t.blur(h, wide)); q /= q.std() + 1e-6; return c * np.exp(k * 1.5 * np.tanh(q / 1.5))[..., None]


def earth():
    t = T(512, 2048, 'g2earth'); skin = smooth(t, 'skin', 14, 60, .58); wet = t.noise('wet', 14, 90, 1.4); h, c, a, b, g = soil(t, dens=(.03, .09, .26, .5), skin=skin); big = t.noise('big', 42, 130, 1.0)
    c = relief(t, c, h, k=.24); h, tr = prints(t, h, 'e', 20, 6); c = relief(t, c, h, 20, .09); c = c * (1 - .22 * tr)[..., None] * np.exp(.09 * (skin - .5) * (1 - tr))[..., None]
    ro = .90 - .12 * ss(.4, 1.6, wet) - .05 * skin + .02 * b; c = c * (1 - .10 * ss(.2, 1.5, wet))[..., None]; h, c, ro = stones(t, h, c, ro, 'st'); h, c, ro = litter(t, h, c, ro)
    h, c, ro, k = frost(t, h, c, ro, 'fr', .52, 3.4, (.15, 1.15), mask=sat(.45 + .28 * tr + .25 * (1 - skin))); veil = ss(.3, 1.5, -a + .5 * b) * (1 - tr); c = mix(c, C(FROST), .13 * veil * sat(.7 + .5 * t.noise('ve', .6, 5, .7)))
    return dict(earth=pack(t, c, h, ro, .095 * np.clip(big, -2, 2), k=1.3, ao=.8))


# ---------------------------------------------------------------- ruts
def path(t, key, y0, sway, turns=0):
    """a way along x that comes back to its start after 512 u (turns: it climbs that many pictures on the way) -> y for each column, slope"""
    r = t.rng('path', key); x = np.arange(t.N) / t.N * 2 * math.pi; y = y0 + turns * t.U * np.arange(t.N) / t.N + sum(sway * r.normal(0, 1) / f ** 2.3 * np.sin(f * x + r.uniform(0, 6.3)) for f in range(1, 7)); s = (np.roll(y, -4) - np.roll(y, 4)); s = (s + t.U / 2) % t.U - t.U / 2; return y, s * t.S / 8


class Ruts:
    """wheels and tracks pressed into h one after the other. inn: inside a rut, lip: on its lip, wall: on its slope, tread: pattern in the bottom (the last one wipes the older out), wet: how readily ice stands there"""
    def __init__(s, t, h): s.t, s.h = t, h; s.inn, s.lip, s.wall, s.tread, s.wet = (np.zeros_like(h) for _ in range(5)); s.keep = ss(1.0, 1.5, t.noise('keep', 20, 90, 1.3)); s.pool = [k * t.noise('pool%d' % i, *w) for i, (k, *w) in enumerate(((.6, 5, 40, 1.3), (1, 2.5, 16, 1.3), (1, 7, 40, 1.2), (1, 16, 90, 1.3)))]; s.r = t.rng('pool')

    def go(s, P, off, w, deep, kind, soft, wet):
        """one wheel along path P, `off` units to its left: a trough of width w, `deep` units, with sloping walls and lips pushed up. soft: slumped round; raggedness is taken from another place of the noise each time"""
        t = s.t; W1, W2, W3, W4 = (np.roll(n, tuple(s.r.integers(0, t.N, 2)), (0, 1)) for n in s.pool); y, sl = P; cs = (1 / np.sqrt(1 + sl * sl)).astype(F); q = (t.y - y[None].astype(F) + t.U / 2 - off / cs[None]) % t.U - t.U / 2; q = q * cs[None] + W1; M = np.nonzero(np.abs(q) < w / 2 + 10); q = q[M]; a = np.abs(q); W2, W3, W4 = W2[M], np.tanh(W3[M]), np.tanh(W4[M]); u = np.cumsum(np.sqrt(1 + sl * sl)) / t.S; ph = (u[M[1]] / u[-1]).astype(F); n = lambda p: round(u[-1] / p); hw = 5.0 if soft else 2.7
        fade = .25 + .75 * ss(-.85, -.2, W4); x = a - w / 2 + (.10 if soft else .32) * W2 - .07 * w * W3; inn = (1 - ss(-hw * .7, hw * .35, x)) * fade; lw = 5.2 + 1.6 * W3; lip = ss(-.9, 1.1, x) * (1 - ss(1.4, lw, x)) * (.95 if soft else sat(.85 + .9 * W3)) * fade; lng = deep * (1 + .28 * W4) * (.35 + .65 * fade)
        if kind == 'track': p = (ph * n(7.2)) % 1; tr = ss(0, .18, p - .05) * ss(0, .18, .62 - p) * ss(.3, 1.6, w / 2 - a - 1.2)
        else: p = (ph * n(5.2) + a / w * .9) % 1; tr = ss(0, .18, p - .05) * ss(0, .18, .62 - p) * ss(.2, 1.1, w / 2 - a - .9) * ss(.35, .9, a)
        o = s.h[M]; base = bl(t, s.h, 8)[M]; s.h = s.h.copy(); s.h[M] = o + (.45 * base + .15 * (o - base) - lng - o) * inn + lip * (1 - inn) * lng * (.34 if soft else .46)
        for A, v in ((s.inn, inn), (s.lip, lip * (1 - inn) * min(1, deep / 3)), (s.wall, 4 * inn * (1 - inn) * (.5 if soft else 1)), (s.tread, tr * inn * s.keep[M] * (not soft)), (s.wet, wet * inn)): A[M] = np.maximum(A[M] * (1 - inn), v)


def slump(t, h, n=10, steep=1.1, k=.22):
    """wet mud slides until no slope is steeper than `steep` (what leaves one place arrives in the next)"""
    d = steep / t.S * 2; x = h[::2, ::2].copy()
    for _ in range(n):
        for ax in (0, 1): e = np.roll(x, -1, ax) - x; f = np.sign(e) * np.maximum(np.abs(e) - d, 0) * k; x += f - np.roll(f, 1, ax)
    e = x - h[::2, ::2]; return h + cv2.resize(np.pad(e, 2, mode='wrap'), None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)[4:-4, 4:-4]


def inside(t, m, far=12):
    """distance in units of every place of the mask m from its border, over the picture's edges"""
    p = int(far * t.S) + 2; return (cv2.distanceTransform(np.pad(m.astype(np.uint8), p, mode='wrap'), cv2.DIST_L2, 5)[p:-p, p:-p] / t.S).astype(F)


def water(t, h, c, ro, R, share=.38):
    """ice in `share` of the ruts' bottoms, in unequal pieces: brown and clear in the middle, a white rim full of air, long cracks, here and there broken plates -> h, c, ro, ice"""
    b = t.noise('lvb', 1, 8, 1); bot = R.inn > .6; floor = bl(t, h * R.inn, 7) / np.maximum(bl(t, R.inn, 7), .05); lv = floor + 1.35 * t.noise('lev', 14, 90, 1.2, ax=2.6) + .16 * t.noise('edg', 1.2, 8, .9) + 1.5 * R.wet; hs = t.blur(h, .9); lv -= float(np.quantile((lv - hs)[bot], 1 - share)); m = t.blur((np.where(R.inn > .35, lv - hs, -1) > 0).astype(F), .6) > .5; m &= inside(t, ~(bl(t, m.astype(F), 5) > .44)) < 8; D = inside(t, m); ice = ss(.0, .45, D)
    wide = np.clip(1.5 + .7 * t.noise('rw', 4, 30, 1.2), .6, 3.2); rim = (1 - ss(wide * .5, wide, D)) * sat(.55 + .6 * t.noise('rs', 6, 40, 1.1) + .2 * b); d, i = t.cells('ic', 480, 2.2, 6, 40); ck = (1 - ss(.04, .26, d)) * ss(-.3, .5, t.noise('ck', 12, 60, 1)); d2, i2 = t.cells('pl', 2300, .8, 3, 14); pl = ss(.75, 1.15, t.noise('pl', 22, 80, 1.2)); r = t.rng('pl'); gap = (1 - ss(.10, .45, d2)) * pl; lift = r.normal(0, .22, 2300).astype(F)[i2] * pl
    cloud = ss(.2, 1.9, t.noise('wh', 1.2, 26, 1.1)) ; deep = mix(c * .55, C('#474d4e'), .42 + .12 * np.tanh(t.noise('li', 30, 110, 1))); ic = mix(deep, C('#979d9f'), sat(.72 * rim + .28 * cloud + .42 * ck + .20 * pl * (i2 % 3 == 0))); ic = ic * (1 - .55 * gap)[..., None]
    h = mix(h, np.maximum(lv - .16 * t.noise('edg', 1.2, 8, .9), h - .15) + lift - .35 * gap - .07 * ck + .12 * rim * ss(0, .5, D) * (1 + .3 * b), ice); return h, mix(c, ic, ice * .96), mix(ro, .13 + .36 * rim + .20 * cloud + .2 * ck + .25 * gap, ice), ice


def mud():
    t = T(512, 2048, 'g2mud'); skin = smooth(t, 'skin', 15, 52, .52); h, c, a, b, g = soil(t, tone='#3e352c', lump=1.0, dens=(.07, .12, .20, .26), skin=skin); h = h + .6 * t.noise('hump', 16, 80, 1.5); R = Ruts(t, h)
    # who came by, oldest first: (y, sway, turns, distance of the two wheels, width, depth, kind, slumped, wet)
    for i, (y0, sway, turns, gap, w, deep, kind, soft, wet) in enumerate(((60, 26, 1, 66, 9.5, 2.2, 'tyre', 1, -.3), (330, 30, 0, 72, 10.5, 2.9, 'tyre', 1, .1), (150, 22, 0, 112, 22, 3.4, 'track', 0, .2), (400, 36, 0, 70, 11, 3.5, 'tyre', 0, -.3), (395, 24, 0, 112, 22, 4.0, 'track', 0, .3), (215, 30, 0, 68, 10, 4.0, 'tyre', 0, 0))):
        P = path(t, i, y0, sway, turns)
        for s in (-1, 1): R.go(P, s * gap / 2, w, deep, kind, soft, wet)
    h, tr = prints(t, R.h, 'm', 9, 4, (1.2, 1.9), .5); h = slump(t, h, 10, 1.7); h = h + .75 * R.tread; dry = (1 - R.inn) * (1 - tr)
    heap = ss(1.1, 1.7, t.noise('heap', 12, 50, 1.2)); H, v, m = crumbs(t, 'cl', (4.4, 3.2, 2.2, 1.4), (.20, .26, .26, .20), high=.75, sq=(1.2, 2.0), where=sat(.02 + .95 * R.lip + .6 * heap * dry)); wx, wy = t.noise('cx', 1, 7, 1.1), t.noise('cy', 1, 7, 1.1); H, v = t.warp(H, .45 * wx, .45 * wy), t.warp(v, .45 * wx, .45 * wy); h = h + 1.4 * np.tanh(H * .8 / 1.4) + .05 * b * (1 - .7 * skin)
    c = c * np.exp(.10 * v + .22 * R.lip * (1 - .3 * tr) + .07 * (skin - .5) * dry - .20 * R.wall - .16 * R.inn - .12 * tr)[..., None]; c = relief(t, c, h, 2.5, .07); ro = .84 - .14 * R.inn - .16 * skin * ss(-.2, 1, t.noise('shine', 10, 50, 1.2)) + .03 * b + .05 * R.lip
    h, c, ro, ice = water(t, h, c, ro, R); st = 1 - ice; h, c, ro_ = litter(t, h, c, ro, 700, 80, where=.2 + .8 * st); ro = mix(ro_, ro, ice); h, c, ro, k = frost(t, h, c, ro, 'fr', .36, 3.4, (.2, 1.5), mask=st * sat(.6 + .3 * R.inn)); tip = ss(.5, 1.5, (h - t.blur(h, 2.5)) / .5 + .4 * t.noise('tip', 2, 20, 1)) * st; c = mix(c, C(FROST), .07 * tip * sat(.5 + .5 * b))
    return dict(mud=pack(t, c, h, ro, .035 * np.clip(t.noise('big', 42, 130, 1.0), -2, 2), k=1.25, ao=.75, cut=.08))
