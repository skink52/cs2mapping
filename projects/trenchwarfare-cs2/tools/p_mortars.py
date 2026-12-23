"""The two trench mortars of mg_trenchwarfare, October 1917: the British 6-inch Newton (mortar_british) and the German 7.58 cm leichter
Minenwerfer n.A. (minenwerfer). Built with tw_gunkit (geometry, LODs) and tw_gunmat (materials). Muzzle +x, +z up, origin on the ground.
Dimensions, sources, pivots: design/trench_guns/README.md. AI-generated (Claude) for skink52, 22 Dec 2026.
"""
import math
import numpy as np
import geo
import tw_gunkit as G
import tw_gunmat as M

I = 1.016                                  # one inch in units (40 u = 1 m)
NAMES = ['mortar_british', 'minenwerfer']
LOD_T = [0.0, 45 / 16.0, 110 / 16.0, 240 / 16.0]     # modelio multiplies by 16: switches at about 650, 1,580 and 3,460 u at 1080p


def frame3(x, up):
    """rotation whose +x runs along x and whose +z lies as near to up as it can"""
    x = np.asarray(x, float); x = x / np.linalg.norm(x); y = np.cross(np.asarray(up, float), x); y /= np.linalg.norm(y); return np.stack([x, y, np.cross(x, y)], 1)


def is_barrel(m):
    """faces of the part that moves on firing (built under k.use(bar=1))"""
    return np.array([p.get('bar', 0) for p in m.parts])[m.FP] > 0


# ================================================================ 6-inch Newton
NEL = 62.0                                 # elevation shown (the weapon: 45 to 77 degrees)
ZB = -0.2 + 4 * I                           # top of the bed
NP = np.array([4.0, 0.0, ZB + 5.5 * I])    # centre of the barrel's ball end in the base cup: the pivot
ND = np.array([math.cos(math.radians(NEL)), 0, math.sin(math.radians(NEL))]); NU = np.array([-ND[2], 0, ND[0]])          # bore axis, and the barrel's upper / rear side
NL = 53.3 * I                              # ball centre to muzzle (57 in over all)


def turnbuckle(k, lug, eye, cage, wheel, top, up=(0, 0, 1)):
    """one guy: hook and rod from the barrel lug, a screw inside a tapered three-bar cage, hand wheel at the cage's wide end, fork on the bed eye.
    cage = its length, wheel = hand wheel radius, top = bar circle at the wide end"""
    lug, eye = np.asarray(lug, float), np.asarray(eye, float); d = lug - eye; L = np.linalg.norm(d)
    with k.at(eye, frame3(d, up)):
        k.turn([(-0.75, 0.0), (-0.75, 0.78), (0.75, 0.78), (0.75, 0.0)], 'iron', 12, axis='y', c=(0, 0, 0))                     # eye of the fork
        k.turn([(0.5, 0.45), (1.7, 0.62), (2.6, 0.95), (3.1, 0.95), (3.1, 0)], 'iron', 12)
        for a in (90, 210, 330):                                                                                                      # cage bars, forged flat
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); r0, r1 = 0.72, top
            k.pipe([(2.6, r0 * c, r0 * s), (cage - 1.3, r1 * c, r1 * s), (cage, r1 * c, r1 * s)], 0.3, 'dark', steps=1, sec=G.rounded(G.rect(-0.36, -0.2, 0.36, 0.2), 0.08, 1), up=(0, -s, c), caps=False)
        k.turn([(cage - 0.9, 0.75), (cage - 0.9, top + 0.32), (cage - 0.75, top + 0.42), (cage - 0.1, top + 0.42), (cage, top + 0.3), (cage, 0.9)], 'dark', 22)          # cage head
        # hand wheel = the nut: hub, rim, four spokes
        w = cage + 0.75
        k.turn([(cage + 0.05, 0.6), (cage + 0.05, 1.1), (w + 0.6, 1.1), (w + 0.75, 0.95), (w + 1.5, 0.95), (w + 1.6, 0.85), (w + 1.6, 0.5)], 'dark', 6, sa=30)
        with k.use(wear=1.6, hand=0.6):
            k.torus(wheel, 0.36, 'dark', axis='x', c=(w, 0, 0), n=20, m=(5, 4, 4, 3)[k.lod])
            for a in (45, 135, 225, 315): c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); k.rod((w, 0.9 * c, 0.9 * s), (w, wheel * c, wheel * s), 0.27, 'dark', r1=0.22, n=7, caps=False)
        k.turn([(cage * 0.42, 0), (cage * 0.42, 0.42), (cage * 0.42 + 0.12, 0.5), (L * 0.80, 0.5), (L * 0.80 + 0.1, 0.4)], 'thread', 9, upto=2)                                      # the screw, its lower end seen between the bars
        k.turn([(L * 0.80, 0.42), (L - 2.4, 0.42)], 'steel', 10, upto=2)
        k.turn([(0, 0.7), (L, 0.7)], 'dark', 12, upto=3 if k.lod == 3 else -1)          # far LOD only: the whole guy as one bar
        # hook over the clevis pin
        with k.at((L, 0, 0)):
            t = np.radians(np.linspace(180, -110, 9)); k.pipe([(-2.9, 0, 0), (-1.9, 0, 0)] + [(0.95 * math.cos(q), 0, 0.95 * math.sin(q)) for q in t], 0.4, 'steel', steps=1, n=8)


def eyebolt(k, p, r=0.8):
    """forged eye on a round flange let into the bed"""
    with k.at(p):
        k.turn([(0, 1.7), (0.3, 1.7), (0.42, 1.55), (0.42, 0.7), (0.95, 0.6)], 'iron', 14, axis='z')
        with k.at((0, 0, 1.75)):
            for s in (-1, 1):
                k.ext(G.rounded([(-0.95, -1.4), (0.95, -1.4), (0.8, 0.9), (-0.8, 0.9)], [0, 0, 0.78, 0.78], 3), s * 0.95 - 0.2, s * 0.95 + 0.2, 'iron', 'y', bev=0.08)
            k.rod((0, -1.6, 0), (0, 1.55, 0), 0.36, 'steel', n=9, bev=0.06); k.turn([(-1.75, 0), (-1.75, 0.62), (-1.35, 0.62), (-1.35, 0.3)], 'steel', 10, axis='y')


