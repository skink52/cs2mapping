"""Emplaced and door guns, rebuilt from real dimensions (22 Dec 2026): M2HB .50 cal and M3 tripod, DShK 1938 and its mount in the AA
position, M55 quad .50 (mount + gun part), M60 and PK. They replace p_guns' first versions under the same names, origins, pivots and
muzzle points; MV_GUNS2=0 (see p_guns.specs) brings the old ones back.

Frame: +x muzzle, +y left, +z up. The gun part's origin is the point the script turns it about and the bore is on that axis (z 0; the
door guns z 4, as before). The old guns were not 1 : 1, and the scripts and the map rely on their length, so each weapon is drawn in its
real proportions at the scale its fixed muzzle and butt points give: M2 1.50, DShK 1.94 along / 1.65 across, M60 1.75, PK 1.60.
Kit: mv_gunkit (geometry, LODs), mv_gunmat (materials). AI-generated (Claude) for skink52. Not compiled, not seen in game.
"""
import numpy as np
import geo
import mv_geo as MG
import mv_gunkit as G
import mv_gunmat as M

R = geo.rot
C50 = (5.87, 0.60, 0.42, 4.5, 4.9, 0.375, 8.2)       # .50 BMG at 1.5
LOD_T = [0.0, 45 / 16.0, 110 / 16.0, 240 / 16.0]     # modelio multiplies by 16: switches at about 650, 1,580 and 3,460 u at 1080p


# ---------------------------------------------------------------- M2HB
def m2(k, turret=False):
    """Browning M2 heavy barrel. turret: the M55's gun, no spade grips, no can, back plate with a solenoid"""
    S = (-1, 1)
    with k.use(heat=0.7, wear=0.8):
        k.turn([(8.5, 1.24), (25.4, 1.24), (25.7, 1.42), (27.6, 1.42), (27.9, 1.26), (30, 1.20), (50, 1.03), (62.4, 0.94), (63.5, 0.94), (64, 0.80), (64, 0.42), (59, 0.40)], 'park', 22)
        k.turn([(59.2, 0.0), (59.2, 0.41)][::-1], 'void', 10, upto=1)
        k.jacket(5.0 if k.lod == 3 else 9.2, 23.6, 2.18, 0.80, 8, 5 if turret else 6, 0.66, 'park', hs=16)
        k.turn([(23.5, 2.0), (23.5, 2.34), (24.7, 2.34), (25.1, 2.1), (25.2, 1.2)], 'park', 24)
        k.turn([(7.6, 1.8), (7.6, 2.6), (8.9, 2.6), (9.3, 2.42), (9.4, 2.1)], 'park', 24)
    # receiver: core (hollowed at the feedway), riveted side plates that run on over the trunnion block, bottom plate
    with k.use(oil=0.55, wear=1.1):
        with k.use(td=0.6):
            k.box(-27, -2.05, -4.1, 5.5, 2.05, 0.14, 'park', 0.05, axis='x')
            k.ext([(-27, -2.05), (-7.15, -2.05), (-7.15, -1.2), (1.65, -1.2), (1.65, -2.05), (5.5, -2.05), (5.5, 2.05), (1.65, 2.05), (1.65, 1.2), (-7.15, 1.2), (-7.15, 2.05), (-27, 2.05)], 0.1, 2.1, 'park', 'z', 0, lo=G.rect(-27, -2.05, 5.5, 2.05))
        side = [(-27.1, -4.25), (7.7, -4.25), (7.7, 2.75), (4.4, 2.75), (4.4, 2.15), (1.7, 2.15), (1.7, 0.1), (-7.2, 0.1), (-7.2, 2.15), (-27.1, 2.15)]
        for s in S:
            k.ext(side, s * 2.03, s * 2.45, 'park', 'y', 0.10, 0.25, lo=[(-27.1, -4.25), (7.7, -4.25), (7.7, 2.75), (4.4, 2.75), (4.4, 2.15), (-27.1, 2.15)])
            k.box(-7.1, s * 1.15, 0.2, 1.6, s * 1.27, 2.1, 'void', 0, upto=1)
            for x in (5.2, 6.9):
                for z in (-3.4, -1.4, 1.0): k.bolt((x, s * 2.44, z), (0, s, 0), 0.32, 0.20, 'park', 'rivet')
            for x in np.arange(-25.8, 4, 3.3): k.bolt((x, s * 2.44, -3.7), (0, s, 0), 0.24, 0.16, 'park', 'rivet')
            for x in np.arange(-25.8, -9, 3.3): k.bolt((x, s * 2.44, 1.6), (0, s, 0), 0.24, 0.16, 'park', 'rivet')
            for x, z in ((2.6, -0.9), (2.6, 1.4), (-0.2, -1.0), (-6.0, -1.0)): k.bolt((x, s * 2.44, z), (0, s, 0), 0.34, 0.20, 'steel', 'screw')
        k.ext(G.rounded(G.rect(-2.0, -4.3, 2.0, 2.75), 0.35, 2), 4.2, 7.9, 'park', 'x', 0.12, 0)
        k.ext([(3.6, 2.2), (7.6, 2.2), (7.6, 2.9), (6.6, 3.5), (4.2, 3.5), (3.6, 2.9)], -2.4, 2.4, 'park', 'y', 0.15)
        k.box(-26.5, -1.7, -4.55, 3.5, 1.7, -4.0, 'park', 0.12, axis='x')
        # top cover with its hinge, latch and extractor bulge; top plate behind it
        k.ext([(-10, 2.1), (4.0, 2.1), (4.0, 3.2), (3.2, 4.0), (-7.6, 4.35), (-9.4, 3.95), (-10, 3.1)], -2.5, 2.5, 'park', 'y', 0.28, 0.25)
        k.ext([(-8.2, 4.2), (2.2, 3.9), (1.2, 4.55), (-7.0, 4.85)], -0.75, 0.75, 'park', 'y', 0.18, upto=1)
        for s in S: k.ext([(-6.4, 4.15), (-1.0, 4.0), (-1.4, 4.35), (-6.0, 4.5)], s * 1.35, s * 1.95, 'park', 'y', 0.1, upto=0)
        k.rod((4.6, -2.75, 3.05), (4.6, 2.75, 3.05), 0.42, 'steel', n=10, bev=0.1)
        k.rod((-9.6, -2.9, 3.3), (-9.6, 2.9, 3.3), 0.36, 'steel', n=8, bev=0.1, upto=0); k.box(-10.7, 2.5, 2.9, -8.9, 3.0, 4.7, 'park', 0.12, upto=0)
        k.box(-27, -2.3, 2.0, -10, 2.3, 2.5, 'park', 0.12, axis='x')
    # sights: folding leaf (raised), its slide with a real peep hole and range marks; bare front blade under a sheet hoop
    with k.use(wear=1.2):
        k.box(-19, -1.35, 2.4, -12.2, 1.35, 3.2, 'park', 0.15, axis='x'); k.box(-18.6, -1.6, 3.1, -16.8, 1.6, 3.8, 'park', 0.12)
        with k.use(td=2.0):
            for s in S:
                k.box(-18.0, s * 0.95, 3.4, -17.45, s * 1.3, 8.7, 'park', 0.06, axis='z', upto=1)
                k.box(-18.2, s * 0.80, 5.2, -17.3, s * 1.5, 6.2, 'steel', 0.08, axis='z', upto=1)
                for i in range(13):
                    z = 4.0 + 0.35 * i
                    if abs(z - 5.7) > 0.6: k.box(-18.03, s * (0.99 if i % 3 else 0.97), z - 0.05, -17.98, s * (1.16 if i % 3 else 1.27), z + 0.05, 'white', 0, 0, axis='y', upto=0, share=('tick', i % 3 > 0))
            k.turn([(-18.2, 0.36), (-18.2, 0.86), (-18.1, 0.95), (-17.4, 0.95), (-17.3, 0.86), (-17.3, 0.36), (-18.2, 0.36)], 'steel', 16, c=(0, 0, 5.7), upto=1)
            k.box(-18.05, -1.3, 8.4, -17.4, 1.3, 8.95, 'park', 0.08, upto=1)
            k.box(4.95, -0.75, 3.0, 6.9, 0.75, 4.0, 'park', 0.12, upto=1); k.ext([(5.4, 3.9), (6.7, 3.9), (6.5, 5.4), (6.2, 5.7), (5.5, 5.7)], -0.14, 0.14, 'park', 'y', 0.03, upto=1)
            a = np.radians(np.linspace(0, 180, 9)); hoop = [(6.0, 0.95, 3.2)] + [(6.0, 0.95 * np.cos(q), 5.6 + 0.95 * np.sin(q)) for q in a] + [(6.0, -0.95, 3.2)]
            k.pipe(hoop, 0, 'park', steps=1, sec=G.rect(-0.08, -0.5, 0.08, 0.5), up=(1, 0, 0), upto=1)
        k.rod((-17.7, 0, 8.9), (-17.7, 0, 9.7), 0.42, 'steel', n=10, bev=0.08, upto=0)
        with k.use(knurl=1): k.rod((-17.7, -1.5, 3.4), (-17.7, -2.5, 3.4), 0.55, 'park', n=12, bev=0.1, upto=0)
    # retracting slide and handle (right side), bolt slot
    k.ext(G.slot(-20, -1.15, 1.2, -0.15), -2.52, -2.40, 'void', 'y', 0, upto=1)
    with k.use(hand=0.5, wear=1.4):
        k.box(-13.5, -3.0, -1.35, 0.6, -2.45, 0.05, 'steel', 0.12, axis='x', upto=1); k.box(-12.8, -3.7, -1.9, -10.0, -2.9, 0.6, 'park', 0.2, upto=1)
        k.turn([(-3.6, 0.0), (-3.6, 0.45), (-4.2, 0.5), (-5.6, 0.72), (-6.3, 0.62), (-6.6, 0.3), (-6.6, 0.0)][::-1], 'park', 12, axis='y', c=(-11.4, 0, -0.6), upto=1)
    # feed side (left): belt guide and holding pawl bracket; right: open feedway with its cartridge stops, link stripper and pin
    k.box(-7.4, 2.4, -0.35, 1.9, 5.3, 0.15, 'park', 0.1); k.box(-7.6, 2.4, -0.3, -7.0, 5.0, 2.3, 'park', 0.12, 0.3); k.box(1.4, 2.4, -0.3, 2.0, 5.0, 2.3, 'park', 0.12, 0.3)
    k.rod((-7.9, 3.9, 2.05), (2.2, 3.9, 2.05), 0.26, 'steel', n=8, upto=0)
    with k.use(wear=1.3):
        k.ext([(-1.75, 0.2), (-0.55, 0.2), (-0.55, 1.5), (-0.9, 1.95), (-1.75, 1.95)], -2.85, -1.2, 'steel', 'y', 0.12, upto=1); k.ext([(-5.8, 0.2), (-4.3, 0.2), (-4.3, 1.2), (-4.9, 1.95), (-5.8, 1.95)], -2.85, -1.2, 'steel', 'y', 0.12, upto=1)
        k.rod((-7.8, -2.62, 0.5), (2.3, -2.62, 0.5), 0.22, 'steel', n=8, bev=0.06, upto=0); [k.box(x - 0.35, -2.9, 0.15, x + 0.35, -2.4, 0.85, 'park', 0.1, upto=0) for x in (-7.6, 2.1)]
    # back plate, buffer tube, trigger, spade grips
    k.box(-28.2, -2.6, -4.5, -27.0, 2.6, 2.75, 'park', 0.2, 0.4, axis='x', upto=3)
    with k.use(oil=0.3, wear=1.2):
        k.turn([(-31.0 if not turret else -30.2, 0.0), (-31.0 if not turret else -30.2, 0.75), (-30.7 if not turret else -29.9, 1.05), (-28.1, 1.05)], 'park', 14, c=(0, 0, -0.7))
        for y, z in ((-1.9, 2.0), (1.9, 2.0), (-1.9, -3.8), (1.9, -3.8)) if turret else ((-0.95, 2.1), (0.95, 2.1), (-0.95, -3.7), (0.95, -3.7)): k.bolt((-28.15, y, z), (-1, 0, 0), 0.32, 0.22, 'steel', 'hex')
        if turret:
            k.rod((-33.9, 0, 1.4), (-28, 0, 1.4), 0.95, 'park', n=12, bev=0.2, upto=2); k.pipe([(-33.5, 0, 1.4), (-34.0, 0.4, 0.2), (-32.5, 1.6, -2.4), (-29, 2.7, -3.4), (-20, 2.75, -3.2)], 0.22, 'black', 6, upto=0)
            k.box(-28.8, -3.2, -1.0, -26.2, 3.2, 0.6, 'park', 0.15, axis='y', upto=1)
        else:
            for s in S:
                for z0, z1 in ((2.1, 3.0), (-3.5, -4.05)):
                    k.pipe([(-28.0, s * 2.0, z0), (-30.0, s * 3.0, (z0 + z1) / 2), (-32.4, s * 4.3, z1)], 0, 'park', steps=4, sec=G.rounded(G.rect(-0.35, -0.65, 0.35, 0.65), 0.15, 1), upto=3)
                    k.rod((-32.4, s * 4.3, z1 - 0.45), (-32.4, s * 4.3, z1 + 0.45), 1.02, 'park', n=16, bev=0.15, upto=1)
                with k.use(hand=0.8, gx=0, gz=1): k.turn([(-3.65, 0.80), (-3.3, 1.02), (-1.6, 1.16), (0.6, 1.18), (2.0, 1.04), (2.6, 0.80)], 'grip', 16, axis='z', c=(-32.4, s * 4.3, 0), upto=3)
                k.bolt((-32.4, s * 4.3, 3.45), (0, 0, 1), 0.42, 0.28, 'steel', 'hex')
                k.ext([(-30.6, 0.1), (-29.6, 0.1), (-29.6, 0.8), (-30.3, 1.9), (-30.9, 1.9)], s * 0.35, s * 2.6, 'steel', 'y', 0.1, 0.2, upto=1)      # butterfly
            k.rod((-29.6, -0.9, 0.5), (-29.6, 0.9, 0.5), 0.5, 'park', n=10, upto=0)
    with k.at((-24.0, 2.5, -1.1)): k.box(-1.9, 0, -0.85, 1.9, 0.05, 0.85, 'plate', 0, 0, axis='y', upto=1)
    # cradle under the receiver with its pintle: a fan rounded about the pivot, so it stays seated in the tripod's bush at every elevation; rear
    # lug for the elevating gear (left unpinned: the gun swings free)
    if not turret:
        with k.use(wear=1.25, rust=0.35):
            for s in S:
                k.ext(G.rounded(G.rect(-4.0, -4.95, 3.5, -2.2), 0.5, 2), s * 2.4, s * 2.9, 'park', 'y', 0.12, upto=2)
                for x in (-2.6, 2.1): k.bolt((x, s * 2.88, -3.2), (0, s, 0), 0.5, 0.32, 'steel', 'hex')
            k.box(-3.9, -2.6, -5.15, 3.4, 2.6, -4.45, 'park', 0.15, axis='x')
            a = np.radians(np.linspace(226, 302, 9)); k.ext([(8.1 * np.cos(q), 8.1 * np.sin(q)) for q in a] + [(2.9, -4.9), (-3.4, -4.9)], -1.2, 1.2, 'park', 'y', 0.18)
            for s in S: k.ext(G.rounded(G.rect(-24.6, -5.6, -22.4, -4.2), 0.45, 2), s * 0.5, s * 0.95, 'park', 'y', 0.08, upto=1)
            k.rod((-23.5, -1.25, -5.0), (-23.5, 1.25, -5.0), 0.3, 'steel', n=8, bev=0.06, upto=0)


def m2_can(k):
    """M2 ammunition box in its bracket on the feed side, lid off, belt running up over the lip into the feedway"""
    x0, x1, y0, y1, z0, z1 = -12.6, 4.6, 6.6, 15.9, -4.5, 3.5
    with k.use(wear=0.9, rust=0.25):
        for x in (-9.5, 1.2): k.pipe([(x, 2.4 if x < 0 else 2.85, -2.6), (x, 4.4, -2.9), (x, 6.5, -3.4)], 0, 'park', steps=3, sec=G.rect(-0.9, -0.16, 0.9, 0.16), up=(0, 0, 1), upto=1)
        k.box(x0 + 1.5, 6.1, -4.3, x1 - 1.5, 6.5, 1.0, 'park', 0.1, upto=1)
        t = 0.22
        k.box(x0, y0, z0, x1, y0 + t, z1, 'od', 0.06, 0.06, axis='x', upto=3); k.box(x0, y1 - t, z0, x1, y1, z1, 'od', 0.06, 0.06, axis='x', upto=3)
        k.box(x0, y0 + t, z0, x0 + t, y1 - t, z1, 'od', 0.06, 0.06, axis='y', upto=3); k.box(x1 - t, y0 + t, z0, x1, y1 - t, z1, 'od', 0.06, 0.06, axis='y', upto=3)
        k.box(x0, y0, z0 - 0.05, x1, y1, z0 + 0.2, 'od', 0.05, 0.05, axis='x', upto=3)
        for s, y in ((-1, y0), (1, y1)):
            k.ext(G.rounded(G.rect(x0 + 1.6, z0 + 1.3, x1 - 1.6, z1 - 1.6), 0.7, 2), y - 0.12, y + 0.12, 'od', 'y', 0.1, upto=0)
        for x in (x0, x1): k.box(x - 0.14, y0 + 1.3, z0 + 1.3, x + 0.14, y1 - 1.3, z1 - 1.6, 'od', 0.1, 0.5, axis='x', upto=0)
        for a in (((x0 - 0.18, y0 - 0.18), (x1 + 0.18, y0 + 0.14)), ((x0 - 0.18, y1 - 0.14), (x1 + 0.18, y1 + 0.1)), ((x0 - 0.18, y0), (x0 + 0.14, y1)), ((x1 - 0.14, y0), (x1 + 0.18, y1))):
            k.box(a[0][0], a[0][1], z1 - 0.45, a[1][0], a[1][1], z1, 'od', 0.08, 0.08, upto=1)
        k.box(x1, 10.2, 0.4, x1 + 0.55, 12.4, 2.6, 'od', 0.1, upto=0); k.rod((x1 + 0.5, 9.9, 2.3), (x1 + 0.5, 12.7, 2.3), 0.2, 'steel', n=6, upto=0)
    with k.use(td=1.6):
        k.belt([(1.3, 1.12), (3.0, 1.0), (4.3, 1.1), (5.2, 1.9), (5.55, 3.05), (5.87, 3.9), (6.75, 4.28), (8.2, 4.55), (9.75, 4.05), (11.0, 3.0), (11.6, 1.6), (11.0, 0.25)], -6.85, C50, 1.40)          # over the lip (y 6.42..6.92, z 3.5) with a hair of air
        k.belt([(7.0, -1.1), (9.6, -0.95), (12.4, -1.1), (15.6, -1.0)], -6.9, C50, 1.38)          # the layer it folds out of
    k.box(x0 + 0.2, y0 + 0.2, -1.95, x1 - 0.2, y1 - 0.2, -1.75, 'od', 0, 0, upto=3)


def m2_gun(k): m2(k); m2_can(k)


# ---------------------------------------------------------------- stands
def leg(k, top, foot, r1, r2, mat, split=0.55, shoe=3.0, spike=True, mud=9.0, brace=None):
    """telescoping tripod leg: outer tube, clamp collar with its T-handle, inner tube, pivoting shoe with a spade point"""
    top, foot = np.asarray(top, float), np.asarray(foot, float); d = foot - top; L = np.linalg.norm(d); d /= L; mid = top + d * L * split; top = top - d * (3.2 if k.lod == 3 else 0.0); side = np.cross(d, (0, 0, 1)); side /= np.linalg.norm(side)
    with k.use(mud=mud, wear=1.2, rust=0.6):
        k.rod(top, mid, r1, mat, bev=0.12)
        with k.at(mid - d * 1.2, geo.look_frame(d)):
            k.turn([(-1.6, r1), (-1.6, r1 + 0.32), (-1.0, r1 + 0.5), (1.4, r1 + 0.5), (2.0, r1 + 0.2), (2.0, r2)], mat, 14, upto=2)
            k.rod((0, 0, 0), (0, r1 + 1.6, 0), 0.42, 'steel', n=8, bev=0.08, upto=1); k.rod((-1.6, r1 + 1.5, 0), (1.6, r1 + 1.5, 0), 0.36, 'park', n=8, bev=0.12, upto=1)
        k.rod(mid, foot - d * 0.6 + np.array([0, 0, 0.8]), r2, mat, caps=False)
        yaw = np.degrees(np.arctan2(d[1], d[0]))
        with k.at(foot, R('z', yaw)):
            k.ext(G.rounded(G.rect(-shoe, -shoe * 0.72, shoe * 0.86, shoe * 0.72), 0.8, 2), 0.35, 0.95, mat, 'z', 0.12, lo=G.rect(-shoe, -shoe * 0.72, shoe * 0.86, shoe * 0.72))
            for s in (-1, 1): k.ext([(-1.5, 0.8), (1.5, 0.8), (0.7, 2.9), (-0.7, 2.9)], s * (r2 + 0.1), s * (r2 + 0.5), mat, 'y', 0.08, 0.4, upto=1)
            k.rod((0, -r2 - 0.9, 2.0), (0, r2 + 0.9, 2.0), 0.42, 'steel', n=8, bev=0.1, upto=1)
            if spike: k.ext([(shoe * 0.55, 0.7), (shoe * 0.86, 0.7), (shoe * 0.70, -1.4)], -shoe * 0.42, shoe * 0.42, mat, 'y', 0.08, upto=2)


def knuckle(k, c, d, w, mat, r=1.7):
    """fork and bolt that hinge a leg to the head"""
    with k.at(c, R('z', np.degrees(np.arctan2(d[1], d[0])))):
        for s in (-1, 1): k.ext(G.rounded([(-2.6, -r), (0.6, -r), (r, -0.3), (r, 0.6), (0.4, r), (-2.6, r)], 0.5, 2), s * w, s * (w + 0.7), mat, 'y', 0.12)
        k.rod((0, -w - 1.1, 0), (0, w + 1.1, 0), 0.55, 'steel', n=8, bev=0.12, upto=1)


