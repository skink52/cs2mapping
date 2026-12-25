"""mg_monsoon overhaul 7 round 3 (r3m, skink52: "theres a pretty clear absence of.. presence? like, military equipment, boxes etc around
the flags. make sure placement is accurate, not in ground, over paths, illogical. the temple would probably have supplies and things
within it. cs2 props are the gold standard here."): temple D as an NVA forward depot.

The story (design: r3m design_military.md section 3.4): an NVA battalion uses the temple as a supply depot and rest area. Rice,
ammunition and weapon crates are stored in the dry roofed C2 gallery, its four corner pavilions and the two libraries; the old French
(EFEO) dig's tools lie about; the garrison sleeps in gallery bays; the DShK on C1 has its ready ammunition; the outer court has a
cooking point and a dump against the gallery plinth.

Clusters follow how Valve dresses (decomposed from its own assemblies): 3-8 items of mixed size, backs flush to a wall (1 u),
tallest at the back stepping down toward the walk, stacks of 2-3 with small offsets and turns, small items ON something, a ground
sheet or pallet under a dump, recipes repeated by kit (mirrored, re-ordered, re-skinned), never by copy.

Placement is measured, not trusted: every item is seated at build time against the real geometry World holds (W.view_solids: every
visible solid world mesh; the terrain through layout.height):
- the wall face is found by a horizontal ray at the item's own position (so a moved wall moves the cluster with it), and must run
  the whole width of the item +- OPEN_MARGIN (no item in or beside an opening);
- the footprint (corners + 3 x 3 grid) must rest on one surface within SEAT_GAP (no float, no bury), with nothing inside the box
  (sills, benches, steps, ceilings) and no wall crossing its edges (edge rays at three heights);
- it must touch no registered prop footprint (foliage / vines ignored) and keep off the hard keep-outs (flag pole 120 u + cloth line,
  flag spawns 56 u, the aid prompt, the DShK seat, gopura passages, breaches, the causeway, the C1 stairs);
- gallery items reach at most GALLERY_DEPTH (34 u) off the outer wall; library aisles stay 56+ u wide. (Gen 7a, measured: the walk is
  93 u from the wall to the pillar bases and 112 to the kerb, so a 34-u item leaves 59+ u in front of a pillar and 78 between them;
  round 5 adds the WALK_CLEAR test, below.)
An item that fails slides along its wall in 4 u steps inside its span; if nothing fits it is dropped (counted, never forced).

Gameplay: items under 30 u and everything loose are solid "0". A box over 30 u is solid only when its back is flush (<= 2 u) to the
wall it stands against (cover-neutral).

Round 5 B1 (PLAN_R5 R7, 22 Dec 2026; each change has its own switch, default on):
- MV_DRESS_TEMPLE_R7: denser gallery bays (6-10 items, by the keyword recipes in RECIPES: "a planned space beats random attractive props"),
  an occupant story (sleeping bays on a camp mattress with a pillow, a rolled blanket, his pack, a box table with a lamp and a cup, a
  kettle; a cooking point; a signallers' corner with the radio on an ammunition box; the French dig's tools stood against the wall), two
  new bays (N 2880-2952 comms, E 700-740 ammunition), and a walk test: a gallery floor item keeps WALK_CLEAR of floor in front of it to
  the nearest pillar base or kerb (rays at floor +4 / +40). tarp_01f (the near-invisible ground sheet, 6,466 tris, non-uniformly
  scaled) is gone; the mattress is survival_mattress_01 at a uniform 0.66 (31.7 u deep, 63 long, 5.3 thick: instanced).
  T7e (outer court dump) was re-tried with pallet_s at 1.0 / 0.75 / 0.6: every spot in its bed is a fern's (aztec_fern_style_a_01 at
  (2733, 1570)) or the wall corner stone's, so it stays dropped (counted).
- MV_DRESS_TEMPLE_FADE (perf A6, the scenario-D fade classes): small clutter (largest side under SMALL_DIM) is ground cover and fades at
  FADE_GROUND (2,000-2,500); everything else gets no fade (fademindist -1, fademaxdist 0) so it merges into the aggregates (Valve's
  maps fade nothing; every faded prop is its own scene object). =0: the round 3 classes (900-1,300 / 1,600-2,400 / 2,600-3,600, rooms
  1,200-1,800).
- MV_DRESS_TEMPLE_SHADOW (perf A1, SHADOW_H): nothing under the gallery, pavilion or library roofs casts a sun shadow (the roof shades it;
  every caster is redrawn per cascade); open-air clusters (T6 on the C1 terrace, T7e) keep SHADOW_H (40 u). =0: SHADOW_H everywhere.
- MV_DRESS_TEMPLE_WOOD: ammo_box_01 always takes its 'wood' skin. Its painted_wood colour map is a near-white tint mask (mv_dress_mil's
  finding), and World.prop writes rendercolor 255 255 255, so the painted skins would be white in game too, not only in the renderer.

Round 6 E1 (PLAN_R6, 22 Dec 2026; simulated, the colour itself to be judged in game):
- MV_DRESS_TEMPLE_OD: the depot's near-white items take colour. Two ammo_box_01 in three (by a hash of their spot) take the painted
  skin with an olive-drab rendercolor (OD_BOX: the painted_wood colour map is a near-white tint mask, ~0.68 grey, which rendercolor
  multiplies: ~82 87 55, US olive drab); the third keeps bare 'wood'. The cable drum's field wire (its tint-masked cable, grey 135)
  takes OD_WIRE, a dark olive. mv_tint leaves both alone (it only tints rendercolor 255 255 255). =0: round 5 (every box 'wood' with
  MV_DRESS_TEMPLE_WOOD, the drum as it is).

build(W) -> stats dict; MV_DRESS_TEMPLE=0 switches it off. bounds_table() gives the stock bounds (mv_stock merges it).
AI-generated (Claude) for skink52, 21 Dec 2026 (round 5 B1: 22 Dec). Unit tested against the gen-6 geometry (harness r3m/temple) and the
gen 7a geometry (harness r5b/R7_depot); not compiled, not seen in game."""
import os, math, zlib
import numpy as np
import layout as L

ENV = 'MV_DRESS_TEMPLE'
BOX = (1650.0, 300.0, 3550.0, 2000.0)          # the C3 enclosure
SEAT_GAP = 3.0            # every footprint probe within this of the support (no float); the highest support decides z (no bury)
BACK_GAP = 1.0            # back of an item off its wall
FLUSH = 2.0               # a solid box's back at most this off the wall
OPEN_MARGIN = 24.0        # the wall must continue this far past each side of a wall item (doors, gopuras, windows)
CORNER_DEPTH = 48.0       # the corner pavilions' crate cube (the corner is wider: 58 u of walk stays)
GALLERY_DEPTH = 34.0      # gallery items: at most this far off the outer wall (the walk is 102 u to the kerb, 110 to the pillars)
OVERHANG = 5.0           # a stacked item's corners at most this past its base (its centre always over the base)
SACKS_SOLID = os.environ.get('MV_SACKS_SOLID', '1') != '0'     # (25 Dec, skink52) piles of rice sacks are solid (Valve's own hulls follow the sacks)
SACK_PILES = ('sack2', 'sack3', 'dsack1', 'dsack2')
SOLID_H = 30.0            # boxes over this are cover: solid only when flush
SHADOW_H = 40.0           # open-air items this tall and over cast a sun shadow (round 5: nothing under a roof does, MV_DRESS_TEMPLE_SHADOW)
WALK_CLEAR = 58.0         # (round 5) a gallery floor item leaves this much floor in front of it (gen 7a: 59.7 u was the tightest round 3 item)
SMALL_DIM = 20.0          # (round 5, perf A6) items whose largest side is under this are ground cover: FADE_GROUND
FADE_GROUND = ('2000', '2500')
FADE_NONE = ('-1', '0')   # no fade: merges into the aggregates
OD_BOX = '120 128 82'     # (round 6 E1) rendercolor on ammo_box_01's painted (tint-mask) skin: olive drab
OD_WIRE = '92 98 66'      # (round 6 E1) rendercolor on the cable drum: dark olive field wire
IGNORE = ('ivy', 'vine', 'grass', 'moss', 'roots', 'decal', 'overlay', 'weeds', 'lightshaft',
          'candle', 'floor_relief', 'paver')   # footprints that never block (flat or hanging); candles: handled by keep-outs.
# (round 6B, gen 8 blocker) mv_temple's soft zone keep-outs (keepout/zone_temple: the whole C2 terrace, keepout/zone_aid_d) keep the
# jungle and the aid search off the terrace; they are not obstacles for the depot (its own flag / spawn / aid / seat keep-outs are in
# _keepouts). Gen 8 dropped 147 of 166 items on the terrace box. Only keepout/zone_temple is soft: the stairs, doorstep, gopura and seat
# keep-outs stay hard, so do W.keep's default 'keepout/zone.vmdl' (a plain 'keepout/zone' match would take those too) and
# keepout/zone_aid_d, which mv_temple reserves for the aid crate and its prompt "before the dressing".
# MV_DRESS_TEMPLE_ZONE_SOFT=0 gives the gen 8 behaviour; =all also softens zone_aid_d (the gen 8 review's harness variant).
SOFT_ZONE = ('keepout/zone_temple',)
SOFT_ZONE_ALL = ('keepout/zone_temple', 'keepout/zone_aid_')
# ferns, leaf plants and bushes DO block (within 55 % of their footprint; trees' canopy boxes never): a crate through a fern reads
# as dropped in by a tool (render, round 2)
PLANTS = ('fern', 'foliage', 'leaf', 'taro', 'bush', 'shrub', 'banyan', 'palm', 'plant')

