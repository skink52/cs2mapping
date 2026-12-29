# mg_coldfront script

AI-generated (Claude) for skink52, 23 Dec 2026. **Everything here is simulated** (stand-in engine, type check, API check). Nothing of this script has
been seen in CS2. Plan: [SCRIPT_PLAN.md](SCRIPT_PLAN.md). Fixed inputs: [DECISIONS.md](DECISIONS.md). Parts: [tank](SCRIPT_TANK.md), [gunship](SCRIPT_GUNSHIP.md),
[weapons](SCRIPT_WEAPONS.md), [HUD](SCRIPT_HUD.md).

Forked from mg_monsoon as committed at repo HEAD `39209ce5` (last monsoon commit `08c23542`).

## State

All 39 files are written, no stubs are used. Five flags, tickets, waves, round end, classes, streak rewards, crate, spawn safety, tanks, gunship, AA guns,
tubes, missiles, mines, repair, SUPPORT's blowtorch, sound starts, HUD, bots, WarfareMode bridge 1.1, script reload.
No shop, points, prices or unlocks: the map reports events, the server decides what they are worth. It plays the same without the plugin.
Empty until models exist: the uniform lists (CS2's own agents show). `CONFIG.TANK.AI.ON` is off: bots drive tanks only in tests until skink52 wants it.

## Commands

```
node test/layout_synth.mjs                                   # out/synth/: layout.json, grids.json, world.json
node tools/build_script.mjs --layout out/synth/layout.json --out out/synth/mg_coldfront.js
python ../../create/test/api.py --strict --check out/synth/mg_coldfront.js
sh ../../create/test/tscheck.sh out/synth/mg_coldfront.js
node test/mock.mjs base | all | <scenario> [slowclient] [nohud] [noplugin] [nogrid]
node test/mock.mjs full64 | full32 | full10 | fullnoplugin   # a whole round with crews, leavers, joiners, a script reload, then the next round
python tools/export_layout.py                                # data/layout_blockout.json -> out/real/: layout.json, grids.json, world.json; one layout tool at a time, it waits its turn
node test/mock.mjs map=out/real/layout.json                  # the match on another layout (grids.json, world.json beside it)
node test/test_review1.mjs [<number>...]                     # one scenario for each fault of the first review
node test/bench.mjs [all] [secs=40]                          # all = tanks, gunship, tubes and AA guns in use; starts itself with --jitless
node test/sim_balance.mjs map=out/real/layout.json fight=2 seeds=6 [players=10] [bots=32] [swap=1] [out=<file>] [in=<file>] [cfg.TICKETS.BLEED=0.5]
node test/test_tank.mjs; node test/test_shot.mjs; node test/test_tank_core.mjs quick; node test/test_gunship.mjs; node test/test_weapons.mjs; node test/test_torch.mjs; node --jitless test/test_hud.mjs
python tools/cf_hud.py                                       # layout, css, pictures, docs/SCRIPT_HUD.md; brand files from WARFARE_BRAND
```

For the real map: `node tools/build_script.mjs --layout out/real/layout.json --out out/real/mg_coldfront.js`. `build_script.mjs` without `--out` writes `out/addon/maps/scripts/mg_coldfront.js` from `out/layout.json`: keep that for the real map.

## Results (simulated)

| Check | Result |
|---|---|
| `api.py --strict --check`, `tscheck.sh` | 0 problems, OK |
| `mock all` (churn on 3 seeds, 4 whole rounds, 5 switches) | 465 checks green |
| review 1 / tank / tank maths / gunship / weapons / HUD / exporter tests | 123 / 126 / 52 / 246 / 225 / 33 / 12 green |

64 humans, `node --jitless`, on a busy shared PC:

| | Base | All in | Gate base / all in |
|---|---|---|---|
| script ms, median | 0.58 to 0.93 | 1.71 | 1.4 / 2.3 |
| engine calls, average / worst | 210 / 418 | 286 / 436 | 400 / 800 |
| traces, average / worst | 0 / 9 | 3 / 17 | 40 |
| HUD writes, average / worst | 10 / 64 | 11 / 64 | 64 |
| round change, worst tick | 710 calls | 760 calls | 800 |
| script reload in a full round, worst tick | | 312 calls | 800 |

All in: 3.5 crewed tanks on average, the gunship up all the time. Largest share: tank 1.47 ms (with the stand-in's traces), HUD 0.43. The stand-in's calls are cheaper than CS2's.

Balance on the real layout: [SCRIPT_REVIEW_1.md](SCRIPT_REVIEW_1.md), "Balance". Rules changed for it: DECISIONS, "Rules changed by the script fixer".

## Files

| File | Job |
|---|---|
| `00`-`09` | `CONFIG`, one file for each system; `01` holds the lab switches, `09` the sound events |
| `10_util`, `11_grid` | maths, entities, traces with their limit, damage, module registry, effects, `PJ`; the ground grids |
| `12_input`, `13_prompt` | the only key reads; use points on a grid |
| `20_players`, `25_streak`, `28_crate` | records, roster, classes, deploy; rewards; crate |
| `27_server`, `29_skins` | plugin bridge 1.1, own guns or CS2's (`g1`); what a player wears; `cf_gun_skin` |
| `09_cfg_own_guns` | our guns' names and classes over the kits of `03_cfg_class` (models/guns/README.md) |
| `30_vehicle`, `31`-`33` | seats, cameras, exits, damage; tank maths, placing, game |
| `34_tank_up` | what a server's shop may change on a tank: paint, the driver's upgrades ([SERVER_TANK.md](SERVER_TANK.md)) |
| `36_tank_burn` | what a hit tank shows: smoke, fire, explosion, the solid burnt hull |
| `06_cfg_bike`, `37_bike_core`, `38_bike` | the motorbikes: numbers; motion; seats, figures, hits, the passenger's gun ([SCRIPT_BIKE.md](SCRIPT_BIKE.md), `test/test_bike.mjs`) |
| `40_gunship`, `42_blast`, `43_proj` | aircraft and guns; explosions; one loop for all projectiles |
| `44_glass` | window panes that break by shots, blasts, knives and men; back each round (`test/test_glass.mjs`) |
| `48_break` | cracked wall sections (`cf_brw_NN`, places in the layout: `breach` of a wall) that one tank shell, rocket, mine or 105 mm round opens, three 40 mm rounds, or a tank: at speed (it keeps 55 %), or pushing against it for 1.5 s. Holes are 176 u, the hull 146; `test/probe_breach.mjs` drives a tank at each. The tanks' ground has the hole; `brkClear` fills it while the section stands. Props `cf_brk_NNN` break by shots, blasts and under machines. All whole again each round (`test/test_break.mjs`) |
| `45_launcher`, `46_missile`, `47_engineer`, `50_mounted` | tubes and racks; lock and flight; repair, torch, mines, rockets; AA guns |
| `60_conquest`, `62_spawnsafe` | flags, tickets, waves; sanctuaries, cover, fade |
| `70_hudq`, `71_hud`, `72_sight`, `75_sound` | write queue; panels; sight marks; sound starts |
| `80`, `85`, `90` | ambience; bots; frame, events, chat, perf line |

Tests: `engine.mjs` (stand-in for CS2), `mock.mjs`, `crews.mjs` (humans at the vehicles), `mock_plugin.mjs` (WarfareMode's side), `layout_synth.mjs`, `mapfile.mjs` (a real layout), `test_export_layout.py`, `bench.mjs`, `sim_balance.mjs`, `test_*.mjs`.

## Rules for changes

- Register at the top level: `mod({...})`, `vehKind({...})`, `PJ.kind.<name> = {...}`. Entities only in `load()`.
- A key press answers once: leaving a seat calls `inEat(p)`. Seat keys are the sets of `IN_SETS`; a key outside the set is never read.
- `trace(kind, ...)` returns null for `cover exit guard ai use` when the tick's share is used: try again next tick. `proj` and `gun` always run.
- `OnWeaponDrop` is registered in `45_launcher.js`; a second registration fails.
- **Words on screen**: key, `(HOLD)` when it is held, one or two words: `E (HOLD)  REPAIR`, `F  GRENADES`. No sentences. `mock static` fails on anything else.
- **Sounds**: `sndAt(name, pos)`, `sndTo(p, name)`, `sndWarn(name, {...})`, `sndLoop(id, name, on)`. Names are in `CONFIG.SOUND`; a missing entity is skipped.
- `makeSim` fails on unknown inputs or members, masked key reads, a part moved twice in a tick, a man in a wall, models on dead or fresh pawns, HUD calls for bots, `undefined` in a text.

## Rewards

A streak counts enemy kills since the last death: kill 1, defence 1 more, flag 2, crewed vehicle 2; the gunship's own kills do not count. At 3 grenades, at 5 a better gun,
at 6 a gunship seat. **F** takes what waits; bots take theirs at once. The gunship is called with **F held** for 0.5 s, F again gives it back before he boards.
A captured flag gives a gunship seat to one man only, the one longest in the circle. One seat a side at a time, not before 3:00, gone after 90 s.
SUPPORT has no better gun and gets grenades again at 5; **skink52 wants a second rocket load there** (DECISIONS, 23 Dec): not built yet.
What cannot be had now never blocks what can. Death, side change, leaving and the round's end clear all of it.

## On a server

- Skins from the server's shop (skink52, 23 Dec: every map must be able to show them): the map has no list. The plugin announces its models (`i1`: `Source: pack`, at most 24, paths under `player/`; a last field `map` = a model of this
  map's own addon), the map lists back what it takes and asks what each man wears. A bought skin stays on through death, class change, side change, tank and gunship (`node test/mock.mjs wearing`). In a vehicle: the crew look he bought, else the
  look he bought for his class, else the crew uniform.
- `hello` every 20 s (3 times), a ping every 10 s; no answer in 3 s = no skins and no events, nothing else changes. Lines about money are ignored.
- The tank: a paint (kind `vehicle`, key `tank`) and upgrade levels (only when `on` names `upgrades`, which no plugin does yet): [SERVER_TANK.md](SERVER_TANK.md). The map keeps the limits.
- Lines out: `echo cf_evt <slot> <op> ...`. Inputs in: `cf_srv_on`, `cf_srv`. The map sends facts, never amounts.
- `CONFIG.SERVER.PACK` true: a model the plugin announces counts as loaded. False: only what the map itself loads.
- One `[cf] perf:` line a minute; `!bench` (names in `CONFIG.ADMINS`) prints one at once. Chat shortcuts: `!class`, `!spawn`, `!crate`, `!gunship`; every other `!` word is left to the server's plugins, without an answer. No `!help`.

## What the map must have

| Item | Need |
|---|---|
| Tank | ids `w1 w2 e1 e2`; `LAYOUT.models.tank_<w,e>`: ring 5 0 62, trunnion z 80, muzzle 232 u ahead. Entities `cf_tank_<id>_hull turret barrel roof_mg track_l track_r wreck cam dust snd`; tracks with skins 0-7 (phases) and 8 (blurred). Hull collision `excl`: bullets stop, men pass, the script pushes |
| Streets | 160 u clear between solids on every tank street; **no straight line of fire from tank park to tank park**; road nodes on drivable ground. `cf_tank_<id>_cam` and `cf_gunship_cam`: `info_target` with spawnflags 2, else the picture lags |
| Grids | posts and trunks at least 24 u wide in the grid; a new bake after every change of a wall |
| Racks | `kind` in small letters, `at` or `aa` (the design file writes capitals); `cf_rack_<id>_t1..3` as separate props |
| Gunship | `crash`: 3-8 open places about 3,000 u from the circle's side; the sky at least 300 u wider than the play area at 3,200 u height; `gunship_*.eye` at the left wing side, 84 u or more from the middle; `guns` in the order 25, 40, 105; `skins` clean, smoke, burnt |
| HUD | 32 `custom_hud_layout`, `cf_hud`, `cf_hud_2` to `cf_hud_32`, all with the layout `mg_coldfront` and `observable 0` (with 1 another player's panels stay on a watcher's screen). Fewer copies work too: the script counts them |
| Trails | `cf_rocket_1..12_trail`, `cf_missile_1..4_trail`, `cf_shell_1..24_trail` (`cf_shell_trail.vpcf`): particle systems, parented to the prop, start off. A shell with a trail is not drawn itself |
| Tank's shot | `cf_fx_shot_w_1..2`, `cf_fx_shot_e_1..2` (`cf_tank_shot_<side>.vpcf`): one a tank, no parent (the script hangs it on the barrel), fires along +X; `cf_fx_shotdust_1..4` (`cf_tank_shot_dust.vpcf`, field) and `cf_fx_shotpave_1..4` (`cf_tank_shot_dust_pave.vpcf`, street, road, yard and ford; missing: the field dust): 1-2 West, 3-4 East. Start off. Without them: the stock flash, and the shell in sight. Only together with the compiled effects |
| Torch | `cf_fx_torch_1..4` (particle, start off, along +X away from the hull; `cf_torch_work.vpcf`, until it is there a small stock fire) and `cf_torch_1..4_snd` (event `cf.torch_loop`): 1-2 West, 3-4 East. No parent. Without them one log line each, the repair works |
| Pick-ups, mines | `cf_pickup_n` with 4 material groups (AT west, AT east, AA west, AA east), `cf_mine_n` with 2; neither solid |
| Sound | for each name in `CONFIG.SOUND.EVENTS`: one `cf_snd_<name>` and `pool` times `cf_snd3d_<name>_<n>`; also `cf_snd_` prep go last cap_e cap_w win_e win_w draw; `cf_tank_<id>_snd` is the engine loop |
| `weapons.vdata` | ump45 (AT west), mp9 (AT east), xm1014 (AA west), sg556 (AA east): our models, 1 round, damage 0, speed 200, no reload, no zoom. taser: our torch, range 1, first clip 1, largest clip 2. Not applied on a server: it looks like a Zeus and works the same |
| `world.json` | the boxes of the houses, from the generator, or the mock's men walk through them |

## For the first tests in CS2

1. Tank: is `Move` every tick smooth at 80 ms, do the parts stay together, does a man at the bow glide aside, does a man on the deck ride along?
2. Tank with architecture E: is `angularVelocity` in degrees and world axes? If radians, the hull spins 57 times too fast.
3. Seats: is E still seen while the driver cannot move? Does `SetFollowConfig` during a zoom jerk the picture? Does the `Skin` input 16 times a second look like a track?
4. Gunship: does `SetModelScale` scale what hangs on the body (else `FAR.SCALE = 1`)? Does MOUSE2 zoom the hidden G3SG1 through a script camera (else `LAB.ZOOM = "dolly"`)? Is the camera smooth at 335 u/s? Do smoke and fire follow?
5. Tubes: is a shot reported with one round, does CS2 change away from the empty gun (`tubeUp`), does `Remove()` work inside `OnWeaponDrop`, does `SetClipAmmo(0)` hold the AA tube, does a dead man's tube stay on the ground?
6. AA camera: with `clipCameraOffset` off, is the offset in the view's frame at 85 deg?
7. HUD: what do 32 layout copies cost a client? What does a copy weigh with real clients? Do the sight marks stutter? Does the font load as `Noto Sans JP`?
8. Sound: positioned events from a packed build on the server, else `LAB.SOUND_WARN = "flat"`.
9. Torch, SUPPORT at a damaged tank: does it come again at the third hold of one round? Does the empty Zeus stay in the hands for 20 s (else `CONFIG.TORCH.LIT: 2`, then `HANDS: false`)? Is the same weapon back after letting go, and only their own knife on key 3? Does a click hurt anybody (also without our `weapons.vdata`, a bot 50 u ahead)? Hit while they work and clicked: one bang at most? Is nothing left on the ground after G and death? Does the hiss stop?
10. The real cost: script ms with 64 players, and of one `FireInput`, one `Move` with six parts, one HUD call.

## Differences from the plan

1. Stubs are in `tools/build_script.mjs`; `PJ` is in `10_util.js`; `32_tank.js` became `32_tank_apply.js` and `33_tank.js`.
2. An AA gun traces every 3rd round against men with triple damage: same average, a third of the traces.
3. Positions in `LAYOUT` win over the map's targets.
4. The three-flag battle grows to five after 20 s with 20 or more players and never shrinks in that round.
5. `tankbump` and `wreckbreak` share one sound, all explosions two (`CONFIG.SOUND.SAME`).
6. Bots at an AA gun aim with a wandering error (`CONFIG.AA.BOT`): about 3 hits in 10. Bots of a side fire a rocket every 18 s at most.
7. Nobody deploys on a place where a tank stands or is about to be, while another place is free.
8. HUD plates stay dark, not the brand's armour grey: light words need the contrast in a fight.

## Open

- **Follow-ups that skink52 has decided** (`SCRIPT_NEEDS_models.md`): rockets for SUPPORT at a streak of 5, grenades from the server's shop must not be stripped, places from the gunship model.
- **East wins at 64 players on this layout**, and flag D's pole stands inside the locomotive: see "What the layout must answer" in SCRIPT_REVIEW_1.md.
- **AA guns** are neutral: a side that holds both all the time shoots down about 6 in 10.
- The scenarios with fixed coordinates run on the synthetic map only; on another layout only `map=` runs.
