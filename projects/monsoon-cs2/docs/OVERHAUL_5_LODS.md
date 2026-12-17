# Overhaul 5: LOD switch distances (research and design, 17 Dec 2026)

skink52: "Some of the props like bamboo go to low poly far too early, and are in their HQ state only when like 100 units away."

Research only. No file outside `out/scratch_ov5/lods/` and this doc was changed. Nothing was compiled, deployed or committed.
Every number below is **generated** (read from the mv-1.0.1 build files or computed offline). Nothing here is **in-game verified**.
The calibration walk (section 6) is the check.

## 1. Answer in short

1. **The bamboo is not losing detail. It loses its leaves.** `rs_bamboo_bundle` keeps all 5,974 leaf-card triangles in LOD1, but
   their UVs were clamped to 0..1. The source UVs run v -1..0 (GMod MDL), so after the clamp every card samples one transparent row
   of the leaf texture. Alpha test then discards the whole canopy from LOD1 on, and only bare culms are left: opaque leaf area kept is
   1.0 % at LOD1, 0.8 % at LOD2 and 2.5 % at LOD4 (`leaf_uv.py`). GPU A/B: 73 % of the clump's pixels change at the switch.
   The clamp is `tools/lod_decimate.py:124-128` (`write_smd`, 13 Nov 2026, also in `create/lod_decimate.py`). It was meant for
   re-projected atlas corners that overshoot by about 0.02. It also clamps every converted model whose UVs tile or are offset.
   **16 placed models are hit** (section 4).
2. **The bamboo switches early as well.** Its LOD1 is at threshold 20, which is **288 u from the clump's bounding-box centre** at
   skink52's 1920x1080. The clump is 300 u wide and its centre is 160 u up, so standing about 100 u off its edge already puts you
   about 270 u from the centre. That matches "HQ only within ~100 u".
3. **A switch threshold is a screen-size number, not 25 u per unit.** CS2 picks a LOD with
   `metric = 100 x distance / (H x cot(vfov/2) x instance scale)` and drops to LOD k once the metric passes `switch_threshold[k]`.
   The model's size does not enter it. At CS2's fov 90 (across 4:3, so vfov 73.74 deg and cot = 4/3) that gives
   **14.4 u per threshold unit at 1080p, 19.2 at 1440p and 28.8 at 2160p**. At the switch, one pixel is always threshold / 50 u.
   check_world's `LOD_UNIT = 25` matches a 1,875-px-high screen. Its pessimistic cases (x2, and scaled by model size) go the wrong
   way for this formula.
4. **Proposal:** fix the clamp (clamp each material to its own LOD0 UV bounds), stop growing the decimation cell with model size, and
   set thresholds from the measured error. Foliage stays at LOD0 to at least threshold 80 (**1,150 u at 1080p, 1,540 u at 1440p**).
   Cost on check_world's 7 eye points at 1080p: **+0.43 M** (7.51 to 7.94 M average), which is still under the 8.33 M check_world
   reports today. Inside the ov5 enclosure (OPT1) it is **+0.14 M** (2.82 to 2.96 M).

## 2. How CS2 picks a LOD (evidence)

- **Engine strings** (`links/bin_win64/scenesystem.dll`, read with `out/scratch_ov5/lods/dllstrings.py`): `sc_force_lod_level`,
  `sc_screen_size_lod_scale_override`, `sc_allow_dithered_lod` ("Allow use of dithered lod transitions"),
  `sc_dithered_lod_transition_amt`, `sc_fade_distance_scale_override`, `sc_instanced_mesh_lod_bias`, and a debug line
  "LOD Level: %d Draw Calls: %d Triangles: %d". A "screen size LOD scale" exists, so the selection is screen-size based.
  No LOD or model-detail setting is in `cfg/video_defaults_*.txt`.
