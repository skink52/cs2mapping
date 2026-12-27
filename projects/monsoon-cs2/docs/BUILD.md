# mg_monsoon: build, deploy, compile, first launch

AI-generated (Claude) for skink52. The only list of build steps: what to run, why each step is there and what to look for.

**How far this is checked (23 Dec 2026).** Last recorded full build: mv-1.4 on 21 Dec, map **compiled** in 115 min on a shared PC (62.9 min for mv-1.2.1), 22,467 nav areas, skybox 7 min
([../NOTES.md](../NOTES.md), history). Gen 11 + mv-1.8 is generated and simulated and is being compiled now; no result is recorded yet, and nobody has seen it in CS2.
The first builds of November: [BUILD_LOG_1.md](BUILD_LOG_1.md).

## Before you start

- Python 3.13 with numpy, scipy, Pillow; Node 22+; TypeScript for `tsc`. SteamCMD at `C:\steamcmd` for the GMod fetch.
- All generator commands run from `projects/monsoon-cs2/tools` unless a line says otherwise. Outputs go to `out/` (git-ignored).
- Two `build_all_props.py` runs with different props may go side by side: each adds its props to `out/props.json` under `out/props.json.lock` (it waits up to 30 s, then goes on without the lock).
  Run any other generator alone unless its row below says otherwise. No tool of this project writes `out/build.lock`; if you make that file by hand, the deploy holds while it exists.
- Anything over about 2 minutes runs under the watchdog with an expected time, in the background:
  `python C:\source1\cs2port\autoport\watchdog.py --label "<what>" --expect <s> --heartbeat <s> --stall <s> --max <3 x expect> --log <its own file> -- <command>`.
  Its first output line states the policy ("hung after ..., killed after ..."); it is not a report of a hang. Use `python -u` for
  Python steps or the log stays empty until the end. Exit 124 = hung, 125 = over `--max`.
- Close Hammer before the map is regenerated or deployed. If CS2 is open in tools mode on `mg_monsoon`, do not deploy: the game
  reloads every changed file and restarts the script (the deploy tool checks and holds).

## Gen 11 in one go

The run order of `design/monsoon_join/REPORT.md` ("What the PC runs"), short. The branches of its step 0 are on `main` since `aba8341`.
It is an update of the PC's `out/addon` and builds only what gen 11 changed. On an empty `out/addon` do all of steps 1-3d of the table first (flag pole, sandbags and bunkers with their LODs, Apache, conversions, banyans, far LODs, ground and post materials): there step 3 (conversions) comes before 1c, 1e and 1f, which work on `ext/*` models too. From `tools/`, one line after the other; long steps under the watchdog.

**The four settings, for the whole session (models and map):**

| Setting | The code's default | What it does | Read when |
|---|---|---|---|
| `MV_OURS=m2,howitzer` | `m2` (nothing with `MV_GUNS2=0`) | our own M2 on the M63 mount and our M102 instead of the converted guns; the M102 brings a drum wall that hides the US spawn. `dshk` does not fit at the temple; vehicles: `design/monsoon_join/VEHICLES.md` | map |
| `MV_TV_COLLISION=1` | off | the bridge pier is solid all the way down; the school loses four hulls in the air | **models** (`bridge_pier`, `school`) |
| `MV_STONE_TINT_SWAP=1` | off (`run_mapgen.py` in the cloud sets it) | the bare stone away from the ground is tinted too | map |
| `MV_LOBBY_NAV=1` | on | a nav start point in each briefing room; without it one compile stage took 1,502 s instead of 1.7 s (Compiled, on Coldfront) | map |

