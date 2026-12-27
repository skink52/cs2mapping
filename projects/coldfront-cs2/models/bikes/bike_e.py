"""cf_bike_e: the East German army's 250 cc two-stroke single of the 1980s: box-section backbone frame with the engine hung below, big angular tank, two single saddles, full rubber gaiters
on the fork, chain in a closed case with ribbed rubber sleeves, long chrome silencer, big side bags. Fictional: no maker's name, invented number. Body space, inches. AI-generated (Claude) for skink52."""
import numpy as np
import bikekit as B, bikemat as BM
from bikekit import K, R, S, V3, rect, rounded, oval
NAME, SIDE = 'cf_bike_e', 'e'; g = B.Frame(27.2, 12.4, 27.0, 1.2, -3.0); HUB = 3.45
ZY0, ZY1 = 20.3, 29.0; LAMP = V3(22.4, 0, 35.8)
EXH0, EXH1 = V3(-3, -6.3, 7.9), V3(-39.0, -6.7, 9.6); PLATE = (4.0, 21.9, 8.0, 5.9, ['VA-07', '4183'])
BM.PORT['e'] = (7.4, -0.8, 18.6); BM.PLATE['e'] = PLATE[:4] + (BM.plate_img(PLATE[4]),); LEAN = 12.0


def wheel(k): B.wheel(k, g.r, HUB, tw=1.75, ribs=2)


def engine(k):
    with k.use(oil=0.4, snow=0.25), k.tag('engine'):
        k.ext([(-7.4, 9.0), (5.6, 8.1), (8.8, 10.0), (8.8, 13.4), (5.6, 16.6), (-3, 17.2), (-7.4, 15.6)], -3.3, 3.3, 'alloy', 'y', bev=0.3, corner=1.0, seg=2, upto=2)
        lf = [(-7.2, 9.4), (6.0, 8.5), (8.6, 10.6), (8.5, 13.2), (5.6, 15.9), (-2.8, 16.2), (-7.0, 14.6)]          # one long smooth cover each side, as this maker does it
        for s in S:
            with k.printed([(x, s * 5.15, z) for x, z in ((-6.2, 10.2), (0, 9.7), (5.6, 9.5), (7.4, 12.4), (4.8, 14.9), (-2.4, 15.2), (-6.1, 13.9))], 0.24): k.cover(lf, 3.1, 5.15, 'alloy', bev=0.8, corner=1.8, side=s, upto=2 if s > 0 else 1)
            c = [(4.3 + 2.5 * np.cos(a), 12.2 + 2.5 * np.sin(a)) for a in np.arange(12) * np.pi / 6]; k.cover(c, 5.0, 5.5, 'alloy', bev=0.25, corner=0.2, side=s, upto=0)
        top = B.fins(k, (4.2, 0, 16.6), 20, [(3.0, 3.0)] * 6 + [(3.7, 3.75)] * 5, 0.92, 2.6, th=0.19); n = R('y', 20) @ V3(0, 0, 1)
        with k.at(top): k.rod((0, 0, -0.2), n * 1.5, 0.42, 'rubber', n=8, upto=0, bev=0.12)
        k.cable([top + n * 1.3, top + n * 1.7 + V3(-1.8, 0.8, 0), V3(1.0, 2.4, 27.2), V3(-4.6, 2.2, 26.4)], 0.15); k.ext([(8.6, 24.4), (7.2, 25.6), (6.4, 29.6), (9.4, 30.6)], -1.3, -0.9, 'black', 'y', bev=0.08, upto=0); k.ext([(8.6, 24.4), (7.2, 25.6), (6.4, 29.6), (9.4, 30.6)], 0.9, 1.3, 'black', 'y', bev=0.08, upto=0)
        for y in S: k.rod((4.4, y * 2.6, 16.2), (5.0, y * 2.6, 17.3), 0.34, 'steel', n=6, upto=0)
    with k.use(oil=0.35), k.tag('carburettor'):
        k.turn([(-6.6, 0), (-6.6, 1.6), (-5.0, 1.25), (-4.6, 1.0), (-0.4, 1.0), (-0.3, 1.3), (0.2, 1.3), (1.4, 0.95), (1.4, 0)], 'rubber', 12, c=(0, 0, 21.0), upto=1)
        k.turn([(18.7, 0), (18.7, 0.95), (19.0, 1.15), (20.2, 1.15), (20.4, 0.85), (23.2, 0.85), (23.3, 1.0), (23.8, 0.95), (24.0, 0.5), (24.0, 0)], 'alloy', 12, axis='z', c=(-2.4, 0, 0), upto=1); k.box(-3.7, -1.2, 20.0, -1.0, 1.2, 22.0, 'alloy', bev=0.25, upto=0)
        k.cable([(-2.4, 0, 23.9), (-2.0, 0.9, 26), (4, 1.9, 28.4), (13, 1.7, 30.4)]); k.cable([(-2.8, 1.0, 19.6), (-3.4, 3.0, 21.5), (-3.0, 3.6, 26), (-2.8, 3.4, 29.0)], 0.17, 'rubber')


