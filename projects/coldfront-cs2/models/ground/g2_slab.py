"""g2_slab.py: a yard or track of concrete slabs of 300 u, two layers on the same slabs. One picture is 2 x 2 slabs (600 u), joints at 0, 300 and 600 u, so that the picture's edge runs in the middle of a joint.
  slab        whole: broom finish across, rounded edges, joints poured with tar, corner cracks, spalls along the joints, each slab with its own tone and its own level
  slab_worn   the same slabs after twenty years of tanks: corners broken out, cracks full of mud, tar torn out of the joints, gravel showing along joints and in wheel paths, oil, tyre rubber
AI-generated for skink52. Rendered in software, not seen in CS2."""
import math
import numpy as np
from gtex import *
from g2_asphalt import aggregate, dist, grow

SL = 300.0
# corner cracks: slab, reach along x and y, which corner (bits). The first four are in both layers, the others only in the worn one; BROKEN have lost the corner
CUT = ((0, (38, 29, 0)), (1, (26, 44, 3)), (2, (52, 41, 1)), (3, (31, 35, 2))); CUT_WORN = ((0, (34, 52, 3)), (1, (60, 38, 2)), (2, (30, 27, 2)), (3, (46, 33, 1))); BROKEN = (CUT[1], CUT_WORN[2])
ACROSS = (((0, 404), (300, 466)), ((452, 0), (397, 300)))                               # two slabs are cracked from side to side
# tyre rubber: middle x, y, radius of the bow, length, heading in degrees, strength. Always two tracks, 60 u apart
RUBBER = ((150, 205, 420, 290, 25, .9), (420, 455, 300, 230, 118, .7), (505, 120, 560, 300, 160, .8), (215, 520, 260, 190, 75, .55))


