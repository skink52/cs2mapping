"""room_sets.py: the furniture of town_rooms.py: which stock props, how they stand together, and which room gets what.

  PROPS   short name -> (model without models/ and .vmdl, the way its front looks in degrees). Every one was drawn and looked at offline; bounds come from data/stock_prop_facts.jsonl
  SETS    name -> (width, depth, height, builder[, dict(parts=[(x0, x1, d0, d1, height)] men run into, mid=1 stands free in the room)])
  JOBS    room -> function that lines its walls and furnishes it, the most telling things first: what finds no place is left out
AI-generated (Claude) for skink52."""
import json, math, os
import shapes as S, town_parts as T

FACTS = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/') + '/../../../../data/stock_prop_facts.jsonl'
IT, INF, OP, GE, P_, HI = 'cs_italy/', 'de_inferno/', 'de_overpass/', 'generic/', 'props/', 'props/de_inferno/hr_i/'
PROPS = {'mattress': (IT + 'interior/bedroom/interior_bed_mattress_1', 0), 'pillow': (IT + 'interior/bedroom/interior_bed_pillow_1', 0), 'armchair': (IT + 'interior/living/couch_chair_base_1', 0),
    'cushion': (IT + 'interior/living/couch_chair_cushion_1', 0), 'chest': (IT + 'interior/office/cabinet_chest_1', 0), 'console': (IT + 'interior/office/end_table_wood_1', 0), 'bartable': (IT + 'italy_bar_table/italy_bar_table', 90),
    'bookpile': (IT + 'props/books/italy_books_4', 0), 'broom': (IT + 'props/broom/italy_broom_1', 0), 'frame1': (IT + 'props/frames/italy_picture_frame_1', 0), 'frame2': (IT + 'props/frames/italy_picture_frame_2', 0),
    'frame3': (IT + 'props/frames/italy_picture_frame_3', 90), 'radio': (IT + 'props/radio/vintage_radio_1', 0), 'chair': (IT + 'seating/chair/wood_chair_1', 0), 'fruitbox': (IT + 'props/box/italy_wood_fruit_box_1', 0),
    'curtain': (IT + 'curtains/interior_curtain_1', 0), 'pew': (INF + 'generic/church_bench_01', 90), 'sidetable': (INF + 'generic/side_table_square_01', 0), 'buffet': (INF + 'inferno_winebar_interior_01/inferno_winebar_shelve_01', 0),
    'painting1': (INF + 'inferno_paintings_01/inferno_painting_01', 0), 'painting3': (INF + 'inferno_paintings_01/inferno_painting_03', 0), 'kettle': (INF + 'inferno_kitchen_01/kettle_01_2', 0),
    'sink': (OP + 'overpass_sink/overpass_sink', 0), 'fusebox': (OP + 'overpass_fuse_box/overpass_fuse_box_01a', 0), 'barrow': (OP + 'junk/wheelbarrow01a/wheelbarrow01a', 90),
    'milkcrate': (OP + 'decorations/milk_crate/plastic_milk_crate_1', 0), 'cement': (OP + 'construction/cement_bags/cement_bag_stack_12', 0), 'couch': (GE + 'furniture/couch_01/couch_01', 0),
    'officechair': (GE + 'office_chair_02/office_chair_02', 0), 'papers': (GE + 'office_stationary_01/office_stationary_papers_01', 0), 'folders': (GE + 'office_stationary_01/office_stationary_papers_10', 0),
    'desk': (GE + 'retro_office_desk_01/retro_office_desk_01', 0), 'drum': (GE + 'metal_barrel_001/metal_barrel_001', 0), 'crate': (GE + 'crate_wooden_01/crate_wooden_01_a', 0), 'crate_s': (GE + 'crate_wooden_01/crate_wooden_01_c', 0),
    'ammobox': (GE + 'ammo_box_01/ammo_box_01_small', 0), 'toolbox': (GE + 'toolkit_01/toolbox_01_closed', 90), 'toolbox_open': (GE + 'toolkit_01/toolbox_01_open', 90), 'shovel': (GE + 'gardening_tools_kit_01/gardening_tools_shovel', 0),
    'ladder': (GE + 'ladder_01/ladder_01_closed', 90), 'bottle1': (GE + 'winebottle_kit_01/wine_bottle_02_a', 0), 'bottle2': (GE + 'winebottle_kit_01/wine_bottle_02_c', 0), 'plate': (GE + 'tableware_kit_01/tablewarekit01_tableplate_01', 0),
    'worktable': (P_ + 'coop_cementplant/furniture/coop_wooden_table', 0), 'woodradio': (P_ + 'cs_italy/radio_wooden', 0), 'bookshelf': (P_ + 'cs_office/bookshelf1', 0), 'filecab': (P_ + 'cs_office/file_cabinet1', 0),
    'filecabs': (P_ + 'de_nuke/file_cabinet1_group', 0), 'filebox': (P_ + 'cs_office/file_box', 0), 'cork': (P_ + 'cs_office/offcorkboarda', 90), 'mug': (P_ + 'cs_office/coffee_mug', 0),
    'metalshelf1': (P_ + 'cs_office/shelves_metal1', 0), 'metalshelf2': (P_ + 'cs_office/shelves_metal2', 0), 'haybale': (HI + 'hay_bale/hay_bale_a', 90),
    'goodchair': (HI + 'inferno_chair/inferno_chair', 0), 'tallclock': (HI + 'inferno_clock/inferno_clock', 0), 'painting_a': (HI + 'inferno_paintings/inferno_paintings_02', 0), 'painting_b': (HI + 'inferno_paintings/inferno_paintings_03', 0),
    'gramophone': (HI + 'inferno_vintage_radio/inferno_vintage_radio', 0), 'boiler': (HI + 'inferno_water_heater/inferno_water_heater', 0), 'rug': (HI + 'rug_set/rug_set_a', 0), 'goodtable': (HI + 'table_a/table_a', 0),
    'winebarrel': (P_ + 'de_inferno/wine_barrel_static', 0), 'rad_start': (GE + 'radiator_01/radiator_start_01_a', 0), 'rad_rib': (GE + 'radiator_01/radiator_tiling_01_a', 0), 'rad_end': (GE + 'radiator_01/radiator_end_01_a', 0), 'rad_foot1': (GE + 'radiator_01/radiator_start_01_a_feet', 0), 'rad_foot2': (GE + 'radiator_01/radiator_end_01_a_feet', 0), 'tv': (GE + 'tv_crt_01/tv_crt_01', 0), 'clock': (P_ + 'de_nuke/clock', 0), 'lockers': (P_ + 'de_train/lockers001a', 0),
    'coathooks': (P_ + 'de_train/hr_train_s2/train_stairs/train_stair_old_wood_coat_hooks_02', 90), 'timeclock': (P_ + 'de_train/hr_train_s2/train_electronics/train_electronics_punch_card_clock_01', 90),
    'flour': (P_ + 'de_dust/hr_dust/dust_flour_sack/dust_flour_sack', 90), 'flourstack': (P_ + 'de_dust/hr_dust/dust_flour_sack/dust_flour_sack_stack_02', 0), 'cooker': ('props_c17/furniturestove001a', 0), 'pot': ('props_c17/metalpot001a', 0),
    'dresser': ('props_interiors/dresser_short', 0), 'tablelamp': ('props_interiors/lamp_table02', 0), 'telephone': ('props_interiors/phone_motel_new', 90), 'clipboards': ('props_interiors/clipboardholder01', 0), 'smalltable': ('props_interiors/table_end', 0),
    'tyre': ('props_urban/tire001', 0), 'bucket': ('props_junk/metalbucket01a_static', 0), 'loaf': ('food/bread/bread02a', 0), 'roll': ('food/bread/bread04a', 0), 'desklamp': ('de_safehouse/lamp/table_lamp_metal_1', 0)}
