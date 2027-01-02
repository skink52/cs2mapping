"""setts.py: stone paving. fan (large sett laid in arcs), sett (street sett in rows), gutter, kerb, yard. AI-generated (Claude) for skink52.

Sizes at 41 u/m. The arcs follow the German segment arc: a quarter circle, larger stones at the crown, smaller at the sides, and every second course runs through where two arcs meet."""
import math
import numpy as np
from gtex import *

# stone kinds: colour, share, grain contrast, gloss (roughness of the worn head)
BASALT = [('#4c4b4a', .36, .4, .58), ('#575451', .24, .4, .60), ('#5e5951', .17, .7, .66), ('#68625b', .12, 1.0, .68), ('#736e66', .05, 1.4, .70), ('#594e45', .05, .7, .70), ('#65534a', .012, .6, .76)]


def quad_inset(p, g):
    """moves every side of a four-cornered stone in by g (one number a side)"""
    p = np.array(p, float); n = len(p); a = np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]); p = p if a > 0 else p[::-1]; L = []
    for i in range(n): e = p[(i + 1) % n] - p[i]; e /= np.linalg.norm(e) + 1e-9; m = np.array([-e[1], e[0]]); L.append((m, m @ p[i] + g[i % len(g)]))
    return np.array([np.linalg.solve(np.array([L[i - 1][0], L[i][0]]), [L[i - 1][1], L[i][1]]) for i in range(n)])


def fan_polys(t, chord=64.0, depth=6.4, joint=.24, jit=.26):
    """segment arcs: courses are copies of one quarter circle moved up by `depth`; where two arcs meet the courses take turns to run through"""
    R = chord / math.sqrt(2); r = t.rng('fan'); out = []; arcs, rows = round(t.U / chord), round(t.U / depth); half = depth * math.cos(math.pi / 4) / 2 / R
    gd = lambda q: math.atan(math.sinh(q)); inv = lambda th: math.asinh(math.tan(th)); place = {}
    for k in range(arcs):
        for j in range(rows):
            right = half if j % 2 == 0 else -half; left = -half if j % 2 else half; a, b = inv(-math.pi / 4 + left), inv(math.pi / 4 + right); L = (b - a) * R / depth; n = max(8, round(L * 1.02 + r.normal(0, .55)))
            w = np.exp(r.normal(0, .13, n)); q = a + (b - a) * np.r_[0, np.cumsum(w) / w.sum()]; th = np.array([gd(v) for v in q]); sk = np.r_[0, r.normal(0, .02, n - 1), 0]; dy = r.normal(0, jit * .35, n)
            for i in range(n):
                def pt(th_, up): f = th_ + (depth * math.sin(th_) / R if up else 0); return (k + .5) * chord + R * math.sin(f), (j + up) * depth + R * (math.cos(f) - .85) 
                p = [pt(th[i], 0), pt(th[i + 1], 0), pt(th[i + 1] + sk[i + 1], 1), pt(th[i] + sk[i], 1)]; p = np.array(p) + r.normal(0, jit * .28, (4, 2)); p[:, 1] += dy[i]
                out.append(quad_inset(p, joint * r.uniform(.55, 1.5, 4)))
    return out


def row_polys(t, depth, length, joint=.26, jit=.26, spread=.16, bow=0.0):
    """rows across x: courses of `depth`, stones about `length` long, joints that never stand over each other"""
    r = t.rng('rows'); rows = round(t.U / depth); out = []; D = t.U / rows; prev = np.array([]); cuts = []
    ys = np.arange(rows + 1) * D; ys[1:-1] += r.normal(0, jit * .35, rows - 1); ph = r.uniform(0, 6.28, 3)
    def lift(x): return sum(a * math.sin(2 * math.pi * f * x / t.U + p) for a, f, p in zip((.5, .35, .2), (1, 2, 3), ph)) * jit
    for j in range(rows):
        n = round(t.U / length + r.normal(0, .8)); best = None
        for _ in range(24):
            w = np.exp(r.normal(0, spread, n)); q = r.uniform(0, length) + np.r_[0, np.cumsum(w) / w.sum()] * t.U; m = 9 if not len(prev) else min(np.min(np.abs((prev[:, None] - q[None, :-1] + t.U / 2) % t.U - t.U / 2)), 9)
            if best is None or m > best[0]: best = (m, q)
        q = best[1]; prev = q[:-1]
        for i in range(n):
            p = np.array([(q[i], ys[j] + lift(q[i])), (q[i + 1], ys[j] + lift(q[i + 1])), (q[i + 1], ys[j + 1] + lift(q[i + 1])), (q[i], ys[j + 1] + lift(q[i]))]) + r.normal(0, jit * .4, (4, 2)); out.append(quad_inset(p, joint * r.uniform(.6, 1.5, 4)))
    return out