def corner(k, s):
    """-> where the crack at a corner of slab k starts and ends, on the joints"""
    x, y = SL * (k % 2), SL * (k // 2); return (x + s[0] * (1 if s[2] & 1 else -1), y), (x, y + s[1] * (1 if s[2] & 2 else -1))


def inside(t, L, rag):
    """1 on the broken-off side of corner cracks: the triangle between the crack and the joints' crossing"""
    o = np.zeros((t.N, t.N), F)
    for k, s in L: x, y = SL * (k % 2), SL * (k // 2); a, c = ((t.x - x + 300) % 600 - 300) * (1 if s[2] & 1 else -1) / s[0], ((t.y - y + 300) % 600 - 300) * (1 if s[2] & 2 else -1) / s[1]; o = np.maximum(o, ((a > 0) & (c > 0)) * (1 - ss(.97, 1.03, a + c + rag)))
    return o


def rubber(t, soft):
    """tracks of turning wheels: pairs of long bows, 8 to 12 u wide, soft at the sides and fading at both ends"""
    o = np.zeros((t.N, t.N), F)
    for i, (mx, my, R, ln, an, s) in enumerate(RUBBER):
        a = math.radians(an); dx, dy = (t.x - mx + 300) % 600 - 300, (t.y - my + 300) % 600 - 300; u, v = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a) + R; rr = np.hypot(u, v); al = np.arctan2(u, v) * R
        for side in (-30, 30): w = 5 + .6 * (i % 2); o = np.maximum(o, s * (1 if side > 0 else .6 + .4 * (i % 2)) * (1 - ss(w - 2.6, w + 1.4, np.abs(rr - R - side) + .5 * soft)) * (1 - ss(.45, 1, np.abs(al + side * .5) / ln * 2)) * (v > 0))
    return o


def slab():
    t = T(600, 2048, 'slab_a'); g, g2 = t.grain('g', .1), t.grain('g2', .35); m1, m2, m3, big = t.noise('m1', 1.2, 7, 1), t.noise('m2', 5, 32, 1.1), t.noise('m3', 18, 90, 1.2), t.noise('big', 60, 200, 1); out = {}
    lx, ly = t.x % SL, t.y % SL; ex, ey = np.minimum(lx, SL - lx), np.minimum(ly, SL - ly); e = np.minimum(ex, ey); no = (t.x // SL).astype(int) + 2 * (t.y // SL).astype(int); tone = np.array([-.024, .014, .026, -.016], F)[no]; lev = np.array([.10, -.14, .03, -.02], F)[no] + np.array([.05, -.07, .08, -.04], F)[no] * (lx / 150 - 1) + np.array([-.06, .04, .05, .07], F)[no] * (ly / 150 - 1)
    lt = t.blur(lev, 1.1)                                                                # the tar takes up the step between two slabs
    s1, s2, s3 = (t.noise('br%d' % i, .7, 30, .5, ax=22, ang=an) for i, an in ((1, 88), (2, 93), (3, 90))); broom = np.where(no == 0, s1, np.where(no == 3, s2, s3)) * (.65 + .3 * ss(-1, 1, m3)) * ss(.5, 4, e)
    H, SC, _ = aggregate(t, 'agg', ((2.1, .30), (1.3, .5), (.8, .7)), high=.5); SC = SC * 1.34 * np.array([1.03, 1.0, .95], F); sand = C('#8b877d') * np.exp(.07 * g + .05 * m1)[..., None]; skin = C('#98958d') * np.exp(.030 * g + .035 * m1 + .045 * m2 + .008 * m3)[..., None]
    hw = 1.0 + .09 * m1 + .12 * m2                                                      # half the width of the joint
    C1, C2 = ([t.crack('%s%d' % (n, i), *corner(k, s), rough=.07) for i, (k, s) in enumerate(q)] for n, q in (('c', CUT), ('d', CUT_WORN))); run = [t.crack('q%d' % i, *q, rough=.055, n=7) for i, q in enumerate(ACROSS)]
    joint = [np.linspace(a, b, 601) for a, b in (((0., 0.), (600., 0.)), ((0., 0.), (0., 600.)), ((300., 0.), (300., 600.)), ((0., 300.), (600., 300.)))]; net = grow(t, 'net', 98, far=1e3, wander=.12, step=1.5, straight=.8, old=joint + [np.array(q) for q in run + C1 + C2], look=24, shortest=12, tries=3000)
    d1, dr, d2 = dist(t, C1), dist(t, run), dist(t, C2 + net); near = np.exp(-np.maximum(e - hw, 0) / 4.0); knee = np.exp(-np.hypot(ex, ey) / 16); pores = ss(2.3, 3.1, g2 + .25 * m1); whole = ss(-.35, .25, t.noise('whole', 12, 70, 1)); wheel = rubber(t, m1)
    for nm in ('slab', 'slab_worn'):
        old = nm == 'slab_worn'; dc = np.minimum(np.minimum(d1, dr), d2) if old else np.minimum(d1, dr + .9 * (1 - whole))
        # where the skin is gone: thin islands; spalls: pits with a sharp edge, at joints, corners and cracks, hardly any in the middle of a slab
        bare = ss(1.15, 1.5, .25 * m3 + .55 * m2 + .35 * m1 + .08 * broom + (1.15 * np.exp(-e / 15) + .60 * wheel + .45 * np.exp(-dc / 6) + .10 if old else .45 * near))
        sp = ss(1.60, 1.76, .75 * m2 + .42 * m1 + .25 * m3 + (1.35 if old else 1.05) * near + .8 * knee + (.95 * np.exp(-dc / 2.2) if old else .7 * np.exp(-dc / 1.5)) - .55)
        ex_ = np.maximum(bare * .8, sp); top = ss(-.02, .10, H - .05 + .05 * m1) * ex_
        h = .22 * big + .17 * m3 + .10 * m2 + lev + (.055 * broom + .02 * m1) * (1 - ex_) + (H * .6 - .08) * ex_ - .62 * sp * (1 - .35 * top) - .10 * pores * (1 - ex_) + .010 * g
        c = skin * np.exp(.045 * broom * (1 - ex_))[..., None]; c = mix(c, mix(sand, SC * (1 + .05 * g)[..., None], top), ex_); c = mix(c, c * np.array([.84, .82, .78], F), sp * (1 - .5 * top)); c *= (1 - .35 * pores * (1 - ex_))[..., None]; ro = .80 + .04 * ex_ + .02 * m1
        # damp and dirt creep out of joints and cracks; pale salt dries further off
        damp = sat(.55 * np.exp(-np.maximum(e - hw, 0) / (3.5 + 3 * sat(m2 + .5))) + .30 * np.exp(-dc / 1.6) + .16 * ss(.2, 1.8, .6 * m2 + .5 * m3)); c = mix(c, c * np.array([.60, .585, .55], F), damp); ro -= .06 * damp; salt = ss(.9, 2.0, m2 * .7 + .5 * m1 - .3 * m3 + .6 * np.exp(-((e - 9) / 5) ** 2)); c = mix(c, C('#b3b0aa') * np.ones_like(c), salt * .30 * (1 - top * .4))
        arris = (1 - ss(0, 1.5, e - hw)) ** 2; h -= .55 * arris; c *= np.exp(.07 * ss(0, 1.5, e - hw) * (1 - ss(1.5, 3.2, e - hw)))[..., None]
        if old:                                                                         # broken corners: down to gravel, mud and bits of the slab
            lo = inside(t, BROKEN, .06 * m2 + .025 * m1) * ss(hw - .2, hw + .4, e); Hb, Sb, _ = aggregate(t, 'bed', ((4.2, .6), (2.6, .9), (1.5, .8)), high=.62); mudc = C('#58524a') * np.exp(.10 * g + .10 * m1 + .08 * m2)[..., None]; gr = ss(.0, .2, Hb - .08); lc = mix(mudc, Sb * np.array([1.03, 1.0, .95], F), gr)
            Hc, Ic = t.chips('bits', 2600, 10, spread=.4, z=(-.9, .0), tilt=.2); on = Hc > Hb * .9 + .4; bc = mix(skin * np.exp(t.rng('bt').normal(-.12, .09, 2600)[np.maximum(Ic, 0)]).astype(F)[..., None], mudc, .45 * ss(-.4, 1.2, m2 + .6 * m1)); lc = np.where(on[..., None], bc, lc)
            hb = -1.6 + .25 * m3 + .15 * m2 + np.where(on, np.minimum(Hc * .45, 1.3), Hb * .9); h = mix(h, hb, lo); c = mix(c, lc, lo); ro = mix(ro, .9 - .05 * gr, lo)
        # cracks; the two long ones are hairlines with breaks in the good layer
        w1 = (.34 + .34 * ss(-.5, 1.5, m3) if old else .32 - .13 * (dr < d1)) + .12 * m2 + .08 * m1; ck = (1 - ss(np.maximum(w1 - .28, .0), np.maximum(w1 + .28, .3), dc)) * (1 - .9 * lo if old else 1); edge = np.exp(-np.maximum(dc - w1, 0) / .9); h -= .55 * ck + .18 * edge * (1 - ck); c = mix(c, C('#2c2924') * np.exp(.1 * g)[..., None], ck * (.8 if old else .78)); ro = mix(ro, .93, ck); jn = 1 - ss(hw - .20, hw + .20, e)
        # joints, and what is left of the tar on the long cracks: tar, sunk in the middle, run over the edge here and there; torn out over 30 to 120 u
        runs = .55 * ss(1.1, 1.9, m2 + .35 * m1); tar = 1 - ss(-.2, .2, e - hw - runs); seal = np.zeros_like(e); gone = np.zeros_like(e)
        if old: gone = ss(-.05, .10, t.noise('gone', 45, 190, .8) - .35 + .10 * m2 + .07 * m1) * tar; seal = (1 - ss(-.2, .2, dr - (.80 + .13 * m2 + .08 * m1))) * ss(.1, .3, t.noise('left', 25, 110, 1) + .08 * m1) * (1 - lo)
        q = sat(e / np.maximum(hw, .3)); dust = ss(.4, 2.1, m2 + .5 * g2 + .4 * m1); tc = mix(C('#171614') * np.exp(.09 * g)[..., None], C('#45423c') * np.ones_like(c), dust * .5); T_ = np.maximum(tar * (1 - gone), seal); ht = np.where(tar >= seal, lt + .18 * big + .12 * m3 - .42 + .34 * q ** 2 + .05 * m2, t.blur(h, .9) + .12)
        h = h * (1 - T_) + ht * T_; c = mix(c, tc, T_); ro = mix(ro, .33 + .28 * dust + .02 * m1, T_)
        if old:
            mk = np.maximum(gone, ck * ss(-.3, .8, m2 + .4 * m1) * .9); hm = np.where(gone > ck, lt - .75 + .14 * m2 + .08 * m1 + .2 * ss(.8, 2, g2), h + .30); md = mix(C('#433f37') * np.exp(.10 * g + .10 * m1)[..., None], C('#6a655b') * np.ones_like(c), ss(1.0, 1.8, g2) * .7); c = mix(c, md, mk); h = mix(h, hm, mk); ro = mix(ro, .88, mk)
            smear = ss(.5, 2.0, .35 * m3 + .6 * m2 + .35 * m1 + .8 * np.exp(-np.maximum(e - hw, 0) / 12) + .5 * lo) * (1 - T_); c = mix(c, C('#5b564c') * np.exp(.08 * g + .05 * m1)[..., None], smear * .34 * (1 - .45 * top))
            rub = wheel * (.25 + .75 * ss(-1.0, 1.1, t.noise('rub', 12, 90, 1)) + .12 * m2 + .14 * broom) * (1 - lo) * (1 - .6 * jn) * (1 - .6 * sp); c = mix(c, C('#383633') * np.ones_like(c), sat(rub) * .36); ro -= .05 * sat(rub)
            D, I, E, a = t.pebbles('oil', 230, 5.5, spread=.55, aspect=(.7, 1), sq=(1.9, 2.2), where=ss(-.2, .8, t.noise('oilw', 30, 120, 1))); oil = np.where(I >= 0, (1 - ss(.55, 1.0, E + .14 * m1 + .08 * m2)) * t.rng('ol').uniform(.2, .7, len(a)).astype(F)[I], 0); oil = t.blur(oil, .35) * (1 - lo); c = mix(c, c * .36 * np.array([1.0, .97, .92], F), oil); ro -= .24 * oil
        c = t.level(t.even(c.astype(F), 10, .6 if not old else .5), .18 if not old else .09, .3) * np.exp(tone * (.85 if not old else .45))[..., None]; ao = t.ao(h, (.6, 1.8, 5), .8) * (1 - .35 * ck * (1 - T_)); out[nm] = dict(unit=t.U, col=c.astype(F), nrm=t.normal(h, 1.15), rough=sat(ro).astype(F), h=h.astype(F), ao=sat(ao).astype(F))
        print('   %s: gravel showing %.0f %%' % (nm, 100 * ex_.mean()))
    return out
