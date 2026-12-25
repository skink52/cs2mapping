"""mg_monsoon overhaul 7 round 3: military and supply presence at the flag sites (skink52: "theres a pretty clear absence of..
presence? like, military equipment, boxes etc around the flags. make sure placement is accurate, not in ground, over paths,
illogical ... cs2 props are the gold standard here").

build(W) -> stats dict. Called from mv_places.detail_pass() after the vines / overlays / other detail modules, so W already holds
every mesh (W.view_solids) and every prop footprint (W.PL, keep-outs included). MV_DRESS_MIL=0 switches it off.

What it places (design: the r3m military design doc, section 3; this module does the flag sites and the T camp, the temple has its
own module):
  A  Paddies   ARVN PF post kit on the threshing island against the flag crate; the VC DShK nest's ready supplies behind the gun;
               the harvest stacked against the farm hooches
  B  Bridge    US bridge-security post: ammo boxes and jerry cans in the lee of the deck sandbag walls, cargo at the conex door,
               the south-bank supply point by the aid crate, the north-bank bunker line, the M2 nests' ammo, the M113 fuel point
  C  Village   a hidden VC cache: weapons crates behind the school, rice against the hooches, a porters' cache, a sleeping place
  E  Crash     US recovery team at the C-123: cargo spilled round the fuselage, an ammo dump inside the south sandbag arc, the
               east gun pit
  T  camp      two NVA rice stores and a covered cache

How a cluster is put down (Valve's grouping, measured from their assembly meshes): 3-8 items of mixed size, backs flush (1-2 u) to
an anchor (a hut wall, a sandbag wall, a crate, the fuselage), tallest at the back, stepping down toward the walk, small items ON
something, stacks with a few units of offset and a few degrees of turn, yaw snapped to the anchor face with +-2-4 deg (boxes) /
+-6-10 deg (sacks, drums) of jitter. Clusters are data (SITES below): an anchor found among W.PL's footprints by model name near a
hint point, the face whose outward normal is nearest the wanted facing, items in the face frame (t along the face, n out of it).

Seating (no float, no bury, no interpenetration): every ground item's footprint (corners, edge midpoints, centre, 1 u in) is raycast
down from the floor + 64 u against the terrain mesh (W.T's grid, the vmap's own quad split; layout.height without W.T) and every
world mesh (W.view_solids). A plane is fitted to those hits (least squares) and raised until no hit is above it; the item is tilted
onto it (pitch / roll from the plane, up to MAX_TILT 9 deg; drums, jars, lamps and radios stand plumb on the highest hit) and kept
only when no hit is more than 2 u under its base (3 u for boxes over 60 u), the support is walkable (normal z >= 0.7), it is out of
the water and no world-mesh triangle passes through its box (triangle-box SAT). Deck items sit on the bridge deck (BRIDGE_DECK_Z).
Stacked items take their base's tilt and sit on its top, and only on bases whose collision the offline checks read (HULL_BASES:
the closed NVA case; an ammo crate on an ammo crate): a stock box's collision is Valve's vphys, which check_play does not see, so
anything on one reads as floating there. A cluster that fails slides along its anchor face in 8-u steps (+-slide u), then tries
its alternative faces, then is dropped; optional items are dropped one by one. Nothing is lifted or sunk to force a fit.

Keep-outs (hard, tested on the whole footprint rectangle): roads (centre line + half width + 40), flag poles (120 u) and their cloth
line, every flag / base spawn (56 u), aid stations (prompt spot 48 u, the walk from the prompt to the crate), kit stations (only
low items beside them), tunnel portals (96 u), rotor discs (+24), gun mounts' seats (60 u), hut doorsteps, water (river, paddies,
under the water level), anything already in W.PL (keep-outs included; hut eaves are allowed for non-solid items under them).

Gameplay: an item is solid only when its back is flush (<= 2.5 u) to a solid anchor and it is no taller than that anchor + 16 u,
or it is the base of a stack (a stack's base must be flush). Everything else, every item on top of something, every item under a
hut's eaves (its registered box or its full bounds + 4 u) and the later of two solid items of one cluster whose boxes cross, is
solid '0'. Sandbag walls are laid against the box check_world 3 audits (+-40 x +-17 u about the origin, x and y scales apart).
Stock models with a centred origin (the overpass bedroll) are not used: check_world 2 reads them as off the ground. Every prop
gets fademindist / fademaxdist by size; sun shadows only for pieces 30 u and taller within 900 u of a flag.

Adversarial review (r3m, 21 Dec 2026), fixed here: items of one cluster passed through each other (41 pairs; a recipe's t spacing
did not know a 107-u sack stack or the jittered yaw: lay() now pushes an item clear of the earlier ones); US clusters held the NVA
rocket crate / ammo case (now wooden crates and ammo boxes); the deck lee boxes stood in the chicane's open half and a long box ran
72 u out into the lane (span: inside the wall's own length); a model whose mesh starts off its origin (cable spool, lantern) sat by
its origin; a t = 0 item was always pushed 2 u out and lost its solid; drums stood plumb on slopes and failed (they tilt now);
detail-layer roots / rocks / patches placed unregistered before this module are now tested; kit-crate clusters at C and E (and A's,
which the flag island has no room for) and the conex cargo at B bring kit inside the capture zones. Simulated only.
"""
import os, math
import numpy as np
import layout as L
import mv_models as MOD

ENV = 'MV_DRESS_MIL'

# ---------------------------------------------------------------- models: short name -> (path, lo, hi, LOD0 tris)
# stock models: bounds measured from pak01 (scratchpad r3m catalogue); ours: out/props.json / mv_models.EXT_BOUNDS
_ST = {
    'ab_l': ('models/generic/ammo_box_01/ammo_box_01_large.vmdl', (-12.0, -36.0, 0.0), (12.0, 36.1, 12.1), 580),
    'ab_m': ('models/generic/ammo_box_01/ammo_box_01_medium.vmdl', (-12.0, -24.0, 0.0), (12.0, 24.0, 12.1), 435),
    'ab_s': ('models/generic/ammo_box_01/ammo_box_01_small.vmdl', (-12.0, -12.0, 0.0), (12.0, 12.0, 12.1), 400),
    'cw_a': ('models/generic/crate_wooden_01/crate_wooden_01_a.vmdl', (-22.3, -22.2, 0.0), (21.7, 21.8, 44.0), 770),
    'cw_b': ('models/generic/crate_wooden_01/crate_wooden_01_b.vmdl', (-22.2, -22.1, 0.0), (21.8, 21.9, 22.0), 682),
    'cw_c': ('models/generic/crate_wooden_01/crate_wooden_01_c.vmdl', (-10.9, -21.9, 0.0), (11.1, 22.1, 22.0), 484),
    'cw_d': ('models/generic/crate_wooden_01/crate_wooden_01_d.vmdl', (-22.1, -35.9, 0.0), (21.9, 36.1, 43.9), 848),
    'cw_e': ('models/generic/crate_wooden_01/crate_wooden_01_e.vmdl', (-22.1, -35.9, 0.0), (21.9, 36.1, 22.0), 756),
    'asm': ('models/props/de_ancient/ancient_crates/ancient_crate_assembly_100x100_01.vmdl', (-51.1, -51.4, -0.3), (50.8, 54.9, 74.7), 9372),
    'sack': ('models/props/de_dust/hr_dust/dust_flour_sack/dust_flour_sack.vmdl', (-19.4, -13.9, 0.0), (19.2, 13.6, 8.9), 387),
    'sacks1': ('models/props/de_dust/hr_dust/dust_flour_sack/dust_flour_sack_stack_01.vmdl', (-14.9, -53.7, -0.1), (14.9, 53.7, 40.5), 4257),
    'sacks2': ('models/props/de_dust/hr_dust/dust_flour_sack/dust_flour_sack_stack_02.vmdl', (-14.9, -47.4, 0.0), (15.7, 47.4, 19.6), 2228),
    'det1': ('models/props/de_dust/hr_dust/dust_detruis_sacks/dust_detruis_sack_01.vmdl', (-17.1, -19.6, 0.1), (17.1, 19.6, 42.1), 4400),
    'det2': ('models/props/de_dust/hr_dust/dust_detruis_sacks/dust_detruis_sack_02.vmdl', (-16.2, -20.5, -0.1), (16.0, 18.6, 46.5), 3128),
    'pal': ('models/props/de_dust/hr_dust/dust_wood_pallet/dust_wood_pallet_01.vmdl', (-32.5, -37.4, -0.7), (32.5, 37.4, 8.0), 988),
    'pal_b': ('models/props/de_dust/hr_dust/dust_wood_pallet/dust_wood_pallet_broken.vmdl', (-32.6, -38.4, -2.5), (32.6, 38.4, 15.7), 750),
    'pal_st': ('models/props/de_dust/hr_dust/dust_wood_pallet/dust_wood_pallet_stack_01.vmdl', (-34.1, -37.4, -0.7), (35.4, 39.2, 24.4), 2964),
    'cart': ('models/props/de_dust/hr_dust/dust_cart/dust_cart.vmdl', (-24.5, -17.4, 0.0), (24.5, 57.9, 42.8), 4156),
    'inf1': ('models/de_inferno/wood_crate_01/inferno_crate_wood_01.vmdl', (-41.3, -41.3, 0.0), (41.3, 43.4, 60.5), 3233),
    'inf2': ('models/de_inferno/wood_crate_01/inferno_crate_wood_02.vmdl', (-41.5, -41.5, 0.4), (41.2, 41.0, 124.6), 2856),
    'vcrate': ('models/props/hr_vertigo/wood_crate_1/wood_crate_1.vmdl', (-48.3, -48.0, -0.1), (48.3, 48.0, 128.1), 800),
    'vtarp': ('models/props/hr_vertigo/vertigo_crate_tarp/vertigo_crate_tarp.vmdl', (-37.0, -37.3, 14.7), (37.7, 37.1, 37.9), 2742),
    'cs02': ('models/generic/crate_supply_02/crate_supply_02.vmdl', (-38.4, -38.2, 0.0), (38.5, 38.7, 112.5), 2774),
    'cloth': ('models/generic/crate_supply_cloth_01/crate_supply_cloth_01.vmdl', (-41.0, -40.8, 5.3), (40.8, 41.0, 76.3), 7500),
    'mab': ('models/props/de_mirage/metal_ammo_box_1.vmdl', (-14.4, -35.4, -7.1), (14.4, 33.2, 7.6), 2632),
    'barrel': ('models/generic/barrel_kit_01/barrel_01_a.vmdl', (-17.5, -17.5, 0.0), (17.5, 17.5, 48.0), 956),
    'drum': ('models/props/containers/barrels/steel_drum_barrel_01a.vmdl', (-15.7, -15.2, 0.0), (14.0, 14.8, 47.0), 3235),
    'drum_b': ('models/props/containers/barrels/steel_drum_barrel_01b.vmdl', (-15.7, -14.8, 0.0), (14.0, 14.8, 45.1), 1975),
    'tarp': ('models/de_overpass/junk/tarp_01/tarp_01f.vmdl', (-40.2, -40.0, 0.1), (39.5, 43.4, 6.4), 6466),
    'tarp_s': ('models/ar_shoots/shoots_tarp/shoots_tarp.vmdl', (-33.6, -28.6, 0.1), (34.4, 44.9, 6.4), 2678),
    'drape': ('models/generic/tarp_kit_01/tarp_02.vmdl', (-54.4, -51.3, -52.3), (51.1, 31.8, 3.2), 1326),
    'bag': ('models/de_overpass/furniture/interior_sleeping_bag_001/interior_sleeping_bag_001c.vmdl', (-10.1, -7.4, -7.2), (10.1, 7.4, 7.2), 1743),
    'spool': ('models/de_overpass/cable_spool/mesh/cable_spool.vmdl', (-5.4, -11.1, 2.9), (5.4, 11.1, 25.1), 2752),
    'lamp': ('models/props/cs_italy/it_lantern1_off.vmdl', (-5.0, -5.0, -10.9), (5.0, 5.0, 13.0), 314),
    'tool': ('models/generic/toolkit_01/toolbox_01_closed.vmdl', (-13.8, -8.0, 0.0), (13.8, 8.0, 16.3), 2336),
    'tool_o': ('models/generic/toolkit_01/toolbox_01_open.vmdl', (-13.8, -14.1, 0.0), (13.8, 14.1, 13.8), 2442),
    'chair': ('models/generic/chair_folding_01/chair_folding_01_a.vmdl', (-10.9, -10.8, 0.0), (10.8, 10.8, 37.7), 2202),
    'bucket': ('models/generic/garden_kit_01/metal_bucket_01_a.vmdl', (-8.5, -7.5, 0.0), (8.5, 8.4, 16.0), 1638),
    'wbucket': ('models/cs_italy/props/bucket/wood_bucket_1.vmdl', (-12.9, -14.8, 0.0), (13.7, 12.8, 26.2), 3876),
    'vase': ('models/props/de_aztec/hr_aztec/aztec_pottery/aztec_pottery_vase_01.vmdl', (-11.3, -11.3, 0.0), (11.3, 11.3, 15.3), 960),
    'vase3': ('models/props/de_aztec/hr_aztec/aztec_pottery/aztec_pottery_vase_03.vmdl', (-8.6, -8.6, 0.0), (8.6, 8.6, 20.3), 576),
    'bowl': ('models/props/de_aztec/hr_aztec/aztec_pottery/aztec_pottery_bowl_02.vmdl', (-11.5, -11.5, 0.0), (11.5, 11.5, 8.9), 576),
}
_OURS = {        # name -> (path, lo, hi, tris); bounds are the same numbers the World's table has (props.json / mv_models)
    'ammo': ('models/mv/ammo_crate/ammo_crate.vmdl', (-20.0, -9.0, 0.0), (20.0, 8.0, 14.0), 2494),       # (map join) the rebuilt crates' real length: the old numbers let neighbours touch
    'can': ('models/mv/ammo_can/ammo_can.vmdl', (-8.0, -4.0, 0.0), (8.0, 4.0, 11.0), 252),
    'jerry': ('models/mv/jerry_can/jerry_can.vmdl', (-7.0, -3.0, 0.0), (7.0, 3.0, 19.0), 384),
    'ruck': ('models/mv/rucksack/rucksack.vmdl', (-12.0, -9.0, 0.0), (6.0, 6.0, 20.0), 408),
    'drum_od': ('models/mv/drum_od/drum_od.vmdl', (-12.0, -12.0, 0.0), (12.0, 12.0, 34.0), 328),
    'drum_rust': ('models/mv/drum_rust/drum_rust.vmdl', (-12.0, -12.0, 0.0), (12.0, 12.0, 34.0), 328),
    'radio': ('models/mv/radio_prc25/radio_prc25.vmdl', (-5.0, -4.0, 0.0), (5.0, 4.0, 46.0), 288),
    'rice': ('models/mv/rice_basket/rice_basket.vmdl', (-21.0, -21.0, 0.0), (21.0, 21.0, 36.0), 910),
    'jar': ('models/mv/water_jar/water_jar.vmdl', (-23.0, -23.0, 0.0), (23.0, 23.0, 50.0), 206),
    'rocket': ('models/mv/rocket_crate/rocket_crate.vmdl', (-42.9, -15.1, 0.0), (42.9, 31.0, 28.0), 16824),
    'nva': ('models/mv/ext/nva_ammo_case/nva_ammo_case.vmdl', (-15.7, -35.3, 0.0), (15.2, 35.5, 15.1), 1200),
    'nva_o': ('models/mv/ext/nva_ammo_case_open/nva_ammo_case_open.vmdl', (-28.4, -35.4, 0.0), (14.9, 35.4, 40.3), 1400),
}
if os.environ.get('MV_VIGNETTE', '1') != '0': _OURS['ruck'] = _OURS['ruck'][:1] + ((-7.3, -9.5, 0.0), (6.8, 11.7, 21.0), 408)      # (map join) round 7's pack stands in for it (W.lod_swap): its box
MODELS = dict(_ST); MODELS.update(_OURS)
# (round 5, R8b) the lit lantern a 'lamp' item becomes when it gets a light (same mesh, the glass lit; bounds as it_lantern1_off)
LAMP_LIT = 'models/props/cs_italy/it_lantern1.vmdl'
# (round 5, R9) the objective markers' stock models (bounds measured from the pak01 glb exports, scratchpad r5b/R8_mil)
_MARK = {
    'tpole': ('models/props_urban/telephone_pole001.vmdl', (-9.1, -65.0, 0.0), (9.1, 65.0, 480.0), 1428),
    'lamp_lit': (LAMP_LIT, (-5.0, -5.0, -10.9), (5.0, 5.0, 13.0), 314),
}
HULL_BASES = ('nva',)
# stack bases: models/mv crates whose hull check_play reads, closed on top, 30 u or more across both ways (the rocket crate and the
# open NVA case are open boxes: their hull top is ~9 u under their bounds, so a box set on one reads as floating): its floating test samples surfaces at
# 16-u cell centres, so a can on a 17-u ammo crate (or on another can) can miss the crate in every sample and read as floating.
# One more: an ammo crate on an ammo crate (38 u long, its samples spread enough to land on the crate under it)
EXTRA_BOUNDS = {v[0]: (tuple(v[1]), tuple(v[2])) for v in _ST.values()}
EXTRA_BOUNDS.update({v[0]: (tuple(v[1]), tuple(v[2])) for v in _MARK.values()})


def bounds_table():
    """{stock model: (lo, hi)} merged into mv_stock.bounds_table (the World's placer and the checks read it)"""
    return dict(EXTRA_BOUNDS)


# skins (names as the models list them; only untinted ones: World.prop writes rendercolor 255 255 255)
SK_US = ('wood', 'wood', 'wood')     # ammo_box_01: bare wood (its painted_wood colour map is a near-white tint mask: World.prop's
#                                      rendercolor 255 255 255 would leave it white)
SK_WOOD = ('Wood_Dirt_Blend', 'Wood_Dirt_Directional_Dust', 'No_Tint')                       # crate_wooden_01
SK_DRUM = ('stained_rusted',)
# fade classes (fademindist, fademaxdist)
FADE_SMALL, FADE_BOX, FADE_BIG = (900.0, 1300.0), (1600.0, 2400.0), (2600.0, 3600.0)

