"""room_sets.py: the furniture of town_rooms.py: which stock props, how they stand together, and which room gets what.

  PROPS   short name -> (model without models/ and .vmdl, the way its front looks in degrees). Every one was drawn and looked at offline; bounds come from data/stock_prop_facts.jsonl
  SETS    name -> (width, depth, height, builder[, dict(parts=[(x0, x1, d0, d1, height)] men run into, mid=1 stands free in the room)])
  JOBS    room -> function that lines its walls and furnishes it, the most telling things first: what finds no place is left out
AI-generated (Claude) for skink52."""
import json, math, os
import props_in as I, shapes as S, town_parts as T

FACTS = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/') + '/../../../../data/stock_prop_facts.jsonl'
IT, INF, OP, GE, P_, HI = 'cs_italy/', 'de_inferno/', 'de_overpass/', 'generic/', 'props/', 'props/de_inferno/hr_i/'
PROPS = {'shoe': ('props_junk/shoe001a', 0), 'fieldphone': (GE + 'retro_phone_01/retro_phone_01', 0), 'basket': (P_ + 'de_dust/hr_dust/dust_grain_basket/dust_grain_basket_01', 0), 'bellrope': (GE + 'church_bell_01/church_bell_01_rope_01_a', 0), 'lantern': (P_ + 'cs_italy/it_lantern1_off', 0), 'hammer': (GE + 'toolkit_01/hammer_01', 0), 'candles': (P_ + 'de_ancient/ancient_lighting/ancient_lighting_candle_cluster_02_lit', 0), 'palletblocks': (P_ + 'de_vertigo/pallet_cinderblock01', 90), 'woodbucket': (IT + 'props/bucket/wood_bucket_1', 0), 'mattress': (IT + 'interior/bedroom/interior_bed_mattress_1', 0), 'pillow': (IT + 'interior/bedroom/interior_bed_pillow_1', 0), 'armchair': (IT + 'interior/living/couch_chair_base_1', 0),
    'overall': (P_ + 'de_nuke/hr_nuke/nuke_clothes/nuke_overall', 0), 'undershirt': (P_ + 'de_nuke/hr_nuke/nuke_clothes/nuke_tank_top', 0), 'trousers': (IT + 'props/clothing/italy_hanging_clothes_1', 0),
    'dress': (IT + 'props/clothing/italy_hanging_clothes_2', 0), 'shirt': (IT + 'props/clothing/italy_hanging_clothes_3', 0), 'sweater': (IT + 'props/clothing/italy_hanging_clothes_4', 0), 'coathooks_l': (P_ + 'de_train/hr_train_s2/train_stairs/train_stair_old_wood_coat_hooks_01', 90),
    'clothes1': ('props_interiors/clothing_pile1', 0), 'clothes2': ('props_interiors/clothing_pile2', 0), 'clothes3': ('props_interiors/clothing_pile3', 0), 'clothes_cap': (P_ + 'de_train/hr_t/trash_c/hr_clothes_pile', 0),
    'curtain_tie': (IT + 'curtains/interior_curtain_2', 0), 'curtain_flower': (HI + 'curtains_pulled/curtains_pulled', 0), 'curtain_l': ('de_cbble/cbble_curtains/cbble_curtain_long/cbble_curtain_long_left_lp', 0), 'curtain_r': ('de_cbble/cbble_curtains/cbble_curtain_long/cbble_curtain_long_right_lp', 0),
    'blind': ('de_cbble/cbble_curtains/cbble_roll_up_curtain/cbble_roll_up_curtain_02_lp', 0),
    'cushion': (IT + 'interior/living/couch_chair_cushion_1', 0), 'chest': (IT + 'interior/office/cabinet_chest_1', 0), 'console': (IT + 'interior/office/end_table_wood_1', 0), 'bartable': (IT + 'italy_bar_table/italy_bar_table', 90),
    'bookpile': (IT + 'props/books/italy_books_4', 0), 'broom': (IT + 'props/broom/italy_broom_1', 0), 
    'radio': (IT + 'props/radio/vintage_radio_1', 0), 'chair': (IT + 'seating/chair/wood_chair_1', 0), 'fruitbox': (IT + 'props/box/italy_wood_fruit_box_1', 0),
    'curtain': (IT + 'curtains/interior_curtain_1', 0), 'pew': (INF + 'generic/church_bench_01', 90), 'sidetable': (INF + 'generic/side_table_square_01', 0), 'buffet': (INF + 'inferno_winebar_interior_01/inferno_winebar_shelve_01', 0),
    'painting1': (INF + 'inferno_paintings_01/inferno_painting_01', 0), 'painting3': (INF + 'inferno_paintings_01/inferno_painting_03', 0), 'kettle': (INF + 'inferno_kitchen_01/kettle_01_2', 0),
    'sink': (OP + 'overpass_sink/overpass_sink', 0), 'fusebox': (OP + 'overpass_fuse_box/overpass_fuse_box_01a', 0), 'barrow': (OP + 'junk/wheelbarrow01a/wheelbarrow01a', 90),
    'milkcrate': (OP + 'decorations/milk_crate/plastic_milk_crate_1', 0), 'cement': (OP + 'construction/cement_bags/cement_bag_stack_12', 0), 'couch': (GE + 'furniture/couch_01/couch_01', 0),
    'officechair': (GE + 'office_chair_02/office_chair_02', 0), 'papers': (GE + 'office_stationary_01/office_stationary_papers_01', 0), 'folders': (GE + 'office_stationary_01/office_stationary_papers_10', 0),
    'desk': (GE + 'retro_office_desk_01/retro_office_desk_01', 0), 'drum': (GE + 'metal_barrel_001/metal_barrel_001', 0), 'crate': (GE + 'crate_wooden_01/crate_wooden_01_a', 0), 'crate_s': (GE + 'crate_wooden_01/crate_wooden_01_c', 0),
    'ammobox': (GE + 'ammo_box_01/ammo_box_01_small', 0), 'toolbox': (GE + 'toolkit_01/toolbox_01_closed', 90), 'toolbox_open': (GE + 'toolkit_01/toolbox_01_open', 90), 'shovel': (GE + 'gardening_tools_kit_01/gardening_tools_shovel', 0),
    'ladder': (GE + 'ladder_01/ladder_01_closed', 90), 'bottle1': (GE + 'winebottle_kit_01/wine_bottle_02_a', 0), 'bottle2': (GE + 'winebottle_kit_01/wine_bottle_02_c', 0), 'plate': (GE + 'tableware_kit_01/tablewarekit01_tableplate_01', 0),
    'worktable': (P_ + 'coop_cementplant/furniture/coop_wooden_table', 0), 'woodradio': (P_ + 'cs_italy/radio_wooden', 0), 'bookshelf': (P_ + 'cs_office/bookshelf1', 0), 'filecab': (P_ + 'cs_office/file_cabinet1', 0),
    'filecabs': (P_ + 'de_nuke/file_cabinet1_group', 0), 'filebox': (P_ + 'cs_office/file_box', 0), 'mug': (P_ + 'cs_office/coffee_mug', 0),
    'metalshelf1': (P_ + 'cs_office/shelves_metal1', 0), 'metalshelf2': (P_ + 'cs_office/shelves_metal2', 0), 'haybale': (HI + 'hay_bale/hay_bale_a', 90),
    'goodchair': (HI + 'inferno_chair/inferno_chair', 0), 'tallclock': (HI + 'inferno_clock/inferno_clock', 0), 'painting_a': (HI + 'inferno_paintings/inferno_paintings_02', 0), 'painting_b': (HI + 'inferno_paintings/inferno_paintings_03', 0),
    'gramophone': (HI + 'inferno_vintage_radio/inferno_vintage_radio', 0), 'boiler': (HI + 'inferno_water_heater/inferno_water_heater', 0), 'rug': (HI + 'rug_set/rug_set_a', 0), 'goodtable': (HI + 'table_a/table_a', 0),
    'winebarrel': (P_ + 'de_inferno/wine_barrel_static', 0), 'rad_start': (GE + 'radiator_01/radiator_start_01_a', 0), 'rad_rib': (GE + 'radiator_01/radiator_tiling_01_a', 0), 'rad_end': (GE + 'radiator_01/radiator_end_01_a', 0), 'rad_foot1': (GE + 'radiator_01/radiator_start_01_a_feet', 0), 'rad_foot2': (GE + 'radiator_01/radiator_end_01_a_feet', 0), 'tv': (GE + 'tv_crt_01/tv_crt_01', 0), 'clock': (P_ + 'de_nuke/clock', 0), 'lockers': (P_ + 'de_train/lockers001a', 0),
    'coathooks': (P_ + 'de_train/hr_train_s2/train_stairs/train_stair_old_wood_coat_hooks_02', 90), 'timeclock': (P_ + 'de_train/hr_train_s2/train_electronics/train_electronics_punch_card_clock_01', 90),
    'flour': (P_ + 'de_dust/hr_dust/dust_flour_sack/dust_flour_sack', 90), 'flourstack': (P_ + 'de_dust/hr_dust/dust_flour_sack/dust_flour_sack_stack_02', 0), 'cooker': ('props_c17/furniturestove001a', 0), 'pot': ('props_c17/metalpot001a', 0),
    'dresser': ('props_interiors/dresser_short', 0), 'tablelamp': ('props_interiors/lamp_table02', 0), 'telephone': ('props_interiors/phone_motel_new', 90), 'clipboards': ('props_interiors/clipboardholder01', 0), 'smalltable': ('props_interiors/table_end', 0),
    'tyre': ('props_urban/tire001', 0), 'bucket': ('props_junk/metalbucket01a_static', 0), 'loaf': ('food/bread/bread02a', 0), 'roll': ('food/bread/bread04a', 0), 'desklamp': ('de_safehouse/lamp/table_lamp_metal_1', 0)}
# read from the models with create/s2 (28 Dec 2026): these three are not in the facts file
MORE = {'curtain_l': ((3.8, -22.7, .1), (25.4, 18.4, 172.5), 1110), 'curtain_r': ((-.4, -18.1, .2), (23.5, 34.2, 172.4), 798), 'blind': ((-2.3, -19.3, -10.5), (2.3, 19.3, .8), 768)}
KIND = {'pair': ('curtain', 'curtain', 26), 'tie': ('curtain_tie', 'curtain_tie', 24), 'flower': ('curtain_flower', 'curtain_flower', 18), 'long': ('curtain_l', 'curtain_r', 34)}      # left, right, how much longer than the window
TURNED = ('curtain_tie',)                                # the right one is the left one seen from behind (their cloth is drawn on both sides)
_facts = {}


