"""Poses and scenes of the 14 frames. Positions are given in Doom screen terms: P(px, py, depth)."""
import math
from mathutils import Vector
import zvlib as Z
from zvlib import P, V
import imp_arm as IMP
import worm as WRM
import skull as SKL

ALL = ['ZIMPA', 'ZIMPB', 'ZIMPC', 'ZIMPD', 'ZIMFA', 'ZIMFB', 'ZIMFC',
       'ZDMNA', 'ZDMNB', 'ZDMNC', 'ZDMND', 'ZSKLA', 'ZSKLB', 'ZSKLC']


def reset():
    IMP.reset_mats()
    WRM.reset_mats()


def d(a, b):
    return (b - a).normalized()


def arm(name, pose, seed):
    h = IMP.Hand(pose, seed)
    return h.objects(name)


# ---------------------------------------------------------------- imp claw
# right arm in from the bottom right; the back of the hand toward the viewer like the Freedoom fist
def imp_pose(wrist, elbow, fwd, up, curl, spread, claw=0.6, scale=1.25, hand=1):
    return dict(elbow=elbow, wrist=wrist, fwd=fwd.normalized(), up=up, hand=hand, curl=curl, spread=spread,
                claw=claw, scale=scale)


def zimpa():        # idle: the claw held up at the lower right, knuckles high, fingers hooked forward and down
    w = P(244, 208, 0.33)
    pose = imp_pose(w, P(256, 330, 0.22), V(-0.3, 0.55, 1.0), V(0.25, -1.0, 0.45),
                    [[0.45, 0.5], [0.75, 0.8, 0.55], [0.7, 0.85, 0.55], [0.75, 0.9, 0.6], [0.8, 0.95, 0.6]],
                    [0, 0.2, 0.05, -0.1, -0.26], claw=0.55, scale=1.35)
    arm('r', pose, 11)
    Z.doom_lights(w + V(-0.05, 0.1, 0.12))


def zimpb():        # wind-up: pulled up and back, fingers splayed wide, wrist cocked
    w = P(252, 118, 0.42)
    pose = imp_pose(w, P(244, 290, 0.26), V(-0.25, 0.1, 1.0), V(0.35, -1.0, -0.1),
                    [[0.1, 0.2], [0.05, 0.2, 0.35], [0.0, 0.2, 0.35], [0.05, 0.25, 0.4], [0.1, 0.3, 0.4]],
                    [0, 0.38, 0.12, -0.2, -0.45], claw=0.7)
    arm('r', pose, 12)
    Z.doom_lights(w + V(-0.03, 0.05, 0.05))


def zimpc():        # swipe: raking right to left across the view, fingers straight, claws leading
    w = P(176, 122, 0.36)
    pose = imp_pose(w, P(262, 300, 0.22), V(-1.0, 0.35, 0.25), V(0.15, -0.55, 1.0),
                    [[0.15, 0.2], [0.12, 0.2, 0.25], [0.1, 0.2, 0.25], [0.15, 0.25, 0.3], [0.2, 0.3, 0.3]],
                    [0, 0.25, 0.08, -0.08, -0.22], claw=0.75)
    arm('r', pose, 13)
    Z.doom_lights(w + V(-0.08, 0.05, 0.0))


def zimpd():        # follow-through: low on the left, fingers closing
    w = P(112, 182, 0.35)
    pose = imp_pose(w, P(212, 320, 0.22), V(-0.9, 0.4, 0.55), V(0.1, -0.6, 1.0),
                    [[0.5, 0.6], [0.7, 0.8, 0.6], [0.75, 0.85, 0.6], [0.8, 0.9, 0.65], [0.85, 0.9, 0.65]],
                    [0, 0.1, 0.02, -0.05, -0.12], claw=0.6)
    arm('r', pose, 14)
    Z.doom_lights(w + V(-0.05, 0.05, 0.05))


# ---------------------------------------------------------------- imp fireball: two hands
def lr_arms(wl, el, fl, ul, wr, er, fr, ur, curl, spread, seed, claw=0.6, scale=1.2):
    arm('l', imp_pose(wl, el, fl, ul, curl, spread, claw, scale, hand=-1), seed)
    arm('r', imp_pose(wr, er, fr, ur, curl, spread, claw, scale, hand=1), seed + 1)


def zimfa():        # cupped hands low in the middle, palms up and in, an ember starting between them
    lr_arms(P(104, 214, 0.34), P(52, 330, 0.22), V(0.3, 0.8, 1.0), V(-1.0, -0.2, -0.35),
            P(216, 214, 0.34), P(268, 330, 0.22), V(-0.3, 0.8, 1.0), V(1.0, -0.2, -0.35),
            [[0.35, 0.45], [0.5, 0.6, 0.45], [0.55, 0.65, 0.45], [0.6, 0.7, 0.5], [0.65, 0.75, 0.5]],
            [0, 0.12, 0.03, -0.06, -0.15], 21)
    IMP.fireball(P(160, 160, 0.42), 0.012, 3, power=0.6)
    Z.doom_lights(P(160, 170, 0.4), key=0.8)


