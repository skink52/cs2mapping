"""cheap.py: the last thing done to the static props of mg_coldfront.vmap before it is written: the same picture for less work. ctx.Ctx.finish calls apply once,
after the last of extras.py (breaks.py has swapped its props by then), so no builder needs to know.

1 Shadows. A small prop that stood at `disableshadows 0` gets 3, "Only Baked" (base.fgd: casts a shadow into the lightmap, no dynamic one): what it lays on the ground and the walls stays, it only leaves the
  shadow maps drawn every frame. Small = at most LOW u high as it stands for what nobody runs into, at most LOW_SOLID for solid things; a thing that lies on its side or leans counts by its longest measure.
  Props a builder set to 1 (none) stay so. SMALL holds the measures; a model that is not in it is left alone and counted in the note.
2 Bake to world, OFF unless the environment says CF_BAKE=1: `baketoworld 1` for props nobody runs into whose material is plain and whose near mesh is under 2,500 triangles (BAKE).
  Why it matters: all our props are lit by probes (bakelighting 0), and base.fgd says of that: "will disable mesh merging/batching, creating extra draw calls. To merge lightprobed meshes, enable the Bake to
  World parameter". Read from the compiled v21 (worldnodes/n0.vwnod_c, 29 Dec 2026): 3,424 of 4,133 props are scene objects of their own; the 709 that were merged are exactly those with a scale that differs
  between the axes. de_overpass has 27. Tint and shadow setting are kept per piece in the merged ones. The price: a merged piece has no distant mesh and its triangles are stored once per prop.
  Not seen in a compile with this key yet. CF_SMALL_SHADOWS=0 switches part 1 off.
Nothing here moves, removes, fades or makes solid. AI-generated (Claude) for skink52."""
import os