_facts = {}


def facts():
    """{short name: (lo, hi, triangles)} of the props above"""
    if not _facts:
        want = {'models/%s.vmdl' % p: n for n, (p, _) in PROPS.items()}
        for l in open(FACTS, encoding='utf8'):
            d = json.loads(l); n = want.get(d['model'])
            if n: _facts[n] = (d['lo'], d['hi'], d['tris'])
    return _facts


def span(name): lo, hi, _ = facts()[name]; x, y, z = [hi[k] - lo[k] for k in range(3)]; return (x, y, z) if PROPS[name][1] % 180 else (y, x, z)      # width, depth, height with its front to the room


# ---------------------------------------------------------------- builders: P = Spot (x along the wall, d away from it, z up)
def things(P, names, x0, x1, d, z, turn=20):
    """small things in a row on a table"""
    r = P.R.r; n = len(names)
    for k, m in enumerate(names):
        if m: P.prop(m, x0 + (x1 - x0) * (k + .5) / n + r.uniform(-1.5, 1.5), d + r.uniform(-2, 2), z, r.uniform(-turn, turn))


def bed(P):
    P.box(-38, 38, 0, 3, 0, 44, 'sh_brown', 'b'); P.box(-40, 40, 0, 4, 44, 47, 'timber', 'b'); P.box(-37, 37, 3, 90, 5, 13, 'sh_brown', '', 'detail'); P.box(-38, 38, 90, 93, 0, 26, 'sh_brown'); P.prop('mattress', 0, 46, 11, 0, True)
    for x in (-18, 18): P.prop('pillow', x, 14, 24)