def newton(k):
    m_ = NP + ND * NL; k.par = dict(smear=0.5); k.q = 0.95
    I_ = I
    # ---- timber: three mud-sunk sleepers, a stop timber and the pickets that take the recoil
    for i, x in enumerate((-19.0, -3.0, 12.5)):
        with k.use(gx=0, gy=1, seed=3 + i, mud=3.0, smear=0.9, td=0.75, tone=0.3 * i - 0.3): k.box(x - 4.3, -26.5 + i * 1.2, -4.6, x + 4.3, 26.0 - (i % 2) * 1.7, -0.2, 'log', bev=0.45, corner=0.7)
    with k.use(gx=0, gy=1, seed=11, mud=4, smear=0.6, td=0.8): k.box(-29.7, -20, -3.5, -25.55, 19, 3.4, 'log', bev=0.4, corner=0.6)
    for i, (y, h) in enumerate(((-13.5, 9.8), (0.6, 8.6), (14.2, 10.4))):
        with k.use(gx=0, gz=1, seed=21 + i, mud=4), k.at((-31.8, y, -0.8), geo.rot('y', -3 + 3 * i) @ geo.rot('x', 4 - 5 * i)):
            k.turn([(-5, 1.9), (h - 0.35, 1.95), (h, 1.7), (h + 0.05, 0)], 'log', 12, axis='z', sa=40)
    # ---- the bed: eight oak planks on edge, drawn together by six through bolts
    x0, x1 = NP[0] - 29.1 * I_, NP[0] + 13.5 * I_; w = 4.15; g = 0.09
    for i in range(8):
        y = (i - 4) * w; e = 0.18 * math.sin(i * 2.7)
        with k.use(seed=30 + 3 * i, mud=2.6, smear=1.2, tone=0.25 * math.sin(i * 4.1), wear=1.3): k.box(x0 + e, y + g, -0.2, x1 + e * 0.8, y + w - g, ZB, 'oak', bev=0.22, corner=0.28)
    for i, f in enumerate((0.05, 0.16, 0.38, 0.61, 0.83, 0.95)):
        x = x0 + (x1 - x0) * f; z = -0.2 + (ZB + 0.2) * (0.36 if i in (0, 2, 4) else 0.66)
        for s in (-1, 1):
            with k.inst('bedbolt'), k.at((x, s * 16.55, z), geo.rot('z', 90 * s)), k.use(mud=5):
                k.turn([(-0.1, 1.15), (0.17, 1.12), (0.17, 0.3)], 'iron', 12); k.ext(G.ring(0.62, 6), 0.15, 0.62, 'iron', 'x', bev=0.1, caps=(0, 1)); k.turn([(0.6, 0.34), (0.92, 0.3), (0.92, 0)], 'iron', 6)
    # ---- cast-steel base: plate, ribs running up to the cup
    with k.at((NP[0], 0, ZB)), k.use(cast=0.8, smear=1.1):
        pl = G.rounded([(-17.6 * I_, -7.0), (-13.5 * I_, -10.2), (6.4 * I_, -10.2), (9.9 * I_, -6.4), (9.9 * I_, 6.4), (6.4 * I_, 10.2), (-13.5 * I_, 10.2), (-17.6 * I_, 7.0)], 1.0, 3)
        k.ext(pl, 0.0, 0.85, 'khaki', 'z', bev=0.2)
        rb = 4.0 * I_                                             # the ball end's radius
        t = np.radians(np.linspace(8, -62, 6)); cup = [(NP[2] - ZB + (rb + 0.1) * math.sin(q), (rb + 0.1) * math.cos(q)) for q in t]
        zt = cup[0][0]
        k.turn([(0.8, 7.6), (1.15, 7.1), (1.8, 6.6), (zt - 1.0, 5.75), (zt - 0.75, 5.95), (zt - 0.1, 5.95), (zt, 5.8), (zt, rb + 0.25)] + cup[:5] + [(cup[4][0], 0)], 'khaki', 26, axis='z')
        for a, L in ((180, 16.6), (152, 14.6), (208, 14.6), (118, 9.4), (242, 9.4), (90, 9.0), (270, 9.0), (52, 9.0), (308, 9.0), (20, 8.9), (340, 8.9)):
            with k.at((0, 0, 0), geo.rot('z', a)): k.ext([(5.3, 0.6), (L * I_, 0.6), (L * I_, 1.25), (6.0, zt - 1.1), (5.3, zt - 1.1)], -0.42, 0.42, 'khaki', 'y', bev=0.13, corner=0.15)
        for x, y in [(-15.9, 0.0 + 4.6 * s) for s in (-1, 1)] + [(-12.0, 8.4 * s) for s in (-1, 1)] + [(-5.6, 8.4 * s) for s in (-1, 1)] + [(5.2, 8.0 * s) for s in (-1, 1)] + [(8.6, 5.0 * s) for s in (-1, 1)]:
            with k.inst('basebolt'), k.at((x * I_, y * I_, 0.85)), k.use(smear=0.75):
                k.turn([(0, 0.95), (0.18, 0.93), (0.18, 0.3)], 'iron', 10, axis='z'); k.ext(G.ring(0.62, 6, 15), 0.15, 0.68, 'iron', 'z', bev=0.1, caps=(0, 1)); k.turn([(0.65, 0.33), (0.95, 0.3), (0.95, 0)], 'iron', 6, axis='z')
        # guide groove at the front of the cup: two cheeks that take the barrel's guide stud
        for s in (-1, 1): k.box(5.4, s * 0.62, zt - 2.6, 7.4, s * 1.35, zt + 0.55, 'khaki', bev=0.12)
    # ---- wire-rope carrying loops
    for x in (x0 + 6.9 * I_, x1 - 6.9 * I_):
        for s in (-1, 1):
            lean = 7 * s * (1 if x < 0 else -1)
            with k.at((x, s * 14.0, ZB), geo.rot('x', lean)), k.inst('loop'):
                h = 7.6 * I_; r = 1.7 * I_; k.pipe([(-r, 0, -0.2), (-r, 0, h * 0.40), (-r * 0.98, 0, h * 0.74), (-r * 0.6, 0, h * 0.95), (0, 0, h), (r * 0.6, 0, h * 0.95), (r * 0.98, 0, h * 0.74), (r, 0, h * 0.40), (r, 0, -0.2)], 0.36, 'wire', steps=2 if k.lod == 0 else 1, n=6 if k.lod == 0 else 7, caps=False)
                for q in (-1, 1): k.turn([(0, 1.0), (0.22, 1.0), (0.3, 0.9), (0.3, 0.55), (1.5, 0.55), (1.6, 0.42)], 'iron', 9, axis='z', c=(q * r, 0, 0))
    # ---- guys
    d_ring = 23.6 * I_; C = NP + ND * d_ring; old = k.par; k.par = dict(old, mud=7.0, smear=0.7)
    lr = C + NU * 5.75; eyebolt(k, (NP[0] - 25.4 * I_, 0, ZB)); turnbuckle(k, lr, (NP[0] - 25.4 * I_, 0, ZB + 1.75), 20.5, 3.3, 1.75, up=(1, 0, 1))
    for s in (-1, 1):
        l_ = C - NU * 1.2 + np.array([0, s * 6.1, 0]); e = np.array([NP[0] + 1.5, s * 13.0, ZB]); eyebolt(k, e); turnbuckle(k, l_, e + [0, 0, 1.75], 12.2, 2.75, 1.6, up=(1, 0, 0))
    k.par = old
    # ---- barrel
    R = np.stack([ND, [0, 1.0, 0], NU], 1)
    with k.use(bar=1, smear=0.3, mud=5.5, sx=m_[0], sy=m_[1], sz=m_[2], sr=15.0), k.at(NP, R):
        rb = 4.0 * I_; q = np.radians(np.linspace(-90, -4, 8)); ball = [(rb * math.sin(a), rb * math.cos(a)) for a in q]
        step = 31.6 * I_
        # breech half: the ball polished by the cup, tapering to the step; then the thinner tube and the muzzle ring
        with k.use(wear=1.5, rust=0.4): k.turn([(-rb, 0)] + ball[1:] + [(0.9, rb)], 'steel', 28)
        with k.use(wear=1.7, heat=0.3):
            k.turn([(0.9, rb), (1.05, rb + 0.02), (10.4 * I_, rb * 0.985), (12.6 * I_, 3.83 * I_), (step - 0.35, 3.74 * I_), (step - 0.1, 3.68 * I_), (step, 3.56 * I_), (step + 4.6 * I_, 3.55 * I_)], 'khaki', 30)
            k.turn([(step + 4.6 * I_, 3.55 * I_), (NL - 2.0 * I_, 3.52 * I_), (NL - 1.85 * I_, 3.62 * I_), (NL - 1.75 * I_, 3.92 * I_), (NL - 1.55 * I_, 4.02 * I_), (NL - 0.4 * I_, 4.02 * I_), (NL - 0.12 * I_, 3.9 * I_)], 'khaki', 44)
            k.turn([(NL - 0.12 * I_, 3.9 * I_), (NL, 3.76 * I_), (NL, 3.32 * I_), (NL - 0.22, 3.12 * I_)], 'dark', 44)
        with k.use(soot=0.55): k.turn([(NL - 0.22, 3.12 * I_), (NL - 7.0, 3.1 * I_)], 'bore', 36)
        with k.use(soot=0.92, td=0.4): k.turn([(NL - 7.0, 3.1 * I_), (NL - 26, 3.1 * I_), (NL - 26, 0)], 'bore', 36)
        # ring for the guys: two halves bolted at the sides, a square lug behind, a clevis each side
        d = d_ring
        for a in (0, 180): k.turn([(d - 1.35, 3.76 * I_), (d - 1.35, 4.35), (d - 1.2, 4.5), (d + 1.2, 4.5), (d + 1.35, 4.35), (d + 1.35, 3.74 * I_)], 'dark', 26, a0=a + 5, a1=a + 175, sa=50, upto=3)
        for s in (-1, 1):
            for h in (-0.42, 0.42): k.box(d - 1.2, s * 3.9, h - 0.3, d + 1.2, s * 5.7, h + 0.3, 'dark', bev=0.1)          # the joint's flanges ...
            with k.at((d, s * 5.05, 0)):
                for x in (-0.68, 0.68): k.bolt((x, 0, 0.72), (0, 0, 1), r=0.42, h=0.4, mat='iron'); k.bolt((x, 0, -0.72), (0, 0, -1), r=0.42, h=0.4, mat='iron')
            with k.at((d, 0, -1.2)):                                                                                              # ... and the side clevis
                for x in (-0.72, 0.72): k.ext(G.rounded([(s * 3.7, -1.0), (s * 6.1, -1.0), (s * 6.1, 1.0), (s * 3.7, 1.0)], [0.1, 0.9, 0.9, 0.1], 3), x - 0.24, x + 0.24, 'dark', 'x', bev=0.08)
                k.rod((-1.35, s * 6.1, 0), (1.3, s * 6.1, 0), 0.36, 'steel', n=9, bev=0.06)
        with k.at((d, 0, 0)):
            for y in (-0.72, 0.72): k.ext(G.rounded([(-1.1, 4.2), (1.1, 4.2), (1.0, 6.8), (-1.0, 6.8)], [0, 0, 0.9, 0.9], 3), y - 0.26, y + 0.26, 'dark', 'y', bev=0.08)
            k.rod((0, -1.45, 5.75), (0, 1.35, 5.75), 0.38, 'steel', n=9, bev=0.06); k.turn([(-1.6, 0), (-1.6, 0.66), (-1.2, 0.66), (-1.2, 0.3)], 'steel', 10, axis='y', c=(0, 0, 5.75))
        # misfire plug in a boss low on the rear side, on its chain
        with k.at((2.2, 0, 0), geo.rot('y', -62)):
            k.turn([(3.2, 1.55), (5.0, 1.42), (5.15, 1.3), (5.15, 0.7)], 'khaki', 16); k.ext(G.ring(1.12, 6), 5.15, 6.2, 'dark', 'x', bev=0.14); k.turn([(6.2, 0.62), (7.1, 0.62), (7.25, 0.5), (7.25, 0)], 'dark', 12)
            k.rod((6.7, -1.9, 0), (6.7, 1.9, 0), 0.24, 'dark', n=8, bev=0.05)
        k.box(-0.6, -0.5, -5.55, 1.3, 0.5, -3.7, 'khaki', bev=0.12)                                                              # guide stud
        clinometer(k, step)


