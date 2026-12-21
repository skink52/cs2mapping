# mg_monsoon: build, deploy, compile, first launch

AI-generated (Claude) for skink52. The terse command sheet is [../tools/build_monsoon.md](../tools/build_monsoon.md); this page says why
each step is there and what to look for.

**How far this is checked (13 Nov 2026).** Steps 1-11 have been run on this PC. The assets and the map are **compiled**
(resourcecompiler, no errors; records in [BUILD_LOG_1.md](BUILD_LOG_1.md)): `maps/mg_monsoon.vpk` (latest: stage 5, the playtest 1
build, 53 min, 13,739 nav areas) and the 3D skybox `maps/mg_monsoon_3dskybox.vpk` (stage 4; nothing feeding it changed since).
Playtest 1 ran on the stage 4 build; nothing since is Hammer verified or in-game verified.

## Before you start

- Python 3.13 with numpy, scipy, Pillow; Node 22+; TypeScript for `tsc`. SteamCMD at `C:\steamcmd` for the GMod fetch.
- All generator commands run from `projects/monsoon-cs2/tools` unless a line says otherwise. Outputs go to `out/` (git-ignored).
- One generator at a time writes `out/addon`: prop builds serialise on `out/build.lock`; the deploy refuses while it exists.
- Anything over about 2 minutes runs under the watchdog with an expected time, in the background:
  `python C:\source1\cs2port\autoport\watchdog.py --label "<what>" --expect <s> --heartbeat <s> --stall <s> --max <3 x expect> --log <its own file> -- <command>`.
  Its first output line states the policy ("hung after ..., killed after ..."); it is not a report of a hang. Use `python -u` for
  Python steps or the log stays empty until the end. Exit 124 = hung, 125 = over `--max`.
- Close Hammer before the map is regenerated or deployed. If CS2 is open in tools mode on `mg_monsoon`, do not deploy: the game
  reloads every changed file and restarts the script (the deploy tool checks and holds).

## Order

