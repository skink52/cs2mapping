"""ZPU-4, the PAVN's four-barrelled 14.5 mm anti-aircraft gun (round 9: counterpart of the US quad .50). Two parts with the names, origins and
pivot of quad50, so the script and the layout use the key `zpu4` wherever they use `quad50`:
  zpu4_mount  origin on the ground, long axis x (front +x): the four-wheel carriage levelled on its jacks, wheels clear of the ground, turntable and
              pedestal, two seats
  zpu4_gun    origin = the pivot, 66 u over the mount's origin on its axis: cradle, four KPV heavy machine guns at y +-17, z +9 / -8, muzzles at
              x 78, four belt boxes, ring sight (centre y 0, z 28: the line of sight of CONFIG.GAME.MOUNT_GEOM.zpu4, camUp 28)
The script turns the gun part all the way round and up to 85 deg while the mount stands still. So the pedestal is round, everything of the gun part
near the middle stays outside a 10.6-u circle, and everything of the mount beyond that circle stays below z 49, under the sweep of the gun part.
In life the seats turn with the guns; as a fixed part they face the way the mount faces.
Scale 46 u = 1 m along (KPV 2.0 m = 92 u), about 55 across: the quad .50 beside it is drawn oversize as well.
Kit: mv_gunkit, mv_gunmat. AI-generated (Claude) for skink52. Not compiled, not seen in game.
"""
import numpy as np
import geo
import mv_gunkit as G
import p_guns2 as P2

R = geo.rot
C145 = (5.4, 0.66, 0.42, 4.2, 4.75, 0.37, 7.3)        # 14.5 x 114
GY, GZ = 17.0, (9.0, -8.0)                             # bores
PIVOT, MUZZLE = 66.0, 78.0
BIG = (0.0, 2.0, 5.5, 14.0, 2.2)                       # Kit.DROP
S_ = (-1, 1)


# ---------------------------------------------------------------- the gun
def kpv(k):
    """KPV as the ZPU carries it, bore along +x at the origin, outboard side +y: barrel in its perforated jacket, conical flash hider, round-backed
    receiver with a feed cover, charging slide, buffer cap"""
    with k.use(heat=0.65, wear=0.8):
        # barrel: root collar, jacket, bare front, booster and flash hider
        k.turn([(12.0, 2.55), (15.2, 2.55), (15.6, 2.3), (17.4, 2.3), (17.8, 1.9)], 'park', 22)
        k.jacket(17.6, 46.4, 1.90, 0.62, 5, 9, 0.66, 'park', hs=8)
        k.turn([(46.2, 1.9), (46.2, 2.15), (47.9, 2.15), (48.4, 1.95), (48.9, 1.35), (60.0, 1.20), (66.4, 1.16)], 'park', 18)
        k.turn([(66.0, 1.16), (66.0, 1.75), (66.4, 1.95), (70.6, 1.95), (71.0, 1.7), (71.3, 1.35), (77.5, 2.42), (78.0, 2.42), (78.0, 2.12), (72.0, 0.72), (70.0, 0.66)], 'park', 20, upto=3)
        k.turn([(70.6, 0.0), (70.6, 0.70)][::-1], 'void', 10, upto=1)
        for i in range(6):
            a = i * np.pi / 3; c, s = 1.88 * np.cos(a), 1.88 * np.sin(a)
            k.box(67.0, c - 0.18, s - 0.18, 70.0, c + 0.18, s + 0.18, 'void', 0, 0, axis='x', upto=0, share=('slot', 0))
        # carrying handle of the barrel
        k.turn([(27.0, 1.95), (27.0, 2.25), (28.4, 2.25), (28.4, 1.95)], 'park', 16, upto=1)
        k.pipe([(27.7, 0, 2.1), (27.5, 0, 3.6), (26.0, 0, 4.4), (22.4, 0, 4.4)], 0.32, 'park', 8, steps=3, upto=1)
        with k.use(hand=0.6): k.rod((26.0, 0, 4.4), (21.6, 0, 4.4), 0.62, 'bakelite', n=10, bev=0.12, upto=1)
    with k.use(oil=0.5, wear=1.1):
        # receiver: a box with a rounded back, side rails, trunnion block in front
        body = G.rounded([(-2.35, -4.4), (2.35, -4.4), (2.35, 2.2), (1.5, 3.1), (-1.5, 3.1), (-2.35, 2.2)], [0.7, 0.7, 0.3, 0.5, 0.5, 0.3], 2)
        k.ext(body, -18.5, 12.6, 'park', 'x', 0.25)
        k.ext(G.rounded(G.rect(-2.75, -4.75, 2.75, 3.0), 0.7, 2), 7.2, 12.2, 'park', 'x', 0.25)
        for s in S_:
            k.box(-17.8, s * 2.2, -1.5, 6.9, s * 2.75, -0.5, 'park', 0.12, axis='x', upto=2)
            for x in (8.4, 11.0):
                for z in (-3.4, -0.4, 1.9): k.bolt((x, s * 2.74, z), (0, s, 0), 0.34, 0.24, 'steel', 'hex')
            for x in np.arange(-16.8, 6, 3.9): k.bolt((x, s * 2.34, -3.6), (0, s, 0), 0.26, 0.18, 'park', 'rivet')
        # feed cover with its hinge and latch; the feed way under it
        k.ext([(-8.5, 2.9), (6.4, 2.9), (6.4, 4.0), (5.4, 4.7), (-5.6, 5.0), (-7.9, 4.5), (-8.5, 3.7)], -2.9, 2.9, 'park', 'y', 0.3, 0.25)
        for y in (-1.5, 0.0, 1.5): k.box(-5.4, y - 0.3, 4.75, 4.4, y + 0.3, 5.12, 'park', 0.1, axis='x', upto=0)
        k.rod((6.9, -3.0, 3.7), (6.9, 3.0, 3.7), 0.45, 'steel', n=8, bev=0.1, upto=1); k.box(-9.8, -1.2, 3.0, -8.2, 1.2, 4.2, 'steel', 0.15, upto=1)
        k.box(-6.2, 2.3, 0.2, 5.2, 2.9, 2.3, 'void', 0, upto=1)
        k.box(-7.0, 2.3, -0.75, 6.0, 5.4, -0.25, 'park', 0.12, axis='x', upto=2)
        for x in (-7.0, 5.5): k.box(x, 2.3, -0.7, x + 0.5, 5.2, 2.6, 'park', 0.1, 0.3, axis='x', upto=1)
        # charging slide and hook on the outboard side
        k.box(-16.0, 2.7, 0.6, -8.4, 3.05, 1.5, 'steel', 0.08, axis='x', upto=1)
        k.pipe([(-12.0, 2.8, 1.0), (-12.0, 4.2, 1.0), (-12.0, 5.0, 0.4), (-12.0, 5.0, -0.8)], 0.34, 'steel', 8, steps=3, upto=1)
        # back plate, buffer cap, sear lever
        k.turn([(-22.6, 0), (-22.6, 1.3), (-22.2, 1.7), (-20.4, 1.8), (-20.0, 2.3), (-18.4, 2.35)], 'park', 18, c=(0, 0, -0.4))
        for i in range(4):
            a = np.radians(45 + 90 * i); k.bolt((-20.2, 2.05 * np.cos(a), -0.4 + 2.05 * np.sin(a)), (-1, 0, 0), 0.26, 0.2, 'steel', 'hex')
        k.pipe([(-19.0, 0, -3.8), (-21.4, 0, -4.2), (-22.4, 0, -5.4)], 0.3, 'steel', 8, steps=3, upto=1)
        k.box(-3.6, -2.1, -5.3, 3.2, 2.1, -4.2, 'park', 0.2, axis='x', upto=2)