def m3_tripod(k):
    """M3 tripod with the legs run out long and low: head with its pintle bush and latch, three telescoping legs, traverse bar with its slide and
    the elevating gear standing ready below the receiver. The legs hinge low so that the receiver and the grips clear them at full elevation"""
    H = 11.6; feet = ((40.0, 0.0), (-34.0, -29.6), (-34.0, 29.6))
    with k.use(wear=1.3, rust=0.5, mud=0.0):
        k.turn([(8.4, 0), (8.4, 1.5), (9.0, 2.4), (9.9, 2.9), (13.6, 2.9), (14.4, 2.35), (18.0, 2.25), (18.7, 3.0), (21.3, 3.1), (21.9, 2.75), (21.9, 0)], 'od', 24, axis='z')
        k.turn([(21.7, 2.1), (22.3, 2.1), (22.5, 1.9), (22.5, 0)], 'steel', 20, axis='z', upto=2)
        for a in np.radians((69.5, 180.0, 290.5)): k.bolt((3.05 * np.cos(a), 3.05 * np.sin(a), 20.0), (np.cos(a), np.sin(a), 0), 0.34, 0.22, 'steel', 'screw')
        k.rod((0, 2.8, 20.0), (0, 4.3, 20.0), 0.5, 'steel', n=8, bev=0.1, upto=1); k.ext(G.rounded([(-0.45, 17.0), (0.45, 17.0), (0.55, 20.6), (-0.55, 20.6)], 0.4, 2), 4.0, 4.5, 'park', 'y', 0.12, upto=1)          # pintle latch
    for f in feet:
        s = -1 if f[1] > 0 else 1; n = np.hypot(*f); u = np.array([f[0] / n, s * f[1] / n]); c = (u[0] * 4.4, u[1] * 4.4, H)          # the left leg mirrors the right one, both clamp handles outside
        with k.inst('leg'), (k.mirror() if s < 0 else k.at()): knuckle(k, c, u, 1.45, 'od'); leg(k, c, (f[0], s * f[1], 0.0), 1.2, 1.0, 'od', split=0.64)
    # traverse bar across the trail legs with slide, elevating screw, handwheel and yoke
    t = 0.30; bx, by, bz = -3.3 + (-34 + 3.3) * t, 2.9 + (29.6 - 2.9) * t, H - (H - 0.8) * t
    with k.use(wear=1.5, hand=0.25, mud=5.0):
        k.rod((bx, -by - 0.6, bz), (bx, by + 0.6, bz), 0.62, 'park', n=12, bev=0.12)
        for s in (-1, 1): k.rod((bx, s * (by - 1.9), bz), (bx, s * (by + 1.5), bz), 1.3, 'od', n=14, bev=0.15, upto=2); k.rod((bx, s * (by - 3.3), bz), (bx, s * (by - 1.9), bz), 0.95, 'steel', n=12, bev=0.1, upto=1)
        with k.at((bx, 1.5, bz)):
            k.box(-1.2, -1.6, -1.2, 1.2, 1.6, 1.2, 'park', 0.22, 0.45); k.rod((-1.1, 0, 0), (-3.0, 0, 0), 0.42, 'steel', n=8, bev=0.1, upto=1); k.box(-3.3, -0.35, -1.4, -2.85, 0.35, 1.4, 'park', 0.15, upto=1)
            k.rod((0, 0, 1.0), (0, 0, 4.2), 0.55, 'steel', n=12, upto=2); k.turn([(1.9, 0.5), (1.9, 1.7), (2.1, 1.85), (2.7, 1.85), (2.9, 1.7), (2.9, 0.5)], 'park', 18, axis='z', upto=2)
            for i in range(9): a = i * 2 * np.pi / 9; k.rod((1.82 * np.cos(a), 1.82 * np.sin(a), 2.05), (1.82 * np.cos(a), 1.82 * np.sin(a), 2.75), 0.24, 'park', n=6, upto=0)
            k.box(-0.75, -0.9, 3.7, 0.75, 0.9, 4.4, 'park', 0.15, upto=1)
            for s in (-1, 1): k.ext(G.rounded([(-0.7, 4.2), (0.7, 4.2), (0.7, 5.6), (-0.7, 5.6)], [0, 0, 0.6, 0.6], 3), s * 0.45, s * 0.9, 'park', 'y', 0.08, upto=1)
            k.rod((0, -1.1, 5.0), (0, 1.1, 5.0), 0.24, 'steel', n=8, bev=0.05, upto=0)
    with k.at((-2.3, 0, 17.1)): k.box(-0.12, -1.0, -1.2, 0.1, 1.0, 0.6, 'plate', 0, 0, axis='x', upto=1)


def m63_mount(k):
    """M63 antiaircraft ground mount, the pivot 62.9 u up: four low staked legs on a base with its circular track, a roller carriage and a welded
    tower that carries the same bush as the M3 (the gun brings its cradle along). It stays inside x -31..33, y -23..28, the tripod it replaces"""
    P, H = 62.9, 62.9 - 30.0
    # base: pan on the ground, track ring with its lip
    with k.use(wear=1.2, rust=0.7, mud=7.0, td=0.7):
        k.turn([(0.0, 8.0), (0.7, 8.7), (2.2, 8.7), (3.0, 8.0), (5.6, 8.0), (5.9, 9.9), (6.2, 10.2), (7.2, 10.2), (7.5, 9.9), (7.5, 8.6), (7.0, 8.4)], 'od', 32, axis='z')
        with k.use(td=0.12): k.turn([(0.0, 0), (0.0, 8.0)], 'od', 32, axis='z'); k.turn([(7.0, 8.4), (7.0, 0)], 'od', 32, axis='z'); k.turn([(7.9, 0), (7.9, 8.6)], 'od', 32, axis='z')          # faces nobody sees
        for i in range(8): a = np.radians(22.5 + 45 * i); k.bolt((9.3 * np.cos(a), 9.3 * np.sin(a), 7.5), (0, 0, 1), 0.36, 0.24, 'steel', 'hex')
    # four legs in clevis sockets, each with its hitch pin and a stake through the foot
    for i, (fx, fy) in enumerate(((27.6, 23.4), (-26.0, 18.6), (-26.0, -18.6), (27.6, -18.6))):
        n = np.hypot(fx, fy); u = np.array([fx / n, fy / n, 0.0]); yaw = np.degrees(np.arctan2(fy, fx)); L = n
        with k.inst('leg63'), k.at((0, 0, 0), R('z', yaw)), k.use(wear=1.3, rust=0.7, mud=6.0):
            f = 32.0
            for s in (-1, 1): k.ext(G.rounded([(7.6, 1.6), (13.6, 1.6), (14.4, 2.6), (14.4, 5.0), (13.4, 5.9), (7.6, 5.9)], 0.5, 2), s * 1.75, s * 2.35, 'od', 'y', 0.12, upto=2)
            k.box(7.6, -1.75, 1.6, 9.4, 1.75, 5.6, 'od', 0.1, upto=1)
            k.rod((9.8, 0, 3.8), (f - 3.0, 0, 1.9), 1.55, 'od', n=16, bev=0.15); k.rod((14.8, 0, 3.39), (17.2, 0, 3.2), 1.85, 'od', n=16, bev=0.15, upto=1)
            k.rod((12.0, -3.0, 3.8), (12.0, 3.0, 3.8), 0.5, 'steel', n=10, bev=0.12, upto=1); k.torus(0.7, 0.12, 'steel', c=(12.0, 3.0, 3.2), upto=0)
            k.ext(G.rounded([(f - 5.0, -1.5), (f - 1.6, -2.5), (f + 1.6, -2.5), (f + 2.6, -1.5), (f + 2.6, 1.5), (f + 1.6, 2.5), (f - 1.6, 2.5), (f - 5.0, 1.5)], 0.6, 2), 0.0, 0.7, 'od', 'z', 0.12, lo=[(f - 5.0, -2.0), (f + 2.6, -2.0), (f + 2.6, 2.0), (f - 5.0, 2.0)])
            for s in (-1, 1): k.ext([(f - 4.8, 0.6), (f - 1.2, 0.6), (f - 3.0, 3.0), (f - 4.8, 3.2)], s * 1.0, s * 1.35, 'od', 'y', 0.08, 0.3, upto=1)
            with k.at((f + 0.6, 0, 0), R('y', 9)): k.turn([(-3.0, 0), (-3.0, 0.62), (4.9, 0.62), (4.9, 1.0), (5.1, 1.12), (5.6, 1.05), (5.8, 0.7), (5.8, 0)], 'steel', 12, axis='z', upto=2); k.turn([(0.6, 0.7), (0.6, 1.25), (1.0, 1.25), (1.1, 0.7)], 'od', 12, axis='z', upto=0)
    # roller carriage on the track
    with k.use(wear=1.3, rust=0.45, mud=3.0):
        k.turn([(7.9, 8.6), (8.2, 8.9), (9.2, 8.9), (9.6, 8.5), (9.6, 0)], 'od', 32, axis='z')
        for i in range(4):
            with k.inst('roll63'), k.at((0, 0, 0), R('z', 45 + 90 * i)):
                k.box(7.6, -1.7, 7.7, 11.3, 1.7, 9.9, 'od', 0.2, 0.4, upto=2); k.box(10.45, -1.5, 5.3, 11.1, 1.5, 8.2, 'od', 0.12, upto=1); k.rod((9.95, 0, 6.7), (11.75, 0, 6.7), 0.62, 'steel', n=10, bev=0.1, upto=1)
                for s in (-1, 1): k.bolt((9.3, s * 0.95, 9.9), (0, 0, 1), 0.42, 0.28, 'steel', 'hex')
        # traverse lock: threaded clamp with its lever, on the right
        with k.at((0, 0, 0), R('z', -90)): k.box(8.2, -1.2, 8.0, 11.9, 1.2, 9.4, 'od', 0.18, 0.3, upto=1); k.rod((11.2, 0, 6.2), (11.2, 0, 11.4), 0.55, 'steel', n=10, bev=0.1, upto=1); k.rod((11.2, 0, 10.8), (15.4, 1.6, 11.6), 0.36, 'park', n=8, bev=0.08, upto=1); k.rod((14.9, 1.4, 11.5), (17.0, 2.2, 11.9), 0.62, 'black', n=10, bev=0.2, upto=1)
        # carrying handles fore and aft
        for s in (-1, 1): k.pipe([(s * 7.4, -3.2, 8.8), (s * 11.6, -3.2, 9.1), (s * 11.6, 3.2, 9.1), (s * 7.4, 3.2, 8.8)], 0.42, 'park', n=8, upto=1)
    # tower: two welded box arms, tubular stays fore and aft, cross ties
    with k.use(wear=1.2, rust=0.4):
        for s in (-1, 1):
            k.ext([(s * a, b) for a, b in ((6.5, 9.4), (8.3, 9.4), (8.3, 14.0), (7.8, 20.0), (4.3, 43.0), (3.45, 47.2), (2.4, 47.7), (1.5, 47.7), (2.6, 42.0), (6.1, 20.0), (6.5, 14.0))], -1.6, 1.6, 'od', 'x', 0.22)
            k.ext([(s * a, b) for a, b in ((7.5, 21.2), (7.2, 23.4), (4.6, 40.6), (4.35, 41.8), (4.75, 41.8), (7.9, 21.2))], -0.9, 0.9, 'od', 'x', 0.1, upto=1)
            k.box(-2.3, s * 6.1, 9.4, 2.3, s * 9.0, 10.2, 'od', 0.12, 0.3, axis='z', upto=1)
            for x in (-1.6, 1.6): k.bolt((x * 1.05, s * 8.6, 10.2), (0, 0, 1), 0.34, 0.24, 'steel', 'hex')
            # stays
            lo, hi = np.array([s * 7.3, 0, 11.4]), np.array([s * 1.6, 0, 45.5]); d = (hi - lo) / np.linalg.norm(hi - lo)
            k.rod(lo - d * 0.8, hi, 1.0, 'od', n=14, bev=0.12); k.rod(lo + d * 1.2, lo + d * 2.8, 1.3, 'od', n=14, bev=0.12, upto=1)
            for q in (-1, 1): k.ext(G.rounded([(s * 7.3 - 1.3, 9.4), (s * 7.3 + 1.3, 9.4), (s * 7.3 + 1.1, 12.6), (s * 7.3 - 1.1, 12.6)], 0.4, 2), q * 1.05, q * 1.55, 'od', 'y', 0.1, upto=1)
            k.rod((s * 7.3, -2.0, 11.4), (s * 7.3, 2.0, 11.4), 0.45, 'steel', n=8, bev=0.1, upto=1)
        k.rod((0, -7.0, 21.5), (0, 7.0, 21.5), 0.85, 'od', n=12, caps=False, upto=2); k.rod((0, -5.0, 34.0), (0, 5.0, 34.0), 0.75, 'od', n=12, caps=False, upto=2)
        k.turn([(46.1, 2.2), (46.1, 3.75), (46.35, 4.0), (47.6, 4.0), (47.85, 3.75), (47.85, 2.2)], 'od', 24, axis='z', upto=2)          # weld collar round arms and head
        # head with the pintle bush and its latch, as on the M3
        k.turn([(43.2, 0), (43.8, 1.5), (45.0, 2.3), (H + 18.0, 2.35), (H + 18.7, 3.0), (H + 21.3, 3.1), (H + 21.9, 2.75), (H + 21.9, 0)], 'od', 24, axis='z')
        k.turn([(H + 21.7, 2.1), (H + 22.3, 2.1), (H + 22.5, 1.9), (H + 22.5, 0)], 'steel', 20, axis='z', upto=2)
        for a in np.radians((20.0, 160.0, 270.0)): k.bolt((3.05 * np.cos(a), 3.05 * np.sin(a), H + 20.0), (np.cos(a), np.sin(a), 0), 0.34, 0.22, 'steel', 'screw')
        k.rod((0, 2.8, H + 20.0), (0, 4.3, H + 20.0), 0.5, 'steel', n=8, bev=0.1, upto=1); k.ext(G.rounded([(-0.45, H + 17.0), (0.45, H + 17.0), (0.55, H + 20.6), (-0.55, H + 20.6)], 0.4, 2), 4.0, 4.5, 'park', 'y', 0.12, upto=1)
    with k.at((-0.78, 0, 21.5)), k.use(td=2.0): k.box(-0.2, -2.1, -1.2, 0.0, 2.1, 1.2, 'plate', 0, 0, axis='x', upto=1)


# ---------------------------------------------------------------- DShK 1938
C127 = (7.0, 0.70, 0.44, 5.5, 6.0, 0.41, 9.4)       # 12.7 x 108 at 1.65


def _b32(k, n=12, upto=1):
    """12.7 mm round along +x: lacquered case, dark jacketed bullet with the B-32's red band and black tip (the case stays one LOD longer)"""
    L, r, rn, s0, s1, rb, oal = C127
    k.turn([(0, 0), (0, r), (r * 0.18, r), (r * 0.26, r * 0.86), (r * 0.55, r), (s0, r * 0.94), (s1, rn), (L, rn) if k.lod < 2 else (8.9, 0.02)], 'lacq', n, upto=upto * 2, share=('b32', 0), fx=('head',))
    k.turn([(L - 0.05, rb), (L + 0.7, rb), (8.60, 0.300)], 'jacket', n, upto=upto, share=('b32', 1)); k.turn([(8.60, 0.302), (8.78, 0.258)], 'red', n, upto=upto, share=('b32', 2)); k.turn([(8.78, 0.258), (oal - 0.04, 0.05), (oal, 0)], 'black', n, upto=upto, share=('b32', 3))


def _belt127(k, path, x0, full, empty, tab=False, n=12, pitch=1.66, lite=False, upto=1):
    """DShK belt along a (y, z) path: `full` pockets with a round (bases at x0), then `empty` ones, then the loading tab. lite: rounds only, no links"""
    q = G.smooth_path(np.column_stack([np.zeros(len(path)), np.asarray(path, float)]), 8)[:, 1:]; q = np.vstack([q, q[-1] + (q[-1] - q[-2]) / np.linalg.norm(q[-1] - q[-2]) * 20]); a = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; t = np.arange(0, a[-1], 0.01); q = np.column_stack([np.interp(t, a, q[:, 0]), np.interp(t, a, q[:, 1])]); r = C127[1]; prev = None; j = int(pitch * 50)
    for i in range(full + empty):
        if i: j += int(np.argmax(np.linalg.norm(q[j:] - prev, axis=1) >= pitch))          # equal distances between neighbours, also round a bend: the loops touch and never cut each other
        p = q[j]
        with k.at((x0, p[0], p[1])):
            if i < full: _b32(k, n, upto)
            for xx in (() if lite else (2.31, 4.40)):          # two spring loops round the case; an empty pocket shows their inner faces too
                w = 0.36; pr = [(xx - w, r), (xx - w, r * 1.18), (xx + w, r * 1.18), (xx + w, r)]
                k.turn(pr if i < full else pr + [pr[0]], 'park', n if i < full else 14, upto=0 if i < full else upto, share=('l127', i < full))
        if (prev is not None and not lite) or (tab and i == full + empty - 1):
            for c, L, sh in (((p + prev) / 2, 0.2, 'lnk'),) + (((p + (p - prev) / np.linalg.norm(p - prev) * 1.15), 0.98, 'tab'),) * bool(tab and i == full + empty - 1):
                d = np.r_[0, p - prev]; d /= np.linalg.norm(d)
                with k.at((x0 + 3.36, c[0], c[1]), np.stack([[1, 0, 0], d, np.cross([1, 0, 0], d)], 1)): k.box(-0.72, -L, -0.12 if sh == 'lnk' else -0.06, 0.72, L, 0.12 if sh == 'lnk' else 0.06, 'park', bev=0, upto=0, share=('l127', sh))
        prev = p


def _shoe(k, rad, w, a0, a1, rin, mat):
    """elevating shoe: a sector of the sphere of radius rad about the pivot, |y| <= w, from a0 to a1 degrees in x-z (its flanks lie inside the cheeks)"""
    na, nb = ((18, 6), (9, 3), (5, 2), (3, 1))[k.lod]; pc = G.Piece(); th = np.radians(np.linspace(a0, a1, na + 1)); y = np.linspace(-w, w, nb + 1); r = np.sqrt(rad * rad - y * y)
    A, Y = np.meshgrid(th, y, indexing='ij'); Q = np.sqrt(rad * rad - Y * Y); c = pc.chart(rad * (th[-1] - th[0]), 2 * w, mat); i = (np.arange(na)[:, None] * (nb + 1) + np.arange(nb)).ravel()
    pc.put(np.stack([Q * np.cos(A), Y, Q * np.sin(A)], -1).reshape(-1, 3), np.stack([(A - th[0]) / (th[-1] - th[0]), (Y + w) / (2 * w)], -1).reshape(-1, 2), np.vstack([np.column_stack([i, i + 1, i + nb + 2]), np.column_stack([i, i + nb + 2, i + nb + 1])]), c, 62.0, row=1)
    for t, s in ((th[0], 1), (th[-1], -1)):
        c = pc.chart(2 * w, rad - rin, mat); j = np.arange(nb); F = np.vstack([np.column_stack([j, j + 1, j + nb + 2]), np.column_stack([j, j + nb + 2, j + nb + 1])]); rr = np.r_[np.full(nb + 1, rin), r]
        pc.put(np.column_stack([rr * np.cos(t), np.r_[y, y], rr * np.sin(t)]), np.column_stack([np.r_[y + w, y + w] / (2 * w), (rr - rin) / (rad - rin)]), F if s > 0 else F[:, ::-1], c)
    p, q = [(rin * np.cos(t), rin * np.sin(t)) for t in (th[0], th[-1])]; c = pc.chart(q[0] - p[0], 2 * w, mat)          # lid: closes the slits between receiver and cheeks
    pc.put([(p[0], -w, p[1]), (q[0], -w, q[1]), (q[0], w, q[1]), (p[0], w, p[1])], [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)], c); k.emit(pc)


