"""mg_monsoon waterfall (overhaul 6 track W5, Playtest 7: "the small waterfall doesn't make a waterfall: the texture scrolls the wrong
way, it is only a few units wide, and it doesn't reach from the top water surface to the bottom one. It needs to look nice.").

usage: python tools/mv_waterfall.py materials [--out out/addon]     the fall's materials and textures (from Valve's de_aztec cascade)
       python tools/mv_waterfall.py check [vmap] [--addon dir]                   unit checks of the generator's own geometry, UVs, scroll and
                                                                     materials; with a vmap also that the map's lip and pool match
       python tools/mv_waterfall.py measure <vmap>                   the lip edge and the pool, measured from a generated map
       python tools/mv_waterfall.py render <vmap> [--out out/ov6/renders] [--t 0.0] [--tag after] [--addon dir] [--live-ground] [--no-strip]
                                                                     GPU review renders (moderngl) from three angles + a scroll strip

What it builds (mv_places.waterfall() calls build(W) after it has made the lip slab, the lip water, the curbs and the shelf):
- Three sheets from the lip to under the pool, each the full open width of the lip (the curbs' inner faces, 8 u into each curb):
    back  5 u behind the core, darker and denser, slow scroll (it gives the curtain depth and fills the core's thin streaks);
    core  the main sheet;
    veil  7 u in front, a thin mist veil that splays outward over the lower third and scrolls fastest.
  Their profile is a ballistic arc (the water leaves the lip at 110 u/s, CS2 gravity 800 u/s2: about 48 u out at the pool) that
  first rolls over the slab corner, with a slight bow in plan (the middle of the lip throws further) and a small waviness.
  Each sheet is two meshes (front and back faces): players walk on the shelf behind the fall and must see it from there.
- UVs: U across the lip (24.9 u per repeat in the middle, a 34-u edge strip each side whose material fades out toward the edge,
  so the sheet ends in ragged water, not a cut line), V down the fall. V is proportional to the water's flight time, so with the
  material's constant scroll the streaks speed up as they fall (as real water does), at 0.55 / 0.55 / 0.7 of the physical speed.
- Scroll: each material's g_vTexCoordOffset = frac(float2(0, -r) * time()) (Valve's form). The sampled coordinate is uv + offset, so
  a negative V offset moves the picture toward +V, and V runs down the fall: the water moves DOWN. This is the convention of Valve's
  own de_aztec cascade (its V runs down the slope, measured from the S2V glTF export, and its offset is (0, -1.35) * time); check()
  simulates it on the built sheet.
- Materials (materials()): csgo_unlitgeneric, translucent, from the stock de_aztec hr_aztec water cascade texture (decompiled with
  Source2Viewer-CLI), made horizontally seamless; the translucency is derived from its streaks per layer. The stock material itself
  is a single 256-px strip with faded sides (U 0..1 across one stream) and a second texture fading it over one model's length: on a
  392-u lip it would either stretch 14 x across or show gaps between streams, so we keep Valve's picture and scroll and write our
  own UV contract. Attributes mapbuilder.nonsolid (the sheets are world meshes: no collision, as Valve's water materials).
- A foam ring on the pool round the foot of the fall (its own mesh 1.2 u over the water; dev water foam mask, dense at the fall,
  fading out 120 u downstream, 40 u behind), kept on the water (never over the bank).
- Stock particles along the foot: particles/water_fx/waterfall_base.vpcf (foam, ripples, splash blobs, bubbles) every ~80 u, and
  particles/rain_fx/rain_mist.vpcf (a mist cloud, 110-120 u shell) at two points in front of the fall.
- Sound: a point_soundevent at the foot playing mv.amb.waterfall (tools/sounds.py: Valve's looping sounds/ambient/aztec2/swamp_waterfall
  .vsnd, LoopStart 0 in its vsnd_c, on a 3D distance curve).
- Lip: Valve's wet river rocks (de_aztec hr_aztec aztec_river_rock_01..05, material ancient_river_rock_01_wet, closed meshes)
  half-sunk along the lip edge and at both sides of the foot (they also hide the sheet's side edges at the pool).

Round 6 (22 Dec 2026, PLAN_R6 V18 and V5; switches MV_FALLS_LIP6, MV_RIVER_FOAM / _SHORE / _STREAKS / _COLLARS, MV_RIVER_MAT,
MV_RIVER_STILL, MV_RIVER_DIR): the lip in steps (brink_steps: the water's roll lifted 0 / 2-6 u per 44-96 u segment, the throw varied
+-6 u), 50-u edge strips, four non-solid boulders on the curbs; the river's foam (river_fx: shore ribbons, flow streaks, collars and
wakes at the pier, the pool rocks, the fords' riffles and the moat weirs; rock_collars: the river rocks, hooked from
mv_detail_ground) and our flowing / still copies of the river water (river_vmats, used by mv_terrain when written).
Gen 11 (22 Dec 2026, G3; MV_FALLS_V2=0: the fall as gen 10 built it, MV_FALLS_ABUT=0: its old lip): the core, veil, lip band and full lit
sheets are now separate tongues, strands, a lit layer on three tongues and two spray ribbons (TONGUES, STRANDS, SPRAYS); the back sheet, the
emitters and their numbers stay. The slab's front is broken and an abutment stands under each curb's end.
Level: writes materials into out/addon and meshes / entities into the generated map (through mv_places); renders offscreen.
Nothing here is compiled or seen in game. AI-generated (Claude) for skink52, 20 Dec 2026.
"""
import os, sys, math, json, glob, subprocess
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
OUT = os.path.join(PROJ, 'out')
sys.path.insert(0, HERE)
import layout as L

# ---------------------------------------------------------------- the lip (mv_places.waterfall builds it from these)
CUR = 112.0                 # the lip water runs CUR out from FALL_X; the rock slab under it 4 u further
LIP_START = 2.0             # (pass 1-2) the lip water started square at FALL_X + 2; it now starts on the upper river's end line (lip_water)
CURB_BACK = 37.0            # the curbs start this far upstream of FALL_X (the slab at 30: their upstream faces were coplanar, check_world 15)
CURB_FRONT = 4.0            # ... and end this far past the slab's front (they ended flush with it: 545 u2 coplanar at x -5484, W5 pass 2)
CURB_DROP = 22.0            # ... and reach this far under the lip water (the slab's bottom is at 18: coplanar bottoms)
CURB_Y, CURB_HW = 206.0, 18.0   # the rock curbs along the lip's sides: centre line |dy| and half width
LIP_SHEET_HW = 216.0        # the lip's water sheet half width (under the curbs)
SLAB_OVER = 4.0             # the rock slab under the lip water sticks out this far past the water edge
SLAB_TOP = -2.0             # its top, relative to UPPER_WATER_Z
SHELF = (22.0, 100.0, 10.0)  # the walkway behind the fall: x from FALL_X + 22 to + 100, top WATER_Z + 10

GRAVITY = 800.0             # CS2 sv_gravity
V0 = 110.0                  # the water's speed leaving the lip
EMBED = 8.0                 # the sheets' top corners go this far into the curbs
# round 6 V18 (A-V11, the lip): MV_FALLS_LIP6=0 gives back round 5's sheets, edge strips and lip rocks exactly
LIP6_ON = os.environ.get('MV_FALLS_LIP6', '1') != '0'
EDGE_W = 50.0 if LIP6_ON else 34.0      # the faded edge strip each side (round 6: 34 -> 50 u, a softer, more ragged edge)
U_CORE = 13                 # (overhaul 6) whole texture repeats across the middle; overhaul 7 replaced it by REP_U below
# overhaul 7 V1 (skink52 on the falls render: "the waterfall texture looks unrealistic in its application - it might be shrunk or scaled
# wrong"): 13 repeats of the 256-px stock strip across the lip made 34-u-wide repeats of hair-thin streaks, and V ran with the flight
# time, so the top third of the fall held a quarter of the picture (squashed) and the bottom was stretched. Now the texture is two stock
# strips side by side (decorrelated, cross-faded) with broad 'rope' columns and thinner gaps, REP_U u of the lip a repeat (U is the
# same world scale across the edge strips and the middle, continuous), and V follows the arc length, VLEN u a repeat at the lip,
# thinning toward the pool by V_STRETCH (the picture runs about 1.8 x faster at the bottom, as the water does).
REP_U = 150.0               # u across the lip per texture repeat (two stock strips: one streak strip ~75 u, was 34)
VLEN = 230.0                # u down the fall per texture repeat at the lip
V_STRETCH = 0.45            # texel density falls linearly to (1 - V_STRETCH) of the top's at the pool
BOW = 10.0                  # plan bow at the pool (the middle throws further)
POOL_DIP = 5.0              # the sheets end this far under the pool surface (final fix: 6 -> 18; at 6 the sheets' straight bottom edge
                            # showed through the clear pool water as a hard rim in the falls shot; overhaul 7: 18 -> 5, at 18 the whole
                            # sunken band read as a pale rectangle under the water in the textured shot; the denser foam covers the line)
FOAM_DZ = 1.2               # foam over the pool water (check_world 15 calls 0.5 u a z-fight)

# per layer: x offset from the core (along the fall's outward direction), extra half width, scroll rate (V units / s), the share of
# the physical speed the picture moves at, extra splay at the bottom
LAYERS = {
    'back': dict(off=-5.0, dhw=-2.0, rate=0.62, speed=0.55, splay=0.0, tint=(0.62, 0.68, 0.64), trans=(0.86, 0.70, 1.00)),
    'core': dict(off=0.0, dhw=0.0, rate=0.85, speed=0.55, splay=0.0, tint=(0.80, 0.86, 0.83), trans=(0.70, 0.48, 0.97)),
    'veil': dict(off=7.0, dhw=10.0, rate=1.15, speed=0.70, splay=16.0, tint=(0.88, 0.92, 0.92), trans=(0.20, 0.05, 0.46)),
}
ORDER = ('back', 'core', 'veil')
MATDIR = 'materials/mv/water'
def mat(layer, part=''): return '%s/mv_fall_%s%s.vmat' % (MATDIR, layer, ('_' + part) if part else '')
FOAM_MAT = MATDIR + '/mv_fall_foam.vmat'
LIP_MAT = MATDIR + '/mv_fall_lip.vmat'      # overhaul 7: the static whitewater band over the brink (additive)
LIP_F = 0.30                                # the band covers the roll and the first LIP_F of the fall
LIP_DX = 1.2                                # in front of the core
# round 4 (gen 7a check_world 15: lit + core 7,343 u2, lit + veil 7,299, lip + core / veil / lit 1,175 / 1,086 / 1,083, all on the
# roll at x ~-5494): over the brink the layers lie on each other, parted only in z (they part in x only once the water falls), and
# the stack was core 0, lit 0.35 (LIT_F of the veil's 0.7), veil 0.7, the lip band pushed along +x (sliding IN the roll's plane):
# every pair within check 15's 0.5 u. Round 2's 3.3 u between core, lit and veil holds below the roll only. MV_FALLS_SEP=1 (default):
# on the roll the stack is core 0 < lip 0.7 < lit 1.4 < veil 2.1 u (ROLL_DZ, fading out over the first fifth of the fall as before;
# the start row under the lip water keeps a thin stack, ROLL_DZ0, so the top rows stay under / at the lip water as check() asks), and
# the lip band rides ROLL_DZ['lip'] over the core there. MV_FALLS_SEP=0: the round-3 stack
SEP_ON = os.environ.get('MV_FALLS_SEP', '1') != '0'
ROLL_DZ = dict(back=-1.6, core=0.0, lip=0.7, lit=1.4, veil=2.1)
ROLL_DZ0 = dict(back=-1.6, core=0.0, lip=0.3, lit=0.6, veil=0.9)


# round 6 V18: the brink in steps. The rock slab is a solid and stays as it is, so the steps are in the water: across the lip the
# open width is cut into segments 44-96 u wide; each lifts the water's roll over the brink (profile rows 1 and 2, over the lip water and
# the slab's top) by 0 or 2-6 u, a hump of water piling over an uneven sill, and throws its curtain a little further or shorter
# (THROW, up to +-6 u at the pool, a lifted step throws further). All layers take the same offsets per column, so their order holds.
STEP_SEED = 6181
STEP_W = (44.0, 96.0)       # segment widths across the lip
STEP_H = (2.0, 6.0)         # the lift of a stepped segment (a third of the segments stay at 0)
STEP_EASE = 10.0            # u: the blend between two segments
THROW_K = (0.6, 3.0)        # extra throw at the pool: THROW_K[0] x (lift - 3) + THROW_K[1] x a per-segment value in -1..1
_STEPS = []


def brink_steps():
    """-> [(y0, y1, lift, throw)] across the lip, y relative to the lip's centre (round 6 V18; empty with MV_FALLS_LIP6=0)"""
    if not LIP6_ON: return []
    if _STEPS: return _STEPS
    rng = np.random.RandomState(STEP_SEED); hw = CURB_Y - CURB_HW + EMBED + 20.0
    y = -hw
    while y < hw:
        w = rng.uniform(*STEP_W); h = 0.0 if rng.uniform() < 0.33 else rng.uniform(*STEP_H)
        _STEPS.append((y, min(y + w, hw), h, THROW_K[0] * ((h if h else 3.0) - 3.0) + THROW_K[1] * rng.uniform(-1.0, 1.0))); y += w
    return _STEPS


def step_at(yr):
    """-> (lift, throw) at y relative to the lip's centre: the segments blended over STEP_EASE"""
    def S(t): t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)
    lift = thr = 0.0
    for (a, b, h, t_) in brink_steps():
        wgt = S((yr - a) / STEP_EASE + 0.5) - S((yr - b) / STEP_EASE + 0.5)
        lift += h * wgt; thr += t_ * wgt
    return lift, thr


def roll_dz(layer, i):
    """z offset of a layer over the core on the roll (times 1 - ramp in sheet()), row i of the profile"""
    if not SEP_ON: return {'back': -1.6, 'core': 0.0, 'veil': 0.7, 'lit': 0.35, 'lip': 0.0}[layer]
    return (ROLL_DZ0 if i == 0 else ROLL_DZ)[layer]
FOAM_TINT = (0.78, 0.80, 0.79)   # additive: kept under 1 so the dense band over the pool reads as foam, not a light
# overhaul 7 falls pass (skink52: "the waterfall doesn't appear to intersect with the actual water ... we also want an appropriate particle
# system for the drips / water mask to show it's moving"): layout.plunge_basin() widens the pool round the foot (MV_PLUNGE_BASIN), the
# curtain necks in toward the pool (NECK) so both ends land in open water, a whitewater boil sits on the impact line (plunge_boil) and a
# second foam ring drifts outward (foam_ring(drift=True)); tools/mv_falls_fx.py places Valve's particles. MV_FALLS_BOIL=0 drops the boil
# and the drift ring; MV_FALLS_FX=0 brings back the overhaul 6 particles.
NECK = -8.0                 # the sheets' half width changes by this from the lip to the pool (was +8: the ends landed on the shore)
BOIL_ON = os.environ.get('MV_FALLS_BOIL', '1') != '0'
BOIL_MAT = MATDIR + '/mv_fall_boil.vmat'     # additive, scrolls outward (V away from the fall)
BOIL_ROWS = ((-6.0, -4.0), (2.0, 5.0), (10.0, 9.0), (22.0, 8.0), (38.0, 4.5), (58.0, 3.0))   # (d along the downstream normal, h over the pool)
BOIL_RATE = 0.35            # V / s; V = d / 48 u -> the boil's picture moves outward at about 17 u/s
DRIFT_DZ = 0.8              # the drift ring sits this far over the static foam ring (2.0 u over the water)
DRIFT_TINTS = (0.50, 0.36, 0.22, 0.10, 0.04)   # per rho band of the ring (a scrolling texture cannot carry the radial falloff)
DRIFT_RATE = 0.25           # V / s; V = d / 96 u -> the drift foam moves outward at about 24 u/s
def drift_mat(k): return '%s/mv_fall_drift_%d.vmat' % (MATDIR, k)
# overhaul 7 round 2 (Valve reference pass): a LIT layer on the curtain, Valve's de_anubis falling water copied (its live material is
# materials/anubis/models/unique/water_falling02.vmat, decompiled 21 Dec 2026 with tools/vmatc.py: csgo_vertexlitgeneric, F_TRANSLUCENT,
# specular direct + indirect, detail texture, colour scrolled along U, normal and detail offsets driven by time; the older
# materials/de_anubis/... copy names textures that are not in the pak). Our sheets are unlit, so they never catch the sun: this layer
# carries moving highlights over them. Ours differs only where it must: the colour + translucency are the stock picture as our PNGs
# (with l / r edge strips whose alpha fades out, as our other layers), the normal is the stock one decoded, and the colour scroll is a
# frac(time) expression (the stock one uses g_vTexCoordScrollSpeed; same motion, no float drift). UV contract as Valve's: U ALONG the
# flow (U grows UP the fall, so the +U scroll moves the picture down), V across. Between the core and the veil (LIT_F of the way), front
# faces only. MV_FALLS_LIT=0 drops it.
LIT_ON = os.environ.get('MV_FALLS_LIT', '1') != '0'
def lit_mat(part=''): return '%s/mv_fall_lit%s.vmat' % (MATDIR, ('_' + part) if part else '')
LIT_F = 0.5                 # the layer lies this share of the way from the core to the veil (core 0, veil 1)
LIT_LEN = 320.0             # u down the fall per U repeat at the lip (density falls by V_STRETCH as the other layers; 1024 px)
LIT_W = 160.0               # u across per V repeat (512 px: square texels with LIT_LEN)
# round 3 (verify_water risk 1): the stock picture's alpha is zero over the outer ~19 % of V each side (rows 0-80 and 432-512 of 512;
# mean alpha > 0.02 only in V 0.16-0.84), so at 160 u a repeat the layer showed as ~2.5 ribbons with ~55-u gaps and the left edge strip
# (V 0-0.21) had no highlight at all. Now V runs over the visible band LIT_BAND only: the sheet is cut into LIT_NSEG ~ width /
# (LIT_W x band) segments (square texels kept), each mapped band edge to band edge, their seams on grid columns (each face its own V,
# so the seam is a clean UV split, not a smear); the outer segments start / end on the band edges, so both edge fades work on picture.
# MV_FALLS_LIT_BAND=0: the old 160-u repeats
LIT_BAND_ON = os.environ.get('MV_FALLS_LIT_BAND', '1') != '0'
LIT_BAND = (0.19, 0.81)
LIT_OPACITY = 0.6           # g_flOpacityScale (stock live 1.0, the older de_anubis copy 0.5): over our core a lighter hand
LIT_RATES = dict(color=(0.5, 0.0), detail=(0.75, 0.0), normal=(0.05, 0.6))   # Valve's, in U / V repeats per second
LIT_ROUGH = 46.0 / 255.0    # the stock g_tMetalness constant's G (4x4 texture: 0, 46, 0, 255): its roughness
LIT_SRC = {
    'color': 'materials/models/props/hr_massive/liquids/survival_river_04_color_psd_a205b169.vtex_c',
    'normal': 'materials/models/props/hr_massive/liquids/survival_river_04_normal_psd_9060ae23.vtex_c',
    'detail': 'materials/models/props/hr_massive/liquids/survival_river_04_detail_psd_ae7e7d09.vtex_c',
}
# animated caustics (de_anubis puts Valve's de_nuke caustics decal 37 times by its pools and the stone at its waterfall foot): our own
# copy of materials/de_nuke/hr_nuke/caustics_001_decal.vmat (csgo_static_overlay, F_BLEND_MODE 3 (modulate), F_TEXTURE_ANIMATION 8 x 8
# cells, 60 frames, 0.05 s each), its params as decompiled and its compiled texture referenced as is (cs2-gotchas: an output texture
# must name a .vtex_c), plus mapbuilder.nonsolid; meshes physicsType none. Patches (UV 0..1 = one cell) on the pool floor round the
# plunge, the shelf top behind the curtain, the lip slab's underside over it and the tops of the foot rocks. MV_FALLS_CAUSTICS=0 drops them.
CAUS_ON = os.environ.get('MV_FALLS_CAUSTICS', '1') != '0'
CAUS_MAT = MATDIR + '/mv_fall_caustics.vmat'
CAUS_SRC = 'materials/de_nuke/hr_nuke/caustics/caustics_004_color_mks_25af7814.vtex_c'
CAUS_STOCK = 'materials/de_nuke/hr_nuke/caustics_001_decal.vmat'
CAUS_DEPTH = (6.0, 56.0)    # floor patches only where the bed is this far (u) under the water (deeper: the water's fog hides them)
CAUS_DZ = dict(floor=1.5, shelf=1.0, ceiling=1.0, rock=0.8)    # off the surface (the floor's: off the terrain MESH, ground_mesh_z below)
# (round 3c) the floor patches followed the analytic height L.height + 2 u, but the terrain mesh over the pool is a 64-u grid of it
# (mv_terrain.tile_res): on the basin's flanks it lies up to ~9 u over the analytic surface (patches half buried: hard cut lines through
# the pattern) or ~20 u under it (patches hanging in the water). They now follow the mesh itself (ground_mesh_z: the grid's two
# triangulations, the higher one) on a finer grid, so no vertex is under the ground and none floats more than DZ + the diagonal spread.
CAUS_N = dict(floor=12)     # grid quads per patch side (default 6): 6-u quads on the floor, so the patch follows the mesh's cell creases
CAUS_MESH_Z = os.environ.get('MV_CAUS_MESH_Z', '1') != '0'      # 0: the round-2 placement (analytic height)
if not CAUS_MESH_Z: CAUS_DZ['floor'] = 2.0     # (r3c review) the round-2 offset too, so MV_CAUS_MESH_Z=0 rebuilds round 2's mesh exactly

CLOUD = bool(os.environ.get('MV_CLOUD_DATA'))      # tools/cloud_data.py: no game files here, so noise stands in for Valve's pictures (off on the PC)
PAK = os.path.join(os.environ.get('CS2_ROOT', r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'),
                   'game', 'csgo', 'pak01_dir.vpk')
S2V = (sorted(glob.glob('C:/source2/apps/s2v_cli_*/Source2Viewer-CLI.exe')) or [None])[-1]
SRC_CACHE = os.path.join(OUT, 'ov6', 'w5', 'src')
STOCK_TEX = {
    'cascade': 'materials/models/props/de_aztec/hr_aztec/aztec_water/aztec_water_cascades_02.vmat_c',
    'foam': 'materials/dev/water_foam_normal_psd_9e59106f.vtex_c',
}
PARTICLE_FOOT = 'particles/water_fx/waterfall_base.vpcf'
PARTICLE_MIST = 'particles/rain_fx/rain_mist.vpcf'
SOUND_EVENT = 'mv.amb.waterfall'
SOUND_FILE = 'sounds/ambient/aztec2/swamp_waterfall.vsnd'
RR = 'models/props/de_aztec/hr_aztec/aztec_stairs/aztec_river_rock_0%d.vmdl'
# measured LOD0 bounds (tools/mv_open_edges.model_mesh, 20 Dec 2026): centred on the origin
ROCK_HALF = {1: (16.2, 24.5, 10.0), 2: (17.2, 14.0, 25.8), 3: (23.7, 27.2, 30.7), 4: (20.3, 19.2, 29.4), 5: (26.2, 18.3, 38.1)}


def lip():
    """the lip and pool the generator builds (mv_places.waterfall): numbers every part of the fall is fitted to"""
    x = L.FALL_X; y = float(L.river_y(x))
    return dict(x=x, y=y, x_edge=x + CUR, x_slab=x + CUR + SLAB_OVER, z_top=L.UPPER_WATER_Z, z_slab=L.UPPER_WATER_Z + SLAB_TOP,
                z_pool=L.WATER_Z, open_hw=CURB_Y - CURB_HW, sheet_hw=LIP_SHEET_HW, shelf_x=(x + SHELF[0], x + SHELF[1]),
                shelf_z=L.WATER_Z + SHELF[2])


def lip_shapes(P, ME, mat_):
    """-> (slab, [curb, curb]) shapes (create/primitives + meshedit) of the rock lip mv_places.waterfall builds: the slab under the lip
    water (FALL_X - 30 .. its front SLAB_OVER past the water's edge, 18 .. 2 u under the water) and the two noise-deformed side curbs.
    The curbs start 7 u further upstream, end CURB_FRONT past the slab's front and reach 4 u lower, so no face of a curb is coplanar with
    one of the slab (W5 pass 2: check_world 15 found the curbs' ends flush with the slab, 16 coplanar pairs, 6,908 u2)"""
    lp = lip(); x, y, wz = lp['x'], lp['y'], lp['z_top']
    slab = P.box((x - 30.0, y - 222.0, wz - 18.0), (x + CUR + SLAB_OVER, y + 222.0, wz + SLAB_TOP), mat=mat_)
    if ABUT_ON: slab = _broken_front(ME, slab)
    curbs = [ME.noise(ME.subdivide(P.box((x - CURB_BACK, y + sg * CURB_Y - CURB_HW, wz - CURB_DROP),
                                         (x + CUR + SLAB_OVER + CURB_FRONT, y + sg * CURB_Y + CURB_HW, wz + 12.0), mat=mat_), 6 if ABUT_ON else 1), *((3.0, 24.0) if ABUT_ON else (2.5, 40.0)), 21 + sg)
             for sg in (-1, 1)]
    return slab, curbs


def lip_water_grid(cell=128.0):
    """-> (X, Y) grid of the lip's water sheet: from the upper river's end line (mv_terrain.upper_river_end: the river strip ends on a
    line slanted across the lip, x -5594 at the south curb to -5614 at the north) to the lip edge, LIP_SHEET_HW either side. W5 passes 1-2
    started it square at FALL_X + 2: a hole in the water up to 14 u wide over the north half and 3-4 u of water over water at the south
    curb (check_world 15); squaring the river's end instead carried the river's fitted width over the steep north bank (check_play 6)"""
    import mv_terrain as TER_
    lp = lip(); p0, nr = TER_.upper_river_end()
    ny = max(1, int(round(2 * LIP_SHEET_HW / cell)))
    ys = np.linspace(lp['y'] - LIP_SHEET_HW, lp['y'] + LIP_SHEET_HW, ny + 1)
    x0 = p0[0] + nr[0] * (ys - p0[1]) / nr[1]                 # the end line at each y
    nx = max(1, int(round((lp['x_edge'] - x0.mean()) / cell)))
    t = np.linspace(0.0, 1.0, nx + 1)
    X = x0[None, :] + (lp['x_edge'] - x0[None, :]) * t[:, None]
    Y = np.repeat(ys[None, :], nx + 1, 0)
    return X, Y


def lip_water(group, mat_):
    """the lip's water volume (mv_terrain.water_volume, as rect_sheet makes it) on lip_water_grid()"""
    import vmesh, mv_terrain as TER_
    import mv_rapids                                                   # fix round 23 Dec: the rapid's water, its foam painted per vertex
    rap = mv_rapids.water_mat(mat_); fine = rap != mat_
    X, Y = lip_water_grid(48.0) if fine else lip_water_grid(); Z = np.full(X.shape, lip()['z_top'])
    verts, faces, mats = vmesh.grid_sheet(X, Y, Z, lambda i, j: rap)
    TER_.water_volume(verts, faces, lip()['z_top'] - 8.0, rap, group, pieces=True, paint=mv_rapids.water_paint(verts) if fine else None)
    return len(faces)


def lip_coplanar():
    """-> (pairs, u2): faces of a curb coplanar with (within 0.5 u, facing the same way) and overlapping a face of the slab by 4 u2 or more,
    as check_world 15 counts them"""
    _c = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'create'))
    if _c not in sys.path: sys.path.append(_c)
    import primitives as P, meshedit as ME, mv_placecheck as PC
    slab, curbs = lip_shapes(P, ME, 'materials/x.vmat')
    def tris(sh):
        v = np.asarray(sh[0], float); return np.array([v[[f[0], f[k], f[k + 1]]] for f in sh[1] for k in range(1, len(f) - 1)])
    S_ = tris(slab); n_ = 0; a_ = 0.0
    for cb in curbs:
        for B in tris(cb):
            nb = np.cross(B[1] - B[0], B[2] - B[0]); l = np.linalg.norm(nb)
            if l < 1e-9: continue
            nb = nb / l
            for A in S_[((S_.min(1) <= B.max(0) + 0.6) & (S_.max(1) >= B.min(0) - 0.6)).all(1)]:      # (gen 11: the finer lip, by boxes first)
                na = np.cross(A[1] - A[0], A[2] - A[0]); na = na / np.linalg.norm(na)
                if na @ nb < 0.999 or np.abs((B - A[0]) @ na).max() > PC.ZF_D: continue
                ar = PC.tri_overlap(A, B, na)
                if ar >= PC.ZF_AREA: n_ += 1; a_ += ar
    return n_, round(a_, 1)