def cot(P, z=0.0, blanket='canvas'):
    for x in (-18, 18):
        for d, h in ((2, 30), (82, 24)): P.box(x - 1.2, x + 1.2, d - 1.2, d + 1.2, z - 10 if z else 0, z + h, 'iron')
    P.box(-18, 18, 1, 3, z + 24, z + 26, 'iron'); P.box(-18, 18, 81, 83, z + 21, z + 23, 'iron'); P.box(-18, 18, 2, 82, z + 11, z + 13, 'iron', '', 'detail'); P.box(-17, 17, 3, 81, z + 13, z + 19, 'sack', 'u', 'detail')
    P.box(-18, 18, 26, 81.6, z + 14, z + 20, blanket, 'u'); P.box(-18.2, 18.2, 26, 33, z + 14.5, z + 20.6, 'white', 'u'); P.prop('pillow', 0, 13, z + 18, 0, scale=.9)


def bunk(P): cot(P); cot(P, 34.0)


def wardrobe(P):
    P.box(-23, 23, 0, 21, 4, 84, 'sh_brown', 'bu', 'detail'); P.box(-21, 21, 1, 19, 0, 4, 'timber', 'b'); P.box(-25, 25, 0, 23, 84, 88, 'timber', 'b')
    for g in (-1, 1): P.box(g, g * 21, 21, 22, 9, 80, 'planks_d', 'b'); P.box(g * 4, g * 18, 22, 22.6, 14, 42, 'sh_brown', 'b'); P.box(g * 4, g * 18, 22, 22.6, 47, 76, 'sh_brown', 'b'); P.box(g * 1.6, g * 3, 22, 23.4, 42, 47, 'gutter', 'b')


def tilestove(P):
    P.box(-18, 18, 0, 28, 0, 8, 'brick_r', 'bu', 'detail'); P.box(-16, 16, 0, 26, 8, 48, 'tiles_o', 'bu', 'detail'); P.box(-18, 18, 0, 28, 48, 52, 'sill', 'b'); P.box(-13, 13, 0, 22, 52, 82, 'tiles_o', 'bu', 'detail')
    P.box(-15, 15, 0, 24, 82, 86, 'sill', 'b'); P.box(-8.5, 8.5, 26, 26.8, 12.5, 29.5, 'soot', 'b'); P.box(-7, 7, 26.8, 28, 14, 28, 'iron', 'b'); P.box(3, 5, 28, 29.2, 20, 22, 'gutter', 'b'); P.box(-20, 20, 28.2, 44, 0, .9, 'iron', 'u')
    P.round(0, 8, 4, 86, P.R.F.high + 1, 'iron', 8); P.round(12, 36, 5, .9, 11, 'iron', 8, 'soot', r1=6)


def cooker(P): P.prop('cooker', 0, 18, 0, 0, True); P.prop('kettle', -12, 22, 40, 40); P.prop('pot', 13, 14, 40, 0, scale=.8); P.round(0, 4, 3.4, 40, P.R.F.high + 1, 'iron', 8)
def sink(P): P.prop('sink', 0, 12, 10); P.box(-21, 21, 1, 19, 0, 27, 'white', 'bt', 'detail'); P.box(-1, 1, 19, 19.6, 3, 24, 'gutter', 'b')


def counter(P, top=(), mat='planks', face='planks_d', e=48):
    P.box(-e, e, 0, 22, 0, 37, mat, 'btu', 'detail'); P.box(-e - 2, e + 2, 0, 25, 37, 40, 'timber', 'b', 'detail'); things(P, top, 2 - e, e - 2, 12, 40)
    for x in (-32, 0, 32) if e > 40 else (-15, 15): P.box(x - 14, x + 14, 22, 22.8, 6, 32, face, 'b')


FILL = {'jars': (('white', 'sh_blue', 'sh_brown', 'pane', 'w_cream'), (3.2, 5), (6, 10), .85), 'tins': (('red', 'yellow', 'sh_green', 'white', 'sh_blue', 'gutter'), (5, 9), (5, 11), .8),
        'files': (('sh_brown', 'sack', 'canvas', 'w_cream', 'sh_blue'), (2.2, 4), (11, 13), .88), 'tools': (('iron', 'gutter', 'sh_red', 'steel'), (6, 14), (4, 10), .7)}      # colours, width, height, how full