def box145(k, x0, x1, y0, y1, z0, z1):
    """the 150-round belt box: folded sheet with a pressed frame on its long sides, hinged lid with two catches, end handles. Mouth on the y0 side"""
    k.box(x0, y0, z0, x1, y1, z1 - 1.0, 'sov', 0.35, 0.5, axis='z')
    k.box(x0 - 0.25, y0 - 0.25, z1 - 2.0, x1 + 0.25, y1 + 0.25, z1, 'sov', 0.3, 0.6, axis='z', upto=2)
    m = 1.5; t = 0.28
    for y, s in ((y1, 1), (y0, -1)):
        o = [(x0 + m, z0 + m), (x1 - m, z0 + m), (x1 - m, z1 - 3.2), (x0 + m, z1 - 3.2)]
        for a, b in zip(o, o[1:] + o[:1]):          # raised frame round the panel
            k.box(min(a[0], b[0]) - 0.35, y - s * 0.1, min(a[1], b[1]) - 0.35, max(a[0], b[0]) + 0.35, y + s * t, max(a[1], b[1]) + 0.35, 'sov', 0.12, 0, upto=0)
    for x, s in ((x0, -1), (x1, 1)):
        c = (y0 + y1) / 2; z = z1
        k.pipe([(x, c - 2.6, z - 4.0), (x + s * 0.8, c - 2.6, z - 4.4), (x + s * 0.9, c - 2.2, z - 6.2), (x + s * 0.9, c + 2.2, z - 6.2), (x + s * 0.8, c + 2.6, z - 4.4), (x, c + 2.6, z - 4.0)], 0.24, 'steel', 7, steps=2, upto=1)
        k.box(x - 0.1 * s, c - 3.6, z - 4.6, x + s * 0.22, c + 3.6, z - 3.4, 'sov', 0.08, 0, axis='y', upto=0)
    for x in (x0 + 3.4, x1 - 3.4):
        k.box(x - 0.75, y1 + 0.2, z1 - 3.4, x + 0.75, y1 + 0.75, z1 - 0.8, 'steel', 0.1, 0, axis='z', upto=1); k.rod((x - 0.9, y1 + 0.62, z1 - 0.9), (x + 0.9, y1 + 0.62, z1 - 0.9), 0.24, 'steel', n=8, upto=0)


