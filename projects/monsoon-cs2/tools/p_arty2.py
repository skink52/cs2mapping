"""Artillery, rebuilt from real dimensions (22 Dec 2026): M102 105 mm howitzer (carriage + elevating gun), the 122 mm single-tube launcher
(tripod + launch tube), its rocket, the 105 mm round, the ready rack, the rocket crate and the small-arms crate. Same names, origins,
pivots and muzzle points as p_arty / p_base; MV_GUNS2=0 brings the old ones back.

Frame: +x muzzle, +y left, +z up. The elevating part's origin is its trunnion, bore on z 0. The old howitzer is about 1.45 times the real one
(tube 204 u from breech to muzzle against 3.6 m), so the M102 is drawn in its real proportions at that scale. Rockets, shells and crates are 1 : 1.
Kit: mv_gunkit, mv_gunmat. AI-generated (Claude) for skink52. Not compiled, not seen in game.
"""
import numpy as np
import geo
import mv_geo as MG
import mv_gunkit as G
import mv_gunmat as M
from p_guns2 import knuckle, leg, road_wheel, LOD_T, S2, BIG

R = geo.rot


def handwheel(k, c, r, axis='y', side=1, spokes=3, mat='park'):
    """dished handwheel with a knob; side: which way it stands off its hub"""
    with k.at(c, {'y': np.eye(3), 'x': R('z', -90), 'z': R('x', 90)}[axis]):
        k.torus(r, r * 0.085, mat, 'y', n=28, m=(5, 5, 4, 3)[k.lod], upto=2); k.turn([(-1.2, 0), (-1.2, r * 0.20), (0.8, r * 0.20), (0.8, 0)], mat, 12, axis='y', upto=1)
        for i in range(spokes): a = 2 * np.pi * i / spokes + 0.5; k.rod((r * 0.15 * np.cos(a), -0.5 * side, r * 0.15 * np.sin(a)), (r * np.cos(a), 0, r * np.sin(a)), r * 0.06, mat, n=6, caps=False, upto=1)
        k.turn([(0, 0.35), (0.6, 0.55), (2.4, 0.62), (3.0, 0.4), (3.0, 0)] if side > 0 else [(-3.0, 0), (-3.0, 0.4), (-2.4, 0.62), (-0.6, 0.55), (0, 0.35)], 'black', 9, axis='y', c=(r * 0.95, 0, 0), upto=1)


# ---------------------------------------------------------------- M102 howitzer
TRAIL = [(26, 17.5, 25.0), (12, 21.0, 27.5), (-12, 22.6, 30.5), (-46, 22.8, 34.4), (-82, 20.4, 36.6), (-114, 14.6, 36.0), (-138, 8.6, 33.4), (-156, 5.2, 30.6)]          # centre line of one trail arm
TRAIL_S = (0.86, 1.0, 1.06, 1.06, 1.0, 0.95, 0.9, 0.86)          # its section (5.8 x 9.2) times this


def _trail(x):
    """centre y, z and the height of the top face of the (left) trail arm at x"""
    q = G.smooth_path(TRAIL, 8); a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); o = np.argsort(q[:, 0]); y, z, t = [np.interp(x, q[o, 0], v[o]) for v in (q[:, 1], q[:, 2], a / a[-1])]
    return y, z, z + 4.6 * np.interp(t, np.linspace(0, 1, 8), TRAIL_S)


