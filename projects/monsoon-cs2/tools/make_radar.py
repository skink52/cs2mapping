"""Radar / minimap for mg_monsoon, drawn from tools/layout.py alone (no vmap needed), fitted to the ground play space.
Same conventions as mg_trenchwarfare's make_radar.py (the cs2port radar that works in game): a 1024 px png + .vtex (max 1024,
no lod), and game resource/overviews/<map>.txt with pos_x / pos_y = world position of the image's top-left corner and
scale = world units per pixel.

usage: make_radar.py [<addon content out> [<addon game out>]] [--vmap <map.vmap>] [--compare]     defaults ../out/addon ../out/game
  --vmap: the generated map the structures and trees are read from (default <addon>/maps/mg_monsoon.vmap; overhaul 6 W7);
          without one the radar is drawn from layout.py alone with stand-ins, as before
  --compare: also the W7 check against a top-down GPU render of the map (out/ov6/w7/radar/radar_vs_top.png, radar_compare.json)
  writes <addon>/panorama/images/overheadmaps/mg_monsoon_radar_psd.png + .vtex
         <game>/resource/overviews/mg_monsoon.txt
         ../out/radar_region.json  {x0, y0, span, scale, size}       (render_board.py and the docs read it)
         ../out/radar_clean.png    the same picture without lettering
         ../out/radar_preview.png  the radar as shipped

The square is x, y in [-6400, 6400] (pos -6400 / 6400, scale 12.5): the play space is 12800 wide and 10240 tall, so the
valley fills the width and the bands above / below (the valley sides outside the play space) are dimmed. It is the same
square the artillery board uses (CONFIG.BOARD.EXT 6400), and the 16 x 16 grid (A-P across, 1-16 down) is the one the
script's gridRef() / !pos report.

Also the map renderer for render_board.py (the board picture and the loading slides): View, fields(), render_sat(), render_topo().
"""
import os, sys, json, math, hashlib, re
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout as LY
from noise import fbm

MAP = 'mg_monsoon'
EXT = 6400.0                      # the radar / board square: x, y in [-EXT, EXT]
OUT_N = 1024
SCALE = 2 * EXT / OUT_N           # 12.5 world units per pixel
X0, Y0 = -EXT, EXT                # world position of the image's top-left corner
MASTER_N = 1536                   # cached terrain raster of the square
CACHE = os.path.join(HERE, '..', 'out', 'cache')
FONT_B = ['C:/Windows/Fonts/bahnschrift.ttf', 'C:/Windows/Fonts/arialbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf']
FONT_S = ['C:/Windows/Fonts/georgiab.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf', 'C:/Windows/Fonts/arialbd.ttf']
CT_COL = (104, 163, 229)          # CS2 team colours (CT blue, T sand)
T_COL = (234, 190, 84)


def font(size, serif=False, weight='Bold'):
    for p in (FONT_S if serif else FONT_B):
        if os.path.exists(p):
            f = ImageFont.truetype(p, int(size))
            try: f.set_variation_by_name(weight)
            except Exception: pass
            return f
    return ImageFont.load_default()


# ---------------------------------------------------------------- the cached terrain raster
_MASTER = {}


def master():
    """Z, jungle, grass, paint weight of the [-EXT, EXT] square (row 0 = north), cached by layout.py's content"""
    h = hashlib.md5(open(os.path.join(HERE, 'layout.py'), 'rb').read())
    dp = os.path.join(HERE, 'data', 'detail.png')                 # the eroded detail layer is part of the ground (docs/IMAGE_TERRAIN.md)
    if os.path.exists(dp): h.update(open(dp, 'rb').read())
    key = h.hexdigest()[:12]
    p = os.path.join(CACHE, 'terrain_%d_%s.npz' % (MASTER_N, key))
    if not os.path.exists(p) and os.environ.get('MV_RADAR_STALE') and os.path.isdir(CACHE):      # iterate on the look without waiting for a re-raster
        old = sorted(f for f in os.listdir(CACHE) if f.startswith('terrain_%d_' % MASTER_N))
        if old: p = os.path.join(CACHE, old[-1]); print('  (stale terrain cache %s)' % old[-1])
    if os.path.exists(p):
        if p not in _MASTER: d = np.load(p); _MASTER[p] = {k: d[k] for k in d.files}
        return _MASTER[p]
    os.makedirs(CACHE, exist_ok=True)
    N = MASTER_N
    xs = -EXT + (np.arange(N) + 0.5) * 2 * EXT / N; ys = EXT - (np.arange(N) + 0.5) * 2 * EXT / N
    Z = np.zeros((N, N), np.float32)
    for r in range(0, N, 128):
        X, Y = np.meshgrid(xs, ys[r:r + 128])
        Z[r:r + 128] = LY.height(X, Y)
        print('  terrain raster %d / %d' % (min(r + 128, N), N), flush=True)
    n = N // 2
    xs2 = -EXT + (np.arange(n) + 0.5) * 2 * EXT / n; ys2 = EXT - (np.arange(n) + 0.5) * 2 * EXT / n
    X, Y = np.meshgrid(xs2, ys2)
    J = LY.jungle(X, Y).astype(np.float32); G = LY.grass(X, Y).astype(np.float32)
    sl = LY.grid_slope(ndimage.zoom(Z, 0.5, order=1).T[:, ::-1], 2 * EXT / n).T[::-1][::-1]      # slope of the half-size grid
    gy, gx = np.gradient(ndimage.zoom(Z, 0.5, order=1), 2 * EXT / n)
    sl = np.degrees(np.arctan(np.hypot(gx, gy)))
    PW, TI = LY.paint_weight(X, Y, None, sl=sl)
    d = dict(Z=Z, J=J, G=G, PW=PW.astype(np.float32), SL=sl.astype(np.float32))
    for f in os.listdir(CACHE):
        if f.startswith('terrain_'): os.remove(os.path.join(CACHE, f))
    np.savez_compressed(p, **d)
    _MASTER[p] = d
    return d


class View:
    """a north-up window on the world: (x0, y0) = world position of the top-left corner, upp = world units per pixel"""

    def __init__(self, x0, y0, upp, W, H):
        self.x0, self.y0, self.upp, self.W, self.H = float(x0), float(y0), float(upp), int(W), int(H)

    def px(self, x, y):
        return ((x - self.x0) / self.upp, (self.y0 - y) / self.upp)

    def plen(self, u):
        return u / self.upp

    def grid(self):
        xs = self.x0 + (np.arange(self.W) + 0.5) * self.upp; ys = self.y0 - (np.arange(self.H) + 0.5) * self.upp
        return np.meshgrid(xs, ys)

    def sample(self, a, order=1):
        """a master array (any square size) sampled on this view's pixels"""
        n = a.shape[0]
        X, Y = self.grid()
        col = (X + EXT) / (2 * EXT) * n - 0.5; row = (EXT - Y) / (2 * EXT) * n - 0.5
        return ndimage.map_coordinates(a, [row, col], order=order, mode='nearest')


def fields(v):
    """everything the renderers need, on the view's pixel grid"""
    m = master()
    X, Y = v.grid()
    Z = v.sample(m['Z'], 3 if v.upp < 2 * EXT / MASTER_N else 1)
    J = np.clip(v.sample(m['J']), 0, 1); G = np.clip(v.sample(m['G']), 0, 1); PW = np.clip(v.sample(m['PW']), 0, 1); SL = v.sample(m['SL'])
    yr = Y - LY.river_y(X); a = np.abs(yr)
    wz = np.where(X < LY.FALL_X, LY.UPPER_WATER_Z, LY.WATER_Z)
    river = (a < LY.BANK_W) & (Z < wz + 1.5)
    marsh = (X > LY.MARSH_X0 - 200) & (Z < LY.WATER_Z + 1.5) & (a < 1300) & ~river
    od, _ = LY.seg_dist(X, Y, LY.OXBOW)
    oxbow = (od < LY.OXBOW_HW * 1.6) & (Z < LY.WATER_Z + 1.5)
    paddy = np.zeros(Z.shape, bool); dike = np.zeros(Z.shape, bool)
    for (x0, x1, yr0, yr1, cx, cy, up) in ((LY.PADDY_X0, LY.PADDY_X1, LY.PADDY_YR0, LY.PADDY_YR1, LY.PADDY_CELL_X, LY.PADDY_CELL_Y, -1),
                                         (LY.PADDY2_X0, LY.PADDY2_X1, LY.PADDY2_YR0, LY.PADDY2_YR1, LY.PADDY2_CELL_X, LY.PADDY2_CELL_Y, 1)):
        ph, inside, floor = LY.paddy_height(X, yr, x0, x1, yr0, yr1, cx, cy, up, 14.0 if up < 0 else 16.0)
        paddy |= inside & (ph < floor - 1.0); dike |= inside & (ph >= floor - 1.0)
    rd, hw = LY.road_dist(X, Y)
    kd = LY.karst_dist(X, Y)
    gy, gx = np.gradient(Z, v.upp)
    return dict(X=X, Y=Y, Z=Z, J=J, G=G, PW=PW, SL=SL, yr=yr, river=river, marsh=marsh, oxbow=oxbow, paddy=paddy, dike=dike,
                rd=rd, hw=hw, kd=kd, gx=gx, gy=-gy, water=river | marsh | oxbow)


def hillshade(F, az=315.0, alt=42.0, zf=1.6):
    """lambert shade 0..~1.3 with the light from compass azimuth az (315 = north-west, the map convention)"""
    a = math.radians(az); e = math.radians(alt)
    L = np.array([math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)])
    nx, ny = -F['gx'] * zf, -F['gy'] * zf
    n = np.sqrt(nx * nx + ny * ny + 1)
    return np.clip((nx * L[0] + ny * L[1] + L[2]) / n, 0, 1) / L[2]


def karst_outline(k, n=72):
    """fluted outline of a karst tower (world points) and its crown (the flat top)"""
    kx, ky, kr, kh, ks = k
    rng = np.random.RandomState(100 + ks)
    ph = rng.uniform(0, 6.28, 4)
    pts, top = [], []
    for i in range(n):
        t = 2 * math.pi * i / n
        r = kr * (0.90 + 0.07 * math.sin(3 * t + ph[0]) + 0.05 * math.sin(7 * t + ph[1]) + 0.03 * math.sin(13 * t + ph[2]))
        pts.append((kx + r * math.cos(t), ky + r * math.sin(t)))
        top.append((kx + r * 0.52 * math.cos(t), ky + r * 0.52 * math.sin(t)))
    return pts, top


def text_halo(d, xy, s, f, fill, halo=(0, 0, 0, 200), anchor='mm', w=2):
    d.text(xy, s, font=f, fill=fill, anchor=anchor, stroke_width=w, stroke_fill=halo)


LABEL_BOXES = []                  # every spaced() label's box since the last reset (radar_marks keeps the square names off them)


def spaced(img, xy, s, f, fill, spacing=0.25, halo=(0, 0, 0, 170), rot=0, w=2):
    """letter-spaced text centred on xy (optionally rotated), composited on an RGBA image"""
    ws = [f.getlength(c) for c in s]; sp = f.size * spacing
    W = int(sum(ws) + sp * (len(s) - 1)) + 12; H = int(f.size * 1.6)
    t = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dt = ImageDraw.Draw(t)
    x = 6
    for c, cw in zip(s, ws):
        dt.text((x, H / 2), c, font=f, fill=fill, anchor='lm', stroke_width=w, stroke_fill=halo); x += cw + sp
    if rot: t = t.rotate(rot, expand=True, resample=Image.BICUBIC)
    img.alpha_composite(t, (int(xy[0] - t.size[0] / 2), int(xy[1] - t.size[1] / 2)))
    LABEL_BOXES.append((xy[0] - t.size[0] / 2, xy[1] - t.size[1] / 2, xy[0] + t.size[0] / 2, xy[1] + t.size[1] / 2))


