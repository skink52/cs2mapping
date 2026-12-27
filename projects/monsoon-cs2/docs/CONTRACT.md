# mg_monsoon contract: names the map generator, the script, the HUD and the tests must agree on

Single source for entity names, model paths and files. Change it here first, then both sides. `tg` = `t` | `ct`.
Teams: T = 2, CT = 3. Coordinates/POIs come from `tools/layout.py` (`out/layout.json` for the script build).

## Files
- Script: `src/NN_*.js` joined by `tools/build_script.mjs` -> `out/addon/maps/scripts/mg_monsoon.js` (one import line from
  `cs_script/point_script`). Config data baked in: `const LAYOUT = <out/layout.json>`, `const HUDDATA = <out/hud.json>`.
- Tests: `test/mock.mjs [players] [seconds]` (real script on a stub engine, reads `out/entities.json`, HUD xml/css), `test/tsconfig.json`.
- HUD: `tools/mv_hud.py <addon>` -> `panorama/layout/custom_game/mg_monsoon.xml`, `panorama/styles/custom_game/mg_monsoon.css`,
  images `panorama/images/custom_game/mv/`, and `out/hud.json` (panel ids, step counts). Panel ids start `mv_`.
- Sounds: `tools/sounds.py <addon> <template vsndevts>` -> `sounds/mv/*.wav`, events `mv.*` merged into `soundevents/soundevents_addon.vsndevts`.
- Map: `tools/make_map.py` (stages in `mv_terrain.py`, `mv_places.py`, `mv_entities.py`); models `models/mv/<name>/<name>.vmdl`.
- US helicopter: the CC-BY Apache, copied to `models/vehicles/apache/apache.vmdl` (anims `idle`, `spin_slow`, `spin`, played with
  `SetAnimationLooping` + `SetIdleAnimationLooping` and spooled with `SetPlaybackRate`: CS2's prop_dynamic has no `SetAnimation`; origin on
  the ground under the mast; nose direction and scale recorded in `out/apache.json` by `tools/apache_setup.py`).