def facts():
    """{short name: (lo, hi, triangles)} of the props above"""
    if not _facts:
        want = {'models/%s.vmdl' % p: n for n, (p, _) in PROPS.items()}
        for l in open(FACTS, encoding='utf8'):
            d = json.loads(l); n = want.get(d['model'])
            if n: _facts[n] = (d['lo'], d['hi'], d['tris'])
        for n, q in MORE.items(): _facts.setdefault(n, q)
    return _facts


def span(name): lo, hi, _ = facts()[name]; x, y, z = [hi[k] - lo[k] for k in range(3)]; return (x, y, z) if PROPS[name][1] % 180 else (y, x, z)      # width, depth, height with its front to the room


# ---------------------------------------------------------------- builders: P = Spot (x along the wall, d away from it, z up)
def things(P, names, x0, x1, d, z, turn=20):
    """small things in a row on a table"""
    r = P.R.r; n = len(names)
    for k, m in enumerate(names):
        if m: P.prop(m, x0 + (x1 - x0) * (k + .5) / n + r.uniform(-1.5, 1.5), d + r.uniform(-2, 2), z, r.uniform(-turn, turn))


def bed(P):
    if I.own(P, 'bed'): return
    P.box(-38, 38, 0, 3, 0, 44, 'sh_brown', 'b'); P.box(-40, 40, 0, 4, 44, 47, 'timber', 'b'); P.box(-37, 37, 3, 90, 5, 13, 'sh_brown', '', 'detail'); P.box(-38, 38, 90, 93, 0, 26, 'sh_brown'); P.prop('mattress', 0, 46, 11, 0, True)
    for x in (-18, 18): P.prop('pillow', x, 14, 24)


def cot(P, z=0.0, blanket='canvas'):
    if not z and I.own(P, 'cot'): return
    for x in (-18, 18):
        for d, h in ((2, 30), (82, 24)): P.box(x - 1.2, x + 1.2, d - 1.2, d + 1.2, z - 10 if z else 0, z + h, 'iron')
    P.box(-18, 18, 1, 3, z + 24, z + 26, 'iron'); P.box(-18, 18, 81, 83, z + 21, z + 23, 'iron'); P.box(-18, 18, 2, 82, z + 11, z + 13, 'iron', '', 'detail'); P.box(-17, 17, 3, 81, z + 13, z + 19, 'sack', 'u', 'detail')
    P.box(-18, 18, 26, 81.6, z + 14, z + 20, blanket, 'u'); P.box(-18.2, 18.2, 26, 33, z + 14.5, z + 20.6, 'white', 'u'); P.prop('pillow', 0, 13, z + 18, 0, scale=.9)


def bunk(P):
    if I.own(P, 'bunk'): return
    cot(P); cot(P, 34.0)


def along(P, name):
    """a cot or bunk that stands with its long side on the wall"""
    a = math.radians(P.yaw + 90); o, e = P.xy(0, 0), P.xy(1, 0); g = 1 if (e[0] - o[0]) * math.cos(a) + (e[1] - o[1]) * math.sin(a) > 0 else -1
    if I.own(P, name, -42 * g, 19.5, turn=90): return
    for z in (0, 34) if name == 'bunk' else (0,): P.box(-41, 41, 1, 37, z + 12, z + 19, 'sack', '', 'detail'); P.box(-20, 41, .8, 37.4, z + 14, z + 20, 'canvas', '')
    [P.box(x - 1.2, x + 1.2, d - 1.2, d + 1.2, 0, 62 if name == 'bunk' else 28, 'iron') for x in (-41, 41) for d in (2, 36)]


def wardrobe(P):
    if I.own(P, 'wardrobe'): return
    P.box(-23, 23, 0, 21, 4, 84, 'sh_brown', 'bu', 'detail'); P.box(-21, 21, 1, 19, 0, 4, 'timber', 'b'); P.box(-25, 25, 0, 23, 84, 88, 'timber', 'b')
    for g in (-1, 1): P.box(g, g * 21, 21, 22, 9, 80, 'planks_d', 'b'); P.box(g * 4, g * 18, 22, 22.6, 14, 42, 'sh_brown', 'b'); P.box(g * 4, g * 18, 22, 22.6, 47, 76, 'sh_brown', 'b'); P.box(g * 1.6, g * 3, 22, 23.4, 42, 47, 'gutter', 'b')


def tilestove(P, k=1.0):
    if I.own(P, 'stove', scale=k): P.round(0, 8 * k, 4, 84 * k, P.R.F.high + 1, 'iron', 10); return
    P.box(-18, 18, 0, 28, 0, 8, 'brick_r', 'bu', 'detail'); P.box(-16, 16, 0, 26, 8, 48, 'tiles_o', 'bu', 'detail'); P.box(-18, 18, 0, 28, 48, 52, 'sill', 'b'); P.box(-13, 13, 0, 22, 52, 82, 'tiles_o', 'bu', 'detail')
    P.box(-15, 15, 0, 24, 82, 86, 'sill', 'b'); P.box(-8.5, 8.5, 26, 26.8, 12.5, 29.5, 'soot', 'b'); P.box(-7, 7, 26.8, 28, 14, 28, 'iron', 'b'); P.box(3, 5, 28, 29.2, 20, 22, 'gutter', 'b'); P.box(-20, 20, 28.2, 44, 0, .9, 'iron', 'u')
    P.round(0, 8, 4, 86, P.R.F.high + 1, 'iron', 8); P.round(12, 36, 5, .9, 11, 'iron', 8, 'soot', r1=6)


def cooker(P): P.prop('cooker', 0, 18, 0, 0, True); P.prop('kettle', -12, 22, 40, 40); P.prop('pot', 13, 14, 40, 0, scale=.8); P.round(0, 4, 3.4, 40, P.R.F.high + 1, 'iron', 8)
def sink(P): P.prop('sink', 0, 12, 10); P.box(-21, 21, 1, 19, 0, 27, 'white', 'bt', 'detail'); P.box(-1, 1, 19, 19.6, 3, 24, 'gutter', 'b')


def counter(P, top=(), mat='planks', face='planks_d', e=48):
    if I.own(P, 'counter', scale=(e / 48.0, 1.0, 1.0)): things(P, top, 2 - e, e - 2, 12, 40); return
    P.box(-e, e, 0, 22, 0, 37, mat, 'btu', 'detail'); P.box(-e - 2, e + 2, 0, 25, 37, 40, 'timber', 'b', 'detail'); things(P, top, 2 - e, e - 2, 12, 40)
    for x in (-32, 0, 32) if e > 40 else (-15, 15): P.box(x - 14, x + 14, 22, 22.8, 6, 32, face, 'b')


FILL = {'jars': (('white', 'sh_blue', 'sh_brown', 'pane', 'w_cream'), (3.2, 5), (6, 10), .85), 'tins': (('red', 'yellow', 'sh_green', 'white', 'sh_blue', 'gutter'), (5, 9), (5, 11), .8),
        'files': (('sh_brown', 'sack', 'canvas', 'w_cream', 'sh_blue'), (2.2, 4), (11, 13), .88), 'tools': (('iron', 'gutter', 'sh_red', 'steel'), (6, 14), (4, 10), .7)}      # colours, width, height, how full


def shelf(P, w=60, fill='tins', h=80, levels=4, d=15):
    """board shelf along a wall, filled: jars, tins, files, bread, tools"""
    r = P.R.r; e = w / 2; step = (h - 6) / levels
    if I.ready(P.R.C):
        low = h < 60; step = step if low else 14.8; two = w > 45
        if low:
            for x in (-e, e - 1.8): P.box(x, x + 1.8, 0, d, 0, h, 'planks_d', 'b', 'detail')
            P.box(-e + 1.8, e - 1.8, 0, .8, 0, h, 'planks_d', 'bulrt'); [P.box(-e + 1.8, e - 1.8, .8, d - .2, 2.4 + k * step, 4 + k * step, 'planks', 'blr', 'detail') for k in range(levels)]
        else: I.own(P, 'shelf', scale=(w / 60.0, d / 15.0, 1.0)); levels = 5
        for k in range(levels):
            z = 4 + k * step
            if fill == 'bread' and k: [P.prop('loaf' if (k + 2 * j) % 5 == 0 else 'roll', -e + 8 + j * 13, d * .55, z, r.uniform(60, 120), small=True, scale=1.0 if (k + 2 * j) % 5 == 0 else r.uniform(1.25, 1.6)) for j in range(int(w / 13)) if r.random() < .75]
            elif fill == 'tools': [P.prop(m, x + r.uniform(-1, 1), d * .55, z, r.uniform(-8, 8), small=True, scale=.8) if r.random() < .8 else None for x, m in zip((-e * .55, e * .5), (('toolbox', 'ammobox'), ('ammobox', 'bucket'), ('bucket', 'toolbox'), ('ammobox', 'toolbox'), ('toolbox', 'ammobox'))[(k + int(e)) % 5])]
            else: [I.own(P, 'tins' if fill == 'bread' else fill, x + (0 if two else r.uniform(-3, 3)), 1.2, z, .9 if low else 1.0, solid=False) for x in ((-14, 14) if two else (0,)) if r.random() < (.93 if low else .87)]
        return
    for x in (-e, e - 2): P.box(x, x + 2, 0, d, 0, h, 'planks_d', 'b', 'detail')
    P.box(-e + 2, e - 2, 0, 1, 0, h, 'planks_d', 'bulrt')
    for k in range(levels + 1): P.box(-e + 2, e - 2, 1, d, 2.4 + k * step, 4 + k * step, 'planks', 'blr', 'detail' if k in (0, levels) else 'trim')
    for k in range(levels):
        z = 4 + k * step; x = -e + 3
        if fill == 'bread': [P.prop('loaf' if (k + j) % 3 else 'roll', -e + 8 + j * 13, d * .55, z, r.uniform(60, 120), small=True) for j in range(int(w / 13)) if r.random() < .75]; continue
        cols, wide, tall, full = FILL[fill]
        while x < e - 5:
            a, y = r.uniform(*wide), min(step - 4, r.uniform(*tall))
            if r.random() < full and x + a < e - 2.5:
                m = r.choice(cols); b = r.uniform(.3, .42) * d
                if fill == 'jars' and r.random() < .3: P.round(x + a / 2, d * .55, a / 2, z, z + y, m, 6, 'timber')      # few round ones: a jar costs 20 triangles, a box 8
                else: P.box(x, x + a, d * .55 - b, d * .55 + b, z, z + y, m, 'bu')
            x += a + (.35 if fill == 'files' else r.uniform(.8, 2.4))