def zimfb():        # the fireball blazing, held up between the claws
    c = P(160, 100, 0.46)
    lr_arms(P(100, 178, 0.38), P(52, 320, 0.22), V(0.35, 0.3, 1.0), V(-1.0, -0.2, -0.1),
            P(220, 178, 0.38), P(268, 320, 0.22), V(-0.35, 0.3, 1.0), V(1.0, -0.2, -0.1),
            [[0.3, 0.4], [0.35, 0.45, 0.4], [0.35, 0.5, 0.4], [0.4, 0.55, 0.45], [0.45, 0.6, 0.45]],
            [0, 0.25, 0.06, -0.12, -0.3], 23)
    IMP.fireball(c, 0.045, 5, power=1.0)
    Z.doom_lights(c, key=0.6)


def zimfc():        # release: the fireball shot away, hands thrust forward and apart, fingers flung open
    lr_arms(P(86, 150, 0.38), P(40, 320, 0.22), V(0.2, 1.0, 0.45), V(-0.5, -0.1, 1.0),
            P(234, 150, 0.38), P(280, 320, 0.22), V(-0.2, 1.0, 0.45), V(0.5, -0.1, 1.0),
            [[0.05, 0.1], [0.0, 0.1, 0.2], [0.0, 0.1, 0.2], [0.05, 0.15, 0.25], [0.1, 0.2, 0.25]],
            [0, 0.3, 0.08, -0.15, -0.36], 25, claw=0.7)
    IMP.fireball(P(160, 74, 1.1), 0.06, 7, power=1.0)
    Z.doom_lights(P(160, 140, 0.4), key=0.8)


# ---------------------------------------------------------------- flesh worm mouth
def star(cx, cy, angles, root_r, mid_r, tip_r, droot=0.11, dtip=0.36, width=0.075, seed=31, sq=1.0, ring=None):
    """ring: (screen radius, depth, tube radius m, arc start deg, arc end deg) of the lip roll"""
    lobes = []
    for k, a in enumerate(angles):
        ex, ey = math.cos(math.radians(a)), -math.sin(math.radians(a)) * sq
        root = P(cx + ex * root_r, cy + ey * root_r, droot)
        dm = droot * 0.45 + dtip * 0.55
        mid = P(cx + ex * mid_r, cy + ey * mid_r, dm)
        tip = P(cx + ex * tip_r, cy + ey * tip_r, dtip)
        w = width * (0.85 + 0.3 * ((k * 0.618) % 1))
        lobes.append(WRM.Lobe(root, mid, tip, w, P(cx, cy, dm)))
    rg = None
    if ring:
        rr, rd, rt, a0, a1 = ring
        n = max(6, int(abs(a1 - a0) / 12))
        pts = [P(cx + math.cos(math.radians(a)) * rr, cy - math.sin(math.radians(a)) * rr * sq, rd)
               for a in [a0 + (a1 - a0) * i / n for i in range(n + 1)]]
        rg = (pts, rt)
    WRM.Mouth(lobes, seed, ring=rg, axis=P(cx, cy, 1.0)).objects('mouth')


def side_feelers(y0, top, seed, depth=0.34):
    specs = []
    for sx, dx in ((26, 1), (294, -1)):
        root = P(sx, y0, depth)
        tgt = P(sx + dx * 14, top, depth)
        specs.append((root, tgt - root, (tgt - root).length * 1.1, 0.0055))
        root2 = P(sx + dx * 22, y0 + 10, depth * 0.9)
        tgt2 = P(sx + dx * 34, top + 25, depth * 0.9)
        specs.append((root2, tgt2 - root2, (tgt2 - root2).length * 1.05, 0.0045))
    WRM.feelers_object(specs, seed)


def worm_lights(t):
    Z.doom_lights(t, key=0.7, fill=0.8, rim=0.8)
    Z.light('POINT', V(0, 0.05, 0.0), t, 0.6, (1.0, 0.7, 0.6), 0.1, 'eye')     # faint light from the viewer


def zdmna():        # idle: the lower jaws lean in from below
    star(160, 134, [228, 270, 312], 170, 92, 10, droot=0.15, dtip=0.34, width=0.1, seed=31)
    side_feelers(215, 132, 41)
    worm_lights(P(160, 150, 0.3))