def frame(k):
    with k.tag('frame'), k.use(wear=1.1):
        with k.at(g.front, g.RF):
            k.turn([(ZY0 + 1.05, 0), (ZY0 + 1.05, 1.55), (ZY0 + 1.9, 1.55), (ZY0 + 2.1, 1.35), (ZY1 - 1.0, 1.35), (ZY1 - 0.8, 1.5), (ZY1 - 0.05, 1.5), (ZY1 - 0.05, 0)], 'paint', 14, axis='z', c=(-g.off, 0, 0), upto=2)
        k.pipe([(14.4, 0, 33.4), (8, 0, 32.0), (0, 0, 30.2), (-6.5, 0, 27.4), (-10.2, 0, 21.8), (-11.0, 0, 12.0)], 1, 'paint', steps=3, sec=rounded(rect(-1.55, -1.15, 1.55, 1.15), 0.3, 1), up=(0, 1, 0), upto=2)
        k.ext([(14.6, 30.4), (13.0, 31.8), (7, 31.2), (9.0, 29.6)], -0.95, 0.95, 'paint', 'y', bev=0.2, upto=1)
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('frame'):
                k.pipe([(-6.4, 0.9, 28.8), (-10, 3.7, 28.5), (-22, 4.2, 28.9), (-35.5, 4.2, 29.4)], 0.55, 'paint', n=7, steps=3, upto=1); k.pipe([(-10.8, 1.0, 15.2), (-13.6, 3.6, 21), (-20.0, 4.3, 28.6)], 0.5, 'paint', n=8, steps=2, upto=1)
                k.pipe([(-11, 4.0, 11.6), (-17, 4.0, 11.8), (-26.6, 4.0, 12.4)], 1, 'black', steps=1, sec=rounded(rect(-0.95, -0.55, 0.95, 0.55), 0.25, 1), up=(0, 1, 0), upto=2); k.box(-29.8, 3.6, 11.6, -26.0, 4.4, 13.2, 'black', bev=0.15, upto=1); k.rod((-29.6, 4.0, 12.4), (-31.0, 4.0, 12.4), 0.2, 'steel', n=6, upto=0)
                k.rod((-11, 4.5, 11.6), (-11, 5.0, 11.6), 0.66, 'steel', n=6, upto=0, bev=0.1); k.ext([(-10.0, 12.6), (-10.4, 10.4), (-12.9, 10.7), (-13.4, 11.5), (-12.9, 12.3)], 4.4, 5.0, 'black', 'y', bev=0.1, upto=1)
                k.ext([(-6.4, 14.6), (-6.2, 10.4), (-11.6, 10.2), (-12.0, 13.4)], 1.4, 2.3, 'alloy', 'y', bev=0.15, upto=1)
        B.shock(k, (-24.8, 4.9, 14.0), (-19.6, 4.9, 27.7), cover=5.0)
        with k.mirror(): B.shock(k, (-24.8, 4.9, 14.0), (-19.6, 4.9, 27.7), cover=5.0)
        k.rod((-27.2, -5.0, 12.4), (-27.2, 5.0, 12.4), 0.38, 'steel', n=8, upto=0)
        for s in S: k.rod((-27.2, s * 4.4, 12.4), (-27.2, s * 4.95, 12.4), 0.62, 'steel', n=6, upto=0, bev=0.1); k.rod((-19.6, s * 4.0, 27.7), (-19.6, s * 6.1, 27.7), 0.34, 'steel', n=6, upto=0); k.box(-20.6, s * 3.8, 27.2, -18.6, s * 4.3, 28.9, 'paint', bev=0.1, upto=0)
        k.rod((-11, -4.4, 11.6), (-11, 4.4, 11.6), 0.9, 'black', n=10, upto=1); k.pipe([(-35.5, 4.2, 29.4), (-37, 2.6, 29.5), (-37, -2.6, 29.5), (-35.5, -4.2, 29.4)], 0.55, 'paint', n=8, steps=2, upto=1)


