# Changelog

- 2026-12-31 [create] Garry's Mod player models (`create/playermodels/`): the 19 League champions of `lol_pack` rebuilt. No more "crazy bone weight count 40" (a wrong strip header in the hands), first-person hands compiled by studiomdl and filled to Valve's (closed fists), Valve's twist bones, jiggle bones on hair, capes and coats that hang by gravity and lie on the floor on a dead body. New `gmodview.py`, `gmodjiggle.py` and `gmodtest.py` (tests in the game on a hidden desktop); how: [gmod-playermodels.md](docs/creation/gmod-playermodels.md#crazy-bone-weight). Smoothing (`even`) keeps the two legs and the seams apart. Seen in the game in single player; uploaded (Workshop 3835801300, public).
- 2026-12-30 [monsoon] mv-2.13: the support's ammo crate was an ERROR model on a server (no entity of the map held the model the script spawns), the pilot's gun on the loading screen, `!armory` in the class card, `!help` and `!controls`. Uploaded.
- 2026-12-30 [cs16] Two more Counter-Strike 1.6 maps, `cs16_inferno` and `cs16_aztec` (`tools/build_new.sh`); Aztec with its river, plants, rain and thunder (`tools/extras16.py`); 1.6's random wall tiles; radars without holes; the finish of every surface from 1.6's `materials.txt` (matte roofs), also on dust2, train and nuke. The two new maps were seen in CS2; all five uploaded.
- 2026-12-30 [create][monsoon][trenchwarfare][coldfront] Smaller downloads: Monsoon 2.10 -> 1.61 GB, Trench Warfare 1.59 -> 1.18 GB, Coldfront about 1.86 -> 1.58 GB. New `create/texture_shrink.py` (listed pictures to 1024, no map compile) and `create/sky_lods.py` (a 3D skybox without the LODs nobody can see); how to choose what: [workshop.md](docs/creation/workshop.md#download-size). Compiled; Monsoon and Trench compared in CS2, no difference seen. Monsoon and Trench uploaded.
- 2026-12-28 [ttt] `ttt.js` 1.2.6: bodies can be carried again. `Teleport({velocity})` on a `prop_ragdoll` now shoots it out of the map; `Move({velocity})` works (picked up, lifted, turned, dropped and thrown in CS2 with two players). Whatever body the search hint names can be picked up, also when aiming beside the hips. A dead player's own ragdoll is see-through as well as tiny.
- 2026-12-28 [hellmatch] Hats for the marines of Hellmatch 0.2.11 and Hellmatch ZE 0.2.7-ze: 17 voxel hats that the script puts on the marine's head for a server's shop; to try them: `ent_fire fdm_script RunScriptInput hat_test`.
- 2026-12-28 [workshop] Final round of all maps uploaded with full descriptions, checked on Steam: CS 1.6 0.2.5 (nuke and train with their 1.6 lamps), Hellmatch 0.2.10, Hellmatch ZE 0.2.6-ze, racers 0.8.4, TTT 1.2.5 (Skyscraper, Minecraft, Island, Terrortrain), Monsoon mv-2.12 (pilots carry the medic's submachine gun), Trench Warfare build of 28 December. In-game verified with bots or two players, not playtested. The Workshop Manager's Addon Folder field always offers the addon the tools were started with: set it for every item.
- 2026-12-27 [create] Weapon gallery: [WEAPONS.md](create/playermodels/WEAPONS.md), the 171 weapon skins of the maps' shop as transparent studio pictures, and apart from them the 11 better guns a player gets inside a round (800 x 1200, own GPU renderer with the guns' PBR materials).
- 2026-12-27 [trenchwarfare] The final build is prepared: one old mine from dugout to dugout with a charge that blows up, solid room furniture (`tools/check_props.py` finds props without a hull, leaning on nothing or with open backs), 19 shop uniforms as the map's own hidden props, one HUD copy a slot with two-part step classes (8.6 KB instead of 16.5), respawn rules read back and set again. Full gate passes, 49 of 49 scenarios on two seeds, HUD for 64 players over an hour; computed and simulated, not compiled, not seen in CS2.
- 2026-12-27 [create] Gallery of the server shop's looks: [SHOP.md](create/playermodels/SHOP.md) (85 uniforms and class soldiers of the three warfare maps, 8 tank paints, 10 car colours) and [GUNS.md](create/playermodels/GUNS.md) (67 guns and tools, every skin), written by `shoppages.py` from `shop_looks.json`; pictures only, the model files are private. `fpview.py` / `cs2view.py` read a cut-out from `TextureTranslucency` (leaf and straw cards were drawn as solid sheets).
- 2026-12-27 [cs16] nuke and train: the rooms that were black in CS2 never got their 1.6 lamps (skylights, emergency lamps, tubes built as `func_wall`). `tools/relight.py` finds every glowing fixture in the BSP and adds its lamp; `tools/lightgrid.py` compares the floor's light with 1.6; `probecheck.py` reads "up" from the right slice. Calculated, not built yet.
- 2026-12-26 [trenchwarfare] The shop script takes uniforms that lie in the map itself: a model line ending in `.map` was refused before. Shop models go to `models/player/tw/`, the only folder the server plugin announces; the stand-in plugin of the tests now sends the real form (simulated, not in the live map).
- 2026-12-26 [trenchwarfare] The build of 26 December is live: thick, dropped rifle stocks, three skins a gun, lit mines, the server switch for CS2's own guns; pruned from 1,533 to 1,385 MB. In-game verified with one player. HUD layouts are `observable 0` now (a watched player's panels stayed on the watcher's screen on a server with mg_monsoon), and the gate no longer reads a time-out as a failure.
- 2026-12-26 [create][pipeline] Two ideas from alby13/CS2-Map-Generator-Kit (MIT, no code copied): `rcompile.py` reports lights that got no baked shadow slot (`shadow_slots`, with positions and a hint; they were lost among the errors before), and `check_play.py --map out.png --heights` writes the height of every piece of cover on the top-down picture. `check_play.py` no longer stops on a mesh inside a Hammer group. Unit tested; slots read from 120 real logs, heights tried on cs16_dust2 and de_nuketown.
- 2026-12-26 [trenchwarfare] `tools/prune_game.py` also looks the other way round (asked for but missing: HUD pictures, sounds, models, and the radar by the map's name) and stops before moving a file that is asked for (tried with wrong files on the list; nothing moved yet).
- 2026-12-26 [trenchwarfare] `tools/prune_game.py`: lists the compiled files nothing uses, moves them out of the game folder to a store and puts them back (computed; move and restore tried on a copy). Steam description written anew, credits completed.
- 2026-12-26 [trenchwarfare] Next full build prepared (computed and rendered, not compiled): thick, dropped stocks for the four rifles (seen in CS2 before the Winchester's tang was mended), three skins a gun, lamps in the mines that light their own floor (`patch_mine.py`) and a lit listening gallery.
- 2026-12-26 [trenchwarfare][docs] In-game verified in a scratch addon: a map can't replace CS2's first-person hand clips (loaded at the main menu, before the addon); the clip set follows the `weapons.vdata` entry ([gotchas](docs/reference/cs2-gotchas.md)). `build_step33.py --necks installed|thick|original` chooses the rifles' stocks; default is the installed ones.
- 2026-12-26 [trenchwarfare] Next build prepared (computed and simulated, not compiled, not seen in CS2): the four rifles get their first, history-accurate stocks back and CS2's right hand is moved onto them (`tools/hand_pose.py`, `tools/hand_clips.py`), two skins a gun as material groups (`tools/gun_skins.py`), and the server switch for CS2's own guns (`g1.0`).
- 2026-12-25 [trenchwarfare] New mines instead of the old tunnels (two ways down a side, three ways across, a hall in the middle) and charge rooms: ten seconds alone under the enemy's line silence his mortars and gas for a minute. Minimap with grid letters only, wire that runs out, lossless target maps. Compiled; ways in and the charge in-game verified with one player, the rest simulated.
- 2026-12-25 [ttt] `ttt.js` uses the current cs_script API: 28 deprecated `Instance.*` calls moved to `Console`, `Entities`, `GameRules` and `ent.FireInput` with `tools/jsapi.py`; its 10 lines are gone from `create/test/api_allow.txt`. Simulated (all mock scenarios, server off switch included); copied to the four TTT content addons (with skyscraper's current io script), not compiled; not seen in game.
- 2026-12-24 [create][docs] New guide [docs/creation/key-art.md](docs/creation/key-art.md): loading screens and Workshop pictures rendered in Blender from the real map and models (map to Blender, memory, composition, light, exposure, title, install). From Skylark; slides compiled, not yet seen on the loading screen.
- 2026-12-24 [trenchwarfare] skink52's notes on the 23 December build, all in one build (simulated and computed): two communication trenches a side, closed south ends, a wide way to the wood with traces of the war, telegraph line, debris and dirt runways beyond the edge, hand-painted broken signs, real gun racks and new words in the briefing room, small role card and score plank round CS2's own clock, restart into the briefing room, gas after two mortar kills in one life, slower mortars, colliding aircraft, new shell and gun sounds, no rain inside the mine (`projects/trenchwarfare-cs2/NOTES.md`). New gotchas: `pitch_random` is added to `pitch`; the team intro after `mp_restartgame`.
- 2026-12-24 [create][pipeline] Radars are lossless from now on (skink52's rule, CLAUDE.md): `tools/radarvtex.py` writes a radar `.vtex` as `BGRA8888`, one mip, no LOD, never under the picture's size; stage C/D, `navradar.py`, `create/loading.py` and all projects make the same. Before, ports wrote BC7, and the original addons' `_radar.psd` came out as DXT5. `tools/radarfix.py` corrects installed addons and compares every pixel; `release.py` and `ci/check_repo.py radar` stop a lossy one. Run on skink52's PC: 54 radars in 52 addons, every compiled one identical to its picture; not looked at in CS2, and Workshop items change with their next upload. Also fixed: `tools/vtexc.py` read the wrong block for packed mips, so many stock textures were missing or wrong in radar floors and in `pbrmatch.py`'s index.
- 2026-12-24 [create][docs] From mg_monsoon's last rounds, made project-neutral: create/hull_fit.py, foliage_lod.py, lod_gate.py, check_steps.py, gunsight.py, vmapdiff.py, radar_view.py, bake_cubemaps.py, fxpool.js, freespot.js, test/solid_players.mjs; check_play.py can model the bots' nav and find places without a way back. Two prop builds side by side no longer lose entries. Unit tested or Simulated, not seen in CS2; bake_cubemaps.py --go has never run. New docs/creation/lessons-generated-map.md; guide, models, hud, sound, weapons, gotchas and script notes extended.
- 2026-12-24 [trenchwarfare] Three faults from the first look, fixed in source only (simulated / computed, not compiled): a wrong reading of CS2's round clock can no longer end a round after 30 s (mock scenario `clock`), crater scorch layers are cut from the ground's own faces (`patch_dress.py`), rain is stopped by roofs (`p_rain.py`: the particle key `m_nFirstMultipleOverride_BackwardCompat`). Two new rows in cs2-gotchas.
- 2026-12-24 [trenchwarfare] The build of 23 December loads and runs in CS2 (seen on a hidden desktop, one player, no errors): cubemaps baked with `buildcubemaps`, six guns checked in hand, rain no longer falls in the briefing room (`tools/p_rain.py`). Known: crater scorch layers dip under the ground in no man's land (next build), rain still falls in the hangars.
- 2026-12-23 [trenchwarfare] Next build prepared (checked offline, not compiled, not seen in CS2): six guns made in code (the Winchester 1907 replaces the Lewis gun, the two streak rifles swap class), new SPAD VII and Fokker Dr.I with pilots, period mortars, ammunition and field gun, trench kit, a crowded briefing room, wet October ground with dark crater water, brown grass and trees, firing lanes from fire step to fire step, bots only through the server. `tools/look_lib.py` can read the ground without a graphics card (`TW_CPU=1`).
- 2026-12-23 **mg_trenchwarfare fix build:** October trees, matte wood, lit skybox props, darker night, real HUD lettering, one British SPAD; men deployed together no longer stand inside each other; bots walk (`bot_path_require_reachable_goal 0`) and no longer hang on the ladders to the wood. Compiled and looked at in CS2; ladder rule and lettering not playtested. Sight lanes (`tools/patch_lanes.py`) ready for the next build.
- 2026-12-23 [create] Player model library, batch 22: 35 Battlefield 1 soldiers (three Garry's Mod packs) in the list and galleries, now 5,136 models; pictures, sources and credits only, the model files stay private. `listmodels.py` keeps a gallery picture whose source folder has been cleared (it had dropped every "play" link).
- 2026-12-23 [trenchwarfare] The overhaul: the front goes on to the south, mud and wood instead of grey, a low ground mist, four Mark IV wrecks, a timber briefing room, twenty new hidden soldier props, server shop hooks and event credits (`!uniform` is gone), bought grenades come back after a reissue. All offline checks pass; not seen in CS2 yet.
- 2026-12-22 [monsoon] Script mv-1.5: the WarfareMode server shop (18 uniforms, `!looks`) and event credits are in mg_monsoon, `!uniform` is gone, the free PAVN infantryman has a pith helmet. 12 new looks and the helmet model staged with credits; irises for seven older skins; `ms_pavn_officer` reconverted (no bare chest through the tunic when looking up). Nine mock pieces made independent of the seed. Simulated, not seen in CS2; needs an asset build and a map build.
- 2026-12-22 [docs] New docs/creation/map-server-hooks.md: how a map's cs_script reports events to a server plugin through `echo` and gets a player's shop skins back through `RunScriptInput`, with the protocol, safety and anti-farming rules, traps found in review, a test plan and a checklist for a new map. From mg_monsoon's bridge; the payload half is simulated, not yet seen in CS2. The server plugin's own source stays private.
- 2026-12-22 [pc][docs] skink52's PC: `<CS2>\csgo` (extracted CS:GO content, 49 GB) and SteamCMD's GMod downloads moved to F: with junctions at the old paths. New ports' materials land on F: with no extra step. Import and cleanup checked on two maps; stage C and builds not run through it. setup.md, pipeline.md.
- 2026-12-22 [ports] Missing-file sweep over 72 local map addons (what a Workshop upload would lack): fixed mg_bob2 (decal removed), mg_antique_course (model path), mg_smee_tower_cs2 (break pieces), mg_crash_bandicoot_course (unused grass skins), jb_renegade (toilet textures outside the packed folders). Compiled and rescanned clean; not seen in game. ba_jail maps left alone (skink52).
- 2026-12-22 [port mg_pokemon_adventure] Joining clients crashed on a material missing from the Workshop item (`firesmall.vmat` at the addon root); moved to `materials/`, references fixed, rebuilt (compiled; not yet uploaded or seen in game).
- 2026-12-22 [tools] New tools/trainpush.py + tools/trainpush.js: the trainface prototype made into a tool. The trains stay real solid trains; the tool writes each matched train's boxes (one per mesh) into a copy of trainpush.js and adds the point_script; the script pushes a player about to be hit by a leading face just ahead of it, after a swept TraceBox (never into a wall or another train: he is then caught, as by a plain train), and handles template copies and round restarts. Warnings for vertical, diagonal and turning paths. Unit tested (tools/tests/test_trainpush.py, 3) and simulated (tools/tests/trainpush_sim.mjs, 7/7); the trainface test map rebuilt with the tool (make_trainface_test.py --js) is compiled, not yet played. tools/tests/trainface_push.js removed (superseded). Docs: scripted-movers.md "Movers players climb on", tools/README.md, CAPABILITIES.
- 2026-12-21 [tools] tools/tests/trainface_push.js: real solid func_tracktrains, with a script that only keeps players ahead of each train's leading face (look-ahead of one tick + 6 u, then the train's speed). In-game verified on trainface_test, listen server (skink52): pushed instead of caught, standing on the trains fine. The platform is now solid to its faces (the 16 u inset let players stand in the gap while stopped; --inset keeps that version); the start button sends StartBackward. Prototype only: trains listed by hand, no world check behind the player, not in scriptmover yet.
- 2026-12-21 [tools] tools/tests/make_trainface_test.py: a test map (from Valve's addon template) of plain func_tracktrains. In game (skink52): a solid train catches players only on the face it moves towards and releases them once it moves away; its trailing face and sides block normally and players stand on it fine; trains are reset at round start (a logic_auto OnMapSpawn start only lasts warmup). The inset playerclip core (core_plat) still catches players once the core reaches them (top fine): an inset alone fixes nothing. Recorded in cs2-gotchas and scripted-movers.md.
- 2026-12-21 [docs] scripted-movers.md: "Without Python: filling in the script by hand": what to set in Hammer (origin, func_brush Never Solid, mesh physics none, point_script, buttons to RunScriptInput), a worked ping-pong example table (simulated clean with scriptmover_sim.mjs table=), and a field-by-field reference for the table.
- 2026-12-21 [docs][tools] scripted-movers.md: a step-by-step manual setup (install, Hammer prep incl. ping-pong wiring, backup, the commands, a table for reading the dry-run output, build and in-game checklist, later changes, troubleshooting). scriptmover.py: a rerun on a converted map now also converts outputs aimed at the movers that are new since the last run (already-wired Kill outputs are not converted twice). scriptmover.js: with PASS_LOOKAHEAD 0 an end path_track's Reverse no longer counts as a dead end (sim check 1c). Unit tested (11) and simulated (15/15); not seen in game.
- 2026-12-21 [tools] Scripted movers for every func_tracktrain path, not just one-way: new generic template tools/scriptmover.js and a rewritten tools/scriptmover.py (version 2 table). The script now handles back-and-forth (OnPass -> !activator Reverse), loops, corners, dead ends (stop, OnPass again), TeleportToPathTrack / Teleport path_tracks, every train input (SetSpeed, SetSpeedReal, SetSpeedDir, SetSpeedDirAccel with accel/decel, SetSpeedForwardModifier, SetMaxSpeed, Stop, Resume, StartForward / StartBackward / Toggle to max, Reverse, MoveToPathNode*), path_track New Train Speed (No User Control, instant / linear / ease), path_track and train outputs (OnPass, OnTeleport, OnStart, OnNextPoint, OnArrivedAtDestinationNode; the script fires them), several paths in one script, block damage when a push is refused, and placed movers kept across round restart and reload. A pushed player's speed is taken off whenever a mover stops, slows, turns or reverses. Behaviour follows Source SDK 2013's trains.cpp / pathtrack.cpp (OnPass 0.1 s early; start-node train inputs skipped at spawn, so the usual ping-pong works). The tool groups movers by path, reads path_track flags, speeds and outputs and train outputs into the table, names script inputs by what they do (WallSpeed_X kept), keeps the input list on the point_script for reruns, removes moversolid's end-node Kill only where a twin existed, and refuses the older movingwall.js. Without a kill trigger a one-way mover now stops at the path end, as in Source (it used to be removed). Unit tested (tools/tests/test_scriptmover.py, 10 tests, including the tool's table run in the sim) and simulated (tools/tests/scriptmover_sim.mjs 14/14 on seeds 1-4; the Seaside sim 15/15 on scriptmover.js with script=). ba_jail_seaside is unchanged and still runs its in-game verified movingwall.js. Not seen in game. Docs: scripted-movers.md, tools/README.md, cs2-gotchas, CAPABILITIES.
- 2026-12-21 [docs] scripted-movers.md gets an "Extending it: back-and-forth movers" section for whoever extends movingwall.js to reversing trains: the collision code already works in both directions; step() needs a direction and wait state; uncarry() at every turn (it only removes forward speed today); a choice for players pinned at either end; what scriptmover.py would need (Reverse / Start* / Stop inputs, Toggle goes to the brush today, path_track OnPass Reverse turning points, train outputs); the simulator checks to add. Docs only; nothing built or tested.
- 2026-12-21 [monsoon][create] Overhaul 6 finished (mg_monsoon, script mv-1.4; generated + simulated + unit tested, NOT compiled, not seen in game): Playtest 7 feedback in eleven tracks (backfaces, performance / smaller foot area / cover, wall depth, placement, waterfall, ground sheen, sealed briefing rooms + radar + slides; the optional MonsoonMode CounterStrikeSharp plugin, points and unlocks, four classes with ammo crates and helicopter stealing, no knife aboard + skin gate), a balance pass, an integration pass (flag B on the moved bridge, a foot-line play-area rule, stock rifles in the vdata, CT-hill outcrops) and a final fix pass: decal cards in our props lifted off their boards, the well's water, the checkpoint sign and pallet crates (z-fight), the falls' pool rocks, the Workshop title plate off flag B, the outcrops in the AI height grid and the mock world, a unit-agnostic ammo-crate refill (the vdata counts rifle reserve in magazines), VERSION bump, Playtest 8 checklist in TESTING_MONSOON.md, README / Workshop text for the new classes. mv_open_edges.model_mesh now reads SMDs in model space (-y, x, z): check_world 11 / 12 / 15 had turned our own models 90 deg. create/: build_prop hulls='fit' (needs monsoon's hull_fit.py), patch_vmap drop_at, sim_balance raw= / mock=, gmod_assets lods (README rows); libsync push to monsoon and trenchwarfare. cs2-gotchas: csgo_environment_blend's vertex paint z is wetness.
- 2026-12-20 [cs16] r18: the 16 CS 1.6 player models rebuilt in the GMod converter's shadow mode (`projects/cs21.6/tools/shadow16.py`, GoldSrc .mdl -> .npz -> gmod2cs2): own proportions, hit boxes on CS2's joints with the 95 / 80 % cover, stock ragdoll; 1.6 first-person arms kept. Compiled in cs16_dust2 / train / nuke (0 failed), not seen in game; zip in the slime-mg-models release library-2026-12-16.
- 2026-12-20 [ports] Round 3 apply on 26 live port vmaps (each backed up with mapbackup first, then checked against that backup: only the passes' additions, no named entity or I/O connection lost; nothing compiled). laserhurt: 19 trigger_hurt on 5 ports (mg_color_dev 1, mg_faohu_course 10, mg_metal_course_level_2 3, mg_antique_course 2, mg_bob2 3; 8 I/O copied from the lasers). stage D spotbeam: 496 never-solid func_brush spotlight cones on 11 ports. stage D smoke: 212 info_particle_system on 9 ports (30 env_smokestack / env_spritetrail converted in place, the rest from VMF func_dustmotes / env_spritetrail). navseed: 148 point_nav_walkable on 12 ports (de_, jb_, ba_jail_ and 2 ttt_ ports). Held: mg_egypt_course laserhurt (an existing hurt box overlaps the lasers), ttt_minecraft navseed (2 spawns with no floor below), mg_metal_course_level_2 smoke reruns (a 4th VMF smokestack is not in the vmap). Port READMEs get a 20 Dec line each and their cleanup logs; 28 Open lines that `openissues.py --stale --content` lists as fixed are pruned (2 reworded to keep what is still open). Per-port build presets: [recompile list](docs/porting/recompile-2026-12-20.md) (entities for the 14 laser/cone/smoke ports, a full build for the 12 nav seed ports, since only full builds run -nav). Untested: nothing is compiled or seen in game.
- 2026-12-20 [tools] Legacy-port backfill prep. bsp2vmf_lite.py --entities / --entities-only writes a VMF from a BSP's entity lump, so laserhurt, stage D spotbeam and smoke can run on ports whose decompiled VMF is gone (6 of them). laserhurt.py and stage_d.py get --dry-run. laserhurt now also covers damaging env_beams, and a hurt it has just added no longer hides the lasers inside that hurt's bounding box (mg_faohu_course goes from 1 to 10 hurts, mg_metal_course_level_2 from 2 to 3). New assets.py overlay-decals command (writes new files only, never changes the vmap). Stage C lists overlays on stock CS2 materials apart instead of as "vmat not in addon". Dry runs on copies of 20 ports: 17 trigger_hurts on 4 ports, 497 spotlight cones on 11 ports and 223 smoke particles on 9 ports to add; 0 decal materials needed on the 12 flagged ports. Unit tested and dry-run on copies; nothing applied or compiled.
- 2026-12-20 [tools] New report-only tools/openissues.py: matches the ports' README Open lists and the cleanup logs' TO CHECK lines to the pass that fixes each one (PATTERNS: gameplay or cosmetic, and the date the pass became available to maps already cleaned, from git history). An issue counts as done when a later Follow-up pass header, == section or the pass's own log line comes after it. With --content it reads the addon's live cleanup log and checks the deployed map read-only: laser hurts, trigger_gravity / game_ui still there, port_smoke particles, spotlight materials, overlay vmats, skybox_reference. Modes: --table; --plan (dry commands per port: a BSPSource decompile when the VMF is missing, pclocal root, mapbackup, run_pass assets,overlays, stage_d, laserhurt, pclocal apply; nothing is run); --stale (README lines a later pass already fixed). Run on the PC, the plan covers 20 ports: laserhurt 6, spotbeam 11 (496 beams), smoke 10 (163 entities), assets,overlays 8 (44 vmats; that assets rebuilds overlay vmats is Untested), gravity 1, gameui 1. New report-only tools/valvenotes.py: reads CS2's Steam announcements (ISteamNews GetNewsForApp, appid 730, or --file) and flags MAP / SCRIPTING / WORKSHOP / MISC lines that name a cvar, flag, entity class or script call no tracked file mentions; --since. Its first live run flagged 7 lines (reported by Valve, not tested here). Unit tested (fixture ports, synthetic news fixture); no map was edited.
- 2026-12-20 [docs] Findability. CLAUDE.md's routing table gets a "Maps (addon names)" column: mg_hellmatch, mg_hellescape, mg_space_racer/mg_neon_racer/mg_depth_racer, mg_cs2_fighter, mg_trenchwarfare, mg_monsoon, cs16_dust2/cs16_train/cs16_nuke (mg_cs16 marked retired), mg_nanite_temple, mg_ironframe_dunes/sprawl/orbital, ttt_*; README's project table names the maps too. ci/docs_index.py copies them into the docs/index.json routes ("maps"). create/context.py now resolves a map name or a "User says" phrase (Hellmatch, zombie escape, TTT) from the table before it matches folder names or counts README words. docs/reference/cs2-gotchas.md gains a "By symptom" table: 26 everyday symptoms linking 71 rows, which get `<a id="g-xxxxxx">` anchors and no other change. New ci/gotchas_index.py writes data/gotchas.json: 419 entries, each with a short id hashed from its first cell. check_repo gains a "gotchas" check. `python cs2mapping.py gotcha <words>` ranks the rows for a symptom or an error line. Unit tested.
- 2026-12-20 [autoport] After each build, the mapchecks step now runs tools/compiledcheck.py and tools/navcheck.py on the built .vpk (only once the build step has finished and the .vpk exists). Connections the compiled map lost ('io') and compiled references that resolve nowhere ('missing'; --allow-missing lets these through) hold the map. Nav results are notes only: an empty nav is minor, a .vpk with no .nav at all is flagged as a review note, and a spawn off the main island is a review note. A tool that is missing, cannot run or times out is a minor "not run" note. reach.py and perfcheck.py are unchanged. Unit tested (autoport/tests/test_compiled_checks.py); not yet run in a real autoport build.
- 2026-12-20 [tools] Tests for the deploy guards and the default stage C steps (unit tested). tools/tests/test_deploy_addon.py covers deploy_addon's tools_state ('-tools -addon NAME' holds; '-addon NAME_2' does not; -tools with no -addon and a hidden command line are unknown) and main() in temp folders: a Hammer-edited .vmap is KEPT, --strict-vmap exits 5, a base given as sha256 or CRC32 or the last-deploy map is replaced after a backup, --force-vmap, an open tools game exits 3, --lock exits 4, --merge-sndevents. It also covers sndevents.merge. tools/tests/test_stage_c_steps.py covers pbrmatch surface values, visfit box fitting and hint replacement, the stage_c entity conversions, and the pure parts of ropes, steam, particles, beams and ovlquad. No behaviour change. tools/README.md now says that visfit replaces hand-placed visibility_hints.
- 2026-12-20 [tools] mapcheck.py has a real CLI: --help, --json (level / manual_check_required), exit 0 clean (or fixed map written), 1 findings, 2 usage error / unreadable map / no .fgd files found. It used to report clean after checking nothing. It finds CS2 through fgdcat/cs2paths (CS2_ROOT, cs2mapping.toml, Steam library) instead of a hardcoded path, and MCP check_map_problems now errors when there are no FGDs. perfcheck, fgdcheck, visualcheck, reach, release and csgocompat --json now carry level "untested" and manual_check_required. New tools/sweep.py runs navcheck / mapsanity / compiledcheck over every built map and prints the nav sweep table; run on the PC it matched the 20 Dec sweep (65 maps, 49 empty navs, 15 with a nav). Unit tested.
- 2026-12-20 [tools] stage_d.py, run_pass.py and run_c.py now refuse a pass or step name they don't know. They exit 2 with the closest known names (difflib), before anything runs or the cleanup log is written. Before this, a typo such as "probfix" ran nothing, exited 0 and was logged as a follow-up pass that ran. The known lists are stage_d.KNOWN_PASSES and stage_c.KNOWN_STEPS (what run() acts on, plus csgocompat's passes), and a test keeps them matched to run(). New tools/navseed.py and opt-in stage D pass `navseed` (never a stage C step): it puts a point_nav_walkable 8 u above the floor under each T / CT spawn cluster. A spawn within 256 u of a seed, old or new, gets none; existing seeds are kept; a second run adds nothing. It only reports unless given --apply, which saves a mapbackup copy first. Report-only counts: de_nuketown 4 seeds for 24 spawns, ttt_terrortrain 10 for 34, jb_renegade 10 for 78, ba_jail_seaside 11 for 71. Unit tested; not compiled into a port, bots not In-game verified.
- 2026-12-20 [repo] Round 3 audit quick fixes: pipeline.md no longer calls moversolid new (it failed in game 19 Dec) and marks doorsolid unproven, as the tool index does; cs2-gotchas rows for bots standing still on a port (empty nav) and two Valve release-note changes (-allow_round_backup_files, sv_clantags_enabled; checked in the Steam news feed, not tested here); create/context.py finds a project from a map name (mg_hellescape, cs16_dust2...), unit tested; workshop.md upload steps with tools/release.py, linked from QUICKSTART.
- 2026-12-20 [tools] Nav sweep: navcheck over all 65 built maps on the PC (docs/reference/nav-sweep-2026-12-20.md). 49 ports compile an empty nav (no seed), mg_swag_multigames packs none, script-built maps nav only their lobby box (by design where the script moves bots), the cs16 maps are the only full-play port navs. navcheck --lobby: off-island spawns / volumes on holding-room maps (trench warfare, monsoon, fighter, nanite temple) are warnings, not errors. Unit tested; a measurement of the compiled navs, bot behaviour not In-game verified.
- 2026-12-20 [repo] docs/reference/research-backlog-2026-12-20.md: the round 2 findings not built yet (Hammer autosave over VConsole first, then corpus lints, native compiledcheck reader, physcheck, layout search...), each with why it waited, plus the F_SPECULAR correction and notes for other owners. external-tools.md: do-not-use note for the look-alike justarandomfella/cs2-map-mcp, and source1import's last push corrected to 9 Dec 2026 (both checked through the GitHub API 20 Dec). All Untested by us; web reports unless measured.
- 2026-12-20 [tools] New `soundscapes` stage C step / stage D pass (tools/soundscape.py, runs before `soundscripts`). It turns the CS:GO soundscape an env_soundscape uses into Valve's csgo_mega layout: a parent event plus one `.loopN` child per playlooping and one `.randN` child per playrandom (retrigger time, pitch and volume ranges, random position radius 300). It follows nested playsoundscape (volume multiplied, cycles cut) and sets the dsp preset only when exactly one reverb_N preset has that number. Lookup order: the addon (replacing the old one-event copies), stock CS2 event names, the map's own script, CS:GO's VPK, else TO CHECK. `soundscripts` no longer reads scripts/soundscapes_* (it used to flatten each soundscape into one random-pick event). `python tools/soundscape.py --refresh` regenerates the stock name list (gitignored), and `show` previews the events for a soundscape file. Unit tested; Untested in game; existing ports are not re-run.
- 2026-12-20 [tools] Report-only map lints. mapsanity: bombsite_designation_dup, bombsite_place_missing (no env_cs_place Bombsite<letter> round a func_bomb_target; compiled CS2 navs here hold no place names), places_none (de_/cs_ map), nav_markup_unknown_tag (values from the local FGD lists), detail_props (--bsp: the dprp game lump count). mapcheck: use_review (OnPlayerUse -> !caller/!activator, review after Valve's 18 May 2026 change), vts_script (.vts removed 8 Jul 2026, our reading of the release notes), mover_damage (func_movelinear dmg > 0 with mp_solid_teammates 0, reported by the S2ZE porting guide). csgocompat: danglingfilter (filtername/damagefilter naming no entity, reported by WILLELLIW/cs2port with no method given), grenadesub (subclass_name 43-48, reported by the S2ZE guide 1.13), entityhints (radius env_shake -> env_shake_volume); these three are report-only in compat. danglingfilterfix and grenadesubfix are opt-in. New `python csgocompat.py <map.vmap> [--json] [--fix OUT]`. Unit tested; effects Untested.
- 2026-12-20 [known-issues] cs2-gotchas.md: about 20 new or extended rows from the 2026 Steam release notes, the S2ZE Map Porting Guide, Source2Wiki and the local install/FGD. They cover the Workshop VPK folder list (gameinfo.gi AddonConfig > VpkDirectories), ErrorMaterialIsFatalError plus mat_print_error_materials and map_workshop, the new entities (sky_camera_volume, env_shake_volume, point_deathcam_bounds, cs_minimap_volume, radar_element), HUD_TEAMMENU/CHAT_VISIBLE, OnPlayerUse activator/caller, tools-mode script loading and the new console errors, the mp_solid_teammates mover report, vis void clusters and soundscapes, grenade subclass_name, a Workshop Tools RAM workaround, nav place names, and a TO CHECK row for a parented env_beam; all Untested here. scripted-movers.md gains an mp_solid_teammates 0/1 A/B in the in-game test list. tools/release.py reads the install's VpkDirectories and lists planned files outside them (not_in_workshop_vpk, also in --json and PUBLISH.md). PUBLISH.md also gains a "Before you upload" step (mat_print_error_materials, then map_workshop without -tools), and maps/<map>.txt loading text is copied when present. Unit tested; what the upload does with files outside the list is Untested.
- 2026-12-20 [create] Shared binary KV3 reader. create/s2/kv3.mjs now reads node types 26/27 (UINT32_ZERO/ONE) and LZ4 blob frames: blobs are chained frames of up to 16384 bytes decoded into one buffer, after ValveResourceFormat BinaryKV3.cs (MIT). kv3bin.py moved from projects/cs21.6/tools (a shim stays there) to create/s2. It gains a zstd chain (Python 3.14+ compression.zstd, then libzstd, then Node 22.15+), read_block, rerl and a --vpk report, and vpkdir.iter_vpk is new. The create/playermodels tools now import kv3bin from create/s2. New create/s2/kv3write.py writes KV3 v4/v5, *_c resources and RERL blocks for test fixtures (tools/tests/s2fixtures.py); whether CS2 accepts its files is Untested. tools/vmatc.py now reads through kv3bin, so every KV3 version works and Node is needed only for zstd; sync-pc copies kv3bin.py next to it. tools/kv3text.py reads #[ ] blobs, flag:{...}/[...] values and 0x ints. Unit tested on synthetic fixtures, and node --test create/s2/test_kv3.mjs runs in CI. Offline reads of stock files (a measurement, not a test level): kv3.mjs 256/256 sampled pak01 files where 63 failed before; vmatc 586/586 sampled vmat_c where the old reader failed 289 and misread 14.
- 2026-12-20 [tools] New tools/navcheck.py checks a compiled map's nav: islands with area count, m2 and bbox, one-way drops, trap areas you can drop into with no way out, jump links, ladders with no top or bottom area, hiding spots, and with --vmap/--points whether spawns, bomb sites, buy zones and rescue zones sit on the main island (exit 1 if not). navradar.read_nav(full=True) now reads the whole .nav, following ValveResourceFormat (MIT): generation and hull parameters, plus KV3 v4/v5 blocks. It read 27 navs of a CS2 install to the last byte. --expand now defaults to the hull radius and --info prints the generation parameters. rcompile.py now flags nav_small with a hint under 200 areas, warns on --novis for a map with env_soundscape (reported by Source2Wiki, untested here), and adds map --navcheck and map --dry-run --json. Unit tested; read on stock navs; bot behaviour not In-game verified.
- 2026-12-20 [create] Layout analysis. New `create/layout_metrics.py` works on a gen_layout plan or a map's walk graph and reports loops, spawn-to-site edge-disjoint routes, eccentricity, betweenness chokes, dead ends, free space and mirror symmetry; definitions from de Donato et al. 2026, Pech et al. 2011 and Sentient Sketchbook 2013, reimplemented. `create/spread.py` gains `--territory`: safe areas and area/exploration balance after Cachia, Liapis & Yannakakis (AIIDE-15, Cube 2 bots), with the safety normalisation adapted, plus the line of scrimmage on the JSON and PNG. It also gains `--sites`/`--site`: time from each spawn centroid to each site and back, one-way entry flag, CT lead, site gap and rotations, flagged against rule-of-thumb targets reported by alby13/CS2-Map-Generator-Kit (no measurements behind them). `spread.balance_warnings()` returns the warnings for a generator. Simulated; unit tested on synthetic layouts; not playtested.
- 2026-12-20 [tools] radar.py: run(split_z='auto'|altitude) splits stacked maps into <map>_radar_psd + <map>_lower_radar_psd (same pos/scale, a vtex each) and writes a "verticalsections" default/lower block. auto_split finds the longest near-empty floor-height gap (>= 64 units) with >= 20 % of the floor area on each side and XY overlap, and returns None for single-floor maps, so the output stays unchanged. The overview also gets bombA/B_x/y (func_bomb_target centres; bomb_site_designation 0/1, else site_a/site_b targetnames) and inset_* margins. overview_text() is factored out and the legacy text is byte-identical. Key layout taken from Valve's stock de_nuke/de_vertigo overviews (read with Source 2 Viewer). Unit tested (tools/tests/test_radar_sections.py); Untested in game.
- 2026-12-20 [create] Player clearance lint and auto-clip: create/clearance.py checks stairs (riser <= 18, tread >= 16), slopes steeper than 45.57 degrees, doors (33 wide; 55..73 high = crouch only) and ceilings, and gen_layout/gen_buildings now return its notes as out['clearance'] (geometry unchanged). create/autoclip.py builds a playerclip ramp over stairs through every nosing and a clip wall over rails lower than a crouch-jump (opt-in clip= on primitives.stairs and gen_world.fence; defaults byte-identical). New primitives.cover/cover_class and gen_kits cover classes. movement.py gains clearance, cover and nav-generator hull numbers (reported by the CS:GO Mapper's Reference; NAV_* from 7 compiled navs). Unit tested; in game Untested.
- 2026-12-20 [create] gen_gameplay: func_bomb_target now writes bomb_site_designation 0/1 (site B used to stay at the FGD default 'A'); bomb_reset boxes write trigger_bomb_reset brushes; new opt-in spawn setup (reserve/spacing/hostages/walls, or **STANDARD = 5 spawns at priority 0 + 11 reserve at priority 1 per team, 64 u apart, 4 hostages on a ring) that notes spawns under csgo.fgd's 128 u advice; default calls give the same spawn/hostage output as before (checked against golden digests of the 19 Dec code); new dm_spawns()/place_dm_spawns() (Poisson-disc deathmatch / arms race spawns in room interiors, facing the farthest wall, warns when the count doesn't fit); vmapgen.map_params(dm='manual'|'auto'); guide Spawns section and custom_hud_layout observable meaning from csgo.fgd. Unit tested; in game Untested.
- 2026-12-19 [repo] docs/reference/research-backlog-2026-12-19.md: the overnight web findings not built yet (cubemap bake, KV3 types 26/27, ZE/S2ZE porting quirks, -concommandpipe, hotspot texturing, linters...), each with why it waited, plus proposed cs_script-notes text. All Untested by us; web reports.
- 2026-12-19 [tools] New read-only tools/dlldiff.py: diffs CS:GO and CS2 by string scan of server.dll / client.dll (entity classes linked to their C++ class, inputs, outputs, convars, keyvalue names), checked against the CS2 FGDs, the gotchas list and the classes our CS:GO VMFs use. Results in docs/reference/engine-diff-csgo-cs2.md (CS:GO 1.38.8.1 vs CS2 1.42.0.2): 62 of 72 removed entity classes agree with the FGDs; 20 of 34 gotcha "gone" classes have no CS2 string; game_ui is no longer in any FGD; CDynamicProp_API::SetAnimation still exists in server.dll. Unit tested; the scan results are Untested (string presence is not proof that something works).
- 2026-12-19 [cs2port] **Displacement subkeys before import + prop shadows pass.** Stage A (`hammer_resave.disp_keys`) now adds the dispinfo `offsets` / `offset_normals` that BSPSource leaves out and fills empty `triangle_tags`, so the importer should keep displacements natively. `disprestore.py` stays the fallback. Unit tested (synthetic VMF, 19 Dec 2026); the importer's handling of the filled keys is Untested (reported by Ebrehe, de_mikla port checked against CS:GO screenshots). New opt-in step/pass `propshadows` (`tools/propshadows.py`; stage C when named, stage D, run_pass, CLI with --dry-run and a mapbackup before writing) sets prop_static disableshadows back to 1 (No Shadows) where the VMF has 1 and the importer wrote 2. Unit tested; the remap itself confirmed offline from our VMF/vmap pairs; the visual effect is not In-game verified. Ideas from Ebrehe/cs2-map-port-tools (MIT), reimplemented.
- 2026-12-19 [create] The cs_script mock keeps the first `OnScriptInput` handler and flags the second (as CS2 does), adds `hooks=all|first|last`, models `GameRules.TerminateRound` / `AddTeamScore` / `GetTeamScore` / `StartWarmup` / `EndWarmup`, carries save data between runs (`save=`, `savemax=`, plus write-rate flags), and applies `ServerCommand` at the end of the tick (`cmdnow` for the old way). `api.py --check` warns on a name registered twice. New `create/test/dts_check.py` compares the typings with Valve's install copy, the project copies (in CI) and GameTracking-CS2. The hellmatch-ze typings copy is added to libsync. Unit tested / Simulated in the mock; Untested in game.
- 2026-12-19 [create] Shared movement numbers (create/movement.py: jump 55.83, crouch-jump 66.02, step 18, T 215 / CT 225 u/s; reported by cs2-nav and community tables, not In-game verified). reach.py and check_play.py now model crouch-jumps (reach.py: 'crouch_jump' escapes and a two-cell ledge hop; check_play: pockets a crouch-jump gets out of no longer fail). check_play check 9 counts point_nav_walkable as a nav seed (it found 0 seeds in gen_gameplay maps) and reads NONAVSPACE / NONAVNONSOLID. gen_gameplay times each team at its own rifle speed. New create/spread.py finds first contact between the teams, after cs2_meeting_points (MIT, reimplemented): simulated, not playtested; code unit tested on synthetic layouts. Docs: docs/creation/competitive-analysis.md.
- 2026-12-19 [create] check_mesh.py now exits 0 / 1 (bad mesh) / 2 (usage or missing map), has --help, writes a --json report (level untested, manual_check_required) and can be imported (check(), check_map()); mesh_geomcheck.py --fail-above; placer.py --help; build_all.example.sh stops on a bad mesh; new tools/tests/test_mapfab.py tests split_pinches, polymesh_open vnormal, Terrain seams and surf_z, scale_world, path_hints merge and patch_vmap re-runs directly; the four generator test modules call check_map() instead of parsing stdout. Unit tested (19 Dec 2026); nothing compiled or opened in Hammer.
- 2026-12-19 [create] vmesh.polymesh_open fits each face's textureAxisU/V (shift in w) and textureScale to custom uvs (fit_face_params, after ValveResourceFormat / s&box, MIT); tex_axes=, per-face scale= and shift= added, and default output is byte-identical; uv_mismatch(mesh) added; new create/texsize.py finds real texture sizes (content image, compiled vtex_c header, tool table measured offline from Valve's addon_template vmap, fallback), and vmesh/meshedit use it when TEX_SIZE has no entry; meshedit's fit= path now runs on the shared fitter. Unit tested (synthetic faces, 19 Dec 2026); whether Hammer keeps fitted parameters when a face is edited is Untested.
- 2026-12-19 [create] vmapgen EditKeeper now matches generated nodes by stable GUID (`key=` on ent/room/shell/hint/Terrain.build..., uuid5 of group + key) plus a content `digest()`, so edited keys, outputs, texture axes and vertices, grouped nodes and deletions all survive a regeneration. It falls back to the old position/bbox signatures for maps made without keys. `finish()` walks nested CMapGroups and runs the new `prune_refs()` (also in `vmapedit.remove_node`), so removed nodes no longer stay in visbility/hiddenFlags or selection sets as orphan elements. Unit tested (synthetic edits on box_template copies); not yet Hammer verified.
- 2026-12-19 [tools] `tools/vmapmerge.py`: block-level 3-way `.vmap` merge (base = last generated/deployed map, ours = Hammer save, theirs = new generator output), keyed by node GUID with a SHA-256 content digest. It re-pairs nodes by digest, then class+nodeID, after a Save As or fresh generator GUIDs. A conflict blocks the write unless `--prefer` is given. Orphans move to the world root, nodeID collisions are renumbered, and visibility/selection entries of removed nodes are pruned; the result comes with a JSON report. Idea reimplemented from Hammer5Tools `VmapMerger.cs` (MIT). Docs: docs/creation/vmapmerge.md. Unit tested (synthetic vmaps); a merged map has not been opened in Hammer or compiled; GUID stability across Hammer saves is reported by Hammer5Tools, not checked on our maps.
- 2026-12-19 [tools] `tools/compiledcheck.py`: checks a compiled map VPK against its source vmap (entities, I/O, references, cubemaps, sound events), read back with Source 2 Viewer CLI. Report level "Compiled (output checked)". Unit tested (synthetic lump/RERL/KV3 fixtures, 19 Dec 2026) and run offline on one compiled port (ba_jail_keimusho: 914 of 914 I/O edges, 0 unresolved references, cubemaps not baked). Docs: gotchas rows for unbaked cubemaps and the compiled entity lump layout, the weapons.vdata_c row fixed for release 21.2, the water reflection claim softened; compatibility.md evidence and reports table.
- 2026-12-19 [repo] Merges of the 19 Dec overnight branches: the generator mesh tests now count the meshes left after `finish()` prunes the template's stale visbility entry (test_meshedit 4, test_primitives 5, test_mapfab 2 + 1 bad), as editkeeper-identity's `prune_refs()` and check-mesh-contract's `check_map()` meet; test_vmapmerge's visibility count drops the template's 10 stale entries, which `vmapedit.remove_node` now prunes. docs/INDEX.md rows for vmapmerge.md, competitive-analysis.md and engine-diff-csgo-cs2.md; docs/index.json regenerated. Unit tested.
- 2026-12-19 [repo] Navigation: new `docs/INDEX.md` (one page of pointers: known issues and fixes, asset galleries, scripts, porting, map generation, projects, and a "don't read these whole" table of the big files) and `docs/index.json` (the same as data for agents: CLAUDE.md's routes, every doc with its size and the big ones' section titles, 329 indexed tools with their job, the gotcha sections with entry counts, the galleries), built by new `ci/docs_index.py`; `ci/check_repo.py` gained a ninth check, `index` (fails only when index.json names a file that has gone; out of date is a note). Pointers from README, CLAUDE.md, AGENTS.md, GEMINI.md, `.cursorrules`, Copilot's file and CAPABILITIES.md; a section list at the top of cs2-gotchas.md. No file moved.
- 2026-12-19 [port ba_jail_seaside] Scripted hole-in-the-wall in-game verified by skink52 (listen server; a little bouncy but fine at 50 ms simulated ping). Simulated ping taken back out for release (the script is the `cab2b849` version again; the mode stays in `63b8b026`). New shareable how-to `docs/porting/scripted-movers.md` (manual steps and an AI-assistant prompt): applies to any track train players must not get stuck in; vertical movers not tested.
- 2026-12-19 [port ba_jail_seaside] `movingwall.js` gained a simulated-ping test mode (`SIM_PING`, on at 50 ms in this build; `SimPing_<ms>` inputs): corrections delivered a round trip late, walls drawn a round trip behind, so a listen-server host sees what a 50 ms player does. Sim scenario (9), 23/23 pass. Set it back to 0 before release.
- 2026-12-19 [port ba_jail_seaside] The moversolid fix for the hole-in-the-wall (non-solid train + parented solid func_brush) does not work in game (skink52): recorded in cs2-gotchas, the tool index and `moversolid.py`. Replacement: the walls are never-solid func_brushes the new `scripts/movingwall.js` moves along the path and collides with players itself (push ahead into the pit, block both faces, let them through the holes, never into the world); new `tools/scriptmover.py` converts the map and writes the script's piece table; `test/movingwall_sim.mjs` (15 checks pass, simulated). Map converted and entity-compiled; not yet seen in game.
- 2026-12-19 [pc] skink52's PC: the offload store moved from `E:\offload` to `F:\CS2Offload` (4 TB HDD; non-CS2 data to `F:\Offload`, games to `F:\Games`; E: now holds only the home file server). The 14 junctions were repointed, so the old C: paths still work; every file was SHA-256 verified; move log `C:\source1\E_TO_F_MOVE_20261219.txt` (local to that PC). Docs and `tools/addon_cleanup.py` (`OUTDIR`) point at F:; `docs/porting/setup.md` "Offloaded to E:" is now "Offloaded to F:" and gained the `vpks` row.
- 2026-12-19 [create] playermodels: every model's "poses and arms" picture now has the first-person row (batches 16-21 had none: 2,919 drawn, 2,090 of them for batch 21 from the release files with decompiled textures; 68 models with no own arms drawn with CS2's arms, now all in `stock_arms.txt`). `fpview.py` draws on the GPU. PACKGALLERY: one 3-column grid per franchise, no per-pack headings or pack lists (skink52's request).
- 2026-12-19 [create] playermodels folder tidied: batch notes in `batches/`, the numbered gallery and MODELS pages in `pages/` (the folder shows the three index pages); batch-note pictures are stills. PACKGALLERY grouped by franchise (340, from `packgroups.json`: AI-sorted, generic/real-people groups rechecked), then pack, with list indexes instead of runs of links (skink52's request).
- 2026-12-19 [create] playermodels MODELS.md split the same way: an index over MODELS1-7.md (batch order, under 400 KB each); its pictures are now stills that play the GIF on click.
- 2026-12-19 [create] playermodels galleries split into pages GitHub can render: GALLERY.md and PACKGALLERY.md are now index pages over GALLERY1-10.md and PACKGALLERY1-9.md (each under 400 KB; the 2.8-3 MB single pages showed only "View raw").
- 2026-12-19 [create] playermodels PACKGALLERY.md: the gallery cards grouped by Workshop pack (1,912 packs, index at the top), skink52's request (GitHub markdown cannot sort). ci/check_links.py now also accepts `id=` anchors on any HTML tag.
- 2026-12-19 [create] playermodels batch 21 (backfill): every usable model not yet taken from Workshop packs already in the library, 2,102 chosen, all compiled (two rounds; the first release freed D: for the second); reviewed on contact sheets, 13 dropped (BATCH21.md). GALLERY.md shows still pictures that link to the running GIFs (the page loaded ~1.1 GB of GIFs; now ~18 MB), skink52: some PCs ran out of memory.
- 2026-12-18 [create] ClothCrashGuard TESTING.md: open questions tested (guard off, each block closed by a control crash on the same client): model changes on players who never died (zombie infection) 60 cycles clean; changes 0.5 s / 2 s after a respawn clean; prop_ragdoll re-skins clean; reverse sequence redone clean. A stale-client mistake (client started before the model copy) found and those runs redone; the rule is documented.
- 2026-12-18 [create] `serverplugins/ClothCrashGuard`: handover completed: `analysis/` (crash dump reader `crashdump.py`, `findfault.py` to check a new CS2 build for the unchecked read, the client call chain), open questions each with a test plan, substitute-model requirements for re-running the tests; doc fixes from a consistency review.
- 2026-12-18 [create] `serverplugins/ClothCrashGuard` (new): CounterStrikeSharp plugin that holds player model changes while the pawn is dead (and for 0.1 s after a spawn), the fix for the cloth-bone client crash; tested on a local server (unguarded dead-pawn changes crash within 2 cycles, guarded 8 runs / 260 cycles clean); case report README and TESTING.md with every test setup and result. Cloth threshold wording in the guide corrected (one cloth bone is enough).
- 2026-12-18 [create] playermodels: targeted cloth crash tests: a model change on a dead pawn crashes the client at cycle 2 with shipped jiggle, JB's Christmas models and even one jiggle bone; no jiggle 30 cycles clean; SlimeMG's spawn path (with or without its new guard) 40 cycles clean. Only 0 cloth bones is safe everywhere.
- 2026-12-18 [create] playermodels: Jack Frost, Santa Girl and The Grinch rebuilt without jiggle (0 cloth bones) for the cloth crash, slime-mg-models release `christmas-nojiggle-2026-12-18`.
- 2026-12-18 [create] playermodels: cloth crash reproduced on our shadow jiggle builds (client crash on mass model changes, `client.dll` NULL read at the instruction cs2-cloth-fix reported; 15 models, cycle 37); the same 15 without jiggle ran 60 cycles clean. Every JiggleBone compiles to a cloth bone and CS2 player models have no non-cloth jiggle; no Valve fix in the 16 Dec client; stock agents now have no cloth bones, so `clothcheck.py` flags any cloth bone (morphs only with `--morph`). 1,116 released models have two or more. Shadow is the only current conversion mode (others deprecated, gated by `PM_ALLOW_DEPRECATED=1`); trial `PM_JIGGLE_MAX` caps jiggle bones per model. Test: slime-mg-gm `tests/cloth_crash.py`.
- 2026-12-18 [create] playermodels: batch 18 (ws1000): 975 more from the GMod Workshop's most subscribed items (scan of 2,400 on D:), 974 shipped after a picture review (animatronicendo dropped); batch 19: 18 Fortnite .blend exports (fbx_export reads .blend, drops the toon outline, maps Unreal suffix-side bones, takes FRv2 textures by name, hands custom limb chains' weights to the standard bones); pipeline runs had lost CS2's poses for hit box placement (vpk.py name clash in ragdoll_fix), fixed before batch 18. Library 2,999 models, release library-2026-12-16 gained workshop_more and fortnite parts, own_arms_4/_5. The gmod_playermodels addon and new extracts moved to D: (setup.md).
- 2026-12-17 [create] playermodels: hit boxes on CS2's own joints (skink52's in-game test: the server placed boxes on the gm_ shadow joints off the visible body, leaning back, and leg hits drew blood but did no damage), the joint picked by least squares over CS2's poses; head/chest/stomach grown to 95% of the body inside an air bound (80% floor, bound loosened x1.5-x3). All 2,007 library models re-covered and compiled (0 failures, 17 short of 80%: `HITCOVER_CHECK.md`), own arms rebuilt, release `library-2026-12-16` rebuilt; Shrek (batch 17) dropped; gallery 2,007 models. Shadow-mode gotcha in `docs/reference/cs2-gotchas.md`.
- 2026-12-17 [create] `vmapgen.Terrain.build(smooth_normals=True)` and `vmesh.polymesh_open(vnormal=...)`: every vertex of a height field takes the field's own normal (central differences), so a terrain built as tiles shades as one surface with no seams at the tile edges (learned on Skylark).
- 2026-12-17 [tools] `addon_cleanup.py`: archives regenerable and backup files (`_vrad3` bake intermediates, `*.bak*`) out of the addon folders to 7z on E:, tests each archive before removing anything, skips recently changed addons, `restore <category>`; the 16 Dec run freed 28 GB on C: (setup.md).
- 2026-12-17 [port mg_mario_party] Platform Peril finish knives couldn't be picked up in CS2: a trigger over them now gives a knife to the first 4 players without one (one per knife on the map, the world knife removed as each is taken; `KnifeClaim_pp` in `mario_io.js`). Mock-tested; not seen in game.
- 2026-12-17 [create] playermodels: gpujiggle after review: the shader in doubles (float32 fallback), written as JiggleSim writes each step, so 20 test models incl. 0-degree yaw/pitch bounds (5% of jiggle models) and chloe_skull's 180-degree flip match the CPU to 1e-3 degrees or better (one deep-hair model within the reference's own float64-order spread, 1.08); run GIFs identical; read-backs verified (completion word + nonce, GL error, rotations) and dispatches capped at 240 steps against GPU resets, falling back to the CPU; renderer error/empty-tile check; cs2view's JIG_SAG / JIG_LAG / dt / substeps passed to the GPU; cache keyed by model; empty inputs handled. Branch gpu-jiggle, not merged.
- 2026-12-17 [create] playermodels: the preview's jiggle physics on the GPU (`gpujiggle.py`, OpenGL 4.3 compute, reusable; one dispatch per model): cs2view `one()` 2.2-7.9x faster on jiggle models, parity with the CPU JiggleSim within 0.03 degrees (one chaotic model explained) (`test_gpujiggle.py`); demo/run-loop steps cached, `pose_mix` batched; the renderer enters its own GL context (it drew black once a second context existed). Branch gpu-jiggle, not merged.
- 2026-12-16 [hellmatch] [hellmatch-ze] No `!spec` (SlimeMG's own moved players to CS2's spectator team, watching from under the level): `!afk` / `!back` on the HUD, loading screens, descriptions. ZE loading screen credits no longer run under the controls box.
- 2026-12-16 [create] Skylark notes: `vmapgen.scale_world` and a `finish(before_save=...)` hook (scale a whole generated map, lights by area; libsync copy in monsoon), `mesh_geomcheck.py` (twisted, sliver and spike faces), `polyhaven.py` (list / fetch / pack Poly Haven CC0 models); gotchas: lumens flashbang, coplanar cornices, facade uvs, de_train coach inserts, lightmap chart count, far corners going black (farz, bakefarz), upside down wall overlays, Hammer rewriting saved entities, floor dirt decals as squares; camo baked in 3D; kit pieces chained port to port; lumber on a trim sheet; chat lost when CS2's HUD is hidden.
- 2026-12-16 [hellmatch-ze] Playtest round: random demon class each life (the [R] class choice while dead is gone; HUD "RISING AS ..."), demon-mask status face for zombies (`tools/zface.py`, f42-f52, pain against the zombie's own health), zombie spawns only where a live human can be walked to (577 of 3380 cut off before, 0 now; independent check `test/ze_spawn_reach.cjs`; sidecar `zombies.keep_out`), zombie first-person frames remade as lit, downscaled painted art (`tools/zviews_lab/painted`, Blender attempt kept in `blender/`), class-choice text removed from help/README/Workshop/loading slides; `deploy.py` holds back the Hammer-edited vmap (`--vmap` to replace). Deployed + assets compiled, not seen in game. Also: sounds silent after a Hammer bake were an on-demand soundevents recompile (gotchas).
- 2026-12-16 [trenchwarfare] skink52: models lacklustre, floating root bits on the fallen trees' root plates: side roots now leave from their parent (4 of 33 started in the air past the rim; the standing trees' root forks had the same gap); tree / stump roots are flat buttresses that sink into the ground (they read as horns); root plate gets a snapped taproot, clods, sagging outer roots; tins, hurricane lantern, box periscope, loose sandbag pile, shell pile and casings rebuilt (step 27, `p_trees.py`, `p_trenchlife.py`, `p_misc.py`). A rebuilt prop must keep its outline where patch_terrain freezes the ground under it (the wider bag pile opened a slit in the bank). Chain + gate PASS; deployed 16 Dec, lighting-only build OK (20.6 min); not seen in game (TESTING Y19).
- 2026-12-15 [trenchwarfare] skink52's visual list: brown, matt terrain mud (`tools/mud_brown.py`: Valve's groundmud03 / grass blend decompiled, mud layer recoloured and roughened, less wet) and prop mud (`tools/stock_local.py`; `create/stock.py` now loads a project's `stock_local.py` overrides); shattered trees / stumps / fallen log rebuilt (`p_trees.py`: torn staves instead of cones, buttress roots that dive under the ground, a root plate on the fallen log); grass / weed / leaf cards fitted to the ground under them (`patch_float.py`; patch_terrain no longer freezes the ground under them, which left them on spikes); `user_edits.py` replays added brush entities and world meshes (`add_tree`); check_world / check_float treat the user's own adds as theirs. Chain + gate clean; deployed 16 Dec and built with lighting only (no vis / nav, 32.7 min, 0 failed); not seen in game (TESTING Y18).
- 2026-12-15 [create] playermodels: mode `shadow` (mesh on a hidden GMod-proportioned skeleton that copies CS2's joint turns by orient constraints), 8-model trial compiled into pm_shadow_test; cs2view hand close-ups and shadow emulation; review page shows new build and GMod target above old.
- 2026-12-15 [create] Player models: CS2's animations set every joint's position, so a model's own joints get pulled to the agent's (stretched necks, Robotnik's caved back: mode `gmod` failed in game). New mode `warp` keeps CS2's joints and reshapes the mesh onto them; `cs2view.py` poses compiled models with CS2's own clips offline (reproduced the in-game stretch); spine skin spread by the weights the mesh carries; inward-wound triangles turned round; translucent hair alpha-tested; `review.py` (fit verdicts, `--compare` old vs trial rebuild, `--import`); `compare_kit.py` + `review-pages` workflow publish a browser review of the full warp trial (1586 models, pictures only). Not seen in game.
- 2026-12-15 [hellmatch] v0.2.4: damage flash half as strong and half as long, top HUD lines two line heights lower (clear of CS2's bar), small status bar by default (`!hud` small/normal/classic), own marine hidden by the SlimeMG plugin (`selfhide_on`, camera back at the eyes; unchanged without it), Boss Battle off (moved to ZE; monsters in deathmatch stay), `echo mground <seconds> <mode>` round hook. Deployed + compiled, not uploaded, not seen in game.
- 2026-12-15 [hellmatch-ze] Round clock follows each level's limit (E1M4 and MAP03 rounds were cut at 11 min); `mground` reports it. [hellmatch] Workshop ID in README/description corrected to 3821892329.
- 2026-12-15 [hellmatch-ze] Survival rounds (Hellmatch's Boss Battle, ~1 in 4 rounds, co-op T+CT) on new levels dm15s/dm26s + the finale level; the same HUD/camera changes and round hook; `hud.py` preloads loading shots for escape levels only (survival levels made it reference missing `_9`/`_10`, failing the stylesheet compile). Built, deployed, map compiled (1.4 min, 0 failed), not uploaded, not seen in game.
- 2026-12-14 [create] playermodels batch 16: 154 models (147 CS:GO player models from GameBanana picked by likes, 7 more DewRitos, 5 hostile Bird Citizens), mode `ownarms`, compiled, own first-person arms for 142; gallery (MODELS.md, GALLERY.md) rebuilt, 1586 models; added to the slime-mg-models release. `dupes.py` skips GameBanana ids. Pose sheets only, not seen in game.
- 2026-12-14 [tools][create] `gen_script.py` spawn equips now also sweep 0.5 / 2 / 5 s after round start and script start, equipping every live player not equipped since then: players who spawn while the map loads get no `OnPlayerReset`, so first-round knives and strips were missed (as on mg_balistic_course; cs_script-notes). Players equipped at spawn are skipped, so later pickups survive. Only new pipeline runs get it: existing ports' io scripts are unchanged. Mock `api.connect` takes `silent` (no connect / reset events). 4 tests (`tools/tests/test_spawnequip.py`, scenario `spawnequip_scenario.mjs`; the scenario fails without the sweep). Simulated only.
- 2026-12-14 [tools] `tools/coursefinish.py` (+ `coursefinish.js`, the io-script section): course maps' end trigger kills whoever touches it and scores them in finishing order (100, 80, 65, 50, 40, 30, 25, 20, 15, then 10), the first finisher starts a 60 s countdown after which everyone still alive is slain, and every player gets a knife on every spawn, the first round included (sweeps 0.5 / 2 / 5 s after round start: players who spawn while the map loads get no `OnPlayerReset`; cs_script-notes). Rewires the trigger, removes outputs that switch it, `--drop` clears the old finish wiring, adds the point_script; rerun-safe, backs up map and script. No course in the repo already had the countdown or decaying scores: the kill-and-score trigger follows mg_minecraft_adventure's `end_port`, the countdown mg_galaxy_course's `self_destruct.js`. 5 tests (`tools/tests/test_coursefinish.py`, mock scenario `coursefinish_scenario.mjs`).
- 2026-12-14 [port mg_balistic_course] Finish and knife (skink52): end teleporter `port_course_end` now slays + scores with the 60 s countdown (its old `loserteleport` had no destination, so the kill room never worked); knife on every spawn from the new io script (the map's plain game_player_equip isn't run on spawn in CS2). Map rewired and script checked (api, tscheck, mock: simulated); **not compiled**, skink52 has Hammer changes to make first.
- 2026-12-14 [port mg_circle_course] Finish and knife: `winner` on all round, slays + scores with the 60 s countdown; the end button's Negev-room / kill-room wiring removed. Script compiled, map rebuilt entities-only (68 compiled, 0 failed; VPK backup `.bak_coursefinish_20261214`). Simulated; not yet played.
- 2026-12-14 [space-racer] v0.7.4: with a shop plugin's colour lock the map changes no car colour itself (`!shade` says the colours are in the server shop and sends `echo sprcolour <slot> shop`; protocol 2), and the reference plugin RacerColours 1.1.0 undoes a v0.7.3 map's own pick by resending the stored colours. `!SHADE` off the loading screens (`!TILT` in its place), `CHAT (! OR /)` now `CHAT`. `tools/deploy_hud.sh` also deploys changed loading screens. Mock with a pretend shop: 2 203 `!shade` lines while locked, 0 cars in a colour the shop didn't set (simulated). Space, Neon, Depth deployed to the local addons; Workshop updates and the plugin DLL (no .NET SDK on the PC) still to do.
- 2026-12-14 [trenchwarfare][monsoon][hellmatch][hellmatch-ze][cs16][ironframe][ttt][roguelike] Chat commands are `!` only (skink52: a CounterStrikeSharp server hides `/` lines from the map): the map scripts no longer turn `/x` into `!x`, and every tip, help card, HUD line, loading screen (Hellmatch's `(/HELP WORKS TOO)`), Workshop description and doc names only `!`. The SlimeMG / IRONFRAME plugin inputs (`cs16_cmd_`, `ifr_cmd_`) are unchanged. Hellmatch ZE's two loading slides regenerated and installed in the local addon; Hellmatch's needs the Freedoom source folder (not on this PC) to regenerate. Mocks: trench ok, monsoon PASS, hellmatch clean, ZE clean but for its known missing-model lines, IRONFRAME no errors (simulated).
- 2026-12-14 [tools] `waterblend.py --horizon`: the 3D skybox water now uses the main water's own material (no fade), as skink52's rule says; the cubemap-only `_skybox` variant is opt-in (`--sky-cubemap`), for maps where it keeps the tone and players can't look down onto it. Rule in `cs2-gotchas.md`.
- 2026-12-14 [tools] `waterblend.py --fade-only` removed the same day: the cs2kz guide's "only water fade" means a low-perspective map can skip the tall-map extras (probe volume with the skybox's cubemap), not the skybox water (skink52's reading, checked against the guide). The 20 000-unit water warning stays.
- 2026-12-14 [tools] `waterblend.py`: a new `--horizon` skybox map is 1:16 (CS2's default `sky_camera` scale in `core/base.fgd`, as `skysplit.py` writes; the KZ template's 1:100 was copied before); an existing skybox keeps its own scale. New `--fade-only`: the main water fades into the sky with no skybox water, which the cs2kz mapping guide says is enough for low-perspective maps (skink52: skybox water not needed by default). Warns when water passes 20 000 units from the origin, where CS2 stops drawing it, and caps the skybox quad there. 5 tests.
- 2026-12-14 [tools] First tests for 11 map-editing passes that had none (`tools/tests/test_passes_basic.py`, 12 tests on maps built from `box_template.vmap`): respawnable, tesla, firefx, lightwall, waterprobe, skyvis (sealed and leaky room), droppedio, laserhurt, uvflip, probefill, probecover (report and fix), restore_ents. No bugs found. Still untested: arenashell, moversolid (uncommitted, other session), doorsolid (marked unproven), lightcover, ventlight, ropes, glowfix, gibfix, propexplode, disprestore, visfit.
- 2026-12-14 [autoport] New build step `mapchecks`, report only: `tools/reach.py` (floor from the spawns that ends in nothing; a `review` note with the top view) and `tools/perfcheck.py` (draw cost, heaviest props; a `minor` note) on the built map, JSON in the run folder. A crash or its 15 min limit gives a `minor` "not run" note; it never holds a map. 3 tests (`autoport/tests/test_mapchecks.py`).
- 2026-12-14 [tools] The PC copy's test suite runs clean: tests of repo-only code (`create/`, `ci/`, `scripts/`, `cs2mapping.py`) skip with a reason where those are missing (`cs2mcp_fixtures.need_repo`). After `sync-pc --apply` the PC copy (`C:\source1\cs2port\tools`) runs 219 tests OK, 28 skipped; the repo 380 OK.
- 2026-12-14 [repo] `python cs2mapping.py sync-pc` (`tools/syncpc.py`): the PC copy against this clone by content, using the file map in `docs/porting/setup.md`; lists new / changed / kept (`build_maps.ps1`, 2048 lightmap on the PC) / edited on the PC (matches no committed version: held back unless `--force`) / untracked / PC-only. `--apply` copies new and changed files (`safepath.copy_atomic`, read back) and never deletes. `doctor` points at it. 5 tests (`tools/tests/test_syncpc.py`).
- 2026-12-14 [repo] Two contradictions in our docs, found by the Slime JB guide: (1) HUD stacking: the kill feed and Tab scoreboard draw under a custom HUD (in-game verified 30 Oct), now said the same in `hud.md` and `cs_script-notes.md`; (2) the radar overview `material` value: CS2 doesn't use it (Valve's own files name images that don't exist, no `materials/overviews/` ships; the image is always `panorama/images/overheadmaps/<map>_radar_psd`), so both our values work. Fix: `release.py` now packs `panorama/images/overheadmaps/<map>_radar*` (it only looked in `materials/overviews/`). Tests that need `create/` skip with a reason on the PC copy instead of erroring (`cs2mcp_fixtures.need_create`).
- 2026-12-14 [tools] `waterblend.py --horizon`: water to the horizon for a map whose 3D skybox has no water (method from the community `kz_infinite_water_template` in the Slime JB mapping guide v1.4): one water quad in the skybox (a new scale-100 skybox map with a `skybox_reference`, or the map's own with `--sky`), a probe volume over it, cubemap-only skybox water, then the usual blend. Fix: the blend never switched the skybox mesh to the `_water_skybox` material (it looped over the letters of a material name); mg_pirates is unaffected (its skybox was set by hand). 4 tests (`tools/tests/test_waterblend.py`); not compiled or seen in game.
- 2026-12-14 [tools] From cs2-map-mcp v1.5.1 (Rmgs123, MIT): `faceindex.py` (faces and props as arrays, cached; stock prop sizes, triangles and collision footprints in `data/stock_prop_facts.jsonl`, addon models from their source meshes), `reach.py` (flood fill from spawns and teleport destinations: escapes and void edges, top-view PNG), `perfcheck.py` (draw cost, never-seen objects, far props without fade), `preview3d.py` (offline top / perspective / contact-sheet pictures), `region.py` (one area as a throwaway `_region.vmap`). 10 tests (`tools/tests/test_reach.py`); run read-only on mg_pirates, mg_monsoon, mg_trenchwarfare (guide section 11 has the first findings). Their pitfalls added to `cs2-gotchas.md` and `cs_script-notes.md`.
- 2026-12-14 [autoport] `vconsole.py` sends `VFCS 1` on every VConsole2 connection, so CS2 keeps rendering and loading maps while unfocused or minimised (cs2-map-mcp v1.5.1); likely fix for `ingame_check`'s "console closed during the load". `--no-awake` / `awake=False` turn it off. Unit tested (fake CS2), not yet on the real game.
- 2026-12-13 [repo] skink52's PC: the `mapbackup.py` store `C:\source1\cs2port\map_backups` moved to `E:\offload\map_backups` with a junction at the old path (54 files, SHA-256 checked; `mapbackup.py verify` 27 backups, 0 bad). Hammer's `prefabs+backups` was already on E:.
- 2026-12-13 [repo] Setup assumes one drive (skink52): `cs2mapping.py init` offers another drive for the map backups only as an option (`--offload <folder>`, or the wizard's question; Enter keeps one drive), and setup.md's new "Offloading to another drive (optional)" says how to move other big folders with a junction. The E: section is labelled as one PC's record.
- 2026-12-13 [repo] Fix: `new-project` crashed when the new folder was on another drive than the repo (`os.path.relpath` raises on Windows; CI's Windows runner has its temp folder on C: and the checkout on D:, so the Windows unit tests failed). It now prints the absolute path; regression test added.
- 2026-12-13 [scripts] `build_maps.ps1`: the asset pre-compile now includes `particles/*.vpcf`. The map compile does not compile them, so a particle a pass generated (stage C `smoke`) stayed uncompiled unless Hammer had loaded the map since (mg_damons_headshot's new fog particle was missing after a full build).
- 2026-12-13 [port mg_damons_headshot] skink52's in-game review (`scripts/dh_review1.py`, after their 21:57 Hammer save, which is kept): CT spawn fog per solid (archway like T, plus the slab; `smokestack` now one particle per solid); a `toolsskybox_occluder` shell round each of the 7 arenas (new `tools/arenashell.py`, stage D `arenashell`); vis hints refit (`visfit`: corridors only within a compartment, hints shrunk to play air; 37 Medium / 59 Low / 49 Lower, none over the void); shadows back on the 922 drawn meshes that share a nodraw face (tool-only hulls keep none); four nuke vents turned back (CS2's stock vmdl is rotated by its CS:GO `@ref` root); round setup (weapon, arena never the same twice running, song, fade, teleports) moved into the io script, started by OnMapSpawn and OnRoundStart, plus a think-loop fix. Sounds: nothing missing (no countdown in CS:GO). api / tscheck / mock OK; full build 22:52 (356 compiled, 0 failed); not seen in game.
- 2026-12-13 [repo] README: a Mermaid flowchart of how `autoport/`, `tools/`, `scripts/`, `create/`, `projects/` and `ports/` fit together, and a Status column (Active / Paused / Complete, with the date and the file it comes from) in the project table.
- 2026-12-13 [repo] `QUICKSTART.md`: two recipes from a fresh clone, (a) port one CS:GO `.bsp` through autoport, (b) a new project with a script, made, checked, deployed, compiled and loaded; each with a prompt for an AI assistant.
- 2026-12-13 [repo] `python cs2mapping.py new-project <name> [--addon] [--author]`: copies `create/starter/` into `projects/<name>/` (a cs_script on the current API, `run.py` check / deploy / compile / build, mock entities, README with the AI disclaimer and how to make the map in Hammer, NOTES with a status, TESTING, the licence pair). A copy simulated: api 0 problems, tscheck OK, mock OK; deploy dry run OK. Not compiled or loaded in CS2.
- 2026-12-13 [repo] Other AI assistants: `AGENTS.md`, `GEMINI.md`, `.cursorrules` and `.github/copilot-instructions.md` are pointers to `CLAUDE.md` (no copied rules to drift). Prompt cookbook in `docs/reference/ai-workflow.md`.
- 2026-12-13 [scripts] `build_maps.ps1`: before the map compile, any material whose compiled file is older than its source (the compiler judged it up to date) is force-compiled with its textures (`-fshallow2`), so lighting never bakes on stale materials; one that still won't update is reported.
- 2026-12-13 [repo] `setup.bat` / `setup.sh`: make a `.venv` in the clone and install one tier of `requirements/` into it (`core` = new `requirements/core.txt`: numpy, Pillow; `porting` the default; `creation`, `models`, `all`), then run `cs2mapping.py doctor`. Checked offline (bad tier, venv made, pip failure message); a full install was not run here.
- 2026-12-13 [repo] One settings file: `python cs2mapping.py init` writes `cs2mapping.toml` (CS2 found through Steam's `libraryfolders.vdf` on any drive, each other folder asked for; `--yes` / no console asks nothing), read by `tools/cs2paths.py` under one precedence (argument, environment variable, file, default; no file = today's defaults). autoport passes the file's values to every tool it starts; `doctor` shows where each path came from and, for each missing tool, the download link and the folder it goes in. Engineering-notes proposal steps 1-3, in TOML instead of JSON (comments, no doubled backslashes). Unit tested.
- 2026-12-13 [ports] `pbr` run on every existing port (`pbrmatch.py port`, new): 4,192 vmats in 50 ports, 1,789 surface properties set or renamed, 267 detail textures, 344 normal maps restored, 6 broken normal maps (mask / colour textures as `TextureNormal`) replaced; automatic self-check, backups, then a `lighting` build of every map ([pbr-rollout-2026-12.md](docs/porting/pbr-rollout-2026-12.md)). Not seen in game.
- 2026-12-13 [pipeline] `pbr` step, part 2: puts back CS:GO `$surfaceprop` as `PhysicsSurfaceProperties` (CS2's name; ~90% of ported vmats had none, so default footsteps, impacts and bullet penetration) and `$detail` textures (mod2x), and gives two-layer blends per-layer roughness. The stock index now also holds CS2's 164 surface property names (rebuilt automatically when it lacks them). mg_damons_headshot: 50 surface properties, 5 detail textures, full rebuild for review.
- 2026-12-13 [pipeline] New `pbr` step (stage C default, stage D pass; `tools/pbrmatch.py`): materials rebuilt from CS:GO had CS2's default roughness 0.5 and flat normals. They now get roughness / metalness from the closest CS2 stock material (same name, else the `$surfaceprop` family median from a 5,146-material index read out of CS2's VPK), CS:GO `$envmap` / `$phong` shine as roughness (per-texel where CS:GO had a mask), and their `$bumpmap` back. Metalness only from same-name matches. `vtexc.decode(rgba=True)` keeps alpha. Applied to mg_damons_headshot: 111 materials, 34 normal maps.
- 2026-12-13 [port mg_damons_headshot] New port of Damon's headshot arena (CS:GO Workshop 1738856638) via autoport, then by hand: round weapon (AddOutput weapon key), arena teleports (AddOutput target, enabled with players inside) and the spawn-battle equip moved to the io script with a round-start trigger reset (logic_auto OnMapSpawn confirmed per round by skink52); fall-damage filter backed by script; prop_dynamic_glow -> prop_dynamic glow; probe volumes over the play space; lightcal x1.00 vs CS:GO. Compiled, not seen in game.
- 2026-12-13 [port mg_yolo_multigames] In-game verified by skink52: all 13 Dec fixes work (spawn, elevator, football, volleyball scoring / digits / unstick, brushes back after another game, round time); spawn-button sounds left untested on request.
- 2026-12-13 [port mg_mario_party] Bullet Bills turned 90° right: the CS:GO model faces forward only through its idle sequence (root +90° yaw), which CS2 props don't play. 17 of 20 Bills had Rz(+90) composed onto their angles; the 3 skink52 had already turned or moved by hand were left alone. Entity build; not seen in game. Gotcha added. Later the same day (skink52): the two hand-moved decor Bills went back to their CS:GO places and angles, and the climb's moving lasers got visible beams (func_brush `laser_mover_beams`; the import had dropped the beam entities, leaving only the trigger_hurt).
- 2026-12-13 [ports] Round-reset audit of all 51 ports for the mg_yolo_multigames bug (Kill or Toggle on a func_brush that was a respawning CS:GO func_wall_toggle lasts for the rest of the map): `docs/porting/round-reset-brush-audit.md`. Easy ones fixed yolo-style (Kill -> Disable, `resetBrushes()` at round start in the existing io script): mg_arcs_multigames (`1v1_deag_toggle`, `nope`; `wall_toggle_shotguns` and `spawnroomspotlight` left: shared names), mg_minecraft_multigames (4 picker walls, script only), mg_nature_multigames (5 Kills, 7 brushes). api.py --strict, tscheck, mock engine OK; deployed, entity / asset builds OK; not seen in game. mg_swag_multigames skipped (a community port exists, skink52); the rest need a new script, a rename or an in-game answer first (listed in the audit).
- 2026-12-13 [port mg_yolo_multigames] Volleyball score digits missing: they are func_brushes (from CS:GO func_wall_toggles), which CS2 keeps across rounds instead of respawning, so `kill_fb` (fired whenever another game is picked) deleted them for the rest of the map. Same for the volleyball net clip, football's middle wall, the wallhack walls and the scouts/wallhack hold walls. The 8 Kill outputs that hit a func_brush now Disable the brushes (explicit Kill for the rest; `NetOff` script input for the net clip), and the script puts all 58 converted brushes back to their start state every round. Map round time 600 -> 7 minutes (SlimeMG still forces 5 on multigames). Entity build + script deployed; mock engine OK; not seen in game.
- 2026-12-13 [trenchwarfare] HUD failsafe (skink52: the orders sheet stayed on screen after joining, "Moving up in 0s"): `hudGuard` hides, past the send-only-changes cache and on every layout copy, whatever the game state rules out (the sheet once deployed, 3 s overdue or 20 s shown; flight panels off a plane; plotting board off the sight; gas tint and prompt while dead; timed panels 2 s past their time), re-hides every hidden panel every 10 s and redraws a human's HUD 2 s after his first deploy; a deploy that throws is logged and retried with the sheet down. Mock scenario `hudstuck` (20 / 20, both seeds). Not deployed yet (CS2 was open); not seen in game (TESTING O5).
- 2026-12-13 [port mg_yolo_multigames] Playtest report fixes (script only): weapons stripped again 0.1 / 0.5 / 1.5 s after spawn while in the lobby (CS2 can give the knife after `OnPlayerReset`); no player-on-player damage in the spawn lobby or the elevator game; no damage in the football match except falling until `dmgfootball` is killed 5 s after a goal (the ball's crush damage was killing players); a volleyball that is wedged (unmoved 6 s away from its serve spot) or leaves the court goes back to its serve spot. Deployed and compiled; mock engine OK; not seen in game. Aim tower buy zones are CS:GO's own (at both aim tower spawns, marked by the buyzone sprites): kept (skink52).
- 2026-12-11 [trenchwarfare] Dawn / dusk rounds (a mist that burns off, or the dark closing in; star shells and new distant gun flashes on the horizon only in the dark), trench dressing (wattle and hurdle revetments, a telegraph line, crater scorch overlays; chain stage 8d_dress), floating / buried generated props seated (chain 8p_float, check_float in the gate), helmet and ladder LODs, the parked Fokker cowling fix redone after a deploy reverted it, `!crewlog` for the mortar-crew deaths.
- 2026-12-11 [trenchwarfare] Gas shells (a gas bomb per mortar every 2 min, [R] at the ammo box; a drifting cloud that hurts the other side, a rattle alarm and a yellow-green screen haze, no toasts; AI crews fire theirs at groups; chain stage 8g_gas, `tools/p_gas.py`, `tools/patch_gas.py`); HUD pack limit: 12 layout copies (8h_hud), texts of hidden panels cleared, a byte budget, a HUD reset on activate / team change (mock: one layout would have passed CS2's ~16 KB at ~16 humans; fullest copy now ~4.9 KB at 42); the script now polls R; model fixes: back-to-back shells pulled apart on the Dr.I cowling (z-fighting skink52 saw), the SPAD and 11 props (`tools/fix_backfaces.py`), overhanging end sandbags removed from all six walls (`tools/fix_sandbags.py`). Gate PASS (18 / 18 scenarios, both seeds); deployed and compiled 11 Dec; not seen in game (TESTING Y14-Y16).
- 2026-12-10 [trenchwarfare] Air spotting (an aircraft marks the enemies under it for 12 s on its side's mortar sights, a red diamond and a grid reference; a mortar kill on a spotted man is +1 to the pilot; AI crews aim at them first) and hessian screens along both trench -> woods runs (new chain stage 8w_screens, tools/patch_screens.py; models tools/p_screen.py): check_play's new woods-run sightlines go from 21-33 % clear to 8-18 %. Deployed 22:07 (gate PASS, 17 / 17 scenarios on both seeds) and compiled; not seen in game (TESTING Y12, Y13).
- 2026-12-10 [trenchwarfare] Barrage and push (a side well behind gets a creeping barrage on the enemy fire trench, then 35 s of double raid points with its bots crossing no man's land), star shell sounds (synthesised pop and burning fizz, emitters per rig), rotating briefing tips; the afternoon's front score and star shells deployed too. Mock: 16 scenarios, a second seed in the gate, six seed-fragile tests fixed; restage_out's sight-size check pointed at render_sight. Deployed and entity-compiled; not seen in game.
- 2026-12-10 [trenchwarfare] Rounds get a winner: front score (kills, aircraft, raids into the enemy's works, raiders stopped, spiked mortars; limit by player count; AddTeamScore + TerminateRound, a tally strip and a round report), star shells over no man's land (4 particle + moving light rigs, chain stage 8f_flares, a raid brings one up). Mock scenarios 15 / 15 (two fragile checks fixed). Simulated; deployed 17:15 the same day.
- 2026-12-08 [create] playermodels batch 15: MF DOOM and Ye (`mf_doom`, `ye_kanye`, HL2-style Workshop models) added on request, own first-person arms. Compiled, looked at, not seen in game.
- 2026-12-08 [cs16] r17: the round-result line was heard twice (skink52): CS2's announcer says "Terrorists win" / "Counter-Terrorists win" / "Round draw" (and the plant / defuse lines) itself after the script's 1.6 line. `RESULT_RADIO: false`: the script leaves those to CS2's announcer. Script deployed to all three arena addons; not heard in game. cs2-gotchas row added.
- 2026-12-07 [tools] `tools/probefix.py` (stage C step `probefix`; stage D after every pass that adds probe volumes): probe volumes over CS2's ~128-voxel cap cut into tiles, flood-filled volumes with the origin in the void or inside solid get an origin in open air. `mapsanity.py --light` also reports `probe_origin_solid`; `tools/probebake.py` checks a build's probe atlas (black air probes = WRONG). Applied with lighting builds to mg_kohztec_course (shadows on the boulder walls through solid walls: the boulder-run volume's origin was in the void and 9 small boulder volumes had theirs inside the boulders; now one 24 u volume at Priority High; whole-map volume 6 tiles), ba_jail_seaside (one 206 x 240 x 118-voxel volume -> 6 tiles) and mg_monsoon (valley + far volumes tiled, karst / tunnel / water origins out of the rock; `make_map.py` runs probefix, `check_world.py` check 9 the lighting checks). Not seen in game.
- 2026-12-07 [cs16] r16, before the dust2 Workshop upload: `!knife` removed (it took an inventory knife away and gave nothing back; default knives still show the 1.6 knife), script `TIMING` off, Steam descriptions without the AUG / SG 553 zoom and `!knife`. Lighting checks made active: `tools/mapsanity.py --light` (probe volumes over 128 voxels, probe origins in the void, moondome faces, env_sky without toolsskybox; on the pre-r15 vmaps it flags exactly the four inside-out nuke tiles and dust2's sky), run by cs21.6 `build_all.sh` and listed by stage C `probes`; `probecheck.py` exits 1 on a WRONG volume. Script deploy waits for CS2 to close.
- 2026-12-07 [cs16] r15: guns dark in sunlit spots: the probe atlases decoded and checked against traced sun rays (`tools/probecheck.py`). Four of nuke's six probe tiles had baked inside out (origins in the void with flood fill): tile origins now in air reachable from the spawns, no edge fade (`tools/probes.py`). On dust2 the baked data was right at the B tunnel exit; its dark gun was fixed by the sky change (in-game verified by skink52): moondome sky meshes removed (`tools/skyshell.py`; CS2 env_sky on toolsskybox) and dust2's lost toolsskybox shell restored. The three addon vmaps patched in place and final-lit.
- 2026-12-07 [cs16] r14: weapons dark in lit spots: CS2 caps a light probe volume at about 128 voxels an axis and had widened the arena maps' 24 u probes to 33-55 u; `tools/probes.py` tiles each volume (4 / 4 / 6 tiles), the three addon vmaps patched in place and final-lit; probe volume cap added to cs2-gotchas; cs21.6 TESTING.md pruned of the two-arena checks.
- 2026-12-06 [cs16] r13: grenade body fill on the right axis (r12's strip went in tilted: the axis now comes from the body wall's normals, not the lever and ring) and the HE fuse left alone; AUG / SG 553 have no zoom (`weapons_vdata.py` `NO_ZOOM`: no `aimsight`, `m_nZoomLevels` 0). Deployed to the three arena addons and compiled.
- 2026-12-06 [cs16] r12: FAMAS / Galil handguard filled on the player's side (`build_weapon.py` `mirror_missing` `mode: coverage`: mirror wherever the other side has nothing in front); CS:S flash / smoke / HE bodies get the strip the hand covered copied in (`items_build.py` `fill_gap`); AUG / SG 553 back on CS2's scope (dropping `aimsight` gave no zoom in CS2). Deployed to the three arena addons and compiled.
- 2026-12-06 [cs16] r11: closing the class menu without a pick (F over it opens the buy menu, cancel, !close, death) gives a random model of the team instead of none; mock scenario `classf`.
- 2026-12-06 [cs16] r10: player heads 2 u lower (the neck squeezed, `models.py` `HEAD_DROP`) and shoulders +4 u (skink52: heads still elongated), deployed to the three arena addons and compiled; Steam Workshop descriptions for cs16_dust2 / train / nuke (`tools/steam_description.py`, into each content addon folder).
- 2026-12-06 [cs16] r9 rebuilt and deployed early (skink52: "dont bother waiting for 2130"; one map, 32 v 32 spawns, final lighting on all three) and Workshop page art per map: `projects/cs21.6/preview/ws_*` renders the converted map with sun shadows, haze and tone mapping (2x supersampled), `ws_compose.py` makes a 1024 icon and 1920x1080 gallery shots under 1 MB into `out/workshop/<map>/` (not in git); `docs/workshop.md`.
- 2026-12-06 [cs16] r9: one arena per map (skink52: two are unnecessary), up to 32 v 32: `build_all.sh` builds one copy by default, the script puts everyone on the one map with no rotation; rebuild scheduled for 21:30 (`E:\offload\cs16_deploy_20261205\r9\build_r9.sh`).
- 2026-12-06 [cs16] r8: one `func_bomb_target` per letter covering both arena copies (four targets kept the radar's A on B whatever their order, designation or nav places; Valve's maps have two); CS:S grenades' one-sided pieces doubled (`items_build.py`). Deploy queued until CS2 is closed.
- 2026-12-06 [cs16] r7: radar A / B by nav place: an `env_cs_place` BombsiteA / BombsiteB round every bomb site (the game labels a site by its nearest nav area's place, else A = lowest entity index; r6's order idea was wrong); Galil / FAMAS missing near side mirrored from the far one (`build_weapon.py` `mirror_missing`); shoulders 3 u up (`SHOULDER_RAISE`). Deploy and final builds queued until CS2 is closed.
- 2026-12-06 [cs16] r6: radar A / B still swapped on dust2 with the designation and overview keys right: the bomb targets are now written B before A in each copy (CS2 seems to take the radar's A from the last bomb target, B from the first; `convert_map.py`), deployed vmaps reordered; the Glock plays 1.6's single shot `glock18-2` (`glock18-1` is the burst sound, which CS2 played per bullet; `sounds.py`).
- 2026-12-06 [cs16] r5: the arena copies stacked straight up again, far enough apart that the sun can't shade one with the other (dust2 10752 u, train 12288 u, nuke 22016 u; `convert_map.py`), so one full-detail radar fits both; the overview gives CS2 the bomb site and spawn positions (`bombA_x` ..., its A / B markers were wrong); Galil / FAMAS faces doubled in the mesh (`build_weapon.py` `double_sided`: the vmat back-face flag left the Galil see-through); player shoulders 1.5 u higher (`models.py` `SHOULDER_RAISE`).
- 2026-12-06 [cs16] r4 from skink52's in-game notes: C4 plants (generated trigger meshes were `physicsType "none"`, now "default"); the upper arena copy also moves sideways so its shadows miss the lower one (radar shows both); 1.6 HUD off by default (CS2's can't be hidden without chat) and stale HUD digits cleared; shorter player necks (torso stretch stops at the neck); `!knife` gives the Classic Knife class with the 1.6 model (CS2 swaps default knives for the inventory one); Galil / FAMAS back faces, AUG / M4A1 mags without the pieces around them, P2000 from the 1.6 USP, AUG / SG 553 1.6 zoom (no aim-down-sights); `mg_cs16` retired (archived off the addons).
- 2026-12-06 [cs16] Counter-Strike: Source Elites, HE / flash / smoke grenades and C4, and the 1.6 knife on the default CT and T knives (`projects/cs21.6/tools/items_build.py`: each fitted to its stock CS2 skeleton by three-view silhouette, parts by bone name); inventory knives keep their models, `!knife` / `/knife` swaps to the 1.6 knife. CS:S dedicated server in `E:\offload\css_ds`. Not seen in game.
- 2026-12-05 [cs16] `/` chat commands as script inputs (`cs16_cmd_<word>[_<arg>]`, passed on by SlimeMG's new `MapChatCommands`, CounterStrikeSharp hides `/` lines); `bot_quota_mode fill` (bots leave as humans join); Galil and MAC-10 mags found (`weapons16_build.py` auto-mag test sideways by the piece's middle); the arena addons' map script compiled (it was missing). Deployed and compiled in the three arena addons; not seen in game.
- 2026-12-05 [cs16] One addon per 1.6 map, `cs16_dust2` / `cs16_train` / `cs16_nuke`: the map twice, stacked 2048 u apart, two 16 v 16 arenas with the 1.6 bomb sites (`build_all.sh <HL> <CS2> <map>`, `convert_map.py` `CS16_MAPS` / `CS16_STACK` / `CS16_VOXEL`, light probes at 24 u); 23 1.6 gun models auto-fitted to the stock guns (`tools/weapons16_build.py`, Source 2 Viewer CLI decompiles) and set in `weapons.vdata`; player models' torso stretched evenly and upright with the shoulders at 1.6 height (the neck bulge; `preview/silhouette.py`, side IoU 0.61 -> 0.83). Built, deployed, compiled; not seen in game.
- 2026-12-05 [create] playermodels: `ragdoll_fix.py` applied to every custom player model in 7 addons (1,448 vmdls, recompiled) and run by `pipeline.py` on new batches; the slime-mg-models release has the fixed `.vmdl_c` (`playermodels_patch.zip`, `_own_arms_6`, `model_source_for_arms_6`; `get_models.py` takes the patch first). Not seen in game.
- 2026-12-05 [cs16] Gun sounds through `weapons.vdata` (`tools/weapons_vdata.py`: shot events pointed at new `cs16.*` events); ragdoll mass/damping/friction of the stock agent on the 16 cs16 models (new `create/playermodels/ragdoll_fix.py`, all 1444 other custom player models dry-run only); nav seed bug fixed (dust2 had 0 nav areas; `convert_map.py`, `tools/fix_nav_seeds.py`); loading slide text inside CS2's safe area; 1.6 weapons extracted to GLB (`tools/weapons16.py`, GoldSrc anim pose in `goldsrc/mdl.py`). Deployed and compiled locally, not seen in game; full map build for the nav pending. projects/cs21.6/docs/STATUS.md.
- 2026-12-05 [port ba_jail_seaside] Hole-in-the-wall walls non-solid with solid parented func_brush twins (skink52's fix for movers trapping players); new `tools/moversolid.py` applies it to any map by mover name; cs2-gotchas row. Entity compile; not yet checked in game.
- 2026-12-02 [trenchwarfare] Signs out of the revetments and parked planes (new last chain stage `patch_signs.py`; `user_edits` matches signs through its moves); the mines vertex-painted mud and dirt with stains, smoothed normals and 20 shallow pools; crater ponds no longer hang into a mine passage. [create] `vmesh.polymesh_open(smooth=)`: smoothed corner normals within an angle. Compiled, not seen in game.
- 2026-12-02 [trenchwarfare] Night: moonlight at under half the old sun, cooler sky light, auto exposure held at 0.45-1.05, darker mist, the 3D skybox lit the same (`night_skybox.py`); no man's land ground darker (`patch_smooth.py`); the dressing stations' iron laps closed; loading credit "Created by skink52 for Slime servers" and slide 2's opening times redrawn. Compiled, not seen in game.
- 2026-12-02 [trenchwarfare] Scoped rifles: the eyepiece ring was built inside out (`scope2.lens_end`, fixed in the builder; shipped models turned by `fix_rifles.py`), the Lee-Enfield lowered 1.5 u into the hands; parked hangar planes without pilots (`parked_planes.py`) and facing the team cameras with their propellers on the noses (`hangar_planes.py`); skink52's Hammer prop moves captured. Compiled, not seen in game.
- 2026-12-02 [create] playermodels batch 15: TF2 Scout, Soldier and Demoman (`tf2_scout`, `tf2_soldier`, `tf2_demoman`) added on request, completing the nine classes; own first-person arms. Compiled, looked at, not seen in game.
- 2026-12-02 [create] playermodels batch 15: TF2 Medic (`tf2_medic`, from the TF2 pack already used for five classes) added on request, own first-person arms. Compiled, looked at, not seen in game.
- 2026-12-02 [create] playermodels batch 15: Starkiller (Star Wars: The Force Unleashed II, Kamino outfit; `starkiller_kamino`) added on request, own first-person arms. Compiled, looked at, not seen in game.
- 2026-12-02 [trenchwarfare] Dressing stations without doubled walls or a gap round the mouth, the Mark IV wreck's inner faces back, the mine mouths closed, the woods' bushes pinned to full detail, rain that follows each viewer (`p_rain.py`; why the stock rain shows nothing: cs2-gotchas). Simulated and compiled, not seen in game.
- 2026-12-02 [create] playermodels batch 15: 17 Guilty Gear characters (14 Strive, 3 Xrd), own skeleton and first-person arms. `srcmdl.py` reads TF2-style `bip_` skeletons, material names with a dot resolve as in Source, `drop_materials` leaves out full-body line layers, `fetch.py` retries failed Workshop downloads in a clean SteamCMD folder. Compiled, looked at, not seen in game.
- 2026-12-01 [trenchwarfare] Skin off the first-person sleeves (`fix_sleeve_skin.py`), start cameras in the mine chamber and the hangars with everyone's feet on the floor (`patch_start.py`; prefab positions in cs2-gotchas), 8-minute rounds and a 42-minute time limit, timed openings at 2 and 4 minutes. Deployed, entity compile (0 failed); not seen in game.
- 2026-12-01 [create] playermodels batch 14: Giovanna, Jack-O' and A.B.A (Guilty Gear Strive, `ownarms`). `make_arms.py` sleeves stop 7 u above the elbow again (the cut never ran: joint name case), all 1377 arms rebuilt; `stock_arms.txt`: 35 models on CS2's arms (25 too bulky). First-person pictures redrawn (textures were upside down). `clothcheck.py`: no model here has the cloth bones or morphs reported to crash clients. Compiled, not seen in game.
- 2026-12-01 [create] playermodels: first-person arms previews (`fpview.py`) on every gallery model's pose picture (1395 of 1405; the rest keep CS2's stock arms), drawn in CS2's own idle poses read from the game. A forearm check of all 1409 models found three with none in first person (`lol_ambessa`, `lol_milio`, `lol_sivir`: Riot's `ElbowLower` was unmapped in `fbx_export.py`), reconverted. Compiled, not seen in game.
- 2026-12-01 [create] playermodels batch 13: 267 models with their own skeleton and CS2's arms (`ownarms`), mostly CS:GO models from GameBanana (`gamebanana.py`). `srcmdl.py` reads CS:GO and CS:S skeletons, Y-up exports and CS:GO's longer `.vtx` strip headers (the wrong layout silently dropped body parts; `giorno`, `nosacz`, `sinister_invincible` reconverted for it). Compiled, poses looked at, not seen in game.
- 2026-12-01 [create] playermodels: mode `ownarms` (every joint the model's own, CS2's arms) in `gmod2cs2.py`; Cone Girl (`cone_girl_cs2arms`) in the list and gallery. Compiled and pose-checked, not seen in game.
- 2026-12-01 [trenchwarfare] Final touches: smooth ground (16-u grid, one shared normal per point: every generated face had a flat one), mortar dugouts with plank lining, raised banks and hedges, fog without the height band that hid it, a fuller no man's land, real model sizes for the placer (`measure_bounds.py`) and `check_float.py` (deployed map before: 47 floating, 58 buried), rifleman <-> mortar swap in one life, `/` commands. Deployed, compiled (567 / 0 failed, nav 3,968); not seen in game.
- 2026-12-01 [space-racer] v0.7.3 (all three racers): a server's shop can lock and unlock the car colours per player, carried across the maps: contract, ids and owner's steps in `projects/space-racer-cs2/docs/SHOP_COLOURS.md`, reference CounterStrikeSharp plugin in `server/RacerColours/`. Free for everyone without a plugin (seeded traces identical to the live scripts). Compiled, and run on the local dedicated server with the plugin (bots standing in for players); not yet with real players.
- 2026-12-01 [trenchwarfare] Bots off (skink52): `CONFIG.BOTS_ON: false` (`bot_quota 0` + `bot_kick`, no script pilots or crews). Mock: fill runs force it on, new scenario `nobots` (14/14). Script compiled; not loaded in game.
- 2026-12-01 [create] playermodels: first-person hands for the GMod ports (`gmodhands.py`, `srcmdl_write.py`): the champion's own arms fitted to Valve's c_arms skeleton and written as v48 MDL/VVD/VTX without studiomdl; all 19 models of the League pack (read back and pictured, not yet seen in game).
- 2026-12-01 [cs2port] `trigsplit` drops flat loose faces; autoport's `water` step runs when any water is not swimmable yet, and `water` leaves world water under an instant-kill trigger, waterfall sheets and existing func_water alone; `matscroll` keeps see-through materials see-through (`F_BLEND_MODE`); `disprestore` builds open sheets where its closed body would be an invisible solid in the open (`displid.py`). New `tools/tests/test_water_trig.py`.
- 2026-12-01 [port mg_kohztec_course] Playtest fixes (`playtest_fix.py`): invisible lid over the pit removed, bhop pads 25 damage and back instead of death, waterfalls see-through; full compile.
- 2026-11-30 [hellmatch] 64 players (v0.2.3): HUD layout copies fdm_hud..fdm_hud5 (13 players each, the whole HUD at 64 instead of half), refused HUD text no longer retried every tic, renderer touches only moving things between Doom tics, input calls batched with runtime detection. Mock: script time about 40 % down at 64, output identical in 54 seeded trace comparisons. Compiled (entities-only), not seen in game.
- 2026-11-30 [cs2port] `zfight.py` (and `lightwall`, `visualcheck`) read mesh positions as `mesh_points` does: origins are absolute under brush entities (they came out doubled, so entity-against-world overlaps were missed on every port) and rotation counts. New `tools/tests/test_zfight.py`.
- 2026-11-30 [port mg_kohztec_course] Fourth round: z-fighting cleared map-wide, CS:GO's fall-damage immunity from the start arch in the io script, broken trigger pieces removed (`precompile_fix.py`); full compile 471 compiled, 0 failed, 14.7 min, not yet played.
- 2026-11-30 [port mg_kohztec_course] Third round (entity compiles, not tested in game): trapdoor teleport destination, soft landings, riding buttons, dead parents, trap room exit unblocked (waterfall sheets with toolsinvisible sides), CS:GO name-filter behaviour in the io script (`boulder_fix.py`, `names_fix.py`), drop pool swimmable (`pool_fix.py`).
- 2026-11-30 [cs2port] ADPCM wavs (MS, IMA) are decoded to 16-bit PCM in stage C `sounds` / `soundscripts` (`stage_c.adpcm_decode`, `tools/tests/test_wavpcm.py`); soundscripts now reports wavs it can't convert, and autoport holds a map whose build left sounds without a `.vsnd_c`. One ADPCM wav stopped the compiler silently and crashed mg_kohztec_course on load.
- 2026-11-30 [port mg_kohztec_course] Load crash (skink52; INT_DIVIDE_BY_ZERO in resourcecompiler.dll): `ambient/water/drip_loop1.wav` was ADPCM, so it, nine more sounds and the soundevents were never compiled. Converted and compiled; map VPK unchanged; not yet reloaded in game.
- 2026-11-30 [cs2port] `respawnwindow` falls back to disabled killers named *afk* when none covers a spawn (mg_kohztec_course guards the start area instead). New `tools/tests/test_respawnwindow.py`.
- 2026-11-30 [port mg_kohztec_course] Second round: clip boxes in the button rooms, gold fade, missing decals stood in, dead outputs removed; rebuilt clean (475 compiled, 0 failed). Not loaded in game: cs2.exe is set to run as administrator, so the in-game check can't launch it.
- 2026-11-30 [port mg_kohztec_course] Re-ported from scratch with the current pipeline (421 compiled, 0 failed; not loaded in game); skink52's 25 Oct Hammer edits carried over (`ports/mg_kohztec_course/tools/reapply_edits.py`), dead `AddOutput targetname` player names, bhop pads and the dart trap moved to the io script, respawn window added.
- 2026-11-30 [cs2port] `compat` `sharedparent` no longer renames an entity that a point_template lists by name: the rename dropped it from the template (mg_kohztec_course's darts).
- 2026-11-25 [cs2port] `physboxmass` and `spawndropfix` are stage C default steps (new builds only); legacy ports keep their physboxes and spawns (skink52). `compat` in stage D still leaves both out.
- 2026-11-25 [cs2port] cs2-slop-porting batch 2: `compat` gains `addoutfix` (AddOutput health / renderamt / rendercolor / rendermode → inputs, CS:GO-style added outputs → the `>` form), `physwake` (Wake for sleeping physics objects in physics triggers that get switched on) and `sharedparent` (shared parent names → the entity CS:GO picked, from the VMF); opt-in `physboxmass` (func_physbox SetMass to the CS:GO mass from CS:GO's surfaceproperties) and `debugwatch` (new `tools/debug_watch.js`, in-game dw_* console tools, API-checked). New stage C / D `matscroll` (TextureScroll → unlit scrolling vmat; ttt_terrortrain's skybox ground, mg_pokemon_adventure), `facescale` snaps BSPSource's 4-decimal scales, stage C `spawnlift` reports and stage D `spawndropfix` puts down spawns floating 16-48 u. Tested on scratch copies of 10 ports; ported maps not changed, nothing checked in game. [review](docs/reference/cs2-slop-porting-review.md#taken-batch-2-same-day)
- 2026-11-25 [cs2port] cs2-slop-porting 2026-11-24 recheck: new stage C / D `compat` (`tools/csgocompat.py`): switched lights no longer client-only (they never got their inputs: 147 on ba_jail_lightsout, 30 ba_jail_skylight) and light TurnOn/TurnOff/SetPattern renamed; trigger_teleport `use_landmark_angles` / `check_if_dest_clear_for_player` copied from the old key names (175 in 11 ports); StopSound before Kill / Volume 0 of ambient_generic (mg_arcs_multigames 38); DefaultAnim → looping IdleAnim (mg_antique_course 60); func_clip_vphysics toolstrigger faces → nodraw (13 ports); all-playerclip brush entities → func_clip_interaction_layer. `lighting.py` writes CS2 light style names (flicker_1 …, read from CS2's light_styles.vdata_c) instead of Source 1 pattern strings. Tested on scratch copies of 6 ports (rerun-safe); ported maps not changed, not checked in game. Review and census: [docs/reference/cs2-slop-porting-review.md](docs/reference/cs2-slop-porting-review.md#recheck-25-nov-2026-2026-11-24h)
- 2026-11-24 [space-racer][ironframe][hellmatch][hellmatch-ze] GOTV check no longer reads `tv_name`: Workshop scripts may not, and every call printed `DISALLOWED WORKSHOP CONVAR: tv_name` with a stack trace (skink52, Workshop Tools). The fixed name list (SourceTV, CSTV, GOTV, Slime Demo Recorder) is the whole check; all seven scripts rebuilt and compiled, no map compiles. Gotcha + cs_script note.
- 2026-11-24 [ironframe] Kills counted once on the podium card and the pilot plate: they added sum.pveKills and sum.bossKills (subsets of sum.kills) to it, so 13 AI kills showed 26 (skink52, Workshop Tools; there since 11 Nov). New test/kill_count.cjs (in build/run_tests.sh); 21 suites pass.
- 2026-11-24 [ironframe] HUD layout copies: Dunes and Sprawl carry ifr_hud..ifr_hud8 and the HUD driver puts each player on the copy with the fewest players, with the byte budget per copy (each copy is its own ~16 KB entity). Mock flows (6 humans) pass with 4 or 8 copies, where one copy under the budget failed 3 HUD checks; tools: mock option hudcopies=N, test/hud_cap.cjs two-copy test, CONFIG.HUD_TEST_COPY for the in-game check. Dunes via tools/vmapedit.py + an entities-only build (backed up with mapbackup), Sprawl from the generator. Not seen in game.
- 2026-11-24 [space-racer][ironframe][hellmatch][hellmatch-ze] HUD byte budget: the box's overflow lines (m_vecPanelIds[480/489], m_vecClassNames[162/203], [686/687]) show the custom HUD entity's whole packed size (~16 KB) runs out, so every script now keeps an estimate under 12.5 KB (classes, dialog texts, panel-id and class-name tables) instead of a class cap; 'Slime Demo Recorder' added to the GOTV names; IRONFRAME radar as column + row classes, coarser marker grid, garage cleared on close. Full HUD (mock): Hellmatch 32 humans, ZE ~10-12, racers ~10-11, IRONFRAME ~5; past that parts of the HUD wait instead of a crash. IRONFRAME's mock flows (6 humans) fail 3 HUD checks under the budget. All deployed and compiled; Workshop uploads to do.
- 2026-11-24 [space-racer][ironframe][hellmatch][hellmatch-ze] Fewer HUD classes per player: racers draw known lines as one picture (tools/hud_lines_pick.py, up to 250 a title), no pop / pulse classes, minimap shows the 12 nearest cars; Hellmatch / ZE picture every fixed text in their scripts; IRONFRAME radar 12 dots, pops only on hit markers. Mock at 12 humans: racers 2 140 -> 1 924, IRONFRAME 1 268 -> 1 075, Hellmatch 1 140 -> 971, ZE ~1 300. All seven maps deployed and compiled; Workshop uploads to do; not seen in game.
- 2026-11-24 [hellmatch-ze] The same HUD class cap and status-bar clearing as Hellmatch (CONFIG.HUD_CLASS_CAP 3000, provisional). Mock: 2 944 classes on at 64 humans (capped), 29/29 scenarios OK. Script deployed and compiled; Workshop update to do; not seen in game.
- 2026-11-24 [space-racer][ironframe][hellmatch] HUD class cap: the three racers, Dunes, Sprawl and Hellmatch keep every player's HUD classes under CONFIG.HUD_CLASS_CAP (3000, provisional) together, an equal share each, screen states always out. IRONFRAME's radar draws the nearest 24 mechs (layout 64 -> 24 dot panels). Hellmatch also clears its status bar in the lobby. Mock peaks at 64 humans: Space Racer 22 995 -> 3 012, IRONFRAME ~10 200 -> 2 980, Hellmatch 6 240 -> 2 944. All deployed and compiled; Workshop uploads to do; not seen in game.
- 2026-11-24 [space-racer][ironframe] Live JB box segfaults (Space Racer 20 + 24 Nov, Dunes 24 Nov): CS2's serializer overflowed the custom HUD's class state. All five maps now switch off classes on hidden panels (racers: lobby / race / results / vote / minimap; IRONFRAME: radar dots, teammate marks) and need fewer per item (racer car dots 4 -> 2, radar ally colour by default). Space Racer mock: 3 617 -> 2 140 classes on at 12 humans. Local probe: a layout also caps distinct class names at ~1024 (soft). Deployed and compiled in all five addons (Dunes / Sprawl also carry the GOTV fix); Workshop uploads to do; not seen in game. Spec for the box's operator: docs/reference/jb-box-crashes-2026-11.md.
- 2026-11-24 [ironframe] Live JB box OOM-kill 2 min 21 s into mg_ironframe_dunes: the script ran the GOTV client as a human pilot (`IsBot()` is false for it); now left out (`isGotv`). Local memory soaks (`tools/mem_soak.py`): with GOTV on, a Dunes visit still keeps ~300 MiB (was ~420) that the server never frees; cause still open (projects/ironframe-cs2/docs/SERVER_READY.md F2). 19 suites + mock PASS, Dunes deployed, simulated on the local server; not seen with a client.
- 2026-11-24 [cs2port] Follow-ons to the CS2-Porter round: `assets` rebuilds missing blend materials as two layers like Valve's importer (stage D `blendupgrade` for older ports); new stage C step `spotbeam` (point_spotlight and beam_spotlight → cones, rotating ones via func_rotating; mg_crash_bandicoot_course: 64); `stockmodels.py` (CS:GO chicken / hostage / agent props → CS2 stock models, opt-in); failed models in the cleanup report carry the importer's own error line. `lightcal` reports against relight and checks itself against the compiled lightmap (`lightmap_check`). Unit tested; one blend vmat compiled; nothing in-game verified.
- 2026-11-23 [cs2port][create] **Borrowed from CS2-Porter and Hammer5Tools (both MIT)** ([tracker](docs/porting/borrowed-2026-11.md)). New opt-in / report steps: `texlights` (lights.rad texture lights → self-illum / light_rect, from the BSP), `lightcal` / `lightcal_apply` (light brightness from the compiled light list + BSP line traces; found vrad's `_fifty_percent_distance` falloff is 2/65.25 × (1 + d/D + 63.25 (d/D)²), so relight's linear fit is far brighter for these lights (x0.04-x0.10 calibrated vs relight on antique / skyscraper); a lightmap check against the compiled bake says whether to trust it (1.14 on antique, 5.34 on skyscraper): stage C says so in TO CHECK), `fullbright`, `colorcorrect` (color_correction → inline lookup-table layer: compiled and decoded, exact within 1/255, so the cs2-gotchas row was corrected; CS2-Porter's Curves + Saturation was 7-27/255 off), `underwaterfog`, `blendpaint` (and `disprestore` keeps blend paint), `thintrig` / `thintrigfix`, `spawnlift` / `spawnliftfix`. New default steps: `numnames` (with `io`: names the importer read as numbers get their VMF text back; mg_antique_course's `000` train sound), `smoke` (smokestacks, dust motes, embers, trails → generated particles), `momentum` (Momentum Mod triggers → io script; simulated). `assets` also reads vbsp's material copies, `facescale` also fixes the importer's 8192-wide scales the VMF match missed. `skysplit.py --bsp / --room`. `rcompile.py asset` takes globs / `--list` and batches through `-filelist`; `create/vsmart.py` SmartProp tree + lint, `docs/creation/smartprops.md`; `pclocal root` stages the BSP. `navradar.py`: radar from a compiled map's nav mesh (VRF's nav format, v30-36; all 91 navs on the PC parse; tighter than `radar` on mg_trenchwarfare, misses nav-less rooms on mg_nanite_temple). Evaluated, not adopted: CS2-Porter's fake Source 1 game folder and MDL decompiler. Unit tested; vposts and one vmat compiled; nothing in-game verified.
- 2026-11-21 [hellmatch-ze] Round 4 (playtest fixes): lost soul zombie floats, zombies only respawn where they can reach live humans and open press-E doors, softer damage tint, zombie players no longer collide with each other or the horde, escape finale (escaped sides fight in FreeDM DM03; `ze_finale_wins` stat). 29/29 mock scenarios; deployed and compiled; not yet run in CS2.
- 2026-11-19 [hellmatch-ze] Round 3: ammo drops from the horde, stage resupply and weapon upgrade ladders, a bullet floor; horde scales with players (cap 24 + 4 per player, up to 96 per arena) with surges at every stage; ZE server stats (ze_escapes, ze_survivor_wins, ze_holds, ze_infections, ze_zombie_kills, ze_boss_takeovers, ze_boss_player_kills, best_ze_stage; plugin note `projects/hellmatch-ze-cs2/docs/SERVER_STATS_NOTE.md`); two larger 6-stage levels (E1M4 Supply Depot, MAP03 Crude Processing Center), 12 placements. 13/13 mock scenarios, 64 players 1.9 ms avg per tick at 96 AI per arena (simulated). Deployed and compiled; not yet run in CS2.
- 2026-11-19 [hellmatch-ze] Phase 2-4: three more levels (E1M1 Outer Prison, E3M1 Land of the Lost, MAP06 Janus Terminal; 4 levels x 2 placements, each Phase's own texture set, `tools/zereach.py` reachability gate in the build), zombie class choice while rising, balance pass (AI damage 0.6, per-human scaling, boss health cap per type), player boss takeover with AI hand-back, level-matched boss music, per-level loading screens with automap, Workshop art and description. 9/9 mock scenarios, api/tsc clean, 64 players 1.31 ms avg per tick (simulated). Not yet run in CS2.
- 2026-11-19 [hellmatch-ze] New standalone addon Hellmatch ZE (zombie escape, `mg_hellescape`, `projects/hellmatch-ze-cs2/`), designed in `projects/hellmatch-cs2/docs/ZE_DESIGN.md` (Hellmatch itself unchanged). Freedoom MAP01 converted once and placed twice (T and CT arenas), driven by a per-map JSON sidecar (`ze/map01.json`: stages, holds, blocks, spawn groups, boss, escape; validated against the WAD by `tools/ze_sidecar.py`). ZeRound/ZeArena/ZeDirector: dead humans rise as player-controlled monsters (imp, demon, lost soul, with first-person view art drawn from the Freedoom sprites) in the other side's arena; real cross-team CS2 kills, no team change. Script on the current cs_script API (api/tsc clean); 7 mock scenarios OK; 64 players 1.23 ms avg per tick (simulated). Compiled assets reused from Hellmatch by copy (`tools/deploy.py` through safepath). Deployed; map compile from the command line; not yet run in CS2.
- 2026-11-18 [trenchwarfare] The user's Hammer edits survive regeneration: `tools/user_edits.py capture` records a save's entity edits in `user_edits.json` (Hammer's save noise ignored: lightmap / tool UVs, default paint and keys, light brightness from lumens) and chain stage 9_user replays them under patch_guard; first capture = 19 edits (gallery supports, a log, a sign, two wire coils). Loading slides redrawn for the short front with the round-2 wording.
- 2026-11-18 [trenchwarfare] Round 2: fog that renders (CS2 has no volumetric fog: env_gradient_fog ground mist), woods and gallery soundscapes + recorded far artillery, smooth normals on patched terrain (the square patches), gallery timber sets out of junctions and low spots, mortar breastwork lowered and properly stacked, sign hulls, fixed tree LODs near play, flight dials without the wood panel, all HUD text rewritten, fewer dynamic shadows. Deployed, compiled (0 failed, nav 3,798); not loaded in CS2. `projects/trenchwarfare-cs2/docs/ROUND2_PLAN.md`.
- 2026-11-18 [trenchwarfare] Short front: the trench cut to its centre third (5 bays, 2 mortar pits and 2 dressing stations a side), forest skirmish and mine galleries kept at their size and moved in to meet the trench ends; the map is regenerated from the user's save (`tools/move_user_objects.py` moves their objects with their area and onto the new ground, `make_map_stage.py`) and the patch chain re-targeted by rule (`--find`). Pilot sights moved from world props to a pilot-only HUD (gun pip, blast-sized bomb ring, edge arrows); plane and mortar sounds layer stock recordings; a gentle fog is back (`patch_fog_2.py`). Gate PASS, deployed, compiled (0 failed, 0 DELETED, nav 3,798 areas); not loaded in CS2. Plan and record: `projects/trenchwarfare-cs2/docs/SHORT_FRONT_PLAN.md`.
- 2026-11-14 [cs2port][ports] **Water split undone.** The func_water "Failed to create physics hulls" compiler warning is harmless: water that has it (jb_sides_cs2, ba_jail_lightsout, ba_jail_skylight) can be swum in fine in game (skink52). The earlier entries today read it as "no water volume" without an in-game check, and 24 ports had their water cut into pieces on that basis (and ba_jail_keimusho 13 thin triggers thickened). All 24 vmaps restored from `.bak_watersplit_20261114_*` (the edited ones kept as `.bak_prerevert_*`) and rebuilt entities-only. The `water` pass no longer cuts; `watersplit` stays as an opt-in pass. Gotcha rewritten.
- 2026-11-14 [cs2port] Displaced func_water tops: CS2 gives a subdivided func_water mesh no physics hull at any size (`-world -phys` test maps: even 104 x 299 u fails). The three left over from `watersplit` (ba_jail_seaside's sea, ba_jail_keimusho's pools 8018 / 8022) have an all-zero displacement, so `watervol.split_volumes` now drops a flat subdivision and cuts the mesh like a brush (real displacement is still left whole and listed); the exact cut also no longer fails on a non-rectangular convex footprint (the sea is a hexagon). Tested options: keeping the displaced mesh for rendering only with `toolsnodraw`-topped pieces gives a `default` hull, not water; the water material on the func_water's own faces is what makes the PHYS `water` / `conditionallysolid`. Applied with vmap backups (`.bak_waterflat_20261114_161926`): sea 1,145 pieces, pools 25 + 3; entities-only rebuilds show 0 func_water hull failures. 3 new tests in `tools/tests/test_watersplit.py`. Deployed `watervol.py`, `tools/README.md`, pipeline.md. Compiled, not checked in game.
- 2026-11-14 [ports] `watersplit` applied to the 24 ports with func_water meshes over 384 u (2,321 pieces from 123 meshes), each vmap backed up (`.bak_watersplit_20261114_*`) and rebuilt entities-only (0.2-1.5 min each, all OK). The build logs show no func_water hull failure except three displaced water tops the cut leaves whole: ba_jail_seaside's sea and two ba_jail_keimusho pools. mg_swag_multigames' water is flat sheets with no depth. Compiled, not checked in game. Per-map lines in each `ports/<map>/README.md`.
- 2026-11-14 [cs2port] Water pass: CS2 gives a `func_water` mesh over ~500 u no physics hull (the mg_monsoon limit), and the ports have it: the build logs show 85 of 107 such meshes in 22 ported maps failing (`Failed to create physics hulls`, compile still OK), so that water could not be swum in. `tools/watervol.py` now cuts every func_water mesh over 384 u into closed pieces (`split_volumes`, run by `water`; new stage D pass `watersplit` for maps already ported), with `tools/tests/test_watersplit.py`. Compiled (`-world -phys` test map of six ports' water): 25 hull failures before, 0 after. The ported maps themselves are not re-run yet. Deployed to `C:\source1\cs2port\tools`.
- 2026-11-13 [monsoon][create] Playtest 1 integrated build (stage 5): batches S, W, G, P deployed and compiled together (map 53.1 min, `OK: 1024 compiled, 0 failed`, 13,739 nav areas). The first compile showed the river, marsh and oxbow `func_water`s with no physics hull (`Failed to create physics hulls`): curved or long water meshes get none, so `mv_terrain.water_volume` builds one closed prism per top face (rule in `docs/reference/cs2-gotchas.md`). W's props rebuilt with P's UV / atlas code, sandbag zero-area slivers fixed, flag A cover kept; `create/gmod_assets.py` gets batch S's inward-normals fix and `normals` subcommand. Ready for playtest 2: `projects/monsoon-cs2/docs/TESTING_MONSOON.md` "Playtest 2 checklist", record `docs/BUILD_LOG_1.md` "Stage 5".
- 2026-11-13 [monsoon][create] Playtest 1 batch P (prop quality, findings 16-18): `create/geo.py` UVs by arc length (box faces had ~1/9 of their texels; the edge bands smeared), `create/build_prop.py` atlas size from a texel density (toolkit.json `texel_density`, monsoon 512 px/m), `create/stock.py` CS2 tiling materials (`v_*`), project-generated tiles (`stock.GENERATORS`), per-piece `cyl` mapping and the hemi-octahedral CS2 normal decode; monsoon: `mv_tiles.py` (bamboo, sandstone, laterite), layered thatch with alpha fringes, rice-straw stacks and woven baskets on CS2 materials, SDF-sculpted Khmer lion and naga (`sculpt.py`), `tex_budget.py`, `prop_lint.py`. Record: `projects/monsoon-cs2/docs/FIX_PT1_P.md`.
- 2026-11-12 [monsoon] Integration pass (generated and checked offline, not compiled): image terrain applied (`layout.height = height_base + detail`, `tools/make_detail.py`, images in `tools/data/`), one model table `tools/mv_models.py` (converted GMod Mi-8, M101, M2 / DShK, vehicles, foliage with procedural fallbacks) exported as `models` in `layout.json` so the script reads seats / hubs / trunnions from data, camp re-laid out on a 1250-unit plateau for the Mi-8 rotor discs, guard tower hulls and parapet fixed, the four GMod uniforms copied in, `check_world.py` check 7 (every entity model exists).
- 2026-11-11 [create] Image-driven terrain: `create/terrain_img.py` (heightmap PNG <-> height function, cs2-map-mcp's terrain ops, gully / droplet / scree erosion, rock outcrops, protect masks, paint and foliage density images, hillshades) and `create/refimg.py` (facade photo rectify and read, photo vs frame sheets, plan over an aerial picture). The heightmap route, the ops and the reference tools are ported from Rmgs123/cs2-map-mcp (MIT); the erosion, splat and density parts are ours (upstream has none). 19 tests in `tools/tests/test_terrain_img.py`. Recipe for mg_monsoon: `projects/monsoon-cs2/docs/IMAGE_TERRAIN.md` (run on its height export, not yet applied to the map). Guide section 10.
- 2026-11-11 [ironframe] Far scenery painted into the arena sky panoramas (megacity skyline, mesas and refineries) instead of a 3D skybox: arena copies share one moondome sky at infinity (`tools/sky_vista.py`); gotcha added.
- 2026-11-09 [monsoon] New project `projects/monsoon-cs2` (mg_monsoon, second battle map): design doc, layout module, terrain/karst/water/lobby generator stages 1-3, first procedural props (helicopters, artillery, base, village). Paused with a handover in NOTES.md. `create/build_all_props.py` accepts lazy (callable) specs. cs2port_w2..w5 moved to `C:\source1\archive\cs2port_workers_20261109`.
Newest first, in local time. Entries before this repo existed were rebuilt from file dates on the PC, the cleanup logs and the records
of earlier Claude sessions. Dates taken only from file timestamps say "(file date)". Per-map detail is in [ports/](ports/README.md).

## 2026-11-11: current cs_script API everywhere, copies decided by content, strict API check in CI

- **[tools]** `jsapi.py`: moves a script off the `Instance.*` calls Valve's typings mark deprecated, one call at a time, by rules read from
  the typings; forms it cannot be sure of are reported and left alone. The six stage C generators that wrote deprecated calls
  (`gen_script`, `roundend`, `gameui`, `envglobal`, `physlaunch`, `animprops`) now write the current ones and fix the import line themselves.
- **[ports]** All 55 map scripts are on the current API: 317 calls in 36 files (`Console.Log`, `Entities.FindByName`, `Entities.FireInput`,
  `ent.FireInput`, `Entities.ConnectOutput`, `GameRules.SetRoundRemainingTime`), and mg_fred_all's damage gate by hand
  (`OnModifyPlayerDamage`). **Simulated only**: strict typings check, type-check (no new error) and the stand-in engine (same inputs fired,
  same commands, no errors, before and after). Nothing was compiled or loaded in CS2, and the scripts in the addon folders on the PC were
  not touched. Needs CS2 from 22 Oct 2026 or later.
- **[port mg_minecraft_multigames]** Re-ported with the new generators and loaded in CS2 (build 10955): the script imports `Entities`,
  `Console`, `GameRules` without error and `Console.ServerCommand` works in game. The round-end calls were not exercised (no round ended).
- **[autoport]** Two fake-console crash tests raced a timer against the client (failed on CI, passed on the PC): the fake game now dies on
  the first command after the load, and the crash dump is written before the console drops.
- **[docs]** README, CAPABILITIES, the pipeline reference, autoport and the ports index now say plainly that a ported map is mostly
  there, not Workshop-ready, and still needs a person to look at it.
- **[scripts]** `run_import.bat` and `run_fixrefs.bat` rename `vpk.signatures.aaa` back to `vpk.signatures` when their last import has
  finished: the file is out of the way only while the importer runs. The dry run says so. Not yet run through a real import.
- **[create]** `test/api.py`: DEPRECATED is told apart from INVALID and comes with the current spelling; `--json`; `--examples`; quoted
  globs; reads JavaScript held in `.py` generators; `test/api_allow.txt` lists deprecated calls kept on purpose, each with a reason
  (the live-test probe, whose console output was checked in game with `Instance.Msg`; the original addons under `projects/`).
  `test/mock_point_script.mjs` models `Entities`, `Console`, `GameRules` and `Entity.FireInput`.
- **[ci]** The API check is strict: an invalid call or a deprecated call with no allowlist reason fails. `check_repo.py` also catches
  bytes that are not UTF-8, binary data in a text file, and a tab inside a Windows path in a document.
- **[autoport]** `pclocal.py root` copies its inputs by content (`safepath.copy_atomic`: SHA-256, temporary file, verify, atomic replace).
  It used to skip a copy when the sizes matched and the working copy was not older, which left a stale `.vmf` after a re-decompile of the
  same length. It now says what it did with each input.
- **[repo]** `python cs2mapping.py project-report <project> [--vmap FILE]`: one read-only report from `context.py`, `api.py` and
  `mapdigest.py`. `mapdigest.py` adds references (scripts, models, sounds, particles), class-name targets and the `RunScriptInput` names sent.
- **[docs]** Fixed: `CLAUDE.md` and `scripts/README.md` had `C:\source1\cs2port<TAB>ools` (a `\t` read as a tab by an editing script);
  `projects/cs2-roguelike/docs/DESIGN.md` had three Latin-1 bytes (superscript two) in a UTF-8 file. No control character was found in
  `CHANGELOG.md` itself: the one an earlier audit saw (`source1<BEL>rchive`) had been fixed the same day, when the control-character check was added.
  `docs/reference/engineering-notes.md`: the settings-file plan with what a fresh count found, and a project-manager proposal.

## 2026-11-11: three helpers for the agent (project snapshot, typings lookup, map digest)

- **[create]** `context.py <project>`: one snapshot to read before a project's long documents (IRONFRAME's 145 KB status file gives 12 KB):
  resume / to-do / next-steps sections with line numbers, uncommitted work, scripts and the API they call, test commands, document outlines.
- **[create]** `test/api.py`: look a cs_script call up in Valve's typings, and `--check` a script's calls against them. All 55 port scripts
  call only what exists; 136 calls across them use names the typings now mark deprecated (`Instance.FindEntityByName`, `ServerCommand`,
  `Msg`, `EntFireAtName` ...), which the stage C script generator still writes. CI runs the check.
- **[tools]** `mapdigest.py`: a `.vmap`'s entities and I/O wiring without geometry, with filters and a wiring-only view.
- **[docs]** CLAUDE.md: run the snapshot first, look the API up before writing a call, read a map through its digest. Gotchas: CS2 stays
  in the state it was in for a build; one import at a time. (Corrected the same day: CS2 must be closed when an import starts.)

## 2026-11-11: the gaps the real run made testable (build and import previews, rerun backup, CS2 detection)

- **[scripts]** `build_maps.ps1 -DryRun` (also `--dry-run`, `-WhatIf`, `BUILD_DRYRUN=1`): per queue line, what would be compiled, which
  `.vpk` would be replaced (size and date) or created, the logs it would write; lines that cannot run exit 1. It changes nothing. Built
  files are now checked by sha256, not only size, before the compiler's copy is removed. `CS2_ROOT` / `CS2PORT` override its paths.
  `run_import.bat --dry-run` (or `IMPORT_DRYRUN=1`) lists what stage B would rename, unpack, import and replace.
- **[autoport]** "CS2 / Hammer is open" now means this install's `cs2.exe`: a dedicated server running from another folder (the slime-mg test
  server) made autoport wait for ever. `profiles.py` backs up the map before the respawn-window edit and keeps a `.bak` of `ttt_hud.css`.
- **[tools]** `stage_c.py`'s result JSON, `rcompile.py` and `mapsanity.py --json` carry `level` and `manual_check_required`
  ([compatibility.md](docs/reference/compatibility.md#verification-levels)): a clean compile says `compiled`, never more.
- **[tests]** `autoport/tests/test_autoport_safety.py`: `autoport.py --dry-run` leaves the pipeline folder exactly as it was (run through
  the real `main()`), and which `cs2.exe` counts.
- **[port mg_minecraft_multigames]** rebuilt end to end through the new delivery path (27 min; the `.vpk` within 300 bytes of 9 Nov), then
  rerun from stage C to see the map saved by `mapbackup` before the importer's copy went back over it.

## 2026-11-11: third review pass (junctions, job cancellation), and the first run on a real addon

- **[autoport]** `pclocal.py root` checks what it builds on: the addon name must be a plain name, the addon folder must be a real folder,
  and `<root>\content\<addon>` must be a junction to exactly that addon. It is read back after `mklink`; a plain folder, a broken link
  or a junction to anywhere else stops the run with what to remove (it is never replaced for you). The embedded zips are unpacked file by
  file: a name that climbs out with `..`, an absolute name, or a path through a link is refused.
- **[tools]** `safepath.py` tells the root from what is below it. The root may be a junction (the working root's layout); a link *below*
  the root is refused by `plan_copy`, `plan_pairs` and `write_atomic(root=)`, checked again just before each write (a link planted after
  planning), and `rollback` will not restore or delete through one. `links_below`, `link_target`, `check_no_nested_links`.
  `allow_links=True` (deliver: `PCLOCAL_ALLOW_LINKS=1`) is the way out for a PC whose delivery folders are themselves behind junctions.
  Rollback also removes the empty folders its run had created.
- **[mcp]** New `job_cancel` tool. Stopping a job kills a compile or a map edit half way, so `job_cancel`, `job_status` (which still takes
  `cancel=true` for older clients) and `game_stop` are no longer advertised as read-only or harmless.
- **[tests]** `tools/tests/test_links.py` (real junctions: links below a root, a link swapped in after planning, rollback through a link,
  job cancellation on a real child process), `autoport/tests/test_pclocal.py` `Root` (wrong, broken and plain-folder junctions, bad names,
  a zip that climbs out).
- **[port mg_minecraft_multigames]** used as the tester for the new delivery path on real folders: stage A, `deliver --dry-run`, `deliver
  --force`, `rollback` (all 50 destinations back to their earlier hashes), `deliver` again, then a full autoport run. The addon folders
  from 9 Nov were moved aside first, not deleted.

## 2026-11-11: second review pass (delivery, dry runs, atomic writes, MCP hints)

Unit tested and simulated only; nothing here was run against CS2 or a real addon. GitHub Actions has now run green on `main`
(repo checks, Windows and Linux unit tests, map scripts) after two fixes its first run asked for.

- **[autoport]** `pclocal.py deliver` goes through `tools/safepath.py`: every destination must be inside the CS2 install or the Source 1
  workspace, every source must exist, and a bad manifest copies nothing. Each copy goes through a temp file and is checked against the
  source's sha256; with `--force` an existing file is backed up (checked) first. New `--dry-run`. The run is recorded in
  `<root>\out\deliver_<stamp>.json`, which `pclocal.py rollback <that file>` undoes. Manifest format and command line unchanged.
- **[dry runs]** A dry run now writes nothing anywhere. `create/blenderkit.py --dry-run` used to write the script and the vmdl: that is
  now `--no-blender`, and `--dry-run` returns the texts and the files it would write (MCP `model_build`: `dry_run` writes nothing, new
  `blender` flag). `create/mapops.py` dry runs no longer write a `mechanics` op's script and HUD files. `autoport.py --dry-run` no longer
  writes lines to the dated log. `create/hats/pack.py` has `--dry-run` and will not prune through a link.
- **[tools]** `vmapedit.Map.save` writes through a temp file and leaves a map with the same bytes untouched. `matnames.py` saves the map
  with `mapbackup` (kind `before-matnames`) before renaming anything. `vmdlfix.py` and `gibfix.py` copy a file to `<file>.bak_<stamp>`
  beside it (checked) before replacing it. `safepath.write_atomic`, `plan_pairs`; `apply_plan` checks each copy against its source.
- **[mcp]** `destructiveHint` is true for the tools that can replace or delete what exists (maps, scripts, compiled and generated files,
  backups, any console command) and false for the readers; a plugin tool that declares nothing is assumed able to change things.
- **[ci]** `check_repo.py control`: no control characters in tracked text. It found three: two Windows paths in docs whose backslash had
  been eaten, and a regex in `create/playermodels/pipeline.py` whose two word boundaries had become backspaces, so its error filter
  missed lines it was written to catch. Actions updated to the Node 24 versions. The unused `projects/hellmatch-cs2/preview/package.json`
  stub is removed.

## 2026-11-11: repo review (docs, CI, file safety)

From an outside review of the repo. Unit tested and simulated only; nothing here was run against CS2 or a real addon.

- **[docs]** The PC is now described as the supported route everywhere (setup.md, CAPABILITIES, scripts/README, ai-workflow, CLAUDE.md said
  "cloud only"); the cloud route is marked as the older alternative. setup.md: a Requirements section (required / optional), the environment
  variables that replace the built-in paths, troubleshooting, and corrected rows (`modelsfromrefs.py`, `run_fixrefs.bat`, `addon_template`,
  `autoport/`). The stage C / stage D lists in pipeline.md and tools/README.md match the code again (`launch`, `ropes`, `envglobal` and 15
  stage D passes were missing; water is `anubis/anubis_water_canal`). autoport/README lists `--yes`, `--ingame`, `--ingame-launch`.
- **[docs]** Licence statements: four `create/` READMEs said "MIT, like the rest of the repo"; the repo has been PolyForm Noncommercial
  since 30 Oct 2026. No licence text changed. Three broken links fixed; a user-profile path removed from a port log.
- **[docs]** New: `docs/reference/compatibility.md` (the words for how far something was checked, what CI covers, versions last run with),
  `file-safety.md` (what each tool overwrites, backups, dry runs, rollback, known gaps), `engineering-notes.md` (paths, dependencies, and
  the proposals for one settings file, a `cs2mapping` command and dated release tags: proposed, not built).
- **[ci]** `.github/workflows/ci.yml`: repo checks, the `tools/` and `autoport/` unit tests on Windows (Linux informational), every ported
  map's script in the mock engine, the TTT suite, the mg_trenchwarfare type-check. `ci/check_repo.py`, `ci/check_links.py`,
  `ci/mock_ports.sh`. (First run on GitHub the same day; see the entry above.)
- **[tools]** `safepath.py`: name and containment checks (junction-aware), copy plans, verified backups, change manifests, rollback.
  `mapbackup.py` reads each copy back after writing it, checks the sha256 before a restore, and has `verify`. `prep.py` refuses an addon
  name that is a path and will not clear a work folder that is a link. `mcp_server.py` `script_write` refuses path-like names.
- **[autoport]** `pclocal.py apply` backs up and checks every file it overwrites (not only the `.vmap`), writes a change manifest, and has
  `--dry-run`; new `pclocal.py rollback`. Before a rerun puts the importer's map back over a map that has changed, autoport saves that map
  with `mapbackup` (kind `before-rerun`). `CS2_ROOT` and `CS2MAP_SOURCE1` now override the built-in paths in `autoport/` and in
  `prep.py`, `stage_c.py`, `mapcheck.py`.
- **[scripts]** `build_maps.ps1` skips queue lines whose addon or map name is a path. **[create]** `gmod_publish.py` checks the pack slug
  before deleting its folder. `requirements/`: pip lists per area with the versions last run with.
- **[repo]** `cs2mapping.py doctor | check | test` at the repo root: a read-only setup report (programs, packages, paths and where each
  came from, Valve's tools, PC copy against the clone) and the CI checks and unit tests in one command. Disk survey records git-ignored.

## 2026-11-10: IRONFRAME third playtest (Sprawl)

- [ironframe] Fourth playtest (evening): the HUD rebuilt under CS2's cap of 1024 panel ids per custom_hud_layout (it referenced 2 600; text is Labels with dialog variables now, 461 ids), legs and upper body joined at the waist joint with the leg twist limited to 75 deg, Bastion's torso block moved out of its legs model (`mdl2cs2.py --torso-to-upper`, `tools/hole_check.py`), team colours on the markers, booster particles parented at the engine transform. [create] the mock engine counts HUD panel ids (`panelids=N`).
- [ironframe] HUD rebuilt under CS2's panel-id cap (found in the 19:50 playtest: `The maximum number of panel ids has been reached`, bars and weapons blank): dynamic text is one Label + dialog variable per text instead of a glyph panel with an id per character; 5 846 ids -> 461, budget in `tools/hud.py`, `test/hud_ids.cjs`, `panelids=950` in the mock runs. Not deployed, not seen in CS2.
- [docs] cs2-gotchas / creation/hud.md / cs_script-notes: a `custom_hud_layout` keeps at most 1024 panel ids for good; how to count them with the mock; fonts a Label can use. `create/panorama.py` warns on the pixel-text helpers; `create/hud_check.py --label-font` draws Labels in a real font; `create/test/mock_point_script.mjs` `api.hudVar` / `api.hudIds`.
- [ironframe] Evening playtest fixes, deployed to both addons, Sprawl rebuilt: jets, step height and eased steps, lofted missiles (they flew to the ceiling and hit nothing under ~5 000 u), unguided launch without a lock, no phantom heightfield ramps near structures, adaptive AI fill, higher camera with no look-up orbit, thin beam ladder, a precache check for every model the script can use (`tools/cache_check.py`; Sprawl had no aura or objective models loaded: the ERROR models), shoulder units seated, baked-in weapons stripped from 10 frames, HUD message queue, lock prompts, frags / streak / overdrive read-outs, controls and loadout cards, garage facing and rotate buttons. Details: `projects/ironframe-cs2/docs/STATUS.md`.
- [docs] cs_script-notes: a FOLLOW_POSITION camera under the ground when looking up, top-surface heightfields, the collision sweep above the step height, a homing missile's turn circle.

## 2026-11-10: PC disk cleanup (C: was full)

- [pc] Freed space on C: on skink52's PC (the survey is a local record on that PC, not in this repo). Moved 11 folders, including `C:\cs2server`, to `E:\offload\`
  with junctions left at the old paths (`docs/porting/setup.md` "Offloaded to E:"). This is one PC's layout; another PC can be laid out differently.
- [pc] `C:\source1\sound` is now a junction to the install's `csgo\sound`; it had been a byte-identical copy.
- [pc] Deleted:
  - the SteamCMD downloads of items already extracted
  - old crash dumps
  - 393 content-addon backups from before 8 Nov (the list is a local record on that PC, not in this repo)

## 2026-11-10: ba_jail_seaside watermelons

- **[port ba_jail_seaside]** watermelons break: both stock `models/food/fruits/watermelon01a` props (and the map's asset reference) swapped to the imported CS:GO `models/props_junk/watermelon01` with its six chunk gibs, as on jb_mangaroons. Not yet rebuilt.

## 2026-11-10: cs2-map-mcp ported (validation, compiler, generators, live game, MCP server)

- **[tools]** From Rmgs123/cs2-map-mcp (MIT), written fresh as new files: `fgdcat` / `fgdcheck` (vmap vs CS2's FGDs), `mapsanity`, `visualcheck`,
  `rcompile` (presets, single assets, build-log reader), `mapbackup`, `release` (dry-run release plan), `propatlas`, `kv3text`, and `mcp_server.py`
  (stdio MCP server for all of it). 101 offline tests in `tools/tests`.
- **[create]** `primitives`, `meshedit` (CSG, UVs), `mapops` (JSON batches), `gen_*` generators (layout, buildings, world, kits, gameplay, light,
  physics), `matkit`, `sndkit`, `fxkit`, `blenderkit`, `mechkit` + `mech/*.js`.
- **[autoport]** Live game: `vconsole` (VConsole2, TCP 29000), `cs2live`, `livetest`, `crashdump`, `ingame_check`, `mcp_live`; new `ingame` build step,
  opt-in with `--ingame` / `--ingame-launch`. 65 tests against a fake CS2; only the console link tried on the real game.
- Not the default creation method yet: parts not ported and nothing run in CS2 ([docs/creation/guide.md](docs/creation/guide.md) section 9).

## 2026-11-10: IRONFRAME playtest fixes (AI aim, stuck screens, kill credit, podium, garage slots, radar, neon icons)

- **[ironframe]** AI aim model (reaction, lagging turn, perceived velocity, QB surprise, range / settle / motion error through the FCS; hard 93 -> 28 %
  hit rate from a standing target to one that just quick boosted), frame ap mods retuned (normal 44-55 %, hard 43-55 %). Pawn revive for the garage /
  spectator camera, round restart fallback, kill credit (pawn inflictor, score for AI-mech kills, no more kill-credit switch-off), podium with AI fill,
  garage R / L slots in turn, prop contact launch cap. HUD radar top left; icons and cards anti-aliased neon. Mock flow test `tools/mock_flows.sh`.
  Script + panorama deployed. slime-mg-gm `mech.cfg`: `mp_respawnwavetime_t/ct 0`.
- **[create]** `mock_point_script.mjs`: `scenario=<file.mjs>` (scripted sequences with their own checks, writable cvars), `Pawn.Reset()` modelled.

## 2026-11-10: mg_pirates CS:GO water and underwater fog, ropes parented to the masts

- **[port mg_pirates]** sea and 3D skybox sea in CS:GO's `liquids/inferno_water` colour and murkiness (`pirates_water_csgo.vmat`, cs2-slop-porting's
  WATER_CONVERT values), an underwater `env_gradient_fog` limited to the water by a `fog_volume`, `env_player_visibility` 1 / 1. Ropes: the importer's
  8 path_particle_ropes replaced by 16 cable_dynamic from the .vmf, parented to the masts so they sink with the ships. Backed up, not built.
- **[tools]** `ropes`: parented ropes keep their parent (caps prop_dynamic); path_particle_ropes the importer made from the .vmf ropes are
  removed instead of converted as well (they doubled every rope).

## 2026-11-10: hard-surface mech materials, Tripo GLB frames

- [create] `hardsurface_mat.py`: per-pixel roughness / metalness / AO / tint mask, mesh-edge paint wear, crevice grime and albedo-derived
  normals for converted models; `mdl2cs2.py` runs it by default (`--plain-mat` off) and now reads rigged GLBs (`glbrig.py`: Mixamo -> ValveBiped
  bones, quadric decimation with UV charts kept, `--decimate`, `--retint`). Hardpoints of bones without owned vertices fixed.
- [ironframe] All 20 frames re-materialled (`tools/upgrade_materials.py`, before/after sheets `preview/materials/`), damage skins re-derived;
  four Tripo frames (`tripo_scout`, `tripo_kestrel`, `tripo_warden`, `tripo_bastion`, status review, parts 21-24 pve until they get traits).
- [docs] models.md "Hard-surface materials (mechs, vehicles, armour)".

## 2026-11-09: IRONFRAME weighty walk cycles

- [ironframe] create/mech_anim.py: IK gait (planted feet, hip sink/rise, toe roll, hip yaw/roll/sway) -> legs clips walk, walk_back, strafe_l/r, run, reworked hover/boost/air/land/qb; upper walk_sway/run_sway/land; models.json stride/steps/hip_drop. mdl2cs2 split: everything below a thigh follows the legs (White Glint knee armour 'seha'). tools/review_anim.py: per-clip GIFs.

## 2026-11-09: IRONFRAME, a 64-player mech game with saved progression on the minigame server

- **[ironframe] v0.1.0** new project `projects/ironframe-cs2`: Armored Core style third-person mech combat (boost, quick-boost, hover, four
  hard-points, lock-on, stagger), modes Team Battle / Conquest / Skirmish / co-op Sortie with AI fill, a pure-JS core (sims, balance tables,
  66 mechanics checks), a CS2 adapter on Dogfight's pawn-ride pattern, a generated Panorama HUD (274 panels), 79 synthesised sound events,
  52 particle sources, 20 GMod Workshop mech frames converted with the new `create/mdl2cs2.py` (Source 1 MDL -> CS2 prop with bone-group
  split, hit spheres, hard-points), 22 weapon props, and the Dunes arena (14000 u terrain, generated with vmapgen; compiled in 37 min).
  Script 405 KB, tscheck OK, mock engine 64 players + churn 240 s clean at ~1 ms/tick. Server side: SlimeMG `IronFrame` module (mode `mech`,
  mailbox payloads, DB tables, `!garage`), harness test 3/3. **NOT YET TESTED IN CS2**; Sprawl and Orbital generators written, not run.
- **[create]** `create/mdl2cs2.py` (GMod/Source 1 models to CS2 props); row in `create/README.md`.

## 2026-11-09: five multigames maps from Briar's Dropbox, ported in parallel

- **[ports]** mg_minecraft_multigames, mg_nature_multigames, mg_pokemon_adventure, mg_arcs_multigames, mg_color_multigames: BSPs from Briar's
  shared Dropbox (`CSGO/compiled maps/minigames`), ported by autoport and built (0 failed compiles each); not yet tested in game or uploaded.
  Records in `ports/<map>/`. Pokemon, nature and arcs were rebuilt with visfit_lean hints after the 20 min vis budget (look for pop-in).
  mg_pokemon_adventure's author is unknown; mg_arcs_multigames packs commercial songs (decide before upload).
- **[ports]** mg_pokemon_adventure: music added, eight Pokemon FireRed & LeafGreen tracks shuffled from round start (`coursemusic.py`;
  WAVs encoded to 128 kbps mp3 with `lameenc`, since the PC has no ffmpeg).
- **[tools]** New stage D passes, which autoport now runs when the VMF needs them: `roundend` (game_round_end → script FireWinCondition with a
  forced fallback; player_weaponstrip → script strip), `weaponmodels` (CS:GO `models/weapons/w_*` props → CS2 weapon models, renamed ones
  mapped), `playercolor` (dropped `!activator Color` tints → script SetColor), `envglobal` (env_global and the logic_autos reading it → states
  kept in the io script across rounds).
- **[tools]** `mapcheck.py`: `SAFE_REMOVE` also covers classes no CS2 fgd defines (env_cascade_light, env_spritetrail added); `INPUT_RENAME`
  SetAnimation[NoReset] → ...NotLooping (CS2 prop_dynamic). `lighting.py`: open-region sampling in chunks (was > 6 GB on a big exterior, same
  result). **[autoport]** `pclocal.py root` adds underscore copies of embedded files with spaces (the importer's refs); `profiles.py` knows the
  new conversions; README section on running several workers at once and the traps hit (shared TEMP, build lock left by a vis-budget kill).

## 2026-11-09: ranged music resumes when you come back

- **[tools]** New `tools/rangedmusic.py`, also run by stage C `sounds`: CS2 culls an out-of-range voice (`voice_culling_threshold` 0.001 in the
  csgo_mega stack) and a non-looping one never restarts, so disco/jukebox music stopped for good once you left its range. Ranged events with
  ≥ 20 s of audio now get `voice_culling_threshold = -1.0` (keeps playing silently, in step when you return).
- **[ports]** Applied and compiled (vsndevts only; backups `soundevents_addon.vsndevts.bak_20261109`): ba_jail_lightsout, ba_jail_seaside,
  ba_jail_skylight, jb_mangaroons, jb_sides_cs2 (disco1–3, barbie, inthenavy, the Mangaroons songs), mg_enjoy_multigames (4 songs),
  mg_kohztec_course (metal man), mg_mario_party (slowly slowly). Not yet tested in game or re-uploaded.

## 2026-11-08: cs2-slop-porting 2026-11-08g recheck (pipeline)

- **[tools]** `splitfaces.mesh_write` links the open edges at corners where separate fans of faces meet fan to fan (`link_bowties`), as Valve's
  importer does: linked back to their own fan (what mesh_write wrote for most of them) the mesh crashes Hammer on load. Affects `splitfaces` and
  `trigsplit`; none of the 81 vmaps on the PC has the bad kind.
- **[tools]** New stage C step / stage D pass `particles` (`tools/particles.py`): info_particle_systems naming a CS:GO particle system get CS2's
  particle of that name (187 entities in our ports played nothing; 151 on mg_antique_course).
- **[tools]** New stage C step / stage D pass `rendermode`: Source 1 render mode numbers → CS2's only three names (kRenderNormal / kRenderTransAlpha /
  kRenderNone, read from the game DLLs). In-game look of the old numbers not checked yet (ttt_terrortrain windows, kohztec `climb_endbutton`).
- **[tools]** `doors`: doors with no move sound get CS:GO's default (`DoorSound.DefaultMove` / `RotDoorSound.DefaultMove`, doors/default_move.wav at 0.2);
  reruns no longer double outputs or reuse `port_door_N` names. `run_c.py` default list gains `rendermode`.
- **[autoport]** `profiles.py`: the `particles` TO CHECK lines for ambiguous / custom names are `minor` (an unknown line holds the map); CS2 VPK
  not staged still holds it (`missing`).
- Tested on scratch copies of four ports (no entity removed, no doubled output), not in game. Ported maps unchanged. The rest of the script, ranked:
  [docs/reference/cs2-slop-porting-review.md](docs/reference/cs2-slop-porting-review.md). Gotchas: render modes, particle names, default door sounds,
  the bowtie crash, the `toolsskybox_occluder` path.

## 2026-11-08: ttt_island recompiled; the no-recompile rename withdrawn

- **[port ttt_island17_pezversion]** the repacked `ttt_island.vpk` (entry below) loaded but had **no collision** anywhere (skink52,
  testing from Hammer). `scripts/rename_map_vpk.py` is removed; the gotcha now says to recompile under the new name. The content vmap
  is now `maps/ttt_island.vmap` and skink52 is recompiling it.

## 2026-11-08: ttt_island17_pezversion renamed to ttt_island without a recompile

- **[port ttt_island17_pezversion]** the compiled map now loads as **ttt_island**: new `scripts/rename_map_vpk.py` repacks a map vpk
  under a new name (copies `maps/<name>.vmap_c`, `.nav` and the top-level world files to the new name and rewrites the paths and
  resource ids in the new map file and manifests; ids are MurmurHash64B, seed 0xEDABCDEF). Tested on the dedicated server: the world
  loads and SlimeMG runs TTT on it. Side files renamed, old vpk and cfg stub removed (originals archived). Gotcha added: renaming
  the vpk alone fails (`CREATE_SERVER_FAILED`). The content `.vmap` still has the old name: Save As before the next compile.

## 2026-11-08: map scripts reach a server plugin on Workshop maps (echo)

- **[ttt]** `ttt.js` sends `echo ttt_srv_msg …` and `echo ttt_srv_hello` instead of the bare commands: a dedicated server drops
  Workshop map commands that are not on Valve's allow list (`DISALLOWED WORKSHOP COMMANDS: ttt_srv_hello` on the server manager's
  server with ttt_minecraft), and `echo` is on it. Arguments unchanged. `test/run_mock.sh` lets `echo` through while the script is
  switched off (passes). The skyscraper's map data is now keyed `ttt_skyscraper` (`maps/ttt_skyscraper.json`), the name its Workshop
  build loads as; under the old key ttt.js registered none of its alpha triggers. Copied into all four TTT addons on the PC.
- **[space-racer] v0.7.1** and **[hellmatch] v0.2.2**: stats go out as `echo mgstat …` (same arguments); both mocks require the prefix.
  The racer mock passes (0 off-contract commands); Hellmatch's mock needs build outputs this PC doesn't have, so its built
  `freedm.js` was patched like the source and checked by syntax and by running its stat sender. Copied into the PC addons.
- Needs Hammer rebuilds and Workshop updates: ttt_minecraft, ttt_skyscraper, mg_space_racer, mg_neon_racer, mg_depth_racer,
  mg_hellmatch. Gotcha and cs_script note added. slime-mg-gm's SlimeMG reads the echo lines (and still the plain commands).

## 2026-11-08: mg_insomnia_course and mg_lego_course music without console spam

- **[port mg_insomnia_course]** the 8 music soundevents were plain `csgo_music` (spams "Unable to acquire convar value: snd_musicvolume_rush…"); now Hellmatch's form with `volume_convar = "snd_menumusic_volume"`, compiled. **[port mg_lego_course]** the same fix.

## 2026-11-08: ba_jail_keimusho built without vis

- **[port ba_jail_keimusho]** player bodies vanished (weapons stayed) at some camera angles around the cell block; `vis_enable 0` fixed it with fine FPS,
  so the map now builds without `-vis`. **[scripts]** `build_maps.ps1`: `$NoVis` list of addons built without `-vis`.

## 2026-11-08: League of Legends champions (batch 12)

- **[create] playermodels**: 142 League of Legends champions through the rigged-import route (`lol_export.py` bulk export from
  modelviewer.lol, `lol_catalog.py`); exporter learns Riot naming variants, `_SNAP` helpers, orphan props (`drop_orphans`), folded tails
  (`fold_bones`); library at 1145. Private testing only (Riot Games' models).

## 2026-11-07: player model gallery; ba_jail_keimusho fire game stop button; builds with CS2 open

- **[port jb_mangaroons]** watermelons break: all 202 stock `models/food/fruits/watermelon01a` props swapped to the imported CS:GO `models/props_junk/watermelon01` with its six chunk gibs and `fruit_objects01` material, copied from ba_jail_seaside's content into the addon (stock watermelon01a breaks into gibs CS2 never shipped).
- **[create] playermodels**: batch 10 (309 models, library at 1000; 9 sexualised picks left out), then rigged FBX imports:
  `fbx_export.py` (Blender) + `fbxprep.py` feed any rigged humanoid FBX through the GMod converter; first two: It Takes Two's Cody (own fit:
  the rigid fit put his shoulders level with his head) and May (batch 11, private testing only: commercial rips). Batch notes have pictures;
  gallery cards show the author and drop author tags like [K]. [docs](docs/creation/gmod-playermodels.md#rigged-fbx-imports-not-from-gmod).

- **[scripts] build_maps.ps1**: no longer waits for CS2 to close. Tested: a command-line build runs with CS2 open if CS2 was started first and
  stays open (quitting it kills the compiler), and the .vpk copies into the game. Threads = logical cores - 2 (ba_jail_keimusho final 49 min vs 70.6
  at 5); `-html` dropped from the entity/lighting line. Docs: pipeline.md stage D, setup.md, cs2-gotchas.md.

- **[port ba_jail_keimusho]** Fire game kept hurting after Stop: `fireoff` only disabled `firehurt1-10`, so a fire from 11-20 burned on
  invisibly. Stop now disables, unsweeps and locks all 20 (again at 2.5 s, after any case output still queued). Bump mine HUD text centred.
  [fix_20261107_firegame.py](ports/ba_jail_keimusho/fix_20261107_firegame.py).

- **[create] playermodels**: [GALLERY.md](create/playermodels/GALLERY.md), a browsable picture grid of all 691 converted models
  (fun skins first, then A-Z with a letter bar; name links to the Workshop item; tags for fun, similar character, fit warning).
  A picture opens the model's front view in every still pose (`img/poses/<slug>.jpg`). Generated by `listmodels.py`.

## 2026-11-06: GMod hats and accessories for the minigames shop (create/hats), first-person legs

- **[create] hats** (new, [docs/creation/gmod-hats.md](docs/creation/gmod-hats.md)): research: CS2 agents have no head attachment, so a
  hat is a prop **bone-merged** onto the pawn (`FollowEntity`), built on the agent skeleton with every vertex on `head_0`; 12 `fit`
  bodygroup copies for GMod models' lower heads; hidden for the wearer via CounterStrikeSharp `CheckTransmit`. Converter
  `hat2cs2.py` (Pointshop lua replayed onto an HL2 citizen and mapped to a stock agent's head; mirror-symmetry facing; autofit by
  kind; catalog overrides), `browse.py`, `fetch.py --scan`, `suggest.py`, `listhats.py` ([HATS.md](create/hats/HATS.md)).
  18 Workshop packs, 193 models looked at, 174 hats kept (GMod Tower, Pointshop hat packs, Splatoon gear, PAYDAY masks, JoJo,
  Hokage hats...). Reference head: tm_leet_variantf from CS2's VPK (`s2/agent_mesh.mjs`). Gotchas: bone merge for head cosmetics,
  fit copies, CheckTransmit for first person, first-person legs (render alpha 254).

## 2026-11-06: GMod player models batch 9 (691 in all), duplicates flagged, parallel conversion

- **[create] playermodels**: batch 9: 291 models from 396 new Workshop items (browse.py --search with 18 extra terms; X-Men incl.
  Rogue for skink52). New `dupes.py` (possible duplicates flagged, kept); `cleanup.py --unchosen`; `pipeline.py --jobs/--timeout`;
  chest check skips models without a chest. Dropped in review: Mad Mahoraga, Omni-Man, Elsa, Toothless, FragTrap, Grug (2),
  a hate-symbol model and an unsuitable meme name. autoport/watchdog.py prints UTF-8 (a Workshop title crashed it).

## 2026-11-06: GMod player models batches 7-8 (396 in all), team tint, head hit box rules

- **[create] playermodels**: batch 7 (40, half fun) and batch 8 (192: every distinct character left in the packs already started).
  Converter: GMod PlayerColor / TF2 team tint baked in (27 older models reconverted); stock head hit boxes kept within 1 u; head hit
  box on the top of the body for models without a head mesh (B2 droid); optional `HEAD_SNAP` (off). SteamCMD re-download gotcha
  (appworkshop_4000.acf) in the guide. Dewrito bags dropped (chips scatter).

## 2026-11-06: GMod player models batches 5-6 (164 in all, 30 fun skins), base-game textures, additive materials

- **[create] playermodels**: batch 5 (55, incl. a Grim Reaper for deathrun) and batch 6 (30 fun skins: Kermit, Homer, Rick, TF2
  mercs, Teletubbies, troll face...). Base-game HL2/CS:S materials from the GMod dedicated server (SteamCMD app 4020) via new
  `vpk.py`, searched last; additive effect materials left out; limb warning 5 u (GFL2 Leva dropped: thighs bent mid-way);
  `fetch.py --suggest --scale`. Cartoon-proportioned models (Peter Griffin, Shrek, Grug, Weegee) dropped pending a skeleton-length test.

## 2026-11-06: GMod player models batch 4 (80 in all), Workshop candidate finder, server test

- **[create] playermodels**: batch 4: 30 more models (32 converted, Batman and the Saints Row Ronin dropped after review) -> 80, all
  compiled ([BATCH4.md](create/playermodels/batches/BATCH4.md), [MODELS.md](create/playermodels/MODELS.md)). New `browse.py` lists Workshop
  candidates not in the catalog. UTF-8 catalog/titles; `--only a,b` accepted as the usage lines say. All 80 passed the minigames
  server's bot test (slime-mg-gm `--gmod-models`: worn, hits by hitgroup like stock agents, no errors). Cleanup freed 3.9 GB.

## 2026-11-06: GMod player models batches 2-3 (50 models in all), converter fixes

- **[create] playermodels**: batches 2 and 3 (20 each) -> 50 converted, all compiled; list in
  [create/playermodels/MODELS.md](create/playermodels/MODELS.md), per batch in `BATCH1-3.md`. Converter: per-model head (and neck) hit box
  moved onto the model's head (`fit_hitboxes.py` for converted models; hit box fit report); generated stand-ins for HL2's shared eye/mouth
  textures; bodygroup default = option 0 like the game (party hats/riot shields/gear had appeared on 11 models); 3-finger rigs aligned;
  low-poly limbs split where the twist changes sharply (forearms no longer flatten into ribbons) and hard-skinned elbows/knees softened;
  duplicate VMT keys resolved like Source (first wins); legacy LZMA `.bin` without end marker extracted; finger-fit and rig warnings.
  New: `fetch.py --suggest` (selection rules), `batchnotes.py`, `listmodels.py`, `cleanup.py` (freed 8.6 GB). Guide updated.

## 2026-11-06: GMod player models -> CS2 (create/playermodels), batch 1 of 10

- **[create] playermodels/**: SteamCMD workshop download + GMA extract (`fetch.py`, `gma.py`), a Source 1 MDL/VVD/VTX reader with bones and
  weights (`srcmdl.py`), VTF/VMT reader (`vtf.py`), the converter (`gmod2cs2.py`), a hands/wrists check (`handcheck.py`) and the batch
  runner (`pipeline.py`: convert, preview, compile, report, contact sheet). Method: uniform scale only, each limb turned into CS2's bind pose at
  its own length; arms and hands seated on CS2's pivots (fingers were wrung apart when 2-3 u off); sleeve cuffs follow the hand near the wrist;
  upper torso recentred on CS2's spine; warnings for bulky chests, hands inside the torso and mismatched rigs. Guide:
  [docs/creation/gmod-playermodels.md](docs/creation/gmod-playermodels.md).
- Batch 1 ([create/playermodels/batches/BATCH1.md](create/playermodels/batches/BATCH1.md)): 10 models in the new `gmod_playermodels` addon, all compiled;
  SWAT and V.A.R.T. warn for armour bulk. Not yet tried in game. Work folder on the PC: `C:\source1\playermodels\`.

## 2026-11-05: ba_jail_keimusho bump mine HUD, all-Medium vis, final build mode

- ba_jail_keimusho: the bump mine "MOUSE1 THROW" card stuck on screen across rounds (round-start reset cleared the HUD's sent-state cache, so the hide was
  skipped). Now shown once per player per round for at most 5 s and wiped on death, spawn, round start/end and bump_off. Every vis hint set to Medium
  (props still popped). Details: [ports/ba_jail_keimusho](ports/ba_jail_keimusho/README.md).
- `build_maps.ps1`: `final <addon> [map]` queue line / argument for a release build (2048 lightmaps, VRAD quality 2). The "CS2 is running" wait now only
  counts cs2.exe from the Steam install, so a dedicated server in another folder no longer blocks (or, run unattended, spins) the build.

## 2026-11-05: CS2 scripting update (Entities export) checked

- **[create] point_script.d.ts** refreshed from CS2 build 2000942 (5 Nov) in `create/test/` and the five project copies (the old copy predated
  the 22 Oct update too). Old `Instance.*` entity/console/round methods are deprecated but still present; no script changes needed. All 54 port and
  project scripts type-check with no new errors. Old-to-new table in [docs/reference/cs_script-notes.md](docs/reference/cs_script-notes.md#entities-and-io-from-script).

## 2026-11-05: Hellmatch reports stats to a server plugin (mgstat)

- **[hellmatch] server stats.** `CONFIG.SERVER_STATS` (off by default; replaces `MONSTER_KILL_COMMAND`) sends `mgstat <slot> pve_kills <n>`,
  `boss_kills <n>` (batched per player, once a second) and `lms_wins` to a stats plugin; a plugin can also switch it on with `RunScriptInput mgstat_on`
  on `fdm_script`. Bots and warmup skipped. Script v0.2.1; mock-tested (`stats`, `statsinput`, `lmsonly`), unchanged trace with it off. The map needs a
  Hammer rebuild and re-upload to carry it. Not yet run in CS2.

## 2026-11-05: TTT map messages reach a server plugin through ttt.js

- **[ttt] plugin channel.** Switched off, `ttt.js` now forwards every map message to the server as `ttt_srv_msg <slot> <activator> <op> <id>`,
  and says `ttt_srv_hello` at load so a plugin can switch it off at once instead of racing `SERVER_WAIT`. Reason: on CounterStrikeSharp
  1.0.379, reading entity IO connections crashes the server, and its input hooks miss zero-delay map outputs. Verified in game that a map
  script's `Instance.ServerCommand` reaches a dedicated server. Mock-tested (`test/run_mock.sh` allows only `ttt_srv_*` commands while off).
  The TTT maps need rebuilding and re-uploading to carry it. SERVER_MAP_ENTITIES.md §1 documents it.
## 2026-11-05: Workshop map cfg stub shadows a server's per-map cfg

- CS2 gotcha: the tools' stub `cfg/maps/<map>.cfg` ships in Workshop uploads and wins over the server's per-map cfg while the map is mounted (found on the racers by the slime-mg-gm map tests). Next-compile notes for the racers (README) and Hellmatch (STATUS): re-send CVARS_ALWAYS each round, check `mp_force_assign_teams`, delete the stub.

## 2026-11-05: Hellmatch v0.2.1 script delivered to the content addon

- Hellmatch: freedm.js v0.2.1 (server stats via mgstat, 45e4f04) copied into the mg_freedm content addon; not yet built in Hammer or uploaded.

## 2026-11-05: Hellmatch reports stats to a server plugin (mgstat)

- **[hellmatch] server stats.** `CONFIG.SERVER_STATS` (off by default; replaces `MONSTER_KILL_COMMAND`) sends `mgstat <slot> pve_kills <n>`,
  `boss_kills <n>` (batched per player, once a second) and `lms_wins` to a stats plugin; a plugin can also switch it on with `RunScriptInput mgstat_on`
  on `fdm_script`. Bots and warmup skipped. Script v0.2.1; mock-tested (`stats`, `statsinput`, `lmsonly`), unchanged trace with it off. The map needs a
  Hammer rebuild and re-upload to carry it. Not yet run in CS2.

## 2026-11-04: TTT works on servers with their own TTT plugin

- **[ttt] server off switch.** One workshop upload per TTT map now serves both kinds of server. `ttt.js` starts 3 s after the map loads
  (`SERVER_WAIT`); a server TTT plugin that sends `ttt_script RunScriptInput ttt:server` keeps it off for the map (players can't: `ent_fire` needs
  `sv_cheats`). `projects/cs2mapTTT/docs/SERVER_MAP_ENTITIES.md` is the plugin author's reference for the maps' traps and testers.
  The mock engine gained `noinputs=` and `fire=name@s`. Mock-tested; not yet in game.

## 2026-11-04: mg_minecraft_adventure fire and lava animation

- **[port mg_minecraft_adventure] fire error texture, lava tearing.** Two CS2 findings: a sheet with alpha must be power-of-two to compile, and `F_TEXTURE_ANIMATION`
  never wraps inside a cell, so it cannot animate a tiled face. New stage D tool `tools/animprops.py`: tiled flipbook faces → skinned `prop_dynamic` models stepped
  by the io script (Hellmatch's method), tank props glued to their tracktrains at round start. Gotcha and tool index updated.

## 2026-11-04: mg_mario_party would not load since the 3 Nov CS2 update

- **[port mg_mario_party] load crash fixed.** `item_assaultsuit` in the weapon slot of the armour-only `PlayerEquip` (the known
  game_player_equip crash from goldeneye): the slot is empty and `mario_io.js` gives the armour (`Item_PlayerEquip`, fired by
  `stripperTrigger` next to the equip). Found from the minidump's stack strings after a first wrong lead: the bullet-cannon
  `trigger_push` `speed 9999999999` (last console line before the crash) is only a wrapped-int warning; it is clamped to 1500 anyway.
  `mapcheck.py` now reports `overflow` (clamped with an out path) and `equip_item`. Backups `mg_mario_party.vmap.bak_pushspeed_20261104`
  and `.bak_equipitem_20261104`. Verified: loads after an entity build.

## 2026-11-04: racers get a move set per title, the cars retuned, cars sit on the road

- **[space-racer] v0.7.0.** Each title has its own four E moves on the same cars (Neon: Light Trail / EMP / Overclock / Firewall and boost
  trails; Depth: Ink Cloud / Depth Charge / Hydrojet / Undertow and pressure). The cars were retuned for all three games (since the +200 km/h
  the Hornet won 8 races in 100 to the heavy cars' 0.5; now every car wins 2.3-4.3). The CS2 side sits each car on the road under its four
  corners, so a car turned across a steep incline no longer digs in (`CONFIG.CAR_CLEAR`, `CAR_CLEAR_SLOPE`). Space Racer's trackside pylons
  are braced again (its track models had not been rebuilt since before that fix). The build now runs on the Windows PC (scipy, fonts,
  `fileURLToPath`). All three addons rebuilt onto their Hammer maps; the maps need a recompile (five new sound events).
  Detail: projects/space-racer-cs2/CHANGELOG.md.

## 2026-11-04: round time in minutes

- **Round setup: `mp_roundtime 10`, not 600.** The cvar is minutes, not seconds. New ports get 10; `de_` maps get no `mp_roundtime` and keep
  CS2's own. Existing ports keep their 600 (not run as a correction; a `roundcfg` rerun keeps a roundtime the map already has). `stage_c.round_setup`.

## 2026-11-03: course respawn window, course music, switched lights, Lego spawn door, mesh weld

- **de_nuketown: particle cables → cable_dynamic.** Its 6 `path_particle_rope` overhead cables (16 nodes) are now `cable_dynamic` ropes built the
  keimusho way (`tools/ropes.py` extended: `particle_ropes`, `ropes.py <vmap in> <vmap out>`; stage C / D `ropes` run it with or without a .vmf):
  same node positions, cable.vmat, the rope's own radius and node radius_scale, no caps; originals removed. skink52 then sagged them by hand in
  Hammer (piecewise Bezier, the chord/3 handles dragged down); ropes.py now writes that for every rope and cable (CS:GO ones included, instead of
  extra parabola nodes): sag from Slack when given, else `1.2 * sqrt(length) * cos²(angle from level)`, none above 80° unless over 1,500 u, fitted to
  the hand values; mechanics in cs2-gotchas. Not yet built.
- **de_nuketown: missing gibs and bus skins.** `gibfix.py --csgo <CS:GO content root>` (new): refs that exist nowhere are reported instead of
  listed, and a vmdl's break pieces whose models exist nowhere are dropped with generic chunks in their place (CS:GO's refrigerator03 and stove02
  point at HL2 gibs CS:GO never shipped). Nuketown: 7 CS:GO gibs to import (`maps\de_nuketown_fix_refs.txt`), fridge and stove on metal chunks,
  the bus's three never-packed skin materials pointed at bus.vmat; refs imported (12 models, 0 failures). Map regenerated with the sag rule.
- **ba_jail_skylight: trim mesh floating above the floor** fixed by stretching the 468-face mesh's bottom row of vertices to z = -704 (it sat 0.35..0.85 above the floor top; moving the whole mesh had opened its top join). The whole-map weld below was the wrong tool for it.
- **ba_jail_skylight: hairline gaps between meshes, tried and reverted** (new `tools/meshweld.py`): vertices that had drifted off the grid in Hammer (floors 0.125 high, walls 0.035 low, trims in between) put back onto the prefab's vertices or the grid and welded across meshes, positions only (real near-miss pairs 3,414 -> 229). Rebuilding the half-edge arrays instead crashed Hammer's post-load fixup. The position-only map opened but did not fix what skink52 sees; map restored from the backup. Cause of the visible gaps still open.
- **projects/cs2-roguelike (new): Nanite Temple**, a 64-player roguelike in one map: a generated vmap (`tools/vmap.py` on `create/vmapgen`) of a lobby, a pool of 12 vault rooms of 9 kinds, 8 staging buy rooms and a 3-tier arena, all sealed boxes at z = 0 joined by script teleports; a dressing pass (`tools/dress.py`: 2,149 stock props from the Anubis, Ancient, Aztec, Cache, Overpass and Nuke kits, 56 CS:GO decals from the lightsout import as static-overlay quads, puddles, ivy, candles, wiring); cs_script with squads, floors, staging, breach, showdown, three classes and pooled-prop guardians hurt by real bullets (eye-to-impact segment test). Mock-tested at 24 and 64 players; first CS2 compile OK (2.5 min, 326 assets, 0 failed); in-game test pending. Guardians are Tripo studio models (golem, shard drone, sentinel; 220 credits) imported with `tools/import_glb.py` (self-illum mask from the baked-in glow, +X facing); the sentinel was regenerated once because Tripo painted gibberish runes round its lens. First in-game test (skink52): no HUD (the css preload named two missing loading screens and failed the whole layout; fixed), drones mobbed the squad on landing (waves now rise out of the floor after a 3 s grace, one every 0.6 s, never within 560 of the entry plate, 2.5 s teleport immunity), the golem slid (procedural stomp and hover motion through Move angles), turrets spun (sentinels no longer turn), the lancer was a sign (Tripo lancer), the world read as a museum (grime pass with stock HR overlays on every wall base, mid-wall, ceiling leaks, corner dirt, floor grime, moss, scorch; neon edge strips, floor light grids, server racks with coloured lamps, breaker boxes and cable drops; 702 -> 2,786 meshes), solo play (MIN_PLAYERS 1, `!skip` dev command). Design in `docs/DESIGN.md`.
- `tools/respawnwindow.py` (new): on course maps, players who die before the spawn AFK killer switches on respawn; `port_respawn_window` turns
  `mp_respawn_on_death_t/ct` off 5 s before it fires (skink52). On 15 courses (antique, balistic, circle, color_dev, draw, egypt, faohu, galaxy,
  insomnia, jahoukarail, kohztec, lego, metal, minecraft_adventure, simpsons); autoport's course profile runs it on new ports.
- `tools/coursemusic.py` (new): shuffled music for courses with none (balistic, circle, galaxy, insomnia, lego, fred_all, bob2): ba_jail_skylight's
  four songs plus three or four from the other jb_ discos and mg_ maps, the next song when one ends. Songs are renamed after their source map.
- `mapcheck.py`: CS:GO's TurnOn / TurnOff on CS2's lights (and fog) → Enable / Disable; lights the map switches or recolours → Stationary with no
  bounce light (Dynamic only when parented or already Dynamic; shadows off over the 4-light shadow-slot limit), on 9 maps. Disco floors
  (4+ switched lights in 4+ colours close together) get shadows off and are reported: skylight, seaside, jb_sides_cs2. autoport and polish pick both up.
- mg_minecraft_adventure: C418's Minecraft music (Minecraft, Mice on Venus, Sweden, Cat, Aria Math; skink52's files), shuffled the same way, and a
  Steam description crediting it. coursemusic writes `sounds/port_music/credits.txt` from the songs' tags; autoport's description adds a Music list from it.
- `zfight.py` no longer hides or moves faces across entities when either is switched, moving, breakable or parented, faces of undrawn entities,
  or faces behind see-through covers (skink52 spotted it on antique's status signs). The 2 Nov polish had done that on 15 maps (763 hidden and 15 moved faces;
  yolo 340, mario_party 107, faohu 115, ttt_minecraft's lake 45): restored from the pre-polish backups, and those maps rebuilt with lighting.
- Tripo CLI installed on the PC and signed in; noted in `docs/reference/external-tools.md` (used only when skink52 asks for it; run as `tripo.cmd`).
- mg_lego_course: the spawn door reversed when a player blocked it and stayed shut until its next Toggle; now Open / Close, Wait -1, Force Closed.

## 2026-11-02: polish pass over every port

- `autoport/polish.py` (new) brings ported maps up to today's rules in place: round setup, fires, respawning props, entity check, z-fighting,
  model explosions, lights off walls (`lightwall.py`, new), upside-down torches (`uvflip.py`, new), bodygroup names. Run over all 29 mg_ ports
  and ttt_minecraft (about 1,500 lights moved, 54 torch faces flipped in mg_minecraft_adventure), and round setup only on the rest.
- Round setup: `sv_airaccelerate 2000` on every map, `mp_limitteams 1` on de_ maps (skink52). Ours now joins a map's own spawn
  `point_servercommand` instead of adding a second one: de_rats_1337 had got a clashing pair (roundtime 150 vs 600) and was redone. The map's
  roundtime wins (mg_fred_all 720, mg_smee_tower_cs2 450); its own airaccelerate becomes 2000 (mg_awp_submarine, mg_mario_party,
  mg_swag_multigames, and in the scripts of mg_50arenas, mg_lego_course, mg_metal_course_level_2).
- Bake queue: entity-only builds for the round-setup-only ports, lighting builds (skink52's `-world` arguments) for the 30 polished maps.

## 2026-11-02: TTT round reset, tester fix, trap prompt; round setup commands

- cs2mapTTT `ttt_convert.py`: **round reset**. Each round's preparation puts back every entity the map's logic switches, recolours or counts
  (CS2 keeps what the last round did), Kill → Disable where that works, and Killed water / breakables / buttons respawn from templates.
  It also turns on a traitor check marked StartDisabled that nothing enables.
- ttt.js: per-map `post_time` (ttt_minecraft 20 s, for the trip to the End after the diamond win); the trap prompt gets its own dark box and a wider
  aim cone. ttt_minecraft: furnace display, lava, lake, tester and the rest reset each round. Built only after CS2 is closed.
- stage C `roundcfg`: `mp_limitteams 0` on maps with only one team's spawns, `mp_solid_teammates 0` on `mg_` maps (skink52); a rerun adds only the
  commands a ported map lacks.

## 2026-11-02: Steam descriptions, model explosions, partial builds, no focus-stealing windows

- `build_maps.ps1`: `entities <addon>` / `lighting <addon>` queue lines run skink52's entity-only / lighting-only Hammer builds from the current
  .vpk (ttt_island17 entity build: under a minute instead of 10–15). autoport: `review redo <addon> build --mode entities|lighting`. Build logs
  written with `-html` are read correctly.
- Windows autoport opens (worker, monitor) start minimised and never take focus, so they can't pull you out of a fullscreen game.

- autoport writes `<addon> STEAM DESCRIPTION.txt` into every content addon folder (`autoport/templates/`: the cs2mapTTT blocks for TTT, a port
  template for the rest), built from what the port has. A hand-edited one is never overwritten. Written for ttt_terrortrain and ttt_island17.
- `tools/propexplode.py`: cs_mdl_import drops a model's prop_data explosion, so only props with their own ExplodeDamage exploded. Props now get
  their CS:GO model's values (ttt_island17: 4 barrels and a gas can besides phys26; ttt_terrortrain: 4 barrels). autoport runs it in fixups.

## 2026-11-02: map checks (entities, z-fighting, gibs), respawning props, model compile fix, Anubis water

- New tools: `mapcheck.py` (Hammer's Check for Problems against CS2's own .fgd files, removing dangling outputs and converting or deleting classes
  CS2 lacks), `zfight.py` (coplanar overlapping faces: covered ones hidden, the smaller of two materials moved 0.25 u forward; overlaps pressed
  against a back face ignored), `respawnable.py` (prop_physics_respawnable → prop_physics + point_template + env_entity_maker, no script),
  `vmdlfix.py` (names the empty bodygroup choices cs_mdl_import writes, which CS2 refuses to compile).
- autoport runs all four, plus a gib check before every build (generic CS:GO chunks; missing gib models imported first), the fork's `ropes`, and
  re-counts z-fighting after fixing. New rules in its TO CHECK sorting for ropes and sight-line corridors.
- Water materials → `anubis/anubis_water_canal` (was `liquids/nuke_water`), skink52's choice.
- ttt_island17: window bars and a door now compile, 58 respawning props, lwglass2 / ladder dismount / leech errors gone, z-fighting fixed. Both TTT
  maps rebuilt. The new vis sight corridors pushed Island17's vis past autoport's 20-minute limit, and the lean-hint rebuild took 8 minutes.
- README.md, docs/porting/pipeline.md and tools/README.md describe PC-local runs and autoport as the normal way to port.

## 2026-11-02: skink52's keimusho fixes built into the tools (vis, overlapping pushes)

- `visfit.py`: thin Medium stretches along long sight lines across gaps, so props at the far end don't pop out of view. Walkable cells holding props or
  gameplay entities never fall to Lowest. No hint boxes for clip, nodraw or trigger-only areas. Stage C `vis` and stage D `visfit` / `visfit_detail` all use it;
  `visfit_lower` / `visfit_lean` don't.
- `push_tail.js`: an up push on the ground gives back only the friction it took and never more than last tick's speed. It used to add about 9% a tick wherever
  real friction was lower (slides, water), which is what made keimusho's up+forward pushes speed players forward. Checked by running the script against a simulated floor; not tested in game.
- Stage C `push`: an up push overlapping a forward push stays a real CS2 trigger_push at 40/700 of its CS:GO speed, as skink52 did on keimusho.
- New stage C step / stage D pass `ropes` ([tools/ropes.py](tools/ropes.py)): CS:GO move_rope / keyframe_rope → `cable_dynamic`, skink52's keimusho method
  (rope_braid_1, radius Width/4, tinted rope-end caps where ropes meet a surface; electrical cables use cable.vmat, no caps), with sag from Slack. Template:
  `tools/cable_template.vmap`, made from his keimusho rope. Tested on 6 maps' VMFs (save and reload), not yet opened in Hammer or built.

## 2026-11-02: autoport map types, review queue and dated log

- Launch: maps typed or pasted on one line or several, found by name under `bspsrc-windows`, then shown with their type, existing ports
  (`existing_ports.txt`, Steam Workshop, GameBanana) and PC checks before anything runs.
- Map types ([profiles.py](autoport/profiles.py)): TTT gets the full cs2mapTTT install, run on a copy so the repo doesn't change. Courses get a finish-score check.
  Jail maps get `iofix`, `visfit_detail` and an I/O audit. Unknown prefixes are held.
- Everything missing, wrong or unknown goes to `logs\autoport\<date>.log`. This includes entity classes that vanished with no known conversion, tool messages
  and build errors no rule knows, and crashes. A map with such items is held; the rest build. `autoport.py review ready|accept|redo|hold|skip|close` is
  Claude's feedback line, and a held map builds by itself once marked ready ([REVIEW.md](autoport/REVIEW.md)).
- TTT ports skip the duplicate check: other people's TTT ports need a dedicated server, while ours play from the map's script.
- Found by the new build check: the cs2mapTTT HUD doesn't compile without its four git-ignored background images (`Tried to register an empty resource
  weak-reference`), so a new TTT map had no HUD. autoport copies the images in, or strips them for flat colours. cs2mapTTT's README is corrected.

## 2026-11-02: autoport (unattended ports on the PC)

- New [`autoport/`](autoport/README.md): BSP in, built addon and a cleanup list for agents out, running only on the PC with nobody watching. `tools/` and `scripts/` are reused unchanged.
- `watchdog.py` kills hung steps, runaway steps and slow vis compiles; `monitor.py` is the live progress window.
- Vis: hints are refitted after the skybox split and displacement restore, with `visfit_detail` when `visfit` finds almost no play space (ttt_terrortrain: 0.0 → 1.1 billion cubic units).
- `Failed loading resource "scripts/detail_prop_types.vdata_c"` is in every build log on the PC, working maps included, so autoport ignores it.
- First ports through it: [ttt_terrortrain](ports/ttt_terrortrain/) and [ttt_island17_pezversion](ports/ttt_island17_pezversion/), built but not tested in game.

## 2026-11-02: monorepo (all skink52 CS2 repos merged)

- hellmatch-cs2, space-racer-cs2, cs2-fighter, trenchwarfare-cs2, cs21.6 and cs2mapTTT imported into `projects/<name>/` with full history (`git subtree`);
  cs2-fighter's unmerged `anim-v3` and `polish` branches kept as `archive/cs2-fighter-*`. Old repos get a pointer README and are archived.
- `CLAUDE.md` routes "we're working on X" to the project folder. Old repo links, Workshop description sources and sibling paths (`../cs2mapping`) repointed.
- Shared tools reconciled: every diverged copy now has one master with the other behaviours kept as options (`toolkit.json` for trench settings), and all
  copies are byte-identical in `libsync.json`. Merged: dmx (three APIs), glbmesh, vpk, synth, music_analysis, merge_snd (+sndevents), pixfont, retro, skies,
  build_prop, build_all_props, clean_stale, fx_models, make_skybox, modelio, placer, ext_smd, glb2cs2_multi, vtexread, dump_entities, stock. Each checked
  old vs new on real or test inputs: identical (trench prop build 424 files, seeded WAVs, 20 track skies, 3000-placement placer run, vmap round-trips).
  Left separate (different programs, same name): loading, shot, hud_preview, vmap, vmf, assets, patch_vmap, per-game hud/sounds/make_map/build_all and src/*.js.
- Fixes: neutral ext_smd/glb2cs2_multi wrote models outside the folder placer reads (now `<prefix>/ext/`); TTT `run_mock.sh` exited early with no args.
- `scripts/make_links.bat` + setup.md: the `C:\source1\links\` junction layout so Claude Code works from `C:\source1` alone.

## 2026-11-02: cs2-slop-porting 3.5 features (pipeline)

- New stage C steps (also stage D passes): `fire` (env_fire → stock `burning_fx/env_fire_*` particle + 2/s burn trigger_hurt with CS:GO fire.cpp I/O; env_spark → spark particle), `splitfaces` (lit faces over 512² cut on a 512 grid), `waterprobe` (one probe volume per water surface crossed by several), `culled` (faces culled under water rebuilt from the VMF), `displaybrush`, `trigmat`, `toolpaths`, `trigsplit` (skink52: multi-mesh trigger_teleport/hurt/multiple → one entity per piece), `origindup` (C reports, D deletes), `nullparams` (runs with `io`; fixes doubled outputs after restore_io). New `tools/repair.py`, `splitfaces.py`, `waterprobe.py`, `vpcf66.py`; `firefx.py` rewritten.
- `physpush`: push_mass.js v7 rules (85 per pusher, team pushing, 350 mass cap, 0.12 s contact grace, flush contact, damage cancelled only for the player pushing). tscheck + mock engine OK.
- Generated particles (steam, fire, spark, tesla, glowfix) now vpcf66. `sounds`: radius 0 = play everywhere.
- Tested on a synthetic addon (all steps, mesh_check clean, rerun-safe); untested in game. Gotchas corrected: heal trigger_hurts work in CS2 (skink52).

## 2026-11-02: ba_jail_keimusho cell doors

- `radar.py`: water (func_water tops and water-material floors) drawn see-through, and only where the top floor under it (terrain, pool bed, props) is below the water line: func_water boxes are usually much bigger than the visible water. Nodraw water tops skipped. Log line gives the share of each water face drawn. ba_jail_keimusho radar re-rendered.

- ba_jail_keimusho: the 4 push-zone trigger_multiples put back (skink52 had swapped them for func_conveyors, which didn't push); slide pushes 350 → 150.

- Stage C `io` step pads vector/angle keys with fewer than 3 numbers (CS2's compile drops the entity otherwise).

- ba_jail_keimusho: the celldoor2 cell doors didn't open. The compile dropped the 6 func_movelinears, so the props had no parent. Cause: their `movedir` was `0 90` (2 numbers), which CS2's compile rejects; now `0 90 0` (confirmed). Not Solid was also cleared on the way; the doors were also given unique names (`celldoor2_1..6`), with the buttons firing all 6.

## 2026-11-01: trigger_push emulation rewritten (ba_jail_keimusho slide game)

- `tools/push_tail.js`: pushes now copy CS:GO base velocity instead of holding the velocity at the push speed: position moved by push×dt, own speed untouched (run/strafe on top), momentum handed over on exit, vertical push as acceleration, no ground friction under an upward push. ba_jail_keimusho's `keimusho_push.js` regenerated. The other ports' `_io.js` scripts in `ports/` still have the old push and pick up the new one when their io script is regenerated.

## 2026-10-31: ba_jail_keimusho fixes, `lightcover` pass

- ba_jail_keimusho third pass: env_fire → generated fire particles (new `tools/firefx.py`), vis hints with `visfit_detail` (new stage D pass: Medium over busy enclosed cells, maps open to the void). Fixed `radar.VTEX` staying usable as a template for tesla/steam/glowfix.
- ba_jail_keimusho second pass against the v3 BSP: lights from v3, climb-ball pushing, trigger sweeps (hurt + teleport) for triggers enabled with players inside, door and button sounds, point_spotlight beams (new `tools/spotbeam.py`), underwater lights, a stock decal, script-moved props drawn with `Move`, validation script. `radar.py` skips beam materials; `radar_props.py` skips weapon/player models.

- ba_jail_keimusho: 9 double doors given back their second-leaf opener, 12 equips → weapon0 slots + TriggerForActivatedPlayer, skipping-rope case values as float strings, trigger_push → script push zones, samurai-mask power-up (speedmod x3, gravity, invisibility, 200 HP) and water-race gravity in separate cs_scripts, rock dodgeball push via seaside's pushscale.js, lights rebuilt from v2 `_light`, stationary lighting, radar, loading slides and credits. Details: [ports/ba_jail_keimusho](ports/ba_jail_keimusho/README.md).
- ba_jail_keimusho (later): scripted bump mines (decoy → pooled CS:GO bump mine prop → launch), 2048 px radar with textures and props.
- New `tools/radar_props.py` + `tools/mdlmesh.py` (CS:GO model triangles on the radar); `radar.run` takes `extra_polys` and writes the vtex max dimension from `size`.
- New `tools/lightcover.py` (stage D `lightcover`): stationary lights by line-of-sight floor cover per roofed compartment, for maps that `lights` sees as one open compartment.
- Gotchas: func_tanktrain exists in CS2; AddOutput gravity/health on players; no-script logic_case float-string variant (unverified). ai-workflow: >25 MB files go through SendUserFile + fileUuid.

## 2026-10-30: cs2-slop-porting 2.0 features (lighting rebuild, overlay quads, dropped IO)

- Ninja-Chris's repo is now MIT (Ninja-Chris + skink52). New since 29 Oct: `vmap_asset_slop_import.py` 2.0 (2026-10-29h) and `rebuild_lighting.py`.
- **`relight`** (stage C `lights` default, stage D pass): every imported light deleted and rebuilt from the VMF: colour (`colormode 0`; importer wrote 6600 K white), `_lightHDR`/`_lightscaleHDR`, spot cone/softness and target aim, range, start-dark/switched/styled → Dynamic, `light_style`, `SunSpreadAngle`. `lightbright` gets the same fixes in place (keeps hand edits). Stationary pass's added lights use the map median brightness, no shadows.
- **`water`**: underwater lights in water volumes no light reaches. **`steam`**: heat-wave refract -0.007 (CS:GO `sprites/heatwave.vmt`; 0.25 was far too strong).
- **`ovlquads`**: overlays on one brush entity → parented translucent quads. **`droppedio`**: report of VMF outputs missing from the finished vmap.
- Synthetic tests only; check the first real port's lighting bake, water and entity decals in Hammer/game.

## 2026-10-30: mg_yolo_multigames soccer revert

- Soccer/volleyball balls back to `prop_physics_override` with the script's run-into push; FootPushOn removed; volleyballs wait at the serve spot (start and after each point) until knifed/shot. Other 29 Oct fixes kept.

## 2026-10-30 (night): ttt_minecraft doors reverted

- The `doorsolid` brushes stayed invisible even with SetParent at spawn: ttt_minecraft's 15 doors back to the original; `doorsolid` marked unproven in the tool index and gotchas.

## 2026-10-30 (evening): droppedio knows cs2mapTTT; ttt_minecraft underwater lights

- `droppedio.py`: on TTT maps (a `ttt_script` entity), outputs moved into cs2mapTTT `<owner>__<event>` relays (renamed inputs too), `ttt_*` owners and targets,
  `ttt:duck` crouch commands and logic_auto sandbox texts count as handled; unnamed owners also match cs2mapTTT's `ttt_pt_<k>` names. ttt_minecraft: 0 losses.
- ttt_minecraft: 15 underwater lights (`watervol.underwater_lights`); relight skipped (moved dimensions, lights already right).

## 2026-10-30: probedetail (ttt_minecraft)

- Stage D `probedetail`: finer probe volumes nested over walkable floors (32 outdoors, 24 indoors) above the probefill tiles; priorities -1/0/1/2. ttt_minecraft: 117 outdoor + 72 indoor volumes (~450k probes).

## 2026-10-30: invisible doorsolid doors, play-space probe volumes (ttt_minecraft)

- `doorsolid` brushes are no longer parented in the map (they never rendered); port_logic_auto fires SetParent on spawn and each round. Stage D `doorparent` converts maps already done.
- New stage D `probefill` (`tools/probefill.py`): probe volumes over the whole play space at priority 0, existing probecover volumes kept at Priority High (`indoor_outdoor_level` 1) (ttt_minecraft's hands/weapons were near black: only probecover's small volumes existed).

## 2026-10-30: PC folder layout

- `scripts/reorg_pc.ps1` (+ `.bat`): tidies the PC folders into `C:\source1` (porting: runners, VMFs, input BSPs, tools, archive) and `C:\source2`
  (creation: apps, projects, workshop, notes, archive), emptying `Desktop\CS2`. Runner paths are unchanged. Docs and the weapon builder configs
  now point at `C:\source2\apps\RadGen.exe` and `C:\source2\projects\trenchwarfare`.

## 2026-10-30: point_tesla, opaque overlays (ttt_minecraft)

- New stage D `tesla` (`tools/tesla.py`): point_tesla → info_particle_system crackle particle. Stage C `overlays` (also stage D) converts opaque overlay materials to `<name>_overlay.vmat` csgo_static_overlay (z-fighting coal/iron/gravel/brick/stone on ttt_minecraft).

## 2026-10-30: libsync (shared files across the repos), sky/fx/voxel ports

- `create/libsync.py` + `libsync.json`: shared libs are mastered in cs2mapping and pushed byte-identical into the game repos; forks of game-repo tools are
  flagged when their origin changes. First run: `point_script.d.ts` in cs21.6 and cs2-fighter normalised to the master (CRLF only); `dmx9.py` added to `create/`.
- Ported from the game repos: `skies.py` neon and depth styles (Neon/Depth Racer), `fx_models.py` one-sided shapes (trenchwarfare bomb sight),
  `voxel.py` `edge_trim` (Neon Racer car trim). Vis note: Low hints over non-occluding space made 3.7 million clusters on Neon Racer (guide + gotchas).

## 2026-10-30: ttt_minecraft lighting, water, logic_auto, door hinges

- Stage C `lights` rebuilds light brightness from the VMF (`fix_brightness`) instead of leaving every light at 0 (= 265). ttt_minecraft's 88 lights were all equal.
- `matflags`: CS:GO water → see-through `F_TRANSLUCENT` (0.55, back faces); `$alpha` → opacity; `$selfillum` → `F_SELF_ILLUM`.
- Stage C `io` / stage D `iofix`: logic_auto `is_pc` global state cleared (never fired in CS2), case-only output target mismatches fixed.
- `doorsolid` hinge cube sits 2 u inside the frame; stage D `doorhinge` moves it on maps already done.
- Applied to ttt_minecraft (lightbright, iofix, doorhinge, matflags). Its End room and block holding box moved from above the sky ceiling to below the nether.

## 2026-10-30: non-commercial licence

- All skink52 repos (cs2mapping, hellmatch-cs2, space-racer-cs2, cs2-fighter, trenchwarfare-cs2, cs2mapTTT, cs21.6) moved from MIT / CC BY / none
  to PolyForm Noncommercial 1.0.0 (code) + CC BY-NC 4.0 (assets), with server use (incl. donation/VIP servers) allowed. Standard in
  [docs/creation/workshop.md](docs/creation/workshop.md#licence).

## 2026-10-29: water pass, pirates water material, fix_refs format

- `gibfix.py` writes the refs file as `importfilelist { "file" … }`: modelsfromrefs rejected the bare list ("Expecting importfilelist"), so run_fixrefs imported nothing.

- New stage D `water` (`tools/watervol.py` + `postprocess_filmic_underwater.vpost`): water meshes → func_water, underwater post_processing_volume
  80 u below the surface, master volume if missing. Applied to ttt_minecraft (6 func_water) and mg_pirates (1).
- `vmatc.py` writes textures as `.vtex_c`: `pirates_water.vmat` failed to compile ("An output texture can only point to a .vtex_c file").

## 2026-10-29: ttt_minecraft doors, sky shells, minecarts

- New stage D `doorsolid` (`tools/doorsolid.py`): doors flagged Non-solid to Player stay non-solid in CS2. New `skyshell` pass; stage C rebuilds
  dropped sky brushes as toolsskybox by default (moondome shells baked black). `physpush` covers func_physbox. Applied to ttt_minecraft.

## 2026-10-29: lighting rules, vents, gibs (skyscraper, jahoukarail, pirates, minecraft)

- `lighting.py`: light_environment Static → Stationary; open-to-sky compartments (and outdoor space on maps with no sky shell) get stationary lights
  too (skink52's rule); `lightbright` handles `_fifty_percent_distance` lights (linear falloff). Applied to all four maps of the batch.
- New `ventlight` pass (`tools/ventlight.py`), stage C/D `renderamt`, `tools/gibfix.py` + `scripts/run_fixrefs.bat` (modelsfromrefs.py takes
  `<addon> <refs>` and imports material entries) for gibs and model materials missing after a build.
- ttt_minecraft: `visfit_lean`.

## 2026-10-29: mg_pirates cannons and skybox water

- New `tools/physlaunch.py` (stage C `launch` before `push`, stage D `physlaunch`): physics-only trigger_push cannons → script launch. Stage C's `push`
  no longer turns physics-only pushes into player pushes. mg_pirates: 18 cannons.
- New `tools/vmatc.py` (compiled vmat_c → vmat; KV3 v5 with LZ4/zstd) and `tools/waterblend.py` (main-map water fades into the 3D skybox water, from the
  cs2kz mapping guide). mg_pirates water blended.
- ttt_cg_skyscraper_2017: `visfit_lean` for a slow vis compile (no Low hints; 10 Lower over the walkable band).

## 2026-10-29: mg_pirates, mg_jahoukarail_2015, ttt_cg_skyscraper_2017, ttt_minecraft stage C

- Imported (stage B) and cleaned (stage C + follow-up passes); details and open items in each `ports/<addon>/README.md`. Build queue in `data/build_queue.txt`.
- New `tools/skysplit.py`: an old 3D skybox → its own `<map>_3dskybox.vmap` + `skybox_reference` (mg_pirates, ttt_cg_skyscraper_2017).
- New `tools/gameui.py` / stage D `gameui` pass: game_ui → key poll in the io script firing the original outputs (mg_pirates, 22 cannon/boat controllers).
- Stage C `dead`: func_physbox_multiplayer → func_physbox; env_spritetrail flagged. NEED lists the CS:GO file paths too, so they can be copied from the
  extracted CS:GO content into `<root>/embedded/<addon>/` instead of staging archive chunks.
- disprestore runs on the stage C output (it needs an existing world mesh as its template).
- Moondomes hide a 3D skybox: `skysplit.py` (and `--sky`) switch sky shells to `toolsskybox`; stage C builds the moondome panorama for stock CS2 skies (mg_pirates' moondome was an error material). Applied to the mg_pirates and
  ttt_cg_skyscraper_2017 skybox maps.

## 2026-10-29: mg_yolo_multigames fixes (Ninja-Chris comparison)

- Translucent cut-out materials given `TextureTranslucency` masks (banners, random button, spawn signs), wireframe material moved to `F_BLEND_MODE 1`, wallhack
  Toggle chains → Enable/Disable, env_sprite particles resized (texture width × 0.25, non-square textures padded), scouts drugged effect → HUD overlay,
  secret camera teleport disabled; stage D lightbright/visfit/probecover/lights on the hand-ported vmap; creeper parts carried by script.
  Details in `ports/mg_yolo_multigames/README.md`.
- `tools/assets.py` `alpha`: also fixes vmats that already have `F_TRANSLUCENT` / `F_ALPHA_TEST` but no `TextureTranslucency` (they draw opaque).

## 2026-10-30

- **Verified**: an opaque custom HUD panel hides CS2's kill feed (cs2mapTTT); `hud_check.py` and hud.md updated.
- **cs2mapTTT**: bodies from real agent models (characters/models placeholders showed as boxes), carryable; tap/hold/Shift E on bodies; HUD backgrounds from a banner (`tools/hud_theme.py`).
- **build_maps.ps1**: the asset pass also compiles panorama `*.xml`/`*.css` (custom HUDs, e.g. cs2mapTTT's ttt_hud), so `run_build.bat` picks up HUD changes.
- **cs2mapTTT**: own Tab scoreboard over CS2's (dead listed alive until the body is found), opaque killfeed cover, top-bar cover.
- **cs2mapTTT**: `HIDE_NATIVE_HUD` off by default (CS2 HUD, weapon switching and chat kept; hidden killers via world deaths are enough).

## 2026-10-29

- **cs_script-notes / cs2-gotchas**: SetHUDVisibility blocks weapon switching; SetModel + Teleport on a spawned prop_ragdoll crashes the server (found from a CS2 minidump); how to read CS2 minidumps. cs2mapTTT fixed.
- **tools/restore_ents.py** (new): restores importer-dropped entities from the VMF; ttt_cg_skyscraper_2017 btn1/btn3 put back after a BSP/VMF/vmap comparison. Gotcha row for dropped tiny brush entities.
- **physpush.py**: physics push skips props owned by a player (cs2mapTTT carry sets the owner) and adds the CSPlayerPawn import; ttt_minecraft's io script patched. cs2mapTTT covers ttt_minecraft's MAP_REQUIREMENTS (gold block tester, crouch prompt, sandbox texts); skyscraper's invisibility button is missing from the CS2 vmap.
- **Stage A for mg_jahoukarail_2015, mg_pirates, ttt_cg_skyscraper_2017, ttt_minecraft** (the top level of `mg maps`; no CS2 ports found in existing_ports.txt or on the web). Queued for `run_import.bat`; added to existing_ports.txt `[in progress] [skink]`. The ttt_ maps are plain ports; TTT gameplay comes from github.com/skink52/cs2mapTTT. `prep.py`: pakfile entries with absolute paths (ttt_minecraft's `c:/…/csgo/maps/*.nav`) are cut back to the part after `csgo/` (they made invalid PC paths), nav/graph files are no longer staged anywhere, and the decompiled embedded files travel as `C:\source1\maps\<addon>_embedded.zip` (4 files instead of 841 for this batch). Loading-screen text carries no AI note (conventions.md). Deployed: `tools/prep.py`, `cs2_port_pipeline.md`.
- **mg_n64_goldeneye**: facescale + matflags re-run with the new texfix (775 faces re-scaled, 803 re-mapped, glass04 → unlit additive); see `ports/mg_n64_goldeneye/`. `texfix.facescale` now only rewrites texture coordinates on faces that have a VMF side (it had been rewriting generated geometry such as the laser beams). `bsp2vmf_lite.py` writes a minimal dispinfo for displacement sides. Deployed to the PC (sizes checked): `tools/` texfix, soundscripts, stage_c, bsp2vmf_lite, README; `cs2_port_pipeline.md`.
- **create/lod_decimate.py** (mg_trenchwarfare tw34): shared LOD vertices and `--lightmapped-from` (two LODs for lightmapped props). The tw31 LODs had a lightmap chart per triangle (5.6M charts, vrad3 out of memory). Gotcha row and docs/creation/models.md.
- **`texfix` from Ninja Chris's `vmap_convert_merged.py` 2026-10-28j** (rewritten, not copied): `facescale` now also matches renamed materials (one VMF material with the same file name), moved copies of same-size brushes (texture lock shift correction), rounded corners (2.5 u), faces pushed off their side (6 u), displacement faces (base-face mapping, coordinates from the projected position), slivers by their corners, and for absurd scales another material on the same plane; same-plane matches outside the brush rank below moved copies; texture size from the addon's converted texture first; absurd leftovers reported with the VMF's scales; materials with no known size listed. `matflags`: `$additive` → unlit `F_BLEND_MODE 4` by default (lit additive drew black glass04 opaque black in Hammer; reruns convert earlier lit ones), `F_DONT_FLIP_BACKFACE_NORMALS` with `$nocull` on lit shaders, `$ssbump` → real normal maps. `soundscripts`: CS:GO wave before the stock CS2 file (some are stubs). Their results: unmatched faces jacs 299 → 0, goldeneye 299 → 296, tomgreens 15,630 → 11,734. Tested on synthetic vmaps (each match path, rerun idempotent). **Fixed syntax errors** in `stage_c.py` (line 835) and `soundscripts.py` (line 177) from the earlier 29 Oct commit: an apostrophe inside a single-quoted string stopped stage C from loading.
- **Features from github.com/Ninja-Chris/cs2-slop-porting, rewritten** (that repo has no licence; it had no new commits on 29 Oct): stage C `steam` (env_steam → info_particle_system + generated `particles/port_steam/*.vpcf`, heat wave as a refracting sprite; `tools/steam.py`), `soundscripts` (Source 1 soundscript names used by entities and CS:GO door noises → same-named soundevents; `tools/soundscripts.py`; `doors` now uses them), opt-in `physpush` (players push physics props by CS:GO `.phy` mass from the io script; `tools/physpush.py`, also a stage D pass that patches an existing `_io.js`). Stage B: `vmap_refs.py` finds stock CS2 materials that are error-shader stubs and lists them in `<addon>_stub_materials.txt` (stage C `assets` rebuilds them from CS:GO); `post_import_cleanup.py` runs `cs_mdl_import` under a watchdog (sidecar check, stall kill after 120 s idle / 15 min, 3 retries, `maps\<addon>_mdl_import.log`) and ends the cleanup report with WHY MISSING (where each missing asset is used, same-named files elsewhere). Tested on a synthetic addon and with a fake importer only; the generated io script passes tscheck and the mock engine. `run_c.py` defaults gained `steam,soundscripts`.
- `data/unported_mg.md`: the 18 mg_ maps in Briar's Dropbox `csgo/maps` folder with no CS2 port found (Workshop + gordon rechecked).
- **stage C `sky`**: dropped sky brushes come back as toolsskybox (not moondome) on maps with a 3D skybox; ttt_cg_skyscraper_2017's 6 slabs retextured by hand. Gotcha added.
- **ttt_minecraft, ttt_cg_skyscraper_2017**: cs2mapTTT added (ttt_convert.py; minecraft's 42 ttt_* entities converted to relays driven by ttt.js). ports/ records + cs2-gotchas row for ttt_* entities.
- **CS2's HUD can be hidden from a map**: pawn input `SetHUDVisibility` (found in the Dogfight addon's df_combat.js); cs_script-notes, hud.md, CAPABILITIES updated; cs2mapTTT uses it.
- **cs2mapTTT**: in-round kill credit fully hidden (score deltas held to round end); HUD panel over the killfeed zone as a test (docs/creation/hud.md, cs_script-notes).
- **cs_script-notes**: velocity-spring carrying (from workshop jb_watermelon_v2's medibeam), API seen there but missing from our d.ts (`OnGameEvent`, `AddAttribute`, `SetAmmoAmount`), server-side ragdoll bodies, CSSharp killfeed suppression. cs2mapTTT now carries props/bodies.
- **cs2mapTTT** (new, [skink52/cs2mapTTT](https://github.com/skink52/cs2mapTTT)): drop-in Trouble in Terrorist Town cs_script for any map (point_script + optional custom_hud_layout via `create/patch_vmap.py`). cs_script-notes: hidden-killer world kills, killfeed limits, per-phase respawn, winner fallback without info_map_parameters, silent slot handover.

## 2026-10-28

- **docs/reference/cs_script-notes.md**: vehicle flight feel (slerp mouse aim, turn law, continuous angles, no opposite-vector blends, converging guns, robust think), from Dogfight → mg_trenchwarfare tw33.
- **create/lod_decimate.py**, **create/weld_cracks.py** (from mg_trenchwarfare tw31): faithful decimated LODs with default-scale switch thresholds (FPS fix: ~17M → ~4M prop triangles across no man's land), and seam-crack repair for converted player bodies. Notes in docs/creation/models.md.
- **create/s2/fp_gloves.mjs**: first-person default gloves straight out of an agent's vmdl_c (verified on tm_phoenix against the S2V decompile). mg_trenchwarfare uses it for stock T (tm_phoenix) and CT (ctm_sas) gloves inside its generated sleeves, with the sleeve cuff eased out so nothing clips (docs/creation/models.md).
- **create/glbmesh.py**: GLB loader and dependency-free decimator (Tripo3D models from ~950k to ~9k triangles, keeping UVs) with a textured preview renderer, from space-racer-cs2's Neon Racer (mg_neon_racer, built from the space-racer-cs2 repo with `SPR_THEME=neon`).
- **mg_mario_party**: `lightbright` applied (349 lights rebuilt from the CS:GO `_light` values; 195 had brightness 0). Light entities read from the v3_1 BSP entity lump, as no VMF was available.
- **`texfix.facescale` plane match** (fix shared by another mapper using this repo, reproduced on mg_n64_goldeneye): stack007/wall triangles with a corner ~0.1 u off the plane tilted the normal ~0.001, shifting the one-corner plane distance 1.5-3 u past the 0.5 u limit, so the face kept the importer's reduced shift (e.g. 15x/10y instead of u 389 / -465, v 128). Now: Newell normal snapped to the axis when within 0.999, plane measured at the face centre, and a side matches when every corner is within 0.6 u. Their goldeneye run: 49,539 → 49,866 faces matched, unmatched 2,572 → 2,253. Re-run idempotence only checked without real CS:GO textures (337 coordinate rewrites from guessed sizes); expected clean on the PC.

## 2026-10-27

- **Crash: `item_*` in a game_player_equip weapon slot** crashes CS2 on map load (mg_n64_goldeneye, item_assaultsuit). Stage C `equip_items` (and `stage_d.py equipitems`) takes items out of the slots and gives them from the io script (`Item_<equip>` / `ItemAll_<equip>`). **Light brightness:** the importer writes `brightness = nan` for CS:GO lights dimmer than ~265 (most of them); stage C now sets those to 0 like a Hammer save, and `stage_d.py lightbright` rebuilds them from the VMF (`I = _light 4th value or 255, x (max rgb/255)^2.2, legacy = I/265`). `visfit_lean` (from an earlier session, uncommitted until now) deployed with them.
- mg_n64_goldeneye: 9 opaque-imported translucent/alpha-test materials fixed. `assets.fix_alpha` / `fix_materials` take the alpha from the CS:GO VTF when the addon png has none (fix_materials used to drop it when the png already existed). `build_maps.ps1` scans only the built vmap + prefabs it references.
- mg_n64_goldeneye build fix: `+` in a material file name never compiles ("fused delimiter"), so `+0sign_compmon4_hr` was renamed in the map; stage C now flags such names. `build_maps.ps1` only fails a map for uncompiled materials that a vmap (or model) uses; unused leftovers are listed as a note.
- **mg_n64_goldeneye**: new passes run on the cleaned map (facescale 6,352 faces, glass04 additive, 19 probe volumes for 24 static breakables/brushes); see `ports/mg_n64_goldeneye/`. New `tools/bsp2vmf_lite.py` (VMF for texfix straight from the BSP). Fix in `texfix.material_flags`: $additive is judged by the CS:GO shader (LightMappedGeneric stays lit with F_TRANSLUCENT + F_ADDITIVE_BLEND; VertexLit/Unlit go to csgo_unlitgeneric), not by the imported vmat's shader (every imported vmat is csgo_complex, so lightmapped glass had been sent to unlit).
- **Deployed to the PC** (sizes and bytes checked): `tools/` README (index), beams, hammer_resave, prep, probecover, run_c, stage_c, stage_d, texfix, vmap_preview, vmf; `run_import_then_build.bat` (the `< nul` fix had never reached the PC); `cs2_port_pipeline.md`; live `existing_ports.txt` updated from skink52's status list. Not deployed: the docstring-only changes to `vmap_refs.py` / `modelsfromrefs.py` (their folder, `game\csgo\import_scripts`, isn't linked).
- **Port status from skink52's list**: published mg_draw_course, mg_fred_all, mg_egypt_course, mg_galaxy_course, mg_faohu_course, mg_minecraft_adventure, mg_metal_course_level_2, mg_crash_bandicoot_course, mg_insomnia_course, mg_simpsons_course and de_nuketown (Workshop links in `ports/`); mg_super_tower, mg_swag_multigames and mg_bob2 built, mg_kohztec_course and mg_antique_course in progress. `data/existing_ports.txt` snapshot merged (duplicates such as the old `trains_detach [in progress]` removed; originals, briar's and ninja chris's maps added).
- **Probe coverage rule** (skink52): static func_breakable / func_brush meshes must sit entirely inside an env_combined_light_probe_volume or their lighting is wrong. New `tools/probecover.py`: stage C step `probes` reports uncovered ones, stage D pass `probecover` adds volumes.
- **Review of every skink52 repo** (hellmatch-cs2, space-racer-cs2, trenchwarfare-cs2, cs2-fighter anim-v3) against this one, plus a structure audit. New in `create/`: `vmapgen.py` (sky shells, hints, probe/lightmap volumes, nav seed, model cache, terrain, `finish()` + `EditKeeper`), `patch_vmap.py`, `make_skybox.py`, `placer.py`, `build_all_props.py`, `clean_stale.py`, `split_parts.py`, `fx_models.py`, `hud_check.py` (Panorama stand-in + CS2 HUD zones; flags Space Racer's bottom line/logo under chat at 4:3), `panorama.py`, `loading.py`, `pixfont.py`, `retro.py`, `skies.py`, `chiptune.py`, `synth.py`, `music_analysis.py`, `sndevents.py` (+ `merge_snd.py --tag`, now project-neutral and re-runnable), `build/` script assembler, `voxel.py`, `smd_view.py`, `anim/` (mocap retarget, hinge IK, joint validator, rig vmdl writer; IK now lands within 0.002 u) and `s2/` (compiled-resource readers). Mock engine: traces, call counts, timing, churn/slot-reuse/warmup/HUD checks, round flow; all 38 port scripts pass; flagged Teleport-every-tick in mg_mario_party's bullet bills. Docs: tool index in `tools/README.md` (pipeline.md now deploys as `cs2_port_pipeline.md` only), contradictions resolved, gotchas deduplicated, creation guide rewritten (regeneration warning, entity keyvalues, testing), animation input names corrected (`SetAnimationLooping/NotLooping`), project-doc templates in `docs/creation/templates/`.
- Stage C `sounds`: WAVs that aren't 16-bit PCM (8/24/32-bit, float) are re-encoded to 16-bit PCM; ADPCM is flagged. New `docs/reference/external-tools.md` (Valve, community tools, assets and their traps). Gotchas for the cs2-slop-porting features we lack (stub stock materials, soundscript names, env_steam) and the bomb-arena DMX/entity-cloning and flat-sprite model notes (commit 8446fd4).
- Docs restructure from the self-audit: `tools/README.md` is now the tool index (every file in `tools/` and `tools/weapons/` with its usage line) instead of a second copy of pipeline.md, and deploys as `C:\source1\cs2port\tools\README.md`; pipeline.md deploys only as `cs2_port_pipeline.md`. pipeline.md gained a quick start for agents, stage C step keys in run order, prep.py usage and the `addon_template` requirement. Contradictions resolved (laser damage rule, Medium hints, player_speedmod, daylight as a stage D pass, `OnModifyPlayerDamage`, embedded files, generated script inputs, pawn hiding methods, Hellmatch label truncation). cs2-gotchas deduplicated into topical sections; cs_script notes, AI workflow and external tools extended from the Hellmatch, Space Racer, mg_trenchwarfare and Puppet Brawl repos. `tools/weapons/preview.py` paths now come from arguments/env vars.

## 2026-10-26

- Noted the new `toolsskyboxocclude` tool material (CS2 update, late Oct 2026), which does what our moondome shells do. Untested; the pipeline still writes moondomes.
- **Repo becomes `cs2mapping`: porting + creation.** Docs split into `docs/porting/`, `docs/creation/`, `docs/reference/`; new `CAPABILITIES.md` (plain-language list for non-coders), creation guide, models, HUD, sound, Workshop and AI-workflow docs. New `create/` toolkit gathered from hellmatch-cs2, space-racer-cs2, trenchwarfare-cs2 and cs2-fighter (lossless DMX, vmaplib/vmesh, mesh checker, GLB→prop, procedural prop baker, stock materials, VPK/vtex reader, sound-event merge) made project-neutral, plus a generic cs_script mock engine and tsc wrapper (all port scripts pass). `tools/vmap_preview.py` renders any vmap. Gotchas and cs_script notes extended with the original addons' findings; `OnBeforePlayerDamage` noted as deprecated (use `OnModifyPlayerDamage`).
- Repo licensed MIT (`LICENSE`, README section): anyone may copy and reuse it.
- **Texture porting from github.com/Ninja-Chris/cs2-slop-porting**, reimplemented as `tools/texfix.py` and three new stage C steps (also `stage_d.py` / `run_pass.py` passes): `overlayfix` rebuilds the importer's 2x2 placeholder static overlays from the VMF (size, surface, orientation, UVs; `overlaydepth` also sets projection depth 8), `facescale` restores broken brush-face texture scale/shift and rewrites texture coordinates from the CS:GO texture size, `matflags` carries over `$additive` / `$nocull`. Tested on synthetic vmaps only; check the first real port's overlays and textures in Hammer. Gotchas recorded.
- **mg_n64_goldeneye** re-ported with the pipeline (overwrote the published manual vmap, backups in `prefabs+backups`). New generic stage C behaviour from it: equip `Use` → `TriggerForActivatedPlayer`; non-"Use Only" equips run from the io script on every spawn; `doors` pass (func_door noise1/noise2 → point_soundevents); env_beam `StrikeOnce` → Enable + Disable after the beam life; looping wavs without markers get a cue point; point_viewcontrols nothing targets are removed. Ragdoll player model → stock tm_jumpsuit.
- `post_import_cleanup.py` skips `models/player/` (player models pull in the whole t/ct_animations set: cs_mdl_import ran 20+ min on mg_n64_goldeneye's ragdoll and the result is unusable) plus anything listed in `maps/<addon>_skip_models.txt`. `vmap_refs.py` now reads keyvalues2 vmaps (a fresh import is text, so it had been falling back to the importer's refs.txt). The PC copy of post_import_cleanup.py was the August version without vmap_refs; both are now deployed.
- `run_import.bat`: a map now counts as FAILED in `stage_b_done.txt` when the import log says "Aborting" (the importer always exits 1 at its prefab_refs step, so the exit code is no use). Before, an older vmap left in the addon made a failed import look OK (mg_n64_goldeneye re-port, vpk.signatures was back).

## 2026-10-25

- Custom WW1 weapons pipeline (vdata override + cs_script loadout + FBX/GLB→DMX weapon rigging builder): `docs/creation/custom-weapons.md`, `tools/weapons/`.
- **Textured radars.** `radar.py` now paints each floor with its material instead of grey: the addon's own source textures tiled world-aligned (`tools/radartex.py`), a name-guessed colour for stock CS2 materials, glass translucent, height as brightness. Wired into stage C and `stage_d.py radar` (`radar.textures_for(c)`). Two bugs fixed on the way: the standable-floor test used only the face centroid, so a face with a prop on that spot was dropped and left a wedge-shaped hole (jb_mangaroons); `lighting.mesh_polys` stopped at 64 vertices per face. Water planes no longer set the radar extent (ba_jail_seaside's sea). Re-rendered the six jail radars (seaside first for a Workshop update).
- Loading screens added for mg_crash_bandicoot_course (2) and mg_insomnia_course (3) from skink52's screenshots.

## 2026-10-24 (evening)

- **Jailbreak maps: radars, loading screens, credits** (ba_jail_lightsout, ba_jail_seaside, ba_jail_skylight, jb_mangaroons, jb_sides_cs2, jb_water_prison_cs2). Radar rendered with `radar.py` for all six (jb_sides_cs2's RadGen radar was broken and is replaced; its old `_radar.tga/_radar_tga.vtex` files are still in the content folder). Loading-screen backgrounds from the Workshop preview images (Hammer5Tools layout, documented in pipeline.md); jb_mangaroons uses the full 1920x1080 `Mangaroons.png`, the rest are 637x358 Steam thumbnails upscaled. `COMMUNITYMAPCREDITS:` credits written for skylight (JJJohan, models IVORK), mangaroons (gReeN), sides (JJ and ab), water_prison (TomGreen, CS:GO port JJ); seaside's existing file was missing the header line and was rewritten. jb_renegade skipped (compiled for someone else). `radar.py` gained a `pct` argument (percentile trimmed off the floor extent; 0 keeps every floor - jb_sides_cs2's long west corridor was clipped at the default 0.5).

## 2026-10-24

- `prep.py` no longer copies `addoninfo.txt` / `readonly_tools_asset_info.bin` from addon_template into the game addon: they made the launcher list the three new addons as read-only example maps (delete them by hand on existing addons).
- **Three new ports from Briar's CS:GO minigames folder**: mg_insomnia_course (Charon), mg_crash_bandicoot_course, mg_antique_course (ScHoOuFi), stages A–C done the same day, builds queued. Per-map notes in `ports/`.
- **Unattended runs**: `scripts/run_import_then_build.bat` runs stage B, then polls for `C:\source1\cs2port\build_go.txt` (Claude writes it after stage C) and runs stage D. Nested batch files are called with `< nul` so their `pause` doesn't block. Claude follows up with scheduled checks.
- **Pipeline rule change (skink52, 24 Oct)**: lasers that did damage in CS:GO get a `trigger_hurt` even where the original had none. New `tools/laserhurt.py` (run after stage C; reads the CS:GO VMF for damage/targets, adds an 8-unit trigger_hurt box per laser, same start state, Enable/Disable/Toggle I/O copied).
- **Importer-sanitised material names**: the importer rewrites `materials/schooufi texture/x.vmat` to `schooufi_texture/x.vmat` (spaces → underscores) while post_import_cleanup writes the real names, so the assets pass thought 25 materials were missing and swapped them for random stock ones. New `tools/matnames.py <addon> <root>` points the vmap back at the real files; run it before the assets pass. Gotcha recorded.
- `tools/run_pass.py <addon> <root> passes` runs stage C passes (e.g. `alpha,assets`, `sky`) on an already-cleaned map and appends to the cleanup log; `tools/run_c.py` runs stage C with a stubbed CS2 VPK when `game\csgo\pak01_dir.vpk` isn't reachable (sky/sounds still work, assets/alpha skipped).
- Stock CS:GO textures for the assets pass can come from the extracted CS:GO content in `<CS2>\csgo\materials` (copy them into `<root>/embedded/<addon>/materials`) when the CS:GO VPK chunks aren't on the PC.
- Workshop sweep for the remaining Briar minigames (83 maps): 22 with no CS2 port, 30 with an existing one, all recorded as `[ext. port]` lines in existing_ports.txt. A Steam account ("gordon") is bulk-porting the same folder (24 mg ports, 19–21 Oct 2026).

### earlier the same day

- mg_metal_course_level_2: HE grenade glows (env_particle_glow, parented to he2–he13) now follow the carrier and the thrown grenade: per-colour following glow particles + script follow. New `tools/glowfix.py` for parented env_particle_glows on future ports; gotcha recorded.
- de_nuketown: 122 dropped displacements rebuilt (30 more in the old 3D skybox skipped); 8 custom materials built from the BSP pakfile. `disprestore.py`: flat fan-triangulated back (smaller vmaps, needed to stay under the 30 MB transfer limit) and skip boxes.
- mg_kohztec_course: all 61 displacements were missing after import; rebuilt from the BSP with new `tools/disprestore.py` (closed meshes, CS:GO texture projection; blendgrassgravel001a/road01_cheap get stand-ins). Import logs show the same drop ("Found a displacement missing a needed subkey.") on de_nuketown (152, restored) and mg_faohu_course (2, not yet restored).

## 2026-10-20

- `scripts/vmap_refs.py` scans the .vmap + prefabs for used materials/models (stock CS2 filtered); `post_import_cleanup.py` now runs off that list by default (`--refs` for the old importer refs.txt behaviour).

## 2026-10-19

- **Pipeline: `gravity` pass** (`tools/gravity.py`, in stage C by default and `stage_d.py ... gravity` for ports already cleaned). trigger_gravity → trigger_multiple
  firing script `Gravity_<scale>` on touch; the script adds back `(1 - scale) * 800 * dt` of vertical velocity while airborne (the Mario Party / yolo method); OnEndTouch fires `Gravity_1` so leaving the zone restores normal gravity.
  Stage D patches the section into the map's existing `<addon>_io.js`. trigger_gravity is no longer a TO CHECK line.
- **mg_galaxy_course**: its 6 trigger_gravity (0.2, 0.3, 0.5, 1) scripted with the new pass. Untested in game.
- **mg_simpsons_course**: its 2 trigger_gravity (0.5, 1) scripted with the same pass. Untested in game.

## 2026-10-18

- **Pipeline: `visfit` pass** (`tools/visfit.py`; it is now the stage C `vis` step, and stage D runs it as `visfit` or `visfit_lower`). Hints are fitted to the play
  space: Low over the walkable band (playable air up to 160 units above a floor), Lower over the rest of the playable air near geometry,
  one Lowest over everything. They sit on a 256-unit grid with no Low/Lower overlap and no Medium. Sky shells are excluded from vis unless they close playable air. The sealing test
  ignores toolsnodraw, clips, triggers and meshes already excluded from vis, which Valve's docs say vis doesn't use.
- **Vis pass on the 8 queued maps** (mg_egypt_course, mg_faohu_course, mg_galaxy_course, mg_kohztec_course, mg_minecraft_adventure, de_nuketown,
  mg_metal_course_level_2, mg_simpsons_course). Low hint volume went down by 50-70% on the courses: e.g. metal 19.4 → 5.8, faohu 20.3 → 7.8 and
  kohztec 71.8 → 39.1 billion cubic units. Nuketown stays about the same (21 → 25; its whole outdoor ground is walkable). 21 of the 174 sky shells
  are out of vis, including the 5 around nuketown's old 3D skybox. All Medium hints are gone. Backups are in `csgo_addons\prefabs+backups\pre_vis_2026-10-18`.
  Build queue reordered with mg_egypt_course last.
- **mg_egypt_course: vis stall.** The first build stalled in the final vis cluster merge: 35,254 clusters, then 2,308 s to reach 32,768, and it was
  stopped after 51 min. Its play-space hints are all Lower now.
- **mg_bob2 built** (08:14, 30.2 min, OK). Not in `stage_d_done.txt` because the run was stopped during egypt, before the summary is written;
  existing_ports.txt was already marked built.

## 2026-10-17

- **mg_mario_party rebuilt** with the vis changes below (command-line build, 29.3 min, OK). Voxelize went from 103 s / 19,173,961 nodes
  to 23 s / 3,641,409 nodes, and outside detection from 62 s to 27 s. The whole visibility stage still took 1,631 s (27 min). Most of
  that is now clustering (1,282,040 initial clusters from 291,915 regions, 117 s, then 416 s merging the cluster lists), line-of-sight
  sampling (444 s) and merging 12,963 clusters down to the 4,096 cap (560 s).
- **Repo created** (this repo): pipeline tools, PC runners, a per-map record of every port, the CS2 gotchas list, cs_script notes, and this changelog.
  The pipeline's references to a real name became the handle. `scripts/make_import_map_auto.py` replaces shipping a copy of Valve's importer.
  The history of the earlier sessions was then merged in: this changelog, the gotchas, the house rules and the port records.
- **Pipeline: `skyvis` pass** (`tools/skyvis.py`, stage C and `stage_d.py ... skyvis`). Moondome and tools/skybox shells around rooms that
  are already sealed by their own walls get "Exclude from Vis". Each shell is checked with a 16-unit voxel flood fill from outside the
  room, and shells a room needs to stay sealed are left alone. Tested on Mario Party (all 64 shells excluded) and on a copy with Platform
  Peril's hull removed (its 2 shells correctly kept).
- **mg_mario_party: vis.** The first rebuild took 103 s to voxelise (19,173,961 nodes) plus 62 s of outside detection. The 64 sky shells
  were about half of all vis surface, so they're now excluded from vis. The 32 Low vis hints were all copies of the whole-map box, and each
  now covers one room. (A first copy of this change didn't reach the PC: the rebuild after it showed the identical node count, and the file was re-sent and verified.)
- **mg_mario_party: gameplay and visual fixes** reported from in-game testing against the CS:GO v3_5 version. See
  [ports/mg_mario_party](ports/mg_mario_party/README.md): flags, A/B buttons, light probe volumes, torch fire, lava and water floors, the Platform
  Peril laser, the arrow decal, Speed SMGs speed, weapon-trigger duplicates, thwomp sounds and bullet bill cannons.
- **mg_smee_tower_cs2: two-level radar and loading text** (10:11). The radar is split at z 2560 into vertical sections: `"default"` for the
  top of the tower (T spawn, image `mg_smee_tower_cs2_radar_psd`) and `"lower"` for the ground, yard and tower stairs
  (`mg_smee_tower_cs2_lower_radar_psd`). Loading text: "Original map by Mathijs / CS:GO port by WriteX / Ported to CS2 by skink52".
  The two radar images need an assets compile: `run_build.bat "assets mg_smee_tower_cs2"`.
- **Workshop false alarm** (10:43). A session reported the mg_smee_tower_cs2 Workshop item as removed for breaking the content guidelines.
  It wasn't: every Workshop page's HTML carries hidden "removed" and "incompatible with Counter-Strike 2" template text, and the page reader
  picks it up. It was the second time this happened. The pipeline doc now says never to report that text. The same session added the
  loading-screen credit section and the stacked-map radar note to the doc. Those three additions were missing from the first import
  of `docs/pipeline.md` (now `docs/porting/pipeline.md`) and were restored later the same day.
- mg_bombardment's `.vmap` also changed this morning (file date). What changed isn't recorded.

## 2026-10-16: the cs2port pipeline

- **Pipeline built** in one session (about 10:40 to 16:47; tool file dates 10:53–18:34), starting from the manual flow in
  [docs/porting/manual-workflow.md](docs/porting/manual-workflow.md).
  - Stage A: BSPSource extracted from its jlink image, with class files patched to run on Java 21 (`setup_bspsrc.sh`). `hammer_resave.py`
    was built by diffing a BSPSource `.vmx` against a Hammer save. `prep.py` creates the addon from `addon_template`.
  - Stage B: `run_import.bat`, running `import_map_auto.py` (Valve's importer without its Enter prompt), then `post_import_cleanup.py`.
  - Stage C: `stage_c.py` on the vmap library (`dmx.py` for binary DMX encoding 9, `kv2.py`, `vmapedit.py`), with `gen_script.py`, `vpk.py`, `vtf.py` and `assets.py`.
  - 12:15, the first stage C runs (mg_color_dev and mg_ski_mountain). **Valve's importer throws away every func_illusionary** (94 on
    mg_fred_all, 2 on mg_draw_course), so stage A now turns them into never-solid func_brush, and both maps were re-imported.
  - 12:34, stage C on mg_fred_all and mg_draw_course.
  - 13:07–13:42, after the first look in game: stationary lights (weapons were black), env_laser/env_beam replacements, alpha flags and a
    radar for every map (`lighting.py`, `beams.py`, `radar.py`, `stage_d.py`). mg_ski_mountain was deleted because a CS2 port already
    existed, and the duplicate check moved to the front of the pipeline.
  - 13:42, stage D: `build_maps.ps1`, `run_build.bat`, `build_queue.txt`, and `ports.py` for `existing_ports.txt`.
  - 14:34, the first command-line builds failed on `materials/lasers/laser_*.vmat_c`, because a command-line map build doesn't compile
    materials (Hammer does that when it loads a map). `build_maps.ps1` got the assets-first step and `assets <addon>` queue lines.
    mg_color_dev then built, and was published as 3820639006.
  - 16:35, the `daylight` pass for mg_draw_course ("really dark"), and mg_fred_all's enemy-damage gate (`EnableDamage` when the Fin room's trigger fires).
- **Batch 2** (a parallel session, 14:17–18:35): stages A–C for mg_bob2, mg_egypt_course, mg_faohu_course, mg_galaxy_course,
  mg_kohztec_course and mg_minecraft_adventure.
  - The duplicate check held back three maps: kolkazadrot's CS2 ports of mg_simpsons_course (mg_simpsons_course_v2, Workshop
    3070447697) and mg_metal_course_level_2 (mg_metal_course_2_v2, 3070464801), and the CS2 Nuketown maps, which turned out to be remakes of
    the Call of Duty map rather than ports. All three went ahead on request (15:55). Kolkazadrot also ported mg_draw_course.
  - Assets now travel as `assets\<addon>.zip` (+ `.2`/`.3`/`.4.zip`, each under about 14 MB), unpacked by `run_import.bat` with `tar -k`.
  - Stage C gained the round setup (`mp_freezetime 0`, `mp_roundtime 600`, and a knife on one-team maps unless the map already gives one).
  - Custom decals with no CS:GO source are now left alone and flagged (mg_bob2's had been swapped for a sticker). Overlays rebuilt later in
    the same run now convert too (mg_metal_course_level_2's panda spray).
  - mg_simpsons_course's import was slow because a tm_balkan prop made the importer convert the whole T animation set (2,654 animations).
  - All nine were queued in `build_queue.txt`. Their build results aren't recorded yet.
- Builds (`logs/stage_d_done.txt`): mg_color_dev assets, mg_draw_course (49 min) and mg_fred_all (24.7 min) at 15:52. Both maps were
  rebuilt after the daylight and damage-gate changes, finishing at 18:13 (56.6 and 26.9 min).

## 2026-10-15

- **de_rats_1337 / mg_lego_course / mg_super_tower follow-ups** (feedback at 09:10): a rats lighter model referenced `no_material.vmat` and
  was repointed at its black material. lego's interior lighting is weak (left for a manual pass). super_tower's sky lacks detail (a 3D skybox later).
- Radar `.vtex` files added next to the PNGs, so a command-line compile picks up the radars. `compile_ports_oct15.ps1` did a forced asset
  compile, the builds, then a copy to `game\` with a size check. mg_freedm and mg_bomb_arena went to the front of its build order.
- 15:51, mg_lego_course's script explained: `Cmd_0..Cmd_14` (15 chat lines plus `sv_airaccelerate 150`) replace two point_servercommands, and
  `Score_500` replaces game_score on the five finish lasers (21 outputs). The chat lines show as "Console: …". CS2's `AddScore` adds to the
  scoreboard's score column, where CS:GO's game_score added frags.

## 2026-10-14

- **de_rats_1337, mg_lego_course, mg_super_tower** cleaned as one batch (19:14 to 23:22). These scripted fixes became stage C. Backups are in
  `csgo_addons\prefabs+backups\preclean_2026-10-14`.
  - trigger_push → trigger_multiple + `<map>_io.js` push zones that hold the push speed (capped at 3500): super_tower's 16 corridors at 3650,
    rats' fan vortex (9 pushes at 300) and a 16000 vent launcher.
  - Static overlays → `csgo_static_overlay` with masks. Eight rats decals had grey backgrounds, which were keyed out.
  - Vis hints: one Lowest over the map, Low over the play areas, one Medium in the densest spot.
  - Radars: rats from its original CS:GO radar image, lego and tower rendered from the geometry.
  - Loading-screen text in `maps\<map>.txt` (`COMMUNITYMAPCREDITS:`), crediting SkyDusH (whose credits also name Deamon), The_Prodigy and
    iSuperleggera. The credit rule "original map by &lt;author&gt; cs2 port by skink52" starts here.
  - rats: 94 prop_hallucination lamps and ladders were invisible (the entity doesn't spawn in CS2), so the 32 named ones became
    prop_dynamic and the other 62 prop_static. Its 32 switchable lights became Dynamic, since Static lights can't switch off. Sky and 5
    materials rebuilt, boathouse water → stock CS2 water. At 23:22 three sounds were pulled from CS:GO's VPK (`rats.boulder_scrape_rough`,
    `rats.inferno_loop`, `rats.steam01`).
  - lego: 21 dropped sky ceilings → moondomes, equips → `weapon0` slots, game_score / env_sun / point_viewcontrol removed, and a "Ported to CS2
    by skink52" chat line. At 22:19 its 11 env_lasers became func_brush beams `laser_beam_1..11` (laser_red, copied from mg_circle_course's
    lasers). The existing 700-damage trigger_hurts still do the killing.
  - super_tower: sky shell → moondome, 8 func_breakable_surf windows → func_breakable glass, the dropped no-fall-damage output restored, 6
    materials swapped for stock ones.
- Published soon after: de_rats_1337 (3820105155) and mg_lego_course (3820524232).

## 2026-10-09 – 13: the first mg ports (manual flow)

- **mg_smee_tower_cs2** (imported 10-09, published 3816892618), **mg_bombardment** (10-10, 3816918916), **mg_balistic_course** (10-10, 3816960127),
  **mg_enjoy_multigames** (10-10, 3817075436), **mg_awp_submarine** (10-11, 3817816213), **mg_circle_course** (10-11, 3817732135).
  3D skyboxes moved to separate skybox maps for awp_submarine, bombardment and enjoy_multigames.
- **mg_mario_party** (10-11, 3818267169): `mario_io.js` plus overlay, teleport, model and health scripts.
- **mg_n64_goldeneye** (10-12, 3818260481): kept as a reference port.
- **mg_yolo_multigames** (10-12, 3819030057) and **mg_swag_multigames** (10-13): big generated scripts (`yolo_io.js`, `swag_io.js`) replacing about 20 dead mechanisms each.
- **mg_50arenas** (10-13): ported, then not published, because a CS2 port by someone else exists (`[ext. port]` in existing_ports.txt).
- Also published in this period: **mg_kirbys_brawl** (3819068027) and **awp_multigames** (3819078634).

### 2026-10-13

- **mg_yolo_multigames** (`convert_yolo.py`, from 00:12, with "make sure lasers, sprites and beams are reformatted"):
  - Restored the dropped `!activator` outputs.
  - game_player_equip → `weapon0..N` slots, and "use" → `TriggerForActivatedPlayer`.
  - Spawn teleporters' `AddOutput "target X"` → script `SetDest_` / `Teleport_`, and `AddOutput "origin x y z"` → `MakerOrigin_`.
  - env_sprite → one particle per texture; ambient_generic → point_soundevent.
  - The two game_ui (a remote-control cube and a secret) → script.
  - player_speedmod → `Speed_<x>`, trigger_gravity → `Gravity_<x>`, player_weaponstrip → `Strip`, `sm_slay @all` → `SlayAll`, and
    `head_ammo` (ammo_50ae; CS2 has no ammo items) → `RefillPistolAmmo`.
  - env_screenoverlay → custom_hud_layout.
  - Class swaps: func_monitor → func_brush, func_physbox_multiplayer → func_physbox, light_dynamic → light_barn, color_correction → post_processing_volume.
  - Dropped toolsskybox faces → moondome + toolsskybox meshes, and militiawater → dev_water2.
- **mg_swag_multigames** (`convert_swag.py`, from about 01:00):
  - The same treatment as yolo, plus 17 env_screenoverlays and 5 env_spritetrail → info_particle_system.
  - 9 func_illusionary → non-solid func_brush, and water → dev_water2 inside a func_water.
  - The star models rebuilt from the pakfile.
  - At 01:18, func_wall_toggle → func_brush (toggled solidity, start state from "starts invisible") in both swag and yolo.
- **mg_mario_party** (`fix_games.py`, before 06:35):
  - The chain chomp's 16 phys_thrusters didn't move `Dog_box`. The script steered it at first; in the end its physics is frozen and the
    script glides the box (chase 280, wander 220).
  - Pirate climb `bolder_timer` refire 0.5 → 1.0 s.
  - Block Fort: the teleporter only checks players as they enter, and the rename landed after they were already inside, so the script
    now hands out one of 16 random spawns per team.
  - The Octodad model got tm_phoenix's 14 ragdoll joints.
- **mg_50arenas** (`convert_a50.py`, 05:51 to the evening). See [ports/mg_50arenas](ports/mg_50arenas/README.md):
  - Sky `sky56` + moondome; 13 music soundevents.
  - 33 SetModel VScripts → `Model_<name>` using CS2 agents, and the Green Power Ranger rebuilt on the CS2 skeleton.
  - 55 "EFFECT" screen overlays → colour-tint post-processing; 100 func_wall_toggle → func_brush.
  - The moondome rebuilt as 53 boxes, one per arena bubble.
  - A stale asset reference list inside the vmap was found and rebuilt.
- **Vis hint tuning** (mario, yolo, swag, 50arenas):
  - Medium arena hints on mario still gave 1,451,170 regions (662.85 s, 7,124,693 clusters).
  - Lowest-only hints (256-unit regions) made walls vanish a few steps back (50arenas, 16:28).
  - Settled on Low per arena and one Lowest over the void.
  - 50arenas (53 boxes, about 60 times a normal map's volume) went to Lower (`hintType` 8), but VIS3 still ran 30+ min there.
  - Mario's moondome also showed bits of other arenas from odd positions.
- **yolo / swag gameplay fixes** (afternoon to 20:26):
  - Removed the map check (a physics barrel that can't arrive in CS2 was deleting four game buttons), and the `phys_pushscale` /
    `cs_enable_player_physics_box` commands. The script now pushes props for knife hits, shots and players running into them.
  - Football goal triggers set to Physics Objects.
  - Grenade holes are tracked by script, since CS2 triggers don't detect grenades.
  - Shot blocks fly toward the shooter.
  - Volleyball: frozen balls get a nudge, the ball passes `fb_playerclip`, and low gravity cancels 3/4 of the measured gravity.
  - 20:26 "score doesn't work": the outputs moved onto 24 logic_relays still said `OnStartTouch`, and were renamed to `OnTrigger`.
  - swag: the intro overlay is limited to two rounds.
- **Build scripts:** `compile_maps.ps1` builds mario, yolo, swag and 50arenas one after another (lightmap 1024, phys/vis/nav, Steam Audio
  bakes) and copies each map's outroot back into `game\csgo_addons\<addon>` with a vpk size check. The copy exists because an `-outroot`
  build only writes to the outroot; Hammer copies the vpk into the game addon itself.

### 2026-10-12

- **mg_mario_party** (00:32 to 23:43):
  - Filter audit (the "missing filter target" warnings are names the script gives players, such as `predator` and `marine`).
  - A new `part1_spawn` (the five part1 teleports pointed at a destination that never existed), and the dead Mario Kart teleports removed.
  - At 11:27, a moondome using `sky_pipeplaza`.
  - **math_counter → logic_case passes a float** ("5.000000"), so whole-number cases never fired. The script now forwards the rounded value
    (`COUNTER_TO_CASE`) and re-hooks the counters every round.
  - 22:13: the motes game prints "t's win" but doesn't end the round (still open).
  - 22:52–23:31: the mushroom grab. CS2 stops players at the physbox surface, so the thin grab trigger couldn't be reached; the script grabs within 36 units.
  - The Octodad player model was rebuilt on the Phoenix agent (73 bones). The old model had no CS2 skeleton or animgraph, so held weapons were huge.
  - The between-rounds strip moved into the script (CS2 doesn't apply non-"Use Only" equips on spawn).
  - An Aztec grass/rock blend material.
  - 23:43: the first visibility hints (High around the moondome areas).
- **mg_n64_goldeneye**, round 1:
  - Soundevents, and all 41 `Use` → `TriggerForActivatedPlayer` conversions checked.
  - The `elite` equip fixed (it gave an SSG 08), `item_assaultsuit` restored, leftover `weapon_x 1` keys removed.
  - The 14 dropped env_beams restored, 20 medals restored, and overlays → `csgo_static_overlay`.
- **mg_n64_goldeneye**, round 2 (from 03:35):
  - All env_beams removed on request ("they can cause crashes").
  - 24 signs rebuilt as properly sized quads.
  - 16 func_breakable_surf windows → func_shatterglass (`glass_plate_shatter`).
- `cs2_build_goldeneye_mario.ps1`: the first command-line build script. It compiles out-of-date assets first, checks the vpk contents and copies it with a hash check.

### 2026-10-11

- **mg_circle_course:** VIS ran 18+ min (307,557 regions, 2,453,840 clusters). The big open centre gives vis little to cull. Iterate without full vis and keep the sealed volume small.
- **mg_awp_submarine** (21:28): the `launch` soundevent was silent.
  - Most of the wavs had never compiled to `.vsnd_c`.
  - Two point_soundevents had a file path (`sounds/launch.vsnd`) where the event name (`launch`) belongs.
  - The `disco1` / `disco2` wavs were missing.
- **mg_mario_party** (late): soundevents built from the map's 46 sounds. Every ambient_generic → point_soundevent, with `PlaySound` → `StartSound` (`StopSound` stays).

### 2026-10-10

- mg_smee_tower_cs2 / mg_balistic_course: `vmat_to_overlay.py` converts decal materials from `csgo_complex` to `csgo_static_overlay` in place,
  with a mask keyed from the most common border colour.
- Neon laser textures (red, green, cyan, magenta: colour, translucency and self-illum PNGs + vmats) made in mg_balistic_course's
  `materials\lasers`, and reused by later ports.

### 2026-10-09

- mg_ka_trains_detach (briar's port): a trigger_gravity replacement script (`gravity_minigames.js`: low 0.4 and high 1.4 by logic_case),
  still being debugged with `[gravity]` logging and chat test commands.

## 2026-10-01 – 07

- **ba_jail_lightsout** imported 10-01.
  - The environment prefab (about 15 MB, 1,457 entities) was too heavy to collapse in Hammer, so its contents were pasted in with Paste Special.
  - The 3D skybox didn't render until "Editor only" was unticked on its `sky_camera`.
  - The importer needed the content root to be `C:\source1`, where the VMF is, not the CS:GO content folder ("Found no files matching
    specification"). `-usebsp` needs the BSP in the legacy `csgo\maps`.
  - Glow and blood decals got alpha masks, and its static overlays were toned down with `g_fTextureColorBrightness` 0.3.
  - Its compile log: 123 light_omni2 asked for shadow slots and 102 failed; the vis boundary pass took about 1,018 s.
- **ba_jail_keimusho** import started 10-07.

## 2026-09 (jailbreak features)

- **jb_water_prison_cs2** imported 09-20: `vehicles.js` (drivable car replacing game_ui; file date 09-20) and `water_immunity.js` (09-29).
  CS2's AddOutput can't rename entities ("AddOutput fired with bad string"), so the immunity script calls `SetEntityName`. `waterfilter` needed
  `negated 1`, added as a raw keyvalue with Smart Edit off.
- **ba_jail_seaside**: `dodgeball.js` (09-19), `bumper_cars.js` / `buff_new.js` copies (09-24). func_brush beams parented to a func_rotating
  wouldn't Enable, so they stay unparented and get `SetParent` at runtime. The radar was made with RadGen (its selection set has to be named
  `radgen_path`). The BreakFloor respawn uses a counter (to 104) and a point_template.
- **ba_jail_skylight**: `bumper_cars.js` (09-25), `helicopter.js` (09-25), `keypad.js` (09-28), `buff_new.js` (10-01). The keypad script
  re-hooks its buttons every round start, because map entities are re-created each round. The buff script was rewritten to track who picks up
  the named map weapon, after it turned out CS2 doesn't keep a weapon's targetname through a pickup.
- **jb_sides_cs2** radar made with RadGen (09-30).
- A jailbreak speed knife: player_speedmod doesn't work in CS2, cs_script has no speed setter, and `GiveNamedItem` doesn't fire
  `OnPlayerPickup`, so it became a CounterStrikeSharp plugin setting `VelocityModifier`.

## 2026-08 (first CS2 ports: jailbreak maps)

- **jb_mangaroons** (08-22), **ba_jail_seaside** (08-24), **jb_yeetnam** (08-28), **jb_renegade** and **ba_jail_skylight** (08-30) imported with Valve's importer.
- Import helpers written as problems came up: `findmissingtextures.py` (08-24), `findmissingmodels.py`, `mdltovmdl.py`, `newcheck.py` (08-26),
  `makealpha.py` (08-27), `modelsfromrefs.py` and **`post_import_cleanup.py`** (08-28).
  - Valve's importer kills the whole run on its first bad asset (`utlc.RunCommand` → `Error()` → `sys.exit(1)`), so post_import_cleanup
    became the standard second step.
  - It grew from `modelsfromrefs.py` into four phases: models, texture cascade, vmat sweep, report. It skips models that already have a
    `.vmdl` but always retries their compile, decides what's out of date by comparing against the compiled `_c` files, and leaves `materials/tools/` alone.
- Import failures found on these maps:
  - "pak01.vpk / Failed to load file (invalid)": rename `vpk.signatures`.
  - A CS:GO content path with spaces: use a junction (`C:\cscontent` → `csgo`).
  - VTFCmd's `-output` flattens the folder tree, so the PNGs are written next to the VTFs instead.
- ba_jail_seaside models:
  - `cs_mdl_import -r` with `*.mdl` scanned about 12,164 stock models and crashed (253 of 255 failed).
  - An explicit `-l` file list got 152 through, then crashed on one mdl/vtx checksum mismatch, which is what `newcheck.py` finds.
  - cs_mdl_import converts geometry only; materials are a separate pass.
- Props from other Source games (undated): Crowbar → Blender → ModelDoc, with generated alpha masks.
