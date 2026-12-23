"""Ammunition for the two mortars: the 6-inch Newton bomb (bomb_newton, ammo_newton) and the 7.58 cm shell of the leichter Minenwerfer
(bomb_minenwerfer, ammo_minenwerfer). The ammo_* piles fit inside the bounds of ammo_box_mortar. The British bomb is life size; the German shell is
1.8 times, like the gun it belongs to. Sources and dimensions: design/trench_guns/README.md. AI-generated (Claude) for skink52, 22 Dec 2026.
"""
import math
import numpy as np
import geo
import tw_gunkit as G
import tw_gunmat as M
from p_mortars import I, S_, spec, cube

NAMES = ['bomb_newton', 'ammo_newton', 'bomb_minenwerfer', 'ammo_minenwerfer']
BR = 2.99 * I                              # the Newton bomb's greatest radius
MR = 37.4 * S_                             # the Minenwerfer shell's


def newton_bomb(k, live=True):
    """along +x, tail at x 0, 23.35 in long: cast body with two bearing bands, four sheet vanes tied with wire into a square tail. live: fuzed and charged; otherwise the transit plug and an empty tail, as stored"""
    b = 2.86 * I; u = lambda q: q * I
    k.turn([(u(5.1), 0.0), (u(5.25), 0.30), (u(6.4), 1.0), (u(8.0), 1.72), (u(10.0), 2.35), (u(12.0), 2.72), (u(13.6), b - 0.04), (u(14.25), b), (u(14.35), BR), (u(15.25), BR), (u(15.35), b), (u(16.4), b)], 'ochre', 26, sa=50)
    k.turn([(u(16.4), b), (u(21.6), b), (u(21.7), BR), (u(22.4), BR), (u(22.55), b), (u(22.95), b - 0.12), (u(23.25), b - 0.5), (u(23.35), b - 0.95), (u(23.35), 1.15)], 'ochre', 26, sa=50)
    k.turn([(u(17.05), b + 0.03), (u(18.05), b + 0.03)], 'bgreen', 26, sa=80); k.turn([(u(20.75), b + 0.03), (u(21.2), b + 0.03)], 'bred', 26, sa=80)
    if not live:
        with k.use(wear=1.4): k.turn([(u(23.3), 1.6), (u(23.6), 1.55), (u(23.65), 1.15), (u(23.95), 1.05), (u(24.0), 0.95), (u(24.0), 0)], 'dark', 16, fx=('slot',))
    else:          # fuze: gaine flange, body, safety cap
        k.turn([(u(23.3), 1.55), (u(23.55), 1.5), (u(23.6), 1.2), (u(23.9), 1.15), (u(24.0), 0.95), (u(24.5), 0.82), (u(24.65), 0.6), (u(24.65), 0)], 'brass', 16)
    t = 0.085; w = 2.9 * I
    for a in (0, 90):          # crossed vanes: two sheets through the axis, ribbed
        with k.at((0, 0, 0), geo.rot('x', a + 45)):
            for s in (-1, 1):
                k.ext([(0.0, s * 0.35), (0.0, s * (w - 0.3)), (0.3, s * w), (u(9.6), s * w), (u(10.0), s * (w - 0.35)), (u(10.0), s * 2.2), (u(7.6), s * 1.45), (u(5.2), s * 0.3)], -t, t, 'tail', 'y', bev=0.03, sa=30)
            for x in (2.4, 4.2) if k.par.get('fine') else (): k.pipe([(u(x), t + 0.05, -w + 0.2), (u(x), t + 0.05, w - 0.2)], 0.1, 'tail', steps=1, n=5, upto=0)
    for a in range(4):          # wire ties from vane to vane, square and diagonal, with clips at the ends
        with k.at((0, 0, 0), geo.rot('x', 90 * a)):
            d = w * math.cos(math.radians(45)) - 0.05; k.box(0.7, -d + 0.05, d - 0.5, 1.5, -d + 0.35, d + 0.1, 'tail', bev=0.03); k.box(0.7, d - 0.35, d - 0.5, 1.5, d - 0.05, d + 0.1, 'tail', bev=0.03)
            for x0, x1 in ((2.4, 2.4), (4.1, 4.1), (5.7, 5.7), (2.4, 4.1)): k.pipe([(u(x0), -d, d), (u(x1), d, d)], 0.1, 'tail', steps=1, n=5, caps=False, upto=1)
            k.pipe([(1.1, -d, d), (1.1, d, d)], 0.13, 'tail', steps=1, n=5, caps=False, upto=1)
    k.turn([(0.15, 0), (0.15, 0.42), (0.3, 0.5), (u(1.9), 0.5), (u(2.2), 0.4)], 'brass' if live else 'tail', 10)          # .303 blank that fires the charge
    if live:
        for a in range(4):          # guncotton bags tied between the vanes
            with k.at((u(3.3), 0, 0), geo.rot('x', 90 * a)): k.turn([(-1.5, 0.0), (-1.45, 0.35), (-1.0, 0.72), (0.0, 0.82), (1.0, 0.70), (1.5, 0.32), (1.55, 0)], 'linen', 8, c=(0, 0, 1.05))


