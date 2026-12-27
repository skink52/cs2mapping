"""cf_bike_w: the West German army's light machine of the 1970s and 80s: 125 cc single, tubular cradle frame with one down tube, bench for two, crash bars, canvas side bags,
low black exhaust swept up at the end, open springs. Fictional: no maker's name, invented number. Body space, inches. AI-generated (Claude) for skink52."""
import numpy as np
import bikekit as B, bikemat as BM
from bikekit import K, R, S, V3, rect, rounded, oval
NAME, SIDE = 'cf_bike_w', 'w'; g = B.Frame(25.5, 12.2, 27.0, 1.2, -4.0); HUB = 3.25
ZY0, ZY1 = 20.3, 29.2; LAMP = V3(20.2, 0, 35.4); PLUG = V3(6.0, 0, 27.0)
EXH0, EXH1 = V3(-6, -6.25, 8.0), V3(-35.5, -6.7, 11.4); PLATE = (3.6, 22.4, 7.2, 5.6, ['Y-418', '207'])
BM.PORT['w'] = (5.6, -1.2, 19.4); BM.PLATE['w'] = PLATE[:4] + (BM.plate_img(PLATE[4]),); LEAN = 12.0


def wheel(k): B.wheel(k, g.r, HUB, tw=1.68, ribs=2)


def engine(k):
    with k.use(oil=0.5, snow=0.25), k.tag('engine'):
        case = [(-6.5, 8.6), (5, 7.95), (8, 9.5), (8.3, 13), (5.8, 16.4), (-2, 16.8), (-6.2, 15.2)]; k.ext(case, -3.2, 3.2, 'alloy', 'y', bev=0.3, corner=1.0, seg=2, upto=2)
        c = [(4.3 + 3.35 * np.cos(a), 12.2 + 3.35 * np.sin(a)) for a in np.arange(12) * np.pi / 6]
        with k.printed([(4.3 + 2.8 * np.cos(a), 4.95, 12.2 + 2.8 * np.sin(a)) for a in (0.6, 2.7, 4.8)], 0.24): k.cover(c, 3.0, 4.95, 'alloy', bev=0.7, corner=0.3, upto=1)
        gb = [(-6.2, 9.1), (1.2, 8.6), (1.2, 15.2), (-5.7, 15.0)]
        with k.printed([(-5.4, 4.3, 9.9), (0.2, 4.3, 9.5), (-4.9, 4.3, 14.2), (0.2, 4.3, 14.4)], 0.24): k.cover(gb, 3.0, 4.3, 'alloy', bev=0.5, corner=1.2, upto=1)
        cl = [(-5.8, 8.9), (6.6, 8.35), (7.8, 10.6), (7.4, 13.9), (4, 15.7), (-4.2, 15.3)]
        with k.printed([(x, -5.0, z) for x, z in ((-4.9, 9.8), (0.5, 9.4), (6.0, 9.4), (6.8, 12.6), (3.6, 14.8), (-3.6, 14.4))], 0.24): k.cover(cl, 3.0, 5.0, 'alloy', bev=0.65, corner=1.4, side=-1, upto=2)
        k.turn([(-5.0, 0.95), (-5.35, 0.9), (-5.45, 0.7), (-5.45, 0)][::-1], 'alloy', 12, axis='y', c=(-1.2, 0, 12.2), upto=0)          # clutch adjuster cap
        top = B.fins(k, (3.2, 0, 16.6), 12, [(3.0, 2.85)] * 7 + [(3.45, 3.3)] * 5, 0.84, 2.45)
        n = R('y', 12) @ V3(0, 0, 1)
        with k.at(top): k.rod((0, 0, -0.2), n * 1.5, 0.42, 'rubber', n=8, upto=0, bev=0.12)
        k.cable([top + n * 1.3, top + n * 1.9 + V3(-1.6, 0.8, 0), V3(0.5, 2.4, 27.4), V3(-5, 2.6, 26.6)], 0.15)
        for y in S: k.rod((3.4, y * 2.4, 16.3), (4.0, y * 2.4, 17.3), 0.34, 'steel', n=6, upto=0)
    with k.use(oil=0.35), k.tag('carburettor'):
        k.turn([(-7.4, 0), (-7.4, 1.35), (-5.2, 1.15), (-5.0, 0.95), (-1.0, 0.95), (-0.9, 1.25), (-0.4, 1.25), (0.4, 0.9), (0.4, 0)], 'rubber', 12, c=(0, 0, 21.2), upto=1)
        k.turn([(19.0, 0), (19.0, 0.85), (19.25, 1.05), (20.4, 1.05), (20.6, 0.8), (23.2, 0.8), (23.3, 0.92), (23.8, 0.9), (24.0, 0.5), (24.0, 0)], 'alloy', 12, axis='z', c=(-3.0, 0, 0), upto=1); k.box(-4.2, -1.15, 20.3, -1.7, 1.15, 22.2, 'alloy', bev=0.25, upto=0)
        k.cable([(-3.0, 0, 23.9), (-2.6, 0.2, 26), (3, 1.2, 28.4), (12, 1.5, 30)]); k.cable([(-3.4, 0.9, 19.8), (-3.8, 2.8, 21.5), (-3.2, 3.2, 26), (-3.0, 3.0, 29.2)], 0.17, 'rubber')


