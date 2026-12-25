"""radar_map.py: the minimap picture of mg_monsoon (round 9, skink52: "minimap should be higher quality"). make_radar.py calls it.

What CS2 does with the picture (read from client.dll of 23 Dec 2026, CCSGO_HudRadar::SetMap, and from Valve's own maps):
  - the whole picture is drawn 2.4 x the radar panel wide, times cl_radar_scale, whatever its size in pixels: panel 290 px at 1080p and
    the default cl_radar_scale 0.7 = 487 px for the full 12,800 u, about 26 u per screen pixel. Two thirds of a 1024 picture's pixels never reach the screen,
    so what counts is that nothing in it is smaller than two or three SCREEN pixels, and that it holds no fine noise (a UI picture has one mip: noise crawls);
  - "scale" in the overview is world units per pixel of the real picture (de_debris, de_eldorado: 2048 px, scale 1.94 / 2.07; checked against
    their navs), so a 2048 picture needs half the scale. 2048 is the largest any stock or community map in the game uses.

So everything here is drawn in SCREEN pixels of that default minimap: sp = 26.3 u. Forest, water, paddy, road, ruin, building and earthwork each get their
own flat colour with one light direction and a dark outline; crumbs under about 2 sp are dropped or merged into their neighbour.
Classes come from the generated map's own meshes (make_radar.use_world: WORLD['K']).

25 Dec 2026 (skink52: "minimap labels aren't high def enough to be intelligible"). MEASURED against a screenshot of the running game (1920 x 1080, correlation
0.96 on the labels; one-tap models without the first step reach 0.75-0.85): CS2 first draws the WHOLE picture as small as the minimap panel (248 x 248 px on skink52's
screen), one bilinear tap per pixel, no mips, and then enlarges that 1.68 x (2.4 x cl_radar_scale 0.7) and turns it. So the whole 12,800 u map has 248 pixels there
(1440p: 331), 51.6 u each, whatever the size of the picture; a 1024 picture is read every 4.1 px and a 2048 one every 8.3, and what is thinner is hit or missed.
What cures it, with the lossless one-mip picture of the repo rule: (1) softened to what that grid can hold before it is written (SOFT; a mip chain would do no more:
its 256-px level holds the same); (2) capitals at least 7 of those pixels high, few and heavy; nothing dashed, nothing thinner than one. MV_RADAR_LABELS picks the lettering:
  names    flag letters 21 px, one short name each at 16 px, no dashed rings, no river name;  letters   (default since 25 Dec, skink52's choice) flag letters 27 px alone (the names stand under
  the same letters in the HUD's top bar);  old   the lettering of 24 Dec.
"""
import os, math
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

SP = 12800.0 / 487.0              # world units per screen pixel at 1080p, cl_radar_scale 0.7
LP = 12800.0 / 417.0              # world units per REAL screen pixel of the lettering, measured in CS2 (above)
SOFT = float(os.environ.get('MV_RADAR_SOFT', '1.2'))      # picture softening, sigma in pixels of a 1024 picture
STYLE = os.environ.get('MV_RADAR_LABELS', 'letters')
SHORT = {'a': 'PADDIES', 'b': 'BRIDGE', 'c': 'VILLAGE', 'd': 'TEMPLE', 'e': 'CRASH'}
NONE, STONE, ROCK, BUILD, EARTH, METAL, BRIDGE = 0, 1, 2, 3, 4, 5, 6
COL = {STONE: (206, 200, 184), ROCK: (134, 132, 122), BUILD: (196, 128, 74), EARTH: (190, 164, 112), METAL: (150, 164, 172), BRIDGE: (222, 206, 170)}
EDGE = (22, 24, 20)