# ---------------------------------------------------------------- the profile and the sheets
def _wave(yn, k):
    """small waviness across the lip, periodic-free sum of sines (yn in -1..1)"""
    return 0.55 * math.sin(3.1 * yn * math.pi + 0.7 + k) + 0.30 * math.sin(7.3 * yn * math.pi + 2.1 + 2 * k) + 0.15 * math.sin(13.7 * yn * math.pi + k)


def profile(n_fall=14):
    """the core's centre-line profile: rows (x, z, t) from the roll over the slab to POOL_DIP under the pool. t = flight time (s; the
    roll rows get negative / small times from their path length at V0)."""
    lp = lip(); xe, zt = lp['x_edge'], lp['z_top']
    # the roll: starts 1.2 u under the lip water 14 u back (its start line is under the water surface), rises 0.3 u over it, crosses
    # the water's edge and clears the slab corner (SLAB_OVER out, 2 u under the water) by 1 u
    # (rows over the lip water stay 0.7 u or more off it: check_world 15 calls faces within 0.5 u a z-fight)
    roll = [(xe - 14.0, zt - 1.0), (xe - 5.0, zt + 0.8), (xe + 1.5, zt + 0.7), (xe + SLAB_OVER + 1.5, lp['z_slab'] + 1.2)]
    rows = []; t = 0.0
    seg = [math.hypot(roll[i + 1][0] - roll[i][0], roll[i + 1][1] - roll[i][1]) for i in range(len(roll) - 1)]
    t0 = -sum(seg) / V0
    acc = t0
    for i, (x, z) in enumerate(roll):
        rows.append((x, z, acc))
        if i < len(seg): acc += seg[i] / V0
    x0, z0 = roll[-1]
    vz0 = -45.0                                    # already heading down after the roll
    z_end = lp['z_pool'] - POOL_DIP
    # t at z_end: z0 + vz0 t - g t^2 / 2 = z_end
    a, b, c = -GRAVITY / 2.0, vz0, z0 - z_end
    T = (-b - math.sqrt(b * b - 4 * a * c)) / (2 * a)
    for k in range(1, n_fall + 1):
        s = (k / n_fall) ** 1.35                    # denser near the top, where the arc bends most
        tk = T * s
        rows.append((x0 + V0 * tk, z0 + vz0 * tk - GRAVITY * tk * tk / 2.0, tk))
    return np.array(rows), T


def sheet(layer, n_cols_core=20, n_cols_edge=3, n_fall=14):
    """-> dict(V (R, C, 3) grid, uv (R, C, 2), mats per column strip, ...) for one layer"""
    lp = lip(); P = LAYERS[layer]
    prof, T = profile(n_fall)
    R = len(prof)
    hw_top = lp['open_hw'] + EMBED + P['dhw']
    hw_bot = hw_top + NECK
    # columns: [edge strip | core | edge strip], parameter q in [0, 1] across, and U per column
    ce = n_cols_edge; cc = n_cols_core
    q_edge = EDGE_W / (2 * hw_top)
    qs = list(np.linspace(0.0, q_edge, ce + 1)) + list(np.linspace(q_edge, 1 - q_edge, cc + 1))[1:] + list(np.linspace(1 - q_edge, 1.0, ce + 1))[1:]
    us = list(np.array(qs) * (2 * hw_top) / REP_U)           # overhaul 7: one world scale across (edge strips included)
    part = ['l'] * ce + [''] * cc + ['r'] * ce            # per column strip (between column j and j + 1)
    C = len(qs)
    V = np.zeros((R, C, 3)); UV = np.zeros((R, C, 2))
    # overhaul 7: V by arc length down the centre-line profile, density falling linearly by V_STRETCH toward the bottom
    s_ = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(prof[:, 0]), np.diff(prof[:, 1])))]); Ltot = float(s_[-1])
    vv = (s_ - 0.5 * V_STRETCH * s_ * s_ / Ltot) / VLEN
    for i, (x, z, t) in enumerate(prof):
        f = max(0.0, t) / T                                  # 0 at the lip, 1 at the pool
        hw = hw_top + (hw_bot - hw_top) * f
        for j, q in enumerate(qs):
            yn = 2.0 * q - 1.0
            y = lp['y'] + yn * hw
            ramp = min(1.0, f / 0.22)                            # the layers part over the first fifth of the fall
            dx = BOW * (1.0 - yn * yn) * f + (2.5 * _wave(yn, 0) + 0.8 * _wave(yn, 1 + ORDER.index(layer))) * f     # shared waviness + a little per layer
            dx += P['off'] * ramp + P['splay'] * max(0.0, (f - 0.6) / 0.4) ** 1.5
            lift = 0.0
            if LIP6_ON:                                          # round 6 V18: the stepped brink (brink_steps), per column
                lift, thr = step_at(yn * (lp['open_hw'] + EMBED))
                dx += thr * f
                lift = lift if i in (1, 2) and not (V2_ON and layer == 'back') else 0.0      # (gen 11: the crowns are the tongues'; the back sheet lies under them)
            # on the roll the layers lie on each other, parted in height: the back sheet 1.6 u under the core (under the lip water
            # where the core is over it), the veil 0.7 u over it
            zz = z + roll_dz(layer, i) * (1.0 - ramp) + lift
            V[i, j] = (x + dx, y, zz)
            UV[i, j] = (us[j], vv[i])
    return dict(V=V, UV=UV, part=part, layer=layer, T=T, prof=prof, u_left=float(us[0]), u_right=float(us[-1]), e_u=EDGE_W / REP_U)


def mesh_faces(sh, back=False):
    """-> (verts, faces, mats, uvs) for polymesh_open; front faces face +x (downstream), back=True the reversed twin"""
    V, UV = sh['V'], sh['UV']; R, C = V.shape[:2]
    verts = V.reshape(-1, 3)
    def vi(i, j): return i * C + j
    faces, mats, uvs = [], [], []
    for i in range(R - 1):
        for j in range(C - 1):
            loop = [vi(i, j), vi(i + 1, j), vi(i + 1, j + 1), vi(i, j + 1)]
            uv = [tuple(UV[i, j]), tuple(UV[i + 1, j]), tuple(UV[i + 1, j + 1]), tuple(UV[i, j + 1])]
            if back: loop = loop[::-1]; uv = uv[::-1]
            faces.append(loop); uvs.append(uv); mats.append(mat(sh['layer'], sh['part'][j]))
    return verts, faces, mats, uvs


def face_normals(verts, faces):
    V = np.asarray(verts, float); out = []
    for f in faces:
        p = V[f]; n = np.zeros(3)
        for k in range(len(f)): n += np.cross(p[k], p[(k + 1) % len(f)])
        out.append(n / (np.linalg.norm(n) + 1e-12))
    return np.array(out)


# ---------------------------------------------------------------- the foam ring
def impact_line(n=24):
    """the core's foot on the pool surface: (x, y) where the core crosses the pool level, per column"""
    sh = sheet('core'); V = sh['V']; zp = lip()['z_pool']
    pts = []
    for j in range(V.shape[1]):
        col = V[:, j]
        for i in range(len(col) - 1):
            if col[i, 2] >= zp >= col[i + 1, 2]:
                f = (col[i, 2] - zp) / (col[i, 2] - col[i + 1, 2]); pts.append(col[i, :2] + f * (col[i + 1, :2] - col[i, :2])); break
    return np.array(pts)


def _water_ok(x, y, zp):
    """the pool bed is under the water here (foam never lies on a bank)"""
    return float(L.height(np.array([x]), np.array([y]))[0]) < zp - 2.0


def foam_ring(n_side=18, n_end=8, rhos=(0.0, 0.07, 0.18, 0.36, 0.62, 1.0), drift=False):
    """-> (verts, faces, mats, uvs): a stadium-shaped band round the impact line, V = 0 at the fall, 1 at the ragged outer edge.
    drift=True: the moving twin DRIFT_DZ higher, V in world units (d / 96 u, scrolled outward), one material per rho band (DRIFT_TINTS)"""
    lp = lip(); zp = lp['z_pool']; z = zp + FOAM_DZ + (DRIFT_DZ if drift else 0.0)
    imp = impact_line()
    ys = imp[:, 1]; order = np.argsort(ys); imp = imp[order]
    # only where the pool is water: the lip is as wide as the river below it, so the fall's two ends land on the banks' edges
    wet = np.array([_water_ok(px + 6.0, py, zp) for px, py in imp])
    imp = imp[np.nonzero(wet)[0].min():np.nonzero(wet)[0].max() + 1]
    ya, yb = imp[0, 1] + 6.0, imp[-1, 1] - 6.0
    def cx(y): return float(np.interp(y, imp[:, 1], imp[:, 0]))
    ring = []          # (base x, y, direction angle phi from +x)
    for y in np.linspace(ya, yb, n_side): ring.append((cx(y), y, 0.0))
    for a in np.linspace(0, math.pi, n_end + 2)[1:-1]: ring.append((cx(yb), yb, a))
    for y in np.linspace(yb, ya, n_side): ring.append((cx(y), y, math.pi))
    for a in np.linspace(math.pi, 2 * math.pi, n_end + 2)[1:-1]: ring.append((cx(ya), ya, a))
    N = len(ring); RN = len(rhos)
    verts = []; per = []
    for k, (bx, by, phi) in enumerate(ring):
        d_in = 3.0
        d_out = 80.0 + 40.0 * math.cos(phi)                       # 120 downstream, 80 at the ends, 40 behind (the shelf is 64 u back)
        d_out *= 1.0 + 0.12 * math.sin(5.0 * 2 * math.pi * k / N + 0.4) + 0.07 * math.sin(11.0 * 2 * math.pi * k / N + 1.3)
        dx, dy = math.cos(phi), math.sin(phi)
        while d_out > d_in + 10.0 and not _water_ok(bx + dx * d_out, by + dy * d_out, zp): d_out -= 6.0
        while d_out > d_in + 2.0 and not _water_ok(bx + dx * d_out, by + dy * d_out, zp): d_out -= 1.0    # W5-R3: finish in 1-u steps
        row = []
        for r in rhos:
            d = d_in + (d_out - d_in) * r
            verts.append((bx + dx * d, by + dy * d, z)); row.append(len(verts) - 1)
        per.append(row)
    # U: arc length along the middle ring / 96 u, wrapped as a closed loop (the last quad repeats the first U + whole number)
    mid = np.array([verts[per[k][2]][:2] for k in range(N)])
    seg = np.linalg.norm(np.roll(mid, -1, 0) - mid, axis=1)
    total = seg.sum(); reps = max(1, int(round(total / 96.0))); scale = reps / total
    U = np.concatenate([[0.0], np.cumsum(seg)]) * scale
    faces, mats, uvs = [], [], []
    for k in range(N):
        k2 = (k + 1) % N; u0, u1 = U[k], U[k + 1]
        for r in range(RN - 1):
            # CCW seen from above: inner k -> inner k2 -> outer k2 -> outer k ... the ring runs clockwise or not depending on phi:
            # fixed by the normal test below
            loop = [per[k][r], per[k][r + 1], per[k2][r + 1], per[k2][r]]
            if drift:
                dv = [math.hypot(verts[i][0] - ring[kk][0], verts[i][1] - ring[kk][1]) / 96.0 for i, kk in zip(loop, (k, k, k2, k2))]
                uv = [(u0, dv[0]), (u0, dv[1]), (u1, dv[2]), (u1, dv[3])]
                faces.append(loop); uvs.append(uv); mats.append(drift_mat(r))
                continue
            uv = [(u0, rhos[r]), (u0, rhos[r + 1]), (u1, rhos[r + 1]), (u1, rhos[r])]
            faces.append(loop); uvs.append(uv); mats.append(FOAM_MAT)
    n = face_normals(verts, faces)
    if np.median(n[:, 2]) < 0:
        faces = [f[::-1] for f in faces]; uvs = [u[::-1] for u in uvs]
    return np.array(verts, float), faces, mats, uvs


def plunge_boil(n_end=3):
    """(overhaul 7 falls pass) -> (verts, faces, mats, uvs): the whitewater boil where the curtain hits the pool, a low dome along the wet
    impact line. Its first row starts under the water inside the sheets (their bottom edge is buried in it), it rises to 9 u over the
    pool 10 u downstream and settles to 3 u (2.5 u over the static foam, 1 u over the drift ring: check_world 15) 58 u out. The ends
    taper over n_end extra stations 8 u apart. U = y / 64 u, V = d / 48 u (scrolled outward). Front faces up / downstream."""
    lp = lip(); zp = lp['z_pool']
    imp = impact_line(); imp = imp[np.argsort(imp[:, 1])]
    wet = np.array([_water_ok(px + 6.0, py, zp) for px, py in imp])
    imp = imp[np.nonzero(wet)[0].min():np.nonzero(wet)[0].max() + 1]
    N = len(imp)
    # plan normal pointing downstream per station
    tg = np.gradient(imp, axis=0); nrm = np.stack([tg[:, 1], -tg[:, 0]], 1); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    nrm[nrm[:, 0] < 0] *= -1.0
    tan = tg / np.linalg.norm(tg, axis=1, keepdims=True)
    st = []          # (base xy, normal, height scale)
    for k in range(n_end, 0, -1): st.append((imp[0] - tan[0] * 8.0 * k, nrm[0], 1.0 - k / (n_end + 1.0)))
    for i in range(N): st.append((imp[i], nrm[i], 1.0))
    for k in range(1, n_end + 1): st.append((imp[-1] + tan[-1] * 8.0 * k, nrm[-1], 1.0 - k / (n_end + 1.0)))
    verts, per = [], []
    for (b, n_, hs) in st:
        row = []
        for (d, h) in (BOIL_ROWS_V2 if V2_ON else BOIL_ROWS):
            hh = max(3.0, h * hs) if h > 0 else h        # never under 3 u where it is over the water (the drift ring is at 2)
            p = b + n_ * d * (0.6 + 0.4 * hs)
            verts.append((float(p[0]), float(p[1]), zp + hh)); row.append(len(verts) - 1)
        per.append(row)
    faces, mats, uvs = [], [], []
    for a in range(len(st) - 1):
        rows_ = BOIL_ROWS_V2 if V2_ON else BOIL_ROWS
        for r in range(len(rows_) - 1):
            loop = [per[a][r], per[a][r + 1], per[a + 1][r + 1], per[a + 1][r]]
            uv = [(verts[i][1] / 64.0, rows_[rr][0] / 48.0) for i, rr in zip(loop, (r, r + 1, r + 1, r))]
            faces.append(loop); uvs.append(uv); mats.append(BOIL_MAT)
    n = face_normals(verts, faces)
    if np.median(n[:, 2]) < 0: faces = [f[::-1] for f in faces]; uvs = [u[::-1] for u in uvs]
    return np.array(verts, float), faces, mats, uvs


# ---------------------------------------------------------------- (round 2) the lit layer and the caustics
def lit_sheet():
    """-> dict(V, UV, part, vface, v_left, v_right, e_vl, e_vr, nseg): the lit layer, LIT_F of the way from the core to the veil at
    every grid point (so it starts under the lip water and ends under the pool as they do, and stays between them in the sheet order
    back < core < lit < veil). UV = (U along the flow, growing UP the fall: -V_core * VLEN / LIT_LEN; V across). vface (C - 1, 2): the V
    of each face column at its left / right grid column (round 3: band segments, see LIT_BAND; UV[..., 1] holds the left values);
    v_left / v_right: V at the sheet's two side edges; e_vl / e_vr: the edge strips' width in V."""
    sc, sv = sheet('core'), sheet('veil')
    V = sc['V'] + LIT_F * (sv['V'] - sc['V'])
    R, C = V.shape[:2]
    if SEP_ON:                       # round 4: its own place in the roll's stack (core < lip < lit < veil), not LIT_F of the veil's
        for i in range(R):
            ramp = min(1.0, max(0.0, sc['prof'][i, 2]) / sc['T'] / 0.22)
            V[i, :, 2] += (roll_dz('lit', i) - LIT_F * roll_dz('veil', i)) * (1.0 - ramp)
    # q across (the same column parameter both sheets use), from the top row's y
    y0, y1 = V[0, 0, 1], V[0, -1, 1]; q = (V[0, :, 1] - y0) / (y1 - y0)
    width = y1 - y0
    UV = np.zeros((R, C, 2))
    UV[:, :, 0] = -sc['UV'][:, :, 1] * VLEN / LIT_LEN
    yq = q * width
    if LIT_BAND_ON:
        b0, b1 = LIT_BAND
        nseg = max(1, int(round(width / (LIT_W * (b1 - b0)))))
        # seams on the grid columns nearest k * width / nseg (never inside an edge strip)
        mid = [j for j in range(1, C - 1) if sc['part'][j - 1] == '' and sc['part'][j] == '']
        cuts = [0]
        for k in range(1, nseg):
            j = min(mid, key=lambda jj: abs(yq[jj] - k * width / nseg)) if mid else None
            if j is not None and j > cuts[-1]: cuts.append(j)
        cuts.append(C - 1); nseg = len(cuts) - 1
        vface = np.zeros((C - 1, 2))
        for s_ in range(nseg):
            ja, jb = cuts[s_], cuts[s_ + 1]; ya, yb = yq[ja], yq[jb]
            for j in range(ja, jb):
                vface[j] = [b0 + (b1 - b0) * (yq[j] - ya) / (yb - ya), b0 + (b1 - b0) * (yq[j + 1] - ya) / (yb - ya)]
        w_l, w_r = yq[cuts[1]] - yq[cuts[0]], yq[cuts[-1]] - yq[cuts[-2]]
        UV[:, :-1, 1] = vface[None, :, 0]; UV[:, -1, 1] = vface[-1, 1]
        return dict(V=V, UV=UV, part=sc['part'], vface=vface, v_left=b0, v_right=b1, e_vl=(b1 - b0) * EDGE_W / w_l,
                    e_vr=(b1 - b0) * EDGE_W / w_r, nseg=nseg, cuts=cuts)
    UV[:, :, 1] = (q * width / LIT_W)[None, :]
    vface = np.stack([UV[0, :-1, 1], UV[0, 1:, 1]], 1)
    return dict(V=V, UV=UV, part=sc['part'], vface=vface, v_left=0.0, v_right=float(width / LIT_W), e_vl=EDGE_W / LIT_W,
                e_vr=EDGE_W / LIT_W, nseg=0, cuts=None)


def lit_faces():
    """-> (verts, faces, mats, uvs) of the lit layer, front faces only (the same winding as mesh_faces(front): facing downstream)"""
    sh = lit_sheet(); V, UV, vf = sh['V'], sh['UV'], sh['vface']; R, C = V.shape[:2]
    faces, mats, uvs = [], [], []
    for i in range(R - 1):
        for j in range(C - 1):
            loop = [i * C + j, (i + 1) * C + j, (i + 1) * C + j + 1, i * C + j + 1]
            faces.append(loop); mats.append(lit_mat(sh['part'][j]))
            uvs.append([(UV[i, j, 0], vf[j, 0]), (UV[i + 1, j, 0], vf[j, 0]), (UV[i + 1, j + 1, 0], vf[j, 1]), (UV[i, j + 1, 0], vf[j, 1])])
    return V.reshape(-1, 3), faces, mats, uvs


def _rock_top(model, x, y, z, yaw, sc):
    """-> f(px, py) = the rock's top z there (None off it), from its LOD0 triangles (tools/mv_open_edges.model_mesh), or None"""
    try:
        import check_play as CP, mv_open_edges as O
        r = O.model_mesh(model)
    except Exception:
        return None
    if r is None: return None
    T = (np.asarray(r[0], float) * sc) @ CP.rot_matrix((0.0, yaw, 0.0)).T + np.array([x, y, z])
    nz = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    T = T[nz[:, 2] > 1e-6]
    def top(px, py):
        a, b, c_ = T[:, 0, :2], T[:, 1, :2], T[:, 2, :2]; p = np.array([px, py])
        v0, v1, v2 = c_ - a, b - a, p - a
        d00 = (v0 * v0).sum(1); d01 = (v0 * v1).sum(1); d11 = (v1 * v1).sum(1); d20 = (v2 * v0).sum(1); d21 = (v2 * v1).sum(1)
        den = d00 * d11 - d01 * d01; ok = np.abs(den) > 1e-9
        u = np.where(ok, (d11 * d20 - d01 * d21) / np.where(ok, den, 1), -1); w = np.where(ok, (d00 * d21 - d01 * d20) / np.where(ok, den, 1), -1)
        ins = (u >= 0) & (w >= 0) & (u + w <= 1)
        if not ins.any(): return None
        zz = T[ins, 0, 2] + u[ins] * (T[ins, 2, 2] - T[ins, 0, 2]) + w[ins] * (T[ins, 1, 2] - T[ins, 0, 2])
        return float(zz.max())
    return top


_TERR_GRID = {}


def ground_mesh_z(px, py):
    """(round 3c) -> (z_hi, z_lo): the terrain MESH's height at (px, py) as mv_terrain.build_terrain writes it: the 512-u tile's grid of
    L.height at its cell size (mv_terrain.tile_res), the edge rows shared with a coarser tile interpolated (vmapgen.Terrain.grid). Each
    cell is a 4-vertex face the compiler splits on one of its diagonals (which one is not ours to choose): z_hi / z_lo are the higher /
    lower of the two triangulations there. None when mv_terrain cannot be imported (then callers use L.height)."""
    try:
        import vmapgen as G, mv_terrain as TER
    except Exception:
        return None
    t = 512
    tx = -L.TERRAIN_X + math.floor((px + L.TERRAIN_X) / t) * t; ty = -L.TERRAIN_Y + math.floor((py + L.TERRAIN_Y) / t) * t
    key = (int(tx), int(ty))
    if key not in _TERR_GRID:
        T = G.Terrain.__new__(G.Terrain); T.height = L.height; T.tile = t; T.tiles = {}
        for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
            k = (key[0] + dx * t, key[1] + dy * t)
            if -L.TERRAIN_X <= k[0] < L.TERRAIN_X and -L.TERRAIN_Y <= k[1] < L.TERRAIN_Y: T.tiles[k] = int(TER.tile_res(k[0] + t / 2, k[1] + t / 2))
        X, Y, Z = T.grid(*key); _TERR_GRID[key] = (T.tiles[key], Z)
    r, Z = _TERR_GRID[key]
    n = Z.shape[0] - 1
    fx = (px - key[0]) / r; fy = (py - key[1]) / r
    i = min(max(int(math.floor(fx)), 0), n - 1); j = min(max(int(math.floor(fy)), 0), n - 1)
    u = fx - i; v = fy - j
    a, b, c, d = Z[i, j], Z[i + 1, j], Z[i + 1, j + 1], Z[i, j + 1]          # (i, j), (i+1, j), (i+1, j+1), (i, j+1): grid_sheet's loop
    z_ac = a + u * (b - a) + v * (c - b) if u >= v else a + v * (d - a) + u * (c - d)      # split on a-c
    z_bd = (a + u * (b - a) + v * (d - a)) if u + v <= 1.0 else (c + (1.0 - u) * (d - c) + (1.0 - v) * (b - c))   # split on b-d
    return (float(max(z_ac, z_bd)), float(min(z_ac, z_bd)))


def floor_z(px, py):
    """(round 3c) the pool floor under (px, py) for the caustics: the terrain mesh's higher triangulation (ground_mesh_z), or L.height"""
    if CAUS_MESH_Z:
        g = ground_mesh_z(px, py)
        if g is not None: return g[0]
    return float(L.height(np.array([px]), np.array([py]))[0])


def caustic_patches():
    """-> [(kind, cx, cy, size, rot, flip)] where the caustics go: the pool floor round the plunge (shallow enough to see: the bed 6..70 u
    under the water over the whole patch), the shelf top behind the curtain, the lip slab's underside over the shelf, the foot rocks"""
    lp = lip(); x, yc, zp = lp['x'], lp['y'], lp['z_pool']; rng = np.random.RandomState(4410)
    out = []
    # the pool floor: the basin is a deep channel (90-135 u) between two shallow shelves (0-40 u) at |dy| ~90-220; caustics read only
    # where it is shallow, so 96-u patches along both shelves (one row of 72-u patches at |dy| 150: the shelves are ~110 u wide) from just past the boil to 600 u downstream, kept where every vertex of the
    # (rotated) patch is CAUS_DEPTH under the water
    for i, dx in enumerate(np.arange(215.0, 640.0, 78.0)):
        for sg in (-1.0, 1.0):
            for dy in (150.0,):
                s = 72.0; cx, cy = x + dx + rng.uniform(-6, 6), yc + sg * (dy + rng.uniform(-6, 6))
                rot = rng.uniform(0, 360); flip = rng.rand() < 0.5
                # (round 3c) on the mesh the shallow band is narrower than on the analytic surface (its 64-u cells blur the channel's
                # edge): a patch that does not fit as drawn is tried smaller and then square to the channel (rotation snapped to 90)
                tries = [(72.0, rot), (64.0, rot), (64.0, round(rot / 90.0) * 90.0), (56.0, round(rot / 90.0) * 90.0)] if CAUS_MESH_Z else [(72.0, rot)]
                for (s, rot) in tries:
                    g = np.linspace(-0.5, 0.5, 7); A, B = np.meshgrid(g, g); ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
                    X = cx + s * (A * ca - B * sa); Y = cy + s * (A * sa + B * ca)
                    h = np.array([floor_z(a_, b_) for a_, b_ in zip(X.ravel(), Y.ravel())])     # (round 3c) the mesh, not the analytic height
                    if (h < zp - CAUS_DEPTH[0]).all() and (h > zp - CAUS_DEPTH[1]).all(): out.append(('floor', cx, cy, s, rot % 360.0, flip)); break
    # the shelf top (x + 22..100, z WATER_Z + 10): four 72-u patches along it under the curtain, inset 6 u from its long edges
    sx0, sx1 = lp['shelf_x']
    for dy in (-135.0, -45.0, 45.0, 135.0):
        out.append(('shelf', 0.5 * (sx0 + sx1), yc + dy, 66.0, rng.choice([0.0, 90.0, 180.0, 270.0]), bool(dy > 0)))
    # the slab's underside over the shelf (its bottom is UPPER_WATER_Z - 18, flat from FALL_X - 30 to the slab's front; the curbs hang
    # 4 u lower at |dy| >= 188): reflected light off the pool, the classic caustic ceiling
    for dy in (-120.0, 0.0, 120.0):
        out.append(('ceiling', 0.5 * (sx0 + sx1), yc + dy, 72.0, rng.choice([0.0, 90.0, 180.0, 270.0]), bool(dy >= 0)))
    # the tops of the two big foot rocks (they stand 20 u out of the pool at the curtain's ends)
    for (model, rx, ry, rz, yaw, sc, why) in lip_rocks():
        if why == 'foot' and model.endswith('05.vmdl'): out.append(('rock', rx, ry, 40.0, rng.uniform(0, 360), False))
    return out