def frame(k):
    with k.tag('frame'), k.use(wear=1.2):
        with k.at(g.front, g.RF):
            k.turn([(ZY0 + 1.05, 0), (ZY0 + 1.05, 1.45), (ZY0 + 1.9, 1.45), (ZY0 + 2.1, 1.22), (ZY1 - 1.0, 1.22), (ZY1 - 0.8, 1.42), (ZY1 - 0.05, 1.42), (ZY1 - 0.05, 0)], 'paint', 14, axis='z', c=(-g.off, 0, 0), upto=2)
        k.pipe([(12.2, 0, 35.4), (2, 0, 32.6), (-8.5, 0, 29.2)], 0.85, 'paint', n=12, steps=2, upto=1); k.pipe([(14.6, 0, 30.6), (11.6, 0, 23), (9.1, 0, 15.6)], 0.8, 'paint', n=12, steps=2, upto=2)
        k.ext([(13.4, 33.2), (10.0, 32.6), (12.6, 27.6), (13.8, 29.2)], -0.12, 0.12, 'paint', 'y', bev=0, upto=0)          # gusset
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('frame'):
                k.pipe([(9.3, 0.2, 16.6), (8.9, 1.9, 11.4), (6.2, 2.9, 7.4), (-5.5, 3.0, 7.4), (-9.0, 3.5, 11.0), (-9.3, 3.4, 20), (-8.6, 2.2, 28.9)], 0.58, 'paint', n=8, steps=3, upto=2)
                k.pipe([(-7.6, 1.0, 29.4), (-12, 3.9, 28.7), (-24, 4.2, 28.6), (-36, 4.2, 29.0)], 0.52, 'paint', n=8, steps=3, upto=1); k.pipe([(-9.2, 3.5, 17), (-18.2, 4.2, 28.3)], 0.45, 'paint', n=7, steps=1, upto=0)
                k.pipe([(-8.8, 3.9, 11.6), (-14, 3.9, 11.7), (-25.0, 3.9, 12.2)], 0.72, 'black', n=10, steps=1, upto=2); k.box(-28.0, 3.55, 11.45, -24.3, 4.25, 12.95, 'black', bev=0.15, upto=1); k.rod((-27.9, 3.9, 12.2), (-29.2, 3.9, 12.2), 0.2, 'steel', n=6, upto=0)
                k.rod((-8.9, 4.3, 11.4), (-8.9, 4.8, 11.4), 0.62, 'steel', n=6, upto=0, bev=0.1); k.pipe([(-9.2, 3.6, 13.4), (-11.4, 4.6, 12.6), (-13.5, 4.9, 11.5)], 0.42, 'black', n=8, steps=2, upto=1)
                k.pipe([(11.8, 0.3, 23.6), (11.2, 4.6, 23.0), (10.0, 9.2, 18.4), (9.2, 9.0, 12.2), (6.6, 2.8, 7.7)], 0.48, 'black', n=8, steps=3, upto=1)          # crash bar
            B.shock(k, (-23.2, s * 4.75, 13.9), (-17.4, s * 4.75, 27.4)) if s > 0 else None
        with k.mirror(): B.shock(k, (-23.2, 4.75, 13.9), (-17.4, 4.75, 27.4))
        k.rod((-25.5, -4.9, 12.2), (-25.5, 4.9, 12.2), 0.36, 'steel', n=8, upto=0)
        for s in S: k.rod((-25.5, s * 4.25, 12.2), (-25.5, s * 4.75, 12.2), 0.6, 'steel', n=6, upto=0, bev=0.1); k.rod((-17.4, s * 4.0, 27.4), (-17.4, s * 5.9, 27.4), 0.34, 'steel', n=6, upto=0); k.box(-18.4, s * 3.8, 26.9, -16.4, s * 4.2, 28.6, 'paint', bev=0.1, upto=0)
        k.rod((-9.0, -4.4, 11.4), (-9.0, 4.4, 11.4), 0.8, 'black', n=10, upto=1)
        k.pipe([(-36, 4.2, 29.0), (-37.2, 2.6, 29.1), (-37.2, -2.6, 29.1), (-36, -4.2, 29.0)], 0.52, 'paint', n=8, steps=2, upto=1)