def village_huts():
    """stand-in hut footprints for the pictures (the real ones come from mv_places.py): (x, y, w, d, yaw)"""
    rng = np.random.RandomState(68); out = []
    c = LY.VILLAGE
    for k in range(9):
        a = 2 * math.pi * k / 9 + rng.uniform(-0.2, 0.2); r = rng.uniform(200, 480)
        out.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a), rng.uniform(150, 210), rng.uniform(100, 130), rng.uniform(0, 180)))
    return out


def rect_pts(x, y, w, d, yaw):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [(x + c * a - s * b, y + s * a + c * b) for a, b in ((w / 2, d / 2), (-w / 2, d / 2), (-w / 2, -d / 2), (w / 2, -d / 2))]


# ================================================================ the "from the air" picture (radar)
# ---------------------------------------------------------------- the generated map's structures and trees (overhaul 6 W7)
# Playtest 7 / OVERHAUL_6 W7: "regenerate the minimap from the current layout: walls, temple D, the smaller area". The pictures were
# drawn from layout.py alone, with stand-ins for every building and a random canopy. use_world(vmap) reads the generated map
# (tools/mv_shots.py load_scene: world meshes and props with their own meshes and textures) and render_sat() then draws the real
# walls, gopuras, temple D, bridge, buildings, sandbags and rubble from a GPU top-down raster (shaded by their normals, coloured by
# their textures, outlined, with drop shadows by height), and one crown per tree the map places.
WORLD = {}
TREE_KEYS = ('banyan', 'jungle_tree', 'palm', 'rubber_tree', 'mangrove', 'nypa', 'coconut', 'bamboo_bundle')
SKIP_KEYS = ('fern', 'grass', 'reeds', 'rice_clump', 'rice_row', 'bush', 'taro', 'yucca', 'tropical_foliage', 'roots_edge', 'weeds', 'vine', 'zone_stake',
             'flag_pole', 'water_jar', 'jerry_can', 'ammo_can', 'rucksack', '/vg_', 'shell_105', 'mv_tracer', 'heli_wreck_dyn', 'rocket_122', 'marker',
             'apache', 'heli_hip', 'rotor_hip', 'tailrotor_hip', 'hip_rotor', 'hip_tail', 'rotor_huey', 'tailrotor_huey', 'mv_rocket', 'mv_pip', 'chute_canopy', 'recon_plane', 'med_box', 'hip_doorgun')   # (they fly)
_TEXMEAN = {}


def _tex_mean(key, default=(140, 132, 116)):
    import mv_shots as SH
    if key in _TEXMEAN: return _TEXMEAN[key]
    im = SH._GLBTEX.get(key) if key and key.startswith('glb:') else (SH.load_image(key, 256) if key else None)
    if im is None: c = np.array(default, float) / 255.0
    else:
        a = np.asarray(im.convert('RGBA').resize((32, 32)), np.float32) / 255.0
        w = a[..., 3:4] > 0.4
        c = (a[..., :3] * w).sum((0, 1)) / max(w.sum(), 1) if w.any() else a[..., :3].mean((0, 1))
    _TEXMEAN[key] = c
    return c


def flag_points():
    """[(letter, name, (x, y))]: where the generated map put each flag (mv_flag_<l> in out/entities.json, written with the map) when
    use_world() has read it; layout.FLAGS otherwise. Overhaul 6 W7: the generator moves three of them off the layout point (C 128 u,
    E 143 u, B 50 u), so a radar drawn from the layout put C and E 10-11 px from the flag CS2 shows"""
    fx = WORLD.get('flags') or {}
    return [(l, n, tuple(fx[l]) if l in fx else c) for l, n, c in LY.FLAGS]


def use_world(vmap):
    """load the generated map's structures (triangles + colours) and trees for render_sat; False when the vmap is missing"""
    if not vmap or not os.path.exists(vmap): return False
    import mv_shots as SH
    sc = SH.load_scene(vmap)
    import radar_map as RM
    T, C, K = [], [], []                                        # K: structure class per triangle (radar_map: stone, rock, building, earthwork, metal, bridge)
    for mat, rows in sc['groups'].items():
        if any(k in mat for k in ('mv_blend_mud_grass', 'mv_blend_rock_moss', 'mv_ground_mud_03', 'mv_fall_', 'overlay_ground_nf_')): continue
        info = SH.vmat_info(mat)
        col = _tex_mean(info['layers'][0]['c'] if info['layers'] else None)
        if 'stone' in mat or 'roof' in mat: col = col * 0.55 + np.array([0.60, 0.58, 0.52]) * 0.45      # stone reads light on the radar
        T.append(rows[:, :, :3].astype(np.float64)); C.append(np.tile(col, (len(rows), 1))); K.append(np.full(len(rows), RM.cls_material(mat), np.uint8))
    trees = []
    nprop = 0
    for p in sc['props']:
        m = p['model'].lower(); nm = os.path.basename(m)
        if any(k in nm for k in SKIP_KEYS) or re.match(r'mv_(heli|wreck|rotor|tail|rocket|tracer|marker|pip|shell|round)_', p.get('name') or ''): continue
        parts = SH.model_parts(p['model'])
        if not parts: continue
        R = SH.rot_matrix(p['a']); s_ = np.array(p['s']); o = np.array(p['o'])
        if any(k in nm for k in TREE_KEYS) and 'roots' not in nm:
            P = np.concatenate([q[0].reshape(-1, 3) for q in parts])
            ext = (P.max(0) - P.min(0)) * s_
            trees.append((o[0], o[1], 0.42 * max(ext[0], ext[1]), 'palm' in nm or 'nypa' in nm or 'coconut' in nm))
            continue
        P = np.concatenate([q[0].reshape(-1, 3) for q in parts]); ext = (P.max(0) - P.min(0)) * s_
        if max(ext[0], ext[1]) < 40.0: continue
        for (Pp, N, UV, key, alpha, tint) in parts:
            if alpha: continue
            W = (Pp * s_) @ R.T + o
            T.append(W); C.append(np.tile(_tex_mean(key), (len(W), 1))); K.append(np.full(len(W), RM.cls_model(nm), np.uint8))
        nprop += 1
    fl = {}
    ej = os.path.join(HERE, '..', 'out', 'entities.json')       # (gen 10) make_map.json_out(): out/entities.json for any output vmap (dirname(vmap)/../.. was the root copy for an out/ov7 vmap)
    if os.path.exists(ej):
        for e in json.load(open(ej)):
            if re.fullmatch(r'mv_flag_[a-e]', e.get('name', '')): fl[e['name'][-1]] = (float(e['origin'][0]), float(e['origin'][1]))
    G_ = np.concatenate([r[:, :, :3] for k, r in sc['groups'].items() if 'mv_fall_' not in k]).astype(np.float64)
    WORLD.clear()
    WORLD.update(T=np.concatenate(T), C=np.concatenate(C), K=np.concatenate(K), trees=trees, vmap=vmap, props=nprop, flags=fl, ground=G_, water=sc['water'].astype(np.float64))
    print('radar world: %s, %d structure triangles (%d props), %d trees' % (os.path.basename(vmap), len(WORLD['T']), nprop, len(trees)), flush=True)
    return True


def world_trees(W_, px, plen, dsh, dc):
    """one crown per placed tree: soft shadow, three stacked discs (palms: a star of fronds)"""
    rng = np.random.RandomState(1968)
    for (x, y, r, palm) in sorted(W_['trees'], key=lambda t: -t[2]):
        r = max(r, 40.0)
        p = px(x + r * 0.45, y - r * 0.45); rr = plen(r)
        dsh.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=140)
    for (x, y, r, palm) in sorted(W_['trees'], key=lambda t: -t[2]):
        r = max(r, 40.0); p = px(x, y); rr = plen(r); tn = rng.uniform(0.85, 1.15)
        if palm:
            for k in range(7):
                a = k * 2 * math.pi / 7 + x
                dc.line([p, (p[0] + rr * math.cos(a), p[1] + rr * math.sin(a))], fill=(64, 112, 48, 255), width=max(2, int(plen(14))))
            continue
        b = np.array([40, 76, 34]) * tn
        for k, f_ in enumerate((1.0, 0.70, 0.38)):
            cc = np.clip(b * (1 + 0.24 * k), 0, 255).astype(int); off = rr * 0.20 * k
            dc.ellipse([p[0] - rr * f_ - off, p[1] - rr * f_ - off, p[0] + rr * f_ - off, p[1] + rr * f_ - off], fill=(int(cc[0]), int(cc[1]), int(cc[2]), 255))


def map_water(W_, box, W, H):
    """bool (H, W): where a water sheet of the generated map is the top surface (they run on under the banks)"""
    import mv_shots as SH
    G_, Wt = W_['ground'], W_['water']
    rgb, _, _, cov = SH.top_buffers(np.concatenate([G_, Wt]), np.concatenate([np.zeros((len(G_), 3)), np.ones((len(Wt), 3))]), box, W, H)
    return cov & (rgb[..., 0] > 0.5)


def world_structures(W_, V, F, out):
    """the map's walls and buildings over the picture: GPU top-down raster at the view's pixels (mv_shots.top_buffers), lit from the
    north-west by their normals, dark outlines where the top surface steps, a drop shadow to the south-east by height over the ground"""
    import mv_shots as SH
    box = (V.x0, V.y0 - V.H * V.upp, V.x0 + V.W * V.upp, V.y0)
    T = W_['T']; c = T.mean(1)
    sel = (c[:, 0] > box[0] - 600) & (c[:, 0] < box[2] + 600) & (c[:, 1] > box[1] - 600) & (c[:, 1] < box[3] + 600)
    rgb, z, nrm, m = SH.top_buffers(T[sel], W_['C'][sel], box, V.W, V.H)
    zg = F['Z']
    hrel = np.where(m, np.clip(z - zg, 0, 800), 0.0)
    m &= hrel > 6.0                                          # floors flush with the ground (decks, courts) keep the ground's picture
    Ld = np.array([-0.55, 0.45, 0.70]); Ld /= np.linalg.norm(Ld)
    lam = np.clip((nrm * Ld).sum(-1), 0, 1)
    col = rgb * (0.50 + 0.62 * lam)[..., None]
    # outlines: the top surface steps by more than 20 u to a neighbour, or the edge of the mask
    zz = np.where(m, z, -1e4)
    step = np.zeros(m.shape, bool)
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        step |= np.abs(zz - np.roll(np.roll(zz, dy, 0), dx, 1)) > 20.0
    edge = m & step
    col[edge] *= 0.45
    # drop shadow on everything under it: 0.55 u of shadow per u of height, toward the south-east (sun from the north-west)
    sh = np.zeros(m.shape, np.float32)
    k_max = int(hrel.max() * 0.55 / V.upp / 1.414) + 1
    for k in range(1, min(k_max, 120)):
        src = hrel > k * 1.414 * V.upp / 0.55
        if not src.any(): break
        sh = np.maximum(sh, np.roll(np.roll(src, k, 0), k, 1).astype(np.float32))
    sh[m] = 0
    o = np.asarray(out, np.float32).copy()
    # the map's water the layout picture has no field for (the moat round the ring, pools): painted as water
    wm = map_water(W_, box, V.W, V.H) & ~F['water'] & ~F['paddy'] & ~F['dike']
    wm = ndimage.binary_opening(wm, iterations=1)
    o[wm, :3] = o[wm, :3] * 0.35 + np.array([0.26, 0.36, 0.36]) * 255.0 * 0.65
    o[..., :3] *= (1 - 0.42 * ndimage.gaussian_filter(sh, 0.8))[..., None]
    o[m, :3] = np.clip(col[m] * 255.0, 0, 255)
    return Image.fromarray(o.clip(0, 255).astype(np.uint8))


