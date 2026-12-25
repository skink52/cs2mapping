"""mg_monsoon overhaul 7 round 3: leaf litter and dirt patches as ground overlays (mv_overlay's LITTER kind).

Large jungle maps break up their ground with decal patches (de_inferno: shared_base overlay_ground_nature_debris_01 x3,
overlay_ground_dirt_debris_01 x5); here they are terrain-conforming overlay meshes like mv_overlay's wall-foot strips: csgo_static_overlay
materials, physicsType none, no shadows, vis-excluded, a little over the terrain mesh, merged into one mesh per 1024-u cell. Nothing can
touch, block or occlude them: gameplay, collision, nav, cover and vis are unchanged.

  where   under tree crowns (a trunk within 350 u of the patch centre), along road and trail edges (the patch body between road
          half width + 40 u and + 120 u), in the inside corners of walls 40 u or more tall (temple and court corners, ruins)
  never   within road half width + 40, FLAG_R + 60 of a flag, on the base plateaus, near tunnel portals, in water / paddies / the moat /
          karst holes, over stone or any other world mesh lying near the ground (paths, decks, berms), inside building footprints or
          placement keep-outs (spawns, pads, seats, ladders, doorsteps...), outside the FOOT line, on slopes over 35 degrees, over or
          next to mv_overlay's own ground strips, or over another patch
  shape   a 96-220 u square (random yaw; edge patches square to the road, corner patches to the walls), an n x n grid of quads,
          n = size / 30 u (4-8, so it can follow the 32-u terrain mesh), with the texture's empty cells left out; the texture is a
          single blob (alpha 0 at its border), so uv 0..1 over the square in one of 8 orientations; darkened by a vertex tint
  height  every vertex 1.3 u (along the terrain normal) over the terrain mesh as W.T's grid gives it; then every triangle of BOTH
          diagonal splits of every quad is lifted until it clears the terrain mesh by 1.0 u (along its normal) at 28 samples, so
          mv_placecheck 15 (coplanar faces / faces hugging the terrain within 0.5 u) never sees it whichever way the compiler splits
          the quads; patches that would float more than FLOAT_MAX over a concave crease are dropped
  overlap layer 0 never overlaps itself or the strips (a conservative 8-u raster test, 6 u expansion on both sides). Layer 1 (tree and
          corner patches, MV_LITTER_LAYER2=0 off) may cover up to 65 % of layer-0 patches, never another layer-1 patch or a strip; its
          triangles are lifted to clear the exact surface of the layer-0 patches under it by CLR as well, so no two faces are coplanar
Patch list for later layers: W.litter_patches [(x, y, half size, material, source, layer)].
Flags: MV_LITTER=0 off (default on); MV_LITTER_N target patch count (1800); MV_LITTER_TRIS triangle cap (80000);
MV_LITTER_FADE fademaxdist of the cell meshes (3200, fademindist 0.8 x; 0 = no fade, as the strips); MV_LITTER_LAYER2=0 one layer only.
MV_OVERLAY=0 turns this off with the rest.

Round 5 (R5, R8c; 22 Dec 2026). The gen-7a reviews read the patches as square brown carpets, "orange", "mulch": the brightest, most
saturated things in r_path. Each change has its own switch (default on); all four off give the pre-round-5 output exactly.
  MV_LITTER_SHAPE    (a) 60-140 u patches in groups of 2-4 that overlap (layer 1 now takes path-edge patches too), instead of single
                     96-220 u squares; a third layer (layer 2: over layer-0 and layer-1 patches, never another layer-2 patch, lifted to clear
                     both by CLR) so the groups can close up; a 3 x 3 grid under 90 u (fewer triangles); every patch drops some of its outer, mostly empty
                     quads (one of 3 erosion variants, picked from the texture's measured opacity per cell, FRAC) so the outline is
                     not the grid's; MV_LITTER_VALPHA (default on, needs SHAPE) puts a world-space noise (0.3-1.0) into the vertex alpha of
                     the kept set's outer vertices: with the overlay's alpha test (F_BLEND_MODE 2, F_PAINT_VERTEX_COLORS) the blob's rim
                     is eaten irregularly (that the shader multiplies vertex alpha in is not verified in game; mv_shots draws it so)
  MV_LITTER_TINT     (b) the vertex tint follows the ground under each vertex: mv_terrain.paint's grass / mud weight, tint and wetness
                     give the terrain colour there (layer means measured from mv_mud_color / mv_grass_color); the patch colour is pulled
                     TINT_PULL of the way to TINT_DARK x that colour, so the leaves take the ground's hue (olive on grass, grey-brown on
                     mud) and lose the orange; +-8 % per patch
  MV_LITTER_CELL_AT  (round 6B) the ground tint is read with the terrain tile's own cell size (mv_terrain.cell_at), not a flat 32 u;
                     surface_z(x, y) gives the litter's solved top to later layers (mv_detail_ground's on-litter debris)
  MV_LITTER_DOWNHILL (c) under the crowns, 70 % of the groups sit on the trunk's downhill side (+-35 deg), as mv_detail_ground's litter
  MV_LITTER_MUD      (R8c) build_mud(W): MUD fans (dirt_debris, a dark wet-mud tint) at W.mud_spots, which mv_dress_mil fills (empty by
                     default: nothing is made). Called after detail_pass (one line in mv_places.build). A spot is (x, y), (x, y, r) or
                     (x, y, r, dir_deg) or a dict with those keys: r = the fan's reach (50-200 u, default 90), dir = where it spreads (out
                     of the door; None = a round splash). 2-4 patches a fan; the mud may go near buildings and on roads and the base
                     plateaus (no footprint margin, no road / base rule), never more than 16 u inside a building's own bounds, never on the
                     flat ground props (puddles, debris cards, leaf piles), the strips, stone or world meshes, water, slopes over 35 deg or
                     a flag circle; every mud triangle is lifted to clear the terrain and every litter / earlier mud patch under it by CLR
                     (no coplanar faces). Patches -> W.mud_patches and W.litter_patches (source 'mud', layer 2). MV_LITTER=0 turns it off
                     too. Overlay meshes only: no solids, no shadows, vis-excluded: gameplay, cover and sight lines are unchanged.
Round 6 (J5_ground, 22 Dec 2026). build_mud skips W.mud_spots entries of kind 'track' / 'sand' (mv_dress_mil's vehicles and sandbag
walls), keeps its placed patches in _CTX['mud'] and then calls mv_overlay.build_marks(W) (ruts, tracks, spill, scorch, pocking; its
stats in the result's 'marks'). rut_puddles(W, pts, occ): urban_puddle_model01a props in the road ruts' deepest dips (solid 0, faded,
no shadows) with rain_puddle_ripples_small inside the rain tiles (MV_LITTER_PUDDLE=0 off, MV_LITTER_RIPPLES cap 4).
AI-generated (Claude) for skink52, 21 Dec 2026. Unit tested offline against the gen-5 map's terrain, stone and world meshes; not compiled,
not seen in game.
"""
import math, os, time
import numpy as np
import layout as L
import mv_placecheck as PCK
import vmesh

NATURE = 'materials/shared_base/overlay/overlay_ground_nature_debris_01.vmat'
DIRT = 'materials/shared_base/overlay/overlay_ground_dirt_debris_01.vmat'
# colour texture sizes (vtexread, 21 Dec 2026): uvs are written in repeats, these only feed Hammer's face parameters
vmesh.TEX_SIZE[NATURE] = (1024, 1024); vmesh.TEX_SIZE[DIRT] = (2048, 2048)
# a patch is an n x n grid of quads, n = size / 30 u (4-8: quads 24-30 u, about the terrain mesh's 32-u cells, so the patch can follow
# it). The cells of each texture's n x n grid (row = v from the top of the image, col = u) whose opaque fraction (alpha > 0.5) is under
# 1.5 % are left out of the mesh (measured from the pak01 textures, 21 Dec 2026)
EMPTY = {NATURE: {4: {(0, 0), (3, 3)}, 5: {(0, 0), (2, 4), (4, 0), (4, 3), (4, 4)},
                  6: {(0, 0), (0, 1), (1, 0), (3, 5), (5, 0), (5, 4), (5, 5)},
                  7: {(0, 0), (0, 1), (0, 4), (0, 5), (0, 6), (1, 0), (2, 6), (3, 6), (4, 6), (5, 0), (5, 5), (6, 0), (6, 1), (6, 5), (6, 6)},
                  8: {(0, 0), (0, 1), (0, 4), (0, 5), (0, 6), (0, 7), (1, 0), (1, 1), (2, 7), (3, 7), (4, 7), (5, 7), (6, 0), (6, 5), (6, 7),
                      (7, 0), (7, 1), (7, 4), (7, 5), (7, 6), (7, 7)}},
         DIRT: {4: {(0, 0), (0, 3), (3, 3)}, 5: {(0, 0), (0, 4), (4, 4)}, 6: {(0, 0), (0, 1), (0, 4), (0, 5), (5, 0), (5, 5)},
                7: {(0, 0), (0, 1), (0, 2), (0, 5), (0, 6), (1, 0), (1, 6), (5, 0), (5, 6), (6, 0), (6, 5), (6, 6)},
                8: {(0, 0), (0, 1), (0, 2), (0, 3), (0, 5), (0, 6), (0, 7), (1, 0), (1, 7), (2, 0), (5, 0), (6, 0), (6, 6), (6, 7), (7, 0),
                    (7, 5), (7, 6), (7, 7)}}}
QUAD = 30.0
EMPTY[NATURE][3] = set(); EMPTY[DIRT][3] = set()        # (round 5) 3 x 3 patches: no cell is empty in either texture
# (round 5) opaque fraction (alpha > 0.5) of every texture cell, in 16ths (hex digit), row = v from the top, col = u; measured from the
# pak01 alpha (512 px) on 22 Dec 2026. Picks the outer quads a patch may drop (_drop)
FRAC = {NATURE: {3: ('021', '261', '120'), 4: ('0111', '1451', '2530', '0100'), 5: ('01011', '01651', '15630', '15410', '01200'),
                 6: ('000000', '012551', '137730', '147410', '043200', '001100'),
                 7: ('0000000', '0022351', '014a640', '1445410', '1466110', '0323000', '0011000'),
                 8: ('00000000', '00302351', '00167250', '03477410', '03575010', '15545020', '02132000', '00110000')},
        DIRT: {3: ('151', '7c3', '261'), 4: ('0320', '3d82', '5bc2', '1440'), 5: ('00200', '1ab60', '4ec71', '1aaa0', '03420'),
               6: ('000200', '05b640', '1dda41', '2dcd80', '079a60', '013300'),
               7: ('0001000', '0199320', '09cd941', '0deca40', '0aadc70', '0688a10', '0022100'),
               8: ('00001000', '00576100', '05ada830', '0aedb531', '0edcda30', '05abcb50', '05788600', '00110000')}}