def howitzer_carriage(k):
    """M31 carriage in the firing position: aluminium box trail bowed round the breech, firing platform with an open well for the recoiling
    breech, traversing ring carrying the trail on two side plates and a front column, raised wheels on their suspension arms (cranked: no
    axle between the arms), trail roller, lunette, trunnion side frames, elevating screws, laying gear, gunner's seat.
    The well and the space |y| < 18.3 between the arms stay clear of the gun at pitch 0..62 with 0..26 u of recoil (checked by sampling)"""
    S = (-1, 1); W0, W1 = 14.2, 15.6          # recoil well: half width inside and outside its kerbs
    with k.use(mud=3.5, wear=1.2, rust=0.3, cast=0.4):
        # platform: a disc cut open from x -5 to the rear rim, rolled rim, ribs, kerbs round the well, stake lugs
        a0 = np.degrees(np.arcsin(W1 / 59.8)); t = np.radians(np.linspace(-180 + a0, 180 - a0, 45)); cut = [(59.8 * np.cos(q), 59.8 * np.sin(q)) for q in t] + [(-5.0, W1), (-5.0, -W1)]
        with k.use(td=0.55): k.ext(cut, 1.0, 2.6, 'od', 'z', 0, caps=(0, 1), lo=[(-57.8, -W1), (-5, -W1), (-5, W1), (-57.8, W1)] + [(60.5 * np.cos(q), 60.5 * np.sin(q)) for q in np.radians([140, 90, 45, 0, -45, -90, -140])])
        with k.use(td=0.12): k.ext(cut, 0.0, 1.0, 'od', 'z', 0, caps=(1, 0), upto=2)
        k.turn([(0.0, 58.0), (0.0, 60.6), (0.2, 61.6), (3.2, 62.0), (3.9, 61.4), (3.9, 59.4), (2.4, 57.8)], 'od', 48, axis='z', a0=-180 + a0, a1=180 - a0, upto=2)
        for i in range(12):
            if i in (5, 6): continue
            with k.at((0, 0, 0), R('z', 15 + 30 * i)), k.inst('rib'): k.ext([(26.4, 2.4), (59.6, 2.4), (59.6, 3.5), (56, 4.4), (30, 6.2), (26.4, 6.2)], -0.8, 0.8, 'od', 'y', 0.25, upto=2)
        for i in range(8):
            with k.at((0, 0, 0), R('z', 22.5 + 45 * i)), k.inst('lug'):
                k.box(54.2, -2.6, 2.4, 61.0, 2.6, 5.6, 'od', 0.4, 0.0, axis='z', upto=2); k.turn([(5.4, 1.9), (6.2, 1.9), (6.2, 1.0), (7.8, 1.0), (7.8, 0)], 'steel', 8, axis='z', c=(57.4, 0, 0), upto=1)
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('kerb'):
                k.ext([(-61.6, 0.2), (-5.0, 0.2), (-5.0, 5.6), (-57, 5.0), (-61.6, 5.0)], W0, W1, 'od', 'y', 0.3, upto=2); k.box(-62.0, W1 - 0.4, 0.2, -57.6, W1 + 2.6, 5.4, 'od', 0.4, axis='z', upto=2)
                k.box(-57.8, W1 - 0.2, 2.4, -14.6, W1 + 2.2, 3.3, 'od', 0.2, axis='x', upto=2); k.bolts([(x, W1 + 1.1, 3.25) for x in (-50, -36, -22)], (0, 0, 1), r=0.6, h=0.45)
        k.box(-5.2, -W1, 0.2, -3.8, W1, 5.6, 'od', 0.3, axis='y', upto=2)
        with k.use(td=0.8): k.ext([(-6.0, -W1)] + [(-66 - 6.0 * np.cos(q), 17.0 * np.sin(q)) for q in np.linspace(-np.pi / 2, np.pi / 2, 9)] + [(-6.0, W1)], -0.6, 0.8, 'pit', 'z', 0.3, caps=(2, 1), lo=[(-6, -W1), (-68, -W1), (-72, 0), (-68, W1), (-6, W1)])
        # traversing ring: fixed race bolted to the platform, dark roller gap, turning ring; both stop at end blocks beside the well
        for pr, mt, up in (([(2.2, 27.0), (4.8, 26.7), (5.8, 25.6), (5.8, 18.2), (2.4, 17.8)], 'od', 2), ([(5.6, 24.6), (6.6, 24.6)], 'void', 1), ([(6.6, 19.2), (5.6, 19.2)], 'void', 1), ([(6.4, 25.2), (6.8, 25.8), (8.6, 25.8), (9.2, 25.2), (9.2, 18.9), (8.8, 18.3), (6.4, 18.5)], 'alu', 2)):
            k.turn(pr, mt, 33, axis='z', a0=-124, a1=124, upto=up)
        for s in S:
            with k.at((0, 0, 0), R('z', 124.6 * s)), k.inst('ringend'): k.box(17.5, -0.9, 2.4, 27.0, 0.9, 9.7, 'od', 0.3, axis='x'); k.bolt((22.2, 0.9 * s, 6.2), (0, s, 0), 0.7, 0.45, 'steel', 'hex')
        for i in range(10): q = np.radians(-115 + 230 * i / 9); k.bolt((26.1 * np.cos(q), 26.1 * np.sin(q), 5.05), (0.45 * np.cos(q), 0.45 * np.sin(q), 1), 0.7, 0.55, 'steel', 'hex', upto=0)
    with k.use(mud=9.0, wear=1.1, rust=0.0):
        # what carries the trail on the ring: a gusseted side plate under each arm and a column under the front cross head
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('cheek'):
                k.ext([(-15.2, 9.0), (15.2, 9.0), (15.2, 10.8), (11.4, 15.0), (13.0, 27.0), (-19.0, 30.0), (-12.0, 15.0), (-15.2, 10.8)], 18.9, 20.7, 'alu', 'y', 0.3, 1.0, lo=[(-15.2, 2.4), (15.2, 2.4), (13, 27), (-19, 30)])          # (the last LOD has no ring: the plates reach the platform)
                k.ext(G.rounded([(-15.2, 18.6), (15.2, 18.6), (12.0, 22.6), (-12.0, 22.6)], 0.8, 1), 9.0, 10.3, 'alu', 'z', 0.25, upto=2); k.turn([(20.65, 5.4), (21.1, 5.4), (21.1, 4.7), (20.75, 4.4), (20.75, 0)], 'alu', 20, axis='y', c=(-1.6, 0, 19.0), upto=1)
                for x in (-9.0, 7.4): k.ext([(20.4, 10.0), (22.4, 10.0), (24.6, 25.0), (24.4, 28.6), (20.4, 28.0)], x - 0.6, x + 0.6, 'alu', 'x', 0.2, upto=2)
                k.bolts([(x, 21.6, 10.25) for x in (-11.6, -5.0, 3.2, 11.0)], (0, 0, 1), r=0.7, h=0.5)
        k.ext([(17.6, 9.0), (25.6, 9.0), (25.6, 11.0), (27.4, 22.2), (20.4, 22.6), (17.6, 11.0)], -8.6, 8.6, 'alu', 'y', 0.5, 0.6, lo=[(17.6, 2.4), (25.6, 2.4), (27.4, 22.2), (20.4, 22.6)]); k.box(16.8, -10.4, 9.0, 26.0, 10.4, 10.4, 'alu', 0.3, 0.6, axis='z', upto=2); k.bolts([(x, y, 10.35) for x in (18.4, 24.4) for y in (-9.6, 9.6)], (0, 0, 1), r=0.7, h=0.5)
        with k.at((26.44, 0, 16.2), R('y', np.degrees(np.arctan2(1.8, 11.2)))): k.turn([(-0.1, 2.9), (0.45, 2.9), (0.45, 2.4), (0.1, 2.1), (0.1, 0)], 'alu', 18, upto=1)          # square to the raked face
        # trail: two box members bowed out round the breech and up, joined by the front cross head, a cross member behind the recoil stroke and the rear box
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('trail'):
                k.pipe(TRAIL, 0, 'alu', steps=3, sec=G.rounded(G.rect(-2.9, -4.6, 2.9, 4.6), 0.9, 1), scale=TRAIL_S)
                for x in (-28, -64):          # doubler plates that follow the arm
                    (ya, za, _), (yb, zb, _) = _trail(x - 6), _trail(x + 6)
                    with k.at((x, (ya + yb) / 2 + (3.12 if x > -50 else 3.0), (za + zb) / 2), R('z', np.degrees(np.arctan2(yb - ya, 12))) @ R('y', -np.degrees(np.arctan2(zb - za, 12)))): k.box(-6, -0.3, -2.9, 6, 0.4, 2.9, 'alu', 0.12, 0.8, axis='y', upto=1); [k.bolt((a, 0.4, b), (0, 1, 0), 0.45, 0.3, 'steel', 'hex') for a in (-5.0, 5.0) for b in (-1.9, 1.9) if x < -50]
                # lifting handle, weld collar at the bend
                k.pipe([(-104, 18.6, 36.5), (-105, 22.2, 37), (-117, 18.6, 36.6), (-118, 14.8, 36)], 0.6, 'steel', 5, steps=2, upto=1)
        k.ext(G.rounded(G.rect(-20, 21.5, 20, 29.5), 1.4, 2), 20.5, 28.0, 'alu', 'x', 0.5)
        for s in S: k.box(27.8, s * 9.4, 22.6, 28.5, s * 17.6, 28.4, 'alu', 0.15, 0.6, axis='x', upto=1); k.bolts([(28.45, s * y, z) for y in (10.6, 16.4) for z in (23.8, 27.2)], (1, 0, 0), r=0.55, h=0.4); k.ext(G.rounded([(27.6, 22.4), (31.0, 22.8), (31.0, 26.6), (27.6, 27.6)], 0.9, 1), s * 5.4, s * 6.6, 'alu', 'y', 0.2, upto=2)
        k.rod((29.4, -7.4, 24.7), (29.4, 7.4, 24.7), 0.9, 'steel', n=10, bev=0.2, upto=1)          # towing pin in its two ears
        k.box(-86, -19.0, 34.4, -81, 19.0, 38.9, 'alu', 0.6, axis='y', upto=2); [k.ext([(-80.8, s * 18.6), (-80.8, s * 12.0), (-76.0, s * 18.6)], 36.0, 37.2, 'alu', 'z', 0.15, upto=1) for s in S]
        k.ext([(-177, 25.0), (-150, 25.4), (-146, 28), (-146, 34.6), (-151, 36.2), (-174, 36.6), (-177, 34.6)], -7.6, 7.6, 'alu', 'y', 0.6, 0.6)
        for s in S:
            k.ext(G.rounded(G.rect(-173, 27.2, -153, 34.2), 1.2, 1), s * 7.4, s * 8.0, 'alu', 'y', 0.2, upto=1)
            k.bolts([(-171.2, s * 7.95, 28.9), (-154.8, s * 7.95, 28.9), (-163, s * 7.95, 33.2)], (0, s, 0), r=0.45, h=0.3)
            k.pipe([(-171.0, s * 7.8, 26.2), (-171.0, s * 10.6, 26.0), (-159.0, s * 10.6, 26.0), (-159.0, s * 7.4, 26.2)], 0.6, 'steel', 5, steps=2, upto=1)          # grab handle
        # trail roller in its fork, lunette on a bolted flange, retaining pin
        for s in S: k.ext(G.rounded([(-184, 11), (-176, 4.4), (-170, 6.4), (-164, 26), (-176, 26)], 1.8, 1), s * 9.4, s * 10.8, 'alu', 'y', 0.25, upto=3); k.turn([(10.6, 3.0), (11.5, 3.0), (11.9, 2.4), (11.9, 0)] if s > 0 else [(-11.9, 0), (-11.9, 2.4), (-11.5, 3.0), (-10.6, 3.0)], 'alu', 14, axis='y', c=(-175.6, 0, 9.0), upto=1)
        k.box(-177, -10.6, 24.0, -163, 10.6, 26.4, 'alu', 0.4, axis='y'); k.rod((-175.6, -12.6, 9), (-175.6, 12.6, 9), 1.5, 'steel', n=10, bev=0.3, upto=2)
        k.turn([(-8.8, 4.0), (-8.8, 7.6), (-7.8, 8.7), (-6.0, 9.0), (6.0, 9.0), (7.8, 8.7), (8.8, 7.6), (8.8, 4.0)], 'rubber', 20, axis='y', c=(-175.6, 0, 9.0), upto=3); [k.turn([(s * 8.6 - (0.2 if s < 0 else 0), 0), (s * 8.6 - (0.2 if s < 0 else 0), 4.4), (s * 8.6 + (0.2 if s > 0 else 0), 4.4), (s * 8.6 + (0.2 if s > 0 else 0), 0)], 'alu', 14, axis='y', c=(-175.6, 0, 9.0), upto=2) for s in S]
        k.ext(G.rounded([(-188, 29.6), (-176, 27.6), (-176, 38.0), (-184, 38.6), (-188, 36.4)], 0.6, 1), -4.6, 4.6, 'alu', 'y', 0.4, upto=3); k.torus(3.8, 1.15, 'park', 'z', (-194.9, 0, 33), m=(6, 5, 4, 3)[k.lod], upto=3); k.rod((-191.6, 0, 33), (-187, 0, 33), 1.5, 'park', n=10, upto=2)
        k.turn([(-188.9, 1.4), (-188.9, 2.7), (-188.6, 3.0), (-187.8, 3.0)], 'park', 18, c=(0, 0, 33), upto=1); k.bolts([(-188.85, 2.15 * np.cos(q), 33 + 2.15 * np.sin(q)) for q in np.arange(4) * np.pi / 2 + np.pi / 4], (-1, 0, 0), r=0.45, h=0.35)
        k.rod((-181.4, -5.4, 32.6), (-181.4, 5.4, 32.6), 0.8, 'steel', n=8, upto=1); k.torus(1.3, 0.2, 'steel', 'x', (-181.4, 5.6, 31.5), n=12, m=4, upto=0)
        # traversing bar in its socket, folded forward along the trail into a clip on a cross strap
        k.turn([(35.6, 2.9), (36.9, 2.9), (37.2, 2.0), (40.6, 2.0), (41.0, 1.6), (41.0, 0)], 'park', 16, axis='z', c=(-168, 0, 0), upto=2); k.rod((-169.6, 0, 39.2), (-133, 0, 40.8), 1.05, 'steel', n=10, bev=0.3, upto=2); k.rod((-139.5, 0, 40.52), (-133.4, 0, 40.78), 1.4, 'black', n=9, bev=0.25, upto=1)
        k.box(-144.4, -9.4, 35.6, -141.4, 9.4, 37.2, 'alu', 0.3, axis='y', upto=2); [k.ext([(-1.7, 37.0), (-1.1, 37.0), (-1.05, 39.6), (-0.8, 41.4), (-1.5, 42.0), (-1.7, 40.0)] if s < 0 else [(1.1, 37.0), (1.7, 37.0), (1.7, 40.0), (1.5, 42.0), (0.8, 41.4), (1.05, 39.6)], -143.8, -142.0, 'park', 'x', 0.06, upto=1) for s in S]
        # trunnion side frames: webbed plates; the bearing face is flush and finished, so it still looks right while the gun is back in recoil
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('frame'):
                k.ext([(-26, 27), (21, 25), (17, 33), (7.4, 47.0), (4, 50.4), (-4, 50.4), (-7.4, 47.0), (-20, 35)], 18.4, 20.0, 'alu', 'y', 0.3, 0.8, lo=[(-26, 27), (21, 25), (6, 50.4), (-6, 50.4)])
                k.ext(G.rounded([(-23.8, 27), (-21.4, 27), (-3.0, 46), (3.0, 46), (15.6, 26), (18.6, 26), (6.0, 48.6), (-6.0, 48.6)], 0.4, 1), 19.8, 22.4, 'alu', 'y', 0.3, upto=2)
                k.turn([(18.0, 3.5), (18.0, 5.0), (18.6, 5.4), (24.2, 5.4), (24.6, 5.0), (24.6, 0)], 'alu', 24, axis='y', c=(0, 0, 44), upto=2); k.turn([(18.0, 0), (18.0, 3.6)], 'steel', 24, axis='y', c=(0, 0, 44), upto=2); k.turn([(17.95, 0), (17.95, 1.0)], 'black', 12, axis='y', c=(0, 0, 44), upto=0)
                k.turn([(24.4, 3.2), (25.4, 3.2), (25.7, 2.8), (25.7, 0)], 'steel', 14, axis='y', c=(0, 0, 44), upto=1); k.bolt((0, 25.65, 44), (0, 1, 0), 0.7, 0.5, 'steel', 'dome')
                for i in range(6): q = i * np.pi / 3; k.bolt((4.25 * np.cos(q), 24.55, 44 + 4.25 * np.sin(q)), (0, 1, 0), 0.55, 0.45, 'steel', 'hex')
                for x, z in ((-13, 33.2), (0, 35.5), (10.5, 32.5)): k.turn([(19.9, 2.9), (20.35, 2.9), (20.35, 2.4), (20.05, 0)], 'alu', 12, axis='y', c=(x, 0, z), upto=1)
        # elevating screws: gear housing between arm and cross head, bellows collar, threaded screw; the gun carries the nuts
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('screw'):
                k.box(11.6, 11.8, 22.6, 21.0, 19.4, 30.0, 'alu', 0.6, 1.2, axis='y', upto=2); k.ext(G.rounded(G.rect(12.4, 23.6, 19.8, 29.0), 1.0, 2), 11.3, 11.9, 'alu', 'y', 0.2, upto=1)
                k.turn([(29.8, 2.9), (30.5, 2.9), (30.8, 2.5), (31.2, 2.7), (31.5, 2.2), (31.9, 2.4), (32.2, 1.8), (32.4, 1.1)], 'black', 12, axis='z', c=(15.3, 14.2, 0), upto=1)
                with k.use(td=1.8): k.turn([(32.0, 1.05), (54.4, 1.05)], 'thread', 14, axis='z', c=(15.3, 14.2, 0), upto=2)
                k.turn([(54.2, 1.0), (54.3, 1.45), (55.6, 1.45), (55.9, 1.1), (55.9, 0)], 'steel', 12, axis='z', c=(15.3, 14.2, 0), upto=2)
        k.rod((16.2, -12.0, 26.3), (16.2, 12.0, 26.3), 0.9, 'steel', n=10, upto=2)
        # suspension arms, axle stubs, brake drums, wheels held clear of the ground
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('wheel'):
                k.rod((-40, 23.5, 30), (-40, 43 if k.lod < 3 else 49.6, 30), 2.7, 'alu', n=16); k.turn([(25.0, 2.6), (25.0, 4.6), (26.6, 4.6), (27.0, 4.2), (27.2, 2.7)], 'alu', 16, axis='y', c=(-40, 0, 30), upto=1)
                k.ext(G.rounded([(-49, 26.4), (-33, 25.4), (-18, 27.8), (-18, 33), (-34, 35), (-49, 33.6)], 2.2, 1), 27.0 if k.lod < 3 else 25.4, 32.0, 'alu', 'y', 0.6); k.rod((-22.4, 24, 30.4), (-22.4, 33.4, 30.4), 2.2, 'steel', n=12, upto=1); k.bolt((-22.4, 33.3, 30.4), (0, 1, 0), 1.3, 0.8, 'steel', 'hex', upto=1)
                k.turn([(42.0, 5.0), (42.0, 10.0), (42.8, 11.0), (44.4, 11.0), (44.7, 10.6), (52.0, 10.4)], 'alu', 21, axis='y', c=(-40, 0, 30), upto=2); k.turn([(31.8, 3.6), (41.0, 3.6), (42.1, 5.4)], 'alu', 13, axis='y', c=(-40, 0, 30), upto=2)
                tl = k.tol; k.tol = tl * (1.7 if k.lod == 3 else 1.0)          # plainer wheels in the last LOD
                with k.at((-40, 56.0, 30)), k.use(mud=9.0): road_wheel(k, 26.0, 14.6, 14.4, nuts=6, lugs=22, depth=1.2)
                k.tol = tl
                k.rod((-30, 23.6, 36.6), (-30, 24.0, 38.6), 0.8, 'steel', n=8, bev=0.15, upto=0); k.pipe([(-30, 23.9, 38.0), (-31, 30, 40.4), (-37, 38, 41.4), (-40, 43.0, 40.4)], 0.45, 'black', 6, steps=3, upto=1); k.rod((-40, 43.0, 39.6), (-40, 43.0, 41.4), 0.8, 'steel', n=8, upto=0)                        # brake hose and its union
                # hand brake: lever on a boss through the arm, clevis and pull rod to the backplate
                k.box(-54.6, 25.0, 30.4, -47.8, 26.6, 35.8, 'alu', 0.25, 0.8, axis='y', upto=1); k.rod((-51.2, 26.2, 33), (-51.2, 31.2, 33), 1.6, 'steel', n=10, upto=1); k.bolts([(-53.6, 26.55, 34.8), (-48.8, 26.55, 31.4)], (0, 1, 0), r=0.45, h=0.3)
                k.rod((-53.7, 29.8, 28.5), (-44.8, 29.8, 44.5), 0.95, 'steel', n=8, upto=1); k.rod((-47.6, 29.8, 39.46), (-44.5, 29.8, 45.0), 1.25, 'black', n=10, bev=0.3, upto=1)
                k.rod((-53.7, 28.6, 28.5), (-53.7, 31.0, 28.5), 1.1, 'steel', n=8, upto=1); k.rod((-53.7, 30.8, 28.5), (-45.0, 42.2, 24.6), 0.45, 'steel', n=6, caps=False, upto=1); k.rod((-45.0, 41.0, 24.6), (-45.0, 42.4, 24.6), 1.0, 'steel', n=8, upto=1)
        # laying gear on the left: gear boxes on brackets bolted to the arm and the frame, handwheels, shafts
        k.ext([(20.8, 35.0), (25.0, 35.0), (25.6, 40.0), (26.6, 44.6), (22.6, 44.6), (20.8, 40.0)], -23, -16.6, 'alu', 'x', 0.3, 0.6, upto=2); k.ext([(-17.4, 36.4), (-17.4, 44.0), (-9.0, 43.8), (-9.0, 38.0)], 19.4, 21.6, 'alu', 'y', 0.2, upto=2)
        k.box(-24, 22.4, 44.0, -15.6, 28.0, 52.0, 'alu', 0.6, 1.0, axis='y'); k.ext(G.rounded(G.rect(-23.2, 44.8, -16.4, 51.2), 1.0, 2), 27.8, 28.7, 'alu', 'y', 0.2, upto=1); k.bolts([(x, 28.65, z) for x in (-22.3, -17.3) for z in (45.8, 50.2)], (0, 1, 0), r=0.4, h=0.3)
        k.ext(G.rounded([(-38.2, 22.0), (-29.0, 22.0), (-29.0, 28.6), (-38.2, 28.6)], 1.0, 1), 37.2, 38.7, 'alu', 'z', 0.25, upto=2); k.box(-36.2, 23.0, 38.4, -30.8, 28.4, 41.2, 'alu', 0.4, 0.8, axis='z', upto=2); k.bolts([(x, y, 38.65) for x in (-37.2, -30.0) for y in (23.0, 27.6)], (0, 0, 1), r=0.5, h=0.4)
        k.box(-37, 24.4, 40.4, -30, 29.4, 48.0, 'alu', 0.6, 1.0, axis='y'); k.ext(G.rounded(G.rect(-36.2, 41.2, -30.8, 47.2), 1.0, 2), 29.2, 30.1, 'alu', 'y', 0.2, upto=1); k.bolts([(x, 30.05, z) for x in (-35.4, -31.6) for z in (42.0, 46.4)], (0, 1, 0), r=0.4, h=0.3)
        k.rod((-31, 26.4, 44.7), (-23, 25.6, 44.9), 0.8, 'steel', n=8, upto=1); k.rod((-19.8, 25.2, 51.8), (-19.8, 25.2, 53.0), 0.4, 'brass', n=7, bev=0.12, upto=0); k.rod((-33.5, 27.0, 47.8), (-33.5, 27.0, 49.0), 0.4, 'brass', n=7, bev=0.12, upto=0)
        k.turn([(-24.5, 1.95), (-24.9, 1.95), (-24.9, 2.35), (-24.5, 2.5), (-23.8, 2.5)], 'park', 20, c=(0, 25.2, 48.6), upto=1); k.turn([(-24.6, 0), (-24.6, 2.0)], 'dial', 20, c=(0, 25.2, 48.6), upto=1)          # elevation counter, facing the gunner
        k.rod((-16.0, 26.6, 46.6), (13.6, 26.6, 28.4), 0.75, 'steel', n=9, upto=1); [k.rod(p_, q_, 1.25, 'park', n=8, bev=0.25, upto=1) for p_, q_ in (((-15.8, 26.6, 46.5), (-12.6, 26.6, 44.5)), ((10.4, 26.6, 30.4), (13.4, 26.6, 28.5)))]; k.box(12.4, 22.6, 23.4, 19.0, 28.6, 29.8, 'alu', 0.6, 1.0, axis='y', upto=2); k.bolts([(x, 28.55, z) for x in (13.8, 17.6) for z in (24.8, 28.4)], (0, 1, 0), r=0.4, h=0.3)
        # traversing shaft along the top of the left arm to the roller
        xs = (-39, -60, -82, -104, -126, -146); pt = [(-35.6, 24.4, 43.0)] + [(x, _trail(x)[0] - 0.4, _trail(x)[2] + 1.5) for x in xs[:-1]] + [(-149.0, 6.0, 36.4)]; k.pipe(pt[1:], 0.6, 'steel', 8, steps=3, upto=2); q_ = np.array(pt[1]); k.rod((-36.6, 26.0, 43.4), q_, 0.6, 'steel', n=8, upto=1)
        with k.at(q_, geo.look_frame(np.array([-36.6, 26.0, 43.4]) - q_)): k.box(-1.0, -0.95, -0.95, 1.0, 0.95, 0.95, 'park', 0.3, 0.45, axis='x', upto=1)          # universal joint
        k.rod((-36.8, 26.0, 43.4), (-37.6, 25.75, 43.2), 1.5, 'alu', n=12, bev=0.2, upto=1)
        k.box(-153.5, 3.6, 33.0, -146.6, 7.4, 38.2, 'alu', 0.5, 0.9, axis='x', upto=1)
        for x in (-52, -90, -120):
            y, _, z = _trail(x); y -= 0.4; k.box(x - 1.1, y - 1.5, z - 0.4, x + 1.1, y + 1.5, z + 2.3, 'alu', 0.4, 0.7, axis='x', upto=1)
        with k.use(hand=0.35, mud=0.0): handwheel(k, (-20, 32.4, 48.0), 7.0); handwheel(k, (-34, 34.0, 44.0), 6.4); k.rod((-20, 28, 48), (-20, 33, 48), 1.1, 'steel', n=10, upto=2); k.rod((-34, 29.6, 44), (-34, 34.4, 44), 1.1, 'steel', n=10, upto=2)
        # gunner's seat on its post
        k.pipe([(-55, 24.0, 33), (-58, 28, 31.8), (-60, 32.4, 33), (-60, 33, 39.5)], 1.3, 'park', 9, steps=3, upto=2); k.rod((-55, 24.4, 33), (-56.0, 26.4, 32.4), 2.1, 'alu', n=12, bev=0.3, upto=1); k.turn([(37.6, 1.6), (38.2, 3.4), (39.3, 3.8)], 'park', 14, axis='z', c=(-60, 33, 0), upto=1)
        with k.use(mud=0.0, hand=0.3): k.ext(G.rounded(G.rect(-70, 24, -50, 42), 4.5, 2), 39.2, 40.4, 'od', 'z', 0.25, upto=2); k.ext(G.rounded(G.rect(-69, 25, -51, 41), 4.2, 3), 40.2, 43.0, 'canvas', 'z', 1.0)
        # travel lock across the arms, tool roll, plate
        k.box(-110, -15.0, 35.0, -106, 15.0, 37.6, 'alu', 0.4, axis='y', upto=2); [k.ext(G.rounded([(-109.4, 37.4), (-106.6, 37.4), (-106.6, 41.0), (-109.4, 41.0)], 1.0, 1), s * 6.2, s * 7.6, 'alu', 'y', 0.2, upto=1) for s in S]; k.rod((-108, -8.4, 39.6), (-108, 8.4, 39.6), 0.8, 'steel', n=8, upto=1)
        k.pipe([(-98, -13, 39.6), (-98, 13, 39.6)], 2.6, 'canvas', 12, steps=1, upto=2); [k.torus(2.7, 0.35, 'canvas', 'y', (-98, y, 39.6), n=10, m=3, upto=0) for y in (-8, 0, 8)]; k.rod((-98.0, -16.0, 37.0), (-98, 16.0, 37.0), 1.4, 'alu', n=9, upto=1)
        with k.at((-108, -17.9, 35.0), R('z', -164)): k.box(-4.5, -0.1, -1.7, 4.5, 0.4, 1.7, 'plate', 0, 0, axis='y', upto=1)
        # two banded aiming posts on top of the right arm, following it, in two strapped brackets
        for o_, dz in ((-1.2, 0.0), (1.2, 0.0)):
            q0, q1 = [np.array([x, -(_trail(x)[0] + o_), _trail(x)[2] + 1.7 + dz]) for x in (-55, -99)]; L = np.linalg.norm(q1 - q0)
            with k.at(q0, geo.look_frame(q1 - q0)), k.inst('post'), k.use(wear=1.6, dust=1.6):
                n_ = 7; w_ = (L - 3.0) / n_
                for i in range(n_): k.turn([(i * w_, 0.0 if i == 0 else 0.8), (i * w_, 0.8), ((i + 1) * w_, 0.8)], 'red' if i % 2 == 0 else 'white', 9, upto=2)
                k.turn([(n_ * w_, 0.8), (n_ * w_ + 0.5, 0.75), (L, 0.12), (L, 0)], 'steel', 10, upto=1)
        for x in (-62, -90):
            y, _, z = _trail(x); k.box(x - 1.0, -y - 2.9, z - 0.4, x + 1.0, -y + 2.9, z + 0.95, 'alu', 0.25, axis='y', upto=1); k.ext(G.rounded([(-y - 2.4, z + 0.6), (-y + 2.4, z + 0.6), (-y + 2.4, z + 2.9), (-y - 2.4, z + 2.9)], [0.1, 0.1, 1.0, 1.0], 1), x - 0.7, x + 0.7, 'canvas', 'x', 0.15, upto=1)


