"""Firebase and camp structures: log-and-sandbag bunkers, the FDC bunker, PSP helipad, GP tents, CONEX, guard tower, fuel bladder,
55-gal drums, water trailer, latrine, TOC antenna mast, ammo cans and crates, cots, PRC-25, jerry cans, rucksacks, the arms rack
(kit station), signs (FSB, LZ, claymore, mines), a culvert bunker; T camp: thatched FDC hooch is in p_village.
Origins on the ground; doors / fronts face +x unless noted.
"""
import numpy as np
import geo
import mv_geo as MG
import mv_shaders as M
import mv_tiles  # noqa: F401  (registers the generated tiling materials: mv_psp)
import shaders as S
from noise import fbm
import p_sandbag


def sandbag_row(length, courses, lod, seed, y=0.0, z=0.0, yaw=0.0):
    w, h = p_sandbag.wall(length=length, courses=courses, lod=lod, seed=seed, top=courses > 1)
    w.transform(geo.rot('z', yaw), (0, y, z))
    return w, h


def log_wall(x0, x1, y, z0, z1, mat, seed, r=4.2, lod=0):
    """stacked logs along x at y, from z0 to z1"""
    m = geo.Mesh(); rng = np.random.RandomState(seed)
    z = z0 + r
    k = 0
    while z < z1:
        pts = [(x0 + rng.uniform(-3, 3), y, z), ((x0 + x1) / 2, y + rng.uniform(-0.6, 0.6), z), (x1 + rng.uniform(-3, 3), y, z)]
        m.add(geo.tube(pts, r * rng.uniform(0.9, 1.08), sides=10 if lod == 0 else 6, mat=mat, part=geo.frame(seed=seed + k, tone=rng.rand())))
        z += 2 * r * 0.92; k += 1
    return m


BERM_THICK = 2.0     # overhaul 6 W1: the berm shell's thickness (MG.solidify). W1 fix pass (review W1-F3): 8 u (the first try) left an 8-u
                     # hollow between the berm's two skins that the fitted hulls bridged: invisible wall 608 -> 3464 cc on bunker_large
                     # (worst 6.6 -> 8.5 u), 88 -> 2360 cc on bunker_small. Measured in memory (fit + measure, out/ov6/w1f/berm_fit.py):
                     # 3 u: 920 cc / 8.0 u large, 8 cc / 4.5 u small; 2 u: 544 cc / 7.5 u large, 40 cc / 4.5 u small, but on the small
                     # bunker check_play 12 then found a hull 11.5 u off the drawn mesh (36 u of wall): 2 u large, 3 u small
BERM_THICK_BY_KIND = {'large': 2.0, 'small': 3.0}


def bunker_berm(L, W, H, seed):
    bp = geo.frame(seed=seed + 50)
    berm = MG.loft([(-L / 2 - 40, MG.rrect_section(W / 2 + 44, -6, H - 30, 2.4, n=16)), (-L / 2 + 10, MG.rrect_section(W / 2 + 30, -6, H - 8, 2.8, n=16)),
                    (L / 2 - 10, MG.rrect_section(W / 2 + 30, -6, H - 8, 2.8, n=16)), (L / 2 + 30, MG.rrect_section(W / 2 + 40, -6, H - 34, 2.4, n=16))],
                   'earth', bp, n=16, cap_front=False, cap_back=False)
    MG.remove_faces(berm, lambda c: (c[:, 2] < 2) | ((np.abs(c[:, 1]) < W / 2 - 2) & (c[:, 2] > 10)) | ((c[:, 0] > L / 2 - 20) & (np.abs(c[:, 1]) < W / 2 - 20)) | ((c[:, 0] < -L / 2 + 20) & (np.abs(c[:, 1]) < 30)))
    return berm


def bunker_hulls(kind='large', seed=61):
    """overhaul 2 hull audit: the third hull was a 24-u slab over the whole berm footprint (-150..150 x -126..126 on the large one),
    so an invisible ledge ran round every bunker 20-50 u out from where the earth visibly starts (69 % of that box over 10 u from any
    surface). Now the berm is the convex hull of its own vertices on each side (a mound side is convex), the block and the slit
    parapet as before"""
    L, W, H = (200, 150, 96) if kind == 'large' else (150, 120, 90)
    V = bunker_berm(L, W, H, seed).V
    V = V[V[:, 2] > -4.0]
    out = [MG.pts_box(-L / 2, -W / 2 - 2, -26, L / 2, W / 2 + 2, H + 14)]
    out.append(MG.pts_box(L / 2, -W / 2 - 10, -2, L / 2 + 42, W / 2 + 10, 40))
    for sy in (-1, 1):
        side = V[sy * V[:, 1] > W / 2 - 4]
        if len(side) >= 8: out.append(np.concatenate([side, [[side[:, 0].min(), sy * (W / 2 - 2), -4.0], [side[:, 0].max(), sy * (W / 2 - 2), -4.0]]]))
    return out


DOOR_HALF = 32.0     # the bunkers' open back: 64 u (was 52). A player box stays square to the world axes: 45.3 u at a 45-degree yaw, plus the
                     # hull fit's 4-u tolerance a side (collision track, 16 Dec 2026)


