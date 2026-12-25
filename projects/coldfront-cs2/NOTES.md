# mg_coldfront: working notes

AI-generated (Claude) for skink52. Third warfare map: 64 players, five flags, 1-2 tanks a side, a gunship with a gunner that can be shot down.

## Resume here (25 Dec 2026, evening)
**v15 = v14 + furnished rooms. Generated and staged: 0 red, paths `cut off: none`, about 11,800 nav areas, town tests 36 of 36, `go_v15.sh check` says ready (vmap d10ec51e, `D:/work/warfare3/gen/v15/out`). Not compiled, not seen in CS2. v14 stays in the addon for skink52's test.**
- Every place men can enter has a job, walls of its own and things that belong there: inn, bakery, pharmacy with surgery, bailiff's house, customs hall with barracks, garage, guard room with cell doors, farmhouse, barn, stable, mill with the border across its floor, tannery, roundhouse, goods shed, gate towers, tower porch, salt cellar. `tools/gen/town_rooms.py` (places things and checks them), `tools/gen/room_sets.py` (props, sets, what each room gets), `tools/gen/notices.py` (16 papers, painted by us).
- 469 stock props, 476,000 triangles over the whole town, no fade (DESIGN 13). Our own: tile stove, wardrobe, cots, counters, filled shelves, vat, mill stones, mangers, hide frames.
- Rules the code keeps for each piece: off the places where men deploy, walk, take a rack or a flag, off doors and windows (low things under a window are allowed), and a lane of 40 u stays between all doors and stairs. What finds no place is left out: `rooms.json` beside the map says what.
- Bare on purpose, because men deploy there: middle of the inn, farmhouse and garage.
- The coals in the bakery's oven are repainted (`ember.py`): grey ash with a few red places.
- Work on the rooms: `D:/work/warfare3/rooms/lab.sh` (30 s: houses alone, plan drawings `plan*.png`), `view.sh [room ids]` (35 s: 3D drawings on the processor, flat colours, `v*.jpg`, all on `rooms_sheet.jpg`). Look before a full run.
- **Next build** (about 95 min, needs the PC): `sh D:/work/warfare3/ready/go_v15.sh check`, then `ready/start_v15.sh` (starts by itself when no game or compiler runs; `LAST=HHMM` = latest start). Then `ready/look_final.sh` for the cubemaps. v14 with its cubemaps is kept as `ready/v14_mg_coldfront.vpk`.
- Look at first in CS2: props that throw odd shadows, papers readable, brightness of the lined walls, coals, frame rate in the customs hall and the salt cellar.

## Before that (25 Dec 2026, 13:15)
**v14 is built with baked light and cubemaps and was looked at in a hidden CS2. It is ready for skink52's play test.** v14 = v13 + 52 lamps in 30 rooms, HUD fix, cubemaps.
- Build 11:25 to 12:57 (map step 77 min), 0 failed. Then `buildcubemaps`: 40 cubemaps, 21 MB, 16 s, written into the map. **Every new compile drops them**: run `D:/work/warfare3/ready/look_final.sh` after each one (HUD on a fresh load, cubemaps, 78 pictures, 6 min; puts the old map back when the cubemaps fail). `look_final2.py --no-cubes` = Pez, bakery, frame times.
- Seen: HUD on a fresh load; every lit room and drain bright enough to play in; Pez on his blanket. Sheets `D:/work/warfare3/look/v14_r1.jpg`, `v14_r2.jpg`, `v14_o.jpg`, `v14_p.jpg`.
- Frame rate, one player, no bots, 1280x720, HUD and gun hidden: streets 247 to 462, drain 299, church 182, whole map 132 to 135, gunship 139. Not comparable with v13's 50 to 64 for the whole map (other PC load, HUD and gun were on). Many real players: not measured.
- Not seen yet: the torch's dimmer light (.22), anything in v14 with more than one player.
- To improve: most rooms are bare and evenly yellow (little furniture, no marks on the walls); the oven's embers look like a lava pattern.
- Lamps: `tools/gen/town_lamps.py`. Draw the rooms before a bake with `lamps_view.py`: it found a lamp inside a drain rib. In the game the rooms are brighter than in that drawing (no bounce in it).
- The addon's map is ours + Pez (CRC 87a9ee10): next build needs that as `--vmap-base` and in the check of its go script.
- **HUD: showed nothing on a fresh map load.** `.Root` started at opacity 0 and needed the class `on`; the client lost that first class of the outer panel. Now visible from the start. Seen on a fresh load in v13 and v14. In our panels the prompts, tank panel, gunner's panel and flag bar work.
- Seen on the real map: three smoke steps, explosion, burnt hull (stops a man, there at 68 s, gone at 80 s), gunner with his knife, torch with its flame (its light whited out the hull: now .22 instead of .9, the new value not seen), Pez on his blanket.
- `bot_path_require_reachable_goal` stays at CS2's 1 (no longer set by the script): with the start in the base 37 to 44 of 47 bots move on a dedicated server, 6.2 % of 12 cores.
- Hidden look by hand: `ready/scene.sh on`, `ready/live.sh`, then lines into `look/live.txt` (`cfs ...`, `cam x y z pitch yaw`, `shot name`, `quit`); `ready/scene.sh off` puts the real script back.