def dshk_gun(k):
    """DShK 1938: ribbed barrel, gas tube below it, slab receiver with the rotary feed's round cover, spade grips, AA ring sight round the
    gunner's line of sight, green cradle that turns with it: its shoe is a piece of a sphere about the pivot and fills the pedestal's dish"""
    S = (-1, 1); X = (11.5, 47.0); arcp = lambda r, a0, a1, n, c=(0, 0): [(c[0] + r * np.cos(q), c[1] + r * np.sin(q)) for q in np.radians(np.linspace(a0, a1, n))]
    with k.use(heat=0.6, wear=0.7):
        k.turn([(8.0, 2.08), (9.5, 2.08), (9.75, 1.86), (10.6, 1.86), (10.8, 1.35)], 'park', 24)
        if k.lod < 2:
            n = (26, 15)[k.lod]; q = (X[1] - X[0]) / n; pr = [(10.7, 1.32)]
            for i in range(n): x = X[0] + i * q; pr += [(x, 1.32), (x + q * 0.10, 1.92), (x + q * 0.42, 1.92), (x + q * 0.52, 1.32)]
            old, k.tol = k.tol, 0.0; k.turn(pr + [(47.8, 1.32)], 'park', (22, 18)[k.lod]); k.tol = old
        else: k.turn([(7.6, 1.7), (47.8, 1.7)], 'park', 16)
        k.turn([(47.6, 1.40), (52.6, 1.40), (53.0, 1.18), (66, 1.06), (75.4, 1.04)], 'park', 24)
        k.turn([(72.6, 1.05), (72.6, 1.5), (73.0, 1.75), (74.8, 1.75), (75.0, 2.45), (76.0, 2.45), (76.2, 2.2), (76.2, 0.62), (75.9, 0.48), (75.4, 0.44), (70.0, 0.44)], 'park', 26, upto=3)
        k.turn([(79.6, 0.70), (79.6, 2.25), (79.9, 2.5), (81.5, 2.5), (82.0, 2.1), (82.0, 0.82), (81.8, 0.70), (79.6, 0.70)], 'park', 26, upto=3)
        for s in S: k.ext([(75.6, s * 1.35), (80.2, s * 1.35), (80.2, s * 2.3), (75.6, s * 2.3)], -0.85, 0.85, 'park', 'y', 0.1, upto=3)
        k.turn([(70.0, 0.45), (70.0, 0.0)], 'void', 10, upto=1)
        # gas block, regulator and tube
        k.ext(G.rounded([(-1.55, -3.7), (1.55, -3.7), (1.75, 0.4), (1.2, 1.65), (-1.2, 1.65), (-1.75, 0.4)], 0.5, 2), 48.4, 52.2, 'park', 'x', 0.2)
        k.turn([(7.0, 0.82), (47.0, 0.82), (47.2, 1.12), (50.0, 1.12), (53.6, 1.0), (54.0, 0.7), (54.0, 0)], 'park', 14, c=(0, 0, -2.75))
        for s in S: k.bolt((50.3, s * 1.62, -2.6), (0, s, 0), 0.5, 0.35, 'steel', 'hex')
        k.turn([(66.2, 1.05), (66.2, 1.5), (69.2, 1.5), (69.2, 1.03)], 'park', 18, upto=2)
        k.ext([(66.8, 1.3), (68.8, 1.3), (68.2, 4.2), (67.4, 4.2)], -0.35, 0.35, 'park', 'y', 0.1); k.turn([(67.0, 0.95), (67.0, 1.2), (68.6, 1.2), (68.6, 0.95), (67.0, 0.95)], 'park', 20, c=(0, 0, 5.2), upto=1); k.rod((67.8, 0, 4.2), (67.8, 0, 5.4), 0.13, 'steel', n=6, upto=0)
    # receiver: slab, ribbed side plates, bottom cover, ejection opening, slot of the charging handle
    with k.use(oil=0.5, wear=0.55):
        k.ext([(-30.6, -3.3), (-6, -3.3), (-4.8, -3.8), (6.6, -3.8), (8.2, -2.4), (8.2, 2.15), (7.7, 2.65), (-30.6, 2.5)], -2.35, 2.35, 'park', 'y', 0.25, 0.3)
        for s in S:
            k.ext([(-29.8, -2.5), (-9.0, -2.5), (-9.0, -0.6), (-29.8, -0.6)], s * 2.3, s * 2.62, 'park', 'y', 0.14, 0.3, upto=1)
            k.ext([(-13.0, 0.4), (4.4, 0.4), (4.4, 2.2), (-13.0, 2.2)], s * 2.3, s * 2.75, 'park', 'y', 0.12, 0.3, upto=1)
            for x in (-28.4, -22.6, -16.8, -11): k.bolt((x, s * 2.6, -1.55), (0, s, 0), 0.32, 0.18, 'park', 'rivet')
            for x in (-11.5, 2.8): k.bolt((x, s * 2.74, 1.3), (0, s, 0), 0.42, 0.25, 'steel', 'screw')
        k.box(-27.5, -1.7, -3.6, -14.5, 1.7, -3.2, 'park', 0.12, 0.4, axis='z', upto=1)
        for x in (-26.6, -15.4):
            for s in S: k.bolt((x, s * 1.25, -3.58), (0, 0, -1), 0.26, 0.14, 'steel', 'screw')
        k.box(-13.0, -1.1, -3.33, -7.0, 1.1, -3.2, 'void', 0, 0, axis='z', upto=1)
        for s in S: k.box(-13.35, s * 1.05, -3.52, -6.65, s * 1.4, -3.2, 'park', 0.06, 0, axis='x', upto=0)
        for x in (-13.3, -7.05): k.box(x, -1.12, -3.49, x + 0.35, 1.12, -3.2, 'park', 0.06, 0, axis='y', upto=0)
        k.box(-28.0, -2.37, -0.32, -13.2, -2.25, 0.22, 'void', 0, 0, axis='y', upto=1)
        for z0, z1 in ((0.2, 0.38), (-0.50, -0.32)): k.box(-28.2, -2.52, z0, -13.0, -2.3, z1, 'park', 0.05, 0, axis='x', upto=0)
        # rotary feed: half-round cover on a flanged base, front plate with the axle; mouth with the feed wheel's pockets (left), link exit under the hinge (right)
        with k.use(wear=0.3): k.turn([(-10.4, 0), (-10.4, 2.8), (-10.0, 3.35), (-9.0, 3.6), (1.0, 3.6)], 'park', 32, c=(0, 0, 2.35), a0=0, a1=180)          # calm: the parts bolted to it would leave their edge wear on the far LODs
        with k.use(wear=1.2): k.turn([(1.0, 3.6), (1.4, 3.6), (2.4, 3.35), (2.8, 2.85), (2.8, 2.45), (2.5, 2.3), (2.5, 1.75), (3.2, 1.6), (3.2, 0)], 'park', 32, c=(0, 0, 2.35), a0=0, a1=180, upto=3)
        k.bolt((3.18, 0, 2.95), (1, 0, 0), 0.62, 0.35, 'steel', 'hex')
        for x in (-8.75, 0.95): k.turn([(x - 0.45, 3.55), (x - 0.35, 3.72), (x + 0.35, 3.72), (x + 0.45, 3.55)], 'park', 32, c=(0, 0, 2.35), a0=0, a1=180, upto=1)
        k.box(-10.7, -4.35, 1.93, 3.05, 4.35, 2.42, 'park', 0.1, 0.5, axis='z')
        for x, y in ((-10.0, 4.0), (2.4, 4.0), (-10.0, -4.0), (-8.3, -4.0), (-0.6, -4.0), (2.4, -4.0)): k.bolt((x, y, 2.4), (0, 0, 1), 0.27, 0.15, 'steel', 'screw')
        k.box(-9.2, 2.7, 2.35, 1.5, 4.75, 2.72, 'park', 0.1, upto=1); k.box(-9.2, 2.5, 4.72, 1.5, 4.4, 5.05, 'park', 0.1, upto=1); k.box(-9.15, 2.7, 2.5, -8.85, 4.3, 4.9, 'park', 0.06, axis='x', upto=1); k.box(-8.9, 2.4, 2.6, 0.9, 3.0, 4.8, 'void', 0, upto=1)
        for x0, x1 in ((-7.3, -6.3), (-3.3, -2.3)): k.ext([(2.6, 2.7), (3.85, 2.7)] + arcp(0.77, 270, 90, 8, (3.85, 3.75)) + [(3.85, 4.74), (2.6, 4.74)], x0, x1, 'steel', 'x', 0.05, upto=0)
        k.box(-7.0, -3.64, 2.6, -2.0, -2.8, 3.62, 'void', 0, 0, axis='x', upto=1); k.ext([(-3.3, 2.38), (-4.95, 2.38), (-5.25, 2.2), (-5.35, 2.36), (-5.0, 2.62), (-3.3, 2.66)], -7.4, -1.6, 'park', 'x', 0.05, upto=1)
        for x in (-7.34, -2.06): k.box(x, -3.9, 2.4, x + 0.4, -2.9, 4.0, 'park', 0.06, 0, axis='x', upto=0)
        k.rod((-8.0, -3.5, 4.12), (0.0, -3.5, 4.12), 0.24, 'steel', n=8, bev=0.06, upto=0)
        for x in (-7.8, -4.7, -1.6): k.box(x, -3.95, 3.75, x + 1.4, -3.0, 4.5, 'park', 0.12, 0.25, axis='x', upto=0)
        k.ext([(-15.4, 2.4), (-10.2, 2.4), (-10.2, 4.7), (-11.6, 4.7), (-15.4, 3.4)], -1.9, 1.9, 'park', 'y', 0.2, 0.3); k.rod((-13.6, -2.3, 3.2), (-13.6, 2.3, 3.2), 0.4, 'steel', n=8, bev=0.1, upto=0)
        k.box(-30.4, -1.9, 2.3, -15.2, 1.9, 2.95, 'park', 0.15, axis='x')
    # rear sight: raised tangent leaf with range lines; slide with a U notch, windage knob right, spring catch left
    with k.use(wear=0.7):
        k.box(-22.4, -1.3, 2.8, -17.6, 1.3, 3.7, 'park', 0.15); k.rod((-20.15, -1.55, 3.75), (-20.15, 1.55, 3.75), 0.34, 'steel', n=10, bev=0.08, upto=0)
        for s in S:
            k.box(-20.4, s * 0.85, 3.5, -19.9, s * 1.2, 8.6, 'park', 0.06, axis='z', upto=2)
            for i in range(12): k.box(-20.42, s * 0.87, 4.35 + i * 0.33, -20.3, s * (1.12 if i % 3 == 0 else 1.02), 4.40 + i * 0.33, 'white', 0, 0, axis='x', caps=(1, 0), upto=0, share=('range', i % 3 == 0))
        k.box(-20.46, -1.26, 8.3, -19.84, 1.26, 8.8, 'park', 0.08, upto=2); k.ext([(-1.45, 6.2), (1.45, 6.2), (1.45, 6.85), (0.2, 6.85)] + arcp(0.2, 0, -180, 5, (0, 6.6)) + [(-0.2, 6.85), (-1.45, 6.85)], -20.55, -19.75, 'steel', 'x', 0.05, upto=2, lo=G.rect(-1.45, 6.2, 1.45, 6.85))
        with k.use(knurl=1): k.rod((-20.15, -1.4, 6.5), (-20.15, -2.2, 6.5), 0.45, 'steel', n=10, bev=0.1, upto=0)
        k.box(-20.4, 1.4, 6.3, -19.9, 1.85, 6.75, 'park', 0.08, upto=0)
        # AA ring sight: two concentric rings on a two-armed fork, strapped over the feed cover; nothing on the centre line above z 6.3
        k.ext(arcp(3.86, 44, 136, 13, (0, 2.35)) + arcp(3.5, 136, 44, 5, (0, 2.35)), -6.8, -5.2, 'park', 'x', 0.06, upto=1)
        k.torus(5.9, 0.20, 'park', 'x', (-6, 0, 13.0), n=52, m=(6, 5, 4, 3)[k.lod], upto=2); k.torus(3.0, 0.14, 'park', 'x', (-6, 0, 13.0), n=34, m=(5, 4, 3, 3)[k.lod], upto=1)
        for a in range(4): q = np.radians(45 + 90 * a); k.rod((-6, 3.0 * np.cos(q), 13 + 3.0 * np.sin(q)), (-6, 5.9 * np.cos(q), 13 + 5.9 * np.sin(q)), 0.11, 'park', n=6, caps=False, upto=1)
        for s in S:
            k.rod((-6, s * 2.3, 5.0), (-6, s * 2.3, 6.15), 0.52, 'park', n=12, bev=0.12, upto=1); k.rod((-6, s * 2.12, 5.0), (-6, s * 2.62, 7.75), 0.24, 'park', n=8, caps=False, upto=2)
            k.rod((-6, s * 2.40, 7.80), (-6, s * 2.88, 7.56), 0.33, 'park', n=8, bev=0.06, upto=0)
    # charging handle in its slot (right), feed belt (left), empty belt leaving on the right
    with k.use(hand=0.5, wear=1.2): k.box(-18, -3.0, -0.42, -14.5, -2.48, 0.32, 'steel', 0.12, axis='x', upto=1); k.turn([(-2.9, 0.45), (-3.4, 0.45), (-3.6, 0.55), (-5.6, 0.72), (-6.2, 0.60), (-6.4, 0.35), (-6.4, 0)][::-1], 'park', 14, axis='y', c=(-16.3, 0, -0.05), upto=1)
    with k.use(wear=0.5):
        _belt127(k, [(3.1, 3.55), (4.7, 3.95), (6.3, 3.3), (7.15, 1.6), (7.3, -0.5), (7.2, -2.6), (7.25, -5.0), (7.25, -7.0)], -8.4, 6, 2, True)
        _belt127(k, [(-3.95, 3.42), (-5.5, 3.45), (-6.3, 2.0), (-6.4, 0.4), (-6.35, -1.8), (-6.3, -3.0)], -7.9, 0, 4)
    # back plate, spade grips, V trigger with its safety catch
    with k.use(wear=0.8):
        k.box(-31.8, -2.9, -3.9, -30.4, 2.9, 3.0, 'park', 0.25, 0.5, axis='x', upto=3)
        for s in S:
            for z0, z1 in ((2.2, 2.9), (-3.0, -3.6)):
                k.pipe([(-31.4, s * 2.0, z0), (-34.0, s * 3.8, (z0 + z1) / 2), (-37.05, s * 5.24, z1)], 0, 'park', steps=3, sec=G.rounded(G.rect(-0.38, -0.75, 0.38, 0.75), 0.2, 1), upto=3); k.rod((-37.6, s * 5.5, z1 - 0.85), (-37.6, s * 5.5, z1 + 0.85), 1.15, 'park', n=16, bev=0.18, upto=2)
                zc = 2.1 if z0 > 0 else -2.98; k.box(-32.05, s * 1.15, zc - 0.78, -31.5, s * 2.6, zc + 0.78, 'park', 0.1, 0, axis='x', upto=0)
            with k.use(hand=0.8, gx=0, gz=1): k.turn([(-3.2, 0), (-3.2, 0.95), (-2.6, 1.15), (-0.4, 1.25), (1.6, 1.15), (2.5, 0.95), (2.5, 0)], 'grip', 16, axis='z', c=(-37.6, s * 5.5, 0), upto=3)
            k.bolt((-37.6, s * 5.5, 3.72), (0, 0, 1), 0.5, 0.3, 'steel', 'hex'); k.bolt((-37.6, s * 5.5, -4.42), (0, 0, -1), 0.5, 0.3, 'steel', 'hex')
        k.turn([(-33.6, 0), (-33.6, 0.9), (-33.2, 1.2), (-31.6, 1.2)], 'park', 18, c=(0, 0, 0.9), upto=2)
        for s in S:
            with k.use(hand=0.6, wear=1.2):
                with k.at((-34.05, s * 1.35, -1.55), R('x', -s * 18)): k.ext(G.rounded(G.rect(-0.75, -1.1, 0.75, 1.1), 0.3, 2), -0.18, 0.18, 'park', 'x', 0.07, upto=1, lo=G.rect(-0.75, -1.1, 0.75, 1.1))
                k.ext([(-32.1, -0.45), (-32.95, -0.45), (-33.95, -1.3), (-33.95, -2.0), (-33.4, -1.75), (-32.1, -1.35)], s * 1.1, s * 1.45, 'park', 'y', 0.06, upto=0)
            k.ext([(-31.6, -0.1), (-32.5, -0.3), (-33.05, -0.7), (-33.05, -1.15), (-32.5, -1.45), (-31.6, -1.6)], s * 1.8, s * 2.2, 'park', 'y', 0.07, upto=0)
            for z in (0.8, -1.72): k.bolt((-31.78, s * 2.5, z), (-1, 0, 0), 0.32, 0.25, 'steel', 'hex')
        k.rod((-32.6, -2.4, -0.88), (-32.6, 2.4, -0.88), 0.3, 'steel', n=10, bev=0.08, upto=0)
        k.rod((-31.7, -2.35, -0.45), (-32.3, -2.35, -0.45), 0.26, 'steel', n=8, bev=0.05, upto=0)
    with k.at((-21.5, 2.33, 0.95)): k.box(-1.6, 0, -0.65, 1.6, 0.06, 0.65, 'plate', 0, 0, axis='y', upto=1)
    # cradle: cheeks with the trunnions, spherical shoe between them, two rails under the receiver, elevating arc and clamp on the right
    a0, a1 = 213.0, 312.0; arc = arcp(6.6, a0, a1, 13)
    with k.use(wear=1.0):
        for s in S:
            k.ext(arc + [(2.4, 0.4), (1.5, 1.7), (-1.5, 1.7), (-2.4, 0.4)], s * 2.75, s * 3.6, 'sov', 'y', 0.15, lo=arc[::4] + [(2, 1.6), (-2, 1.6)])
            k.rod((0, s * 3.5, 0), (0, s * 4.5, 0), 1.25, 'steel', n=16, bev=0.2, upto=1); k.bolt((0, s * 4.45, 0), (0, s, 0), 0.6, 0.35, 'park', 'hex')
            k.box(-24.0, s * 2.30, -3.9, 7.0, s * 3.20, -2.85, 'sov', 0.12, axis='x', upto=2)
            for x in (-22.4, -9.5): k.bolt((x, s * 3.17, -3.4), (0, s, 0), 0.34, 0.22, 'steel', 'hex')
        k.box(-23.6, -3.25, -4.05, -21.2, 3.25, -3.5, 'sov', 0.12, axis='y', upto=1); k.box(5.0, -3.25, -4.35, 6.8, 3.25, -3.7, 'sov', 0.12, axis='y', upto=1)
        _shoe(k, 6.95, 2.8, a0, a1, 4.6, 'sov')
    tooth = [(r * np.cos(q), r * np.sin(q)) for i in range(18) for r, da in ((6.1, 0), (6.1, 2.0), (6.42, 2.8), (6.42, 4.1)) for q in [np.radians(a0 + 6 + i * 4.85 + da)]]
    k.ext(tooth + arcp(5.4, 309, a0 + 6, 9), -3.95, -3.55, 'steel', 'y', 0, upto=0)
    with k.use(wear=1.2, hand=0.4):
        k.turn([(-5.25, 0), (-5.25, 0.6), (-5.05, 0.8), (-4.4, 0.8)], 'park', 14, axis='y', upto=1); k.rod((0.3, -4.95, -0.25), (2.7, -5.35, -2.6), 0.28, 'steel', n=10, upto=1)
        k.turn([(0.55 * np.sin(q), 0.55 * np.cos(q)) for q in np.radians(np.linspace(-90, 90, 7))], 'black', 12, c=(2.8, -5.37, -2.7), upto=1)


def dshk_mount(k):
    """Kolesnikov mount with its wheels off and the trail spread into three legs for AA fire: pedestal with the dish the gun's shoe turns in,
    three tube legs hinged to its head, traverse clamp; the wheels and an open belt box lie on the ground"""
    feet = ((46.0, 0.0), (-40.0, -36.0), (-40.0, 36.0))
    with k.use(wear=1.2, rust=0.6, td=1.6):
        k.turn([(38.0, 0), (38.0, 1.6), (38.6, 2.4), (41.6, 2.6), (42.2, 4.3), (43.0, 4.7), (48.45, 4.7), (48.6, 4.45), (48.8, 4.45), (48.95, 4.7), (49.3, 4.7), (49.9, 4.4), (50.6, 3.2), (51.25, 2.85), (51.5, 2.65)], 'sov', 30, axis='z')
        k.turn([(51.5, 2.65), (51.33, 2.0), (51.07, 1.0), (51.0, 0)], 'steel', 30, axis='z', upto=3)          # dish of radius 7 about the gun's pivot (z 58)
        for a in np.radians((45, 69, 93, 180, 267, 291, 315)): k.bolt((4.66 * np.cos(a), 4.66 * np.sin(a), 47.6), (np.cos(a), np.sin(a), 0), 0.36, 0.26, 'steel', 'hex')
        k.bolt((0, 0, 38.05), (0, 0, -1), 0.8, 0.5, 'steel', 'hex', upto=1)
        # traverse clamp: split lug on the head, screw and T-handle
        for s in (-1, 1): k.box(s * 0.12, 4.3, 44.5, s * 1.0, 5.7, 47.1, 'sov', 0.15, 0.3, axis='x', upto=1)
        k.box(-0.13, 4.3, 44.7, 0.13, 5.5, 46.9, 'void', 0, 0, axis='z', upto=0)
        k.rod((-1.35, 5.05, 45.8), (1.35, 5.05, 45.8), 0.42, 'steel', n=8, bev=0.1, upto=0)
        k.rod((0, 5.4, 45.8), (0, 7.8, 45.8), 0.45, 'steel', n=14, bev=0.1, upto=1); k.rod((0, 7.7, 43.9), (0, 7.7, 47.7), 0.55, 'park', n=16, bev=0.2, upto=1)
    for f in feet:
        n = np.hypot(*f); u = np.array([f[0] / n, f[1] / n]); c = np.array([u[0] * 6.0, u[1] * 6.0, 46.2]); ft = np.array([f[0], f[1], 0.0]); d = (ft - c) / np.linalg.norm(ft - c)
        with k.inst('leg'):
            with k.use(td=1.6):
                knuckle(k, c, u, 1.9, 'sov', 2.1)
                # the leg's own eye round the hinge pin, tapering out to the tube
                with k.at(c, R('z', np.degrees(np.arctan2(u[1], u[0])))): k.rod((0, -1.85, 0), (0, 1.85, 0), 1.28, 'sov', n=18, bev=0.15, upto=2)
                with k.at(c, geo.look_frame(d)): k.turn([(0.3, 0), (0.3, 1.15), (0.9, 1.25), (1.9, 1.85), (2.4, 1.85)], 'sov', 26, upto=2)
            with k.use(td=0.85): leg(k, c + d * (2.2 if k.lod < 3 else 0.0), ft, 1.85, 1.35, 'sov', 0.60, 3.6, mud=13.0)
    # the two travelling wheels, laid flat
    for i, (x, y, yw) in enumerate(((-59.5, -51.6, 12.0), (-59.8, 49.8, 40.0))):
        with k.at((x, y, 1.2), R('z', yw) @ R('x', 90 + (3 if i else -3))), k.inst('wheel'), k.use(mud=0.0, wear=1.3, rust=0.8, td=0.5):
            k.turn([(-1.7, 12.2), (-1.7, 13.4), (-1.2, 14.0), (1.2, 14.0), (1.7, 13.4), (1.7, 12.2), (-1.7, 12.2)], 'rubber', 48, axis='y')
            k.turn([(-1.9, 10.9), (-1.9, 12.3), (1.9, 12.3), (1.9, 10.9), (-1.9, 10.9)], 'sov', 44, axis='y')
            k.turn([(-2.0, 0), (-2.0, 1.4), (-1.9, 3.1), (1.9, 3.1), (2.0, 1.4), (2.0, 0)], 'sov', 24, axis='y'); k.turn([(1.9, 1.35), (2.7, 1.35), (2.7, 0)], 'steel', 12, axis='y', upto=0)
            for j in range(8):
                a = j * np.pi / 4; q = np.array([np.cos(a), 0, np.sin(a)]); k.pipe([q * 2.8, q * 7, q * 11.1], 0, 'sov', steps=1, sec=G.rounded(G.rect(-1.0, -0.42, 1.0, 0.42), 0.2, 1), up=(0, 1, 0), upto=2)
    # belt box, lid open, belt inside
    with k.at((22, -15, 0)), k.use(mud=3.5, wear=1.4, rust=0.7, td=0.8):
        t = 0.3
        for y in (-6.9, 6.9): k.box(-5.9, y - t / 2, 0, 5.9, y + t / 2, 8.6, 'sov', 0.06, axis='x')
        for x in (-5.8, 5.8): k.box(x - t / 2, -6.9, 0, x + t / 2, 6.9, 8.6, 'sov', 0.06, axis='y')
        k.box(-5.8, -6.9, 0.1, 5.8, 6.9, 0.5, 'sov', 0.05, axis='x')
        for s in (-1, 1): k.ext(G.rounded(G.rect(-4.4, 1.6, 4.4, 6.8), 0.8, 2), s * 7.0 - 0.12, s * 7.0 + 0.12, 'sov', 'y', 0.1, upto=0)
        k.pipe([(5.85, -2, 6.2), (6.7, -1.6, 6.0), (6.7, 1.6, 6.0), (5.85, 2, 6.2)], 0.25, 'steel', 6, upto=0)
        with k.at((0, 6.9, 8.6), R('x', 14)): k.box(-6.0, 0.0, 0.0, 6.0, 0.35, 6.4, 'sov', 0.1, axis='x', upto=3)
        # the belt: packed in two layers, its loading end thrown over the edge
        with k.use(td=0.5): k.box(-5.7, -6.7, 4.3, 5.7, 6.7, 4.55, 'void', 0, 0, upto=2)
        with k.use(mud=0.0, wear=0.5):
            _belt127(k, [(6.0, 7.0), (2.6, 6.7), (-0.6, 7.0), (-3.4, 6.9), (-5.2, 8.2), (-6.9, 9.55), (-8.1, 8.6), (-8.35, 6.6), (-8.3, 2.0)], -4.75, 8, 3, True)
            _belt127(k, [(-6.1, 5.3), (0.0, 5.4), (6.2, 5.3)], -4.65, 7, 0, n=8, lite=True, upto=0)


# ---------------------------------------------------------------- door guns
C762 = (3.55, 0.41, 0.295, 2.7, 3.0, 0.27, 4.9)


def _rays(poly, cen, an):
    """distance from cen to the outline along each angle (the outline is star-shaped about cen)"""
    a = np.asarray(poly, float) - cen; e = np.roll(a, -1, 0) - a; d = np.column_stack([np.cos(an), np.sin(an)]); cr = lambda p, q: p[..., 0] * q[..., 1] - p[..., 1] * q[..., 0]
    den = cr(d[:, None], e[None]); den = np.where(np.abs(den) < 1e-12, 1e-12, den); t = cr(a, e)[None] / den; u = cr(a[None], d[:, None]) / den
    return np.where((u > -1e-6) & (u < 1 + 1e-6) & (t > 0), t, 0).max(1)


def _loop(cen, *polys):
    """angles, from -pi, at which all the outlines have their corners"""
    v = np.vstack([np.asarray(p, float) for p in polys]) - cen; a = np.sort(np.r_[-np.pi, np.arctan2(v[:, 1], v[:, 0])]); a = a[np.r_[True, np.diff(a) > 2e-3]]; return a[a < np.pi - 2e-3]