def cls_material(m):
    """structure class of a world material"""
    if any(k in m for k in ('overlay', 'decal', 'trim_grime', '/fx/', 'top_grime', 'foliage', 'wires', 'dirt_corner', 'tiretracks')): return NONE
    if 'groundrock' in m: return ROCK
    if 'wood' in m or 'bamboo' in m: return BUILD
    if 'dirt_02' in m or 'ground_bank' in m: return NONE
    if 'ancient' in m or 'stone' in m or 'paver' in m or 'concrete' in m: return STONE
    if 'rusty_metal' in m: return BRIDGE
    return NONE


def cls_model(nm):
    """structure class of a prop by its model's name; NONE = too small or not a landmark"""
    has = lambda *k: any(s in nm for s in k)
    if has('truss', 'bridge'): return BRIDGE
    if has('c123', 'm113', 'm151', 'm35', 'ural', 'gaz69', 'hip_upper', 'hip_tail', 'conex', 'water_trailer', 'zpu4', 'quad50', 'howitzer', 'fuel_bladder', 'pbr'): return METAL
    if has('hooch', 'hut', 'tent', 'school', 'bunker', 'guard_tower', 'latrine', 'pig_pen', 'market_stall', 'checkpoint', 'comm_station', 'camo_net', 'shrine', 'haystack'): return BUILD
    if has('sampan'): return BUILD
    if has('sandbag', 'bamboo_wall', 'bamboo_fence'): return EARTH
    if has('ground_rock', 'river_rock'): return ROCK
    if has('foliage', 'fern', 'yucca', 'roots', 'banyan', 'decotrim', 'surface_deco', 'pottery', 'archaeology', 'candle', 'vines', 'ivy', 'debris_leaves', 'loose_rock'): return NONE
    if has('aztec', 'guardian', 'paving'): return STONE
    return NONE


def _blur(a, sig): return ndimage.gaussian_filter(a.astype(np.float32), sig)


def _solid(m, r, least):
    """a mask at map size: gaps under r px closed, crumbs under `least` px removed, edge smoothed"""
    g = _blur(m, r * 0.5) > 0.42
    lb, n = ndimage.label(g)
    if n:
        sz = np.bincount(lb.ravel()); keep = sz >= least; keep[0] = False; g = keep[lb]
    return g


def _mix(img, col, a):
    c = np.asarray(col, np.float32) / 255.0 if np.ndim(col) == 1 else col
    a = a[..., None] if np.ndim(a) == 2 else a
    return img + (c - img) * a