def bunker(lod=0, seed=61, kind='large', gun=False):
    """log-and-sandbag fighting bunker: timber frame, log walls, firing slit to +x, sandbag parapet and roof layers under PSP + sandbags,
    an open back (a 64-u doorway between the back wall halves, DOOR_HALF). Collision track (16 Dec 2026, overhaul 2 point 8): the floor is at the
    ground (z 0). It was 24 u under it with the terrain cut inside (mv_places.terrain_holes), but the cut is whole 32-u terrain cells, so
    only a jagged pit in the middle was open (130 x 82 u in the large bunker, 82 x 52 in the small one) with see-through terrain edges,
    and the dressing stood under the ground round it. The firebase plateau is flat (z 620 under all six bunkers), so a floor on the
    ground needs no cut. The slit is 28 u high (36-64: eye height of a standing player) and the inside is dressed: a plank floor with
    duckboards on runners, a plank bench, a shelf with ammo cans and a PRC-25, cans by the slit, a jerry can, a ceiling lamp over head
    height, the MG pintle post in the large bunker. Hulls: hull_fit.py (FIT_HULLS: the inside and the doorway stay open)"""
    L, W, H = (200, 150, 96) if kind == 'large' else (150, 120, 90)
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    floor_z = 0.0
    SL0, SL1 = 36.0, 64.0                     # firing slit
    # floor: planks on the ground, duckboards on them (slats across two runners)
    ip = geo.frame(seed=seed + 70, tone=0.45)
    m.add(MG.box(-L / 2 + 4, -W / 2 + 4, floor_z, L / 2 - 4, W / 2 - 4, floor_z + 0.8, 'wood', p))
    for sy in (-1, 1): m.add(MG.box(-L / 2 + 12, sy * (W / 4) - 3, floor_z + 0.8, L / 2 - 10, sy * (W / 4) + 3, floor_z + 2.0, 'wood_dark', ip))
    xs = np.arange(-L / 2 + 12, L / 2 - 12, 11.0)
    for k, xx in enumerate(xs):
        m.add(MG.box(xx, -W / 2 + 12, floor_z + 2.0, xx + 8.0, W / 2 - 12, floor_z + 3.2, 'wood', geo.frame(seed=seed + 80 + k, tone=0.4 + 0.2 * ((k * 7) % 3) / 2)))
    # corner posts and beams
    for (sx, sy) in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        m.add(MG.cyl((sx * (L / 2 - 6), sy * (W / 2 - 6), floor_z), (sx * (L / 2 - 6), sy * (W / 2 - 6), H), 5.0, 'wood_dark', p, sides=8))
    for sy in (-1, 1):
        m.add(MG.cyl((-L / 2 + 2, sy * (W / 2 - 6), H - 4), (L / 2 - 2, sy * (W / 2 - 6), H - 4), 5.0, 'wood_dark', p, sides=8))
    for sx in (-1, 1):
        m.add(MG.cyl((sx * (L / 2 - 6), -W / 2 + 2, H - 4), (sx * (L / 2 - 6), W / 2 - 2, H - 4), 5.0, 'wood_dark', p, sides=8))
    # log walls: sides full height, front up to the slit and above it, back half height (entrance gap in the middle)
    for sy in (-1, 1):
        lw = log_wall(-L / 2, L / 2, sy * (W / 2), floor_z, H - 8, 'wood_dark', seed + 1 + sy, lod=lod)
        lw.transform(geo.rot('z', 0)); m.add(lw)
    fw = log_wall(-W / 2, W / 2, 0, floor_z, SL0 - 8.4, 'wood_dark', seed + 5, lod=lod); fw.transform(geo.rot('z', 90), (L / 2, 0, 0)); m.add(fw)
    fw2 = log_wall(-W / 2, W / 2, 0, SL1, H - 8, 'wood_dark', seed + 6, lod=lod); fw2.transform(geo.rot('z', 90), (L / 2, 0, 0)); m.add(fw2)
    m.add(MG.box(L / 2 - 6, -W / 2 + 6, SL0 - 4, L / 2 + 8, W / 2 - 6, SL0, 'wood', p))          # slit sill board
    for sy in (-1, 1):   # slit side posts
        m.add(MG.box(L / 2 - 6, sy * (W / 2 - 10) - 4, SL0, L / 2 + 4, sy * (W / 2 - 10) + 4, SL1, 'wood_dark', p))
    for sy in (-1, 1):   # back wall halves
        bw = log_wall(-W / 2 if sy < 0 else DOOR_HALF, -DOOR_HALF if sy < 0 else W / 2, 0, floor_z, H - 8, 'wood_dark', seed + 8 + sy, lod=lod)
        bw.transform(geo.rot('z', 90), (-L / 2, 0, 0)); m.add(bw)
    # roof: PSP sheet, then two layers of sandbags; a sandbag parapet around the slit
    m.add(MG.box(-L / 2 - 10, -W / 2 - 10, H - 4, L / 2 + 14, W / 2 + 10, H, 'psp', p))
    for row, zz in enumerate((H, H + 5)):
        for k in range(int((L + 20) / 64)):
            for yy in (-W / 2 + 8, -W / 2 + 32, 0, W / 2 - 32, W / 2 - 8):
                sb, hh = sandbag_row(64, 1, lod, seed + 20 + k + row * 7 + int(yy), y=yy + (10 if row else 0), z=zz, yaw=90)
                sb.transform(None, (-L / 2 + 32 + k * 64 + (16 if row else 0), 0, 0)); m.add(sb)
    sb, hh = sandbag_row(W + 20, 2, lod, seed + 40, yaw=90); sb.transform(None, (L / 2 + 20, 0, 0)); m.add(sb)   # parapet in front of the slit
    # inside (clear of the doorway lane |y| < DOOR_HALF at the back and of the aisle to the slit)
    bx0, by0, by1 = -L / 2 + 10, -W / 2 + 6, -W / 2 + 26                    # plank bench on legs, back-left
    m.add(MG.box(bx0, by0, floor_z + 16, bx0 + 56, by1, floor_z + 19, 'wood', ip))
    for (xx, yy) in ((bx0 + 4, by0 + 4), (bx0 + 52, by0 + 4), (bx0 + 4, by1 - 4), (bx0 + 52, by1 - 4)):
        m.add(MG.box(xx - 1.5, yy - 1.5, floor_z, xx + 1.5, yy + 1.5, floor_z + 16, 'wood_dark', ip))
    sx0, sx1, sy0 = -L / 2 + 24, L / 2 - 64, W / 2 - 16                     # shelf on the +y wall at 46 with brackets
    m.add(MG.box(sx0, sy0, floor_z + 44, sx1, W / 2 - 5, floor_z + 46, 'wood', ip))                   # shelf 46 u over the floor
    for xx in (sx0 + 6, (sx0 + sx1) / 2, sx1 - 6): m.add(MG.box(xx - 1, W / 2 - 8, floor_z + 32, xx + 1, W / 2 - 5, floor_z + 44, 'wood_dark', ip))
    for k in range(3):
        c_ = ammo_can(lod, seed + 90 + k); c_.transform(geo.rot('z', 90 if k == 1 else 0), (sx0 + 14 + k * 18, sy0 + 5, floor_z + 46)); m.add(c_)
    r_ = radio_prc25(lod, seed + 95); r_.transform(geo.rot('z', 180), (sx1 - 14, sy0 + 5, floor_z + 46)); m.add(r_)
    for k in range(3):                                                       # cans stacked by the slit, right side
        c_ = ammo_can(lod, seed + 100 + k); c_.transform(geo.rot('z', 90), (L / 2 - 22, W / 2 - 36 + (k % 2) * 16, floor_z + 3.2 + (k // 2) * 10)); m.add(c_)
    j_ = jerry_can(lod, seed + 104); j_.transform(geo.rot('z', 0), (L / 2 - 44, -W / 2 + 14, floor_z + 3.2)); m.add(j_)   # front-left corner
    # ceiling lamp tight under the PSP sheet (overhaul 3 fix pass: it hung at H - 29, 61 u over the floor in the small bunker, and its
    # fitted hull blocked 15-20 standing spots at face height). Now 6 u tall from H - 10: 80 / 86 u over the floor, over a standing
    # player's head (72 + the 3.2-u duckboards), level with the side beams (bottom at H - 9)
    m.add(MG.lathe_x([(0, 0), (4, 0), (5, 2.5), (3.5, 4.5), (1.5, 6), (0, 6)], 'gunsteel', sides=10, part=ip).transform(geo.rot('y', -90), (0, W / 4, H - 10)))
    if gun:                                                                  # M60 / M2 pintle post at the slit
        m.add(MG.box(L / 2 - 34, -14, floor_z + 3.2, L / 2 - 10, 14, floor_z + 4.4, 'gunsteel', p))
        m.add(MG.cyl((L / 2 - 22, 0, floor_z + 4.4), (L / 2 - 22, 0, SL0 + 2), 2.2, 'gunsteel', p, sides=8))
        m.add(MG.cyl((L / 2 - 22, 0, SL0 + 2), (L / 2 - 22, 0, SL0 + 6), 3.4, 'gunsteel', p, sides=8))
    # sand/earth berm around the outside up to the roof line
    m.add(MG.solidify(bunker_berm(L, W, H, seed), BERM_THICK_BY_KIND.get(kind, BERM_THICK)))   # overhaul 6 W1: the berm's cut ends showed its open inside (seen through)
    m.recompute_normals(angle=50)
    return m


def fdc_bunker(lod=0, seed=62):
    """FDC: a half-buried CONEX container with a sandbag-walled, PSP-roofed porch in front (the plotting table goes inside the porch);
    radio antennas on the roof; opening to +x"""
    p = geo.frame(seed=seed, panel_u=48.0, panel_v=48.0)
    m = geo.Mesh()
    cx0, cx1 = -120, 40; w = 50; h = 86
    m.add(MG.box(cx0, -w, 0, cx1, w, h, 'od', p, r=2.0))                                     # the CONEX box
    for xx in np.arange(cx0 + 12, cx1 - 6, 12):                                               # corrugations as ribs
        for sy in (-1, 1): m.add(MG.box(xx, sy * w, 4, xx + 4, sy * (w + 1.6), h - 4, 'od', p))
    # overhaul 3 fix pass: the doors were drawn swung open on a dark interior plate, a solid "open door" (the school's sham door again).
    # Now shut: two leaves across the end, four locking bars with their cam keepers and handles, so it reads as closed
    for s in (-1, 1): m.add(MG.box(cx1 - 1, 0 if s > 0 else -w + 2, 2, cx1 + 1.6, w - 2 if s > 0 else 0, h - 2, 'od', p, r=1.0))   # leaves
    m.add(MG.box(cx1 + 1.6, -0.8, 4, cx1 + 2.4, 0.8, h - 4, 'gunsteel', p))                    # the seam strip
    for yy in (-36.0, -12.0, 12.0, 36.0):                                                    # locking bars, keepers top and bottom, handles
        m.add(MG.cyl((cx1 + 3.4, yy, 4), (cx1 + 3.4, yy, h - 4), 1.1, 'gunsteel', p, sides=6))
        for zz in (8.0, h - 8.0): m.add(MG.box(cx1 + 1.6, yy - 2.4, zz - 2, cx1 + 5.0, yy + 2.4, zz + 2, 'gunsteel', p))
        m.add(MG.box(cx1 + 3.4, yy - 0.6, 38, cx1 + 3.4 + 9.0, yy + 0.6, 40, 'gunsteel', p))
    # porch: sandbag walls both sides, PSP roof on posts, open front
    for s in (-1, 1):
        for k in range(2):
            sb, hh = sandbag_row(64, 3, lod, seed + 10 + k + s, yaw=0); sb.transform(None, (cx1 + 32 + k * 64, s * 58, 0)); m.add(sb)
    for (xx, yy) in ((cx1 + 12, -56), (cx1 + 12, 56), (cx1 + 124, -56), (cx1 + 124, 56)):
        m.add(MG.cyl((xx, yy, 0), (xx, yy, 92), 4.0, 'wood_dark', p, sides=8))
    m.add(MG.box(cx1 - 4, -66, 90, cx1 + 134, 66, 94, 'psp', p))
    for k in range(3):   # sandbag layer on the porch roof
        sb, hh = sandbag_row(120, 1, lod, seed + 30 + k, yaw=0); sb.transform(None, (cx1 + 66, -40 + k * 40, 94)); m.add(sb)
    # roof: sandbags on the CONEX, antenna mast and whip antennas, a field phone wire reel
    for k in range(4):
        sb, hh = sandbag_row(150, 1, lod, seed + 40 + k, yaw=0); sb.transform(None, (-40, -36 + k * 24, h)); m.add(sb)
    m.add(MG.cyl((-100, 30, h), (-100, 30, h + 160), 1.6, 'gunsteel', p, sides=6))
    m.add(MG.cyl((-100, 30, h + 160), (-100, 30, h + 200), 0.6, 'gunsteel', p, sides=6))
    m.add(MG.cyl((-60, -30, h), (-60, -30, h + 110), 0.8, 'gunsteel', p, sides=6))
    SIGN = MG.text_img(['FDC', 'B BTRY 1/21 ARTY'], 256, 96, color=(0.92, 0.9, 0.85), fonts=MG.STENCIL, size=34)
    # overhaul 6 W1 fix pass (open faces, check_world 11: 3751 px at 1080p): the sign decal sat at y -62.2, inside the porch's -y sandbag
    # wall, so from inside the porch its back showed through the bags. Now a painted board nailed to the CONEX's -y side, proud of the
    # ribs, with the decal on its face (the board closes the decal's back)
    m.add(MG.box(cx0 + 28, -w - 3.4, 33, cx0 + 96, -w - 1.6, 63, 'wood_dark', p, r=0.3))
    for xx in (cx0 + 31, cx0 + 93):
        for zz in (35.5, 60.5): m.add(MG.cyl((xx, -w - 3.4, zz), (xx, -w - 3.9, zz), 0.5, 'gunsteel', p, sides=5))   # nail heads
    m.add(geo.decal('fdc', (cx0 + 30, -w - 3.4, 36), (1, 0, 0), (0, 0, 1), (64, 24), lift=0.8))     # overhaul 6 final fix: 0.06 u z-fought (check_world 15, 1,536 u2); 0.8 u (W4.3's 1-2 u rule, over check 15's 0.5)
    m.recompute_normals(angle=50)
    return m, dict(fdc=SIGN)


def psp_pad(lod=0, seed=63, size=600):
    """pierced steel planking helipad with a painted H. 12 Nov review: the wind sock pole stood inside the rotor cylinder (check_play
    check 4); it is its own prop now (windsock), placed outside the cylinder.
    Round 9 (skink52: "the helicopter pads pop quite badly"): LOD0's plank tops took a tilted normal from their 0.2-u bevels (a cushion on every
    plank), and lod_decimate's clustered steps, from 100 on, lost it and moved plank corners and uvs. Now the tops are flat, and lod 1 is the same
    planks as single quads with the same uvs and normals plus a skirt: only the bevels are missing, a tenth of a pixel wide at the switch. Do not run
    lod_decimate.py on it"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    # overhaul 2 (AAA pass): the planks are laid as real PSP is, side by side with the ends staggered half a plank between neighbours
    # (was: rows of 120 u with every other row shifted 20 u sideways), and they carry the tiling mv_psp texture (tools/mv_tiles.py
    # psp: holes, flanges, ribs, mud) on uvs that put its plank edges on the planks' own edges, 360 px/m instead of the baked 80
    n = int(size / 38)
    for i in range(n):
        x0 = -size / 2 + i * 38
        cuts = sorted({-size / 2, size / 2} | {float(c) for c in np.arange(-size / 2 + (60.0 if i % 2 else 120.0), size / 2, 120.0)})
        for y0, y1 in zip(cuts[:-1], cuts[1:]):
            if y1 - y0 <= 1.0: continue
            if lod == 0: m.add(MG.box(x0, y0, 0, x0 + 38, y1, 1.6, 'psp', p, r=0.2)); continue
            m.add(geo.surface(np.array([[(x0, y0, 1.6), (x0, y1, 1.6)], [(x0 + 38, y0, 1.6), (x0 + 38, y1, 1.6)]]), 'psp', p))
    if lod:
        xa, xb, yb = -size / 2, -size / 2 + n * 38, size / 2; q = [(xa, -yb), (xb, -yb), (xb, yb), (xa, yb)]
        for a, b in zip(q, q[1:] + q[:1]): m.add(geo.surface(np.array([[(*a, 0.0), (*a, 1.6)], [(*b, 0.0), (*b, 1.6)]]), 'psp', p))
    PSP_S = 228.0
    fp = np.array([m.charts[c]['mat'] == 'psp' for c in m.FC]) if len(m.FC) else np.zeros(0, bool)
    vs = np.unique(m.F[fp].ravel())
    m.T[vs] = np.stack([(m.V[vs, 0] + size / 2) / PSP_S, (m.V[vs, 1] + size / 2) / PSP_S], 1)
    H = MG.text_img(['H'], 256, 256, color=(0.9, 0.88, 0.8), fonts=MG.SANS, size=230)
    m.add(geo.decal('H', (-110, -130, 1.6), (1, 0, 0), (0, 1, 0), (220, 260), lift=1.0))     # overhaul 6 W4.3: 0.06 u over the planks z-fought (check_world 15); fix pass (review W4-R2): 0.5 sat on check 15's 0.5-u limit, 1.0 u (the plan's 1-2 u)
    m.recompute_normals(angle=30)
    top = np.flatnonzero(m.face_normals()[:, 2] > 0.99); v = m.F[top].ravel(); k = len(m.V)          # round 9: the tops get corners of their own, straight up
    m.V, m.T, m.N = np.vstack([m.V, m.V[v]]), np.vstack([m.T, m.T[v]]), np.vstack([m.N, np.tile([0.0, 0.0, 1.0], (len(v), 1))]); m.F = m.F.copy(); m.F[top] = k + np.arange(len(v)).reshape(-1, 3)
    return m, dict(H=H)


def windsock(lod=0, seed=63):
    """the LZ wind sock: a steel pole, 130 u, with the orange sock streaming off its top (origin at the pole foot)"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    m.add(MG.cyl((0, 0, 0), (0, 0, 130), 1.8, 'gunsteel', p, sides=6))
    m.add(MG.cyl((0, 0, 0), (0, 0, 6), 6.0, 'gunsteel', p, sides=8))
    m.add(MG.solidify(geo.tube([(0, 0, 128), (-30, -10, 124), (-60, -24, 118)], [7, 6, 4], sides=10, mat='canvas_or', part=p, caps=False), 0.6))   # W1: open sock, cloth both sides
    m.recompute_normals(angle=50)
    return m


# ---------------------------------------------------------------- playtest 9 (issue 5): the T helicopter pad marking and its wind sock
def _stone(c, size, yaw, rng, mat, part, sides=7, sink=1.5, lod=0):
    """one field stone, an irregular flattened boulder (origin on the ground, `sink` u of it buried), closed top and bottom.
    c (x, y); size (sx, sy, sz) of the part above the ground. lod 1 / 2 (round 9): the same stone, vertices, charts and uvs with fewer faces (the
    rows under the ground and the middle ones left out; 2: also every other column)"""
    sx, sy, sz = size
    th = np.linspace(0, 2 * np.pi, sides + 1) + rng.uniform(0, 2 * np.pi)
    jr = 1.0 + rng.uniform(-0.28, 0.2, sides); jr = np.append(jr, jr[0])           # per-column radius jitter (seam closed): angular
    jz = 1.0 + rng.uniform(-0.25, 0.12, sides); jz = np.append(jz, jz[0])
    prof = [(0.90, -sink / max(sz, 1e-3)), (1.0, 0.22), (0.92, 0.62), (0.6, 0.92), (0.2, 1.0)]     # (radius, height) fractions: a flat-topped field stone
    P = np.zeros((sides + 1, len(prof), 3))
    for j, (rf, zf) in enumerate(prof):
        P[:, j, 0] = np.cos(th) * sx * 0.5 * rf * jr
        P[:, j, 1] = np.sin(th) * sy * 0.5 * rf * jr
        P[:, j, 2] = zf * sz * (jz if zf > 0 else 1.0)
    m = geo.surface(P, mat, part)
    fn = m.face_normals(); cen = m.V[m.F].mean(1); radial = cen.copy(); radial[:, 2] = 0
    if np.einsum('ij,ij->i', fn, radial).mean() < 0: m.F = m.F[:, ::-1]
    if lod:
        flip = not np.array_equal(m.F[0], geo.surface(P, mat, part).F[0]); nr = len(prof); rows = (0, 1, 2, 4) if lod == 1 else (0, 1, 4)
        cols = list(range(sides + 1)) if lod == 1 else list(range(0, sides, 2)) + [sides]; F = []
        for i, i2 in zip(cols[:-1], cols[1:]):
            for j, j2 in zip(rows[:-1], rows[1:]): a, b, c_, d = i * nr + j, i2 * nr + j, i2 * nr + j2, i * nr + j2; F += [(a, b, c_), (a, c_, d)]
        m.F = np.array(F, np.int64)[:, ::-1] if flip else np.array(F, np.int64); m.FC = np.zeros(len(F), np.int64); m.FP = np.zeros(len(F), np.int64)
    top = P[:-1, -1]; m.add(geo.disk(top.mean(0), top, (0, 0, 1), mat, part))
    bot = P[:-1, 0]; b_ = geo.disk(bot.mean(0), bot, (0, 0, -1), mat, part)
    if lod: b_.F, b_.FC, b_.FP = b_.F[:1], b_.FC[:1], b_.FP[:1]          # one face stays under the ground: an empty part would drop its chart from the list
    m.add(b_)
    m.transform(geo.rot('z', yaw), (c[0], c[1], 0.0))
    return m


def _lime_h_img(w=1536, h=1792, seed=141):
    """the lime-wash H (RGBA 0..1): two strokes along the image's y (the helicopter's axis once laid), a cross bar, brushed on with a
    wide broom: streaks along each stroke, ragged edges, bare patches, drips and splashes past the edge, boot and wheel scuffs.
    Proportions on the ground: 240 u across, 280 u along, strokes 60 u wide, the bar 50 u deep (see helipad_t)"""
    from PIL import Image, ImageDraw, ImageFilter
    rng = np.random.RandomState(seed)
    su, sv = w / 240.0, h / 280.0                       # px per unit across / along
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    k = 768.0 / w; xn, yn = xx * k, yy * k             # noise, blur and splash sizes were tuned at 768 px across (3.2 px/u)
    def mask_of(rects, blur):
        im = Image.new('L', (w, h), 0); d = ImageDraw.Draw(im)
        for r in rects: d.rectangle(r, fill=255)
        return np.asarray(im.filter(ImageFilter.GaussianBlur(blur)), np.float32) / 255.0
    strokes = [(0, 0, 60 * su, h), (180 * su, 0, w, h)]
    bar = [(60 * su - 4, (140 - 25) * sv, 180 * su + 4, (140 + 25) * sv)]
    ms = mask_of([(x0 + 3 * su, y0 + 4 * sv, x1 - 3 * su, y1 - 4 * sv) for (x0, y0, x1, y1) in strokes], 5.0 / k)
    mb = mask_of([(x0, y0 + 3 * sv, x1, y1 - 3 * sv) for (x0, y0, x1, y1) in bar], 5.0 / k)
    # broom marks: soft, a little longer along the stroke (image y for the strokes, image x for the bar) than across it; powdery mottle
    st_s = fbm(xn * 0.035, yn * 0.012, 0.3, 4, seed=seed + 1)
    st_b = fbm(xn * 0.012, yn * 0.035, 0.7, 4, seed=seed + 2)
    m = np.maximum(ms, mb)
    streak = np.where(ms >= mb, st_s, st_b)
    mott = fbm(xn * 0.08, yn * 0.08, 1.7, 4, seed=seed + 5)
    edge = fbm(xn * 0.03, yn * 0.03, 1.1, 4, seed=seed + 3)
    a = (m + 0.30 * edge) > 0.55                                                       # ragged outline
    bare = fbm(xn * 0.02, yn * 0.02, 2.3, 4, seed=seed + 4) + 0.25 * mott
    a &= bare < 0.58                                                                   # worn-through patches (blotches, not lines)
    # splashes and drips just past the edges
    im = Image.new('L', (w, h), 0); d = ImageDraw.Draw(im)
    for (x0, y0, x1, y1) in strokes + bar:
        for _ in range(26):
            side = rng.randint(4)
            if side < 2: x = rng.uniform(x0, x1); y = (y0 if side == 0 else y1) + rng.uniform(-18, 18) / k
            else: y = rng.uniform(y0, y1); x = (x0 if side == 2 else x1) + rng.uniform(-18, 18) / k
            r = rng.uniform(1.5, 6.0) / k; d.ellipse([x - r, y - r * rng.uniform(0.6, 1.4), x + r, y + r], fill=255)
    a |= np.asarray(im, np.float32) > 128
    # colour: lime white, greyed and earth-stained where the coat is thin, wheel / boot scuffs across it
    thin = np.clip(0.35 - 0.6 * streak - 0.3 * mott, 0, 1)
    lime = np.array([0.91, 0.90, 0.86], np.float32); dirt = np.array([0.56, 0.47, 0.37], np.float32)
    col = lime[None, None] * (0.94 + 0.06 * mott[..., None])
    col = col * (1 - 0.4 * thin[..., None]) + dirt[None, None] * 0.4 * thin[..., None]
    scuff = np.zeros((h, w), np.float32)
    for _ in range(9):
        cx, cy = rng.uniform(0, w), rng.uniform(0, h); r = rng.uniform(10, 34) * su; ang = rng.uniform(0, np.pi)
        dx, dy = xx - cx, yy - cy; u_ = dx * np.cos(ang) + dy * np.sin(ang); v_ = -dx * np.sin(ang) + dy * np.cos(ang)
        scuff = np.maximum(scuff, np.clip(1 - (u_ / (r * 2.2)) ** 2 - (v_ / (r * 0.5)) ** 2, 0, 1))
    col = col * (1 - 0.3 * scuff[..., None]) + dirt[None, None] * 0.3 * scuff[..., None]
    rgba = np.zeros((h, w, 4), np.float32); rgba[..., :3] = np.clip(col, 0, 1); rgba[..., 3] = a.astype(np.float32)
    return rgba


def helipad_t(lod=0, seed=141, ring_r=212.0, n_ring=28):
    """PT9 issue 5: the PAVN field LZ marking for the T pads. Flat (top <= 6 u), non-solid, origin on the ground at the pad centre:
    a lime-washed H laid on the swept earth (decal 1.25 u over the origin), its outline picked out in whitewashed field stones, and an
    outer ring of them at ring_r (r 212: 23 u inside road 1's edge at the east pad). The H's strokes run along +x, the helicopter's axis
    at pad_yaw 0, so it reads upright from the cockpit on the parked heading. The Mi-8's main wheels (track about 180 u) land on the
    strokes, the nose wheel ahead of the bar: no stone under a wheel. Round 9: every LOD has every stone in its own shape and
    texels (lod 1 rolled the dice differently: half the stones went and the rest changed shape and showed other stones' texels)"""
    p = geo.frame(seed=seed)
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    m.add(geo.decal('H', (-140.0, 120.0, 0.0), (0, -1, 0), (1, 0, 0), (240.0, 280.0), lift=1.25))   # u across (y), v along (x)
    # the H outline (counter-clockwise), stones 9 u outside it, every ~25 u, none closer than 15 u to another
    H = [(-140, -120), (140, -120), (140, -60), (25, -60), (25, 60), (140, 60), (140, 120), (-140, 120), (-140, 60), (-25, 60), (-25, -60), (-140, -60)]
    pts = []
    for k in range(len(H)):
        a = np.array(H[k], float); b = np.array(H[(k + 1) % len(H)], float); d = b - a; L_ = float(np.linalg.norm(d))
        nrm = np.array([d[1], -d[0]]) / L_
        for t in np.arange(12.0, L_ - 6.0, 25.0):
            q = a + d * (t / L_) + nrm * 9.0
            if all(np.hypot(*(q - o)) >= 15.0 for o in pts): pts.append(q)
    ring = [np.array([ring_r * np.cos(t), ring_r * np.sin(t)]) for t in np.linspace(0, 2 * np.pi, n_ring, endpoint=False) + rng.uniform(0, 0.2)]
    for i, q in enumerate(pts + ring):
        big = i >= len(pts)
        size = (rng.uniform(16, 23), rng.uniform(11, 15), rng.uniform(4.0, 5.2)) if big else (rng.uniform(12, 18), rng.uniform(8, 12), rng.uniform(3.4, 4.8))
        jit = rng.uniform(-3, 3, 2); yaw = rng.uniform(0, 360); m.add(_stone(q + jit, size, yaw, rng, 'lime' if rng.uniform() > 0.12 else 'stone', p, lod=lod))
    m.recompute_normals(angle=34)          # crisp stone facets (the decal is one flat quad)
    return m, dict(H=_lime_h_img(seed=seed))


def _ring_path(c, ax, ay, n=10, plane='xy'):
    """closed ellipse path (n + 1 points, first repeated) round c, semi-axes ax / ay, in plane 'xy' or 'yz'"""
    t = np.linspace(0, 2 * np.pi, n + 1)
    c = np.asarray(c, float)
    if plane == 'xy': return c + np.stack([ax * np.cos(t), ay * np.sin(t), np.zeros_like(t)], 1)
    return c + np.stack([np.zeros_like(t), ax * np.cos(t), ay * np.sin(t)], 1)


def _up_frame(seed, tone=0.6):
    """part frame with local x up the world z (the bamboo shader lays its nodes along local x)"""
    return geo.frame(R=np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]]), seed=seed, tone=tone)