def drive(k):
    """chain, sprockets, guard, rear brake"""
    y, a, b = 2.95, V3(-7.4, 0, 12.4), V3(-25.5, 0, 12.2)
    with k.tag('drive'):
        k.turn([(2.0, 1.7), (2.55, 1.7), (2.82, 2.4), (2.82, 3.35), (3.06, 3.35), (3.06, 1.0), (3.06, 0)], 'steel', 26, axis='y', c=(-25.5, 0, 12.2), upto=1, sa=35); k.rod((-7.4, 2.8, 12.4), (-7.4, 3.1, 12.4), 1.4, 'steel', n=12, upto=0)
        P = [(a[0] + 1.42 * np.cos(q), y, a[2] + 1.42 * np.sin(q)) for q in np.radians((-90, -30, 30, 90))] + [(-16.4, y, 14.65)] + [(b[0] + 3.42 * np.cos(q), y, b[2] + 3.42 * np.sin(q)) for q in np.radians((95, 140, 180, 220, 265))] + [(-16.4, y, 9.65)]
        k.pipe(P + P[:1], 1, 'chain', steps=1, caps=False, sec=rect(-0.24, -0.16, 0.24, 0.16), up=(0, 1, 0), upto=1)
        k.ext([(-9.8, 14.9), (-23, 17.4), (-27.4, 17.3), (-29.4, 15.6), (-29.6, 14.6), (-27.2, 16.5), (-23, 16.6), (-9.8, 14.2)], 2.15, 3.6, 'paint', 'y', bev=0.12, upto=1)
        k.box(-23.8, 3.5, 12.8, -23.0, 3.75, 16.8, 'black', bev=0.05, upto=0)
    e = B.brake_plate(k, (-25.5, 0, 12.2), HUB, -1, lever=265)
    with k.tag('drive'):
        k.rod((-1.0, -4.9, 8.6), e + V3(0, 0.0, 0), 0.16, 'steel', n=5, upto=0); k.pipe([(-25.0, -3.0, 9.6), (-16, -3.6, 10.7), (-10, -3.7, 10.9)], 1, 'black', steps=1, sec=rect(-0.3, -0.1, 0.3, 0.1), up=(0, 1, 0), upto=0)


