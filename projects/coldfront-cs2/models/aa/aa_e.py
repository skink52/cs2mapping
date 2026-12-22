"""cf_aa_e: towed twin 23 mm of the ZU-23-2 class. x forward, y left, z up; base and mount: origin on the ground under the traverse axis,
guns and belt: origin on the trunnions, which lie on that axis at z 60. Sizes in README.md. AI-generated (Claude) for skink52."""
import numpy as np
import gunkit as G
from aalib import *

TZ = 60.0; GY = 5.2; MUZZLE = 88.0; EYE = (-30.0, 0.0, 24.0)
C23 = (6.6, 0.72, 0.52, 5.2, 5.75, 0.50, 10.3)          # 23 x 152B: case 152 mm, base 33 mm across, round 236 mm
S = (1, -1)


def side(k, s): return k.mirror() if s < 0 else k.at()


# ---------------------------------------------------------------- one gun, bore on the x axis
def gun23(k):
    """one gun, bore on the x axis: flat receiver, belt from +y, long barrel with the gas tube under it, cylindrical flash hider"""
    with k.use(wear=1.0, oil=0.5, rust=0.12):
        k.ext(G.rounded([(-28.5, -3.8), (-3, -3.8), (0.5, -3.0), (4.6, -2.6), (4.6, 2.6), (1.0, 2.9), (-26, 2.9), (-28.5, 2.0)], 0.5, 1), -2.5, 2.5, 'park', 'y', 0.3)
        k.ext(G.rounded([(-22.5, 2.6), (-6.5, 2.6), (-6.5, 3.7), (-8.6, 4.7), (-20.5, 4.7), (-22.5, 3.9)], [0, 0, 0.5, 0.6, 0.6, 0.5], 2), -2.2, 2.5, 'park', 'y', 0.35)
        for x in (-19.0, -15.0, -11.0): k.box(x - 0.45, -1.6, 4.55, x + 0.45, 1.9, 4.95, 'park', 0.12, 0, axis='y', upto=0)
        k.rod((-22.9, -2.0, 3.3), (-22.9, 2.3, 3.3), 0.6, 'steel', n=7, upto=0); k.box(-7.4, -0.8, 4.2, -5.4, 1.0, 5.1, 'steel', 0.15, upto=0)
        k.turn([(-31.2, 0), (-31.2, 1.6), (-30.8, 2.0), (-29.9, 2.0), (-29.9, 2.35), (-28.3, 2.35), (-28.3, 0)], 'park', 14, upto=2)
        for z in (-2.6, 1.5): k.box(-25, 2.35, z - 0.35, -8.5, 2.75, z + 0.35, 'park', 0.12, 0, axis='x', upto=0)
        k.box(-6.2, 1.2, 0.4, 5.9, 2.72, 4.6, 'park', 0.25, 0, axis='x', upto=2); k.box(-5.5, 2.6, 1.0, 5.3, 2.8, 4.2, 'void', 0, 0, axis='x', upto=1)
        k.bolt((-24.5, 2.5, -0.6), (0, 1, 0), 0.5, 0.35, 'steel', 'hex')
        k.ext([(-17.0, -3.6), (-9.0, -3.6), (-10.0, -6.4), (-16.4, -6.4)], -1.9, 1.9, 'park', 'y', 0.2, upto=2)
    with k.use(wear=1.1, rust=0.14, heat=0.25):
        k.turn([(4.2, 2.0), (12.0, 1.95), (12.4, 1.65), (20.0, 1.6), (20.4, 1.95), (22.4, 1.95), (22.8, 1.5), (48.0, 1.28), (75.0, 1.12)], 'blue', 14)
        k.turn([(3.8, 0.85), (41.0, 0.85), (41.6, 0)], 'park', 9, c=(0, 0, -2.75), upto=2)
        # flash hider: a straight can on a short cone, dark and open in front
        k.turn([(72.6, 1.1), (72.6, 1.45), (74.0, 1.5), (76.2, 2.15), (76.6, 2.28), (87.7, 2.28), (88.0, 2.15), (88.0, 1.95)], 'park', 22)
        k.turn([(88.0, 1.95), (77.2, 1.85), (77.0, 0)], 'void', 22)