# ---------------------------------------------------------------- round 5 switches (each change has its own; '0' = as round 4)
R5_AKIT = os.environ.get('MV_MIL_AKIT', '1') != '0'          # flag A: the PF post kit inside the capture zone (A7 group)
R5_LAMPS = os.environ.get('MV_MIL_LAMPS', '1') != '0'        # R8b: lantern clusters at the US posts (L*)
R5_LIGHTS = os.environ.get('MV_MIL_LIGHTS', '1') != '0'      # R8b: a warm baked light_omni2 at every placed lantern (+ the lit model)
R5_MARKERS = os.environ.get('MV_MIL_MARKERS', '1') != '0'    # R9: one tall silhouette per objective (A mast, B signal pole, C snag, E wing)
R5_CABLES = os.environ.get('MV_MIL_CABLES', '1') != '0'      # R8a: field wire / guys / hangers as physicsType-none tube meshes
R5_MUD = os.environ.get('MV_MIL_MUD', '1') != '0'            # R8c: fill W.mud_spots (hut doors, pad edges, gun-pit mouths) for mv_litter
R6_TRACKS = os.environ.get('MV_MIL_TRACKS', '1') != '0'      # round 6 V10: W.mud_spots kind 'track' per vehicle (mv_overlay draws the tracks)
R6_SPILL = os.environ.get('MV_MIL_SPILL', '1') != '0'        # round 6 V17: W.mud_spots kind 'sand' per sandbag wall (mv_overlay: the spill)
# round 6: the vehicles that leave tracks: name key -> (kind, tread width u); W.wrecks entries (mv_places) are read as well
VEH = {'m113': ('tracked', 22.0), 't54': ('tracked', 26.0), 'pt76': ('tracked', 24.0), 'apc': ('tracked', 22.0),
       'gaz69': ('wheeled', 9.0), 'm151': ('wheeled', 8.0), 'zil': ('wheeled', 11.0), 'truck': ('wheeled', 11.0), 'm35': ('wheeled', 11.0),
       'ox_cart': ('cart', 5.0)}


def veh_kind(model):
    """(round 6) (kind, tread width) of a vehicle model, or None"""
    nm = (model or '').split('/')[-1].lower()
    if nm.startswith('keepout') or 'wheel' in nm: return None
    for k, v in VEH.items():
        if k in nm: return v
    return None


# ---- round 6B (F2, after gen 8)
R6B_RELAX = os.environ.get('MV_MIL_RELAX', '1') != '0'      # a cluster that fits nowhere gets a second pass: twice the slide (+64 u at most) and
#                                                             every item nothing stands on optional; kept when >= RELAX_MIN of it fits
R6B_LIFT = os.environ.get('MV_MIL_LIFT', '1') != '0'        # flat-bottomed small kit lifted off the ground plane (gen 8 check_world 15: the
#                                                             toolboxes' bottoms were coplanar with the terrain at (-307, 827), (-293, 731))
R6B_BUNKER = os.environ.get('MV_MIL_BUNKER_KEEP', '1') != '0'  # PT9 #10: keep the french_bunker's door passage (blast wall to door face) and
#                                                             both its mouths clear of any dressing (B6's alt facings, other clusters)
RELAX_MIN = 0.6           # share of a relaxed cluster's items that must fit (and at least 3)
FLAT_LIFT = {'tool': 0.8, 'tool_o': 0.8}   # (r6B review) over ZF_D 0.5: check_world 15 flags a face within 0.5 u of the mesh (0.4 still failed); = TARP_LIFT
# the bunker passage in the bunker's own frame (p_bridge.french_bunker: door face x -100, blast wall x -169..-155, bounds y -123.8..93):
# x from the blast wall's outer face + 14 to the door face + 12, y past both ends of the bounds by 96 (the mouths)
BUNKER_PASS = (-183.0, -88.0, -123.8 - 96.0, 93.0 + 96.0)
A6_FADES = os.environ.get('MV_MIL_A6', '1') != '0'           # perf A6: non-solid dressing fades as ground cover (max 2500)
COVER_NOFADE = os.environ.get('MV_MIL_COVER_NOFADE', '0') != '0'   # perf A6 / R11: solid cover pieces never fade (skink52's call: off)
A6_MAX = (1800.0, 2500.0)
LIGHT_LM, LIGHT_COL, LIGHT_RANGE, LIGHT_DZ = 220, '255 169 87', 240.0, 4.0     # ~2700 K oil lantern, 150-300 lm (PLAN_R5 R8b)
LIGHT_SPAWN_R, LIGHT_FLAGSPAWN_R, LIGHT_MAX = 600.0, 120.0, 8                 # none near a base's spawn room or on a flag spawn

# ---------------------------------------------------------------- tolerances and keep-outs
SPREAD_TOL = 2.0         # max gap under a ground item's base after it is fitted to the ground's plane (u); boxes over 60 u across:
SPREAD_TOL_BIG = 3.0
MAX_TILT = 9.0           # deg: steeper ground is no place for a dump
NO_TILT = ('lamp', 'radio', 'jar', 'rice')    # stand plumb (round-bottomed or hanging). (r3m review) drums and barrels are flat-bottomed:
#                                               they tilt with the ground like a crate (standing plumb they hung 2-4 u over a 3-deg slope)
TARPS = ('tarp', 'tarp_s')
THROUGH_K = ('aztec_fern', 'yucca', 'taro', 'aztec_tropical_foliage', 'dogwood', 'weeds/', 'elephant_grass', 'rs_ferns', 'rs_grass')     # Builder.drop_through
# (r3m review) raised detail-layer props (placed unregistered before this module) a cluster item must not pass through
DETAIL_HARD = ('tree_root_cluster', 'aztec_river_rock', 'rock_cluster', 'ground_patch', '_roots_', 'roots_edge')
TARP_TOL = 1.5           # ground sheets: flatter, and lifted TARP_LIFT so no face hugs the terrain (check_world 15)
TARP_LIFT = 0.8
ROAD_PAD = 40.0
FLAG_R0 = 120.0
KIT_FLAG_R = 72.0         # (r3m review) kit-crate clusters (every item under 30 u, beside the crate that already stands ~110 u from the pole)
SPAWN_R = 56.0
AID_R = 48.0
PORTAL_R = 96.0
ROTOR_PAD = 24.0
SEAT_R = 60.0
SOLID_FLUSH = 2.5        # max gap to the anchor for a solid item
SACKS_SOLID = os.environ.get('MV_SACKS_SOLID', '1') != '0'  # (25 Dec, skink52: 'rice sacks near the well lack collision') every pile of rice sacks is solid, under the eaves too:
SACK_PILES = ('sacks1', 'sacks2', 'det1', 'det2')          # Valve's own hulls follow the sacks (stack_01: 6, stack_02: 2, detruis 1 and 12 convex hulls)
SOLID_OVER = 16.0        # a solid item is no taller than its anchor + this
SHADOW_R = 900.0
# low soft plants a crate may stand among (their stems poke round it, as round Valve's own crates); trees, bushes and tall foliage block
SOFT = ('fern', 'grass', 'weed', 'taro', 'leaf_plant', 'rice_clump', 'rice_row', 'tropical_foliage_small', 'tropical_foliage3_small', 'ivy', 'rs_ferns',
        'rs_grass_set', 'zone_stake', 'keepout/seed')


# ================================================================ geometry: terrain + world meshes
class Geo:
    """vertical ray casts and box tests against the terrain and the world meshes near the sites.
    terrain: a function (x, y) -> z arrays; None = W.T's grid (the terrain mesh's own quads) or layout.height.
    tris: (n, 3, 3) world mesh triangles (W.view_solids near the sites)."""
    CELL = 64.0

    def __init__(self, tris, terrain=None, wet=None):
        self.T = np.asarray(tris, float).reshape(-1, 3, 3) if tris is not None and len(tris) else np.zeros((0, 3, 3))
        self.terrain = terrain or (lambda x, y: L.height(np.asarray(x, float), np.asarray(y, float)))
        self.wet = wet
        T = self.T
        self.lo = T.min(1) if len(T) else np.zeros((0, 3)); self.hi = T.max(1) if len(T) else np.zeros((0, 3))
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]) if len(T) else np.zeros((0, 3))
        ln = np.linalg.norm(n, axis=1) if len(T) else np.zeros(0)
        self.nz = np.where(ln > 1e-9, n[:, 2] / np.maximum(ln, 1e-9), 0.0) if len(T) else np.zeros(0)
        self.grid = {}
        c = self.CELL
        for i in range(len(T)):
            for gx in range(int(math.floor(self.lo[i, 0] / c)), int(math.floor(self.hi[i, 0] / c)) + 1):
                for gy in range(int(math.floor(self.lo[i, 1] / c)), int(math.floor(self.hi[i, 1] / c)) + 1):
                    self.grid.setdefault((gx, gy), []).append(i)
        self.grid = {k: np.array(v, int) for k, v in self.grid.items()}

    def cand(self, x0, y0, x1, y1):
        c = self.CELL; out = []
        for gx in range(int(math.floor(x0 / c)), int(math.floor(x1 / c)) + 1):
            for gy in range(int(math.floor(y0 / c)), int(math.floor(y1 / c)) + 1):
                v = self.grid.get((gx, gy))
                if v is not None: out.append(v)
        return np.unique(np.concatenate(out)) if out else np.zeros(0, int)

    def mesh_hits(self, x, y):
        """[(z, nz)] of every world-mesh triangle over / under (x, y)"""
        idx = self.cand(x, y, x, y)
        if not len(idx): return []
        T = self.T[idx]
        a, b, c = T[:, 0], T[:, 1], T[:, 2]
        v0 = b[:, :2] - a[:, :2]; v1 = c[:, :2] - a[:, :2]; v2 = np.array([x, y]) - a[:, :2]
        d = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
        ok = np.abs(d) > 1e-9
        u = np.where(ok, (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / np.where(ok, d, 1), -1)
        v = np.where(ok, (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / np.where(ok, d, 1), -1)
        m = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        z = a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2])
        return [(float(zz), float(nn)) for zz, nn in zip(z[m], self.nz[idx][m])]

    def support(self, xs, ys, ztop):
        """per point: (z of the highest surface at or under ztop, its normal z, 'terrain' / 'mesh')"""
        tz = np.asarray(self.terrain(np.asarray(xs, float), np.asarray(ys, float)), float)
        out = []
        for x, y, t in zip(xs, ys, tz):
            best = (float(t), 1.0, 'terrain')
            for z, nz in self.mesh_hits(x, y):
                if z <= ztop + 0.01 and z > best[0] and abs(nz) > 0.05: best = (z, abs(nz), 'mesh')
            out.append(best)
        return out

    def box_hits(self, cx, cy, yaw, hx, hy, z0, z1, shrink=1.0):
        """does any world-mesh triangle pass through the box (centre, yaw deg, half extents, z range), shrunk by `shrink`?"""
        hx -= shrink; hy -= shrink; z0 += shrink; z1 -= shrink
        if hx <= 0 or hy <= 0 or z1 <= z0 or not len(self.T): return False
        r = math.hypot(hx, hy)
        idx = self.cand(cx - r, cy - r, cx + r, cy + r)
        if not len(idx): return False
        idx = idx[(self.hi[idx, 2] > z0) & (self.lo[idx, 2] < z1)]
        if not len(idx): return False
        a = math.radians(yaw); c, s = math.cos(a), math.sin(a)
        T = self.T[idx] - np.array([cx, cy, (z0 + z1) / 2.0])
        P = np.stack([T[..., 0] * c + T[..., 1] * s, -T[..., 0] * s + T[..., 1] * c, T[..., 2]], -1)     # box-local
        h = np.array([hx, hy, (z1 - z0) / 2.0])
        return bool(_tri_aabb(P, h).any())


def _tri_aabb(P, h):
    """SAT triangle (n, 3, 3) vs the AABB centred at 0 with half extents h -> (n,) bool"""
    v0, v1, v2 = P[:, 0], P[:, 1], P[:, 2]
    ok = np.ones(len(P), bool)
    for k in range(3):                       # the box's face normals
        mn = np.minimum(np.minimum(v0[:, k], v1[:, k]), v2[:, k]); mx = np.maximum(np.maximum(v0[:, k], v1[:, k]), v2[:, k])
        ok &= (mn <= h[k]) & (mx >= -h[k])
    e = [v1 - v0, v2 - v1, v0 - v2]
    n = np.cross(e[0], e[1])                 # the triangle's plane
    d = np.einsum('ij,ij->i', n, v0); rr = np.abs(n) @ h
    ok &= np.abs(d) <= rr
    for ei in e:                             # the 9 edge cross axes
        for k in range(3):
            ax = np.zeros_like(ei); u = np.eye(3)[k]
            ax = np.cross(np.broadcast_to(u, ei.shape), ei)
            p0 = np.einsum('ij,ij->i', ax, v0); p1 = np.einsum('ij,ij->i', ax, v1); p2 = np.einsum('ij,ij->i', ax, v2)
            r = np.abs(ax) @ h
            ok &= ~((np.minimum(np.minimum(p0, p1), p2) > r) | (np.maximum(np.maximum(p0, p1), p2) < -r))
    return ok


def terrain_from_W(W):
    """the terrain MESH height (W.T's tile grids, the vmap's quad split 'b': exact against the written triangles), else None"""
    T = getattr(W, 'T', None)
    if T is None or not hasattr(T, 'grid') or not getattr(T, 'tiles', None): return None
    cache = {}
    x0_, y0_ = min(k[0] for k in T.tiles), min(k[1] for k in T.tiles); t_ = T.tile

    def f(x, y):
        x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float)); out = L.height(x, y).astype(float)
        kx = np.floor((x - x0_) / t_) * t_ + x0_; ky = np.floor((y - y0_) / t_) * t_ + y0_
        for key in {(int(a), int(b)) for a, b in zip(kx, ky)}:
            if key not in T.tiles: continue
            if key not in cache: cache[key] = T.grid(*key)
            X, Y, Z = cache[key]; r = T.tiles[key]; n = X.shape[0] - 1
            m = (kx == key[0]) & (ky == key[1])
            fx = (x[m] - key[0]) / r; fy = (y[m] - key[1]) / r
            i = np.clip(np.floor(fx).astype(int), 0, n - 1); j = np.clip(np.floor(fy).astype(int), 0, n - 1); u = fx - i; v = fy - j
            h00, h10, h01, h11 = Z[i, j], Z[i + 1, j], Z[i, j + 1], Z[i + 1, j + 1]
            out[m] = np.where(u + v <= 1, h00 + u * (h10 - h00) + v * (h01 - h00), h11 + (1 - u) * (h01 - h11) + (1 - v) * (h10 - h11))
        return out
    return f


# ================================================================ the clusters (data)
def I(m, t=0.0, n=1.0, r=0.0, on=None, j=None, skin=None, solid=None, opt=False, dz=0.0, pitch=0.0, roll=0.0, tol=None):
    """an item in the face frame. Ground item: t = its centre along the face, n = the gap from the face to its back. on=k: it sits on
    item k, (t, n) = its offset from item k's centre. r: yaw relative to the face's outward normal (0: the model's +x points out).
    j: yaw jitter amplitude (deg; None = by kind). solid: None = by rule. opt: dropped alone when it does not fit"""
    return dict(m=m, t=t, n=n, r=r, on=on, j=j, skin=skin, solid=solid, opt=opt, dz=dz, pitch=pitch, roll=roll, tol=tol)


# recipes (functions of a mirror sign so a kit is reused mirrored, not copied)
def r_us_stack(s=1):
    """US ammunition against a wall: a rocket crate of ours with a long ammo box and a medium on it, an ammo crate with cans, jerry cans"""
    return [I('cw_e', 0, 1, 0, skin=SK_WOOD[1]), I('ab_l', 0, 46, 0, j=3, skin=SK_US[1], opt=True), I('ab_l', 66 * s, 1, 0, j=3, skin=SK_US[0]),
            I('ammo', -56 * s, 1, 90), I('can', on=3, t=-6 * s, r=90, j=10, opt=True), I('can', on=3, t=8 * s, r=90, j=10, opt=True),
            I('jerry', -84 * s, 1, 90, j=8), I('jerry', -96 * s, 1, 90, j=8, opt=True), I('ruck', 22 * s, 40, 200, j=25, opt=True)]

def r_lee(s=1):
    """bridge deck lee boxes: low, 24 deep at most, all within the wall's own length (the spec's span): the lane past its end is open.
    (r3m review: the long ammo box stood 72 u out into the lane, the ammo crate and jerry cans in the chicane's open half)"""
    return [I('ab_m', -8 * s, 1, 0, j=2, skin=SK_US[0]), I('jerry', 24 * s, 2, 90, j=6), I('jerry', 36 * s, 2, 90, j=6, opt=True)]

def r_lee2(s=1):
    return [I('ammo', 14 * s, 1, 90, j=3), I('jerry', -20 * s, 2, 90, j=6), I('jerry', -33 * s, 2, 90, j=6, opt=True)]


def r_cargo(s=1):
    """cargo dropped at a door / ramp: wooden crates, an ammo crate"""
    return [I('cw_b', 0, 1, 0, skin=SK_WOOD[2]), I('cw_c', 34 * s, 2, 4 * s, j=4, skin=SK_WOOD[0], opt=True), I('cw_e', 82 * s, 1, 90, skin=SK_WOOD[1]),
            I('ammo', -40 * s, 2, 90, j=5), I('can', on=3, t=2 * s, r=90, j=10, opt=True)]

def r_cargo_conex(s=1):
    """(r3m review) cargo at the conex door on the deck: low (<= 24 u) and inside the container's own width (the deck lane is open past it)"""
    return [I('cw_b', 0, 1, 0, j=3, skin=SK_WOOD[2]), I('cw_c', 34 * s, 2, 4 * s, j=4, skin=SK_WOOD[0], opt=True),
            I('ammo', -30 * s, 1, 0, j=4, opt=True)]


def r_dump(s=1):
    """a supply point: ground sheet, a tall crate flush, a rocket crate as the table with a lantern and an ammo box on it, a chair"""
    return [I('tarp', 6 * s, 2, 0, j=8), I('cw_d', 0, 1, 90, skin=SK_WOOD[1]), I('cw_e', 70 * s, 1, 0, skin=SK_WOOD[0]),
            I('lamp', 40 * s, 34, 0, opt=True), I('ab_m', 70 * s, 50, 0, j=4, skin=SK_US[1], opt=True),
            I('ab_s', -42 * s, 2, 0, j=6, skin=SK_US[2], opt=True), I('chair', -44 * s, 34, 160, j=12, opt=True)]

def r_bunker(s=1):
    """behind a sandbag wall: ammo crates of ours stacked, a long ammo box, a wooden crate, rucksacks. (r3m review: US kit only, the
    rocket crate is the NVA's; the long box lies along the wall, not 72 u out from it)"""
    return [I('ab_l', 0, 1, 0, skin=SK_US[0]), I('cw_e', 64 * s, 1, 0, skin=SK_WOOD[0]), I('ab_l', 64 * s, 48, 0, j=3, skin=SK_US[1], opt=True),
            I('ammo', -44 * s, 1, 90), I('ammo', on=3, t=2 * s, r=90, j=5), I('ruck', -74 * s, 2, 180, j=20), I('ruck', -92 * s, 4, 160, j=20, opt=True),
            I('ruck', 34 * s, 40, 200, j=20, opt=True)]

def r_m2(s=1):
    """an M2 nest's ammo: the metal chest, cans, a toolbox"""
    return [I('mab', 0, 1, 90, dz=7.1), I('can', 30 * s, 1, 90, j=10), I('can', on=1, t=1 * s, r=90, j=10), I('can', 42 * s, 1, 90, j=10, opt=True),
            I('tool', -32 * s, 2, 90, j=8, opt=True)]