def table_for_two(P): P.prop('bartable', 0, 35, 0, 0, True); P.prop('chair', -3, 11, 0, 0, True); P.prop('chair', 4, 59, 0, 180, True); things(P, ('mug', 'bottle1', 'plate'), -17, 17, 35, 29.5)


def big_table(P, top=('plate', 'mug', 'bottle2', 'plate')):
    P.prop('worktable', 0, 41, 0, 0, True); things(P, top, -34, 34, 41, 37)
    for x, d, t in ((-20, 11, 0), (20, 12, 0), (-18, 71, 180), (22, 70, 180)): P.prop('chair', x, d, 0, t + P.R.r.uniform(-14, 14), True)


def dining(P):
    P.prop('goodtable', 0, 45, 0, 0, True); things(P, ('plate', 'plate', 'bottle1', 'plate'), -36, 36, 45, 33.3)
    for x, d, t in ((-22, 13, 0), (22, 13, 0), (-20, 77, 180), (24, 76, 180)): P.prop('goodchair', x, d, 0, t, True)


def writing_desk(P):
    P.prop('desk', 0, 19, 0, 0, True); P.prop('officechair', 2, 52, 0, 180 + P.R.r.uniform(-25, 25), True); P.prop('papers', 4, 19, 37.2, 12); P.prop('folders', -30, 16, 37.2, 80); P.prop('telephone', 30, 14, 37.2, 10); P.prop('desklamp', -12, 9, 37.2, 60)


def workbench(P):
    P.prop('worktable', 0, 19, 0, 0, True); P.prop('toolbox_open', -20, 19, 36.8, 5); P.prop('crate_s', 8, 18, 0, 90); P.box(22, 32, 10, 24, 36.9, 43, 'iron', 'u'); P.box(25, 29, 24, 28, 38, 43, 'iron')
    for k in range(3): P.box(-2 + k * 6, k * 6, 12, 26 - 3 * k, 36.9, 38.2, 'gutter', 'u')


def dough_table(P):
    P.prop('worktable', 0, 19, 0, 0, True); P.box(-35, 35, 3, 34, 36.9, 37.3, 'white', 'u'); P.round(28, 20, 7, 37.3, 43, 'sill', 10, 'white', r1=8); sack(P, -14, 19, 0)
    for k in range(5): P.prop('roll', -28 + 10 * k, 12 + 12 * (k % 2), 37.3, 30 * k, small=True)


def cloth_of(P): return {'E1': '255 250 238', 'B_mill': '255 250 238', 'vault': '222 216 204'}.get(P.R.F.id, '214 202 178')      # flour, salt; elsewhere seed and coal in jute
def sack(P, x, d, z, turn=0):
    if not I.own(P, 'sack', x, d - 12.5, z, turn=turn, solid=False, tint=cloth_of(P)): P.prop('flour', x, d, z, turn)
def flour(P):
    if I.own(P, 'sackpile', 0, 1, tint=cloth_of(P)): I.own(P, 'sackpile', -6, 3, 18.4, .8, tint=cloth_of(P)); return
    P.prop('flourstack', 0, 17, 0, 0, True); P.prop('flourstack', -6, 15, 18, 180, scale=.8)
def sofa(P): P.prop('couch', 0, 18, 0, 0, True)
def easy(P): P.prop('armchair', 0, 18, 0, 0, True); P.prop('cushion', 0, 20, 12)
def radio_table(P): P.prop('sidetable', 0, 13, 0, 0, True); P.prop('woodradio', -3, 11, 30); P.prop('mug', 8, 18, 30, 40)
def tv_table(P): P.prop('smalltable', 0, 17, 0, 0, True); P.prop('tv', 0, 17, 29, 0, scale=.85)
def radiator(P, d=6.5, ribs=7, k=.8):
    """cast iron, put together from the game's parts (its one-piece radiators have lost their textures). They grow along their own +y, which is one or the other way along the wall"""
    a, b = P.xy(0, 0), P.xy(1, 0); y = math.radians(P.yaw + 90); g = 1 if (b[0] - a[0]) * math.cos(y) + (b[1] - a[1]) * math.sin(y) > 0 else -1; L = 6.5 * k * ribs; mid = lambda n: (facts()[n][0][1] + facts()[n][1][1]) / 2 * k
    for n, y0, z in [('rad_start', 0, 4 * k), ('rad_end', L, 4 * k), ('rad_foot1', 0, 0), ('rad_foot2', L, 0)] + [('rad_rib', 6.5 * k * i, 4 * k) for i in range(ribs)]:
        P.prop(n, g * (y0 + mid(n) - L / 2 - .5), d, z, 0, n == 'rad_rib', scale=k, small=False)


def dresser(P): P.prop('dresser', 0, 16, 0, 0, True); P.prop('tablelamp', -20, 13, 44); P.prop('bookpile', 18, 14, 44, 20)
def files(P): P.prop('filecabs', 0, 14.5, 0, 0, True); P.prop('filebox', -14, 14, 63); P.prop('folders', 16, 14, 63, 10)
def filecab(P): P.prop('filecab', 0, 14.5, 0, 0, True)
def archive(P): P.prop('metalshelf1', 0, 17, 0, 0, True)
def stores(P): P.prop('metalshelf2', 0, 15.5, 0, 0, True)
def lockers(P): P.prop('lockers', 0, 9.5, 0, 0, True)
def buffet(P): P.prop('buffet', 0, 12, 0, 0, True)
def bookshelf(P): P.prop('bookshelf', 0, 7.5, 0, 0, True)
def tallclock(P): P.prop('tallclock', 0, 11, 0, 0, True)
def chest(P): P.prop('chest', 0, 22, 0, 0, True); P.prop('radio', -22, 20, 55, 8); P.prop('bookpile', 20, 20, 55, 70)
def boiler(P): P.prop('boiler', -8, 16, 0, 0, True); P.round(-8, 12, 4, 86, P.R.F.high + 1, 'iron', 8); P.prop('bucket', 16, 14, 0, 30)
def pews(P): P.prop('pew', 0, 10, 0, 0, True)
def chairs3(P): [P.prop('chair', x, 11, 0, P.R.r.uniform(-6, 6), True) for x in (-24, 0, 24)]
def crates(P): P.prop('crate', -23, 23, 0, 3, True); P.prop('crate_s', 24, 13, 0, 0, True); P.prop('crate_s', 23, 13, 22, 6, True); P.prop('fruitbox', -24, 22, 44, 90)
def smallcrates(P): P.prop('crate_s', 0, 12, 0, 0, True); P.prop('crate_s', 1, 12, 22, 4, True); P.prop('ammobox', -4, 13, 44, 5)
def fruit(P): [P.prop('fruitbox', x + k * .6, 12, 8.4 * k, 3 * k - 4, not k) for x, n in ((-17, 4), (17, 3)) for k in range(n)]
def barrels(P): P.prop('winebarrel', -20, 20, 0, 0, True); P.prop('winebarrel', 20, 21, 0, 70, True)
def keg(P): P.prop('winebarrel', 0, 20, 0, 0, True); P.prop('mug', -5, 20, 47.5, 20); P.prop('bottle2', 6, 16, 47.5)
def drums(P): P.prop('drum', -17, 17, 0, 0, True); P.prop('drum', 17, 18, 0, 90, True)
# a bale is 14.4 high; straws stick out 5.8 below it, so the lowest stands at -5 and each next one 14.6 higher (v15 took the straws for the bale: gaps)
def hay(P): [P.prop('haybale', x, 17, 14.6 * k - 5, t, True) for k, (x, t) in enumerate(((0, 2), (-1, -3), (1, 2)))]; P.box(-34, 34, 2, 44, 0, .8, 'straw', 'u')
def haystack(P): [P.prop('haybale', x, d, z, t, True) for x, d, z, t in ((-27, 17, -5, 2), (27, 18, -5, -3), (-26, 17, 9.6, 3), (26, 17, 9.6, 0), (-27, 18, 24.2, -2), (25, 17, 24.2, 2), (2, 18, 38.8, -4))]; P.box(-58, 58, 2, 50, 0, .8, 'straw', 'u')
def tyres(P): [P.prop('tyre', (k % 2) * 1.5, 18, 10.2 * k, 50 * k, True, tilt=(90.0, 0.0), small=False) for k in range(4)]
def cement(P): P.prop('cement', 0, 28, 0, 0, True); P.prop('cement', 1, 27, 12, 180, True, scale=.9)
def barrow(P): P.prop('barrow', 0, 16, 0, 0, True)
def leans(P, name, x, lean=9.0, side=0.0, flip=False):
    """a tool with its head on the wall and its foot out from it, clear of the rail of the panelling (28 Dec 2026: they stood bolt upright). The pose comes from the real shape of the model: leaning.py"""
    import leaning; R = P.R; q = leaning.pose(name, lean, side, (2.0, R.rail + 1.4) if R.rail else None, flip); at = P.xy(x, q['out']); tris = facts()[name][2]
    R.C.prop('models/%s.vmdl' % PROPS[name][0], (at[0], at[1], R.z + q['up']), (P.yaw + q['yaw']) % 360, 1.0, 'room/%s/%s' % (R.key, name), '0', tilt=q['tilt'], disableshadows='0'); R.C._count('room/props'); R.C._count('room/prop triangles', tris); R.have.append(name)


def ladder(P): leans(P, 'ladder', 0, 8.0)
def broom(P): leans(P, 'broom', -12, 9.0, 2.0); P.prop('bucket', 6, 10, 0, 25)
def shovels(P): leans(P, 'shovel', -14, 8.0, 2.0); leans(P, 'shovel', 0, 9.0, -2.5, True); leans(P, 'broom', 14, 9.0, -1.0)
def milk(P): [P.prop('milkcrate', 0, 10 + k * .5, 15.2 * k, 4 * k, not k) for k in range(2)]
def console(P): P.prop('console', 0, 9, 0, 0, True); P.prop('gramophone', -12, 9, 36); P.prop('bookpile', 18, 9, 36, 30)


def manger(P):
    P.box(-40, 40, 0, 2, 12, 40, 'planks_d', 'b', 'detail'); P.box(-40, 40, 18, 20, 12, 30, 'planks', '', 'detail'); P.box(-40, 40, 2, 18, 12, 14, 'planks', '', 'detail'); P.box(-39, 39, 2, 18, 14, 27, 'straw', 'ubf')
    for x in (-38, 0, 38): P.box(x - 2, x + 2, 20, 21.6, 0, 30, 'timber')


