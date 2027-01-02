"""g2_setts.py: Grosspflaster, the large granite setts of the town's streets, laid in rows across the street (rows along picture x). Layers sett (sound, damp) and sett_worn (the same stones under tank tracks: heads polished flat, scratched and bruised, joints packed with grit, salt and frozen mud).

A street taken up and relaid many times: 71 rows of about 7.2 u (16 cm), stones 7 to 10 u long, about 4,100 of them, each cut once. Two thirds lie tight and square; the old ones in the hollows and here and there are round and loose.
Four places were relaid by the repair gang: squarer stones of a slightly lighter quarry, tight joints, a rim that has settled. Heights in units: 0 = mean head, joint bed about -.8.
AI-generated for skink52. Rendered in software, not seen in CS2."""
import numpy as np
from gtex import *
from setts import quad_inset

# quarries: colour, share, strength of the crystals, roughness of the head
STREET = [('#4e4e4c', .30, .8, .56), ('#555450', .27, .9, .61), ('#595751', .21, 1.1, .64), ('#5e5b56', .10, 1.2, .66), ('#525250', .08, .7, .60), ('#54524c', .04, .9, .66)]
GANG = [('#5a5955', .60, 1.0, .64), ('#5e5c57', .22, 1.1, .66), ('#565551', .18, .8, .61)]
DEPTH, LENGTH = 7.2, 8.8                                # of a row, of a stone


class Patch:
    """a relaid place: whole stones of whole rows, each row taken up a little further or less far than the next"""
    def __init__(s, r, x, y, a, b): s.x, s.y, s.a, s.b = x + r.uniform(-25, 25), y + r.uniform(-25, 25), a, b; s.w, s.off = r.uniform(.72, 1.12, 99), r.normal(0, 4, 99)
    def has(s, x, y, j, U): dy = abs((y - s.y + U / 2) % U - U / 2) / s.b; return dy < 1 and abs((x - s.x - s.off[j] + U / 2) % U - U / 2) < s.a * s.w[j] * (1 - .45 * dy ** 3)


def lay(t, patches):
    """courses across x in a broken bond: every butt joint keeps clear of those of the two rows below -> (quads joint middle to joint middle, row, middle of each stone, patch or -1)"""
    r, U, K = t.rng('rows'), t.U, 256; n = round(U / DEPTH); w = np.exp(np.clip(r.normal(0, .065, n), -.13, .13)); ys = np.r_[0, np.cumsum(w) / w.sum()] * U
    wave = lambda a, b: (lambda q: q / q.std())(ndi.gaussian_filter(r.standard_normal((n, K)), (a, b), mode='wrap')); line = .30 * wave(5, 14) + .17 * wave(1.2, 6) + .10 * wave(.3, 3); xs = np.arange(K + 1) * U / K
    y = lambda j, x: ys[j % n] + (U if j >= n else 0) + np.interp(np.mod(x, U), xs, np.r_[line[j % n], line[j % n][0]])
    gap = lambda q, S: np.min(np.abs((np.mod(q, U)[:, None] - S[None] + U / 2) % U - U / 2), 1) if len(S) else np.full(len(q), 9.)
    which = lambda x, j: next((k for k, p in enumerate(patches) if p.has(x, ys[j], j, U)), -1); cuts, Q, row, mid, pat = [], [], [], [], []; none = np.array([])
    for j in range(n):
        near = [np.r_[cuts[j - 1] if j else none, cuts[0] if j == n - 1 else none], np.r_[cuts[j - 2] if j > 1 else none, cuts[j - n + 2] if j > n - 3 else none]]; best = None
        for _ in range(6):                              # six tries a row, the one with the best bond stays
            q = [r.uniform(0, LENGTH)]
            while q[-1] - q[0] < U - LENGTH * .5:
                p = which(q[-1] + 4, j) >= 0; c = q[-1] + LENGTH * (.88 if p else 1) * np.exp(np.clip(r.normal(0, .07 if p else .17, 14), -.30, .34)); q.append(c[np.argmax(np.minimum(gap(c, near[0]), 2.6) + .30 * np.minimum(gap(c, near[1]), 1.6) + r.uniform(0, .5, 14))])
            q = np.array(q); q = q[0] + (q - q[0]) * U / (q[-1] - q[0]); s = np.sort(gap(q[:-1], near[0]))[:5].mean() - 2 * abs((q[1:] - q[:-1]).mean() / LENGTH - 1)
            if best is None or s > best[0]: best = (s, q)
        q = best[1]; cuts.append(np.mod(q[:-1], U)); lean = r.normal(0, .17, len(q)); lean[-1] = lean[0]
        for i in range(len(q) - 1):
            a, b, m = q[i], q[i + 1], (q[i] + q[i + 1]) / 2; Q.append([(a - lean[i], y(j, a)), (b - lean[i + 1], y(j, b)), (b + lean[i + 1], y(j + 1, b)), (a + lean[i], y(j + 1, a))]); row.append(j); mid.append((m % U, (ys[j] + ys[j + 1]) / 2)); pat.append(which(m, j))
    return np.array(Q), np.array(row), np.array(mid), np.array(pat)