def caustics_mesh():
    """-> (verts, faces, mats, uvs): one grid (6 x 6 quads) per patch following its surface CAUS_DZ off it, UV 0..1 over the patch (one
    animation cell; the stock material clamps), rotated / mirrored per patch so neighbours differ. Faces face away from the surface."""
    lp = lip(); zbot = lp['z_top'] - 18.0
    verts, faces, mats, uvs = [], [], [], []
    rocks = {(round(r[1], 1), round(r[2], 1)): r for r in lip_rocks()}
    for (kind, cx, cy, s, rot, flip) in caustic_patches():
        n = CAUS_N.get(kind, 6) if CAUS_MESH_Z else 6; g = np.linspace(-0.5, 0.5, n + 1)
        ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        top = None
        if kind == 'rock':
            r = rocks.get((round(cx, 1), round(cy, 1)))
            top = _rock_top(r[0], r[1], r[2], r[3], r[4], r[5]) if r else None
            if top is None: continue
        P = np.zeros((n + 1, n + 1, 3)); ok = np.ones((n + 1, n + 1), bool)
        for a, gu in enumerate(g):
            for b, gv in enumerate(g):
                px = cx + s * (gu * ca - gv * sa); py = cy + s * (gu * sa + gv * ca)
                if kind == 'floor': pz = floor_z(px, py) + CAUS_DZ['floor']
                elif kind == 'shelf': pz = lp['shelf_z'] + CAUS_DZ['shelf']
                elif kind == 'ceiling': pz = zbot - CAUS_DZ['ceiling']
                else:
                    tz = top(px, py); ok[a, b] = tz is not None and tz > lp['z_pool'] + 1.0
                    pz = (tz if tz is not None else 0.0) + CAUS_DZ['rock']
                P[a, b] = (px, py, pz)
        base = len(verts)
        for a in range(n + 1):
            for b in range(n + 1): verts.append(tuple(P[a, b]))
        for a in range(n):
            for b in range(n):
                if not (ok[a, b] and ok[a + 1, b] and ok[a + 1, b + 1] and ok[a, b + 1]): continue
                zz = [P[a, b, 2], P[a + 1, b, 2], P[a + 1, b + 1, 2], P[a, b + 1, 2]]
                if (kind == 'rock' or not CAUS_MESH_Z) and max(zz) - min(zz) > 0.6 * s / 6 * 2.0: continue          # a steep step on a rock: leave the hole
                loop = [base + a * (n + 1) + b, base + (a + 1) * (n + 1) + b, base + (a + 1) * (n + 1) + b + 1, base + a * (n + 1) + b + 1]
                uv = [(g[a] + 0.5, g[b] + 0.5), (g[a + 1] + 0.5, g[b] + 0.5), (g[a + 1] + 0.5, g[b + 1] + 0.5), (g[a] + 0.5, g[b + 1] + 0.5)]
                if flip: uv = [(1.0 - u_, v_) for u_, v_ in uv]
                # CCW seen from above is (+u, +v) with u along +x-ish: test the normal and flip to face away from the surface
                nn = face_normals(np.array(verts, float), [loop])[0]
                want_up = kind != 'ceiling'
                if (nn[2] > 0) != want_up: loop = loop[::-1]; uv = uv[::-1]
                faces.append(loop); uvs.append(uv); mats.append(CAUS_MAT)
    # (review) drop the grid vertices no face uses (the holes off a rock's top): polymesh_open would give such a vertex an edge that
    # does not leave it, an invalid half-edge mesh for Hammer / resourcecompiler
    used = sorted({i for ff in faces for i in ff}); rm = {o: k for k, o in enumerate(used)}
    verts = [verts[i] for i in used]; faces = [[rm[i] for i in ff] for ff in faces]
    return np.array(verts, float).reshape(-1, 3), faces, mats, uvs


# ---------------------------------------------------------------- gen 11 (G3): the fall as separate tongues
# The gen 10 render check called the fall "wedges with a flat sheet in front": three full-width sheets of one straight extrusion, the lit
# sheet over them, and edge strips whose alpha jumped by a quarter at the join (textures(), the streak-hole factor), which drew a hard
# vertical line. MV_FALLS_V2=1 (default) keeps the back sheet (the dark water behind) and the emitters' numbers, and replaces the core,
# the veil, the lip band and the full lit sheet by
#   tongues   the water parts round the lip rocks into TONGUES: ribbons with their own width, throw, crown and picture, convex in plan,
#             their edges eaten into fingers by the texture's alpha (it scrolls with the water, so the raggedness falls too)
#   strands   thin ropes that leave the tongues part way down (their width grows from 0) and land further out; faster
#   lit       Valve's lit falling water on the three broad tongues only (V over the picture's visible band: soft at both edges)
#   spray     two low mist ribbons over the impact line, their height tapering to 0 at both ends, drifting opposite ways: they hide the
#             line where the curtain meets the pool
# and thickens the plunge foam with clouds of froth (plunge_foam_textures).
# Overdraw: see g3_overdraw(); it stays under the old stack's. Nothing here is compiled or seen in game.
V2_ON = os.environ.get('MV_FALLS_V2', '1') != '0'
TONGUE_MAT = MATDIR + '/mv_fall_tongue.vmat'
STRAND_MAT = MATDIR + '/mv_fall_strand.vmat'
def spray_mat(k): return '%s/mv_fall_spray_%d.vmat' % (MATDIR, k)
TONGUE_DX = 9.0             # the tongues' centre lines sit this far in front of the core's profile (the back sheet is 5 behind it)
ROLL_V2 = dict(tongue=0.8, lit=2.0, strand=2.8)      # z over the core's roll (check_world 15: 0.5 u is a z-fight; at 1.6 the lit layer lay 0.44 u
# off the tongue where the roll turns down: 205 u2 in gen 11's check, now 0.67)
ATLAS_T = 4                 # the atlas: 4 tongue pictures of 192 px, 4 strand pictures of 64 px (1024 px across, tiles down)
ATLAS_TW, ATLAS_S, ATLAS_SW = 192.0 / 1024.0, 4, 64.0 / 1024.0
def atlas_u(kind, k):
    """-> (u0, u1) of one picture in the atlas"""
    if kind == 'tongue': k = k % ATLAS_T; return k * ATLAS_TW, (k + 1) * ATLAS_TW
    k = k % ATLAS_S; return ATLAS_T * ATLAS_TW + k * ATLAS_SW, ATLAS_T * ATLAS_TW + (k + 1) * ATLAS_SW
# (dy0, dy1 at the brink, throw at the pool, lift of the crown, bulge, spread, atlas picture, V offset, lit). The gaps sit on the lip rocks
# (lip_rocks: dy -138, -64, 22, 101, 144); the last two run down the abutments at the lip's ends
TONGUES = (
    (-194.0, -148.0, -3.0, 0.0, 3.0, 4.0, 1, 0.13, False),
    (-134.0, -70.0, 1.0, 3.0, 8.0, 12.0, 0, 0.71, True),
    (-62.0, 18.0, 3.0, 4.5, 9.0, 14.0, 2, 0.37, True),
    (28.0, 98.0, 0.0, 2.0, 8.0, 12.0, 3, 0.05, True),
    (104.0, 142.0, -2.0, 1.0, 5.0, 10.0, 1, 0.55, False),
    (146.0, 194.0, -4.0, 0.0, 3.0, 4.0, 0, 0.29, False),
)
# (dy, width, throw past the core at the pool, start as a share of the fall, atlas picture, V offset)
STRANDS = (
    (-161.0, 13.0, 3.0, 0.00, 0, 0.2), (-140.0, 17.0, 4.0, 0.00, 1, 0.6), (-116.0, 12.0, 8.0, 0.03, 2, 0.9), (-86.0, 16.0, 7.0, 0.10, 3, 0.1),
    (-63.0, 17.0, 5.0, 0.00, 0, 0.45), (-38.0, 13.0, 9.0, 0.06, 1, 0.75), (-8.0, 18.0, 8.5, 0.02, 2, 0.3), (21.0, 18.0, 5.5, 0.00, 3, 0.8),
    (47.0, 12.0, 8.0, 0.08, 0, 0.5), (72.0, 16.0, 6.5, 0.03, 1, 0.0), (101.0, 17.0, 4.0, 0.00, 2, 0.95), (127.0, 12.0, 4.0, 0.06, 3, 0.2),
    (145.0, 16.0, 2.5, 0.00, 0, 0.55), (170.0, 12.0, 2.5, 0.02, 1, 0.7),
)
TONGUE_RATE, STRAND_RATE = 0.90, 1.20        # V units a second (V as the core's: VLEN u at the lip)
TONGUE_TINT, STRAND_TINT = (0.80, 0.85, 0.83), (0.86, 0.90, 0.89)
SPRAYS = ((9.0, 52.0, 12.0, 0.021, 0.0), (27.0, 34.0, 20.0, -0.030, 0.41))   # (in front of the impact line, height, lean outward, U / s, U offset)
SPRAY_TINT = (0.70, 0.74, 0.73)
BOIL_ROWS_V2 = ((-6.0, -4.0), (2.0, 5.0), (9.0, 8.0), (18.0, 6.5), (30.0, 3.0))      # the boil is the closed white water only; the ring carries the rest
SPRAY_ULEN = 260.0


def _core_rows(n_fall):
    """the core profile's rows with the arc-length V of sheet(): (prof, T, V per row)"""
    prof, T = profile(n_fall)
    s_ = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(prof[:, 0]), np.diff(prof[:, 1])))]); Lt = float(s_[-1])
    return prof, T, (s_ - 0.5 * V_STRETCH * s_ * s_ / Lt) / VLEN


def _bow(yr, f):
    """the plan bow and the shared waviness of sheet() at yr (from the lip's centre): one surface for every layer"""
    yn = max(-1.0, min(1.0, yr / (CURB_Y - CURB_HW + EMBED)))
    return BOW * (1.0 - yn * yn) * f + 2.5 * _wave(yn, 0) * f


def _side_wob(k, f, amp=3.0):
    """a ribbon's edge does not fall straight: -> (left, right) offsets in y at f"""
    a, b = 1.7 * k + 0.4, 2.9 * k + 1.1
    return amp * f * math.sin(4.2 * f + a), amp * f * math.sin(5.1 * f + b)


def tongue_grid(k, n_cols=6, n_fall=9, layer='tongue'):
    """-> dict(V (R, C, 3), q, v) of tongue k; layer 'lit' 1.8 u in front of it"""
    (d0, d1, thr, lift, bulge, spread, pic, vo, lit) = TONGUES[k]
    lp = lip(); prof, T, vv = _core_rows(n_fall); R = len(prof); C = n_cols + 1
    V = np.zeros((R, C, 3)); q = np.linspace(0.0, 1.0, C)
    for i, (x, z, t) in enumerate(prof):
        f = max(0.0, t) / T; ramp = min(1.0, f / 0.22); wl, wr = _side_wob(k, f)
        a, b = d0 - 0.5 * spread * f + wl, d1 + 0.5 * spread * f + wr
        a = max(a, -(CURB_Y - CURB_HW + EMBED) - 1.0); b = min(b, CURB_Y - CURB_HW + EMBED + 1.0)
        for j in range(C):
            yr = a + (b - a) * q[j]; e = 1.0 - (2.0 * q[j] - 1.0) ** 2
            dx = _bow(yr, f) + TONGUE_DX * ramp + thr * f + bulge * (e - 0.5) * f + (1.8 * ramp if layer == 'lit' else 0.0)
            # the crown: the water piles up over the sill in the middle of the tongue and dips toward its edges
            up = lift * e if i in (1, 2) else 0.0
            V[i, j] = (x + dx, lp['y'] + yr, z + (ROLL_V2[layer] if i else 0.3 * ROLL_V2[layer]) * (1.0 - ramp) + up)
    return dict(V=V, q=q, v=vv, pic=pic, vo=vo)


def _ribbon_faces(parts, back=False):
    """[(V grid, U per column, V per row, material)] -> (verts, faces, mats, uvs), front faces downstream"""
    verts, faces, mats, uvs = [], [], [], []
    for (V, us, vs, m) in parts:
        R, C = V.shape[:2]; base = len(verts); verts += [tuple(p) for p in V.reshape(-1, 3)]
        for i in range(R - 1):
            for j in range(C - 1):
                loop = [base + i * C + j, base + (i + 1) * C + j, base + (i + 1) * C + j + 1, base + i * C + j + 1]
                uv = [(us[j], vs[i]), (us[j], vs[i + 1]), (us[j + 1], vs[i + 1]), (us[j + 1], vs[i])]
                if back: loop = loop[::-1]; uv = uv[::-1]
                faces.append(loop); uvs.append(uv); mats.append(m)
    return np.array(verts, float), faces, mats, uvs


def tongues_mesh(back=False):
    import mv_rapids
    out = []
    for k in range(len(TONGUES)):
        g = tongue_grid(k); u0, u1 = atlas_u('tongue', g['pic'])
        # (24 Dec) from its second row on when the rapid's ribbon brings it there (mv_rapids.feed_grid ends on that row): with both drawn on the
        # last 9 u before the brink that strip was twice as white, a hard band along the lip
        o = 1 if mv_rapids.ON else 0
        out.append((g['V'][o:], u0 + (u1 - u0) * g['q'], g['v'][o:] + g['vo'], TONGUE_MAT))
    return _ribbon_faces(out, back)


def lit_tongues_mesh():
    """Valve's lit layer on the broad tongues: UV as lit_sheet's (U along the flow, growing up the fall; V across over LIT_BAND)"""
    verts, faces, mats, uvs = [], [], [], []
    for k, t in enumerate(TONGUES):
        if not t[8]: continue
        g = tongue_grid(k, layer='lit'); V = g['V']; R, C = V.shape[:2]
        for i, w_ in enumerate((0.06, 0.34, 0.66, 0.90)): V[i, :, 1:] = V[i, C // 2:C // 2 + 1, 1:] + w_ * (V[i, :, 1:] - V[i, C // 2:C // 2 + 1, 1:])      # (24 Dec) it opens out over the brink: a square start drew a line along it
        base = len(verts); verts += [tuple(p) for p in V.reshape(-1, 3)]
        U = -(g['v'] + g['vo']) * VLEN / LIT_LEN; W_ = LIT_BAND[0] + (LIT_BAND[1] - LIT_BAND[0]) * g['q']
        for i in range(R - 1):
            for j in range(C - 1):
                faces.append([base + i * C + j, base + (i + 1) * C + j, base + (i + 1) * C + j + 1, base + i * C + j + 1]); mats.append(lit_mat(''))
                uvs.append([(U[i], W_[j]), (U[i + 1], W_[j]), (U[i + 1], W_[j + 1]), (U[i], W_[j + 1])])
    return np.array(verts, float), faces, mats, uvs


def strands_mesh(n_fall=9):
    """the thin ropes: 2 columns each, width growing from 0 over the first fifth after their start, front faces only"""
    lp = lip(); prof, T, vv = _core_rows(n_fall); out = []
    for k, (dy, w, thr, f0, pic, vo) in enumerate(STRANDS):
        rows = [i for i in range(len(prof)) if max(0.0, prof[i, 2]) / T >= f0 - 1e-6] if f0 > 0 else list(range(len(prof)))
        V = np.zeros((len(rows), 3, 3)); u0, u1 = atlas_u('strand', pic)
        for a, i in enumerate(rows):
            x, z, t = prof[i]; f = max(0.0, t) / T; ramp = min(1.0, f / 0.22); wl, wr = _side_wob(k + 9, f, 5.0)
            ww = w * (min(1.0, max(0.12, (f - f0) / 0.2)) if f0 > 0 else 0.75 + 0.25 * f)
            if f0 <= 0: ww *= (0.05, 0.30, 0.62, 0.88, 1.0)[min(a, 4)]      # (24 Dec) a rope begins as a thread, not as a square end on the water
            for j, q in enumerate((-0.5, 0.0, 0.5)):
                yr = dy + 0.5 * (wl + wr) + ww * q
                dx = _bow(yr, f) + (TONGUE_DX + 3.0) * ramp + thr * f + (2.0 * f if j == 1 else 0.0)
                V[a, j] = (x + dx, lp['y'] + yr, z + (ROLL_V2['strand'] if i else 0.3) * (1.0 - ramp))
        out.append((V, np.array([u0, 0.5 * (u0 + u1), u1]), vv[rows] + vo, STRAND_MAT))
    return _ribbon_faces(out)


def _wet_impact():
    """the wet part of the impact line, by y (as plunge_boil)"""
    zp = lip()['z_pool']; imp = impact_line(); imp = imp[np.argsort(imp[:, 1])]
    wet = np.array([_water_ok(px + 6.0, py, zp) for px, py in imp])
    return imp[np.nonzero(wet)[0].min():np.nonzero(wet)[0].max() + 1]


def spray_mesh(k, n=22, nr=3):
    """mist ribbon k: along the impact line, SPRAYS[k][0] in front of it, V 0 at the water .. 1 at its top (the picture is gone there), its
    height swelling and dying by a smooth noise and to 0 at both ends"""
    (d, h, lean, rate, uo) = SPRAYS[k]; zp = lip()['z_pool']; imp = _wet_impact(); ya, yb = imp[0, 1] - 2.0, imp[-1, 1] + 2.0
    ys = np.linspace(ya, yb, n + 1); V = np.zeros((nr + 1, n + 1, 3))
    for j, y in enumerate(ys):
        s = (y - ya) / (yb - ya); taper = min(1.0, min(s, 1.0 - s) / 0.16); taper = taper * taper * (3 - 2 * taper)
        hh = h * taper * (0.80 + 0.20 * math.sin(9.0 * s + 2.1 * k) + 0.14 * math.sin(23.0 * s + k)); x0 = float(np.interp(y, imp[:, 1], imp[:, 0])) + d * (0.35 + 0.65 * taper)
        for i in range(nr + 1):
            t = 1.0 - i / nr                                     # row 0 = the top, as the ribbons (their front faces face downstream)
            V[i, j] = (x0 + lean * t * t * taper, y, zp - 3.0 + (hh + 3.5) * t)
    return _ribbon_faces([(V, uo + (ys - ya) / SPRAY_ULEN, np.linspace(1.0, 0.0, nr + 1), spray_mat(k))])


# the lip's rock: its front was a sawn slab over two boxes hanging in the air. Rough rock (one solid with the slab): the slab's front face
# broken in and out, and an abutment under each end of the slab, down into the pool: the fall's two edges run down wet rock. They stand in
# front of the walkway behind the fall and leave the ramps from the banks onto it (|dy| 190-225) open
ABUT_ON = V2_ON and os.environ.get('MV_FALLS_ABUT', '1') != '0'


def g3_overdraw():
    """-> (old, new) front-facing area of the translucent layers over the drop, in core sheets (what the GPU fills from in front)"""
    def area(v, f, up=False):
        p = np.asarray(v, float)[np.array(f)]; return float(np.linalg.norm(np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1]), axis=1).sum() / 2)
    A = {l: area(*mesh_faces(sheet(l))[:2]) for l in ORDER}; c = A['core']
    old = sum(A.values()) + area(*lit_faces()[:2]) + area(*lip_band()[:2])
    new = A['back'] + area(*tongues_mesh()[:2]) + area(*strands_mesh()[:2]) + (area(*lit_tongues_mesh()[:2]) if LIT_ON else 0.0) + sum(area(*spray_mesh(k)[:2]) for k in range(len(SPRAYS)))
    return round(old / c, 2), round(new / c, 2)


def tile_noise(H, W_, sy, sx, seed):
    """smooth noise that tiles both ways, mean 0, std 1 (gaussian of white noise, wrapped)"""
    from scipy import ndimage
    n = ndimage.gaussian_filter(np.random.RandomState(seed).randn(H, W_), (sy, sx), mode='wrap'); return (n - n.mean()) / (n.std() + 1e-9)


def _ss(a, b, x): t = np.clip((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t)


def tongue_textures(C):
    """the atlas (colour, translucency), 1024 x 1024, tiling down: Valve's cascade streaks (C, as textures() widened them) under our own
    fields: broad ropes, long fine streaks, holes; the edges eaten in by the same fields, so the water ends in fingers"""
    from PIL import Image
    H = 1024; col = np.zeros((H, 1024, 3)); al = np.zeros((H, 1024))
    Lz = C.mean(2); Lz = (Lz - Lz.mean()) / (Lz.std() + 1e-6)
    pics = [('tongue', k, int(round(ATLAS_TW * 1024))) for k in range(ATLAS_T)] + [('strand', k, int(round(ATLAS_SW * 1024))) for k in range(ATLAS_S)]
    for n, (kind, k, w) in enumerate(pics):
        x0 = int(round(atlas_u(kind, k)[0] * 1024)); xq = (np.arange(w) + 0.5) / w; big = kind == 'tongue'
        rope = tile_noise(H, w, 150.0, w * 0.055 if big else 6.0, 100 + n); fine = tile_noise(H, w, 60.0, 1.3, 200 + n); mid = tile_noise(H, w, 34.0, 4.0, 300 + n)
        z = Lz[:, (np.arange(w) + 97 * k) % Lz.shape[1]]
        dens = 0.60 + 0.20 * rope + 0.14 * mid + 0.16 * fine + 0.08 * z
        eL, eR = 0.05 * (1 + 0.7 * tile_noise(H, 1, 40.0, 0.01, 400 + n)[:, :1]), 0.05 * (1 + 0.7 * tile_noise(H, 1, 40.0, 0.01, 500 + n)[:, :1])
        soft = 0.20 if big else 0.38
        d = np.clip(np.minimum((xq[None, :] - eL) / soft, (1.0 - eR - xq[None, :]) / soft), 0.0, 1.0)
        a = _ss(0.02, 0.98, dens + 0.12 - 1.05 * (1.0 - d) ** 1.3) * np.clip(d * 4.0, 0, 1)
        al[:, x0:x0 + w] = np.clip(a, 0.0, 0.94) * (1.0 if big else 0.80)
        g = np.clip(0.58 + 0.13 * rope + 0.12 * mid + 0.17 * fine + 0.07 * z, 0.0, 1.0)[..., None]          # thin water: green glass; thick: white
        col[:, x0:x0 + w] = (1.0 - g) * np.array([112.0, 134.0, 126.0]) + g * np.array([244.0, 250.0, 248.0])
    al[:, 0] = al[:, -1] = 0.0
    return {'mv_fall_tongue_color': Image.fromarray(np.clip(col, 0, 255).astype(np.uint8)), 'mv_fall_tongue_trans': Image.fromarray((al * 255).astype(np.uint8))}


def spray_textures():
    """mist: puffs that tile across, dense at the water, gone at the top (V 1); a picture per ribbon"""
    from PIL import Image
    out = {}
    for k in range(len(SPRAYS)):
        H, W_ = 256, 512; v = ((np.arange(H) + 0.5) / H)[:, None]
        n = 0.5 + 0.20 * tile_noise(H, W_, 26.0, 40.0, 700 + k) + 0.12 * tile_noise(H, W_, 12.0, 14.0, 710 + k) + 0.05 * tile_noise(H, W_, 4.0, 5.0, 720 + k)
        a = _ss(0.10, 0.95, n + 0.42 - 1.05 * v) * np.clip((1.0 - v) / 0.25, 0, 1) * (np.clip(v / 0.05, 0.35, 1.0) if k == 0 else _ss(0.0, 0.42, v))      # (the front one gone at the water: no line)
        out['mv_fall_spray_%d_trans' % k] = Image.fromarray((np.clip(a * (0.62, 0.50)[k % 2], 0, 1) * 255).astype(np.uint8))
        c = np.clip(214.0 + 26.0 * (n - 0.5) * 2, 0, 255); out['mv_fall_spray_%d_color' % k] = Image.fromarray(np.stack([c * 0.97, c, c * 0.985], 2).astype(np.uint8))
    return out


def plunge_foam_textures(Ft):
    """the ring (additive: the mask is in the colour): the dev foam tile Ft (its fine lines) thickened by clouds of froth and
    closing to white toward the fall"""
    from PIL import Image
    def col(m): c = 206.0 + 49.0 * m; return Image.fromarray(np.clip(np.stack([c * 0.95, c, c * 0.98], 2) * m[:, :, None], 0, 255).astype(np.uint8))
    fine = np.clip((Ft - 0.05) * 2.2, 0, 1); v = ((np.arange(256) + 0.5) / 256.0)[:, None]
    # (96 u across the picture, ~117 u down it: the clouds are drawn round on the water, 2.4 x fewer texels a unit down than across)
    cl = 0.6 * tile_noise(256, 512, 11.0, 27.0, 881) + 0.4 * tile_noise(256, 512, 4.5, 11.0, 882)
    D = _ss(0.0, 1.0, 1.18 - 1.45 * v ** 0.85 + 0.26 * cl) * np.clip(v / 0.04, 0, 1) * np.clip((1.0 - v) / 0.35, 0, 1)
    froth = np.clip(0.46 + 0.20 * tile_noise(256, 512, 0.7, 1.4, 883) + 0.20 * tile_noise(256, 512, 1.6, 3.6, 884) + 0.16 * tile_noise(256, 512, 3.5, 8.0, 885), 0, 1)
    out = {'mv_fall_foam_add': col(np.clip(0.95 * D ** 1.6 * _ss(0.0, 1.10, froth + 0.35 * D ** 3) + (0.25 + 0.75 * D) * fine[:256] * np.clip(1.4 * D + 0.12, 0, 1) * np.clip((1.0 - v) / 0.35, 0, 1), 0, 1))}
    return out


def _broken_front(ME, slab):
    """the slab's front face and its lower edge broken in and out (0-9 u back, 0-7 u up): no vertex further out or lower than the box's"""
    x1 = lip()['x_slab']; s = ME.subdivide(slab, 14); z0 = min(p[2] for p in s[0]); z1 = max(p[2] for p in s[0]); out = []
    for p in s[0]:
        if p[0] > x1 - 0.01 and p[2] < z1 - 0.01:
            y = p[1]; n = 0.5 + 0.5 * (0.6 * math.sin(y * 0.071 + 1.3) + 0.4 * math.sin(y * 0.193 + p[2] * 0.3)); t = (z1 - p[2]) / (z1 - z0)
            out.append((p[0] - 9.0 * n * t, y, p[2] + (7.0 * (0.5 + 0.5 * math.sin(y * 0.117 + 0.6)) if t > 0.99 else 0.0)))
        else: out.append(p)
    return (out,) + tuple(s[1:])


ABUT_MAT = 'materials/de_ancient/hr_ancient_blend_groundrock04-groundmoss02-wet-b.vmat'      # the flank boulders' (mv_places.BOULDER_MAT)


def abutments(P, ME, mat_=ABUT_MAT):
    """-> [shape x 5]: per side a rock pillar under the slab behind the fall's edge stream and a lower wet boulder leaning on its front, both rooted in the pool bed; and
    the rock behind the fall (REAR): under the slab the walkway looked straight into the upper river's empty bed (water has no face from
    inside) and out to the sky, and a swimmer could follow it. Its front is 26 u behind the walkway's edge: no room for a player to drop"""
    lp = lip(); xs = lp['x_slab']; zt = lp['z_top']; out = []
    for sg, sd in ((-1, 61), (1, 67)):
        def blk(x0, x1, d0, d1, z1, amp, size, seed):
            y0, y1 = sorted((lp['y'] + sg * d0, lp['y'] + sg * d1)); g = np.meshgrid(np.linspace(x0, x1, 5), np.linspace(y0, y1, 5)); z0 = float(L.height(g[0].ravel(), g[1].ravel()).min()) - 16.0
            return ME.noise(ME.subdivide(P.box((x0, y0, z0), (x1, y1, z1), mat=mat_), 5), amp, size, seed)
        # (check_play's walk graph, 23 Dec: at |dy| 192-222, under the curbs, they closed the only ramp from the banks onto the walkway;
        # inside 190 they stand in the pool behind the fall's edge streams and the ramp stays as it was)
        out.append(blk(xs - 13.0, xs - 1.0, 164.0, 187.0, zt - 14.0, 2.5, 26.0, sd))
        out.append(blk(xs - 11.0, xs + 12.0, 160.0, 188.0, lp['z_pool'] + 32.0, 4.0, 24.0, sd + 1))
    import mv_falls_rock
    if mv_falls_rock.ON: out = []                                  # (24 Dec) the pillars are part of the bedrock's own mesh
    y0, y1 = lp['y'] - 216.0, lp['y'] + 216.0; x0, x1 = lp['x'] - 36.0, lp['x'] - 4.0
    b = ME.subdivide(P.box((x0, y0, lp['z_pool'] - 130.0), (x1, y1, lp['z_top'] - 16.0), mat=mat_), 9)
    b = ([(p[0] + (3.0 * math.sin(p[1] * 0.043 + p[2] * 0.03) + 3.0 * math.sin(p[1] * 0.117 - p[2] * 0.071 + 1.0) - 1.0 if p[0] > x1 - 0.01 else 0.0), p[1], p[2]) for p in b[0]],) + tuple(b[1:])
    out.append(b)
    return out


def v2_check():
    """-> (problems, numbers): the tongues, strands, spray and abutments against the walkway, the back sheet, the veil's old front and each other"""
    prob = []; lp = lip(); sx0, sx1 = lp['shelf_x']; sz = lp['shelf_z']; Vb = sheet('back'); bx = Vb['V']; front = sheet('veil')['V']
    def back_x(y, z):
        j = int(np.argmin(np.abs(bx[0, :, 1] - y))); return float(np.interp(-z, -bx[2:, j, 2], bx[2:, j, 0]))
    fx_max = float(front[:, :, 0].max()); gap = 1e9
    for k in range(len(TONGUES)):
        V = tongue_grid(k)['V']; P_ = V[4:].reshape(-1, 3)
        if (np.diff(V[3:, :, 2], axis=0) >= 0).any(): prob.append('tongue %d: does not fall' % k)
        if (np.diff(V[-1, :, 1]) <= 0).any() or (np.diff(V[0, :, 1]) <= 0).any(): prob.append('tongue %d: columns cross' % k)
        for (x, y, z) in P_:
            gap = min(gap, x - back_x(y, z))
        if V[-1, :, 2].max() > lp['z_pool'] - 3.0: prob.append('tongue %d: ends over the pool' % k)
        if V[0, :, 2].max() > lp['z_top'] - 0.2: prob.append('tongue %d: starts over the lip water' % k)
    if gap < 1.0: prob.append('tongues: %.1f u from the back sheet' % gap)
    allv = [tongues_mesh()[0], strands_mesh()[0], tongues_mesh(back=True)[0]] + [spray_mesh(k)[0] for k in range(len(SPRAYS))]
    for nm, v in zip(('tongues', 'strands', 'twins', 'spray', 'spray'), allv):
        ins = (v[:, 0] < sx1 + 16.0) & (v[:, 0] > sx0) & (v[:, 2] < sz + 72.0) & (v[:, 2] > sz)
        if ins.any(): prob.append('%s: %d vertices in the walkway' % (nm, int(ins.sum())))
    if allv[1][:, 0].max() > fx_max + 0.5: prob.append('strands: %.1f u in front of the old veil (the sheet mist falls there)' % (allv[1][:, 0].max() - fx_max))
    for (v, f, m, u), nm in ((tongues_mesh(), 'tongues'), (strands_mesh(), 'strands')):
        n = face_normals(v, f); low = np.array([v[ff][:, 2].mean() < lp['z_slab'] - 4 for ff in f])
        if (n[low, 0] <= 0.1).any(): prob.append('%s: %d faces do not face downstream' % (nm, int((n[low, 0] <= 0.1).sum())))
        if not all(q[1][1] > q[0][1] for q in u): prob.append('%s: V does not grow down the fall' % nm)
    sp = np.concatenate([spray_mesh(k)[0] for k in range(len(SPRAYS))])
    if sum(1 for p in sp if not _water_ok(p[0], p[1], lp['z_pool'])) > 0.05 * len(sp): prob.append('spray: over dry ground')
    if ABUT_ON:                      # the ramps from the banks onto the walkway run between |dy| 190 and 225, just in front of its ends
        c_ = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'create'))
        if c_ not in sys.path: sys.path.append(c_)
        import primitives as P_, meshedit as ME_
        far = max([float(np.abs(np.asarray(s_[0])[:, 1] - lp['y']).max()) for s_ in abutments(P_, ME_)[:-1]] + [0.0])
        if far > 193.0: prob.append('abutments reach |dy| %.0f: they close the ramp onto the walkway' % far)
    o_, n_ = g3_overdraw()
    if n_ > o_ + 0.05: prob.append('overdraw %.2f core sheets, was %.2f' % (n_, o_))
    return prob, dict(tongues=len(TONGUES), strands=len(STRANDS), back_gap=round(gap, 1), overdraw_old_new=(o_, n_), front_of_veil=round(float(allv[1][:, 0].max() - fx_max), 1),
                      quads=len(tongues_mesh()[1]) * 2 + len(strands_mesh()[1]) + sum(len(spray_mesh(k)[1]) for k in range(len(SPRAYS))))