def shelf(P, w=60, fill='tins', h=80, levels=4, d=15):
    """board shelf along a wall, filled: jars, tins, files, bread, tools"""
    r = P.R.r; e = w / 2; step = (h - 6) / levels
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
    P.prop('worktable', 0, 19, 0, 0, True); P.box(-35, 35, 3, 34, 36.9, 37.3, 'white', 'u'); P.round(28, 20, 7, 37.3, 43, 'sill', 10, 'white', r1=8); P.prop('flour', -14, 19, 0)
    for k in range(5): P.prop('roll', -28 + 10 * k, 12 + 12 * (k % 2), 37.3, 30 * k, small=True)


def flour(P): P.prop('flourstack', 0, 17, 0, 0, True); P.prop('flourstack', -6, 15, 18, 180, scale=.8)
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
def ladder(P): P.prop('ladder', 0, 5, 0)
def broom(P): P.prop('broom', -12, 4, 0); P.prop('bucket', 6, 10, 0, 25)
def shovels(P): P.prop('shovel', -14, 3, 0); P.prop('shovel', 0, 3, 0, 170); P.prop('broom', 14, 4, 0)
def milk(P): [P.prop('milkcrate', 0, 10 + k * .5, 15.2 * k, 4 * k, not k) for k in range(3)]
def console(P): P.prop('console', 0, 9, 0, 0, True); P.prop('gramophone', -12, 9, 36); P.prop('bookpile', 18, 9, 36, 30)


def manger(P):
    P.box(-40, 40, 0, 2, 12, 40, 'planks_d', 'b', 'detail'); P.box(-40, 40, 18, 20, 12, 30, 'planks', '', 'detail'); P.box(-40, 40, 2, 18, 12, 14, 'planks', '', 'detail'); P.box(-39, 39, 2, 18, 14, 27, 'straw', 'ubf')
    for x in (-38, 0, 38): P.box(x - 2, x + 2, 20, 21.6, 0, 30, 'timber')


def vat(P):
    P.round(0, 27, 26, 0, 34, 'planks_d', 14, 'soot', 'detail', 25); P.box(-3, 3, 6, 48, 34.2, 36, 'planks')
    for z in (6, 26): P.round(0, 27, 26.6, z, z + 2.4, 'iron', 14)


def quern(P):
    """mill stones in their wooden tub, the hopper over them, a sack of flour beside"""
    P.box(-30, 30, 0, 58, 0, 22, 'timber', 'u', 'detail'); P.round(0, 29, 27, 22, 42, 'planks', 14, 'planks_d', 'detail'); P.round(0, 29, 22, 42, 46, 'rock', 14, layer='detail'); P.prop('flour', 0, 66, 0, 90)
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
def sacks(P): P.prop('flour', -9, 10, 0, 8); P.prop('flour', 10, 11, 0, -14); P.prop('flour', 0, 10, 8, 4)


def trunk(P):
    P.box(-19, 19, 0, 20, 1, 13, 'sh_brown', '', 'detail'); P.box(-19.6, 19.6, 0, 20.6, 13, 17, 'planks_d', '', 'detail'); P.box(-3, 3, 20.6, 21.2, 10, 15, 'gutter', 'b')      # low enough to step on
    for x in (-13, 13): P.box(x - 1.2, x + 1.2, 0, 21, .5, 17.5, 'iron', 'b')


def lowshelf(P, fill='files'): shelf(P, 60, fill, 33, 2, 13); P.box(-31, 31, 0, 14, 33, 34.4, 'timber', 'b')
def lowbench(P): lowshelf(P, 'tools'); P.box(-20, -12, 2, 13, 34.4, 39, 'sh_blue', 'u'); P.box(-19, -13, 11, 15.5, 36, 41, 'iron'); P.box(-16.6, -15.4, 15.5, 21, 37, 38.2, 'gutter'); P.box(4, 17, 4, 6, 34.4, 35.6, 'gutter', 'u'); P.box(7, 9, 7, 13, 34.4, 35.2, 'iron', 'u')      # with a vice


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


def med_cabinet(P): shelf(P, 50, 'jars', 82, 5, 14); P.box(-25, 25, 14, 14.8, 0, 32, 'white', 'b'); P.box(-1, 1, 14.8, 15.4, 14, 20, 'gutter', 'b')
def switchboard(P): P.box(-26, 26, 0, 12, 10, 82, 'steel', 'b', 'detail'); P.box(-23, 23, 2, 10, 0, 10, 'iron'); [P.box(x - 5, x + 5, 12, 12.8, z, z + 8, 'white' if (x + z) % 3 else 'red', 'b') for x in (-17, 0, 17) for z in (24, 40, 56, 68)]


