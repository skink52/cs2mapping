"""mg_monsoon world geometry: terrain tiles (vmapgen.Terrain), karst towers, water sheets, sky shell, player-space lightmap shells.
Everything here writes Hammer meshes through vmesh/vmaplib into vmaplib.new_children under the given vis group.
"""
import math, os
import numpy as np
import vmaplib, vmesh, vmapgen as G
import layout as L
import terrain_img as TI
from noise import fbm, smoothstep
DRY_H = (3.0, 12.0)      # overhaul 2: u above the neighbourhood mean where raised dirt starts / is fully dry (paint)
DRY_R = 50.0             # fix pass: the neighbourhood is a fixed 100-u box (+-DRY_R) sampled from the global height, DRY_N x DRY_N points
DRY_N = 5


def local_mean(X, Y):
    """the mean ground height of the 100-u box round each point, from the global height function (fix pass, review of overhaul 2:
    a per-tile uniform_filter padded each 512-u tile with its own edge rows, so a vertex shared by two tiles got two different
    'raised' values and the dike crowns showed hard grass / mud seams along the tile lines; its window also changed with the cell size)"""
    off = np.linspace(-DRY_R, DRY_R, DRY_N)
    DX, DY = np.meshgrid(off, off, indexing='ij')
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    Hs = L.height(X[None] + DX.ravel()[:, None, None], Y[None] + DY.ravel()[:, None, None])     # one call for all DRY_N^2 offsets
    return np.asarray(Hs, float).mean(axis=0)

# Valve blend materials (A = layer at weight 0, B = layer at weight 1)
BLEND_VALLEY = 'materials/de_ancient/hr_ancient_blend_groundmud03-groundgrass_01_wet.vmat'     # A mud, B grass
BLEND_ROCK = 'materials/de_ancient/hr_ancient_blend_groundrock01-groundmoss02-wet-b.vmat'        # A rock, B moss
# overhaul 2 (skink52 12: "dirt shines too much from wetness, especially the raised bits round the paddies"): our own copies of the two
# blends (tools/mv_ground.py: mud roughness 0.49 -> 0.80, wetness 0.30 with puddles only in the height map's hollows, rock +0.15). The
# Valve names stay above as the fallback when mv_ground has not written its files (MV_VALVE_GROUND=1 forces them).
try:
    import mv_ground as _MG
    if not os.environ.get('MV_VALVE_GROUND') and all(os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'addon', v))
                                                     for v in _MG.GROUND.values()):
        BLEND_VALLEY = _MG.GROUND[BLEND_VALLEY]; BLEND_ROCK = _MG.GROUND[BLEND_ROCK]
except ImportError:
    pass


def ground_mat(valve):
    """W6 fix pass (review W6-R1): the drier mv copy of a single-layer Valve ground vmat (paver / dirt / mud) when mv_ground wrote it"""
    try:
        import mv_ground
        return mv_ground.ground_mat(valve)
    except ImportError:
        return valve
# playtest 1: the river was hr_river_water_001, a de_nuke surface with no mapbuilder.water / mapbuilder.nonsolid attributes: a solid
# floor at the water line over a 32-u bed. Rush's river water is csgo_water_fancy with both attributes (PhysicsSurfaceProperties water),
# a murky tan-green fog (0.74 0.71 0.52, strength 3.1) and caustics; the paddies keep Aztec's shallow water (the same attributes).
WATER = 'materials/rush_001/rush_water_river_01a.vmat'
WATER_PADDY = 'materials/de_aztec/hr_aztec/hr_aztec_water_shallow.vmat'
# round 6 V5 (d, e): our copies of the rush river water (tools/mv_waterfall.py materials writes them into out/addon, decompiled with
# tools/vmatc.py: every attribute kept, mapbuilder.water / nonsolid and PhysicsSurfaceProperties water included):
#   mv_river_flow   the river reaches and the lip: fog 3.1 -> 4.0 and its colour 0.8 x (the bed's triangles stop showing through the
#                   channel), the waves' initial direction downstream (+x; mv_waterfall.RIVER_DIR)
#   mv_river_still  the oxbow, the marsh and the moat: the same fog, slow small waves (a mirror once the cubemaps are baked, V1)
# Used only when written (else the stock vmat, as before). MV_RIVER_MAT=0: the stock river everywhere; MV_RIVER_STILL=0: the still
# bodies keep the flowing copy. Simulated: not compiled or seen in game (wave direction convention unverified).
WATER_STOCK = WATER
_ADDON = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'addon')
def _own_water(m): return os.environ.get('MV_RIVER_MAT', '1') != '0' and os.path.isfile(os.path.join(_ADDON, m.replace('/', os.sep)))
if _own_water('materials/mv/water/mv_river_flow.vmat'): WATER = 'materials/mv/water/mv_river_flow.vmat'
WATER_STILL = 'materials/mv/water/mv_river_still.vmat' if (os.environ.get('MV_RIVER_STILL', '1') != '0' and WATER != WATER_STOCK
                                                           and _own_water('materials/mv/water/mv_river_still.vmat')) else WATER
UNDERWATER_VPOST = 'lighting/postprocessing/postprocess_filmic_underwater.vpost'      # tools/ (from ba_jail_seaside), copied into the addon
NODRAW = 'materials/tools/toolsnodraw.vmat'
CLIP = 'materials/tools/toolsplayerclip.vmat'
SKYBOX = 'materials/tools/toolsskybox.vmat'
for m in (BLEND_VALLEY, BLEND_ROCK, WATER, WATER_STILL, WATER_PADDY): vmesh.TEX_SIZE[m] = (1024, 1024)
vmesh.TEX_SIZE[NODRAW] = (64, 64); vmesh.TEX_SIZE[CLIP] = (64, 64); vmesh.TEX_SIZE[SKYBOX] = (64, 64)


# ---------------------------------------------------------------- terrain
def tile_res(cx, cy):
    """cell size per 512 tile: 16 over the paddies, 32 around the flags and bases, 64 over the valley, 128 on the outer slopes"""
    gx, gy = np.meshgrid(cx + np.linspace(-256, 256, 9), cy + np.linspace(-256, 256, 9))
    if L.in_paddies(gx.ravel(), gy.ravel()).any(): return 16      # 12 Nov review: 32-u cells cut the 36-u dikes (water edges showed at the corners)
    near = min(math.hypot(cx - fx, cy - fy) for _, _, (fx, fy) in L.FLAGS)
    near = min(near, math.hypot(cx - L.CT_BASE[0], cy - L.CT_BASE[1]) - 300, math.hypot(cx - L.T_BASE[0], cy - L.T_BASE[1]) - 300)
    if near < 1150 or L.in_paddies(np.array([cx]), np.array([cy]))[0]: return 32
    if min(math.hypot(cx - px, cy - py) for px, py in L.TUNNEL_PORTALS) < 1000 or math.hypot(cx - L.FARM[0], cy - L.FARM[1]) < 700: return 32   # portal cuts are 32-u cells
    if abs(cx) <= L.MAP_X + 256 and abs(cy) <= L.MAP_Y + 256 and abs(cy - float(L.river_y(cx))) < 3300: return 64
    d = L.detail(*np.meshgrid(cx + np.linspace(-224, 224, 8), cy + np.linspace(-224, 224, 8)))      # eroded relief: ravines need 64-u cells
    if np.abs(d).max() > 10.0: return 64
    return 128


def karst_cut(CX, CY, r):
    """terrain cells fully under a karst tower are left out (the tower mesh closes the ground)"""
    cut = np.zeros(CX.shape, bool)
    for (kx, ky, kr, kh, ks) in L.KARST:
        d = np.hypot(CX - kx, CY - ky)
        cut |= d < kr * 0.78 - r * 0.72
    return cut


_IMG = {}


def img(name):
    """a 0..1 image from tools/data as a Field (rock, mud, grass, cavity, trees, undergrowth); None if make_detail.py has not run"""
    if name not in _IMG:
        base = L.detail_field()
        d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
        f = os.path.join(d, ('density_%s.png' if name in ('trees', 'undergrowth') else 'splat_%s.png') % name)
        _IMG[name] = base.like(TI.load_mask(f, base)) if base is not None and os.path.isfile(f) else None
    return _IMG[name]


def img_at(name, x, y, default=1.0):
    """the image value at world points (default where make_detail.py has not run)"""
    f = img(name)
    return f(x, y) if f is not None else np.full(np.shape(x), float(default))


def paint(X, Y, Z, cell=None):
    """cell: the slope's sample step, a number or one per vertex (W6 fix pass: build_terrain passes the coarsest cell size of the tiles
    that meet at each tile-edge vertex, so a vertex two tiles share gets one paint)"""
    if cell is None: cell = float(X[1, 0] - X[0, 0]) if X.shape[0] > 1 else 32.0
    # (fix pass) central differences of the global height at the cell size: the same as L.grid_slope inside a tile, but its one-sided
    # differences on the tile's edge rows gave each side of a shared edge its own slope (and paint): grass / mud seams on 512-u lines
    Hc = L.height(np.stack([X + cell, X - cell, X, X]), np.stack([Y, Y, Y + cell, Y - cell]))
    dzdx = (Hc[0] - Hc[1]) / (2 * cell)
    dzdy = (Hc[2] - Hc[3]) / (2 * cell)
    sl = np.degrees(np.arctan(np.hypot(dzdx, dzdy)))
    w, tint = L.paint_weight(X, Y, Z, sl)
    if img('mud') is not None:
        free = np.abs(L.detail(X, Y)) > 0.5                       # only where the erosion worked: designed ground keeps its paint
        w = np.where(free, np.clip(w - 0.8 * img('mud')(X, Y) - 0.6 * img('rock')(X, Y), 0, 1), w)
        tint = np.where(free, np.clip(tint * (1.12 - 0.24 * img('cavity')(X, Y)), 0.55, 1.0), tint)
    # overhaul 2 (skink52 12): raised ground (paddy dike crowns, banks, berms) dries out: grass (layer B) and a paler tint where the
    # point stands DRY_H or more above the mean of a ~100-u neighbourhood. Paddy dikes are 22 u over their cell floors: their crowns
    # go grassy (the dikes are footpaths), their wet feet stay mud.
    raised = Z - local_mean(X, Y)
    dry = smoothstep(DRY_H[0], DRY_H[1], raised)
    w = np.clip(w + 0.65 * dry, 0, 1); tint = np.clip(tint + 0.06 * dry, 0.55, 1.0)
    # round 5 R2 (MV_TERRAIN_OVL=0: unchanged). The detail's cell is the terrain's own (cell_at), not the caller's slope step: the
    # same as edge_cells on every terrain vertex, and callers that sample the ground colour at cell=32 (mv_litter, mv_tint) then get
    # the paint the mesh carries (R2 review: with `cell` they got the 90-u octave on 64-u tiles, 6 % of points > 0.2 off in w)
    w, tint = finish_paint(X, Y, Z, w, tint)
    pa = np.zeros(X.shape + (4,)); pa[..., 0] = w; pa[..., 1] = layer3_mask(X, Y, w); pa[..., 2] = wet_z(X, Y, Z, dry=dry)
    ti = np.ones(X.shape + (4,)); ti[..., 0] = ti[..., 1] = ti[..., 2] = tint
    return pa, ti