def windsock_t(lod=0, seed=142):
    """PT9 issue 5: the T pads' wind sock, field-made (origin at the pole foot, sock streaming to -x): two bamboo culms lashed where
    they overlap (152 u to the top), a rattan hoop on a short arm, a sock sewn from five bands of faded red and white parachute
    cloth drooping in a light wind, three guy ropes to bamboo pegs at r 42, a few stones round the foot"""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    sd = 7 if lod == 0 else 5
    m.add(geo.tube([(0, 0, -8), (0, 0, 45), (0, 0, 98)], [2.7, 2.6, 2.4], sides=sd + 1, mat='bamboo', part=_up_frame(seed, 0.55)))
    m.add(geo.tube([(0, 4.6, 82), (0, 4.6, 118), (0, 4.6, 152)], [2.0, 1.9, 1.7], sides=sd, mat='bamboo', part=_up_frame(seed + 1, 0.75)))
    rope = geo.frame(seed=seed + 2)
    for z in ((86.0, 94.0, 122.0) if lod == 0 else (90.0, 122.0)):
        if z < 100: m.add(geo.tube(_ring_path((0, 2.3, z), 3.4, 5.6, n=10), 0.75, sides=5, mat='rope', part=rope, caps=False))
        else: m.add(geo.tube(_ring_path((0, 4.6, z), 2.6, 2.6, n=8), 0.6, sides=4, mat='rope', part=rope, caps=False))
    # the arm and the hoop (the sock's mouth faces +x, into the wind)
    hc = np.array([-12.0, 4.6, 147.0])
    m.add(MG.cyl((0, 4.6, 147.0), (hc[0] + 7.5, hc[1], hc[2]), 1.0, 'bamboo', geo.frame(seed=seed + 3, tone=0.7), sides=5))
    m.add(geo.tube(_ring_path(hc, 7.6, 7.6, n=14 if lod == 0 else 10, plane='yz'), 0.6, sides=5, mat='rope', part=rope, caps=False))
    # PT9 review: the arm stopped 7.5 u short of the hoop's plane (the sock floated off the pole in the close shots): a fork of two
    # split-bamboo rods from the arm's end to the hoop's top and bottom carries it
    for dz in (7.6, -7.6):
        m.add(MG.cyl((hc[0] + 7.5, hc[1], hc[2]), (hc[0] + 0.3, hc[1], hc[2] + dz * 0.97), 0.75, 'bamboo', geo.frame(seed=seed + 4, tone=0.7), sides=5))
    # the sock: a drooping path, five bands
    path = np.array([[0.0, 0.0, 0.0], [-16.0, -2.5, -3.5], [-32.0, -5.5, -8.0], [-47.0, -8.0, -13.5], [-61.0, -10.0, -19.5], [-73.0, -11.0, -25.0]]) + hc
    rad = np.array([7.4, 6.7, 5.9, 5.1, 4.3, 3.5])
    cut = np.linspace(0, 1, 6)
    s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]); s_ /= s_[-1]
    for b in range(5):
        tt = np.linspace(cut[b], cut[b + 1], 3)
        pp = np.stack([np.interp(tt, s_, path[:, k]) for k in range(3)], 1); rr = np.interp(tt, s_, rad)
        rr = rr * (1.0 + np.array([0.0, 0.05, 0.0]) * (lod == 0))               # a little belly between the seams
        mat = 'canvas_red' if b % 2 == 0 else 'canvas_wh'
        m.add(MG.solidify(geo.tube(pp, rr, sides=12 if lod == 0 else 8, mat=mat, part=geo.frame(seed=seed + 10 + b), caps=False), 0.5))
    # guy ropes to pegs, a slight sag
    top = np.array([0.0, 4.6, 122.0])
    for k, a in enumerate((30.0, 150.0, 270.0)):
        pr = np.radians(a); peg = np.array([42.0 * np.cos(pr), 42.0 * np.sin(pr), 4.0])
        mid = (top + peg) / 2 - np.array([0, 0, 2.5])
        m.add(geo.tube([top, mid, peg], 0.32, sides=4, mat='rope', part=rope, caps=False))
        m.add(MG.cyl(peg * np.array([1.0, 1.0, 0.0]) + np.array([0, 0, -7.0]), peg * np.array([1.04, 1.04, 0.0]) + np.array([0, 0, 6.0]), 0.9, 'bamboo',
                     _up_frame(seed + 20 + k, 0.4), sides=5, r1=0.7))
    if lod == 0:
        for k in range(5):
            a = 2 * np.pi * k / 5 + rng.uniform(-0.3, 0.3); r = rng.uniform(6.5, 9.0)
            m.add(_stone((r * np.cos(a), 2.3 + r * np.sin(a)), (rng.uniform(7, 10), rng.uniform(5, 7), rng.uniform(3.5, 5.5)), rng.uniform(0, 360), rng, 'stone', rope, sides=6, sink=1.0))
    m.recompute_normals(angle=50)
    return m


