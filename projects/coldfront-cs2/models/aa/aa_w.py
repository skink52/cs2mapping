"""cf_aa_w: towed twin 20 mm of the Rh 202 class. x forward, y left, z up; base and mount: origin on the ground under the traverse axis,
guns and belt: origin on the trunnions, which lie on that axis at z 60. Sizes in README.md. AI-generated (Claude) for skink52."""
import numpy as np
import gunkit as G
from aalib import *

TZ = 60.0; GY = 6.6; MUZZLE = 84.0; EYE = (-30.0, 0.0, 24.0)
C20 = (6.05, 0.64, 0.46, 4.7, 5.2, 0.435, 9.25)          # 20 x 139: case 139 mm, base 29 mm across, round 213 mm
S = (1, -1)


def side(k, s): return k.mirror() if s < 0 else k.at()


def rounds(k, P, x, pitch):
    """20 x 139 rounds in their links along a (y, z) path, bases at x: the light version every open belt uses"""
    q = G.smooth_path(P, 6); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    with k.use(wear=0.7):
        for u in np.arange(pitch / 2, d[-1] - 0.3, pitch):
            with k.at((x, np.interp(u, d, q[:, 0]), np.interp(u, d, q[:, 1]))), k.inst('rd'): k.turn([(0, 0), (0, 0.70), (4.8, 0.66), (5.4, 0.48), (9.3, 0)], 'brass', 5, upto=1, fx=('head',)); k.turn([(1.6, 0.6), (1.7, 0.92), (3.3, 0.92), (3.4, 0.6)], 'park', 4, upto=0)


def gun20(k):
    """one gun, bore on the x axis, belt from +y over the top feeder"""
    with k.use(wear=1.0, oil=0.45, rust=0.10):
        # receiver: long flat tube-in-box body, belt feeder on top, buffered back plate
        k.ext(G.rounded([(-27.0, -3.4), (-1.0, -3.4), (2.6, -2.6), (2.6, 2.4), (-1.0, 2.8), (-27.0, 2.8)], 0.5, 2), -2.55, 2.55, 'park', 'y', 0.3)
        k.turn([(-30.2, 0), (-30.2, 1.5), (-29.7, 2.0), (-28.2, 2.0), (-28.2, 2.4), (-26.9, 2.4)], 'park', 14, c=(0, 0, -0.3), upto=2)
        k.box(-23.8, 2.45, -1.7, -7.0, 2.85, -0.9, 'steel', 0.1, 0, axis='x', upto=0); k.box(-23.8, -2.85, -1.7, -7.0, -2.45, -0.9, 'steel', 0.1, 0, axis='x', upto=0)
        k.ext(G.rounded([(-17.2, 2.6), (-4.6, 2.6), (-4.0, 4.0), (-5.2, 7.2), (-7.4, 8.2), (-14.4, 8.2), (-16.6, 7.2)], [0, 0, 0.6, 0.8, 0.8, 0.8, 0.8], 2), -2.6, 3.3, 'park', 'y', 0.4)
        for x in (-14.0, -11.9, -9.8, -7.7): k.box(x - 0.4, -1.9, 8.1, x + 0.4, 2.4, 8.5, 'park', 0.1, 0, axis='y', upto=0)
        k.box(-15.6, 3.1, 3.4, -5.6, 3.7, 7.0, 'park', 0.15, 0.3, axis='x', upto=1); k.box(-15.0, 3.66, 3.9, -6.2, 3.8, 6.5, 'void', 0, 0, axis='x', upto=1)
        k.turn([(-3.0, 0), (-3.0, 1.15), (-2.7, 1.35), (-2.5, 1.35)], 'steel', 12, axis='y', c=(-14.4, 0, 5.2), upto=0)
        for x, z in ((-25.6, 2.0), (-25.6, -2.4), (-3.0, -2.4)): k.bolt((x, -2.55, z), (0, -1, 0), 0.42, 0.28, 'steel', 'screw')
        k.ext([(-15.6, -3.2), (-8.6, -3.2), (-9.4, -6.6), (-15.0, -6.6)], -2.0, 2.0, 'park', 'y', 0.2, upto=2)
    with k.use(wear=1.1, rust=0.10, heat=0.2):
        # barrel: chamber sleeve with locking lugs, two recoil rods in the forward guide, slim tube, slotted brake
        k.turn([(2.4, 2.2), (3.2, 2.4), (9.6, 2.4), (10.0, 1.75), (26.0, 1.5), (26.3, 1.25), (73.0, 0.98)], 'blue', 14)
        muzzle(k, MUZZLE)



