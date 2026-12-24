"""Leftovers of the fighting in the wood: abandoned Vickers and MG 08, sandbagged gun pits, log breastworks, a broken limber, field graves, felled-tree obstacles (abatis) and field cable on stakes.
AI-generated (Claude) for skink52, 24 Dec 2026.
Metal and carpentry are made with tw_gunkit (own baked atlas); bags, logs, earth and torn wood use the stock tiling materials the rest of the map has. In a mixed model the baked parts come first:
build_prop reads the chart list of LOD0 for every LOD. The far LODs of the stock-material props come from tools/lod_decimate.py (tools/build_woods.py runs both).
Front of a gun or pit = +x; long pieces (breastwork, abatis, cable) lie along x with their front to +y. Origin on the ground."""
import math
import numpy as np
import geo
import p_sandbag, p_trees
import p_fieldgun as FG
import tw_gunkit as G
import tw_gunmat as M
from noise import fbm

NAMES = ['wd_vickers', 'wd_mg08', 'wd_nest_a', 'wd_nest_b', 'wd_breastwork_a', 'wd_breastwork_b', 'wd_limber', 'wd_grave_gb', 'wd_grave_de', 'wd_abatis_a', 'wd_abatis_b', 'wd_cable']
STOCK = {'burlap': ['hessian', 'hessian', 'hessian_b', 'hessian_c'], 'bark': 'bark', 'earth': 'mud', 'raw': 'boards_v', 'rope_s': 'rope', 'cable': 'paint_dark'}
R_ = geo.rot
cube = lambda x0, y0, z0, x1, y1, z1: np.array([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)


# ---------------------------------------------------------------- small shared parts
def ribbon(k, path, seed, n_r):
    """a canvas ammunition belt along a path of points, cartridges across it (base toward -x); some pockets are empty"""
    q = G.smooth_path(np.array(path, float), 7); a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); rg = np.random.RandomState(seed)
    k.pipe(path, 1, 'linen', steps=5, sec=G.rect(-0.13, -0.75, 0.13, 0.75), up=(1, 0, 0), sa=70)
    for i in range(n_r):
        t = a[-1] * (i + 0.5) / n_r; p = np.array([np.interp(t, a, q[:, j]) for j in range(3)])
        if rg.rand() < 0.12: continue
        with k.inst('rd'): k.turn([(-1.5, 0), (-1.5, 0.27), (0.55, 0.24), (0.8, 0.17), (1.45, 0.03), (1.45, 0)], 'brass', 7, c=p, upto=0)


def spent(k, seed, n, box):
    """fired cases lying on the ground"""
    rg = np.random.RandomState(seed)
    for _ in range(n):
        with k.at((rg.uniform(box[0], box[1]), rg.uniform(box[2], box[3]), 0.2), R_('z', rg.uniform(0, 360))), k.inst('case'): k.turn([(-1.1, 0), (-1.1, 0.24), (0.55, 0.22), (0.8, 0.16), (1.1, 0.16), (1.1, 0)], 'brass', 6, upto=0)


def ammo_chest(k, p, yaw, mat, L=15.0, W=5.2, H=8.6, lid=True):
    """belt box with its leather strap; lid thrown open"""
    with k.at(p, R_('z', yaw)):
        for y in (-W / 2, W / 2 - 0.4): k.box(-L / 2, y, 0, L / 2, y + 0.4, H, mat, bev=0.08, axis='y')
        for x in (-L / 2, L / 2 - 0.4): k.box(x, -W / 2 + 0.4, 0, x + 0.4, W / 2 - 0.4, H, mat, bev=0.05, axis='x')
        k.box(-L / 2 + 0.4, -W / 2 + 0.4, 0, L / 2 - 0.4, W / 2 - 0.4, 0.5, mat, bev=0.02, axis='z')
        for x in (-L / 2 + 0.6, L / 2 - 1.6): k.box(x, -W / 2 - 0.08, 0.2, x + 1.0, W / 2 + 0.08, 1.1, 'dark', bev=0.04, axis='y')
        k.pipe([(-3.0, W / 2 + 0.2, H - 2.6), (-2.2, W / 2 + 0.9, H - 3.6), (2.2, W / 2 + 0.9, H - 3.6), (3.0, W / 2 + 0.2, H - 2.6)], 1, 'leather', steps=3, sec=G.rect(-0.5, -0.1, 0.5, 0.1), up=(0, 0, 1))
        if lid:
            with k.at((0, W / 2, H), R_('x', 112)): k.box(-L / 2, -W - 0.2, -0.2, L / 2, -0.05, 0.2, mat, bev=0.08, axis='z')
        else: k.box(-L / 2 - 0.1, -W / 2 - 0.1, H, L / 2 + 0.1, W / 2 + 0.1, H + 0.5, mat, bev=0.12, axis='z')


