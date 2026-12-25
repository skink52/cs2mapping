"""mg_monsoon GPU pictures of the generated map (moderngl), overhaul 6 W7: the loading-screen shots and the top-down buffers the
radar and its comparison render use.

  python mv_shots.py shots <map.vmap> <out dir> [name ...]     the loading-screen shots (SHOTS below), 1920 x 1080, 2x supersampled
  python mv_shots.py top <map.vmap> <out.png> [px]              the textured top-down render of the radar square (comparison picture)
  python mv_shots.py export <map.vmap> [name ...]               export the stock models the shots need as glb (Source2Viewer-CLI)
                                                                (the 3D skybox's and the briefing rooms' models included)
W7 review: outdoor shots draw the 3D skybox (<maps>/mg_monsoon_3dskybox.vmap beside the map, sky_camera scale 16) behind the map,
as CS2 does (the falls looked through the west water gate into a void); 'lobby_t' / 'lobby_ct' render the two briefing rooms under
the map with their own light_omni2 lights (no sun, no sky light; point lights without shadows).

What is drawn: the world meshes with their own texcoords and materials (Valve's colour / normal textures out of pak01, ours from
out/addon), the ground blend meshes as W6's ground render does it (3 layers, height blend, macro overlay, vertex paint), water,
the waterfall's sheets (alpha), and the props from their own meshes and textures: our models from their LOD0 SMD and vmdl
material remaps, Valve's from Source2Viewer glb exports (alpha-tested foliage). Sun (light_environment mv_sun) with a 4096
shadow map, sky ambient, the map's haze colour as distance fog, ACES tone map. Not drawn: particles, baked GI, cubemap
reflections, CS2's post-processing. A picture of the generated map, not a screenshot of CS2.
Round 4 (overhaul 7, 21 Dec): blended materials drawn by their own parameters (stock: the compiled vmat_c through tools/vmatc.py;
ours: the vmat): csgo_effects / F_ADDITIVE_BLEND additive and unlit, with its mask textures, near-camera fade, fresnel fade and
depth feather (the light shafts); csgo_static_overlay F_BLEND_MODE 1 alpha over, 2 a soft alpha test at g_flAlphaTestReference,
3 mod2x (the caustics, frame 0 of their cell grid); F_TRANSLUCENT (the puddles); F_PAINT_VERTEX_COLORS vertex tint and alpha;
props' rendercolor and material tint. Blended triangles draw after the opaque ones, back to front, those under the water surface
before the water. Review shots (r_*) print how many light-shaft cards they see and ring where mv_atmos' particle systems stand.
The scene cache is *_r5.pkl (16-wide rows: the vertex tint's alpha; props carry their skin).
Round 7 (T0, 22 Dec 2026), switch MV_SHOTS_T0 (1 = all, the default; 0 = as in gen 9; or some of the letters a s r t):
  a  alpha test from the material itself (the glb's alphaMode + alphaCutoff; F_ALPHA_TEST + g_flAlphaTestReference), not from the model's
     name: Valve's dogwood and shrubs drew as opaque shards, and palm trunks were tested
  s  each prop's skin (material group). Not drawn: a blend skin's moss layer that needs vertex paint, which the models do not carry
  r  range 12,000 u instead of 6,500 (main-map ground past it was cut and the sky showed: "white zigzag water"); the 3D skybox is drawn
     first and the map over it, as CS2 does; a skybox triangle is dropped only when all of it lies inside the terrain (7,168 x 6,144)
  t  the picture cache notices a changed texture (file time + size; stock: an update of pak01), and two different textures that start with
     the same 1,024 pixels are no longer taken for one
Opaque props are drawn instanced (same picture, far less memory).
AI-generated (Claude) for skink52, 20 Dec 2026.
"""
import os, sys, re, math, json, glob, pickle, hashlib, subprocess, time, struct
import numpy as np
from PIL import Image, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); import dmx; dmx.COMPACT = True      # big maps as packed arrays: a tenth of the memory (dmx.COMPACT)
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', '..', 'tools')))
import layout as L