ON = os.environ.get('MV_LITTER', '1') != '0'
SHAPE = os.environ.get('MV_LITTER_SHAPE', '1') != '0'          # (round 5 a) small overlapping groups, eroded outlines
VALPHA = SHAPE and os.environ.get('MV_LITTER_VALPHA', '1') != '0'   # (round 5 a) noisy vertex alpha on the outer vertices
TINT_GROUND = os.environ.get('MV_LITTER_TINT', '1') != '0'      # (round 5 b) vertex tint toward the ground's colour
DOWNHILL = os.environ.get('MV_LITTER_DOWNHILL', '1') != '0'     # (round 5 c) tree groups on the trunk's downhill side
MUD_ON = os.environ.get('MV_LITTER_MUD', '1') != '0'            # (round 5, R8c) build_mud(W): mud fans at W.mud_spots


def _n(s):
    if SHAPE: return int(min(8, max(3, math.ceil(s / QUAD))))     # (round 5) 3 x 3 under 90 u
    return int(min(8, max(4, math.ceil(s / QUAD))))

TARGET = int(os.environ.get('MV_LITTER_N', '3600' if SHAPE else '1800'))
TRI_CAP = int(os.environ.get('MV_LITTER_TRIS', '80000'))
FADE = float(os.environ.get('MV_LITTER_FADE', '3200'))
LAYER2 = os.environ.get('MV_LITTER_LAYER2', '1') != '0'     # a second layer over the first (lifted to clear it)
OFF, CLR = 1.3, 1.0              # vertex offset over the terrain mesh / minimum clearance of every triangle (both along the normal)
FLOAT_MAX = 6.0                  # a patch whose triangles stand more than this over the terrain mesh anywhere is dropped
SLOPE_MAX = 35.0
ROAD_KEEP = 40.0                 # nothing within road half width + this
ROAD_BAND = 120.0                # path-edge patches: body within road half width + this
FLAG_KEEP = L.FLAG_R + 60.0
TREE_R = 350.0
TREE_NATURE = 0.85               # share of the nature (leaves) texture under trees, the rest dirt (review: 0.78 -> 0.85, the dirt reads as mulch)
TINT_NATURE, TINT_DIRT, TINT_RGB = (0.60, 0.78), (0.50, 0.66), (0.96, 0.94, 0.92)     # vertex tint (review: was 0.66-0.84 / 0.58-0.74, (1, .98, .93))
EXP = 6.0                        # raster expansion (u) of every patch quad and strip triangle (>= half an 8-u cell's diagonal)
TREE_KEYS = ('banyan', 'rubber_tree', 'dead_tree', 'rs_jungle_tree', 'palm_tree_0', 'palm_tree_hr', 'rs_coconut_palm', 'rs_jungle_palm',
             'generic_tree', 'palm_tree_small', 'rs_nypa')
BIG_TREE = ('banyan', 'rubber_tree', 'rs_jungle_tree')
BUILDING_KEYS = ('hooch', 'camp_hut', 'school', 'gp_tent', 'fdc_bunker', 'bunker_', 'guard_tower', 'checkpoint', 'french_bunker', 'khmer_tower',
                 'khmer_gate', 'c123_fuselage', 'conex', 'market_stall', 'latrine', 'shrine', 'psp_pad', 'helipad', 'sandbag', 'gun_pit')
KEEP_IGNORE = ('road', 'path', 'karst')     # placement keep-outs the rules here already cover
STATS = dict(patches=0, tree=0, edge=0, corner=0, nature=0, dirt=0, quads=0, tris=0, meshes=0, candidates=0, rejected={}, float_p50=0.0,
             float_p95=0.0, float_max=0.0, lift_max=0.0, clear_min=0.0)
# (round 5) colours (0-255 means): the litter textures' opaque pixels, and the terrain blend's layers as the material draws them
# (mv_mud_color x g_fTextureColorBrightness 0.93, mv_grass_color x 1.0; measured 22 Dec 2026)
LIT_RGB = {NATURE: np.array([127.8, 104.7, 74.8]), DIRT: np.array([116.7, 96.6, 68.7])}
MUD_RGB = np.array([96.2, 85.3, 72.2]) * 0.93
GRASS_RGB = np.array([84.9, 87.4, 64.1])
TINT_PULL = 0.55                 # share of the patch colour taken from the ground (the rest: the old neutral darkening)
TINT_DARK = 0.95                 # damp leaf matter about as light as the ground round it (0.82 read as bare ground in the GPU shots)
TINT_JIT = (0.92, 1.08)          # per patch
WET_DARK = 0.30                  # the terrain's wetness (paint .z) darkens it by up to this
# (round 5) groups: sizes and counts
TREE_SZ_BIG, TREE_SZ_SMALL, EDGE_SZ, CORNER_SZ = (80.0, 140.0), (60.0, 120.0), (70.0, 120.0), (80.0, 140.0)
VALPHA_RANGE = {NATURE: (0.60, 1.0), DIRT: (0.30, 1.0)}     # the leaf scatter is sparse: 0.3 ate most of its rim leaves
# (round 5, R8c) mud fans
MUD_R0, MUD_RLIM = 90.0, (50.0, 200.0)
MUD_DARK = 0.62                  # the mud ground's colour x this: wet, dark mud
MUD_INSIDE = 16.0                # a mud sample point may stand this far inside a building's own bounds (a door's sill), no further
FLAT_KEYS = ('urban_puddle', 'detail_debris', 'ground_leaves', 'roots_edge', 'tree_root_cluster', 'lily_pad')
_CTX = {}                        # the placed litter (patches, solved heights, blocked raster) for build_mud


def _rej(k, n=1): STATS['rejected'][k] = STATS['rejected'].get(k, 0) + int(n)


# ---------------------------------------------------------------- 8-u rasters on mv_placecheck's grid
GX0, GY0, CELL, GNX, GNY = PCK.GX0, PCK.GY0, PCK.CELL, PCK.GNX, PCK.GNY


def _cells(x, y):
    i = np.floor((np.asarray(x, float) - GX0) / CELL).astype(np.int64); j = np.floor((np.asarray(y, float) - GY0) / CELL).astype(np.int64)
    ok = (i >= 0) & (i < GNX) & (j >= 0) & (j < GNY)
    return i, j, ok


def _mark_tris(R, T2, exp=EXP):
    """mark in R every cell whose centre lies within ~exp of a triangle (T2 (n, 3, 2)): the triangle sampled every 2 u, cells dilated"""
    if not len(T2): return
    from scipy import ndimage
    tmp = np.zeros_like(R)
    for t in T2:
        a, b, c = t
        l = max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b))
        k = max(2, int(l / 2.0) + 1)
        s = np.linspace(0, 1, k)
        u, v = np.meshgrid(s, s); m = (u + v) <= 1.0
        P = a + np.outer(u[m], b - a) + np.outer(v[m], c - a)
        i, j, ok = _cells(P[:, 0], P[:, 1]); tmp[i[ok], j[ok]] = True
    it = int(math.ceil(exp / CELL)) + 0
    R |= ndimage.binary_dilation(tmp, iterations=max(1, it))


def _gz(x, y):
    """the terrain mesh's height (mv_overlay's W.T grid: cheap, exact) where the grid has it, else layout.height (~20 ms + per point)"""
    import mv_overlay as OV
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
    g = OV.grid_z(x, y, 'b') if OV._TER[0] is not None else np.full(x.shape, np.nan)
    m = ~np.isfinite(g)
    if m.any(): g[m] = L.height(x[m], y[m])
    return g


# ---------------------------------------------------------------- what is already placed
def prop_rows(W):
    """-> [(model, x, y, z, yaw, scale)] of every prop placed so far (vmaplib.new_children). Tests replace this function."""
    import vmaplib as VL
    out = []
    for e in VL.new_children:
        if getattr(e, 'type', None) != 'CMapEntity': continue
        ep = e.get('entity_properties')
        if ep is None or ep.get('classname') not in ('prop_static', 'prop_dynamic', 'prop_physics_override'): continue
        m = ep.get('model') or ''
        o = e.get('origin') or (0, 0, 0); a = e.get('angles') or (0, 0, 0); s = e.get('scales') or (1, 1, 1)
        out.append((m, float(o[0]), float(o[1]), float(o[2]), float(a[1]), float(s[0])))
    return out


def _bounds(W, model):
    try:
        lo, hi = W.B(model); return lo, hi
    except Exception:
        return None


def _footprints(W, rows):
    """building / pad footprints (centre, half extents + 24 u, angle) from the placed props, and W's placement keep-outs"""
    F = []
    for m, x, y, z, yaw, s in rows:
        if not any(k in m for k in BUILDING_KEYS): continue
        b = _bounds(W, m)
        if b is None: hx = hy = 150.0; cx, cy = 0.0, 0.0
        else:
            lo, hi = b; hx = (hi[0] - lo[0]) / 2 * abs(s); hy = (hi[1] - lo[1]) / 2 * abs(s); cx = (hi[0] + lo[0]) / 2 * s; cy = (hi[1] + lo[1]) / 2 * s
        a = math.radians(yaw); c_, s_ = math.cos(a), math.sin(a)
        F.append((x + c_ * cx - s_ * cy, y + s_ * cx + c_ * cy, hx + 24.0, hy + 24.0, a))
    PL = getattr(W, 'PL', None)
    nk = 0
    for g in getattr(PL, 'items', ()) or ():
        m = g.get('model', '') if isinstance(g, dict) else ''
        if not m.startswith('keepout/'): continue
        if any(k in m for k in KEEP_IGNORE): continue
        F.append((g['c'][0], g['c'][1], g['h'][0] + 8.0, g['h'][1] + 8.0, g.get('a', 0.0))); nk += 1
    for b in getattr(W, 'bld', ()) or ():
        F.append((b['c'][0], b['c'][1], b['h'][0] + 24.0, b['h'][1] + 24.0, b.get('a', 0.0)))
    for (x, y, r) in (getattr(W, 'sites', {}) or {}).get('interiors', ()):
        F.append((x, y, r + 24.0, r + 24.0, 0.0))
    STATS['keepouts'] = nk
    return F


def _in_foot(F, x, y):
    """points (x, y) inside any footprint of F -> bool array"""
    x = np.asarray(x, float); y = np.asarray(y, float); hit = np.zeros(x.shape, bool)
    if not F: return hit
    A = np.array(F, float); by = np.argsort(x, kind='stable'); xs = x[by]        # sorted along x: each footprint looks at its own strip
    for cx, cy, hx, hy, a in A:
        r = math.hypot(hx, hy)
        m = by[np.searchsorted(xs, cx - r - 1e-6):np.searchsorted(xs, cx + r + 1e-6)]
        m = m[(np.abs(x[m] - cx) < r) & (np.abs(y[m] - cy) < r)]
        if not len(m): continue
        c_, s_ = math.cos(a), math.sin(a); dx = x[m] - cx; dy = y[m] - cy
        u = dx * c_ + dy * s_; v = -dx * s_ + dy * c_
        hit[m] |= (np.abs(u) <= hx) & (np.abs(v) <= hy)
    return hit