# ---------------------------------------------------------------- overhaul 6 W6: wetness paint, the second mud scale, normals, world UVs
# csgo_environment_blend reads VertexPaintBlendParams .x = layer 2, .y = layer 3, .z = WETNESS (none where z = 0), .w = blend softness
# (decompiled shader, 20 Dec 2026; tools/mv_ground.py). Before W6 every ground vertex had z = 0.35: the whole map wet and glossy.
WET_BANK = 300.0          # the wet band beyond BANK_W (u)
WET_RISE = (12.0, 70.0)   # u over the nearest water level where the ground is still wet / has dried
WET_MAX = 0.85            # the paddy floors (under 5 u of water; puddles where they show)


def wet_z(X, Y, Z, dry=None):
    """the wetness to paint into VertexPaintBlendParams.z (0 dry .. ~0.85 standing water): the river banks and gullies near the water
    line, the paddy floors, the moat banks, the waterfall's spray; raised ground (dry, 0..1 from paint) and anything WET_RISE over the
    water stays dry. A noise mask (two scales) breaks the band's edge into damp patches. wet ~0.5-0.6 with the materials' wetness 0.5 and
    puddle roughness 0.30 gives mud about 0.6 roughness; z = 0 keeps the texture's own 0.85-0.95."""
    X = np.asarray(X, float); Y = np.asarray(Y, float); Z = np.asarray(Z, float)
    wl = np.where(X < L.FALL_X, L.UPPER_WATER_Z, L.WATER_Z)
    near = 1.0 - smoothstep(L.BANK_W - 60.0, L.BANK_W + WET_BANK, L.water_dist(X, Y))
    for (hw, dep, pts) in L.GULLIES:
        d, _ = L.seg_dist(X, Y, pts); near = np.maximum(near, 1.0 - smoothstep(hw, hw * 2.4, d))
    d, _ = L.seg_dist(X, Y, L.OXBOW); near = np.maximum(near, 1.0 - smoothstep(L.OXBOW_HW, L.OXBOW_HW * 2.0, d))
    wet = near * (1.0 - smoothstep(WET_RISE[0], WET_RISE[1], Z - wl))
    d0, d1 = L.moat_band(); rd = np.asarray(L.ring_dist(X, Y), float).reshape(X.shape)
    band = (rd > d0 - 40.0) & (rd < d1 + 40.0)                     # moat_level gives every point its edge's level: the band only
    if band.any():
        lev = np.full(X.shape, np.nan); lev[band] = L.moat_level(X[band], Y[band])[0]
        wet = np.maximum(wet, np.where(np.isnan(lev), 0.0, 1.0 - smoothstep(WET_RISE[0], WET_RISE[1], Z - np.nan_to_num(lev, nan=-1e4))))
    fall = 1.0 - smoothstep(180.0, 520.0, np.hypot(X - L.FALL_X, Y - float(L.river_y(L.FALL_X))))
    wet = np.maximum(wet, fall * (1.0 - smoothstep(40.0, 200.0, Z - L.WATER_Z)))
    pad = np.asarray(L.in_paddies(X, Y), float)
    n1 = fbm(X / 260.0, Y / 260.0, 0.3, 3, seed=63) * 0.5 + 0.5
    n2 = fbm(X / 61.0, Y / 61.0, 0.7, 2, seed=64) * 0.5 + 0.5
    z = wet * np.clip(0.42 + 0.42 * n1 + 0.16 * n2, 0, 1) * 0.72
    z = np.maximum(z, pad * WET_MAX)
    if dry is not None: z = z * (1.0 - np.asarray(dry, float))
    z = np.where(z < 0.03, 0.0, z)                                # a clean zero: no wetness branch at all on dry ground
    return np.clip(z, 0.0, WET_MAX)


def layer3_mask(X, Y, w):
    """VertexPaintBlendParams.y: where the mud's second scale (layer 3: the same mud at 0.57 x and -37 deg, mv_ground) shows through
    the first, by a noise mask (two octaves, ~400-u patches); only over mud (1 - grass), so the grass keeps its own look"""
    n = fbm(np.asarray(X, float) / 380.0, np.asarray(Y, float) / 380.0, 0.9, 3, seed=57) * 0.5 + 0.5
    return np.clip(smoothstep(0.40, 0.62, n) * (1.0 - np.asarray(w, float)), 0.0, 1.0)


# ---------------------------------------------------------------- round 5 R2: Overlay-blend detail and contact occlusion in the paint
# Andersson (SIGGRAPH 2007 ch. 5.2.3, Listing 2): the low-frequency grass / mud weight goes through an Overlay blend with a tiled
# greyscale detail mask, then a contrast, so the smooth fBm transitions break into organic fingers. Overlay keeps 0 and 1: designed
# zones (pure grass, pure mud) keep their shape; only the transition band changes. Widmark (GDC 2012): occlusion in the cheap colour
# layer: the ground darkens at wall feet and in gully bottoms. MV_TERRAIN_OVL=0 turns all of it off (paint() as before round 5).
# The terrain is a vertex grid (16-128 u cells): an octave of the detail mask whose wavelength is under OVL_NYQ cells aliases into
# per-vertex speckle, so each octave fades out by the vertex's own cell size (paint()'s `cell`: shared tile-edge vertices get the
# coarsest cell of the tiles that meet there, so both sides of an edge get the same detail). 64-u cells keep the 180-u octave only.
OVL_OCT = ((180.0, 0.50, 91), (90.0, 0.35, 92), (35.0, 0.15, 93))   # (wavelength u, weight, seed): ridged noise 1 - |perlin|
OVL_NYQ = (2.0, 3.0)      # an octave fades in between these wavelength / cell ratios (it is 0 under 2 samples a wavelength)
OVL_AMP = 0.22            # the detail mask's spread round 0.5 (one std of the combined, normalised octaves)
OVL_C = 2.2               # the contrast after the Overlay: saturate((v - .5) * c + .5)
OCC_WALL = (0.10, 40.0)   # -10 % at a wall face (ring and court runs, layout.wall_runs), gone 40 u out
OCC_GULLY = (0.06, 0.62, 0.85)   # -6 % in gully bottoms: splat_cavity from smoothstep(0.62) to full at 0.85 (p75 0.60, p95 0.81)
OCC_FLOOR = 0.84          # the tint never drops under this fraction of its pre-R2 value (Riot: no dark lanes)
_OVL = {}


def ovl_on():
    return os.environ.get('MV_TERRAIN_OVL', '1') != '0'


def _ridge(X, Y, lam, seed):
    from noise import perlin
    return 1.0 - np.abs(perlin(np.asarray(X, float) / lam, np.asarray(Y, float) / lam, 0.37, seed=seed).astype(float))


def _ridge_norm(lam, seed):
    """(mean, std) of one ridged octave over a fixed 160 x 160 sample of the map (deterministic)"""
    k = (lam, seed)
    if k not in _OVL:
        g = np.linspace(-6000.0, 6000.0, 160) + 0.317 * lam
        GX, GY = np.meshgrid(g, g * 0.93, indexing='ij')
        r = _ridge(GX, GY, lam, seed); _OVL[k] = (float(r.mean()), float(r.std()) + 1e-9)
    return _OVL[k]


def detail_mask(X, Y, cell=32.0):
    """the Overlay detail mask 0..1 (mean 0.5): OVL_OCT ridged octaves, each faded out where the vertex grid (cell, a number or per
    point) cannot carry it, then renormalised by the weights left, so coarse tiles keep the same contrast with only coarse shapes"""
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    cell = np.broadcast_to(np.asarray(cell, float), X.shape)
    s = np.zeros(X.shape); ww = np.zeros(X.shape)
    for lam, wt, seed in OVL_OCT:
        f = wt * smoothstep(OVL_NYQ[0], OVL_NYQ[1], lam / np.maximum(cell, 1.0))
        if not np.any(f > 0): continue
        mu, sd = _ridge_norm(lam, seed)
        s = s + f * (_ridge(X, Y, lam, seed) - mu) / sd; ww = ww + f * f
    z = np.where(ww > 0, s / np.sqrt(np.maximum(ww, 1e-12)), 0.0)
    return np.clip(0.5 + OVL_AMP * z, 0.0, 1.0)


def overlay(v, d, c=OVL_C):
    """Andersson Listing 2: Overlay of base v by detail d, then contrast c round 0.5 (0 and 1 are fixed points)"""
    v = np.asarray(v, float); d = np.asarray(d, float)
    b = np.where(v < 0.5, 2.0 * v * d, 1.0 - 2.0 * (1.0 - v) * (1.0 - d))
    return np.clip((b - 0.5) * c + 0.5, 0.0, 1.0)


_WSEG = None


def _wall_segments():
    """the solid stretches of every ring / court run (layout.wall_runs, gaps cut out): [(a, u, t0, t1, half thickness)]; [] with MV_WALLS=0"""
    global _WSEG
    if _WSEG is None:
        _WSEG = []
        if os.environ.get('MV_WALLS', '1') != '0' and hasattr(L, 'wall_runs'):
            for r in L.wall_runs():
                a = np.array(r['a'], float); b = np.array(r['b'], float); l_ = float(np.linalg.norm(b - a)); u = (b - a) / l_
                t = -float(r.get('ext', 0.0)); end = l_ + float(r.get('ext', 0.0))
                for g0, g1, _ in sorted(r['gaps']) + [(end, end, '')]:
                    if g0 > t: _WSEG.append((a, u, t, min(g0, end), r['T'] / 2.0))
                    t = max(t, g1)
    return _WSEG


def wall_face_dist(X, Y):
    """distance (u) from the nearest ring / court wall face (< 0 under the wall; inf with no walls)"""
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    best = np.full(X.shape, np.inf)
    for a, u, t0, t1, ht in _wall_segments():
        dx = X - a[0]; dy = Y - a[1]
        t = np.clip(dx * u[0] + dy * u[1], t0, t1)
        best = np.minimum(best, np.hypot(dx - t * u[0], dy - t * u[1]) - ht)
    return best


