"""roads.py: concrete slabs with tar joints, asphalt. AI-generated (Claude) for skink52."""
import math
import numpy as np
from gtex import *
from soils import pack


def stones(t, key, size, dens, h=.35):
    """fine broken stone in a binder -> (height above the binder, tone -2..2, 1 = stone)"""
    H, I, E, a = t.pebbles(key, int(dens * t.U * t.U / size ** 2), size, spread=.3, z=(-.5, .15), high=h, sq=(1.7, 3)); k = I >= 0; v = t.rng(key).normal(0, 1, len(a)).astype(F); return np.where(k, np.maximum(H, 0), 0), np.where(k, v[I], 0), k & (H > 0)


def slab(res=2048):
    """one slab of 300 x 300 u, the tar joint half on each side of the picture's edge: turn the picture by 0, 90, 180 or 270 degrees or mirror it from slab to slab. A whole, B cracked with a lost corner, spalls and tar repairs"""
    t = T(300, res, 'slab'); r = t.rng('s'); g, g2 = t.grain('g', .07), t.grain('g2', .16); m1, m2, big, wide = t.noise('m1', .6, 4, 1), t.noise('m2', 3, 25, 1.2), t.noise('big', 20, 120, 1.2), t.noise('wide', 60, 300, 1)
    e = np.minimum(np.minimum(t.x, t.U - t.x), np.minimum(t.y, t.U - t.y)); broom = t.noise('broom', .22, 60, .55, ax=26, ang=90) * (.6 + .4 * ss(-1, 1, m2)); worn = ss(-.4, 1.5, big + .5 * m2)
    ah, av, am = stones(t, 'ag', .62, .55, .4); bh, bv, bm = stones(t, 'ag2', 1.25, .16, .32); av = np.where(bm, bv, av); am = am | bm; ah = np.maximum(ah, bh); out = {}
    for nm in ('slab', 'slab_broken'):
        old = nm == 'slab_broken'; cr = [t.crack('h%d' % i, *q, rough=.13) for i, q in enumerate([((0, 170), (118, 205)), ((118, 205), (300, 188))][:2 if not old else 0])]
        if old: cr = [t.crack('b%d' % i, *q, rough=.11) for i, q in enumerate([((58, 300), (300, 74)), ((0, 88), (130, 232)), ((190, 0), (222, 146)), ((0, 88), (92, 0)), ((40, 44), (0, 20))])]
        dc = t.lines(cr) + .10 * np.abs(m1); wd = (.10 if not old else .34) * (.7 + .5 * sat(m2 + .5)); crack = 1 - ss(wd * .5, wd * 1.5 + .10, dc)
        jw = 1.15 + .07 * m1 + .22 * m2 + (.9 * ss(1.0, 2.2, m2 + .3 * big)); sp = np.maximum(ss(1.05, 1.5, m2 * .75 + .5 * m1 + (1.5 if old else .6) * np.exp(-e / 3.5) + (.9 * np.exp(-dc / 1.6) if old else 0) - .35), 0); tar = 1 - ss(-.12, .14, e - jw)
        lost = np.zeros_like(e); fill = lost
        if old: q = (300 - t.x) + .8 * (300 - t.y) + 9 * m2 + 2.2 * m1 - 70; lost = 1 - ss(-1.2, .8, q); seal = (1 - ss(.55, .95, dc + .12 * m1)) * ss(-.3, .1, wide + .4 * np.sin(t.x / 37)); fill = np.maximum(seal * .9, 0)
        ex = np.clip(ss(.2, 1.4, worn + .35 * m2 - (.55 if not old else .3)) + sp, 0, 1); sf = .045 * broom * (1 - ex) + .012 * g + .02 * m1 + .10 * m2 * .4 + .16 * ah * ex; arris = -.45 * (1 - ss(0, 1.6, e - jw)) ** 2; h = sf + arris - .42 * sp * (1 - .4 * ah) - .7 * crack; h = np.where(lost > .5, -.62 + .30 * ah + .10 * m1 + .16 * m2, h)
        th = -.28 + .16 * m1 * .5 + .10 * m2 - .25 * ((1.0 - np.clip(e / jw, 0, 1)) ** 2); tar = np.maximum(tar, 0); h = np.where(tar > .5, np.maximum(th, h - .3 * tar), h); h = h + fill * .14
        c = C('#918e86') * np.exp(.055 * g + .05 * m1 * .8 + .075 * m2 + .05 * broom * (1 - ex))[..., None]; stone = np.stack([C(k) for k in ('#6b6862', '#837a6c', '#9a968e', '#75604f', '#a7a196')])[np.clip((av * 1.1 + 2.2).astype(int), 0, 4)]; c = mix(c, stone * (1 + .06 * g)[..., None], am * ex * .8); c = mix(c, c * np.array([.86, .82, .74], F), sat(sp * .8 + lost)); c = mix(c, C('#4a4338') * np.exp(.12 * m1)[..., None], lost * .7)
        pores = ss(2.3, 3.2, g2 + .3 * m1) * (1 - ex); c *= (1 - .45 * pores)[..., None]; h = h - .10 * pores; dirt = sat(.70 * np.exp(-np.maximum(e - jw, 0) / (2.0 + 2.2 * sat(m2 + .6))) + .42 * ss(-.2, 1.6, wide + .5 * m2) + .5 * np.exp(-dc / .9) * (1 if old else .5) + .55 * lost); c = mix(c, C('#5c5344') * np.exp(.12 * m1)[..., None], dirt * .72)
        drip = ss(1.5, 2.3, t.noise('drip', 2, 14, 1.0)) * np.exp(-e / 14); rust = ss(1.6, 2.6, t.noise('rust', 4, 40, 1.4)); c = mix(c, c * np.array([1.0, .82, .64], F), rust * .5); tarc = C('#26241f') * np.exp(.16 * g + .12 * m2)[..., None]; dusty = ss(.4, 1.8, m2 + .3 * g2) * .25; tarc = mix(tarc, C('#6a6151') * np.ones_like(c), dusty); c = mix(c, tarc, sat(tar + fill + .55 * drip * (1 - tar))); c = mix(c, C('#2a251e') * np.ones_like(c), crack * (1 - fill))
        if old: wd2 = ss(.9, 2.0, t.noise('weed', 1.5, 12, 1)) * sat(np.exp(-dc / 1.2) + tar * .6); c = mix(c, C('#414625') * np.exp(.3 * g)[..., None], wd2 * .85); h = h + .16 * wd2
        ro = .83 + .03 * m1 + .04 * ex - .08 * worn * (1 - ex); ro = mix(ro, .62 + .10 * dusty * 2 + .04 * g, sat(tar + fill)); ro = mix(ro, .92, dirt * .6 * (1 - tar)); out[nm] = pack(t, c, h, ro, '#8e8c86', even=7); out[nm]['ao'] = t.ao(h) * (1 - .5 * crack)
    return out