DR = 13.0          # radius of the two trunnion wheels


def drum(k):
    """trunnion wheel on +y: bolted rim, spokes, hub; the gun's belt passes between the spokes"""
    k.turn([(10.7, 10.4), (10.7, 12.6), (10.9, DR), (12.7, DR), (12.9, 12.6), (12.9, 10.4)], 'od', 34, axis='y'); k.turn([(12.9, 10.4), (10.7, 10.4)], 'od', 34, axis='y', upto=2)
    k.turn([(8.6, 0), (8.6, 3.6), (11.0, 3.9), (12.9, 3.6), (13.4, 3.1), (13.4, 0)], 'od', 18, axis='y', upto=2)
    for a in (22, 158, 205, 248, 292, 335):
        x, z = cs(a); k.ext([(3.75 * x - 1.3 * z, 3.75 * z + 1.3 * x), (3.75 * x + 1.3 * z, 3.75 * z - 1.3 * x), (10.7 * x + 1.0 * z, 10.7 * z - 1.0 * x), (10.7 * x - 1.0 * z, 10.7 * z + 1.0 * x)], 11.2, 12.4, 'od', 'y', 0.0, upto=1)
    for i in range(12): x, z = cs(i * 30 + 5); k.bolt((11.7 * x, 12.85, 11.7 * z), (0, 1, 0), 0.42, 0.28, 'steel', 'hex')