def contact_occ(X, Y):
    """the tint factor (<= 1) of round 5 R2's contact occlusion: wall feet and gully bottoms, both global functions of (x, y) (no tile seams)"""
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    occ = 1.0 - OCC_WALL[0] * (1.0 - smoothstep(0.0, OCC_WALL[1], wall_face_dist(X, Y)))
    cav = img('cavity')
    if cav is not None:
        # not on the roads: their cut beds read as cavity, but a road is a lane (Riot: keep lanes light), not a gully
        rd, hw = L.road_dist(X, Y); off_road = smoothstep(hw + 8.0, hw + 48.0, rd)
        occ = occ * (1.0 - OCC_GULLY[0] * smoothstep(OCC_GULLY[1], OCC_GULLY[2], cav(X, Y)) * off_road)
    return np.maximum(occ, OCC_FLOOR)


_RES = None


def cell_at(X, Y):
    """the terrain cell size paint() uses at world points: the coarsest tile_res of the 512 tiles within 1 u (edge_cells' rule), for
    meshes that must meet the terrain's paint (mv_places' gallery patch: finish_paint(..., cell=TER.cell_at(x, y)))"""
    global _RES
    nx = int(2 * L.TERRAIN_X // 512); ny = int(2 * L.TERRAIN_Y // 512)
    if _RES is None:
        _RES = np.array([[tile_res(-L.TERRAIN_X + 512 * a + 256, -L.TERRAIN_Y + 512 * b + 256) for b in range(ny)] for a in range(nx)], float)
    X = np.asarray(X, float); Y = np.asarray(Y, float); out = np.zeros(X.shape)
    for dx in (-1.0, 1.0):
        for dy in (-1.0, 1.0):
            i = np.clip(np.floor((X + dx + L.TERRAIN_X) / 512).astype(int), 0, nx - 1); j = np.clip(np.floor((Y + dy + L.TERRAIN_Y) / 512).astype(int), 0, ny - 1)
            out = np.maximum(out, _RES[i, j])
    return out


def finish_paint(X, Y, Z, w, tint, cell=None):
    """round 5 R2, the last step of the valley paint (paint(), and anything that must meet the terrain's paint, e.g. mv_places'
    gallery cut patch): grass weight w through the Overlay detail, tint times the contact occlusion. -> (w, tint); unchanged with
    MV_TERRAIN_OVL=0. The wetness (.z) is not touched (paint() computes it from the height, not from w)."""
    if not ovl_on(): return w, tint
    if cell is None: cell = cell_at(X, Y)          # the terrain's own cell size there (a global function of x, y: no seams)
    w = overlay(w, detail_mask(X, Y, cell))
    tint = np.clip(np.asarray(tint, float) * contact_occ(X, Y), 0.45, 1.0)
    return w, tint


GROUND_UV = 256.0         # u per texture repeat: 1024 px at scale 0.25 (vmesh's planar default for a top face)
STEEP_NZ = 0.45           # faces steeper than this (~63 deg) keep their own normal: a crease at a real edge
_GN = {}                  # (2x, 2y) -> summed area-weighted normal of every terrain quad round the point (build_terrain)


def _gkey(x, y):
    return (np.rint(np.asarray(x, float) * 2.0).astype(np.int64), np.rint(np.asarray(y, float) * 2.0).astype(np.int64))


def ground_normal(x, y):
    """one normal per ground point: the terrain mesh's own (area-weighted over every quad that meets there, across tiles) where
    build_terrain saw the point, else from the height function (central differences, 8 u)"""
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
    kx, ky = _gkey(x, y); out = np.zeros((len(x), 3)); miss = np.ones(len(x), bool)
    for i in range(len(x)):
        n = _GN.get((int(kx[i]), int(ky[i])))
        if n is not None: out[i] = n; miss[i] = False
    if miss.any():
        e = 8.0; xm, ym = x[miss], y[miss]
        H = L.height(np.stack([xm + e, xm - e, xm, xm]), np.stack([ym, ym, ym + e, ym - e]))
        out[miss] = np.stack([-(H[0] - H[1]) / (2 * e), -(H[2] - H[3]) / (2 * e), np.ones(len(xm))], 1)
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def shared_normal(x, y):
    """W6 fix pass (review W6-R3): the terrain's shared normal where build_terrain wrote a terrain vertex at (x, y), NaN elsewhere
    (restream_ground keeps the mesh's own normal there): a ground patch that meets the terrain takes the terrain's normals on the seam"""
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
    kx, ky = _gkey(x, y); out = np.full((len(x), 3), np.nan)
    for i in range(len(x)):
        n = _GN.get((int(kx[i]), int(ky[i])))
        if n is not None: out[i] = n
    return out


def dry_of(X, Y, Z):
    """raised ground's dryness 0..1 as paint() computes it (DRY_H over the 100-u local mean); W6 fix pass: shared with the tunnel-mouth
    ground patches (review W6-R3), whose grass weight and wetness lacked it, so they stepped against the terrain where they meet"""
    return smoothstep(DRY_H[0], DRY_H[1], np.asarray(Z, float) - local_mean(X, Y))


def _attr(el, name):
    for a in el.attrs:
        if a[0] == name: return a
    raise KeyError(name)


def _stream(arr_el, sem):
    for st in _attr(arr_el, 'streams')[2]:
        if _attr(st, 'semanticName')[2] == sem: return _attr(st, 'data')
    return None


def restream_ground(mesh, normal_fn=ground_normal, world_uv=True):
    """rewrite one generated ground mesh (vmesh.polymesh_open's element) in place: every face-vertex not on a steep face takes the shared
    ground normal of its point (normal_fn; None keeps the mesh's own, e.g. polymesh_open(smooth=); a NaN row from normal_fn keeps the
    mesh's own at that corner), the tangent squared to it; world_uv: every face flatter than STEEP_NZ takes the top (x / y) projection,
    u = x / 256, v = -y / 256 (vmesh had switched every face over 45 deg to an x or y axis: a cut in the texture round every steep cell);
    the crease faces steeper than STEEP_NZ take vmesh's side axis (W6 fix pass, review W6-R2: the top projection smeared them up to 3 x).
    Returns (corners re-normalled, faces on a side axis)."""
    pos = np.asarray(_stream(_attr(mesh, 'vertexData')[2], 'position')[2], float)
    E_dest = np.asarray(_attr(mesh, 'edgeVertexIndices')[2]); E_face = np.asarray(_attr(mesh, 'edgeFaceIndices')[2])
    fvd = _attr(mesh, 'faceVertexData')[2]
    nrm_a = _stream(fvd, 'normal'); tan_a = _stream(fvd, 'tangent'); tex_a = _stream(fvd, 'texcoord')
    N0 = np.asarray(nrm_a[2], float); T0 = np.asarray(tan_a[2], float); UV = np.asarray(tex_a[2], float)
    live = E_face >= 0
    P = pos[E_dest]
    keep = (~live) | (N0[:, 2] < STEEP_NZ)
    N = N0.copy()
    sel = ~keep if normal_fn is not None else np.zeros(len(N), bool)
    if sel.any():
        nw = np.asarray(normal_fn(P[sel, 0], P[sel, 1]), float)
        ok = np.isfinite(nw).all(1)                                              # NaN = keep the mesh's own normal there
        idx = np.nonzero(sel)[0]; N[idx[ok]] = nw[ok]; sel = np.zeros(len(N), bool); sel[idx[ok]] = True
    nf = 0
    if world_uv:
        # W6 fix pass (review W6-R2): the world top projection stretches a face by 1 / nz along its slope. Faces flatter than STEEP_NZ
        # (up to ~63 deg, at most 2.2 x) stay on it (continuous across the ground); the crease faces steeper than that (they keep their
        # own flat normal, so a shading edge already runs round them) go back to vmesh's side axis (x or y by the face normal), so the
        # texture cut lies on that crease and the steepest gully / bank walls are not smeared up to 3 x.
        fd = _attr(mesh, 'faceData')[2]
        au = _stream(fd, 'textureAxisU'); av = _stream(fd, 'textureAxisV')
        nfc = len(au[2])
        Fn = np.zeros((nfc, 3)); np.add.at(Fn, E_face[live], N0[live]); Fn /= np.maximum(np.linalg.norm(Fn, axis=1, keepdims=True), 1e-12)
        side = Fn[:, 2] < STEEP_NZ
        AU = np.tile([1.0, 0.0, 0.0], (nfc, 1)); AV = np.tile([0.0, -1.0, 0.0], (nfc, 1))
        xs = side & (np.abs(Fn[:, 0]) >= np.abs(Fn[:, 1])); ys = side & ~xs
        AU[xs] = (0.0, 1.0, 0.0); AV[xs] = (0.0, 0.0, -1.0); AV[ys] = (0.0, 0.0, -1.0)
        fi = np.where(live, E_face, 0)
        UV[live] = np.stack([(P * AU[fi]).sum(1)[live] / GROUND_UV, (P * AV[fi]).sum(1)[live] / GROUND_UV], 1)
        tu = AU[fi].copy()
        w = np.where(np.einsum('ij,ij->i', np.cross(Fn[fi], AU[fi]), AV[fi]) < 0, -1.0, 1.0)
        nf = int(side.sum())
        au[2] = [tuple(map(float, a)) + (0.0,) for a in AU]; av[2] = [tuple(map(float, a)) + (0.0,) for a in AV]
    else:
        tu = T0[:, :3].copy(); w = T0[:, 3].copy()
    tu = tu - N * (tu * N).sum(1, keepdims=True); l = np.linalg.norm(tu, axis=1, keepdims=True)
    tu = np.where(l > 1e-9, tu / np.maximum(l, 1e-12), T0[:, :3])
    T = np.concatenate([tu, w[:, None]], 1)
    T[~live] = T0[~live]
    nrm_a[2] = [tuple(map(float, v)) for v in N]; tan_a[2] = [tuple(map(float, v)) for v in T]
    tex_a[2] = [tuple(map(float, v)) for v in UV]
    return int(sel.sum()), nf


def _coarse_edges(T, tx, ty):
    """W6 fix pass (review W6-R4): the edges of tile (tx, ty) shared with a COARSER tile -> [(edge, k)], k = the cell-size ratio
    (vmapgen.Terrain.grid puts the fine tile's in-between edge vertices on the coarse tile's straight edge: T-junctions)"""
    r = T.tiles[(tx, ty)]; out = []
    for dx, dy, edge in ((-1, 0, 'x0'), (1, 0, 'x1'), (0, -1, 'y0'), (0, 1, 'y1')):
        nb = T.tiles.get((tx + dx * T.tile, ty + dy * T.tile))
        if nb is not None and nb > r: out.append((edge, nb // r))
    return out


def edge_cells(T, tx, ty):
    """W6 fix pass: per vertex of tile (tx, ty) the cell size paint() samples the slope at: the tile's own inside, and on its edges /
    corners the coarsest of the tiles that meet there (incl. the diagonal ones at a corner). Before, the two tiles at a resolution
    change painted their shared corner vertices from different slopes (seam probe: 64 points, grass weight steps up to 0.78)."""
    r = T.tiles[(tx, ty)]; n = T.tile // r; t = T.tile
    C = np.full((n + 1, n + 1), float(r))
    g = lambda dx, dy: T.tiles.get((tx + dx * t, ty + dy * t), 0)
    C[0, :] = max(r, g(-1, 0)); C[n, :] = max(r, g(1, 0)); C[:, 0] = np.maximum(C[:, 0], max(r, g(0, -1))); C[:, n] = np.maximum(C[:, n], max(r, g(0, 1)))
    for i, j, dx, dy in ((0, 0, -1, -1), (n, 0, 1, -1), (0, n, -1, 1), (n, n, 1, 1)):
        C[i, j] = max(C[i, j], g(dx, dy), g(dx, 0), g(0, dy))
    return C


def edge_lerp(T, tx, ty, A):
    """W6 fix pass (review W6-R4): along every edge shared with a coarser tile, the fine tile's in-between vertices take the straight
    interpolation of the two coarse vertices round them, as Terrain.grid does for the heights (A: (n+1, n+1, ...) per-vertex values, in
    place). The coarse tile's face interpolates its corner values along that edge, so normals and paint now meet it without a step."""
    n = A.shape[0] - 1
    for edge, k in _coarse_edges(T, tx, ty):
        line = A[0 if edge == 'x0' else n] if edge in ('x0', 'x1') else A[:, 0 if edge == 'y0' else n]
        new = line.copy()
        for j in range(n + 1):
            j0 = (j // k) * k; j1 = min(j0 + k, n); t = (j - j0) / k if j1 > j0 else 0
            new[j] = line[j0] * (1 - t) + line[j1] * t
        if edge in ('x0', 'x1'): A[0 if edge == 'x0' else n] = new
        else: A[:, 0 if edge == 'y0' else n] = new
    return A


def build_terrain(group, holes_extra=None):
    """the whole valley floor; holes_extra(CX, CY, r) -> bool adds cells to leave out (tunnel portals).
    Overhaul 6 W6: two passes over the tiles (vmapgen.Terrain.build did one): the first sums every quad's area-weighted normal into the
    points it touches (_GN, across tiles, steep quads left out), the second writes the tiles with those shared normals and world UVs
    (restream_ground). Before, every face carried its own flat normal (cs2-gotchas: the stored normals are what renders), so every 16-128-u
    cell shaded as its own square, and steep cells switched UV axis."""
    T = G.Terrain(L.height, -L.TERRAIN_X, -L.TERRAIN_Y, L.TERRAIN_X, L.TERRAIN_Y, tile=512, res=tile_res)
    def holes(CX, CY, r):
        cut = karst_cut(CX, CY, r)
        if holes_extra is not None: cut |= np.asarray(holes_extra(CX, CY, r), bool)
        return cut
    tiles = []
    _GN.clear()
    acc_k = []; acc_n = []
    for (tx, ty), r in T.tiles.items():
        X, Y, Z = T.grid(tx, ty)
        CX = (X[:-1, :-1] + X[1:, 1:]) / 2; CY = (Y[:-1, :-1] + Y[1:, 1:]) / 2
        valid = np.ones(CX.shape, bool)
        cut = np.asarray(holes(CX, CY, r), bool)
        if cut.all(): continue
        if cut.any(): valid = G.fix_pinches(~cut)
        tiles.append((tx, ty, X, Y, Z, valid if cut.any() else None))
        Pq = np.stack([X, Y, Z], -1)
        a, b, c, d = Pq[:-1, :-1], Pq[1:, :-1], Pq[1:, 1:], Pq[:-1, 1:]
        qn = np.cross(c - a, d - b) * 0.5                       # quad normal x area (the grid runs +x, +y: up-facing)
        qz = qn[..., 2] / (np.linalg.norm(qn, axis=-1) + 1e-12)
        use = valid & (qz >= STEEP_NZ)
        for corner in (a, b, c, d):
            acc_k.append(corner[use][:, :2]); acc_n.append(qn[use])
    K = np.concatenate(acc_k); Nn = np.concatenate(acc_n)
    kx, ky = _gkey(K[:, 0], K[:, 1])
    key = kx * 4000003 + ky
    uk, inv = np.unique(key, return_inverse=True)
    S = np.zeros((len(uk), 3)); np.add.at(S, inv, Nn)
    S /= np.linalg.norm(S, axis=1, keepdims=True)
    first = np.zeros(len(uk), np.int64); first[inv[::-1]] = np.arange(len(inv))[::-1]
    for i in range(len(uk)): _GN[(int(kx[first[i]]), int(ky[first[i]]))] = S[i]
    # W6 fix pass (review W6-R4): a fine tile's in-between vertices on an edge shared with a coarser tile get the coarse edge's
    # interpolated normal (the coarse face shades that edge from its two corners); paint the same way below
    ntj = 0
    for (tx, ty, X, Y, Z, valid) in tiles:
        if not _coarse_edges(T, tx, ty): continue
        kx_, ky_ = _gkey(X, Y)
        Ng = np.full(X.shape + (3,), np.nan)
        for i in range(X.shape[0]):
            for j in range(X.shape[1]):
                g = _GN.get((int(kx_[i, j]), int(ky_[i, j])))
                if g is not None: Ng[i, j] = g
        old = Ng.copy(); edge_lerp(T, tx, ty, Ng)
        ch = np.isfinite(Ng).all(-1) & ~np.isclose(Ng, old).all(-1)
        for i, j in zip(*np.nonzero(ch)):
            v = Ng[i, j] / np.linalg.norm(Ng[i, j]); _GN[(int(kx_[i, j]), int(ky_[i, j]))] = v; ntj += 1
    nq = 0; nn = 0; nuv = 0
    for (tx, ty, X, Y, Z, valid) in tiles:
        pa, ti = paint(X, Y, Z, cell=edge_cells(T, tx, ty))
        pa = edge_lerp(T, tx, ty, np.array(pa, float)); ti = edge_lerp(T, tx, ty, np.array(ti, float))
        verts, faces, mats, (pa, ti) = vmesh.grid_sheet(X, Y, Z, lambda i, j: BLEND_VALLEY, valid, vert_attr=(np.asarray(pa), np.asarray(ti)))
        m = vmesh.polymesh_open(verts, faces, mats, paint=pa, tint=ti)
        a_, b_ = restream_ground(m); nn += a_; nuv += b_
        vmesh.mesh_node(m, group, bake=True, shadows=True)
        nq += len(faces)
    vmesh.TEX_SIZE.setdefault(BLEND_VALLEY, (1024, 1024))
    print('terrain: %d tiles, %d quads; W6: %d shared ground normals (%d T-junction points on coarser edges), %d corners re-normalled, %d steep (crease) faces on a side UV axis'
          % (len(tiles), nq, len(_GN), ntj, nn, nuv))
    return T


# ---------------------------------------------------------------- karst towers
KARST_FOOT_BURY = 48.0   # overhaul 5 Q1: every foot vertex at least this far under the lowest terrain-mesh corner round it


def _tile_cs(tx, ty):
    """the terrain cell size of the 512 tile whose centre is (tx, ty) (cached; tiles outside the terrain count as 128)"""
    if (tx, ty) not in _TRES: _TRES[(tx, ty)] = tile_res(tx, ty) if abs(tx) < L.TERRAIN_X and abs(ty) < L.TERRAIN_Y else 128
    return _TRES[(tx, ty)]


def mesh_min(x, y):
    """overhaul 5 Q1: the lowest the terrain MESH can be anywhere near each point (x, y): the minimum of layout.height at the grid
    corners of the 3 x 3 terrain cells round it, at the tile's own cell size (tile_res) and at the coarsest cell size of the 8
    neighbouring tiles (a finer tile's shared edge is interpolated between the coarser tile's vertices: vmapgen.Terrain.grid).
    A triangulated cell lies between its corner heights, so nothing of the mesh within about 1 cell of the point is lower."""
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float)); out = np.full(x.shape, np.inf)
    o4 = np.arange(-1, 3, dtype=float)
    for n in range(len(x)):
        tx, ty = math.floor(x[n] / 512.0) * 512.0 + 256.0, math.floor(y[n] / 512.0) * 512.0 + 256.0
        cs = _tile_cs(tx, ty)
        cn = max(_tile_cs(tx + i * 512.0, ty + j * 512.0) for i in (-1, 0, 1) for j in (-1, 0, 1))
        for c in sorted({cs, cn}):
            gx, gy = np.meshgrid(math.floor(x[n] / c) * c + o4 * c, math.floor(y[n] / c) * c + o4 * c, indexing='ij')
            out[n] = min(out[n], float(np.min(L.height(gx, gy))))
    return out


def karst_mesh(kx, ky, r, h, seed, landable, group, n_th=44, n_t=22):
    """a limestone tower: polar sheet with fBm walls, an undercut base, a bulge and either a flat crown or jagged peaks.
    Walls carry the rock/moss blend painted by slope. The body starts 70 u below the ground at the axis (z0); overhaul 5 Q1: on a slope
    that left the downhill foot up to 42 u ABOVE the terrain (the mesh is open at the bottom and karst_cut removes the ground under it,
    so you looked into the hole: skink52, mv-1.0.1), so each foot vertex now goes down to KARST_FOOT_BURY under mesh_min round it
    (the lowest terrain-mesh corner nearby). Only the foot ring moves; crowns, rim and the landable tops do not."""
    rng = np.random.RandomState(seed)
    z0 = float(L.height(np.array([kx]), np.array([ky]))[0]) - 70.0
    th = np.linspace(0, 2 * np.pi, n_th, endpoint=False)
    t = np.linspace(0, 1, n_t + 1)
    TH, Tt = np.meshgrid(th, t, indexing='ij')
    # radius profile: a wide talus foot, nearly vertical fluted walls with a slight mid-height belly, narrowing to the rim
    prof = 1.0 - 0.14 * smoothstep(0.0, 0.18, Tt) + 0.07 * np.exp(-((Tt - 0.55) / 0.2) ** 2) - 0.13 * smoothstep(0.5, 1.0, Tt)
    lumps = fbm(np.cos(TH) * 1.6 + seed, np.sin(TH) * 1.6, Tt * 1.4, 3, seed=60 + seed)                 # slow lumps
    flutes = fbm(np.cos(TH) * 6.5, np.sin(TH) * 6.5 + seed, Tt * 1.2, 3, seed=65 + seed)                # vertical fluting
    nz = lumps; nz2 = fbm(np.cos(TH) * 5.0, np.sin(TH) * 5.0 + seed, Tt * 9.0, 3, seed=70 + seed)
    ledges = 0.05 * np.sin(Tt * 28.0 + 2.0 * lumps) * smoothstep(0.1, 0.3, Tt)                           # bedding ledges
    rad = r * prof * (1.0 + 0.11 * lumps + 0.10 * flutes + 0.04 * nz2 + ledges)
    rad = np.maximum(rad, r * 0.3)
    zz = z0 + (h + 70.0) * Tt + 18.0 * nz2 * (1 - Tt)
    # the rim: a flat crown (landable) or peaks
    if landable:
        rim_h = zz[:, -1].mean()
        zz[:, -1] = rim_h + 6.0 * nz[:, -1]
    else:
        zz[:, -1] = zz[:, -1] + 90.0 * (0.5 + 0.5 * np.sin(th * 3 + seed)) * (0.6 + 0.4 * nz[:, -1])
    X = kx + rad * np.cos(TH); Y = ky + rad * np.sin(TH)
    # overhaul 5 Q1: the foot ring follows the terrain per column (only ever lowered, so it never folds over row 1). Its xy stays where
    # it was (slightly outside row 1): the buried skirt flares out a little, which keeps the wall over karst_cut's hole on every side
    foot = mesh_min(X[:, 0], Y[:, 0]) - KARST_FOOT_BURY
    zz[:, 0] = np.minimum(zz[:, 0], foot)
    if os.environ.get('MV_KARST_V2', '1') != '0':       # round 7 A: storeyed limestone walls, wrapped uvs, new paint (foot rows, crown and rim as below)
        import mv_karst
        return mv_karst.finish(wet_z, X, Y, zz, kx, ky, r, h, seed, landable, group, z0)
    verts = []; idx = np.zeros((n_th, n_t + 1), np.int64)
    for i in range(n_th):
        for j in range(n_t + 1):
            idx[i, j] = len(verts); verts.append((X[i, j], Y[i, j], zz[i, j]))
    faces = []
    for i in range(n_th):
        i2 = (i + 1) % n_th
        for j in range(n_t):
            # outward facing: CCW seen from outside -> (i, j) (i2, j) (i2, j+1) (i, j+1) ... check with normal
            faces.append([idx[i, j], idx[i2, j], idx[i2, j + 1], idx[i, j + 1]])
    # crown: centre vertex + fan (landable gets a gentle dome; peaks get a sunken centre)
    cz = (zz[:, -1].mean() + (14.0 if landable else -40.0))
    ci = len(verts); verts.append((kx, ky, cz))
    for i in range(n_th):
        i2 = (i + 1) % n_th
        faces.append([idx[i, n_t], idx[i2, n_t], ci])
    verts = np.asarray(verts, float)
    # winding check on one side quad: normal should point away from the axis
    a, b, c = verts[faces[0][0]], verts[faces[0][1]], verts[faces[0][2]]
    nrm = np.cross(b - a, c - a); out = np.array([a[0] - kx, a[1] - ky, 0.0])
    if nrm @ out < 0: faces = [f[::-1] for f in faces]
    # paint: moss on the upward faces and in the lower third, bare rock on the overhangs
    # per-vertex "upness" from the profile slope: where the radius shrinks with height the wall faces down
    drad = np.gradient(rad, axis=1); dz = np.gradient(zz, axis=1)
    face_up = np.clip(0.5 - 0.5 * (drad / (np.abs(dz) + 1e-6)) * 6.0, 0, 1)      # radius decreasing fast -> overhang -> 0
    moss = 0.75 * face_up.ravel() * (0.55 + 0.45 * (fbm(X.ravel() / 90.0, Y.ravel() / 90.0, zz.ravel() / 90.0, 3, seed=80 + seed) * 0.5 + 0.5))
    moss = np.clip(moss + 0.35 * (1 - Tt.ravel()) * face_up.ravel(), 0, 1)
    moss = np.concatenate([moss, [0.9 if landable else 0.4]])
    pa = np.zeros((len(verts), 4)); pa[:, 0] = moss; pa[:, 2] = wet_z(verts[:, 0], verts[:, 1], verts[:, 2])    # W6: wet only at the water
    ti = np.ones((len(verts), 4)); ti[:, :3] = (0.82 + 0.18 * moss)[:, None]
    m = vmesh.polymesh_open(verts, faces, [BLEND_ROCK] * len(faces), scale=0.5, paint=pa, tint=ti)
    vmesh.mesh_node(m, group, bake=True, shadows=True, smoothing=70.0)
    top_z = float(cz)
    rim_r = np.hypot(X[:, -1] - kx, Y[:, -1] - ky)
    # z0 keeps its meaning (axis ground - 70: the clip cylinders and keep-outs in mv_places start from it); z_min is the lowest foot
    # vertex (overhaul 5 Q1: make_map sizes the tower's light probe box from it), foot_z the foot ring per column
    return dict(x=kx, y=ky, r=r, top=top_z, rim=float(zz[:, -1].mean()), z0=z0, rim_r=rim_r.tolist(), rim_z=zz[:, -1].tolist(), rim_min=float(rim_r.min()),
                z_min=float(zz[:, 0].min()), foot_z=zz[:, 0].tolist(), old_top=top_z, cap_z=None)


def crown_z(kk, x, y):
    """height of a tower's crown at a point (the fan from the centre vertex to the rim ring); None outside the rim"""
    dx, dy = x - kk['x'], y - kk['y']; d = math.hypot(dx, dy)
    n = len(kk['rim_r']); a = (math.atan2(dy, dx) % (2 * math.pi)) / (2 * math.pi) * n
    i = int(a) % n; j = (i + 1) % n; t = a - int(a)
    rr = kk['rim_r'][i] * (1 - t) + kk['rim_r'][j] * t; rz = kk['rim_z'][i] * (1 - t) + kk['rim_z'][j] * t
    rr = min(rr, kk['rim_r'][i], kk['rim_r'][j]) if d > 0.8 * rr else rr
    if d > rr: return None
    return kk['top'] + (rz - kk['top']) * d / max(rr, 1e-6)


def build_karst(group):
    out = []
    for (kx, ky, kr, kh, ks) in L.KARST:
        out.append(karst_mesh(kx, ky, kr, kh, ks, ks in L.KARST_LANDABLE, group))
    print('karst: %d towers' % len(out))
    return out


# ---------------------------------------------------------------- water
_TRES = {}


def mesh_low(x, y):
    """the lowest the terrain mesh can be at points (x, y): layout.height at the corners of the tile's cells (tile_res: 32 / 64 / 128 u),
    the lower of both triangle splits. Water edges are fitted against this, not the smooth field (12 Nov review: paddy edges 0.5-3 u
    over the 32-u mesh where the field had 8 u to spare)"""
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float)); out = np.empty(x.shape)
    for n in range(len(x)):
        tx, ty = math.floor(x[n] / 512.0) * 512.0 + 256.0, math.floor(y[n] / 512.0) * 512.0 + 256.0
        if (tx, ty) not in _TRES: _TRES[(tx, ty)] = tile_res(tx, ty)
        cs = _TRES[(tx, ty)]; x0 = math.floor(x[n] / cs) * cs; y0 = math.floor(y[n] / cs) * cs; u = (x[n] - x0) / cs; v = (y[n] - y0) / cs
        h00, h10, h01, h11 = (float(q) for q in L.height(np.array([x0, x0 + cs, x0, x0 + cs]), np.array([y0, y0, y0 + cs, y0 + cs])))
        a_ = h00 + u * (h10 - h00) + v * (h11 - h10) if u >= v else h00 + v * (h01 - h00) + u * (h11 - h01)
        b_ = h00 + u * (h10 - h00) + v * (h01 - h00) if u + v <= 1 else h11 + (1 - u) * (h01 - h11) + (1 - v) * (h10 - h11)
        out[n] = min(a_, b_)
    return out