def howitzer_gun(k):
    """M137 tube, breech ring with the vertical sliding block, recoil mechanism and cradle under the tube, trunnions, elevating nuts,
    panoramic telescope left, elbow telescope right. The old model's muzzle brake is gone: the M102 has none; the muzzle stays at x 152.
    Everything stays inside |y| 18.1 (and the breech inside 12.7), so it passes between the trail arms and into the platform's well"""
    S = (-1, 1)
    with k.use(heat=0.35, wear=0.8, rust=0.35):
        k.turn([(-34.2, 8.7), (-33.4, 8.7), (-31, 7.7), (-30.4, 7.4), (-29, 6.5), (-8, 6.2), (-6, 5.75), (40, 5.45), (42, 5.2), (120, 4.05), (143, 3.90), (144.5, 4.20), (151.2, 4.20), (152, 3.80), (152, 3.12)], 'od', 40); k.turn([(152, 3.13), (151.8, 3.06), (134, 3.04)], 'park', 40)
        with k.use(oil=0.8): k.turn([(134, 3.05), (133.9, 0)], 'void', 20, upto=2)
        for i in range(14):          # rifling lands inside the muzzle
            with k.at((0, 0, 0), R('x', 360.0 / 14 * i)), k.inst('land'): k.ext(G.rect(2.95, -0.2, 3.12, 0.2), 136, 151.7, 'park', 'x', 0, 0, caps=(0, 1), upto=0)
        k.turn([(-8.4, 6.1), (-8.4, 7.1), (-5.6, 7.1), (-5.2, 5.7)], 'od', 26, upto=2)
    with k.use(oil=0.5, wear=1.0, rust=0.25, cast=0.25):
        # breech ring and its jaws, painted; block, slide rails, operating shaft and lever in bare or phosphated steel
        k.ext(G.rounded([(-8.6, -9.6), (8.6, -9.6), (9.2, -5), (9.2, 5.6), (6.2, 9.4), (-6.2, 9.4), (-9.2, 5.6), (-9.2, -5)], 1.4, 2), -43.5, -34.0, 'od', 'x', 0.6)
        for s in S:
            k.ext(G.rounded([(s * 5.0, -9.6), (s * 8.6, -9.6), (s * 9.2, -5), (s * 9.2, 5.6), (s * 6.2, 9.4), (s * 5.0, 9.4)], 0.5, 1), -52, -43.2, 'od', 'x', 0.5)
            k.box(-51.7, s * 4.65, -9.2, -43.4, s * 5.2, 6.2, 'steel', 0.12, axis='z', upto=2)          # guide rail in the jaw
        k.ext(G.rounded(G.rect(-41.6, -2.4, -36.6, 2.4), 0.4, 1), 9.3, 9.75, 'steel', 'z', 0.12, upto=1)          # quadrant seat on top of the ring
        for x in (-40.6, -37.6): k.bolt((x, 4.2, 9.35), (0, 0, 1), 0.45, 0.35, 'steel', 'hex'); k.bolt((x, -4.2, 9.35), (0, 0, 1), 0.45, 0.35, 'steel', 'hex')
    with k.use(oil=0.6, wear=1.2, rust=0.25):
        k.box(-50.6, -4.3, -11.8, -43.4, 4.3, 6.2, 'steel', 0.45, 0.8, axis='z'); k.ext(G.rounded(G.rect(-3.9, 6.5, 3.9, 9.1), 0.5, 1), -51.0, -43.3, 'park', 'x', 0.3, upto=3)
        k.box(-51.8, -1.7, -2.6, -50.4, 1.7, 1.4, 'park', 0.25, 0.6, axis='x', upto=2); k.turn([(-52.0, 0), (-52.0, 0.55), (-51.7, 0.8), (-51.6, 1.1)], 'steel', 14, upto=1, c=(0, 0, 0)); k.bolts([(-51.75, y, -1.7) for y in (-1.0, 1.0)], (-1, 0, 0), r=0.35, h=0.2, kind='dome')          # firing lock housing
        for s in S: k.rod((-51.0, s * 3.0, 3.6), (-50.4, s * 3.0, 3.6), 0.6, 'park', n=10, bev=0.12, upto=0); k.rod((-51.0, s * 3.0, -7.2), (-50.4, s * 3.0, -7.2), 0.6, 'park', n=10, bev=0.12, upto=0)
        k.rod((-46.5, 8.8, -6.0), (-46.5, 12.5, -6.0), 1.75, 'steel', n=14, bev=0.3, upto=2); k.bolt((-46.5, 12.35, -6.0), (0, 1, 0), 0.8, 0.3, 'steel', 'hex')
        # operating lever: from the shaft forward along the ring, its hand grip in line, so it clears the trail arm and the platform
        with k.use(hand=0.6): k.ext(G.rounded([(-48.3, -7.2), (-45.4, -8.0), (-36.4, -3.4), (-35.6, -1.6), (-37.2, -1.0), (-46.2, -4.2), (-48.3, -4.6)], 0.7, 2), 10.7, 12.1, 'park', 'y', 0.35, upto=2); k.rod((-36.8, 11.4, -2.4), (-28.6, 11.4, 1.4), 0.95, 'steel', r1=0.85, n=12, bev=0.2, upto=1); k.turn([(-1.3, 0), (-1.2, 0.6), (-0.6, 1.1), (0.1, 1.25), (0.8, 1.0), (1.2, 0.5), (1.3, 0)], 'black', 12, c=(-27.8, 11.4, 1.75), upto=1)
        k.rod((-40.6, 9.0, 3.2), (-40.6, 11.2, 3.2), 1.1, 'steel', n=10, bev=0.2, upto=1); k.box(-43.0, 9.0, 0.8, -38.4, 10.2, 5.4, 'park', 0.25, 0.6, axis='y', upto=1); k.bolts([(x, 10.15, z) for x in (-42.2, -39.2) for z in (1.6, 4.7)], (0, 1, 0), r=0.3, h=0.25)
        # firing shaft and lanyard hook on the right
        k.box(-49.0, -10.4, -1.6, -44.4, -9.0, 2.0, 'park', 0.25, 0.6, axis='y', upto=1); k.rod((-47.0, -9.6, 0.2), (-47.0, -11.8, 0.2), 0.9, 'steel', n=10, bev=0.2, upto=1); k.pipe([(-47.0, -11.3, 0.2), (-49.2, -11.4, -0.6), (-50.8, -11.4, -2.2), (-50.4, -11.4, -3.2)], 0.35, 'steel', 6, upto=0)
    with k.use(wear=1.1, rust=0.25, cast=0.3):
        # cradle: welded trough with side rails the breech slides on, tube clamps front and rear, recoil cylinders showing at both ends
        k.ext(G.rounded([(-9.6, -13.4), (9.6, -13.4), (10.4, -11), (10.4, -5.4), (8.4, -4.6), (-8.4, -4.6), (-10.4, -5.4), (-10.4, -11)], 0.8, 2), -33, 46, 'od', 'x', 0.7, lo=G.rect(-10.4, -13.4, 10.4, -4.6))
        for s in S:
            with k.use(td=1.5): k.ext(G.rounded(G.rect(-32, -10.6, 44, -6.8), 1.2, 1), s * 10.2, s * 11.0, 'od', 'y', 0.25, upto=1)
            k.box(-38, s * 7.8, -5.4, 40, s * 9.4, -3.6, 'steel', 0.2, axis='x', upto=2)
            for x in np.arange(-28, 44, 9): k.bolt((x, s * 10.95, -8.7), (0, s, 0), 0.5, 0.4, 'steel', 'hex')
        for y, z, r, x1 in ((-4.4, -9.4, 3.3, 62), (4.4, -9.4, 3.3, 62)):
            k.turn([(44, r), (x1 - 3, r), (x1 - 2.6, r + 0.45), (x1 - 0.4, r + 0.45), (x1, r), (x1, 1.4), (x1 + 0.8, 1.4), (x1 + 0.8, 0)], 'od', 20, c=(0, y, z)); k.turn([(-38.5, 0), (-38.5, 1.5), (-37.8, 1.7), (-32, 1.7)], 'steel', 14, c=(0, y, z), upto=1)
        k.box(56.2, -7.4, -11.0, 58.6, 7.4, -7.8, 'od', 0.4, axis='y', upto=1)          # yoke tying the two cylinders
        for x, w in ((36, 3.6), (-20, 4.2)):
            k.turn([(x - w, 5.2), (x - w, 7.5), (x - w + 0.6, 7.9), (x + w - 0.6, 7.9), (x + w, 7.5), (x + w, 5.2)], 'od', 36 if k.lod < 2 else 28); k.box(x - w + 0.5, -8.4, -6.0, x + w - 0.5, 8.4, -1.0, 'od', 0.5, axis='y', upto=2)
            for s in S: k.box(x - w + 0.6, s * 7.4, -1.1, x + w - 0.6, s * 10.2, 1.1, 'od', 0.35, axis='x', upto=1); [k.bolt((x + e * w * 0.5, s * 9.0, 1.05), (0, 0, 1), 0.65, 0.5, 'steel', 'hex', upto=1) for e in S]
        # trunnions on a cross yoke, and the elevating nuts on their pins
        k.ext([(-9, -6.2), (9, -6.2), (6, 3.6), (3.8, 5.2), (-3.8, 5.2), (-6, 3.6)], 9.6, 11.6, 'od', 'y', 0.3, 0.8); k.ext([(-9, -6.2), (9, -6.2), (6, 3.6), (3.8, 5.2), (-3.8, 5.2), (-6, 3.6)], -11.6, -9.6, 'od', 'y', 0.3, 0.8)
        for s in S:
            k.turn([(11.4, 4.6), (13.0, 4.4), (13.2, 3.5), (17.6, 3.5), (18.0, 3.2), (18.0, 0)] if s > 0 else [(-18, 0), (-18, 3.2), (-17.6, 3.5), (-13.2, 3.5), (-13.0, 4.4), (-11.4, 4.6)], 'steel', 24, axis='y')
            k.turn([(10.8, 2.6), (11.8, 2.6), (12.1, 1.7), (12.8, 1.7)] if s > 0 else [(-12.8, 1.7), (-12.1, 1.7), (-11.8, 2.6), (-10.8, 2.6)], 'od', 16, axis='y', c=(14, 0, -8.7), upto=2)
            k.turn([(12.5, 0), (12.5, 2.5), (12.8, 2.8), (15.6, 2.8), (15.9, 2.5), (15.9, 0)] if s > 0 else [(-15.9, 0), (-15.9, 2.5), (-15.6, 2.8), (-12.8, 2.8), (-12.5, 2.5), (-12.5, 0)], 'park', 18, axis='y', c=(14, 0, -8.7), upto=2)
    # panoramic telescope on its mount (left): bracket, cross-level, body, rotating head with azimuth ring, knobs and window, cupped eyepiece
    with k.use(wear=1.2, dust=0.8):
        k.box(-11, 11.4, 1.6, 3.6, 14.4, 6.0, 'park', 0.4, 0.8, axis='x', upto=3); k.ext(G.rounded(G.rect(-11.2, 12.0, 3.4, 18.0), 1.2, 2), 5.4, 7.4, 'park', 'z', 0.3); k.bolts([(x, y, 7.35) for x in (-10.0, 2.2) for y in (13.1, 16.9)], (0, 0, 1), r=0.4, h=0.3)
        k.turn([(7.2, 2.8), (9.6, 2.8), (10.0, 2.5), (12.4, 2.5), (12.8, 1.9), (24.4, 1.75), (24.6, 2.3), (25.8, 2.3)], 'park', 22, axis='z', c=(-4, 15.2, 0))
        k.turn([(25.7, 2.2), (25.7, 2.5), (25.9, 2.7), (27.2, 2.7), (27.4, 2.5), (28.0, 2.0)], 'black', 26, axis='z', c=(-4, 15.2, 0), upto=2)
        for i in range(24): q = np.radians(15 * i); k.box(-4 + 2.72 * np.cos(q) - 0.05, 15.2 + 2.72 * np.sin(q) - 0.05, 26.0, -4 + 2.72 * np.cos(q) + 0.05, 15.2 + 2.72 * np.sin(q) + 0.05, 26.9 if i % 6 == 0 else 26.5, 'white', 0, 0, axis='z', upto=0, share='tick')
        k.ext(G.rounded([(-6.6, 27.6 if k.lod < 3 else 25.2), (-1.2, 27.6 if k.lod < 3 else 25.2), (-0.6, 29.0), (-0.6, 31.2), (-1.6, 32.0), (-6.0, 32.0), (-6.8, 31.0)], 0.5, 2), 13.2, 17.2, 'park', 'y', 0.3, upto=3)
        k.box(-0.8, 13.7, 28.4, -0.15, 16.7, 31.4, 'park', 0.15, 0.5, axis='x', upto=1); k.box(-0.4, 14.1, 28.8, -0.1, 16.3, 31.0, 'glass', 0.0, 0.3, axis='x', upto=1)
        k.rod((-5.4, 15.2, 13.4), (-12.4, 15.2, 15.4), 1.5, 'park', n=16, bev=0.2, upto=2); k.rod((-11.4, 15.2, 15.12), (-12.6, 15.2, 15.46), 1.75, 'park', n=18, bev=0.15, upto=1)
        with k.at((-12.2, 15.2, 15.35), geo.look_frame((7.0, 0, -2.0))): k.turn([(-1.6, 1.25), (-3.0, 1.55), (-3.15, 1.85), (-3.0, 2.1), (-1.6, 1.95), (0.2, 1.7)], 'black', 20, upto=1); k.turn([(-1.6, 0), (-1.6, 1.3)], 'glass', 20, upto=1)
        with k.use(knurl=1):
            k.rod((-4, 16.6, 11.2), (-4, 18.0, 11.2), 1.4, 'park', n=16, bev=0.2, upto=1); k.rod((0.6, 15.4, 7.2), (0.6, 15.4, 9.4), 1.2, 'park', n=14, bev=0.15, upto=0); k.rod((-9, 14.4, 7.2), (-9, 14.4, 9.0), 1.0, 'park', n=14, bev=0.15, upto=0)
            k.rod((-4, 17.0, 29.9), (-4, 18.0, 29.9), 1.05, 'park', n=14, bev=0.15, upto=0); k.rod((-4, 13.4, 29.9), (-4, 11.8, 29.9), 1.05, 'park', n=14, bev=0.15, upto=0)
        k.rod((-9.0, 17.1, 8.0), (1.6, 17.1, 8.0), 0.45, 'glass', n=8, upto=0); [k.box(x - 0.4, 16.5, 7.2, x + 0.4, 17.7, 8.5, 'park', 0.12, axis='z', upto=0) for x in (-9.0, 1.4)]          # level vial in its clips
        # elbow telescope (right), quadrant plate
        k.box(-8, -14.8, 1.2, 4, -11.4, 4.4, 'park', 0.4, axis='x', upto=2); k.ext(G.rounded([(-5, 4), (1, 4), (1, 7), (-5, 7)], 0.5, 1), -15.8, -13.0, 'park', 'y', 0.2, upto=2)
        k.turn([(-13.8, 0), (-13.8, 1.9), (-12.0, 2.0), (-11.6, 1.4), (6.8, 1.4), (7.2, 1.9), (11.2, 1.9), (11.3, 1.7), (11.2, 1.55), (10.4, 1.5)], 'park', 18, c=(0, -14.4, 6.6), upto=2); k.turn([(10.4, 1.52), (10.4, 0)], 'glass', 18, c=(0, -14.4, 6.6), upto=1)
        with k.at((-12.8, -14.4, 6.6), geo.look_frame((0, 3.2, -2.0))): k.turn([(-2.6, 0.75), (-3.7, 1.0), (-3.8, 1.15), (-3.7, 1.3), (-2.4, 1.2), (0, 1.1)], 'black', 16, upto=1); k.turn([(-2.6, 0), (-2.6, 0.8)], 'glass', 16, upto=1)
        with k.at((21.5, 11.0, -8.7)): k.box(-3.6, 0, -1.4, 3.6, 0.12, 1.4, 'plate', 0, 0, axis='y', upto=1)
        k.turn([(-11.4, 0.65), (-11.7, 0.65), (-11.7, 0.95), (-11.5, 1.1), (-10.9, 1.1)], 'steel', 14, axis='y', c=(30.5, 0, -8.7), upto=1); k.turn([(-11.45, 0), (-11.45, 0.7)], 'glass', 14, axis='y', c=(30.5, 0, -8.7), upto=0)          # oil level sight glass