def draw(R, v, px_out):
    """R = make_radar (its world must be loaded); v = its View at px_out x k pixels; returns (ground picture without marks, marks) as RGB float / RGBA"""
    LY = R.LY; W_ = R.WORLD
    F = R.fields(v); X, Y, Z = F['X'], F['Y'], F['Z']
    s = SP / v.upp                                               # pixels of this raster per screen pixel
    n1 = R.fbm(X / 900.0, Y / 900.0, 0.4, 3, seed=21)[..., None]
    # ------------------------------------------------ ground: grass / mud, lit from the north-west on two scales
    J = F['J']; PW = F['PW']
    img = np.array([0.560, 0.500, 0.360]) + (np.array([0.520, 0.560, 0.350]) - np.array([0.560, 0.500, 0.360])) * PW[..., None]
    img = _mix(img, (166, 168, 104), F['G'] * 0.7)
    img = img * (1.0 + 0.07 * n1)
    Zs = _blur(Z, 0.45 * s); Zl = _blur(Z, 3.0 * s)
    def shade(Zz, zf):
        gy, gx = np.gradient(Zz, v.upp); return R.hillshade(dict(gx=gx, gy=-gy), zf=zf)
    sh = 0.62 * shade(Zs, 1.9) + 0.38 * shade(Zl, 3.2)
    lo, hi = np.percentile(Z, (4, 96)); el = np.clip((Z - lo) / max(hi - lo, 1), 0, 1)[..., None]
    light = np.clip(0.36 + 0.66 * sh, 0.30, 1.30)[..., None] * (0.90 + 0.20 * el)
    img = img * light
    # ------------------------------------------------ forest: one canopy surface built from the crowns the map places
    can = np.zeros(Z.shape, np.float32); jitter = np.random.RandomState(1968)
    for (x, y, r, palm) in W_.get('trees', ()):
        r = max(r, 70.0) * 1.06; c = v.px(x, y); rr = r / v.upp
        x0, x1 = int(max(0, c[0] - rr)), int(min(v.W, c[0] + rr + 2)); y0, y1 = int(max(0, c[1] - rr)), int(min(v.H, c[1] + rr + 2))
        if x1 <= x0 or y1 <= y0: continue
        d = ((np.arange(x0, x1) - c[0]) ** 2)[None, :] + ((np.arange(y0, y1) - c[1]) ** 2)[:, None]
        h = np.sqrt(np.clip(1 - d / (rr * rr), 0, 1)) * (0.75 + 0.25 * jitter.rand()) * min(r, 320.0)
        can[y0:y1, x0:x1] = np.maximum(can[y0:y1, x0:x1], h)
    fm = _solid(can > 12, 1.5 * s, (4 * s) ** 2)
    ch = _blur(can, 0.55 * s); gy, gx = np.gradient(ch, v.upp)
    cl = R.hillshade(dict(gx=gx, gy=-gy), zf=0.75)
    fa = _blur(fm, 0.35 * s)
    sd = _blur(np.roll(np.roll(fm, int(1.1 * s), 0), int(1.1 * s), 1), 0.7 * s)           # one soft shadow south-east of every wood
    img = img * (1 - 0.42 * np.clip(sd - fa, 0, 1))[..., None]
    fcol = np.array([0.225, 0.385, 0.205]) * (0.52 + 0.52 * cl)[..., None] * (0.80 + 0.22 * np.clip(sh, 0, 1.3))[..., None] * (1 + 0.10 * n1)
    img = img + (fcol - img) * (fa * 0.94)[..., None]
    # ------------------------------------------------ water
    wm = F['water'] | (R.map_water(W_, (v.x0, v.y0 - v.H * v.upp, v.x0 + v.W * v.upp, v.y0), v.W, v.H) & ~F['paddy'] & ~F['dike'] if W_ else False)
    wm = _solid(wm, 1.0 * s, (3 * s) ** 2)
    dist = ndimage.distance_transform_edt(wm) / s
    wa = _blur(wm, 0.3 * s)
    deep = np.clip(dist / 5.0, 0, 1)[..., None]
    wc = np.array([0.355, 0.600, 0.680]) * (1 - deep) + np.array([0.170, 0.400, 0.545]) * deep
    flow = R.fbm(X / 420.0, (Y - LY.river_y(X)) / 60.0, 2.2, 2, seed=24)[..., None]
    bank = np.clip(_blur(wm, 0.9 * s) * 2.2, 0, 1) * (1 - wa)
    img = _mix(img, (70, 60, 42), bank * 0.75)
    img = img + (wc * (1 + 0.07 * flow) - img) * wa[..., None]
    fall = wm & F['river'] & (np.abs(X - LY.FALL_X) < 90); foam = np.clip(1 - (X - LY.FALL_X) / 520.0, 0, 1) * (X > LY.FALL_X) * (wm & F['river'])
    img = _mix(img, (236, 244, 244), np.maximum(_blur(fall, 0.4 * s), 0.65 * _blur(foam, 0.6 * s) * wa))
    # ------------------------------------------------ paddies: bright water squares between pale dikes
    pm = _blur(F['paddy'] | F['dike'], 0.3 * s)
    pc = np.array([0.430, 0.690, 0.560]) * (1 + 0.05 * np.sign(np.sin(X / 38.0)) * (np.abs(np.sin(X / 38.0)) > 0.3))[..., None]
    img = img + (pc - img) * (pm * 0.95)[..., None]
    dk = np.clip(_blur(F['dike'], 0.40 * s) * 1.7, 0, 1)
    img = _mix(img, (214, 196, 140), dk * 0.95)
    img = _mix(img, (52, 58, 40), np.clip(_blur(F['paddy'] | F['dike'], 0.5 * s) * 2, 0, 1) * (1 - pm) * 0.8)
    # ------------------------------------------------ roads: a pale band in a dark casing, never thinner than 2.6 sp
    rd, hw = F['rd'], F['hw']; half = np.maximum(hw, 1.45 * SP)
    on = (hw > 0) & ~F['paddy']
    cas = np.clip((half + 0.75 * SP - rd) / (0.6 * SP), 0, 1) * on; ro = np.clip((half - rd) / (0.5 * SP), 0, 1) * on
    wet = 1 - wa
    img = _mix(img, (64, 50, 32), _blur(cas, 0.15 * s) * 0.62 * wet)
    img = _mix(img, (226, 194, 132), _blur(ro, 0.15 * s) * 0.95 * wet)
    # ------------------------------------------------ what stands on the ground, from the map's own meshes
    if W_: img = structures(R, v, F, img, s)
    # ------------------------------------------------ the play space bright, the rest far back
    fd = LY.foot_dist(X, Y); rg = LY.ring_dist(X, Y)
    pf = np.clip(-fd / (3.0 * SP) + 0.5, 0, 1)[..., None]; pr = np.clip(-rg / (3.0 * SP) + 0.75, 0, 1)[..., None]
    lum = img.mean(-1, keepdims=True)
    band = (img * 0.62 + lum * 0.38) * 0.58; dim = (img * 0.25 + lum * 0.75) * np.array([0.92, 1.0, 1.02]) * 0.27
    img = img * pf + band * (1 - pf) * pr + dim * (1 - pf) * (1 - pr)
    return np.clip(img, 0, 1), marks(R, v, s)


