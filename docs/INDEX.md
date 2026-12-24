# Index: find anything in this repo

One page that points at everything, for people and for AI agents. Nothing is explained here: each line links to the page that does.
The same map as data, for scripts and agents, is [index.json](index.json) (built by `python ci/docs_index.py` from the files it names;
one entry per line, so `grep` works on it). New here? Start with [CAPABILITIES.md](../CAPABILITIES.md) (what it can do, no coding
needed), then [QUICKSTART.md](../QUICKSTART.md).

**Jump to:** [Known issues and fixes](#known-issues-and-fixes) · [Asset galleries](#asset-galleries) · [Scripts (cs_script)](#scripts-cs_script) ·
[Porting CS:GO maps](#porting-csgo-maps) · [Map generation and original addons](#map-generation-and-original-addons) ·
[Projects](#projects) · [Reference](#reference) · [For AI agents](#for-ai-agents)

## Known issues and fixes

| | |
|---|---|
| [docs/reference/cs2-gotchas.md](reference/cs2-gotchas.md) | **What breaks in CS2 and the fix.** Start from what you saw: [by symptom](reference/cs2-gotchas.md#by-symptom), or `python cs2mapping.py gotcha <words>` (ranks every row, with a short id each: [data/gotchas.json](../data/gotchas.json)). By area: [importer](reference/cs2-gotchas.md#valves-importer), [models and weapons](reference/cs2-gotchas.md#models-modeldoc-and-weapons), [lighting and materials](reference/cs2-gotchas.md#lighting-materials-and-rendering), [sky and world](reference/cs2-gotchas.md#sky-and-world), [vis and compile](reference/cs2-gotchas.md#vis-and-compile), [entities](reference/cs2-gotchas.md#entities-that-changed-or-vanished), [sound](reference/cs2-gotchas.md#sound), [scripts, players and rounds](reference/cs2-gotchas.md#scripts-players-rounds-and-plugins), [HUD, radar and Workshop](reference/cs2-gotchas.md#hud-radar-loading-screens-and-workshop), [Hammer and workflow](reference/cs2-gotchas.md#hammer-and-workflow); dated single findings follow those |
| [docs/reference/cs_script-notes.md](reference/cs_script-notes.md) | cs_script patterns and traps: wiring, input, moving things, weapons, rounds, HUD, performance, testing |
| [docs/porting/scripted-movers.md](porting/scripted-movers.md) | Moving walls and trains that trap players in CS2: the scripted fix, by hand or with an AI assistant |
| [ports/README.md](../ports/README.md) | Every port and its state; each `ports/<map>/README.md` lists that map's open issues ; `python tools/openissues.py` lists them all with the pass that fixes each (`--plan`: commands per port, `--stale`: README lines already fixed) |
| [autoport/REVIEW.md](../autoport/REVIEW.md) | Why autoport held a map, and what past ports needed |
| [docs/reference/external-tools.md](reference/external-tools.md) | Outside tools (BSPSource, Source 2 Viewer, Hammer5Tools, ...) and their traps |
| [docs/reference/compatibility.md](reference/compatibility.md#known-limits) | Known limits of the checks: what "tested" does and does not prove |
| [CAPABILITIES.md](../CAPABILITIES.md#what-it-cant-do) | What the toolkit can't do |

## Asset galleries

Pictures of everything converted so far. Rights: the Workshop authors keep theirs; read
[the player model rights note](creation/gmod-playermodels.md#rights) before using any of them outside local tests.

| | |
|---|---|
| [Player models by pack](../create/playermodels/PACKGALLERY.md) | Every converted GMod player model, grouped by franchise, then Workshop pack |
| [Player models A to Z](../create/playermodels/GALLERY.md) | The same cards by model name |
| [Player model table](../create/playermodels/MODELS.md) | CS2 path, triangles, fit warnings and batch of each model; how to use one in a map |
| [Hats and accessories](../create/hats/HATS.md) | Every converted hat with its id, for picking hats for a server |
| [create/playermodels/catalog.json](../create/playermodels/catalog.json), [create/hats/catalog.json](../create/hats/catalog.json) | The same lists as data (what the galleries are generated from) |
| [mg_trenchwarfare assets](../projects/trenchwarfare-cs2/docs/ASSETS.md), [IRONFRAME models](../projects/ironframe-cs2/docs/MODELS.md) | One project's own props and models |

How they are made: [docs/creation/gmod-playermodels.md](creation/gmod-playermodels.md), [docs/creation/gmod-hats.md](creation/gmod-hats.md),
[docs/creation/models.md](creation/models.md) (props, procedural and voxel models).

## Scripts (cs_script)

| | |
|---|---|
| [docs/reference/cs_script-notes.md](reference/cs_script-notes.md) | How to do things in cs_script, and what does not work |
| [create/test/README.md](../create/test/README.md) | The checks every script goes through: typings lookup and strict call check (`api.py`), type check, mock engine |
| [create/README.md, Scripts](../create/README.md#scripts-cs_script) | The script build template and shared script helpers |
| [docs/creation/guide.md, The script](creation/guide.md#4-the-script) | How the original addons' scripts are laid out |
| [docs/creation/lessons-generated-map.md](creation/lessons-generated-map.md) | Ten lessons from overhauling a generated 64-player map, and what the first game found that no check had |
| [docs/creation/guide.md, Spawns](creation/guide.md#spawns) | Spawn counts, priority tiers, 128 u spacing, hostages, bomb site A/B keys, DM / arms race spawn generator (`create/gen_gameplay.py`) |
| [docs/creation/hud.md](creation/hud.md) | Panorama HUDs, overlays, loading screens; [radar](creation/hud.md#radar-minimap) (`tools/radar.py`: two-floor radars with `split_z` / `verticalsections`, bomb site markers) |
| `ports/<map>/scripts/*.js` | Each ported map's own scripts (listed in its README) |
| [scripts/README.md](../scripts/README.md) | Not cs_script: the Windows batch and Python runners for importing and building on the PC |

## Porting CS:GO maps

| | |
|---|---|
| [autoport/README.md](../autoport/README.md) | **The normal way to port**: name the maps, it runs every stage and builds the good ones |
| [docs/porting/pipeline.md](porting/pipeline.md) | The pipeline reference: stages A to D and every automatic fix ([quick start for an agent](porting/pipeline.md#quick-start-for-an-agent-by-hand)) |
| [tools/README.md](../tools/README.md) | Every pipeline tool with its usage line; pre-build lints: `mapsanity.py` (spawns, lighting, bomb sites / places, nav markup, detail props), `mapcheck.py` (FGD classes and I/O, OnPlayerUse, .vts, mover damage), `csgocompat.py --json` (dangling filters, grenade subclass_name, entity hints); `navseed.py` (nav seeds under the spawns of a port whose nav compiles empty) |
| [docs/porting/conventions.md](porting/conventions.md) | House rules: naming, credits, lights, multi-arena maps |
| [docs/porting/setup.md](porting/setup.md) | Setting up a PC; which repo file goes where |
| [docs/porting/manual-workflow.md](porting/manual-workflow.md) | The by-hand method the pipeline replaced |
| [docs/reference/engine-diff-csgo-cs2.md](reference/engine-diff-csgo-cs2.md) | CS:GO vs CS2 entity classes, inputs, outputs and convars by DLL string scan (`tools/dlldiff.py`); after a compile, `tools/compiledcheck.py` checks the VPK against its vmap and `tools/navcheck.py` checks its bot nav (islands, drops, ladders, spawns and sites on the main island) (autoport runs both after each build); the 20 Dec sweep of every built map: [nav-sweep-2026-12-20.md](reference/nav-sweep-2026-12-20.md), repeatable with `tools/sweep.py navcheck` (also `mapsanity`, `compiledcheck`) |
| [pipeline.md, Soundscapes](porting/pipeline.md#stage-c-fixes-automatic-the-importers-main-vmap-is-keyvalues2-text-and-is-saved-back-as-binary) | Map ambience: env_soundscape → Valve's csgo_mega parent + child events (`tools/soundscape.py`; `show` previews a map's soundscapes) |
| [ports/README.md](../ports/README.md) | One folder per ported map |
| [create/README.md, Compiled CS2 files](../create/README.md#compiled-cs2-files-s2) | **Reading compiled files** (`*_c` from the game's or an addon's VPK): `create/s2/kv3bin.py` (Python, any KV3 version, LZ4/zstd, RERL references, `--vpk` report) and `create/s2/kv3.mjs` (Node); `tools/vmatc.py` (vmat_c to vmat), `tools/kv3text.py` (their text dumps); `create/s2/kv3write.py` builds test fixtures. Unit tested on synthetic fixtures |

## Map generation and original addons

| | |
|---|---|
| [docs/creation/guide.md](creation/guide.md) | How the original minigames are built, start to finish ([writing the map without Hammer](creation/guide.md#2-writing-the-map-without-hammer), [image-driven terrain](creation/guide.md#10-image-driven-terrain-11-nov-2026-unit-tested-not-yet-compiled-into-a-map), [map checks](creation/guide.md#11-map-checks-from-cs2-map-mcp-v151-14-dec-2026-unit-tested-run-read-only-on-real-maps)) |
| [create/README.md, Maps](../create/README.md#maps-vmap) | The map generators: `.vmap` read/write, primitives, rooms, buildings, streets, gameplay layouts, lighting presets |
| [create/starter/README.md](../create/starter/README.md) | The starter project `python cs2mapping.py new-project <name>` copies |
| [docs/creation/models.md](creation/models.md), [smartprops.md](creation/smartprops.md), [sound.md](creation/sound.md), [custom-weapons.md](creation/custom-weapons.md) | Props and models, SmartProps, sound, weapons |
| [docs/creation/map-server-hooks.md](creation/map-server-hooks.md) | Map hooks: how a map script reports events to a server plugin and wears skins from a server shop; protocol, safety rules, testing, checklist for a new map |
| [docs/creation/key-art.md](creation/key-art.md) | Cover art: loading screens, Workshop thumbnail and gallery pictures rendered in Blender from the real map and models |
| [docs/creation/workshop.md](creation/workshop.md) | Publishing to the Workshop, licence files; `tools/release.py` plans a one-map release addon and flags files outside the Workshop VPK folders |
| [docs/creation/vmapmerge.md](creation/vmapmerge.md) | Merging a regenerated map with Hammer edits (`tools/vmapmerge.py`, 3-way by node GUID) |
| [docs/creation/competitive-analysis.md](creation/competitive-analysis.md) | Movement numbers, crouch-jump reach and first-contact timing, territory balance, line of scrimmage, site timings and layout topology metrics (`create/movement.py`, `create/spread.py`, `create/layout_metrics.py`) |
| [create/README.md, Maps](../create/README.md#maps-vmap) (`clearance.py`, `autoclip.py`) | Player clearance lint (stairs, slopes, doors, ceilings), auto player clip over stairs and rails, cover-height blocks |

## Projects

The original addons, each in `projects/<name>/`, are listed with their state in the [README's project table](../README.md#projects);
the AI routing table (what the user says, which folder, what to read first) is in [CLAUDE.md](../CLAUDE.md#start-here-which-project).

## Reference

[compatibility.md](reference/compatibility.md) (what "tested" means) · [file-safety.md](reference/file-safety.md) (what each tool overwrites, backups) ·
[ai-workflow.md](reference/ai-workflow.md) (working with an AI agent, [prompt cookbook](reference/ai-workflow.md#prompt-cookbook)) ·
[engineering-notes.md](reference/engineering-notes.md) (settings, dependencies) · [ci/README.md](../ci/README.md) (the repo checks) ·
[CHANGELOG.md](../CHANGELOG.md) (dated history) ·
`python tools/valvenotes.py` (CS2 release-note lines naming things the repo never mentions) ·
[research-backlog-2026-12-20.md](reference/research-backlog-2026-12-20.md) (round 2 findings not built yet, the next batch) and [research-backlog-2026-12-19.md](reference/research-backlog-2026-12-19.md) (web findings not built yet)

## For AI agents

- Rules: [CLAUDE.md](../CLAUDE.md) (AGENTS.md, GEMINI.md, `.cursorrules` and Copilot's file point there). Project snapshot: `python create/context.py <project>` (a project, port or map name: `mg_hellescape`, `cs16_dust2`).
- Routing, the doc list with sizes, the section titles of every big doc, every indexed tool with its job, the gotcha sections and the galleries:
  [index.json](index.json). Look a tool up there (or in its folder's README) before writing a new one.
- **Don't read a big file whole.** These are over 40 KB; list the sections with `grep -n "^## " <file>`, then read the one you need
  (or `grep -n -i <word>`):

| File | Size | Find things in it by |
|---|---|---|
| [docs/reference/cs2-gotchas.md](reference/cs2-gotchas.md) | ~170 KB | `python cs2mapping.py gotcha <words>` (symptom, entity, key or error text), or a section (area) then `grep -i` |
| [docs/porting/pipeline.md](porting/pipeline.md) | ~85 KB | the step key: each stage C step and stage D pass is a row or heading |
| [docs/creation/gmod-playermodels.md](creation/gmod-playermodels.md) | ~90 KB | "Current process" first; the rest is history and notes |
| [docs/reference/cs_script-notes.md](reference/cs_script-notes.md) | ~50 KB | section; the API itself: `python create/test/api.py <word>` |
| [tools/README.md](../tools/README.md), [create/README.md](../create/README.md) | ~40-50 KB | the file name (one table row each), or the `tools` list in index.json |
| [docs/creation/guide.md](creation/guide.md), [create/hats/HATS.md](../create/hats/HATS.md) | ~40-50 KB | numbered section; hat id |
| [CHANGELOG.md](../CHANGELOG.md) | ~200 KB | `grep "\[area\]"` or a date: newest first, one line each |
| `create/playermodels/pages/*`, `batches/*` | up to 1 MB each | never read: query `create/playermodels/catalog.json` instead |
| `projects/<name>/` STATUS / NOTES files | up to 170 KB | their "Resume here" section; `python create/context.py <project>` names it |
| a `.vmap` | MBs | never read: `python tools/mapdigest.py <map.vmap> --summary` |