# ---------------------------------------------------------------- 122 mm launcher
TRI = [np.radians(a) for a in (90, 210, 330)]


def gear_outline(n, r0, r1, ph=0.0, a0=None, a1=None, w0=0.62, w1=0.34):
    """tooth outline (x, z) round the origin: n teeth a full turn, root radius r0, tip r1; with a0, a1 (degrees) only the teeth that fit between"""
    st = 360.0 / n; ii = range(n) if a0 is None else range(int(np.ceil((a0 - ph) / st + 0.5)), int(np.floor((a1 - ph) / st - 0.5)) + 1); p = []
    for i in ii:
        for f, r in ((-w0 / 2, r0), (-w1 / 2, r1), (w1 / 2, r1), (w0 / 2, r0)): q = np.radians(ph + (i + f) * st); p.append((r * np.cos(q), r * np.sin(q)))
    return p


def pinion(k, x, z):
    """the pinion of the elevating gear: a tooth points half way between two of the quadrant's at 20 degrees"""
    k.ext([(x + a, z + b) for a, b in gear_outline(14, 0.82, 1.24, 55.0)], -7.5, -6.5, 'steel', 'y', 0.0, upto=1, lo=[(x + 1.1 * np.cos(q), z + 1.1 * np.sin(q)) for q in np.arange(5) * 2 * np.pi / 5])


def rib(k, x0, x1, a0, a1, r, h, w, mat, n=10, upto=1):
    """a flat rib on the inside of a tube, winding from angle a0 to a1 (degrees from +y towards +z)"""
    n = max(2, n >> k.lod); t = np.linspace(0, 1, n + 1); x = x0 + (x1 - x0) * t; q = np.radians(a0 + (a1 - a0) * t); pc = G.Piece(); L = np.hypot(x1 - x0, r * np.radians(a1 - a0)); c = pc.chart(w + 2 * h, L, mat)
    da = w / 2 / r; row = [(-da * 1.15, r + 0.06), (-da, r - h), (da, r - h), (da * 1.15, r + 0.06)]; u = np.array([0, h, h + w, 2 * h + w]) / (2 * h + w)
    V = np.stack([np.column_stack([x, rr * np.cos(q + d), rr * np.sin(q + d)]) for d, rr in row], 1).reshape(-1, 3); T = np.column_stack([np.tile(u, n + 1), np.repeat(t, 4)])
    i = (np.arange(n)[:, None] * 4 + np.arange(3)).ravel(); F = np.vstack([np.column_stack([i, i + 1, i + 5]), np.column_stack([i, i + 5, i + 4])])
    nn = np.cross(V[F[2, 1]] - V[F[2, 0]], V[F[2, 2]] - V[F[2, 0]]); m = V[F[2]].mean(0)
    if nn[1:] @ m[1:] > 0: F = F[:, ::-1]          # faces look at the bore axis
    pc.put(V, T, F, c, 40.0); k.emit(pc, upto)