def _lime(ctx):
    """whitewash on field stones: lime white, flaked off to the grey stone on the edges and in patches, mud splashed up the foot"""
    from shaders import _c, mix, mud_layer, ao_tint
    from noise import smoothstep
    P = ctx.P
    n = fbm(P[:, 0] * 0.21, P[:, 1] * 0.21, P[:, 2] * 0.21, 4, seed=811)
    fl = fbm(P[:, 0] * 0.11, P[:, 1] * 0.11, P[:, 2] * 0.11, 4, seed=812) * 0.5 + 0.5
    flake = np.clip(smoothstep(0.58, 0.72, fl) + ctx.edge * 0.5 * smoothstep(0.45, 0.6, fl), 0, 1)
    col = mix(_c(0.86, 0.85, 0.80) * (0.93 + 0.08 * n[:, None]), _c(0.44, 0.42, 0.38) * (0.9 + 0.15 * n[:, None]), flake * 0.85)
    h = 0.25 * n - 0.35 * flake
    rough = 0.82 + 0.1 * flake
    col, rough, h, _ = mud_layer(ctx, col, rough, h, top=1.6, amount=0.75, splash=0.35)
    return dict(color=np.clip(ao_tint(col, ctx, 0.5), 0, 1), rough=np.clip(rough, 0, 1), height=h)