def zdmnb():        # open: lobes gaping top and bottom
    star(160, 100, [40, 90, 140, 228, 270, 312], 200, 175, 88, width=0.11, seed=33, ring=(178, 0.16, 0.045, 0, 360))
    side_feelers(205, 60, 43)
    worm_lights(P(160, 100, 0.3))


def zdmnc():        # bite: snapped shut toward the middle
    star(160, 104, [40, 90, 140, 228, 270, 312], 200, 150, 12, width=0.12, seed=35, dtip=0.32, ring=(160, 0.17, 0.05, 0, 360))
    side_feelers(205, 80, 45)
    worm_lights(P(160, 100, 0.3))


def zdmnd():        # lunge: peeled right back to the edges, the middle clear
    star(160, 100, [42, 90, 138, 228, 270, 312], 215, 205, 128, width=0.11, seed=37, droot=0.09, dtip=0.3, ring=(200, 0.13, 0.045, 0, 360))
    worm_lights(P(160, 100, 0.25))


# ---------------------------------------------------------------- deadflare
def skl_scene(orb_c, R, banks, legs_l, spark_pts=(), fold=1.0, seed=51, key=1.0, fire=1.0):
    SKL.orb(orb_c, R, seed, fold)
    specs = []
    for side in (-1, 1):
        for pts in legs_l:
            specs.append([V(side * p.x, p.y, p.z) for p in pts])
    SKL.legs(specs, seed + 1)
    allspecs = []
    for b in banks:
        allspecs += SKL.bank(*b)
    SKL.tongue_bank(allspecs, seed + 7, fire)
    for sx in (-1, 1):       # the fire's light on the orb
        Z.light('POINT', orb_c + V(sx * R * 0.8, -R * 0.4, R * 0.75), orb_c, 6 * fire, (1.0, 0.55, 0.2), 0.15, 'firelight')
    if spark_pts:
        SKL.sparks(spark_pts, 0.002, seed + 3)
    Z.doom_lights(orb_c + V(0, 0, R), key=0.45 * key, fill=0.5, rim=0.3)


def leg_pts(px0, py0, px1, py1, d):
    a, b = P(px0, py0, d), P(px1, py1, d * 0.95)
    m = a.lerp(b, 0.5) + V(0, 0, 0.03)
    hook = b + V(0.02 if px1 > 160 else -0.02, 0, -0.035)
    return [a, m, b, hook]


def mirror_banks(bs):
    out = []
    for (x0, x1, yb, h, n, dep, sd, lean) in bs:
        out.append((x0, x1, yb, h, n, dep, sd, lean))
        out.append((320 - x1, 320 - x0, yb, h, n, dep, sd + 50, -lean))
    return out


def zskla():
    c = V(0, 0.95, -0.92)
    banks = mirror_banks([(14, 70, 200, 70, 6, 0.6, 61, -6), (60, 110, 200, 48, 4, 0.62, 62, 4)])
    skl_scene(c, 0.7, banks, [[V(-p.x, p.y, p.z) for p in leg_pts(-150, 230, -120, 150, 0.4)]], seed=51)


def zsklb():        # flare: the fire roars up, sparks
    c = V(0, 0.95, -0.86)
    banks = mirror_banks([(8, 76, 200, 125, 7, 0.6, 63, -10), (56, 118, 196, 80, 5, 0.62, 64, 6)])
    rng = __import__('random').Random(5)
    sp = [P(rng.uniform(30, 290), rng.uniform(60, 150), rng.uniform(0.45, 0.7)) for _ in range(22)]
    skl_scene(c, 0.7, banks, [[V(-p.x, p.y, p.z) for p in leg_pts(-150, 230, -118, 140, 0.4)]], sp, seed=53, fire=1.3)


def zsklc():        # dash: the orb drops, the fire streams back along both sides, middle clear
    c = V(0, 0.95, -1.0)
    banks = mirror_banks([(8, 50, 205, 165, 6, 0.55, 65, -18), (40, 84, 205, 100, 4, 0.55, 66, -10)])
    skl_scene(c, 0.7, banks, [[V(-p.x, p.y, p.z) for p in leg_pts(-150, 240, -126, 170, 0.4)]], seed=55, fire=1.2)


BUILD = {'ZIMPA': zimpa, 'ZIMPB': zimpb, 'ZIMPC': zimpc, 'ZIMPD': zimpd,
         'ZIMFA': zimfa, 'ZIMFB': zimfb, 'ZIMFC': zimfc,
         'ZDMNA': zdmna, 'ZDMNB': zdmnb, 'ZDMNC': zdmnc, 'ZDMND': zdmnd,
         'ZSKLA': zskla, 'ZSKLB': zsklb, 'ZSKLC': zsklc}
