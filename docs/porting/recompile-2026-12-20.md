# Recompile list, 20 Dec 2026

On 20 Dec 2026 laserhurt, stage D spotbeam / smoke and navseed were applied to the live vmaps of 26 ports on skink52's PC (each one backed
up with `mapbackup.py` first, then checked against that backup: only the pass's additions, no named entity or I/O connection lost). Nothing
was compiled, so none of it is in game yet: every row below is Untested until it has been built and played. The per-port details are in each
`ports/<addon>/README.md` History (20 Dec 2026 line).

Queue lines are for `run_build.bat` / `build_maps.ps1` ([pipeline.md](pipeline.md#stage-d-command-line-build-build_mapsps1)): `entities <addon>`
recompiles the entities only (brush-entity models included, world, vis and nav untouched); a plain `<addon> [map]` line is a full build
(world, lighting, vis, nav).

**Why entities is enough for the stage D ports.** The new trigger_hurts, spotlight cones (never-solid func_brush) and info_particle_systems
are all entities, and an entity build rebuilds brush-entity models (pipeline.md, VPK compare on mg_kohztec_course, 30 Nov 2026). No world
brush moved. The build script's asset pre-pass compiles `materials/*.vmat` and `particles/*.vpcf` before the map, so the new
`materials/spotlights/` vmats and the `particles/port_smoke/` particles are compiled by it; `materials/port_smoke/puff.vtex` has no pre-pass
entry of its own and should compile as the particles' dependency (not checked). After the build, look in `logs\<addon>_assets.log` for
port_smoke or spotlights errors; if the smoke does not show in game, compile `particles/port_smoke` on its own or do a full build.

**Why the navseed ports need a full build.** Only the full and final builds run `-nav`; an entities or lighting build keeps the old (empty)
nav, so the seeds would do nothing. After the build, run `rcompile.py map --navcheck` or `navcheck.py` on the .vpk and check the nav has
areas and every spawn is on it; bot movement is not In-game verified.

## Entities builds (laser hurts, spotlight cones, smoke)

| Queue line | Added | Notes |
|---|---|---|
| `entities mg_color_dev` | 1 trigger_hurt, 79 cones, 7 smoke particles | |
| `entities mg_faohu_course` | 10 trigger_hurt, 10 cones | |
| `entities mg_metal_course_level_2` | 3 trigger_hurt, 13 cones, 16 smoke particles (3 env_smokestack converted) | Don't rerun the smoke pass here before deciding on the 4th VMF smokestack (README Open) |
| `entities mg_antique_course` | 2 trigger_hurt (4 I/O), 1 cone, 152 smoke particles (9 env_smokestack converted) | Check laser l10 by hand (README Open) **Compiled 22 Dec 2026, not seen in game.** |
| `entities mg_galaxy_course` | 8 cones | |
| `entities mg_n64_goldeneye` | 14 cones | |
| `entities mg_bob2` | 3 trigger_hurt (4 I/O), 142 cones | 7 trigger_gravity still open **Compiled 22 Dec 2026, not seen in game.** |
| `entities mg_arcs_multigames` | 56 cones, 5 trail / dust particles | |
| `entities mg_color_multigames` | 145 cones, 6 trail particles | |
| `entities mg_crash_bandicoot_course` | 1 smoke particle | |
| `entities mg_insomnia_course` | 3 smoke particles | |
| `entities mg_jahoukarail_2015` | 19 cones, 4 smoke particles | Its README asks for `run_fixrefs.bat mg_jahoukarail_2015` before the next build |
| `entities mg_nature_multigames` | 9 cones | |
| `entities mg_pirates` | 18 env_spritetrail converted to trail particles | Trails ride moving balls: check in game |

## Full builds (nav seeds)

| Queue line | Seeds added |
|---|---|
| `de_rats_1337` | 11 |
| `de_nuketown` | 4 |
| `ttt_terrortrain` | 10 |
| `ttt_island17_pezversion ttt_island` | 35 |
| `jb_mangaroons` | 13 |
| `jb_renegade` | 10 |
| `jb_sides_cs2` | 9 |
| `jb_water_prison_cs2` | 6 |
| `ba_jail_keimusho` | 8 (its README asks for `run_fixrefs.bat ba_jail_keimusho` before building) |
| `ba_jail_lightsout` | 13 |
| `ba_jail_seaside` | 11 |
| `ba_jail_skylight` | 18 |

## Not applied (nothing to compile)

- mg_egypt_course: laserhurt held, an existing hurt box overlaps the lasers; needs skink52's decision.
- ttt_minecraft: navseed not applied, 2 spawns (info_player_counterterrorist and info_player_terrorist, about -1846 -206 637) have no floor
  within 512 u below. Check them in Hammer, then run `navseed.py --apply`.
- ttt_cg_skyscraper_2017: not touched (its live map is probably `ttt_skyscraper.vmap`; needs skink52's go-ahead).
- mg_bob2 gravity, and the assets,overlays steps on mg_jahoukarail_2015 and mg_nature_multigames, were outside this run.