# ---------------------------------------------------------------- props and entities
# round 5 (PT9_world; round 4 leftover, check_world 3: three interpenetrating solid-6 pairs, x -5390 .. -5490): the last lip rock (dy 157)
# overlapped the +y corner stone (yc + open_hw + 8) and each foot's rock_02 (x + 42) its rock_05 (x + 4). Placer audit on lip_rocks()
# alone (scratchpad r5b/pt9_world rocks_try.py): clear from dy 145 and x + 54; with 1-2 u of margin, 144 and 56. Same rng draws (the
# yaws and jitter unchanged). MV_LIP_ROCK_SPACE=0: 157 and 42 as before
_SPACE = os.environ.get('MV_LIP_ROCK_SPACE', '1') != '0'
LIP_DY5 = 144.0 if _SPACE else 157.0
FOOT_DX2 = 56.0 if _SPACE else 42.0


def lip_rocks(rapid=True):
    """[(model, x, y, z, yaw, scale, why)]: wet river rocks half-sunk along the lip edge and at the foot's two sides"""
    lp = lip(); rng = np.random.RandomState(5205)
    xe, yc, zt, zp = lp['x_edge'], lp['y'], lp['z_top'], lp['z_pool']
    out = []
    # along the lip edge: small rocks breaking the water as it goes over (tops 3.5-6.5 u over the lip water, straddling the slab corner)
    for dy, k, sc in ((-138.0, 1, 0.85), (-64.0, 4, 0.45), (22.0, 1, 0.7), (101.0, 4, 0.47), (LIP_DY5, 1, 0.9)):   # the tall #4s smaller (W5-R5: sunk lower they hung into the shelf's headroom)
        # (W5-R5: 5-11 u read as dark lumps sat on the edge in the renders; 3.5-6.5 u keeps them breaking the water, more of them under it)
        h = ROCK_HALF[k][2] * sc; top = rng.uniform(3.5, 6.5)
        out.append((RR % k, xe + rng.uniform(-3.0, 3.0), yc + dy + rng.uniform(-6, 6), zt + top - h, rng.uniform(0, 360), sc, 'lip'))
    # the lip's corners: bigger stones where the curbs end over the drop
    # (flat stones: anything hanging lower than shelf_z + 76 at the lip would be over the shelf's ends, in a standing player's head)
    for sg, sc in ((-1, 1.4), (1, 1.25)):
        k = 1; h = ROCK_HALF[k][2] * sc
        out.append((RR % k, xe + 2.0, yc + sg * (lp['open_hw'] + 8.0), zt + 10.0 - h, rng.uniform(0, 360), sc, 'corner'))
    # the foot: one large stone each side, in the pool where the sheet's edge strip meets the water, and a smaller one beside it
    imp = impact_line(); ya, yb = imp[:, 1].min(), imp[:, 1].max()
    xa = float(imp[np.argmin(imp[:, 1]), 0]); xb = float(imp[np.argmax(imp[:, 1]), 0])
    for sg, yy, xx in ((-1, ya, xa), (1, yb, xb)):
        k = 5; sc = 1.3; h = ROCK_HALF[k][2] * sc
        out.append((RR % k, xx + 4.0, yy - sg * 6.0, zp + 20.0 - h, rng.uniform(0, 360), sc, 'foot'))
        k = 2; sc = 1.0; h = ROCK_HALF[k][2] * sc
        out.append((RR % k, xx + FOOT_DX2, yy + sg * 22.0, zp + 9.0 - h, rng.uniform(0, 360), sc, 'foot'))
    if LIP6_ON:
        # round 6 V18: four boulders sunk into the two curbs' outer halves (their tops 4-8 u over the curb's top at zt + 12), one at the
        # brink end and one upstream on each: a broken, stepped skyline either side of the fall. NON-solid (the plan's rule: no new
        # solids); the solid curb under them is unchanged, so they add nothing to walk into but their top few units. Their own RNG:
        # the rocks above keep their round-5 places.
        rb = np.random.RandomState(6191)
        for sg in (-1, 1):
            # flat #1 stones (their bottoms stay over the curb's bottom and the shelf's headroom), centred on the curb's outer edge so they
            # stay off the curtain (its veil reaches 206); the upstream one 40 u clear of the side trickle (mv_falls_fx, x FALL_X - 2)
            for (dx, k, sc) in ((-22.0, 1, 1.35), (-72.0, 1, 1.5)):
                h = ROCK_HALF[k][2] * sc; top = zt + 12.0 + rb.uniform(4.0, 8.0)
                out.append((RR % k, xe + dx + rb.uniform(-4, 4), yc + sg * (CURB_Y + CURB_HW + 2.0 + rb.uniform(-1.5, 1.5)), top - h, rb.uniform(0, 360), sc, 'boulder'))
    import mv_falls_rock             # fix round 24 Dec ("randomly placed rocks should be placed more throughtfully"): the lip, its teeth, its corners and
    if mv_falls_rock.ON: out = [r for r in out if r[6] == 'foot']      # the curbs' crowns are the bedrock's own shape; no loose stones laid along them
    if rapid:                        # fix round 23 Dec: the rocks of the rapid above the lip (tools/mv_rapids.py)
        import mv_rapids; out += mv_rapids.rapid_rocks()
    return out


def pool_rocks():
    """(overhaul 6 final fix) [(model, x, y, z, yaw, scale)]: the two rounded river rocks in the plunge pool, 260 / 330 u downstream of
    FALL_X (mv_places.waterfall places them; they replaced the tipped stair rocks that read as flat slabs across the fall's foot)"""
    x = L.FALL_X; y = float(L.river_y(x)); out = []
    for (dx, dy, seed) in ((260.0, -60.0, 5), (330.0, 120.0, 6)):
        rr = np.random.RandomState(7300 + seed); rr.uniform(0, 360); yaw = float(rr.uniform(0, 360))
        out.append((RR % 3, x + dx, y + dy, L.WATER_Z + 26.0 + 4.0 * (seed % 3) - ROCK_HALF[3][2] * 2.3, yaw, 2.3))
    return out


def foot_points():
    """-> (particle points [(x, y, z, effect)], sound point (x, y, z)); overhaul 7 falls pass: the points of tools/mv_falls_fx.py
    (MV_FALLS_FX=0: the overhaul 6 set below)"""
    lp = lip(); imp = impact_line(); zp = lp['z_pool']
    import mv_falls_fx as FFX
    if FFX.ON:
        xm = float(imp[:, 0].mean())
        return [(e[0], e[1], e[2], e[4]) for e in FFX.emitters()], (xm + 30.0, lp['y'], zp + 40.0)
    ys = np.linspace(imp[:, 1].min() + 30.0, imp[:, 1].max() - 30.0, 5)
    fx = [(float(np.interp(y, np.sort(imp[:, 1]), imp[np.argsort(imp[:, 1]), 0])) + 8.0, float(y), zp + 2.0, PARTICLE_FOOT) for y in ys]
    xm = float(imp[:, 0].mean())
    fx += [(xm + 55.0, lp['y'] + dy, zp + 46.0, PARTICLE_MIST) for dy in (-105.0, 105.0)]
    return fx, (xm + 30.0, lp['y'], zp + 40.0)


def build(W):
    """called from mv_places.waterfall(): the sheets, the foam ring, the stock particles, the sound point and the lip rocks"""
    import vmesh
    from vmaplib import ent
    n = 0
    def sheet_node(q, **k): vmesh.mesh_node(vmesh.polymesh_open(q[0], q[1], q[2], uvs=q[3], **k), W.group, bake=False, shadows=False, visexclude=True); return len(q[1])
    for layer in (('back',) if V2_ON else ORDER):
        sh = sheet(layer)
        import mv_rapids             # (24 Dec) the dark back sheet from under the roll on: its first rows lay over the lip and, drawn last, cut the white water with a dark band
        if V2_ON and mv_rapids.ON: sh = dict(sh, V=sh['V'][3:], UV=sh['UV'][3:])
        for back in (False, True):
            v, f, m, uv = mesh_faces(sh, back)
            vmesh.mesh_node(vmesh.polymesh_open(v, f, m, uvs=uv), W.group, bake=False, shadows=False, visexclude=True)
            n += len(f)
    v, f, m, uv = foam_ring()
    vmesh.mesh_node(vmesh.polymesh_open(v, f, m, uvs=uv), W.group, bake=False, shadows=False, visexclude=True)
    if V2_ON:                        # gen 11: tongues (seen from the walkway too: a reversed twin), strands and spray in place of core / veil / lip band
        n += sheet_node(tongues_mesh()) + sheet_node(tongues_mesh(back=True)) + sheet_node(strands_mesh())
        for k in range(len(SPRAYS)): n += sheet_node(spray_mesh(k))
    else:
        sheet_node(lip_band())
    if BOIL_ON:                      # overhaul 7 falls pass: the boil on the impact line and the outward-drifting foam ring
        for (bv, bf, bm, buv) in (plunge_boil(), foam_ring(drift=True)):
            vmesh.mesh_node(vmesh.polymesh_open(bv, bf, bm, uvs=buv), W.group, bake=False, shadows=False, visexclude=True)
    nl = nc = 0
    if LIT_ON:                       # round 2: the lit layer (smooth normals: it must shade as one curved sheet, not per quad)
        lv, lf, lm, luv = lit_tongues_mesh() if V2_ON else lit_faces(); nl = len(lf)
        vmesh.mesh_node(vmesh.polymesh_open(lv, lf, lm, uvs=luv, smooth=80.0), W.group, bake=False, shadows=False, visexclude=True, physics='none')
    if CAUS_ON:                      # round 2: the animated caustics patches
        cv, cf, cm, cuv = caustics_mesh(); nc = len(cf)
        if nc: vmesh.mesh_node(vmesh.polymesh_open(cv, cf, cm, uvs=cuv), W.group, bake=False, shadows=False, visexclude=True, physics='none')
    import mv_rapids; mv_rapids.build(W)          # fix round 23 Dec: the white water before the edge
    fx, snd = foot_points()
    import mv_falls_fx as FFX
    if FFX.ON: FFX.place(W.group, ent)          # with angles (W.particle has none)
    else:
        for (x, y, z, eff) in fx: W.particle(x, y, z, eff)
    ent('point_soundevent', snd, group=W.group, targetname='mv_waterfall_snd', soundName=SOUND_EVENT, startOnSpawn='1', toLocalPlayer='0',
        stopOnNew='0', saveAndRestore='0')
    nr = 0
    if ABUT_ON:                      # gen 11: wet rock under the curbs' ends (after everything that reads the lip)
        import primitives as P_, meshedit as ME_
        for sh_ in abutments(P_, ME_):
            W.shape(sh_, paint=lambda p: max(0.0, min(0.5, (p[2] - L.UPPER_WATER_Z + 20.0) / 40.0)), smoothing=50.0)
    for (model, x, y, z, yaw, sc, why) in lip_rocks():
        if W.prop(None, x, y, z, yaw, stock=model, scale=sc, solid='0' if why == 'boulder' or (why == 'rapid' and x < L.FALL_X - 34.0) else '6', reg=False, tag='water', ring_ok=True) is not None: nr += 1
    print('waterfall (W5): sheets, tongues, strands, spray = %d quads, foam ring %d quads, lit layer %d quads, caustics %d quads, %d particles, sound %s, %d lip rocks' % (
        n, len(f), nl, nc, len(fx), SOUND_EVENT, nr))
    return dict(quads=n, foam=len(f), lit=nl, caustics=nc, particles=len(fx), rocks=nr)


def lip_band():
    """(overhaul 7 V1, AAA pass) the aerated whitewater where the water curls over the brink: the core sheet's rows down to LIP_F of
    the fall, LIP_DX in front of it, V 0..1 over the band (the texture fades it in at the top and out toward the bottom), U as the
    core's. Static (real brink foam holds its place while the water runs through it); additive, so it only brightens.
    -> (verts, faces, mats, uvs), front faces only (the walkway behind sees the core's white back face)"""
    sh = sheet('core'); V = sh['V'].copy(); UV = sh['UV']; prof = sh['prof']; T = sh['T']
    rows = [i for i in range(len(prof)) if prof[i, 2] <= LIP_F * T]
    rows = rows + [rows[-1] + 1] if rows[-1] + 1 < len(prof) else rows
    R = len(rows); C = V.shape[1]
    verts = []
    for a, i in enumerate(rows):
        for j in range(C):
            p = V[i, j].copy()
            if SEP_ON:                     # round 4: over the core in the roll's stack (z), LIP_DX in front of it once it falls (x)
                ramp = min(1.0, max(0.0, prof[i, 2]) / T / 0.22)
                p[2] += roll_dz('lip', i) * (1.0 - ramp); p[0] += LIP_DX * ramp
            elif a > 0: p[0] += LIP_DX * min(1.0, a / 2.0)
            else: p[2] += 0.8                      # over the lip water at the start row (check_world 15: 0.5 u is a z-fight)
            verts.append(tuple(p))
    faces, mats, uvs = [], [], []
    for a in range(R - 1):
        for j in range(C - 1):
            q = [a * C + j, (a + 1) * C + j, (a + 1) * C + j + 1, a * C + j + 1]
            faces.append(q); mats.append(LIP_MAT)
            uvs.append([(UV[rows[a], j, 0], a / (R - 1)), (UV[rows[a + 1], j, 0], (a + 1) / (R - 1)), (UV[rows[a + 1], j + 1, 0], (a + 1) / (R - 1)),
                        (UV[rows[a], j + 1, 0], a / (R - 1))])
    # the same winding as mesh_faces(front): facing downstream
    return np.array(verts, float), faces, mats, uvs


# ---------------------------------------------------------------- round 6 V5: the river's foam (shore, streaks, collars, wakes)
# A-V2 / B-V10 / B-V11 (PLAN_R6 V5 a-c): the falls had the only foam on the river. river_fx() (called from mv_terrain.build_water)
# adds, all additive (F_BLEND_MODE 4, the falls' foam form), non-solid, vis-excluded, physics none, no shadows:
#   shore    a 12-24 u ribbon along every shoreline of the two river reaches (on the water, its outer 4 u buried in the bank),
#            densest at the bank, scrolling slowly downstream (V along the shore, U 0 at the bank .. 1 at its water edge)
#   streak   broken flow lines down the channel (4 in the lower reach, 2 in the upper), 10-22 u wide, tapered ends, scrolling fast
#   collar   static foam rings round the bridge pier, the two pool rocks and (rock_collars, hooked from mv_detail_ground) the river
#            rock groups; the ford riffles (standing waves where the bed shoals) and strips along the moat weirs' wet faces
#   wake     a tapered tail 60-160 u downstream of each collared obstacle in flowing water, scrolling downstream
# Heights over the water: shore 1.2 (the falls ring's), streak 1.8, collar 2.6, wake 3.2 (0.6 u apart: check_world 15 calls 0.5 u
# a z-fight; the collars clear the falls' drift ring at 2.0, the wakes the boil's 3.0 only outside the boil). No vertex of a kept face
# lies over ground at or above its water (layout's ground on the terrain mesh, both splits). Not compiled or seen in game.
RIVER_FOAM_ON = os.environ.get('MV_RIVER_FOAM', '1') != '0'
SHORE_ON = os.environ.get('MV_RIVER_SHORE', '1') != '0'
STREAK_ON = os.environ.get('MV_RIVER_STREAKS', '1') != '0'
COLLAR_ON = os.environ.get('MV_RIVER_COLLARS', '1') != '0'
SHORE_MAT = MATDIR + '/mv_fall_shore.vmat'
STREAK_MAT = MATDIR + '/mv_fall_streak.vmat'
WAKE_MAT = MATDIR + '/mv_fall_wake.vmat'
COLLAR_MAT = MATDIR + '/mv_fall_collar.vmat'
RIVER_DZ = dict(shore=1.2, streak=1.8, collar=2.6, wake=3.2)
RIVER_RATE = dict(shore=0.12, streak=0.35, wake=0.25, collar=0.0)      # V / s, V = u / 96 along the flow: 11.5, 34, 24 u/s downstream
RIVER_TINT = dict(shore=0.26, streak=0.15, wake=0.30, collar=0.32)      # additive: about the plan's 0.25 opacity
SHORE_W = (12.0, 24.0)      # the ribbon's width over the water
SHORE_IN = 4.0              # ... and how far its outer edge runs into the bank (buried: the shoreline never shows a gap)
SHORE_STEP = 24.0           # stations along the centre line
SHORE_BREAK = 48.0          # a jump in the shore distance between stations larger than this ends a ribbon (an inlet, a gully mouth)
WAKE_LEN = (60.0, 160.0)
COLLAR_W = (14.0, 26.0)
# the water's own material (written by materials() beside the falls'): mv_terrain uses them when they exist
RIVER_SRC = 'materials/rush_001/rush_water_river_01a.vmat'
RIVER_FLOW_MAT = MATDIR + '/mv_river_flow.vmat'
RIVER_STILL_MAT = MATDIR + '/mv_river_still.vmat'
RIVER_FOG = 4.0             # g_flWaterFogStrength (stock 3.122): the bed's triangles stop showing through the channel
RIVER_FOG_K = 0.80          # fog and decay colours x this (darker)
# g_flWaterInitialDirection (rad; stock 1.725). Read from Valve's compiled csgo_water_fancy (23 Dec 2026): the ripples' picture is sampled at
# position / scale + (sin d, cos d) x time, so it moves toward (-sin d, -cos d): d = -90 deg runs +x, downstream. (Round 6's guess, 0, ran
# them across the river, toward -y, in every build up to gen 11)
RIVER_DIR = float(os.environ.get('MV_RIVER_DIR', '-1.570796'))
STILL_PARAMS = dict(g_flWavesSpeed=0.25, g_flLowFreqWeight=0.06, g_flMedFreqWeight=0.10, g_flWavesNormalStrength=1.0,
                    g_flWaterEffectsRippleStrength=0.6)


def _wet_hilo(x, y):
    """-> (hi, lo) terrain mesh height for many points (both splits; mv_terrain._mesh_split_v)"""
    import mv_terrain as TER_
    a, b = TER_._mesh_split_v(np.asarray(x, float).ravel(), np.asarray(y, float).ravel())
    return np.maximum(a, b), np.minimum(a, b)


def _reaches():
    """-> [(name, centre line pts (n, 2), water z)]: the two river reaches the foam follows (x ranges clear of the falls' foam rings and
    the lip water, and of the still marsh)"""
    lp = lip(); out = []
    xs = np.arange(L.FALL_X + 340.0, L.MARSH_X0 - 40.0, SHORE_STEP)
    out.append(('lower', np.stack([xs, L.river_y(xs)], 1), float(L.WATER_Z)))
    import mv_rapids                 # (24 Dec) the rapid's own sheets carry the foam of the whole upper reach: these laid a second scrolling picture over it
    xs = np.arange(L.FALL_X - 1500.0, L.FALL_X - 60.0, SHORE_STEP)
    if not mv_rapids.ON: out.append(('upper', np.stack([xs, L.river_y(xs)], 1), float(lp['z_top'])))
    return out


def _normals(P):
    d = np.gradient(P, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True)
    return d, np.stack([-d[:, 1], d[:, 0]], 1)


def shore_lines(P, z, dmax=640.0, step=4.0):
    """-> {side: d (n,) distance from the centre line to the shore (nan: none)}: the first point out from the centre where the terrain
    mesh (its higher split) reaches the water, interpolated between 4-u samples"""
    T, N = _normals(P); ds = np.arange(0.0, dmax + 1e-6, step); out = {}
    for sg in (-1.0, 1.0):
        X = P[:, 0, None] + N[:, 0, None] * sg * ds[None, :]; Y = P[:, 1, None] + N[:, 1, None] * sg * ds[None, :]
        hi, lo = _wet_hilo(X, Y); hi = hi.reshape(X.shape)
        land = hi >= z
        d = np.full(len(P), np.nan)
        for i in range(len(P)):
            k = np.nonzero(land[i])[0]
            if not len(k) or k[0] == 0: continue
            k0 = k[0]; h0, h1 = hi[i, k0 - 1], hi[i, k0]
            d[i] = ds[k0 - 1] + step * float(np.clip((z - h0) / max(h1 - h0, 1e-6), 0.0, 1.0))
        out[sg] = d
    return out


def _smooth_noise(s, seed, per=(3.0, 7.0, 13.0), L_=1.0):
    rng = np.random.RandomState(seed); v = np.zeros_like(s)
    for k, p in enumerate(per):
        v += (0.55 ** k) * np.sin(2 * math.pi * s / (L_ * p) + rng.uniform(0, 6.28))
    return v / sum(0.55 ** k for k in range(len(per)))


def _strip(left, right, U, Vv, z, mat):
    """two polylines (n, 2) -> (verts, faces, mats, uvs): a quad strip between them at height z, U per side (left, right), V per row,
    faces turned up"""
    n = len(left); verts = [(float(p[0]), float(p[1]), z) for p in left] + [(float(p[0]), float(p[1]), z) for p in right]
    faces, uvs = [], []
    for i in range(n - 1):
        f = [i, i + 1, n + i + 1, n + i]
        uv = [(U[0], Vv[i]), (U[0], Vv[i + 1]), (U[1], Vv[i + 1]), (U[1], Vv[i])]
        faces.append(f); uvs.append(uv)
    v = np.array(verts, float)
    for k, f in enumerate(faces):
        p = v[f]; a2 = sum(p[j, 0] * p[(j + 1) % 4, 1] - p[(j + 1) % 4, 0] * p[j, 1] for j in range(4))
        if a2 < 0: faces[k] = f[::-1]; uvs[k] = uvs[k][::-1]
    return v, faces, [mat] * len(faces), uvs


def _merge(parts):
    """[(verts, faces, mats, uvs)] -> one; a part's vertices no face uses are dropped (gen 9: _keep_wet / _clear_falls drop faces and
    left their vertices, which check_mesh reads as 'vertexedge' + 'pinch vertex': 4 bad river-foam meshes)"""
    V, F, M, UV = [], [], [], []; o = 0
    for (v, f, m, uv) in parts:
        if not len(f): continue
        v = np.asarray(v, float); used = sorted({i for q in f for i in q}); remap = {i: j for j, i in enumerate(used)}
        V.append(v[used]); F += [[remap[i] + o for i in q] for q in f]; M += list(m); UV += list(uv); o += len(used)
    return (np.vstack(V) if V else np.zeros((0, 3))), F, M, UV


_FALLS_BB = []


def _falls_boxes():
    """(plan lo, plan hi, z lo, z hi) of the falls' foam ring, drift ring and boil (cached)"""
    if not _FALLS_BB:
        for (fv, ff, fm, fu) in [foam_ring(), foam_ring(drift=True)] + ([plunge_boil()] if BOIL_ON else []):
            _FALLS_BB.append((fv[:, :2].min(0), fv[:, :2].max(0), float(fv[:, 2].min()), float(fv[:, 2].max())))
    return _FALLS_BB


def _clear_falls(part):
    """drop the faces with a vertex over one of the falls' foam meshes (plan box) within 0.6 u of its height band (check_world 15)"""
    v, f, m, uv = part
    if not len(f): return part
    bad = np.zeros(len(v), bool)
    for (lo_, hi_, z0, z1) in _falls_boxes():
        bad |= (v[:, 0] > lo_[0]) & (v[:, 0] < hi_[0]) & (v[:, 1] > lo_[1]) & (v[:, 1] < hi_[1]) & (v[:, 2] > z0 - 0.6) & (v[:, 2] < z1 + 0.6)
    keep = [k for k, q in enumerate(f) if not bad[q].any()]
    return v, [f[k] for k in keep], [m[k] for k in keep], [uv[k] for k in keep]