def clinometer(k, step):
    """the sight: two steel bands round the barrel, a bracket on the crew's side, the graduated quadrant and its bubble carrier (barrel frame)"""
    r = 3.55 * I
    for x in (step + 0.9, step + 3.5):
        k.turn([(x - 0.42, r - 0.05), (x - 0.42, r + 0.17), (x + 0.42, r + 0.17), (x + 0.42, r - 0.05)], 'steel', 26)
        for s in (-1, 1): k.box(x - 0.4, s * 0.12, -r - 1.15, x + 0.4, s * 0.42, -r + 0.05, 'steel', bev=0.06)          # clamp ears below
        k.rod((x, -1.15, -r - 0.65), (x, 0.95, -r - 0.65), 0.2, 'steel', n=8, bev=0.04); k.torus(0.62, 0.14, 'steel', axis='x', c=(x, -1.6, -r - 0.65), n=9, m=(5, 4, 3, 3)[k.lod])
    k.box(step + 0.3, -0.95, r + 0.1, step + 4.1, 0.95, r + 0.75, 'dark', bev=0.14)
    q0 = NP + np.stack([ND, [0, 1.0, 0], NU], 1) @ np.array([step + 2.2, 0, r + 0.75])          # upright whatever the elevation shown: the quadrant hangs true
    with k.at((step + 2.2, 0, r + 0.75), geo.rot('y', -(90 - NEL))):
        cz = 1.2; ro, ri = 4.3, 3.15; P_ = lambda a, q: (-q * math.sin(math.radians(a)), cz + q * math.cos(math.radians(a)))
        with k.use(cx=q0[0], cz=q0[2] + cz, step=5.0, smear=0.0): k.ext([P_(a, ro) for a in np.linspace(-14, 104, 15)] + [P_(a, ri) for a in np.linspace(104, -14, 13)], -0.13, 0.13, 'scale', 'y', bev=0.04)
        k.ext(G.rounded([(-0.7, -0.5), (0.8, -0.5), (0.75, cz + 0.3), P_(-12, ri + 0.15), P_(6, ri + 0.15), (-0.55, cz + 0.55), P_(84, ri + 0.15), P_(102, ri + 0.15), (-0.7, cz - 0.6)], 0.15, 2), -0.2, 0.2, 'brass', 'y', bev=0.05)
        with k.at((0, 0, cz)):
            k.turn([(-0.62, 0), (-0.62, 0.42), (-0.52, 0.5), (0.52, 0.5), (0.62, 0.42), (0.62, 0)], 'steel', 14, axis='y')
            with k.at((0, 0, 0), geo.rot('y', -50)):          # the carrier straddles the arc; its long bubble is square to it, the cross bubble beside
                for s in (-1, 1): k.ext(G.rounded([(-0.42, -0.45), (0.42, -0.45), (0.26, 4.75), (-0.26, 4.75)], 0.2, 2), s * 0.36 - 0.09, s * 0.36 + 0.09, 'brass', 'y', bev=0.04)
                k.box(-1.45, -0.5, 4.6, 1.45, 0.5, 4.85, 'brass', bev=0.06)
                k.turn([(-1.4, 0), (-1.4, 0.40), (-0.85, 0.44), (-0.85, 0.33)], 'brass', 12, c=(0, 0, 5.2)); k.turn([(0.85, 0.33), (0.85, 0.44), (1.4, 0.40), (1.4, 0)], 'brass', 12, c=(0, 0, 5.2)); k.rod((-0.86, 0, 5.2), (0.86, 0, 5.2), 0.30, 'vial', n=10, caps=False)
                k.ext(G.rounded([(-0.35, 4.6), (0.35, 4.6), (0.35, 5.35), (-0.35, 5.35)], 0.15, 2), 0.5, 0.75, 'brass', 'y', bev=0.04); k.rod((0, 0.75, 5.0), (0, 1.9, 5.0), 0.26, 'vial', n=9, caps=False); k.turn([(1.85, 0.26), (1.85, 0.36), (2.1, 0.36), (2.1, 0)], 'brass', 10, axis='y', c=(0, 0, 5.0))


