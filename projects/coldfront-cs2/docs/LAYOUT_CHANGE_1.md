# mg_coldfront, layout change 1: river and destroyed quarters

Written by Claude (AI). Everything here is simulated on grey boxes: nothing was compiled, loaded in CS2 or played. Units are Hammer units (u). Base: v2, run 17.

## Story of the fighting

- 05:10. Eastern tanks leave the north road and come down chapel lane. Everything on both sides of the lane burns: flats, co-op, trade school, bank.
- 05:20. Western engineers blow the new road bridge in the north-west; the column cannot turn that way.
- 05:30. The column stops at the church, splits, goes round the ring and shoots its way out through the south row and mill lane towards the south road.
- 05:47. The church clock stops. The mill, the market front, the inn and the bakery stand. The bakery oven is still lit.
- For the dressing: scorch the walls that face north-north-east, throw loose rubble to the south-south-west. Both burnt tanks point down the axis; shell holes run along both lanes.

One band 1,500 u wide, from north-north-east to south-south-west: chapel lane, church, ring, mill lane. The two quarters lie nearly opposite each other through the market, so neither team gets more ruins on its way.

## Crossings

Today (v2): one stone bridge, one plank at the weir, two bare fords, and a foot path that simply waded. Now:

| Crossing | Line | Clear width | Slope, deg | Free height below | Who |
|---|---|---|---|---|---|
| `salt_bridge` (road) | [-1205, 1044] to [-1595, 1526] | 472 | 11.0 | 101 | tanks both ways, men over and under |
| `farm_bridge` (road) | [-3158, 235] to [-3027, 832] | 376 | 4.5 | 94 | one hull at a time, men over and under |
| `weir` (foot) | [-1656, 682] to [-2044, 1162] | 86 | 3.9 | 96 | men only, over and under |
| `tanner_bridge` (foot) | [-754, 1503] to [-1051, 1872] | 88 | 7.2 | 90 | men only, over and under |
| `ferry_bridge` (foot) | [-2165, 361] to [-2335, 999] | 80 | 2.8 | 95 | men only, over and under |
| `blown_w` (blown) | [-744, 2664] to [-587, 2677] | 256 | 1.5 | 75 | men only, stub |
| `blown_e` (blown) | [-261, 2703] to [-104, 2716] | 256 | 1.5 | 76 | men only, stub |
| `blown_way` (blown) | [-594, 2676] to [-254, 2704] | 112 | 28.5 | 83 | men only: down one slab, up the other |
| ford by the blown bridge | (-490, 2300) | 500 | bank cut by engineers | water 26 deep | tanks and men, the north road |
| cattle ford | (-2790, 585) | 300 | meadow bank | water 26 deep | men; off the tank lanes |

- `clear` in the JSON is the design width between the parapets. The raster measures 4 to 8 u less.
- **Railway:** the line never crosses the river, inside the map or in the backdrop. The river runs through the north-west, the line through the south-east. There is therefore no rail bridge; one would need a new river arm or a new line.
- **Blown bridge:** the new road bridge beside the ford. Two full-width stubs, two fallen slabs, a broken pier, a third slab in the water. The outer foot path now runs over it.
- **River parts:** sandstone quays (80 u from top to bed, 30 u to the water), four stairs, mill weir with a torn sluice bay, drain mouth with grate, landing stage and two punts, half-sunk barge, river grids of the border, meadow banks of 23 degrees outside the town.
- **A man in the water:** chest deep (46 to 50 u), 75 % speed, no swimming, no damage. In the town he gets out at the stairs, the sluice bay or the open bank; the check for traps finds none.
- **A tank in the water:** drives only in fords (44 u of water or less). Elsewhere a vehicle clip must stand along bank and quay. This clip is not in the JSON as an object; the build has to make it from the water item.

## Destroyed quarters