def controls(k):
    for s in S: B.peg(k, g.peg1 * (1, s, 1), 5.2, 11.0); B.peg(k, g.peg2 * (1, s, 1), 5.6, 11.2, 0.66)
    with k.tag('controls'):
        k.rod((-4.6, -4.9, 13.3), (-4.6, -6.7, 13.3), 0.55, 'steel', n=10, upto=0, bev=0.1); k.pipe([(-4.6, -6.3, 13.3), (-6.6, -6.6, 17), (-7.9, -7.1, 21.0)], 1, 'chrome', steps=3, sec=rounded(rect(-0.42, -0.26, 0.42, 0.26), .15, 1), up=(0, 1, 0), upto=1)
        k.turn([(-10.2, 0), (-10.2, 0.62), (-7.0, 0.55), (-6.9, 0.3), (-6.6, 0.3), (-6.6, 0)], 'grip', 9, axis='y', c=(-7.9, 0, 21.0), upto=1)
        k.rod((-0.6, 4.2, 9.6), (-0.6, 5.7, 9.6), 0.4, 'steel', n=8, upto=0); k.pipe([(-0.6, 5.5, 9.6), (4, 5.6, 8.9), (8.4, 5.8, 10.0)], 0.28, 'chrome', n=6, steps=2, upto=0); k.turn([(5.4, 0), (5.4, 0.45), (8.1, 0.45), (8.1, 0)], 'grip', 8, axis='y', c=(8.4, 0, 10.0), upto=0)
        k.pipe([(-1.0, -5.2, 8.8), (3.2, -5.5, 9.45), (6.6, -7.4, 9.9), (9.0, -8.2, 11.2)], 0.32, 'chrome', n=6, steps=3, upto=0); k.box(7.9, -9.5, 11.0, 10.1, -7.2, 11.5, 'grip', bev=0.12, upto=0)


def exhaust(k):
    with k.tag('exhaust'):
        with k.use(oil=0.3): k.turn([(0, 0), (0, 1.15), (0.9, 1.15), (0.9, 0)], 'alloy', 10, axis='x', c=(5.9, -1.2, 19.6), upto=0)
        k.pipe([(5.4, -1.2, 19.6), (7.9, -2.0, 19.2), (9.0, -3.7, 16.4), (8.2, -5.3, 11.8), (5.0, -6.0, 8.6), (0, -6.2, 7.75), (-7, -6.26, 8.1)], 0.74, 'exhaust', n=12, steps=4, upto=2)
        L = np.linalg.norm(EXH1 - EXH0)
        with k.at(EXH0, K.geo.look_frame(EXH1 - EXH0)), k.use(can=1.0):
            k.turn([(0, 0), (0, 0.9), (0.6, 0.95), (4.5, 1.72), (5.0, 1.80), (22.0, 1.80), (22.4, 1.68), (25.6, 1.1), (L - 0.3, 0.82), (L, 0.80), (L, 0.62), (L - 1.6, 0.60)], 'exhaust', 16, upto=2)
            k.turn([(L - 1.5, 0.61), (L - 1.5, 0)], 'void', 8, upto=1)
        for x, z in ((-10.5, 9.9), (-27.5, 11.9)): k.box(x - 0.5, -6.0, z, x + 0.5, -3.9 if x < -20 else -3.4, z + 0.5, 'black', bev=0.1, upto=0)
        with k.at(EXH0 + (EXH1 - EXH0) * 0.42, K.geo.look_frame(EXH1 - EXH0)): k.pipe([(-5.4, -1.7 * .75, 1.7 * .75), (5.4, -1.7 * .75, 1.7 * .75)], 1, 'steel', steps=1, sec=rounded(rect(-1.15, -0.32, 1.15, 0.30), 0.25, 1), up=(0, -.7, .7), upto=1)          # heat shield