def _field_stone(ctx):
    """bare field stone (grey-brown, lichen spots, damp foot)"""
    from shaders import _c, mix, mud_layer, ao_tint
    from noise import smoothstep
    P = ctx.P
    n = fbm(P[:, 0] * 0.15, P[:, 1] * 0.15, P[:, 2] * 0.15, 5, seed=821)
    li = smoothstep(0.62, 0.75, fbm(P[:, 0] * 0.3, P[:, 1] * 0.3, P[:, 2] * 0.3, 3, seed=822) * 0.5 + 0.5)
    col = mix(_c(0.44, 0.41, 0.36), _c(0.33, 0.30, 0.26), np.clip(n * 0.6 + 0.5, 0, 1)[:, None])
    col = mix(col, _c(0.62, 0.62, 0.50), li * 0.5)
    h = 0.35 * n
    col, rough, h, _ = mud_layer(ctx, col, np.full(ctx.n, 0.86, np.float32), h, top=1.6, amount=0.7, splash=0.3)
    return dict(color=np.clip(ao_tint(col, ctx, 0.55), 0, 1), rough=rough, height=h)


def gp_tent(lod=0, seed=64):
    """GP medium tent (ridge tent) with its door flap laced shut on +x, sandbag skirt; 640 x 400 x 160"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    L, W, H, wall = 320, 200, 150, 60
    # canvas: two slopes + two gable ends, as thin plates
    for s in (-1, 1):
        m.add(MG.plate((-L / 2, s * W / 2, wall), (L, 0, 0), (0, -s * W / 2, H - wall), 'tent', p, thick=1.0))
        m.add(MG.plate((-L / 2, s * W / 2, 0), (L, 0, 0), (0, 0, wall), 'tent', p, thick=1.0))
    # gable triangles
    for sx in (-1, 1):
        g = geo.Mesh()
        tri = geo.prism([(-W / 2, wall), (W / 2, wall), (0, H)], -0.6, 0.6, 'tent', p)
        tri.transform(geo.rot('z', 90), (sx * L / 2, 0, 0))
        m.add(tri)
        if sx > 0:
            # overhaul 3 fix pass: the flap was drawn rolled up over a dark interior plate, a solid "open door". Now laced down: two
            # canvas leaves meeting at a lacing seam (rope stitches criss-crossing it), a reinforcing strip at the hem
            for s_ in (-1, 1):
                m.add(MG.plate((L / 2 + 0.8, 0 if s_ > 0 else -32, 0), (0, 32, 0), (0, 0, wall + 8), 'tent', p, thick=0.8))
            m.add(MG.box(L / 2 + 0.8, -34, 0, L / 2 + 2.0, 34, 3, 'tent', p))
            for zz in np.arange(6.0, wall + 2.0, 7.0):
                for t_ in (-1, 1): m.add(MG.cyl((L / 2 + 1.9, -3.0 * t_, zz), (L / 2 + 1.9, 3.0 * t_, zz + 6.0), 0.35, 'rope', p, sides=4))
    # poles, guy ropes with pegs
    for xx in (-L / 2 + 4, 0, L / 2 - 4):
        m.add(MG.cyl((xx, 0, 0), (xx, 0, H + 6), 2.2, 'wood', p, sides=8))
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.add(MG.cyl((sx * L / 2, sy * W / 2, wall), (sx * (L / 2 + 50), sy * (W / 2 + 40), 0), 0.5, 'rope', p, sides=5))
            m.add(MG.cyl((sx * (L / 2 + 50), sy * (W / 2 + 40), -2), (sx * (L / 2 + 50), sy * (W / 2 + 40), 8), 1.2, 'wood', p, sides=6))
    for k in range(int(L / 64)):   # sandbag skirt both sides
        for s in (-1, 1):
            sb, hh = sandbag_row(64, 2, lod, seed + 10 + k + s); sb.transform(None, (-L / 2 + 32 + k * 64, s * (W / 2 + 14), 0)); m.add(sb)
    # (overhaul 3 fix pass: no cots inside: the flap is laced shut and nothing in there is seen)
    m.recompute_normals(angle=50)
    return m


def gp_tent_hulls(L=320.0, W=200.0, H=150.0, wall=60.0):
    """overhaul 2 hull audit (63 % of the old two boxes floated: the ridge box stood 40 u clear of both slopes): the tent's own
    pentagonal prism, plus the sandbag skirts along both sides"""
    sec = [(-W / 2 - 1, 0), (W / 2 + 1, 0), (W / 2 + 1, wall), (0, H + 2), (-W / 2 - 1, wall)]
    out = [np.array([(x, y, z) for x in (-L / 2 - 1, L / 2 + 1) for (y, z) in sec], float)]
    for s in (-1, 1):
        out.append(MG.pts_box(-L / 2, s * (W / 2 + 2) if s > 0 else -(W / 2 + 26), 0, L / 2, (W / 2 + 26) if s > 0 else -(W / 2 + 2), 16))
    return out


def culvert_hulls(L=180.0, R=56.0, cover=16.0, nseg=7):
    """overhaul 2 hull audit: the old hull was a solid 180 x 128 x 70 box, so the sleeping culvert (open at both ends) could not be
    entered. Now the arch is nseg convex shell segments (steel + the sandbag cover over it), open inside, and the two blast walls at
    the ends as before (lower: two courses)"""
    out = []
    th = np.linspace(0, np.pi, nseg + 1)
    for a, b in zip(th[:-1], th[1:]):
        pts = [(x, r * np.cos(t), max(r * np.sin(t), 0.0)) for x in (-L / 2, L / 2) for t in (a, b) for r in (R - 1.0, R + cover)]
        out.append(np.array(pts, float))
    for sx in (-1, 1):
        out.append(MG.pts_box(sx * (L / 2 + 30) - 12, -R - 20, 0, sx * (L / 2 + 30) + 12, R + 20, 24))
    return out


def cot(lod=0, seed=65):
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    m.add(MG.box(-38, -14, 16, 38, 14, 18, 'canvas', p, r=0.5))
    for (sx, sy) in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        m.add(MG.cyl((sx * 34, sy * 13, 0), (sx * 34, -sy * 13, 17), 0.8, 'wood', p, sides=6))
    m.add(MG.box(-34, -10, 18, -20, 10, 22, 'canvas', p, r=1.5))    # rolled poncho liner
    return m


def conex(lod=0, seed=66):
    """CONEX shipping container (8 x 6 x 7 ft), doors on +x"""
    p = geo.frame(seed=seed, panel_u=48.0, panel_v=48.0)
    m = geo.Mesh()
    L, W, H = 96, 72, 84
    m.add(MG.box(-L / 2, -W / 2, 0, L / 2, W / 2, H, 'od', p, r=1.5))
    for xx in np.arange(-L / 2 + 8, L / 2 - 4, 10):
        for sy in (-1, 1): m.add(MG.box(xx, sy * W / 2, 3, xx + 3.5, sy * (W / 2 + 1.4), H - 3, 'od', p))
    for s in (-1, 1): m.add(MG.cyl((L / 2 + 1, s * 12, 10), (L / 2 + 1, s * 12, H - 10), 1.2, 'gunsteel', p, sides=6))   # door bars
    STEN = MG.text_img(['US ARMY', 'TRANSPORTATION CORPS'], 256, 64, color=(0.9, 0.9, 0.86), fonts=MG.STENCIL, size=22)
    m.add(geo.decal('sten', (-30, -W / 2 - 1.6, 50), (1, 0, 0), (0, 0, 1), (60, 16), lift=0.8))     # overhaul 6 final fix: 0.26 u off the ribs z-fought
    m.recompute_normals(angle=50)
    return m, dict(sten=STEN)


TOWER_H, TOWER_S, TOWER_COURSES = 260, 70, 4
TOWER_BAGS = [(TOWER_S - 2, 0, 2 * TOWER_S + 4, 90), (0, TOWER_S - 2, 2 * TOWER_S - 30, 0), (0, -(TOWER_S - 2), 2 * TOWER_S - 30, 0),
              (-(TOWER_S - 2), 51, 44, 90), (-(TOWER_S - 2), -51, 44, 90)]


def tower_hulls(bag_h=24.0):
    """platform slab (a player stands on z 266 under the roof at 350: 84 u headroom), the parapet rows, the roof sheet, the four legs"""
    H, s_ = TOWER_H, TOWER_S
    hl = [MG.pts_box(-s_ - 10, -s_ - 10, H, s_ + 10, s_ + 10, H + 6), MG.pts_box(-s_ - 16, -s_ - 16, H + 90, s_ + 16, s_ + 16, H + 93)]
    for (cx, cy, ln, yaw) in TOWER_BAGS:
        hx, hy = (11.0, ln / 2) if yaw == 90 else (ln / 2, 11.0)
        hl.append(MG.pts_box(cx - hx, cy - hy, H + 6, cx + hx, cy + hy, H + 6 + bag_h))
    for (sx, sy) in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        x0, x1 = sorted((sx * (s_ - 6), sx * (s_ * 1.25 + 6))); y0, y1 = sorted((sy * (s_ - 6), sy * (s_ * 1.25 + 6)))
        hl.append(MG.pts_box(x0, y0, 0, x1, y1, H))
    return hl


def guard_tower(lod=0, seed=67):
    """timber watch tower: four legs, cross braces, a sandbagged platform with a PSP roof, ladder on -x (toolsinvisibleladder in the map)"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    H = 260; s_ = 70
    for (sx, sy) in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        m.add(MG.cyl((sx * s_ * 1.25, sy * s_ * 1.25, 0), (sx * s_, sy * s_, H), 5.0, 'wood_dark', p, sides=8))
    for z in (80, 160):
        for sy in (-1, 1):
            m.add(MG.cyl((-s_ * (1.25 - z / H * 0.25), sy * s_ * (1.25 - z / H * 0.25), z), (s_ * (1.25 - z / H * 0.25), sy * s_ * (1.25 - z / H * 0.25), z), 2.6, 'wood_dark', p, sides=6))
            m.add(MG.cyl((-s_ * 1.22, sy * s_ * 1.22, z - 70), (s_ * 1.05, sy * s_ * 1.05, z + 60), 2.0, 'wood_dark', p, sides=6))
        for sx in (-1, 1):
            m.add(MG.cyl((sx * s_ * (1.25 - z / H * 0.25), -s_ * (1.25 - z / H * 0.25), z), (sx * s_ * (1.25 - z / H * 0.25), s_ * (1.25 - z / H * 0.25), z), 2.6, 'wood_dark', p, sides=6))
    m.add(MG.box(-s_ - 10, -s_ - 10, H, s_ + 10, s_ + 10, H + 6, 'wood', p))                 # platform
    # sandbag parapet ON the platform edge, each row along its side (12 Nov: the rows used to stick out radially); the ladder side (-x)
    # is two short rows with a 48-u gap to step through. TOWER_BAGS lists (row centre x, y, length, yaw) for the hulls in specs().
    for k, (cx, cy, ln, yaw) in enumerate(TOWER_BAGS):
        sb, hh = sandbag_row(ln, TOWER_COURSES, lod, seed + k, yaw=yaw)
        lo_, hi_ = sb.V.min(0), sb.V.max(0)
        sb.transform(None, (cx - (lo_[0] + hi_[0]) / 2, cy - (lo_[1] + hi_[1]) / 2, H + 6 - lo_[2])); m.add(sb)
    for (sx, sy) in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        m.add(MG.cyl((sx * s_, sy * s_, H + 6), (sx * s_, sy * s_, H + 90), 3.0, 'wood_dark', p, sides=6))
    m.add(MG.box(-s_ - 16, -s_ - 16, H + 90, s_ + 16, s_ + 16, H + 93, 'psp', p))
    # ladder
    for s in (-1, 1): m.add(MG.cyl((-s_ * 1.25 - 8, s * 12, 0), (-s_ - 8, s * 12, H + 20), 2.0, 'wood', p, sides=6))
    for z in np.arange(20, H + 10, 24):
        xx = -s_ * 1.25 - 8 + (s_ * 0.25) * z / H
        m.add(MG.cyl((xx, -12, z), (xx, 12, z), 1.4, 'wood', p, sides=6))
    m.recompute_normals(angle=50)
    return m


