# mg_monsoon overhaul 5 (17 Dec 2026): stone pillars, tunnel post-processing, walled map, temple D, lions

AI-generated (Claude) for skink52. **Design only.** Nothing in this page has been implemented, generated, compiled, deployed or
downloaded. Overhaul 4 (artillery, helicopter weapons, HUD; [OVERHAUL_4.md](OVERHAUL_4.md)) owns `src/`, `tools/mv_places.py`,
`tools/p_arty.py` and `test/mock.mjs`, and is regenerating the vmap now. All work below starts after overhaul 4 lands. The
third-person helicopter camera is a separate overhaul 5 item: [OVERHAUL_5_HELICAM.md](OVERHAUL_5_HELICAM.md).

The research and the scripts are in `out/scratch_ov5/<key>/` (pillars, tunnelpp, enclose, temple, lions, lead). The lead re-checked
the shakiest claims and measured the reconciled layout again. Section 8 lists what was re-checked.

## 1. The feedback (skink52, mv-1.0.1 in game, verbatim)

> Some of the large stone pillars near T spawn do nto meet the ground and thus have see-through bases, possibly elsewhere too. The post
> processing when you go into the underground by t spawn is slow and makes the screen black and then returns for semingly no reason.
> FPS is still quite bad so I think we can overhaul the map too, given there is an angkor wat temple type thing, we can use sone walls
> to enclose the entire map so that we can put more of the map into skybox instead of in the active play, and allow for more
> visibility culling by interrupting sightlines with the large stone walls. You may need to scale up the zone D temple for this, as
> it's a significant overhaul. Also, the lion statues in zone D are still quite ugly, find a decent prop that isnt AI generated to
> replace it with somewhere.

## 2. Quick fix Q1: see-through bases on the karst towers ("large stone pillars")

**What they are.** No pillar *prop* stands within 2,200 u of T spawn (-3900, 2900). The large stone pillars behind T camp are the karst
towers, which are world meshes built by `mv_terrain.karst_mesh` (`tools/mv_terrain.py:130`). The two that face the camp are
K2 (-4300, 4500) and K3 (-3000, 4350). skink52 should confirm this (decision D1).

**Root cause (confirmed and re-measured by the lead).** `mv_terrain.py:135` puts the whole foot ring at one height:
`z0 = L.height(axis) - 70`. The towers stand on the valley side slope. Re-measured with `layout.height`:
- K3: ground 539.9 at the axis, 444.1 at the south foot (bearing -114°, r 280).
- K2: 529.9 at the axis, 439.0 at the south foot.
- K1 (flat ground): 442.6 and 436.3, so no gap.

On the downhill side the 70-u burial runs out. The mesh is open at the bottom (polymesh_open), its inside is backface-culled, and
`karst_cut` removes the terrain under it. A slot therefore looks straight through the tower and into the terrain hole.

Measured feet above the terrain mesh (`out/scratch_ov5/pillars/karst_gap.json`):

| Tower | Columns above ground (of 44) | Worst gap | Face |
|---|---|---|---|
| K3 (-3000, 4350) | 14 | 42.2 u | south, toward T camp |
| K2 (-4300, 4500) | 11 | 36.9 u | south, toward T camp |
| K7 (-5300, -2200) | 7 | 25.4 u | NE |
| K4 (1400, 3900) | 10 | 19.3 u | S |
| K6 (-1500, -4100) | 10 | 16.6 u | N |
| K1, K5, K8 | 0 | buried 32 to 53 u | — |

The hole never reaches outside the wall: the margins are 28 to 56 u. Stone *props* are closed at the base, so none of them is
see-through.

**Exact change (`tools/mv_terrain.py`, karst_mesh; not owned by overhaul 4, but it needs a regenerate):**
1. Add a helper `mesh_min(x, y)`: the minimum of `L.height` at the tile-grid corners of the 3 x 3 terrain cells round each point, using
   the tile_res cell size.
2. After `X`, `Y` are computed, add `zz[:, 0] = np.minimum(zz[:, 0], mesh_min(X[:, 0], Y[:, 0]) - 48.0)` and pull the foot ring in to
   row 1's xy so it drops vertically. Leave every other row alone, so crowns, `top` and the landable crowns do not move.