def coach(k):
    """tank, side covers, seat, mudguard, rack, lamps, bags"""
    with k.tag('tank'), k.use(snow=0.2, wear=1.3, scuff=0.35):
        T = [(10.9, 1.5, 35.8, 32.8), (10.2, 2.9, 36.7, 31.6), (8.4, 4.1, 37.4, 30.4), (5.4, 5.1, 38.0, 29.3), (1.0, 5.5, 38.0, 28.9), (-3.0, 5.2, 37.0, 28.9), (-6.0, 4.4, 35.2, 29.2), (-7.4, 3.2, 33.7, 29.8)]
        k.loft([oval(zb + (zt - zb) * 0.40, w, zt, zb, 2.9, 24, x) for x, w, zt, zb in T], 'paint', rows=(2, 3)); k.turn([(37.7, 0), (37.7, 1.5), (38.35, 1.55), (38.8, 1.35), (38.95, 0)], 'chrome', 14, axis='z', c=(3.2, 0, 0), upto=1)
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('knee'): k.loft([np.column_stack([x, y0 + np.zeros(16), z]) for x, z, y0 in [(-0.6 + 3.6 * f * np.cos(a), 32.9 + 2.2 * f * np.sin(a), y) for f, y in ((1, 4.9), (1, 5.62), (0.86, 5.8)) for a in [np.arange(16) * np.pi / 8]]], 'rubber', upto=1, rows=(1, 2))
        k.turn([(27.6, 0), (27.6, 0.35), (28.3, 0.55), (29.2, 0.5), (29.2, 0)], 'alloy', 8, axis='z', c=(-3.0, 3.0, 0), upto=0)          # fuel tap
    with k.tag('covers'), k.use(snow=0.3):
        k.box(-13.0, -3.3, 16.2, -7.0, 3.3, 27.6, 'black', bev=0.3, upto=2)
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('cover%d' % s), k.printed([(-8.4, 4.75, 25.6), (-14.4, 4.75, 25.6), (-10.6, 4.75, 18.8)], 0.32): k.cover([(-6.4, 27.8), (-16.4, 27.4), (-13.6, 17.6), (-8.4, 17.2)], 3.2, 4.75, 'paint', bev=0.45, corner=1.4, upto=2)
    with k.use(snow=0): B.saddle(k, [(-5.2, 3.2, 33.0, 30.0), (-8, 4.4, 31.9, 29.3), (-12, 5.0, 31.5, 29.1), (-17, 5.05, 31.75, 29.1), (-20, 5.0, 32.7, 29.1), (-26, 4.9, 33.0, 29.2), (-31, 4.7, 33.1, 29.4), (-34.4, 4.1, 33.0, 29.9)])
    with k.tag('strap'): k.pipe([(-18.6, -5.12, 29.6), (-18.6, -5.22, 31.2), (-18.6, -4.3, 32.35), (-18.6, 0, 32.55), (-18.6, 4.3, 32.35), (-18.6, 5.22, 31.2), (-18.6, 5.12, 29.6)], 1, 'strap', steps=2, sec=rect(-0.5, -0.09, 0.5, 0.09), up=(1, 0, 0), upto=0)
    with k.tag('mudguard'), k.use(snow=0.85, wear=1.2):
        k.crescent((-25.5, 0, 12.2), 14.1, 28, 176, 2.75, 1.25, 'paint', n=11)
        for s in S: k.pipe([(-37.6, s * 2.65, 18.5), (-32, s * 4.4, 17.0), (-26.4, s * 4.45, 13.0)], 0.2, 'black', n=5, steps=1, upto=1)
        k.box(-26.0, -4.2, 26.4, -25.0, 4.2, 28.4, 'black', bev=0.1, upto=0)
    with k.tag('tail'):
        k.ext([(-33.8, 24.2), (-35.0, 22.6), (-40.2, 22.5), (-40.2, 25.3), (-36.5, 25.6)], -1.55, 1.55, 'black', 'y', bev=0.25, upto=1); k.ext(rounded(rect(-1.45, 22.9, 1.45, 25.1), 0.4, 2), -40.85, -40.1, 'red', 'x', bev=0.2, upto=2)
        k.box(-40.62, PLATE[0] - PLATE[2], PLATE[1] - PLATE[3], -40.42, PLATE[0], PLATE[1], 'plate', bev=0.05, corner=0.5, axis='x', upto=2); k.box(-40.44, -1.0, 17.2, -39.6, 1.0, 22.8, 'black', bev=0.1, upto=0)
        k.rod((-39.4, 0, 17.8), (-40.4, 0, 17.8), 0.35, 'black', n=6, upto=0)
        for s in S: B.blinker(k, (-36.4, s * 3.6, 28.6), (-37.8, s * 6.6, 28.8), 180)
    with k.tag('rack'), k.use(snow=0.5):
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('rack'): k.pipe([(-34.6, 4.2, 29.2), (-35.4, 4.3, 31.2), (-36.6, 4.3, 31.9), (-42.4, 4.0, 31.9), (-43.0, 2.6, 31.9), (-43.0, 0, 31.9)], 0.34, 'black', n=7, steps=2, upto=1); k.rod((-37.2, 3.9, 29.1), (-41.5, 4.0, 31.8), 0.26, 'black', n=6, upto=0)
        for x in (-37.4, -39.3, -41.2): k.rod((x, -4.2, 31.95), (x, 4.2, 31.95), 0.24, 'black', n=6, upto=0)
    with k.use(snow=0.6, salt=0.8):
        for s in S: B.bag(k, -36.6, -23.6, 17.2, 27.4, 6.1, 10.8, s)
    with k.tag('bags'):
        for s in S:
            for x in (-26.5, -34.0): k.rod((x, s * 4.2, 28.6), (x, s * 6.6, 26.6), 0.3, 'black', n=6, upto=0)
    with k.tag('horn'): k.turn([(-1.3, 0), (-1.2, 0.9), (-0.5, 1.65), (0.1, 1.8), (0.25, 1.7), (0.2, 1.2), (0.55, 0.9), (0.55, 0)], 'black', 14, axis='x', c=(13.2, 2.9, 26.4), upto=0); k.box(11.6, 0.5, 26.2, 12.1, 3.2, 26.7, 'steel', bev=0.05, upto=0)
    k.cable([(13.6, 1.3, 30.4), (9, 2.6, 28.4), (4, 3.8, 26.5), (-3, 4.0, 20), (-2.8, 3.9, 15.0)]); k.cable([(13.4, -1.4, 30.4), (8, -3.4, 28.2), (-4, -3.9, 27.6), (-9, -3.6, 26.5)], 0.17)