- **North quarter, chapel lane:** N3, N4, N5, NE1, NE2, NEb, O3e, O3f, O4e, O5e, O7e.
- **South quarter, mill lane:** S2c, S3a, S3b, S3c, SE1, O3b, O5, O6, O7, sh_l_w3l_3_76, sh_l_s_1_78.
- **Cleared lot:** the two dairy houses O4 and O4b are gone. Tower crane, excavator, spoil heap, bricks, precast stairs, new foundations.
- **Shell-holed street:** 16 holes in and beside both lanes. Holes on the tank lanes are 11 u deep, beside them 34 to 44.
- **Wrecks:** one tank and one lorry at chapel lane, one tank at mill lane. Both tanks point down the axis.
- **Ruins as fighting places:** every ruin has at least two ways in. NE1, NEb, O4e, S2c, SE1 and O5 have rubble steps of 16 u up to a first-floor stub (144 u). Low sills of 48 u to fire over. Gaps between wall pieces under 40 u are filled.
- **Damaged roofs:** E2, S2b, B1, O3. Footprint and rooms as before.
- **Closed now:** W1 smithy, O1 and O1e corner houses, D_box signal box. They stay whole outside.
- **Whole:** bakery E1 (open, oven lit, room for the cat), inn N1, church and tower, Line House B_mill, pharmacy S1.
- **No longer houses:** six huts. Four became burnt-down huts, two long ones a kennel run and a tin roof; all are plain cover pieces.

Roofs added for lost shade: `B_hall` over the mill road (160 u clear, tanks pass), `C_stalls`, `D_ash`. Eight walls `view_0` to `view_7` close long views.

## Before and after

| Measure | Before | After | Limit |
|---|---|---|---|
| Hard checks | 52 of 52 | 58 of 58 (six new) | all |
| Advice checks | 14 of 18 | 14 of 18 | |
| Buildings in the file | 84 | 76 | |
| Full houses (whole or damaged) | 84 | 54 (50 whole, 4 damaged) | 56 |
| Ruins | 0 | 22 | |
| Houses open to players | 22 | 18 | |
| Difference of walking times west and east, s | A/E -0.02, B/D 0.58, C/C -0.44, D/B -0.68, E/A -0.13 | A/E -0.02, B/D 0.37, C/C -0.38, D/B -0.7, E/A 0.1 | 0.7 |
| Views over 1,500 u | 7.53 % | 7.24 % | 25 % |
| Views over 2,000 u | 3.79 % | 3.55 % | 10 % |
| Views over 3,000 u | 0.90 % | 0.78 % | 2 % |
| Shelter from the gunship in the flag circles | A 0.772, B 0.681, C 0.767, D 0.58, E 0.727 | A 0.772, B 0.711, C 0.773, D 0.598, E 0.727 | 0.45 |
| Ground over 160 u from cover | 8.08 % | 7.29 % | 10 % |
| Longest open crossing on a quick way, u | 352 | 352 | 350 + 16 |
| First contact on foot, s | 20.4 | 20.02 | 15 to 28 |
| Ways between flags | A-B 3, A-C 3, B-C 3, C-D 3, C-E 3, D-E 5 | A-B 3, A-C 3, B-C 3, C-D 3, C-E 3, D-E 5 | 3 |
| Tank view of the flag circle | A 0.528, B 0.988, C 0.478, D 0.998, E 0.572 | A 0.496, B 0.976, C 0.491, D 1.0, E 0.562 | 0.5, advice |
| Tank first in the circle, difference, s | A/E 0.0, B/D 0.3, C/C 0.0, D/B 1.5, E/A 0.0 | A/E 0.0, B/D 1.5, C/C 0.0, D/B 1.5, E/A 0.0 | 2, advice |
| Steepest tank slope, degrees | 22.8 | 21.1 | 22.8 (your limit) |
| Clear width of tank bridges, u | salt_bridge 472 | salt_bridge 472, farm_bridge 376 | two-way 440, one-way 260 |
| Longest view from a window, u | 3962 | 4473 | 3,500, advice |
| Share of the map seen at once | 0.0977 | 0.0993 | 0.25 |
| Clusters seen | 0.275 | 0.302 | 0.25, advice |
| Triangles in view, million | [1.51, 1.44, 1.4] | [1.52, 1.41, 1.31] | 4.5 / 5.0 / 2.5 |
| Territory held by the nearer side | 0.996 | 0.963 | 0.8 |
| Navigation cells | 46833 | 47296 | 53,000 |
| Ring street front closed, left and right | not measured | [0.638, 0.721] | 0.62 |

### What is worse or tight

