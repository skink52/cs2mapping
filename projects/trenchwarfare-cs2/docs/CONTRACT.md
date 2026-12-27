# mg_trenchwarfare contract: names the map, the script, the HUD and the tests must agree on

Single list of the entity names, models, sound events, HUD ids and commands that the script (`src/modules/`, shipped as `src/mg_trenchwarfare.js`) relies on, with where each
comes from and whether the current map and addon have it. Change a name here first, then on both sides. `tg` = `t` | `ct` (T = 2, CT = 3);
`N` numbers an aircraft or post from 1, `K` a mortar crew 1..`CONFIG.CREWS`.

**Checked by** `python tools/check_contract.py` (from the project folder): it reads the script, the map digest (`out/digest.json` from
`tools/restage_out.py`, or a fresh `tools/mapdigest.py` read of the vmap) and the content + game addon folders, and exits 1 on any
MISSING row not listed under [Known missing](#known-missing), on a script lookup that no row covers (UNLISTED), on a row whose name has
left the script (STALE), or on a shipped script older than its modules (STALE build), and on a `SetModel` whose argument is not a
`CONFIG.UNIFORMS` model or the pawn's own (UNCHECKED SetModel). `--markdown` prints the tables below. The tables were generated on 12 Nov 2026 from the user's vmap (tw34
delivery, 67,206,918 B, CRC32 2e3f90d0) and the addon as it stood that day; rows changed by remaster steps 4 (bots) and 5 (world patch)
were updated the same day. Level: a read of the files; nothing here is in-game verified.

**Two states.** By default the check reads the deployed map (`out/digest.json` from `tools/restage_out.py`): 77 of 81 rows OK, the
known missing `mortar_<tg>_K` and (since 12 Nov) the three sound-emitter rows. Step 5's patched map: `python tools/check_contract.py --vmap out/mg_trenchwarfare_patched.vmap --stage out/addon`
(also `out/nav_patched_step5.vmap`, step 5 + `tools/patch_nav.py`): 80 of 80 OK. `--stage` lets a model on a map entity that is only
staged (`out/addon`, not compiled yet) count as OK, "staged, not compiled yet"; never a model the script sets on a pawn. It does the same
for a sound event only in the staged `soundevents_addon.vsndevts` whose own wavs are staged.
Since the sound wiring (12 Nov 2026) the deployed map also misses the three sound-emitter rows below (Known missing); the chained map
with them, `python tools/check_contract.py --vmap out/mg_trenchwarfare_sounds.vmap --stage out/addon`: 86 of 86 OK (exit 0).

## Files
- Script: `src/modules/NN_*.js`, joined by `node ../../create/build_script.mjs src/build.json` into `src/mg_trenchwarfare.js` (the
  shipped file; module map in [SCRIPT.md](SCRIPT.md)). The addon copy is `content\...\maps\scripts\mg_trenchwarfare.js`; the map's
  `tw_script` runs `maps/scripts/mg_trenchwarfare.vjs`.
- Map: the user's `content\csgo_addons\mg_trenchwarfare\maps\mg_trenchwarfare.vmap` (source of truth; delta patches only, REMASTER_PLAN).
  Most names were placed by `tools/make_map.py` (vis group `tw_gen`); later ones by the `tools/patch_*.py` delta patches.
- HUD: `tools/tw_hud.py` + `tools/tw_cockpit.py` -> `panorama/layout/custom_game/mg_trenchwarfare.xml`, `panorama/styles/custom_game/mg_trenchwarfare.css`,
  pictures `panorama/images/custom_game/tw/` (the board maps from `tools/render_sight.py`). Panel ids start `tw_`. Text goes through the dialog variable `v`.
  The full HUD contract (every id, kind, class and step range) is the table in [HUD.md](HUD.md#hud-contract); `tw_hud.py` enforces it.
- Sounds: `tools/sounds.py` -> `sounds/tw/*.wav`, events `tw.*` in `soundevents/soundevents_addon.vsndevts` (all synthesised since step 8: [SOUNDS.md](SOUNDS.md)).
- Tests: `node test/mock.mjs [players] [seconds]` reads `out/entities.json` and `out/addon/panorama/...xml|css` and `out/addon/<model>`
  for SetModel (all restaged by `tools/restage_out.py`).
- Shared constants (`tools/restage_out.py` fails if they disagree): radar region `x0 -4300, y0 4700, span 8601.6` = `make_radar.py`
  X0/Y0/SCALE x 1024 = the shipped overview `pos_x/pos_y/scale` = `CONFIG.RADAR`; sight square `CONFIG.TARGET_EXT 4600` = `render_sight.py` (reads it from 00_config.js; `render_top.py` no longer writes the sight);
  sight steps `CONFIG.TARGET_STEPS 192` = `tw_hud.py STEPS` (the `.x0..x191` / `.y0..y191` classes).

## Entities (targetnames)
What the script looks up by name (`Entities.FindByName` through `byName` / `findList`, `Entities.FireInput` through `fire`, `ent.FireInput`),
plus the few entities it depends on without looking them up. "Count" is how many of the expected names exist with that class.

| Name | Class | Count in the vmap | Made by | Status | Notes |
|---|---|---|---|---|---|
| `trench_<tg>_N` | info_teleport_destination | 20 / 20 (t / ct; script reads 1..64) | make_map.py | OK | infantry posts (deploy, and the bot leash: a post 400+ u from a closed blocker). Bots: \|x\| < 1900 = fire trench (1..15), else support trench (16..20); the post within 600 u of an opened blocker is that area's sap head / ladder post |
| `heal_<tg>_N` | info_target | 3 / 3 (t / ct; script reads 1..16) | make_map.py | OK | dressing stations |
| `plane_<tg>_N` | info_teleport_destination | 5 / 5 (t / ct; script reads 1..16) | make_map.py | OK | air-spawn points |
| `tw_plane_<tg>_N` | prop_dynamic | 5 / 5 (t / ct; script reads 1..16) | make_map.py | OK | the aircraft (CT SPAD VII, T Dr.I) |
| `tw_prop_<tg>_N` | prop_dynamic | 10 of 10 | patch_vmap.py (make_map.py since) | OK | propeller, one per aircraft |
| `tw_prop_spin_<tg>` | prop_dynamic | 0 or 2 | patch_planes.py | optional | hidden, loads the blurred airscrew the script sets on `tw_prop_<tg>_N` in flight; without it the solid one turns |
| `tw_bomb_<tg>_N_1..2` | prop_dynamic | 20 of 20 | make_map.py | OK | 2 per aircraft |
| `tw_tracer_<tg>_N_1..6` | prop_dynamic | 60 of 60 | make_map.py | OK | 6 per aircraft |
| `tw_bombsight_<tg>_N` | prop_dynamic | 10 of 10 | make_map.py | OK |  |
| `tw_gunsight_<tg>_N` | prop_dynamic | 10 of 10 | make_map.py | OK |  |
| `tw_plane_eng_<tg>_N` | point_soundevent | 10 of 10 | make_map.py | OK | SetSourceEntity to the aircraft; StartSound/StopSound (engine loop) |
| `tw_plane_gun_<tg>_N` | point_soundevent | 10 of 10 | make_map.py | OK | SetSourceEntity to the aircraft; StartSound per burst |
| `tw_plane_gun2_<tg>_N` | point_soundevent | 10 of 10 | make_map.py | OK | SetSourceEntity to the aircraft; StartSound per burst |
| `tw_plane_gun3_<tg>_N` | point_soundevent | 10 of 10 | make_map.py | OK | SetSourceEntity to the aircraft; StartSound per burst |
| `tw_plane_smoke_<tg>_N` | info_particle_system | 10 of 10 | make_map.py | OK | damage smoke Start/Stop |
| `mortarpit_<tg>_K` | info_target | 10 of 10 | make_map.py | OK | tube position, K = 1..CREWS (5) |
| `mortarcrew_<tg>_K_a` | info_teleport_destination | 10 of 10 | make_map.py | OK | seat a: plotting table |
| `mortarcrew_<tg>_K_b` | info_teleport_destination | 10 of 10 | make_map.py | OK | seat b: ammunition box |
| `tw_launch_snd_<tg>_K` | point_soundevent | 10 of 10 | make_map.py, patch_guns.py (at the muzzle) | OK | StartSound on firing |
| `tw_launch_fx_<tg>_K` | info_particle_system | 10 of 10 | make_map.py, patch_guns.py (at the muzzle) | OK | Stop/Start on firing |
| `mortar_<tg>_K` | prop_dynamic | 0 of 10 deployed; 10 of 10 in step 5's patched map | patch_world_1.py (step 5; prop_static in the deployed map) | MISSING (known) in the deployed map; OK patched | looked up per round; SetAnimation fire by ent.FireInput when present (fireMortar), and the fallback for a missing mortarpit_. Patched: on `minenwerfer_dyn.vmdl` / `mortar_british_dyn.vmdl` (stage 5g_guns; the 58 mm before 23 Dec 2026; anims idle + fire = CONFIG.MORTAR_FIRE_ANIM) |
| `tw_boom_fx_1..12` | info_particle_system | 12 of 12 | make_map.py | OK | effect pool (POOL 12), Teleport + Stop/Start |
| `tw_dirt_fx_1..12` | info_particle_system | 12 of 12 | make_map.py | OK | effect pool (POOL 12), Teleport + Stop/Start |
| `tw_boom_snd_1..12` | point_soundevent | 12 of 12 | make_map.py | OK | effect pool (POOL 12), Teleport + StartSound |
| `tw_whistle_snd_1..12` | point_soundevent | 12 of 12 | make_map.py | OK | effect pool (POOL 12), Teleport + StartSound |
| `tw_shake_1..12` | env_shake | 12 of 12 | make_map.py | OK | effect pool (POOL 12), Teleport + StartShake |
| `tw_hud` | custom_hud_layout | 1 of 1 | make_map.py | OK | CONFIG.HUD |
| `tw_hud2..32` | custom_hud_layout (same xml, observable 0) | 31 of 31 in the next build (11 until then) | patch_hud.py | OK | 40_hud hudOf: every slot has its own copy (slot % 32); `CONFIG.HUD_COPIES` |
| `tw_whistle_attack` | point_soundevent | 0 of 1 deployed; 1 of 1 in `out/mg_trenchwarfare_sounds.vmap` | patch_sounds.py | MISSING (known) deployed; OK patched | StartSound LOBBY_RESPAWN after each round start (75_front tickWhistle); fired only when it exists. soundName `tw.whistle_attack` (flat) |
| `tw_plane_dive_1..4` | point_soundevent | 0 of 4 deployed; 4 of 4 patched | patch_sounds.py | MISSING (known) deployed; OK patched | pool of CONFIG.AIR.DIVE.EMITTERS (4): SetSourceEntity to a diving aircraft, StartSound; StopSound when its flight ends (60_air diveSound / diveStop); a dive with all 4 busy, or no emitter, is silent. soundName `tw.plane_dive` |
| `tw_rain_tin_<tg>_1..3` | point_soundevent | 0 of 6 deployed; 6 of 6 patched | patch_sounds.py | MISSING (known) deployed; OK patched | not looked up by the script: the rain relay `tw_rain` (patch_terrain) OnUser1 StartSound / OnUser2 StopSound (checked), 88 u over each dressing-station shelter. soundName `tw.amb.rain_tin` (loop) |
| `tw_rain_bed_1..18` | point_soundevent | 18 | patch_sounds.py | OK | only the relay `tw_rain` (OnUser1 StartSound / OnUser2 StopSound). soundName `tw.amb.rain` |
| `tw_rain` | logic_relay | 1 of 1 | patch_terrain.py | OK | 75_front planRain / tickRain: FireUser1 starts, FireUser2 stops the rain (`tw_rain_0_0`), the tins and the beds |
| `tw_flare_1..4` | info_particle_system | 4 of 4 (deployed 10 Dec 17:15) | patch_flares.py | OK | 77_flares: Teleport each tick of a flight, Start / Stop (particles/tw/tw_flare.vpcf, tools/p_flare.py) |
| `tw_flare_light_1..4` | light_omni2 | 4 of 4 (deployed 10 Dec 17:15) | patch_flares.py | OK | 77_flares: Teleport with the particle, Enable / Disable, SetBrightnessScale; Direct Lighting Dynamic, shadows on |
| `tw_flare_pop_1..4` | point_soundevent (tw.flare_pop) | 4 of 4 (deployed 10 Dec 18:15) | patch_flares.py | OK | 77_flares flareLaunch: Teleport to the trench, StartSound; optional |
| `tw_flare_burn_1..4` | point_soundevent (tw.flare_burn, source tw_flare_N) | 4 of 4 (deployed 10 Dec 18:15) | patch_flares.py | OK | 77_flares flareFly: SetSourceEntity + StartSound at ignition, StopSound at the end; optional |
| `tw_gas_1..4` | info_particle_system | 4 of 4 (deployed 11 Dec) | patch_gas.py | OK | 79_gas: Teleport with the cloud, Start / Stop (particles/tw/tw_gas.vpcf); none = the clouds still hurt, unseen |
| `tw_gas_snd_1..4` | point_soundevent (tw.gas_alarm) | 4 of 4 (deployed 11 Dec) | patch_gas.py | OK | 79_gas gasStart: Teleport to the burst, StartSound; optional |
| `woodsopen` | prop_dynamic | 1 of 1 (2 entities) | the user (blockers), made prop_dynamic by patch_unlocks.py | OK | Entities.FindByName (both); Remove + effects when the area opens (CONFIG.UNLOCKS); positions: the bot leash and the bots' ladder post. Step 5: model `revet_planks_broken_128_dyn.vmdl` |
| `undergroundopen` | prop_dynamic | 1 of 1 (2 entities) | the user (blockers), made prop_dynamic by patch_unlocks.py | OK | Entities.FindByName (both); Remove + effects when the area opens (CONFIG.UNLOCKS); positions: the bot leash and the bots' sap-head post. Step 5: model `revet_planks_broken_dyn.vmdl` |
| `tw_script` | point_script | 1 of 1 | make_map.py | OK | runs the script (not looked up by it) |
| `tw_uniform_1..4` | prop_dynamic | 4 of 4 | patch_uniforms.py | OK | hidden precache props, one per player model. 20_points readUniforms looks up `tw_uniform_1..64` and reads each one's model: those are the models this map has loaded, and the script sets no other on a pawn. A new model needs its prop and a row in CONFIG |
| `tw_uniform_5..24` | prop_dynamic | 20 of 20 (staged, chain stage 8u_uniforms) | patch_uniforms.py | OK | the same for the 20 Battlefield 1 soldiers (`models/tw/players/bf1_uk_*`, `bf1gw_*`) |
| `info_player_terrorist / _counterterrorist` | spawns | 32 / 32 | make_map.py | OK | lobby spawns (the script teleports from there; not looked up) |

### The mines: the charge (27 Dec 2026, staged, in no deployed map)
Made by `tools/patch_mine.py` (chain stage `9w_mine`, vis group `tw_mine`) from `CHARGE_FX` in `tools/mine_plan.py`, looked up by `src/modules/81_mine.js`; what each one does is the table in
[SCRIPT.md](SCRIPT.md) "The charge". All optional for the script. `ct` = the room under the British line (x > 0), `t` = its mirror (-x). `tools/check_mine.py` (`ways`) fails when one is missing or doubled;
`tools/check_contract.py` has no rows for them yet.

| Name | Class | Count | Place (British room; charge at (1200, -1296), floor z -392) |
|---|---|---|---|
| `tw_mine_blast_<tg>`, `tw_mine_smoke_<tg>`, `tw_mine_spark_<tg>` | info_particle_system | 1 each | over the charge; spark at the exploder |
| `tw_mine_dust_<tg>_1..8` | info_particle_system | 8 | along the gallery and the ways, nearest first, no gap in the numbers |
| `tw_mine_fuselight_<tg>`, `tw_mine_flash_<tg>` | light_omni2, dynamic, off | 1 each | at the exploder; over the charge (this one casts shadows, or it would light the trench above) |
| `tw_mine_lamp_<tg>` | light_omni2, stationary | 1 | the bulb of the charge room (its glass is a `tw_mine_whole_<tg>`) |
| `tw_mine_near_<tg>_1..5` | light_omni2 | 5 | the lamps round about |
| `tw_mine_shake_<tg>`, `tw_mine_rumble_<tg>` | env_shake | 1 each | shake 120 u under the floor |
| `tw_mine_fuse_<tg>`, `tw_mine_snd_<tg>`, `tw_mine_ring_<tg>`, `tw_mine_shout_<tg>_ct`, `_t` | point_soundevent | 1 each | events `tw.mine_fuse`, `tw.mine_blast`, `tw.mine_ring`, `tw.mine_out_ct`, `tw.mine_out_t` |
| `tw_mine_whole_<tg>` | prop_dynamic | several | charge, exploder, bags, helmet, bulb: on until the blast; the solid ones stop being solid with it |
| `tw_mine_wreck_<tg>` | prop_dynamic, StartDisabled 1, solid 0 | 3 | `mine_wreck_a`, `_b`, `_c`: timber and earth, both doors stay open |

Models only these use: `models/tw/<name>/<name>_dyn.vmdl` (dynamic archetype) of `mine_charge`, `mine_exploder`, `mine_wreck_a` to `_c` (`tools/build_mine.py`, `tools/build_mine_kit.py`), `helmet_*`,
`tl_bagpile` and the bulb (in `out/addon` or beside them). Sounds: `sounds/tw/mine_fuse.wav`, `mine_blast.wav`, `mine_ring.wav` (`tools/sounds.py`); `out/step45/deploy_files.txt` lists them, the events come with
`soundevents_addon.vsndevts`.

Shared with the script by number, not by name: the three ways bots take out of the charge room and the place in the side drive (`CONFIG.MINE.CHARGE.WAY_S`, `WAY_N`, `WAY_W`, `BOT_TO`; test: `UG_NEXT` in `test/mock.mjs`) =
`CHARGE_WAYS` in `tools/mine_plan.py`. `check_mine.py` walks a man 32 wide along them on both halves and fails when the two files differ. A cover piece on them, or a door moved, needs both files changed.

## Models
Models the script sets (`SetModel`; each also needs a precache prop in the map), then the models on the prop_dynamics the script moves.
Rule (12 Nov, from the user): the giant first-person weapons came from a pawn set to a model the game could not load (picked in Hammer
without its assets). So the script has one `SetModel` (50_roles `setModelSafe`), and only models that a `tw_uniform_N` prop shows reach it
(or a uniform of the server's own pack that the plugin has loaded, [SERVER_SHOP.md](SERVER_SHOP.md)). `check_contract.py` fails on a second `SetModel`, and on a
uniform that a prop shows but that is not compiled in the game addon. A uniform of CONFIG that no prop shows is **NOT YET**: never set, the
script wears the four present ones instead (`CONFIG.UNIFORMS_OLD`), and no edit is needed when the models arrive.
Props whose names the script does not know at all: the four present ones are set unasked, as before.

| Model | Use | Made by | Status | Notes |
|---|---|---|---|---|
| `models/tw/players/tw_de_a/tw_de_a.vmdl` | SetModel (CONFIG.UNIFORMS) | tools/soldiers.py (+ arms tools) | OK | content yes, game vmdl_c yes, precache tw_uniform_1 |
| `models/tw/players/tw_de_b/tw_de_b.vmdl` | SetModel (CONFIG.UNIFORMS) | tools/soldiers.py (+ arms tools) | OK | content yes, game vmdl_c yes, precache tw_uniform_2 |
| `models/tw/players/tw_gb_a/tw_gb_a.vmdl` | SetModel (CONFIG.UNIFORMS) | tools/soldiers.py (+ arms tools) | OK | content yes, game vmdl_c yes, precache tw_uniform_3 |
| `models/tw/players/tw_gb_b/tw_gb_b.vmdl` | SetModel (CONFIG.UNIFORMS) | tools/soldiers.py (+ arms tools) | OK | content yes, game vmdl_c yes, precache tw_uniform_4 |
| `models/tw/players/<slug>/<slug>.vmdl`, T: `bf1gw_inf_1` to `bf1gw_inf_6`; CT: `bf1_uk_assault`, `bf1_uk_scout`, `bf1_uk_support`, `bf1_uk_scout_2`, `bf1_uk_assault_2` | SetModel (CONFIG.UNIFORMS): the normal uniform, by slot | separate work | NOT YET (11) | each needs its `.vmdl_c` and a `tw_uniform_N` prop |
| `models/player/tw/<id>/<id>.vmdl`, 19 looks (ids: `SHOP` in `tools/patch_uniforms.py`) in the hidden props `tw_uniform_10..12`, `19..34` | SetModel when the server plugin announces it: shop uniforms | separate work | in the map (chain stage `9y_shop`, 27 Dec; not seen in CS2). They replace nine looks nobody was ever sold | the player keeps the normal uniform. The script names none of them |
| `models/tw/ext/plane_dr1/plane_dr1_dyn.vmdl` | on tw_plane_<tg>_N | map (prop_dynamic model key) | OK | content yes, game vmdl_c yes |
| `models/tw/ext/plane_dr1/plane_dr1_prop.vmdl` | on tw_prop_<tg>_N | map (prop_dynamic model key) | OK | content yes, game vmdl_c yes |
| `models/tw/ext/plane_spad7/plane_spad7_dyn.vmdl` | on tw_plane_<tg>_N | map (prop_dynamic model key) | OK | content yes, game vmdl_c yes |
| `models/tw/ext/plane_spad7/plane_spad7_prop.vmdl` | on tw_prop_<tg>_N | map (prop_dynamic model key) | OK | content yes, game vmdl_c yes |
| `models/tw/fx/tw_bomb/tw_bomb.vmdl` | on tw_bomb_<tg>_N | map (prop_dynamic model key) | OK | content yes, game vmdl_c yes |
| `models/tw/fx/tw_bombsight/tw_bombsight.vmdl` | on tw_bombsight_<tg>_N | map (prop_dynamic model key) | OK | content yes, game vmdl_c yes |
| `models/tw/fx/tw_gunsight/tw_gunsight.vmdl` | on tw_gunsight_<tg>_N | map (prop_dynamic model key) | OK | content yes, game vmdl_c yes |
| `models/tw/fx/tw_tracer/tw_tracer.vmdl` | on tw_tracer_<tg>_N | map (prop_dynamic model key) | OK | content yes, game vmdl_c yes |
| `models/tw/revet_planks_broken/revet_planks_broken.vmdl` | on undergroundopen | map (prop_dynamic model key) | OK | content yes, game vmdl_c yes |
| `models/tw/revet_planks_broken_128/revet_planks_broken_128.vmdl` | on woodsopen | map (prop_dynamic model key) | OK | content yes, game vmdl_c yes |

In step 5's patched map (`--vmap out/mg_trenchwarfare_patched.vmap --stage out/addon`), staged by `tools/dyn_models.py`, not compiled yet:

| Model | Use | Made by | Status | Notes |
|---|---|---|---|---|
| `models/tw/minenwerfer/minenwerfer_dyn.vmdl` | on mortar_t_K | tools/dyn_models.py, patch_world_1.py | OK (staged) | anims idle + fire |
| `models/tw/mortar_british/mortar_british_dyn.vmdl` | on mortar_ct_K | tools/dyn_models.py, patch_guns.py | OK (staged) | anims idle + fire |
| `models/tw/revet_planks_broken/revet_planks_broken_dyn.vmdl` | on undergroundopen | tools/dyn_models.py, patch_world_1.py | OK (staged) | dynamic archetype twin (REVIEW_WORLD_1 H2) |
| `models/tw/revet_planks_broken_128/revet_planks_broken_128_dyn.vmdl` | on woodsopen | tools/dyn_models.py, patch_world_1.py | OK (staged) | dynamic archetype twin (H2) |

## Sound events
The script plays no sound by name: it fires `StartSound` / `StopSound` at named `point_soundevent`s, whose `soundName` is listed here.
Stock `.vsnd` files inside an event are not checked offline (they live in the game's pak01).

| Sound event | Made by | Status | Notes |
|---|---|---|---|
| `tw.mortar_impact` | tools/sounds.py | OK | on tw_boom_snd_N; own files none; 3 stock vsnd (not checked offline) |
| `tw.mortar_launch` | tools/sounds.py | OK | on tw_launch_snd_N; own files mortar_launch.vsnd; 1 stock vsnd (not checked offline) |
| `tw.mortar_whistle` | tools/sounds.py | OK | on tw_whistle_snd_N; own files mortar_whistle.vsnd |
| `tw.plane_engine` | tools/sounds.py | OK | on tw_plane_eng_N; own files plane_engine.vsnd |
| `tw.plane_gun` | tools/sounds.py | OK | on tw_plane_gun2_N, tw_plane_gun3_N, tw_plane_gun_N; own files none; 3 stock vsnd (not checked offline) |

The table above is the deployed addon (what `check_contract.py` reads). Step 8 (staged in `out/addon`, not deployed): every event
above plays only our synthesised files (`mortar_launch_1..2`, `mortar_whistle_1..2`, `mortar_impact_1..3`, `plane_engine` loop,
`plane_gun_1..3`); the map's `env_soundscape` plays `tw.amb.front`, whose children are `tw.amb.wind`, `tw.amb.barrage`, `tw.amb.guns`,
`tw.amb.shells`, `tw.amb.mg`, `tw.amb.whistles`, `tw.amb.planes` (ours) and `tw.amb.crows`, `tw.amb.rifles`, `tw.amb.whiz` (stock).
Wired 12 Nov 2026 (staged, not deployed; [SOUNDS.md](SOUNDS.md)): with `--vmap out/mg_trenchwarfare_sounds.vmap --stage out/addon`

| Sound event | Made by | Status | Notes |
|---|---|---|---|
| `tw.whistle_attack` | tools/sounds.py | OK | staged in out/addon, not compiled yet; on tw_whistle_attack; own files whistle_attack.vsnd |
| `tw.plane_dive` | tools/sounds.py | OK | staged in out/addon, not compiled yet; on tw_plane_dive_N; own files plane_dive.vsnd |
| `tw.amb.rain_tin` | tools/sounds.py | OK | staged in out/addon, not compiled yet; on tw_rain_tin_N; own files rain_tin.vsnd |

The script names no sound event: `tw_whistle_attack` and `tw_plane_dive_N` are looked up by name and fired only when present (the
deployed map has neither, so the current map gets no input at a missing entity), `tw_rain_tin_<tg>_N` only by the map's rain relay.

## HUD (custom_hud_layout `tw_hud`)
Per-id contract (kind, classes, step ranges, the module that writes it): [HUD.md](HUD.md#hud-contract), enforced by `tools/tw_hud.py`
(step 8). The rows below are `check_contract.py`'s summary against the deployed xml / css; the step 8 layout (staged in `out/addon`)
keeps all 56 ids and every class, and the mock passes against it.
Ids the script sends (`SetDialogVariableStringForPlayer` via `hText`, `SetHasClassForPlayer` via `hClass` / `hSwap` / `placeMarker`;
`placeMarker(id)` also drives `<id>y`) and the classes it toggles, against the content xml / css.

| HUD item | Count | Made by | Status | Notes |
|---|---|---|---|---|
| `panel ids the script sends (56)` | 56 of 56 in the xml | tools/tw_hud.py + tw_cockpit.py | OK | tw_alt_drum, tw_ammo_txt, tw_banner, tw_banner_sub, tw_banner_title, tw_bomb1, tw_bomb2, tw_brief, tw_brief_count, tw_brief_l1, tw_brief_l2, tw_brief_l3, tw_brief_role, tw_card, tw_fly, tw_fly_info, tw_hdg_txt, tw_imp0, tw_imp0y, tw_imp1, tw_imp1y, tw_imp2, tw_imp2y, tw_info, tw_info_foot, tw_info_l1, tw_info_l2, tw_info_l3, tw_info_l4, tw_info_l5, tw_info_title, tw_lock, tw_locky, tw_n_alt, tw_n_asi, tw_n_bank, tw_n_rpm, tw_pit, tw_pity, tw_prompt, tw_prompt_text, tw_ret, tw_rety, tw_st_l1, tw_st_l2, tw_st_l3, tw_st_role, tw_status, tw_t_grid, tw_t_range, tw_t_state, tw_t_tube, tw_target, tw_tmap, tw_toast, tw_toast_text |
| `class .mct` |  | tools/tw_hud.py | OK | in the css |
| `class .mt` |  | tools/tw_hud.py | OK | in the css |
| `class .on` |  | tools/tw_hud.py | OK | in the css |
| `class .show` |  | tools/tw_hud.py | OK | in the css |
| `classes .a0 .. .a71` | 72 of 72 | tools/tw_hud.py | OK | NEEDLE: dial rotation in 5-degree steps |
| `classes .x0 .. .x191` | 192 of 192 | tools/tw_hud.py | OK | marker x position (TARGET_STEPS) |
| `classes .y0 .. .y191` | 192 of 192 | tools/tw_hud.py | OK | marker y position (TARGET_STEPS) |

## Files the map points at

| File | Made by | Status | Notes |
|---|---|---|---|
| `soundevents/soundevents_addon.vsndevts` | tools/sounds.py | OK | content yes, game vsndevts_c yes |
| `panorama/layout/custom_game/mg_trenchwarfare.vxml` | tools/tw_hud.py | OK | tw_hud layout key panorama/layout/custom_game/mg_trenchwarfare.vxml; content xml yes, css yes; game vxml_c yes, vcss_c yes |
| `maps/scripts/mg_trenchwarfare.vjs` | src/mg_trenchwarfare.js (build of src/modules) | OK | tw_script cs_script key; content .js yes (same as src/), game vjs_c yes |

## Console commands and convars
Sent with `ServerCommand` on activate (and `say` for chat). Nothing in the addon backs these, so they are OK by construction; the names
are not validated offline.

| Command | Sent by | Status | Notes |
|---|---|---|---|
| `mp_respawn_on_death_t 1` | script OnActivate | OK | CONFIG.CVARS |
| `mp_respawn_on_death_ct 1` | script OnActivate | OK | CONFIG.CVARS |
| `mp_respawn_immunitytime 0` | script OnActivate | OK | CONFIG.CVARS |
| `mp_freezetime 0` | script OnActivate | OK | CONFIG.CVARS |
| `mp_roundtime 8`, `mp_timelimit 42` (50 minutes at most) | script OnActivate | OK | CONFIG.CVARS |
| `mp_buy_anywhere 0` | script OnActivate | OK | CONFIG.CVARS |
| `mp_buytime 0` | script OnActivate | OK | CONFIG.CVARS |
| `mp_death_drop_gun 0` | script OnActivate | OK | CONFIG.CVARS |
| `mp_weapons_allow_map_placed 1` | script OnActivate | OK | CONFIG.CVARS |
| `mp_free_armor 0` | script OnActivate | OK | CONFIG.CVARS |
| `mp_solid_teammates 1` | script OnActivate | OK | CONFIG.CVARS |
| `mp_give_player_c4 0` | script OnActivate | OK | CONFIG.CVARS |
| `bot_quota_mode normal` | script OnActivate | OK | takes back the bots of CS2's game modes; a number the server set with bot_quota_mode normal stays (not 10) |
| `bot_quota 0` | script OnActivate | OK | the same |
| `bot_path_require_reachable_goal 0` | script, once the first bot is there | OK in the unpacked addon | not on Valve's `workshop_cvar_whitelist.txt`: refused in an uploaded map, a server plugin must set it there |
| `say <text>` | script say() | OK | chat announcements (unlocks, roles) |
| `echo tw_evt <slot> <op> [args]` | script srvSend() | OK | lines for the server plugin WarfareMode ([SERVER_SHOP.md](SERVER_SHOP.md)). Without it: at most 3 hellos per map start and round |

## Known missing
Rows that are MISSING on purpose or until a later remaster step; `tools/check_contract.py` lets exactly these through.
- `tw_rain_tin_<tg>_1..3`: map-only: the rain relay `tw_rain` starts and stops them. 4 of the 6 the row expects: since the short front
  there are 2 dressing stations a side (`layout.SHELTER_Y`), so `tools/patch_sounds.py` makes `_1` and `_2` only. Nothing is missing.

## Names shared with the server plugin
All in [SERVER_SHOP.md](SERVER_SHOP.md); none is needed to play. Script inputs on `tw_script`: `tw_srv_on`, `tw_srv` (RunScriptInput). Mailbox: an
`info_target` named `tw_mail.<seq>.<payload>`, spawned by the plugin, so no map entity may have a name that starts with `tw_mail.`. Console word:
`tw_evt`. Item ids are only in the server's catalogue. What the two share about a shop uniform is its model
path, `models/tw/players/<slug>/<slug>.vmdl`: renaming such a model folder breaks the item until the catalogue follows.

## Bots (remaster step 4)
No new entity names: bots use the posts, the blockers, the crew seats and the aircraft above. CONFIG names the script and the map share:
- `CONFIG.BOTS.AREAS`: points inside the opened areas (CT side; T mirrors x): woods clearing (605, 3930), (1110, 3700), (1110, 4150)
  at `tools/layout.py` ground + 8 (the last two = step 5's moved woods seeds); mine galleries (on again 12 Nov 2026, the saps are
  passable crouched): tunnel landing (2120, -3296, -252) (`layout.TUN_LANDING`, `TUN_FLOOR` + 8), northern gallery (1100, -3272, -247)
  (duckboard top + 8) and the chamber edge (130, -3272, -258) (chamber floor -266 + 8). All three are on ground `tools/patch_nav.py`
  keeps (its BOT_SKIP cuts only the southern gallery). Moved geometry there needs these moved too.
- `CONFIG.BOTS.NML_*` = `tools/check_play.py` `NML_X / NML_Y / NML_ZMIN` (no man's land box), `LOBBY_Z` -1500 (the briefing room is at z -2892).
- Map: `func_nav_markup` `tw_nav_no_N` (navProperty_NavGen NONAV, vis group tw_nav), made by `tools/patch_nav.py`; the WALKABLESEED
  markup of vis group tw_nav (made by `tools/patch_bots.py`, the woods four moved by step 5) is its template. Re-running the old
  `patch_bots.py` would delete every tw_nav node, the NONAV boxes too.

## Chat commands (script, not checked by the tool)
`!infantry` / `!rifle`, `!mortar` / `!artillery`, `!air` / `!pilot`, `!roles`, `!swap` (also SHIFT+E), `!pos`, `!random`. There is no chat command for looks: the server shop is the only place that changes them. A leading `/` works like `!`. Rifleman <-> mortar crew swap at once in the same life (`50_roles.js` swapGround, `CONFIG.ROLE_SWAP`); to or from the air waits for a death.