TWO = [(-24, 24, 20, 50, 30), (-12, 6, 2, 20, 36), (-5, 13, 50, 68, 36)]; FOUR = [(-40, 40, 22, 60, 38), (-30, -11, 2, 22, 36), (11, 30, 2, 22, 36), (-28, -9, 60, 81, 36), (13, 32, 60, 81, 36)]
SETS = {'bed': (80, 94, 46, bed), 'cot': (40, 84, 30, cot), 'bunk': (54, 84, 64, bunk, dict(parts=[(-20, 20, 0, 84, 64)])), 'wardrobe': (50, 24, 88, wardrobe), 'tilestove': (40, 44, 86, tilestove, dict(parts=[(-18, 18, 0, 28, 86)])), 'cooker': (52, 36, 52, cooker), 'sink': (44, 24, 52, sink),
    'inn_bar': (100, 26, 56, lambda P: counter(P, ('mug', 'bottle1', 'mug', 'plate', 'bottle2', 'mug'), 'planks_d', 'planks')), 'bread_counter': (100, 26, 50, lambda P: counter(P, ('loaf', 'roll', 'roll', 'loaf', 'loaf'), 'white', 'tiles_w')),
    'shop_counter': (100, 26, 52, lambda P: counter(P, ('bookpile', 'papers', None, 'bottle1', 'telephone'), 'sh_green')), 'customs_counter': (100, 26, 54, lambda P: counter(P, ('papers', 'folders', 'telephone', 'papers'), 'sh_blue')),
    'jars': (60, 15, 80, lambda P: shelf(P, 60, 'jars', 80, 5)), 'jars_s': (38, 14, 80, lambda P: shelf(P, 38, 'jars', 80, 5, 14)), 'tins': (60, 15, 80, shelf), 'tins_s': (38, 14, 72, lambda P: shelf(P, 38, 'tins', 72, 4, 14)),
    'breadshelf': (60, 16, 74, lambda P: shelf(P, 60, 'bread', 74, 4, 16)), 'fileshelf': (60, 15, 84, lambda P: shelf(P, 60, 'files', 84, 5)), 'toolshelf': (60, 16, 72, lambda P: shelf(P, 60, 'tools', 72, 4, 16)),
    'table2': (48, 70, 36, table_for_two, dict(mid=1, parts=TWO)), 'table2w': (48, 70, 36, table_for_two, dict(parts=TWO)), 'bigtable': (82, 82, 40, big_table, dict(mid=1, parts=FOUR)),
    'messtable': (82, 82, 40, lambda P: big_table(P, ('mug', 'plate', 'mug', 'papers')), dict(mid=1, parts=FOUR)), 'dining': (98, 90, 44, dining, dict(mid=1)), 'desk': (90, 64, 48, writing_desk, dict(parts=[(-45, 45, 0, 37, 38), (-10, 14, 39, 64, 40)])),
    'workbench': (80, 38, 50, workbench), 'doughtable': (80, 38, 46, dough_table), 'flour': (96, 33, 36, flour), 'couch': (76, 36, 41, sofa), 'armchair': (47, 36, 34, easy), 'radio': (26, 26, 50, radio_table), 'tv': (34, 34, 50, tv_table),
    'dresser': (66, 32, 74, dresser), 'files': (64, 29, 78, files), 'filecab': (21, 29, 63, filecab), 'archive': (66, 34, 90, archive), 'stores': (67, 31, 90, stores), 'lockers': (49, 19, 71, lockers), 
    'buffet': (50, 25, 100, buffet), 'bookshelf': (53, 15, 87, bookshelf), 'tallclock': (27, 22, 88, tallclock), 'chest': (87, 45, 68, chest), 'boiler': (50, 33, 88, boiler), 'pew': (69, 20, 23, pews), 'chairs3': (70, 22, 37, chairs3),
    'crates': (92, 46, 52, crates), 'crates_s': (46, 25, 56, smallcrates), 'fruit': (68, 24, 34, fruit), 'barrels': (80, 41, 48, barrels), 'keg': (40, 40, 60, keg), 'drums': (68, 36, 47, drums), 'hay': (56, 45, 45, hay, dict(parts=[(-28, 28, 0, 34, 45)])),
    'haystack': (116, 50, 60, haystack, dict(parts=[(-55, 55, 0, 36, 60)])), 'tyres': (36, 36, 42, tyres), 'cement': (54, 56, 24, cement), 'barrow': (70, 32, 29, barrow), 'ladder': (28, 11, 78, ladder, dict(parts=[])),
    'broom': (36, 20, 68, broom, dict(parts=[])), 'shovels': (44, 8, 76, shovels, dict(parts=[])), 'milk': (27, 21, 46, milk), 'console': (68, 18, 52, console), 'manger': (82, 22, 40, manger), 'vat': (54, 54, 38, vat), 'vat_mid': (54, 54, 38, vat, dict(mid=1)),
    'stool': (24, 24, 37, stool), 'lampstand': (34, 34, 60, lampstand), 'onecrate': (27, 26, 34, onecrate), 'sacks': (44, 24, 17, sacks, dict(low=1)), 'trunk': (40, 22, 18, trunk, dict(low=1)), 'bench': (66, 15, 18, bench, dict(low=1)),
    'lowbooks': (62, 15, 35, lowshelf, dict(low=1)), 'lowjars': (62, 15, 35, lambda P: lowshelf(P, 'jars'), dict(low=1)), 'lowtins': (62, 15, 35, lambda P: lowshelf(P, 'tins'), dict(low=1)), 'lowtools': (62, 15, 35, lowbench, dict(low=1)), 'millstones': (44, 44, 20, millstones), 'table_side': (92, 34, 37, table_side), 'table_wall': (74, 34, 37, table_wall), 'table_corner': (50, 34, 40, table_corner),
    'bread_counter_s': (64, 26, 50, lambda P: counter(P, ('loaf', 'roll', 'loaf'), 'white', 'tiles_w', 30)), 'inn_bar_s': (64, 26, 56, lambda P: counter(P, ('mug', 'bottle1', 'bottle2', 'mug'), 'planks_d', 'planks', 30)),
    'crates_mid': (92, 46, 52, crates, dict(mid=1)), 'flour_mid': (96, 33, 36, flour, dict(mid=1)), 'drums_mid': (68, 36, 47, drums, dict(mid=1)), 'workbench_mid': (80, 38, 50, workbench, dict(mid=1)),
    'hideframe': (66, 12, 92, lambda P: hideframe(P), dict(mid=1)),
    'quern': (62, 82, 80, quern, dict(parts=[(-30, 30, 0, 58, 80)])), 'exam': (76, 30, 36, exam_couch), 'medicine': (52, 16, 82, med_cabinet), 'switchboard': (54, 14, 82, switchboard)}