def guns(k):
    """the elevating part: trough under both guns, the two trunnion wheels, barrel clamp and carrying handles, sight on the gunner's eye line"""
    with k.use(wear=1.1, rust=0.4, dust=1.0):
        # trough: deep at the trunnions, a long tapering beam forward to the barrel clamp
        k.ext(G.rounded([(-20.0, -6.4), (6.0, -7.6), (14.0, -7.6), (42.0, -4.6), (42.0, -3.7), (-20.0, -3.7)], 0.4, 1), -7.4, 7.4, 'od', 'y', 0.3)
        k.rod((0, -8.8, -1.0), (0, 8.8, -1.0), 2.0, 'steel', n=14, upto=2)
        for s in S:
            with side(k, s), k.inst('wheel'): drum(k)
            with side(k, s), k.inst('cheekplate'):
                k.ext(G.rounded([(-20.0, -6.3), (6.0, -7.5), (14.0, -7.5), (42.0, -4.5), (42.0, -2.4), (16.0, -1.6), (7.0, 1.6), (-7.0, 1.6), (-20.0, -2.6)], 0.8, 1), 7.4, 8.1, 'od', 'y', 0.12, upto=2)
                k.pipe([(18.0, 7.75, -2.2), (18.0, 7.75, 1.6), (19.4, 7.75, 3.0), (32.6, 7.75, 3.0), (34.0, 7.75, 1.6), (34.0, 7.75, -2.6)], 0.5, 'od', 7, steps=1, upto=1)
                for x in (-16, 11.5, 25, 37): k.bolt((x, 8.1, -4.6), (0, 1, 0), 0.45, 0.3, 'steel', 'hex')
        # barrel clamp at the end of the beam, its locking lever across the top
        k.ext(G.rounded([(-8.0, -4.6), (8.0, -4.6), (8.0, 0.6), (6.6, 2.3), (-6.6, 2.3), (-8.0, 0.6)], 0.5, 1), 40.2, 43.2, 'od', 'x', 0.25, upto=2)
        k.rod((41.7, -6.0, 2.9), (41.7, 6.0, 2.9), 0.55, 'steel', n=8, bev=0.1, upto=1); k.pipe([(41.7, 5.6, 2.9), (38.8, 6.6, 3.9), (35.0, 6.6, 4.2)], 0.38, 'steel', 6, steps=1, upto=0)
    for s in S:
        with side(k, s), k.at((0, GY, 0)), k.inst('gun'): gun23(k)
    # sight: computing box on a post over the cradle, anti-air rings on the eye line (z 24), rear peep arm folded beside it
    with k.use(wear=1.0, rust=0.2, td=1.5):
        k.ext(G.rounded([(-3.0, -4.0), (4.4, -4.0), (3.2, 9.6), (-2.2, 9.6)], 0.5, 1), -1.3, 1.3, 'od', 'y', 0.25, upto=3)
        k.box(-6.4, -4.9, 9.2, 5.2, 4.9, 15.2, 'od', 0.4, 0.8, axis='y', upto=3)
        k.ext(G.rounded(G.rect(-3.9, 10.0, 3.9, 14.6), 0.5, 2), -6.75, -6.3, 'park', 'x', 0.1, upto=1)
        for y, a in ((2.3, 20), (-0.4, 110)):
            with k.use(ang=a), k.at((-6.7, y, 12.4), R('z', 180)): k.turn([(-0.1, 1.15), (0.3, 1.15), (0.42, 1.0), (0.42, 0.92), (0.12, 0.9)], 'steel', 14, upto=1); k.turn([(0.12, 0.92), (0.13, 0)], 'dial', 14, upto=1)
        with k.at((-6.7, -2.75, 12.4), R('z', 180)), k.use(knurl=1, hand=0.4): k.turn([(-0.1, 0.8), (0.9, 0.8), (1.05, 0.65), (1.05, 0)], 'black', 12, upto=1)
        for y in (-4.9, 4.9):
            q = np.sign(y); k.turn([(0, 1.7), (0.5, 1.7), (0.5, 1.2), (1.8, 1.1), (1.8, 0)] if q > 0 else [(-1.8, 0), (-1.8, 1.1), (-0.5, 1.2), (-0.5, 1.7), (0, 1.7)], 'black', 14, axis='y', c=(0.4, y, 12.2), upto=1)
        k.turn([(5.0, 1.9), (7.4, 1.9), (7.7, 1.7), (7.7, 1.45), (6.9, 1.4)], 'park', 16, c=(0, -2.2, 12.2), upto=1); k.turn([(6.9, 1.42), (7.05, 0)], 'glass', 14, c=(0, -2.2, 12.2), upto=1)
        k.box(-2.0, -1.0, 15.0, 2.2, 1.0, 16.4, 'park', 0.2, 0.3, upto=2)
        k.rod((0.4, 0, 16.2), (0.4, 0, 19.7), 0.42, 'park', n=8, caps=False, upto=2)
        ring_sight(k, 0.4, 24.0, 4.4)
        k.box(-0.3, -1.6, 19.0, 1.1, 1.6, 19.9, 'park', 0.15, 0, axis='y', upto=1)