def _frame(k, outer, inner, c0, c1, mat, axis='y', bev=(0.2, 0.1), ro=0.0, ri=0.0, seg=3, caps=(1, 1), hole=3, upto=None, share=None, fx=None):
    """a plate with a real opening: outline and hole (both star-shaped about the hole's middle) extruded across axis like Kit.ext, edges chamfered
    by bev = (outside, hole). ro, ri: corner radii (keep ro over the outside bevel, or its corner folds over). hole: last LOD that keeps the opening."""
    L = k.lod; outer, inner = [np.asarray(p, float)[:: 1 if geo.poly_area(p) > 0 else -1] for p in (outer, inner)]; cen = (inner.min(0) + inner.max(0)) / 2; M_ = G.AXES[axis]; flip = np.linalg.det(M_) < 0
    rd = lambda p, r, l: G.rounded(p, r, seg if l == 0 else 1) if r and l < 2 else p
    po, pi_ = rd(outer, ro, L), rd(inner, ri, L); dr = lambda q: np.column_stack([np.cos(q), np.sin(q)]); an = _loop(cen, po, pi_) if L <= hole else _loop(cen, po); n = len(an); th = abs(c1 - c0); c0, c1 = sorted((c0, c1))
    O = cen + dr(an) * _rays(po, cen, an)[:, None]; I = cen + dr(an) * _rays(pi_, cen, an)[:, None] if L <= hole else np.repeat(cen[None], n, 0)
    bo, bi = [min(b, th * 0.45) if L < 2 else 0.0 for b in bev]; Ob = geo.offset_poly(O, -bo) if bo else O; Ib = geo.offset_poly(I, bi) if bi and L <= hole else I
    pc = G.Piece(); f = {'fx': fx} if fx else {}; ff = lambda F: np.asarray(F)[:, ::-1] if flip else np.asarray(F)
    def w3(ab, c): cc = np.full(len(ab), float(c)); return np.column_stack([ab, cc]) @ M_.T
    i = np.arange(n); j = (i + 1) % n
    for po_, P, b, inn in ((rd(outer, ro, 0), O, bo, 0), (rd(inner, ri, 0), I, bi, 1)):
        a0 = _loop(cen, po_); q = cen + dr(a0) * _rays(po_, cen, a0)[:, None]; arc = np.r_[0, np.cumsum(np.linalg.norm(np.roll(q, -1, 0) - q, axis=1))]; uu = np.interp(np.r_[an, np.pi], np.r_[a0, np.pi], arc / arc[-1])
        c = pc.chart(arc[-1], th, mat, **f); lv = [c0 + b * caps[0], c1 - b * caps[1]]; Q = np.vstack([P, P[:1]])
        if inn and L > hole: continue
        F = np.vstack([np.column_stack([i, i + 1, i + n + 2]), np.column_stack([i, i + n + 2, i + n + 1])]); F = F[:, ::-1] if inn else F
        pc.put(np.vstack([w3(Q, l) for l in lv]), np.vstack([np.column_stack([uu, np.full(n + 1, (l - c0) / th)]) for l in lv]), ff(F), c, 52.0)
    mn, mx = outer.min(0), outer.max(0); ex = mx - mn
    for e, (c, sg) in enumerate(((c0, -1), (c1, 1))):
        if not caps[e]: continue
        ch = pc.chart(ex[0], ex[1], mat, **f); T = lambda ab: np.clip((ab - mn) / ex, 0, 1) * ([1, 1] if sg > 0 else [-1, 1]) + ([0, 0] if sg > 0 else [1, 0])
        V = [w3(Ib, c), w3(Ob, c)]; F = [np.column_stack([i, i + n, j + n]), np.column_stack([i, j + n, j])]; t = [T(Ib), T(Ob)]
        if bo: V.append(w3(O, c - sg * bo)); t.append(T(O)); F += [np.column_stack([i + n, i + 2 * n, j + 2 * n]), np.column_stack([i + n, j + 2 * n, j + n])]
        if bi and L <= hole: m = len(V) * n; V.append(w3(I, c - sg * bi)); t.append(T(I)); F += [np.column_stack([i + m, i, j]), np.column_stack([i + m, j, j + m])]
        F = np.vstack(F); pc.put(np.vstack(V), np.vstack(t), ff(F if sg > 0 else F[:, ::-1]), ch, 52.0)
    k.emit(pc, upto, share)


def _sheet(k, P, th, mat, fx=None, upto=None, flip=False):
    """cloth or thin plate on a surface: P (nu, nv, 3) points just above it, raised by th, its edges turned down into it"""
    P = np.asarray(P, float); N = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)); N /= np.linalg.norm(N, axis=2, keepdims=True); N = -N if flip else N; nu, nv = P.shape[:2]; pc = G.Piece()
    au, av = [np.linalg.norm(np.diff(P, axis=a), axis=2).sum(a).mean() for a in (0, 1)]; w, h = au + 2 * th, av + 2 * th; c = pc.chart(w, h, mat, **({'fx': fx} if fx else {}))
    A = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1))]) + th; B = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2).mean(0))]) + th; A[-1], B[-1] = w - th, h - th
    pad = lambda Q: np.pad(Q, ((1, 1), (1, 1), (0, 0)), 'edge'); V = pad(P + N * th); Vd = pad(P - N * 0.08); ed = np.zeros((nu + 2, nv + 2), bool); ed[[0, -1]] = 1; ed[:, [0, -1]] = 1; V[ed] = Vd[ed]
    U, W = np.meshgrid(np.r_[0, A, w] / w, np.r_[0, B, h] / h, indexing='ij'); m = nv + 2; i = (np.arange(nu + 1)[:, None] * m + np.arange(m - 1)).ravel(); F = np.vstack([np.column_stack([i, i + m, i + m + 1]), np.column_stack([i, i + m + 1, i + 1])])
    pc.put(V.reshape(-1, 3), np.column_stack([U.ravel(), W.ravel()]), F[:, ::-1] if flip else F, c, 60.0); k.emit(pc, upto)


def _hider(k, prof, xa, xb, lands, per, floor, mat):
    """flash hider wall: profile (x, r) outside, `lands` bars of `per` sides each between xa and xb with one side of open slot between them, cut down to
    a floor (radius at xa, at xb) that lies outside the bore cone. Other LODs: a plain tube on the same texels, so the slots stay visible"""
    p = np.asarray(prof, float); L = k.lod; ns = lands * (per + 1); x0, x1 = p[0, 0], p[-1, 0]; R_ = p[:, 1].max(); w, h = 2 * np.pi * R_, x1 - x0; v = lambda x: (np.asarray(x) - x0) / h; pc = G.Piece(); jg = [j for j in range(ns) if j % (per + 1) == per]
    c = pc.chart(w, h, mat, fx=('gap', [(j / ns, float(v(xa)), (j + 1) / ns, float(v(xb))) for j in jg])); at_ = lambda x, r, t: np.array([x, r * np.cos(t), r * np.sin(t)])
    if L == 0:
        for i in range(len(p) - 1):
            mid = p[i, 0] >= xa - 1e-6 and p[i + 1, 0] <= xb + 1e-6; s = np.array([j for j in range(ns) if not (mid and j in jg)]); t = np.arange(ns + 1) * 2 * np.pi / ns
            V = np.vstack([np.column_stack([np.full(ns + 1, p[e, 0]), p[e, 1] * np.cos(t), p[e, 1] * np.sin(t)]) for e in (i, i + 1)]); pc.put(V, np.vstack([np.column_stack([np.linspace(0, 1, ns + 1), np.full(ns + 1, v(p[e, 0]))]) for e in (i, i + 1)]), np.vstack([np.column_stack([s, s + 1, s + ns + 2]), np.column_stack([s, s + ns + 2, s + ns + 1])]), c, 62.0, row=i)
        ra, rb = np.interp([xa, xb], p[:, 0], p[:, 1]); fa, fb = floor
        for j in jg:
            t0, t1 = [q * 2 * np.pi / ns for q in (j, j + 1)]; u0, u1 = j / ns, (j + 1) / ns; du = (u1 - u0) * 0.2; va, vb = v(xa), v(xb); dv = 0.04 * (vb - va)
            o = [at_(xa, ra, t0), at_(xa, ra, t1), at_(xb, rb, t1), at_(xb, rb, t0)]; f = [at_(xa, fa, t0), at_(xa, fa, t1), at_(xb, fb, t1), at_(xb, fb, t0)]; To = [(u0, va), (u1, va), (u1, vb), (u0, vb)]; Tf = [(u0 + du, va + dv), (u1 - du, va + dv), (u1 - du, vb - dv), (u0 + du, vb - dv)]
            pc.put(f, Tf, [(0, 1, 2), (0, 2, 3)], c, 40.0)
            for a in range(4): b = (a + 1) % 4; pc.put([o[a], o[b], f[b], f[a]], [To[a], To[b], Tf[b], Tf[a]], [(0, 1, 2), (0, 2, 3)], c, 40.0)
    else:
        ki = G._simplify(p, k.tol, False, 2); m = k.sides(R_, 20); t = np.linspace(0, 1, m + 1); q = np.arange(m)
        for i, j in zip(ki[:-1], ki[1:]): pc.put(np.vstack([np.column_stack([np.full(m + 1, p[e, 0]), p[e, 1] * np.cos(t * 2 * np.pi), p[e, 1] * np.sin(t * 2 * np.pi)]) for e in (i, j)]), np.vstack([np.column_stack([t, np.full(m + 1, v(p[e, 0]))]) for e in (i, j)]), np.vstack([np.column_stack([q, q + 1, q + m + 2]), np.column_stack([q, q + m + 2, q + m + 1])]), c, 76.0, row=1)
    k.emit(pc)


def _shells(k, path, x0, cal, pitch, mats, rim=None, pocket=False):
    """belted rifle rounds seen from close behind: primer in its pocket, bevelled base, extractor groove (or a rim). Links: three steel loops
    a round (M13), or the PK belt's open pockets joined by wire coils (pocket)"""
    L, r, rn, s0, s1, rb, oal = cal; q = G.smooth_path(np.column_stack([np.zeros(len(path)), np.asarray(path, float)]), 8); a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); prev = None
    base = [(0.045, 0.36 * r), (0.0, 0.43 * r)]; hd = [(0, rim * 0.93), (0.04, rim), (0.12, rim), (0.15, r * 0.95)] if rim else [(0, r * 0.90), (0.04, r), (0.12, r), (0.17, r * 0.84), (0.28, r * 0.84), (0.36, r)]
    for i, t in enumerate(np.arange(pitch * 0.5, a[-1], pitch)):
        y, z = np.interp(t, a, q[:, 1]), np.interp(t, a, q[:, 2]); dx = 0.03 * np.sin(i * 2.4)
        with k.at((x0 + dx, y, z)):
            k.turn(base + hd + [(s0, r * 0.95), (s1, rn), (L, rn)], mats[0], 14, upto=1, share=('case', cal), ph=i * 40); k.turn([(0.045, 0), (0.045, 0.36 * r)], 'copper', 9, upto=0, share=('primer', cal))
            k.turn([(L - 0.05, rb), (L + (oal - L) * 0.25, rb), (L + (oal - L) * 0.5, rb * 0.86), (L + (oal - L) * 0.75, rb * 0.56), (oal - 0.05, rb * 0.16), (oal, 0)], mats[1], 10, upto=1, share=('ball', cal))
            if pocket:
                d = np.degrees(np.arctan2(np.interp(t + 0.1, a, q[:, 2]) - np.interp(t - 0.1, a, q[:, 2]), np.interp(t + 0.1, a, q[:, 1]) - np.interp(t - 0.1, a, q[:, 1]))); a0, a1 = 128 + d, 412 + d
                k.turn([(0.75, r * 0.98), (0.75, r * 1.13), (2.15, r * 1.12), (2.15, r * 0.96)], 'park', 18, a0=a0, a1=a1, upto=0, share=('pocket', cal))
                for e, w in enumerate((a0, a1)): c, s = np.cos(np.radians(w)), np.sin(np.radians(w)); k.rod((0.74, c * r * 1.05, s * r * 1.05), (2.16, c * r * 1.04, s * r * 1.04), 0.05, 'park', n=6, upto=0, share=('lipp', cal))
            else:
                for e, (xa, xb) in enumerate(((0.78, 1.14), (1.22, 1.58), (1.66, 2.02))): k.turn([(xa, r * 0.98), (xa, r * 1.13), (xb, r * 1.13), (xb, r * 0.98)], 'park', 12, upto=0, share=('link', cal))
        if prev is not None:
            m = (y + prev[0]) / 2, (z + prev[1]) / 2; d = np.array([0, y - prev[0], z - prev[1]]); d /= np.linalg.norm(d)
            with k.at((x0, m[0], m[1]), np.stack([[1, 0, 0], d, np.cross([1, 0, 0], d)], 1)):
                if pocket: k.rod((0.85, 0, -0.10), (2.05, 0, -0.10), 0.13, 'park', n=8, upto=0, share=('coil', cal))
                else: k.box(0.78, -0.17, -0.19, 2.02, 0.17, 0.17, 'park', 0.05, axis='x', upto=0, share=('lnk', cal))
        prev = (y, z)


def bipod(k, x0, x1, z0, z1, y0, y1, mat='parkm', lug=(0.8, 0.6, 0.6), spike=False):
    """folded bipod: two-stage legs lying back under the barrel, each in a fork with a cross bolt; feet square to the leg, toe turned up.
    lug: the fork's inner face |y| and how far it stands below and above the bolt"""
    A, B = np.array([x0, y0, z0]), np.array([x1, y1, z1]); d = (B - A) / np.linalg.norm(B - A); ln = np.linalg.norm(B - A)
    for s in (-1, 1):
        with (k.mirror() if s < 0 else k.at()), k.inst('bipod' + mat):
            q = lambda t: A + d * t
            k.pipe([q(-0.35), q(9.0)], 0, mat, steps=1, sec=G.rounded(G.rect(-0.28, -0.38, 0.28, 0.38), 0.12, 1), upto=2); k.pipe([q(8.6), q(ln)], 0, mat, steps=1, sec=G.rounded(G.rect(-0.21, -0.28, 0.21, 0.28), 0.09, 1), upto=2); k.pipe([q(8.1), q(9.1)], 0, mat, steps=1, sec=G.rounded(G.rect(-0.36, -0.46, 0.36, 0.46), 0.12, 1), upto=0)
            k.rod(q(8.6) + [0, 0.3, 0], q(8.6) + [0, 0.62, 0], 0.2, 'steel', n=8, bev=0.04, upto=0)
            for a, b in ((lug[0], y0 - 0.29), (y0 + 0.29, y0 + 0.53)): k.ext(G.rounded(G.rect(x0 - 0.62, z0 - lug[1], x0 + 0.95, z0 + lug[2]), 0.3, 1), a, b, mat, 'y', 0.05, upto=1)
            k.box(x0 + 0.55, lug[0] + 0.03, z0 - lug[1] + 0.03, x0 + 0.92, y0 + 0.50, z0 + lug[2] - 0.03, mat, 0.08, upto=2)
            k.bolt((x0, y0 + 0.50, z0), (0, 1, 0), 0.32, 0.26, 'steel', 'hex'); k.bolt((x0, lug[0] + 0.03, z0), (0, -1, 0), 0.26, 0.12, 'steel', 'rivet')
            foot = [(-0.12, 0.72), (0.10, 0.72), (0.10, -0.42), (0.42, -0.86), (0.28, -0.98), (-0.12, -0.52)]
            with k.at(B): k.ext(foot, -0.55, 0.55, mat, 'y', 0.05, upto=1); k.box(-0.1, -0.30, -0.36, 0.7, 0.30, 0.36, mat, 0, 0.08, axis='x', upto=0); k.rod((-0.1, 0, 0.1), (-0.62 if spike else -0.24, 0, 0.1), 0.17, 'steel', r1=0.03 if spike else 0.17, n=8, upto=0)


def pintle(k, w, z1):
    with k.use(wear=0.5):
        k.turn([(-3.0, 0), (-3.0, 0.75), (-2.7, 0.95), (-1.9, 0.95), (-1.85, 0.86), (-1.6, 0.86), (-1.55, 0.95), (-0.9, 0.95), (-0.7, 1.45), (-0.1, 1.45), (0.0, 1.2), (0.0, 0)], 'steel', 16, axis='z')
        for s in (-1, 1):
            k.ext(G.rounded([(-2.2, -0.3), (2.2, -0.3), (1.6, z1), (-1.6, z1)], 0.4, 2), s * w, s * (w + 0.45), 'parkm', 'y', 0.1); k.bolt((0, s * (w + 0.50), z1 - 0.9), (0, s, 0), 0.5, 0.35, 'steel', 'hex')
            wa = [(w + 0.40, 0.80), (w + 0.52, 0.80), (w + 0.52, 0.3)]; k.turn(wa if s > 0 else [(-x, r) for x, r in wa[::-1]], 'steel', 12, axis='y', c=(0, 0, z1 - 0.9), upto=0)
        k.box(-2.2, -w, -0.35, 2.2, w, 0.15, 'parkm', 0.1, axis='x')


def _bag_z(x): return 4.48 - 0.16 * np.cos(np.pi * np.asarray(x) / 9.2) ** 2          # the top edge sags between the corners
def _bag_y(x, z): return 9.62 + 0.24 * np.sin(np.pi * np.clip((np.asarray(z) + 0.4) / 4.9, 0, 1)) + 0.045 * np.sin(1.7 * x + 0.9 * z) * np.sin(0.8 * x - 1.9 * z + 1.0)


def m60_bag(k):
    """100-round bandoleer: a card box in a sagging cloth bag, open at the feed end, flap thrown over the outside and tied down by two webbing straps"""
    L = k.lod; X, Y0, Y1 = 4.55, 4.35, 9.62; cen = np.array([0, 5.65]); raw = np.array(G.rect(-X, Y0, X, Y1)); mr = np.array(G.rect(-2.9, 4.82, 2.9, 6.5))
    def loops(l):
        o = G.rounded(raw, 0.45, 3) if l == 0 else G.rounded(raw, 0.45, 1) if l == 1 else raw; m = G.rounded(mr, 0.35, 2) if l == 0 else mr
        st = (1.3, 2.3)[l] if l < 2 else 99; e = [o] + [np.column_stack([np.linspace(a[0], b[0], max(2, int(np.ceil(np.linalg.norm(b - a) / st)) + 1)), np.linspace(a[1], b[1], max(2, int(np.ceil(np.linalg.norm(b - a) / st)) + 1))]) for a, b in zip(o, np.roll(o, -1, 0))]
        return o, m, _loop(cen, *e, m)
    o, m, an = loops(L); dr = np.column_stack([np.cos(an), np.sin(an)]); O = cen + dr * _rays(o, cen, an)[:, None]; I = cen + dr * _rays(m, cen, an)[:, None]; n = len(an); zt = _bag_z(O[:, 0])
    nr = np.roll(O, -1, 0) - np.roll(O, 1, 0); nr = np.column_stack([nr[:, 1], -nr[:, 0]]); nr /= np.linalg.norm(nr, axis=1, keepdims=True); near = np.clip(-nr[:, 1], 0, 1); far = np.clip(nr[:, 1], 0, 1)
    lv = [(0, .35), (.05, .09), (.18, 0), (.36, 0), (.54, 0), (.72, 0), (.88, 0), (.95, .07), (1, .30)] if L == 0 else [(0, .35), (.05, .05), (.45, 0), (.95, .05), (1, .30)] if L == 1 else [(0, 0), (.5, 0), (1, 0)]
    def ring_(f, ins):
        z = -0.4 + f * (zt + 0.4); b = _bag_y(O[:, 0], z) - Y1; b = np.where(far > 0.5, b * far, (0.20 * np.sin(np.pi * f) + 0.04 * np.sin(2.6 * O[:, 1] + 1.7 * z)) * (1 - near)); return np.column_stack([O + nr * (b - ins * (1 - 0.5 * near))[:, None], z])
    pc = G.Piece(); a0 = loops(0)[2]; o0 = loops(0)[0]; q = np.column_stack([np.cos(a0), np.sin(a0)]) * _rays(o0, cen, a0)[:, None]; arc = np.r_[0, np.cumsum(np.linalg.norm(np.roll(q, -1, 0) - q, axis=1))]; u = np.interp(np.r_[an, np.pi], np.r_[a0, np.pi], arc / arc[-1]); i = np.arange(n); j = (i + 1) % n
    def band(R_, v, c):
        V = np.vstack([np.vstack([r, r[:1]]) for r in R_]); T = np.vstack([np.column_stack([u, np.full(n + 1, x)]) for x in v]); F = np.vstack([np.vstack([np.column_stack([i, i + 1, i + n + 2]), np.column_stack([i, i + n + 2, i + n + 1])]) + e * (n + 1) for e in range(len(R_) - 1)]); pc.put(V, T, F, c, 66.0, row=1)
    side = [ring_(f, ins) for f, ins in lv]; band(side, [f for f, _ in lv], pc.chart(arc[-1], 4.9, 'bag'))
    lo_, ex = raw.min(0) - 0.3, np.ptp(raw, axis=0) + 0.6; T = lambda P: (P[:, :2] - lo_) / ex
    c = pc.chart(ex[0], ex[1], 'bag'); b0 = side[0]; pc.put(np.vstack([b0, [[0, 7.0, -0.4]]]), np.vstack([T(b0), T(np.array([[0, 7.0]]))]), np.column_stack([j, i, np.full(n, n)]), c, 66.0)
    top = side[-1]; mid = lambda t, z: np.column_stack([top[:, :2] * (1 - t) + I * t, np.broadcast_to(z, (n,))]); rs = [top, mid(0.5, zt + 0.05), mid(0.82, 4.70), mid(1.0, 4.60)] if L < 2 else [top, mid(1.0, 4.6)]
    c = pc.chart(ex[0], ex[1], 'bag'); V = np.vstack(rs); F = np.vstack([np.vstack([np.column_stack([i, j, j + n]), np.column_stack([i, j + n, i + n])]) + e * n for e in range(len(rs) - 1)]); pc.put(V, T(V), F, c, 66.0, row=1)
    ins = lambda s, z: np.column_stack([cen + (I - cen) * s, np.full(n, z)]); band([ins(1.0, 4.6), ins(0.975, 2.45)], [1, 0], pc.chart(14.0, 2.15, 'bag')); k.emit(pc)
    h = G.rounded(G.rect(-2.92, 4.80, 2.92, 6.52), 0.36, 3); h = np.vstack([[[-0.5, 6.52]], h[np.argsort(-((np.arctan2(h[:, 1] - 5.66, h[:, 0]) - np.pi / 2 - 0.05) % (2 * np.pi)))], [[-0.5, 6.52]]])
    k.pipe(np.column_stack([h, np.full(len(h), 4.66)]), 0.12, 'bag', 7, steps=1, upto=1)          # rolled hem round the mouth
    k.box(-2.88, 4.84, 2.4, 2.88, 6.48, 2.56, 'void', 0, upto=3)
    def zc(x, y):            # height of the bag's top at (x, y): what the flap and the straps lie on
        p = np.array([[x, y]]) - cen; a = np.arctan2(p[:, 1], p[:, 0]); e = cen + np.column_stack([np.cos(a), np.sin(a)]) * _rays(raw, cen, a)[:, None]; r1 = np.hypot(*(e - cen)[0]) - 0.30; r0 = _rays(mr, cen, a)[0]; b = float(_bag_z(e[0, 0]))
        return float(np.interp((r1 - np.hypot(*p[0])) / (r1 - r0), [0, 0.5, 0.82, 1.0], [b, b + 0.05, 4.70, 4.60]))
    # flap over the outside, straps round it all, buckles; hem, folds and stencil come from the material
    nu, nv = ((13, 3), (7, 1), (3, 1), (2, 1))[L]; P = []
    for x in np.linspace(-4.05, 4.05, nu):
        z = float(_bag_z(x)); e = 2.55 + 0.05 * np.sin(1.3 * x + 0.4) + 0.02 * np.sin(3.1 * x + 1); y = lambda h: float(_bag_y(x, h)) + 0.03; P.append(G.smooth_path([(x, 6.95, zc(x, 6.95) + 0.02), (x, 8.1, zc(x, 8.1) + 0.02), (x, 9.22, z + 0.03), (x, y(z - 0.3) - 0.04, z - 0.27), (x, y(3.5), 3.5), (x, y(e) + 0.03, e)], nv))
    _sheet(k, P, 0.09, 'bag', fx=('stitch', 0.24, 'lrt'), upto=2, flip=False)
    for s in (-1, 1):
        x = s * 3.42; z = float(_bag_z(x)); y = lambda h, o: float(_bag_y(x, h)) + o
        k.pipe([(x, 4.31, 3.2), (x, 4.33, 0.2), (x, 4.62, -0.40), (x, 5.6, -0.46), (x, 8.6, -0.46), (x, 9.42, -0.36), (x, y(0.5, 0.05), 0.4), (x, y(2.0, 0.06), 2.0), (x, y(2.7, 0.17), 2.75), (x, y(3.6, 0.17), 3.6), (x, y(4, 0.12), z - 0.22), (x, 9.24, z + 0.16), (x, 8.0, zc(x, 8.0) + 0.14), (x, 7.0, zc(x, 7.0) + 0.14), (x, 6.6, zc(x, 6.6) + 0.06), (x, 5.6, zc(x, 5.6) + 0.05), (x, 4.75, zc(x, 4.75) + 0.05), (x, 4.36, 4.42), (x, 4.31, 3.9)], 0, 'bag', steps=2, sec=G.rect(-0.045, -0.3, 0.045, 0.3), up=(1, 0, 0), upto=1)
        yb = y(1.95, 0.10); _frame(k, G.rect(x - 0.44, 1.62, x + 0.44, 2.22), G.rect(x - 0.30, 1.76, x + 0.30, 2.08), yb - 0.03, yb + 0.08, 'steel', bev=(0.03, 0.03), ro=0.12, seg=2, upto=0); k.rod((x - 0.36, yb + 0.05, 1.92), (x + 0.36, yb + 0.05, 1.92), 0.05, 'steel', n=6, upto=0)
        k.box(x - 0.28, y(1.35, 0.06), 1.05, x + 0.28, y(1.35, 0.14), 1.62, 'bag', 0.03, axis='z', upto=0)


