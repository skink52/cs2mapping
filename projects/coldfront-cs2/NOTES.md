# mg_coldfront: working notes

AI-generated (Claude) for skink52. Third warfare map: 64 players, five flags, 1-2 tanks a side, a gunship with a gunner that can be shot down.

## Resume here (23 Dec 2026, 08:55)
State: the first grey build compiled at the first try (446 s, no baked light), loads in CS2 in about 30 s, script without errors. Pictures: `D:/work/warfare3/look/20261223_075844/shots`.
CS2 may be on screen until 15:00 on 23 Dec; then off screen if the PC has room, or ask. Every compile, deploy and CS2 start needs a slot from the management session (asked for at 08:50).
Plan with times: DESIGN section 15. Cut 24 Dec 12:00 UTC, last compile starts 25 Dec 15:00 UTC, end 26 Dec 03:00 UTC. The weekly allowance was reset on 23 Dec: agents at full strength.

**Light build of 23 Dec, seen in CS2 at 12:00** (`D:/work/warfare3/look/20261223_115732`): 57 min, 138 to 390 fps without bots (gunship 138, market 151, border 281, B street 142). Not measured: with bots and fighting.
- **Sky black, shadows far too dark:** the generator wrote our sky (`materials/coldfront/sky/cf_overcast`) to `<out>/content`, which `make_addon.py` does not copy. Now it goes to `<out>/addon`, and `compile_addon.py` compiles it. Not tried yet; needs a new light build. Check the `.vmat_c` exists before the bake.
- **Bots:** they refuse nav areas the build did not reach from a player start (`bot_path_require_reachable_goal` 1): 0 of 47 walked; at 0 45 of 45, but 30 to 45 ms a bot command, so the script leaves it at 1. Navigation in the slow-frame reports: 12 ms (3 %) at 1, 416 ms (84 %) at 0; other programs used 45 % and 29 % of the CPU, so load is not the reason. Bots stand still until the map is mended. Open: does the cost also come with nav in the briefing rooms (this build had none)? mg_trenchwarfare (listen server, 38 bots, about 4,100 areas) has no such cost at 0: 2 to 3 ms a frame at both settings, 36 of 38 walk (12:28 to 12:37).
- **To do in `tools/gen/play.py` `lobbies`, after `wf_e5a0f75e-60b` ends:** take out NONAV `nav/no_lobby_<side>`, put a small nav seed back (Early Occupy Times was 1,502 s without, 1.7 s with). No spare starts on the battlefield, no more path measuring (skink52: no bots by default). With that build set `bot_path_require_reachable_goal 0` in `CONFIG.CVARS`, so that bots people vote in can walk; look once whether the server stalls.
- **Tank trial done (skink52, 23 Dec 19:00, two drives, no script errors):** see "Tank after the trial" below. Night of 23 Dec: `D:/work/warfare3/nightguard.py` and `governor.py` (cap 6 GB) pause the agents while a game or a light bake runs; no compiler or CS2 of ours before the morning of 24 Dec.
- **Camera, to do after the trial:** `info_target` of the tank and gunship cameras in `tools/gen/play.py` need `spawnflags=2`, else the picture may lag (found by reading, not seen); `tkAim` misses the crosshair when a wall pulls the camera in (up to about 100 u, from the code); no body rock, `GUN.KICK` is not read by any code.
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
- East's coat is lighter now: new value for `#86765A` in DESIGN section 12 and in the layout's `uniforms` (`data/` and `D:/work/warfare3/design/v5/layout.json`), then the wall and ground check again.
- In third person the drawn hands of 15 of the 16 men sit 1.4 to 1.8 u low: on Stinger and Strela the left hand is under the tube, not on it. The East helmet's rim comes through RPG-7 and Strela. Look at it in CS2 with an AK-47 first.
- Test early whether our `weapons.vdata` reaches a dedicated server (Trench Warfare's did not). Measure 64 bots with our men against stock agents (141 against 16 animation constraints a man).
- Racks: build from the new `models/aa/parts.json` with the props from `models/aa/out`.

**Tank (23 Dec 14:00, seen in CS2):** our West tank runs in `mg_tanklab_own` with the real script, no script errors, 0.3 to 0.5 ms a tick. Start took 585 and 263 s on a full PC. Later: the dark oval on the turret roof (open hatch) reads as a black hole: close it or show something inside.

**Tank after the trial (skink52's words, 23 Dec):** speed good, bends good, kerbs not too bumpy, turret good, far view best, shape "fantastic".
- Done in the script, simulated only: turret 50 deg/s (was 40, the value they drove last); the empty roof gun turns with the turret (it kept its direction in the world); the yard's 32 u kerb can be climbed (STEP 34) and its 96 u trench crossed (up to 110 u wide, the hull dips 18 u); `!trench`. The 256 u pit stays too wide.
- New trial script (build be3fc9ed) compiled into mg_tanklab at 19:55 with the tank model of 13:26; not driven yet. The newer models and the markings follow with the next compile.
- **Real map, when `wf_e5a0f75e-60b` has ended:** `TANK_STEP` 24 -> 34 in `tools/layout_core.py`. Measured on layout v5: opens 51 cells of 8 u, nothing else. The real map has no trenches.
- **The shot (skink52, 23 Dec 21:20):** "they look like a block coming out the end without propellant ... the barrel exhaust etc is the good touch. think world of tanks or warthunder." Done 24 Dec, simulated and drawn outside CS2 only: muzzle blast, dust, bore smoke, a small kick, glow and trail on the round (prop not drawn). Script and trial map are in (`test/test_shot.mjs` 149); 30 particle files, generator and pictures in `D:/work/warfare3/fx/final`. **How to compile, what to look at, what to turn: `HANDOVER.md` there.** `place_map.patch` there (entities for the real map) goes in when `wf_e5a0f75e-60b` has ended. Look first at: does anything show, is the target visible at 600 u.
- **Tank models:** `wf_6701ee25-68f` ended 19:42 (West 7.8, East 8.2 of 10; living and damaged tanks good, not compiled). Open, after the markings: wreck wheels (more sides, same look at LOD1), East wreck's turret hovers 14 to 24 u over the hull, West's bright white patch behind the lost plate in winter, `WRECK_JUMP` for tank_e.
- Own programs are kept from the governor with `node --title=cfkeep file`, never with an extra word: some tests take a word as a filter and then run nothing (`test_tank` did, 23 Dec).
- **Decals, when `wf_6701ee25-68f` has ended (skink52: "lacks decal detail"):** only the turret number is there. Add to `STENCILS` of `tank_w.py` and `tank_e.py` (atlas a and b; invented signs only): number small on bow and stern, unit badge and tactical sign on the bow plate, registration plate front and rear, white convoy mark at the stern, crew name on the gun, "NO STEP", lift and tow points, fuel and oil caps, fire bottle handle, tyre and track notes, box and can labels, warning triangle, chalk marks. Close the roof hatch too.
- They could not find the roof gun: the hint "E (HOLD)  ROOF GUN" comes once. Alone, hold E changes seats and the tank stands still meanwhile. No second gun for the driver (skink52, 23 Dec). The roof gun stops 110 degrees to either side (`MG.YAW`). Markings: `wf_2dc591a0-811` works on copies in `D:/work/warfare3/models/tanks/marks`; fold its patches in when it and `wf_6701ee25-68f` have ended.

**Pez (bakery E1, reserved 23 Dec):** corner (967.7, -309.1), yaw -6, 40 x 40 u of floor free; cushion `models/pez/nest_farm.vmdl` on the floor. Six entities by entity compile, names `pez*` and folders `models|materials/models|sounds/pez`, `maps/scripts/pez.js` are his. To do: send him the floor height z from the next generated map; model an oven on the same outer wall 40 to 60 u from him, move `cf.amb.oven` there.

**Layout change 2 (in work):** four critics and a sceptic went over the layout (result `D:/work/warfare3/critics/result.json`). `D:/work/warfare3/design/v5/make.py` holds the "now" edits plus the border and rail conflicts; 58 of 58 hard checks; pushed to `warfare-cloud` (`78f9952`), list in `docs/LAYOUT_CHANGE_2.md`. Next: copy `D:/work/warfare3/design/v5/layout.json` to `data/layout_blockout.json` when `wf_e5a0f75e-60b` has ended.
- Generator, still to write: footbridges have NO railing at all in v7 (`planks()` in `ground_bridge.py` never reads `parapet`; boarded when `rail` is false); roof legs stand in tank streets (`play.py` `plan()` and `checks.py` `lanes()` must also take `roads` with `tank`; legs of D_signals, D_gantry, B_hall only at the outer corners); `flags[].pole`, `pole_h` (`play.py` `marks()`, `export_layout.py`); `A_house.upper_shut` (`layout_core._buildings`, `town_house.py`); smallest distance of far houses 230 -> 400.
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
