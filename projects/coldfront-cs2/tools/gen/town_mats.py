"""town_mats.py: materials of the town by short key, added to ctx.MATS as (stock CS2 path, units one picture covers, grey stand-in).
Every picture was looked at on a contact sheet decoded from the install (not on a lit wall in CS2). Do not use MATS['plaster_b'] on houses:
cbble_painted_plaster_1c is wallpaper with croissants. check(C) looks every path up in the pak listing. AI-generated (Claude) for skink52."""
import os
import ctx as X
import ember                                             # the coals of the bakery's oven: ours when ember.py has written them
import town_parts as T

HC, HR, WD, OV = 'materials/concrete/hr_c/hr_concrete_wall_', 'materials/de_train/hr_train_s2/', 'materials/hr_massive/', 'materials/de_overpass/'
O_ASPH = OV + 'asphalt/asphalt_road_worn_01.vmat'
TINT = {}                                                # tint in the material, only for the preview: the pictures of the painted walls are plain white
M = {
    # painted plaster, west: warm and light; east: grey, dull green, dull blue
    'w_white': ('materials/cbble/plaster/cbble_painted_plaster_1.vmat', 256, 'wall'), 'w_cream': (HC + 'painted_002_yellow_light.vmat', 256, 'wall'),
    'w_warm': (HC + 'painted_002_grey_warm.vmat', 256, 'wall'), 'w_tan': ('materials/cs_italy/hpe_plaster_tan_wall.vmat', 256,
        'wall'), 'w_green': (HC + 'painted_002_green_light.vmat', 256, 'wall'),
    'w_ochre': (HC + 'painted_002_orange.vmat', 256, 'wall'), 'e_render': ('materials/cbble/plaster/cbble_plaster_04.vmat', 256,
        'wall'), 'e_grey': (OV + 'brick/plaster_brick_3.vmat', 256, 'wall'),
    'e_pale': ('materials/cbble/plaster/cbble_plaster_01.vmat', 256, 'wall'), 'e_olive': (HC + 'painted_002_green.vmat', 256,
        'wall'), 'e_blue': (HC + 'painted_002_blue_light.vmat', 256, 'wall'),
    'brick_r': (HR + 'brick/hrts2_brick_01.vmat', 128, 'wall'), 'brick_w': ('materials/de_overpass/brick/plaster_brick_2.vmat', 192, 'wall'),
    'rubble': ('materials/de_inferno/stone/inferno_stone_wall_07.vmat', 192, 'wall'), 'ashlar': ('materials/de_inferno/stone/stone_wall_church_inferno_01.vmat', 192, 'wall'),
    'plinth': (OV + 'construction/stone_wall_1.vmat', 192, 'low'), 'slabs': (HC + '005.vmat', 256,
        'wall'), 'siding': ('materials/de_cache/concrete/ch2_concrete_siding_001.vmat', 256, 'wall'),
    'concrete': (HC + '006.vmat', 256, 'wall'), 'inside': (HC + 'painted_003.vmat', 256, 'wall'), 'inside_g': (HC + 'painted_002_grey.vmat', 256, 'wall'),
    # roofs
    'r_red': ('materials/de_cbble/rooftile02.vmat', 176, 'part'), 'r_brown': ('materials/cs_italy/tileroof01.vmat', 160,
        'part'), 'r_slate': ('materials/cbble/roof_tile_1/roof_tile_1a.vmat', 160, 'part'),
    'r_scale': ('materials/de_cbble/rooftile_a_01.vmat', 128, 'part'), 'r_eternit': ('materials/shared_base/roofing/shifer_corrugated_roof_tile_001.vmat', 192, 'part'),
    'r_felt': ('materials/concrete/hr_c/hr_concrete_roof_001.vmat', 256, 'part'), 'r_tin': ('materials/metal/hr_metal/hr_metal_corrugated_001_grey.vmat', 160, 'part'),
    # wood, metal, glass
    'floor_w': (WD + 'wood_planks_1.vmat', 128, 'floor'),
    'timber': (WD + 'wood_planks_2.vmat', 96, 'road'), 'timber_r': (HR + 'wood/hrts2_wood_floor_boards_01_paint_red.vmat', 128,
        'road'), 'fascia': (WD + 'wood_planks_2.vmat', 96, 'road'),
    'barge': (WD + 'wood_planks_4.vmat', 96, 'low'), 'planks': (WD + 'wood_planks_1.vmat', 128, 'part'), 'planks_d': (WD + 'wood_planks_2.vmat', 128, 'part'),
    'frame': (HC + '001b_painted.vmat', 256, 'floor'), 'frame_d': (WD + 'wood_planks_2.vmat', 64, 'road'), 'sill': (HC + '004.vmat', 256, 'low'),
    'sh_green': (HR + 'wood/hrts2_wood_floor_boards_01_paint_green.vmat', 96, 'part'), 'sh_red': (HR + 'wood/hrts2_wood_floor_boards_01_paint_red.vmat', 96,
        'part'), 'sh_brown': (WD + 'wood_planks_4.vmat', 96, 'part'),
    'sh_blue': (HC + 'painted_002_blue.vmat', 128, 'part'), 'gutter': (HR + 'metal/hrts2_metal_panelling_01.vmat', 128,
        'low'), 'iron': ('materials/de_overpass/metal/rusty_metal_1.vmat', 128, 'road'),
    'shutter_m': ('materials/metal/hr_metal/hr_metal_corrugated_001_grey.vmat', 128, 'part'), 'pane': ('materials/glass/window_opaque_1.vmat', 96,
        'road'), 'pane_lit': ('materials/glass/window_opaque_1_lit.vmat', 96, 'floor'),
    'red': (HC + 'painted_002_red.vmat', 128, 'part'), 'white': (HC + 'painted_002b.vmat', 256, 'floor'), 'yellow': (HC + 'painted_002_yellow.vmat', 128, 'part'),
    'soot': (O_ASPH, 128, 'road'),
    'mesh': ('materials/models/props/de_nuke/hr_nuke/chainlink_fence_001/chainlink_fence_wire_001.vmat', 64, 'low'),
    # things on the ground
    'straw': ('materials/de_inferno/ground/inferno_straw_filling_01.vmat', 96, 'part'), 'sack': ('materials/cs_italy/hpe_plaster_tan_wall.vmat', 96,
        'part'), 'heap': (OV + 'nature/dirt_ground_1.vmat', 192, 'low'),
    'rock': ('materials/de_inferno/stone/inferno_stone_wall_07.vmat', 128, 'low'), 'steel': (HC + 'painted_002_green.vmat', 128, 'low'), 'sack2': ('materials/cs_italy/hpe_plaster_tan_wall.vmat', 96, 'part'),
    'debris': (HR + 'asphalt/hrts2_asphalt_01_rubble.vmat', 128, 'low'), 'earth': ('materials/de_ancient/hr_ancient_ground_mud_03_wet.vmat', 256,
        'road'), 'hedge': (OV + 'nature/wild_grass_2.vmat', 128, 'low'),
    'log': ('materials/foliage/trees/bark/foliage_bark_pine_01.vmat', 64, 'part'), 'saltw': (HC + 'painted_001.vmat', 256,
        'floor'), 'canvas': (HC + 'painted_002_green.vmat', 192, 'part'),
}
TINT.update({HC + 'painted_002_yellow_light.vmat': (1, .94, .76), HC + 'painted_002_grey_warm.vmat': (.9, .88, .83), HC + 'painted_002_green_light.vmat': (.82, .88, .7),
    HC + 'painted_002_orange.vmat': (.77, .56, .25),
    HC + 'painted_002_green.vmat': (.59, .67, .45), HC + 'painted_002_blue_light.vmat': (.5, .59, .66), HC + 'painted_002_grey.vmat': (.63, .64,
        .62), HC + 'painted_002_blue.vmat': (.22, .46, .63),
        HC + 'painted_002_red.vmat': (.65, .33, .22), HC + 'painted_002_yellow.vmat': (.96, .78, .19), HR + 'wood/hrts2_wood_floor_boards_01_paint_green.vmat': (.85, 1.1, .97),
    'materials/metal/hr_metal/hr_metal_corrugated_001_grey.vmat': (.62, .64, .66)})