# ---------------------------------------------------------------- models: key -> (path, lo, hi, LOD0 tris, skins). Verified in pak01
# (r3m catalogue: opened from pak01, bounds measured from the mesh), except ours (models/mv/...: out/addon)
STOCK = {
    'ab_l': ('models/generic/ammo_box_01/ammo_box_01_large.vmdl', (-12, -36, 0), (12, 36.1, 12.1), 580, ('painted_wood', 'wood', 'painted_wood_wood_blend', 'painted_wood_wood_dust_blend', 'painted_wood_dust_blend')),
    'ab_m': ('models/generic/ammo_box_01/ammo_box_01_medium.vmdl', (-12, -24, 0), (12, 24, 12.1), 435, ('painted_wood', 'wood', 'painted_wood_wood_blend', 'painted_wood_wood_dust_blend', 'painted_wood_dust_blend')),
    'ab_s': ('models/generic/ammo_box_01/ammo_box_01_small.vmdl', (-12, -12, 0), (12, 12, 12.1), 400, ('painted_wood', 'wood', 'painted_wood_wood_blend', 'painted_wood_wood_dust_blend', 'painted_wood_dust_blend')),
    'cw_a': ('models/generic/crate_wooden_01/crate_wooden_01_a.vmdl', (-22.3, -22.2, 0), (21.7, 21.8, 44), 770, ('No_Tint', 'Wood_Dirt_Blend', 'Wood_Dirt_Directional_Dust')),
    'cw_b': ('models/generic/crate_wooden_01/crate_wooden_01_b.vmdl', (-22.2, -22.1, 0), (21.8, 21.9, 22), 682, ('No_Tint', 'Wood_Dirt_Blend', 'Wood_Dirt_Directional_Dust')),
    'cw_c': ('models/generic/crate_wooden_01/crate_wooden_01_c.vmdl', (-10.9, -21.9, 0), (11.1, 22.1, 22), 484, ('No_Tint', 'Wood_Dirt_Blend', 'Wood_Dirt_Directional_Dust')),
    'cw_d': ('models/generic/crate_wooden_01/crate_wooden_01_d.vmdl', (-22.1, -35.9, 0), (21.9, 36.1, 43.9), 848, ('No_Tint', 'Wood_Dirt_Blend', 'Wood_Dirt_Directional_Dust')),
    'cw_e': ('models/generic/crate_wooden_01/crate_wooden_01_e.vmdl', (-22.1, -35.9, 0), (21.9, 36.1, 22), 756, ('No_Tint', 'Wood_Dirt_Blend', 'Wood_Dirt_Directional_Dust')),
    'anc': ('models/props/de_ancient/ancient_crates/ancient_crate_assembly_100x100_01.vmdl', (-51.1, -51.4, -0.3), (50.8, 54.9, 74.7), 9372, ('painted_wood_wet', 'bare_wood_wet')),
    'cloth': ('models/generic/crate_supply_cloth_01/crate_supply_cloth_01.vmdl', (-41, -40.8, 5.3), (40.8, 41, 76.3), 7500, ('default',)),
    'sack': ('models/props/de_dust/hr_dust/dust_flour_sack/dust_flour_sack.vmdl', (-19.4, -13.9, 0), (19.2, 13.6, 8.9), 387, ()),
    'sack3': ('models/props/de_dust/hr_dust/dust_flour_sack/dust_flour_sack_stack_01.vmdl', (-14.9, -53.7, -0.1), (14.9, 53.7, 40.5), 4257, ()),
    'sack2': ('models/props/de_dust/hr_dust/dust_flour_sack/dust_flour_sack_stack_02.vmdl', (-14.9, -47.4, 0), (15.7, 47.4, 19.6), 2228, ()),
    'dsack1': ('models/props/de_dust/hr_dust/dust_detruis_sacks/dust_detruis_sack_01.vmdl', (-17.1, -19.6, 0.1), (17.1, 19.6, 42.1), 4400, ()),
    'dsack2': ('models/props/de_dust/hr_dust/dust_detruis_sacks/dust_detruis_sack_02.vmdl', (-16.2, -20.5, -0.1), (16, 18.6, 46.5), 3128, ()),
    'pallet': ('models/props/de_dust/hr_dust/dust_wood_pallet/dust_wood_pallet_01.vmdl', (-32.5, -37.4, -0.7), (32.5, 37.4, 8), 988, ()),
    'pallet_s': ('models/props/de_dust/hr_dust/dust_wood_pallet/dust_wood_pallet_01_small.vmdl', (-27.2, -26.1, -0.5), (27.2, 26.1, 5.9), 988, ()),
    'pallet_b': ('models/props/de_dust/hr_dust/dust_wood_pallet/dust_wood_pallet_broken.vmdl', (-32.6, -38.4, -2.5), (32.6, 38.4, 15.7), 750, ()),
    'pallet_st': ('models/props/de_dust/hr_dust/dust_wood_pallet/dust_wood_pallet_stack_01.vmdl', (-34.1, -37.4, -0.7), (35.4, 39.2, 24.4), 2964, ()),
    'lamp': ('models/props/cs_italy/it_lantern1.vmdl', (-5, -5, -10.9), (5, 5, 13), 314, ()),
    'lamp_off': ('models/props/cs_italy/it_lantern1_off.vmdl', (-5, -5, -10.9), (5, 5, 13), 314, ()),
    'tarp': ('models/de_overpass/junk/tarp_01/tarp_01f.vmdl', (-40.2, -40, 0.1), (39.5, 43.4, 6.4), 6466, ('default', 'cleanup')),
    'tarp2': ('models/generic/tarp_kit_01/tarp_02.vmdl', (-54.4, -51.3, -52.3), (51.1, 31.8, 3.2), 1326, ()),
    'gsheet': ('models/ar_shoots/shoots_tarp/shoots_tarp.vmdl', (-33.6, -28.6, 0.1), (34.4, 44.9, 6.4), 2678, ()),
    'bag': ('models/de_overpass/furniture/interior_sleeping_bag_001/interior_sleeping_bag_001c.vmdl', (-10.1, -7.4, -7.2), (10.1, 7.4, 7.2), 1743, ()),
    'bucket': ('models/generic/garden_kit_01/metal_bucket_01_a.vmdl', (-8.5, -7.5, 0), (8.5, 8.4, 16), 1638, ()),
    'wbucket': ('models/cs_italy/props/bucket/wood_bucket_1.vmdl', (-12.9, -14.8, 0), (13.7, 12.8, 26.2), 3876, ()),
    'basket_f': ('models/props/de_aztec/hr_aztec/aztec_archaeology/aztec_archaeology_tools_leather_basket_01_full.vmdl', (-8.3, -7.4, 0), (8.7, 7.3, 10.5), 920, ()),
    'basket_e': ('models/props/de_aztec/hr_aztec/aztec_archaeology/aztec_archaeology_tools_leather_basket_01_empty.vmdl', (-8.3, -7.4, 0), (8.7, 7.3, 10.5), 920, ()),
    'mbucket': ('models/props/de_aztec/hr_aztec/aztec_archaeology/aztec_archaeology_tools_metal_bucket_01_full.vmdl', (-6.2, -7.1, 0), (6.2, 7.1, 20.9), 922, ()),
    'shovel': ('models/props/de_aztec/hr_aztec/aztec_archaeology/aztec_archaeology_tools_shovel_01.vmdl', (-4.8, -3.2, 0), (4.8, 0, 53.9), 1140, ()),
    'hoe': ('models/props/de_aztec/hr_aztec/aztec_archaeology/aztec_archaeology_tools_hoe_01.vmdl', (-4.9, -1.2, 0), (4.9, 9.9, 60.9), 460, ()),
    'pick': ('models/props/de_aztec/hr_aztec/aztec_archaeology/aztec_archaeology_tools_rock_pick_01.vmdl', (-3.6, -1, 0), (5.3, 0.7, 20.6), 240, ()),
    'sifter': ('models/props/de_aztec/hr_aztec/aztec_archaeology/aztec_archaeology_tools_sifter_01.vmdl', (-16.8, -12.1, 0), (14.8, 12, 4.3), 676, ()),
    'notebook': ('models/props/de_aztec/hr_aztec/aztec_archaeology/aztec_archaeology_tools_notebook_01.vmdl', (-4.6, -6.1, 0), (5.1, 6.1, 1.5), 255, ()),
    'vase1': ('models/props/de_aztec/hr_aztec/aztec_pottery/aztec_pottery_vase_01.vmdl', (-11.3, -11.3, 0), (11.3, 11.3, 15.3), 960, ()),
    'vase3': ('models/props/de_aztec/hr_aztec/aztec_pottery/aztec_pottery_vase_03.vmdl', (-8.6, -8.6, 0), (8.6, 8.6, 20.3), 576, ()),
    'bowl2': ('models/props/de_aztec/hr_aztec/aztec_pottery/aztec_pottery_bowl_02.vmdl', (-11.5, -11.5, 0), (11.5, 11.5, 8.9), 576, ()),
    'bowl4': ('models/props/de_aztec/hr_aztec/aztec_pottery/aztec_pottery_bowl_04_broken.vmdl', (-16.2, -16.3, -0.6), (17.1, 11, 11), 870, ()),
    'ibox': ('models/cs_italy/crate/italy_wood_box_1.vmdl', (-15.3, -27.6, -0.6), (15.3, 27.6, 25.7), 1604, ()),
    'covered': ('models/de_overpass/crate/wood_crate_covered_1.vmdl', (-20.9, -21, 0.1), (22, 21.1, 41.4), 724, ('fabric', 'default')),
    'grain_a': ('models/props/de_dust/grainbasket01a.vmdl', (-19.4, -19.4, -0.2), (19.4, 19.4, 42.3), 262, ()),
    'grain_b': ('models/props/de_dust/grainbasket01b.vmdl', (-19.4, -19.4, -0.2), (19.4, 19.4, 40.0), 274, ()),
    'drum': ('models/generic/barrel_kit_01/barrel_01_a.vmdl', (-17.5, -17.5, 0), (17.5, 17.5, 48), 956, ('default', 'tint_default', 'tint_clean')),
    # (round 5 R7) the occupants' kit. Verified in pak01 (exported with Source2Viewer, bounds and triangles measured from the export in
    # model space; physics and skins read from the vmdl_c: every one has physics and none has a material group)
    'mattress': ('models/props/hr_massive/survival_mattress/survival_mattress_01.vmdl', (-24, -48, -0.1), (24, 48, 8.1), 1808, ()),   # flat top 8.1
    'pillow': ('models/props/de_mirage/pillow_a.vmdl', (-10.0, -8.9, -0.4), (7.9, 7.9, 5.7), 256, ()),
    'kettle': ('models/props/gg_tibet/dishteakettle.vmdl', (-12.8, -7.1, -0.1), (6.9, 7.1, 13.7), 428, ()),
    'cpot': ('models/props/de_dust/hr_dust/dust_pottery/terracotta_pot_01.vmdl', (-10.5, -10.5, 0), (10.5, 10.5, 12.5), 1164, ()),
    'cup': ('models/props/de_aztec/hr_aztec/aztec_pottery/aztec_pottery_cup_01.vmdl', (-5.7, -5.7, 0), (5.7, 5.7, 7.2), 384, ()),
    'bowl1': ('models/props/de_aztec/hr_aztec/aztec_pottery/aztec_pottery_bowl_01.vmdl', (-11.5, -11.5, -0.1), (11.5, 11.5, 7.6), 792, ()),
    'radio': ('models/props/de_inferno/hr_i/inferno_vintage_radio/inferno_vintage_radio.vmdl', (-10, 0, -6), (10, 12, 6), 1115, ()),
    'spool': ('models/de_overpass/cable_spool/mesh/cable_spool.vmdl', (-5.4, -11.1, 2.9), (5.4, 11.1, 25.1), 2752, ()),
    'stash': ('models/props/coop_cementplant/coop_ammo_stash/coop_ammo_stash_full.vmdl', (-7.7, -21.1, -0.1), (8.5, 15.1, 17.9), 3934, ()),
}
MATTRESS_SC = (0.66, 0.66, 0.66)    # 31.7 deep x 63.4 x 5.3: inside GALLERY_DEPTH; uniform, so it stays instanced
# ours (models/mv/<name>/<name>.vmdl, bounds from out/props.json at run time; these are the gen-6 values, for the tri / stats tables)
OURS = {'rice_basket': ((-21.2, -21.2, 0.0), (21.2, 21.2, 35.9)), 'water_jar': ((-23.0, -23.0, 0.0), (23.0, 23.0, 50.0)),
        'rucksack': ((-11.9, -8.9, 0.0), (5.8, 5.8, 19.8)), 'ammo_can': ((-7.5, -3.8, 0.0), (7.5, 3.8, 10.9)),
        'ammo_crate': ((-19.3, -9.0, 0.0), (19.3, 8.0, 14.0)), 'rocket_crate': ((-42.0, -15.0, -0.3), (42.0, 31.0, 28.3))}