3. Return `foot_z` / `z_min`. `make_map.py:93` sizes the karst probe box from `z_min`.
4. Fix the docstring at `mv_terrain.py:131-132`.

**New check, so it cannot come back.** Add check_world 2k "world-mesh feet". It FAILs any karst foot vertex above mesh_z - 16 and any
karst_cut cell outside the wall. Use `out/scratch_ov5/pillars/karst_gap.py` as its body.

**The same sweep found a second fault: props hanging off edges.** Nine stone props have a corner more than 6 u above any support, and
check_play 6 passes them:
- 4 zone D naga balustrades, corner gaps 28 to 73 u. Their inset `HT-16` (`mv_places.py:2280`) predates the 64-u-deep model.
- 4 slope rocks near (2700, -1800), worst 30.9 u. The rock placers sink by the origin only (`mv_places.py:650, 2400, 2428, 2474,
  2697`).

Fixes:
- check_play 6 samples the corners at 95 %, fails on the worst corner > 12 u, and skips a corner that has a surface 12-60 u above
  its base (tunnel false positives).
- The rock placers use the lowest ground under the footprint, `W.ground(..., 'min')` or `mesh_min`.
- The naga inset goes away with the temple rewrite (section 5). If the temple is not rewritten, use `HT - half_depth - 4`.

## 3. Quick fix Q2: the tunnel "goes black then returns"

**Root cause (confirmed; the lead re-counted the compiled entities).** The master `post_processing_volume` is not in the compiled map:
- `make_map.py:76` creates it with `clone()` and gives it no mesh. post_processing_volume is a SolidClass, so resourcecompiler drops it.
- The vmap has 22 volumes. The decompiled `default_ents.vents` of the deployed vpk has 21, and none of them is master
  (`out/scratch_ov5/tunnelpp/ents/...`, re-grepped by the lead: 21, no `master`).

So the valley runs on engine-default exposure with **no** grade. Entering a T gallery switches to the tunnel volumes' grade, LUT,
tone map and exposure window: fade 1.0 s, exposure speed 1.0. Leaving switches back.

Coverage gaps make it repeat. `tunnel_exposure()` (`mv_places.py:860-886`) skips any 256-u piece whose ground comes within 8 u of
the box top. Gallery coverage:
- T gallery 0: 64 %; the 145 u at the T-spawn portal (-3380, 2600) is uncovered.
- T gallery 3: 77 %.
- CT sap: 46 %, in three islands.

Every gap starts another 1-s fade. Ruled out with evidence: the underwater volumes (no overlap), the lightning env_fade (pale, alpha
26), the vpost / LUT (fine), and scripts (none touch post-processing).

**Exact changes:**
- **A. `make_map.py:76`.** Give the master a `vmesh.box_mesh` child (±64 u round (256, 0, 3000), TER.NODRAW), the same way
  `mv_places.py:884` does. Set `exposurespeedup 3.0`, `exposurespeeddown 2.0`, `fadetime 0.5`, and keep min/max 0.6/1.35.
  Verify: S2V-extract default_ents should give 22 volumes, one of them `master true`.
