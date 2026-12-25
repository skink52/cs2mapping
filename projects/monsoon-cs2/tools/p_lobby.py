"""mg_monsoon briefing room props (round 7 job F, plan PLAN_R7 item 6, 22 Dec 2026): what makes the two rooms two places.

  CT  a sandbagged firebase bunker: bag walls over the timber lining, PSP and joists overhead (mv_lobby_art.py), caged lamps on a
      cable run, the situation map, a commo desk with a chalked status board, helmets and flak vests on pegs, stacked ammo, a plank
      blast door.
  T   a dug earth room: a log and bamboo frame, matting, storm lanterns, a hand-coloured map on cloth, a signals table, a hammock,
      pith helmets and rice rolls on a pole, crates and rice sacks, the tunnel mouth.

Every model is one merged piece for one place (few scene objects, no fades, LOD0 only: nothing is ever more than 900 u from an eye that
can see it), has NO hull and is placed non-solid by make_map.lobby(), so the rooms walk as they did.
Conventions: WALL models have local +x along the wall, y = 0 on the wall's plane, +y into the room, z 0 on the floor (seen from the room
+x is on the LEFT). ROOM models (lobby_ct_bags_n, *_overhead, lobby_t_frame) have their origin on the floor in the room's middle, +y
north (the banner), so their numbers are room coordinates minus (0, RD / 2). Sizes that must match the room come from mv_lobby.
The map pictures are the project's own operations map (render_board.py's board.png, or a fresh render when it is not there) with
grease-pencil or brush arrows. AI-generated (Claude) for skink52. Built and rendered offline only: not compiled, not seen in game.
"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import geo, stock
import mv_geo as MG
import mv_shaders as M
import mv_tiles  # noqa: F401  (registers mv_bamboo, mv_psp)
import shaders as S
import p_perim as PP
import p_base as PB
import p_village as PV
import p_sandbag_mv as SB
import mv_lobby as LB
from noise import fbm

HX, RD, HY, H = LB.LW / 2, LB.RD, LB.RD / 2, LB.LH
T0 = LB.WAINSCOT_T                    # panelling depth
Z_RAIL = LB.WAINSCOT_H + LB.RAIL[0]   # top of the cap rail: the bags stand on it
POSTS_Y = LB.R7_WALL_POSTS            # wall posts on the long side walls (room y)
UPF = geo.rot('z', 90) @ geo.rot('y', -90)      # a board standing: its length up, its width along x, its face to +-y
FLAT_X = geo.rot('x', 90)                       # a board lying along x with its face to +-y


def _r(seed): return np.random.RandomState(int(abs(seed)) % (2 ** 31))


# ---------------------------------------------------------------- small parts
def cable(pts, r=0.55, mat='rubber', seed=0, sides=4):
    return geo.tube(pts, r, sides=sides, mat=mat, part=geo.frame(seed=seed), caps=False)


def sag(a, b, d, n=10):
    """points of a line hanging d u at its middle"""
    t = np.linspace(0, 1, n + 1)[:, None]
    P = np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t
    P[:, 2] -= 4 * d * (t * (1 - t))[:, 0]
    return P


def pole(a, b, r, seed, sides=7, mat='bamboo', n=3, wob=0.5):
    """a bamboo pole with closed ends, a little crooked"""
    a, b = np.asarray(a, float), np.asarray(b, float); rng = _r(seed); t = np.linspace(0, 1, n + 1)
    P = a + t[:, None] * (b - a); P[1:-1] += rng.uniform(-wob, wob, (n - 1, 3))
    return geo.tube(P, [r * f for f in np.linspace(1.04, 0.94, n + 1)], sides=sides, mat=mat,
                    part=geo.frame(seed=int(abs(seed)), tone=rng.uniform(0.3, 0.9)), caps=True)


def log(a, b, r, seed, wob=1.0):
    return PP._log(a, b, r, int(abs(seed)), 0, sides=8, wob=wob, taper=0.05)


def lash(c, axis, r, seed, turns=3, w=1.1):
    """rope turns round a pole or a crossing, one ribbed sleeve along `axis` with its middle at c"""
    ax = np.asarray(axis, float); n = 2 * turns; z = np.linspace(-turns * w / 2, turns * w / 2, n + 1)
    m = geo.lathe([(r + (0.75 if k % 2 else -0.35), z[k]) for k in range(n + 1)], sides=6, mat='rope', part=geo.frame(seed=int(abs(seed))))
    return m.transform(geo.look_frame(ax) @ geo.rot('y', 90), c)


def slab(L, W, Tk, mat, part):
    """a plain six-sided board (12 triangles) along x, centred: nothing here is seen from closer than a few feet"""
    h = np.array([L, W, Tk]) / 2; m = geo.Mesh()
    for ax in range(3):
        u, v = [(1, 2), (2, 0), (0, 1)][ax]
        for s in (-1, 1):
            P = np.zeros((2, 2, 3)); P[..., ax] = s * h[ax]; P[0, :, u], P[1, :, u] = -h[u], h[u]; P[:, 0, v], P[:, 1, v] = -h[v], h[v]
            m.add(geo.surface(P, mat, part, flip=s < 0))
    m.parts = [part]; m.FP[:] = 0
    return m


def board(c, L, W, Tk, R=None, seed=0, mat='wood'):
    return slab(L, W, Tk, mat, geo.frame(grain=0, seed=int(abs(seed)) % (2 ** 31))).transform(R, c)


def timber(a, b, w, t, seed, mat='timber'):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return board((a + b) / 2, float(np.linalg.norm(b - a)), w, t, geo.look_frame(b - a), seed, mat)


def panel(P00, U, V, mat, part=None):
    """a flat picture: P00 its lower left corner as seen, U to the right, V up; uv 0..1, v from the top; faces U x V"""
    P00, U, V = (np.asarray(q, float) for q in (P00, U, V))
    m = geo.surface(P00 + np.array([[0 * U, V], [U, U + V]]), mat, part or geo.frame())
    m.T[:, 1] = 1 - m.T[:, 1]
    return m


def cloth(P00, U, V, mat, bulge, seed, nu=10, nv=8, back=True):
    """a hanging or stretched cloth: panel() with folds of about `bulge` u along U x V"""
    P00, U, V = (np.asarray(q, float) for q in (P00, U, V)); n = np.cross(U, V); n /= np.linalg.norm(n)
    s, t = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing='ij')
    f = fbm(s * 5.1 + seed, t * 1.7, seed * 0.37, 3, seed=seed % 97)
    P = P00 + s[..., None] * U + t[..., None] * V + (bulge * (0.6 + f))[..., None] * n
    m = geo.surface(P, mat, geo.frame(seed=seed)); m.T[:, 1] = 1 - m.T[:, 1]
    if back:
        b = geo.surface(P - n * 0.4, mat, geo.frame(seed=seed), flip=True); b.T[:, 1] = 1 - b.T[:, 1]; m.add(b)
    return m


def papers(rng, x0, x1, z0, z1, y, n, seed):
    m = geo.Mesh()
    for k in range(n):
        w, h = rng.choice([8.5, 11.0, 14.0]), rng.choice([11.0, 13.0])
        x = rng.uniform(x0, max(x1 - w, x0 + 0.1)); z = rng.uniform(z0, z1 - h); a = rng.uniform(-0.07, 0.07)
        m.add(panel((x + w, y + 0.12 * k, z), (-w * np.cos(a), 0, -w * np.sin(a)), (-h * np.sin(a), 0.5, h * np.cos(a)), 'paper', geo.frame(seed=seed + k)))
    return m


def inside(profile, sides, mat, part):
    """the inner skin of a lathed shell (faces turned to the axis)"""
    i = geo.lathe(profile, sides=sides, mat=mat, part=part); i.F = i.F[:, ::-1]
    return i.recompute_normals(angle=60)


# ---------------------------------------------------------------- CT: bag walls
def half_bag(L, Wd, H, seed, quad):
    """the front half of a filled bag lying along x (p_sandbag_mv.bag's superellipsoid and sheet, 24 triangles): the back is in the wall,
    the ends are open against the next bag; the sheet's bag picture is laid over the front"""
    E, O = np.meshgrid(np.radians([-79.0, -46.0, 0.0, 46.0, 79.0]), np.radians([-106.0, -38.0, 38.0, 106.0]), indexing='ij'); a1, a2, a3 = L / 2, Wd / 2, H / 2
    k = SB._sp(np.cos(E), 0.34); x = a1 * SB._sp(np.sin(E), 0.34); y = a2 * k * SB._sp(np.cos(O), 0.55); z = a3 * k * SB._sp(np.sin(O), 0.55); xn = x / a1
    U = 0.5 + 0.42 * O / np.radians(106.0); V = 0.07 + 0.86 * (0.5 - 0.5 * xn); t = np.clip((xn - 0.62) / 0.38, 0, 1); y *= 1 - 0.5 * t ** 1.4; z *= (1 - 0.55 * t ** 1.4) * (1 - 0.10 * xn ** 4)
    n = fbm(x * 0.21 + seed * 0.37, y * 0.21, z * 0.21, 3, seed=seed % 89); m = geo.surface(np.stack([x, y + 1.1 * n * (y > 0), z + 0.8 * n], -1), 'burlap', geo.frame(seed=seed), flip=True)
    m.T = np.stack([(quad % 2 + U.ravel()) / 2.0, (quad // 2 + V.ravel()) / 2.0], 1)
    return m


def bag_wall(x0, x1, z0, z1, seed, y=5.0):
    """courses of bags against the wall between x0 and x1"""
    rng = _r(seed); m = geo.Mesh(); row = 0; z = z0 + 6.0
    while z < z1 - 4.0:
        x = x0 - (14.5 if row % 2 else 0.0)
        while x < x1 - 3.0:
            L = rng.uniform(26.0, 33.0); a, b = max(x, x0 - 1.0), min(x + L, x1 + 1.0); x += L - 0.4
            if b - a < 7.0: continue
            q = half_bag(b - a + 1.0, 15.0 + rng.uniform(-1, 1), 14.6 + rng.uniform(-0.9, 0.9), int(rng.randint(1 << 20)), int(rng.randint(4)))
            if rng.rand() < 0.5: q.transform(np.diag([-1.0, 1.0, 1.0]))
            m.add(q.transform(geo.rot('y', rng.uniform(-2.2, 2.2)) @ geo.rot('z', rng.uniform(-2.5, 2.5)), ((a + b) / 2, y + rng.uniform(-1.3, 1.2), z + rng.uniform(-0.8, 0.8))))
        z += 11.5; row += 1
    return m


def ct_bags(seed=701):
    """a side wall (832 long) in four bays between the wall posts; the bay at -x stays open for the map board (W) or bare lining (E)"""
    m = geo.Mesh(); e = [-HY] + [y - HY for y in POSTS_Y] + [HY]
    for k, (a, b) in enumerate(zip(e[:-1], e[1:])):
        if k: m.add(bag_wall(a + 7.0, b - (7.0 if b < HY else 10.0), Z_RAIL, H - 6.0, seed + k))
    return m


def ct_bags_n(seed=711):
    """north wall: the two wings beside the banner (ROOM model)"""
    m = geo.Mesh()
    for s in (-1, 1):
        for a, b in ((578.0, 632.0), (648.0, 757.0)):
            w = bag_wall(min(s * a, s * b), max(s * a, s * b), Z_RAIL, H - 17.0, seed + int(a) + s)
            m.add(w.transform(np.diag([1.0, -1.0, 1.0]), (0, HY, 0)))
    return m


# ---------------------------------------------------------------- CT: overhead
def beam_z(): return H - LB.BEAM[1]


def ct_lamp(c, z_from, seed):
    """an enamel shade and a caged bulb hanging on its flex: c = the bulb's centre"""
    x, y, z = c; m = geo.Mesh(); p = geo.frame(seed=seed); at = (x, y, 0)
    m.add(geo.lathe([(1.6, z + 9.5), (2.4, z + 9.0), (2.6, z + 5.5), (10.5, z - 0.5), (10.9, z - 1.2)], sides=12, mat='od', part=p).transform(None, at))
    m.add(inside([(1.8, z + 5.0), (9.9, z - 0.7), (10.8, z - 1.2)], 12, 'enamel', p).transform(None, at))
    m.add(geo.lathe([(0.0, z - 3.0), (1.5, z - 2.4), (2.1, z - 0.8), (1.7, z + 1.4), (1.1, z + 3.0)], sides=10, mat='bulb', part=p).transform(None, at))
    m.add(geo.lathe([(1.4, z + 2.8), (1.4, z + 5.2)], sides=8, mat='gunsteel', part=p).transform(None, at))
    for k in range(4):
        a = k * np.pi / 4; d = np.array([np.cos(a), np.sin(a), 0])
        q = [np.array(c, float) + d * r + (0, 0, h) for r, h in ((-6.5, 1.0), (-4.5, -3.8), (0, -5.4), (4.5, -3.8), (6.5, 1.0))]
        m.add(geo.tube(q, 0.22, sides=4, mat='gunsteel', part=p, caps=False))
    if z_from - z > 11: m.add(cable([(x, y, z + 9.0), (x + 0.4, y, (z + z_from) / 2), (x, y, z_from)], 0.45, seed=seed))
    m.add(MG.box(x - 3, y - 3, z_from - 2.4, x + 3, y + 3, z_from + 0.3, 'gunsteel', p))
    return m


def ct_overhead(seed=721):
    """lamps, the power line looped from beam to beam, knee braces, the field-wire bundle (ROOM model)"""
    m = geo.Mesh(); bz = beam_z(); rng = _r(seed); L_ = LB.R7_LIGHTS['ct']; P = [(x, y - HY) for x, y, _, _ in L_]
    for k, (x, y, z, _) in enumerate(L_): m.add(ct_lamp((x, y - HY, z + LB.R7_LAMP_DZ), bz, seed + k))
    runs = [((P[1][0], P[1][1]), (P[0][0], P[0][1]), 12.0), ((P[0][0], P[0][1]), (P[2][0], P[2][1]), 9.0),
            ((-640.0, -170.0), (0.0, -150.0), 17.0), ((0.0, -150.0), (640.0, -190.0), 13.0)]
    for sx in (-640.0, 640.0): runs += [((sx - 1.5, a), (sx - 1.5, b), 5.0) for a, b in ((-HY + 14, -160.0), (-160.0, 60.0), (60.0, HY - 18))]
    for a, b, d in runs:
        for off, k in ((0.0, 1.0), (3.0, 1.35)):
            alongx = abs(a[0] - b[0]) > abs(a[1] - b[1]); o = (0.0, off) if alongx else (off, 0.0)
            m.add(cable(sag((a[0] + o[0], a[1] + o[1], bz - 1), (b[0] + o[0], b[1] + o[1], bz - 1), d * k, 9), 0.6, seed=seed + 11))
    for sx in (-640.0, 0.0, 640.0):
        for y in (-160.0, 60.0, P[0][1]): m.add(MG.box(sx - 3, y - 1, bz - 3.0, sx + 4.5, y + 1, bz + 0.4, 'gunsteel', geo.frame(seed=seed + 20)))
    # knee braces: under the beams at the south (and outer north) posts, under the joists at the wall posts
    for k, bx in enumerate(LB.BEAM_X):
        m.add(timber((bx, -HY + 24, 262), (bx, -HY + 84, bz + 1), 8, 8, seed + 30 + k))
        if abs(bx) > 600: m.add(timber((bx, HY - 24, 262), (bx, HY - 84, bz + 1), 8, 8, seed + 40 + k))
    for k, y in enumerate(POSTS_Y):
        for s in (-1, 1): m.add(timber((s * (HX - 12), y - HY, 276), (s * (HX - 72), y - HY, H - LB.R7_JOIST[1] + 1), 8, 8, seed + 50 + k * 2 + s))
    for k in range(2):
        for a, b in ((-HY + 20, -208), (-208, 0), (0, 208), (208, HY - 20)):
            m.add(cable(sag((-HX + 20 + k * 1.8, a, H - 22), (-HX + 20 + k * 1.8, b, H - 22), rng.uniform(4, 9), 6), 0.4, seed=seed + 70 + k))
    return m


# ---------------------------------------------------------------- CT: door, map, commo, pegs, stores
def ct_door(seed=731):
    """the blast door (shut): planks on two battens and a brace in a 12 x 14 frame, strap hinges, a bar, a duckboard (WALL model)"""
    m = geo.Mesh(); p = geo.frame(seed=seed); W2, HT = 34.0, 100.0; n = 7
    for s in (-1, 1): m.add(board((s * (W2 + 6), 11.0, HT / 2), HT, 12, 14, UPF, seed + s, 'timber'))
    m.add(board((0, 12.0, HT + 5.5), 2 * W2 + 34, 14, 14, FLAT_X, seed + 3, 'timber'))
    for k in range(n): m.add(board((-W2 + (k + 0.5) * 2 * W2 / n, 8.6 + 0.25 * (k % 3), HT / 2), HT - 1.5, 2 * W2 / n - 0.3, 2.2, UPF, seed + 10 + k))
    for z in (16.0, 84.0): m.add(board((0, 11.0, z), 2 * W2 - 6, 9, 2, FLAT_X, seed + 20 + int(z)))
    m.add(board((0, 11.1, 50), 86, 8, 2, geo.rot('y', -45) @ FLAT_X, seed + 25))
    for z in (16.0, 84.0):
        m.add(MG.box(-W2 - 4, 12.0, z - 1.6, W2 - 22, 12.7, z + 1.6, 'gunsteel', p)); m.add(MG.cyl((-W2 - 1, 12.6, z - 4), (-W2 - 1, 12.6, z + 4), 1.4, 'gunsteel', p, sides=8))
        for x in (-24, -10, 4): m.add(MG.cyl((x, 12.4, z), (x, 13.4, z), 0.9, 'gunsteel', p, sides=6))
    m.add(MG.box(W2 - 14, 12.2, 48, W2 + 12, 14.6, 53, 'timber', geo.frame(seed=seed + 4, grain=0)))
    m.add(MG.box(W2 - 9, 11.6, 45.5, W2 - 6, 15.6, 55, 'gunsteel', p)); m.add(MG.box(W2 + 4, 17.2, 45.5, W2 + 7, 18.6, 55, 'gunsteel', p))
    m.add(geo.decal('sign', (24, 19.1, HT + 1.4), (-1, 0, 0), (0, 0, 1), (48, 9.4), lift=0.3))
    for y in np.arange(22, 68, 6.3): m.add(board((0, y, 3.0), 62, 5.0, 1.5, None, seed + 40 + int(y)))
    for x in (-24, 24): m.add(board((x, 42, 1.2), 50, 3.5, 2.4, geo.rot('z', 90), seed + 60 + x))
    return m, dict(sign=MG.text_img(['MUD OFF BOOTS  -  CLEAR WEAPONS'], 512, 100, color=(0.88, 0.84, 0.72), size=62))


def ct_board(seed=741):
    """the situation map: a planked board with the operations map under acetate, a strip of papers beside it (WALL model)"""
    m = geo.Mesh(); W, Z0, Z1 = 172.0, 126.0, 256.0; p = geo.frame(seed=seed); y = 15.0        # clear of the cap rail
    for k in range(9): m.add(board((0, y + 1.3, Z0 + 7.2 + k * 14.45), W, 14.2, 2.6, FLAT_X, seed + k))
    for z in (Z0 - 2, Z1 + 2): m.add(board((0, y + 2.5, z), W + 8, 7, 5, FLAT_X, seed + 20 + int(z), 'timber'))
    for s in (-1, 1): m.add(board((s * (W / 2 + 1), y + 2.4, (Z0 + Z1) / 2), Z1 - Z0 - 1, 7, 5, UPF, seed + 30 + s, 'timber'))
    for s in (-1, 1): m.add(board((s * 60, y / 2, Z1 - 12), y, 5, 5, geo.rot('z', 90), seed + 34 + s, 'timber'))          # stand-offs to the lining
    m.add(panel((W / 2 - 5, y + 3.0, Z0 + 5), (-132, 0, 0), (0, 0, 119), 'map'))
    for x in (W / 2 - 7, W / 2 - 135):
        for z in (Z0 + 7, Z1 - 8): m.add(MG.cyl((x, y + 2.9, z), (x, y + 3.9, z), 1.0, 'brass', p, sides=8))
    m.add(papers(_r(seed), -W / 2 + 4, W / 2 - 139, Z0 + 5, Z1 - 6, y + 2.8, 7, seed + 50))
    for k in range(3): m.add(MG.cyl((40 - k * 5, y + 5.4, Z0 + 1.8), (34 - k * 5, y + 5.4, Z0 + 1.8), 0.4, ('red', 'blue', 'od')[k], p, sides=6))
    m.add(table_map((18.0, 86.0, 39.15), seed + 60))                                       # a sheet of it on the plotting table's bare chart
    return m


def table_map(c, seed, L=79.0, D=47.0):
    """the operations map lying on the plotting table (mv_lobby puts plot_table* in front of the board)"""
    m = panel((c[0] + L / 2, c[1] + D / 2, c[2]), (-L, 0, 0), (0, -D, 0), 'map', geo.frame(seed=seed)); m.T[:, 1] = 0.16 + 0.66 * m.T[:, 1]
    return m


def radio(w, h, d, seed, img, case='od'):
    """a radio set, face to +y: case, carrying handles, knobs; its dial panel is a picture"""
    p = geo.frame(seed=seed); m = geo.Mesh()
    m.add(MG.box(-w / 2, 0, 0, w / 2, d, h, case, p, r=0.6)); m.add(geo.decal(img, (w / 2 - 1, d + 0.1, 1), (-1, 0, 0), (0, 0, 1), (w - 2, h - 2), lift=0.25))
    for s in (-1, 1):
        x = s * (w / 2 - 1.2); m.add(geo.tube([(x, d, 1.5), (x, d + 2.2, 2.2), (x, d + 2.2, h - 2.2), (x, d, h - 1.5)], 0.35, sides=5, mat='gunsteel', part=p))
    for k in range(4):
        x = -w * 0.3 + k * w * 0.2; m.add(MG.cyl((x, d, h * 0.24), (x, d + 1.5, h * 0.24), 0.9 if k % 2 else 1.3, 'rubber', p, sides=8))
    return m


def dial_img(seed, w=256, h=160):
    im = Image.new('RGBA', (w, h), (70, 76, 54, 255)); d = ImageDraw.Draw(im); r = _r(seed)
    d.rectangle((5, 5, w - 6, h - 6), outline=(34, 38, 28, 255), width=3)
    for k in range(2):
        x = 60 + k * 120; d.ellipse((x - 34, 20, x + 34, 88), fill=(24, 25, 22, 255), outline=(150, 150, 130, 255), width=3)
        for a in np.linspace(3.6, 5.8, 9): d.line((x + 24 * np.cos(a), 56 + 24 * np.sin(a), x + 30 * np.cos(a), 56 + 30 * np.sin(a)), fill=(220, 214, 180, 255), width=2)
        a = r.uniform(3.9, 5.5); d.line((x, 58, x + 25 * np.cos(a), 58 + 25 * np.sin(a)), fill=(235, 90, 50, 255), width=3)
    for k in range(7): d.rectangle((16 + k * 33, 98, 34 + k * 33, 105), fill=(205, 200, 170, 255) if k % 3 else (170, 50, 40, 255))
    return np.asarray(im, np.float32) / 255.0


def handset(c, yaw, seed):
    p = geo.frame(seed=seed); m = geo.tube([(-4.5, 0, 0.8), (-3, 0, 2.0), (3, 0, 2.0), (4.5, 0, 0.8)], 0.9, sides=6, mat='rubber', part=p)
    for s in (-1, 1): m.add(MG.cyl((s * 4.4, 0, -0.2), (s * 4.4, 0, 1.6), 1.7, 'rubber', p, sides=8))
    return m.transform(geo.rot('z', yaw), c)


def chair(seed):
    """a folding camp chair, its sitter facing -y"""
    p = geo.frame(seed=seed); m = geo.Mesh(); m.add(MG.box(-9, -8, 17.4, 9, 8, 19, 'od', p, r=0.5)); m.add(MG.box(-9, 9.2, 26, 9, 10.4, 36, 'od', p, r=0.5))
    for s in (-1, 1):
        m.add(MG.cyl((s * 9.6, -9, 0), (s * 9.6, 10.4, 37), 0.7, 'gunsteel', p, sides=6)); m.add(MG.cyl((s * 8.4, 10, 0), (s * 8.4, -8, 18), 0.7, 'gunsteel', p, sides=6))
    for y in (-7.4, 8.2): m.add(MG.cyl((-9, y, 3), (9, y, 3), 0.5, 'gunsteel', p, sides=5))
    return m


def mug(c, seed):
    p = geo.frame(seed=seed); m = geo.lathe([(0, 0), (1.7, 0), (1.8, 3.8), (1.6, 3.8), (1.5, 1.0), (0, 1.0)], sides=9, mat='tin', part=p)
    m.add(geo.tube([(1.7, 0, 3.0), (3.0, 0, 2.6), (3.0, 0, 1.2), (1.7, 0, 0.8)], 0.25, sides=4, mat='tin', part=p))
    return m.transform(geo.rot('z', seed * 77 % 360), c)


def coil(a, b, p, turns=7, r=0.8):
    t = np.linspace(0, 1, turns * 5 + 1); w = t * turns * 2 * np.pi
    q = np.asarray(a, float) * (1 - t[:, None]) + np.asarray(b, float) * t[:, None] + np.stack([np.cos(w) * r, 0 * w, np.sin(w) * r + 0.3], 1)
    return geo.tube(q, 0.22, sides=3, mat='rubber', part=p, caps=False)


def ct_commo(seed=751):
    """the commo desk: a plank top on ammo crates, three sets and a speaker, handsets, log, mugs, a folding chair; the chalked status
    board hangs on the bags over it (WALL model)"""
    m = geo.Mesh(); p = geo.frame(seed=seed); imgs = {}; y0 = 16.0
    for s in (-1, 1):
        for k in range(2):
            m.add(us_crate((s * 44, y0 + 19, k * 14.1), 90 + s * 2 * k, seed + 3 * s + k, imgs))
    for k in range(4): m.add(board((0, y0 + 5 + k * 9.6, 29.6), 118, 9.4, 2.4, None, seed + 10 + k))
    zt = 30.9
    for k, (x, w, h, d, z) in enumerate(((-36, 24, 13, 15, 0), (-9, 20, 11, 14, 0), (-34, 20, 9, 13, 13.2), (17, 15, 12, 12, 0))):
        imgs['dial%d' % k] = dial_img(seed + k); m.add(radio(w, h, d, seed + 20 + k, 'dial%d' % k).transform(None, (x, y0 + 4, zt + z)))
    m.add(MG.box(30, y0 + 4, zt, 41, y0 + 13, zt + 11, 'gunsteel', p, r=0.6))                                       # the speaker
    for k in range(5): m.add(MG.box(31.5, y0 + 13, zt + 2 + k * 1.7, 39.5, y0 + 13.4, zt + 2.8 + k * 1.7, 'rubber', p, r=0.1))
    m.add(handset((-20, y0 + 30, zt + 0.2), 25, seed)); m.add(handset((9, y0 + 27, zt + 0.2), -40, seed + 1))
    m.add(coil((-24, y0 + 19, zt + 3), (-24, y0 + 30, zt + 1), p)); m.add(coil((-3, y0 + 18, zt + 3), (6, y0 + 27, zt + 1), p))
    m.add(MG.box(22, y0 + 20, zt, 34, y0 + 29, zt + 1.0, 'paper', geo.frame(seed=seed + 5), r=0.1)); m.add(MG.box(35, y0 + 21, zt, 46, y0 + 30, zt + 0.8, 'canvas_g', p, r=0.2))
    m.add(mug((49, y0 + 26, zt), 3)); m.add(mug((-46, y0 + 27, zt), 5)); m.add(can(seed + 60).transform(geo.rot('z', 90), (52, y0 + 9, zt)))
    m.add(chair(seed + 70).transform(geo.rot('z', 16), (-6, y0 + 56, 0))); m.add(PB.jerry_can(0, seed + 80).transform(geo.rot('z', 80), (70, y0 + 12, 0)))
    for k in range(3):                                                                                              # antenna leads up the wall
        m.add(cable([(-36 + k * 18, y0 + 4, zt + 9), (-40 + k * 12, 14, zt + 9), (-56 + k * 5, 11, 60), (-62 + k * 2, 14.6, 110), (-62 + k * 2, 14.8, 124), (-64 + k * 2, 17, 220), (-66 + k * 2, 15, H - 24)], 0.45, seed=seed + 90 + k))
    B0, B1, ZB, HB = -52.0, 60.0, 134.0, 66.0                                                                       # the status board
    m.add(MG.box(B0, 14.6, ZB, B1, 16.6, ZB + HB, 'timber', geo.frame(seed=seed + 95, grain=0), r=0.3)); m.add(panel((B1 - 3, 16.9, ZB + 3), (-(B1 - B0 - 6), 0, 0), (0, 0, HB - 6), 'chalk'))
    for z in (ZB - 0.5, ZB + HB + 0.5): m.add(board(((B0 + B1) / 2, 17.2, z), B1 - B0 + 4, 5, 3.4, FLAT_X, seed + 96 + int(z)))
    for s in (B0 - 0.5, B1 + 0.5): m.add(board((s, 17.2, ZB + HB / 2), HB, 3.4, 3.4, UPF, seed + 98 + int(s)))
    for x in (B0 + 8, B1 - 8): m.add(cable([(x, 16, ZB + HB), (x, 13.5, ZB + HB + 60), (x, 11, H - 20)], 0.35, mat='rope', seed=seed + 99))
    return m, imgs


def helmet(seed):
    """an M1 with its cover, hung by the strap: crown to +y"""
    p = geo.frame(seed=seed); m = geo.lathe([(6.7, -0.2), (6.1, 0.6), (5.9, 1.6), (5.3, 3.6), (4.0, 5.6), (2.2, 6.7), (0.0, 7.1)], sides=11, mat='canvas_g', part=p)
    m.add(geo.lathe([(6.12, 1.6), (5.86, 2.9)], sides=11, mat='rubber', part=p)); m.add(inside([(6.6, -0.2), (5.2, 0.2), (3.6, 4.4), (0, 5.8)], 9, 'canvas_g', p))
    return m.transform(geo.rot('x', -62) @ geo.rot('z', _r(seed).uniform(0, 360)))


def vest(seed, w=19.0, h=25.0, mat='canvas_g'):
    """a flak vest hung on a peg: a full front with its zip, shoulder slope and two pockets"""
    s = np.linspace(-1, 1, 11); t = np.linspace(0, 1, 6); S_, T_ = np.meshgrid(s, t, indexing='ij'); f = fbm(S_ * 2.3 + seed, T_ * 1.5, 0.0, 3, seed=seed % 97)
    x = S_ * w / 2 * (0.62 + 0.38 * np.clip(T_ * 3.2, 0, 1)) * (1 + 0.05 * f); z = -T_ * h - 2.4 * np.abs(S_) ** 1.6 * (1 - T_)
    y = 1.0 + 4.2 * np.sqrt(np.clip(1 - S_ ** 2, 0, 1)) + 1.5 * f * T_
    m = geo.surface(np.stack([x, y, z], -1), mat, geo.frame(seed=seed))
    if m.face_normals()[:, 1].mean() < 0: m.F = m.F[:, ::-1]; m.recompute_normals(angle=80)
    m.add(MG.box(-0.35, 4.0, -h + 1.0, 0.35, 6.4, -4.0, 'rubber', geo.frame(seed=seed), r=0.1))
    for sx in (-1, 1): m.add(geo.rbox(6.2, 2.4, 6.4, r=0.9, seg=1, mat=mat, part=geo.frame(seed=seed + sx), center=(sx * w * 0.24, 5.2, -h * 0.72)))
    return m


def ct_pegs(seed=761):
    """the peg board on the lining: helmets, flak vests, bandoliers and canteens hung to dry (WALL model)"""
    m = geo.Mesh(); p = geo.frame(seed=seed); rng = _r(seed); y = T0; zb = 100.0; x = -78.0
    m.add(board((0, y + 1.2, zb), 172, 8, 2.4, FLAT_X, seed, 'timber'))
    for k, it in enumerate(('hv', 'v', 'h', 'b', 'hv', 'c', 'v', 'h', 'hv', 'c')):
        m.add(MG.cyl((x, y + 2, zb), (x, y + 9, zb + 1.2), 0.75, 'wood', geo.frame(seed=seed + k, grain=0), sides=6))
        if 'v' in it: m.add(vest(seed + 10 * k, w=rng.uniform(18, 21), h=rng.uniform(24, 29), mat=('canvas_g', 'canvas_o')[k % 2]).transform(None, (x, y + 2.0, zb - 0.6)))
        if 'h' in it: m.add(helmet(seed + 10 * k + 1).transform(None, (x + rng.uniform(-1, 1), y + 8.0, zb + (4.5 if 'v' in it else -6.0))))
        if it == 'b':
            for j in range(3): m.add(geo.tube(sag((x - 1.5 + j, y + 6 + j, zb), (x + 1.5 - j, y + 7 + j, zb), 17 + 3 * j, 12), 1.5, sides=6, mat='canvas_o', part=geo.frame(seed=seed + j), caps=False))
        if it == 'c':
            m.add(geo.tube(sag((x - 1, y + 5, zb), (x + 1, y + 6, zb), 12, 8), 0.8, sides=5, mat='canvas_o', part=p, caps=False))
            m.add(geo.rbox(7, 4.2, 9.5, r=1.8, seg=2, mat='canvas_g', part=geo.frame(seed=seed + k), center=(x, y + 5.0, zb - 16)))
        x += 17.3
    return m


def can(seed):
    """p_base's ammo can (15 x 7 x 10.5) from plain boxes"""
    p = geo.frame(seed=seed); m = slab(15, 7, 9.6, 'od', p).transform(None, (0, 0, 4.8)); m.add(slab(14.2, 7.6, 1.1, 'od', p).transform(None, (0, 0, 10.0)))
    m.add(geo.tube([(-3.4, 0, 10.5), (-2.6, 0, 11.5), (2.6, 0, 11.5), (3.4, 0, 10.5)], 0.35, sides=4, mat='gunsteel', part=p, caps=False)); m.add(slab(0.7, 3.2, 5.0, 'gunsteel', p).transform(None, (7.8, 0, 7.4)))
    return m


def us_crate(c, yaw, seed, imgs):
    """the wooden ammunition crate of p_base (36 x 16 x 14, rope handles, stencil) on plain boards: a quarter of its triangles"""
    p = geo.frame(seed=seed); m = board((0, 0, 7), 36, 16, 14, None, seed); L, W = 36, 16
    for s in (-1, 1): m.add(geo.tube([(s * (L / 2 + 0.5), -4, 8.4), (s * (L / 2 + 0.5), 4, 8.4)], 0.8, sides=5, mat='rope', part=p))
    if 'st' not in imgs: imgs['st'] = MG.text_img(['840 CTGS 5.56MM', 'BALL M193  LOT LC'], 256, 64, color=(0.1, 0.1, 0.1), fonts=MG.STENCIL, size=20)
    m.add(geo.decal('st', (-14, -W / 2 - 0.1, 3), (1, 0, 0), (0, 0, 1), (28, 8), lift=0.3)); m.add(geo.decal('st', (14, W / 2 + 0.1, 3), (-1, 0, 0), (0, 0, 1), (28, 8), lift=0.3))
    return m.transform(geo.rot('z', yaw), c)


def carton(c, yaw, seed):
    """a combat-meal case with its tape"""
    p = geo.frame(seed=seed); m = MG.box(-10, -6.5, 0, 10, 6.5, 11, 'carton', p, r=0.4); m.add(MG.box(-10.1, -1.1, 0.2, 10.1, 1.1, 11.12, 'tape', p, r=0.05))
    m.add(geo.decal('cr', (-8, -6.6, 2.5), (1, 0, 0), (0, 0, 1), (16, 6), lift=0.2)); m.add(geo.decal('cr', (8, 6.6, 2.5), (-1, 0, 0), (0, 0, 1), (16, 6), lift=0.2))
    return m.transform(geo.rot('z', yaw), c)


def _dished(p, up, side, L, W, dish, prof, mat, part, nu=6, nv=5):
    """a dished steel blade from p along up (L long, W wide, prof(t) = half width factor at t), both faces"""
    p, up, side = (np.asarray(q, float) for q in (p, up, side)); up = up / np.linalg.norm(up); side = side - up * (side @ up); side /= np.linalg.norm(side); n = np.cross(side, up)
    t, s = np.meshgrid(np.linspace(0, 1, nv + 1), np.linspace(-1, 1, nu + 1), indexing='ij'); w = np.array([prof(q) for q in t[:, 0]])[:, None] * W / 2
    P = p + (t * L)[..., None] * up + (s * w)[..., None] * side + (dish * (s ** 2 - 1))[..., None] * n
    m = geo.surface(P, mat, part); m.add(geo.surface(P - n * 0.35, mat, part, flip=True)); return m


def spade(foot, top, seed):
    """a round-point entrenching shovel stood on its point against a wall: pointed dished blade, socket, ash handle, D grip"""
    a, b = np.asarray(foot, float), np.asarray(top, float); u = (b - a) / np.linalg.norm(b - a); st = geo.frame(seed=seed); wd = geo.frame(seed=seed, grain=0); m = geo.Mesh()
    m.add(_dished(a, u, (1, 0, 0), 13.0, 9.5, 1.3, lambda t: min(1.0, 0.08 + 1.9 * t ** 0.62) if t < 0.92 else 0.9, 'gunsteel', st)); h = a + u * 12.0
    m.add(MG.cyl(a + u * 9.5, a + u * 19.0, 1.15, 'gunsteel', st, sides=8, r1=0.95)); g = b - u * 5.0; m.add(MG.cyl(h, g, 0.8, 'wood', wd, sides=8))
    for s in (-1, 1): m.add(geo.tube([g - u * 0.5, g + np.array([s * 2.1, 0, 0]) + u * 1.6, b + np.array([s * 2.3, 0, 0])], 0.5, sides=6, mat='gunsteel', part=st))
    m.add(MG.cyl(b + np.array([-2.6, 0, 0]), b + np.array([2.6, 0, 0]), 0.65, 'wood', wd, sides=8)); return m


def pickaxe(foot, top, seed):
    """a pick stood on its head: curved steel head on the floor, handle up the wall"""
    a, b = np.asarray(foot, float), np.asarray(top, float); u = (b - a) / np.linalg.norm(b - a); st = geo.frame(seed=seed); t = np.linspace(-1, 1, 9)
    P = a + u * 2.4 + np.stack([t * 11.5, 0 * t, 2.6 * t ** 2 - 0.4], 1); m = geo.tube(P, [0.25 + 1.05 * (1 - abs(q) ** 1.6) for q in t], sides=6, mat='gunsteel', part=st)
    m.add(MG.cyl(a - u * 0.4, b, 1.15, 'wood', geo.frame(seed=seed, grain=0), sides=8, r1=0.85)); return m


def hoe(foot, top, seed):
    """a field hoe stood on its blade: a broad blade set back at an angle, an eye, a long bamboo-thin handle"""
    a, b = np.asarray(foot, float), np.asarray(top, float); u = (b - a) / np.linalg.norm(b - a); st = geo.frame(seed=seed); e = a + np.array([0, -5.2, 8.6])
    m = _dished(a, e - a, (1, 0, 0), float(np.linalg.norm(e - a)), 7.6, 0.5, lambda t: 1.0 - 0.22 * t, 'gunsteel', st, 4, 3); q = e + np.array([0, 0, 0.6])
    m.add(MG.cyl(q - u * 1.6, q + u * 1.8, 1.5, 'gunsteel', st, sides=8)); m.add(MG.cyl(q - u * 1.9, q + u * float((b - q) @ u), 0.95, 'wood', geo.frame(seed=seed, grain=0), sides=8, r1=0.8)); return m


def ct_stack(seed=771):
    """stores against the wall: ammo crates three high on dunnage, ration cases, cans, a rolled tarp, a shovel and a pick (WALL model)"""
    m = geo.Mesh(); rng = _r(seed); p = geo.frame(seed=seed); imgs = dict(cr=MG.text_img(['MEAL, COMBAT', 'INDIVIDUAL'], 256, 96, color=(0.10, 0.10, 0.09), size=34))
    for x in (-50, -8, 34): m.add(board((x, 29, 1.6), 44, 4, 3.2, geo.rot('z', 90), seed + x))
    for lv, (xs, ys) in enumerate((((-48, -10, 28), (19, 37)), ((-47, -9), (19, 37)), ((-44,), (20, 36)))):
        for i, x in enumerate(xs):
            for j, y in enumerate(ys):
                m.add(us_crate((x + rng.uniform(-1, 1), y, 3.3 + lv * 14.1), 180 + rng.uniform(-2, 2), seed + 100 + lv * 10 + i * 3 + j, imgs))
    for k, (x, y, z, a) in enumerate(((22, 21, 17.5, 3), (43, 22, 17.5, -4), (24, 38, 17.5, -6), (24, 22, 28.6, 9), (-10, 24, 31.6, 5), (60, 40, 0.1, 20), (60, 40, 11.2, 12))): m.add(carton((x, y, z), a, seed + 200 + k))
    for k, (x, y, z, a) in enumerate(((0, 38, 31.6, 95), (-13, 39, 31.6, 80), (44, 38, 17.5, 10), (62, 18, 0.1, 100), (62, 27, 0.1, 92))): m.add(can(seed + 220 + k).transform(geo.rot('z', a), (x, y, z)))
    m.add(geo.tube([(-66, 31, 50.5), (-45, 30.6, 50.0), (-24, 31, 50.6)], 4.4, sides=10, mat='canvas_g', part=geo.frame(seed=seed + 3)))
    for x in (-58, -32): m.add(lash((x, 31, 50.4), (1, 0, 0), 4.9, seed, 2))
    m.add(spade((74, 20.0, 0.6), (75.5, T0 + 2.2, 56), seed + 40)); m.add(pickaxe((87, 18.0, 1.6), (88.5, T0 + 1.8, 50), seed + 41))
    return m, imgs


def ct_shelf(seed=781):
    """the stores rack: two-by-four uprights and three plank shelves full of cans, cases, batteries, coils and a first-aid chest (WALL
    model, 168 long, 88 high)"""
    m = geo.Mesh(); rng = _r(seed); p = geo.frame(seed=seed); y0 = 17.0; D = 26.0; imgs = dict(cr=MG.text_img(['MEAL, COMBAT', 'INDIVIDUAL'], 256, 96, color=(0.10, 0.10, 0.09), size=34)); Z = (7.0, 38.0, 66.0)
    for x in (-80, 0, 80):
        for y in (y0 + 2, y0 + D - 1): m.add(board((x, y, 44), 88, 5, 3.4, geo.rot('z', 90) @ UPF, seed + x + int(y), 'timber'))
        for z in Z: m.add(board((x, y0 + D / 2, z - 2.6), D + 2, 3.4, 3.4, geo.rot('z', 90), seed + x + int(z), 'timber'))
    for z in Z:
        for k in range(3): m.add(board((0, y0 + 4.6 + k * 8.6, z), 170, 8.3, 1.8, None, seed + 20 + k + int(z)))
    m.add(board((-40, y0 - 0.6, 46), 100, 5, 1.6, geo.rot('y', -38) @ FLAT_X, seed + 40, 'timber'))
    def put(x, z, it):
        """one thing on a shelf at x; -> its width"""
        yc = y0 + D / 2 + rng.uniform(-2, 2); a = rng.uniform(-6, 6); s = int(rng.randint(1 << 16)); t = lambda q, yaw=0.0: m.add(q.transform(geo.rot('z', yaw + a), (x, yc, z)))
        if it == 'case': m.add(carton((x + 10, yc, z), a, s)); return 21.5
        if it == 'case2': m.add(carton((x + 10, yc, z), a, s)); m.add(carton((x + 10.5, yc + 0.6, z + 11.1), -a, s + 1)); return 21.5
        if it == 'can': m.add(can(s).transform(geo.rot('z', 90 + a), (x + 4.5, yc, z))); return 9.4
        if it == 'crate': m.add(us_crate((x + 20, yc, z), 180 + a * 0.4, s, imgs)); return 40.5
        if it == 'coil':
            for k in range(3): m.add(PP._ring((x + 9, yc, z + 1.4 + k * 2.4), (1, 0, 0), (0, 1, 0), 8.0 - 0.3 * k, 8.0 - 0.3 * k, 1.3, 'rubber', geo.frame(seed=s + k), n=14))
            return 19.0
        if it == 'aid':
            m.add(MG.box(x, yc - 7, z, x + 22, yc + 7, z + 13, 'canvas_g', geo.frame(seed=s), r=0.8)); m.add(geo.decal('aid', (x + 16, yc + 7.1, z + 1.5), (-1, 0, 0), (0, 0, 1), (10, 10), lift=0.25)); return 24.0
        if it == 'hat': m.add(helmet(s).transform(geo.rot('x', 62), (x + 7, yc, z + 0.4))); return 15.0
        if it == 'jerry': m.add(PB.jerry_can(0, s).transform(geo.rot('z', 90 + a), (x + 4.4, yc, z))); return 9.6
        if it == 'roll': m.add(geo.tube([(x + 1, yc, z + 4.2), (x + 13, yc + 0.4, z + 4.0), (x + 25, yc, z + 4.2)], 4.2, sides=10, mat='canvas_o', part=geo.frame(seed=s))); return 27.0
        if it == 'radio': imgs.setdefault('dial0', dial_img(seed)); m.add(radio(18, 11, 13, s, 'dial0').transform(None, (x + 9.5, y0 + 6, z))); return 20.0
        return 12.0
    for z, row in zip((8.0, 39.0, 67.0), (('jerry', 'jerry', 'jerry', 'crate', 'crate', 'coil', 'jerry', 'can', 'can'), ('can', 'can', 'can', 'case2', 'aid', 'case', 'radio', 'can', 'can', 'coil'), ('roll', 'case2', 'case', 'hat', 'hat', 'roll', 'case', 'can'))):
        x = -78.0
        for it in row:
            if x > 60: break
            x += put(x, z, it) + rng.uniform(0.4, 3.5)
    im = Image.new('RGBA', (128, 128), (216, 210, 190, 255)); d = ImageDraw.Draw(im); d.rectangle((50, 16, 78, 112), fill=(150, 26, 22, 255)); d.rectangle((16, 50, 112, 78), fill=(150, 26, 22, 255)); imgs['aid'] = np.asarray(im, np.float32) / 255.0
    return m, imgs


# ---------------------------------------------------------------- T: the frame
def t_frame(seed=801):
    """logs and lashed bamboo: posts, beams, wall plates, pole rails over the matting, purlins under the thatch, the banner's frame
    (ROOM model)"""
    m = geo.Mesh(); rng = _r(seed); bz = beam_z(); BR = 11.0; bw = LB.BANNER_W / 2; n = [seed * 13]
    def sd(): n[0] += 1; return n[0]
    for bx in LB.BEAM_X:
        m.add(log((bx, -HY - 1, bz + BR), (bx + rng.uniform(-3, 3), HY + 1, bz + BR), BR, sd(), 2.0))
        for s in (-1, 1):
            if s > 0 and abs(bx) < bw + 30: continue
            y = s * (HY - 22)
            m.add(log((bx, y, -2), (bx + rng.uniform(-2, 2), y, bz + 3), 7.6, sd(), 1.2)); m.add(lash((bx, y, bz - 3), (0, 0, 1), 8.6, sd(), 5))
            m.add(pole((bx, s * (HY - 28), 262), (bx, s * (HY - 92), bz + 2), 3.4, sd())); m.add(lash((bx, s * (HY - 24), 265), (0, 0, 1), 9.4, sd(), 3))
    for yr in POSTS_Y:
        for s in (-1, 1):
            y = yr - HY
            m.add(log((s * (HX - 11), y, -2), (s * (HX - 11), y, H - 2), 7.0, sd(), 1.2))
            m.add(pole((s * (HX - 16), y + 5, 272), (s * (HX - 84), y + 5, H - 5), 3.2, sd())); m.add(lash((s * (HX - 13), y + 1, 274), (0, 0, 1), 9.4, sd(), 3))
    for s in (-1, 1):
        for a, b in ((-HX, 0), (0, HX)): m.add(log((a, s * (HY - 6), H - 10), (b, s * (HY - 6), H - 10), 7.5, sd()))
        for a, b in ((-HY, 10), (-10, HY)): m.add(log((s * (HX - 6), a, H - 11), (s * (HX - 6), b, H - 11), 7.5, sd()))
    for k, y in enumerate(np.arange(-HY + 30, HY - 20, 52.0)):                 # purlins under the thatch, lashed at every second beam
        cuts = [-HX, -260 + rng.uniform(-60, 60), 250 + rng.uniform(-60, 60), HX]
        for a, b in zip(cuts[:-1], cuts[1:]):
            m.add(pole((max(a - 14, -HX), y + rng.uniform(-3, 3), H - 5.4), (min(b + 14, HX), y + rng.uniform(-3, 3), H - 5.4), rng.uniform(2.7, 3.6), sd(), 6, n=2))
        for bx in LB.BEAM_X[k % 2::2]: m.add(lash((bx, y, bz + BR), (0, 1, 0), BR + 1.2, sd(), 3, 1.3))

    def wall(P, along, inn, L, gap=None):
        """pole rails over the matting: two poles at the cap rail, one half way, one at the foot, uprights lashed to the rail"""
        P, along, inn = (np.asarray(q, float) for q in (P, along, inn))
        for a, b in ([(0, L)] if gap is None else [(0, gap[0]), (gap[1], L)]):
            e = np.linspace(a, b, max(1, int(round((b - a) / 210.0))) + 1)
            for u, v in zip(e[:-1], e[1:]):
                for dz, dd, r in ((LB.WAINSCOT_H + 1.5, 4.0, 3.2), (LB.WAINSCOT_H + 7.4, 3.4, 2.9), (4.0, 2.6, 2.8), (58.0, 1.9, 2.1)):
                    q = P + inn * (T0 + dd) + (0, 0, dz)
                    m.add(pole(q + along * max(u - 5, 0), q + along * min(v + 5, L), r, sd(), 6, n=2, wob=0.35))
            for k, x in enumerate(np.arange(a + 34, b - 10, 69.0)):
                q = P + along * x + inn * (T0 + 0.6)
                m.add(pole(q + (0, 0, 1), q + (0, 0, LB.WAINSCOT_H + 3), 2.0, sd(), 5, n=1))
                if k % 2 == 0: m.add(lash(q + inn * 2.8 + (0, 0, LB.WAINSCOT_H + 4), along, 5.6, sd(), 2))
    wall((-HX, -HY, 0), (1, 0, 0), (0, 1, 0), LB.LW); wall((-HX, -HY, 0), (0, 1, 0), (1, 0, 0), RD); wall((HX, -HY, 0), (0, 1, 0), (-1, 0, 0), RD)
    wall((-HX, HY, 0), (1, 0, 0), (0, -1, 0), LB.LW, (HX - bw - 14, HX + bw + 14))
    # the banner stretched in a pole frame, lashed at the corners
    z0, z1, yb = LB.BANNER_Z - 5.0, LB.BANNER_Z + LB.BANNER_H + 4.0, HY - 4.6
    for z in (z0, z1):
        for a, b in ((-bw - 22, 30), (-30, bw + 22)): m.add(pole((a, yb, z), (b, yb - 0.4, z), 3.8, sd(), wob=0.25))
    for s in (-1, 1):
        x = s * (bw + 4.6); m.add(pole((x, yb - 1.6, z0 - 14), (x, yb - 1.6, z1 + 8), 3.8, sd()))
        for z in (z0, z1):
            for q in (-1, 1): m.add(lash((x, yb - 1, z), (q, 0, 1), 5.6, sd(), 3))
    return m


# ---------------------------------------------------------------- T: overhead
def lantern(c, z_from, seed):
    """a storm lantern on a wire: tank, glass with the flame, chimney cap, side tubes, bail. c = the flame's centre"""
    x, y, z = c; p = geo.frame(seed=seed); m = geo.Mesh()
    for pr, mat in (([(0, -8.6), (4.6, -8.6), (5.0, -7.8), (4.8, -5.6), (2.8, -4.6), (2.6, -3.6), (3.4, -3.2)], 'tin'), ([(2.5, -3.2), (3.5, -1.4), (3.7, 0.4), (2.9, 2.6), (2.2, 3.4)], 'flame'),
                    ([(3.2, 3.2), (3.0, 4.2), (2.0, 5.0), (2.0, 6.4), (3.0, 6.8), (0, 7.6)], 'tin')): m.add(geo.lathe(pr, sides=12, mat=mat, part=p).transform(None, (x, y, z)))
    for s in (-1, 1): m.add(geo.tube([(x + s * 4.4, y, z - 6.4), (x + s * 5.4, y, z - 3), (x + s * 5.4, y, z + 3), (x + s * 2.2, y, z + 5.6)], 0.5, sides=5, mat='tin', part=p))
    m.add(geo.tube([(x - 5.2, y, z + 2), (x - 4.5, y, z + 9), (x, y, z + 11.5), (x + 4.5, y, z + 9), (x + 5.2, y, z + 2)], 0.25, sides=4, mat='gunsteel', part=p, caps=False))
    if z_from - z > 13: m.add(cable([(x, y, z + 11.3), (x + 0.3, y, (z + z_from) / 2), (x, y, z_from)], 0.3, mat='gunsteel', seed=seed))
    return m


def t_overhead(seed=821):
    """lanterns, telephone wire looped from beam to beam, hats and baskets hung from the side beams (ROOM model)"""
    m = geo.Mesh(); bz = beam_z(); rng = _r(seed); L_ = LB.R7_LIGHTS['t']; P = [(x, y - HY) for x, y, _, _ in L_]
    for k, (x, y, z, _) in enumerate(L_): m.add(lantern((x, y - HY, z + LB.R7_LAMP_DZ), bz + 1, seed + k)); m.add(lash((x, y - HY, bz + 11), (0, 1, 0), 11.8, seed + k, 2))
    for q in ([(640.0, -130.0), (384.0, -170.0), (0.0, -190.0), (-384.0, -150.0), (-640.0, -170.0)], [(640.0, 170.0), (384.0, 150.0), (0.0, 120.0), (-384.0, 160.0), (-640.0, 190.0)]):
        for a, b in zip(q[:-1], q[1:]):
            d = rng.uniform(8, 17)
            for o in (0.0, 2.4): m.add(cable(sag((a[0], a[1] + o, bz - 0.5), (b[0], b[1] + o, bz - 0.5), d + o, 7), 0.42, seed=seed + 40))
    for k, (x, y, it) in enumerate(((-640, 36, 'h'), (-640, 74, 'b'), (-640, -70, 'b'), (-640, -34, 'h'), (640, 50, 'b'), (640, 92, 'h'), (640, -74, 'h'), (640, -40, 'b'))):
        z = bz - rng.uniform(12, 24); m.add(cable([(x, y, z), (x, y, bz + 1)], 0.35, mat='rope', seed=seed + 60 + k, sides=4))
        if it == 'h': m.add(hat(seed + k).transform(geo.rot('z', k * 50) @ geo.rot('x', 74), (x, y, z - 6)))
        else: m.add(geo.lathe([(0, -19), (6.0, -18.4), (8.2, -14), (8.0, -8), (5.0, -2.4), (3.4, 0), (3.9, 0.6), (2.9, -0.4), (0, -1.0)], sides=14, mat='mat', part=geo.frame(seed=seed + k)).transform(None, (x, y, z)))
    return m


# ---------------------------------------------------------------- T: tunnel mouth, map, signals, hammock, pegs, stores
def woven(c, lx, ly, seed, yaw=0.0):
    """a sleeping / floor mat lying at c"""
    s, t = np.meshgrid(np.linspace(-0.5, 0.5, 9), np.linspace(-0.5, 0.5, 5), indexing='ij'); f = fbm(s * 3 + seed, t * 3, 0.0, 2, seed=seed % 97)
    return geo.surface(np.stack([s * lx, t * ly, 0.35 + 0.5 * np.abs(f)], -1), 'mat', geo.frame(seed=seed)).transform(geo.rot('z', yaw), c)


def t_mouth(seed=831):
    """the way in: a low log-framed mouth, black inside, a blanket drawn half across, two log steps down (WALL model)"""
    m = geo.Mesh(); W2, HT = 27.0, 74.0
    m.add(panel((W2 + 3, 12.6, 0.5), (-2 * W2 - 6, 0, 0), (0, 0, HT), 'black'))
    for s in (-1, 1):
        m.add(log((s * (W2 + 6), 16, -2), (s * (W2 + 3), 15, HT + 5), 6.6, seed + s)); m.add(log((s * (W2 + 17), 14, -2), (s * (W2 + 15), 13, HT - 6), 5.0, seed + 5 + s))
        m.add(lash((s * (W2 + 4), 16.5, HT + 6), (1, 0, 0.7 * s), 9.0, seed + s, 4))
    m.add(log((-W2 - 26, 17, HT + 8), (W2 + 26, 17, HT + 9), 7.2, seed + 9)); m.add(log((-W2 - 20, 15, HT + 20), (W2 + 22, 15, HT + 19), 5.4, seed + 10))
    m.add(cloth((W2 + 2, 21.5, 5), (-31, 0, 0), (0, -0.5, HT + 1), 'blanket', 3.2, seed + 20, 12, 8)); m.add(pole((-W2 - 9, 23.5, HT + 6), (W2 + 9, 23.5, HT + 5), 1.6, seed + 21))
    for k in range(5): m.add(lash((W2 - 1 - k * 6.6, 23.4, HT + 5.3), (1, 0, 0), 2.1, seed + k, 1))
    for k, y in enumerate((27, 38)): m.add(log((-W2 - 2, y, 1.4), (W2 + 3, y + 1, 1.2), 3.0, seed + 30 + k))
    m.add(woven((0, 57, 1.0), 60, 26, seed + 40))
    return m


def t_board(seed=841):
    """the attack map: hand-coloured cloth laced into a pole frame, notes pinned to a mat beside it (WALL model)"""
    m = geo.Mesh(); p = geo.frame(seed=seed); W, Z0, Z1 = 172.0, 128.0, 254.0; y = 17.0; rng = _r(seed); a, b, c, d = 78.0, -62.0, Z0 + 6, Z1 - 6
    for z in (Z0, Z1): m.add(pole((-W / 2 - 9, y, z), (W / 2 + 9, y, z + rng.uniform(-1, 1)), 3.0, seed + int(z), wob=0.3))
    for s in (-1, 1):
        m.add(pole((s * W / 2, y + 1.6, Z0 - 9), (s * W / 2, y + 1.6, Z1 + 9), 3.0, seed + 5 + s))
        for z in (Z0, Z1):
            for q in (-1, 1): m.add(lash((s * W / 2, y + 0.8, z), (q, 0, 1), 4.4, seed + s, 3))
    m.add(cloth((a, y, c), (b - a, 0, 0), (0, 0, d - c), 'map', 1.6, seed + 11, 14, 10))
    lace = lambda u, v: m.add(geo.tube([u, v], 0.3, sides=4, mat='rope', part=p, caps=False))
    for t in np.linspace(0.03, 0.97, 9):
        for z, z2 in ((c, Z0 + 2.6), (d, Z1 - 2.6)): lace((a + (b - a) * t, y + 1.6, z), (a + (b - a) * (t + 0.02), y + 1.2, z2))
    for t in np.linspace(0.1, 0.9, 6): lace((a, y + 1.6, c + (d - c) * t), (W / 2 - 2.6, y + 1.4, c + (d - c) * (t + 0.03)))
    m.add(cloth((b - 2, y - 1.0, c), (-(W / 2 + b - 5), 0, 0), (0, 0, d - c), 'mat', 0.5, seed + 51, 4, 6)); m.add(papers(rng, -W / 2 + 4, b - 3, Z0 + 8, Z1 - 8, y + 0.4, 6, seed + 50)); m.add(table_map((-18.0, 88.0, 40.75), seed + 60))
    return m


def t_signals(seed=851):
    """the signals corner: a bamboo table with the switchboard, a telephone, two sets, tea; log stools, a wire drum; the pennant on the
    earth over it (WALL model)"""
    m = geo.Mesh(); p = geo.frame(seed=seed); y0 = 18.0; zt = 27.0; imgs = {}
    for s in (-1, 1):
        for y in (y0 + 3, y0 + 33): m.add(pole((s * 48, y, 0), (s * 48, y, zt - 1), 2.0, seed + s * 3 + int(y))); m.add(lash((s * 48, y, zt - 3), (0, 0, 1), 2.8, seed + s, 3))
        m.add(pole((s * 48, y0, zt - 3), (s * 48, y0 + 36, zt - 3), 1.7, seed + s))
    for y in (y0 + 3, y0 + 33): m.add(pole((-54, y, 9), (54, y, 9), 1.5, seed + 9 + int(y)))
    for k, y in enumerate(np.arange(y0, y0 + 37, 3.3)): m.add(pole((-56 + (k % 3), y, zt), (56 - (k % 2) * 2, y, zt), 1.65, seed + 20 + k, 6, n=2, wob=0.2))
    zt += 1.6
    for k, (x, w, h, d) in enumerate(((-34, 26, 15, 14), (30, 22, 17, 12))):
        imgs['dial%d' % k] = dial_img(seed + k); m.add(radio(w, h, d, seed + 30 + k, 'dial%d' % k, 'soviet').transform(None, (x, y0 + 4, zt)))
    m.add(MG.box(-9, y0 + 6, zt, 9, y0 + 18, zt + 11, 'wood_g', geo.frame(seed=seed + 1, grain=0), r=0.4))             # the switchboard: jacks and cords
    for i in range(5):
        for j in range(2): m.add(MG.cyl((-6.4 + i * 3.2, y0 + 18, zt + 4 + j * 3.6), (-6.4 + i * 3.2, y0 + 18.9, zt + 4 + j * 3.6), 0.6, 'brass', p, sides=6))
    for i in range(3): m.add(cable([(-6 + i * 4, y0 + 18.8, zt + 7.6 - 3.6 * (i % 2)), (-5 + i * 4, y0 + 23, zt + 3), (-3 + i * 3, y0 + 21, zt + 0.6)], 0.28, seed=seed + i, sides=4))
    m.add(handset((-16, y0 + 29, zt), 20, seed)); m.add(MG.box(6, y0 + 23, zt, 18, y0 + 31, zt + 0.9, 'paper', geo.frame(seed=seed + 2), r=0.1))
    pot = geo.lathe([(0, 0), (3.6, 0), (4.6, 2.2), (4.2, 5.2), (2.4, 6.8), (2.2, 7.2), (0.7, 7.6), (0.7, 8.4), (0, 8.6)], sides=12, mat='enamel_b', part=p)
    pot.add(geo.tube([(4.0, 0, 3), (6.4, 0, 5), (7.4, 0, 6.8)], [1.0, 0.7, 0.5], sides=6, mat='enamel_b', part=p)); m.add(pot.transform(geo.rot('z', 200), (47, y0 + 25, zt)))
    for k in range(3): m.add(geo.lathe([(0, 0), (1.2, 0), (1.7, 2.2), (1.5, 2.2), (0, 1.3)], sides=8, mat='enamel', part=p).transform(None, (36 - k * 5, y0 + 28 + k % 2 * 2, zt)))
    for x, k in ((-14, 1), (28, 2)): m.add(log((x, y0 + 54, 0), (x, y0 + 54, 14), 7.0, seed + 60 + k, 0.1))
    m.add(geo.lathe([(3, -5.5), (7.4, -5.5), (7.6, 0), (7.4, 5.5), (3, 5.5)], sides=14, mat='rubber', part=p).transform(geo.rot('y', 90), (-66, y0 + 30, 9)))   # the drum of field wire
    for s in (-1, 1): m.add(MG.lathe_x([(0, 0), (9, 0), (9, 1.0), (0, 1.0)], 'wood', sides=16, part=geo.frame(seed=seed + 7), x0=-66.5 + s * 6.4).transform(None, (0, y0 + 30, 9)))
    for k in range(3):
        m.add(cable([(-28 + k * 12, y0 + 5, zt + 8), (-26 + k * 10, 15, zt + 10), (-22 + k * 7, 15, 80), (-20 + k * 7, 17.5, 110), (-16 + k * 6, 17.5, 126), (-10 + k * 5, 11, 220), (-6 + k * 4, 14, H - 20)], 0.42, seed=seed + 70 + k))
    m.add(pole((-52, 15, 236), (44, 15, 237), 1.8, seed + 80)); m.add(cloth((42, 16.0, 172), (-92, 0, 0), (0, 0, 63), 'pennant', 2.6, seed + 81, 12, 8))
    for x in (-46, -4, 38): m.add(lash((x, 15, 236.4), (1, 0, 0), 2.2, seed + 82, 2))
    return m, imgs


def t_hammock(seed=861):
    """a hammock slung between two wall posts, a blanket in it, a pack, a helmet and sandals under it (WALL model; the posts 208 apart)"""
    m = geo.Mesh(); X = 78.0; s, t = np.meshgrid(np.linspace(0, 1, 17), np.linspace(-1, 1, 7), indexing='ij')
    w = 13.5 * np.sin(np.pi * np.clip(s, 0.02, 0.98)) ** 0.45; f = fbm(s * 6 + seed, t * 2, 0.0, 3, seed=61)
    P = np.stack([(s * 2 - 1) * X, 34 + t * w, 76 - 42 * (1 - (2 * s - 1) ** 2) + 10 * t ** 2 * np.sin(np.pi * s) + 1.2 * f], -1)
    m.add(MG.sheet(P, 'canvas_g', geo.frame(seed=seed)))
    q = P[4:11].copy(); q[..., 2] += 2.4 + 2.0 * fbm(s * 9, t * 4, 3.0, 3, seed=62)[4:11]; m.add(MG.sheet(q, 'blanket', geo.frame(seed=seed + 1)))
    for sx in (-1, 1):
        m.add(geo.tube([(sx * X, 34, 76), (sx * 90, 25, 88), (sx * 103, 16, 100)], 0.6, sides=5, mat='rope', part=geo.frame(seed=seed), caps=False)); m.add(lash((sx * 104, 11, 100), (0, 0, 1), 8.4, seed + sx, 4))
    m.add(PB.rucksack(0, seed + 5).transform(geo.rot('z', 170), (-46, 26, 0))); m.add(pith(seed + 6).transform(geo.rot('x', 6), (-20, 27, 0.8))); m.add(woven((38, 34, 0.9), 64, 30, seed + 9, 4))
    for k in range(2): m.add(geo.rbox(4, 10.5, 1.4, r=0.6, seg=1, mat='rubber', part=geo.frame(seed=seed + k)).transform(geo.rot('z', 6 - k * 9), (-2 + k * 6, 46, 0.8)))
    return m


def pith(seed):
    """a PAVN sun helmet standing on its brim"""
    p = geo.frame(seed=seed); oval = np.array([1.0, 1.12, 1.0])
    m = geo.lathe([(8.4, 0.0), (7.2, 0.9), (5.6, 1.6), (5.4, 3.0), (4.5, 5.0), (2.6, 6.3), (0.9, 6.7), (0.8, 7.3), (0, 7.4)], sides=11, mat='canvas_o', part=p)
    m.add(geo.lathe([(5.72, 1.7), (5.60, 2.7)], sides=11, mat='rubber', part=p)); m.add(inside([(8.4, 0), (5.2, 0.8), (3.6, 4.2), (0, 5.4)], 9, 'canvas_g', p)); m.V = m.V * oval
    return m


def hat(seed):
    """a conical palm-leaf hat"""
    p = geo.frame(seed=seed); m = geo.lathe([(10.5, 0), (7.0, 2.9), (3.5, 5.6), (0, 8.2)], sides=12, mat='palm', part=p)
    return m.add(inside([(10.4, -0.1), (3.4, 5.2), (0, 7.8)], 12, 'palm', p))


def t_pegs(seed=871):
    """a pole on the matting with the section's things: sun helmets, hats, rice rolls, canteens, chest rigs (WALL model)"""
    m = geo.Mesh(); p = geo.frame(seed=seed); rng = _r(seed); y = T0 + 7.0; zb = 101.0; H_ = geo.rot('x', -78); x = -76.0
    m.add(pole((-88, y, zb), (88, y, zb + 1), 2.4, seed))
    for q in (-60, 0, 58): m.add(lash((q, y - 1, zb + 0.5), (1, 0, 0), 3.6, seed + q, 3))
    for k, it in enumerate(('p', 'r', 'p', 'v', 'h', 'r', 'p', 'c', 'h', 'v')):
        if it == 'p': m.add(pith(seed + k).transform(H_ @ geo.rot('z', rng.uniform(0, 360)), (x, y + 2.5, zb - 3)))
        elif it == 'h': m.add(hat(seed + k).transform(H_, (x, y + 2.6, zb - 6)))
        elif it == 'r':
            m.add(geo.tube(sag((x - 3, y + 3.5, zb), (x + 3, y + 4.5, zb), 27 + rng.uniform(-3, 3), 14), [2.0 + 0.5 * (j % 3 != 0) for j in range(15)], sides=7, mat='rice', part=geo.frame(seed=seed + k), caps=False))
        elif it == 'v':
            for j in range(3): m.add(geo.rbox(5.4, 3.4, 9.0, r=1.0, seg=1, mat='canvas_o', part=geo.frame(seed=seed + k + j), center=(x - 5.8 + j * 5.8, y + 4.0, zb - 17)))
            for s in (-1, 1): m.add(geo.tube([(x + s * 6, y + 4, zb - 13), (x + s * 3, y + 4, zb - 4), (x, y + 2.6, zb + 2)], 0.7, sides=4, mat='canvas_o', part=p, caps=False))
        else:
            m.add(geo.tube(sag((x - 1, y + 3, zb), (x + 1, y + 4, zb), 12, 8), 0.5, sides=4, mat='canvas_o', part=p, caps=False)); m.add(geo.rbox(7.4, 4.0, 9.4, r=1.9, seg=2, mat='soviet', part=p, center=(x, y + 4.0, zb - 16)))
        x += 16.8
    return m


def sack(c, yaw, seed, L=34.0, W=20.0, Hh=11.0):
    """a filled rice sack lying down (a big bag on plain hessian)"""
    q, _ = SB.bag(L, W, Hh, seed=seed, lod=0, quad=0)
    for ch in q.charts: ch['mat'] = 'sack'
    return q.transform(geo.rot('z', yaw), (c[0], c[1], c[2] + Hh / 2 - 0.8))


def t_crate(c, yaw, seed, L=44.0, W=17.0, Hh=13.0):
    """a long ammunition box: boards, battens, rope beckets"""
    m = geo.Mesh(); p = geo.frame(seed=seed)
    for s in (-1, 1):
        m.add(board((0, s * (W / 2 - 0.6), Hh / 2), L, Hh, 1.2, FLAT_X, seed + s, 'wood_g')); m.add(board((s * (L / 2 - 0.6), 0, Hh / 2), W - 2.4, Hh, 1.2, geo.rot('z', 90) @ FLAT_X, seed + 3 + s, 'wood_g'))
        m.add(geo.tube([(s * L / 2, -4, Hh * 0.7), (s * (L / 2 + 2.2), -2, Hh * 0.45), (s * (L / 2 + 2.2), 2, Hh * 0.45), (s * L / 2, 4, Hh * 0.7)], 0.5, sides=5, mat='rope', part=p, caps=False))
    m.add(board((0, 0, Hh), L + 0.8, W + 0.8, 1.4, None, seed + 7, 'wood_g'))
    for x in (-L * 0.32, L * 0.32):
        for s in (-1, 1): m.add(board((x, s * (W / 2 + 0.6), Hh / 2), Hh, 3.2, 1.2, UPF, seed + 9 + s, 'wood_g'))
        m.add(board((x, 0, Hh + 1.2), W + 2.4, 3.2, 1.2, geo.rot('z', 90), seed + 12, 'wood_g'))
    return m.transform(geo.rot('z', yaw), c)


def t_stack(seed=881):
    """stores against the wall: long crates two and three high on poles, rice sacks, hoes, a rolled-out mat on top (WALL model)"""
    m = geo.Mesh(); rng = _r(seed); p = geo.frame(seed=seed)
    for y in (22, 40): m.add(pole((-76, y, 1.8), (18, y, 1.8), 1.9, seed + y))
    for k, (x, y, z) in enumerate(((-52, 22, 3.6), (-52, 40, 3.6), (-5, 22, 3.6), (-5, 40, 3.6), (-50, 23, 19.4), (-50, 41, 19.4), (-4, 24, 19.4), (-48, 28, 35.2))): m.add(t_crate((x, y, z), rng.uniform(-3, 3), seed + 20 * k))
    for k, (x, y, z, a) in enumerate(((42, 24, 0, 4), (44, 45, 0, -8), (43, 34, 10.2, 84), (66, 30, 0, 82), (46, 26, 20.2, 6), (-3, 42, 19.4, 12), (0, 24, 35.6, 176))): m.add(sack((x, y, z), a, seed + 300 + k))
    for k, x in enumerate((74, 84)): m.add(hoe((x, 21.0, 0.4), (x + 1.5, T0 + 3.2, 68 - 5 * k), seed + 40 + k))
    m.add(woven((-50, 30, 50.6), 50, 24, seed + 9, 3))
    return m


def t_shelf(seed=891):
    """the stores rack: lashed poles and three slatted shelves with jars, baskets, sacks, rolled mats, tins and a drum of oil (WALL model,
    168 long, 90 high)"""
    m = geo.Mesh(); rng = _r(seed); p = geo.frame(seed=seed); y0 = 17.0; D = 27.0; Z = (8.0, 40.0, 68.0)
    for x in (-80, 0, 80):
        for y in (y0 + 1, y0 + D):
            m.add(pole((x, y, 0), (x + rng.uniform(-1.5, 1.5), y, 90 + rng.uniform(0, 9)), 2.6, seed + x + int(y)))
            for z in Z: m.add(lash((x, y, z - 1.5), (0, 0, 1), 3.5, seed + x, 3))
        for z in Z: m.add(pole((x + 3.4, y0 - 3, z - 2.4), (x + 3.4, y0 + D + 4, z - 2.4), 1.9, seed + 7 + x + int(z)))
    for z in Z:
        for k in range(7): m.add(pole((-86 + rng.uniform(-2, 2), y0 + 2.4 + k * 3.9, z), (86 + rng.uniform(-2, 2), y0 + 2.4 + k * 3.9, z), 1.8, seed + 30 + k + int(z), 6, n=2, wob=0.2))
    m.add(pole((-76, y0 - 2.4, 12), (-4, y0 - 2.4, 66), 2.0, seed + 60))
    def jar(x, z, h, r, mat='glaze'):
        s = int(rng.randint(1 << 16)); m.add(geo.lathe([(0, 0), (r * 0.62, 0), (r * 0.94, h * 0.3), (r, h * 0.52), (r * 0.82, h * 0.78), (r * 0.52, h * 0.9), (r * 0.6, h), (r * 0.48, h), (r * 0.42, h * 0.9), (0, h * 0.86)], sides=11, mat=mat, part=geo.frame(seed=s)).transform(None, (x + r, y0 + D / 2 + rng.uniform(-2, 2), z)))
        return 2 * r
    def put(x, z, it):
        yc = y0 + D / 2; s = int(rng.randint(1 << 16)); a = rng.uniform(-7, 7)
        if it == 'jar': return jar(x, z, 20, 8.5)
        if it == 'jars': return jar(x, z, 13, 5.4) + jar(x + 11.6, z, 11, 4.8) + 0.8
        if it == 'sack': m.add(sack((x + 16, yc, z), a, s, 32, 19, 10.5)); return 32.0
        if it == 'sack2': m.add(sack((x + 16, yc, z), a, s, 32, 19, 10.5)); m.add(sack((x + 16, yc, z + 9.0), -a, s + 1, 30, 18, 10.0)); return 32.0
        if it == 'basket':
            m.add(geo.lathe([(0, 0), (8.4, 0), (10.6, 7), (11.6, 11.6), (12.2, 12.2), (11.2, 12.4), (9.6, 9.6), (0, 9.4)], sides=16, mat='mat', part=geo.frame(seed=s)).transform(None, (x + 12, yc, z))); return 24.5
        if it == 'mats':
            for k, (q, h) in enumerate(((yc - 5, 3.6), (yc + 4, 3.8), (yc - 0.5, 10.4))): m.add(geo.tube([(x, q, z + h), (x + 19, q + 0.5, z + h - 0.3), (x + 38, q, z + h)], 3.7, sides=10, mat='mat', part=geo.frame(seed=s + k)))
            return 39.0
        if it == 'tin': m.add(MG.box(x, yc - 5, z, x + 9, yc + 5, z + 13, 'tin', geo.frame(seed=s), r=0.5)); return 10.0
        if it == 'crate': m.add(t_crate((x + 22.5, yc, z), a * 0.3, s, 42.0, 17.0, 13.0)); return 46.0
        if it == 'pith': m.add(pith(s).transform(None, (x + 8.5, yc, z))); return 17.5
        return 10.0
    for z, row in zip((9.8, 41.8, 69.8), (('crate', 'sack2', 'jar', 'jar', 'tin', 'tin', 'jar'), ('jars', 'basket', 'mats', 'tin', 'tin', 'jars', 'basket'), ('sack', 'pith', 'basket', 'mats', 'jars', 'pith'))):
        x = -77.0
        for it in row:
            if x > 58: break
            x += put(x, z, it) + rng.uniform(0.6, 4.0)
    return m


# ---------------------------------------------------------------- both: the middle of the room (fix round 23 Dec 2026: "briefing rooms bare in the middle")
# A terrain model of the valley to brief over, in front of the first row, and rough benches in the gaps between the spawn rows. ROOM models,
# non-solid like the rest: the 32 spawns stand at x +-80 .. +-560, room y 176 / 264 / 352 / 440, a 32 u hull each; the benches (14 u deep, on the
# rows' middle lines, between the columns) stay 20 u clear of every hull, and the columns' lanes stay open to walk through
SAND = (0.0, 610.0, 176.0, 116.0)            # the valley model: its middle (room x, y), its size
SAND_MAP = (5200.0, 4300.0)                  # half size of the map it shows


def _valley_xy(x, y, z0=0.0):
    """a point of the map -> on the model (room model coordinates), z from the ground there"""
    import layout as L
    h = float(L.height(np.array([x]), np.array([y]))[0]); cx, cy, W, D = SAND
    return np.array([cx + x / SAND_MAP[0] * W / 2, cy - HY + y / SAND_MAP[1] * D / 2, z0 + _valley_z(h)])


def _valley_z(h): return np.clip((np.maximum(h, -34.0) + 34.0) / 52.0, 0.0, 15.0)


def valley(z0, seed, nx=56, ny=38):
    """the ground of the map at 1 : 59, three times its height, and the fall to the box's edges"""
    import layout as L
    cx, cy, W, D = SAND; u, v = np.meshgrid(np.linspace(-1, 1, nx + 1), np.linspace(-1, 1, ny + 1), indexing='ij')
    h = L.height((u * SAND_MAP[0]).ravel(), (v * SAND_MAP[1]).ravel()).reshape(u.shape)
    P = np.stack([cx + u * W / 2, cy - HY + v * D / 2, z0 + _valley_z(h) + 0.25 * fbm(u * 21, v * 15, 0.3, 2, seed=seed)], -1)
    return geo.surface(P, 'relief', geo.frame(seed=seed))


def _relief(c):
    """the model's paint: damp sand and earth by height, moss for the jungle, the river in blue, the roads scratched in"""
    import layout as L
    cx, cy, W, D = SAND; x = (c.P[:, 0] - cx) / (W / 2) * SAND_MAP[0]; y = (c.P[:, 1] - cy + HY) / (D / 2) * SAND_MAP[1]; h = L.height(x, y); n = fbm(x / 420.0, y / 420.0, 0.0, 4, seed=51); f = fbm(x / 60.0, y / 60.0, 1.0, 3, seed=52)
    t = np.clip((h - 40.0) / 520.0, 0, 1)[:, None]; col = np.array([0.40, 0.31, 0.19]) * (1 - t) + np.array([0.50, 0.42, 0.29]) * t; g = np.clip(0.5 + 1.6 * n, 0, 1)[:, None] * np.clip((h - 34.0) / 30.0, 0, 1)[:, None]
    col = col * (1 - 0.62 * g) + np.array([0.17, 0.24, 0.10]) * 0.62 * g; d, hw = L.road_dist(x, y); r = np.clip(1.6 - d / 62.0, 0, 1)[:, None]; col = col * (1 - 0.7 * r) + np.array([0.56, 0.48, 0.34]) * 0.7 * r
    w = np.clip((L.WATER_Z + 14.0 - h) / 12.0, 0, 1)[:, None] * (x > L.FALL_X)[:, None]; col = col * (1 - w) + np.array([0.10, 0.22, 0.30]) * w
    k = np.abs(np.mod(h + 40.0, 160.0) - 80.0) > 76.5; col = np.where(k[:, None] & (h > 60.0)[:, None], col * 0.72, col)                 # the layers it was built up in
    return dict(color=np.clip(col * (1 + 0.16 * f)[:, None] * (0.6 + 0.4 * np.clip(c.ao, 0, 1))[:, None], 0.01, 1).astype(np.float32), rough=np.where(w[:, 0] > 0.5, 0.25, 0.92).astype(np.float32), height=0.06 * f)


def markers(z0, seed, own, foe, pin):
    """what the briefer has put on the model: a pennant on each flag's place, blocks for the two bases, cords for the plan"""
    import layout as L
    m = geo.Mesh(); p = geo.frame(seed=seed); r = _r(seed)
    for k, (l_, nm, c) in enumerate(L.FLAGS):
        q = _valley_xy(c[0], c[1], z0); hgt = 9.0 + r.uniform(-0.8, 0.8); m.add(geo.tube([q - [0, 0, 1], q + [r.uniform(-.3, .3), r.uniform(-.3, .3), hgt]], 0.16, sides=5, mat=pin, part=p))
        a = q + [0, 0, hgt - 2.6]; m.add(cloth(a, (4.2, 0.6, -0.4), (0, 0, 2.5), 'pennant_w', 0.15, seed + k, 3, 1))
    for (bx, by), mat in ((L.CT_BASE, own if own == 'blue' else foe), (L.T_BASE, own if own == 'red' else foe)):
        for k, (dx, dy) in enumerate(((0, 0), (520, -330), (-430, 380), (160, 700))): q = _valley_xy(bx + dx, by + dy, z0); m.add(MG.box(q[0] - 1.3, q[1] - .8, q[2] - .6, q[0] + 1.3, q[1] + .8, q[2] + 1.1, mat, p, r=0.12))
    F = {l_.upper(): c for l_, _, c in L.FLAGS}; B = L.CT_BASE if own == 'blue' else L.T_BASE
    for t in 'CB' if own == 'red' else 'DE':
        if t not in F: continue
        a, b = np.array(B[:2], float), np.array(F[t][:2], float); s = np.linspace(0.06, 0.94, 9); w = a[None] + (b - a)[None] * s[:, None] + np.array([-(b - a)[1], (b - a)[0]])[None] * (0.10 * np.sin(np.pi * s))[:, None]
        m.add(cable([_valley_xy(x, y, z0) + [0, 0, 0.5] for x, y in w], 0.26, mat=own, seed=seed))
    return m


BENCHES = {'ct': ((220.0, (-480, -160, 160, 320)), (308.0, (-320, 0, 480)), (396.0, (-480, -160, 0, 320))), 't': ((220.0, (-320, 0, 320, 480)), (308.0, (-480, -160, 160)), (396.0, (-320, 0, 160, 480)))}


def ct_middle(seed=791):
    """the sand table: a plank box on ammo crates, the valley in it; pointer, papers, a lamp-lit crate for the briefer; plank benches on crates (ROOM model)"""
    m = geo.Mesh(); r = _r(seed); p = geo.frame(seed=seed); imgs = {}; cx, cy, W, D = SAND; cy -= HY; zt = 29.0
    for sx in (-1, 1):
        for sy in (-1, 1): m.add(us_crate((cx + sx * (W / 2 - 24), cy + sy * (D / 2 - 14), 0.0), r.uniform(-3, 3), seed + sx + 3 * sy, imgs)); m.add(us_crate((cx + sx * (W / 2 - 23), cy + sy * (D / 2 - 13.5), 14.1), r.uniform(-3, 3), seed + 9 + sx + 3 * sy, imgs))
    for k in range(9): m.add(board((cx, cy - D / 2 + 6.5 + k * 12.9, zt), W + 4, 12.6, 1.8, None, seed + 20 + k))
    for s in (-1, 1):
        m.add(board((cx, cy + s * (D / 2 + 1.1), zt + 5.6), W + 8, 9.6, 2.2, FLAT_X, seed + 40 + s, 'timber')); m.add(board((cx + s * (W / 2 + 1.1), cy, zt + 5.6), D, 9.6, 2.2, geo.rot('z', 90) @ FLAT_X, seed + 44 + s, 'timber'))
    m.add(valley(zt + 2.4, seed)); m.add(markers(zt + 2.4, seed + 1, 'blue', 'red', 'gunsteel'))
    m.add(geo.tube([(cx + 40, cy - 52, zt + 11.2), (cx + 96, cy - 66, zt + 11.6)], 0.5, sides=6, mat='wood_g', part=p))                                   # the pointer, left across the corner
    m.add(us_crate((cx - 128, cy + 20, 0), 84, seed + 60, imgs)); m.add(us_crate((cx - 127, cy + 21, 14.1), 90, seed + 61, imgs)); m.add(us_crate((cx - 129, cy + 20, 28.2), 87, seed + 62, imgs))
    m.add(MG.box(cx - 134, cy + 8, 42.3, cx - 124, cy + 21, 43.0, 'paper', geo.frame(seed=seed + 5), r=0.1)); m.add(mug((cx - 130, cy + 30, 42.3), 7)); m.add(helmet(seed + 70).transform(geo.rot('z', 40), (cx + 122, cy - 20, 20.0)))
    m.add(us_crate((cx + 122, cy - 20, 0), 92, seed + 63, imgs)); m.add(chair(seed + 71).transform(geo.rot('z', 200), (cx + 118, cy + 36, 0)))
    for y, xs in BENCHES['ct']:
        for k, x in enumerate(xs):
            for s in (-1, 1): m.add(us_crate((x + s * 30, y - HY, 0), 90 + r.uniform(-4, 4), seed + 80 + int(x) + int(y) + s, imgs))
            m.add(board((x + r.uniform(-1, 1), y - HY, 15.1), 104, 12.5, 2.0, geo.rot('z', r.uniform(-1, 1)), seed + 120 + int(x) + int(y)))
    return m, imgs


def t_middle(seed=897):
    """the valley built up in damp earth on the floor inside a frame of bamboo, a lantern on a crate beside it; low benches of split logs, mats to sit on (ROOM model)"""
    m = geo.Mesh(); r = _r(seed); p = geo.frame(seed=seed); cx, cy, W, D = SAND; cy -= HY; z = 5.0
    for lv in range(2):
        for s in (-1, 1):
            m.add(pole((cx - W / 2 - 9, cy + s * (D / 2 + 1.6), 2.3 + 4.3 * lv), (cx + W / 2 + 9, cy + s * (D / 2 + 1.6), 2.4 + 4.3 * lv), 2.3, seed + 10 * lv + s, 8)); m.add(pole((cx + s * (W / 2 + 1.6), cy - D / 2 - 8, 3.4 + 4.3 * lv), (cx + s * (W / 2 + 1.6), cy + D / 2 + 8, 3.3 + 4.3 * lv), 2.1, seed + 20 + 10 * lv + s, 8))
    for sx in (-1, 1):
        for sy in (-1, 1): m.add(pole((cx + sx * (W / 2 + 4.6), cy + sy * (D / 2 + 4.6), 0), (cx + sx * (W / 2 + 4.6), cy + sy * (D / 2 + 4.6), 15), 1.7, seed + 40 + sx + 3 * sy, 7)); m.add(lash((cx + sx * (W / 2 + 3.4), cy + sy * (D / 2 + 3.2), 5.4), (0, 0, 1), 3.9, seed + 50 + sx + 3 * sy, 3))
    m.add(valley(z - 1.0, seed)); m.add(markers(z - 1.0, seed + 1, 'red', 'blue', 'bamboo')); m.add(pole((cx + 66, cy - D / 2 - 5, 9.4), (cx + 118, cy - D / 2 - 26, 1.4), 0.9, seed + 60, 6))
    m.add(t_crate((cx - W / 2 - 34, cy + 18, 0), 80, seed + 61)); m.add(lantern((cx - W / 2 - 34, cy + 24, 23.2), 24.0, seed + 62)); m.add(MG.box(cx - W / 2 - 40, cy + 2, 14.4, cx - W / 2 - 30, cy + 14, 15.0, 'paper', geo.frame(seed=seed + 5), r=0.1))
    m.add(pith(seed + 63).transform(geo.rot('z', 30), (cx + W / 2 + 36, cy + 6, 13.4))); m.add(log((cx + W / 2 + 36, cy + 6, 0), (cx + W / 2 + 36, cy + 6, 13.2), 8.6, seed + 64, 0.2)); m.add(log((cx + W / 2 + 40, cy - 34, 0), (cx + W / 2 + 40, cy - 34, 12.6), 7.8, seed + 65, 0.2))
    for k, (x, y, a) in enumerate(((-70, -104, 3), (4, -112, -4), (82, -106, 2))): m.add(woven((cx + x, cy + y + 24, 0.2), 52, 24, seed + 70 + k, a))
    for y, xs in BENCHES['t']:
        for k, x in enumerate(xs):
            for s in (-1, 1): m.add(log((x + s * 34, y - HY - 6.5, 4.6), (x + s * 34, y - HY + 6.5, 4.6), 4.4, seed + 80 + int(x) + int(y) + s, 0.2))
            for o in (-3.9, 0.0, 3.9): m.add(pole((x - 52 + r.uniform(-2, 2), y - HY + o, 10.9), (x + 52 + r.uniform(-2, 2), y - HY + o, 10.9), 1.9, seed + 120 + int(x) + int(y) + int(o * 3), 7, n=2, wob=0.15))
    return m


# ---------------------------------------------------------------- pictures and materials
REL = 'materials/mv/lobby'


def _lit(outdir, name, im, rough=0.85, comment=''):
    """one picture as a plain lit csgo_complex material (materials/mv/lobby/<name>.vmat)"""
    d = os.path.join(outdir, REL); os.makedirs(d, exist_ok=True); im.convert('RGB').save(os.path.join(d, name + '_color.png'))
    open(os.path.join(d, name + '.vmat'), 'w', newline='\n').write(
        '// mg_monsoon %s (p_lobby.py, AI-generated)\nLayer0\n{\n\tshader "csgo_complex.vfx"\n\tF_SPECULAR 1\n\tTextureColor "%s/%s_color.png"\n'
        '\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n\tg_flMetalness "0.000"\n\tTextureRoughness "[%.3f %.3f %.3f 0.000000]"\n}\n' % (comment or name, REL, name, rough, rough, rough))


def _board_img(outdir):
    """the operations map: board.png of this output or the project's; without either a fresh render from the layout"""
    for r in (outdir, PP.PROJECT_ADDON):
        q = os.path.join(r, 'panorama/images/custom_game/mv/board.png')
        if os.path.isfile(q): return Image.open(q).convert('RGBA')
    import render_board as RB, make_radar as R
    return R.render_topo(R.View(-RB.BOARD_EXT, RB.BOARD_EXT, 2 * RB.BOARD_EXT / RB.BOARD_TEX, RB.BOARD_TEX, RB.BOARD_TEX), ss=2, label_scale=1.75, age=0.8).convert('RGBA')


def _fold(im, seed, warm, dirt=0.16):
    """folds, stains and a tone over a map sheet"""
    a = np.asarray(im.convert('RGB'), np.float32) / 255.0; h, w = a.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]
    k = 1 - dirt * np.clip(fbm(xx / 170.0, yy / 170.0, seed * 1.0, 4, seed=seed) + 0.35, 0, 1)
    for f in (0.25, 0.5, 0.75): k = k * (1 - 0.13 * np.exp(-((xx - w * f) / 2.2) ** 2) + 0.05 * np.exp(-((xx - w * f - 5) / 3.0) ** 2))
    for f in (1 / 3, 2 / 3): k = k * (1 - 0.13 * np.exp(-((yy - h * f) / 2.2) ** 2))
    return Image.fromarray(((a * k[..., None] * np.asarray(warm, np.float32)).clip(0, 1) * 255).astype(np.uint8))


def _map(outdir, side):
    """the operations map with the side's own plan drawn on it (positions from layout.py)"""
    import render_board as RB, layout as L
    im = _board_img(outdir).resize((1280, 1280)); F = {l.upper(): c for l, _, c in L.FLAGS}; C, T_ = L.CT_BASE, L.T_BASE; red, blue = (188, 34, 26), (24, 62, 170)
    def arrow(pts, col, w): RB.grease(im, [((x + 6400.0) / 12800.0 * 1280, (6400.0 - y) / 12800.0 * 1280) for x, y in pts], col, w)
    if side == 'ct':
        arrow([(C[0] - 700, C[1] + 500), (1900, -1500), (F['D'][0] - 300, F['D'][1] - 900)], blue, 11); arrow([(C[0] - 900, C[1] + 100), (1500, -3000), (F['E'][0] + 420, F['E'][1] - 200)], blue, 11)
        arrow([(C[0] - 1000, C[1] - 500), (400, -3500), (F['A'][0] + 700, F['A'][1] - 600)], blue, 9); arrow([(T_[0] + 1300, T_[1] - 300), (-1800, 2000), (F['C'][0] - 560, F['C'][1] + 60)], red, 9)
        RB.stamp(im, (1010, 1120), 'SITUATION 0600', -5, (150, 34, 28), 34); im = _fold(im, 7, (0.99, 0.97, 0.92)).crop((60, 90, 1240, 1154))         # shown 132 x 119 u
    else:
        a = np.asarray(im.convert('RGB'), np.float32) / 255.0; lum = a.mean(-1, keepdims=True); a = (a * 0.42 + lum * 0.58) * np.array([0.98, 0.86, 0.66]) + np.array([0.02, 0.01, 0.0])
        im = Image.fromarray((np.clip((a - 0.5) * 1.12 + 0.50, 0, 1) * 255).astype(np.uint8)).convert('RGBA')
        arrow([(T_[0] + 1200, T_[1] - 200), (-1700, 2300), (F['C'][0] - 600, F['C'][1] + 100)], red, 16); arrow([(T_[0] + 900, T_[1] - 1100), (-2700, 400), (F['A'][0] + 100, F['A'][1] + 800)], red, 16)
        arrow([(F['C'][0] + 500, F['C'][1] + 100), (1500, 2600), (F['D'][0] - 100, F['D'][1] + 900)], red, 13); arrow([(F['B'][0] + 200, F['B'][1] - 700), (1700, -1300), (C[0] - 1100, C[1] + 700)], red, 13)
        arrow([(C[0] - 900, C[1] + 200), (2000, -2100), (F['E'][0] + 500, F['E'][1] + 150)], blue, 9); im = _fold(im, 9, (0.96, 0.92, 0.82), 0.26).crop((60, 90, 1240, 1048))   # shown 140 x 114 u
    return im.resize((1024, int(round(1024 * im.size[1] / im.size[0] / 4)) * 4), Image.LANCZOS)


def _chalk(outdir):
    """the status board: chalked columns on black"""
    W, H_ = 1024, 580; im = Image.new('L', (W, H_), 0); d = ImageDraw.Draw(im); names = ['segoepr.ttf', 'comic.ttf', 'arialbd.ttf', 'DejaVuSans.ttf']; f, fs = MG.font(names, 44), MG.font(names, 34)
    d.text((40, 8), 'FSB STATUS', fill=235, font=f); d.text((600, 18), 'WX: RAIN  CEIL 300', fill=200, font=fs); d.line((30, 88, W - 30, 90), fill=220, width=4)
    for i, r in enumerate([('ELEMENT', 'NET', 'STATUS'), ('GUNS', '41.35', '2 UP'), ('SLICK 1', '38.70', 'READY'), ('SLICK 2', '38.70', 'MAINT'), ('DUSTOFF', '45.10', 'ON CALL'), ('AMMO', '-', 'GREEN')]):
        for x, t in zip((44, 430, 690), r): d.text((x, 100 + i * 78), t, fill=230 if i else 190, font=fs)
        if i < 5: d.line((34, 168 + i * 78, W - 34, 167 + i * 78 + (i % 2) * 2), fill=110, width=2)
    for x in (410, 668): d.line((x, 96, x + 2, H_ - 24), fill=120, width=3)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255.0; yy, xx = np.mgrid[0:H_, 0:W]
    v = np.clip(a * (0.72 + 0.6 * fbm(xx / 3.0, yy / 3.0, 1.0, 2, seed=5)), 0, 1)[..., None]
    base = np.array([0.075, 0.085, 0.08]) + (0.045 * np.clip(fbm(xx / 220.0, yy / 60.0, 2.0, 4, seed=6) + 0.4, 0, 1))[..., None]
    return Image.fromarray((np.clip(base * (1 - v) + v * np.array([0.80, 0.80, 0.75]), 0, 1) * 255).astype(np.uint8))


def _pennant(outdir):
    """the unit's red banner with its star, faded and stained"""
    im = Image.new('RGB', (512, 352), (118, 26, 20)); q = [(92 if k % 2 == 0 else 35.4, -np.pi / 2 + k * np.pi / 5) for k in range(10)]
    ImageDraw.Draw(im).polygon([(256 + r * np.cos(a), 176 + r * np.sin(a)) for r, a in q], fill=(186, 146, 50))
    return _fold(im, 13, (0.95, 0.92, 0.88), 0.34)


def _glow(name, rgb, bright):
    def g(outdir):
        import fx_models
        fx_models.emissive(outdir, REL, name, rgb, bright, 'mg_monsoon lobby lamp (p_lobby.py, AI-generated)')
    return g


def _reg(key, fn):
    vm = '%s/%s.vmat' % (REL, key); stock.STOCK.setdefault(key, dict(vmat=vm, mode='uv')); stock.GENERATORS.setdefault(vm, fn)


_reg('lobby_map_ct', lambda o: _lit(o, 'lobby_map_ct', _map(o, 'ct'), 0.5, 'situation map')); _reg('lobby_map_t', lambda o: _lit(o, 'lobby_map_t', _map(o, 't'), 0.92, 'attack map on cloth'))
_reg('lobby_chalk', lambda o: _lit(o, 'lobby_chalk', _chalk(o), 0.8, 'status board')); _reg('lobby_pennant', lambda o: _lit(o, 'lobby_pennant', _pennant(o), 0.95, 'pennant'))
_reg('lobby_bulb', _glow('lobby_bulb', (255, 226, 176), 5.0)); _reg('lobby_flame', _glow('lobby_flame', (255, 186, 96), 3.5))


def _flat(rgb, rough=0.85, var=0.12):
    def f(c):
        n = fbm(c.P[:, 0] * 0.35, c.P[:, 1] * 0.35, c.P[:, 2] * 0.35, 3, seed=33)
        return dict(color=np.clip(np.asarray(rgb, np.float32)[None] * (1 + var * n[:, None]) * (0.55 + 0.45 * np.clip(c.ao, 0, 1))[:, None], 0, 1), rough=np.full(c.n, rough, np.float32), height=0.05 * n)
    return f


def _cv(rgb, st=0.5): return lambda c: S.canvas(c, base=S._c(*rgb), mud_top=0.5, stains=st)


def _paper(c):
    """typed and pencilled sheets: lines of text as dark dashes"""
    x, y = c.S[:, 0], c.S[:, 1]; cw = np.array([q['w'] for q in c.chart_info])[c.chart]; ch = np.array([q['h'] for q in c.chart_info])[c.chart]
    ln = (np.mod(y, 1.25) < 0.42) & (fbm(x * 1.9, np.floor(y / 1.25) * 3.1, 0.0, 2, seed=8) > -0.12) & (x > 0.9) & (y > 1.2) & (x < cw - 1.0) & (y < ch - 1.6)
    col = np.tile(S._c(0.70, 0.66, 0.54), (c.n, 1)) * (0.9 + 0.1 * fbm(x * 0.2, y * 0.2, 0.0, 3, seed=9))[:, None]
    return dict(color=np.where(ln[:, None], col * 0.42, col), rough=np.full(c.n, 0.9, np.float32))


def _sh():
    sh = dict(PV._sh()); sh.update(PP._sh())
    sh.update({'canvas_g': _cv((0.25, 0.26, 0.18)), 'canvas_o': _cv((0.38, 0.35, 0.21)), 'rice': _cv((0.44, 0.42, 0.30), 0.6), 'blanket': _cv((0.33, 0.27, 0.20)), 'mat': PV._wicker,
               'palm': _flat((0.62, 0.52, 0.30), 0.8, 0.22), 'enamel': _flat((0.80, 0.78, 0.70), 0.35, 0.05), 'enamel_b': _flat((0.30, 0.42, 0.44), 0.35),
               'black': _flat((0.012, 0.010, 0.008), 1.0, 0.0), 'paper': _paper, 'carton': _flat((0.40, 0.33, 0.24), 0.9, 0.15), 'tape': _flat((0.50, 0.43, 0.31), 0.5, 0.08),
               'red': _flat((0.55, 0.08, 0.06), 0.5), 'blue': _flat((0.08, 0.14, 0.46), 0.5), 'tin': _flat((0.33, 0.34, 0.31), 0.5, 0.3), 'wood_g': M.wood, 'sack': S.burlap, 'relief': _relief, 'pennant_w': _flat((0.78, 0.74, 0.60), 0.9, 0.08)})
    return sh


def fix_decals(m):
    """geo.Mesh.transform() moves a decal quad but not the picture frame build_prop.decal_shader projects with, so a decal on a part that was
    placed after it was made came out as one flat colour. The frame again from each quad's own corners"""
    for c, ch in enumerate(m.charts):
        if 'decal' not in ch: continue
        f = np.nonzero(m.FC == c)[0]; v = np.unique(m.F[f]); at = lambda a, b: m.V[v[np.argmin(np.abs(m.T[v] - (a, b)).sum(1))]]
        o, u, w = at(0, 0), at(1, 0), at(0, 1); s = np.array([np.linalg.norm(u - o), np.linalg.norm(w - o)]); q = m.parts[int(m.FP[f[0]])]
        q.update(decal_o=o, decal_u=(u - o) / s[0], decal_v=(w - o) / s[1], decal_s=s)
    return m


def _one(fn, size=1024, surface='wood', metal=False, **smap):
    """a lazy spec: LOD0 only, no hull, stock tiling materials for wood, bamboo, bark, rope and bags; the rest on one atlas"""
    def g():
        a = fn(); a, imgs = a if isinstance(a, tuple) else (a, {}); fix_decals(a); used = {c['mat'] for c in a.charts}
        st = {'wood': ['boards_warm', 'boards_dark', 'boards_dark'], 'timber': 'boards_dark', 'wood_g': ['boards_dark', 'boards_warm', 'boards_dark'], 'bark': 'bark', 'bamboo': ['pr_bamboo_old', 'pr_bamboo_old', 'mv_bamboo'],
              'rope': 'rope', 'sack': 'hessian_b', 'bulb': 'lobby_bulb', 'flame': 'lobby_flame', 'chalk': 'lobby_chalk', 'pennant': 'lobby_pennant'}
        st.update(PP._bags_stock()); st.update(smap)
        return dict(lods=[a], single_lod=True, size=size, decal_size=512, ground=None, surface=surface, metal=metal, shaders=_sh(), decal_imgs=imgs, stock={k: v for k, v in st.items() if k in used}, hulls=[])
    return g


BAG_TONES = ['sandbag_tan', 'sandbag_dark', 'sandbag_dark', 'sandbag_tan', 'sandbag_dark', 'sandbag_dark', 'sandbag_tan', 'sandbag_green']      # an old wall: mostly brown, a green one here and there


def specs():
    return {'lobby_ct_bags': _one(ct_bags, 512, 'sand', burlap=BAG_TONES), 'lobby_ct_bags_n': _one(ct_bags_n, 512, 'sand', burlap=BAG_TONES), 'lobby_ct_overhead': _one(ct_overhead, 1024, metal=True), 'lobby_ct_door': _one(ct_door, 512, metal=True),
            'lobby_ct_board': _one(ct_board, 512, map='lobby_map_ct'), 'lobby_ct_commo': _one(ct_commo, 1024, metal=True), 'lobby_ct_pegs': _one(ct_pegs, 1024), 'lobby_ct_stack': _one(ct_stack, 1024, metal=True), 'lobby_ct_shelf': _one(ct_shelf, 1024, metal=True),
            'lobby_t_frame': _one(t_frame, 1024), 'lobby_t_overhead': _one(t_overhead, 1024), 'lobby_t_mouth': _one(t_mouth, 512), 'lobby_t_board': _one(t_board, 1024, map='lobby_map_t'),
            'lobby_t_signals': _one(t_signals, 1024, metal=True), 'lobby_t_hammock': _one(t_hammock, 1024), 'lobby_t_pegs': _one(t_pegs, 1024), 'lobby_t_stack': _one(t_stack, 512), 'lobby_t_shelf': _one(t_shelf, 1024),
            'lobby_ct_middle': _one(ct_middle, 1024, metal=True), 'lobby_t_middle': _one(t_middle, 1024, metal=True)}