def structures(R, v, F, img, s):
    import mv_shots as SH
    W_ = R.WORLD; box = (v.x0, v.y0 - v.H * v.upp, v.x0 + v.W * v.upp, v.y0)
    K = W_['K']; sel = K > 0
    T = W_['T'][sel]; K = K[sel].astype(np.float64)
    lab, z, nrm, m = SH.top_buffers(T, np.repeat((K / 8.0)[:, None], 3, 1), box, v.W, v.H)
    k = np.where(m, np.round(lab[..., 0] * 8.0), 0).astype(np.uint8)
    h = np.where(m, z - F['Z'], 0.0)
    k[(h < 14.0) & (k != BRIDGE)] = 0                                                   # flush floors, sunken stones
    k[F['kd'] < 20.0] = 0                                                                # the karst towers are drawn by their own outline
    H = _blur(np.clip(h, 0, 500), 0.35 * s)
    gy, gx = np.gradient(H, v.upp); lit = np.clip(R.hillshade(dict(gx=gx, gy=-gy), zf=0.55), 0.55, 1.35)
    allm = np.zeros(k.shape, bool); lay = np.zeros(img.shape, np.float32)
    for c, r, least in ((ROCK, 1.0, 5.0), (EARTH, 0.9, 2.2), (STONE, 0.9, 3.0), (METAL, 1.0, 3.0), (BUILD, 1.1, 5.0), (BRIDGE, 1.4, 5.0)):
        g = _solid(k == c, r * s, least * s * s)
        col = np.array(COL[c], np.float32) / 255.0
        lay[g] = (col * lit[..., None])[g]; allm |= g
        if c in (STONE, BUILD, METAL, BRIDGE):                                           # a dark line where one landmark meets another
            e = g & ~ndimage.binary_erosion(g, iterations=max(1, int(0.30 * s)))
            lay[e] *= 0.62
    # shadow south-east, by height; dark casing round everything
    sh = np.zeros(k.shape, np.float32)
    for q, w in ((0.7, 0.9), (1.4, 0.75), (2.2, 0.55)):
        src = allm & (H > q * SP * 1.1); d = int(round(q * s)); sh = np.maximum(sh, np.roll(np.roll(src, d, 0), d, 1) * w)
    img = img * (1 - 0.55 * _blur(sh * ~allm, 0.45 * s))[..., None]
    cas = np.clip(_blur(allm, 0.42 * s) * 2.3, 0, 1)
    img = _mix(img, EDGE, cas * 0.72)
    a = _blur(allm, 0.18 * s)
    lay = np.where(allm[..., None], lay, 0); w = _blur(allm, 0.18 * s)[..., None] + 1e-4
    lay = np.stack([_blur(lay[..., i], 0.18 * s) for i in range(3)], -1) / w
    return _mix(img, lay, np.clip(a * 1.15, 0, 1))