def vat(P):
    P.round(0, 27, 26, 0, 34, 'planks_d', 14, 'soot', 'detail', 25); P.box(-3, 3, 6, 48, 34.2, 36, 'planks')
    for z in (6, 26): P.round(0, 27, 26.6, z, z + 2.4, 'iron', 14)


def quern(P):
    """mill stones in their wooden tub, the hopper over them, a sack of flour beside"""
    if I.own(P, 'quern'): return
    P.box(-30, 30, 0, 58, 0, 22, 'timber', 'u', 'detail'); P.round(0, 29, 27, 22, 42, 'planks', 14, 'planks_d', 'detail'); P.round(0, 29, 22, 42, 46, 'rock', 14, layer='detail')
    c = P.xy(0, 29); z = P.R.z; q0, q1 = [S.ccw(S.rect(c, (a, a), P.yaw)) for a in (10, 40)]; P.R.K.add('trim', T.loft([[(*c, z + 54) for c in q0], [(*c, z + 78) for c in q1]], ['planks_d'] * 4, ('planks_d', 'sack')))
    for x in (-19, 19):
        for d in (10, 48): P.box(x - 1.5, x + 1.5, d - 1.5, d + 1.5, 42, 78, 'timber')


def exam_couch(P):
    P.box(-37, 37, 2, 28, 24, 30, 'white', '', 'detail'); P.box(-37, -20, 2, 28, 30, 35, 'white', 'u')
    for x in (-34, 34):
        for d in (5, 25): P.box(x - 1.2, x + 1.2, d - 1.2, d + 1.2, 0, 24, 'gutter')


def stool(P): P.prop('chair', 0, 11, 0, P.R.r.uniform(-25, 25), True)
def lampstand(P): P.prop('smalltable', 0, 17, 0, 0, True); P.prop('tablelamp', -4, 14, 29); P.prop('bookpile', 8, 20, 29, 40)
def onecrate(P): P.prop('crate_s', 0, 12, 0, 3, True); P.prop('fruitbox', 0, 12, 22, 90)
def sacks(P): sack(P, -9.5, 13, 0, 8); sack(P, 10, 14, 0, -14); sack(P, 0, 13, 7.6, 4)


def trunk(P):
    if I.own(P, 'trunk'): return
    P.box(-19, 19, 0, 20, 1, 13, 'sh_brown', '', 'detail'); P.box(-19.6, 19.6, 0, 20.6, 13, 17, 'planks_d', '', 'detail'); P.box(-3, 3, 20.6, 21.2, 10, 15, 'gutter', 'b')      # low enough to step on
    for x in (-13, 13): P.box(x - 1.2, x + 1.2, 0, 21, .5, 17.5, 'iron', 'b')


def lowshelf(P, fill='files'): shelf(P, 60, fill, 33, 2, 13); P.box(-31, 31, 0, 14, 33, 34.4, 'timber', 'b')
def lowbench(P): lowshelf(P, 'tools'); P.box(-20, -12, 2, 13, 34.4, 39, 'sh_blue', 'u'); P.box(-19, -13, 11, 15.5, 36, 41, 'iron'); P.box(-16.6, -15.4, 15.5, 21, 37, 38.2, 'gutter'); P.box(4, 17, 4, 6, 34.4, 35.6, 'gutter', 'u'); P.box(7, 9, 7, 13, 34.4, 35.2, 'iron', 'u')      # with a vice


# ---- what somebody left this morning
def fallen(P): P.prop('chair', 0, 19, 0, P.R.r.uniform(-60, 60), True, tilt=(0.0, 90.0), small=False)      # pushed over in a hurry
def spill(P): P.prop('papers', -12, 13, 0, 30); P.prop('folders', 5, 18, 0, -50); P.prop('papers', 14, 9, 0, 110); P.prop('papers', -4, 27, 0, 15)
def heap(P): n, k = {'N1': ('clothes3', .62), 'B1': ('clothes2', .58), 'O1': ('clothes_cap', .72)}.get(P.R.F.id, ('clothes1', .6)); P.prop(n, 0, 22, .1, P.R.r.uniform(-60, 60), scale=k, small=True)      # what did not go into the suitcase
def packing(P): trunk(P); P.prop('bookpile', 26, 9, 0, 25); P.prop('radio', -30, 11, 0, 14)
def tipped(P):
    """the thick table on its long side, its top to the window, a sack against the foot"""
    P.prop('worktable', 0, 18.5, 0, 180, True, tilt=(90.0, 0.0), small=False); sack(P, -30, 47, 0, 20); P.prop('ammobox', 22, 27, 0, 12)
def dressing(P): cot(P); P.prop('bucket', 29, 39.5, 0, 20); P.prop('crate_s', 31, 12, 0, 90, True); P.prop('bottle1', 27, 11, 22); P.prop('bottle2', 35, 14, 22)


def lookout(P): P.prop('sidetable', -12, 18, 0, 0, True); P.prop('papers', -13, 17, 30, 95); P.prop('fieldphone', -4, 24, 30, 170, small=True); P.prop('mug', -20, 11, 30, 40); P.prop('chair', 13, 22, 0, 165, True)
def lookout_s(P): P.prop('chair', 0, 13, 0, 172, True); P.prop('ammobox', 0, 32, 0, 90, True, small=True); P.prop('fieldphone', -3, 32, Q_TOP('ammobox') + .2, 150, small=True); P.prop('mug', 8, 32, Q_TOP('ammobox') + .2, 40)
def Q_TOP(name): lo, hi, _ = facts()[name]; return hi[2] - lo[2]
def yarn(P): P.prop('basket', 0, 11, 0, 0, scale=.5); [P.R.F.cloth.grid([[(*P.xy(x + 3.4 * math.cos(a) * math.sin(b), d + 3.4 * math.sin(a) * math.sin(b)), P.R.z + z + 3.4 * math.cos(b)) for b in [math.pi * k / 5 for k in range(6)]] for a in [2 * math.pi * k / 8 for k in range(9)]], m, False) for x, d, z, m in ((-4, 9, 19, 'red'), (4, 12, 19.5, 'linen'), (0, 6, 20, 'red'), (17, 14, 3.3, 'red')) if P.R.F.cloth]
def ringer(P):
    """the bell ringer's corner: rope to the bell tied to a cleat, his coat, stool and lantern"""
    h = P.R.F.high; P.round(-14, 6, .7, 58, h, 'sack', 6); P.prop('bellrope', -14, 6, 46, small=True); P.box(-17, -11, 0, 2.2, 58, 60, 'iron', 'b'); P.prop('lantern', -16, 14, 0, 20, small=True); P.prop('chair', 14, 12, 0, 12, True)
    P.box(1.4, 2.6, 0, 5.4, 69, 70, 'iron', 'b'); wear(P, 'overall', 2, 70, '64 60 62', 5)


def stone(P, x0, x1, d0, d1, z0, z1, mat='sill', b=1.2):
    """a cut block with its edges knocked off"""
    c = P.R.r.uniform(-1.2, 1.2); q = lambda e: [P.xy(x, d) for x, d in ((x0 + c + e + b, d0 + e), (x1 + c - e - b, d0 + e), (x1 + c - e, d0 + e + b), (x1 + c - e, d1 - e - b), (x1 + c - e - b, d1 - e), (x0 + c + e + b, d1 - e), (x0 + c + e, d1 - e - b), (x0 + c + e, d0 + e + b))]
    z = P.R.z; P.R.K.add('detail', T.loft([[(*v, z + h) for v in q(e)] for h, e in ((z0, b), (z0 + b, 0), (z1 - b, 0), (z1, b))], [mat] * 8, (mat, mat)))


def blocks(P):
    """cut stone on two bearers, the top one with the mason's hammer still on it"""
    for x in (-26, 26): P.box(x - 3, x + 3, 2, 34, 0, 5, 'timber', 'u')
    stone(P, -41, 0, 1, 35, 5, 23); stone(P, 1, 42, 1, 35, 5, 23); stone(P, -28, 24, 3, 34, 23.2, 41); P.prop('hammer', -6, 17, 41, 60, tilt=(90.0, 0.0), small=True)


def headstones(P):
    for k, x in enumerate((-20, 0, 21)): stone(P, x - 11, x + 11, 3 + k % 2, 9 + k % 2, 0, (34, 42, 30)[k])
    P.prop('bucket', 0, 17, 0, 20)


def bricks(P):
    if I.own(P, 'bricks'): return
    P.box(-27, 27, 1, 39, 3.6, 42, 'brick_r', 'u', 'detail'); [P.box(x - 2, x + 2, 1, 39, 0, 3.6, 'timber', 'u') for x in (-19, 19)]


def web(P):
    """warp, the red cloth as far as it got, its roll and the end that hangs from it"""
    cl = P.R.F.cloth; z = P.R.z
    if not cl: P.box(-29, 29, 6, 47, 34.6, 35.1, 'white', ''); P.box(-29, 29, 30, 47, 35.1, 35.7, 'sh_red', ''); return
    cl.grid([[(*P.xy(x, d), z + 35.2) for d in (5, 18, 31)] for x in (-29, 0, 29)], 'linen', box=(0, 0, 1, .4)); cl.grid([[(*P.xy(x, d), z + h + .25 * math.sin(x * .4 + d)) for d, h in ((30, 35.4), (38, 35.3), (47, 35.6), (50.5, 34.2), (51.5, 30), (51.8, 20), (51.2, 15))] for x in range(-28, 29, 8)], 'red')


def loom(P):
    """the weaver's loom: four posts, beams, the warp, the cloth on its roll, a bench before it"""
    for x in (-36, 33):
        for d in (3, 47): P.box(x, x + 3, d, d + 3, 0, 68, 'timber', 'u')
        for z in (14, 34, 62): P.box(x + .4, x + 2.6, 6, 47, z, z + 4, 'timber', 'bf')
    for d, z in ((3, 64), (47, 64), (47, 32), (3, 32)): P.box(-33, 33, d + .3, d + 2.7, z, z + 3.6, 'timber', 'lr')
    web(P); P.box(-31, 31, 23, 25, 30, 44, 'planks', ''); P.box(-31, 31, 28, 29.4, 28, 60, 'planks_d', '')
    c, e = P.xy(-32, 48.5), P.xy(32, 48.5); z = P.R.z + 22; n = P.sd.n; g = [(math.cos(a), math.sin(a)) for a in [math.pi * k / 5 for k in range(10)]]; P.R.K.add('trim', T.loft([[(q[0] + n[0] * a * 4.6, q[1] + n[1] * a * 4.6, z + b * 4.6) for a, b in g] for q in (c, e)], ['planks'] * 10, ('timber', 'timber')))
    P.box(-28, 28, 56, 66, 17, 19, 'planks', ''); [P.box(x - 1.5, x + 1.5, 57, 65, 0, 17, 'timber', 't') for x in (-24, 24)]


