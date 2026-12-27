# cs2mapping

Everything skink52 and Claude have worked out about **making Counter-Strike 2 maps with an AI agent**, in one place:
**porting** CS:GO maps to CS2 (mainly `mg_` minigames, plus jailbreak and a few `de_` maps) and **creating** original CS2 addons
(script-driven minigames, generated maps, models, HUDs, weapons, sound). Formerly `cs2portdocs`.

> **AI-generated code.** The scripts and most of the write-ups in this repo were produced by Claude, an AI agent, working with skink52.
> They aren't hand-written code, so please don't read them as a showcase of anyone's own programming. They're shared because the knowledge in them is useful.

> **A ported map is not a finished map.** The pipeline gets a CS:GO map most of the way to CS2: it loads, plays and builds. It does not make it
> Workshop-ready. Every port still needs a person to load it and look: lighting and shadows, materials and shaders that did not carry over,
> skyboxes (maps with several arenas especially), collisions, map logic that CS2 handles differently, the loading screen and the Steam
> description. Multi-game and scripted maps need the most. The tools list what they could not check; they cannot see the map.

**New here? Read [CAPABILITIES.md](CAPABILITIES.md)** — a plain-language list of everything this toolkit can do, no coding knowledge needed —
then [QUICKSTART.md](QUICKSTART.md): port one map, or start your own map with a script, step by step.
**Looking for something?** [docs/INDEX.md](docs/INDEX.md) points at everything on one page:
[known issues and fixes](docs/INDEX.md#known-issues-and-fixes) · [asset galleries](docs/INDEX.md#asset-galleries) (player models, hats) ·
[scripts](docs/INDEX.md#scripts-cs_script) · [porting](docs/INDEX.md#porting-csgo-maps) · [map generation](docs/INDEX.md#map-generation-and-original-addons).
To set up a PC: `setup.bat` (Python environment and packages), then `python cs2mapping.py init` and `python cs2mapping.py doctor` ([setup](docs/porting/setup.md#requirements)).

## How the pieces fit

```mermaid
flowchart LR
    bsp[/"CS:GO map (.bsp)"/] --> autoport["autoport/<br/>unattended runs, checks, hold or build"]
    autoport --> tools["tools/<br/>pipeline: stages A, C, D, checks"]
    autoport --> scripts["scripts/<br/>Valve importer, command-line build"]
    tools --> addon[("CS2 addon<br/>content + game folders")]
    scripts --> addon
    tools -. "record of each port" .-> ports["ports/<br/>one folder per port: README, cleanup log, scripts"]
    create["create/<br/>creation toolkit, script checks"] --> projects["projects/<br/>one folder per original addon"]
    starter["create/starter/"] -- "cs2mapping.py new-project" --> projects
    projects --> addon
    create -. "create/test checks the scripts of" .-> ports
    front["cs2mapping.py<br/>init, doctor, check, new-project"] -. "sets up and checks" .-> autoport
    front -.-> projects
```

A CS:GO map goes through **autoport**, which runs the **tools/** pipeline and the PC batch files in **scripts/** and leaves a
CS2 addon plus a record in **ports/**. Original addons live in **projects/**, built with the **create/** toolkit, and a new one
starts from `python cs2mapping.py new-project`. Every script in either half is checked against Valve's typings by `create/test/`.
**cs2mapping.py** sets the PC up (`init`, `doctor`) and runs the repo checks; **docs/** explains each part.

## Porting CS:GO maps to CS2

| | |
|---|---|
| [docs/porting/pipeline.md](docs/porting/pipeline.md) | The cs2port pipeline: stages A–D, who does what, every automatic fix |
| [docs/porting/conventions.md](docs/porting/conventions.md) | House rules: naming, credits, lights, lasers, radar, vis, multi-arena maps |
| [docs/porting/setup.md](docs/porting/setup.md) | Which repo file goes where on the PC |
| [docs/porting/manual-workflow.md](docs/porting/manual-workflow.md) | The by-hand method the pipeline replaced |
| [`tools/`](tools/README.md) | The pipeline (Python, runs on the PC through autoport or Claude Code, or in Claude's cloud workspace): decompile prep, Hammer-save fix, `.vmap` editing, post-import fixes, radar, sky, vis, lights, overlays, texture scales, map previews. [tools/README.md](tools/README.md) is the index of every tool with its usage line |
| [`scripts/`](scripts/README.md) | PC-side runners: import, command-line build, post-import cleanup, model import, unattended import→build |
| [`autoport/`](autoport/README.md) | **The normal way to port.** Paste map names; it runs every stage on the PC with each map type's extra steps (TTT, course, jailbreak), checks each map (entities, z-fighting, gibs, build logs), builds the good ones and holds the rest for Claude, who marks them ready to build. Hang watchdog, live monitor window, dated log |
| [`ports/`](ports) | One folder per ported map: status, Workshop link, fixes, open issues, cleanup log, the map's cs_script files |
| [`data/`](data/README.md) | `existing_ports.txt` (which maps have CS2 ports, by whom) and the queue files |
| [`legacy/`](legacy/README.md) | Helpers from the early manual ports |

## Creating original CS2 addons

| | |
|---|---|
| [docs/creation/guide.md](docs/creation/guide.md) | How the original minigames are built: project shape, writing the map, world layout, the script, assets, testing, delivery |
| [docs/creation/models.md](docs/creation/models.md) | Props from GLB files, procedural props with baked textures, stock materials, voxel models, CS:GO player models rebuilt as CS2 agents, animated rigs |
| [docs/creation/hud.md](docs/creation/hud.md) | Panorama HUDs (`custom_hud_layout`), screen overlays, loading screens, map icons, radar |
| [docs/creation/custom-weapons.md](docs/creation/custom-weapons.md) | New weapons without plugins: `weapons.vdata` override, rigging models onto stock weapon skeletons, scopes |
| [docs/creation/sound.md](docs/creation/sound.md) | Sound events, music, loops, synthesised audio |
| [docs/creation/workshop.md](docs/creation/workshop.md) | Publishing, Workshop limits, keeping content safe to publish |
| [`create/`](create/README.md) | The creation toolkit (index in [create/README.md](create/README.md)): lossless vmap read/write and map generation, mesh writer/checker, GLB→prop, procedural props, stock textures, voxel models, HUD/loading-screen/sky/sound generators and checkers. Subfolders: [`create/test/`](create/test) (cs_script type-check and mock engine), [`create/build/`](create/build) (script build template), [`create/anim/`](create/anim) (mocap retarget, IK, joint validator, rig vmdl writer), [`create/s2/`](create/s2) (compiled-resource readers), [`create/playermodels/`](create/playermodels/README.md) (GMod player models → CS2), [`create/hats/`](create/hats/README.md) (GMod hats → CS2 hats that bone-merge onto any player) |
| [Weapon gallery](create/playermodels/WEAPONS.md), [uniforms and tanks](create/playermodels/SHOP.md), [player models](create/playermodels/GALLERY.md) | Pictures of the weapon skins, uniforms, tank paints and player models made here |
| [`tools/weapons/`](tools/README.md#weapons-the-custom-weapon-builder-creation-not-porting) | The weapon builder (FBX/GLB → rigged CS2 weapon) |

## Reference (both)

| | |
|---|---|
| [docs/reference/cs2-gotchas.md](docs/reference/cs2-gotchas.md) | What breaks in CS2 and the fix: importer, models, lighting, vis, entities, sound, players, Workshop |
| [docs/reference/cs_script-notes.md](docs/reference/cs_script-notes.md) | cs_script patterns: wiring, input, movement, weapons, kills/rounds, cameras, prop pools, HUD API, performance, testing |
| [docs/reference/external-tools.md](docs/reference/external-tools.md) | Outside tools and references (Valve, BSPSource, Source 2 Viewer, Hammer5Tools, cs2-slop-porting, mocap, …) and their traps |
| [docs/reference/ai-workflow.md](docs/reference/ai-workflow.md) | Working with Claude: who does what, house rules, transfer limits, unattended runs, verifying without the game, and a [prompt cookbook](docs/reference/ai-workflow.md#prompt-cookbook) of ready-to-paste prompts. Other assistants: [AGENTS.md](AGENTS.md), [GEMINI.md](GEMINI.md), `.cursorrules` and [.github/copilot-instructions.md](.github/copilot-instructions.md) point to the same rules in [CLAUDE.md](CLAUDE.md) |
| [docs/reference/compatibility.md](docs/reference/compatibility.md) | What "tested" means here (unit tested, simulated, compiled, in-game verified, playtested), what CI covers, the versions last run with |
| [docs/reference/file-safety.md](docs/reference/file-safety.md) | What each tool overwrites or deletes, its backups, dry runs, and how to roll back |
| [docs/reference/engineering-notes.md](docs/reference/engineering-notes.md) | Path settings and environment variables, dependencies, and the proposals for one settings file, one command and releases |
| [`cs2mapping.py`](cs2mapping.py) | `python cs2mapping.py init`: write `cs2mapping.toml`, the one settings file (CS2 found through Steam, each other folder asked for). `doctor`: is this PC set up (Python, packages, paths, Valve's tools, PC copy against the clone), and where to download each missing tool? `check` and `test` run what CI runs. `new-project <name>`: a new original addon in `projects/<name>/` from the starter template. `project-report <project> [--vmap FILE]`: one read-only report on a project or port from the three helpers below. `gotcha <words>`: look a symptom or error line up in the CS2 gotchas (best rows first, each with its section and short id) |
| [`create/context.py`](create/context.py), [`create/test/api.py`](create/test/api.py), [`tools/mapdigest.py`](tools/mapdigest.py), [`tools/jsapi.py`](tools/jsapi.py) | For working with an AI agent: a project snapshot; a lookup of Valve's cs_script typings (is it there, its parameters, is it deprecated, what replaces it, an example from this repo) and a strict check of a script's calls; a `.vmap`'s entities, references and wiring without geometry; and the tool that moves a script off deprecated calls |
| [`requirements/`](requirements) / [`ci/`](ci/README.md) | pip lists per area (porting, creation, models) with the versions last run with; the repo checks CI runs |
| [CHANGELOG.md](CHANGELOG.md) | Dated history, newest first |

## What is *not* here

No map content: no BSPs, decompiled VMFs, `.vmap` files, or textures, models and sounds taken from the original maps. Those belong to the original mappers
(each port credits them in its loading screen: "original map by &lt;author&gt; cs2 port by skink52"). Valve's own import scripts aren't copied either;
[`scripts/make_import_map_auto.py`](scripts/make_import_map_auto.py) patches your local copy instead.

## Licence

Free for non-commercial use: copy, change, share and run anything here, including the tools, docs and cs_script files, and on game servers (donation/VIP servers are fine). Not to be sold, paywalled or built into a paid product or service. Code and docs: [PolyForm Noncommercial 1.0.0](LICENSE); art, sounds and maps: [CC BY-NC 4.0](LICENSE-CC-BY-NC-4.0.txt). Versions before 30 Oct 2026 were MIT.
It covers this repo's own work only (Hellmatch's Freedoom-derived content stays under Freedoom's licence; `create/s2/vendor/meshoptimizer` is MIT and `create/fonts`' Cinzel is under the SIL Open Font License, each with its licence file alongside). Valve's tools and files (the import scripts `scripts/` runs alongside, `create/test/point_script.d.ts`), and the original maps,
assets and sounds credited in each port, belong to their owners.

## Projects

Each original addon lives in [`projects/`](projects), with its full history (merged here in Nov 2026; the old repos are archived and point here).

| Project | Folder | Status |
|---|---|---|
| Hellmatch CS2 (mg_hellmatch): Doom-style deathmatch from Freedoom's levels, 4 arenas × 16 players, entirely in cs_script (Freedoom content under [its own licence](projects/hellmatch-cs2/FREEDOOM_LICENSE.txt)) | [projects/hellmatch-cs2](projects/hellmatch-cs2) | **Active**: 64-player optimisation (v0.2.3) deployed 30 Nov, full-server test open ([STATUS](projects/hellmatch-cs2/docs/STATUS.md)) |
| Hellmatch ZE (mg_hellescape): zombie escape on Freedoom single-player levels, T and CT arenas side by side, the dead return as monsters in the other side's arena (Freedoom content under [its own licence](projects/hellmatch-ze-cs2/FREEDOOM_LICENSE.txt)) | [projects/hellmatch-ze-cs2](projects/hellmatch-ze-cs2) | **Complete** (19 Nov), awaiting its first playtest ([STATUS](projects/hellmatch-ze-cs2/docs/STATUS.md)) |
| Space Racer (mg_space_racer, plus the mg_neon_racer and mg_depth_racer themes): 32-car anti-grav racer with generated tracks | [projects/space-racer-cs2](projects/space-racer-cs2) | **Active**: v0.7.2 HUD fixes for the live server (24 Nov) ([CHANGELOG](projects/space-racer-cs2/CHANGELOG.md)) |
| mg_trenchwarfare: WW1 trenches with procedural props, mortars, biplanes and custom rifles | [projects/trenchwarfare-cs2](projects/trenchwarfare-cs2) | **Active**: HUD failsafe deployed 13 Dec ([NOTES](projects/trenchwarfare-cs2/NOTES.md)) |
| mg_monsoon: second battle map of the mg_trenchwarfare series (Vietnam valley, helicopters, howitzer and rocket batteries, Conquest) | [projects/monsoon-cs2](projects/monsoon-cs2/) | **Paused**: compiled build ready for playtest 2 (13 Nov) ([NOTES](projects/monsoon-cs2/NOTES.md)) |
| Puppet Brawl (mg_cs2_fighter): 2.5D fighting game with mocap-based animation | [projects/cs2-fighter](projects/cs2-fighter) | **Paused**: no work since 5 Nov; the current code is on the `archive/cs2-fighter-anim-v3` branch ([README](projects/cs2-fighter/README.md)) |
| TTT for CS2: drop-in Trouble in Terrorist Town cs_script for any map | [projects/cs2mapTTT](projects/cs2mapTTT) | **Complete**: playtested (2 Nov) and in use on the `ttt_` ports; open checks in [TESTING](projects/cs2mapTTT/TESTING.md) |
| CS 1.6 in CS2 (cs16_dust2, cs16_train, cs16_nuke: one map per addon; the combined mg_cs16 is retired): 1.6 maps and rules in CS2 | [projects/cs21.6](projects/cs21.6) | **Active**: r17 deployed 8 Dec, in-game checks pending ([STATUS](projects/cs21.6/docs/STATUS.md)) |
| IRONFRAME (mg_ironframe_dunes / _sprawl / _orbital): 64-player Armored Core style mech combat, saved progression on the minigame server (SlimeMG IronFrame module), AI fill and co-op sorties | [projects/ironframe-cs2](projects/ironframe-cs2) | **Active**: server readiness tracker, GOTV memory fix (24 Nov) ([STATUS](projects/ironframe-cs2/docs/STATUS.md)) |
| Nanite Temple (mg_nanite_temple): 64-player roguelike, squads through randomised temple vaults into one showdown arena, CS2 gunplay and buy menu kept | [projects/cs2-roguelike](projects/cs2-roguelike) | **Paused**: v0.1.0 generated and mock-tested, first CS2 compile pending (3 Nov) ([DESIGN](projects/cs2-roguelike/docs/DESIGN.md)) |
| The ported maps | [ports/](ports/README.md) | Each port's own README |

Status words: **Active** = worked on in the last four weeks, or deployed and waiting on a test; **Paused** = stopped with work
left; **Complete** = finished by its own notes (a playtest may still be pending). Each is taken from the project's own STATUS /
NOTES / README file, which is where to look for more; update the row when a project's state changes.