def sett():
    t = T(512, 2048, 'g2sett'); r = t.rng('stones'); patches = [Patch(r, x, y, a, b) for x, y, a, b in ((120, 100, 38, 20), (390, 190, 24, 34), (200, 330, 30, 27), (430, 440, 43, 24))]; Q, row, mid, pat = lay(t, patches); n = len(Q); new = pat >= 0
    # hollows of many sizes, 40 to 160 u, some drawn out along the street by wheels; depth up to a third of a unit
    hollow = -.15 * ss(.1, 2.0, t.noise('round', 40, 170, 1.7)) - .13 * ss(.3, 2.2, t.noise('wheel', 36, 110, 1.3, ax=2.4, ang=90)) ; hollow -= hollow.mean()
    low = hollow[((t.U - mid[:, 1]) * t.S).astype(int) % t.N, (mid[:, 0] * t.S).astype(int) % t.N]; old = ~new & ((low < np.quantile(low, .17)) | (r.random(n) < .14))
    # ---- outlines: narrow, even joints and square corners; old stones are round and have drifted apart
    joint = np.where(new, .42, np.where(old, .56, .52)) * np.exp(r.normal(0, .10, n)); P = [quad_inset(Q[i] + r.normal(0, .15 if old[i] else .07, (4, 2)), joint[i] / 2 * np.exp(r.normal(0, .18, 4))) for i in range(n)]
    s = t.stones(P, np.where(old, r.uniform(.50, .85, n), r.uniform(.16, .36, n)), np.where(old, .15, .07) * r.uniform(.5, 1.5, n), np.stack([t.noise('wx', 1.5, 7, 1.3), t.noise('wy', 1.5, 7, 1.3)], -1)); I, d, lx, ly = s['id'], s['d'], s['lx'], s['ly']; on = lambda a: np.asarray(a, F)[I]
    f0, f1, f2, f3, big = t.noise('f0', 3, 9, 1.4), t.noise('f1', 1.2, 4, 1.2), t.noise('f2', .55, 1.7, 1.0), t.grain('f3', .16), t.noise('big', 16, 80, 1.0)
    # ---- the heads: a split face of a few flat facets on a low dome, tipped and sunk a little
    sunk = r.normal(0, .10, n) * np.where(new, .5, 1); sunk -= (r.random(n) < .05) * ~new * r.uniform(.20, .50, n); sunk = np.minimum(sunk, .2); tx, ty = r.normal(0, .024, (2, n)) * np.where(new, .6, 1)
    pm = t.blur(on(new) * (I >= 0), 4); base = on(sunk) + hollow + lx * on(tx) + ly * on(ty) - .30 * pm * (1 - pm) * 2
    face = np.full(d.shape, 9, F); flat = r.random(n) < .3                                                              # three in ten have one large flat face
    for k in range(4): a = k * math.pi / 2 + r.uniform(-.6, .6, n) + .5; m = r.uniform(.03, .20, n) * np.where(flat, .35, 1); face = np.minimum(face, on(r.uniform(.12, .40, n)) - lx * on(m * np.cos(a)) - ly * on(m * np.sin(a)))
    dome = .28 - on(np.where(old, .021, .011)) * (lx ** 2 + 1.25 * ly ** 2); head = np.minimum(face, dome + .06) * .75 + dome * .25 + on(r.uniform(.5, 1.4, n)) * (.022 * f0 + .022 * f1 + .026 * f2) + .012 * f3
    # one to three chips on half the stones, most at the corners: a small slanting break with a sharp rim
    chip = np.zeros_like(d); has = r.random(n) < .5; cen = np.array([p.mean(0) for p in P])
    for k in range(3):
        c = r.integers(0, 4, n); f = np.where(r.random(n) < .7, 0, r.uniform(.25, .75, n))[:, None]; A = np.array([p[i] for p, i in zip(P, c)]); B = np.array([p[(i + 1) % 4] for p, i in zip(P, c)]); q = A + (B - A) * f - cen; R = np.where(has & (r.random(n) < (1, .5, .25)[k]), r.uniform(.7, 1.6, n) + np.where(f[:, 0] == 0, .35, 0), -9)
        m = on(R) - np.hypot(lx - on(q[:, 0]), (ly - on(q[:, 1])) * on(r.uniform(.8, 1.5, n))) + .16 * f1; head = np.where(m > 0, np.minimum(head, dome - .07 - .30 * np.minimum(m, 1.2)), head); chip = np.maximum(chip, ss(0, .25, m))
    ang = r.uniform(0, math.pi, n); crack = (1 - ss(.10, .36, np.abs(lx * on(np.cos(ang)) + ly * on(np.sin(ang)) + on(r.normal(0, .8, n)) + .10 * f0 + .07 * f1))) * on(r.random(n) < .035); head = head - .13 * crack
    q = sat(d / on(np.where(old, r.uniform(.35, .7, n), r.uniform(.22, .48, n)))); head = base + head - .9 * (1 - np.sqrt(np.maximum(1 - (1 - q) ** 2, 0)))
    # ---- colour of the stones: small steps from stone to stone, no pale row, no single pale or red one
    pal = STREET + GANG; share = lambda K: np.array([k[1] for k in K]) / sum(k[1] for k in K); kind = np.where(new, len(STREET) + r.choice(len(GANG), n, p=share(GANG)), r.choice(len(STREET), n, p=share(STREET))); con, glo = on(np.array([k[2] for k in pal])[kind]), on(np.array([k[3] for k in pal])[kind])
    cs = np.stack([C(k[0]) for k in pal])[kind] * np.exp(np.clip(r.normal(0, .075, n), -.15, .15))[:, None] * (1 + r.normal(0, .006, n)[:, None] * (1, 0, -1.2)); lm = cs @ (.2126, .7152, .0722); rm = np.bincount(row, lm) / np.bincount(row); cs *= ((lm.mean() / rm[row]) ** .8)[:, None]
    mica, spar = t.noise('mica', .5, 1.2, .2), t.noise('spar', .55, 1.5, .2); stone = on(cs)[..., :] * np.clip(1 + con * (.11 * np.clip(t.grain('cry', .17), -2, 2.2) + .26 * ss(.9, 1.7, spar) - .30 * ss(.9, 1.7, mica)) + .025 * f1, .5, 1.6)[..., None]
    # ---- what lies between them: sand, dirt and grit
    gz, gi, ge, ga = t.pebbles('grit', 90000, .62, .30, z=(-.2, .4), high=.6, where=(d < .02).astype(F)); tone = np.exp(r.normal(0, .18, len(ga))).astype(F); mud, gr = t.noise('mud', 2, 12, 1.1), .7 * t.noise('gr', .5, 1.8, .8) + .5 * f3; g = dict(locals()); return {k: finish(g, k == 'sett_worn') for k in ('sett', 'sett_worn')}