OUT = os.path.normpath(os.path.join(HERE, '..', 'out'))
ADDON = os.path.join(OUT, 'addon')
CACHE = os.path.join(OUT, 'cache', 'shots')
STOCK_GLB = [os.path.join(OUT, 'scratch_ov5', 'stock', r, 'glb') for r in ('mapper', 'ancient', 'shoots')] + [os.path.join(CACHE, 'glb')]
S2V = r'C:/source2/apps/s2v_cli_21.2/Source2Viewer-CLI.exe'
PAK = os.path.join(os.environ.get('CS2_ROOT', r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'), 'game', 'csgo', 'pak01_dir.vpk')
try:                                                                      # round 6 J2: the map's own sun / ambient / fog (tools/mv_env.py)
    import mv_env as _ENV; _E = _ENV.env()
    SUN = np.array(_ENV.sun_dir())
    SUN_COL = np.array([1.0, 0.91, 0.77]) * 3.1 * float(_E['sun']['brightness']) / 1.9
    SKY_COL = np.array([float(v) for v in _E['sun']['skycolor'].split()]) / 255.0 * 0.95
    FOG_COL = np.array([float(v) for v in _E['fog'].split()]) / 255.0
except Exception:
    SUN = np.array([0.80, 0.373, 0.469]); SUN = SUN / np.linalg.norm(SUN)      # toward the sun: mv_sun angles 28 205 0
    SUN_COL = np.array([1.0, 0.91, 0.77]) * 3.1                                # light_environment colour 255 232 196, brightness 1.9
    SKY_COL = np.array([0.66, 0.73, 0.80]) * 0.95                              # skycolor 170 186 205
    FOG_COL = np.array([0.60, 0.63, 0.56])                                     # env_gradient_fog 150 158 138
FOLIAGE = ('foliage', 'root', 'vines', 'leaf', 'leaves', 'fern', 'grass', 'vine', 'palm', 'banyan', 'yucca', 'taro', 'frond', 'reed', 'bamboo', 'rice', 'bush',
           'plant', 'nypa', 'mangrove', 'canopy', 'ivy', 'moss_hang', 'tree')
GROUND_KEYS = ('mv_blend_mud_grass', 'groundmud03', 'mv_ground_', 'mv_blend_rock_moss')
_T0 = os.environ.get('MV_SHOTS_T0', '1')
# gen 11 G3 (MV_SHOTS_G3=0: as before): (1) blended layers no longer write depth (the mask is the framebuffer's; Context has none, so it
# was never off: light shafts cut each other in hard triangles, sheets punched holes in what lay behind); (2) the falls' own sheets are
# drawn as csgo_unlitgeneric is: one-sided, unlit, in their own tint (the 1.7 tint made the 0.04 drift foam as bright as the fall)
_G3 = os.environ.get('MV_SHOTS_G3', '1') != '0'
def t0(k): return _T0 == '1' or (_T0 != '0' and k in _T0)       # round 7 T0: a alpha, s skins, r range + skybox, t texture cache
RANGE = 12000.0 if t0('r') else 6500.0                          # how far from the view's centre the map is drawn
LAND = (7168.0, 6144.0)                                         # half size of the main map's terrain

# ---------------------------------------------------------------- the shots
# (name, eye (x, y, z or None = eye height over the ground there + dz), target (x, y, z), fov, label)
SHOTS = {
    'walls': dict(eye=(1150.0, -1180.0, 330.0), tgt=(-250.0, -1520.0, 160.0), fov=62.0, label='The B court walls and the south gopura'),
    'temple': dict(eye=(2600.0, -300.0, 800.0), tgt=(2600.0, 1000.0, 300.0), fov=55.0, label='Temple D from the south: the prasat over its galleries and moat'),
    # overhaul 6 integration (W7 leftover): from 170 u higher and 200 u further back, looking down onto the pool: at eye height the
    # gate's three openings showed the upper river's banks past the ring with sky between them (out/ov6/integ/shots/shot_try_f0..f3)
    'waterfall': dict(eye=(-4900.0, -280.0, 330.0), tgt=(-5560.0, -220.0, 20.0), fov=60.0, label='The falls under the west water gate'),
    # W7 review (W7-R3): the briefing rooms (mv_lobby.ROOMS: x -768..768, floor z LOBBY_Z), from the back corner toward the banner
    'lobby_ct': dict(eye=(560.0, 120.0, L.LOBBY_Z + 250.0), tgt=(-120.0, 896.0, L.LOBBY_Z + 120.0), fov=78.0, lobby=True, rng=3000.0,
                     label='The US briefing room'),
    'lobby_t': dict(eye=(-560.0, -840.0, L.LOBBY_Z + 250.0), tgt=(120.0, -64.0, L.LOBBY_Z + 120.0), fov=78.0, lobby=True, rng=3000.0,
                    label='The PAVN briefing room'),
}
# overhaul 7: review shots at eye height (not loading-screen pictures: left out of the default list; name them to render them)
def _gz(x, y): return float(L.height(np.array([x]), np.array([y]))[0])
REVIEW = {
    'r_falls_side': ((-5250.0, -700.0, 70.0), (-5640.0, -520.0, 30.0), 'The falls\' east flank boulders, from the bank'),
    'r_temple_foot': ((2450.0, -380.0, 64.0), (2600.0, 500.0, 200.0), 'Temple D from the south approach, eye height'),
    'r_temple_court': ((2150.0, 600.0, 64.0), (2700.0, 1150.0, 150.0), 'Temple D inside the outer court'),
    'r_path': ((950.0, -2440.0, 64.0), (250.0, -2380.0, 40.0), 'The road into the crash site, eye height'),
    'r_court': ((700.0, -1250.0, 64.0), (-250.0, -1520.0, 90.0), 'The B court walls, eye height'),
    # round 4: the round-3 layers at eye height (dz over the terrain; temple D's court floor is 28 u over it, z 207)
    'r_gallery': ((2880.0, 1290.0, 92.0), (2300.0, 1300.0, 152.0), 'Temple D, the north court strip: light shafts, the gallery motes'),
    'r_corner': ((2650.0, -520.0, 64.0), (2330.0, -180.0, 32.0), 'A court corner south of temple D: foliage2 and litter'),
    'r_bank': ((-5050.0, 60.0, 64.0), (-5250.0, -300.0, 62.0), 'The plunge pool bank: river rocks and lilies'),
    'r_flag': ((-2300.0, -1900.0, 64.0), (-2650.0, -1613.0, 67.0), 'Flag A, eye height'),
}
for _k, (_e, _t, _l) in REVIEW.items():
    SHOTS[_k] = dict(eye=(_e[0], _e[1], _gz(_e[0], _e[1]) + _e[2]), tgt=(_t[0], _t[1], _gz(_t[0], _t[1]) + _t[2]), fov=70.0, label=_l, review=True)
# gen 8 (round 5B R7, mv_dress_temple depot): the temple D depot rooms at eye height on the floor (z 206.5 + 64); ABSOLUTE z, not over
# the terrain (the depot floor is the temple's, not the ground's), so these skip _gz
for _k, (_e, _t, _l) in {
        'r_depot_bed': ((2828.0, 1362.0, 271.0), (2768.0, 1434.0, 214.0), 'Temple D depot: the T4n2 sleeping bay'),
        'r_depot_cook': ((3022.0, 1073.0, 271.0), (3094.0, 1133.0, 214.0), 'Temple D depot: the T4e2 cooking point'),
        'r_depot_comms': ((2969.0, 1363.0, 271.0), (2916.0, 1430.0, 214.0), 'Temple D depot: the T4n3 signallers (the radio faces this camera)'),
        }.items():
    SHOTS[_k] = dict(eye=_e, tgt=_t, fov=70.0, label=_l, review=True)
# gen 9 render check (CHECK_renders "Cameras"): 31 review cameras for the round 6 / gen 9 work (palisade, firebase, pads, foot corners,
# gopura lintels, M2 seat). Each entry is (eye, target, fov, label) in ABSOLUTE z; _cam() puts a point dze / dzt over the ground and _ry is
# the river centre line (the paddy cameras sit off it). n_t_wall_in's eye moved from (-3700, 2750) (inside the log screen) to (-3780, 2700)
def _ry(x): return float(L.river_y(x))
def _cam(e, t, dze, dzt, fov=70.0): return ((e[0], e[1], _gz(*e) + dze), (t[0], t[1], _gz(*t) + dzt), fov)
for _k, (_e, _t, _f, _l) in {
        # paddies (F1 cameras + a close one; the rice clumps stand at z ~27 here, under the layout height 53)
        'n_paddy_hi': ((-1650.0, _ry(-1650.0) - 1150.0, _gz(-1650.0, _ry(-1650.0) - 1150.0) + 200.0),
                       (-2750.0, _ry(-2750.0) - 950.0, _gz(-2750.0, _ry(-2750.0) - 950.0)), 65.0, 'The paddies from above'),
        'n_paddy_eye': ((-2560.0, _ry(-2560.0) - 1260.0, _gz(-2560.0, _ry(-2560.0) - 1260.0) + 64.0),
                        (-3000.0, _ry(-3000.0) - 900.0, _gz(-3000.0, _ry(-3000.0) - 900.0) + 20.0), 70.0, 'The paddies at eye height'),
        'n_rice_close': ((-2385.0, -1690.0, 80.0), (-2470.0, -1760.0, 30.0), 60.0, 'Rice rows, close up'),
        # T base palisade and gates (perimeter.json: G-C (-3400, 2838), G-A (-3648, 2480); camp z 300)
        'n_t_gate_c': ((-3060.0, 2790.0, 364.0), (-3400.0, 2838.0, 400.0), 70.0, 'T palisade, gate G-C'),
        'n_t_gate_a': ((-3420.0, 2170.0, 364.0), (-3648.0, 2480.0, 400.0), 70.0, 'T palisade, gate G-A'),
        'n_t_wall_air': ((-2700.0, 3700.0, 1000.0), (-3800.0, 2800.0, 300.0), 60.0, 'T palisade from the air'),
        'n_t_wall_in': ((-3780.0, 2700.0, 364.0), (-3420.0, 2900.0, 380.0), 70.0, 'T palisade from inside the camp'),
        # T command post (layout t.cmd centre (-4780, 2500))
        'n_t_cmd_eye': ((-4430.0, 2660.0, 364.0), (-4800.0, 2480.0, 350.0), 70.0, 'T command post, eye height'),
        'n_t_cmd_air': ((-4300.0, 2050.0, 800.0), (-4800.0, 2550.0, 300.0), 60.0, 'T command post from the air'),
        # CT firebase (z 620): revetment CT-R, blast wall CT screen, CT-G, wire line CT-W
        'n_ct_revet': ((4290.0, -3560.0, 684.0), (4470.0, -3800.0, 670.0), 70.0, 'CT firebase revetment CT-R'),
        'n_ct_revet_e': ((4600.0, -2700.0, 684.0), (4880.0, -2450.0, 670.0), 70.0, 'CT firebase revetment CT-R, east'),
        'n_ct_blast': ((3700.0, -3000.0, 684.0), (3915.0, -3100.0, 690.0), 70.0, 'CT firebase blast wall (CT screen)'),
        'n_ct_gate': ((2880.0, -2540.0, 684.0), (3025.0, -2684.0, 660.0), 70.0, 'CT firebase gate CT-G'),
        'n_ct_air': ((3000.0, -4200.0, 1500.0), (3900.0, -2900.0, 620.0), 60.0, 'CT firebase ring from the air'),
        # helipads
        'n_pad_t_air': ((-2450.0, 2050.0, 1300.0), (-3330.0, 2510.0, 300.0), 60.0, 'T helipads from the air'),
        'n_pad_t1_eye': ((-2610.0, 2800.0, 364.0), (-2915.0, 3074.0, 310.0), 70.0, 'T helipad 1, eye height'),
        'n_pad_t2_eye': ((-3400.0, 1700.0, 364.0), (-3750.0, 1950.0, 310.0), 70.0, 'T helipad 2, eye height'),
        'n_pad_ct_air': ((5200.0, -2350.0, 1500.0), (4494.0, -2955.0, 620.0), 60.0, 'CT helipads from the air'),
        'n_pad_ct_eye': ((4200.0, -3030.0, 684.0), (4464.0, -3280.0, 630.0), 70.0, 'CT helipad, eye height'),
        # foot corners (F4 cameras) + an unchanged edge (a control)
        'n_sw_line': ((-3500.0, -2050.0, _gz(-3500.0, -2050.0) + 70.0), (-4150.0, -2650.0, _gz(-4150.0, -2650.0) + 160.0), 70.0, 'SW foot corner, along the line'),
        'n_sw_air': ((-2500.0, -1300.0, 1500.0), (-3800.0, -3000.0, 150.0), 60.0, 'SW foot corner from the air'),
        'n_ne_line': ((3500.0, 2100.0, _gz(3500.0, 2100.0) + 70.0), (4100.0, 2700.0, _gz(4100.0, 2700.0) + 160.0), 70.0, 'NE foot corner, along the line'),
        'n_ne_air': ((2700.0, 1300.0, 1500.0), (3800.0, 3000.0, 150.0), 60.0, 'NE foot corner from the air'),
        'n_ct_east_edge': ((4700.0, -1800.0, 687.0), (5250.0, -1500.0, 450.0), 70.0, 'The east edge past the firebase (control)'),
        # gopura Khmer lintel doors (E2 cameras) + temple D west gopura
        'n_gop_s_eye': _cam((-10.0, -1930.0), (-93.0, -1540.0), 64.0, 190.0, 68.0) + ('South gopura lintel door',),
        'n_gop_s_close': _cam((-30.0, -1740.0), (15.0, -1600.0), 64.0, 190.0, 70.0) + ('South gopura lintel, close',),
        'n_gop_n_eye': _cam((-110.0, 1930.0), (-187.5, 1540.0), 64.0, 190.0, 68.0) + ('North gopura lintel door',),
        'n_gop_w_eye': _cam((-1830.0, -930.0), (-1440.0, -983.6), 64.0, 190.0, 68.0) + ('West gopura lintel door',),
        'n_gop_ringn': ((-180.0, 4120.0, 600.0), (-300.0, 4488.0, 640.0), 68.0, 'Ring blind gate north (block-scale stone)'),
        # firebase M2 seat (mv_mount_1 (3302, -1996, 683))
        'n_m2_seat': ((3335.0, -2046.0, 900.0), (3420.0, -2150.0, 620.0), 80.0, 'Firebase M2 seat from above'),
        'n_m2_eye': ((3420.0, -2110.0, 684.0), (3302.0, -1996.0, 670.0), 70.0, 'Firebase M2 seat, eye height'),
        }.items():
    SHOTS[_k] = dict(eye=tuple(map(float, _e)), tgt=tuple(map(float, _t)), fov=float(_f), label=_l, review=True)
# gen 11: six gen 10 job cameras stood inside a hull, a crown or a hut (CHECK_renders "Bad cameras"); moved to clear eyes. fc_ne / fc_nw were
# fc_se / fc_sw, and look at the cache where gen 10 put it, (-90, 3047)
for _k, (_e, _t, _f, _l) in {
        'j3_ct_wire': ((4032.6, -1617.1, 684.0), (4092.0, -1800.0, 645.0), 65.0, 'CT-W concertina from outside, north side, eye height'),
        'j3_ct_wire_air': ((4006.6, -1358.7, 950.0), (4092.0, -1800.0, 620.0), 60.0, 'CT-W concertina from the air, north side'),
        'j3_t_berm': ((-2692.4, 2222.7, 363.4), (-2950.0, 2253.0, 350.0), 65.0, 'T palisade berm from outside, east side, eye height'),
        'j3_t_berm_air': ((-4680.5, 1221.4, 700.0), (-4560.0, 1752.0, 330.0), 60.0, 'T palisade and berm from the air, south corner'),
        'fc_ne': ((16.1, 3153.1, 239.2), (-90.0, 3047.0, 130.0), 65.0, 'Flag C cache (closed crate, open NVA case) from the north-east'),
        'fc_nw': ((-196.1, 3153.1, 195.9), (-90.0, 3047.0, 130.0), 65.0, 'Flag C cache from the north-west'),
        }.items():
    SHOTS[_k] = dict(eye=_e, tgt=_t, fov=_f, label=_l, review=True)
LOBBY_SHOTS = ('lobby_ct', 'lobby_t')
SKY_SCALE = 16.0


def gz(x, y): return float(L.height(np.array([x]), np.array([y]))[0])


def rot_matrix(ang):
    p, y, r = (math.radians(a) for a in ang)
    cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array([[cp * cy, sp * sr * cy - cr * sy, sp * cr * cy + sr * sy], [cp * sy, sp * sr * sy + cr * cy, sp * cr * sy - sr * cy], [-sp, cp * sr, cp * cr]])


# ================================================================ scene (cached per vmap)
def load_scene(vmap, part='main'):
    """part 'main': everything above the lobby (the map); 'lobby': the briefing rooms under it (+ their light_omni2 lights);
    'all': no cut (the 3D skybox map)"""
    st = os.stat(vmap)
    os.makedirs(CACHE, exist_ok=True)
    # (round 4) rows are 16 wide now (the vertex tint's alpha kept: overlays fade their edges with it), props carry their fade
    # distance and the scene lists particle systems: a new cache name ('_r4'), older 15-wide pickles are left alone
    cp = os.path.join(CACHE, 'scene_%d_%d%s_r5.pkl' % (st.st_size, int(st.st_mtime), '' if part == 'main' else '_' + part))
    cut = L.LOBBY_Z + 1500
    keep = (lambda z: z >= cut) if part == 'main' else (lambda z: z < cut) if part == 'lobby' else (lambda z: True)
    if os.path.exists(cp): return pickle.load(open(cp, 'rb'))
    import vmapedit as V
    t0 = time.time()
    m = V.Map(vmap)
    groups = {}            # material -> list of rows (3, 16): p 3, n 3, uv 2, paint 4, tint 3, tint alpha 1
    water = []

    def streams(arr_el):
        out = {}
        for s_ in m.g(arr_el, b'streams') or []:
            out[m.E[s_]['name'].decode()] = m.g(s_, b'data')
        return out
    for n, _ in m.walk():
        if m.type(n) != b'CMapMesh': continue
        md = m.g(n, b'meshData')
        if md is None or md < 0: continue
        mats = [x.decode().lower() for x in m.g(md, b'materials') or []]
        if not mats or all(k.startswith('materials/tools/') for k in mats): continue
        vs = streams(m.g(md, b'vertexData')); fvs = streams(m.g(md, b'faceVertexData')); fds = streams(m.g(md, b'faceData'))
        pos = next((v for k, v in vs.items() if k.startswith('position')), None)
        fei, evi, nxt, vdi, fdi, evdi = (m.g(md, k) for k in (b'faceEdgeIndices', b'edgeVertexIndices', b'edgeNextIndices', b'vertexDataIndices',
                                                              b'faceDataIndices', b'edgeVertexDataIndices'))
        if pos is None or fei is None: continue
        o = np.array(m.g(n, b'origin', [0, 0, 0]), float); a = m.g(n, b'angles', [0, 0, 0]); sc = np.array(m.g(n, b'scales', [1, 1, 1]), float)
        R = rot_matrix(a) if any(a) else np.eye(3)
        P = (np.array(pos, float) * sc) @ R.T + o
        if not keep(P[:, 2].max()): continue
        k_ = lambda s: next((np.array(v, float) for kk, v in fvs.items() if kk.startswith(s)), None)
        N, UV, BP, TI = k_('normal'), k_('texcoord'), k_('VertexPaintBlendParams'), k_('VertexPaintTintColor')
        if N is not None: N = N[:, :3] @ R.T
        mi = next((v for kk, v in fds.items() if kk.startswith('materialindex')), None)
        for f, he in enumerate(fei):
            mat = mats[mi[fdi[f]]] if mi is not None else mats[0]
            if mat.startswith('materials/tools/'): continue
            loop = []; h = he
            for _ in range(64):
                loop.append(h); h = nxt[h]
                if h == he: break
            vv = [vdi[evi[x]] for x in loop]; dd = [evdi[x] for x in loop]
            isw = 'water' in mat and 'mv_fall_' not in mat
            for j in range(1, len(loop) - 1):
                t = [0, j, j + 1]
                p = P[[vv[i] for i in t]]
                if isw: water.append(p); continue
                d = [dd[i] for i in t]
                nn = N[d] if N is not None else np.repeat(np.cross(p[1] - p[0], p[2] - p[0])[None], 3, 0)
                uv = UV[d][:, :2] if UV is not None else np.zeros((3, 2))
                bp = BP[d][:, :4] if BP is not None else np.zeros((3, 4))
                ti = (np.c_[TI[d][:, :3], TI[d][:, 3] if TI.shape[1] > 3 else np.ones(3)] if TI is not None and TI.ndim == 2 else np.ones((3, 4)))
                groups.setdefault(mat, []).append(np.concatenate([p, nn, uv, bp, ti], 1))
    props = []; lights = []; fx = []
    import lod_banyan
    canon = {lod_banyan.our_model(sm): sm for sm in lod_banyan.stock_models()}
    canon.update(__import__('mv_foliage_lod').canon())      # round 8: the wrappers of the ground foliage, palms and vines, judged as the stock plant
    for e in m.entities():
        cls = m.cls(e)
        if cls == 'info_particle_system' and keep(float(m.origin(e)[2])):       # (round 4) not drawn: review shots mark where they are
            fx.append(dict(o=[float(v) for v in m.origin(e)], effect=m.P(e, 'effect_name', '') or '', name=m.name(e)))
            continue
        if cls == 'light_omni2' and keep(float(m.origin(e)[2])):
            lights.append(dict(o=[float(v) for v in m.origin(e)], col=[float(v) for v in (m.P(e, 'color', '255 255 255') or '255 255 255').split()[:3]],
                               lm=float(m.P(e, 'brightness_lumens', '1000') or 1000), rng=float(m.P(e, 'range', '1000') or 1000)))
            continue
        if cls not in ('prop_static', 'prop_dynamic', 'prop_physics_override', 'prop_physics_multiplayer'): continue
        mdl = m.P(e, 'model', '') or ''
        if not mdl.endswith('.vmdl'): continue
        o = [float(v) for v in m.origin(e)]
        if not keep(o[2]): continue
        props.append(dict(model=canon.get(mdl, mdl), o=o, a=[float(v) for v in m.g(e, b'angles', [0, 0, 0])],
                          s=[float(v) for v in (m.g(e, b'scales', None) or (1, 1, 1))], cls=cls,
                          rc=m.P(e, 'rendercolor', '255 255 255') or '255 255 255', name=m.name(e), skin=m.P(e, 'skin', 'default') or 'default',
                          fmax=float(m.P(e, 'fademaxdist', '0') or 0)))
    sc_ = dict(groups={k: np.array(v, 'f4') for k, v in groups.items()}, water=np.array(water, 'f4').reshape(-1, 3, 3), props=props, lights=lights,
               fx=fx)
    pickle.dump(sc_, open(cp, 'wb'), protocol=4)
    print('scene: %d materials, %d tris, %d water, %d props, %d particle systems (%.0f s)' % (
        len(groups), sum(len(v) for v in groups.values()), len(water), len(props), len(fx), time.time() - t0), flush=True)
    return sc_


def sky_scene(vmap):
    """the 3D skybox map beside the main map, scaled to world size round the sky_camera (at 0 0 0, scale 16): world meshes, water
    and props. What falls inside the main map's square is dropped (CS2 draws the skybox behind the map; here a depth test decides).
    None when there is no skybox map."""
    p = os.path.join(os.path.dirname(os.path.abspath(vmap)), os.path.basename(vmap).replace('.vmap', '') + '_3dskybox.vmap')
    if not os.path.exists(p):
        p = os.path.join(ADDON, 'maps', 'mg_monsoon_3dskybox.vmap')
        if not os.path.exists(p): return None
    s = load_scene(p, 'all')
    k = SKY_SCALE
    hx, hy = LAND if t0('r') else (7424.0 + 64.0, 6400.0 + 64.0)
    inside = lambda c: (np.abs(c[..., 0]) < hx) & (np.abs(c[..., 1]) < hy)
    gone = (lambda T: inside(T[:, :, :2]).all(1)) if t0('r') else (lambda T: inside(T[:, :, :2].mean(1)))      # (round 7 T0) wholly inside
    groups = {}
    for mat, rows in s['groups'].items():
        r = rows.copy(); r[:, :, :3] *= k
        r = r[~gone(r)]
        if len(r): groups[mat] = r
    w = s['water'] * k; w = w[~gone(w)] if len(w) else w
    props = []
    for q in s['props']:
        o = [v * k for v in q['o']]
        if inside(np.array(o[:2])): continue
        props.append(dict(q, o=o, s=[v * k for v in q['s']], far=True))
    return dict(groups=groups, water=w, props=props)


# ================================================================ materials and textures
_VPK = {}


def vpk_index():
    if 'ix' not in _VPK:
        import vtexread as VT
        ix = VT.index()
        _VPK['ix'] = ix
        stem = {}
        for k in ix:
            if k.endswith('.vtex_c'):
                mm = re.match(r'(.*)_(tga|png|psd|jpg|exr)_[0-9a-f]{8}\.vtex_c$', k)
                if mm: stem.setdefault(mm.group(1), k)
        _VPK['stem'] = stem
    return _VPK['ix']


def parse_kv(text):
    return {k: v for k, v in re.findall(r'^[ \t]*"?([A-Za-z_]\w*)"?[ \t]+"?([^"\n]*?)"?[ \t]*$', text, re.M)}


def vmat_c_params(vmat):
    """(round 4) a compiled stock material's own parameters, read through tools/vmatc.py (kv3bin):
    (shader, int params, float params, vector params, texture params) or None"""
    try:
        import vtexread as VT, vmatc
        kv = vmatc.parse(VT.vpk_read(vmat + '_c'))
    except Exception:
        return None
    I = {q['m_name']: int(q['m_nValue']) for q in kv.get('m_intParams') or []}
    F = {q['m_name']: float(q['m_flValue']) for q in kv.get('m_floatParams') or []}
    Vv = {q['m_name']: [float(x) for x in q['m_value']] for q in kv.get('m_vectorParams') or []}
    T = {q['m_name']: q['m_pValue'] for q in kv.get('m_textureParams') or []}
    return str(kv.get('m_shaderName') or ''), I, F, Vv, T


def blend_params(shader, I, F, Vv, T, own=False):
    """(round 4) how a material blends, from its own parameters (stock: the compiled vmat_c's; ours: the vmat's):
    mode 'opaque' | 'blend' (alpha over: F_TRANSLUCENT, F_BLEND_MODE 1; F_BLEND_MODE 2 = alpha test, drawn as a soft-edged blend at
    g_flAlphaTestReference, as the anti-aliased overlay edge) | 'add' (F_ADDITIVE_BLEND, F_BLEND_MODE 4) | 'mod2x' (F_BLEND_MODE 3:
    the destination times 2 x the texture; 0.5 grey changes nothing); csgo_effects' depth feather (g_flFeatherDistance), near-camera
    fade (g_flFadeDistance / Falloff / Min / Max), fresnel fade (g_flFresnelExponent / Min / Max) and mask textures (g_tMask1-3 at
    g_vMask<n>Scale, not panned: time 0); F_PAINT_VERTEX_COLORS (vertex tint + alpha); F_TEXTURE_ANIMATION's cell grid (frame 0)."""
    bm = int(I.get('F_BLEND_MODE', 0) or 0)
    b = dict(mode='opaque', aref=-1.0, opac=float(F.get('g_flOpacityScale', 1.0)), vcol=bool(I.get('F_PAINT_VERTEX_COLORS')),
             unlit=(not own) and ('effects' in shader or 'unlit' in shader), feather=0.0, fade=None, fres=None, masks=[], grid=None,
             boost=float(F.get('g_flColorBoost', 1.0)), gain=1.0, ctint=None)
    if I.get('F_ADDITIVE_BLEND') or bm == 4: b['mode'] = 'add'
    elif bm == 3: b['mode'] = 'mod2x'
    elif bm == 1 or I.get('F_TRANSLUCENT'): b['mode'] = 'blend'
    elif bm == 2: b['mode'] = 'blend'; b['aref'] = float(F.get('g_flAlphaTestReference', 0.5))
    if own and b['mode'] == 'add': b['gain'] = 0.45               # ours (the falls' foam / drift): as the renderer drew them before round 4
    if I.get('F_DEPTH_FEATHER'): b['feather'] = float(F.get('g_flFeatherDistance', 0.0))
    if 'g_flFadeDistance' in F:
        b['fade'] = (F['g_flFadeDistance'], F.get('g_flFadeFalloff', 1.0), F.get('g_flFadeMin', 0.0), F.get('g_flFadeMax', 1.0))
    if 'g_flFresnelExponent' in F and 'effects' in shader:
        b['fres'] = (F['g_flFresnelExponent'], F.get('g_flFresnelMin', 0.0), F.get('g_flFresnelMax', 1.0))
    for i in (1, 2, 3):
        t = T.get('g_tMask%d' % i) or T.get('TextureMask%d' % i)
        if t and not str(t).startswith('['):
            sc_ = (Vv.get('g_vMask%dScale' % i) or [1.0, 1.0])[:2]
            b['masks'].append((t, (float(sc_[0]), float(sc_[1]))))
    if I.get('F_TEXTURE_ANIMATION') and Vv.get('g_vAnimationGrid'):
        g = Vv['g_vAnimationGrid'][:2]
        if g[0] >= 1 and g[1] >= 1: b['grid'] = (float(g[0]), float(g[1]))
    if Vv.get('g_vColorTint'): b['ctint'] = tuple(float(x) for x in Vv['g_vColorTint'][:3])
    if I.get('F_TWOTEXTURE') and own:             # 23 Dec: csgo_unlitgeneric's second texture (same UV, its own scale) multiplies the first
        t2 = T.get('Texture2Translucency' if b['mode'] == 'blend' else 'Texture2Color')
        if t2 and not t2.startswith('['): s2 = (Vv.get('g_vTex2CoordScale') or [1.0, 1.0])[:2]; b['masks'] = [(t2, (float(s2[0]), float(s2[1])))]
    m_ = re.search(r'float2\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)', str(T.get('g_vTexCoordOffset', '') or '')) if own else None
    b['scroll'] = (float(m_.group(1)), float(m_.group(2))) if m_ else None
    b['nofog'] = own and int(I.get('g_bFogEnabled', 1) or 0) == 0 and 'unlit' in shader      # 23 Dec: the skybox's painted layers carry their own haze
    if b['nofog']: b['unlit'] = True                  # ... and no light: shaded flat they read as pale faceted rocks the game does not show
    return b


def _own_params(kv):
    """an uncompiled vmat's key values split as vmat_c_params gives them"""
    I, F, Vv, T = {}, {}, {}, {}
    for k, v in kv.items():
        if k.startswith('F_') or k.startswith('g_n') or k.startswith('g_b'):
            try: I[k] = int(float(v))
            except ValueError: pass
        elif k.startswith('g_fl') or k.startswith('g_f'):
            try: F[k] = float(v.strip('[]').split()[0])
            except (ValueError, IndexError): pass
        elif k.startswith('g_v'):
            try: Vv[k] = [float(x) for x in v.strip('[]').split()]
            except ValueError: T[k] = v           # a DynamicParams expression (the scroll)
        elif k.startswith('Texture') or k.startswith('g_t'):
            T[k] = v
    return kv.get('shader', ''), I, F, Vv, T


_VMAT = {}


def vmat_info(vmat):
    """dict(layers=[{c, n, h, scale, rot}], blend, alpha, translucent, overlay, tint, mode, ...: blend_params()); memoised"""
    key = vmat.replace('\\', '/').lower()
    if key not in _VMAT: _VMAT[key] = _vmat_info(key)
    return _VMAT[key]


def _finish(info, b):
    """(round 4) fold blend_params() into the info dict; translucent / additive kept for older readers"""
    if b['mode'] == 'opaque' and 'mv_fall_' in info['name'] and info.get('translucent'): b['mode'] = 'blend'
    info.update(b)
    info['translucent'] = b['mode'] != 'opaque'
    info['additive'] = b['mode'] == 'add'
    return info


def _vmat_info(vmat):
    vmat = vmat.replace('\\', '/').lower()
    own = os.path.join(ADDON, vmat)
    info = dict(layers=[], blend=False, alpha=False, translucent=False, overlay=None, tint=(1.0, 1.0, 1.0), name=vmat)
    if os.path.exists(own):
        kv = parse_kv(open(own, encoding='utf-8', errors='ignore').read())
        info['blend'] = 'environment_blend' in kv.get('shader', '') or 'TextureColor2' in kv
        for i in ('', '1', '2', '3'):
            c = kv.get('TextureColor' + i)
            if not c or c.startswith('['): continue
            if i == '3' and kv.get('F_ENABLE_LAYER_3') != '1': continue
            def num(k, d):
                v = kv.get(k + i, d)
                try: return float(v.strip('[]').split()[0])
                except Exception: return float(d.strip('[]').split()[0])
            tr = kv.get('TextureTranslucency' + i)
            if tr and not tr.startswith('['): c = c + '|' + tr           # alpha from its own texture
            info['layers'].append(dict(c=c, n=kv.get('TextureNormal' + i), h=kv.get('TextureHeight' + i), scale=num('g_vTexCoordScale', '1'),
                                       rot=num('g_flTexCoordRotation', '0'), soft=num('g_flBlendSoftness', '0.2'), bri=num('g_fTextureColorBrightness', '1')))
        info['alpha'] = kv.get('F_ALPHA_TEST') == '1'
        info['noflip'] = kv.get('F_DONT_FLIP_BACKFACE_NORMALS') == '1'
        if info['alpha'] and t0('a'):
            try: info['alpha'] = max(float(kv.get('g_flAlphaTestReference', '0.5')), 0.05)      # (round 7 T0) the cutoff itself (truthy)
            except ValueError: info['alpha'] = 0.5
        info['translucent'] = kv.get('F_TRANSLUCENT') == '1' or kv.get('F_BLEND_MODE', '0') in ('1', '4')
        info['additive'] = kv.get('F_BLEND_MODE') == '4'
        if kv.get('F_SHARED_COLOR_OVERLAY') == '1':
            info['overlay'] = dict(c=kv.get('TextureSharedColorOverlay'), scale=float(kv.get('g_vOverlayTexCoordScale', '[1').strip('[]').split()[0]),
                                   rot=float(kv.get('g_flOverlayTexCoordRotation', '0')))
        t = kv.get('g_vColorTint')
        if t:
            try: info['tint'] = tuple(float(v) for v in t.strip('[]').split()[:3])
            except Exception: pass
        b = blend_params(*_own_params(kv), own=True)
        if b['mode'] != 'opaque' and not info['layers'] and kv.get('g_tColor'):      # a decompiled stock material (g_tColor "...vtex_c")
            info['layers'].append(dict(c=kv['g_tColor'][:-2] if kv['g_tColor'].endswith('_c') else kv['g_tColor'], n=None, h=None,
                                       scale=1.0, rot=0.0, soft=0.2, bri=1.0))
        return _finish(info, b)
    # Valve's: the compiled material's texture references
    import vtexread as VT
    try:
        data = VT.vpk_read(vmat + '_c')
    except Exception:
        return info
    refs = VT.refs(data)
    col = [r for r in refs if re.search(r'(_color|albedo|_diffuse|_basecolor|_col)', r)]
    nrm = [r for r in refs if '_normal' in r]
    if col and 'blend' in vmat and len(col) > 1:
        # (overhaul 7b) the compiled refs come in alphabetical order, not layer order: 'hr_ancient_blend_wall_stone_04_grey-moss-wet-b'
        # listed ground_moss first, so paint 0 drew moss and 1 stone (inverted against the game). Order by the name's <A>-<B> parts.
        nm_ = vmat.split('/')[-1].split('blend_', 1)[-1]
        parts = nm_.split('-')
        if len(parts) >= 2:
            ta = set(re.findall(r'[a-z]+\d*', parts[0])) - {'hr', 'ancient', 'wet'}
            fa = parts[0].replace('_', '')
            def sc(r):
                fn = r.split('/')[-1].replace('_', '')
                return (100 if fa in fn else 0) + len(ta & set(re.findall(r'[a-z]+\d*', r.split('/')[-1])))
            def base(r): return re.sub(r'_(color|normal|albedo|diffuse|basecolor|col)_.*$', '', r)
            if sc(col[1]) > sc(col[0]):
                col = [col[1], col[0]] + col[2:]
                nrm = sorted(nrm, key=lambda r: 0 if base(r) == base(col[0]) else 1)
    if col:
        # a blend material lists layer 1 first; take its colour (and normal)
        info['layers'].append(dict(c=col[0], n=nrm[0] if nrm else None, h=None, scale=1.0, rot=0.0, soft=0.2, bri=1.0))
        if len(col) > 1 and 'blend' in vmat:
            info['blend'] = True
            info['layers'].append(dict(c=col[1], n=nrm[1] if len(nrm) > 1 else None, h=None, scale=1.0, rot=0.0, soft=0.2, bri=1.0))
    nm = vmat.split('/')[-1]
    info['alpha'] = any(k in nm for k in FOLIAGE) and 'wall' not in nm and 'stone' not in nm
    info['translucent'] = 'glass' in nm
    pv = vmat_c_params(vmat)
    if pv is None:
        return _finish(info, dict(mode='blend' if info['translucent'] else 'opaque', aref=-1.0, opac=1.0, vcol=False, unlit=False, feather=0.0,
                                  fade=None, fres=None, masks=[], grid=None, boost=1.0, gain=1.0, ctint=None))
    shader, I, F, Vv, T = pv
    b = blend_params(shader, I, F, Vv, T)
    if I.get('F_ALPHA_TEST'): info['alpha'] = True
    if t0('a'): info['alpha'] = max(float(F.get('g_flAlphaTestReference', 0.5)), 0.05) if I.get('F_ALPHA_TEST') else False    # (round 7 T0) not by name
    if b['mode'] != 'opaque':
        # (round 4) blended stock materials: their own colour texture (a puddle's g_tColor is its translucency picture, no '_color'
        # in the name) and tint; opaque ones keep the texture-reference reading above
        if T.get('g_tColor'):
            info['layers'] = [dict(c=T['g_tColor'], n=T.get('g_tNormal'), h=None, scale=1.0, rot=0.0, soft=0.2, bri=1.0)]
            info['blend'] = False
        if b['ctint']: info['tint'] = b['ctint']
    return _finish(info, b)


def load_image(path, maxw=1024):
    """a texture as RGBA PIL: our png / tga under out/addon, a Valve .vtex (compiled, from pak01) or a source path Valve compiled"""
    if not path: return None
    path = path.replace('\\', '/').lower()
    if '|' in path:                                              # colour|translucency: the second picture's grey becomes the alpha
        a, b = path.split('|', 1)
        ia = load_image(a, maxw); ib = load_image(b, maxw)
        if ia is None: return None
        if ib is not None:
            ia = ia.copy(); ia.putalpha(ib.convert('L').resize(ia.size))
        return ia
    key = hashlib.md5(('%s|%d' % (path, maxw)).encode()).hexdigest()
    cp = os.path.join(CACHE, 'tex', key + '.png'); stem = None
    own = os.path.join(ADDON, path)
    if t0('t'):
        # (round 7 T0) ours: the source's time and size are in the name, so a changed texture is read again (its older pictures go);
        # stock: a picture older than pak01 is decoded again
        if os.path.exists(own) and not path.endswith('.vtex'):
            st = os.stat(own); stem = os.path.join(CACHE, 'tex', key); cp = '%s_%x_%x.png' % (stem, st.st_mtime_ns, st.st_size)
            if os.path.exists(cp): return Image.open(cp)
        elif os.path.exists(cp) and os.path.getmtime(cp) > os.path.getmtime(PAK): return Image.open(cp)
    elif os.path.exists(cp): return Image.open(cp)
    im = None
    if os.path.exists(own) and not path.endswith('.vtex'):
        try: im = Image.open(own).convert('RGBA')
        except Exception: im = None
    if im is None:
        import vtexread as VT
        vpk_index()
        cand = None
        if path.endswith('.vtex'): cand = path + '_c'
        else: cand = _VPK['stem'].get(os.path.splitext(path)[0])
        if cand and cand in _VPK['ix']:
            data = VT.vpk_read(cand)
            for mip in range(0, 6):
                try:
                    im = VT.decode_vtex(data, mip)
                except Exception:
                    im = None; break
                if im.size[0] <= maxw: break
            if im is not None: im = im.convert('RGBA')
    if im is None: return None
    if im.size[0] > maxw: im = im.resize((maxw, max(1, int(im.size[1] * maxw / im.size[0]))), Image.LANCZOS)
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    if stem:
        for f in glob.glob(stem + '*.png'):
            try: os.remove(f)
            except OSError: pass
    tmp = cp + '.%d.tmp' % os.getpid(); im.save(tmp, 'PNG')          # (round 7 T0) whole files only: several renders may share the cache
    try: os.replace(tmp, cp)
    except OSError: pass
    return im


# ================================================================ model meshes
_MODEL = {}


# glTF reader for Source2Viewer exports (from the overhaul 5 stock contact sheet, out/scratch_ov5/stock/ancient/sheet.py)
CT = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def load_glb(path, extra=False):
    """[(P, N, T, I, texture)] in Source units; extra=True adds (vmat name from the export's material extras, vertex colour COLOR_0
    (n, 4) 0..1 or None) to each (round 4); extra=2 also its alpha cutoff (round 7 T0: the glTF alphaMode; 0 = no alpha test)"""
    b = open(path, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n])
    o = 20 + n; bn = struct.unpack('<I', b[o:o + 4])[0]; bin_ = b[o + 8:o + 8 + bn]

    def acc(i):
        a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
        off = bv.get('byteOffset', 0) + a.get('byteOffset', 0); dt = CT[a['componentType']]; k = NC[a['type']]
        stride = bv.get('byteStride', 0); cnt = a['count']; isz = np.dtype(dt).itemsize * k
        if stride and stride != isz:
            raw = np.frombuffer(bin_, np.uint8, cnt * stride, off).reshape(cnt, stride)[:, :isz].copy()
            return raw.view(dt).reshape(cnt, k)
        return np.frombuffer(bin_, dt, cnt * k, off).reshape(cnt, k).copy()
    # node transforms (S2V puts meshes under nodes, possibly scaled/rotated)
    def nmat(nd):
        if 'matrix' in nd: return np.array(nd['matrix'], float).reshape(4, 4).T
        M = np.eye(4)
        if 'scale' in nd: M = np.diag(list(nd['scale']) + [1]) @ M
        if 'rotation' in nd:
            x, y, z, w = nd['rotation']
            R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
            R4 = np.eye(4); R4[:3, :3] = R; M = R4 @ M
        if 'translation' in nd: T = np.eye(4); T[:3, 3] = nd['translation']; M = T @ M
        return M
    inst = []
    def walk(ni, P):
        nd = j['nodes'][ni]; M = P @ nmat(nd)
        if 'mesh' in nd: inst.append((nd['mesh'], M, nd.get('name', '')))
        for c in nd.get('children', []): walk(c, M)
    for ni in j['scenes'][j.get('scene', 0)]['nodes']: walk(ni, np.eye(4))
    texcache = {}
    parts = []
    for mi, M, name in inst:
        m = j['meshes'][mi]
        if 'lod' in (m.get('name', '') + name).lower() and not (m.get('name', '') + name).lower().endswith('lod0') and 'lod0' not in (m.get('name', '') + name).lower():
            pass
        for p in m['primitives']:
            P = acc(p['attributes']['POSITION']).astype(float); N = acc(p['attributes']['NORMAL']).astype(float)
            T = acc(p['attributes']['TEXCOORD_0']) if 'TEXCOORD_0' in p['attributes'] else np.zeros((len(P), 2), np.float32)
            I = acc(p['indices']).reshape(-1).astype(np.uint32)
            P = (np.c_[P, np.ones(len(P))] @ M.T)[:, :3]; N = N @ M[:3, :3].T
            tex = None
            mat = j['materials'][p['material']] if 'material' in p else None
            vmn = (((mat or {}).get('extras') or {}).get('vmat') or {}).get('Name')
            VC = None
            if 'COLOR_0' in p['attributes']:
                ca = j['accessors'][p['attributes']['COLOR_0']]
                VC = acc(p['attributes']['COLOR_0']).astype(float)
                if ca['componentType'] == 5121: VC = VC / 255.0
                elif ca['componentType'] == 5123: VC = VC / 65535.0
                if VC.shape[1] == 3: VC = np.c_[VC, np.ones(len(VC))]
            if mat and 'baseColorTexture' in mat.get('pbrMetallicRoughness', {}):
                uri = j['images'][j['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]['source']].get('uri')
                if uri:
                    tp = os.path.join(os.path.dirname(path), uri)
                    if tp not in texcache: texcache[tp] = Image.open(tp).convert('RGBA') if os.path.exists(tp) else None
                    tex = texcache[tp]
            am = (mat or {}).get('alphaMode', 'OPAQUE')
            cut = max(float((mat or {}).get('alphaCutoff', 0.5)), 0.05) if am == 'MASK' else 0.45 if am == 'BLEND' else 0.0
            parts.append((P, N, T, I, tex, vmn, VC, cut))
    out = []
    for P, N, T, I, tex, vmn, VC, cut in parts:  # glTF Y-up metres -> Source Z-up inches
        Pz = np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1) / 0.0254
        Nz = np.stack([N[:, 0], -N[:, 2], N[:, 1]], 1)
        out.append((Pz.astype('f4'), Nz.astype('f4'), T.astype('f4'), I, tex) + ((vmn, VC) if extra else ()) + ((cut,) if extra == 2 else ()))
    return out


def find_glb(model):
    rel = model[:-5] + '.glb'
    for r in STOCK_GLB:
        p = os.path.join(r, rel)
        if os.path.exists(p): return p
    n = os.path.basename(rel)
    for r in STOCK_GLB:
        for p in glob.glob(os.path.join(r, '**', n), recursive=True): return p
    return None


def smd_parts(path, remap):
    """[(P (n,3,3), N (n,3,3), UV (n,3,2), vmat)] of an SMD, model space ((-y, x, z) as view_world.smd_mesh)"""
    parts = {}; cur = None; buf = []; intri = False
    for line in open(path, errors='ignore'):
        q = line.split()
        if not intri:
            if line.strip() == 'triangles': intri = True
            continue
        if len(q) >= 9 and q[0].lstrip('-').isdigit():
            try:
                v = [float(x) for x in q[1:9]]
            except ValueError: continue
            buf.append(v)
            if len(buf) == 3:
                parts.setdefault(cur, []).append(buf); buf = []
        elif len(q) == 1 and q[0] != 'end':
            cur = q[0]; buf = []
    out = []
    for mat, tris in parts.items():
        a = np.array(tris, float)                            # (n, 3, 8)
        P = np.stack([-a[:, :, 1], a[:, :, 0], a[:, :, 2]], -1); N = np.stack([-a[:, :, 4], a[:, :, 3], a[:, :, 5]], -1)
        UV = np.stack([a[:, :, 6], 1.0 - a[:, :, 7]], -1)
        ml = (mat or '').lower()
        vm = next((remap[k] for k in (ml, ml + '.vmat', os.path.basename(ml), os.path.basename(ml) + '.vmat') if k in remap), None)
        if vm is None:
            vm = remap.get('__default__') or ('materials/' + mat if mat.endswith('.vmat') else None)
        out.append((P, N, UV, vm))
    return out


def _own_groups(txt):
    """(round 7 T0) a vmdl's material groups: [(name, {from: to})], the default group first"""
    out = []
    for q in re.finditer(r'_class\s*=\s*"(Default)?MaterialGroup"', txt):
        i = txt.rfind('{', 0, q.start()); n = 0; j = i
        while j < len(txt):
            n += (txt[j] == '{') - (txt[j] == '}')
            if n == 0: break
            j += 1
        b = txt[i:j]; nm = re.search(r'\bname\s*=\s*"([^"]*)"', b)
        g = ('default' if q.group(1) else nm.group(1).lower() if nm else '', {a.lower(): c.lower() for a, c in re.findall(r'from\s*=\s*"([^"]*)"\s*to\s*=\s*"([^"]*)"', b)})
        if q.group(1): out.insert(0, g)
        else: out.append(g)
    return out


def _pick_group(groups, skin):
    """the group a prop's skin key names (or numbers), None = the default one"""
    s = (skin or 'default').lower()
    i = next((i for i, g in enumerate(groups) if g[0] == s), None)
    if i is None and s.isdigit() and int(s) < len(groups): i = int(s)
    return groups[i][1] if i else None


_SGROUP = {}


def stock_model(model):
    """the stock model behind a path: itself, or for one of our wrappers round a Valve mesh the pak01 model of that name; None"""
    ix = vpk_index()
    if model + '_c' in ix: return model
    b = '/' + os.path.basename(model) + '_c'
    return next((k[:-2] for k in ix if k.endswith(b) and k.startswith('models/')), None)


def skin_remap(model, skin):
    """(round 7 T0) {default material: this skin's material} of a stock model, from the material groups in its vmdl_c; {} = as exported"""
    if (skin or 'default').lower() == 'default' or not t0('s'): return {}
    if model not in _SGROUP:
        _SGROUP[model] = []
        try:
            import vtexread as VT, vmatc
            _SGROUP[model] = [(str(g['m_name']).lower(), [str(x).lower() for x in g['m_materials']])
                              for g in vmatc.parse(VT.vpk_read(stock_model(model) + '_c')).get('m_materialGroups') or []]
        except Exception as e: print('skins of %s not read: %s' % (model, e), flush=True)
    g = _SGROUP[model]; pick = _pick_group(g, skin)
    return {a: b for a, b in zip(g[0][1], pick) if a != b} if pick else {}


def skin_material(vmat):
    """(round 7 T0) how a skin's stock material is drawn: (layers, facing) with its first layer, plus the layer it puts on upward faces
    (F_BLEND_BY_FACING_DIRECTION_n: top moss, dust; the mask is approximated from its spread and falloff). A layer that only vertex
    paint would show is left out: these models have no paint stream."""
    pv = vmat_c_params(vmat)
    if pv is None: return vmat_info(vmat)['layers'][:1], None
    _, I, F, Vv, T = pv

    def lay(n):
        c = T.get('g_tColor%d' % n) or (T.get('g_tColor') if n == 1 else None)
        return dict(c=c, n=None, h=None, scale=float((Vv.get('g_vTexCoordScale%d' % n) or [1.0])[0]), rot=0.0, soft=0.2,
                    bri=float(F.get('g_fTextureColorBrightness%d' % n, 1.0))) if c else None
    a = lay(1)
    if a is None: return vmat_info(vmat)['layers'][:1], None
    for n in (3, 2):
        if I.get('F_BLEND_BY_FACING_DIRECTION_%d' % n) and (n == 2 or I.get('F_ENABLE_LAYER_3')) and lay(n):
            return [a, lay(n)], (1.0 - float(F.get('g_flFacingDirectionMaskSpread%d' % n, 0.5)), max(float(F.get('g_vFacingDirectionMaskFalloff%d' % n, 0.2)), 0.05))
    return [a], None


def _skey(model, skin): return model + '#' + skin.lower() if (skin or 'default').lower() != 'default' and t0('s') else model


def model_parts(model, skin='default'):
    """[(P, N, UV, texture key, alpha cutoff (0 / False: none), tint)] in model space; model_extra() gives each part's material and
    vertex colour, model_skin() the layers a skin draws"""
    k = _skey(model, skin)
    if k not in _MODEL: _MODEL[k], _MODELX[k], _MODELS[k] = _model_parts(model, skin)
    return _MODEL[k]


_MODELS = {}


def model_skin(model, skin='default'):
    """[(layers, facing) or None] per model_parts() part: the skin's own look where it is not the default one"""
    model_parts(model, skin); k = _skey(model, skin)
    return _MODELS.get(k) or [None] * len(_MODEL.get(k) or [])


def _model_parts(model, skin):
    parts = []; extra = []; skins = []
    if model == 'models/mv/fx/lightshaft/lightshaft.vmdl':          # mv_atmos' own light-shaft card: a DMX with vertex alpha
        import mv_atmos as AT
        P, UV, A, Q = AT.card_grid(); I = np.array([t for q in Q for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))]); info = vmat_info(AT.SHAFT_MAT)
        VC = np.c_[np.ones((len(P), 3)), A]
        return [(P[I], np.tile((0.0, -1.0, 0.0), (len(I), 3, 1)), UV[I], info['layers'][0]['c'], False, (1, 1, 1))], [(info, VC[I])], [None]
    vmdl = os.path.join(ADDON, model)
    if os.path.exists(vmdl):
        txt = open(vmdl, encoding='utf-8', errors='ignore').read()
        remap = {}; groups = _own_groups(txt) if t0('s') else []
        # (round 7 T0) the default group's remaps only (every group's went into one table before: the last one won), then the prop's skin
        for fr, to in (groups[0][1].items() if groups and groups[0][0] == 'default' else re.findall(r'from\s*=\s*"([^"]*)"\s*to\s*=\s*"([^"]*)"', txt)):
            remap[fr.lower()] = to.lower(); remap[os.path.basename(fr).lower()] = to.lower()
        sk = _pick_group(groups, skin) or {}
        gd = re.search(r'global_default_material\s*=\s*"([^"]+)"', txt)
        if gd: remap['__default__'] = gd.group(1).lower()
        files = re.findall(r'filename\s*=\s*"([^"]+\.smd)"', txt)
        files = [f for f in files if 'hull' not in f and 'phys' not in f]
        if files:
            sp = os.path.join(ADDON, files[0])
            if os.path.exists(sp):
                for P, N, UV, vm in smd_parts(sp, remap):
                    vm = sk.get(vm, vm)
                    info = vmat_info(vm) if vm else dict(layers=[], alpha=False, tint=(1, 1, 1))
                    c = info['layers'][0]['c'] if info['layers'] else None
                    al = info.get('alpha', False)
                    if not t0('a'): al = al or any(k in (vm or '') for k in ('foliage', 'leaf', 'frond', 'grass', 'fern'))
                    parts.append((P, N, UV, c, al, info.get('tint', (1, 1, 1))))
                    extra.append((info if info.get('mode', 'opaque') != 'opaque' else None, None)); skins.append(None)
    if not parts:
        g = find_glb(model)
        if g:
            nm = os.path.basename(model).lower(); smap = skin_remap(model, skin)
            for P, N, T, I, tex, vmn, VC, cut in load_glb(g, extra=2):
                I = np.asarray(I, np.int64).reshape(-1, 3)
                Pv = np.c_[-P[:, 1], P[:, 0], P[:, 2]].astype(float); Nv = np.c_[-N[:, 1], N[:, 0], N[:, 2]].astype(float)
                key = None
                if tex is not None:
                    raw = tex.tobytes()
                    key = 'glb:' + hashlib.md5((raw if t0('t') else raw[:4096]) + str(tex.size).encode()).hexdigest()
                    _GLBTEX[key] = tex
                alpha = cut if t0('a') else any(k in nm for k in FOLIAGE)
                sm = smap.get((vmn or '').lower()); ls = skin_material(sm) if sm else None
                if ls and ls[0]:
                    key = ls[0][0]['c']; vmn = sm
                    if t0('a'): alpha = vmat_info(sm).get('alpha', False)
                skins.append(ls if ls and ls[0] else None)
                parts.append((Pv[I], Nv[I], np.asarray(T, float)[I], key, alpha, (1, 1, 1)))
                # (round 4) the exported material's own vmat_c says how it blends (the light shaft: csgo_effects additive)
                mi = vmat_info(vmn) if vmn else None
                extra.append((mi if mi and mi.get('mode', 'opaque') != 'opaque' else None, VC[I] if VC is not None else None))
    return parts, extra, skins