- **B. `tunnel_exposure()`** (`mv_places.py`, overhaul 4's file, so after it lands):
  - Clip the box top to (lowest ground over the box - 8), with a minimum of 72 u above the floor, instead of skipping the piece. Fall
    back to 64-u boxes if needed.
  - Run each chain from where the roof starts to where it ends.
  - Keys: `fadetime 0.25`, `exposurespeedup/down 4.0`, `minexposure 1.0`, `maxexposure 2.0`.
  - Target: 100 % centreline coverage (`out/scratch_ov5/tunnelpp/coverage.py`).
- **C.** If the galleries are still too dark, raise the lamps from 380 to about 600 lm (range 170 to 220) rather than raising exposure.
- **E, the fallback, if skink52 does not want the grade in the valley (decision D2):** delete the 19 tunnel volumes, keep only the
  meshed master, and let the lamps light the tunnels.

Side effect to be aware of: fix A turns on the overhaul 2 film grade (teal and amber, bloom) and the 0.6-1.35 exposure cap in the valley
for the **first time in game**. The same meshless-master bug is in `tools/postfx.py:242` and in mg_trenchwarfare (decision D3). Add a
cs2-gotchas line: "a meshless post_processing_volume, master included, is dropped by the compiler".

**Q1 and Q2 do not depend on the wall overhaul.** They should ship as mv-1.0.2 on overhaul 4's next compile, or straight after it.

## 4. The map overhaul: walled valley, outside moved to the skybox

### 4.1 What CS2 actually culls (evidence)

- **Precomputed vis traces world geometry only.**
  - The mv-1.0.1 compile log (`C:/source1/cs2port/logs/mg_monsoon_final_watch.log`) says "Convert RTE with 191426 triangles". That is
    terrain and karst; prop_static is 17.98 M LOD0.
  - Clusters were capped: "Target 73792 clusters, clamped to 4094".
  - "9248 cluster lists": props get per-cluster membership, so they **are culled** by vis but **never occlude**.
  - cs2-gotchas 212 and 215: prop_static (visoccluder off), toolsnodraw, clips, triggers and Exclude-from-Vis meshes do not block.
  - So the walls must be **world meshes**, with real material on every face that must block.
- **Props.** Per-object frustum culling, model LODs (the switch scale is not calibrated: 25 or 50 u per unit), and `fademaxdist`
  (compiled; not yet confirmed in game).
- **Fog does not cull** (a lead correction). `env_gradient_fog` has `farz -1` and `fogmaxopacity 0.42` (`make_map.py:71-72`), so
  nothing past fog end is hidden. The research proxy and check_world 10 count props past 9,000 u as culled. Re-measured with no fog
  cull (`out/scratch_ov5/lead/occ_nofog.wd`): today reads 0.5 M higher (grid average 7.66, not 7.17). The walled layout reads only
  0.2 M higher (4.66, not 4.48), because the walls already hide the far props.
- The 3D skybox (1.93 M) is drawn every frame, whatever is culled.
- No runtime GPU occlusion culling is documented or visible in our logs.

### 4.2 Chosen layout: "LEAD A" (enclosure OPT2 + the temple's C3/C2 + the B court)

Sketch (GPU render): **`out/scratch_ov5/lead/sketch_leadA.png`**. The researchers' options are `out/scratch_ov5/enclose/sketch_opt1.png`
and `sketch_opt2.png`.

Ring and courts:
- **Outer ring** (Angkor Thom style), a world mesh **640 u** above local ground with a gallery roof profile. It is the chamfered
  polygon (-5800, -1500), (-3000, -4600), (5600, -4600), (5600, 1500), (3000, 4600), (-5800, 4600).
  - The west wall sits at **x -5800**, not -5600, so the waterfall (FALL_X -5600) and its pool stay in play. The fall pours through a
    water gate.
  - Water gates (arches, solid above about 150 u over the water) go where the river crosses the west and east walls. The intact PBR
    at x 5450 stays inside.
  - K2, K3, K4 and K6 sit on or near the line and act as bastions.
- **B court** (Angkor Wat second enclosure) round the bridge flag: x -1400..1400, y -1500..1500, **480 u**.
  - 4 land gopuras on the roads, 2 water gates on the river. Gate positions are in `out/scratch_ov5/enclose/walls.py` (C_GATES).
- **Temple D** (section 5): C3 outer walls **320 u**, the C2 gallery 200 u, with the river as its south moat.
  - D's west triple gopura (1750, 900) faces the B court's east gate (1400, 972). The temple plan's west causeway (1450 to 1750,
    y 900) **is** the link between them: a naga-railed causeway between the two courts.
- **Moat** about 600 u wide outside the ring: one water sheet, no props. Then the sky shell.

Reconciling the two proposals:
- The enclosure researcher's D court (x 1700..3500, y 520..1560, 480 u, 5 gates) and the temple researcher's C3/C2 cover the same
  ground. The temple plan wins: it carries the gameplay detail (flag, aid, DShK, routes).
- Measured, a 320-u C3 costs almost nothing against 480 u: grid average 4.48 against 4.40 M. So the temple keeps a believable 8 m wall.
- The temple researcher's idea of using D's east wall (x 3450) as the map boundary is **rejected**. It would push the boundary west of
  CT-side country and the PBR, and the outer ring at x 5600 already does that job.
- The B court is worth keeping. Without it the grid average rises from 4.61 to 5.36 M and the maximum from 6.09 to 6.51 (LEAD C
  against LEAD D).