def newton_marks():
    R = np.stack([ND, [0, 1.0, 0], NU], 1); P = lambda x, y, z: NP + R @ np.array([x, y, z], float); d = lambda *v: R @ np.array(v, float)
    r = 3.78 * I
    return [M.mark(P(15.2 * I, 2.4, r), d(0, -4.8, 0), d(4.4, 0, 0), ['^', 'T.M. 6 IN. MK I', 'No 1184', '1917'], (0.75, 0.62, 0.62, 0.55), (0.10, 0.095, 0.075), t=0.9),
            M.mark((NP[0] - 16 * I, 5.2, ZB + 0.85), (0, -10.4, 0), (1.5, 0, 0), ['^  6 IN. T.M.   BASE MK I'], (0.7,), (0.10, 0.095, 0.075))]


# ================================================================ 7.58 cm leichter Minenwerfer n.A.
MEL = 50.0; S_ = 0.072                      # elevation; one millimetre of the real gun in units: 1.8 times life size (old height, pivot and footprint are kept)
MP = np.array([0.0, 0.0, 29.4]); MD = np.array([math.cos(math.radians(MEL)), 0, math.sin(math.radians(MEL))]); MU = np.array([-MD[2], 0, MD[0]])      # a point on the bore axis (the pivot dyn_models.py uses), the axis, its upper side
MZ = 35.7                                   # muzzle, along the axis from MP. Everything on the gun is placed in mm back from it
ZT = 10.4                                   # top of the timber platform
mt = lambda mm: MZ - mm * S_               # mm behind the muzzle -> axis coordinate


def dplate(r, back, half, rc=2.4, n=22, f=0.0):
    """outline of the base plate: round in front, straight sides running in to a straight rear edge"""
    a = np.radians(np.linspace(-104, 104, n)); c = [((r - f) * math.cos(q), (r - f) * math.sin(q)) for q in a]
    return np.vstack([np.array(c), G.rounded([(c[-1][0], c[-1][1]), (-back + f, half - f), (-back + f, -half + f), (c[0][0], c[0][1])], [0, rc, rc, 0], 3)[1:-1]])


def grab(k, p, d, w, out, r=0.42, h=0.0, mat='dark'):
    """a carrying handle: bent bar of width w standing `out` off its two riveted feet. p centre, d outward, h lift of the grip"""
    d = np.asarray(d, float) / np.linalg.norm(d); s = np.cross([0, 0, 1.0], d) if abs(d[2]) < 0.9 else np.array([0, 1.0, 0]); s /= np.linalg.norm(s); u = np.cross(d, s)
    with k.at(p, np.stack([d, s, u], 1)):
        k.pipe([(0.1, -w, 0), (out * 0.55, -w, h * 0.3), (out * 0.95, -w * 0.86, h), (out, -w * 0.6, h), (out, 0, h), (out, w * 0.6, h), (out * 0.95, w * 0.86, h), (out * 0.55, w, h * 0.3), (0.1, w, 0)], r, mat, steps=1, n=7, caps=False)
        for q in (-1, 1):
            k.box(-0.1, q * w - 1.25, -0.8, 0.3, q * w + 1.25, 0.8, mat, bev=0.08, corner=0.3)
            k.bolt((0.3, q * (w + 0.8), 0), (1, 0, 0), r=0.27, h=0.2, mat='iron', kind='rivet')


def wheel4(k, r, mat='dark', w=0.8, spokes=4):
    """hand wheel round the x axis at the origin: rim, flat tapered spokes, hub"""
    k.torus(r, 0.075 * r + 0.1, mat, axis='x', n=20, m=(5, 4, 4, 3)[k.lod]); k.turn([(-w, 0.5), (-w, 0.17 * r + 0.2), (w * 0.8, 0.17 * r + 0.2), (w * 0.95, 0.15 * r), (w * 0.95, 0)], mat, 12)
    for i in range(spokes):
        with k.at((0, 0, 0), geo.rot('x', 360 / spokes * i + 20)): k.ext([(-0.13 * r, 0.1 * r), (0.13 * r, 0.1 * r), (0.085 * r, r * 0.97), (-0.085 * r, r * 0.97)], -0.17, 0.17, mat, 'x', bev=0.06)


