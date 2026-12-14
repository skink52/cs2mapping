# mg_mario_party

> **Committed untested, 14 Dec 2026** (skink52: commit now, test the next time this port is worked on). Check in game before building on it: Bullet Bill facing (17 turned), the two decor Bills, the climb lasers on `laser_mover` (see "Test in game" below).

| | |
|---|---|
| Status | Published, fixes on 17 Oct 2026 not yet republished |
| Workshop | [mg_mario_party](https://steamcommunity.com/sharedfiles/filedetails/?id=3818267169) |
| Imported | 2026-10-11 |
| Map last changed | 2026-10-28 |
| How | manual (Valve importer + post_import_cleanup.py), hand fixes and scripts; follow-up fixes with the pipeline tools on 17 Oct |

Mario-themed multigame lobby with 20+ minigames (Mario Says, Hexagon Heat, Platform Peril, Obstacle, Speed SMGs, Thwomp Falls, Sniper Thwomps, Block Fort, Chain Chomp, Knife Arena, MVP, pirate/floating islands, gun games...). Almost every CS:GO I/O trick in it needed a cs_script replacement.

## History

- 2026-11-09: **ranged music resumes when you come back** (28_slowly_slowly_converted): CS2 stopped a non-looping sound for good once the listener was out of range. `voice_culling_threshold = -1.0` keeps it playing silently (`tools/rangedmusic.py`). vsndevts compiled, backup `soundevents_addon.vsndevts.bak_20261109`; not yet heard in game or uploaded.
- 2026-10-11: soundevents built from the map's 46 sounds. Every ambient_generic became a point_soundevent, with `PlaySound` → `StartSound` (`StopSound` stays).
- 2026-10-11/13: ported with the manual flow. `mario_io.js` replaced the `!activator AddOutput targetname` filters, player alpha/colour, player_speedmod, trigger_gravity, retargetable teleporters (`AddOutput target`), game_round_end, the Block Fort random spawn sorter, the Chain Chomp's 16 phys_thrusters (the script glides Dog_box), the spawn-box mushroom power-up and the spawn strip. `overlays.js` + Panorama replaced 25 env_screenoverlays. `teleports.js` replaced SetRemoteDestination for the MVP game. `changemodel.js` and `mvp_health_increase.js` are ports of the map's VScripts.
- 2026-10-12: filter audit (warnings about missing filter targets are names the script gives players, such as `predator` and `marine`). A new `part1_spawn` destination for the five part1 teleports, which pointed at one that never existed. Dead Mario Kart teleports removed. Moondome with `sky_pipeplaza`.
- 2026-10-12: math_counter → logic_case now goes through the script (`COUNTER_TO_CASE`), because CS2 passes the counter value as a float ("5.000000") and the whole-number cases never fired. The hooks are re-made every round, since map entities respawn.
- 2026-10-12: the mushroom grab is done by script within 36 units: CS2 stops players at the physbox surface, so the trigger that stuck out 2 units couldn't be reached. Octodad rebuilt on the Phoenix agent (73 bones; the old model had no CS2 skeleton or animgraph, so held weapons were huge). The between-rounds strip moved into the script. Aztec grass/rock blend material. First vis hints (High around the moondome areas).
- 2026-10-13 (`fix_games.py`): chain chomp (frozen physics, the script glides `Dog_box`: chase 280, wander 220); pirate climb `bolder_timer` 0.5 → 1.0 s; Block Fort hands out one of 16 random spawns per team from script (the teleporter only checks players as they enter); Octodad got tm_phoenix's 14 ragdoll joints. Medium arena hints gave 1,451,170 regions and 663 s of clustering, so the arena hints became Low with one Lowest over the void.
- 2026-10-17 (reported in game, compared with the CS:GO v3_5 version): flag cloth was white (the import dropped the neon textures from `a_flag/green.vmat` and `mario/red.vmat`); A/B button fronts were black (letter textures now alpha-tested); entity lighting didn't match the world (no light probe volumes: one `env_combined_light_probe_volume` per moondome room, 32 total); no fire on torches (40 `info_particle_system` with `particles/burning_fx/env_fire_tiny.vpcf`); lava added under Mario Says, Hexagon Heat and both pits of Obstacle's last level (new `mario_cs2/lava_glow.vmat`); water in the 5 pits of Obstacle's sand level; Platform Peril's moving laser hurt trigger got a visible magenta beam (`laser_door1_beam`, parented to `laser_door1`); wall-jump arrow decal translucent; Speed SMGs ran about 8% slow (friction, and CS:GO's speedmod scaled the held weapon's speed); weapon triggers handed out duplicate guns (CS2 `game_player_equip` gives duplicates); 13 thwomps silent (sound only in func_door keys); bullet bills fell out of the cannons (CS2 trigger_push doesn't throw the prop).
- 2026-10-17: vis compile took 103 s to voxelise (19.2M nodes) plus 62 s outside detection. The 64 sky shells (moondome + tools/skybox per room) were set to Exclude from Vis, since every room is sealed by its own nodraw hull, and the 32 Low vis hints (all copies of the map-wide box) were made one per room.
- 2026-10-17, rebuilt from the command line (29.3 min, OK): voxelize 23 s / 3,641,409 nodes (was 103 s / 19,173,961), outside detection 27 s (was 62 s). The vis stage as a whole still took 27 min: 117 s of clustering, 416 s merging cluster lists, 444 s of line-of-sight rays and 560 s merging 12,963 clusters down to 4,096.
- 2026-10-28: `stage_d.py lightbright` (the goldeneye lighting fix): 349 of 376 lights rebuilt from the CS:GO `_light` values. 195 were at brightness 0 (importer nan, zeroed by a Hammer save) and the rest about half as bright as they should be. No VMF on the PC, so the light entities were taken straight from the entity lump of `mg_mario_party_v3_1.bsp` into a light-only VMF. Backup: `maps\mg_mario_party.vmap.bak_before_lightbright_2026-10-28`. Needs a rebuild.
- 2026-11-03: **z-fight fix undone where it was wrong** (skink52 spotted it): the 2 Nov polish had hidden 107 and moved 0 faces (switched and moving minigame brushes) that only overlap a switched, moving, breakable or undrawn entity, or sit behind a see-through face. Restored from the pre-polish backup; zfight.py now leaves those alone. Needs a lighting build.

- 2026-11-04: **map crashed on load** (launched from Hammer, dead right after `execing maps/mg_mario_party.cfg`; every dump at the same `server.dll` null-vtable call during entity spawn). First lead was wrong: the seven bullet-cannon `trigger_push` entities had `speed 9999999999` (int32 overflow, the console's last line), clamped to 1500 (`mario_io.js` fires the bullets anyway) and still crashing after an entity build. The dump's stack held `item_assaultsuit` and `PlayerEquip`: the armour-only equip `PlayerEquip` had `item_assaultsuit` in `weapon0`, the known game_player_equip crash from goldeneye (why it loaded in October is unknown). The slot is empty and `stripperTrigger` OnStartTouch also fires `mario_io_script` `Item_PlayerEquip` (same 1 s delay), which gives the armour. `tools/mapcheck.py` now reports `overflow` and `equip_item`. Backups: `maps\mg_mario_party.vmap.bak_pushspeed_20261104`, `.bak_equipitem_20261104`. Verified loading after an entity build; still needs the lighting build from 3 Nov.
- 2026-12-13: **Bullet Bills turned 90° right** (skink52, the climb cannon's bill at 1944 -12562 371). Cause: the CS:GO `bonzaibill.mdl` faces +X only through its `@idle` sequence (root bone turned +90° yaw; the bind pose faces -Y). The CS2 import kept that in `bonzaibill_refs/anim/_idle_0.dmx`, but props show the bind pose, so every Bill pointed 90° clockwise of its CS:GO heading. `mario_io.js` never sets bullet angles (it only moves them along the cannon's push direction). Compared all 20 Bills: import prefab (11 Oct) → vmap → v3_1 BSP. Three were changed by hand in Hammer after the import (no script, commit or session did it), so they were left alone: `bullet_ka` (knife arena, yaw 0 → 90, already the right compensation) and the two lowered, laid-flat decor Bills at -6400 -8768 -115 and -6464 -8000 -115 (pitch -90 → 0). The other 17 got Rz(+90) composed onto their angles (only `angles` changed; climb 0 90 0 → 0 180 0, sky cannons ka1-ka5 0 0 0 → 0 90 0, upright decor -90 y 0 → 0 y+90 -90, tilted ones recomputed). Backup: mapbackup `20261213-121442-097306`. Entity-only build; not seen in game.
- 2026-12-13 (skink52: put the hand-edited Bills back in line with CS:GO; the climb's laser_mover shows no lasers): the two decor Bills skink52 had laid flat went back to their CS:GO places with the model fix composed in (-6447 -8741 -54 at 0 225 -90, -6362 -7974 -54 at 0 45 -90); `bullet_ka`'s hand fix (0 90 0) already equals CS:GO 0 0 0 plus the fix, so it stays. Climb lasers: the visible part was never imported. The only thing left was the `trigger_hurt` parented to `laser_mover` (12 thin boxes, 1000 damage), whose `neon/blue_smaller` faces CS:GO never drew (triggers are no-draw). No env_laser or env_beam survived the import anywhere in the map, and the climb game isn't in the v3_1 BSP, so the original beam entities can't be read. New never-solid func_brush `laser_mover_beams` parented to `laser_mover`: 12 crossed-quad beams (`tools/beams.py` mesh, 3 u, `lasers/laser_cyan.vmat`, the nearest of the map's laser colours to the trigger's neon blue) between the emitter boxes at y -12384 and -12192, one along each hurt box. The colour and width are a guess. Backup: mapbackup `20261213-122527-127422`. Entity-only build; not seen in game.

## Import report

(`post_import_cleanup.py` report in this folder)

- Textures - fully missing, no source found anywhere: 5

## Scripts

- [`scripts/changemodel.js`](scripts/changemodel.js) - port of changemodel.nut (Octodad player model, tint/glow fallback)
- [`scripts/mario_io.js`](scripts/mario_io.js) - all the I/O replacements, plus `Equip_<name>` (no duplicate weapons), `BulletFire_<push trigger>` (bullet bill cannons) and weapon-speed `Speed_<x>`
- [`scripts/mvp_health_increase.js`](scripts/mvp_health_increase.js) - port of mvp_health_increase.nut (predator 600 HP)
- [`scripts/overlays.js`](scripts/overlays.js) - env_screenoverlay replacement (custom_hud_layout `mario_overlay_layout`, panels in `panorama/`)
- [`scripts/teleports.js`](scripts/teleports.js) - trigger_teleport SetRemoteDestination replacement (MVP game)

## Open / to check

- 2026-10-27 (mock engine): `mario_io.js` `moveBullets()` moves the bullet bills with `Teleport` every tick; CS2 stops drawing props moved that way (the mushrooms were switched to `Move` for this). Switch to `Move` if the bullets are invisible in game.

- This port was made from an older version than CS:GO v3_5, so some geometry differs (Hexagon Heat, for example). The lava and sand water match v3_5's look rather than its exact brushwork. The original BSP is no longer in `C:\source1`.
- Flag colours are red/green (the original materials). v3_5 has black flags, so check which is wanted.
- Torch fire positions were estimated from the nearby lights.
- Bullet speed is `BULLET_SPEED = 1500` in `mario_io.js`.
- Moondome doesn't fully block the other arenas: small parts of them show from odd positions (reported 13 Oct).
- The motes game prints "t's win" but doesn't end the round (reported 12 Oct).
- Vis still takes 27 min. Switching the 32 room hints from Low to Lower (`hintType` 8) should start with fewer clusters.
- Test in game: Bullet Bill facing (17 turned 13 Dec; the two decor Bills near -6400 -8400 back at their CS:GO places; climb laser beams on laser_mover: colour, and that they move with it), thwomp sounds, bullet bills, Speed SMGs, lava and water, entity lighting.