# ---------------------------------------------------------------- machine guns
def vickers(k):
    """Vickers Mk I on its Mk IV tripod: water jacket with lengthwise flutes, muzzle nose down, belt still in the feed, condenser can beside it"""
    with k.use(smear=0.8, rust=0.8):
        k.turn([(9.5, 0), (9.5, 2.0), (10.6, 2.6), (13.6, 2.6), (14.2, 1.7), (16.2, 1.6), (16.2, 0)], 'khaki', 16, axis='z')
        for s in (-1, 1):
            k.pipe([(1.0, s * 1.4, 11.8), (12.5, s * 9.2, 6.2), (24.5, s * 17.4, 0.5)], 1.0, 'khaki', steps=2, n=9, scale=(1.1, 1, 0.85)); k.turn([(-1.1, 0), (-1.1, 1.5), (1.1, 1.5), (1.1, 0)], 'dark', 12, axis='y', c=(1.6, s * 2.1, 11.6))
            with k.at((24.6, s * 17.5, 0.4), R_('z', s * 35)): k.box(-2.2, -1.6, -0.5, 2.2, 1.6, 0.0, 'dark', bev=0.1, axis='z'); k.ext([(1.0, 0.0), (3.4, -3.4), (2.2, -3.4), (-0.4, -0.2)], -0.35, 0.35, 'dark', 'y', bev=0.05)
        k.pipe([(-1.0, 0, 11.6), (-15.0, 0.5, 6.0), (-31.0, 0.8, 0.6)], 1.05, 'khaki', steps=2, n=9, scale=(1.1, 1, 0.85)); k.box(-33.0, -1.8, -0.5, -29.6, 3.0, 0.1, 'dark', bev=0.1, axis='z')
        k.pipe([(-12.6, 0.2, 7.4), (-12.0, 0, 12.0), (-11.4, 0, 17.0)], 0.75, 'steel', steps=1, n=10); k.turn([(-0.35, 1.9), (-0.35, 2.6), (0.35, 2.6), (0.35, 1.9), (-0.35, 1.9)], 'dark', 18, axis='z', c=(-12.2, 0.1, 11.0)); k.rod((-14.6, 0.1, 11.0), (-9.8, 0.1, 11.0), 0.3, 'dark', n=6); k.rod((-12.2, -2.4, 11.0), (-12.2, 2.4, 11.0), 0.3, 'dark', n=6)
        with k.at((0, 0, 18.4), R_('z', 9) @ R_('y', 7.0)):
            k.box(-3.0, -1.9, -2.6, 3.0, 1.9, 0.2, 'khaki', bev=0.2); k.rod((0, -2.9, -1.4), (0, 2.9, -1.4), 0.6, 'steel', n=9, bev=0.1)
            f = [((2.12 if i % 2 else 1.93) * math.cos(t), (2.12 if i % 2 else 1.93) * math.sin(t)) for i, t in enumerate(np.linspace(0, 2 * np.pi, 41)[:-1])]
            with k.at((0, 0, 1.6)):
                k.ext(f, 6.2, 31.0, 'khaki', 'x', bev=0, sa=75, lo=[(2.05 * math.cos(t), 2.05 * math.sin(t)) for t in np.linspace(0, 2 * np.pi, 11)[:-1]])          # jacket: 20 flutes
                k.turn([(3.6, 0), (3.6, 2.2), (6.3, 2.35), (6.6, 2.1), (6.6, 0)], 'khaki', 22); k.turn([(30.6, 0), (30.6, 2.15), (30.9, 2.35), (32.1, 2.35), (32.5, 2.0), (32.6, 1.1), (32.6, 0)], 'khaki', 22)
                with k.use(rust=1.4): k.turn([(32.5, 0.9), (34.0, 0.95), (34.1, 1.5), (36.6, 1.55), (37.4, 1.25), (39.6, 1.05), (39.6, 0.6), (37.5, 0.45)], 'dark', 16)
                k.turn([(0, 0.55), (1.3, 0.55), (1.3, 0)], 'dark', 10, axis='z', c=(8.0, 0, 1.9)); k.rod((29.2, 0, -1.6), (29.2, 0, -3.4), 0.55, 'dark', n=9); k.box(28.6, -0.12, 2.0, 29.4, 0.12, 3.7, 'dark', bev=0.03)
            k.ext([(-17.6, -3.0), (4.0, -3.0), (4.0, 3.2), (2.4, 4.3), (-3.0, 4.4), (-4.4, 3.4), (-16.2, 3.3), (-17.6, 2.4)], -1.45, 1.45, 'khaki', 'y', bev=0.18, corner=0.25)
            k.box(-16.4, -1.6, 3.2, -4.6, 1.6, 3.7, 'steel', bev=0.12, axis='z'); k.box(-2.8, -3.3, 1.2, 2.0, 3.4, 3.6, 'dark', bev=0.2, axis='y')          # cover, feed block
            k.ext([(-13.8, -1.6), (-3.2, -1.3), (-3.2, 0.7), (-13.8, 1.2)], 1.45, 2.5, 'khaki', 'y', bev=0.3)          # fusee spring box, left
            k.rod((-6.2, -1.4, -0.4), (-6.2, -2.7, -0.4), 0.85, 'steel', n=12, bev=0.1); k.pipe([(-6.2, -2.5, -0.4), (-9.4, -2.6, 1.6), (-12.4, -2.9, 2.6)], 1, 'steel', steps=2, sec=G.rect(-0.4, -0.25, 0.4, 0.25), up=(0, 1, 0)); k.turn([(-0.9, 0), (-0.9, 0.6), (0.4, 0.75), (0.6, 0)], 'dark', 10, axis='y', c=(-12.5, -3.4, 2.6))
            with k.at((-10.2, 0, 3.6), R_('y', -14)): k.box(-0.15, -0.8, 0, 0.15, 0.8, 4.6, 'steel', bev=0.05, axis='x'); k.box(-0.3, -1.0, 2.6, 0.3, 1.0, 3.3, 'dark', bev=0.05, axis='y')
            for s in (-1, 1): k.turn([(-2.4, 0), (-2.4, 0.62), (-1.0, 0.82), (1.4, 0.82), (2.6, 0.6), (2.6, 0)], 'grip', 12, axis='z', c=(-20.6, s * 2.1, 0.6)); k.box(-21.1, s * 2.1 - 0.5, 3.1, -17.4, s * 2.1 + 0.5, 3.5, 'dark', bev=0.08, axis='z'); k.box(-21.1, s * 2.1 - 0.5, -2.2, -17.4, s * 2.1 + 0.5, -1.8, 'dark', bev=0.08, axis='z')
            k.box(-18.4, -2.6, -2.2, -17.5, 2.6, 3.4, 'khaki', bev=0.15, axis='x'); k.box(-19.8, -0.5, 1.2, -18.3, 0.5, 3.0, 'steel', bev=0.12)
            ribbon(k, [(-0.4, 3.4, 2.4), (-0.4, 5.2, 2.5), (-0.2, 6.6, 1.0)], 3, 4)
        ribbon(k, [(-0.4, -3.2, 20.6), (-0.6, -6.0, 20.6), (-0.8, -8.8, 17.2), (-1.0, -9.6, 11.0), (-1.2, -10.6, 9.4), (-1.6, -13.4, 9.2), (-2.0, -15.0, 5.0)], 5, 26)
        ammo_chest(k, (-2.0, -15.0, 0), 266, 'pine')
        ammo_chest(k, (-22.0, -21.0, 0), 24, 'pine', lid=False)
        with k.at((22.0, -21.5, 0), R_('z', 28)): k.box(-4.6, -3.0, 0, 4.6, 3.0, 11.6, 'khaki', bev=0.5, axis='z', corner=0.7); k.turn([(0, 1.0), (1.1, 1.0), (1.1, 0)], 'brass', 12, axis='z', c=(2.4, 0, 11.5)); k.pipe([(-2.8, 0, 11.4), (-2.6, 0, 13.0), (0.6, 0, 13.0), (0.8, 0, 11.4)], 0.32, 'dark', steps=2, n=6)          # condenser can
        k.pipe([(28.4, 4.4, 13.4), (28.0, 1.0, 8.0), (29.0, -6.0, 1.2), (28.0, -14.0, 0.7), (25.4, -19.0, 5.0), (24.6, -20.4, 12.2)], 0.55, 'cord', steps=5, n=8)
        spent(k, 8, 34, (-14, 10, -7.5, 9))