def fuel_bladder(lod=0, seed=68):
    """500-gal collapsible fuel bladder in a sandbag berm, with a hand pump and hose"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    b = geo.rbox(150, 110, 34, r=14, seg=3, mat='rubber', part=p, div=(4, 3, 1), center=(0, 0, 17))
    n = fbm(b.V[:, 0] * 0.05, b.V[:, 1] * 0.05, 0.0, 3, seed=seed)
    b.V[:, 2] *= 1 - 0.18 * ((b.V[:, 0] / 75) ** 2 + (b.V[:, 1] / 55) ** 2).clip(0, 1) + 0.06 * n
    b.recompute_normals()
    m.add(b)
    for k, (yaw, pos) in enumerate(((0, (0, -72, 0)), (0, (0, 72, 0)), (90, (-92, 0, 0)), (90, (92, 0, 0)))):
        sb, hh = sandbag_row(170 if k < 2 else 120, 2, lod, seed + k, yaw=yaw); sb.transform(None, pos); m.add(sb)
    m.add(MG.cyl((70, 0, 14), (100, 0, 30), 2.0, 'gunsteel', p, sides=8))
    m.add(MG.box(96, -6, 26, 108, 6, 46, 'gunsteel', p, r=1.0))
    m.add(geo.tube([(108, 0, 40), (130, 8, 30), (150, 20, 4), (170, 30, 3)], 2.0, sides=8, mat='rubber', part=p))
    m.recompute_normals(angle=50)
    return m


def drum(lod=0, seed=69, mat='od', lying=False):
    """55-gallon drum, 34 tall, 23 wide"""
    p = geo.frame(seed=seed)
    sides = 16 if lod == 0 else 10
    prof = [(0, 0), (11.0, 0), (11.6, 1.5), (11.6, 10), (12.2, 11), (11.6, 12), (11.6, 22), (12.2, 23), (11.6, 24), (11.6, 32.5), (11.0, 34), (0, 34)]
    m = geo.lathe(prof, sides=sides, mat=mat, part=p)
    m.add(geo.disk((4, 4, 34.1), [(4 + 2 * np.cos(a), 4 + 2 * np.sin(a), 34.1) for a in np.linspace(0, 2 * np.pi, 8, endpoint=False)], (0, 0, 1), 'gunsteel', p))
    if lying:
        m.transform(geo.rot('y', 90), (0, 0, 11.6))
    m.recompute_normals(angle=40)
    return m


def drum_stack(lod=0, seed=70):
    m = geo.Mesh(); rng = np.random.RandomState(seed)
    for k, (x, y) in enumerate(((0, 0), (25, 2), (12, 22), (-13, 21), (2, 44))):
        d = drum(lod, seed + k, mat=('od', 'rust', 'od', 'khaki', 'rust')[k])
        d.transform(geo.rot('z', rng.uniform(0, 360)), (x, y, 0))
        m.add(d)
    d = drum(lod, seed + 9, mat='rust', lying=True); d.transform(geo.rot('z', 15), (40, 36, 0)); m.add(d)
    return m


def water_trailer(lod=0, seed=71):
    """400-gal water trailer ("water buffalo") on two wheels with a tow bar to +x"""
    p = geo.frame(seed=seed, panel_u=40.0, panel_v=30.0)
    m = geo.Mesh()
    sides = 18 if lod == 0 else 10
    tank = geo.tube([(-60, 0, 54), (60, 0, 54)], 32, sides=sides, mat='od', part=p)
    m.add(tank)
    m.add(MG.box(-70, -16, 18, 70, 16, 26, 'od', p, r=1.0))
    m.add(MG.cyl((70, 0, 22), (124, 0, 18), 2.4, 'od', p, sides=8))
    m.add(MG.box(118, -5, 10, 130, 5, 22, 'gunsteel', p))
    m.add(MG.cyl((-10, -48, 18), (-10, 48, 18), 2.4, 'gunsteel', p, sides=8))
    for s in (-1, 1):
        m.add(geo.tube([(-10, s * 40, 18), (-10, s * 50, 18)], 18, sides=sides, mat='rubber', part=p))
        m.add(geo.tube([(-10, s * 39, 18), (-10, s * 51, 18)], 9, sides=sides, mat='od', part=p))
        m.add(MG.cyl((30, s * 30, 36), (30, s * 30, 22), 1.4, 'gunsteel', p, sides=6))      # taps
    m.add(MG.cyl((0, 0, 86), (0, 0, 92), 8, 'od', p, sides=12))
    m.add(MG.cyl((110, 0, 0), (110, 0, 16), 1.6, 'gunsteel', p, sides=6))              # jack leg
    WB = MG.text_img(['POTABLE WATER'], 256, 48, color=(0.9, 0.9, 0.86), fonts=MG.STENCIL, size=30)
    m.add(geo.decal('wb', (-40, -32.2, 48), (1, 0, 0), (0, 0, 1), (80, 14), lift=0.8))     # overhaul 6 final fix (decal cards 0.8 u off)
    m.recompute_normals(angle=50)
    return m, dict(wb=WB)


def latrine(lod=0, seed=72):
    """two-hole field latrine: plywood box with a screen of canvas on poles, a half-drum beside it"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    m.add(MG.box(-30, -22, 0, 30, 22, 34, 'wood', p, r=0.6))
    for xx in (-14, 14):
        m.add(geo.disk((xx, 0, 34.1), [(xx + 7 * np.cos(a), 0 + 5 * np.sin(a), 34.1) for a in np.linspace(0, 2 * np.pi, 12, endpoint=False)], (0, 0, 1), 'interior', p))
    for (x, y) in ((-44, -40), (44, -40), (-44, 40), (44, 40)):
        m.add(MG.cyl((x, y, 0), (x, y, 90), 1.6, 'wood', p, sides=6))
    for s in (-1, 1):
        m.add(MG.plate((-44, s * 40, 20), (88, 0, 0), (0, 0, 66), 'canvas', p, thick=0.8))
    m.add(MG.plate((-44, -40, 20), (0, 80, 0), (0, 0, 66), 'canvas', p, thick=0.8))
    hd = drum(lod, seed + 1, mat='rust'); hd.V[:, 2] *= 0.5; hd.transform(None, (60, 0, 0)); m.add(hd)
    m.recompute_normals(angle=50)
    return m