TRIS = {'ammo_can': 252, 'rucksack': 408, 'water_jar': 206, 'nva': 636}   # LOD0 of ours (out/props.json) / ext (its SMD)
EXT = {'nva': ('models/mv/ext/nva_ammo_case/nva_ammo_case.vmdl', (-15.7, -35.3, 0.0), (15.2, 35.5, 15.1)),
       'nva_open': ('models/mv/ext/nva_ammo_case_open/nva_ammo_case_open.vmdl', (-28.4, -35.4, 0.0), (14.9, 35.4, 40.3))}


def bounds_table():
    """stock bounds this module adds to mv_stock's table (placer, check_play, check_world)"""
    t = {v[0]: (tuple(float(a) for a in v[1]), tuple(float(a) for a in v[2])) for v in STOCK.values()}
    return t


def model_of(key):
    if key in STOCK: return STOCK[key][0]
    if key in EXT: return EXT[key][0]
    return 'models/mv/%s/%s.vmdl' % (key, key)


# ================================================================ geometry: rays against the world triangles
class Geo:
    """vertical and horizontal rays against world triangles (n,3,3) near BOX, plus the terrain (layout.height) as a surface"""
    def __init__(self, T, box=BOX, cell=48.0, pad=160.0, ground=True):
        T = np.asarray(T, float).reshape(-1, 3, 3)
        x0, y0, x1, y1 = box
        mn = T[:, :, :2].min(1); mx = T[:, :, :2].max(1)
        sel = (mx[:, 0] >= x0 - pad) & (mn[:, 0] <= x1 + pad) & (mx[:, 1] >= y0 - pad) & (mn[:, 1] <= y1 + pad)
        T = T[sel]
        nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ln = np.linalg.norm(nrm, axis=1); ok = ln > 1e-9
        self.T = T[ok]; self.N = nrm[ok] / ln[ok][:, None]
        self.ground = ground; self.cell = cell; self.ox, self.oy = x0 - pad, y0 - pad
        mn = self.T[:, :, :2].min(1); mx = self.T[:, :, :2].max(1)
        i0 = np.floor((mn - (self.ox, self.oy)) / cell).astype(int); i1 = np.floor((mx - (self.ox, self.oy)) / cell).astype(int)
        g = {}
        for t in range(len(self.T)):
            for i in range(i0[t, 0], i1[t, 0] + 1):
                for j in range(i0[t, 1], i1[t, 1] + 1): g.setdefault((i, j), []).append(t)
        self.g = {k: np.array(v, np.int64) for k, v in g.items()}
        self.e1 = self.T[:, 1] - self.T[:, 0]; self.e2 = self.T[:, 2] - self.T[:, 0]; self._vc = {}

    @classmethod
    def from_world(cls, W):
        vs = getattr(W, 'view_solids', None) or getattr(W, 'solids', None) or []
        parts = []
        x0, y0, x1, y1 = BOX
        for a in vs:
            a = np.asarray(a, float)
            if not len(a): continue
            mn = a[:, :, :2].min(1); mx = a[:, :, :2].max(1)
            s = (mx[:, 0] >= x0 - 200) & (mn[:, 0] <= x1 + 200) & (mx[:, 1] >= y0 - 200) & (mn[:, 1] <= y1 + 200)
            if s.any(): parts.append(a[s])
        return cls(np.concatenate(parts) if parts else np.zeros((0, 3, 3)))

    def _cells(self, x0, y0, x1, y1):
        i0 = int(math.floor((min(x0, x1) - self.ox) / self.cell)); i1 = int(math.floor((max(x0, x1) - self.ox) / self.cell))
        j0 = int(math.floor((min(y0, y1) - self.oy) / self.cell)); j1 = int(math.floor((max(y0, y1) - self.oy) / self.cell))
        ix = [self.g[(i, j)] for i in range(i0, i1 + 1) for j in range(j0, j1 + 1) if (i, j) in self.g]
        return np.unique(np.concatenate(ix)) if ix else np.zeros(0, np.int64)

    def vhits(self, x, y):
        """every surface over (x, y): [(z, nz)] high to low (the terrain as (z, 1.0))"""
        k = (round(x, 2), round(y, 2))
        r = self._vc.get(k)
        if r is None: r = self._vc[k] = self._vhits(x, y)
        return r

    def _vhits(self, x, y):
        ix = self.g.get((int(math.floor((x - self.ox) / self.cell)), int(math.floor((y - self.oy) / self.cell))), np.zeros(0, np.int64))
        out = []
        if len(ix):
            A = self.T[ix]; a = A[:, 0]
            v0 = self.e1[ix][:, :2]; v1 = self.e2[ix][:, :2]; v2 = np.array([x, y]) - a[:, :2]
            d = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]; ok = np.abs(d) > 1e-9
            dd = np.where(ok, d, 1.0)
            u = np.where(ok, (v2[:, 0] * v1[:, 1] - v2[:, 1] * v1[:, 0]) / dd, -1)
            v = np.where(ok, (v0[:, 0] * v2[:, 1] - v0[:, 1] * v2[:, 0]) / dd, -1)
            m = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
            if m.any():
                z = a[m, 2] + u[m] * self.e1[ix][m, 2] + v[m] * self.e2[ix][m, 2]
                out = list(zip(z.tolist(), self.N[ix][m, 2].tolist()))
        if self.ground:
            out.append((float(L.height(np.array([x]), np.array([y]))[0]), 1.0))
        out.sort(key=lambda h: -h[0])
        return out

    def hray(self, o, d, tmax):
        """first hit distance of the ray o + t d (3D, d unit), 0 < t < tmax, against the triangles; None = clear"""
        o = np.asarray(o, float); d = np.asarray(d, float)
        e = o + d * tmax
        ix = self._cells(o[0], o[1], e[0], e[1])
        if not len(ix): return None
        e1 = self.e1[ix]; e2 = self.e2[ix]; A = self.T[ix, 0]
        p = np.cross(d[None], e2); det = (e1 * p).sum(1)
        ok = np.abs(det) > 1e-9; inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        s = o[None] - A; u = (s * p).sum(1) * inv
        q = np.cross(s, e1); v = (q * d[None]).sum(1) * inv; t = (e2 * q).sum(1) * inv
        m = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 1e-4) & (t < tmax)
        return float(t[m].min()) if m.any() else None

    def support(self, x, y, z_from):
        """the highest up-facing surface at or below z_from (+0.5): (z, nz) or None"""
        for h in self.vhits(x, y):
            if h[0] <= z_from + 0.5 and h[1] > 0.0: return h
            if h[0] <= z_from + 0.5 and h[1] <= 0.0: return None      # under a down face first: inside something
        return None


def _rot(a, b, yaw):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return c * a - s * b, s * a + c * b


def box_points(lo, hi, x, y, yaw, inset=2.0, grid=3):
    """footprint probes in world xy: 4 corners (inset) + a grid x grid of interior points"""
    xs = np.linspace(lo[0] + inset, hi[0] - inset, grid); ys = np.linspace(lo[1] + inset, hi[1] - inset, grid)
    pts = [(lo[0] + inset, lo[1] + inset), (hi[0] - inset, lo[1] + inset), (hi[0] - inset, hi[1] - inset), (lo[0] + inset, hi[1] - inset)]
    pts += [(a, b) for a in xs for b in ys]
    return [(x + p[0], y + p[1]) for p in (_rot(a, b, yaw) for a, b in pts)]


def seat(G, lo, hi, x, y, yaw, z_from, gap=SEAT_GAP):
    """-> (z origin or None, reason). z puts the model's base on the highest support under its footprint; every probe within gap of
    it; nothing inside the box (a sill, bench, step or ceiling); no wall face crossing its edges"""
    P = box_points(lo, hi, x, y, yaw)
    sup = [G.support(px, py, z_from) for px, py in P]
    if any(s is None for s in sup): return None, 'no support'
    zs = np.array([s[0] for s in sup]); top = float(zs.max())
    if top - zs.min() > gap: return None, 'uneven %.1f' % (top - zs.min())
    if any(s[1] < 0.7 for s in sup): return None, 'steep'
    h = hi[2] - lo[2]
    for px, py in P:
        for hz, hn in G.vhits(px, py):
            if top + 0.75 < hz < top + h + 1.0: return None, 'inside the box at +%.0f' % (hz - top)
        above = [(hz, hn) for hz, hn in G.vhits(px, py) if hz >= top + h + 1.0]
        if above and min(above)[1] > 0.5: return None, 'inside a solid'
    if edge_hit(G, lo, hi, x, y, yaw, top, top + h): return None, 'wall through the box'
    return top - lo[2], 'ok'


