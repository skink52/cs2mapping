# mg_circle_course

| | |
|---|---|
| Status | Published |
| Workshop | [mg_circle_course_cs2](https://steamcommunity.com/sharedfiles/filedetails/?id=3817732135) |
| Imported | 2026-10-11 |
| Map last changed | 2026-10-11 |
| How | manual (Valve importer + post_import_cleanup.py) |

## History

- 2026-10-11: VIS ran 18+ min ("Generated clusters for 307557 regions… 2453840 clusters"). The big open centre gives vis little to cull. Iterate without full vis and keep the sealed volume small.
- 2026-11-03: **respawn window** (`respawnwindow.py`, skink52): players who die before the spawn AFK killer `spawn` switches on (60 s) respawn; `port_respawn_window` turns `mp_respawn_on_death_t/ct` off 55 s in. Needs a build.
- 2026-11-03: **music** (`coursemusic.py`): the map had none. Seven songs shuffled from round start, the next when one ends: ba_jail_skylight's four (skink52's favourites) and Nightcall (Kavinsky), In the Navy, jb_lightsout's disco2. Each is named after the map it came from (`sounds/port_music/`), since several maps call different songs disco1-3.
- 2026-11-14: water cut into ≤384-u pieces (`watersplit`) and rebuilt, then **undone the same day**: the compiler's func_water "Failed to create physics hulls" warning, which the cut was meant to remove, turned out to be harmless (water with it works in game). vmap restored from `.bak_watersplit_20261114_*` and rebuilt entities-only; the cut version is kept as `.bak_prerevert_*`.
- 2026-12-14: **finish and knife** (`coursefinish.py`, skink52): the end button switched on `winner` (a teleport to the Negev room) and, 5 s later, `kill`, a map-wide teleport to the kill room; `winner` then stayed on for everyone. Now `winner` is on all round and kills whoever touches it and adds score (100, 80, 65, 50, 40, 30, 25, 20, 15, then 10 each); the first finisher starts a 60 s countdown, then everyone still alive is slain. The button's outputs and the logic_auto's `winner.Disable` are gone; the Negev and kill rooms stay, unused. Knife on every spawn from the new io script (sweeps 0.5 / 2 / 5 s after round start for the first round). Script compiled; map rebuilt entities-only (VPK backup `mg_circle_course.vpk.bak_coursefinish_20261214`). Simulated (api, tscheck, mock scenario); not yet played.

## Import report

(`post_import_cleanup.py` report in this folder)

- Textures - fully missing, no source found anywhere: 3

## Scripts

- [`scripts/mg_circle_course_io.js`](scripts/mg_circle_course_io.js) - course finish (`Finish`: slay + decaying score, 60 s countdown) and a knife on every spawn (`tools/coursefinish.py`)

## Open / to check

- In game: knife in the first round, finish scores and chat lines in order, the 60 s slay ending the round. Workshop update after that.