def muzzle(k, x1):
    """muzzle piece: perforated sleeve behind, slim flared cone in front, dark bore"""
    k.turn([(x1 - 13.6, 0.95), (x1 - 13.6, 1.32), (x1 - 13.2, 1.45), (x1 - 7.6, 1.45), (x1 - 7.2, 1.30), (x1 - 0.4, 1.85), (x1, 1.85), (x1, 1.55)], 'park', 12, upto=2); k.turn([(x1, 1.55), (x1 - 6.0, 0.62), (x1 - 6.0, 0)], 'void', 12, upto=1)
    for i in range(2):
        for a in (0, 120, 240): q = a + 30 + 60 * i; y, z = cs(q); k.bolt((x1 - 11.7 + 2.4 * i, 1.38 * y, 1.38 * z), (0, y, z), 0.42, 0.09, 'void', 'screw')


def guns(k):
    with k.use(wear=1.05, rust=0.35, dust=1.0):
        # cradle: a trough under both guns between two side plates, stiffening beads, trunnion drums
        k.ext(G.rounded([(-24.0, -6.4), (17.0, -6.4), (20.6, -4.4), (20.6, -3.5), (-24.0, -3.5)], 0.5, 1), -10.2, 10.2, 'od', 'y', 0.3)
        for s in S:
            with side(k, s), k.inst('plate'):
                k.ext(G.rounded([(-24.0, -6.6), (17.6, -6.6), (21.4, -3.8), (21.4, 0.6), (12.0, 2.6), (6.0, 5.2), (-5.0, 5.2), (-10.0, 2.0), (-24.0, 1.0)], [1, 1, 1, 1, 3, 2, 2, 3, 1], 1), 10.0, 10.9, 'od', 'y', 0.2)
                k.pipe([(-22.0, 11.0, -4.6), (17.0, 11.0, -4.6)], 0, 'od', steps=1, sec=G.rect(-0.45, -0.6, 0.45, 0.6), upto=1)
                k.turn([(10.8, 5.0), (11.3, 5.0), (11.6, 4.7), (11.6, 3.0), (15.0, 3.0), (15.0, 0)], 'od', 20, axis='y', upto=2)
                for q in range(4): x, z = cs(q * 90 + 45); k.bolt((4.0 * x, 11.5, 4.0 * z), (0, 1, 0), 0.45, 0.3, 'steel', 'hex')
                for x in (-17.0, 13.5): k.turn([(10.85, 1.5), (11.1, 1.35), (11.1, 0)], 'od', 12, axis='y', c=(x, 0, -1.8), upto=0)
                # recoil cylinder along the plate, its rod to the barrel guide
                with k.use(oil=0.5): k.turn([(2.0, 0), (2.0, 1.15), (2.4, 1.35), (15.6, 1.35), (16.0, 1.1), (16.0, 0.55), (22.4, 0.55), (22.4, 0)], 'park', 10, c=(0, 12.6, -2.2), upto=1)
                k.box(1.4, 10.8, -3.6, 3.0, 13.6, -0.8, 'od', 0.15, 0.3, axis='x', upto=1); k.box(21.0, 9.6, -3.4, 22.6, 13.6, -1.0, 'od', 0.15, 0.3, axis='y', upto=1)
        # front guide with two bores, rear clamp
        k.ext(G.rounded([(-10.05, -4.4), (10.05, -4.4), (10.05, 1.2), (8.2, 3.2), (-8.2, 3.2), (-10.05, 1.2)], 0.7, 2), 17.4, 19.6, 'od', 'x', 0.3, upto=2)
        # fairing: a boxed green cover round the barrel roots, louvred on top
        k.ext(G.rounded([(-9.9, -4.0), (9.9, -4.0), (9.9, 2.4), (7.6, 5.0), (-7.6, 5.0), (-9.9, 2.4)], 0.8, 2), -3.0, 17.2, 'od', 'x', 0.35, upto=3)
        for x in (3.0, 6.0, 9.0, 12.0): k.box(x - 0.6, -5.6, 4.95, x + 0.6, 5.6, 5.3, 'od', 0.12, 0, axis='y', upto=0)
        for y in (-4.4, 4.4): k.pipe([(1.0, y, 4.9), (1.0, y, 6.0), (6.0, y, 6.0), (6.0, y, 4.9)], 0.3, 'steel', 5, steps=1, upto=0)
        # elevating quadrant under the trough, on the right half
        o, lo = tooth_arc(12.4, 15.4, 16.4, 214, 314, 6.5); k.ext(o, -0.7, 0.7, 'steel', 'y', 0.0, upto=1, lo=lo)
        for a, q in ((220, 7.6), (264, 6.2), (308, 7.0)): x, z = cs(a); k.ext([(q * x - 1.3 * z, q * z + 1.3 * x), (q * x + 1.3 * z, q * z - 1.3 * x), (13.2 * x + 0.8 * z, 13.2 * z - 0.8 * x), (13.2 * x - 0.8 * z, 13.2 * z + 0.8 * x)], -0.5, 0.5, 'od', 'y', 0.1, upto=1)
    for s in S:
        with side(k, s), k.at((0, GY, 0)), k.inst('gun'): gun20(k)
    # periscopic sight: column between the guns, head with the eyepiece at the gunner's eye line, open emergency rings
    with k.use(wear=0.9, rust=0.15, td=1.5):
        k.ext(G.rounded([(5.0, 4.4), (11.5, 4.4), (10.4, 8.5), (6.2, 8.5)], 0.5, 1), -1.7, 1.7, 'od', 'y', 0.25, upto=3)
        k.ext(G.rounded([(-2.6, 7.7), (11.2, 7.7), (13.0, 9.0), (13.0, 12.4), (11.6, 13.6), (0.6, 13.8), (-2.6, 12.0)], 0.7, 2), -2.5, 2.5, 'od', 'y', 0.45, upto=3)
        k.turn([(12.9, 1.8), (14.6, 1.8), (15.0, 1.6), (15.0, 1.4), (14.0, 1.32)], 'park', 16, c=(0, 0, 10.7), upto=1); k.turn([(14.0, 1.36), (14.2, 0)], 'glass', 14, c=(0, 0, 10.7), upto=1)
        with k.at((-2.4, 0, 10.0), R('y', 160)): k.turn([(-0.6, 1.5), (0.4, 1.5), (0.6, 1.25), (1.5, 1.25), (1.7, 1.6), (3.0, 1.85), (3.2, 1.7), (3.2, 1.3), (2.2, 1.2)], 'rubber', 19, upto=1); k.turn([(2.2, 1.24), (2.25, 0)], 'glass', 19, upto=1)
        for s in S: k.turn([(2.4, 1.35), (3.4, 1.3), (3.4, 0)] if s > 0 else [(-3.4, 0), (-3.4, 1.3), (-2.4, 1.35)], 'black', 14, axis='y', c=(8.2, 0, 10.6), upto=1)
        k.box(0.8, 2.45, 8.8, 5.6, 2.62, 12.4, 'plate', 0.05, 0.2, axis='y', upto=0)
        # bracket for the open sight: two uprights, lamp, ring
        for y in (-1.3, 1.3): k.pipe([(4.2, y, 13.6), (4.2, y, 18.2), (4.2, y * 0.35, 19.6)], 0, 'park', steps=1, sec=G.rect(-0.28, -0.5, 0.28, 0.5), up=(1, 0, 0), upto=2)
        k.box(3.4, -1.9, 13.5, 5.0, 1.9, 14.2, 'park', 0.15, 0.2, axis='y', upto=1); k.box(3.6, -0.65, 19.0, 4.8, 0.6, 20.0, 'park', 0.12, 0.2, axis='z', upto=1)
        box_sight(k, 4.2, 24.0, 5.2, 4.0)


