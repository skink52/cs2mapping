# mg_monsoon overhaul 2 (16 Dec 2026): tracker, compile list, Playtest 4

Script version **mv-0.9 (16 Dec 2026, overhaul 2: one helicopter a side, missiles, heli sounds, aid stations, class skins, tunnels,
film look)**.

Seven tracks worked in parallel on one shared contract: heli, audio, game, hud, world-geo, world-look and skins. An integration pass then
reconciled the contracts and added what was missing (the guided missiles and the Mi-8TV's MOUSE2 gun, which the heli track did not
finish). It regenerated the map, ran every check and extended the mock.

How far each item was checked uses the words of the repo's `docs/reference/compatibility.md`. Nothing here was compiled, deployed or
seen in CS2, and nothing was committed:
- **simulated**: the script runs on the mock engine (`test/mock.mjs`, `test/mock_heli_sim.mjs`, `test/sim_balance.mjs`).
- **generated**: the generators ran and the offline checks pass (`check_mesh`, `check_world`, `check_play`, `hud_check`,
  `mv_mesh_audit`, `mv_asset_check`, `sounds.py`).
- **needs compile**: one or more files in the compile list below.
- **needs in-game check**: covered by a line of the Playtest 4 checklist in [TESTING_MONSOON.md](TESTING_MONSOON.md).

Other docs for this overhaul:
- Helicopters, missiles, sound states: [HELI_SIM.md](HELI_SIM.md) "Overhaul 2", "Missiles", "Sound".
- Sounds: [SOUNDS.md](SOUNDS.md).
- Skins: [SKINS.md](SKINS.md) (mapping, port plan, the download shortlist).
- Game track: [SCRIPT.md](SCRIPT.md) "Overhaul 2" and "Overhaul 2 balance"; HUD: [HUD.md](HUD.md) HUD-O2 table.
- World: [REVIEW_WORLD_1.md](REVIEW_WORLD_1.md), [SKYBOX_PERF.md](SKYBOX_PERF.md), [ASSETS.md](ASSETS.md).

## Tracker: skink52's 14 points