# round 7 K3 (perf A11): every water piece is its own translucent scene object that never merges (measured on the deployed ov6 world node:
# 841 pieces = 841 objects, against 15 on de_ancient), and the river was cut into 96-u slices. MV_WATER_MERGE:
#   1 (default)  the river in pieces of up to 384 u (the size the 13 Nov test maps compiled with a physics hull), the marsh on a 384-u grid,
#                and each moat reach (outside the ring wall: nobody wades there) as one closed mesh
#   2            one closed mesh per water body, the river and the marsh too (cs2-gotchas: water that logs ExtrudeReplaceHull warnings
#                could be swum in fine on three ports, 14 Nov 2026). Only after a wade / swim / splash test of 1
#   0            as before (96-u river slices x 3, 256-u marsh cells, 256-u moat cells)
WATER_MERGE = int(os.environ.get('MV_WATER_MERGE', '1') or 0)
WATER_PIECE = 384.0


def strip_sheet(pts_xy, half_w, z, mat, group, step_t=None, cols=3, square=(), fit=False, z_bot=None, face_mat=None, step=288.0, paint=None):
    """a flat water sheet along a polyline (centre line pts) of half width half_w (step: strip_coarse's; paint(verts) -> blend paint). fit: each side widens (per vertex, up to 320 u more)
    until its edge lies 4 u under the ground (12 Nov review: a fixed width left edges hanging over the banks)"""
    P = np.asarray(pts_xy, float)
    if z_bot is None: z_bot = z - 8.0
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
    n = len(P)
    nr = []
    for i in range(n):
        a = P[max(i - 1, 0)]; b = P[min(i + 1, n - 1)]
        d = b - a; d /= max(np.linalg.norm(d), 1e-9); nrm = np.array([-d[1], d[0]])
        if (i == 0 and 'start' in square) or (i == n - 1 and 'end' in square): nrm = np.array([0.0, 1.0]) / max(abs(d[0]), 0.5)    # cut along y: the next sheet starts on this line
        nr.append(nrm)
    Wd = np.full((n, 2), float(half_w))
    if fit:
        ws = half_w + np.arange(0.0, 321.0, 8.0)
        for i in range(n):
            for k, sg in enumerate((-1.0, 1.0)):
                ex_, ey_ = P[i, 0] + nr[i][0] * sg * ws, P[i, 1] + nr[i][1] * sg * ws
                # the mesh is 64 / 128-u cells on the outer reaches: the lowest of the point and four around it at 64 u
                g = np.min([L.height(ex_ + ox, ey_ + oy) for (ox, oy) in ((0, 0), (64, 0), (-64, 0), (0, 64), (0, -64))], axis=0)
                ok = np.nonzero(g >= z + 4.0)[0]
                Wd[i, k] = ws[ok[0]] + 8.0 if len(ok) else ws[-1]
        Wd = np.maximum(Wd, np.maximum(np.roll(Wd, 1, 0), np.roll(Wd, -1, 0)))       # the edge between two vertices dips: take the wider neighbour
        if WATER_MERGE:                                                  # (round 7 K3) longer, wider pieces off the same fitted line
            P, nr, Wd = strip_coarse(P, nr, Wd, step); n = len(P)
            wn = np.linalg.norm(np.asarray(nr, float), axis=1)[:, None] * Wd; cols = max(1, int(math.ceil(wn.sum(1).max() / WATER_PIECE)))
            while max(float((wn[:, 0] * np.clip(-s0, 0, 1) - wn[:, 0] * np.clip(-s0 - 2 / cols, 0, 1) + wn[:, 1] * np.clip(s0 + 2 / cols, 0, 1)
                             - wn[:, 1] * np.clip(s0, 0, 1)).max()) for s0 in (-1 + 2 * j / cols for j in range(cols))) > WATER_PIECE: cols += 1
    verts = []; idx = np.zeros((n, cols + 1), np.int64)
    for i in range(n):
        nrm = nr[i]
        for j in range(cols + 1):
            s = -1 + 2 * j / cols; w = Wd[i, 0] if s < 0 else Wd[i, 1]
            vx = P[i, 0] + nrm[0] * w * s
            if 'end' in square: vx = min(vx, P[-1, 0])            # a fitted (wider) strip must not reach past its square end into the next sheet
            if 'start' in square: vx = max(vx, P[0, 0])
            idx[i, j] = len(verts); verts.append((vx, P[i, 1] + nrm[1] * w * s, z))
    faces = []
    for i in range(n - 1):
        for j in range(cols):
            faces.append([idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]])
    verts = np.asarray(verts, float)
    a, b, c = verts[faces[0][0]], verts[faces[0][1]], verts[faces[0][2]]
    if np.cross(b - a, c - a)[2] < 0: faces = [f[::-1] for f in faces]
    water_volume(verts, faces, z_bot, mat, group, pieces=True, face_mat=face_mat, paint=paint(verts) if paint else None)
    return len(faces)