def body(k): engine(k); frame(k); drive(k); controls(k); exhaust(k); coach(k)


def fork(k):
    B.fork_legs(k, g, ZY0, ZY1, (10.8, 17.2), folds=5); e = B.brake_plate(k, g.front, HUB, 1, lever=200); base = g.f(-1.0, 0, 31.3); J = B.bar(k, g, base)
    B.headlamp(k, LAMP, 3.4)
    with k.tag('lamp'):
        for s in S: k.ext([(12.6, 33.6), (14.2, 33.2), (19.6, 34.7), (20.4, 35.4), (19.6, 36.1), (13.0, 36.6)], s * 3.32, s * 3.55, 'paint', 'y', bev=0.05, upto=1); k.rod((19.6, s * 3.2, 35.4), (19.6, s * 3.85, 35.4), 0.45, 'steel', n=6, upto=0)
        k.box(18.4, 4.0, 29.4, 21.2, 6.6, 31.4, 'paint', bev=0.3, upto=0); k.box(21.1, 4.4, 30.0, 21.35, 6.2, 30.7, 'lens', bev=0.05, upto=0); k.pipe([(18.9, 5.2, 30.4), (17.6, 4.8, 30.2), (16.4, 4.0, 30.0)], 0.3, 'black', n=6, steps=1, upto=0)          # the small blackout lamp
    B.dial(k, (15.2, 0, 40.2), 1.95, 30)
    with k.tag('dials'): k.pipe([(12.2, 0, 38.0), (13.8, 0, 38.2), (15.4, 0, 39.0)], 1, 'black', steps=1, sec=rect(-0.15, -1.2, 0.15, 1.2), up=(0, 1, 0), upto=0)
    for s in S: B.blinker(k, (14.4, s * 4.4, 33.8), (15.6, s * 7.3, 34.0)); B.mirror(k, (g.grip[0] + 0.6, s * 9.0, 41.9), (g.grip[0] + 0.2, s * 13.2, 48.0), 2.1, -s * 7)
    with k.tag('mudguard'), k.use(snow=0.8, wear=1.2):
        k.crescent(tuple(g.front), 13.5, 22, 168, 2.45, 1.15, 'paint', n=11)
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('stay'): k.pipe([(12.6, 2.4, 15.2), (18.5, 3.7, 12.6), (24.6, 3.9, 11.6)], 0.19, 'black', n=5, steps=1, upto=1); k.pipe([(36.6, 2.35, 17.6), (31, 3.7, 14.4), (26.4, 3.9, 11.9)], 0.19, 'black', n=5, steps=1, upto=1)
        q = g.f(0, 0, 11.4); k.ext(rect(q[0] - 0.9, q[2] - 0.3, q[0] + 0.9, q[2] + 0.4), -3.0, 3.0, 'black', 'y', bev=0.1, upto=0)
    k.cable([J[-1], J[-1] + V3(3.5, 1.5, 0.3), V3(17.6, -5.2, 37.5), V3(19, -4.9, 30), V3(22, -4.7, 21), V3(23.6, -4.6, 15)]); k.cable([V3(23.6, -4.6, 15), V3(23.0, -3.5, 13.6)])
    k.cable([J[1], J[1] + V3(3.6, -1.5, 0.2), V3(17.0, 4.6, 38), V3(15.8, 2.4, 33), V3(14.2, 1.5, 30.6)]); k.cable([V3(15.2, 0.3, 38.8), V3(17.6, 3.2, 36.9), V3(18.6, 5.0, 28), V3(23, 4.9, 17), e + V3(0.2, 0.6, 1.6), e])