# ---------------------------------------------------------------- flat things on walls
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
    import notices
    for n in names: n = n if isinstance(n, tuple) else (n,); (R.paper if n[0] in notices.CELL else R.pic)(*n)


CLOCK = ('clock', 100, .6)
HOME, STORE, WORK = ('trunk', 'lampstand', 'lowbooks', 'stool', 'stool'), ('onecrate', 'lowtins', 'sacks', 'broom', 'trunk'), ('lowtools', 'onecrate', 'bench', 'stool', 'broom')      # small things for the places that are left


def inn(R): R.line('planks_d', 50, 'w_cream'); many(R, ('inn_bar', 'inn_bar_s'), ('table2', 'table_side', 'table_wall', 'table_corner'), 'tilestove', 'stool', ('table_side', 'table_wall', 'table_corner'), 'stool', 'keg', 'buffet', 'tallclock', 'pew', 'stool', 'bench', 'stool'); R.curtains(); [wallshelf(R, n) for n in (('bottle1', 'bottle2', 'bottle1', 'mug', 'mug'), ('mug', 'bottle2', 'bottle1', 'bottle2'))]; hangs(R, 'menu', 'painting_b', 'skat', 'coathooks', 'frame2')
def inn_back(R): R.line('planks_d', 50, 'w_cream'); many(R, 'keg', 'milk', 'broom'); hangs(R, 'calendar', 'coathooks', 'evacuate')      # the stair of the inn
def inn_up(R):
    R.line('wp_crown', 0, 'wp_crown'); many(R, 'bed', 'wardrobe', ('bed', 'cot'), 'dresser', 'armchair', ('table2', 'table2w'), 'radio', 'chairs3', 'wardrobe', *HOME); R.curtains(); R.rug(.8); hangs(R, 'painting_a', 'frame1', 'evacuate'); R.radiators()
def bakery(R): R.line('tiles_w', 72, 'w_white', 'sill'); R.lay('quarry'); many(R, ('bread_counter', 'bread_counter_s'), 'breadshelf', 'breadshelf', 'doughtable', 'sacks', 'milk', 'stool', 'broom', 'lowtins'); wallshelf(R, ('loaf', 'roll', 'loaf')); hangs(R, 'bread', 'calendar', CLOCK)
def bakery_back(R): R.line('tiles_w', 72, 'w_white', 'sill'); R.lay('quarry'); many(R, 'doughtable', 'flour', 'breadshelf', 'tins_s', 'sink', 'sacks', 'milk', 'broom', 'sacks'); hangs(R, 'smoking')
def bakery_up(R):
    R.line('wp_ring', 0, 'wp_ring'); many(R, ('bed', 'cot'), 'couch', 'wardrobe', 'tv', 'tilestove', ('bigtable', 'table2'), 'radio', 'bookshelf', 'dresser', *HOME); R.curtains('214 190 150'); R.rug(.8); hangs(R, 'painting_b', 'frame2', 'calendar'); R.radiators()