def mg08(k):
    """MG 08 on its sled (Schlitten 08): smooth jacket, high receiver, flash cone; one front leg beaten in, belt and box as the crew left them"""
    with k.use(smear=0.8, rust=0.85):
        for s in (-1, 1):
            b = 1.0 if s < 0 else 0.0
            k.pipe([(12.0, s * 7.2, 15.0), (2.0, s * 8.0, 13.4), (-14.0, s * 9.4, 6.4), (-33.0, s * 10.6, 1.0), (-37.0, s * 10.8, 1.6)], 1, 'feld', steps=3, sec=G.rect(-0.55, -1.0, 0.55, 1.0), up=(0, 0, 1))          # runners
            k.pipe([(10.6, s * 7.6, 14.4), (17.0, s * (10.8 + 1.8 * b), 7.4), (22.4 - 4 * b, s * 13.4, 0.8)], 1.05, 'feld', steps=2, n=9)
            with k.at((22.6 - 4 * b, s * 13.5, 0.5), R_('z', s * 20) @ R_('y', 8)): k.box(-2.4, -2.8, -0.6, 2.4, 2.8, 0.0, 'dark', bev=0.12, axis='z', corner=0.6)
            k.turn([(-0.9, 0), (-0.9, 2.0), (0.9, 2.0), (0.9, 0)], 'dark', 14, axis='y', c=(10.6, s * 8.0, 14.4)); k.pipe([(-5.0, s * 8.4, 10.6), (-6.4, s * 6.2, 13.6), (-7.0, s * 4.4, 15.6)], 0.7, 'steel', steps=1, n=8)
        for x, y, z in ((8.0, 7.6, 14.2), (-9.0, 8.9, 8.6), (-24.0, 10.0, 3.6), (-33.0, 10.5, 1.2)): k.rod((x, -y, z), (x, y, z), 0.75, 'feld', n=9)
        with k.at((-28, 0, 3.4), R_('y', -14)): k.box(-4.0, -9.6, -0.2, 4.0, 9.6, 0.5, 'board', bev=0.1, axis='z')          # the gunner's canvas rest
        k.box(-8.4, -8.0, 15.2, 9.6, 8.0, 16.0, 'feld', bev=0.15, axis='z', corner=0.6); k.turn([(16.0, 0), (16.0, 3.0), (17.2, 2.4), (17.4, 0)], 'dark', 18, axis='z')
        k.turn([(-0.35, 2.3), (-0.35, 3.1), (0.35, 3.1), (0.35, 2.3), (-0.35, 2.3)], 'dark', 20, axis='y', c=(-9.4, -10.6, 12.0)); k.rod((-9.4, -10.8, 12.0), (-9.4, -2.0, 12.0), 0.5, 'steel', n=8); k.rod((-12.4, -10.6, 12.0), (-6.4, -10.6, 12.0), 0.3, 'dark', n=6); k.rod((-9.4, -10.6, 9.0), (-9.4, -10.6, 15.0), 0.3, 'dark', n=6)
        with k.at((0, 0, 20.6), R_('z', -7) @ R_('y', -4.0)):
            k.box(-3.4, -2.2, -4.4, 3.4, 2.2, -0.2, 'feld', bev=0.25)
            with k.at((0, 0, 1.4)):
                k.turn([(3.4, 0), (3.4, 2.3), (6.0, 2.5), (6.3, 2.2), (17.4, 2.2), (17.5, 2.35), (18.7, 2.35), (18.8, 2.2), (30.4, 2.2), (30.6, 2.45), (32.0, 2.45), (32.3, 2.0), (32.3, 0)], 'feld', 26)
                with k.use(rust=1.4): k.turn([(32.2, 1.0), (33.6, 1.0), (34.0, 1.35), (36.2, 1.4), (39.8, 2.05), (39.8, 1.8), (36.2, 1.0), (35.0, 0.45)], 'dark', 18)
                k.rod((8.0, 0, 2.0), (8.0, 0, 3.4), 0.7, 'dark', n=9); k.rod((29.0, 0.9, -1.9), (29.0, 1.4, -3.6), 0.6, 'dark', n=9); k.ext([(28.4, 2.2), (30.0, 2.2), (29.4, 3.9), (29.0, 3.9)], -0.12, 0.12, 'dark', 'y', bev=0.03)
            k.ext([(-19.0, -4.0), (4.0, -4.0), (4.0, 3.4), (3.0, 4.4), (-4.0, 4.4), (-4.8, 3.9), (-19.0, 3.9)], -1.6, 1.6, 'feld', 'y', bev=0.18, corner=0.25)
            k.box(-17.6, -1.7, 3.8, -5.2, 1.7, 4.4, 'steel', bev=0.12, axis='z'); k.box(-3.0, -3.6, 1.0, 2.4, 3.4, 3.7, 'dark', bev=0.2, axis='y'); k.ext([(-15.0, -2.6), (-3.0, -2.2), (-3.0, 0.4), (-15.0, 0.8)], 1.6, 2.7, 'feld', 'y', bev=0.3)
            k.rod((-6.8, -1.6, -1.2), (-6.8, -3.0, -1.2), 0.95, 'steel', n=12, bev=0.1); k.pipe([(-6.8, -2.8, -1.2), (-10.2, -2.9, 0.4), (-13.6, -3.1, 0.2)], 1, 'steel', steps=2, sec=G.rect(-0.45, -0.25, 0.45, 0.25), up=(0, 1, 0)); k.turn([(-0.9, 0), (-0.9, 0.7), (0.5, 0.8), (0.7, 0)], 'dark', 10, axis='y', c=(-13.7, -3.6, 0.2))
            k.box(-14.4, -0.9, 4.3, -14.0, 0.9, 8.6, 'steel', bev=0.06, axis='x'); k.box(-14.7, -1.1, 6.6, -13.7, 1.1, 7.3, 'dark', bev=0.06, axis='y'); k.box(-10.0, 1.5, 0.9, -4.6, 3.6, 3.4, 'dark', bev=0.3)          # leaf sight, sight bracket
            for s in (-1, 1): k.turn([(-2.6, 0), (-2.6, 0.65), (-1.0, 0.85), (1.6, 0.85), (2.8, 0.6), (2.8, 0)], 'grip', 12, axis='z', c=(-22.4, s * 2.3, 0.4)); k.box(-23.0, s * 2.3 - 0.55, 3.1, -18.8, s * 2.3 + 0.55, 3.6, 'dark', bev=0.08, axis='z'); k.box(-23.0, s * 2.3 - 0.55, -2.8, -18.8, s * 2.3 + 0.55, -2.4, 'dark', bev=0.08, axis='z')
            k.box(-19.8, -2.8, -2.8, -18.9, 2.8, 3.6, 'feld', bev=0.15, axis='x'); k.box(-21.0, -0.5, 0.8, -19.6, 0.5, 2.8, 'steel', bev=0.12)
        ribbon(k, [(-0.2, -3.6, 23.0), (0.0, -6.6, 22.6), (0.4, -9.6, 18.6), (0.6, -10.4, 13.0), (0.8, -12.4, 10.8), (1.0, -15.4, 10.6), (1.0, -17.2, 6.0)], 9, 28)
        ammo_chest(k, (1.4, -17.4, 0), 274, 'bgreen', L=15.6, W=4.4, H=10.0)
        ammo_chest(k, (-20.0, 20.5, 0), -18, 'bgreen', L=15.6, W=4.4, H=10.0, lid=False)
        with k.at((20.0, 21.0, 0), R_('z', -20)): k.turn([(0, 0), (0, 4.4), (0.4, 4.6), (9.8, 4.6), (10.6, 3.4), (11.4, 1.5), (12.4, 1.5), (12.4, 0)], 'feld', 22, axis='z'); k.pipe([(-3.0, 0, 10.4), (-2.6, 0, 13.6), (2.6, 0, 13.6), (3.0, 0, 10.4)], 0.3, 'dark', steps=3, n=6)          # water can
        k.pipe([(29.0, -2.4, 20.4), (28.6, 1.0, 9.0), (28.2, 8.0, 1.2), (24.0, 16.0, 0.7), (21.0, 19.4, 6.0), (20.4, 20.6, 12.2)], 0.6, 'cord', steps=5, n=8)
        spent(k, 12, 34, (-12, 12, -8, 9))