def belt(k, sides=S):
    """the low ammunition boxes outside the trunnion wheels, and the belt that runs from the open lid between the spokes into the gun"""
    for s in sides: k.box(-4.6, s * 24.52, -4.6, 2.6, s * 24.76, 1.4, 'od', 0.05, 0, axis='y', upto=1)          # label field, not mirrored
    for s in sides:
        with side(k, s), k.inst('box'):
            with k.use(wear=1.2, rust=0.5):
                k.ext(G.rounded([(15.0, -7.0), (24.6, -7.0), (24.6, 3.0), (23.4, 4.6), (15.0, 4.6)], [0.8, 0.8, 1.2, 1.2, 0.6], 1), -12.0, 9.4, 'od', 'x', 0.35)
                k.box(-12.4, 14.8, 1.7, 9.8, 24.9, 2.5, 'od', 0.18, 0, axis='x', upto=1)
                k.box(-5.9, 16.2, 4.2, 5.8, 21.4, 4.72, 'void', 0.0, 0, axis='x', upto=1)
                k.pipe([(9.3, 17.4, -1.0), (10.8, 17.4, -1.0), (10.8, 22.2, -1.0), (9.3, 22.2, -1.0)], 0.35, 'steel', 5, steps=1, upto=0)
                for x in (-9.4, 6.8): k.box(x - 0.8, 24.4, 0.6, x + 0.8, 25.3, 3.6, 'steel', 0.12, 0, upto=0)
                for x in (-5.0, 5.0): k.ext([(8.2, -6.2), (15.4, -6.6), (15.4, -4.6), (8.2, -4.6)], x - 0.8, x + 0.8, 'od', 'x', 0.0, upto=2)          # bearers from the trough through the wheel
                for x in (-5.6, 5.55): k.ext([(8.0, 1.2), (12.0, 4.2), (15.4, 4.5), (19.6, 4.5), (18.4, 7.6), (15.0, 8.5), (11.6, 7.9), (8.0, 4.8)], x - 0.13, x + 0.13, 'od', 'x', 0.0, upto=1)
                k.ext([(8.0, 2.0), (11.4, 4.9), (15.2, 5.4), (15.2, 5.0), (11.6, 4.5), (8.0, 1.5)], -5.5, 5.4, 'park', 'x', 0.05, upto=2)
            with k.use(wear=0.7): k.belt([(20.7, 3.0), (19.7, 4.8), (17.6, 6.2), (15.2, 6.55), (12.6, 6.1), (10.4, 4.7), (8.2, 3.0)], -5.3, C23, 1.86, lite=True, n=6, nl=5)