def m60_gun(k):
    """M60: stamped receiver with a real ejection port, feed cover, ribbed trough of a hand guard, black butt and grip, gas cylinder, folded bipod,
    100-round bandoleer on the feed side. The carrying handle belongs to the receiver and lies folded to the left, as for firing"""
    S = (-1, 1)
    with k.use(heat=0.6, wear=0.45), k.at((0, 0, 4.0)):
        k.turn([(9, 1.06), (12.6, 1.06), (12.9, 0.98), (24, 0.92), (25, 0.78), (40.4, 0.70)], 'parkm', 16)
        _hider(k, [(40.2, 0.96), (40.35, 1.04), (41.4, 1.04), (45.3, 0.99), (45.75, 0.98), (46.0, 0.86)], 41.4, 45.3, 3, 5, (0.60, 0.60), 'parkm')
        k.turn([(40.2, 0.68), (40.2, 0.97)], 'parkm', 18); k.turn([(46.0, 0.86), (46.0, 0.50), (45.8, 0.45), (43.2, 0.42), (43.2, 0.23)], 'parkm', 18, upto=3); k.turn([(43.2, 0.24), (41.6, 0.24), (41.6, 0)], 'void', 10, upto=1)
        k.turn([(36.9, 0.72), (36.9, 0.95), (37.1, 1.02), (39.1, 1.02), (39.3, 0.95), (39.3, 0.70)], 'parkm', 16, upto=1); k.box(37.0, -0.42, 0.7, 39.2, 0.42, 1.45, 'parkm', 0.12, upto=1)
        k.ext([(37.2, 1.35), (39.0, 1.35), (38.85, 1.75), (38.45, 2.9), (37.95, 2.9), (37.7, 1.75)], -0.13, 0.13, 'steel', 'y', 0.03, upto=1); k.rod((38.1, -0.5, 1.15), (38.1, 0.5, 1.15), 0.14, 'steel', n=8, upto=0)
    # carrying handle, folded down to the left: its pivot on the receiver's front, the grip resting on the edge of the hand guard
    with k.use(wear=0.8):
        k.box(8.5, 0.15, 5.0, 10.1, 1.15, 5.75, 'parkm', 0.12, axis='x', upto=2); k.rod((8.25, 0.65, 5.45), (10.55, 0.65, 5.45), 0.20, 'steel', n=10, bev=0.05, upto=0)
        k.pipe([(9.9, 0.65, 5.45), (10.35, 0.65, 5.45), (10.7, 0.85, 5.55), (11.2, 1.8, 5.75), (12.0, 2.32, 5.42), (12.8, 2.36, 5.2), (17.2, 2.36, 5.2)], 0.17, 'parkm', 9, upto=2)
    with k.use(hand=0.5): k.turn([(12.6, 0.14), (12.6, 0.36), (12.8, 0.50), (13.6, 0.56), (15.0, 0.59), (16.4, 0.56), (17.0, 0.50), (17.2, 0.36), (17.2, 0.0)], 'polym', 14, c=(0, 2.36, 5.2), upto=2)
    # gas cylinder with its nut, port block and extension; bipod clamp
    with k.use(heat=0.4, wear=0.45):
        k.turn([(9, 0.86), (24.4, 0.86), (24.5, 0.78), (24.8, 0.78), (24.9, 0.86), (27.2, 0.86), (27.6, 1.0), (30.6, 1.0), (31.0, 0.72), (31.6, 0.72), (31.7, 0.62)], 'parkm', 16, c=(0, 0, 2.05)); k.turn([(31.7, 0.62), (31.7, 0)], 'parkm', 16, c=(0, 0, 2.05), upto=3); k.box(27.8, -0.65, 2.1, 30.2, 0.65, 4.0, 'parkm', 0.15, upto=2); k.bolt((31.7, 0, 2.05), (1, 0, 0), 0.5, 0.35, 'steel', 'hex')
        k.turn([(28.2, 0.80), (28.2, 1.06), (28.35, 1.12), (29.65, 1.12), (29.8, 1.06), (29.8, 0.76)], 'parkm', 16, c=(0, 0, 4), upto=1)
        k.turn([(34.4, 0.72), (34.4, 1.18), (34.5, 1.25), (36.3, 1.25), (36.4, 1.18), (36.4, 0.72)], 'parkm', 16, c=(0, 0, 4), upto=2); bipod(k, 35.4, 16.0, 3.0, 1.05, 1.35, 2.6)
    # hand guard: an open trough, the barrel lies free in it
    with k.use(wear=0.8, hand=0.25):
        k.ext([(-1.75, 1.75), (-1.62, 1.35), (-1.15, 0.75), (-0.8, 0.55), (0.8, 0.55), (1.15, 0.75), (1.62, 1.35), (1.75, 1.75), (1.75, 4.45), (1.62, 4.7), (1.32, 4.7), (1.3, 4.55), (1.3, 3.05), (1.1, 2.85), (-1.1, 2.85), (-1.3, 3.05), (-1.3, 4.55), (-1.32, 4.7), (-1.62, 4.7), (-1.75, 4.45)], 10.2, 23.8, 'polym', 'x', 0.12, lo=[(-1.75, 1.75), (-1.0, 0.55), (1.0, 0.55), (1.75, 1.75), (1.75, 4.7), (-1.75, 4.7)])
        k.box(23.55, -1.86, 1.55, 24.0, 1.86, 2.75, 'parkm', 0.08, axis='y', upto=0)
        for s in S:
            for x in np.arange(12.0, 22.6, 1.0):
                with (k.mirror() if s < 0 else k.at()), k.inst('m60rib'): k.ext(G.rect(x, 2.25, x + 0.45, 4.2), 1.70, 1.97, 'polym', 'y', 0.10, upto=0)
            k.bolt((11.0, s * 1.74, 2.6), (0, s, 0), 0.34, 0.12, 'steel', 'screw')
    # receiver: the right wall is a plate with the ejection port cut through it, the bolt behind
    rc = [(-14.2, 1.3), (10.4, 1.3), (10.4, 5.2), (-14.2, 5.5)]
    with k.use(oil=0.4, wear=0.5):
        k.ext(rc, -1.2, 1.55, 'parkm', 'y', 0.2, 0.25, caps=(0, 1)); _frame(k, rc, G.rect(-2.9, 2.85, 2.2, 4.6), -1.55, -1.2, 'parkm', bev=(0.2, 0.04), ro=0.25, ri=0.18, seg=1, caps=(1, 0), hole=1); k.box(-3.0, -1.24, 2.75, 2.3, -1.14, 4.7, 'void', 0, upto=1)
        with k.use(wear=0.8): k.turn([(-3.0, 0.62), (-1.25, 0.62), (-1.1, 0.55), (-1.1, 0.0)], 'steel', 14, c=(0, -0.82, 3.75), upto=0); k.box(-1.12, -1.32, 3.55, -0.75, -1.2, 3.95, 'steel', 0.03, upto=0)
        _frame(k, G.rect(-3.12, 2.63, 2.42, 4.82), G.rect(-2.9, 2.85, 2.2, 4.6), -1.67, -1.5, 'parkm', bev=(0.05, 0.04), ro=0.3, ri=0.18, seg=1, upto=0)
        with k.use(wear=0.15):
            for s in S:
                k.ext([(-12.8, 2.1), (-3.7, 2.1), (-3.7, 3.7), (-12.8, 3.7)], s * 1.5, s * 1.66, 'parkm', 'y', 0.1, 0.4, upto=1)
                for x, z in ((-13.4, 1.9), (-13.4, 4.9), (9.7, 1.9), (9.7, 4.6), (6.6, 1.9), (3.4, 1.9), (-6.0, 1.75), (-3.2, 1.75)): k.bolt((x, s * 1.54, z), (0, s, 0), 0.24, 0.13, 'parkm', 'rivet')
            k.ext(G.slot(4.3, 2.9, 8.8, 3.7), 1.5, 1.62, 'parkm', 'y', 0.07, upto=0); k.ext(G.slot(4.3, 2.9, 8.8, 3.7), -1.62, -1.5, 'parkm', 'y', 0.07, upto=0)
        # cover: hinge, rib, latch with its thumb lever, the sheet lip over the feedway
        k.ext([(-7.4, 5.2), (7.8, 5.1), (7.8, 6.3), (6.6, 7.1), (-4.6, 7.2), (-7.4, 6.5)], -1.75, 1.75, 'parkm', 'y', 0.35, 0.3, lo=[(-7.4, 5.2), (7.8, 5.1), (7.5, 7.1), (-4.6, 7.2), (-7.4, 6.4)]); k.ext([(-3.6, 7.05), (5.2, 6.95), (4.6, 7.35), (-3.0, 7.45)], -0.55, 0.55, 'parkm', 'y', 0.14, upto=1)
        with k.use(wear=0.15):
            for s in S: k.ext([(-3.6, 7.12), (4.8, 7.02), (4.4, 7.17), (-3.2, 7.27)], s * 0.95, s * 1.25, 'parkm', 'y', 0.06, upto=0)
        k.rod((7.2, -1.95, 5.6), (7.2, 1.95, 5.6), 0.32, 'steel', n=12, bev=0.08, upto=0); k.box(6.7, -1.2, 5.0, 8.2, 1.2, 5.6, 'parkm', 0.12, axis='y', upto=0)
        with k.use(wear=1.0, hand=0.4):
            k.box(-8.1, -1.9, 5.2, -6.7, -1.3, 6.15, 'parkm', 0.12, axis='x', upto=0); k.rod((-7.0, -2.0, 5.65), (-7.0, -1.6, 5.65), 0.22, 'steel', n=10, bev=0.05, upto=0)
            k.ext([(-6.7, 5.45), (-6.7, 5.9), (-7.4, 6.05), (-8.9, 6.12), (-9.0, 5.98), (-7.6, 5.6)], -2.18, -1.86, 'parkm', 'y', 0.06, upto=0)
            for x in (-8.8, -8.55, -8.3): k.box(x - 0.06, -2.20, 6.02, x + 0.06, -1.84, 6.17, 'parkm', 0.02, axis='y', upto=0)
            k.box(-3.6, 1.5, 4.35, 3.6, 4.1, 4.65, 'parkm', 0.08, upto=1); k.box(-3.6, 3.98, 4.08, 3.6, 4.12, 4.6, 'parkm', 0.05, axis='x', upto=0)
            for x in (-3.3, 3.1): k.box(x, 1.5, 4.6, x + 0.2, 2.35, 5.7, 'parkm', 0.05, axis='y', upto=0)
            k.ext(G.rounded([(1.68, 5.66), (2.12, 5.60), (2.22, 5.68), (2.22, 5.78), (2.1, 5.90), (1.68, 6.02)], 0.05, 1), -3.4, 3.4, 'parkm', 'x', 0.04, upto=0)
        k.box(-3.12, 1.70, 4.6, 3.12, 1.785, 5.7, 'void', 0, upto=1)
        for x in (-1.7, -0.2, 1.3): k.ext([(1.75, 5.7), (2.08, 5.7), (1.9, 5.57), (1.75, 5.54)], x - 0.14, x + 0.14, 'steel', 'x', 0.02, upto=0)
        for x in (-2.9, 2.9): k.ext([(1.5, 4.4), (3.7, 4.4), (1.5, 3.2)], x - 0.1, x + 0.1, 'parkm', 'x', 0.03, upto=0)
    # rear sight: hinged leaf with its range plate, notched slide, elevation wheel (right) and windage knob (left)
    with k.use(wear=0.7):
        k.box(-11.4, -0.95, 5.3, -8.2, 0.95, 6.05, 'parkm', 0.12); k.bolt((-8.7, 0, 6.04), (0, 0, 1), 0.3, 0.1, 'steel', 'screw')
        for s in S:
            k.box(-10.2, s * 0.62, 5.9, -9.9, s * 0.92, 8.3, 'parkm', 0.05, axis='z', upto=1); k.ext(G.rounded(G.rect(-10.5, 5.95, -9.6, 6.55), 0.25, 3), s * 0.94, s * 1.12, 'parkm', 'y', 0.04, upto=0)
            k.box(-10.42, s * 0.14, 7.38, -9.78, s * 1.02, 8.0, 'parkm', 0.04, axis='y', upto=1)
        k.box(-10.2, -0.92, 8.1, -9.9, 0.92, 8.32, 'parkm', 0.05, axis='y', upto=1); k.box(-10.2, -0.7, 5.95, -9.9, 0.7, 6.3, 'parkm', 0.05, axis='y', upto=0); k.box(-10.36, -0.16, 7.38, -9.84, 0.16, 7.72, 'parkm', 0.02, axis='y', upto=0)
        for i in range(9): k.box(-10.225, -0.90 + 0.13 * (i % 2), 6.36 + 0.112 * i, -10.19, -0.66, 6.40 + 0.112 * i, 'white', 0, 0, axis='y', upto=0)
        k.rod((-10.05, -1.15, 6.25), (-10.05, 1.15, 6.25), 0.13, 'steel', n=8, upto=0)
        with k.use(knurl=1.0, wear=0.9): k.rod((-10.1, -1.0, 7.68), (-10.1, -1.36, 7.68), 0.34, 'parkm', n=16, bev=0.05, upto=0); k.rod((-9.0, 0.9, 5.72), (-9.0, 1.42, 5.72), 0.38, 'parkm', n=16, bev=0.06, upto=0)
    # cocking handle in its guide rail
    with k.use(wear=0.6, oil=0.6):
        _frame(k, G.rect(-12.7, 3.98, -3.5, 4.62), G.rect(-12.4, 4.17, -3.8, 4.43), -1.76, -1.5, 'parkm', bev=(0.06, 0.03), ro=0.2, ri=0.1, seg=1, hole=1, upto=1); k.box(-12.5, -1.60, 4.1, -3.7, -1.54, 4.5, 'void', 0, axis='x', upto=0)
        for x in (-12.2, -8.1): k.bolt((x, -1.75, 4.52 if x > -9 else 4.08), (0, -1, 0), 0.09, 0.04, 'steel', 'rivet')
    with k.use(wear=1.0, hand=0.6):
        k.box(-5.3, -2.0, 3.96, -4.0, -1.58, 4.64, 'steel', 0.08, axis='x', upto=1); k.rod((-4.6, -1.9, 4.3), (-4.6, -2.62, 4.3), 0.28, 'parkm', n=12, bev=0.05, upto=0)
        k.pipe([(-4.25, -2.52, 4.36), (-4.7, -2.66, 4.32), (-5.3, -2.80, 4.22), (-5.9, -2.84, 4.06)], 0, 'parkm', steps=3, sec=G.rounded(G.rect(-0.16, -0.42, 0.16, 0.42), 0.1, 2), scale=(1, 1, 0.95, 0.8), upto=1)
    # butt: ferrule, raised borders, steel shoulder rest on its hinge, sling swivel
    bt = [(-14.0, 5.5), (-14.0, 1.6), (-19.5, 1.2), (-28.6, -1.6), (-29.7, -1.4), (-29.9, 6.0), (-28.8, 6.5), (-21, 6.0)]
    with k.use(hand=0.35, seam=1.0, wear=0.8):
        k.ext(bt, -1.15, 1.15, 'polym', 'y', 0.4, 0.5, 3, lo=[(-14, 5.5), (-14, 1.6), (-19.5, 1.2), (-29.8, -1.6), (-29.9, 6.4)])
        ol = [(-16.0, 4.85), (-16.0, 2.1), (-19.6, 1.85), (-28.4, -0.85), (-28.7, 5.75), (-21.0, 5.35)]; il = [(-16.3, 4.58), (-16.3, 2.4), (-19.6, 2.15), (-28.12, -0.46), (-28.4, 5.45), (-21.0, 5.07)]
        for s in S: _frame(k, ol, il, s * 1.05, s * 1.22, 'polym', bev=(0.05, 0.05), ro=0.4, ri=0.3, seg=1, caps=(s < 0, s > 0), upto=0)
    with k.use(wear=0.6):
        k.ext(G.rounded(G.rect(-1.24, 1.42, 1.24, 5.58), 0.3, 2), -14.75, -14.0, 'parkm', 'x', 0.06, upto=1); [k.bolt((-14.45, s * 1.2, 3.4), (0, s, 0), 0.22, 0.12, 'steel', 'screw') for s in S]
        k.box(-30.1, -1.05, -1.5, -29.6, 1.05, 6.05, 'parkm', 0.15, 0.4, axis='x', upto=2); k.box(-30.08, -0.98, 5.6, -29.62, 0.98, 6.62, 'parkm', 0.1, axis='y', upto=0)
        for a, b in ((-0.95, -0.35), (0.35, 0.95)): k.rod((-29.62, a, 6.52), (-29.62, b, 6.52), 0.30, 'parkm', n=12, bev=0.04, upto=0)
        k.rod((-29.62, -1.05, 6.52), (-29.62, 1.05, 6.52), 0.15, 'steel', n=8, upto=0); k.box(-29.7, -0.3, 6.1, -28.4, 0.3, 6.66, 'parkm', 0.08, axis='x', upto=0)
        for z in (0.2, 4.4): k.bolt((-30.08, 0, z), (-1, 0, 0), 0.32, 0.10, 'steel', 'screw')
        k.box(-26.6, -0.35, -1.25, -25.2, 0.35, -0.55, 'parkm', 0.1, axis='x', upto=0); k.pipe([(-25.9, 0.42, -1.05), (-25.9, 0.75, -1.35), (-25.9, 0.72, -2.0), (-25.9, 0, -2.12), (-25.9, -0.72, -2.0), (-25.9, -0.75, -1.35), (-25.9, -0.42, -1.05)], 0.10, 'steel', 6, steps=3, upto=0); k.rod((-25.9, -0.5, -1.05), (-25.9, 0.5, -1.05), 0.13, 'steel', n=8, upto=0)
    # trigger group, set back so a finger fits between guard and pintle
    with k.use(hand=0.5, seam=1.0, grain=1.0, wear=0.8): k.ext([(-11.2, 1.0), (-6.9, 1.0), (-7.0, 0.35), (-7.45, -0.3), (-7.5, -1.2), (-8.3, -3.2), (-8.7, -3.5), (-11.2, -3.45), (-11.45, -3.1), (-10.75, -0.6), (-11.0, 0.1)], -0.92, 0.92, 'polym', 'y', 0.35, 0.3, 3, lo=[(-11.0, 1.0), (-7, 1.0), (-8.4, -3.5), (-11.4, -3.4)])
    with k.use(wear=0.55, oil=0.5):
        k.ext([(-11.7, 1.5), (-11.7, 0.75), (-11.3, 0.45), (-3.2, 0.45), (-2.5, 0.8), (-2.5, 1.5)], -1.0, 1.0, 'parkm', 'y', 0.12, upto=2); k.pipe([(-7.2, 0, 0.6), (-7.0, 0, -0.45), (-6.4, 0, -1.0), (-4.4, 0, -1.05), (-3.3, 0, -0.55), (-2.85, 0, 0.6)], 0, 'parkm', steps=4, sec=G.rect(-0.4, -0.08, 0.4, 0.08), up=(0, 1, 0), upto=1)
        k.pipe([(-4.9, 0, 0.6), (-5.2, 0, 0.0), (-5.1, 0, -0.45), (-4.76, 0, -0.70), (-4.66, 0, -0.74)], 0, 'steel', steps=4, sec=G.rounded(G.rect(-0.24, -0.13, 0.24, 0.13), 0.08, 2), up=(0, 1, 0), scale=(1, 1, 0.95, 0.8, 0.5), upto=0)
        for s in S: k.bolt((-3.4, s * 0.98, 1.05), (0, s, 0), 0.26, 0.12, 'steel', 'screw'); k.bolt((-10.6, s * 0.98, 1.0), (0, s, 0), 0.26, 0.12, 'steel', 'screw')
        with k.use(wear=1.0): k.rod((-8.2, 0.95, 0.98), (-8.2, 1.22, 0.98), 0.36, 'steel', n=14, bev=0.05, upto=0); k.ext(G.rounded([(-8.35, 0.80), (-7.1, 0.70), (-6.95, 0.98), (-7.1, 1.10), (-8.2, 1.2)], 0.1, 2), 1.12, 1.32, 'steel', 'y', 0.05, upto=0)
    # bandoleer: bracket on the receiver above the pintle, wire hooks, bag, belt
    with k.use(wear=0.8):
        k.box(-2.6, 1.5, 2.48, 2.6, 4.40, 2.72, 'parkm', 0.07, upto=1); k.box(-2.6, 1.5, 2.5, 2.6, 1.72, 3.5, 'parkm', 0.06, axis='x', upto=0); [k.bolt((x, 1.70, 3.1), (0, 1, 0), 0.26, 0.14, 'steel', 'screw') for x in (-2.0, 2.0)]
        for x in (-1.7, 1.7): k.pipe([(x, 4.9, 3.95), (x, 4.75, 4.74), (x, 4.42, 4.80), (x, 4.22, 4.4), (x, 4.2, 3.2), (x, 4.0, 2.72)], 0.09, 'steel', 6, steps=2, upto=0)
    m60_bag(k)
    with k.use(wear=0.35): _shells(k, [(1.55, 5.08), (2.9, 5.13), (4.2, 5.36), (5.1, 5.22), (5.72, 4.62), (5.98, 3.72), (5.32, 3.05), (5.0, 2.9)], -2.5, C762, 0.94, ('brass', 'copper'))
    with k.use(oil=0.2): pintle(k, 1.62, 2.4)