def r_fuel(s=1):
    """a fuel point: three OD fuel drums standing together, jerry cans in a row, an open toolbox, a cable reel. (r3m review: the stock
    barrel_kit_01 renders as a pale wooden cask under World.prop's white rendercolor: our OD drums instead)"""
    return [I('drum_od', -13 * s, 1, 0, j=10), I('drum_od', 13 * s, 1, 0, j=10), I('drum_od', 0, 25, 0, j=10, opt=True),
            I('jerry', 50 * s, 2, 90, j=6), I('jerry', 61 * s, 2, 90, j=6), I('jerry', 72 * s, 2, 90, j=6, opt=True),
            I('tool_o', -54 * s, 6, 80, j=8, opt=True), I('spool', 56 * s, 34, 0, j=20, opt=True)]

def r_french(s=1):
    """old French stores against the bunker wall: wooden crates (dusty), rusted drums, a broken pallet, wood-skin ammo boxes"""
    return [I('cw_d', 0, 1, 90, skin=SK_WOOD[1]), I('cw_a', -2 * s, 46, 3, j=3, skin=SK_WOOD[1], opt=True), I('drum', 58 * s, 1, 0, j=12, skin=SK_DRUM[0]),
            I('drum', 88 * s, 2, 0, j=12, skin=SK_DRUM[0], opt=True), I('ab_l', -66 * s, 1, 0, skin='wood'), I('ab_m', -66 * s, 27, 0, j=4, skin='wood', opt=True),
            I('pal_b', 20 * s, 80, 90, j=6, opt=True)]

def r_nva_pit(s=1):
    """a DShK nest's ready supplies: NVA ammo cases on a sheet, the open one, a rucksack, a water jar"""
    return [I('tarp_s', 0, 2, 90, j=6), I('nva', -10 * s, 1, 90, j=3), I('nva', on=1, t=3 * s, r=90, j=4), I('nva_o', 30 * s, 1, 90, j=4, opt=True),
            I('ruck', -50 * s, 4, 200, j=20, opt=True),
            I('jar', 66 * s, 2, 0, j=20, opt=True, solid='0')]     # (r3m review) solid, the jar on the north dike lengthened T's walk to A by 66 u


def r_pf_post(s=1):
    """ARVN PF post kit against the flag crate: low sacks, ammo boxes, cans, a rucksack, a jerry can (all under 30 u: kit station)"""
    return [I('sacks2', 0, 1, 0, j=4), I('ab_m', 44 * s, 2, 0, skin=SK_US[1], opt=True), I('can', 44 * s, 30, 90, j=12, opt=True),
            I('ruck', -30 * s, 3, 180, j=20, opt=True), I('jerry', 64 * s, 2, 90, j=6, opt=True)]


def r_pf_small(s=1):
    """(r3m review) the PF post's ready kit beside the ammo crate on the flag island (the island is 85 u of dry ground round the pole)"""
    return [I('ab_m', 0, 1, 0, j=3, skin=SK_US[1]), I('jerry', 32 * s, 2, 90, j=6, opt=True), I('can', -24 * s, 2, 90, j=10, opt=True),
            I('ruck', 6 * s, 28, 200, j=20, opt=True)]


def r_us_kit(s=1):
    """(r3m review) US kit at the flag's kit crate (the capture point itself): ammo boxes, ammo crates, jerry cans, a rucksack. All under
    30 u (kit station)"""
    return [I('ab_m', 0, 1, 0, j=2, skin=SK_US[0]), I('ammo', -40 * s, 1, 90, j=3), I('ammo', on=1, t=2 * s, r=90, j=5, opt=True),
            I('jerry', 36 * s, 2, 90, j=6), I('jerry', 48 * s, 2, 90, j=6, opt=True), I('ruck', -70 * s, 4, 200, j=20, opt=True),
            I('ab_s', 4 * s, 30, 0, j=8, skin=SK_US[2], opt=True)]


def r_vc_kit(s=1):
    """(r3m review) VC kit at the village flag's kit crate: an NVA case with a lantern-free top, sacks, a rucksack, a bowl (all low)"""
    return [I('nva', 0, 1, 0, j=3), I('sacks2', 58 * s, 1, 0, j=4, opt=True), I('ruck', -34 * s, 3, 200, j=20, opt=True),
            I('sack', 0, 36, 90, j=10, opt=True), I('bowl', -40 * s, 30, 0, j=30, opt=True)]

def r_threshing(s=1):
    """the threshing floor's harvest: sacks laid in a row, baskets, an upright sack"""
    return [I('sack', 0, 2, 90, j=8), I('sack', 30 * s, 2, 90, j=8), I('rice', -38 * s, 2, 0, j=20, opt=True), I('det1', 64 * s, 2, 0, j=8, opt=True)]

def r_rice_store(s=1):
    """the harvest under the eaves: a sack stack, two upright sacks, a basket (non-solid under the eaves)"""
    return [I('sacks1', 0, 1, 0, j=4), I('det1', 40 * s, 2, 0, j=8), I('det2', 72 * s, 3, 20, j=8, opt=True), I('rice', -46 * s, 3, 0, j=20, opt=True)]


def r_rice_store2(s=1):
    return [I('sacks2', 0, 1, 0, j=4), I('sack', 0, 30, 90, j=8, opt=True), I('det2', 42 * s, 2, 0, j=8), I('jar', -52 * s, 3, 0, j=20, opt=True),
            I('rice', 82 * s, 4, 0, j=20, opt=True)]

# gen 10 (check_world 11 O2): the stock ancient_crate_assembly_100x100_01 is open on top (its crates' insides are single-sided): at C1
# 94.5 % of what an eye at (-40, 2984, 317) saw of it was back faces (~8,300 px at 1080p, the worst open-face case of gen 9). The cache
# is a closed stack instead: crate_wooden_01_d flush with a crate_wooden_01_b on it (the other items as before). MV_DRESS_ASM_C=0: the
# assembly, as before. (r_tail at E3 keeps it: low, under the C-123's wing, with no eye over it in gen 9's check 11)
ASM_C = os.environ.get('MV_DRESS_ASM_C', '1') != '0'


def r_vc_cache(s=1):
    """weapons cache behind a wall: a crate block flush, a cloth-covered crate beside it, an open NVA case, baskets"""
    head = [I('cw_d', 0, 1, 0, j=2, skin=SK_WOOD[1])] if ASM_C else [I('asm', 0, 1, 0, j=2, skin='painted_wood_wet')]
    tail = [I('cw_b', on=0, t=-12 * s, n=0, r=0, j=6, skin=SK_WOOD[0], opt=True)] if ASM_C else []
    return head + [I('cloth', 82 * s, 1, 0, j=3, dz=-5.3, opt=True), I('nva_o', -70 * s, 2, 90, j=5, opt=True),
                   I('rice', 4 * s, 58, 0, j=20, opt=True), I('nva', 50 * s, 56, 90, j=5, opt=True)] + tail


def r_porters(s=1):
    return [I('cart', 0, 1, 90, j=4), I('cw_e', 62 * s, 1, 90, skin=SK_WOOD[0]), I('nva', 62 * s, 46, 90, j=4, opt=True),
            I('sacks2', -60 * s, 1, 0, j=4, opt=True), I('ruck', 30 * s, 40, 180, j=20, opt=True)]

def r_sleep(s=1):
    """a sleeping place: a ground sheet, packs (the stock bedroll is a centred model that check_world 2 reads as floating), a lantern, a bowl, an NVA case as a table"""
    return [I('tarp', 0, 2, 0, j=6), I('ruck', -14 * s, 6, 200, j=20), I('ruck', 12 * s, 8, 160, j=20, opt=True), I('nva', 46 * s, 1, 90, j=4),
            I('lamp', on=3, t=0, n=4), I('bowl', -40 * s, 10, 0, j=30, opt=True)]


def r_road_drop(s=1):
    return [I('cw_a', 0, 1, 0, j=3, skin=SK_WOOD[0]), I('ammo', 40 * s, 2, 90, j=5), I('ab_s', on=1, t=1 * s, r=0, j=8, skin='wood', opt=True),
            I('cw_c', -36 * s, 2, 90, j=5, skin=SK_WOOD[1], opt=True)]

def r_spill(s=1):
    """cargo spilled from the C-123's ramp: pallets (one broken), an inferno crate, a crate_d, an ammo box thrown clear"""
    return [I('inf1', 0, 2, 0, j=4), I('pal', 86 * s, 2, 0, j=8, opt=True), I('pal_b', 76 * s, 80, 0, j=15, opt=True),
            I('cw_d', -72 * s, 1, 90, j=4, skin=SK_WOOD[2]), I('cw_b', -72 * s, 52, 0, j=5, skin=SK_WOOD[0], opt=True), I('ab_l', 66 * s, 64, 20, j=20, skin=SK_US[1], opt=True)]

def r_salvage(s=1):
    """the fuselage's side: tall slatted crates flush, drums (OD), one crate on its side"""
    return [I('inf2', 0, 1, 0, j=3), I('cs02', 92 * s, 1, 0, j=3, opt=True), I('drum_od', -54 * s, 2, 0, j=12), I('drum_od', -80 * s, 3, 0, j=12),
            I('drum_od', -66 * s, 28, 0, j=12, opt=True), I('ammo', 48 * s, 52, 70, j=10, opt=True)]


def r_tail(s=1):
    return [I('asm', 0, 1, 0, j=2, skin='bare_wood_wet'), I('tool_o', 70 * s, 4, 90, j=10, opt=True),
            I('spool', -66 * s, 6, 0, j=20, opt=True), I('cw_b', 68 * s, 40, 0, j=6, skin=SK_WOOD[1], opt=True)]

def r_ammo_dump(s=1):
    """the LZ ammo dump inside the sandbag arc: sheet, rocket crates with ammo boxes on them, our ammo crates stacked, cans, radio, rucksacks"""
    return [I('tarp', 10 * s, 2, 0, j=6), I('cw_e', 0, 1, 0, skin=SK_WOOD[1]), I('ab_s', -20 * s, 50, 0, j=6, skin=SK_US[1], opt=True),
            I('ab_l', 0, 50, 0, j=3, skin=SK_US[2], opt=True), I('ammo', 64 * s, 1, 90), I('ammo', on=4, t=2 * s, r=90, j=5),
            I('can', on=5, t=-4 * s, r=90, j=10, opt=True), I('ammo', 64 * s, 22, 90, j=5, opt=True), I('radio', -62 * s, 3, 0, j=20, opt=True),
            I('ruck', -78 * s, 6, 200, j=20, opt=True), I('ab_s', 30 * s, 40, 0, j=8, skin=SK_US[0], opt=True)]

def r_gunpit(s=1):
    return [I('can', 0, 1, 90, j=10), I('can', 12 * s, 1, 90, j=10), I('can', on=0, t=6 * s, r=90, j=10, opt=True), I('jerry', -22 * s, 2, 90, j=8),
            I('jerry', -34 * s, 2, 90, j=8, opt=True), I('ruck', 34 * s, 4, 200, j=20, opt=True)]


def r_nva_rice(s=1):
    return [I('sacks2', 0, 1, 0, j=4), I('rice', 54 * s, 3, 0, j=20), I('rice', -56 * s, 3, 0, j=20, opt=True),
            I('nva', 20 * s, 34, 90, j=6, opt=True)]

def r_nva_cover(s=1):
    return [I('cloth', 0, 1, 0, j=3, dz=-5.3), I('nva', 66 * s, 1, 90, j=4), I('nva', on=1, t=2 * s, r=90, j=4), I('rocket', -68 * s, 1, 90, j=4, opt=True)]


def r_pf_kit(s=1):
    """(round 5) the ARVN PF post's kit inside flag A's capture zone: a medium ammo box against a haystack / jar / basket, its PRC-25
    (the mast's set), a jerry can, cans, a rucksack and the post's lantern. Every item under 30 u but the radio (46 u, thin, non-solid); all non-solid (no new solid in the capture zone: no gameplay change)"""
    return [I('ab_m', 0, 1, 0, j=3, skin=SK_US[1], solid='0'), I('radio', 30 * s, 3, 0, j=20, opt=True), I('jerry', -30 * s, 2, 90, j=6, opt=True),
            I('can', 50 * s, 2, 90, j=10, opt=True), I('ruck', -4 * s, 28, 200, j=20, opt=True), I('lamp', 44 * s, 18, 0, j=10, opt=True)]


def r_lamp(s=1):
    """(round 5, R8b) a post's lantern on the ground against its wall / crate (it gets the warm light)"""
    return [I('lamp', 0, 3, 0, j=10)]


# SITES: cluster = dict(id, flag (nearest flag letter, for shadows), anchor (model name, hint x, y, search r), facing (deg, wanted outward
# normal), alts (more facings to try), u (start along the face from its centre), slide, items, deck (sit on the bridge deck),
# eaves (non-solid items may stand under the anchor's roof overhang), kit (beside a kit station: nothing over 30 u))
SITES = [
    # ---- A Paddies: the PF post against the flag crate (kit station: low items), the DShK nest's supplies behind the gun, the farm store
    # (r3m review) A1 against the flag's kit crate as the design has it (it was moved onto a haystack and dropped: paddy / flag)
    dict(id='A1', flag='a', anchor=('supply_crate', -2710, -1523, 40), facing=90, alts=(180, 0), u=0, slide=32, items=r_pf_post(1), kit=True, flag_r=KIT_FLAG_R),
    dict(id='A2', flag='a', anchor=('haystack', -2562, -1731, 40), facing=-60, alts=(30, 210, 120), u=0, slide=40, items=r_threshing(1), flag_r=KIT_FLAG_R),
    dict(id='A3', flag='a', anchor=('sandbag_a118_h1', -2686, -792, 40) if 'dshk' in MOD.OURS else ('sandbag_cover', -2650, -841, 60), facing=130, alts=(40, 220), u=0, slide=48, items=r_nva_pit(1)),
    dict(id='A4', flag='a', anchor=('hooch_b', -2440, -2263, 60), facing=125, alts=(35, 215), u=-20, slide=56, items=r_rice_store(1), eaves=True),
    dict(id='A5', flag='a', anchor=('hooch_a', -2780, -2283, 60), facing=-45, alts=(45, 135, 225), u=0, slide=64, items=r_rice_store2(-1), eaves=True),
    dict(id='A6', flag='a', anchor=('hooch_c', -2600, -2480, 160), facing=90, alts=(0, 180, -90), u=0, slide=64, items=r_rice_store(1), eaves=True),
    # ---- B Bridge: deck lee boxes (deck walls at x +-35), conex door cargo, the south-bank supply point, bunker line, M2s, fuel point,
    # the French bunker as the old store
    dict(id='B1a', span=6, flag='b', anchor=('sandbag_w_h4', -35, -403, 30), facing=90, alts=(-90,), u=0, slide=16, items=r_lee(1), deck=True),
    dict(id='B1b', span=6, flag='b', anchor=('sandbag_w_h4', 35, -253, 30), facing=90, alts=(-90,), u=0, slide=16, items=r_lee2(-1), deck=True),
    dict(id='B1c', span=6, flag='b', anchor=('sandbag_w_h4', -35, 317, 30), facing=-90, alts=(90,), u=0, slide=16, items=r_lee2(1), deck=True),
    dict(id='B1d', span=6, flag='b', anchor=('sandbag_w_h4', 35, 497, 30), facing=-90, alts=(90,), u=0, slide=16, items=r_lee(-1), deck=True),
    dict(id='B2', span=6, flag='b', anchor=('conex', -30, 177, 30), facing=90, alts=(), u=0, slide=24, items=r_cargo_conex(1), deck=True),
    dict(id='B3', flag='b', anchor=('aid_post', 227, -163, 40), facing=217, alts=(120, 30, -60), u=0, slide=40, items=r_dump(1)),
    dict(id='B4a', flag='b', anchor=('sandbag_w_h4', 218, 581, 30), facing=90, alts=(-90,), u=0, slide=40, items=r_bunker(1)),
    dict(id='B4b', flag='b', anchor=('sandbag_w_h4', -218, 581, 30), facing=90, alts=(-90,), u=0, slide=40, items=r_bunker(-1)),
    dict(id='B5a', flag='b', anchor=('sandbag_cover', -352, 490, 40), facing=240, alts=(330, 150), u=0, slide=40, items=r_m2(1), road_pad=14),
    dict(id='B5b', flag='b', anchor=('sandbag_cover', -329, -422, 40), facing=140, alts=(50, 230), u=0, slide=40, items=r_m2(-1), road_pad=14),
    dict(id='B6', flag='b', anchor=('french_bunker', -300, -683, 40), facing=90, alts=(0, 180), u=40, slide=64, items=r_french(1)),
    dict(id='B7', flag='b', anchor=('m113', -294, 853, 120), facing=-60, alts=(120, 30, 210), u=0, slide=56, items=r_fuel(1)),
    # ---- C Village: the cache behind the school, the rice store at the east hooch, the porters' cache, a sleeping place, a road drop
    dict(id='C1', flag='c', anchor=('school', -152, 2857, 60), facing=72, alts=(162, -18), u=0, slide=96, items=r_vc_cache(1)),
    dict(id='C2', flag='c', anchor=('hooch_a', 117, 2569, 60), facing=-150, alts=(-60, 120), u=0, slide=64, items=r_rice_store(-1), eaves=True),
    dict(id='C3', flag='c', anchor=('hooch_b', -698, 2046, 60), facing=-30, alts=(60, 150), u=0, slide=64, items=r_porters(1), eaves=True),
    dict(id='C4', flag='c', anchor=('hooch_a', -484, 2900, 60), facing=-30, alts=(60, 150), u=0, slide=64, items=r_sleep(1), eaves=True),
    dict(id='C5', flag='c', anchor=('hooch_b', 389, 2398, 60), facing=150, alts=(60, -120), u=0, slide=64, items=r_road_drop(1), eaves=True),
    dict(id='C6', flag='c', anchor=('hooch_a', -785, 2769, 60), facing=-20, alts=(70, 160), u=0, slide=64, items=r_rice_store2(1), eaves=True),
    # (r3m review) the kit crates of C and E: the capture points themselves had no military kit
    dict(id='C7', flag='c', anchor=('supply_crate', -260, 2590, 40), facing=120, alts=(30, -60, 210), u=0, slide=32, items=r_vc_kit(1), kit=True, flag_r=KIT_FLAG_R),
    # ---- E Crash: the C-123's three sides, the ammo dump in the south arc, the east gun pit
    dict(id='E1', flag='e', anchor=('c123_fuselage', 780, -1920, 60), facing=198, alts=(), u=-160, slide=120, items=r_spill(1)),
    dict(id='E2', flag='e', anchor=('c123_fuselage', 780, -1920, 60), facing=108, alts=(), u=60, slide=160, items=r_salvage(1)),
    dict(id='E3', flag='e', anchor=('c123_fuselage', 780, -1920, 60), facing=18, alts=(), u=40, slide=100, items=r_tail(1)),
    dict(id='E4', flag='e', anchor=('sandbag_a118_h2', 457, -2716, 40), facing=-28, alts=(62, 152, 242), u=0, slide=40, items=r_ammo_dump(1)),
    dict(id='E5', flag='e', anchor=('sandbag_a118_h2', 680, -2511, 40), facing=-54, alts=(126,), u=0, slide=32, items=r_gunpit(1)),
    dict(id='E7', flag='e', anchor=('supply_crate', 490, -2630, 40), facing=-30, alts=(-120, 60, 150), u=0, slide=32, items=r_us_kit(1), kit=True, flag_r=KIT_FLAG_R),
    dict(id='E6', flag='e', anchor=('sandbag_a118_h2', 305, -2753, 40), facing=-55, alts=(125,), u=0, slide=56, items=r_bunker(1)),
    # ---- T camp: two rice stores, a covered cache
    dict(id='T1', flag=None, anchor=('camp_hut', -4264, 3123, 60), facing=60, alts=(150, -30), u=0, slide=80, items=r_nva_rice(1), eaves=True),
    dict(id='T2', flag=None, anchor=('hooch_a', -3990, 3500, 60), facing=0, alts=(90, -90), u=0, slide=64, items=r_nva_rice(-1), eaves=True),
    dict(id='T3', flag=None, anchor=('camp_hut', -4264, 3123, 60), facing=-120, alts=(150, -30), u=0, slide=80, items=r_nva_cover(1)),
]
# ---- round 5, appended after the round-4 list so its clusters keep their jitter draws (the rng runs in this order)
# flag A: A1 (the flag's kit crate) has no room on the island (pole keep-out, cloth line, rice baskets, a 25-deg bank); the PF post's kit
# goes against the nearest solid things inside the capture zone instead: the two island haystacks, the water jar, the rice baskets.
# One of the group is placed (the first that fits). kit=True: low items only (under 30 u, the radio excepted past 75 u of the crate)
_AKIT = [dict(id='A7' + 'abcde'[k], group='A7', flag='a', anchor=an, facing=fa, alts=al, u=0, slide=40, items=r_pf_kit(sg), kit=True, flag_r=KIT_FLAG_R, light=True)
         for k, (an, fa, al, sg) in enumerate([(('haystack', -2782, -1643, 40), 0, (90, -90, 180), 1), (('haystack', -2562, -1731, 40), 0, (90, -90, 180), -1),
                                               (('water_jar', -2711, -1724, 30), 90, (0, 180, -90), 1), (('rice_basket', -2617, -1503, 30), 90, (0, 180, -90), 1),
                                               (('rice_basket', -2552, -1536, 30), 0, (90, -90, 180), -1)])]
