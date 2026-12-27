# One mine: the design, and what was built

AI-generated (Claude) for skink52, 26 December 2026; built into the files on 27 December (section 0). **Computed and simulated: nothing is compiled, nothing was seen in CS2.** Drawing: `D:/work/trench_pt26/mine2/plan_top.jpg`; the same changes as data: `design.py` beside it.
British half (x > 0) and the middle; the German half is the mirror. Units: 1 u = 2.54 cm. Rooms as in `tools/mine_plan.py`.

**skink52's pile stands at the tunnel's north wall; they said yes on 27 December.** It is the wheelbarrow, two barrels and crates from the old landing. The stage of 24 December had carried it to (1200, -1654), which is now the middle of the rails (a rail went through a barrel).
In the source files it now stands about 100 u further north, at the north wall of the outer haulage way, round (1090, -1570) and mirrored, and a tub of pit props stands on the line as cover. It is only in the files, nothing is deployed.
To undo it: `TW_MINE_PILE=0` (or `PILE_NORTH` in `tools/mine_plan.py`) puts it back on the rails; `check_mine.py` then calls it a fault. Nothing else of yours moves.
The five pieces stand to each other as you had them. One change: the barrel with the timber top (`barrel_03_a`) and the crate on it are 6.3 lower, they hung over the floor in your map too.

## 0. As built, 27 December 2026
Sources: `tools/mine_plan.py`, `mine_mesh.py`, `mine_geo.py`, `mine_dress.py`, `build_mine.py`, `build_mine_kit.py`, `patch_mine.py` (chain stage `9w_mine`), `mine_view.py`, `check_mine.py`. Models in `out/step45/addon`, list for the deploy
`out/step45/deploy_files.txt` (`python tools/build_mine.py --list`). Trial map: `out/mine2/trial.vmap`, made from a copy of the stage's input.

| skink52's note | Now |
|---|---|
| The railway makes no sense, it should run from side to side, there before the war | One line from dugout to dugout, gauge 22, radius 160, with a siding, points and a stop block on each half. Tubs stand on it. At x 0 a barricade of bags and props lies across it; both ends run in under it |
| Old mine, war mine | Two ages of timber: round grey props in the hall and the inner ways, fresh sawn timber in what the war dug, both mixed where a side repaired the old way. Oil lamps, date boards 1887 to 1912, two Dutch boards, a tally board in the old part |
| Turntables are low quality | New model: round plate with a worn chequered deck, rails let in and cut to fit, ring rail, pivot, bolts, locking lever; 74 across, 4 LODs. Its hull is a flat cone 5 high, so nobody trips. Two in the hall: under the barricade, and at the foot of the shaft |
| Beds, tables, stretchers can be walked through | Solid, and so are cases, barrels, spoil heaps, log stacks (hulls in the models; the mended `rk_*` and `tl_tools` in `out/props/addon` must be staged too) |
| Rifles and tools lean out from the wall | Mended models, and what leans is mirrored by turning on the German half |
| Bag piles with invisible faces | `mine_bags` and the walls are closed all round |
| Awkward at (-1144, -1337), both sides | The two posts beside the charge stand in the low walls now: 45 and 53 free |
| (-961, -1465): peek hole, or close it | Open, with a peek hole on both halves: 55 behind the wall, a half curtain in the door behind it |
| Walkways need more thought | `ways()` in `check_mine.py`: every gap from 20 to 40 is a fault unless listed with its reason, and a body 40 wide walks through every opened way |