def _keep_wet(part, z, margin=0.5):
    """drop the faces with a vertex over ground within margin of (or over) the water z; the shore ribbon's buried outer row is exempt
    (its faces pass when their inner vertices are wet)"""
    v, f, m, uv = part
    if not len(f): return part
    hi, lo = _wet_hilo(v[:, 0], v[:, 1]); wet = hi < z - margin
    keep = [k for k, q in enumerate(f) if wet[q].all()]
    return v, [f[k] for k in keep], [m[k] for k in keep], [uv[k] for k in keep]


def shore_ribbons():
    """-> [(verts, faces, mats, uvs)]: the shore foam of both reaches"""
    out = []
    for (name, P, z) in _reaches():
        T, N = _normals(P); sh = shore_lines(P, z)
        s_c = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        for sg in (-1.0, 1.0):
            d = sh[sg]; ok = ~np.isnan(d)
            # runs of stations with a shore, broken where the distance jumps
            runs = []; cur = []
            for i in range(len(P)):
                if ok[i] and (not cur or abs(d[i] - d[cur[-1]]) <= SHORE_BREAK): cur.append(i); continue
                if len(cur) >= 3: runs.append(cur)
                cur = [i] if ok[i] else []
            if len(cur) >= 3: runs.append(cur)
            for run in runs:
                run = np.array(run)
                w = SHORE_W[0] + (SHORE_W[1] - SHORE_W[0]) * (0.5 + 0.5 * _smooth_noise(s_c[run], 7100 + int(sg) + (0 if name == 'lower' else 10), L_=97.0))
                shore = P[run] + N[run] * (sg * d[run])[:, None]
                outer = shore + N[run] * (sg * SHORE_IN)
                inner = shore - N[run] * (sg * w)[:, None]
                arc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(shore, axis=0), axis=1))])
                Vv = (arc + s_c[run[0]]) / 96.0                                  # V grows downstream (+x along the centre line)
                part = _strip(outer, inner, (0.0, 1.0), Vv, z + RIVER_DZ['shore'], SHORE_MAT)
                # keep a face when its inner (water-side) vertices are wet; the outer row is buried in the bank by design
                v, f, m, uv = part; n_ = len(outer)
                hi, lo = _wet_hilo(v[:, 0], v[:, 1]); wet = hi < z - 0.5
                keep = [k for k, q in enumerate(f) if all(wet[i] for i in q if i >= n_)]
                out.append((v, [f[k] for k in keep], [m[k] for k in keep], [uv[k] for k in keep]))
    return out


def _pier_rect():
    """the bridge pier's plan rectangle (x0, y0, x1, y1): props.json bounds at yaw 90 (local x -> world y), or the round-6 numbers"""
    mins, maxs = (-46.0, -128.0), (46.0, 128.0)
    try:
        pj = json.load(open(os.path.join(OUT, 'props.json')))['bridge_pier']; mins, maxs = pj['mins'], pj['maxs']
    except Exception:
        pass
    bx, by = L.BRIDGE_X, L.BRIDGE_Y
    return (bx - maxs[1], by + mins[0], bx - mins[1], by + maxs[0])


def streaks():
    """-> [(verts, faces, mats, uvs)]: broken flow lines down the two reaches (lateral place as a share of the local wet half width)"""
    out = []; px0, py0, px1, py1 = _pier_rect()
    for (name, P, z) in _reaches():
        T, N = _normals(P); sh = shore_lines(P, z)
        s_c = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        offs = (-0.42, -0.12, 0.18, 0.46) if name == 'lower' else (-0.20, 0.25)
        for k, f0 in enumerate(offs):
            rng = np.random.RandomState(7200 + 17 * k + (0 if name == 'lower' else 500))
            s = rng.uniform(0.0, 400.0)
            while s < s_c[-1] - 200.0:
                ln = rng.uniform(500.0, 1400.0); s1 = min(s + ln, s_c[-1] - 40.0)
                ii = np.nonzero((s_c >= s) & (s_c <= s1))[0]
                if len(ii) >= 6:
                    dl, dr = sh[-1.0][ii], sh[1.0][ii]
                    if not (np.isnan(dl).any() or np.isnan(dr).any()):
                        c_ = (dr - dl) / 2.0; hw = (dr + dl) / 2.0               # the wet band's middle and half width (from the centre line)
                        wob = 0.06 * _smooth_noise(s_c[ii], 7300 + k, L_=211.0)
                        lat = c_ + (f0 + wob) * hw
                        t = (s_c[ii] - s_c[ii[0]]) / max(s_c[ii[-1]] - s_c[ii[0]], 1.0)
                        wd = rng.uniform(10.0, 22.0) * np.sin(math.pi * np.clip(t, 0, 1)) ** 0.6 + 0.5
                        mid = P[ii] + N[ii] * lat[:, None]
                        part = _strip(mid - N[ii] * (wd / 2)[:, None], mid + N[ii] * (wd / 2)[:, None], (0.0, 1.0), s_c[ii] / 96.0,
                                      z + RIVER_DZ['streak'], STREAK_MAT)
                        v, f, m, uv = _keep_wet(part, z, margin=2.0)
                        near_pier = (v[:, 0] > px0 - 40) & (v[:, 0] < px1 + 40) & (v[:, 1] > py0 - 40) & (v[:, 1] < py1 + 40)
                        keep = [j for j, q in enumerate(f) if not near_pier[q].any()]
                        out.append((v, [f[j] for j in keep], [m[j] for j in keep], [uv[j] for j in keep]))
                s = s1 + rng.uniform(200.0, 600.0)
    return out


def _offset_ring(poly, z, w_in, w_out, seed, mat, n_rows=3, u_len=48.0):
    """a closed convex polygon (CCW, (n, 2)) -> a ring from w_in inside it to w_out (per vertex, noisy) outside: V 0 at the inner edge
    .. 1 at the outer, U = arc length / u_len (whole repeats round the loop)"""
    P = np.asarray(poly, float); n = len(P)
    e = np.roll(P, -1, 0) - P; e /= np.linalg.norm(e, axis=1, keepdims=True) + 1e-9
    ne = np.stack([e[:, 1], -e[:, 0]], 1)                                   # outward for a CCW polygon
    nv = ne + np.roll(ne, 1, 0); nv /= np.linalg.norm(nv, axis=1, keepdims=True) + 1e-9
    rng = np.random.RandomState(seed)
    wo = w_out * (1.0 + 0.25 * _smooth_noise(np.arange(n, dtype=float), seed, per=(1.0, 0.5), L_=n / 1.0))
    rows = []
    for r in range(n_rows):
        f = r / (n_rows - 1.0); d = -w_in + (wo + w_in) * f
        rows.append(P + nv * d[:, None])
    per = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1); reps = max(1, int(round(per.sum() / u_len)))
    U = np.concatenate([[0.0], np.cumsum(per)]) / per.sum() * reps
    verts = [(float(q[0]), float(q[1]), z) for row in rows for q in row]
    faces, uvs = [], []
    for r in range(n_rows - 1):
        for k in range(n):
            k2 = (k + 1) % n
            f = [r * n + k, r * n + k2, (r + 1) * n + k2, (r + 1) * n + k]
            v0, v1 = r / (n_rows - 1.0), (r + 1) / (n_rows - 1.0)
            faces.append(f); uvs.append([(U[k], v0), (U[k + 1], v0), (U[k + 1], v1), (U[k], v1)])
    V = np.array(verts, float)
    for k, f in enumerate(faces):                     # turned up (CCW from above)
        q = V[f]; a2 = sum(q[j, 0] * q[(j + 1) % 4, 1] - q[(j + 1) % 4, 0] * q[j, 1] for j in range(4))
        if a2 < 0: faces[k] = f[::-1]; uvs[k] = uvs[k][::-1]
    return V, faces, [mat] * len(faces), uvs


def _circle(cx, cy, r, n=16):
    a = np.linspace(0.0, 2 * math.pi, n, endpoint=False)
    return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1)


def _hull(pts):
    """convex hull (CCW) of (n, 2) points (monotone chain)"""
    P = sorted(set((round(float(x), 3), round(float(y), 3)) for x, y in pts))
    if len(P) < 3: return np.array(P)
    def cr(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo_, hi_ = [], []
    for p in P:
        while len(lo_) >= 2 and cr(lo_[-2], lo_[-1], p) <= 0: lo_.pop()
        lo_.append(p)
    for p in reversed(P):
        while len(hi_) >= 2 and cr(hi_[-2], hi_[-1], p) <= 0: hi_.pop()
        hi_.append(p)
    return np.array(lo_[:-1] + hi_[:-1], float)


def _wake(cx, cy, r, z, seed, flow=(1.0, 0.0)):
    """a tapered tail from an obstacle (centre, radius) downstream: U across 0..1, V along / 96 (scrolled downstream)"""
    rng = np.random.RandomState(seed); dx, dy = flow; nx, ny = -dy, dx
    ln = rng.uniform(*WAKE_LEN); s = np.linspace(0.0, ln, 9); t = s / ln
    w = (1.7 * r) * (1.0 - t) ** 1.3 + 2.0
    bend = 0.10 * ln * _smooth_noise(t * 3.0, seed, per=(2.0, 3.0), L_=1.0) * t
    cxs = cx + dx * (0.55 * r + s) + nx * bend; cys = cy + dy * (0.55 * r + s) + ny * bend
    left = np.stack([cxs + nx * w / 2, cys + ny * w / 2], 1); right = np.stack([cxs - nx * w / 2, cys - ny * w / 2], 1)
    if not V2_ON: return _strip(left, right, (0.0, 1.0), s / 96.0, z + RIVER_DZ['wake'], WAKE_MAT)
    # (gen 11 G3) one tapering quad strip with U 0..1 drew the foam in zigzags (a quad is two triangles, each with its own U gradient):
    # 4 columns x 18 rows and a taper that only closes at the tip
    s = np.linspace(0.0, ln, 19); t = s / ln; w = (1.6 * r) * (1.0 - 0.62 * t) * np.sqrt(np.clip((1.0 - t) / 0.22, 0.0, 1.0)) + 1.5
    bend = 0.10 * ln * _smooth_noise(t * 3.0, seed, per=(2.0, 3.0), L_=1.0) * t
    c_ = np.stack([cx + dx * (0.55 * r + s) + nx * bend, cy + dy * (0.55 * r + s) + ny * bend], 1); nv = np.array([nx, ny])
    q = np.linspace(0.5, -0.5, 5)
    return _merge([_strip(c_ + nv * (w * q[k])[:, None], c_ + nv * (w * q[k + 1])[:, None], (0.25 * k, 0.25 * (k + 1)), s / 96.0, z + RIVER_DZ['wake'], WAKE_MAT) for k in range(4)])


def _flow_at(x):
    """the downstream unit direction of the river at x (+x along the centre line)"""
    d = np.array([1.0, float(L.river_y(x + 8.0) - L.river_y(x - 8.0)) / 16.0]); return d / np.linalg.norm(d)


def collars():
    """-> (collar parts, wake parts): the bridge pier, the two pool rocks, the ford riffles, the moat weirs (round 6 V5 c)"""
    cs, ws = [], []
    # the bridge pier: a rounded rectangle round its plan, in the water where it stands (its south half is on the shelf)
    x0, y0, x1, y1 = _pier_rect(); z = float(L.WATER_Z)
    rect = np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    pts = np.vstack([_circle(cx_, cy_, 6.0, 6) for cx_, cy_ in rect])
    cs.append(_keep_wet(_offset_ring(_hull(pts), z + RIVER_DZ['collar'], 4.0, 20.0, 7401, COLLAR_MAT), z))
    fl = _flow_at(L.BRIDGE_X)
    ws.append(_keep_wet(_wake(L.BRIDGE_X + (x1 - x0) / 2 - 20.0, (y1 + y0) / 2 + 20.0, 46.0, z, 7402, fl), z, 2.0))
    # the plunge pool's two rocks (pool_rocks: placed by mv_places.waterfall), their waterline ring and a tail
    for k, (model, x, y, zz, yaw, sc) in enumerate(pool_rocks()):
        kk = int(model[-6]); r = max(ROCK_HALF[kk][:2]) * sc * 0.78
        cs.append(_clear_falls(_keep_wet(_offset_ring(_circle(x, y, r, 18), z + RIVER_DZ['collar'], 4.0, 18.0, 7410 + k, COLLAR_MAT), z)))
        ws.append(_clear_falls(_keep_wet(_wake(x, y, r, z, 7420 + k, _flow_at(x)), z, 2.0)))
    # ford riffles: standing waves across the channel where the bed shoals into and out of each ford (bands 36 u, V 0 at their middle)
    for (fx, fh) in getattr(L, 'FORDS', []):
        for (dx_, strength) in ((fh - 40.0, 1.0), (-fh + 60.0, 0.6)):
            xr = fx + dx_; P = np.array([[xr - 8.0, float(L.river_y(xr - 8.0))], [xr, float(L.river_y(xr))], [xr + 8.0, float(L.river_y(xr + 8.0))]])
            sh = shore_lines(P, z); dl, dr = sh[-1.0][1], sh[1.0][1]
            if np.isnan(dl) or np.isnan(dr): continue
            T_, N_ = _normals(P); c = P[1]; n_ = N_[1]; fl = T_[1]
            a = np.linspace(-dl + 6.0, dr - 6.0, 24)
            hw = 18.0 * strength * np.clip(np.minimum(a + dl, dr - a) / 40.0, 0.15, 1.0)
            wav = 6.0 * _smooth_noise(a, 7430 + int(fx), per=(1.0, 0.5), L_=(dl + dr) / 2.0)
            mid = c[None, :] + n_[None, :] * a[:, None] + fl[None, :] * wav[:, None]
            rows = [mid - fl[None, :] * hw[:, None], mid, mid + fl[None, :] * hw[:, None]]
            U = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(mid, axis=0), axis=1))]) / 48.0
            for (ra, rb, va, vb) in ((rows[0], rows[1], 1.0, 0.0), (rows[1], rows[2], 0.0, 1.0)):
                # _strip's V runs along the polyline: build it with U / V swapped (V across the band here)
                v_, f_, m_, uv_ = _strip(ra, rb, (va, vb), U, z + RIVER_DZ['collar'], COLLAR_MAT)
                uv_ = [[(q[1], q[0]) for q in quad] for quad in uv_]
                cs.append(_keep_wet((v_, f_, m_, uv_), z))
    # the moat weirs' wet faces (mv_terrain.build_moat records them): a strip 22 u out along each, V 0 at the face
    import mv_terrain as TER_
    for k, (a, b, zw, nrm) in enumerate(TER_.MOAT_STATS.get('weir_foam', [])):
        a = np.asarray(a, float); b = np.asarray(b, float); nr = np.asarray(nrm, float)
        line = np.stack([a + (b - a) * t for t in np.linspace(0.0, 1.0, 9)])
        U = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]) / 48.0
        v_, f_, m_, uv_ = _strip(line + nr * 2.0, line + nr * 22.0, (0.0, 1.0), U, zw + RIVER_DZ['collar'], COLLAR_MAT)
        uv_ = [[(q[1], q[0]) for q in quad] for quad in uv_]
        cs.append(_keep_wet((v_, f_, m_, uv_), zw))
    return cs, ws


def river_fx_parts():
    """-> {kind: (verts, faces, mats, uvs)} for river_fx and check"""
    out = {}
    if SHORE_ON: out['shore'] = _merge(shore_ribbons())
    if STREAK_ON: out['streak'] = _merge(streaks())
    if COLLAR_ON:
        cs, ws = collars(); out['collar'] = _merge(cs); out['wake'] = _merge(ws)
    return out


def _emit(group, part):
    import vmesh
    v, f, m, uv = part
    if not len(f): return 0
    vmesh.mesh_node(vmesh.polymesh_open(v, f, m, uvs=uv), group, bake=False, shadows=False, visexclude=True, physics='none')
    return len(f)


def river_fx(group):
    """(round 6 V5) called from mv_terrain.build_water: the river's foam meshes -> {kind: quads}"""
    if not RIVER_FOAM_ON: return {}
    n = {k: _emit(group, p) for k, p in river_fx_parts().items()}
    print('river foam (round 6 V5): %s quads' % ', '.join('%s %d' % kv for kv in n.items()))
    return n


def rock_collar_parts(placed):
    """placed: mv_detail_ground's PLACED rows (kind, model, x, y, z, r). Rocks that break the lower river's surface, grouped within 90 u:
    one ring round each group's waterline hull and one wake -> (collar parts, wake parts)"""
    z = float(L.WATER_Z); rocks = []
    for row in placed or []:
        kind, model, x, y, zz, r = row[:6]
        if kind != 'rocks' or 'aztec_river_rock_0' not in model or not (L.FALL_X + 300.0 < x < L.MARSH_X0): continue
        k = int(model[-6]); sc = r / max(ROCK_HALF[k][:2]); h = ROCK_HALF[k][2] * sc
        if zz + h > z + 1.0 and zz - h < z: rocks.append((x, y, r))
    groups = []
    for p in rocks:                                           # single linkage, 90 u
        hit = [g for g in groups if any(math.hypot(p[0] - q[0], p[1] - q[1]) < 90.0 for q in g)]
        for g in hit: groups.remove(g)
        groups.append(sum(hit, []) + [p])
    cs, ws = [], []
    for k, g in enumerate(groups):
        pts = np.vstack([_circle(x, y, 0.72 * r, 10) for (x, y, r) in g])
        cs.append(_clear_falls(_keep_wet(_offset_ring(_hull(pts), z + RIVER_DZ['collar'], 3.0, float(np.random.RandomState(7500 + k).uniform(*COLLAR_W)), 7500 + k, COLLAR_MAT), z)))      # (review: clear of the falls' foam too)
        cx = float(np.mean([q[0] for q in g])); cy = float(np.mean([q[1] for q in g])); rr = max(math.hypot(q[0] - cx, q[1] - cy) + 0.72 * q[2] for q in g)
        ws.append(_clear_falls(_keep_wet(_wake(cx, cy, min(rr, 70.0), z, 7600 + k, _flow_at(cx)), z, 2.0)))
    return cs, ws, len(rocks), len(groups)


def rock_collars(W):
    """(round 6 V5 c) the hook at the end of mv_detail_ground.build: foam rings and wakes at the river rocks it placed"""
    if not (RIVER_FOAM_ON and COLLAR_ON): return 0
    cs, ws, nr, ng = rock_collar_parts(getattr(W, 'detail_ground', []))
    n = _emit(W.group, _merge(cs)) + _emit(W.group, _merge(ws))
    print('river rock collars (round 6 V5): %d rocks in %d groups, %d quads' % (nr, ng, n))
    return n


RIVER_FX_MATS = [SHORE_MAT, STREAK_MAT, WAKE_MAT, COLLAR_MAT]


def river_check():
    """(round 6 V5) -> (problems, numbers): every river foam face turned up, at its height, no vertex of a kept face over ground at or
    over its water (the shore's buried outer row apart), the scrolling kinds' V growing downstream, the collars clear of the falls'
    meshes by 0.6 u where they overlap in plan"""
    prob = []; nums = {}; parts = river_fx_parts(); lp = lip()
    for kind, (v, f, m, uv) in parts.items():
        nums[kind] = len(f)
        if not len(f): prob.append('river foam: no %s faces' % kind); continue
        n_ = face_normals(v, f)
        if (n_[:, 2] < 0.99).any(): prob.append('river foam %s: %d faces not facing up' % (kind, int((n_[:, 2] < 0.99).sum())))
        used = sorted({i for q in f for i in q}); P = v[used]
        zw = np.where(P[:, 0] < L.FALL_X, lp['z_top'], L.WATER_Z)
        if kind == 'collar':          # the moat weirs carry their own levels: test against the level under each vertex's own height
            zw = P[:, 2] - RIVER_DZ['collar']
        dz = P[:, 2] - zw
        if np.abs(dz - RIVER_DZ[kind]).max() > 0.01: prob.append('river foam %s: height %.2f..%.2f over the water (%.1f)' % (kind, dz.min(), dz.max(), RIVER_DZ[kind]))
        # over dry ground: the terrain mesh (both splits, the real grid: ground_mesh_z) at or over the water there
        if kind == 'shore':
            # the water-side vertices only (U > 0 at the vertex)
            wv = sorted({q[j] for q, u_ in zip(f, uv) for j in range(len(q)) if u_[j][0] > 0.5})
        else:
            wv = used
        g = np.array([ground_mesh_z(v[i, 0], v[i, 1])[0] for i in wv])
        zz = v[wv, 2] - RIVER_DZ[kind]
        dry = int((g >= zz).sum())
        nums[kind + '_dry'] = dry
        if dry: prob.append('river foam %s: %d of %d vertices over dry ground (terrain mesh)' % (kind, dry, len(wv)))
        if kind in ('shore', 'streak', 'wake'):
            # V downstream: along each face's edge that runs most along the flow, V grows with x (the flow is +x in both reaches)
            bad = 0
            for q, u_ in zip(f, uv):
                a, b = v[q[0]], v[q[1]]
                if abs(b[0] - a[0]) > 1.0 and (u_[1][1] - u_[0][1]) * (b[0] - a[0]) < 0: bad += 1
            if bad: prob.append('river foam %s: %d faces whose V runs upstream (the scroll would run upstream)' % (kind, bad))
    # clear of the falls' foam meshes where they overlap in plan (check_world 15: 0.5 u is a z-fight)
    fz = _falls_boxes()
    for kind, (v, f, m, uv) in parts.items():
        if not len(f): continue
        used = sorted({i for q in f for i in q}); P = v[used]
        for (lo_, hi_, z0, z1) in fz:
            ins = (P[:, 0] > lo_[0]) & (P[:, 0] < hi_[0]) & (P[:, 1] > lo_[1]) & (P[:, 1] < hi_[1])
            if ins.any() and ((P[ins, 2] > z0 - 0.6) & (P[ins, 2] < z1 + 0.6)).any():
                prob.append('river foam %s: within 0.6 u of a falls foam mesh at x %.0f' % (kind, P[ins, 0].min()))
    return prob, nums


# ---------------------------------------------------------------- materials
def _decompile(vpath):
    """stock file -> files under SRC_CACHE (cached)"""
    if CLOUD: import cloud_data; return cloud_data.pictures(vpath, SRC_CACHE)
    if not S2V: raise SystemExit('mv_waterfall: Source2Viewer-CLI.exe not found under C:/source2/apps/s2v_cli_*')
    os.makedirs(SRC_CACHE, exist_ok=True)
    stem = os.path.join(SRC_CACHE, os.path.dirname(vpath).replace('/', os.sep))
    have = glob.glob(os.path.join(stem, os.path.basename(vpath).split('.')[0].split('_psd_')[0] + '*.png'))
    if have: return have
    r = subprocess.run([S2V, '-i', PAK, '--vpk_filepath', vpath, '-o', SRC_CACHE, '-d'], capture_output=True, text=True)
    have = glob.glob(os.path.join(stem, os.path.basename(vpath).split('.')[0].split('_psd_')[0] + '*.png'))
    if not have: raise SystemExit('mv_waterfall: decompile of %s gave nothing (%s)' % (vpath, (r.stderr or r.stdout)[-300:]))
    return have


