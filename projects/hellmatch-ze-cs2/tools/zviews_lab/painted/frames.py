"""The 14 zombie view frames, each a function filling a Canvas."""
import math
import numpy as np
from engine import V, nrm, rot, sstep, noise, fbm, ridged
import parts as P


# ------------------------------------------------------------------ imp claw (ZIMP)
def imp_arm(cv, elbow, wrist, F, U, s, seed, chev=7, mirror=False, nudge=(0, 0), **hand):
    """forearm through the elbow points (x, y, z, r) into the wrist, then the hand; mirror = the left arm, given
    in right-arm coordinates; nudge (dx, dy) moves the wrist and the last elbow point (in right-arm coordinates) so the
    two arms of a pair are never exact mirror images"""
    if nudge != (0, 0):
        wrist = (wrist[0] + nudge[0], wrist[1] + nudge[1], *wrist[2:])
        elbow = [list(p) for p in elbow]
        elbow[-1] = [elbow[-1][0] + nudge[0] * 0.6, elbow[-1][1] + nudge[1] * 0.6, *elbow[-1][2:]]
    if mirror:
        elbow = [[320 - p[0], *p[1:]] for p in elbow]
        wrist = (320 - wrist[0], *wrist[1:]); F = (-F[0], *F[1:]); U = (-U[0], *U[1:])
        hand['left'] = True
    F = nrm(F)
    sc = s * P.persp(wrist[2])
    w0 = V(*wrist) - F * 6 * sc
    P.imp_forearm(cv, list(elbow) + [[*w0, 7.8 * sc]], seed, chev=chev)
    P.imp_hand(cv, wrist, F, U, s=s, seed=seed * 100, **hand)


def zimp(cv, f):
    if f == 'A':      # idle: claw low right, fingers half curled, back of the hand to us
        imp_arm(cv, [[330, 252, 95, 42], [290, 206, 55, 27]], (250, 174, 26), (-0.5, -0.86, 0.05),
                (0.9, -0.3, 0.3), 1.8, 1, curl=(0.42, 0.55, 0.45), fingers_len=0.88, claw=1.15, spread=1.2)
    elif f == 'B':    # wind-up: arm raised high on the right, claws cocked back and hooked
        imp_arm(cv, [[322, 262, 95, 36], [300, 186, 50, 22]], (270, 118, 20), (-0.2, -0.97, -0.1),
                (0.92, -0.2, 0.35), 1.7, 2, curl=(0.5, 0.6, 0.5), claw=1.15, spread=1.3)
    elif f == 'C':    # swipe: arm slashing across, hand open and flat, claws raking left
        imp_arm(cv, [[338, 240, 95, 38], [252, 180, 55, 24], [196, 148, 35, 17]], (150, 128, 24),
                (-0.97, -0.2, 0.0), (0.05, -0.55, 0.85), 1.75, 3, chev=9, curl=(0.15, 0.3, 0.3), claw=1.2,
                spread=1.5)
    else:             # follow-through: claw dragged down to the lower left
        imp_arm(cv, [[334, 246, 95, 42], [232, 206, 60, 27], [150, 172, 38, 19]], (104, 158, 26),
                (-0.96, -0.12, 0.1), (0.05, -0.95, -0.25), 1.75, 4, chev=9, curl=(0.6, 0.8, 0.6), claw=1.1,
                spread=1.2)
    cv.idle = (f == 'A')


# ------------------------------------------------------------------ imp fireball (ZIMF)
def zimf(cv, f):
    for m in (False, True):
        sd = 7 + (5 if m else 0)
        nd = (-4, 3) if m else (0, 0)          # the left hand sits a little lower and further out
        if f == 'A':      # idle: hands cupped low around a small ball of fire
            imp_arm(cv, [[300, 252, 95, 40], [252, 210, 55, 26]], (236, 182, 26), (-0.64, -0.68, 0.15),
                    (0.85, -0.25, 0.3), 1.6, sd, mirror=m, nudge=nd, curl=(0.45, 0.6, 0.5), spread=1.1, claw=1.0)
        elif f == 'B':    # conjure: hands raised and apart, the fireball blazing between them
            imp_arm(cv, [[306, 256, 95, 40], [262, 206, 55, 26]], (226, 166, 24), (-0.42, -0.88, 0.1),
                    (0.9, -0.2, 0.3), 1.65, sd, mirror=m, nudge=nd, curl=(0.3, 0.45, 0.4), spread=1.45, claw=1.1)
        else:             # release: hands thrust forward and open, the ball flying off
            imp_arm(cv, [[300, 260, 95, 40], [250, 208, 55, 26]], (232, 172, 20), (-0.22, -0.97, -0.1),
                    (0.85, -0.1, 0.5), 1.55, sd, mirror=m, nudge=nd, curl=(0.25, 0.3, 0.3), spread=1.5, claw=1.15,
                    fingers_len=0.9)
    if f == 'A':
        P.fireball(cv, (160, 147, 40), 8, 1, hot=1.0, light=1.0)
    elif f == 'B':
        P.fireball(cv, (160, 124, 40), 15, 2, hot=1.1, light=1.6)
    else:
        P.fireball(cv, (160, 92, 0), 6, 3, hot=1.0, light=0.5)
    cv.idle = (f == 'A')