**Different from the design below:**
- A **third screen** in the inner way, (812..836, -1488..-1445). Without it one saw 1555 u, from the hall through the bend and the outer way up the incline; the design's figure (1000) missed that line.
- A second plate at the shaft's foot, (0, -1559), at the end of the stub: the one at y -1408 lies nearly all under the barricade and the tubs.
- The tub of props stands at (1240, -1632) on both halves, with a stack of old sleepers in the slit behind it.
- The spoil heap of the bend is left out (the bots' standing place is there), the one of the outer way is at (1154, -1549), the hall's at (150, -1345).
- The rails meet at the height of the rail at the foot and head of the incline (biggest step in the line 0.06 u); the level pieces are 1.2 u shorter and longer for it.
- Crumbs of clay at (576, -1808), (1280, -1712) and (1504, -1712) are left out: they lay in a room's mouth and showed their open back.

**Second round, 27 December (after a review that did not pass):**

| Found | Now |
|---|---|
| The pile on the rails | at the north wall, see the top; anything of skink52's on the line is a fault in `check_mine.py` |
| A WAY OUT board hung in mid air in T2, at face height, on each half | HAULAGE WAY on the lintel over the way down, 95 over the floor; WAY OUT on the wall opposite |
| Lamps floated up to 19 u under the roof | hung by the room's own height (`HANG` in `mine_dress.py`), bulbs on a longer flex (`mine_bulb_mid`) |
| The boards at the charge told both sides the wrong thing once a charge was laid | LIVE CHARGE / KEEP OUT and SPRENGLADUNG / LEBENSGEFAHR! |
| On 1887, 1891 and 1898 an 8 read as a 5 | painted again |
| The slit between pump and post looked like a way | a barrel with a bucket on it stands there |
| One walked through the straw beds | a clip 9 high: one steps on them |
| The leaning stretchers stood in a post of the dugout (the checker looked at two corners only) | (2198.1, -1534.7), the pole on the post; `check_props.py` now looks along a long edge |
| A post stood before the board at the charge, narrower things before four other boards | moved to where nothing stands before them |
| The bots' south way out scraped a door post (15.0 from its middle to the hull, a man needs 16) | x 1260 here (17.3), and since the third round in `src/modules/00_config.js` too: `check_mine.py` finds both the same |

New in `check_mine.py` (`hangs()`): boards need a wall or beam behind them and nothing before them, lamps a roof within 5 u, furniture must be solid, and a slit open to the eye but shut to a man is a fault. On the first round's map it finds the boards, lamps, beds and the slit.

**Third round, 27 December (after the second review):**

| Found | Now |
|---|---|
| The pile stood in the north wall: the tools had guessed a barrel at 26 x 44, it is 35 x 48. On each half a barrel and a crate went through boards, clay and a post | `STOCK` in `mine_plan.py` has the real sizes, and the checks and pictures use the real shapes, read off the installed game (`stock()`; they stay in `out/step45/stock`, never in the repository). The pile stands 23 (British) and 26 (German) further south and 16 and 8 nearer the bend: clear of clay, post and a passing tub (`PILE`) |
| `barrel_03_a` and its crate hung 6.3 over the floor (in the live map too) | on the floor |
| The boards of a ramp's wall stood out into the next room at its foot, 24 to 38 u, at body and head height, in six places (in the live map too) | the lining ends short of a ramp's low end by what a panel leans (`lining()`) |
| Those boards covered WAY OUT / AUSGANG in the foot drive, and the board hung 6 u past the end of its wall | the board hangs over the mouth of the ramp it means, 95 over the floor |
| Large C in Horchposten, Obere Strecke, Nach London | the broken script has a small c (`build_mine_kit.py`); a letter missing in a face now stops the build |
| The bucket at the pump stood on the barrel's bung | on the head, round the bung |
| Found by the new check: a post through a bunk (2190, -1640) and through two cases of ammunition in the high drive, one in a bucket, the stretcher 2.8 over its two boxes | moved clear of the posts; the table group of the dugout 6 west, so that the way past the stove stays 40 wide; the stretcher lies on the boxes |

New in `check_mine.py` (`sits()`): lining with no clay behind it, a piece whose skin is behind the clay, a post or board more than 2.5 deep in a piece, a piece more than 2 over what is under it. `hangs()` looks at a board to the edges of its text, and at both its ends.

**The charge.** The room has every entity `src/modules/81_mine.js` looks for ([CONTRACT.md](CONTRACT.md) "The mines: the charge"). The charge, its exploder, some bags, a helmet and the bulb go with the blast; three heaps of broken timber and earth come,
never solid, never across a door.

**Measured on the trial map** (`mine_survey.py`, `check_mine.py`):

| | Live map | Built |
|---|---|---|
| Gaps from 20 to 40 at body height | 32 | 3, each listed with its reason in `mine_plan.GAPS_OK`: twice a bench 18 high fills it, once inside the winch |
| Narrowest opened way (the biggest upright box that passes) | 16 to 32 at the charge, its low walls, the pump and the wall of the bend | 44 |
| Body 40 wide from sap B to every room of the lower level, both charge rooms by both doors | yes | yes |
| Longest view, standing eye to standing man | 1240 | 1000, and 1230 through the peek holes |
| Views over 800 / over 600 | 0.20 / 0.89 % | 0.09 / 0.93 % |
| Rail pieces: biggest step between two ends; tubs off the rail | 0.25 at the joints, up to 0.9 over the rail, two tubs beside the line | 0.06; every wheel on the rail |
| Triangles, everything near / everything far (props of the mine, whole) | 2,104,947 / 1,436,312 | 2,211,079 / 1,435,816 (+5.0 % near) |
| Triangles of the mine's walls | 66,240 | 66,178 |
| Props | 1,099 | 1,090 |


Run times from mouth to hall, bomb store and charge rooms are within 0.4 s of the old ones on both halves.

## 1. What it was
The clay mine of a small tile works, begun in 1887. The good blue clay lay under a band of green sand, so the works followed it below ground instead of digging a pit. (Invented: clay was mostly dug in open pits there. No real works, no real names.)
One haulage line went through from end to end. An incline at each end brought the tubs up; heavy things went by the shaft in the middle, with a hoist and a pump. The war shut both ends. Each side then dug its own saps, dugout and charge room and broke into the old line from behind. They met in the hall.

| Zone | Rooms | Timber, lamps, signs |
|---|---|---|
| Old, abs(x) under 848, and the old upper drive | H, Hs, L1a, V, Q, U2b, the balcony | grey round pit props, worn sleepers, old oil lamps, no army signs, no electric cable |
| Old, repaired by its side | K, L1b, W | old sets, every second one replaced with fresh sawn timber; bulbs, cable, signs of that side |
| Dug in the war | E1, E2, T2, R2, D, F, C, Cs, Cn, S, U2a, L3, J, LP, B0, Hn, Z | fresh sawn timber only; as today |

**Old things that tell it:**
- Date boards, cut numerals only, on a cap over the way: hall 1887; British side 1891 (x 330), 1898 (x 840), 1909 (x 1560); German side 1893, 1901, 1912.
- A tally board beside the hoist: rows of strokes by month, the last row "OCT 14" half filled.
- Two faded boards in Dutch of the time: PAS OP WAGENS (mind the tubs), NIET ROOKEN (no smoking).
- Pump, hoist and winch stay where they are, greyer and rustier.

## 2. The line
Gauge 22 (56 cm, as now). Smallest radius 160 u (4.1 m); a tub has 38 u between its axles and swings out 1.1 u there. No turning plate except the old one at the shaft, now mostly under the tubs of the barricade.

| Part | Centre line |
|---|---|
| Hall and inner way | straight, y -1408, x 0 to 783.4 |
| Bend in K | right turn round (783.4, -1568) by 72.54 degrees to (936, -1520); left turn round (1088.6, -1472) to (1088.6, -1632). R 160 |
| Outer way | straight, y -1632, x 1088.6 to 1568 |
| Incline W | y -1632, (1568, z -392) to (1856, z -264), 23.96 degrees |
| Dugout | y -1632, x 1856 to 1920; it ends under the sandbag wall that stands there |
| Siding | points at (1088.6, -1632), straight west along y -1632 to the stop block at x 864 |
| Stub to the hoist | from the plate at (0, -1408) south along x 0 to y -1597 |

Why y -1632 and not -1600: it is the middle of the incline, so no second bend, and a standing tub leaves one way 82 wide instead of two of 49.

**Tubs** (all on the rails, rail top 5.7 over the floor):

| Tub | Place | Job |
|---|---|---|
| Two in the middle | (53, -1408) and (-53, -1408) | jammed against the barricade on the old plate |
| Clay tub | (660, -1408) | cover in the inner way, 49 free on both sides |
| Clay tub | (918, -1632) | in the siding, against the stop block |
| Tub of pit props, 80 high | (1240, -1632) | cover and break in the outer way, 82 free on the north side |
| Tub on its side | (110, -1579) | tipped off the end of the stub |

## 3. The front
**Barricade** at x 0: sandbags and pit props over the rails, 28 thick, y -1544 to -1328 (216 long), 80 high, flush to the north wall. The rails go in under it on both sides and the tubs stand jammed against it.
- **Peek hole** at y -1356, 16 wide, 44 to 68 over the floor: standing eye (64) and crouched eye (46) both look through. One stands in the 49 wide corner between tub and wall. One sees the other half of the hall, the enemy's north door and the mouth of his inner way.
- **Ways past it:** 52 between barricade and hoist stage (70 at body height, the stage is an 8 u step), 52 between hoist and pump, under the balcony, over the balcony, and the listening gallery. A man who climbs on a tub gets over the top, in full lamp light.
- Out: the two sandbag screens at (+-200, -1408) (they stood on the rails) and the low wall at (0, -1500).

**Views.** Longest straight view on the lower level, standing eye to standing man, computed with ramps counted as level:

| | Live map | New plan |
|---|---|---|
| Longest | 1240, open, across the front | 1000 open; 1290 through the 16 u peek hole |
| Share of views over 800 | 0.20 % | 0.12 % |
| Share of views over 600 | 0.89 % | 1.04 % |

What breaks them: the barricade, the bend in K, the screens in the inner way and deeper bag stacks in the listening gallery.
**These were the design's own figures; the built layout is measured in section 0.**

## 4. The walkways
Found with a slab test at body height (18.5 to 71 u over the floor) on the live hulls and clips, both halves, both levels. Width = the biggest upright box that passes, because CS2 moves a man as a 32 u box.

**Two causes behind skink52's places:**
1. **Charge stack, (-1144, -1337):** the two middle posts of the room stand 28 u from the stack's corners, at (1120, -1346) and (1280, -1246). A man needs 32. The logs there are not solid and are not to blame.
2. **(-961, -1465):** behind that sandbag wall is a real third door of the charge room, 96 wide (x 1024, y -1424 to -1328). Between wall and log pile are only 16 u.

**Decision for the wall at (948, -1392): OPEN, with a peek hole.** The log pile goes, the wall keeps its 128 length. Behind it are then 55 clear.
- **For the defender:** he stands at the hole in his own doorway, the stack behind him, and holds the whole inner way. He can leave to either side. Closed up, the same post would be a dead end where one grenade settles it.
- **For the flow:** the attacker gets a direct door, but only by passing the hole. The defenders come in by the south and north doors as before. Closed, both sides would use the same two doors.
- **Peek hole:** y -1400, 16 wide, 44 to 68 over the floor, wall 24 thick. One sees down the inner way, over the tub at x 660 (its top is at 51) and between the two screens, to the barricade 948 u away.
- **Half a gas curtain** in the door behind (x 1024, y -1424 to -1380, not solid), or one could shoot through the hole deep into the charge room.

### Every gap from 12 to 60, British half
"Leave" = already 40 or more. The German half has the same places within 10 u, unless noted.

| Place | Width | Between | Decision |
|---|---|---|---|
| **Hall** | | | |
| (43, -1802) | 12.5 | pump, balcony post | leave: a slit, reads as closed |
| (76, -1720) | 27 | low wall, pump | OPEN 61: low wall to (172, -1708) |
| (190, -1714), (204, -1686), (214, -1689) | 8, 35, 27 | low wall, post, stairs | CLOSED: the moved wall is built round the post, flush to the stairs |
| (206, -1567) | 30 | tipped tub, stairs | OPEN 45: tub to (110, -1579) |
| (214, -1550) | 15 | post, stairs | leave: a slit beside a post |
| (208, -1336) and south end | 16 | screen, north wall | OPEN: screen goes |
| (315, -1819), (318, -1822), (319, -1835), (305, -1915) | 22, 16, 37, 24 | barrels, log pile, wall | CLOSED: barrels to (300, -1821), (278, -1820), logs to (279, -1900); 43 between them |
| (165, -1812), (297, -1901), (319, -1901) | 57, 52, 52 | posts, barrel, wall | leave / gone with the move |
| **Inner way L1a** | | | |
| (538, -1454), (542, -1458), (559, -1363), (635, -1362), (642, -1454) | 48 to 59 | tub, walls | OPEN 49 on both sides: tub to (660, -1408), away from the way up from V |
| (635, -1446) | step | case at (644, -1474), 15 high | case out of the way, to (545, -1345) against the screen |
| **K** | | | |
| (960, -1464) | 16 | screen, log pile | OPEN 55, see above |
| (987, -1456) | 56 | screen, east wall | leave |
| **Charge room C** | | | |
| (1139, -1336), (1261, -1256) | 28 | posts, charge | OPEN 45 and 53: posts into the low walls |
| (1111, -1318), (1293, -1274) | 45 | posts, low walls | gone with the posts |
| (1130, -1260), (1274, -1332) | 45, 53 | charge, low walls | leave |
| (1077, -1193), (1107, -1188) | 14, 23 | low wall, crates, wall | OPEN 43: low wall 20 south, crates to (1053, -1403) |
| (1326, -1408), (1330, -1404) | 32, 23 | low wall, south wall | OPEN 43: low wall 20 north |
| (1331, -1284), (1312, -1241), (1352, -1203) | 24, 54, 51 | table, low wall, post, wall | OPEN 53: table to (1352, -1201), flush to the wall |
| (1059, -1200), (1271, -1412), (1345, -1296) | 51, 59, 43 | low walls, walls | leave |
| **Outer way L1b** | | | |
| (1158, -1655), (1163, -1633), (1248, -1665) | 21, 24, 13 | screen, skink52's pile, wall | OPEN: screen goes, pile to the north wall |
| (1412, -1579), (1420, -1554), (1528, -1550), (1532, -1554), (1539, -1577), (1544, -1584), (1546, -1648) | 40 to 59 | tub at (1480, -1600), walls, screen | OPEN 58 or more: tub goes to the siding |
| (1425, -1638) | 33 | cases, tub | OPEN: cases to (1338, -1541), against the screen |
| **Listening gallery** | | | |
| (782, -1082), (1062, -1046), (1242, -1082) | 59 | bag stacks, wall | 47: the stacks become 56 deep and break the 1035 u view |
| (160, -1158), (378, -1194), (+-23, -1231) | 59, 59, 48 | bags, roof fall, walls | leave |
| **Dugout D** | | | |
| (1974, -1648), (2037, -1650), (2029, -1642 German) | 37, 40, 23 | brazier, sandbags, bench | OPEN 83: brazier to (2119, -1656), against the bench |
| (2030, -1591) | step | box, post | box to (2186, -1588), against the bunk |
| (1885, -1504), (1896, -1526), (1909, -1575) | 41, 38, 46 | barrel, bunk, wall | CLOSED: barrel to (1884, -1492), sacks to (1880, -1556) |
| (2163, -1817), (2195, -1817) | 28 | medical crates, boxes | CLOSED: see the list in 5 |
| (2007, -1536), (2037, -1536), (2021, -1778), (2047, -1715), (2047, -1601) | 52 to 58 | posts, bunks, table | leave |
| **Upper drive and store** | | | |
| (59, -1906), (543, -1846), (757, -1898) | 43, 59, 59 | winch, screens, walls | leave |
| (52, -1867), (-46, -1825) | 12, 24 | inside the winch; winch and rail | leave: inside the machine |
| (934, -1755), (1073, -1879) | 56, 51 | crates, shelf, bombs | leave |
| (1211, -1712) | 9 | barrel, wall | CLOSED: barrel to (1202, -1715) |

New closed places that come with the plan: behind the siding tub and the tub of props (18 to the wall, filled with a low stack of old sleepers), and the corner at (1510, -1525) where bag stack and log pile meet.
After the changes (computed): four kinds of place under 40 are left, all shut or inside furniture: the low wall's end at the stairs, the hall barrels, the bench between brazier and table, the winch. A box 44 wide reaches every room from sap B to the enemy's dugout.

## 5. Change list for the builder (done; differences in section 0)
### `tools/mine_plan.py`
`COVER`:
- **Out:** `screen` (708..732) L1a, (436..460) L1a, (124..148 past 1000) L1b, (188..212) H; `timber` (960..1008) K; `truck` (1444..1516) L1b. `MIDC`: `low` (-48..48).
- **Moved:**
```
('screen', 436, -1488, 460, -1432, 76, 'L1a'), ('screen', 500, -1386, 524, -1328, 76, 'L1a'),      # sides swapped, 46 wide for a tub between them
('hole', 936, -1456, 960, -1328, 76, 'K'),                                                         # peek hole at y -1400
('timber', 1507, -1593, 1559, -1529, 56, 'L1b'),
('low', 1084, -1316, 1108, -1220, 50, 'C'), ('low', 1300, -1372, 1324, -1276, 50, 'C'),
('bags', 1484, -1522, 1536, -1458, 74, 'F'),
('bags', 1240, -1064, 1304, -1008, 74, 'L3'), ('bags', 1000, -1120, 1064, -1064, 74, 'L3'), ('bags', 780, -1064, 844, -1008, 74, 'L3'),
('truck', 624, -1430, 696, -1386, 46, 'L1a'), ('truck', 882, -1654, 954, -1610, 46, 'K'), ('truck_props', 1204, -1654, 1276, -1610, 80, 'L1b'), ('truck', 17, -1430, 89, -1386, 46, 'H'),
('tipped', 74, -1612, 146, -1562, 40, 'H'), ('low', 124, -1720, 220, -1696, 50, 'H'),
MIDC: ('barricade', -14, -1544, 14, -1328, 80, 'H')                                                # peek hole at y -1356
```
- `mine_dress.py` must learn the kinds `hole`, `truck_props`, `barricade` (`KIND`), and stretch `bags` over 52 deep too (now only under 50).
- **New:** `RAILS` (the table in 2), `PEEKS = [(948, -1400, 16, 44, 68), (0, -1356, 16, 44, 68)]`, `OLD`/`MIXED` room lists.
- `LAMPS`: every light keeps its place, lumens and range. The bulbs of L1a (668, 400) and H ((208, -1664), (0, -1420)) become kind `old`: another lamp model, colour '255 200 140'. `(0, -1420)` hangs right over the barricade: check that it lights both sides. `SHADOWED` goes by place; `SHADOW_ALSO` by kind.
- `ROUTES['haulage way']` from the foot drive on: (1450, -1500), (1445, -1560), (1400, -1628), (1330, -1632), (1290, -1570), (1170, -1600), (1060, -1600), (930, -1530), (885, -1440), (740, -1430), (600, -1452), (480, -1409), (380, -1400), (250, -1440), (130, -1500), (0, -1570).

### `tools/mine_mesh.py`
- Floor noise to 0 within 26 u of the rails' centre line, back to full at 48. Today every piece sits on its own bumps (the hall has 2.6 u): rails step at the joints and wheels hang.

### `tools/mine_dress.py`
- Rails from `P.RAILS`, no `dz` for rails, tubs and points: z = floor (tubs + 5.7). Out: all `mine_rail_*`, all four `mine_turnplate`.

| Piece | Places (x, y), yaw, scale along |
|---|---|
| `mine_rail_128` | x 96.45 + 124.9 k (k 0 to 5), y -1408, .976; x 1148.5, 1268.4, 1388.2, 1508.1, y -1632, .936; siding (933, -1632), .953; stub (0, -1534), yaw 90 |
| `mine_rail_128`, incline | (1625.6, -1632, -366.4), (1740.8, -1632, -315.2), pitch -23.96, .985 |
| `mine_rail_64` | (1827.2, -1632, -276.8), pitch -23.96, .985; (1888, -1632, -264) |
| `mine_rail_curve_r` | (783.4, -1408) yaw 0; (878.05, -1439) yaw -36.27; (993.95, -1601) yaw 143.73. German half: `_l`, mirrored |
| `mine_points_r` | (1088.6, -1632) yaw 180. German half: `_l` |
| `mine_turnplate` | (0, -1408), once |
| `mine_stop` | (864, -1632) |
| `mine_fill_88` | (916, -1662), (1240, -1662) |
| `mine_curtain_half` | (1024, -1402) |

- **Moved:** the furniture named in 4. Also: helmet with its crates; exploder, candle and phone with the table (y +49); medical crates to (2180, -1824), (2146, -1825), top one (2176, -1825); stretcher and its two boxes 12 south; tins to (2118, -1632).
- **Out of the rails' way:** `mine_spoil` (1064, -1668) to (1165, -1548), (878, -1670) to (872, -1560), (356, -1346) stays; bucket (1388, -1662) to (1396, -1536); barrel (1090, -1534) to (1049, -1540); planks (1056, -1410) in C to (1200, -1412). Dropped: barrel (1008, -1664), wire reels (1292, -1668), (992, -1346) and (1336, -1184).
- **Army signs out of the old part:** `haul` (315, -1492) to the K end (1019.5, -1470), `mid` (360, -1812.5) to (900, -1812.5), `high` (532, -1720) dropped. Cable in L1a and U2b dropped; the old pipe stays.
- **Age:** sets, lining and frames of old rooms take the `_old` models, in K, L1b and W every second one; war rooms the sawn ones.

### `tools/build_mine.py`, `tools/build_mine_kit.py`
| Model | Size (x, y, z) | Notes |
|---|---|---|
| `mine_barricade` | 28 x 216 x 80 | bags and props over the rails, plank box round the hole. Four hulls: beside, beside, under and over the hole. No back faces: seen from both sides |
| `mine_screen_hole` | 128 x 26 x 76 | hole 8 u off the middle toward local -x. Same four hulls |
| `mine_truck_props` | 86 x 43 x 74 | tub frame with pit props, chained; hull 78 x 42 |
| `mine_rail_curve_r`, `_l` | R 160, 36.27 degrees, 101.3 long | start at the origin, heading +x |
| `mine_points_r`, `_l` | 94.65 long | long common sleepers, frog, switch rails, hand lever |
| `mine_rail_128`, `_64` | as now | worn: split and sunken sleepers, clay between, polished rail heads |
| `mine_stop` | 16 x 40 x 24 | two sleepers on end, a beam across; hull |
| `mine_fill_88` | 88 x 18 x 30 | old sleepers in a stack; hull |
| `mine_curtain_half` | 6 x 44 x 93 | hessian, from `curtain()`, untied; not solid |
| `mine_set_*_old`, `mine_lag_*_old` | as now | round, grey, split; needs one material `tw_mine_wood_old` |
| `mine_set_*` for war rooms | as now | sawn square, pale; needs `tw_mine_wood_new` |
| `mine_lamp_old` | 8 x 8 x 14 | oil lamp on a hook |
| `mine_old_date_*`, `_tally`, `_sign_a`, `_b` | 30 x 2 x 10 (tally 36 x 24) | faded paint, `signs()` |

`mine_frame_c` (`FRAMES['C']`): lines (1033, 1096, 1200, 1312, 1367), posts (1096, -1268) and (1312, -1324), each inside a low wall.

### `tools/patch_mine.py`
- skink52's pile, for the landing position o: x = s * 3132 - o.x, y = -2886 - o.y, z = o.z - 132, yaw + 180 (now x - s * 820, y - 314). It ends at x 1064 to 1143, y -1586 to -1515.
- Nav seeds, clips, probes, soundscapes, entrances, script positions (`CHARGE_ROOM`, `POST`, `STORE`, `AID`): unchanged.

### Checks
| Check | Proves |
|---|---|
| `necks()` of `D:/work/trench_pt26/mine2/gapscan.py` into `check_mine.py`, with the few allowed slits by place | no gap from 17 to 40, both halves, on the patched map. Must run **after** the `rk_*` models have hulls |
| `sight.py plan` and `plan shut` on the patched map | nothing over 1000 but through the two holes |
| new: along `RAILS` every 8 u a tub's box (43 wide, 50 high) | nothing on the line but the tubs, the barricade, the dugout wall; joints under .3 u |
| new: per tub, lowest wheel point to rail top | wheels on the rails, under .5 u |
| new: a ray from eye 64 and 46 through both holes | the holes are open in the hulls too |
| `check_mine.py` as now, `patch_guard.py --strict` | routes, lamps, floating props; no edit of skink52's lost |

## 6. Not checked
- Nothing in CS2, nothing compiled, no nav mesh. Bots at the bend, in the 55 u doorway and round the barricade are open.
- The pictures were drawn on the processor (no shadows, no bounced light). The lamps and their colour have to be seen in the game.
- Walls are the plan's rooms and the clips, not the bumps of the clay. Props on the ramps are cut at one height each.
- What is under 18 over the floor (planks, small bag heaps, the plate) is not in the gap test: one steps over it.
- Clay mines, old Dutch spelling and rail radii are from general knowledge, not looked up.