- **The formula** comes from ValveResourceFormat (Source 2 Viewer), the community reader of these files. `ModelSceneNode.ComputeLodMetric`
  is `100 / (WindowSize.Y x ProjectionMatrix.M22 x MaxAxisScale / distance)`, with the distance from the camera to the model's bounding-box
  centre. `SceneAggregate.Update` (compiled world aggregates) is the same with `m_fMaxObjectScale` and `m_vLODOrigin`. Its docs say
  "a screen-size metric (100 / on-screen size of a unit sphere), not world units". Valve's wiki says the switch distance "is based on an
  inverse of the screen space". VRF is reverse-engineered, so the factor (whole or half screen height) is the one thing to calibrate:
  with half height it would be 7.2 u per unit at 1080p, and every 1080p distance below halves.
- **The compiled map uses our thresholds unchanged.** In `maps/mg_monsoon/worldnodes/n0.vwnod_c` (read with `wn_lods.mjs`, using a
  scratch copy of `create/s2/kv3.mjs` that adds KV3 types 26/27):
  - 146 of 167 aggregates carry `m_lodSetups`, one setup per instance (`m_nLODSetupIndex` per mesh), so each instance switches on its own.
    `m_fSwitchDistances` are the vmdl thresholds: banyan `[0, 32, 100]`, rs_jungle_tree `[0, 60, 120]`, the x16 props `[0, 480]`.
    `m_fMaxObjectScale` is the instance scale.
  - The 5,989 static scene objects (`rs_bamboo_bundle` x44, `rs_ferns` x446 and others) have `m_nLODOverride -1`. Their LOD comes from
    the model, whose compiled `rs_bamboo_bundle.vmdl_c` has `m_lodGroupSwitchDistances [0, 20, 60, 240]` and 11,230 / 8,906 / 6,666 /
    2,638 triangles.
  - Prop fade is compiled too (`m_flFadeStartDistance` / `m_flFadeEndDistance` on every scene object).
- **skink52's screen** (`userdata/.../730/local/cfg/cs2_video.txt`): 1920 x 1080, aspect 16:9, FSR off. So **K = 14.4 u per unit**.
- `out/upstream_cs2-map-mcp/docs/tools/models.md` says CS2 never switches LODs ("500-3300 u always level 0") and that stock models have no
  LOD groups. The second claim is wrong: the Aztec ferns and tropical plants have `[0, 35.45]`. The first claim does not fit the bamboo.
  The x16 props (threshold 480, 6,900 u) would look exactly like "never switches".

Switch distances, `d = t x K x scale` (scale 1):

| threshold | 1080p | 1440p | 1 px at the switch |
|---|---|---|---|
| 20 (bamboo, nypa, taro, vehicles LOD1) | 288 u | 384 u | 0.4 u |
| 32 (banyan copies LOD1) | 461 | 614 | 0.64 |
| 35.45 (stock Aztec plants) | 510 | 681 | 0.71 |
| 60 / 120 / 240 (lod_decimate defaults) | 864 / 1,728 / 3,456 | 1,152 / 2,304 / 4,608 | 1.2 / 2.4 / 4.8 |
| 480 (modelio x16 props) | 6,912 | 9,216 (past the 9,000 fog) | 9.6 |

## 3. Why the bamboo looks low poly (three causes, worst first)

1. **UV clamp (cause of the "low poly" look).** `lod_decimate.write_smd` runs `np.clip(UV, 0, 1)` on every material whose name
   does not start with `stock_`. On `rs_bamboo_bundle`, 89 % of the LOD0 leaf corners and 94 % of the culm corners are outside 0..1
   (leaf v -1..0, culm v -7.6..10.8). After the clamp the leaf v is 0..0.009 and the culm texture is a smear. Renders:
   `out/scratch_ov5/lods/ab/rs_bamboo_bundle_288.png` and `_864.png` show LOD0, then LOD1, LOD2 and LOD4: the canopy is gone from
   LOD1 on, and LOD4's few remaining cards are large green shards.