def feed145(k, y0, y1, z):
    """the run of belt from the box's mouth to the feed way, on a sheet tray with raised edges"""
    p = 1.62; n = int((y1 - y0) / p)
    for i in range(n):
        with k.at((-3.4, y0 + p * (i + 0.5), z)):
            with k.use(td=2.0): k.round_(C145, ('lacq', 'jacket'), upto=1, lite=True, n=8)
            for x in (1.4, 3.4): k.turn([(x - 0.4, 0.66), (x - 0.4, 0.78), (x + 0.4, 0.78), (x + 0.4, 0.66)], 'park', 8, upto=0, share=('ring145', 0))
            k.box(1.6, 0.45, -0.05, 3.0, p - 0.45, 0.55, 'park', 0, 0, upto=0, share=('tie145', 0))
    k.box(-4.6, y0 - 0.2, z - 1.15, 4.9, y1 + 0.6, z - 0.85, 'sov', 0.05, 0, axis='y', upto=2)
    for x in (-4.7, 4.75): k.box(x - 0.14, y0 - 0.2, z - 1.15, x + 0.14, y1 + 0.6, z + 0.5, 'sov', 0.05, 0, axis='y', upto=1)
    k.box(-3.4, y0, z - 0.8, 3.6, y1, z + 0.5 if k.lod == 2 else z - 0.7, 'lacq', 0, 0, axis='y', upto=2)