def riv(k, p, d, r=0.17, h=0.12, mat='tail'):
    with k.at(p, geo.look_frame(d)): k.turn([(-0.02, r), (h, r * 0.6), (h, 0)], mat, 6, upto=0, share=('riv', mat, r), sa=80)


def mw_shell(k):
    """along +x, base at x 0, 337 mm long: ribbed driving band, two bearing bands, screwed conical head, L.W.M.Z. 16 fuze"""
    u = lambda q: q * S_; b = MR - 0.09
    k.turn([(0, 0), (0, 0.55), (0.12, 0.6), (0.12, 1.7), (0, 1.78), (0, b - 0.18), (0.15, b), (u(17), b)], 'dark', 24, sa=50); k.turn([(-0.05, 0), (-0.05, 0.62), (0.13, 0.7)], 'brass', 14, sa=40)
    for i in range(6): a = math.radians(60 * i); k.turn([(0.08, 0), (0.08, 0.25), (0.13, 0.27)], 'void', 6, c=(0, 1.2 * math.cos(a), 1.2 * math.sin(a)), upto=0, share=('port',))
    k.turn([(u(17), b), (u(17.5), MR + 0.12), (u(25), MR + 0.12), (u(25.5), b)], 'copper', 24, sa=40)
    k.turn([(u(25.5), b), (u(62), b), (u(63), MR), (u(72), MR), (u(73), b), (u(150), b)], 'mwgrey', 26, sa=50); k.turn([(u(150), b), (u(222), b), (u(223), MR), (u(236), MR), (u(237), b), (u(272), b), (u(278), MR - 0.05), (u(279), MR - 0.22), (u(297), 2.34), (u(297.5), 2.2)], 'mwgrey', 26, sa=40)
    with k.use(wear=1.3): k.turn([(u(297.5), 2.16), (u(298), 2.26), (u(303), 2.1), (u(303.5), 1.98), (u(330), 0.76), (u(331), 0.62), (u(336), 0.52), (u(337), 0.4), (u(337), 0)], 'brass', 20, sa=40)
    k.turn([(u(306), 1.86), (u(306.2), 1.95), (u(309), 1.82), (u(309.2), 1.70)], 'dark', 20, upto=0)
    k.turn([(u(182), b + 0.03), (u(190), b + 0.03)], 'bblack', 26, sa=80)