_MODELX = {}


def model_extra(model, skin='default'):
    """[(blended material info or None, vertex colour (n, 3, 4) or None)] per model_parts() part (round 4)"""
    model_parts(model, skin); k = _skey(model, skin)
    return _MODELX.get(k) or [(None, None)] * len(_MODEL.get(k) or [])


_GLBTEX = {}


def stock_wanted(sc, centre, rng):
    """stock models near centre with no glb yet"""
    need = set()
    for p in sc['props']:
        if math.hypot(p['o'][0] - centre[0], p['o'][1] - centre[1]) > rng: continue
        mdl = p['model']
        own = os.path.join(ADDON, mdl)
        if os.path.exists(own) and '.smd"' in open(own, encoding='utf-8', errors='ignore').read(): continue
        if find_glb(mdl) is not None: continue
        if os.path.exists(own):                     # one of our wrappers round a Valve mesh (stock_lod): export the Valve model of that name
            ix = vpk_index(); b = '/' + os.path.basename(mdl) + '_c'
            hit = next((k[:-2] for k in ix if k.endswith(b) and k.startswith('models/')), None)
            if hit: need.add(hit)
        else: need.add(mdl)
    return sorted(need)


def export_stock(models):
    od = os.path.join(CACHE, 'glb'); os.makedirs(od, exist_ok=True)
    for i, mdl in enumerate(models):
        r = subprocess.run([S2V, '-i', PAK, '-f', mdl + '_c', '-o', od, '--gltf_export_format', 'glb', '--gltf_export_materials'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=240)
        print('export %d/%d %s -> %s' % (i + 1, len(models), mdl, 'ok' if find_glb(mdl) else 'MISSING (exit %d)' % r.returncode), flush=True)


# ================================================================ renderer
VS = """#version 330
uniform mat4 mvp; uniform mat4 lvp;
in vec3 p; in vec3 n; in vec2 uv; in vec4 bp; in vec4 ti;
out vec3 vp; out vec3 vn; out vec2 vuv; out vec4 vbp; out vec4 vti; out vec4 vl;
void main(){ vp = p; vn = n; vuv = uv; vbp = bp; vti = ti; vl = lvp * vec4(p, 1.0); gl_Position = mvp * vec4(p, 1.0); }"""
# (round 7 T0) opaque props: one copy of the mesh, a row per prop (rotation x scale + origin, scale, tint)
VSI = """#version 330
uniform mat4 mvp; uniform mat4 lvp;
in vec3 p; in vec3 n; in vec2 uv; in vec4 i0; in vec4 i1; in vec4 i2; in vec3 isc; in vec4 iti;
out vec3 vp; out vec3 vn; out vec2 vuv; out vec4 vbp; out vec4 vti; out vec4 vl;
void main(){ vec4 q = vec4(p, 1.0); vp = vec3(dot(i0, q), dot(i1, q), dot(i2, q)); vec3 m = n / isc; vn = vec3(dot(i0.xyz, m), dot(i1.xyz, m), dot(i2.xyz, m));
  vuv = uv; vbp = vec4(0.0); vti = iti; vl = lvp * vec4(vp, 1.0); gl_Position = mvp * vec4(vp, 1.0); }"""
VSSI = """#version 330
uniform mat4 lvp; in vec3 p; in vec2 uv; in vec4 i0; in vec4 i1; in vec4 i2; out vec2 vuv;
void main(){ vuv = uv; vec4 q = vec4(p, 1.0); gl_Position = lvp * vec4(dot(i0, q), dot(i1, q), dot(i2, q), 1.0); }"""
# (round 4) mode 0 opaque, 1 alpha over (premultiplied out; aref >= 0: the soft alpha test of an F_BLEND_MODE 2 overlay), 2 additive,
# 3 mod2x; csgo_effects' masks, near-camera fade, fresnel fade and depth feather (against the opaque + water depth, sdepth)
FS = """#version 330
uniform sampler2D c1, n1, h1, c2, n2, h2, c3, n3, h3, ov, shadow, m1, m2, m3, sdepth;
uniform vec4 xf1, xf2, xf3, xfo;          // scale, rotation (deg), softness, brightness
uniform int nl; uniform float ovon, alphatest, hasn, ground;
uniform vec3 eye, sun, sunc, skyc, fogc, tint; uniform float fogd, fogmax, top;
uniform float noflip; uniform float indoor; uniform int npl; uniform vec3 plp[4]; uniform vec3 plc[4];
uniform int mode, nmask; uniform float aref, opac, vcol, unlit, feather, ptint, boost, gain, hasfade, hasfres, persp_, zn, zf;
uniform float nofog; uniform vec2 scroll; uniform vec4 fade; uniform vec3 fres; uniform vec2 ms1, ms2, ms3, grid, vsize, facing;
in vec3 vp; in vec3 vn; in vec2 vuv; in vec4 vbp; in vec4 vti; in vec4 vl;
out vec4 o;
vec2 xf(vec2 uv, vec4 t){ float a = radians(t.y); vec2 q = uv - 0.5; q = mat2(cos(a), sin(a), -sin(a), cos(a)) * q; return q * t.x + 0.5; }
vec3 lin(vec3 c){ return pow(max(c, 0.0), vec3(2.2)); }
float lind(float d){ float z = d * 2.0 - 1.0; return 2.0 * zn * zf / (zf + zn - z * (zf - zn)); }
float shad(){
  vec3 q = vl.xyz / vl.w * 0.5 + 0.5; if (q.x < 0.0 || q.x > 1.0 || q.y < 0.0 || q.y > 1.0) return 1.0;
  float s = 0.0; vec2 ts = 1.0 / vec2(textureSize(shadow, 0));
  for (int i = -2; i <= 2; i++) for (int j = -2; j <= 2; j++) { float d = texture(shadow, q.xy + vec2(i, j) * ts * 1.2).r; s += (q.z - 0.0009 > d) ? 0.0 : 1.0; }
  return s / 25.0; }
void main(){
  vec2 uv0 = vuv;
  if (grid.x > 0.5) uv0 = clamp(vuv, 0.004, 0.996) / grid;           // F_TEXTURE_ANIMATION: frame 0, the top-left cell
  vec2 u1 = xf(uv0, xf1) + scroll;                                   // MV_SHOTS_TIME seconds of the material's own scroll
  vec4 T1 = texture(c1, u1); vec3 C = lin(T1.rgb) * xf1.w; float A = T1.a;
  if (nmask > 0 && mode == 1) A *= texture(m1, vuv * ms1).r;          // F_TWOTEXTURE (ours): the standing mask
  if (nmask > 0 && mode == 2 && gain < 1.0) C *= lin(texture(m1, vuv * ms1).rgb);
  if (alphatest > 0.0 && A < alphatest) discard;                     // (round 7 T0) the material's own cutoff
  float dist = length(eye - vp); float fg = (1.0 - exp(-dist / fogd)) * fogmax * (1.0 - nofog);
  if (mode == 3) {                                                    // mod2x: 0.5 grey leaves the colour behind as it is
    float k = A * opac; if (vcol > 0.5) k *= vti.a;
    o = vec4(mix(vec3(0.5), T1.rgb, clamp(k * (1.0 - fg), 0.0, 1.0)), 0.0); return;
  }
  if (mode == 2 && unlit > 0.5) {                                     // csgo_effects additive (the light shafts)
    vec3 E = C * tint * boost; float k = A * opac;
    if (vcol > 0.5) { E *= vti.rgb; k *= vti.a; }
    if (nmask > 0) k *= texture(m1, vuv * ms1).r;
    if (nmask > 1) k *= texture(m2, vuv * ms2).r;
    if (nmask > 2) k *= texture(m3, vuv * ms3).r;
    if (hasfade > 0.5) { float f = pow(clamp(dist / max(fade.x, 1.0), 0.0, 1.0), fade.y); k *= mix(fade.z, fade.w, f); }
    if (hasfres > 0.5) { float f = pow(abs(dot(normalize(vn), normalize(eye - vp))), fres.x); k *= mix(fres.y, fres.z, f); }
    if (feather > 0.0 && persp_ > 0.5) { float ds = texture(sdepth, gl_FragCoord.xy / vsize).r; k *= clamp((lind(ds) - lind(gl_FragCoord.z)) / feather, 0.0, 1.0); }
    o = vec4(E * k * (1.0 - fg), 0.0); return;
  }
  vec3 Nt = texture(n1, u1).rgb * 2.0 - 1.0;
  if (nl >= 2) {
    vec2 u2 = xf(vuv, xf2); vec3 C2 = lin(texture(c2, u2).rgb) * xf2.w; float H1 = texture(h1, u1).r, H2 = texture(h2, u2).r;
    float b2 = clamp((vbp.x * 2.0 - 1.0 + (H2 - H1)) / max(xf2.z, 0.05) * 0.5 + 0.5, 0.0, 1.0); b2 = smoothstep(0.0, 1.0, b2);
    if (vbp.x <= 0.001) b2 = 0.0; if (vbp.x >= 0.999) b2 = 1.0;
    if (facing.y > 0.0) b2 = smoothstep(facing.x - facing.y, facing.x + facing.y, normalize(vn).z);      // a skin's layer on upward faces
    C = mix(C, C2, b2); Nt = mix(Nt, texture(n2, u2).rgb * 2.0 - 1.0, b2); float H = mix(H1, H2, b2);
    if (nl >= 3) {
      vec2 u3 = xf(vuv, xf3); float H3 = texture(h3, u3).r;
      float b3 = clamp((vbp.y * 2.0 - 1.0 + (H3 - H)) / max(xf3.z, 0.05) * 0.5 + 0.5, 0.0, 1.0); b3 = smoothstep(0.0, 1.0, b3);
      if (vbp.y <= 0.001) b3 = 0.0;
      C = mix(C, lin(texture(c3, u3).rgb) * xf3.w, b3); Nt = mix(Nt, texture(n3, u3).rgb * 2.0 - 1.0, b3);
    }
  }
  if (ovon > 0.5) { vec3 t = texture(ov, xf(vuv, xfo)).rgb * 2.0 - 1.0; C *= (1.0 + t); }
  C *= tint; if (ground > 0.5 || ptint > 0.5 || vcol > 0.5) C *= vti.rgb;
  if (ground > 0.5 && vbp.z > 0.0) C = mix(C, pow(C, vec3(1.3)) * 0.78, clamp(vbp.z, 0.0, 1.0) * 0.6);
  float Ab = A; if (vcol > 0.5) Ab *= vti.a;
  if (aref >= 0.0) Ab = smoothstep(aref - 0.08, aref + 0.08, Ab);
  Ab = clamp(Ab * opac, 0.0, 1.0);
  vec3 Nv = normalize(vn); if (!gl_FrontFacing && noflip < 0.5) Nv = -Nv;
  vec3 N = Nv;
  if (hasn > 0.5) {
    vec3 dp1 = dFdx(vp), dp2 = dFdy(vp); vec2 du1 = dFdx(vuv), du2 = dFdy(vuv);
    vec3 dp2p = cross(dp2, Nv), dp1p = cross(Nv, dp1);
    vec3 Tg = dp2p * du1.x + dp1p * du2.x; vec3 Bg = dp2p * du1.y + dp1p * du2.y;
    float inv = inversesqrt(max(max(dot(Tg, Tg), dot(Bg, Bg)), 1e-12));
    N = normalize(Tg * inv * Nt.x - Bg * inv * Nt.y + Nv * max(Nt.z, 0.25));
  }
  vec3 Ls = normalize(sun); float ndl = max(dot(N, Ls), 0.0);
  if (alphatest > 0.0) ndl = max(dot(N, Ls), 0.0) * 0.7 + 0.25;     // thin foliage: light through the leaf
  float sh = shad();
  float sky = 0.55 + 0.45 * N.z;
  vec3 col = C * (sunc * ndl * sh / 3.14159 + skyc * sky * 0.62 + vec3(0.06, 0.055, 0.05));
  if (indoor > 0.5) {               // W7 review: the briefing rooms: their own lights (inverse square, soft), a little bounce, no sun / sky
    vec3 acc = vec3(0.0), amb = vec3(0.0);
    for (int i = 0; i < npl; i++) {
      vec3 Lv = plp[i] - vp; float d = length(Lv); vec3 Ld = Lv / max(d, 1.0);
      float at = 1.0 / (1.0 + (d / 260.0) * (d / 260.0));
      float nd = max(dot(N, Ld), 0.0); if (alphatest > 0.0) nd = nd * 0.7 + 0.25;
      acc += plc[i] * nd * at; amb += plc[i] * 0.035;
    }
    col = C * (acc + amb * (0.6 + 0.4 * N.z));
  }
  if (unlit > 0.5) col = C * boost;
  // a soft sheen on wet stone and water-dark ground toward the sun
  vec3 V = normalize(eye - vp); vec3 Hh = normalize(V + Ls);
  if (unlit < 0.5 && mode != 2) col += sunc * pow(max(dot(N, Hh), 0.0), 48.0) * 0.035 * sh;
  col = (mode == 2) ? col * (1.0 - fg) : mix(col, fogc, fg);
  if (mode == 2) { o = vec4(col * A * gain, 0.0); return; }          // our own additive sheets (the falls), as before round 4
  if (mode == 1) { o = vec4(col * Ab, Ab); return; }                 // premultiplied alpha over
  o = vec4(col, 1.0);
}"""

# round 6B (F3, GEN9_PATCHES J3 water): an additive layer (mode 2: our falls / shore / streak / wake / collar sheets) adds light, so fog
# dims it toward nothing instead of mixing in the fog colour (which drew every additive quad as a pale fog-coloured card at range), and
# it gets no sun sheen (an emissive sheet has no wet surface). MV_SHOTS_ADDFOG=0: as before (fog mixed in, sheen on)
if os.environ.get('MV_SHOTS_ADDFOG', '1') == '0':
    FS = FS.replace('if (unlit < 0.5 && mode != 2) col +=', 'if (unlit < 0.5) col +=').replace(
        'col = (mode == 2) ? col * (1.0 - fg) : mix(col, fogc, fg);', 'col = mix(col, fogc, fg);')

VSS = """#version 330
uniform mat4 lvp; in vec3 p; in vec2 uv; out vec2 vuv; void main(){ vuv = uv; gl_Position = lvp * vec4(p, 1.0); }"""
FSS = """#version 330
uniform sampler2D c1; uniform float alphatest; in vec2 vuv; out vec4 o;
void main(){ if (alphatest > 0.0 && texture(c1, vuv).a < alphatest) discard; o = vec4(1.0); }"""
VSW = """#version 330
uniform mat4 mvp; uniform mat4 lvp; in vec3 p; out vec3 vp; out vec4 vl; void main(){ vp = p; vl = lvp * vec4(p, 1.0); gl_Position = mvp * vec4(p, 1.0); }"""
FSW = """#version 330
uniform sampler2D shadow; uniform vec3 eye, sun, sunc, skyc, fogc; uniform float fogd, fogmax; in vec3 vp; in vec4 vl; out vec4 o;
void main(){ vec3 V = normalize(eye - vp); vec3 N = normalize(vec3(0.012 * sin(vp.x * 0.05 + vp.y * 0.021), 0.012 * cos(vp.y * 0.047), 1.0));
  vec3 q = vl.xyz / vl.w * 0.5 + 0.5; float s = 1.0; if (q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0) s = (q.z - 0.001 > texture(shadow, q.xy).r) ? 0.35 : 1.0;
  float F = 0.03 + 0.97 * pow(1.0 - max(dot(N, V), 0.0), 5.0);
  vec3 H = normalize(V + normalize(sun)); float sp = pow(max(dot(N, H), 0.0), 300.0) * 4.0 * s;
  vec3 body = vec3(0.035, 0.05, 0.035) * (0.5 + 0.5 * s); vec3 refl = mix(skyc * 0.42, fogc * 0.6, 0.35);
  vec3 col = mix(body, refl, F * 0.85) + sunc * sp * 0.05;
  float dist = length(eye - vp); col = mix(col, fogc, (1.0 - exp(-dist / fogd)) * fogmax); o = vec4(col, 0.9); }"""


def persp(fov, aspect, n=6.0, f=40000.0):
    t = 1.0 / math.tan(math.radians(fov) / 2)
    return np.array([[t / aspect, 0, 0, 0], [0, t, 0, 0], [0, 0, (f + n) / (n - f), 2 * f * n / (n - f)], [0, 0, -1, 0]])


def look(eye, tgt, up=None):
    eye = np.asarray(eye, float); f = np.asarray(tgt, float) - eye; f /= np.linalg.norm(f)
    if up is None: up = np.array([0, 0, 1.0]) if abs(f[2]) < 0.99 else np.array([0, 1.0, 0])
    r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f)
    M = np.eye(4); M[0, :3] = r; M[1, :3] = u; M[2, :3] = -f; M[:3, 3] = -M[:3, :3] @ eye
    return M