2. **The switch is close.** It is at threshold 20 (288 u). The threshold came from `lod_decimate.THRESH` and assumed 25 u per unit.
3. **The decimation cell grows with model size, but the switch does not.** `create/mdl2cs2.make_lods` multiplies the cell by
   `grow = max(1, size / 120)` ("a 300 u mech switches further away"). Under the unit-sphere metric that is false. The 325-u clump
   got a 1.35 u cell at the 0.4-u-per-pixel switch: p95 surface error 2.31 u (**5.8 px**), p99 3.05 u (7.6 px), and it saves only
   21 % of the triangles. The same affects every big GMod conversion switched at 20 (`lod_dev.py`): truss_span 7.4 px, hip_upper 5.8,
   hip_slick 5.6, t54 4.6, ural 4.2, m35 3.9, pbr 3.9, m113 3.3. The Apache's own chain (10 / 20 / 40 / 80) is at **7.7 px** at
   144 u, which matters because the player sees it up close.

The leaf cards are 53 % of the clump's triangles, and vertex clustering keeps every card. So decimation can only cut the culms. A LOD
with cell 0.5 keeps 97 %; cell 1.6 keeps 76 %; cell 3.2 keeps 63 %. The far-LOD lever for bamboo is thinning the cards, not clustering.

Fix simulated in scratch (`fixsim.py`: the same `lod_decimate.cluster`, each material clamped to its own LOD0 UV bounds, cells not
grown, written to `out/scratch_ov5/lods/fixsim/`). Pixels changed against LOD0 (`lod_ab2.py`, `ab/fix_rs_bamboo_bundle_*.png`):

| distance | cell 0.5 | cell 1.6 | cell 3.2 |
|---|---|---|---|
| 288 u | 0.3 % | 8.5 % | 23.6 % |
| 1,152 u | 0.9 % | 18.4 % | 43.6 % |
| 2,304 u | 1.5 % | 26.8 % | 60.0 % |

The canopy is kept in every LOD. Compare 73 / 91 / 95 % today at 288 u.

## 4. Every multi-LOD model the map places (today's chain, at 1080p)

Our chains come from the compiled `.vmdl_c` in the game addon (`model_lods.mjs`, `out/scratch_ov5/lods/compiled_lods.txt`) and the
stock chains from `out/sky_cache/*.lods.json`. Error is p95 symmetric surface distance (`lod_dev.py`, `lod_dev.json`).
"UV clamp" = LOD1+ texture broken by the clamp (`uv_clamp_scan.py`, `uv_clamp_scan.json`).