def stand(k):
    """the side stand, folded out: its foot is on the ground when the bike leans LEAN degrees to the left"""
    t = np.tan(np.radians(LEAN)); f = V3(-1.6, 10.6, 10.6 * t)
    with k.tag('stand'):
        k.box(-1.2, 2.6, 6.7, 1.4, 4.0, 8.2, 'black', bev=0.15, upto=1); k.rod((0.1, 3.0, 7.4), (0.1, 4.6, 7.4), 0.42, 'steel', n=6, upto=0); k.pipe([(0.1, 3.9, 7.4), (-0.5, 6.2, 5.8), f + V3(0, 0, 0.25)], 0.42, 'black', n=8, steps=2, upto=2)
        with k.at(f, R('x', LEAN)): k.box(-1.3, -1.0, 0.0, 1.3, 1.0, 0.35, 'black', bev=0.1, upto=2)


HULLS = {'body': [(x, s * y, z) for s in S for x, y, z in ((10.8, 9.3, 13), (10.8, 9.3, 19.5), (12, 2, 37), (12, 3, 28), (9, 5.5, 8), (-6, 7.5, 7), (-35, 7.5, 10), (-37, 9.5, 18), (-41, 4, 17), (-43, 4, 32), (-34, 5, 33), (4, 5.5, 38.5))],
         'fork': [(x, s * y, z) for s in S for x, y, z in ((9, 17.5, 41.5), (12, 9, 43), (21, 3.6, 38.5), (21.5, 3.6, 32), (39, 2, 16), (30, 2, 26), (26, 4, 11.5), (12, 2, 14), (12.5, 4, 38))]}
POINTS = dict(exhaust=dict(tip=EXH1, direction=(EXH1 - EXH0) / np.linalg.norm(EXH1 - EXH0)), smoke=V3(3, 0, 24), headlamp=LAMP + V3(1.1, 0, 0))
STENCILS = [('30', V3(-9.8, 4.75, 23.0), (-2.6, 0, 0), (0, 0, 2.0)), ('30', V3(-12.6, -4.75, 23.0), (2.6, 0, 0), (0, 0, 2.0))]