def ortho(x0, x1, y0, y1, n, f):
    return np.array([[2 / (x1 - x0), 0, 0, -(x1 + x0) / (x1 - x0)], [0, 2 / (y1 - y0), 0, -(y1 + y0) / (y1 - y0)],
                     [0, 0, -2 / (f - n), -(f + n) / (f - n)], [0, 0, 0, 1]])


class Renderer:
    def __init__(self, sc):
        import moderngl
        self.mgl = moderngl
        self.sc = sc
        self._wz = None; self.water_z()          # (round 4) its raster uses its own GL context: made before this one
        self.c = __import__("gl_ctx").context()
        self.prog = self.c.program(vertex_shader=VS, fragment_shader=FS)
        self.sprog = self.c.program(vertex_shader=VSS, fragment_shader=FSS)
        self.iprog = self.c.program(vertex_shader=VSI, fragment_shader=FS); self.isprog = self.c.program(vertex_shader=VSSI, fragment_shader=FSS)
        self.cur = self.prog; self.mesh = {}     # (round 7 T0) the program _set() writes to; prop meshes on the GPU, kept between shots
        self.wprog = self.c.program(vertex_shader=VSW, fragment_shader=FSW)
        self.tex = {}
        self.flat = {}
        self.far = None          # sky_scene(): drawn uncut by range, not in the shadow pass
        self.lights = []         # [(pos, colour)] point lights (indoor shots)
        self.indoor = False

    def texture(self, key, kind='c'):
        """a GL texture for a path / glb key; None -> a flat stand-in"""
        k = (key, kind)
        if k in self.tex: return self.tex[k]
        im = None
        if key and key.startswith('glb:'): im = _GLBTEX.get(key)
        elif key: im = load_image(key)
        if im is None:
            im = Image.new('RGBA', (4, 4), (128, 128, 255, 255) if kind == 'n' else (128, 128, 128, 255) if kind == 'h' else
                           (255, 255, 255, 255) if kind == 'm' else (150, 142, 124, 255))
        im = im.convert('RGBA')
        t = self.c.texture(im.size, 4, im.tobytes()); t.build_mipmaps(); t.repeat_x = t.repeat_y = True
        t.filter = (self.mgl.LINEAR_MIPMAP_LINEAR, self.mgl.LINEAR); t.anisotropy = 8.0
        self.tex[k] = t
        return t

    def batches(self, centre, rng, top=False, eye=None):
        """[(rows (n,3,16) f4, material dict)] near centre: world meshes by material, props by texture (round 4: blended prop
        materials, e.g. the light shafts, batch by material with their vertex colours; a prop past its fademaxdist from eye is left out)"""
        out = []
        c = np.asarray(centre, float)
        for mat, rows in self.sc['groups'].items():
            cm = rows[:, :, :2].mean(1)
            sel = np.hypot(cm[:, 0] - c[0], cm[:, 1] - c[1]) < rng
            if not sel.any(): continue
            info = vmat_info(mat)
            if _G3 and 'mv_fall_' in mat and 'caustics' not in mat:
                if '/mv_fall_lit' not in mat: info = dict(info, unlit=True, boost=1.0)
                if eye is not None:
                    p_ = rows[:, :, :3]; sel = sel & (((np.asarray(eye, float) - p_[:, 0]) * np.cross(p_[:, 1] - p_[:, 0], p_[:, 2] - p_[:, 0])).sum(1) > 0)
                    if not sel.any(): continue
            elif 'mv_fall_' in mat and 'foam' not in mat: info = dict(info, tint=(1.7, 1.75, 1.75))     # aerated white water scatters light
            ground = any(k in mat for k in GROUND_KEYS) or info['blend']
            out.append((_w16(rows[sel]), dict(info=info, ground=ground, flipv=False, glb=False)))
        if self.far:
            for mat, rows in self.far['groups'].items():
                info = vmat_info(mat)
                out.append((_w16(rows), dict(info=info, ground=any(k in mat for k in GROUND_KEYS) or info['blend'], flipv=False, glb=False, far=True)))
        # props: opaque ones instanced per (model, part, skin) into self.insts (round 7 T0); blended ones merged per material
        acc = {}; minfo = {}; inst = {}; self.insts = []
        for p in self.sc['props'] + (self.far['props'] if self.far else []):
            if not p.get('far') and math.hypot(p['o'][0] - c[0], p['o'][1] - c[1]) > rng: continue
            if eye is not None and p.get('fmax', 0) > 0 and not p.get('far') and \
                    math.dist(p['o'], [float(v) for v in eye]) > p['fmax']: continue
            sk = p.get('skin') or 'default'; parts = model_parts(p['model'], sk)
            if not parts: continue
            ext = model_extra(p['model'], sk); lk = model_skin(p['model'], sk)
            R = rot_matrix(p['a']); s = np.array(p['s']); o = np.array(p['o'])
            rc = np.array([float(v) for v in p['rc'].split()[:3]]) / 255.0 if p['rc'] else np.ones(3)
            for pi, ((P, N, UV, key, alpha, tint), (mi, VC)) in enumerate(zip(parts, ext)):
                if mi is None:
                    k_ = (p['model'], pi, sk.lower(), bool(p.get('far')))
                    if k_ not in inst: inst[k_] = ([], P, N, UV, key, alpha, lk[pi] if pi < len(lk) else None)
                    inst[k_][0].append(np.concatenate([np.c_[R * s, o].reshape(-1), np.where(np.abs(s) < 1e-6, 1e-6, s), rc * np.array(tint), [1.0]]))
                    continue
                W = (P * s) @ R.T + o; Nw = N @ R.T
                ti = np.ones(W.shape[:2] + (4,)); ti[..., :3] = rc * np.array(tint)
                if VC is not None and mi is not None: ti = ti * VC
                rows = np.concatenate([W, Nw, UV, np.zeros(W.shape[:2] + (4,)), ti], 2).astype('f4')
                k_ = (key, alpha, bool(p.get('far')), mi['name'] if mi else None, VC is not None and mi is not None)
                if mi: minfo[k_] = mi
                acc.setdefault(k_, []).append(rows)
        for k_, lst in acc.items():
            key, alpha, far, mname, hasvc = k_
            if mname:
                mi = minfo[k_]
                info = dict(mi, layers=mi['layers'] or [dict(c=key, n=None, h=None, scale=1.0, rot=0.0, soft=0.2, bri=1.0)],
                            vcol=mi.get('vcol') or hasvc, blend=False)
            else:
                info = dict(layers=[dict(c=key, n=None, h=None, scale=1.0, rot=0.0, soft=0.2, bri=1.0)], alpha=alpha, translucent=False, overlay=None,
                            tint=(1, 1, 1), name=key or 'flat', blend=False, mode='opaque')
            out.append((np.concatenate(lst), dict(info=info, ground=False, flipv=False, glb=bool(key and key.startswith('glb:')), prop=True, far=far)))
        for k_, (rows, P, N, UV, key, alpha, ls) in inst.items():
            if k_[:3] not in self.mesh:
                self.mesh[k_[:3]] = (self.c.buffer(np.concatenate([P, N, UV], 2).astype('f4').tobytes()), 3 * len(P))
            info = dict(layers=ls[0] if ls else [dict(c=key, n=None, h=None, scale=1.0, rot=0.0, soft=0.2, bri=1.0)], alpha=alpha, translucent=False,
                        overlay=None, tint=(1, 1, 1), name=key or 'flat', blend=False, mode='opaque', facing=ls[1] if ls else None)
            self.insts.append((self.mesh[k_[:3]], np.array(rows, 'f4'), dict(info=info, ground=False, flipv=False, prop=True, far=k_[3])))
        return out

    def water_z(self):
        """(round 4) the water surface's height over a top-down raster of the scene's water triangles (GPU, mv_shots.top_buffers):
        f(x, y) -> z (nan off the water). Blended triangles under it draw before the water, the rest after it."""
        if getattr(self, '_wz', None) is None:
            Wt = np.asarray(self.sc['water'], float).reshape(-1, 3, 3)
            if not len(Wt):
                self._wz = lambda x, y: np.full(np.shape(x), np.nan)
                return self._wz
            x0, y0 = Wt[..., 0].min() - 8, Wt[..., 1].min() - 8; x1, y1 = Wt[..., 0].max() + 8, Wt[..., 1].max() + 8
            k = max((x1 - x0), (y1 - y0)) / 4096.0; k = max(k, 4.0)
            Wd, Hd = int(math.ceil((x1 - x0) / k)), int(math.ceil((y1 - y0) / k))
            _, z, _, cov = top_buffers(Wt, np.ones((len(Wt), 3)), (x0, y0, x1, y1), Wd, Hd)
            z = np.where(cov, z, np.nan)

            def f(x, y):
                ci = np.clip(((np.asarray(x) - x0) / k).astype(int), 0, Wd - 1); ri = np.clip(((y1 - np.asarray(y)) / k).astype(int), 0, Hd - 1)
                inside = (np.asarray(x) >= x0) & (np.asarray(x) <= x1) & (np.asarray(y) >= y0) & (np.asarray(y) <= y1)
                return np.where(inside, z[ri, ci], np.nan)
            self._wz = f
        return self._wz

    def _clear_depth(self, fbo):
        """(round 7 T0) forget the skybox's depth: the map draws over all of it"""
        fbo.depth_mask = True; fbo.color_mask = (False,) * 4; fbo.clear(depth=1.0); fbo.color_mask = (True,) * 4; fbo.use()

    def _set(self, name, value):
        pr = self.cur
        if name in pr:
            try: pr[name].value = value
            except Exception: pr[name].write(value)

    def _material(self, md, tr):
        """bind one batch's textures and uniforms"""
        info = md['info']; pr = self.cur
        lay = info['layers'] or [dict(c=None, n=None, h=None, scale=1.0, rot=0.0, soft=0.2, bri=1.0)]
        for li in range(3):
            l_ = lay[min(li, len(lay) - 1)]
            self.texture(l_['c'], 'c').use(li * 3); self.texture(l_.get('n'), 'n').use(li * 3 + 1); self.texture(l_.get('h'), 'h').use(li * 3 + 2)
            self._set('xf%d' % (li + 1), (float(l_.get('scale', 1.0)), float(l_.get('rot', 0.0)), float(l_.get('soft', 0.2)), float(l_.get('bri', 1.0))))
        ov = info.get('overlay')
        self.texture(ov['c'] if ov else None).use(9)
        self._set('xfo', (float(ov['scale']), float(ov['rot']), 0.0, 1.0) if ov else (1.0, 0.0, 0.0, 1.0))
        self._set('ovon', 1.0 if ov else 0.0)
        fa = info.get('facing'); self._set('facing', (float(fa[0]), float(fa[1])) if fa else (0.0, 0.0))
        self._set('nl', len(lay) if md['ground'] or fa else 1)
        self._set('alphatest', _cut(info.get('alpha')) if not tr else 0.0)
        self._set('hasn', 1.0 if (lay[0].get('n')) and info.get('mode', 'opaque') not in ('add', 'mod2x') else 0.0)
        self._set('ground', 1.0 if md['ground'] else 0.0)
        self._set('tint', tuple(float(v) for v in info.get('tint', (1, 1, 1))))
        mode = info.get('mode', 'opaque') if tr else 'opaque'
        self._set('mode', {'opaque': 0, 'blend': 1, 'add': 2, 'mod2x': 3}[mode])
        self._set('aref', float(info.get('aref', -1.0)) if mode == 'blend' else -1.0)
        self._set('opac', float(info.get('opac', 1.0)) if mode != 'opaque' else 1.0)
        self._set('vcol', 1.0 if info.get('vcol') else 0.0)
        self._set('ptint', 1.0 if md.get('prop') else 0.0)
        self._set('unlit', 1.0 if info.get('unlit') else 0.0)
        self._set('noflip', 1.0 if info.get('noflip') else 0.0)      # (round 7 R7-B) F_DONT_FLIP_BACKFACE_NORMALS: both sides of a leaf lit alike
        self._set('boost', float(info.get('boost', 1.0)))
        self._set('gain', float(info.get('gain', 1.0)))
        self._set('feather', float(info.get('feather', 0.0)))
        fd = info.get('fade'); fr = info.get('fres')
        self._set('hasfade', 1.0 if fd else 0.0); self._set('fade', tuple(float(v) for v in fd) if fd else (1.0, 1.0, 0.0, 1.0))
        self._set('hasfres', 1.0 if fr else 0.0); self._set('fres', tuple(float(v) for v in fr) if fr else (1.0, 0.0, 1.0))
        sr_ = info.get('scroll'); t_ = float(os.environ.get('MV_SHOTS_TIME', '0') or 0)
        self._set('scroll', ((sr_[0] * t_) % 1.0, (sr_[1] * t_) % 1.0) if sr_ else (0.0, 0.0))
        self._set('nofog', 1.0 if info.get('nofog') else 0.0)
        ms = info.get('masks') or []
        self._set('nmask', len(ms))
        for i in range(3):
            self.texture(ms[i][0] if i < len(ms) else None, 'm').use(11 + i)
            self._set('ms%d' % (i + 1), tuple(float(v) for v in ms[i][1]) if i < len(ms) else (1.0, 1.0))
        g = info.get('grid')
        self._set('grid', tuple(float(v) for v in g) if g else (0.0, 0.0))
        mgl = self.mgl; c = self.c
        if mode == 'opaque':
            c.disable(mgl.BLEND); c.fbo.depth_mask = True
        else:
            c.enable(mgl.BLEND); c.fbo.depth_mask = not _G3
            # colour and coverage (alpha: the sky goes where coverage is short of 1; tonemap() composites premultiplied)
            c.blend_func = {'blend': (mgl.ONE, mgl.ONE_MINUS_SRC_ALPHA, mgl.ONE, mgl.ONE_MINUS_SRC_ALPHA),
                            'add': (mgl.ONE, mgl.ONE, mgl.ZERO, mgl.ONE),
                            'mod2x': (mgl.DST_COLOR, mgl.SRC_COLOR, mgl.ZERO, mgl.ONE)}[mode]

    def draw(self, eye, tgt, fov, W, H, ss=2, rng=7000.0, ortho_box=None, fogd=7000.0, fogmax=0.55, shadow_r=None):
        mgl = self.mgl; c = self.c
        centre = tgt if ortho_box is None else ((ortho_box[0] + ortho_box[2]) / 2, (ortho_box[1] + ortho_box[3]) / 2)
        eye_ = np.asarray(eye if ortho_box is None else (centre[0], centre[1], 9000.0), float)
        B = self.batches((np.asarray(eye[:2]) + np.asarray(tgt[:2])) / 2 if ortho_box is None else centre, rng, eye=eye_ if ortho_box is None else None)
        # (round 4) blended batches: their triangles back to front, split at the water surface (under it: drawn before the water)
        wz = self.water_z()
        B2 = []
        for rows, md in B:
            mode = md['info'].get('mode', 'opaque')
            if mode == 'opaque' and not md['info'].get('translucent') and 'mv_fall_' not in md['info'].get('name', ''):
                B2.append((rows, md, 'opaque', 0.0)); continue
            if mode == 'add' and md['info'].get('unlit') and ortho_box is not None: continue      # no light shafts in the top-down render
            cen = rows[:, :, :3].mean(1); d = np.linalg.norm(cen - eye_, axis=1)
            rows = rows[np.argsort(-d)]; cen = cen[np.argsort(-d)]; d = np.sort(d)[::-1]
            z_ = wz(cen[:, 0], cen[:, 1]); under = np.nan_to_num(z_, nan=-1e9) > cen[:, 2] + 1.0
            for part, m_ in (('under', under), ('over', ~under)):
                if not m_.any(): continue
                dm_ = float(d[m_].mean())
                if _G3 and 'mv_fall_' in md['info'].get('name', ''):      # layers a few u apart: by their boxes' centres, as an engine sorts meshes
                    lo_, hi_ = rows[m_][:, :, :3].min((0, 1)), rows[m_][:, :, :3].max((0, 1))
                    if (hi_ - lo_).max() < 1500.0: dm_ = float(np.linalg.norm((lo_ + hi_) / 2 - eye_))
                B2.append((rows[m_], md, part, dm_))
        # vertex buffers
        vaos = []
        for rows, md, part, dm in B2:
            V = rows.reshape(-1, 16)
            vb = c.buffer(V.astype('f4').tobytes())
            vaos.append((vb, c.vertex_array(self.prog, [(vb, '3f 3f 2f 4f 4f', 'p', 'n', 'uv', 'bp', 'ti')]),
                         c.vertex_array(self.sprog, [(vb, '3f 12x 2f 32x', 'p', 'uv')]), md, len(V), part, dm))
        for (mb, nv), rows, md in self.insts:       # (round 7 T0) instanced props; the row buffer goes with the shot, the mesh stays
            ib = c.buffer(rows.tobytes())
            vaos.append((ib, c.vertex_array(self.iprog, [(mb, '3f 3f 2f', 'p', 'n', 'uv'), (ib, '4f 4f 4f 3f 4f /i', 'i0', 'i1', 'i2', 'isc', 'iti')]),
                         c.vertex_array(self.isprog, [(mb, '3f 12x 2f', 'p', 'uv'), (ib, '4f 4f 4f 28x /i', 'i0', 'i1', 'i2')]), dict(md, ni=len(rows)), nv, 'opaque', 0.0))
        B = B2 = V = rows = None                     # (round 4) the vertex data lives on the GPU now: free the host copies (12 shots in one run)
        # sun shadow map around the view
        sr = shadow_r or (min(rng, 6500.0) * 0.75 if t0('r') else rng * 0.75)      # (round 7 T0) as sharp as with the shorter range
        sc_c = np.array([centre[0], centre[1], gz(centre[0], centre[1])])
        Lv = look(sc_c + SUN * 12000.0, sc_c, up=np.array([0, 0, 1.0]))
        Lp = ortho(-sr, sr, -sr, sr, 100.0, 30000.0)
        lvp = Lp @ Lv
        SM = 4096
        sdepth = c.depth_texture((SM, SM)); sfbo = c.framebuffer(depth_attachment=sdepth)
        sfbo.use(); sfbo.clear(depth=1.0); c.enable(mgl.DEPTH_TEST); c.disable(mgl.CULL_FACE)
        for sp_ in (self.sprog, self.isprog): sp_['lvp'].write(lvp.T.astype('f4').tobytes()); sp_['c1'].value = 0
        for vb, va, sva, md, n, part, dm in vaos:
            info = md['info']
            if part != 'opaque' or md.get('far'): continue
            self.texture(info['layers'][0]['c'] if info['layers'] else None).use(0)
            (self.isprog if md.get('ni') else self.sprog)['alphatest'].value = _cut(info.get('alpha'))
            sva.render(mgl.TRIANGLES, instances=md.get('ni', -1))
        # main pass
        Wp, Hp = W * ss, H * ss
        fbo = c.framebuffer(color_attachments=[c.renderbuffer((Wp, Hp), 4, dtype='f4')], depth_attachment=c.depth_renderbuffer((Wp, Hp)))
        fbo.use(); fbo.clear(0, 0, 0, 0.0, depth=1.0); c.enable(mgl.DEPTH_TEST); c.disable(mgl.CULL_FACE)
        zn, zf = 6.0, 40000.0
        if ortho_box is None:
            M = persp(fov, W / H, zn, zf) @ look(eye, tgt)
        else:
            x0, y0, x1, y1 = ortho_box
            M = ortho(x0 - centre[0], x1 - centre[0], y0 - centre[1], y1 - centre[1], 100.0, 20000.0) @ look((centre[0], centre[1], 9000.0), (centre[0], centre[1], 0.0), up=np.array([0, 1.0, 0]))
        lp = np.zeros((4, 3), 'f4'); lc = np.zeros((4, 3), 'f4')
        for i, (p_, c_) in enumerate(self.lights[:4]): lp[i] = p_; lc[i] = c_
        units = ['c1', 'n1', 'h1', 'c2', 'n2', 'h2', 'c3', 'n3', 'h3', 'ov', 'shadow', 'm1', 'm2', 'm3', 'sdepth']
        for pr in (self.iprog, self.prog):                # (round 7 T0) both programs; self.prog last: the water pass reads it
            self.cur = pr
            pr['mvp'].write(M.T.astype('f4').tobytes()); pr['lvp'].write(lvp.T.astype('f4').tobytes())
            for k, v in (('eye', tuple(float(x) for x in eye_)), ('sun', tuple(SUN)), ('sunc', tuple(SUN_COL)),
                         ('skyc', tuple(SKY_COL)), ('fogc', tuple(FOG_COL ** 2.2 * 1.6))):
                pr[k].value = v
            pr['fogd'].value = float(fogd); pr['fogmax'].value = float(fogmax) if ortho_box is None else 0.0
            pr['indoor'].value = 1.0 if self.indoor else 0.0
            pr['npl'].value = min(len(self.lights), 4); pr['plp'].write(lp.tobytes()); pr['plc'].write(lc.tobytes())
            for i, u in enumerate(units):
                if u in pr: pr[u].value = i
            self._set('persp_', 1.0 if ortho_box is None else 0.0); self._set('zn', zn); self._set('zf', zf); self._set('vsize', (float(Wp), float(Hp)))
        sdepth.use(10)
        dummy = c.texture((1, 1), 1, np.ones(1, 'f4').tobytes(), dtype='f4'); dummy.use(14)

        def run(which, far=None):
            lst = [t for t in vaos if t[5] == which and (far is None or bool(t[3].get('far')) == far)]
            if which != 'opaque': lst.sort(key=lambda t: -t[6])
            for vb, va, sva, md, n, part, dm in lst:
                self.cur = self.iprog if md.get('ni') else self.prog
                self._material(md, part != 'opaque')
                va.render(mgl.TRIANGLES, instances=md.get('ni', -1))
            c.disable(mgl.BLEND); fbo.depth_mask = True

        def water(Wt):
            if not len(Wt): return
            cm = Wt[:, :, :2].mean(1)
            sel = (np.hypot(cm[:, 0] - centre[0], cm[:, 1] - centre[1]) < rng) | (np.abs(cm[:, 0]) > 7488.0) | (np.abs(cm[:, 1]) > 6464.0)
            if sel.any():
                wb = c.buffer(Wt[sel].reshape(-1, 3).astype('f4').tobytes()); wv = c.vertex_array(self.wprog, [(wb, '3f', 'p')])
                wp = self.wprog
                wp['mvp'].write(M.T.astype('f4').tobytes()); wp['lvp'].write(lvp.T.astype('f4').tobytes())
                wp['eye'].value = pr['eye'].value; wp['sun'].value = tuple(SUN); wp['sunc'].value = tuple(SUN_COL); wp['skyc'].value = tuple(SKY_COL)
                wp['fogc'].value = tuple(FOG_COL ** 2.2 * 1.6); wp['fogd'].value = float(fogd); wp['fogmax'].value = pr['fogmax'].value; wp['shadow'].value = 10
                # (round 4) premultiplied like the rest: colour over at 0.9, coverage over
                c.enable(mgl.BLEND); c.blend_func = (mgl.SRC_ALPHA, mgl.ONE_MINUS_SRC_ALPHA, mgl.ONE, mgl.ONE_MINUS_SRC_ALPHA)
                wv.render(mgl.TRIANGLES); c.disable(mgl.BLEND)
                wv.release(); wb.release()
        Wt = self.sc['water']; first = t0('r') and self.far is not None and ortho_box is None
        if first:                                    # (round 7 T0) the 3D skybox with its own depth, then the map over it
            run('opaque', True); run('under', True); water(self.far['water']); run('over', True); self._clear_depth(fbo)
            run('opaque', False); run('under', False); water(Wt)
        else:
            if self.far is not None and len(self.far['water']): Wt = np.concatenate([Wt, self.far['water']]) if len(Wt) else self.far['water']
            run('opaque'); run('under'); water(Wt)
        # the opaque + water depth for csgo_effects' depth feather (and for review counts: self.last)
        dep = np.frombuffer(fbo.read(components=1, attachment=-1, dtype='f4'), np.float32).reshape(Hp, Wp)
        dtex = c.texture((Wp, Hp), 1, dep.tobytes(), dtype='f4'); dtex.filter = (mgl.NEAREST, mgl.NEAREST); dtex.use(14)
        fbo.use()
        run('over', False if first else None)
        raw = np.frombuffer(fbo.read(components=4, dtype='f4'), np.float32).reshape(Hp, Wp, 4)[::-1].copy()
        self.last = dict(M=M, depth=dep[::-1].copy(), W=Wp, H=Hp, zn=zn, zf=zf, eye=eye_)
        for vb, va, sva, md, n, part, dm in vaos: va.release(); sva.release(); vb.release()
        fbo.release(); sfbo.release(); sdepth.release(); dtex.release(); dummy.release()
        return raw


