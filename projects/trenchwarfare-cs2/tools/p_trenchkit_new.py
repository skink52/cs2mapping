"""Close-up trench kit, part 2: new small props for fire bays, dugouts and the briefing room, October 1917. Life size at 40 u = 1 m, z up, origin on the ground in the
middle of the prop (wall pieces: back on the plane x = 0, facing +x). One texture set per side. AI-generated (Claude) for skink52, 22 Dec 2026."""
import math
import numpy as np
import geo
import tw_gunkit as G, tw_gunmat as M
import tw_kit as T
from tw_kit import surf, disc, loft, strap, lump, bend, dent, superell, cube, nails
from p_trenchkit import INK, PALE, label_img

rz, rx, ry = (lambda a: geo.rot('z', a)), (lambda a: geo.rot('x', a)), (lambda a: geo.rot('y', a))


def terminal(k, p, r=0.24, mat='brass'):
    with k.at(p): k.turn([(0, 0.16), (0.22, 0.16), (0.24, r), (0.5, r), (0.54, r * 0.8), (0.54, 0)], mat, 9, axis='z', upto=1, share=('term', r, mat))


# ---------------------------------------------------------------- telephones
def phone_gb(k):
    """Telephone Set D Mk III: the brass-bound buzzer box on its webbing handle, hand telephone with two caps, and the stitched two-part leather case they travel in"""
    # leather case, lid thrown back
    with k.at((-3.6, 2.4, 0), rz(-4)):
        a, b, h, t = 5.6, 2.7, 7.6, 0.18
        with k.use(mud=1.2, smear=0.2):
            loft(k, [(0, superell(a - 0.1, b - 0.1, 12, 32)), (0.12, superell(a, b, 12, 32)), (h, superell(a, b, 12, 32)), (h + 0.02, superell(a - 0.06, b - 0.06, 12, 32))], 'leather', caps=(1, 0))
            loft(k, [(0.4, superell(a - t, b - t, 12, 32)), (h + 0.02, superell(a - t, b - t, 12, 32))], 'leather', caps=(1, 0), inside=True)
        k.box(-0.1, -b + t, 0.5, 0.1, b - t, h - 0.3, 'leather', bev=0.03, axis='z', upto=1)
        with k.at((0, b + 0.05, h - 0.1), rx(-72)):          # lid: hinged at the back, lying open
            k.box(-a - 0.1, 0, -0.1, a + 0.1, 5.6, 0.1, 'leather', bev=0.05, axis='z', corner=0.3)
            for q in ((-a - 0.1, 0.2, -a + 0.05, 5.6), (a - 0.05, 0.2, a + 0.1, 5.6)): k.box(q[0], q[1], 0, q[2], q[3], 1.0, 'leather', bev=0.04, axis='y', upto=2)
            k.box(-a, 5.45, 0, a, 5.6, 1.0, 'leather', bev=0.04, axis='x', upto=2)
            with k.at((0, 0, 0), rz(180)): k.box(-2.6, -4.4, 0.08, 0.8, -1.1, 0.15, 'plate', bev=0.01, axis='z', upto=1, fx=('img', 0)); k.box(1.6, -4.7, 0.08, 3.9, -0.8, 0.15, 'plate', bev=0.01, axis='z', upto=1, fx=('img', 1))
        for x in (-2.7, 2.7):          # straps and buckles on the front
            strap(k, [(x, -b - 0.05, 6.6), (x, -b - 0.10, 4.4), (x, -b - 0.06, 2.6)], 0.75, 0.18, 'leather', up=(0, -1, 0), steps=2, upto=1)
            with k.at((x, -b - 0.2, 4.6), rx(90)): k.pipe([(-0.5, -0.36, 0), (0.5, -0.36, 0), (0.5, 0.36, 0), (-0.5, 0.36, 0), (-0.5, -0.36, 0)], 0.06, 'brass', n=5, steps=1, caps=False, upto=0, share='dbk')
        with k.use(smear=0.2): strap(k, [(a + 0.05, 0, 6.8), (a + 0.6, -0.2, 5.0), (a + 1.4, -1.2, 1.4), (a + 2.4, -3.0, 0.12), (a + 1.2, -5.6, 0.10), (-1.4, -6.0, 0.10), (-5.2, -5.0, 0.12), (-a - 0.6, -2.0, 1.4), (-a - 0.05, 0, 6.8)], 0.9, 0.09, 'leather', up=(0.2, 0.1, 1), steps=4, upto=2)
    # the set
    with k.at((3.2, -4.6, 0), rz(14)):
        w, d, h = 2.75, 2.2, 5.6
        with k.use(gx=0, gz=1, seed=4, wear=1.0): k.box(-w, -d, 0.12, w, d, h, 'black', bev=0.10, axis='z', corner=0.12)
        with k.use(hand=0.2):
            k.box(-w - 0.06, -d - 0.06, 0, w + 0.06, d + 0.06, 0.55, 'brass', bev=0.05, axis='z', corner=0.14, upto=2); k.box(-w - 0.05, -d - 0.05, h - 0.55, w + 0.05, d + 0.05, h + 0.10, 'brass', bev=0.05, axis='z', corner=0.14)
        k.box(-w + 0.25, -d + 0.25, h + 0.05, w - 0.25, d - 0.25, h + 0.22, 'ebonite', bev=0.05, axis='z', corner=0.1, upto=1)
        for x, y in ((-2.0, 1.4), (-0.7, 1.4), (0.6, 1.4), (1.95, 1.4)): terminal(k, (x, y, h + 0.2))
        k.box(-2.1, -1.55, h + 0.22, 0.9, -0.95, h + 0.42, 'brass', bev=0.04, upto=1); k.box(-1.7, -1.45, h + 0.55, 1.5, -1.05, h + 0.66, 'steel', bev=0.03, upto=0)          # Morse key
        k.turn([(0, 0.13), (0.42, 0.13), (0.46, 0.42), (0.62, 0.44), (0.68, 0.36), (0.68, 0)], 'ebonite', 12, axis='z', c=(1.35, -1.25, h + 0.5), upto=1)
        k.turn([(0, 0.62), (0.30, 0.62), (0.36, 0.5), (0.36, 0)], 'brass', 16, axis='z', c=(-1.75, 0.2, h + 0.2), upto=1)                                        # buzzer cap
        k.box(-w - 0.10, -1.5, 2.0, -w - 0.02, 1.5, 3.6, 'plate', bev=0.01, axis='z', upto=1, fx=('img', 1))
        for sd in (-1, 1): k.box(sd * w, -0.55, h - 0.7, sd * (w + 0.22), 0.55, h - 0.35, 'brass', bev=0.04, upto=0)
        k.pipe([(-w - 0.16, 0, h - 0.6), (-w - 0.24, 0, h + 0.5), (-2.0, 0, h + 1.8), (0, 0, h + 2.15), (2.0, 0, h + 1.7), (w + 0.24, 0, h + 0.5), (w + 0.16, 0, h - 0.6)], 0.5, 'webk', sec=[(-0.05, -0.5), (0.05, -0.5), (0.05, 0.5), (-0.05, 0.5)], up=(0, 1, 0), steps=4)
    # hand telephone in front of the case
    with k.at((-4.6, -5.6, 0), rz(-20)):
        with k.use(gx=1, seed=7, hand=0.6): k.ext(G.rounded([(-4.4, -0.7), (4.4, -0.7), (4.4, 0.7), (-4.4, 0.7)], 0.5, 2), 0.15, 0.85, 'black', 'z', bev=0.14)
        for x, m in ((-3.3, 0), (3.3, 1)):
            k.turn([(0.8, 1.25), (0.95, 1.38), (1.35, 1.40), (1.45, 1.30), (1.5, 1.22)], 'brass', 20, axis='z', c=(x, 0, 0), upto=2)
            k.turn([(1.4, 1.26), (1.75, 1.22), (1.82, 1.10), (1.72, 0.85), (1.58, 0.35), (1.5, 0.30), (1.5, 0)] if m == 0 else [(1.4, 1.26), (1.7, 1.2), (1.9, 0.9), (2.35, 0.62), (2.7, 0.70), (2.78, 0.62), (2.5, 0.45), (1.9, 0.3), (1.9, 0)], 'ebonite', 20, axis='z', c=(x, 0, 0))
        k.box(-0.9, -0.28, 0.82, 1.3, 0.28, 1.05, 'steel', bev=0.06, upto=0)          # pressel switch
    k.pipe([(-8.6, -4.0, 0.5), (-9.6, -3.4, 0.2), (-9.0, -7.6, 0.16), (-5.0, -8.6, 0.16), (-1.5, -7.2, 0.4), (-2.2, -9.0, 0.5), (0.6, -8.4, 0.2), (0.4, -5.6, 2.0), (0.6, -4.6, 5.9), (1.2, -4.0, 6.1)], 0.13, 'braid', n=6, steps=5, upto=2)


def phone_de(k):
    """German Feldfernsprecher 1915 pattern ("eiserner", its fittings of iron for want of brass): finger-jointed oak chest 340 x 155 x 200 mm, crank, iron plates; hand telephone on the lid"""
    a, b, h = 6.8, 3.1, 8.0; zl = 6.3; o = dict(gx=1, seed=3, hand=0.25)
    with k.use(mud=0.6, **o): k.box(-a, -b, 0, a, b, zl, 'oak', bev=0.09, axis='z', corner=0.10)
    with k.use(**dict(o, seed=5)): k.box(-a, -b, zl + 0.05, a, b, h, 'oak', bev=0.10, axis='z', corner=0.10)
    F = -b - 0.10
    k.box(-6.2, F, 1.1, -3.7, -b, 4.2, 'plate', bev=0.02, axis='z', fx=('img', 2), upto=1); k.box(-3.1, F, 1.7, -2.0, -b, 3.9, 'iron', bev=0.03, axis='z', corner=0.3, upto=1); k.box(-0.9, F, 4.6, 1.5, -b, 5.8, 'plate', bev=0.02, fx=('img', 3), upto=1)
    k.rod((-2.55, F, 2.2), (-2.55, F - 0.35, 2.2), 0.22, 'steel', n=8, upto=0); k.rod((-2.55, F, 3.4), (-2.55, F - 0.35, 3.4), 0.22, 'steel', n=8, upto=0)
    with k.at((0.9, -b, 2.6), rx(90)): k.turn([(0, 1.12), (0.12, 1.12), (0.18, 1.02), (0.10, 0.75), (0.10, 0.62), (0.22, 0.56), (0.22, 0)], 'iron', 18, axis='z', upto=1)          # buzzer grating
    k.box(4.3, F, 2.2, 5.5, -b, 5.6, 'iron', bev=0.03, axis='z', upto=1)
    with k.at((4.9, -b, 4.4), rx(90)):          # crank
        k.turn([(0, 0.42), (0.35, 0.42), (0.4, 0.34), (0.75, 0.34), (0.75, 0)], 'steel', 10, axis='z', upto=1)
        k.box(-0.24, -2.1, 0.55, 0.24, 0.3, 0.76, 'steel', bev=0.05, axis='y', corner=0.2, upto=2)
        k.turn([(0.7, 0.16), (0.8, 0.30), (1.4, 0.38), (2.0, 0.34), (2.1, 0.24), (2.1, 0)], 'ebonite', 10, axis='z', c=(0, -1.85, 0), upto=2)
    for sd in (-1, 1):
        k.box(sd * a, -0.9, zl - 1.2, sd * (a + 0.12), 0.9, zl + 0.9, 'iron', bev=0.03, axis='z', upto=1); k.pipe([(sd * (a + 0.12), -0.9, zl - 0.7), (sd * (a + 0.45), -0.9, zl - 0.7), (sd * (a + 0.45), 0.9, zl - 0.7), (sd * (a + 0.12), 0.9, zl - 0.7)], 0.09, 'iron', n=6, steps=1, upto=0)
    k.box(-1.0, F, zl - 0.5, 1.0, -b, zl + 0.5, 'iron', bev=0.03, upto=1); k.rod((-0.6, F - 0.06, zl), (0.6, F - 0.06, zl), 0.15, 'steel', n=8, upto=0)
    for x, y in ((-1.6, 1.9), (0, 0.4), (1.6, 1.9)):          # line and earth terminals on the left end
        with k.at((-a, y - 1.2, 2.2 + 0 * x), ry(-90)): terminal(k, (0.9 * (y > 1), 0.9 * x / 1.6 if y > 1 else 0, 0), 0.42, 'steel')
    with k.use(smear=0.15): strap(k, [(a + 0.45, 0, zl - 0.7), (a + 0.9, 0.3, 5.0), (a + 1.6, 1.6, 1.2), (a + 1.0, 3.8, 0.12), (3.0, 5.4, 0.10), (-3.0, 5.0, 0.10), (-a - 0.9, 3.8, 0.12), (-a - 1.6, 1.6, 1.2), (-a - 0.9, 0.3, 5.0), (-a - 0.45, 0, zl - 0.7)], 1.0, 0.10, 'leather', up=(0.1, 0.1, 1), steps=4, upto=2)
    # hand telephone, 275 mm: receiver, leather-covered grip with a talking switch, transmitter with its horn
    with k.at((0.2, 0.1, h), rz(9)):
        with k.use(wear=1.3): k.turn([(0.12, 0), (0.12, 1.2), (0.3, 1.75), (0.62, 1.95), (0.9, 1.98), (1.0, 1.9)], 'feld', 22, axis='z', c=(4.2, 0, 0.0)); k.turn([(0.95, 1.92), (1.15, 1.75), (1.05, 1.2), (0.85, 0.5), (0.8, 0.32), (0.55, 0.28), (0.55, 0)], 'ebonite', 22, axis='z', c=(4.2, 0, 0))
        with k.use(hand=0.5): k.rod((-3.2, 0, 1.05), (2.7, 0, 0.95), 0.66, 'leather', n=12)
        k.turn([(2.3, 0.70), (2.3, 0.78), (3.0, 0.78), (3.0, 0.70)], 'feld', 12, axis='x', c=(0, 0, 0.96), upto=1); k.turn([(-3.7, 0), (-3.7, 0.72), (-3.0, 0.78), (-2.9, 0.70)], 'feld', 12, axis='x', c=(0, 0, 1.05), upto=1)
        k.box(-1.6, -0.28, 1.6, 1.0, 0.28, 1.84, 'feld', bev=0.08, upto=1)
        with k.use(wear=1.3): k.turn([(0.3, 0), (0.3, 1.0), (0.45, 1.2), (1.05, 1.25), (1.2, 1.15), (1.2, 0)], 'feld', 18, axis='z', c=(-4.4, 0, 0))
        def horn(u, v, o=0.0):          # spoon-shaped ebonite hood standing on the transmitter, open towards the mouth
            t_ = np.pi * (1.36 * u - 0.18); r_ = (1.06 - o) * np.sqrt(np.clip(1 - (0.97 * v) ** 2.6, 0, 1)); return np.stack([-0.05 + 0.75 * v ** 1.6 - r_ * np.sin(t_), r_ * np.cos(t_), 2.15 * v], 1)
        with k.at((-4.4, 0, 1.15)):
            for o in (0.0, 0.08): surf(k, lambda u, v, o=o: horn(u, v, o), 16, 9, 'ebonite', flip=o > 0, upto=2 if o == 0 else 1)
    k.pipe([(-4.8, -0.8, h + 0.7), (-6.2, -1.4, h + 0.3), (-7.4, -1.8, 7.2), (-7.9, -2.6, 3.4), (-7.6, -3.8, 0.5), (-5.6, -5.4, 0.15), (-3.2, -4.6, 0.15), (-4.6, -4.1, 0.3), (-3.4, -3.6, 1.2), (-2.55, -3.6, 2.2)], 0.14, 'braid', n=6, steps=5, upto=2)
    k.box(-2.95, -3.9, 1.95, -2.15, -3.35, 2.6, 'ebonite', bev=0.12, axis='z', upto=1)


