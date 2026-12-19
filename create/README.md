# create/: toolkit for original CS2 addons

> **AI-generated code.** Written by Claude for skink52's CS2 addons; collected here from
> [trenchwarfare-cs2](https://github.com/skink52/cs2mapping/tree/main/projects/trenchwarfare-cs2), [hellmatch-cs2](https://github.com/skink52/cs2mapping/tree/main/projects/hellmatch-cs2),
> [space-racer-cs2](https://github.com/skink52/cs2mapping/tree/main/projects/space-racer-cs2), [cs2-fighter](https://github.com/skink52/cs2mapping/tree/archive/cs2-fighter-anim-v3) and made project-neutral.
> Licence: [PolyForm Noncommercial 1.0.0](../LICENSE) (code) and [CC BY-NC 4.0](../LICENSE-CC-BY-NC-4.0.txt) (art, sounds), like the rest of the repo.
> Every file's header says where it came from; "(MIT)" in a header is the licence its source had before 30 Oct 2026, not the current one. Tested offline only unless the guide says it ran in CS2.

Python 3 with numpy, scipy and Pillow (ffmpeg for audio analysis and MP4 previews); Node 18+ for the tests, **Node 22.15+** for `anim/` and `s2/`
(zstd-compressed CS2 files). Run the tools from this folder (they import each other).
Environment variables instead of hard-coded project paths:
`CS2_ADDON_OUT` (generated content tree, default `../out/addon`), `CS2_MODEL_PREFIX` (folder under `models/` and `materials/models/`, default `props`; converted models go in `<prefix>/ext/`),
`CS2_PREVIEW_DIR` (turntable renders), `CS2_VPK_DIR` (folder with CS2's `pak01_dir.vpk` + the chunks you need), `CS2_SINGLE_LOD` (props that ship LOD0 only),
`CS2_SKELETON` / `CS2_BVH_DIR` / `CS2_AGENT_DIR` (animation), `CS2_SCRIPT_NAME` (script build), `CS2_VPK_INDEX` (pickled VPK index, optional).
A project copy of these tools can carry a `toolkit.json` next to them instead (model_prefix, out_env, tag, preview dirs, single_lod, the prop list,
fx names, skybox defaults; see `modelio.py`); `projects/trenchwarfare-cs2/tools/toolkit.json` is the example. Its values win over the environment.
Project copies are byte-identical to these masters (`libsync.json` copies), so project differences go in options or toolkit.json, never in the copy. Run Python tools with `python3 -I` when they read downloaded files.

The guide that explains how these fit together: [docs/creation/guide.md](../docs/creation/guide.md).

## Maps (.vmap)

| File | What it does |
|---|---|
| `dmx.py` | Lossless binary DMX (encoding binary 9) reader/writer: `DMX.load(path)` → elements; `save` reproduces the bytes. |
| `dmx9.py` | Binary DMX v9 reader/writer used by cs2-fighter, cs21.6 and trenchwarfare-cs2 (master copy; kept in step by `libsync.py`). |
| `primitives.py` | Closed solids (box, wedge, cylinder, prism, stairs, arch, extrude, revolve, sweep), FGD-default entities, `connect()` I/O, `brush_entity()`. *(cs2-map-mcp port, 10 Nov 2026)* |
| `meshedit.py` | Mesh editing on primitives Shapes: extrude / inset, bevel (convex shapes), subdivide, bend / twist / taper / noise, CSG cut, UVs and paint. *(cs2-map-mcp port, 10 Nov 2026)* |
| `mapops.py` | Batch map edits from JSON (cs2-map-mcp's map_edit): all-or-nothing, dry run, backup before overwrite. *(cs2-map-mcp port, 10 Nov 2026)* |
| `gen_layout.py` | Rooms and corridors from a plan: floors, ceilings, shared walls with door openings. *(cs2-map-mcp port, 10 Nov 2026)* |
| `gen_buildings.py` | Buildings and street fronts: hollow shells, floors, window and door openings, roofs. *(cs2-map-mcp port, 10 Nov 2026)* |
| `gen_world.py` | Outdoor builders: streets with kerbs, junctions, fences along a path, scattered props, banks. *(cs2-map-mcp port, 10 Nov 2026)* |
| `gen_kits.py` | Kits of stock parts placed by their real bounds (`kits/street_small.json`). *(cs2-map-mcp port, 10 Nov 2026)* |
| `gen_gameplay.py` | Competitive plans (defuse / hostage / wingman) with spawns, buyzones, sites and timings (each team at its rifle's speed, T 215 / CT 225 u/s, or `timing='knife'`); game-mode pieces (surf / bhop / kz). *(cs2-map-mcp port, 10 Nov 2026; team speeds 19 Dec 2026)* |
| `movement.py` (import) | The shared movement numbers: run 250, crouch 85, step 18, jump 55.83, crouch-jump 66.02, player 32 x 72 (54 crouched), eye 64.09 (46.08), weapon speeds (knife / C4 250, AK-47 / Galil 215, M4A4 / M4A1-S 225, AWP 200 / 100 scoped, scoped AUG / SG 553 150). Used by `check_play.py`, `spread.py`, `gen_gameplay.py` and `tools/reach.py`. *(reported by cs2-nav / community tables; not In-game verified; 19 Dec 2026)* |
| `gen_light.py` | Lighting presets: sun, sky, fog, probes, cubemap, lightmap resolution in one call (7 presets). *(cs2-map-mcp port, 10 Nov 2026)* |
| `gen_physics.py` | Doors, buttons, lifts, rotators, breakables and physics props with their keys and wiring. *(cs2-map-mcp port, 10 Nov 2026)* |
| `fxkit.py` | Stock particles, rain / snow over an area, lightning. *(cs2-map-mcp port, 10 Nov 2026)* |
| `matkit.py` | Materials: 9 patterns, photo to seamless PBR, colour variants, glass / emissive / water / decal / sign. *(cs2-map-mcp port, 10 Nov 2026)* |
| `sndkit.py` | Synthesised effects, WAV import (resample, loop markers) and their sound events. *(cs2-map-mcp port, 10 Nov 2026)* |
| `blenderkit.py` | Own props through headless Blender (8 templates or your own bpy script) to FBX + vmdl. Dry run tested only. *(cs2-map-mcp port, 10 Nov 2026)* |
| `mechkit.py` | Mechanics in cs_script: bundles `mech/*.js` (core, weapons, abilities, controls, minigames, hide and seek, story, modes) with a JSON config and a themed HUD. *(cs2-map-mcp port, 10 Nov 2026)* |
| `terrain_img.py` | Image-driven terrain: a height function or heightmap PNG (8 / 16 bit) as a `Field`, cs2-map-mcp's terrain ops (hill, valley, ridge, plateau, noise, flatten), erosion (stream gullies, droplets, scree, terraces, rock outcrops), protect masks, a detail layer that is exactly 0 on protected ground, paint (rock / mud / grass) and foliage density images, points scattered by a density image, hillshade previews. `export` / `detail` / `shade` commands. *(cs2-map-mcp port + our erosion, 11 Nov 2026; unit tested)* |
| `refimg.py` | Reference pictures: rectify a facade photo and read floors, window columns, palette and a clean wall crop off it; photo beside game frame sheets; a plan of a height Field over an aerial picture with marks. Suggestions to check by eye. *(cs2-map-mcp port, 11 Nov 2026; unit tested)* |
| `vmaplib.py` | Writes Hammer map nodes into a vmap: entities (`ent`), meshes, groups, vis groups. `key=` gives a node a stable GUID + referenceID (uuid5 of group + key; `set_key()`, `stable_id()`); without it they are random as before. |
| `hud_copies.py` | Adds copies of a `custom_hud_layout` entity to a map (`--name fdm_hud --copies 5`), so a script can spread players over several ~16 KB HUD buffers (Hellmatch, IRONFRAME). |
| `vsmart.py` | SmartProp (`.vsmart`) element tree and lint for the mistakes that make one place nothing (unguarded divisions, empty numeric defaults, LinearScale on end caps, unknown variables, duplicate IDs, missing models): `python create/vsmart.py tree|lint <file or folder> [--content <addon content>]`. Notes: [docs/creation/smartprops.md](../docs/creation/smartprops.md). |
| `vmesh.py` | `CMapMesh` writer that supports open meshes (boundary half-edges with face −1, as Valve's maps use). Face texture parameters: `polymesh_open(uvs=...)` fits each face's `textureAxisU/V` (shift in w) and `textureScale` to its uvs (`fit_face_params`, after ValveResourceFormat / s&box, MIT); `tex_axes=` (per face `(U, V[, shift, scale])`), per-face `scale=[...]` and `shift=`; `uv_mismatch(mesh, origin=<node origin>)` lists faces whose stored texcoords disagree with their parameters (Hammer's parameters are in world space, so pass the CMapMesh origin for Hammer-saved meshes). Texture sizes: `TEX_SIZE`, then `texsize.py`. *(19 Dec 2026; unit tested on synthetic faces; whether Hammer keeps fitted parameters when a face is edited is untested)* |
| `texsize.py <material.vmat>... [--addon <name or content folder>]` | A material's real texture size: the addon's source PNG / TGA named by `TextureColor`, else the compiled `vmat_c`'s first colour `vtex_c` header (addon game folder or pak01), else tool materials (toolsskybox 128, toolslightmapres / toolstrigger 64, measured offline from Valve's Hammer-saved addon_template vmap; toolsnodraw 64 assumed, not measured), else a fallback with a warning. JSON cache outside git (`TEXSIZE_CACHE`, default `~/.cache/cs2mapping/texsize.json`). *(19 Dec 2026; unit tested)* |
| `polyhaven.py list [--type models] / fetch <id> --work <dir> [--res 4k] / pack <gltf>` | Poly Haven (CC0) assets: lists them, fetches a model's glTF and its textures at a resolution (to `.part`, then renamed), packs glTF + bin + images into one GLB for `glb2cs2_multi.py`. Downloads are data: keep them in their own folder and read them with `python -I`. |
| `check_mesh.py <vmap>... [--json OUT]` | Validates every half-edge mesh (opposite/next chains, face loops, vertex and face-vertex counts, pinch vertices, `toolslightmapres` shells over 8,000 faces). Run before handing a generated map over. Exit 0 no bad mesh, 1 any bad mesh, 2 usage error or missing / unreadable map; last line `<map> <n> meshes <k> bad`. `--json OUT`: `{map, meshes, bad, problems: [{mesh, name, faces, errors}], level: "untested", manual_check_required: true}` (a list with several maps). Importable: `check(mesh)` -> problems, `check_map(path)` -> that dict. *(unit tested, 19 Dec 2026: `tools/tests/test_mapfab.py`)* |
| `mesh_geomcheck.py <vmap> [--top 60] [--group G] [--fail-above sliver\|twisted\|spike]` | Geometric face check (check_mesh checks topology, this the shapes): twisted faces, slivers, spike vertices, worst first with position and material. Exit 0 whatever it finds unless `--fail-above K`: then 1 when any finding is of kind K or more severe (sliver < twisted < spike); 2 usage error or missing map. No JSON report. *(unit tested, 19 Dec 2026)* |
| `check_play.py` (through a project adapter: `<project>/tools/check_play.py <vmap> [--only 1,6,T1] [--json f] [--map out.png [x0,y0,x1,y1]] [--nav-plan]`) | Offline gameplay checks rebuilt from the vmap (meshes by material, each solid prop's physics files as the compiler builds them: one convex hull per `PhysicsHullFile`): a 16-u walk graph (step 18, jump 55.83 and crouch-jump 66.02 from `movement.py`, body 18-68, ladder volumes) with an open / closed state for props the script removes; worlds in one piece, worlds kept apart, targets reachable, stuck pockets (and which a jump or only a crouch-jump gets out of), routes and mirror ratios, no-sight pairs, cover counts, buried / floating / under-water / inside-solid props (exact 5 x 5 re-test of what the grid flags), water edges and z-fight, path slopes and terrain holes, nav seeds on walkable ground (WALKABLESEED boxes and `point_nav_walkable` entities), NONAV / NONAVSPACE / NONAVNONSOLID over protected points, ladder volumes and the area the seeds flood; a nav estimate (the flood with NONAV nodes taken out, projected to nav areas from a compile's calibration) that fails when a station is off the nav or a bot route is lost, and `--nav-plan` to measure the markup the generator would write before regenerating (ported from monsoon pass 3, 12 Nov 2026); plus the project's own checks. Everything project-specific comes from an `Adapter` subclass. Validated on a synthetic map (pocket, ladder, wall, floating / sunk prop, exposed water edge). *(fork of monsoon's `check_play.py`, 12 Nov 2026; simulated)* |
| `spread.py <vmap> [--extent=x0,y0,x1,y1] [--json f] [--png f] [--speeds team\|knife\|T,CT] [--group 8] [--audible [1100]]` (or `spread.extra_check('t', 'ct')` in a check_play adapter) | First contact: both teams run out of spawn at once over check_play's walk graph (multi-source Dijkstra, T 215 / CT 225 u/s); the two fronts merged by time, cells grouped 8 x 8 per floor layer, and each newly reached group's probe cells tested with check_play's line of sight (eye 64 u to chest 40 u) against the enemy's reached groups (a pair skipped only when both are already spotted, as in cs2-nav); JSON of arrival times and first-contact pairs, a PNG of the arrival field with red contact lines. After cs2_meeting_points (MIT, method reimplemented). Limits: no boosts, jumps or acceleration; groups see across thin walls; the 2.5D line of sight errs toward blocked under overhangs. [docs](../docs/creation/competitive-analysis.md) *(simulated, not playtested; code unit tested on synthetic layouts, 19 Dec 2026)* |
| `build_script.mjs <build.json> [--out f] [--check]` | Joins a cs_script's NN_*.js modules into one shipped file under ONE import line from cs_script/point_script (auto: each const/enum of test/point_script.d.ts the modules use), optional baked JSON consts, "generated, do not edit" header; refuses module import/export; --check exits 1 on a stale build. Importable build(). *(neutral fork of monsoon's tools/build_script.mjs, 12 Nov 2026)* |
| `sim_balance.mjs <balance.json> [seeds=40] [players=32] [key=value]` | Runs a project mock (mode=balance json=1) over many seeds in parallel; reports round length, win rate +-1 SE, kills by source overall and per side, extras, against JSON targets; exit 1 on a crashed run. *(neutral fork of monsoon's test/sim_balance.mjs, 12 Nov 2026; simulated)* |
| `dump_entities.py <vmap> <out.json>` | Named point entities + spawns, for the mock engine. |
| `vmapgen.py` | Map-writing recipes for generators: `open_map()`; skies (`sky_files()` csgo_moondome vmat + equirect PNG per area, `sky_vmat()` env_sky `sky.vfx` with `F_TEXTURE_FORMAT2`, `env_sky()`); `room()`, `shell()`, `moondome(box, mat, toolsskybox=False)` (toolsskybox shell only on single-sky maps); `hint(box, 'Low')` (hintType by name), `path_hints()` (Low hints along a path, `merge=True` asserts no overlap), `assert_no_overlap()`; `cache_room()` (one hidden prop_dynamic per model, only those the map lacks), `sound_events()` (point_soundevent per event), `template_pool()` (point_template + null-model source prop), `nav_seed()` (func_nav_markup WALKABLESEED + toolsnavattribute mesh), `probe_volume()`, `map_params()`, `skybox_reference()`, `clone()`; `lmres_grid()`/`lmres_terrain()`/`lmres_box()` (toolslightmapres shells); `Terrain` (512-unit tiles, per-tile cell size, crack-free seams, `surf_z()` for spawn heights), `fix_pinches()`; `finish(d, out, group=..., entities_json=...)` (replaces only its own vis group, drops Hammer's sample entities and default box on the first run, rewrites `map_asset_references` + `map_subasset_reference_*` from the real entities, writes entities.json for the mock); `EditKeeper` (keeps the user's Hammer edits to generated objects, previous generated map vs latest save: by stable node GUID (`key=` on `ent()`, `room()`, `shell()`, `hint()`, `Terrain.build()`...; `vmaplib.set_key()`) + `digest()` of the content, so key/I/O/texture/vertex edits, grouped nodes and deletions all survive; maps without keys fall back to 0.75 u / 1° / bbox signatures; `user_edits.json`); `prune_refs(root)` (drops removed nodes from `visbility` nodes+hiddenFlags and selection sets; `finish()` runs it). |
| `patch_vmap.py <user.vmap> <out.vmap> [addon] [patch.json]` | Delta patch onto the user's latest map: drop classes / names, set keys on named entities, add entities. Re-runnable (skips entities already there) and recounts the asset references. Edit its `PATCH` block or pass a JSON. |
| `make_skybox.py <sky.vmap> <out.vmap> --half X Y [--edge-z Z] [--ring R] [--trees a.vmdl,b.vmdl]` | 3D skybox content at 1/16: a terrain ring from the main map's edge out to hills and a far ridge (vertex-painted blend material), stock trees on it. Sets `mapUsageType skybox`, adds a `sky_camera` (scale 16) if missing, re-runs replace only its vis group. The main map gets `vmapgen.skybox_reference()`. |
| `placer.py [<map.vmap> [props.json] [overlaps.json]]` (`--help`; exit 2 on a missing map) | Prop footprints (oriented boxes + z range on a grid): `Placer().footprint()/hits()/add()` keep set dressing from interpenetrating; `audit()`/`write_audit()` list overlapping pairs. Bounds from props.json, converted SMDs, a `STOCK` table (example values, estimated) or tree-name rules. On its own it audits a vmap's props. |
| `deploy_addon.py --addon NAME (--list FILE \| --tree DIR [--game-tree DIR]) --record-dir DIR [--vmap-base HASH] [--apply]` (always `python -I`) | Copies a project's staged files into the CS2 addon folders: dry run unless `--apply`; writes only files whose bytes differ (sha256), deletes nothing, backs up before replacing (checked), no writes through links. Held (exit 3) while `cs2.exe -tools` (Hammer) has the addon open, while a `-tools` instance gives no `-addon`, or while a `resourcecompiler.exe` compiles the addon (the dedicated server is not a tools instance). The addon's `.vmap` is replaced only when it is still a recorded base (`--vmap-base`, sha256 or CRC32) or what the last deploy wrote, else KEPT (`--strict-vmap` stops, `--force-vmap` overrides), and is always copied to `<addon>\backups\deploy_<stamp>\` first. Deploy list lines: `[game:]rel [<- src]`. `--merge-sndevents TAG` replaces only its block of `soundevents_addon.vsndevts`. Manifest + `<addon>_applied.txt` in the record dir; `--rollback <manifest> --apply`. *(fork of monsoon-cs2 `tools/deploy_monsoon.py`, 12 Nov 2026; used by trenchwarfare-cs2 `tools/deploy_tw.py`; dry run on the real addon, apply into temp folders)* |

Example generator: `d = vmapgen.open_map(src, out); K = vmapgen.EditKeeper(d, prev, 'gen'); …; vmapgen.finish(d, dst, group='gen', keeper=K, entities_json='out/entities.json')`.

> **Regenerating deletes things.** `finish()` replaces every node in its vis group, and with `drop_classes=` it also removes classes the generator owns
> (the user's own lights, probes and spawns included, whatever group they're in). Pass the previous generated map to `EditKeeper` so Hammer edits survive,
> and use `patch_vmap.py` for late changes. Details: [guide.md](../docs/creation/guide.md).

The porting side's `tools/vmapedit.py` (also reads the importer's keyvalues2 maps) and `tools/vmap_preview.py` (top-down + corner renders) work on any map too.

## Models and materials

| File | What it does |
|---|---|
| `glb2cs2_multi.py model.glb <addon content> <name> [--length L \| --scale S] [--yaw d] [--maxtex 2048] [--surface metal]` | glTF binary → static prop: SMD render mesh + convex hull SMD, a `csgo_complex` vmat per material, PNG textures, vmdl. Handles multi-material Sketchfab models; `--keep/--drop` filter nodes, `--credit` records the licence. |
| `mdl2cs2.py <model.mdl[,part2.mdl]> <addon content> <name> [--height H \| --length L \| --scale S] [--split legs=<bone regex>;upper=.*] [--yaw auto\|long\|deg] [--origin feet\|center] [--skin N] [--bodygroup part=i] [--only-parts a,b] [--drop-parts a,b] [--only-bones rx] [--drop-bones rx] [--arms-down 65] [--dynamic] [--report r.json] [--preview p.png]` | Source 1 / Garry's Mod model (MDL v44-49 + VVD + VTX, VMT/VTF via `playermodels/srcmdl.py` + `vtf.py`) → CS2 prop(s) in the bind pose: SMD + `csgo_complex` vmats (colour, normal green-flipped, rough/metal from `$phong`/`$envmap`, alpha test, self-illum, `g_flModelTintAmount 1`), PNGs ≤ `--maxtex`, one convex hull, LODs from `lod_decimate.py`. `--split` writes one model per bone group (a vertex follows its heaviest bone; legs/upper for mechs, same origin under the feet), `--arms-down` turns T-posed arms down by skinning, `--yaw long` lays weapons along +x muzzle first, several files sharing a skeleton merge (packs split into head/core/arm/leg). Weapons a model carries are left out with `--bodygroup part=<its empty choice>`, `--drop-parts` (body parts by name, fnmatch) or `--drop-bones` (faces owned by matching bones and their children): ironframe-cs2 `data/frames.json` `strip`. Report: bounds, hip_z, 3–6 hit spheres (k-means), hand/shoulder hardpoints, muzzle and booster guesses, LOD triangle counts; `<name>_skeleton.json` keeps the bones for a later rig pass. Used by ironframe-cs2 `tools/frames.py` / `tools/weapon_props.py`. |
| `gmod_assets.py <catalog.json> search\|details\|fetch\|list\|convert\|view\|report\|prune\|normals` (always `python -I`) | Garry's Mod Workshop models -> CS2 props for any project, from the project's own catalog (its `config` names the work folder for downloads (keep it outside the repo), the staging addon, `models/<prefix>/ext` and the report path). `search` reads the Workshop browse pages (text search) like `playermodels/browse.py`; `details` pulls each item's description through GetPublishedFileDetails and flags source words (rip, ported, Battlefield, Verdun, Sketchfab ...); `fetch` is SteamCMD anonymous with its own acf; `convert` runs `mdl2cs2.py` plus pivots, lua-offset `parts`, `ground`, multi-hull slabs, and turns vertex normals that face into the mesh (then rebuilds LOD1-4; `normals` does it to models already converted); `view` renders 4 sides; `report` writes `{name: {model, bounds, tris, replaces, credit, rip, rip_risk}}`. Per pack the catalog records author, licence note, rip, rip_risk, quality, status. *(fork of monsoon-cs2 `tools/gmod_assets.py`, 12 Nov 2026; used by trenchwarfare-cs2 `tools/tw_gmod_catalog.json`)* |
| `hardsurface_mat.py` (import: `MeshBake`, `derive`, `upgrade_set`, `gloss_from_vmt`, `rewrite_vmat`) | Hard-surface PBR for converted models (painted military metal): from colour + normal (+ source phong-exponent / env-mask gloss, self-illum) and the mesh, per-pixel roughness, metalness, AO, a team-tint mask, chipped-paint edge wear on convex feature edges (object space, so it works on Tripo atlases with thousands of UV charts), crevice grime, and a normal map from the albedo when there is none. `mdl2cs2.py` runs it by default (`--plain-mat` off); see [models.md](../docs/creation/models.md#hard-surface-materials-mechs-vehicles-armour). |
| `glbrig.py <file.glb> [target tris]` (import: `load`) | Rigged GLB (Tripo / Mixamo rigs) → the model dict `mdl2cs2.py` uses, so a GLB gets the same split / clips / hardpoints / damage skins path as a GMod model: skinned rest pose, Y-up → Z-up, Mixamo bones renamed to ValveBiped, optional quadric decimation (fast-simplification, pip) of the welded mesh with UV charts rebuilt. `mdl2cs2.py model.glb ... --decimate 21000 --retint 0.4`. |
| `glbmesh.py` (import: `load`, `weld`, `decimate_to`, `render`) | Load a single-texture GLB (e.g. Tripo3D, ~950k triangles), decimate it to a target triangle count with numpy only (seam-aware vertex clustering with a quadric position per cell; UV charts kept apart so no texture smearing or seam cracks) and render textured previews. No pip packages needed (the cloud workspace can't reach PyPI). Used by space-racer-cs2's Neon Racer cars (9k triangles), pylons and gates. |
| `ext_smd.py` | Reads/writes converted props (SMD + vmats) for re-texturing and previews. |
| `s2.py` | Minimal SMD + ModelDoc vmdl and vmat + PNG writers. |
| `modelio.py` | Writes baked meshes as Source 2 content: render/physics SMDs, `csgo_complex` vmat + PNGs, vmdl with LODs (`LOD_SCALE`; `SINGLE_LOD` props ship LOD0 only, empty by default: `CS2_SINGLE_LOD=a,b`, `single_lod`, or spec `'single_lod': True`). |
| `build_prop.py` | Bakes and writes one procedural prop: LOD meshes with a shared chart layout, atlas textures (colour/normal/rough/AO), vmat, vmdl, hulls, a turntable preview. |
| `geo.py`, `noise.py`, `shaders.py`, `bake.py`, `render.py` | Triangle meshes with per-chart UVs; 3D noise (fBm, ridged, cellular); procedural PBR materials (wood, rust, burlap, mud, paint…); the object-space baker (AO, edge/cavity masks, height → normal); a software renderer for previews. |
| `stock.py` | Maps chart materials to stock CS2 materials with real-scale tiling UVs (plank strips, box, cylinder), and can export a game texture as a non-animated `csgo_complex` copy. The tables are examples from mg_trenchwarfare: edit `STOCK`/`ASSIGN`. |
| `p_sandbag.py` | Example prop definition (`spec()` → `build_prop.build(name, spec)`). |
| `build_all_props.py <p_mod1,p_mod2 \| list.json> [names] [--no-preview]` | Builds every prop from spec modules (`specs()` → `{name: spec}`, or one `spec()`), records model, triangle counts and bounds in `props.json` next to `$CS2_ADDON_OUT`. |
| `clean_stale.py [props.json] [--dry-run]` | Deletes files under `materials/models/<prefix>/<prop>/` that the prop's vmdl no longer uses. Run before zipping a delivery. |
| `split_parts.py <model.smd> --name prop --axis x --min 120 [--hubs hubs.json]` | Splits a part (propeller, wheel, turret) into its own `prop_dynamic` model with its origin on the hub. The part is every welded piece entirely past the threshold. Re-runnable (keeps the unsplit SMD); writes the hub offset for the script. |
| `fx_models.py <addon> [--prefix fx] [--only tracer,marker,sight,bomb]` | Self-lit effect models (tracer streak, ground ring marker, ring-and-cross sight, finned bomb) with a `csgo_vertexlitgeneric` + `F_SELF_ILLUM` material writer `emissive()`. Double-sided quads, forward = +x. `ring()/bar()/quads(..., double=False)` make one-sided shapes: a bomb sight held between a pilot's camera and the ground, facing the camera, is invisible to players below. |
| `voxel.py <addon_out> [preview.png]` | Voxel models: `Grid` (box, ellipsoid, taper, cylinders, flame), greedy mesher with palette UVs, palette textures (4 face shades per colour) as unlit materials, skins as material groups (`Skin` input index = group order), `render_voxels` pictures, `star_tris` crossed quads, `null_model`, an `F_TEXTURE_ANIMATION` strip material. The CLI builds a demo ship. `edge_trim(g, trim)` turns the body's top outline into a glowing trim colour (Neon Racer's look: dark hull, trim index in `palette(glow=...)`). |
| `smd_view.py <addon_out> <out.png> --model m.vmdl[@x,y,z,yaw] --eye=x,y,z --at=x,y,z [--sky png] [--skin NAME]` | Software render of generated SMD + vmdl + unlit vmat textures: textured z-buffer, `_trans` alpha test, near clipping, equirect sky, CS2's FOV (90° at 4:3 = 106° at 16:9). Use `--eye=` with "=" for negative values. |
| `vpkdir.py`, `vtexread.py` | Index a CS2 VPK directory, pull files out of the chunks, list a `vmat_c`'s textures, decode `vtex_c` mip 0 to PNG (LZ4/uncompressed; DXT1/5, BC4/5/7, RGBA8888). |

Example: `CS2_ADDON_OUT=out/addon python3 -c "import build_prop, p_sandbag; build_prop.build('sandbags', p_sandbag.spec(0))"`.

## Server plugins (serverplugins/)

CounterStrikeSharp plugins for community servers. Index: [serverplugins/README.md](serverplugins/README.md). `ClothCrashGuard`: stops
the client crash caused by setting a model with jiggle (cloth) bones on a dead player; case report, test setups and results.

## Player models from Garry's Mod (playermodels/)

GMod workshop player models (ValveBiped) -> CS2 player models on the stock agent skeleton: SteamCMD download, GMA extract, scan, convert,
preview, compile, report, from one catalog. Index: [playermodels/README.md](playermodels/README.md); guide: [docs/creation/gmod-playermodels.md](../docs/creation/gmod-playermodels.md).
`playermodels/srcmdl.py` is the skinned superset of the porting side's static `tools/mdlmesh.py` (bones, weights, body parts, skins, eyeballs);
`playermodels/vtf.py` also reads VMTs.
`playermodels/gpujiggle.py` is a reusable tool: Source 1 jiggle bones (vmdl JiggleBone settings) stepped on the GPU (OpenGL 4.3 compute via moderngl), many timelines in one dispatch, numpy in and out; cs2view.py's preview uses it, `test_gpujiggle.py` checks it against the CPU.


## Hats from Garry's Mod (hats/)

GMod Workshop hats, glasses, masks and headphones -> CS2 hat models on the agent skeleton (every vertex on `head_0`) that a server
bone-merges onto any player (`FollowEntity`), with 12 fit copies for GMod models' lower heads. Placement from the items' Pointshop
lua, else an automatic fit; previews on a stock agent head and converted player models. Index: [hats/README.md](hats/README.md);
guide: [docs/creation/gmod-hats.md](../docs/creation/gmod-hats.md). Reuses `playermodels/` (readers, materials, DMX writer).
## HUD and loading screens

| File | What it does |
|---|---|
| `panorama.py` | Helpers for generating a custom HUD (`custom_hud_layout`): css rule builder, `P()` panels (`hittest="false"`), `place()` pinned boxes, `show_when()`, pixel-font glyph rows (`glyph_font`/`gtext`/`stext`, one image panel per character), Hellmatch-style `char_line`, `preload()` (makes CS2 compile the loading slides, radar and icon), `hide_with_scoreboard()`, and `write()` which asserts no duplicate ids and no lone rule on a switched class. `python3 panorama.py <addon_out>` writes the worked example. |
| `hud_check.py <layout.xml> \| --addon <out> --name <layout> [--states s.json] [--out prefix] [--bg png]` | Stand-in for Panorama: lays the HUD out at 1920/2333 wide (1080 high), draws it with the real pictures and flags fit-children/unsized panels, `margin-bottom`, non-top `vertical-align`, negative margins outside flow rows, children outside their parent, unsupported panel types, duplicate ids, an id on the top panel, and anything under CS2's own kill feed / team counter / money-health row / chat. States JSON: `{state: {panelId: {add, remove, text, glyphs}}, "_chat_top": 800}`. Exits 1 on any problem (use it as a build gate). |
| `loading.py slides <addon_out> <map> img1 img2 [...] [--css-check]` | Loading-screen slides `<map>.png`, `<map>_1.png`… (cover-scaled to 1920×1080, at least 2, stale ones deleted; `--css-check` fails if the HUD css doesn't preload each). Also `overlay` (CS2's column, loading bar, 4:3 and 21:9 edges sketched on a slide), `radar <addon_out> <map> <img> minx miny maxx maxy [--game dir]` (flat PSD + `resource/overviews/<map>.txt`), `overview`, `icon` (white 64×64 SVG), `workshop <in> <out.jpg> [WxH]` (shaded, saved under 1 MB). |

## 2D art

| File | What it does |
|---|---|
| `pixfont.py` | Original 8×8 arcade pixel font: `render` (outline/shadow), `draw` onto a numpy canvas, `logo` (gradient + drop shadow), `text_voxels` for voxel signs. Credit "Space Racer for CS2 by skink52" if you ship the glyphs. |
| `retro.py` | 32-colour palette with named colours, Bayer `quantize`/`quantize_rgba`, `up` (nearest ×k), `shade`, `nearest`, `scanlines`, value `noise`, `pixel_sphere` planets. |
| `skies.py <out.png> [theme] [seed] [style]` | Pixel-art equirect skies (2048×1024): gradient, dithered nebula, stars, planet/sun, city or mountain horizon. Theme dict `sky=(top, mid, horizon)`, `glow`, `planet=(colour, kind)`, `scenery`; `EXAMPLE_THEMES` has six. `style='neon'` (black sky, glowing horizon grid, line-drawn sun/planet, glowing skyline; Neon Racer) and `style='depth'` (underwater surface, light shafts, far silhouette, marine snow; Depth Racer), pixelated to `NEON_PAL` / `DEPTH_PAL` via `pixelate()`. |

## Sound

| File | What it does |
|---|---|
| `chiptune.py <out_dir>` | Sound-chip synth (importable): polyBLEP pulse, 16-step triangle, LFSR noise, 4-bit envelopes, sweeps, low-pass, crunch, a note tracker (`render_part`/`bars_of`), `mix` with 5 ms fades, and `write_wav(..., loop=True)` with smpl + cue loop markers. The CLI writes demo effects and a loop. |
| `synth.py <out.wav>` | Offline band synth (numpy + scipy): distorted guitar, bass, lead with ping-pong delay, pad/choir/organ, synthesised drum kit, sidechain pump, convolution reverb, bus compressor, limiter. The CLI renders an 8 s demo. |
| `music_analysis.py <audio> [--json]` | Describes a track: tempo, key, LUFS / true peak / LRA (ffmpeg loudnorm), band balance, centroid, onset density, section boundaries. Needs ffmpeg. |
| `sndevents.py` | Sound-event writers: `event_3d` (csgo_mega, full to 20 % of range, silent at range), `event_base`/`event_base_3d`, `event_music_flat` (flat 0–100000 curves), `event_csgo_music` (`volume_convar = "snd_menumusic_volume"`, `vsnd_files`), `wrap`, and `merge(template, events, tag)`, which replaces only the `// ---- <tag> …` / `// ---- end <tag> ----` block. |
| `merge_snd.py <template.vsndevts> <ours.vsndevts> --tag NAME [-o OUT]` | Merges generated events into the addon's `soundevents_addon.vsndevts`, keeping everything else. Re-runnable (replaces its own block); fails on a name clash outside the block. |

## Animation

Animated bodies: your own clips for CS2's agent skeleton (from CMU mocap or keyed poses), checked and shipped as an invisible rig model
that a script plays clips on, with a stock agent bone-merged on top. From [cs2-fighter](https://github.com/skink52/cs2mapping/tree/archive/cs2-fighter-anim-v3) (Puppet Brawl).
The whole pipeline, the rig's vmdl format and the exact Hammer/script setup: [anim/README.md](anim/README.md).

| File | What it does |
|---|---|
| `anim/rig.mjs`, `anim/m3.mjs` | The skeleton (`CS2_SKELETON` or `anim/cs2_skeleton.json`, made with `s2/skeleton.mjs`), FK, mirroring, SMD writer; maths. |
| `anim/bvh.mjs`, `anim/retarget.mjs` | BVH reader; mocap → agent skeleton (CMU joint names by default, other sources via a joint map). |
| `anim/clip.mjs`, `anim/mocap_move.mjs` | Clips: cut from mocap, aim, stand on the support foot, retime with key pairs (120 Hz take frames), blend into a stance, foot lock, floor clamp, loop, finish. |
| `anim/post.mjs`, `anim/pose.mjs`, `anim/posture.mjs`, `anim/hands.mjs` | Hinge IK for knees/elbows, twist bones, arms out of the body, hip and ankle limits; pose helpers; a pose from a short spec + keyed postures; hand shapes. |
| `anim/validate.mjs <smd or folder>` | Joint checker: knees/elbows the wrong way, twisted thighs, ankles out of range, limbs inside the body. Run after every animation change. |
| `anim/rig_vmdl.mjs` | Writes the rig: ModelDoc vmdl (`AnimationList`, `bone_cull_type = "None"`, default `idle`), one hidden triangle per bone, every clip + a mirrored `_m` twin, dark vmat. |
| `anim/preview.mjs`, `anim/render.mjs`, `anim/analyze.mjs`, `anim/gallery.mjs` | Contact sheets / MP4 of clips on a real agent mesh (ffmpeg); find and view strikes in CMU takes. |
| `anim/test_smoke.mjs` | Self-contained test on a synthetic skeleton + BVH (no CS2 files). |

## Compiled CS2 files (s2/)

Readers for CS2's compiled resources (`*_c`), straight from the game's VPKs (`--vpk <CS2>/game/csgo` or `CS2_VPK_DIR`). Their output is Valve data: keep it out of git.

| File | What it does |
|---|---|
| `s2/vpk.mjs <vpk folder> [regex]` | Lists / reads files in `pak01_dir.vpk` + chunks (JS twin of `vpkdir.py`). |
| `s2/kv3.mjs <file_c> [BLOCK]`, `s2/resource.mjs` | Resource blocks + binary KV3 (v1–v5, LZ4/zstd); prints a file's blocks as JSON. |
| `s2/skeleton.mjs <model.vmdl_c> <out.json>` | Bones, parents and bind pose of a model (the agent skeleton for `anim/`), plus hull, attachments, sequences, materials. |
| `s2/agent_mesh.mjs <agent.vmdl_c> <out.json>` | Agent skeleton + skinned third-person meshes for the animation previews. |
| `lod_decimate.py <addon> <out> <model dir under models/> ... [--keep-lod1 a,b] [--lightmapped-from vmap]` | Faithful LOD1-4 for SMD static props decimated from LOD0 (quadric vertex clustering per material, UVs re-projected then shared per cluster and LOD0 chart, so tiled textures hold and the lightmap baker sees connected surfaces); largest cell within ~1 px at each switch (thresholds 20/60/120/240); rewrites the vmdl's RenderMeshList + LODGroupList. Lightmapped props (from the vmap) keep the two LODs that draw fewest triangles. Thin wire: keep its own LOD1. |
| `weld_cracks.py <body dmx> <out> [tol]` | Closes seam cracks in a skinned DMX body (split vertices that drifted apart): merges boundary vertices only, closest first, groups capped at tol, weights averaged. Needs dmx9.py (mg_trenchwarfare tools). |
| `s2/fp_gloves.mjs <agent.vmdl_c> <out.json> [--vpk <game/csgo>]` | An agent's first-person default gloves (glove draw call of `firstperson_default_gloves_arms`) with weights by bone name, UVs in DMX orientation, for putting stock gloves under custom sleeves. |
| `s2/prop_mesh.mjs <model.vmdl_c>... [--json out]` | Real bounds (and meshes) of stock props, for placing and stacking them by their true size. |

`s2/vendor/meshoptimizer/` is meshoptimizer's decoder (MIT, Arseny Kapoulkine; licence alongside).


## Scripts (cs_script)

| File | What it does |
|---|---|
| `starter/` | The starter project `python cs2mapping.py new-project <name>` copies into `projects/<name>/` (`__NAME__` / `__ADDON__` filled in, the licence pair generated from the root `LICENSE`): a small cs_script on the current API (a button press counted and said in chat), `run.py` (`check`: api.py --strict, tscheck, mock engine; `deploy` through `deploy_addon.py`; `compile` / `build` through `tools/rcompile.py`; paths from `cs2mapping.toml`), the mock's `entities.json`, README (AI disclaimer, how to make the map in Hammer), NOTES (status), TESTING. The template itself is never built; edit it here, and `tools/tests/test_new_project.py` checks a copy. *(13 Dec 2026; a copy simulated: api 0 problems, tscheck OK, mock OK)* |
| `build/build.mjs <config.json> [--name NAME]` | Assembles a cs_script game: sorted `coreDir` files + `const NAME = <json>` data + sorted `adapterDir` files under one `cs_script/point_script` import → `out/addon/maps/scripts/<name>.js`, plus `build/core_test.cjs` (core + data, `module.exports`) for Node tests. Config: `name`, `coreDir`, `adapterDir`, `data` (`{CONST: path}` or `{path, default}`), `imports`, `exports`, `out`. `CS2_ADDON_OUT` / `CS2_SCRIPT_NAME` override. |
| `build/build_all.example.sh` | Reference build order to copy: test module → models → HUD → **HUD check gate** → sounds + merge → sky / slides (css-checked) / radar / icon → map + mesh check + entity dump → script → tscheck → mock run → ship docs. |
| `context.py <project> [--lines 40] [--max-bytes 12000] [--json]` | A compact snapshot of a project or port to read before its long documents: its resume / to-do / next-steps sections with line numbers, uncommitted files, recent commits, scripts and the API they use (unknown and deprecated calls flagged), overrides such as `weapons.vdata`, test commands, and each document's outline. Reads only; an optional `context.json` in the project steers it. |
| `../cs2mapping.py project-report <project> [--vmap FILE] [--json]` | One read-only report from `context.py`, `test/api.py` and `tools/mapdigest.py` together: where the project stands, its scripts against the typings (invalid, deprecated, allowed), and with `--vmap` the map's entity counts, references and the `RunScriptInput` names it sends that no script answers. |
| `test/api.py <word> [--examples N] [--json] \| --members <Type> \| --list \| --check <script.js or glob> [--strict] [--json] [--allow FILE \| --no-allow] [--allow-lines]` | Looks a call up in the typings instead of trusting memory: signature, doc, whether it is deprecated and what to use instead, and with `--examples` lines from this repo's scripts that call it. `--check` lists every `Instance.` / `Entities.` / `GameRules.` / `Console.` call a script makes that the typings do not declare (INVALID, exit 1) or mark deprecated (DEPRECATED with the current spelling; exit 1 with `--strict`). Deprecated calls kept on purpose are listed with a reason in `test/api_allow.txt` and show as ALLOWED. A script-input name or an `Instance.On<Event>` registered twice in one file is a WARN (CS2 keeps the first input handler); a WARN never fails. It also reads JavaScript held in a `.py` generator. A fast first check; `tscheck.sh` is the complete one. To move a script off deprecated calls: `python tools/jsapi.py <script.js>` (report), `--write` (rewrite). |
| `test/point_script.d.ts` | Valve's cs_script API declarations (from the CS2 Workshop Tools; Valve's file, not covered by this repo's licence). |
| `test/tscheck.sh <script.js>...` | Type-checks scripts against it (`npm i -g typescript`). |
| `test/mock_point_script.mjs <script.js> [entities.json] [key=value …]` | Runs the real script on a stand-in engine: joins, inputs, damage, kills, respawns, chat, disconnects, round flow; options for traces, engine-call counts, timing percentiles, churn/slot-reuse/warmup scenarios and HUD checks. Exits 1 on any exception or call outside the API. Works on port `_io.js` scripts too. Since 19 Dec 2026 it keeps the first `OnScriptInput` handler (as CS2 does) and flags the second, models `GameRules.TerminateRound` / team scores / warmup, carries save data between runs (`save=`, `savemax=`) and applies `ServerCommand` at the end of the tick (`cmdnow` for the old way). *(Unit tested / Simulated in the mock, 19 Dec 2026)* All options: [test/README.md](test/README.md). |
| `test/dts_check.py [--install] [--copies] [--remote] [--against FILE] [--json]` | Says whether `test/point_script.d.ts` still matches Valve's copy in the CS2 install, the newest GameTracking-CS2 copy (`--remote`, through `gh api`, by hand), and every project copy `libsync.json` lists (`--copies`, run by CI): the declarations added, removed and changed. Read only; exit 1 on a difference. *(Unit tested, 19 Dec 2026)* |

Node sims of the pure game (balance, soak) live in each project; the method is in [guide.md](../docs/creation/guide.md#6-testing-before-cs2).

## Keeping the projects in step

`libsync.py` + `libsync.json`: shared files (`vmaplib.py`, `dmx.py`, `dmx9.py`, `point_script.d.ts`, the trenchwarfare mesh/bake libs, Space Racer's `s2.py`/`synth.py`, `tools/vpk.py`)
are mastered here and copied byte-for-byte into each `projects/<name>/` folder, which stays buildable on its own (and deploys to the PC as-is). The neutral tools above that started in a game repo
are tracked as forks: when the origin changes, `check` says so and lists the commits to review.

| Command (from the repo root; `--root DIR` for separate checkouts) | |
|---|---|
| `python3 libsync.py check` | Drift report: copies that differ (with which side is newer) and forks whose origin changed. Exit 1 if anything is out. |
| `python3 libsync.py push [repo ...]` | Copies the masters out to the project folders. |
| `python3 libsync.py pull <file> <repo>` | A fix was made in a project's copy: make it the master, then `push`. |
| `python3 libsync.py ack <neutral file\|all>` | A fork's origin changes were reviewed (generic parts ported here): mark them seen. |
| `python3 libsync.py add <file> <repo> <path>` | Track another copy. |

## Elsewhere in this repo

- Project-doc templates (README, TESTING, HANDOVER, CREDITS, Workshop compliance…): [docs/creation/templates/](../docs/creation/templates).
- Custom weapons (vdata override + FBX/GLB rigging onto stock weapon skeletons): [`tools/weapons/`](../tools/weapons) and [docs/creation/custom-weapons.md](../docs/creation/custom-weapons.md).
- Radar renders, sky panoramas from six faces, moondomes, vis hint fitting, stationary-light placement: the porting passes in [`tools/`](../tools) work on original maps too.