def crate(k, x0, y0, x1, y1, h, th=0.75, boards=2, mat='pine', z=0.0, key=0, battens=True):
    """an open nailed box: boarded long sides, end boards with rope loops, slatted floor"""
    sd = 100 + key; bh = h / boards; g = 0.05
    for i in range(boards):
        a, b = z + bh * i + g * (k.lod < 3), z + bh * (i + 1) - g * (k.lod < 3)
        for j, y in enumerate((y0, y1 - th)):
            with k.use(gx=1, seed=sd + 3 * i + j): k.box(x0, y, a, x1, y + th, b, mat, bev=0.08, corner=0.12)
        for j, x in enumerate((x0, x1 - th)):
            with k.use(gx=0, gy=1, seed=sd + 9 + 3 * i + j): k.box(x + 0.02, y0 + th + 0.02, a, x + th - 0.02, y1 - th - 0.02, b, mat, bev=0.08, corner=0.1)
    n = max(2, int(round((y1 - y0 - 2 * th) / 4.5)))
    for i in range(n):
        w = (y1 - y0 - 2 * th) / n
        with k.use(gx=1, seed=sd + 20 + i, td=0.7): k.box(x0 + th, y0 + th + w * i + 0.05, z + 0.2, x1 - th, y0 + th + w * (i + 1) - 0.05, z + 0.2 + th * 0.8, mat, bev=0.05, corner=0.08)
    if battens:
        for x in (x0 + 3.2, x1 - 4.7):
            for s, y in ((-1, y0), (1, y1)):
                with k.use(gx=0, gz=1, seed=sd + 30): k.box(x, y, z + 0.1, x + 1.5, y + s * 0.42, z + h - 0.1, mat, bev=0.08, upto=2)
                for q in (0.25, 0.75): riv(k, (x + 0.75, y + s * 0.42, z + h * q), (0, s, 0), r=0.13, h=0.05, mat='iron')
    ym = (y0 + y1) / 2
    for s, x in ((-1, x0), (1, x1)):
        with k.use(mud=0): k.pipe([(x - s * 0.2, ym - 2.2, z + h * 0.72), (x + s * 0.65, ym - 2.0, z + h * 0.70), (x + s * 1.1, ym - 1.3, z + h * 0.52), (x + s * 1.15, ym, z + h * 0.45), (x + s * 1.1, ym + 1.3, z + h * 0.52), (x + s * 0.65, ym + 2.0, z + h * 0.70), (x - s * 0.2, ym + 2.2, z + h * 0.72)], 0.3, 'rope', steps=2 if k.lod == 0 else 1, n=6, caps=False, upto=2)


def lay(k, key, t, yaw=0.0, roll=0.0, pitch=0.0, L=0.0, fn=None):
    """a lying round: centre of its length at t, all copies on one set of texels"""
    with k.at(t, geo.rot('z', yaw) @ geo.rot('y', pitch) @ geo.rot('x', roll)), k.at((-L / 2, 0, 0)), k.inst(key): fn(k)


stored = lambda k: newton_bomb(k, live=False)
NL_ = 24.0 * I; ML_ = 337 * S_


def bomb_newton(k): k.par = dict(smear=0.25, wear=1.4, rust=0.5, fine=1); lay(k, 'nb', (0, 0, BR), fn=newton_bomb, L=NL_)
def bomb_minenwerfer(k): k.par = dict(smear=0.2, wear=1.3, rust=0.4); lay(k, 'mw', (0, 0, MR + 0.12), fn=mw_shell, L=ML_)