def box_sight(k, x, z, w, h, mat='black'):
    """the western open sight: a rounded rectangular frame with a speed ring and a cross with an open middle"""
    p = G.rounded(G.rect(-w, -h, w, h), 1.6, 3); q = np.vstack([p, p[:1]]); m = len(q) // 2
    for a in (q[:m + 1], q[m:]): k.pipe(np.column_stack([np.full(len(a), x), a[:, 0], z + a[:, 1]]), 0.21, mat, 5, steps=1, caps=False, upto=2)
    with k.at((x, 0, z)):
        with k.at((0, 0, 0), R('z', 90)): k.torus(2.1, 0.12, mat, 'y', n=22, m=(4, 3, 3, 3)[k.lod], upto=1)
        for a, b, r0, r1 in ((1, 0, 0.6, w), (-1, 0, 0.6, w), (0, 1, 0.6, h), (0, -1, 0.6, h)): k.rod((0, a * r0, b * r0), (0, a * r1, b * r1), 0.09, mat, n=4, caps=False, upto=1)


def belt(k, sides=S):
    """the last stretch of both belts: from the trunnion drums over a guide into the feeders (moves with the guns)"""
    for s in sides:
        with side(k, s), k.inst('belt'):
            with k.use(wear=1.0, rust=0.2):
                for x in (-16.2, -5.4): k.ext(G.rounded([(9.54, 3.0), (12.26, 1.0), (14.30, 1.0), (14.30, 6.0), (12.12, 9.2), (9.40, 8.0)], [0.4, 0.8, 0.6, 2.0, 1.2, 0.4], 1), x - 0.2, x + 0.2, 'od', 'x', 0.08, upto=3)
                k.ext([(9.54, 3.0), (11.44, 3.6), (12.66, 2.2), (14.30, 1.6), (14.30, 1.2), (12.53, 1.8), (11.30, 3.1), (9.54, 2.5)], -16.0, -5.6, 'park', 'x', 0.05, upto=2)
                for x in (-14.6, -7.0): k.pipe([(x, 9.67, 8.0), (x, 11.58, 8.5), (x, 13.07, 6.6), (x, 14.16, 4.4)], 0, 'park', steps=2, sec=G.rect(-0.35, -0.12, 0.35, 0.12), up=(1, 0, 0), upto=1)
            rounds(k, [(9.67, 5.0), (10.90, 5.6), (12.1, 5.0), (12.9, 3.4), (13.4, 1.8)], -15.4, 1.75)


