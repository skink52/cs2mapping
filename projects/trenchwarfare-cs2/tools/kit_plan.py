"""What the trench kit tells, and where (23 Dec 2026): the plan of tools/patch_kit.py, read by tools/check_kit.py too. AI-generated (Claude) for skink52.
Rows: (group, piece, way, arguments).
  on     (prop, x, y of the prop, du, dv along the prop's own axes, yaw to the prop)         foot (x, y, look for the floor below this height, dx, dy to the wall, yaw to the wall)
  post   (x, y, look for the floor below, yaw, how deep the posts stand in it)
  hang   (x, y, height over the floor, dx, dy to the wall, look for the floor below)          floor (x, y, look for the ground below, yaw)
Sides: x > 0 British, x < 0 German; the other way round in the briefing room (look_room.py). Rear wall of the fire bays |x| 1674, upper tier of the fire step |x| 1577..1597.
Mess kit and the British telephone set are several loose things: they need a crate's top or the ground, a bench (9.6 u deep) is too narrow for them."""
TW = lambda n: 'models/tw/%s/%s.vmdl' % (n, n.split('/')[-1]); VG = 'tw_kit'; RZ = -2900.0
GROUPS = [
    # ---------------- British fire bays
    ('gb1 rum issue', 'tk_rumjar', 'floor', (1583, -880, -14, 20)), ('gb1 rum issue', 'tk_mess_gb', 'floor', (1584, -899, -14, 100)), ('gb1 rum issue', 'tk_respirator_gb', 'foot', (1650, -912, -50, 1, 0, 0)), ('gb1 rum issue', 'tk_bottle_gb', 'on', ('tl_bench', 1666.7, -873.9, -18, 0, 14)),
    ('gb2 wiring party', 'tk_cutters', 'on', ('tl_bench', 1666.7, -500.1, 3, 0, 4)), ('gb2 wiring party', 'tk_respirator_gb', 'on', ('tl_bench', 1666.7, -500.1, -19, 0, -6)),
    ('gb2 signal post', 'tk_bombs_mills', 'floor', (1582.3, -360, -10, 90)), ('gb2 signal post', 'tk_flare_gb', 'floor', (1583.5, -384, -10, 70)),
    ('gb3 bombing post', 'tk_bombs_mills', 'floor', (1582.3, -196, -14, 90)), ('gb3 bombing post', 'tk_respirator_gb', 'floor', (1583.5, -98, -14, 262)), ('gb3 bombing post', 'tk_bottle_gb', 'foot', (1650, 20, -44, 1, 0, -12)),
    ('gb4 sentry', 'tk_bottle_gb', 'on', ('crate_long', 1665.7, 263.7, -14, 2, 25)), ('gb4 sentry', 'tk_flare_gb', 'floor', (1583.5, 340, -14, 95)),
    ('gb5 breakfast', 'tk_mess_gb', 'on', ('crate_shells', 1666.7, 752.7, 8, 0, 180)), ('gb5 bombing post', 'tk_bombs_mills', 'floor', (1582.3, 836, -14, 90)), ('gb5 bombing post', 'tk_respirator_gb', 'floor', (1583.5, 764, -14, 276)),
    # ---------------- German fire bays
    ('de1 breakfast', 'tk_mess_de', 'on', ('crate_shells', -1666.7, -771.3, 9, 0, 95)), ('de1 bombing post', 'tk_grenades_de', 'foot', (-1628, -902, -55, 1, 0, 3)), ('de1 breakfast', 'tk_bottle_de', 'floor', (-1583.5, -882, -14, 70)),
    ('de2 signal post', 'tk_flare_de', 'on', ('crate_shells', -1666.7, -515.3, 9, 0, 60)), ('de2 raiding party', 'tk_club', 'floor', (-1583.5, -562, -14, 96)), ('de2 raiding party', 'tk_grenades_de', 'foot', (-1628, -314, -50, 1, 0, 0)), ('de2 sentry', 'tk_bottle_de', 'on', ('crate_german', -1664.7, -392.3, -14, 1, -20)),
    ('de3 raiding party', 'tk_club', 'floor', (-1583.5, -96, -16, 82)), ('de4 bombing post', 'tk_grenades_de', 'foot', (-1628, 186, -50, 1, 0, 0)), ('de3 raiding party', 'tk_gasmask_de', 'foot', (-1650, 32, -44, -1, 0, 0)),
    ('de4 gas sentry', 'tk_gasmask_de', 'floor', (-1583.5, 338, -16, 84)), ('de4 gas sentry', 'tk_flare_de', 'floor', (-1583.5, 306, -16, 40)), ('de4 gas sentry', 'tk_bottle_de', 'foot', (-1650, 404, -44, -1, 0, 6)),
    ('de5 bombing post', 'tk_grenades_de', 'foot', (-1628, 580, -50, 1, 0, 0)), ('de5 bombing post', 'tk_club', 'floor', (-1583.5, 594, -8, 96)), ('de5 breakfast', 'tk_bottle_de', 'on', ('tl_bench', -1715.6, 806.3, -8, 0, 20)),
    # ---------------- boards: the wind board beside the gas gongs, "keep low" / "Kopf runter" where the wall is lowest (76 to 87 u over the floor, a man's eye is at 64)
    ('gb gas alarm', 'tk_sign_gb_gas', 'hang', (1746, -704, 47, 0, 1, -20)), ('gb gas alarm', 'tk_sign_gb_gas', 'hang', (1743, 192, 47, 0, -1, -20)), ('gb gas alarm', 'tk_sign_gb_gas', 'hang', (1735, 576, 47, 0, -1, -20)),
    ('gb low wall', 'tk_sign_gb_low', 'hang', (2150, -388, 52, -1, 0, -20)), ('gb low wall', 'tk_sign_gb_low', 'hang', (2198, 76, 52, -1, 0, -20)), ('gb low wall', 'tk_sign_gb_low', 'hang', (1791, -650, 54, -1, 0, -20)),
    ('de low wall', 'tk_sign_de_head', 'hang', (-2150, -388, 52, 1, 0, -20)), ('de low wall', 'tk_sign_de_head', 'hang', (-2198, 350, 52, 1, 0, -20)), ('de low wall', 'tk_sign_de_head', 'hang', (-1791, -262, 54, 1, 0, -20)),
    ('de station 2', 'sign_dressing_de', 'post', (-2215.2, 378, -20, 90, 3.5)),      # the mirror of the British one: that dressing station had no board
    # ---------------- dressing stations: the wounded man's kit at the back wall, behind the medical crate, out of the way in
    ('gb station 1', 'tk_respirator_gb', 'on', ('ext/stretcher_ext', 2235, -547, 19, 0, 86)), ('gb station 1', 'tk_bottle_gb', 'on', ('crate_medical', 2268, -576, 12, -4, -15)),
    ('gb station 2', 'tk_rumjar', 'on', ('crate_medical', 2316, 288, -11, -1, 40)), ('gb station 2', 'tk_respirator_gb', 'on', ('stretcher', 2283, 258, 19, 0, 92)), ('gb station 2', 'tk_bottle_gb', 'on', ('crate_medical', 2316, 288, 11, 4, -25)),
    ('de station 1', 'tk_gasmask_de', 'on', ('stretcher', -2235, -606, -20, 0, 88)), ('de station 1', 'tk_bottle_de', 'on', ('crate_medical', -2268, -576, -11, 3, 30)),
    ('de station 2', 'tk_mess_de', 'on', ('crate_medical', -2316, 288, -10, -4, 90)), ('de station 2', 'tk_gasmask_de', 'on', ('ext/stretcher_ext', -2283, 317, -19, 0, 92)), ('de station 2', 'tk_bottle_de', 'on', ('crate_medical', -2316, 288, 11, -5, 12)),
    # ---------------- mortar pits: the telephone to the battery with its cable on the wall, the crew's kit beside it
    ('gb pit 1', 'tk_phone_gb', 'on', ('crate_long', 3195.1, -391.9, -12, 0, 0)), ('gb pit 1', 'tk_wire_hooks', 'hang', (3195, -470, 46, 0, 1, 30)), ('gb pit 1', 'tk_bottle_gb', 'on', ('crate_long', 3195.1, -391.9, 14, 1, -30)),
    ('gb pit 1', 'tk_respirator_gb', 'on', ('crate_long', 3349.2, -637.7, 11, 0, 12)), ('gb pit 1', 'tk_mess_gb', 'on', ('crate_long', 3349.2, -637.7, -11, 0, 0)),
    ('gb pit 2', 'tk_phone_gb', 'on', ('crate_long', 3081.5, 440.6, -9, 0, 0)), ('gb pit 2', 'tk_wire_hooks', 'hang', (3151, 407, 44, -.574, -.819, 30)), ('gb pit 2', 'tk_respirator_gb', 'on', ('tl_bench', 3258.9, 397.1, 12, 0, 184)),
    ('gb pit 2', 'tk_mess_gb', 'on', ('crate_long', 3061.3, 655.1, -10, 0, 170)), ('gb pit 2', 'tk_bottle_gb', 'on', ('crate_long', 3061.3, 655.1, 8, 2, 20)),
    ('de pit 1', 'tk_phone_de', 'on', ('crate_german', -3221.2, -394.1, -8, 0, 4)), ('de pit 1', 'tk_wire_hooks', 'hang', (-3228, -470, 46, 0, 1, 18)), ('de pit 1', 'tk_bottle_de', 'on', ('crate_german', -3221.2, -394.1, 13, 2, -30)), ('de pit 1', 'tk_gasmask_de', 'foot', (-3290, -440, 20, -.6, .8, 0)),
    ('de pit 2', 'tk_phone_de', 'on', ('tl_bench', -3028.7, 586.0, -16, 0, 0)), ('de pit 2', 'tk_wire_hooks', 'hang', (-3218, 724, 44, .259, .966, 30)), ('de pit 2', 'tk_gasmask_de', 'on', ('tl_bench', -3028.7, 586.0, 8, .8, 0)), ('de pit 2', 'tk_bottle_de', 'on', ('tl_bench', -3028.7, 586.0, 23, 0, 90)),
    # ---------------- foot of the mine: the tunnellers' brew-up in the corner behind the way up
    ('gb mine foot', 'tl_brazier', 'floor', (2192, -1384, -225, 200)), ('gb mine foot', 'tk_mess_gb', 'floor', (2164, -1392, -225, 20)), ('gb mine foot', 'tk_respirator_gb', 'foot', (2170, -1364, -225, 1, 0, 5)), ('gb mine foot', 'tk_wire_hooks', 'hang', (2150, -1384, 44, 1, 0, -190)), ('gb mine foot', 'tk_cutters', 'on', ('crate_long', 2056, -1425, -6, 1, 15)),
    ('de mine foot', 'tk_sign_de_dugout', 'hang', (-2180, -1415, 46, 0, -1, -190)),      # where the tunnellers live: "Unterstand 4, 12 Mann, Gasvorhang schliessen"
    ('de mine foot', 'tl_brazier', 'floor', (-2192, -1384, -225, 340)), ('de mine foot', 'tk_mess_de', 'floor', (-2164, -1392, -225, 200)), ('de mine foot', 'tk_gasmask_de', 'on', ('crate_german', -2056, -1425, 13, 1.6, 90)), ('de mine foot', 'tk_wire_hooks', 'hang', (-2150, -1384, 44, -1, 0, -190)), ('de mine foot', 'tk_club', 'on', ('crate_german', -2056, -1425, -3.4, 0, 4)),
    # ---------------- listening posts in the galleries: the candle on the bench is what the lamp over it stands for
    ('gb listening 1', 'tk_candle', 'on', ('tl_bench', 464, -1592, -20, 0, 60)), ('gb listening 2', 'tk_candle', 'on', ('tl_bench', 1024, -1280, 20, 0, 265)), ('gb listening 3', 'tk_candle', 'on', ('tl_bench', 1680, -1280, -20, 0, 250)),
    ('de listening 1', 'tk_candle', 'on', ('tl_bench', -464, -1592, -20, 0, 240)), ('de listening 2', 'tk_candle', 'on', ('tl_bench', -1024, -1280, 20, 0, 85)), ('de listening 3', 'tk_candle', 'on', ('tl_bench', -1680, -1280, -20, 0, 100)),
    ('gb listening 1', 'tk_bottle_gb', 'on', ('tl_bench', 464, -1592, 12, 0, 15)), ('gb listening 2', 'tk_respirator_gb', 'on', ('tl_bench', 1024, -1280, -10, 0, 4)), ('gb listening 3', 'tk_mess_gb', 'floor', (1662, -1300, -240, 40)),
    ('de listening 1', 'tk_mess_de', 'floor', (-484, -1572, -240, 60)), ('de listening 2', 'tk_bottle_de', 'on', ('tl_bench', -1024, -1280, -22, 0, -20)), ('de listening 3', 'tk_gasmask_de', 'floor', (-1690, -1300, -240, 140)),
    # ---------------- briefing room: British wall x -768, German wall x 768
    ('room gb arms', 'tk_rifle_rack', 'floor', (-741, 37, RZ + 20, 0)), ('room de arms', 'tk_rifle_rack', 'floor', (741, 37, RZ + 20, 180)),
    ('room gb benches', 'tk_respirator_gb', 'on', ('tl_bench', -735, -290, 1, 0, 184)), ('room gb benches', 'tk_bottle_gb', 'on', ('tl_bench', -735, -290, -19, 0, 200)), ('room gb benches', 'tk_cutters', 'on', ('tl_bench', -735, 96, -8, 0, 6)), ('room gb benches', 'tk_respirator_gb', 'on', ('tl_bench', -735, 290, -8, 0, 176)),
    ('room de benches', 'tk_gasmask_de', 'on', ('tl_bench', 735, -290, 2, .8, 0)), ('room de benches', 'tk_bottle_de', 'on', ('tl_bench', 735, -290, -20, 0, 10)), ('room de benches', 'tk_club', 'on', ('tl_bench', 735, 96, -8, 0, 4)), ('room de benches', 'tk_gasmask_de', 'on', ('tl_bench', 735, 290, -6, .8, 0)),
    ('room gb stores', 'tk_rumjar', 'on', ('crate_long', -731, 470, -16, 0, 30)), ('room gb stores', 'tk_mess_gb', 'on', ('crate_long', -731, 470, 6, 0, 170)), ('room gb stores', 'tk_bombs_mills', 'on', ('crate_shells', -726, 418, 0, 0, 180)),
    ('room de stores', 'tk_mess_de', 'on', ('crate_german', 731, 470, 11, 0, 80)), ('room de stores', 'tk_flare_de', 'on', ('crate_german', 731, 470, -8, 0, 70)), ('room de stores', 'tk_grenades_de', 'floor', (724, 380, RZ + 8, 180)),
    ('room gb map', 'tk_candle', 'on', ('tk_map_table', -300, 330, -20, 10, 300)), ('room de map', 'tk_candle', 'on', ('tk_map_table', 300, 330, -20, 10, 240)),
    ('room gb wire', 'tk_wire_hooks', 'hang', (-596, -520, 58, 0, -1, RZ + 40)), ('room de wire', 'tk_wire_hooks', 'hang', (596, -520, 58, 0, -1, RZ + 40)),
]
# the ten generated telephones: rounded place now -> (x, y, foot or None = as it was, yaw). The British set (17 u deep) leaves the bench for the floor beside it, the one on the briefing table goes to the crate behind it
PHONES = {(478, -1588): (482, -1570, -260.1, 200), (1038, -1276): (1042, -1300, -260.4, 20), (1694, -1276): (1698, -1300, -259.1, 20),
          (-478, -1588): (-466, -1592, -242.7, 180), (-1038, -1276): (-1026, -1280, -242.3, 0), (-1694, -1276): (-1678, -1280, -243.3, 0),
          (-628, -548): (-628, -548, None, 180), (628, -548): (628, -548, None, 180), (-320, 330): (-380, 372, RZ + 12.76, 188), (280, 330): (372, 372, RZ + 12.76, 174)}
# lamps: (what it belongs to, x, y, height over that piece's foot, lumens, range). The dressing stations, the galleries and the listening posts have theirs already
LAMPS = [('tl_brazier', 2192, -1384, 27, 260, 120), ('tl_brazier', -2192, -1384, 27, 260, 120), ('tl_lantern', -654, -550, 10, 260, 130), ('tl_lantern', 654, -550, 10, 260, 130), ('tl_lantern', -282, 334, 10, 260, 130), ('tl_lantern', 318, 334, 10, 260, 130)]