### 4.3 Measured result (offline vis proxy, GPU; `out/scratch_ov5/lead/occ_lead.wd`, `results_lead.json`)

Prop triangles drawn, M. LODs switch at 25 u per unit; "@50u" is the pessimistic LOD scale. The grid is 94 ground eyes on a 900-u grid,
each counted as a vis cluster. The 7 eyes are the 5 flags and 2 bases, also as clusters.

| Case | Grid avg / p90 / max | @50u avg / max | 7 eyes (cluster) avg / max | Heli z 1500 avg / max |
|---|---|---|---|---|
| Today (terrain + karst) | 7.17 / 8.23 / 8.93 | 8.62 / 10.54 | 7.58 / 8.83 | 7.41 / 9.22 |
| Today, no fog cull | 7.66 / 8.39 / 9.02 | 9.16 / 10.57 | 7.94 / 9.04 | 7.99 / 9.22 |
| Enclosure OPT2 (researcher) | 4.33 / 5.01 / 5.76 | 5.13 / 6.52 | 4.26 / 4.81 | 5.44 / 6.45 |
| **LEAD A (chosen)** | **4.48 / 5.15 / 5.90** | 5.26 / 6.86 | 4.44 / 5.42 | 5.57 / 6.69 |
| LEAD A, no fog cull | 4.66 / 5.32 / 6.18 | 5.48 / 7.23 | 4.58 / 5.42 | 5.84 / 6.69 |
| LEAD B (C3 480 u) | 4.40 / 5.10 / 5.85 | 5.15 / 6.80 | 4.38 / 5.14 | 5.54 / 6.62 |
| LEAD C (no B court) | 5.36 / 6.02 / 6.51 | 6.41 / 7.62 | 5.70 / 6.40 | 5.82 / 6.98 |

**Estimated per-frame total (props + wall cores + skybox):**
- Today: 7.66 + 1.93 = **9.6 M** average, 9.02 + 1.93 = **11.0 M** worst. This uses no fog cull; it is the honest figure.
- LEAD A: 4.66 + about 0.4 (walls) + about 1.2 (rebuilt skybox) = **about 6.3 M** average, 6.18 + 0.5 + 1.4 = **about 8.1 M** worst.
- That is about **35 % fewer on average, about 26 % fewer worst-case**.
- The lion and naga swap (section 6) is not in these figures. It removes up to about 1.0 M more at any eye that sees D.

The worst eye remains the CT firebase hill (3000, -2300), which looks over the valley walls. The next items are its own sandbags
(0.96 M LOD0) and cover on its north slope.

### 4.4 Skybox move list (LEAD A ring)

**Leaves the main map:** 1,398 props, 4.63 M LOD0 (`out/scratch_ov5/lead/outside_leadA.txt`). No gameplay entity stands outside
the ring.

| Family | Count | LOD0 |
|---|---|---|
| hr_aztec_banyan_medium | 134 | 1.76 M |
| hr_aztec_banyan_small | 238 | 1.14 M |
| hr_aztec_banyan_large | 15 | 0.37 M |
| rs_ferns | 124 | 0.25 M |
| aztec_tropical_foliage_large / medium | 121 / 78 | 0.24 / 0.13 M |
| rs_nypa_palm | 37 | 0.22 M |
| elephant grass, palms, taro, mangrove, bushes | about 270 | about 0.4 M |

Also outside the ring:
- karst K5 (4900, 3200), K7 (-5300, -2200) and K8 (5700, -1300), rebuilt as skybox silhouettes. Landable crowns K1, K4 and K6 stay.
- The east marsh beyond x 5600.
- The far probes and 4-5 vis hints.