def strip_coarse(P, nr, Wd, step=288.0):
    """(round 7 K3) the strip's line with a vertex about every `step` u instead of every 96: the ends and their cut directions stay as they
    are; each kept side width covers every dropped one between its neighbours, measured from the new straight edge (+ 8 u), so the edge
    stays under the bank. -> (P, nr, Wd)"""
    n = len(P); cum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    m = max(1, int(math.ceil(cum[-1] / step))); keep = sorted({int(np.argmin(np.abs(cum - cum[-1] * k / m))) for k in range(m + 1)} | {0, n - 1})
    nr = np.asarray(nr, float)
    while True:
        W2 = Wd[keep].copy()
        for _ in range(12):                                              # widen both ends of a side's edge until no fitted point is outside it
            bad = 0
            for a, (i, j) in enumerate(zip(keep[:-1], keep[1:])):
                for k, sg in enumerate((-1.0, 1.0)):
                    A = P[i] + nr[i] * sg * W2[a, k]; B = P[j] + nr[j] * sg * W2[a + 1, k]; d = B - A; ln = max(float(np.hypot(*d)), 1e-9)
                    nn = np.array([-d[1], d[0]]) / ln; nn = nn if np.dot(nn, nr[i] * sg) > 0 else -nn
                    q = P[i:j + 1] + nr[i:j + 1] * sg * Wd[i:j + 1, k:k + 1]; over = float(((q - A) @ nn)[1:-1].max()) if j > i + 1 else 0.0
                    if over > 0.5: W2[a, k] += over + 0.5; W2[a + 1, k] += over + 0.5; bad += 1
            if not bad: break
        S = [P[keep] + nr[keep] * sg * W2[:, k:k + 1] for k, sg in enumerate((-1.0, 1.0))]      # the two long edges: a bend or a widening
        far = np.maximum(*[np.linalg.norm(np.diff(s, axis=0), axis=1) for s in S])              # stretches the outer one past WATER_PIECE:
        cut = [(i + j) // 2 for i, j, l_ in zip(keep[:-1], keep[1:], far) if l_ > WATER_PIECE and j > i + 1]      # that span is halved
        if not cut: return P[keep], nr[keep], W2
        keep = sorted(set(keep) | set(cut))


def rect_sheet(x0, y0, x1, y1, z, mat, group, cell=256.0, z_bot=None, pieces=True):
    if WATER_MERGE and pieces: cell = WATER_PIECE
    rnd = math.ceil if (WATER_MERGE and pieces) else round
    nx = max(1, int(rnd((x1 - x0) / cell))); ny = max(1, int(rnd((y1 - y0) / cell)))
    X, Y = np.meshgrid(np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1), indexing='ij')
    Z = np.full(X.shape, float(z))
    verts, faces, mats = vmesh.grid_sheet(X, Y, Z, lambda i, j: mat)
    water_volume(verts, faces, z - 8.0 if z_bot is None else z_bot, mat, group, pieces=pieces)
    return len(faces)