def drive(k):
    """closed chain case with rubber sleeves on the left, brake on the right"""
    with k.tag('drive'):
        c = [(-27.2 + 4.15 * np.cos(a), 12.4 + 4.15 * np.sin(a)) for a in np.arange(16) * np.pi / 8]; k.cover(c, 2.05, 3.42, 'black', bev=0.35, corner=0.2, upto=1)
        for z0, z1, x0 in ((15.6, 14.2, -24.8), (9.1, 10.6, -24.8)): k.bellows((x0, 2.72, z0), (-7.0, 2.72, z1), 0.70, 0.66, 9, n=7, dip=0.80)
        k.pipe([(-11.4, 2.72, 12.4), (-8.6, 2.72, 12.4), (-6.6, 2.72, 12.4)], 1, 'alloy', steps=1, sec=rounded(rect(-2.6, -0.8, 2.6, 0.8), 0.6, 1), up=(0, 1, 0), upto=1)
    e = B.brake_plate(k, (-27.2, 0, 12.4), HUB, -1, lever=265)
    with k.tag('drive'):
        k.rod((-1.0, -5.1, 9.2), e, 0.16, 'steel', n=5, upto=0); k.pipe([(-26.6, -3.0, 9.8), (-18, -3.6, 10.8), (-12, -3.8, 11.0)], 1, 'black', steps=1, sec=rect(-0.3, -0.1, 0.3, 0.1), up=(0, 1, 0), upto=0)


def controls(k):
    for s in S: B.peg(k, g.peg1 * (1, s, 1), 5.4, 11.0); B.peg(k, g.peg2 * (1, s, 1), 5.4, 11.2, 0.66)
    with k.tag('controls'):
        k.rod((-4.4, 5.0, 13.2), (-4.4, 6.8, 13.2), 0.58, 'steel', n=10, upto=0, bev=0.1); k.pipe([(-4.4, 6.4, 13.2), (-6.6, 6.7, 17), (-8.2, 7.2, 21.2)], 1, 'chrome', steps=3, sec=rounded(rect(-0.45, -0.28, 0.45, 0.28), .15, 1), up=(0, 1, 0), upto=1)
        k.turn([(6.8, 0), (6.8, 0.3), (7.1, 0.3), (7.2, 0.55), (10.4, 0.62), (10.4, 0)], 'grip', 9, axis='y', c=(-8.2, 0, 21.2), upto=1)
        k.pipe([(-4.4, 5.8, 13.2), (1, 6.0, 10.6), (5.4, 6.0, 9.2), (9.6, 6.0, 10.2)], 0.3, 'chrome', n=6, steps=2, upto=0); k.turn([(5.6, 0), (5.6, 0.45), (8.4, 0.45), (8.4, 0)], 'grip', 8, axis='y', c=(9.6, 0, 10.2), upto=0)
        k.pipe([(-1.0, -5.4, 9.3), (4.2, -5.7, 9.5), (7.6, -7.6, 9.9), (10.0, -8.2, 11.4)], 0.32, 'chrome', n=6, steps=3, upto=0); k.box(8.9, -9.5, 11.2, 11.1, -7.2, 11.7, 'grip', bev=0.12, upto=0)