def toothed(k, a0, a1, n, r0, r1, dip, c0, c1, axis, upto, caps=(1, 1)):
    """toothed ring sector from a0 to a1 degrees, n teeth outside (pieces under 100 u round, so that every LOD has the same one chart)"""
    q = []
    for i, x in enumerate(np.linspace(a0, a1, n * 4 + 1)): t = np.radians(x); r = r1 if i % 4 in (1, 2) else r1 - dip; q.append((r * np.cos(t), r * np.sin(t)))
    inner = [(r0 * np.cos(t), r0 * np.sin(t)) for t in np.radians(np.linspace(a1, a0, max(4, n // 2)))]
    lo = [(r1 * np.cos(t), r1 * np.sin(t)) for t in np.radians(np.linspace(a0, a1, 7))] + [(r0 * np.cos(t), r0 * np.sin(t)) for t in np.radians(np.linspace(a1, a0, 7))]
    k.ext(q + inner, c0, c1, 'steel', axis, 0.05, caps=caps, lo=lo, upto=upto)


def sector(k):
    """toothed elevating arc on the left cheek"""
    for a in (118.0, 190.0): toothed(k, a, a + 72.0, 18, 10.8, 13.6, 0.75, 12.35, 13.05, 'y', 2)


CHEEK = [(-17.5, -14.6), (6.5, -14.6), (12.6, -12.0), (16.4, -4.6), (18.6, 5.2), (18.6, 10.4), (13.0, 14.6), (-8.0, 14.6), (-14.4, 12.4), (-17.5, 6.0)]


def zpu4_gun(k):
    """the elevating part: two cheeks that close round the pedestal head, two guns a side on saddles, belt boxes on shelves outboard, sight frame"""
    for s in (1, -1):
        with (k.mirror() if s < 0 else k.at()):
            with k.inst('side'):
                for z in GZ:
                    with k.at((0, GY, z)), k.inst('kpv'): kpv(k)
                with k.use(wear=1.15, rust=0.6):
                    # cheek with lightening holes, trunnion hub
                    k.ext(G.rounded(CHEEK, [1.5, 2, 2, 2, 1.4, 1.4, 2, 2, 2, 2], 2), 11.35, 12.15, 'sov', 'y', 0.15)
                    k.turn([(10.62, 0), (10.62, 2.9), (10.8, 3.2), (11.4, 3.2)], 'steel', 20, axis='y', upto=2)
                    k.turn([(12.05, 3.7), (12.5, 3.6), (12.7, 3.2), (12.7, 1.7), (13.6, 1.6), (13.6, 0)], 'sov', 18, axis='y', upto=1)
                    for i in range(6): a = i * np.pi / 3; k.bolt((2.55 * np.cos(a), 12.68, 2.55 * np.sin(a)), (0, 1, 0), 0.4, 0.28, 'steel', 'hex')
                    for x, z, r in ((8.6, 1.2, 2.5), (-11.8, -9.6, 2.2), (4.4, -10.0, 2.2), (4.6, 10.4, 2.0), (-6.2, 10.4, 2.0)):
                        k.turn([(12.05, r + 0.55), (12.4, r + 0.4), (12.4, r), (11.3, r - 0.05)], 'sov', 16, axis='y', c=(x, 0, z), upto=1)
                        k.turn([(12.17, r + 0.05), (12.17, 0)], 'void', 16, axis='y', c=(x, 0, z), upto=1); k.turn([(11.33, r + 0.05), (11.33, 0)][::-1], 'void', 16, axis='y', c=(x, 0, z), upto=1)
                    # saddles: a yoke under each gun fore and aft, with its clamp bolts
                    for z in GZ:
                        for x in (9.8, -14.6):
                            k.box(x - 1.7, 11.9, z - 6.3, x + 1.7, 20.6, z - 4.65 if x > 0 else z - 4.3, 'sov', 0.2, 0, axis='y')
                            k.box(x - 1.4, 19.75, z - 5.9, x + 1.4, 20.5, z - 1.4, 'sov', 0.2, 0, axis='z', upto=1); k.bolt((x, 20.5, z - 2.6), (0, 1, 0), 0.5, 0.36, 'steel', 'hex')
                            k.ext([(12.1, z - 6.1), (15.4, z - 6.1), (12.1, z - 9.4)], x - 0.3, x + 0.3, 'sov', 'x', 0.08, upto=1)
                    # shelves for the two boxes: bearers from the cheek's foot, posts, frame between the boxes
                    for x in (-9.2, 5.6):
                        k.pipe([(x, 12.0, -13.2), (x, 18.0, -15.4), (x, 22.4, -19.8), (x, 25.0, -20.6), (x, 37.2, -20.6)], 0, 'sov', steps=3, sec=G.rounded(G.rect(-1.1, -0.45, 1.1, 0.45), 0.2, 1), up=(0, 0, 1), upto=2)
                        for y in (23.0, 36.9): k.box(x - 0.9, y - 0.22, -20.9, x + 0.9, y + 0.22, -2.7, 'sov', 0.1, 0, axis='z', upto=2)
                    for y in (23.0, 36.9): k.box(-12.6, y - 0.55, -3.5, 9.0, y + 0.55, -2.65, 'sov', 0.12, 0, axis='x', upto=2)
                    k.box(-12.6, 23.0, -20.75, 9.0, 36.9, -20.25, 'sov', 0.12, 0, axis='x', upto=2)
                    # a stay from the upper shelf in to the cheek
                    for x in (-10.8, 7.2): k.rod((x, 12.0, -2.2), (x, 23.0, -3.0), 0.5, 'sov', n=8, upto=1)
                    # case chutes under the feed ways
                    for z in GZ: k.ext([(-3.0, z - 5.0), (4.6, z - 5.0), (7.6, z - 8.4), (0.8, z - 8.4)], 14.8, 19.2, 'sov', 'y', 0.15, upto=1)
                with k.use(wear=1.3, rust=0.55):
                    for z0, z1 in ((-2.6, 10.9), (-20.2, -6.7)):
                        with k.inst('box'): box145(k, -11.6, 8.0, 23.6, 36.2, z0, z1)
                for z in GZ:
                    with k.inst('feed'): feed145(k, 19.6, 23.7, z + 0.75)
                    k.box(-4.9, 23.2, z - 0.6, 5.2, 23.75, z + 1.7, 'void', 0, 0, axis='x', upto=1)
            # firing linkage: a rod joins the sears of the two guns and runs to the cheek
            with k.inst('link'), k.use(wear=1.3):
                k.pipe([(-22.4, 17.0, 3.4), (-23.4, 17.0, 1.2), (-23.4, 17.0, -11.4), (-22.4, 17.0, -13.4)], 0.32, 'steel', 8, steps=3, upto=1)
                k.pipe([(-23.4, 17.0, -4.0), (-22.0, 14.4, -4.0), (-17.6, 12.8, -3.0), (-15.8, 12.0, -2.4)], 0.3, 'steel', 8, steps=3, upto=1)
        # lettered panels on the boxes' outer faces: their own texels on every box, so the words are never mirrored
        with k.use(wear=1.0, rust=0.4):
            for z0 in (-2.6, -20.2): k.box(-9.2, s * 36.15, z0 + 2.2, 5.6, s * 36.32, z0 + 9.4, 'sov', 0.04, 0, axis='y', upto=1)
    with k.use(wear=1.25, rust=0.4): sector(k)
    with k.use(wear=1.2, rust=0.4):
        # beams between the cheeks: two ahead of the pedestal, one over its back
        for x, z, r in ((17.0, 7.6, 1.15), (14.6, -8.6, 1.0), (-12.5, 10.0, 0.9)):
            k.rod((x, -11.8, z), (x, 11.8, z), r, 'sov', n=14)
            for s in S_: k.turn([(-0.5, r), (-0.5, r + 0.75), (0.5, r + 0.75), (0.5, r)], 'sov', 14, axis='y', c=(x, s * 10.7, z), upto=1)
        # sight frame: two posts from the front beam, cross bar, ring with three circles and eight spokes (no rear bead: its post stood in the gunner's line of sight)
        zc = 28.0
        for s in S_:
            k.pipe([(17.0, s * 7.2, 8.2), (17.0, s * 7.2, 12.0), (17.0, s * 6.6, 17.0), (17.0, s * 5.6, 21.4)], 0.62, 'sov', 10, steps=3, upto=3)
            k.turn([(-0.8, 1.2), (-0.8, 1.9), (0.8, 1.9), (0.8, 1.2)], 'sov', 12, axis='y', c=(17.0, s * 7.2, 7.6), upto=1); k.bolt((17.0, s * 7.2, 9.4), (0, 0, 1), 0.4, 0.3, 'steel', 'hex')
        k.box(16.4, -6.4, 21.0, 17.6, 6.4, 22.0, 'sov', 0.2, axis='y', upto=3)
        with k.use(td=2.2, wear=0.9):
            for r, t, n in ((6.0, 0.24, 40), (4.0, 0.15, 30), (2.0, 0.15, 20)): k.torus(r, t, 'park', 'x', (17.0, 0, zc), n=n, m=(6, 5, 4, 3)[k.lod], upto=3 if n == 40 else 1)
            for i in range(8):
                a = i * np.pi / 4; c, s = np.cos(a), np.sin(a); k.rod((17.0, 0.5 * c, zc + 0.5 * s), (17.0, 6.0 * c, zc + 6.0 * s), 0.13, 'park', n=6, caps=False, upto=2)
            k.torus(0.5, 0.13, 'park', 'x', (17.0, 0, zc), n=12, m=(6, 5, 4, 3)[k.lod], upto=1)
        # stays from the cheeks to the sight bar
        for s in S_: k.rod((12.8, s * 11.8, 13.8), (16.6, s * 5.8, 21.3), 0.34, 'sov', n=8, upto=1)


# ---------------------------------------------------------------- the mount
def jack(k, p, crank):
    """screw jack: housing, column, foot plate and crank; p = (x, y), crank = its direction"""
    c3 = (p[0], p[1], 0)
    k.turn([(9.6, 1.2), (9.6, 2.4), (10.3, 2.8), (22.6, 2.8), (23.4, 2.3), (24.6, 2.1), (24.6, 0)], 'sov', 16, axis='z', c=c3); k.turn([(1.6, 1.35), (9.8, 1.35)], 'steel', 12, axis='z', c=c3, upto=2)
    k.turn([(12.2, 2.8), (12.2, 3.15), (13.2, 3.15), (13.2, 2.8)], 'sov', 16, axis='z', c=c3, upto=1)
    k.turn([(0.0, 0), (0.0, 7.0), (0.9, 7.1), (1.3, 6.4), (1.8, 2.8), (3.0, 2.3), (3.0, 1.3)], 'sov', 22, axis='z', c=c3)
    for i in range(4): a = np.radians(45 + 90 * i); k.bolt((p[0] + 5.6 * np.cos(a), p[1] + 5.6 * np.sin(a), 1.2), (0, 0, 1), 0.5, 0.35, 'steel', 'hex', upto=0)
    c, s = crank; k.rod((p[0], p[1], 24.4), (p[0], p[1], 26.4), 0.75, 'steel', n=8, bev=0.1, upto=1); k.pipe([(p[0], p[1], 25.8), (p[0] + 6.4 * c, p[1] + 6.4 * s, 25.8)], 0.42, 'steel', 8, steps=1, upto=1)
    k.rod((p[0] + 6.2 * c, p[1] + 6.2 * s, 25.5), (p[0] + 6.2 * c, p[1] + 6.2 * s, 29.2), 0.62, 'bakelite', n=10, bev=0.15, upto=1)


def handwheel(k, c, r=3.3):
    """cranked handwheel in the y-z plane, hub towards +x"""
    with k.at(c):
        k.torus(r, 0.36, 'park', 'x', (0, 0, 0), n=22, m=(6, 5, 4, 3)[k.lod], upto=2); k.rod((-0.7, 0, 0), (2.6, 0, 0), 0.72, 'steel', n=10, bev=0.12, upto=1)
        for i in range(3): a = np.radians(90 + 120 * i); k.pipe([(0, 0.6 * np.cos(a), 0.6 * np.sin(a)), (0, r * np.cos(a), r * np.sin(a))], 0.28, 'park', 7, steps=1, upto=1)
        k.rod((-0.2, 0, r), (-2.6, 0, r), 0.46, 'bakelite', n=10, bev=0.15, upto=1)


def seat(k):
    """seat pan with a low back on a sprung arm; the middle of the seat at the origin, its top 38 u over the ground"""
    k.ext(G.rounded(G.rect(-6.6, -6.4, 6.2, 6.4), 3.0, 4), 35.6, 36.4, 'sov', 'z', 0.2, upto=3)
    k.ext(G.rounded(G.rect(-6.0, -5.8, 5.6, 5.8), 2.8, 4), 36.3, 38.2, 'canvas', 'z', 0.8, upto=1)
    with k.at((-6.8, 0, 38.6), R('y', -9)):
        k.ext(G.rounded(G.rect(-5.4, 0, 5.4, 9.4), 2.2, 3), -0.9, -0.3, 'sov', 'x', 0.12, upto=3); k.ext(G.rounded(G.rect(-4.8, 0.6, 4.8, 8.8), 1.9, 3), -0.4, 1.1, 'canvas', 'x', 0.6, upto=1)
        for y in (-3.4, 3.4): k.bolt((-0.88, y, 7.0), (-1, 0, 0), 0.4, 0.25, 'steel', 'hex')
    for y in (-3.2, 3.2): k.pipe([(3.0, y, 35.4), (-5.6, y, 35.4), (-7.6, y, 36.4), (-8.0, y, 39.6)], 0, 'park', steps=3, sec=G.rect(-0.8, -0.24, 0.8, 0.24), up=(0, 1, 0), upto=1)
    k.turn([(30.4, 1.9), (33.2, 1.9), (33.4, 2.4), (35.4, 2.4), (35.4, 0)], 'park', 14, axis='z', upto=2)
    for i in range(3): k.torus(2.35, 0.3, 'steel', 'z', (0, 0, 31.4 + 0.8 * i), n=16, m=(5, 4, 3, 3)[k.lod], upto=0)


def carriage(k):
    # girders, cross members, decks
    for s in S_:
        with k.use(td=0.6): k.ext([(-62, 14.4), (-52, 13.0), (52, 13.0), (62, 14.4), (62, 19.4), (54, 20.6), (-54, 20.6), (-62, 19.4)], s * 11.4, s * 15.4, 'sov', 'y', 0.35)
        for x in np.arange(-54, 55, 12.0): k.bolt((x, s * 15.4, 18.8), (0, s, 0), 0.42, 0.28, 'sov', 'rivet')
    for x in (-60, -36, 36, 60):
        with k.use(td=0.5), k.inst('xm'): k.box(x - 1.7, -15.0, 13.8, x + 1.7, 15.0, 19.8, 'sov', 0.3, 0, axis='y', upto=2)
    for s in S_:
        k.ext(G.rounded([(s * 33, -15.6), (s * 57, -15.6), (s * 61, -9.0), (s * 61, 9.0), (s * 57, 15.6), (s * 33, 15.6)], 1.2, 2), 20.5, 21.3, 'sov', 'z', 0.2)
        for i in range(5): k.box(s * (36 + 5 * i) - 0.35, -13.4, 21.2, s * (36 + 5 * i) + 0.35, 13.4, 21.55, 'sov', 0.08, 0, axis='y', upto=0, share=('rib', 0))
    # towbar: A-frame, eye; the front jack stands inside it
    for s in S_: k.pipe([(59.0, s * 12.6, 16.6), (69.0, s * 7.4, 16.4), (80.0, s * 1.8, 16.0)], 1.35, 'sov', 12, steps=2)
    k.box(77.0, -3.0, 14.4, 82.6, 3.0, 17.6, 'sov', 0.4, axis='x', upto=2); k.torus(2.6, 0.75, 'park', 'z', (85.4, 0, 16.0), n=20, upto=2)
    # axles with torsion housings, four wheels
    for x in (-46.0, 46.0):
        with k.use(td=0.5), k.inst('axle'): k.rod((x, -31.0, 17.2), (x, 31.0, 17.2), 2.3, 'sov', n=14, upto=2)
        for s in S_:
            with (k.mirror() if s < 0 else k.at()), k.inst('wheel'):
                k.turn([(23.0, 2.3), (23.0, 3.4), (23.6, 3.8), (28.4, 3.8), (29.0, 3.4), (29.0, 0)], 'sov', 18, axis='y', c=(x, 0, 17.2), upto=2)
                k.ext(G.rounded([(x - 2.6, 14.6), (x + 2.6, 14.6), (x + 2.0, 20.4), (x - 2.0, 20.4)], 0.8, 2), 28.8, 31.4, 'sov', 'y', 0.25, upto=1)
                k.rod((x, 30.0, 17.6), (x, 34.0, 17.6), 2.0, 'steel', n=12, upto=1)
                with k.at((x, 37.0, 17.6)): P2.road_wheel(k, 14.4, 8.4, 7.9, 'sov', nuts=6, lugs=20, depth=0.75)
    # outriggers with the side jacks; jacks fore and aft
    for s in S_:
        with (k.mirror() if s < 0 else k.at()), k.inst('out'):
            k.pipe([(0, 22.0, 17.2), (0, 58.0, 17.2)], 0, 'sov', steps=1, sec=G.rounded(G.rect(-2.6, -2.9, 2.6, 2.9), 0.6, 1)); k.box(-4.4, 24.0, 13.6, 4.4, 30.0, 20.8, 'sov', 0.35, 0.6, axis='y', upto=2)
            k.rod((-5.2, 27.0, 17.2), (5.2, 27.0, 17.2), 0.8, 'steel', n=10, bev=0.12, upto=1)
            k.ext([(30.2, 20.0), (44.0, 20.0), (30.2, 23.4)], -0.4, 0.4, 'sov', 'x', 0.1, upto=1); jack(k, (0.0, 60.0), (0.77, -0.64))
    for x in (-69.0, 69.0):
        with k.inst('jackx'):
            k.box(*((-72.0, -4.6, 13.4, -61.0, 4.6, 20.4) if x < 0 else (61.0, -4.6, 13.4, 72.0, 4.6, 20.4)), 'sov', 0.4, 0.6, axis='x', upto=2)
            jack(k, (x, 0.0), (0.0, 1.0))
    # fixed base ring under the turntable
    k.turn([(12.4, 0), (12.4, 24.5), (13.2, 26.0), (14.6, 26.6), (20.4, 26.6), (21.2, 26.4), (21.2, 0)], 'sov', 40, axis='z')
    for i in range(20): a = np.radians(18 * i + 9); k.bolt((23.6 * np.cos(a), 23.6 * np.sin(a), 21.2), (0, 0, 1), 0.52, 0.4, 'steel', 'hex')


PLATFORM = [(-17.0, -14.0), (-17.0, 14.0), (-27.0, 23.0), (-46.0, 23.0), (-46.0, 6.4), (-31.0, 6.4), (-31.0, -6.4), (-46.0, -6.4), (-46.0, -23.0), (-27.0, -23.0)]


def zpu4_mount(k):
    """the carriage in its firing position: box girders between two axles, four wheels hung clear of the ground, screw jacks fore, aft and on both
    outriggers, fixed ring with the traverse gear, turntable, round pedestal, two seats with foot plates, spare boxes and tools on the decks"""
    with k.use(mud=12.0, wear=1.1, rust=0.6): carriage(k)
    with k.use(mud=0.0, wear=1.05, rust=0.45, dust=1.3):
        # traverse gear: an outer ring of teeth, then the turntable and pedestal in one turned piece with its bolts
        for i in range(4):
            with k.inst('gear'): toothed(k, 90.0 * i, 90.0 * i + 90.0, 15, 17.5, 20.6, 0.9, 21.2, 23.6, 'z', 3, (0, 1))
        k.turn([(23.6, 18.8), (25.6, 18.8), (26.0, 18.4), (26.0, 13.0), (27.4, 12.6), (31.0, 11.4), (40.0, 8.9), (46.0, 8.3), (57.6, 8.3), (58.6, 9.2), (60.0, 10.0), (60.4, 10.35), (71.2, 10.35), (71.8, 9.9), (72.8, 8.2), (73.6, 5.0), (73.9, 0)], 'sov', 36, axis='z')
        k.turn([(64.2, 10.3), (64.2, 10.55), (67.8, 10.55), (67.8, 10.3)], 'steel', 36, axis='z', upto=2)          # race for the trunnion rollers: they stay on it at every traverse
        for i in range(16): a = i * np.pi / 8; k.bolt((16.4 * np.cos(a), 16.4 * np.sin(a), 26.0), (0, 0, 1), 0.52, 0.42, 'steel', 'hex')
        for i in range(8): a = i * np.pi / 4 + 0.2; k.bolt((7.0 * np.cos(a), 7.0 * np.sin(a), 72.9), (0.5 * np.cos(a), 0.5 * np.sin(a), 1), 0.42, 0.3, 'steel', 'hex')
        for i in range(8):          # ribs up the pedestal
            with k.at((0, 0, 0), R('z', 22.5 + 45 * i)), k.inst('rib8'): k.ext([(10.6, 26.0), (16.0, 26.0), (15.2, 27.4), (9.4, 40.0), (8.6, 40.0)], -0.45, 0.45, 'sov', 'y', 0.1, upto=1)
        with k.at((0, 0, 0), R('z', 90)):
            k.ext(G.rounded(G.rect(-3.0, 46.0, 3.0, 55.0), 0.8, 2), 7.7, 8.65, 'sov', 'x', 0.12, upto=1)
            for y in (-2.3, 2.3):
                for z in (46.8, 54.2): k.bolt((8.62, y, z), (1, 0, 0), 0.3, 0.2, 'steel', 'screw')
        with k.at((0, 0, 0), R('z', -90)): k.box(8.1, -2.6, 48.4, 8.5, 2.6, 52.0, 'plate', 0.05, 0.1, axis='x', upto=1)
        # gearboxes and handwheels at the back of the pedestal: one for elevation, one for traverse
        for s in S_:
            with (k.mirror() if s < 0 else k.at()), k.inst('drive'):
                k.box(-11.4, 2.2, 41.4, -4.6, 7.2, 47.4, 'sov', 0.5, 0.8, axis='y', upto=2); k.rod((-13.4, 4.9, 44.4), (-9.0, 4.9, 44.4), 0.85, 'steel', n=12, bev=0.12, upto=1); handwheel(k, (-13.6, 4.9, 44.4))
                for y, z in ((3.0, 42.2), (6.4, 42.2), (3.0, 46.6), (6.4, 46.6)): k.bolt((-11.38, y, z), (-1, 0, 0), 0.3, 0.22, 'steel', 'hex')
                k.rod((-7.0, 5.4, 41.6), (-7.0, 5.4, 29.8), 0.62, 'steel', n=10, upto=1)
        # platform behind the turntable, foot plates, pedal, seats
        k.ext(G.rounded(PLATFORM, 1.6, 2), 26.0, 26.8, 'sov', 'z', 0.18, upto=3)
        for s in S_:
            with (k.mirror() if s < 0 else k.at()), k.inst('seatside'):
                for i in range(5): k.box(-43.5 + 5.4 * i, 8.6, 26.7, -42.9 + 5.4 * i, 20.6 if i < 4 else 14.6, 27.1, 'sov', 0.08, 0, axis='y', upto=0)
                k.box(-46.0, 9.0, 22.0, -18.0, 11.4, 26.2, 'sov', 0.2, 0, axis='x', upto=2); k.box(-46.0, 17.6, 22.0, -27.0, 19.6, 26.2, 'sov', 0.2, 0, axis='x', upto=2)
                k.box(-45.0, 9.4, 20.4, -41.0, 15.4, 22.2, 'sov', 0.2, 0, axis='y', upto=1)
                k.turn([(26.8, 3.4), (27.6, 3.4), (27.8, 2.4), (30.6, 2.0)], 'sov', 16, axis='z', c=(-38.0, 14.4, 0), upto=2)
                with k.at((-38.0, 14.4, 0.0)): seat(k)
                with k.at((-22.6, 11.6, 27.4), R('y', -22)):
                    k.box(-3.4, -2.6, 0, 3.4, 2.6, 0.6, 'sov', 0.15, 0.6, axis='z', upto=1)
                    for i in range(4): k.box(-2.8 + 1.8 * i, -2.2, 0.5, -2.4 + 1.8 * i, 2.2, 0.85, 'sov', 0.05, 0, axis='y', upto=0)
        k.pipe([(-24.6, 11.6, 27.0), (-20.0, 11.4, 28.2), (-15.4, 9.0, 29.6), (-11.0, 5.6, 31.0)], 0.34, 'steel', 8, steps=3, upto=1)
        # front deck: two spare boxes; rear deck: rolled canvas cover; tool lockers beside the ring; a level
        with k.use(wear=1.3, rust=0.55):
            for y in (-7.0, 7.4):
                with k.inst('spare'), k.at((46.6, y, 21.3)): box145(k, -9.8, 9.8, -6.3, 6.3, 0.0, 13.5)
        with k.use(wear=0.6):
            k.turn([(-13.2, 0), (-13.2, 2.6), (-12.6, 3.5), (12.6, 3.7), (13.2, 2.7), (13.2, 0)], 'canvas', 16, axis='y', c=(-54.5, 0, 24.6), upto=3)
            for y in (-7.0, 7.0): k.turn([(y - 0.5, 3.6), (y - 0.5, 3.95), (y + 0.5, 3.95), (y + 0.5, 3.6)], 'fibre', 16, axis='y', c=(-54.5, 0, 24.6), upto=1)
        for s in S_:
            k.box(22.6, s * 17.2, 21.0, 35.0, s * 23.6, 28.0, 'sov', 0.4, axis='x', upto=2); k.box(22.2, s * 16.9, 27.2, 35.4, s * 23.9, 28.8, 'sov', 0.3, axis='x', upto=1); k.box(24.0, s * 15.0, 19.4, 33.6, s * 23.0, 21.1, 'sov', 0.2, 0, axis='x', upto=2)
            for x in (25.6, 32.0): k.box(x - 0.6, s * 23.7, 25.8, x + 0.6, s * 24.3, 28.4, 'steel', 0.1, 0, axis='z', upto=0)
        k.box(24.6, -2.6, 13.8, 27.4, 2.6, 23.0, 'sov', 0.2, axis='z', upto=1); k.rod((26.0, -1.8, 23.1), (26.0, 1.8, 23.1), 0.5, 'vial', n=10, upto=0)


# lettering (p_guns2.S2 st=): the boxes' outer panels, left and right read the right way round
_L = ['14,5 ММ   Б-32', '150 ПАТР.  ЗПУ-4']
STENCIL = {'zpu4_gun': [dict(o=(4.6, 36.32, z + 4.0), u=(-12.8, 0, 0), v=(0, 0, 3.4), lines=_L, color=(0.74, 0.72, 0.62), t=0.7) for z in (-2.6, -20.2)]
                       + [dict(o=(-8.2, -36.32, z + 4.0), u=(12.8, 0, 0), v=(0, 0, 3.4), lines=_L, color=(0.74, 0.72, 0.62), t=0.7) for z in (-2.6, -20.2)]}


def specs():
    return {
        'zpu4_mount': P2.S2(zpu4_mount, 2048, hulls='fit', drop=BIG),
        'zpu4_gun': P2.S2(zpu4_gun, 2048, ground=None, hulls='fit', st=STENCIL, name='zpu4_gun', dynamic=True),
    }