# ------------------------------------------------------------------ flesh worm jaws (ZDMN)
# Looking out through our own star mouth (SARGF): lip lobes of different sizes grow in from the screen edges, their red
# palate sides and ragged teeth toward us, pink skin rolling over their outer rims. No two lobes alike, none evenly
# spaced, the two sides never mirror images.
def zdmn(cv, f):
    # 16 Dec 2026: drawn by worm_maw.py (one continuous wet maw: rim, petals, throat, teeth rows); the old lobe
    # layout below is kept unreachable for reference
    import worm_maw
    return worm_maw.zdmn(cv, f)


def zdmn_old(cv, f):
    cv.oval = True
    if f == 'A':      # idle: the lower lip at rest, three petals of it rising, feelers twitching at the sides
        P.maw(cv, [(-4, 240), (34, 204), (70, 190), (150, 186), (244, 189), (290, 202), (324, 236)],
              [(84, 38, 34, 0.3), (160, 52, 40, -0.1), (242, 34, 30, -0.4)], 500)
        P.feeler(cv, [[22, 214, 44, 3.8], [14, 182, 40, 3.0], [28, 156, 34, 2.2], [20, 138, 30, 1.4],
                      [32, 130, 28, 0.5]], 520, twigs=((0.35, 1, 9), (0.62, -1, 6)))
        P.feeler(cv, [[300, 214, 44, 3.4], [308, 188, 40, 2.7], [294, 166, 34, 2.0], [302, 148, 30, 1.2],
                      [292, 142, 28, 0.5]], 530, twigs=((0.42, -1, 7),))
        cv.idle = True
    elif f == 'B':    # open: the mouth gapes, petals pulled back top and bottom
        P.maw(cv, [(-4, 244), (34, 208), (70, 194), (160, 194), (250, 192), (288, 204), (324, 240)],
              [(80, 32, 34, 0.3), (164, 42, 42, -0.2), (248, 30, 30, -0.3)], 600)
        P.maw(cv, [(-4, -60), (40, -16), (90, 8), (190, 6), (262, 0), (324, -50)],
              [(112, 34, 40, -0.2), (212, 28, 36, 0.3)], 640, up=True)
        P.feeler(cv, [[18, 214, 44, 3.9], [8, 172, 40, 3.1], [24, 132, 34, 2.3], [12, 102, 30, 1.4],
                      [28, 88, 28, 0.5]], 620, twigs=((0.3, 1, 10), (0.55, -1, 8), (0.78, 1, 5)))
        P.feeler(cv, [[302, 214, 44, 3.5], [311, 176, 40, 2.8], [296, 140, 34, 2.1], [308, 114, 30, 1.2],
                      [294, 104, 28, 0.5]], 630, twigs=((0.34, -1, 8), (0.62, 1, 7)))
    elif f == 'C':    # bite: the petals snap together across the middle, teeth interlocking
        P.maw(cv, [(-4, 240), (30, 196), (70, 174), (160, 168), (250, 172), (290, 192), (324, 236)],
              [(76, 54, 36, 0.3), (160, 68, 40, -0.1), (246, 52, 34, -0.3)], 700)
        P.maw(cv, [(-4, -60), (36, -6), (90, 30), (200, 30), (270, 18), (324, -50)],
              [(116, 60, 40, -0.2), (206, 56, 38, 0.25)], 740, up=True)
    else:             # lunge (held): petals peeled back to the edges, feelers whipping forward, middle clear
        P.maw(cv, [(-4, 214), (40, 192), (80, 196), (160, 204), (240, 197), (282, 190), (324, 212)],
              [(56, 22, 28, 0.5), (266, 20, 26, -0.5)], 800, rim=8.0)
        P.maw(cv, [(-4, -30), (40, -2), (80, -2), (160, -6), (240, -2), (280, 0), (324, -28)],
              [(62, 18, 28, 0.4), (258, 20, 28, -0.4)], 840, up=True, rim=8.0)
        P.feeler(cv, [[22, 214, 54, 3.9], [18, 160, 48, 3.0], [44, 120, 40, 2.1], [72, 102, 34, 1.3],
                      [96, 108, 30, 0.5]], 820, twigs=((0.35, 1, 9), (0.6, -1, 8)))
        P.feeler(cv, [[298, 214, 54, 3.5], [304, 166, 48, 2.7], [280, 126, 40, 1.9], [252, 98, 34, 1.2],
                      [230, 94, 30, 0.5]], 830, twigs=((0.4, -1, 8),))