The 3D skybox gets a front band at the new shell (the moat's outer bank):
- crowns only behind a 640-u wall: LOD1-only `lod_banyan` copies, then tree cards;
- temple silhouettes from stock `aztec_skybox_bldg_a/b/c_01` (1,900-3,055 tris each).

Target `sky_review` budget: about 1.2 M, down from 1.93 M.

**Stays in play:** the waterfall and its pool, the PBR, every flag, base, pad, tunnel and road.

### 4.5 Helicopter airspace rule

- **Soft box at the moat's outer edge, x ±6400, y ±5200**, with a hard wall at +300 (6700 / 5500). Today it is 7000 / 5700.
- **AIR_Z goes from 4200 to 5000, and SKY_Z1 from 5600 to 6400**, to give back height for the area lost: about 17 % of the box's
  area. The sky shell is toolsskybox, so the height costs nothing.
- Walls top out at about 1,300 u absolute. The nearest pads are 830 u (T) and 1,076 u (CT) from the ring, so landings are unchanged.
- Helicopters fly over every wall. Gopura clips stop infantry from climbing out.
- The script reads the box from layout.json (track W publishes it, and the overhaul 4 owner of `src/` applies it).

### 4.6 Risks

- **The model is a PVS proxy.** Real clusters are coarser (4,096 cap), so in-game culling may be weaker. Confirm in game with
  cl_showfps at the 7 standard spots (Playtest 5 numbers as the baseline), and in Hammer with Map > Load Compiled Vis Data.
- **Walls only cull if they are vis-relevant world meshes.** No Exclude-from-Vis, no toolsnodraw on blocking faces. Every gopura
  needs a solid lintel and tower, or sight leaks over the opening (the proxy left gates open to the sky, so it is conservative).
- **Compile time.** Vis already takes 1,228 s against the cluster cap, and nav took 114 min. More wall area grows the regions; real
  occlusion should shrink the merge. Measure both.
- **Layout constants move** (SKY_*, AIR_*, possibly MAP/TERRAIN extents), and radar, board, nav, check_play and make_sky follow
  them. Integrator's choice: keep TERRAIN_X/Y (7168 / 6144) and leave the outer terrain as cheap world mesh behind the wall. That is
  less churn than shrinking the terrain.
- **Gameplay:** long sightlines across the floor are lost (B to D, A to C), and the B fight becomes a gated court (decision D6).
  Gate stalemates are the conquest risk, so give every court gate at least one breach nearby.
- The LOD switch scale is still uncalibrated (Playtest 5's LOD walk).

## 5. Temple D scale-up (plan: `out/scratch_ov5/temple/temple_plan.json`)

**Why.** D's cost is the statues, not the architecture.
- Within r 900: 218 props, 1.31 M LOD0. 10 guardian_statue at 76,900 tris each (0.77 M) and 6 naga_balustrade at 56,556 each
  (0.34 M) make up 1.11 M of that.
- Every p_temple spec is single-LOD (`p_temple.py:748`).
- Its "walls" are 104-u enclosure_wall props, which cannot block vis.
- Temple props at D sit within 3.6 u of the ground, so D is **not** where the see-through bases are.

**Design (an Angkor Wat analogue, facing west toward the road spur):**
- **Knoll.** TEMPLE (2600, 900) moves to (2600, 1000); TEMPLE_R 420 becomes 560 and TEMPLE_FOOT 820 becomes 1000. The south rim (about
  y 440) meets the river edge (y 423 at x 2600): check it against the bank, and bridge it with the existing ghat.
- **C3 outer enclosure.**
  - World-mesh walls 320 u high, 48 u thick, with a 64-u footing skirt: west x 1750, north y 1900, east x 3450. The south side is
    open to the river, which is the moat.
  - Gopuras: a triple at the west (1750, 900), singles at the north (2600, 1900) and the east (3450, 1000).
  - 2 collapsed breaches, (2100, 1900) and (3450, 1550), dressed with `aztec_wall_03_collapsed_edge_01` / `rubble_corner_01`.
- **West causeway** (1450 to 1750, y 900), naga-railed, from the B court's east gate. West court: 2 enterable libraries at (2050, 700)
  and (2050, 1100).
- **C2 gallery** on the knoll rim, half-sizes 540 x 480 (x 2060..3140, y 520..1480).
  - Solid outer wall 200 u above the court; gallery 112 u wide, roofed, so it covers infantry from helicopters.
  - 3 baluster windows per side as firing slits; 4 corner towers (khmer_tower x 0.8) and 4 axial gopuras.
- **C1 central terrace**, half-size 128, +144 u, carrying the central prasat (khmer_tower x 1.25, top about zc + 664) as the landmark.
- **Gameplay sites.**
  - Flag D pole at c + (-290, -250).
  - Aid D at a fixed spot, c + (-480, -100), in the roofed west gallery: 242 u from the pole, in place of today's 510-u fallback.
  - The DShK moves to C1 at c + (100, -100), covering the ford (decision D9).
- **Shared builder** for every wall (ring, B court, C3, C2): `wall_run(a, b, H, T, style, skirt=64, coping, breaches, gates)` in a new
  `tools/mv_khmer.py`. It makes a world mesh with a low-poly core (about 5 k tris per 512-u bay), its height taken from the highest
  ground on the run, and its footing 64 u under the lowest. The ornament (face towers, lions, nagas) is prop_static with LODs and fade.
- **Budget.** About 0.55 M LOD0 at D, against 1.31 M today, for a complex about 3 x the size. Replace the procedural rubble and
  `paving_slabs` with stock de_anubis / hr_aztec pieces and world paver floor, and delete the dead `*_blobs` / `*_old` variants
  (`p_temple.py:295-363, 453-539`).

## 6. Statue shortlist (nothing downloaded)

The current lions are **not** AI-generated: they are our own SDF sculpt (`p_temple.singha_sdf`, `p_temple.py:366-450`), meshed at
0.7 u. That is why they look lumpy and cost 76.9 k tris each. No stock CS2 prop is a Khmer lion. Eight candidates were rendered for
comparison in `out/scratch_ov5/lions/stock_candidates.png`, among them anubis statue01 (a pharaoh) and generic/stone_statue_01
(European). Workshop searches found nothing usable (unchanged since docs/ASSETS.md 13 Nov).

| # | Asset | Licence | Tris | Use | Verdict |
|---|---|---|---|---|---|
| **A** | "Guardian Lion, late 12th-early 13th century", Minneapolis Institute of Art (artsmia). Photogrammetry of a real Bayon-style Khmer lion. https://sketchfab.com/3d-models/guardian-lion-late-12th-early-13th-century-535bcbb6be3848c59e3c6ff2700bca0b | CC0 | 64 k | replaces guardian_statue | **Recommended** |
| B | "1987.14.1 Naga Finial", Cleveland Museum of Art. Angkor Wat period bronze. https://www.sketchfab.com/3d-models/1987141-naga-finial-67e041ad74ac4571bb8084783e9a7565 | CC0 | 150 k | naga balustrade hood | Recommended (optional) |
| C | "3 stone lion perched in its jungle", Azad Balabanian. Legion of Honor scan. | CC BY 4.0 | 233 k | fallback | European lion |
| — | Stock anubis statue01_head + aztec_sculpture_corner_face_01 | stock | 1-8 k | if downloads are refused | rubble and plinth only |

Two researchers found A and B independently. Re-read the licence on the page at download time.

**Plan for A.**
1. Download into a new empty folder (e.g. `C:/source2/projects/khmer_lion/src`) and convert with `create/glb2cs2_multi.py`.
2. Scale it to about 72 u on the existing 23.6-u plinth (about 100 u in all, as now), so the hulls (`mv_stock.py:256`) and the
   placements need no change.
3. Decimate to LOD0 about 7 k, LOD1 about 2 k and LOD2 about 600.
4. Bake the albedo and normal, with the khmer_stone moss as a detail layer.
5. Keep the path `models/mv/guardian_statue`.
6. Saving: about 0.7 M at D. Credit the source in CREDITS.md.

Placement in the new temple: one pair at each of the 3 C3 gopuras, the C2 west gopura and the C1 west stair, 10 in all.

## 7. Implementation plan: parallel tracks (start when overhaul 4 has landed and released its files)

| Track | Owns (writes) | Work | Depends on |
|---|---|---|---|
| **Q, quick fixes** (ship first, as mv-1.0.2) | `tools/mv_terrain.py` (karst_mesh, mesh_min), `tools/make_map.py` lines 76-77 only, `tools/check_world.py` (2k), `tools/check_play.py` (check 6), `mv_places.py` blocks `tunnel_exposure` and the 5 rock placers only | Sections 2 and 3, A + B | overhaul 4 releases mv_places.py |
| **S, statues** | `tools/p_temple.py` (guardian_statue, naga, LODs for every spec, dead variants), `tools/mv_stock.py:256` bounds, the new asset folder, `docs/CREDITS.md`, `docs/ASSETS.md` | Section 6; it can start the moment D7 is approved (it does not touch overhaul 4's files) | D7 / D8 |
| **W, walls + layout** | `tools/layout.py` (ring, gates, courts, AIR/SKY, TEMPLE*), new `tools/mv_khmer.py` (wall_run), `tools/make_map.py` (everything else: drop props outside the ring, moat, gate clips, hints), `layout.json` export | Sections 4.2, 4.5 | Q merged in make_map.py; D4-D6 |
| **D, temple** | `mv_places.py` `temple()` block and the D flag/aid/DShK lines (`L.mounted_guns` through W) | Section 5, using `mv_khmer.wall_run` | W's wall_run API; S's models |
| **K, skybox** | `tools/make_sky.py`, sky_review | Section 4.4 front band, karst silhouettes | W's ring constants |
| **Integrator** | the generate, all checks, the compile, `NOTES.md`, docs, `src/` heli box line (after overhaul 4) | Merge order: Q, then S, then W + D, then K. One regenerate, then the checks: check_play, check_world (10, the new 2k), hull_fit, `karst_gap.py`, `prop_corner_gap.py`, `coverage.py`, `occlude.py` on the new vmap, `count_d.py`. Then one compile under the watchdog: the old map took 114 min, so expect more. | all |

**Q (mv-1.0.2) is checkable before the overhaul:**
- `karst_gap.py`: 0 columns above ground.
- coverage 100 %.
- 22 compiled post-processing volumes, one master.
- In game: from T camp (-3500, 3300), look north at K2/K3, then walk T spawn → portal (-3380, 2600) → chamber.

## 8. What the lead re-checked

- Karst slope: independent `layout.height` reads match (axis and foot heights above).
- Compiled post-processing volumes: 21, none master (re-grepped the extracted vents). The master has no mesh (`make_map.py:76`).
- The fog-cull assumption is wrong (`farz -1`, opacity 0.42). All cases were re-measured with no fog cull (section 4.3).
- Enclosure against temple conflict: the merged layout was measured in 4 variants (`occ_lead.py`, 133 s on the B580). It is within
  0.15 M of the researcher's OPT2, and it keeps the waterfall in play.
- The PBR's position (x 5450, `mv_places.py:2580`) is inside the ring, so it stays.

## 9. Decisions for skink52

- **D1.** Are "the large stone pillars near T spawn" the karst rock towers behind T camp (K2, K3)? If not, send a screenshot or !pos.
- **D2.** Fixing the dropped master volume turns on the 1968 film grade and the 0.6-1.35 exposure cap across the valley for the first
  time. Ship that, or keep the valley ungraded and drop the tunnel volumes (option E)?
- **D3.** mg_trenchwarfare (and `tools/postfx.py`) has the same meshless master. Fix it in its own session?
- **D4.** Approve the walled valley: a 640-u Angkor-style ring with a moat, the outside moved to the skybox, and the waterfall kept by
  moving the west wall to x -5800. K5, K7, K8 and the east marsh go to the skybox.
- **D5.** Helicopter box down to ±6400 x ±5200 (about 17 % less area), with the ceiling raised from 4200 to 5000. OK?
- **D6.** The walled B court (480 u, 4 gates + 2 water gates) and the loss of long sightlines across the floor. OK for conquest?
  Without it the culling gain drops by about 0.9 M.
- **D7.** Approve downloading the CC0 Mia Khmer guardian lion (Sketchfab 535bcbb6..., 64 k tris).
- **D8.** Optional: approve downloading the CC0 Cleveland naga finial (150 k tris) for the balustrade hoods, or keep a decimated SDF
  hood.
- **D9.** Temple D: move its centre 100 u north and widen the knoll, move the flag into the SW court, and put the DShK on the central
  terrace (exposed to helicopters).
- **D10.** Wall heights: ring 640 u (about 16 m) and B court 480 u. Going higher culls more (768 u: about -0.6 M), but is it too tall
  to look at?

## Decision (17 Dec 2026, skink52)

Lion: "Stone lion" by DailyArt (CC BY-NC 4.0), supplied by skink52; base removed, mirrored pair (guardian_statue left, guardian_statue_l right). Skin: **stone-toned** (default `guardian_statue.vmat`); the bronze `_plain` skin stays unused. Build: out/scratch_ov5/stonelion/ (README has the integration steps).