def _cut(a):
    """(round 7 T0) a part's alpha value -> the shader's cutoff: 0 none, True (by name, as before) 0.45, else the material's own"""
    return 0.0 if not a else 0.45 if a is True else float(a)


def _w16(rows):
    """(round 4) scene rows 16 wide (a 15-wide one from an older cache gets tint alpha 1)"""
    if rows.shape[-1] >= 16: return rows
    return np.concatenate([rows, np.ones(rows.shape[:-1] + (1,), rows.dtype)], -1)


def tonemap(raw, sky=True, horizon=None):
    """ACES fit, the haze sky behind, a light grade; returns RGB uint8 at the raw size. (round 4) The render is premultiplied
    (opaque: coverage 1; blended layers add their share; additive light adds colour, no coverage): the sky goes in by 1 - coverage."""
    rgb = raw[..., :3]; a = np.clip(raw[..., 3:4], 0, 1)
    if sky:
        H = rgb.shape[0]
        yy = np.linspace(0, 1, H)[:, None, None]
        top = np.array([0.42, 0.52, 0.62]); hor = FOG_COL ** 2.2 * 1.6
        skyc = top * (1 - yy) ** 1.4 + hor * (1 - (1 - yy) ** 1.4)
        rgb = rgb + skyc * (1 - a)
    x = rgb * 0.9
    y = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
    y = np.clip(y, 0, 1) ** (1 / 2.2)
    y = y * np.array([1.03, 1.0, 0.95])                     # warm film grade
    return (np.clip(y, 0, 1) * 255).astype(np.uint8)


