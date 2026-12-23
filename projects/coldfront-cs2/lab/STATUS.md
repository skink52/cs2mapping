# mg_tanklab: status, 22 Dec 2026

**The tank trial of 23 Dec (the real map's tank in this yard, for skink52 to drive): everything is in `TRIAL.md`.** Tools: `tools/build_real.mjs`, `trial_map.py`, `try_tank.py`; `deploy_lab.py` below is the old lab.

AI-generated (Claude) for skink52. **Compiled, deployed and partly run in CS2 on 22 Dec 2026 (one session, listen server, bots). Everything not in the
table below is still simulated only**: the offline tests run the real script against a mock engine.

## Seen in CS2, 22 Dec 21:27 (`!e2 quick`, stopped by the end of the slot after 3 of 18 cases; the lab marks these provisional)
| Question | Result |
|---|---|
| Map and script | compile: 18 compiled, 0 failed, 1,615 nav areas. Script starts, 15 of 15 tanks bound, 20 of 20 bots held |
| Plain solid hull moved by script (`solid`) | traps players: stuck 7/8, 6/8, 7/8 at 60, 110, 200 u/s. As expected, so never ship it |
| `solidpush`, `excl`, `nocol` | 0 of 24 stuck each. The solver's own set-down moves a man up to 178-228 u: judge by eye, or let a fast tank run him over |
| Probes on a STANDING hull | `excl`, `pair`, `exclmove`: men pass, bullets stop. `nocol`: bullets pass too, so it needs the script's own hit test |
| NOT run | the other 15 cases, E3 (bullets on a moving hull), E6 (cost), E10, everything for the eye |

## Second session, 22 Dec 22:02 to 22:10 (`!e3`, stopped by low memory after 2 of 7 forms; nothing else was reached)
| Question | Result |
|---|---|
| Bullets on a MOVING hull (330 u/s) | `solid` and `solidpush`: script traces 16/16 moving, 20/20 standing, 10/10 turret. Real bot fire (standing hull): 51/54 and 115/115 name the hull in the impact event |
| `excl`, `pair`, `exclmove` moving | NOT measured: memory ran out as `excl` started |
| Script cost, new push-out (glide), other trap cases | NOT measured |

- Load 422 s with the other heavy jobs paused, so the busy PC is not the main cause. In both long loads the log says, 4 s before the map is in:
  `Blocked change to read-only path ...\shadercache\vulkan\shaders.cache.blob` and `Failed to write pipeline cache blob file`. CS2 builds its Vulkan shaders each time and
  cannot keep them (probably our `-playtest` switch, which stops writes; not tested without it). The runner now starts with DX11. Load time there: unknown.
- **CS2 took the focus while skink52 was at the PC**: 36 polls of 20 ms, spread over about 22 s (22:03:31 to 22:03:53, dated by the `Swapchain extent(s) are 0` lines, which
  come when the guard minimises the window). The guard minimised it, showed it again, and it came back in front. A guard that reacts afterwards does not work: against a dummy window that insists
  it lost the focus for over 4 s, even with the window marked as not activatable (22:21).
- **Now CS2 runs on its own hidden Windows desktop** (`tools/desk.py`); `lab_run.py` refuses to start without it and without `--launch`. `test/guard_test.py`: the same dummy came to
  the front 0 times on the user's desktop. Not tried with CS2: whether it starts and draws there (script time and traces need no picture; frame rates measured there may be wrong).
- One start needs about 15 GB of commit in all, more than the 12.5 GB of the first run: ask for 20 GB free.

## Third session, 22 Dec 23:06 to 23:16 (`!e3 excl`; stopped by low RAM as `!e6` began)
| Question | Result |
|---|---|
| Bullets on a MOVING `excl` hull (330 u/s) | script traces 16/16 moving, 20/20 standing, 10/10 turret; real bot fire at the standing hull 32/32 aimed shots |
| Script cost, push-out | NOT measured (CPU at 100 % through other sessions' jobs, free RAM under 1.5 GB) |

- **`excl` is the hull form**: men pass, bullets stop, 0 of 24 stuck. Bots only, one run each. Focus taken 0 times (nobody was at the PC).
- Load 442 s although `-dx11` was given: the log still writes the Vulkan cache. Suspect `-gpuraytracing`; the runner now leaves it out (`--rt` puts it back).

## Fourth session, 23 Dec 00:18 to 00:49 (`out/wd_run8.log`): all questions but the server's are answered
| Question | Result (bots, listen server) |
|---|---|
| E2 trap cases, new push-out | `excl`, `solidpush`, `pair`: 9 cases x 20 bots each, 540 passes, **0 stuck**, 0 thrown, longest step 13.3 u (turning on the spot), else 7 u or less; total at most 385 u |
| E3 bullets | `pair` moving 16/16, live 36/36. `excl` and `solidpush`: earlier sessions. `exclmove` not run |
| E10 which build | `excl`: 13 of 20 men met, 0 stuck. `phys` (velocity body): 2 stuck, 9 lost: ruled out |
| E5 riding | 60 s, 1,178 shots, 310 across the seat, 5 grenades: 0 through. Exits left, rear, at a wall and death in the seat: clean |
| E4 turret on hull | no lag on the server, world and parent form. What a client sees: needs a human look |
| E6 script time, 4 tanks | grid: 0.66 ms (others 29 % CPU), 1.04 ms (51 %); traces 0.92 / 1.48 ms; with 20 bots crowding 1.44 / 2.54 ms in all. **Not decided: dedicated server only** |

- **Load 9 s instead of 442 s: the runner left out `-gpuraytracing`** (with `-dx11`). `-vulkan` without it: not tried.
- `!e4` never ends by itself: leave it out of a queue, or put it last.

## Dedicated server, 23 Dec 01:15 to 01:26 (`out/wd_server1..3.log`, `tools/server_cost.py`): E6 is over its limit
| Run | Others' CPU | 4 tanks, traces | 4 tanks, grid (limit 0.5 ms) | whole think with a crowd | worst tick |
|---|---|---|---|---|---|
| 20 bots, quick | 97 % | 1.57 | 1.20 | 3.41 | 37 ms: not counted, PC full |
| 48 bots, quick | 67 % | 1.67 | **0.70** | 2.38 (solver 1.96) | 4 to 5 ms |
| 48 bots | 55 % | 1.16 | **0.65** | 2.08 (solver 1.72) | 4 to 6 ms |
| 20 bots | 64 % | 1.52 | **0.93** | 1.82 (solver 1.52) | 3 to 4 ms |

- With no tank driving the lab still thinks 0.6 to 0.9 ms (grid): lab overhead and parked tanks. `solver4` is larger than the slope of four tanks, so parked tanks are solved too: first thing to stop.
- 60 bots asked, 48 joined: 64 players is not measured. Calls in us: TraceLine 7.5 to 9.5, TracePlayer 8 to 9, Move 1 to 1.5, solve_grid 70 to 93, solve_trace 112 to 166.
- A dedicated server with `-addon` does not mount the addon's loose files: the script must be inside the map vpk (`tools/vpk_add.py`), as in a Workshop package.
- On an empty server the lab starts `!auto` by itself; `!e6` stops it.

How to run it again: `python tools/desk.py -- python -u tools/lab_run.py "!auto quick" --stop-at HH:MM --launch` (own CS2 on a hidden desktop, settings isolated and checked).
- The first load took **454 s** on a busy PC (11 threads at work, no disk writes; cause not proven). Never set a load limit under 10 minutes.
- Tools mode only: without `-tools` the client says `Failed to mount world vpk file maps\mg_tanklab.vpk` and `NETWORK_DISCONNECT_CLIENT_NO_MAP`.
- `-dedicated -addon mg_tanklab +map mg_tanklab` says `invalid map name`, and a dedicated server has no `map_workshop`. The cost run (E6) on a dedicated
  server therefore needs the map as a Workshop item or copied into `game/csgo`: both need skink52's yes. On a listen server E6 is INFO only.
- Log of the run: `out/runs/20261222_211834/lab_console.log`.

## Ready
- **Script** `out/mg_tanklab.js`: solver (`src/tank_core.js`, meant for the real map), seats, gunship probe, experiments E1-E10, G1-G7.
- **Map** `out/mg_tanklab.vmap`: 78 solids, 15 tanks, 199 entities from the data. **Heat look** `thermal.vpost`. All staged under `out/`.
- **Tools**: `make_lab.py` (all of it), `deploy_lab.py`, `lab_session.py` (launch, cheats, record), `read_log.py` (the verdict).
- **Checks that pass offline**: tests world, core (138), yard_drive, apply, lab (12 made-up engines), log tools, names; `api.py --strict --check`, `tscheck.sh`, `check_mesh.py`.
- Findings of three reviews are worked in: `CONTRACT.md` section 12.

## Do this, in order
From `D:\work\warfare3\lab` in PowerShell. Details and the variables `$R $A $WD`: `BUILD.md`. Respect another session's server lock; no deploy while CS2 tools have the addon open.

| # | Step | Command | Time |
|---|---|---|---|
| 1 | Is the stage current? | `python tools\make_lab.py --check` (all again: without `--check`) | seconds (4 min) |
| 2 | Deploy, dry run then real | `python tools\deploy_lab.py`, then `--apply`; first time also the `mkdir` line of BUILD.md section 2 | seconds |
| 3 | Compile script and look | `rcompile.py asset ...`, BUILD.md section 3 | 10 s (guess) |
| 4 | Compile map, test build | `rcompile.py map ... --preset nav --navcheck` under the watchdog, BUILD.md section 3 | 2 min (guess) |
| 5 | Launch, loads the map, sets `sv_cheats 1` | `python tools\lab_session.py --launch` | 1-3 min (guess) |
| 6 | Quick run | `python tools\lab_session.py --say "!auto quick" --fresh --timeout 1200` | 8 min |
| 7 | Read it | `python tools\read_log.py out\lab_console.log` | seconds |
| 8 | Full run, then read again | `python tools\lab_session.py --say "!auto" --timeout 2400` | 16 min |
| 9 | Cost, on a private dedicated server with `sv_cheats 1` set by its owner | `say !e6` | 1 min |
| 10 | Eyes | `OPERATOR.md` part 2 (G2-G4, G7 need the `full --novis` build, 5 min, guess) | 30 min |

Run times are game time in the mock. **Stop after step 7** if `DECISION` is `incomplete`: many `INVALID` rows mean the setup failed, not the tanks. Read the `[tl]` lines first.

## What each result decides

| Result | Decides |
|---|---|
| `RUN bots_held` | whether anything with bots counts. INVALID: `sv_cheats` is off |
| E2 + E3 | the hull form. First that passes both of excl, pair, exclmove, solidpush, nocol. `same_as_solid` = that exclusion key does nothing on such a prop |
| E2 + E10 | A (scripted hull) or E (physics body). A form that passes E2 and fails E10 = `conflict`: not good enough for 64 players |
| E3 `_live`, `!e3 human` | damage by impact events, or the fallback `OnGunFire` + `hitTank`; whether LagCompensate is needed |
| E4 and eyes | turret moved by the script or parented, so how the tank model is split. **Order no tank model before E1 and E4 are seen** |
| E5 | whether a crew can sit in a tiny, frozen pawn and always gets out whole |
| E6, dedicated | baked grid or traces in the real map; limit 0.5 ms a tick for four tanks |
| E1, `!tune` | the feel: `base` or `street` numbers; whether a scripted hull looks smooth at all |
| E7, G5 | real zoom in a sight, or a camera that slides forward |
| E8 | tracks by skin steps or by animation |
| E9 | sounds tied to a hull, and sounds for one player only |
| G1, G2, G6 | gunship: smooth orbit, are players drawn from 3,600 u, do shells land when promised |
| G3, G4, G7 | whether one gunner can have his own look, fog and glow |

If **no** exclusion form passes E2, the next test is a small hull model of our own whose collision excludes `player` inside the model. `mixed` (Valve's tank
monument) is no test of that: its parts do not all have the same exclusion.

## Not known
- `sv_cheats` for `bot_stop` / `bot_zombie`, and the monument's collision, come from reviewers reading the game files. Not tried.
- Bots may not shoot at the tanks. Then the `_live` rows and the E5 ride are `INVALID`, and the traces decide alone.
- The sound for one client goes through `Console.ClientCommand` with `play`; it may be refused.
- `TraceSphere` cost (E6 prints it), 443 KB of script to compile and load, and the map's compile are untried.
- How being pushed, or set down up to 250 u beside the hull after a second of shoving, feels: `!e2 me`.
- The real map must bake posts and other thin things at least 24 u thick, or the grid can miss them.