def mount(k):
    """the traversing part: race ring, two cheeks, seat frame with two seats, elevating and traversing handwheels, pedals"""
    with k.use(wear=1.1, rust=0.5, dust=1.5, mud=16.0):
        k.turn([(18.0, 0), (18.0, 17.4), (18.4, 17.9), (21.6, 17.9), (22.0, 17.4), (22.0, 0)], 'od', 28, axis='z')
        for x, y in ringpts(6, 15.9, 30): k.bolt((x, y, 22.0), (0, 0, 1), 0.6, 0.45, 'steel', 'hex')
        for s in S:
            with side(k, s), k.inst('half'):
                # cheek: a boxed wall that cups the trunnion wheel, higher behind than in front
                cup = [(13.75 * cs(t)[0], 60 + 13.75 * cs(t)[1]) for t in np.linspace(186, 324, 11)]
                k.ext([(-15.0, 21.8), (13.5, 21.8), (13.5, 26.0), (12.8, 40.0), (12.6, 51.6)] + cup[::-1] + [(-16.6, 58.6), (-17.4, 50.0), (-16.6, 36.0), (-15.0, 26.0)], 10.0, 13.6, 'od', 'y', 0.3, lo=[(-15.0, 21.8), (13.5, 21.8), (12.6, 50.6), (3.6, 46.7), (-7.0, 48.0), (-15.0, 58.0)])
                k.pipe([(13.75, 11.8, 26.0), (13.0, 11.8, 40.0), (12.8, 11.8, 50.0)], 0, 'od', steps=1, sec=G.rect(-0.35, -2.3, 0.35, 2.3), up=(0, 1, 0), upto=1)
                [k.pipe([(x0, 13.7, z0), (x1, 13.7, z1)], 0, 'od', steps=1, sec=G.rect(-0.45, -0.35, 0.45, 0.35), up=(0, 1, 0), upto=0) for x0, z0, x1, z1 in ((-13.6, 25.0, 11.0, 45.0), (12.0, 25.0, -14.6, 45.0))]
                k.turn([(13.5, 3.0), (14.12, 2.6), (14.12, 0)], 'od', 14, axis='y', c=(-0.8, 0, 34.6), upto=1)
                for x, z in ((-13.8, 30), (-14.6, 48), (11.6, 30), (11.2, 44)): k.bolt((x, 13.55, z), (0, 1, 0), 0.5, 0.35, 'steel', 'hex')
                # seat frame: two beams back from the ring, cross tube, seat post
                k.pipe([(-6.0, 15.0, 20.2), (-22.0, 17.0, 20.2), (-40.0, 17.0, 20.2)], 0, 'od', steps=1, sec=G.rounded(G.rect(-1.5, -1.7, 1.5, 1.7), 0.4, 1), up=(0, 0, 1))
                k.turn([(21.5, 0), (21.5, 2.3), (22.3, 2.3), (22.6, 1.35), (31.0, 1.35)], 'od', 12, axis='z', c=(-35.0, 17.0, 0), upto=2); k.box(-39.5, 14.4, 30.4, -30.5, 19.6, 31.2, 'od', 0.15, 0.4, upto=1)
                dished_seat(k, (-35.0, 17.0, 33.8))
                # foot rest with a ribbed plate
                k.box(-15.4, 16.8, 18.9, -8.0, 27.2, 19.7, 'od', 0.15, 0, axis='y', upto=2)
                for x in (-11.7,): k.box(x - 0.3, 17.6, 19.6, x + 0.3, 26.4, 20.05, 'od', 0.1, 0, axis='y', upto=0)
                k.box(-16.0, 16.4, 19.1, -15.3, 27.4, 22.15, 'od', 0.0, 0, axis='y', upto=1)
        k.rod((-40.0, -18.4, 20.3), (-40.0, 18.4, 20.3), 1.25, 'od', n=10, bev=0.15, upto=2)
        # low cross box between the cheeks, elevating pinion case on the left cheek behind the wheel
        k.ext(G.rounded([(-11.0, 22.0), (11.0, 22.0), (10.0, 26.4), (-10.0, 26.4)], 0.6, 1), -10.2, 10.2, 'od', 'y', 0.25, upto=3)
        k.ext(G.rounded([(-21.0, 49.0), (-16.8, 48.0), (-15.8, 57.4), (-18.0, 58.4), (-21.0, 56.0)], 0.7, 1), 9.8, 15.6, 'od', 'y', 0.3, upto=2); k.rod((-19.0, 15.4, 52.6), (-19.0, 17.6, 50.2), 0.7, 'steel', n=7, upto=0); k.pipe([(-19.0, 15.8, 52.0), (-21.6, 17.6, 45.4)], 0.65, 'steel', 7, steps=1, upto=0)
        # gunner's side (left): worm case, column, elevating wheel (axis y), traversing wheel (axis z)
        k.pipe([(-21.5, 17.4, 21.5), (-21.6, 17.5, 32.0), (-22.6, 17.6, 41.0)], 0, 'od', steps=2, sec=G.rounded(G.rect(-1.5, -1.2, 1.5, 1.2), 0.4, 1), up=(0, 1, 0), upto=3)
        k.box(-25.4, 15.9, 40.6, -20.1, 19.6, 46.4, 'od', 0.5, 0.9, axis='y', upto=2)
        with k.use(wear=0.8): handwheel(k, (-23.2, 21.3, 43.6), 5.4)
        k.pipe([(-21.4, 18.8, 36.2), (-23.6, 25.0, 35.6), (-26.4, 26.6, 35.6)], 0, 'od', steps=2, sec=G.rect(-1.0, -0.8, 1.0, 0.8), up=(0, 0, 1), upto=1); k.turn([(33.8, 0), (33.8, 1.7), (37.6, 1.7), (38.0, 1.4), (38.0, 0)], 'od', 12, axis='z', c=(-26.4, 26.6, 0), upto=1); k.rod((-26.4, 26.6, 34), (-24.0, 25.0, 21.0), 0.6, 'steel', n=5, upto=1)
        handwheel(k, (-26.4, 26.6, 39.4), 5.0, R('x', 90))
        k.box(-25.0, 23.2, 19.5, -10.5, 26.6, 21.2, 'od', 0.2, 0.3, axis='x', upto=1)
        # firing pedal with its cable
        with k.at((-9.4, 22.0, 19.9), R('y', 28)): k.box(-5.2, -2.0, 0.5, 0.6, 2.0, 1.1, 'steel', 0.15, 0.5, upto=1)
        # range setter's side (right): data box with two knobs and a small wheel
        k.pipe([(-21.7, -17.4, 21.5), (-21.7, -17.4, 41.0)], 0, 'od', steps=1, sec=G.rounded(G.rect(-1.3, -1.1, 1.3, 1.1), 0.4, 1), up=(0, 1, 0), upto=2)
        k.box(-25.6, -21.4, 38.6, -20.2, -14.3, 45.6, 'od', 0.4, 0.8, axis='y', upto=3)
        with k.at((-25.6, -17.6, 42.2), R('z', 180)), k.use(td=1.6): k.box(-0.1, -2.9, -1.5, 0.15, 2.9, 2.8, 'plate', 0.05, 0.2, axis='x', upto=1); k.turn([(-0.1, 0.9), (1.2, 0.9), (1.4, 0.7), (1.4, 0)], 'black', 9, c=(0, -1.8, -2.6), upto=0); k.turn([(-0.1, 0.9), (1.2, 0.9), (1.4, 0.7), (1.4, 0)], 'black', 9, c=(0, 1.8, -2.6), upto=0)
        with k.use(wear=0.8): handwheel(k, (-23.2, -23.4, 41.0), 3.8, R('z', 180))
        # carrying rails low on the cheeks, tool roll, canvas bag for spent links
        for y in S: k.pipe([(13.4, y * 11.8, 29.0), (17.0, y * 11.8, 29.2), (17.8, y * 11.8, 30.4), (17.8, y * 11.8, 38.6), (16.8, y * 11.8, 39.7), (12.9, y * 11.8, 39.6)], 0.5, 'od', 5, steps=1, upto=0)
        k.box(-6.0, -20.6, 22.0, 4.0, -14.6, 25.0, 'canvas', 0.7, 1.0, axis='y', upto=2)