def minenwerfer(k):
    mz = MP + MD * MZ; k.par = dict(smear=0.5); k.q = 0.84
    # ---- timber platform, two courses of sleepers
    for i, y in enumerate((-23.6, -7.9, 7.9, 23.6)):
        with k.use(gx=1, seed=60 + i, mud=5.0, smear=0.5, td=0.7): k.box(-29.6 + 0.6 * (i % 2), y - 4.6, -2.0, 29.4 - 0.5 * (i % 3), y + 4.6, 5.2, 'log', bev=0.35, corner=0.5)
    for i in range(6):
        x = -25.2 + i * 10.05; e = 0.7 * math.sin(i * 2.3)
        with k.use(gx=0, gy=1, seed=70 + 2 * i, mud=3.4, smear=1.05, tone=0.3 * math.sin(i * 3.7), td=0.85): k.box(x - 4.8, -29.7 + e, 5.2, x + 4.8, 29.6 + e * 0.7, ZT, 'log', bev=0.3, corner=0.45)
        for s in (-1, 1):
            with k.inst('dog'): k.turn([(0, 0.75), (0.16, 0.7), (0.22, 0.45), (0.22, 0)], 'iron', 8, axis='z', c=(x + 1.2 * s, s * 25.0 + e, ZT))
    # ---- base plate: pressed D-shaped plate with a turned-down edge, a raised race and a dished floor
    R = 27.4; zp = ZT + 4.3
    with k.use(mud=0, smear=0.95, wear=0.8, rust=0.25), k.fine(0.32):
        k.ext(dplate(R, 28.2, 23.0), ZT + 0.05, zp, 'plate', 'z', bev=0.5, caps=(0, 1), sa=40)
        k.turn([(zp - 0.05, 25.4), (zp + 0.75, 24.9), (zp + 0.95, 24.6), (zp + 0.95, 22.7), (zp + 0.75, 22.4), (zp + 0.02, 21.9), (zp + 0.02, 21.2), (zp + 0.35, 20.8), (zp + 0.4, 20.4), (zp + 0.1, 19.0), (zp + 0.02, 0)], 'plate', 40, axis='z', sa=35)          # race, groove, dished floor
    for a in range(20, 360, 40):
        with k.inst('plug'): k.turn([(zp, 0.8), (zp + 0.22, 0.72), (zp + 0.3, 0.45), (zp + 0.3, 0)], 'iron', 10, axis='z', c=(17.6 * math.cos(math.radians(a)), 17.6 * math.sin(math.radians(a)), 0.02))
    for a in (33, 78, -33, -78): q = math.radians(a); d = np.array([math.cos(q), math.sin(q), 0]); grab(k, d * (R - 0.05) + [0, 0, ZT + 2.3], d, 4.0, 3.3, h=0.5)
    for s in (-1, 1):
        grab(k, (-14.5, s * 23.6, zp), (0, 0, 1), 2.6, 2.3)
        # stub axles for the travelling wheels
        with k.at((-7.0, s * 26.6, ZT + 2.2), geo.rot('z', 90 * s)):
            k.box(-0.1, -2.5, -1.7, 0.9, 2.5, 1.7, 'dark', bev=0.15, corner=0.4)
            k.turn([(0.8, 1.6), (1.4, 1.2), (1.6, 1.1), (4.0, 1.1), (4.2, 0.9), (4.2, 0)], 'steel', 14)
            for y in (-1.8, 1.8):
                for z in (-1.0, 1.0): k.bolt((0.9, y, z), (1, 0, 0), r=0.32, h=0.25, mat='iron', kind='rivet')
        # hinges for the drag poles at the rear corners
        with k.at((-24.4, s * 15.5, zp)):
            k.box(-2.4, -2.9, -0.05, 2.0, 2.9, 0.45, 'dark', bev=0.1, corner=0.4)
            for y in (-1.5, 1.5): k.ext(G.rounded([(-1.1, 0.3), (1.1, 0.3), (0.95, 2.9), (-0.95, 2.9)], [0, 0, 0.9, 0.9], 2), y - 0.35, y + 0.35, 'dark', 'y', bev=0.08)
            k.rod((0, -2.4, 1.95), (0, 2.5, 1.95), 0.42, 'steel', n=9, bev=0.08); k.pipe([(0, 2.45, 1.95), (0.1, 3.1, 1.7), (0.3, 3.2, 0.9), (0.5, 3.1, 0.35)], 0.16, 'steel', steps=1, n=5)
            for x, y in ((-1.8, 2.3), (-1.8, -2.3), (1.4, 2.3), (1.4, -2.3)): k.bolt((x, y, 0.45), (0, 0, 1), r=0.34, h=0.26, mat='iron', kind='rivet')
    with k.at((-26.0, 0, zp)): k.box(-1.1, -1.9, 0, 1.1, 1.9, 0.35, 'dark', bev=0.08); k.torus(0.95, 0.26, 'steel', axis='y', c=(0, 0, 1.1), n=12)
    # ---- turntable: oval casting with raised flanges, bearing cheeks behind, the gear bracket in front
    tr = MP + MD * mt(607); z0 = zp + 0.1          # tr = trunnion axis
    side = [(-14.5, 6.5), (-11.5, 10.0), (-6.0, 11.4), (1.0, 10.8), (8.0, 8.6), (15.5, 6.0), (24.5, 5.0)]; ov = [(x, y) for x, y in side] + [(x, -y) for x, y in side[::-1]]
    with k.use(smear=0.8, cast=0.6, wear=1.3):
        k.ext(G.rounded(ov, 2.0, 2), z0, z0 + 0.95, 'feld', 'z', bev=0.2)
        for s in (-1, 1):
            k.pipe([(x, s * (y - 0.5), z0 + 1.2) for x, y in side[1:]], 0.5, 'feld', steps=2, sec=[(-0.4, -0.5), (0.4, -0.5), (0.4, 0.7), (-0.4, 0.7)], up=(0, 0, 1))
            # bearing cheek: a triangular web up to a capped bearing
            h = tr[2] - z0
            with k.at((0, 0, z0)): k.ext(G.rounded([(tr[0] - 5.8, 0.6), (tr[0] + 6.8, 0.6), (tr[0] + 2.1, h + 0.2), (tr[0] + 1.6, h + 2.0), (tr[0] - 1.6, h + 2.0), (tr[0] - 2.1, h + 0.2)], [0.3, 0.3, 0.8, 1.1, 1.1, 0.8], 2), s * 9.9 - 0.7, s * 9.9 + 0.7, 'feld', 'y', bev=0.16)
            k.turn([(-1.25, 1.2), (-1.25, 2.05), (1.25, 2.05), (1.25, 1.2)], 'feld', 18, axis='y', c=(tr[0], s * 9.9, tr[2]))
            for x in (-4.2, 4.6): k.bolt((tr[0] + x, s * 8.2, z0 + 0.95), (0, 0, 1), r=0.5, h=0.45, mat='iron')
        for y in (-3.6, 3.6): k.box(-5.6, y - 0.3, z0 + 0.9, 13.0, y + 0.3, z0 + 1.7, 'feld', bev=0.1, upto=1)          # floor ribs
    for i, y in enumerate((-6.6, 0.0)):                                   # maker's and range plates between the arms
        k.box(-12.0 + 2.2 * i, y + 0.9, z0 + 0.93, -7.6 + 2.2 * i, y + 5.7, z0 + 1.05, 'zinc', bev=0.03, axis='z', corner=0.3, upto=1)
        for x in (-11.5, -8.1):
            for q in (1.4, 5.2): k.bolt((x + 2.2 * i, y + q, z0 + 1.05), (0, 0, 1), r=0.22, h=0.14, mat='iron', kind='rivet')
    # ---- elevating gear: pot with the nut, big wheel left (elevation), small wheel right (traverse), leather boot over the screw
    e0 = np.array([23.2, 0, z0 + 6.6]); e1 = MP + MD * mt(275) - MU * 5.0; d = e1 - e0; L = np.linalg.norm(d)
    with k.use(cast=0.5, wear=1.3, smear=0.5):
        for s in (-1, 1): k.ext(G.rounded([(19.2, z0 + 0.8), (27.0, z0 + 0.8), (24.8, z0 + 8.0), (21.6, z0 + 8.0)], [0.2, 0.2, 1.5, 1.5], 3), s * 4.1 - 0.7, s * 4.1 + 0.7, 'feld', 'y', bev=0.15)
        k.box(18.8, -5.0, z0 + 0.7, 27.4, 5.0, z0 + 1.5, 'feld', bev=0.15, corner=0.5)
        with k.at(e0, frame3(d, (1, 0, 0))): k.turn([(-6.0, 0), (-6.0, 1.3), (-5.6, 1.6), (-1.2, 2.7), (-0.6, 3.05), (1.6, 3.05), (1.9, 2.85), (2.2, 2.3), (2.2, 1.0)], 'feld', 22)
    with k.at(e0, frame3(d, (1, 0, 0))):
        n_ = 13; b0, b1 = 2.2, L - 4.6; pr = [(b0, 1.55)]
        for i in range(n_): a = b0 + (b1 - b0) * i / n_; st = (b1 - b0) / n_; pr += [(a + st * 0.5, 1.78 - 0.03 * i), (a + st, 1.58 - 0.03 * i)]
        k.turn(pr, 'cord', 14, sa=70); k.turn([(b1 - 0.1, 1.45), (b1 + 0.1, 1.55), (b1 + 0.6, 1.55), (b1 + 0.7, 1.0)], 'steel', 14)
        k.turn([(b1, 0.95), (L - 0.4, 0.95)], 'steel', 12); k.turn([(-1.3, 0), (-1.3, 1.35), (1.3, 1.35), (1.3, 0)], 'steel', 14, axis='y', c=(L, 0, 0))
    with k.use(wear=1.7, hand=0.5):
        for s, r, y1 in ((1, 5.0, 10.6), (-1, 3.2, 8.8)):
            with k.at((e0[0], 0, e0[2]), geo.rot('z', 90 * s)):
                k.turn([(2.6, 1.5), (4.9, 1.45), (5.1, 1.2), (6.0, 1.15), (6.1, 0.75), (y1, 0.7)], 'dark', 12)
                with k.at((y1, 0, 0)):
                    wheel4(k, r, spokes=4 if s > 0 else 3)
                    if s > 0: k.turn([(0.4, 0.3), (0.5, 0.42), (3.3, 0.62), (3.7, 0.5), (3.8, 0)], 'grip', 10, c=(0, r * 0.72, r * 0.68))
    # ---- the gun, in its own frame: x along the bore from MP, z = upper side
    Rg = np.stack([MD, [0, 1.0, 0], MU], 1); T = mt(607)
    with k.at(MP, Rg):
        ys, zs, rs = 6.15, 0.35, 2.2; zt, rt = 6.6, 2.62
        with k.use(cast=0.5, wear=1.4, smear=0.25):
            # cradle: sleeve round the tube with two rings, lobes to the buffers, saddle for the recuperator
            k.turn([(mt(372), 3.55), (mt(372), 4.35), (mt(366), 4.5), (mt(345), 4.5), (mt(338), 4.1), (mt(212), 4.05), (mt(206), 4.45), (mt(186), 4.5), (mt(180), 4.35), (mt(180), 3.55)], 'feld', 26)
            for a, b in ((372, 338), (214, 180)):
                for s in (-1, 1):
                    k.turn([(mt(a), rs + 0.05), (mt(a), rs + 0.62), (mt(a) + 0.2, rs + 0.75), (mt(b) - 0.2, rs + 0.75), (mt(b), rs + 0.62), (mt(b), rs + 0.05)], 'feld', 18, c=(0, s * ys, zs))
                    k.ext(G.rounded([(s * 2.6, zs + 2.5), (s * 5.4, zs + 2.6), (s * 5.4, zs - 2.6), (s * 2.6, zs - 2.9)], 0.3, 1), mt(a) + 0.25, mt(b) - 0.25, 'feld', 'x', bev=0.15)
                k.ext(G.rounded([(-3.6, 1.8), (3.6, 1.8), (2.3, zt - 1.2), (-2.3, zt - 1.2)], 0.4, 2), mt(a) + 0.2, mt(b) - 0.2, 'feld', 'x', bev=0.2)
            k.ext(G.rounded([(-1.3, 3.2), (1.3, 3.2), (1.6, zt - 1.6), (-1.6, zt - 1.6)], 0.2, 1), mt(340), mt(212), 'feld', 'x', bev=0.12)          # web under the recuperator
            k.turn([(mt(205), rt + 0.0), (mt(205), rt + 0.42), (mt(201), rt + 0.52), (mt(170), rt + 0.52), (mt(166), rt + 0.42), (mt(166), rt)], 'feld', 22, c=(0, 0, zt))
            # fork arms: ribbed castings from the rear ring down to the trunnions
            for s in (-1, 1):
                y0, y1 = s * 6.3, s * 7.6
                with k.at((mt(360), y0, zs), frame3((T - mt(360), y1 - y0, -zs), (0, 0, 1))):
                    La = float(np.linalg.norm([T - mt(360), y1 - y0, zs]))
                    k.ext(G.rounded([(-0.6, -2.7), (3.0, -2.6), (La, -1.7), (La, 1.7), (3.0, 2.6), (-0.6, 2.7)], [0.3, 1, 0.2, 0.2, 1, 0.3], 2), -0.42, 0.42, 'feld', 'y', bev=0.1)
                    for z0_, z1_ in ((2.35, 1.55), (-2.35, -1.55)): k.pipe([(-0.4, 0, z0_ + 0.1 * np.sign(z0_)), (3.0, 0, z0_), (La - 0.6, 0, z1_)], 0.4, 'feld', steps=1, sec=G.rounded(G.rect(-1.25, -0.34, 1.25, 0.34), 0.12, 1), up=(0, 0, 1))
                k.turn([(-1.5, 1.3), (-1.5, 2.15), (-1.35, 2.3), (1.35, 2.3), (1.5, 2.15), (1.5, 1.3)], 'feld', 20, axis='y', c=(T, y1, 0))
                with k.at((0, 0, zs)): k.ext(G.rounded([(mt(364), s * 3.5), (mt(364), s * 6.3), (mt(505), s * 7.0), (mt(478), s * 6.0), (mt(425), s * 4.75)], [0, 0, 0.2, 1.5, 3.0], 3), -0.4, 0.4, 'feld', 'z', bev=0.1)          # web from the sleeve to the arm
            # lug for the elevating screw
            for s in (-1, 1): k.ext(G.rounded([(mt(275) - 1.7, -3.7), (mt(275) + 1.7, -3.7), (mt(275) + 1.2, -6.4), (mt(275) - 1.2, -6.4)], [0, 0, 1.1, 1.1], 3), s * 1.95 - 0.4, s * 1.95 + 0.4, 'feld', 'y', bev=0.1)
            k.rod((mt(275), -2.9, -5.0), (mt(275), 2.8, -5.0), 0.55, 'steel', n=10, bev=0.1)
        # buffers: turned cylinders with screwed heads, hexagon and filling plug
        with k.use(wear=1.5, smear=0.12):
            for s in (-1, 1):
                k.turn([(mt(384), 1.2), (mt(384), rs - 0.25), (mt(380), rs), (mt(120), rs), (mt(119), rs - 0.12), (mt(116), rs - 0.12), (mt(115), rs + 0.08), (mt(104), rs + 0.08), (mt(101), rs - 0.15), (mt(101), 0)], 'feld', 22, c=(0, s * ys, zs))
                with k.at((mt(101), s * ys, zs)): k.ext(G.ring(1.2, 6), 0, 0.75, 'dark', 'x', bev=0.14, caps=(0, 1)); k.turn([(0.7, 0.75), (1.0, 0.72), (1.1, 0.55), (1.1, 0.0)], 'dark', 10); k.ext(G.ring(0.45, 4, 45), 1.05, 1.75, 'steel', 'x', bev=0.08, caps=(0, 1))
                k.turn([(mt(192), rs + 0.06), (mt(192), rs + 0.55), (mt(174), rs + 0.55), (mt(172), rs + 0.4), (mt(172), rs)], 'dark', 18, c=(0, s * ys, zs))          # locking collar
            # recuperator on top, its rod tied to the tube's yoke
            k.turn([(mt(409), 1.1), (mt(409), rt - 0.5), (mt(404), rt - 0.1), (mt(398), rt), (mt(142), rt), (mt(141), rt - 0.14), (mt(138), rt - 0.14), (mt(137), rt + 0.06), (mt(127), rt + 0.06), (mt(124), rt - 0.2), (mt(124), 0)], 'feld', 26, c=(0, 0, zt))
            with k.at((mt(124), 0, zt)): k.ext(G.ring(1.45, 6, 12), 0, 0.85, 'dark', 'x', bev=0.16, caps=(0, 1))
        for x, s in ((352, 1), (352, -1), (197, 1), (197, -1)):          # grease cups on the rings
            with k.at((mt(x), s * 3.7, 4.0), frame3((0, s * 0.5, 0.85), (1, 0, 0))): k.turn([(-0.6, 0.45), (0.5, 0.42), (0.6, 0.6), (1.2, 0.6), (1.35, 0.45), (1.35, 0)], 'brass', 10)
        # cross shaft with its locking lever on the right
        k.rod((T, -11.6, 0), (T, 11.4, 0), 1.05, 'dark', n=14, bev=0.12)
        for s in (-1, 1): k.rod((T, s * 11.2, 0), (T, s * 12.2, 0), 1.6, 'dark', n=14, bev=0.22)
        k.pipe([(T, -12.3, 0), (T - 0.5, -12.8, -0.9), (T - 1.9, -13.0, -3.2), (T - 3.0, -13.1, -5.6)], 0.55, 'dark', steps=2, n=8, scale=(1.15, 0.8, 0.7)); k.turn([(-0.75, 0), (-0.75, 0.4), (-0.4, 0.75), (0.4, 0.75), (0.75, 0.4), (0.75, 0)], 'dark', 10, c=(T - 3.2, -13.1, -6.0))
        # recoil gauge in the slot of the right arm
        k.box(mt(540), -8.0, 2.35, mt(430), -6.7, 2.75, 'brass', bev=0.06, upto=1); k.box(mt(470), -8.35, 2.6, mt(452), -6.4, 3.3, 'steel', bev=0.12, upto=1)
        mw_sight(k)
        # ---- the tube: muzzle, rifled bore, yoke for the recuperator rod, breech with the lock
        with k.use(bar=1, smear=0.05, wear=1.3, heat=0.3, sx=mz[0], sy=mz[1], sz=mz[2], sr=9.0):
            k.turn([(mt(445), 0), (mt(445), 2.5), (mt(442), 2.75), (mt(438), 3.0), (mt(424), 3.2), (mt(392), 3.42), (mt(178), 3.42), (mt(176), 3.38), (mt(120), 3.38), (mt(118), 3.32)], 'feld', 28)
            k.turn([(mt(118), 3.32), (mt(9), 3.32), (mt(7), 3.38), (mt(1.5), 3.38), (mt(0), 3.26), (mt(0), 2.86), (mt(2), 2.73)], 'feld', 28)
            with k.use(soot=0.5): bore(k, mt(2), mt(60), 2.73, 'bore')
            with k.use(soot=0.92, td=0.4): k.turn([(mt(60), 2.75), (mt(220), 2.75), (mt(220), 0)], 'bore', 24)
            k.turn([(mt(437), 3.0), (mt(437), 3.95), (mt(434), 4.05), (mt(413), 4.05), (mt(410), 3.95), (mt(410), 3.2)], 'dark', 22)          # yoke ring, its horn and the rod nut
            k.ext(G.rounded([(-1.9, 3.2), (1.9, 3.2), (1.35, zt - 0.3), (1.35, zt + 1.3), (-1.35, zt + 1.3), (-1.35, zt - 0.3)], [0, 0, 0.6, 1.2, 1.2, 0.6], 2), mt(433), mt(416), 'dark', 'x', bev=0.14)
            k.rod((mt(446), 0, zt), (mt(404), 0, zt), 0.72, 'steel', n=12, bev=0.1)
            with k.at((mt(434), 0, zt)): k.ext(G.ring(1.15, 6), -0.75, 0.0, 'steel', 'x', bev=0.12)
            with k.at((mt(446), 0, 0)): k.turn([(-1.9, 0), (-1.9, 0.55), (-1.6, 0.75), (-0.9, 0.75), (-0.8, 1.35), (0.05, 1.35)], 'steel', 12); k.box(-1.5, 0.5, -0.35, -0.6, 2.1, 0.35, 'steel', bev=0.08)
    # lanyard: from the lock over the turntable to its wooden toggle
    lk = MP + MD * (mt(446) - 1.2) + np.array([0, -0.5, 0.0])
    k.pipe([lk + [-0.3, -0.6, -0.3], lk + [-2.6, -1.6, -3.4], (-8.6, -5.2, z0 + 5.0), (-11.6, -7.6, z0 + 1.9), (-15.0, -9.0, zp + 0.55), (-19.0, -7.0, zp + 0.4), (-21.0, -3.4, zp + 0.55)], 0.16, 'wire', steps=3, n=5, upto=1)
    k.turn([(-2.1, 0), (-2.1, 0.45), (-1.9, 0.62), (-0.3, 0.55), (0, 0.45), (0.3, 0.55), (1.9, 0.62), (2.1, 0.45), (2.1, 0)], 'grip', 10, axis='y', c=(-21.2, -3.2, zp + 0.68), upto=1)