WATER_BOXES = []          # (lo, hi, material) of every water volume made, for the probes


def water_volume(verts, faces, z_bot, mat, group, name=None, pieces=False, paint=None, face_mat=None):
    """playtest 1: water CS2 treats as water (wading, swimming, splashes, the underwater view) is a CLOSED volume in a func_water:
    the sheet (faces CCW from above) is the top in the water material, the same faces at z_bot under it and the walls round its edge
    are toolsnodraw (docs/reference/cs2-gotchas.md, water). The material must carry mapbuilder.water / mapbuilder.nonsolid (Valve's
    water materials do; hr_river_water_001 does not and was a solid floor).
    paint (n, 4): vertex blend paint of the sheet (the water shader's roughness, foam, debris); face_mat(centre) -> material of a piece. Both
    only with pieces."""
    V = np.asarray(verts, float); n = len(V)
    Vb = V.copy(); Vb[:, 2] = z_bot
    allv = np.vstack([V, Vb])
    if WATER_MERGE >= 2: pieces = False                                   # (round 7 K3)
    if pieces:
        # 13 Nov (playtest 1 build, BUILD_LOG_1 "Stage 5"): resourcecompiler gives a func_water mesh no physics hull ("ExtrudeReplaceHull
        # failed ... Failed to create physics hulls") when the mesh is curved (the river and oxbow strips) or long (the marsh as one box,
        # even on a 256 grid; a single 512 box; a 96 x 1200 box), so the river, marsh and oxbow had no water to swim in. Test maps
        # (world + phys compile) passed 256 / 384 boxes and every set of per-face prisms. So: one func_water, one closed prism per top face.
        e = vmaplib.ent('func_water', ((V[:, 0].min() + V[:, 0].max()) / 2, (V[:, 1].min() + V[:, 1].max()) / 2, float(V[:, 2].max())), group=group,
                        **({'targetname': name} if name else {}))
        def area2(q): return sum(V[q[j], 0] * V[q[(j + 1) % len(q)], 1] - V[q[(j + 1) % len(q)], 0] * V[q[j], 1] for j in range(len(q)))
        convex = []
        for f in faces:                       # a non-convex quad (the clipped square end of a strip) -> two triangles that stay CCW
            f = list(f)
            if len(f) == 4:
                P2 = V[f][:, :2]; d1 = np.roll(P2, -1, 0) - P2; d2 = np.roll(P2, -2, 0) - np.roll(P2, -1, 0)
                cr = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
                if not ((cr > 1e-6).all() or (cr < -1e-6).all()):
                    for t1, t2 in (([f[0], f[1], f[2]], [f[0], f[2], f[3]]), ([f[1], f[2], f[3]], [f[1], f[3], f[0]])):
                        if area2(t1) > 1e-6 and area2(t2) > 1e-6: convex += [t1, t2]; break
                    continue
            convex.append(f)
        for f in convex:
            k = len(f); pv = np.vstack([V[list(f)], Vb[list(f)]])
            pf = [list(range(k)), [k + j for j in range(k)][::-1]] + [[j, k + j, k + (j + 1) % k, (j + 1) % k] for j in range(k)]
            pm = [face_mat(V[list(f)].mean(0)) if face_mat else mat] + [NODRAW] * (k + 1)
            pp = np.vstack([paint[list(f)]] * 2) if paint is not None else None
            e.attr('children')[2].append(vmesh.mesh_node(vmesh.polymesh_open(pv, pf, pm, scale=0.5, paint=pp), group, attach=False, bake=False, shadows=False))
        WATER_BOXES.append((allv.min(0), allv.max(0), mat))
        return e
    used = {}
    for f in faces:
        for k in range(len(f)): used[(f[k], f[(k + 1) % len(f)])] = used.get((f[k], f[(k + 1) % len(f)]), 0) + 1
    out_f = [list(f) for f in faces]; mats = [mat] * len(faces)
    out_f += [[v + n for v in f[::-1]] for f in faces]; mats += [NODRAW] * len(faces)
    for (a, b) in used:
        if (b, a) in used: continue                                   # inner edge
        out_f.append([a, a + n, b + n, b]); mats.append(NODRAW)       # a wall facing out of the volume
    e = vmaplib.ent('func_water', ((V[:, 0].min() + V[:, 0].max()) / 2, (V[:, 1].min() + V[:, 1].max()) / 2, float(V[:, 2].max())), group=group,
                    **({'targetname': name} if name else {}))
    e.attr('children')[2].append(vmesh.mesh_node(vmesh.polymesh_open(allv, out_f, mats, scale=0.5), group, attach=False, bake=False, shadows=False))
    WATER_BOXES.append((allv.min(0), allv.max(0), mat))
    return e


def upper_river_pts():
    """the upper reach's centre line, ending at FALL_X - 4 (build_water)"""
    xs = np.arange(-L.TERRAIN_X, L.FALL_X - 4.0, 96.0)
    return [(float(x), float(L.river_y(x))) for x in xs] + [(L.FALL_X - 4.0, float(L.river_y(L.FALL_X - 4.0)))]


def upper_river_end():
    """-> (point, direction) of the line the upper reach's water ends on: strip_sheet cuts a strip's end across its last centre-line
    segment (overhaul 6 W5: the lip's own water starts on this line, mv_waterfall.lip_water, so the two sheets neither gap nor overlap)"""
    P = np.asarray(upper_river_pts(), float)
    d = P[-1] - P[-2]; d /= max(np.linalg.norm(d), 1e-9)
    return P[-1], np.array([-d[1], d[0]])