def _blocked_raster(W, C_ovl):
    """8-u cells no patch may touch: mv_overlay's ground strips (+ EXP), stone standing over the ground (+ 16 u), and the up-facing
    faces of every other world mesh lying near the ground (paths, decks, berms, slabs; + EXP)"""
    import mv_overlay as OV
    R = np.zeros((GNX, GNY), bool)
    # strips
    T2 = []
    if C_ovl is not None:
        for cell in C_ovl.cells.values():
            for V, F, UV, mat, T in cell:
                if mat not in (OV.GROUND_DIRT, OV.GROUND_LEAVES): continue
                V = np.asarray(V, float)
                for f in F:
                    for k in range(1, len(f) - 1): T2.append(V[[f[0], f[k], f[k + 1]], :2])
    Rs = np.zeros_like(R); _mark_tris(Rs, np.array(T2) if T2 else np.zeros((0, 3, 2))); STATS['strip_cells'] = int(Rs.sum()); R |= Rs
    # stone over the ground
    st = getattr(W, 'stone', None)
    if st is not None:
        from scipy import ndimage
        I, J = np.nonzero(st.zt > -1e8)
        if len(I):
            X = GX0 + (I + 0.5) * CELL; Y = GY0 + (J + 0.5) * CELL; G = _gz(X, Y)
            m = st.zt[I, J] > G + 1.5
            S_ = np.zeros_like(R); S_[I[m], J[m]] = True
            R |= ndimage.binary_dilation(S_, iterations=2)
    # other world meshes near the ground (up-facing)
    sol = getattr(W, 'view_solids', None) or []
    if sol:
        T = np.concatenate([np.asarray(s, float).reshape(-1, 3, 3) for s in sol])
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); a = np.linalg.norm(n, axis=1)
        k = (a > 1e-6); T, n, a = T[k], n[k], a[k]
        up = n[:, 2] / a > 0.5
        T = T[up]
        if len(T):
            c = T.mean(1); g = _gz(c[:, 0], c[:, 1])
            near = (T[:, :, 2].min(1) < g + 60.0) & (T[:, :, 2].max(1) > g - 12.0)
            T = T[near]
            Rw = np.zeros_like(R); _mark_tris(Rw, T[:, :, :2]); STATS['world_cells'] = int(Rw.sum()); R |= Rw
    return R


# ---------------------------------------------------------------- candidates
def _trees(rows):
    out = []
    for m, x, y, z, yaw, s in rows:
        if any(k in m for k in TREE_KEYS) and '_roots' not in m and 'vines' not in m:
            out.append((x, y, s, any(k in m for k in BIG_TREE)))
    return out


def _corners(W):
    """inside corners of walls 40 u or more tall: (x, y, bisector (2,)) on the ground side"""
    import mv_overlay as OV
    st = getattr(W, 'stone', None)
    if st is None: return []
    # mv_overlay.outline also wants the stone to reach the ground (a horizontal face near it): wall bodies whose foot is under the
    # terrain have none, so the temple's and the courts' walls are missing there. Here: every cell whose stone stands 40 u or more over
    # the ground (a lintel or deck over open ground counts too; patches never go under stone: the blocked raster)
    from scipy import ndimage
    zt = st.zt; I, J = np.nonzero(zt > -1e8)
    if not len(I): return []
    G = _gz(GX0 + (I + 0.5) * CELL, GY0 + (J + 0.5) * CELL)
    wall = (zt[I, J] - G) > 40.0
    if not wall.any(): return []
    M = np.zeros(zt.shape, np.float32); M[I[wall], J[wall]] = 1.0
    i0, i1 = max(I[wall].min() - 4, 0), min(I[wall].max() + 5, zt.shape[0]); j0, j1 = max(J[wall].min() - 4, 0), min(J[wall].max() + 5, zt.shape[1])
    f = ndimage.gaussian_filter(M[i0:i1, j0:j1], 1.5)
    lines = []
    for pts, closed in OV._chain(OV._march(f, 0.5)):
        P = np.array([[GX0 + (i0 + a + 0.5) * CELL, GY0 + (j0 + b + 0.5) * CELL] for a, b in pts])
        if len(P) >= 2: lines.append((P, closed))
    fld = (f, i0, j0)
    f, i0, j0 = fld

    def field(p):
        a = (p[:, 0] - GX0) / CELL - 0.5 - i0; b = (p[:, 1] - GY0) / CELL - 0.5 - j0
        return ndimage.map_coordinates(f, [a, b], order=1, mode='constant', cval=0.0)
    out = []
    for P, closed in lines:
        # the outline is smoothed (a 90-degree corner comes out as two 45-degree turns a few cells apart): resample every 10 u and
        # measure the turn between the two 60-u arms on either side of each point; corners are the local maxima of 55-125 degrees
        Q = np.vstack([P, P[:1]]) if closed else P
        sl_ = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]); tot = float(sl_[-1])
        S_ = np.arange(0.0, tot, 10.0)                                   # uniform 10-u steps (mv_overlay._resample keeps every vertex)
        R = np.stack([np.interp(S_, sl_, Q[:, 0]), np.interp(S_, sl_, Q[:, 1])], 1)
        n = len(R)
        if n < 18 or tot < 160.0: continue
        A0 = 8; A1 = 2
        idx = np.arange(n)
        if closed:
            pb0, pb1, pa0, pa1 = R[(idx - A0) % n], R[(idx - A1) % n], R[(idx + A1) % n], R[(idx + A0) % n]
        else:
            k_ = np.clip(idx, A0, n - 1 - A0); pb0, pb1, pa0, pa1 = R[k_ - A0], R[k_ - A1], R[k_ + A1], R[k_ + A0]
        db = pb1 - pb0; da = pa1 - pa0
        lb = np.linalg.norm(db, axis=1); la = np.linalg.norm(da, axis=1)
        good = (lb > 0.85 * (A0 - A1) * 10.0) & (la > 0.85 * (A0 - A1) * 10.0)          # straight arms
        db = db / np.maximum(lb, 1e-9)[:, None]; da = da / np.maximum(la, 1e-9)[:, None]
        turn = np.degrees(np.arccos(np.clip((db * da).sum(1), -1.0, 1.0)))
        if not closed: good &= (idx >= A0) & (idx <= n - 1 - A0)
        cand = np.nonzero(good & (turn >= 55.0) & (turn <= 125.0))[0]
        taken = []
        for k in cand[np.argsort(-turn[cand])]:
            if any(min(abs(k - j), n - abs(k - j)) < 15 for j in taken): continue
            taken.append(k)
            bis = da[k] - db[k]; bl = np.linalg.norm(bis)
            if bl < 1e-6: continue
            bis = bis / bl                                        # into the side the corner opens to
            b = R[k]
            fo = field(np.array([b + bis * 30.0, b - bis * 30.0]))
            if fo[0] < fo[1]: out.append((float(b[0]), float(b[1]), bis))      # the open side is low: an inside corner seen from the ground
    return out


WANT = {}


def _downhill(X, Y):
    """the downhill direction (radians) at each point and the slope (dz/du), from the height function (central differences, 24 u)"""
    X = np.asarray(X, float); Y = np.asarray(Y, float); e = 24.0
    H = L.height(np.concatenate([X + e, X - e, X, X]), np.concatenate([Y, Y, Y + e, Y - e])).reshape(4, -1)
    gx = (H[0] - H[1]) / (2 * e); gy = (H[2] - H[3]) / (2 * e)
    return np.arctan2(-gy, -gx), np.hypot(gx, gy)


def _candidates_r5(W, rows, rng, rng2):
    """(round 5 a / c) the same three sources as _candidates, as groups of 2-4 smaller patches that overlap; tree groups on the
    trunk's downhill side (DOWNHILL). Orient carries the erosion variant: o = orientation (0-7) + 8 x variant (1-3)"""
    C = []; WANT.clear()

    def ori(): return int(rng.randint(8)) + 8 * int(rng2.randint(1, 4))
    # corners: 2-3 patches each, square to the two walls, out along the bisector; tries from close in to further out, the satellites
    # beside the first along the walls
    for ci, (x, y, bis) in enumerate(_corners(W)):
        g_ = 1000000 + ci; WANT[g_] = 2 + int(rng.uniform() < 0.5)
        base = math.degrees(math.atan2(bis[1], bis[0]))
        for r, gap in enumerate((16.0, 30.0, 50.0, 75.0, 105.0, 140.0)):
            for k in range(3):
                s = float(rng.uniform(*CORNER_SZ)); ang = math.radians(base + float(rng.uniform(-12.0, 12.0)) + (0.0 if k == 0 else (-38.0 if k == 1 else 38.0)))
                d = 0.7072 * s + gap
                C.append((x + math.cos(ang) * d, y + math.sin(ang) * d, s, base + 45.0 + float(rng.uniform(-6.0, 6.0)), NATURE if rng.uniform() < 0.7 else DIRT,
                          ori(), 'corner', g_, r))
    # path edges: as before (a patch every 60-110 u, 70 % chance, square to the road), smaller, and 80 % of them get a second patch
    # half a size along the road and a little further out (layer 1 where they overlap)
    for hw, pts in L.ROADS:
        P = np.asarray(pts, float)
        for a, b in zip(P[:-1], P[1:]):
            d = b - a; ln = float(np.linalg.norm(d))
            if ln < 1.0: continue
            t = d / ln; nrm = np.array([-t[1], t[0]]); head = math.degrees(math.atan2(t[1], t[0]))
            s0 = float(rng.uniform(0, 60.0))
            while s0 < ln:
                for side in (-1.0, 1.0):
                    if rng.uniform() > 0.7: continue
                    sz = float(rng.uniform(*EDGE_SZ)); jit = float(rng.uniform(-8.0, 8.0))
                    half = 0.5 * sz * (math.cos(math.radians(jit)) + abs(math.sin(math.radians(jit))))
                    off = hw + ROAD_KEEP + 3.0 + half + float(rng.uniform(0.0, 14.0))
                    p = a + t * s0 + nrm * side * off
                    m = DIRT if rng.uniform() < 0.6 else NATURE
                    C.append((float(p[0]), float(p[1]), sz, head + jit, m, ori(), 'edge', -1, 0))
                    if rng2.uniform() < 0.8:
                        s2 = sz * float(rng2.uniform(0.7, 0.95)); h2 = 0.5 * s2 * (math.cos(math.radians(jit)) + abs(math.sin(math.radians(jit))))
                        q = a + t * (s0 + float(rng2.choice([-1.0, 1.0])) * 0.5 * sz) + nrm * side * (hw + ROAD_KEEP + 3.0 + h2 + float(rng2.uniform(6.0, 24.0)))
                        C.append((float(q[0]), float(q[1]), s2, head + jit + float(rng2.uniform(-10.0, 10.0)), m if rng2.uniform() < 0.7 else (NATURE if m == DIRT else DIRT),
                                  ori(), 'edge', -1, 1))
                s0 += float(rng.uniform(60.0, 110.0))
    # trees: big banyans / rubber trees 3-4 groups, small trees and palms 2-3; a group is 2-4 patches round one centre 40-300 u from the
    # trunk (70 % of centres downhill +-35 deg: DOWNHILL); the first patch at the centre, the others 0.3-0.6 of a size off it. Tries are
    # numbered so every tree's groups get their first patch before any second (round-robin over the trees, as before); after 2 rounds of
    # misses a group moves to a new centre
    T = _trees(rows)
    STATS['trees_seen'] = len(T)
    if not T: return C
    TX = np.array([t[0] for t in T]); TY = np.array([t[1] for t in T]); DH, SL = _downhill(TX, TY)
    order = rng.permutation(len(T))

    def centre(k):
        x, y = TX[k], TY[k]; d = float(rng.uniform(40.0, 300.0))
        if DOWNHILL and SL[k] > 0.03 and rng2.uniform() < 0.7: a = float(DH[k]) + float(rng2.uniform(-0.61, 0.61)); STATS['downhill'] = STATS.get('downhill', 0) + 1
        else: a = float(rng.uniform(0, 2 * math.pi))
        return x + math.cos(a) * d, y + math.sin(a) * d
    for k in order:
        x, y, s, big = T[k]
        ng = int(rng2.randint(3, 5)) if big else int(rng2.randint(2, 4))
        szr = TREE_SZ_BIG if big else TREE_SZ_SMALL
        groups = [dict(c=centre(k), n=int(rng2.randint(2, 5)), s=float(rng.uniform(*szr)), m=NATURE if rng.uniform() < TREE_NATURE else DIRT) for _ in range(ng)]
        want = sum(g['n'] for g in groups); WANT[int(k)] = want
        for r in range(3 * want):
            gi = r % ng; g = groups[gi]; j = r // ng
            if j == 2 * max(g['n'], 1): g['c'] = centre(k)                      # second chance: a new centre
            cx, cy = g['c']
            if j % (2 * max(g['n'], 1)) == 0: px, py = cx, cy
            else:
                a = float(rng.uniform(0, 2 * math.pi)); rr = float(rng.uniform(0.3, 0.6)) * g['s']; px, py = cx + math.cos(a) * rr, cy + math.sin(a) * rr
            sz = float(np.clip(g['s'] * float(rng.uniform(0.7, 1.05)), szr[0], szr[1]))
            m = g['m'] if rng2.uniform() < 0.8 else (NATURE if rng.uniform() < TREE_NATURE else DIRT)
            C.append((px, py, sz, float(rng.uniform(0, 360)), m, ori(), 'tree', int(k), r))
    return C