def antenna_mast(lod=0, seed=73):
    """RC-292 ground-plane antenna on a sectional mast with guys"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    H = 420
    m.add(MG.cyl((0, 0, 0), (0, 0, H), 1.8, 'gunsteel', p, sides=6))
    for k in range(3):
        a = np.radians(120 * k + 30)
        m.add(MG.cyl((0, 0, H), (60 * np.cos(a), 60 * np.sin(a), H - 30), 0.6, 'gunsteel', p, sides=5))
        m.add(MG.cyl((0, 0, H * 0.6), (150 * np.cos(a), 150 * np.sin(a), 0), 0.4, 'rope', p, sides=4))
        m.add(MG.cyl((150 * np.cos(a), 150 * np.sin(a), -2), (150 * np.cos(a), 150 * np.sin(a), 10), 1.4, 'gunsteel', p, sides=6))
    m.add(MG.cyl((0, 0, H), (0, 0, H + 70), 0.5, 'gunsteel', p, sides=5))
    m.add(MG.box(-4, -4, 0, 4, 4, 6, 'gunsteel', p))
    return m


def ammo_can(lod=0, seed=74):
    p = geo.frame(seed=seed)
    m = MG.box(-7.5, -3.5, 0, 7.5, 3.5, 10, 'od', p, r=0.5)
    m.add(MG.box(-7, -3.8, 9.5, 7, 3.8, 10.5, 'od', p, r=0.3))
    m.add(MG.cyl((-3, 0, 10.5), (3, 0, 10.5), 0.5, 'gunsteel', p, sides=6))
    return m


def ammo_crate(lod=0, seed=75, mat='od'):
    """wooden ammo crate with rope handles and stencils (small arms)"""
    p = geo.frame(seed=seed, tone=0.5)
    m = geo.Mesh()
    L, W, H = 36, 16, 14
    m.add(geo.plank(L, W, H, mat='wood', seed=seed, r=0.6, div=(3, 1, 1), t=(0, 0, H / 2)))
    for s in (-1, 1): m.add(MG.cyl((s * (L / 2 + 0.5), -4, H * 0.6), (s * (L / 2 + 0.5), 4, H * 0.6), 0.8, 'rope', p, sides=6))
    ST = MG.text_img(['840 CTGS 5.56MM', 'BALL M193  LOT LC'], 256, 64, color=(0.1, 0.1, 0.1), fonts=MG.STENCIL, size=20)
    m.add(geo.decal('st', (-14, -W / 2 - 0.2, 3), (1, 0, 0), (0, 0, 1), (28, 8), lift=0.8))     # overhaul 6 final fix: 0.26 u z-fought (49 crates placed)
    return m, dict(st=ST)


def radio_prc25(lod=0, seed=76):
    p = geo.frame(seed=seed)
    m = MG.box(-5, -4, 0, 5, 4, 11, 'od', p, r=0.6)
    m.add(MG.cyl((-3, 0, 11), (-3, 0, 11.6), 1.5, 'gunsteel', p, sides=8))
    m.add(MG.cyl((3, 0, 11), (3, 0, 46), 0.3, 'gunsteel', p, sides=4))
    m.add(MG.box(-5, -3, 2, 5, 3, 8, 'canvas', p, r=0.3).transform(None, (0, 0, 0)))
    return m


def jerry_can(lod=0, seed=77):
    p = geo.frame(seed=seed)
    m = MG.box(-7, -3.4, 0, 7, 3.4, 17, 'od', p, r=1.0, seg=2)
    m.add(MG.cyl((-3, 0, 17), (3, 0, 17), 0.8, 'od', p, sides=6))
    m.add(MG.cyl((5, 0, 17), (5, 0, 19), 1.4, 'gunsteel', p, sides=8))
    return m


def rucksack(lod=0, seed=78):
    p = geo.frame(seed=seed)
    b = geo.rbox(14, 10, 18, r=3.5, seg=2, mat='canvas', part=p, div=(1, 1, 1), center=(0, 0, 9))
    b.add(geo.rbox(9, 5, 8, r=2, seg=1, mat='canvas', part=p, center=(0, -6, 7)))
    b.transform(geo.rot('y', -20) @ geo.rot('z', 15))
    b.V[:, 2] -= b.V[:, 2].min()
    return b


def arms_rack(lod=0, seed=79, side='ct'):
    """the kit station: an M16 / AK rifle rack (wooden frame, 6 slots, 4 rifles as simple shapes), ammo cans and a LAW / RPG crate"""
    p = geo.frame(seed=seed, tone=0.5)
    m = geo.Mesh()
    for s in (-1, 1):
        m.add(geo.plank(60, 4, 4, mat='wood', seed=seed + s, t=(0, s * 12, 2)))
        m.add(geo.plank(60, 4, 4, mat='wood', seed=seed + 3 + s, t=(0, s * 12, 44)))
    for xx in (-28, 28):
        m.add(geo.plank(44, 4, 4, mat='wood', seed=seed + 5 + xx, R=geo.rot('y', 90), t=(xx, -12, 24)))
        m.add(geo.plank(44, 4, 4, mat='wood', seed=seed + 7 + xx, R=geo.rot('y', 90), t=(xx, 12, 24)))
        m.add(geo.plank(24, 4, 4, mat='wood', seed=seed + 9 + xx, R=geo.rot('z', 90), t=(xx, 0, 46)))
    for k in range(4):   # rifles leaning in the rack
        xx = -18 + k * 12
        m.add(MG.cyl((xx, -2, 2), (xx + 1, -4, 40), 1.1, 'gunsteel', p, sides=6))
        m.add(MG.box(xx - 1.5, -4.5, 12, xx + 1.5, -1.5, 26, 'gunsteel' if side == 'ct' else 'wood', p, r=0.4))
        m.add(MG.box(xx - 1.2, -4, 4, xx + 1.2, 0, 11, 'gunsteel' if side == 'ct' else 'wood', p, r=0.4))
    for k in range(3):
        m.add(ammo_can(lod, seed + 20 + k).transform(geo.rot('z', 10 * k), (-20 + k * 16, 24, 0)))
    cr, imgs = ammo_crate(lod, seed + 30)
    cr.transform(geo.rot('z', 5), (14, 28, 0)); m.add(cr)
    if side == 'ct':
        for k in range(3):   # LAW tubes
            m.add(MG.cyl((-24 + k * 6, 30, 3 + k * 0), (-24 + k * 6, 56, 3), 2.6, 'od', p, sides=8))
    else:
        for k in range(2):   # RPG rounds in a rack
            m.add(MG.cyl((-24 + k * 8, 30, 4), (-24 + k * 8, 60, 4), 1.4, 'soviet', p, sides=8))
            m.add(MG.cyl((-24 + k * 8, 56, 4), (-24 + k * 8, 64, 4), 3.4, 'soviet', p, sides=10, r1=1.0))
    SIGN = MG.text_img(['ARMS' if side == 'ct' else 'VU KHI', 'E: RIFLE  MG  AT'], 256, 72, color=(0.92, 0.9, 0.85), fonts=MG.STENCIL, size=26)
    # sign board nailed to the front top rail (was a horizontal slab floating above the frame)
    m.add(geo.plank(40, 14, 2, mat='wood', seed=seed + 40, R=geo.rot('x', 90), t=(0, -15, 53)))
    m.add(geo.decal('sign', (-19, -16.1, 46.5), (1, 0, 0), (0, 0, 1), (38, 13), lift=0.8))     # overhaul 6 final fix (decal cards 0.8 u off)
    m.recompute_normals(angle=50)
    return m, dict(imgs, sign=SIGN)      # child decal images (the ammo crate's stencil) merged in


def sign_post(lines, w=64, h=24, lod=0, seed=80, color=(0.92, 0.9, 0.85), bg='od', height=70, fonts=MG.STENCIL):
    p = geo.frame(seed=seed, tone=0.5)
    m = geo.Mesh()
    m.add(MG.cyl((0, 0, 0), (0, 0, height), 2.0, 'wood', p, sides=6))
    m.add(MG.box(-w / 2, -1.5, height - h, w / 2, 1.5, height, bg, p, r=0.4))
    img = MG.text_img(lines, 512, int(512 * h / w), color=color, fonts=fonts)
    m.add(geo.decal('txt', (-w / 2 + 1, -1.7, height - h + 1), (1, 0, 0), (0, 0, 1), (w - 2, h - 2), lift=0.8))     # overhaul 6 final fix: 0.26 u z-fought (mines / claymore / lz / fsb signs)
    # (final fix) a 1-u frame round the board's face, 1.5 u proud: the lifted card left a 1-u gap over the board's top edge, and from
    # above and behind the sign the card's back showed through it (check_world 11, claymore signs, once the check read our models the
    # right way round)
    for (x0, z0, x1, z1) in ((-w / 2, height - 1, w / 2, height), (-w / 2, height - h, w / 2, height - h + 1),
                             (-w / 2, height - h + 1, -w / 2 + 1, height - 1), (w / 2 - 1, height - h + 1, w / 2, height - 1)):
        m.add(MG.box(x0, -3.0, z0, x1, -1.4, z1, bg, p, r=0.2))
    m.recompute_normals(angle=50)
    return m, dict(txt=img)


def claymore_sign(lod=0, seed=81):
    return sign_post(['FRONT TOWARD ENEMY'], 30, 10, lod, seed, color=(0.9, 0.88, 0.8), bg='od', height=28)


def mines_sign(lod=0, seed=82):
    return sign_post(['DANGER', 'MINES'], 40, 30, lod, seed, color=(0.9, 0.15, 0.1), bg='paint_white', height=60)


def fsb_sign(lod=0, seed=83):
    """the big firebase sign at the gate: two posts and a painted board"""
    p = geo.frame(seed=seed, tone=0.5)
    m = geo.Mesh()
    for s in (-1, 1): m.add(MG.cyl((0, s * 80, 0), (0, s * 80, 130), 4.0, 'wood_dark', p, sides=8))
    m.add(MG.box(-3, -84, 60, 3, 84, 124, 'paint_white', p, r=0.5))
    img = MG.text_img(['FSB MONSOON', 'B BTRY 1/21 ARTY', 'WELCOME TO THE VALLEY'], 1024, 384, color=(0.1, 0.1, 0.1), fonts=MG.STENCIL)
    m.add(geo.decal('txt', (-3.6, 82, 62), (0, -1, 0), (0, 0, 1), (164, 60)))
    m.add(geo.decal('txt', (3.6, -82, 62), (0, 1, 0), (0, 0, 1), (164, 60)))     # overhaul 6 W4.3: 0.66 u off the board (was 0.26: z-fight)
    m.recompute_normals(angle=50)
    return m, dict(txt=img)


def lz_sign(lod=0, seed=84):
    return sign_post(['LZ ROSE', 'NO SMOKING'], 60, 24, lod, seed, color=(0.9, 0.9, 0.86), bg='od', height=66)


def culvert_bunker(lod=0, seed=85):
    """half-culvert sleeping bunker: corrugated steel arch covered in sandbags, open ends to +-x"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    L = 180; R = 56
    arch = geo.Mesh()
    th = np.linspace(0, np.pi, 14)
    P = np.zeros((2, len(th), 3))
    for i, x in enumerate((-L / 2, L / 2)):
        P[i, :, 0] = x; P[i, :, 1] = R * np.cos(th); P[i, :, 2] = R * np.sin(th)
    s = geo.surface(P, 'galv', p); m.add(s)
    m.add(MG.box(-L / 2, -R, 0, L / 2, R, 2, 'wood', p))
    for k in range(int(L / 64)):
        for yy in (-R - 8, -R + 20, 0, R - 20, R + 8):
            zz = max(2.0, float(np.sqrt(max(R * R - yy * yy, 0))) + 2)
            sb, hh = sandbag_row(64, 1, lod, seed + k * 5 + int(yy), yaw=90); sb.transform(None, (-L / 2 + 32 + k * 64, yy, zz)); m.add(sb)
    for sx in (-1, 1):
        sb, hh = sandbag_row(2 * R + 40, 2, lod, seed + 50 + sx, yaw=90); sb.transform(None, (sx * (L / 2 + 30), 0, 0)); m.add(sb)
    m.recompute_normals(angle=50)
    return m