```
export MV_OUT=<abs>/out/addon MV_OURS=m2,howitzer MV_TV_COLLISION=1 MV_STONE_TINT_SWAP=1 MV_LOBBY_NAV=1
python -m pip install -r warfare/requirements.txt numba fast_simplification moderngl
# models (1). All models of p_village*, p_base_tv, p_bridge_tv in ONE run: they share an atlas per file
python -u build_all_props.py m2_gun m3_tripod m63_mount dshk_gun dshk_mount quad50_mount quad50_gun m60_gun pk_gun howitzer_m102 howitzer_m102_gun rocket_tripod rocket_rail rocket_122 shell_105 shell_105_dyn ammo_rack_105 rocket_crate ammo_crate
python -u build_all_props.py hooch_a camp_hut hooch_b school hooch_c well shrine rice_basket water_jar bamboo_fence fish_trap haystack punji_stakes cook_fire market_stall ox_cart drying_rack propaganda_board bamboo_fence_64 pig_pen sampan sampan_open \
    ammo_can rucksack jerry_can drum_od gp_tent cot drum_rust conex radio_prc25 antenna_mast mines_sign claymore_sign latrine arms_rack_ct arms_rack_t water_trailer lz_sign drum_stack windsock fsb_sign truss_span bridge_pier french_bunker checkpoint
python -u build_all_props.py camo_net c123_fuselage c123_wing c123_engine
python hull_fit.py fit c123_engine                  # after every build of it
python -u build_all_props.py rubber_tree rubber_tree_b bamboo_clump creeper_curtain_a creeper_curtain_b karst_shrub_a karst_shrub_b karst_tree \
    lobby_ct_bags lobby_ct_bags_n lobby_ct_overhead lobby_ct_door lobby_ct_board lobby_ct_commo lobby_ct_pegs lobby_ct_stack lobby_ct_shelf \
    lobby_t_frame lobby_t_overhead lobby_t_mouth lobby_t_board lobby_t_signals lobby_t_hammock lobby_t_pegs lobby_t_stack lobby_t_shelf
python p_karst.py ../out/addon                      # 1b2
python p_vignette.py                                # 1b3: one of the 22 missing = no scenes at all
python mv_lodfar.py --write                         # 1c2
python heli_guns.py split ../out/addon; python heli_guns.py check ../out/addon   # 1c3: after every step that writes the hull models (1c2, apache_setup): the door and chin guns as parts of their own
python mv_lookfix.py ../out/addon                   # 1c4: taro colours, the two-sided banyan roots
python -u lod_banyan.py --stock2                    # 1d2, optional
python -u lod_foliage.py rubber_tree bamboo_clump   # 1f, because both were rebuilt (missing in the PC's report of 3cbb415); the whole set takes about 2 h
python prop_lint.py                                 # 0 bad
python mv_mesh_audit.py ../out/addon                # known: market_stall_lod1, shrine_lod2, lobby_* without LODs
# materials, effects, sounds (3b, 3c, 3d, 5), then the map (4) and its checks
python mv_combatfx.py models ../out/addon
python mv_waterfall.py materials ../out/addon
python mv_tiles.py perim --out ../out/addon
python sounds.py ../out/addon "C:/source1/links/content_addons/addon_template/soundevents/soundevents_addon.vsndevts"
python -u make_map.py <in.vmap> ../out/addon/maps/mg_monsoon.vmap ../out/addon [<previous generated .vmap>]
python mv_check_volumes.py ../out/addon/maps/mg_monsoon.vmap   # light probe and exposure boxes end inside their tunnel or room; after the light bake again with --baked <map.vpk>
python check_mesh.py ../out/addon/maps/mg_monsoon.vmap        # the same path for check_world, check_play, check_spawn, mv_asset_check
python mv_combatfx.py ground ../out/addon/maps/mg_monsoon.vmap    # 4b: before the script build
# skybox first: the slide pictures show it behind the map. Then radar, slides, board (6), HUD (7), script last (8)
python make_sky.py && python mv_vista.py ../out/addon/maps/mg_monsoon_3dskybox.vmap      # 363 of 363 trees rooted
python make_radar.py ../out/addon ../out/game
python mv_shots.py shots ../out/addon/maps/mg_monsoon.vmap ../out/shots
python render_board.py ../out/addon --workshop
python mv_hud.py ../out/addon
cd .. && node tools/build_script.mjs && node test/run_all.mjs
```
Then deploy (9), assets with HUD and script by hand (10), the two compiled checks (10b), map and skybox map (11), cubemaps (11b). In the map log look for `22 scenes`, about `64 meshes` of near field, `122 pooled entities`, `'skipped': {}` and no
"NOT placed".

## Order