def pk_gun(k):
    """PK, first model: fluted barrel, long slotted conical flash hider, one-piece skeleton butt, ribbed top cover with a tangent sight. The belt box
    hangs on the left because the old model's does (a real PK feeds from the right), so the ejection port and its spring cover are on the right"""
    S = (-1, 1); C54 = (3.4, 0.39, 0.275, 2.45, 2.8, 0.25, 4.86)
    with k.use(heat=0.6, wear=0.45), k.at((0, 0, 4.0)):
        k.turn([(9.5, 1.07), (12.8, 1.07), (13.1, 0.97), (13.7, 0.97), (13.75, 0.88)], 'bluem', 18)
        fl = [((0.93 if i % 3 else 0.72) * np.cos(i * np.pi / 9), (0.93 if i % 3 else 0.72) * np.sin(i * np.pi / 9)) for i in range(18)]
        k.ext(fl, 11.0 if k.lod == 3 else 13.4, 31.4, 'bluem', 'x', 0.1, 0, lo=G.ring(1.0, 4, 45) if k.lod == 3 else G.ring(0.9, 6), caps=(0, 1)); k.turn([(31.2, 0.70), (31.2, 0.95), (31.8, 0.95), (32.0, 0.66), (39.8, 0.60)], 'bluem', 16)
        _hider(k, [(39.4, 0.78), (39.5, 0.83), (40.4, 0.86), (41.4, 0.92), (45.0, 1.12), (45.8, 1.16), (46.0, 1.10)], 41.4, 45.0, 5, 3, (0.45, 0.76), 'bluem')
        k.turn([(39.4, 0.58), (39.4, 0.79)], 'bluem', 20); k.turn([(46.0, 1.10), (46.0, 0.86), (45.8, 0.78), (42.0, 0.40), (42.0, 0.23)], 'bluem', 20, upto=3); k.turn([(42.0, 0.24), (40.4, 0.24), (40.4, 0)], 'void', 10, upto=1)
        k.turn([(36.4, 0.60), (36.4, 0.84), (36.55, 0.90), (38.85, 0.90), (39.0, 0.84), (39.0, 0.60)], 'bluem', 16, upto=1); k.ext([(36.5, 0.5), (38.9, 0.5), (38.35, 1.5), (38.3, 2.35), (37.1, 2.35), (37.05, 1.5)], -0.35, 0.35, 'bluem', 'y', 0.1, upto=2)
        k.turn([(37.15, 0.44), (37.1, 0.50), (37.1, 0.56), (37.2, 0.62), (38.2, 0.62), (38.3, 0.56), (38.3, 0.50), (38.25, 0.44), (37.15, 0.44)], 'bluem', 18, c=(0, 0, 2.82), upto=1); k.rod((37.7, 0, 2.2), (37.7, 0, 3.12), 0.085, 'steel', n=8, upto=0)
        # carrying handle on its barrel band
        with k.use(wear=0.7):
            k.turn([(14.4, 0.86), (14.4, 1.08), (14.5, 1.14), (15.7, 1.14), (15.8, 1.08), (15.8, 0.86)], 'bluem', 18, upto=1); k.box(14.6, 0.35, 0.7, 15.6, 1.15, 1.45, 'bluem', 0.1, axis='x', upto=0)
            k.pipe([(15.1, 0.5, 0.7), (15.1, 0.75, 1.2), (15.1, 1.05, 1.9), (15.15, 1.42, 2.75), (15.6, 1.55, 3.08), (16.3, 1.55, 3.1), (20.7, 1.55, 3.1)], 0.18, 'bluem', 9, upto=2)
        with k.use(hand=0.4): k.turn([(16.1, 0.12), (16.1, 0.36), (16.25, 0.48), (17.2, 0.55), (18.4, 0.57), (19.6, 0.55), (20.55, 0.48), (20.7, 0.36), (20.7, 0.0)], 'grip', 14, c=(0, 1.55, 3.1), upto=2)
    # gas tube, regulator, bands, bipod on its collar
    with k.use(heat=0.4, wear=0.45):
        k.turn([(9.5, 0.72), (30.4, 0.72), (30.6, 0.95), (33.2, 0.95), (33.3, 0.82), (33.6, 0.82), (33.7, 0.92), (34.2, 0.92), (34.4, 0.6)], 'bluem', 18, c=(0, 0, 2.05)); k.turn([(34.4, 0.6), (34.4, 0)], 'bluem', 18, c=(0, 0, 2.05), upto=3); k.box(31.0, -0.7, 2.0, 33.2, 0.7, 4.0, 'bluem', 0.2, 0.3, upto=2); k.bolt((34.38, 0, 2.05), (1, 0, 0), 0.34, 0.22, 'steel', 'screw')
        for x in (24.0,): k.box(x - 0.4, -0.58, 1.8, x + 0.4, 0.58, 3.7, 'bluem', 0.08, axis='z', upto=1); k.turn([(x - 0.55, 0.70), (x - 0.55, 0.80), (x - 0.48, 0.86), (x + 0.48, 0.86), (x + 0.55, 0.80), (x + 0.55, 0.70)], 'bluem', 18, c=(0, 0, 2.05), upto=1)
        k.turn([(29.6, 0.70), (29.6, 1.06), (29.7, 1.12), (31.1, 1.12), (31.2, 1.06), (31.2, 0.9)], 'bluem', 18, c=(0, 0, 2.05), upto=1); bipod(k, 30.8, 15.0, 1.5, 0.75, 1.30, 1.62, 'bluem', lug=(0.86, 0.5, 0.65), spike=True)
        k.pipe([(17.0, -1.62, 0.98), (17.0, -1.2, 1.02), (17.0, -0.85, 0.72), (17.0, 0, 0.62), (17.0, 0.85, 0.72), (17.0, 1.2, 1.02), (17.0, 1.62, 0.98)], 0.10, 'steel', 7, steps=3, upto=0)
    with k.use(oil=0.4, wear=0.5):
        k.ext([(-14.4, 1.3), (10.6, 1.3), (11.4, 2.0), (11.4, 4.6), (10.6, 5.1), (-14.4, 5.1)], -1.5, 1.5, 'bluem', 'y', 0.2, 0.2)
        with k.use(wear=0.15):
            for s in S:
                k.ext([(-12.6, 2.05), (-5.0, 2.05), (-5.0, 3.1), (-12.6, 3.1)], s * 1.45, s * 1.6, 'bluem', 'y', 0.08, 0.35, upto=1); k.ext(G.slot(4.0 if s < 0 else 5.5, 2.55, 9.2, 3.35), s * 1.45, s * 1.58, 'bluem', 'y', 0.07, upto=0)
                for x, z in ((-13.6, 1.9), (-13.6, 4.4), (10.3, 2.3), (6.6, 1.9), (3.4, 1.9), (-3.2, 1.9), (10.3, 4.3)): k.bolt((x, s * 1.49, z), (0, s, 0), 0.24, 0.13, 'bluem', 'rivet')
        # cover: ribs, hinge, latch button at the rear
        k.ext([(-13.6, 4.9), (7.6, 4.9), (7.6, 5.9), (6.4, 6.6), (-1.6, 6.7), (-3.2, 6.0), (-13.0, 5.9), (-13.6, 5.5)], -1.65, 1.65, 'bluem', 'y', 0.35, 0.25, lo=[(-13.6, 4.9), (7.6, 4.9), (7.3, 6.6), (-1.6, 6.7), (-3.2, 6.0), (-13.6, 5.8)])
        with k.use(wear=0.3):
            for y in (-0.8, 0.8): k.ext([(-12.4, 5.75), (-4.0, 5.85), (-4.4, 6.16), (-12.0, 6.07)], y - 0.25, y + 0.25, 'bluem', 'y', 0.12, upto=1)
        k.rod((7.0, -1.8, 5.3), (7.0, 1.8, 5.3), 0.3, 'steel', n=12, bev=0.08, upto=0)
        with k.use(wear=0.9, hand=0.4): k.box(-14.15, -0.5, 5.08, -13.2, 0.5, 5.5, 'steel', 0.08, axis='y', upto=0); [k.box(-14.2, -0.42, z, -14.1, 0.42, z + 0.07, 'steel', 0.02, axis='y', upto=0) for z in (5.16, 5.29)]
        # feed tray and the mouth the belt goes into
        with k.use(wear=0.9):
            k.box(-3.4, 1.4, 4.2, 3.0, 2.8, 4.5, 'bluem', 0.08, axis='x', upto=1); k.box(-3.4, 2.62, 3.9, 3.0, 2.8, 4.4, 'bluem', 0.05, axis='x', upto=0)
            for x in (-3.1, 2.75): k.box(x, 1.4, 4.45, x + 0.2, 2.75, 4.66, 'bluem', 0.05, axis='y', upto=0); k.box(x, 1.4, 4.45, x + 0.2, 2.15, 5.58, 'bluem', 0.05, axis='z', upto=0)
            k.ext(G.rounded([(1.58, 5.52), (2.02, 5.46), (2.12, 5.54), (2.12, 5.63), (2.0, 5.76), (1.58, 5.88)], 0.05, 1), -3.2, 3.05, 'bluem', 'x', 0.04, upto=0)
        k.box(-2.95, 1.60, 4.45, 2.8, 1.685, 5.58, 'void', 0, upto=1)
        for x in (-1.6, -0.2, 1.2): k.ext([(1.65, 5.58), (1.98, 5.58), (1.8, 5.45), (1.65, 5.42)], x - 0.14, x + 0.14, 'steel', 'x', 0.02, upto=0)
        # ejection port, its sprung cover shut
        _frame(k, G.rect(-2.85, 2.52, 2.65, 4.45), G.rect(-2.6, 2.75, 2.4, 4.2), -1.63, -1.4, 'bluem', bev=(0.05, 0.03), ro=0.25, ri=0.15, seg=2, hole=1, upto=1); k.box(-2.65, -1.525, 2.7, 2.45, -1.45, 4.25, 'void', 0, axis='x', upto=0)
        k.ext(G.rounded(G.rect(-2.52, 2.83, 2.32, 4.12), 0.12, 2), -1.60, -1.5, 'bluem', 'y', 0.03, upto=0); k.ext(G.slot(-1.9, 3.3, 1.7, 3.7), -1.68, -1.56, 'bluem', 'y', 0.05, upto=0)
        k.rod((-2.7, -1.64, 2.66), (2.5, -1.64, 2.66), 0.11, 'steel', n=8, upto=0); [k.rod((x - 0.35, -1.62, 2.68), (x + 0.35, -1.62, 2.68), 0.18, 'bluem', n=10, bev=0.03, upto=0) for x in (-1.6, 1.4)]
        # safety lever (left), above the grip
        with k.use(wear=1.0): k.rod((-7.4, 1.45, 1.72), (-7.4, 1.72, 1.72), 0.34, 'steel', n=14, bev=0.05, upto=0); k.ext(G.rounded([(-7.5, 1.5), (-6.2, 1.42), (-6.0, 1.62), (-6.2, 1.84), (-7.4, 1.96)], 0.1, 2), 1.62, 1.82, 'steel', 'y', 0.05, upto=0)
    # tangent rear sight riveted to the cover: base, ears, leaf with its range lines, slide, notch plate, windage knob
    with k.use(wear=0.7):
        k.ext([(-1.4, 6.5), (4.8, 6.5), (4.8, 6.85), (3.6, 6.92), (-1.4, 6.78)], -0.75, 0.75, 'bluem', 'y', 0.06, upto=1)
        for s in S: k.ext(G.rounded([(3.7, 6.5), (4.9, 6.5), (4.8, 7.12), (3.9, 7.12)], 0.2, 2), s * 0.72, s * 0.95, 'bluem', 'y', 0.04, upto=0); k.bolt((-0.9, s * 0.95, 6.62), (0, 0, 1), 0.16, 0.1, 'steel', 'rivet')
        k.rod((4.3, -1.05, 6.96), (4.3, 1.05, 6.96), 0.12, 'steel', n=8, upto=0); k.ext([(-1.45, 6.74), (3.6, 6.88), (4.45, 6.88), (4.45, 7.02), (3.6, 7.06), (-1.45, 6.93)], -0.5, 0.5, 'bluem', 'y', 0.03, upto=1)
        for i in range(10):
            x = -0.95 + 0.45 * i
            if i not in (3, 4): k.box(x - 0.035, -0.42 + 0.22 * (i % 2), 6.93 + 0.0257 * (x + 1.45) - 0.05, x + 0.035, 0.42 - 0.22 * (i % 2), 6.945 + 0.0257 * (x + 1.45), 'white', 0, 0, axis='y', upto=0)
        k.box(-1.55, -0.62, 6.74, -1.22, 0.62, 7.26, 'bluem', 0.03, axis='y', upto=1); [k.box(-1.55, s * 0.12, 7.2, -1.22, s * 0.62, 7.55, 'bluem', 0.03, axis='y', upto=1) for s in S]
        with k.use(wear=0.9): k.box(0.4, -0.72, 6.80, 1.1, 0.72, 7.13, 'steel', 0.05, axis='y', upto=0); [k.box(0.5, s * 0.70, 6.80, 1.0, s * 0.92, 7.08, 'bluem', 0.03, axis='y', upto=0) for s in S]
        with k.use(knurl=1.0, wear=0.9): k.rod((-1.385, -0.6, 7.05), (-1.385, -0.95, 7.05), 0.24, 'steel', n=14, bev=0.04, upto=0)
    # cocking handle in its slot (right)
    with k.use(oil=0.6, wear=0.6): _frame(k, G.rect(-11.6, 3.42, -3.1, 4.02), G.rect(-11.3, 3.60, -3.4, 3.84), -1.72, -1.45, 'bluem', bev=(0.06, 0.03), ro=0.2, ri=0.1, seg=2, hole=1, upto=1); k.box(-11.4, -1.55, 3.5, -3.3, -1.49, 3.94, 'void', 0, axis='x', upto=0)
    with k.use(hand=0.6, wear=1.0): k.box(-4.8, -1.96, 3.40, -3.5, -1.53, 4.04, 'steel', 0.08, axis='x', upto=1); k.turn([(-3.0, 0), (-3.0, 0.26), (-2.92, 0.36), (-2.6, 0.38), (-2.2, 0.30), (-1.9, 0.30)], 'bluem', 14, axis='y', c=(-4.15, 0, 3.72), upto=1)
    # skeleton butt in one piece, steel butt plate and wrist tang
    with k.use(hand=0.35):
        ol = [(-13.9, 5.0), (-17.4, 5.0), (-26, 5.85), (-28.6, 6.5), (-29.7, 5.9), (-29.6, -1.0), (-28.9, -1.4), (-25.5, -0.7), (-17.4, 1.4), (-13.9, 1.7)]
        _frame(k, ol, [(-17.7, 3.85), (-17.7, 2.65), (-24.9, 0.9), (-25.1, 4.6)], -1.0, 1.0, 'grip', bev=(0.36, 0.3), ro=[0.42, 1.2, 1.5, 0.5, 0.5, 0.42, 0.42, 1.5, 1.2, 0.42], ri=0.62, seg=4)
        with k.use(gx=0.25, gz=0.97, wear=0.8): k.ext([(-10.6, 1.4), (-7.1, 1.4), (-7.2, 0.5), (-7.7, -0.4), (-7.8, -1.2), (-8.6, -3.2), (-8.9, -3.4), (-10.9, -3.25), (-11.1, -2.95), (-10.3, -0.5), (-10.5, 0.3)], -0.82, 0.82, 'grip', 'y', 0.35, 0.3, 3, lo=[(-10.4, 1.4), (-7.2, 1.4), (-8.6, -3.4), (-11.0, -3.2)])
    with k.use(wear=0.6):
        k.box(-30.0, -1.02, -1.05, -29.5, 1.02, 5.9, 'bluem', 0.12, 0.35, axis='x', upto=2); [k.bolt((-29.97, 0, z), (-1, 0, 0), 0.34, 0.12, 'steel', 'screw') for z in (0.0, 4.9)]
        k.ext(G.rounded(G.rect(-16.9, -0.42, -13.9, 0.42), 0.35, 3), 4.9, 5.09, 'bluem', 'z', 0.04, upto=0); k.bolt((-16.2, 0, 5.08), (0, 0, 1), 0.26, 0.08, 'steel', 'screw'); k.ext(G.rounded(G.rect(-1.12, 1.55, 1.12, 5.12), 0.3, 2), -14.55, -14.1, 'bluem', 'x', 0.06, upto=0)
        for s in S: k.bolt((-9.3, s * 0.80, -1.3), (0, s, 0), 0.26, 0.09, 'steel', 'screw')
    # trigger group, set back so a finger fits between guard and pintle
    with k.use(wear=0.55):
        k.box(-11.0, -0.75, 1.0, -3.2, 0.75, 1.45, 'bluem', 0.1, axis='x', upto=1); k.pipe([(-7.4, 0, 1.1), (-7.25, 0, -0.25), (-6.6, 0, -0.85), (-5.0, 0, -0.9), (-3.95, 0, -0.35), (-3.5, 0, 1.1)], 0, 'bluem', steps=4, sec=G.rect(-0.38, -0.08, 0.38, 0.08), up=(0, 1, 0), upto=1)
        k.pipe([(-5.3, 0, 1.1), (-5.6, 0, 0.45), (-5.5, 0, -0.05), (-5.16, 0, -0.42), (-5.07, 0, -0.48)], 0, 'steel', steps=4, sec=G.rounded(G.rect(-0.22, -0.12, 0.22, 0.12), 0.07, 2), up=(0, 1, 0), scale=(1, 1, 0.95, 0.8, 0.5), upto=0)
    # belt box: lid with an open mouth in a turned lip
    with k.use(wear=0.9, rust=0.6):
        k.ext(G.rounded(G.rect(3.0, -1.0, 8.9, 3.2), 0.12, 1), -4.0, 7.8, 'sov', 'x', 0.3); mo = G.rect(-2.85, 4.6, 2.75, 6.4)
        _frame(k, G.rect(-4.15, 2.9, 7.95, 9.0), mo, 3.0, 4.5, 'sov', 'z', bev=(0.22, 0.05), ro=0.4, ri=0.25, seg=3, upto=2); _frame(k, G.rect(-3.1, 4.35, 3.0, 6.65), mo, 4.40, 4.72, 'sov', 'z', bev=(0.08, 0.05), ro=0.4, ri=0.25, seg=3, caps=(0, 1), upto=1)
        k.box(-2.95, 4.5, 3.1, 2.85, 6.5, 3.24, 'void', 0, upto=2)
        k.ext(G.rounded(G.rect(-2.8, 0.0, 6.6, 2.4), 0.6, 3), 8.8, 9.0, 'sov', 'y', 0.09, upto=0); k.ext(G.rounded(G.rect(3.9, -0.2, 8.0, 2.4), 0.5, 3), -4.14, -3.9, 'sov', 'x', 0.09, upto=0)
        k.box(7.7, 5.0, 1.7, 7.98, 7.0, 2.6, 'sov', 0.05, axis='y', upto=0); k.box(7.85, 5.3, 2.0, 8.22, 6.7, 3.9, 'steel', 0.08, axis='z', upto=0); k.rod((8.05, 5.1, 2.1), (8.05, 6.9, 2.1), 0.14, 'steel', n=8, upto=0); k.box(7.9, 5.5, 3.75, 8.4, 6.5, 3.95, 'steel', 0.05, axis='y', upto=0)
        k.rod((-4.2, 3.6, 2.95), (-4.2, 8.3, 2.95), 0.17, 'sov', n=8, bev=0.03, upto=0)
        for x in (-1.9, 1.9): k.box(x - 0.3, 7.95, 4.45, x + 0.3, 8.45, 4.72, 'sov', 0.07, axis='x', upto=0)
        k.pipe([(-1.7, 8.2, 4.62), (-2.25, 8.1, 4.62), (-2.35, 7.6, 4.62), (-2.0, 7.2, 4.62), (0, 7.15, 4.62), (2.0, 7.2, 4.62), (2.35, 7.6, 4.62), (2.25, 8.1, 4.62), (1.7, 8.2, 4.62)], 0.11, 'steel', 7, steps=3, upto=0)
        k.box(-2.0, 1.4, 2.5, 5.0, 3.1, 2.85, 'bluem', 0.08, axis='x', upto=1); k.box(-2.0, 1.4, 2.5, 5.0, 1.72, 3.6, 'bluem', 0.06, axis='x', upto=0); [k.bolt((x, 1.70, 3.25), (0, 1, 0), 0.24, 0.13, 'steel', 'screw') for x in (-1.4, 4.4)]
    _shells(k, [(1.45, 4.94), (2.4, 4.97), (3.6, 5.24), (4.55, 5.31), (5.4, 4.95), (5.94, 4.05), (4.95, 3.71), (4.6, 3.71)], -2.5, C54, 0.96, ('lacq', 'copper'), rim=0.45, pocket=True)
    pintle(k, 1.55, 2.4)


# lettering of the door guns (S2 st=): eng = stamped into steel, else a stencil; o = lower left corner, u = reading direction, v = up
DOOR = {
    'm2_gun': [dict(o=(1.5, 16.0, -2.3), u=(-11.0, 0, 0), v=(0, 0, 3.4), hs=(0.85, 0.85, 0.6), lines=['100 CARTRIDGES', 'CAL .50 LINKED M2', 'API M8 - API-T M20'], color=(0.70, 0.55, 0.12))],
    'dshk_gun': [dict(o=(-20.15, 2.39, 0.45), u=(-2.7, 0, 0), v=(0, 0, 1.0), lines=['ДШК 1938', '№ 4172'], color=(0.62, 0.61, 0.57), eng=1)],
    'm60_gun': [dict(o=(-7.25, 1.3, 6.54), u=(0, -2.6, 0), v=(2.3, 0, 0.575), lines=['MACHINE GUN', '7.62-MM M60', 'NO 214873'], color=(0.56, 0.55, 0.51), alpha=0.7, eng=1), dict(o=(2.6, 9.95, 0.0), u=(-5.2, 0, 0), v=(0, 0, 1.55), lines=['100 CARTRIDGES', '7.62MM M13'], color=(0.075, 0.075, 0.06), t=1.0),
                dict(o=(-8.95, 1.0, 0.72), u=(-0.42, 0, 0), v=(0, 0, 0.52), lines=['S'], color=(0.80, 0.79, 0.74), eng=1), dict(o=(-6.25, 1.0, 0.72), u=(-0.42, 0, 0), v=(0, 0, 0.52), lines=['F'], color=(0.72, 0.16, 0.10), eng=1)],
    'pk_gun': [dict(o=(-8.6, 1.65, 5.08), u=(-3.0, 0, 0), v=(0, 0, 0.55), lines=['МК 3127   1964'], color=(0.62, 0.61, 0.57), eng=1), dict(o=(4.1, 9.0, 0.5), u=(-4.4, 0, 0), v=(0, 0, 1.4), lines=['7,62 ПК', '100 ШТ'], color=(0.80, 0.78, 0.68), t=0.6)],
}


# ---------------------------------------------------------------- M55 quad .50
def chest(k, x0, x1, y0, y1, z0, z1, mat='od'):
    """the 'tombstone' ammunition chest: round-topped sheet box with ribs, carrying handle and a feed lip"""
    w = x1 - x0; r = w / 2; a = np.radians(np.linspace(0, 180, 11)); q = [(x0, z0), (x1, z0)] + [((x0 + x1) / 2 + r * np.cos(t), z1 - r + r * np.sin(t)) for t in a]
    k.ext(q, y0, y1, mat, 'y', 0.35, lo=[(x0, z0), (x1, z0), (x1, z1 - r), (x1 - r * 0.45, z1 - 0.5), (x0 + r * 0.45, z1 - 0.5), (x0, z1 - r)])
    q2 = [((p[0] - (x0 + x1) / 2) * 0.80 + (x0 + x1) / 2, (p[1] - (z0 + z1) / 2) * 0.84 + (z0 + z1) / 2) for p in q]; o = y1 if y1 > 0 else y0; s = np.sign(o)
    k.ext(q2, o - s * 0.2, o + s * 0.16, mat, 'y', 0.12, upto=1)
    for x in (x0 + w * 0.32, x1 - w * 0.32): k.box(x - 0.5, o + s * 0.05, z0 + 3, x + 0.5, o + s * 0.32, z1 - r * 0.9, mat, 0.1, 0, axis='z', upto=1)
    k.pipe([(x0 + w * 0.28, o, z1 - r * 0.55), (x0 + w * 0.30, o + s * 1.0, z1 - r * 0.55), (x1 - w * 0.30, o + s * 1.0, z1 - r * 0.55), (x1 - w * 0.28, o, z1 - r * 0.55)], 0.3, 'park', 6, steps=2, upto=1)