def pave(t, polys, kinds=BASALT, dome=.50, bevel=1.0, joint_d=1.0, uneven=.15, tilt=.03, facet=.035, corner=.34, wob=.085, missing=0.0, chipped=.25):
    """height and masks of laid stones -> dict. Heights: 0 = mean head of a stone, joints down to -joint_d"""
    r = t.rng('pave'); n = len(polys); s = t.stones(polys, corner * r.uniform(.7, 1.5, n), wob * r.uniform(.5, 1.6, n)); I = s['id']; d = s['d']; on = lambda a: np.asarray(a, F)[I]
    size = np.array([np.linalg.norm(p.max(0) - p.min(0)) for p in polys]); p = np.array([k[1] for k in kinds]); kind = r.choice(len(kinds), n, p=p / p.sum())
    H0 = r.normal(0, uneven, n) - (r.random(n) < missing) * r.uniform(.3, .8, n); tx, ty = r.normal(0, tilt, (2, n)); bw = on(bevel * r.uniform(.6, 1.35, n)); q = sat(d / bw); edge = 1 - np.sqrt(np.maximum(1 - (1 - q) ** 2.0, 0)); R2 = (s['lx'] ** 2 + s['ly'] ** 2) / on(size / 2) ** 2
    f1, f2, f3 = t.noise('f1', 1.2, 5, 1.2), t.noise('f2', .35, 1.6, 1.0), t.grain('f3', .12); split = on(r.uniform(.4, 1.6, n)); sm = (split < 1.45).astype(F)                 # heads worn smooth, one stone in eight still rough
    ch = t.noise('chip', .7, 4, 1.0); chip = on(r.random(n) < chipped) * ss(.7, 1.5, ch) * (1 - ss(.5, 1.7, d))                                       # corners knocked off
    top = on(H0) + s['lx'] * on(tx) + s['ly'] * on(ty) + dome * .5 * (.45 - R2) + facet * split * f1 * (1 - .55 * q * sm) + facet * .30 * split * f2 * (1 - .75 * q * sm) + .006 * f3 * (1 - .6 * q * sm) - .42 * chip
    stone = top - edge * (joint_d * .95) ; stone = np.where(d > 0, stone, -9)
    return dict(h=stone, d=d, id=I, kind=on(kind).astype(int), kinds=kinds, on=on, q=q, f1=f1, f2=f2, f3=f3, chip=chip, n=n, r=r, joint_d=joint_d, H0=H0)