- Weapons (batch G, docs/WEAPONS.md): `tools/mv_weapons.py <addon>` -> `scripts/weapons.vdata` (the stock decompile with era stats; a
  class's `m_szWorldModel` only when its remodel is in the addon) and `out/weapons.json`. Remodels: `models/weapons/mv/<name>/<name>.vmdl`
  (+ `_mag.vmdl`, compiled on its own) and `materials/models/weapons/mv/<name>/`, built by `tools/weapons/build_weapon.py` from
  `tools/weapons_mv/<name>.json` (`m1911` -> `weapon_hkp2000`, `m14` -> `weapon_scar20`, `m21` -> `weapon_g3sg1`); the M21's scope uses
  `materials/models/weapons/ww1/scope/{scope,brass,glass}.vmat`. Script classes per kit and side: CONFIG.KITS / PISTOL (one class = one model).
- Flag pole: `models/mv/flag_pole/flag_pole.vmdl` = p_jungle.py's pole with skins (0 neutral, 1 T, 2 CT), re-rigged by
  `tools/mv_flag_anim.py` (run after p_jungle.py): 21 looping animations `flag_00` (cloth at the foot) ..
  `flag_20` (at the top), archetype `animated_model`. Since playtest 10 each is a 5 s loop of the waving cloth (tools/mv_cloth.py), not one still frame; the names and the script are unchanged.
  26 Dec: the same tool also writes `flag_pole_mast.vmdl` (no cloth, static) and `flag_pole_cloth.vmdl` (the cloth, one 5 s loop `fly`, origin at its middle, 345 u over the pole's foot when hoisted).

## Entities (targetnames)
| Name | Class | Notes |
|---|---|---|
| `mv_script`, `mv_hud`, `mv_params` | point_script, custom_hud_layout, info_map_parameters | lobby. The layout has copies `mv_hud_2` .. `mv_hud_32` (22 Dec, `CONFIG.HUD_COPIES`), all on the same xml |
| (a guest, optional) | a named prop_dynamic with a point_script of its own | not ours: it calls `RunScriptInput guest_hurt` on `mv_script` (docs/SCRIPT.md "The map's guest") |
| `mv_spawn_<tg>_1..16` | info_teleport_destination | base deploy points |
| `mv_flag_<a..e>` | info_target at the flag pole base | + `mv_flagspawn_<a..e>_1..8` info_teleport_destination |
| `mv_flagpole_<a..e>` | prop_dynamic `flag_pole` | Skin 0 neutral, 1 T, 2 CT (script fires `Skin`); the cloth's height: script fires `SetAnimationLooping` / `SetIdleAnimationLooping` `flag_00..20`. Optional map key `IdleAnim flag_00`. Since 26 Dec on `flag_pole_mast`, with: |
| `mv_flagcloth_<a..e>` | prop_dynamic `flag_pole_cloth` | not solid, `IdleAnim fly` looping, placed at the foot (pole z + 89), same yaw. The script moves it (89..345 over the pole's origin) and fires `Skin`, nothing else. Absent: the poses above. `MV_FLAG_CLOTH=0`: not placed |
| `mv_flag_snd_<a..e>` | point_soundevent `mv.capture` at the pole | script fires `StartSound` on capture |
| `mv_snd_cap_us`, `mv_snd_cap_pavn`, `mv_snd_round_prep`, `mv_snd_round_go_us`, `mv_snd_round_go_pavn`, `mv_snd_last_tickets`, `mv_snd_win_us`, `mv_snd_win_pavn`, `mv_snd_flag_lost` | point_soundevent in the lobby, events `mv.<same suffix>` | overhaul 1 team calls: script `sting(event)` fires `StartSound` on `mv_snd_<event>` (or an `_a`/`_b` pair); a missing emitter is skipped. `mv_snd_flag_lost` placed in the fix pass (16 Dec; the `mv.flag_lost` event already existed) |
| `mv_kit_<tg>` and `mv_kit_<a..e>` | info_target at each arms rack / flag supply crate | kit station (E within 80 u: next kit; HOLD E: the armory card, then E steps and HOLD E buys: only on a server with an armory) |
| `mv_heli_<tg>_1..2` (two pads a side since 22 Dec, PT9) | prop_dynamic (`model_archetype ""`; the Apache's map key should be `IdleAnim idle`, not CS:GO's `DefaultAnim`) | CT: Apache x2. T: Mi-8 gunship x2 (`tools/mv_models.py`: converted `ext/hip/hip_upper`; our `heli_hip_gun` when the conversions are absent or `MV_OURS` names `mi8`). 1 is the live one, 2 the reserve |
| `mv_rotor_t_1..2`, `mv_tail_t_1..2` | prop_dynamic `ext/hip/hip_rotor`, `ext/hip/hip_tail` (fallback `rotor_hip`, `tailrotor_hip`) | T only (the Apache animates its own rotors); placed on the hubs from the model table |
| `mv_pad_<tg>_1..2` | info_target | pad centre on the ground (park pose: pad yaw from layout) |
| `mv_heli_eng_<tg>_N`, `mv_heli_gun_<tg>_N`, `mv_heli_gun2_<tg>_N`, `mv_heli_rkt_<tg>_N` | point_soundevent | `mv.heli_rotor` loop, `mv.heli_gun`, `mv.rocket_launch` (overhaul 1; used only when the set below is missing) |
| `mv_heli_<t\|ct>_snd_<role>` (overhaul 2) | point_soundevent, one set per side, and a second set `mv_heli_<t\|ct>_2_snd_<role>` for the second helicopter | 19 roles: rotor, cockpit, start, spool, stop, lowrpm, overtq, gun_a..c, door_a..c, rkt_a..b, msl, msl_b, seek, lock. The script binds each to the live hull with `SetSourceEntity` and fires `StartSound` / `StopSound`; events per role in [HELI_SIM.md](HELI_SIM.md) "Sound" (`tools/mv_entities.py` `HELI_SND`). Optional: a missing one is skipped |
| `mv_heli_smoke_<tg>_N`, `mv_heli_dust_<tg>_N` | info_particle_system | damage smoke (parented by script Move), ground dust |
| `mv_wreck_<tg>_1..2` | prop_dynamic `ext/heli_wreck/heli_wreck_dyn` for both sides (fallback `wreck_hip` / `wreck_huey`) | parked at PARK_Z until a crash; put down at nose yaw + `models.wreck.yaw` |
| `mv_gun_<tg>_1..K` | prop_dynamic carriage: CT `howitzer_m102` with `MV_OURS=m2,howitzer`, else `ext/m101`, K=2; T `rocket_tripod` K=3 | yawed by script |
| `mv_tube_<tg>_1..K` | prop_dynamic elevating part: `howitzer_m102_gun` or `ext/m101_gun`, as the carriage / `rocket_rail` | origin = trunnion (`models.howitzer.trunnion` / `models.rocket.trunnion` on the carriage) |
| `mv_round_t_1..K` | prop_dynamic `rocket_122` | shown on the rail when loaded, flies as the projectile |
| `mv_rack_<tg>_1..K` | info_target | ammo pick-up station per gun; `mv_gunseat_<tg>_1..K` (info_teleport_destination) is the seat at its sight |
| `mv_board_<tg>` | info_target at the plotting table | set dressing since overhaul 4 (players sit at `mv_gunseat_*`); `mv_boardseat_<tg>_1..K` info_teleport_destination |
| `mv_gun_snd_<tg>_N`, `mv_gun_fx_<tg>_N` | point_soundevent `mv.howitzer_fire` / `mv.rocket_fire`, info_particle_system | |
| `mv_mount_1..M` (M = 10 since overhaul 2: 9 and 10 are the mirrored free guns, a DShK at flag A and an M2 on the north bank at B) | prop_dynamic gun part (our `m2_gun` on `m63_mount` by default, `ext/dshk_gun` on `ext/dshk_tripod`, `quad50_gun` on `quad50_mount`; the stands are prop_static; `MV_OURS` picks) | pivot = pintle; + `mv_mountseat_N` info_teleport_destination behind it, `mv_mount_snd_N` |
| `mv_mountinfo_N` | info_target | key `message` = `"<kind>:<team>"` kind m2/dshk/quad50/zpu4, team t/ct/any |
| `mv_dgun_<t\|ct>_<n>` | prop_dynamic, optional | the airframe's gun as a part of its own (Mi-8 door PK `ext/hip/hip_doorgun`, AH-64 chin M230 `vehicles/apache/apache_chingun`; bore +x, origin on the pivot), made and placed by `tools/heli_guns.py`; the script holds it on the hull and turns it (`src/09_cfg_guns.js` `GUN.PART`). Missing: the gun stands still, as before |
| pools `mv_boom_fx_1..16`, `mv_dirt_fx_1..16`, `mv_boom_snd_1..16`, `mv_whistle_snd_1..16`, `mv_shake_1..16` | particles / soundevents / env_shake | impacts |
| `mv_tracer_1..24`, `mv_rocket_1..16`, `mv_marker_1..10`, `mv_smoke_fx_1..6`, `mv_pip_<slot 0..63>` not used: `mv_pip_1..12` | prop_dynamic fx models / particle | parked at PARK_Z |
| pools `mv_cfx_<what>_1..N` (22 Dec, `tools/mv_combatfx.py` `POOLS`, all optional) | particles: `dust` 8, `dirt` 8, `splash` 5, `leaves` 6, `smoke` 6, `column` 3, `cough` 4, `fire` 4, `wfire` 4; point_soundevent: `snd_far` 4, `snd_debris` 6, `snd_ring` 3, `snd_crack` 8; env_shake: `shake_s` 6, `shake_f` 4; prop_dynamic `fx/mv_crater` `crater` 32, `fx/mv_muzzle` `flash` 6 and `bflash` 3, `fx/mv_flare_<tg>` `flare_<tg>` 1 each | combat effects, `src/45_combatfx.js`. Numbered from 1 without gaps: the script counts them at round start. Particles start inactive, props non-solid and parked |
| `mv_shell_1..12` | prop_dynamic `shell_105` | visible falling shell |
| `mv_chute_1..10`, `mv_chute_snd_1..10` (23 Dec, optional) | prop_dynamic `chute_canopy` (tools/p_chute.py) / point_soundevent `mv.chute_open` | the helicopter passengers' parachutes, parked at PARK_Z |
| `mv_radar_1..40` (24 Dec, optional) | radar_element (element_type 2, element_color 5, team_filter 3: observers never see them) | the recon run's marks on the radar (src/36_recon.js); the script shows each to one side and hides it again. Missing: made with Entities.Spawn |
| `mv_recon_1..2`, `mv_recon_snd_1..2` (24 Dec, optional; 1 = T, 2 = CT) | prop_dynamic `recon_plane` (tools/p_recon.py) / point_soundevent `mv.recon_plane` (loop) | the recon aircraft, parked at PARK_Z |
| `mv_medbox_model` (24 Dec, optional) | prop_dynamic `med_box` (tools/p_recon.py), parked, never moved | proves that this map has the health box's model (and precaches it); the boxes are spawned. Missing: the medi-shot model stands in |
| `mv_cache_1..N` (N <= 64, `CONFIG.CACHE_PROPS`, since overhaul 2) | prop_dynamic | one per model the script SetModels: the crash hulks, rocket, shell, then the paths in `out/cache_models.json` (29 since 22 Dec: class skins and shop looks; overhaul 2: the four uniforms `models/player/gmod/{nva_soldier,vietcong_soldier,soldier2_woodland,us}` and the stock CT sniper agents `agents/models/ctm_st6/ctm_st6_variantn`, `agents/models/ctm_diver/ctm_diver_variantc`: 10 props). The skins (`CONFIG.SKINS`) use only models one of these props holds; the script reads each prop's model name |
| `mv_ambience` | point_soundevent `mv.amb.valley` startOnSpawn | |
| `mv_tunnel_<1..6>` | info_teleport_destination | tunnel portals (bot leash targets). 1..4 the T network (4 = the village mouth since overhaul 2), 5..6 the CT sap (5 firebase, 6 crash-site terrace); layout.json `tunnel_systems` |
| `mv_rope_1` | prop_dynamic `checkpoint_rope` (playtest 10) | the pull rope on the bridge checkpoint's barrier: idle anim `idle`; the script plays `push_a` / `push_b` with SetAnimationNotLooping when a man passes (47_wire.js). Where: layout.json `wire.ropes` |
| `mv_baseflag_t`, `mv_baseflag_ct` | prop_dynamic `flag_pole`, skin t / ct, idle anim `flag_20` (playtest 10) | each base's own flag; the script does not touch them |
| `mv_aid_<a..e>`, `mv_aid_<a..e>_use` (overhaul 2) | prop_dynamic medi-shot marker on the aid crate lid (non-solid); info_target at the pickup spot | the script reads layout.json `aid` = `{l: {pos, yaw, prompt, r: 80}}`, not the names: walk within 80 u of the crate or the prompt spot of a flag your side holds |
| `mv_nav_*` | func_nav_markup | WALKABLESEED at bases/flags/roads (`mv_nav_seed_N`), NONAV over slopes, karst, deep river (`mv_nav_no_N`) |
| `mv_rain_1..7`, `mv_lightning` (+ `_flash`) | logic_relay + info_particle_system `mv_rain_N_0_0`; logic_timer + env_fade | rain over the flags and bases (FireUser1 / FireUser2 = start / stop), faint lightning flash |

layout.json (from `layout.export`, written by make_map to `out/layout.json`) also carries: `terrain` = `{x0, y0, cell, nx, ny, z[]}` (128-u ground
heights, `z[j * nx + i]` at `(x0 + i * cell, y0 + j * cell)`), `mountinfo` = `{"N": {n, kind, team, x, y, z, yaw}}` matching `mv_mount_N`
(the same entries as the list `mounts`), `tunnels`, `tunnel_systems` (overhaul 2: `[{name, team, portals}]`), `aid` (overhaul 2, above), `bridge` (`deck_z`: flag B stands on the deck), and `models` (from
`tools/mv_models.py`, the one table that says which model stands for what): `hip`, `hip_gun`, `apache` = `{variant, model, nose_yaw,
rotor_r, hub, tail_hub?, seats[{kind, off}], exits[], pods[], gun{muzzle, cam, yaw, cone, up, down}}` in the nose frame; `howitzer`,
`rocket` = `{trunnion, muzzle, rest_pitch}`; `m2`, `dshk`, `quad50` = `{pintle, muzzle, seat_back}`; `wreck` = `{t, ct, yaw}`;
`pads` = `{t: [model name per pad], ct: [...]}`. The script overwrites its CONFIG defaults with these.

## Models
`tools/mv_models.py` picks, per logical name, the converted GMod Workshop model under `models/mv/ext/` when its `.vmdl` is in the addon
and our procedural prop otherwise (`MV_NO_EXT=1` forces the procedural set, e.g. for a Steam Workshop build: docs/ASSETS.md, licence).
`check_world.py` check 7 fails when any entity names a model that is neither under `out/addon` nor in the pak01 index.
Overhaul 1 adds `models/mv/zone_stake/zone_stake.vmdl` (unnamed prop_static capture-edge stakes at FLAG_R 350: A 22, B 10, C 5, D 2, E 17 of 24) and `models/mv/ext/rs_elephant_grass/rs_elephant_grass_t17.vmdl` / `_t21.vmdl`
(pre-scaled tall elephant grass, placed at a uniform scale so it instances).

## Seats
- Apache: pilot (flies, rockets ATTACK), gunner (chin 30 mm, own aim), 2 wing riders (hang on the stub wings): switched off since 26 Dec, `CONFIG.HELI.RIDERS`).
- Hip gunship: pilot (rockets, A-12.7 nose gun on MOUSE2), 1 door gunner, 2 riders. Hip slick (on no pad since 22 Dec): pilot (fixed nose gun), 1 door gunner (PK, left door), 4 riders. The Apache pilot also fires the chin gun (MOUSE2) while the gunner seat is empty.
- Seat offsets come from `layout.json` `models` (model space, nose frame); the script CONFIG holds the same numbers as defaults.

## Roles and chat
`!help` `!commands` `!controls` `!infantry` `!artillery` `!air` `!pilot` `!class [<name>]` `!rifle` `!mg` `!smg` `!medic` `!marksman` (`!m14` `!sks`) `!sniper` `!crate`
`!armory [<id>]` (`!buy <id>`, `!armoury`, `!upgrades`) `!req` `!roles` `!swap` `!spawn <a-e|base|heli>` `!pos` `!looks`
(`!` only, `/` is not read; one line each in docs/SCRIPT.md). Upgrade ids: `rifle` `awp` `pilot` `smoke` `fire` `frag` (aliases in CONFIG.UNLOCK_ALIAS; `!smoke` `!fire` `!frag` `!nades` belong to the server plugin, the script leaves them alone); without the server's economy every one of
these words answers "NO ARMORY HERE" (the pilot seat: "PILOT: CAPTURE A FLAG").
Bots (the server's; the map adds none): infantry by default; when a team has fewer than `CONFIG.AI.MIN_HUMANS_FOR_ROLES` humans the script assigns bots to fly
(AI pilot), gun (AI door/mount gunner) and crew the batteries (AI crew). Bots never take a seat a human asks for.

## Class keys and deeds the server's plugin reads (add only)
Class keys (`skinKey()` in lower case; kills, class limits `l1`, shop items `Keys`): `rifleman` `support` `sniper` `artillery` `pilot`, and since 24 Dec 2026 `medic`.
Deeds (`earn` / `ev`): as in SCRIPT.md "Server credits", and since 24 Dec `heal` / `heal`. What a WarfareMode of today does with them: a kill as `medic` is counted under that word; `heal` is worth 0 until
`Rates` and `credits.json` name it; shop items worn by "every class" and items with a `medic` key need the key in the plugin's profile for Monsoon. The health box asks with the ammo crate's own lines
(`crate`, `crategone`), so it needs nothing. The recon run's assists are the old `fo` / `spotter`.

## Sound events
`mv.heli_rotor` (loop), `mv.heli_turbine` (loop), `mv.heli_gun`, `mv.rocket_launch`, `mv.rocket_fly`, `mv.howitzer_fire`,
`mv.rocket_fire`, `mv.shell_whistle`, `mv.shell_impact`, `mv.cfx_far`, `mv.cfx_debris`, `mv.cfx_ring`, `mv.cfx_crack` (22 Dec, combat effects), `mv.mount_gun` (overhaul 2: a heavy 12.7 mm round, 4 variants, layered from CS:GO recordings; CS2's own M249 report when the CS:GO VPK is absent, one per
round), `mv.capture`, `mv.flag_lost`, `mv.radio_blip`, `mv.recon_plane` (loop, 24 Dec),
`mv.heli_*` (overhaul 2 helicopter rotor / cockpit / turbine / warning / gun / rocket / missile events: [SOUNDS.md](SOUNDS.md), [HELI_SIM.md](HELI_SIM.md) "Sound"),
`mv.cap_us`, `mv.cap_pavn`, `mv.round_prep`, `mv.round_go_us`, `mv.round_go_pavn`, `mv.last_tickets`, `mv.win_us`, `mv.win_pavn` (overhaul 1 team calls: US bugle / snare, PAVN reed horn / gong / trong),
`mv.amb.valley` (soundscape parent: cicadas, birds, river, distant guns, thunder).