def m2_turret(k):
    """the M2 as the M55 carries it, cut down to what shows from outside the turret (four of them share one set of texels)"""
    S = (-1, 1)
    with k.use(heat=0.7, wear=0.8):
        k.turn([(8.5, 1.24), (25.4, 1.24), (25.7, 1.42), (27.6, 1.42), (27.9, 1.26), (30, 1.20), (50, 1.03), (62.4, 0.94), (63.5, 0.94), (64, 0.80), (64, 0.42), (60, 0.40)], 'park', 14)
        k.turn([(60.2, 0.0), (60.2, 0.41)][::-1], 'void', 8, upto=0); k.jacket(5.0 if k.lod == 3 else 9.2, 23.6, 2.18, 0.80, 6, 5, 0.74, 'park')
        k.turn([(23.5, 2.0), (23.5, 2.34), (24.7, 2.34), (25.1, 2.1), (25.2, 1.2)], 'park', 14); k.turn([(7.6, 1.8), (7.6, 2.6), (8.9, 2.6), (9.3, 2.42), (9.4, 2.1)], 'park', 14)
    with k.use(oil=0.55, wear=1.1):
        side = [(-27.1, -4.25), (7.7, -4.25), (7.7, 2.75), (4.4, 2.75), (4.4, 2.15), (1.7, 2.15), (1.7, 0.1), (-7.2, 0.1), (-7.2, 2.15), (-27.1, 2.15)]
        k.box(-27, -2.05, -4.1, 5.5, 2.05, 2.1, 'park', 0.15, axis='x')
        # outboard side plate in full; the inboard one faces the gunner's plate and stays plain
        k.ext(side, 2.03, 2.45, 'park', 'y', 0.10, 0.25, lo=[(-27.1, -4.25), (7.7, -4.25), (7.7, 2.75), (4.4, 2.75), (4.4, 2.15), (-27.1, 2.15)]); k.box(-7.1, 2.0, 0.2, 1.6, 2.12, 2.1, 'void', 0, upto=0)
        k.ext([(-27.1, -4.25), (7.7, -4.25), (7.7, 2.75), (4.4, 2.75), (4.4, 2.15), (-27.1, 2.15)], -2.45, -2.03, 'park', 'y', 0)
        for x in (-24.8, -17.2, -9.6, 5.4, 6.9): k.bolt((x, 2.44, -3.6), (0, 1, 0), 0.28, 0.18, 'park', 'rivet')
        k.ext(G.rounded(G.rect(-2.0, -4.3, 2.0, 2.75), 0.35, 1), 4.2, 7.9, 'park', 'x', 0.12, 0); k.ext([(3.6, 2.2), (7.6, 2.2), (7.6, 2.9), (6.6, 3.5), (4.2, 3.5), (3.6, 2.9)], -2.4, 2.4, 'park', 'y', 0.12, upto=1)
        k.ext([(-10, 2.1), (4.0, 2.1), (4.0, 3.2), (3.2, 4.0), (-7.6, 4.35), (-9.4, 3.95), (-10, 3.1)], -2.5, 2.5, 'park', 'y', 0.28, 0.25); k.ext([(-8.2, 4.2), (2.2, 3.9), (1.2, 4.55), (-7.0, 4.85)], -0.75, 0.75, 'park', 'y', 0.18, upto=0)
        k.rod((4.6, -2.75, 3.05), (4.6, 2.75, 3.05), 0.42, 'steel', n=8, bev=0.1, upto=0); k.box(-27, -2.3, 2.0, -10, 2.3, 2.6, 'park', 0.12, axis='x', upto=2); k.box(-20, -1.2, 2.5, -13, 1.2, 3.3, 'park', 0.15, upto=1)
    k.box(-28.2, -2.6, -4.5, -27.0, 2.6, 2.75, 'park', 0.2, 0.4, axis='x', upto=2)
    # back plate solenoid with its cable
    k.rod((-33.9, 0, 0.2), (-28, 0, 0.2), 1.15, 'od', n=14, bev=0.25); k.pipe([(-33.2, 0, 1.2), (-33.0, 0.2, 2.6), (-30, 1.0, 3.6), (-22, 1.6, 3.2), (-16, 2.2, 2.4)], 0.24, 'black', 6, upto=1)
    k.box(-7.4, 2.4, -0.35, 1.9, 4.6, 0.15, 'park', 0.1, upto=1); k.box(-7.6, 2.4, -0.3, -7.0, 4.6, 2.3, 'park', 0.12, upto=0); k.box(1.4, 2.4, -0.3, 2.0, 4.6, 2.3, 'park', 0.12, upto=0)


def feed(k, x0, y0, y1, z):
    """a flat run of belt on its tray from the chest's mouth (y1) to the feedway (y0): eight-sided rounds with one link ring and the link between"""
    n = int((y1 - y0) / 1.40)
    for i in range(n):
        with k.at((x0, y0 + 1.40 * (i + 0.5), z)):
            with k.use(td=2.2): k.round_(C50, upto=1, lite=True, n=8)
            k.turn([(2.3, 0.60), (2.3, 0.70), (3.1, 0.70), (3.1, 0.60)], 'park', 8, upto=0, share=('ring', 0))
            k.box(2.2, 0.42, -0.02, 3.2, 0.98, 0.56, 'park', 0, 0, upto=0, share=('tie', 0))
    top = z - 0.72; k.box(x0 - 0.3, y0 + 1.8, top - 0.25, x0 + 8.5, y1 - 0.2, top, 'park', 0, 0, axis='y', upto=2)
    for x in (x0 - 0.42, x0 + 8.5): k.box(x - 0.1, y0 + 1.8, top - 0.25, x + 0.1, y1 - 0.2, top + 0.85, 'park', 0.05, 0, axis='y', upto=1)
    k.box(x0, y0, top + 0.02, x0 + 7.2, y1 - 0.2, z + 0.45 if k.lod == 2 else top + 0.1, 'brass', 0, 0, axis='y', upto=2)          # LOD2's belt; before that it lies under the rounds
    # mouth in the chest: dark opening, folded lip
    a0, a1, c0, c1 = x0 - 0.7, x0 + 8.7, z - 1.1, z + 1.1; k.box(a0, y1 - 0.85, c0, a1, y1 - 0.02, c1, 'void', 0, 0, axis='x', upto=1)
    for q in ((a0 - 0.4, c0 - 0.4, a1 + 0.4, c0), (a0 - 0.4, c1, a1 + 0.4, c1 + 0.4), (a0 - 0.4, c0, a0, c1), (a1, c0, a1 + 0.4, c1)): k.box(q[0], y1 - 1.3, q[1], q[2], y1 + 0.1, q[3], 'od', 0.07, 0, axis='y', upto=1)


def quad50_gun(k):
    """the elevating part of the M55: two pairs of M2s on their side plates, four ammunition chests outboard (the front one feeds, the rear one is
    the ready spare), reflex sight on a cross beam ahead of the tub. Everything near the middle clears a 16.35-u circle round the pivot, where the
    fixed tub stands; only the trunnion rollers reach in, to the race round the tub"""
    for s in (1, -1):
        with (k.mirror() if s < 0 else k.at()):
            with k.inst('side'):
                for z in (10, -8):
                    with k.at((0, 20, z)):
                        with k.inst('m2'): m2_turret(k)
                # inner side plate with lightening holes and a horn forward to the sight beam, trunnion roller and hub, saddles under each gun
                with k.use(wear=1.2, rust=0.6):
                    k.ext(G.rounded([(-26, -13.0), (6, -13.2), (8, -8), (8, 4.6), (12.5, 6.4), (20.8, 6.7), (20.8, 10.3), (12.5, 10.8), (8, 12.2), (4, 14.0), (-10, 14.0), (-26, 9)], [2, 2, 2, 2, 2, 1.4, 1.4, 2, 2, 2, 2, 2], 2), 16.35, 17.1, 'od', 'y', 0.15)
                    k.turn([(15.75, 0), (15.75, 2.75), (15.95, 3.0), (16.45, 3.0)], 'steel', 20, axis='y', upto=2); k.turn([(17.05, 3.5), (17.4, 3.4), (17.5, 3.1), (17.5, 1.5), (18.0, 1.4), (18.0, 0)], 'od', 18, axis='y', upto=1)
                    for i in range(6): a = i * np.pi / 3; k.bolt((2.4 * np.cos(a), 17.45, 2.4 * np.sin(a)), (0, 1, 0), 0.38, 0.25, 'steel', 'hex')
                    for x, z in ((-18, -1), (-11, -1)):
                        with k.use(wear=0.45, rust=0.15): [k.turn(q, 'od', 16, axis='y', c=(x, 0, z), upto=0) for q in ([(17.05, 2.4), (17.35, 2.25), (17.35, 0)], [(16.2, 0), (16.2, 2.25), (16.4, 2.4)])]
                    for z in (10, -8):
                        for x in (4.5, -22.5): k.box(x - 1.6, 16.8, z - 5.35, x + 1.6, 23.6, z - 4.3, 'od', 0.2, 0, axis='y'); k.box(x - 1.3, 22.6, z - 5.2, x + 1.3, 23.4, z - 1.2, 'od', 0.2, 0, axis='z', upto=1); k.bolt((x, 23.4, z - 2.3), (0, 1, 0), 0.5, 0.35, 'steel', 'hex')
                    # chest carrier: two bearers, sills under the chests, a brace from each lower saddle
                    for x, xb in ((-24.5, -22.5), (1.5, 4.2)): k.pipe([(x, 17, -13.05), (x, 50, -13.05)], 0, 'od', steps=1, sec=G.rounded(G.rect(-1.3, -0.45, 1.3, 0.45), 0.2, 1)); k.pipe([(xb, 23.2, -10.4), (xb, 26.5, -11.2), (xb, 31.0, -10.2), (xb, 34.9, -5.5)], 0.6, 'od', 8, steps=3, upto=1)
                    k.box(-29.5, 33.9, -12.7, 5.5, 34.7, -9.5, 'od', 0.15, axis='x', upto=2); k.box(-29.5, 48.7, -12.7, 5.5, 49.4, -9.0, 'od', 0.15, axis='x', upto=2)
                with k.use(wear=1.35, rust=0.6):
                    with k.inst('chest'): chest(k, -29.8, -12.6, 34.6, 48.8, -12.5, 15.8)
                    with k.inst('chest_f'): chest(k, -11.6, 5.6, 34.6, 48.8, -12.5, 15.8)
                for z in (11.1, -6.9):
                    with k.inst('feed'): feed(k, -6.7, 22.6, 34.6, z)
    with k.use(wear=1.2):
        # sight beam between the horns, ahead of the tub: clear of the tub at every elevation and below the line of sight
        k.rod((19.0, -17.3, 8.5), (19.0, 17.3, 8.5), 0.95, 'od', n=14, caps=True); [k.turn([(-0.55, 0.95), (-0.55, 1.75), (0.55, 1.75), (0.55, 0.95)], 'od', 14, axis='y', c=(19.0, y, 8.5), upto=1) for y in (-15.85, 15.85)]
        # reflex sight: lamp house clamped on the beam, lens, open upright frame to look through
        with k.use(td=1.6):
            k.ext(G.rounded([(16.9, 7.0), (21.4, 7.0), (22.0, 7.8), (22.0, 9.6), (21.4, 10.2), (16.9, 10.2)], 0.3, 2), -1.5, 1.5, 'park', 'y', 0.2, upto=2)
            for y in (-2.1, 2.1):
                with k.use(wear=0.5, rust=0.1): k.box(17.5, y - 0.4, 7.1, 20.5, y + 0.4, 9.9, 'od', 0.2, 0.6, axis='y', upto=1)
                k.bolt((19.0, y, 9.88), (0, 0, 1), 0.36, 0.22, 'steel', 'hex')
            k.box(17.9, -3.35, 10.1, 19.1, 3.35, 10.5, 'park', 0.1, axis='y', upto=2)
            for y in (-3.2, 3.2): k.box(18.2, y - 0.15, 10.4, 18.8, y + 0.15, 16.7, 'park', 0.05, axis='z', upto=2)
            k.box(18.2, -3.35, 16.5, 18.8, 3.35, 16.8, 'park', 0.06, axis='y', upto=2)
            for y in (-1, 1): k.ext([(18.75, 10.4), (20.6, 10.4), (18.75, 13.4)], y * 3.1, y * 3.3, 'park', 'y', 0.03, upto=1)
            k.turn([(10.1, 1.15), (10.55, 1.15), (10.65, 1.0), (10.65, 0.85), (10.5, 0.8), (10.5, 0)], 'park', 14, axis='z', c=(20.4, 0, 0), upto=1); k.turn([(10.53, 0.8), (10.56, 0.4), (10.57, 0)], 'glass', 14, axis='z', c=(20.4, 0, 0), upto=1)
            with k.use(knurl=1): k.rod((21.8, 0, 8.6), (23.1, 0, 8.6), 0.8, 'park', n=12, bev=0.12, upto=1)          # lamp socket
        k.pipe([(17.0, 0.9, 7.9), (16.6, 2.2, 7.0), (17.6, 6.0, 7.0), (18.0, 11.0, 7.1), (17.0, 14.6, 6.9), (14.5, 15.6, 7.6), (10.8, 15.75, 7.5), (10.0, 16.6, 7.4)], 0.24, 'black', 6, steps=3, upto=1); k.turn([(15.7, 0.2), (15.7, 0.42), (15.9, 0.55), (16.4, 0.55)], 'steel', 10, axis='y', c=(10.15, 0, 7.42), upto=0)


def road_wheel(k, R_, w, rim, mat='od', nuts=5, lugs=26, depth=0.8):
    """tyre, dished steel wheel, hub and nuts, round the y axis, outside face +y"""
    k.tyre(R_, w, rim, lugs=lugs, depth=depth); h = w / 2
    k.turn([(-h * 0.62, rim - 0.9), (-h * 0.70, rim + 0.25), (-h * 0.62, rim + 0.35), (-h * 0.50, rim - 0.6), (h * 0.50, rim - 0.6), (h * 0.62, rim + 0.35), (h * 0.70, rim + 0.25), (h * 0.62, rim - 0.9), (h * 0.40, rim - 1.2), (h * 0.18, rim * 0.80), (h * 0.40, rim * 0.62), (h * 0.44, rim * 0.40), (h * 0.44, 0)], mat, 36, axis='y', upto=3)
    k.turn([(-h * 0.6, 0), (-h * 0.6, rim + 0.3)], mat, 36, axis='y', upto=3)
    k.turn([(h * 0.40, rim * 0.28), (h * 0.72, rim * 0.26), (h * 0.82, rim * 0.20), (h * 0.84, 0)], mat, 16, axis='y')
    for i in range(nuts): a = i * 2 * np.pi / nuts; k.bolt((rim * 0.50 * np.cos(a), h * 0.42, rim * 0.50 * np.sin(a)), (0, 1, 0), 0.55, 0.5, 'steel', 'hex', upto=1)


TUB_A = 142.0          # the tub's wall runs from -TUB_A to TUB_A degrees, open at the back
TUB_S = (36.0, 49.5)          # its edge climbs from the low front to full height between these azimuths


def tub_step(n):
    """(azimuth, height) of the step from the low front (z 63.3) to full height (73.3): a steep riser between two bends of radius 1.7, n points each"""
    w, r_ = np.radians(TUB_S[1] - TUB_S[0]) * 15.45, 1.7; q = np.radians(np.linspace(60, 90, 3001)); i = np.argmin(np.abs(2 * r_ * np.sin(q) + (10 - 2 * r_ * (1 - np.cos(q))) / np.tan(q) - w)); a = np.linspace(0, q[i], n)
    lo = np.column_stack([r_ * np.sin(a), r_ * (1 - np.cos(a))]); p = np.vstack([lo, (np.array([w, 10.0]) - lo)[::-1]]); return np.column_stack([TUB_S[0] + np.degrees(p[:, 0] / 15.45), 63.3 + p[:, 1]])


def tub_top(a):
    """height of the wall's edge at azimuth a (degrees): dropped in front so the gunner sees down past it, full height where the
    trunnion rollers run (azimuth 60 to 120 at +-30 of traverse)"""
    t = tub_step(24); d = np.clip(2.0 - np.radians(TUB_A - np.abs(a)) * 15.45, 0, 2.0)          # d: the rounded rear corners
    return np.interp(np.abs(a), t[:, 0], t[:, 1]) - (2.0 - np.sqrt(4.0 - d * d))


def tub_wall(k, r0, r1, z0, mat):
    """the tub's sheet, outside and inside, each on two charts; its edge follows tub_top"""
    n, m = ((13, 5), (8, 3), (4, 2), (2, 0))[k.lod]; h = np.r_[tub_step(m)[:, 0] if m else TUB_S, np.linspace(TUB_S[1], TUB_A - 7.4, n)[1:], [TUB_A - 3.2, TUB_A - 0.9, TUB_A]]; f = np.linspace(0, TUB_S[0], n // 2 + 1)[:-1]
    b = np.r_[f, h]; pc = G.Piece(); H = 73.3 - z0; w = len(b); i = np.arange(w - 1)
    for r_, sg in ((r1, 1), (r0, -1)):
        for d in (1, -1):
            c = pc.chart(r_ * np.radians(TUB_A), H, mat); q = np.radians(b * d); X = np.column_stack([r_ * np.cos(q), r_ * np.sin(q)]); u = b / TUB_A; u = u if sg * d > 0 else 1 - u; z = tub_top(b) - 0.3
            F = np.vstack([np.column_stack([i, i + 1, i + w + 1]), np.column_stack([i, i + w + 1, i + w])])
            pc.put(np.vstack([np.column_stack([X, np.full(w, z0)]), np.column_stack([X, z])]), np.vstack([np.column_stack([u, np.zeros(w)]), np.column_stack([u, (z - z0) / H])]), F if sg * d > 0 else F[:, ::-1], c, 60.0, row=1)
    return pc


def long_pipe(k, pts, r_, mat, n, cuts):
    """a round pipe along explicit points on several charts (Kit.pipe uses one, which would cap the atlas), capped at both ends"""
    P = np.asarray(pts, float); arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); ci = [int(np.argmin(np.abs(arc - arc[-1] * c / cuts))) for c in range(cuts + 1)]
    T, N, _ = geo.path_frames(P); B = np.cross(T, N); m = k.sides(r_, n); t = np.linspace(0, 2 * np.pi, m + 1); C, D = np.cos(t), np.sin(t); pc = G.Piece()
    for a, b in zip(ci[:-1], ci[1:]):
        c = pc.chart(2 * np.pi * r_, arc[b] - arc[a], mat); ki = [a + x for x in G._simplify(P[a:b + 1], (0.02, 0.12, 0.4, 1.2)[k.lod], False, 2)]; q = len(ki)
        V = (P[ki][:, None] + r_ * (N[ki][:, None] * C[None, :, None] + B[ki][:, None] * D[None, :, None])).reshape(-1, 3); uv = np.column_stack([np.tile(t / (2 * np.pi), q), np.repeat((arc[ki] - arc[a]) / (arc[b] - arc[a]), m + 1)])
        o = (np.arange(q - 1)[:, None] * (m + 1) + np.arange(m)).ravel(); pc.put(V, uv, np.vstack([np.column_stack([o, o + 1, o + m + 2]), np.column_stack([o, o + m + 2, o + m + 1])]), c, 62.0, row=1)
    for e in (0, -1):
        c = pc.chart(2 * r_, 2 * r_, mat); f = np.column_stack([np.zeros(m - 2, int), np.arange(1, m - 1), np.arange(2, m)]); pc.put(P[e] + r_ * (N[e] * C[:-1, None] + B[e] * D[:-1, None]), np.column_stack([0.5 + 0.5 * C[:-1], 0.5 + 0.5 * D[:-1]]), f if e else f[:, ::-1], c)
    return pc


def tub_bead(r_=15.45, z0=52.4, b=2.0):
    """one rolled bead: up the left post, round a bend, along the edge (down and up again in front), and down the right post"""
    A = TUB_A; ph = np.radians(np.linspace(0, 90, 6)[:-1]); e = [(A, z0)] + [(A - np.degrees(b * (1 - np.cos(q)) / r_), 73.3 - b + b * np.sin(q)) for q in ph]
    a = np.r_[np.linspace(A - np.degrees(b / r_), TUB_S[1], 12), tub_step(6)[-2::-1, 0], np.linspace(TUB_S[0], 0, 6)[1:]]; e += [(x, float(tub_top(x))) for x in a]
    e += [(-x, z) for x, z in e[-2::-1]]; return [(r_ * np.cos(np.radians(x)), r_ * np.sin(np.radians(x)), z) for x, z in e]