def pharmacy(R): R.line('sh_green', 44, 'w_cream'); R.lay('lino_c'); many(R, 'shop_counter', 'jars', 'jars', 'medicine', 'jars_s', 'chairs3', 'lowjars', 'bench', 'jars_s', 'stool'); R.curtains(); hangs(R, 'doctor', CLOCK, 'smoking')
def pharmacy_back(R): R.line('tiles_w', 60, 'w_white', 'sill'); R.lay('lino_c'); many(R, 'jars', 'sink', 'filecab', 'medicine', 'crates_s', 'jars_s', 'broom'); hangs(R, 'calendar')
def surgery(R):
    R.line('e_olive', 52, 'w_white', 'sill'); R.lay('lino_g'); many(R, 'desk', 'exam', 'medicine', 'files', 'chairs3', 'medicine', 'sink', 'exam', 'filecab', 'lockers', 'lowjars', 'bench', 'stool', 'stool'); R.curtains()
    hangs(R, 'eyes', 'doctor', 'frame3', 'evacuate'); R.radiators()
def bailiff(R):
    R.line('planks_d', 46, 'wp_tulip'); many(R, ('dining', 'bigtable', 'table2'), 'tallclock', 'tilestove', 'console', 'desk', 'fileshelf', 'chest', 'armchair', 'bookshelf', 'armchair', 'files', *HOME); R.curtains('170 70 60'); R.rug()
    hangs(R, 'painting_a', 'painting_b', 'frame1', 'plan', 'coathooks')
def bailiff_up(R):
    R.line('wp_torn', 0, 'wp_torn'); many(R, 'bed', 'wardrobe', 'bookshelf', 'dresser', 'desk', 'tilestove', 'couch', ('dining', 'table2'), 'fileshelf', 'chest', 'armchair', *HOME); R.rug(); hangs(R, 'painting1', 'painting_b', 'frame1'); R.radiators(3)
def customs(R):
    R.line('e_blue', 54, 'w_white', 'sill'); R.lay('lino_g'); many(R, 'customs_counter', 'files', 'customs_counter', 'desk', 'pew', 'chairs3', 'crates', 'pew', 'filecab', 'lockers', 'lowbooks', 'bench', 'onecrate', 'stool'); R.curtains()
    hangs(R, 'customs', ('clock', 98), 'border', 'plan', 'cork', 'evacuate'); R.radiators()
def barracks(R):
    R.line('e_olive', 54, 'w_cream', 'sill'); R.lay('lino_g'); many(R, 'bunk', 'bunk', 'lockers', 'bunk', 'messtable', 'bunk', 'lockers', 'bunk', 'lockers', 'bunk', 'radio', 'chairs3', 'broom', 'lockers', 'trunk', 'trunk', 'bench', 'trunk')
    hangs(R, 'roster', 'border', 'coathooks', 'evacuate'); R.radiators()
def garage(R):
    R.line('e_olive', 56, 'w_warm', None, 'sill'); many(R, 'workbench', 'toolshelf', 'drums', 'tyres', 'stores', 'tyres', 'toolshelf', 'crates', 'lockers', 'drums', 'ladder', 'boiler', *WORK); [wheel(R) for _ in range(3)]; hangs(R, 'tools', 'smoking', 'customs', 'tools', 'timeclock', 'fusebox')
def guard(R):
    R.line('e_olive', 54, 'w_cream', 'sill'); R.lay('lino_g'); [cell_door(R) for _ in range(2)]; many(R, 'desk', 'cot', 'lockers', 'files', 'pew', 'radio', 'filecab', 'stool', 'bench', 'broom'); hangs(R, 'border', 'roster', 'plan', ('clock', 98, .7)); R.radiators()
def manor(R):
    R.line('sh_brown', 48, 'wp_crown'); many(R, ('dining', 'bigtable', 'table2', 'table_side', 'table_wall'), 'tilestove', 'cooker', 'sink', 'tallclock', 'armchair', 'console', 'buffet', 'tins', 'milk', *HOME); R.curtains('190 170 130'); R.rug(); wallshelf(R, ('pot', 'mug', 'mug', 'kettle')); hangs(R, 'painting_a', 'farm', 'painting_b', 'calendar')
def manor_up(R):
    R.line('wp_tulip', 0, 'wp_tulip'); many(R, 'bed', 'wardrobe', 'dresser', 'tilestove', 'cot', 'armchair', 'wardrobe', 'bookshelf', 'chest', 'radio', *HOME); R.curtains('150 160 140'); R.rug(); hangs(R, 'painting_b', 'frame1', 'frame3', 'painting3')