def topo_ink(W_, V, F, canvas, lw):
    """the generated map's structures on the printed map (render_topo): everything standing over 6 u above its ground, as a dark
    ink fill (lighter grey-brown for the big stone pieces, so the ring and the courts read as walls and the huts as black blocks) with a
    black outline; trees stay the vegetation tint"""
    import mv_shots as SH
    box = (V.x0, V.y0 - V.H * V.upp, V.x0 + V.W * V.upp, V.y0)
    T = W_['T']; c = T.mean(1)
    sel = (c[:, 0] > box[0] - 600) & (c[:, 0] < box[2] + 600) & (c[:, 1] > box[1] - 600) & (c[:, 1] < box[3] + 600)
    if not sel.any(): return canvas
    rgb, z, nrm, m = SH.top_buffers(T[sel], W_['C'][sel], box, V.W, V.H)
    m &= np.where(m, z - F['Z'], 0.0) > 6.0
    m = ndimage.binary_opening(m, iterations=1)            # specks (a single kit rock) off
    if not m.any(): return canvas
    o = np.asarray(canvas, np.float32).copy()
    lum = rgb.mean(-1)
    fill = np.where((lum > 0.42)[..., None], np.array([118, 106, 92], np.float32), np.array([44, 40, 36], np.float32))
    o[m, :3] = fill[m]
    edge = m & ~ndimage.binary_erosion(m, iterations=max(1, lw))
    o[edge, :3] = (32, 28, 24)
    return Image.fromarray(o.clip(0, 255).astype(np.uint8))