def rocket_tripod(k):
    """folding tripod of the single-tube launcher. The post stands 9 u ahead of the trunnion, so the tube swings down behind it: base plate, cheeks
    leaning back to the trunnion, three telescoping legs with stays, elevating gearbox (handwheel, pinion under the rail's gear quadrant),
    elevation scale on the left cheek, firing lead from the right trunnion to the cable reel, firing box on the ground"""
    S = (-1, 1); px = 9.0; tz = 46.0
    with k.use(wear=1.2, rust=0.55):
        k.turn([(20.0, 0), (20.0, 2.2), (20.6, 2.9), (24.6, 2.9), (25.2, 2.2), (30.6, 2.2), (31.0, 4.6), (31.8, 5.4), (34.7, 5.4), (34.9, 4.6), (35.5, 4.6), (35.5, 0)], 'sov', 24, axis='z', c=(px, 0, 0))
        for i in range(8): a = i * np.pi / 4 + 0.2; k.bolt((px + 5.36 * np.cos(a), 5.36 * np.sin(a), 32.3), (np.cos(a), np.sin(a), 0), 0.45, 0.35, 'steel', 'hex')
        k.box(0.0, -9.3, 34.0, 16.0, 9.3, 36.0, 'sov', 0.3, 0.6, axis='z', upto=3)
        hd = [(4.0 * np.cos(q), tz + 4.0 * np.sin(q)) for q in np.radians(np.linspace(38, 214, 16))]
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('cheek'):
                k.ext(G.rounded([(0.4, 33.6), (15.8, 33.6), (15.8, 36.6), (11.6, 40.0)] + hd, [0.3] * 4 + [0.0] * len(hd), 1), 8.0, 9.5, 'sov', 'y', 0.22, lo=[(0.4, 33.6), (15.8, 33.6), (15.8, 36.6), (3.0, 48.6), (0, 50.0), (-3.0, 48.6), (-4.0, 46.0), (-3.0, 43.4)], upto=3)
                k.turn([(9.4, 3.1), (9.75, 3.1), (10.0, 2.85), (10.0, 1.62), (9.62, 1.58), (9.62, 0)], 'sov', 20, axis='y', c=(0, 0, tz), upto=2)
                k.ext([(4.4, 37.6), (12.6, 37.6), (12.6, 38.2), (4.6, 43.6), (3.9, 43.2)], 9.4, 9.72, 'sov', 'y', 0.1, 0.3, upto=1)          # pressed stiffening pad
                for x, z in ((3.0, 35.0), (8.0, 35.0), (13.0, 35.0)): k.bolt((x, 9.45, z), (0, 1, 0), 0.55, 0.42, 'steel', 'hex')
        k.rod((px, -10.4, 32.6), (px, -4.8, 32.6), 0.62, 'steel', n=8, bev=0.1, upto=1); k.rod((px - 2.2, -10.2, 33.0), (px + 1.8, -10.2, 32.3), 0.45, 'park', n=8, bev=0.15, upto=1)          # clamp lever of the head
        with k.at((16.0, 3.0, 35.0)), k.use(td=2.2):
            k.box(-0.1, -2.6, -0.72, 0.14, 2.6, 0.72, 'plate', 0.03, 0.03, axis='x', upto=0)
            for y in (-2.38, 2.38): k.bolt((0.12, y, 0), (1, 0, 0), 0.14, 0.08, 'steel', 'rivet')
    for a in TRI:
        ft = np.array([np.cos(a) * 64, np.sin(a) * 64, 0.0]); u = ft - (px, 0, 0); u /= np.linalg.norm(u); c = np.array([px + u[0] * 7.4, u[1] * 7.4, 33.0])
        with k.inst('leg'):
            knuckle(k, c, u, 2.0, 'sov', 2.0); leg(k, c, ft, 1.9, 1.4, 'sov', 0.58, 4.6, mud=11.0); m = c + (ft - c) * 0.45; k.rod((px + u[0] * 2.4, u[1] * 2.4, 22.6), m, 0.85, 'sov', n=8, caps=False, upto=2)
            with k.at(m, geo.look_frame(ft - c)): k.turn([(-1.5, 1.86), (-1.5, 2.3), (-1.2, 2.4), (1.2, 2.4), (1.5, 2.3), (1.5, 1.86)], 'sov', 14, upto=1)
            for w in (-1, 1): k.bolt(np.array([px, 0, 24.0]) + u * 2.85 + np.array([-u[1], u[0], 0]) * w * 0.9, u, 0.3, 0.25, 'steel', 'hex')
    # -- right side: the elevating gear. Its pinion runs under the quadrant on the rail (rocket_rail) inside a half round guard
    gx, gz = -5.4, 38.3
    with k.use(wear=1.3, rust=0.45):
        k.ext([(4.5, 34.6), (8.5, 38.6), (2.0, 44.4), (-3.0, 43.6), (-7.6, 40.6), (-8.0, 37.0), (-6.4, 35.4)], -9.35, -8.05, 'sov', 'y', 0.18, 0.6, upto=2)
        k.ext([(gx + r * np.cos(t), gz + r * np.sin(t)) for r, a, b in ((1.95, 130, 340), (1.70, 340, 130)) for t in np.radians(np.linspace(a, b, 14))], -8.15, -6.25, 'sov', 'y', 0.0, upto=1)
        pinion(k, gx, gz)
        k.rod((gx, -9.6, gz), (gx, -6.2, gz), 0.55, 'steel', n=9, bev=0.08, upto=1)
        k.box(-9.0, -15.6, 35.0, -1.0, -9.2, 42.0, 'sov', 0.45, 0.9, axis='y', upto=3); k.box(-9.35, -14.3, 34.65, -0.65, -13.7, 42.35, 'sov', 0.15, 1.0, axis='y', upto=1)
        for x in (-8.3, -1.7):
            for z in (35.7, 41.3): k.bolt((x, -15.55, z), (0, -1, 0), 0.42, 0.3, 'steel', 'hex')
        k.turn([(-16.3, 0), (-16.3, 1.3), (-16.1, 1.5), (-15.5, 1.7)], 'sov', 14, axis='y', c=(gx, 0, gz), upto=1)
        with k.use(hand=0.4): handwheel(k, (gx, -18.4, gz), 5.2, side=-1); k.rod((gx, -19.4, gz), (gx, -15.4, gz), 0.8, 'steel', n=9, bev=0.12, upto=3)
        k.bolt((-3.0, -12.0, 41.9), (0, 0, 1), 0.5, 0.4, 'steel', 'screw')          # oil filler
    # -- left side: elevation scale, read against the pointer on the rail's trunnion pin
    q = np.radians(np.linspace(182, 252, 11 if k.lod == 0 else 5)); sc = [(7.0 * np.cos(t), tz + 7.0 * np.sin(t)) for t in q] + [(3.2 * np.cos(t), tz + 3.2 * np.sin(t)) for t in q[::-1]]
    with k.use(cx=0.0, cz=tz, td=2.0): k.ext(sc, 9.45, 9.70, 'scale', 'y', 0.05, upto=2)
    # -- firing lead: plug on the end of the right trunnion pin (it turns about the pin), down the cheek, along the rear leg to the reel
    with k.use(rust=0.2):
        k.turn([(-12.0, 0), (-12.0, 0.85), (-11.8, 1.0), (-10.65, 1.0), (-10.5, 0.85), (-10.5, 0.4)], 'black', 12, axis='y', c=(0, 0, tz), upto=1)
        a = np.radians(210); ft = np.array([np.cos(a) * 64, np.sin(a) * 64, 0.0]); u = ft - (px, 0, 0); u /= np.linalg.norm(u); c = np.array([px + u[0] * 7.4, u[1] * 7.4, 33.0]); L = ft - c; LF = geo.look_frame(L.copy()); sd = np.array([-L[1], L[0], 0]) / np.hypot(L[0], L[1]); sd = sd if sd[1] < 0 else -sd; ld = L / np.linalg.norm(L)
        P = lambda t, o=2.15: c + L * t + sd * o
        k.pipe([(0, -11.3, 45.4), (0.2, -11.4, 44.0), (1.8, -11.0, 41.6), (4.3, -10.15, 38.6), (5.3, -9.95, 36.4), (5.0, -10.0, 34.2), (3.0, -9.9, 32.3), P(0.09, 2.45), P(0.16), P(0.225), P(0.29)], 0.3, 'black', 7, steps=4, upto=1)
        k.pipe([P(0.285), P(0.325), P(0.365, 3.0), (-18.1, -18.7, 18.8), (-18.8, -19.8, 15.6), (-19.6, -20.1, 12.0), (-20.0, -20.1, 10.3), (-20.0, -19.8, 9.6), (-20, -19.2, 9.5)], 0.3, 'black', 7, steps=4, upto=1)
        k.box(3.7, -10.48, 37.7, 5.5, -9.4, 38.5, 'steel', 0.1, 0.2, axis='x', upto=0)
        for t in (0.16, 0.29):
            with k.at(c + L * t, LF): k.turn([(-0.5, 1.86), (-0.5, 2.02), (0.5, 2.02), (0.5, 1.86)], 'park', 14, upto=0)
            k.rod(P(t, 2.12) - ld * 0.5, P(t, 2.12) + ld * 0.5, 0.42, 'park', n=8, bev=0.05, upto=0)
    # -- cable reel under the rear leg, the lead paid out to the firing box behind the launcher
    with k.use(wear=1.3, rust=0.45, mud=5.0), k.at((-20, -14.6, 9.5)):
        for y in (-3.2, 3.2): k.turn([(y - 0.25, 0), (y - 0.25, 6.8), (y - 0.1, 7.0), (y + 0.1, 7.0), (y + 0.25, 6.8), (y + 0.25, 0)], 'sov', 36, axis='y', upto=3)
        for y in (-1, 1):
            for i in range(5):          # flanged lightening holes, clear of the hanger and the lead
                b = np.radians(54 + 72 * i); hc = (4.6 * np.cos(b), 0, 4.6 * np.sin(b))
                with (k.mirror() if y < 0 else k.at()), k.inst('hole'): k.turn([(3.35, 1.0), (3.52, 1.0), (3.58, 0.93), (3.58, 0.78), (3.44, 0.74)], 'sov', 14, axis='y', c=hc, upto=0); k.turn([(3.40, 0.80), (3.50, 0.80), (3.50, 0)], 'void', 12, axis='y', c=hc, upto=1)
        k.turn([(-3.0, 5.2), (3.0, 5.2)], 'black', 18, axis='y', upto=3); k.rod((0, -4.9, 0), (0, 4.6, 0), 0.9, 'steel', n=9, bev=0.2, upto=1)
        k.pipe([(0, 4.3, 0), (3.4, 4.7, 1.5)], 0.5, 'steel', 6, steps=1, upto=1); k.rod((3.4, 4.5, 1.5), (3.4, 7.0, 1.5), 0.6, 'black', n=9, bev=0.15, upto=0)
        for i in range(7): k.torus(5.25, 0.42, 'black', 'y', (0, -2.5 + i * 0.83, 0), n=20, m=5, upto=0, share='coil')
        t0 = 0.375; hp = c + L * t0 - (-20, -14.6, 9.5)
        for y in (-1, 1): k.pipe([(0, y * 3.95, -0.6), (0.1, y * 3.95, 3.4), (0.2, y * 3.95, 6.8), hp * 0.30 + np.array([0.15, y * 3.6, 7.9]) * 0.7 + np.array([0, 0, 0.2]), hp + np.array([0, y * 1.9, -0.6])], 0.5, 'sov', 8, steps=3, upto=3)
        with k.at(hp, LF): k.turn([(-1.0, 1.86), (-1.0, 2.2), (-0.8, 2.3), (0.8, 2.3), (1.0, 2.2), (1.0, 1.86)], 'sov', 14, upto=1)
        k.pipe([(-0.6, 0.4, -5.5), (-4.6, 0.8, -7.6), (-8.0, 2.4, -9.05), (-14.0, 6.6, -9.15), (-19.5, 8.6, -9.1), (-22.4, 7.6, -8.7), (-23.6, 7.4, -8.3)], 0.3, 'black', 6, steps=4, upto=1)
    with k.use(wear=1.0, rust=0.3, mud=1.0), k.at((-46.8, -6.4, 0.0), R('z', 20)):          # firing box: crank generator with its key, covered button, strap
        k.box(-3.0, -1.8, 0.0, 3.0, 1.8, 2.3, 'sov', 0.18, 0.4, axis='z', upto=2); k.box(-3.06, -1.86, 1.62, 3.06, 1.86, 1.84, 'park', 0.05, 0.4, axis='z', upto=1)
        k.rod((2.8, 0, 1.1), (4.0, 0, 1.1), 0.55, 'black', n=10, bev=0.12, upto=1); k.turn([(2.25, 0.75), (2.42, 0.75), (2.5, 0.68), (2.5, 0)], 'park', 12, axis='z', c=(-1.5, 0.5, 0), upto=0)
        k.rod((-1.5, 0.5, 2.4), (-1.5, 0.5, 2.9), 0.35, 'steel', n=8, upto=0); k.rod((-2.3, 0.1, 2.95), (0.0, 1.25, 2.95), 0.3, 'steel', n=8, bev=0.08, upto=0); k.rod((-0.15, 1.18, 2.9), (-0.15, 1.18, 4.0), 0.32, 'black', n=8, bev=0.1, upto=0)
        k.turn([(2.2, 0.72), (2.6, 0.72), (2.8, 0.55), (2.8, 0)], 'red', 12, axis='z', c=(1.4, 0.5, 0), upto=0)
        with k.at((1.0, -1.05, 2.32)), k.use(td=2.0): k.box(-1.4, -0.4, -0.05, 1.4, 0.4, 0.05, 'plate', 0.02, 0.02, axis='z', upto=0)
        k.pipe([(-2.6, 1.70, 1.2), (-2.7, 1.98, 1.25), (-3.3, 2.7, 0.7), (-3.4, 3.7, 0.16), (-2.0, 4.7, 0.12), (0.3, 4.6, 0.13), (2.3, 3.7, 0.14), (2.9, 2.6, 0.7), (2.6, 1.98, 1.25), (2.6, 1.70, 1.2)], 0, 'canvas', steps=4, sec=[(-0.45, -0.07), (0.45, -0.07), (0.45, 0.07), (-0.45, 0.07)], upto=1)


def rocket_rail(k):
    """122 mm launch tube, open on top so the loaded round shows: the script lays it on the bore axis with its centre 20 u ahead of the trunnion.
    Muzzle collar and blast flare, hoops, one-way guide rib, box cradle with the trunnions, gear quadrant on the right (over the pinion of
    rocket_tripod), latch with the firing contact behind the round's nozzle, contact box, periscope sight"""
    ri, ro = 2.60, 3.00; S = (-1, 1); A0, A1, PH = 174.375, 365.62, 5.625; J = 27.0          # part and full rings share one 32-step grid; tube, lips and rib are cut in two under the hoop at J
    ring = lambda x, w, r=3.9, mat='sov', up=None: k.turn([(x - w, ri + 0.25), (x - w, r - 0.22), (x - w + 0.22, r), (x + w - 0.22, r), (x + w, r - 0.22), (x + w, ri + 0.25), (x - w, ri + 0.25)], mat, 32, ph=PH, upto=up)
    with k.use(wear=1.1, rust=0.55, heat=0.3, oil=0.2):
        for i, (a, b) in enumerate(((-34.0, J), (J, 94.0))):
            k.turn([(a, ri), (a, ro), (b, ro), (b, ri)], 'sov', 32, a0=A0, a1=A1, upto=3); k.turn([(b, ri), (a, ri)], 'sov', 32, a0=A0, a1=A1, upto=3)
            for s in S: k.pipe([(a, s * 2.91, 0.30), (b, s * 2.91, 0.30)], 0, 'sov', steps=1, sec=G.rounded(G.rect(-0.39, -0.36, 0.39, 0.36), 0.13, 1), upto=2)          # 0.08 proud of the bore: no shared plane
            q = lambda x: 232.0 + 90.0 * (x + 30.0) / 124.0
            with k.use(wear=0.0, rust=0.2): rib(k, max(a, -30.0), b - 0.02, q(max(a, -30.0)), q(b), ri, 0.13, 0.36, 'sov')
        for x, w in ((-22.5, 1.5), (0, 2.8), (J, 1.6), (60.0, 1.5)): ring(x, w, up=3)
        for x in (-22.5, J, 60.0):          # clamp lugs with their bolts
            for s in S:
                with k.inst('lug'): k.box(x - 1.0, s * 3.5, -0.95, x + 1.0, s * 4.75, -0.12, 'sov', 0.1, 0.2, axis='x', upto=1); k.box(x - 1.0, s * 3.5, 0.12, x + 1.0, s * 4.75, 0.95, 'sov', 0.1, 0.2, axis='x', upto=1); k.rod((x, s * 4.3, -1.35), (x, s * 4.3, 1.3), 0.26, 'steel', n=6, bev=0.05, upto=0); k.bolt((x, s * 4.3, 0.92), (0, 0, 1), 0.42, 0.3, 'steel', 'hex')
        k.turn([(93.0, ri + 0.12), (93.0, 3.35), (93.4, 3.62), (95.4, 3.62), (95.7, 3.42), (98.6, 3.42), (99.5, 3.30), (100, 3.08), (100, ri + 0.12), (93.0, ri + 0.12)], 'park', 32, ph=PH)
        # blast flare: a short bell of plate on the rear end
        k.turn([(-36, 3.55), (-36, 3.80), (-35.6, 3.92), (-34.6, 3.87), (-32.0, 3.60), (-31.6, 3.50), (-31.4, 3.30), (-31.4, ri + 0.2), (-34.12, ri + 0.2), (-34.12, 3.14), (-36, 3.55)], 'park', 32, ph=PH)
        # cradle: a box channel under the tube with saddles, trunnion plates, arms and pins
        k.ext([(-3.2, -1.0), (-3.2, -4.2), (3.2, -4.2), (3.2, -1.0), (2.8, -1.0), (2.8, -3.8), (-2.8, -3.8), (-2.8, -1.0)], -24.3, 30.0, 'sov', 'x', 0.1, lo=[(-3.2, -1.0), (-3.2, -4.2), (3.2, -4.2), (3.2, -1.0)], upto=3)
        for a, b in ((-23.8, -23.0), (29.0, 29.8)): k.ext([(-2.85, -3.85), (2.85, -3.85), (2.85, -1.05)] + [(2.85 * np.cos(q), 2.85 * np.sin(q)) for q in np.radians((-22, -45, -67, -90, -113, -135, -158))] + [(-2.85, -1.05)], a, b, 'sov', 'x', 0.0, upto=1)
        for s in S:
            k.ext(G.rounded([(-5.6, -3.7), (5.6, -3.7), (3.5, 2.7), (-3.5, 2.7)], 0.8, 2), s * 3.05, s * 4.3, 'sov', 'y', 0.18, upto=3)
            for x, z in ((-4.0, -2.8), (4.0, -2.8), (-2.95, 1.8), (2.95, 1.8)): k.bolt((x, s * 4.26, z), (0, s, 0), 0.42, 0.32, 'steel', 'hex')
            pr = [(4.2, 0), (4.2, 2.45), (4.7, 2.45), (5.2, 1.8), (7.55, 1.8), (7.55, 2.35), (7.96, 2.35), (7.96, 1.5), (9.85, 1.5), (10.0, 1.35), (10.0, 0)]
            with k.use(oil=0.6): k.turn(pr if s > 0 else [(-a, b) for a, b in pr[::-1]], 'park', 18, axis='y', upto=3)
        # gear quadrant on the right arm: 80 teeth a turn on the pitch radius 8, over the tripod's pinion at (-5.4, -7.7)
        g = gear_outline(80, 7.83, 8.25, 0.0, 163, 233); lo_ = [(8.05 * np.cos(t), 8.05 * np.sin(t)) for t in np.radians((165, 182, 199, 215, 231))]; b_ = [(6.3 * np.cos(t), 6.3 * np.sin(t)) for t in np.radians(np.linspace(231, 165, 9))]
        k.ext(g + b_, -7.4, -6.6, 'park', 'y', 0.0, lo=lo_ + b_[::2], upto=2)
        for t in (169, 198, 227):
            with k.at((0, -7.0, 0), R('y', -t)): k.box(1.6, -0.27, -0.62, 6.5, 0.27, 0.62, 'park', 0.08, 0.1, axis='x', upto=2)
        k.turn([(-7.5, 1.7), (-7.5, 2.5), (-7.35, 2.65), (-6.65, 2.65), (-6.5, 2.5), (-6.5, 1.7)], 'park', 18, axis='y', upto=1)
        # pointer of the elevation scale on the left pin
        k.ext([(-6.7, 0.0), (-5.0, 0.32), (-1.2, 1.15), (0.4, 1.3), (1.3, 0.4), (1.3, -0.4), (0.4, -1.3), (-1.2, -1.15), (-5.0, -0.32)], 10.02, 10.24, 'steel', 'y', 0.04, upto=1); k.bolt((0, 10.2, 0), (0, 1, 0), 0.75, 0.4, 'steel', 'hex')
        k.turn([(-10.55, 0), (-10.55, 0.55), (-10.4, 0.7), (-9.9, 0.7)], 'black', 12, axis='y', upto=1)          # socket of the firing lead
    with k.use(wear=1.2, rust=0.4):
        # retaining latch: pivot block on the right wall, spring arm, hook behind the nozzle rim (x -18), contact stud on the nozzle plate
        k.box(-20.6, -4.6, -1.0, -17.0, -2.85, 1.0, 'park', 0.15, 0.3, axis='x', upto=1)
        k.rod((-18.8, -3.75, -1.3), (-18.8, -3.75, 2.2), 0.36, 'steel', n=8, bev=0.08, upto=1); k.box(-19.5, -4.35, 1.0, -18.1, -3.15, 1.5, 'steel', 0.08, 0.2, axis='x', upto=1)
        k.ext([(-4.25, 1.08), (-4.25, 1.55), (-3.0, 1.75), (-1.75, 1.0), (-1.35, 0.35), (-1.6, 0.1), (-2.2, 0.55), (-2.9, 1.05)], -18.72, -18.14, 'steel', 'x', 0.07, upto=1)
        k.rod((-18.2, -1.62, 0.42), (-17.32, -1.62, 0.42), 0.17, 'copper', n=7, bev=0.04, upto=0)
        [k.torus(0.52, 0.10, 'steel', 'z', (-18.8, -3.75, 1.62 + 0.19 * i), n=10, m=5, upto=0, share='spring') for i in range(3)]; k.turn([(2.1, 0), (2.1, 0.62), (2.3, 0.62), (2.38, 0.5), (2.38, 0)], 'steel', 10, axis='z', c=(-18.8, -3.75, 0), upto=0)
        # contact box strapped to the wall, its lead into the hollow right trunnion
        k.box(-15.4, -5.35, -1.35, -8.6, -2.95, 1.35, 'sov', 0.25, 0.45, axis='x', upto=3); k.box(-15.52, -5.0, 0.62, -8.48, -2.98, 0.84, 'park', 0.05, 0.3, axis='x', upto=0)
        for x in (-14.2, -9.8):
            k.turn([(x - 0.4, 2.98), (x - 0.4, 3.14), (x + 0.4, 3.14), (x + 0.4, 2.98)], 'park', 32, a0=A0, a1=A1, upto=0); k.pipe([(x, -2.95, 1.42), (x, -5.42, 1.42), (x, -5.42, -1.42), (x, -2.95, -1.42)], 0, 'park', steps=1, sec=[(-0.07, -0.4), (0.07, -0.4), (0.07, 0.4), (-0.07, 0.4)], up=(1, 0, 0.001), upto=0)
        k.turn([(-6.0, 0), (-6.0, 0.62), (-5.85, 0.72), (-5.3, 0.72)], 'black', 12, axis='y', c=(-12.0, 0, 0.0), upto=0)
        k.pipe([(-18.5, -4.1, -0.6), (-17.6, -4.9, -1.5), (-16.4, -4.9, -1.4), (-15.3, -4.4, -0.7)], 0.2, 'black', 6, steps=3, upto=0)
        k.rod((-8.8, -4.2, 0.0), (-7.7, -4.2, 0.0), 0.42, 'black', n=9, bev=0.08, upto=0); k.pipe([(-7.9, -4.2, 0.0), (-6.4, -4.4, 0.1), (-4.6, -5.0, 1.4), (-2.6, -5.55, 1.7), (-1.0, -5.6, 1.35)], 0.24, 'black', 7, steps=4, upto=1); k.turn([(1.0, 0.75), (1.75, 0.75), (1.9, 0.6), (1.9, 0.2)], 'black', 10, axis='z', c=(-1.0, -5.6, 0), upto=0)
        # data plate on a pad welded to the cradle's left wall
        k.box(7.4, 3.1, -3.72, 14.6, 3.3, -1.78, 'sov', 0.06, 0.2, axis='x', upto=1)
        with k.use(td=2.4): k.box(7.7, 3.25, -3.55, 14.3, 3.38, -1.95, 'plate', 0.03, 0.05, axis='y', upto=0)
        for x in (7.95, 14.05):
            for z in (-3.38, -2.12): k.bolt((x, 3.36, z), (0, 1, 0), 0.13, 0.08, 'steel', 'rivet')
    launcher_sight(k)