def _project(R, P):
    """(round 4) world points (n, 3) -> (x, y in output pixels of the last draw, linear depth, the opaque + water depth there, in front)"""
    lt = R.last; M = lt['M']; Wp, Hp = lt['W'], lt['H']
    q = np.c_[P, np.ones(len(P))] @ M.T
    front = q[:, 3] > 1.0
    w = np.where(front, q[:, 3], 1.0)
    x = (q[:, 0] / w * 0.5 + 0.5) * Wp; y = (1.0 - (q[:, 1] / w * 0.5 + 0.5)) * Hp
    inside = front & (x >= 0) & (x < Wp) & (y >= 0) & (y < Hp)
    xi = np.clip(x.astype(int), 0, Wp - 1); yi = np.clip(y.astype(int), 0, Hp - 1)
    zn, zf = lt['zn'], lt['zf']
    d = lt['depth'][yi, xi] * 2.0 - 1.0
    scene = 2.0 * zn * zf / (zf + zn - d * (zf - zn))
    return x, y, w, scene, inside


def shafts_in_view(R, shaft='models/anubis/lightshaft.vmdl'):
    """(round 4) light-shaft cards (mv_atmos) in the last draw: [(prop, visible samples, nearest visible distance)] for each card with
    any of its 9 x 3 quad sample points on screen and in front of the opaque + water depth (the card's own fade not applied)"""
    parts = model_parts(shaft)
    if not parts or not getattr(R, 'last', None): return []
    Pm = np.concatenate([q[0].reshape(-1, 3) for q in parts])
    lo, hi = Pm.min(0), Pm.max(0)
    ax = int(np.argmax(hi - lo)); ws = [i for i in range(3) if i != ax]; wd = ws[int(np.argmax([(hi - lo)[i] for i in ws]))]
    out = []
    for p in R.sc['props']:
        if 'lightshaft' not in p['model']: continue
        if p.get('fmax', 0) > 0 and math.dist(p['o'], R.last['eye']) > p['fmax']: continue
        S = []
        for a in np.linspace(0.04, 0.96, 9):
            for b in (0.2, 0.5, 0.8):
                v = (lo + hi) / 2.0; v = v.copy(); v[ax] = lo[ax] + a * (hi - lo)[ax]; v[wd] = lo[wd] + b * (hi - lo)[wd]; S.append(v)
        Wd = (np.array(S) * np.array(p['s'])) @ rot_matrix(p['a']).T + np.array(p['o'])
        x, y, w, scene, inside = _project(R, Wd)
        vis = inside & (w < scene - 2.0)
        if vis.any(): out.append((p, int(vis.sum()), float(np.linalg.norm(Wd[vis] - R.last['eye'], axis=1).min())))
    return out