# R8b: the US posts' lanterns (one each, light=True); C4's sleeping-place lantern (VC) is lit too
_LAMPS = [dict(id='LB4', flag='b', anchor=('sandbag_w_h4', 218, 581, 30), facing=-90, alts=(90,), u=0, slide=56, items=r_lamp(1), light=True),
          dict(id='LB2', span=6, flag='b', anchor=('conex', -30, 177, 30), facing=90, alts=(), u=40, slide=24, items=r_lamp(1), deck=True, light=True),
          dict(id='LE4', flag='e', anchor=('sandbag_a118_h2', 457, -2716, 40), facing=-28, alts=(62, 152, 242), u=0, slide=64, items=r_lamp(1), light=True),
          dict(id='LE7', flag='e', anchor=('supply_crate', 490, -2630, 40), facing=150, alts=(60, -120, -30), u=0, slide=32, items=r_lamp(1), kit=True, flag_r=KIT_FLAG_R, light=True)]
SITES_R5 = (_AKIT if R5_AKIT else []) + (_LAMPS if R5_LAMPS else [])
LIGHT_IDS = ('C4',)          # round-4 clusters whose lantern is lit as well

# ---- R8a cables: ends = (model, hint x, hint y, search r) of a registered footprint, or '@name' (a marker / a placed cluster item).
# Field wire (WD-1) lies on the ground from end to end (a few units of wander, round anything standing in its way); every cable keeps
# out of 8-96 u over any walk surface (cable_clear). They lead from the radios / antennas to the CPs and the flags' kit.
CABLES = [
    # firebase: the FDC bunker (the TOC) to the antenna, the radio station, the two gun pits; the radio station to the PRC-25 and the tent
    dict(id='F1', a=('guard_tower', 3472, -3776, 100), b=('antenna_mast', 3217, -3291, 80)),      # (map join) the tower's: from the FDC the spawn screen stands in its way
    dict(id='F2', a=('fdc_bunker', 3860, -2840, 80), b=('comm_station', 3708, -2560, 80)),
    dict(id='F3', a=('comm_station', 3708, -2560, 80), b=('radio_prc25', 3585, -2298, 80)),
    dict(id='F4', a=('fdc_bunker', 3860, -2840, 80), b=('howitzer_m102' if 'howitzer' in MOD.OURS else 'm101', 3301, -2869, 80)),
    dict(id='F5', a=('fdc_bunker', 3860, -2840, 80), b=('howitzer_m102' if 'howitzer' in MOD.OURS else 'm101', 3803, -3512, 80)),
    dict(id='F6', a=('comm_station', 3708, -2560, 80), b=('gp_tent', 3440, -2300, 120)),
    # NVA camp: the radio station to the command hut and the hooch
    dict(id='T1', a=('comm_station', -4234, 3313, 80), b=('camp_hut', -4264, 3123, 80)),
    dict(id='T2', a=('comm_station', -4234, 3313, 80), b=('hooch_a', -3990, 3500, 80)),
    # B: the signal pole to the south M2 nest and the old French bunker (the post's CP); the conex to the flag's kit crate on the deck;
    # the north M2 nest to the bunker line
    dict(id='B1', a=('@pole_b',), b=('sandbag_cover', -329, -422, 60)),
    dict(id='B2', a=('@pole_b',), b=('french_bunker', -300, -683, 80)),
    dict(id='B3', a=('conex', -30, 177, 40), b=('supply_crate', -34, -63, 40), deck=True),
    dict(id='B4', a=('sandbag_cover', -352, 490, 60), b=('sandbag_w_h4', -218, 581, 40)),
    # A: the PF post's mast to its radio and to the flag's kit crate
    dict(id='A1', a=('@mast_a',), b=('@radio_A7',)),
    dict(id='A2', a=('@mast_a',), b=('supply_crate', -2710, -1523, 40)),
    # E: the recovery team's net: the LZ kit crate to the gun pit and to the fuselage (their CP in the wreck)
    dict(id='E1', a=('supply_crate', 490, -2630, 40), b=('sandbag_a118_h2', 680, -2511, 40)),
    dict(id='E2', a=('supply_crate', 490, -2630, 40), b=('c123_fuselage', 780, -1920, 80)),
]
# (r5b review) cable_kit_01 / antenna_kit_01 are pale grey ATLASES (mean albedo 171 / 150, tint 1, no F_PAINT_VERTEX_COLORS: Valve's
# models tint them per prop); on a tube whose v runs the whole atlas every 64 u they draw light grey, striped with the atlas's
# connectors / labels (what the preview showed). crane_wires (de_nuke) is a dark brown-black tiling wire, its streaks along v = along
# the tube: WD-1 black for the wire, a dark mast that reads as a silhouette against the sky. MV_MIL_DARKWIRE=0: the atlases back
R5_DARKWIRE = os.environ.get('MV_MIL_DARKWIRE', '1') != '0'
DARK_WIRE_MAT = 'materials/models/props/de_nuke/crane_wires.vmat'     # stock, csgo_vertexlitgeneric, 64 x 256, mean 43/35/34
CABLE_MAT = DARK_WIRE_MAT if R5_DARKWIRE else 'models/generic/cable_kit_01/cable_kit_01.vmat'
MAST_MAT = DARK_WIRE_MAT if R5_DARKWIRE else 'models/generic/antenna_kit_01/antenna_kit_01.vmat'
WIRE_R, GUY_R, HANGER_R = 0.75, 0.45, 0.6
WIRE_LIFT, WIRE_STEP = 0.5, 12.0
CLEAR_LO, CLEAR_HI = 8.0, 96.0           # PLAN_R5 R8a: no cable point 8-96 u over a walk surface
WIRE_MAX = 900.0
# ---- R9 markers
MAST_H, MAST_R0, MAST_R1 = 600.0, 2.4, 1.2        # (playtest 10, "too high up ... bringing the entire prop down 100 units or so": 700 -> 600)
MAST_STAY = 0.22        # A: an RC-292 on a sectional mast out of a haystack, guyed to the solid tops round it
MAST_GUY_H, MAST_GUY_MIN_TOP = 0.677, 80.0
POLE_SC = float(os.environ.get('MV_POLE_SC', '0.46'))     # (25 Dec, skink52: 'the telegraph poles are comically large, much more low-key') 1.3 -> 0.46: 5.5 m over the ground, 17 cm thick, a 1.5 m arm
POLE_WIRE_Y, POLE_WIRE_Z = (-57.5, 35.0, 57.5), 443.5     # the insulators of telephone_pole001 the three wires lie on (model units; it has four)
TELE_R, TELE_SAG = 0.28, 0.022                             # a wire 1.4 cm thick; its sag, of the span: 14 u over the river
#                                    # B: a wooden signal pole (French telegraph line) with a hanging lantern, in a sandbag wall
SNAG_SC_MAX, SNAG_SINK, SNAG_GAIN = 2.3, 50.0, 150.0   # C: a dead host tree out of a strangler banyan (its trunk inside the banyan's)
WING_PITCH = (74.0, 78.0, 82.0, 70.0, 85.0)       # E: a torn C-123 wing standing on its root in the burnt engine
WING_LEAN = os.environ.get('MV_WING_LEAN', '1') != '0'      # (pt9) it leans on the ruined wall instead: wing_lean(). 0: upright as before
WING_LOW = 72.0                                   # its part under a player's height stands inside the engine's box


# ================================================================ the builder
def _kind_jitter(m):
    if m in ('sack', 'sacks1', 'sacks2', 'det1', 'det2', 'rice', 'jar', 'drum', 'drum_b', 'barrel', 'drum_od', 'drum_rust', 'ruck', 'bag', 'bowl', 'vase', 'vase3'): return 8.0
    if m in ('tarp', 'tarp_s'): return 6.0
    return 3.0


def _rect_extent(lo, hi, ang):
    """extent of the model's plan rectangle turned by ang (rad) along x and y: (xmin, xmax, ymin, ymax)"""
    c, s = math.cos(ang), math.sin(ang)
    xs = [c * x - s * y for x in (lo[0], hi[0]) for y in (lo[1], hi[1])]
    ys = [s * x + c * y for x in (lo[0], hi[0]) for y in (lo[1], hi[1])]
    return min(xs), max(xs), min(ys), max(ys)


def _rect_pts(cx, cy, yaw, hx, hy, inset=2.0):
    a = math.radians(yaw); c, s = math.cos(a), math.sin(a)
    hx = max(hx - inset, 0.5); hy = max(hy - inset, 0.5)
    pts = [(0.0, 0.0)] + [(sx * hx, sy * hy) for sx in (-1, 1) for sy in (-1, 1)] + [(sx * hx, 0.0) for sx in (-1, 1)] + [(0.0, sy * hy) for sy in (-1, 1)]
    return [(cx + c * u - s * v, cy + s * u + c * v) for u, v in pts]


def _rect_dist(px, py, cx, cy, yaw, hx, hy):
    """distance from a point to an oriented rectangle (0 inside)"""
    a = math.radians(yaw); c, s = math.cos(a), math.sin(a)
    dx, dy = px - cx, py - cy
    u, v = dx * c + dy * s, -dx * s + dy * c
    return math.hypot(max(abs(u) - hx, 0.0), max(abs(v) - hy, 0.0))


def _seg_rect_dist(a, b, cx, cy, yaw, hx, hy, n=12):
    return min(_rect_dist(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, cx, cy, yaw, hx, hy) for k in range(n + 1))