# ---------------------------------------------------------------- bags, logs, earth on stock materials
def spill(c, r, h, seed, lod=0, n=24):
    """a low heap of earth, its edge drawn below the ground so no rim is seen"""
    th = np.linspace(0, 2 * np.pi, (n if lod == 0 else 9) + 1); P = []; q = 1 + 0.16 * np.sin(th * 2 + seed) + 0.09 * np.sin(th * 5 + seed * 2.3)
    for f in (1.0, 0.84, 0.66, 0.46, 0.24, 0.02):
        x, y = np.cos(th) * f * q * r[0], np.sin(th) * f * q * r[1]
        P.append(np.stack([c[0] + x, c[1] + y, c[2] - 3.0 + (h + 3.0) * (1 - f ** 1.25) + 2.4 * fbm(x * .12 + seed, y * .12, 0.4, 3, seed=seed) * (f < 0.99)], -1))
    P = np.stack(P, 1); P[-1] = P[0]; m = geo.surface(P, 'earth', geo.frame(seed=seed))
    if m.face_normals()[:, 2].mean() < 0: m.F = m.F[:, ::-1]
    m.recompute_normals(angle=75); return m


def nest(lod, seed, a0, a1, breach, courses=10, R=47.0):
    """horseshoe of filled bags round a gun pit, open behind: a firing slot in front (+x), one flank blown down (breach = its angle) with its bags lying about"""
    rg = np.random.RandomState(seed); m = geo.Mesh(); z = -7.0; n = int(round(math.radians(a1 - a0) * R / 17.6))
    for c in range(courses):
        sq = 0.28 * (courses - c) / courses
        for i in range(n + 1):
            a = a0 + (a1 - a0) * (i + 0.5 * (c % 2)) / n + rg.uniform(-0.8, 0.8); dz, ln, wd, yw, pt, rl = rg.uniform(-.35, .35), 20.8 + rg.uniform(-1, 1.4), 12 + rg.uniform(-.5, 1), rg.uniform(-6, 6), rg.uniform(-3, 3), rg.uniform(-2, 2); flip = 180 * (rg.rand() < .5); rr = R - 0.7 * c + rg.uniform(-.8, .8)
            if a > a1 + 2 or c > 2 + min(a - a0, a1 - a) / 11.0 * 2.2: continue          # both ends step down
            if c >= 5 and abs(a) < 11.5 or c >= 1 + abs(a - breach) / 5.0: continue      # firing slot; blown-down flank
            b = p_sandbag.bag(ln, wd, 5.6, seed=seed * 1000 + c * 40 + i, squash=sq, lod=lod); t = math.radians(a)
            b.transform(geo.euler(a + 90 + yw + flip, pt, rl), (rr * math.cos(t), rr * math.sin(t), z + dz)); m.add(b)
        z += 5.6 * (1 - sq * 0.35) - 0.95
    for i in range(6):
        a = math.radians(breach + rg.uniform(-14, 14)); rr = R + rg.uniform(13, 34) * (1 if i % 3 else -0.75); b = p_sandbag.bag(20, 11, 5.4, seed=seed * 77 + i, squash=0.3, lod=lod)
        b.transform(geo.euler(rg.uniform(0, 360), rg.uniform(-10, 10), rg.uniform(-8, 8)), (rr * math.cos(a), rr * math.sin(a), -1.1)); m.add(b)
    for a, w, h in ((breach, 15, 5.5), (a0 + 30, 17, 8), (-20 if breach > 0 else 20, 18, 9), (a1 - 28, 17, 8)):          # earth thrown against the outside
        t = math.radians(a); s = spill((0, 0, 0), (w, w * 1.7), h, seed + int(a) + 200, lod); s.transform(R_('z', a), ((R + 11) * math.cos(t), (R + 11) * math.sin(t), 0)); m.add(s)
    H = []; step = (a1 - a0) / 16.0
    for q in a0 + step * np.arange(16):
        q1 = q + step; mid = (q + q1) / 2; hh = z - 3.0
        if abs(mid) < 14: hh = 16.0
        if abs(mid - breach) < 17: hh = 9.0
        if min(mid - a0, a1 - mid) < 13: hh = min(hh, 18.0)
        H.append(np.array([(r * math.cos(math.radians(t)), r * math.sin(math.radians(t)), h) for r in (R - 5.5, R + 5.5) for t in (q, q1) for h in (-8.0, hh)]))
    return m, H