# ---------------------------------------------------------------- bombs
MB = [(0.02, 0), (0.02, 0.60), (0.18, 0.62), (0.22, 0.76), (0.62, 1.00), (1.05, 1.18), (1.6, 1.23), (2.15, 1.17), (2.65, 1.00), (2.95, 0.80)]


def mills(k):
    """No. 5 Mills bomb upright at the origin: segmented body, base plug, filling plug, centre piece and lugs, lever, split pin and ring; 95 mm high"""
    with k.fine(0.22): k.turn(MB[3:], 'mills', 14, axis='z', share='mbody', upto=3)
    k.turn([(0.0, 0), (0.0, 0.62), (0.22, 0.66), (0.24, 0.74)], 'brass', 12, axis='z', share='mbase', upto=1)
    k.turn([(2.93, 0.80), (3.02, 0.72), (3.06, 0.42), (3.42, 0.40), (3.5, 0.30), (3.5, 0)], 'dark', 10, axis='z', share='mtop', upto=2)
    for sd in (-1, 1): k.ext([(-0.55, 2.95), (0.62, 2.95), (0.62, 3.45), (0.35, 3.78), (-0.2, 3.75), (-0.55, 3.4)], sd * 0.24, sd * 0.40, 'dark', 'y', bev=0.04, share='mlug%d' % sd, upto=0)
    strap(k, [(-0.42, 0, 3.55), (0.3, 0, 3.72), (0.86, 0, 3.45), (1.20, 0, 2.7), (1.42, 0, 1.8), (1.40, 0, 1.15)], 0.46, 0.09, 'dark', up=(0.6, 0, 0.8), steps=3, share='mlev', upto=2)
    k.rod((0.42, -0.62, 3.22), (0.42, 0.62, 3.22), 0.06, 'steel', n=5, share='mpin', upto=0); k.torus(0.52, 0.055, 'steel', axis='y', c=(0.62, -0.66, 2.78), n=14, m=5, share='mring', upto=1)


def box_end(k, x, sd, W, H, t=0.55, mat='pwood', z0=0.0, s=1):
    with k.use(gx=0, gy=1, seed=s): k.box(x, -W, z0, x - sd * t, W, H, mat, bev=0.07, axis='y')


def bombs_mills(k):
    """box of twelve No. 5 bombs, 22 x 6 1/2 x 6 in, with rope beckets, separating pillars and the tin of igniter sets; two bombs out of it, one of them on the lid beside it with the base plug key"""
    L, W, H, t = 11.2, 3.5, 5.6, 0.5; o = dict(smear=0.3, mud=1.6)
    with k.at((0, 2.4, 0)):
        with k.use(**o):
            for sd in (-1, 1):
                with k.use(gx=1, seed=11 + sd): k.box(-L, sd * W, 0.05, L, sd * (W - t), H, 'pwood', bev=0.08, axis='x')
                box_end(k, sd * (L - 0.02), sd, W - t, H, s=14 + sd)
            with k.use(gx=1, seed=17): k.box(-L + 0.1, -W + 0.1, 0.0, L - 0.1, W - 0.1, 0.5, 'pwood', bev=0.05, axis='z', upto=2)
            for sd in (-1, 1):
                with k.use(gx=0, gy=1, seed=19): k.box(sd * 9.2, -W, -0.45, sd * 7.8, W, 0.05, 'pwood', bev=0.08, axis='y', upto=2)
        for sd in (-1, 1): k.pipe([(sd * (L + 0.05), -1.7, 4.0), (sd * (L + 0.6), -1.6, 3.7), (sd * (L + 1.3), -0.8, 2.6), (sd * (L + 1.35), 0.8, 2.6), (sd * (L + 0.6), 1.6, 3.7), (sd * (L + 0.05), 1.7, 4.0)], 0.27, 'rope', n=7, steps=3, upto=2)
        for sd in (-1, 1):
            with k.use(gx=0, gy=1, seed=23): k.box(sd * 2.2, -W + t, 0.5, sd * 2.5, W - t, 4.9, 'pwood', bev=0.04, axis='y', upto=1)
        for i, x in enumerate((-9.3, -6.6, -3.9, 3.9, 6.6, 9.3)):
            for j, y in enumerate((-1.45, 1.45)):
                if (i, j) in ((3, 0), (4, 0)): continue
                with k.at((x, y, 0.5), rz(40 * (i * 3 + j * 5) + 20) @ rx(3 * ((i + j) % 3 - 1))): mills(k)
        for x in (-7.95, -5.25, 5.25, 7.95): k.box(x - 0.3, -0.3, 0.5, x + 0.3, 0.3, 3.6, 'pine', bev=0.05, axis='z', upto=1)
        with k.at((0, 0, 0.5)):          # igniter tin
            with k.use(wear=1.4): loft(k, [(0, superell(1.85, 2.2, 7, 24)), (3.5, superell(1.85, 2.2, 7, 24))], 'khaki', caps=(0, 0), upto=2); loft(k, [(2.7, superell(1.92, 2.27, 7, 24)), (3.8, superell(1.92, 2.27, 7, 24)), (3.9, superell(1.8, 2.15, 7, 24))], 'khaki', caps=(0, 1), upto=3)
        nails(k, [(x, sd * W, z) for sd in (-1, 1) for x in (-L + 0.3, L - 0.3) for z in (1.0, 2.8, 4.8)], (0, 1, 0), r=0.12)
    with k.at((1.0, -4.9, 0.02), rz(-5)), k.use(smear=0.5):
        with k.use(gx=1, seed=31): k.box(-L, -W, 0.55, L, W, 1.05, 'pwood', bev=0.08, axis='z', corner=0.1)
        for x in (-8, 8):
            with k.use(gx=0, gy=1, seed=33): k.box(x - 0.8, -W + 0.2, 0, x + 0.8, W - 0.2, 0.56, 'pwood', bev=0.08, axis='y')
    with k.at((6.0, -5.2, 2.29), rz(35) @ ry(90) @ rz(70)): mills(k)
    with k.at((2.2, -5.9, 1.36), rz(-30)): k.box(-1.5, -0.22, -0.28, 1.5, 0.22, -0.06, 'steel', bev=0.05, upto=1); k.ext(G.ring(0.55, 8, c=(1.5, 0)), -0.28, -0.06, 'steel', 'z', bev=0.04, upto=1)          # base plug key


def stick(k):
    """Stielhandgranate 17 along +x, handle end at 0: 360 mm; steel head 60 x 100 mm, turned handle, screw cap"""
    k.turn([(0, 0), (0, 0.52), (0.08, 0.60), (0.75, 0.60), (0.8, 0.54)], 'feld', 11, share='scap', upto=1)
    with k.use(gx=1, hand=0.4, seed=5), k.fine(0.3): k.turn([(0.8, 0.52), (2.2, 0.54), (4.6, 0.62), (7.0, 0.50), (9.0, 0.52), (9.9, 0.50)], 'ash', 11, share='shan')
    with k.use(wear=0.9), k.fine(0.45): k.turn([(9.5, 0.50), (9.5, 0.62), (10.1, 0.64), (10.15, 1.22), (10.25, 1.26), (10.4, 1.20), (14.1, 1.20), (14.25, 1.10), (14.25, 0)], 'feld', 15, share='shead')
    k.pipe([(10.7, 0, 1.22), (11.2, 0, 1.30), (13.3, 0, 1.32), (13.55, 0, 1.46), (13.3, 0, 1.60), (11.4, 0, 1.58)], 0.2, 'iron', sec=[(-0.04, -0.24), (0.04, -0.24), (0.04, 0.24), (-0.04, 0.24)], up=(0, 1, 0), steps=2, share='shook', upto=1)          # belt hook


def grenades_de(k):
    """German packing case for stick grenades: six bedded head to tail in notched rests, two gone, detonator tin, lid standing behind"""
    L, W, H, t = 8.6, 6.6, 5.0, 0.5; o = dict(smear=0.3, mud=1.6)
    with k.use(**o):
        for sd in (-1, 1):
            with k.use(gx=1, seed=41 + sd): k.box(-L, sd * W, 0.05, L, sd * (W - t), H, 'gwood', bev=0.08, axis='x')
            box_end(k, sd * (L - 0.02), sd, W - t, H, mat='gwood', s=44 + sd)
            with k.use(gx=0, gy=1, seed=47 + sd): k.box(sd * L, -4.2, 3.2, sd * (L + 0.5), 4.2, 4.5, 'gwood', bev=0.1, axis='y', upto=2)
        with k.use(gx=1, seed=49): k.box(-L + 0.1, -W + 0.1, 0, L - 0.1, W - 0.1, 0.45, 'gwood', bev=0.05, axis='z', upto=2)
    for sd in (-1, 1): k.pipe([(sd * (L + 0.4), -1.9, 3.7), (sd * (L + 0.9), -1.8, 3.2), (sd * (L + 1.3), -0.9, 2.2), (sd * (L + 1.3), 0.9, 2.2), (sd * (L + 0.9), 1.8, 3.2), (sd * (L + 0.4), 1.9, 3.7)], 0.25, 'rope', n=7, steps=3, upto=2)
    ys = [-4.7 + 1.88 * i for i in range(6)]
    for x in (-5.0, 5.0):
        z = lambda y, i: 1.75 if (i % 2 == 0) == (x > 0) else 2.42; pts = [(-W + t, 0.45)] + [(y + dy, z(y, i) + dz) for i, y in enumerate(ys) for dy, dz in (((-0.93, 0.5), (0, 0), (0.93, 0.5)) if z(y, i) < 2 else ((-0.55, 0.5), (0, 0), (0.55, 0.5)))] + [(W - t, 0.45)]
        with k.use(gx=0, gy=1, seed=51): k.ext(pts, x - 0.3, x + 0.3, 'pine', 'x', bev=0, upto=2)
    for i, y in enumerate(ys):
        if i in (1, 4): continue
        with k.at((-7.2 if i % 2 == 0 else 7.2, y, 2.98), rz(0 if i % 2 == 0 else 180) @ rx(35 - 22 * i)): stick(k)
    with k.at((0, 5.65 - 0.5, 0.45)): 
        with k.use(wear=1.2): k.box(-2.2, -0.55, 0, 2.2, 0.6, 1.7, 'bluegrey', bev=0.08, axis='x', upto=2)
    # lid leaning on the back
    with k.at((0.4, W + 1.9, 4.6), rz(2) @ rx(72)), k.use(smear=0.3):
        for i in range(2):
            with k.use(gx=1, seed=55 + i): k.box(-L, -4.75 + 4.75 * i, -0.25, L, -0.06 + 4.75 * i, 0.25, 'gwood', bev=0.07, axis='x')
        for x in (-6, 6):
            with k.use(gx=0, gy=1, seed=58): k.box(x - 0.8, -4.5, -0.8, x + 0.8, 4.4, -0.24, 'gwood', bev=0.08, axis='y', upto=2)
    with k.at((3.4, -8.6, 0.61), rz(172) @ ry(-2.7) @ rx(48)): stick(k)          # one laid out in front