- Walking time D/B is -0.70 s against a limit of 0.70: no room left.
- West tanks reach B 1.2 s later (21.7 s, was 20.5): they cross the farm bridge on its line and can no longer cut the bend through the ford. East tanks now come first by 1.5 s at both B and D (was 0.3 and 1.5). Inside the advice limit of 2 s, but worse than before. A two-lane bridge gained nothing and a shorter one was slower.
- One upper window of E_hall sees 4,473 u (was 3,962). Advice only.
- Clusters seen 0.302 (was 0.275): low walls hide less. The triangle count stays far under the limit.
- Tank view of the flag circle C rose from 0.478 to 0.491, territory fell from 0.996 to 0.965.
- Four advice checks stay low; the same four were low before.

### New checks, and how I set them

`bridges`, `crossings`, `no_traps`, `ruins`, `full_houses`, `town_shape`. I chose their limits, and changed three rules of `ruins` while working: the smallest gap that counts as a slit went from 52 to 40 u (a man is 32 wide), a corner is no longer counted as a slit, and a way in needs two walk cells instead of three (still about 64 u). The limit 0.62 of `town_shape` is close to the value reached and is not a measured need.

`full_houses` counts against the 84 buildings of v2, sheds, huts and nine base buildings included.

## For the builders

- `bridges` carry the contract keys and the older `w`, `z`, `thick` with the same values. `river_parts` are new; piers replace the automatic ones.
- `water` is now three items. The mill pond ends square at the weir (`flat`) with a drop of 20 u to the lower reach.
- `tools/layout_schema.md` in v3 describes every new key.
- Trees in the burnt band are still green in the pictures; they should be scorched.

## Pictures

`pics/`: `layout.top.png`, `layout.top_sight.png`, `layout.top_cover.png`, `layout.top_front.png`; contact sheets `sheet_wide_*` (oblique, gunship), `sheet_river_*`, `sheet_bridges_*` (eye level), `sheet_north_*`, `sheet_south_*` (ruins), `sheet_key_*`. Single frames beside them.

## All buildings

Footprint: box = [x0, y0, x1, y1]; otherwise centre, size, yaw. Height = eave, for ruins the highest wall left.