def edge_hit(G, lo, hi, x, y, yaw, z0, z1, shrink=0.75):
    C = [(lo[0] + shrink, lo[1] + shrink), (hi[0] - shrink, lo[1] + shrink), (hi[0] - shrink, hi[1] - shrink), (lo[0] + shrink, hi[1] - shrink)]
    W_ = [(x + p[0], y + p[1]) for p in (_rot(a, b, yaw) for a, b in C)]
    zs = [z0 + min(4.0, (z1 - z0) * 0.3), (z0 + z1) / 2.0, max(z1 - 2.0, z0 + 1.0)]
    segs = [(W_[i], W_[(i + 1) % 4]) for i in range(4)] + [(W_[0], W_[2]), (W_[1], W_[3])]
    for (a, b) in segs:
        dx, dy = b[0] - a[0], b[1] - a[1]; ln = math.hypot(dx, dy)
        if ln < 0.5: continue
        d = (dx / ln, dy / ln, 0.0)
        for z in zs:
            if G.hray((a[0], a[1], z), d, ln) is not None: return True
    return False


# ================================================================ the clusters
def I(m, u=0.0, v=0.0, rot=0.0, on=None, du=0.0, dv=0.0, yj=3.0, solid=False, skin=None, dz=0.0, pitch=0.0, roll=0.0, snap=0,
      opt=False, free=False, depth=None, nx=None, gap=1.0, sc=None):
    """one item. m: model key; u: centre along the wall (wall frame t = n turned +90 deg); v: back off the face; rot: the model's turn in
    the wall frame (0: model +x out of the wall); on: index of the item it stands on (du / dv: offset of its centre over the base's
    centre, along t / n); yj: yaw jitter (deg); solid: wants to be solid (granted only when flush and over SOLID_H, or stacked on a
    solid base); snap: +1 / -1 push along t until it touches a side wall; nx: (index, side) stand beside that item along t (side +1 /
    -1) with gap; opt: may be dropped; free: no wall needed behind it (v from the anchor line); depth: own walk-depth limit; sc: scale"""
    return dict(m=m, u=u, v=v, rot=rot, on=on, du=du, dv=dv, yj=yj, solid=solid, skin=skin, dz=dz, pitch=pitch, roll=roll, snap=snap,
                opt=opt, free=free, depth=depth, nx=nx, gap=gap, sc=sc)


def C(cid, a, f, z, items, span=(-140.0, 140.0), depth=None, zone='gallery', free=False, fz=(18.0, 34.0), roof=True, walk=True):
    """one cluster: anchor a on the wall face, facing f (into the room), floor z; fz: heights over the floor the wall is probed at;
    roof: under a roof (round 5: casts no sun shadow); walk: a gallery cluster whose floor items keep WALK_CLEAR in front"""
    return dict(id=cid, a=a, f=f, z=z, items=items, span=span, depth=depth, zone=zone, free=free, fz=fz, roof=roof, walk=walk)


GF = 206.5      # the C2 gallery floor (gen 6)
CP_CELL = 16.0  # check_play's grid (CELL, X0 / Y0 = -(MAP + MARG 320)): cell_buried reads surfaces where check 6 does
CP_X0, CP_Y0 = -(L.MAP_X + 320.0), -(L.MAP_Y + 320.0)
WOOD = ('Wood_Dirt_Blend', 'Wood_Dirt_Directional_Dust', 'No_Tint')
# the outer wall's inside faces (gen 6, measured by rays): N y 1448, S y 552, W x 2092, E x 3108; facing = into the walk.
# (facing, axis along the wall, face, d(axis)/du): frame t = n turned +90 deg
WALL = {'N': (270.0, 'x', 1448.0, +1.0), 'S': (90.0, 'x', 552.0, -1.0), 'W': (0.0, 'y', 2092.0, +1.0), 'E': (180.0, 'y', 3108.0, -1.0)}


def wall_frame(w, c, lo, hi):
    """-> anchor (on the face at the wall coordinate c), facing, u span for the wall interval lo..hi"""
    f, ax, face, sg = WALL[w]
    a = (c, face) if ax == 'x' else (face, c)
    span = (lo - c, hi - c) if sg > 0 else (c - hi, c - lo)
    return a, f, span


def corner(cid, w, c, lo, hi, snap, skin, lamp=True, extra='rice', cube=('cw_a', None), top=('cw_c', None)):
    """T3: the corner pavilion's cache. A 44-u crate cube in the corner (flush to both walls: the only solid), a smaller box on
    it, a lamp on that; along the wall a low row by kit (rice sacks / NVA ammo / water). cube / top: (key, skin) so the four corners
    are not one copy (review r3m: four identical crate + half crate + lantern stacks read as pasted)"""
    a, f, span = wall_frame(w, c, lo, hi)
    s = -snap
    it = [I(cube[0], 0, 0, 0, snap=snap, solid=True, skin=cube[1] or skin, yj=2, depth=CORNER_DEPTH),
          I(top[0], on=0, du=s * 1.0, dv=0.5, rot=0, yj=2, skin=top[1] or skin, solid=True)]
    if lamp: it.append(I('lamp_off', on=1, du=s * 2.0, dv=2.0, yj=40))
    k = len(it)
    if extra == 'rice':
        it += [I('sack', rot=90, yj=4, nx=(0, s), gap=2.0), I('sack', on=k, du=s * 1.0, dv=0.5, rot=90, yj=5, opt=True),
               I('vase3', yj=30, nx=(k, s), gap=3.0, opt=True), I('basket_f', on=k + 1, du=0.0, dv=1.0, yj=30, opt=True)]
    elif extra == 'ammo':
        it += [I('ab_m', rot=0, yj=2, nx=(0, s), gap=2.0, skin='painted_wood_wood_dust_blend'),
               I('ab_m', on=k, du=s * 1.5, dv=0.5, yj=2, skin='painted_wood_wood_blend'),
               I('ammo_can', on=k + 1, du=s * 10.0, dv=1.0, rot=90, yj=15, opt=True),
               I('ammo_can', yj=8, rot=90, nx=(k, s), gap=2.0, opt=True)]
    elif extra == 'water':
        it += [I('vase1', yj=30, nx=(0, s), gap=3.0), I('ab_s', rot=0, yj=3, nx=(k, s), gap=3.0, opt=True, skin='wood'),
               I('bowl2', on=k + 1, yj=30, opt=True), I('rucksack', yj=10, rot=180, nx=(k + 1, s), gap=2.0, opt=True)]
    return C(cid, a, f, GF, it, span=span, depth=GALLERY_DEPTH)


def bay(cid, w, c, lo, hi, kind, skin='Wood_Dirt_Blend'):
    """T4: one gallery bay, by recipe, within GALLERY_DEPTH of the wall; under a window only what stays below its sill"""
    a, f, span = wall_frame(w, c, lo, hi)
    if kind == 'ammo':          # captured US boxes: a stack of 3, a can on it, a loose can
        it = [I('ab_s', -4.0, 0, 0, yj=2, skin='painted_wood_dust_blend'), I('ab_s', on=0, du=0.8, dv=0.5, yj=2, skin='painted_wood'),
              I('ab_s', on=1, du=-0.8, dv=0.0, yj=2, skin='painted_wood_wood_blend'), I('ammo_can', on=2, du=3.0, dv=2.0, rot=90, yj=20, opt=True),
              I('ammo_can', yj=6, rot=90, nx=(0, 1), gap=2.0, opt=True)]
    elif kind == 'ammo2':       # NVA cases along the wall + a captured box on top
        it = [I('nva', 0.0, 0, 0, yj=2), I('ab_m', on=0, du=4.0, dv=0.0, yj=3, skin='painted_wood_wood_dust_blend', opt=True),
              I('ammo_can', yj=6, rot=90, nx=(0, -1), gap=3.0, opt=True), I('rucksack', yj=10, rot=180, nx=(0, 1), gap=3.0, opt=True)]
    elif kind == 'crate':       # two half crates stacked (a solid 44-u block flush to the wall) + a third beside, a basket on top
        it = [I('cw_c', -20.0, 0, 0, yj=2, skin=skin, solid=True), I('cw_c', on=0, du=1.0, dv=0.5, yj=3, skin=skin, solid=True),
              I('cw_c', yj=3, nx=(0, 1), gap=1.0, skin=skin, opt=True), I('basket_e', on=1, du=-5.0, dv=1.0, yj=40, opt=True),
              I('ab_s', on=2, du=1.0, dv=0.5, yj=4, skin='wood', opt=True)]
    elif kind == 'rice':        # loose rice sacks heaped three high, a pot beside
        it = [I('sack', 0, 0, 90, yj=4), I('sack', on=0, du=1.0, dv=0.5, rot=90, yj=5), I('sack', on=1, du=-1.0, dv=0.0, rot=90, yj=6, opt=True),
              I('vase3', yj=25, nx=(0, 1), gap=2.0, opt=True)]
    elif kind == 'rice2':
        it = [I('sack', -9.0, 0, 90, yj=4), I('sack', on=0, du=1.0, dv=0.5, rot=90, yj=5), I('sack', yj=5, rot=90, nx=(0, -1), gap=1.0, opt=True),
              I('basket_f', yj=25, nx=(0, 1), gap=2.0, opt=True)]
    elif kind == 'water':       # the water point: a bucket, jars, a bowl
        it = [I('wbucket', 0.0, 0, 0, yj=30), I('vase1', yj=30, nx=(0, 1), gap=2.0), I('vase3', yj=30, nx=(0, -1), gap=2.0, opt=True),
              I('bowl2', yj=30, nx=(1, 1), gap=2.0, opt=True)]
    elif kind == 'sleep':       # one man's bed space: a mat (a ground sheet cut to the wall strip), a rolled bedroll at its head, his pack,
        it = [I('tarp', 0.0, 0, 0, yj=1.5, sc=(0.38, 1.0, 1.0), skin='default'),     # a lamp on an ammo box, a bucket
              I('bag', on=0, du=-30.0, dv=0.0, rot=90, yj=6, dz=-5.4), I('rucksack', on=0, du=18.0, dv=1.0, rot=180, yj=12, dz=-5.4, opt=True),
              I('ab_s', yj=5, nx=(0, -1), gap=3.0, skin='wood', opt=True), I('lamp_off', on=3, du=2.0, dv=0.0, yj=30, opt=True),
              I('bucket', yj=40, nx=(0, 1), gap=3.0, opt=True)]
    elif kind == 'dig':         # the French dig's leavings reused: a box with a sifter on it, baskets, a bucket of finds, a notebook
        it = [I('ibox', 0.0, 0, 0, yj=3), I('sifter', on=0, du=1.0, dv=0.5, rot=90, yj=8),
              I('notebook', on=0, du=-21.5, dv=0.0, rot=90, yj=8, dz=0.15, opt=True),   # (review) on the box beside the sifter: on the sifter it hung 3 u over the screen, inside the rim
              I('basket_f', yj=25, nx=(0, 1), gap=2.0), I('basket_e', yj=25, nx=(3, 1), gap=1.0, opt=True), I('mbucket', yj=25, nx=(0, -1), gap=3.0, opt=True)]
    else:
        raise ValueError(kind)
    return C(cid, a, f, GF, it, span=span, depth=GALLERY_DEPTH + (2.0 if kind == 'ammo2' else 0.0))