def ammo_newton(k):
    k.par = dict(mud=2.6, smear=0.45, wear=1.5, rust=0.5); k.q = 0.76; k.tol = max(k.tol, 0.05)
    for i, x in enumerate((-7.0, 7.4)):          # bearers under the bottom row
        with k.use(gx=0, gy=1, seed=5 + i, smear=0.8): k.box(x - 1.5, -18.6, -0.8, x + 1.5, 1.0, 0.7, 'log', bev=0.2)
    z = 0.7 + BR; d = 2 * BR + 0.06
    with k.use(mud=0): 
        for y, x, z_, r, yaw in ((-15.4, 0.3, 0, 0, 0.3), (-15.4 + d, -0.2, 0, 30, -0.2), (-15.4 + 2 * d, 0.4, 0, 55, 0.2), (-15.4 + d / 2, 0.5, 1, 40, 0.2), (-15.4 + 1.5 * d, 0.0, 1, 12, -0.3), (-15.4 + d, 0.6, 2, 63, -0.5)): lay(k, 'nb', (x, y, z + z_ * d * 0.868), yaw, r, L=NL_, fn=stored)
    # open store box behind: fuzes in their rack, a tin of cartridges, bagged charges
    x0, x1, y0, y1, h = -16.5, 11.5, 2.9, 11.3, 8.4; crate(k, x0, y0, x1, y1, h, key=1)
    with k.use(mud=0, gx=0, gy=1, seed=44): k.box(-3.6, y0 + 0.8, 0.8, -3.0, y1 - 0.8, h - 1.2, 'pine', bev=0.05)
    with k.use(mud=0, seed=47): k.box(x0 + 0.8, y0 + 0.8, 4.4, -3.7, y1 - 0.8, 5.0, 'pine', bev=0.05, axis='z')
    for i in range(4):
        for j in range(2):
            if (i, j) == (2, 0): k.turn([(5.02, 0.8), (5.03, 0)], 'void', 12, axis='z', c=(-14.4 + 3.0 * i, 5.3 + 3.4 * j, 0)); continue
            with k.at((-14.4 + 3.0 * i, 5.3 + 3.4 * j, 5.0), geo.rot('y', -90)), k.inst('fuze'), k.use(mud=0): fuze(k)
    for i, (x, y, z_, a) in enumerate(((-0.6, 5.6, 2.2, 10), (3.2, 5.4, 2.4, 70), (7.4, 5.8, 2.1, -20), (-0.4, 9.0, 2.3, 95), (3.8, 9.1, 2.2, 20), (8.0, 8.9, 2.5, 50), (1.4, 7.2, 4.6, 35), (5.6, 7.4, 4.7, -40), (9.0, 7.0, 4.4, 80))):
        with k.at((x, y, z_), geo.rot('z', a) @ geo.rot('y', 8 * (i % 3 - 1))), k.inst('bag'), k.use(mud=0, smear=0.05): bag(k)
    # its lid, against the end
    lid(k, (15.4, 6.6, 0.0), 8.6, 15.5, key=2)
    # one fuze and its cap left on the bombs' bearer, a mallet-headed setting key
    with k.at((14.6, -4.4, 0.62), geo.rot('z', 25)), k.inst('fuze'), k.use(mud=0): fuze(k)


def lid(k, p, w, L, key=0):
    """a box lid stood on edge, leaning back: two boards on two battens"""
    with k.at(p, geo.rot('y', -17)):
        for i in range(2):
            with k.use(gx=0, gy=0, gz=1, seed=200 + key + i): k.box(-0.35, -w / 2 + w / 2 * i + 0.05, 0, 0.35, -w / 2 + w / 2 * (i + 1) - 0.05, L, 'pine', bev=0.08, axis='x', corner=0.1)
        for z in (2.2, L - 3.4):
            with k.use(gx=0, gy=1, seed=210 + key): k.box(0.35, -w / 2 + 0.4, z, 0.85, w / 2 - 0.4, z + 1.4, 'pine', bev=0.08)


def fuze(k):
    k.turn([(-1.3, 0), (-1.3, 0.42), (0, 0.42)], 'steel', 8, upto=0)
    k.turn([(0, 0.42), (0, 1.15), (0.12, 1.22), (0.5, 1.22), (0.62, 1.12), (0.62, 0.92), (0.72, 0.92), (0.72, 1.0), (1.5, 0.94), (1.58, 0.84), (1.58, 0.6), (1.68, 0.6), (1.68, 0.72), (2.35, 0.55), (2.5, 0.4), (2.5, 0)], 'brass', 20, sa=28, upto=2)