def barn(R): many(R, 'haystack', 'haystack', 'barrow', 'haystack', 'ladder', 'workbench', 'crates', 'hay', 'shovels', 'fruit', 'barrels', 'hay', 'haystack', 'sacks', 'lowtools'); hangs(R, 'farm', 'tools'); harness(R)
def stable(R): R.line('w_white', 66, None, None, None); many(R, 'manger', 'hay', 'manger', 'manger', 'hay', 'barrow', 'milk', 'manger', 'shovels', 'crates_s', 'sacks', 'trunk', 'bench'); harness(R); harness(R); hangs(R, 'farm')
def mill(R):
    R.line('e_blue', 46, 'w_white'); many(R, 'quern', 'cooker', ('bigtable', 'table2'), 'millstones', 'flour', 'buffet', 'sink', 'tilestove', 'tins', 'sacks', 'pew', 'broom', 'milk', 'sacks', 'lowtins'); R.curtains(); wallshelf(R, ('mug', 'bottle1', 'mug', 'pot')); hangs(R, 'mill', 'border', 'calendar', 'frame2')
def mill_up(R):
    R.line('planks', 40, 'w_white', None); many(R, 'quern', 'flour', 'flour', 'cot', 'barrels', 'flour', 'crates', 'toolshelf', 'radio', 'ladder', 'workbench', 'sacks', 'lowtools', 'sacks', 'trunk', 'broom'); hangs(R, 'farm', 'tools')
def tannery(R): R.line('w_white', 60, None, None, None); many(R, 'vat', 'hideframe', 'vat_mid', 'hideframe', 'vat', 'workbench', 'barrels', 'vat', 'toolshelf', 'drums', 'shovels', 'crates_s', 'lowtools', 'broom'); [hide(R) for _ in range(3)]; hangs(R, ('smoking', 76))
def roundhouse(R):
    many(R, 'workbench', 'drums', 'toolshelf', 'workbench_mid', 'lockers', 'stores', 'switchboard', 'tyres', 'drums_mid', 'workbench', 'crates', 'lockers', 'crates_mid', 'ladder', 'desk', 'toolshelf', 'boiler', *WORK)
    hangs(R, 'tools', 'trains', 'smoking', 'timeclock', 'roster', 'fusebox')
def goods(R): many(R, 'crates', 'desk', 'crates_mid', 'crates', 'barrels', 'flour', 'archive', 'cement', 'crates_s', 'drums', 'fruit', 'barrow', 'onecrate', 'sacks', 'broom', 'lowtins'); hangs(R, 'trains', 'customs', ('clock', 98), 'smoking')
def gate_low(R): R.line('w_white', 60, None, None, None); many(R, 'crates_s', 'pew', 'keg', 'broom', 'bench', 'onecrate'); hangs(R, 'evacuate', 'plan')
def gate_up(R): R.line('planks_d', 46, 'w_cream'); many(R, 'cot', 'crates_s', 'radio', 'trunk', 'bench', 'stool', 'broom'); hangs(R, 'roster', 'coathooks')
def gate_watch(R): R.line('planks_d', 38, 'w_white'); many(R, ('desk', 'console'), 'crates_s', 'radio', 'chairs3', 'trunk', 'bench', 'stool', 'onecrate', 'broom'); hangs(R, 'plan', 'border')
def vault(R): many(R, 'flour_mid', 'flour', 'barrels', 'crates', 'flour', 'barrow', 'flour_mid', 'shovels', 'sacks', 'workbench', 'crates_s', 'sacks', 'keg', 'onecrate', 'sacks', 'ladder')      # the salt cellar: sacks of salt give cover
def porch(R): many(R, 'pew', 'crates_s', 'broom', 'bench', 'lampstand'); hangs(R, 'evacuate', 'cork')


JOBS = {'N1': inn, 'N1_back': inn_back, 'N1_up': inn_up, 'E1': bakery, 'E1_back': bakery_back, 'E1_up': bakery_up, 'S1': pharmacy, 'S1_back': pharmacy_back, 'S1_up': surgery, 'B1': bailiff, 'B1_up': bailiff_up, 'E_hall': customs, 'E_hall_up': barracks,
    'E_garage': garage, 'E_guard': guard, 'A_house': manor, 'A_house_up': manor_up, 'A_barn': barn, 'A_stable': stable, 'B_mill': mill, 'B_mill_up': mill_up, 'B_tannery': tannery, 'D_roundhouse': roundhouse, 'D_goods': goods, 'gate_w': gate_low,
    'gate_e': gate_low, 'gate_w_up': gate_up, 'gate_e_up': gate_up, 'gate_room_w': gate_watch, 'gate_room_e': gate_watch, 'church_tower': porch, 'vault': vault}