def _seamless_x(a, w=None):
    """make a picture tile across (columns): blend it with itself rolled half a width, by a hat weight that is 1 in the middle and 0 at
    the edges (rows untouched, so a picture that already tiles down keeps tiling down)"""
    W_ = a.shape[1]
    x = np.arange(W_) / (W_ - 1.0)
    hat = 1.0 - np.abs(2.0 * x - 1.0)                 # 0 at the edges, 1 in the middle
    hat = np.clip(hat * 1.6, 0, 1) ** 1.2
    hat = hat.reshape((1, W_) + (1,) * (a.ndim - 2))
    b = np.roll(a, W_ // 2, axis=1)
    return a * hat + b * (1.0 - hat)


def _widen(C, seed=71):
    """(overhaul 7 V1) the 256-col stock strip -> 512 cols: the strip, then a copy rolled 0.37 of the height down, each continued
    periodically and cross-faded over 40 cols at both joins (so the result tiles across); and a 'rope' profile across (-1..1, tiles):
    a few broad columns of denser water with thinner gaps between, as a real fall has, instead of an even veil of streaks"""
    H, w = C.shape[:2]; Wn = 2 * w
    B = np.roll(C, int(0.37 * H), axis=0)
    x = np.arange(Wn)
    A_ = C[:, x % w]; B_ = B[:, x % w]                # both continued across the whole width (each tiles on its own)
    # weight of B: 0 on [0, w), 1 on [w, 2w), cosine ramps 40 cols wide centred on the joins at w and at 0 / 2w (periodic)
    h = 20.0
    def ramp(d): return 0.5 + 0.5 * np.sin(np.clip(d / h, -1, 1) * math.pi / 2)
    d1 = x + 0.5 - w                                   # signed distance to the join at w
    d0 = ((x + 0.5 + Wn / 2) % Wn) - Wn / 2            # signed distance to the join at 0 (periodic)
    wB = np.where(np.abs(d1) < h, ramp(d1), np.where(np.abs(d0) < h, 1.0 - ramp(d0), (x >= w).astype(float)))
    wB = wB.reshape(1, Wn, *(1,) * (C.ndim - 2))
    out = A_ * (1.0 - wB) + B_ * wB
    rng = np.random.RandomState(seed); r = np.zeros(Wn); xx = x / Wn
    for per, amp in ((2, 0.5), (3, 0.35), (5, 0.25), (8, 0.12)):
        r += amp * np.sin(2 * math.pi * per * xx + rng.uniform(0, 6.28))
    r = r / np.abs(r).max()
    return out, r


def _edge_noise(H, seed):
    """a ragged-edge offset per row that tiles down (integer periods over the height): -1..1"""
    r = np.arange(H) / H; rng = np.random.RandomState(seed); s = np.zeros(H)
    for per, amp in ((2, 0.45), (5, 0.3), (11, 0.17), (23, 0.08)):
        s += amp * np.sin(2 * math.pi * per * r + rng.uniform(0, 6.28))
    return s / 1.0


def textures():
    """-> {name: PIL image} for every texture the fall uses (built from the decompiled stock pictures)"""
    from PIL import Image
    src = _decompile(STOCK_TEX['cascade'])
    col = [p for p in src if p.endswith('_Color.png') and 'back_color' in p and 'fade' not in p]
    if not col: raise SystemExit('mv_waterfall: cascade colour texture not found in %s' % src)
    C = np.asarray(Image.open(col[0]).convert('RGB')).astype(float)       # 1024 rows x 256 columns, tiles down already
    C = _seamless_x(C)
    # Valve made this picture for water running over stairs: it has full-width foam lines where each step's lip is (rows ~210, 340,
    # 460, 840). Tiled 13 times across a free fall they read as stair bands (first review render, 20 Dec). Each row's mean is pulled
    # to the picture's mean (a full-width line is a row-mean bump), after a light vertical smoothing of that mean so the slow
    # top-to-bottom shading of the streaks stays. Streaks (column structure) are untouched.
    from scipy import ndimage
    C = ndimage.median_filter(C, size=(9, 1, 1), mode='wrap')            # thin step lines out (a median down keeps the streaks)
    rm = C.mean(1, keepdims=True)                                         # (rows, 1, 3)
    k = np.exp(-0.5 * (np.arange(-60, 61) / 30.0) ** 2); k /= k.sum()
    slow = np.stack([np.convolve(np.concatenate([rm[-60:, 0, c], rm[:, 0, c], rm[:60, 0, c]]), k, 'same')[60:-60] for c in range(3)], 1)[:, None, :]
    C = C - rm + 0.35 * slow + 0.65 * C.reshape(-1, 3).mean(0)[None, None, :]
    C, rope = _widen(C)                               # overhaul 7 V1: two strips side by side + rope columns
    Lm = C.mean(2); mu, sd = Lm.mean(), Lm.std()
    z = (Lm - mu) / (sd + 1e-6)                        # streak strength
    # the core is aerated water: a quarter of the way to white (the back sheet keeps the stock colour, darker by its tint)
    C = C * (0.93 + 0.10 * rope[None, :, None]) + 255.0 * 0.10 * np.clip(rope, 0, 1)[None, :, None]      # ropes: denser, whiter water
    out = {'mv_fall_color': Image.fromarray(np.clip(C, 0, 255).astype(np.uint8)),
           'mv_fall_core_color': Image.fromarray(np.clip(C * 0.74 + 255.0 * 0.26, 0, 255).astype(np.uint8))}
    veil_c = C * 0.55 + 255.0 * 0.45
    out['mv_fall_veil_color'] = Image.fromarray(np.clip(veil_c, 0, 255).astype(np.uint8))
    H, Wd = Lm.shape
    xq = (np.arange(Wd) + 0.5) / Wd
    for layer in ORDER:
        base, lo, hi = LAYERS[layer]['trans']
        a = np.clip(base + 0.16 * z * (1.0 if layer != 'veil' else 0.8) + (0.14 if layer != 'veil' else 0.08) * rope[None, :], lo, hi)
        shl = sheet(layer); e_u = shl['e_u']
        out['mv_fall_%s_trans' % layer] = Image.fromarray((a * 255).astype(np.uint8))
        for side, seed in (('l', 11), ('r', 23)):
            # the edge strip: full at the join with the middle, ragged fade toward the outer edge (l: U 0 outer, r: U 1 outer)
            nz = _edge_noise(H, seed + ORDER.index(layer))
            # overhaul 7: U is continuous across the sheet, so the strip spans e_u of the texture from frac(u_left) (l) or up to
            # frac(u_right) (r); d is the distance in from the outer edge as a share of the strip (> 1 past the join: full)
            d = (((xq - shl['u_left']) % 1.0) if side == 'l' else ((shl['u_right'] - xq) % 1.0))[None, :] / e_u
            edge = 0.45 + 0.22 * nz[:, None]                                # where the fade reaches full (ragged per row)
            ramp = np.clip(d / edge, 0, 1) ** 1.6
            # streak-shaped holes near the edge: the streaks thin out before the water ends
            # (gen 11 G3) the factor reached 0.75, not 1, at the join: the strip's alpha jumped by a quarter there, a hard vertical line
            e_ = np.clip(d / 0.9, 0, 1); ramp = ramp * np.clip((0.75 + 0.25 * e_ if V2_ON else 0.75) + 0.5 * z * (1 - e_), 0, 1)
            out['mv_fall_%s_trans_%s' % (layer, side)] = Image.fromarray((np.clip(a * ramp, 0, 1) * 255).astype(np.uint8))
    # foam: dev water foam mask (tiles), rows -> radial falloff (V 0 at the fall, 1 at the outer edge), columns tile round the ring
    # (the vtex decompiles to one RGBA picture: normal in RGB, the foam mask in alpha; through a material it comes out as _Foam.png)
    fsrc = [p for p in _decompile(STOCK_TEX['foam']) if p.endswith('_Foam.png')] or [p for p in _decompile(STOCK_TEX['foam']) if p.endswith('9e59106f.png')]
    if not fsrc: raise SystemExit('mv_waterfall: foam mask not found')
    fim = Image.open(fsrc[0]); fim = fim.split()[3] if fim.mode == 'RGBA' else fim.convert('L')
    Fm = np.asarray(fim.resize((512, 512), Image.LANCZOS)).astype(float) / 255.0
    Fm = Fm[:256]                                      # half the tile down: the radial direction is short
    m = np.clip((Fm - 0.05) * 2.4, 0, 1)
    v = (np.arange(256) + 0.5) / 256.0
    fall = np.clip(v / 0.06, 0, 1) * (1.0 - v) ** 1.5      # quick fade-in at the fall (the sheet goes in there), long fade out
    dense = np.clip(1.0 - v / 0.35, 0, 1) ** 1.4           # a near-solid white band close to the fall
    a = np.clip(fall[:, None] * (0.55 * dense[:, None] + m * (0.65 + 0.35 * dense[:, None])), 0, 1)
    out['mv_fall_foam_trans'] = Image.fromarray((a * 255).astype(np.uint8))
    fc = 215.0 + 40.0 * m
    out['mv_fall_foam_color'] = Image.fromarray(np.clip(np.stack([fc * 0.96, fc * 0.99, fc * 0.97], 2), 0, 255).astype(np.uint8))
    # W5-R4 (plan item 2: additive foam): the ring is drawn additive (F_BLEND_MODE 4), which adds the colour and has no mask, so the
    # mask is multiplied into the colour here (black = nothing added); _trans is kept for the review renders' old path only
    # overhaul 7: the brink's whitewater band: the core's streaks pushed toward white, broken by the foam mask, faded in over the first
    # 8 % and out from 35 % to the bottom of the band (V 0..1 over the band); additive, so the colour carries the mask
    Hc, Wc = C.shape[:2]
    vb = (np.arange(Hc) + 0.5) / Hc
    prof_v = np.clip(vb / 0.08, 0, 1) * np.clip(1.0 - (vb - 0.35) / 0.65, 0, 1) ** 1.4
    Fl = np.asarray(fim.resize((Wc, Hc), Image.LANCZOS)).astype(float) / 255.0
    streak = np.clip(0.55 + 0.35 * z + 0.25 * rope[None, :], 0, 1)
    lip_a = np.clip(prof_v[:, None] * streak * (0.6 + 0.5 * Fl), 0, 1)
    lc = np.clip(C * 0.35 + 255.0 * 0.65, 0, 255)
    out['mv_fall_lip_add'] = Image.fromarray(np.clip(lc * lip_a[:, :, None], 0, 255).astype(np.uint8))
    out['mv_fall_foam_add'] = Image.fromarray(np.clip(np.stack([fc * 0.96, fc * 0.99, fc * 0.97], 2) * a[:, :, None], 0, 255).astype(np.uint8))
    # overhaul 7 falls pass: the moving foam. Both tile in U and V (the whole dev foam tile, no falloff baked in: the drift ring's bands
    # carry it in their tints, the boil fades by its own height and the static ring under it). Additive: the mask is in the colour.
    Ft = np.asarray(fim.resize((512, 512), Image.LANCZOS)).astype(float) / 255.0
    md = np.clip((Ft - 0.08) * 2.2, 0, 1) ** 1.2                    # drift: broken foam streaks with clear water between
    dc = 200.0 + 55.0 * md
    out['mv_fall_drift_add'] = Image.fromarray(np.clip(np.stack([dc * 0.95, dc * 0.99, dc * 0.97], 2) * md[:, :, None], 0, 255).astype(np.uint8))
    from scipy import ndimage as _nd
    mb = np.clip(0.30 + 1.6 * np.maximum(Ft, _nd.grey_dilation(Ft, size=(5, 5), mode='wrap') * 0.8) - 0.25, 0, 1)   # boil: dense, churned
    bc = 225.0 + 30.0 * mb
    out['mv_fall_boil_add'] = Image.fromarray(np.clip(np.stack([bc * 0.97, bc, bc * 0.98], 2) * mb[:, :, None], 0, 255).astype(np.uint8))
    if V2_ON:                        # gen 11 G3: the tongues' atlas, the spray, and denser plunge foam
        out.update(tongue_textures(C)); out.update(spray_textures()); out.update(plunge_foam_textures(Ft))
        for k_ in ('mv_fall_core_color', 'mv_fall_veil_color', 'mv_fall_lip_add', 'mv_fall_foam_trans', 'mv_fall_foam_color') + tuple('mv_fall_%s_trans%s' % (l_, s_) for l_ in ('core', 'veil') for s_ in ('', '_l', '_r')):
            out.pop(k_, None)
    if LIT_ON: out.update(lit_textures())
    if RIVER_FOAM_ON: out.update(river_textures(Ft))
    return out


def river_textures(Ft):
    """(round 6 V5) the river foam's pictures from the dev foam tile Ft (512 x 512, tiles both ways). Additive: the mask is in the colour.
    shore / streak / wake: U across (columns, a falloff baked in), V along the flow (rows, tiles: scrolled); collar: U round (tiles), V out
    from the obstacle (rows, dense at 0, gone at 1)"""
    from PIL import Image
    from scipy import ndimage as _nd
    u = (np.arange(256) + 0.5) / 256.0
    def col(m, c0=205.0, c1=50.0):
        c = c0 + c1 * m; return np.stack([c * 0.95, c * 0.99, c * 0.97], 2) * m[:, :, None]
    out = {}
    # shore: dense against the bank (U 0..0.3: the outer 4 u are in the bank), thinning and breaking up toward the open water
    Fs = np.asarray(Image.fromarray((Ft * 255).astype(np.uint8)).resize((256, 1024), Image.LANCZOS)).astype(float) / 255.0     # stretched along the flow
    prof = np.clip(1.0 - (u - 0.18) / 0.82, 0, 1) ** 1.5
    m = np.clip(prof[None, :] * (0.35 + 1.5 * np.clip(Fs - 0.10, 0, 1)) - 0.08 * (1 - prof[None, :]), 0, 1)
    out['mv_fall_shore_add'] = Image.fromarray(np.clip(col(m), 0, 255).astype(np.uint8))
    # streak: a thin broken line, strongest down its middle
    Fk = np.asarray(Image.fromarray((Ft * 255).astype(np.uint8)).resize((128, 2048), Image.LANCZOS)).astype(float) / 255.0
    uk = (np.arange(128) + 0.5) / 128.0; pk = np.sin(math.pi * uk) ** 2
    m = np.clip(pk[None, :] * np.clip((Fk - 0.18) * 2.6, 0, 1) ** 1.3, 0, 1)
    out['mv_fall_streak_add'] = Image.fromarray(np.clip(col(m), 0, 255).astype(np.uint8))
    # wake: churned, broader
    Fw = np.asarray(Image.fromarray((Ft * 255).astype(np.uint8)).resize((256, 1024), Image.LANCZOS)).astype(float) / 255.0
    pw = np.sin(math.pi * u) ** 1.2
    m = np.clip(pw[None, :] * (0.25 + 1.6 * np.clip(_nd.grey_dilation(Fw, size=(5, 3), mode='wrap') - 0.12, 0, 1)), 0, 1)
    out['mv_fall_wake_add'] = Image.fromarray(np.clip(col(m), 0, 255).astype(np.uint8))
    # collar: rows = V out from the obstacle
    v = (np.arange(256) + 0.5) / 256.0
    pc = np.clip(v / 0.06, 0, 1) * (1.0 - v) ** 1.7
    Fc = Ft[:256]
    m = np.clip(pc[:, None] * (0.45 + 1.4 * np.clip(Fc - 0.08, 0, 1)), 0, 1)
    out['mv_fall_collar_add'] = Image.fromarray(np.clip(col(m), 0, 255).astype(np.uint8))
    return out


def river_vmats():
    """(round 6 V5 d, e) -> {material: text}: our flowing and still copies of the rush river water (decompiled by tools/vmatc.py)"""
    _t = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'tools'))
    if _t not in sys.path: sys.path.append(_t)
    import vmatc, importlib.util
    # vmatc's 'import vpk' must find the repo's tools/vpk.py, not the pip package of that name
    old = sys.modules.get('vpk'); spec = importlib.util.spec_from_file_location('vpk', os.path.join(_t, 'vpk.py'))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); sys.modules['vpk'] = mod
    try:
        if CLOUD: import cloud_data; base = cloud_data.water_vmat(STILL_PARAMS)
        else: base = vmatc.to_vmat(vmatc.parse(vmatc.read_vpk_file(PAK, RIVER_SRC + '_c')), RIVER_SRC + '_c')
    finally:
        if old is not None: sys.modules['vpk'] = old
        else: sys.modules.pop('vpk', None)
    def vec(txt, k, f):
        import re
        m_ = re.search(r'%s "\[([^\]]+)\]"' % k, txt); a = [float(x) for x in m_.group(1).split()]
        return vmatc.set_param(txt, k, '"[%.6f %.6f %.6f %.6f]"' % (a[0] * f, a[1] * f, a[2] * f, a[3]))
    t = vmatc.set_param(base, 'g_flWaterFogStrength', '"%.6f"' % RIVER_FOG)
    t = vec(t, 'g_vWaterFogColor', RIVER_FOG_K); t = vec(t, 'g_vWaterDecayColor', RIVER_FOG_K)
    flow = vmatc.set_param(t, 'g_flWaterInitialDirection', '"%.6f"' % RIVER_DIR)
    still = t
    for k_, v_ in STILL_PARAMS.items(): still = vmatc.set_param(still, k_, '"%.6f"' % v_)
    hdr = '// mg_monsoon (tools/mv_waterfall.py river_vmats, AI-generated, round 6 V5): %s\n'
    return {RIVER_FLOW_MAT: hdr % 'the river, Valve\'s rush_water_river_01a with fog %.1f, fog colour x %.2f, waves heading %.3f rad' % (RIVER_FOG, RIVER_FOG_K, RIVER_DIR) + flow,
            RIVER_STILL_MAT: hdr % 'still water (oxbow, marsh, moat), the river copy with slow small waves' + still}


def lit_textures():
    """(round 2) the lit layer's pictures, decoded from the stock de_anubis falling-water set (tools/vtexread.py, mip 0): colour (RGB),
    translucency (the stock colour's alpha: the streaks) and its l / r edge-strip copies (alpha faded out toward the sheet's side edges,
    ragged along the flow; the fade runs across V, which never scrolls), the normal (BC5: z rebuilt), the detail, and a 4 x 4 roughness."""
    from PIL import Image
    if CLOUD:
        import cloud_data; dec = {k: cloud_data.noise_rgba(512, 1024, n) for n, k in enumerate(LIT_SRC)}
    else:
        import vtexread as VT
        dec = {k: np.asarray(VT.decode_vtex(VT.vpk_read(p)).convert('RGBA')).astype(float) for k, p in LIT_SRC.items()}
    C = dec['color']; H, Wd = C.shape[:2]                 # 512 rows (V, across) x 1024 cols (U, along the flow)
    out = {'mv_fall_lit_color': Image.fromarray(C[..., :3].astype(np.uint8)), 'mv_fall_lit_trans': Image.fromarray(C[..., 3].astype(np.uint8))}
    sh = lit_sheet(); vq = (np.arange(H) + 0.5) / H
    a = C[..., 3] / 255.0
    for side, seed in (('l', 31), ('r', 37)):
        # (round 3) the fade runs in from the sheet's side edge: V v_left on the left (band start), v_right on the right (band end)
        if sh['nseg']: d = (np.clip(vq - sh['v_left'], 0, None) / sh['e_vl']) if side == 'l' else (np.clip(sh['v_right'] - vq, 0, None) / sh['e_vr'])
        else: d = ((vq % 1.0) / sh['e_vl']) if side == 'l' else (((sh['v_right'] - vq) % 1.0) / sh['e_vr'])
        d = d[:, None]
        edge = 0.5 + 0.2 * _edge_noise(Wd, seed)[None, :]
        ramp = np.clip(d / edge, 0, 1) ** 1.6
        out['mv_fall_lit_trans_%s' % side] = Image.fromarray((np.clip(a * ramp, 0, 1) * 255).astype(np.uint8))
    N = dec['normal']; nx = N[..., 0] / 127.5 - 1.0; ny = N[..., 1] / 127.5 - 1.0
    nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.0, 1.0))
    out['mv_fall_lit_normal'] = Image.fromarray(np.clip(np.stack([nx, ny, nz], 2) * 127.5 + 127.5, 0, 255).astype(np.uint8))
    out['mv_fall_lit_detail'] = Image.fromarray(dec['detail'][..., :3].astype(np.uint8))
    out['mv_fall_lit_rough'] = Image.fromarray(np.full((4, 4), int(round(LIT_ROUGH * 255)), np.uint8))
    return out


def lit_vmat_text(part=''):
    """(round 2) the lit layer: materials/anubis/models/unique/water_falling02.vmat's parameters (decompiled), our textures"""
    tr = 'mv_fall_lit_trans' + (('_' + part) if part else '')
    def expr(r): return 'return frac(float2(%.3f, %.3f) * time());' % r
    return ('// mg_monsoon waterfall (tools/mv_waterfall.py, AI-generated): the lit layer%s. Parameters copied from Valve\'s de_anubis falling\n'
            '// water (materials/anubis/models/unique/water_falling02.vmat, decompiled); pictures decoded from its stock survival_river_04 set\n'
            'Layer0\n{\n\tshader "csgo_vertexlitgeneric.vfx"\n'
            '\tF_TRANSLUCENT 1\n\tF_SPECULAR_DIRECT 1\n\tF_SPECULAR_INDIRECT 1\n\tF_DETAIL_TEXTURE 1\n\tg_bFogEnabled 1\n'
            '\tg_flCubeMapScalar "0.050"\n\tg_flOpacityScale "%.3f"\n\tg_flAmbientOcclusionScale "0.000"\n'
            '\tg_flDetailBlendFactor "1.000"\n\tg_flDetailBlendToFull "1.000"\n\tg_vDetailTexCoordScale "[1.000 1.000 0.000 0.000]"\n'
            '\tg_flNormalTexCoordRotation "90.000"\n\tg_vNormalTexCoordCenter "[0.500 0.500 0.000 0.000]"\n\tg_vNormalTexCoordScale "[1.000 0.500 0.000 0.000]"\n'
            '\tg_vTexCoordScale "[1.000 1.000 0.000 0.000]"\n\tg_vColorTint "[1.000 1.000 1.000 0.000]"\n'
            '\tTextureColor "%s/mv_fall_lit_color.png"\n\tTextureTranslucency "%s/%s.png"\n\tTextureNormal "%s/mv_fall_lit_normal.png"\n'
            '\tTextureRoughness "%s/mv_fall_lit_rough.png"\n\tTextureDetail "%s/mv_fall_lit_detail.png"\n'
            '\tDynamicParams\n\t{\n\t\tg_vTexCoordOffset "%s"\n\t\tg_vDetailTexCoordOffset "%s"\n\t\tg_vNormalTexCoordOffset "%s"\n\t}\n'
            '\tAttributes\n\t{\n\t\tmapbuilder.nonsolid "1"\n\t}\n}\n') % (
                {'': '', 'l': ', left edge strip', 'r': ', right edge strip'}[part], LIT_OPACITY, MATDIR, MATDIR, tr, MATDIR, MATDIR, MATDIR,
                expr(LIT_RATES['color']), expr(LIT_RATES['detail']), expr(LIT_RATES['normal']))


def caustics_vmat_text():
    """(round 2) our copy of materials/de_nuke/hr_nuke/caustics_001_decal.vmat (decompiled params; the compiled stock texture named as is)"""
    return ('// mg_monsoon waterfall (tools/mv_waterfall.py, AI-generated): animated caustics. Valve\'s %s, decompiled (tools/vmatc.py),\n'
            '// its compiled texture used as is; + mapbuilder.nonsolid\n'
            'Layer0\n{\n\tshader "csgo_static_overlay.vfx"\n\tF_BLEND_MODE 3\n\tF_TEXTURE_ANIMATION 1\n\tg_bFogEnabled 1\n'
            '\tg_nNumAnimationCells 60\n\tg_nScaleTexCoordUByModelScaleAxis 0\n\tg_nScaleTexCoordVByModelScaleAxis 0\n'
            '\tg_nTextureAddressModeU 2\n\tg_nTextureAddressModeV 2\n\tg_flAnimationFrame "0.000"\n\tg_flAnimationTimeOffset "0.000"\n'
            '\tg_flAnimationTimePerFrame "0.050"\n\tg_flModelTintAmount "1.000"\n\tg_flOpacityScale "1.000"\n\tg_flTexCoordRotation "0.000"\n'
            '\tg_vAnimationGrid "[8.000 8.000 0.000 0.000]"\n\tg_vColorTint "[1.000 1.000 1.000 0.000]"\n'
            '\tg_vTexCoordCenter "[0.500 0.500 0.000 0.000]"\n\tg_vTexCoordOffset "[0.000 0.000 0.000 0.000]"\n'
            '\tg_vTexCoordScale "[1.000 1.000 0.000 0.000]"\n\tg_vTexCoordScrollSpeed "[0.000 0.000 0.000 0.000]"\n'
            '\tg_tColor "%s"\n'
            '\tAttributes\n\t{\n\t\tmapbuilder.nonsolid "1"\n\t}\n}\n') % (CAUS_STOCK, CAUS_SRC)


def vmat_text(color, trans, tint, rate, note, blend=1, rate_u=0.0):
    """csgo_unlitgeneric, fog on, scroll down the fall (see the module docstring for the sign), no collision.
    blend 1 = translucent (colour + TextureTranslucency mask), 4 = additive (colour only, mask premultiplied; cs2-gotchas: 0 opaque,
    1 translucent, 2 alpha test, 4 additive)"""
    dyn = ''
    if rate or rate_u:
        dyn = '\tDynamicParams\n\t{\n\t\tg_vTexCoordOffset "return frac(float2(%s, %.3f) * time());"\n\t}\n' % ('%.3f' % rate_u if rate_u else '0.0', -rate or 0.0)
    return ('// mg_monsoon waterfall (tools/mv_waterfall.py, AI-generated): %s\n'
            'Layer0\n{\n\tshader "csgo_unlitgeneric.vfx"\n\tF_BLEND_MODE %d\n\tg_bFogEnabled 1\n'
            '\tTextureColor "%s/%s.png"\n%s\tg_vColorTint "[%.3f %.3f %.3f 0.000]"\n'
            '\tg_vTexCoordScale "[1.000 1.000 0.000 0.000]"\n%s'
            '\tAttributes\n\t{\n\t\tmapbuilder.nonsolid "1"\n\t}\n}\n') % (
                note, blend, MATDIR, color, ('\tTextureTranslucency "%s/%s.png"\n' % (MATDIR, trans)) if blend == 1 else '', tint[0], tint[1], tint[2], dyn)


def materials(outdir):
    """write the textures and the 10 vmats into the addon -> files written"""
    d = os.path.join(outdir, MATDIR.replace('/', os.sep)); os.makedirs(d, exist_ok=True)
    files = []
    for name, im in textures().items():
        im.save(os.path.join(d, name + '.png'), optimize=True); files.append('%s/%s.png' % (MATDIR, name))
    for layer in (('back',) if V2_ON else ORDER):
        P = LAYERS[layer]; colr = {'veil': 'mv_fall_veil_color', 'core': 'mv_fall_core_color'}.get(layer, 'mv_fall_color')
        for part in ('', 'l', 'r'):
            tr = 'mv_fall_%s_trans' % layer + (('_' + part) if part else '')
            note = '%s sheet%s; stock texture: de_aztec hr_aztec aztec_water_cascades_02 (decompiled, made to tile across)' % (
                layer, {'': '', 'l': ', left edge strip', 'r': ', right edge strip'}[part])
            p = os.path.join(outdir, mat(layer, part).replace('/', os.sep))
            open(p, 'w', newline='\n').write(vmat_text(colr, tr, P['tint'], P['rate'], note)); files.append(mat(layer, part))
    p = os.path.join(outdir, FOAM_MAT.replace('/', os.sep))
    open(p, 'w', newline='\n').write(vmat_text('mv_fall_foam_add', None, FOAM_TINT, 0.0,
                                               'foam ring on the pool, ADDITIVE (mask premultiplied into the colour); stock picture: '
                                               "the foam mask of CS2's own dev water material materials/dev/water_foam (decompiled, rebuilt as ours)", blend=4))
    files.append(FOAM_MAT)
    if V2_ON:
        for mm, tint, rate, what in ((TONGUE_MAT, TONGUE_TINT, TONGUE_RATE, 'tongues'), (STRAND_MAT, STRAND_TINT, STRAND_RATE, 'strands')):
            open(os.path.join(outdir, mm.replace('/', os.sep)), 'w', newline='\n').write(vmat_text('mv_fall_tongue_color', 'mv_fall_tongue_trans', tint, rate,
                'the %s (gen 11 G3); atlas of ragged streams from de_aztec aztec_water_cascades_02 streaks' % what)); files.append(mm)
        for k in range(len(SPRAYS)):
            open(os.path.join(outdir, spray_mat(k).replace('/', os.sep)), 'w', newline='\n').write(vmat_text('mv_fall_spray_%d_color' % k, 'mv_fall_spray_%d_trans' % k, SPRAY_TINT, 0.0,
                'spray over the plunge %d, drifts sideways (gen 11 G3)' % k, rate_u=SPRAYS[k][3])); files.append(spray_mat(k))
    else:
        p = os.path.join(outdir, LIP_MAT.replace('/', os.sep))
        open(p, 'w', newline='\n').write(vmat_text('mv_fall_lip_add', None, (0.62, 0.64, 0.63), 0.0,
                                                   'brink whitewater band, ADDITIVE, static (overhaul 7); built from the cascade streaks and the dev foam mask', blend=4))
        files.append(LIP_MAT)
    # overhaul 7 falls pass: the boil and the drift ring (additive, scrolling outward: V runs away from the fall)
    p = os.path.join(outdir, BOIL_MAT.replace('/', os.sep))
    open(p, 'w', newline='\n').write(vmat_text('mv_fall_boil_add', None, (0.42, 0.44, 0.43) if V2_ON else (0.70, 0.72, 0.71), BOIL_RATE,
                                               'plunge boil on the impact line, ADDITIVE, scrolls outward (overhaul 7 falls pass); dev foam mask', blend=4))
    files.append(BOIL_MAT)
    for k, t in enumerate(DRIFT_TINTS):
        p = os.path.join(outdir, drift_mat(k).replace('/', os.sep))
        open(p, 'w', newline='\n').write(vmat_text('mv_fall_drift_add', None, (t, t * 1.02, t * 1.01), DRIFT_RATE,
                                                   'drifting foam ring band %d of %d, ADDITIVE, scrolls outward (overhaul 7 falls pass)' % (k + 1, len(DRIFT_TINTS)), blend=4))
        files.append(drift_mat(k))
    if LIT_ON:                       # round 2: the lit layer (3: middle and two edge strips) and the caustics
        for part in (('',) if V2_ON else ('', 'l', 'r')):
            open(os.path.join(outdir, lit_mat(part).replace('/', os.sep)), 'w', newline='\n').write(lit_vmat_text(part)); files.append(lit_mat(part))
    if CAUS_ON:
        open(os.path.join(outdir, CAUS_MAT.replace('/', os.sep)), 'w', newline='\n').write(caustics_vmat_text()); files.append(CAUS_MAT)
    if RIVER_FOAM_ON:                # round 6 V5: the river's foam (additive; shore, streak and wake scroll downstream, the collars hold)
        for kind, mm in (('shore', SHORE_MAT), ('streak', STREAK_MAT), ('wake', WAKE_MAT), ('collar', COLLAR_MAT)):
            t_ = RIVER_TINT[kind]
            open(os.path.join(outdir, mm.replace('/', os.sep)), 'w', newline='\n').write(vmat_text(
                'mv_fall_%s_add' % kind, None, (t_, t_ * 1.02, t_ * 1.01), RIVER_RATE[kind],
                'river %s foam, ADDITIVE (round 6 V5); dev foam mask' % kind, blend=4)); files.append(mm)
    rv_ = river_vmats()
    for mm, txt in rv_.items():        # round 6 V5 d / e: mv_terrain uses them when they are here
        open(os.path.join(outdir, mm.replace('/', os.sep)), 'w', newline='\n').write(txt); files.append(mm)
    import mv_rapids                  # fix round 23 Dec: the rapid above the lip
    if mv_rapids.ON: files += mv_rapids.materials(outdir, rv_[RIVER_FLOW_MAT])
    return files


