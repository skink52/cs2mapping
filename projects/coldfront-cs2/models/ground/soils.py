"""soils.py: earth, silt, mud, meadow, ploughed field, stubble, gravel, ballast, salt, river bed. AI-generated (Claude) for skink52."""
import math
import numpy as np
from gtex import *


def pack(t, col, h, ro, target, ao_k=.9, ao=None, even=0): return dict(unit=t.U, col=to_mean(t.even(t.level(col), even) if even else t.level(col), target), h=h, rough=np.clip(ro, .3, .98), nrm=t.normal(h), ao=t.ao(h, k=ao_k) if ao is None else ao, target=target)


def crumbs(t, key, sizes, dens, where=None, high=.7, sq=(1.5, 2.4)):
    """lumps of several sizes over each other -> (height over 0, id noise -1..1, 1 = lump)"""
    h = np.zeros((t.N, t.N), F); v = np.zeros_like(h); m = np.zeros_like(h)
    for i, (sz, d) in enumerate(zip(sizes, dens)):
        n = int(d * t.U * t.U / sz ** 2); H, I, E, a = t.pebbles('%s%d' % (key, i), n, sz, where=where, high=high, sq=sq); k = (I >= 0) & (H > h); r = t.rng(key, i).normal(0, 1, len(a)).astype(F); h = np.where(k, H, h); v = np.where(k, r[I], v); m = np.where(k, 1, m)
    return h, v, m


def silt(res=1024):
    """fine wet earth washed over paving: thin, flat, lies in joints first. Third layer of all paved materials"""
    t = T(128, res, 'silt'); a, b, g = t.noise('a', 3, 40, 1.3), t.noise('b', .5, 4, 1), t.grain('g', .1); ch, cv, cm = crumbs(t, 'c', (1.8, .9, .45), (.02, .06, .2), high=.5, where=.15 + .85 * ss(.0, 1.2, t.noise('where', 8, 38, 1.3))); h = .10 * a + .015 * b + .005 * g + .35 * ch
    c = C('#4c4032') * np.exp(.10 * a + .10 * b + .09 * g + .16 * cv * cm)[..., None]; st = (cm > 0) & (cv > 1.0); c = np.where(st[..., None], C('#5f594f') * (1 + .1 * g)[..., None], c); lf = ss(1.5, 2.0, t.noise('lf', .8, 5, .8)); c = mix(c, C('#6a4a24')[None, None] * (1 + .2 * b)[..., None], lf * .6)
    return dict(silt=pack(t, c, h, .90 + .03 * b - .06 * ss(.3, 1.2, -a), '#4c4032'))


def tones(l, cols, share, spread=.14):
    """a colour for every strip, by share, with its own lightness -> (picture, mask)"""
    r = l['r']; p = np.array(share, float); c = np.stack([C(k) for k in cols])[r.choice(len(cols), l['n'], p=p / p.sum())] * np.exp(r.normal(0, spread, l['n']))[:, None]; m = l['id'] >= 0; return c.astype(F)[l['id']], m


def ground_base(t, tone='#4c4032', lump=1.0, stony=.06):
    a, b, g = t.noise('a', 4, 45, 1.4), t.noise('b', .5, 5, 1.1), t.grain('g', .08); ch, cv, cm = crumbs(t, 'c', (3.4, 1.7, .85, .5), (.10, .3, .7, 1.0), high=.5); sh, sv, sm = crumbs(t, 'st', (1.9, .9), (stony * .5, stony * 1.6), high=.4, sq=(1.3, 2.2)); h = lump * (.42 * a + .045 * b + .62 * ch) + .012 * g; c = C(tone) * np.exp(.11 * a + .10 * b + .08 * g + .10 * cv * cm)[..., None]
    k = (sm > 0) & (sh > .55 * ch); h = np.where(k, h + .6 * sh, h); st = np.stack([C(x) for x in ('#544e46', '#615848', '#4b4138', '#6d665a')])[np.clip((sv + 2).astype(int), 0, 3)]; return h, np.where(k[..., None], st * (1 + .08 * g)[..., None], c), k, a, b, g