## Before that (24 Dec 2026, 20:00)
**v12 is compiled and was looked at in CS2** (hidden desktop, preset nav, no baked light): 768 files, 0 failed, 26 min, 10,791 nav areas. About 70 places at full brightness (`cf_look.py --near --bright`), pictures in `D:/work/warfare3/look/20261224_182617`. No black walls or missing materials found.
- Without baked light every shadow is pure black: not fit for a play test. `mat_fullbright 1` shows the river white; in normal light it is dark.
- "Compute Approach areas" took 1,315 s (one core, no log line until it ends). It was 1.56 s before the lobbies had nav. Not a hang.
- Script: 0 errors, 0.5 ms a tick with 38 bots, EAST took D. `Callback "Think" already registered` each round: fixed (set once), the mock fails on a second one.
- **Bots: 55 to 95 fps without, 7 to 10 with 38 bots** at `bot_path_require_reachable_goal 0` (30 to 45 ms a bot command). Fix to try in v13: one real start per side in the base (priority 9), then the setting back to 1. Set it to 1 by hand in the look first; the script still sets 0.
- Real frame rate on screen, 64 people, first-person hands: not looked at.
**Tank yard compiled and seen in CS2** (`mg_tanklab_own`, build 6307a7d9): own crosshair, no pistol or arms, red mark (under the green cross while the gun is on aim), flash and smoke, roof gun by hold E and back, three paints, getting out. Ready for skink52's drive: `lab/TRY_THE_TANK.cmd`.
**Tank after skink52's third drive (24 Dec, 21:15: "Very good. looks great, feels good to drive"): four changes, built, compiled into the yard and looked at there in CS2 (24 Dec, 22:20 to 22:34, hidden, without sound; bots and v13 not yet).** `docs/SCRIPT_TANK.md`, last section.
- Silent guns: the yard `mg_tanklab` had no `soundevents` file and none of the script's `cf_snd*` entities, so every sound of the script was silent there. `trial_map.py` writes both now. How it was noticed: the script's sound names (`cf.*`) and its `cf_snd*` entities were searched for in the yard's staged addon, and neither was there; a script that plays a sound through an entity the map lacks says nothing. **Check for any map: every event name in the script must be in the addon's `soundevents_addon.vsndevts`, and every sound entity it looks up must be in the map** (`tools/mapdigest.py <map> --class point_soundevent`). On the real map the events were there; they now name CS2's mix groups (`Weapons`, `Explosions`: Monsoon's cure), and the roof gun sounds at every round, not every third.
- Roof gunner holds his own knife. Firing also swings it: look at that first (`TANK.MG.KNIFE`).
- Smoke at 75 %, black smoke at 50 %, fire at 25 %; explosion; burnt hull 75 s, solid (`src/36_tank_burn.js`, `models/tanks/burn_fx.py`, files in `D:/work/warfare3/fx/burn`). Preview drawn (`D:/work/warfare3/fx/burn_look/look.py`): the black column stood in the driver's line of fire, so the smoke now leaves the left rear corner outwards.
- Yard: `!hurt` three steps, `!boom` blows it up. Compiled, ready for a drive.
- Seen in CS2: the three steps from the driver's place and from 480 and 1,300 u; the aim stays free; explosion, cook-offs, burnt hull at 10, 35 and 66 s; the gunner stands with his knife, his body turns with each swing while he fires; in his own view no knife or hands show, only the gun. First pictures had grey-brown smoke and a flat pale fireball: smoke darker and only half lit, the body of the ball deep orange to black, more flame over it.
- **Not seen:** the wreck going away (the last picture came at about 73 s of 75), men beside or against the wreck, sound (all looks are muted), the roof gun's tracers (the yard has no `cf_fx_tracer_*`; the real map has).
- Pictures: `D:/work/warfare3/look/tank5`, scripts `look_tank4.py`, `look_tank5.py`; particles alone into the yard: `ready/tank_fx2.sh`.
- **Map generated again and staged** (24 Dec, vmap `f4683732`, all four tanks carry the new entities). The generator's one red was its own list of sound names (`cf.tank_burn`), corrected afterwards; not generated again for it. `ready/go_v13.sh check` says ready.
**v13 is generated and staged, not compiled** (`D:/work/warfare3/gen/v13/out`, 0 red, paths `cut off: none`, about 11,800 nav areas estimated): torch, spare starts, no plants in houses, bots on the drain stairs, the west drain opened into B1's cellar (in v12 the gap beside the stair was about 25 u, a man is 32 wide), and in the bakery E1 a brick oven with coals and a small light (`town_yard.oven`, `gen/ember.py`) beside the corner that stays free for a guest.
- In the next slot, one command: `sh D:/work/warfare3/ready/go_v13.sh go` (`check` only looks). It expects v12's maps in the addon. Stage again without CS2: `ready/restage13.sh`.
- It bakes the light at 2048 (`--preset final`, `create/bake_blocks.py` started beside it by `compile_addon.py`; `PRESET=nav` = without light). Estimate: 238,000 lightmapped faces, about 185,000 charts (170,000 on 23 Dec from 221,000 faces). Bake 15 to 25 min (Monsoon: 270,837 charts at 2048 in 14.5 min), vis and probes about 30, nav about 26: **70 to 90 min** for the map, about 15 before it. The bake helper has not run on this map yet.
- Then the bots, same map, same bake: `cf_look.py --launch --bots 38 --goal 0,1,0 --fps` (start with `lab/tools/desk.py` = hidden). It prints fps and how many bots walk at each setting; compare with v12 (7 to 10 fps at 0). If they walk at 1 and the frames are back, change the setting in `src/00_cfg_core.js`. The walk count was never tried on real bots.
- Low use until 26 Dec 03:00 UTC (weekly allowance 83 % on 24 Dec): no agent rounds, one or two agents at most; compiling and baking go on.
- Look at also: torch list in `models/torch/README.md`, the oven's glow, the drain stairs, nav area count.
- Tests of 24 Dec, 20:00: green except the known `full10`. Old runs and tank stages (e to e3, w to w3, reviews, gen v3 to v10b, snap b2, critics) are in `F:/CS2Offload/warfare3_old`, same folders.