def dress(t, s, target, joint='#3f3a32', fill=-.62, fill_n=.10, film=.13, polish=.35, salt=0.0, moss=.12, spread=.125, grit=1.0):
    """colours, joint filling and roughness on laid stones -> (colour, height, rough, joint mask)"""
    r = t.rng('dress'); on = s['on']; n = s['n']; big = t.noise('big', 14, 70, 1.0); mid = t.noise('mid', 2, 14, 1.1); fine = t.grain('fine', .08); gr = .7 * t.noise('grit', .3, 1.6, .8) + .5 * t.grain('g', .11)
    fz = fill * s['joint_d'] + fill_n * mid + .05 * gr * grit + .06 * big; soft = ss(-.10, .07, fz - s['h'])                    # 1 = joint filling lies over the stone
    h = np.maximum(s['h'], fz) ; K = s['kinds']; pal = np.stack([C(k[0]) for k in K]); con = np.array([k[2] for k in K], F); glo = np.array([k[3] for k in K], F)
    pal = desat(pal, .72); base = pal[s['kind']] * on(np.exp(r.normal(0, spread, n)))[..., None] * np.stack([on(1 + r.normal(0, .035, n)), np.ones_like(h), on(1 + r.normal(0, .04, n))], -1)
    speck = t.grain('speck', .07); c = con[s['kind']]; g = 1 + c * (.10 * np.clip(speck, -2.5, 2.5) + .05 * s['f2']) + .05 * s['f1']; g = np.where(speck * c > 2.3, g * 1.3, g); base = base * np.clip(g, .4, 2)[..., None]
    rim = (1 - ss(.15, 1.5, s['d'])); crown = ss(-.1, .55, s['h'] + .12 * s['f2'])
    base *= (1 - .34 * rim * (1 - s['chip']))[..., None]; base *= (1 + .20 * polish * crown)[..., None]; base = mix(base, base * 1.45, s['chip'] * .6)
    jc = C(joint) * np.exp(.22 * mid + .16 * gr + .10 * fine)[..., None]; dirt = sat(film * (1 + .8 * mid + .6 * big) * (1 - .55 * crown) + .35 * film * rim); col = mix(base, jc * 1.05, dirt)
    ms = ss(.55, 1.35, t.noise('moss', 3, 30, 1.2) + .35 * gr) * moss * 4; col = mix(col, jc, soft); mw = sat(ms) * sat(soft + .35 * rim); col = mix(col, C('#39401f') * np.exp(.35 * gr)[..., None], mw * .85); h = h + mw * soft * (.12 + .07 * gr)
    if salt:                                                                                                                       # salt bloom: in the joints and as a thin veil on the stones beside them
        sn = t.noise('salt', 1.5, 26, 1.1); veil = sat(ss(.2, 1.7, sn + .15 * gr) * (soft * .8 + (1 - soft) * (.08 + .34 * rim))) * salt; col = mix(col, C('#aeada5') * np.exp(.10 * gr)[..., None], veil * .8)
    else: veil = np.zeros_like(h)
    rough = mix(glo[s['kind']] + .03 * s['f2'] - .10 * polish * crown + .10 * rim, .93 + .03 * gr, sat(soft + dirt * .8)); rough = np.maximum(rough, veil * .92)
    return to_mean(t.even(t.level(col), 4.2, .30), target), h, np.clip(rough, .42, .98), soft


def layer(t, r, target): col, h, ro, j = r; return dict(unit=t.U, col=col, h=h, rough=ro, nrm=t.normal(h), ao=t.ao(h), target=target)


def fan(res=2048):
    """the market: two layers with the same stones, so that they can be blended: A joints of dirt, B joints white with salt"""
    t = T(256, res, 'fan'); s = pave(t, fan_polys(t)); return dict(fan=layer(t, dress(t, s, '#565149'), '#565149'), fan_salt=layer(t, dress(t, s, '#565149', salt=.45, moss=.03, film=.16), '#565149'))


def gutter(res=1024):
    """four rows of small stones along the kerb, laid as a shallow trough. The picture holds five gutters of 25.6 u, each one different; use one band (v = 0 .. 0.2 and so on)"""
    t = T(128, res, 'gutter'); s = pave(t, row_polys(t, 6.4, 7.4, joint=.22, jit=.22), dome=.34, uneven=.10); w = (t.y % 25.6) / 25.6; dish = -1.5 * (1 - (2 * w - 1) ** 2); s['h'] = s['h'] + dish * .0
    col, h, ro, j = dress(t, s, '#565149', joint='#3b352c', fill=-.40, film=.26, moss=.16); low = 1 - (2 * w - 1) ** 2; silt = ss(.35, 1.1, low + .28 * t.noise('silt', 3, 30, 1.2)) * (.35 + .65 * j)
    col = mix(col, C('#3f372b') * np.exp(.2 * t.noise('sg', .3, 3, .8))[..., None], silt * .4); h = h + .05 * silt; ro = mix(ro, .92, silt); return dict(gutter=dict(layer(t, (to_mean(t.even(col), '#565149'), h + dish, ro, j), '#565149'), ao=t.ao(h)))


