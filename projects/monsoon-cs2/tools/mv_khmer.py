"""mg_monsoon overhaul 5 (track W): Khmer walls, gopuras, breaches, the naga causeway, dressed with the stock hr_aztec kit.

docs/OVERHAUL_5.md 4.2 (layout "LEAD A") and docs/OVERHAUL_5_STOCK.md 3.1-3.3, 3.6, 3.8. Every wall body, gopura body, corner tower,
crumbled breach end and the causeway deck is a WORLD MESH (closed boxes through mv_places.World.shape): only world geometry blocks
vis (cs2-gotchas 212 / 215: prop_static never occludes). The ornament is prop_static from the hr_aztec kit (the props ar_shoots and
de_ancient are built from; all in pak01, nothing downloaded): cornices, copings, pilasters, quoins, arch frames, crowns, crests, relief
tiles, false windows, banyan roots and root curtains, rubble, fallen stones, ferns.

Rules kept here:
  - ornament on a wall or gopura is NOT solid (the world mesh behind it is the collision): nothing on a wall face is a foothold up it;
    ornament fades only where OVERHAUL_5_STOCK 2 says (trims / rails 3000, small dressing 1500, gate ornament and crests never)
  - ground dressing (rocks, rubble piles, ferns) is placed with check=True on the lowest ground under it, so it skips roads, keep-outs
    and anything already there; nothing taller than 40 u stands where a player could climb from it onto a wall
  - breaches: crumbled world-mesh ends 120 u and more high (no jump reaches them) and a player clip over the rubble jambs from 100 u up
  - the ring's two water gates carry a player clip from the river bed to the arch (nobody swims out of the valley)

Wall model frame: a run goes a -> b, t along it, s across it toward the inside (inward normal), z up. Stock model frames (vmdl bounds,
docs/OVERHAUL_5_STOCK.md 2 "Axis note"; the fronts were measured from the S2V exports' face normals, out/scratch_ov5/stock):
trims / frames / crowns / panels face local +y; pilaster_06 faces -y; the 64x64 relief tiles face -x; corner_face_02 faces +x.
Overhaul 6 W1 (Playtest 7: "stones on corners ... show invisible faces"): the quoins corner_180_02 / _03 carve their two faces toward
local -x and -y and are open toward +x +y (tools/mv_open_edges.py renders: back faces from n / e / ne); they were placed as if the
carving faced +x +y, centred on the corner and with one yaw for all four corners, so three corners in four showed the open inside.
quoin() now sets each one into its corner: the L's outer edge on the body's corner line, the carving on the two outward faces.

Public API (track D builds temple D's C3 / C2 with it):
  wall_run(W, run)                 run = a dict like layout.wall_runs() gives (a, b, H, T, inward, gaps, ext, kind, name)
  gopura(W, run, name, t, kind)    kind 'land' | 'blind' | 'water'
  breach(W, run, t0, t1)
  corner_tower(W, p, u, H, T, kind)
  build(W)                         the ring, the B court, their gates, breaches, corners and the causeway (mv_places.walls())
Overhaul 6 W3 (20 Dec 2026): the wall grammar (bay_grammar; reference study out/ov6/w3/ref, docs/OVERHAUL_6.md W3 "Study result"):
plinth course, core set back on the dressed faces, body modules (field / proud / pier / stepped / framed recess), buttresses, string
course wrapping the modules, top band, cap whole / broken / missing with a rubble skirt; the doorframes' back plates (door_plate), a
hood course under the water gates' friezes, quoins and breach jambs set deeper. Checked by tools/test_walls.py and check_world 12.
AI-generated (Claude) for skink52, 18 Dec 2026. Unit tested / generated only (tools/test_walls.py); not compiled, not seen in game.
"""
import math
import zlib, os, sys
import numpy as np
import vmesh
import layout as L
import mv_terrain as TER

_CREATE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'create'))
if _CREATE not in sys.path: sys.path.append(_CREATE)
import primitives as P
import mv_bevel as BV             # overhaul 7 mesh pass: bevelled copings / courses / caps (MV_BEVEL=0: boxes as before)
import mv_worn as WN              # playtest 10: worn stone for wall ends, roof edges and steps (MV_WORN=0: as before)

# ---------------------------------------------------------------- materials (shipped de_ancient vmats, OVERHAUL_5_STOCK 2)
WALL = 'materials/de_ancient/hr_ancient_wall_stone_04_grey_wet.vmat'
WALL_MOSS = 'materials/de_ancient/hr_ancient_blend_wall_stone_04_grey-moss-wet-b.vmat'        # blend: vertex paint 1 = moss (layer B)
WALL_RUIN = 'materials/de_ancient/hr_ancient_wall_stone_01_grey_wet.vmat'                      # ring outer face, copings, crumbled ends
WALL_RUIN_MOSS = 'materials/de_ancient/hr_ancient_wall_stone_01_moss_wet.vmat'                 # footings, weirs, breach steps
# overhaul 7 texture pass (the audit: 15,747 visible triangles of this all-moss stone, 39.7 M u2, read as flat green slabs): Valve's
# stone_01 grey / moss BLEND instead, painted (vertex paint 1 = moss): moss on stone, not a green box. mv_moss counts it as a blend, so
# its ground moss is added too. MV_FULLMOSS=1: the old all-moss material.
if os.environ.get('MV_FULLMOSS', '0') != '1':
    WALL_RUIN_MOSS = 'materials/de_ancient/hr_ancient_blend_wall_stone_01_grey-moss-wet-b.vmat'
ROOF = 'materials/de_ancient/hr_ancient_roof_stone_01_grey_color_wet.vmat'
# overhaul 7 round 2 (Valve's de_ancient study): the 3-layer TOPMOSS blends of the same stones (layer 2 moss = vertex paint .x, as the
# -b blends; layer 3 = moss on up-facing surfaces x paint .y, which World.shape writes for 'topmoss' materials). With .y = 0 they draw
# exactly as the -b blend / the plain stone (same colour textures, checked in the vmat_c refs). MV_TOPMOSS=0: the round-1 materials.
TOPMOSS = os.environ.get('MV_TOPMOSS', '1') != '0'
WALL_MOSS_B = WALL_MOSS
ROOF_PLAIN = ROOF
if TOPMOSS:
    WALL_MOSS = 'materials/de_ancient/hr_ancient_blend_wall_stone_04_grey-moss-topmoss-wet-b.vmat'
    ROOF = 'materials/de_ancient/hr_ancient_blend_roofstone01-moss-topmoss-wet-b.vmat'       # layer A = roof_stone_01_grey (as ROOF_PLAIN)
PAVER = TER.ground_mat('materials/de_ancient/hr_ancient_ground_paver_01_wet.vmat')     # W6 fix pass: our dry copy (tools/mv_ground.py)
# overhaul 7 round 2 (Valve's de_ancient study): Valve tiles these 2048 stone / roof / paver textures every 128 u (Hammer scale 0.0625,
# 16 texels a unit); ours were forced to 1024 at scale 0.25 = 256 u a repeat, blocks twice Valve's size (toy-like). 512 at scale 0.25
# = 128 u a repeat; vmesh.TRUE_TEXSCALE then writes Hammer scale 0.0625 (Valve's value). MV_VALVE_TEXSCALE=0: 256 u as before.
# (every ancient stone material the walls / mv_moss swaps / temple use, blends and topmoss variants included: the same picture keeps
# the same size when mv_moss swaps a face to its blend)
STONE_TEX = (512, 512) if os.environ.get('MV_VALVE_TEXSCALE', '1') != '0' else (1024, 1024)
_AN = 'materials/de_ancient/'
ANCIENT_STONE = (WALL, WALL_MOSS, WALL_MOSS_B, WALL_RUIN, WALL_RUIN_MOSS, ROOF, ROOF_PLAIN, PAVER,
                 _AN + 'hr_ancient_wall_stone_01_moss_wet.vmat', _AN + 'hr_ancient_wall_stone_04_moss_wet.vmat',
                 _AN + 'hr_ancient_blend_wall_stone_01_grey-moss-wet-b.vmat', _AN + 'hr_ancient_blend_wall_stone_04_grey-moss-wet-b.vmat',
                 _AN + 'hr_ancient_blend_wall_stone_04_grey-moss-topmoss-wet-b.vmat',
                 _AN + 'hr_ancient_wall_stone_03_moss_wet.vmat', _AN + 'hr_ancient_blend_wall_stone_03_moss-topmoss-wet.vmat',
                 _AN + 'hr_ancient_roof_stone_01_grey_base.vmat', _AN + 'hr_ancient_roof_stone_01_grey_color_wet.vmat',
                 _AN + 'hr_ancient_blend_roofstone01-moss-wet-b.vmat', _AN + 'hr_ancient_blend_roofstone01-moss-topmoss-wet-b.vmat')
for _m in ANCIENT_STONE: vmesh.TEX_SIZE[_m] = STONE_TEX

# round 6 V7 (PLAN_R6, visual hunt A-V6: "the towers read as half-scale brick"): one stone BLOCK HEIGHT for the world-mesh stone and the
# stock kit. At Valve's 128-u repeat the de_ancient wall stone draws courses of ~14 u (stone_04, measured: ~9 courses a tile) and ~9 u
# (stone_01, ~14 a tile), the roof stone ~7 u (~18 a tile), while the hr_aztec kit beside them (the gopura arch voussoirs, quoins,
# pilasters, lintels) is cut in blocks of 36-44 u: the walls read as brick next to their own arches. block_scale() draws these
# materials at BLOCK_U a course instead (the repeat grows per material: stone_04 x BLOCK_U / 14.2, stone_01 x BLOCK_U / 9, roof
# x BLOCK_U / 7.1), only for the meshes built inside it (mv_temple, and add_mesh here: the ring, the B court, the causeway and
# mv_ruins' pieces), by turning vmesh.tex_size for the length of the one World.shape call. The texcoords and Hammer's written face
# scale both follow (vmesh._written converts from that size), so Hammer shows what the game draws. UVs only: no geometry, collision,
# nav or lightmap change. The ground moss of the blends shares the texcoords and grows with it. Pavers and every other material keep 128 u.
# stone_01 (STEP: treads, risers, copings, balusters, all under 60 u) keeps 128 u in a mesh unless the caller asks (s01) and the mesh
# stands BLOCK_S01_H or more (a terrace side, a ruin body). MV_STONE_BLOCK=0: as before; MV_STONE_BLOCK_U: the course height (22.7; 36 until gen 10);
# MV_STONE_BLOCK_KHMER=0 / MV_STONE_BLOCK_TEMPLE=0: one module only; MV_STONE_BLOCK_ROOF=0: the roof stone stays at 128 u.
# Simulated (uv-scaled gen 7a scene renders, scratchpad r6/J4_temple); not compiled, not seen in game.
STONE_BLOCK = os.environ.get('MV_STONE_BLOCK', '1') != '0'
STONE_BLOCK_KHMER = STONE_BLOCK and os.environ.get('MV_STONE_BLOCK_KHMER', '1') != '0'
# gen 10 (gen 9 renders, CHECK_renders M: "one or two huge blurry blocks per face" close up at the gopuras, the temple court, the gallery
# and the depots): the course 22.7 u (stone_04 x 1.6, stone_01 x 2.5, roof x 3.2; were x 2.54 / 4.0 / 5.07 at 36): between Valve's
# brick-like 14-u courses and the kit's 36-44-u blocks, sharp at the depots' 100-300 u. MV_STONE_BLOCK_U=36: gen 9's scale
BLOCK_U = float(os.environ.get('MV_STONE_BLOCK_U', '22.7'))
COURSE_U = (('wall_stone_04', 14.2), ('wall_stone_01', 9.0)) + \
    ((('roof_stone_01', 7.1), ('roofstone01', 7.1)) if os.environ.get('MV_STONE_BLOCK_ROOF', '1') != '0' else ())
BLOCK_S01_H = 60.0


def block_factor(mat, s01=True):
    """the repeat factor block_scale() gives a material (None: unchanged)"""
    m = mat.lower()
    if 'hr_ancient' not in m: return None
    for key, cu in COURSE_U:
        if key in m:
            if key == 'wall_stone_01' and not s01: return None
            return BLOCK_U / cu
    return None


def block_s01(shape):
    """a mesh tall enough for its stone_01 to take the block height (a terrace side or a ruin body, not a tread, riser or coping)"""
    zs = [float(p[2]) for p in shape[0]]
    return bool(zs) and max(zs) - min(zs) >= BLOCK_S01_H


class block_scale(object):
    """with block_scale(s01, on): World.shape calls inside draw the wall / roof stone at BLOCK_U a course (vmesh.tex_size turned for
    the block's length; only sizes at Valve's 128-u repeat, 512 at scale 0.25, change: MV_VALVE_TEXSCALE=0 leaves them as they are)"""
    def __init__(self, s01=True, on=True):
        self.s01, self.on = s01, on and STONE_BLOCK

    def __enter__(self):
        if not self.on: return self
        self.orig = vmesh.tex_size
        orig, s01 = self.orig, self.s01
        def tex_size(mat):
            wh = orig(mat)
            k = block_factor(mat, s01)
            if not k or tuple(wh) != (512, 512): return wh
            return (512.0 * k, 512.0 * k)
        vmesh.tex_size = tex_size
        return self

    def __exit__(self, *a):
        if self.on: vmesh.tex_size = self.orig
        return False


def topmoss_y(amount):
    """World.shape kwargs for the topmoss .y paint (a float, or a callable(p) -> .y for one vertex position), only when World.shape takes paint_y
    (the round-2 hook in mv_places; without it the default .y World.shape writes, or none, applies)"""
    return lambda W: ({'paint_y': amount} if _takes(W, 'paint_y') else {})


def _takes(W, kw):
    import inspect
    try: return kw in inspect.signature(W.shape).parameters
    except (TypeError, ValueError): return False
SKINS = True             # write material-group names on the stock props (OVERHAUL_5_STOCK 2: names not yet confirmed in game; False = 'default')

# ---------------------------------------------------------------- the stock kit: model -> (lo, hi) vmdl bounds (out/scratch_ov5/stock/ancient/inv_all.json)
AZ = 'models/props/de_aztec/hr_aztec/'
KIT = {
    'cap_256': ('aztec_trims/aztec_wall_04_trims_cap_256', (-128.3, -30.8, -1.1), (128.4, 13.4, 16.6)),
    'cap_128': ('aztec_trims/aztec_wall_04_trims_cap_128', (-64.3, -30.8, -1.1), (64.4, 13.4, 16.6)),
    'style_a_256': ('aztec_trims/aztec_wall_04_trims_style_a_256', (-128.7, -2.9, -1.0), (128.7, 13.9, 96.5)),
    'style_a_128': ('aztec_trims/aztec_wall_04_trims_style_a_128', (-64.7, -2.9, -0.6), (64.7, 13.9, 96.5)),
    'pilaster_06': ('aztec_walls/aztec_wall_02_pilaster_06', (-27.6, -16.6, -132.6), (27.9, 2.9, 1.2)),
    'pilaster_05': ('aztec_walls/aztec_wall_02_pilaster_05', (-26.5, -16.5, -26.9), (27.0, 3.0, 1.6)),
    'quoin_02': ('aztec_walls/aztec_wall_stone_04_corner_180_02', (-2.9, -2.1, 7.3), (26.3, 27.3, 185.1)),
    'quoin_03': ('aztec_walls/aztec_wall_stone_04_corner_180_03', (-2.3, -1.9, 7.9), (25.3, 25.7, 184.8)),
    'crest_eroded': ('aztec_walls/aztec_wall_stone_01_64x256_erroded', (-260.7, -66.3, -2.1), (4.7, 1.6, 77.8)),
    'doorframe': ('aztec_trims/aztec_decotrim_facade_a_doorframe_01', (-128.3, -54.5, -25.8), (128.5, 10.3, 287.3)),
    'crown_02': ('aztec_trims/aztec_decotrim_facade_a_crown_02', (-129.2, -68.6, 306.0), (131.8, 13.8, 331.0)),
    'comb_01': ('aztec_trims/aztec_decotrim_facade_a_comb_01', (-103.9, -70.4, -24.0), (107.1, -8.1, 57.9)),
    'roof_trim': ('aztec_roofs/aztec_roof_trim_01_g_256', (-0.6, -128.6, -0.5), (17.5, 128.4, 16.4)),
    'lintel': ('aztec_walls/aztec_wall_stone_04_doorlintel_128_01', (-82.9, -9.4, -13.4), (82.9, 10.2, 14.2)),
    'panel': ('aztec_trims/aztec_decotrim_set2_deco_panel_01', (-92.1, -10.1, -0.2), (0.1, 3.4, 64.1)),
    'window': ('aztec_trims/aztec_decotrim_set3_frame_angle_02', (-61.6, -6.4, -50.6), (61.6, 6.4, 50.6)),
    'rubble_corner_01': ('aztec_walls/aztec_wall_03_rubble_corner_01', (-57.3, -98.1, -3.7), (69.9, 2.7, 263.0)),
    'rubble_corner_02': ('aztec_walls/aztec_wall_03_rubble_corner_02', (-98.7, -72.4, 1.9), (45.6, 2.4, 262.7)),
    'collapsed_edge': ('aztec_walls/aztec_wall_03_collapsed_edge_01', (-4.7, -68.0, -7.8), (63.8, 67.0, 68.1)),
    'collapsed_pile': ('aztec_walls/aztec_wall_03_collapsed_pile_01', (-26.1, -49.9, -18.5), (24.2, 50.4, 19.3)),
    'rubble_loose': ('aztec_walls/aztec_wall_stone_01_rubble_loose_128', (-56.7, -55.7, -1.2), (56.7, 55.7, 18.3)),
    'loose_rock_11': ('aztec_walls/aztec_wall_stone_04_loose_rock_11', (-9.5, -13.8, -14.1), (9.5, 13.8, 14.1)),
    'rail_256': ('aztec_walls/aztec_wall_02_trim_03_256', (-0.6, -28.1, -0.1), (256.2, 1.7, 27.1)),
    'rail_128': ('aztec_walls/aztec_wall_02_trim_03_128', (-0.6, -28.1, -0.1), (128.4, 1.7, 26.7)),
    'naga_head': ('aztec_sculpture/aztec_sculpture_corner_face_02', (-14.0, -60.5, -49.6), (32.7, 60.7, 16.7)),
    'roots_m02': ('aztec_foliage/hr_aztec_banyan_medium_roots_02', (-87.7, -108.1, -231.1), (114.7, 116.8, 0.4)),
    'roots_m04': ('aztec_foliage/hr_aztec_banyan_medium_roots_04', (-114.2, -105.7, -244.6), (87.2, 99.3, 1.5)),
    'roots_l01': ('aztec_foliage/hr_aztec_banyan_large_roots_01', (-152.8, -185.5, -168.7), (168.0, 161.3, -2.0)),
    'roots_bundle_01': ('aztec_foliage/hr_aztec_roots_bundle_01', (-39.7, -42.5, -100.4), (39.5, 38.2, 0.5)),
    'roots_bundle_02': ('aztec_foliage/hr_aztec_roots_bundle_02', (-20.7, -28.0, -107.9), (18.4, 21.3, 0.9)),
    'dead_tree': ('aztec_foliage/aztec_tree_dead_01', (-78.7, -54.5, -24.0), (90.0, 560.6, 89.4)),
    # overhaul 7 round 2: de_ancient's coping-stone course (wall_stone_04, 873-940 tris, 1 LOD; skin blend_grey_moss_topmoss_wet)
    'top_128_01': ('aztec_walls/aztec_wall_stone_04_top_128_01', (0.1, -7.9, -7.5), (128.5, 7.7, 9.1)),
    'top_128_02': ('aztec_walls/aztec_wall_stone_04_top_128_02', (11.2, -2.1, -7.9), (112.2, 14.4, 8.4)),
    'top_128_03': ('aztec_walls/aztec_wall_stone_04_top_128_03', (15.7, -2.1, -7.9), (103.8, 14.4, 8.4)),
}
TOP_STONES = ('top_128_01', 'top_128_02', 'top_128_03')
EDGE_KIT = os.environ.get('MV_EDGE_KIT', '1') != '0'      # round 2: the coping-stone course on the ring's gate approaches
COPING_LAP = 0.0 if os.environ.get('MV_COPING_LAP', '1') == '0' else 0.75     # round 3: the coping's ends flare out at the top over the bay joint (see wall_run)
EDGE_NEAR = 640.0                                          # how far either side of a ring gate it runs (the approaches players see)
for _k, _v in (('roots_edge_%02d' % i, b) for i, b in ((1, ((-39.7, 1.6, -87.7), (32.7, 12.8, 12.8))), (2, ((-22.2, 3.0, -92.6), (12.7, 12.8, 12.8))),
                                                       (3, ((-53.8, 5.7, -27.4), (53.5, 13.1, 12.8))), (4, ((-39.4, 3.5, -69.6), (33.0, 12.8, 12.8))),
                                                       (5, ((-53.8, 7.2, -13.6), (53.5, 12.8, 12.8))))):
    KIT[_k] = ('aztec_foliage/hr_aztec_' + _k.replace('roots_edge_', 'roots_edge_'), _v[0], _v[1])