| # | Step | Command (from `tools/`) | Time | Check |
|---|---|---|---|---|
| 1 | Procedural props (117) | `MV_OUT=<abs>/out/addon python -u build_all_props.py [names]` | 10-95 s per prop; all of them about 40 min (estimate) | `out/props.json` has every name with a vmdl; turntables in `preview/` |
| 1b | Flag pole with skins, then its capture rig | `MV_OUT=... python p_jungle.py`, then at once `python mv_flag_anim.py ../out/addon` | seconds | after any rebuild of `flag_pole_n/_t/_ct`; p_jungle rewrites `flag_pole.vmdl` without the rig, so `flag_00..` sequences must be listed in it afterwards. Rebuilding the pole geometry itself: `build_all_props.py flag_pole_n flag_pole_t flag_pole_ct` (with toolkit.json every argument is a prop name, so a module name counts as a failure) |
| 1c | LODs | `python lod_decimate.py ../out/addon ../out/addon mv/<name> ... --screen auto` (overhaul 5: screen-size thresholds, K 14.4 u per unit at 1080p, per-material UV clamp, area guard; without `--screen` the old fixed thresholds) | 1-2 min | after any rebuild of the props in the list below; prints charts per LOD. The converted `ext/*` models: `python -I gmod_assets.py lods [--only ...]` (about 1 min for the 16 placed ones, 18 Dec 2026) |
| 1d | Banyan LOD copies (overhaul 3; thresholds 32 / 100: overhaul 5 moved them to 80 / 160 without decimating again and its fix pass put them back) + stock LOD wrappers (overhaul 5) | under the watchdog: `python -u lod_banyan.py`, then `python -u lod_banyan.py --stock aztec_sculpture_corner_face_01 aztec_sculpture_corner_face_02 aztec_stelle_01_quarter aztec_wall_stone_01_64x256_erroded aztec_wall_stone01_bridge_foundation_01 aztec_decotrim_facade_a_comb_01 aztec_decotrim_facade_a_comb_02 aztec_wall_03_rubble_corner_01 aztec_wall_03_rubble_corner_05` (overhaul 6 W2 fix pass: the last four are new, their wound-against faces flipped instead of dropped so the meshes stay closed; a run on some names now updates `out/stock_lods.json` instead of replacing it) (writes `models/mv/stock_lod/*`, `out/stock_lods.json`; mv_places swaps a stock piece for its wrapper only when every LOD passed its audit, `MV_STOCK_LODS=0` keeps stock) | about 6 min (18 Dec 2026: under 2 min each with the sources decompiled) (decompiles the 6 stock banyans into `out/banyan_src/` once) | `out/banyan_lods.json`; `out/addon/models/mv/foliage_banyan/*`; the bounds in `out/props.json`. Run after step 1 and before step 4: `mv_places` places the copies only when their vmdl is in the addon (`MV_BANYAN_LODS=0` keeps the stock banyans). Ships decompiled stock meshes: a Workshop build is skink52's call. Exit 1 (fix pass) when a LOD breaks its audit limits (max deviation over 4 px at the switch, open edges grew, colour / normal drift on kept vertices); the audit is in the json per LOD |
| 2 | Apache (CC-BY, US helicopters) | `python apache_setup.py ../out/addon` | under 1 min | `out/apache.json`; 60 MB under `models/vehicles/apache` |
| 3 | GMod conversions | `python -I gmod_assets.py fetch`, `convert`, `view`, `report` | fetch: download speed (several GB); convert about 30 s per model, 53 models | `out/gmod_models.json`; `out/gmod/view/_sheet*.png` |
| 4 | Map | `python -u make_map.py <template or live .vmap> ../out/addon/maps/mg_monsoon.vmap ../out/addon [<previous generated .vmap>]` | 10-14 min (12 Nov 2026: 588 s and 823 s; about 23 min when other builds share the CPU, 16 Dec 2026; overhaul 6: about 18 min, 1,079 s on 21 Dec) | last line `vmap: N entities ...`; then `python check_mesh.py <vmap>` (0 bad: it also catches the two faults that hang the map compile) and `python check_world.py <vmap>` (exit 0; overhaul 6 accepted a few judged items in rules 11 / 15, listed in docs/OVERHAUL_6_TRACKER.md: read the RESULT line's list, not only the exit code) |
| 5 | Sounds | `python sounds.py ../out/addon "C:/source1/links/content_addons/addon_template/soundevents/soundevents_addon.vsndevts"` | about 45 s (overhaul 2; was 8 s) | exit 0 (blade-pass and round checks); `out/sounds_report.json`. It reads `C:/source1/links/csgo/pak01_dir.vpk` for the recorded layers (`tools/snd_stock.py`) and falls back to synthesis without it. Optional look: `python snd_check.py` → `out/sounds_board.png` |
| 5b | Ground, waterfall, post, PSP (overhaul 2) | `python mv_ground.py` (terrain blends + `mv_ground_macro.png` into out/addon; run before step 4, `mv_terrain` uses them when present, `MV_VALVE_GROUND=1` forces Valve's; overhaul 6 W6: dry roughness 0.85-0.95, wetness from the vertex paint's z, a third layer and a macro overlay; W6 fix pass: also `mv_ground_paver_01 / dirt_02 / mud_03.vmat`, our drier copies of the single-layer `_wet` ground on courts, decks, berms and gallery floors, which mv_places / mv_temple / mv_khmer use when present; `python mv_asset_check.py <vmap>` now lists `COMPILED MATERIAL OLDER THAN SOURCE` for every re-written vmat / texture), `python mv_tiles.py waterfall` (overhaul 2 override for the old anubis curtain; no longer placed since W5), `python mv_waterfall.py materials` (overhaul 6 W5: the fall's 10 vmats + 15 textures in `materials/mv/water/mv_fall_*`, sheets translucent, foam additive, from Valve's decompiled de_aztec cascade and dev water foam: run before step 4's check and before the assets compile; `python mv_waterfall.py check <vmap>` unit-checks sheets, scroll direction, foam, rocks, materials and the map's lip / pool), `python mv_post.py` (→ `postprocess/mg_monsoon.vpost`, preview `out/review/post_ov2.png`) | seconds each | `mv_post` asserts mid-grey moves < 3 % |
| 6 | Radar, board, slides, Workshop art, skybox | (overhaul 6 W7: after step 4, both read the generated map) `python make_radar.py ../out/addon ../out/game [--compare]`; `python mv_shots.py shots ../out/addon/maps/mg_monsoon.vmap ../out/shots` (the three GPU map pictures with the 3D skybox behind them, plus the two briefing rooms `shot_lobby_{ct,t}.png` for review, about 1 min; first run on a PC: `python mv_shots.py export <vmap>` fetches the stock models' glb, the skybox's included, with Source2Viewer-CLI); `python render_board.py ../out/addon --workshop` (`--no-board` for the slides alone, `--workshop-only` for the two Workshop pictures); `python make_sky.py` | 1-2.5 min, 2-3 min, 1 min | `out/radar_preview.png` (`--compare`: `out/ov6/w7/radar/radar_vs_top.png` + `radar_compare.json`); 8 slides (title + how a round runs, the overview, the walls, classes + pilot kit, temple D, flying, the falls, the ground) with CS2 overlays in `out/slides/` (look at the `*_cs2.png`: content inside the red / blue edges and left of the orange line); `out/workshop/mg_monsoon_preview.jpg` (1920 x 1080) and `mg_monsoon_thumb.jpg` (1080 x 1080), each under 1 MB; `out/sky.json`, check_mesh 0 bad. The slides print numbers read from `src/` (render_board.py `facts()`): re-run after a rule change. The HUD css (step 7, `mv_hud.py SLIDES = 8`) preloads every slide; after step 7, `python render_board.py ../out/addon --no-board --css-check` confirms it |
| 7 | HUD | `python mv_hud.py ../out/addon` | 1 min | exit 0 (contract + `hud_check.py` gate); `out/hud/hud_<state>.png` |
| 7b | Asset checks (overhaul 2, 3) | `python mv_mesh_audit.py ../out/addon [--hulls --strict]`; `python mv_asset_check.py ../out/addon/maps/mg_monsoon.vmap`; from the project folder `python -I tools/hull_fit.py check --strict` | 1-3 min; mesh audit with `--hulls` 5-10 min; hull_fit about 15 min (watchdog) | mesh audit: only the known far-LOD folds (ASSETS.md); asset check: 0 missing; hull_fit: "all within limits" (docs/COLLISION.md) |
| 7c | Server plugin (overhaul 6, optional on a server) | from `plugin/MonsoonMode`: `C:\dotnet10\dotnet.exe build -c Release`, then in `tests/` `C:\dotnet10\dotnet.exe run -c Release` | under 1 min | 0 warnings; tests exit 0 (83 checks, 21 Dec 2026). Install and test steps: `plugin/MonsoonMode/README.md`. Not part of the map compile |
| 8 | Script + tests | from the project folder: `node tools/build_script.mjs`; `node test/mock.mjs 32 600`; `node test/mock.mjs 4 600`; `tsc -p test/tsconfig.json`; from `cs2mapping`: `python create/test/api.py --strict --check projects/monsoon-cs2/out/addon/maps/scripts/mg_monsoon.js` | under 2 min | both mock runs PASS, nothing invalid or deprecated |
| 9 | Deploy | from the project folder: `python -I tools/deploy_monsoon.py` then `--apply` | dry run seconds; first apply about 1.2 GB copied, 1-3 min | see "Deploy" |
| 10 | Compile assets, HUD, script | see "Compile" | first time 9 min (measured 12 Nov 2026) | `logs\mg_monsoon_assets.log` |
| 10b | Banyan copies compiled? (overhaul 3 fix pass) | `python lod_banyan.py --check-compiled` | seconds | exit 0: all 6 `.vmdl_c` are in the game addon. Exit 1: a copy failed to compile (they are decompiled Valve DMX in our own vmdl and had never been through resourcecompiler): do NOT compile the map against it. Fix the copy, or regenerate step 4 with `MV_BANYAN_LODS=0` (stock banyans), deploy, then go on |
| 11 | Compile the map, then the 3D skybox map | `build_maps.ps1 final mg_monsoon`, then `build_maps.ps1 final "mg_monsoon mg_monsoon_3dskybox"`, each under the watchdog | 53 min (stage 5, 13 Nov 2026: tunnels, water, 13,739 nav areas; 42 min at stage 4) + skybox when its inputs changed | see "What to read in the build log" |
| 12 | Launch | see "Local test with bots" | | TESTING_MONSOON.md |

Order matters in three places: the map (4) needs the props, Apache and `out/props.json`; the HUD (7) preloads the slides and the board
picture from step 6; the script build (8) bakes in `out/layout.json` (written by step 4), `out/hud.json` (step 7) and reads
`out/entities.json` (step 4). After any change to `tools/layout.py` re-run 4, 6, 7, 8.

Step 1, fitted hulls (overhaul 3): props named in a spec module's `FIT_HULLS` (p_base, p_village, p_bridge, p_temple, p_wreck,
p_arty, p_guns, p_jungle) and gmod_assets.json items with `"hulls": "fit"` refit their physics hulls to LOD0 on every rebuild
(`tools/hull_fit.py`); the walk-in buildings take 2-8 min each. Sandbag walls (overhaul 3): rebuild all 8 with `build_all_props.py`,
then `lod_decimate.py` on them (step 1c), before step 1d and step 4.