def kerb(res=1024):
    """dressed kerb stones, 1 m long. The picture holds four rows of 32 u: 12 u top (v from 0), 1.4 u rounded edge, the rest is the face. Rows: grey granite, warm granite, sandstone, worn basalt"""
    t = T(128, res, 'kerb'); r = t.rng('k'); col = np.zeros((res, res, 3), F); h = np.zeros((res, res), F); ro = h.copy(); g, f1, f2, big = t.grain('g', .07), t.noise('a', .5, 3, 1), t.noise('b', 2, 16, 1.2), t.noise('c', 8, 60, 1.2); fc = np.clip(f2, -1.5, 1.5)
    for b, (hx, con) in enumerate((('#77746e', 1), ('#7d756a', 1), ('#7c6554', .5), ('#5a5958', .5))):
        m = (t.y >= 32 * b) & (t.y < 32 * (b + 1)); v = t.y - 32 * b; wd = r.uniform(.72, 1.4, 3); cut = np.sort((r.uniform(0, 128) + np.cumsum(wd / wd.sum() * 128)) % 128); dx = np.min([np.abs((t.x - c + .05 * f2 + 64) % 128 - 64) for c in cut], 0); n = np.sum([t.x > c for c in cut], 0) % len(cut)
        tone = np.exp(r.normal(0, .11, len(cut)))[n]; oy = r.normal(0, .26, len(cut))[n]; pits = ss(1.1, 2.0, f1 + .4 * f2); edge = np.exp(-((v - 12.7) / 1.3) ** 2); nick = ss(.6, 2.0, t.noise('nick', 2.2, 6, 1.4)) * ss(3.2, 0, np.abs(v - 12.5))
        hh = .03 * f1 + .05 * f2 + oy - .10 * pits - .55 * (1 - ss(.10 + .05 * fc, .60 + .22 * fc, dx)) - .25 * nick; tool = np.where(v > 14, .025 * np.sin((t.x * .9 + t.y * .3) * 6.28 / 1.1 + f2), 0); hh = hh + tool
        c = C(hx)[None, None] * tone[..., None] * (1 + con * .11 * g + .07 * f1 + .08 * big)[..., None]; c = c * (1 + .16 * edge + .22 * nick)[..., None]; rub = ss(.3, 1.6, t.noise('rub', .5, 40, 1.0, ax=18)) * np.exp(-((v - 13.5) / 1.6) ** 2); c = mix(c, C('#2c2a27')[None, None], rub * .55); foot = ss(15, 23, v + 2.0 * f2) ; c = mix(c, C('#3c362c')[None, None] * (1 + .15 * f1)[..., None], sat(foot * .75 + .8 * (1 - ss(.10 + .05 * fc, .60 + .22 * fc, dx)) + .45 * ss(.0, 1.6, big + .5 * f2)))
        c = mix(c, C('#40442b')[None, None] * np.exp(.3 * g)[..., None], ss(.5, 2.4, t.noise('m', 1.2, 24, 1.0) + .35 * g) * (.12 + .6 * foot)); col[m] = c[m]; h[m] = hh[m]; ro[m] = (.80 - .16 * edge + .04 * f1 + .1 * foot)[m]
    # tyre rub: dark streaks along the edge
    tar = '#6b665e'; return dict(kerb=dict(unit=128, col=to_mean(col, tar), h=h, rough=np.clip(ro, .4, .97), nrm=t.normal(h), ao=t.ao(h), target=tar))


def sett(res=2048):
    """street sett in rows across the road. B: the same stones where tanks and lorries drive: heads crushed and polished by steel, joints ground full of mud"""
    t = T(256, res, 'sett'); s = pave(t, row_polys(t, 7.1, 10.4, joint=.27, spread=.22), dome=.46, uneven=.17, chipped=.3); a = layer(t, dress(t, s, '#565149', film=.12, moss=.12), '#565149'); q = dict(s); g = t.grain('steel', .08)
    crush = ss(.35, 1.5, t.noise('crush', 1.2, 9, 1.0) + s['on'](s['r'].normal(0, .6, s['n']))); q['h'] = np.where(s['h'] > -5, np.minimum(s['h'], .10 + .10 * s['f1'] * crush + .25 * s['on'](s['H0'])) - .10 * crush * np.abs(s['f2']), s['h'])
    col, h, ro, j = dress(t, q, '#565149', joint='#40382d', fill=-.34, fill_n=.12, film=.20, moss=0, polish=.9); scr = ss(1.2, 2.2, t.noise('scr', .25, 40, .8, ax=16, ang=90)) * ss(-.1, .25, h) * (1 - j); pale = (.45 * crush * (1 - j) * ss(0, 1.2, s['f2'] + g * .4)) + .5 * scr
    col = mix(col, desat(col, .5) * 1.75, sat(pale)); ro = np.clip(ro - .14 * scr + .08 * crush * (1 - j), .42, .97); return dict(sett=a, sett_worn=layer(t, (to_mean(t.even(col), '#565149'), h - .03 * scr, ro, j), '#565149'))