def log(m, a, b, r, seed, lod, r1=None, torn=(1, 1)):
    """a cut or torn trunk between two points with end faces of raw wood"""
    a, b = np.array(a, float), np.array(b, float); L = np.linalg.norm(b - a); n = max(2, int(L / (16 if lod == 0 else 60))); t = np.linspace(0, 1, n + 1); rg = np.random.RandomState(seed); d = (b - a) / L; s = np.cross(d, [0, 0, 1.0]); s /= np.linalg.norm(s) + 1e-9; r1 = r1 or r * 0.86
    P = a + (b - a) * t[:, None] + s * (rg.uniform(-1, 1) * np.sin(t * np.pi) * L * 0.012)[:, None] + np.array([0, 0, 1.0]) * (rg.uniform(-1, 1) * np.sin(t * np.pi) * L * 0.006)[:, None]
    rad = (r + (r1 - r) * t) * (1 + 0.05 * fbm(t * L * .05 + seed, 0.3, 0.1, 2, seed=seed)); m.add(geo.tube(P, rad, sides=11 if lod == 0 else 6, mat='bark', part=geo.frame(seed=seed), caps=False, rnoise=lambda th, q: 1 + .05 * np.sin(th * 3 + seed) + .03 * np.sin(th * 7 + q * .06)))
    for e, sg in ((0, -1), (-1, 1)):
        dd = d * sg; u = np.cross(dd, [0, 0, 1.0] if abs(dd[2]) < .9 else [1.0, 0, 0]); u /= np.linalg.norm(u); v = np.cross(dd, u); th = np.linspace(0, 2 * np.pi, 12)[:-1]; ring = P[e] + (np.cos(th)[:, None] * u + np.sin(th)[:, None] * v) * rad[e]
        m.add(geo.disk(P[e] + dd * 0.5, ring, dd, 'raw'))
        if torn[0 if e == 0 else 1] and lod == 0:
            for j in range(4): w = rg.uniform(0, 6.28); o = np.cos(w) * u + np.sin(w) * v; m.add(p_trees.blade(P[e] + o * rad[e] * rg.uniform(.3, .75) - dd, dd + rg.normal(0, .07, 3), o, rg.uniform(5, 13), rg.uniform(1.8, 3.6), rg.uniform(.5, .9), seed * 7 + j, lod, bend=rg.uniform(0, .2), mat='raw'))
    return m