def asphalt(res=2048):
    """a road of the sixties: A closed, with the stones worn pale at the top; B old: net cracks, lost stones, filled holes"""
    t = T(256, res, 'asph'); g, m1, m2, big = t.grain('g', .07), t.noise('m1', .6, 5, 1), t.noise('m2', 4, 30, 1.2), t.noise('big', 25, 120, 1.2); ah, av, am = stones(t, 'a', .34, 2.8, .30); bh, bv, bm = stones(t, 'b', .60, .75, .26); H = np.maximum(ah, bh); v = np.where(bh >= ah, bv, av); st = am | bm; out = {}
    pal = np.stack([C(k) for k in ('#4b4a48', '#565451', '#605e5a', '#6b6862', '#7a766e', '#63574c')]); pick = pal[np.clip((v * 1.0 + 1.9).astype(int), 0, 5)]; grav = sat(H / .16)
    d1, i1 = t.cells('net', 1000, .22, 1.2, 9); d2, i2 = t.cells('net2', 60, .9, 2, 24); zone = ss(.1, 1.0, t.noise('zone', 22, 130, 1.5) + .12 * m2)
    for nm in ('asphalt', 'asphalt_old'):
        old = nm == 'asphalt_old'; pol = sat(.55 + .3 * m2 * .5 + .2 * big) if not old else sat(.75 + .3 * m2 * .5); hh = H * (1.0 if not old else 1.25) + .02 * m1 + .10 * m2 * .5; c = mix(C('#3d3b38') * np.exp(.09 * g + .06 * m1 + .04 * m2)[..., None], pick * (1 + .06 * g)[..., None], st * grav * (.45 + .4 * pol)); ro = .90 - .16 * pol * grav + .03 * m1
        fine = t.lines([t.crack('f%d' % i, *q, rough=.10) for i, q in enumerate([((20, 0), (60, 130)), ((60, 130), (20, 256)), ((60, 130), (190, 160))])]) if not old else None; w = np.maximum(.09 + .03 * m2, .03)
        if old:
            cz = sat(1.15 * zone); ck = np.maximum((1 - ss(.05, .19, d1 + .02 * g + .03 * m1)) * ss(.35, .8, cz), (1 - ss(.08, .26, d2 + .04 * m1)) * ss(.0, .35, cz + .1)); tilt = t.rng('tl').normal(0, .07, 1000)[i1] * ss(.35, .8, cz); hh = hh + tilt - .55 * ck - .10 * (1 - ss(0, 1.1, d1)) * ss(.35, .8, cz); hole = ss(1.75, 1.95, big * .6 + .8 * m2 + .25 * m1); hh = hh - .55 * hole * (1 - .6 * H); c = mix(c, C('#4a443b') * np.exp(.15 * m1)[..., None], sat(hole * .6 + (1 - ss(.1, .7, d1)) * ss(.35, .8, cz) * .30))
            sv = ss(1.7, 1.9, t.noise('sealer', 14, 60, 1.6) + .14 * m1); c = mix(c, C('#2b2a29') * np.exp(.10 * g)[..., None], sv * .85 * (1 - ck)); hh = mix(hh, .10 + .35 * hh, sv); ro = mix(ro, .66 + .05 * m1, sv)
        else: ck = 1 - ss(w * .6, w * 1.8, fine + .05 * np.abs(m1)); hh = hh - .4 * ck
        c = mix(c, C('#1f1c18') * np.ones_like(c), ck * .85); dust = sat(.16 + .05 * m2 + .06 * big) * (1 - grav * .7); c = mix(c, C('#6b6253') * np.ones_like(c), dust * .55); ro = mix(ro, .93, sat(ck + dust * .6)); oil = ss(1.7, 2.6, t.noise('oil', 5, 40, 1.4)); out[nm] = pack(t, c, hh, ro, '#565656', even=4)
    return out