# ------------------------------------------------------------------ deadflare (ZSKL)
def zskl(cv, f):
    cv.oval = True
    win = cv.window(0, 0, 320, 200)
    sl, X, Y = win
    if f == 'A':
        R, cy, hot, fh = 104, 240, 0.95, 46
    elif f == 'B':
        R, cy, hot, fh = 108, 236, 1.08, 60
    else:             # dash: the same orb and legs as B (the skull does not move in its own view), fire streaming
        R, cy, hot, fh = 108, 236, 1.1, 0
    cx = 160
    P.orb(cv, (cx, cy, 0), R, 900, glow={'A': 0.0, 'B': 0.6}.get(f, 0.75))
    # the orb's outline: flames rise from behind it, strongest at the sides
    top = cy - np.sqrt(np.maximum(R * R - (X - cx) ** 2, 0))
    top = np.where(np.abs(X - cx) < R, top, 200 + (np.abs(X - cx) - R) * 0.3)
    side = sstep(18, 95, np.abs(X - cx))
    if f in 'AB':
        H = fh * (0.35 + 0.95 * side)
        ov = np.hypot((X - 160) / 157.0, (Y - 100) / 175.0)
        P.flame_sheet(cv, win, top + 10, H, 910 + ord(f), z=-20, hot=hot, cell=4.5,
                      wmask=(0.55 + 0.6 * side) * (0.55 + 0.45 * sstep(1.0, 0.88, ov)), lean=0.0)
        for sx in (-1, 1):
            cv.lights.append(((cx + sx * R * 0.95, cy - R * 0.75, 60), (1.1 * hot, 0.72 * hot, 0.35 * hot), 75))
        cv.lights.append(((cx, cy - R - 40, 30), (0.4 * hot, 0.2 * hot, 0.05), 90))
        cv.shade_kw = dict(key_col=(0.78, 0.72, 0.64), amb=0.16)
        legs = [[[74, 214, 60, 7.5], [52, 188, 56, 6.0], [38, 168, 52, 4.4], [42, 152, 50, 2.6], [55, 148, 50, 0.6]],
                [[248, 214, 60, 7.0], [266, 190, 56, 5.6], [282, 172, 52, 4.0], [279, 157, 50, 2.4],
                 [267, 153, 50, 0.6]]]
    else:
        import skull_fire as SF       # the dash fire (skull_fire.py): B's flames blown back, streaming down the sides
        SF.side_streams(cv, 930, z=-20, hot=hot)
        SF.crown_blowback(cv, (cx, cy), R, 940, z=-10, hot=hot)
        for sx in (-1, 1):
            cv.lights.append(((cx + sx * R * 0.95, cy - R * 0.75, 60), (1.2, 0.78, 0.36), 80))
            cv.lights.append(((cx + sx * 150, 60, 40), (0.5, 0.3, 0.1), 110))
        cv.lights.append(((cx, cy - R - 60, 30), (0.45, 0.24, 0.06), 100))
        cv.shade_kw = dict(key_col=(0.78, 0.72, 0.64), amb=0.16)
        legs = [[[74, 214, 60, 7.5], [52, 188, 56, 6.0], [38, 168, 52, 4.4], [42, 152, 50, 2.6], [55, 148, 50, 0.6]],
                [[248, 214, 60, 7.0], [266, 190, 56, 5.6], [282, 172, 52, 4.0], [279, 157, 50, 2.4],
                 [267, 153, 50, 0.6]]]
    for i, lp in enumerate(legs):
        P.leg(cv, lp, 950 + i)
    cv.idle = (f == 'A')


FRAMES = {'ZIMP': ('ABCD', zimp), 'ZIMF': ('ABC', zimf), 'ZDMN': ('ABCD', zdmn), 'ZSKL': ('ABC', zskl)}
