# mg_coldfront: design review, what was found and what was done

AI-generated (Claude) for skink52, 22 Dec 2026. Four reviewers attacked the first design (rules, performance, buildability, look). The lead designer checked every finding, repaired [DESIGN.md](DESIGN.md),
[`../data/layout_blockout.json`](../data/layout_blockout.json) and the pictures, and ran the layout tool again.

**Result, simulated: 52 of 52 hard checks, 14 of 18 advice checks, no row uneven between the sides.** The first design had 29 of 30, but 22 checks did not exist then; most of them would have failed.
Nothing here was seen in CS2. "Map" below = changed in the layout file. "Text" = changed in DESIGN.md. "Script" = asked for in the [work order](#work-order-for-the-script), not done yet. "Tool" = a check now exists for it.

Verdicts: **right** (repaired as asked), **partly** (repaired another way, reason given), **open** (right, but the aim is not reached).

## Rejected or changed suggestions, first

| # | Suggestion | Why not | Instead |
|---|---|---|---|
| 2 | screens so that no enemy tank sees the pads | every screen tried closed the base gate or a tank lane; the longest line is still 5,254 u | a fresh tank cannot be hurt until it moved 300 u or 10 s have passed |
| 4 | cut the 25 mm to stop gunship farming | wrong gun: of 132 kills in one 64-player round, 14 came from the 25 mm, 48 from the 40 and 70 from the 105 | all three guns are cut, the 105 and the 40 most |
| 13 | main lamp at z 1,290 on the church | the AA guns need open sky above 25 degrees, so the church is now 1,050 u high; there is no wall at 1,290 | lamp at z 1,000 with four faces, plus 14 others |
| 28, 37 | move Shaft I to (3700, -4300) | that is only 3,361 u from the old cone's centre and still inside its radius of 3,900 | the cone went out to (8400, -7400); the shafts stand at (4350, -3150) and (5150, -2550) |
| 1 | longer tank respawn is enough for small games | it brings tank shells from 45 to 30 % of kills, not under 25 | rule set taken over; next step is no tank under 12 players |

No finding was wrong as a whole.

## Group 1: rules

| # | Finding | Verdict | What was done |
|---|---|---|---|
| 1 | rounds with 10 players never end; tank shells 42 to 45 % of kills | **open** | Small-game rules under 20 players (text, script). Simulated: 10 players 16:26 middle (was 30:00), 16 players 13:52. Shells 30 % and 21 %. The balance test must run 10, 16, 32 and 64 |
| 2 | kill zone is a 700 u disc; 102 places outside it, 17 see spawns; pads outside it | right, screen rejected | Map: zone = base polygon with pads and repair pad, plus a disc outside each gap. Tool `kill_zone`: 0 places outside it see a spawn, inside the walls or out. Script: read the polygon; pad rule |
| 3 | the gunship seat rewards hiding | right | Text, script: one token a capture, most time in the circle, none for a neutral flag or before 3:00, 90 s life, visible queue, one sortie a player while others wait |
| 4 | 25 to 28 kills a sortie | **open** | Kill aim 4 to 8 in the design and the test; no streak from the seat; leaving ends token and streak; event `gunkill`. Hard cut simulated at 9 a sortie in two rounds, but then all 8 gunships were shot down (aim 35 to 45 %) |
| 5 | no deploy points at flags | right | Map: 8 a side and flag in two groups, hidden from all tank ground and both AA guns, at most 20 % of the lap in view, nearest flag is their own. Weak: B and D 412 to 676 u outside the circle; at E both sides use the guard house |
| 6 | AA guns farm B and D | right | Lowest elevation +10 degrees. Tool `aa_flags`: 0 % of all five circles |
| 7 | one man freezes a flag | right | Text, script: attackers minus defenders, at most 4; stops only when equal; deploying closes when enemies equal or outnumber the owners, or near the group |
| 8 | leader bonus in the wave timer against DECISIONS | right | Text: gone. Script: `HOLD_BONUS` 0. The limit "winner ends with under half its tickets in 90 % of rounds" is in section 7. Not yet simulated with enough rounds |
| 9 | tanks can be parked and hogged | right | Text, script: seat freed after 40 s in the own base at full health or 60 s idle; 90 s pause; two losses in a row = wait |

## Group 2: performance and light

| # | Finding | Verdict | What was done |
|---|---|---|---|
| 10 | navigation 14,400 to 32,600 areas against a stop of 8,000 | right | Map: `nav` lists what is allowed. Tool `nav_cells`: 46,833 of 53,000 cells, about 7,000 areas at monsoon's density. Over the aim of 5,000. Own compile step in section 13 |
| 11 | fog hides the mountain and the gunship | right | New fog values, own fog in the 3D sky. Tool `fog_6500`: 25 % (limit 50). Pictures now drawn with the planned sky and fog |
| 12 | map box not settled | right | Map: `shell` 11,200 x 9,200 x 4,300 u, wing tips 923 u inside, crash places at least 900 u from the sides. Outside ground has its own budget line |
| 13 | lamps inside solids or off the map, unknown to the script | partly | Map: 15 lamps in free places. Tool `lamps_seen`: 81 % of open ground, all five flags. Script: amber and red. Height on the church: see above |
| 14 | gunship cost counted too low | right | Tool: distance models by lens angle, no floor, 3D sky added. Zoom worst 1.40 and 1.43 M, close to the 1.5 M aim. `DOWN_MIN` in the work order |
| 15 | vis measured from points, not cells | right | Tool `cluster_vis`: 1.37 M average, 1.51 M worst; worst list by triangles; 1.05 M marked as allowance. Hint plan in section 13. The share (28 %) is over the advice limit of 25 % |
| 16 | no lightmap or compile plan | right | Text: table in section 13; `light.lightmap` in the layout |

## Group 3: can it be built

| # | Finding | Verdict | What was done |
|---|---|---|---|
| 17 | build order without times, owners, minimum version | right | Text: UTC timetable, version 1 list, cut on 24 Dec 12:00, last compile 25 Dec 15:00. Says plainly that the generator does not exist. The note "no CS2 before skink52 says yes" is out of date: allowed on screen until 05:00 UTC on 23 Dec |
| 18 | rail bank impossible | right | Map: solid bank 64 u, three road ramps, stock on its top. Tool `rail_line` |
| 19 | keys missing, no converter | right | Map: all keys added. Text: export task `tools/layout_export.py` in the timetable. The task itself is not done |
| 20 | no containment plan | right | Map: 26 `edge` stretches with reason and clips. Tool `closed_edge`. Climb test in section 5 |
| 21 | interiors not drawn | right | Map: stairs fitted into each open house with an upper floor, gate rooms with two exits, Vault as a polygon with two stairs. Tools `stairs`, `gate_rooms` |
| 22 | storm drain mouths | right | Map: `portals`, 290 x 96 u, 48 u curb, sheet roof |
| 23 | solids inside solids | right | Map: repaired. Tools `solid_overlap`, `gap_clear`: 0 |
| 24 | blocked door at O1 | right | Map: repaired. Tool `door_clear`: 0 of all doors |
| 25 | church door opens into the tower | right | Map: tower is an open porch to the nave |
| 26 | foot routes through wagons and cover | right | Map: repaired. Tool `foot_walkable`: 0 points |
| 27 | salt bridge headroom | right | Map: one main arch 200 u wide, blind flood arches, piers at 100 u |
| 28 | headframes inside the salt cone | partly | see above |
| 29 | rack inside a cover piece | right | Map: repaired, racks have a yaw. Tool `points_free`: 0 |

## Group 4: look

| # | Finding | Verdict | What was done |
|---|---|---|---|
| 30 | the map is one half drawn twice | right | Map: E is a road checkpoint on a 340 u slab road, new masses in the east, different bases. Tool `twins`: 12 % of buildings (was 92 %). Side times still within 0.68 s |
| 31 | white mountain vanishes in the sky | right | Dark cloud bank behind it, weaker fog, benches and gullies. Tool `landmark_value`: 32 steps. Rendered from both places. The check compares colours only |
| 32 | old town is not a town | right | Map: 37 houses in turned rows, S2 and N2 split, church 680 x 460 with tower on the bridge axis, town hall faces the market. The church is shorter than suggested (900 u did not fit between ring and market) |
| 33 | 97 walls of the same height | right | Map: 124 u walls from 46,000 to 15,964 u (-65 %), replaced by sheds, clamps, dyke, slab walls. Tool `wall_same`, `repeats` |
| 34 | railway stock does not fit | right | Own works locomotive and salt tubs; coaches and wagons at stock size. Tool `vehicles` |
| 35 | soldiers not readable | right | New coat colours, darker sett and grass. Tool `uniform_value`: 15 worst pair (limit 10). Flat colours only; real models must be tested |
| 36 | world ends at the play line | right | Map: `edge` and `vista` |
| 37 | headframes in the salt heap | partly | same as 28 |
| 38 | 46 equal cubes | right | Map: varied; no shape more than three times along a road |
| 39 | border hardly on the map | right | Map: `border`, one line of 16 points with eight breaches |
| 40 | no list of floors | right | Map: `grounds`, 12 entries; table in section 12. Alleys and fields have a material but no outline yet |
| 41 | vehicle slots not at real size | right | Map: stock sizes. Tool `vehicles`: 0 |

## Changes against DECISIONS.md

DECISIONS.md was not edited. These need the main session's yes; each has a written reason above.

| Item | DECISIONS | Now | Reason |
|---|---|---|---|
| AA elevation | 8 to 85 degrees | 10 to 85 | guns on mounds could still reach flags at 8 |
| Tickets and bleed under 20 players | 150 + 22 a player, three flags | 30 + 22 a player, two flags | finding 1 |
| Tank under 20 players | from 0:45, 100 s, a second one | from 2:00, 240 s, no second | finding 1 |
| Gunship token | at six kills or at once for a capture | the same, but one man a capture, 90 s, not before 3:00 | finding 3 |
| Mountain, church | off map; no height given | 3D sky at 8400, -7400; 1,050 u | findings 28, 13 |

`QUESTIONS.md` question 2 asks about small rounds. Default a should now read: fewer tickets **and** bleed from two flags.

## Work order for the script

For the script session. Files are in `src/`. Old values were read on 22 Dec. Each line needs a test in the mock engine.

| Key or function | Old | New |
|---|---|---|
| `CONFIG.WAVE.HOLD_BONUS` | 2 | 0 |
| `CONFIG.TICKETS` under `SMALL` players | BASE 150, BLEED_FROM 3 | BASE 30, BLEED_FROM 2, chosen at the start of the round |
| `CONFIG.TANK.RULE` under `SMALL` | FIRST 45, RESPAWN 100, SECOND 0.40 | FIRST 120, RESPAWN 240, SECOND 0 |
| `CONFIG.TANK.GUN` under `SMALL` | RELOAD 5, R1 260 | RELOAD 7, R1 200 |
| `CONFIG.GUNSHIP.RULES.PER_SIDE` | 3 | 1 under `SMALL`; try 2 above |
| `GUNS.g25` | RPS 8, DAMAGE 22, R_FULL and R_EDGE 45 | RPS 6, DAMAGE 12, 30 and 30 |
| `GUNS.g40` | CLIP 4, RELOAD 6, DAMAGE 90, R_FULL 80, R_EDGE 200 | CLIP 3, RELOAD 10, DAMAGE 60, 40, 110 |
| `GUNS.g105` | RELOAD 10, DAMAGE 140, R_FULL 160, R_EDGE 380 | RELOAD 20, DAMAGE 120, 80, 200. Tank damage stays |
| `GUNS.DOWN_MIN` | 18 | 30 without zoom, 18 with zoom |
| gunship health, AA hit, missile | | raise health or cut missiles until 35 to 45 % are shot down, with the new guns, on the real layout |
| AA gun `DOWN` (`07_cfg_weapons.js`) | -8 | +10 as the lowest elevation (mind the sign in `50_mounted.js`) |
| `60_conquest.js` line 92 | both sides present: nobody captures | difference of men, at most `CAP_MEN`; "contested" only when equal |
| `flagOpen()` line 23 | no enemy in the circle | enemies fewer than owners in the circle, and a group without an enemy within 700 u |
| `points.flag` | one list | two groups a side; take the free one |
| `onFlag` in `25_streak.js` | a token to every taker | one token to the man with most time in the circle; none if the flag was neutral or before 3:00; ends after 90 s; queue of one a side |
| `stkKill` for `src` of the gunship | counts as a kill | no streak; event `gunkill` |
| `gsPutOut()` in `40_gunship.js` | leaves with "deploy" | also ends token and streak |
| `gsLamps()` | switches `cf_aa_<n>_lamp` | two states for every entry of `LAYOUT.lamps`: amber from the call, red on station, off at the end; the AA lamps stay as they are |
| sanctuary | disc of 700 u | `kill_zone`: polygon and gap discs |
| tank pad | | no damage until 300 u driven or 10 s after boarding |
| tank seat (`RULE.IDLE` 90) | | 40 s in own base or bay at full health; 60 s without shot, hit or 600 u; 90 s pause; two losses in a row |
| crash places | 6 | 8, from `crash` |
| `test/sim_balance.mjs` | 64 players | also 10, 16, 32; limits of DESIGN section 7: length, shells, kills a sortie, winner's tickets |

## For the main session

1. Copy `layout_core.py`, `layout_eval.py`, `layout_draw.py` and the new `layout_extra.py` from `D:/work/warfare3/design/v2/tools/` to `tools/`.
2. Give the script session the work order and the export task `tools/layout_export.py`.
3. Say yes or no to the changes against DECISIONS.md. Update question 2.
4. SCRIPT_PLAN 12.1 says tank parks lie outside the sanctuary; now they lie inside.

## Simulator runs behind the numbers

`D:/work/warfare3/design/v2/sim/*.log`, made with the project's own `test/sim_balance.mjs`, read only, on its synthetic map: 5 + 4 + 4 rounds with 10 players, 4 with 16, 5 with 64. Few rounds, so these show a direction, not a balance.
