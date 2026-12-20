# mg_color_dev

| | |
|---|---|
| Status | Published |
| Workshop | [mg_color_dev](https://steamcommunity.com/sharedfiles/filedetails/?id=3820639006) |
| Imported | 2026-10-16 |
| Map last changed | 2026-10-16 |
| How | cs2port pipeline (stages A-D) |

## History

- 2026-10-16: the first pipeline map. Stage C restored 5 outputs, moved game_score and player_speedmod into the script, made 4 songs into soundevents and rebuilt the sky. 10 of 41 lights became stationary, and 25 beams (17 env_beam, 8 env_laser) became func_brush. Its first command-line build failed on the new laser materials, which led to the assets-first build step. Published as 3820639006.
- 2026-11-03: **respawn window** (`respawnwindow.py`, skink52): players who die before the spawn AFK killer `killer` switches on (60 s) respawn; `port_respawn_window` turns `mp_respawn_on_death_t/ct` off 55 s in. Needs a build.
- 2026-12-20: **laser hurt, spotlight cones, dust smoke** (`laserhurt.py`, then `stage_d.py spotbeam,smoke`): 1 trigger_hurt `laserhurt_1` (damage 90000000) along the env_beam at 3353 -2020 815, which did damage in CS:GO and was only visual in CS2; the 79 point_spotlight beams the importer dropped rebuilt as never-solid func_brush cones (materials in materials/spotlights/), 9 new; the 7 func_dustmotes as info_particle_system playing generated particles (particles/port_smoke/, puff texture materials/port_smoke/puff.vtex); 5 orphaned elements pruned. Entities 409 -> 496, no named entity or connection lost. The older laser TO CHECK line stays in the cleanup log (laserhurt does not write the log). The VMF the passes read was rebuilt from the BSP entity lump (`bsp2vmf_lite.py --entities-only`). Applied to the vmap, not compiled yet: Untested; next compile with `entities mg_color_dev`.

## What the cleanup did

(from the cleanup log in this folder)

- collapsed 6 prefabs into the map, world offsets kept: mg_color_dev_gameplay.vmap (308 nodes, 308 entities), mg_color_dev_environment_prefab.vmap (354 nodes, 67 entities), mg_color_dev_lighting_prefab.vmap (2 nodes, 2 entities), mg_color_dev_cubemaps_prefab....
- outputs restored that the importer dropped: 5 (e.g. weapon_hegrenade he1 -> l1.LightOff(); weapon_hegrenade he4 -> l4.LightOff(); trigger_multiple speed -> !activator.AddOutput(targetname speed); logic_case 1erlvl -> tri_once4.Enable(); logic_case 1erlvl ->...
- removed 2 game_score (not in CS2); 2 ApplyScore -> script Score_n
- removed 1 player_speedmod (dead in CS2); 1 ModifySpeed outputs -> script Speed_n (speeds [1.2])
- env_sky materials/skybox/sky_dust.vmat: rebuilt from the six CS:GO faces
- visibility hints: lowest 1 (whole map incl. void), low 15 (cells with geometry), medium 1 (densest cells only)
- 8 env_laser + 17 env_beam (CS2 cannot spawn them) -> 25 never-solid func_brush beams between their end points (mutual laser pairs drawn once), coloured self-illuminated laser materials materials/lasers/laser_<rgb>.vmat; 0 TurnOn/TurnOff/Toggle -> Enable/Dis...
- stationary lights: 10 of 41 lights switched Static -> Stationary (directlight 3) across 10 sealed compartments, ranges trimmed so no spot is inside more than 4
- radar: rendered from geometry (340 floor faces shaded by height, walls outlined) -> panorama/images/overheadmaps/mg_color_dev_radar_psd.png + game resource/overviews/mg_color_dev.txt (pos -1727 2399, scale 6.75)

## Import report

(`post_import_cleanup.py` report in this folder)

- Textures - fully missing, no source found anywhere: 1

## Scripts

- [`scripts/mg_color_dev_io.js`](scripts/mg_color_dev_io.js) - game_score and player_speedmod replacements

## Open / to check

- 1 compartments only partly covered by stationary light (overlap cap) - check weapons are lit there
- 20 Dec 2026 cones, smoke and laser hurt: check in game after the build (cone look, smoke density/size/colour, the hurt follows the beam).