def sett_small(res=1024):
    """alleys and footways: small cubes of 4 u in rows"""
    t = T(128, res, 'small'); s = pave(t, row_polys(t, 4.27, 4.5, joint=.17, jit=.2, spread=.13), dome=.26, bevel=.7, uneven=.09, corner=.28, wob=.07, joint_d=.7); return dict(sett_small=layer(t, dress(t, s, '#565149', moss=.2, film=.16, fill=-.55), '#565149'))


def yard(res=2048):
    """farm yard: round field stones, uneven, worn down into the mud between them"""
    t = T(256, res, 'yard'); r = t.rng('v'); from scipy.spatial import Voronoi; n = 760; ST = 1.65; W_ = np.array([t.U, t.U * ST]); P = r.uniform(0, 1, (n, 2)) * W_
    for _ in range(3):                                                                              # relax the points on the wrapped square: stones of like size, no pattern
        Q = np.concatenate([P + (i * t.U, j * t.U * ST) for i in (0, -1, 1) for j in (0, -1, 1)]); V = Voronoi(Q); C_ = np.array([V.vertices[V.regions[V.point_region[k]]].mean(0) for k in range(n)]); P = np.mod(P + .7 * (C_ - P), W_)
    Q = np.concatenate([P + (i * t.U, j * t.U * ST) for i in (0, -1, 1) for j in (0, -1, 1)]); V = Voronoi(Q); polys = []
    for k in range(n):
        q = V.vertices[V.regions[V.point_region[k]]] / (1, ST); a = np.arctan2(*(q - q.mean(0)).T[::-1]); q = q[np.argsort(a)]; polys.append(q.mean(0) + (q - q.mean(0)) * r.uniform(.70, .93))
    K = [('#524e49', .30, .5, .62), ('#5f5a53', .26, .7, .66), ('#6a6156', .16, .9, .70), ('#61534a', .06, .6, .74), ('#4b4a49', .15, .4, .60), ('#6e685f', .06, 1.1, .70)]; s = pave(t, polys, K, dome=1.0, bevel=2.4, uneven=.24, tilt=.05, facet=.05, corner=.9, wob=.12, joint_d=1.6, chipped=0, missing=.05)
    d_ = dress(t, s, '#565149', spread=.09, joint='#4c4337', fill=-.62, fill_n=.24, film=.12, moss=.34, polish=.6); return dict(yard=layer(t, (to_mean(t.even(d_[0], 3.5, .35), '#565149'),) + d_[1:], '#565149'))


def stone(res=1024):
    """plain dressed stone without joints, for copings, bridge courses and curbs that are cut to size: the kerb's granite, weathered"""
    t = T(128, res, 'stone'); g, f1, f2, big = t.grain('g', .07), t.noise('a', .5, 3, 1), t.noise('b', 2, 16, 1.2), t.noise('c', 8, 60, 1.2); pits = ss(1.1, 2.0, f1 + .4 * f2); h = .03 * f1 + .06 * f2 - .10 * pits; c = C('#77746e') * (1 + .11 * g + .06 * f1 + .06 * big)[..., None]; c = mix(c, C('#4a4438') * np.exp(.1 * f1)[..., None], .5 * ss(.3, 1.8, big + .5 * f2)); c = mix(c, C('#40442b') * np.exp(.3 * g)[..., None], .35 * ss(.6, 2.4, t.noise('m', 1.2, 24, 1.0) + .3 * g))
    return dict(stone=dict(unit=128, col=to_mean(t.even(c), '#6b665e'), h=h, rough=np.clip(.80 + .04 * f1 + .06 * pits, .4, .97), nrm=t.normal(h), ao=t.ao(h), target='#6b665e'))