def mount(k):
    """traversing part: ring, forked carriage, long ammunition boxes with open belts to the trunnions, power unit in front, gunner's seat with controls behind"""
    with k.use(wear=1.0, rust=0.45, dust=1.5, mud=16.0):
        k.turn([(17.6, 0), (17.6, 19.4), (18.1, 20.0), (21.4, 20.0), (21.8, 19.5), (21.8, 0)], 'od', 28, axis='z')
        for x, y in ringpts(8, 18.6, 22.5): k.bolt((x, y, 21.8), (0, 0, 1), 0.55, 0.45, 'steel', 'hex')
        # fork: cross box on the ring, two arms leaning back
        k.ext(G.rounded([(-10.5, 21.45), (10.5, 21.45), (9.4, 27.0), (-9.4, 27.0)], 0.8, 1), -18.4, 18.4, 'od', 'y', 0.4)
        for s in S:
            with side(k, s), k.inst('arm'):
                a = G.rounded([(-10.5, 21.8), (10.5, 21.8), (9.0, 34.0), (6.6, 58.0), (5.0, 65.0), (-5.0, 65.0), (-6.6, 58.0), (-9.8, 34.0)], [0, 0, 4, 4, 3.4, 3.4, 4, 4], 2)
                k.ext(a, 15.4, 19.0, 'od', 'y', 0.5)
                k.ext(G.rounded([(-6.2, 31.0), (5.8, 31.0), (4.0, 50.0), (-4.4, 50.0)], 1.4, 2), 15.1, 15.5, 'od', 'y', 0.12, upto=0)
                k.turn([(14.6, 3.1), (14.6, 4.0), (14.9, 4.4), (15.6, 4.4)], 'od', 14, axis='y', c=(0, 0, 60), upto=1); k.turn([(18.8, 0), (18.8, 5.4), (19.6, 5.4), (20.0, 5.0), (20.0, 0)], 'od', 16, axis='y', c=(0, 0, 60), upto=2)
                for q in range(4): x, z = cs(q * 90 + 45); k.bolt((4.4 * x, 19.9, 60 + 4.4 * z), (0, 1, 0), 0.42, 0.26, 'steel', 'screw')
                # ammunition box: long and low along the flank, flat lid with a pressed cross, latches, handles
                k.ext(G.rounded([(21.2, 28.5), (33.0, 28.5), (33.0, 45.4), (32.0, 46.6), (21.2, 46.6)], [0.8, 0.8, 1.0, 1.0, 0.6], 1), -30.0, 12.5, 'od', 'x', 0.4)
                k.box(-30.4, 20.9, 44.2, 12.9, 33.4, 45.0, 'od', 0.18, 0, axis='x', upto=1)
                for x0, x1 in ((-28.5, -9.5), (-9.5, -28.5)): k.pipe([(x0, 22.6, 46.62 + 0.004 * (x0 + 19)), (x1, 31.4, 46.62 + 0.004 * (x0 + 19))], 0, 'od', steps=1, sec=G.rect(-0.45, -0.2, 0.45, 0.25), up=(0, 0, 1), upto=0)
                for x in (-22.0, -8.0, 6.0): k.box(x - 0.8, 32.8, 30.0, x + 0.8, 33.45, 43.4, 'od', 0.2, 0, axis='z', upto=1)
                for x in (-24.0, 3.0): k.box(x - 0.8, 33.0, 42.6, x + 0.8, 34.0, 46.4, 'steel', 0.12, 0, axis='z', upto=0)
                for x, d in ((12.5, 1), (-30.0, -1)): k.pipe([(x - 0.2 * d, 24.0, 38.0), (x + 1.5 * d, 24.0, 38.0), (x + 1.5 * d, 30.5, 38.0), (x - 0.2 * d, 30.5, 38.0)], 0.4, 'od', 6, steps=1, upto=0)
                for x in (-9.0, 7.0): k.box(x - 1.4, 18.6, 30.0, x + 1.4, 21.6, 34.0, 'od', 0.3, 0, axis='z', upto=1)
                k.box(-6.9, 24.6, 46.0, 5.0, 31.4, 46.9, 'void', 0.0, 0, axis='x', upto=1)
                # open belt: rounds in their links arching from the lid over the arm into the hopper on the trunnion, held by two bowed rails
                P_ = [(28.6, 46.2), (29.8, 52.0), (30.2, 58.0), (28.8, 63.8), (25.4, 67.4), (21.4, 67.6), (18.4, 65.6)]; q_ = G.smooth_path(P_, 6); Q_ = q_[np.linspace(0, len(q_) - 1, 10).round().astype(int)]
                for x in (-6.7, 4.7): k.pipe([(x, y, z) for y, z in Q_], 0, 'park', steps=1, sec=G.rect(-0.18, -0.95, 0.18, 0.95), up=(1, 0, 0), upto=1)
                with k.far(2): k.pipe([(-1.0, y, z) for y, z in P_], 0, 'brass', steps=1, sec=G.rect(-5.2, -0.6, 5.2, 0.6), up=(0, 0.6, 1), upto=3)
                rounds(k, P_, -6.0, 2.1)
                k.ext(G.rounded([(15.45, 61.4), (20.4, 61.4), (20.4, 66.6), (16.7, 66.6), (15.45, 64.6)], 0.5, 1), -7.2, 5.2, 'od', 'x', 0.25, upto=2)
        for s in S:          # painted label field on each box: not mirrored, so its lettering reads right on both sides
            k.box(-6.9, s * 32.96, 33.6, -1.1, s * 33.2, 39.8, 'od', 0.05, 0, axis='y', upto=1)
        # splinter plates on both sides of the gunner's view, control panel on the left one
        for s in S:
            with side(k, s), k.inst('shield'):
                k.ext(G.rounded([(12.6, 44.0), (20.2, 44.0), (21.0, 62.0), (19.0, 67.0), (12.6, 67.0)], [0.8, 0.8, 2.5, 2.5, 1.0], 2), -20.6, -20.0, 'od', 'x', 0.0, upto=3); k.pipe([(-20.2, 16.5, 46.0), (-14.0, 17.0, 44.0), (-8.0, 17.0, 43.0)], 0.6, 'od', 7, steps=1, upto=1)
        k.box(-22.6, 13.4, 50.0, -20.5, 19.4, 58.4, 'od', 0.3, 0.5, axis='z', upto=1)
        for y, z in ((14.8, 56.4), (17.8, 56.4), (16.3, 53.0)): k.turn([(-23.1, 0), (-23.1, 0.7), (-22.5, 0.8)], 'red' if z < 54 else 'black', 10, c=(0, y, z), upto=0)
        # power unit in front: housing with a grille, exhaust can, starter cover, filler cap
        k.box(9.0, -11.0, 22.6, 27.0, 11.0, 37.0, 'od', 0.7, 1.4, axis='y', upto=3); k.box(8.0, -9.0, 21.6, 26.0, 9.0, 23.0, 'od', 0.2, 0.3, axis='y', upto=2)
        for i in range(6): k.box(26.6, -8.6, 25.2 + i * 1.75, 27.5, 3.4, 26.0 + i * 1.75, 'park', 0.15, 0, axis='y', upto=0)
        k.box(26.9, -8.8, 24.8, 27.2, 3.6, 35.6, 'void', 0, 0, axis='y', upto=1)
        k.turn([(26.8, 3.0), (27.8, 3.0), (28.3, 2.6), (28.3, 0)], 'od', 16, c=(0, 7.4, 29.0), upto=1); k.box(28.2, 6.6, 28.4, 29.0, 8.2, 29.6, 'black', 0.15, 0.2, upto=0)
        k.turn([(-8.6, 0), (-8.6, 1.5), (-8.2, 1.9), (4.2, 1.9), (4.6, 1.5), (4.6, 0)], 'park', 14, axis='y', c=(22.6, 0, 38.8), upto=2); k.rod((22.6, 4.4, 38.8), (25.4, 6.4, 38.8), 0.7, 'park', n=8, upto=1)
        k.turn([(36.9, 1.7), (37.9, 1.7), (38.2, 1.4), (38.2, 0)], 'steel', 12, axis='z', c=(13.6, 6.6, 0), upto=1)
        # seat boom, seat, back, foot rests
        k.pipe([(-9.0, 0, 23.0), (-20.0, 0, 21.4), (-46.0, 0, 21.0)], 0, 'od', steps=2, sec=G.rounded(G.rect(-3.4, -1.7, 3.4, 1.7), 0.5, 1), up=(0, 0, 1)); k.box(-47.0, -5.0, 19.2, -34.0, 5.0, 23.0, 'od', 0.3, 0.5, axis='x', upto=2)
        dished_seat(k, (-40.5, 0, 26.0), 16.0, 13.5)
        k.rod((-22.0, -19.0, 20.6), (-22.0, 19.0, 20.6), 0.95, 'od', n=8, bev=0.15, upto=2)
        for s in S:
            with side(k, s), k.inst('foot'): k.ext([(-17.0, 19.4), (-25.0, 19.4), (-26.4, 20.4), (-18.2, 24.6), (-17.0, 24.6)], 9.0, 17.0, 'od', 'y', 0.15, upto=2); [k.pipe([(x, 9.7, z), (x, 16.3, z)], 0, 'od', steps=1, sec=G.rect(-0.3, -0.18, 0.3, 0.18), up=(-0.46, 0, 0.89), upto=0) for x, z in ((-23.6, 21.95), (-20.4, 23.6))]
        # controls: hydraulic control box beside each knee with a grip, emergency elevating wheel left, traversing wheel right
        for s in S:
            with side(k, s), k.inst('ctl'):
                k.pipe([(-9.0, 13.4, 25.0), (-18.0, 13.6, 27.0), (-24.0, 13.6, 33.0)], 0, 'od', steps=2, sec=G.rounded(G.rect(-1.2, -1.4, 1.2, 1.4), 0.4, 1), up=(0, 1, 0), upto=2)
                k.box(-28.4, 11.0, 32.4, -21.6, 16.6, 36.6, 'od', 0.4, 0.7, axis='x', upto=2)
                with k.at((-26.2, 13.6, 36.4), R('y', -14)), k.use(hand=0.5): k.turn([(-0.2, 1.1), (0.5, 1.1), (0.7, 0.7), (1.4, 0.75), (2.4, 0.95), (4.4, 0.85), (5.8, 0.98), (6.3, 0.7), (6.4, 0)], 'black', 8, axis='z', upto=1); k.box(0.7, -0.35, 4.0, 1.4, 0.35, 5.2, 'red', 0.1, 0.15, upto=0)
                k.pipe([(-22.5, 13.8, 32.6), (-19.0, 14.8, 29.0), (-12.0, 15.2, 28.4), (-6.0, 15.0, 28.0)], 0.4, 'black', 6, steps=3, upto=1)
                with k.at((-14.6, 14.6, 40.0)): k.box(-2.2, -1.6, -2.2, 2.2, 1.6, 2.2, 'od', 0.4, 0.6, axis='y', upto=2); k.rod((2.0, 0, 0), (7.2, 1.8, 1.0), 0.8, 'od', n=8, upto=1)
        handwheel(k, (-14.6, 18.2, 40.0), 4.6); handwheel(k, (-14.6, -18.2, 40.0), 4.6, R('z', 180))
        # pinion of the quadrant
        px, pz = 17.8 * cs(305)[0], 60 + 17.8 * cs(305)[1]
        with k.at((px, 0, pz)): k.ext([(x, z) for x, z in tooth_arc(0.3, 1.1, 1.9, 0, 359.9, 36)[0][:-9]], -1.0, 1.0, 'steel', 'y', 0, upto=1, lo=ringpts(5, 1.5))
        k.rod((px, -3.6, pz), (px, 3.6, pz), 0.7, 'steel', n=8, upto=1); k.box(px - 1.6, -3.0, 36.0, px + 3.4, 3.0, 42.6, 'od', 0.35, 0.5, axis='y', upto=2)
        for y in (-2.3, 2.3): k.box(px - 1.4, y - 0.6, 42.0, px + 1.6, y + 0.6, pz + 1.5, 'od', 0.22, 0.6, axis='y', upto=1)