def exhaust(k):
    with k.tag('exhaust'):
        k.turn([(0, 0), (0, 1.35), (1.0, 1.35), (1.0, 0)], 'chrome', 12, axis='x', c=(7.6, -0.8, 18.8), upto=0)
        k.pipe([(7.0, -0.8, 18.8), (10.2, -1.6, 18.2), (11.4, -3.6, 15.2), (10.2, -5.4, 11.0), (6.8, -6.1, 8.4), (2, -6.3, 7.7), (-4, -6.32, 7.9)], 0.86, 'exhaust', n=12, steps=4, upto=2)
        L = np.linalg.norm(EXH1 - EXH0)
        with k.at(EXH0, K.geo.look_frame(EXH1 - EXH0)), k.use(can=1.0):
            k.turn([(0, 0), (0, 1.0), (0.6, 1.05), (7.0, 1.78), (7.5, 1.88), (28.0, 1.88), (28.5, 1.74), (34.8, 0.95), (L, 0.80), (L, 0.62), (L - 1.6, 0.60)], 'exhaust', 16, upto=2); k.turn([(L - 1.5, 0.61), (L - 1.5, 0)], 'void', 8, upto=1)
        for x, z in ((-12.0, 9.7), (-29.2, 10.6)): k.box(x - 0.5, -6.1, z, x + 0.5, -3.6, z + 0.5, 'black', bev=0.1, upto=0)


def coach(k):
    with k.tag('tank'), k.use(snow=0.2, wear=1.2, scuff=0.3):
        T = [(12.6, 2.0, 36.0, 33.2), (11.9, 3.7, 37.2, 32.0), (10.2, 4.9, 38.0, 30.8), (7.0, 5.9, 38.8, 29.4), (1.0, 6.2, 38.6, 28.7), (-3.5, 5.7, 36.9, 28.7), (-6.4, 4.7, 34.6, 28.9), (-7.6, 3.6, 33.2, 29.5)]
        k.loft([oval(zb + (zt - zb) * 0.36, w, zt, zb, 4.6, 24, x) for x, w, zt, zb in T], 'paint', rows=(2, 3)); k.turn([(38.3, 0), (38.3, 1.7), (39.0, 1.75), (39.5, 1.5), (39.65, 0)], 'black', 14, axis='z', c=(4.4, 0, 0), upto=1)
        k.turn([(27.4, 0), (27.4, 0.38), (28.1, 0.58), (29.0, 0.52), (29.0, 0)], 'alloy', 8, axis='z', c=(-2.8, 3.4, 0), upto=0)
    with k.tag('covers'), k.use(snow=0.3):
        k.box(-13.6, -3.4, 16.6, -5.8, 3.4, 27.4, 'black', bev=0.3, upto=2)
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('cover%d' % s), k.printed([(-6.4, 4.95, 18.6), (-14.2, 4.95, 26.0), (-6.4, 4.95, 26.0)], 0.32): k.cover([(-4.8, 27.8), (-17.6, 27.6), (-14.0, 17.2), (-5.4, 16.8)], 3.3, 4.95, 'paint', bev=0.5, corner=1.0, upto=2)
    with k.use(snow=0):
        B.saddle(k, [(-4.8, 3.2, 32.8, 29.6), (-7, 4.6, 31.8, 29.0), (-10, 5.2, 31.5, 28.9), (-13.5, 5.4, 31.7, 28.9), (-16.2, 5.0, 32.3, 29.2)]); B.saddle(k, [(-18.6, 4.4, 32.7, 30.0), (-21, 5.1, 33.0, 29.8), (-26, 5.3, 33.0, 29.8), (-30.6, 4.8, 33.2, 30.1)])
    with k.tag('seat'):
        for x in (-20.5, -28.5): k.box(x - 0.5, -4.4, 28.7, x + 0.5, 4.4, 29.6, 'black', bev=0.1, upto=0)
        k.pipe([(-16.9, -4.4, 29.4), (-17.2, -4.7, 33.2), (-17.2, -3.0, 34.6), (-17.2, 3.0, 34.6), (-17.2, 4.7, 33.2), (-16.9, 4.4, 29.4)], 0.34, 'black', n=7, steps=3, upto=1)          # hold for the passenger
    with k.tag('mudguard'), k.use(snow=0.85, wear=1.1):
        k.crescent((-27.2, 0, 12.4), 14.2, 26, 178, 2.95, 1.5, 'paint', n=11)
        for s in S: k.pipe([(-39.4, s * 2.85, 18.5), (-34, s * 4.6, 17.0), (-28.2, s * 4.65, 13.2)], 0.2, 'black', n=5, steps=1, upto=1)
        k.box(-27.8, -4.2, 26.5, -26.8, 4.2, 28.8, 'black', bev=0.1, upto=0); k.ext(rounded(rect(-2.6, 8.6, 2.6, 13.8), 0.6, 1), -40.75, -40.5, 'rubber', 'x', bev=0, upto=0)
    with k.tag('tail'):
        k.ext([(-35.6, 24.4), (-36.8, 22.6), (-42.0, 22.0), (-42.0, 25.4), (-38.2, 25.8)], -1.9, 1.9, 'black', 'y', bev=0.25, upto=1); k.ext(rounded(rect(-1.8, 22.5, 1.8, 25.2), 0.3, 1), -42.7, -41.9, 'red', 'x', bev=0.2, upto=2)
        k.box(-42.42, PLATE[0] - PLATE[2], PLATE[1] - PLATE[3], -42.22, PLATE[0], PLATE[1], 'plate', bev=0.05, corner=0.4, axis='x', upto=2); k.box(-42.24, -1.0, 16.6, -41.3, 1.0, 22.4, 'black', bev=0.1, upto=0)
        for s in S: B.blinker(k, (-36.4, s * 3.6, 29.2), (-38.0, s * 6.8, 29.2), 180)
    with k.tag('rack'), k.use(snow=0.5):
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('rack'): k.pipe([(-32.4, 4.2, 29.4), (-33.2, 4.3, 31.6), (-34.2, 4.3, 32.2), (-43.2, 4.3, 32.2), (-43.8, 2.8, 32.2), (-43.8, 0, 32.2)], 0.36, 'black', n=7, steps=2, upto=1); k.rod((-37.0, 3.6, 29.5), (-42.0, 4.3, 32.1), 0.28, 'black', n=6, upto=0)
        for x in (-35.5, -38.2, -40.9): k.box(x - 0.45, -4.3, 32.1, x + 0.45, 4.3, 32.4, 'black', bev=0.06, upto=0)
    with k.use(snow=0.6, salt=0.8):
        for s in S: B.bag(k, -39.0, -23.8, 15.6, 27.6, 6.3, 12.0, s, straps=2, lid=0.55)
    with k.tag('bags'):
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('hold'): k.pipe([(-25.6, 4.2, 28.9), (-25.6, 6.1, 27.0), (-25.6, 6.2, 17.0), (-28, 6.2, 16.2), (-35.0, 6.2, 16.2), (-37.4, 6.2, 17.0), (-37.0, 6.1, 27.0), (-35.6, 4.2, 29.3)], 0.3, 'black', n=6, steps=1, upto=1)
    with k.tag('horn'): k.turn([(-1.3, 0), (-1.2, 0.9), (-0.5, 1.75), (0.1, 1.9), (0.25, 1.8), (0.2, 1.3), (0.55, 1.0), (0.55, 0)], 'black', 14, axis='x', c=(14.6, 0, 28.0), upto=0); k.box(12.0, -0.4, 28.0, 13.5, 0.4, 30.6, 'steel', bev=0.05, upto=0)
    k.cable([(15.2, 1.5, 30.4), (10, 3.2, 28.6), (5, 4.4, 27), (0, 4.3, 20), (0.6, 4.0, 15.9)]); k.cable([(15.0, -1.6, 30.4), (9, -3.6, 28.2), (-3, -4.1, 27.6), (-7, -3.6, 26.5)], 0.17)