def _candidates(W, rows, rng, rng2=None):
    """-> list of (x, y, size, yaw, mat, orient, source, tree index or -1, try); orient 0-7: the texture turned k x 90 degrees (and mirrored
    from 4) on the grid. rng2 (round 5): DOWNHILL's own draws (None: the pre-round-5 candidates)"""
    C = []; WANT.clear()
    # corners: 1-2 patches each, square to the two walls (yaw = bisector + 45), out along the bisector; tries from close in to further
    # out (the first that clears the strips and the stone wins)
    for ci, (x, y, bis) in enumerate(_corners(W)):
        g_ = 1000000 + ci; WANT[g_] = 1 + int(rng.uniform() < 0.5)
        base = math.degrees(math.atan2(bis[1], bis[0]))
        for r, gap in enumerate((20.0, 40.0, 65.0, 95.0, 130.0, 170.0)):
            for _ in range(2):
                s = float(rng.uniform(110.0, 190.0)); ang = math.radians(base + float(rng.uniform(-12.0, 12.0)))
                d = 0.7072 * s + gap
                C.append((x + math.cos(ang) * d, y + math.sin(ang) * d, s, base + 45.0 + float(rng.uniform(-6.0, 6.0)), NATURE if rng.uniform() < 0.7 else DIRT,
                          int(rng.randint(8)), 'corner', g_, r))
    # path edges: both sides, a patch every 60-110 u (70 % chance). The square runs along the road (+-8 degrees; the texture turned on
    # the grid instead), so its inner edge sits at road half width + 40 and the blob's body (r90 of its opaque pixels: 0.37-0.41 of the
    # size) starts ~10 u further out
    for hw, pts in L.ROADS:
        P = np.asarray(pts, float)
        for a, b in zip(P[:-1], P[1:]):
            d = b - a; ln = float(np.linalg.norm(d))
            if ln < 1.0: continue
            t = d / ln; nrm = np.array([-t[1], t[0]]); head = math.degrees(math.atan2(t[1], t[0]))
            s0 = float(rng.uniform(0, 60.0))
            while s0 < ln:
                for side in (-1.0, 1.0):
                    if rng.uniform() > 0.7: continue
                    sz = float(rng.uniform(96.0, 140.0)); jit = float(rng.uniform(-8.0, 8.0))
                    half = 0.5 * sz * (math.cos(math.radians(jit)) + abs(math.sin(math.radians(jit))))
                    off = hw + ROAD_KEEP + 3.0 + half + float(rng.uniform(0.0, 14.0))
                    p = a + t * s0 + nrm * side * off
                    C.append((float(p[0]), float(p[1]), sz, head + jit, DIRT if rng.uniform() < 0.6 else NATURE, int(rng.randint(8)), 'edge', -1, 0))
                s0 += float(rng.uniform(60.0, 110.0))
    # trees: 3-6 patches each under the crown (big banyans / rubber trees 4-6, small trees and palms 3-4), centre 40-320 u from the
    # trunk; four tries per wanted patch, taken round-robin over the trees (every tree its first patch before any its third)
    T = _trees(rows)
    order = rng.permutation(len(T))
    if DOWNHILL and rng2 is not None and T:      # (round 5 c) without SHAPE: 70 % of the tries on the downhill side
        DH, SL = _downhill(np.array([t[0] for t in T]), np.array([t[1] for t in T]))
    for k in order:
        x, y, s, big = T[k]
        want = int(rng.randint(4, 7)) if big else int(rng.randint(3, 5))
        WANT[int(k)] = want
        for r in range(4 * want):
            d = float(rng.uniform(40.0, 320.0)); a = float(rng.uniform(0, 2 * math.pi))
            if DOWNHILL and rng2 is not None and SL[k] > 0.03 and rng2.uniform() < 0.7:
                a = float(DH[k]) + float(rng2.uniform(-0.61, 0.61)); STATS['downhill'] = STATS.get('downhill', 0) + 1
            sz = float(rng.uniform(120.0, 220.0) if big else rng.uniform(96.0, 180.0))
            C.append((x + math.cos(a) * d, y + math.sin(a) * d, sz, float(rng.uniform(0, 360)), NATURE if rng.uniform() < TREE_NATURE else DIRT,
                      int(rng.randint(8)), 'tree', int(k), r))
    STATS['trees_seen'] = len(T)
    return C


def _patch_xy(x, y, s, yaw):
    """(n + 1) x (n + 1) grid points (n + 1, n + 1, 2): [a, b] = column a along the patch's x, row b along its y"""
    a = math.radians(yaw); c_, s_ = math.cos(a), math.sin(a); N = _n(s)
    g = (np.arange(N + 1) / N - 0.5) * s
    U, V = np.meshgrid(g, g, indexing='ij')
    return np.stack([x + U * c_ - V * s_, y + U * s_ + V * c_], 2)


def _tex(a, b, o, N):
    """grid vertex (a, b) (0..N) -> texture (u, v) for orientation o (0-3: turned o x 90 degrees, 4-7: mirrored first)"""
    u, v = a / N, b / N
    o = o % 8                    # (round 5) o // 8 is the erosion variant (_drop), not an orientation
    if o >= 4: u = 1.0 - u
    for _ in range(o % 4): u, v = v, 1.0 - u
    return u, v


_DC = {}