def marks(R, v, s, style=None):
    """everything lettered or symbolic, on its own layer; sizes in screen pixels of the default minimap (x s)"""
    style = style or STYLE; new = style != 'old'; t_ = LP / v.upp; q_ = lambda a: max(1, int(round(a * t_)))      # t_, q_: the lettering's real screen pixels
    LY = R.LY; px = v.px; k_ = lambda a: max(1, int(round(a * s))); plen = v.plen
    lay = Image.new('RGBA', (v.W, v.H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    ink = (246, 238, 208); dark = (10, 12, 8); taken = []

    def at(x, y, r, **kw): c = px(x, y); d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], **kw)

    def hit(b): return any(not (b[2] < t[0] or b[0] > t[2] or b[3] < t[1] or b[1] > t[3]) for t in taken)

    def text(c, t, size, col, serif=False, sp_=0.06, rot=0, w=0.9):
        f = R.font(size * s, serif=serif, weight='Bold'); n = len(R.LABEL_BOXES)
        R.spaced(lay, c, t, f, col, sp_, halo=dark + (235,), rot=rot, w=k_(w)); b = R.LABEL_BOXES[n]; q = k_(1); taken.append((b[0] + q, b[1] + q, b[2] - q, b[3] - q))
    # grid
    cell = v.W / 16.0
    for k in range(1, 16):
        q = int(round(k * cell)); mj = k % 4 == 0
        for w, col in ((1.7 if mj else 1.2, dark + (90 if mj else 56,)), (0.62 if mj else 0.42, ink + (150 if mj else 92,))):
            d.line([(q, 0), (q, v.H)], fill=col, width=k_(w)); d.line([(0, q), (v.W, q)], fill=col, width=k_(w))
    # the foot line where it is not the wall itself
    for (a0, b0) in LY.foot_lines():
        a, b = px(*a0), px(*b0); n = max(1, int(math.dist(a, b) / k_(3.2)))
        for k in range(0, n, 2):
            p = [(a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in (k, k + 1)]
            d.line(p, fill=dark + (170,), width=k_(1.7)); d.line(p, fill=(250, 214, 122, 255), width=k_(0.8))
    # karst towers: dark flank, pale rim, green or landable top
    for q in LY.KARST:
        pts, top = R.karst_outline(q); c = px(q[0], q[1]); land = q[4] in LY.KARST_LANDABLE
        if LY.foot_dist(np.array([q[0]]), np.array([q[1]]))[0] > 900 and not land: continue
        P = [px(*p) for p in pts]; T = [px(*p) for p in top]
        off = k_(2.0); d.polygon([(p[0] + off, p[1] + off) for p in P], fill=(0, 0, 0, 110))
        d.polygon(P, fill=(120, 122, 114, 255)); n = len(P)
        for i in range(n):
            g = int(84 + 104 * (0.5 + 0.5 * math.cos(2 * math.pi * i / n - math.radians(135)))); j = (i + 1) % n
            d.polygon([P[i], P[j], T[j], T[i]], fill=(g, g, int(g * 0.94), 255))
        d.line(P + [P[0]], fill=dark + (255,), width=k_(0.9)); d.polygon(T, fill=(132, 160, 96, 255) if land else (150, 152, 138, 255)); d.line(T + [T[0]], fill=dark + (200,), width=k_(0.5))
        if land and not new: text((c[0], c[1]), 'LZ', 11.0, ink + (255,))
        if land and new: d.text(c, 'LZ', font=R.font(13 * t_), fill=(255, 255, 255, 255), anchor='mm', stroke_width=q_(1.6), stroke_fill=dark + (255,))
    # bases: tinted ground, a ring in the team's colour, pads and gun pits as symbols
    fb, cp = LY.firebase(), LY.camp()
    tint = Image.new('RGBA', lay.size, (0, 0, 0, 0)); dt = ImageDraw.Draw(tint)
    for cen, r_, col in ((LY.CT_BASE, LY.CT_PLATEAU_R, R.CT_COL), (LY.T_BASE, LY.T_PLATEAU_R, R.T_COL)):
        c = px(*cen); r = plen(r_); dt.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=col + (38,), outline=dark + (170,), width=k_(2.4))
        dt.ellipse([c[0] - r + k_(0.6), c[1] - r + k_(0.6), c[0] + r - k_(0.6), c[1] + r - k_(0.6)], outline=col + (255,), width=k_(1.3))
    lay = Image.alpha_composite(tint, lay); d = ImageDraw.Draw(lay)
    for pads, col, sq in ((fb['pads'], R.CT_COL, True), (cp['pads'], R.T_COL, False)):
        for q in pads:
            c = px(q[0], q[1]); r = q_(8.5) if new else k_(7.6)
            (d.rectangle if sq else d.ellipse)([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(38, 42, 36, 245), outline=col + (255,), width=k_(0.9))
            f = R.font(16 * t_ if new else 13.5 * s); d.text(c, 'H', font=f, fill=(255, 255, 255, 255), anchor='mm'); taken.append((c[0] - r, c[1] - r, c[0] + r, c[1] + r))
    for guns, tgt, col in ((fb['guns'], LY.T_BASE, R.CT_COL), (cp['rockets'], LY.CT_BASE, R.T_COL)):
        for g in guns:
            c = px(g[0], g[1]); r = k_(3.2); a = math.atan2(-(tgt[1] - g[1]), tgt[0] - g[0]); e = (c[0] + math.cos(a) * r * 1.9, c[1] + math.sin(a) * r * 1.9)
            d.line([c, e], fill=dark + (255,), width=k_(2.4)); at(g[0], g[1], r + k_(0.6), fill=dark + (255,)); d.line([c, e], fill=col + (255,), width=k_(1.1)); at(g[0], g[1], r, fill=col + (255,)); at(g[0], g[1], k_(1.1), fill=dark + (255,))
            taken.append((c[0] - r, c[1] - r, c[0] + r, c[1] + r))
    # tunnel mouths: a dark arch
    for t in LY.TUNNEL_PORTALS:
        c = px(t[0], t[1]); r = k_(3.4)
        d.pieslice([c[0] - r - k_(0.8), c[1] - r - k_(0.8), c[0] + r + k_(0.8), c[1] + r + k_(0.8)], 180, 360, fill=ink + (255,)); d.pieslice([c[0] - r, c[1] - r, c[0] + r, c[1] + r], 180, 360, fill=dark + (255,))
    # flags and bases (25 Dec): a white disc edge, a heavy letter, one short heavy name on a black plate; nothing thinner than two real pixels
    if new:
        r_, fs = (17.0, 27.0) if style == 'letters' else (13.0, 21.0); fN = R.font(16.0 * t_)
        for l, name, (fx, fy) in R.flag_points():
            c = px(fx, fy); r = q_(r_)
            d.ellipse([c[0] - r - q_(1), c[1] - r - q_(1), c[0] + r + q_(1), c[1] + r + q_(1)], fill=dark + (255,)); d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(255, 255, 255, 255))
            i = r - q_(2.2); d.ellipse([c[0] - i, c[1] - i, c[0] + i, c[1] + i], fill=(12, 14, 10, 255))
            d.text(c, l.upper(), font=R.font(fs * t_), fill=(255, 255, 255, 255), anchor='mm')
            if style == 'letters': continue
            w_ = fN.getlength(SHORT[l]) + q_(1.0) * (len(SHORT[l]) - 1); ph, pw = q_(17), w_ + q_(7); cy = c[1] + (r + q_(0.5) + ph / 2) * (1 if l in R.FLAG_PLATE_BELOW else -1)
            d.rectangle((c[0] - pw / 2, cy - ph / 2, c[0] + pw / 2, cy + ph / 2), fill=(12, 14, 10, 255)); x = c[0] - w_ / 2
            for ch in SHORT[l]: d.text((x, cy), ch, font=fN, fill=(255, 255, 255, 255), anchor='lm'); x += fN.getlength(ch) + q_(1.0)
        for (x, y), t, col in (((LY.CT_BASE[0], LY.CT_BASE[1] - LY.CT_PLATEAU_R - 260), 'US', R.CT_COL), ((LY.T_BASE[0], LY.T_BASE[1] + LY.T_PLATEAU_R + 260), 'PAVN', R.T_COL)):
            d.text(px(x, y), t, font=R.font(19 * t_), fill=col + (255,), anchor='mm', stroke_width=q_(2), stroke_fill=dark + (255,))
        return lay
    # flags: disc, capture circle, name plate
    del R.LABEL_BOXES[:]
    fN = R.font(13.4 * s, weight='Bold SemiCondensed')             # skink52, 24 Dec: 'hard to see labels on the map': nothing lettered under 11 screen px
    for l, name, (fx, fy) in R.flag_points():
        c = px(fx, fy); rr = plen(LY.FLAG_R)
        for a in range(0, 360, 24):
            b = [c[0] - rr, c[1] - rr, c[0] + rr, c[1] + rr]
            d.arc(b, a, a + 14, fill=dark + (190,), width=k_(1.9)); d.arc(b, a, a + 14, fill=(255, 255, 255, 255), width=k_(0.9))
        q = k_(11.5); at(fx, fy, q + k_(1.0), fill=dark + (220,)); at(fx, fy, q, fill=(26, 30, 24, 255), outline=(255, 255, 255, 255), width=k_(1.2))
        d.text((c[0], c[1] + k_(0.2)), l.upper(), font=R.font(18.5 * s), fill=(255, 255, 255, 255), anchor='mm')
        t = name.upper(); tw = fN.getlength(t); ph, pw = k_(14.6), tw + k_(6.4)
        cy = c[1] + (q + k_(2.2) + ph / 2) * (1 if l in R.FLAG_PLATE_BELOW else -1); b = (c[0] - pw / 2, cy - ph / 2, c[0] + pw / 2, cy + ph / 2)
        d.rounded_rectangle(b, radius=k_(2), fill=(12, 15, 10, 245), outline=ink + (230,), width=k_(0.8)); d.text((c[0], cy + k_(0.2)), t, font=fN, fill=(255, 255, 255, 255), anchor='mm')
        taken += [(c[0] - q, c[1] - q, c[0] + q, c[1] + q), b]
    text(px(LY.CT_BASE[0], LY.CT_BASE[1] - LY.CT_PLATEAU_R - 210), 'FIREBASE', 14.5, R.CT_COL + (255,))
    text(px(LY.T_BASE[0], LY.T_BASE[1] + LY.T_PLATEAU_R + 210), 'CAMP', 14.5, R.T_COL + (255,))
    for xr in (-4100.0, 3900.0):
        dr = LY.river_dir(xr); text(px(xr, float(LY.river_y(xr))), 'SONG MUA', 11.0, (222, 242, 248, 255), serif=True, sp_=0.22, rot=math.degrees(math.atan(float(dr[1] / dr[0]))), w=0.5)
    # squares: every one named, in its lower right corner, quieter than the flags
    fC = R.font(8.2 * s, weight='Bold SemiCondensed')
    for j in range(16 if os.environ.get('MV_RADAR_SQUARES', '0') == '1' else 0):       # 8 screen px was only noise on the minimap; the artillery board names them
        for i in range(16):
            t = '%s%d' % (chr(65 + i), j + 1); x1, y1 = (i + 1) * cell - k_(1.6), (j + 1) * cell - k_(1.2); tw = fC.getlength(t); b = (x1 - tw, y1 - k_(7.6), x1, y1)
            if hit(b): continue
            wx = v.x0 + (i + 0.5) * cell * v.upp; wy = v.y0 - (j + 0.5) * cell * v.upp
            inside = LY.ring_dist(np.array([wx]), np.array([wy]))[0] < 300
            d.text((x1, y1), t, font=fC, fill=ink + (172 if inside else 60,), anchor='rd', stroke_width=k_(0.55), stroke_fill=dark + (140 if inside else 44,))
    return lay