def bag(k):
    k.turn([(-1.9, 0), (-1.85, 0.6), (-1.3, 1.12), (0.0, 1.25), (1.1, 1.05), (1.6, 0.5), (1.75, 0.34), (2.2, 0.62), (2.25, 0)], 'linen', 10, sa=80)
    k.torus(0.42, 0.09, 'rope', axis='x', c=(1.72, 0, 0), n=8, m=4, upto=0)


def ammo_minenwerfer(k):
    k.par = dict(mud=2.6, smear=0.4, wear=1.4, rust=0.4); k.q = 0.8; k.tol = max(k.tol, 0.05)
    r = MR + 0.12; x0, x1, y0, y1, h = -15.0, 14.6, -7.0, 11.4, 12.6; crate(k, x0, y0, x1, y1, h, boards=3, key=60); p = (y1 - y0 - 1.6) / 3
    for lv in range(2):          # notched racks between the layers
        for x in (-7.5, 6.6):
            zc = 0.9 + r + lv * (2 * r + 0.25)
            pts = [(y0 + 0.8, zc - r + 0.05)]
            for i in range(3): c = y0 + 0.8 + p * (i + 0.5); pts += [(c + r * 1.0 * math.sin(math.radians(a)), zc - (r + 0.03) * math.cos(math.radians(a)) + 0.0) for a in (-58, -30, 0, 30, 58)]
            pts += [(y1 - 0.8, zc - r * 0.5), (y1 - 0.8, zc - r - 0.12)]; pts = [(y0 + 0.8, zc - r - 0.12), (y0 + 0.8, zc - r * 0.5)] + [(y, max(zz, zc - r + 0.02)) for y, zz in pts[1:-2]] + pts[-2:]
            with k.use(gx=0, gy=1, seed=80 + lv, mud=0): k.ext(pts, x - 0.6, x + 0.6, 'pine', 'x', bev=0.0, upto=2)
    with k.use(mud=0):
        for lv in range(2):
            for i in range(3):
                if lv == 1 and i == 1: continue
                lay(k, 'mw', (0.2 if i % 2 else -0.4, y0 + 0.8 + p * (i + 0.5), 0.95 + r + lv * (2 * r + 0.25)), 0 if i != 1 else 180, 40 * i + 25 * lv, L=ML_, fn=mw_shell)
        # two rounds laid out on the lid for the next shots
        lay(k, 'mw', (1.6, -10.6, 1.0 + r), 3.0, 70, L=ML_, fn=mw_shell); lay(k, 'mw', (-1.0, -16.1, 1.0 + r), 178.0, 10, L=ML_, fn=mw_shell)
    for i in range(2):
        with k.use(gx=1, seed=90 + i, smear=0.7): k.box(-15.6, -18.7 + 5.6 * i, 0.35, 14.8, -13.2 + 5.6 * i, 1.0, 'pine', bev=0.08, axis='z', corner=0.1)
    for x in (-11.5, 10.0):
        with k.use(gx=0, gy=1, seed=95, smear=0.7): k.box(x, -18.4, -0.5, x + 1.8, -7.9, 0.36, 'pine', bev=0.08)
    for x, y in ((-13.0, -10.6), (13.2, -16.0)): k.box(x - 0.5, y - 1.8, 1.0, x + 0.5, y + 1.8, 1.7, 'pine', bev=0.1, upto=1)          # chocks


def newton_marks(t=(0, 0, BR), roll=0.0, L=NL_):
    ink = (0.055, 0.05, 0.04); o = []
    # the lettering runs round the body as in the drawing: each line a flat patch on the curve, read from the nose
    for a, ls, x, w, hs in ((0, ['6 IN. T. HOW.', 'MK. III'], 18.3, 2.3, (0.6, 0.6)), (0, ['80/20'], 15.5, 1.4, (0.75,)), (180, ['6 IN. T. HOW.', 'MK. III'], 18.3, 2.3, (0.6, 0.6))):
        s = 1 if a == 0 else -1; o.append(M.mark(np.array([x * I - L / 2, 2.35 * s, 2.86 * I * s]) + t, (0, -4.7 * s, 0), (w * I, 0, 0), ls, hs, ink, t=1.3))
    return o