def leaves(t, h, c, n, size=3.6, key='lv', cols=('#5e4126', '#6b5230', '#4a3424', '#7d6434', '#3b2c20'), share=(3, 2, 4, 1, 4)):
    """fallen leaves lying on the ground"""
    l = blades(t, key, n, size, size * .75, bend=.35, z=(0, .5), shape=3, spread=.2); lc, m = tones(l, cols, share); vein = (1 - ss(0, .12, l['e'])); lc = lc * (1 + .25 * vein - .15 * l['e'])[..., None]; b = t.blur(h, 1.2); return np.where(m, np.maximum(h, b) + .04 + .05 * l['e'] ** 2 + .03 * l['h'], h), np.where(m[..., None], lc, c), m


def earth(res=1024):
    """trodden earth: paths, verges, house feet"""
    t = T(128, res, 'earth'); h, c, k, a, b, g = ground_base(t); wt = ss(.1, 1.3, -a); c = c * (1 - .22 * wt)[..., None]; st = blades(t, 'straw', 190, 4.2, .22, bend=.3, z=(0, .3), shape=1); sc, m = tones(st, ('#776a49', '#5d5137', '#877a56'), (2, 3, 1)); h = np.where(m, h + .10 + .1 * st['h'], h); c = np.where(m[..., None], sc, c); h, c, lm = leaves(t, h, c, 45)
    ro = .90 - .20 * wt * (1 - k) + .03 * b; return dict(earth=pack(t, c, h, np.where(lm, .80, ro), '#4c4032'))


def tread(t, x, u, w=13.5, pitch=3.8, depth=1.0):
    """print of a steel track with rubber blocks: x across (0 = middle), u along -> height"""
    q = (u / pitch) % 1; a = np.abs(x); pad = ss(0, .08, q - .10) * ss(0, .08, .74 - q) * ss(0, .4, a - .9) * ss(0, .4, w * .44 - a); horn = ss(0, .3, .8 - a) * ss(0, .1, .3 - np.abs(q - .42)); inside = ss(0, .8, w / 2 - a); rim = np.exp(-((a - w / 2 - .7) / .9) ** 2); return -depth * (.45 * inside + .55 * pad + .4 * horn) + .75 * depth * rim


def mud(res=1024):
    """churned wet mud, softened tread prints that cross, standing water in the lows"""
    t = T(128, res, 'mud'); a, b, g = t.noise('a', 5, 45, 1.5), t.noise('b', .6, 6, 1.2), t.grain('g', .1); ch, cv, cm = crumbs(t, 'c', (4.5, 2.4, 1.2, .6), (.06, .14, .3, .4), high=.55); wx = 3.2 * t.noise('wx', 25, 90, 1.5); d = lambda v, c: (v - c + 64) % 128 - 64
    keep = ss(-1.4, .1, t.noise('keep', 10, 60, 1.4)); p = np.minimum(0, 0) ; cl, _, _ = lumps(t, 'cl', (7.5, 4.2, 2.4, 1.3), (.30, .5, .7, .8), high=.6); h = .60 * a + .05 * b + .45 * t.blur(cl, .18) * (1 - .7 * keep); tr = sum(tread(t, d(t.x + wx, c0), t.y, w=24, pitch=6.4) for c0 in (22, 88)); tr2 = tread(t, d(t.y + .7 * wx, 50), t.x, w=24, pitch=6.4); h = h + keep * tr * 1.25; h = mix(h, .4 * h + tr2 * 1.25, sat((np.abs(d(t.y + .7 * wx, 50)) < 13) * keep * .8)) ; h = t.blur(h, .06) + .02 * g
    lv = h - np.percentile(h, 17); low = 1 - ss(-.35, .25, lv); c = C('#4c4032') * np.exp(.09 * a + .10 * b + .06 * g + .08 * cv * cm + .16 * np.clip(h, -1, 1))[..., None]; c = c * (1 - .38 * low)[..., None]; ro = .70 + .03 * b - .50 * low; h2 = np.maximum(h, np.percentile(h, 17) - .05); h2, c, m = leaves(t, h2, c, 16); d_ = pack(t, c, h2, ro, '#4c4032'); return dict(mud=d_)


