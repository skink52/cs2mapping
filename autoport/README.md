# autoport: unattended CS:GO → CS2 ports on the PC

> **AI-generated code.** Written by Claude (an AI agent) for skink52's map ports, not hand-written.

> **A ported map is not a finished map.** The pipeline gets a CS:GO map most of the way to CS2: it loads, plays and builds. It does not make it
> Workshop-ready. Every port still needs a person to load it and look: lighting and shadows, materials and shaders that did not carry over,
> skyboxes (maps with several arenas especially), collisions, map logic that CS2 handles differently, the loading screen and the Steam
> description. Multi-game and scripted maps need the most. The tools list what they could not check; they cannot see the map.

Name the maps and come back to built addons. Maps with problems wait for Claude while the good ones build, and each one builds by itself once Claude marks it ready.
It runs entirely on the PC and calls the normal pipeline ([tools/](../tools/README.md), [docs/porting/pipeline.md](../docs/porting/pipeline.md), the PC batch files) without changing them.

## Run it

Close Hammer and CS2 (autoport waits for this install's `cs2.exe` to close before it edits a map, because Hammer is the same program; for a build by hand the rule is only that CS2 stays as it was, open or closed, from start to end), then double-click `C:\source1\cs2port\autoport\run_autoport.bat`. Paste or type the maps, on one line or several, and press Enter on an empty line. You get a plan to confirm, and everything after that runs by itself.

Or give the maps directly, which skips the questions:

```bash
python C:\source1\cs2port\autoport\autoport.py ttt_island17 mg_antique_course --force
```

A map can be a name (the version suffix is optional), a path, a folder, a wildcard (`mg_*`), `@list.txt`, or `bspname=addon` to choose the addon name. Names are looked for in `bspsrc-windows\mg maps` and `bsp's`, including their subfolders.

| Option | Meaning |
|---|---|
| `--dry-run` | Show the plan and stop |
| `--from STEP` | Redo STEP and everything after it. Without it, finished steps are skipped |
| `--force` | Port maps already in `existing_ports.txt`; overwrite files that differ |
| `--no-build` | Stop before building. `autoport.py serve` builds them later |
| `--no-wait` | Build the good maps, then exit rather than wait for reviews |
| `--allow-missing` | Let maps with missing assets build. Errors, unknowns and I/O problems still hold them |
| `--vis-budget MIN` | How long vis may take before the build restarts with lean hints (default 20) |
| `--no-online` | Skip the Steam Workshop and GameBanana search |
| `--yes` | No questions: skip the confirmation on an interactive launch |
| `--ingame` | After each build, check the map in an open CS2 Workshop Tools console ([In-game check](#in-game-check-cs2-map-mcp-10-nov-2026)) |
| `--ingame-launch` | Like `--ingame`, but start CS2 Workshop Tools minimised for it and stop it after |

Running it while a worker is active adds the maps to that worker's queue.

## What happens

1. **Launch:** finds each BSP and works out its type, then searches for existing ports (`existing_ports.txt`, Steam Workshop, GameBanana) and checks the PC is ready. Problems show here, before any work starts.
2. **Prepare, one map at a time:** `prep deliver import root stage_c fixups passes profile credit audit`.
3. **Sort:** a map with anything holding it back waits. The screen recommends getting Claude to look, with the prompt on your clipboard.
4. **Build:** good maps build now, one at a time. The worker stays open for the held ones and builds each as it is marked ready.

A failed step stops that map only. Nothing is committed or pushed.

## Map types

Set by the addon's prefix in [profiles.py](profiles.py). Every type also gets the normal pipeline.

| Type | Matches | Extra |
|---|---|---|
| TTT | `ttt_` | The full cs2mapTTT install: `ttt_convert`, map data baked into `ttt.js`, script and HUD copied in. It works on a copy in `cs2port\work\ttt_project`, so the repo doesn't change. Other people's ports don't count as duplicates, because they need dedicated servers and ours play from the map's script |
| Minigame course | `mg_*course*` | Checks the finish score survived (`game_score` → script `Score_n`); a course with no finish score is held. Respawning on until 5 s before the spawn AFK killer (`respawnwindow.py`) |
| Jailbreak | `jb_`, `ba_` | `iofix`, `visfit_detail`, and an I/O audit (`AddOutput`, `RunScript`, `sm_`, `logic_case`, `math_counter`, templates). Anything it finds holds the map |
| Minigame | other `mg_` | None |
| Standard | `de_`, `cs_`, `aim_`, `surf_` and similar | None |
| Unknown | anything else | None, and held so someone can say what it needs |

## Checks on every map

| When | Check | Fixes by itself |
|---|---|---|
| After import | `vmdlfix.py`: bodygroup choices cs_mdl_import left unnamed | Names them, so the models compile |
| Fixups | `propexplode.py`: props that used their model's explosion | Copies the CS:GO model's explosive_damage / radius onto them |
| Fixups | `respawnable.py` when the map has prop_physics_respawnable | prop_physics + point_template + env_entity_maker, respawning with no script |
| End of passes | `mapcheck.py`: Hammer's Check for Problems against CS2's `.fgd` files | Removes dangling outputs and classes CS2 doesn't need; converts trigger_waterydeath and func_wall; TurnOn/TurnOff → Enable/Disable on CS2 lights; lights the map switches → Stationary (Dynamic if parented), no bounce |
| End of passes | `zfight.py`: coplanar overlapping faces | Hides fully covered faces; moves the smaller of two partly overlapping materials 0.25 units forward |
| End of passes | `lightwall.py`: lights a few units off a wall | Moves them 24 units out |
| End of passes | `uvflip.py`: upside-down torch textures | Flips them |
| Audit | Entity classes that vanished with no known conversion, tool messages no rule knows | - |
| Before the build | Gibs for every addon model | Generic CS:GO chunks for Metal / Wooden / Glass props with none; imports missing gib models |
| After the build | Compile errors, unknown log lines, `unrecognized parent`, missing physics hulls; TTT script and HUD compiled | - |
| After the build (`mapchecks`: reach and perfcheck report only) | `tools/reach.py`: floor reached from the spawns and teleport destinations that ends in nothing (no wall, clip or kill trigger); `tools/perfcheck.py`: triangles drawn at full detail, the heaviest props, far props with no fade. JSON and a top-view PNG in the run folder; a review or minor note. 15 min limit each; a crash or timeout is a minor "not run" note. These two never hold a map (compiledcheck, next row, can) | - |
| After the build (`mapchecks`, only when the build step finished and left `game\csgo_addons\<addon>\maps\<addon>.vpk`) | `tools/compiledcheck.py <vpk> <vmap> --json -`: the compiled map read back with Source 2 Viewer CLI against its vmap. Exit 1 **holds the map**: connections in the vmap missing from the compiled map are an `io` note, references that resolve nowhere a `missing` note (`--allow-missing` lets those through; when CS2's pak01 could not be read they are a minor note instead). Entities lost and unknown sound events are review notes; the rest is one minor summary line. `tools/navcheck.py <vpk> --vmap <vmap> --json`: never holds. An empty nav (0 areas, normal on ports with no `point_nav_walkable` seeds, see [nav-sweep-2026-12-20.md](../docs/reference/nav-sweep-2026-12-20.md)) is a minor note; a `.vpk` with **no `.nav` file at all** is a review note saying so; a nav with areas is a minor summary, or a review note when a spawn or site is off the main island. JSON for both in the run folder. 15 min limit each; a tool that is missing, can't run (no Source 2 Viewer CLI: exit 2) or times out is a minor "not run" note. Unit tested (`tests/test_compiled_checks.py`: a compiledcheck stand-in, the real navcheck on VPKs written by the test); not yet run inside a real autoport build | - |
| Last | Steam Workshop description | Writes `<addon> STEAM DESCRIPTION.txt` in the content addon folder (from `templates/`), with a Music list from `sounds/port_music/credits.txt` when `coursemusic.py` added songs; never overwrites a hand-edited one |

Water materials become `anubis/anubis_water_canal`.

## What gets noted

Everything found about a map goes to **`C:\source1\cs2port\logs\autoport\<date>.log`** and to **`logs\autoport\cleanup_list.md`**, the current list for every map not yet closed.

| Kind | Examples | Holds the build? |
|---|---|---|
| `error` | Failed step, crash, watchdog kill, bad BSP | Yes |
| `missing` | Failed models, textures with no source, lost outputs, compile errors, dropped displacements, compiled references that resolve nowhere (compiledcheck) | Yes (`--allow-missing` lets them through) |
| `unknown` | Entity classes that vanished with no known conversion, tool messages or build errors no rule knows, an unknown map type | Yes |
| `io` | Lost finish score, jail audit findings, VScript, unconverted `game_ui`, connections the compiled map lost (compiledcheck) | Yes |
| `minor` | Decals not converted, silent door sounds | No |
| `review` | Author credit, loading screen images, recording the port | No |
| `playtest` | Pop-in, light brightness, physics props | No |

A build can also send a map back to held, if its logs show something new.

## Claude's feedback line

Full instructions for Claude are in [REVIEW.md](REVIEW.md). To start a session, paste the prompt autoport put on your clipboard.

```bash
python C:\source1\cs2port\autoport\autoport.py review list
```

```bash
python C:\source1\cs2port\autoport\autoport.py review ready ttt_x --note "restored the missing model"
```

For a change that doesn't need the full build, add a mode to a rebuild. Both mode builds start from the map's current `.vpk`, and use skink52's Hammer arguments:

```bash
python C:\source1\cs2port\autoport\autoport.py review redo ttt_x build --mode entities --note "explosions copied onto props"
```

| `--mode` | When | What it builds | Island17 took |
|---|---|---|---|
| `entities` | Only entities changed | `-entities` with lighting, no world, vis or nav | under 1 min (full: 10–15) |
| `lighting` | Textures or materials changed, no brush moved | `-world` with lighting, no vis or nav | - |
| `full` | Anything moved, the first build | Everything (the default) | - |

`build_maps.ps1` takes the same as queue prefixes (`entities <addon>`, `lighting <addon>`), and does a full build if there is no earlier `.vpk`.

`ready`, `accept`, `redo`, `hold`, `skip` and `close` all need a note, which goes in the log. If no worker is running, the command starts one in its own console, minimised and never activated, so it can't pull you out of a fullscreen game. Closing a window never strands a map.

Only the worker writes map state. Commands go through `work\autoport_state\inbox`, so a review can't collide with a running step.

## Several maps at once (by hand, 9 Nov 2026)

One worker does one map at a time, and stage C is single-threaded Python, so a 12-thread PC sat at ~4% CPU. Five maps ran side by side
from worker folders `C:\source1\cs2port_w2` … `_w5`, each started with `CS2PORT=<folder>` and its own `TEMP`/`TMP`:

- **Shared through links:** `tools`, `autoport`, `assets`, `logs` (junctions to `C:\source1\cs2port`), `existing_ports.txt` (a hard link:
  `ports.py add` and `build_maps.ps1` rewrite it in place). Own: `work` (state, lock, inbox, root), `queue.txt`.
- **Copies with locks:** `run_import.bat` (own `PORT`) and `run_fixrefs.bat` both take `C:\source1\cs2port\import.lock` (they run inside
  CS2's `import_scripts` folder); `build_maps.ps1` is a wrapper that waits for `build.lock` and for no running resourcecompiler (a build uses
  10 threads), then calls the main one. Each wait prints a line, so the watchdog sees activity.
- **Traps hit:** BSPSource writes `%TEMP%\autoport_bspsrc.log`, so workers sharing TEMP failed prep ("being used by another process");
  `run_fixrefs.bat` missing from a worker folder left the gibs unimported; `lighting.py` needed > 6 GB for one big open region (now chunked);
  the vis-budget kill takes the wrapper down before its `finally`, so the build lock stayed and the next builds waited on nobody (the lock now
  holds the owner's pid, and a dead owner's lock counts as free). The main worker's own `build_maps.ps1` takes no lock, so its builds overlapped
  the others', ran slower and two maps hit the 20 min vis budget and were rebuilt with lean hints: run every map from a worker folder.
- Start a worker for a held map by posting to its inbox (`common.post_command`) and running `autoport.py serve --no-wait` under the
  watchdog yourself; `review` would start a separate minimised one.

Prep for five maps took about 1.5 hours in parallel (stage C 6–50 min each, several NEED reruns); builds took turns at ~13 min each.

## Hang protection and the live view

[watchdog.py](watchdog.py) wraps every long step. A process tree counts as active while it uses CPU, writes data, starts a process or changes its log.

| Trigger | Limit | Result |
|---|---|---|
| No activity | 10 min for most steps, 15 for import, 30 for builds | Killed, exit 124, noted as an error |
| Total time | 1–8 hours by step | Killed, exit 125, noted as an error |
| Vis phase in a build | `--vis-budget` | Killed, exit 127, rebuilt with `visfit_lean` |

[monitor.py](monitor.py) is the live window: each map's status and steps, what is running, CPU, disk, idle time against the limit, newest log lines and kills. It only reads, so closing it doesn't affect the run. `run_autoport.bat` opens it, or run `python C:\source1\cs2port\autoport\monitor.py`.

If CS2 or Hammer is open, autoport waits for it to close before editing or building a map, rather than failing.

## Polishing maps ported before autoport

`polish.py` brings an already-ported map up to today's rules without rerunning Stage C, so hand edits stay. It works on the content vmap,
backed up first, and builds nothing:

```bash
python C:\source1\cs2port\autoport\polish.py mg_antique_course mg_lego_course
```

It runs round setup (only the commands a map lacks), fires, respawning props, the entity check, z-fighting, model explosions, lights off walls,
upside-down torches and the bodygroup fix. Round setup also sets any other `sv_airaccelerate` the map's script sends to 2000 (content and
`ports/<addon>/scripts` copies), and on a prefab-split import whose main vmap has no entities it edits `prefabs/<map>/<map>_gameplay.vmap`.
`--only roundcfg` does just the round setup; `--all-ports` takes every `ports/<addon>`. The report,
`logs\autoport\polish_<time>.md`, lists what each map got and what is left for a person.

## Setup on a new PC

- Python 3 with numpy, scipy and Pillow.
- Copy this folder to `C:\source1\cs2port\autoport\`. The launch check warns if it, or `cs2port\tools`, differs from the repo.
- `C:\source1\cs2port\tools\addon_template\content` and `\game`, copied from `<CS2>\content\csgo_addons\addon_template` and `<CS2>\game\csgo_addons\addon_template`.
- A clone of this repo at `C:\source1\cs2mapping` for TTT maps (or set `CS2MAPPING`).
- Paths that differ from these defaults: `python cs2mapping.py init` in the clone writes `cs2mapping.toml`; autoport reads it through `tools\cs2paths.py` (so copy that with `tools\`) and passes the values to every tool it starts. Environment variables still win.
- The rest of [docs/porting/setup.md](../docs/porting/setup.md#one-time-pc-setup). BSPSource runs from its own image in `C:\source1\bspsrc-windows` through [bspsrc.bat](bspsrc.bat), so it needs neither Java 21 nor `setup_bspsrc.sh`.

## In-game check (cs2-map-mcp, 10 Nov 2026)

`ingame_check.py <addon> [<map>]` loads a built map in a running CS2 and reads its console for `--seconds` (map script `echo` /
`Instance.Msg` output included, which console.log lacks), sorts the problem lines into the kinds above and writes
`logs\autoport\ingame\<addon>_ingame_<time>.md`. It talks to CS2 Workshop Tools over VConsole2 (TCP 29000; Steam > Launch CS2 Workshop
Tools, i.e. `-tools`), or to any client started with `-netconport N` (`--netcon N`). If the console drops, the newest crash dump is read.
Exit 0 clean, 1 holds, 2 crash or failed load, 3 no CS2 open. `--launch` starts Workshop Tools minimised and not focused, and stops it after.
autoport runs it after each build with `--ingame` (an open CS2) or `--ingame-launch`; without either flag the `ingame` step does nothing.
Only the console connection has been tried on the real game (10 Nov 2026); map loading, screenshots and movement were tested against a fake
CS2 (`tests/fakecs2.py`). Record a baseline first so stock noise is ignored: `ingame_check.py stock de_dust2 --plain-map --record-baseline`.
`vconsole.py` (`ping`, `send`, `tail`, `wait`), `livetest.py` (playtests, scenarios, route timings, physics probe, player marks) and
`crashdump.py` also stand alone; `mcp_live.py` exposes all of it to `tools/mcp_server.py`. Learned from Rmgs123/cs2-map-mcp (MIT),
written fresh. Tests: `python -m unittest discover -s autoport/tests`.

**CS2 kept awake behind other windows (14 Dec 2026, from cs2-map-mcp v1.5.1).** Every VConsole2 connection now sends `VFCS 1`
("the console window is in front"). With CS2's default `r_vconsole_foregroundforcerender` and `engine_no_focus_sleep_vconsole_suppress`
the engine then renders, finishes map loads and runs its client while another window has the focus or the game is minimised; without it an
unfocused CS2 stops at the loading screen (cs2-map-mcp measured this; `engine_no_focus_sleep 0` doesn't help). That is the likely cause of
the "console closed during the load" result on de_dust2 and Sprawl (guide section 9): retest `ingame_check.py` with CS2 minimised. Nothing
is focused or restored; keyboard and mouse still go to the window in front. `Console(awake=False)` / `vconsole.py --no-awake` turn it off.
Unit tested against the fake CS2; not yet seen on the real game.

## Files

| File | Job |
|---|---|
| `autoport.py` | The steps, the worker and the command line |
| `launch.py` | Map list, finding BSPs, duplicate search, PC checks, confirmation |
| `profiles.py` | Map types, their extra steps, how tool messages are sorted |
| `review.py` | The `review` commands |
| `common.py` | Paths (environment variables, filled from `cs2mapping.toml` through `tools/cs2paths.py` when the environment leaves them unset), the dated log, map state |
| `watchdog.py`, `monitor.py` | Hang protection and the live window |
| `pclocal.py`, `bspsrc.bat`, `run_autoport.bat` | Copying files to the PC, BSPSource's command line, the double-click launcher. `pclocal.py root <addon>` makes the working root and checks that `content\<addon>` is a junction to exactly that addon (anything else there stops it); `pclocal.py deliver <manifest> [--force] [--dry-run]` refuses destinations outside the CS2 install and the Source 1 workspace, checks every copy against its source and records the run; `pclocal.py apply <addon> [--dry-run]` backs up and checks every file before overwriting it and records the run; `pclocal.py rollback <addon> [--dry-run]` undoes it ([file-safety.md](../docs/reference/file-safety.md)) |
| `vconsole.py` | VConsole2 client (CS2 console over TCP 29000): send commands, read output, wait for a line |
| `cs2live.py` | The running CS2: find it, launch it minimised (only when asked), load a map, screenshots, reset, stop what it launched |
| `livetest.py` | Bot playtests, scripted scenarios, route walking and timings, physics probe, player marks |
| `crashdump.py` | Newest CS2 minidump and its essentials |
| `ingame_check.py` | The in-game check (above); `run_for_autoport` is the autoport `ingame` step |
| `mcp_live.py` | The live-game tools for `tools/mcp_server.py` (`MCP_TOOLS`) |
| `tests/` | Unit tests against a fake CS2 console (`fakecs2.py`) |
| `REVIEW.md` | Instructions for Claude when reviewing a held map |
