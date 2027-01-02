# mg_antique_course

| | |
|---|---|
| Status | In progress (27 Oct 2026) |
| Original | mg_antique_course3 by ScHoOuFi |
| Imported | 2026-10-24 |
| Map last changed | 2026-10-24 |
| How | cs2port pipeline, run unattended (run_import_then_build.bat) |

## History

- 2026-12-22: **stand-in zombie model path fixed**: both prop_dynamics now use `agents/models/tm_phoenix/tm_phoenix.vmdl`; `models/characters/tm_phoenix/...` does not exist in CS2. Entities build OK (it also carries the 20 Dec laser hurts, cone and smoke). Not seen in game: check that `run_lower` still plays.
- 2026-10-24: stages A–C (147 MB BSP, 4 asset zips). Custom sky `sky_cerulean` rebuilt from the six faces embedded in the BSP and 10 sky brushes restored as moondomes. 24 dropped displacements (lb_text/toile1) rebuilt with `disprestore.py`. 22 parented env_particle_glows (on func_rotating / func_tanktrain movers) converted with `glowfix.py`; no weapon parents, so no script follow. Second pass: `trigger_hurt` boxes along the 3 distinct kill lasers l5/l7/l9 (l6/l8 are their mirror pairs), damage 1000, start off, with the beams' Enable/Disable I/O copied; `matnames.py` pointed 19 `schooufi_texture/…` refs back at the addon's `schooufi texture/…` files (the first assets run had swapped them for random stock materials); boathouse_water and ringel_waterfall → nuke_water. Backups: `prefabs+backups\mg_antique_course_imported_2026-10-24.vmap`.
- 2026-11-03: **respawn window** (`respawnwindow.py`, skink52): players who die before the spawn AFK killer `sk` switches on (45 s) respawn; `port_respawn_window` turns `mp_respawn_on_death_t/ct` off 40 s in. Needs a build.
- 2026-11-03: **z-fight fix undone where it was wrong** (skink52 spotted it): the 2 Nov polish had hidden 17 and moved 6 faces (the fait / pas fait / actif / nonactif status signs (func_brush pairs the map swaps)) that only overlap a switched, moving, breakable or undrawn entity, or sit behind a see-through face. Restored from the pre-polish backup; zfight.py now leaves those alone. Needs a lighting build.
- 2026-12-20: **laser hurts, spotlight cone, dust smoke** (`laserhurt.py`, then `stage_d.py spotbeam,smoke`): 2 trigger_hurt (`l8_hurt`, `l6_hurt`, damage 1000, start disabled) with the lasers' 4 outputs from game1 PlayerOn copied (Disable after 4 s, Enable); the 1 point_spotlight beams the importer dropped rebuilt as never-solid func_brush cones (materials in materials/spotlights/); 152 info_particle_system (the 9 unnamed env_smokestack converted in place, 143 func_dustmotes added from the VMF; 91 files in particles/port_smoke/, puff texture materials/port_smoke/puff.vtex); 8 orphaned elements pruned. Entities 1505 -> 1651, no named entity or connection lost. Applied to the vmap, not compiled yet: Untested; next compile with `entities mg_antique_course`.

## What the cleanup did

- collapsed 6 prefabs; 2 trigger_push (250) → script push zones; 1 point_servercommand → script Cmd_n; 6 game_score / 28 ApplyScore → script Score_n
- knife equip already in the map; point_servercommand + logic_auto added (mp_freezetime 0, mp_roundtime 600)
- 85 ambient_generics → 20 soundevents (the map's own mp3s, cleaned names)
- 22 env_laser → func_brush beams (3 colours), 22 TurnOn/Off → Enable/Disable; 5 beams with no usable end point removed (l14, l2, l4, la2, la4)
- visfit (16-unit voxels): 15 Low, 3 Lower, 1 Lowest, all 10 sky shells kept; 6 of 138 lights made Stationary (6 compartments), 2 open to sky
- radar (569 floor faces); loading text "Original map by ScHoOuFi / Ported to CS2 by skink52"

## Open / to check

- `game_ui` game1 is dead in CS2 (needs a script, like the jail maps' vehicles) — not converted
- point_viewcontrol cam1: check it still works
- the map had a CS:GO 3D skybox (sky_camera at 450 -3523 144, scale 64): its geometry is now in the main map, CS2 ignores sky_camera — move to a skybox map or delete
- 10 looping ambient_generics use mp3s with no cue points, so they play once
- 3 stock CS:GO ambient sounds not in the addon (ambience_base, cs_metalscrapeverb04, water_streamloop3)
- models missing: models/player/slow/zombie_package/slow_1 (failed to import, x2)
- 1 VMF entity with outputs couldn't be matched 1:1
- CS:GO info_particle_system "toy*" effects use CS:GO particles that don't exist in CS2
- Laser l10 got no hurt of its own: laserhurt counts it as covered because it touches the secr1 hurt box. Check by hand that it still hurts.
- 20 Dec 2026 smoke (152 particles) and the l6/l8 hurts: check in game after the build.

## Scripts

- [`scripts/mg_antique_course_io.js`](scripts/mg_antique_course_io.js)