class Builder:
    def __init__(self, W, geo=None, verbose=False):
        self.W = W; self.verbose = verbose
        self.rng = np.random.RandomState(7317)
        self.geo = geo or self._geo_from_W()
        self.stats = dict(clusters=0, dropped=[], props=0, tris=0, solid=0, by_site={}, notes=[])
        self.placed = []; self.attempts = {}; self.lights = []
        self._keepouts()
        self.detail = self._detail_fps()

    # ---- geometry from the World
    def _geo_from_W(self):
        W = self.W
        boxes = [(a['anchor'][1], a['anchor'][2]) for a in SITES]
        tris = []
        for t in getattr(W, 'view_solids', []) or []:
            t = np.asarray(t, float).reshape(-1, 3, 3)
            if not len(t): continue
            cxy = t[:, :, :2].mean(1)
            keep = np.zeros(len(t), bool)
            for (x, y) in boxes: keep |= (np.abs(cxy[:, 0] - x) < 900.0) & (np.abs(cxy[:, 1] - y) < 900.0)
            if keep.any(): tris.append(t[keep])
        return Geo(np.concatenate(tris) if tris else None, terrain_from_W(W))

    # ---- keep-outs
    def _keepouts(self):
        W = self.W; S_ = getattr(W, 'sites', {}) or {}
        self.poles = []
        fp = S_.get('flagpole') or {}
        for l, _, c in L.FLAGS:
            if l in fp: self.poles.append(tuple(fp[l]))
            else: self.poles.append((c[0], c[1], 0.0, 0.0))
        disc = []                                                  # (x, y, r)
        for l, _, c in L.FLAGS:
            for p in L.flag_spawns(l): disc.append((p[0], p[1], SPAWN_R))
        for plan in (L.firebase(), L.camp()):
            for p in plan['spawns']: disc.append((p[0], p[1], SPAWN_R))
        for p in L.TUNNEL_PORTALS: disc.append((p[0], p[1], PORTAL_R))
        for r_ in getattr(W, 'rotors', []) or []: disc.append((r_[0], r_[1], r_[2] + ROTOR_PAD))
        self.segs = []
        for l, v in (S_.get('aid') or {}).items():
            pr = v.get('prompt'); cr = v.get('crate') or v.get('pos')
            if pr: disc.append((pr[0], pr[1], AID_R))
            if pr and cr: self.segs.append(((pr[0], pr[1]), (cr[0], cr[1]), 30.0))
        for m in S_.get('mounts') or []:
            st = m.get('seat')
            if st: disc.append((st[0], st[1], SEAT_R))
        for k in ('ct', 't'):
            for q in (S_.get('racks') or {}).get(k, []) or []: disc.append((q[0], q[1], SEAT_R))
        self.disc = disc
        self.rects = []                                            # (cx, cy, yaw deg, hx, hy): oriented keep-out boxes
        if R6B_BUNKER:
            x0, x1, y0, y1 = BUNKER_PASS
            for f in getattr(W.PL, 'items', []):
                if not f.get('model', '').endswith('/french_bunker.vmdl'): continue
                lo, hi = W.PL.bounds(f['model'])
                a = f['a']; c_, s_ = math.cos(a), math.sin(a)
                # the footprint centre is the bounds centre: back to the model origin, then the passage box's centre
                mx, my = (lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0
                ox = f['c'][0] - (c_ * mx - s_ * my); oy = f['c'][1] - (s_ * mx + c_ * my)
                px, py = (x0 + x1) / 2.0, (y0 + y1) / 2.0
                self.rects.append((ox + c_ * px - s_ * py, oy + s_ * px + c_ * py, math.degrees(a), (x1 - x0) / 2.0, (y1 - y0) / 2.0))
        self.kits = [(v[0], v[1]) for k, v in (S_.get('kit') or {}).items()]
        # (round 5, R8b) where no light may go: the base spawn rooms (their readability), the flag spawns
        self.base_spawns = [(p[0], p[1]) for plan in (L.firebase(), L.camp()) for p in plan['spawns']]
        self.flag_spawn_pts = [(p[0], p[1]) for l, _, c in L.FLAGS for p in L.flag_spawns(l)]

    def _light_ok(self, x, y):
        if len(self.lights) >= LIGHT_MAX - 1: return False          # one is kept for the B signal lamp
        if any(math.hypot(x - a, y - b) < LIGHT_SPAWN_R for a, b in self.base_spawns): return False
        if any(math.hypot(x - a, y - b) < LIGHT_FLAGSPAWN_R for a, b in self.flag_spawn_pts): return False
        return True

    def _keep_ok(self, cx, cy, yaw, hx, hy, deck=False, kit_ok=False, h=0.0, road_pad=ROAD_PAD, flag_r=FLAG_R0):
        """the item's plan rectangle against every keep-out -> None or the reason"""
        pts = _rect_pts(cx, cy, yaw, hx, hy, inset=0.0)
        xs = np.array([p[0] for p in pts]); ys = np.array([p[1] for p in pts])
        if not deck:
            rd, hw = L.road_dist(xs, ys)
            if (rd < hw + road_pad).any(): return 'road'
            if (L.water_dist(xs, ys) < L.RIVER_HW + 24.0).any(): return 'river'
            if L.in_paddies(xs, ys).any():
                fa = L.FLAGS[0][2]
                if not all(math.hypot(x - fa[0], y - fa[1]) < 205.0 for x, y in zip(xs, ys)): return 'paddy'
        for (px, py, pz, pyaw) in self.poles:
            if _rect_dist(px, py, cx, cy, yaw, hx, hy) < flag_r: return 'flag'
            a = math.radians(pyaw)
            if _seg_rect_dist((px, py), (px + math.cos(a) * 164.0, py + math.sin(a) * 164.0), cx, cy, yaw, hx, hy) < 26.0: return 'cloth'
        for (x, y, r) in self.disc:
            if abs(x - cx) > r + 200 or abs(y - cy) > r + 200: continue
            if _rect_dist(x, y, cx, cy, yaw, hx, hy) < r: return 'disc'
        for (a, b, r) in self.segs:
            if _seg_rect_dist(a, b, cx, cy, yaw, hx, hy) < r: return 'aid walk'
        for (rx, ry, ryaw, rhx, rhy) in getattr(self, 'rects', ()):
            if abs(rx - cx) > rhx + rhy + 200 or abs(ry - cy) > rhx + rhy + 200: continue
            if any(_rect_dist(x, y, rx, ry, ryaw, rhx, rhy) <= 0.0 for x, y in pts) or \
                    any(_rect_dist(x, y, cx, cy, yaw, hx, hy) <= 0.0 for x, y in _rect_pts(rx, ry, ryaw, rhx, rhy, inset=0.0)):
                return 'bunker passage'
        for (kx, ky) in self.kits:
            if _rect_dist(kx, ky, cx, cy, yaw, hx, hy) < 75.0 and (h > 30.0 or not kit_ok): return 'kit'
        return None

    def _detail_fps(self):
        """(r3m review) the detail layers that run before this module in mv_places.detail_pass (mv_detail_flora / _ground) place solid-0
        props with reg=False: W.PL does not hold them, so a crate could be set through a root cluster or a river rock they put down.
        Their raised pieces near the sites, read off vmaplib.new_children, as footprints blocked() also tests (flat litter, puddles and
        leaves are left out: a crate may stand on them)"""
        try:
            import vmaplib
        except ImportError:
            return []
        pts = [(a['anchor'][1], a['anchor'][2]) for a in SITES]
        out = []
        for e in getattr(vmaplib, 'new_children', []):
            try:
                ep = e.get('entity_properties'); m = ep.get('model') or ''
            except Exception:
                continue
            if not any(k in m for k in DETAIL_HARD): continue
            o = e.get('origin')
            if not any(abs(o[0] - x) < 900.0 and abs(o[1] - y) < 900.0 for (x, y) in pts): continue
            sc = tuple(e.get('scales') or (1.0, 1.0, 1.0)); an = e.get('angles') or (0.0, 0.0, 0.0)
            try:
                out.append(self.W.PL.footprint(m, o[0], o[1], o[2], an[1], sc))
            except Exception:
                continue
        return out

    # ---- anchors
    def anchor(self, name, x, y, r):
        best = None
        for f in self.W.PL.items:
            m = f.get('model', '')
            if not m.endswith('/%s.vmdl' % name): continue
            d = math.hypot(f['c'][0] - x, f['c'][1] - y)
            if d < r and (best is None or d < best[0]): best = (d, f)
        return best[1] if best else None

    def face(self, f, facing):
        """the side of footprint f whose outward normal is nearest `facing` -> (face centre, normal angle deg, half length along it)"""
        a = f['a']; hx, hy = f['h']; best = None
        nm = f.get('model', '').split('/')[-1]
        if nm.startswith(('sandbag_w_', 'sandbag_a')):
            # check_world 3 audits a wall segment by its core: +-40 x +-17 about its ORIGIN, not its bounds box (whose sides sit 1-2 u
            # inside that on one face): lay against a box about the origin that holds both
            # (the bridge deck walls are scaled 0.825 along x only: x and y scales are read apart)
            lo, hi = self.W.PL.bounds(f['model'])
            sx = hx / max((hi[0] - lo[0]) / 2.0, 1e-6); sy = hy / max((hi[1] - lo[1]) / 2.0, 1e-6)
            mx, my = (lo[0] + hi[0]) / 2.0 * sx, (lo[1] + hi[1]) / 2.0 * sy
            ox = f['c'][0] - (math.cos(a) * mx - math.sin(a) * my); oy = f['c'][1] - (math.sin(a) * mx + math.cos(a) * my)
            f = dict(f, c=(ox, oy), h=(max(abs(lo[0]) * sx, abs(hi[0]) * sx, 40.0 * sx), max(abs(lo[1]) * sy, abs(hi[1]) * sy, 17.0 * sx) + 0.5))
            hx, hy = f['h']
        for k, (ang, half_n, half_t) in enumerate(((0.0, hx, hy), (math.pi / 2, hy, hx), (math.pi, hx, hy), (-math.pi / 2, hy, hx))):
            n_ang = a + ang
            d = abs((math.degrees(n_ang) - facing + 180.0) % 360.0 - 180.0)
            if best is None or d < best[0]: best = (d, n_ang, half_n, half_t)
        _, n_ang, half_n, half_t = best
        cx = f['c'][0] + math.cos(n_ang) * half_n; cy = f['c'][1] + math.sin(n_ang) * half_n
        return (cx, cy), math.degrees(n_ang), half_t

    # ---- one cluster
    def lay(self, spec, fc, nang, shift):
        """the items of a cluster in world space for a face (centre fc, normal angle nang deg) and a shift along it -> list of dicts"""
        na = math.radians(nang); nx, ny = math.cos(na), math.sin(na); tx, ty = -ny, nx
        out = []
        for k, it in enumerate(spec['items']):
            path, lo, hi, tris = MODELS[it['m']]
            jit = it['j'] if it['j'] is not None else _kind_jitter(it['m'])
            jy = float(self._jit[k]) * jit
            push_n = 0.0
            yaw = nang + it['r'] + jy
            if it['on'] is None:
                e = _rect_extent(lo, hi, math.radians(it['r']))      # in the face frame (x = n, y = t), before jitter
                n_o = it['n'] - e[0] + 0.3 * abs(math.sin(math.radians(jy))) * max(hi[0] - lo[0], hi[1] - lo[1])
                t_o = shift + spec.get('u', 0.0) + it['t'] - (e[2] + e[3]) / 2.0
                x = fc[0] + nx * n_o + tx * t_o; y = fc[1] + ny * n_o + ty * t_o
                if it['m'] not in TARPS:
                    # (r3m review) items of one cluster must not pass through each other: a recipe's t spacing does not know the
                    # jittered yaw or a long model's real length (a flour-sack stack is 107 u). Push the item away from the cluster
                    # centre along the face (its t sign), then outward, in 2-u steps until it only touches the earlier ground items
                    lc0 = _rect_centre(lo, hi, math.radians(yaw)); hx_, hy_ = (hi[0] - lo[0]) / 2.0, (hi[1] - lo[1]) / 2.0
                    sg = 1.0 if it['t'] > 0 else -1.0 if it['t'] < 0 else 0.0
                    # (map join) the rebuilt crates end 1-2 u further out: 1 u of contact let through here made solid_of() drop their collision and
                    # the crate on them. They keep clear of the neighbour's full box (+0.6: _plan_overlap takes 0.5 off it)
                    g_ = 0.6 if it['m'] in ('ammo', 'rocket') else -0.5
                    steps = [(sg * d, 0.0) for d in range(0, 50, 2)] if sg else [(0.0, 0.0)]
                    steps += [(0.0, float(d)) for d in range(2, 50, 2)]
                    for (dt, dn) in steps:
                        x2 = x + tx * dt + nx * dn; y2 = y + ty * dt + ny * dn
                        fp = dict(c=(x2 + lc0[0], y2 + lc0[1]), h=(hx_ + g_, hy_ + g_), a=math.radians(yaw), z=(0.0, 1.0))
                        if not any(_plan_overlap(fp, q) for q in out if q['it']['on'] is None and q['m'] not in TARPS): break
                    else:
                        dt = dn = None
                    if dt is None: x = y = None
                    else: x, y = x2, y2; push_n = dn
            else:
                b = out[it['on']]
                bx, by = b['cxy']
                lc = _rect_centre(lo, hi, math.radians(yaw))
                x = bx + nx * it['n'] + tx * it['t'] - lc[0]; y = by + ny * it['n'] + ty * it['t'] - lc[1]
            lc = _rect_centre(lo, hi, math.radians(yaw))
            if x is None:          # no room beside its neighbours: an unseatable placeholder (seat() drops it as 'crowded')
                x, y = fc[0], fc[1]; crowded = True
            else: crowded = False
            out.append(dict(crowded=crowded, k=k, it=it, m=it['m'], path=path, lo=lo, hi=hi, tris=tris, x=x, y=y, yaw=yaw, cxy=(x + lc[0], y + lc[1]),
                            hx=(hi[0] - lo[0]) / 2.0, hy=(hi[1] - lo[1]) / 2.0, back=it['n'] + push_n, z=None))
        return out

    def seat(self, spec, items, f_anchor):
        """z (and tilt) for every item (None = dropped) and why. A ground item is fitted to a plane through the support under its
        footprint (least squares, then raised so no sample is above its base): tilted to the ground's slope up to MAX_TILT, kept when
        no sample gap under its base is over its tolerance. A stacked item takes its base's tilt and sits on its top."""
        geo = self.geo; why = {}
        deck_z = float(getattr(L, 'BRIDGE_DECK_Z', 56.0)) if spec.get('deck') else None
        fz0 = f_anchor['z'][0]
        for p in items:
            it = p['it']
            p['pitch'], p['roll'] = it['pitch'], it['roll']
            if p.get('crowded'): p['z'] = None; why[p['k']] = 'crowded'; continue
            if it['on'] is not None:
                b = items[it['on']]
                if b['z'] is None: p['z'] = None; why[p['k']] = 'base gone'; continue
                ga, gb, gc = b['plane']
                top = b['hi'][2] + b['it']['dz']
                p['plane'] = (ga, gb, gc + top + 0.05)
                p['z'] = ga * p['x'] + gb * p['y'] + gc + top + 0.05 - p['lo'][2] + it['dz']
                p['pitch'], p['roll'] = _tilt(ga, gb, p['yaw'])
                p['pitch'] += it['pitch']; p['roll'] += it['roll']
                continue
            tarp = p['m'] in ('tarp', 'tarp_s')
            r = self._keep_ok(p['cxy'][0], p['cxy'][1], p['yaw'], p['hx'], p['hy'], deck=deck_z is not None, kit_ok=spec.get('kit', False),
                              h=p['hi'][2] - p['lo'][2], road_pad=spec.get('road_pad', ROAD_PAD),
                              flag_r=spec.get('flag_r', FLAG_R0))
            if r: p['z'] = None; why[p['k']] = r; continue
            pts = _rect_pts(p['cxy'][0], p['cxy'][1], p['yaw'], p['hx'], p['hy'], inset=1.0)
            if spec.get('span') is not None and getattr(self, '_face', None) is not None:
                # (r3m review) the deck lee strips: the whole item stays within the wall's own length (+ span u): the lane past the wall's end
                # is the chicane's open half (a solid ammo crate stood in it at B1c / B1d)
                (fcx, fcy), fn_, fht = self._face
                ta = math.radians(fn_); tx_, ty_ = -math.sin(ta), math.cos(ta)
                ts = [(q[0] - fcx) * tx_ + (q[1] - fcy) * ty_ for q in _rect_pts(p['cxy'][0], p['cxy'][1], p['yaw'], p['hx'], p['hy'], inset=0.0)]
                if min(ts) < -fht - spec['span'] or max(ts) > fht + spec['span']: p['z'] = None; why[p['k']] = 'off span'; continue
            if deck_z is not None:
                if not self._on_deck(pts): p['z'] = None; why[p['k']] = 'off deck'; continue
                ga, gb, gc = 0.0, 0.0, deck_z
            else:
                ref = float(geo.terrain(np.array([p['cxy'][0]]), np.array([p['cxy'][1]]))[0])
                ref = max(ref, fz0) if abs(fz0 - ref) < 40.0 else ref
                sup = geo.support([q[0] for q in pts], [q[1] for q in pts], ref + 64.0)
                zs = np.array([q[0] for q in sup])
                if min(q[1] for q in sup) < 0.7: p['z'] = None; why[p['k']] = 'steep'; continue
                X = np.array([[q[0], q[1], 1.0] for q in pts])
                ga, gb, gc = np.linalg.lstsq(X, zs, rcond=None)[0]
                if it['pitch'] or it['roll'] or p['m'] in NO_TILT:
                    ga = gb = 0.0; gc = float(zs.max())
                if math.hypot(ga, gb) > math.tan(math.radians(MAX_TILT)): p['z'] = None; why[p['k']] = 'slope %.0f' % math.degrees(math.atan(math.hypot(ga, gb))); continue
                pl = X @ np.array([ga, gb, gc])
                gc += float((zs - pl).max())                       # nothing pokes up through the base
                gap = float((X @ np.array([ga, gb, gc]) - zs).max())
                tol = it['tol'] or (TARP_TOL if tarp else SPREAD_TOL if max(p['hx'], p['hy']) < 30.0 else SPREAD_TOL_BIG)
                if gap > tol: p['z'] = None; why[p['k']] = 'gap %.1f' % gap; continue
                if gc + ga * p['x'] + gb * p['y'] < L.WATER_Z + 6.0: p['z'] = None; why[p['k']] = 'water'; continue
                if self.geo.wet is not None and self.geo.wet(p['cxy'][0], p['cxy'][1], hx=p['hx'], hy=p['hy'], yaw=p['yaw']): p['z'] = None; why[p['k']] = 'water'; continue
            lift = TARP_LIFT if tarp else (FLAT_LIFT.get(p['m'], 0.0) if R6B_LIFT else 0.0)
            p['plane'] = (ga, gb, gc + lift)
            # (r3m review) a model whose mesh does not start at its origin (cable spool +2.9, lantern -10.9) sits by its mesh, not its
            # origin, unless the recipe sets dz itself (the cloth crate, the metal ammo box)
            off = -p['lo'][2] if (abs(p['lo'][2]) > 1.0 and not it['dz']) else 0.0
            p['z'] = ga * p['x'] + gb * p['y'] + gc + lift + it['dz'] + off
            tp, tr = _tilt(ga, gb, p['yaw'])
            p['pitch'] += tp; p['roll'] += tr
            base = ga * p['cxy'][0] + gb * p['cxy'][1] + gc
            # a world mesh through its box (from 1 u over its feet)
            if geo.box_hits(p['cxy'][0], p['cxy'][1], p['yaw'], p['hx'], p['hy'], base + 1.5, base + (p['hi'][2] - min(p['lo'][2] + it['dz'], 0.0)), shrink=1.0):
                p['z'] = None; why[p['k']] = 'mesh'; continue
        return why

    def _on_deck(self, pts):
        """every point on a truss_span's deck (inside x +-90 of the bridge line, |y| within the span)"""
        for f in self.W.PL.items:
            if not f.get('model', '').endswith('/truss_span.vmdl'): continue
            ok = True
            for (x, y) in pts:
                if _rect_dist(x, y, f['c'][0], f['c'][1], math.degrees(f['a']), f['h'][0], 84.0) > 0.0: ok = False; break
            if ok: return True
        return False

    def footprint(self, p, pad=0.0):
        z = p['z'] - p['it']['dz']
        return dict(c=p['cxy'], h=(p['hx'] + pad, p['hy'] + pad), a=math.radians(p['yaw']), z=(z + p['lo'][2] + p['it']['dz'], z + p['hi'][2] + p['it']['dz']), model=p['path'])

    def blocked(self, spec, p, mine):
        """the first registered footprint the item touches (not its own cluster's), with hut eaves allowed for non-solid items"""
        f = self.footprint(p)
        PL = self.W.PL; seen = set()
        for k in PL._keys(f):
            for idx in PL.grid.get(k, ()):
                if idx in seen or idx in mine: continue
                seen.add(idx); g = PL.items[idx]
                if not PL.overlap(f, g, PL.skip_degenerate): continue
                gm = g.get('model', '')
                if spec.get('eaves') and gm.endswith(('/hooch_a.vmdl', '/hooch_b.vmdl', '/hooch_c.vmdl', '/camp_hut.vmdl')) and self._eaves_ok(p, g): continue
                if any(k in gm for k in SOFT): continue
                if spec.get('deck') and (gm.endswith('/truss_span.vmdl') or gm in ('keepout/road.vmdl', 'keepout/ramp.vmdl')): continue
                return g
        for g in self.detail:
            if PL.overlap(f, g, PL.skip_degenerate): return g
        return None

    def _eaves_ok(self, p, g):
        """outside the hut's walls (its bounds less the roof overhang) and under its eave"""
        nm = g['model'].split('/')[-1][:-5]
        walls = {'hooch_a': (110.0, 80.0), 'hooch_b': (90.0, 70.0), 'hooch_c': (130.0, 90.0), 'camp_hut': (130.0, 96.0)}.get(nm)
        if walls is None: return False
        top = p['z'] + p['hi'][2] - p['lo'][2]
        if top > g['z'][0] + 40.0 + 80.0: return False
        cx, cy = p['cxy']
        # every corner outside the wall box by 3 u
        for (x, y) in _rect_pts(cx, cy, p['yaw'], p['hx'], p['hy'], inset=0.0)[1:5]:
            if _rect_dist(x, y, g['c'][0], g['c'][1], math.degrees(g['a']), walls[0], walls[1]) < 3.0: return False
        return _rect_dist(g['c'][0], g['c'][1], cx, cy, p['yaw'], p['hx'], p['hy']) >= min(walls) + 3.0

    def solid_of(self, spec, p, items, f_anchor):
        it = p['it']
        if it['solid'] is not None: return it['solid']
        if spec.get('eaves'):
            # under the eaves: non-solid if it touches the hut's registered box or its full bounds box (check_world 3 audits the latter)
            lo, hi = self.W.PL.bounds(f_anchor['model'])
            fb = dict(f_anchor, h=(max(f_anchor['h'][0], (hi[0] - lo[0]) / 2.0) + 4.0, max(f_anchor['h'][1], (hi[1] - lo[1]) / 2.0) + 4.0))
            if Placer_overlap(self.footprint(p), fb): return '0'
        if p['m'] in ('tarp', 'tarp_s', 'drape', 'bag', 'lamp', 'spool', 'bowl', 'vase', 'vase3', 'can', 'jerry', 'radio', 'ruck', 'tool', 'tool_o',
                      'bucket', 'sack', 'vtarp', 'chair'):
            if not any(q['it']['on'] == p['k'] and q['z'] is not None for q in items): return '0'
        base_of = any(q['it']['on'] == p['k'] and q['z'] is not None for q in items)
        h = p['hi'][2] - p['lo'][2]
        if it['on'] is not None:
            return '6' if base_of else '0'
        anchor_top = f_anchor['z'][1]
        flush = p['back'] <= SOLID_FLUSH          # (r3m review) after any outward push in lay()
        top = p['z'] + p['hi'][2]
        if base_of: return '6'
        if h < 30.0: return '6' if (flush and h >= 10.0) else '0'
        if flush and top <= anchor_top + SOLID_OVER: return '6'
        return '0'

    def try_cluster(self, spec):
        f = self.anchor(*spec['anchor'])
        if f is None:
            self.stats['dropped'].append((spec['id'], 'no anchor %s' % spec['anchor'][0])); return 0
        self._jit = self.rng.uniform(-1.0, 1.0, len(spec['items']))
        best = self._fit(spec, f, 0)
        if best is None and R6B_RELAX:
            # (round 6B) second pass, same jitter draws (the rng runs as before: later clusters do not re-roll): a longer slide and only the
            # items something stands on stay core; the cluster is kept when RELAX_MIN of it fits
            dep = set(it['on'] for it in spec['items'] if it['on'] is not None)
            sp2 = dict(spec, slide=min(2 * spec.get('slide', 48), spec.get('slide', 48) + 64),
                       items=[it if k in dep else dict(it, opt=True) for k, it in enumerate(spec['items'])])
            need = max(3, int(math.ceil(RELAX_MIN * len(spec['items']))))
            best = self._fit(sp2, f, min(need, len(spec['items'])))
            if best is not None:
                self.stats.setdefault('relaxed', []).append((spec['id'], sum(1 for p in best[0] if p['z'] is not None), len(spec['items'])))
                spec = sp2
        if best is None:
            why = getattr(self, '_last_why', {})
            self.stats['dropped'].append((spec['id'], 'no fit (last: %s)' % sorted(set(why.values()))[:4])); return 0
        items, fc, nang, sh, why, f = best
        self._nang = nang
        return self.commit(spec, items, f, why)

    def _fit(self, spec, f, need):
        """the first facing / shift where every core item fits and at least `need` items do -> best tuple or None"""
        best = None; why = {}
        for facing in (spec['facing'],) + tuple(spec.get('alts', ())):
            fc, nang, half_t = self.face(f, facing)
            sl = spec.get('slide', 48)
            shifts = [0.0]
            for d in range(8, int(sl) + 1, 8): shifts += [float(d), float(-d)]
            self._face = (fc, nang, half_t)
            for sh in shifts:
                items = self.lay(spec, fc, nang, sh)
                why = self.seat(spec, items, f)
                mine = set()
                # interpenetration with what is registered (and inside the cluster: by construction they only touch)
                for p in items:
                    if p['z'] is None: continue
                    g = self.blocked(spec, p, mine)
                    if g is not None: why[p['k']] = 'hits %s' % g.get('model', '?').split('/')[-1][:-5]; p['z'] = None
                # stacked items lose their base -> drop
                for p in items:
                    if p['it']['on'] is not None and items[p['it']['on']]['z'] is None: p['z'] = None; why.setdefault(p['k'], 'base gone')
                core_fail = [k for k, p in enumerate(items) if p['z'] is None and not p['it']['opt']]
                nok = sum(1 for p in items if p['z'] is not None)
                if not core_fail and nok >= need:
                    best = (items, fc, nang, sh, why, f); break
                if self.verbose:
                    att = self.attempts.setdefault(spec['id'] + ('*' if need else ''), {})
                    if facing not in att or nok > att[facing][0]: att[facing] = (nok, sh, dict(why))
            if best is not None: break
        self._last_why = why
        return best

    def commit(self, spec, items, f_anchor, why):
        W = self.W; n = 0
        flag = spec.get('flag')
        fpos = None
        if flag:
            for (l, _, c) in L.FLAGS:
                if l == flag: fpos = c
        # ground sheets first, not registered (crates stand on them)
        order = sorted(items, key=lambda p: (0 if p['m'] in ('tarp', 'tarp_s') else 1, p['k']))
        for p in order:
            if p['z'] is None: continue
            # stacked items must sit on a solid base (check_play 6 measures a stack's support from solid hulls)
            if p['it']['on'] is not None:
                b = items[p['it']['on']]
                if b.get('solid') != '6': p['z'] = None; why[p['k']] = 'base not solid'; continue
                # ... with a collision hull check_play reads: our models/mv crates. A stock box's collision lives in Valve's vphys, which
                # the offline checks do not read, so a stack on one reads as floating there
                if b['m'] not in HULL_BASES and not (b['m'] == 'ammo' and p['m'] == 'ammo'): p['z'] = None; why[p['k']] = 'base has no hull'; continue
            solid = self.solid_of(spec, p, items, f_anchor)
            if p['it']['on'] is None and solid == '6' and any(q['it']['on'] == p['k'] for q in items) and p['back'] > SOLID_FLUSH:
                solid = '0'
            if solid != '0':
                # two solid boxes of one cluster must not cross (check_world 3 audits bounds, z shrunk 1 u): the later one goes non-solid
                fp = self.footprint(p)
                fp['z'] = (fp['z'][0] + 1.0, fp['z'][1] - 1.0)
                for q in items:
                    if q is p or q.get('solid', '0') == '0' or q.get('_fp') is None: continue
                    if Placer_overlap(fp, q['_fp']): solid = '0'; break
                if solid != '0': p['_fp'] = fp
            soft = solid == '0'                        # for the fade: what a sack pile costs to draw stays as it was
            if SACKS_SOLID and p['m'] in SACK_PILES and p['it']['on'] is None and p['it']['solid'] is None: solid = '6'      # no _fp: nothing else changes for it
            p['solid'] = solid
            h = p['hi'][2] - p['lo'][2]; dim = max(p['hi'][0] - p['lo'][0], p['hi'][1] - p['lo'][1], h)
            fade = FADE_SMALL if dim < 20.0 else FADE_BIG if dim >= 60.0 else FADE_BOX
            # (round 5, perf A6) non-solid dressing is ground cover: it fades by 2500 (the big sack stacks under the eaves, tarps on the
            # ground, the cloth crate); solid cover keeps its fade unless COVER_NOFADE (a concealment change: skink52's call, R11)
            if A6_FADES and soft and fade[1] > A6_MAX[1]: fade = (min(fade[0], A6_MAX[0]), A6_MAX[1])
            if COVER_NOFADE and not soft and h >= 30.0: fade = (-1.0, 0.0)
            near = fpos is not None and math.hypot(p['x'] - fpos[0], p['y'] - fpos[1]) < SHADOW_R
            shadows = '0' if (h >= 30.0 and near) else '1'
            tag = None
            if p['it']['on'] is not None: tag = 'stack'
            elif spec.get('deck'): tag = 'platform'
            skin = p['it']['skin'] or 'default'
            path = p['path']
            lit = (R5_LIGHTS and p['m'] == 'lamp' and (spec.get('light') or spec['id'] in LIGHT_IDS) and self._light_ok(p['x'], p['y']))
            if lit: path = LAMP_LIT
            e = W.prop(None, p['x'], p['y'], p['z'], p['yaw'], pitch=round(p['pitch'], 2), roll=round(p['roll'], 2), stock=path, solid=solid,
                       reg=p['m'] not in ('tarp', 'tarp_s'), check=False, tag=tag, skin=skin, disableshadows=shadows,
                       fademindist='%g' % fade[0], fademaxdist='%g' % fade[1], ring_ok=True)
            if e is None:
                p['z'] = None; why[p['k']] = 'World.prop refused'; continue
            n += 1; self.stats['tris'] += p['tris']
            if solid != '0': self.stats['solid'] += 1
            if lit:
                # the light a few units over the lantern's glass (its mesh runs -10.9..13 about the origin)
                self.lights.append(dict(id=spec['id'], o=(p['x'], p['y'], p['z'] + LIGHT_DZ), kind='lantern'))
            self.placed.append(dict(id=spec['id'], model=path, o=(round(p['x'], 2), round(p['y'], 2), round(p['z'], 2)), yaw=round(p['yaw'], 2), pitch=round(p['pitch'], 2), roll=round(p['roll'], 2),
                                    solid=solid, skin=skin, tag=tag, lo=p['lo'], hi=p['hi'], dz=p['it']['dz'], nang=round(getattr(self, '_nang', 0.0), 1),
                                    m=p['m'], fade=fade))
        if n:
            self.stats['clusters'] += 1
            site = spec['id'][0]
            self.stats['by_site'][site] = self.stats['by_site'].get(site, 0) + n
            self.stats['props'] += n
        if why: self.stats['notes'].append((spec['id'], {self.items_name(items, k): v for k, v in why.items()}))
        return n

    @staticmethod
    def items_name(items, k): return '%d:%s' % (k, items[k]['m'])

    def run(self, only=None):
        done_groups = set()
        for spec in SITES + SITES_R5:
            if only and spec['id'][0] not in only and spec['id'] not in only: continue
            if spec.get('group') in done_groups: continue
            self._spec = spec
            if self.try_cluster(spec) and spec.get('group'): done_groups.add(spec['group'])
        if only is None:
            R5(self).run()
            self.drop_through()
        return self.stats

    def drop_through(self):
        """(gen 11, check_play 6 / gen 10 triage B2.6) the jungle's low plants are not registered footprints, so a cluster could be set on
        one: a yucca stood inside the open NVA case at flag C, ferns came up through the flour sack stacks. A plant (THROUGH_K) whose stem
        is inside a placed item's box is taken out, last, so no draw changes. MV_MIL_THROUGH=0: as before"""
        if os.environ.get('MV_MIL_THROUGH', '1') == '0': return
        import vmaplib as VL
        its = [(p, math.cos(math.radians(p['yaw'])), math.sin(math.radians(p['yaw']))) for p in self.placed if p['m'] not in TARPS]; drop = []
        for c in VL.new_children:
            if getattr(c, 'type', None) != 'CMapEntity': continue
            q = c.get('entity_properties'); m = (q.get('model') or '') if q is not None and q.get('classname') == 'prop_static' else ''
            if (q.get('solid') if m else '6') != '0' or not any(k in m for k in THROUGH_K): continue
            o = c.get('origin')
            for p, c_, s_ in its:
                dx, dy, dz = (float(o[k]) - p['o'][k] for k in range(3)); u = dx * c_ + dy * s_; v = -dx * s_ + dy * c_
                if p['lo'][0] < u < p['hi'][0] and p['lo'][1] < v < p['hi'][1] and p['lo'][2] - 24.0 < dz < p['hi'][2]: drop.append((c, m, p)); break
        did = {id(c) for c, _, _ in drop}; VL.new_children[:] = [c for c in VL.new_children if id(c) not in did]
        for c, m, p in drop:
            VL.counts['prop_static'] = VL.counts.get('prop_static', 1) - 1; self.W.count[m] = self.W.count.get(m, 1) - 1
        self.stats['through'] = ['%s in %s %s' % (m.split('/')[-1][:-5], p['id'], p['m']) for _, m, p in drop]


# ================================================================ round 5: markers (R9), cables (R8a), lights (R8b), mud spots (R8c)
def _rot(pitch, yaw, roll=0.0):
    """Source angles -> 3x3 (columns: the model's x, y, z in the world): yaw about z, +pitch dips +x, +roll lifts +y"""
    p, y, r = (math.radians(v) for v in (pitch, yaw, roll))
    Rz = np.array([[math.cos(y), -math.sin(y), 0], [math.sin(y), math.cos(y), 0], [0, 0, 1]])
    Ry = np.array([[math.cos(p), 0, math.sin(p)], [0, 1, 0], [-math.sin(p), 0, math.cos(p)]])
    Rx = np.array([[1, 0, 0], [0, math.cos(r), -math.sin(r)], [0, math.sin(r), math.cos(r)]])
    return Rz @ Ry @ Rx


def tube(pts, radii, sides=6):
    """closed tube along pts (N, 3) -> (verts, faces, uvs in texture repeats: u round it, v along it); the mv_vines liana tube"""
    pts = np.asarray(pts, float); n = len(pts); radii = np.broadcast_to(np.asarray(radii, float), (n,))
    V = []; F = []; up = np.array([0.0, 0.0, 1.0])
    for i in range(n):
        d = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]; d /= max(np.linalg.norm(d), 1e-6)
        a = np.cross(d, up)
        if np.linalg.norm(a) < 1e-3: a = np.array([1.0, 0.0, 0.0])
        a /= np.linalg.norm(a); b = np.cross(d, a)
        for k in range(sides):
            t = 2 * math.pi * k / sides
            V.append(tuple(pts[i] + radii[i] * (math.cos(t) * a + math.sin(t) * b)))
    for i in range(n - 1):
        for k in range(sides):
            a0 = i * sides + k; a1 = i * sides + (k + 1) % sides
            F.append([a0, a0 + sides, a1 + sides, a1][::-1])
    F.append([k for k in range(sides)][::-1]); F.append([(n - 1) * sides + k for k in range(sides)])
    rep = 64.0
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]) / rep
    circ = max(2 * math.pi * float(np.mean(radii)) / rep, 0.02)
    UV = []
    for i in range(n - 1):
        for k in range(sides):
            u0, u1 = circ * k / sides, circ * (k + 1) / sides
            UV.append([(u1, s[i]), (u1, s[i + 1]), (u0, s[i + 1]), (u0, s[i])])
    for i, rev in ((0, True), (n - 1, False)):
        cap = [(math.cos(2 * math.pi * k / sides) * radii[i] / rep, math.sin(2 * math.pi * k / sides) * radii[i] / rep) for k in range(sides)]
        UV.append(cap[::-1] if rev else cap)
    return V, F, UV