def breastwork(lod, seed, L=128.0, broken=False):
    """felled trunks laid on each other between driven stakes, earth and a few bags against the enemy side (+y), about chest height kneeling. broken: the top trunk is shot through and slipped"""
    m = geo.Mesh(); rg = np.random.RandomState(seed); h = L / 2; z = 0.0; tops = []; rows = [(8.2, 1.5, 0), (7.4, 0.3, 4), (6.6, -0.6, -5)] + ([] if broken else [(5.6, -1.2, 3)])
    for i, (r, y, dx) in enumerate(rows):
        z += r * (0.8 if i == 0 else 0.92); e = [rg.uniform(-.6, .6) for _ in range(4)]
        if broken and i == 2: log(m, (-h + 2, y, z), (4, y - 1, z + 1.0), r, seed + i, lod, torn=(0, 1)); log(m, (10, y - 13, 5.5), (h - 3, y - 9.5, 9.5), r * .92, seed + 30, lod, torn=(1, 0))
        else: log(m, (-h + dx, y + e[0], z + e[1]), (h + dx * .6, y + e[2], z + e[3]), r, seed + i, lod, torn=(0, 0))
        z += r * 0.86; tops.append(z)
    for i, x in enumerate((-h + 14, -h * 0.22, h * 0.30, h - 12)):                       # stakes, tied over the trunks with rope
        y = -10.6 if i % 2 else 11.2; y = -y if broken and x > 0 and y < 0 else y; tp = z + rg.uniform(1, 7); log(m, (x, y * 1.12, -10), (x + rg.uniform(-3, 3), y * 0.72, tp), 2.5, seed + 50 + i, lod, r1=1.9, torn=(0, int(i == 1)))
        if not (broken and x > 0):
            for w in range(2): e = np.linspace(0, 2 * np.pi, 17 if lod == 0 else 7); hy = abs(y) * .5 + 6.5; m.add(geo.tube(np.stack([x + (w - .5) * 1.6 + 2.6 * np.sin(e), y * .42 + hy * np.cos(e) * np.sign(y), z - 7.5 + (7.4 + w * .5) * np.sin(e)], 1), 0.42, sides=5 if lod == 0 else 3, mat='rope_s', part=geo.frame(seed=seed), caps=False))
    for x, w, hh in ((-h * .55, 26, 15), (h * .05, 30, 17), (h * .62, 25, 14)): m.add(spill((x, 14.5, 0), (w, 13.5), hh, seed + int(x) + 90, lod))
    for i, x in enumerate((-h * .72, -h * .30, h * .34, h * .74) if not broken else (-h * .70, -h * .25, h * .58)):
        t = tops[1] if broken and x > 6 else z; b = p_sandbag.bag(20, 11, 5.6, seed=seed * 31 + i, squash=.3, lod=lod); b.transform(geo.euler(rg.uniform(-9, 9), rg.uniform(-3, 3), rg.uniform(-5, 5)), (x + rg.uniform(-4, 4), -0.8, t - 0.7)); m.add(b)
    H = [cube(-h, -8, -8, h, 9, z - 1.0 if not broken else tops[1])] + ([cube(-h, -7, 20, 4, 7, z - 1.0)] if broken else []) + [np.array([(-h * .85, 6, -4), (h * .9, 6, -4), (-h * .8, 25, -4), (h * .85, 25, -4), (-h * .7, 9, 13), (h * .7, 9, 13)], float)]
    return m, H


def abatis(lod, seed, L=150.0):
    """a felled tree laid along the line, its crown and cut boughs pointing out (+y): what a wood was closed with"""
    rg = np.random.RandomState(seed); m = geo.Mesh(); log(m, (-L / 2, -7, 7.5), (L / 2 - 8, -4, 6.5), 8.4, seed, lod, r1=4.6, torn=(1, 1))
    def bough(p, d, l, r, dep, sd):
        q = np.random.RandomState(sd); n = (5 if dep else 3) if lod == 0 else 2; t = np.linspace(0, 1, n + 1); d = d / np.linalg.norm(d); P = p + d * (t * l)[:, None] + np.array([q.uniform(-.1, .1), 0, q.uniform(-.10, .06)]) * (t ** 2 * l)[:, None] + q.normal(0, .012, (n + 1, 3)) * l * t[:, None]; P[:, 2] = np.maximum(P[:, 2], 0.6)
        m.add(geo.tube(P, r * (1 - .86 * t) + .12, sides=(7 if r > 2 else 5 if r > .9 else 3) if lod == 0 else 3, mat='bark', part=geo.frame(seed=sd % 100000), caps=False))
        if dep:
            for j in range(int(q.randint(4, 7) if dep > 1 else q.randint(2, 5))): u = q.uniform(.25, .9); w = np.cross(d, q.normal(0, 1, 3)); w /= np.linalg.norm(w); bough(P[int(u * n)], d * .75 + w * q.uniform(.5, .95) + [0, 0, .12], l * (1 - u * .5) * q.uniform(.5, .74), max(r * (1 - .86 * u) * .66, .3), dep - 1, (sd * 7 + j) % 2 ** 31)
    x = -L / 2 + 14; i = 0
    while x < L / 2 - 6: bough(np.array([x, -5, 8.0]), np.array([rg.uniform(-.55, .55), 1.0, rg.uniform(.15, 1.25)]), rg.uniform(46, 74), rg.uniform(2.2, 3.4), 2, seed * 13 + i); x += rg.uniform(11, 17); i += 1
    bough(np.array([L / 2 - 14, -4, 6.8]), np.array([1, .25, .35]), 46, 2.8, 2, seed * 13 + 77); return m