## State of 24 Dec 2026, 15:30
**Tank after skink52's second drive: built and simulated, not compiled, not seen in CS2.** Falls into holes and off cliffs, dies on its roof, stuck until destroyed (`docs/SCRIPT_TANK.md`, "Holes and drops"); hold E 0.4 s = other seat, tap = out; own CS2 crosshair by an empty pistol in the seat (`TANK.OWN_XHAIR`, chat word `!xhair` for admins); small red crosshair where the shell lands; camouflage as the standard paint on both sides, two more paints a side, damaged look under half health (`models/tanks/PAINT.md`); six upgrades and the paints for the server plugin (`docs/SERVER_TANK.md`, a proposal: today's plugin does not know the upgrades).
- One command each, only with the management session's go: `sh D:/work/warfare3/ready/go_tank.sh go` (test yard mg_tanklab, now with a crater and a 256 u cliff: `!crater`, `!cliff`, `!paint`, `!hurt`), `sh D:/work/warfare3/ready/go_v12.sh go` (the map). `check` instead of `go` only looks. `ready/restage.sh` stages everything again, `ready/tests.sh` runs all tests.
- The tank builds the stage takes: `D:/work/warfare3/models/tanks/out` (camouflage of 24 Dec noon). The green ones: `out_24dec_green`. A last paint round is in the code and not built (needs the graphics card, 45 to 70 min: `D:/work/warfare3/drive2/paint/scratch/finish.sh`), then copy `w4/out` and `e4/out` there and restage. West build: one check red, LOD0 to LOD1 14 % (limit 12).
- Look at first in the yard: does the player's own crosshair show, no pistol or arms in the picture; camera in a pit; how falls and tilts look; camouflage under the map's light.
- `tankgl.py` refuses while `D:/work/GPU_RESERVED.txt` exists.

