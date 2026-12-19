# mg_kohztec_course

| | |
|---|---|
| Status | Re-ported 30 Nov 2026, playtested by skink52 the same night; playtest fixes and full compile 1 Dec 2026 00:48 (461 compiled, 0 failed, 15.3 min, the same 23 physics hull warnings); that build not yet played |
| Imported | 2026-11-30 (first: 2026-10-16) |
| Map last changed | 2026-12-01 |
| How | cs2port pipeline |

## History

- 2026-11-09: **ranged music resumes when you come back** (kohzteccourse.06_metal_man): CS2 stopped a non-looping sound for good once the listener was out of range. `voice_culling_threshold = -1.0` keeps it playing silently (`tools/rangedmusic.py`). vsndevts compiled, backup `soundevents_addon.vsndevts.bak_20261109`; not yet heard in game or uploaded.
- 2026-10-16: stages A–C in the second pipeline batch. Its assets went over in two zips. The extra knife equip was dropped because the map already gives one.
- 2026-10-18: vis pass (`visfit`) for compile time. Hints 1 Lowest, 48 Low → 87 Low, 103 Lower, 1 Lowest; hint volume in billion cubic units Low 71.8, Lowest 629.9 → Low 39.1, Lower 18.5, Lowest 764.5. Sky shells: 8 of 35 set to Exclude from Vis. The big sky-boxed room in the south-west has no spawn or teleport destination, but it has a button and triggers, so it is treated as playable. Backup: `csgo_addons\prefabs+backups\pre_vis_2026-10-18`.

