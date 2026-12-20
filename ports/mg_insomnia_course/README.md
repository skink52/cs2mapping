# mg_insomnia_course

| | |
|---|---|
| Status | Published (27 Oct 2026) |
| Workshop | [3826811170](https://steamcommunity.com/sharedfiles/filedetails/?id=3826811170) |
| Original | mg_insomnia_course__v3 by Charon (from Briar's CS:GO minigames folder) |
| Imported | 2026-10-24 |
| Map last changed | 2026-10-24 |
| How | cs2port pipeline, run unattended (run_import_then_build.bat) |

## History

- 2026-10-25: 3 loading-screen images added (`panorama/images/map_icons/screenshots`), compile with `run_build.bat "assets mg_insomnia_course"`.
- 2026-10-24: stages A–C. Indoor map (sky_dust env_sky but no sky brushes; the sky_dust panorama was copied from mg_egypt_course). 6 displacements the importer dropped rebuilt with `disprestore.py` (4 rockwall006a, 1 blend_dirt_concrete_07_aztec, 1 cs_italy/black). Second pass the same day: the 6 kill lasers got `trigger_hurt` boxes along them (`laserhurt.py`, damage 42069, always on) because skink52 wants damaging lasers recreated even when the original had no trigger_hurt; 7 stock CS:GO materials rebuilt from the extracted CS:GO content (`<CS2>\csgo`), dev_water3/4 → nuke_water. Backups: `prefabs+backups\mg_insomnia_course_imported_2026-10-24.vmap`.
- 2026-11-03: **respawn window** (`respawnwindow.py`, skink52): players who die before the spawn AFK killer `spawnKill` switches on (60 s) respawn; `port_respawn_window` turns `mp_respawn_on_death_t/ct` off 55 s in. Needs a build.
- 2026-11-03: **music** (`coursemusic.py`): the map had none. Eight songs shuffled from round start, the next when one ends: ba_jail_skylight's four (skink52's favourites) and Nightcall (Kavinsky), Fate Don't Know You (Desi Valentine), jb_lightsout's disco3, jb_seaside's disco3. Each is named after the map it came from (`sounds/port_music/`), since several maps call different songs disco1-3.
- 2026-11-03: **z-fight fix undone where it was wrong** (skink52 spotted it): the 2 Nov polish had hidden 4 and moved 0 faces that only overlap a switched, moving, breakable or undrawn entity, or sit behind a see-through face. Restored from the pre-polish backup; zfight.py now leaves those alone. Needs a lighting build.
- 2026-11-08: **music heard everywhere without console spam** (skink52: "like hellmatch"): the 8 `port_music.*` events had been changed by hand (4 Nov) to plain `csgo_music`, which spams "CSosOperatorConvar … Unable to acquire convar value: snd_musicvolume_rush…". Now Hellmatch's form: `csgo_music` + `volume_convar = "snd_menumusic_volume"` + `vsnd_files` (follows the Main Menu Music slider; silent if it is at 0). `soundevents_addon.vsndevts` compiled; backup `.bak_hellmusic_20261108`. Needs a VPK/Workshop update; not checked in game.
- 2026-12-20: **dust smoke** (`stage_d.py smoke`): the 3 func_dustmotes as info_particle_system playing generated particles (particles/port_smoke/, puff texture materials/port_smoke/puff.vtex); 1 orphaned element pruned. Entities 1142 -> 1145, no named entity or connection lost. Applied to the vmap, not compiled yet: Untested; next compile with `entities mg_insomnia_course`.

## What the cleanup did

- collapsed 6 prefabs; 3 dropped outputs restored (SetDamageFilter on trigger_multiples)
- 3 trigger_push (260/350/500) → script push zones; 2 trigger_gravity (0.2, 0.3) → script gravity zones
- point_servercommand + logic_auto (mp_freezetime 0, mp_roundtime 600); only T spawns (28) so a knife equip was added
- 6 env_laser → func_brush beams (white), plus trigger_hurts (second pass)
- visfit (24-unit voxels): 82 Low, 86 Lower, 1 Lowest; 21 of 208 lights made Stationary across 18 compartments, 2 new light_omni2 in unlit spawn/teleport rooms
- radar (400 floor faces) + `resource/overviews/mg_insomnia_course.txt`; loading text "Original map by Charon / Ported to CS2 by skink52"

## Open / to check

- 4 compartments only partly covered by stationary light (overlap cap): check weapons are lit
- model models/props_furniture/piano.mdl failed to import (1 prop missing)
- ambient_generic `sounds/evens - tell` is a stock CS:GO sound not in the addon (CS:GO VPK chunks not available)
- vis: if anything pops where players stand, change the nearest Lower hint to Low

## Scripts

- [`scripts/mg_insomnia_course_io.js`](scripts/mg_insomnia_course_io.js) (push zones, gravity zones)