def build_water(group):
    n = 0
    # the river: lower reach from the fall to the marsh, the upper reach above the fall
    MX = L.MARSH_X0 - 8.0          # the river / marsh seam on a 16-u cell edge, not through cell centres (check_play read it as a z-fight)
    xs = np.arange(L.FALL_X + 4.0, MX + 1e-6, 96.0)
    pts = [(float(x), float(L.river_y(x))) for x in xs] + [(MX, float(L.river_y(MX)))]
    bot = L.WATER_Z - L.CHANNEL_D - 50.0                                                 # under the deepest bed and the plunge pool
    n += strip_sheet(pts, L.RIVER_HW + 50.0, L.WATER_Z, WATER, group, square=('end',), fit=True, z_bot=bot)        # 12 Nov review: its slanted end overlapped the marsh sheet (z-fight)
    pts = upper_river_pts()
    import mv_rapids                                          # fix round 23 Dec: the last reach before the lip runs quicker
    n += strip_sheet(pts, L.RIVER_HW + 50.0, L.UPPER_WATER_Z, WATER, group, fit=True, z_bot=bot + L.FALL_H,
                     **(dict(face_mat=lambda c: mv_rapids.water_at(WATER, c[0]), step=mv_rapids.WATER_PIECE_U, paint=mv_rapids.river_paint) if mv_rapids.water_mat(WATER) != WATER else {}))        # fitted: a fixed +86 hung over the south bank; (24 Dec) in steps, foam painted
    # the marsh: one wide sheet, the ground pokes through as islands; each long edge moves out until the ground along it is 4 u over the water
    xm = np.linspace(MX, L.TERRAIN_X, 160)
    ry = L.river_y(xm); yr0 = float(ry.min()) - 1080.0; yr1 = float(ry.max()) + 1080.0
    while yr0 > -L.TERRAIN_Y and not (L.height(xm, np.full(xm.shape, yr0)) >= L.WATER_Z + 4.0).all(): yr0 -= 32.0
    while yr1 < L.TERRAIN_Y and not (L.height(xm, np.full(xm.shape, yr1)) >= L.WATER_Z + 4.0).all(): yr1 += 32.0
    yr0 -= 64.0; yr1 += 64.0                                      # one mesh cell more: the 64-u mesh dips between the samples
    n += rect_sheet(MX, yr0, L.TERRAIN_X, yr1, L.WATER_Z, WATER_STILL, group, cell=256.0, z_bot=bot)      # round 6 V5: still water      # 13 Nov: 512 -> 256, as per-cell prisms (water_volume pieces)
    # the oxbow lake
    n += strip_sheet(L.OXBOW, 86.0, L.WATER_Z, WATER_STILL, group, cols=2, z_bot=L.WATER_Z - L.OXBOW_DEPTH - 30.0)
    # paddies: one sheet per cell, inset past the dike foot so the edge is buried in the rising floor
    for (x0, x1, yr0_, yr1_, cx, cy, rows_up, z0) in ((L.PADDY_X0, L.PADDY_X1, L.PADDY_YR0, L.PADDY_YR1, L.PADDY_CELL_X, L.PADDY_CELL_Y, -1, 14.0),
                                                     (L.PADDY2_X0, L.PADDY2_X1, L.PADDY2_YR0, L.PADDY2_YR1, L.PADDY2_CELL_X, L.PADDY2_CELL_Y, 1, 16.0)):
        ncol = int(round((x1 - x0) / cx)); nrow = int(round((yr1_ - yr0_) / cy))
        for c in range(ncol):
            for r_ in range(nrow):
                ridx = (nrow - 1 - r_) if rows_up < 0 else r_
                floor = z0 + 8.0 * ridx + 1.5 * c
                # 12 Nov review: one inset for all four sides left edges 0.5 u over the ground (a few under it on the mesh): each side
                # moves out, up the dike flank, until the ground along it stands 4 u over the water
                ins = [L.PADDY_DIKE_HW + 16.0] * 4                 # west, east, south, north
                tt = np.linspace(0.0, 1.0, 48)
                for k in range(4):
                    best = None
                    while ins[k] > 4.0:
                        ax0, ax1 = x0 + c * cx + ins[0], x0 + (c + 1) * cx - ins[1]
                        by0, by1 = yr0_ + r_ * cy + ins[2], yr0_ + (r_ + 1) * cy - ins[3]
                        ex_ = [np.full(48, ax0), np.full(48, ax1), ax0 + (ax1 - ax0) * tt, ax0 + (ax1 - ax0) * tt][k]
                        ey_ = [by0 + (by1 - by0) * tt, by0 + (by1 - by0) * tt, np.full(48, by0), np.full(48, by1)][k]
                        gmin = float((np.minimum(L.height(ex_, ey_ + L.river_y(ex_)), mesh_low(ex_, ey_ + L.river_y(ex_))) - (floor - 1.0)).min())
                        if best is None or gmin > best[0]: best = (gmin, ins[k])
                        if gmin >= 6.0: break                        # measured on the mesh (mesh_low): 6 u to spare
                        ins[k] -= 4.0
                    if best is not None and best[0] < 6.0: ins[k] = best[1]      # never reached 6 u: the inset with the most clearance
                ax0, ax1 = x0 + c * cx + ins[0], x0 + (c + 1) * cx - ins[1]
                by0, by1 = yr0_ + r_ * cy + ins[2], yr0_ + (r_ + 1) * cy - ins[3]
                # cells follow the river: convert yr to y per column of vertices (the river only curves gently over one cell)
                X, Y = np.meshgrid(np.linspace(ax0, ax1, 3), np.linspace(by0, by1, 3), indexing='ij')
                Yw = Y + L.river_y(X)
                Z = np.full(X.shape, floor - 1.0)
                verts, faces, mats = vmesh.grid_sheet(X, Yw, Z, lambda i, j: WATER_PADDY)
                water_volume(verts, faces, floor - 14.0, WATER_PADDY, group)
                n += len(faces)
    n += build_moat(group)                                   # overhaul 5 (track W): the moat outside the ring wall
    # under the deep channel: the underwater post-processing (docs/porting/pipeline.md `water`: its top 80 u under the surface, since the
    # volume tests the player's feet: the eyes are then under), one box per reach
    for (x0_, x1_, wz) in ((L.FALL_X, L.MARSH_X0, L.WATER_Z), (-L.TERRAIN_X, L.FALL_X, L.UPPER_WATER_Z)):
        xs_ = np.linspace(x0_, x1_, 64); ry_ = L.river_y(xs_)
        lo_ = np.array([x0_, float(ry_.min()) - L.RIVER_HW - 40.0, wz - L.CHANNEL_D - 60.0]); hi_ = np.array([x1_, float(ry_.max()) + L.RIVER_HW + 40.0, wz - 80.0])
        e = vmaplib.ent('post_processing_volume', tuple((lo_ + hi_) / 2), group=group, StartDisabled='0', spawnflags='4097', postprocessing=UNDERWATER_VPOST,
                        master='0', minexposure='0', maxexposure='0.3', enableexposure='1', exposurespeedup='1', exposurespeeddown='1', fadetime='0.1')
        e.attr('children')[2].append(vmesh.mesh_node(vmesh.box_mesh(*lo_, *hi_, NODRAW), group, attach=False, bake=False, shadows=False))
    # a water surface crossed by several probe volumes shows each volume edge in its reflection (cs2-gotchas, waterprobe): the upper river
    # and the marsh reach past x +-6500 (valley / far volumes) and get a thin volume of their own, one level above both
    for (lo_, hi_, m_) in WATER_BOXES:
        if m_ not in (WATER, WATER_STILL) or (lo_[0] > -6500.0 and hi_[0] < 6500.0): continue      # (round 6: the still marsh too)
        top = hi_[2]; mn = np.array([lo_[0] - 48.0, lo_[1] - 48.0, top - 200.0]); mx = np.array([hi_[0] + 48.0, hi_[1] + 48.0, top + 16.0]); o = (mn + mx) / 2
        vmaplib.ent('env_combined_light_probe_volume', tuple(o), group=group, box_mins='%g %g %g' % tuple(mn - o), box_maxs='%g %g %g' % tuple(mx - o),
                    voxel_size='48.0', indoor_outdoor_level='1', targetname='mv_water_probe')
    print('water: %d faces in %d func_water volumes (river %s, still %s)' % (n, len(WATER_BOXES), WATER, WATER_STILL))
    # round 6 V5 (a-c): shore foam, flow streaks, ford riffles, the pier's and the pool rocks' foam collars and wakes, the weirs' foam
    # (tools/mv_waterfall.river_fx: additive, non-solid, vis-excluded). MV_RIVER_FOAM=0: none
    if os.environ.get('MV_RIVER_FOAM', '1') != '0':
        import mv_waterfall as WF_
        WF_.river_fx(group)
    return n


# ---------------------------------------------------------------- overhaul 5 (track W): the moat
MOAT_STATS = {}


def _mesh_low_v(x, y):
    """mesh_low for many points with one layout.height call (the same cells and the lower of both splits)"""
    return np.minimum(*_mesh_split_v(x, y))