def meadow(res=2048):
    """wet meadow in October. A short, grazed, with leaves and clover; B longer, lodged tufts with dead blades"""
    out = {}; ty = [('#474c33', '#3b412d', '#53573b', '#605c42', '#746b50', '#30352a'), ]
    for nm, (n, ln, z, share, bend, dead) in dict(meadow=(170000, 3.6, 1.6, (5, 5, 3, 1.2, .7, 4), .9, .0), meadow_long=(120000, 6.4, 3.0, (4, 4, 3, 3, 2.6, 3), 1.2, .5)).items():
        t = T(256, res, nm); h, c, k, a, b, g = ground_base(t, '#3a342b', .7, .01); tuft = t.noise('tuft', 3, 16, 1.1); wh = sat(.72 + .30 * tuft + .12 * a); l = blades(t, 'g', n, ln, .30, bend=bend, z=(.1, z), where=wh); gc, m = tones(l, ty[0], share, .17); gc = gc * (.50 + .62 * ss(.0, z * .8, l['h']) + .10 * l['t'])[..., None] * (1 - .22 * l['e'])[..., None]; gh = .35 * z * tuft * .4 + l['h'] * (.75 + .2 * tuft)
        H = np.where(m, np.maximum(h * .5 + gh, h * .5), h * .5); c = np.where(m[..., None], gc, c * .75); s2 = blades(t, 'dead', int(2500 + 14000 * dead), ln * 1.1, .22, bend=.6, z=(z * .4, z), where=sat(.4 + .5 * tuft)); dc, dm = tones(s2, ('#8d8258', '#746844', '#a0956c'), (3, 4, 1), .12); dm &= s2['h'] * .8 > H - .3; H = np.where(dm, np.maximum(H, s2['h']), H); c = np.where(dm[..., None], dc, c)
        cl = blades(t, 'clover', 2600 if nm == 'meadow' else 500, 1.0, .85, bend=.2, z=(.5, z * .8), shape=2, where=ss(.4, 1.2, t.noise('cz', 10, 50, 1.4))); cc, cm = tones(cl, ('#3f4a32', '#36412d', '#4b5639'), (3, 3, 1), .12); cm &= cl['h'] + .5 > H - .5; H = np.where(cm, np.maximum(H, cl['h'] + .3), H); c = np.where(cm[..., None], cc * (.8 + .3 * cl['e'])[..., None], c); H, c, lm = leaves(t, H, c, 50, 3.0)
        c = mix(c, c * np.array([1.13, 1.0, .82], F), ss(.4, 1.6, t.noise('yel', 14, 80, 1.3)) * .6); dep = ss(-.4, z * .7, H); out[nm] = pack(t, c, H, np.where(m, .74, .90) - .05 * dep, '#3f4430', ao=(.35 + .65 * dep) * t.ao(H, k=.6)); out[nm]['nrm'] = t.normal(H, .22 if nm == 'meadow' else .16); out[nm]['rough'] = np.where(m, .94, .97).astype(F)
    return out


def lumps(t, key, sizes, dens, rag=.16, high=.75):
    """a heap of ragged, angular clods -> (height, tone, mask)"""
    H, v, m = crumbs(t, key, sizes, dens, high=high, sq=(1.25, 2.1)); wx, wy = t.noise(key + 'x', 1.0, 6, 1.1), t.noise(key + 'y', 1.0, 6, 1.1); k = rag * sizes[0] * .35; return t.warp(H, wx * k, wy * k), t.warp(v, wx * k, wy * k), t.warp(m, wx * k, wy * k)