LOW, LOW_SOLID = 40.0, 24.0
# folder, then name:height:longest side at scale 1, rounded up, measured from the compiled models
SMALL = """
    coldfront/green cf_g_border:38:64 cf_g_bramble_b:49:71 cf_g_shrub_b:46:53 cf_g_thistle:43:43 cf_g_thorn:50:177 cf_g_weeds:37:147
    coldfront/in cf_in_cot:30:82 cf_in_counter:40:101 cf_in_sackpile:21:96 cf_in_trunk:19:41
    coldfront/litter cf_lit_ash_a:8:50 cf_lit_ash_b:14:72 cf_lit_bags_a:8:53 cf_lit_bench_a:3:43 cf_lit_bottles_a:13:51 cf_lit_bricks_a:11:58 cf_lit_bricks_b:10:70 cf_lit_bricks_c:11:63
        cf_lit_cable_a:3:46 cf_lit_cans_a:21:43 cf_lit_cartons_a:25:72 cf_lit_cartons_b:15:66 cf_lit_cases_a:2:53 cf_lit_cases_b:26:50 cf_lit_clothes_a:7:81 cf_lit_coal_a:9:63 cf_lit_coal_b:8:59
        cf_lit_crate_a:28:52 cf_lit_crate_b:5:52 cf_lit_crate_c:14:53 cf_lit_glass_a:8:51 cf_lit_glass_b:2:60 cf_lit_news_wall_a:10:73 cf_lit_news_wall_b:10:70 cf_lit_news_wall_c:7:76
        cf_lit_packing_a:9:47 cf_lit_packing_b:13:64 cf_lit_packing_c:14:59 cf_lit_rations_a:11:48 cf_lit_rations_b:10:50 cf_lit_salt_a:10:69 cf_lit_salt_b:7:55 cf_lit_saw_a:10:68 cf_lit_sheets_a:6:52
        cf_lit_sheets_b:5:62 cf_lit_straw_a:9:79 cf_lit_straw_b:6:72 cf_lit_suitcase_a:23:70 cf_lit_suitcase_b:21:64 cf_lit_tiles_a:6:64 cf_lit_tiles_b:6:56 cf_lit_tiles_c:4:58 cf_lit_tyre_a:6:53
    coldfront/out cf_out_bagrow:36:68 cf_out_basecross:19:56 cf_out_basehub:33:54 cf_out_basemill:24:49 cf_out_colguard:23:38 cf_out_drum:38:38 cf_out_hallrod:17:173 cf_out_rock:128:128
        cf_out_snow_bus:16:373 cf_out_snow_car1:34:159 cf_out_snow_coach:22:680 cf_out_snow_frta:15:535 cf_out_snow_frtb:15:528
    coldfront/shops cf_shop_ad_beer:36:36 cf_shop_ad_coffee:36:36 cf_shop_ad_match:36:36 cf_shop_ad_oil:36:36 cf_shop_ad_polish:36:36 cf_shop_ad_seed:36:36 cf_shop_ad_soap:36:36 cf_shop_ad_soda:36:36
        cf_shop_b_baker:16:130 cf_shop_b_bank:16:130 cf_shop_b_brick:16:130 cf_shop_b_customs:16:130 cf_shop_b_drugs:16:130 cf_shop_b_fuel:16:130 cf_shop_b_garage:16:130 cf_shop_b_goods:16:130
        cf_shop_b_inn:16:130 cf_shop_b_mason:16:130 cf_shop_b_mill:16:130 cf_shop_b_pharmacy:16:130 cf_shop_b_print:16:130 cf_shop_b_scales:16:130 cf_shop_b_school:16:130 cf_shop_b_smith:16:130
        cf_shop_b_tannery:16:130 cf_shop_b_weaver:16:130 cf_shop_beercrates:25:56 cf_shop_chalk_scales:30:30 cf_shop_collar:30:30 cf_shop_hang_boot:32:34 cf_shop_hang_cup:32:34 cf_shop_hang_hat:32:34
        cf_shop_hours0:11:16 cf_shop_hours1:11:16 cf_shop_hours2:11:16 cf_shop_hours3:11:16 cf_shop_hours4:11:16 cf_shop_hours5:11:16 cf_shop_hours6:11:16 cf_shop_hours7:11:16 cf_shop_keg:27:31
        cf_shop_letterbox:32:32 cf_shop_menubox:42:42 cf_shop_name_grocer:19:84 cf_shop_name_hats:19:78 cf_shop_name_saddler:19:62 cf_shop_stone_samples:30:30 cf_shop_trestle:28:59
        cf_shop_veg_apple:21:27 cf_shop_veg_cabbage:21:27 cf_shop_veg_onion:21:27 cf_shop_veg_potato:21:27
    coldfront/yard cf_yard_bench:39:66 cf_yard_bike_down:24:71 cf_yard_bikestand:25:78 cf_yard_block:27:56 cf_yard_coldframe:29:87 cf_yard_heap_b:28:74 cf_yard_kale:24:114 cf_yard_sandpit:18:128
        cf_yard_sledge:16:54
    cs_italy/interior/living couch_chair_base_1:35:48
    cs_italy/italy_bar_table italy_bar_table:29:49
    cs_italy/italy_crates italy_wooden_crate_02:17:37
    cs_italy/seating/chair wood_chair_1:38:38
    de_cbble/cbble_curtains/cbble_roll_up_curtain cbble_roll_up_curtain_02_lp:12:39
    de_inferno/generic church_bench_01:23:68
    de_inferno/inferno_winebar_interior_01 inferno_winebar_crate_01_a:7:18
    de_overpass/construction/cement_bags cement_bag_stack_12:13:56
    de_overpass/construction/wood_pallet wood_pallet:8:63
    de_overpass/junk/wheelbarrow01a wheelbarrow01a:29:69
    de_overpass/luggage/suitcase suitcase_003:17:27
    generic/ammo_crate_01 ammo_crate_01:23:91
    generic/crate_wooden_01 crate_wooden_01_c:23:45 crate_wooden_01_e:23:73
    generic/electrical_boxes_kit_01 electrical_box_01_large_01_standing_bottom:15:58
    generic/radiator_01 radiator_end_01_a:39:39 radiator_end_01_a_feet:5:10 radiator_start_01_a:39:39 radiator_start_01_a_feet:5:10 radiator_tiling_01_a:39:39
    generic/retro_office_desk_01 retro_office_desk_01:38:89
    props/coop_cementplant/coop_foot_locker coop_foot_locker_closed:25:50
    props/coop_cementplant/furniture coop_wooden_table:37:81
    props/de_inferno/hr_i/hay_bale hay_bale_a:25:53
    props/de_inferno/hr_i/rug_set rug_set_a:2:130
    props/de_nuke/hr_nuke/chainlink_fence_001 chainlink_fence_barbwire_001_128:32:129
    props/de_train/hr_train_s2/train_railcars train_railcar_wheelset_01:36:115
    props/de_train/hr_train_s2/train_tracks train_track_straight_128_01:16:129 train_track_straight_128_04:8:129 train_track_straight_256_01:16:257 train_track_straight_256_04:8:257
        train_track_straight_32_01:16:89 train_track_straight_512_01:16:513 train_track_straight_64_01:16:89 train_track_straight_64_04:8:65
    props/dust_massive/front_loader front_loader_glass:36:65
    props_junk metalbucket01a_static:17:18
    props_urban tire001:33:33
    props_vehicles cara_82hatchback_glass:40:169
    vehicles/truck_large_01 truck_large_01_wheel_01:45:45 truck_large_01_wheel_02:45:45
"""
BAKE = """
    coldfront/feet cf_f_spruce_far
    coldfront/front cf_front_way_e_board0 cf_front_way_e_board1 cf_front_way_w_board0 cf_front_way_w_board1
    coldfront/green cf_g_ball_b cf_g_border cf_g_bramble_a cf_g_bramble_b cf_g_cattail cf_g_espalier cf_g_grass_a cf_g_ivy_a cf_g_ivy_b cf_g_ivy_c cf_g_ivy_d cf_g_ivy_e cf_g_ivy_top cf_g_ivy_top_b
        cf_g_ivy_top_c cf_g_litter cf_g_reed_a cf_g_reed_b cf_g_reed_belt cf_g_rose cf_g_shrub_a cf_g_shrub_b cf_g_shrub_low cf_g_sprigs cf_g_spruce_b cf_g_thistle cf_g_thorn cf_g_weeds
    coldfront/in cf_in_files cf_in_jars cf_in_sack cf_in_tins
    coldfront/litter cf_lit_ash_a cf_lit_ash_b cf_lit_bags_a cf_lit_bench_a cf_lit_bottles_a cf_lit_bricks_a cf_lit_bricks_b cf_lit_bricks_c cf_lit_cable_a cf_lit_cans_a cf_lit_cartons_a
        cf_lit_cartons_b cf_lit_cases_b cf_lit_clothes_a cf_lit_coal_b cf_lit_crate_a cf_lit_crate_b cf_lit_crate_c cf_lit_glass_a cf_lit_glass_b cf_lit_news_wall_a cf_lit_news_wall_b
        cf_lit_news_wall_c cf_lit_packing_a cf_lit_packing_b cf_lit_rations_a cf_lit_rations_b cf_lit_salt_a cf_lit_salt_b cf_lit_saw_a cf_lit_sheets_a cf_lit_sheets_b cf_lit_straw_a cf_lit_straw_b
        cf_lit_suitcase_a cf_lit_suitcase_b cf_lit_tiles_a cf_lit_tiles_b cf_lit_tiles_c cf_lit_tyre_a
    coldfront/out cf_out_basecross cf_out_basehub cf_out_basemill cf_out_baserail cf_out_colguard cf_out_hallrod cf_out_marker cf_out_pump cf_out_rebar cf_out_rebar_e cf_out_rebar_w cf_out_snow_car1
        cf_out_snow_loco cf_out_snow_lorry cf_out_snow_van
    coldfront/rail cf_rail_brace cf_rail_ladder
    coldfront/shops cf_shop_ad_beer cf_shop_ad_coffee cf_shop_ad_match cf_shop_ad_oil cf_shop_ad_polish cf_shop_ad_seed cf_shop_ad_soap cf_shop_ad_soda cf_shop_awning cf_shop_b_baker cf_shop_b_bank
        cf_shop_b_brick cf_shop_b_customs cf_shop_b_drugs cf_shop_b_fuel cf_shop_b_garage cf_shop_b_goods cf_shop_b_inn cf_shop_b_mason cf_shop_b_mill cf_shop_b_pharmacy cf_shop_b_print
        cf_shop_b_scales cf_shop_b_school cf_shop_b_smith cf_shop_b_tannery cf_shop_b_weaver cf_shop_busstop cf_shop_chalk_bread cf_shop_chalk_grocer cf_shop_chalk_scales cf_shop_chalk_smith
        cf_shop_cigarettes cf_shop_collar cf_shop_hang_boot cf_shop_hang_cup cf_shop_hang_hat cf_shop_hours0 cf_shop_hours1 cf_shop_hours2 cf_shop_hours3 cf_shop_hours4 cf_shop_hours5 cf_shop_hours6
        cf_shop_hours7 cf_shop_keg cf_shop_letterbox cf_shop_menubox cf_shop_name_grocer cf_shop_name_hats cf_shop_name_saddler cf_shop_oilrack cf_shop_smithware cf_shop_stone_samples
        cf_shop_timetable cf_shop_veg_apple cf_shop_veg_cabbage cf_shop_veg_onion cf_shop_veg_potato cf_shop_win_grocer cf_shop_win_hats cf_shop_win_saddler
    coldfront/yard cf_yard_beans cf_yard_bike_a cf_yard_bike_b cf_yard_bike_down cf_yard_bikestand cf_yard_bin cf_yard_feeder cf_yard_fence cf_yard_heap_a cf_yard_heap_b cf_yard_kale cf_yard_playsign
        cf_yard_shelterway cf_yard_sledge cf_yard_sledge_up cf_yard_snowman
    cs_italy/curtains interior_curtain_1 interior_curtain_2
    cs_italy/interior/living couch_chair_cushion_1
    cs_italy/props/books italy_books_4
    cs_italy/props/box italy_wood_fruit_box_1
    cs_italy/props/broom italy_broom_1
    cs_italy/props/radio vintage_radio_1
    de_cbble/cbble_curtains/cbble_curtain_long cbble_curtain_long_left_lp cbble_curtain_long_right_lp
    de_cbble/cbble_curtains/cbble_roll_up_curtain cbble_roll_up_curtain_02_lp
    de_cbble/cbble_foliage cbble_dry_grass
    de_inferno/inferno_kitchen_01 kettle_01_2
    de_inferno/inferno_paintings_01 inferno_painting_03
    de_inferno/inferno_winebar_interior_01 inferno_winebar_crate_01_a
    de_overpass/decorations/milk_crate plastic_milk_crate_1
    de_overpass/luggage/suitcase suitcase_003
    food/bread bread02a bread04a
    generic/ammo_crate_01 ammo_crate_01
    generic/church_bell_01 church_bell_01_rope_01_a
    generic/crate_wooden_01 crate_wooden_01_c
    generic/fire_extinguisher_01 fire_extinguisher_01
    generic/gardening_tools_kit_01 gardening_tools_shovel
    generic/ladder_01 ladder_01_closed
    generic/office_stationary_01 office_stationary_papers_01 office_stationary_papers_10
    generic/radiator_01 radiator_end_01_a radiator_end_01_a_feet radiator_start_01_a radiator_start_01_a_feet
    generic/retro_office_desk_01 retro_office_desk_01
    generic/tableware_kit_01 tablewarekit01_tableplate_01
    generic/toolkit_01 hammer_01 toolbox_01_closed toolbox_01_open
    generic/winebottle_kit_01 wine_bottle_02_a wine_bottle_02_c
    props/coop_cementplant/coop_foot_locker coop_foot_locker_closed
    props/coop_cementplant/furniture coop_wooden_table
    props/cs_italy it_lantern1_off radio_wooden
    props/cs_office coffee_mug file_box shelves_metal1 shelves_metal2
    props/de_dust/hr_dust/dust_grain_basket dust_grain_basket_01
    props/de_inferno/hr_i/curtains_pulled curtains_pulled
    props/de_inferno/hr_i/inferno_paintings inferno_paintings_02 inferno_paintings_03
    props/de_inferno/hr_i/rug_set rug_set_a
    props/de_nuke clock
    props/de_nuke/hr_nuke/chainlink_fence_001 chainlink_fence_barbwire_001_128
    props/de_nuke/hr_nuke/foliage tall_weeds_01
    props/de_nuke/hr_nuke/nuke_clothes nuke_overall nuke_tank_top
    props/de_train lockers001a
    props/de_train/hr_t/rubble_a rubble_a
    props/de_train/hr_t/train_car_a train_car_a_details
    props/de_train/hr_t/trash_c hr_clothes_pile
    props/de_train/hr_train_s2/train_railcars train_railcar_door_01_a
    props/de_train/hr_train_s2/train_stairs train_stair_old_wood_coat_hooks_01 train_stair_old_wood_coat_hooks_02
    props/de_train/hr_train_s2/train_tracks train_track_straight_128_01 train_track_straight_128_04 train_track_straight_256_01 train_track_straight_256_04 train_track_straight_32_01
        train_track_straight_512_01 train_track_straight_64_01 train_track_straight_64_04
    props/dust_massive/front_loader front_loader_glass
    props_c17 metalpot001a
    props_interiors clothing_pile2 clothing_pile3 lamp_table02 phone_motel_new
    props_junk metalbucket01a_static shoe001a
    props_urban tire001
    vehicles/bus_01 bus_01_tire_01_lp
    vehicles/truck_large_01 truck_large_01_wheel_01
"""