def cable(lod, seed=4, L=192.0):
    """two field wires on short stakes, sagging, one slipped to the ground. It ends without a stake at +x, so pieces join end to end"""
    m = geo.Mesh(); xs = (-L / 2, 0.0, L / 2); hs = (25.0, 21.0, 25.0); rg = np.random.RandomState(seed)
    for i in range(2): log(m, (xs[i], rg.uniform(-1, 1), -8), (xs[i] + rg.uniform(-2, 2), 0, hs[i] + 3), 1.7, seed + i, lod, r1=1.25, torn=(0, 0))
    for w, (dy, dz) in enumerate(((.9, 0), (-.9, -2.2))):
        for i in range(2):
            t = np.linspace(0, 1, 11 if lod == 0 else 5); b = np.sin(t * np.pi); P = np.stack([xs[i] + (xs[i + 1] - xs[i]) * t, dy + 2.0 * b * (1 if w else -1), hs[i] + (hs[i + 1] - hs[i]) * t + dz - ((7.0, 9.0)[i] + 4 * w) * b], 1)
            if w and i: P[:, 2] = np.maximum(P[:, 2] - 16 * b, 0.35); P[:, 1] += 9 * b ** 2
            m.add(geo.tube(P, .24, sides=4 if lod == 0 else 3, mat='cable', part=geo.frame(seed=seed + w), caps=False))
    return m


# ---------------------------------------------------------------- limber and graves
def limber(k):
    """field limber, its left wheel smashed: the chest has come down on that side with the lids sprung, pole broken off"""
    TW = 28.0
    with k.use(smear=0.9, rust=0.9):
        with k.at((0, -TW, 26.4), R_('x', 180) @ R_('y', 20)): FG.wheel(k)
        with k.at((13.0, TW + 9.0, 4.2), R_('z', 24) @ R_('x', -86)): FG.wheel(k, broken=True)
        with k.at((0, -TW, 26.4), R_('x', -19.5)), k.at((0, TW, -26.4)):
            k.rod((0, -TW - 5, 26.4), (0, TW + 3, 26.4), 1.5, 'dark', n=12, bev=0.2); k.box(-2.6, -20, 25.0, 2.6, 20, 29.4, 'feld', bev=0.3)
            for y in (-13, 13): k.box(-22, y - 1.6, 27.6, 24, y + 1.6, 31.2, 'feld', bev=0.2)
            k.box(-15, -21, 31.2, 15, 21, 32.2, 'feld', bev=0.1, axis='z')
            for x in (-15, 14.2): k.box(x, -21, 32.2, x + .8, 21, 50, 'feld', bev=0.1, axis='x')
            for y in (-21, -7.2, 6.8, 20.2): k.box(-14.2, y, 32.2, 14.2, y + .8, 50, 'feld', bev=0.1, axis='y')
            for y0, a in ((-21, 0), (-7, 118), (7.1, 64)):
                with k.at((-15, y0 + 7, 50.2), R_('y', -a)): k.box(0, -6.8, 0, 30.2, 6.8, 0.7, 'feld', bev=0.1, axis='z'); k.box(4, -6.0, .7, 6, 6.0, 1.1, 'dark', bev=0.06, axis='z'); k.box(24, -6.0, .7, 26, 6.0, 1.1, 'dark', bev=0.06, axis='z'); k.box(29.8, -1.4, -2.6, 30.5, 1.4, .8, 'dark', bev=0.06, axis='x')
            for y in (-0.2, 13.9):                                                       # shells still standing in the open chests
                for i in range(3):
                    with k.inst('sh'): k.turn([(33, 0), (33, 2.6), (43, 2.6), (43, 2.2), (44, 1.5), (47.5, .7), (47.5, 0)], 'brass', 12, axis='z', c=(-9 + 8 * i, y, 0))
            for s in (-1, 1): k.box(-1.6, s * 21.1 - .5, 34, 1.6, s * 21.1 + .5, 48, 'dark', bev=.08, axis='y'); k.pipe([(15.0, s * 17, 38), (17.5, s * 17, 39), (17.5, s * 17, 43), (15.0, s * 17, 44)], .4, 'dark', steps=2, n=6)
            k.pipe([(2, 0, 29.6), (34, .3, 28.6), (58, .8, 28.0)], 1.9, 'wheel', steps=1, n=12, scale=(1.05, 1, .92)); rg = np.random.RandomState(6)
            for q in range(7): c, s = math.cos(q * .9), math.sin(q * .9); g = rg.uniform(3, 11); k.pipe([(57, .8 + 1.2 * c, 28 + 1.2 * s), (57 + g * .5, .8 + 1.25 * c, 28 + 1.3 * s), (57 + g, .8 + 1.6 * c, 28 + 1.7 * s)], .3, 'splint', steps=1, sec=G.rect(-.55, -.2, .55, .2), up=(0, c, s), scale=(1, .8, .1), upto=1)
            k.box(19, -22, 30.4, 24.6, 22, 31.8, 'splint', bev=.15, axis='z')
            for s in (-1, 1): k.pipe([(22, s * 19, 30.6), (29, s * 19, 29.6), (30, s * 19, 26.6)], .5, 'dark', steps=2, n=7)
        k.pipe([(66, -10, 2.0), (90, 4, 1.8), (112, 16, 1.9)], 1.8, 'wheel', steps=1, n=12, scale=(1, .95, .8)); k.box(108.5, 13, .7, 112.5, 17.4, 3.4, 'dark', bev=.3)