def body(k): engine(k); frame(k); drive(k); controls(k); exhaust(k); coach(k)


def fork(k):
    B.fork_legs(k, g, ZY0, ZY1, (8.8, 19.9), leg=3.6, sl=1.05, folds=7); e = B.brake_plate(k, g.front, HUB, 1, lever=200); base = g.f(-1.0, 0, 31.1); J = B.bar(k, g, base, rise=0.9)
    B.headlamp(k, LAMP, 3.6, deep=4.8)
    with k.tag('lamp'):
        for s in S: k.ext([(14.3, 34.0), (15.8, 33.2), (21.6, 35.0), (22.4, 35.8), (21.6, 36.5), (14.6, 37.0)], s * 3.45, s * 3.75, 'paint', 'y', bev=0.05, upto=1); k.rod((21.6, s * 3.3, 35.8), (21.6, s * 4.05, 35.8), 0.45, 'steel', n=6, upto=0)
    for y in S: B.dial(k, (16.6, y * 2.25, 40.4), 1.9, 32, deep=2.0)
    with k.tag('dials'): k.pipe([(13.4, 0, 38.0), (15.0, 0, 38.0), (17.0, 0, 39.0)], 1, 'black', steps=1, sec=rect(-0.2, -3.4, 0.2, 3.4), up=(0, 1, 0), upto=0)
    for s in S: B.blinker(k, (16.0, s * 4.6, 33.6), (17.4, s * 7.6, 33.8)); B.mirror(k, (g.grip[0] + 0.6, s * 9.0, 42.1), (g.grip[0] + 0.2, s * 13.4, 48.2), 2.3, -s * 7)
    with k.tag('mudguard'), k.use(snow=0.8, wear=1.1):
        k.crescent(tuple(g.front), 13.7, 14, 172, 2.65, 1.45, 'paint', n=11)
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('stay'): k.pipe([(14.0, 2.6, 15.2), (20.2, 3.8, 12.9), (26.3, 4.0, 11.8)], 0.2, 'black', n=5, steps=1, upto=1); k.pipe([(39.4, 2.6, 16.2), (33, 3.8, 13.8), (28.2, 4.0, 12.2)], 0.2, 'black', n=5, steps=1, upto=1)
        q = g.f(0, 0, 11.6); k.ext(rect(q[0] - 0.9, q[2] - 0.3, q[0] + 0.9, q[2] + 0.4), -3.0, 3.0, 'black', 'y', bev=0.1, upto=0); k.ext(rounded(rect(-2.3, 8.4, 2.3, 15.0), 0.5, 1), 14.1, 14.35, 'rubber', 'x', bev=0, upto=0)
    k.cable([J[-1], J[-1] + V3(3.5, 1.5, 0.4), V3(19.0, -5.4, 38), V3(20.6, -5.0, 30), V3(23.6, -4.8, 21), V3(25.2, -4.7, 15), V3(24.7, -3.6, 13.8)])
    k.cable([J[1], J[1] + V3(3.6, -1.5, 0.3), V3(18.8, 4.8, 38.4), V3(17.2, 2.6, 33), V3(15.6, 1.6, 30.6)]); k.cable([V3(17.0, 2.2, 38.4), V3(19.4, 4.6, 36.0), V3(20.2, 5.2, 28), V3(24.6, 5.0, 17), e + V3(0.2, 0.6, 1.6), e])