## State of 24 Dec 2026, 06:00
**Map v12 is ready to compile, never compiled:** `D:/work/warfare3/gen/v12/out`, 0 red checks, layout change 2, our own houses, gunships, AA guns, tanks (new wrecks), ground and radar. Commands in `docs/BUILD.md`; in a slot: `make_addon.py ... --apply` (step 5), one file of each kind by hand (step 8), `compile_addon.py --go`. 573 files of ours go through the compiler for the first time.
**One file of each kind compiled in mg_coldfront, 24 Dec 06:18 to 06:22, 14 of 14, 0 failed** (six kinds of material, house, gunship body, AA base, launcher, soldier, East tank hull, radar picture, weapons.vdata). Not seen in CS2. Their sources lie in the addon now (`D:/work/warfare3/stage/one_each`); the maps there are still v7.
Look at first: tank marks while driving (`models/tanks/MARKS.md`); the shot (`D:/work/warfare3/fx/final/HANDOVER.md`); nav areas in the compile log (estimate 11,700, stop 8,000); frame time with bots at `bot_path_require_reachable_goal 0`; flicker.
**Test yard done, seen in CS2 on 24 Dec, 06:05 to 06:14** (hidden desktop, no baked light): new West tank, marks, 30 shot effects and script (build 4ae1bd34) compiled without a failure; two runs `CHECK GOOD`, 0 script errors. Waiting for skink52's drive (`lab/TRY_THE_TANK.cmd`).
- Marks blend cleanly on all sides, standing. Flicker while driving: not judged yet. The overlay form works on moving props, so `MODE='test'` is not needed.
- The shot: everything draws where it should. The first pictures were one flat cream lump, so in `D:/work/warfare3/fx/final/tank_fx.py` the glow went from 2.2 to 6, the tongues from 3 to 9, the fire bodies thinner and more orange (before: `fx/tank_fx_before_ingame.py`). Smoke is light at noon; dusk and night vision not looked at. The smoke's edges are a little hard.
- One long script tick at the first seat (155 ms, 145 of it in an event) in the first run, 10 ms in the second: look again on the real map.
- Tools: `D:/work/warfare3/look_tank.py`, `look_tank2.py` (pictures of the shot and a ring round the tank), `yield_run.py` (stops our program when somebody opens CS2 or C: is under 8 GB).
In v12 since v9: `TANK_STEP` 34, East coat `#B59F78`, railings on all foot bridges, the blown road bridge in concrete, roof posts out of tank streets (`TANK_WAY`), flag poles at `flags[].pole` (roof poles at 0.55 size), `upper_shut`, camera targets always sent (`spawnflags` 2), door sills. The house kit lives in `models/houses` now (its pictures still in `D:/work/warfare3/own/houses/out`).
Open: mock `full10` (3 rockets, wants 4; seed 1 of the same round once moved a man 9 to 11 ticks in a row), the mill's loading roof and the coaling stage stand on one post, cloud branches still to fold in (below).