def scales(P):
    """the weigher's desk of the beet weigh house: a beam scale in its frame, slips on a nail"""
    counter(P, ('papers', None, 'papers', 'telephone'), e=30); P.box(-5, 5, 6, 16, 40, 42.4, 'iron', 'u'); P.box(-1.2, 1.2, 10, 12, 42.4, 66, 'iron', 'u'); P.box(-20, 20, 10.4, 11.6, 62, 64, 'gutter', ''); P.box(11, 15, 9, 13, 56, 62, 'iron', ''); P.box(-18, -10, 7, 15, 45, 46, 'gutter', ''); P.box(-14.3, -13.7, 10.7, 11.3, 46, 62, 'iron', 'tu')


def millstones(P):
    """two worn stones on each other, a third leans on them"""
    for z in (0, 10): P.round(0, 22, 21, z, z + 8.6, 'rock', 16, layer='detail'); P.round(0, 22, 4, z + 8.6, z + 8.9, 'soot', 8)
    P.box(-21, 21, 21, 23, 9, 9.8, 'timber')


def table_wall(P): P.prop('bartable', -12, 17, 0, 0, True); P.prop('chair', 25, 16, 0, -90, True); things(P, ('mug', 'bottle1', 'plate'), -29, 5, 17, 29.5)
def table_corner(P): P.prop('bartable', 0, 17, 0, 0, True); things(P, ('mug', 'bottle1', 'plate'), -17, 17, 17, 29.5)
def table_side(P): P.prop('bartable', 0, 17, 0, 0, True); P.prop('chair', -36, 16, 0, 90, True); P.prop('chair', 36, 17, 0, -90, True); things(P, ('mug', 'bottle2', 'mug'), -17, 17, 17, 29.5)


def bench(P):
    P.box(-32, 32, 1, 14, 16, 18, 'planks_d', '', 'detail')
    for x in (-26, 26): P.box(x - 1.5, x + 1.5, 2, 13, 0, 16, 'planks_d', 't')


def med_cabinet(P):
    if I.own(P, 'medcab'): return
    shelf(P, 50, 'jars', 82, 5, 14); P.box(-25, 25, 14, 14.8, 0, 32, 'white', 'b'); P.box(-1, 1, 14.8, 15.4, 14, 20, 'gutter', 'b')
def switchboard(P):
    if I.own(P, 'switchboard'): return
    P.box(-26, 26, 0, 12, 10, 82, 'steel', 'b', 'detail'); P.box(-23, 23, 2, 10, 0, 10, 'iron'); [P.box(x - 5, x + 5, 12, 12.8, z, z + 8, 'white' if (x + z) % 3 else 'red', 'b') for x in (-17, 0, 17) for z in (24, 40, 56, 68)]


TWO = [(-24, 24, 20, 50, 30), (-12, 6, 2, 20, 36), (-5, 13, 50, 68, 36)]; FOUR = [(-40, 40, 22, 60, 38), (-30, -11, 2, 22, 36), (11, 30, 2, 22, 36), (-28, -9, 60, 81, 36), (13, 32, 60, 81, 36)]
SETS = {'bed': (80, 94, 46, bed), 'cot': (40, 84, 30, cot), 'bunk': (54, 84, 64, bunk, dict(parts=[(-20, 20, 0, 84, 64)])), 'cot_s': (86, 40, 30, lambda P: along(P, 'cot')), 'bunk_s': (86, 40, 64, lambda P: along(P, 'bunk')), 'wardrobe': (50, 24, 88, wardrobe), 'tilestove': (40, 44, 86, tilestove, dict(parts=[(-18, 18, 0, 28, 86)])), 'cooker': (52, 36, 52, cooker), 'sink': (44, 24, 52, sink),
    'inn_bar': (100, 26, 56, lambda P: counter(P, ('mug', 'bottle1', 'mug', 'plate', 'bottle2', 'mug'), 'planks_d', 'planks')), 'bread_counter': (100, 26, 50, lambda P: counter(P, ('loaf', 'roll', 'roll', 'loaf', 'loaf'), 'white', 'tiles_w')),
    'shop_counter': (100, 26, 52, lambda P: counter(P, ('bookpile', 'papers', None, 'bottle1', 'telephone'), 'sh_green')), 'customs_counter': (100, 26, 54, lambda P: counter(P, ('papers', 'folders', 'telephone', 'papers'), 'sh_blue')),
    'jars': (60, 15, 80, lambda P: shelf(P, 60, 'jars', 80, 5)), 'jars_s': (38, 14, 80, lambda P: shelf(P, 38, 'jars', 80, 5, 14)), 'tins': (60, 15, 80, shelf), 'tins_s': (38, 14, 81, lambda P: shelf(P, 38, 'tins', 72, 4, 14)),
    'breadshelf': (60, 16, 81, lambda P: shelf(P, 60, 'bread', 74, 4, 16)), 'breadwall': (36, 14, 81, lambda P: shelf(P, 36, 'bread', 74, 4, 14)), 'stove_small': (35, 26, 80, lambda P: tilestove(P, .92), dict(parts=[(-17, 17, 0, 26, 79)])),      # bread in a corner; a stove beside a door, its hearth plate lies flat before it
     'fileshelf': (60, 15, 84, lambda P: shelf(P, 60, 'files', 84, 5)), 'toolshelf': (60, 16, 81, lambda P: shelf(P, 60, 'tools', 72, 4, 16)),
    'table2': (48, 70, 36, table_for_two, dict(mid=1, parts=TWO)), 'table2w': (48, 70, 36, table_for_two, dict(parts=TWO)), 'bigtable': (82, 82, 40, big_table, dict(mid=1, parts=FOUR)),
    'messtable': (82, 82, 40, lambda P: big_table(P, ('mug', 'plate', 'mug', 'papers')), dict(mid=1, parts=FOUR)), 'dining': (98, 90, 44, dining, dict(mid=1)), 'desk': (90, 64, 48, writing_desk, dict(parts=[(-45, 45, 0, 37, 38), (-10, 14, 39, 64, 40)])),
    'workbench': (80, 38, 50, workbench), 'doughtable': (80, 38, 46, dough_table), 'flour': (96, 33, 36, flour), 'couch': (76, 36, 41, sofa), 'armchair': (47, 36, 34, easy), 'radio': (26, 26, 50, radio_table), 'tv': (34, 34, 50, tv_table),
    'dresser': (66, 32, 74, dresser), 'files': (64, 29, 78, files), 'filecab': (21, 29, 63, filecab), 'archive': (66, 34, 90, archive), 'stores': (67, 31, 90, stores), 'lockers': (49, 19, 71, lockers), 
    'buffet': (50, 25, 100, buffet), 'bookshelf': (53, 15, 87, bookshelf), 'tallclock': (27, 22, 88, tallclock), 'chest': (87, 45, 68, chest), 'boiler': (50, 33, 88, boiler), 'pew': (69, 20, 23, pews), 'chairs3': (70, 22, 37, chairs3),
    'crates': (92, 46, 52, crates), 'crates_s': (46, 25, 56, smallcrates), 'fruit': (68, 24, 34, fruit), 'barrels': (80, 41, 48, barrels), 'keg': (40, 40, 60, keg), 'drums': (68, 36, 47, drums), 'hay': (56, 45, 45, hay, dict(parts=[(-28, 28, 0, 34, 45)])),
    'haystack': (116, 50, 60, haystack, dict(parts=[(-55, 55, 0, 36, 60)])), 'tyres': (36, 36, 42, tyres), 'cement': (54, 56, 24, cement), 'barrow': (70, 32, 29, barrow), 'ladder': (28, 20, 78, ladder, dict(parts=[])),
    'broom': (36, 20, 68, broom, dict(parts=[])), 'shovels': (44, 17, 76, shovels, dict(parts=[])), 'milk': (27, 21, 46, milk), 'console': (68, 18, 52, console), 'manger': (82, 22, 40, manger), 'vat': (54, 54, 38, vat), 'vat_mid': (54, 54, 38, vat, dict(mid=1)),
    'stool': (24, 24, 37, stool), 'lampstand': (34, 34, 60, lampstand), 'onecrate': (27, 26, 34, onecrate), 'sacks': (44, 24, 17, sacks, dict(low=1)), 'trunk': (40, 22, 18, trunk, dict(low=1)), 'bench': (66, 15, 18, bench, dict(low=1)),
    'lowbooks': (62, 15, 35, lowshelf, dict(low=1)), 'lowjars': (62, 15, 35, lambda P: lowshelf(P, 'jars'), dict(low=1)), 'lowtins': (62, 15, 35, lambda P: lowshelf(P, 'tins'), dict(low=1)), 'lowtools': (62, 15, 35, lowbench, dict(low=1)), 'millstones': (44, 44, 20, millstones), 'table_side': (92, 34, 37, table_side), 'table_wall': (74, 34, 37, table_wall), 'table_corner': (50, 34, 40, table_corner),
    'bread_counter_s': (64, 26, 50, lambda P: counter(P, ('loaf', 'roll', 'loaf'), 'white', 'tiles_w', 30)), 'inn_bar_s': (64, 26, 56, lambda P: counter(P, ('mug', 'bottle1', 'bottle2', 'mug'), 'planks_d', 'planks', 30)),
    'crates_mid': (92, 46, 52, crates, dict(mid=1)), 'flour_mid': (96, 33, 36, flour, dict(mid=1)), 'drums_mid': (68, 36, 47, drums, dict(mid=1)), 'workbench_mid': (80, 38, 50, workbench, dict(mid=1)),
    'hideframe': (66, 12, 92, lambda P: hideframe(P), dict(mid=1)),
    'fallen': (40, 40, 20, fallen, dict(mid=1)), 'spill': (44, 38, 2, spill, dict(mid=1, low=1, parts=[])), 'heap': (46, 44, 3, heap, dict(mid=1, low=1, parts=[])), 'packing': (76, 24, 18, packing, dict(low=1)), 'tipped': (82, 54, 37, tipped, dict(parts=[(-40, 40, 0, 37, 37)])), 'sackwall': (96, 33, 36, flour), 'dressing': (84, 84, 30, dressing, dict(parts=[(-19, 19, 0, 84, 30), (19, 44, 0, 25, 24)])),
    'blocks': (88, 37, 42, blocks), 'blocks_mid': (88, 37, 42, blocks, dict(mid=1)), 'headstones': (66, 26, 42, headstones), 'bricks': (56, 44, 42, bricks), 'bricks_mid': (56, 44, 42, bricks, dict(mid=1)), 'palletblocks': (64, 60, 52, lambda P: P.prop('palletblocks', 0, 30, 0, 0, True), dict(mid=1)),
    'lookout': (50, 40, 40, lookout), 'lookout_s': (28, 44, 40, lookout_s), 'yarn': (40, 24, 22, yarn, dict(low=1)), 'ringer': (46, 24, 72, ringer), 'loom': (76, 68, 68, loom, dict(parts=[(-36, 36, 2, 52, 68), (-28, 28, 56, 66, 19)])), 'scales': (64, 26, 66, scales),
    'quern': (62, 64, 80, quern, dict(parts=[(-29, 29, 0, 60, 80)])), 'exam': (76, 30, 36, exam_couch), 'medicine': (52, 16, 82, med_cabinet), 'switchboard': (54, 14, 82, switchboard)}


