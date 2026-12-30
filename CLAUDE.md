# Instructions for Claude sessions working on this repo

This repo (`cs2mapping`, formerly `cs2portdocs`) is the shared memory for skink52's CS2 mapping: CS:GO → CS2 ports (the cs2port pipeline,
the PC runners, the per-map records) and original CS2 addons (the creation toolkit and guides), plus what was learned along the way. Keep it current. If you change the pipeline, fix a port, or discover a CS2 behaviour, record it here
in the same session.

## Start here: which project?

The user names a project ("work out of cs2mapping, we're on TTT maps"). Find it below, run `python create/context.py <project>` for a
snapshot of where it stands (resume notes, uncommitted work, scripts, tests, and which section of which document to open), then read
the project's own instructions file and work in that folder. The snapshot is a map of where to look, not a substitute for the section it points at.
One clone of this repo covers everything; there are no other repos to clone or push.
Not a project, or looking for a doc or tool: [docs/INDEX.md](docs/INDEX.md) (one page of pointers) and `docs/index.json` (the same as data:
routes, every doc with its size and the section titles of the big ones, every indexed tool with its job, the gotcha sections, the galleries;
refresh with `python ci/docs_index.py`). Files over 40 KB (gotchas, pipeline.md, the tool indexes, STATUS/NOTES files): list the sections
with `grep -n "^## "` and read only the one you need; never read the gallery `pages/` or `batches/` files or a `.vmap` whole.
On the PC, Claude Code runs from `C:\source1` and reaches CS2, `C:\source2` and the addon folders through `C:\source1\links\` junctions
([docs/porting/setup.md](docs/porting/setup.md#claude-code-on-the-pc-one-folder)). Never search recursively over `links\cs2_root` or `links\csgo`.

| User says | Folder | Read first | Maps (addon names) |
|---|---|---|---|
| TTT, TTT script, ttt_ maps | `projects/cs2mapTTT/` (the script) + `ports/ttt_*/` (map ports) | `projects/cs2mapTTT/CLAUDE.md` | `ttt_*` (the ports) |
| Hellmatch, FreeDM, Freedoom DM | `projects/hellmatch-cs2/` | `projects/hellmatch-cs2/docs/STATUS.md` | `mg_hellmatch` |
| Hellmatch ZE, zombie escape, mg_hellescape | `projects/hellmatch-ze-cs2/` (standalone; never edits hellmatch-cs2) | `projects/hellmatch-ze-cs2/docs/STATUS.md` (Resume here), `projects/hellmatch-cs2/docs/ZE_DESIGN.md` | `mg_hellescape` |
| Space Racer, Neon Racer, Depth Racer, racing | `projects/space-racer-cs2/` (themes via `SPR_THEME`) | `projects/space-racer-cs2/README.md`, `docs/DESIGN.md` | `mg_space_racer`, `mg_neon_racer`, `mg_depth_racer` |
| Puppet Brawl, fighter, fighting game | `projects/cs2-fighter/` | `projects/cs2-fighter/README.md` | `mg_cs2_fighter` |
| Trench warfare, WW1, mg_trenchwarfare, custom rifles | `projects/trenchwarfare-cs2/` | `projects/trenchwarfare-cs2/NOTES.md` | `mg_trenchwarfare` |
| Monsoon, mg_monsoon, valley map, helicopters + firebase, the second battle map | `projects/monsoon-cs2/` | `projects/monsoon-cs2/NOTES.md` (Resume here), `docs/DESIGN.md` | `mg_monsoon` |
| Warfare mode, WarfareMode, map hooks to a server plugin, the server shop for the battle maps (skins bought with server credits) | the map's own project; the plugin source is private (repo `warfare-cloud`; on skink52's PC also in create/serverplugins, git-excluded) | `docs/creation/map-server-hooks.md`. Never commit the plugin or its SlimeMG patches here | |
| CS 1.6, cs16 arenas, cs16_dust2 / cs16_train / cs16_nuke / cs16_inferno / cs16_aztec | `projects/cs21.6/` | `projects/cs21.6/docs/STATUS.md` (Resume here), `README.md` | `cs16_dust2`, `cs16_train`, `cs16_nuke`, `cs16_inferno`, `cs16_aztec` (one map per addon; the combined mg_cs16 is retired) |
| Roguelike, Nanite Temple, mg_nanite_temple, vaults/squads/showdown | `projects/cs2-roguelike/` | `projects/cs2-roguelike/docs/DESIGN.md`, `README.md` | `mg_nanite_temple` |
| IRONFRAME, mech game, Armored Core style, mg_ironframe_* | `projects/ironframe-cs2/` | `projects/ironframe-cs2/docs/STATUS.md`, `docs/DESIGN.md` | `mg_ironframe_dunes`, `mg_ironframe_sprawl`, `mg_ironframe_orbital` |
| Porting, a CS:GO map name, mg_/jb_/ba_ ports | `ports/<map>/`, `tools/`, `scripts/` | `docs/porting/pipeline.md` | the CS:GO map's own name (`ports/<addon>/`) |
| Unattended ports, autoport, a port cleanup list | `autoport/` | `autoport/README.md`; `autoport/REVIEW.md` when reviewing held maps | |
| A new original addon | new `projects/<name>/` (`python cs2mapping.py new-project <name>` copies the starter in `create/starter/`) | `docs/creation/guide.md` | |
| GMod player models, converting player models, playermodel batch | `create/playermodels/` (work folder `C:\source1\playermodels\`) | `docs/creation/gmod-playermodels.md`, `create/playermodels/README.md` | |
| GMod hats, hats/accessories for the shop, hat batch | `create/hats/` (work folder `C:\source1\hats\`) | `docs/creation/gmod-hats.md`, `create/hats/README.md` | |

Bomb Arena (BomberClone-style, map `mg_bomb_arena`) has no folder yet; create `projects/<name>/` when its source is first committed.
New projects get their own folder under `projects/`, a README (with the AI disclaimer), the licence files, and a row in this table (with its map names
in the last column: `ci/docs_index.py` copies them into `docs/index.json`, and `create/context.py <map>` finds the folder from them) and in `README.md`.

## Layout

- `tools/`: cs2port pipeline (runs on the PC from `C:\source1\cs2port\tools`, through autoport or Claude Code; the cloud workspace is the older route). Entry points: `prep.py` (stage A), `stage_c.py` (stage C), `stage_d.py` / `run_pass.py`
  (follow-up passes). **Every file, its job and its usage line are in the tool index, `tools/README.md`**: keep it in step when a tool or a usage line changes.
  `tools/weapons/` is the custom weapon builder (creation, not porting).
- `scripts/`: things that run on the Windows PC (`run_import.bat`, `run_build.bat`, `build_maps.ps1`, `run_import_then_build.bat`,
  `run_build_one_example.bat`, `post_import_cleanup.py`, `vmap_refs.py`, `modelsfromrefs.py`, `make_import_map_auto.py`); see `scripts/README.md`.
- `create/`: the creation toolkit for original addons; its index is `create/README.md`. `create/context.py` (project snapshot) and
  `create/test/api.py` (typings lookup and call check) are the two to run before working on a project's scripts.
- `ci/` and `.github/workflows/ci.yml`: the repo checks and what CI runs (`ci/README.md`). `requirements/`: pip lists per area. Neither is copied to the PC.
  Before committing: `python ci/check_repo.py` and `python ci/check_links.py --anchors --baseline ci/known_broken_links.txt`.
- How far something was checked is said in the words of `docs/reference/compatibility.md` (unit tested, simulated, compiled, Hammer verified,
  in-game verified, playtested). Tools that overwrite or delete in an addon follow `docs/reference/file-safety.md` and use `tools/safepath.py`.
- `docs/porting/`, `docs/creation/`, `docs/reference/` (gotchas, cs_script notes, AI workflow, external tools). `CAPABILITIES.md` is the plain-language list for non-coders:
  keep it in step when a capability is added.
- `docs/porting/pipeline.md`: the pipeline reference (workflow, every stage C step). It is deployed to the PC as `C:\source1\cs2port\cs2_port_pipeline.md`
  and mirrored in the claude.ai project as `claude/cs2_port_pipeline.md`. The tool index `tools/README.md` deploys with `tools/` as
  `C:\source1\cs2port\tools\README.md`; it links to pipeline.md rather than copying it.
- `docs/porting/setup.md`: which repo file goes where on the PC.
- `projects/<name>/`: one folder per original addon (imported Nov 2026 from its own repo with full history; the old repos are archived and point here).
  Each keeps its own layout, docs and tests; run its commands from inside its folder.
  `archive/cs2-fighter-anim-v3` and `archive/cs2-fighter-polish` are the fighter's unmerged side branches (original paths, not under `projects/`).
- `ports/<addon>/`: `README.md` (status, history, open issues), the cleanup log/report, and the map's own `scripts/*.js`.
- `CHANGELOG.md`: dated history, newest first.
- `data/existing_ports.txt`: snapshot only. The live file is `C:\source1\cs2port\existing_ports.txt` on the PC.

## Rules

- **Look the cs_script API up; never write it from memory.** Before writing or changing a script call, run
  `python create/test/api.py <word>` (or `--members CSPlayerPawn`): it prints the declaration from Valve's `create/test/point_script.d.ts`.
  The API moved in Oct-Nov 2026 and will move again. A script is not finished until `python create/test/api.py --strict --check <script.js>`
  reports nothing invalid and nothing deprecated, and `sh create/test/tscheck.sh <script.js>` passes; then the mock engine. All of that is
  "simulated", never "works in game". Write the current calls (`Entities.FindByName`, `Entities.FireInput`, `ent.FireInput`, `Console.Log`,
  `GameRules.*`), not the deprecated `Instance.*` ones; CI fails on a deprecated call with no reason in `create/test/api_allow.txt`.
  `python tools/jsapi.py <script.js>` reports what it would move; `python cs2mapping.py project-report <project>` gives the whole picture.
- **Read a map through its digest, not its file.** `python tools/mapdigest.py <map.vmap> --summary`, then `--graph`, `--class`, `--name`,
  `--near` or `--touches` for the part in question: entities, names, positions and I/O wiring without the mesh data. It only reads.
  Edit with `tools/vmapedit.py` (or the stage passes), after a backup (`docs/reference/file-safety.md`).
- **The PC copy is what runs.** After changing anything in `tools/` or `scripts/`, copy the changed files to their PC paths
  (see `docs/porting/setup.md`) and say which ones you copied. Then check the sizes on the PC, because a stale copy has been delivered once before.
  `python cs2mapping.py sync-pc` lists what differs (by content; it holds back PC-side edits and `build_maps.ps1`, which differs on
  purpose) and `--apply` copies it and reads it back.
- **No map content in git.** That means BSPs, VMFs, `.vmap`/`.vpk` files, and materials, models or sounds from the original maps. It also
  means no Valve scripts (`import_map_community.py`, `utils/`). `.gitignore` blocks the usual extensions. The two small template
  `.vmap` files in `tools/` (`box_template.vmap`, `laser_template.vmap`) are our own and are allowed. `tools/addon_template/` is Valve's and stays out of git.
- **Every map with a HUD holds 64 players** (skink52, 27 Dec 2026): 64 connected, watchers included, the longest names and texts, for an hour, and the script leaves out not one HUD write. Check:
  `node create/test/hud64.mjs projects/<project> seconds=3600` (its `test/hud64.json`). Usually that means copies of the `custom_hud_layout`; spawn points and tables below 64 count too. How:
  [hud.md](docs/creation/hud.md#64-players).
- **Radars are lossless** (skink52, 24 Dec 2026). `tools/radarvtex.py` (or a project's copy of it) writes a radar `.vtex`: `BGRA8888`, one mip, no LOD, size
  limit never under the picture's own size. Never BC7 or DXT, never a radar picture without a `.vtex`. Checked by `python ci/check_repo.py radar` (our tools),
  `python tools/radarvtex.py <content addon>` (an addon) and `tools/release.py` (before an upload). Why: [pipeline.md](docs/porting/pipeline.md#radar-pictures-lossless).
- **No personal details.** Use the handle skink52, never a real name, email, or `C:\Users\...` path.
- Keep the "AI-generated code" disclaimer in `README.md`.
- When a port gets fixes: update `ports/<addon>/README.md` (what changed and why, what's still open), copy the new cleanup log and
  changed scripts into `ports/<addon>/`, and add a `CHANGELOG.md` line.
- When a CS2 behaviour is discovered (something that worked in CS:GO and doesn't in CS2, plus the workaround), add it to
  `docs/reference/cs2-gotchas.md`. cs_script API findings go in `docs/reference/cs_script-notes.md`.
- When an original addon project learns something reusable (a model method, HUD trick, engine limit), add it to the creation docs and, if it's a tool,
  a project-neutral copy in `create/`.
- **Shared files are mastered here.** `create/libsync.json` lists the files copied into the game repos and the neutral tools forked from them.
  Edit a shared file here (or `pull` a fix made in a game repo), then `python3 create/libsync.py push` and commit every repo it touched.
  `copies` paths are inside `projects/<name>/`. Before committing, run `python3 create/libsync.py check`; port the generic part of any
  `ORIGIN CHANGED` fork into `create/` and `ack` it. New shared tools go in the manifest (`add`).
- Commit messages start with the area in brackets, e.g. `[ttt]`, `[hellmatch]`, `[port mg_pirates]`, `[create]`, and say what changed.
- Project discoveries that apply beyond the project go in the root docs (gotchas, cs_script notes, creation guides) as well as the project's notes.
- New projects get the standard non-commercial licence files ([docs/creation/workshop.md](docs/creation/workshop.md#licence)).
- Hammer must be closed while editing a map on the PC. Back up the `.vmap` before editing it, and send only changed files.