# ---------------------------------------------------------------- round 5 R7: the bays by keyword recipe (who uses the bay, what for,
# how long ago), the 80.lv radio-station method. Each recipe is written to its bay's wall span: an item that does not fit is dropped
# (opt) or slides (floor items), never forced. Spans: 48-u bays (W 696-744, W 1352-1400, E 700-740, E 1256-1304) hold 4-7 items, the
# 80-u bays 5-6, the 116-168-u bays 7-10.
RECIPES = {
    'sleep': 'sleeping bay, slept in last night: a mattress on the floor, its pillow, a rolled blanket at the foot, a book left on it, '
             'his pack at the head, a box for a table with a lamp and a cup, a kettle',
    'ammo2': 'battalion ammunition point, NVA: long cases stacked two high, a captured US box on them with a can, a lamp, loose cans, a pack',
    'ammo': 'captured US boxes, opened and used from: three stacked, a can on top, loose cans along the wall',
    'ammo3': 'the porters\' last load, not yet stacked: a full ammunition stash bundle, two cans beside it',
    'rice': 'rice store, damp: sacks heaped three high against the wall, a basket on the heap, a jar and a basket beside it',
    'rice2': 'rice issue point: sacks, a basket, the water jar, a scoop bucket and a cup',
    'cook': 'cooking point for the gallery: the pot on a box, the kettle, bowls stacked, a cup, the water bucket',
    'comms': 'signallers: the radio and a lamp on the ammunition boxes, the log book beside them, the field-wire drum, a spare can',
    'dig': 'the French (EFEO) dig, abandoned decades ago and reused: a box with its sifter and notebook, the tools stood against the wall, '
           'baskets, a bucket of finds',
    'crate': 'weapons crates: two half crates stacked (a solid block flush to the wall) and a third, an ammo box and a can on it, a basket',
}


def bay7(cid, w, c, lo, hi, kind, skin='Wood_Dirt_Blend', du0=0.0):
    """round 5 R7: one gallery bay by its RECIPES entry; u = 0 at c, span lo..hi on the wall (as bay()); du0 moves the whole recipe
    along the wall. Round items (bowls, cups, jars, pots) take no yaw jitter: a turned round thing reads the same, and its turned
    bounding square would cost the next item its place"""
    a, f, span = wall_frame(w, c, lo, hi)
    M = MATTRESS_SC
    if kind == 'sleep':           # span >= 128: kettle | pack | mattress (pillow, blanket, book) | box (lamp, cup)
        it = [I('mattress', 3.0 + du0, 0, 0, yj=0.4, sc=M, dz=0.4),
              I('pillow', on=0, du=-22.0, dv=0.0, rot=90, yj=15),
              I('bag', on=0, du=22.0, dv=0.0, rot=90, yj=8, dz=-0.4),
              I('rucksack', yj=4, rot=180, nx=(0, -1), gap=3.0, opt=True),
              I('ab_s', yj=3, nx=(0, 1), gap=3.0, skin='wood', opt=True),
              I('lamp_off', on=4, du=-6.5, dv=0.0, yj=0, opt=True),
              I('cup', on=4, du=6.0, dv=-3.0, yj=0, opt=True),
              I('kettle', yj=8, nx=(3, -1), gap=3.0, opt=True),
              I('notebook', on=0, du=4.0, dv=2.0, rot=80, yj=12, dz=0.4, opt=True)]
    elif kind == 'ammo2':         # span >= 116: two NVA cases stacked, a US box and a can on them, a lamp; cans and a pack either side
        it = [I('nva', 6.0 + du0, 0, 0, yj=2), I('nva', on=0, du=1.0, dv=0.5, yj=2),
              I('ab_m', on=1, du=-4.0, dv=0.0, yj=3, skin='wood', opt=True), I('ammo_can', on=2, du=10.0, dv=1.0, rot=90, yj=15, opt=True),
              I('ammo_can', yj=6, rot=90, nx=(0, -1), gap=3.0, opt=True), I('ammo_can', on=4, du=0.5, dv=0.0, rot=90, yj=8, opt=True),
              I('rucksack', yj=6, rot=180, nx=(0, 1), gap=3.0, opt=True), I('lamp_off', on=1, du=29.0, dv=0.0, yj=0, opt=True),
              I('ab_s', yj=3, nx=(4, -1), gap=2.0, skin='wood', opt=True)]
    elif kind == 'ammo':          # 48 u: a stack of three US boxes, a can on top, two cans along the wall and one on them
        it = [I('ab_s', -11.0 + du0, 0, 0, yj=2, skin='wood'), I('ab_s', on=0, du=0.8, dv=0.5, yj=2, skin='wood'),
              I('ab_s', on=1, du=-0.8, dv=0.0, yj=2, skin='wood'), I('ammo_can', on=2, du=3.0, dv=2.0, rot=90, yj=20, opt=True),
              I('ammo_can', yj=4, rot=0, nx=(0, 1), gap=2.0, opt=True), I('ammo_can', yj=4, rot=0, nx=(4, 1), gap=1.0, opt=True),
              I('ammo_can', on=4, du=0.0, dv=0.5, rot=0, yj=6, opt=True)]
    elif kind == 'ammo3':         # 40-48 u: the stash bundle (its long side along the wall), a can beside it, one on that
        it = [I('stash', -5.0 + du0, 0, 0, yj=1.5), I('ammo_can', yj=4, rot=0, nx=(0, 1), gap=2.0, opt=True),
              I('ammo_can', on=1, du=0.0, dv=0.5, rot=0, yj=6, opt=True)]
    elif kind == 'rice':          # 48-80 u: sacks heaped three high, a basket on the heap; beside it a jar and a basket (80 u only)
        it = [I('sack', -20.0 + du0, 0, 90, yj=2), I('sack', on=0, du=1.0, dv=0.5, rot=90, yj=5), I('sack', on=1, du=-1.5, dv=0.0, rot=90, yj=7, opt=True),
              I('basket_e', on=2, du=2.0, dv=1.0, yj=40, opt=True),
              I('vase3', yj=0, nx=(0, 1), gap=2.0, opt=True), I('basket_f', yj=6, nx=(4, 1), gap=2.0, opt=True)]
    elif kind == 'rice2':         # 80 u: sacks two high, a basket on them; the water jar, the scoop bucket, a cup
        it = [I('sack', -20.0 + du0, 0, 90, yj=2), I('sack', on=0, du=1.0, dv=0.5, rot=90, yj=5), I('basket_f', on=1, du=4.0, dv=1.0, yj=30, opt=True),
              I('vase1', yj=0, nx=(0, 1), gap=1.0), I('mbucket', yj=4, nx=(3, 1), gap=1.0, opt=True), I('cup', yj=0, nx=(4, 1), gap=1.0, opt=True)]
    elif kind == 'cook':          # 116 u: cup | bucket | box (the pot) | kettle | bowls stacked
        it = [I('ab_s', 0.0 + du0, 0, 0, yj=3, skin='wood'), I('cpot', on=0, du=0.0, dv=0.5, yj=0),
              I('kettle', yj=8, nx=(0, 1), gap=3.0), I('bowl2', yj=0, nx=(2, 1), gap=2.0, opt=True), I('bowl1', on=3, yj=0, opt=True),
              I('wbucket', yj=5, nx=(0, -1), gap=3.0, opt=True), I('cup', yj=0, nx=(5, -1), gap=2.0, opt=True)]
    elif kind == 'comms':         # 80 u: can | box (on it: a box with the radio; the lamp and the log book) | the wire drum
        # (r5b review) the radio's dial face is its +y side: rot -90 turns it to the room (rot 0 faced it along the wall); 20 u wide
        # then, it takes the small box alone, and the lamp and the log book go on the long box beside it
        it = [I('ab_m', -4.0 + du0, 0, 0, yj=2, skin='wood'), I('ab_s', on=0, du=-10.0, dv=0.5, yj=3, skin='wood'),
              I('radio', on=1, du=0.0, dv=0.0, rot=-90, yj=4), I('lamp_off', on=0, du=7.5, dv=-6.5, yj=0, opt=True),
              I('notebook', on=0, du=18.0, dv=3.0, rot=90, yj=10, dz=0.4, opt=True),
              I('spool', yj=4, rot=90, nx=(0, 1), gap=2.0, opt=True), I('ammo_can', yj=6, rot=0, nx=(0, -1), gap=2.0, opt=True)]
    elif kind == 'dig':           # 140 u: hoe | shovel | bucket of finds | box (sifter, notebook) | baskets
        it = [I('ibox', 0.0 + du0, 0, 0, yj=3), I('sifter', on=0, du=1.0, dv=0.5, rot=90, yj=8),
              I('notebook', on=0, du=-21.5, dv=0.0, rot=90, yj=8, dz=0.4, opt=True),
              I('basket_f', yj=8, nx=(0, 1), gap=2.0), I('basket_e', yj=8, nx=(3, 1), gap=1.0, opt=True),
              I('mbucket', yj=0, nx=(0, -1), gap=3.0, opt=True),
              I('shovel', yj=0, rot=90, nx=(5, -1), gap=3.0, opt=True), I('hoe', yj=0, rot=90, nx=(6, -1), gap=2.0, opt=True)]
    elif kind == 'crate':         # 116 u: two half crates stacked (solid, flush) | a third (a US box and a can on it, a cup) | a can
        it = [I('cw_c', -24.0 + du0, 0, 0, yj=2, skin=skin, solid=True), I('cw_c', on=0, du=1.0, dv=0.5, yj=3, skin=skin, solid=True),
              I('cw_c', yj=3, nx=(0, 1), gap=1.0, skin=skin, opt=True), I('basket_e', on=1, du=-5.0, dv=1.0, yj=40, opt=True),
              I('ab_s', on=2, du=-8.0, dv=0.5, yj=4, skin='wood', opt=True), I('ammo_can', on=4, du=0.0, dv=1.0, rot=90, yj=15, opt=True),
              I('cup', on=2, du=12.0, dv=0.0, yj=0, opt=True), I('ammo_can', yj=6, rot=0, nx=(2, 1), gap=2.0, opt=True)]
    else:
        raise ValueError(kind)
    return C(cid, a, f, GF, it, span=span, depth=GALLERY_DEPTH + (2.0 if kind == 'ammo2' else 0.0))