def base(k):
    """three-armed ground platform: long slim legs with screw jacks; the carriage wheels are off, only their stub axles stay"""
    with k.use(mud=8.0, wear=1.0, rust=0.55, dust=1.2):
        k.turn([(5.0, 0), (5.0, 17.0), (5.6, 17.8), (14.0, 17.8), (14.8, 16.8), (15.4, 15.8), (17.4, 15.8), (17.4, 0)], 'od', 26, axis='z')
        for x, y in ringpts(6, 16.8, 30): k.bolt((x, y, 14.6), (0, 0, 1), 0.6, 0.5, 'steel', 'hex')
        for i, a in enumerate((0.0, 125.0, 235.0)):
            with k.at((0, 0, 0), R('z', a)), k.inst('arm'):
                k.ext(G.rounded([(12.0, 6.0), (30.0, 6.6), (55.0, 8.4), (55.0, 12.0), (30.0, 13.6), (12.0, 14.4)], 0.6, 1), -3.3, 3.3, 'od', 'y', 0.4)
                k.ext(G.rounded([(13.0, -5.6), (31.0, -4.0), (31.0, 4.0), (13.0, 5.6)], 0.5, 1), 13.5, 14.3, 'od', 'z', 0.15, upto=1)
                for x in (21.0, 32.0): k.turn([(3.25, 2.2 - x * 0.02), (3.5, 2.0 - x * 0.02), (3.5, 0)], 'od', 10, axis='y', c=(x, 0, 10.4), upto=0)
                jack(k, 54.0, 0.0, 10.2, 65 + 50 * (a > 0), r=2.4, pad=5.8)
                k.pipe([(34.0, 0, 13.0), (34.0, 0, 15.2), (42.0, 0, 14.6), (42.0, 0, 12.4)], 0.42, 'steel', 6, steps=1, upto=0)
        k.ext(G.rounded([(55.0, -2.2), (62.0, -1.4), (62.0, 1.4), (55.0, 2.2)], 0.4, 1), 9.0, 11.4, 'od', 'z', 0.3, upto=2); k.torus(2.6, 0.75, 'park', 'z', (64.4, 0, 10.2), n=14, upto=2)
        for s in S:          # stub axles: the carriage wheels are taken off in action
            with side(k, s), k.inst('stub'):
                k.ext(G.rounded([(-5.5, 13.0), (5.5, 13.0), (4.2, 23.0), (-4.2, 23.0)], 1.0, 1), 5.8, 12.6, 'od', 'z', 0.35, upto=2); k.turn([(22.6, 3.0), (23.6, 3.0), (24.0, 2.2), (27.6, 1.9), (28.0, 1.5), (28.0, 0)], 'od', 10, axis='y', c=(0, 0, 9.2), upto=2)
                for q in range(5): x, z = cs(q * 72 + 18); k.bolt((2.45 * x, 23.5, 9.2 + 2.45 * z), (0, 1, 0), 0.36, 0.9, 'steel', 'hex')


LETTERS = [dict(o=(x, s * 33.2, 34.0), u=(u, 0, 0), v=(0, 0, 5.4), lines=['20 MM', '270 PATR', 'L 3-86'], hs=(1.25, 0.95, 0.7), color=(0.68, 0.66, 0.56), t=0.3, bridge=False, px=60) for s, x, u in ((-1, -6.6, 5.2), (1, -1.4, -5.2))]


def wreck(k):
    """knocked out and burnt: carriage slewed and leaning, guns hanging in their fork with one barrel bent"""
    from aa_e import bent
    k.burnt = True; k.ns = 'b'; base(k); k.ns = ''; Rm = R('z', -34) @ R('x', -5) @ R('y', 4); tm = np.array([1.0, 2.0, -0.8])
    with k.at(tm, Rm): mount(k)
    Rg = Rm @ R('y', 11); tg = Rm @ np.array([0, 0, TZ]) + tm; k.warp = bent(Rg, tg, 24.0, 84.0, 15.0, -1)
    with k.at(tg, Rg): guns(k); belt(k)
    k.warp = None