STYLES = ('names', 'letters')
ALL = {}                          # {style: picture} of the last render(): make_radar.py keeps both beside the map (tools/radar_pick.py swaps them)


def render(R, v0, k=2):
    """(final, clean) RGB pictures v0.W px wide, drawn k times larger and averaged down; final = the lettering STYLE, every style in ALL"""
    v = R.View(v0.x0, v0.y0, v0.upp / k, v0.W * k, v0.H * k)
    g, m = draw(R, v, v0.W); clean = Image.fromarray((g * 255).astype(np.uint8)).convert('RGBA'); s = SP / v.upp
    def soft(im, sig):            # what the minimap's own 248-px grid can hold (module text); 0.5 belongs to the old lettering
        sg = sig * k * v0.W / 1024.0
        return Image.fromarray(np.stack([_blur(np.asarray(im.convert('RGB'), np.float32)[..., i], sg) for i in range(3)], -1).clip(0, 255).astype(np.uint8)).resize((v0.W, v0.H), Image.BOX)
    ALL.clear()
    for st in STYLES + ((STYLE,) if STYLE not in STYLES else ()):
        del R.LABEL_BOXES[:]; ALL[st] = soft(Image.alpha_composite(clean, m if st == STYLE else marks(R, v, s, st)), 0.5 if st == 'old' else SOFT)
    return ALL[STYLE], soft(clean, 0.5)