def _mesh_split_v(x, y):
    """(round 6) -> (a, b): the terrain mesh's height at many points for both triangle splits of their cells (the compiler picks one)"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    tx = np.floor(x / 512.0) * 512.0 + 256.0; ty = np.floor(y / 512.0) * 512.0 + 256.0
    cs = np.empty(x.shape)
    for k in set(zip(tx.tolist(), ty.tolist())):
        if k not in _TRES: _TRES[k] = tile_res(*k)
    for n in range(len(x)): cs[n] = _TRES[(tx[n], ty[n])]
    x0 = np.floor(x / cs) * cs; y0 = np.floor(y / cs) * cs; u = (x - x0) / cs; v = (y - y0) / cs
    H = L.height(np.concatenate([x0, x0 + cs, x0, x0 + cs]), np.concatenate([y0, y0, y0 + cs, y0 + cs])).reshape(4, -1)
    h00, h10, h01, h11 = H
    a_ = np.where(u >= v, h00 + u * (h10 - h00) + v * (h11 - h10), h00 + v * (h01 - h00) + u * (h11 - h01))
    b_ = np.where(u + v <= 1, h00 + u * (h10 - h00) + v * (h01 - h00), h11 + (1 - u) * (h01 - h11) + (1 - v) * (h10 - h11))
    return a_, b_


def build_moat(group):
    """the moat outside the ring wall (layout.moat_table: reaches about 1 k long, each with its own level; layout.moat_cut digs the
    ground). Per wet reach: one func_water of per-face prisms (2 columns x 256-u segments; long or curved water bodies got no physics
    hull, playtest 1), its long edges moved in from the band edges until the ground along them stands 4 u over the water (mesh_low: the
    built mesh, not only the formula); its ends lie on the mitre bisector at the ring's corners. A stone weir (world mesh) closes each
    end of a reach that meets a different level or a dry reach. Nobody walks here (the ring wall is 640 u); helicopters see it."""
    if getattr(L, 'RING', None) is None or os.environ.get('MV_WALLS', '1') == '0': return 0
    WEIR = 'materials/de_ancient/hr_ancient_wall_stone_01_moss_wet.vmat'
    vmesh.TEX_SIZE.setdefault(WEIR, (1024, 1024))
    d0, d1 = L.moat_band(); E = L.ring_edges(); tab = L.moat_table()
    n = 0; st = dict(reaches=0, dry=0, prisms=0, weirs=0, edge_short=0); MOAT_STATS['weir_quads'] = []; MOAT_STATS['weir_foam'] = []
    def tan_half(na, nb): return math.tan(math.acos(float(np.clip(np.dot(na, nb), -1.0, 1.0))) / 2.0)
    for i, (a, b, u, nrm, l_) in enumerate(E):
        T0 = tan_half(E[i - 1][3], nrm); T1 = tan_half(E[(i + 1) % len(E)][3], nrm)
        bnd, lev = tab[i]['bounds'], tab[i]['levels']
        def t_lo(j, d): return -d * T0 if j == 0 else bnd[j]
        def t_hi(j, d): return l_ + d * T1 if j == len(lev) - 1 else bnd[j + 1]
        W_ = lambda t, d: (a[0] + u[0] * t + nrm[0] * d, a[1] + u[1] * t + nrm[1] * d)
        for j, z in enumerate(lev):
            if np.isnan(z): st['dry'] += 1; continue
            st['reaches'] += 1
            # the long edges: in from the band edges until the ground (formula and mesh) stands 4 u over the water along them
            # every candidate inset at once (one height call per side: the scalar search took 8 minutes)
            es = np.arange(L.MOAT_BANK * 0.7, 7.9, -8.0)
            def clear(dd):
                tt = np.array([np.linspace(t_lo(j, d), t_hi(j, d), 40) for d in dd]); x, y = W_(tt, dd[:, None])
                return (np.minimum(L.height(x.ravel(), y.ravel()), _mesh_low_v(x.ravel(), y.ravel())).reshape(x.shape).min(1)) - z
            ca = clear(d0 + es); cb = clear(d1 - es)
            ia = int(np.argmax(ca >= 4.0)) if (ca >= 4.0).any() else int(np.argmax(ca))
            ib = int(np.argmax(cb >= 4.0)) if (cb >= 4.0).any() else int(np.argmax(cb))
            ea, eb = float(es[ia]), float(es[ib])
            if ca[ia] < 4.0 or cb[ib] < 4.0: st['edge_short'] += 1
            da, db = d0 + ea, d1 - eb
            ds = np.linspace(da, db, 3)
            nt = max(1, int(math.ceil((t_hi(j, db) - t_lo(j, da)) / 256.0)))
            verts = []
            for d in ds:
                for k in range(nt + 1):
                    t = t_lo(j, d) + (t_hi(j, d) - t_lo(j, d)) * k / nt; x, y = W_(t, d)
                    verts.append((float(x), float(y), float(z)))
            faces = []
            for c in range(len(ds) - 1):
                for k in range(nt):
                    p0 = c * (nt + 1) + k; p1 = p0 + 1; q0 = p0 + nt + 1; q1 = q0 + 1
                    f = [p0, p1, q1, q0]                                           # CCW from above: u then n is clockwise for an outward n
                    P2 = np.array([verts[q][:2] for q in f]); ar = 0.5 * sum(P2[m, 0] * P2[(m + 1) % 4, 1] - P2[(m + 1) % 4, 0] * P2[m, 1] for m in range(4))
                    faces.append(f if ar > 0 else f[::-1])
            water_volume(verts, faces, z - L.MOAT_DEPTH - 16.0, WATER_STILL, group, pieces=not WATER_MERGE)      # round 6 V5: a still moat; round 7 K3: one mesh a reach
            n += len(faces); st['prisms'] += len(faces)
            # weirs where the level changes or the water ends
            for jj, tside in ((j - 1, 'lo'), (j + 1, 'hi')):
                nb = lev[jj] if 0 <= jj < len(lev) else tab[(i + (1 if tside == 'hi' else -1)) % len(E)]['levels'][0 if tside == 'hi' else -1]
                if not np.isnan(nb) and abs(nb - z) < 0.5: continue               # same level on (at a corner: the next side carries on)
                if tside == 'lo' and not np.isnan(nb): continue                    # a wet neighbour below t emits the shared weir from its 'hi' end
                tz = max(z, z if np.isnan(nb) else nb) + 10.0
                zb = z - L.MOAT_DEPTH - 24.0
                tc = (lambda d: t_lo(j, d)) if tside == 'lo' else (lambda d: t_hi(j, d))
                sg = 1.0 if tside == 'lo' else -1.0
                q = []
                for (d, dt) in ((d0 + 8.0, 0.0), (d1 - 8.0, 0.0), (d1 - 8.0, 48.0), (d0 + 8.0, 48.0)):
                    x, y = W_(tc(d) + sg * dt - sg * 24.0, d); q.append((float(x), float(y)))
                ar = 0.5 * sum(q[m][0] * q[(m + 1) % 4][1] - q[(m + 1) % 4][0] * q[m][1] for m in range(4))
                if ar < 0: q = q[::-1]
                v = [(x, y, zb) for x, y in q] + [(x, y, tz) for x, y in q]
                f = [[3, 2, 1, 0], [4, 5, 6, 7]] + [[m, (m + 1) % 4, 4 + (m + 1) % 4, 4 + m] for m in range(4)]
                vmesh.mesh_node(vmesh.polymesh_open(v, f, [WEIR] * 6), group)
                st['weirs'] += 1
                MOAT_STATS.setdefault('weir_quads', []).append([[round(x, 1), round(y, 1)] for x, y in q])     # ov5 fix pass: check_play 7 reads them (world_sites.json)
                # round 6 V5 (c): the weir's wet faces for mv_waterfall.river_fx's foam strips: (a, b, water z, outward unit normal)
                tf_ = lambda t_: [W_(t_(d), d) for d in (d0 + 8.0, d1 - 8.0)]
                own_t = (lambda d: tc(d) + 24.0) if tside == 'lo' else (lambda d: tc(d) - 24.0)
                own_n = u if tside == 'lo' else -u
                MOAT_STATS['weir_foam'].append((tf_(own_t)[0], tf_(own_t)[1], float(z), (float(own_n[0]), float(own_n[1]))))
                if not np.isnan(nb):
                    oth_t = (lambda d: tc(d) - 24.0) if tside == 'lo' else (lambda d: tc(d) + 24.0)
                    MOAT_STATS['weir_foam'].append((tf_(oth_t)[0], tf_(oth_t)[1], float(nb), (float(-own_n[0]), float(-own_n[1]))))
    MOAT_STATS.update(st)
    print('moat: %d wet reaches (%d dry), %d prisms, %d weirs, %d reaches with an edge under 4 u of bank' % (
        st['reaches'], st['dry'], st['prisms'], st['weirs'], st['edge_short']))
    return n


# ---------------------------------------------------------------- shells, clips
def build_sky_shell(group):
    v, faces = vmaplib.box_faces(-L.SKY_X, -L.SKY_Y, L.SKY_Z0, L.SKY_X, L.SKY_Y, L.SKY_Z1, inward=True)
    vmesh.mesh_node(vmesh.polymesh_open(v, faces, [SKYBOX] * 6, scale=1.0), group, bake=False, shadows=False, visexclude=False)


def clip_box(x0, y0, z0, x1, y1, z1, group):
    vmesh.mesh_node(vmesh.box_mesh(x0, y0, z0, x1, y1, z1, CLIP), group, bake=False, shadows=False, visexclude=True)


def clip_slab(p, q, z0, z1, group, t=4.0):
    """thin player clip between two xy points"""
    p = np.asarray(p, float); q = np.asarray(q, float)
    d = q - p; l = np.linalg.norm(d)
    if l < 1: return
    R = np.array([[d[0] / l, -d[1] / l, 0], [d[1] / l, d[0] / l, 0], [0, 0, 1.0]])
    c = ((p + q) / 2).tolist() + [(z0 + z1) / 2]
    vmesh.mesh_node(vmesh.oriented_box_mesh(c, (l / 2, t / 2, (z1 - z0) / 2), R, CLIP), group, bake=False, shadows=False, visexclude=True)


def build_edge_clips(group):
    """keep players inside the play space: tall clip walls just outside it (helicopters use the script's soft box)"""
    X, Y = L.MAP_X + 200.0, L.MAP_Y + 200.0
    zlo, zhi = -200.0, 1400.0
    clip_box(-X - 16, -Y, zlo, -X, Y, zhi, group); clip_box(X, -Y, zlo, X + 16, Y, zhi, group)
    clip_box(-X, -Y - 16, zlo, X, -Y, zhi, group); clip_box(-X, Y, zlo, X, Y + 16, zhi, group)


# ---------------------------------------------------------------- lightmap player space
def build_lmres(group, cell=256.0, samples=8):
    """toolslightmapres shell over the walkable band: the valley within 3400 of the river plus the bases.
    Coarse cells on purpose: at 64-u cells the shell had 47,912 faces and the compiler's lightmap charting ("Charting N unique
    meshes") ran for 26+ minutes on one core without finishing (first map compile, 12 Nov 2026); without the shell the same
    meshes chart in 0.2 s. 256-u cells, sampled every 32 u for the ground range, keep it to a few thousand faces."""
    x0, y0 = -L.MAP_X, -L.MAP_Y
    nx, ny = int(2 * L.MAP_X / cell), int(2 * L.MAP_Y / cell)
    CX = x0 + (np.arange(nx) + 0.5) * cell; CY = y0 + (np.arange(ny) + 0.5) * cell
    CX, CY = np.meshgrid(CX, CY, indexing='ij')
    occ = np.abs(CY - L.river_y(CX)) < 3300.0
    occ |= np.hypot(CX - L.CT_BASE[0], CY - L.CT_BASE[1]) < L.CT_FOOT_R
    occ |= np.hypot(CX - L.T_BASE[0], CY - L.T_BASE[1]) < L.T_FOOT_R
    occ &= L.karst_dist(CX, CY) > -20.0
    G.lmres_terrain(occ, x0, y0, cell, L.height, below=8.0, above=160.0, samples=samples, group=group)
    return int(occ.sum())