def controls(k):
    """the gunner's control unit: pedestal and gearbox, two upright grips with triggers on a cross shaft, a sloped panel with three dials and switches"""
    k.turn([(41.0, 2.9), (41.7, 2.9), (41.9, 1.6), (51.2, 1.4)], 'od', 14, axis='z', c=(9.2, 0, 0), upto=2)
    for a in np.radians((45, 135, 225, 315)): k.bolt((9.2 + 2.3 * np.cos(a), 2.3 * np.sin(a), 41.7), (0, 0, 1), 0.36, 0.25, 'steel', 'hex')
    k.rod((9.2, -7.0, 44.0), (9.2, 7.0, 44.0), 0.55, 'steel', n=10, bev=0.1, upto=1)
    for y in (-5.2, 5.2): k.rod((9.2, y - 1.6, 44.0), (9.2, y + 1.6, 44.0), 0.95, 'rubber', n=10, bev=0.15, upto=1)
    k.box(7.6, -3.9, 51.0, 11.4, 3.9, 55.0, 'od', 0.35, 0.5, axis='y', upto=2)
    with k.use(td=3.0, wear=1.2):
        k.rod((6.9, -5.7, 53.6), (6.9, 5.7, 53.6), 0.7, 'steel', n=12, bev=0.12, upto=1)
        for y in (-3.0, 3.0): k.box(6.1, y - 0.55, 52.7, 8.0, y + 0.55, 54.5, 'od', 0.15, 0.5, axis='y', upto=1)
        for y in (-4.7, 4.7):
            with k.at((6.9, y, 53.6), R('y', -12)):
                k.rod((0, -0.95, 0), (0, 0.95, 0), 1.0, 'park', n=12, bev=0.12, upto=1); k.turn([(0.4, 0.55), (0.9, 0.62), (1.1, 0.9), (1.5, 0.9), (1.7, 0.80), (3.0, 0.92), (4.6, 0.84), (5.6, 0.92), (5.95, 0.72), (6.0, 0)], 'black', 12, axis='z', upto=2)
                k.pipe([(0.5, 0, 5.3), (1.25, 0, 5.1), (1.45, 0, 4.4), (1.2, 0, 3.5), (1.55, 0, 2.8)], 0, 'steel', steps=3, sec=G.rect(-0.3, -0.09, 0.3, 0.09), up=(0, 1, 0), upto=0)
        # panel
        k.ext([(11.0, 51.6), (14.0, 51.6), (14.0, 61.4), (13.2, 61.8), (12.8, 61.6)], -5.0, 5.0, 'park', 'y', 0.25, upto=2)
        n = np.array([-10.0, 0, 1.8]); n /= np.linalg.norm(n)
        for y, a_ in ((2.7, 0), (0.0, 60), (-2.7, 130)):
            with k.use(ang=a_), k.at((12.08, y, 57.6), geo.look_frame(n)): k.turn([(-0.1, 1.2), (0.3, 1.2), (0.42, 1.08), (0.42, 0.98), (0.14, 0.95)], 'steel', 16, upto=1); k.turn([(0.13, 0.96), (0.14, 0)], 'dial', 16, upto=1)
        for i, y in enumerate((3.6, 2.2, -2.2, -3.6)):
            with k.at((12.55, y, 60.2), geo.look_frame(n)): k.turn([(-0.1, 0.42), (0.15, 0.42), (0.25, 0.28), (0.25, 0)], 'steel', 8, upto=0); k.rod((0.1, 0, 0), (0.95, 0, 0.3 if i % 2 else -0.3), 0.11, 'steel', r1=0.17, n=6, upto=0)
        with k.at((12.55, 0, 60.2), geo.look_frame(n)): k.box(-0.05, -1.3, -0.45, 0.04, 1.3, 0.45, 'plate', 0, 0, axis='x', upto=0)
        for s in (-1, 1): k.bolt((11.75, s * 4.3, 55.7), n, 0.26, 0.15, 'steel', 'screw'); k.bolt((12.75, s * 4.45, 61.2), n, 0.2, 0.15, 'steel', 'screw')
    # conduits down the wall, a junction box to the left, a canvas pouch to the right
    for s in (-1, 1): k.pipe([(13.0, s * 4.8, 55.4), (13.1, s * 5.8, 55.2), (12.55, s * 7.1, 53.6), (12.5, s * 7.2, 50.5), (12.5, s * 7.2, 41.2)], 0.35, 'black', 7, steps=2, upto=1)
    with k.at((0, 0, 0), R('z', 76)):
        k.box(13.1, -2.4, 56.6, 15.1, 2.4, 60.6, 'od', 0.25, 0.4, axis='y', upto=1); k.box(12.95, -1.6, 57.2, 13.2, 1.6, 60.0, 'plate', 0.04, 0.1, axis='x', upto=1); k.pipe([(14.0, -1.2, 56.8), (14.2, -1.2, 54.5), (14.45, -1.2, 53.0), (14.45, -1.2, 41.2)], 0.35, 'black', 8, steps=3, upto=1)
    with k.at((0, 0, 0), R('z', -78)): k.box(13.2, -2.7, 54.6, 15.1, 2.7, 59.8, 'canvas', 0.5, 0.7, axis='y', upto=1); k.box(12.95, -2.8, 57.4, 14.8, 2.8, 60.1, 'canvas', 0.3, 0.5, axis='y', upto=1); k.box(12.8, -0.4, 56.4, 13.1, 0.4, 58.0, 'fibre', 0.06, 0.1, axis='z', upto=0)


def charger(k):
    """engine-driven charger, about 17 x 26 x 25 u, on its own base plate"""
    k.box(-9, -13.3, 0, 8, 13.3, 1.6, 'od', 0.3, axis='y')
    k.box(-7.4, 1.0, 1.6, 6.4, 12.0, 13.0, 'od', 1.0, axis='y')
    k.turn([(11.9, 4.6), (12.5, 4.8), (12.9, 4.5), (12.9, 1.4), (12.7, 1.2), (12.7, 0)], 'od', 20, axis='y', c=(-0.5, 0, 7.4), upto=1)
    for i in range(8): a = i * np.pi / 4; c, s_ = np.cos(a), np.sin(a); k.pipe([(-0.5 + 2.0 * c, 12.92, 7.4 + 2.0 * s_), (-0.5 + 4.0 * c, 12.92, 7.4 + 4.0 * s_)], 0, 'void', steps=1, sec=G.rect(-0.28, -0.04, 0.28, 0.04), up=(0, 1, 0), upto=0)
    # engine: crankcase, seven round fins on the barrel, domed head, plug and lead, pull-start cover on the free side
    k.box(-4.8, -9.4, 1.6, 3.8, 1.4, 5.6, 'park', 0.5, 0.8, axis='y', upto=2); k.turn([(5.4, 2.9 if k.lod < 2 else 4.2), (14.2, 2.9 if k.lod < 2 else 4.2)], 'park', 16, axis='z', c=(-0.5, -5, 0), upto=2)
    for i in range(7): k.turn([(6.0 + 1.25 * i, 2.7), (6.0 + 1.25 * i, 4.5), (6.35 + 1.25 * i, 4.5), (6.35 + 1.25 * i, 2.7)], 'park', 18, axis='z', c=(-0.5, -5, 0), upto=1)
    k.turn([(14.0, 3.9), (14.4, 4.1), (15.0, 3.8), (15.7, 2.4), (15.9, 0)], 'park', 18, axis='z', c=(-0.5, -5, 0), upto=2)
    k.rod((-0.5, -5, 15.7), (-0.5, -5, 17.0), 0.42, 'white', n=8, upto=0); k.pipe([(-0.5, -5, 16.8), (-0.2, -4.6, 17.6), (1.6, -2.4, 16.8), (2.6, -0.6, 13.6), (2.8, 1.2, 11.4)], 0.2, 'black', 6, steps=3, upto=0)
    with k.at((-0.5, -9.3, 5.2), R('z', -90)): k.turn([(-0.6, 0), (-0.6, 3.5), (1.3, 3.5), (1.7, 3.1), (1.7, 1.2), (1.9, 1.0), (1.9, 0)], 'od', 20, upto=1); [k.pipe([(1.72, 1.6 * np.cos(a), 1.6 * np.sin(a)), (1.72, 2.8 * np.cos(a), 2.8 * np.sin(a))], 0, 'void', steps=1, sec=G.rect(-0.22, -0.04, 0.22, 0.04), up=(1, 0, 0), upto=0) for a in np.arange(8) * np.pi / 4]
    # exhaust
    k.pipe([(-3.4, -5, 12.6), (-5.6, -5.2, 12.8), (-7.6, -5.9, 12.6), (-8.4, -7.2, 12.2), (-8.4, -8.6, 12)], 0.62, 'park', 8, steps=3, upto=1); k.turn([(-11.7, 0), (-11.7, 1.4), (-11.4, 1.7), (-8.5, 1.7), (-8.2, 1.4), (-8.2, 0)], 'park', 14, axis='y', c=(-8.4, 0, 12), upto=1); k.rod((-8.4, -9.95, 13.6), (-8.4, -9.95, 15.4), 0.4, 'park', n=8, upto=0)
    # tank over the generator, on two straps
    k.turn([(-1.8, 0), (-1.8, 2.7), (-1.1, 3.5), (11.2, 3.5), (11.9, 2.7), (11.9, 0)], 'od', 18, axis='y', c=(-0.5, 0, 18.4), upto=3); k.turn([(21.8, 1.2), (22.7, 1.2), (22.8, 1.0), (22.8, 0)], 'steel', 14, axis='z', c=(-0.5, 5, 0), upto=1)
    for y in (2.2, 8.8): k.box(-3.6, y - 0.6, 12.6, 2.6, y + 0.6, 16.4, 'park', 0.15, axis='z', upto=2); k.turn([(y - 0.45, 3.4), (y - 0.45, 3.62), (y + 0.45, 3.62), (y + 0.45, 3.4)], 'park', 16, axis='y', c=(-0.5, 0, 18.4), upto=1)
    # cable plugs, frame
    for y in (4, 9): k.rod((6.2, y, 5.8), (7.7, y, 5.8), 0.9, 'black', n=12, bev=0.15, upto=1)
    b = 2.0; bend = [(b * (1 - np.cos(q)), b * np.sin(q)) for q in np.radians(np.linspace(0, 90, 5))]
    for y in (-12.6, 12.6): k.pipe([(-8.6, y, 1.4)] + [(-8.6 + u, y, 22.4 + v) for u, v in bend] + [(7.6 - u, y, 22.4 + v) for u, v in bend[::-1]] + [(7.6, y, 1.4)], 0.62, 'od', 7, steps=1, upto=3)
    for x in (-6.6, 5.6): k.rod((x, -12.6, 24.4), (x, 12.6, 24.4), 0.62, 'od', n=8, caps=False, upto=2)


def quad50_mount(k):
    """M20 trailer and the fixed part of the M55: deck on box rails, four levelling jacks, two wheels, power charger, turret ring and the
    gunner's round armoured tub (round, because the guns turn about it and the tub does not)"""
    S = (-1, 1)
    with k.use(mud=11.0, wear=1.1, rust=0.6):
        k.ext(G.rounded(G.rect(-60, -40, 60, 40), 5, 2), 19.6, 21.2, 'od', 'z', 0.3, caps=(0, 1))
        with k.use(td=0.3): k.ext(G.rounded(G.rect(-60, -40, 60, 40), 5, 1), 19.5, 19.62, 'od', 'z', 0, caps=(1, 0), upto=3)
        for s in S:
            with k.use(td=0.4): k.pipe([(-59, s * 35, 16), (59, s * 35, 16)], 0, 'od', steps=1, sec=[(-2, -3.6), (2, -3.6), (2, -2.9), (-1.2, -2.9), (-1.2, 2.9), (2, 2.9), (2, 3.6), (-2, 3.6)] if s > 0 else [(-2, -3.6), (2, -3.6), (2, 3.6), (-2, 3.6), (-2, 2.9), (1.2, 2.9), (1.2, -2.9), (-2, -2.9)])
            k.box(-59.6, s * 39.2, 18.2, 59.6, s * 40.3, 21.9, 'od', 0.2, 0, axis='x', upto=2)
        for x in (-57, -30, 0, 30, 57):
            with k.use(td=0.4), k.inst('xm'): k.box(x - 1.8, -34, 12.8, x + 1.8, 34, 19.6, 'od', 0.3, 0, axis='y', upto=2)
        for x in (-59.4, 59.4): k.box(x - 0.7, -39.6, 18.2, x + 0.7, 39.6, 21.9, 'od', 0.2, 0, axis='y', upto=2)
        # lunette
        k.ext(G.rounded([(58, -7), (70, -2.2), (70, 2.2), (58, 7)], 0.8, 1), 13.4, 16.4, 'od', 'z', 0.3, upto=2); k.torus(2.8, 0.75, 'park', 'z', (72.4, 0, 14.9), upto=2)
        for sx in S:
            for sy in S:
                with (k.mirror() if sy < 0 else k.at()), k.inst('jack'):
                    p = (sx * 70.0, 60.0); k.pipe([(sx * 50, 36, 16), (sx * 70, 60, 16)], 0, 'od', steps=1, sec=G.rounded(G.rect(-1.9, -2.6, 1.9, 2.6), 0.5, 1)); k.box(sx * 50 - 4, 33, 12.4, sx * 50 + 4, 38.6, 19.6, 'od', 0.4, 0.6, axis='y', upto=2)
                    k.turn([(9.4, 1.2), (9.4, 2.3), (10, 2.7), (21.6, 2.7), (22.4, 2.2), (22.4, 0)], 'od', 14, axis='z', c=(*p, 0)); k.turn([(1.4, 1.3), (9.6, 1.3)], 'steel', 12, axis='z', c=(*p, 0), upto=2)
                    k.turn([(0.0, 0), (0.0, 5.9), (0.8, 6.0), (1.5, 2.6), (2.6, 2.2), (2.6, 1.2)], 'od', 18, axis='z', c=(*p, 0)); k.pipe([(p[0], p[1], 23.2), (p[0] - sx * 5.6, p[1] - 1.0, 23.4), (p[0] - sx * 5.8, p[1] - 1.0, 25.8)], 0.38, 'steel', 6, steps=1, upto=1); k.rod((*p, 22.2), (*p, 23.9), 0.7, 'steel', n=8, upto=0)
        # axle, springs and wheels
        with k.use(td=0.4): k.rod((0, -44.6, 16), (0, 44.6, 16), 2.0, 'od', n=12, upto=2)
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('wheel'):
                with k.at((0, 47.0, 16.0)): road_wheel(k, 16.0, 9.4, 8.6)
                # leaf spring: main leaf with rolled eyes, fixed hanger ahead, swinging shackle behind, U-bolts and clamp plate round the axle
                for i, L in enumerate((19, 13, 8)): k.pipe([(-L, 37.4, 13.4 - i * 0.8 + 2.8 * (L / 19) ** 2), (-L / 2, 37.4, 13.4 - i * 0.8 + 0.7 * (L / 19) ** 2), (0, 37.4, 13.4 - i * 0.8), (L / 2, 37.4, 13.4 - i * 0.8 + 0.7 * (L / 19) ** 2), (L, 37.4, 13.4 - i * 0.8 + 2.8 * (L / 19) ** 2)], 0, 'park', steps=2, sec=G.rect(-1.0, -0.36, 1.0, 0.36), upto=1)
                for x in (-19.2, 19.2): k.rod((x, 36.3, 16.5), (x, 38.5, 16.5), 0.95, 'park', n=12, upto=1); k.rod((x, 35.6, 16.5), (x, 39.2, 16.5), 0.42, 'steel', n=8, upto=1)
                for y in (35.75, 38.65):
                    k.ext(G.rounded([(17.6, 19.7), (20.8, 19.7), (20.3, 15.6), (18.1, 15.6)], [0, 0, 0.7, 0.7], 1), y, y + 0.4, 'od', 'y', 0.08, upto=1)
                    k.ext(G.rounded([(-20.0, 15.7), (-18.4, 15.7), (-19.3, 19.3), (-20.9, 19.3)], 0.6, 1), y, y + 0.4, 'park', 'y', 0.08, upto=1)
                k.rod((-20.1, 35.6, 18.6), (-20.1, 39.2, 18.6), 0.42, 'steel', n=8, bev=0.08, upto=0); k.box(-21.4, 36.0, 18.0, -18.8, 38.7, 19.6, 'od', 0.15, upto=1)
                for x in (-2.7, 2.7): k.pipe([(x, 36.1, 10.4), (x, 36.1, 17.0), (x, 36.35, 17.95), (x, 37.4, 18.35), (x, 38.45, 17.95), (x, 38.7, 17.0), (x, 38.7, 10.4)], 0.32, 'steel', 6, steps=1, upto=1)
                k.box(-3.4, 35.6, 10.75, 3.4, 39.2, 11.35, 'od', 0.12, axis='x', upto=1); k.box(-2.2, 36.5, 13.7, 2.2, 38.3, 14.7, 'od', 0.15, axis='x', upto=1)
    with k.use(mud=0.0, wear=1.0, rust=0.45, dust=1.3):
        # turret ring with bolts, then the tub: lower drum, upper wall open at the back, rolled rim
        k.turn([(21.0, 26.5), (22.6, 26.5), (23.0, 26.0), (23.0, 24.4), (32.6, 24.0), (33.0, 25.2), (36.4, 25.2), (36.8, 24.4), (37.4, 22.0), (39.6, 17.2), (40.4, 15.8)], 'od', 36, axis='z')
        for i in range(16): a = i * np.pi / 8; k.bolt((25.6 * np.cos(a), 25.6 * np.sin(a), 22.9), (0, 0, 1), 0.55, 0.45, 'steel', 'hex')
        for i in range(10): a = i * np.pi / 5 + 0.13; k.bolt((25.1 * np.cos(a), 25.1 * np.sin(a), 34.7), (np.cos(a), np.sin(a), 0), 0.55, 0.4, 'steel', 'hex')
        k.turn([(39.8, 15.9), (53.6, 15.9), (54.0, 15.6), (54.0, 15.0), (41.0, 15.0), (41.0, 0)], 'od', 36, axis='z')
        with k.use(td=2.2):
            k.emit(tub_wall(k, 14.95, 15.5, 52.4, 'od'))
            k.emit(long_pipe(k, tub_bead(), 0.75, 'od', 9, 4), upto=2)
        # race round the tub for the trunnion rollers of the gun part, on a hoop and stub ribs; everything outside stays within 16.2 u of the axis
        arc = lambda a0, a1, z, r_, n: [(r_ * np.cos(q), r_ * np.sin(q), z) for q in np.radians(np.linspace(a0, a1, n))]
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('race'): k.pipe(arc(48, 140, 66.0, 15.8, 14), 0, 'od', steps=1, sec=[(-0.35, -3.9), (0.5, -3.9), (0.5, 3.9), (-0.35, 3.9), (-0.35, 3.06), (0.2, 3.06), (0.2, -3.06), (-0.35, -3.06)], up=(0, 0, 1), upto=2)
        k.pipe(arc(-140, 140, 59.9, 15.6, 33), 0, 'od', steps=1, sec=G.rect(-0.5, -0.65, 0.3, 0.65), up=(0, 0, 1), upto=1)
        for a in (-134, -112, -90, -68, -44, -22, 0, 22, 44, 68, 90, 112, 134):
            with k.at((0, 0, 0), R('z', a)): k.box(15.3, -0.45, 53.9, 16.05, 0.45, 59.4, 'od', 0.12, 0, axis='z', upto=1)
        for a in np.radians(np.arange(-123, 124, 22.4)): k.bolt((15.45 * np.cos(a), 15.45 * np.sin(a), 56.6), (np.cos(a), np.sin(a), 0), 0.42, 0.28, 'od', 'rivet')
        for a in np.radians((-32, -16, 0, 16, 32)): k.bolt((15.45 * np.cos(a), 15.45 * np.sin(a), 61.9), (np.cos(a), np.sin(a), 0), 0.42, 0.28, 'od', 'rivet')
        with k.use(td=2.2):
            for a in np.radians((56, 74, 92, 110, 128, -56, -74, -92, -110, -128)):
                for z in (62.5, 69.5): k.bolt((15.0 * np.cos(a), 15.0 * np.sin(a), z), (-np.cos(a), -np.sin(a), 0), 0.5, 0.35, 'steel', 'hex')
            for a in np.radians((-120, -90, -60, -30, 30, 60, 90, 120)): k.bolt((15.0 * np.cos(a), 15.0 * np.sin(a), 56.6), (-np.cos(a), -np.sin(a), 0), 0.42, 0.28, 'od', 'rivet')
            # inside: seat on its post, back rest, foot bar
            k.ext(G.rounded(G.rect(-9, -6.5, 4, 6.5), 2.2, 3), 47.0, 49.4, 'canvas', 'z', 0.8, upto=1); k.turn([(41, 3.4), (41.6, 3.4), (41.8, 2.2), (47.2, 2.2)], 'park', 14, axis='z', c=(-2.5, 0, 0), upto=1)
            with k.at((-9.6, 0, 50), R('y', -10)): k.ext(G.rounded(G.rect(-5.5, 0, 5.5, 11), 2, 3), -1.0, 1.0, 'canvas', 'x', 0.7, upto=1); k.ext(G.rounded(G.rect(-4.8, 0.6, 4.8, 10.2), 1.6, 2), -1.5, -0.9, 'od', 'x', 0.12, upto=1)
            for y in (-3.2, 3.2): k.pipe([(-5.0, y, 46.6), (-9.6, y, 46.8), (-10.9, y, 48.6), (-11.4, y, 54.0)], 0, 'park', steps=3, sec=G.rect(-0.7, -0.2, 0.7, 0.2), up=(0, 1, 0), upto=0)
            controls(k)
        # power charger: finned single-cylinder engine, generator with the tank over it, exhaust, tube frame; its two cables run to the turret ring
        with k.at((-50.5, 0, 21.2)): charger(k)
        # deck stowage: two spare chests, tool box, cable coil
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('stow'), k.at((42.5, 26.5, 21.2)): k.box(-12.5, -9.5, 0, 12.5, 9.5, 11.5, 'od', 0.4, axis='x'); k.box(-13, -10, 10.4, 13, 10, 12.8, 'od', 0.4, axis='x', upto=2); [k.box(x - 1, 9.6, 8.4, x + 1, 10.5, 12.2, 'steel', 0.12, 0, upto=1) for x in (-7, 7)]
        for i in range(4): k.torus(7.6 - 0.5 * (i % 2), 0.62, 'black', 'z', (-34, -30, 21.8 + i * 1.05), n=20, m=(5, 5, 4, 3)[k.lod], upto=1 if i else 2)
        with k.at((0, -40.35, 19.8)), k.use(td=3.0): k.box(-4, -0.06, -1.4, 4, 0, 1.4, 'plate', 0, 0, axis='y', upto=1)
        for y0, y1, yb in ((4.0, 3.0, -1.5), (9.0, 8.0, 11.5)): k.pipe([(-42.9, y0, 27.0), (-41.0, y0, 26.4), (-39.4, y0 + (yb - y0) * 0.4, 22.6), (-36.0, yb, 21.7), (-31.4, yb, 21.7), (-28.6, y1, 23.4), (-26.6, y1, 25.0), (-24.9, y1, 25.2)], 0.5, 'black', 6, steps=4, upto=1); k.turn([(-25.4, 0.5), (-25.4, 0.95), (-24.9, 1.1), (-22.8, 1.1)], 'steel', 10, c=(0, y1, 25.2), upto=1)


# ---------------------------------------------------------------- specs
def S2(fn, size, hulls=None, ground=0.0, surface='metal', st=None, name=None, res=None, drop=None, **kw):
    """lazy build_prop spec: four LODs on one chart layout, one fixed-size atlas"""
    def make():
        ms = G.lods(fn, drop=drop); sten = [dict(q, img=M.stencil(q) if 'hs' in q else M.text(q['lines'])) for q in (st or {}).get(name, ())]; lo, hi = ms[0].bounds()
        return dict(lods=ms, lod_thresholds=LOD_T, size=size, atlases={'main': dict(size=size, fixed=True)}, ground=ground, surface=surface, metal=True, shaders=M.shaders(ms[0], sten), stock={}, hulls=hulls,
                    res=res or max(0.38, float((hi - lo).max()) / 260.0), **kw)
    return make


BIG = (0.0, 2.2, 5.5, 20.0, 2.4)       # Kit.DROP for the howitzer carriage and the trailer

SMALL = (0.0, 1.3, 4.5, 6.0)            # the door guns keep butt, grip and muzzle to the last


def specs():
    P = MG.pts_box
    return {
        'm2_gun': S2(m2_gun, 2048, ground=None, st=DOOR, name='m2_gun', dynamic=True, hulls=[P(-34, -6, 0, 64, 16, 14)]),
        'm3_tripod': S2(m3_tripod, 1024, hulls='fit'),
        'm63_mount': S2(m63_mount, 1024, hulls='fit'),
        'dshk_gun': S2(dshk_gun, 2048, ground=None, st=DOOR, name='dshk_gun', dynamic=True, hulls=[P(-39, -8, -4, 82, 8, 14)]),
        'dshk_mount': S2(dshk_mount, 1024, hulls='fit'),
        'quad50_mount': S2(quad50_mount, 2048, hulls='fit', drop=BIG),
        'quad50_gun': S2(quad50_gun, 2048, ground=None, hulls='fit', dynamic=True),
        'm60_gun': S2(m60_gun, 2048, ground=None, drop=SMALL, st=DOOR, name='m60_gun', hulls=[P(-30, -3, -3, 46, 10, 8)]),
        'pk_gun': S2(pk_gun, 2048, ground=None, drop=SMALL, st=DOOR, name='pk_gun', hulls=[P(-30, -3, -3, 46, 9, 7)]),
    }