FX_SHORT = (('dustmotes', 'motes'), ('leaves', 'leaves'), ('fog', 'fog'), ('leaf_blow', 'blow'), ('ripple', 'ripple'))


def mark_fx(R, img, ss, rng=3000.0):
    """(round 4) particle systems are not drawn: review shots ring where each atmosphere one (mv_atmos) within rng stands (cyan: in view; thin grey:
    behind something) with its short name"""
    from PIL import ImageDraw
    fx = [f for f in R.sc.get('fx', []) if math.dist(f['o'], R.last['eye']) < rng and (f.get('name') or '').startswith('mv_atmos')]
    if not fx: return []
    x, y, w, scene, inside = _project(R, np.array([f['o'] for f in fx], float))
    d = ImageDraw.Draw(img); seen = []
    for i, f in enumerate(fx):
        if not inside[i]: continue
        nm = next((s_ for k, s_ in FX_SHORT if k in f['effect']), os.path.basename(f['effect']).replace('.vpcf', ''))
        vis = w[i] < scene[i] + 24.0
        cx, cy = x[i] / ss, y[i] / ss; r = max(6.0, min(40.0, 9000.0 / max(w[i], 1.0)))
        col = (90, 230, 255) if vis else (170, 170, 170)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=2 if vis else 1)
        d.text((cx + r + 3, cy - 6), '%s %d u%s' % (nm, w[i], '' if vis else ' (hidden)'), fill=col)
        seen.append((nm, round(float(w[i])), bool(vis), [round(v) for v in f['o']]))
    return seen