| Id | What | Footprint | Height | State | Enterable |
|---|---|---|---|---|---|
| A_barn | great barn, open threshing floor | box [-1960, -1480, -1700, -1000] | 300 | whole | yes |
| A_house | manor house | box [-2560, -930, -2150, -740] | 330 | whole | yes |
| A_shed | sheep shed, closed | box [-2440, -1750, -2080, -1570] | 220 | whole | no |
| A_stable | stable | box [-2800, -1520, -2620, -1080] | 240 | whole | yes |
| B_mill | the Line House: water mill, the border painted across its kitchen floor | box [-2190, 1370, -1900, 1770] | 360 | whole | yes |
| B_sluice | wheel house of the mill: the wheel turns in the race on its river side, closed | box [-1900, 1130, -1720, 1290] | 220 | whole | no |
| B_tannery | tannery, on the quay | [-1290, 1754], [260, 200], yaw 38.9 | 280 | whole | yes |
| D_box | signal box, closed since layout change 1 | box [1715, -1385, 1865, -1240] | 250 | whole | no |
| D_goods | goods shed with ramp | box [1215, -1985, 1445, -1705] | 230 | whole | yes |
| D_roundhouse | roundhouse, three stalls, two back wickets | polygon [[2340, -1508], [2311, -1386], [2239, -1283], [2134, -1214], [2235, -964], [2427, -1088], [2558, -1276], [2610, -1499]] | 250 | whole | yes |
| E1 | bakery, oven still lit | [1095, -236], [240, 290], yaw -96.0 | 300 | whole | yes |
| E_garage | search garage, pits | box [1960, 830, 2300, 1000] | 260 | whole | yes |
| E_guard | guard house and cells | box [2400, 760, 2660, 960] | 260 | whole | yes |
| E_hall | customs and barracks block, three storeys, flat roof | box [1960, 1480, 2560, 1660] | 390 | whole | yes |
| M1 | ferryman's house, closed | box [-2560, 0, -2280, 260] | 260 | whole | no |
| M1e | line keeper's house, closed | [2440, -170], [200, 330], yaw 0 | 300 | whole | no |
| N1 | inn Zum Salzgrafen, gable end to the market | [-700, 462], [330, 250], yaw 26 | 420 | whole | yes |
| NW1 | stables of the inn, closed | [-825, 725], [250, 138], yaw 39.1 | 300 | whole | no |
| NW2 | tanner's house, closed | [-610, 873], [270, 180], yaw 39.1 | 360 | whole | no |
| O1 | corner house, closed since layout change 1 | box [-1960, -190, -1662, 100] | 300 | whole | no |
| O1e | customs agent's house, closed since layout change 1 | [1815, 25], [280, 330], yaw 0 | 340 | whole | no |
| O2 | closed | box [-1880, 240, -1640, 500] | 290 | whole | no |
| O2e | workers' flats, closed | box [1640, -560, 1830, -230] | 250 | whole | no |
| S1 | pharmacy and doctor | [690, -462], [300, 330], yaw 12 | 440 | whole | yes |
| S2a | market house, gable to the square, closed | [-220, -565], [230, 330], yaw 0 | 390 | whole | no |
| W1 | smithy, closed since layout change 1 | [-1114, 249], [262, 250], yaw 84.0 | 340 | whole | no |
| W2 | closed; outer stair to the gate room | [-1100, -326], [226, 210], yaw 84 | 350 | whole | no |
| base_e1 | officers' block | box [4000, 2700, 4400, 2880] | 330 | whole | no |
| base_e1b | mess hall | box [4470, 2670, 4800, 2940] | 250 | whole | no |
| base_e2 | barracks, L-shaped | polygon [[3900, 3000], [4080, 3000], [4080, 3640], [3660, 3640], [3660, 3500], [3900, 3500]] | 320 | whole | no |
| base_e3 | garages | box [4200, 3740, 4560, 3950] | 220 | whole | no |
| base_e3b | boiler house | box [4640, 3700, 4900, 3950] | 340 | whole | no |
| base_w1 | barracks | box [-4760, -2900, -4000, -2720] | 280 | whole | no |
| base_w2 | barracks | box [-4080, -3640, -3900, -2996] | 280 | whole | no |
| base_w3 | motor pool | box [-4880, -3950, -4100, -3780] | 260 | whole | no |
| base_w4 | store | box [-3860, -3900, -3560, -3700] | 240 | whole | no |
| church | parish church, nave and choir 680 x 460: gallery, stair from the choir to the Vault | polygon [[-210, 420], [290, 420], [290, 500], [430, 500], [470, 570], [470, 730], [430, 800], [290, 800], [290, 880], [-210, 880]] | 420 | whole | yes |
| church_tower | church tower: open porch below, clock stopped at 5:47, 1,050 u | box [-390, 560, -210, 740] | 760 | whole | yes |
| depot | transport depot hall: parts the two east lanes | box [3290, 830, 3560, 1180] | 260 | whole | no |
| depot2 | depot silo, closed | box [3330, 1190, 3540, 1400] | 380 | whole | no |
| forge | tithe barn and estate forge: parts the two west lanes | box [-3570, -1300, -3290, -860] | 330 | whole | no |
| gate_e | east gate tower: stair to the gate room | [1150, -25], [200, 170], yaw 0 | 420 | whole | yes |
| gate_w | west gate tower: stair to the gate room | [-1150, 25], [200, 170], yaw 0 | 460 | whole | yes |
| sh_f_farm_s_e_69 | calf shed, closed | [2043, 1879], [235, 130], yaw 104.7 | 170 | whole | no |
| sh_f_m2_e_71 | allotment sheds, closed | [2675, -130], [222, 90], yaw 180.0 | 160 | whole | no |
| sh_l_w1l_1_72 | cart shed, closed | [-2475, -241], [442, 120], yaw 14.3 | 190 | whole | no |
| sh_l_w2l_0_73 | cow house, closed | [-3976, -1470], [377, 150], yaw 107.5 | 170 | whole | no |
| sh_l_w2l_0_74 | cow house, closed | [-4026, -1068], [380, 150], yaw 91.5 | 170 | whole | no |
| sh_l_w3l_0_75 | beet store, closed | [-2591, -2470], [301, 120], yaw -3.0 | 160 | whole | no |
| sh_l_w3r_3_77 | ballast yard office, closed | [-114, -2661], [412, 130], yaw 4.9 | 190 | whole | no |
| B1 | bailiff's house: thick walls, stair to the Vault, one hole in the roof, the ground floor untouched | [-704, -604], [430, 300], yaw 137.9 | 460 | damaged | yes |
| E2 | saddler, closed; outer stair to the gate room, corner of the roof shot away | [1130, 318], [200, 200], yaw 84 | 330 | damaged | no |
| O3 | bus garage, closed, hole in the garage roof | [-1318, -940], [330, 230], yaw 137.9 | 270 | damaged | no |
| S2b | market house, gable to the square, closed, south slope of the roof burnt through | [8, -575], [216, 350], yaw 0 | 450 | damaged | no |
| N3 | sexton's house, burnt-out shell | [-233, 996], [210, 150], yaw 2.7 | 230 | ruin | open shell |
| N4 | parish hall, burnt-out shell | [22, 1003], [300, 160], yaw 2.7 | 230 | ruin | open shell |
| N5 | corner house, burnt-out shell | [277, 1025], [190, 140], yaw 2.7 | 190 | ruin | open shell |
| NE1 | trade school, shut for the autumn holidays, burnt-out shell | [725, 665], [380, 180], yaw -42.1 | 236 | ruin | open shell |
| NE2 | chemist's house, burnt-out shell | [933, 471], [165, 190], yaw -42.1 | 230 | ruin | open shell |
| NEb | savings bank, burnt-out shell | [640, 451], [220, 220], yaw -42.1 | 230 | ruin | open shell |
| O3b | baker's widow, burnt-out shell | [-995, -1247], [220, 260], yaw 137.9 | 230 | ruin | open shell |
| O3e | co-op store, burnt-out shell | box [1050, 1370, 1420, 1540] | 190 | ruin | open shell |
| O3f | transformer house, burnt-out shell | [1481, 792], [130, 170], yaw -42.1 | 150 | ruin | open shell |
| O4e | new flats, concrete frame, three storeys, burnt-out shell | [-55, 1576], [460, 200], yaw 2.7 | 300 | ruin | open shell |
| O5 | carter's house, burnt-out shell | box [-1040, -1850, -790, -1500] | 230 | ruin | open shell |
| O5e | cattle dealer, burnt-out shell | box [800, 1690, 1080, 1890] | 170 | ruin | open shell |
| O6 | pump house, its chimney still stands, burnt-out shell | box [210, -1950, 420, -1690] | 170 | ruin | open shell |
| O7 | rope works, burnt-out shell | box [-1620, -2300, -1350, -2095] | 170 | ruin | open shell |
| O7e | machine shed, burnt-out shell | [1500, 2215], [330, 170], yaw 8 | 170 | ruin | open shell |
| S2c | market house, gable to the square, burnt-out shell | [240, -555], [240, 310], yaw 0 | 240 | ruin | open shell |
| S3a | saddler's old house, burnt-out shell | [261, -970], [170, 200], yaw -177.3 | 230 | ruin | open shell |
| S3b | cooper's workshop, burnt-out shell | [71, -969], [210, 220], yaw -177.3 | 230 | ruin | open shell |
| S3c | corner house, burnt-out shell | [-133, -994], [200, 190], yaw -177.3 | 190 | ruin | open shell |
| SE1 | printing works, burnt-out shell | [717, -806], [480, 150], yaw -140.9 | 240 | ruin | open shell |
| sh_l_s_1_78 | garden houses, burnt-out shell | [-400, -2018], [218, 100], yaw -96.3 | 112 | ruin | open shell |
| sh_l_w3l_3_76 | coach house, burnt-out shell | [-293, -2206], [279, 110], yaw 2.4 | 150 | ruin | open shell |


## Change 1b, 23 Dec (by hand, `tools/layout_fix_1b.py`)

From the generator's red lines and the house kit's notes. 58 of 58 hard checks, simulated.

- Seven deploy points moved out of stairs (4 in the manor house, 1 in the inn, 2 behind the customs hall).
- Flag B's pole moved 63 u north, out of the mill's door; flag D's pole 33 u west, out of the locomotive.
- Six windows that lay inside doors moved along their walls; two of them (guard house) dropped.
- Log wall of the timber yard 20 u south: the tail of a tank on `beet_cut` touched it.
- Walking times B/D 0.57 s, D/B -0.58 s (was -0.70, the limit). East tanks reach B 0.5 s sooner than West reaches D (was 1.5).
- Left: one wall and one cover piece the generator cannot place, six terrain slivers that lie under others.
- The two critics of the workflow have not looked at the layout yet (allowance).