- 2026-10-24: all 61 displacements (terrain, rock walls, the south-west pit floor) were missing from the vmap: none survived the import. Rebuilt from the BSP's dispinfo/dispverts with `tools/disprestore.py` as closed meshes (displaced surface with the CS:GO texture projection, 4-unit toolsnodraw back and sides). Stand-ins for materials with no CS2 copy in the addon: `nature/blendgrassgravel001a` → `grass/hr_grass/grass_b` (10), `de_aztec/road01_cheap` → `de_aztec/hpe_aztec_stone01_dirt` (2). No vertex-paint blending. Backup: `maps\mg_kohztec_course_pre_disp_2026-10-24.vmap.bak`. Every other brush face in the BSP was checked against the vmap and is present; the only other gap is the two toolsblack func_illusionary areaportal-window fade brushes, which CS2 has no use for.
- 2026-11-03: **respawn window** (`respawnwindow.py`, skink52): players who die before the spawn AFK killer `mg_kohztec_course_afk_trigger` switches on (180 s) respawn; `port_respawn_window` turns `mp_respawn_on_death_t/ct` off 175 s in. Needs a build.
- 2026-11-14: water cut into ≤384-u pieces (`watersplit`) and rebuilt, then **undone the same day**: the compiler's func_water "Failed to create physics hulls" warning, which the cut was meant to remove, turned out to be harmless (water with it works in game). vmap restored from `.bak_watersplit_20261114_*` and rebuilt entities-only; the cut version is kept as `.bak_prerevert_*`.
- 2026-11-30: **re-ported from scratch** from `mg_kohztec_course.bsp` with autoport (prep to audit 26 min, build 45 min in two attempts). The old addon
  folders are in `C:\source1\archive\removed_addons_20261130\` (moved, not deleted). New against the old port: real relight from the VMF,
  split faces, z-fighting and light-wall fixes, texture-scale repair, door sounds and soundscripts, split triggers, probe covers, new disprestore
  meshes, render mode names, CS:GO momentum pushes, spawn equips, fires, sun Stationary. Credit and Steam description author restored (KohZe & Josh).
- 2026-11-30: **skink52's Hammer edits (25 Oct) carried over** with `tools/reapply_edits.py`, found by diffing the old vmap with the fresh port: 8
  cliff_wall004 rocks for 2 rockgranite01a in the west pit, its water and the invisible ramp (func_brush, 4 meshes), 36 wooden spikes, the barricade_spike
  prop, 2 trigger_hurts and 2 ropes at the plank (-3100, 900, 380), two post_processing_volumes, the invisible ladder at (-3810, 748) down to z 600,
  the moved "right" trigger and its teleport without the name filter. Old edits not recognised as such would have been lost: compare with the archived vmap.
- 2026-11-30: **player names.** The map's `!activator AddOutput "targetname x"` (56 outputs: platform, pro, eLeftM3, eRightM3, active, ...) is
  dead in CS2, so every filter_activator_name teleport and hurt was dead too; the outputs now send `Name_<x>` to the io script (SetEntityName).
  Simulated only.
- 2026-11-30: **bhop pads** (8 at about (-400, -270, 132)): the old hand-made version used relays and a `point_teleport room_1` with an empty target,
  so it probably moved nobody and one player's EndTouch cancelled everyone's timer. The sensors stay; the io script now times each player (0.2 s on a
  pad -> room_1). Simulated only.
- 2026-11-30: **dart trap.** The two physics-only trigger_push (speed 1000) don't throw physics objects in CS2 and the old port had turned them into
  player pushes. `DartLaunch` throws every dart still in its slot after each ForceSpawn. The `compat` step `sharedparent` had renamed half the darts so the
  point_templates no longer found them; undone here (north darts are `_n` and listed as Template03/04) and fixed in the tool. Simulated only.
- 2026-11-30: respawn window added by name (`mg_kohztec_course_afk_trigger`; autoport's search finds no AFK killer over the spawns on this map).
  Golden sheep mask model copied from the old addon (import skips it); `mg_kohztec_course_gold` is the prop the gold button breaks.
- 2026-11-30 (second round, `tools/final_fixes.py`, full rebuild 14 min): 16 playerclip boxes 1 u inside the button-room boxes that get no physics hull;
  env_screenoverlay -> `port_gold_fade` env_fade (gold, activator only, about 3 s); clcmd removed (its sounds are from other maps, not in this BSP); the two
  physics-only trigger_push and the dead OnHitMax gone; 54 ivy02 decals built from CS:GO's ivy03 and blood4model from blood4 (no originals
  exist), sized 256 and 38 u; arrowrt, ivy03 and bloodstain_003 overlays use the old addon's csgo_static_overlay materials (the stock ones are CS:GO
  decal shaders). Old displacement vertices all match the BSP, so no hand terrain sculpting was lost.
- 2026-11-30: **crash on map load** (skink52). The dump is INT_DIVIDE_BY_ZERO in resourcecompiler.dll while the game compiled `sounds/ambient/water/drip_loop1.vsnd`:
  that stock CS:GO wav is MS ADPCM, which CS2 can't compile. It had stopped the asset build without a failure, so nine more sounds and the current
  soundevents were not compiled either. Decoded to 16-bit PCM (cue kept); all ten and the soundevents compile. The map VPK is unchanged. Not yet reloaded in game.
- 2026-11-30 (third round, `tools/boulder_fix.py` + `tools/names_fix.py`, entity compiles only; not tested in game): the trapdoor teleport has an
  info_teleport_destination (`port_boulder_dest`) instead of a trigger_multiple; no fall damage under the boulder shaft or in the pool under the drop
  at (-400, -1688); 4 `button_units` func_rot_button -> non-solid func_button (a func_rot_button's static body can't ride a train); dead parent
  mg_shift_bhop_r30 cleared on 2 breakables. skink52 deleted the upper trigger_teleport at (2096, 69.5, 271.5) in Hammer the same evening (kept).
- 2026-11-30: **exit of the trap room** (`mg_kohztec_course_trap_1_door`): the gold idol is a trap, the way on is the doorway behind the waterfall in the south
  wall (x 1152-1248, z -100 to -40, reached by a crouch jump from the crate at (1387, -319)). Two of the never-solid waterfall sheets stood across it with
  toolsinvisible sides, which CS2 keeps solid; nodraw now (third sheet below it too).
- 2026-11-30: **name filters as in CS:GO.** Filters were checked on every touch; CS2 checks on entry, so a player named inside a trigger stayed. The io script
  re-checks on Name_x: shift rooms (use or damage anywhere swaps rooms by 832 u), 6 bhop pad hurts, 2 strip teleports. The drop at (-2824, 897) is a
  landmark teleport again (speed and offset kept); the "left" teleport at (-400, -1688, 1060) never fired in CS:GO (only it names a player left).
  filter_activator_name entities were the landmarks and targets: `port_left`, `port_right`, `port_shift_l`, `port_shift_r` stand there now.
- 2026-11-30: the pool under the pit drop (-400, -1688) is a func_water (`tools/pool_fix.py`, entity compile): 81 u deep, its only exit is a ledge 97 u over the floor.
  The old sheet stays baked in the world 1 u higher until the next full compile. The other 9 CS:GO water volumes stay world meshes: 3 under 200-damage
  hurts, 3 under 50-damage hurts (pit floor, 22-32 u deep), the trap room pool (28 u deep) and the 2 river pieces at the finish (72 u deep, scenery).
  Autoport's `water` step was skipped because the map already had func_water.
- 2026-11-30 (fourth round, `tools/precompile_fix.py`, then a full compile: 471 compiled, 0 failed; not tested in game): **z-fighting**: 425 overlapping face pairs (161 of different
  textures) down to 0: 19 water sides / undersides and 5 wall faces under rebuilt displacements hidden, 97 faces 0.25 u out, 1 duplicate hidden; 5 back-to-back stone
  mantle props at the start arches split by 0.4 u. 5 flat trigger pieces left by `trigsplit` removed, 3 probe voxel sizes 32 -> 24.
- 2026-11-30: **fall damage.** CS:GO set `filter_falldmg` on everyone at the start arch (-5428, 1193): no fall damage until death, which is what made the long
  drops survivable (the boulder shaft's water was not it). The port kept the SetDamageFilter output; whether CS2 honours it is not known, so the same
  touch also tells the io script (`NoFall`), which cancels fall damage until the player respawns.
- 2026-12-01: **skink52's playtest of the 30 Nov build.** Work in game: the waterfall exit (crouch jump), the trapdoor, shaft and landing, the pit drop and its pool,
  the bhop pads around (2120, 1096, 167); the start-arch flicker is gone. Left for the live playtest: shift rooms, `button_units` buttons, dart trap.
- 2026-12-01: skink52's Hammer edits (kept): 19 nodraw faces of the mesh at (824, 2432, 33) and 2 of the one at (824, 1921, 52), the pad and its triggers at (2200, 1256)
  4 u lower, 2 playerclips at the room_1 pads moved 2 u, 10 props (pit and river valley), the vis hint at (2176, 2176) enlarged, waterfall 512 slowed.
- 2026-12-01 (`tools/playtest_fix.py`): **the invisible solid over the pit** was the back and sides of the pit's displaced underside, a lid at z 205; the
  rest of that mesh is gone too. The 6 **bhop pads** that killed do 25 damage (never the last hit point) and send the player to `port_bhop_back` on the ramp
  before them; their trigger_hurts are out, the io script does it. The **waterfalls** are see-through again (20 %, as in CS:GO). Pads simulated only.
  Full compile 1 Dec 00:48, not played. The VPK grew 31.1 -> 38.3 MB, nearly all from the added props (spikes, branches, bushes) and their light data.
- 2026-12-07 (`tools/probefix.py`, lighting build): **shadows on the boulder walls through solid walls** (skink52, around (-2392, -4213, -1738)).
  The six `mg_kohztec_course_boulder_wall` func_brushes are lit from light probes. The volume over the boulder run had its origin in the
  void and 9 of the 10 small volumes round the boulders (added after 30 Nov, 1 voxel wide) had theirs inside a boulder or the rock; with
  "Ignore Unreachable Space" the bake fills from the origin, so those probes came out inside out. The 11 volumes are now one at 24 u
  (114 x 15 x 78 voxels, Priority High) with its origin in the run at (-2300, -4128, -1680). The whole-map volume (236 x 245 x 91 voxels of
  48 u, over CS2's ~128 cap: it compiled at 123 x 128 x 47, probes about 90 u apart) is 6 tiles; 3 probe-cover / water volumes with origins in
  the rock (one at (1200, -2112, -240) had baked no light at all) got origins in air. `tools/probebake.py` on the old build: the boulder and
  boulder-run volumes' probes were all 0.000. Lighting build 7 Dec 19:29 (10.5 min): every volume lit, the boulder-run volume 0.086, no black
  air probes. Probe light elsewhere reads several times lower than in skink52's 18:58 build (same atlas format and medians; cause not
  known): check players and guns in the start rooms look as bright as before. Backup `F:\CS2Offload\probefix_20261207\mg_kohztec_course.vmap.bak_probefix_20261207` (has skink52's edits up to 7 Dec 18:57).
  **In-game verified** (skink52, 8 Dec: "kohztec looks fine in game, boulders fixed").

## What the cleanup did

(from the cleanup log in this folder)

- collapsed 6 prefabs into the map, world offsets kept: mg_kohztec_course_gameplay.vmap (313 nodes, 313 entities), mg_kohztec_course_environment_prefab.vmap (2761 nodes, 558 entities), mg_kohztec_course_lighting_prefab.vmap (3 nodes, 3 entities), mg_kohztec_c...
- outputs restored that the importer dropped: 88 (e.g. trigger_multiple  -> !activator.AddOutput(targetname platform); trigger_multiple  -> !activator.AddOutput(targetname normal); trigger_multiple  -> !activator.AddOutput(targetname normal); trigger_teleport...
- 6 trigger_push (speeds [100.0, 1000.0]; CS2 would keep accelerating) -> trigger_multiple + script push zones holding CS:GO speed (clamped to 3500); names/filters/Enable/Disable kept
- added point_servercommand port_servercommand + logic_auto port_logic_auto: OnMapSpawn -> mp_freezetime 0, mp_roundtime 600; only T spawns, but the map already has a game_player_equip giving weapon_knife on spawn (unnamed), so no extra knife equip
- removed 1 game_score (not in CS2); 1 ApplyScore -> script Score_n
- env_sky materials/skybox/jungle.vmat: rebuilt from the six CS:GO faces
- restored 35 sky brushes (dropped by the importer) as moondome meshes using materials/skybox/jungle_moondome.vmat
- visibility hints: lowest 1 (whole map incl. void), low 48 (cells with geometry), medium 0 (densest cells only)
- stationary lights: 5 of 157 lights switched Static -> Stationary (directlight 3) across 5 sealed compartments, ranges trimmed so no spot is inside more than 4; 3 compartments open to sky left to light_environment
- 5 materials were alpha-tested / translucent in CS:GO but imported opaque - fixed with a mask from the texture alpha: miltree003 (translucent), miltree005 (translucent), treeline001a (translucent), waterfallfull_1024_clear (translucent), waterfallfull_512_cl...
- radar: rendered from geometry (1247 floor faces shaded by height, walls outlined) -> panorama/images/overheadmaps/mg_kohztec_course_radar_psd.png + game resource/overviews/mg_kohztec_course.txt (pos -6734 4308, scale 9.19)

## Import report

(`post_import_cleanup.py` report in this folder)

- Models - failed to compile: 1
- Textures - fully missing, no source found anywhere: 10

## Scripts

- [`scripts/mg_kohztec_course_io.js`](scripts/mg_kohztec_course_io.js)

## Open / to check

- Re-port (30 Nov 2026) needs a playtest: bhop pads and their return to room_1, dart trap, name-filtered teleports (platform, pro room, eLeft/eRight rooms), whether a trigger_hurt/teleport re-checks its filter while a player is already touching it, west-pit water and ramp, spike wall, underwater look, gold button and mask, finish score, respawn window.
- 22 'Failed to create physics hulls' warnings remain: 16 are the button rooms at (-3712, 3680) and (-3712, 2848), now backed by clip boxes 1 u inside; 4 are func_water (harmless), 1 a func_rotating detail, 1 a never-solid func_brush. Check in game that touching the rooms still names the player (eLeftM3 / eRightM3).
- ivy02 and blood4model are stand-ins (ivy03 / blood4): check they look right.
- Not converted: 2 func_precipitation. Left out on purpose: CS:GO drew them at alpha 10/255 (navy), nearly invisible, and CS2's stock rain particle is unverified indoors.
- The 'What the cleanup did' list below is from the first port; the current one is in mg_kohztec_course_cleanup_log.txt.

- Restored displacements: check the grass/stone stand-ins look right and that seams between neighbouring displacements line up.

- Vis: if anything pops in or out of view where players stand, change the nearest Lower hint to Low (or Low to Medium).
- the importer leaves these out (they're on its exclusion list, mostly cosmetic): 1 point_spotlight (spotlight beams), 2 func_precipitation (rain/snow)
- 1 env_screenoverlay (mg_kohztec_course_overlay_2) - not converted automatically, needs a look
- 1 point_clientcommand (clcmd) - not converted automatically, needs a look
- ambient_generic mg_kohztec_course_secret_music_1_sound is set to loop but sounds/megaman/06-metal-man.mp3 has no loop cue points, so it will play once in CS2
- overlay materials not converted: materials/decals/blood4.vmat (texture has no alpha); materials/decals/blood4model.vmat (vmat not in addon); materials/decals/bloodstain_003.vmat (texture has no alpha); materials/decals/flesh/blood3.vmat (texture has no alpha); materials/decals/ivy02.vmat (vmat not in addon)
- 1 compartments only partly covered by stationary light (overlap cap) - check weapons are lit there
- materials still missing: materials/decals/blood4model.vmat (custom decal with no CS:GO source - left as is rather than swapped for an unrelated decal); materials/decals/ivy02.vmat (custom decal with no CS:GO source - left as is rather than swapped for an unrelated decal)