# round 5 R7: the same bays (same wall intervals), denser, by recipe, + N 2876-2956 (comms) and E 696-744 (ammo3). Story along the
# gallery: north = the battalion's ammunition and its signallers, the sleepers between; south = rice, cooking water, the dig; west =
# ammunition, weapons crates, a sleeper, rice; east = ammunition, the cooking point, the stash just carried in.
BAYS_R7 = [
    bay7('T4n1', 'N', 2428.0, 2344.0, 2512.0, 'ammo2', du0=34.0),     # (gen 7a) clear of the door lintel over 2372-2440
    bay7('T4n2', 'N', 2756.0, 2688.0, 2828.0, 'sleep', du0=5.0),
    bay7('T4n3', 'N', 2916.0, 2876.0, 2956.0, 'comms'),
    bay7('T4s1', 'S', 2284.0, 2244.0, 2324.0, 'rice'),
    bay7('T4s2', 'S', 2444.0, 2376.0, 2512.0, 'sleep'),
    bay7('T4s3', 'S', 2756.0, 2688.0, 2828.0, 'dig'),
    bay7('T4s4', 'S', 2916.0, 2876.0, 2956.0, 'rice2'),
    bay7('T4w1', 'W', 720.0, 696.0, 744.0, 'ammo'),
    bay7('T4w2', 'W', 854.0, 796.0, 912.0, 'crate', skin='Wood_Dirt_Directional_Dust'),
    bay7('T4w3', 'W', 1152.0, 1088.0, 1216.0, 'sleep'),
    bay7('T4w4', 'W', 1376.0, 1352.0, 1400.0, 'rice'),
    bay7('T4e0', 'E', 720.0, 696.0, 744.0, 'ammo3'),
    bay7('T4e1', 'E', 854.0, 796.0, 912.0, 'ammo2'),
    bay7('T4e2', 'E', 1146.0, 1088.0, 1204.0, 'cook'),
    bay7('T4e3', 'E', 1280.0, 1256.0, 1304.0, 'ammo'),
]


CLUSTERS = [
    # ---- T3 corner caches (the four corner pavilions of the C2 gallery): each runs along the N or S wall, the cube snapped to W / E
    corner('T3nw', 'N', 2115.0, 2092.0, 2204.0, -1, 'Wood_Dirt_Blend', extra='rice'),
    corner('T3ne', 'N', 3085.0, 2950.0, 3108.0, +1, 'Wood_Dirt_Directional_Dust', extra='ammo', top=('ab_s', 'painted_wood')),
    corner('T3sw', 'S', 2115.0, 2092.0, 2200.0, +1, 'Wood_Dirt_Directional_Dust', lamp=False, extra='water'),
    corner('T3se', 'S', 3085.0, 2950.0, 3108.0, -1, 'Wood_Dirt_Blend', extra='ammo', top=('cw_b', None)),
    # ---- T4 gallery bays (wall intervals measured on gen 6: openings + 24 u and the two benches left out)
    bay('T4n1', 'N', 2428.0, 2344.0, 2512.0, 'ammo2'),
    bay('T4n2', 'N', 2756.0, 2688.0, 2828.0, 'sleep'),
    bay('T4s1', 'S', 2284.0, 2244.0, 2324.0, 'rice'),
    bay('T4s2', 'S', 2444.0, 2376.0, 2512.0, 'sleep'),
    bay('T4s3', 'S', 2756.0, 2688.0, 2828.0, 'dig'),
    bay('T4s4', 'S', 2916.0, 2876.0, 2956.0, 'rice2'),
    bay('T4w1', 'W', 720.0, 696.0, 744.0, 'ammo'),
    bay('T4w2', 'W', 854.0, 796.0, 912.0, 'crate', skin='Wood_Dirt_Directional_Dust'),
    bay('T4w3', 'W', 1152.0, 1088.0, 1216.0, 'sleep'),
    bay('T4w4', 'W', 1376.0, 1352.0, 1400.0, 'rice'),
    bay('T4e1', 'E', 854.0, 796.0, 912.0, 'ammo2'),
    bay('T4e2', 'E', 1146.0, 1088.0, 1204.0, 'water'),
    bay('T4e3', 'E', 1280.0, 1256.0, 1304.0, 'ammo'),
    # ---- T1 library NW: a storeroom. West wall: the rice; east wall: ammunition boxes; the aisle under the door stays 56+ u
    C('T1w', (1860.0, 1465.0), 0.0, 181.0, [
        I('sack3', 0.0, 0, 0, yj=0.6, solid=True), I('sack', on=0, du=-20.0, dv=2.0, rot=90, yj=12), I('sack', on=0, du=22.0, dv=0.0, rot=90, yj=8, opt=True),
        I('vase3', yj=25, nx=(0, 1), gap=3.0, opt=True)], span=(-64.0, 66.0), depth=33.0, zone='room'),
    C('T1e', (1970.0, 1465.0), 180.0, 181.0, [
        I('ab_l', 8.0, 0, 0, yj=1.5, skin='painted_wood'), I('ab_l', on=0, du=1.0, dv=0.5, yj=2, skin='painted_wood_dust_blend'),
        I('ab_l', on=1, du=-1.5, dv=0.0, yj=2.5, skin='painted_wood_wood_blend'), I('ab_m', on=2, du=10.0, dv=0.5, yj=4, skin='painted_wood'),
        I('lamp', on=3, du=-8.0, dv=1.0, yj=40), I('cw_c', yj=3, nx=(0, 1), gap=2.0, skin='Wood_Dirt_Blend', opt=True),
        I('ammo_can', on=5, du=2.0, dv=0.0, rot=90, yj=15, opt=True), I('ammo_can', yj=10, rot=90, nx=(0, -1), gap=3.0, opt=True)],
      span=(-64.0, 64.0), depth=27.0, zone='room'),
    # ---- T2 library N: crates on the north wall, rice on the south; the aisle to the east door and the stele's front stay clear
    C('T2n', (2915.0, 1690.0), 270.0, 197.0, [
        I('cw_c', -12.0, 0, 0, yj=2, skin='Wood_Dirt_Blend', solid=True), I('cw_c', yj=2, nx=(0, 1), gap=1.0, skin='Wood_Dirt_Directional_Dust', solid=True),
        I('cw_c', on=0, du=1.0, dv=0.5, yj=3, skin='Wood_Dirt_Blend', solid=True), I('ab_m', on=1, du=0.0, dv=0.0, yj=3, skin='painted_wood_wood_dust_blend', opt=True),
        I('ab_s', yj=3, nx=(1, 1), gap=3.0, skin='wood', opt=True)], span=(-60.0, 60.0), depth=26.0, zone='room'),
    C('T2s', (2915.0, 1580.0), 90.0, 197.0, [
        # (review) a low heap along the wall (the flour-sack run) with loose sacks thrown on it: two sacks on the floor read as dropped
        I('sack2', 4.0, 0, 0, yj=0.0), I('sack', on=0, du=-20.0, dv=0.5, rot=90, yj=8), I('sack', on=0, du=21.0, dv=0.0, rot=90, yj=12, opt=True)],
      span=(-60.0, 60.0), depth=32.0, zone='room'),
    # ---- T6 C1: the gun's ready ammunition against the north parapet, west of the DShK; nothing over 16 u (no new cover on the terrace)
    C('T6', (2630.0, 920.0), 270.0, 350.5, [
        I('nva', -10.0, 0, 0, yj=2), I('ammo_can', yj=8, rot=90, nx=(0, 1), gap=2.0), I('ammo_can', on=0, du=-12.0, dv=1.0, rot=90, yj=10, opt=True),
        I('ammo_can', on=0, du=8.0, dv=0.0, rot=80, yj=10, opt=True)], span=(-55.0, 45.0), depth=36.0, fz=(8.0, 16.0), roof=False, walk=False),
    # ---- T7 the outer court north, outside the N gallery wall either side of the gopura (its lane and 22 u each side stay clear):
    # east of it, the porters' dump (a pallet with crates and rice). (West of it the bed is too narrow for anything that reads.)
    C('T7e', (2724.0, 1520.0), 90.0, 178.5, [
        I('pallet_s', -8.0, 0, 0, yj=3), I('cw_c', on=0, du=-11.5, dv=0.5, rot=90, yj=2, skin='Wood_Dirt_Directional_Dust', solid=True),
        I('cw_c', on=0, du=11.5, dv=0.5, rot=90, yj=2, skin='Wood_Dirt_Blend', solid=True), I('sack', on=1, du=0.0, dv=0.5, rot=90, yj=10, opt=True),
        I('basket_e', on=2, du=-3.0, dv=1.0, yj=40, opt=True)], span=(-40.0, 26.0), depth=60.0, roof=False, walk=False),
]
CLUSTERS_R3 = CLUSTERS
_i4 = min(i for i, c_ in enumerate(CLUSTERS_R3) if c_['id'].startswith('T4'))
CLUSTERS_R7 = [c_ for c_ in CLUSTERS_R3[:_i4]] + BAYS_R7 + [c_ for c_ in CLUSTERS_R3[_i4:] if not c_['id'].startswith('T4')]


def _on(name):
    return os.environ.get(name, '1') != '0'


def active_clusters():
    """the cluster list the build uses: round 5 R7 (MV_DRESS_TEMPLE_R7, default) or round 3's"""
    return CLUSTERS_R7 if _on('MV_DRESS_TEMPLE_R7') else CLUSTERS_R3


CLUSTERS = active_clusters()      # (as the environment stands at import; build() asks again)