Step 1c list (rebuilding one of these overwrites its vmdl, so re-run `lod_decimate.py` on it): bunker_large, bunker_small,
cargo_pallet, checkpoint, culvert_bunker, fdc_bunker, fuel_bladder, gp_tent, guard_tower, truss_span, and the sandbag walls
(`tools/p_sandbag_mv.py`, since playtest 1): sandbag_w_h1, sandbag_w_h2, sandbag_w_h3, sandbag_w_h4, sandbag_a118_h1, sandbag_a118_h2,
sandbag_a232_h1, sandbag_a232_h2. (Overhaul 5: guardian_statue is now the stone lion with its own LODs, never decimated here; naga_balustrade is no longer placed.) Overhaul 2 added: supply_crate, khmer_tower, khmer_gate, c123_fuselage, c123_engine, french_bunker, stone_stairs, root_wall,
paving_slabs, enclosure_wall_ruin, fallen_blocks, khmer_pillar_broken, parachute_silk and psp_pad; the converted `ext/*` models get theirs
from `python -I gmod_assets.py lods`. The old sandbag_wall, sandbag_wall_b, sandbag_wall_128, sandbag_low, sandbag_low_128 are no longer
placed. vine_drape (playtest 1) is a single-LOD card prop.

Step 1, texture size (playtest 1 batch P, 13 Nov 2026): atlas sizes come from `toolkit.json` `texel_density` (512 px/m, 256..2048), not
from the specs; big surfaces use tiling materials (CS2's own, or `tools/mv_tiles.py`, written into `materials/models/mv/tile/` on first
use in a run, which adds about 2 min). `python tools/tex_budget.py [names]` reports texel density per prop and texture memory,
`python tools/prop_lint.py [names]` checks the written SMDs, vmats and textures (0 bad expected; `check_mesh.py` reads vmaps only),
`python tools/atlas_fit.py [names]` halves atlases that are bigger than the density rule needs without re-baking (docs/FIX_PT1_P.md).