# rows of ctx.MATS that showed the wrong thing or the wrong size when looked at (test/gen/mat_audit.py): what is written here wins. Still stock; with --own ground_own.use puts ours over it
FIX = {'plaster_b': ('materials/cbble/plaster/cbble_plaster_04.vmat', 256, 'wall'),                      # was wallpaper with hedgehogs
    'brick': (HR + 'brick/hrts2_brick_01.vmat', 192, 'wall'),                                             # was pale blocks 24 u high
    'tile': ('materials/de_cbble/rooftile02.vmat', 150, 'part'),                                          # was grey slate; a tile shows 13 u of itself
    'cobble': (OV + 'ground/cobblestone_ground_1.vmat', 96, 'road'), 'sett': (OV + 'ground/cobblestone_ground_2.vmat', 96, 'road'),              # stones were 17 and 22 u wide
    'boards': (None, 64, None), 'cover': (None, 64, None), 'floor_in': (None, 80, None),   # planks were 13 to 18 u wide
    'bark': ('materials/foliage/trees/bark/foliage_bark_pine_01.vmat', 64, 'part'),                       # was planks
    'dirt': (OV + 'nature/dirt_ground_2.vmat', 256, None)}                                                # was wet all over
M.update(brick_r=(HR + 'brick/hrts2_brick_01.vmat', 192, 'wall'), r_red=('materials/de_cbble/rooftile02.vmat', 150, 'part'), r_slate=('materials/cbble/roof_tile_1/roof_tile_1a.vmat', 88, 'part'),
    r_scale=('materials/de_cbble/rooftile_a_01.vmat', 100, 'part'), mesh=(M['mesh'][0], 20, 'low'), earth=(OV + 'nature/dirt_ground_2.vmat', 256, 'road'))
M['ember'] = X.MATS['glow']                              # check() puts ours over it
X.MATS.update({k: v for k, v in M.items() if k not in X.MATS or k in ('iron',)})
for k, v in FIX.items(): X.MATS[k] = tuple(a if a is not None else b for a, b in zip(v, X.MATS[k]))
T.UPRIGHT |= {'timber', 'timber_r', 'fascia', 'barge', 'planks', 'planks_d', 'frame_d', 'sh_green', 'sh_red', 'sh_brown', 'boards', 'log'}


def check(C):
    """stops at the start of a run when a path is not in the install"""
    miss = sorted({v[0] for v in list(M.values()) + [X.MATS[k] for k in FIX] if v[0] not in C.pak and not v[0].startswith('materials/coldfront/')})
    if miss: raise SystemExit('town_mats, not in the install: ' + ', '.join(miss))
    if C.own and C.look == 'full' and os.path.exists('%s/%s.vmat' % (ember.OUT, ember.NAME)): X.MATS['ember'] = (ember.NAME + '.vmat', 32, 'part'); X.vmesh.TEX_SIZE[ember.NAME + '.vmat'] = (256, 256)
    import ground_own
    if ground_own.use(C): C.note('own materials of ground_own.py are in')