| # | Feedback | Change (track) | Status |
|---|---|---|---|
| 1 | Helicopter sounds lacklustre, gun sounds poor | 74 wavs / 49 events (audio). The rotor loops (UH/Apache 4.14 s, Mi-8 3.99 s) layer CS:GO's Danger Zone helicopter recordings under synthesised blade crack, tail buzz and turbine whine. The blade pass stands out 13-16 times over the background; the build check requires at least 4. Interior cockpit loops (US / RU), turbine start / spool / stop, low-RPM horn and overtorque beep, seek and lock tones. Guns are two rounds per event, 3 variants, valley reverb: M230, A-12.7, M60, PK, and a heavy 12.7 mm `mv.mount_gun`. Script (heli + integration): 19 `point_soundevent` roles a side, `mv_heli_<t\|ct>_snd_<role>`, bound to the live hull with `SetSourceEntity` and switched on their edges. Guns and rockets round robin over 3 / 2 emitters. | generated (`sounds.py` blade-pass and round checks), simulated (heli sim sound states; 32 emitters bound in the mock), needs compile (sounds, vsndevts, map emitters), needs in-game check. **Fix pass:** the engine states follow the engine command: the rotor loop comes in 3.0 s after the start (no double level), the stop plays as the engine is shut down and the loop ends 0.35 s into it, no shutdown whine on the pads after a round reset (heli sim "engine sound timing") |
| 2 | One helicopter a side; both get missiles and guns | `PER_SIDE = 1`, `RESPAWN` 60 s (heli). Live: Mi-8TV with pods (T pad 3) and AH-64 (CT pad 1); the spare props are parked and their pads still repair and re-arm. **Guided missiles (integration):** 4 a side. SHIFT seeks along the view and locks after 1.2 s. SHIFT + MOUSE1 fires: it homes when locked, else it is steered to the crosshair point. 70 hp to a helicopter, proximity fuze 110 u, re-arm on a pad in 40 s. The target sees MSL LOCK / MISSILE. AI pilots fire locked missiles only, after 1.8 s in a 6° cone. **Guns:** the Mi-8TV's A-12.7 moved to MOUSE2 (rockets stay on MOUSE1); the Apache keeps its chin gun on MOUSE2. AI director: no bot pilot is kept on a dead airframe (released when it is the side's only one). | simulated (`mock_heli_sim` "missiles": AI lock and hit at 2,600 u, command guidance follows a moved aim point, re-arm 40 s; `mock scenario=overhaul2`: spares parked, back after 60 s, seek → lock 1.22 s, homing hit on a helicopter sliding 510 u sideways, command-guided hit 21 u from the crosshair point, re-arm 1 → 4, MOUSE2 nose gun rounds, MOUSE1 rockets), needs compile (script, map), needs in-game check. **Fix pass: missile keys and guidance changed** (see "Fix pass" below): the seeker is always on and locks only inside 35° of the nose; SHIFT + MOUSE1 fires a missile only at a LOCK (else rockets, as before); a double-tap of SHIFT arms the missiles for command shots; turn rate from a lateral-acceleration budget and a missile slew that never flips; homing 18/18 inside the gate, command shots 37° / 51° down on target. Bots-only balance is still T 63-73 % (cause found: the one-a-side rule, see "Balance") **Overhaul 3 (17 Dec 2026, balance track; [OVERHAUL_3.md](OVERHAUL_3.md)):** the one-a-side cause above was a 40-seed chance result (three a side gives 64 % on 80 seeds). The cause is that an AI helicopter crew costs its side bots on the ground; the AI Apache now flies solo with the pilot on the chin gun, and an AI gunner leaves at once when his helicopter is shot down. Bots 50 % T on the default 40 seeds (56 % pooled over 220 rounds), mixed 53 % unchanged (SCRIPT.md "Fix pass 2 balance") |
| 3 | Apache cockpit camera broken | Pilot eye moved to `EYE_ABS = [158, 0, 112]` in the nose frame: just ahead of the windscreen, 27 u above the nose top, measured from `apache_lod0.smd` (heli). | simulated (heli sim: eye at (158, 0, 112)), needs in-game check |
| 4 | Better skins, by class and side, pilot skins | `CONFIG.SKINS` per side, 8 keys (RIFLEMAN, ASSAULT, SUPPORT, SNIPER, RTO, AT, ARTILLERY, PILOT) (skins). `applySkin` checks every 8 ticks and uses only models a cache prop holds (game). The CT sniper wears the stock SEAL boonie agents (`ctm_st6_variantn`, `ctm_diver_variantc`, cache props 8-9). The navy-shirt `us` model is out of every list. After a SetModel the hidden-seat scale and the tint are re-applied (integration). The AAA step needs downloads: an 8-item shortlist in SKINS.md, not downloaded. 5 more models are staged in `SKINS_NEXT` (off). | **SHIPPED (16 Dec 2026, after the fix pass)**: 11 Rising Storm 2 shadow conversions, picked by skink52 from contact and hit box sheets; per-class lists in `06_cfg_skins.js`, cached (17 cache models), mock overhaul2: 27 players in their class skin. Details: docs/SKINS.md "Shipped (mv-0.9)". Compiled with mv-0.9; not seen in game |
| 5 | Pilots get a Five-SeveN (CT) / Tec-9 (T) | Pilots are issued the Tec-9 / Five-SeveN instead of the default pistol, with the era pistol as a fallback if CS2 refuses the class (game + heli). They also get a medi-shot at the deploy, which is kept through seats like the grenades. | simulated (mock: Five-SeveN and medi-shot after the Apache, Tec-9 after the Mi-8TV; heli sim kit check), needs in-game check. **Fix pass:** `pilotKit` takes the era pistol away only when the pilot pistol is really in hand: with the class refused (`MOCK_REFUSE=weapon_tec9,weapon_fiveseven`) a bailed-out pilot keeps the Glock / P2000, not a knife alone |
| 6 | `!class` popup cut off; lower on screen | New bottom-centre popup `mv_cls` (hud): 700 x 252 at y 740, 6 lines of 56 characters, own class lit amber, times out. `!class` lists the classes, `!class <name>` and the briefing picker show a card (game). Chat is not used. The 22 HUD-O2 ids were pasted into SCRIPT.md's contract (integration). | simulated (mock: popup shown, 6 lines ≤ 56 characters, own class lit, the card, timed out, **0 chat lines**), generated (hud_check: 17 states, 0 problems, text-fit check), needs compile (panorama), needs in-game check |
| 7 | Aid station at each flag: medi-shot every 60 s, on capture; pilots spawn with one | A crate, cot and pack at each flag (world-geo), 200-560 u from the pole; `LAYOUT.aid` gives the crate and the pickup spot. Walk within 80 u of either at a flag your side holds: one medi-shot, 60 s cooldown (prompt + HUD pill), one free for each capturer, none at an enemy flag. Bots under 60 hp heal 50 in an owned circle (game). `aidState` pill (hud). Integration: the pickup also counts from the prompt spot. | simulated (mock: pickup, cooldown prompt and pill, next one after 60 s, none at an enemy flag, 2 capturers each given one; pilot deploy medi-shot), generated (5 posts, check_play reachability), needs compile (map), needs in-game check. **Fix pass:** the HUD pill is hidden (`aidState -1`) while a medi-shot is carried or when the side holds no flag with a station (it read READY). Aid D: the cot is placed only where a 64-u disc 72 u beyond it is free, which reopens the 48 x 224 u slot check_play 1 found behind the crate |
| 8 | Sandbag backfaces; dodgy collision near flag A | **Backfaces (look):** the sandbag bag winding was flipped; all 8 walls and their LODs rebuilt, 0 inverted parts. New `mv_mesh_audit.py`. **Collision:** new multi-piece convex hulls with open doorways for 9 models (doors 78 u high); share of hull surface more than 10 u from the visual mesh: hooch 52 → 9 %, camp_hut 57 → 3 %, haystack 67 → 0 % (look). The world-side cause: every hooch had a player clip over its whole bounds, which stopped a player 24-44 u short of each wall. It is now a roof cap only (world-geo). New check_play 12: world-clip invisible walls 5 → 1, sham doors 15 → 3, snags 361 → 286. | generated (mesh audit 197 models: 19 bad, all far-LOD folds / zero-area triangles in converted sources, listed in ASSETS.md; check_play 12), needs compile (models, map), needs in-game check. **PARTIAL (fix pass, plainly):** done for the hooches / huts near flag A and the sandbag walls. Still open: 32 models with hulls more than 10 u from the visual (t54 164 u, school 65, bunker_large 60, m113 / heli_wreck / m101 single boxes 65-71 % off, ox_cart shafts without hull), 286 snags, 3 sham doors (T camp hooches at (-3990, 3500) and (-4280, 3720), village hooch at (8, 1874)), solid bunker interiors **Overhaul 3 (17 Dec 2026, collision track; [COLLISION.md](COLLISION.md), [OVERHAUL_3.md](OVERHAUL_3.md)): generated / simulated, pending compile and in-game.** 72 models with hulls fitted to the drawn mesh (`tools/hull_fit.py`), multi-slab GMod hulls split one file per piece, 56-u hut doors, enterable bunkers with the floor on the ground, hut placement rule (lift / turn / skip), the school door shut on purpose |
| 9 | Delete bomb sites A and B | `make_map` drops `func_bomb_target`, hostage and rescue entities (`mv_entities.DROP_CLASSES`); check_world 1 fails if one comes back (world-geo). The script never used them; `mp_give_player_c4 0` stays. | generated (check_world: bomb sites 0), needs compile (map) |
| 10 | More underground | A T gallery of 1,770 u from the camp network to the village west yard, 712 u from flag C (`mv_tunnel_4`). A CT timber-framed sap of 2,297 u from the firebase wire to the crash-site terrace, 553 u from flag E (`mv_tunnel_5..6`), with 3 fighting positions (world-geo). The script reads 6 portals (integration). | generated (check_play 11: 890 samples on 6 galleries, worst clearance 76.3 u, steepest floor 35.5°; route balance AD 1.01, CE 1.06, BB 1.05), needs compile (map, nav), needs in-game check. **Fix pass:** the galleries get their own exposure: non-master post-processing volumes (same grade, max exposure 2.0) along every roofed gallery piece, so the 1.35 cap of the valley does not darken them |
| 11 | Performance; period film look, alive and jungly | **Perf (world-geo):** banyans more than 700 u from walking areas cast no shadow; low mid-size dressing fades at 3,600-4,400 u. Sun-shadow casters 1,542 / 11.05 M → 1,387 / 9.89 M triangles. **Look (world-look):** `mv_post.py` writes a 1968 film grade (`postprocess/mg_monsoon.vpost`: teal shadows, amber highlights, bloom 1.25 at threshold 2.2; mid-grey moves only 1.97 %). `env_gradient_fog` haze (450-9,000 u, at most 42 %) replaces an `env_volumetric_fog_controller` that CS2 does not have. Exposure 0.6-1.35. Steel planking (PSP) on the helipads at 360 px/m. | generated (check_world 10: 6,906 statics, drawn avg 15.59 M / max 17.45 M, shadow casters within 4,000 u avg 3.83 M, 18 particles), needs compile (map, vpost, materials), needs in-game check (FPS, grade). **Fix pass, plainly: a shadow-only performance pass.** LOD0 triangles rose (18.61 M → 18.76 M) and the average drawn too (15.45 M → 15.59 M); with `r_shadows 0` it saves nothing. The performance half of point 11 is OPEN (banyan LODs / impostors or an in-play fade on dense jungle; SKYBOX_PERF.md) **Overhaul 3 (17 Dec 2026, perf track; [SKYBOX_PERF.md](SKYBOX_PERF.md) "Overhaul 2 perf track", [OVERHAUL_3.md](OVERHAUL_3.md)): generated, pending compile and in-game.** Our own LOD chain for the 6 stock banyans (`tools/lod_banyan.py`) and hidden faces cut from the 8 sandbag walls; drawn with LODs (the new LOD-aware check_world 10) 11.02 / 12.78 M → about 7.75 / 9.05 M avg / max (numbers of the regenerated map in OVERHAUL_3.md). **Overhaul 3 fix pass: not met.** That figure assumed 25 u per LOD threshold unit; with exact banyan LODs it is 8.33 / 9.66 M, at 50 u 9.96 / 11.83 M, size-scaled 10.58 / 12.01 M, plus 1.93 M of 3D skybox. Met only if CS2 switches at 25 u per unit; the calibration is a Playtest 5 line |
| 12 | Dirt too shiny, raised dirt worst | Our own copies of the two terrain blends (`mv_ground.py`, look): mud roughness 0.49 → 0.80, wetness 0.30, puddles only in hollows; earth props' wetness 0.8 → 0.3 with rougher crowns. Integration: `mv_terrain` now uses them (`MV_VALVE_GROUND=1` goes back). Raised dirt is painted dry: anything 3-12 u above its 100-u neighbourhood gets up to +0.65 dry-mud weight. Raised points in the paddies average 0.72 → 0.93; the rest barely moves (0.873 → 0.880). | generated (asset check: blends resolve, 0 missing; check_play reads the new terrain), needs compile (materials, map), needs in-game check. **Fix pass:** the dry-dirt term and the slope now come from the global height (a fixed 100-u box, central differences), not the tile array: the grass / mud seams on 512-u tile lines are gone on same-size tiles (worst blend step across a shared edge of the paddy tiles: 0.66 → 0.00, measured on 34 edges; 0.13 left where the cell size changes) |
| 13 | Pink/black texture near the west river: failed waterfall | Cause (look, `mv_asset_check.py`): the curtain is 7 copies of de_anubis `water_wall02`, whose compiled material names two hr_massive textures CS2 no longer ships. An addon material at the same path (`mv_tiles.py waterfall`) uses kohztec's waterfall texture, rotated to the model's UVs and scrolling down. | generated (asset check: 219 referenced assets, 0 missing), needs compile, needs in-game check (scroll direction). Private use only: kohztec's texture is a CS:GO community map's. **Fix pass, checked offline:** the anubis curtain's U runs up the model (U vs height correlation +0.998, Source 2 Viewer glTF export) and Valve's own material scrolls +0.35 U/s, so +0.45 U/s moves the water down. Whether an addon material at a stock path wins over pak01 is still for CS2 to show; fallback: retarget the props to `materials/mv/water/mv_waterfall.vmat` on an own copy of the model |
| 14 | Grid squares and flag names clear on the minimap | The grid and flags now go on their own layer, drawn after the vignette and grain (hud). The grid stays 16 x 16 (800 u, A-P / 1-16), the same as `!pos` and the artillery board. Every square is named in its corner (12 px, outlined), with edge bands for the letters and numbers. Flag discs carry a 24 px letter and name plates such as "A  PADDIES". Re-run on the final layout (integration). | generated (`make_radar.py`; flag-on-radar assert; `out/radar_preview.png`), needs compile (radar vtex), needs in-game check (readability at your `cl_radar_scale`) |