for _c, _lo, _hi in (('a', (-9.3, -32, -32), (0, 32, 32)), ('c', (-8.7, -32, -32), (0, 32, 32)), ('d', (-9.4, -32, -32), (0, 32, 32)),
                     ('f', (-8.8, -31.7, -32), (0, 32, 32)), ('h', (-9.0, -32, -32), (0, 32, 32)), ('k', (-12.7, -32, -32), (0, 32, 32)),
                     ('l', (-9.9, -32, -32), (0, 32, 32)), ('m', (-10.2, -32, -32), (0, 32, 32))):
    KIT['tile_' + _c] = ('aztec_trims/aztec_wall_04_surface_deco_%s_64x64' % _c, _lo, _hi)
for _n, _lo, _hi in (('fern_b_edge_01', (-21.7, -30.7, -3.2), (2.4, 27.1, 12.9)), ('fern_b_edge_02', (-30.3, -62.5, -1.6), (4.1, 69.3, 18.0)),
                     ('fern_b_edge_03', (-26.9, -32.5, -0.8), (2.7, 51.9, 9.6)), ('fern_c_edge_01', (-27.1, -47.0, 0.0), (2.4, 32.3, 14.2)),
                     ('fern_c_edge_02', (-21.8, -68.2, -0.2), (2.8, 15.8, 8.6)), ('fern_a_edge_02', (-20.5, -44.0, -1.4), (5.0, 43.8, 9.8))):
    KIT[_n] = ('aztec_foliage/aztec_' + _n.replace('fern_', 'fern_style_').replace('_edge_', '_edge_cluster_'), _lo, _hi)
for _r, _lo, _hi in (('01', (-15.9, -11.4, -7.6), (15.9, 11.4, 7.6)), ('03', (-16.2, -12.8, -8.4), (16.2, 12.8, 8.4)),
                     ('05', (-23.6, -12.9, -8.4), (23.6, 12.9, 8.4)), ('07', (-32.8, -13.6, -8.1), (32.8, 13.6, 8.1))):
    KIT['rock_' + _r] = ('aztec_stairs/aztec_stairs_02_rock_' + _r, _lo, _hi)
TILES = [k for k in KIT if k.startswith('tile_')]
KIT_BOXES = []          # (gen 10) every relief tile put() placed: dict(o, yaw, sc, lo, hi), its model bounds in its own frame (mv_overlay
                        # leaks keep off them: the placer's footprint for these stock models is its 24-u default box, not the tile)
FERNS = [k for k in KIT if k.startswith('fern_')]
ROCKS = [k for k in KIT if k.startswith('rock_')]
ROOT_EDGES = [k for k in KIT if k.startswith('roots_edge_')]


def model(key):
    return AZ + KIT[key][0] + '.vmdl'


def bounds_table():
    """placer bounds of every kit model (mv_places.World.B.table is updated with these before anything is placed)"""
    return {model(k): (tuple(v[1]), tuple(v[2])) for k, v in KIT.items()}


# ---------------------------------------------------------------- frames and meshes
class Frame:
    """a wall run's frame: world = a + u t + n s (n points inside), z up"""
    def __init__(self, a, u, n):
        self.a = np.asarray(a, float); self.u = np.asarray(u, float); self.n = np.asarray(n, float)

    def w(self, t, s):
        return self.a + self.u * t + self.n * s

    def yaw_n(self, sign=1.0):
        """degrees of the direction sign * n (the face normal of the face at s = sign * T / 2)"""
        return math.degrees(math.atan2(self.n[1] * sign, self.n[0] * sign))

    def yaw_u(self):
        return math.degrees(math.atan2(self.u[1], self.u[0]))


def run_frame(run):
    a = np.array(run['a'], float); b = np.array(run['b'], float); u = (b - a) / np.linalg.norm(b - a)
    return Frame(a, u, np.array(run['inward'], float)), float(np.linalg.norm(b - a))


def fbox(F, t0, t1, s0, s1, z0, z1, mat=WALL, top=None):
    """a closed box in the frame (top: a smaller top rectangle (dt, ds) inset on each side: a frustum)"""
    it, is_ = top or (0.0, 0.0)
    loc = [(t0, s0, z0), (t1, s0, z0), (t1, s1, z0), (t0, s1, z0),
           (t0 + it, s0 + is_, z1), (t1 - it, s0 + is_, z1), (t1 - it, s1 - is_, z1), (t0 + it, s1 - is_, z1)]
    v = [tuple(F.w(t, s).tolist()) + (float(z),) for (t, s, z) in loc]
    f = [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]
    return P._finish(v, f, [mat] * 6)


def soft(F, t0, t1, s0, s1, z0, z1, mat=WALL, r=6.0, rt=5.0, taper=None, **kw):
    """(playtest 10: "very square walls persist") fbox with worn arrises; MV_WORN=0: fbox"""
    if not WN.ON: return fbox(F, t0, t1, s0, s1, z0, z1, mat, top=taper)
    return BV.bbox(F, t0, t1, s0, s1, z0, z1, mat, r=r, rt=rt, seg=2 if rt > 4.0 else 1, cseg=2 if r > 6.0 else 1, taper=taper, **kw)


# playtest 10 (skink52: the roof combs outside the temple "can be removed, and be temple only"): no crest on the gopuras and corner towers of
# the ring and the B court. MV_FENCES_WEST=1: as before
FENCES = os.environ.get('MV_FENCES_WEST', '0') != '0'


def face_mats(shape, F, inner, outer, top=WALL_RUIN, ends=WALL, bottom=TER.NODRAW):
    """materials by face normal: the face toward n (inside) `inner`, away `outer`, tops, ends along u, buried bottoms nodraw"""
    def rule(i, nrm):
        if nrm[2] > 0.7: return top
        if nrm[2] < -0.7: return bottom
        d = nrm[0] * F.n[0] + nrm[1] * F.n[1]
        if d > 0.7: return inner
        if d < -0.7: return outer
        return ends
    return P.materials(shape, rule)


def ground(x, y):
    return L.height(np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float)))


def gline(F, t0, t1, s, step=32.0):
    ts = np.linspace(t0, t1, max(2, int(abs(t1 - t0) / step) + 1))
    p = F.a[None] + F.u[None] * ts[:, None] + F.n[None] * s
    return ground(p[:, 0], p[:, 1])


STATS = dict(meshes=0, boxes=0, props=0, tris_lod0=0, skipped=0, clips=0)
_TRIS = {}


def add_mesh(W, shapes, paint=None, s01=None, **kw):
    if not shapes: return None
    sh = P.merge(*shapes) if len(shapes) > 1 else shapes[0]
    STATS['meshes'] += 1; STATS['boxes'] += len(shapes)
    with block_scale(s01=block_s01(sh) if s01 is None else s01, on=STONE_BLOCK_KHMER):   # round 6 V7: one block height (block_scale)
        return W.shape(sh, paint=paint, **BV.smooth_kw(W), **kw)   # smooth= only once World.shape takes it (mv_bevel hook)


def add_clip(W, shape):
    STATS['clips'] += 1
    v, f, m = shape
    return W.clip((v, f, [TER.CLIP] * len(f)))


# ov5 fix pass (review 5): every kit piece with a stone material group defaults to grey_wet, the group matching the world-mesh wall stone
# (hr_ancient_wall_stone_04_grey_wet); 'default' is the dry hr_aztec look. Roots, ferns and the dead tree have no such group.
NO_SKIN = ('roots_', 'fern_', 'dead_tree')
# overhaul 7 round 3c (gen 6 render budget: sun-shadow casters 1977 -> 2613, mostly round 2's kit stacks): the small kit units set on or
# into a wall / gopura body (pilaster and quoin units, cornice modules, coping caps, coping stones, ridge trims; each under ~150 u in
# its short axes) cast no sun shadow of their own: the body they dress casts the big one, theirs fell on that body's own shadow side or
# was a strip a few u deep. The crowns, combs, door frames and the rubble keep theirs. MV_KIT_SHADOWS=1: World.budget decides, as before.
KIT_SHADOWS = os.environ.get('MV_KIT_SHADOWS', '0') == '1'
# (coordinator: cornice modules, coping caps and ridge trims keep their sun shadow: their shadow line under a wall top reads the edge)
NO_SHADOW = ('pilaster_05', 'pilaster_06', 'quoin_02', 'quoin_03', 'top_128_01', 'top_128_02', 'top_128_03')
# perf A1(b) (PERF_REPORT 21 Dec 2026, kit builder): the list is not extended. The other small kit mv_khmer places is the cornice
# (style_a), the coping caps and the ridge trims (kept, above), the relief tiles and false windows on sunlit gopura faces (their
# carving reads through its own shadow), the root curtains, and the rubble and stones on the ground in play (contact shadows).
# The rubble edge strips are mv_ruins' (W.prop). disableshadows 1 also drops the piece from the lightmap bake (FGD: 'cast no
# shadows'); MV_KIT_SHADOW_MODE=3 ('Only Baked' in the FGD) would keep its baked shadow and still leave it out of the sun
# cascades: not tried in a compile, so the default stays 1 (round 3c as the coordinator set it).
NO_SHADOW_MODE = os.environ.get('MV_KIT_SHADOW_MODE', '1')


def default_skin(key, skin):
    return skin if skin is not None or key.startswith(NO_SKIN) else 'grey_wet'


def put(W, key, p, yaw, scale=1.0, ref=(0.5, 0.5, 0.0), solid='0', fade=None, skin=None, tag='wall', check=False, reg=True, pitch=0.0, roll=0.0):
    """a kit model whose bounds point `ref` (fractions of lo..hi per axis, in its own frame) lands on world point p, turned by yaw"""
    skin = default_skin(key, skin)
    lo, hi = KIT[key][1], KIT[key][2]
    sc = (float(scale),) * 3 if isinstance(scale, (int, float)) else tuple(float(v) for v in scale)
    lp = [(lo[i] + (hi[i] - lo[i]) * ref[i]) * sc[i] for i in range(3)]
    c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    ox = p[0] - (c * lp[0] - s_ * lp[1]); oy = p[1] - (s_ * lp[0] + c * lp[1]); oz = p[2] - lp[2]
    kw = {}
    if fade: kw.update(fademindist='%d' % int(fade * 0.8), fademaxdist='%d' % int(fade))
    if key in NO_SHADOW and not KIT_SHADOWS: kw.update(disableshadows=NO_SHADOW_MODE)   # round 3c (see NO_SHADOW)
    e = W.prop(None, float(ox), float(oy), float(oz), yaw, pitch=pitch, roll=roll, stock=model(key), scale=sc, solid=solid, tag=tag, check=check, reg=reg, ring_ok=True, **kw)
    if e is None:
        STATS['skipped'] += 1; return None
    if skin and SKINS:
        pr = e.attr('entity_properties')[2]
        if pr.attr('skin') is not None: pr.attr('skin')[2] = skin
    STATS['props'] += 1; _TRIS[key] = _TRIS.get(key, 0) + 1
    if key.startswith('tile_') and not pitch and not roll: KIT_BOXES.append(dict(o=(float(ox), float(oy), float(oz)), yaw=float(yaw), sc=sc, lo=lo, hi=hi))
    return e


def root_edge(W, key, p, yaw_n, scale):
    """(pt9) a root curtain on a face, p on its top edge, yaw_n the face's outward direction in degrees. The model's root line is its +y edge and the strands
    look along -y (mv_strips.py: measured on the compiled mesh), so +y goes INTO the wall. Until gen 11 it was turned -90 with its y minimum on the face: every
    root line stood 14-28 u out in the air. The bounds box is the same either way round. mv_strips.build fits it to the stone once every wall stands"""
    return put(W, key, p, yaw_n + 90.0, scale=scale, ref=(0.5, 1.0, 1.0))


QUOIN_SET = {'quoin_02': -1.0, 'quoin_03': -1.75}
QUOIN_REF = {k: ((QUOIN_SET[k] - KIT[k][1][0]) / (KIT[k][2][0] - KIT[k][1][0]), (QUOIN_SET[k] - KIT[k][1][1]) / (KIT[k][2][1] - KIT[k][1][1]), 0.0)
             for k in ('quoin_02', 'quoin_03')}         # model point (-1, -1): the carving stands 1-2 u proud of both faces
# W4 fix pass (review W4-R1): quoin_03's flat margins (model x / y -1) lay in the corner towers' faces (check_world 15: 20 coplanar pairs
# with the tower meshes, 125-704 u2 each); set at model point -1.75 they sit 1.1 u (x1.5) inside the faces, the carving still ~0.8 u proud


def quoin_yaw(a, b):
    """W1: yaw that turns a quoin's carved faces (local -x, -y) onto the outward normals a, b of a body corner (either order)"""
    d = (-a[0], -a[1]) if a[0] * b[1] - a[1] * b[0] > 0 else (-b[0], -b[1])        # R x = -a needs b = a turned +90 degrees
    return math.degrees(math.atan2(d[1], d[0]))


def quoin(W, key, p, z, a, b, sxy, sz, fade=None):
    """a quoin set into the body corner p (outward face normals a, b), its foot at z, scaled sxy across and sz up"""
    return put(W, key, (p[0], p[1], z), quoin_yaw(a, b), scale=(sxy, sxy, sz), ref=QUOIN_REF[key], fade=fade)


# overhaul 7 round 2 (audit offender 5: kit stretched in one axis, its stones stretched with it; de_ancient stacks its kit at native
# scale): stack units instead of stretching one. MV_KIT_STACK=0: the stretched single pieces as before.
STACK = os.environ.get('MV_KIT_STACK', '1') != '0'
MAX_STRETCH = 1.15          # the most one axis may differ from the others on a stacked unit
QUOIN_FADE = 6000           # fademaxdist of the stacked quoin units (single-LOD, 1.7-2 k triangles each)
STACK_OVERLAP = 1.0         # u each unit runs into the next (check_world 15: no coplanar end faces between stacked pieces)


def stack_plan(total, unit, across=1.0, overlap=STACK_OVERLAP):
    """(n, sz, sxy): n units of native height `unit`, each scaled sz up and sxy across, their pitch unit * sz - overlap, n of them
    covering `total` exactly (the old stretched height). sz is chosen near `across` (n by rounding in log scale); sxy = across
    pulled to within MAX_STRETCH of sz (stones stay square)"""
    best = None
    for k in range(1, 12):
        sz = (total + overlap * (k - 1)) / (k * unit)
        d = abs(math.log(sz / across))
        if best is None or d < best[0]: best = (d, k, sz)
    _, n, sz = best
    sxy = min(max(across, sz / MAX_STRETCH), sz * MAX_STRETCH)
    return n, sz, sxy


def quoin_stack(W, p, z, a, b, sxy, total, keys=('quoin_02', 'quoin_03'), first=0):
    """W3 quoin at native proportions: 178-u units (corner_180_02 / _03 alternating, so the carving does not repeat) from z up to
    z + total, each within MAX_STRETCH of square (the old single piece was stretched 2.35-3.1x in z). -> pieces placed"""
    if not STACK:
        k0 = keys[first % len(keys)]
        return [quoin(W, k0, p, z, a, b, sxy, max(1.0, total / (KIT[k0][2][2] - KIT[k0][1][2])))]
    unit = sum(KIT[k][2][2] - KIT[k][1][2] for k in keys) / len(keys)
    n, sz, sxy_ = stack_plan(total, unit, sxy)
    out = []; zc = z
    for i in range(n):
        k = keys[(first + i) % len(keys)]; hk = KIT[k][2][2] - KIT[k][1][2]
        szk = sz * unit / hk if i < n - 1 else max(0.5, (z + total - zc) / hk)     # the top unit closes the stack exactly
        e = quoin(W, k, p, zc, a, b, sxy_, szk, fade=QUOIN_FADE)       # (1 LOD: the stack fades as one, far past the courts)
        if e is not None: out.append(e)
        zc += hk * szk - STACK_OVERLAP
    STATS['quoin_units'] = STATS.get('quoin_units', 0) + n
    return out


# overhaul 7 round 3c (gen 6 check_world 12: 86 of 166 pilaster_05 fillers under 80 % supported, worst 0.08; check_world 11: 95
# pilaster_06 units showing their insides from below): round 2 hung pilaster_06 shafts from ztop with pilaster_05 fillers under them. A 05
# stood on another 05 (check 12 never counts a copy of the same model as support), and both models are open-backed U shells with an open
# foot: an upper 06's foot ring (19.1 u deep from its back, 54.3 wide at 1:1) is wider than the head of the 06 under it (18.2 deep, 53.2
# wide 3 u under its top), so its open foot and the inside of its front plate showed up the face from the court floor; a 05 between two
# 06s showed the same (tried in round 3c: 152 of 211 seen from below). Now the stack is pilaster_06 shafts only, hung from ztop as before,
# each unit TAPERED inside the one under it: width x PIL_TAPER[0] and depth x PIL_TAPER[1] per unit going up (6 u under its head the 06
# body is 0.983 of its foot ring wide and 0.961 deep), each unit's foot sunk PIL_SINK into the head under it, so every foot ring stands
# inside the silhouette of the unit below (seen from under, the open foot is covered) and every head is covered by the foot over it (seen
# from above). The bottom unit's foot is in the ground, the top one's head under the world-mesh capital (h + 8 .. h + 34: the top unit's
# front stays inside it). The bottom unit 1.1 wide, mean depth PIL_DEPTH, one z scale within MAX_STRETCH of every unit's x and y; the
# foot goes down to the planned foot (g - 6), or up to 0.7 of a unit further into the ground when no count of units fits, so the top
# and the height above ground are unchanged. One pilaster_05 is kept, as the BASE block: its open foot in the ground, the bottom shaft's
# foot sunk into its closed head. (Without it the bottom shaft's back stood in the footing, whose box overlaps the buttress's: check 12's
# inside test counts crossings per mesh, an even count in two overlapping boxes, and failed 19 bottom shafts at 0.71-0.79.)
# MV_PIL_TAPER=0: round 2's stack.
PIL_TAPER_ON = os.environ.get('MV_PIL_TAPER', '1') != '0'
PIL_TAPER = (0.975, 0.95)          # per unit going up: width, depth
PIL_SINK = 6.0                     # u each unit's foot runs into the head under it
PIL_DEPTH = 1.03                   # mean depth scale (round 2: 1.0)
PIL_BASE = 1.15                    # the base block's width / depth scale: its head covers the bottom shaft's foot ring (x 1.1, y <= 1.14)
PIL_BASE_Z = (1.3, 1.25, 1.2, 1.15, 1.1, 1.05, 1.0)    # its z scales, tallest first (within MAX_STRETCH of 1.15)
PIL_TOP = 8.0                      # u the top unit's head runs up into the capital (ztop - 2 .. ztop + 12): its moulding, open
                                   # along the top, was seen from under at a grazing angle (round 3c)


def pilaster_plan(total, u6=133.8):
    """-> (scales bottom first [(sx, sy, sz)], ext): k tapered pilaster_06 units covering `total` from the top down (ext u more of the
    bottom unit buried), or None when no k fits"""
    best = None
    for k in range(1, 8):
        mid = (k - 1) / 2.0
        # (the bottom unit at round 2's 1.1 wide, narrower going up: wider, its back corners left the buttress's rounded edges, check 12)
        sxy = [(1.1 * PIL_TAPER[0] ** i, PIL_DEPTH * PIL_TAPER[1] ** (i - mid)) for i in range(k)]
        lo = max(max(a, b) for a, b in sxy) / MAX_STRETCH; hi = min(min(a, b) for a, b in sxy) * MAX_STRETCH
        if lo > hi or max(a / b for a, b in sxy) > MAX_STRETCH or sxy[-1][1] * 19.5 > 22.0: continue     # (the top unit's front under the capital)
        sz = (total + PIL_SINK * (k - 1)) / (u6 * k)
        if sz > hi: continue
        ext = 0.0
        if sz < lo:
            sz = lo; ext = u6 * k * sz - PIL_SINK * (k - 1) - total
            if ext > 0.7 * u6 * sz: continue
        d = abs(math.log(sz / 1.05)) + 0.01 * k + ext / 400.0
        if best is None or d < best[0]: best = (d, [(a, b, sz) for a, b in sxy], ext)
    return None if best is None else best[1:]