# ---------------------------------------------------------------- checks
def scroll_motion(layer, t0=0.0, dt=0.05):
    """simulate the shader: sampled v = V + offset(t), offset = frac(-rate * t). A picture feature at texture coordinate v* is drawn
    where V = v* - offset. -> the world z of one feature at t0 and t0 + dt, followed down the core column (middle of the lip)"""
    sh = sheet(layer); r = LAYERS[layer]['rate']; j = sh['V'].shape[1] // 2
    Vc = sh['UV'][:, j, 1]; Zc = sh['V'][:, j, 2]
    def off(t): return (-r * t) % 1.0 - 1.0 if (-r * t) % 1.0 > 0.5 else (-r * t) % 1.0     # the frac, kept continuous near 0
    vstar = float(Vc[len(Vc) // 3])
    zs = [float(np.interp(vstar - off(t), Vc, Zc)) for t in (t0, t0 + dt)]
    return zs


def measure(vmap):
    """the lip edge and the pool from a generated map (check_play's scene): upper water's downstream edge per y band, its y extent
    there, and the pool level under the fall"""
    import check_play as CP
    sc = CP.load_scene(vmap); lp = lip()
    T = sc['tris']; k = sc['kinds']; c = T.mean(1)
    # (check_play.load_scene lists our sheets and foam in sc['fxmeshes'] and leaves them out of the triangles; an older scene had them as
    # water meshes)
    def _fall(m_): return 'mv_fall_' in m_ and m_ not in RIVER_FX_MATS          # (round 6) the river's foam is not the falls'
    fall_src = set(-1 - i for i, ms in enumerate(sc['meshes']) if any(_fall(m_) for m_ in (ms.get('mats') or [ms['mat']])))
    ours = np.isin(sc['srcs'], list(fall_src)) if fall_src else np.zeros(len(T), bool)
    fx = [m_ for m_ in sc.get('fxmeshes', []) if any(_fall(x_) for x_ in (m_.get('mats') or [m_['mat']]))]     # (ov7b) not the lianas
    near = (np.abs(c[:, 0] - lp['x']) < 700) & (np.abs(c[:, 1] - lp['y']) < 700) & (k == CP.K_WATER) & ~ours
    W_ = T[near]; zc = W_[:, :, 2].mean(1)
    up = W_[np.abs(zc - lp['z_top']) < 0.6].reshape(-1, 3)
    edge = up[up[:, 0] > lp['x_edge'] - 30.0]
    pool = W_[(np.abs(zc - lp['z_pool']) < 0.6)].reshape(-1, 3)
    pool = pool[(pool[:, 0] > lp['x_edge'] - 40) & (pool[:, 0] < lp['x_edge'] + 300)]
    fall_tris = list(fall_src) + fx
    fall_mats = sorted(set(m_ for ms in sc['meshes'] + fx for m_ in (ms.get('mats') or [ms['mat']]) if _fall(m_)))
    prk = [(r_[1], r_[2]) for r_ in pool_rocks()]           # (final fix) the pool rocks are not lip rocks
    rocks = [p for p in sc['props'] if 'aztec_river_rock' in p['model'] and -680 < p['o'][0] - lp['x_edge'] < 400 and
             not any(abs(p['o'][0] - a_) < 2.0 and abs(p['o'][1] - b_) < 2.0 for a_, b_ in prk)]
    ents = [e for e in sc['ents'] if abs(e['o'][0] - lp['x_edge']) < 400 and abs(e['o'][1] - lp['y']) < 400 and e['cls'] in ('info_particle_system', 'point_soundevent')]
    old = [p for p in sc['props'] if 'water_wall' in p['model'] and abs(p['o'][0] - lp['x']) < 400]
    # the seam between the upper river's strip and the lip water: no hole, no water-on-water overlap (check_world 15)
    def _inside(t, P_):
        a_, b_, c_ = t[:, :2]; v0 = c_ - a_; v1 = b_ - a_; v2 = P_ - a_
        d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1; d20, d21 = v2 @ v0, v2 @ v1; den = d00 * d11 - d01 * d01
        if abs(den) < 1e-9: return np.zeros(len(P_), bool)
        u_ = (d11 * d20 - d01 * d21) / den; w_ = (d00 * d21 - d01 * d20) / den
        return (u_ >= -1e-6) & (w_ >= -1e-6) & (u_ + w_ <= 1 + 1e-6)
    upt = (k == CP.K_WATER) & ~ours & (np.abs(T[:, :, 2].mean(1) - lp['z_top']) < 0.3) & (np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, 2] > 0) & (T[:, :, 0].max(1) > lp['x'] - 150)
    lipm = set(int(s_) for s_ in sc['srcs'][upt] if abs(sc['meshes'][-1 - s_]['hi'][0] - lp['x_edge']) < 0.5 and sc['meshes'][-1 - s_]['lo'][0] > lp['x'] - 40.0)
    isl = np.isin(sc['srcs'], list(lipm))
    xs_ = np.arange(lp['x'] - 40.0, lp['x'] + 20.0, 1.0); gaps, over = [], []
    for dy in np.arange(-CURB_Y + CURB_HW + 2.0, CURB_Y - CURB_HW - 1.0, 12.0):
        P_ = np.stack([xs_, np.full(len(xs_), lp['y'] + dy)], 1)
        r_ = np.zeros(len(P_), bool); l_ = np.zeros(len(P_), bool)
        for t in T[upt & ~isl]: r_ |= _inside(t, P_)
        for t in T[upt & isl]: l_ |= _inside(t, P_)
        hole = ~r_ & ~l_ & (xs_ > (xs_[r_].max() if r_.any() else 1e9) - 0.5) & (xs_ < (xs_[l_].min() if l_.any() else -1e9))
        gaps.append(float(hole.sum())); over.append(float((r_ & l_).sum()))
    return dict(seam_hole_max=max(gaps) if gaps else None, seam_overlap_max=max(over) if over else None,
                lip_edge_x=float(edge[:, 0].max()) if len(edge) else None, lip_y=(float(edge[:, 1].min()), float(edge[:, 1].max())) if len(edge) else None,
                upper_z=float(np.median(up[:, 2])) if len(up) else None, pool_z=float(np.median(pool[:, 2])) if len(pool) else None,
                pool_x=(float(pool[:, 0].min()), float(pool[:, 0].max())) if len(pool) else None, fall_meshes=len(fall_tris), fall_faces=int(ours.sum()) + sum(m_['faces'] for m_ in fx),
                fall_materials=len(fall_mats), lip_rocks=len(rocks), fx_and_sound=len(ents), old_curtain_props=len(old))


def check(vmap=None, addon=None):
    """-> list of problems (empty = pass), and prints the numbers"""
    prob = []; lp = lip(); nums = {}
    for layer in ORDER:
        sh = sheet(layer); V = sh['V']; UV = sh['UV']
        top, bot = V[0], V[-1]
        ylo, yhi = V[:, 0, 1].min(), V[:, -1, 1].max()
        # 1 full width: the top row reaches into both curbs (open width +- EMBED) for core and back
        if layer != 'veil':
            if not (top[0, 1] <= lp['y'] - lp['open_hw'] - 4.0 and top[-1, 1] >= lp['y'] + lp['open_hw'] + 4.0):
                prob.append('%s: top row %.0f..%.0f does not reach into both curbs (open %.0f..%.0f)' % (layer, top[0, 1], top[-1, 1], lp['y'] - lp['open_hw'], lp['y'] + lp['open_hw']))
        # 2 from the lip water to the pool
        if not (top[:, 2].min() >= lp['z_top'] - 3.0 and top[:, 2].max() <= lp['z_top'] + 1.0): prob.append('%s: top row z %.1f..%.1f not at the lip water %.0f' % (layer, top[:, 2].min(), top[:, 2].max(), lp['z_top']))
        if not (V[0, :, 0].max() <= lp['x_edge'] - 8.0): prob.append('%s: does not start back over the lip water' % layer)
        if bot[:, 2].max() > lp['z_pool'] - 3.0: prob.append('%s: bottom row %.1f does not reach under the pool %.0f' % (layer, bot[:, 2].max(), lp['z_pool']))
        # 3 order: z falls and V grows down every column; x never steps back after the roll
        dz = np.diff(V[:, :, 2], axis=0); dv = np.diff(UV[:, :, 1], axis=0); dxx = np.diff(V[3:, :, 0], axis=0)
        if (dz[3:] >= 0).any(): prob.append('%s: z does not fall monotonically' % layer)
        if (dv <= 0).any(): prob.append('%s: V does not grow down the fall' % layer)
        if (dxx < -0.01).any(): prob.append('%s: the arc steps back' % layer)
        # 4 clear of the shelf walkway (a standing player 72 u tall, 16 u hull radius)
        sx0, sx1 = lp['shelf_x']; sz = lp['shelf_z']
        inside = (V[:, :, 0] < sx1 + 16.0) & (V[:, :, 0] > sx0) & (V[:, :, 2] < sz + 72.0) & (V[:, :, 2] > sz)
        if inside.any(): prob.append('%s: %d vertices inside the shelf walkway' % (layer, int(inside.sum())))
        # 5 not through the slab corner: rows past the water edge stay over the slab top until past its corner
        past = V[(V[:, :, 0] >= lp['x_edge']) & (V[:, :, 0] <= lp['x_slab'] + 0.01)]
        if len(past) and past[:, 2].min() < lp['z_slab'] + 0.3 and layer != 'back': prob.append('%s: cuts the slab corner (%.1f)' % (layer, past[:, 2].min()))
        # 6 front faces face downstream
        v, f, m, uv = mesh_faces(sh); n = face_normals(v, f)
        lower = np.array([np.asarray(v)[ff][:, 2].mean() < lp['z_slab'] - 4 for ff in f])
        if (n[lower, 0] <= 0.2).any(): prob.append('%s: %d front faces on the fall do not face downstream' % (layer, int((n[lower, 0] <= 0.2).sum())))
        if (n[~lower] @ np.array([0.7, 0, 0.7]) <= 0).any(): prob.append('%s: roll faces upside down' % layer)
        # 7 the water moves down
        z0, z1 = scroll_motion(layer)
        if not z1 < z0: prob.append('%s: the picture moves UP (%.1f -> %.1f)' % (layer, z0, z1))
        nums[layer] = dict(width_top=round(top[-1, 1] - top[0, 1], 1), width_bottom=round(bot[-1, 1] - bot[0, 1], 1), x_out_at_pool=round(float(bot[:, 0].mean() - lp['x_edge']), 1),
                           drop=round(float(top[:, 2].mean() - bot[:, 2].mean()), 1), v_range=round(float(UV[-1, 0, 1] - UV[0, 0, 1]), 3), fall_time=round(sh['T'], 3),
                           picture_speed_top_bottom=(round(LAYERS[layer]['speed'] * V0, 0), round(LAYERS[layer]['speed'] * math.hypot(V0, 45.0 + GRAVITY * sh['T']), 0)),
                           feature_z=(round(z0, 1), round(z1, 1)), quads=2 * len(f))
    # 8 layer order: back behind core behind veil (x along the fall), everywhere below the roll
    shc = sheet('core'); Vb, Vc, Vv = sheet('back')['V'], shc['V'], sheet('veil')['V']
    C = Vc.shape[1]; jj = np.arange(3, C - 3)
    rows = np.nonzero(shc['prof'][:, 2] / shc['T'] >= 0.22)[0]          # where the layers have parted (sheet(): ramp)
    if not (Vb[rows][:, jj, 0] < Vc[rows][:, jj, 0] - 3.0).all(): prob.append('back sheet not behind the core')
    if not (Vv[rows][:, jj, 0] > Vc[rows][:, jj, 0] + 4.0).all(): prob.append('veil not in front of the core')
    if V2_ON: p2_, n2_ = v2_check(); prob += p2_; nums['tongues'] = n2_
    # 9 foam on the water, round the foot
    fv, ff, fm, fu = foam_ring()
    dry = [p for p in fv if not _water_ok(p[0], p[1], lp['z_pool']) ]
    if len(dry) > 0.02 * len(fv): prob.append('foam: %d of %d vertices over dry ground' % (len(dry), len(fv)))
    if abs(fv[:, 2].mean() - lp['z_pool'] - FOAM_DZ) > 0.01: prob.append('foam height')
    if (face_normals(fv, ff)[:, 2] < 0.99).any(): prob.append('foam faces not facing up')
    imp = impact_line()
    if len(imp) != Vc.shape[1]: prob.append('impact line: %d of %d columns cross the pool level' % (len(imp), Vc.shape[1]))
    nums['foam'] = dict(quads=len(ff), extent_x=(round(float(fv[:, 0].min() - lp['x_edge']), 0), round(float(fv[:, 0].max() - lp['x_edge']), 0)),
                        extent_y=round(float(np.ptp(fv[:, 1])), 0), dry_vertices=len(dry))
    # 9b (overhaul 7 falls pass) the boil and the drift ring: on the water, the boil's buried first row inside the sheets, both scroll
    # outward (sampled V = V + frac(-rate t): a feature moves toward +V, and V grows away from the fall), the sheets' ends land in water
    bv, bf, bm, bu = plunge_boil() if BOIL_ON else (np.zeros((0, 3)), [], [], [])
    if not BOIL_ON: pass
    elif (bv[:, 2] < lp['z_pool'] - 6.0).any() or (bv[:, 2] > lp['z_pool'] + 12.0).any(): prob.append('boil: heights %.1f..%.1f' % (bv[:, 2].min(), bv[:, 2].max()))
    over = bv[bv[:, 2] > lp['z_pool']] if BOIL_ON else bv
    if (over[:, 2] < lp['z_pool'] + FOAM_DZ + DRIFT_DZ + 0.9).any(): prob.append('boil: a vertex within 1 u of the drift ring (check_world 15)')
    bdry = [p for p in bv if not _water_ok(p[0], p[1], lp['z_pool'])]
    if BOIL_ON and len(bdry) > 0.03 * len(bv): prob.append('boil: %d of %d vertices over dry ground' % (len(bdry), len(bv)))
    if BOIL_ON and (face_normals(bv, bf)[:, 2] < 0.2).any(): prob.append('boil: faces not facing up')
    dv_ok = all(max(u_[1] for u_ in q) > min(u_[1] for u_ in q) for q in bu)
    if not dv_ok: prob.append('boil: a quad with no V extent (it would not scroll outward)')
    dvv, dvf, dvm, dvu = foam_ring(drift=True)
    if abs(dvv[:, 2].mean() - lp['z_pool'] - FOAM_DZ - DRIFT_DZ) > 0.01: prob.append('drift ring height')
    if len(dvf) != len(ff) or sorted(set(dvm)) != [drift_mat(k) for k in range(len(DRIFT_TINTS))]: prob.append('drift ring: faces / bands do not match the foam ring')
    if not all(q[1][1] > q[0][1] - 1e-6 for q in dvu): prob.append('drift ring: V does not grow outward')
    bot_ = sheet('core')['V'][-1]
    end_dry = [float(p[1] - lp['y']) for p in (bot_[0], bot_[-1]) if not _water_ok(p[0] + 4.0, p[1], lp['z_pool'])]
    if end_dry and L.PLUNGE_ON: prob.append('the curtain foot lands on the bank at dy %s (layout.plunge_basin / NECK)' % end_dry)
    import mv_falls_fx as FFX
    if FFX.ON:
        pf, gf = FFX.check(); prob += pf; nums['falls_fx'] = gf
    nums['boil'] = dict(quads=len(bf), z=(round(float(bv[:, 2].min() - lp['z_pool']), 1), round(float(bv[:, 2].max() - lp['z_pool']), 1)) if len(bv) else None, dry=len(bdry))
    nums['drift'] = dict(quads=len(dvf))
    # 9c (round 2) the lit layer: between the core and the veil below the roll, from under the lip water to under the pool, facing
    # downstream, and its picture moves DOWN (sampled u = U + frac(r t): a feature moves toward -U, and U falls down the fall)
    if LIT_ON:
        ls = lit_sheet(); Vl = ls['V']; jj2 = np.arange(3, Vl.shape[1] - 3)
        if not ((Vl[rows][:, jj2, 0] > Vc[rows][:, jj2, 0] + 1.5).all() and (Vl[rows][:, jj2, 0] < Vv[rows][:, jj2, 0] - 1.5).all()):
            prob.append('lit layer not between the core and the veil')
        if not (Vl[0, :, 2].max() < lp['z_top'] - 0.2): prob.append('lit layer: its top row is not under the lip water')
        if Vl[-1, :, 2].max() > lp['z_pool'] - 3.0: prob.append('lit layer: its bottom row does not reach under the pool')
        lv, lf, lm, lu = lit_faces(); ln_ = face_normals(lv, lf)
        low = np.array([np.asarray(lv)[ff][:, 2].mean() < lp['z_slab'] - 4 for ff in lf])
        if (ln_[low, 0] <= 0.2).any(): prob.append('lit layer: %d faces on the fall do not face downstream' % int((ln_[low, 0] <= 0.2).sum()))
        Uc = ls['UV'][:, Vl.shape[1] // 2, 0]; Zc = Vl[:, Vl.shape[1] // 2, 2]
        if not (np.diff(Uc) < 0).all(): prob.append('lit layer: U does not fall down the fall')
        ustar = float(Uc[len(Uc) // 3]); r_ = LIT_RATES['color'][0]
        za, zb = [float(np.interp(-(ustar - (r_ * t_) % 1.0), -Uc, Zc)) for t_ in (0.0, 0.05)]     # the feature sits where U = u* - offset
        if not zb < za: prob.append('lit layer: the picture moves UP (%.1f -> %.1f)' % (za, zb))
        nums['lit'] = dict(quads=len(lf), u_range=round(float(Uc[0] - Uc[-1]), 3), v_range=(round(ls['v_left'], 3), round(ls['v_right'], 3)), v_segments=ls['nseg'], feature_z=(round(za, 1), round(zb, 1)),
                           gap_core_veil=(round(float((Vl - Vc)[rows][:, jj2, 0].min()), 1), round(float((Vv - Vl)[rows][:, jj2, 0].min()), 1)))
    # 9d (round 2) caustics: floor patches under water (bed 6..70 u down), shelf / ceiling patches on their faces, faces away from them
    if CAUS_ON:
        cv, cf, cm, cu = caustics_mesh(); cn = face_normals(cv, cf) if cf else np.zeros((0, 3))
        kinds_ = {}
        for p_ in caustic_patches(): kinds_[p_[0]] = kinds_.get(p_[0], 0) + 1
        for (kind, cx, cy, s, rot, flip) in caustic_patches():
            if kind == 'floor' and not _water_ok(cx, cy, lp['z_pool'] - 4.0): prob.append('caustics: floor patch at (%.0f, %.0f) not under water' % (cx, cy))
        cz = cv[:, 2] if len(cv) else np.zeros(0)
        up = np.array([np.asarray(cv)[ff][:, 2].mean() for ff in cf]) if cf else np.zeros(0)
        ceil = np.abs(up - (lp['z_top'] - 18.0 - CAUS_DZ['ceiling'])) < 0.01
        if len(cn) and ((cn[ceil, 2] > -0.99).any() or (cn[~ceil, 2] < 0.3).any()): prob.append('caustics: faces facing the wrong way')
        sx0, sx1 = lp['shelf_x']
        for (kind, cx, cy, s, rot, flip) in caustic_patches():
            if kind in ('shelf', 'ceiling') and not (sx0 + 2.0 <= cx - s * 0.5 and cx + s * 0.5 <= sx1 - 2.0):          # (rotations: whole quarter turns)
                prob.append('caustics: %s patch at y %.0f overhangs the shelf' % (kind, cy - lp['y']))
            if kind == 'ceiling' and abs(cy - lp['y']) + s * 0.5 > lp['open_hw'] - 2.0: prob.append('caustics: ceiling patch reaches under a curb')
        if kinds_.get('floor', 0) < 4: prob.append('caustics: only %d floor patches' % kinds_.get('floor', 0))
        # (round 3c) floor vertices on the terrain MESH: none under either triangulation of its cell, none hanging more than DZ + 1 u
        # over the higher one, and all at least CAUS_DEPTH[0] - DZ under the pool surface
        # (floor faces: every vertex under the pool surface; the shelf, ceiling and rock-top patches are all over it)
        fv = sorted({i_ for ff in cf if (cv[ff, 2] < lp['z_pool']).all() for i_ in ff})
        if CAUS_MESH_Z and fv:
            gz_ = [ground_mesh_z(cv[i_, 0], cv[i_, 1]) for i_ in fv]
            if any(g_ is None for g_ in gz_): prob.append('caustics: terrain mesh model unavailable (mv_terrain import)')
            else:
                hi = np.array([g_[0] for g_ in gz_]); lo = np.array([g_[1] for g_ in gz_]); z_ = cv[fv, 2]
                if (z_ - hi).min() < 0.5: prob.append('caustics: a floor vertex %.1f u from the terrain mesh (buried)' % (z_ - hi).min())
                if (z_ - hi).max() > CAUS_DZ['floor'] + 1.0: prob.append('caustics: a floor vertex hangs %.1f u over the mesh (higher split)' % (z_ - hi).max())   # (r3c review) per vertex, not against the worst cell's spread
                if z_.max() > lp['z_pool'] - CAUS_DEPTH[0] + CAUS_DZ['floor'] + 0.01: prob.append('caustics: a floor patch reaches within %.1f u of the pool surface' % (lp['z_pool'] - z_.max()))
                nums['caustics_floor'] = dict(verts=len(fv), over_mesh=(round(float((z_ - hi).min()), 2), round(float((z_ - lo).max()), 2)),
                                              under_water=round(float(lp['z_pool'] - z_.max()), 1))
        nums['caustics'] = dict(quads=len(cf), patches=kinds_, z=(round(float(cz.min()), 1), round(float(cz.max()), 1)) if len(cz) else None)
    # 10 rocks: the lip ones straddle the edge and show over the water; none in the walkway
    for (model, x, y, z, yaw, sc, why) in lip_rocks():
        k = int(model[-6]); h = ROCK_HALF[k][2] * sc; r = max(ROCK_HALF[k][:2]) * sc
        if why == 'lip' and not (z + h > lp['z_top'] + 3 and z - h < lp['z_top']): prob.append('lip rock %s not half-sunk (%.1f..%.1f)' % (model, z - h, z + h))
        if (lp['shelf_x'][0] - r < x < lp['shelf_x'][1] + r + 16.0) and z - h < lp['shelf_z'] + 72.0 and z + h > lp['shelf_z']:
            prob.append('rock %s at (%.0f, %.0f) in the shelf walkway' % (why, x, y))
    for (model, x, y, z, yaw, sc, why) in lip_rocks():                 # round 6 V18: the curb boulders stand on the curbs, outside the curtain
        if why != 'boulder': continue
        k = int(model[-6]); h = ROCK_HALF[k][2] * sc; r = max(ROCK_HALF[k][:2]) * sc
        if not (lp['z_top'] + 12.0 + 3.0 < z + h < lp['z_top'] + 12.0 + 9.0): prob.append('boulder at y %.0f: top %.1f not 3-9 u over the curb' % (y - lp['y'], z + h - lp['z_top'] - 12.0))
        if abs(y - lp['y']) - r * 0.5 < lp['open_hw'] + EMBED + 10.0: prob.append('boulder at y %.0f reaches over the curtain' % (y - lp['y']))
    import mv_rapids; pr_, nr_ = mv_rapids.check(addon); prob += pr_; nums['rapid'] = nr_
    import mv_falls_rock; pr_, nr_ = mv_falls_rock.check(); prob += pr_; nums['bedrock'] = nr_
    nums['rocks'] = len(lip_rocks()); nums['brink_steps'] = [(round(a), round(b), round(h, 1), round(t_, 1)) for (a, b, h, t_) in brink_steps()]
    if RIVER_FOAM_ON:
        pr_, nr_ = river_check(); prob += pr_; nums['river_foam'] = nr_
    # 12 the lip's rock: no curb face coplanar with a slab face (check_world 15)
    cp_ = lip_coplanar(); nums['lip_coplanar'] = cp_
    if cp_[0]: prob.append('lip: %d curb faces coplanar with the slab (%.0f u2)' % cp_)
    fx, snd = foot_points(); nums['particles'] = len(fx); nums['sound_at'] = [round(v) for v in snd]
    # 11 materials and textures (when written)
    addon = addon or os.path.join(OUT, 'addon')
    mats = [mat(l, p) for l in (('back',) if V2_ON else ORDER) for p in ('', 'l', 'r')] + [FOAM_MAT] + ([TONGUE_MAT, STRAND_MAT] if V2_ON else [LIP_MAT]) + [BOIL_MAT] + [drift_mat(k) for k in range(len(DRIFT_TINTS))]
    xmats = ([lit_mat(p) for p in (('',) if V2_ON else ('', 'l', 'r'))] if LIT_ON else []) + ([CAUS_MAT] if CAUS_ON else [])     # round 2: their own tests below
    ADD = [FOAM_MAT, LIP_MAT, BOIL_MAT] + [drift_mat(k) for k in range(len(DRIFT_TINTS))]
    if os.path.exists(os.path.join(addon, mats[0].replace('/', os.sep))):
        import re
        for mm in mats:
            if not os.path.exists(os.path.join(addon, mm.replace('/', os.sep))):      # (falls pass review) an addon written before the boil / drift ring
                prob.append('%s not written yet (python tools/mv_waterfall.py materials)' % mm); continue
            txt = open(os.path.join(addon, mm.replace('/', os.sep))).read()
            for t in re.findall(r'"(materials/[^"]+\.png)"', txt):
                if not os.path.exists(os.path.join(addon, t.replace('/', os.sep))): prob.append('%s names a missing texture %s' % (mm, t))
            if 'mapbuilder.nonsolid "1"' not in txt: prob.append('%s: not nonsolid' % mm)
            if mm not in (FOAM_MAT, LIP_MAT) and not re.search(r'float2\(0\.0, -\d', txt): prob.append('%s: scroll is not negative V (the picture would move up)' % mm)
            want = 4 if mm in ADD else 1
            if not re.search(r'F_BLEND_MODE %d\b' % want, txt): prob.append('%s: blend mode is not %d (%s)' % (mm, want, 'additive' if want == 4 else 'translucent'))
        for mm in xmats:              # round 2: the lit layer and the caustics
            fp = os.path.join(addon, mm.replace('/', os.sep))
            if not os.path.exists(fp): prob.append('%s not written yet (python tools/mv_waterfall.py materials)' % mm); continue
            txt = open(fp).read()
            for t in re.findall(r'"(materials/[^"]+\.png)"', txt):
                if not os.path.exists(os.path.join(addon, t.replace('/', os.sep))): prob.append('%s names a missing texture %s' % (mm, t))
            if 'mapbuilder.nonsolid "1"' not in txt: prob.append('%s: not nonsolid' % mm)
            if mm == CAUS_MAT:
                for k_ in ('csgo_static_overlay', 'F_BLEND_MODE 3', 'F_TEXTURE_ANIMATION 1', 'g_vAnimationGrid "[8.000 8.000', CAUS_SRC):
                    if k_ not in txt: prob.append('%s: lacks %s' % (mm, k_))
            else:
                for k_ in ('csgo_vertexlitgeneric', 'F_TRANSLUCENT 1', 'F_SPECULAR_DIRECT 1', 'g_vNormalTexCoordOffset', 'g_vTexCoordOffset', 'TextureNormal'):
                    if k_ not in txt: prob.append('%s: lacks %s' % (mm, k_))
                if not re.search(r'g_vTexCoordOffset "return frac\(float2\(\d', txt): prob.append('%s: colour scroll is not +U (the picture would move up)' % mm)
        from PIL import Image
        Cimg = np.asarray(Image.open(os.path.join(addon, MATDIR, 'mv_fall_color.png'))).astype(float)
        lr = np.abs(Cimg[:, 0] - Cimg[:, -1]).mean(); nb = np.abs(Cimg[:, 100] - Cimg[:, 101]).mean(); tb = np.abs(Cimg[0] - Cimg[-1]).mean()
        nums['texture_seams'] = dict(across=round(lr, 2), down=round(tb, 2), neighbour=round(nb, 2))
        if lr > 1.6 * nb or tb > 1.6 * nb: prob.append('colour texture does not tile (across %.1f, down %.1f, neighbour %.1f)' % (lr, tb, nb))
        for mm in (RIVER_FX_MATS if RIVER_FOAM_ON else []) + ([RIVER_FLOW_MAT, RIVER_STILL_MAT] if os.environ.get('MV_RIVER_MAT', '1') != '0' else []):      # round 6 V5
            fp = os.path.join(addon, mm.replace('/', os.sep))
            if not os.path.exists(fp): prob.append('%s not written yet (python tools/mv_waterfall.py materials)' % mm); continue
            txt = open(fp).read()
            if mm in (RIVER_FLOW_MAT, RIVER_STILL_MAT):
                for k_ in ('csgo_water_fancy', 'mapbuilder.water "1"', 'mapbuilder.nonsolid "1"', 'PhysicsSurfaceProperties "water"', 'g_flWaterFogStrength "%.6f"' % RIVER_FOG):
                    if k_ not in txt: prob.append('%s: lacks %s' % (mm, k_))
                continue
            for t in re.findall(r'"(materials/[^"]+\.png)"', txt):
                if not os.path.exists(os.path.join(addon, t.replace('/', os.sep))): prob.append('%s names a missing texture %s' % (mm, t))
            if 'mapbuilder.nonsolid "1"' not in txt or not re.search(r'F_BLEND_MODE 4\b', txt): prob.append('%s: not nonsolid additive' % mm)
            if mm != COLLAR_MAT and not re.search(r'float2\(0\.0, -\d', txt): prob.append('%s: scroll is not negative V (the foam would run upstream)' % mm)
        sev = os.path.join(addon, 'soundevents', 'soundevents_addon.vsndevts')
        if os.path.exists(sev) and SOUND_EVENT not in open(sev, encoding='utf-8').read(): prob.append('%s not in the addon soundevents (run tools/sounds.py)' % SOUND_EVENT)
    else:
        prob.append('materials not written yet (python tools/mv_waterfall.py materials)')
    idx = os.path.join(OUT, 'vpk_index', 'cs2_index.pkl')
    if os.path.exists(idx):
        import pickle
        have = pickle.load(open(idx, 'rb'))
        import mv_falls_fx as FFX
        for p_ in [PARTICLE_FOOT, PARTICLE_MIST, SOUND_FILE] + [RR % k for k in ROCK_HALF] + sorted(set(FFX.FX.values())) + \
                [x_[:-2] for x_ in LIT_SRC.values()] + [CAUS_SRC[:-2], CAUS_STOCK]:
            if p_ + '_c' not in have: prob.append('stock file missing from the game: %s' % p_)
    if vmap:
        ms = measure(vmap); nums['map'] = ms
        if ms['lip_edge_x'] is None or abs(ms['lip_edge_x'] - lp['x_edge']) > 2.0: prob.append('map lip edge %s != %.0f' % (ms['lip_edge_x'], lp['x_edge']))
        if ms['pool_z'] is None or abs(ms['pool_z'] - lp['z_pool']) > 1.0: prob.append('map pool %s != %.0f' % (ms['pool_z'], lp['z_pool']))
        if ms['lip_y'] and (ms['lip_y'][0] > lp['y'] - lp['sheet_hw'] + 2 or ms['lip_y'][1] < lp['y'] + lp['sheet_hw'] - 2): prob.append('map lip width %s' % (ms['lip_y'],))
        if (ms['seam_hole_max'] or 0) > 1.0 or (ms['seam_overlap_max'] or 0) > 1.0:
            prob.append('map: the upper river / lip water seam has a hole up to %.0f u or an overlap up to %.0f u (1-u samples)' % (ms['seam_hole_max'], ms['seam_overlap_max']))
        # (7 / 8 meshes and 10 / 11 materials: maps before the overhaul 7 falls pass; 10 and 17 with the boil and the drift ring; round 2:
        # + 1 mesh / 3 materials with the lit layer, + 1 / 1 with the caustics: 12 and 21 with both)
        # (gen 11 G3: 12 meshes, 16 materials: back x 2, tongues x 2, strands, 2 spray, foam, boil, drift, lit, caustics)
        if ms['fall_meshes'] and (ms['fall_meshes'] not in (7, 8, 10, 11, 12, 14) or ms['fall_materials'] not in (10, 11, 16, 17, 18, 20, 21) or ms['lip_rocks'] != len(lip_rocks()) or ms['fx_and_sound'] < 8 or ms['old_curtain_props']):
            prob.append('map: %d fall meshes (7), %d materials (10), %d lip rocks (%d), %d particles + sound (8+), %d old curtains (0)' % (
                ms['fall_meshes'], ms['fall_materials'], ms['lip_rocks'], len(lip_rocks()), ms['fx_and_sound'], ms['old_curtain_props']))
    print(json.dumps(nums, indent=1))
    return prob


# ---------------------------------------------------------------- GPU review renders
VS_LIT = '''#version 330
uniform mat4 mvp; in vec3 p; in vec3 n; in vec4 c; out vec3 vn; out vec4 vc; out vec3 wp;
void main(){ gl_Position = mvp * vec4(p, 1.0); vn = n; vc = c; wp = p; }'''
FS_LIT = '''#version 330
uniform vec3 sun; uniform vec3 eye; uniform vec3 fogc; uniform float fogd; in vec3 vn; in vec4 vc; in vec3 wp; out vec4 o;
void main(){ vec3 nn = normalize(vn); if (dot(nn, eye - wp) < 0.0) nn = -nn;
  float l = 0.40 + 0.60 * max(dot(nn, normalize(sun)), 0.0) + 0.12 * nn.z;
  vec3 col = vc.rgb * l; float f = clamp(length(eye - wp) / fogd, 0.0, 1.0); f = f * f;
  o = vec4(mix(col, fogc, f * 0.85), vc.a); }'''
VS_TEX = '''#version 330
uniform mat4 mvp; in vec3 p; in vec2 uv; out vec2 vuv; out vec3 wp;
void main(){ gl_Position = mvp * vec4(p, 1.0); vuv = uv; wp = p; }'''
FS_TEX = '''#version 330
uniform sampler2D tc; uniform sampler2D ta; uniform vec2 off; uniform vec3 tint; uniform vec3 eye; uniform vec3 fogc; uniform float fogd;
uniform float addv; uniform float specv; uniform float causv; uniform sampler2D tn; uniform vec2 noff; uniform vec2 cell; uniform vec3 sun;
uniform float opac;
in vec2 vuv; in vec3 wp; out vec4 o;
void main(){ float f = clamp(length(eye - wp) / fogd, 0.0, 1.0); f = f * f;
  if (causv > 0.5) {                                    // (round 2) caustics: one animation cell, modulate x2 (blend DST_COLOR, SRC_COLOR)
    vec4 k = texture(tc, (cell + clamp(vuv, 0.002, 0.998)) / 8.0); vec3 m = mix(vec3(0.5), k.rgb, k.a);
    o = vec4(mix(m, vec3(0.5), f * 0.85), 1.0); return; }
  vec2 s = vuv + off; vec3 c = texture(tc, s).rgb * tint; float a = texture(ta, s).r;
  if (addv > 0.5) { o = vec4(c * (1.0 - f * 0.85), 1.0); return; }       // additive: fog fades it to nothing
  if (specv > 0.5) {                                    // (round 2) the lit layer: the scrolled normal map's highlight (review only:
    vec3 nm = texture(tn, vec2(vuv.y, vuv.x) * vec2(1.0, 0.5) + noff).xyz * 2.0 - 1.0;   // the curtain faces +x, U up, V across)
    vec3 n = normalize(vec3(1.0, 0.0, 0.0) + 1.4 * (nm.x * vec3(0.0, 0.0, 1.0) + nm.y * vec3(0.0, 1.0, 0.0)));
    vec3 v = normalize(eye - wp); vec3 h = normalize(normalize(sun) + v);
    float sp = pow(max(dot(n, h), 0.0), 48.0) * 1.6 + 0.05 * pow(1.0 - max(dot(n, v), 0.0), 4.0);
    float al = a * opac; o = vec4(mix(c * (0.55 + 0.45 * max(dot(n, normalize(sun)), 0.0)) + sp / max(al, 0.05) * al, fogc, f * 0.85), clamp(al + sp * 0.6, 0.0, 1.0)); return; }
  o = vec4(mix(c, fogc, f * 0.85), a); }'''


def _scene(vmap, centre, rng_):
    """world + terrain (check_play scene, view_world colours) and props as their real LOD0 meshes within rng_ of centre; the old
    curtain props (water_wall02) left out (they are what this replaces)"""
    import check_play as CP, view_world as VW, mv_open_edges as O
    sc = CP.load_scene(vmap)
    sc2 = dict(sc); sc2['props'] = []
    T, Cc = VW.scene_tris(sc2, centre, rng_)
    kinds = np.zeros(len(T), int)
    # water: mark the world water tris (translucent pass) by colour match
    water = np.all(np.abs(Cc - np.array([70, 112, 132])) < 0.5, axis=1)
    Ts = [T[~water]]; Cs = [np.concatenate([Cc[~water], np.ones((int((~water).sum()), 1)) * 255], 1)]
    for p in sc['props']:
        if math.hypot(p['o'][0] - centre[0], p['o'][1] - centre[1]) > rng_ or 'water_wall' in p['model']: continue
        r = O.model_mesh(p['model'])
        if r is None:
            t_, c_ = VW.visual(p)
        else:
            Rm = CP.rot_matrix(tuple(p.get('a', (0.0, p['yaw'], 0.0))))
            t_ = (np.asarray(r[0], float) * np.array(p['s'])) @ Rm.T + np.array(p['o'])
            c_ = np.array([VW.colour(m_, VW.model_colour(p['model'])) for m_ in r[2]], float)
            if 'river_rock' in p['model']: c_[:] = (84, 82, 74)          # wet stone reads dark
        t_ = np.asarray(t_, float); c_ = np.asarray(c_, float)
        if len(t_): Ts.append(t_); Cs.append(np.concatenate([c_, np.ones((len(c_), 1)) * 255], 1))
    return np.concatenate(Ts), np.concatenate(Cs), T[water]


def _rocks_tris():
    """the lip rocks as the generator places them (so a render of a map made before W5 shows them too)"""
    import check_play as CP, mv_open_edges as O
    Ts = []
    for (model, x, y, z, yaw, sc, why) in lip_rocks():
        r = O.model_mesh(model)
        if r is None: continue
        Rm = CP.rot_matrix((0.0, yaw, 0.0)); Ts.append((np.asarray(r[0], float) * sc) @ Rm.T + np.array([x, y, z]))
    T = np.concatenate(Ts)
    return T, np.tile(np.array([[84, 82, 74, 255.0]]), (len(T), 1))


def _live_ground(T, Cc, Tw, box):
    """(overhaul 7 falls pass) a map generated before layout.plunge_basin: swap its terrain and water inside box (x0, y0, x1, y1) for
    the current layout's (a 12-u heightfield, water where it is under WATER_Z), so the review renders show the new basin.
    Terrain triangles are told from the rest by facing up and lying near the old ground (the layout without the basin: within 30 u at
    the centroid; the map's terrain mesh is coarser than the layout field). Review renders only."""
    x0, y0, x1, y1 = box
    inb = lambda P: (P[..., 0] > x0) & (P[..., 0] < x1) & (P[..., 1] > y0) & (P[..., 1] < y1)
    on = L.PLUNGE_ON; L.PLUNGE_ON = False
    try:
        cen = T.mean(1); hold = L.height(cen[:, 0], cen[:, 1])
    finally: L.PLUNGE_ON = on
    nz = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nz = np.abs(nz[:, 2]) / np.maximum(np.linalg.norm(nz, axis=1), 1e-9)
    ter = inb(T).all(1) & (np.abs(cen[:, 2] - hold) < 30.0) & (nz > 0.55)
    col = np.median(Cc[ter], 0) if ter.any() else np.array([96, 84, 64, 255.0])
    T2, C2 = T[~ter], Cc[~ter]
    Tw2 = Tw[~inb(Tw).all(1)] if len(Tw) else Tw
    g = 12.0; xs = np.arange(x0, x1 + 1e-6, g); ys = np.arange(y0, y1 + 1e-6, g)
    X, Y = np.meshgrid(xs, ys); Z = L.height(X.ravel(), Y.ravel()).reshape(X.shape)
    tris, wtr = [], []
    for i in range(len(ys) - 1):
        for j in range(len(xs) - 1):
            a, b, c_, d = (X[i, j], Y[i, j], Z[i, j]), (X[i, j + 1], Y[i, j + 1], Z[i, j + 1]), (X[i + 1, j + 1], Y[i + 1, j + 1], Z[i + 1, j + 1]), (X[i + 1, j], Y[i + 1, j], Z[i + 1, j])
            tris += [(a, b, c_), (a, c_, d)]
            if min(a[2], b[2], c_[2], d[2]) < L.WATER_Z:
                w = [(q[0], q[1], L.WATER_Z) for q in (a, b, c_, d)]; wtr += [(w[0], w[1], w[2]), (w[0], w[2], w[3])]
    tris = np.array(tris, float)
    # a little shading by height so the beach reads (wet dark under the water line, as the game's wetness paint)
    shade = np.clip(0.75 + 0.25 * (tris[:, :, 2].mean(1) - L.WATER_Z) / 40.0, 0.6, 1.0)[:, None]
    Cn = np.concatenate([np.tile(col[:3], (len(tris), 1)) * shade, np.full((len(tris), 1), 255.0)], 1)
    Tw3 = np.concatenate([Tw2, np.array(wtr, float)]) if len(wtr) else Tw2
    print('live ground: %d old terrain tris swapped for %d, water %d tris' % (int(ter.sum()), len(tris), len(wtr)))
    return np.concatenate([T2, tris]), np.concatenate([C2, Cn]), Tw3


def render(vmap, outdir, t=0.0, tag='', W=1280, H=800, views=None, include_rocks=True, texdir=None, live_ground=False):
    import moderngl
    from PIL import Image, ImageDraw
    import mv_open_edges as O
    os.makedirs(outdir, exist_ok=True)
    lp = lip(); xe, yc = lp['x_edge'], lp['y']
    centre = (xe, yc)
    T, Cc, Tw = _scene(vmap, centre, 2600.0)
    if live_ground: T, Cc, Tw = _live_ground(T, Cc, Tw, (lp['x'] + 104.0, yc - 470.0, lp['x'] + 760.0, yc + 470.0))
    if include_rocks and not _map_has_rocks(vmap):
        rT, rC = _rocks_tris(); T = np.concatenate([T, rT]); Cc = np.concatenate([Cc, rC])
    gz = lambda x, y: float(L.height(np.array([x]), np.array([y]))[0])
    if views is None:
        # (eyes kept clear of the pool boulders (mv_places.waterfall: x + 200..330) and the bank canopies)
        views = [
            ('front', (xe + 520.0, yc - 20.0, lp['z_pool'] + 70.0), (xe + 20.0, yc, 25.0), 60.0,
             'from the river downstream, eye 70 u over the water'),
            ('behind', (lp['shelf_x'][0] + 40.0, yc - 150.0, lp['shelf_z'] + 64.0), (xe + 260.0, yc + 70.0, 10.0), 85.0,
             'from the shelf behind the fall, a standing player'),
            ('aerial', (xe + 1000.0, yc + 60.0, 600.0), (xe + 20.0, yc, 0.0), 45.0, 'from a helicopter over the river, 600 u up'),
            ('lip', (xe + 300.0, yc + 230.0, lp['z_top'] - 10.0), (xe + 10.0, yc - 40.0, 30.0), 55.0, 'the lip and the foot, from over the north bank'),
            ('bank', (lp['x'] + 300.0, yc - 330.0, gz(lp['x'] + 300.0, yc - 330.0) + 64.0), (xe + 60.0, yc, lp['z_pool']), 70.0,
             'a standing player on the south bank'),
        ]
    c = O.ctx()
    tex = {}
    from PIL import Image as _I
    def load_tex(name):
        if name in tex: return tex[name]
        p = os.path.join(texdir or os.path.join(OUT, 'addon'), MATDIR, name + '.png')
        im = _I.open(p).convert('RGBA' if False else 'RGB')
        tx = c.texture(im.size, 3, im.tobytes()); tx.build_mipmaps(); tx.repeat_x = tx.repeat_y = True
        tx.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); tex[name] = tx
        return tx
    def caus_tex():
        if '_caus' in tex: return tex['_caus']
        import vtexread as VT
        im = VT.decode_vtex(VT.vpk_read(CAUS_SRC)).convert('RGBA')
        tx = c.texture(im.size, 4, im.tobytes()); tx.build_mipmaps(); tx.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); tex['_caus'] = tx
        return tx
    def nrm(T_):
        n = np.cross(T_[:, 1] - T_[:, 0], T_[:, 2] - T_[:, 0]); l = np.linalg.norm(n, axis=1, keepdims=True); return n / np.maximum(l, 1e-9)
    prog_l = c.program(vertex_shader=VS_LIT, fragment_shader=FS_LIT)
    prog_t = c.program(vertex_shader=VS_TEX, fragment_shader=FS_TEX)
    def lit_vao(T_, C_):
        n = nrm(T_)
        V = np.concatenate([T_.reshape(-1, 3), np.repeat(n, 3, 0), np.repeat(C_ / 255.0, 3, 0)], 1).astype('f4')
        b = c.buffer(V.tobytes()); return c.vertex_array(prog_l, [(b, '3f 3f 4f', 'p', 'n', 'c')]), b
    opaque = lit_vao(T, Cc)
    water = lit_vao(Tw, np.tile(np.array([[62, 98, 104, 150.0]]), (len(Tw), 1))) if len(Tw) else None
    # the fall: per material, triangles with uvs
    groups = {}
    def add_mesh(v, f, m, uv):
        v = np.asarray(v, float)
        for face, mm, uu in zip(f, m, uv):
            for k in range(1, len(face) - 1):
                tri = [0, k, k + 1]
                groups.setdefault(mm, []).append(np.concatenate([v[[face[i] for i in tri]], np.array([uu[i] for i in tri])], 1))
    for layer in ORDER:
        sh = sheet(layer)
        for back in (False, True): add_mesh(*mesh_faces(sh, back))
    add_mesh(*foam_ring())
    if BOIL_ON: add_mesh(*plunge_boil()); add_mesh(*foam_ring(drift=True))
    if LIT_ON: add_mesh(*lit_faces())
    if CAUS_ON:
        cf_ = caustics_mesh()
        if cf_[1]: add_mesh(*cf_)
    tvaos = {}
    for mm, tris in groups.items():
        A = np.array(tris, float).reshape(-1, 5).astype('f4'); b = c.buffer(A.tobytes())
        tvaos[mm] = (c.vertex_array(prog_t, [(b, '3f 2f', 'p', 'uv')]), b)
    def mat_of(mm):
        base = os.path.basename(mm)[:-5]
        if base == 'mv_fall_foam': return 'mv_fall_foam_add', 'mv_fall_foam_add', FOAM_TINT, 0.0
        if base == 'mv_fall_boil': return 'mv_fall_boil_add', 'mv_fall_boil_add', (0.70, 0.72, 0.71), BOIL_RATE
        if base.startswith('mv_fall_lit'):
            side = base[len('mv_fall_lit'):]; return 'mv_fall_lit_color', 'mv_fall_lit_trans' + side, (1.0, 1.0, 1.0), 0.0
        if base.startswith('mv_fall_drift_'):
            tt = DRIFT_TINTS[int(base.split('_')[-1])]; return 'mv_fall_drift_add', 'mv_fall_drift_add', (tt, tt * 1.02, tt * 1.01), DRIFT_RATE
        parts = base.split('_'); layer = parts[2]; side = parts[3] if len(parts) > 3 else ''
        P = LAYERS[layer]
        return {'veil': 'mv_fall_veil_color', 'core': 'mv_fall_core_color'}.get(layer, 'mv_fall_color'), 'mv_fall_%s_trans%s' % (layer, ('_' + side) if side else ''), P['tint'], P['rate']
    fogc = (0.69, 0.72, 0.71)
    paths = []
    S = 2
    for (name, eye, tgt, fov, what) in views:
        fbo = c.framebuffer(color_attachments=[c.renderbuffer((W * S, H * S), 4)], depth_attachment=c.depth_renderbuffer((W * S, H * S)))
        fbo.use(); c.enable(moderngl.DEPTH_TEST); c.disable(moderngl.CULL_FACE)
        fbo.clear(*fogc, 1.0)
        d = np.linalg.norm(np.asarray(eye) - np.asarray(tgt))
        mvp = (O.persp(fov, W / H, 2.0, 9000.0) @ O.look(eye, tgt)).T.astype('f4').tobytes()
        for pg in (prog_l, prog_t):
            pg['mvp'].write(mvp); pg['eye'].value = tuple(float(v) for v in eye); pg['fogc'].value = fogc; pg['fogd'].value = 5200.0
        prog_l['sun'].value = (-0.45, -0.35, 0.82)
        prog_t['addv'].value = 0.0
        c.disable(moderngl.BLEND); opaque[0].render(moderngl.TRIANGLES)
        c.enable(moderngl.BLEND); c.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        c.fbo.depth_mask = False      # (gen 11 G3) the framebuffer's: Context has none, so the sheets wrote depth and hid each other
        prog_t['sun'].value = (-0.45, -0.35, 0.82); prog_t['specv'].value = 0.0; prog_t['causv'].value = 0.0; prog_t['opac'].value = LIT_OPACITY
        if CAUS_MAT in tvaos:            # (round 2) the caustics first: they modulate the opaque world under the water and the sheets
            c.blend_func = moderngl.DST_COLOR, moderngl.SRC_COLOR; prog_t['causv'].value = 1.0
            fr = int(t / 0.05) % 60; prog_t['cell'].value = (float(fr % 8), float(7 - fr // 8))
            caus_tex().use(0); prog_t['tc'].value = 0; tvaos[CAUS_MAT][0].render(moderngl.TRIANGLES)
            prog_t['causv'].value = 0.0; c.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        # translucent: the sheets far to near (seen from the shelf, the veil is the far one), then the pool water, then foam
        front = eye[0] > xe + 20.0
        seq = ['back', 'core', 'lit', 'veil'] if front else ['veil', 'lit', 'core', 'back']
        for layer in seq:
            for mm, (vao, b) in tvaos.items():
                if '/mv_fall_%s' % layer not in mm or (layer == 'lit') != ('/mv_fall_lit' in mm): continue
                cn, an, tint, rate = mat_of(mm)
                tc, ta = load_tex(cn), load_tex(an); tc.use(0); ta.use(1); prog_t['tc'].value = 0; prog_t['ta'].value = 1
                prog_t['tint'].value = tuple(tint); prog_t['off'].value = (0.0, ((-rate * t) % 1.0))
                if layer == 'lit':
                    prog_t['off'].value = tuple(float((r_ * t) % 1.0) for r_ in LIT_RATES['color'])
                    load_tex('mv_fall_lit_normal').use(2); prog_t['tn'].value = 2; prog_t['specv'].value = 1.0
                    prog_t['noff'].value = tuple(float((r_ * t) % 1.0) for r_ in LIT_RATES['normal'])
                vao.render(moderngl.TRIANGLES); prog_t['specv'].value = 0.0
        if water is not None: water[0].render(moderngl.TRIANGLES)
        c.blend_func = moderngl.ONE, moderngl.ONE; prog_t['addv'].value = 1.0         # the foam is additive (F_BLEND_MODE 4)
        for mm in [FOAM_MAT] + [m_ for m_ in tvaos if 'mv_fall_drift_' in m_ or 'mv_fall_boil' in m_]:
            cn, an, tint, rate = mat_of(mm); vao = tvaos[mm][0]
            load_tex(cn).use(0); load_tex(an).use(1); prog_t['tint'].value = tint; prog_t['off'].value = (0.0, ((-rate * t) % 1.0)); vao.render(moderngl.TRIANGLES)
        prog_t['addv'].value = 0.0
        c.fbo.depth_mask = True; c.disable(moderngl.BLEND)
        img = Image.frombytes('RGBA', (W * S, H * S), fbo.read(components=4)).transpose(Image.FLIP_TOP_BOTTOM).resize((W, H), Image.LANCZOS).convert('RGB')
        fbo.release()
        dr = ImageDraw.Draw(img)
        dr.rectangle((0, 0, W, 34), fill=(0, 0, 0))
        dr.text((8, 4), 'mg_monsoon W5 waterfall - %s (%s). GPU (moderngl) review render, t = %.2f s; eye %s -> %s' % (name, what, t, [round(v) for v in eye], [round(v) for v in tgt]), fill=(255, 255, 255))
        dr.text((8, 19), 'Sheets, foam, lit layer (approx. highlight) and caustics (cell %d) drawn with their own textures and scroll; world flat-shaded; particles NOT drawn. Not CS2.' % (int(t / 0.05) % 60), fill=(220, 220, 160))
        p = os.path.join(outdir, 'w5_waterfall_%s%s.png' % (name, ('_' + tag) if tag else '')); img.save(p); paths.append(p)
        print('saved', p)
    for vao, b in list(tvaos.values()) + [opaque] + ([water] if water else []): vao.release(); b.release()
    return paths


def _map_has_rocks(vmap):
    import check_play as CP
    sc = CP.load_scene(vmap)
    return any('aztec_river_rock' in p['model'] for p in sc['props'] if abs(p['o'][0] - lip()['x_edge']) < 400)


def scroll_strip(vmap, outdir, tag='', texdir=None):
    """the front view twice, 0.12 s apart, cropped on the fall, with the simulated feature track: the picture must move down"""
    from PIL import Image, ImageDraw
    lp = lip(); xe, yc = lp['x_edge'], lp['y']
    v = [('scrollA', (xe + 260.0, yc, lp['z_pool'] + 40.0), (xe + 10.0, yc, 25.0), 45.0, 'front, close')]
    a = render(vmap, outdir, 0.0, 'tmp0', 640, 480, v, texdir=texdir)[0]   # (round 2: texdir passed on)
    b = render(vmap, outdir, 0.12, 'tmp1', 640, 480, v, texdir=texdir)[0]
    A = Image.open(a); B = Image.open(b)
    img = Image.new('RGB', (1280, 520), (0, 0, 0)); img.paste(A, (0, 40)); img.paste(B, (640, 40))
    z0, z1 = scroll_motion('core', 0.0, 0.12)
    ImageDraw.Draw(img).text((8, 8), 'scroll check: t = 0.00 s (left) and t = 0.12 s (right). Simulated core feature: z %.1f -> %.1f (moves DOWN %.1f u). '
                             'Offset = frac(float2(0, -rate) * time()), V down the fall.' % (z0, z1, z0 - z1), fill=(255, 255, 255))
    p = os.path.join(outdir, 'w5_waterfall_scroll%s.png' % (('_' + tag) if tag else ''))
    img.save(p); os.remove(a); os.remove(b); print('saved', p)
    return p


if __name__ == '__main__':
    a = sys.argv[1:]
    def opt(k, d=None): return a[a.index(k) + 1] if k in a else d
    pos = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or not a[i - 1].startswith('--'))]
    if not pos: sys.exit(__doc__)
    cmd = pos[0]
    if cmd == 'materials':
        for f in materials(opt('--out', os.path.join(OUT, 'addon'))): print('  ' + f)
    elif cmd == 'check':
        p = check(pos[1] if len(pos) > 1 else None, opt('--addon'))        # --addon: a staging folder written by 'materials --out'
        print('\n'.join('W5: ' + x for x in p) if p else 'W5 checks: clean'); sys.exit(1 if p else 0)
    elif cmd == 'measure':
        print(json.dumps(measure(pos[1]), indent=1))
    elif cmd == 'render':
        od = opt('--out', os.path.join(OUT, 'ov6', 'renders'))
        ps = render(pos[1], od, float(opt('--t', '0.0')), opt('--tag', ''), texdir=opt('--addon'), live_ground='--live-ground' in a)
        if '--no-strip' not in a: ps.append(scroll_strip(pos[1], od, opt('--tag', ''), texdir=opt('--addon')))
        print('\n'.join(ps))
    else:
        sys.exit(__doc__)