def mw_marks(t=(0, 0, MR + 0.12), L=ML_):
    ink = (0.62, 0.61, 0.55); return [M.mark(np.array([112 * S_ - L / 2, 2.0 * s, MR * s]) + t, (0, -4.0 * s, 0), (4.6, 0, 0), ['Sprgr.', 'l. M.W.', '8. 17'], (0.75, 0.75, 0.6), ink, t=1.3) for s in (1, -1)]


def placed(ms, t, yaw, roll, L):
    """marks of a lone round moved to where the last copy of the pile lies: that is the one the shared texels are baked from"""
    R = geo.rot('z', yaw) @ geo.rot('x', roll); c = np.array([0, 0, BR if L == NL_ else MR + 0.12]); return [dict(m, o=R @ (m['o'] - c) + t, u=R @ m['u'], v=R @ m['v']) for m in ms]


def specs(only=None):
    out = {}; N = lambda n: only is None or n in only; r = MR + 0.12
    if N('bomb_newton'): out['bomb_newton'] = spec(bomb_newton, 1024, newton_marks(), 0.0, [cube(-12.2, -3, 0, 12.8, 3, 6)], [('at arm\'s length', (4, -30, 34), (0, 0, 3), 42, 'sun'), ('tail', (-30, 16, 24), (-4, 0, 3), 36, 'cloud')], res=0.35)
    if N('bomb_minenwerfer'): out['bomb_minenwerfer'] = spec(bomb_minenwerfer, 1024, mw_marks(), 0.0, [cube(-12.1, -2.8, 0, 12.1, 2.8, 5.6)], [('at arm\'s length', (4, -30, 34), (0, 0, 3), 42, 'sun'), ('base', (-30, 16, 24), (-4, 0, 3), 36, 'cloud')], res=0.35)
    if N('ammo_newton'):
        z = 0.7 + BR; hull = [cube(-15, -18.6, -0.5, 15, 0.8, 7), [(x, y, z_) for x in (-14, 14) for y, z_ in ((-13, 17), (-5, 17), (-18, 5), (0, 5))], cube(-16.5, 2.9, 0, 18.5, 11.3, 9)]
        out['ammo_newton'] = spec(ammo_newton, 2048, placed(newton_marks(), np.array([0.6, -15.4 + 2 * BR + 0.06, z + 2 * (2 * BR + 0.06) * 0.868]), -0.5, 63, NL_), 0.0, hull, [('standing at the pile', (-6, -44, 60), (0, -5, 7), 46, 'sun'), ('fuzes and charges', (-14, 38, 42), (-3, 5, 7), 42, 'sun'), ('tails', (-46, -22, 44), (-6, -8, 7), 38, 'cloud'), ('noses', (46, -26, 40), (8, -7, 7), 38, 'cloud')], surface='wood', drop=(0.0, 0.9, 3.0, 7.0), res=0.4)
    if N('ammo_minenwerfer'):
        hull = [cube(-15.5, -7, 0, 15, 11.4, 12.6), cube(-15.6, -18.7, -0.3, 14.8, -7, 6.6)]
        out['ammo_minenwerfer'] = spec(ammo_minenwerfer, 2048, placed(mw_marks(), np.array([-1.0, -16.1, 1.0 + r]), 178.0, 10, ML_), 0.0, hull, [('standing at the crate', (-6, -44, 60), (0, -4, 6), 46, 'sun'), ('into the crate', (-20, 34, 46), (0, 2, 8), 40, 'sun'), ('bases', (-46, -20, 40), (-6, -6, 6), 38, 'cloud'), ('fuzes', (46, -26, 40), (8, -6, 6), 38, 'cloud')], surface='wood', drop=(0.0, 0.9, 3.0, 7.0), res=0.4)
    return out