def cross(k, w, mat, h, lean, hel=False):
    with k.at((-24, 0, 0), geo.euler(0, lean[0], lean[1])):
        k.box(-.7, -1.7, -8, .7, 1.7, h, mat, bev=.15); k.box(.7, -w / 2, h - 13.5, 1.6, w / 2, h - 10.3, mat, bev=.15); k.box(1.0, -6.4, h - 21, 1.6, 6.4, h - 16.4, mat, bev=.1)
        for y in (-.8, .8): k.bolt((1.6, y, h - 11.9), (1, 0, 0), r=.22, h=.12, mat='dark')
        if hel:
            with k.at((.2, 0, h - 4.2), R_('y', 9) @ R_('x', 5)): k.turn(BROD, 'khaki', 26, axis='z')


BROD = [(4.9, .01), (4.7, 2.4), (3.9, 4.2), (2.4, 5.4), (.9, 6.0), (.4, 6.2), (.05, 7.8), (0, 8.3), (-.25, 8.3), (-.15, 7.8), (.25, 6.05), (.8, 5.85), (2.2, 5.25), (3.6, 4.1), (4.4, 2.3), (4.6, .01)]          # p_misc.helmet's Brodie profile
def grave_gb(k): cross(k, 22, 'pine', 40.0, (3, -4), True)
def grave_de(k): cross(k, 24, 'oak', 36.0, (-5, 5))


def mound(m, seed, lod):
    m.add(spill((8, 0, 0), (33, 14), 8.5, seed, lod, 22)); rg = np.random.RandomState(seed)
    if lod == 0:
        for i in range(9): a = rg.uniform(0, 6.28); m.add(p_trees.clod((8 + 31 * math.cos(a), 13 * math.sin(a), .8), rg.uniform(1.4, 2.8), seed + i, lod))
    return m


def spec_kit(build, hulls, size=2048, surface='metal', res=.5):
    ms = G.lods(build, 4); return dict(lods=ms, lod_thresholds=[0.0, 20.0, 60.0, 130.0], size=size, ground=0.0, metal=True, shaders=M.shaders(ms[0]), stock={}, surface=surface, hulls=hulls, res=res)
def spec_geo(f, hulls, surface): return dict(lods=[f(0)], lod_thresholds=[0.0], size=512, ground=0.0, shaders={}, stock=STOCK, surface=surface, hulls=hulls, res=1.0)
def spec_grave(build, seed):
    ms = G.lods(build, 2); sh = M.shaders(ms[0]); ms = [mound(m, seed, i) for i, m in enumerate(ms)]
    return dict(lods=ms, lod_thresholds=[0.0, 26.0], size=512, ground=0.0, metal=True, shaders=sh, stock=STOCK, surface='dirt', res=.4,
                hulls=[np.array([(-24, -12, -2), (38, -12, -2), (-24, 12, -2), (38, 12, -2), (-12, -5, 7), (26, -5, 7), (-12, 5, 7), (26, 5, 7)], float), cube(-26, -2.5, 0, -22, 2.5, 38)])


def specs(only=None):
    ns = lambda s, b: (lambda: spec_geo(lambda l: nest(l, s, -112, 112, b)[0], nest(1, s, -112, 112, b)[1], 'sand')); bw = lambda s, b: (lambda: spec_geo(lambda l: breastwork(l, s, broken=b)[0], breastwork(1, s, broken=b)[1], 'wood')); ab = lambda s: (lambda: spec_geo(lambda l: abatis(l, s), [], 'wood'))
    D = {'wd_vickers': lambda: spec_kit(vickers, [cube(-24, -3.4, 12, 34, 3.4, 24), np.array([(24, -19, 0), (24, 19, 0), (-33, 0, 0), (0, 3, 14), (0, -3, 14)], float), cube(-7, -23, 0, 2, -8, 9)]),
         'wd_mg08': lambda: spec_kit(mg08, [cube(-26, -4, 14, 38, 4, 26), np.array([(22, -15, 0), (22, 15, 0), (-37, -11, 0), (-37, 11, 0), (10, -8, 15), (10, 8, 15)], float), cube(-2, -26, 0, 5, -10, 10)]),
         'wd_limber': lambda: spec_kit(limber, [cube(-27, -31, 0, 27, -25, 53), np.array([(x, y, z) for x in (-22, 24) for y, z0, z1 in ((-22, 27, 57), (22, 11, 42)) for z in (z0, z1)], float), cube(-14, 10, 0, 40, 60, 8)], surface='wood'),
         'wd_nest_a': ns(31, 86), 'wd_nest_b': ns(47, -82), 'wd_breastwork_a': bw(61, False), 'wd_breastwork_b': bw(73, True), 'wd_abatis_a': ab(5), 'wd_abatis_b': ab(9), 'wd_cable': lambda: spec_geo(cable, [], 'wood'),
         'wd_grave_gb': lambda: spec_grave(grave_gb, 3), 'wd_grave_de': lambda: spec_grave(grave_de, 8)}
    return D if only is None else {k: D[k]() for k in only}          # without names: builders, called one by one (build_all_props)