def base(k):
    """the platform on the ground: drum with the race, front arm with the tow eye, two rear arms, three screw jacks, wheels swung up flat"""
    with k.use(mud=8.0, wear=1.0, rust=0.6, dust=1.2):
        k.turn([(4.6, 0), (4.6, 13.0), (5.2, 13.8), (13.8, 15.4), (15.0, 18.6), (17.7, 18.6), (17.7, 0)], 'od', 30, axis='z')
        for x, y in ringpts(5, 17.6, 0): k.bolt((x, y, 14.7), (0, 0, -1), 0.55, 0.4, 'steel', 'hex')
        # arms
        k.ext(G.rounded([(12.0, -5.4), (40.0, -3.4), (49.0, -3.0), (49.0, 3.0), (40.0, 3.4), (12.0, 5.4)], 0.6, 1), 7.6, 13.8, 'od', 'z', 0.4)
        k.box(16, -2.6, 13.6, 38, 2.6, 14.4, 'od', 0.2, 0.4, axis='x', upto=1)
        jack(k, 46.0, 0.0, 10.8, 40)
        k.ext(G.rounded([(49.0, -2.6), (56.0, -1.6), (56.0, 1.6), (49.0, 2.6)], 0.4, 1), 9.2, 12.0, 'od', 'z', 0.3, upto=2); k.torus(2.5, 0.75, 'park', 'z', (58.6, 0, 10.6), n=14, upto=2)
        for s in S:
            with side(k, s), k.inst('arm'):
                with k.at((0, 0, 0), R('z', 138)):
                    k.ext(G.rounded([(12.0, -4.8), (38.0, -3.2), (47.5, -2.9), (47.5, 2.9), (38.0, 3.2), (12.0, 4.8)], 0.6, 1), 7.6, 13.6, 'od', 'z', 0.4)
                    jack(k, 44.5, 0.0, 10.8, -30)
                    k.box(20, -4.6, 9.4, 26, -3.6, 12.2, 'od', 0.2, 0.3, upto=1); k.pipe([(28, 3.7, 12.0), (28, 5.0, 12.6), (35, 4.6, 12.6), (35, 3.3, 12.0)], 0.4, 'park', 3, steps=1, upto=0)
                # axle arm and the wheel, swung up until it lies nearly flat; travel lock
                k.pipe([(1.0, 14.0, 10.0), (-1.0, 25.0, 9.6), (-2.0, 37.0, 11.0)], 0, 'od', steps=2, sec=G.rounded(G.rect(-2.3, -2.0, 2.3, 2.0), 0.5, 1), up=(0, 0, 1), upto=3)
                k.box(-6.0, 16.0, 7.0, 6.0, 20.0, 13.2, 'od', 0.4, 0.6, axis='x', upto=2); k.rod((-6.8, 18.0, 10.0), (6.8, 18.0, 10.0), 0.9, 'steel', n=8, bev=0.15, upto=0)
                with k.at((-2.0, 40.0, 11.6), R('x', 78)): wheel(k, road=True)
                k.pipe([(5.0, 19.5, 12.6), (7.6, 24.0, 14.4), (7.0, 29.0, 14.2), (2.5, 33.0, 12.4)], 0.5, 'steel', 5, steps=1, upto=0)
        # traverse lock and cable clips on the drum
        with k.at((0, 0, 0), R('z', 60)): k.box(15.5, -1.6, 9.0, 19.0, 1.6, 13.0, 'od', 0.3, 0.4, axis='z', upto=1); k.rod((18.0, 0, 12.6), (18.0, 0, 15.6), 0.5, 'steel', n=7, upto=0)