def render_sat(v, ss=2, labels=True, grid=True, dim_outside=True, flag_badges=True, label_scale=1.0, radar=False, world=True):
    """the valley as seen from above, painted for a minimap: returns an RGB image v.W x v.H
    radar=True (the shipped minimap, overhaul 2): the grid and the flags come from radar_marks() instead, drawn crisp over the
    finished picture (no vignette / grain on them): every square named, flags as letter discs with a name plate."""
    V = View(v.x0, v.y0, v.upp / ss, v.W * ss, v.H * ss)
    W_ = WORLD if (world and WORLD) else None                  # overhaul 6 W7: the generated map's structures and trees (use_world)
    F = fields(V)
    X, Y, Z, J, G, PW = F['X'], F['Y'], F['Z'], F['J'], F['G'], F['PW']
    n1 = fbm(X / 700.0, Y / 700.0, 0.4, 4, seed=21)[..., None]; n2 = fbm(X / 120.0, Y / 120.0, 1.7, 3, seed=22)[..., None]
    mud = np.array([0.43, 0.35, 0.25]); grassland = np.array([0.42, 0.49, 0.27]); egrass = np.array([0.60, 0.60, 0.33])
    rock = np.array([0.50, 0.49, 0.45]); floor = np.array([0.20, 0.27, 0.15])
    col = mud + (grassland - mud) * PW[..., None]
    col = col + (egrass - col) * (G[..., None] * 0.8)
    col = col + (floor - col) * (np.clip(J, 0, 1)[..., None] * 0.85)                       # the ground under the canopy
    rk = np.clip((F['SL'] - 30) / 18.0, 0, 1)[..., None] * (1 - J[..., None] * 0.7)
    col = col + (rock - col) * rk
    col = col * (0.92 + 0.10 * n1 + 0.07 * n2)
    # elephant grass stipple
    st = (fbm(X / 26.0, Y / 9.0, 3.1, 2, seed=23) > 0.25) & (G > 0.3)
    col[st] *= 0.9
    sh = hillshade(F, zf=2.2)
    img = col * (0.50 + 0.58 * sh[..., None])
    # contours: every 40 u faint, every 200 u stronger
    for step, k in ((40.0, 0.94), (200.0, 0.86)):
        gr_ = np.hypot(F['gx'], F['gy']) * V.upp + 1e-6
        c = np.abs((Z - 17.0) / step - np.round((Z - 17.0) / step)) * step / gr_
        img[(c < 0.55) & ~F['water'] & (F['kd'] > 40) & (gr_ > 0.02 * V.upp)] *= k
    # roads: the dirt band, lighter than the mud, with dark verges
    rd, hw = F['rd'], F['hw']
    road = np.clip((hw + V.upp - rd) / (V.upp * 1.5), 0, 1)[..., None] * (hw > 0)[..., None]
    wide = (hw > 50)[..., None]
    rc = np.where(wide, np.array([0.70, 0.60, 0.43]), np.array([0.60, 0.53, 0.38]))
    verge = np.clip(1 - np.abs(rd - hw - 12) / 14.0, 0, 1)[..., None] * 0.25
    img = img * (1 - verge)
    img = img + (rc * (0.9 + 0.1 * n2) - img) * road * np.where(wide, 0.95, 0.75)
    # water: muddy monsoon river, paddies as mirrors with dikes, the marsh pools
    deep = np.clip((np.where(X < LY.FALL_X, LY.UPPER_WATER_Z, LY.WATER_Z) - Z) / 30.0, 0, 1)[..., None]
    wcol = np.array([0.33, 0.44, 0.43]) * (1 - deep) + np.array([0.19, 0.31, 0.35]) * deep
    ripple = 1 + 0.07 * fbm(X / 160.0, (Y - LY.river_y(X)) / 30.0, 2.2, 3, seed=24)[..., None]
    wm = ndimage.gaussian_filter(F['water'].astype(np.float32), 0.8 * ss)[..., None]
    img = img * (1 - wm) + wcol * ripple * wm
    shore = (ndimage.binary_dilation(F['water'], iterations=ss) & ~F['water'])
    img[shore] = img[shore] * 0.55 + np.array([0.74, 0.69, 0.55]) * 0.45
    pm = F['paddy']
    img[pm] = np.array([0.36, 0.50, 0.45]) * (0.95 + 0.12 * n2[pm]) * 1.0
    rice = pm & (((X / 22.0).astype(int) + (F['yr'] / 22.0).astype(int)) % 2 == 0)
    img[rice] = img[rice] * 0.80 + np.array([0.45, 0.62, 0.25]) * 0.20
    img[F['dike']] = np.array([0.56, 0.50, 0.34]) * (0.9 + 0.1 * n2[F['dike']])
    # the fall: white water at the lip and in the pool
    fall = F['river'] & (np.abs(X - LY.FALL_X) < 70)
    img[fall] = (0.90, 0.93, 0.92)
    foam = F['river'] & (X > LY.FALL_X) & (X < LY.FALL_X + 320) & (fbm(X / 40.0, Y / 40.0, 1.3, 2, seed=25) > 0.05)
    img[foam] = img[foam] * 0.5 + 0.45
    canvas = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).convert('RGBA')
    M, Hh = V.W, V.H
    px, plen = V.px, V.plen

    # ---- built things under the canopy layer
    lay = Image.new('RGBA', (M, Hh), (0, 0, 0, 0)); dr = ImageDraw.Draw(lay)
    shadow = Image.new('L', (M, Hh), 0); dsh = ImageDraw.Draw(shadow)

    def poly(P, **kw): dr.polygon([px(*p) for p in P], **kw)

    def disc(x, y, r, **kw):
        c = px(x, y); rr = plen(r); dr.ellipse([c[0] - rr, c[1] - rr, c[0] + rr, c[1] + rr], **kw)

    def sh_poly(P, off=30.0, a=150): dsh.polygon([px(p[0] + off, p[1] - off) for p in P], fill=a)
    lw = max(1, int(round(ss)))
    del LABEL_BOXES[:]
    if not W_:                                                 # (W7: bridge, huts, temple, hulk and plantation come from the map)
        # bridge: deck, truss shadows, the burnt truck
        bx, by = LY.BRIDGE_X, LY.BRIDGE_Y; hl = LY.BRIDGE_LEN / 2
        deck = [(bx - 62, by - hl), (bx + 62, by - hl), (bx + 62, by + hl), (bx - 62, by + hl)]
        sh_poly(deck, 46, 170)
        poly(deck, fill=(132, 126, 112, 255), outline=(40, 38, 34, 255), width=lw)
        for k in range(11):
            yy = by - hl + 2 * hl * k / 10
            dr.line([px(bx - 62, yy), px(bx + 62, yy)], fill=(64, 60, 54, 255), width=lw)
            if k < 10: dr.line([px(bx - 62, yy), px(bx + 62, yy + 2 * hl / 10)], fill=(84, 80, 72, 255), width=lw)
        poly(rect_pts(bx + 8, by + 40, 70, 150, 8), fill=(52, 46, 40, 255))
        poly(rect_pts(bx + 150, by - LY.BANK_W - 160, 150, 120, 0), fill=(150, 146, 136, 255), outline=(50, 48, 44, 255), width=lw)      # French bunker
        # village: thatch roofs with ridge lines
        for (hx, hy, w, d, yaw) in village_huts():
            P = rect_pts(hx, hy, w, d, yaw); sh_poly(P, 26, 150)
            poly(P, fill=(164, 138, 84, 255), outline=(70, 56, 34, 255), width=lw)
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            dr.line([px(hx - c * w / 2, hy - s * w / 2), px(hx + c * w / 2, hy + s * w / 2)], fill=(104, 84, 50, 255), width=lw)
        # temple: outer wall, galleries, the central tower
        tx, ty = LY.TEMPLE
        for sz, colr, wd in ((330, (128, 124, 112, 255), 3), (210, (150, 146, 132, 255), 2)):
            P = rect_pts(tx, ty, sz * 2, sz * 2, 0); dr.polygon([px(*p) for p in P], outline=colr, width=wd * lw)
        P = rect_pts(tx, ty, 150, 150, 45); sh_poly(P, 60, 190); poly(P, fill=(168, 162, 146, 255), outline=(60, 58, 52, 255), width=lw)
        P = rect_pts(tx, ty, 70, 70, 0); poly(P, fill=(196, 190, 172, 255))
        for a in range(4):
            gx_, gy_ = tx + 330 * math.cos(a * math.pi / 2), ty + 330 * math.sin(a * math.pi / 2)
            poly(rect_pts(gx_, gy_, 90, 90, 0), fill=(150, 146, 132, 255), outline=(60, 58, 52, 255), width=lw)
        # crash site: the C-123 hulk (fuselage, one wing, tail) and the skid scar
        cx, cy = LY.CRASH
        scar = [(cx - 700, cy + 160), (cx - 120, cy + 30)]
        dr.line([px(*scar[0]), px(*scar[1])], fill=(74, 60, 44, 200), width=int(plen(70)))
        for P, colr in ((rect_pts(cx + 40, cy, 620, 96, -12), (150, 152, 146, 255)), (rect_pts(cx + 90, cy + 190, 150, 380, -18), (140, 142, 136, 255)),
                        (rect_pts(cx - 250, cy + 56, 70, 250, -12), (132, 134, 128, 255)), (rect_pts(cx + 420, cy - 300, 330, 120, 40), (126, 128, 122, 255))):
            sh_poly(P, 30, 150); poly(P, fill=colr, outline=(40, 40, 38, 255), width=lw)
        # rubber plantation rows south of the crash site
        for r in range(7):
            for k in range(12):
                x_ = cx - 600 + k * 105; y_ = cy - 330 - r * 95
                if math.hypot(x_ - cx, y_ - cy) < LY.CRASH_R + 380: disc(x_, y_, 30, fill=(44, 82, 40, 255))
    # CT firebase
    fb = LY.firebase(); c = fb['centre']
    wire = [(c[0] + fb['wire_r'] * math.cos(t), c[1] + fb['wire_r'] * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 49)[:-1]]
    for r_, colr, wd in ((fb['wire_r'] + 18, (40, 38, 34, 255), 1), (fb['wire_r'], (196, 186, 150, 255), 2), (fb['wire_r'] - 20, (40, 38, 34, 255), 1)):
        P = [(c[0] + r_ * math.cos(t), c[1] + r_ * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 73)]
        dr.line([px(*p) for p in P], fill=colr, width=wd * lw)
    # PLAN_SPAWN SP3: the T palisade, spawn screens, CT-R / CT-G AS BUILT (out/perimeter.json, written by mv_perimeter.build);
    # the planned lines (tools/layout_perim.py) only when the json is not there
    _pj = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'perimeter.json')
    try:
        PB = json.load(open(_pj)) if os.path.isfile(_pj) else None
    except (OSError, ValueError):
        PB = None
    if PB is not None:
        for run_ in PB['t_runs']:
            dr.line([px(*p) for p in run_], fill=(46, 36, 24, 255), width=3 * lw)
            dr.line([px(*p) for p in run_], fill=(164, 132, 82, 255), width=lw)
        for pc_ in PB['pieces']:
            colr_ = {'CT-R': (150, 140, 110, 255), 'CT-G': (186, 168, 128, 255)}.get(pc_['kind'], (120, 96, 60, 255))
            dr.line([px(*pc_['a']), px(*pc_['b'])], fill=colr_, width=2 * lw)
    else:
        try:
            import layout_perim as LPm
        except ImportError:
            LPm = None
        if LPm is not None and LPm.ON:
            ex = LPm.export()
            for run_ in ex['t']['runs']:
                dr.line([px(*p) for p in run_], fill=(46, 36, 24, 255), width=3 * lw)
                dr.line([px(*p) for p in run_], fill=(164, 132, 82, 255), width=lw)
            gw_ = ex['ct']['gate_wall']; dr.line([px(*gw_[0]), px(*gw_[1])], fill=(186, 168, 128, 255), width=2 * lw)
    pr = fb.get('pit_r', 110.0)
    for g_ in fb['guns']:
        gx_, gy_ = g_[0], g_[1]
        disc(gx_, gy_, pr, fill=(186, 168, 128, 255), outline=(60, 52, 40, 255), width=lw); disc(gx_, gy_, pr - 26, fill=(96, 82, 62, 255))
        a = math.atan2(LY.T_BASE[1] - gy_, LY.T_BASE[0] - gx_)
        dr.line([px(gx_ - 30 * math.cos(a), gy_ - 30 * math.sin(a)), px(gx_ + 70 * math.cos(a), gy_ + 70 * math.sin(a))], fill=(34, 40, 30, 255), width=max(2, int(plen(14))))
    ps = 600.0 * fb.get('pad_scale', 0.5)
    for i_, q_ in enumerate(fb['pads']):
        qx, qy = q_[0], q_[1]
        P = rect_pts(qx, qy, ps, ps, fb.get('pad_angles', [0, 0, 0, 0])[i_ % 4]); poly(P, fill=(120, 116, 104, 255), outline=(60, 58, 52, 255), width=lw)
        f = font(plen(ps * 0.6)); dr.text(px(qx, qy), 'H', font=f, fill=(226, 220, 196, 255), anchor='mm')
    if not W_:                                                 # (W7: the real buildings come from the map)
        for i, b_ in enumerate(fb['bunkers']):
            bx_, by_ = b_[0], b_[1]
            P = rect_pts(bx_, by_, 120, 90, math.degrees(math.atan2(by_ - c[1], bx_ - c[0])) + 90); sh_poly(P, 18, 150)
            poly(P, fill=(150, 132, 96, 255), outline=(60, 50, 36, 255), width=lw)
        for P, colr in ((rect_pts(fb['fdc'][0], fb['fdc'][1], 170, 120, 0), (140, 124, 92, 255)), (rect_pts(fb['toc'][0], fb['toc'][1], 190, 130, 30), (116, 122, 96, 255)),
                        (rect_pts(fb['ammo'][0], fb['ammo'][1], 110, 90, 0), (130, 114, 84, 255))) + tuple((rect_pts(t[0], t[1], 200, 110, 0), (112, 118, 88, 255)) for t in fb['tents']):
            sh_poly(P, 20, 150); poly(P, fill=colr, outline=(50, 46, 36, 255), width=lw)
        for key in ('tower', 'quad50'):
            if key in fb: disc(fb[key][0], fb[key][1], 50, fill=(110, 96, 70, 255), outline=(40, 34, 26, 255), width=lw)
        if hasattr(LY, 'FARM'):
            for k_ in range(4):
                P = rect_pts(LY.FARM[0] + (k_ % 2) * 230 - 115, LY.FARM[1] + (k_ // 2) * 190 - 95, 170, 110, 20 + 50 * k_); sh_poly(P, 24, 150)
                poly(P, fill=(164, 138, 84, 255), outline=(70, 56, 34, 255), width=lw)
    # T camp: rocket pits, pads (PT9: marked H, no netting), the command post, hooches
    cp = LY.camp(); c2 = cp['centre']
    for g_ in cp['rockets']:
        gx_, gy_ = g_[0], g_[1]
        disc(gx_, gy_, cp.get('pit_r', 74.0), fill=(112, 96, 68, 255), outline=(60, 50, 36, 255), width=lw)
        a = math.atan2(LY.CT_BASE[1] - gy_, LY.CT_BASE[0] - gx_)
        dr.line([px(gx_ - 40 * math.cos(a), gy_ - 40 * math.sin(a)), px(gx_ + 60 * math.cos(a), gy_ + 60 * math.sin(a))], fill=(40, 44, 34, 255), width=max(2, int(plen(10))))
    # PT9 issue 5: the T pads as they are built (tools/p_base.py helipad_t): swept earth, the lime-washed H with its strokes along the
    # helicopter's axis (pad_yaw), whitewashed stones in a ring at r 212 (was netting hatch: no pad has ever had a net over it)
    pyaw = math.radians(cp.get('pad_yaw', 0.0)); cy_, sy_ = math.cos(pyaw), math.sin(pyaw)
    for q_ in cp['pads']:
        qx, qy = q_[0], q_[1]
        loc = lambda a, b: (qx + cy_ * a - sy_ * b, qy + sy_ * a + cy_ * b)
        disc(qx, qy, 236, fill=(150, 128, 92, 255))
        for (x0_, y0_, x1_, y1_) in ((-140, 60, 140, 120), (-140, -120, 140, -60), (-25, -60, 25, 60)):
            poly([loc(x0_, y0_), loc(x1_, y0_), loc(x1_, y1_), loc(x0_, y1_)], fill=(236, 232, 214, 255))
        for k in range(28):
            t_ = 2 * math.pi * k / 28; disc(qx + 212 * math.cos(t_), qy + 212 * math.sin(t_), 11, fill=(232, 228, 210, 255))
    # PT9 issue 6: the command post and munitions reserve on the old west pad (layout.camp()['cmd'])
    cw_ = LY.cmd_world(cp.get('cmd')) if hasattr(LY, 'cmd_world') else {}
    if cw_:
        fa = cp['cmd']['face']
        for (b_x, b_y) in cw_['bays']:
            disc(b_x, b_y, cp['cmd']['bay_r'] + 26, fill=(128, 108, 76, 255), outline=(66, 54, 38, 255), width=lw); disc(b_x, b_y, cp['cmd']['bay_r'] - 10, fill=(100, 84, 60, 255))
        if not W_:                                             # (the hut, hooch and nets come from the map in world mode)
            ya_ = cw_.get('yaw', {}); ns_ = cw_.get('net_scale', {})       # (PT9 review: the real footprints, camp_hut 316 x 244, hooch_c 308 x 237)
            for key, w_, d_, colr in (('hut', 316, 244, (150, 128, 80, 255)), ('hooch', 308, 237, (150, 128, 80, 255)), ('pol', 140, 90, (120, 110, 90, 255))):
                P = rect_pts(cw_[key][0], cw_[key][1], w_, d_, ya_.get(key, fa)); sh_poly(P, 22, 140); poly(P, fill=colr, outline=(70, 56, 34, 255), width=lw)
            for key in ('net_hut', 'net_bays'):
                s_ = ns_.get(key, 1.0)
                poly(rect_pts(cw_[key][0], cw_[key][1], 560 * s_, 420 * s_, ya_.get(key, fa)), fill=(70, 90, 50, 150), outline=(50, 64, 36, 255), width=lw)
    if not W_:
        for h_ in cp['hooches']:
            hx, hy = h_[0], h_[1]
            P = rect_pts(hx, hy, 190, 120, h_[2] if len(h_) > 2 else (hx * 7 + hy) % 180); sh_poly(P, 22, 140); poly(P, fill=(150, 128, 80, 255), outline=(70, 56, 34, 255), width=lw)
    for a_ in cp['aa']:
        ax_, ay_ = a_[0], a_[1]
        disc(ax_, ay_, 70, fill=(120, 104, 74, 255), outline=(50, 44, 32, 255), width=lw)
    for t_ in LY.TUNNEL_PORTALS:
        tx_, ty_ = t_[0], t_[1]
        c_ = px(tx_, ty_); r = plen(46)
        dr.pieslice([c_[0] - r, c_[1] - r, c_[0] + r, c_[1] + r], 180, 360, fill=(24, 18, 12, 255), outline=(206, 186, 140, 255), width=lw)
    for g_ in LY.mounted_guns():
        mx, my = g_[2][0], g_[2][1]
        disc(mx, my, 44, fill=(186, 168, 128, 255), outline=(50, 44, 32, 255), width=lw)
    # craters
    for (qx, qy, r, dep) in LY.CRATERS:
        disc(qx, qy, r * 0.8, fill=(70, 56, 40, 120)); disc(qx + r * 0.1, qy - r * 0.1, r * 0.45, fill=(52, 42, 30, 140))

    # ---- canopy: one crown per tree, drawn over the ground with soft shadows
    crowns = Image.new('RGBA', (M, Hh), (0, 0, 0, 0)); dc = ImageDraw.Draw(crowns)
    if W_:                                                     # overhaul 6 W7: the trees the map places, where it places them
        world_trees(W_, px, plen, dsh, dc)
    else:
        rng = np.random.RandomState(1968)
        sp = 104.0
        gx0 = math.floor(V.x0 / sp) * sp; gy1 = math.ceil(V.y0 / sp) * sp
        nx = int(V.W * V.upp / sp) + 3; ny = int(V.H * V.upp / sp) + 3
        cxs = gx0 + (np.arange(nx)[None, :] + rng.uniform(0.1, 0.9, (ny, nx))) * sp
        cys = gy1 - (np.arange(ny)[:, None] + rng.uniform(0.1, 0.9, (ny, nx))) * sp
        m = master()
        jn = m['J'].shape[0]
        jc = ndimage.map_coordinates(m['J'], [(EXT - cys) / (2 * EXT) * jn - 0.5, (cxs + EXT) / (2 * EXT) * jn - 0.5], order=1, mode='nearest')
        keep = rng.uniform(0, 1, jc.shape) < np.clip(jc * 1.25, 0, 1) ** 0.8
        rad = rng.uniform(54, 96, jc.shape) * (0.8 + 0.35 * jc); tone = rng.uniform(0.82, 1.18, jc.shape)
        trees = sorted(zip(cxs[keep], cys[keep], rad[keep], tone[keep]), key=lambda t: -t[2])
        for (x, y, r, tn) in trees:
            p = px(x + r * 0.45, y - r * 0.45); rr = plen(r)
            dsh.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=150)
        for (x, y, r, tn) in trees:
            p = px(x, y); rr = plen(r)
            b = np.array([38, 74, 34]) * tn
            for k, f_ in enumerate((1.0, 0.70, 0.38)):
                cc = np.clip(b * (1 + 0.24 * k), 0, 255).astype(int); off = rr * 0.20 * k
                dc.ellipse([p[0] - rr * f_ - off, p[1] - rr * f_ - off, p[0] + rr * f_ - off, p[1] + rr * f_ - off], fill=(int(cc[0]), int(cc[1]), int(cc[2]), 255))
        # palms along the river
        for xw in np.arange(V.x0 + 60, V.x0 + V.W * V.upp, 170.0):
            for side in (-1, 1):
                if rng.rand() < 0.55 and abs(xw - LY.BRIDGE_X) > 300 and LY.FALL_X + 200 < xw < LY.MARSH_X0:
                    yy = float(LY.river_y(xw)) + side * (LY.BANK_W + rng.uniform(20, 90)); p = px(xw + rng.uniform(-50, 50), yy); rr = plen(34)
                    for k in range(6):
                        a = k * math.pi / 3 + xw
                        dc.line([p, (p[0] + rr * math.cos(a), p[1] + rr * math.sin(a))], fill=(64, 110, 48, 255), width=max(2, int(plen(12))))

    # ---- karst towers: long shadows, fluted cliff ring, lit crown
    kl = Image.new('RGBA', (M, Hh), (0, 0, 0, 0)); dk = ImageDraw.Draw(kl)
    for k in LY.KARST:
        pts, top = karst_outline(k)
        L = k[3] * 0.42                                        # shadow length: the towers are tall
        hull = [px(p[0] + L * t, p[1] - L * t) for t in (0, 0.5, 1.0) for p in (pts if t < 1 else top)]
        for t in np.linspace(0, 1, 12):
            f_ = 1 - 0.48 * t
            dsh.polygon([px(k[0] + (p[0] - k[0]) * f_ + L * t, k[1] + (p[1] - k[1]) * f_ - L * t) for p in pts], fill=205)
    for k in LY.KARST:
        pts, top = karst_outline(k)
        dk.polygon([px(*p) for p in pts], fill=(96, 98, 92, 255), outline=(30, 32, 30, 255), width=lw)
        n = len(pts)
        for i in range(n):                                     # cliff faces: lit north-west, dark south-east
            a = 2 * math.pi * i / n
            lit = 0.5 + 0.5 * math.cos(a - math.radians(135))
            g = int(70 + 110 * lit)
            dk.polygon([px(*pts[i]), px(*pts[(i + 1) % n]), px(*top[(i + 1) % n]), px(*top[i])], fill=(g, g, int(g * 0.94), 255))
            if i % 3 == 0: dk.line([px(*pts[i]), px(*top[i])], fill=(40, 42, 40, 150), width=lw)
        land = k[4] in LY.KARST_LANDABLE
        dk.polygon([px(*p) for p in top], fill=(86, 122, 66, 255) if land else (120, 128, 104, 255), outline=(34, 44, 30, 255), width=lw)
        rr = np.random.RandomState(300 + k[4])
        for _ in range(9):                                     # scrub on the crown
            a, r_ = rr.uniform(0, 6.28), rr.uniform(0, k[2] * 0.36); c_ = px(k[0] + r_ * math.cos(a), k[1] + r_ * math.sin(a)); q = plen(rr.uniform(22, 44))
            dk.ellipse([c_[0] - q, c_[1] - q, c_[0] + q, c_[1] + q], fill=(54, 96, 46, 255))

    shadow = shadow.filter(ImageFilter.GaussianBlur(plen(22)))
    g = np.asarray(canvas, np.float32)
    g[..., :3] *= (1 - 0.50 * (np.asarray(shadow, np.float32) / 255.0)[..., None])
    out = Image.fromarray(g.clip(0, 255).astype(np.uint8))
    out = Image.alpha_composite(out, lay)
    cr = np.asarray(crowns, np.float32)                       # the canopy takes the hill shading too, so the valley sides read
    cr[..., :3] *= (0.62 + 0.46 * np.clip(sh, 0, 1.3))[..., None]
    out = Image.alpha_composite(out, Image.fromarray(cr.clip(0, 255).astype(np.uint8)))
    if W_: out = world_structures(W_, V, F, out)
    # tower shadows fall over the canopy too
    ks = Image.new('L', (M, Hh), 0); dks = ImageDraw.Draw(ks)
    for k in LY.KARST:
        pts, top = karst_outline(k); L = k[3] * 0.42
        for t in np.linspace(0, 1, 12):
            f_ = 1 - 0.48 * t
            dks.polygon([px(k[0] + (p[0] - k[0]) * f_ + L * t, k[1] + (p[1] - k[1]) * f_ - L * t) for p in pts], fill=255)
    ks = ks.filter(ImageFilter.GaussianBlur(plen(16)))
    o = np.asarray(out, np.float32); o[..., :3] *= (1 - 0.42 * (np.asarray(ks, np.float32) / 255.0)[..., None])
    out = Image.alpha_composite(Image.fromarray(o.clip(0, 255).astype(np.uint8)), kl)

    # ---- the play space is bright, the valley sides beyond it dimmed. Overhaul 6 W7: the foot area (layout.FOOT, the W2 line of
    # collapsed walls) is the bright part; the freed band between it and the ring wall (helicopters only) a little dimmer; beyond the
    # ring (the moat and the valley sides) dimmed as before. A dashed line marks the FOOT line where it is not the ring itself.
    if dim_outside:
        o = np.asarray(out, np.float32)[..., :3]
        fd = LY.foot_dist(X, Y); rd_ = LY.ring_dist(X, Y)
        pf = np.clip(-fd / 90.0 + 0.5, 0, 1)[..., None]              # 1 inside the foot area
        pr_ = np.clip(-rd_ / 90.0 + 0.5, 0, 1)[..., None]            # 1 inside the ring wall's centre line
        lum = o.mean(-1, keepdims=True)
        # (round 6 J1) the corner cuts made the band 3.6 M u2 bigger and it is heli-only: a little darker, and the FOOT line's dashes
        # brighter, so the edge of the foot area reads at a glance on the HUD radar. MV_RADAR_BAND=0: the W7 look (0.80, alpha 170)
        band_on = os.environ.get('MV_RADAR_BAND', '1') != '0'
        band = (o * 0.80 + lum * 0.20) * (0.68 if band_on else 0.80)
        dim = (o * 0.55 + lum * 0.45) * 0.58
        o = o * pf + band * (1 - pf) * pr_ + dim * (1 - pf) * (1 - pr_)
        out = Image.fromarray(o.clip(0, 255).astype(np.uint8)).convert('RGBA')
        dr = ImageDraw.Draw(out)
        for (a0, b0) in LY.foot_lines():
            a_, b_ = px(*a0), px(*b0)
            n = max(1, int(math.hypot(b_[0] - a_[0], b_[1] - a_[1]) / (12 * ss)))
            for k in range(0, n, 2):
                dr.line([(a_[0] + (b_[0] - a_[0]) * k / n, a_[1] + (b_[1] - a_[1]) * k / n), (a_[0] + (b_[0] - a_[0]) * (k + 1) / n, a_[1] + (b_[1] - a_[1]) * (k + 1) / n)],
                        fill=(236, 214, 150, 235 if band_on else 170), width=lw)
    clean = out.copy()
    ov = Image.new('RGBA', (M, Hh), (0, 0, 0, 0)); dr = ImageDraw.Draw(ov)
    ink = (236, 226, 192)
    # base tints: a soft team-coloured ring so each side's ground reads at a glance
    for cen, r_, colr in ((LY.CT_BASE, LY.CT_PLATEAU_R + 60, CT_COL), (LY.T_BASE, LY.T_PLATEAU_R + 60, T_COL)):
        c_ = px(*cen); rr = plen(r_)
        dr.ellipse([c_[0] - rr, c_[1] - rr, c_[0] + rr, c_[1] + rr], outline=colr + (230,), width=3 * lw)
    if flag_badges and not radar:
        for l, name, (fx, fy) in flag_points():
            c_ = px(fx, fy); rr = plen(LY.FLAG_R)
            for k in range(0, 36, 2):                         # dashed capture radius
                dr.arc([c_[0] - rr, c_[1] - rr, c_[0] + rr, c_[1] + rr], k * 10, k * 10 + 10, fill=(255, 255, 255, 210), width=2 * lw)
            q = 13 * ss * label_scale
            dr.ellipse([c_[0] - q, c_[1] - q, c_[0] + q, c_[1] + q], fill=(24, 26, 22, 235), outline=(255, 255, 255, 255), width=2 * lw)
            dr.text((c_[0], c_[1] + ss * 0.5), l.upper(), font=font(17 * ss * label_scale), fill=(255, 255, 255, 255), anchor='mm')
    out = Image.alpha_composite(out, ov)
    if labels:
        fs = lambda s_: font(s_ * ss * label_scale)
        for l, name, (fx, fy) in (() if radar else flag_points()):
            dy = -LY.FLAG_R - 150 if l in ('a', 'e') else LY.FLAG_R + 150
            spaced(out, px(fx, fy + dy), name.upper(), fs(12), ink + (235,), 0.14, w=ss)
        spaced(out, px(LY.CT_BASE[0], LY.CT_BASE[1] - LY.CT_PLATEAU_R - 190), 'FIREBASE', fs(14), CT_COL + (255,), 0.22, w=ss)
        spaced(out, px(LY.T_BASE[0], LY.T_BASE[1] + LY.T_PLATEAU_R + 210), 'CAMP', fs(14), T_COL + (255,), 0.22, w=ss)
        xr = 3650.0; sl_ = math.degrees(math.atan(float(LY.river_dir(xr)[1] / LY.river_dir(xr)[0])))
        spaced(out, px(xr, float(LY.river_y(xr))), 'S O N G   M U A', font(10 * ss * label_scale, serif=True), (196, 226, 232, 215), 0.2, rot=sl_, w=ss)
        spaced(out, px(LY.FALL_X + 330, float(LY.river_y(LY.FALL_X)) + 420), 'FALLS', fs(10), ink + (200,), 0.2, w=ss)
        spaced(out, px(5650, float(LY.river_y(5650)) - 560), 'MARSH', fs(10), ink + (200,), 0.2, w=ss)
        for k in LY.KARST:
            if k[4] in LY.KARST_LANDABLE: spaced(out, px(k[0], k[1] - k[2] - 110), 'LZ %d' % (LY.gz(k[0], k[1]) + k[3]), fs(9), ink + (210,), 0.1, w=ss)
    if grid and not radar:
        dr = ImageDraw.Draw(out)
        fG = font(11 * ss * label_scale)
        for k in range(17):
            wx = -EXT + 2 * EXT * k / 16
            a_, b_ = px(wx, EXT), px(wx, -EXT); dr.line([a_, b_], fill=ink + (50,), width=1)
            a_, b_ = px(-EXT, wx), px(EXT, wx); dr.line([a_, b_], fill=ink + (50,), width=1)
        for k in range(16):
            wx = -EXT + 2 * EXT * (k + 0.5) / 16
            c_ = px(wx, EXT); dr.text((c_[0], max(c_[1], 0) + 9 * ss), chr(65 + k), font=fG, fill=ink + (190,), anchor='mm', stroke_width=ss, stroke_fill=(0, 0, 0, 150))
            c_ = px(-EXT, -wx); dr.text((max(c_[0], 0) + 9 * ss, c_[1]), str(k + 1), font=fG, fill=ink + (190,), anchor='mm', stroke_width=ss, stroke_fill=(0, 0, 0, 150))
    if radar:
        marks = radar_marks(V, ss, grid=grid, flags=flag_badges).resize((v.W, v.H), Image.LANCZOS)
        return Image.alpha_composite(finish(out, v, ss).convert('RGBA'), marks).convert('RGB'), finish(clean, v, ss)
    return finish(out, v, ss), finish(clean, v, ss)


GRID_N = 16                       # the script's gridRef() / !pos grid: A-P across (west -> east), 1-16 down (north -> south)
FLAG_PLATE_BELOW = ('a', 'e')     # flags whose name plate goes under the disc (the rest above), clear of roads and the river


def radar_marks(V, ss, grid=True, flags=True):
    """overhaul 2: the grid squares and the flags on a transparent layer (V.W x V.H, ss x the shipped size), drawn after finish()
    so the grain and vignette never touch them. Sizes below are in shipped (1024) pixels.
    - grid: every line a cream 1 px stroke on a 3 px dark halo (reads on jungle and on paddy alike), every 4th line heavier;
      each square named in its lower-right corner ("F7", 12 px, outlined) so the minimap, zoomed in, always shows where you are;
      A..P along a dark band at the top and 1..16 down a band at the left (the big overview).
    - flags: a 19 px disc with the letter (24 px) and a white ring, the dashed capture radius, and a dark plate with
      "A  PADDIES" in 15 px outlined text; squares under a disc or plate skip their own name."""
    M, Hh = V.W, V.H; px, plen = V.px, V.plen
    k_ = lambda a: int(round(a * ss))
    lay = Image.new('RGBA', (M, Hh), (0, 0, 0, 0)); dr = ImageDraw.Draw(lay)
    ink = (240, 232, 200); dark = (8, 10, 6)
    cell = M / GRID_N
    taken = [tuple(b) for b in LABEL_BOXES]                       # boxes the square names keep clear of: the map's own labels,
    bases = [(px(*LY.CT_BASE), plen(LY.CT_PLATEAU_R * 0.85)), (px(*LY.T_BASE), plen(LY.T_PLATEAU_R * 0.6))]   # the firebase pads

    def hit(b): return any(not (b[2] < t[0] or b[0] > t[2] or b[3] < t[1] or b[1] > t[3]) for t in taken)
    if grid:
        for k in range(GRID_N + 1):
            major = k % 4 == 0
            q = int(round(k * cell))
            for w, col in ((k_(3.2 if major else 2.6), dark + (120 if major else 85,)), (k_(1.6 if major else 1.0), ink + (175 if major else 120,))):
                dr.line([(q, 0), (q, Hh)], fill=col, width=w); dr.line([(0, q), (M, q)], fill=col, width=w)
    if flags:
        fL = font(24 * ss, weight='Bold'); fN = font(15 * ss, weight='Bold SemiCondensed')
        for l, name, (fx, fy) in flag_points():
            c_ = px(fx, fy); rr = plen(LY.FLAG_R)
            for a in range(0, 360, 20):                          # dashed capture radius, dark under light
                dr.arc([c_[0] - rr, c_[1] - rr, c_[0] + rr, c_[1] + rr], a, a + 11, fill=dark + (150,), width=k_(3.4))
                dr.arc([c_[0] - rr, c_[1] - rr, c_[0] + rr, c_[1] + rr], a, a + 11, fill=(255, 255, 255, 235), width=k_(1.6))
            q = k_(19)
            dr.ellipse([c_[0] - q - k_(2), c_[1] - q - k_(2), c_[0] + q + k_(2), c_[1] + q + k_(2)], fill=dark + (200,))
            dr.ellipse([c_[0] - q, c_[1] - q, c_[0] + q, c_[1] + q], fill=(22, 26, 20, 240), outline=(255, 255, 255, 255), width=k_(2.2))
            dr.text((c_[0], c_[1] + k_(1)), l.upper(), font=fL, fill=(255, 255, 255, 255), anchor='mm', stroke_width=k_(1), stroke_fill=dark + (255,))
            taken.append((c_[0] - q - k_(4), c_[1] - q - k_(4), c_[0] + q + k_(4), c_[1] + q + k_(4)))
            s_ = '%s  %s' % (l.upper(), name.upper())
            tw = fN.getlength(s_) + k_(1.4) * (len(s_) - 1); ph = k_(22); pw = tw + k_(16)
            cy = c_[1] + (q + k_(8) + ph / 2) * (1 if l in FLAG_PLATE_BELOW else -1)
            box = (c_[0] - pw / 2, cy - ph / 2, c_[0] + pw / 2, cy + ph / 2)
            dr.rounded_rectangle(box, radius=k_(4), fill=(14, 18, 12, 215), outline=ink + (230,), width=k_(1.2))
            x = c_[0] - tw / 2
            for i, ch in enumerate(s_):                          # letter-spaced, the flag letter in amber
                dr.text((x, cy + k_(0.5)), ch, font=fN, fill=(246, 196, 90, 255) if i == 0 else (255, 255, 255, 255), anchor='lm',
                        stroke_width=k_(1), stroke_fill=dark + (255,))
                x += fN.getlength(ch) + k_(1.4)
            taken.append((box[0] - k_(2), box[1] - k_(2), box[2] + k_(2), box[3] + k_(2)))
    if grid:
        fC = font(12 * ss, weight='Bold SemiCondensed'); fE = font(14 * ss, weight='Bold')
        band = k_(16)
        dr.rectangle([0, 0, M, band], fill=dark + (165,)); dr.rectangle([0, band, band, Hh], fill=dark + (165,))
        dr.line([(0, band), (M, band)], fill=ink + (150,), width=k_(1)); dr.line([(band, band), (band, Hh)], fill=ink + (150,), width=k_(1))
        for k in range(GRID_N):
            m = (k + 0.5) * cell
            dr.text((m, band / 2 + k_(0.5)), chr(65 + k), font=fE, fill=ink + (255,), anchor='mm')
            dr.text((band / 2, m), str(k + 1), font=font((14 if k < 9 else 11) * ss, weight='Bold SemiCondensed'), fill=ink + (255,), anchor='mm')
        for j in range(GRID_N):
            for i in range(GRID_N):
                s_ = '%s%d' % (chr(65 + i), j + 1)
                x1, y1 = (i + 1) * cell - k_(4), (j + 1) * cell - k_(3)
                tw = fC.getlength(s_)
                b = (x1 - tw - k_(1), y1 - k_(12), x1 + k_(1), y1 + k_(1))
                cx_, cy_ = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                if hit(b) or any(math.hypot(cx_ - c[0], cy_ - c[1]) < r for c, r in bases): continue
                dr.text((x1, y1), s_, font=fC, fill=ink + (215,), anchor='rd', stroke_width=k_(1.3), stroke_fill=dark + (200,))
    return lay


def finish(img, v, ss, vignette=0.30):
    o = np.asarray(img.convert('RGB'), np.float32)
    h, w = o.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    r2 = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2
    o *= np.clip(1.05 - vignette * r2 * 0.6, 0.6, 1.05)[..., None]
    grain = ndimage.gaussian_filter(np.random.RandomState(9).rand(h // 2 + 1, w // 2 + 1), 0.8)
    grain = np.kron(grain, np.ones((2, 2)))[:h, :w] - 0.5
    o *= (1 + 0.10 * grain)[..., None]
    return Image.fromarray(o.clip(0, 255).astype(np.uint8)).resize((v.W, v.H), Image.LANCZOS)


# ================================================================ the printed map (artillery board, loading slides)
PAPER = np.array([0.905, 0.875, 0.770])


def tree_canopy(V, trees):
    """0..1 canopy cover on view V from [(x, y, crown radius, palm)]: each crown a soft disc (render_topo's vegetation tint)"""
    out = np.zeros((V.H, V.W), np.float32)
    yy, xx = np.mgrid[0:V.H, 0:V.W]
    for (x, y, r, palm) in trees:
        c = V.px(x, y); rr = max(1.0, r / V.upp)
        x0, x1 = int(max(0, c[0] - rr - 1)), int(min(V.W, c[0] + rr + 2)); y0, y1 = int(max(0, c[1] - rr - 1)), int(min(V.H, c[1] + rr + 2))
        if x1 <= x0 or y1 <= y0: continue
        d = np.hypot(xx[y0:y1, x0:x1] - c[0], yy[y0:y1, x0:x1] - c[1]) / rr
        out[y0:y1, x0:x1] = np.maximum(out[y0:y1, x0:x1], np.clip(1.25 - d, 0, 1) * (0.7 if palm else 1.0))
    return out


def render_topo(v, ss=2, grid=True, labels=True, flags=True, bases=True, label_scale=1.0, grid_labels=True, age=1.0):
    """a 1:25 000-style printed tactical map: paper, green vegetation tint, blue water, brown contours, red roads, black grid.
    Returns an RGB image v.W x v.H."""
    V = View(v.x0, v.y0, v.upp / ss, v.W * ss, v.H * ss)
    F = fields(V)
    X, Y, Z, J, G = F['X'], F['Y'], F['Z'], F['J'], F['G']
    M, Hh = V.W, V.H; px, plen = V.px, V.plen
    lw = max(1, int(round(ss * label_scale)))
    img = np.empty((Hh, M, 3)); img[:] = PAPER
    veg = np.array([0.69, 0.80, 0.58]); eg = np.array([0.86, 0.86, 0.62])
    if WORLD and WORLD.get('trees'):
        # overhaul 6 integration (W7 leftover): the green tint from the generated map's own trees (the canopy discs render_sat draws),
        # not the layout's jungle field, so the printed slides show the clearings, the freed foot band, the ruins' and outcrops' gaps
        J = tree_canopy(V, WORLD['trees'])
    js = ndimage.gaussian_filter(J, 1.5 * ss)
    img = img + (veg - img) * np.clip(js * 1.3, 0, 1)[..., None]
    img = img + (eg - img) * (np.clip(G * 1.2, 0, 1) * (1 - js))[..., None] * 0.8
    # jungle symbol stipple: small rings on a jittered grid, sparse
    sh = hillshade(F, zf=2.6)
    img *= (0.80 + 0.22 * np.clip(sh, 0, 1.25))[..., None]
    grad = np.hypot(F['gx'], F['gy']) * V.upp + 1e-6
    brown = np.array([0.62, 0.40, 0.22])
    dry = ~F['water'] & ~F['paddy'] & (F['kd'] > 0)
    for step, wd, a in ((50.0, 0.55, 0.50), (250.0, 1.05, 0.85)):
        zc = Z - 17.0                                          # off the round plateau heights (a flat at z 300 would fill solid)
        c = np.abs(zc / step - np.round(zc / step)) * step / grad
        m = np.clip((wd * ss - c) / 1.0, 0, 1) * dry * a * (grad > 0.02 * V.upp)
        img = img + (brown - img) * m[..., None]
    # water
    blue = np.array([0.62, 0.79, 0.88]); dblue = np.array([0.20, 0.40, 0.62])
    wm = ndimage.gaussian_filter(F['water'].astype(np.float32), 0.6 * ss)[..., None]
    img = img * (1 - wm) + blue * wm
    edge = ndimage.binary_dilation(F['water'], iterations=max(1, ss)) & ~ndimage.binary_erosion(F['water'], iterations=max(1, ss // 2))
    img[edge] = dblue
    mhatch = F['marsh'] & ((np.floor(Y / (36.0)) % 2) == 0)
    img[mhatch] = img[mhatch] * 0.6 + dblue * 0.4
    pd = F['paddy']
    img[pd] = np.array([0.74, 0.86, 0.84])
    ph = pd & ((np.floor((X + F['yr']) / 30.0) % 3) == 0)
    img[ph] = np.array([0.42, 0.62, 0.70])
    img[F['dike']] = np.array([0.50, 0.42, 0.30])
    fall = F['river'] & (np.abs(X - LY.FALL_X) < 40)
    img[fall] = dblue
    canvas = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).convert('RGBA')
    dr = ImageDraw.Draw(canvas)
    ink = (38, 34, 30, 255); red = (176, 52, 36, 255)
    # roads: red cased line; trails: dashed black
    for hw, pts in LY.ROADS:
        P = [px(*p) for p in pts]
        if hw > 50:
            dr.line(P, fill=ink, width=int(plen(hw * 2) + 4 * lw), joint='curve'); dr.line(P, fill=(214, 110, 70, 255), width=max(2, int(plen(hw * 2))), joint='curve')
        else:
            for a_, b_ in zip(pts[:-1], pts[1:]):
                L = math.hypot(b_[0] - a_[0], b_[1] - a_[1]); n = max(1, int(L / 90))
                for k in range(0, n, 2):
                    dr.line([px(a_[0] + (b_[0] - a_[0]) * k / n, a_[1] + (b_[1] - a_[1]) * k / n), px(a_[0] + (b_[0] - a_[0]) * (k + 1) / n, a_[1] + (b_[1] - a_[1]) * (k + 1) / n)],
                            fill=ink, width=2 * lw)
    # bridge
    bx, by = LY.BRIDGE_X, LY.BRIDGE_Y; hl = LY.BRIDGE_LEN / 2
    for s_ in (-1, 1):
        dr.line([px(bx + s_ * 95, by - hl - 60), px(bx + s_ * 70, by - hl), px(bx + s_ * 70, by + hl), px(bx + s_ * 95, by + hl + 60)], fill=ink, width=2 * lw)
    # karst: hachured rock with a spot height
    for k in LY.KARST:
        pts, top = karst_outline(k)
        dr.polygon([px(*p) for p in pts], fill=(196, 172, 140, 255), outline=ink, width=2 * lw)
        for i in range(0, len(pts), 2):
            dr.line([px(*pts[i]), px(*top[i])], fill=(104, 70, 44, 255), width=lw)
        dr.polygon([px(*p) for p in top], fill=(226, 208, 176, 255), outline=(104, 70, 44, 255), width=lw)
        if labels:
            dr.text(px(k[0], k[1]), '%d' % round((LY.gz(k[0], k[1]) + k[3]) / 10), font=font(9.5 * ss * label_scale), fill=ink, anchor='mm')
    if WORLD:
        # W7 review (W7-R4): the printed map inks the generated map's own walls, courts, temple D, buildings, sandbags and hulks
        # (the same GPU top-down raster as render_sat), not the pre-overhaul stand-ins below
        canvas = topo_ink(WORLD, V, F, canvas, lw)
        dr = ImageDraw.Draw(canvas)
    else:
        # buildings as black squares
        for (hx, hy, w, d, yaw) in village_huts(): dr.polygon([px(*p) for p in rect_pts(hx, hy, max(w, 150), max(d, 120), yaw)], fill=ink)
        tx, ty = LY.TEMPLE
        dr.polygon([px(*p) for p in rect_pts(tx, ty, 520, 520, 0)], outline=ink, width=2 * lw); dr.polygon([px(*p) for p in rect_pts(tx, ty, 170, 170, 45)], fill=ink)
        cx, cy = LY.CRASH
        dr.polygon([px(*p) for p in rect_pts(cx + 40, cy, 620, 90, -12)], fill=ink); dr.polygon([px(*p) for p in rect_pts(cx + 90, cy + 60, 130, 560, -12)], fill=ink)
    if bases:
        fb = LY.firebase(); c = fb['centre']; cp = LY.camp(); c2 = cp['centre']
        blue_i = (30, 70, 150, 255)
        for r_, wd in ((fb['wire_r'], 2),):
            c_ = px(*c); rr = plen(r_)
            for k in range(0, 72, 2): dr.arc([c_[0] - rr, c_[1] - rr, c_[0] + rr, c_[1] + rr], k * 5, k * 5 + 6, fill=blue_i, width=3 * lw)
        for g_ in fb['guns']:
            c_ = px(g_[0], g_[1]); q = plen(fb.get('pit_r', 110.0) * 0.6) + 2 * lw
            dr.ellipse([c_[0] - q, c_[1] - q, c_[0] + q, c_[1] + q], outline=blue_i, width=2 * lw); dr.ellipse([c_[0] - 2 * lw, c_[1] - 2 * lw, c_[0] + 2 * lw, c_[1] + 2 * lw], fill=blue_i)
        for q_ in fb['pads']:
            dr.polygon([px(*p) for p in rect_pts(q_[0], q_[1], 300, 300, 0)], outline=blue_i, width=2 * lw)
        c_ = px(*c2); rr = plen(LY.T_PLATEAU_R)
        for k in range(0, 72, 2): dr.arc([c_[0] - rr, c_[1] - rr, c_[0] + rr, c_[1] + rr], k * 5, k * 5 + 6, fill=red, width=3 * lw)
        for g_ in cp['rockets']:
            c_ = px(g_[0], g_[1]); q = plen(70) + 2 * lw
            dr.polygon([(c_[0], c_[1] - q), (c_[0] + q, c_[1]), (c_[0], c_[1] + q), (c_[0] - q, c_[1])], outline=red, width=2 * lw)
        for q_ in cp['pads']:
            c_ = px(q_[0], q_[1]); q = plen(180); dr.ellipse([c_[0] - q, c_[1] - q, c_[0] + q, c_[1] + q], outline=red, width=2 * lw)
    out = canvas
    if grid:
        dr = ImageDraw.Draw(out)
        for k in range(17):
            wx = -EXT + 2 * EXT * k / 16
            gw = max(1, lw // 2)
            dr.line([px(wx, EXT), px(wx, -EXT)], fill=(30, 30, 30, 105), width=gw); dr.line([px(-EXT, wx), px(EXT, wx)], fill=(30, 30, 30, 105), width=gw)
        if grid_labels:
            fG = font(11 * ss * label_scale)
            for k in range(16):
                wx = -EXT + 2 * EXT * (k + 0.5) / 16
                c_ = px(wx, EXT); dr.text((c_[0], max(c_[1], 0) + 9 * ss * label_scale), chr(65 + k), font=fG, fill=ink, anchor='mm', stroke_width=2 * ss, stroke_fill=(232, 224, 198, 255))
                c_ = px(-EXT, -wx); dr.text((max(c_[0], 0) + 10 * ss * label_scale, c_[1]), str(k + 1), font=fG, fill=ink, anchor='mm', stroke_width=2 * ss, stroke_fill=(232, 224, 198, 255))
    if flags:
        dr = ImageDraw.Draw(out)
        for l, name, (fx, fy) in flag_points():
            c_ = px(fx, fy); rr = plen(LY.FLAG_R)
            dr.ellipse([c_[0] - rr, c_[1] - rr, c_[0] + rr, c_[1] + rr], outline=(20, 20, 20, 255), width=2 * lw)
            q = 11 * ss * label_scale
            dr.ellipse([c_[0] - q, c_[1] - q, c_[0] + q, c_[1] + q], fill=(246, 238, 210, 255), outline=(20, 20, 20, 255), width=2 * lw)
            dr.text((c_[0], c_[1] + ss * 0.5), l.upper(), font=font(15 * ss * label_scale), fill=(20, 20, 20, 255), anchor='mm')
    if labels:
        halo = (232, 224, 198, 235); fs = lambda s_: font(s_ * ss * label_scale)
        for l, name, (fx, fy) in flag_points():
            dy = -LY.FLAG_R - 170 if l in ('a', 'e') else LY.FLAG_R + 170
            spaced(out, px(fx, fy + dy), name.upper(), fs(11.5), ink, 0.12, halo=halo, w=2 * ss)
        if bases:
            spaced(out, px(LY.CT_BASE[0], LY.CT_BASE[1] - LY.CT_PLATEAU_R - 200), 'FSB', fs(13), (30, 70, 150, 255), 0.2, halo=halo, w=2 * ss)
            spaced(out, px(LY.T_BASE[0], LY.T_BASE[1] + LY.T_PLATEAU_R + 220), 'CAMP', fs(13), red, 0.2, halo=halo, w=2 * ss)
        xr = 3650.0; sl_ = math.degrees(math.atan(float(LY.river_dir(xr)[1] / LY.river_dir(xr)[0])))
        spaced(out, px(xr, float(LY.river_y(xr))), 'S O N G   M U A', font(10 * ss * label_scale, serif=True), (24, 60, 120, 255), 0.2, halo=(0, 0, 0, 0), rot=sl_, w=0)
    # paper: fibres, fold lines, foxing at the edges
    o = np.asarray(out.convert('RGB'), np.float32) / 255.0
    yy, xx = np.mgrid[0:Hh, 0:M]
    fib = fbm(xx / (90.0 * ss), yy / (14.0 * ss), 0.3, 3, seed=71) * 0.035 + fbm(xx / (9.0 * ss), yy / (9.0 * ss), 1.3, 2, seed=72) * 0.03
    o *= (1 + fib * age)[..., None]
    for fx_ in (M / 3.0, 2 * M / 3.0):
        o *= (1 - 0.10 * age * np.exp(-((xx - fx_) / (1.6 * ss)) ** 2))[..., None]
    o *= (1 - 0.10 * age * np.exp(-((yy - Hh / 2.0) / (1.6 * ss)) ** 2))[..., None]
    r2 = ((xx - M / 2) / (M / 2)) ** 2 + ((yy - Hh / 2) / (Hh / 2)) ** 2
    o *= (1 - 0.16 * age * np.clip(r2 - 0.55, 0, 1))[..., None]
    o[..., 2] *= 1 - 0.05 * age * np.clip(r2, 0, 1)
    return Image.fromarray((o.clip(0, 1) * 255).astype(np.uint8)).resize((v.W, v.H), Image.LANCZOS)


VTEX = '''<!-- dmx encoding keyvalues2_noids 1 format vtex 1 -->
"CDmeVtex"
{
    "m_inputTextureArray" "element_array"
    [
        "CDmeInputTexture"
        {
            "m_name" "string" "SheetTexture"
            "m_fileName" "string" "panorama/images/overheadmaps/%(map)s_radar_psd.png"
            "m_colorSpace" "string" "srgb"
            "m_typeString" "string" "2D"
            "m_imageProcessorArray" "element_array"
            [
            ]
        }
    ]
    "m_outputTypeString" "string" "2D"
    "m_outputFormat" "string" "BGRA8888"
    "m_outputClearColor" "vector4" "0 0 0 0"
    "m_nOutputMinDimension" "int" "0"
    "m_nOutputMaxDimension" "int" "1024"
    "m_textureOutputChannelArray" "element_array"
    [
        "CDmeTextureOutputChannel"
        {
            "m_inputTextureArray" "string_array"
            [
                "SheetTexture"
            ]
            "m_srcChannels" "string" "rgba"
            "m_dstChannels" "string" "rgba"
            "m_mipAlgorithm" "CDmeImageProcessor"
            {
                "m_algorithm" "string" ""
                "m_stringArg" "string" ""
                "m_vFloat4Arg" "vector4" "0 0 0 0"
            }
            "m_outputColorSpace" "string" "srgb"
        }
    ]
    "m_vClamp" "vector3" "0 0 0"
    "m_bNoLod" "bool" "1"
}
'''


def compare(vmap, od):
    """OVERHAUL_6 W7 check: the overview against a top-down GPU render of the generated map (mv_shots.top), same square.
    Writes <od>/radar_vs_top.png (radar | render | edge overlay) and returns the numbers: the water mask's overlap (layout.py's
    river / marsh, which the radar paints, against the map's water meshes), the shift that best lines the two pictures' edges up
    (phase correlation, px), and every flag entity's place through the overview's pos_x / pos_y / scale against where the radar
    draws its flag."""
    import mv_shots as SH
    os.makedirs(od, exist_ok=True)
    sc = SH.load_scene(vmap)
    R_ = SH.Renderer(sc)
    top = SH.top(R_, os.path.join(od, 'top_render.png'), OUT_N, box=(X0, Y0 - 2 * EXT, X0 + 2 * EXT, Y0))
    rad = Image.open(os.path.join(HERE, '..', 'out', 'radar_clean.png')).convert('RGB').resize((OUT_N, OUT_N))
    # water: the map's water meshes vs the layout's water field, both on the radar's pixels
    v = View(X0, Y0, SCALE, OUT_N, OUT_N); F = fields(v)
    Wt = sc['water'].astype(np.float64)
    Gt = np.concatenate([r[:, :, :3] for k, r in sc['groups'].items() if 'mv_fall_' not in k]).astype(np.float64)
    # water and everything else together: a pixel is water where the water sheet is the top surface (the sheets run on under the banks)
    rgbw, _, _, cov = SH.top_buffers(np.concatenate([Gt, Wt]), np.concatenate([np.zeros((len(Gt), 3)), np.ones((len(Wt), 3))]),
                                     (X0, Y0 - 2 * EXT, X0 + 2 * EXT, Y0), OUT_N, OUT_N)
    wm = cov & (rgbw[..., 0] > 0.5)
    lw_ = F['water']
    inter = (wm & lw_).sum(); uni = (wm | lw_).sum()
    lay_wet = lw_ | F['paddy'] | F['dike']                         # what the layout picture knows as wet: river / marsh / oxbow, paddies
    prec = float((lw_ & wm).sum() / max(lw_.sum(), 1)); rec = float((wm & lay_wet).sum() / max(wm.sum(), 1))   # the rest (the moat) is painted from the map
    # edges -> phase correlation
    def edges(im):
        g = np.asarray(im.convert('L'), np.float32)
        e = np.hypot(ndimage.sobel(g, 0), ndimage.sobel(g, 1)); return (e - e.mean()) / (e.std() + 1e-6)
    ea, eb = edges(rad), edges(top)
    Fa = np.fft.fft2(ea); Fb = np.fft.fft2(eb); Rr = Fa * np.conj(Fb); Rr /= np.abs(Rr) + 1e-9
    pc = np.fft.ifft2(Rr).real; iy, ix = np.unravel_index(pc.argmax(), pc.shape)
    dy = iy if iy < OUT_N // 2 else iy - OUT_N; dx = ix if ix < OUT_N // 2 else ix - OUT_N
    # flags: entity origin through the overview numbers vs the radar's own flag positions (layout)
    ents = json.load(open(os.path.join(HERE, '..', 'out', 'entities.json')))
    fl = {e['name'][8:]: e['origin'] for e in ents if re.fullmatch(r'mv_flag_[a-e]', e['name'])}
    ov = open(os.path.join(HERE, '..', 'out', 'game', 'resource', 'overviews', MAP + '.txt')).read()
    px_ = float(re.search(r'"pos_x"\s+"([-\d.]+)"', ov).group(1)); py_ = float(re.search(r'"pos_y"\s+"([-\d.]+)"', ov).group(1))
    sc_ = float(re.search(r'"scale"\s+"([-\d.]+)"', ov).group(1))
    ferr = {}
    for l, name, (fx, fy) in flag_points():
        if l not in fl: continue
        ex, ey = fl[l][0], fl[l][1]
        u_e, v_e = (ex - px_) / sc_, (py_ - ey) / sc_            # where CS2 puts the flag entity on the radar picture
        u_r, v_r = (fx - X0) / SCALE, (Y0 - fy) / SCALE          # where the radar draws it (flags(): the entity when the map is read)
        lx, ly_ = dict((a, c) for a, _, c in LY.FLAGS)[l]
        ferr[l] = [round(math.hypot(u_e - u_r, v_e - v_r), 2), round(math.hypot(u_e - (lx - X0) / SCALE, v_e - (Y0 - ly_) / SCALE), 2)]   # drawn, layout point
    # the picture: radar | render | edges (radar red, render green)
    ov_ = np.zeros((OUT_N, OUT_N, 3), np.uint8)
    ov_[..., 0] = np.clip(ea * 60, 0, 255); ov_[..., 1] = np.clip(eb * 60, 0, 255)
    sheet = Image.new('RGB', (OUT_N * 3, OUT_N)); sheet.paste(rad, (0, 0)); sheet.paste(top.resize((OUT_N, OUT_N)), (OUT_N, 0)); sheet.paste(Image.fromarray(ov_), (2 * OUT_N, 0))
    sheet.save(os.path.join(od, 'radar_vs_top.png'))
    res = dict(water_iou=round(float(inter / max(uni, 1)), 3), river_on_map_water=round(prec, 3), map_water_in_layout=round(rec, 3), water_px_map=int(wm.sum()), water_px_radar=int(lw_.sum()), edge_shift_px=[int(dx), int(dy)],
               edge_peak=round(float(pc.max()), 4), flag_err_px=ferr, flag_err_note='[as drawn now, at the layout point (before W7)]', overview=dict(pos_x=px_, pos_y=py_, scale=sc_))
    json.dump(res, open(os.path.join(od, 'radar_compare.json'), 'w'), indent=1)
    print('radar vs top render: river/marsh painted from the layout %.1f %% on map water; map water the layout picture covers %.1f %% (the rest, the moat, is painted from the map; IoU river-only %.3f); edge shift %s px (peak %.4f); flag error px [drawn, layout point] %s'
          % (100 * prec, 100 * rec, res['water_iou'], res['edge_shift_px'], res['edge_peak'], ferr))
    return res


def fit_square():
    """the radar square, checked: it must hold the ring wall (+ moat), the foot area and the helicopter box (layout AIR_X / AIR_Y), and
    stay the script's 16 x 16 grid (CONFIG.BOARD.EXT, gridRef, !pos): returns (x0, y0, scale)"""
    xs = [p[0] for p in LY.RING] + [p[0] for p in LY.FOOT] + [-LY.AIR_X, LY.AIR_X]
    ys = [p[1] for p in LY.RING] + [p[1] for p in LY.FOOT] + [-LY.AIR_Y, LY.AIR_Y]
    need = max(max(abs(v) for v in xs), max(abs(v) for v in ys))
    assert need <= EXT, 'the play space (%d) no longer fits the radar square (%d)' % (need, EXT)
    return X0, Y0, SCALE, need


def main(argv):
    vmap = None
    if '--vmap' in argv:
        i = argv.index('--vmap'); vmap = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    cmp_ = '--compare' in argv; argv = [a for a in argv if a != '--compare']
    out = argv[0] if len(argv) > 0 else os.path.join(HERE, '..', 'out', 'addon')
    game = argv[1] if len(argv) > 1 else os.path.join(HERE, '..', 'out', 'game')
    vmap = vmap or os.path.join(out, 'maps', MAP + '.vmap')
    if not use_world(vmap): print('radar: no generated map at %s: drawn from layout.py alone (stand-ins)' % vmap)
    x0_, y0_, sc_, need = fit_square()
    print('radar square: x / y in [-%d, %d], pos %d %d, scale %.2f (the play space needs %d: ring, foot area, helicopter box)' % (EXT, EXT, x0_, y0_, sc_, need))
    v = View(X0, Y0, SCALE, OUT_N, OUT_N)
    # round 9 (skink52: "minimap should be higher quality"): the new picture (radar_map.py: how CS2 draws it, why its shapes are this big). MV_RADAR_OLD=1: the picture before.
    # MV_RADAR_PX=2048: the largest size CS2's own maps use; only a 4K screen at cl_radar_scale 1 gains from it, at 1080p it crawls more (one mip, no filtering)
    import radar_map as RM
    n_ = int(os.environ.get('MV_RADAR_PX', OUT_N)); sc_ = 2 * EXT / n_
    if WORLD and os.environ.get('MV_RADAR_OLD', '0') != '1': final, clean = RM.render(sys.modules[__name__], View(X0, Y0, sc_, n_, n_))
    else: n_, sc_ = OUT_N, SCALE; final, clean = render_sat(v, ss=2, radar=True)
    dst = os.path.join(out, 'panorama/images/overheadmaps'); os.makedirs(dst, exist_ok=True)
    final.save(os.path.join(dst, MAP + '_radar_psd.png'), optimize=True)
    open(os.path.join(dst, MAP + '_radar_psd.vtex'), 'w', newline='\n').write((VTEX % dict(map=MAP)).replace('"int" "1024"', '"int" "%d"' % n_))
    if RM.ALL and os.environ.get('MV_RADAR_OLD', '0') != '1':      # (25 Dec) both letterings, to compare in CS2: tools/radar_pick.py puts one or the other in place
        import radar_pick; radar_pick.keep(RM.ALL, (VTEX % dict(map=MAP)).replace('"int" "1024"', '"int" "%d"' % n_), MAP)
    # (round 6 J1) MV_RADAR_OD: where radar_clean / radar_preview / radar_region go (default ../out), so a job can stage a radar elsewhere
    od = os.environ.get('MV_RADAR_OD') or os.path.join(HERE, '..', 'out'); os.makedirs(od, exist_ok=True)
    clean.save(os.path.join(od, 'radar_clean.png')); final.save(os.path.join(od, 'radar_preview.png'))

    def frac(x, y): return (x - X0) / (2 * EXT), (Y0 - y) / (2 * EXT)
    ctx, cty = frac(*LY.CT_BASE); tx, ty = frac(*LY.T_BASE)
    os.makedirs(os.path.join(game, 'resource/overviews'), exist_ok=True)
    open(os.path.join(game, 'resource/overviews/%s.txt' % MAP), 'w', newline='\n').write('''// Overview (radar) for %s (tools/make_radar.py)
"%s"
{
	"material"	"overviews/%s_radar"	// texture file
	"pos_x"		"%d"	// upper left world coordinate
	"pos_y"		"%d"
	"scale"		"%.4f"
	"rotate"	"0"
	"zoom"		"1.0"

	// loading screen icons and positions
	"CTSpawn_x"	"%.2f"
	"CTSpawn_y"	"%.2f"
	"TSpawn_x"	"%.2f"
	"TSpawn_y"	"%.2f"
}
''' % (MAP, MAP, MAP, X0, Y0, sc_, ctx, cty, tx, ty))
    json.dump(dict(x0=X0, y0=Y0, span=2 * EXT, scale=sc_, size=n_, grid=GRID_N), open(os.path.join(od, 'radar_region.json'), 'w'))
    # self-check: the flags must land where the overview says they are
    for l, name, (fx, fy) in flag_points():
        u, w_ = (fx - X0) / SCALE, (Y0 - fy) / SCALE
        assert 0 <= u < OUT_N and 0 <= w_ < OUT_N, 'flag %s is off the radar' % l
    print('radar: %s (pos %d %d, scale %.2f, %d px) + overview -> %s' % (dst, X0, Y0, sc_, n_, game))
    if cmp_ and WORLD: compare(vmap, os.path.join(HERE, '..', 'out', 'ov6', 'w7', 'radar'))


if __name__ == '__main__':
    main(sys.argv[1:])