| # | Step | Command (from `tools/`) | Time | Check |
|---|---|---|---|---|
| 1 | Procedural props | `MV_OUT=<abs>/out/addon python -u build_all_props.py [names]` | 10-95 s per prop; the rebuilt guns 15-75 s each, a shared atlas 2-5 min, the C-123 fuselage about 5 min | `out/props.json` has every name with a vmdl; turntables in `preview/` |
| 1b | Flag pole with skins, then its capture rig | `MV_OUT=... python p_jungle.py`, then at once `python mv_flag_anim.py ../out/addon` | seconds | after any rebuild of `flag_pole_n/_t/_ct`; p_jungle rewrites `flag_pole.vmdl` without the rig, so `flag_00..` sequences must be listed in it afterwards. (26 Dec) It also writes `flag_pole_mast.vmdl` and `flag_pole_cloth.vmdl`: compile both, then the entities. Rebuilding the pole geometry itself: `build_all_props.py flag_pole_n flag_pole_t flag_pole_ct` (with toolkit.json every argument is a prop name, so a module name counts as a failure) |
| 1b2 | One material for the three karst plants (round 7 A) | `python p_karst.py ../out/addon` | seconds | after every build of `karst_shrub_a`, `karst_shrub_b`, `karst_tree` |
| 1b3 | The 22 story scene models `vg_*` (round 7 C) | `python p_vignette.py [names]` | about 6 min | with their own LODs; not in `build_all_props.py`. One missing: the map has no scenes at all and only one log line says so. `MV_VIGNETTE=0` leaves the scenes out |
| 1c | LODs | `python lod_decimate.py ../out/addon ../out/addon mv/<name> ... --screen auto` (overhaul 5: screen-size thresholds, K 14.4 u per unit at 1080p, per-material UV clamp, area guard; without `--screen` the old fixed thresholds) | 1-2 min | after any rebuild of the props in the list below; prints charts per LOD. The converted `ext/*` models: `python -I gmod_assets.py lods [--only ...]` (about 1 min for the 16 placed ones, 18 Dec 2026) |
| 1c2 | Better LODs for our own heavy props (render budget, 22 Dec 2026) | `python mv_lodfar.py --write` (`MV_LODFAR=0` writes nothing) | about 1 min | right after 1c, which rewrites the chains; leaves props with three or more LODs of their own alone; writes `<name>_qN.smd` and the .vmdl of about 53 props; then compile those models. Without `--write` it only prints. Why: `design/monsoon_perf/REPORT.md` |
| 1c3 | Helicopter guns as parts (playtest 9) | `python heli_guns.py split ../out/addon`, then `check` | 20 s | after 1c2 and `apache_setup.py`: they name the uncut hull again; without it the guns stand still |
| 1c2b | The log's and the stump's far steps (playtest 10) | `python lod_decimate.py ../out/addon ../out/addon mv/log_fallen mv/root_tangle`, then `python mv_lodfar.py --write log_fallen root_tangle` | seconds | after a build of either: `mv_lodfar` alone leaves a model without LOD groups alone ("not in the usual form") |
| 1c4 | Taro colours, two-sided banyan roots (playtest 9) | `python mv_lookfix.py ../out/addon` | seconds | before the map |
| 1c5 | The M35's wheels, the checkpoint's swinging rope (playtest 10) | `python mv_m35_wheels.py ../out/addon`; `python mv_rope_anim.py ../out/addon` | seconds | after a conversion of `ext/m35`, after `build_all_props.py checkpoint`; both can run again at any time. The flag's cloth simulation is part of 1b (30 s) |
| 1c6 | Rock tops and light boxes (playtest 14) | after the map: `python mv_check_towers.py ../out/addon/maps/mg_monsoon.vmap` (0 fail), `python mv_check_volumes.py ../out/addon/maps/mg_monsoon.vmap` (0 outside their room; after the bake with `--baked <map.vpk>`: no line DARK) | 2 min | `MV_KARST_SUMMIT=0`: the open crowns of before. The HUD layouts: `make_map.py HUD_COPIES` = `CONFIG.HUD_COPIES` in `src/00_config.js` (32) |
| 1d | Banyan LOD copies (overhaul 3; thresholds 32 / 100: overhaul 5 moved them to 80 / 160 without decimating again and its fix pass put them back) + stock LOD wrappers (overhaul 5) | under the watchdog: `python -u lod_banyan.py`, then `python -u lod_banyan.py --stock aztec_sculpture_corner_face_01 aztec_sculpture_corner_face_02 aztec_stelle_01_quarter aztec_wall_stone_01_64x256_erroded aztec_wall_stone01_bridge_foundation_01 aztec_decotrim_facade_a_comb_01 aztec_decotrim_facade_a_comb_02 aztec_wall_03_rubble_corner_01 aztec_wall_03_rubble_corner_05` (overhaul 6 W2 fix pass: the last four are new, their wound-against faces flipped instead of dropped so the meshes stay closed; a run on some names now updates `out/stock_lods.json` instead of replacing it) (writes `models/mv/stock_lod/*`, `out/stock_lods.json`; mv_places swaps a stock piece for its wrapper only when every LOD passed its audit, `MV_STOCK_LODS=0` keeps stock) | about 6 min (18 Dec 2026: under 2 min each with the sources decompiled) (decompiles the 6 stock banyans into `out/banyan_src/` once) | `out/banyan_lods.json`; `out/addon/models/mv/foliage_banyan/*`; the bounds in `out/props.json`. Run after step 1 and before step 4: `mv_places` places the copies only when their vmdl is in the addon (`MV_BANYAN_LODS=0` keeps the stock banyans). Ships decompiled stock meshes: a Workshop build is skink52's call. Exit 1 (fix pass) when a LOD breaks its audit limits (max deviation over 4 px at the switch, open edges grew, colour / normal drift on kept vertices); the audit is in the json per LOD |
| 1d2 | LOD wrappers for 12 more stone pieces | under the watchdog: `python -u lod_banyan.py --stock2` | not measured | like 1d's `--stock`, same report file; the map swaps a piece in only when built and audited (`MV_STOCK_LODS2=0` keeps stock). Never run yet: read its audit lines |
| 1e | Far LODs by re-meshing (round 7 K2) | under the watchdog (`--expect 70`): `python -u lod_remesh.py` (`MV_REMESH=0` writes nothing) | about 1 min | `out/remesh_lods.json`; adds `*_fa` / `*_fb` steps at threshold 160 / 320 to the six `foliage_banyan` copies and `_lod1d` / `_lod2d` / `_lod3d` at 60 / 160 / 320 to `ext/rs_bamboo_bundle` (its old, unreferenced `_lod2d.smd` is overwritten); no new material. Run it after EVERY `lod_banyan.py` run that writes a banyan vmdl (plain, `--far`, `--pixel`: they rewrite the chain and drop these steps) and after any `gmod_assets.py` or `lod_decimate.py` run on rs_bamboo_bundle. A second run gives the same files. Then run 1f for the same trees (this step drops its `*_fol<k>` steps), compile the 7 models and run `lod_banyan.py --check-compiled` |
| 1f | Far LODs of plants, palms, vines, roots (round 8) | the PC has 38 of the 40 plants in its report (`out/foliage_lods.json` of `3cbb415`: 71 new steps in 35 models); **`rubber_tree` and `bamboo_clump` are not in it**, and `out/props.json` shows both rebuilt without these steps: run it for those two, compile them, then the map. The tool stops with "unknown" on `rubber_tree_b`, which `mv_tint.py` puts in the place of 20 of the 38 rubber trees (`design/monsoon_r7/E_foliage.md`): those keep the crown's own three LODs. Rebuild: under the watchdog (`--expect 7200`) `python -u lod_foliage.py [names]` (`MV_FOLIAGE_LODS=0` writes nothing; run several name lists at once with `--report` each, then merge) | about 2 h of one core | always after a rebuild of `rubber_tree`, `bamboo_clump` or `dead_tree` (those names alone are enough); `out/foliage_lods.json`; wrappers of stock plants under `models/mv/foliage_lod/` and `*_fol<k>_lod3d` steps in our own plants and trees; no new material. Run it again after any `lod_decimate.py` / `gmod_assets.py` run on those, and after `lod_banyan.py` / `lod_remesh.py` for the trees. Compile the models with new steps (37 in round 8's report: 23 wrappers, 14 of our own; the picture test has not been run on the new `rubber_tree` and `bamboo_clump`), then `python mv_foliage_lod.py --check-compiled` before the map. `MV_FOLIAGE_LODS=0` at step 4 brings back the stock plants only; our own keep the new chain until `lod_foliage.py --drop` and a compile. If CS2 turns out to switch at another distance than 14.4 u per threshold unit (1080p): `python lod_foliage.py --rescale --unit <measured>` (seconds, thresholds only), compile the listed models, then the map; never double `STEPS` |
| 2 | Apache (CC-BY, US helicopters) | `python apache_setup.py ../out/addon` | under 1 min | `out/apache.json`; 60 MB under `models/vehicles/apache` |
| 3 | GMod conversions | `python -I gmod_assets.py fetch`, `convert`, `view`, `report` | fetch: download speed (several GB); convert about 30 s per model, 53 models | `out/gmod_models.json`; `out/gmod/view/_sheet*.png` |
| 3b | Combat effect models (22 Dec 2026) | `python mv_combatfx.py models ../out/addon` | 2 s | crater, muzzle flash, two flares; before step 4: without them the map leaves 43 pooled props out ("NOT placed" in its log) |
| 3c | Ground, waterfall, post materials (was 5b) | `python mv_ground.py` (terrain blends + `mv_ground_macro.png` into out/addon; run before step 4, `mv_terrain` uses them when present, `MV_VALVE_GROUND=1` forces Valve's; overhaul 6 W6: dry roughness 0.85-0.95, wetness from the vertex paint's z, a third layer and a macro overlay; W6 fix pass: also `mv_ground_paver_01 / dirt_02 / mud_03.vmat`, our drier copies of the single-layer `_wet` ground on courts, decks, berms and gallery floors, which mv_places / mv_temple / mv_khmer use when present; `python mv_asset_check.py <vmap>` now lists `COMPILED MATERIAL OLDER THAN SOURCE` for every re-written vmat / texture), `python mv_tiles.py waterfall` (overhaul 2 override for the old anubis curtain; no longer placed since W5), `python mv_waterfall.py materials` (overhaul 6 W5: the fall's 10 vmats + 15 textures in `materials/mv/water/mv_fall_*`, sheets translucent, foam additive, from Valve's decompiled de_aztec cascade and dev water foam: run before step 4's check and before the assets compile; `python mv_waterfall.py check <vmap>` unit-checks sheets, scroll direction, foam, rocks, materials and the map's lip / pool), `python mv_post.py` (→ `postprocess/mg_monsoon.vpost`, preview `out/review/post_ov2.png`) | seconds each | `mv_post` asserts mid-grey moves < 3 %; round 6: vignette + local contrast layers (MV_POST_V11=0 gives the round-5 file) |
| 3d | Bamboo culms and camo net tiles (gen 11 G2; was 5c) | `python mv_tiles.py perim --out ../out/addon` (writes `mv_bamboo_aged` and `mv_camonet` into `out/addon/materials/models/mv/tile/`; no prop build writes the first: it is the T palisade's, world geometry) | 1 min | once, before the map; deploy and compile both vmats with the assets |
| 4 | Map | `python -u make_map.py <template or live .vmap> ../out/addon/maps/mg_monsoon.vmap ../out/addon [<previous generated .vmap>]` | 10-14 min (12 Nov 2026: 588 s and 823 s; about 23 min when other builds share the CPU, 16 Dec 2026; overhaul 6: about 18 min, 1,079 s on 21 Dec) | last line `vmap: N entities ...`, no "NOT placed"; then `python check_mesh.py <vmap>` (0 bad: it also catches the two faults that hang the map compile) and `python check_world.py <vmap>` (exit 0; overhaul 6 accepted a few judged items in rules 11 / 15, listed in docs/OVERHAUL_6_TRACKER.md: read the RESULT line's list, not only the exit code. Known to fail on gen 11: world 7, 11, 12, place 13, 15, sight S1c for T, S4a: `design/monsoon_join/REPORT.md`); `check_play.py`, `check_spawn.py <vmap>` |
| 4b | Ground kinds for the shell bursts | `python mv_combatfx.py ground ../out/addon/maps/mg_monsoon.vmap` | not measured | rewrites `src/44_cfg_ground.js`; after every map, before the script build (8) |
| 5 | Sounds | `python sounds.py ../out/addon "C:/source1/links/content_addons/addon_template/soundevents/soundevents_addon.vsndevts"` | about 45 s (overhaul 2; was 8 s) | exit 0 (blade-pass and round checks); `out/sounds_report.json`. It reads `C:/source1/links/csgo/pak01_dir.vpk` for the recorded layers (`tools/snd_stock.py`) and falls back to synthesis without it. Optional look: `python snd_check.py` → `out/sounds_board.png` |
| 6 | Skybox, radar, board, slides, Workshop art | (after step 4: they read the generated map) skybox first, because `mv_shots.py` draws it into the slide pictures: `python make_sky.py`, then `python mv_vista.py ../out/addon/maps/mg_monsoon_3dskybox.vmap` (363 of 363 trees rooted; delete `mv_vista_bank` and `mv_vista_wisp` if they are there); then `python make_radar.py ../out/addon ../out/game [--compare]`; `python mv_shots.py shots ../out/addon/maps/mg_monsoon.vmap ../out/shots` (the three GPU map pictures with the 3D skybox behind them, plus the two briefing rooms `shot_lobby_{ct,t}.png` for review, about 1 min; first run on a PC: `python mv_shots.py export <vmap>` fetches the stock models' glb, the skybox's included, with Source2Viewer-CLI); `python render_board.py ../out/addon --workshop` (`--no-board` for the slides alone, `--workshop-only` for the two Workshop pictures) | sky 1 min, radar 1-2.5 min, board 2-3 min | `out/radar_preview.png` (`--compare`: `out/ov6/w7/radar/radar_vs_top.png` + `radar_compare.json`); 8 slides with the WARFARE sheets (`tools/warfare/slides_monsoon.py`; title + how a round runs, the overview, the walls, classes + pilot kit, temple D, flying, the falls, the ground) with CS2 overlays in `out/slides/` (look at the `*_cs2.png`: content inside the red / blue edges and left of the orange line); `out/workshop/mg_monsoon_preview.jpg` (1920 x 1080) and `mg_monsoon_thumb.jpg` (1080 x 1080), each under 1 MB; `out/sky.json`, check_mesh 0 bad. The slides print numbers read from `src/` (render_board.py `facts()`): re-run after a rule change. The HUD css (step 7, `mv_hud.py SLIDES = 8`) preloads every slide; after step 7, `python render_board.py ../out/addon --no-board --css-check` confirms it |
| 7 | HUD | `python mv_hud.py ../out/addon` | 1 min | first once `pip install -r tools/warfare/requirements.txt` (the drawing kit, also needed by steps 4 and 6); exit 0 (contract + `hud_check.py` gate); `out/hud/hud_<state>.png` |
| 7a | Props CS2 would delete at the start (27 Dec) | `python mv_propdata.py ../out/addon/maps/mg_monsoon.vmap --game "<game addon>"` (part of `mv_asset_check.py` too) | under 1 min | 0. A `prop_dynamic` whose model has `prop_data` (every weapon model, the medi-shot) is gone in game: make it `prop_dynamic_override` |
| 7b | Asset checks (overhaul 2, 3) | `python mv_mesh_audit.py ../out/addon [--hulls --strict]`; `python mv_asset_check.py ../out/addon/maps/mg_monsoon.vmap`; from the project folder `python -I tools/hull_fit.py check --strict` | 1-3 min; mesh audit with `--hulls` 5-10 min; hull_fit about 15 min (watchdog) | mesh audit: only the known far-LOD folds (ASSETS.md); asset check: 0 missing; hull_fit: "all within limits" (docs/COLLISION.md) |
| 7c | Server plugin (optional on a server) | WarfareMode 1.3.0, `create/serverplugins/WarfareMode`: `C:\dotnet10\dotnet.exe build -c Release WarfareMode.csproj`, then in `tests/` `C:\dotnet10\dotnet.exe run -c Release` | not measured | 0 warnings; tests exit 0 (761 checks, unit tested). The dll and its config go on the server together. It replaces `plugin/MonsoonMode` (never run both). Not part of the map compile |
| 8 | Script + tests | from the project folder: `node tools/build_script.mjs`; `node test/run_all.mjs` (every documented mock run) and `node test/join.mjs`; `tsc -p test/tsconfig.json`; from `cs2mapping`: `python create/test/api.py --strict --check projects/monsoon-cs2/out/addon/maps/scripts/mg_monsoon.js` | not measured | all runs pass, nothing invalid or deprecated |
| 9 | Deploy | from the project folder: `python -I tools/deploy_monsoon.py` then `--apply` | dry run seconds; first apply about 1.2 GB copied, 1-3 min | see "Deploy" |
| 10 | Compile assets, HUD, script | see "Compile" | first time 9 min (measured 12 Nov 2026) | `logs\mg_monsoon_assets.log` |
| 10b | Banyan copies and plant wrappers compiled? | `python lod_banyan.py --check-compiled`; `python mv_foliage_lod.py --check-compiled` | seconds | exit 0 from both: the `.vmdl_c` of all 6 banyans, of the stone wrappers (1d, 1d2) and of the 23 plant wrappers exist in the game addon. Exit 1: a copy failed to compile (decompiled Valve DMX in our own vmdl; the wrappers had never been through resourcecompiler before this build): do NOT compile the map against it. Fix the copy, or regenerate step 4 with `MV_BANYAN_LODS=0` (stock banyans), `MV_STOCK_LODS=0` (stock stone) or `MV_FOLIAGE_LODS=0` (stock plants), deploy, then go on. Both only ask whether the file exists, so an old copy passes (the banyans were compiled before with fewer steps), and neither looks at our own other plants: `python mv_asset_check.py <vmap>` lists every old copy as `COMPILED COPY OLDER THAN SOURCE` |
| 11 | Compile the map, then the 3D skybox map | `build_maps.ps1 final mg_monsoon`, then `build_maps.ps1 final "mg_monsoon mg_monsoon_3dskybox"`, each under the watchdog | 62.9 min (mv-1.2.1), 115 min on a shared PC (mv-1.4, 22,467 nav areas); gen 11 not recorded yet; + skybox when its inputs changed | see "What to read in the build log" |
| 11b | Bake cubemaps (round 6 V1) | in the tools game: map mg_monsoon, r_always_render_all_windows true, buildcubemaps (TESTING_MONSOON.md "Cubemap bake"); then python -I tools/deploy_monsoon.py (dry run) | about 15 min in game | the dry run's cubemaps line says baked; compiledcheck --sections cubemaps clean |
| 12 | Launch | see "Local test with bots" | | TESTING_MONSOON.md |

Order matters: every model and material step (1-3d) comes before the map (4), which leaves out what is not built; the HUD (7) preloads the slides and the board
picture from step 6; the script build (8) bakes in `out/layout.json` (written by step 4), `out/hud.json` (step 7) and reads
`out/entities.json` (step 4) and `src/44_cfg_ground.js` (step 4b). After any change to `tools/layout.py` re-run 4, 4b, 6, 7, 8.
`hull_fit.py`, `prop_lint.py`, `mv_mesh_audit.py` and `mv_lodfar.py` work on `out/addon` whatever `MV_OUT` says.

Step 1, fitted hulls (overhaul 3): props named in a spec module's `FIT_HULLS` (p_base, p_village, p_bridge, p_temple, p_wreck,
p_arty, p_guns, p_jungle) and gmod_assets.json items with `"hulls": "fit"` refit their physics hulls to LOD0 on every rebuild
(`tools/hull_fit.py`); the walk-in buildings take 2-8 min each. Sandbag walls (overhaul 3): rebuild all 8 with `build_all_props.py`,
then `lod_decimate.py` on them (step 1c), before step 1d and step 4.

Step 1c list (rebuilding one of these overwrites its vmdl, so re-run `lod_decimate.py` on it): bunker_large, bunker_small,
cargo_pallet, culvert_bunker, fdc_bunker, fuel_bladder, guard_tower (not checkpoint, gp_tent, truss_span, french_bunker, khmer_* and the other props of p_*_tv.py any more: rebuilt 22 Dec 2026
with their own LODs), and the sandbag walls
(`tools/p_sandbag_mv.py`, since playtest 1): sandbag_w_h1, sandbag_w_h2, sandbag_w_h3, sandbag_w_h4, sandbag_a118_h1, sandbag_a118_h2,
sandbag_a232_h1, sandbag_a232_h2. (Overhaul 5: guardian_statue is now the stone lion with its own LODs, never decimated here; naga_balustrade is no longer placed.) Overhaul 2 added: stone_stairs, root_wall,
paving_slabs, enclosure_wall_ruin, parachute_silk and psp_pad; the converted `ext/*` models get theirs
from `python -I gmod_assets.py lods`. Not c123_fuselage and c123_engine any more: like every vehicle in `p_veh_*.py` they carry their own four LODs
(`design/models/vehicles/REPORT.md`; only a build with `MV_OLD_VEHICLES=1` needs lod_decimate on those two). The old sandbag_wall, sandbag_wall_b, sandbag_wall_128, sandbag_low, sandbag_low_128 are no longer
placed. vine_drape (playtest 1) is a single-LOD card prop. PLAN_SPAWN (gen 9): concertina_coil and concertina_triple (tools/p_perim.py;
build only these two until SP3 uses the other p_perim props: from tools/, `MV_OUT=<abs out/addon> python build_all_props.py
concertina_triple concertina_coil`, seconds), then `python lod_decimate.py ../out/addon ../out/addon mv/concertina_coil mv/concertina_triple
--screen auto --keep-lod1 concertina_coil,concertina_triple`.

Step 1, texture size (playtest 1 batch P, 13 Nov 2026): atlas sizes come from `toolkit.json` `texel_density` (512 px/m, 256..2048), not
from the specs; big surfaces use tiling materials (CS2's own, or `tools/mv_tiles.py`, written into `materials/models/mv/tile/` on first
use in a run, which adds about 2 min). `python tools/tex_budget.py [names]` reports texel density per prop and texture memory,
`python tools/prop_lint.py [names]` checks the written SMDs, vmats and textures (0 bad expected; `check_mesh.py` reads vmaps only),
`python tools/atlas_fit.py [names]` halves atlases that are bigger than the density rule needs without re-baking (docs/FIX_PT1_P.md).

Step 4 builds the overhaul 6 pieces itself: `mv_ruins.py` (the foot line, sight-line breakers, cover and the CT-hill outcrops),
`mv_lobby.py` (the two briefing rooms) and `mv_waterfall.py` (the fall) are called from `mv_places` / `make_map`; none has a step of
its own (the fall's materials come from `mv_waterfall.py materials` in 3c; make_map writes the briefing banners' vmats; all of them go through the assets compile).

Step 4, first run and later runs: the first run takes `out/template.vmap` (a copy of
`content\csgo_addons\addon_template\maps\xxx_mapname_xxx.vmap`). Once the map has been opened and edited in Hammer, pass the
**live** `content\csgo_addons\mg_monsoon\maps\mg_monsoon.vmap` as the first argument and the previous generated vmap as the
fourth, so Hammer edits survive (vis groups `mv_gen` / `mv_user`). **Never** combine `out/template.vmap` as the first argument with a previous build as the fourth: the EditKeeper then reads every
generated object as deleted by the user (8,590 of them in overhaul 2's first try) and writes them to `out/user_edits.json` (since gen 11 the
one list for every run, wherever the output vmap goes; an old `out/addon/user_edits.json` is taken over once and renamed `.merged`).
With no Hammer edits, pass the previous generated vmap as both the first and the fourth argument. Back the live map up first
(`python C:\source1\cs2port\tools\mapbackup.py`, or copy it).

Step 3 is optional for a rebuild: the conversions are already in `out/addon/models/mv/ext` (264 MB) and
`materials/models/mv/ext` (280 MB). Since the integration pass of 12 Nov 2026 the map **places about 30 of them** (the Mi-8s, trucks,
APCs, crash hulks, DShKs, foliage; with the gen 11 settings no longer the M2 and the howitzer; the deploy dry run prints the list the vmap uses). They are a Workshop blocker: the risk table
per model is in [WORKSHOP_COMPLIANCE.md](WORKSHOP_COMPLIANCE.md).

Playtest 9b: supply_crate, aid_post and supply_stack come from `tools/p_station.py` with their own four LODs (never lod_decimate them). After step 4
`python mv_gunsight.py <map.vmap> --check` traces every emplaced gun and every artillery barrel against the map: exit 1 when one is walled in.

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
- Cubemaps (round 6): the dry run prints whether the live map .vpk carries a baked cubemap array (`maps/mg_monsoon/cubemaps/env_cubemap_array.vtex_c`) and warns loudly when it does not. Every compile (step 11) drops the bake, so step 11b follows each compile. `--require-cubemaps` holds an `--apply` with exit 5 while the live map is unbaked. If a map .vpk ever comes through out/game, a baked one is not replaced by an unbaked one without `--overwrite-baked`. `MV_DEPLOY_CUBEMAP_CHECK=0` turns the check off.
- A destination `.vmap` that changed since the last deploy (Hammer edits) is kept. Regenerate from it (step 4) and then deploy
  with `--overwrite-map`.
- The addon's `soundevents_addon.vsndevts` is merged: only the `mg_monsoon` block is replaced.
- A new addon also gets `postprocess/mg_monsoon.vpost` (the map's `post_processing_volume` names it) and
  `basic_linear_post.vpost` from `addon_template`, and an empty game-side `addoninfo.txt`.
- README_MONSOON.md, TESTING_MONSOON.md, CREDITS.md and both licence files go to both addon roots;
  `docs/WORKSHOP_DESCRIPTION.txt` becomes `mg_monsoon STEAM DESCRIPTION.txt` in the content addon (a hand-edited copy is kept).
- `--skip-ext` leaves the GMod conversions out (544 MB less). Not safe for the current map, which places many of them (the compile
  would miss those models); only for a map generated with `MV_NO_EXT=1` ([WORKSHOP_COMPLIANCE.md](WORKSHOP_COMPLIANCE.md)).

History: dry run of 12 Nov 2026, 03:15 (addon not yet created): 2697 files to copy plus 3 written (sound events, `addoninfo.txt`, the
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

**Gen 11:** to compile are the rebuilt models, `vg_*`, `karst_*`, `creeper_*`, `lobby_*`, the 4 effect models, everything `mv_lodfar`, `--stock2` and `lod_foliage` wrote, the changed `ms_*` player models
(their hit box fix of 21 Dec was not in the build of 16 Dec), and the materials `mv_vista_*`, `mv_fall_*`, `overlay_ground_nf_plants`, `overlay_ground_nf_soil`, `mv_ground_bank`, `mv_bamboo_aged`, `mv_camonet`. The two notes
below are history (compiled since).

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
  **12,597 nav areas**, approach areas 454 s (BUILD_LOG_1.md "Stage 3", "Stage 4"). December: 62.9 min (mv-1.2.1, 21,733 nav areas), 115.1 min on a
  shared PC (mv-1.4, 22,467).
- **`build_maps.ps1` builds one map a call.** `final mg_monsoon` first, then the skybox line below; the skybox line alone does not build the main map.
- **The 3D skybox map needs its own build** (the main map's compile does not include it; its vpk holds no skybox world):
  `build_maps.ps1 final "mg_monsoon mg_monsoon_3dskybox"`, addon and map in **one quoted argument**, after the main map. Its log
  warns "No lightmap resolution volumes set": expected for a skybox map.
- Checking on it: report elapsed against about 65 min (more when other jobs share the PC), whether CPU or the build log moved since the last look, and the last log line.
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
| nav lines (`-nav`): area count | the nav mesh | mg_trenchwarfare lost FPS with 44k areas; this one had 12,597 at stage 4 and 22,467 with mv-1.4 (`check_play.py` check 9 estimates it before a compile, about 1.5 x too low). A count far above that means `func_nav_markup` did not apply |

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
   (or pick `mg_monsoon` in the Workshop Tools launcher). This is a local listen server; the bots of CS2's own config go within the first seconds.
2. Console: `map mg_monsoon`. Then `version` and note the build number in NOTES.md.
3. Expect in the console, in this order (read from the code; mv-1.8 has not been seen in CS2):
   - `[mv] mg_monsoon script mv-1.8 (23 Dec 2026: ...) - flags 5`
   - `[mv] round 1 start (mv-1.8 (...))`
   - `[mv] points: spawns 16/16, helicopters 1/1, guns 3/2, mounts 10, uniforms cached 32` (32 `mv_cache_*` models in `out/entities.json`)
   - `[mv] bot_quota was 10 (fill, CS2's mode config): set 0` where CS2's own config brought its ten bots
   - no `[mv] missing entity <name>` and no `[mv] error in ...` line
   - once a minute: `[mv] perf: X ms/tick avg, Y ms max, N ticks, H HUD calls/tick, P players (Q human), F flying, R rockets, S shells, tickets T/C, flags ..., HUD fails 0, ..., errors 0, top ...`
     (`src/90_main.js`; the version string is `VERSION` in `src/00_config.js`)
4. Bots: the script brings none; `bot_quota 14` in the console does. Those there as a round starts get roles for it. With fewer than 4 humans on a team, bots are also put in a helicopter, on guns and on one
   battery crew.
5. Work through [TESTING_MONSOON.md](TESTING_MONSOON.md) in its order and report only what fails.

While the game is open in tools mode on `mg_monsoon`, do not deploy (the tool holds with exit 3). Script-only iteration then
goes: close the map, `node tools/build_script.mjs`, deploy, `resourcecompiler -f -i ...\mg_monsoon.js`, load the map again.