def plough(res=2048):
    """turned autumn furrows, 14 u apart, running along x: slices with a smooth cut face, broken into clods, straw roots"""
    t = T(256, res, 'plough'); a, b, g = t.noise('a', 6, 60, 1.4), t.noise('b', .8, 6, 1.3), t.grain('g', .08); per = 256 / 18; wv = 1.7 * t.noise('wv', 16, 90, 1.5) + .6 * t.noise('w2', 3, 15, 1.2); f = ((t.y + wv) / per) % 1; row = (np.floor((t.y + wv) / per) % 18).astype(int); r = t.rng('row'); lift = r.normal(0, .6, 18)[row]; tone = r.uniform(.955, 1.045, 18).astype(F)[row]
    prof = np.where(f < .66, f / .66, ((1 - f) / .34) ** .8); brk = ss(-.7, 1.3, t.noise('brk', 5, 34, 1.3)); L, cv, cm = lumps(t, 'c', (5.6, 4.0, 2.7, 1.8, 1.0), (.42, .55, .8, .9, .8), rag=.09, high=.95); fine, fv, fm = crumbs(t, 'f', (1.1, .65), (.8, 1.2), high=.6)
    h = 4.6 * prof ** 1.2 + lift + .35 * a + .06 * b + L * (.55 + .85 * brk) + .22 * fine + .012 * g; shine = ss(.15, .5, f) * (1 - ss(.58, .70, f)) * (1 - brk) * (1 - ss(.3, 1.0, L)); top = ss(.6, 7, h)
    c = C('#4c4032') * np.exp(.07 * a + .07 * b + .06 * g + .09 * cv * cm + .05 * fv * fm)[..., None] * ((.66 + .55 * top) * tone)[..., None]; c = mix(c, c * np.array([.78, .78, .83], F), shine); s = blades(t, 's', 1500, 4.0, .26, bend=.25, z=(0, .4), shape=1, where=ss(.1, 1.2, t.noise('sz', 5, 30, 1.2)) * (.3 + .7 * (f < .35))); sc, m = tones(s, ('#7a6d4c', '#5f5439', '#8d815c'), (3, 4, 1)); h = np.where(m, h + .12, h); c = np.where(m[..., None], sc, c)
    return dict(plough=pack(t, c, h, .92 - .34 * shine + .02 * b, '#4c4032', even=3, ao=(.5 + .5 * top) * t.ao(h, (.7, 2, 5), .9)))


def stubble(res=1024):
    """cut corn: rows of stalks 6.4 u apart along x, chaff, green regrowth between them"""
    t = T(128, res, 'stub'); h, c, k, a, b, g = ground_base(t, '#4a3f30', .6, .03); f = np.abs(((t.y + .5 * t.noise('w', 6, 40, 1.3)) / 6.4) % 1 - .5) * 2; row = ss(.52, .86, f); ch = blades(t, 'chaff', 15000, 3.6, .20, bend=.35, z=(0, .6), shape=1, where=.35 + .4 * row); cc, m = tones(ch, ('#7f7350', '#665a3e', '#94885f', '#54492f'), (3, 4, 1.2, 3), .16); h = np.where(m, h + .15 + .45 * ch['h'], h); c = np.where(m[..., None], cc * (1 - .25 * ch['e'])[..., None], c)
    gr = blades(t, 'gr', 9000, 2.6, .24, bend=.8, z=(.2, 1.2), where=ss(.2, 1.5, t.noise('gz', 6, 34, 1.2)) * (1 - row)); gc, gm = tones(gr, ('#4d5c30', '#3c4a28', '#5e6a3a'), (3, 3, 1)); h = np.where(gm, h + gr['h'] * .8, h); c = np.where(gm[..., None], gc, c)
    st = blades(t, 'stalk', 9000, 1.7, .40, bend=.10, z=(1.0, 3.0), shape=1, where=row * .9); sc, sm = tones(st, ('#7d7250', '#6a5f42', '#8e835e', '#574d36'), (4, 4, 1.5, 2), .14); cut = ss(.72, .9, st['t']); sc = sc * (.55 + .6 * st['t'])[..., None] * (1 - .35 * st['e'] ** 2)[..., None]; sc = mix(sc, C('#978b66')[None, None] * (1 - .6 * ss(.5, .0, st['e']))[..., None], cut * .8); h = np.where(sm, np.maximum(h, st['h'] + .4), h); c = np.where(sm[..., None], sc, c)
    return dict(stubble=pack(t, c, h, .86 + .04 * b, '#5d533a'))