def bore(k, x0, x1, r, mat):
    """the first stretch of a rifled bore: six wide grooves cut as real steps (x0 muzzle, x1 inside)"""
    n = 6; k.turn([(x0, r), (x1, r)], mat, 24)
    for i in range(n):
        with k.at((0, 0, 0), geo.rot('x', 360 / n * i)): k.pipe([(x0 - 0.1, 0, r - 0.02), ((x0 + x1) / 2, 0.22, r - 0.02), (x1, 0.45, r - 0.02)], 0.2, mat, steps=1, sec=[(-0.5, -0.1), (0.5, -0.1), (0.5, 0.14), (-0.5, 0.14)], up=(0, 0, 1), upto=0)


def mw_sight(k):
    """the quadrant sight on the left arm: base plate, upright graduated sector, swinging arm with its level (gun frame)"""
    x0 = mt(470)
    k.box(x0 - 3.2, 7.4, 2.45, x0 + 3.0, 9.3, 2.95, 'brass', bev=0.08, corner=0.3)
    for x in (-2.5, 2.3): k.bolt((x0 + x, 8.3, 2.95), (0, 0, 1), r=0.42, h=0.35, mat='steel')
    q0 = MP + np.stack([MD, [0, 1.0, 0], MU], 1) @ np.array([x0, 8.4, 2.9])
    with k.at((x0, 8.4, 2.9), geo.rot('y', MEL)):          # upright in the world
        P_ = lambda a, q: (q * math.cos(math.radians(a)), 0.6 + q * math.sin(math.radians(a)))
        k.ext(G.rounded([(-2.4, -2.4), (0.6, -0.4), (1.6, 0.9), P_(24, 4.1), P_(116, 4.1), (-1.3, 0.9)], 0.35, 2), -0.17, 0.17, 'brass', 'y', bev=0.05)
        with k.use(cx=q0[0], cz=q0[2] + 0.6, step=5.0, smear=0.0): k.ext([P_(a, 5.2) for a in np.linspace(20, 120, 13)] + [P_(a, 4.0) for a in np.linspace(120, 20, 11)], -0.13, 0.13, 'scale', 'y', bev=0.04)
        with k.at((0, 0, 0.6), geo.rot('y', -22)):
            k.turn([(-0.6, 0), (-0.6, 0.5), (0.75, 0.6), (0.95, 0.45), (0.95, 0)], 'steel', 12, axis='y'); k.ext(G.rounded([(-0.5, -0.6), (0.5, -0.6), (0.3, 5.5), (-0.3, 5.5)], 0.25, 2), 0.2, 0.42, 'brass', 'y', bev=0.05)
            k.box(-1.9, 0.35, 2.6, 1.9, 1.05, 2.85, 'brass', bev=0.06)
            k.turn([(-1.8, 0), (-1.8, 0.45), (-1.0, 0.45), (-1.0, 0.36)], 'brass', 10, c=(0, 0.75, 3.2)); k.turn([(1.0, 0.36), (1.0, 0.45), (1.8, 0.45), (1.8, 0)], 'brass', 10, c=(0, 0.75, 3.2)); k.rod((-1.0, 0.75, 3.2), (1.0, 0.75, 3.2), 0.33, 'vial', n=9, caps=False)
            k.turn([(0.4, 0.5), (0.9, 0.5), (1.0, 0.38), (1.0, 0)], 'steel', 10, axis='y', c=(0, 0, 4.9))