# ---------------------------------------------------------------- gas masks
def soft(a, b, n, N, bulge, seed):
    p = superell(a, b, n, N); q = p.copy(); f = 1 + bulge * (1 - np.abs(p[:, 0]) / a) * np.sign(1); q[:, 1] *= f; return q


def respirator_gb(k):
    """Small Box Respirator in its haversack, 28 x 26 x 8-10 cm: khaki drill, flap with two press studs, two compartments, webbing sling"""
    a, b, h = 5.6, 1.75, 10.2
    def cr(V): return V + np.column_stack([0.10 * np.sin(V[:, 2] * 1.1 + V[:, 1]), 0.16 * T.fbm(V[:, 0] * 0.35, V[:, 2] * 0.35, V[:, 1] * 0.2, 3, seed=71) * np.sign(V[:, 1]), 0.05 * np.sin(V[:, 0] * 1.4)])
    sec = lambda z, f=1.0: soft(a * (0.985 + 0.02 * math.sin(z)), b * f, 4.5, 44, 0.16, 1)
    with k.at((0, 0, 0), rx(-7)), bend(k, cr):
        with k.use(mud=1.8, smear=0.25): loft(k, [(0, sec(0, 0.80)), (0.15, sec(0, 0.96))] + [(z, sec(z, 1.0 + 0.10 * math.sin(z / h * math.pi))) for z in (1.5, 3, 4.5, 6, 7.5, 8.8)] + [(9.7, sec(9.8, 0.92) * [0.99, 1]), (h - 0.15, sec(h, 0.70) * [0.96, 1]), (h, sec(h, 0.35) * [0.93, 1])], 'khcloth', sa=60, keep=[0, 1, 3, 5, 8, 9, 10] )
        # flap, over the top and down the front (front = -y)
        def flap(u, v, o=0.0):
            s = v * 6.6; q = np.abs(2 * u - 1); x = (2 * u - 1) * a * (0.965 - 0.03 * v * v); e = np.clip(1 - np.abs(2 * u - 1), 0, 1) ** 0.4; y0 = b * 1.33; th = 0.12 - o
            z = np.where(s < 2.6, h + th + 0.25 * np.sin(np.pi * np.clip(s / 2.6, 0, 1)) * e, h + th - (s - 2.6)); y = np.where(s < 2.6, y0 * 0.8 - s * (y0 * 1.8 + th) / 2.6, -y0 - th - 0.10 * np.sin((s - 2.6) * 0.8) * e - 0.06 * np.sin(5 * x)); y = np.where(s < 2.6, y * (1 - 0.10 * q ** 4), y * (1 - 0.13 * q ** 5)); z = z - 0.55 * q ** 5 * np.clip(1.4 - 0.4 * v, 0, 1) + np.where(v > 0.86, 0.75 * np.clip((v - 0.86) / 0.14, 0, 1) * q ** 14, 0); return np.stack([x, y, z], 1)
        with k.use(smear=0.3): surf(k, flap, 16, 14, 'khcloth', flip=True, upto=3, lo=(3, 4)); k.pipe([flap(np.array([q_]), np.array([0.99]))[0] + [0, -0.03, 0.05] for q_ in np.linspace(0.02, 0.98, 13)], 0.07, 'khcloth', n=5, steps=1, upto=1); surf(k, lambda u, v: flap(u, v, 0.08), 12, 12, 'khcloth', upto=0)
        for sd in (-1, 1):
            with k.at((sd * 3.7, -b * 1.33 - 0.19, h - 3.2), rx(90)): k.turn([(0, 0.34), (0.10, 0.34), (0.17, 0.24), (0.17, 0)], 'brass', 12, axis='z', upto=1, share='stud')
        for sd in (-1, 1): k.box(sd * (a - 0.05), -0.55, 7.2, sd * (a + 0.10), 0.55, 9.6, 'webk', bev=0.03, axis='z', upto=1)
    strap(k, [(a + 0.06, 1.0, 9.2), (a + 0.9, 0.7, 7.0), (a + 1.9, -0.6, 2.4), (a + 2.4, -2.4, 0.15), (a + 0.4, -4.8, 0.10), (2.4, -4.4, 0.22), (-0.6, -5.4, 0.12), (-4.2, -4.6, 0.10), (-a - 1.6, -2.6, 0.15), (-a - 1.5, -0.4, 2.6), (-a - 0.7, 0.8, 7.0), (-a - 0.06, 1.0, 9.2)], 0.95, 0.10, 'webk', up=(0.1, 0.15, 1), steps=4, upto=2)
    with k.at((2.4, -4.4, 0.28), rz(-10)): k.pipe([(-0.4, -0.62, 0), (0.4, -0.62, 0), (0.4, 0.62, 0), (-0.4, 0.62, 0), (-0.4, -0.62, 0)], 0.07, 'brass', n=5, steps=1, caps=False, upto=0)


def gasmask_de(k):
    """Bereitschaftsbüchse of the leather mask: ribbed sheet steel tin with hinged lid, wire latch and sling; the Lederschutzmaske 17 with its screw-in filter lies beside it"""
    r, h = 2.45, 7.4
    with k.at((2.6, 1.2, 0), rz(-35)):
        with k.use(mud=1.4, wear=1.1, rust=0.7), bend(k, dent((-1.6, -1.8, 2.4), 1.2, (0.20, 0.22, 0))):
            k.turn([(0.12, 0), (0.12, r - 0.1), (0, r - 0.05), (0, r + 0.05), (0.2, r + 0.08), (0.32, r), (3.4, r), (3.5, r + 0.09), (3.75, r + 0.09), (3.85, r), (h - 1.0, r)], 'feld', 26, axis='z')
        with k.use(wear=1.1, rust=0.5, smear=0.2): k.turn([(h - 1.05, r + 0.02), (h - 1.05, r + 0.13), (h - 0.92, r + 0.16), (h - 0.8, r + 0.10), (h - 0.18, r + 0.10), (h - 0.04, r + 0.02), (h, r - 0.25), (h - 0.05, r - 0.4), (h - 0.05, 0)], 'feld', 26, axis='z')
        k.box(r - 0.02, -0.55, h - 1.1, r + 0.28, 0.55, h - 0.55, 'feld', bev=0.08, axis='y', upto=1)
        k.pipe([(r + 0.22, -0.42, h - 0.8), (r + 0.26, -0.42, h - 2.4), (r + 0.26, 0.42, h - 2.4), (r + 0.22, 0.42, h - 0.8)], 0.07, 'steel', n=5, steps=1, upto=0); k.box(r - 0.02, -0.35, h - 3.0, r + 0.20, 0.35, h - 2.2, 'feld', bev=0.05, axis='z', upto=0)
        k.rod((-r - 0.12, -0.7, h - 0.95), (-r - 0.12, 0.7, h - 0.95), 0.13, 'feld', n=6, upto=0)
        for sd in (-1, 1): k.pipe([(-0.35, sd * r, h - 1.6), (-0.4, sd * (r + 0.4), h - 1.75), (0.4, sd * (r + 0.4), h - 1.75), (0.35, sd * r, h - 1.6)], 0.08, 'steel', n=5, steps=1, upto=0)
        strap(k, [(0, r + 0.35, h - 1.8), (0.3, r + 0.8, h - 3.6), (1.4, r + 1.6, 0.9), (3.6, r + 1.2, 0.10), (6.2, 0.6, 0.10), (6.6, -2.4, 0.16), (4.4, -4.0, 0.10), (2.0, -r - 1.7, 0.4), (0.4, -r - 0.9, h - 4.0), (0, -r - 0.35, h - 1.8)], 0.85, 0.09, 'webg', up=(0.15, 0.1, 1), steps=4, upto=2)
    # the mask, face up
    with k.at((-5.3, -1.6, 0), rz(28)):
        def face(t, s, o=0.0):
            c, n = np.cos(t), np.sin(t); q = np.sin(s * np.pi / 2); a = (3.7 + 0.5 * c) * (1 + 0.05 * np.sin(3 * t + 1)); b = 3.0 * (1 - 0.13 * c + 0.05 * np.cos(5 * t)); fo = np.exp(-((q * c * 1.6 + 1.1 + 0.8 * q * n) / 0.16) ** 2) + np.exp(-((q * c * 1.5 - 0.35 * np.sin(4 * q * n)) / 0.15) ** 2) + np.exp(-((q * n * 1.6 - 1.05 + 0.5 * q * c) / 0.13) ** 2); z = (2.35 * np.cos(s * np.pi / 2) ** 0.75 * (1 + 0.10 * c * s) + (0.34 * T.fbm(q * c * 2.0, q * n * 2.0, 0 * t, 3, seed=8) - 0.20 * fo) * np.clip(4 * (1 - s), 0, 1)); return np.stack([a * q * c, b * q * n, z * (1 - o) + 0.06], 1)
        with k.use(smear=0.3, wear=1.5): disc(k, face, 34, 13, 'gleather'); k.pipe([face(np.array([0.0 if q_ > 0 else np.pi]), np.array([abs(q_)]))[0] + [0, 0, 0.03] for q_ in np.linspace(-0.95, 0.42, 14)], 0.06, 'gleather', n=5, steps=1, upto=0)
        for sd in (-1, 1):
            with k.at((-1.05, sd * 1.35, 2.02), rx(-sd * 26) @ ry(-12)):
                k.turn([(-0.15, 1.12), (0.16, 1.10), (0.22, 0.98), (0.22, 0.86), (0.10, 0.84), (0.10, 0)], 'feld', 18, axis='z', share='eye', upto=2); k.turn([(0.115, 0.84), (0.115, 0)], 'lens', 16, axis='z', share='lens', upto=1)
        with k.at((2.0, 0, 1.75), ry(38)):
            with k.use(wear=0.6, rust=0.3): k.turn([(-0.2, 1.35), (0.5, 1.35), (0.55, 1.95), (0.75, 2.02), (0.95, 1.95), (1.25, 2.02), (1.45, 1.95), (1.75, 2.02), (1.95, 1.95), (2.5, 1.98), (2.6, 1.88), (2.6, 0)], 'feld', 22, axis='z')
            for i in range(19):
                q = i * 2.39996; e = 1.5 * math.sqrt((i + 0.5) / 19); k.bolt((e * math.cos(q), e * math.sin(q), 2.6), (0, 0, 1), r=0.10, h=0.015, mat='void', kind='rivet', upto=0)
        for y, x2 in ((-2.4, -6.4), (0.2, -7.0), (2.3, -6.0)): strap(k, [(-2.6, y, 0.9), (-3.9, y * 1.05, 0.35), (-5.0, y * 0.8 + 0.5, 0.12), (x2, y * 0.4, 0.10)], 0.55, 0.09, 'webg', steps=3, upto=1)