def shot(R, name, out_dir, W=1920, H=1080, ss=2):
    s = SHOTS[name]
    if bool(s.get('lobby')) != R.indoor:
        raise SystemExit('mv_shots: %s needs the %s scene' % (name, 'lobby' if s.get('lobby') else 'main'))
    ex, ey, ez = s['eye']; tx, ty, tz = s['tgt']
    eye = np.array([ex, ey, ez]); tgt = np.array([tx, ty, tz])
    t0 = time.time()
    raw = R.draw(eye, tgt, s['fov'], W, H, ss=ss, rng=s.get('rng', RANGE))
    img = Image.fromarray(tonemap(raw, sky=not s.get('lobby'))).resize((W, H), Image.LANCZOS)
    if not s.get('lobby'):
        sv = shafts_in_view(R)
        near = sorted(round(q[2]) for q in sv)
        print('shot %s: light-shaft cards in view %d (nearest visible sample %s u)' % (name, len(sv), near[:6]), flush=True)
    if s.get('review') and not s.get('lobby'):
        fx = mark_fx(R, img, ss)
        if fx: print('shot %s: particle systems marked %s' % (name, fx), flush=True)
    p = os.path.join(out_dir, 'shot_%s.png' % name); img.save(p)
    print('shot %s: %s (%.0f s)' % (name, p, time.time() - t0), flush=True)
    return p


def top(R, out_png, px=2048, box=(-6400.0, -6400.0, 6400.0, 6400.0)):
    """orthographic top-down render of the box, north up (the radar square); returns the RGB image"""
    raw = R.draw((0, 0, 9000), (0, 0, 0), 60.0, px, px, ss=1, rng=12000.0, ortho_box=box, shadow_r=9200.0)
    img = Image.fromarray(tonemap(raw, sky=False))
    img.save(out_png)
    return img



# ================================================================ top-down buffers (the radar's structures)
VST = """#version 330
uniform mat4 mvp; in vec3 p; in vec3 n; in vec3 c; out vec3 vn; out vec3 vc; out float vz;
void main(){ vn = n; vc = c; vz = p.z; gl_Position = mvp * vec4(p, 1.0); }"""
FST = """#version 330
in vec3 vn; in vec3 vc; in float vz; layout(location = 0) out vec4 o0; layout(location = 1) out vec4 o1;
void main(){ vec3 N = normalize(vn); if (N.z < 0.0) N = -N; o0 = vec4(vc, 1.0); o1 = vec4(vz, N); }"""


def top_buffers(T, C, box, W, H):
    """orthographic top-down raster (GPU) of triangles T (n,3,3) with colours C (n,3, 0..1) over box (x0, y0, x1, y1), north up:
    (rgb (H,W,3), z of the top surface (H,W), normal (H,W,3), covered (H,W) bool). Row 0 = north."""
    import moderngl
    c = __import__("gl_ctx").context()
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nl = np.linalg.norm(n, axis=1); ok = nl > 1e-9
    T = T[ok]; C = C[ok]; n = n[ok] / nl[ok][:, None]
    V = np.concatenate([T.reshape(-1, 3), np.repeat(n, 3, 0), np.repeat(C, 3, 0)], 1).astype('f4')
    prog = c.program(vertex_shader=VST, fragment_shader=FST)
    vb = c.buffer(V.tobytes()); va = c.vertex_array(prog, [(vb, '3f 3f 3f', 'p', 'n', 'c')])
    x0, y0, x1, y1 = box
    M = ortho(x0, x1, y0, y1, -20000.0, 20000.0)          # world as eye space looking down -z: NDC depth = -z / 20000, the highest surface nearest
    prog['mvp'].write(M.T.astype('f4').tobytes())
    a0 = c.renderbuffer((W, H), 4, dtype='f4'); a1 = c.renderbuffer((W, H), 4, dtype='f4')
    fbo = c.framebuffer(color_attachments=[a0, a1], depth_attachment=c.depth_renderbuffer((W, H)))
    fbo.use(); fbo.clear(0, 0, 0, 0, depth=1.0); c.enable(moderngl.DEPTH_TEST); c.disable(moderngl.CULL_FACE)
    va.render(moderngl.TRIANGLES)
    r0 = np.frombuffer(fbo.read(components=4, dtype='f4', attachment=0), np.float32).reshape(H, W, 4)[::-1]
    r1 = np.frombuffer(fbo.read(components=4, dtype='f4', attachment=1), np.float32).reshape(H, W, 4)[::-1]
    va.release(); vb.release(); fbo.release(); c.release()
    return r0[..., :3].copy(), r1[..., 0].copy(), r1[..., 1:4].copy(), r0[..., 3] > 0.5

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__); sys.exit(2)
    sc = load_scene(a[1])
    if a[0] == 'export':
        names = a[2:] or [n for n in SHOTS if not SHOTS[n].get('review')]
        need = set()
        far = sky_scene(a[1]); lob = load_scene(a[1], 'lobby')
        if far: need |= set(stock_wanted(dict(props=far['props']), (0.0, 0.0), 1e9))
        for n in names:
            s = SHOTS[n]
            need |= set(stock_wanted(lob if s.get('lobby') else sc, ((s['eye'][0] + s['tgt'][0]) / 2, (s['eye'][1] + s['tgt'][1]) / 2), s.get('rng', RANGE)))
        print('%d stock models to export' % len(need), flush=True)
        export_stock(sorted(need))
    elif a[0] == 'shots':
        os.makedirs(a[2], exist_ok=True)
        names = a[3:] or [n for n in SHOTS if not SHOTS[n].get('review')]
        out_ = [n for n in names if not SHOTS[n].get('lobby')]; in_ = [n for n in names if SHOTS[n].get('lobby')]
        if out_:
            R = Renderer(sc); R.far = sky_scene(a[1])
            print('3D skybox: %s' % ('%d props, %d materials' % (len(R.far['props']), len(R.far['groups'])) if R.far else 'none'), flush=True)
            for n in out_: shot(R, n, a[2])
        if in_:
            lob = load_scene(a[1], 'lobby')
            R = Renderer(lob); R.indoor = True
            for n in in_:
                s = SHOTS[n]; c = np.array(s['eye'][:2])
                ls = [q for q in lob['lights'] if (q['o'][1] > 0) == (s['eye'][1] > 0)][:4]      # this room's own (no light through the separator)
                R.lights = [(q['o'], np.array(q['col']) / 255.0 * q['lm'] / 1800.0) for q in ls]
                shot(R, n, a[2])
    elif a[0] == 'top':
        R = Renderer(sc)
        top(R, a[2], int(a[3]) if len(a) > 3 else 2048)
    else:
        print(__doc__); sys.exit(2)