def mw_marks():
    R = np.stack([MD, [0, 1.0, 0], MU], 1); P = lambda x, y, z: MP + R @ np.array([x, y, z], float); d = lambda *v: R @ np.array(v, float); a = math.radians(50); o = np.array([math.cos(a), math.sin(a), 0]); u = np.array([math.sin(a), -math.cos(a), 0]); ink = (0.085, 0.085, 0.08)
    z0 = ZT + 4.4
    return [M.mark(P(mt(196), -2.6, 9.0), d(0, 5.2, 0), d(-1.9, 0, 0), ['Nr 3490', '1917'], (0.55, 0.5), ink, t=1.2), M.mark(P(mt(330), 2.2, 8.7), d(0, -4.4, 0), d(4.6, 0, 0), ['7,58 cm', 'l. M.W.', 'n. A.'], (0.8, 0.8, 0.8), ink, t=1.4),
            M.mark(o * 27.4 - u * 5.0 + [0, 0, ZT + 1.1], u * 10.0, (0, 0, 2.4), ['M.W. 7'], (1.7,), (0.70, 0.69, 0.62), bridge=True, t=1.0)]


def spec(build, size, marks, ground, hulls, views, surface='metal', drop=None, res=0.5):
    ms = G.lods(build, 4, drop); pts = lambda h: np.array(h, float)
    return dict(lods=ms, lod_thresholds=LOD_T, size=size, ground=ground, metal=True, shaders=M.shaders(ms[0], marks), stock={}, surface=surface, hulls=[pts(h) for h in hulls], res=res, views=views, marks=[(m['o'].tolist(), m['u'].tolist(), float(m['img'].sum())) for m in marks])