def gravel(res=1024):
    """crushed stone and gravel, grey-brown, fines between"""
    t = T(128, res, 'gravel'); a, b, g = t.noise('a', 5, 45, 1.4), t.noise('b', .6, 6, 1.1), t.grain('g', .08); H = np.zeros((res, res), F); v = np.zeros_like(H)
    for i, (sz, d) in enumerate(((2.2, .30), (1.5, .8), (1.0, 1.4), (.7, 1.6))): n = int(d * t.U ** 2 / sz ** 2); D, I = t.chips('p%d' % i, n, sz, z=(-.5, .25)); k = (I >= 0) & (D > H); H = np.where(k, D, H); v = np.where(k, t.rng('p', i).normal(0, 1, n).astype(F)[I], v)
    fz = .14 + .13 * a + .05 * b; k = H > fz; h = np.maximum(H, fz) + .02 * g; pal = np.stack([C(x) for x in ('#54504a', '#5f5b54', '#68635b', '#736d64', '#685a4c', '#7f796f')])
    st = pal[np.clip((v * 1.2 + 2.4).astype(int), 0, 5)] * (1 + .08 * g + .05 * b)[..., None]; c = np.where(k[..., None], st, C('#58524a') * np.exp(.12 * a + .10 * b + .10 * g)[..., None]); c = mix(c, C('#5a544b')[None, None] * (1 + .1 * b)[..., None], (1 - ss(.0, .35, h - fz)) * k * .55); lo, hi = np.percentile(h, [.2, 99.8]); return dict(gravel=dict(pack(t, c, h, np.where(k, .78, .93) + .03 * b, '#605d58'), blend=sat((h - lo) / (hi - lo)) ** .6))      # stretched for blending only: single stones stand out at the rim


def ballast(res=1024):
    """broken basalt of the railway, 5 to 6 cm, brown with brake dust. B: the same stones soaked with oil and filled with ash. C-layer `cinders`: ash of the works yard"""
    t = T(128, res, 'ballast'); a, b, g = t.noise('a', 5, 45, 1.4), t.noise('b', .5, 5, 1.1), t.grain('g', .08); r = t.rng('b'); H = np.full((res, res), -9, F); v = np.zeros_like(H)
    for i, (sz, d) in enumerate(((3.0, .9), (2.5, 1.3), (2.0, 1.2), (1.4, .7))):
        D, I = t.chips('b%d' % i, int(d * t.U ** 2 / sz ** 2), sz, z=(-.9, .6)); k = (I >= 0) & (D > H); H = np.where(k, D, H); v = np.where(k, r.normal(0, 1, int(d * t.U ** 2 / sz ** 2)).astype(F)[I], v)
    H = np.maximum(H, -1.7); h = H + .035 * t.noise('fac', .4, 2.2, .9) + .010 * g; dep = ss(-.9, .8, h); c = np.stack([C(x) for x in ('#262423', '#332f2d', '#3f3935', '#4a4039', '#57504a')])[np.clip((v * 1.25 + 2).astype(int), 0, 4)] * np.exp(.09 * g + .05 * b)[..., None]; rust = ss(-.2, 1.6, a + .3 * b) * ss(.2, 1, dep); c = mix(c, C('#54392a')[None, None] * (1 + .1 * g)[..., None], rust * .40); c *= (.12 + 1.0 * dep)[..., None]; ao = (.25 + .75 * dep) * t.ao(h, (.6, 1.6), .8)
    A = pack(t, c.copy(), h, .82 + .03 * b, '#2f2a27', ao=ao); fz = -.35 + .20 * a + .06 * b; ash = ss(-.08, .10, fz - h); h2 = np.maximum(h, fz + .03 * g); oil = sat(.35 + .5 * t.noise('oil', 6, 50, 1.4)); c2 = mix(c, C('#33302e') * np.exp(.14 * b + .10 * g)[..., None], ash); c2 = c2 * (1 - .45 * oil * (1 - ash * .4))[..., None]; B = pack(t, c2, h2, mix(.80 - .12 * oil, .92 - .12 * oil, ash), '#2f2a27', ao=np.maximum(ao, ash * .9)); return dict(ballast=A, ballast_oil=B)