# ---------------------------------------------------------------- flat things on walls
# what hangs behind the door of each house: hook board, (cloth, place on the board, colour, turned by), pairs of shoes, where: door = beside the street door, else the free wall that is best
WEAR = {'N1': ('coathooks', (('dress', -9, '168 74 62', 6), ('trousers', 9, '128 116 100', -5)), 0, 'door'), 'E1': ('coathooks', (('undershirt', 5, '255 252 244', 5),), 0, 'wall'), 'S1': ('coathooks', (('overall', -3, '255 255 252', -4),), 0, 'door'),
        'B1': ('coathooks', (('shirt', -7, '196 184 150', 5),), 0, 'wall'), 'O1': ('coathooks', (('dress', -11, '96 112 142', -7), ('dress', 9, '206 196 172', 5)), 1, 'door'), 'O1e': ('coathooks', (('trousers', -10, '104 110 96', 6),), 1, 'wall'),
        'A_house': ('coathooks', (('overall', 1, '92 116 160', 5),), 1, 'door'), 'B_mill': ('coathooks_l', (('undershirt', -24, '240 232 212', -5), ('trousers', -1, '150 140 122', 4), ('dress', 21, '120 134 104', -4)), 1, 'wall'), 'E_hall': ('coathooks', (('overall', 2, '124 128 92', -5),), 0, 'door')}
SIZE = {'overall': .88, 'undershirt': .84}      # their hangers make them longer than a man


def wear(P, name, x, z, tint=None, turn=0):
    """one stock garment, its hanger or pegs on a hook z over the floor; the Italian ones without their wind"""
    k = SIZE.get(name, 1.0); lo, hi, _ = facts()[name]; P.prop(name, x, 4.6, z + lo[2] * k, turn, scale=k, small=True, tint=tint, skin=None if name in SIZE else 'no_motion')


def coats(P, z=68.0):
    """hook board, what this house wears, shoes under it, the last snow of the street"""
    board, L, shoes, _ = WEAR.get(P.R.F.id, ('coathooks', (('trousers', -8, '120 110 100', 5),), 1, 'wall')); P.prop(board, 0, 3.2, z - 2, small=True); r = P.R.r; [wear(P, n, x, z - 1.2, t, a) for n, x, t, a in L]
    if shoes: P.prop('shoe', -12, 8, 0, 80, small=True); P.prop('shoe', -4, 9, 0, 96, small=True)
    for k in range(4): P.round(r.uniform(-20, 30), r.uniform(12, 46), r.uniform(2, 5), 0, .7, 'white', 7, r1=r.uniform(1, 2))


def entry(R, thing):
    """the first thing one sees behind the street door: wet coats, and one thing of this house over them"""
    q = WEAR.get(R.F.id, ('coathooks', (), 0, 'wall')); w = 76 if q[0] == 'coathooks_l' else 46; door = lambda n: R.beside(w, 13, 92, b, note=n)
    def b(P): coats(P); thing(P); R.F.used.append(S.grow(P.area(-w / 2, w / 2, 1, 12), -.5))
    wall = lambda n: R.hang(w, 90, 46, b, n); return (door('coats') or wall('coats')) if q[3] == 'door' else (wall('coats') or door('coats'))


def pegs(P, z=78.0, w=36.0): P.box(-w / 2, w / 2, 0, 1.4, z, z + 5, 'planks_d', 'b'); [P.box(x - .5, x + .5, 1.4, 4, z + 1.8, z + 2.8, 'timber', 'b') for x in [w * ((k + .5) / 6 - .5) for k in range(6)]]
def keyboard(P):
    P.box(-15, 15, 0, 1.2, 74, 90, 'planks_d', 'b')
    for j in range(2):
        for i in range(5):
            x, z = -12 + 6 * i, 86 - 7 * j; P.box(x - .3, x + .3, 1.2, 2.2, z, z + .6, 'iron', 'b')
            if (i + 2 * j) % 4: P.box(x - .4, x + .4, 1.4, 1.8, z - 3.4, z + .2, 'gutter', 'b'); P.box(x - .9, x + .9, 1.5, 2.0, z - 4.6, z - 3, 'red', 'b')
def skeins(P):
    pegs(P); cl = P.R.F.cloth
    for k in (0, 1, 2, 4) if cl else (): x = 36 * ((k + .5) / 6 - .5); cl.grid([[(*P.xy(x + math.cos(a) * w, 2.6 + math.sin(a) * w), P.R.z + 80 - dz) for dz, w in ((0, .6), (3, 1.9), (7, 2.1), (10, 1.5), (11.5, .4))] for a in [2 * math.pi * i / 7 for i in range(8)]], ('red', 'red', 'linen', 'wool', 'red')[k], False)
def parcels(P): P.box(-20, 20, 0, 12, 76, 77.4, 'planks_d', 'b'); [P.box(x - .8, x + .8, 0, 10, 71, 76, 'iron', 'bt') for x in (-14, 14)]; P.prop('filebox', -7, 6, 77.4, 6, small=True, scale=.7); P.box(6, 17, 1, 10, 77.4, 84, 'planks', 'u')
def antlers(P):
    P.R.K.add('trim', P.sd.plate([(P.s + x, z) for x, z in ((0, 72), (5, 77), (5.5, 84), (0, 88), (-5.5, 84), (-5, 77))], 0, 1.4, 'planks_d'))
    for g in (-1, 1): [P.R.K.add('trim', P.sd.bar(P.s + g * x0, z0, P.s + g * x1, z1, w, d1, 'sill', d0, '')) for x0, z0, x1, z1, w, d0, d1 in ((1, 82, 6, 87, 1.3, 1.4, 2.8), (6, 86.6, 9, 95, 1.1, 2, 3.2), (6, 86.8, 13, 90, 1.0, 2.2, 3.3), (8, 92, 13, 97, .8, 2.4, 3.3))]
def nothing(P): pass


def sash(R):
    """the inner sash lifted out by the first man who shot from here, leaned on the wall beside the opening, the draught roll under it"""
    def b(P):
        for x in (-21, 18.5): P.box(x, x + 2.5, 1.2, 3.2, 5, 56, 'frame', '')
        for z in (5, 29.6, 53.5): P.box(-18.5, 18.5, 1.2, 3.2, z, z + 2.5, 'frame', 'lr')
        P.box(-1, 1, 1.4, 3, 7.5, 53.5, 'frame', 'ut'); P.box(-18.5, 18.5, 2.1, 2.3, 7.5, 53.5, 'pane', 'utlr'); cl = P.R.F.cloth
        if cl: cl.grid([[(*P.xy(x, 4.4 + math.cos(a) * 2.5), P.R.z + 2.5 + math.sin(a) * 2.5) for a in [2 * math.pi * k / 7 for k in range(8)]] for x in (-22, -21, -8, 7, 20, 22)], 'linen', False)
    return R.beside(46, 6, 58, b, 'open', 9.0, note='sash')


def cell_door(R):
    def b(P):
        P.box(-22, 22, 0, 2.2, 0, 92, 'concrete', 'b'); P.box(-18, 18, 2.2, 4.4, 1, 88, 'steel', 'b'); P.box(-7, 7, 4.4, 5.2, 58, 66, 'soot', 'b'); P.box(-8, 8, 4.4, 5.8, 38, 42, 'iron', 'b'); P.box(11, 15, 4.4, 7, 42, 50, 'iron', 'b')
        for z in (12, 70): P.box(-19, -15, 4.4, 5.6, z, z + 7, 'iron', 'b')
    return R.hang(46, 92, 46, b, 'cell door')


def hide(R):
    def b(P):
        for x in (-29, 26): P.box(x, x + 3, 0, 3, 28, 98, 'timber', 'b')
        for z in (30, 93): P.box(-29, 29, 0, 3.4, z, z + 3, 'timber', 'b')
        P.R.K.add('trim', P.sd.plate([(P.s + x, z) for x, z in ((-20, 40), (-8, 35), (8, 35), (21, 41), (24, 62), (22, 84), (8, 91), (-9, 91), (-21, 84), (-24, 60))], 1.2, 1.9, P.R.r.choice(('sack', 'sh_brown', 'w_tan'))))
    return R.hang(60, 72, 64, b, 'hide')


def wheel(R): return R.hang(26, 26, 74, lambda P: (P.box(-1, 1, 0, 11, 73, 75, 'iron', 'b'), P.prop('tyre', 0, 6.5, 74 - span('tyre')[2] / 2, small=True)), 'wheel')


def hideframe(P):
    """a hide stretched in a frame that stands free"""
    for x in (-30, 30): P.box(x - 1.6, x + 1.6, 4, 7.2, 0, 92, 'timber'); P.box(x - 1.6, x + 1.6, -4, 15, 0, 3, 'timber')
    for z in (14, 87): P.box(-30, 30, 4.4, 6.8, z, z + 3, 'timber')
    P.R.K.add('trim', P.sd.plate([(P.s + x, z) for x, z in ((-22, 26), (-8, 20), (9, 21), (23, 28), (26, 52), (23, 76), (8, 84), (-10, 83), (-23, 77), (-26, 50))], 5, 6.2, P.R.r.choice(('sack', 'sh_brown', 'w_tan')), ''))


def wallshelf(R, names, z=70):
    """a board on two brackets with things on it"""
    def b(P):
        P.box(-22, 22, 0, 8, z - 7, z - 5.6, 'planks_d', 'b'); [P.box(x - .8, x + .8, 0, 7, z - 11, z - 7, 'iron', 'bt') for x in (-16, 16)]; things(P, names, -21, 21, 4.4, z - 5.6)
    return R.hang(44, 22, z, b, 'wall shelf')