Step 4 builds the overhaul 6 pieces itself: `mv_ruins.py` (the foot line, sight-line breakers, cover and the CT-hill outcrops),
`mv_lobby.py` (the two briefing rooms) and `mv_waterfall.py` (the fall) are called from `mv_places` / `make_map`; none has a step of
its own (the fall's materials come from `mv_waterfall.py materials` in 5b; make_map writes the briefing banners' vmats; all of them go through the assets compile).

Step 4, first run and later runs: the first run takes `out/template.vmap` (a copy of
`content\csgo_addons\addon_template\maps\xxx_mapname_xxx.vmap`). Once the map has been opened and edited in Hammer, pass the
**live** `content\csgo_addons\mg_monsoon\maps\mg_monsoon.vmap` as the first argument and the previous generated vmap as the
fourth, so Hammer edits survive (vis groups `mv_gen` / `mv_user`). **Never** combine `out/template.vmap` as the first argument with a previous build as the fourth: the EditKeeper then reads every
generated object as deleted by the user (8,590 of them in overhaul 2's first try) and writes them to `out/addon/user_edits.json`.
With no Hammer edits, pass the previous generated vmap as both the first and the fourth argument. Back the live map up first
(`python C:\source1\cs2port\tools\mapbackup.py`, or copy it).

Step 3 is optional for a rebuild: the conversions are already in `out/addon/models/mv/ext` (264 MB) and
`materials/models/mv/ext` (280 MB). Since the integration pass of 12 Nov 2026 the map **places 35 of them** (the Mi-8s, trucks,
APCs, crash hulks, foliage and more; the deploy dry run prints the list the vmap uses). They are a Workshop blocker: the risk table
per model is in [WORKSHOP_COMPLIANCE.md](WORKSHOP_COMPLIANCE.md).

## Deploy (step 9)

```
cd C:\source1\cs2mapping\projects\monsoon-cs2
python -I tools/deploy_monsoon.py            # dry run: counts, sizes, gates; writes nothing
python -I tools/deploy_monsoon.py --apply    # copies; record in out/deploy/mg_monsoon_deploy_<stamp>.json
```

- `out/addon` -> `C:\source1\links\content_addons\mg_monsoon`, `out/game` -> `C:\source1\links\game_addons\mg_monsoon`.
- Only files whose bytes differ are written (size + sha256); nothing is deleted; replaced files are backed up first
  (`out/deploy/backups/<stamp>/`, a `.vmap` as `<map>.vmap.bak_<stamp>` next to it). `--rollback <manifest> --apply` undoes a run.
- Held with exit 3 while a `cs2.exe -tools ... mg_monsoon` is running; exit 4 while `out/build.lock` exists.
- A destination `.vmap` that changed since the last deploy (Hammer edits) is kept. Regenerate from it (step 4) and then deploy
  with `--overwrite-map`.
- The addon's `soundevents_addon.vsndevts` is merged: only the `mg_monsoon` block is replaced.
- A new addon also gets `postprocess/mg_monsoon.vpost` (the map's `post_processing_volume` names it) and
  `basic_linear_post.vpost` from `addon_template`, and an empty game-side `addoninfo.txt`.
- README_MONSOON.md, TESTING_MONSOON.md, CREDITS.md and both licence files go to both addon roots;
  `docs/WORKSHOP_DESCRIPTION.txt` becomes `mg_monsoon STEAM DESCRIPTION.txt` in the content addon (a hand-edited copy is kept).
- `--skip-ext` leaves the GMod conversions out (544 MB less). Not safe for the current map, which places 35 of them (the compile
  would miss those models); only for a map generated with `MV_NO_EXT=1` ([WORKSHOP_COMPLIANCE.md](WORKSHOP_COMPLIANCE.md)).

Dry run of 12 Nov 2026, 03:15 (addon not yet created): 2697 files to copy plus 3 written (sound events, `addoninfo.txt`, the
Steam description), 1157 MB, 0 to replace, 0 only in the destination; the largest parts are models about 540 MB and materials
about 515 MB. Free space on C: was 115 GB. The numbers move while generators are still writing `out/addon`: run the dry run
again before `--apply`. The compile adds a game-side tree whose size is unknown until the first build.

## Compile (steps 10 and 11)

Rules that have cost a build before:
- Run `build_maps.ps1` with the working folder `C:\source1\cs2port`, **never** `C:\source1` (its `gameinfo.txt` gets mounted and
  every material fails).
- The watchdog's `--log` must be a file of its own. `build_maps.ps1` tees into `logs\mg_monsoon_build.log`; pointing `--log` at
  that file locks it and the build fails at once. Use `--watch` for the build's log.
- CS2 may be open, but only if it was started before the build and stays open until the build ends; no map of this addon loaded.
- One compile at a time: `build_maps.ps1` waits while another `resourcecompiler.exe` runs.

### 10. Assets, then HUD and script by hand

```
cd /d C:\source1\cs2port
python C:\source1\cs2port\autoport\watchdog.py --label "mg_monsoon assets" --expect 1800 --heartbeat 120 --stall 600 --max 5400 ^
  --log C:\source1\cs2port\logs\mg_monsoon_assets_watch.log --watch C:\source1\cs2port\logs\mg_monsoon_assets.log -- ^
  powershell -NoProfile -ExecutionPolicy Bypass -File C:\source1\cs2port\build_maps.ps1 assets mg_monsoon
```

Measured 12 Nov 2026 ([BUILD_LOG_1.md](BUILD_LOG_1.md)): **9 min the first time** (332 materials 7 min, 193 models 1.5 min), about
30-45 s afterwards, because only changed sources are rebuilt. The wrapper says "assets OK" even when models failed: grep the log for
`RESOURCE COMPILE ERROR` and `compiled, N failed`. Progress: the heartbeat's CPU and MB-written numbers and
`logs\mg_monsoon_assets.log` growing. `build_maps.ps1 -DryRun assets mg_monsoon` lists what it would compile and changes nothing.

**Overhaul 6 W4 (20 Dec 2026):** `psp_pad` (H decal 1.0 u over the planks, was 0.06; 0.5 in the first W4 build, raised in the W4 fix pass; LODs re-decimated), `fsb_sign` and `propaganda_board` (decals 0.66 u off the board, was 0.26) were rebuilt against z-fighting (check_world 15) and must compile with the next assets step.

**Changed model sources (overhaul 5 fix pass, 18 Dec 2026).** `mv_asset_check.py` now also prints `COMPILED COPY OLDER THAN SOURCE`
for a model whose game-addon `_c` is older than its source folder in `out/addon`: those still draw the old model in game. For mv-1.2.1
these model folders differ from the deployed content addon and must compile (the assets step rebuilds changed sources; check the log
lists each): new `guardian_statue_l`, `stock_lod/*` (5 wrappers: corner_face_01 / _02, stelle_01_quarter, bridge_foundation_01, the
eroded crest); changed `guardian_statue` and the 16 rebuilt LOD chains `ext/dshk_tripod, gaz69, hip, hip_slick, m113, m151, m2_gun, m35,
nva_ammo_case, rs_bamboo_bundle (now one LOD), rs_coconut_palm, rs_jungle_tree, rs_mangrove, rs_taro, t54, zpu4`. Material:
`guardian_statue_plain.vmat`. The banyan copies (`foliage_banyan/*`) are back to the deployed 32 / 100 (vmdl byte-identical).
The authoritative list is the asset check's own output after the generate: on 18 Dec (`out/logs/ov5/fix/checks/asset_check.log`,
taken while mv-1.1 was compiling) it listed 27 compiled copies older than their source (the above, plus rs_bamboo_wall,
rs_grass_set, rs_jungle_bush, and the six banyans: their 17 DMX files were rewritten at 05:09 but are byte-identical to the
deployed content copies, so the running mv-1.1 compile covers them) and 4 not compiled.

Then always, because a failed layout is ignored silently and the pre-pass has missed these before:

```
set RC="C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\bin\win64\resourcecompiler.exe"
set A=C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\content\csgo_addons\mg_monsoon
%RC% -f -i "%A%\panorama\layout\custom_game\mg_monsoon.xml"
%RC% -f -i "%A%\panorama\styles\custom_game\mg_monsoon.css"
%RC% -f -i "%A%\maps\scripts\mg_monsoon.js"
```

Each must print a "compiled" line and no error. Under a minute in total, so no watchdog. The compiled files land in
`game\csgo_addons\mg_monsoon\` as `.vxml_c`, `.vcss_c`, `.vjs_c`.

### 11. The map

```
cd /d C:\source1\cs2port
python C:\source1\cs2port\autoport\watchdog.py --label "mg_monsoon final" --expect 3600 --heartbeat 120 --stall 900 --max 10800 ^
  --log C:\source1\cs2port\logs\mg_monsoon_final_watch.log --watch C:\source1\cs2port\logs\mg_monsoon_build.log -- ^
  powershell -NoProfile -ExecutionPolicy Bypass -File C:\source1\cs2port\build_maps.ps1 final mg_monsoon
```

From Git Bash quote the script path in single quotes (`'C:\source1\cs2port\build_maps.ps1'`); unquoted backslashes are eaten.

- `final` = world, vis, nav, audio, lightmaps at `-lightmapMaxResolution 2048`, VRAD quality 2. A plain `mg_monsoon` line bakes at
  1024, quality 1: fine for a first "does it load" build (shorter), not for judging the look.
- **Lightmap resolution: 2048.** The sibling mg_trenchwarfare needed 2048 once its chart count was under control (29 Oct 2026: 1.37 M
  charts packed into 2048 x 2048 in 19 min with no out-of-memory; the same map at 5.6 M charts needed 4096 and then ran out of
  memory at "Welding seams"). mg_monsoon's play space is 12800 x 10240 with a lightmap shell only over the walkable band, so start
  at 2048 and do not raise it: if the packer asks for more, the fix is fewer charts (below), not a bigger atlas.
- **Probe-lit foliage.** `mv_places.py` writes `bakelighting 0` for foliage, wire, cards and every prop under 40 units (`probed()`),
  as the sibling does since its tw12 build stalled charting 26,669 meshes. If a build stalls in "Charting" or "Packing", the first
  thing to check is that foliage did not end up lightmapped.
- **Measured 12 Nov 2026: 65.8 min** with 10 threads (7,526 entities, 6,860 static props, 57 MB vmap). Where the time goes: vis
  19.4 min (121,116 regions, 152,878 clusters merged to 4,096), lighting 14.5 min (charting 2 min, GPU lightmapping 10 min),
  nav + CSGO AI data about 28 min, of which "Compute Approach areas" alone is 26 min on one core with no log line until it ends,
  Steam Audio + bomb damage about 3 min. CPU at one core with a quiet log during approach areas is normal.
  With the NONAV plan (`mv_entities.nonav_boxes`): stage 3 **41.5 min**, 15,033 nav areas, approach areas 348 s; stage 4 **42.0 min**,
  **12,597 nav areas**, approach areas 454 s (BUILD_LOG_1.md "Stage 3", "Stage 4"). Expect about 42 min now, of which 6-8 min are
  approach areas with a quiet log.
- **The 3D skybox map needs its own build** (the main map's compile does not include it; its vpk holds no skybox world):
  `build_maps.ps1 final "mg_monsoon mg_monsoon_3dskybox"`, addon and map in **one quoted argument**, after the main map. Its log
  warns "No lightmap resolution volumes set": expected for a skybox map.
- Checking on it: report elapsed against 42 min, whether CPU or the build log moved since the last look, and the last log line.
  No CPU, disk or log movement for 15 minutes = hung: stop it (and after stopping, `taskkill /PID <pid> /T /F` any
  `resourcecompiler.exe` this build left behind; never another session's). Two compiles of 12 Nov looked alive (one core at 100 %)
  but were stuck for good: in the map load (log stops at `Forced dmxconvert - Finished`, no "Settling physics objects" within a
  minute) and in "Charting N unique meshes" (no "Done" after 3 min). Both are generator faults, now caught by `check_mesh.py`
  (pinch vertices; a `toolslightmapres` shell over 8,000 faces): see BUILD_LOG_1.md "Stage 2".
- Never run two lighting bakes at once: they share `game\csgo_addons\mg_monsoon\_vrad3` and the second fails.

### What to read in the build log

`C:\source1\cs2port\logs\mg_monsoon_build.log` (map) and `logs\mg_monsoon_assets.log` (assets). The summary also goes to
`logs\stage_d_done.txt`. A wrapper exit code 0 proves nothing: read the log.

| Look for | Meaning | What to do |
|---|---|---|
| `OK in N min - mg_monsoon.vpk moved to game\csgo_addons\mg_monsoon\maps` | the build produced a vpk | note N in NOTES.md; this is level **compiled**, nothing more |
| `FAILED - these materials did not compile` | a `.vmat` the map or a model uses has no `.vmat_c` | open `mg_monsoon_assets.log` at that name; usually a missing texture png or a bad shader key |
| `DELETED` next to a prop or entity name | the compiler dropped it (a `prop_static` whose model has no static archetype, a model that failed to load, bad physics) | list every name; a dropped prop is a hole in cover or a missing script entity. The dynamic ones (`mv_heli_*`, `mv_tube_*`, `mv_mount_*`) must be `prop_dynamic` with `model_archetype ""` |
| `Error loading resource`, `failed to load`, `missing material`, `ERROR:` with a `.vmdl` or `.vmat` path | a model or material is missing or failed | models under `models/mv/ext/` and `models/vehicles/apache/` are the conversions: check the SMD material names (ASSETS.md "Open points") |
| `Encountered issues while adding mesh from node N to entity model .../entities/unnamed_<id>.vmdl` + `Failed to create physics hulls` | that brush entity (node id `<id>`) got no physics hull; on a `func_water` it means no water to swim in | find the entity by node id (`vmapedit.Map`, `nodeID`); a water volume must be compact convex pieces: `mv_terrain.water_volume(pieces=True)` (BUILD_LOG_1.md "Stage 5") |
| `Charting N unique meshes` | lightmapped mesh count (LODs counted) | for comparison: trench 24,754 after its fix. Far above that = lightmapped props that should be probe-lit |
| `Packing N UV charts` | chart count | trench: 1.37 M fits 2048. Several million = sandbag / bunker LODs with a chart per triangle (run `lod_decimate.py`, step 1c) |
| `OUT OF MEMORY`, `FATAL ERROR` in vrad3, "Welding seams" as the last line | lightmap bake ran out of memory | reduce charts as above; do not raise the resolution |
| packer asks for a higher `lightmapMaxResolution`, or a very small packer scale | too many charts for 2048 | same |
| `no new mg_monsoon.vpk (exit code N)` | compile failed | the lines just above it in the build log |
| `could not move ... (is the map loaded in CS2 or Hammer?)` | the vpk is still in the temp outroot | close the map, build again |
| nav lines (`-nav`): area count | the nav mesh | mg_trenchwarfare lost FPS with 44k areas; the NONAV boxes keep this one at 12,597 (stage 4; `check_play.py` check 9 estimates it before a compile). A count far above that means `func_nav_markup` did not apply |

First compile, 12 Nov 2026 (BUILD_LOG_1.md "Stage 2"): charting 1,830 unique meshes in 120 s, 270,837 UV charts into 2048 x 2048,
no out-of-memory; nav 33,661 areas (`Nav mesh (v36/1) loaded with 33661 nav areas`); vis 4,096 clusters; 0 DELETED, 0 missing
models or materials. After the nav cut: 15,033 areas (stage 3), 12,597 areas (stage 4, `OK: 506 compiled, 0 failed`). Compiler build `pc64 Nov 11 2026` (from the log). The CS2 game build number (`version` in the console) is
still to be recorded at the first launch.

## Local test with bots (step 12)

skink52 starts the game; an agent must not launch it (a game window takes focus, and windows opened by tools start minimised
and inactive). After the game is closed again, deploys are allowed.

1. Start CS2 in tools mode on the addon (one line, from any folder):
   ```
   "C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\bin\win64\cs2.exe" -addon mg_monsoon -tools -steam -retail -insecure -noassetbrowser -vulkan
   ```
   (or pick `mg_monsoon` in the Workshop Tools launcher). This is a local listen server; the script adds the bots itself.
2. Console: `map mg_monsoon`. Then `version` and note the build number in NOTES.md.
3. Expect in the console, in this order (none of this has been seen yet):
   - `[mv] mg_monsoon script mv-0.5 (12 Nov 2026, review pass 3: bot balance) - flags 5, bots on (quota 10)`
   - `[mv] round 1 start (mv-0.5 (12 Nov 2026, review pass 3: bot balance))`
   - `[mv] points: spawns 16/16, helicopters 3/3, guns 4/3, mounts 8, uniforms cached N`
   - no `[mv] missing entity <name>` and no `[mv] error in ...` line
   - once a minute: `[mv] perf: X ms/tick avg, Y ms max, N ticks, H HUD calls/tick, P players (Q human), F flying, R rockets, S shells, tickets T/C, errors 0`
     (`src/90_main.js`; the version string is `VERSION` in `src/00_config.js`)
4. Bots: the script sets `bot_quota_mode fill` and `bot_quota 10` when it activates. `!bots 14` in chat changes the quota
   (0 to 24), `!bots 0` removes them. With fewer than 4 humans on a team, bots are also put in a helicopter, on guns and on one
   battery crew.
5. Work through [TESTING_MONSOON.md](TESTING_MONSOON.md) in its order and report only what fails.

While the game is open in tools mode on `mg_monsoon`, do not deploy (the tool holds with exit 3). Script-only iteration then
goes: close the map, `node tools/build_script.mjs`, deploy, `resourcecompiler -f -i ...\mg_monsoon.js`, load the map again.