def hud_view(img, panel=248, centre=(0.5, 0.5), rot=0.0, zoom=1.68):
    """what the minimap shows, as measured in CS2 (module text): the whole picture drawn panel x panel px with one bilinear tap per pixel and no mips, then that
    enlarged `zoom` times and turned, a panel x panel window round `centre` (0..1). panel: 248 = skink52's 1080p screen, 331 the same at 1440p"""
    a = np.asarray(img.convert('RGB'), np.float32); n = a.shape[0]; t = (np.arange(panel) + 0.5) / panel * n - 0.5; yy, xx = np.meshgrid(t, t, indexing='ij')
    a = np.stack([ndimage.map_coordinates(a[..., i], [yy, xx], order=1, mode='nearest') for i in range(3)], -1)
    c, s_ = math.cos(math.radians(rot)), math.sin(math.radians(rot)); g = np.arange(panel) - (panel - 1) / 2.0; gx, gy = np.meshgrid(g, g)
    x = centre[0] * panel + (gx * c - gy * s_) / zoom - 0.5; y = centre[1] * panel + (gx * s_ + gy * c) / zoom - 0.5
    return Image.fromarray(np.stack([ndimage.map_coordinates(a[..., i], [y, x], order=1, mode='constant') for i in range(3)], -1).clip(0, 255).astype(np.uint8))