def finish(g, worn):
    """one layer from the laid street"""
    t, r, n, on, base, head, d, hollow, big, mud, gr, gz, f0, f1, f2, f3, chip, crack, lx, ly = [g[k] for k in 't r n on base head d hollow big mud gr gz f0 f1 f2 f3 chip crack lx ly'.split()]; c = g['stone']; h = np.where(d > 0, head, -9); rim = 1 - ss(0, .8, d)
    if worn:                                            # steel tracks along picture y: what stands high is ground flat; the edges they climb and leave are crushed
        cap = base * .8 + .15; h = np.where(h > cap, cap + (h - cap) * .08, h); way = ss(1.7, 3.3, np.abs(ly)); bruise = ss(.55, 1.1, t.noise('bruise', 1.2, 5, 1.2) + 2.0 * way * on(r.random(n) < .6) + on(r.normal(-1.45, .45, n))) * (d > 0)
        scr = ss(1.3, 2.0, t.noise('scr', .55, 2.2, .7, ax=9, ang=88) + .8 * t.noise('scm', 5, 30, .8)) * (d > .2); h = h - bruise * (.07 + .03 * f2) - .035 * scr
    bed = (-.50 if worn else -.74) + .9 * hollow + .06 * mud + .02 * gr; bed = np.maximum(bed, np.where(gz > -5, bed + gz * .8, -9)); H = np.maximum(h, bed); fill = ss(-.05, .05, bed - h); bare = 1 - fill; peb = ss(0, .1, gz) * fill
    crown = ss(-.24, .05, h - base) if worn else ss(-.10, .34, h - base); c = c * (1 - .22 * rim + .10 * crown - .30 * crack)[..., None]; c = mix(c, desat(c, .7) * 1.28, .8 * chip * bare)
    relief = 1.3 * np.clip(H - t.blur(H, .6), -.12, .10) - .7 * np.clip(t.blur(H, 1.8) - H, 0, .3); c = c * (1 + relief * bare)[..., None]
    soil = C('#4c4a44' if worn else '#322f28') * np.exp(.16 * mud + .13 * gr)[..., None]; dirt = sat((.06 + .05 * mud + .04 * big) * (1.3 - crown) + .25 * rim); ro = g['glo'] + .05 * f2 - .06 * crown + .08 * rim + .06 * chip
    if worn:
        c = mix(c, desat(c, .75) * .78, crown * (1 - bruise)); c = mix(c, desat(c, .5) * (2.05 + .32 * np.clip(gr, -1.5, 1.5))[..., None], .75 * bruise * bare); c = mix(c, desat(c, .5) * 1.75, .7 * scr * bare); ro = mix(ro, .40 + .025 * f2, crown); ro = ro + .20 * bruise + .10 * scr
    c = mix(c, soil, dirt); grit = mix(soil, C('#5f5d57') * (g['tone'][np.maximum(g['gi'], 0)] * (1 - .35 * g['ge'] ** 2))[..., None], .5 * peb)
    if not worn: grit = mix(grit, C('#3b3c25') * np.exp(.3 * gr)[..., None], .45 * ss(.8, 1.6, t.noise('moss', 4, 26, 1.1) + .3 * gr))
    c = mix(c, grit, fill); c = c * (1 - (.12 if worn else .30) * np.exp(-((bed - h) / .09) ** 2) * (d < .7))[..., None]; ro = mix(ro, .92 + .03 * gr, sat(fill + .7 * dirt))
    if worn:                                            # salt and stone dust: thin, grainy, along the joints, fading out over the edges
        salt = np.maximum(1 - ss(-.05, .50, d), .7 * (1 - crown)) * sat(.50 + .20 * t.noise('salt', 3, 30, 1.0) + .26 * gr) + .05 * sat(gr); c = mix(c, C('#908f8b'), .72 * salt); ro = np.maximum(ro, .8 * sat(1.5 * salt))
    c = t.even(t.level(c), 9, .20); c = c * (1 + .08 * on(g['new']) * (d > -.4))[..., None]; return dict(unit=512, col=c, h=H, rough=np.clip(ro, .30, .97).astype(F), nrm=t.normal(H, 1.4), ao=t.ao(H, k=1.0))