def cinders(res=1024):
    """rolled ash and slag of the works yard, coal crumbs, a little rust"""
    t = T(128, res, 'cinders'); a, b, g = t.noise('a', 4, 45, 1.4), t.noise('b', .5, 5, 1.1), t.grain('g', .09); H, v, m = crumbs(t, 'p', (1.7, 1.0, .55), (.12, .5, 1.2), high=.65, sq=(1.2, 2.2)); h = .35 * a + .05 * b + .6 * H + .03 * g; pal = np.stack([C(x) for x in ('#1c1b1b', '#2d2a29', '#3b3735', '#54402f', '#4c4845')]); c = np.where((m > 0)[..., None], pal[np.clip((v * 1.1 + 2).astype(int), 0, 4)], C('#34302d')) * np.exp(.10 * a + .09 * b + .11 * g)[..., None]
    wt = ss(.3, 1.5, -a); return dict(cinders=pack(t, c * (1 - .2 * wt)[..., None], h, .92 - .22 * wt, '#2f2a27'))


def salt(res=1024):
    """potash salt blown over the ground: a thin grey-white crust, cracked, trodden, earth showing through. Not white: the mean of the heap's lit and shaded colour"""
    t = T(128, res, 'salt'); a, b, g = t.noise('a', 5, 55, 1.4), t.noise('b', .6, 7, 1.2), t.grain('g', .08); d, i = t.cells('crust', 700, .25, 1.2, 8); z = ss(-.3, .9, t.noise('z', 12, 70, 1.4)); ck = (1 - ss(.04, .24, d + .03 * b)) * z; curl = ss(1.4, .1, d) * z * .16; H, v, m = crumbs(t, 'p', (1.4, .8, .45), (.05, .2, .6), high=.6); thin = .35 * ss(1.4, 2.4, -a + .45 * b); h = .22 * a + .05 * b + .4 * H + curl - .35 * ck - .12 * thin + .015 * g
    c = C('#b5afa3') * np.exp(.05 * a + .05 * b + .04 * g + .05 * v * m)[..., None]; c = mix(c, C('#6d6250') * np.exp(.12 * b)[..., None], sat(thin * .75 + ck * .6)); c = mix(c, C('#a39c90') * np.ones_like(c), ss(.2, 1.4, a) * .3); return dict(salt=pack(t, c, h, .80 + .05 * b + .08 * thin, '#96938a'))


def riverbed(res=1024):
    """rolled river stones of three sizes, half sunk in silt, brown slime on the lee sides"""
    t = T(128, res, 'river'); a, b, g = t.noise('a', 6, 50, 1.4), t.noise('b', .8, 7, 1.2), t.grain('g', .08); H, v, m = crumbs(t, 'p', (11, 7, 4.4, 2.6, 1.5), (.12, .34, .6, .8, .8), high=.52, sq=(1.9, 2.5)); fz = .45 + .35 * a + .06 * b; k = H > fz; h = np.maximum(H, fz) + .012 * g; pal = np.stack([C(x) for x in ('#4b4944', '#57534a', '#635c4e', '#5e4e44', '#6d685e', '#42403c')]); st = pal[np.clip((v * 1.4 + 2.5).astype(int), 0, 5)] * (1 + .07 * g + .06 * b)[..., None]
    c = np.where(k[..., None], st, C('#4a4232') * np.exp(.10 * a + .10 * b + .06 * g)[..., None]); sl = ss(-.3, 1.2, t.noise('slime', 3, 26, 1.2) - .3 * (h - fz)); c = mix(c, C('#3f3d26') * np.exp(.12 * b)[..., None], sl * .55 * k); c = mix(c, c * .8, 1 - ss(0, .5, h - fz)); return dict(riverbed=pack(t, c, h, np.where(k, .55, .80) + .04 * b, '#504a3c', even=5, ao=t.ao(h, (.8, 2.5), .9)))