def _turn(c, t, deg):
    """the point t turned about c by deg"""
    if not deg: return t
    a = math.radians(deg); dx, dy = t[0] - c[0], t[1] - c[1]
    return (c[0] + dx * math.cos(a) - dy * math.sin(a), c[1] + dx * math.sin(a) + dy * math.cos(a))


# the c123_wing's sections (x, y min, y max, z min, z max), measured from its LOD0 mesh: its bounds box (the flap and the dihedral
# included) is far fatter than the root that has to stand inside the engine
WING_SEC = [(-326, -78, 78, 0, 27), (-270, -73, 73, 2, 28), (-210, -109, 69, -3, 30), (-150, -68, 64, 10, 20), (-90, -109, 64, 3, 33),
            (-30, -61, 63, -3, 37), (30, -55, 55, 21, 42), (90, -46, 50, 28, 45), (150, -50, 20, 26, 27), (210, -46, 45, 31, 44), (270, -43, 51, 50, 70),
            (298, -43, 51, 50, 70)]


TELE_LINE = os.environ.get('MV_MIL_TELELINE', '1') != '0'


def _rect_out(f, deg):
    """distance from a footprint's centre to its edge along a bearing"""
    a = math.radians(deg) - f['a']; c, s = abs(math.cos(a)), abs(math.sin(a)); return min(f['h'][0] / max(c, 1e-6), f['h'][1] / max(s, 1e-6))


def _cat(p0, p1, sag, n):
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float); t = np.linspace(0, 1, n)
    P = p0 + t[:, None] * (p1 - p0); P[:, 2] -= sag * 4.0 * t * (1 - t)
    return P