def _sh():
    return {'od': M.od_paint, 'soviet': M.soviet_paint, 'khaki': M.khaki_paint, 'gunsteel': M.gun_steel, 'rubber': M.rubber, 'rust': M.rust,
            'wood': M.wood, 'wood_dark': M.wood_dark, 'earth': M.earth, 'psp': M.psp, 'interior': M.interior, 'canvas': lambda c: S.canvas(c),
            'canvas_or': lambda c: S.canvas(c, base=S._c(0.85, 0.40, 0.10), mud_top=0.0, stains=0.3), 'tent': M.tarp, 'rope': M.rope,
            'brass': M.brass, 'galv': S.galvanised, 'paint_white': lambda c: S.painted_steel(c, S._c(0.8, 0.8, 0.76), chip=0.15), 'burlap': S.burlap,
            'seat': M.seat_canvas,
            # PT9 (helipad_t / windsock_t)
            'lime': _lime, 'stone': _field_stone, 'bamboo': M.bamboo,
            'canvas_red': lambda c: S.canvas(c, base=S._c(0.56, 0.17, 0.12), mud_top=0.5, stains=0.5),
            'canvas_wh': lambda c: S.canvas(c, base=S._c(0.80, 0.78, 0.70), mud_top=0.5, stains=0.6)}     # mud_top 0 divides by zero in mud_layer


# chart material -> tiling material for the big firebase surfaces (playtest 1, finding 16): timbers on CS2's de_train boards
# (box projected, 40 u per tile), sandbags on the exported CS2 cloth (hessian), the GP tent on olive-drab
# canvas. Painted steel, PSP, rubber and the small parts stay on the baked atlas (sized by texel density).
BSTOCK = {'wood_dark': 'boards_dark_box', 'wood': ['boards_warm_box', 'boards_dark_box'], 'burlap': ['hessian', 'hessian', 'hessian_b', 'hessian_c'],
          'tent': 'canvas_od'}      # earth stays baked: de_ancient mud read grey against the valley's red-brown soil
BSTOCK_PROPS = {'bunker_large', 'bunker_small', 'fdc_bunker', 'guard_tower', 'culvert_bunker', 'checkpoint', 'gp_tent', 'fuel_bladder', 'latrine'}


def _two(fn, size=1024, hulls=None, ground=0.0, thr=30.0, surface='default', metal=False, cut=False, stock=None, **kw):
    a = fn(lod=0, **kw); b = fn(lod=1, **kw)
    imgs = {}
    if isinstance(a, tuple): a, imgs = a; b = b[0]
    lo, hi = a.bounds()
    spec = dict(lods=[a, b], lod_thresholds=[0.0, thr], size=size, decal_size=512, ground=ground, surface=surface, metal=metal, shaders=_sh(),
                decal_imgs=imgs, stock=stock or {}, hulls=hulls or [MG.pts_box(lo[0], lo[1], lo[2], hi[0], hi[1], hi[2])])
    return spec


def _specs():
    return {
        'bunker_large': lambda: _two(bunker, 2048, hulls=bunker_hulls('large', 61), kind='large', gun=True, stock=BSTOCK),
        'bunker_small': lambda: _two(bunker, 2048, hulls=bunker_hulls('small', 62), kind='small', gun=False, seed=62, stock=BSTOCK),
        'fdc_bunker': lambda: _two(fdc_bunker, 2048, hulls=[MG.pts_box(-120, -52, 0, 44, 52, 92), MG.pts_box(40, -66, 0, 176, -50, 96), MG.pts_box(40, 50, 0, 176, 66, 96), MG.pts_box(36, -68, 88, 176, 68, 96)], metal=True, stock=BSTOCK),
        'psp_pad': lambda: _two(psp_pad, 2048, thr=25.0, hulls=[MG.pts_box(-300, -300, 0, 300, 300, 1.6)], metal=True, stock={'psp': 'mv_psp'}),
        'windsock': lambda: _two(windsock, 512, metal=True, hulls=[MG.pts_box(-3, -3, 0, 3, 3, 130)]),
        'gp_tent': lambda: _two(gp_tent, 2048, hulls=gp_tent_hulls(), stock=BSTOCK),
        'conex': lambda: _two(conex, 1024, metal=True),
        'guard_tower': lambda: _two(guard_tower, 2048, hulls=tower_hulls(), stock=BSTOCK),
        'fuel_bladder': lambda: _two(fuel_bladder, 1024, hulls=[MG.pts_box(-75, -55, 0, 75, 55, 34), MG.pts_box(-100, -84, 0, 100, 84, 12)], stock=BSTOCK),
        'drum_od': lambda: _two(drum, 512, metal=True, mat='od'),
        'drum_rust': lambda: _two(drum, 512, metal=True, mat='rust', seed=70),
        'drum_stack': lambda: _two(drum_stack, 1024, metal=True, hulls=[MG.pts_box(-26, -12, 0, 38, 56, 34), MG.pts_box(28, 24, 0, 74, 48, 24)]),
        'water_trailer': lambda: _two(water_trailer, 1024, metal=True, hulls=[MG.pts_box(-70, -34, 18, 70, 34, 90), MG.pts_box(-30, -52, 0, 10, 52, 36), MG.pts_box(70, -6, 10, 130, 6, 26)]),
        'latrine': lambda: _two(latrine, 1024, hulls=[MG.pts_box(-30, -22, 0, 30, 22, 34), MG.pts_box(-46, -42, 0, 46, -38, 90), MG.pts_box(-46, 38, 0, 46, 42, 90), MG.pts_box(-46, -42, 0, -42, 42, 90)], stock=BSTOCK),
        'antenna_mast': lambda: _two(antenna_mast, 512, metal=True, hulls=[MG.pts_box(-3, -3, 0, 3, 3, 420)]),
        'ammo_can': lambda: _two(ammo_can, 256, metal=True),
        'ammo_crate': lambda: _two(ammo_crate, 512),
        'radio_prc25': lambda: _two(radio_prc25, 256, metal=True, hulls=[MG.pts_box(-5, -4, 0, 5, 4, 12)]),
        'jerry_can': lambda: _two(jerry_can, 256, metal=True),
        'rucksack': lambda: _two(rucksack, 256),
        'arms_rack_ct': lambda: _two(arms_rack, 1024, hulls=[MG.pts_box(-32, -14, 0, 32, 14, 48), MG.pts_box(-30, 20, 0, 30, 60, 14)], side='ct'),
        'arms_rack_t': lambda: _two(arms_rack, 1024, hulls=[MG.pts_box(-32, -14, 0, 32, 14, 48), MG.pts_box(-30, 20, 0, 30, 64, 14)], side='t', seed=80),
        'claymore_sign': lambda: _two(claymore_sign, 256, hulls=[MG.pts_box(-2, -2, 0, 2, 2, 28)]),
        'mines_sign': lambda: _two(mines_sign, 256, hulls=[MG.pts_box(-2, -2, 0, 2, 2, 60)]),
        'fsb_sign': lambda: _two(fsb_sign, 1024, hulls=[MG.pts_box(-4, -84, 0, 4, 84, 130)]),
        'lz_sign': lambda: _two(lz_sign, 512, hulls=[MG.pts_box(-2, -2, 0, 2, 2, 66)]),
        'culvert_bunker': lambda: _two(culvert_bunker, 2048, hulls=culvert_hulls(), stock=BSTOCK),
        'cot': lambda: _two(cot, 256),
        # PT9 issue 5: the T pad marking (flat, placed non-solid: the hull is a 1-u plate under the stones' tops) and its wind sock
        'helipad_t': lambda: (lambda q: dict(q, decal_size=2048, lods=q['lods'] + [helipad_t(2)[0]], lod_thresholds=[0.0, 80.0, 400.0]))(_two(helipad_t, 1024, hulls=[MG.pts_box(-215, -215, -2, 215, 215, 1.0)])),     # the H at ~7 px/u (one decal, two pads)
        'windsock_t': lambda: _two(windsock_t, 512, hulls=[MG.pts_box(-3.5, -3.5, 0, 3.5, 8.0, 154)], stock={'bamboo': 'mv_bamboo'}),
    }


# collision track (16 Dec 2026, overhaul 2 point 8): these props get physics hulls fitted to their drawn LOD0 by tools/hull_fit.py
# (convex pieces with open doorways, insides and gaps; no invisible walls; nothing walk-through) instead of the hand-placed boxes above ({'max': n}: a bigger hull budget for the walk-in buildings)
FIT_HULLS = {'culvert_bunker': {'max': 96}, 'arms_rack_ct': 'fit', 'arms_rack_t': 'fit', 'bunker_large': {'max': 128}, 'bunker_small': {'max': 128}, 'claymore_sign': 'fit', 'cot': 'fit', 'fdc_bunker': {'max': 96}, 'fsb_sign': 'fit', 'fuel_bladder': 'fit', 'gp_tent': {'max': 96}, 'guard_tower': {'max': 96}, 'latrine': 'fit', 'lz_sign': 'fit', 'mines_sign': 'fit', 'psp_pad': 'fit', 'radio_prc25': 'fit', 'water_trailer': 'fit'}


def specs():
    """the props of this file. MV_TV_BASE=0 is the one switch back to the old models; otherwise the rebuilt ones of p_base_tv.py (22 Dec 2026)
    take their place under the same names, with the old models' hulls (fitted to the OLD mesh, so nothing a player walks into moves)"""
    import os, hull_fit
    sp = hull_fit.fitted(_specs(), FIT_HULLS)
    if os.environ.get('MV_TV_BASE', '1') != '0':
        import p_base_tv
        sp.update(p_base_tv.specs(sp))
    if os.environ.get('MV_GUNS2', '1') != '0':      # 22 Dec 2026 rebuild (p_arty2.py); MV_GUNS2=0 = the crate of the lines above. After p_base_tv: both rebuilt it, this one was tested on the map
        import p_arty2
        sp['ammo_crate'] = p_arty2.specs()['ammo_crate']
    return sp