## Integration fixes (this pass)

- **Missiles and the Mi-8TV gun** (the heli track's item b, not done there): `CONFIG.HELI.MSL` and per-model `MSL` in `04_cfg_heli2.js`;
  the missile block in `30_heli.js`; the `uiMissile` wrapper (`10_util.js`); "MSL n" / "MSL RE-ARM" on the helmet weapons line
  (`70_hud.js`); 8 stats; the `msl_b`, `seek` and `stop` emitters (`mv_entities.py`, 19 roles a side).
- **HUD contract:** the 22 HUD-O2 rows and the classPopup / aidState / missileState API in SCRIPT.md. `mv_hud.py` reports 200 ids
  (contract 200), 437 pictures, 17 states, 0 problems.
- **Game:** `mv_tunnel_` 3 → 6. `applySkin` re-applies the hidden-seat scale and the tint after SetModel. Aid pickup also counts from
  the prompt spot. The AI director picks no dead airframe and releases a bot pilot whose only helicopter is down. A pilot's medi-shot
  is given at the deploy, not again at the exit.
- **World:** the mirrored free guns the game track asked for are `mv_mount_9`, a DShK at flag A at (-2850, -780), 857 u from its flag,
  and `mv_mount_10`, an M2 on the north bank at B at (-459, 918), 810 u from its flag (`mv_places.mirror_guns`). The two stock agents
  are in `out/cache_models.json` (cache props 8-9; the two wrecks share one model, so 9 props). `mv_terrain` uses `mv_ground`'s
  blends, and raised dirt is dried.
- **Checks:**
  - `check_play` told terrain from world meshes by Valve's blend name, so with our own blend it saw no terrain: water and terrain
    failed. It now accepts the material mv_terrain uses, and its scene cache is keyed on it.
  - `mv_asset_check` read numeric vmat values ("2.0") as texture paths and cut `agents/` and `weapons/` off model paths: 5 false
    misses, now 0.
- **Mock (`test/mock.mjs`):**
  - New scenario `overhaul2` (below).
  - WEAPONS gains the Tec-9, Five-SeveN and healthshot (`MOCK_REFUSE=` can refuse a class to test fallbacks).
  - The emitters are OPTIONAL.
  - Older scenarios keep 3 helicopters a side (`PER_SIDE 3`, `RESPAWN 45`). `MOCK_ONE_A_SIDE=1`, `scenario=overhaul2` and
    sim_balance run the shipped one-a-side setup.
  - Seed-fragile set pieces fixed:
    - flight-envelope heading and the CCIP ground check
    - a free AT kit
    - the next free seat in "two on one seat" and in "afk"
    - the AFK pilot not on an engine-out airframe
    - "spawn modes" waiting through a round end
- **Heli sim:** a missiles scenario; the pilot-kit check counts the medi-shot the deploy gives.

## Tests (integration, 16 Dec 2026, final tree)

Each command over 2 minutes ran under the hang watchdog (logs in `out/logs/`).

| Command | Result |
|---|---|
| `make_map.py` (previous generated vmap as base and prev) | 714 s (expected ~800), 7,912 entities, user_edits `[]`; mirror guns placed |
| `check_mesh.py` | 1,889 meshes, 0 bad |
| `check_world.py` | clean: contract 469 names, 0 wrong (mounts 10, cache 9, bomb sites 0); 6,906 statics |
| `check_play.py` | clean, 12 checks (177 s): 0 unreachable, 8 jump-out pockets, tunnels 890 samples worst 76.3 u, roads ≤ 16.1° |
| `mv_mesh_audit.py` / `mv_asset_check.py` | 197 models, 19 bad (known, ASSETS.md) / 219 assets, 0 missing (4 addon materials not yet compiled) |
| `make_radar.py`, `mv_hud.py --no-art` | done (about 2:20) / 200 ids, 437 pictures, 17 states, 0 problems |
| `build_script.mjs`, `tsc`, `api.py --strict`, `tscheck.sh` | 18 files, 6,321 lines / 0 / 0 problems / OK |
| `mock.mjs 32 600`, `4 600`, `64 600 humans=32`, `32 300` | PASS (0.256 ms/tick avg at 32; 0.275 ms, 1 tick over 8 ms at 64) |
| `churn`, `edge`, `reload`, `restart`, `review2`, `review3` | PASS |
| `pt1` and `pt1` with the legacy chat flags, `weapons`, `overhaul1` | PASS |
| `overhaul2 humans=20` (3 seeds), `scenario=heli`, `'cfg.HELI.MODEL="arcade"'`, `mock_heli_sim.mjs` (15 scenarios) | PASS |
| `sim_balance.mjs 40 32` (bots + mixed) / `seed0=1001 set=bots` | mixed T 53 % (target 45-55: met; was 20-23 %), bots T 65 % / 68 % (target missed; was 55-57 %) |

**Balance note.** The mixed set (human drivers + bots), which stands closest to a real server, is now even: T wins 53 %, from 23 %.
The causes are the game track's flag-tied free guns and base-gun falloff, plus the two mirrored guns. The bots-only set swung the other
way, to 65-68 % T. Missiles are rare in it (3-4 kills in 40 rounds). The likely cause is the new T-side guns, which AI gunners man well.
It was not retuned in this pass: Playtest 4 decides. The first lever is `MOUNT.FLAG_TIE`, or dropping `mv_mount_9`.
**Overhaul 3 (17 Dec 2026):** retuned by AI behaviour, not stats: bots-only 50 % T on the default 40 seeds, 56 % pooled over 220
rounds; the cause was the AI Apache crew costing CT infantry ([OVERHAUL_3.md](OVERHAUL_3.md), SCRIPT.md "Fix pass 2 balance").

## Fix pass (16 Dec 2026, after the review of overhaul 2)

30 findings from four reviewers (heli, game, world, look lenses; several are the same finding seen twice). Each was checked against the
code. Simulated / generated only, like the rest of this page.

| # | Finding (lens) | Verdict | What changed |
|---|---|---|---|
| 1 | Missiles reuse the gun slew: a lock behind leaves backwards, 30-135° off the nose misses (heli, high) | **fixed** | `mslSlew` limits the turn at every angle (perpendicular axis when antiparallel); lock only inside `GATE` 35° of the nose (`NOSE ON TARGET`); turn rate from `LAT` 2100 u/s² capped at 140°/s. Heli sim: a target 90° off is never locked; 18/18 homing shots hit at 0-30° off, 800-3,000 u, crossing 0 / 500 u/s; a forced shot at a target behind leaves 10° off the nose |
| 2 | SHIFT is free look, fine collective and missile mode at once (heli) | **fixed** | Seeker always on in flight; SHIFT + MOUSE1 = missile only at a LOCK, otherwise rockets; double-tap SHIFT = MSL ARMED for command shots. Mock: SHIFT + MOUSE1 unlocked fired rockets, no missile; the double-tap armed once; armed MOUSE1 fired a command-guided missile and no rockets |
| 3 | Engine sound states out of step: loop over the start, stop late, whine after a round reset (heli) | **fixed** | States follow the engine command (`h.wantSpin`): loop `START_LOOP` 3.0 s after the start, stop on the commanded shutdown with the loop off 0.35 s into it, `heliAudioOff` in `respawnHeli` / `recallHeli` (covers `resetRound`). Heli sim "engine sound timing" |
| 4 | `pilotKit` undoes equip's pistol fallback: a knife only (heli) | **fixed** | The era pistol is taken only when the pilot pistol is really held. `MOCK_REFUSE=weapon_tec9,weapon_fiveseven ... scenario=overhaul2`: PASS, the pilots hold the Glock / P2000 (was FAIL 2) |
| 5 | Command guidance cannot reach steep points; crosshair point ignores helicopters (heli, low) | **fixed / rejected in part** | `CMD_RAIL` 35°, the speed-tied turn, `TOO STEEP` past `CMD_GATE` 60° (missile kept). Heli sim: 37° down lands 3 u off, 51° down 11 u off (were 414 / 966 u long). Rejected: steering an unlocked missile onto a helicopter. That is what the lock is for, and a command missile that passes through a helicopter still hits it (`tickRockets` tests every enemy hull) |
| 6, 9, 16, 26 | `test/mock_point_script.mjs` edited (hard rule) (all lenses) | **fixed** | Reverted to HEAD with `git checkout`. Nothing passed the 4th `silent` argument; every mock run below is on the HEAD engine |
| 7, 13, 20, 27 | Point 4 (skins) not delivered (all lenses) | **true; reported, not fixable here** | Converting and reviewing player models needs review.py verdicts from skink52, and the AAA set needs downloads. Tracker row 4 now says OPEN; the no-download next step is written there and in NOTES.md |
| 8 | Missile cues: tones on the shooter's hull, the cue lingers after leaving, no tones from bots (heli, low) | **fixed / documented** | `uiMissile` off in `leaveHeli` (pilot seat); the AI sets `mslSt`, so its tones play; the 0.045 s same-state throttle (about 3 ticks, 23 u at 500 u/s) kept. The shooter-hull tones are a CS2 limit (no per-player sound), written in HELI_SIM.md; an optional `mslwarn` role loops on the target's own hull while it is locked / inbound (no emitter yet: request) |
| 10 | `!uniform` restore regression: the old side's agent after a team switch (game, low) | **fixed** | `applySkin` takes `stockModel` again at every non-skin model; the team switch clears it; `!uniform` checks the pawn's team |
| 11 | Bots-only balance 65-68 % T, blamed on mount 9, `FLAG_TIE`, `botAid` (game) | **true number, wrong cause; not retuned** | Ablations (40 seeds each): no bot heal 73 %, no mount 9 65 %, `FLAG_TIE` 0 65 %, three helicopters a side 53 %. The cause is the one-a-side rule. Tried Apache 140 hp + 24 rockets (63 %) and CT respawn 35 s (68 %): no fix within noise. Left for Playtest 4; the mixed set is in band. New levers: `MOUNT.SKIP`, `HELI.RESPAWN_TEAM` (both off). SCRIPT.md "Overhaul 2 balance" **Overhaul 3:** the one-a-side cause was wrong (80 seeds: three a side 64 %); fixed by the solo AI Apache and the gunner release, see [OVERHAUL_3.md](OVERHAUL_3.md) |
| 12 | The aid pill says READY while a medi-shot is carried / no flag held (game, low) | **fixed** | `drawAid(p, pawn)` sends -1 in both cases. Mock: the pill hidden while carried |
| 14, 19 | Point 8 (collision) only partly done (game, world) | **true; reported** | Tracker row 8 says PARTIAL with the list. The 32 hulls, 3 sham doors and the bunker interiors stay as requests to the look track |
| 15, 24, 29 | 30 stale `test/_run_bal_*.mjs` files (game, world, look) | **fixed** | No node process was running; deleted; `test/_run*.mjs` in `.gitignore` |
| 17, 25 | Raised-dirt paint per tile: seams on the 512-u lines (world, look) | **fixed, and one more cause** | `raised` from the global height over a fixed 100-u box (5 x 5 samples). The tile-edge slope (`np.gradient`'s one-sided edges) made seams of its own: the slope is now central differences of the global height. Paddy-tile shared edges, 34 measured: worst blend step 0.66 → 0.00 on same-size tiles, 0.13 where the cell size changes |
| 18 | New pocket behind the aid D crate (world, low) | **fixed (generated)** | A cot is placed only where a 64-u disc 72 u beyond it is free and its whole footprint is on the crate's floor (within 6 u); at D the first side closed the gap to the temple pillar and the other side stood buried in the platform, so D has no cot. check_play: the D pocket gone, 0 buried |
| 21 | "Performance pass" not supported by the numbers (world, low) | **true; reported** | SKYBOX_PERF.md and tracker row 11: a shadow-only pass; the performance half of point 11 is open |
| 22 | Waterfall scroll axis assumed, override precedence unverified (world, low) | **checked offline / still for CS2** | Source 2 Viewer glTF export of `water_wall02`: U correlates +0.998 with height, so U runs up the curtain; Valve's own `water_falling02` scrolls +0.35 U/s (read from the vmat_c); ours +0.45 moves the water down. Override precedence can only be seen in CS2 (Playtest 4 line; fallback in row 13) |
| 23 | `libsync check`: ORIGIN CHANGED for create/check_play.py and create/gmod_assets.py (world, low) | **true; request** | Outside this project folder. Port the generic parts of check_play check 12 and gmod_assets `lods` into `create/` and `ack` them before the commit (also `create/sim_balance.mjs`; `libsync check` reports 8 problems) |
| 28 | `classCard` cuts to 5 lines: ASSAULT with a note loses its limit line (look, low) | **fixed** | `CONFIG.HUDCFG.CLS.LINES` (6) lines; with more, the smoke line folds into the grant line |
| 30 | Exposure max 1.35 darkens the new galleries; nothing checks them (look, low) | **fixed (generated) + check** | Non-master `post_processing_volume`s along every roofed gallery piece (same grade, max exposure 2.0), kept only where the ground over the whole box is 8 u above it. Playtest 4 checklist line |

Files: `src/04_cfg_heli2.js`, `src/20_players.js`, `src/30_heli.js`, `src/50_mounted.js`, `src/60_conquest.js`, `src/90_main.js`,
`tools/mv_terrain.py`, `tools/mv_places.py`, `test/mock.mjs`, `test/mock_heli_sim.mjs`, `.gitignore`, docs. `test/mock_point_script.mjs`
reverted.

### Fix pass tests

Everything below is **simulated / generated**: nothing compiled, nothing seen in CS2.

| Test | Result |
|---|---|
| `node tools/build_script.mjs` | 18 files, 6,414 lines |
| `npx tsc -p test/tsconfig.json`; `create/test/api.py --strict --check`; `create/test/tscheck.sh` | clean; 0 invalid, 0 deprecated; OK |
| `node test/mock_heli_sim.mjs` | PASS, 17 scenarios (2 new: "missile gate, off-boresight homing, steep command shots", "engine sound timing") |
| mock suite, each run under the watchdog: 32 / 4 / 64 (humans 32) players 600 s, 32 300 s, churn, edge, reload, restart, review2, review3, pt1, pt1 + legacy chat, weapons, overhaul1, heli, `HELI.MODEL="arcade"` | all PASS |
| `scenario=overhaul2 humans=20`, seeds 7, 11, 23, 31 | PASS (seed 23 first failed on the timing of the seat-line check, not the feature: the line is redrawn on its own beat; the check now waits up to 2 s) |
| `MOCK_REFUSE=weapon_tec9,weapon_fiveseven ... scenario=overhaul2` | PASS (pilots keep the Glock / P2000) |
| `test/sim_balance.mjs 40 32` (both sets) | bots 65 % T, mixed 53 % T, 0 crashed (ablations: SCRIPT.md "Overhaul 2 balance"); overhaul 3: bots 50 %, mixed 53 % (OVERHAUL_3.md) |
| `make_map.py` (regenerated twice, 23 min and 15 min, watchdog) | 7,928 entities, 84 MB |
| `check_mesh.py` | 1,908 meshes, 0 bad |
| `check_world.py` | clean |
| `check_play.py` | clean (12 checks); 7 stuck pockets, all jump-out, none at D; 0 buried; check 12 unchanged (32 hulls, 3 sham doors, 286 snags) |
| paddy tile seam measure (scratchpad script over `mv_terrain`) | worst blend step on 34 shared edges 0.66 → 0.00 (same-size tiles), 0.13 (cell size change) |
| `make_radar.py` | regenerated; all 256 squares named, flags as discs with name plates (looked at full size and zoomed 2x) |
| `hud_check.py` (17 states) | 0 problems |
| `mv_asset_check.py` | 218 assets, 0 missing; 2 addon materials not yet compiled (`water_falling02`, `mv_psp`: in the compile list) |

## Exact compile list (nothing below has been compiled)

Before you start:
- `cs2.exe -tools` must not be open on mg_monsoon.
- No `slime_server.lock` may be present.
- Never run resourcecompiler with `C:\source1` as the working folder.

Deploy with `python -I tools/deploy_monsoon.py` (dry run, then `--apply`). Generated content is in `out/addon`.

1. **Panorama:**
   - `panorama/layout/custom_game/mg_monsoon.xml` and `panorama/styles/custom_game/mg_monsoon.css` (200 ids, 1,861 rules).
     Check for "compiled": a failed layout is ignored silently.
2. **HUD pictures:** `panorama/images/custom_game/mv/*.png` (437; 12 new, `pl_end` redrawn).
3. **Minimap:**
   - `panorama/images/overheadmaps/mg_monsoon_radar_psd.png` + `.vtex`
   - game side: `out/game/resource/overviews/mg_monsoon.txt` (values unchanged)
4. **Script:** `maps/scripts/mg_monsoon.js` (mv-0.9, 6,414 lines after the fix pass). Rebuild with `node tools/build_script.mjs` just before the deploy.
5. **Sounds:**
   - `sounds/mv/*.wav`: 74 files, 26 MB, 36 of them new or changed. The overhaul-1 `heli_rotor`, `heli_gun_1..3` and
     `rocket_launch_1..2` are retired; clean them with `tools/clean_stale.py`.
   - `soundevents/soundevents_addon.vsndevts` (the mg_monsoon block, 49 events).
   - Restart CS2 or the tools afterwards: a failed sound load can stay cached.
6. **Models:**
   - `models/mv/sandbag_w_*` (all 8 walls) and their LODs
   - every `models/mv/ext/*` (LODs re-decimated)
   - new LODs: `supply_crate`, `khmer_tower`, `khmer_gate`, `c123_fuselage`, `c123_engine`, `french_bunker`, `stone_stairs`,
     `root_wall`, `paving_slabs`, `enclosure_wall_ruin`, `fallen_blocks`, `khmer_pillar_broken`, `parachute_silk`
   - hulls, earth shader, PSP: `hooch_a`, `hooch_b`, `hooch_c`, `camp_hut`, `haystack`, `gp_tent`, `culvert_bunker`,
     `bunker_large`, `bunker_small`, `pig_pen`, `punji_stakes`, `psp_pad`
7. **Materials:**
   - `materials/mv/ground/mv_blend_mud_grass.vmat` and `mv_blend_rock_moss.vmat`, with their textures
   - `materials/models/mv/stock/mv_mud.vmat`
   - `materials/models/mv/tile/mv_psp.vmat` + `mv_psp_color/normal/rough/ao.png`
   - `materials/de_anubis/models/unique/water_falling02.vmat` (the addon override) and `materials/mv/water/mv_waterfall.vmat` +
     `mv_waterfall_color/trans.png`
8. **Post-processing:** `postprocess/mg_monsoon.vpost`.
9. **Map:** `maps/mg_monsoon.vmap`, a **full compile**, about 55 min, with `build_maps.ps1 final mg_monsoon` under the watchdog.
   Everything changed:
   - geometry: two new tunnel meshes, 794 terrain cells cut, the terrain on the new blends
   - vis hints, nav (about 14,600 areas estimated), lighting
   - entities: aid posts, mounts 9-10, 38 heli sound emitters, cache props 8-9, haze, exposure, no bomb sites
   - fix pass: the terrain paint (blend weights and tints on every tile), 19 tunnel exposure volumes (`post_processing_volume`,
     non-master, `postprocess/mg_monsoon.vpost`), the aid-post dressing at D (no cot)
   - The content addon's vmap had no Hammer edits (`user_edits.json` is `[]`).

Not needed: the 3D skybox map, weapons, player models (the stock agents come from CS2).

## Not done / handed on

- **Skins at AAA quality** need the Workshop downloads in SKINS.md (8 candidates, mostly Rising Storm 2 rips, private use only). Nothing
  was downloaded.
- **Converted models' collision:** 32 models still have hulls more than 10 u from what is drawn (check_play 12; worst t54 164 u). Next:
  m113, heli_wreck and m101 multi-piece hulls.
- **Bunker interiors:** the floor inside the bunkers is still solid.
- **Aid crate model:** a red-cross aid crate is wanted in place of `supply_crate`.
- **Sham doors:** 3 remain, blocked by things placed in front of or inside them.
- **Minimap:** it does not show the new tunnel mouths or the aid posts.
- **Balance:** the bots-only set is not retuned (see the note above).