class R5:
    """round 5 on a Builder that has placed its clusters. Markers first (cables end on them), then cables, lights, mud spots, meshes"""
    TREE = ('tree', 'palm', 'banyan', 'bamboo', 'mangrove', 'nypa')

    def __init__(self, B):
        self.B = B; self.W = B.W; self.geo = B.geo; self.PL = B.W.PL
        self.st = dict(markers={}, marker_drop={}, cables={}, cable_drop={}, lights=0, mud_spots=0, meshes=0, mesh_tris=0, guys=0)
        self.tubes = {}; self.ends = {}; self.rec = []; self.marks = []; self.extra_lights = []
        self.rng = np.random.RandomState(5205)

    # ---- small helpers
    def gz(self, x, y): return float(self.geo.terrain(np.array([float(x)]), np.array([float(y)]))[0])

    def pole(self, letter):
        for (l, _, c), p in zip(L.FLAGS, self.B.poles):
            if l == letter: return p
        return None

    def items(self, suffix, x, y, r):
        out = []
        for f in self.PL.items:
            if f.get('model', '').endswith(suffix) and math.hypot(f['c'][0] - x, f['c'][1] - y) < r: out.append(f)
        return sorted(out, key=lambda f: math.hypot(f['c'][0] - x, f['c'][1] - y))

    def at(self, x, y, z0, z1, rad=0.5, skip=()):
        """registered footprints (no keep-outs, no soft plants) whose box holds the point's column z0..z1"""
        f = dict(c=(x, y), h=(rad, rad), a=0.0, z=(z0, z1)); out = []; seen = set()
        for k in self.PL._keys(f):
            for idx in self.PL.grid.get(k, ()):
                if idx in seen: continue
                seen.add(idx); g = self.PL.items[idx]
                if any(g is s for s in skip): continue
                m = g.get('model', '')
                if m.startswith('keepout/') or any(k_ in m for k_ in SOFT): continue
                if self.PL.overlap(f, g, False): out.append(g)
        return out

    def tube_add(self, site, mat, P, r, sides=6, kind='wire', cid=''):
        V, F, UV = tube(P, r, sides)
        self.tubes.setdefault((site, mat), []).append((V, F, UV))
        self.rec.append(dict(id=cid, site=site, mat=mat, kind=kind, P=np.asarray(P, float).tolist(), r=float(np.max(r)), tris=sum(len(f) - 2 for f in F)))

    def air_clear(self, P, hosts=(), r=1.0):
        """None, or why the aerial line P fails: a point 8-96 u over a walk surface (terrain, a world-mesh top, a prop's top) outside
        the host footprints, a point inside another prop's box, a world mesh through it"""
        for x, y, z in P:
            inh = any(_rect_dist(x, y, h['c'][0], h['c'][1], math.degrees(h['a']), h['h'][0], h['h'][1]) <= 0.0 for h in hosts)
            if inh: continue
            g = self.gz(x, y)
            top = max(g, self.geo.support([x], [y], z - r)[0][0])
            for f in self.at(x, y, -1e5, z - r, skip=hosts):
                if f['z'][1] < z - r: top = max(top, f['z'][1])
            if CLEAR_LO < z - r - top < CLEAR_HI: return 'clearance %.0f u at (%.0f, %.0f)' % (z - r - top, x, y)
            thr = self.at(x, y, z - r, z + r, skip=hosts)
            thr = [f for f in thr if not any(k in f.get('model', '') for k in self.TREE)]        # canopies: the trunk disc is not the crown
            if thr: return 'through %s' % thr[0].get('model', '?').split('/')[-1][:-5]
            if self.geo.box_hits(x, y, 0.0, r + 1.0, r + 1.0, z - r - 1.0, z + r + 1.0, shrink=0.0): return 'mesh at (%.0f, %.0f, %.0f)' % (x, y, z)
        return None

    # ---- R9: the markers
    def marker_a(self):
        """flag A: an RC-292 ground-plane antenna on a sectional mast standing in a haystack on the flag island (the PF post's set),
        guyed to the solid tops round it (a guy is kept only when it clears 96 u over every walk surface)"""
        p = self.pole('a')
        if p is None: self.st['marker_drop']['A'] = 'no pole'; return
        for f in self.items('/haystack.vmdl', p[0], p[1], 260.0):
            x, y = f['c']; g = self.gz(x, y); z0 = g - 4.0; top = z0 + MAST_H
            if self.geo.box_hits(x, y, 0.0, 4.0, 4.0, f['z'][1] + 2.0, top + 90.0, shrink=0.0): continue
            if [q for q in self.at(x, y, f['z'][1] + 2.0, top + 90.0, rad=4.0, skip=(f,)) if not any(k in q.get('model', '') for k in self.TREE)]: continue
            n = 12; P = np.array([(x, y, z0 + MAST_H * k / n) for k in range(n + 1)])
            self.tube_add('a', MAST_MAT, P, np.linspace(MAST_R0, MAST_R1, n + 1), sides=8, kind='mast', cid='mast_a')
            self.tube_add('a', MAST_MAT, [(x, y, top), (x, y, top + 40.0), (x, y, top + 84.0)], [0.8, 0.6, 0.45], sides=6, kind='mast', cid='mast_a')
            for k in range(3):                                          # ground-plane radials, drooping
                a = math.radians(120 * k + 30)
                self.tube_add('a', MAST_MAT, [(x, y, top - 2.0), (x + 34 * math.cos(a), y + 34 * math.sin(a), top - 14.0), (x + 66 * math.cos(a), y + 66 * math.sin(a), top - 30.0)],
                              [0.8, 0.7, 0.55], sides=5, kind='mast', cid='mast_a')
            # guys: staked inside the other haystacks 110-560 u off (a rounded stack is no standing place, and the guy's last 96 u
            # comes down inside it), 75 deg apart at least. A flat-topped crate is not used: its top is a walk surface
            gz0 = z0 + MAST_GUY_H * MAST_H; used = []
            cands = []
            for q in self.items('/haystack.vmdl', x, y, 560.0):
                d = math.hypot(q['c'][0] - x, q['c'][1] - y)
                if q is f or d < 110.0 or q['z'][1] - q['z'][0] < MAST_GUY_MIN_TOP: continue
                cands.append((d, q))
            for d, q in sorted(cands, key=lambda t: t[0]):
                ang = math.degrees(math.atan2(q['c'][1] - y, q['c'][0] - x))
                if any(abs((ang - u + 180) % 360 - 180) < 75.0 for u in used): continue
                G = _cat((x, y, gz0), (q['c'][0], q['c'][1], self.gz(q['c'][0], q['c'][1]) + 30.0), 0.012 * d, 16)
                why = self.air_clear(G[1:], hosts=(f, q), r=GUY_R)
                if why: self.st['marker_drop'].setdefault('A guys', []).append(why); continue
                self.tube_add('a', CABLE_MAT, G, GUY_R, sides=5, kind='guy', cid='guy_a'); used.append(ang); self.st['guys'] += 1
                if len(used) >= 3: break
            # the lower stays. (playtest 10, "the cables float in air") they ended at the corner height of the stack's BOX, 12 u under its top: the stack is a cone,
            # so all three stopped in the air beside it. Each runs to a stake in the ground at the stack's foot now, and the stake is there
            for k in range(3):
                a = math.radians(120 * k + 60 + (used[0] if used else 0.0)); d_ = _rect_out(f, math.degrees(a)) + 9.0; sx_, sy_ = x + d_ * math.cos(a), y + d_ * math.sin(a); g_ = self.gz(sx_, sy_)
                if g_ < g - 40.0: continue
                self.tube_add('a', CABLE_MAT, _cat((x, y, z0 + MAST_STAY * MAST_H), (sx_, sy_, g_ + 9.0), 1.0, 8), GUY_R, sides=5, kind='stay', cid='stay_a'); self.st['guys'] += 1
                self.tube_add('a', MAST_MAT, [(sx_ - 4.0 * math.cos(a), sy_ - 4.0 * math.sin(a), g_ - 9.0), (sx_ + 2.0 * math.cos(a), sy_ + 2.0 * math.sin(a), g_ + 13.0)], 1.1, sides=5, kind='stake', cid='stay_a')
            self.ends['@mast_a'] = dict(x=x, y=y, f=f)
            self.marks.append(dict(id='A', kind='rc292 mast', o=(x, y, z0), top=top + 84.0, host=f.get('model', ''), guys=len(used)))
            self.st['markers']['A'] = 'rc292 mast in the haystack at (%.0f, %.0f), %d guys, top z %.0f' % (x, y, len(used), top + 84.0)
            return
        self.st['marker_drop']['A'] = 'no haystack with a clear column'

    def marker_b(self):
        """flag B: a wooden signal pole (the French telegraph line along the road) standing in a bank-side sandbag wall, a lantern
        hanging from its arm, its lead down the pole"""
        p = self.pole('b')
        if p is None: self.st['marker_drop']['B'] = 'no pole'; return
        lo, hi = _MARK['tpole'][1], _MARK['tpole'][2]
        for f in self.items('/sandbag_w_h4.vmdl', p[0], p[1], 900.0):
            if f['z'][0] > 40.0 or math.hypot(f['c'][0] - p[0], f['c'][1] - p[1]) < 250.0: continue     # not on the deck, not at the flag
            fa = f['a']; lo_w, hi_w = self.W.PL.bounds(f['model'])    # the pole stands at the wall's origin (its core's centre, check_world 3's box); lo_w, hi_w = self.W.PL.bounds(f['model'])
            sx = f['h'][0] / max((hi_w[0] - lo_w[0]) / 2.0, 1e-6); sy = f['h'][1] / max((hi_w[1] - lo_w[1]) / 2.0, 1e-6)
            mx, my = (lo_w[0] + hi_w[0]) / 2.0 * sx, (lo_w[1] + hi_w[1]) / 2.0 * sy
            ox = f['c'][0] - (math.cos(fa) * mx - math.sin(fa) * my); oy = f['c'][1] - (math.sin(fa) * mx + math.cos(fa) * my)
            g = min(self.gz(ox + dx, oy + dy) for dx, dy in ((0, 0), (8, 0), (-8, 0), (0, 8), (0, -8)))
            z = g - 3.0; yaw = math.degrees(fa); H = hi[2] * POLE_SC
            if TELE_LINE: yaw = 90.0; fa = math.radians(yaw)      # (playtest 10) its arm across the line of the wires, which run north-south beside the bridge
            if self.geo.box_hits(ox, oy, yaw, 10.0 * POLE_SC, 66.0 * POLE_SC, f['z'][1] + 2.0, z + H, shrink=0.0): continue
            if [q for q in self.at(ox, oy, f['z'][1] + 2.0, z + H, rad=10.0, skip=(f,)) if not any(k in q.get('model', '') for k in self.TREE)]: continue
            arm_z = z + 435.0 * POLE_SC; ay = 58.0 * POLE_SC
            c, s = math.cos(fa), math.sin(fa)
            lx, ly = ox - s * ay, oy + c * ay              # the arm's +y end
            lz = arm_z - 34.0                              # the lantern 34 u under the arm (its mesh top +13)
            hang = [(lx, ly, arm_z - 1.0), (lx, ly, lz + 13.0)]
            lead = [(lx, ly, arm_z - 1.0), (ox - s * 12.0, oy + c * 12.0, arm_z - 6.0), (ox - s * 11.0, oy + c * 11.0, f['z'][1] + 1.0)]
            if self.air_clear(np.array(hang), hosts=(f,), r=HANGER_R): continue
            e = self.W.prop(None, ox, oy, z, yaw, stock=_MARK['tpole'][0], scale=POLE_SC, solid='0', reg=False, check=False, tag='pole', disableshadows='0',
                            fademindist='-1', fademaxdist='0', ring_ok=True)
            if e is None: continue
            self.W.prop(None, lx, ly, lz, yaw, stock=LAMP_LIT if R5_LIGHTS else _ST['lamp'][0], solid='0', reg=False, check=False, tag='hang',
                        disableshadows='0', fademindist='-1', fademaxdist='0', ring_ok=True)
            self.tube_add('b', CABLE_MAT, hang, HANGER_R, sides=5, kind='hanger', cid='pole_b')
            self.tube_add('b', CABLE_MAT, lead, WIRE_R, sides=5, kind='lead', cid='pole_b')
            if R5_LIGHTS: self.extra_lights.append(dict(id='B pole', o=(lx, ly, lz + LIGHT_DZ), kind='signal', lm=140, rng=300.0))
            self.ends['@pole_b'] = dict(x=ox, y=oy, f=f); self.line_b(ox, oy, z, f)
            self.st['tris_markers'] = self.st.get('tris_markers', 0) + _MARK['tpole'][3] + _MARK['lamp_lit'][3]
            self.marks.append(dict(id='B', kind='signal pole', o=(ox, oy, z), top=z + H, host=f.get('model', ''), lamp=(lx, ly, lz), yaw=yaw, sc=POLE_SC,
                                   model=_MARK['tpole'][0]))
            self.st['markers']['B'] = 'signal pole in the wall at (%.0f, %.0f), top z %.0f, lantern z %.0f' % (ox, oy, z + H, lz)
            return
        self.st['marker_drop']['B'] = 'no bank wall with a clear column'

    def line_b(self, ox, oy, z, f):
        """(playtest 10: a pole nobody strung) the telegraph line at the bridge: from the old French bunker up to the signal pole, over the river to a twin in the north bank's
        sandbag wall, and down to the checkpoint's hut. Three thin wires on the arm's insulators; every end is tied to something. No collision, one mesh with the other cables"""
        if not TELE_LINE: return
        lo, hi = _MARK['tpole'][1], _MARK['tpole'][2]; arm = POLE_WIRE_Z * POLE_SC; best = None
        for q in self.items('/sandbag_w_h4.vmdl', ox, oy + 660.0, 320.0):
            lo_w, hi_w = self.W.PL.bounds(q['model']); sx = q['h'][0] / max((hi_w[0] - lo_w[0]) / 2.0, 1e-6); a = q['a']; mx = (lo_w[0] + hi_w[0]) / 2.0 * sx; my = (lo_w[1] + hi_w[1]) / 2.0
            x = q['c'][0] - (math.cos(a) * mx - math.sin(a) * my); y = q['c'][1] - (math.sin(a) * mx + math.cos(a) * my); g = min(self.gz(x + dx, y + dy) for dx, dy in ((0, 0), (8, 0), (-8, 0), (0, 8), (0, -8)))
            if q['z'][0] > 60.0 or self.geo.box_hits(x, y, 0.0, 66.0 * POLE_SC, 10.0 * POLE_SC, q['z'][1] + 2.0, g + hi[2] * POLE_SC, shrink=0.0): continue
            if [e for e in self.at(x, y, q['z'][1] + 2.0, g + hi[2] * POLE_SC, rad=10.0, skip=(q,)) if not any(k in e.get('model', '') for k in self.TREE)]: continue
            c_ = abs(x - ox) + 0.2 * abs(y - oy - 660.0)
            if best is None or c_ < best[0]: best = (c_, x, y, g - 3.0)
        ends = []
        if best is not None:
            _, x2, y2, z2 = best
            if self.W.prop(None, x2, y2, z2, 90.0, stock=_MARK['tpole'][0], scale=POLE_SC, solid='0', reg=False, check=False, tag='pole', disableshadows='0', fademindist='-1', fademaxdist='0', ring_ok=True) is not None:
                self.st['tris_markers'] = self.st.get('tris_markers', 0) + _MARK['tpole'][3]; ends.append((x2, y2, z2)); self.marks.append(dict(id='B2', kind='telegraph pole', o=(x2, y2, z2), top=z2 + hi[2] * POLE_SC, host='sandbag_w_h4', yaw=90.0, sc=POLE_SC, model=_MARK['tpole'][0]))
        W_ = lambda p, q, sag: self.tube_add('b', CABLE_MAT, _cat(p, q, sag, 14), TELE_R, sides=4, kind='telegraph', cid='tele_b')
        for k_, y_ in enumerate(POLE_WIRE_Y):
            s = -1.0 + k_; so = -y_ * POLE_SC          # arm at yaw 90: local +y is west
            a_ = (ox + so, oy, z + arm)
            for (x2, y2, z2) in ends: W_(a_, (x2 + so, y2, z2 + arm), TELE_SAG * math.hypot(x2 - ox, y2 - oy))
            for nm, x, y, frm in (('french_bunker', -300.0, -683.0, a_), ('checkpoint', 0.0, 1017.0, (ends[0][0] + so, ends[0][1], ends[0][2] + arm) if ends else None)):
                h = self.B.anchor(nm, x, y, 160)
                if h is None or frm is None: continue
                if nm == 'checkpoint': tx, ty, tz = h['c'][0], h['c'][1], None; tx, ty = self.W.sites['ropes'][0][0] - 118.0, self.W.sites['ropes'][0][1] + s * 4.0
                else: tx, ty = h['c'][0] + s * 14.0, h['c'][1] + h['h'][1] * 0.5
                top = max([q_[0] for q_ in self.geo.support([tx], [ty], h['z'][1] + 40.0)] + [h['z'][1] - 14.0]) if nm != 'checkpoint' else self.W.sites['ropes'][0][2] + 98.0
                W_(frm, (tx, ty, top + 3.0), TELE_SAG * math.hypot(frm[0] - tx, frm[1] - ty))
        self.st['markers']['B line'] = 'telegraph wires: bunker, pole (%.0f, %.0f), %s, checkpoint' % (ox, oy, 'pole (%.0f, %.0f)' % (ends[0][0], ends[0][1]) if ends else 'NO second pole')

    def marker_c(self):
        """flag C: a dead emergent tree, the host a strangler banyan grew round (its trunk inside the banyan's, its bare crown over the
        canopy)"""
        p = self.pole('c')
        if p is None: self.st['marker_drop']['C'] = 'no pole'; return
        import mv_stock as S
        for f in sorted((q for q in self.PL.items if '/hr_aztec_banyan_' in q.get('model', '') and not any(k in q['model'] for k in ('_roots', '_vines'))
                         and math.hypot(q['c'][0] - p[0], q['c'][1] - p[1]) < 1200.0), key=lambda q: math.hypot(q['c'][0] - p[0], q['c'][1] - p[1])):
            tr = min(f['h']); sc = min(SNAG_SC_MAX, (tr - 2.0) / 12.5)
            if sc < 1.4: continue
            x, y = f['c']; g = self.gz(x, y); z = g - SNAG_SINK * sc; top = z + 382.5 * sc
            if top < f['z'][1] + SNAG_GAIN: continue
            yaw = float(self.rng.uniform(0, 360))
            e = self.W.prop('dead_tree', x, y, z, yaw, scale=round(sc, 3), solid='0', reg=False, check=False, tag='offset', disableshadows='0',
                            fademindist='-1', fademaxdist='0', ring_ok=True)
            if e is None: continue
            self.marks.append(dict(id='C', kind='dead snag', o=(x, y, z), top=top, host=f.get('model', ''), sc=sc, yaw=yaw, model=S.mv('dead_tree')))
            self.st['markers']['C'] = 'dead snag x%.2f in the banyan at (%.0f, %.0f), top z %.0f over its crown %.0f' % (sc, x, y, top, f['z'][1])
            return
        self.st['marker_drop']['C'] = 'no banyan with room'

    def wing_lean(self, f):
        """(pt9, skink52: "straight upright defying physics ... meant to be 90 degree rotated resting against ruins") the torn wing lies with its root dug
        into the ground and its outer half over the broken crest of the ruined wall beside the crash: mv_wing.solve finds the contact at both ends on the
        real wall mesh. Solid (the model's own hulls), with a player clip over the part more than about 70 u up, so nobody walks up it onto the wall"""
        import mv_stock as S, mv_wing as WG, mv_ruins as RU, mv_open_edges as OE, primitives as P, mv_terrain as TER
        m = S.mv('c123_wing'); mm = OE.model_mesh(m); gz = {}
        if mm is None: self.st['marker_drop']['E'] = 'no wing mesh'; return
        def g(x, y):
            k = (round(x / 8.0), round(y / 8.0))
            if k not in gz: gz[k] = self.gz(k[0] * 8.0, k[1] * 8.0)
            return gz[k]
        soft = ('roots', 'ivy', 'vine', 'foliage', 'palm', 'dogwood', 'yucca', 'bush', 'plant', 'breaker_wall', 'foot_wall')       # (a wing may lie over plants)
        hit = lambda x, y, z0, z1: any(not any(q in h.get('model', '') for q in soft) for h in self.at(x, y, z0, z1, rad=4.0, skip=(f,)))
        walls = sorted((math.hypot(q[1] - f['c'][0], q[2] - f['c'][1]), q) for q in RU.BREAKERS if q[0] == 'wall')
        for d_, (_, x, y, an) in [w for w in walls if w[0] < 900.0]:
            u = np.array([math.cos(math.radians(an)), math.sin(math.radians(an))]); c = np.array([x, y]); a, b = c - u * RU.WALL_L / 2, c + u * RU.WALL_L / 2
            side = 1 if (f['c'][0] - x) * -u[1] + (f['c'][1] - y) * u[0] > 0 else -1
            T = [t for t in (np.asarray(q, float).reshape(-1, 3, 3) for q in self.W.view_solids) if len(t)]; T = np.concatenate([t[(np.abs(t[:, :, :2].mean(1) - c) < 420.0).all(1)] for t in T])
            r = WG.solve(mm[0], T, g, a, b, side, hit, want=(0.42, 40.0, -36.0, 130.0))          # (review, 24 Dec) dug in over its whole width, roll 36 with the slope; at 18 and 30 the uphill half of the torn end hung 48 and 30 u in the air
            if r is None: continue
            e = self.W.prop('c123_wing', *r['o'], r['yaw'], pitch=r['pitch'], roll=r['roll'], solid='6', reg=False, check=False, tag='offset', disableshadows='0', fademindist='-1', fademaxdist='0', ring_ok=True)
            if e is None: continue
            M = WG.rot(r['pitch'], r['yaw'], r['roll']); q = np.array([(xx, yy, zz) for xx, yy, zz in ((-205, -62, 26), (300, -62, 26), (300, 62, 26), (-205, 62, 26))], float) @ M.T + np.array(r['o'])
            V, F, mats = P.box((0, 0, 0), (1, 1, 1), mat=TER.CLIP); V = [tuple(q[(0, 1, 2, 3)[i % 4]] + np.array([0.0, 0.0, 0.0 if i < 4 else 170.0])) for i in range(8)]
            self.W.inner_clip(P._finish(V, F, mats))          # (playtest 10) none is written: who walks up the wing walks up the wing
            # (review, 24 Dec) the earth it ploughed up: a low bank round the torn end where it goes into the slope (mv_spoil.heap: solid, walkable, no two alike)
            import mv_spoil
            q = r['U']; h_ = np.array([zz - g(xx, yy) for xx, yy, zz in q]); far = np.hypot(q[:, 0] - x, q[:, 1] - y); k_ = (np.abs(h_) < 9.0) & (far > 160.0)
            if k_.any():
                ex, ey = q[k_][:, :2].mean(0); mv_spoil.heap(self.W, float(ex), float(ey), r['yaw'] + 180.0 - 82.0, r['yaw'] + 180.0 + 82.0, 56.0, 17.0, 40.0, 34.0, 9241, grass=0.35)
                self.st['wing_heap'] = [round(float(ex)), round(float(ey))]
            self.marks.append(dict(id='E', kind='leaning wing', o=r['o'], top=r['top'], host=f.get('model', ''), yaw=r['yaw'], pitch=r['pitch'], model=m))
            self.st['markers']['E'] = 'wing on the ruined wall at (%.0f, %.0f): pitch %.1f yaw %.0f roll %.0f, root %.0f u in the ground, torn edge over the ground strip by strip %s, crest gap %.1f u over %d points %.0f u apart, top z %.0f' % (x, y, -r['pitch'], r['yaw'], r['roll'], -r['root'], r['edge'], r['crest'], r['touch'], r['width'], r['top'])
            return
        self.st['marker_drop']['E'] = 'no ruined wall the wing can lean on'

    def marker_e(self):
        """flag E: a torn C-123 wing standing on its root in the burnt engine (the part of it under 110 u inside the engine's box)"""
        f = self.B.anchor('c123_engine', 1273, -1917, 400)
        if f is None: self.st['marker_drop']['E'] = 'no engine'; return
        if WING_LEAN: self.wing_lean(f); return
        import mv_stock as S
        m = S.mv('c123_wing'); lo, hi = self.W.B(m)
        g = self.gz(*f['c'])
        lat = np.array([(x, y, z) for (x, y0, y1, z0, z1) in WING_SEC for y in np.linspace(y0, y1, 7) for z in (z0, z1)])
        root = np.array([WING_SEC[0][0], 0.0, (WING_SEC[0][3] + WING_SEC[0][4]) / 2.0])
        best = (1e9, '')
        ca_, sa_ = math.cos(f['a']), math.sin(f['a'])
        for pitch, yaw, (du, dv) in [(p_, y_, o_) for p_ in WING_PITCH for y_ in range(0, 360, 15)
                                     for o_ in ((0, 0), (20, 0), (-20, 0), (0, 25), (0, -25), (35, 0), (-35, 0))]:
            if True:
                R = _rot(-pitch, yaw)
                Q = lat @ R.T
                cx_ = f['c'][0] + ca_ * du - sa_ * dv; cy_ = f['c'][1] + sa_ * du + ca_ * dv
                Q[:, 0] += cx_; Q[:, 1] += cy_
                # the root end (model -x) over a point of the engine (its centre, or off it along its axes), its lowest point 6 u
                # under the ground
                rootc = root @ R.T
                Q[:, 0] -= rootc[0]; Q[:, 1] -= rootc[1]
                dz = (g - 6.0) - Q[:, 2].min(); Q[:, 2] += dz
                low = Q[Q[:, 2] < g + WING_LOW]
                out_ = max(_rect_dist(qx, qy, f['c'][0], f['c'][1], math.degrees(f['a']), f['h'][0] - 1.0, f['h'][1] - 1.0) for qx, qy, _ in low)
                if out_ > 0.0:
                    if out_ < best[0]: best = (out_, 'root %.0f u out of the engine (pitch %.0f yaw %d)' % (out_, pitch, yaw))
                    continue
                high = Q[Q[:, 2] >= g + WING_LOW]
                hh = [q for qx, qy, qz in high[::3] for q in self.at(qx, qy, qz - 4, qz + 4, rad=4.0, skip=(f,))]
                if hh: best = (0.0, 'through %s' % hh[0].get('model', '?').split('/')[-1][:-5]); continue
                if any(self.geo.box_hits(qx, qy, 0.0, 6.0, 6.0, qz - 6.0, qz + 6.0, shrink=0.0) for qx, qy, qz in high[::3]): best = (0.0, 'mesh'); continue
                ox, oy, oz = cx_ - rootc[0], cy_ - rootc[1], dz
                e = self.W.prop('c123_wing', ox, oy, oz, float(yaw), pitch=-pitch, solid='0', reg=False, check=False, tag='offset', disableshadows='0',
                                fademindist='-1', fademaxdist='0', ring_ok=True)
                if e is None: continue
                self.marks.append(dict(id='E', kind='upright wing', o=(ox, oy, oz), top=float(Q[:, 2].max()), host=f.get('model', ''), yaw=yaw, pitch=-pitch, model=m))
                self.st['markers']['E'] = 'wing pitched %.0f yaw %d in the engine at (%.0f, %.0f), top z %.0f' % (pitch, yaw, f['c'][0], f['c'][1], Q[:, 2].max())
                return
        self.st['marker_drop']['E'] = 'no wing pose inside the engine (best: %s; engine box %.0f x %.0f)' % (best[1], 2 * f['h'][0], 2 * f['h'][1])

    # ---- R8a: cables
    def end(self, spec):
        if spec[0].startswith('@'):
            q = self.ends.get(spec[0])
            return (None, None) if q is None else ((q['x'], q['y']), q.get('f'))
        f = self.B.anchor(*spec)
        return (None, None) if f is None else (f['c'], f)

    @staticmethod
    def exit_pt(f, c, toward, out=3.0):
        """where the ray from c toward `toward` leaves footprint f (+ out u); c itself without a footprint"""
        if f is None:
            d = np.array(toward, float) - np.array(c, float); n = np.linalg.norm(d)
            return (c[0] + d[0] / n * 8.0, c[1] + d[1] / n * 8.0) if n > 1e-6 else tuple(c)
        d = np.array(toward, float) - np.array(f['c'], float); n = np.linalg.norm(d); d = d / max(n, 1e-6)
        lo_, hi_ = 0.0, math.hypot(*f['h']) + 2.0
        for _ in range(30):
            mid = (lo_ + hi_) / 2.0
            if _rect_dist(f['c'][0] + d[0] * mid, f['c'][1] + d[1] * mid, f['c'][0], f['c'][1], math.degrees(f['a']), f['h'][0], f['h'][1]) > 0.0: hi_ = mid
            else: lo_ = mid
        return (f['c'][0] + d[0] * (hi_ + out), f['c'][1] + d[1] * (hi_ + out))

    def lay_wire(self, P2, deck, hosts):
        """3D points of a ground wire along the plan path P2, or (None, why)"""
        out = []; prev = None
        dz = float(getattr(L, 'BRIDGE_DECK_Z', 56.0))
        for i, (x, y) in enumerate(P2):
            if deck and self.B._on_deck([(x, y)]):
                zs = dz; skip = tuple(q for q in self.at(x, y, dz - 4, dz + 40, rad=WIRE_R) if q.get('model', '').endswith('/truss_span.vmdl'))
            else:
                g = self.gz(x, y); zs = max(g, self.geo.support([x], [y], g + 24.0)[0][0]); skip = ()
                if zs < L.WATER_Z + 3.0: return None, 'water at (%.0f, %.0f)' % (x, y)
                if self.geo.wet is not None and self.geo.wet(x, y, hx=2, hy=2, yaw=0): return None, 'water at (%.0f, %.0f)' % (x, y)
            hit = [q for q in self.at(x, y, zs + 2.0, zs + 30.0, rad=WIRE_R + 0.5, skip=hosts + skip)]
            if hit: return None, 'blocked by %s at (%.0f, %.0f)' % (hit[0].get('model', '?').split('/')[-1][:-5], x, y)
            if self.geo.box_hits(x, y, 0.0, 2.5, 2.5, zs + 3.0, zs + 30.0, shrink=0.0): return None, 'mesh at (%.0f, %.0f)' % (x, y)
            if prev is not None and abs(zs - prev) > 0.9 * WIRE_STEP + 4.0: return None, 'step %.0f u at (%.0f, %.0f)' % (zs - prev, x, y)
            prev = zs
            out.append((x, y, zs + WIRE_R + WIRE_LIFT))
        return np.array(out), None

    def cable(self, spec):
        cid = spec['id']
        (ca, fa), (cb, fb) = self.end(spec['a']), self.end(spec['b'])
        if ca is None or cb is None: self.st['cable_drop'][cid] = 'no end (%s)' % (spec['a'][0] if ca is None else spec['b'][0]); return
        if math.hypot(cb[0] - ca[0], cb[1] - ca[1]) < 60.0: self.st['cables'][cid] = 'ends side by side: none needed'; return
        hosts = tuple(q for q in (fa, fb) if q is not None)
        rng = np.random.RandomState(sum(ord(ch) * 131 ** i for i, ch in enumerate(cid)) % (1 << 30))
        why = None; P3 = None
        # the wire leaves each end on the side facing the other end, or up to 70 deg round it (a kit item at the foot), and detours
        # through a mid point up to 260 u off the straight line
        tries = [(da, db, det) for det in (0.0, 50.0, -50.0, 100.0, -100.0, 170.0, -170.0, 260.0, -260.0)
                 for (da, db) in ((0, 0), (35, 0), (-35, 0), (0, 35), (0, -35), (70, 0), (-70, 0), (0, 70), (0, -70))]
        for da, db, det in tries:
            a = self.exit_pt(fa, ca, _turn(ca, cb, da)); b = self.exit_pt(fb, cb, _turn(cb, ca, db))
            L2 = math.hypot(b[0] - a[0], b[1] - a[1])
            if L2 > WIRE_MAX or L2 < 24.0: why = 'length %.0f' % L2; continue
            ax, ay = a; bx, by = b; ux, uy = (bx - ax) / L2, (by - ay) / L2
            way = [(ax, ay)] + ([((ax + bx) / 2.0 - uy * det, (ay + by) / 2.0 + ux * det)] if det else []) + [(bx, by)]
            P2 = []
            for (x0, y0), (x1, y1) in zip(way[:-1], way[1:]):
                n = max(2, int(math.ceil(math.hypot(x1 - x0, y1 - y0) / WIRE_STEP)))
                for k in range(n): P2.append((x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n))
            P2.append(way[-1])
            P2 = np.array(P2); t = np.linspace(0, 1, len(P2))
            amp = rng.uniform(3.0, 9.0); ph = rng.uniform(0, 6.3); kf = rng.uniform(2.0, 5.0)
            off = amp * np.sin(math.pi * t) * np.sin(ph + t * kf * math.pi)          # the wire wanders a few units, pinned at its ends
            P2[:, 0] += -uy * off; P2[:, 1] += ux * off
            P3, why = self.lay_wire([tuple(q) for q in P2], spec.get('deck', False), hosts)
            if P3 is not None: break
        if P3 is None: self.st['cable_drop'][cid] = why; return
        site = cid[0].lower()
        # each end climbs to its host: a short riser into the side of the radio / bunker / crate it serves
        P3 = np.vstack([[P3[0][0], P3[0][1], P3[0][2] + 5.0], P3, [P3[-1][0], P3[-1][1], P3[-1][2] + 5.0]])
        self.tube_add(site, CABLE_MAT, P3, WIRE_R, sides=5, kind='wire', cid=cid)
        self.st['cables'][cid] = '%.0f u%s' % (float(np.sum(np.linalg.norm(np.diff(P3, axis=0), axis=1))),
                                                 (' (detour %.0f, ends %+d / %+d deg)' % (det, da, db)) if (det or da or db) else '')

    # ---- R8b lights, R8c mud spots, the meshes
    def write_lights(self):
        out = []
        for q in self.B.lights + self.extra_lights:
            x, y, z = q['o']
            self.W.lamp(x, y, z, q.get('lm', LIGHT_LM), LIGHT_COL, rng_=q.get('rng', LIGHT_RANGE))
            out.append(dict(q, lm=q.get('lm', LIGHT_LM), col=LIGHT_COL, rng=q.get('rng', LIGHT_RANGE)))
        self.st['lights'] = len(out)
        self.W.dress_mil_lights = out

    def mud(self):
        """W.mud_spots (mv_litter's MUD fans, R8c): dicts x, y, r, dir (deg, the fan's direction) at hut doors, helipad edges and
        gun-pit mouths near the flags and the bases. mv_litter tests every patch itself (flag rings, water, slope, stone, floors)"""
        W = self.W; spots = list(getattr(W, 'mud_spots', None) or [])
        cen = [c for _, _, c in L.FLAGS] + [L.CT_BASE, L.T_BASE]
        half = {'hooch_a': 110.0, 'hooch_b': 90.0, 'hooch_c': 130.0, 'camp_hut': 130.0}
        new = []
        for f in self.PL.items:
            nm = f.get('model', '').split('/')[-1][:-5]
            if not any(math.hypot(f['c'][0] - c[0], f['c'][1] - c[1]) < 1100.0 for c in cen): continue
            if nm in half:
                a = f['a']; d = half[nm] + 30.0
                new.append(dict(x=f['c'][0] + math.cos(a) * d, y=f['c'][1] + math.sin(a) * d, r=70.0, dir=math.degrees(a), src='door ' + nm))
            elif nm == 'psp_pad':
                for k, (hx, hy) in enumerate(((f['h'][0], 0.0), (-f['h'][0], 0.0), (0.0, f['h'][1]), (0.0, -f['h'][1]))):
                    a = f['a']; c_, s_ = math.cos(a), math.sin(a); ex, ey = c_ * hx - s_ * hy, s_ * hx + c_ * hy; n_ = math.hypot(ex, ey)
                    new.append(dict(x=f['c'][0] + ex + ex / n_ * 20.0, y=f['c'][1] + ey + ey / n_ * 20.0, r=64.0, dir=math.degrees(math.atan2(ey, ex)), src='pad edge'))
        for m in (W.sites.get('mounts') or []):
            st_ = m.get('seat')
            if st_: new.append(dict(x=st_[0], y=st_[1], r=56.0, dir=(m.get('yaw') or 0.0) + 180.0, src='gun pit ' + str(m.get('kind'))))
        for q in self.PL.items:           # the flag nests' tripods (the A DShK, the B M2s): the gunner's side
            nm = q.get('model', '').split('/')[-1][:-5]
            if nm in ('dshk_tripod', 'm2_tripod', 'dshk_mount', 'm63_mount'):
                a = q['a'] + math.pi
                new.append(dict(x=q['c'][0] + math.cos(a) * 50.0, y=q['c'][1] + math.sin(a) * 50.0, r=56.0, dir=math.degrees(a), src='gun pit ' + nm))
        for q in self.B.placed:            # the E gun pit's ready cans
            if q['id'] == 'E5' and q['m'] == 'can': new.append(dict(x=q['o'][0], y=q['o'][1], r=50.0, dir=None, src='gun pit E5')); break
        kept = []
        for s in new:
            if any(math.hypot(s['x'] - t['x'], s['y'] - t['y']) < 60.0 for t in kept + [dict(x=float(v['x'] if isinstance(v, dict) else v[0]), y=float(v['y'] if isinstance(v, dict) else v[1])) for v in spots]): continue
            kept.append(s)
        W.mud_spots = spots + kept
        self.st['mud_spots'] = len(kept)

    def mark_spots(self):        # (r6 review) not marks(): __init__ sets self.marks = [] (the R9 markers), which hid the method
        """(round 6) W.mud_spots entries for mv_overlay.build_marks (mv_litter's mud fans skip them): kind 'track' per vehicle (V10:
        its centre, heading, half extents, tread kind and width; the registered footprints W.PL.items plus W.wrecks when mv_places
        fills it) and kind 'sand' per sandbag wall (V17: centre, heading, half extents). No props, no random draws: the clusters, cables
        and mud spots come out as before"""
        W = self.W; out = []; seen = []
        def dup(x, y): return any(math.hypot(x - a, y - b) < 60.0 for a, b in seen)
        if R6_TRACKS:
            for f in self.PL.items:
                m = f.get('model', ''); vk = veh_kind(m)
                if vk is None or min(f['h']) <= 0 or dup(*f['c']): continue
                seen.append(tuple(f['c']))
                out.append(dict(kind='track', x=f['c'][0], y=f['c'][1], yaw=math.degrees(f['a']), hx=f['h'][0], hy=f['h'][1], typ=vk[0], tw=vk[1],
                                src=m.split('/')[-1][:-5]))
            for w in getattr(W, 'wrecks', None) or []:
                try:
                    if isinstance(w, dict): m = w.get('model', '') or ''; o = w.get('o') or (w.get('x'), w.get('y')); yw = float(w.get('yaw', 0.0) or 0.0)
                    else: m, o, yw = w[0], (w[1], w[2]), float(w[3] if len(w) > 3 and w[3] is not None else 0.0)
                    vk = veh_kind(m)
                    if vk is None or dup(float(o[0]), float(o[1])): continue
                    lo, hi = W.B(m); seen.append((float(o[0]), float(o[1])))
                    out.append(dict(kind='track', x=float(o[0]), y=float(o[1]), yaw=yw, hx=(hi[0] - lo[0]) / 2, hy=(hi[1] - lo[1]) / 2, typ=vk[0], tw=vk[1],
                                    src='wreck ' + m.split('/')[-1][:-5]))
                except Exception:
                    self.st['wreck_unread'] = self.st.get('wreck_unread', 0) + 1
        if R6_SPILL:
            for f in self.PL.items:
                m = f.get('model', ''); nm = m.split('/')[-1]
                if 'sandbag' not in nm or min(f['h']) <= 0: continue
                out.append(dict(kind='sand', x=f['c'][0], y=f['c'][1], a=math.degrees(f['a']), hx=f['h'][0], hy=f['h'][1], src=nm[:-5]))
        W.mud_spots = list(getattr(W, 'mud_spots', None) or []) + out
        self.st['track_spots'] = sum(1 for q in out if q['kind'] == 'track'); self.st['sand_spots'] = sum(1 for q in out if q['kind'] == 'sand')


    def write_meshes(self):
        if not self.tubes: return
        import vmesh
        for (site, mat), parts in sorted(self.tubes.items()):
            V, F, UV = [], [], []
            for v, f, uv in parts:
                o = len(V); V += v; F += [[i + o for i in fc] for fc in f]; UV += uv
            vmesh.mesh_node(vmesh.polymesh_open(V, F, [mat] * len(F), uvs=UV, smooth=70.0), self.W.group, bake=False, shadows=True,
                            visexclude=True, physics='none', smoothing=70.0)
            self.st['meshes'] += 1; self.st['mesh_tris'] += sum(len(f) - 2 for f in F)

    def run(self):
        if R5_MARKERS:
            for fn in (self.marker_a, self.marker_b, self.marker_c, self.marker_e): fn()
        for q in self.B.placed:
            if q.get('m') == 'radio': self.ends.setdefault('@radio_%s' % q['id'][:2], dict(x=q['o'][0], y=q['o'][1], f=None))
        if R5_CABLES:
            for c in CABLES: self.cable(c)
        if R5_LIGHTS: self.write_lights()
        if R5_MUD: self.mud()
        if R6_TRACKS or R6_SPILL: self.mark_spots()                  # (round 6) after the mud spots: theirs come out as before
        self.write_meshes()
        self.W.dress_mil_meshes = self.rec; self.W.dress_mil_markers = self.marks
        self.B.stats['r5'] = self.st