## State of 23 Dec 2026, 08:55
State: the first grey build compiled at the first try (446 s, no baked light), loads in CS2 in about 30 s, script without errors. Pictures: `D:/work/warfare3/look/20261223_075844/shots`.
CS2 may be on screen until 15:00 on 23 Dec; then off screen if the PC has room, or ask. Every compile, deploy and CS2 start needs a slot from the management session (asked for at 08:50).
Plan with times: DESIGN section 15. Cut 24 Dec 12:00 UTC, last compile starts 25 Dec 15:00 UTC, end 26 Dec 03:00 UTC. The weekly allowance was reset on 23 Dec: agents at full strength.

**Light build of 23 Dec, seen in CS2 at 12:00** (`D:/work/warfare3/look/20261223_115732`): 57 min, 138 to 390 fps without bots (gunship 138, market 151, border 281, B street 142). Not measured: with bots and fighting.
- **Sky black, shadows far too dark:** the generator wrote our sky (`materials/coldfront/sky/cf_overcast`) to `<out>/content`, which `make_addon.py` does not copy. Now it goes to `<out>/addon`, and `compile_addon.py` compiles it. Not tried yet; needs a new light build. Check the `.vmat_c` exists before the bake.
- **Bots:** they refuse nav areas the build did not reach from a player start (`bot_path_require_reachable_goal` 1): 0 of 47 walked; at 0 45 of 45, but 30 to 45 ms a bot command, so the script leaves it at 1. Navigation in the slow-frame reports: 12 ms (3 %) at 1, 416 ms (84 %) at 0; other programs used 45 % and 29 % of the CPU, so load is not the reason. Bots stand still until the map is mended. Open: does the cost also come with nav in the briefing rooms (this build had none)? mg_trenchwarfare (listen server, 38 bots, about 4,100 areas) has no such cost at 0: 2 to 3 ms a frame at both settings, 36 of 38 walk (12:28 to 12:37).
- **Tank trial done (skink52, 23 Dec 19:00, two drives, no script errors):** see "Tank after the trial" below. Night of 23 Dec: `D:/work/warfare3/nightguard.py` and `governor.py` (cap 6 GB) pause the agents while a game or a light bake runs; no compiler or CS2 of ours before the morning of 24 Dec.
- **Camera:** `tkAim` misses the crosshair when a wall pulls the camera in (up to about 100 u, from the code).
- The addon still holds the **test script** (`--debug`): put the normal one in before anybody plays.
**Idle cost** on a dedicated server with 47 bots: 0.49 ms a tick on average, p99 1.3. With fighting: not measured.

**Next slot** (sources frozen in `D:/work/warfare3/snap/b2`, commit 081f9b40, because agents edit `src/`): from that folder `python tools/make_addon.py --gen D:/work/warfare3/gen/v7/out --stage D:/work/warfare3/snap/stage_b2 --debug --apply`,
`compile_addon.py --go --preset full` (stop at 15 minutes), `cf_server.py --go --bots 64` (the `[cf] dbg` lines show whether bots walk; cost with fighting), the same without `--debug` for the normal script, then `cf_look.py --launch --onscreen --fps`.

