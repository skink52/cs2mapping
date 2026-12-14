# mg_balistic_course

| | |
|---|---|
| Status | Published |
| Workshop | [mg_ballistic_course_cs2](https://steamcommunity.com/sharedfiles/filedetails/?id=3816960127) |
| Imported | 2026-10-10 |
| Map last changed | 2026-10-10 |
| How | manual (Valve importer + post_import_cleanup.py) |

## History

- 2026-10-10: neon laser materials (red, green, cyan, magenta: colour, translucency and self-illum textures) made in `materials\lasers`. Later ports copied them. Decals converted to `csgo_static_overlay` with `vmat_to_overlay.py`.
- 2026-11-03: **respawn window** (`respawnwindow.py`, skink52): players who die before the spawn AFK killer `afk` switches on (60 s) respawn; `port_respawn_window` turns `mp_respawn_on_death_t/ct` off 55 s in. Needs a build.
- 2026-11-03: **music** (`coursemusic.py`): the map had none. Eight songs shuffled from round start, the next when one ends: ba_jail_skylight's four (skink52's favourites) and Majestic (Wax Fang), jb_lightsout's disco1, jb_seaside's disco2, Sandstorm (Darude). Each is named after the map it came from (`sounds/port_music/`), since several maps call different songs disco1-3.
- 2026-12-14: **finish and knife** (`coursefinish.py`, skink52): the end teleporter (#606, now `port_course_end`) sent the first finisher to a Negev room and switched on a map-wide `loserteleport` with no destination (so nobody was sent to the kill room) and `loserhurt` 10 s later. Now it kills whoever touches it and adds score (100, 80, 65, 50, 40, 30, 25, 20, 15, then 10 each); the first finisher starts a 60 s countdown, then everyone still alive is slain. Knife on every spawn from the new io script: the map's plain `game_player_equip` (weapon_knife) isn't run by CS2 on spawn, and in the first round players spawn before the script is active, so it also sweeps 0.5 / 2 / 5 s after round start. Map rewired (backup `before-coursefinish` in the map backups) and script compiled-checked (api, tscheck, mock scenario: simulated). **Not compiled**: skink52 has Hammer changes to make first. The Negev room and `loserteleport` / `loserhurt` are left in the map, unused.

## Scripts

- [`scripts/mg_balistic_course_io.js`](scripts/mg_balistic_course_io.js) - course finish (`Finish`: slay + decaying score, 60 s countdown) and a knife on every spawn (`tools/coursefinish.py`)

## Open / to check

- Needs a full build after skink52's Hammer changes (the map, its new point_script and `maps/scripts/mg_balistic_course_io.js`). Then in game: knife in the first round, finish scores and chat lines, the 60 s slay.