# ================================================================ the builder
class Build:
    def __init__(self, W, G=None):
        self.W = W; self.G = G or Geo.from_world(W)
        self.placed = []; self.dropped = []; self.why = {}
        self.rng = np.random.RandomState(52331)
        self.keep = self._keepouts()

    # ---- bounds
    def bounds(self, key):
        if key in STOCK: return STOCK[key][1], STOCK[key][2]
        if key in EXT: return EXT[key][1], EXT[key][2]
        try:
            m = model_of(key); w = getattr(self.W, 'lod_swap', {}).get(m, m)      # (map join) round 7's pack and can stand in for ours: their size
            lo, hi = self.W.B(w if '/vg_' in w else m); return tuple(lo), tuple(hi)
        except Exception:
            return OURS[key]

    # ---- keep-outs: [(x, y, r)] discs and [(x0, y0, x1, y1)] boxes
    def _keepouts(self):
        disc = []; boxes = []
        fx, fy = L.TEMPLE_FLAG
        disc.append((fx, fy, 120.0))
        boxes.append((fx, fy - 16.0 - 8.0, fx + 154.0 + 8.0, fy + 16.0 + 8.0))           # the cloth line (pole yaw 0), + 8 u
        for p in L.flag_spawns('d'): disc.append((p[0], p[1], 56.0))
        disc += [(2302.0, 1148.0, 40.0), (2708.0, 956.0, 40.0)]                         # the aid prompt; the DShK seat
        self.out_disc = [(bx, by, 110.0) for (bx, by) in ((2100.0, 1900.0), (3450.0, 1550.0), (1750.0, 1500.0))]    # C3 breaches (outdoors)
        boxes.append((1400.0, 900.0 - 160.0, 1790.0, 900.0 + 160.0))                       # the causeway
        return dict(disc=disc, box=boxes)

    def kept_out(self, pts, room=False):
        for (x, y) in pts:
            if not room:
                for (cx, cy, r) in self.out_disc:
                    if (x - cx) ** 2 + (y - cy) ** 2 < r * r: return True
            for (cx, cy, r) in self.keep['disc']:
                if (x - cx) ** 2 + (y - cy) ** 2 < r * r: return True
            for (x0, y0, x1, y1) in self.keep['box']:
                if x0 <= x <= x1 and y0 <= y <= y1: return True
        return False

    def prop_hit(self, model, x, y, z, yaw, sc=(1.0, 1.0, 1.0), pad=0.0, base=None):
        """the first registered footprint this one overlaps (None = free); base: the record it stands on (a bedroll sunk into its
        sheet does not hit the sheet)"""
        PL = self.W.PL
        bf = PL.footprint(base['model'], base['x'], base['y'], base['z'], base['yaw'], base.get('sc') or (1.0, 1.0, 1.0)) if base else None
        f = PL.footprint(model, x, y, z, yaw, sc, pad)
        f['z'] = (f['z'][0] + 0.5, f['z'][1])
        zs = os.environ.get('MV_DRESS_TEMPLE_ZONE_SOFT', '1')
        ign = IGNORE if zs == '0' else IGNORE + (SOFT_ZONE_ALL if zs == 'all' else SOFT_ZONE)
        dbg = os.environ.get('MV_DRESS_TEMPLE_DEBUG')
        seen = set()
        for k in PL._keys(f):
            for idx in PL.grid.get(k, ()):
                if idx in seen: continue
                seen.add(idx); g = PL.items[idx]
                m = g.get('model', '')
                if any(s in m for s in ign): continue
                if bf is not None and m == bf['model'] and abs(g['c'][0] - bf['c'][0]) < 0.5 and abs(g['c'][1] - bf['c'][1]) < 0.5: continue
                if any(s in m for s in PLANTS):     # a plant blocks within ~55 % of its footprint; a tree's canopy box never
                    gh = g.get('h') or (0.0, 0.0)
                    if min(gh) > 120.0: continue
                    # (round 6B) only a plant at the item's height: the wall-top edge_hanging foliage (z 600+) blocked floor crates at z 207
                    # in gen 8 (debug). MV_DRESS_TEMPLE_PLANT_Z=0: any height, as before
                    gz_ = g.get('z')
                    if gz_ and _on('MV_DRESS_TEMPLE_PLANT_Z') and (gz_[1] <= f['z'][0] or gz_[0] >= f['z'][1]): continue
                    gc = g.get('c') or (0.0, 0.0); r = 0.55 * min(gh)
                    dx = max(abs(gc[0] - f['c'][0]) - f['h'][0], 0.0); dy = max(abs(gc[1] - f['c'][1]) - f['h'][1], 0.0)
                    if dx * dx + dy * dy < r * r:
                        if dbg: print('    hit plant', m, g.get('c'), g.get('h'), 'by', model.split('/')[-1], (round(x), round(y), round(z)))
                        return g
                    continue
                if PL.overlap(f, g, PL.skip_degenerate):
                    if dbg: print('    hit', m, g.get('c'), g.get('h'), 'by', model.split('/')[-1], (round(x), round(y), round(z)))
                    return g
        return None

    def cell_buried(self, lo, hi, x, y, yaw, z):
        """check_play 6's buried test as it reads it: the centre and the four corners at 60 % of the footprint, each read at the centre
        of its 16-u grid cell; the highest up-facing world surface under the prop's top + 60 u over its base, as a fraction of its
        height; > 35 % on average = buried. Small items at a wall foot under a window sill read buried (the cell takes the sill)"""
        zlo, zhi = z + lo[2], z + hi[2]; h = max(zhi - zlo, 1.0)
        cx, cy = (lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0
        pts = [(cx, cy)] + [(cx + (a - cx) * 0.6, cy + (b - cy) * 0.6) for a, b in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]
        fr = []
        for (u, v) in pts:
            q = _rot(u, v, yaw); px, py = x + q[0], y + q[1]
            gx = CP_X0 + (math.floor((px - CP_X0) / CP_CELL) + 0.5) * CP_CELL; gy = CP_Y0 + (math.floor((py - CP_Y0) / CP_CELL) + 0.5) * CP_CELL
            tw = [hz for hz, hn in self.G.vhits(gx, gy) if hn > 0.05 and hz < zhi + 60.0]
            fr.append(min(max((max(tw) - zlo) / h, 0.0), 1.0) if tw else 0.0)
        return sum(fr) / len(fr) > 0.33

    # ---- frames
    @staticmethod
    def frame(f):
        r = math.radians(f)
        return (math.cos(r), math.sin(r)), (-math.sin(r), math.cos(r))

    def face(self, cl, u, z, dzs=(18.0, 34.0)):
        """the wall face's n-offset from the anchor line at u (rays at the heights dzs over the floor; the nearer); None = no wall"""
        (nx, ny), (tx, ty) = self.frame(cl['f']); ax, ay = cl['a']
        best = None
        for zz in (z + d_ for d_ in dzs):
            o = (ax + tx * u + nx * 60.0, ay + ty * u + ny * 60.0, zz)
            d = self.G.hray(o, (-nx, -ny, 0.0), 140.0)
            if d is not None: best = 60.0 - d if best is None else max(best, 60.0 - d)
        return best

    def ext(self, lo, hi, rot):
        """the model box's extent along n (out of the wall) and t in the wall frame for model turn rot"""
        c8 = [_rot(a, b, rot) for a in (lo[0], hi[0]) for b in (lo[1], hi[1])]
        ns = [p[0] for p in c8]; ts = [p[1] for p in c8]
        return min(ns), max(ns), min(ts), max(ts)

    def side_snap(self, cl, wx, wy, z, n0, n1, t0, t1, snap):
        """distance along t (sign snap) from the item's side to a side wall, measured at three n positions; None = none in 120 u"""
        (nx, ny), (tx, ty) = self.frame(cl['f']); best = None
        edge = t1 if snap > 0 else t0
        for nn in (n0 + 3.0, (n0 + n1) / 2.0, n1 - 3.0):
            for zz in (z + 18.0, z + 34.0):
                o = (wx + nx * nn + tx * edge, wy + ny * nn + ty * edge, zz)
                d = self.G.hray(o, (tx * snap, ty * snap, 0.0), 120.0)
                if d is not None: best = d if best is None else min(best, d)
        return best

    # ---- one cluster
    def cluster(self, cl):
        if _on('MV_DRESS_TEMPLE_R7'):       # (round 5) jitter seeded per cluster: a change in one cluster no longer moves every later one
            self.rng = np.random.RandomState((zlib.crc32(cl['id'].encode()) ^ 52331) & 0x7fffffff)
        (nx, ny), (tx, ty) = self.frame(cl['f']); ax, ay = cl['a']
        zf = cl['z']; recs = []
        for k, it in enumerate(cl['items']):
            rec = self.item(cl, it, recs)
            recs.append(rec)
        return recs

    def item(self, cl, it, recs):
        """place one item; (round 5, MV_DRESS_TEMPLE_R7) an item its yaw jitter costs its place is tried again unturned, then at
        either end of its jitter (deterministic: the last reason counts)"""
        rec = self._item(cl, it, recs)
        if _on('MV_DRESS_TEMPLE_R7') and it['yj']:
            for j in (0.0, -it['yj'], it['yj']):
                if rec is not None or not self.dropped or self.dropped[-1][2] in ('base dropped', 'neighbour dropped'): break
                d = self.dropped.pop(); self.why[d[2]] -= 1
                if not self.why[d[2]]: del self.why[d[2]]
                rec = self._item(cl, it, recs, jit=j)
        return rec

    def _item(self, cl, it, recs, jit=None):
        (nx, ny), (tx, ty) = self.frame(cl['f']); ax, ay = cl['a']
        key = it['m']; lo, hi = self.bounds(key); model = model_of(key)
        sc = tuple(it['sc']) if it['sc'] else (1.0, 1.0, 1.0)
        lo = tuple(lo[i] * sc[i] for i in range(3)); hi = tuple(hi[i] * sc[i] for i in range(3))
        if jit is None: jit = float(self.rng.uniform(-it['yj'], it['yj'])) if it['yj'] else 0.0
        rot = it['rot'] + jit
        yaw = cl['f'] + rot
        free = it['free'] or cl.get('free')
        n0, n1, t0, t1 = self.ext(lo, hi, rot)
        hw, tc = (t1 - t0) / 2.0, (t0 + t1) / 2.0
        if it['on'] is not None:
            base = recs[it['on']]
            if base is None: return self.drop(cl, it, 'base dropped')
            bu, bv = base['u'] + it['du'], base['nc'] + it['dv']          # where the item's centre goes (u along t, n)
            if base.get('fn') is not None:                                  # a turned item on a flush base keeps its corner off the wall
                bk = bv - (n1 - n0) / 2.0
                if bk < base['fn'] + BACK_GAP: bv += base['fn'] + BACK_GAP - bk
            c = _rot((lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0, yaw)
            wx = ax + nx * bv + tx * bu - c[0]; wy = ay + ny * bv + ty * bu - c[1]
            z = base['z'] + base['hi'][2] - lo[2] + it['dz']
            P = box_points(lo, hi, wx, wy, yaw, inset=1.0, grid=2)
            bx, by = base['x'], base['y']; byaw = base['yaw']
            q0 = _rot(wx + c[0] - bx, wy + c[1] - by, -byaw)
            if not (base['lo'][0] + 2.0 <= q0[0] <= base['hi'][0] - 2.0 and base['lo'][1] + 2.0 <= q0[1] <= base['hi'][1] - 2.0):
                return self.drop(cl, it, 'centre off its base')
            for px, py in P:
                q = _rot(px - bx, py - by, -byaw)
                if not (base['lo'][0] - OVERHANG <= q[0] <= base['hi'][0] + OVERHANG and base['lo'][1] - OVERHANG <= q[1] <= base['hi'][1] + OVERHANG):
                    return self.drop(cl, it, 'overhangs its base')
                for hz, hn in self.G.vhits(px, py):
                    if z + lo[2] + 0.5 < hz < z + hi[2] + 1.0: return self.drop(cl, it, 'ceiling over the stack')
            if edge_hit(self.G, lo, hi, wx, wy, yaw, z + lo[2], z + hi[2]): return self.drop(cl, it, 'wall through the stack')
            if self.prop_hit(model, wx, wy, z, yaw, sc, base=base) is not None: return self.drop(cl, it, 'prop in the way (stack)')
            if self.cell_buried(lo, hi, wx, wy, yaw, z): return self.drop(cl, it, 'under a sill (check 6 cells)')
            solid = bool(it['solid'] and base['solid'] and (hi[2] - lo[2]) > 16.0 and z + hi[2] - cl['z'] <= 96.0) or (SACKS_SOLID and key == 'sack')      # a sack on a pile is part of it
            return self.put(cl, it, key, model, wx, wy, z, yaw, lo, hi, solid, sc, base.get('fn'))
        u0 = it['u']
        if it['nx'] is not None:
            nb = recs[it['nx'][0]]
            if nb is None: return self.drop(cl, it, 'neighbour dropped')
            u0 = nb['u'] + it['nx'][1] * (nb['th'] + hw + it['gap'])
        steps = [0.0] + [s_ * d for d in (4.0, 8.0, 12.0, 16.0, 20.0, 24.0, 32.0, 40.0) for s_ in ((1, -1) if it['nx'] is None else (it['nx'][1],))]
        why = 'no fit'; why0 = None
        for du in steps:
            if du != 0.0 and why0 is None: why0 = why
            u = u0 + du
            if not (cl['span'][0] <= u - hw and u + hw <= cl['span'][1]): why = 'outside its span (%.0f..%.0f)' % (u - hw, u + hw); continue
            # the wall behind: at both sides and the middle, + OPEN_MARGIN past each side (no opening beside the item)
            if not free:
                lm = 0.0 if it['snap'] < 0 else OPEN_MARGIN; rm = 0.0 if it['snap'] > 0 else OPEN_MARGIN      # (no margin into a corner)
                fs = [self.face(cl, tt, cl['z'], cl.get('fz', (18.0, 34.0))) for tt in (u - hw - lm, u - hw + 2.0, u, u + hw - 2.0, u + hw + rm)]
                if any(f_ is None for f_ in fs): why = 'no wall (opening)'; continue
                core = fs[1:4]
                if max(core) - min(core) > 3.0: why = 'wall not straight'; continue
                fn = max(core)
                if abs(fn) > cl.get('ftol', 4.0): why = 'not against the main wall (%.0f)' % fn; continue
                h_ = hi[2] - lo[2]
                if h_ > 34.0:            # a tall item: the wall must go on above it (no window over it)
                    hz = [self.face(cl, tt, cl['z'], (min(h_ + 6.0, 64.0),)) for tt in (u - hw + 2.0, u, u + hw - 2.0)]
                    if any(f_ is None or abs(f_ - fn) > 3.0 for f_ in hz): why = 'under a window'; continue
            else:
                fn = 0.0
            back = fn + BACK_GAP + it['v']
            if it['snap'] and du == 0.0:
                d = self.side_snap(cl, ax, ay, cl['z'], back, back + (n1 - n0), u - hw, u + hw, it['snap'])
                if d is not None and d < 80.0: u = u + it['snap'] * (d - BACK_GAP)
            dmax = it.get('depth') or cl.get('depth')
            if dmax and back + (n1 - n0) - fn > dmax + 0.01: why = 'too deep for the walk (%.1f)' % (back + (n1 - n0) - fn); continue
            on_, ot_ = back - n0, u - tc                                # the model origin in the frame
            wx = ax + nx * on_ + tx * ot_; wy = ay + ny * on_ + ty * ot_
            zz, why_ = seat(self.G, lo, hi, wx, wy, yaw, cl['z'] + 40.0)
            if zz is None: why = why_; continue
            if abs((zz + lo[2]) - cl['z']) > 40.0: why = 'floor %.0f not the expected %.0f' % (zz + lo[2], cl['z']); continue
            P = box_points(lo, hi, wx, wy, yaw, inset=0.0, grid=2)
            if self.kept_out(P, cl.get('zone') == 'room'): why = 'keep-out'; continue
            if self.prop_hit(model, wx, wy, zz, yaw, sc) is not None: why = 'prop in the way'; continue
            if self.cell_buried(lo, hi, wx, wy, yaw, zz + it['dz']): why = 'under a sill (check 6 cells)'; continue
            if (_on('MV_DRESS_TEMPLE_R7') and cl.get('zone') == 'gallery' and cl.get('walk', True) and not (it.get('depth') or 0) > GALLERY_DEPTH
                    and not self.walk_ok(cl, back + (n1 - n0), u - hw, u + hw)):
                why = 'walk under %.0f u' % WALK_CLEAR; continue
            flush = (not free) and it['v'] <= FLUSH - BACK_GAP + 0.01
            solid = bool(it['solid'] and flush and (hi[2] - lo[2]) > SOLID_H) or (SACKS_SOLID and key in SACK_PILES)
            return self.put(cl, it, key, model, wx, wy, zz + it['dz'], yaw, lo, hi, solid, sc, None if free else fn)
        return self.drop(cl, it, why0 or why)

    def walk_ok(self, cl, front, t0, t1):
        """(round 5) WALK_CLEAR of open floor in front of an item: rays along n from its front (both sides and the middle) at the
        floor +4 (pillar bases, the kerb) and +40 (pillar shafts)"""
        (nx, ny), (tx, ty) = self.frame(cl['f']); ax, ay = cl['a']
        for tq in (t0 + 1.0, (t0 + t1) / 2.0, t1 - 1.0):
            for hz in (4.0, 40.0):
                o = (ax + nx * (front + 0.5) + tx * tq, ay + ny * (front + 0.5) + ty * tq, cl['z'] + hz)
                if self.G.hray(o, (nx, ny, 0.0), WALK_CLEAR) is not None: return False
        return True

    def drop(self, cl, it, why):
        self.dropped.append((cl['id'], it['m'], why)); self.why[why] = self.why.get(why, 0) + 1
        return None

    def put(self, cl, it, key, model, x, y, z, yaw, lo, hi, solid, sc, fn=None):
        h = hi[2] - lo[2]; dim = max(hi[0] - lo[0], hi[1] - lo[1], h)      # (lo / hi are already scaled)
        if _on('MV_DRESS_TEMPLE_FADE'):          # round 5, perf A6: ground cover fades at 2,500; the rest merges (no fade)
            fade = FADE_GROUND if dim < SMALL_DIM else FADE_NONE
        elif cl.get('zone') == 'room': fade = ('1200', '1800')
        elif dim < 20.0: fade = ('900', '1300')
        elif dim < 80.0: fade = ('1600', '2400')
        else: fade = ('2600', '3600')
        cast = h >= SHADOW_H and not (_on('MV_DRESS_TEMPLE_SHADOW') and cl.get('roof', True))    # round 5, perf A1: none under a roof
        kw = dict(fademindist=fade[0], fademaxdist=fade[1], disableshadows='0' if cast else '1')
        skins = STOCK[key][4] if key in STOCK else ()
        sk = it['skin'] if it['skin'] in skins else (skins[0] if skins else None)
        if key.startswith('ab_') and 'wood' in skins and _on('MV_DRESS_TEMPLE_WOOD'): sk = 'wood'     # (round 5) painted_wood is a tint mask
        rc = None
        if _on('MV_DRESS_TEMPLE_OD'):            # (round 6 E1) olive drab on two boxes in three (the tint mask takes it), field wire olive
            if key.startswith('ab_') and 'painted_wood' in skins and zlib.crc32(('od %.0f %.0f' % (x, y)).encode()) % 3:
                sk, rc = 'painted_wood', OD_BOX
            elif key == 'spool': rc = OD_WIRE
        if sk: kw['skin'] = sk
        pitch, roll = it['pitch'], it['roll']
        tag = 'stack' if it['on'] is not None else None
        e = self.W.prop(None, x, y, z, yaw, pitch, roll, scale=sc if sc != (1.0, 1.0, 1.0) else 1.0, stock=model, solid='6' if solid else '0',
                        reg=True, check=False, tag=tag, ring_ok=True, **kw)
        if e is None: return self.drop(cl, it, 'World.prop refused')
        if rc:
            try:
                rca = e.attr('entity_properties')[2].attr('rendercolor')
                if rca is not None: rca[2] = rc
            except Exception:
                pass
        # nc: the item's centre along n in the frame (stacks use it)
        (nx, ny), (tx, ty) = self.frame(cl['f']); ax, ay = cl['a']
        c = _rot((lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0, yaw)
        cxw, cyw = x + c[0], y + c[1]
        e0, e1, e2, e3 = self.ext(lo, hi, yaw - cl['f'])
        rec = dict(cl=cl['id'], key=key, model=model, x=x, y=y, z=z, yaw=yaw, pitch=pitch, roll=roll, lo=lo, hi=hi, solid=solid, sc=sc,
                   u=(cxw - ax) * tx + (cyw - ay) * ty, nc=(cxw - ax) * nx + (cyw - ay) * ny, th=(e3 - e2) / 2.0, fn=fn,
                   tris=STOCK[key][3] if key in STOCK else TRIS.get(key, 0), cast=kw['disableshadows'] == '0', fade=kw['fademaxdist'],
                   skin=sk, rc=rc or '255 255 255')
        self.placed.append(rec)
        return rec


LAST = None


def build(W):
    global LAST
    if os.environ.get(ENV, '1') == '0':
        print('  temple dressing (r3m): %s=0, skipped' % ENV); return dict(skipped=True)
    try:
        tb = bounds_table()
        W.B.table.update(tb)
        for k in tb: W.B.cache.pop(k, None)
    except AttributeError:
        pass
    B = Build(W)
    for cl in active_clusters():
        B.cluster(cl)
    LAST = B
    from collections import Counter
    per = Counter(r['cl'] for r in B.placed)
    st = dict(props=len(B.placed), solid=sum(1 for r in B.placed if r['solid']), tris=sum(r['tris'] for r in B.placed), dropped=len(B.dropped),
              why=dict(B.why), clusters=dict(per), casters=sum(1 for r in B.placed if r.get('cast')), faded=sum(1 for r in B.placed if r.get('fade', '0') != '0'))
    return st