def _tilt(ga, gb, yaw):
    """(pitch, roll) deg that lay a model turned by yaw onto the plane z = ga x + gb y + c (Source angles: +pitch dips +x, +roll lifts +y)"""
    a = math.radians(yaw); c, s = math.cos(a), math.sin(a)
    sx = ga * c + gb * s; sy = -ga * s + gb * c
    return -math.degrees(math.atan(sx)), math.degrees(math.atan(sy))


def _plan_overlap(f, q):
    """plan overlap of footprint f with laid item q (oriented boxes, 0.5 u shrink: touching is fine)"""
    import placer
    g = dict(c=q['cxy'], h=(q['hx'] - 0.5, q['hy'] - 0.5), a=math.radians(q['yaw']), z=(0.0, 1.0))
    return placer.Placer.overlap(f, g)


def Placer_overlap(f, g):
    import placer
    return placer.Placer.overlap(f, g)


def _rect_centre(lo, hi, ang):
    c, s = math.cos(ang), math.sin(ang)
    mx, my = (lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0
    return (c * mx - s * my, s * mx + c * my)


def build(W, geo=None, only=None):
    """place the flag sites' military dressing -> stats dict. MV_DRESS_MIL=0: off. geo: a Geo to use instead of W's (the test harness)"""
    if os.environ.get(ENV, '1') == '0': return dict(off=True)
    global LAST
    B = Builder(W, geo)
    LAST = B
    st = B.run(only)
    st['dropped_n'] = len(st['dropped'])
    W.dress_mil = B.placed
    out = dict(props=st['props'], clusters=st['clusters'], solid=st['solid'], tris=st['tris'], by_site=st['by_site'], dropped=st['dropped'])
    if 'r5' in st: out['r5'] = st['r5']
    if st.get('relaxed'): out['relaxed'] = st['relaxed']
    if st.get('through'): out['through'] = st['through']
    return out


LAST = None