def cube(x0, y0, z0, x1, y1, z1): return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


PIVOT = {'mortar_british': NP, 'minenwerfer': MP}          # where the barrel bone sits (dyn_models.py); recoil runs back along ND / MD


def lod_meshes(name): return G.lods({'mortar_british': newton, 'minenwerfer': minenwerfer}[name], 4)


def specs(only=None):
    out = {}
    if only is None or 'mortar_british' in only:
        tube = [tuple(NP + ND * a + np.array([0, y, 0]) + NU * z) for a in (-3, NL) for y in (-4, 4) for z in (-4, 4)]
        # the guys and their hand wheels up to the ring: without this a man steps on the bed and stands in them (23 Dec 2026)
        guys = [(x, y, z) for x0, x1, w, z in ((-20, 14, 15.5, ZB + 1.5), (-9, 13.5, 13, 20), (4, 18, 7, 32)) for x in (x0, x1) for y in (-w, w)]
        out['mortar_british'] = spec(newton, 2048, newton_marks(), 0.0, [cube(-34, -17, 0, 18, 17, ZB + 1.5), tube, guys], [
            ('loader, left of the breech', (-30, 38, 64), (4, 0, 24), 50, 'cloud'), ('breech, cup and base', (-34, 22, 50), (2, 0, 12), 36, 'sun'),
            ('sight and ring', (-14, 26, 64), (18, 0, 39), 40, 'sun'), ('hand wheels, right side', (10, -52, 60), (2, -4, 20), 40, 'sun'),
            ('from the front', (70, 34, 64), (10, 0, 26), 42, 'cloud'), ('muzzle', (52, 26, 84), (28, 0, 57), 40, 'sun')])
    if only is None or 'minenwerfer' in only:
        c = 1.4; box = [(x, y, z) for x in (-30.8, 30.8) for y in (-30.8, 30.8) for z in (0, 7 * c)] + [(x * c, y * c, z * c) for x in (-14, 22) for y in (-10, 10) for z in (7, 30)] + [(30.8, y, 60.6) for y in (-5, 5)]          # the hull the map was built with
        out['minenwerfer'] = spec(minenwerfer, 2048, mw_marks(), 0.0, [box], [
            ('loader, left of the gun', (-22, 44, 64), (2, 2, 28), 50, 'cloud'), ('breech, fork and lock', (-38, 14, 60), (-2, 0, 26), 40, 'sun'),
            ('sight on the left arm', (-20, 38, 60), (-3, 8, 28), 36, 'sun'), ('elevating gear', (44, 44, 60), (18, 3, 24), 40, 'sun'),
            ('from the front, right', (62, -40, 64), (6, 0, 26), 44, 'cloud'), ('muzzle', (52, 20, 84), (20, 0, 50), 40, 'sun')])
    return out