def launcher_sight(k):
    """panoramic periscope sight on the right of the tube: dovetail clamp with its wing screw, body with deflection drum, periscope tube with a
    hooded window, rubber eyepiece turned back to the gunner, level vial"""
    y0 = -6.9
    with k.use(wear=1.1, rust=0.2, oil=0.2):
        for x in (18.3, 21.7): k.turn([(x - 0.55, 2.98), (x - 0.55, 3.2), (x + 0.55, 3.2), (x + 0.55, 2.98)], 'park', 32, a0=174.375, a1=365.62, upto=1)
        k.box(17.4, -4.1, -1.25, 22.6, -2.95, 1.25, 'park', 0.15, 0.25, axis='x', upto=2); [k.bolt((x, -4.05, z), (0, -1, 0), 0.36, 0.28, 'steel', 'hex') for x in (18.0, 22.0) for z in (-0.75, 0.75)]
        with k.at((20, 0, 0)):
            k.ext([(-0.9, -4.0), (0.9, -4.0), (1.35, -4.75), (-1.35, -4.75)], -1.15, 1.75, 'steel', 'z', 0.06, upto=1)          # dovetail
            k.ext([(-4.5, -1.0), (-4.5, 1.6), (-5.8, 2.6), (-5.8, 6.2), (-8.0, 6.2), (-8.0, 3.4), (-6.0, -1.0)], -1.05, 1.05, 'park', 'x', 0.18, 0.4, upto=3); k.ext([(-4.42, -1.08), (-4.42, 1.64), (-5.2, 2.24), (-5.68, -0.4), (-5.4, -1.08)], -1.75, 1.75, 'park', 'x', 0.15, 0.2, upto=1)
            for s in (-1, 1): k.ext(G.rounded([(-7.45, 5.6), (-6.35, 5.6), (-6.35, 3.2), (-7.0, 3.2), (-7.45, 4.2)], 0.25, 1), s * 1.0, s * 1.13, 'park', 'x', 0.05, upto=0)
            k.rod((1.7, -5.3, 0.3), (2.7, -5.3, 0.3), 0.45, 'steel', n=9, bev=0.08, upto=1); k.ext(G.rounded([(-5.3 - 1.25, 0.95), (-5.3 - 0.4, 0.5), (-5.3 + 0.4, 0.5), (-5.3 + 1.25, 0.95), (-5.3 + 1.25, 0.1), (-5.3 + 0.3, -0.3), (-5.3 - 0.3, -0.3), (-5.3 - 1.25, 0.1)], 0.15, 1), 2.65, 2.95, 'park', 'x', 0.06, upto=0)
            with k.at((0, y0, 0)):
                k.box(-1.5, -1.3, 6.1, 1.5, 1.3, 10.4, 'park', 0.22, 0.45, axis='z', upto=3); k.turn([(5.66, 0), (5.66, 1.6), (6.02, 1.6), (6.15, 1.5), (6.15, 1.05)], 'park', 18, axis='z', upto=1)
                k.turn([(10.1, 1.27), (10.9, 1.27), (11.05, 1.15), (11.05, 1.0)], 'park', 18, axis='z', upto=1); k.turn([(10.9, 1.02), (12.6, 1.02), (12.75, 1.14), (13.0, 1.14), (13.1, 1.02)], 'park', 16, axis='z', upto=3)
                # window head, looking forward under a hood
                k.ext(G.rounded([(-1.25, 13.0), (1.05, 13.0), (1.05, 13.3), (1.05, 15.1), (1.75, 15.3), (1.75, 15.75), (-0.5, 15.75), (-1.25, 14.9)], 0.12, 1), -1.15, 1.15, 'park', 'y', 0.12, upto=3)
                for s in (-1, 1): k.box(1.0, s * 1.15, 13.15, 1.7, s * 0.85, 15.4, 'park', 0.04, axis='z', upto=1)
                k.box(1.0, -0.86, 13.1, 1.5, 0.86, 13.4, 'park', 0.04, axis='y', upto=1); k.box(1.0, -0.86, 13.45, 1.12, 0.86, 15.1, 'glass', 0.0, axis='y', upto=0)
                # eyepiece: 15 degrees up towards the gunner behind the launcher
                with k.at((-1.3, 0, 9.0), geo.look_frame((-np.cos(np.radians(15)), 0, np.sin(np.radians(15))))):
                    k.turn([(-0.6, 0.95), (1.3, 0.95), (1.45, 1.05), (1.9, 1.05), (2.0, 0.95)], 'park', 16, upto=1); k.turn([(1.8, 0.98), (2.2, 1.12), (2.9, 1.22), (3.12, 1.10), (3.05, 0.84), (2.78, 0.74)], 'rubber', 16, upto=1); k.turn([(2.80, 0.78), (2.80, 0)], 'glass', 16, upto=1)
                # deflection drum with its scale on the right, elevation knob in front, level vial on top of the bracket
                k.turn([(-2.45, 0), (-2.45, 1.1), (-2.3, 1.25), (-1.5, 1.25), (-1.45, 1.35), (-0.9, 1.35)], 'park', 18, axis='y', c=(0, 0, 8.2), upto=1)
                with k.use(td=3.0, cx=20.0, cz=8.2, step=12): k.turn([(-2.52, 0), (-2.52, 1.0), (-2.4, 1.0)], 'scale', 18, axis='y', c=(0, 0, 8.2), upto=0); k.bolt((0, -2.5, 8.2), (0, -1, 0), 0.34, 0.14, 'steel', 'screw')
                with k.use(knurl=1): k.rod((1.4, 0, 7.4), (2.5, 0, 7.4), 0.72, 'park', n=12, bev=0.1, upto=0)
                k.box(-1.0, 1.2, 7.2, 1.0, 1.75, 7.9, 'park', 0.06, 0.1, axis='x', upto=0); k.rod((-0.8, 1.55, 7.72), (0.8, 1.55, 7.72), 0.25, 'vial', n=8, upto=0)


def wrap_fin(k, x0, x1, a0, da, r0, r1, th, mat, cham=1.4):
    """one curved fin folded round the tail: a plate of an arc of da degrees from its hinge at a0 (radius r0) to its free edge (r1), the rear corner cut off"""
    m = (7, 4, 2, 2)[k.lod]; t = np.linspace(0, 1, m + 1); q = np.radians(a0 + da * t); rc = r0 + (r1 - r0) * t; xr = x0 + cham * np.maximum(0, (t - 0.7) / 0.3); L = x1 - x0; w = r1 * np.radians(da); pc = G.Piece()
    at = lambda x, r: np.column_stack([np.broadcast_to(x, r.shape), r * np.cos(q), r * np.sin(q)]); O = [at(xr, rc + th / 2), at(x1, rc + th / 2)]; I = [at(xr, rc - th / 2), at(x1, rc - th / 2)]; i = np.arange(m); n = m + 1
    F = np.vstack([np.column_stack([i, i + n, i + n + 1]), np.column_stack([i, i + n + 1, i + 1])])
    for g, (A, B) in enumerate((O, I)):
        c = pc.chart(L, w, mat); T = np.vstack([np.column_stack([(xr - x0) / L, t]), np.column_stack([np.ones(n), t])]); V = np.vstack([A, B]); a, b, d = V[F[0]]; out = np.cross(b - a, d - a)[1:] @ V[F[0]].mean(0)[1:] > 0
        pc.put(V, T, F if out == (g == 0) else F[:, ::-1], c, 60.0, row=1)
    lo = np.vstack([O[0], O[1][::-1]]); li = np.vstack([I[0], I[1][::-1]]); s = np.linalg.norm(np.roll(lo, -1, 0) - lo, axis=1); u = np.concatenate([[0], np.cumsum(s)]) / s.sum(); c = pc.chart(s.sum(), th, mat); N = len(lo); j = np.arange(N)
    V = np.vstack([lo, lo[:1], li, li[:1]]); T = np.vstack([np.column_stack([u, np.ones(N + 1)]), np.column_stack([u, np.zeros(N + 1)])]); F = np.vstack([np.column_stack([j, j + 1, j + N + 2]), np.column_stack([j, j + N + 2, j + N + 1])])
    a, b, d = V[F[0]]; out = np.cross(b - a, d - a) @ np.array([-1.0, 0, 0]) > 0; pc.put(V, T, F if out else F[:, ::-1], c, 40.0); k.emit(pc, 2)


def nozzle_plate(k, x, r, rh, rc, dep, ph, mat, n=10):
    """the rear face of a motor (looks along -x): a disk of radius r with one hole in the middle and six on the circle rc, each a cone dep deep"""
    pc = G.Piece(); c = pc.chart(2 * r, 2 * r, mat); cw = pc.chart(2 * np.pi * rh * 2.2, dep * 2.2, mat); ce = pc.chart(1.0, 1.0, 'void'); uv = lambda p: p / (2 * r) + 0.5; X = lambda p, xx: np.column_stack([np.full(len(p), xx), p])
    cs = lambda a: np.column_stack([np.cos(a), np.sin(a)])
    if k.lod < 2:
        n = n if k.lod == 0 else 6; ap = (rh + rc - rh) / 2; hx = ap / np.cos(np.pi / 6); inner = []
        for i in range(6):
            a = np.radians(ph + 60 * i); ax = cs(np.array([a]))[0]; pr = np.array([-ax[1], ax[0]]); hc = ax * rc; e = np.radians(np.linspace(-30, 30, 4))
            loc = lambda P: np.column_stack([(P - hc) @ ax, (P - hc) @ pr]); poly = np.vstack([r * cs(a + e), hx * cs(np.array([a + np.pi / 6, a - np.pi / 6]))]); lp = loc(poly); pa = np.arctan2(lp[:, 1], lp[:, 0])
            th = np.unique(np.round(np.concatenate([np.arange(n) * 2 * np.pi / n - np.pi + np.pi / n, pa]), 6)); D = cs(th); R_ = np.full(len(th), 1e9)
            for g in range(len(lp)):          # where each ray from the hole's centre leaves the sector
                p0, p1 = lp[g], lp[(g + 1) % len(lp)]; d = p1 - p0; den = D[:, 0] * d[1] - D[:, 1] * d[0]; den = np.where(np.abs(den) < 1e-12, 1e-12, den); tt = (p0[0] * d[1] - p0[1] * d[0]) / den; ss = (p0[0] * D[:, 1] - p0[1] * D[:, 0]) / den; ok = (tt > 0) & (ss > -1e-6) & (ss < 1 + 1e-6); R_ = np.where(ok, np.minimum(R_, tt), R_)
            W = lambda Q: hc + Q[:, :1] * ax + Q[:, 1:] * pr; B = W(D * R_[:, None]); H = W(D * rh); m = len(th); j = np.arange(m); jn = (j + 1) % m; F = np.vstack([np.column_stack([j, j + m, jn + m]), np.column_stack([j, jn + m, jn])])
            pc.put(np.vstack([X(B, x), X(H, x)]), np.vstack([uv(B), uv(H)]), F, c, 30.0); inner.append(B[np.linalg.norm(B, axis=1) < hx + 1e-4]); _hole(pc, X, H, hc, x, dep, cw, ce)
        q = np.vstack(inner); ang = np.arctan2(q[:, 1], q[:, 0]); _, ui = np.unique(np.round(ang, 4), return_index=True); q = q[ui]; H = cs(np.arctan2(q[:, 1], q[:, 0])) * rh; m = len(q); j = np.arange(m); jn = (j + 1) % m
        pc.put(np.vstack([X(q, x), X(H, x)]), np.vstack([uv(q), uv(H)]), np.vstack([np.column_stack([j, j + m, jn + m]), np.column_stack([j, jn + m, jn])]), c, 30.0); _hole(pc, X, H, np.zeros(2), x, dep, cw, ce)
    else:
        q = r * cs(np.arange(8) * np.pi / 4); pc.put(X(q, x), uv(q), [(0, i + 1, i) for i in range(1, 7)], c, 30.0)
    k.emit(pc, 2)