# ---------------------------------------------------------------- map table
def map_art(w=1500, h=1000):
    """a trench map of our own invention: relief from noise, a stream and roads, two trench systems, squares, made-up names"""
    from PIL import Image, ImageDraw, ImageFilter
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); Z = T.fbm(x / 420, y / 420, 0 * x + 3.3, 4, seed=77) + 0.35 * (y / h - 0.5); g = np.ones((h, w, 3), np.float32) * np.array([0.475, 0.445, 0.355], np.float32)
    lv = Z * 13; e = np.abs(lv - np.round(lv)); gx, gy = np.gradient(lv); gr = np.hypot(gx, gy) + 1e-4; c = np.clip(1.3 - e / gr, 0, 1); g = g * (1 - 0.45 * c[..., None]) + np.array([0.33, 0.20, 0.10]) * 0.45 * c[..., None]
    im = Image.fromarray((g * 255).astype(np.uint8)); d = ImageDraw.Draw(im); R = np.random.RandomState(12); q = lambda c_: tuple(int(v * 255) for v in c_); blk, red, blue, grn = q((0.07, 0.07, 0.07)), q((0.42, 0.07, 0.05)), q((0.07, 0.14, 0.33)), q((0.16, 0.24, 0.11))
    for i in range(1, 6): d.line((i * w // 6, 0, i * w // 6, h), fill=blk, width=2)
    for i in range(1, 4): d.line((0, i * h // 4, w, i * h // 4), fill=blk, width=2)
    for i in range(6):
        for j in range(4): d.text((i * w // 6 + 10, j * h // 4 + 6), str(7 + i + 6 * j), fill=blk, font=M.font(30))
    wav = lambda y0, a, s, n=60: [(int(i * w / n), int(y0 + a * math.sin(i * 0.17 + s) + 0.5 * a * math.sin(i * 0.41 + 2 * s))) for i in range(n + 1)]
    d.line(wav(585, 34, 1.0), fill=blue, width=5); d.line(wav(250, 26, 2.2), fill=blk, width=2); d.line([(a, b + 9) for a, b in wav(250, 26, 2.2)], fill=blk, width=2); d.line([(980, 0), (930, 260), (1010, 540), (900, h)], fill=blk, width=2); d.line([(990, 0), (940, 260), (1020, 540), (910, h)], fill=blk, width=2)
    for cx, cy, rr in ((330, 330, 75), (1180, 390, 95), (560, 800, 70), (1310, 160, 55)):          # woods
        for _ in range(90): a, b = R.uniform(0, 6.28), rr * math.sqrt(R.rand()); u, v = cx + b * math.cos(a) * 1.4, cy + b * math.sin(a); d.arc((u - 5, v - 5, u + 5, v + 5), 180, 360, fill=grn, width=2); d.line((u, v, u, v + 4), fill=grn, width=1)
    def trench(y0, col, s, sg):
        p = wav(y0, 30, s, 150); z = []
        for i, (a, b) in enumerate(p[:-1]): z += [(a, b), (a, b + sg * 9), (a + 5, b + sg * 9), (a + 5, b)]
        d.line(z, fill=col, width=2); return p
    for y0, col, s, sg in ((420, red, 0.4, -1), (330, red, 0.7, -1), (520, blue, 0.5, 1), (640, blue, 0.9, 1)):
        p = trench(y0, col, s, sg)
        for i in range(9, 150, 23): a, b = p[i]; d.line([(a + 6 * (n % 2), b + sg * n * 9) for n in range(9)], fill=col, width=2)
    for i in range(0, 150, 4): a, b = wav(392 + 62, 30, 0.45, 150)[i]; d.line((a - 5, b - 5, a + 5, b + 5), fill=red, width=2); d.line((a - 5, b + 5, a + 5, b - 5), fill=red, width=2)          # wire
    for t, a, b, f in (('Otterbeek', 700, 612, 26), ('Lark Farm', 215, 652, 26), ('HERON WOOD', 1085, 300, 28), ('Quarry Copse', 230, 238, 24), ('Tile Kiln', 1030, 640, 24), ('Molenhoek', 1190, 860, 34), ('Magpie Trench', 420, 484, 20), ('KRAHENGRABEN', 520, 300, 20), ('Pump House', 790, 890, 24)): d.text((a, b), t, fill=blk, font=M.font(f))
    for _ in range(26): a, b = R.uniform(1130, 1420), R.uniform(840, 960); d.rectangle((a, b, a + R.uniform(5, 14), b + R.uniform(5, 12)), fill=red)
    for a, b, r_ in ((1180, 390, 120), (520, 330, 80)): d.ellipse((a - r_, b - r_ * 0.8, a + r_, b + r_ * 0.8), outline=blue, width=4)          # pencilled objectives
    d.line([(600, 740), (640, 560), (540, 400)], fill=blue, width=5); d.rectangle((14, 14, w - 14, h - 14), outline=blk, width=4)
    a = np.asarray(im, np.float32) / 255; fx, fy = np.minimum(x % (w / 4), w / 4 - x % (w / 4)), np.minimum(y % (h / 3), h / 3 - y % (h / 3)); fold = np.clip(1 - np.minimum(fx, fy) / 6, 0, 1); a = a * (1 - 0.35 * fold[..., None]); return np.concatenate([a, np.ones((h, w, 1), np.float32)], 2)


def map_table(k):
    """headquarters table of rough boards with a trench map pinned to it, scale, dividers, pencil, message pad and an enamel mug"""
    L, W, H = 24.0, 14.0, 30.5
    for i in range(5):
        w = 2 * W / 5
        with k.use(gx=1, seed=60 + i, tone=0.3 * (i % 3) - 0.2, hand=0.3): k.box(-L + 0.25 * (i % 2), -W + w * i + 0.06, H - 1.0, L - 0.2 * ((i + 1) % 2), -W + w * (i + 1) - 0.06, H, 'pine', bev=0.10, axis='x', corner=0.1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            with k.use(gx=0, gz=1, seed=70 + sx + 2 * sy, mud=3.5): k.box(sx * 21.6, sy * 11.6, 0, sx * 19.2, sy * 9.2, H - 1.0, 'pine', bev=0.14, axis='z')
        with k.use(gx=0, gy=1, seed=75 + sx): k.box(sx * 21.8, -11.4, H - 5.0, sx * 21.0 - sx * 1.6 * 0, 11.4, H - 1.0, 'pine', bev=0.1, axis='y'); k.box(sx * 20.9, -10, 6.0, sx * 19.9, 10, 8.6, 'pine', bev=0.1, axis='y')
    for sy in (-1, 1):
        with k.use(gx=1, seed=80 + sy): k.box(-20.8, sy * 11.8, H - 4.6, 20.8, sy * 10.9, H - 1.0, 'pine', bev=0.1, axis='x')
    with k.at((0, 0, 7.3)), k.use(gx=1, seed=83): k.box(-20, -0.6, -1.2, 20, 0.6, 1.2, 'pine', bev=0.1, axis='x')
    nails(k, [(x, -W + 5.6 * (i + 0.5) + dy, H) for x in (-20.4, 20.4) for i in range(5) for dy in (-1.4, 1.4)], (0, 0, 1), r=0.17)
    # the map: a sheet with curling corners
    def sheet(u, v): x, y = (2 * u - 1) * 16.2, (2 * v - 1) * 10.8; c = np.clip(np.abs(2 * u - 1) + np.abs(2 * v - 1) - 1.72, 0, 1); f = 0.05 * np.exp(-np.minimum(np.abs(np.abs(x) - 8.1), np.abs(x)) ** 2 / 0.2) + 0.04 * np.exp(-(np.abs(y) - 3.6) ** 2 / 0.2); s = np.where((u > 0.5) & (v < 0.5), 1.0, 0.25); return np.stack([x - 0.8 * c * np.sign(x), y, H + 0.05 + f + 7.0 * s * c ** 1.6], 1)
    with k.at((-2.2, 0.4, 0), rz(1.5)): mapsheet(k, sheet)
    for x, y in ((-17.6, 10.2), (-17.9, -10.0), (13.2, 11.0)): k.turn([(H + 0.08, 0.32), (H + 0.16, 0.30), (H + 0.22, 0.12), (H + 0.22, 0)], 'brass', 9, axis='z', c=(x, y, 0), upto=0, share='pin')
    with k.at((3.0, -6.2, H + 0.12), rz(-14)): k.box(-6.0, -0.62, 0, 6.0, 0.62, 0.16, 'rule', bev=0.03, axis='z', upto=1, fx=('img', 1))          # boxwood scale
    with k.at((-9.0, 5.0, H + 0.30), rz(32)): k.ext(G.ring(0.16, 6), -3.4, 2.7, 'red', 'x', bev=0, upto=1, share='pen'); k.turn([(2.7, 0.15), (3.4, 0.03), (3.4, 0)], 'ash', 6, axis='x', upto=0, share='pent')
    with k.at((4.6, 4.4, H + 0.25), rz(-60)):          # dividers
        for sd in (-1, 1): k.rod((0, 0, 0.05), (4.6, sd * 0.85, 0), 0.13, 'brass', r1=0.04, n=6, upto=1)
        k.turn([(-0.1, 0.3), (0.25, 0.3), (0.25, 0)], 'brass', 10, axis='z', upto=0)
    with k.at((19.0, -7.6, H), rz(8)):          # message pad
        k.box(-2.6, -3.6, 0, 2.6, 3.6, 0.35, 'card', bev=0.03, axis='z', upto=2); k.box(-2.5, -3.5, 0.35, 2.5, 3.5, 0.40, 'rule', bev=0, axis='z', upto=1, fx=('img', 2))
    with k.at((18.6, 6.6, H)): mug(k)


def mapsheet(k, f):
    n0 = len(k.charts); surf(k, f, 22, 16, 'sheet', upto=3, lo=(2, 2))
    for c in k.charts[n0:]: c['fx'] = ('img', 0)
    surf(k, lambda u, v: f(u, v) - [0, 0, 0.03], 22, 16, 'linen', flip=True, upto=0)


def mug(k, mat='enamel', r=1.65, h=3.3):
    """enamelled mug, half a pint and more: rolled rim, riveted strap handle"""
    with k.use(wear=1.0, rust=0.6):
        k.turn([(0.05, 0), (0.05, r - 0.25), (0.0, r - 0.12), (0.12, r), (h - 0.12, r), (h, r + 0.06), (h + 0.04, r), (h - 0.06, r - 0.08), (0.9, r - 0.10)], mat, 20, axis='z', upto=3)
        k.turn([(1.5, r - 0.09), (1.5, 0)], 'tea', 14, axis='z', upto=1)
        k.pipe([(r - 0.05, 0, h - 0.5), (r + 0.7, 0, h - 0.45), (r + 1.1, 0, h - 1.2), (r + 0.95, 0, h - 2.0), (r + 0.3, 0, h - 2.6), (r - 0.05, 0, h - 2.75)], 0.3, mat, sec=[(-0.05, -0.28), (0.05, -0.28), (0.05, 0.28), (-0.05, 0.28)], up=(0, 1, 0), steps=3, upto=2)


# ---------------------------------------------------------------- bottles, mess tins, mugs, rum
def kidney(a, b, bend_, N, n=2.6): p = superell(a, b, n, N); p[:, 1] += bend_ * ((p[:, 0] / a) ** 2 - 0.5); return p


def bottle(k, a, b, h, bd, mat, neck):
    """felt-covered bottle: kidney section, rounded shoulders"""
    S = lambda f, g=1.0: kidney(a * f, b * g, bd * f, 28)
    k.tol = min(k.tol, 0.3); loft(k, [(0, S(0.80, 0.70)), (0.10, S(0.92, 0.88)), (0.45, S(1, 1)), (h * 0.35, S(1.01, 1.04)), (h * 0.7, S(1, 1)), (h * 0.84, S(0.90, 0.92)), (h * 0.93, S(0.68, 0.74)), (h, S(0.36, 0.48))], mat, sa=65)


def band(k, pts, w, t, mat, **kw):
    """a strap going round something in the y, z plane: its width stays along x"""
    k.pipe(pts, w, mat, sec=[(-t / 2, -w / 2), (t / 2, -w / 2), (t / 2, w / 2), (-t / 2, w / 2)], up=(1, 0, 0), **kw)


def bottle_gb(k):
    """Mk VI water bottle: blue enamelled iron under khaki felt, cork on a cord, in its webbing carrier of 1908"""
    a, b, h = 2.95, 1.55, 6.4
    with k.at((0, 0, 0), rx(-4)):
        with k.use(mud=1.2, smear=0.25): bottle(k, a, b, h, 0.25, 'felt', 0.5)
        k.turn([(h - 0.15, 0.62), (h + 0.55, 0.52), (h + 0.62, 0.60), (h + 0.72, 0.56), (h + 0.72, 0.40)], 'navy', 14, axis='z'); k.turn([(h + 0.6, 0.42), (h + 1.15, 0.46), (h + 1.2, 0.40), (h + 1.2, 0)], 'cork', 12, axis='z', upto=2); k.torus(0.2, 0.05, 'steel', axis='y', c=(0, 0, h + 1.35), n=9, m=4, upto=0)
        g = 0.09
        for x in (-1.35, 1.35): band(k, [(x, 0.85, h * 0.945), (x, 1.13, h * 0.90), (x, 1.36, h * 0.82), (x, 1.49, h * 0.66), (x, 1.50, h * 0.35), (x, 1.44, 0.45), (x, 1.10, 0.02), (x, 0, -0.05), (x, -1.20, 0.02), (x, -1.57, 0.45), (x, -1.65, h * 0.35), (x, -1.64, h * 0.66), (x, -1.52, h * 0.82), (x, -1.30, h * 0.90), (x, -0.98, h * 0.945)], 0.85, 0.09, 'webk', steps=2, upto=2)
        k.pipe([(1.5, -1.4, h * 0.90), (1.0, -1.5, h * 0.99), (0.5, -0.8, h + 0.5), (0.2, -0.2, h + 1.3)], 0.07, 'cord', n=5, steps=3, upto=0)
        rim = kidney(a + 0.06, b + 0.10, 0.25, 28)
        with k.use(smear=0.2): loft(k, [(h * 0.52, rim), (h * 0.52 + 0.85, rim)], 'webk', caps=(0, 0), upto=2)
        for x in (-1.35, 1.35):
            with k.at((x, -b - 0.16, h * 0.72), rx(90)): k.turn([(0, 0.2), (0.08, 0.2), (0.12, 0.12), (0.12, 0)], 'brass', 9, axis='z', upto=0, share='wst')


def bottle_de(k):
    """Feldflasche 07: aluminium (by 1917 enamelled steel) bottle in field-brown felt with its button row, leather harness, screw cap; 236 x 140 x 78 mm"""
    a, b, h = 2.75, 1.48, 7.8
    with k.at((0, 0, 0), rx(-4)):
        with k.use(mud=1.2, smear=0.25): bottle(k, a, b, h, 0.30, 'bfelt', 0.5)
        k.turn([(h - 0.12, 0.55), (h + 0.5, 0.50)], 'alu', 14, axis='z', upto=2); k.turn([(h + 0.42, 0.58), (h + 0.5, 0.66), (h + 1.15, 0.64), (h + 1.25, 0.54), (h + 1.2, 0.3), (h + 1.35, 0.25), (h + 1.35, 0)], 'alu', 14, axis='z')
        band(k, [(0, -0.60, h + 0.12), (0, -0.92, h * 0.985), (0, -1.33, h * 0.925), (0, -1.58, h * 0.83), (0, -1.72, h * 0.65), (0, -1.74, h * 0.35), (0, -1.66, 0.5), (0, -1.30, 0.02), (0, 0, -0.05), (0, 1.05, 0.02), (0, 1.36, 0.5), (0, 1.43, h * 0.35), (0, 1.41, h * 0.65), (0, 1.30, h * 0.83), (0, 1.05, h * 0.925), (0, 0.80, h * 0.985), (0, 0.60, h + 0.12)], 0.62, 0.09, 'leather', steps=2, upto=2); k.turn([(h - 0.02, 0.60), (h - 0.02, 0.69), (h + 0.34, 0.66), (h + 0.34, 0.54)], 'leather', 14, axis='z', upto=2)          # harness, sewn to a collar round the neck
        rim = kidney(a + 0.06, b + 0.08, 0.30, 28); loft(k, [(h * 0.60, rim), (h * 0.60 + 0.6, rim)], 'leather', caps=(0, 0), upto=2)
        k.torus(0.42, 0.07, 'steel', axis='y', c=(0, -b - 0.38, h * 0.60), n=10, m=4, upto=0); k.box(-0.42, -b - 0.42, h * 0.60 - 0.2, 0.42, -b - 0.30, h * 0.60 + 0.75, 'leather', bev=0.04, axis='z', upto=1)
        for i in range(4): k.bolt((a * 0.985, -0.1, 1.2 + 1.35 * i), (1, 0, 0), r=0.17, h=0.10, mat='steel', kind='rivet', upto=0)          # press buttons down the side seam


def dsec(a, b, N=32):
    """the D of the British mess tin: one long side nearly flat, the other round"""
    t = np.arange(N) * 2 * np.pi / N; c, s = np.cos(t), np.sin(t); n = np.where(s > 0, 5.0, 2.1); r = (np.abs(c) ** n + np.abs(s) ** n) ** (-1 / n); return np.column_stack([a * r * c, np.where(s > 0, 0.62 * b, 1.38 * b) * r * s])


def tin_pan(k, sec, h, mat='tin', deep=0.12, turnin=0.95):
    """an open pressed pan with wired rim; sec(d) = outline grown by d"""
    k.tol = min(k.tol, 0.3); loft(k, [(0, sec(-0.18)), (0.12, sec(-0.03)), (0.3, sec(0)), (h - 0.10, sec(0)), (h - 0.05, sec(0.08)), (h, sec(0.06)), (h + 0.02, sec(-0.02))], mat, caps=(1, 0)); loft(k, [(deep, sec(-0.20)), (0.35, sec(-0.08)), (h + 0.02, sec(-0.05))], mat, caps=(1, 0), inside=True)


def mess_gb(k):
    """D-shaped mess tin with its lid pan set beside it, and two enamel mugs, one with tea"""
    a, b = 3.5, 2.15; sec = lambda d: dsec(a + d, b + d)
    with k.at((-2.6, 0.6, 0), rz(12)), k.use(rust=0.42, mud=0.6):
        tin_pan(k, sec, 4.0)
        for sd in (-1, 1): k.box(sd * a, -0.35, 2.9, sd * (a + 0.10), 0.35, 3.8, 'tin', bev=0.03, axis='z', upto=0); k.torus(0.22, 0.06, 'wire', axis='y', c=(sd * (a + 0.16), 0, 3.4), n=9, m=4, upto=0)
        a_ = np.linspace(0, 180, 13); k.pipe([(-(a + 0.2) * math.cos(math.radians(q)), -3.35 * math.sin(math.radians(q)), 3.4 - 3.2 * math.sin(math.radians(q)) * 0.55) for q in a_], 0.10, 'wire', n=6, steps=1, upto=2)
        disc(k, lambda t, s: np.stack([3.2 * s * np.cos(t), 1.4 * s * np.sin(t) - 0.35, 0 * t + 1.1], 1), 16, 2, 'stew', upto=1)
    with k.at((3.6, -2.4, 0), rz(-38)), k.use(rust=0.38, mud=0.5):
        tin_pan(k, lambda d: dsec(a + 0.1 + d, b + 0.1 + d), 1.7)
        k.pipe([(a - 0.1, 0.4, 1.5), (a + 0.6, 0.45, 1.75), (a + 3.0, 0.7, 1.6), (a + 4.4, 0.55, 1.45), (a + 4.6, 0, 1.4), (a + 4.4, -0.55, 1.45), (a + 3.0, -0.7, 1.6), (a + 0.6, -0.45, 1.75), (a - 0.1, -0.4, 1.5)], 0.10, 'wire', n=6, steps=3, upto=2)
        with k.at((-0.3, -0.5, 0.24), rz(25)): k.pipe([(-3.2, 0, 1.6), (-1.5, 0, 0.9), (0.4, 0, 0.25), (1.0, 0, 0.12)], 0.2, 'steel', sec=[(-0.17, -0.04), (0.17, -0.04), (0.17, 0.04), (-0.17, 0.04)], up=(0, 0, 1), steps=3, upto=1); disc(k, lambda t, s: np.stack([1.6 + 0.75 * s * np.cos(t), 0.48 * s * np.sin(t), 0.02 + 0.22 * s ** 2], 1), 14, 3, 'steel', upto=1); disc(k, lambda t, s: np.stack([1.6 + 0.75 * s * np.cos(t), 0.48 * s * np.sin(t), -0.02 + 0.22 * s ** 2], 1), 14, 3, 'steel', flip=True, upto=0)
    with k.at((3.6, 3.2, 0), rz(40)): mug(k)
    with k.at((-0.2, -4.2, 1.70), rz(-25) @ rx(90)), k.use(mud=0.7): mug(k, 'navy2')


def mess_de(k):
    """Kochgeschirr: kidney-shaped cooker with bail and strap loops, its lid with folding handle beside it, a drinking cup"""
    a, b, bd = 3.2, 1.85, 0.55; sec = lambda d: kidney(a + d, b + d, bd, 32, 2.5)
    with k.at((-2.2, 1.0, 0), rz(-10)), k.use(wear=1.4, rust=0.7, mud=0.8):
        tin_pan(k, sec, 5.0, 'cook')
        with k.use(rust=0.9): loft(k, [(3.6, sec(0.01)), (3.65, sec(0.09)), (3.8, sec(0.09)), (3.85, sec(0.01))], 'cook', caps=(0, 0), upto=0)
        for sd in (-1, 1): k.box(sd * (a - 0.02), 0.0, 3.9, sd * (a + 0.12), 0.8, 4.8, 'cook', bev=0.04, axis='z', upto=0)
        for z in (1.3, 3.0): k.pipe([(-0.75, b - 0.28, z), (-0.7, b + 0.02, z), (0.7, b + 0.02, z), (0.75, b - 0.28, z)], 0.07, 'steel', n=5, steps=1, upto=0)
        a_ = np.linspace(0, 180, 13); k.pipe([(-(a + 0.18) * math.cos(math.radians(q)), 0.4 - 2.7 * math.sin(math.radians(q)), 4.4 - 1.5 * math.sin(math.radians(q))) for q in a_], 0.10, 'wire', n=6, steps=1, upto=2)
    with k.at((3.8, -1.8, 0), rz(48)), k.use(wear=1.4, rust=0.7, mud=0.6):
        tin_pan(k, lambda d: kidney(a + 0.12 + d, b + 0.12 + d, bd, 32, 2.5), 2.0, 'cook')
        with k.at((-a - 0.2, 0, 1.2)): strap(k, [(0.05, 0, 0.5), (-0.5, 0, 0.55), (-2.6, 0, 0.35), (-3.6, 0, 0.3)], 0.65, 0.12, 'cook', steps=3, upto=2)
    with k.at((1.8, 4.2, 0), rz(100)):          # half-litre cup
        with k.use(wear=1.0): k.turn([(0.05, 0), (0.05, 1.45), (0, 1.55), (0.12, 1.66), (2.6, 1.80), (2.7, 1.88), (2.75, 1.80), (2.6, 1.72), (0.3, 1.58), (0.3, 0)], 'alu', 20, axis='z')
        k.pipe([(1.75, 0, 2.3), (2.5, 0, 2.3), (2.75, 0, 1.6), (2.5, 0, 0.9), (1.72, 0, 0.8)], 0.3, 'alu', sec=[(-0.05, -0.25), (0.05, -0.25), (0.05, 0.25), (-0.05, 0.25)], up=(0, 1, 0), steps=3, upto=2)


def rumjar(k):
    """one-gallon stoneware jar of the Supply Reserve Depot: buff body, brown shoulder, ear handle, cork; 12 in high"""
    k.tol = min(k.tol, 0.35)
    with k.use(zt=8.1, mud=1.6, smear=0.15): k.turn([(0.12, 0), (0.12, 3.0), (0, 3.15), (0.12, 3.38), (0.5, 3.46), (7.4, 3.46), (8.4, 3.34), (9.2, 2.86), (9.9, 2.05), (10.4, 1.35), (10.75, 1.05), (11.3, 0.98), (11.4, 1.18), (11.75, 1.20), (11.9, 1.05), (11.9, 0.62), (11.2, 0.60)], 'stone', 28, axis='z')
    with k.use(zt=0.0): k.pipe([(1.0, 0, 11.2), (1.9, 0, 11.5), (2.75, 0, 11.0), (3.05, 0, 10.0), (2.9, 0, 9.1), (2.55, 0, 8.7)], 0.34, 'stone', n=9, steps=4, upto=2)
    k.turn([(11.5, 0.58), (12.3, 0.64), (12.4, 0.55), (12.4, 0)], 'cork', 12, axis='z', upto=2)


# ---------------------------------------------------------------- trench club, signal pistols, wire cutters
def club(k):
    """home-made raiding club, 57 cm: ash helve, an iron pipe collar driven full of boot studs, leather wrist loop; lies on the ground"""
    with k.at((0, 0, 1.25), rz(6) @ ry(1.6)):
        with k.use(gx=1, hand=0.6, seed=9, smear=0.3), k.fine(0.3): k.turn([(-11.4, 0), (-11.4, 0.52), (-11.0, 0.72), (-10.2, 0.74), (-9.4, 0.56), (-3, 0.60), (4, 0.74), (6.4, 0.86), (11.2, 0.92), (11.4, 0.80), (11.4, 0)], 'ash', 12)
        with k.use(rust=2.2, wear=0.8): k.turn([(6.2, 0.84), (6.2, 1.06), (6.3, 1.12), (10.9, 1.12), (11.0, 1.06), (11.0, 0.90)], 'iron', 16)
        for r in range(4):
            for i in range(6): q = math.radians(60 * i + 30 * (r % 2)); c, s = math.cos(q), math.sin(q); stud(k, (6.8 + 1.2 * r, 1.12 * c, 1.12 * s), (0, c, s))
        for x in (-8.6, -8.42, -8.24, -4.6, -4.42): k.turn([(x - 0.09, 0.56), (x, 0.68), (x + 0.09, 0.57)], 'cord', 10, upto=0)
    k.pipe([(-10.6, -1.8, 1.4), (-11.8, -2.0, 0.5), (-14.2, -2.6, 0.12), (-15.6, -1.4, 0.12), (-14.8, 0.2, 0.12), (-12.4, -0.2, 0.5), (-10.7, -0.7, 1.6)], 0.1, 'leather', sec=[(-0.20, -0.06), (0.20, -0.06), (0.20, 0.06), (-0.20, 0.06)], up=(0, 0, 1), steps=4, upto=1)


def stud(k, p, d):
    with k.at(p, geo.look_frame(np.asarray(d, float))): k.turn([(-0.05, 0.28), (0.08, 0.28), (0.36, 0.15), (0.42, 0)], 'iron', 6, upto=2, share='stud')


def grip(k, x0, z0, mat, L=4.0, lean=0.42, frame=None):
    """pistol grip in the plane y = 0, sloping back from (x0, z0)"""
    p = [(x0 + 0.95, z0), (x0 - 0.75, z0), (x0 - 1.05 - lean * 1.2, z0 - 1.4), (x0 - 1.0 - lean * L, z0 - L), (x0 + 0.75 - lean * L, z0 - L - 0.12), (x0 + 0.85 - lean * 1.8, z0 - 1.7)]
    if frame:          # metal butt with a wooden plaque let into each side
        k.ext(G.rounded(p, 0.35, 2), -0.40, 0.40, frame, 'y', bev=0.14)
        for sd in (-1, 1): k.ext(geo.offset_poly(G.rounded(p, 0.35, 2) if geo.poly_area(np.array(p)) > 0 else G.rounded(p, 0.35, 2)[::-1], -0.20), sd * 0.36, sd * 0.54, mat, 'y', bev=0.10, upto=2); k.bolt((x0 - 0.1 - lean * L * 0.55, sd * 0.54, z0 - L * 0.55), (0, sd, 0), r=0.13, h=0.03, mat='steel', kind='slot')
    else: k.ext(G.rounded(p, 0.35, 2), -0.50, 0.50, mat, 'y', bev=0.22, seg=2)


def cartridge(k, p, yaw, r=0.52, L=2.6, col='red'):
    with k.at((p[0], p[1], r + 0.06), rz(yaw)): k.turn([(0, 0), (0, r + 0.08), (0.08, r + 0.10), (0.14, r)], 'brass', 12, upto=1, share='fc0' + col); k.turn([(0.12, r), (0.7, r + 0.01), (0.72, r - 0.02)], 'brass', 12, upto=1, share='fc1' + col); k.turn([(0.7, r - 0.02), (L, r - 0.02), (L + 0.03, r - 0.15), (L - 0.05, 0)], col, 12, upto=1, share='fc2' + col)


def flare_gb(k):
    """Pistol, Signal, No. 1 Mk III (Webley & Scott), all brass, 1 in bore, 4 in barrel; lies on its left side with three cartridges"""
    with k.at((-1.5, 0.6, 0.86), rz(18) @ rx(90)):
        with k.use(hand=0.1): 
            k.turn([(0.2, 0), (0.2, 0.74), (0.5, 0.78), (1.6, 0.78), (1.75, 0.66), (4.2, 0.62), (4.3, 0.70), (4.55, 0.70), (4.6, 0.62), (4.6, 0.52), (1.0, 0.50), (1.0, 0)], 'brass', 20)
            k.ext(G.rounded([(0.9, 0.35), (0.9, -1.0), (-0.2, -1.25), (-1.1, -1.0), (-1.55, 0.1), (-1.15, 0.75), (0.2, 0.75)], 0.22, 2), -0.36, 0.36, 'brass', 'y', bev=0.10)
            k.pipe([(0.7, 0, -0.95), (0.65, 0, -1.7), (0.1, 0, -2.0), (-0.55, 0, -1.7), (-0.75, 0, -1.15)], 0.09, 'brass', n=6, steps=4, upto=1); k.pipe([(0.1, 0, -1.1), (0.15, 0, -1.4), (0.35, 0, -1.65)], 0.08, 'steel', n=5, steps=2, upto=0)
            k.ext([(-1.5, 0.2), (-1.95, 0.9), (-1.75, 1.05), (-1.1, 0.7)], -0.14, 0.14, 'steel', 'y', bev=0.05, upto=1)
        grip(k, -1.25, -0.55, 'grip', 3.1, 0.40, 'brass'); k.torus(0.28, 0.06, 'steel', axis='y', c=(-2.9, 0, -4.0), n=9, m=4, upto=0)
        for y in (-0.38, 0.38): k.turn([(0, 0.17), (0.06, 0.17), (0.08, 0)], 'steel', 9, axis='y', c=(0.55, y if y > 0 else y - 0.08, -0.55), upto=0)
    for p, w, c in (((3.6, -1.8), 150, 'rcard'), ((4.6, 0.6), 100, 'gcard'), ((0.8, 4.0), 35, 'rcard')): cartridge(k, p, w, col=c)


def flare_de(k):
    """German signal pistol of the Hebel pattern of 1894: long steel barrel of 26.5 mm bore, top latch, wooden grip; 34 cm"""
    with k.at((-3.4, 0.8, 0.84), rz(-14) @ rx(90)):
        with k.use(wear=1.5, rust=0.4):
            k.turn([(0, 0), (0, 0.78), (0.2, 0.84), (2.2, 0.80), (2.5, 0.70), (9.0, 0.63), (9.1, 0.70), (9.4, 0.70), (9.45, 0.62), (9.45, 0.53), (3.0, 0.52), (3.0, 0)], 'dark', 20)
            k.ext(G.rounded([(2.3, 0.2), (2.3, -0.95), (0.4, -1.15), (-0.9, -1.0), (-1.4, 0.2), (-0.9, 0.85), (0.1, 0.9)], 0.22, 2), -0.38, 0.38, 'dark', 'y', bev=0.10)
            k.pipe([(1.6, 0, -0.95), (1.5, 0, -1.75), (0.7, 0, -2.05), (-0.2, 0, -1.7), (-0.45, 0, -1.1)], 0.09, 'dark', n=6, steps=4, upto=1); k.pipe([(0.7, 0, -1.0), (0.72, 0, -1.4), (0.95, 0, -1.7)], 0.09, 'steel', n=5, steps=2, upto=0)
            k.box(-1.0, -0.16, 0.7, 1.9, 0.16, 0.98, 'dark', bev=0.05, upto=1); k.ext([(-1.3, 0.3), (-1.9, 1.0), (-1.65, 1.15), (-0.9, 0.8)], -0.15, 0.15, 'steel', 'y', bev=0.05, upto=1)
        with k.use(wear=1.5, rust=0.4): k.pipe([(2.0, 0, -0.75), (2.15, 0, -1.5), (2.35, 0, -2.3), (2.9, 0, -2.75)], 0.2, 'dark', sec=[(-0.10, -0.26), (0.10, -0.26), (0.10, 0.26), (-0.10, 0.26)], up=(0, 1, 0), steps=3, upto=2)          # the lever that frees the barrel
        grip(k, -1.05, -0.5, 'grip', 3.8, 0.48); k.torus(0.28, 0.06, 'steel', axis='y', c=(-3.2, 0, -4.7), n=9, m=4, upto=0)
        k.turn([(-0.44, 0.24), (-0.40, 0.26), (0.40, 0.26), (0.44, 0.24), (0.44, 0)], 'steel', 9, axis='y', c=(1.9, 0, -0.55), upto=0)
    for p, w, c in (((1.6, 3.4), 80, 'gcard'), ((5.6, 2.0), 102, 'rcard'), ((5.2, -3.2), 170, 'gcard')): cartridge(k, p, w, 0.55, 3.2, c)


def cutters(k):
    """long-handled wire cutters, 21 in, steel jaws with a compound joint, tarred cord on the handles; lie on the ground"""
    with k.at((0, 0, 0.42), rz(-8)), k.use(rust=0.7, wear=1.4):
        for sd in (-1, 1):
            k.ext(G.rounded([(6.0, sd * 0.05), (7.6, sd * 0.02), (8.3, sd * 0.0), (8.9, sd * 0.55), (8.3, sd * 1.15), (7.0, sd * 1.35), (5.2, sd * 1.10), (4.4, sd * 0.4), (4.6, -sd * 0.35), (5.4, -sd * 0.3)], 0.15, 1), -0.02 + 0.10 * (sd - 1), 0.30 + 0.10 * (sd - 1), 'dark', 'z', bev=0.07)
            k.pipe([(5.0, -sd * 0.1, 0.05), (2.6, -sd * 1.0, 0.05), (0.2, -sd * 1.55, 0.05), (-4, -sd * 1.9, 0.02), (-12.4, -sd * 2.3, 0.0)], 0.30, 'dark', n=8, steps=3)
            with k.use(smear=0.3): k.pipe([(-5.0, -sd * 1.96, 0.01), (-9, -sd * 2.14, 0.0), (-12.0, -sd * 2.28, 0.0)], 0.42, 'laid2', n=9, steps=2)
        for x, y, z in ((5.1, 0.0, 0.28), (6.6, 0.75, 0.28), (6.6, -0.75, 0.08)): k.bolt((x, y, z), (0, 0, 1), r=0.34, h=0.16, mat='steel', kind='hex')


# ---------------------------------------------------------------- wall pieces, candle, rack
def wire_hooks(k):
    """two coils of field cable on hooks: a plank with three hand-forged hooks, one coil of black D5 wire, one of brown twisted cable, tails hanging. Back on x = 0; hangs with its lowest loop near z 0"""
    zt = 17.0
    with k.use(gx=0, gy=1, seed=3, smear=0.15): k.box(0, -11, zt - 1.7, 0.9, 11, zt + 1.7, 'oak', bev=0.12, axis='y')
    nails(k, [(0.9, y, zt + z) for y in (-10.5, 9.8) for z in (-0.9, 0.9)], (1, 0, 0), r=0.2)
    for y in (-9.3, -3.0, 5.4): k.pipe([(0.85, y, zt + 0.9), (1.05, y, zt - 0.4), (1.6, y, zt - 0.9), (2.5, y, zt - 0.7), (2.8, y, zt + 0.2)], 0.16, 'iron', n=6, steps=3, upto=2); k.box(0.88, y - 0.3, zt - 0.5, 1.02, y + 0.3, zt + 1.3, 'iron', bev=0.04, axis='z', upto=1)
    def coil(yc, R, n, mat, r, seed):
        g = np.random.RandomState(seed); N = 26 * n; q = np.linspace(-math.pi / 2, -math.pi / 2 + 2 * math.pi * n, N + 1)[:]; P = []
        for i, a in enumerate(q): t = i / N; rr = R * (1 + 0.035 * math.sin(3 * a * 1.01 + seed) + 0.05 * math.sin(a * 0.37 + seed * 2)); P.append((1.95 + 0.42 * math.sin(a * 0.31 + seed) + 0.25 * math.sin(a * 0.83), yc + 0.80 * rr * math.cos(a), zt - 0.52 - R * 1.12 + 1.12 * rr * math.sin(a)))
        k.pipe(P, r, mat, n=6, steps=1, upto=1)
        th = np.linspace(0, 2 * np.pi, 21); k.pipe([(1.95, yc + 0.80 * R * math.cos(a), zt - 0.52 - R * 1.12 + 1.12 * R * math.sin(a)) for a in th], r * (2.4 if k.lod > 1 else 2.0), mat, n=6, steps=1, caps=False, upto=3)
        return P
    P = coil(-3.0, 5.6, 7, 'cable', 0.14, 1); coil(5.4, 4.4, 6, 'braid', 0.17, 4)
    k.pipe([(1.95, -7.35, 11.4), (2.1, -7.5, 9.6), (2.5, -7.9, 6.0), (2.2, -8.2, 3.0), (2.5, -7.6, 0.6), (2.9, -7.8, 0.1)], 0.14, 'cable', n=6, steps=4, upto=1)


def candle(k):
    """stub of candle in a ration tin cut open as a lantern, wax run over the bottom"""
    r, h = 1.62, 4.6
    for f, rr in ((0, r), (1, r - 0.07)):          # wall with the front third cut away
        with k.use(rust=0.7): surf(k, lambda u, v, rr=rr: np.stack([rr * np.cos(np.radians(62 + 236 * u)), rr * np.sin(np.radians(62 + 236 * u)), 0.1 + v * (h - 0.1)], 1), 20, 3, 'tin', flip=bool(f), upto=3 if f == 0 else 2)
        with k.use(rust=0.7): surf(k, lambda u, v, rr=rr: np.stack([rr * np.cos(np.radians(-62 + 124 * u)), rr * np.sin(np.radians(-62 + 124 * u)), 0.1 + v * (0.85 + 0.12 * np.sin(u * 17))], 1), 10, 1, 'tin', flip=bool(f), upto=2)
    for sd in (-1, 1):          # the flaps bent out like doors
        def flap(u, v, sd=sd, f=0):          # the first part still follows the tin's wall, then it swings out
            q = np.clip((u - 0.2) / 0.8, 0, 1); a = np.radians(74 - 12 * np.clip(u / 0.2, 0, 1)); R = r + 0.015 + 0.035 * f; return np.stack([R * np.cos(a) + 1.5 * q - 0.1 * q * q, sd * (R * np.sin(a) + 0.75 * q ** 1.4), 1.0 + v * (h - 1.1)], 1)
        for f in (0, 1): surf(k, lambda u, v, sd=sd, f=f: flap(u, v, sd, f), 5, 2, 'tin', flip=(f == 1) == (sd > 0), upto=2 if f == 0 else 1)
    k.turn([(0.05, 0), (0.05, r - 0.05), (0, r), (0.12, r + 0.10), (0.24, r)], 'tin', 20, axis='z', upto=2); k.turn([(0.14, r - 0.05), (0.14, 0)], 'tin', 16, axis='z', upto=2)
    k.turn([(h - 0.12, r + 0.02), (h, r + 0.10), (h + 0.06, r), (h, r - 0.10)], 'tin', 20, axis='z', a0=62, a1=298, upto=1)
    disc(k, lambda t, s: np.stack([(1.15 + 0.2 * np.sin(3 * t)) * s * np.cos(t) - 0.1, (1.15 + 0.2 * np.cos(2 * t)) * s * np.sin(t), 0.15 + 0.32 * (1 - s ** 2)], 1), 18, 4, 'wax', upto=2)
    with bend(k, lambda V: V + np.column_stack([0.10 * np.sin(V[:, 2] * 1.3), 0.06 * np.sin(np.arctan2(V[:, 1], V[:, 0]) * 3 + V[:, 2]), 0 * V[:, 0]])): k.turn([(0.3, 0.62), (0.7, 0.50), (2.1, 0.46), (2.55, 0.50), (2.66, 0.42), (2.52, 0.2), (2.5, 0)], 'wax', 14, axis='z', c=(-0.1, 0, 0), upto=2)
    k.pipe([(-0.05, 0, 2.45), (0.0, 0, 2.75), (0.08, 0.03, 2.95)], 0.045, 'wick', n=5, steps=2, upto=1)
    k.pipe([(-0.5, -r * 0.95, h - 0.3), (-0.6, -r * 0.8, h + 1.6), (-0.6, 0, h + 2.5), (-0.6, r * 0.8, h + 1.6), (-0.5, r * 0.95, h - 0.3)], 0.06, 'wire', n=5, steps=4, upto=1)


def board_sign(seed, w, h, img, split=False):
    """small painted board nailed to a wall or post: back on x = 0, middle of its lower edge at the origin. A two-plank board takes pictures img (upper) and img + 1 (lower)"""
    def f(k):
        n = 2 if split else 1; hh = h / n
        for i in range(n):
            g = np.random.RandomState(seed + i); e = g.uniform(-0.3, 0.3, 4); jag = [(-w / 2 + e[0], hh * i + 0.05), (w / 2 + e[1], hh * i + 0.05), (w / 2 + e[2], hh * (i + 1) - 0.05), (-w / 2 + e[3], hh * (i + 1) - 0.05)]
            with k.use(gx=0, gy=1, seed=seed + i, smear=0.2):
                k.ext(jag, 0.45, 1.05, 'oak', 'x', bev=0.08); x = 1.058 + 0.0 * i
                surf(k, lambda u, v: np.stack([x + 0 * u, (-w / 2 + 0.36) * (1 - u) + (w / 2 - 0.36) * u, hh * i + 0.14 + v * (hh - 0.28)], 1), 1, 1, 'board', upto=3, lo=(1, 1)); k.charts[-1]['fx'] = ('img', img + (n - 1 - i))
        for y in (-w * 0.36, w * 0.36):
            with k.use(gx=0, gz=1, seed=seed + 9): k.box(0, y - 0.8, -0.8 if split else 0.3, 0.46, y + 0.8, h + (0.8 if split else -0.3), 'oak', bev=0.06, axis='z', upto=2)
            nails(k, [(1.05, y + dy, hh * (i + 0.5) + dz) for i in range(n) for dy, dz in ((-0.3, hh * 0.28), (0.3, -hh * 0.28))], (1, 0, 0), r=0.17)
    f.__name__ = 'sign_%d' % seed; return f


# our own brush alphabet: strokes on a 4 x 6 grid, y up
GL = {'A': '0,0 2,6 4,0|0.8,2.2 3.2,2.2', 'B': '0,0 0,6 2.6,6 3.6,5.2 3.4,3.8 2.4,3.2 0,3.2|2.4,3.2 3.8,2.4 3.8,0.9 2.6,0 0,0', 'C': '3.8,4.8 2.8,6 1.2,6 0.1,4.6 0.1,1.4 1.2,0 2.8,0 3.8,1.2', 'D': '0,0 0,6 2,6 3.7,4.6 3.7,1.4 2,0 0,0', 'E': '3.6,6 0,6 0,0 3.7,0|0,3.1 2.8,3.1', 'F': '3.6,6 0,6 0,0|0,3.1 2.8,3.1', 'G': '3.8,4.8 2.8,6 1.2,6 0.1,4.6 0.1,1.4 1.2,0 2.8,0 3.8,1.1 3.8,2.8 2.3,2.8',
      'H': '0,0 0,6|3.8,0 3.8,6|0,3.1 3.8,3.1', 'I': '0.6,0 0.6,6', 'K': '0,0 0,6|3.7,6 0.1,2.6|1.3,3.6 3.9,0', 'L': '0,6 0,0 3.5,0', 'M': '0,0 0.3,6 2.4,1.8 4.5,6 4.8,0', 'N': '0,0 0,6 3.8,0 3.8,6', 'O': '2,6 0.8,5.7 0.1,4.4 0.1,1.6 0.8,0.3 2,0 3.2,0.3 3.9,1.6 3.9,4.4 3.2,5.7 2,6', 'P': '0,0 0,6 2.7,6 3.8,5 3.6,3.5 2.5,2.8 0,2.8',
      'R': '0,0 0,6 2.7,6 3.8,5 3.6,3.6 2.5,3 0,3|2,3 3.9,0', 'S': '3.7,4.9 2.8,6 1.1,6 0.2,5 0.4,3.7 3.4,2.5 3.8,1.2 2.8,0 1.1,0 0.1,1.1', 'T': '2,0 2,6|0,6 4,6', 'U': '0,6 0,1.4 1.1,0 2.7,0 3.8,1.4 3.8,6', 'V': '0,6 2,0 4,6', 'W': '0,6 1.2,0 2.6,4.4 4,0 5.2,6', 'Y': '0,6 2,3 4,6|2,3 2,0', 'X': '0,0 4,6|0,6 4,0', 'Z': '0,6 3.8,6 0,0 3.9,0',
      '1': '0.4,4.8 1.6,6 1.6,0', '2': '0.1,4.8 1,6 2.8,6 3.7,4.8 3.4,3.4 0,0 3.9,0', '4': '3,0 3,6 0,2 4,2', '!': '0.6,6 0.6,1.8|0.6,0.3 0.6,0', '>': '0,3 7,3|5,4.6 7.2,3 5,1.4', '-': '0.4,3 2.6,3'}


def brush_board(lines, w, h, bg, ink, seed):
    """a hand-painted board: worn ground colour with alpha, capitals built from brush strokes with uneven weight, spacing and slope. lines: [(text, height, baseline)] as shares of h"""
    from PIL import Image, ImageDraw, ImageFilter
    g = np.random.RandomState(seed); S = 2; im = Image.new('L', (w * S, h * S), 0); d = ImageDraw.Draw(im)
    for t, hs, yb in lines:
        u = hs * h * S / 6.0; adv = lambda c: (2.2 if c == ' ' else max(float(p.split(',')[0]) for q in GL[c].split('|') for p in q.split()) + 1.75) * u; W = sum(adv(c) for c in t); fx = min(1.0, 0.90 * w * S / W); x = (w * S - W * fx) / 2 + g.uniform(-0.02, 0.02) * w * S; y0 = yb * h * S; sl = g.uniform(-0.012, 0.012)
        for c in t:
            if c != ' ':
                k = g.uniform(0.94, 1.06); ox, oy, sh = g.uniform(-0.12, 0.12) * u, g.uniform(-0.16, 0.16) * u, g.uniform(-0.03, 0.05)
                for q in GL[c].split('|'):
                    P = np.array([[float(v) for v in p.split(',')] for p in q.split()]); P = np.vstack([a + (b - a) * np.linspace(0, 1, 14)[:, None] for a, b in zip(P[:-1], P[1:])]); r = 0.52 * u * g.uniform(0.88, 1.12)
                    for i, (a, b) in enumerate(P): X, Y = x + ox + (a + sh * b) * u * k * fx, y0 - oy - b * u * k + sl * (x - w * S / 2); rr = r * (1.0 - 0.18 * i / len(P)) * (1 + 0.05 * math.sin(i * 0.9)); d.ellipse((X - rr * max(fx, 0.8), Y - rr, X + rr * max(fx, 0.8), Y + rr), fill=255)
            x += adv(c) * fx * g.uniform(0.96, 1.04)
    m = np.asarray(im.filter(ImageFilter.GaussianBlur(2)).resize((w, h), Image.LANCZOS), np.float32) / 255; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); n1 = T.fbm(xx / 9, yy / 5, 0 * xx + seed, 3, seed=5); n2 = T.fbm(xx / 260, yy / 14, 0 * xx + seed, 4, seed=6)
    m = M.smoothstep(0.38, 0.62, m + 0.16 * n1) * (0.90 + 0.10 * n2); c = np.asarray(bg, np.float32) * (1 + 0.10 * n2[..., None]); c = c + (np.asarray(ink, np.float32) - c) * m[..., None]; ed = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy)); al = np.clip(1 - 0.9 * M.smoothstep(0.22, 0.42, n2 + 0.35 * n1 - 0.12) * (1 - 0.5 * m), 0.05, 1) * M.smoothstep(0, 9, ed + 6 * n1)
    return np.concatenate([c, al[..., None]], 2).astype(np.float32)


def rifle_rack(k):
    """arms rack of trench timber for six rifles: floor rail with butt cups, notched top rail, two trestle ends. Rifles stand with their muzzles towards +x"""
    W, H = 24.0, 34.0
    for sd in (-1, 1):
        with k.use(gx=-0.17, gz=0.985, seed=5 + sd, mud=3): k.ext([(-8.4, 0), (-5.6, 0), (2.6, H), (0.2, H)], sd * W, sd * (W - 1.5), 'pine', 'y', bev=0.12)
        with k.use(gx=-0.29, gz=0.957, seed=8 + sd, mud=3): k.ext([(6.2, 0), (8.6, 0), (1.3, 24.4), (-1.4, 23.6)], sd * (W - 1.55), sd * (W - 2.9), 'pine', 'y', bev=0.12)
        with k.use(gx=1, seed=11 + sd, mud=3): k.box(-7.4, sd * (W + 0.05), 3.4, 8.2, sd * (W + 1.0), 6.0, 'pine', bev=0.12, axis='x')
        k.bolt((-0.9, sd * (W - 2.9), 22.6), (0, -sd, 0), r=0.36, h=0.2, mat='iron')
        for x, z in ((-6.0, 4.7), (6.8, 4.7)): k.bolt((x, sd * (W + 1.0), z), (0, sd, 0), r=0.36, h=0.2, mat='iron')
    with k.use(gx=0, gy=1, seed=20, mud=4, smear=0.35):
        k.box(-8.8, -W + 0.1, 1.8, -2.4, W - 0.1, 2.9, 'pine', bev=0.12, axis='y'); k.box(-2.9, -W + 0.1, 2.9, -1.9, W - 0.1, 4.6, 'pine', bev=0.12, axis='y'); k.box(-9.1, -W + 0.1, 2.9, -8.2, W - 0.1, 4.2, 'pine', bev=0.12, axis='y')
    # top rail: a board on edge with six rounded notches lined with sacking
    n = 6; p = 2 * (W - 2.2) / n; ys = [-(W - 2.2) + p * (i + 0.5) for i in range(n)]; o = [(-W + 1.5, 0), (W - 1.5, 0), (W - 1.5, 5.2)]
    for y in ys[::-1]: o += [(y + 1.35, 5.2)] + [(y + 1.0 * math.cos(a), 2.9 + 1.0 * math.sin(a)) for a in np.linspace(0, -math.pi, 7)] + [(y - 1.35, 5.2)]
    o += [(-W + 1.5, 5.2)]
    with k.at((1.6, 0, H - 6.4)), k.use(gx=0, gy=1, seed=23, hand=0.4): k.ext(o, 0.1, 1.3, 'pine', 'x', bev=0.0)
    for i, y in enumerate(ys):
        with k.at((1.6, y, H - 6.4 + 2.9)), k.use(seed=i): surf(k, lambda u, v: np.stack([-0.05 + 1.5 * v, 0.93 * np.cos(-np.pi * u) * (1 + 0.1 * np.sin(5 * u + 3 * v)), 0.93 * np.sin(-np.pi * u) + 0.03], 1), 8, 2, 'burlap', upto=1); surf(k, lambda u, v: np.stack([1.36 + 0.03 * np.sin(6 * u), (u - 0.5) * 2.9, -1.7 + 1.0 * v + 0.12 * np.sin(5 * u)], 1), 4, 2, 'burlap', upto=1)
    for i, y in enumerate(ys): surf(k, lambda u, v, y=y: np.stack([2.95 + 0 * u, y + (u - 0.5) * 2.2, H - 6.0 + v * 1.5], 1), 1, 1, 'rule', upto=0, lo=(1, 1)); k.charts[-1]['fx'] = ('img', 3 + i)
    nails(k, [(2.9, sd * (W - 2.2), H - 6.4 + z) for sd in (-1, 1) for z in (1.2, 3.8)], (1, 0, 0), r=0.2)


# ---------------------------------------------------------------- table of specs
MEMBERS = {'kit_gb': ('tk_phone_gb', 'tk_bombs_mills', 'tk_respirator_gb', 'tk_bottle_gb', 'tk_mess_gb', 'tk_rumjar', 'tk_flare_gb', 'tk_cutters', 'tk_sign_gb_gas', 'tk_sign_gb_low'),
           'kit_de': ('tk_phone_de', 'tk_grenades_de', 'tk_gasmask_de', 'tk_bottle_de', 'tk_mess_de', 'tk_flare_de', 'tk_club', 'tk_sign_de_head', 'tk_sign_de_dugout'),
           'kit_room': ('tk_map_table', 'tk_rifle_rack', 'tk_candle', 'tk_wire_hooks')}


def sign_pics():
    W, K = (0.355, 0.34, 0.285), (0.055, 0.052, 0.048); B, C = (0.085, 0.085, 0.082), (0.40, 0.39, 0.34); two = lambda a: [a[:len(a) // 2], a[len(a) // 2:]]
    return two(brush_board([('WIND', 0.26, 0.38), ('DANGEROUS', 0.24, 0.76), ('GAS ALERT ON', 0.11, 0.94)], 1000, 600, W, K, 3)) + [brush_board([('KEEP LOW', 0.38, 0.53), ('OTTER LANE  >', 0.24, 0.87)], 1000, 400, W, K, 5), brush_board([('KOPF RUNTER!', 0.34, 0.50), ('FEIND SIEHT EIN', 0.23, 0.85)], 1000, 400, B, C, 8)] + two(brush_board([('UNTERSTAND 4', 0.19, 0.27), ('12 MANN', 0.11, 0.445), ('GASVORHANG', 0.15, 0.72), ('SCHLIESSEN', 0.15, 0.92)], 1000, 640, B, C, 11))


def a4(img): return np.concatenate([img, np.ones(img.shape[:2] + (1,), np.float32)], 2)


def plates():
    W = dict(bg=(0.10, 0.095, 0.085), ink=(0.42, 0.40, 0.34))
    return [a4(label_img(['TELEPHONE SET D', 'MARK III', '', 'TO CALL DEPRESS KEY', 'TO SPEAK PRESS SWITCH', 'IN HANDLE', 'DISCONNECT CELLS', 'WHEN NOT IN USE'], 440, 460, sizes=[0.08, 0.08, 0.02, 0.055, 0.055, 0.055, 0.055, 0.055], **W)), a4(label_img(['A .-   N -.', 'B -... O ---', 'D -..  R .-.', 'E .    S ...', 'I ..   T -', 'M --   U ..-'], 300, 480, **W)),
            a4(label_img(['LEITUNG 1', 'LEITUNG 2', 'ERDE', '', 'NICHT OHNE', 'BEFEHL', 'VERBINDEN'], 380, 460, sizes=[0.09, 0.09, 0.09, 0.03, 0.06, 0.06, 0.06], **W)), a4(label_img(['FELDFERNSPRECHER', 'Nr. 4183   1917'], 460, 230, sizes=[0.2, 0.2], **W))]


def table_pics():
    from PIL import Image, ImageDraw
    r = Image.new('RGB', (1200, 130), (92, 74, 42)); d = ImageDraw.Draw(r)
    for i in range(121): d.line((i * 10, 0, i * 10, 46 if i % 10 == 0 else 32 if i % 5 == 0 else 20), fill=(16, 14, 12), width=2)
    for i in range(12): d.text((i * 100 + 6, 48), str(i), fill=(16, 14, 12), font=M.font(34))
    p = Image.new('RGB', (400, 560), (112, 106, 86)); d = ImageDraw.Draw(p); d.text((60, 24), 'MESSAGES', fill=(20, 20, 20), font=M.font(40)); g = np.random.RandomState(5)
    for i in range(11):
        d.line((24, 120 + i * 38, 376, 120 + i * 38), fill=(60, 60, 58), width=1); x = 32
        while i < 7 and x < g.uniform(280, 370): w = g.uniform(14, 44); d.line([(x + j * w / 6, 112 + i * 38 - (6 if j % 2 else 0) - g.uniform(0, 5)) for j in range(7)], fill=(35, 38, 62), width=2); x += w + 9
    f = lambda im: a4(np.asarray(im, np.float32) / 255); return [map_art(), f(r), f(p)] + [a4(label_img([str(i + 1)], 120, 82, (0.36, 0.34, 0.28), frame=False, sizes=[0.6])) for i in range(6)]


def table():
    a, b, h, zl = 6.8, 3.1, 8.0, 6.3
    joints = [T.comb((x if s > 0 else x, -b - 0.02, z0), (0.55 * s, 0, 0), (0, 0, dz), n) for x, s in ((-a, 1), (a, -1)) for z0, dz, n in ((0.05, zl - 0.1, 14), (zl + 0.1, h - zl - 0.15, 4))]
    joints += [dict(j, o=j['o'] * [1, -1, 1]) for j in joints] + [T.comb((sx * (a + 0.02), sy * b, z0), (0, -sy * 0.55, 0), (0, 0, dz), n) for sx in (-1, 1) for sy in (-1, 1) for z0, dz, n in ((0.05, zl - 0.1, 14), (zl + 0.1, h - zl - 0.15, 4))]
    for j in joints:
        nn = np.cross(j['u'], j['v']); j['flip'] = 1
        out = j['o'] * [1 if abs(nn[0]) > 1e-6 else 0, 1 if abs(nn[1]) > 1e-6 else 0, 0]
        if nn @ out < 0: j['o'], j['u'] = j['o'] + j['u'], -j['u']
    W, H, L = 3.5, 5.6, 11.2; co = (0.055, 0.05, 0.04)
    ms = [M.mark((-9.0, 2.4 - W - 0.02, 1.2), (18, 0, 0), (0, 0, 3.6), ['12 GRENADES, HAND, No. 5', 'MARK I   7. 17   ^'], (1.0, 0.85), co, t=0.12), M.mark((9.0, 2.4 + W + 0.02, 1.2), (-18, 0, 0), (0, 0, 3.6), ['12 GRENADES, HAND, No. 5', 'MARK I   7. 17   ^'], (1.0, 0.85), co, t=0.12)]
    md = [M.mark((-7.6, -6.62, 0.9), (15.2, 0, 0), (0, 0, 3.4), ['6 STIELHANDGR. 17', 'B.Z. 5 1/2 SEK.'], (1.05, 0.85), co, t=0.12), M.mark((7.6, 6.62, 0.9), (-15.2, 0, 0), (0, 0, 3.4), ['6 STIELHANDGR. 17', 'B.Z. 5 1/2 SEK.'], (1.05, 0.85), co, t=0.12)]
    st = []
    for x0, x1 in ((-9.05, 1.85),): st += [T.stitch((x0, 2.4 - 2.7 + 0.35, 0.35), (x1 - x0, 0, 0), n=(0, -1, 0)), T.stitch((x0, 2.4 - 2.7 + 0.35, 7.2), (x1 - x0, 0, 0), n=(0, -1, 0))]
    sb = [T.stitch((0.0, -2.15, 0.8), (0, 0.25, 6.6), n=(0, -1, 0)), T.stitch((-5.2, -2.0, 1.3), (10.4, 0, 0), n=(0, -1, 0)), T.stitch((-5.3, -3.1, 5.0), (10.6, 0, 0), n=(0, -1, 0)), T.stitch((-5.2, -3.1, 5.1), (0, 0.3, 4.4), n=(0, -1, 0)), T.stitch((5.2, -3.1, 5.1), (0, 0.3, 4.4), n=(0, -1, 0))]
    for s_ in sb: s_['t'] = 0.8
    G3 = (0, 0.5, 1.3, 2.6, 0.45)          # small things: finer far versions than the guns'
    return {
        'tk_phone_gb': lambda: T.spec(phone_gb, 'kit_gb', 1024, marks=st, pics=plates(), res=0.2, drop=G3, surface='wood', inf='Telephone Set D Mk III'),
        'tk_bombs_mills': lambda: T.spec(bombs_mills, 'kit_gb', 1024, [cube(-11.3, -1.2, 0, 11.3, 6.0, 5.8)], marks=ms, res=0.25, drop=G3, surface='wood', inf='box of No. 5 bombs'),
        'tk_respirator_gb': lambda: T.spec(respirator_gb, 'kit_gb', 1024, marks=sb, res=0.2, drop=G3, surface='cloth', inf='Small Box Respirator haversack'),
        'tk_phone_de': lambda: T.spec(phone_de, 'kit_de', 1024, marks=joints + [M.mark((-3.0, 3.13, 2.4), (6, 0, 0), (0, 0, 2.2), ['F. SPR. 7'], (1.0,), (0.07, 0.06, 0.05), t=0.12)], pics=plates(), res=0.2, drop=G3, surface='wood', inf='Feldfernsprecher'),
        'tk_grenades_de': lambda: T.spec(grenades_de, 'kit_de', 1024, [cube(-8.7, -6.7, 0, 8.7, 9.6, 5.2)], marks=md, res=0.25, drop=G3, surface='wood', inf='case of stick grenades'),
        'tk_gasmask_de': lambda: T.spec(gasmask_de, 'kit_de', 1024, res=0.2, drop=G3, inf='leather mask and its tin'),
        'tk_bottle_gb': lambda: T.spec(bottle_gb, 'kit_gb', 512, res=0.15, drop=G3, surface='cloth', inf='Mk VI water bottle'),
        'tk_mess_gb': lambda: T.spec(mess_gb, 'kit_gb', 1024, res=0.18, drop=G3, inf='mess tin and mugs'),
        'tk_rumjar': lambda: T.spec(rumjar, 'kit_gb', 512, marks=[M.mark((-1.6, -3.5, 4.4), (3.2, 0, 0), (0, 0, 2.2), ['S.R.D.'], (1.15,), (0.075, 0.06, 0.05), t=0.5)], res=0.2, drop=G3, surface='default', inf='S.R.D. rum jar'),
        'tk_flare_gb': lambda: T.spec(flare_gb, 'kit_gb', 512, res=0.15, drop=G3, inf='signal pistol No. 1 Mk III'),
        'tk_cutters': lambda: T.spec(cutters, 'kit_gb', 512, res=0.2, drop=G3, inf='wire cutters'),
        'tk_sign_gb_gas': lambda: T.spec(board_sign(11, 22, 13, 0, True), 'kit_gb', 512, pics=sign_pics(), res=0.25, drop=G3, surface='wood', ground=None, inf='board: wind dangerous'),
        'tk_sign_gb_low': lambda: T.spec(board_sign(15, 20, 8, 2), 'kit_gb', 512, pics=sign_pics(), res=0.25, drop=G3, surface='wood', ground=None, inf='board: keep low, Otter Lane'),
        'tk_bottle_de': lambda: T.spec(bottle_de, 'kit_de', 512, res=0.15, drop=G3, surface='cloth', inf='Feldflasche 07'),
        'tk_mess_de': lambda: T.spec(mess_de, 'kit_de', 1024, res=0.18, drop=G3, inf='Kochgeschirr and cup'),
        'tk_flare_de': lambda: T.spec(flare_de, 'kit_de', 512, res=0.15, drop=G3, inf='Hebel signal pistol'),
        'tk_club': lambda: T.spec(club, 'kit_de', 512, res=0.2, drop=G3, surface='wood', inf='trench club'),
        'tk_sign_de_head': lambda: T.spec(board_sign(21, 20, 8, 3), 'kit_de', 512, pics=sign_pics(), res=0.25, drop=G3, surface='wood', ground=None, inf='board: heads down'),
        'tk_sign_de_dugout': lambda: T.spec(board_sign(25, 20, 13, 4, True), 'kit_de', 512, pics=sign_pics(), res=0.25, drop=G3, surface='wood', ground=None, inf='board: dugout 4'),
        'tk_rifle_rack': lambda: T.spec(rifle_rack, 'kit_room', 1024, [[(x, y, z) for y in (-25, 25) for x, z in ((-9, 0), (8.6, 0), (-9, 5), (3, 34), (0, 34))]], pics=table_pics(), res=0.4, drop=(0, 0.7, 2.5, 6), surface='wood', inf='rifle rack'),
        'tk_candle': lambda: T.spec(candle, 'kit_room', 512, res=0.12, drop=G3, inf='candle in a tin'),
        'tk_wire_hooks': lambda: T.spec(wire_hooks, 'kit_room', 1024, res=0.25, drop=(0, 0.6, 2.5, 6, 0.6), surface='wood', ground=None, inf='field cable on hooks'),
        'tk_map_table': lambda: T.spec(map_table, 'kit_room', 2048, [cube(-24, -14, 28.5, 24, 14, 30.7), cube(-22, -12, 0, -19, 12, 29), cube(19, -12, 0, 22, 12, 29)], pics=table_pics(), res=0.45, drop=(0, 0.7, 2.5, 6), surface='wood', inf='map table'),
    }


def specs():
    import p_trenchkit as K
    return {n: (lambda n=n: K.one(n)) for n in table()}