def harness(R):
    def b(P):
        P.box(-24, 24, 0, 2, 66, 70, 'timber', 'b')
        for x in (-18, 0, 18): P.box(x - 1, x + 1, 2, 7, 66, 68, 'iron', 'b')
        for x in (-18, 18): P.box(x - 7, x + 7, 4.2, 5.2, 38.5, 40.5, 'sh_brown'); [P.R.K.add('trim', P.sd.bar(P.s + x, 66, P.s + x + g * 7, 40, 1.6, 5.2, 'sh_brown', 4.2, '')) for g in (-1, 1)]
    return R.hang(52, 34, 54, b, 'harness')


# ---------------------------------------------------------------- what each room is
def many(R, *names): [R.put(n) for n in names]
def hangs(R, *names):
    """papers by their name in notices.py, props by theirs; ('name', height of its middle[, scale]) for what shall hang elsewhere"""
    import notices, prints
    for n in names: n = n if isinstance(n, tuple) else (n,); (R.paper if n[0] in notices.CELL else R.framed if n[0] in prints.CELL else R.pic)(*n)


CLOCK = ('clock', 100, .6)
HOME, STORE, WORK = ('trunk', 'lampstand', 'lowbooks'), ('onecrate', 'lowtins', 'sacks', 'broom', 'trunk'), ('lowtools', 'onecrate', 'bench', 'stool', 'broom')      # small things for the places that are left


def inn(R): R.line('planks_d', 50, 'w_cream'); many(R, ('inn_bar', 'inn_bar_s'), 'tilestove'); entry(R, keyboard); many(R, 'fallen', ('table2', 'table_side', 'table_wall', 'table_corner'), 'stool', ('table_side', 'table_wall', 'table_corner'), 'stool', 'keg', 'buffet', 'spill', 'tallclock', 'pew', 'milk', 'stool', 'bench', 'stool'); R.curtains('206 186 150', ('pair', 'one pair', 'half pair')); [wallshelf(R, n) for n in (('bottle1', 'bottle2', 'bottle1', 'mug', 'mug'), ('mug', 'mug', 'bottle1', 'mug'))]; hangs(R, 'menu', 'skat', 'motto', CLOCK, 'lake')
def inn_back(R): R.line('planks_d', 50, 'w_cream'); many(R, 'keg', 'milk', 'broom'); hangs(R, 'calendar', 'coathooks', 'evacuate')      # the stair of the inn
def inn_up(R):
    R.line('wp_crown', 0, 'wp_crown'); R.cover('tipped', 'dresser', 'crates_s', most=1); R.lookout(); sash(R); many(R, ('bed', 'cot_s'), 'packing', 'fallen', 'wardrobe', 'heap', 'cot', 'armchair', ('table2', 'table2w'), 'radio', 'chairs3', 'wardrobe', *HOME); R.curtains('176 92 78', ('half pair', 'pair', 'one pair')); R.rug(.8); hangs(R, 'painting_a', 'family', 'evacuate'); R.radiators()
def bakery(R): R.line('tiles_w', 72, 'w_white', 'sill'); R.lay('quarry'); many(R, 'doughtable', ('bread_counter', 'bread_counter_s'), ('breadshelf', 'breadwall'), 'breadshelf', 'flour', 'sink', 'sacks', 'milk', 'broom', 'tins_s', 'lowtins'); entry(R, nothing); [wallshelf(R, n) for n in (('loaf', 'roll', 'loaf'), ('roll', 'loaf', 'loaf'), ('mug', 'pot', 'mug'), ('roll', 'mug', 'roll'))]; hangs(R, 'bread', 'calendar', CLOCK)
def bakery_back(R): R.line('tiles_w', 72, 'w_white', 'sill'); R.lay('quarry'); many(R, 'doughtable', 'flour', 'breadshelf', 'tins_s', 'sink', 'sacks', 'milk', 'broom', 'sacks'); hangs(R, 'smoking')
def bakery_up(R):
    R.line('wp_ring', 0, 'wp_ring'); R.cover('tipped', 'sackwall', 'crates_s', 'onecrate', most=1); R.lookout(); many(R, ('bed', 'cot_s', 'cot'), 'couch', 'wardrobe', 'tv', 'tilestove', ('bigtable', 'table2'), 'radio', 'bookshelf', 'dresser', *HOME); R.curtains(None, ('flower', 'half flower')); R.rug(.8); hangs(R, 'painting_b', 'wedding', 'saint', 'calendar'); R.radiators()
def pharmacy(R): R.line('sh_green', 44, 'w_cream'); R.lay('lino_c'); entry(R, nothing); many(R, 'shop_counter', 'jars', 'medicine', 'jars', 'crates_s', 'sink', 'jars_s', 'spill', 'chairs3', 'filecab', 'lowjars', 'bench', 'jars_s', 'stool'); R.curtains('232 236 228', ('blind', 'none')); hangs(R, 'doctor', CLOCK, 'smoking')
def pharmacy_back(R): R.line('tiles_w', 60, 'w_white', 'sill'); R.lay('lino_c'); many(R, 'jars', 'sink', 'filecab', 'medicine', 'crates_s', 'jars_s', 'broom'); hangs(R, 'calendar')
def surgery(R):
    R.line('e_olive', 52, 'w_white', 'sill'); R.lay('lino_g'); many(R, 'dressing'); R.cover('tipped', 'files'); R.lookout(); sash(R); many(R, 'desk', 'medicine', 'spill', 'cot', 'files', 'chairs3', 'medicine', 'sink', 'filecab', 'lockers', 'lowjars', 'bench', 'stool', 'stool'); R.curtains('236 240 236', ('blind', 'half pair'))
    hangs(R, 'eyes', 'doctor', 'diploma', 'evacuate'); R.radiators()
def bailiff(R):
    R.line('planks_d', 46, 'wp_tulip'); entry(R, nothing); many(R, ('dining', 'bigtable', 'table2'), 'packing', 'tilestove', 'desk', 'tallclock', 'spill', 'console', 'fileshelf', 'chest', 'armchair', 'bookshelf', 'armchair', 'files', *HOME); R.curtains('170 70 60'); R.rug()
    hangs(R, 'painting_a', 'painting_b', 'oldmap', 'plan')
def bailiff_back(R): R.line('planks_d', 46, 'wp_tulip'); many(R, 'fileshelf', 'trunk', 'filecab', 'broom', 'stool'); hangs(R, 'evacuate', 'coathooks')
def bailiff_up(R):
    R.line('wp_torn', 0, 'wp_torn'); many(R, 'bed'); R.cover('tipped', 'crates_s'); R.lookout(); many(R, 'spill', 'fallen', 'wardrobe', 'heap', 'bookshelf', 'dresser', 'desk', 'tilestove', 'couch', ('dining', 'table2'), 'fileshelf', 'chest', 'armchair', *HOME); R.curtains('156 66 58', ('single long', 'none', 'blind', 'none')); R.rug(); hangs(R, 'painting_b', 'class'); R.radiators(3)
def customs(R):
    R.line('e_blue', 54, 'w_white', 'sill'); R.lay('lino_g'); entry(R, nothing); many(R, 'customs_counter', 'files', 'packing', 'customs_counter', 'spill', 'desk', 'trunk', 'pew', 'chairs3', 'crates', 'pew', 'filecab', 'lockers', 'lowbooks', 'bench', 'onecrate', 'stool'); R.curtains('150 160 150', ('blind',))
    hangs(R, 'customs', ('clock', 98), 'border', 'plan', 'trains', 'evacuate'); R.radiators()
def barracks(R):
    R.line('e_olive', 54, 'inside', 'sill'); R.lay('lino_g'); many(R, ('bunk_s', 'bunk'), ('bunk_s', 'bunk')); R.cover('sackwall', 'tipped', most=1); R.lookout(); many(R, ('bunk_s', 'bunk'), 'lockers', ('bunk_s', 'cot_s'), 'fallen', 'spill', 'messtable', 'packing', 'lockers', 'bunk', 'lockers', 'bunk', 'radio', 'chairs3', 'broom', 'lockers', 'trunk', 'trunk', 'bench', 'trunk')
    hangs(R, 'roster', 'border', 'coathooks', 'evacuate'); R.curtains('128 132 104', ('one pair',)); R.radiators()
def garage(R):
    R.line('e_olive', 56, 'w_warm', None, 'sill'); many(R, 'workbench', 'toolshelf', 'drums', 'tyres', 'stores', 'tyres', 'toolshelf', 'crates', 'lockers', 'drums', 'ladder', 'boiler', *WORK); [wheel(R) for _ in range(3)]; hangs(R, 'tools', 'smoking', 'customs', 'tools', 'timeclock', 'fusebox')
def guard(R):
    R.line('e_olive', 54, 'inside', 'sill'); R.lay('lino_g'); [cell_door(R) for _ in range(2)]; many(R, 'desk', ('cot', 'cot_s'), 'spill', 'fallen', 'lockers', 'files', 'pew', 'radio', 'filecab', 'stool', 'bench', 'broom'); hangs(R, 'border', 'roster', 'plan', ('clock', 98, .7)); R.radiators()
def manor(R):
    R.line('sh_brown', 48, 'wp_crown'); many(R, ('tilestove', 'stove_small'), ('dining', 'bigtable', 'table2', 'table_side', 'table_wall')); entry(R, antlers); many(R, 'cooker', 'sink', 'tallclock', 'armchair', 'console', 'tins', 'milk', 'trunk', 'lampstand', 'lowbooks'); R.curtains('190 170 130', ('half pair', 'pair')); R.rug(); [wallshelf(R, n) for n in (('pot', 'mug', 'mug', 'kettle'), ('bottle1', 'mug', 'plate', 'pot'))]; hangs(R, CLOCK, 'wedding', 'farm', 'painting_b', 'calendar')
def manor_up(R):
    R.line('wp_tulip', 0, 'wp_tulip'); R.cover('tipped', 'dresser', 'crates_s', most=1); R.lookout(); many(R, ('bed', 'cot_s'), 'packing', 'fallen', 'wardrobe', 'dresser', 'tilestove', 'cot', 'armchair', 'wardrobe', 'bookshelf', 'chest', 'radio', *HOME); R.curtains('126 146 128', ('long', 'half long')); R.rug(); hangs(R, 'painting_b', 'winter', 'painting3')