**Agents running since 08:47:** `wf_6701ee25-68f` tanks, `wf_4c5a34bb-754` soldiers and hand-held launchers, `wf_e5a0f75e-60b` house kit, gunships, AA guns and loose ends into the generator (output `gen/v8`, `gen/v9`).
**Low use since 23 Dec 11:00 (skink52: Monsoon and Trench Warfare first):** no new workflows, no PC slot after today's light build and the tank trial until the other two maps have had their big builds.
**Ready to fold in, by hand:** `cloud/coldfront-rail` at `3e50d63` or later (58 models, 41 materials, 134 placed pieces; accepted by the management session). Its README says how the generator calls it; the ballast and the crossing decks must follow the track function in its `place.py`.
Also ready: `cloud/coldfront-ground` at `8d9e81d` (26 layers, 20 blend materials, 19 overlays, kerbs, 286 single overlays and 602 strips placed from the layout; ten steps in the README, part "On the PC").
Also ready: `cloud/coldfront-houses` at `5c12d90` (70 buildings, 22 of them ruins; `from place import place`; its README says what to leave out of `tools/gen`). Check that its own church, town hall and roundhouse are switched off. The agent job `wf_e5a0f75e-60b` started from an older state of this branch: compare before use.
Also ready: `cloud/coldfront-market` at `5da3cfb` (56 parts, 161,300 triangles; README: what `tools/gen` and the house kit leave out, also the kit's `grenzmauer_*` and `fountain`; it names what lacks polish).
Border: at B take the border branch's bridges, quays, weir and stairs, not the house kit's. Under the canopy at E only three lanes fit, not four as the layout note says.
**Who builds which landmark (management session, 23 Dec):** church, town hall, gate rooms, gate towers and Vault come from `cloud/coldfront-market`; roundhouse, rail yard and trains from `cloud/coldfront-rail`; border crossing, Line House and salt bridge from `cloud/coldfront-border`; ground materials from `cloud/coldfront-ground`.
The house kit (`cloud/coldfront-houses`) gives houses, ruins, garden, yard and factory walls and river pieces only; its own versions of the landmarks stay off. The generator keeps the plain stand-ins at those places until the branches are done.
**Cloud:** eight briefs in `docs/CLOUD_JOBS.md` ("Second round"), pushed to `warfare-cloud`; the management session starts them.

**Soldiers and launchers (23 Dec, rendered and simulated, not compiled):** 16 soldiers in `D:/work/warfare3/soldiers/addon` (steps: HANDOVER.md there, one man first; if the distance models fail, `addon_nolod/`), four hand-held launchers in `D:/work/warfare3/models/aa_hand/addon` (`docs/LAUNCHER_HANDS.md`, Panzerfaust alone first). Neither goes into git. To do:
- In third person the drawn hands of 15 of the 16 men sit 1.4 to 1.8 u low: on Stinger and Strela the left hand is under the tube, not on it. The East helmet's rim comes through RPG-7 and Strela. Look at it in CS2 with an AK-47 first.
- Test early whether our `weapons.vdata` reaches a dedicated server (Trench Warfare's did not). Measure 64 bots with our men against stock agents (141 against 16 animation constraints a man).

**Tank (23 Dec 14:00, seen in CS2):** our West tank runs in `mg_tanklab_own` with the real script, no script errors, 0.3 to 0.5 ms a tick. Start took 585 and 263 s on a full PC. Later: the dark oval on the turret roof (open hatch) reads as a black hole: close it or show something inside.

**Tank after the trial (skink52's words, 23 Dec):** speed good, bends good, kerbs not too bumpy, turret good, far view best, shape "fantastic".
- Done in the script, simulated only: turret 50 deg/s (was 40, the value they drove last); the empty roof gun turns with the turret (it kept its direction in the world); the yard's 32 u kerb can be climbed (STEP 34) and its 96 u trench crossed (up to 110 u wide, the hull dips 18 u); `!trench`. The 256 u pit stays too wide.
- New trial script (build be3fc9ed) compiled into mg_tanklab at 19:55 with the tank model of 13:26; not driven yet. The newer models and the markings follow with the next compile.
- **The shot (skink52, 23 Dec 21:20):** "they look like a block coming out the end without propellant ... the barrel exhaust etc is the good touch. think world of tanks or warthunder." Done 24 Dec, simulated and drawn outside CS2 only: muzzle blast, dust, bore smoke, a small kick, glow and trail on the round (prop not drawn). Script and trial map are in (`test/test_shot.mjs` 149); 30 particle files, generator and pictures in `D:/work/warfare3/fx/final`. **How to compile, what to look at, what to turn: `HANDOVER.md` there.** `place_map.patch` is in the generator. Look first at: does anything show, is the target visible at 600 u.
- **Tank models with markings (24 Dec 03:00):** both tanks merged, built and checked (0 failed), not compiled. Newest builds: `D:/work/warfare3/models/tanks/out` (both the trial map and `tools/own_addon.py` take them from there); before the wreck repair: `out_24dec_marks`. In CS2 look first at the list in `models/tanks/MARKS.md`: blended marks on a moving prop are not proven. Both wrecks are repaired (turrets rest, round wheels, LOD switches within limits).
- Own programs are kept from the governor with `node --title=cfkeep file`, never with an extra word: some tests take a word as a filter and then run nothing (`test_tank` did, 23 Dec).
- They could not find the roof gun: the hint "E (HOLD)  ROOF GUN" comes once. Alone, hold E changes seats and the tank stands still meanwhile. No second gun for the driver (skink52, 23 Dec). The roof gun stops 110 degrees to either side (`MG.YAW`).

**Pez (bakery E1, reserved 23 Dec):** corner (967.7, -309.1), yaw -6, 40 x 40 u of floor free; cushion `models/pez/nest_farm.vmdl` on the floor. Six entities by entity compile, names `pez*` and folders `models|materials/models|sounds/pez`, `maps/scripts/pez.js` are his. To do: send him the floor height z from the next generated map; model an oven on the same outer wall 40 to 60 u from him, move `cf.amb.oven` there.

**Layout change 2 (in work):** four critics and a sceptic went over the layout (result `D:/work/warfare3/critics/result.json`). `D:/work/warfare3/design/v5/make.py` holds the "now" edits plus the border and rail conflicts; 58 of 58 hard checks; pushed to `warfare-cloud` (`78f9952`), list in `docs/LAYOUT_CHANGE_2.md`. In `data/layout_blockout.json` since 24 Dec, with one deploy point moved off the stairs of the customs hall: (2010, 1532).
- Script: `FLAG_CLEAR` 350 (done). After the playtest: tank crews in the 6 s rule at the base gate, second tank on pad 1 only when free, changing sides (ask skink52).
- NOT to do: west door in `E_garage`, shorter `E_sl6`, pad 1 to (3980,2580).

1. **Layout** (`data/layout_blockout.json`, `docs/LAYOUT_CHANGE_1.md`): 58 of 58 hard checks. Eight simulated 64-player rounds: 4 to East, 4 to West, sides swapped halfway (old layout: 10 of 11 to East). No critic has looked at it yet.
2. **Generator** (`tools/gen/`, `PLAN.md`): 285 s; two harmless red lines (one wall, one cover piece without a place; six terrain slivers under others). `mapsanity` clean. Output `D:/work/warfare3/gen/v5/out`.
   Open: joint review of its three parts; trees in the burnt quarter are still green; the mill chimney stands inside the mill; look "full".
3. **Script** (`src/`): reviewed (`docs/SCRIPT_REVIEW_1.md`), tank cost cut and shop skins are in; mock 487, tank 126, tank maths 52, gunship 246, weapons 225, review 123 green (simulated).
   Support gets a second load of two rockets at 5 in a row. Open: launcher weapons (`docs/LAUNCHER_HANDS.md`); model places and body groups (`docs/SCRIPT_NEEDS_models.md`); one simulated match set a man down on another man when a tank pushed (seed 115).
4. **Sounds**: 68 events, all stock CS2 (`tools/cf_sounds.py`), chosen by name, not heard yet.
5. **Models**: tanks: code in `models/tanks/` is the last state, critiques in `D:/work/warfare3/models/tanks/critique_*.json`; start a new job from these, do not resume `wf_e0555626-72e`. Soldiers converted (`docs/SOLDIERS.md`; judge and finish open, `wf_f7c6f448-a90`; never into git).
   The map uses stand-ins until then (`run_gen.py --own` takes ours).
6. **Agents**: `D:/work/warfare3/wf_state.py` shows each run. Still to start: layout critics (old run `wf_91fdb373-1e1`; tell them about change 1b).
7. skink52's answers: `docs/DECISIONS.md`, `docs/QUESTIONS.md`.

## Rules that are easy to forget
- **No shop, points or prices in the map script** (skink52, 22 Dec). Work order: `docs/SCRIPT_NEEDS_noshop.md`; check it is done after the integration step.
- CS2 and full map compiles only in our turn (monsoon, trenchwarfare, then this map), one at a time, ended by us, checked with `memgate.py stale`.
- Other maps' projects and the WarfareMode plugin are read-only here. The plugin never goes to the public repo.
- Fixed inputs and budgets: `docs/DECISIONS.md`. Model rules: `docs/MODEL_SPEC.md`.