def pilaster_stack(W, F, tc, sd, h, ztop, total, yaw, skin):
    """the buttress pilaster: pilaster_06 shafts hung from ztop down to the ground, each tapered into the one under it (round 3c; round
    2: 06 units with 05 fillers under them, one (1.1, 1.0, sz) scale; before: one pilaster_06 stretched 3.8-4.6x in z)"""
    p = F.w(tc, sd * (h + 12.0))
    if not STACK:
        return put(W, 'pilaster_06', (p[0], p[1], ztop), yaw, scale=(1.1, 1.0, total / 133.8), ref=(0.5, 1.0, 1.0), fade=3000, skin=skin)
    u6, u5 = 133.8, 28.5
    plan = None
    if PIL_TAPER_ON:
        # the base block: a pilaster_05 (closed head, its open foot in the ground) from the planned foot, the shafts' foot sunk into its
        # head: its z scale (PIL_BASE_Z) taken so the shafts need no extra burial where one fits, else the tallest
        for bz in PIL_BASE_Z:
            pl = pilaster_plan(total + PIL_TOP - u5 * bz + PIL_SINK, u6)
            if pl is not None and (plan is None or (pl[1] < 0.5 and plan[2][1] >= 0.5)): plan = (bz, pl[0], pl)
            if plan is not None and plan[2][1] < 0.5: break
    if plan is not None:
        bz, scs, (_, ext) = plan
        zc = ztop + PIL_TOP; e0 = None
        for sc_ in reversed(scs):                                   # top first: its head at ztop under the capital
            e = put(W, 'pilaster_06', (p[0], p[1], zc), yaw, scale=sc_, ref=(0.5, 1.0, 1.0), fade=3000, skin=skin)
            e0 = e0 or e
            zc -= u6 * sc_[2] - PIL_SINK
        # (its head 0.968 of the shaft's foot ring wide and 0.978 deep at 1:1: 4 % over the bottom shaft's scale, at least PIL_BASE)
        bxy = (max(PIL_BASE, scs[0][0] * 1.04), max(PIL_BASE, scs[0][1] * 1.04))
        put(W, 'pilaster_05', (p[0], p[1], ztop - total), yaw, scale=(bxy[0], bxy[1], max(bz, max(bxy) / MAX_STRETCH)), ref=(0.5, 1.0, 0.0), fade=3000, skin=skin)
        # fix round 23 Dec: a stone core up the inside of the stack. The shafts are open shells; close under the wall, looking up past the
        # buttress's edge, 32 of 305 showed a hole at a joint with the sky in it (check_world 11). The core stands 3 u inside the thinnest shaft
        if os.environ.get('MV_PIL_CORE', '1') != '0':
            hx_ = 23.0 * min(q[0] for q in scs); d_ = 12.0 * min(q[1] for q in scs); a_, b_ = sorted((sd * (h + 7.0), sd * (h + 12.0 + d_)))
            add_mesh(W, [fbox(F, tc - hx_, tc + hx_, a_, b_, ztop - total + 3.0, ztop + 3.0, WALL)]); STATS['pilaster_cores'] = STATS.get('pilaster_cores', 0) + 1
        STATS['pilaster_units'] = STATS.get('pilaster_units', 0) + len(scs) + 1
        STATS['pilaster_buried_max'] = max(STATS.get('pilaster_buried_max', 0.0), round(ext, 1))
        return e0
    STATS['pilaster_round2'] = STATS.get('pilaster_round2', 0) + 1
    best = None                                                     # (n6, n5) whose common z scale is nearest the 1.1 across
    for n6 in range(0, int(total // u6) + 2):
        for n5 in range(0, 9):
            k = n6 + n5
            if k == 0: continue
            sz_ = (total + STACK_OVERLAP * (k - 1)) / (n6 * u6 + n5 * u5)
            d = abs(math.log(sz_ / 1.1)) + 0.01 * k                 # fewer pieces on a tie (triangles)
            if best is None or d < best[0]: best = (d, n6, n5, sz_)
    _, n6, n5, sz = best
    units = ['pilaster_06'] * n6 + ['pilaster_05'] * n5
    zc = ztop; e0 = None
    for i, k in enumerate(units):
        hk = (u6 if k == 'pilaster_06' else u5)
        e = put(W, k, (p[0], p[1], zc), yaw, scale=(1.1, 1.0, sz), ref=(0.5, 1.0, 1.0), fade=3000, skin=skin)
        e0 = e0 or e
        zc -= hk * sz - STACK_OVERLAP
    STATS['pilaster_units'] = STATS.get('pilaster_units', 0) + len(units)
    return e0


def crown_yz(sx):
    """round 2: the crown frieze's depth / height scale for a length scale sx: within MAX_STRETCH of it (1.0 when STACK is off)"""
    return max(1.0, sx / MAX_STRETCH) if STACK else 1.0


def crown_skin():
    return 'blend_grey_moss_topmoss_wet' if TOPMOSS else None


# perf A7 (PERF_REPORT 21 Dec 2026): a lightmapped prop compiles as its own unique mesh with its own lightmap charts (the deployed
# map's 268 per-instance 'nomerge' hr_ancient_stair_02 objects are stair rocks); a probe-lit one shares the model's mesh and instances.
# The loose ground stones put_ground sets (stair rocks, loose_rock_11; also mv_ruins' through this function) under PROBE_MAX u in
# their largest scaled axis are probe-lit (bakelighting 0), as mv_places.probed() already does for every prop under 40 u. The sun is
# Stationary (dynamic direct light), so the stone keeps its direct light; it still casts into the bake (disableshadows unchanged).
# Pieces set on or into a wall body (pilasters, quoins, tiles, cornices) stay lightmapped: next to the lightmapped wall a probe-lit
# piece could read differently up close. MV_KIT_PROBE_SMALL=0: every ground stone baked as before; MV_KIT_PROBE_MAX: the size limit.
PROBE_SMALL = os.environ.get('MV_KIT_PROBE_SMALL', '1') != '0'
PROBE_MAX = float(os.environ.get('MV_KIT_PROBE_MAX', '64'))
PROBE_KEYS = set(ROCKS) | {'loose_rock_11'}


def put_ground(W, key, x, y, yaw, scale=1.0, solid='6', fade=None, skin=None, pitch=0.0, roll=0.0, sink=0.0):
    """ground dressing: on the lowest ground under its footprint (never floats), skipped when it touches anything recorded"""
    if key in ROCKS + ['collapsed_edge', 'collapsed_pile', 'rubble_loose', 'loose_rock_11'] and bool(L.in_paddies(x, y)): return None      # playtest 9: no fallen masonry in a rice paddy or on its bunds
    if skin is None:                      # overhaul 7 V2: on the ground a kit stone grows moss (its moss skin), not the bare grey_wet
        import mv_moss
        skin = mv_moss.ground_skin('models/props/de_aztec/hr_aztec/' + KIT[key][0] + '.vmdl', None) if key in KIT else None
    skin = default_skin(key, skin)
    kw = {}
    if fade: kw.update(fademindist='%d' % int(fade * 0.8), fademaxdist='%d' % int(fade))
    lo = KIT[key][1]
    e = W.prop(None, float(x), float(y), None, yaw, pitch=pitch, roll=roll, stock=model(key), scale=scale, solid=solid, check=True, fit='min',
               dz=-lo[2] * (scale if isinstance(scale, (int, float)) else scale[2]) - sink, pad=2.0, _quiet=True, ring_ok=True, tag=('rock' if key in ROCKS or key.startswith(('loose_rock', 'rubble', 'collapsed')) else 'wallfoot'), **kw)
    # (integration: not 'wall', so check_play 6 still tests it for floating / hanging; stones and rubble set into the ground are 'rock',
    # which the buried test allows, like the boulders elsewhere)
    if e is None:
        STATS['skipped'] += 1; return None
    if skin and SKINS:
        pr = e.attr('entity_properties')[2]
        if pr.attr('skin') is not None: pr.attr('skin')[2] = skin
    if PROBE_SMALL and key in PROBE_KEYS:                                                # perf A7 (see PROBE_SMALL)
        sc3 = (float(scale),) * 3 if isinstance(scale, (int, float)) else tuple(float(v) for v in scale)
        hi = KIT[key][2]
        if max((hi[i] - lo[i]) * abs(sc3[i]) for i in range(3)) < PROBE_MAX:
            pr = e.attr('entity_properties')[2]
            if pr.attr('bakelighting') is not None and pr.attr('bakelighting')[2] != '0':
                pr.attr('bakelighting')[2] = '0'; STATS['probe_small'] = STATS.get('probe_small', 0) + 1
    STATS['props'] += 1; _TRIS[key] = _TRIS.get(key, 0) + 1
    return e


def reg_box(W, F, t0, t1, s0, s1, z0, z1, name):
    """the placer footprint of a wall piece (so trees and dressing placed later keep off it)"""
    c = F.w((t0 + t1) / 2, (s0 + s1) / 2)
    W.PL.add(dict(c=(float(c[0]), float(c[1])), h=((t1 - t0) / 2, abs(s1 - s0) / 2), a=math.atan2(F.u[1], F.u[0]), z=(z0, z1), model='wall/%s.vmdl' % name))


# ---------------------------------------------------------------- W3: the wall grammar
# Overhaul 6 W3 (Playtest 7: "temple and walls are good but they are quite blocky at times ... lean into using stones and making walls
# have depth like on shoots and ancient"). Measured first (out/ov6/w3/ref: study.py, depth maps of 8 stock wall faces, 4 ar_shoots + 4
# de_ancient, on a 4-u grid): their faces are built from a plinth course 5-6 u proud, modules about 116 u wide (median, ar_shoots and
# de_ancient alike), piers / pilasters 16-24 u wide standing 8-16 u proud and broad projections 112-240 u wide, recessed panels 8-24 u
# deep (a quarter to three quarters of a face), a top band (cornice / frieze) 8-32 u proud and unbroken over the piers, tops that range
# 112-444 u on the ruined faces (broken top courses), and rubble, stair rock and fallen courses at the foot (2-26 % of the foot band).
# The grammar below builds the same depth into our world-mesh walls:
#   wall  = footing + plinth course (+12, chamfered) + body modules + top band (flush) with the string course and cornice + cap
#   body  = panels between the buttress lines (every ~180-256 u); each panel takes a template: field (0), proud (+8), pier (a +8 pier
#           in a 0 field), stepped (-8 / 0 / -8) or a framed recess (16-u stiles at 0, the panel -16); every 3rd panel is a recess
#           (near the gates every 2nd: a formal rhythm); buttresses +18; the false window of a court bay gets its own framed bay
#           (piers +8 either side, no buttress and no string course across the window)
#   cap   = whole (coping, cornice), broken (the coping gone over 128-256 u and the top stepped down 24 + 16-40 u, no cornice on that
#           bay, a rubble skirt at its foot) or missing (no coping: the top band is the top); never within reach of a gate
# The core is set RECESS u back on every face that carries modules, so a recess is a real 16-u setback, not a decal.
RECESS = 16.0
OFFS = dict(field=0.0, proud=8.0, shallow=-8.0, recess=-RECESS, pier=12.0)
MODULE = 116.0              # W3 fix: the reference module (median of the 8 measured faces)
BUTT = 18.0                 # buttress depth (W3: was 16, coplanar with the footing's face where they met)
BASE_OUT, BASE_H = 12.0, 24.0
GR = {}                     # (run name, bay t0 rounded) -> dict(cap, top(t), coping(t), mods {sd: [(ta, tb, off)]}, butt {sd: [tc]}, win {sd: tc})
GR_STATS = dict(panels=0, recess=0, proud=0, pier=0, stepped=0, field=0, broken=0, missing=0, windows=0, skirt=0, foot=0)


def _templ(kind, pa, pb):
    lp = pb - pa
    if kind == 'recess' and lp >= 72.0:
        return [(pa, pa + 16.0, 0.0), (pa + 16.0, pb - 16.0, OFFS['recess']), (pb - 16.0, pb, 0.0)]
    if kind == 'pier' and lp >= 96.0:
        # W3 fix (review W3-R4): piers 24 u wide, +12, one per ~116-u module (the reference's rhythm), not one 40-96 u slab per panel
        k = max(1, int(round(lp / MODULE))); out = []; a = pa
        for j in range(k):
            c = pa + lp * (j + 0.5) / k
            out += [(a, c - 12.0, 0.0), (c - 12.0, c + 12.0, OFFS['pier'])]; a = c + 12.0
        return out + [(a, pb, 0.0)]
    if kind == 'stepped' and lp >= 96.0:
        k = lp * 0.3
        return [(pa, pa + k, OFFS['shallow']), (pa + k, pb - k, 0.0), (pb - k, pb, OFFS['shallow'])]
    if kind == 'proud':
        return [(pa, pb, OFFS['proud'])]
    return [(pa, pb, 0.0)]


def _merge(mods):
    out = []
    for m in sorted(mods):
        if m[1] - m[0] < 0.5: continue
        if out and abs(out[-1][2] - m[2]) < 0.1 and abs(out[-1][1] - m[0]) < 0.5: out[-1] = (out[-1][0], m[1], m[2])
        else: out.append(m)
    return out


def butt_lines(t0, t1):
    """the buttress centres of a bay (as before W3: every ~256 u, clear of the bay ends)"""
    nb = int((t1 - t0 - 96.0) // 256.0)
    return [t0 + 48.0 + (t1 - t0 - 96.0) * (j + 0.5) / (nb + 1) for j in range(nb + 1)]


def bay_grammar(run, bay, sd, rx, counter, window=None, formal=False, lim=None):
    """-> (modules [(ta, tb, offset)] covering the bay on face sd, buttress centres, window centre or None). lim (ta, tb): the part of
    the run clear of the corner towers at its ends; outside it the face stays plain (no buttress, pilaster, window or panel set into a
    tower: check_world 12 found pilasters and false windows half inside the court's corner towers)"""
    t0, t1 = bay[0], bay[1]
    bl = butt_lines(t0, t1)
    if lim is not None:
        bl = [tc for tc in bl if lim[0] + 34.0 <= tc <= lim[1] - 34.0]
        if window is not None and not (lim[0] + 117.0 <= window <= lim[1] - 117.0): window = None
        pre = [(t0, min(t1, lim[0]), 'strip')] if t0 < lim[0] else []
        post = [(max(t0, lim[1]), t1, 'strip')] if t1 > lim[1] else []
        t0c, t1c = max(t0, lim[0]), min(t1, lim[1])
        if t1c - t0c < 64.0:
            return [(t0, t1, 0.0)], [], None
    else:
        pre, post = [], []; t0c, t1c = t0, t1
    pieces = list(pre) + list(post)                          # (pa, pb, kind)
    if window is not None:
        tw = window
        bl = [tc for tc in bl if abs(tc - tw) > 77.0 + 34.0 + 40.0]
        pieces += [(tw - 117.0, tw - 85.0, 'proudfix'), (tw - 85.0, tw + 85.0, 'win'), (tw + 85.0, tw + 117.0, 'proudfix')]
        segs = [(t0c, tw - 117.0), (tw + 117.0, t1c)]
    else:
        segs = [(t0c, t1c)]
    for (sa, sb) in segs:
        cuts = [sa] + [v for tc in bl if sa + 34.0 < tc < sb - 34.0 for v in (tc - 34.0, tc + 34.0)] + [sb]
        for k in range(0, len(cuts), 2):
            pa, pb = cuts[k], cuts[k + 1]
            if pb - pa < 1.0: continue
            # the bay ends meet gopuras, towers, breaches and the next bay: a 32-u plain strip there, the rest of the panel takes a template
            if abs(pa - t0c) < 1.0 and pb - pa > 96.0: pieces.append((pa, pa + 32.0, 'strip')); pa += 32.0
            if abs(pb - t1c) < 1.0 and pb - pa > 96.0: pieces.append((pb - 32.0, pb, 'strip')); pb -= 32.0
            if pb - pa < 64.0: pieces.append((pa, pb, 'strip')); continue
            counter[0] += 1
            if formal: kind = 'recess' if counter[0] % 2 == 0 else 'field'
            elif counter[0] % 3 == 0: kind = 'recess'
            else: kind = ('field', 'proud', 'pier', 'stepped', 'recess')[int(np.searchsorted(np.cumsum([0.2, 0.15, 0.25, 0.2, 0.2]), rx.rand()))]
            pieces.append((pa, pb, kind))
        for tc in bl:
            if sa + 34.0 < tc < sb - 34.0: pieces.append((tc - 34.0, tc + 34.0, 'butt'))
    mods = []
    for (pa, pb, kind) in pieces:
        if kind == 'butt': mods.append((pa, pb, 0.0)); continue
        if kind in ('win', 'strip'): mods.append((pa, pb, 0.0)); continue
        if kind == 'proudfix': mods.append((pa, pb, OFFS['proud'])); continue
        GR_STATS['panels'] += 1; GR_STATS[kind] += 1
        mods += _templ(kind, pa, pb)
    return _merge(mods), sorted(tc for tc in bl if any(abs(tc - (p[0] + p[1]) / 2) < 1 for p in pieces if p[2] == 'butt')), window


def crest_bays(run, bays):
    """the bays the eroded crest goes on (ring_1 / ring_4): their cap stays whole"""
    if run['kind'] != 'ring' or run['name'] not in ('ring_1', 'ring_4'): return set()
    cand = [b for b in bays if b[1] - b[0] > 300 and not _near_gate(run, (b[0] + b[1]) / 2, 600.0)]
    return {round(b[0]) for b in cand[len(cand) // 3: len(cand) // 3 + 1] + cand[2 * len(cand) // 3: 2 * len(cand) // 3 + 1]}


def gr_of(run, t):
    """the grammar record of the bay of run at t, or None"""
    for (nm, k), g in GR.items():
        if nm == run['name'] and g['t0'] - 0.5 <= t <= g['t1'] + 0.5: return g
    return None


# ---------------------------------------------------------------- wall runs
R7_MOSS = os.environ.get('MV_WALL_R7', '1') != '0'


def moss_field(p):
    """round 7 D: moss in 500-u fields that ignore the bays (up to 0.24 more in a field, 0.15 less between them), so one stretch of wall is
    greener and the next is bare stone; the bay paint alone repeats the same band on every bay"""
    a = BV._fbm(p[0] / 520.0, p[1] / 520.0, p[2] / 400.0, 7711, 2)
    return max(-0.15, min(0.24, 0.9 * a - 0.05))


def wall_run(W, run, rng):
    """the bays of one run, built by the W3 grammar (above): footing, plinth course, the core set back on the faces with modules, body
    modules, buttresses (both faces of the court, the ring's inner face; the ring's outer face is plain: helicopters and the skybox
    only), string courses, the top band, the cap (whole / broken / missing), a gallery ridge on the ring; dressing along it. -> the bays"""
    F, l_ = run_frame(run); T, H = run['T'], run['H']; h = T / 2; ring = run['kind'] == 'ring'
    bays = L.wall_bays(run['a'], run['b'], H, T, run['gaps'], ext=run['ext'])
    outer = WALL_RUIN if ring else WALL_MOSS
    gfaces = (1,) if ring else (1, -1)                          # faces that carry the grammar
    rx = np.random.RandomState((zlib.crc32((run['name'] + ':w3').encode())) % (2 ** 31))     # own stream: the dressing's draws are unchanged
    near = 512.0 if ring else 768.0
    keep_whole = crest_bays(run, bays)
    counter = {1: [0], -1: [0]}
    hs_t = T / 2 + (96.0 if H > 500 else 64.0)                 # the corner towers' half size (corner_tower), turned on the ring's bisectors
    lim = (hs_t * (1.42 if ring else 1.0) + 24.0, l_ - hs_t * (1.42 if ring else 1.0) - 24.0)
    for (t0, t1, zb, zt) in bays:
        g_lo = zb + L.WALL_FOOT
        zm = zt - H * 0.55                                    # the two courses meet here (the moss fades out by it)
        # W3 fix (review W3-R3): the modules run up to just under the thin course (was zt - 160, the buttress tops): an 80-u band (court;
        # 104 on the ring) is left for the cornice and the coping, so the panels read over the whole height seen from the ground
        zmod = zt - 24.0 - (104.0 if ring else 80.0)
        mid = (t0 + t1) / 2
        formal = bool(_near_gate(run, mid, near))
        # ---- cap: whole / broken / missing
        r_ = rx.rand()
        if formal or round(t0) in keep_whole or t1 - t0 < 300.0: cap = 'whole'
        # playtest 10 (skink52 at (5592, -2219, 975): "some of the OUTER OUTER wall don't have the smooth angled, mossy top"): on a third of
        # the ring's bays the cap was missing or broken, and with it the sloped roof. No bay goes without it now, and a notch carries it too
        elif ring: cap = 'broken' if r_ < 0.22 else ('missing' if r_ < 0.32 and not WN.ON else 'whole')     # W3 fix (W3-R4): missing fired nowhere
        else: cap = 'broken' if r_ < 0.2 else ('missing' if r_ < 0.35 else 'whole')
        steps = []                                            # (ta, tb, top of the body there, coping?)
        if cap == 'broken':
            w = rx.uniform(128.0, min(256.0, t1 - t0 - 160.0)); ta = rx.uniform(t0 + 80.0, t1 - 80.0 - w); tb = ta + w
            # W3 fix (review W3-R4): the notch drops 64-144 u (was 40-64; the reference's ruined tops range 112-444 u over a face)
            d = 24.0 + rx.uniform(40.0, 120.0); s1 = rx.uniform(24.0, 44.0); s2 = rx.uniform(24.0, 44.0)
            steps = [(t0, ta, zt - 24.0, True), (ta, ta + s1, zt - 24.0, False), (ta + s1, tb - s2, zt - 24.0 - (d - 24.0), False),
                     (tb - s2, tb, zt - 24.0 - (d - 24.0) * 0.45, False), (tb, t1, zt - 24.0, True)]
            if ring and WN.ON: steps = [(a_, b_, z_, True) for (a_, b_, z_, c_) in steps]
            GR_STATS['broken'] += 1
        elif cap == 'missing':
            steps = [(t0, t1, zt - 24.0, False)]; GR_STATS['missing'] += 1
        else:
            steps = [(t0, t1, zt - 24.0, True)]
        # ---- the window bays (court, both faces drawn apart)
        win = {}
        for sd in gfaces:
            if not ring and t1 - t0 > 300.0 and rx.rand() < 0.75:
                win[sd] = mid + rx.uniform(-24.0, 24.0); GR_STATS['windows'] += 1
        mods, butt = {}, {}
        for sd in gfaces:
            mods[sd], butt[sd], w_ = bay_grammar(run, (t0, t1), sd, rx, counter[sd], window=win.get(sd), formal=formal, lim=lim)
            if w_ is None and sd in win: del win[sd]; GR_STATS['windows'] -= 1
        if ring:
            butt[-1] = [tc for tc in butt_lines(t0, t1) if lim[0] + 34.0 <= tc <= lim[1] - 34.0]   # the ring's outer face: plain buttresses
        sh = []
        # footing in 128-u steps that follow the ground (its top 40 u over the lowest ground under each step), the plinth course on it
        k = max(1, int(math.ceil((t1 - t0) / 128.0)))
        for j in range(k):
            a_, b_ = t0 + (t1 - t0) * j / k, t0 + (t1 - t0) * (j + 1) / k
            gl = float(min(gline(F, a_, b_, -h - 16).min(), gline(F, a_, b_, h + 16).min()))
            sh.append(BV.bbox(F, a_, b_, -h - 16, h + 16, zb, gl + 40.0, WALL_RUIN_MOSS, r=0.0, rt=4.5, free=(False, False, True, True)) if WN.ON else
                      fbox(F, a_, b_, -h - 16, h + 16, zb, gl + 40.0, WALL_RUIN_MOSS))      # (playtest 10) its long top edges rolled
            # (overhaul 7) the plinth course's long arrises rolled 3 u (its ends butt the next step's course: kept square)
            sh.append(BV.bbox(F, a_, b_, -h - BASE_OUT, h + BASE_OUT, gl + 39.0, gl + 40.0 + BASE_H, WALL_RUIN_MOSS, taper=(0.0, 5.0),
                              r=0.0, rt=3.0, free=(False, False, True, True)))
        # the core: set back RECESS on the faces with modules
        c_lo = -h + (RECESS if -1 in gfaces else 0.0); c_hi = h - (RECESS if 1 in gfaces else 0.0)
        for (ta, tb, top, cop) in steps:
            sh.append(fbox(F, ta, tb, c_lo, c_hi, zb + 1.0, zm))
            sh.append(fbox(F, ta, tb, c_lo, c_hi, zm, top))
            for sd in gfaces:                                 # the top band, flush with the old face (the cornice and curtains hang on it)
                a_, b_ = sorted((sd * (h - RECESS), sd * h))
                sh.append(fbox(F, ta, tb, a_, b_, min(zmod, top - 24.0), top))
            if not cop and WN.ON:                             # playtest 10: a ruined top is loose courses, not a box's edge
                sh += WN.slabs(F, ta, tb, -h - 1.0, h + 1.0, top + 3.0, 13.0, WALL_MOSS, 'top ' + run['name'], ln=48.0, wd=70.0, out=0.0, lift=13.0, r=7.0, rt=4.0)
            if cop:
                # coping (overhaul 7: rounded 5 u over two steps on its long arrises, its corners rounded, so the wall top is a worn
                # stone edge instead of a 90-deg box arris; the ends are kept free: each step's coping reads as its own stone)
                # round 3 (check_world 15b crack court_w [-1400, 1256, 303]): the rolled coping's end face cannot be nudged by
                # World.unfight (its corner rolls would bend), so unfight pushed the core's end face under it 0.75 u back instead and
                # opened a slit through the wall at the bay joint. The coping's ends now flare COPING_LAP u out at the top (a negative
                # taper along t: its foot stays on ta / tb, so the two bays' coping soffits never overlap): the end face leans ~2 deg,
                # off the core's end plane (nothing for unfight to pair it with), and the two copings cross at the joint (no slit;
                # the rolled groove still shows)
                lap = COPING_LAP if BV.ON else 0.0
                sh.append(BV.bbox(F, ta, tb, -h - 12, h + 12, top, top + 24.0, WALL_RUIN, r=4.0, rt=5.0, seg=2,
                                  taper=(-lap, 0.0) if lap else None,
                                  rng=np.random.RandomState(int(ta * 7 + tb * 13 + top) % (2 ** 31))))
                if ring: sh.append(fbox(F, ta, tb, -h + 6, h - 6, top + 24.0, top + 64.0, ROOF, top=(0.0, h - 10.0)))   # gallery roof ridge
        # body modules
        def mod_spans(ta, tb):                                # W3 fix: a module under a deep notch stops 24 u under the notch's floor
            out = []
            for (sa, sb, top, cop) in steps:
                a, b = max(ta, sa), min(tb, sb)
                if b - a > 0.5: out.append((a, b, min(zmod, top - 24.0)))
            return out
        for sd in gfaces:
            for (ta, tb, off) in mods[sd]:
                if off <= -RECESS + 0.1: continue
                a_, b_ = sorted((sd * (h - RECESS), sd * (h + off)))
                for (ma, mb, z1) in mod_spans(ta, tb):
                    sh.append(fbox(F, ma, mb, a_, b_, zb + 1.0, z1))
        zs = g_lo + H * 0.45                                                                # string course
        zs2 = zt - 24.0 - (96.0 if ring else 72.0)                                          # ov5 fix pass: a second, thinner course under the coping
        for sd in (-1, 1):
            if sd in gfaces and zs + 20.0 < min(zmod, min(st[2] for st in steps) - 24.0):
                # the string course wraps every module 8 u proud of its face (none across a window)
                for (ta, tb, off) in mods[sd]:
                    if sd in win and ta >= win[sd] - 85.5 and tb <= win[sd] + 85.5: continue
                    a_, b_ = sorted((sd * (h + off), sd * (h + off + 8.0)))
                    # (overhaul 7) the string course's outer top arris rolled 3 u; the face against the wall stays square
                    sh.append(BV.bbox(F, ta, tb, a_, b_, zs, zs + 20.0, WALL_RUIN, r=0.0, rt=3.0, free=(False, False, sd < 0, sd > 0)))
            elif sd not in gfaces:
                sh.append(BV.bbox(F, t0, t1, sd * h, sd * (h + 8), zs, zs + 20.0, WALL_RUIN, r=0.0, rt=3.0, free=(False, False, False, True)) if sd > 0 else
                          BV.bbox(F, t0, t1, -h - 8, -h, zs, zs + 20.0, WALL_RUIN, r=0.0, rt=3.0, free=(False, False, True, False)))
            if zs2 > zs + 80.0:
                for (ta, tb, top, cop) in steps:
                    if zs2 + 14.0 > top - 2.0: continue
                    sh.append(fbox(F, ta, tb, sd * h, sd * (h + 6), zs2, zs2 + 14.0, WALL_RUIN) if sd > 0 else fbox(F, ta, tb, -h - 6, -h, zs2, zs2 + 14.0, WALL_RUIN))
        # buttresses on their lines, both faces (the ring's outer face too), clear of the bay ends
        for sd in (-1, 1):
            for tc in butt.get(sd, []):
                s0, s1 = (h, h + BUTT) if sd > 0 else (-h - BUTT, -h)
                # W1: 68 u wide (was 48): the pilaster_06 on every 2nd one is 61 u wide (x1.1) and open at the back
                sh.append(BV.bbox(F, tc - 34.0, tc + 34.0, s0, s1, zb + 1.0, zt - 160.0, WALL, r=5.0, rt=8.0, free=(True, True, sd < 0, sd > 0)) if WN.ON else
                          fbox(F, tc - 34.0, tc + 34.0, s0, s1, zb + 1.0, zt - 160.0))      # (playtest 10) worn arrises
        sh = [face_mats(x, F, WALL_MOSS, outer) if x[2][0] in (WALL,) else x for x in sh]
        zt_, zb_, zm_ = zt, zb, zm
        sd_ = zlib.crc32(run['name'].encode()) % 997
        def paint(p, zb_=zb_, zm_=zm_, zt_=zt_):
            z = p[2]
            if z <= zb_ + 2.0: return 1.0
            if not BV.ON: return 0.45 if z <= zm_ + 1.0 else 0.0
            # (overhaul 7 texture pass, the audit: one flat 0.45 band per bay read as a painted stripe) noise round the old band, fading
            # up the wall: about 0.15-0.75 low, 0-0.35 high, more on the copings (the top 30 u)
            nz = BV._fbm(p[0] / 170.0, p[1] / 170.0, z / 106.0, sd_)          # -1..1, world space
            f_ = min(1.0, max(0.0, (z - zb_) / max(1.0, zm_ - zb_)))
            v = (0.45 - 0.25 * f_) + 0.3 * nz * (1.0 - 0.4 * f_)
            if z > zm_: v = 0.12 + 0.25 * nz
            if z > zt_ - 6.0: v += 0.35
            if R7_MOSS and z < zt_ - 26.0: v += moss_field(p)             # round 7 D (not on the tops)
            return max(0.0, min(1.0, v))
        add_mesh(W, sh, paint=paint)
        reg_box(W, F, t0, t1, -h - 16, h + 16, zb, zt + 40.0, run['name'])
        tops = [(ta, tb, top) for (ta, tb, top, cop) in steps]; cops = [(ta, tb) for (ta, tb, top, cop) in steps if cop]
        GR[(run['name'], round(t0))] = dict(t0=t0, t1=t1, cap=cap, steps=steps, mods=mods, butt=butt, win=win,
                                            top=lambda t, tops=tops, zt=zt: min([top for (ta, tb, top) in tops if ta - 0.5 <= t <= tb + 0.5] or [zt - 24.0]),
                                            coping=lambda t, cops=cops: any(ta - 0.5 <= t <= tb + 0.5 for (ta, tb) in cops))
        # W3 fix (review W3-R4): a few fallen stones along the foot of the other bays too (the reference: 2-26 % of the foot band), small
        # rocks only (no piles: no new pockets against the plinth), sunk, skipped where anything is recorded
        if cap != 'broken':
            for sd in gfaces:
                for kk in range(rx.randint(0, 3)):
                    # (clear of the bay ends by 128: a stone between a gopura's corner quoin and the dressing beside it made a stuck
                    # pocket north of the B court's north gate, check_play 1, fix pass 1)
                    if t1 - t0 < 320.0: break
                    tt = rx.uniform(t0 + 128.0, t1 - 128.0)
                    key = (ROCKS[rx.randint(len(ROCKS))], 'loose_rock_11')[kk % 2]
                    p = F.w(tt, sd * (h + BASE_OUT + 14.0 + rx.uniform(0, 40.0)))
                    if put_ground(W, key, p[0], p[1], rx.uniform(0, 360), scale=rx.uniform(1.0, 1.4) if key != 'loose_rock_11' else rx.uniform(1.2, 1.6),
                                  pitch=rx.uniform(-15, 15), roll=rx.uniform(-15, 15), fade=1500, skin='moss_wet' if key != 'loose_rock_11' else None,
                                  sink=4.0) is not None: GR_STATS['foot'] += 1
        # rubble skirt under a broken top: fallen courses, a pile and stones at the foot, on the faces players see
        if cap == 'broken':
            ta, tb = steps[1][0], steps[3][1]
            for sd in gfaces:
                for kk in range(rx.randint(3, 6)):
                    tt = rx.uniform(ta - 30.0, tb + 30.0)
                    key = ('collapsed_pile', 'rubble_loose', ROCKS[rx.randint(len(ROCKS))], ROCKS[rx.randint(len(ROCKS))], 'loose_rock_11')[kk % 5]
                    p = F.w(tt, sd * (h + BASE_OUT + 18.0 + rx.uniform(0, 60.0)))
                    if put_ground(W, key, p[0], p[1], rx.uniform(0, 360), scale=rx.uniform(0.9, 1.4) if key != 'loose_rock_11' else rx.uniform(1.6, 2.2),
                                  pitch=rx.uniform(-12, 12), roll=rx.uniform(-12, 12), fade=1500 if key in ROCKS or key == 'loose_rock_11' else None,
                                  skin='moss_wet' if key != 'loose_rock_11' else None, sink=4.0) is not None: GR_STATS['skirt'] += 1
    dress_run(W, run, F, l_, bays, rng)
    return bays


def coping_stones(W, run, F, h, g_):
    """overhaul 7 round 2 (Valve's de_ancient: wall tops are dressed with modelled coping stones, not a box arris): a course of
    aztec_wall_stone_04_top_128_01/02/03 laid end to end on the ring coping's inner ledge (s h-7 .. h+8, between the gallery ridge and
    the rolled edge), 1 u into the coping, on the whole-coping steps within EDGE_NEAR of a gate; the three lengths in a seeded order so
    the joints do not repeat. Out of reach (the ring tops), no collision; fades at 3,000 u."""
    rx = np.random.RandomState((zlib.crc32(run['name'].encode()) + int(g_['t0'])) % (2 ** 31))
    for (ta, tb, top, cop) in g_['steps']:
        if not cop or tb - ta < 140.0: continue
        t = ta + 6.0
        while True:
            k = TOP_STONES[rx.randint(3)]; lo, hi = KIT[k][1], KIT[k][2]; ln = hi[0] - lo[0]
            if t + ln > tb - 6.0: break
            if _near_gate(run, t + ln / 2, EDGE_NEAR):
                p = F.w(t, h + 0.5)                                # its y centre on s = h + 0.5, its foot 1 u into the coping top
                put(W, k, (p[0], p[1], top + 24.0 - 1.0), F.yaw_u(), ref=(0.0, 0.5, 0.0),
                    fade=3000, skin='blend_grey_moss_topmoss_wet' if TOPMOSS else 'blend_grey_moss_wet')
                STATS['coping_stones'] = STATS.get('coping_stones', 0) + 1
            t += ln + 0.6


def _top_at(g_, zt, ta, tb):
    """W3: (coping all along ta..tb, the body's top there: zt - 24 where whole) for the grammar record g_ of a bay; (None, None) when
    ta..tb straddles a step of a broken top or the coping's end"""
    if g_ is None: return True, zt - 24.0
    ts = np.linspace(ta, tb, 9)
    tops = [g_['top'](t_) for t_ in ts]; cops = [g_['coping'](t_) for t_ in ts]
    if max(tops) - min(tops) > 0.5 or len(set(cops)) > 1: return None, None
    return cops[0], tops[0]


def _near_gate(run, t, reach):
    for g0, g1, nm in run['gaps']:
        if nm.startswith('karst'): continue
        if g0 - reach <= t <= g1 + reach: return nm
    return None


def dress_run(W, run, F, l_, bays, rng):
    """OVERHAUL_5_STOCK 3.1 / 3.3: cornice + coping near the gates, pilasters, false windows (court), roots over the coping, root
    curtains, an eroded crest here and there (ring), ferns, fallen stones and rubble at the foot"""
    T, H = run['T'], run['H']; h = T / 2; ring = run['kind'] == 'ring'
    faces = (1,) if ring else (1, -1)                      # the ring's outer face is seen only from helicopters and the skybox
    near = 512.0 if ring else 768.0
    skin_face = 'blend_grey_moss_wet'
    for (t0, t1, zb, zt) in bays:
        g_ = GR.get((run['name'], round(t0)))
        cap = g_['cap'] if g_ else 'whole'
        for sd in faces:
            yaw_front = F.yaw_n(sd) - 90.0                  # +y-front models face out of this face
            # cornice (style_a, x1.25 tall) under the coping and a coping cap on top: 256-u modules near a gate (K3 default); ov5 fix pass
            # (review 5: long bare faces between the gates): the same moulding along the WHOLE coping elsewhere, as 512-u modules (style_a_256
            # stretched x2 along the run: a horizontal profile, the same triangles for twice the length; trims are not carvings, K3 allows them)
            # W3: none on a bay whose top is broken (it would hang in front of the notch); no coping cap where the coping is gone
            if STACK:
                # overhaul 7 round 2 (audit offender 5: one style_a stretched 2x along the bay, x1.25 tall; the cap 2x across the wall,
                # its flat back on the outer face): 256 / 128 modules end to end at ONE scale on all three axes (s ~1.25, the old height),
                # and a cap per face, back to back over the wall's middle, each at its own uniform scale
                sp = t1 - t0 - 16.0
                k128 = max(1, int(round(sp / (128.0 * 1.25)))) if sp > 144.0 and cap != 'broken' else 0
                sm = sp / (128.0 * k128) if k128 else 1.0
                mods_ = ['style_a_256'] * (k128 // 2) + (['style_a_128'] if k128 % 2 else [])
                if len(mods_) > 2 and k128 % 2: mods_.insert(len(mods_) // 2, mods_.pop())     # the short one in the middle
                tc_ = t0 + 8.0
                # (review: a uniform sm let the cornice's height follow the bay length, 0.94-1.6 x 96.5 u: the band jumped ~50 u in height
                # from bay to bay and at sm > 1.29 its foot ran into the pilaster capitals at zt - 148. Height and depth stay at 1.25, the
                # old height; only the length takes sm, within +-0.5/k of it)
                for mk in mods_:
                    ln = (256.0 if mk.endswith('256') else 128.0) * sm; tc = tc_ + ln / 2; tc_ += ln
                    p = F.w(tc, sd * h)
                    put(W, mk, (p[0], p[1], zt - 24.0), yaw_front, scale=(sm, 1.25, 1.25), ref=(0.5, 0.17, 1.0), fade=3000, skin=skin_face)
                if k128 and not ring and sd == faces[0] and cap == 'whole':
                    # the coping caps: 128-u steps tiled over the same span at their own scale (near the wall's depth scale)
                    sc_c = (T / 2.0 + 13.0 + 0.5) / 44.2                          # back 0.5 u past the middle .. front 13 u out
                    kc = max(1, int(round(sp / (128.0 * sc_c)))); sxc = sp / (128.0 * kc)
                    cks = ['cap_256'] * (kc // 2) + (['cap_128'] if kc % 2 else [])
                    tc_ = t0 + 8.0
                    for ck in cks:
                        ln = (256.0 if ck.endswith('256') else 128.0) * sxc; tc = tc_ + ln / 2; tc_ += ln
                        for sc_sd in (1, -1):
                            pc = F.w(tc, -sc_sd * 0.5)
                            # (review: where two court runs meet, their caps' tops overlapped coplanar (check_world 15); the runs along y
                            # sit 0.6 u higher than those along x, so perpendicular runs never share a plane)
                            put(W, ck, (pc[0], pc[1], zt - 1.0 + (0.6 if abs(F.u[1]) > abs(F.u[0]) else 0.0)), F.yaw_n(sc_sd) - 90.0, scale=(sxc * 1.004, sc_c, sc_c), ref=(0.5, 0.0, 0.0),
                                fade=3000, skin='blend_grey_moss_wet')      # (the cap has no topmoss group)
            if STACK: m = 0                                 # (placed above)
            elif _near_gate(run, (t0 + t1) / 2, near): ml = 256.0; m = int((t1 - t0 - 16.0) // ml)
            else: m = 1 if t1 - t0 > 160.0 else 0; ml = min(512.0, t1 - t0 - 16.0)        # one module over the bay (bays are 410-510 u)
            if cap == 'broken': m = 0
            for j in range(m):
                tc = t0 + 8.0 + (t1 - t0 - 16.0 - ml * m) / 2 + ml / 2 + ml * j
                p = F.w(tc, sd * h)
                put(W, 'style_a_256', (p[0], p[1], zt - 24.0), yaw_front, scale=(ml / 256.0, 1.0, 1.25), ref=(0.5, 0.17, 1.0), fade=3000, skin=skin_face)
                if not ring and sd == faces[0] and cap == 'whole':
                    pc = F.w(tc, 0.0)
                    put(W, 'cap_256', (pc[0], pc[1], zt - 1.0), F.yaw_n(1) - 90.0, scale=(ml / 256.0, (T + 26.0) / 44.2, 1.5), ref=(0.5, 0.5, 0.0), fade=3000)
            # pilasters (wall_02_pilaster_06, stretched in z) on the buttress lines: every 2nd buttress (ov5 fix pass; was every 4th on the
            # ring, every 3rd in the court; 369 triangles each). W3: on the buttresses the grammar kept on this face (a window bay drops two)
            caps = []
            lines = g_['butt'].get(sd, []) if g_ else butt_lines(t0, t1)
            for tc in lines:
                j = int(round((tc - t0 - 48.0) / max(1.0, (t1 - t0 - 96.0)) * (int((t1 - t0 - 96.0) // 256.0) + 1) - 0.5))
                if (j + int(t0 // 256.0)) % 2: continue
                # W1: the back set 4 u into the buttress (its open back edges were seen along the wall) and a stone capital (world mesh)
                # over buttress and pilaster, which closes the pilaster's open top seen from the wall walks above
                p = F.w(tc, sd * (h + 12.0)); g = float(gline(F, tc - 28, tc + 28, sd * (h + 20.0)).min())
                ztop = zt - 160.0; sz = (ztop - g + 6.0) / 133.8
                if sz > 0.5:
                    pilaster_stack(W, F, tc, sd, h, ztop, ztop - g + 6.0, F.yaw_n(sd) + 90.0, skin_face)     # round 2: stacked, not stretched
                    a_, b_ = sorted((sd * (h + 8.0), sd * (h + 34.0)))
                    caps.append(BV.bbox(F, tc - 37.0, tc + 37.0, a_, b_, ztop - 2.0, ztop + 12.0, WALL_RUIN, r=4.0, rt=4.0))   # (overhaul 7) a worn capital
            add_mesh(W, caps)
            if EDGE_KIT and ring and g_ and sd == 1: coping_stones(W, run, F, h, g_)
        if not ring:
            # false windows (set3_frame_angle_02), the Khmer balustered window: W3: in the framed window bay the grammar left for it
            # (piers either side, no buttress, no string course across it); the old draws are kept so the later dressing is unchanged
            for sd in faces:
                if (t1 - t0) > 300.0 and rng.rand() < 0.75:
                    rng.uniform(-40, 40)
                if g_ and sd in g_['win']:
                    tc = g_['win'][sd]; p = F.w(tc, sd * (h + 2.0)); g = float(gline(F, tc - 64, tc + 64, sd * h).max())
                    put(W, 'window', (p[0], p[1], g + 210.0), F.yaw_n(sd) - 90.0, scale=1.25, ref=(0.5, 0.5, 0.5), fade=3000)
    # Ta Prohm: banyan roots over the coping every ~1,500 u (ring) / ~900 (court), with root curtains and bundles on the faces
    step = 700.0 if ring else 450.0                         # ov5 fix pass: about every 2-3 bays (was 1,500 / 900)
    t = step * 0.5 + rng.uniform(0, step * 0.3)
    while t < l_ - 200.0:
        bay = next((b for b in bays if b[0] + 96 <= t <= b[1] - 96), None)
        if bay is None or _near_gate(run, t, 128.0): t += 200.0; continue
        zt = bay[3]; p = F.w(t, 0.0)
        g_ = gr_of(run, t)
        # overhaul 6 W1: the banyan root mats (medium_roots_02 / _04, large_roots_01, 200-320 u across at x1.6-2.2) lay over a 64-96 u
        # wall, so most of each hung in the air and showed its open underside from the ground on both sides (48 of 48 seen so,
        # tools/mv_open_edges.py place). Those mats are made to lie on a roof or the ground. The kit's closed root pieces carry the
        # Ta Prohm look instead: more root curtains (roots_edge, made to hang over an edge) and a second bundle.
        # W1 fix pass (review W1-F5): the shared rng makes exactly the draws the pre-W1 loop made (the mat's key and yaw are drawn and
        # dropped), so every later piece of the run's dressing (collapse, crests, the foot's ferns, stones and rubble) is drawn as it
        # was before W1; the added curtains and the second bundle draw from their own stream, seeded by the run and the stop.
        rng.randint(3); rng.uniform(0, 360)                     # the dropped mat's key and yaw
        rx = np.random.RandomState((zlib.crc32(run['name'].encode()) + int(t) * 7919) % (2 ** 31))
        n_old = rng.randint(3, 6)
        for k in range(n_old + rx.randint(2, 4)):
            r_ = rng if k < n_old else rx
            tt = t + r_.uniform(-260, 260)
            if not (bay[0] + 40 <= tt <= bay[1] - 40): continue
            sd = 1 if (ring or r_.rand() < 0.5) else -1
            ek = ROOT_EDGES[r_.randint(len(ROOT_EDGES))]; sc_ = r_.uniform(1.6, 2.6)
            # W3: hung from the coping's edge where the coping is, else from the top band's face; never across a step of a broken top
            cop, ztl = _top_at(g_, zt, tt - 60.0, tt + 60.0)
            if cop is None: continue
            pe = F.w(tt, sd * (h + (12.0 if cop else 1.0)))
            root_edge(W, ek, (pe[0], pe[1], ztl + (24.0 if cop else 0.0) - 4.0), F.yaw_n(sd), sc_)
        sd = 1 if ring else (1 if rng.rand() < 0.5 else -1)
        tb_ = t + rng.uniform(-120, 120); kb = 'roots_bundle_0%d' % (1 + rng.randint(2)); yb = rng.uniform(0, 360); sb = rng.uniform(2.0, 3.0)
        cop, ztl = _top_at(g_, zt, tb_ - 50.0, tb_ + 50.0)
        if cop is not None:
            pb = F.w(tb_, sd * (h + (30.0 if cop else 20.0)))
            put(W, kb, (pb[0], pb[1], ztl + (24.0 if cop else 0.0) - 30.0), yb, scale=sb, ref=(0.5, 0.5, 1.0))
        tb_ = t + rx.uniform(-200, 200); kb = 'roots_bundle_0%d' % (1 + rx.randint(2)); yb = rx.uniform(0, 360); sb = rx.uniform(1.6, 2.4)
        cop, ztl = _top_at(g_, zt, tb_ - 50.0, tb_ + 50.0)
        if cop is not None:
            pb = F.w(tb_, sd * (h + (30.0 if cop else 20.0)))
            put(W, kb, (pb[0], pb[1], ztl + (24.0 if cop else 0.0) - 30.0), yb, scale=sb, ref=(0.5, 0.5, 1.0))
        t += step * rng.uniform(0.8, 1.2)
    # ov5 fix pass (review 5): collapse at the court's bay tops: a collapsed_edge (5 k tris) broken over the coping on about a third of the
    # bays, clear of the gates; the ring keeps its gallery ridge whole (its broken crests are the eroded pieces below)
    if not ring:
        for (t0, t1, zb, zt) in bays:
            if t1 - t0 < 300.0 or rng.rand() > 0.35: continue
            tc = rng.uniform(t0 + 100.0, t1 - 100.0)
            if _near_gate(run, tc, 200.0): continue
            pc = F.w(tc, 0.0)
            g_ = gr_of(run, tc)
            ztl = min(g_['top'](t_) for t_ in np.linspace(tc - 50.0, tc + 50.0, 11)) + 24.0 if g_ else zt   # W3: on the lowest top under it
            put(W, 'collapsed_edge', (pc[0], pc[1], ztl - 6.0), F.yaw_n(1) - 90.0 + (180.0 if rng.rand() < 0.5 else 0.0), scale=(1.4, (T + 30.0) / 135.0, 0.9),
                ref=(0.5, 0.5, 0.0), fade=3000, skin='blend_grey_moss_wet')
    # the eroded crest (64x256_erroded, 18 k tris, 1 LOD: OVERHAUL_5_STOCK 3.1 caps it at 6): on two ring sides, one stretch each
    # (playtest 10) not any more: 18 k triangles each, and they stood where the ring's sloped mossy top belongs
    if FENCES and ring and run['name'] in ('ring_1', 'ring_4'):
        cand = [b for b in bays if b[1] - b[0] > 300 and not _near_gate(run, (b[0] + b[1]) / 2, 600.0)]
        for b in cand[len(cand) // 3: len(cand) // 3 + 1] + cand[2 * len(cand) // 3: 2 * len(cand) // 3 + 1]:
            p = F.w((b[0] + b[1]) / 2, 0.0)
            # overhaul 6 W1: sat 30 u up on the gallery ridge with its open underside in the air (seen from the ground below); now its
            # foot is 1 u into the coping (88 u wide over the 84-u ridge base: the ridge stays inside it)
            put(W, 'crest_eroded', (p[0], p[1], b[3] - 1.0), F.yaw_u(), scale=(1.0, (T - 8.0) / 67.9, 1.0), ref=(0.5, 0.5, 0.0), skin='moss_wet')
    # the foot: fern edge clusters every ~140 u, fallen stones every ~520 u, a rubble pile now and then (inner faces; both in the court)
    for sd in faces:
        t = rng.uniform(20, 140)
        while t < l_:
            if not _near_gate(run, t, 0.0):
                p = F.w(t, sd * (h + 26.0 + rng.uniform(0, 14))); key = FERNS[rng.randint(len(FERNS))]
                put_ground(W, key, p[0], p[1], F.yaw_n(sd) + 180.0 + rng.uniform(-12, 12), scale=rng.uniform(1.0, 1.5), solid='0', fade=1500)
            t += rng.uniform(110, 170)
        t = rng.uniform(100, 400)
        while t < l_:
            if not _near_gate(run, t, 0.0):
                for k in range(rng.randint(2, 5)):
                    p = F.w(t + rng.uniform(-90, 90), sd * (h + 56.0 + rng.uniform(0, 90)))
                    put_ground(W, ROCKS[rng.randint(len(ROCKS))], p[0], p[1], rng.uniform(0, 360), scale=rng.uniform(1.0, 1.8),
                               pitch=rng.uniform(-14, 14), roll=rng.uniform(-14, 14), fade=1500, skin='moss_wet', sink=3.0)
                if rng.rand() < 0.3:
                    p = F.w(t + rng.uniform(-90, 90), sd * (h + 72.0))
                    put_ground(W, 'collapsed_pile', p[0], p[1], F.yaw_u() + rng.uniform(-20, 20), scale=rng.uniform(0.8, 1.0), skin='moss_wet', sink=4.0)
            t += rng.uniform(420, 640)


# ---------------------------------------------------------------- W3: the doorframe's back plate
# aztec_decotrim_facade_a_doorframe_01 (257 x 65 x 313, a corbel arch frame) is a facade piece: its arch spandrels are open at the back.
# Set on a gopura face, the arch reaches 20 u (y scale) into the passage (its jamb plinths 54.5, inside the piers), and from inside the
# passage, where the ceiling stands higher than the corbel's springing, the open spandrels show (check_world 11: 11 frames, from the
# passages). The plate closes them: stone courses 6 u thick right behind the arch's back plane, from 6 u inside the frame's opening edge
# (they overlap the arch stones, so no gap shows at an angle) out to the passage's sides, 8-u bands from where the opening gets narrower
# than the passage up to its ceiling (a corbelled vault seen from inside); and a sill block behind the threshold stones (their top is
# 16.8 u under the frame's foot: never a step). Opening half width over the frame's height (model u, measured from its silhouette,
# out/ov6/w3):
DOOR_OPEN = [(136.0, 86.0), (144.0, 84.0), (164.0, 82.0), (176.0, 80.0), (184.0, 78.0), (192.0, 76.0), (200.0, 72.0), (208.0, 70.0),
             (212.0, 68.0), (216.0, 66.0), (220.0, 64.0), (224.0, 60.0), (228.0, 58.0), (232.0, 56.0), (236.0, 54.0), (240.0, 50.0),
             (244.0, 46.0), (248.0, 42.0), (252.0, 38.0), (256.0, 36.0), (260.0, 32.0), (264.0, 26.0), (268.0, 0.0)]
DOOR_BACK = 20.5            # the arch's back plane (model y -19.9 .. 10.0 over z 150; the threshold stones -18.1 .. -1.4, top z -16.8)
DOOR_SILL = (-18.1, -26.0, -16.8)


def door_open(z):
    """the doorframe's opening half width at model height z (88 under the springing)"""
    if z < DOOR_OPEN[0][0]: return 88.0
    zs = [a for a, b in DOOR_OPEN]; ws = [b for a, b in DOOR_OPEN]
    return float(np.interp(z, zs, ws))


def door_plate(sxy, sz, hw, ceil):
    """-> [(w_in, w_out, z0, z1)] bands (relative to the frame's foot) filling the passage (half width hw) round the frame's opening up to
    the passage ceiling `ceil` (relative), for a frame at scale (sxy, sz)"""
    out = []; z = 0.0
    while z < ceil - 0.5:
        z1 = min(ceil, z + 8.0)
        w = door_open(z1 / sz) * sxy                          # the narrower top of the band, less 6 u: the plate overlaps the arch stones
        m = 6.0 * sxy if z1 / sz > 140.0 else 0.0                # (over the springing only: the jambs stay clear)
        if w - m < hw - 0.5: out.append((max(0.0, w - m), hw, z, z1))
        z = z1
    return out


# ---------------------------------------------------------------- E2: the Khmer lintel door
# round 6 E2 (skink52, 22 Dec 2026: "do the arch ... too"). The full front of the land and blind gopuras was the de_aztec doorframe
# (aztec_decotrim_facade_a_doorframe_01): a corbelled Mesoamerican arch round the passage, plus the W3 back plates and sill block that hid
# its open spandrels and threshold backs. An Angkor gopura door (Banteay Srei, Ta Prohm, Preah Khan) is never an arch: a rectangular
# opening, a carved lintel resting on two octagonal colonnettes, a stepped pediment (fronton) over the lintel with a carved tympanum.
#   lintel     the kit's carved frieze (trims_style_a_256: the framed-niche band, the stock de_ancient carving) at (1.03, 1, 0.92), 265 x 90,
#              about 3 : 1 as the Banteay Srei lintels, its underside ON the passage head (zl: the 224-u clear height is not touched),
#              its back 2.9 u into the face, 13.9 u proud; axes within MAX_STRETCH (1.12)
#   colonnettes generated (world mesh): a square plinth, an octagonal shaft (r 10) turned with 5 rings (r 12.5), a flared capital (r 14)
#              and a square abacus (28 u) carrying the lintel; on the footing at GATE_HW + COL_T either side, so their widest part stays
#              3 u OUTSIDE the passage (clear width 192 kept); axis COL_S proud of the face (they reach D + 18 against the footing's D + 16)
#   pediment   3 receding stone courses (world mesh) over the lintel: +-150 x 64 (12 proud), +-112 x 30 (9), +-76 x 26 (6); the bottom
#              course carries the tympanum: 4 relief tiles (the kit's 64x64 surface deco, 0.85) side by side
#   threshold  (land) 8 plain stones across the passage mouth, 32 u deep, their tops tilted along the face to 1 u over the lowest ground
#              (never a step: the B court's mouths slope up to 23 u across); the old sill block's job, no doorframe stones to hide now
# Blind gates keep their 3 x 3 false-door tiles inside the same frame (Khmer false doors are carved the same way); their lintel sits over
# the top row (g_pass + BLIND_LIN_Z). The relief bands beside the door move out (BAND_T) to clear the colonnettes and the lintel's ends;
# on the ring their outer column would run into the corner quoins and is left out (its rng draw kept: the stream is unchanged). The
# blind panels start a course over the pediment (B court outer faces: a 64-81 u frieze). No door plate, no sill block, no doorframe.
# The water gates and the minor (inner) faces are unchanged. MV_KHMER_LINTEL=0: the arch frame as before, byte for byte.
KHMER_LINTEL = os.environ.get('MV_KHMER_LINTEL', '1') != '0'
LIN_SC = (1.03, 1.0, 0.92)                  # lintel (style_a_256) scale: 265 x 16.8 x 89.7
LIN_H = (KIT['style_a_256'][2][2] - KIT['style_a_256'][1][2]) * LIN_SC[2]
COL_T = 17.0                                # colonnette axis: GATE_HW + 17 along the face (abacus half 14: 3 u clear of the passage)
COL_S = 4.0                                 # colonnette axis this far proud of the face
PED = ((64.0, 150.0, 12.0), (30.0, 112.0, 9.0), (26.0, 76.0, 6.0))     # pediment courses: (height, half length, proud), bottom up
DRESSED = WALL_RUIN                         # the door's dressed stone: stone_01 at its fine 128-u repeat (add_mesh s01=False), against the
                                            # body's rough 36-u blocks (Khmer door frames are finely dressed sandstone in a coarser wall)
PED_H = sum(c[0] for c in PED)
PED_MIN = 0.4                               # E2b (khmer_door ztop): a pediment squeezed under this share of its height is left out
TYMP_SC, TYMP_N = 0.85, 4                   # tympanum relief tiles on the bottom course
BLIND_LIN_Z = 236.0                         # blind gates: lintel over the false door's top tile row (g_pass + 40 + 3 x 64 = 232)
BAND_T = 70.0 if KHMER_LINTEL else 48.0     # relief bands beside the door: first column centre at GATE_HW + BAND_T (48: under the arch frame)
QUOIN_REACH = 41.0                          # E2: the band keeps this far off the body's corner (the 1.4-scaled quoins reach 40.0 u in)
# E2 review: the causeway's B court naga heads (corner_face_02, 0.62) stood with their hoods 2 u off the gopura's face at t +-52..128,
# through the colonnettes (t +-99..127, to D + 18 proud): 16 u deep, from the deck to 41 u over it (the arch frame's jambs had
# reached 11.8 u into them). Their head + newel pairs step out along the causeway by this much (the rail between shortens 78 -> 60 u).
NAGA_CLEAR = COL_S + 14.0 if KHMER_LINTEL else 0.0


def tbox(F, t0, t1, s0, s1, z0, zt0, zt1, mat=WALL):
    """a box in the frame whose top is tilted along t: zt0 at t0, zt1 at t1 (every face planar)"""
    loc = [(t0, s0, z0), (t1, s0, z0), (t1, s1, z0), (t0, s1, z0), (t0, s0, zt0), (t1, s0, zt1), (t1, s1, zt1), (t0, s1, zt0)]
    v = [tuple(F.w(t, s).tolist()) + (float(z),) for (t, s, z) in loc]
    f = [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]
    return P._finish(v, f, [mat] * 6)


def door_zl(kind, g_pass, zl):
    """the lintel's underside on a full land / blind face"""
    return zl if kind == 'land' else g_pass + BLIND_LIN_Z


def door_top(kind, g_pass, zl):
    """the pediment's top on a full land / blind face (the blind panels start a course over it)"""
    return door_zl(kind, g_pass, zl) + LIN_H + PED_H


# gen 10 (check_world 15 Z5, "ground-hugging faces"): the E2 threshold stones' tops followed the LOWEST analytic ground across their
# 32-u depth + 1 u, so on the B court's sloping mouths (court_w at (-1489, -921), court_s at (-170, -1595)) each top crossed the drawn
# terrain mesh at a few degrees and lay within 0.5 u of it over 1,500-1,640 u2 a gate: a z-fight with the ground. Now each edge takes the
# HIGHEST of the terrain mesh's two triangle splits (mv_terrain's cells, the drawn ground either way) over its depth + 1 u: the top clears
# the drawn ground everywhere, a kerb of the mesh's own rise across 32 u (2-5 u at these mouths). MV_KHMER_THR_CLEAR=0: as before
THR_CLEAR = os.environ.get('MV_KHMER_THR_CLEAR', '1') != '0'


def mesh_high(x, y):
    """(gen 10) the highest the terrain mesh can be at points (x, y): mv_terrain.mesh_low's two triangle splits of the tile's cell, the
    higher one"""
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float)); out = np.empty(x.shape)
    for n in range(len(x)):
        tx, ty = math.floor(x[n] / 512.0) * 512.0 + 256.0, math.floor(y[n] / 512.0) * 512.0 + 256.0
        if (tx, ty) not in TER._TRES: TER._TRES[(tx, ty)] = TER.tile_res(tx, ty)
        cs = TER._TRES[(tx, ty)]; x0 = math.floor(x[n] / cs) * cs; y0 = math.floor(y[n] / cs) * cs; u = (x[n] - x0) / cs; v = (y[n] - y0) / cs
        h00, h10, h01, h11 = (float(q) for q in L.height(np.array([x0, x0 + cs, x0, x0 + cs]), np.array([y0, y0, y0 + cs, y0 + cs])))
        a_ = h00 + u * (h10 - h00) + v * (h11 - h10) if u >= v else h00 + v * (h01 - h00) + u * (h11 - h01)
        b_ = h00 + u * (h10 - h00) + v * (h01 - h00) if u + v <= 1 else h11 + (1 - u) * (h01 - h11) + (1 - v) * (h10 - h11)
        out[n] = max(a_, b_)
    return out


def _bottom_nodraw(shape, zmin):
    """flat bottoms resting on something (at zmin) nodraw, every other face as it is"""
    v, f, m = shape
    out = list(m)
    for i, fc in enumerate(f):
        P_ = [v[j] for j in fc]; nz = P.newell(v, fc)
        l_ = math.sqrt(nz[0] ** 2 + nz[1] ** 2 + nz[2] ** 2)
        if l_ > 0 and nz[2] / l_ < -0.999 and max(abs(p[2] - zmin) for p in P_) < 1e-3: out[i] = TER.NODRAW
    return v, f, out


def colonnette(F, tc, sd, D, z0, z1):
    """a Khmer octagonal colonnette (world mesh shapes) on the face sd * D at t = tc, from z0 (its plinth's foot, set 2 u into the footing)
    to z1 (the abacus top, under the lintel): plinth 28 x 28 x 12, octagonal shaft r 10 with 5 turned rings, flared capital, abacus"""
    sc = sd * (D + COL_S)
    out = [_bottom_nodraw(fbox(F, tc - 14.0, tc + 14.0, sc - 14.0, sc + 14.0, z0, z0 + 12.0, DRESSED), z0)]
    za, zb_ = z0 + 12.0, z1 - 6.0                       # shaft from the plinth to the abacus
    h = zb_ - za
    prof = [(12.0, 0.0), (12.0, 3.0), (10.0, 6.0)]           # the base moulding
    for fr in (0.18, 0.34, 0.5, 0.66, 0.8):                  # 5 turned rings (Khmer colonnettes: rings all the way up)
        zc_ = h * fr
        prof += [(10.0, zc_ - 4.0), (12.5, zc_ - 1.5), (12.5, zc_ + 1.5), (10.0, zc_ + 4.0)]
    prof += [(10.0, h - 18.0), (11.0, h - 12.0), (14.0, h - 4.0), (14.0, h)]   # the capital flares to the abacus
    p = F.w(tc, sc)
    sh = P.revolve(prof, sides=8, center=(float(p[0]), float(p[1]), za), mat=DRESSED)
    sh = P.rotate_z(sh, F.yaw_n(sd) + 22.5, pivot=(float(p[0]), float(p[1]), 0.0))   # a flat of the octagon to the front
    out.append(_bottom_nodraw(sh, za))
    # the abacus runs 1 u up into the lintel / the body over the passage: its top at z1 lay in the piers' buried tops (check_world 15)
    out.append(fbox(F, tc - 14.0, tc + 14.0, sc - 14.0, sc + 14.0, z1 - 6.0, z1 + 1.0, DRESSED))
    return out


def khmer_door(W, F, tg, sd, D, hw, kind, g_pass, zl, foot, name, fo, lin_sc=None, ped=None, ztop=None, cols=True, thr=True, tgap=None, tsc=None,
               lin_key=None, lin_n=1):
    """E2: the Khmer lintel door on a full face (sd) of a land / blind gopura -> world-mesh shapes (colonnettes, pediment, threshold);
    places the lintel and the tympanum tiles. foot: {-1: footing top left, 1: right} (the colonnettes stand on it)
    E2b (temple D's C3 gopuras, mv_temple._gopura3; every default is the khmer gopura's door, unchanged): lin_sc the lintel's scale
    (LIN_SC), ped the pediment courses (PED), tgap / tsc the tympanum tiles' spacing (58) / scale (TYMP_SC), ztop a cap on the pediment's top (its courses
    and tiles shrink in height to fit, all of it left out under PED_MIN of its height), cols / thr the colonnettes / threshold stones
    E2c (temple D's C2 gopuras and libraries): lin_key the lintel's kit trim (style_a_256), lin_n that many of it end to end along the
    face, centred on tg (1): a long low lintel within MAX_STRETCH"""
    zd = door_zl(kind, g_pass, zl)
    lsc = LIN_SC if lin_sc is None else lin_sc
    ped_ = PED if ped is None else ped
    lk = 'style_a_256' if lin_key is None else lin_key
    lin_h = LIN_H if lin_sc is None else (KIT[lk][2][2] - KIT[lk][1][2]) * lsc[2]
    tsc = TYMP_SC if tsc is None else tsc
    if ztop is not None:                                     # E2b: the pediment fitted under ztop (a gopura's storey ledge)
        kz = min(1.0, (ztop - zd - lin_h) / sum(c[0] for c in ped_))
        ped_ = tuple((c[0] * kz, c[1], c[2]) for c in ped_) if kz >= PED_MIN else ()
        tsc = tsc * min(1.0, kz)
    yf = F.yaw_n(sd) - 90.0                                  # +y-front kit pieces face out of this face
    sh = []
    for side in ((-1, 1) if cols else ()):
        tc_ = tg + side * (hw + COL_T); sc_ = sd * (D + COL_S)
        zdk = deck_top([F.w(tc_ + a_, sc_ + b_) for a_ in (-14.0, 14.0) for b_ in (-14.0, 14.0)])
        # (E2 review: on the B court east gate the causeway deck covers the footing 20 u over the road: the plinths stood buried in it
        # and the shafts came out of the pavers bare; they stand on the deck, 2 u into it, as on the footing)
        sh += colonnette(F, tc_, sd, D, max(foot[side], zdk if zdk is not None else -1e9) - 2.0, zd)
    pc = F.w(tg, sd * D)
    lo, hi = KIT[lk][1], KIT[lk][2]
    for k in range(lin_n):                                   # (E2c: lin_n pieces end to end, their bounds touching)
        pk = pc if lin_n == 1 else F.w(tg + (k - (lin_n - 1) / 2.0) * (hi[0] - lo[0]) * lsc[0], sd * D)
        put(W, lk, (pk[0], pk[1], zd), yf, scale=lsc, ref=(0.5, -lo[1] / (hi[1] - lo[1]), 0.0), fade=fo)
    z = zd + lin_h
    for (hc, hl_, pr) in ped_:                               # the stepped pediment
        a_, b_ = sorted((sd * (D - 1.0), sd * (D + pr)))
        sh.append(face_mats(fbox(F, tg - hl_, tg + hl_, a_, b_, z, z + hc), F, DRESSED, DRESSED, top=DRESSED, ends=DRESSED, bottom=DRESSED))
        z += hc
    zp = zd + lin_h; tw = 64.0 * tsc; gap = 58.0 if tgap is None else tgap
    h0 = zlib.crc32(name.encode()) & 0xffff
    for k in range(TYMP_N if ped_ else 0):                   # the tympanum: relief tiles on the bottom course
        tt = tg + (k - (TYMP_N - 1) / 2.0) * gap
        pt = F.w(tt, sd * (D + ped_[0][2] - 0.5))         # the tile's flat back (model x 0) 0.5 u into the course: no gap
        put(W, TILES[(h0 + 3 * k + (1 if sd < 0 else 0)) % len(TILES)], (pt[0], pt[1], zp + (ped_[0][0] - tw) / 2.0), F.yaw_n(sd) + 180.0,
            scale=tsc, ref=(1.0, 0.5, 0.0), fade=fo)
    on_deck = thr and deck_top([F.w(tg + a_, sd * b_) for a_ in (-hw - 4.0, hw + 4.0) for b_ in (D - 12.0, D + 20.0)]) is not None
    if kind == 'land' and thr and not on_deck:               # the threshold: 8 plain stones across the mouth, into the footings' ends
        # (E2 review: not on the B court east gate, where they lay buried in the causeway deck)
        # (each stone's top is tilted along the face to the lowest ground across its depth + 1 at its two ends, so the stones meet flush
        # and stand no more than a few u over the ground: a flat stone on the B court's sloping mouths stood up to 23 u, a step; the
        # terrain mesh lies up to ~8 u under the analytic ground in the passages (W3), so +3 drew a 10-u kerb in the renders)
        a_, b_ = sorted((sd * (D - 12.0), sd * (D + 20.0)))
        edges = np.linspace(tg - hw - 4.0, tg + hw + 4.0, 9)
        if THR_CLEAR:                                        # gen 10: over the drawn ground everywhere (see THR_CLEAR)
            ss_ = (D - 12.0, D - 8.0, D - 4.0, D, D + 4.0, D + 8.0, D + 12.0, D + 16.0, D + 20.0)
            zt_ = [float(mesh_high(*np.array([F.w(t_, sd * s_) for s_ in ss_]).T).max()) + 1.0 for t_ in edges]
        else:
            zt_ = [min(float(ground(*F.w(t_, sd * s_))[0]) for s_ in (D - 12.0, D - 4.0, D + 4.0, D + 12.0, D + 20.0)) + 1.0 for t_ in edges]
        for k in range(len(edges) - 1):
            t0_, t1_ = edges[k], edges[k + 1]
            g_ = np.concatenate([gline(F, t0_, t1_, sd * s_, 8.0) for s_ in (D - 12.0, D + 4.0, D + 20.0)])
            sh.append(face_mats(tbox(F, t0_, t1_, a_, b_, float(g_.min()) - 16.0, zt_[k], zt_[k + 1], DRESSED), F, DRESSED, DRESSED,
                                top=DRESSED, ends=DRESSED))
    STATS['khmer_doors'] = STATS.get('khmer_doors', 0) + 1
    return sh


# ---------------------------------------------------------------- the water gates' arches
# playtest 9 (skink52 at (1377, 231, 78) and (-1387, -188, 57): "good but perfectly square ... sharp corners ? ... make more 3d"): a water
# gate's three openings were plain boxes, 90-degree arrises and a flat lintel. Every pier side and jamb is now laid stone by stone:
#   - courses on the mortar lines of the wall stone's own texture (ROWS, measured on hr_ancient_wall_stone_04 at the block scale of
#     mv_khmer.BLOCK_U), so a course's edge in the mesh is a course's edge in the picture;
#   - the head is a corbelled arch: from ARCH_RISE under the head each course leans further in (ARCH_IN at the top), in short facets;
#   - every course ends in its own corner stone with its own worn corner (4-12 u, one in five broken off to 14-18), its face 0-3 u back or
#     forward, so the arris runs uneven from the water to the arch, and the arch's own edge is cut back with it.
# The drawn mesh is the collision. No snags: under ARCH_FREE (a standing player's head) a course's face runs straight through the
# passage, a corner stone is never proud of it, and both its ends are splayed; only the arch courses above vary from stone to stone.
# MV_GATE_ARCH=0: the plain boxes as before
GATE_ARCH = os.environ.get('MV_GATE_ARCH', '1') != '0'
# playtest 10 (skink52: the eastern river gate "doesn't get lit properly ... west one is perfect"). Measured in the baked map: same lightmap
# density (0.044 texels a unit), same probe volume, but the sun stands in the east-north-east and temple D's gallery shades the east gate all day: the
# light that lands on its passage walls is 0.031 against 0.052 in the west gate (0.056 against 0.118 on the outer face), its dark tenth 0.006
# against 0.021. What it lacks is the sun's bounce off the bank and the water. These lights give it that: Static, so baked into the
# lightmap and the light probes and gone at run time (no frame cost), warm like the west gate's walls. (lumens in the passages, before the outer
# face, colour). How many: a static lamp of L lumens d units away bakes to about 55 L / (4 pi d2) (fitted on a baked map of ours with static lamps),
# so these add about 0.034 in the passages and 0.038 on the outer face. They are SMALL on purpose: 2,000 lumens here would be a floodlight. MV_GATE_FILL=0: none
GATE_FILL = {'court_we': (48, 350, '255 236 210')} if os.environ.get('MV_GATE_FILL', '1') != '0' else {}
ROWS = (0.0555, 0.142, 0.297, 0.431, 0.555, 0.665, 0.745, 0.833, 0.939)      # mortar lines of stone_04, share of the picture from its top
ARCH_RISE, ARCH_IN, ARCH_FREE = 68.0, 42.0, 92.0         # arch height under the head, reach of its top stones, straight faces up to here over the bank


def course_lines(z0, z1, least=9.0):
    """the wall stone's mortar lines (world z) between z0 and z1, with z0 and z1 themselves"""
    rep_ = 128.0 * (block_factor(WALL) or 1.0) if STONE_BLOCK_KHMER else 128.0
    zs = sorted((n - r_) * rep_ for n in range(int(z0 // rep_) - 1, int(z1 // rep_) + 3) for r_ in ROWS)
    return [z0] + [z for z in zs if z0 + least < z < z1 - least] + [z1]


def _gate_stone(F, tb, tf, sg, s0, s1, zs, ins, c0, c1):
    """one stone of a gate side: from the back plane t = tb to the face t = tf + sg * ins[k] at the heights zs[k] (sg: the way into the
    opening), s0 .. s1 along the passage; c0 / c1: the splay of its two ends (0: a plain joint). Closed, planar faces"""
    st = [(s0, c0)] + ([(s0 + c0, 0.0)] if c0 > 0 else []) + ([(s1 - c1, 0.0)] if c1 > 0 else []) + [(s1, c1)]
    n = len(zs); V = []; f = []
    for (s, cut) in st:
        for z, i_ in zip(zs, ins):
            V.append(tuple(F.w(tf + sg * (i_ - 0.9 * cut), s).tolist()) + (float(z),))
        for z in (zs[0], zs[-1]): V.append(tuple(F.w(tb, s).tolist()) + (float(z),))
    w = n + 2; ring = list(range(n)) + [n + 1, n]                            # face bottom .. top, back top, back bottom
    for a in range(len(st) - 1):
        A, B = a * w, (a + 1) * w
        f += [[A + p, B + p, B + q, A + q] for p, q in zip(ring, ring[1:] + ring[:1])]
    A = (len(st) - 1) * w
    f += [ring[::1], [A + p for p in ring[::-1]]]                              # the two ends
    return P._finish(V, f, [WALL_MOSS] * len(f))


def gate_side(F, tb, tf, sg, D, zb, zl, bank, seed, back2=None, base=None, arch=True):
    """a side of a water-gate opening: tb the plane behind the stones, tf its face, sg the way into the opening, D the half depth of the stones
    along the passage, zb .. zl, bank: the highest ground a player can stand on at its foot. back2: every second corner stone's back
    (a jamb's toothed quoins). base (playtest 10, the land gates and temple D's): the foot's top, the courses start there (None: 40 u under
    the water); arch False: straight up to the head. -> shapes"""
    r = np.random.RandomState(seed); zsp = zl - ARCH_RISE if arch else zl + 9.0; out = []
    lean = lambda z: 0.0 if z <= zsp else ARCH_IN * (1.0 - math.sqrt(max(0.0, 1.0 - ((z - zsp) / (zl + 2.0 - zsp)) ** 2)))
    wz = L.WATER_Z if zl < L.WATER_Z + 200.0 else L.UPPER_WATER_Z
    zf_ = wz - 40.0 if base is None else base
    zs = course_lines(zf_, zl); zs[-1] = zl + (1.5 if base is None else 2.6)                      # its top 1.5 u up in the body, its foot under the footings: no face in another's plane
    out.append(_gate_stone(F, tb, tf, sg, -D + 6.0, D - 6.0, [zb - 1.5, zf_], [-1.0, -1.0], 5.0, 5.0))      # the foot under the water
    for k in range(len(zs) - 1):
        z0, z1 = zs[k], zs[k + 1]; arch = z1 > zsp + 1.0
        hs = list(np.linspace(z0, z1, max(2, int(math.ceil((z1 - z0) / 9.0)) + 1))) if arch else [z0, z1]
        d_ = float(r.uniform(-1.6, 0.0))                                      # the course's own face, never proud of tf below the arch
        base = [lean(z) + d_ for z in hs]
        L0, L1 = float(r.uniform(20.0, 40.0)), float(r.uniform(20.0, 40.0))   # corner stones, headers and stretchers
        thin = 2 * D < 104.0                                                   # (playtest 10) a wall too thin for a stone between the two corners
        if thin: L0 = float(r.uniform(0.36, 0.64)) * 2 * D; L1 = 2 * D - L0
        for (a, b, lo) in ((-D, -D + L0, True), (D - L1, D, False)):
            cut = float(r.uniform(14.0, 18.0) if r.rand() < 0.2 else r.uniform(4.0, 12.0)); cut = min(cut, 0.55 * (b - a)) if thin else cut; e_ = float(r.uniform(-2.5, 1.5)); rec = float(r.uniform(0.0, 2.2))
            tb_ = back2 if back2 is not None and k % 2 else tb
            a_, b_ = (a - e_, b) if lo else (a, b + e_)
            out.append(_gate_stone(F, tb_, tf, sg, a_, b_, hs, [i_ - rec for i_ in base], cut if lo else 0.0, 0.0 if lo else cut))
        if thin: continue
        if z0 < bank + ARCH_FREE and not z0 > zsp + 34.0:                       # one straight face, its ends splayed past the corner stones
            out.append(_gate_stone(F, tb, tf, sg, -D + L0, D - L1, hs, base, 4.0, 4.0))
        else:
            m = max(2, int(round((2 * D - L0 - L1) / 46.0))); js = np.linspace(-D + L0, D - L1, m + 1); js[1:-1] += r.uniform(-7.0, 7.0, m - 1)
            for j in range(m):
                q = float(r.uniform(-4.0, 2.0)); q = max(q, -2.4) if base is not None and lean(z0) <= 0.0 else q      # (land gates) never back in the pier's own plane
                g0, g1 = (float(x) for x in r.uniform(1.5, 4.0, 2))
                out.append(_gate_stone(F, tb, tf, sg, float(js[j]), float(js[j + 1]), hs, [i_ + q for i_ in base], g0, g1))
    return out


# ---------------------------------------------------------------- gopuras
def gopura(W, run, name, tg, kind, rng):
    """a gopura on run at tg. 'land': passage GATE_HW x GATE_H on the road (the full front recipe outside, the minor one inside; E2: the
    full front is the Khmer lintel door, khmer_door);
    'blind': a sealed gate (the ring: nothing leaves the valley), the full front on the inside face; 'water': an arch over the river,
    solid from WATER_GATE_CLEAR over the water up, two piers in the stream; on the ring it carries a player clip to the arch"""
    F, l_ = run_frame(run); T, H = run['T'], run['H']; h = T / 2; ring = run['kind'] == 'ring'
    D = h + (64.0 if not ring else 64.0)                     # half depth across the wall
    if kind == 'water':
        HL = L.WATER_GATE_HW + 64.0; hw = L.WATER_GATE_HW
    else:
        HL = L.GOPURA_HL['ring' if ring else 'court']; hw = L.GATE_HW
    gl = gline(F, tg - HL, tg + HL, 0.0, 16.0); gc = gline(F, tg - hw, tg + hw, 0.0, 16.0)
    gmax = float(max(gline(F, tg - HL, tg + HL, -D).max(), gline(F, tg - HL, tg + HL, D).max(), gl.max()))
    zb = float(min(gline(F, tg - HL, tg + HL, -D - 30).min(), gline(F, tg - HL, tg + HL, D + 30).min(), gl.min())) - L.WALL_FOOT
    if kind == 'water':
        wz = L.UPPER_WATER_Z if F.w(tg, 0)[0] < L.FALL_X else L.WATER_Z
        g_pass = float(gc.max())
        zl = max(wz + L.WATER_GATE_CLEAR, g_pass + 104.0)    # the arch: 150 over the water, 104 over the highest bank under it
        zb = min(zb, wz - L.CHANNEL_D - 60.0)
    else:
        g_pass = float(gc.max()); zl = g_pass + L.GATE_H
    ztop = gmax + H + 64.0                                   # the body stands a little over the wall
    sh = []
    # footing round the body
    # (integration) a land gate's footing stops at the passage too, as the water gate's does: across the passage it was a slab 32 u over
    # the centre line's lowest ground, and where the road climbs through the gate that left a 40-u step at the inner face (check_play 9:
    # bots could reach flag B but not leave the B court by its north or south gate). The passage floor is the terrain.
    if kind == 'blind': foot = {-1: float(min(gl.min(), gc.min())) + 32.0}; foot[1] = foot[-1]
    else: foot = {-1: float(gline(F, tg - HL, tg - hw, 0).min()) + 32.0, 1: float(gline(F, tg + hw, tg + HL, 0).min()) + 32.0}
    arch_ = GATE_ARCH and (kind == 'water' or (kind == 'land' and WN.ON))      # playtest 10: the four land gates of the B court too
    if arch_:                                                # playtest 9: the footings' ends worn round too
        rb_ = np.random.RandomState(zlib.crc32((name + ' foot').encode()) & 0x7fffffff)
        for a_, b_, sd_ in ((tg - HL - 16, tg - hw, -1), (tg + hw, tg + HL + 16, 1)):
            sh.append(BV.bbox(F, a_, b_, -D - 16, D + 16, zb, foot[sd_], WALL_RUIN_MOSS, r=9.0, rt=6.0, seg=2, cseg=2, rng=rb_))
    else: sh.append(fbox(F, tg - HL - 16, tg + HL + 16, -D - 16, D + 16, zb, foot[-1], WALL_RUIN_MOSS) if kind == 'blind' else
              fbox(F, tg - HL - 16, tg - hw, -D - 16, D + 16, zb, foot[-1], WALL_RUIN_MOSS))
    if kind != 'blind' and not arch_:
        sh.append(fbox(F, tg + hw, tg + HL + 16, -D - 16, D + 16, zb, foot[1], WALL_RUIN_MOSS))
    if kind == 'blind':
        sh.append(fbox(F, tg - HL, tg + HL, -D, D, zb + 1.0, ztop))
    else:
        sh.append(fbox(F, tg - HL, tg - hw, -D, D, zb + 1.0, zl))         # piers
        sh.append(fbox(F, tg + hw, tg + HL, -D, D, zb + 1.0, zl))
        sh.append(fbox(F, tg - HL, tg + HL, -D, D, zl, ztop))             # lintel block and the body over it
        if kind == 'water':                                               # two piers in the stream (three openings, about 150 u each)
            for tp in (tg - hw / 3.0, tg + hw / 3.0) if not arch_ else ():
                sh.append(fbox(F, tp - 24.0, tp + 24.0, -D + 8, D - 8, zb, zl))
    # cornice band, two receding storeys, a stepped cap
    # (playtest 10) worn: rounded arrises, the bands' tops rolled (soft: MV_WORN=0 gives the plain boxes)
    sh.append(soft(F, tg - HL - 12, tg + HL + 12, -D - 12, D + 12, ztop, ztop + 24.0, WALL_RUIN, r=9.0, rt=7.0))
    z2 = ztop + 24.0
    sh.append(soft(F, tg - HL * 0.72, tg + HL * 0.72, -D * 0.78, D * 0.78, z2, z2 + 112.0, r=8.0, rt=0.0))
    sh.append(soft(F, tg - HL * 0.72 - 8, tg + HL * 0.72 + 8, -D * 0.78 - 8, D * 0.78 + 8, z2 + 112.0, z2 + 128.0, WALL_RUIN, r=8.0, rt=6.0))
    z3 = z2 + 128.0
    sh.append(soft(F, tg - HL * 0.48, tg + HL * 0.48, -D * 0.55, D * 0.55, z3, z3 + 96.0, r=8.0, rt=0.0))
    sh.append(soft(F, tg - HL * 0.48, tg + HL * 0.48, -D * 0.55, D * 0.55, z3 + 96.0, z3 + 150.0, ROOF, r=8.0, rt=6.0, taper=(HL * 0.30, D * 0.40)))
    # W3 fix (review W3-R3: the eye-height views along the bridge are mostly gopura and water-gate bodies, which stayed flat boxes): the
    # body's upper face, over the passage ornament and under the crown band, takes blind panels in the grammar's rhythm (proud-only,
    # like temple D's faces): a sill course and a head course (+12), stiles 20 u wide (+10) every ~116 u, every 2nd field a raised
    # panel (+6) inside its frame. Clear of the quoins (48 u from each corner), the doorframe (its corbel reaches 330 u over its foot),
    # the minor face's lintel stone and the water gate's frieze; the crown band hangs over it at ztop - 26.
    for sd in ([1] if ring else [1, -1]):
        full_ = ring or sd < 0
        if kind == 'water': z0u = zl + 44.0
        elif kind in ('land', 'blind') and full_:
            z0u = door_top(kind, g_pass, zl) + 14.0 if KHMER_LINTEL else g_pass + 350.0      # E2: a course over the pediment
        else: z0u = zl + 52.0
        z1u = ztop - 44.0
        kd_ = KHMER_LINTEL and kind in ('land', 'blind') and full_
        if z1u - z0u < (64.0 if kd_ else 96.0): continue          # E2: on the B court's outer faces a lower frieze of panels (64-81 u)
        ta, tb = tg - HL + 48.0, tg + HL - 48.0; lp = tb - ta; k = max(2, int(round(lp / MODULE)))
        def pb(t0_, t1_, off, z0_, z1_, mat=WALL):
            a_, b_ = sorted((sd * (D - 1.0), sd * (D + off))); return fbox(F, t0_, t1_, a_, b_, z0_, z1_, mat)
        sh.append(pb(ta - 8.0, tb + 8.0, 12.0, z0u - 14.0, z0u, WALL_RUIN))
        sh.append(pb(ta - 8.0, tb + 8.0, 12.0, z1u, z1u + 14.0, WALL_RUIN))
        for j in range(k + 1):
            c = ta + lp * j / k
            sh.append(pb(c - 10.0, c + 10.0, 10.0, z0u, z1u))
            if j < k and j % 2 == 1:
                ip_ = min(24.0, (z1u - z0u) / 4.0)                  # (E2: the inset shrinks on a band under 96 u)
                sh.append(pb(c + 26.0, ta + lp * (j + 1) / k - 26.0, 6.0, z0u + ip_, z1u - ip_))
        STATS['gopura_panels'] = STATS.get('gopura_panels', 0) + 1
    sh = [face_mats(x, F, WALL, WALL) if x[2][0] == WALL else x for x in sh]
    add_mesh(W, sh, paint=lambda p, zb=zb: 1.0 if p[2] <= zb + 2.0 else 0.0)
    if arch_:                                                # playtest 9: the piers and jambs, stone by stone (gate_side), one mesh per side
        sd0 = zlib.crc32(('arch ' + name).encode()) & 0x7fffffff
        bk = [float(gline(F, a_, b_, 0.0, 8.0).max()) for a_, b_ in ((tg - hw, tg - hw / 3.0), (tg - hw / 3.0, tg + hw / 3.0), (tg + hw / 3.0, tg + hw))]
        if kind == 'land': wz = float(min(gline(F, tg - hw, tg + hw, s_, 8.0).min() for s_ in (-D, 0.0, D)))      # a dry gate: its lowest ground
        base_ = None if kind == 'water' else wz - 26.0
        pm = BV.moss(base=0.10, amp=0.34, seed=sd0 % 997, zb=wz + 6.0, rise=46.0)      # wet moss to a hand over the water line, stone above
        for j, tp in enumerate((tg - hw / 3.0, tg + hw / 3.0) if kind == 'water' else ()):
            add_mesh(W, gate_side(F, tp, tp - 24.0, -1.0, D - 5.0, zb, zl, bk[j], sd0 + j) + gate_side(F, tp, tp + 24.0, 1.0, D - 5.0, zb, zl, bk[j + 1], sd0 + 10 + j), paint=pm)
        for j, sg_ in enumerate((1.0, -1.0)):                # the jambs: 5 u in front of the bodies' ends (a course sits back 3.8 at most), toothed corner stones on both faces
            te = tg - sg_ * hw
            add_mesh(W, gate_side(F, te - sg_ * 14.0, te + sg_ * 5.0, sg_, D + 4.4, zb, zl, bk[2 * j], sd0 + 20 + j, back2=te - sg_ * (30.0 if kind == 'water' else 20.0), base=base_), paint=pm)
        STATS['gate_arches'] = STATS.get('gate_arches', 0) + (3 if kind == 'water' else 1)
        if name in GATE_FILL and hasattr(W, 'fill_light'):
            lm_in, lm_out, col_ = GATE_FILL[name]
            for tp in (tg - hw * 2.0 / 3.0, tg, tg + hw * 2.0 / 3.0):
                for s_ in (-D * 0.55, D * 0.55): W.fill_light(*F.w(tp, s_), wz + 62.0, lm_in, col_, 420.0)
            for tp in (tg - hw * 0.62, tg + hw * 0.62): W.fill_light(*F.w(tp, -D - 170.0), wz + 150.0, lm_out, col_, 620.0)
    reg_box(W, F, tg - HL - 16, tg + HL + 16, -D - 16, D + 16, zb, z3 + 150.0, name)
    if kind == 'water' and ring:
        # nobody swims or wades out of the valley: a player clip through every opening from under the bed to the arch
        add_clip(W, fbox(F, tg - hw, tg + hw, -4.0, 4.0, zb, zl + 2.0, TER.CLIP))
    # ---- ornament
    faces = [1] if ring else [1, -1]                          # +1: the inside face
    # ov5 fix pass (review 5): the ring gopuras' comb / doorframe / crown / tiles (single-LOD, 10 k tris each for comb and doorframe)
    # fade past 4,000 u: the ring stands 3,500-5,800 u from the valley centre, so they are drawn from the flags and bases near each gate
    # and dropped from the far side of the valley. The B court gates (flag B) keep the old rule: gate ornament never fades.
    fo = 4000 if ring else None
    for sd in faces:
        full = ring or sd < 0                                 # the court gates show the full front outward, the minor recipe inside
        yf = F.yaw_n(sd) - 90.0
        pc = F.w(tg, sd * D)
        if kind in ('land', 'blind') and full:
            # W3: the frame's foot no higher than the lowest ground along the face's opening + its threshold stones' depth (16.8 x 1.15):
            # on a sloping passage floor the stones stood out of the ground, open at the back (check_world 11)
            # (overhaul 6 integration, check_world 11: the B court west gate's threshold stones showed their backs, 532 px at 1080p from
            # the court: the passage floor dips behind the face) the lowest ground across the stones' whole depth and the sill block
            # behind them (face - 4 .. face - 30), not along the face line only; and 14 u under it (was 6: the terrain MESH under the
            # passage lies up to ~8 u under the analytic ground it was sampled from, so the stones' open backs still showed, 717 px)
            if KHMER_LINTEL:                                   # E2: the Khmer lintel door (khmer_door) in place of the arch frame
                add_mesh(W, khmer_door(W, F, tg, sd, D, hw, kind, g_pass, zl, foot, name, fo), s01=False)
            zf_ = g_pass if kind == 'blind' else min(g_pass, min(float(gline(F, tg - hw, tg + hw, sd * (D - s_), 8.0).min()) for s_ in (4.0, 16.0, 30.0)) + DOOR_SILL[2] * -1.15 - 14.0)
            if not KHMER_LINTEL: put(W, 'doorframe', (pc[0], pc[1], zf_), yf, scale=1.15, ref=(0.5, 54.5 / 64.8, 0.0), fade=fo)
            if kind == 'land' and not KHMER_LINTEL:            # W3: close the frame's open spandrels seen from the passage
                ub = D - DOOR_BACK * 1.15
                pl = []
                for (w_in, w_out, z0, z1) in door_plate(1.15, 1.15, hw, zl - zf_):
                    for side in (-1, 1):
                        a_, b_ = sorted((tg + side * w_in, tg + side * w_out)); c_, d_ = sorted((sd * (ub - 6.0), sd * ub))
                        pl.append(fbox(F, a_, b_, c_, d_, zf_ + z0, zf_ + z1))
                # (overhaul 6 final fix, check_world 11: the B court west gate still showed a 2-3 px strip of the threshold stones' backs
                # from inside the court, through the gap between the stones' uneven backs and a block that only touched their deepest
                # one) the block starts 4 u inside the stones and stands 4 u over them
                a_, b_ = sorted((sd * (D + DOOR_SILL[0] * 1.15 + 4.0), sd * (D + DOOR_SILL[0] * 1.15 - 6.0)))
                # W3 fix (W3-R5): the sill block runs under the jambs' feet too (+-128 x 1.15, was +-88): the B court west gate showed the
                # left jamb foot's back over the dipping terrain mesh
                pl.append(fbox(F, tg - 128.0 * 1.15, tg + 128.0 * 1.15, a_, b_, zf_ + DOOR_SILL[1] * 1.15 - 12.0, zf_ + DOOR_SILL[2] * 1.15 + 4.0, WALL_RUIN))
                add_mesh(W, [face_mats(x, F, WALL, WALL) for x in pl])
                STATS['door_plates'] = STATS.get('door_plates', 0) + 1
            pcr = F.w(tg, sd * D)
            cx_ = 1.6 if ring else 1.4; cyz = min(1.15, crown_yz(cx_))   # round 2: towards MAX_STRETCH (was 1.4-1.6 x 1 x 1); its top kept at ztop - 1
            # (review: capped at 1.15: at 1.39 its foot ran 6 u into the head course of the blind panels, ztop - 44 .. ztop - 30)
            put(W, 'crown_02', (pcr[0], pcr[1], ztop - 26.0 - 25.0 * (cyz - 1.0)), yf, scale=(cx_, cyz, cyz), ref=(0.5, 68.6 / 82.4, 0.0), fade=fo,
                skin=crown_skin())
            if kind == 'blind':                                # the false door: relief tiles in the sealed doorway, 3 x 3
                for i in range(3):
                    for j in range(3):
                        pt = F.w(tg + (i - 1) * 64.0, sd * (D + 0.5))
                        put(W, TILES[(i * 3 + j + rng.randint(3)) % len(TILES)], (pt[0], pt[1], g_pass + 40.0 + 64.0 * j), F.yaw_n(sd) + 180.0,
                            ref=(1.0, 0.5, 0.0), fade=fo)
            for side in (-1, 1):                               # relief tile bands beside the passage, 2 x 3
                for j in range(3):
                    for i in range(2):
                        tt = tg + side * (hw + BAND_T + 64.0 * i)          # (E2: BAND_T clears the colonnettes and the lintel)
                        if abs(tt - tg) + 32.0 > HL - 24.0: continue
                        k_ = rng.randint(len(TILES))
                        if KHMER_LINTEL and abs(tt - tg) + 32.0 > HL - QUOIN_REACH: continue   # E2: moved out, it would run into the quoins
                        pt = F.w(tt, sd * (D + 0.5))
                        put(W, TILES[k_], (pt[0], pt[1], g_pass + 56.0 + 64.0 * j), F.yaw_n(sd) + 180.0, ref=(1.0, 0.5, 0.0), fade=fo)
        elif kind == 'land':                                   # the minor recipe: a lintel stone over the passage, two panels
            pl = F.w(tg, sd * (D + 4.0))
            put(W, 'lintel', (pl[0], pl[1], zl + 2.0), F.yaw_u(), scale=(1.3, 1.0, 1.4), ref=(0.5, 0.5, 0.0))
            for side in (-1, 1):
                pp = F.w(tg + side * (hw + 24.0 + 46.0), sd * D)
                put(W, 'panel', (pp[0], pp[1], g_pass + 96.0), yf, ref=(0.5, 0.75, 0.0))
        else:                                                  # water gate: a crown band over the arch
            sx_ = min(2.2, (2 * hw) / 261.0)
            # (review: y / z stay 1.0. At crown_yz (1.8) the frieze stood 45 u tall into the sill course at zl + 30 .. 44, its band 25 u
            # proud over the 16-u hood (check_world 12) and the two faces' crowns overlapped inside the body (check_world 15))
            put(W, 'crown_02', (pc[0], pc[1], zl + 6.0), yf, scale=(sx_, 1.0, 1.0), ref=(0.5, 68.6 / 82.4, 0.0), fade=fo,
                skin=crown_skin())
            # W3 (check_world 12: the frieze hung on the face over the arch with nothing under or over it, 50-57 % supported): a hood
            # course (world mesh) under it, 16 u proud (the frieze's carved band is 13.8), 10 u high, 8 u longer each end
            a_, b_ = sorted((sd * (D - 1.0), sd * (D + 16.0)))
            add_mesh(W, [fbox(F, tg - 130.5 * sx_ - 8.0, tg + 130.5 * sx_ + 8.0, a_, b_, zl - 4.0, zl + 6.0, WALL_RUIN)])
        # ridge trims on the second storey's edge (the only stone set with 2 LODs)
        p2 = F.w(tg, sd * D * 0.78)
        if STACK:                                          # round 2: 256-u units end to end, each within MAX_STRETCH (was one up to 1.6x long)
            ln_ = 2 * HL * 0.72; nt = max(1, int(round(ln_ / 257.0))); sy_ = ln_ / (257.0 * nt); sxz = min(max(1.0, sy_ / MAX_STRETCH), sy_ * MAX_STRETCH)
            for it_ in range(nt):
                p2 = F.w(tg - ln_ / 2 + ln_ * (it_ + 0.5) / nt, sd * D * 0.78)
                put(W, 'roof_trim', (p2[0], p2[1], z2 + 112.0), F.yaw_n(sd), scale=(sxz, sy_ * 1.003, sxz), ref=(0.0, 0.5, 1.0))
        else:
            put(W, 'roof_trim', (p2[0], p2[1], z2 + 112.0), F.yaw_n(sd), scale=(1.0, min(1.6, 2 * HL * 0.72 / 257.0), 1.0), ref=(0.0, 0.5, 1.0))
    # quoins at the body's four corners, the crest on the top storey
    for ct in (-1, 1):
        for cs in (-1, 1):
            if ring and cs < 0: continue                       # the ring's outer corners: helicopters only
            pq = F.w(tg + ct * HL, cs * D); gq = float(ground(pq[0], pq[1])[0])
            quoin_stack(W, pq, gq - 12.0, F.u * ct, F.n * cs, 1.4, 177.8 * max(1.0, (ztop - gq + 8.0) / 178.0), first=(ct + cs + 2) // 2)
    pt = F.w(tg, 0.0)
    if FENCES: put(W, 'comb_01', (pt[0], pt[1], z3 + 96.0), F.yaw_n(1) - 90.0, scale=1.4 if ring else 1.2, ref=(0.5, 0.5, 0.0), fade=fo)
    return dict(name=name, t=tg, zl=zl, ztop=ztop, kind=kind)


# ---------------------------------------------------------------- breaches
def breach(W, run, name, t0, t1, rng):
    """OVERHAUL_5_STOCK 3.8: a collapsed stretch: crumbled world-mesh ends stepping down (0.55 H, then 120 u: no jump reaches either),
    rubble jambs on them, a player clip over the jambs from 100 u up, loose rubble and fallen stones at the sides of the gap"""
    F, l_ = run_frame(run); T, H = run['T'], run['H']; h = T / 2
    gm = float(gline(F, t0, t1, 0.0).min()); zb = gm - L.WALL_FOOT - 16.0
    sh = []
    for side, te in ((1, t0), (-1, t1)):                   # side: +1 the gap is at larger t from this end
        g = float(gline(F, te, te + side * 96.0, 0.0).max())
        if WN.ON:
            # playtest 10 (skink52 at (-1395, 838) and (1387, -711), "very square walls persist"): the two stubs were plain boxes with a carved
            # column hidden inside them. The end is laid course by course now (mv_worn.broken_end): 84 u long to 128 u over the ground (no jump
            # reaches it, as before), about half that to 0.55 H, ragged to the wall's top. The clip over the ledges stood 56 u out from the wall
            # from 100 u up, an invisible ceiling for anyone who jumped beside the breach: it lies on the stones now, its top too steep to stand on
            rec_ = gr_of(run, te - side * 4.0); st_ = (rec_['steps'][-1] if side > 0 else rec_['steps'][0]) if rec_ else (0, 0, g + H - 24.0, True)
            zs_ = course_lines(g - 24.0, st_[2]); zs_[0] = zb
            pc = BV.moss(base=0.16, amp=0.34, seed=int(abs(te)) % 997, zb=g - 6.0, rise=52.0)
            end = WN.broken_end(F, te, side, h, zb, g, st_[2], [(128.0, L.BREACH_END), (H * 0.55, 46.0), (st_[2] - g, 8.0)], name, zs_, WALL_MOSS)
            if st_[3]:                                         # the coping's last stone, broken off a little past the wall
                a_, b_ = sorted((te - side * 5.0, te + side * 11.0)); r_ = (0.0, 11.0, 14.0, 0.0) if side > 0 else (13.0, 0.0, 0.0, 10.0)
                end.append(WN.stone(F, a_, b_, -h - 11.0, h + 11.0, st_[2] - 1.0, st_[2] + 22.0, WALL_RUIN, r=r_, rt=5.0, free=(side < 0, side > 0, True, True)))
            add_mesh(W, end, paint=pc)
            a_, b_ = sorted((te, te + side * 87.0)); z0_, z1_ = g + H * 0.55 + 200.0, g + 146.0
            add_clip(W, tbox(F, a_, b_, -h - 2.5, h + 2.5, g + 114.0, z0_ if side > 0 else z1_, z1_ if side > 0 else z0_, TER.CLIP))
            pe = F.w(te + side * 70.0, rng.choice([-1, 1]) * (h + 60.0))
            put_ground(W, 'collapsed_edge', pe[0], pe[1], F.yaw_u() + rng.uniform(-30, 30), scale=0.9, skin='moss_wet', sink=6.0)
            continue
        a_, b_ = sorted((te, te + side * 48.0)); sh.append(fbox(F, a_, b_, -h, h, zb, g + H * 0.55, WALL_RUIN))
        a_, b_ = sorted((te + side * 48.0, te + side * 84.0)); sh.append(fbox(F, a_, b_, -h + 4, h - 4, zb, g + 128.0, WALL_RUIN_MOSS))
        pj = F.w(te + side * 16.0, 0.0)
        put(W, 'rubble_corner_01' if side > 0 else 'rubble_corner_02', (pj[0], pj[1], g - 10.0), F.yaw_u() + 180.0,       # (pt9) 01 climbs toward its +x, 02 toward its -x: here the wall lies behind them (01 leaned out over the gap)
            scale=(1.0, (T - 14.0) / (101.0 if side > 0 else 75.0), (H * 0.55 + 20.0) / 263.0), ref=(0.5, 0.5, 0.0), solid='6', skin='moss_wet')
        a_, b_ = sorted((te - side * 100.0, te + side * 96.0))
        add_clip(W, fbox(F, a_, b_, -h - 56.0, h + 56.0, g + 100.0, g + H + 80.0, TER.CLIP))
        pe = F.w(te + side * 70.0, rng.choice([-1, 1]) * (h + 60.0))
        put_ground(W, 'collapsed_edge', pe[0], pe[1], F.yaw_u() + rng.uniform(-30, 30), scale=0.9, skin='moss_wet', sink=6.0)
    add_mesh(W, sh)
    reg_box(W, F, t0 - 8, t0 + 84, -h, h, zb, gm + H * 0.6, name + '_a'); reg_box(W, F, t1 - 84, t1 + 8, -h, h, zb, gm + H * 0.6, name + '_b')
    # the gap itself: loose rubble (18 u: walkable) to the sides, fallen blocks and stones; the middle 100 u stays clear
    for sd in (-1, 1):
        p = F.w((t0 + t1) / 2 + rng.uniform(-30, 30), sd * (h + 70.0))
        put_ground(W, 'rubble_loose', p[0], p[1], rng.uniform(0, 360), scale=rng.uniform(0.8, 1.1), skin='moss_wet', sink=3.0)
        for k in range(4):
            p = F.w(rng.uniform(t0 + 40, t1 - 40), sd * (h + rng.uniform(80, 200)))
            put_ground(W, ROCKS[rng.randint(len(ROCKS))], p[0], p[1], rng.uniform(0, 360), scale=rng.uniform(1.2, 2.0),
                       pitch=rng.uniform(-20, 20), roll=rng.uniform(-20, 20), fade=1500, skin='moss_wet', sink=3.0)
        p = F.w(rng.uniform(t0 + 30, t1 - 30), sd * (h + rng.uniform(110, 170)))
        put_ground(W, 'loose_rock_11', p[0], p[1], rng.uniform(0, 360), scale=rng.uniform(1.5, 2.2), pitch=rng.uniform(-25, 25), fade=1500, sink=4.0)


# ---------------------------------------------------------------- corner towers
def corner_tower(W, p, u, H, T, name, rng, inside=None):
    """a square tower over a corner of a run (u: its axis, the bisector of the two walls), half size T / 2 + 96 (ring) or + 64 (court);
    quoins on the corners that can be seen from inside, a crest on top"""
    hs = T / 2 + (96.0 if H > 500 else 64.0)
    u = np.asarray(u, float) / np.linalg.norm(u); n = np.array([-u[1], u[0]])
    F = Frame(np.asarray(p, float), u, n)
    gs = ground(*np.array([F.w(a_, b_) for a_ in np.linspace(-hs, hs, 7) for b_ in np.linspace(-hs, hs, 7)]).T)
    zb = float(gs.min()) - L.WALL_FOOT; zt = float(gs.max()) + H + 96.0
    sh = [fbox(F, -hs - 16, hs + 16, -hs - 16, hs + 16, zb, float(gs.min()) + 40.0, WALL_RUIN_MOSS),
          fbox(F, -hs, hs, -hs, hs, zb + 1.0, zt), soft(F, -hs - 12, hs + 12, -hs - 12, hs + 12, zt, zt + 24.0, WALL_RUIN, r=9.0, rt=7.0),
          soft(F, -hs * 0.7, hs * 0.7, -hs * 0.7, hs * 0.7, zt + 24.0, zt + 120.0, r=8.0, rt=0.0),
          soft(F, -hs * 0.7, hs * 0.7, -hs * 0.7, hs * 0.7, zt + 120.0, zt + 170.0, ROOF, r=8.0, rt=6.0, taper=(hs * 0.45, hs * 0.45))]
    sh = [face_mats(x, F, WALL, WALL) if x[2][0] == WALL else x for x in sh]
    add_mesh(W, sh, paint=lambda q, zb=zb: 1.0 if q[2] <= zb + 2.0 else 0.0)
    reg_box(W, F, -hs - 16, hs + 16, -hs - 16, hs + 16, zb, zt + 170.0, name)
    for ct in (-1, 1):
        for cs in (-1, 1):
            pq = F.w(ct * hs, cs * hs)
            if inside is not None and not inside(pq): continue
            # W3: its foot under the lowest ground of its footprint (check_world 12: 79 % on a slope at the ground of the corner alone)
            gq = float(min(ground(*F.w(ct * (hs + a_), cs * (hs + b_)))[0] for a_ in (0.0, 30.0) for b_ in (0.0, 30.0)))
            quoin_stack(W, pq, gq - 12.0, F.u * ct, F.n * cs, 1.5, 176.9 * max(1.0, (zt - gq + 8.0) / 177.0), keys=('quoin_03',))     # (round 2: 03 only, its W4 set point; W3: 12 u into the ground: the terrain mesh lies up to 8 u under the analytic ground)
    if FENCES: put(W, 'comb_01', (p[0], p[1], zt + 120.0), F.yaw_u(), scale=1.1, ref=(0.5, 0.5, 0.0), fade=4000 if name.startswith('ring') else None)     # ov5 fix pass


# ---------------------------------------------------------------- the naga causeway (B court east gate -> temple D west gopura)
# playtest 10 (skink52: "some parts have ramps, other parts have stairs - stairs are the preference"): the causeway's deck climbed 60 u as one
# slope with a 27-degree ramp at its west end. Level terraces and 8-u steps now. MV_CAUSEWAY_STEPS=0: the slope
CAUSEWAY_STEPS = WN.ON and os.environ.get('MV_CAUSEWAY_STEPS', '1') != '0'


def causeway_profile():
    """the causeway deck's frame and top profile: (F, Lc, ta, tb, ts2, top2) (causeway(); E2: the Khmer door on the B court east gate
    stands its colonnettes on the deck)"""
    (x0, y0), (x1, y1) = L.CAUSEWAY
    a = np.array([x0, y0]); b = np.array([x1, y1]); u = (b - a) / np.linalg.norm(b - a); n = np.array([-u[1], u[0]])
    F = Frame(a, u, n); Lc = float(np.linalg.norm(b - a)); hw = L.CAUSEWAY_HW; dh = L.CAUSEWAY_H
    ta, tb = -64.0, Lc + 64.0
    ts = np.linspace(ta + 40.0, tb - 40.0, max(3, int((tb - ta - 80.0) / 32.0) + 1))
    g = np.array([float(max(gline(F, t_ - 8, t_ + 8, -hw).max(), gline(F, t_ - 8, t_ + 8, hw).max(), gline(F, t_ - 8, t_ + 8, 0).max())) for t_ in ts])
    gs = np.maximum(np.convolve(np.pad(g, 2, mode='edge'), np.ones(5) / 5, mode='valid'), g)
    ga = float(max(gline(F, ta - 8, ta + 8, -hw).max(), gline(F, ta - 8, ta + 8, hw).max())); gb = float(max(gline(F, tb - 8, tb + 8, -hw).max(), gline(F, tb - 8, tb + 8, hw).max()))
    ts2 = np.concatenate([[ta], ts, [tb]]); top2 = np.concatenate([[ga + 0.5], gs + dh, [gb + 0.5]])
    if CAUSEWAY_STEPS:
        # the same line as level terraces with 8-u risers (ts2 holds each riser twice, 0.02 u apart). The east end lies under temple D's own flight
        top2[-1] = top2[-2]; td = np.arange(ta, tb + 0.5, 2.0); z0 = float(top2[0])
        lev = np.maximum.accumulate(z0 + 8.0 * np.ceil((np.interp(td, ts2, top2) - z0) / 8.0 - 0.35)); tt, zz = [ta], [float(lev[0])]
        for k in range(1, len(td)):
            while lev[k] > zz[-1] + 4.0: zz += [zz[-1], zz[-1] + 8.0]; tt += [max(float(td[k]), tt[-1] + 13.0) - 0.02, max(float(td[k]), tt[-1] + 13.0)]
        ts2 = np.array(tt + [tb]); top2 = np.array(zz + [zz[-1]])
    return F, Lc, ta, tb, ts2, top2


def deck_top(pts):
    """E2: the causeway deck's lowest top under world points pts [(x, y)], or None if any of them is off the deck"""
    F, Lc, ta, tb, ts2, top2 = causeway_profile()
    z = []
    for p_ in pts:
        d = np.asarray(p_[:2], float) - F.a; t_, s_ = float(d @ F.u), float(d @ F.n)
        if not (ta <= t_ <= tb and abs(s_) <= L.CAUSEWAY_HW): return None
        z.append(float(np.interp(t_, ts2, top2)))
    return min(z)


# playtest 9 (skink52 at (1641, 896, 154): "immediately north and south there are also stone blocks that maybe should be rotated 90 deg"): the
# four guardian heads stood ACROSS the causeway, each looking into a gopura's wall 2 u away, its 75-u block reaching 32 u into the way
# through the gate. Now the blocks stand along the deck's edges: one guardian a side, in the middle of the open deck, looking in over
# the causeway, its newel behind it on the edge, and a low parapet running from it to both gopuras. The way is 158 u wide between the
# guardians (was 104) and the step into temple D's gate has nothing beside it. MV_CAUSEWAY_TURN=0: the four heads as before
CAUSEWAY_TURN = os.environ.get('MV_CAUSEWAY_TURN', '1') != '0'
TURN_NS = 0.72                             # the guardians' scale (two fewer than the four at 0.62: a little larger)


def _slab(F, t0, t1, s0, s1, za, zb, h, mat):
    """a slab h thick lying on a slope: its underside at za at t0 and zb at t1"""
    v = [tuple(F.w(t, s).tolist()) + (float(z),) for (t, s, z) in ((t0, s0, za), (t1, s0, zb), (t1, s1, zb), (t0, s1, za), (t0, s0, za + h), (t1, s0, zb + h), (t1, s1, zb + h), (t0, s1, za + h))]
    return P._finish(v, [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]], [mat] * 6)


def _causeway_rails(W, F, tz, t0, t1, hw):
    """the causeway's two edges between the gopura faces at t0 .. t1 (see CAUSEWAY_TURN): a guardian head with its newel half way, a low
    parapet on the deck's slope from it to each gopura"""
    lo, hi = KIT['naga_head'][1], KIT['naga_head'][2]; NS = TURN_NS
    hl = -lo[1] * NS + 1.5                                                   # half length of the block along the deck
    tm = (t0 + t1) / 2.0
    for sd in (-1, 1):
        s_edge = sd * (hw - 1.0); s_back = sd * (hw - 21.0)                    # the newel: 20 u deep on the deck's edge
        zs_ = [tz(t_) for t_ in np.linspace(tm - hl, tm + hl, 7)]; zlo, zhi = min(zs_), max(zs_)
        zh = zhi - 1.0; zt = zh + (hi[2] - lo[2]) * NS + 2.0
        rx = -lo[0] / (hi[0] - lo[0])                                       # ref fraction of model x 0; the hood's open back 6 u into the newel
        sh_ = s_back + sd * (6.0 + lo[0] * NS)
        ph = F.w(tm, sh_)
        put(W, 'naga_head', (ph[0], ph[1], zh), F.yaw_n(-sd), scale=NS, ref=(rx, 0.5, 0.0), skin='grey_wet')
        def nb(e_, z0, z1, mat, top=None, out=0.0):                            # a course of the newel, grown e_ along the deck and inward
            b0, b1 = sorted((s_back - sd * e_, s_edge + sd * out)); return fbox(F, tm - hl - e_, tm + hl + e_, b0, b1, z0, z1, mat, top=top)
        add_mesh(W, [nb(0.0, zlo - 6.0, zt - 5.0, WALL), nb(3.0, zlo - 6.0, zh + 5.0, WALL_RUIN_MOSS, top=(1.5, 1.5), out=0.5),
                     nb(2.0, zt - 5.0, zt, WALL_RUIN, out=0.5), nb(0.0, zt, zt + 5.0, WALL_RUIN, top=(9.0, 9.0))])
        ps = []                                                              # the parapet, on the deck's edge and its slope: wall and coping
        for (a_, b_) in ((t0, tm - hl + 1.0), (tm + hl - 1.0, t1)):
            if b_ - a_ < 8.0: continue
            for (d0, d1, h0, h1, m_) in ((1.5, 19.0, -8.0, 22.0, WALL), (0.5, 21.0, 22.0, 29.0, WALL_RUIN)):
                c0, c1 = sorted((sd * (hw - d0), sd * (hw - d1)))
                ps.append(tbox(F, a_, b_, c0, c1, min(tz(a_), tz(b_)) - 8.0, tz(a_) + h1, tz(b_) + h1, m_) if h0 < 0 else _slab(F, a_, b_, c0, c1, tz(a_) + h0, tz(b_) + h0, h1 - h0, m_))
        if ps: add_mesh(W, ps)
        STATS['causeway_guardians'] = STATS.get('causeway_guardians', 0) + 1


def causeway(W, rng):
    """OVERHAUL_5_STOCK 3.4 / 3.6: a paved deck CAUSEWAY_H over the road, 2 x CAUSEWAY_HW wide, with 40-u ramps inside both gate
    passages (27 degrees: walkable), round-moulded rails on posts (wall_02_trim_03 on pilaster_05) along both edges between the two
    gopuras, and a naga head (corner_face_02) at each end of each rail, facing out along it"""
    (x0, y0), (x1, y1) = L.CAUSEWAY
    F, Lc, ta, tb, ts2, top2 = causeway_profile(); hw = L.CAUSEWAY_HW; dh = L.CAUSEWAY_H
    # the deck runs from inside the B court gate passage (t -64) to inside temple D's (Lc + 64); 40-u ramps at both ends (causeway_profile)
    top = top2
    # a loft of vertical sections (top on the profile, bottom 40 u under the lowest ground): paver top, stone sides, nodraw bottom
    zbot = float(min(gline(F, ta, tb, -hw).min(), gline(F, ta, tb, hw).min())) - 40.0
    v = []
    for t_, z_ in zip(ts2, top2):
        for s_, zz in ((-hw, zbot), (hw, zbot), (hw, z_), (-hw, z_)):
            p_ = F.w(t_, s_); v.append((float(p_[0]), float(p_[1]), float(zz)))
    n_ = len(ts2); f = []; m = []
    for i in range(n_ - 1):
        a_, b_ = 4 * i, 4 * (i + 1)
        for j, mat in ((0, TER.NODRAW), (1, WALL_RUIN_MOSS), (2, PAVER), (3, WALL_RUIN_MOSS)):
            f.append([a_ + j, b_ + j, b_ + (j + 1) % 4, a_ + (j + 1) % 4]); m.append(mat)
    f.append([0, 1, 2, 3]); m.append(WALL_RUIN_MOSS); f.append([4 * (n_ - 1) + j for j in (3, 2, 1, 0)]); m.append(WALL_RUIN_MOSS)
    if CAUSEWAY_STEPS:
        # each terrace its own block; a row of worn stones at every riser (mv_worn.steps), the paving behind it
        ds, ns = [], []; k_ = [i for i in range(len(ts2) - 1) if abs(top2[i + 1] - top2[i]) < 0.01]
        for q, i in enumerate(k_):
            t0_, t1_, z_ = float(ts2[i]), float(ts2[i + 1]), float(top2[i])
            if q:
                G = Frame(F.w(t0_, 0.0), F.n, -F.u); ns += WN.steps(G, -hw - 1.2, hw + 1.2, -12.0, 0.0, zbot + 1.0, z_, WALL_RUIN, 'causeway', ln=66.0); t0_ += 15.8
            b_ = fbox(F, t0_, t1_ + (12.0 if q < len(k_) - 1 else 0.0), -hw, hw, zbot, z_, WALL_RUIN_MOSS)
            ds.append(P.materials(b_, lambda i_, nn: PAVER if nn[2] > 0.7 else (TER.NODRAW if nn[2] < -0.7 else None)))
        add_mesh(W, ds, gmoss=0.6); add_mesh(W, ns, s01=False, paint=BV.moss(base=0.10, amp=0.3, seed=77), gmoss=0.3)      # steps stay readable as steps
        STATS['causeway_steps'] = len(k_) - 1
    else:
        deck = P._finish(v, f, m)                              # _finish turns the faces outward
        add_mesh(W, [deck])
    zdeck = float(np.max(top2[1:-1]))
    W.surface(min(x0, x1) - 10, min(y0, y1) - hw, max(x0, x1) + 10, max(y0, y1) + hw, zdeck)
    # rails between the gopura faces (B court gopura outer face at its half depth, temple D's assumed the same)
    D = L.B_COURT_T / 2 + 64.0
    DT = 110.0          # (integration) temple D's west gopura outer face stands 110 u in from (1750, 900) (track D, mv_temple), not D
    # ov5 fix pass (review 5): the open deck between the two gopura faces is only Lc - D - DT = 144 u. The naga balustrade is a low
    # trim_03 rail (27 u) lying ON the deck, PITCHED to the deck's slope in segments (the old level rail on 28-u posts floated 9.6 u over
    # the low post and sank 14 u into the high one), with a naga head (corner_face_02, 0.62) at BOTH ends looking out along the rail, the
    # rail running between the heads. The line stands 38 u in from the deck edge so the heads' hoods (+-37.5 u) stay on the deck.
    tz = lambda t_: float(np.interp(t_, ts2, top2))
    NS = 0.62; nlo, nhi = KIT['naga_head'][1][0] * NS, KIT['naga_head'][2][0] * NS          # -8.7 .. 20.3 along the look direction
    if CAUSEWAY_TURN: _causeway_rails(W, F, tz, D + 2.0 + NAGA_CLEAR, Lc - DT - 1.0, hw)
    ta_h = D + 2.0 + nhi + NAGA_CLEAR; tb_h = (Lc - DT) - 2.0 - nhi                          # head origins (model x 0)
    ra, rb = ta_h - nlo - 2.0, tb_h + nlo + 2.0                                              # the rail runs into each head's back by 2 u
    nseg = max(1, int(math.ceil((rb - ra) / 48.0)))
    hd = lambda t_a, t_b: min(tz(t_) for t_ in np.linspace(t_a, t_b, 7))
    for sd in (-1, 1) if not CAUSEWAY_TURN else ():
        s = sd * (hw - 38.0)
        for k in range(nseg):
            t0_, t1_ = ra + (rb - ra) * k / nseg, ra + (rb - ra) * (k + 1) / nseg
            z0_, z1_ = tz(t0_) - 1.5, tz(t1_) - 1.5
            ln = math.hypot(t1_ - t0_, z1_ - z0_); pt = -math.degrees(math.atan2(z1_ - z0_, t1_ - t0_))
            pr = F.w(t0_, s)
            put(W, 'rail_128', (pr[0], pr[1], z0_), F.yaw_u(), scale=(ln / 129.0, 1.0, 1.0), ref=(0.0, 0.5, 0.0), pitch=pt, fade=3000, skin='grey_wet')
        rx = -KIT['naga_head'][1][0] / (KIT['naga_head'][2][0] - KIT['naga_head'][1][0])      # ref fraction of model x 0
        for th, face in ((ta_h, 180.0), (tb_h, 0.0)):                                           # B court end looks west, temple end east
            ph = F.w(th, s)
            zh = hd(th - nhi, th + nhi) - 1.0 if face else hd(th - nhi, th + nhi) - 1.0
            put(W, 'naga_head', (ph[0], ph[1], zh), F.yaw_u() + face, scale=NS, ref=(rx, 0.5, 0.0), skin='grey_wet')
            # overhaul 6 W1: corner_face_02 is a facade piece, open at its back (-x), and both heads turn that back toward the deck
            # between them, so a player on the causeway looked into the hood. A stone newel (world mesh) closes it: 26 u deep behind
            # the hood's back plane, 6 u into it, 3.5 u wider than the hood (+-37.5 u) on the deck side and flush with the deck edge
            # outside (W1 fix pass: the first, plain 82-u block hung 3 u past the edge and read as a slab). Now dressed like the
            # gopura piers: a moss-stained plinth course with a chamfered top, the shaft, a projecting cap course and a low pyramidal
            # coping, and a carved 64x64 relief tile (0.42) on the shaft's inner face, toward the causeway; the rail end runs into it.
            tb_ = th + nlo if face == 0.0 else th - nlo                                       # the hood's back plane along t
            dk = 1.0 if face == 180.0 else -1.0                                               # +t or -t: from the hood toward the deck
            t0n, t1n = (tb_ - 26.0, tb_ + 6.0) if face == 0.0 else (tb_ - 6.0, tb_ + 26.0)
            s_in, s_out = s - sd * 41.0, sd * (hw - 1.0)                                      # inner face; the outer face flush with the deck
            zt = zh + (KIT['naga_head'][2][2] - KIT['naga_head'][1][2]) * NS + 2.0
            def nb(ext_t, ext_s, z0, z1, mat, top=None):                                       # a course grown ext_t toward the deck, ext_s inward
                a0, a1 = (t0n, t1n + ext_t) if dk > 0 else (t0n - ext_t, t1n)                 # (and 0.5 u outward: no coplanar face with the shaft)
                b0, b1 = sorted((s_in - sd * ext_s, s_out + sd * (0.5 if ext_s else 0.0)))
                return fbox(F, a0, a1, b0, b1, z0, z1, mat, top=top)
            add_mesh(W, [nb(0.0, 0.0, zh - 6.0, zt - 5.0, WALL),                                 # shaft
                         nb(3.0, 3.0, zh - 6.0, zh + 5.0, WALL_RUIN_MOSS, top=(1.5, 1.5)),       # plinth course, chamfered
                         nb(2.0, 2.0, zt - 5.0, zt, WALL_RUIN),                                  # cap course
                         nb(0.0, 0.0, zt, zt + 5.0, WALL_RUIN, top=(9.0, 9.0))])                 # pyramidal coping
            tm = (t0n + t1n) / 2.0; pt_ = F.w(tm, s_in)
            put(W, TILES[(sd + 1 + (1 if face else 0)) % len(TILES)], (pt_[0], pt_[1], (zh + 5.0 + zt - 5.0) / 2.0), F.yaw_n(-sd) + 180.0,
                scale=0.42, ref=(1.0, 0.5, 0.5), fade=3000, skin='grey_wet')
    W.sites.setdefault('causeway', []).append(dict(a=[x0, y0], b=[x1, y1], z=zdeck, hw=hw))


# ---------------------------------------------------------------- the whole enclosure
def build(W):
    """the ring (6 sides, 4 blind gopuras, 2 water gates, 6 corner towers), the B court (4 sides, 4 land gopuras, 2 water gates,
    4 breaches, 4 corner towers) and the causeway. Called from mv_places.walls() after the karst keep-outs, before anything else"""
    rng = np.random.RandomState(1181)
    W.B.table.update(bounds_table()); W.B.cache.clear()
    runs = L.wall_runs()
    out = dict(runs=[], gates=[], breaches=[])
    for run in runs:
        bays = wall_run(W, run, rng)
        out['runs'].append(dict(name=run['name'], bays=len(bays), top=[round(min(b[3] for b in bays)), round(max(b[3] for b in bays))]))
    gates = {g[0]: g for g in L.ring_gates() + L.court_gates()}
    for run in runs:
        F, l_ = run_frame(run)
        for g0, g1, nm in run['gaps']:
            if nm in gates:
                kind = gates[nm][3]
                out['gates'].append(gopura(W, run, nm, (g0 + g1) / 2, kind, rng))
            elif nm.startswith('breach'):
                breach(W, run, nm, g0, g1, rng); out['breaches'].append(nm)
    # corner towers: the ring's six vertices (axis on the bisector), the B court's four corners
    E = L.ring_edges()
    for i in range(len(E)):
        u_ = E[i - 1][2] + E[i][2]
        corner_tower(W, E[i][0], u_, L.RING_H, L.RING_T, 'ring_corner_%d' % i, rng, inside=lambda q: L.in_ring(q[0], q[1], 0.0))
    x0, y0, x1, y1 = L.B_COURT
    for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        corner_tower(W, p, (1.0, 0.0), L.B_COURT_H, L.B_COURT_T, 'court_corner_%d_%d' % (p[0], p[1]), rng)
    causeway(W, rng)
    print('walls (overhaul 5, track W): %d runs, %d gopuras, %d breaches; %d world-mesh nodes (%d boxes), %d clips; %d stock props '
          '(%d skipped on overlap)' % (len(runs), len(out['gates']), len(out['breaches']), STATS['meshes'], STATS['boxes'], STATS['clips'],
                                        STATS['props'], STATS['skipped']))
    W.sites['walls'] = out
    return out