def barn(R): R.line('brick_r', 39, 'brick_w', None, None); many(R, 'haystack', 'haystack', 'barrow', 'haystack', 'ladder', 'workbench', 'crates', 'hay', 'shovels', 'fruit', 'barrels', 'hay', 'haystack', 'sacks', 'lowtools'); R.timbers(); hangs(R, 'farm', 'tools'); harness(R); harness(R)
def stable(R): R.line('w_white', 60, 'brick_w', None, None); many(R, 'manger', 'hay', 'manger', 'manger', 'hay', 'barrow', 'milk', 'manger', 'shovels', 'crates_s', 'sacks', 'trunk', 'bench'); R.timbers(rail=57.0); harness(R); harness(R); hangs(R, 'farm')
def mill(R):
    R.line('e_blue', 46, 'w_white'); entry(R, nothing); many(R, 'quern', 'cooker', ('bigtable', 'table2'), 'fallen', 'millstones', 'flour', 'buffet', 'sink', 'tilestove', 'tins', 'sacks', 'pew', 'broom', 'milk', 'sacks', 'lowtins'); R.curtains('206 200 182', ('one pair', 'pair')); wallshelf(R, ('mug', 'bottle1', 'mug', 'pot')); hangs(R, 'mill', 'border', 'calendar', 'watermill')
def mill_up(R):
    R.line('planks', 40, 'w_white', None); many(R, 'quern'); R.cover('sackwall', 'tipped'); many(R, 'flour', 'flour', 'flour', 'cot', 'barrels', 'flour', 'crates', 'toolshelf', 'radio', 'ladder', 'workbench', 'sacks', 'lowtools', 'sacks', 'trunk', 'broom'); hangs(R, 'farm', 'tools')
def tannery(R): R.line('w_white', 60, None, None, None); many(R, 'vat', 'hideframe', 'vat_mid', 'hideframe', 'vat', 'workbench', 'barrels', 'vat', 'toolshelf', 'drums', 'shovels', 'crates_s', 'lowtools', 'broom'); [hide(R) for _ in range(3)]; hangs(R, ('smoking', 76))
def roundhouse(R):
    R.line('e_olive', 56, 'brick_w', None, 'sill')
    many(R, 'workbench', 'drums', 'toolshelf', 'workbench_mid', 'lockers', 'stores', 'switchboard', 'tyres', 'drums_mid', 'workbench', 'crates', 'lockers', 'crates_mid', 'ladder', 'desk', 'toolshelf', 'boiler', *WORK)
    hangs(R, 'tools', 'trains', 'smoking', 'timeclock', 'roster', 'fusebox')
def goods(R): R.line('brick_r', 44, 'brick_w', None, None); many(R, 'crates', 'desk', 'crates_mid', 'crates', 'barrels', 'flour', 'archive', 'cement', 'crates_s', 'drums', 'fruit', 'barrow', 'onecrate', 'sacks', 'broom', 'lowtins'); hangs(R, 'trains', 'customs', ('clock', 98), 'smoking')
def gate_low(R): R.line('w_white', 60, None, None, None); many(R, 'crates_s', 'pew', 'keg', 'broom', 'bench', 'onecrate'); hangs(R, 'evacuate', 'plan')
def gate_up(R): R.line('planks_d', 46, 'inside'); many(R, ('sackwall', 'crates_s'), ('cot', 'cot_s'), 'crates_s', 'radio', 'trunk', 'bench', 'stool', 'broom'); hangs(R, 'roster', 'coathooks')
def gate_watch(R): R.line('planks_d', 38, 'w_white'); many(R, ('desk', 'console'), 'crates_s', 'radio', 'chairs3', 'trunk', 'bench', 'stool', 'onecrate', 'broom'); hangs(R, 'plan', 'border')
def vault(R): many(R, 'flour_mid', 'flour', 'barrels', 'crates', 'flour', 'barrow', 'flour_mid', 'shovels', 'sacks', 'workbench', 'crates_s', 'sacks', 'keg', 'onecrate', 'sacks', 'ladder')      # the salt cellar: sacks of salt give cover
def porch(R): many(R, 'ringer', 'pew', 'crates_s', 'broom', 'bench'); hangs(R, 'evacuate', 'saint')

def weaver(R): R.line('planks_d', 46, 'w_cream'); entry(R, skeins); R.put('loom', near=(-1926, -200)); many(R, 'fallen', 'trunk', 'tins', 'stool', 'crates_s', 'cooker', 'table_corner', *HOME); R.curtains('150 160 170', ('pair', 'one pair')); wallshelf(R, ('mug', 'kettle', 'pot')); hangs(R, 'calendar', 'winter', 'evacuate')      # the shuttle stopped in the middle of a red cloth
def weaver_back(R): R.line('planks_d', 46, 'w_cream'); many(R, 'fruit', 'crates_s', 'sacks', 'lowtins', 'broom'); hangs(R, 'farm')
def weaver_up(R):
    R.line('wp_ring', 0, 'wp_ring'); many(R, 'bed'); R.cover('tipped', 'sackwall', most=3); R.lookout(); sash(R); many(R, 'wardrobe', 'heap', 'yarn', 'packing', 'tilestove', 'fallen', 'dresser', 'crates_s', *HOME); R.curtains('196 84 70', ('tie', 'half tie')); R.rug(.8); hangs(R, 'painting_b', 'watermill', 'evacuate')
def agent(R): R.line('e_blue', 50, 'w_white', 'sill'); R.lay('lino_c'); entry(R, parcels); many(R, ('customs_counter', 'bread_counter_s'), 'fileshelf', 'spill', 'packing', 'desk', 'crates_s', 'filecab', 'chairs3', 'fallen', 'bench'); R.curtains('214 206 178', ('blind',)); hangs(R, 'customs', CLOCK, 'plan', 'trains', 'evacuate')      # other people's trunks were never fetched
def agent_back(R): R.line('e_blue', 50, 'w_white', 'sill'); many(R, 'fileshelf', 'trunk', 'crates_s', 'trunk', 'filecab', 'broom'); hangs(R, 'border')
def agent_up(R):
    R.line('wp_torn', 0, 'wp_torn'); many(R, 'bed'); R.cover('tipped', 'files', most=3); R.lookout(); sash(R); many(R, 'wardrobe', 'tilestove', 'desk', 'spill', 'fileshelf', 'bookshelf', 'fallen', *HOME); R.curtains('142 158 174', ('half pair', 'blind')); R.rug(.8); hangs(R, 'painting_a', 'lake', 'calendar')
def weighhouse(R):
    """the beet weigh house: a plate in the floor between its two wide doors, the weigher's desk beside it, the last sacks of the harvest"""
    R.line('w_white', 56, None, None, None); plate(R); many(R, 'scales', 'sackwall', 'tilestove', 'barrow', 'sacks', 'fallen', 'filecab', 'shovels', 'flour', 'lowtools', 'crates_s', 'broom', 'sacks', 'bench'); hangs(R, 'farm', CLOCK, 'calendar', 'evacuate')
def fuelstation(R):
    """fuel station of the border troops"""
    R.line('e_olive', 56, 'w_warm', None, 'sill'); many(R, 'drums', 'drums_mid', ('customs_counter', 'inn_bar_s'), 'toolshelf', 'tyres', 'drums', 'workbench', 'tins_s', 'spill', 'crates_s', 'tyres', 'lockers', *WORK); [wheel(R) for _ in range(2)]; hangs(R, 'smoking', 'border', 'tools', 'timeclock', 'fusebox')
def stoneworks(R):
    """stonemason: blocks on bearers, stones for graves, the hammer laid down on the last one"""
    R.line('brick_r', 42, 'brick_w', None, None)
    many(R, 'blocks_mid', 'blocks', 'blocks_mid', 'headstones', 'workbench', 'blocks', 'cement', 'toolshelf', 'headstones', 'barrow', 'blocks_mid', 'crates', 'shovels', 'desk', 'drums', *WORK); hangs(R, 'tools', 'calendar', 'smoking', 'evacuate')
def brickworks(R):
    """brickworks: stacks half carried off to build the barricades outside"""
    R.line('brick_r', 60, 'brick_w', None, None)
    many(R, 'bricks_mid', 'bricks', 'bricks_mid', 'bricks', 'barrow', 'bricks_mid', 'cement', 'workbench', 'palletblocks', 'bricks', 'toolshelf', 'shovels', 'bricks_mid', 'desk', 'drums', *WORK); hangs(R, 'tools', 'roster', 'smoking', 'evacuate')


def plate(R):
    """steel plate of the weighbridge, flush with the floor, a frame of angle iron round it; flat, so it may lie in the way"""
    c = S.centre(R.half); u = R.along; sd = R.square(c, u, 112, 72); P = __import__('town_rooms').Spot(R, sd, 56.0)
    if any(S.touch(P.area(-56, 56, 0, 72), h) for h in R.F.holes + R.F.steprun): return
    P.box(-54, 54, 2, 70, 0, .9, 'iron', 'u'); [P.box(-56, 56, a, a + 2, 0, 1.3, 'gutter', 'u') for a in (0, 70)]; [P.box(x, x + 2, 2, 70, 0, 1.3, 'gutter', 'u') for x in (-56, 54)]; P.box(-.3, .3, 2, 70, .9, 1.0, 'soot', 'u')


JOBS = {'N1': inn, 'N1_back': inn_back, 'N1_up': inn_up, 'E1': bakery, 'E1_back': bakery_back, 'E1_up': bakery_up, 'S1': pharmacy, 'S1_back': pharmacy_back, 'S1_up': surgery, 'B1': bailiff, 'B1_up': bailiff_up, 'E_hall': customs, 'E_hall_up': barracks,
    'E_garage': garage, 'E_guard': guard, 'A_house': manor, 'A_house_up': manor_up, 'A_barn': barn, 'A_stable': stable, 'B_mill': mill, 'B_mill_up': mill_up, 'B_tannery': tannery, 'D_roundhouse': roundhouse, 'D_goods': goods, 'gate_w': gate_low,
    'gate_e': gate_low, 'gate_w_up': gate_up, 'gate_e_up': gate_up, 'gate_room_w': gate_watch, 'gate_room_e': gate_watch, 'church_tower': porch, 'vault': vault,
    'O1': weaver, 'O1_back': weaver_back, 'O1_up': weaver_up, 'O1e': agent, 'O1e_back': agent_back, 'O1e_up': agent_up, 'fork_w': weighhouse, 'fork_e': fuelstation, 'works_s': stoneworks, 'works_n': brickworks, 'B1_back': bailiff_back}