| model (placed, in play) | thresholds now | LOD1 at 1080p | LOD1 error | UV clamp |
|---|---|---|---|---|
| **rs_bamboo_bundle** (44) | 20 / 60 / 240 | **288 u** | 5.8 px | **leaves 1 % kept**, culm smeared |
| rs_nypa_palm (101) | 20 / 60 / 120 / 240 | 288 | 1.6 px | no |
| rs_taro (68) | 20 / 60 / 120 / 240 | 288 | 0.9 px | root material (2 %) |
| rs_elephant_grass_t17 / t21 (112 / 221) | 60 / 120 / 240 | 864 | 0.7-0.8 px | no |
| rs_jungle_tree (99) | 60 / 120 | 864 | 1.2 px | bark, foliage (opaque area kept) |
| rs_mangrove (23) | 60 / 120 / 240 | 864 | 1.2 px | bark; lianas 89 / 79 / 66 % kept |
| rs_coconut_palm (6), rs_jungle_palm (11) | 60 / 120 / 240 | 864 | 0.6-0.9 px | coconut bark |
| rs_ferns (446) | 120 / 240 | 1,728 | 0.3 px | no |
| banyan copies `models/mv/foliage_banyan/*` (858) | 32 (/ 100); large 100; medium_03 single | 461 (large 1,440) | p95 0.36-0.84 u, 0.6-1.3 px (max 1.8-2.8 px) | DMX, not clamped |
| stock Aztec ferns / tropical / yucca (about 1,500) | 35.45 (Valve's) | 510 | Valve's LOD1 is 40-50 % | n/a |
| stock banyans (skybox), anubis palms, cs_italy plants, weeds | single LOD | never | | |
| vehicles and guns from GMod (m113, m35, t54, ural, pbr, gaz69, m151, zpu4, m2, dshk, hip, nva case) | 20 or 60 / ... | 288 or 864 | 0.5-5.8 px | m113, m35, t54, gaz69, m151, zpu4, m2_gun, dshk_tripod, hip_upper, hip_slick, nva_ammo_case |
| hand-built: bunkers, FDC, tent, tower, walls, statues, naga, sandbags | 60-120 / 120 / 240 | 864-1,728 | 0.3-1.6 px (khmer_tower 3.2) | no (`stock_*` or 0..1 atlases) |
| hand-built through modelio (huts, school, bamboo_clump, fences, crates and 40 more) | 480 (x16) | 6,912 | about 0 | no. bamboo_fence's LOD1 is the same mesh (936 / 936), so the LOD does nothing |

Not placed but hit by the clamp: hind, huey, m60, skyraider, tent_gp, sandbag_fort, rs_hedge, w_ak47 / m14 / rpg7.

## 5. Proposal

### 5a. Tools (for the overhaul that edits `tools/`; nothing done here)

1. `lod_decimate.write_smd`: clamp each material to **its own LOD0 UV bounds** (`lo/hi` per material from the LOD0 faces), not 0..1.
   This keeps the 13 Nov overshoot fix and lets tiled or offset UVs through. Mirror it in `create/lod_decimate.py`
   (libsync), and add a gotchas row.
2. `create/mdl2cs2.make_lods`: drop `grow` (cells at `MAX_CELL` whatever the size), or keep it and scale the threshold up by the same
   factor. The switch does not move with size. Fix the comment.
3. Thresholds from error: `t_k = max(class floor, 50 x p95_k / budget, t_(k-1) x 1.5, today's t_k)`, rounded to 5. Drop a LOD whose
   `t x 14.4` passes the 9,000 u fog, or one that keeps more than 80 % of the previous LOD (`MIN_GAIN`).
   - Foliage (`rs_*`, banyan copies, bamboo_clump, grasses, reeds, rice, dead_tree, root_*, rubber_tree): budget 1.0 px, floors
     **80 / 160 / 320 / 640** (1,150 / 2,300 / 4,600 / 9,200 u at 1080p).
   - Hard surface: budget 1.5 px, never earlier than today.
   - modelio x16 props (480): leave them. Today their LOD1 never draws in practice; later, either drop the LOD or give them real
     thresholds.
   - Banyan copies: LOD1 32 to 80, LOD2 100 to 160. Their audit p95 is already under 1 px at 32, so this is for the look, not the error.
4. Re-run `gmod_assets.py lods` on the 16 placed clamp-hit models after 1-2. For `rs_bamboo_bundle` specifically: LOD1 = cell 1.6 at
   t 80 (76 %), LOD2 = cell 3.2 at t 200 (63 %). Drop the cell-0.5 LOD (97 %, no gain). Next lever: a card-thinning far LOD
   (keep half the leaf cards, scaled 1.4x) at about t 320.
5. `check_world.py` / `lod_banyan.py` / `occlude.py`: replace `LOD_UNIT = 25` with `K = H x (4/3) / 100` per resolution (14.4 at
   1080p as the main line, 19.2 at 1440p), times the instance's max scale, measured to the bounding-box centre. Replace the
   "x2" and "scaled by model radius" lines with a "half-height factor" line (7.2 u) until the calibration settles it.
   `lod_banyan.PIXEL` / `MAX_PX`: one pixel at the switch is `t / 50` u.

Proposed thresholds per model are in `out/scratch_ov5/lods/proposal.json` (`proposal.py` prints the table). Examples at 1080p:
rs_bamboo_bundle 20 / 60 / 240 becomes 115 / 170 / 395 with today's meshes (1,656 / 2,448 / 5,688 u), or 80 / 200 with the rebuilt
chain. rs_nypa_palm and rs_taro: 20 / 60 / 120 / 240 becomes 80 / 160 / 320. The elephant grass, jungle tree, mangrove and palms:
60 / 120 / 240 becomes 80 / 160 / 320. The truck, APC, tank and PBR LOD1 moves from 20 to 45-60. The Apache chain becomes
50 / 75 / 195 / 290.

### 5b. Cost (check_world 10's eye points, GPU occlusion from ov5 enclose's `occlude.py`, imported read-only by `budget.py`)

Drawn prop_static triangles, average / maximum. "7 eyes" = check_world's flag and base points; "grid" = 94 cluster eyes 900 u apart.
"A25" is check_world today (it reproduces 8.33 / 9.66 and occlude's 3.06 / 4.07).

| layout | A25 (check_world) | today, 1080p | **proposed, 1080p** | today, 1440p | proposed, 1440p | all LOD0 |
|---|---|---|---|---|---|---|
| no occlusion, 7 eyes | 8.33 / 9.66 | 7.51 / 8.68 | **7.94 / 9.10** | 7.94 / 9.24 | 8.48 / 9.87 | 14.82 / 16.58 |
| terrain + karst (today), 7 eyes | 6.20 / 8.45 | 5.73 / 7.82 | **6.02 / 8.23** | 5.96 / 8.15 | 6.36 / 8.76 | 10.55 / 13.25 |
| terrain + karst, grid | 7.17 / 8.93 | 6.48 / 8.00 | **6.86 / 8.42** | 6.85 / 8.67 | 7.35 / 9.22 | 13.00 / 14.94 |
| ov5 OPT1 (ring + D + cross galleries), 7 eyes | 3.06 / 4.07 | 2.82 / 3.91 | **2.96 / 3.93** | 2.95 / 4.03 | 3.13 / 4.11 | 4.50 / 5.51 |
| ov5 OPT1, grid | 4.07 / 5.76 | 3.69 / 5.31 | **3.91 / 5.54** | 3.91 / 5.66 | 4.18 / 5.93 | 6.55 / 9.01 |
| ov5 OPT2, grid | 4.33 / 5.76 | 3.92 / 5.29 | **4.15 / 5.52** | 4.15 / 5.66 | 4.43 / 5.94 | 7.16 / 9.32 |
| helicopter (9 eyes at z 1500), OPT1 | 5.34 / 6.59 | 4.74 / 5.69 | **5.00 / 6.04** | 5.04 / 6.12 | 5.38 / 6.48 | 9.77 / 11.70 |

Where the +0.43 M (no occlusion, 1080p, average over the 7 eyes) goes: rs_nypa_palm +106 k, rs_bamboo_bundle +97 k, rs_elephant_grass_t21
+97 k, t17 +52 k, banyan medium_01 +29 k, rs_taro +13 k, everything else under 10 k each.

**How the enclosure pays for it.** OPT1 takes 1,293 props out of play (4.21 M LOD0 triangles, to the skybox) and cuts the
average drawn by about 4.7 M (7.51 to 2.82 at 1080p). The proposed foliage distances cost 0.14 M of that. Inside the ring, the
proposal at 1440p (3.13 / 4.11) is still a third of today's check_world figure. There is room for more: with OPT1 at 1080p, even
**every prop at LOD0** is 4.50 / 5.51 M on the 7 eyes, under today's 7.51 M. So inside the enclosure, foliage floors of 120 / 240
(1,730 / 3,460 u) are affordable too, if the calibration shows that 80 is still too close.

Caveats: these are offline triangle counts. They are not frame times. They leave out terrain, world meshes, the 3D skybox (1.93 M),
shadows and overdraw, and alpha-tested leaf overdraw grows with LOD0 distance. "Proposed" uses today's LOD meshes at the new
thresholds; the rebuilt bamboo chain is within ±5 % of those triangle counts.

### 5c. Optional engine-side softening

`sc_allow_dithered_lod` / `sc_dithered_lod_transition_amt` exist (dithered cross-fade between LODs). Read their default values in
game (`help sc_allow_dithered_lod`) before relying on them. A map cannot set them for players.

## 6. In-game calibration (no build needed: the deployed mv-1.0.1 bamboo is the probe)

The bamboo canopy disappearing at LOD1 is an exact marker, so the broken build measures the switch itself.

1. Local listen server on mg_monsoon, `sv_cheats 1`, `cl_showpos 1`. Note the resolution: the formula says the distance scales with
   the window height.
2. Go to the isolated clump at **(3045, -876, 55)**, scale 1.03 (the nearest other bamboo is 826 u away). Its bounding-box centre is
   about **(3038, -869, 222)**.
3. Walk straight back along +x at standing height and note `getpos` where the leaves vanish. Distance to the centre:
   `sqrt(dx^2 + dy^2 + (z_eye - 222)^2)`.
   - Prediction (VRF formula, full screen height): **297 u at 1080p**, 395 u at 1440p.
   - Half-height variant: 148 u at 1080p.
   - check_world's assumption: 515 u.
4. `sc_force_lod_level 1` should show the same leafless clump up close (confirms that this is LOD1, not fade). `sc_force_lod_level -1`
   (or 0) puts it back; read the default first with `help sc_force_lod_level`.
5. `sc_screen_size_lod_scale_override 2` (if it takes a factor): the vanish point should move to about twice or half the distance,
   which shows the convar's direction. Reset it afterwards.
6. Repeat the walk at 2560x1440 (or a 720p window). The ratio of the two distances should equal the ratio of the screen heights.
7. Optional second probe: a banyan copy (`hr_aztec_banyan_medium_01`, LOD1 at threshold 32: predicted 461 u at 1080p; watch the thin
   branch tips).

Report: the distance, the resolution, and whether step 5 moved it. Use the result to set `K` in check_world / lod_banyan / occlude
and to pick the foliage floor (80 or 120).

If a cleaner probe is wanted later: a 32-u cube model with four LOD meshes coloured red / green / blue / white at thresholds
10 / 20 / 40 / 80, placed with a row of 100 u markers. The colour changes at 144 / 288 / 576 / 1,152 u at 1080p if the formula holds.

## 7. Files (all under `out/scratch_ov5/lods/`)

| file | what |
|---|---|
| `wn_lods.mjs`, `wn_agg.mjs`, `wn0.json`, `agg.json` | compiled world node: aggregate LOD setups and static scene objects |
| `s2/` | scratch copy of `create/s2` readers; `kv3.mjs` adds KV3 node types 26 / 27 (UINT32_ZERO / ONE). Port to `create/s2/kv3.mjs` later |
| `model_lods.mjs`, `compiled_lods.txt` | compiled LOD chain of each of the 155 placed addon models |
| `dllstrings.py`, `dll_lod_strings.txt`, `video_defaults.txt` | engine convar evidence |
| `props_table.py`, `props_rows.json`, `mg_monsoon_snapshot.vmap` | placed props from the mv-1.0.1 vmap snapshot |
| `lod_dev.py`, `lod_dev.json` | LOD error per model, in units and pixels at the switch |
| `leaf_uv.py`, `uv_clamp_scan.py`, `uv_clamp_scan.json` | UV-clamp damage per model and material |
| `lod_ab.py`, `lod_ab2.py`, `ab/*.png` | GPU (moderngl, Intel Arc B580) A/B renders at 1080p, CS2 fov |
| `fixsim.py`, `fixsim/` | the bamboo LODs rebuilt with the proposed clamp and cells (scratch only) |
| `proposal.py`, `proposal.json` | proposed thresholds per model |
| `budget.py`, `budget.json`, `budget.wd` | the cost table (watchdog log; 143 s) |

Sources: ValveResourceFormat `Renderer/SceneNodes/ModelSceneNode.MeshSelection.cs` (ComputeLodMetric), `Renderer/SceneAggregate.cs`,
`ModelLodInfo` docs (s2v.app); Valve Developer Community, VMDL LodGroup ("based on an inverse of the screen space"); s&box ModelDoc
notes on Switch Threshold.