def stand(k):
    """the side stand, folded out: its foot is on the ground when the bike leans LEAN degrees to the left"""
    t = np.tan(np.radians(LEAN)); f = V3(-3.4, 10.6, 10.6 * t)
    with k.tag('stand'):
        k.box(-3.0, 2.6, 7.6, 0.2, 4.2, 9.4, 'black', bev=0.15, upto=1); k.rod((-1.4, 3.0, 8.2), (-1.4, 4.8, 8.2), 0.42, 'steel', n=6, upto=0); k.pipe([(-1.4, 4.0, 8.2), (-2.2, 6.4, 6.0), f + V3(0, 0, 0.25)], 0.45, 'black', n=8, steps=2, upto=2)
        with k.at(f, R('x', LEAN)): k.box(-1.3, -1.0, 0.0, 1.3, 1.0, 0.35, 'black', bev=0.1, upto=2)


HULLS = {'body': [(x, s * y, z) for s in S for x, y, z in ((13.5, 2.5, 37), (14, 2, 28), (10, 5.5, 8), (-4, 7.8, 7), (-39, 7.8, 9), (-39, 11, 17), (-42.5, 4, 16), (-44, 4, 32.5), (-32, 5, 33.5), (5, 6, 39.5))],
         'fork': [(x, s * y, z) for s in S for x, y, z in ((10, 17.5, 41.5), (13, 9, 43), (23, 3.8, 39), (23.5, 3.8, 32), (41, 2.2, 15), (32, 2.2, 26), (28, 4, 11.5), (13.4, 2.2, 13), (14, 4, 38))]}
POINTS = dict(exhaust=dict(tip=EXH1, direction=(EXH1 - EXH0) / np.linalg.norm(EXH1 - EXH0)), smoke=V3(4, 0, 24), headlamp=LAMP + V3(1.1, 0, 0))
STENCILS = [('NR 4183', V3(-7.4, 4.95, 23.2), (-6.4, 0, 0), (0, 0, 1.6)), ('NR 4183', V3(-13.8, -4.95, 23.2), (6.4, 0, 0), (0, 0, 1.6))]
