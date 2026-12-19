# ba_jail_seaside

> **Committed untested, 14 Dec 2026** (skink52: commit now, test the next time this port is worked on). Check in game before building on it: the hole-in-the-wall walls (non-solid movers with solid parented `func_brush` twins, `tools/moversolid.py`): players never stuck, walls still push and look right.

| | |
|---|---|
| Status | Ported, with added scripted features (jailbreak map) |
| Imported | 2026-08-24 |
| Map last changed | 2026-10-24 (radar/loading screen/credits only) |
| How | manual (Valve importer + post_import_cleanup.py) |

Jailbreak map with cs_script additions: a knife dodgeball minigame (balls `Dball_1..3`, armed by button `Dball1` and live 4.5 s later, cancelled by `Dball2`), plus copies of the bumper car and weapon buff scripts from ba_jail_skylight. Separate 3D skybox map (`ba_jail_seaside3dskybox.vmap`).

## History

- 2026-12-07 (`tools/probefix.py`, lighting build): the one light probe volume over the map was 206 x 240 x 118 voxels of 48 u; CS2 keeps about 128 an axis and widens the voxels (about 90 u apart, so guns and probe-lit brushes picked up light through walls). Now 6 tiles at 48 u (flood fill was off: origins at the tile centres). Lighting build 7 Dec 19:48 (17.8 min), `tools/probebake.py` OK; probe light reads lower than the old build in many volumes (about 0.3 against 0.8-1.4; cause not known): check guns and players look as bright as before. Backup `F:\CS2Offload\probefix_20261207\ba_jail_seaside.vmap.bak_probefix_20261207`. **Not yet seen in game.**
- 2026-12-05: **hole-in-the-wall walls no longer trap players** (skink52's technique, `tools/moversolid.py`): the six template-spawned `func_tracktrain` walls `movingwall_wall1..6` got spawnflag 8 Passable (non-solid) and `rendermode kRenderNone`; each has a solid, drawn `func_brush` `movingwall_wallN_solid` with copies of its 3-4 meshes, `Solidity` Always Solid, `parentname` = its wall, added as Template02 to the wall's `movingwall_tempN`. `movingwall_killwalls` also kills the `_solid` brushes; `movingwall_path2` got `OnPass -> !activator Kill`, since the non-solid train may no longer touch `train_killzone` (its filter `movingwall_wall*` matches the brushes, so the killzone still removes the visible part where it did before). `movingwall_wall*` SetSpeedReal now also reaches the brushes, which ignore it. Backup `maps/ba_jail_seaside.vmap.bak_movingwall_funcbrush_20261205` (the map was unchanged since the 14 Nov watersplit revert: no Hammer edits to keep). Entity compile only. **Not yet checked in game.**
- 2026-11-10: **watermelons break into gibs**: the 2 `prop_physics_multiplayer` watermelons moved from stock `models/food/fruits/watermelon01a.vmdl` (its break pieces point at `props_junk/watermelon01_chunk*`, which CS2 never shipped) to the imported CS:GO `models/props_junk/watermelon01.vmdl`, and `map_asset_references` updated to match. The model, its six chunks, `fruit_objects01` and their compiled files were already in this addon. Backup `maps/ba_jail_seaside.vmap.bak_watermelon_20261110`. Not yet rebuilt or checked in game.
- 2026-11-09: **ranged music resumes when you come back** (disco1-3, inthenavy): CS2 stopped a non-looping sound for good once the listener was out of range. `voice_culling_threshold = -1.0` keeps it playing silently (`tools/rangedmusic.py`). vsndevts compiled, backup `soundevents_addon.vsndevts.bak_20261109`; not yet heard in game or uploaded.
- 2026-10-25: radar re-rendered with textured floors (`radar.py` + `radartex.py`).
- 2026-10-24: Radar (`radar.py`; the earlier RadGen one was never in the content folder). Loading screen already existed. Credits file rewritten with the `COMMUNITYMAPCREDITS:` header it was missing (hyphen). Assets compile with `run_build.bat "assets ba_jail_seaside"`.
- 2026-08: `post_import_cleanup.py` was written for this map, because Valve's importer stopped at the first asset it couldn't handle. Its models also exposed the `cs_mdl_import` crashes: `-r` with `*.mdl` scanned about 12,164 stock models and crashed (253 of 255 failed), and an explicit file list got 152 through before one mdl/vtx checksum mismatch crashed it.
- Undated: func_brush beams parented to a func_rotating wouldn't Enable, so they stay unparented and get `SetParent` at runtime. Water reflections come from a baked cubemap. Radar made with RadGen (the selection set must be named `radgen_path`). BreakFloor respawn through a counter (to 104) and a point_template. `movingwall_stop` was missing a Disable on `movingwall_timer3`.
- 2026-11-03: **switched lights** (`mapcheck.py`): 7 lights the map switches are no longer baked: Stationary (Dynamic only if it rides a parent or was already Dynamic; shadows off where more than 4 shadowed stationary lights would overlap), bounce light off, so their light no longer stays on the walls when they are off. Needs a lighting build.
- 2026-11-03: **disco floor** (`mapcheck.py`, skink52): its 26 coloured switched lights have shadows off, so the changing colours look right; switched lights get no baked bounce. Needs a lighting build.
- 2026-11-14: water cut into ≤384-u pieces (`watersplit`) and rebuilt, then **undone the same day**: the compiler's func_water "Failed to create physics hulls" warning, which the cut was meant to remove, turned out to be harmless (water with it works in game). vmap restored from `.bak_watersplit_20261114_*` and rebuilt entities-only; the cut version is kept as `.bak_prerevert_*`.

## Import report

(`post_import_cleanup.py` report in this folder)

- Models - failed to import: 1
- Models - failed to compile: 7
- Textures - fully missing, no source found anywhere: 32

## Scripts

- [`scripts/buff_new.js`](scripts/buff_new.js) - weapon buffs tracked by who picks up the named map weapon
- [`scripts/bumper_cars.js`](scripts/bumper_cars.js) - game_ui replacement driving the cars' phys_thrusters
- [`scripts/dodgeball.js`](scripts/dodgeball.js) - knife-launched dodgeball that kills on contact until the ball settles
