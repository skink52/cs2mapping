# create/playermodels: GMod player models -> CS2 player models

> **AI-generated code.** Written by Claude for skink52. [PolyForm Noncommercial 1.0.0](../../LICENSE), like the rest of the repo. The workflow, the choices behind it and the
> first batch are in [docs/creation/gmod-playermodels.md](../../docs/creation/gmod-playermodels.md).

Python 3 with numpy and Pillow. No Blender, Crowbar or SourceIO needed: the Source 1 formats are read here. Run with `python3 -I`
(the inputs are downloaded files); each tool puts its own folder on the path.

**Current process: mode `shadow` through `pipeline.py`** (the default). Every other mode is deprecated and stops unless `PM_ALLOW_DEPRECATED=1`;
see [docs/creation/gmod-playermodels.md, Current process](../../docs/creation/gmod-playermodels.md#current-process-read-this-first). Run `clothcheck.py` on the compiled models before a release (jiggle bones are cloth bones: crash risk).

| File | What it does |
|---|---|
| `pipeline.py <catalog.json> [--only slug,..] [--batch=N[,M]] [--no-download] [--no-preview] [--compile] [--jobs N] [--timeout S]` | The batch: every `chosen` catalog item downloaded, extracted, converted, previewed (incl. the hands check), compiled with `resourcecompiler`, reported (`<work>/reports/<slug>.json`, `summary.md`, `preview/contact_sheet.png`). One model failing doesn't stop the rest. |
| `ragdoll_fix.py --out <dir> [--root <dir>] [--scale 1.0] [--dump] <vmdl or folder>...` | Gives player models built from a decompiled agent the stock agent's ragdoll: per-body mass (272 kg total), inertia scale 7, damping, joint friction, read from `tm_phoenix.vmdl_c` in the VPK. Without it they compile with mass 0 / no friction and fly on death. Writes patched copies to `--out` (never in place); removes the decompile's empty `CPhysicsBodyGameMarkupData` (else "Duplicate target body"). Compiled and read back on mg_cs16, 5 Dec 2026; not yet seen in game. `pipeline.py` applies it to every model it converts. |
| `browse.py <catalog.json> [--out f.json] [--all]` | Workshop items tagged Model that aren't in the catalog: top rated (7/30/90/365 days) and "playermodel" searches, from the item list the browse pages embed. Prints the ones that look like player models (id, size, subscribers, title, author); all go to `<work>/logs/candidates.json`. Downloads nothing. |
| `gamebanana.py list <out.json>` / `get <list.json> <extract root> --ids a,b` | GameBanana CS:GO player models (category 7395): list through its public API; download the picked ones (md5 checked, retried), unpacked with 7-Zip to model and texture files only under `<extract root>/gb<id>/`. Catalog items use `"id": "gb<id>"` and a `url`; `fetch.py` then reads that folder. |
| `fetch.py <catalog.json> [--only id,..] [--no-download] [--scan] [--suggest]` | SteamCMD (anonymous) `workshop_download_item 4000 <id>`, then extracts `models/`, `materials/`, `lua/`. `--scan` lists every `.mdl` per item with its registered name (`player_manager.AddValidModel`, read as text), ValveBiped yes/no, height, head-joint height, a size-check scale (CS2 head joint / the model's) and the VMTs and colour VTFs missing from the item, into `<work>/logs/scan.json`. `--suggest` lists, per item, the models that pass the selection rules. |
| `gmod2cs2.py <model.mdl> <slug> --roots <dir,..> --template <dir> --out <content addon> [--skin N] [--bodygroup part=i] [--maxtex 2048] [--preview dir] [--report json] [--mode shadow]` (deprecated: `--fit`, `--own`, other modes; need `PM_ALLOW_DEPRECATED=1`) | One model: uniform scale only (no stretching), limbs turned into CS2's bind pose at their own lengths and skinned to the CS2 agent skeleton (`--fit`: the old stretch-onto-CS2-bones method), weights remapped (twist bones included), materials converted, body DMX written into a copy of the template's, vmdl from the template's with the paths swapped. Previews: `_source` (GMod pose), `_bind` (on the CS2 skeleton, joints dotted), `_posed` (skinned to the template's preview pose). |
| `review.py <catalog.json> [--slugs a,b \| --batch N \| --mode m] [--serve] [--summary] [--check] [--apply]` | Manual fit review before repackaging: queues changed models, serves a local page (GMod picture beside the new poses) taking one of four verdicts (good / redo / usable for its type / unusable), `--check` fails while any is unreviewed or to redo, `--apply` writes them into the catalog. |
| `compare_kit.py catalog.json <tag> <out dir> [--zip]` | Review kit for another reviewer: old build against a trial rebuild (both from `cs2view.py`) plus the GMod original, as `index.html` + JPEGs that open in any browser; verdicts saved in the browser and exported as JSON for `review.py --compare <tag> --import`. Share privately only. |
| `cs2view.py <content addon> <out dir> (--models a,b \| --list f) [--views front,side] [--force]` (`--stock`) | The model posed the way CS2 poses it: CS2's own world-model clips (read from the installed game) set each joint's turn and position, the compiled body DMX skinned to them: `<slug>_cs2.png`. The skin check without a server. |
| `gpujiggle.py` (module) | Source 1 jiggle bones on the GPU (OpenGL 4.3 compute shader, moderngl; doubles in the shader, float32 as a fallback; read-backs verified against GPU resets): a forest of jiggle joints, timelines of root-parent transforms and world placement, many timelines in one dispatch; numpy in and out, no cs2view dependency. cs2view.py's jiggle preview runs on it by default (`--cpu` / `CS2VIEW_JIG_CPU=1`: the CPU JiggleSim). |
| `test_gpujiggle.py <content addon> <scratch dir> [--models a,b \| --all] [--no-parity] [--no-one] [--rounds N]` (`python -I`) | gpujiggle against cs2view's CPU JiggleSim: every recorded joint turn of every jiggle run (max / mean degrees; a failing model is checked against the CPU reference's own spread at the GPU's precision: noise in its state and the same run in another float64 order, or float32-rounded inputs for the fp32 shader), cs2view.one() timed both ways, and the two run GIFs compared frame by frame. `--all` adds the reviewers' 14 models (0-degree bounds, a tip behind its joint, angle_limit 0); `CS2VIEW_JIG_PRECISION=fp32` tests the float32 fallback. |
| `poses.py` | Still poses for review (CS2's shooting pose, run, crouch, arms up, twist) on the skeleton a model is skinned to; the converter writes `<slug>_poses.png` with every model. |
| `handcheck.py <model.mdl> <template> <out.png>` | Close-up of both hands in CS2's preview pose and both wrists bent back 60° (rifle grip): where conversions break first. The pipeline writes `preview/<slug>_hands.png` per model; look at it before shipping. |
| `fit_hitboxes.py <catalog.json> [--only s,..] [--batch N] [--compile]` (or `--model m.mdl --vmdl v.vmdl --template dir`) | Moves converted models' head hit box onto their actual head (and the neck half as far), in place, from the template's own capsules (re-runnable). The converter does this too; this is for models converted before. |
| `hitview.py <content addon> <out dir> --models a,b [--stock] [--cpu]` | Hit box overlay for review: the model posed by CS2's clips (cs2view.py; rifle idle, crouch walk, in air; front and side) with every HitboxCapsule drawn over it, coloured by hit group and carried by its joint (shadow models: the `gm_` / `gmL_` joints). Writes `<slug>_hit.png` and `hitfit.json` (share of the body outside every capsule per group and pose; `--stock` adds the template agent as the baseline, 12 % in rifle idle). Added 16 Dec 2026 (mg_monsoon skins). |
| `hitboxes.py <template> <model.mdl>...` | Hit box fit: share of each body group's mesh outside every capsule, and the head-centre offset; the stock body as baseline. |
| `cleanup.py <catalog.json> [--prune] [--unchosen] [--dry-run]` | Frees disk: SteamCMD copies of catalog items, extracts of unused items, and with `--prune` every file in used items the chosen models don't need. Only catalog ids are touched. `--unchosen`: only the converted files of models no longer chosen (dropped in review). |
| `dupes.py <catalog.json>` | Possible duplicates: the same character from different items (names compared without packaging words). Scores each by quality (vertices, no flat textures) + Workshop ratings (lifetime subscribers and favourites, Steam's public details API) and writes `possible_dupes` into the catalog: MODELS.md and the server catalog flag them in the warnings. Duplicates are kept. `"distinct": true` marks another look of a character. |
| `batchnotes.py <catalog.json> <batch>` | Rebuilds `BATCH<n>.md`'s table from the reports, keeping the hand-written review below its marker. |
| `listmodels.py <catalog.json>` | Rebuilds `MODELS.md` (an index over `MODELS1.md`.., batch order, under 400 KB each): every converted model with a picture in CS2's pose (`img/<slug>.jpg`, cut from the posed preview), its CS2 path, source, status, warnings. Also `GALLERY.md` (picture grid, A-Z, fun skins first; still pictures `img/<slug>.jpg` that link to the running `img/<slug>.gif`), `PACKGALLERY.md` (the same cards grouped by Workshop pack); both are an index page plus numbered pages (`GALLERY1.md`.., at most `PAGE_BYTES`, 400 KB: GitHub shows only "View raw" for a 2.8 MB markdown file) and `img/poses/<slug>.jpg` (front view in every still pose). |
| `srcmdl.py <model.mdl>` | Source 1 studio model reader (MDL v44-49 + VVD + VTX v7): reference-pose bones, LOD0 skinned mesh, body parts, skin families, eyeballs. Prints a summary. |
| `vtf.py <in.vtf> <out.png>` | VTF 7.0-7.5 mip 0 decoder (DXT1/3/5 via Pillow, the 8-bit, 565, 4444, 5551 formats here) and a VMT reader (`patch` resolved). |
| `fbx_export.py` (Blender: `blender -b --factory-startup -P fbx_export.py -- <in.fbx/.glb> <out.npz> [--drop mat,mat]`) | A rigged humanoid FBX or GLB (Mixamo / Unreal / Riot bone names, e.g. The Models Resource rips) to an npz with the skeleton renamed to ValveBiped; `srcmdl.SrcModel` reads it like an MDL. |
| `fbxprep.py <catalog.json> <slug>` | For catalog items with `"fbx"`: runs the export (when the FBX is newer) and writes Source-style VMTs + PNGs from the `.mtl` (map_Kd, map_Bump, map_d -> alpha test) under `<work>/fbx/<slug>/`. The pipeline calls it; such items have `"id": 0` and a `"url"`. |
| `lol_export.py <out dir> [--only a,b] [--delay 6] [--headed]` | League of Legends champions (base skin, T-pose) as GLB from modelviewer.lol through its own Export button (Playwright + installed Edge); skips existing files and non-humanoids; `export_log.json`. |
| `lol_catalog.py <catalog.json> <glb dir> [--batch 12]` | Adds each exported champion GLB to the catalog (`lol_<champion>`, `drop_orphans`, known `fold_bones`). |
| `partlist.py <npz> [...]` | An imported model's materials and unmapped skinned chains (vertices, centre, size): to choose drop/fold settings. |
| `legcheck.py <catalog.json> [--batch N] [--jobs 8]` | Poses each model's legs (run, crouch) and ranks torn knee/foot skin. |
| `vpk.py <x_dir.vpk> [--list] [--prefix p] [--out DIR]` | Lists or extracts a Source 1 VPK (v1/v2). Used once for the base-game materials (HL2 + CS:S from the GMod dedicated server's `sourceengine/`) into `<work>/basegame/`. |
| `gma.py <file.gma\|.bin> [out dir]` | Lists or extracts a GMod addon archive (also the LZMA legacy `.bin`). Paths are sanitised; nothing in the archive is run. |
| `preview.py` | Textured software renderer for the previews (fork of `projects/cs21.6/preview/model_render.py`). |
| `togmod.py <gmod_ports.json> [--only s,..] [--compile] [--studiomdl exe] [--no-preview]` | The reverse: npz imports (It Takes Two, League) to Garry's Mod player models on the stock ValveBiped skeleton with the proportion trick; SMD/QC/VMT/VTF/lua under `C:\source1\gmod_ports\`, compiled with GMod's studiomdl. See the guide's "imports to Garry's Mod". |
| `gmodhands.py <gmod_ports.json> [--only s,..] [--no-preview] [--no-write]` | First-person hands (c_arms) for togmod.py's models: cuts the arms from the npz, fits them to Valve's c_arms skeleton, writes `models/weapons/c_arms_<slug>` through `srcmdl_write.py` (no studiomdl) and points the addon's lua at it. Default: the packs' members. Run after togmod.py, before gmod_publish.py. |
| `srcmdl_write.py` | Gives an existing compiled v48 MDL a new mesh: MDL patched (name, checksum, textures, body part), VVD and dx90 VTX written new. Used by gmodhands.py. |
| `make_arms.py <content addon> --models a,b [--upper 7] [--dry-run] [--undo]` | CS2 first-person arms: cuts a converted model's own hands and sleeves from its body DMX and points its .vmdl at them (stock template arms otherwise); compile the .vmdl after. Not the GMod hands (`gmodhands.py`). |
| `fpview.py <content addon> <out> --models a,b` (or `--list file`; `--stock`) | First-person arms preview: the arms `make_arms.py` cuts, skinned into CS2's own idle poses (rifle, pistol, knife; read from the installed game at run time) and drawn from the eye. `listmodels.py` puts `<work>/preview/<slug>_fp.png` under the pose strip. The weapon isn't drawn and the arm placement for a model's own arm lengths is an assumption. |
| `clothcheck.py <folder or .vmdl_c>...` (`--stock agents/models/..vmdl_c`) | Compiled models that can crash clients on mass model changes: two or more Cloth-flagged bones or a bound mesh morph (the test of cs2-cloth-fix, read only). Exit 1 when one is flagged. |
| `stock_arms.txt` | Models that keep CS2's own first-person arms (none to cut, or so bulky they fill the view). |
| `gmod_publish.py <gmod_ports.json> [--only s,..] [--visibility 2]` | Packs each compiled GMod addon as addon.gma + preview.jpg + workshop.vdf for `steamcmd +login <account> +workshop_build_item <vdf>`. Uploads nothing itself. |
| `gmod_ports.json` | The GMod picks: slug (its npz under `<work>/fbx/`), name, sex (m_anm / f_anm), GMod model path, stock reference skeletons. |
| `catalog.json` | Every item looked at: workshop id, title, author, `chosen` (and `skip_reason`, `looked_at` batch if not), `batch`, `slug`, `mdl`, optional `skin`, `bodygroups`, `depends` (other item ids whose files it needs), and the `paths` block. An item can appear more than once (two characters from one pack). |
| `MODELS.md`, `BATCH<n>.md` | The list of every converted model, and per-batch tables + review notes. |

## Paths (catalog `paths`, environment overrides)

| Key | Env | Default on the PC |
|---|---|---|
| `steamcmd` | `STEAMCMD` | `C:\steamcmd\steamcmd.exe` (downloads land in `C:\steamcmd\steamapps\workshop\content\4000\<id>\`) |
| `work` | `PM_WORK` | `C:\source1\playermodels\` = `extract\<id>\`, `preview\`, `reports\`, `logs\`, `template\` |
| `template` | `PM_TEMPLATE` | `C:\source1\playermodels\template\` (decompiled agent with ragdoll joints, see the guide) |
| `out` | `PM_OUT` | content addon `gmod_playermodels` (`csgo_addons\gmod_playermodels\`) |

Output inside the addon: `models/player/gmod/<slug>/<slug>.vmdl` + `<slug>_body.dmx`, `models/player/gmod/shared/` (template first-person arms,
sleeves, preview pose: one copy for all), `materials/models/player/gmod/<slug>/*.vmat|png`.

## Quick start

```
cd create/playermodels
python -I browse.py catalog.json                                 # new Workshop candidates (add picks: chosen false, looked_at N)
python -I fetch.py catalog.json --scan --suggest --only <ids>    # download, list candidates, apply the rules (--scale 0.8,1.6: fun skins)
# edit catalog.json: chosen, batch, slug, mdl for each pick
python -I pipeline.py catalog.json --batch=3 --compile --jobs 6  # convert, preview, hands check, compile, report (6 at once)
# review contact_sheet_batch3.png + <slug>_hands.png (warned models first)
python -I dupes.py catalog.json && python -I batchnotes.py catalog.json 3 && python -I listmodels.py catalog.json
# minigames server (slime-mg-gm): tools/model_catalog.py (list + a posed picture per model), then
#   tests/run.py --no-restart --only none --gmod-models (bots wear every model and fight; tests/results/gmod_models.md)
python -I cleanup.py catalog.json --prune                         # free disk once the batch is done
```
Runs longer than two minutes go under `autoport/watchdog.py` on the PC (download ~10 s per item; conversion 5-60 s per model, previews 1-3 min).