def names(text):
    """{model path: [numbers behind the colons]}; a line that starts with a folder opens it, a line further in goes on with it"""
    out, at = {}, ''
    for l in text.split('\n'):
        w = l.split()
        if w and not l.startswith('        '): at = w.pop(0)
        for q in w: q = q.split(':'); out['models/%s/%s.vmdl' % (at, q[0])] = [float(v) for v in q[1:]]
    return out


def apply(C, d):
    """d = the whole map with everything the builders made (their nodes are in it only from vmapgen.finish on, so this runs in its before_save)"""
    from ctx import G
    small, bake = names(SMALL), names(BAKE); n = dict(shadow=0, baked=0, alone=0, unknown=0); want = os.environ.get('CF_BAKE') == '1'; quiet = os.environ.get('CF_SMALL_SHADOWS') != '0'
    for e in G.entities(d):
        p = G.props_of(e)
        if p.get('classname') != 'prop_static': continue
        m = p.get('model'); s = [abs(float(v)) for v in e.get('scales') or (1, 1, 1)]; a = e.get('angles') or (0, 0, 0); free = p.get('solid') == '0'
        if quiet and p.get('disableshadows') == '0':
            q = small.get(m)
            if q is None: n['unknown'] += 1
            elif (q[1] if max(abs(a[0]), abs(a[2])) > 15 else q[0]) * max(s) <= (LOW if free else LOW_SOLID): p.attr('disableshadows')[2] = '3'; n['shadow'] += 1
        even = max(s) - min(s) < 1e-4
        if want and free and even and m in bake and p.get('skin') == 'default' and not p.get('targetname') and float(p.get('fademaxdist') or 0) <= 0: p.attr('baketoworld')[2] = '1'; n['baked'] += 1; even = False
        n['alone'] += even
    C.cheap = n; C.note('cheap: %d small props cast only into the lightmap (%d taller or unknown ones cast as before), %d baked into the world, %d stay scene objects of their own' % (n['shadow'], n['unknown'], n['baked'], n['alone']))