def _drop(mat, N, e):
    """(round 5 a) the texture cells (row, col) erosion variant e (1-3; 0 none) leaves out besides the empty ones: outer cells of the
    kept set (a 4-neighbour empty or off the grid) whose opaque fraction is 4/16 or less, 60 % of them, never more than 40 % of the cells"""
    if e <= 0: return set()
    if (mat, N, e) in _DC: return _DC[(mat, N, e)]
    fr = FRAC[mat][N]; keep = {(r, c) for r in range(N) for c in range(N) if (r, c) not in EMPTY[mat][N]}
    outer = [(r, c) for (r, c) in sorted(keep) if int(fr[r][c], 16) <= 4 and
             any((r + dr, c + dc) not in keep for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
    rs = np.random.RandomState(7000 + 97 * e + 13 * N + (0 if mat == NATURE else 500))
    out = [p for p in outer if rs.uniform() < 0.6]
    cap = len(keep) - int(math.ceil(0.6 * len(keep)))
    if len(out) > cap: out = [out[i] for i in sorted(rs.permutation(len(out))[:max(cap, 0)])]
    _DC[(mat, N, e)] = set(out)
    return _DC[(mat, N, e)]


_QC = {}


def _quads(mat, o, N):
    """kept grid quads (a, b) of an N x N patch: those whose texture cell (row = v from the top of the image, col = u) is not empty
    (round 5: nor left out by the patch's erosion variant o // 8)"""
    if (mat, o, N) in _QC: return _QC[(mat, o, N)]
    out = []; dr = _drop(mat, N, o // 8)
    for a in range(N):
        for b in range(N):
            u, v = _tex(a + 0.5, b + 0.5, o, N)
            cell = (int(v * N), int(u * N))
            if cell not in EMPTY[mat][N] and cell not in dr: out.append((a, b))
    _QC[(mat, o, N)] = out
    return out


def _patch_cells(x, y, s, yaw, mat, o):
    """raster cells whose centre lies within EXP of a kept quad (in the patch frame) -> (i, j) arrays"""
    r = s * 0.7072 + EXP
    i0, j0, _ = _cells(x - r, y - r); i1, j1, _ = _cells(x + r, y + r)
    I, J = np.meshgrid(np.arange(max(i0, 0), min(i1, GNX - 1) + 1), np.arange(max(j0, 0), min(j1, GNY - 1) + 1), indexing='ij')
    I = I.ravel(); J = J.ravel()
    cx = GX0 + (I + 0.5) * CELL - x; cy = GY0 + (J + 0.5) * CELL - y
    a = math.radians(yaw); c_, s_ = math.cos(a), math.sin(a)
    u = cx * c_ + cy * s_ + s / 2; v = -cx * s_ + cy * c_ + s / 2
    N = _n(s); q = s / N; hit = np.zeros(len(I), bool)
    for qi, qj in _quads(mat, o, N):
        hit |= (u >= qi * q - EXP) & (u <= (qi + 1) * q + EXP) & (v >= qj * q - EXP) & (v <= (qj + 1) * q + EXP)
    return I[hit], J[hit]


_SPC = {}


def _sample_pts(x, y, s, yaw, mat, o):
    """the points a patch is tested at: every kept quad's corners, edge midpoints and centre (a half-step grid, kept cells only)"""
    N = _n(s)
    if (mat, o, N) not in _SPC:
        H = 2 * N; keep = np.zeros((H + 1, H + 1), bool)
        for i, j in _quads(mat, o, N): keep[2 * i:2 * i + 3, 2 * j:2 * j + 3] = True
        A, B = np.nonzero(keep); _SPC[(mat, o, N)] = (A / H - 0.5, B / H - 0.5)
    U, V = _SPC[(mat, o, N)]
    a = math.radians(yaw); c_, s_ = math.cos(a), math.sin(a)
    return np.stack([x + (U * c_ - V * s_) * s, y + (U * s_ + V * c_) * s], 1)


# ---------------------------------------------------------------- heights
_BARY = None


def _bary(k=6):
    global _BARY
    if _BARY is None:
        B = [(a / k, b / k, 1 - a / k - b / k) for a in range(k + 1) for b in range(k + 1 - a)]
        _BARY = np.array(B, float)
    return _BARY


def _z0(V):
    """every vertex OFF over the terrain mesh along its normal -> (z, terrain z)"""
    import mv_overlay as OV
    x, y = V[:, 0], V[:, 1]
    Z0 = OV.mesh_hi(x, y)
    e = 4.0
    gx = (OV.mesh_hi(x + e, y) - OV.mesh_hi(x - e, y)) / (2 * e); gy = (OV.mesh_hi(x, y + e) - OV.mesh_hi(x, y - e)) / (2 * e)
    nz = np.clip(1.0 / np.sqrt(1.0 + gx ** 2 + gy ** 2), 0.5, 1.0)
    return Z0 + OFF / nz, Z0


def _tz(V, tris):
    """the terrain mesh's z at each triangle's barycentric samples (m, k)"""
    import mv_overlay as OV
    B = _bary()
    PX = (B[None, :, :, None] * V[tris][:, None, :, :2]).sum(2)              # (m, k, 2)
    return OV.mesh_hi(PX[:, :, 0].ravel(), PX[:, :, 1].ravel()).reshape(PX.shape[:2])


def _heights(V, Z, tris, TZ):
    """lift every triangle (m, 3) until it clears the terrain mesh (TZ at its samples) by CLR along its normal everywhere
    -> (z, clearance min per tri, float max per tri)"""
    B = _bary()
    for it in range(60):
        Pz = (B[None] * Z[tris][:, None, :]).sum(2)                         # (m, k)
        P3 = np.concatenate([V[tris][:, :, :2], Z[tris][:, :, None]], 2)
        n = np.cross(P3[:, 1] - P3[:, 0], P3[:, 2] - P3[:, 0]); tnz = np.abs(n[:, 2]) / np.maximum(np.linalg.norm(n, axis=1), 1e-9)
        need = (TZ + CLR / np.maximum(tnz, 0.5)[:, None] - Pz).max(1)
        if need.max() <= 0.01: break
        up = np.maximum(need, 0.0) + np.where(need > 0.01, 0.02, 0.0)
        lift = np.zeros(len(V))
        for c in range(3): np.maximum.at(lift, tris[:, c], up)
        Z = Z + lift
    Pz = (B[None] * Z[tris][:, None, :]).sum(2)
    STATS['height_iters'] = it + 1
    return Z, (Pz - TZ).min(1), (Pz - TZ).max(1)


def _surface_z(P_, Z, pts):
    """z of layer-0 patch P_'s own surface (its grid, kept quads, chosen diagonals, solved heights Z) at points (n, 2); -inf off it"""
    x, y, s, yaw = P_['x'], P_['y'], P_['s'], P_['yaw']
    a = math.radians(yaw); c_, s_ = math.cos(a), math.sin(a)
    dx = pts[:, 0] - x; dy = pts[:, 1] - y
    u = (dx * c_ + dy * s_) / s + 0.5; v = (-dx * s_ + dy * c_) / s + 0.5
    out = np.full(len(pts), -np.inf); N = _n(s)
    ia = np.floor(u * N).astype(int); ib = np.floor(v * N).astype(int)
    fu = u * N - ia; fv = v * N - ib
    idx = P_['idx']
    for qa, qb in _quads(P_['m'], P_['o'], N):
        m = (ia == qa) & (ib == qb)
        if not m.any(): continue
        z00, z10, z11, z01 = (Z[idx[k]] for k in ((qa, qb), (qa + 1, qb), (qa + 1, qb + 1), (qa, qb + 1)))
        u_, v_ = fu[m], fv[m]
        if P_['diagB'][idx[(qa, qb)]]:       # triangles (00, 10, 01) and (10, 11, 01)
            out[m] = np.where(u_ + v_ <= 1, z00 + u_ * (z10 - z00) + v_ * (z01 - z00), z11 + (1 - u_) * (z01 - z11) + (1 - v_) * (z10 - z11))
        else:                                # triangles (00, 10, 11) and (00, 11, 01)
            out[m] = np.where(u_ >= v_, z00 + u_ * (z10 - z00) + v_ * (z11 - z10), z00 + v_ * (z01 - z00) + u_ * (z11 - z01))
    return out


# ---------------------------------------------------------------- round 5: colour and rim
def _ground_rgb(x, y, z, mud_only=False):
    """(round 5 b) the terrain's colour (0-255) at points: mv_terrain.paint's grass weight (.x) mixes the mud and grass layer means, times
    its vertex tint, darkened by its wetness (.z); MUD_RGB where paint fails (STATS['tint_fallback']). mud_only: the mud layer's colour
    (the MUD fans: trodden ground is mud whatever the paint says)"""
    x = np.asarray(x, float); y = np.asarray(y, float); z = np.asarray(z, float)
    try:
        import mv_terrain as TER
        # (round 6B) the paint the terrain itself got there: its cell per point (cell_at: the coarsest tile_res of the tiles meeting there),
        # not a flat 32 u (tiles of res 16 / 64 slope-sampled differently). MV_LITTER_CELL_AT=0: the flat 32
        cl = 32.0
        if os.environ.get('MV_LITTER_CELL_AT', '1') != '0' and hasattr(TER, 'cell_at'): cl = TER.cell_at(x, y)
        pa, ti = TER.paint(x, y, z, cell=cl)
        w = np.clip(pa[..., 0], 0.0, 1.0) * (0.0 if mud_only else 1.0); wet = np.clip(pa[..., 2], 0.0, 1.0); t = ti[..., 0]
        G = MUD_RGB[None] * (1.0 - w)[:, None] + GRASS_RGB[None] * w[:, None]
        if not mud_only: STATS['tint_grass_mean'] = round(float(w.mean()), 3)
        return G * (t * (1.0 - WET_DARK * wet))[:, None]
    except Exception as e:
        STATS['tint_fallback'] = repr(e)[:120]
        return np.tile(MUD_RGB, (len(x), 1))


def _mix_tint(base, G, mat, jit, pull, dark):
    """vertex tint (n, 3): pull of the way from the old neutral tint (base) to the one that makes the texture's mean colour dark x the
    ground's colour G (n, 3); x jit; 0.2-1.0"""
    tgt = G * dark / LIT_RGB[mat][None]
    return np.clip(((1.0 - pull) * base + pull * tgt) * jit, 0.2, 1.0)


def _wnoise(x, y):
    """smooth world-space noise in about [-1, 1] (~25-70 u features)"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    return (0.45 * np.sin(0.043 * x + 1.3) * np.cos(0.037 * y + 0.4) + 0.3 * np.sin(0.091 * (x + y) + 2.1)
            + 0.25 * np.sin(0.17 * x - 0.13 * y + 0.7)) / 0.8


def _rim_alpha(Vp, ab, quads, mat):
    """(round 5 a) vertex alpha: 1 inside, VALPHA_RANGE by world noise on the vertices at the kept set's edge (a grid quad round
    them is left out or off the grid)"""
    K = set(quads); a = np.ones(len(Vp))
    rim = np.array([any((p, q) not in K for p in (i - 1, i) for q in (j - 1, j)) for i, j in ab], bool)
    if rim.any():
        lo, hi = VALPHA_RANGE[mat]
        a[rim] = np.clip(lo + (hi - lo) * (0.5 + 0.5 * _wnoise(Vp[rim, 0], Vp[rim, 1])), lo, hi)
    return a


# ---------------------------------------------------------------- build
def build(W, C_ovl=None, write=True):
    """LITTER: -> STATS. C_ovl: mv_overlay's Collector (its ground strips are kept clear). write=False keeps the Collector in
    STATS['_collector'] (tests)"""
    STATS['rejected'] = {}; STATS.pop('_pending', None); STATS.pop('_collector', None)
    for k in ('patches', 'tree', 'edge', 'corner', 'nature', 'dirt', 'quads', 'tris', 'meshes', 'in_band'): STATS[k] = 0
    for k in [k for k in STATS if k.startswith('cand_')]: del STATS[k]
    W.litter_patches = []
    STATS.pop('downhill', None); STATS.pop('tint_fallback', None); _CTX.clear(); _CTX['C_ovl'] = C_ovl
    if not ON: return STATS
    import mv_overlay as OV
    t0 = time.time(); rng = np.random.RandomState(8804)
    rng2 = np.random.RandomState(8805)       # (round 5) every new draw, so the switches-off output keeps the old sequence
    rows = prop_rows(W)
    FP = _footprints(W, rows)
    BL = _blocked_raster(W, C_ovl); tb = time.time() - t0
    cand = _candidates_r5(W, rows, rng, rng2) if SHAPE else _candidates(W, rows, rng, rng2 if DOWNHILL else None)
    STATS['r5'] = dict(shape=SHAPE, valpha=VALPHA, tint=TINT_GROUND, downhill=DOWNHILL)
    STATS['candidates'] = len(cand)
    for c in cand: STATS['cand_' + c[6]] = STATS.get('cand_' + c[6], 0) + 1
    # cheap rules on every candidate's sample points, all at once (layout.height is ~20 ms a call whatever its size)
    SP = [_sample_pts(c[0], c[1], c[2], c[3], c[4], c[5]) for c in cand]
    nn = [len(p) for p in SP]; AP = np.concatenate(SP); X, Y = AP[:, 0], AP[:, 1]
    G = _gz(X, Y)
    ok = OV.dry(X, Y, G, moat_band=True)
    d, hw = L.road_dist(X, Y); r_ok = (d - hw) >= ROAD_KEEP
    f_ok = np.ones(len(X), bool)
    for _, _, (fx, fy) in L.FLAGS: f_ok &= np.hypot(X - fx, Y - fy) > FLAG_KEEP
    bs_ok = (np.hypot(X - L.CT_BASE[0], Y - L.CT_BASE[1]) > L.CT_PLATEAU_R + 60.0) & (np.hypot(X - L.T_BASE[0], Y - L.T_BASE[1]) > L.T_PLATEAU_R + 60.0)
    for px, py in getattr(L, 'TUNNEL_PORTALS', ()): bs_ok &= np.hypot(X - px, Y - py) > 260.0
    # inside the ring wall (120 u off its centre line: the wall and its footing are stone anyway); the FOOT line's freed band too (seen
    # from the foot line and the air), after every patch inside the foot area
    ft_ok = L.in_ring(X, Y, 120.0) if getattr(L, 'RING', None) is not None else L.in_play(X, Y)
    infoot = L.in_foot(X, Y, 16.0) if (hasattr(L, 'in_foot') and getattr(L, 'RING', None) is not None) else np.ones(len(X), bool)
    e = 6.0
    gx = (_gz(X + e, Y) - _gz(X - e, Y)) / (2 * e); gy = (_gz(X, Y + e) - _gz(X, Y - e)) / (2 * e)
    s_ok = np.degrees(np.arctan(np.hypot(gx, gy))) <= SLOPE_MAX
    i, j, inb = _cells(X, Y); bl = np.ones(len(X), bool); bl[inb] = BL[i[inb], j[inb]]
    fp = _in_foot(FP, X, Y)
    o = 0; pre = []
    for k, c in enumerate(cand):
        sl = slice(o, o + nn[k]); o += nn[k]
        why = None
        if not r_ok[sl].all(): why = 'road'
        elif not f_ok[sl].all(): why = 'flag'
        elif not bs_ok[sl].all(): why = 'base_portal'
        elif not ft_ok[sl].all(): why = 'ring'
        elif not ok[sl].all(): why = 'wet'
        elif not s_ok[sl].all(): why = 'slope'
        elif fp[sl].any(): why = 'footprint'
        elif bl[sl].any(): why = 'stone_strip_world'
        if why: _rej(why); _rej(c[6] + ':' + why); continue
        pre.append(c + (bool(infoot[sl].all()),))
    # layer 0, no overlap: greedy (inside the foot area first; corners, edges, trees; trees round-robin), each patch's cells (EXP-expanded)
    # against the strips / stone / world raster and the accepted patches'
    pre.sort(key=lambda c: (not c[9], ('corner', 'edge', 'tree').index(c[6]), c[8]))
    occ0 = np.full((GNX, GNY), -1, np.int32); occ1 = BL.copy()
    acc = []; ntri = 0; got = {}; rest = []
    for c in pre:
        x, y, s, yaw, m, o_, src, grp, _, inf = c
        if got.get(grp, 0) >= WANT.get(grp, 1 if grp >= 0 else 10 ** 6): continue
        if len(acc) >= TARGET: _rej('target'); continue
        I, J = _patch_cells(x, y, s, yaw, m, o_)
        if BL[I, J].any(): _rej('overlap_strip'); continue
        if (occ0[I, J] >= 0).any(): rest.append(c); continue
        nt = 2 * len(_quads(m, o_, _n(s)))
        if ntri + nt > TRI_CAP: _rej('tri_cap'); continue
        occ0[I, J] = len(acc)
        acc.append(dict(x=x, y=y, s=s, yaw=yaw, m=m, o=o_, src=src, layer=0, under=())); ntri += nt; got[grp] = got.get(grp, 0) + 1
        STATS['in_band'] += int(not inf)
    n0 = len(acc)
    # layer 1 (LAYER2: tree and corner patches only): a patch that overlaps layer-0 patches over at most 65 % of its cells, never another
    # layer-1 patch or the strips; it is lifted to clear the layer-0 patches under it by CLR as it clears the terrain (no coplanar faces)
    if LAYER2:
        if SHAPE: occ1id = np.full((GNX, GNY), -1, np.int32); occ2 = BL.copy()
        for c in rest:
            x, y, s, yaw, m, o_, src, grp, _, inf = c
            if src == 'edge' and not SHAPE: _rej('overlap'); continue          # (round 5) edge pairs overlap too
            if got.get(grp, 0) >= WANT.get(grp, 1): continue
            if len(acc) >= TARGET: _rej('target'); continue
            I, J = _patch_cells(x, y, s, yaw, m, o_)
            lay = 1
            # (round 5 review) a layer-1 patch never under an earlier layer-2 one either: layer 1 is solved first, without it, and the
            # layer-2 patch's under list would miss it (coplanar: 215 z-fighting pairs on gen 7a); such a candidate is tested as layer 2
            if occ1[I, J].any() or (SHAPE and occ2[I, J].any()) or (occ0[I, J] >= 0).mean() > 0.65:
                # (round 5, SHAPE) a third layer: over layer-0 and layer-1 patches (at most 65 % of its cells over them), never another
                # layer-2 patch or the strips; lifted over both
                if not SHAPE or occ2[I, J].any() or ((occ0[I, J] >= 0) | (occ1id[I, J] >= 0)).mean() > 0.65:
                    _rej('overlap'); _rej(src + ':overlap'); continue
                lay = 2
            nt = 2 * len(_quads(m, o_, _n(s)))
            if ntri + nt > TRI_CAP: _rej('tri_cap'); continue
            under = tuple(sorted(set(int(k) for k in occ0[I, J] if k >= 0)))
            if lay == 1:
                occ1[I, J] = True
                if SHAPE: occ1id[I, J] = len(acc)
            else:
                occ2[I, J] = True; under = tuple(sorted(set(under) | set(int(k) for k in occ1id[I, J] if k >= 0)))
            acc.append(dict(x=x, y=y, s=s, yaw=yaw, m=m, o=o_, src=src, layer=lay, under=under)); ntri += nt; got[grp] = got.get(grp, 0) + 1
            STATS['in_band'] += int(not inf)
    else:
        _rej('overlap', len(rest))
    STATS['layer0'] = n0; STATS['layer1'] = sum(P_['layer'] == 1 for P_ in acc)
    if SHAPE: STATS['layer2'] = sum(P_['layer'] == 2 for P_ in acc)
    if not acc:
        STATS['seconds'] = round(time.time() - t0, 1); return STATS
    # geometry: every patch's grid vertices (the kept quads' corners)
    Vs = []; GI = []; Qs = []; vo = 0
    for pi, P_ in enumerate(acc):
        Gp = _patch_xy(P_['x'], P_['y'], P_['s'], P_['yaw']); idx = {}; quads = []
        for qi, qj in _quads(P_['m'], P_['o'], _n(P_['s'])):
            q = []
            for (a_, b_) in ((qi, qj), (qi + 1, qj), (qi + 1, qj + 1), (qi, qj + 1)):
                if (a_, b_) not in idx: idx[(a_, b_)] = len(idx); Vs.append(Gp[a_, b_]); GI.append((a_, b_))
                q.append(vo + idx[(a_, b_)])
            quads.append(q)
        Qs.append(quads); P_['v0'] = vo; P_['nv'] = len(idx); P_['idx'] = {k: vo + v for k, v in idx.items()}; vo += len(idx)
    V = np.array(Vs, float)
    Z, Zt = _z0(V)
    # each quad becomes two triangles split on the diagonal that follows the terrain mesh better (written as triangles, so the
    # compiler cannot pick the other one); grid quads are counter-clockwise seen from above (a, b) -> (a+1, b) -> (a+1, b+1) -> (a, b+1)
    QA = np.array([q for qs in Qs for q in qs], np.int64)                 # (nq, 4)
    QP = np.repeat(np.arange(len(Qs)), [len(qs) for qs in Qs])
    sA = np.stack([QA[:, [0, 1, 2]], QA[:, [0, 2, 3]]], 1); sB = np.stack([QA[:, [0, 1, 3]], QA[:, [1, 2, 3]]], 1)
    B_ = _bary()

    def fit(sp):
        tr = sp.reshape(-1, 3); tz = _tz(V, tr); pz = (B_[None] * Z[tr][:, None, :]).sum(2)
        return np.abs(pz - tz - OFF).max(1).reshape(-1, 2).max(1), tz.reshape(len(sp), 2, -1)
    eA, tzA = fit(sA); eB, tzB = fit(sB)
    useB = eB < eA
    for pi, P_ in enumerate(acc): P_['diagB'] = {}
    for qk, (pi, q) in enumerate(zip(QP.tolist(), QA.tolist())): acc[pi]['diagB'][q[0]] = bool(useB[qk])     # keyed by the quad's (a, b) vertex
    TRq = np.where(useB[:, None, None], sB, sA); TZq = np.where(useB[:, None, None], tzB, tzA)
    TR = TRq.reshape(-1, 3); TZ = TZq.reshape(len(TR), -1); TQ = np.repeat(QP, 2)
    lay = np.array([P_['layer'] for P_ in acc])
    # layer 0 first
    m0 = lay[TQ] == 0
    Z0_, cmin0, fmax0 = _heights(V, Z, TR[m0], TZ[m0])
    Z = np.where(np.isin(np.arange(len(V)), np.unique(TR[m0])), Z0_, Z)
    cmin = np.zeros(len(TR)); fmax = np.zeros(len(TR)); cmin[m0] = cmin0; fmax[m0] = fmax0
    for L_ in (1, 2):
        mL = lay[TQ] == L_
        if not mL.any(): continue
        # layer 1: the ground under each sample is the higher of the terrain and the layer-0 patches it overlaps (their exact surface);
        # (round 5) layer 2 the same over the layer-0 and layer-1 patches it overlaps, after layer 1 is solved
        T1 = TR[mL]; Q1 = TQ[mL]
        PX = (B_[None, :, :, None] * V[T1][:, None, :, :2]).sum(2)          # (m, k, 2)
        ZA = np.full(PX.shape[:2], -np.inf)
        for pi in np.unique(Q1):
            sel = np.nonzero(Q1 == pi)[0]
            for a_ in acc[pi]['under']:
                ZA[sel] = np.maximum(ZA[sel], _surface_z(acc[a_], Z, PX[sel].reshape(-1, 2)).reshape(len(sel), -1))
        Z1_, cmin1, fmax1 = _heights(V, Z, T1, np.maximum(TZ[mL], ZA))
        Z = np.where(np.isin(np.arange(len(V)), np.unique(T1)), Z1_, Z)
        Pz = (B_[None] * Z[T1][:, None, :]).sum(2)
        cmin[mL] = (Pz - np.maximum(TZ[mL], ZA)).min(1); fmax[mL] = (Pz - TZ[mL]).max(1)
        STATS['layer%d_gap_min' % L_] = round(float(np.where(np.isfinite(ZA), Pz - ZA, np.inf).min()), 2)
    lift = Z - _z0(V)[0]
    pf = np.zeros(len(acc)); np.maximum.at(pf, TQ, fmax)
    V3 = np.concatenate([V, Z[:, None]], 1)
    Cl = OV.Collector(); placed = []; fl = []; kept = []
    GC = _ground_rgb(V[:, 0], V[:, 1], Zt) if TINT_GROUND else None       # (round 5 b) the ground's colour under every vertex
    tri_of = {}
    for t_, pi in zip(TR.tolist(), TQ.tolist()): tri_of.setdefault(pi, []).append(t_)
    for pi, P_ in enumerate(acc):
        m, o_, src = P_['m'], P_['o'], P_['src']
        if pf[pi] > FLOAT_MAX + 1.5 * P_['layer']: _rej('float'); _rej(src + ':float'); continue
        v0, nv = P_['v0'], P_['nv']
        Vp = V3[v0:v0 + nv]; F = []; UV = []
        for t_ in tri_of[pi]:
            F.append([k - v0 for k in t_]); UV.append([_tex(GI[k][0], GI[k][1], o_, _n(P_['s'])) for k in t_])
        # vertex tint (F_PAINT_VERTEX_COLORS): the textures are light tan (mean 127/104/74 and 118/98/70) against the wet, dark jungle
        # floor; darker and a little less saturated they sit in it instead of reading as sawdust (the dirt one most)
        # (review, 21 Dec: the implementer's renders showed the textures UNTINTED: mv_shots multiplies the vertex tint only on its
        # GROUND_KEYS materials. Rendered with the tint, the leaves still read yellow-orange in sun spots and the dirt blobs as mulch:
        # a little darker and nearer a neutral wet brown; the draw sequence is unchanged)
        k_ = float(rng.uniform(*TINT_DIRT) if m == DIRT else rng.uniform(*TINT_NATURE))
        tint = np.tile([k_ * TINT_RGB[0], k_ * TINT_RGB[1], k_ * TINT_RGB[2], 1.0], (len(Vp), 1))
        if GC is not None:       # (round 5 b) toward TINT_DARK x the ground's colour under each vertex (its hue: olive on grass, grey-brown on mud)
            tint[:, :3] = _mix_tint(tint[:, :3], GC[v0:v0 + nv], m, float(rng2.uniform(*TINT_JIT)), TINT_PULL, TINT_DARK)
        if VALPHA:               # (round 5 a) a noisy vertex alpha on the kept set's outer vertices: the alpha test eats the rim
            tint[:, 3] = _rim_alpha(Vp, [GI[k] for k in range(v0, v0 + nv)], _quads(m, o_, _n(P_['s'])), m)
        Cl.add(Vp, F, UV, m, tint=tint); kept.append(pi)
        placed.append((P_['x'], P_['y'], P_['s'] * 0.5, m, src, P_['layer'])); fl.append(pf[pi])
        STATS[src] += 1; STATS['nature' if m == NATURE else 'dirt'] += 1; STATS['quads'] += len(F) // 2; STATS['tris'] += len(F)
    STATS['diag_b'] = int(useB.sum()); STATS['diag_a'] = int((~useB).sum())
    STATS['patches'] = len(placed)
    if fl:
        fl = np.array(fl); STATS['float_p50'] = round(float(np.median(fl)), 2); STATS['float_p95'] = round(float(np.percentile(fl, 95)), 2)
        STATS['float_max'] = round(float(fl.max()), 2)
    STATS['lift_max'] = round(float(lift.max()), 2); STATS['clear_min'] = round(float(cmin.min()), 2)
    W.litter_patches = placed
    for pi in kept: acc[pi]['Zref'] = Z
    _CTX.update(acc=[acc[pi] for pi in kept], BL=BL)                  # (round 5) for build_mud
    if write:
        # written by the caller after mv_overlay's own meshes (STATS['_pending']()), so theirs come out in the same order as before
        def _pending():
            n = 0
            for mesh, nt, _ in Cl.meshes():
                e_ = vmesh.mesh_node(mesh, W.group, bake=OV.BAKE, shadows=False, visexclude=True, physics='none', smoothing=60.0)
                if FADE > 0:
                    e_.attr('fademindist')[2] = float(FADE * 0.8); e_.attr('fademaxdist')[2] = float(FADE)
                n += 1
            return n
        STATS['_pending'] = _pending
    else:
        STATS['_collector'] = Cl
    STATS['seconds'] = round(time.time() - t0, 1); STATS['seconds_raster'] = round(tb, 1)
    return STATS


def surface_z(x, y):
    """(round 6B) the top of the litter build() placed at points (arrays): the highest patch surface (its solved heights, kept quads,
    chosen diagonals) or -inf where there is none. For layers placed later over the litter (mv_detail_ground's debris cards may lie on a
    patch, CLR over it, instead of being skipped). Valid between build() and the next build()"""
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float)); out = np.full(len(x), -np.inf)
    acc = _CTX.get('acc') or []
    if not acc: return out
    if 'sidx' not in _CTX:
        idx = {}
        for k, P_ in enumerate(acc):
            r = P_['s'] * 0.7072
            for i in range(int(math.floor((P_['x'] - r) / 128.0)), int(math.floor((P_['x'] + r) / 128.0)) + 1):
                for j in range(int(math.floor((P_['y'] - r) / 128.0)), int(math.floor((P_['y'] + r) / 128.0)) + 1):
                    idx.setdefault((i, j), []).append(k)
        _CTX['sidx'] = idx
    idx = _CTX['sidx']
    ks = set()
    for xi, yi in zip(np.floor(x / 128.0).astype(int), np.floor(y / 128.0).astype(int)): ks.update(idx.get((int(xi), int(yi)), ()))
    pts = np.stack([x, y], 1)
    for k in ks:
        P_ = acc[k]
        out = np.maximum(out, _surface_z(P_, P_['Zref'], pts))
    return out


# ---------------------------------------------------------------- round 5 (R8c): MUD fans at W.mud_spots
MUD_STATS = {}


def _spot(sp):
    """a W.mud_spots entry -> (x, y, reach, dir in degrees or None)"""
    if isinstance(sp, dict): x, y, r, d = sp['x'], sp['y'], sp.get('r'), sp.get('dir')
    else:
        sp = tuple(sp); x, y = sp[0], sp[1]; r = sp[2] if len(sp) > 2 else None; d = sp[3] if len(sp) > 3 else None
    r = float(np.clip(MUD_R0 if r is None else float(r), *MUD_RLIM))
    return float(x), float(y), r, (None if d is None else float(d))


def _cores(W, rows):
    """buildings and pads as placed (their own bounds, no margin) shrunk by MUD_INSIDE: a mud sample point inside one is under a floor"""
    F = []
    for m, x, y, z, yaw, s in rows:
        if not any(k in m for k in BUILDING_KEYS): continue
        b = _bounds(W, m)
        if b is None: continue
        lo, hi = b; hx = (hi[0] - lo[0]) / 2 * abs(s) - MUD_INSIDE; hy = (hi[1] - lo[1]) / 2 * abs(s) - MUD_INSIDE
        if hx <= 0 or hy <= 0: continue
        cx = (hi[0] + lo[0]) / 2 * s; cy = (hi[1] + lo[1]) / 2 * s; a = math.radians(yaw); c_, s_ = math.cos(a), math.sin(a)
        F.append((x + c_ * cx - s_ * cy, y + s_ * cx + c_ * cy, hx, hy, a))
    for b in getattr(W, 'bld', ()) or ():
        if b['h'][0] > MUD_INSIDE and b['h'][1] > MUD_INSIDE:
            F.append((b['c'][0], b['c'][1], b['h'][0] - MUD_INSIDE, b['h'][1] - MUD_INSIDE, b.get('a', 0.0)))
    return F


def _flat_props(W, rows):
    """(x, y, radius) of the flat ground props (puddles, debris cards, leaf piles, root clusters): a mud patch never lies over one"""
    try:
        import mv_detail_ground as DG; EB = DG.EXTRA_BOUNDS
    except Exception:
        EB = {}
    out = []
    for m, x, y, z, yaw, s in rows:
        if not any(k in m for k in FLAT_KEYS): continue
        b = EB.get(m) or _bounds(W, m)
        r = 64.0 if b is None else 0.5 * math.hypot(b[1][0] - b[0][0], b[1][1] - b[0][1]) * abs(s)
        out.append((x, y, r))
    return np.array(out, float).reshape(-1, 3)


def _mud_rules(W, px, py, sz, yaw, o, BL, CORE, FLAT):
    """the rules a mud patch must pass at its sample points -> reason or None"""
    import mv_overlay as OV
    P = _sample_pts(px, py, sz, yaw, DIRT, o); X, Y = P[:, 0], P[:, 1]
    G = _gz(X, Y)
    if not OV.dry(X, Y, G, moat_band=True).all(): return 'wet'
    for _, _, (fx, fy) in L.FLAGS:
        if (np.hypot(X - fx, Y - fy) <= L.FLAG_R).any(): return 'flag'
    for qx, qy in getattr(L, 'TUNNEL_PORTALS', ()):
        if (np.hypot(X - qx, Y - qy) <= 260.0).any(): return 'portal'
    inn = L.in_ring(X, Y, 120.0) if getattr(L, 'RING', None) is not None else L.in_play(X, Y)
    if not np.all(inn): return 'ring'
    e = 6.0
    gx = (_gz(X + e, Y) - _gz(X - e, Y)) / (2 * e); gy = (_gz(X, Y + e) - _gz(X, Y - e)) / (2 * e)
    if (np.degrees(np.arctan(np.hypot(gx, gy))) > SLOPE_MAX).any(): return 'slope'
    if _in_foot(CORE, X, Y).any(): return 'building'
    I, J = _patch_cells(px, py, sz, yaw, DIRT, o)
    if not len(I) or BL[I, J].any(): return 'stone_strip_world'
    if len(FLAT):
        d = np.hypot(FLAT[:, 0][:, None] - px, FLAT[:, 1][:, None] - py)
        near = FLAT[d[:, 0] < FLAT[:, 2] + sz * 0.7072 + EXP]
        for fx, fy, fr in near:
            if (np.hypot(X - fx, Y - fy) < fr + EXP).any(): return 'flat_prop'
    return None


def _mud_patch(px, py, sz, yaw, o, under):
    """one mud patch's mesh: (V3, faces, uvs, patch dict, float max, clearance min) with every triangle lifted to clear the terrain and
    every patch in under (their exact surfaces) by CLR"""
    N = _n(sz); Gp = _patch_xy(px, py, sz, yaw); idx = {}; Vs = []; GI = []; Q = []
    for qi, qj in _quads(DIRT, o, N):
        q = []
        for ab in ((qi, qj), (qi + 1, qj), (qi + 1, qj + 1), (qi, qj + 1)):
            if ab not in idx: idx[ab] = len(idx); Vs.append(Gp[ab[0], ab[1]]); GI.append(ab)
            q.append(idx[ab])
        Q.append(q)
    V = np.array(Vs, float); Z, Zt = _z0(V); QA = np.array(Q, np.int64); B_ = _bary()
    sA = np.stack([QA[:, [0, 1, 2]], QA[:, [0, 2, 3]]], 1); sB = np.stack([QA[:, [0, 1, 3]], QA[:, [1, 2, 3]]], 1)

    def fit(sp):
        tr = sp.reshape(-1, 3); tz = _tz(V, tr); pz = (B_[None] * Z[tr][:, None, :]).sum(2)
        return np.abs(pz - tz - OFF).max(1).reshape(-1, 2).max(1), tz.reshape(len(sp), 2, -1)
    eA, tzA = fit(sA); eB, tzB = fit(sB); useB = eB < eA
    TR = np.where(useB[:, None, None], sB, sA).reshape(-1, 3); TZ = np.where(useB[:, None, None], tzB, tzA).reshape(len(TR), -1)
    PX = (B_[None, :, :, None] * V[TR][:, None, :, :2]).sum(2)
    ZA = np.full(PX.shape[:2], -np.inf); nu = 0
    for P_ in under:
        if math.hypot(P_['x'] - px, P_['y'] - py) > 0.7072 * (P_['s'] + sz) + 2.0: continue
        z_ = _surface_z(P_, P_['Zref'], PX.reshape(-1, 2)).reshape(PX.shape[:2])
        if np.isfinite(z_).any(): ZA = np.maximum(ZA, z_); nu += 1
    keep_it = STATS.get('height_iters')
    Zs, cmin, fmax = _heights(V, Z, TR, np.maximum(TZ, ZA))
    STATS['height_iters'] = keep_it
    Pz = (B_[None] * Zs[TR][:, None, :]).sum(2)
    gap = float(np.where(np.isfinite(ZA), Pz - ZA, np.inf).min()) if nu else float('inf')
    P_ = dict(x=px, y=py, s=sz, yaw=yaw, m=DIRT, o=o, src='mud', layer=2, idx=idx, Zref=Zs,
              diagB={idx[(qi, qj)]: bool(b) for (qi, qj), b in zip(_quads(DIRT, o, N), useB.tolist())})
    UV = [[_tex(GI[k][0], GI[k][1], o, N) for k in t] for t in TR.tolist()]
    return np.concatenate([V, Zs[:, None]], 1), TR.tolist(), UV, P_, float(fmax.max()), float(cmin.min()), gap, nu, Zt, GI


MARK_KINDS = ('track', 'sand')      # (round 6) W.mud_spots entries for mv_overlay.build_marks (vehicle tracks, sandbag spill), not mud


def build_mud(W, write=True):
    """(round 5, R8c) MUD fans at W.mud_spots (filled by mv_dress_mil; empty: nothing). Run after mv_dress_mil (mv_places.build, after
    detail_pass). -> MUD_STATS; write=False keeps the Collector in MUD_STATS['_collector'] (tests).
    (round 6) then mv_overlay.build_marks(W) (ruts, puddles, tracks, spill, scorch, pocking: MV_OVL_MARKS=0 / MV_OVERLAY=0 off), its
    stats in MUD_STATS['marks']"""
    st = _build_mud(W, write)
    if os.environ.get('MV_OVERLAY', '1') != '0' and os.environ.get('MV_OVL_MARKS', '1') != '0':
        import mv_overlay as OV
        mk = OV.build_marks(W, write=write)
        st['marks'] = {k: v for k, v in mk.items() if not k.startswith('_')}
        if not write: st['_marks'] = mk
    return st


def _build_mud(W, write=True):
    st = MUD_STATS; st.clear(); st.update(spots=0, fans=0, patches=0, tris=0, meshes=0, rejected={})
    W.mud_patches = []; _CTX['mud'] = []
    spots = [s for s in (getattr(W, 'mud_spots', None) or []) if not (isinstance(s, dict) and s.get('kind') in MARK_KINDS)]
    st['spots'] = len(spots)
    if not (ON and MUD_ON): st['off'] = True; return st
    if not spots: return st
    import mv_overlay as OV
    t0 = time.time()
    if OV._TER[0] is None and hasattr(getattr(W, 'T', None), 'grid'): OV._TER[0] = W.T; OV._TER[1].clear()
    BL = _CTX.get('BL')
    if BL is None:
        if os.environ.get('MV_OVERLAY', '1') != '0' and 'C_ovl' not in _CTX:
            st['skipped'] = 'mv_litter.build has not run: the ground strips are not known'; return st
        BL = _blocked_raster(W, _CTX.get('C_ovl'))
    rng = np.random.RandomState(8806)
    rows = prop_rows(W); CORE = _cores(W, rows); FLAT = _flat_props(W, rows)
    st['flat_props'] = len(FLAT); st['cores'] = len(CORE)
    under = list(_CTX.get('acc', []))
    Cl = OV.Collector(); fl = []; cl_ = []; gaps = []

    def rej(k): st['rejected'][k] = st['rejected'].get(k, 0) + 1
    for sp in spots:
        x, y, r, d = _spot(sp)
        n = 2 + int(r > 110.0) + int(rng.uniform() < 0.5)
        got = 0
        for k in range(n):
            for t in range(4):
                f = k / max(n - 1, 1)
                sz = float(np.clip(r * (1.1 - 0.35 * f) * rng.uniform(0.85, 1.1) * 0.88 ** t, 60.0, 140.0))
                if d is None:
                    a = float(rng.uniform(0, 2 * math.pi)); off = 0.0 if (k == 0 and t == 0) else float(rng.uniform(0.3, 0.6)) * r
                else:
                    a = math.radians(d) + float(rng.uniform(-0.6, 0.6)) * (0.3 if k == 0 else 1.0)
                    off = (0.25 + 0.45 * f) * r * float(rng.uniform(0.85, 1.15)) + 12.0 * t
                px, py = x + math.cos(a) * off, y + math.sin(a) * off
                yaw = float(rng.uniform(0, 360)); o = int(rng.randint(8)) + (8 * int(rng.randint(1, 4)) if SHAPE else 0)
                why = _mud_rules(W, px, py, sz, yaw, o, BL, CORE, FLAT)
                if why: rej(why); continue
                V3, F, UV, P_, fmax, cmin, gap, nu, Zt, GI = _mud_patch(px, py, sz, yaw, o, under)
                if fmax > FLOAT_MAX + 4.0: rej('float'); continue
                G = _ground_rgb(V3[:, 0], V3[:, 1], Zt, mud_only=True)
                tint = np.ones((len(V3), 4))
                tint[:, :3] = np.clip(G * MUD_DARK / LIT_RGB[DIRT][None] * float(rng.uniform(*TINT_JIT)), 0.2, 1.0)
                if VALPHA: tint[:, 3] = _rim_alpha(V3, GI, _quads(DIRT, o, _n(sz)), DIRT)
                Cl.add(V3, F, UV, DIRT, tint=tint)
                under.append(P_); _CTX['mud'].append(P_)
                W.mud_patches.append((px, py, sz * 0.5, DIRT, 'mud', 2)); fl.append(fmax); cl_.append(cmin)
                if nu: gaps.append(gap)
                st['patches'] += 1; st['tris'] += len(F); got += 1
                break
        st['fans'] += int(got > 0)
        if not got: rej('fan_empty')
    if getattr(W, 'litter_patches', None) is not None: W.litter_patches = list(W.litter_patches) + list(W.mud_patches)
    if fl:
        st['float_max'] = round(max(fl), 2); st['clear_min'] = round(min(cl_), 2)
        st['over_patches'] = len(gaps); st['gap_min'] = round(min(gaps), 2) if gaps else None
    if write:
        for mesh, nt, _ in Cl.meshes():
            e_ = vmesh.mesh_node(mesh, W.group, bake=OV.BAKE, shadows=False, visexclude=True, physics='none', smoothing=60.0)
            if FADE > 0:
                e_.attr('fademindist')[2] = float(FADE * 0.8); e_.attr('fademaxdist')[2] = float(FADE)
            st['meshes'] += 1
    else:
        st['_collector'] = Cl
    st['seconds'] = round(time.time() - t0, 1)
    return st


# ---------------------------------------------------------------- round 6 (V2): puddles in the road ruts
PUDDLE_ON = os.environ.get('MV_LITTER_PUDDLE', '1') != '0'
RUT_PUDDLE = 'models/effects/urban_puddle_model01a.vmdl'
RIPPLES = 'particles/rain_fx/rain_puddle_ripples_small.vpcf'
RIPPLE_CAP = int(os.environ.get('MV_LITTER_RIPPLES', '4'))
PUDDLE_FADE = (1600, 2000)
PUDDLE_STATS = {}


class _MeshZ:
    """mv_detail_ground.fit_flat's terrain sampler: the terrain mesh's height (mv_overlay's W.T grid)"""
    def z(self, x, y, mode='hi'):
        return _gz(x, y)


def _in_rain(x, y):
    """inside a rain tile (mv_places.weather: 800-u squares over the flags and the bases)"""
    for c in [c for _, _, c in L.FLAGS] + [L.CT_BASE, L.T_BASE]:
        if abs(x - c[0]) < 400.0 and abs(y - c[1]) < 400.0: return True
    return False


def _atmos():
    try:
        import mv_atmos as AT
        AT.STATS.setdefault('wet', {}); return AT
    except Exception:
        return None


def _wet_room():
    """room left under mv_atmos' wet fx caps (WET_CAP ripples, WET_MAX in all): it has already placed its own puddle ripples"""
    AT = _atmos()
    if AT is None: return True
    w = AT.STATS['wet']
    return w.get('ripples', 0) < AT.WET_CAP['ripples'] and sum(w.values()) < AT.WET_MAX


def rut_puddles(W, pts, occ=None):
    """(round 6, V2) urban_puddle_model01a props (solid 0, no shadows, faded like mv_detail_ground's) at the rut dips mv_overlay.ruts
    found (pts [(x, y)], the deepest first), laid along the slope with mv_detail_ground.fit_flat (face 0.7-2.0 u over the terrain mesh);
    rain_puddle_ripples_small on the ones inside a rain tile (it only rains there; RIPPLE_CAP at most, and only while mv_atmos'
    wet caps have room: named mv_atmos_fog_ripples_<n>, so the script's fx gate covers them). occ: mv_overlay's occupied raster
    (a puddle never lies on a litter / mud patch, a strip or a flat prop). -> [(x, y, r)] placed. MV_LITTER_PUDDLE=0 off"""
    st = PUDDLE_STATS; st.clear(); st.update(puddles=0, ripples=0, rejected={})
    if not (PUDDLE_ON and pts): return []
    try:
        import mv_detail_ground as DG
    except Exception as e:
        st['skipped'] = repr(e)[:100]; return []
    rng = np.random.RandomState(8807); M_ = _MeshZ(); out = []

    def rej(k): st['rejected'][k] = st['rejected'].get(k, 0) + 1
    MAXP = int(os.environ.get('MV_OVL_RUT_PUDDLES', '10'))
    for n, (x, y) in enumerate(pts):
        if st['puddles'] >= MAXP: break
        if any(math.hypot(x - a_, y - b_) < 400.0 for a_, b_, _ in out): rej('spacing'); continue
        sc = float(rng.uniform(0.65, 1.0)); yaw = float(rng.uniform(0, 360)); r = 32.0 * sc * 1.42     # (a rut dip is narrow: small ones sit flat)
        if occ is not None:
            a = np.linspace(0, 2 * np.pi, 13)[:-1]; X = np.r_[x, x + r * np.cos(a)]; Y = np.r_[y, y + r * np.sin(a)]
            if occ.hit(X, Y).any(): rej('occupied'); continue
        f = DG.fit_flat(M_, RUT_PUDDLE, x, y, yaw, sc, 1.0, clear=(0.7, 2.0), k=6)
        if f is None: rej('ground bends'); continue
        e = W.prop(None, float(x), float(y), float(f[0]), yaw, pitch=float(f[1]), roll=float(f[2]), scale=sc, stock=RUT_PUDDLE, solid='0',
                   reg=False, tag='rock', fademindist='%d' % PUDDLE_FADE[0], fademaxdist='%d' % PUDDLE_FADE[1], disableshadows='1')
        if e is None: rej('refused'); continue
        out.append((float(x), float(y), r)); st['puddles'] += 1
        if st['ripples'] < RIPPLE_CAP and _in_rain(x, y) and _wet_room():      # ripples only where it rains, inside mv_atmos' wet cap
            AT = _atmos()
            k = AT.STATS['wet'].get('ripples', 0) if AT else st['ripples']
            W.particle(float(x), float(y), float(f[0]) + 1.0 * sc + 0.5, RIPPLES, name='mv_atmos_fog_ripples_%d' % k)    # the script's fx gate
            if AT: AT.STATS['wet']['ripples'] = k + 1
            st['ripples'] += 1
    st['in_rain'] = sum(1 for x, y, r in out if _in_rain(x, y))
    return out