def _hole(pc, X, H, hc, x, dep, cw, ce):
    """cone and dark bottom of one nozzle; H: its rim"""
    m = len(H); B = hc + (H - hc) * 0.55; j = np.arange(m + 1); u = j / m; V = np.vstack([X(H, x), X(H[:1], x), X(B, x + dep), X(B[:1], x + dep)]); i = np.arange(m)
    pc.put(V, np.vstack([np.column_stack([u, np.zeros(m + 1)]), np.column_stack([u, np.ones(m + 1)])]), np.vstack([np.column_stack([i, i + m + 1, i + m + 2]), np.column_stack([i, i + m + 2, i + 1])]), cw, 60.0)
    pc.put(X(B, x + dep), (B - B.min(0)) / np.ptp(B, axis=0), [(0, q + 1, q) for q in range(1, m - 1)], ce, 30.0)


def rocket(k, body='round', n=32):
    """9M22M, 122 mm, as it lies in the tube: nozzle block with seven nozzles and its contacts, four curved fins folded round the necked tail inside
    the calibre (nothing goes past r 2.45), the motor in two screwed lengths, 9N51-class warhead with two bourrelets, nose fuze"""
    with k.use(wear=0.8, rust=0.35, oil=0.2):
        k.turn([(-37.3, 1.90), (-38, 1.96), (-38, 2.16), (-37.8, 2.32), (-37.0, 2.32), (-36.95, 2.43), (-36.35, 2.43), (-36.25, 2.30), (-36.25, 1.75), (-27.3, 1.75), (-26.7, 2.15), (-26.1, 2.36)], body, n)
        k.turn([(-26.1, 2.36), (-8.2, 2.36), (-8.05, 2.44), (-7.3, 2.44), (-7.2, 2.34), (-7.1, 2.44), (-6.3, 2.44), (-6.15, 2.36), (7.7, 2.36), (7.8, 2.28), (8.05, 2.28), (8.15, 2.36)], body, n, upto=3)
        k.turn([(8.15, 2.36), (9.6, 2.36), (9.75, 2.44), (10.9, 2.44), (11.05, 2.36), (20.4, 2.36), (20.55, 2.42), (21.5, 2.42), (24.0, 2.32), (27.0, 2.10), (30.0, 1.76), (32.4, 1.40), (33.6, 1.18)], body, n)
    with k.use(wear=0.9, rust=0.15, oil=0.3):
        nozzle_plate(k, -37.4, 2.08, 0.42, 1.05, 1.2, 15.0, 'park', n=14 if n > 20 else 7)
        for a in (165, 345): q = np.radians(a); k.rod((-37.3, 1.68 * np.cos(q), 1.68 * np.sin(q)), (-37.52, 1.68 * np.cos(q), 1.68 * np.sin(q)), 0.16, 'copper', n=7, upto=0, share='stud')
        for i in range(4):
            with k.at((0, 0, 0), R('x', 45 + 90 * i)), k.inst('fin'): wrap_fin(k, -36.1, -27.1, 2.0, 84.0, 2.06, 2.36, 0.14, body); k.rod((-36.2, 2.06, 0.0), (-27.0, 2.06, 0.0), 0.2, 'steel', n=7, bev=0.05, upto=1); [k.box(x - 0.45, 1.6, -0.32, x + 0.45, 2.02, 0.32, 'park', 0.05, axis='x', upto=0) for x in (-34.6, -28.6)]
        k.turn([(33.5, 1.10), (33.7, 1.26), (34.5, 1.24), (34.6, 1.12), (35.0, 1.05), (35.15, 0.90), (36.9, 0.56), (37.1, 0.62), (37.5, 0.56), (37.85, 0.36), (38, 0.2), (38, 0)], 'steel', n * 2 // 3)
        for a in (0, 180): q = np.radians(a); k.bolt((34.1, 1.2 * np.cos(q), 1.2 * np.sin(q)), (0, np.cos(q), np.sin(q)), 0.22, 0.08, 'park', 'screw')
        for a in (90, 270): q = np.radians(a); k.bolt((9.1, 2.34 * np.cos(q), 2.34 * np.sin(q)), (0, np.cos(q), np.sin(q)), 0.24, 0.07, 'steel', 'screw')


def rocket_122(k): rocket(k)


def shell(k):
    """105 mm M1 HE, semi-fixed: drawn brass case with rim, extractor groove and primer, one gilding-metal driving band at the case mouth, body with
    its bourrelet, point-detonating fuze"""
    with k.use(wear=0.6, rust=0.0):
        k.turn([(-15.9, 0.44), (-16, 0.45), (-16, 2.42), (-15.86, 2.55), (-15.52, 2.55), (-15.40, 2.40), (-15.30, 2.22), (-15.08, 2.22), (-14.85, 2.27), (-1.6, 2.13), (-1.0, 2.13), (-0.85, 2.18), (-0.72, 2.18), (-0.60, 2.13), (-0.60, 2.0)], 'case', 24, fx=('stamp',))
        k.turn([(-15.93, 0), (-15.93, 0.13), (-15.98, 0.15), (-15.98, 0.38), (-15.90, 0.40), (-15.90, 0.46)], 'steel', 12, upto=0)
        k.turn([(-0.66, 2.0), (-0.55, 2.06), (-0.49, 2.12), (0.29, 2.12), (0.35, 2.06), (0.35, 2.0)], 'band', 24, upto=1)
    with k.use(wear=0.25, rust=0.0):
        k.turn([(0.30, 2.02), (5.3, 2.02), (5.45, 2.07), (6.6, 2.07), (7.6, 1.98), (8.8, 1.80), (9.9, 1.58), (11.0, 1.29), (11.9, 1.01)], 'od', 24)
    with k.use(wear=0.8, rust=0.1):
        k.turn([(11.85, 0.98), (11.95, 1.06), (12.5, 1.04), (12.6, 0.96), (13.0, 0.90), (13.05, 0.80), (14.3, 0.52), (14.35, 0.46), (14.8, 0.34), (15.0, 0.18), (15.0, 0)], 'steel', 16)
        for a in (90, 270): q = np.radians(a); k.bolt((12.25, 1.0 * np.cos(q), 1.0 * np.sin(q)), (0, np.cos(q), np.sin(q)), 0.17, 0.06, 'park', 'screw')


def shell_105(k): shell(k)


# ---------------------------------------------------------------- racks and crates
def board(k, c, s, mat='pine', seed=1, axis=None, R_=None, bev=0.18, upto=None, share=None):
    """one sawn board: centre, size; the grain follows its longest side"""
    s = np.asarray(s, float); g = np.zeros(3); g[int(np.argmax(s))] = 1.0; rr = np.random.RandomState(seed); Rm = np.eye(3) if R_ is None else R_
    g = k.stack[-1][0] @ Rm @ g          # the grain follows the board through every outer transform
    with k.at(c, Rm @ geo.euler(*(rr.uniform(-0.35, 0.35, 3)))), k.use(gx=round(float(g[0]), 2), gy=round(float(g[1]), 2), gz=round(float(g[2]), 2), seed=float(seed % 6), tone=float(round(rr.uniform(-1, 1) * 2) / 2)):
        t = k.tol; k.tol = min(t, float(s.min()) * 0.4) if k.lod >= 2 else t          # a thin board stays a board in the far LODs
        k.box(-s[0] / 2, -s[1] / 2, -s[2] / 2, s[0] / 2, s[1] / 2, s[2] / 2, mat, bev, upto=upto, share=share); k.tol = t


def rope_handle(k, X, y0, z0, z1, r=0.42, out=0.55, knot=True, n=8, st=3):
    """rope handle on the +x face X of a board: two bored holes at y +-y0, z0, the rope leaving them square and sagging to z1, one end knotted outside with a
    frayed tail"""
    with k.use(wear=1.0):
        for y in (-y0, y0): k.turn([(X - 0.1, 0.75), (X + 0.09, 0.72), (X + 0.09, 0)], 'void', n, c=(0, y, z0), upto=0, share='hole')
        d = z0 - z1; k.pipe([(X - 1.0, -y0, z0), (X + 0.1, -y0, z0), (X + out * 0.9, -y0 * 0.97, z0 - d * 0.14), (X + out + 0.05, -y0 * 0.80, z0 - d * 0.62), (X + out, -y0 * 0.42, z1 + d * 0.04), (X + out + 0.05, y0 * 0.10, z1 - d * 0.02), (X + out, y0 * 0.55, z1 + d * 0.13), (X + out + 0.05, y0 * 0.86, z0 - d * 0.55), (X + out * 0.9, y0 * 0.99, z0 - d * 0.14), (X + 0.1, y0, z0), (X - 1.0, y0, z0)], r, 'rope3', n, steps=(st, 2, 1, 1)[k.lod], upto=2)
        if knot is False: return
        with k.at((X + 0.42, y0, z0 - 0.05)):          # the knot
            with k.at((0, 0, 0), R('z', 24) @ R('x', 20)): k.torus(0.72, r * 0.85, 'rope3', 'x', n=9, m=5, upto=0)
            with k.at((0.08, 0.05, -0.1), R('y', 38) @ R('x', 50)): k.torus(0.66, r * 0.85, 'rope3', 'x', n=9, m=5, upto=0)
            k.pipe([(0.1, 0.4, -0.3), (0.2, 1.0, -0.75), (0.12, 1.35, -1.55)], r * 0.85, 'rope3', 7, steps=2, scale=(1.0, 0.95, 1.5), upto=0)


def fibre_tube(k, x, y, z, a=0.0, L=32.4, r=3.0, open_=False):
    """fibre container for one 105 mm round, along x: wound tube, sheet-metal end caps, sealing tape near its -x end (a: roll). open_: the cap at +x is off
    and the round's base shows"""
    with k.at((x, y, z), R('x', a) @ (R('z', 180) if x < 0 else np.eye(3))), k.inst('tube' + 'o' * open_):
        k.turn([(-L / 2 + 1.9, r - 0.12), (-L / 2 + 3.6, r - 0.12), (L / 2 - 1.9, r - 0.12)] if not open_ else [(-L / 2 + 1.9, r - 0.12), (L / 2 - 4.0, r - 0.12), (L / 2 - 3.8, r - 0.3), (L / 2, r - 0.3), (L / 2, r - 0.6)], 'tube', 20 if open_ else 14, upto=3, shape=[(-L / 2, r), (0, r), (L / 2, r)] if k.lod == 3 and not open_ else None)
        k.turn([(-L / 2 + 3.3, r - 0.13), (-L / 2 + 3.3, r - 0.04), (-L / 2 + 4.9, r - 0.04), (-L / 2 + 4.9, r - 0.13)], 'tape', 14, upto=2, shape=[(-L / 2 + a, r - 0.02) for a in (3.3, 3.3, 4.9, 4.9)] if k.lod else None)
        for s in (-1, 1) if not open_ else (-1,):
            p = [(-L / 2 + 0.12, 0), (-L / 2 + 0.12, r - 0.55), (-L / 2, r - 0.4), (-L / 2, r - 0.02), (-L / 2 + 0.12, r + 0.1), (-L / 2 + 2.2, r + 0.1), (-L / 2 + 2.2, r - 0.14)]
            k.turn(p if s < 0 else [(-b, c) for b, c in p[::-1]], 'cap', 20 if s > 0 else 10, upto=2)
        if open_: k.turn([(L / 2, r - 0.6), (L / 2 - 1.6, r - 0.6)], 'fibre', 20, upto=1); k.turn([(L / 2 - 1.7, 2.45), (L / 2 - 1.42, 2.34), (L / 2 - 1.42, 0.46), (L / 2 - 1.52, 0.40), (L / 2 - 1.52, 0)], 'case', 20, upto=1)


EMPTY = {(0, 8, 1), (1, 2, 0), (1, 3, 0), (1, 6, 1)}          # places in the rack without a container: (deck, lane, end)


def ammo_rack_105(k):
    """ready rack for 36 rounds: timber frame with two decks of single-round fibre containers (nine lanes, two end to end), some places already empty,
    end braces, two rounds laid out on the top bearers"""
    with k.use(mud=7.0):
        for i, z in enumerate((2, 26, 50)):
            for j, y in enumerate((-30, 30)): board(k, (0, y, z), (68.6, 3.8, 3.8), seed=11 + i * 2 + j)
        for i, x in enumerate((-33, 33)):
            board(k, (x, 0, 5.6), (3.0, 64, 3.4), seed=21 + i); board(k, (x, 0, 29.6), (3.0, 60, 3.4), seed=23 + i, upto=3); board(k, (x * 0.93, 0, 52.0), (3.6, 64.4, 3.0), seed=25 + i)
            for j, y in enumerate((-31.0, 31.0)): board(k, (x, y, 27.6), (3.8, 3.4, 55), seed=27 + 2 * i + j)
        for i, x in enumerate((-12, 12)): board(k, (x, 0, 52.2), (3.4, 60, 2.6), seed=33 + i)
        for i, x in enumerate((-34.9, 34.9)):         # diagonal brace across each end, bolted to the posts
            with k.at((x, 0, 28), R('x', 38 if i else -38)): board(k, (0, 0, 0), (0.9, 77, 3.6), seed=36 + i, upto=3); [k.bolt((0.4 if i else -0.4, w * (39.4 + e), dz), (1 if i else -1, 0, 0), 0.5, 0.3, 'steel', 'screw') for w in (-1, 1) for e, dz in ((-1.0, 0.7), (-3.2, -0.7))]
        for s in (-1, 1):
            for x in (-33, 33):
                for z in (2, 26, 50): k.bolt((x, s * 32.7, z), (0, s, 0), 0.6, 0.4, 'steel', 'screw')
        for i, z in enumerate((7.3, 31.3)):          # z: top of the cross bearers, which lie on the long beams
            for x in (-20, 20):
                board(k, (x, 0, z - 1.7), (3.2, 63.6, 3.4), seed=41 + i, upto=2)
                for s in (-1, 1):
                    with k.at((x, 0, 0)), k.inst('chock'): k.ext([(s * 28.0, z - 0.1), (s * 29.2, z - 0.1), (s * 29.2, z + 1.7), (s * 28.75, z + 1.7)], -1.2, 1.2, 'pine', 'x', 0.08, upto=1)
            for j in range(9):
                for e in (0, 1):
                    if (i, j, e) not in EMPTY: fibre_tube(k, 16.6 if e else -16.6, -25.6 + j * 6.4, z + 3.05, a=(37 * (i * 18 + j * 2 + e)) % 360 - 180, open_=(i, j, e) == (1, 5, 1))
    for i, (x, a) in enumerate(((0.0, 2.0), (0.6, -3.0))):
        with k.at((x, 9.0 - 18.0 * i, 56.62), R('z', a) @ R('x', 0.0)), k.inst('shell'): shell(k)
    for i, y in enumerate((-9, 9)):
        board(k, (0, y, 53.9), (28.8, 3.4, 1.0), seed=51 + i, upto=2)
        for x in (-10.5, 9.0):
            for s in (-1, 1):
                with k.at((x, y, 54.35)), k.inst('wedge'): k.ext([(s * 1.05, 0), (s * 1.7, 0), (s * 1.7, 0.95)], -0.8, 0.8, 'pine', 'x', 0.04, upto=0)


ROCKETS = [((0.6 * (-1) ** i, -9.9 + 6.6 * i, 10.5 + (4.85 if i % 2 else 0)), r) for i, r in enumerate((0, 20, -15, 10))]          # the four rounds in their crate: place, roll


def rocket_crate(k):
    """open crate of four 122 mm rounds in notched bearers; the lid leans against its long side. The next one stacks on its rim (z 24)"""
    L, W, H = 84, 30, 24
    with k.use(mud=4.0):
        for s in (-1, 1):
            for i, z in enumerate((4.0, 11.95, 19.9)): board(k, (0, s * (W / 2 - 1.55), z), (L - 2, 1.4, 7.7), 'crate', 3 + i + (s > 0) * 3, bev=0.15)
            for i, x in enumerate((-38, -13, 13, 38)): board(k, (x, s * (W / 2 - 0.45), 12), (4.6, 0.9, 23.6), 'crate', 11 + i, bev=0.15, upto=3)
            for i, z in enumerate((6, 17.9)): board(k, (s * (L / 2 - 1.2), 0, z), (1.4, W - 4.6, 11.6), 'crate', 15 + i, bev=0.15)
            for i, z in enumerate((3.4, 20.8)): board(k, (s * (L / 2 - 0.42), 0, z), (0.8, W - 1.6, 4.4), 'crate', 17 + i, bev=0.12, upto=3)
            with k.at((0, 0, 0), R('z', 0 if s > 0 else 180)), k.inst('rope'): rope_handle(k, L / 2 - 0.5, 6.0, 15.2, 9.8, 0.5, 0.85)
            for x in (-39.5, 39.5):
                with k.use(rust=1.3): k.box(x - 2.2, s * (W / 2 + 0.0), 1.2, x + 2.2, s * (W / 2 + 0.12), 3.6, 'park', 0.03, 0.03, axis='x', upto=0); k.box(x - 2.2, s * (W / 2 + 0.0), 20.2, x + 2.2, s * (W / 2 + 0.12), 22.8, 'park', 0.03, 0.03, axis='x', upto=0)
            for x in (-38, -13, 13, 38):
                for z in (3, 12, 21): k.bolt((x, s * (W / 2 + 0.02), z), (0, s, 0), 0.3, 0.10, 'park', 'rivet')
        for i, y in enumerate((-9.2, 0, 9.2)): board(k, (0, y, 0.7), (L - 3, 9.0, 1.4), 'crate', 21 + i, bev=0.12)
        for i, x in enumerate((-26, 24)): board(k, (x, 0, 4.7), (3.0, W - 4.2, 6.9), 'pine', 25 + i, upto=2); [k.box(x - 1.5, y - 1.7, 7.9, x + 1.5, y + 1.7, 13.0, 'pine', 0.3, axis='z', upto=1) for y in (-3.3, 9.9)]
    for p, r in ROCKETS:
        with k.at(p, R('x', r)), k.inst('rocket'): rocket(k, n=16)
    with k.at((0, 22.41, 12.11), R('x', 120)), k.use(mud=0.0):          # the lid: foot on the ground, its face on the rim of the +y side
        for i, y in enumerate((-9.15, 0, 9.15)): board(k, (0, y, 0), (L - 0.4, 8.95, 1.3), 'crate', 31 + i, bev=0.15)
        for i, x in enumerate((-30, 0, 30)): board(k, (x, 0, -1.15), (4.4, W - 5.0, 1.0), 'crate', 35 + i, bev=0.12, upto=3)


def ammo_crate(k):
    """wooden small-arms crate: framed ends, plank sides and lid, battens, rope handles, wire-closed hasps, stencils"""
    L, W, H = 36, 15.6, 14
    with k.use(mud=2.5):
        for s in (-1, 1):
            for i, z in enumerate((3.45, 9.45)): board(k, (0, s * (W / 2 - 0.55), z), (L, 1.0, 5.9), 'crate', 3 + i + (s > 0) * 2, bev=0.12)
            board(k, (s * (L / 2 - 0.5), 0, 6.5), (1.0, W - 2.2, 11.8), 'crate', 7, bev=0.12, upto=3)
            for i, z in enumerate((2.6, 9.9)): board(k, (s * (L / 2 + 0.35), 0, z), (0.8, W - 0.6, 3.2), 'crate', 9 + i, bev=0.12, upto=3)
            with k.at((0, 0, 0), R('z', 0 if s > 0 else 180)), k.inst('rope'): rope_handle(k, L / 2 + 0.72, 4.6, 10.0, 6.0, 0.42, 0.62, knot=s < 0, n=7, st=2)
        board(k, (0, 0, 0.45), (L - 1.6, W - 2.0, 0.8), 'crate', 13, bev=0.08)
        for i, y in enumerate((-5.25, 0, 5.25)): board(k, (0, y, 12.75), (L + 0.8, 5.15, 0.9), 'crate', 14 + i, bev=0.12)
        for i, x in enumerate((-12.5, 12.5)): board(k, (x, 0, 13.55), (3.2, W + 0.2, 0.75), 'crate', 18 + i, bev=0.12, upto=3)
        with k.use(rust=1.2):
            for x in (-11, 11): k.box(x - 0.9, -W / 2 - 0.22, 9.4, x + 0.9, -W / 2 + 0.05, 12.6, 'park', 0.06, 0.06, axis='z', upto=1); k.torus(0.62, 0.12, 'steel', 'y', (x, -W / 2 - 0.34, 10.4), n=9, m=4, upto=0); k.box(x - 0.8, W / 2 - 0.05, 9.6, x + 0.8, W / 2 + 0.16, 13.0, 'park', 0.05, 0.05, axis='z', upto=1)
        for s in (-1, 1):
            for x in (-16.8, 16.8):
                for z in (2.2, 4.9, 8.3, 10.8): k.turn([(-0.05, 0.2), (0.05, 0.17), (0.07, 0)] if s > 0 else [(-0.07, 0), (-0.05, 0.17), (0.05, 0.2)], 'park', 5, axis='y', c=(x, s * (W / 2 - 0.05), z), upto=0, share='nail')


# ---------------------------------------------------------------- stencils
Y_ = (0.62, 0.50, 0.13); W_ = (0.70, 0.69, 0.62); B_ = (0.055, 0.05, 0.045); C_ = (0.72, 0.62, 0.20); RD = (0.42, 0.07, 0.05)


def lay(entries, R_=None, t=(0, 0, 0)):
    """stencil entries moved with the part they are on"""
    R_ = np.eye(3) if R_ is None else R_
    return [dict(q, o=tuple(np.round(R_ @ np.asarray(q['o'], float) + t, 4).tolist()), u=tuple(np.round(R_ @ np.asarray(q['u'], float), 4).tolist()), v=tuple(np.round(R_ @ np.asarray(q['v'], float), 4).tolist())) for q in entries]


def round_text(r, el, x0, x1, hs, lines, color, down=False):
    """lines along a round body of radius r (axis x) on both sides, facing out and el degrees up; hs: letter heights"""
    v = sum(hs) * 1.35; out = []
    for s in (-1, 1):
        n = np.array([0, s * np.cos(np.radians(el)), np.sin(np.radians(el))]); up = np.array([0, -s * np.sin(np.radians(el)), np.cos(np.radians(el))]); a, b = (x0, x1) if s < 0 else (x1, x0)
        o = n * r + up * (-v / 2); out.append(dict(o=(a, float(o[1]), float(o[2])), u=(b - a, 0, 0), v=tuple((up * v).tolist()), lines=lines, hs=hs, color=color, t=0.75))
    return out


ROCKET_ST = round_text(2.36, 35, 11.8, 20.0, (0.95, 0.75), ['9\u041c22\u041c', '\u0422\u0413\u0410\u0424-5'], B_) + round_text(2.36, 35, -5.5, 3.5, (0.95,), ['4-68-\u041a'], B_) + round_text(2.36, 35, 4.6, 6.6, (1.1,), ['9'], RD)
SHELL_ST = round_text(2.02, 30, 1.0, 5.3, (0.80, 0.80), ['105 H', 'TNT'], C_) + round_text(2.02, -22, 0.9, 5.3, (0.52,), ['SHELL M1'], C_)
TUBE_ST = sum((lay(round_text(2.88, 8, -6.5, 6.5, (1.15, 1.0), ['105MM  HE  M1', 'CTG W/FUZE PD'], C_), None, p) for p in ((-16.6, -25.6, 10.35), (16.6, 25.6, 34.35))), [])          # all containers share the texels of one: marked on the first and the last
for q in TUBE_ST: q['t'] = 0.5
STENCIL = {
    'rocket_122': ROCKET_ST, 'shell_105': SHELL_ST,
    'ammo_rack_105': [dict(o=(-26, -31.9, 48.6), u=(52, 0, 0), v=(0, 0, 2.8), lines=['CTG  105MM  HE  M1     36 RDS'], hs=(1.9,), color=B_)] + TUBE_ST + sum((lay(SHELL_ST, R('z', a), (x, 9.0 - 18.0 * i, 56.62)) for i, (x, a) in enumerate(((0.0, 2.0), (0.6, -3.0)))), []),
    'rocket_crate': sum(([dict(o=(-10.4 * s, -14.15 * s, 8.6), u=(20.8 * s, 0, 0), v=(0, 0, 6.7), lines=['122 \u041c\u041c 9\u041c22\u041c', '4 \u0428\u0422', '\u0411\u0420\u0423\u0422\u0422\u041e 235 \u041a\u0413'], hs=(1.5, 1.5, 1.5), color=B_, t=0.8), dict(o=(-35.2 * s, -14.15 * s, 9.6), u=(19.6 * s, 0, 0), v=(0, 0, 4.6), lines=['7-68-\u041a'], hs=(2.6,), color=B_, t=0.8)] for s in (1, -1)), []) + sum((lay(ROCKET_ST, R('x', r), p) for p, r in ROCKETS), []),
    'ammo_crate': [dict(o=(-9.5, -7.75, 6.9), u=(19, 0, 0), v=(0, 0, 4.6), lines=['1680 CTGS', '5.56MM BALL M193'], hs=(1.7, 1.45), color=C_), dict(o=(-9.5, -7.75, 3.2), u=(19, 0, 0), v=(0, 0, 2.4), lines=['LOT 68-114'], hs=(1.35,), color=C_), dict(o=(9.5, 7.75, 6.9), u=(-19, 0, 0), v=(0, 0, 4.6), lines=['1680 CTGS', '5.56MM BALL M193'], hs=(1.7, 1.45), color=C_)],
    'howitzer_m102': [dict(o=(-170, -8.05, 27.9), u=(17.6, 0, 0), v=(0, 0, 4.9), lines=['B 2'], color=W_), dict(o=(-152.4, 8.05, 27.9), u=(-17.6, 0, 0), v=(0, 0, 4.9), lines=['B 2'], color=W_)],
    'howitzer_m102_gun': [dict(o=(17.4, -11.05, y_), u=(8.2, 0, 0), v=(0, 0, 2.05), lines=[t_], color=W_) for y_, t_ in ((-9.0, 'RECOIL'), (-10.5, 'OIL LEVEL'))],
}


def specs():
    P = MG.pts_box; dyn = dict(dynamic=True)
    return {
        'howitzer_m102': S2(howitzer_carriage, 2048, st=STENCIL, name='howitzer_m102', drop=(0.0, 2.2, 5.0, 14.0, 2.4), **dyn, hulls='fit'),
        'howitzer_m102_gun': S2(howitzer_gun, 2048, ground=None, st=STENCIL, name='howitzer_m102_gun', **dyn, hulls=[P(-52, -12, -14, 152, 12, 14)]),
        'rocket_tripod': S2(rocket_tripod, 2048, hulls='fit', **dyn),
        'rocket_rail': S2(rocket_rail, 2048, ground=None, hulls=[P(-36, -10, -6, 100, 10, 14)], **dyn),
        'rocket_122': S2(rocket_122, 1024, ground=None, st=STENCIL, name='rocket_122', hulls=[P(-38, -3, -3, 38, 3, 3)], **dyn),
        'shell_105': S2(shell_105, 1024, ground=None, st=STENCIL, name='shell_105', hulls=[P(-16, -3, -3, 15, 3, 3)]),
        'shell_105_dyn': S2(shell_105, 1024, ground=None, st=STENCIL, name='shell_105', hulls=[P(-16, -3, -3, 15, 3, 3)], **dyn),
        'ammo_rack_105': S2(ammo_rack_105, 2048, surface='wood', st=STENCIL, name='ammo_rack_105', hulls='fit'),
        'rocket_crate': S2(rocket_crate, 2048, surface='wood', st=STENCIL, name='rocket_crate', hulls='fit'),
        'ammo_crate': S2(ammo_crate, 1024, surface='wood', st=STENCIL, name='ammo_crate', hulls=[P(-19.3, -9, 0, 19.3, 8, 14)]),
    }