LETTERS = [dict(o=(x, s * 24.76, -4.4), u=(u, 0, 0), v=(0, 0, 5.6), lines=['23 ММ', '50 ШТ', '7-83'], hs=(1.5, 1.1, 0.8), color=(0.68, 0.66, 0.56), t=0.3, bridge=False, px=60) for s, x, u in ((-1, -4.2, 6.4), (1, 2.2, -6.4))]


def bent(R_, t, x0, x1, drop, half=1):
    """warp for a wreck: the barrel of one half (y > 0 for half 1) sags from x0 on, in the guns' frame (R_, t)"""
    def f(V):
        L = (V - t) @ R_; k = (L[:, 0] > x0) & (L[:, 1] * half > 0); u = np.clip((L[k, 0] - x0) / (x1 - x0), 0, 1.1); L[k, 2] -= drop * u ** 2; L[k, 1] += half * drop * 0.6 * u ** 2; return L @ R_.T + t
    return f


def wreck(k):
    """knocked out and burnt: mount off its race and leaning, guns drooping, one barrel bent, one ammunition box torn off"""
    k.burnt = True; k.ns = 'b'; base(k); k.ns = ''; Rm = R('z', 28) @ R('x', 6) @ R('y', 3); tm = np.array([1.5, -2.0, -0.6])
    with k.at(tm, Rm): mount(k)
    Rg = Rm @ R('y', 13); tg = Rm @ np.array([0, 0, TZ]) + tm; k.warp = bent(Rg, tg, 26.0, 88.0, 13.0)
    with k.at(tg, Rg): guns(k); belt(k, (-1,))
    k.warp = None
    with k.at((-2.0, 66.0, 9.8), R('z', 40) @ R('x', 90)), k.at((0, -20.0, 0)): belt(k, (1,))
