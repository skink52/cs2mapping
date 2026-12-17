# mg_monsoon overhaul 5 (17 Dec 2026): stone pillars, tunnel post-processing, walled map, temple D, lions

AI-generated (Claude) for skink52. **Design only.** Nothing in this page has been implemented, generated, compiled, deployed or
downloaded. Overhaul 4 (artillery, helicopter weapons, HUD; [OVERHAUL_4.md](OVERHAUL_4.md)) owns `src/`, `tools/mv_places.py`,
`tools/p_arty.py` and `test/mock.mjs`, and is regenerating the vmap now. All work below starts after overhaul 4 lands. The
third-person helicopter camera is a separate overhaul 5 item: [OVERHAUL_5_HELICAM.md](OVERHAUL_5_HELICAM.md).

**Integrated 18 Dec 2026 as mv-1.2: section 10 is the tracker (generated + simulated, NOT compiled, NOT deployed).**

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

## 10. Integration tracker (18 Dec 2026, mv-1.2; generated + simulated, NOT compiled, NOT deployed)

Integrated from tracks Q (karst feet, post-processing, corner hangs), W (walls, layout), D (temple), K (skybox), L (LODs) and H
(helicopter camera; [OVERHAUL_5_HELICAM.md](OVERHAUL_5_HELICAM.md)). Nothing was compiled, deployed or committed. Logs:
`out/logs/ov5/integ/`. Renders: `out/ov5_renders/` (GPU, moderngl, flat colours: a review aid, not the game's look).

**Generate.** Backups first: `out/mg_monsoon_pre_ov5.vmap` (the mv-1.1 vmap), `out/layout_pre_ov5.json`,
`out/entities_pre_ov5.json`, `out/mg_monsoon_3dskybox_pre_ov5.vmap`. make_map ran **twice**, not once: pass 1 (881 s,
`out/mg_monsoon_ov5_pass1.vmap` kept) showed bots trapped in the B court and seven check failures that needed generator fixes (below);
pass 2 (828 s) is the map. 7302 entities (mv-1.1: 7828), 6191 prop_static from 215 models (6781), 271 NONAV boxes, 287
func_nav_markup. Walls: 10 runs, 12 gopuras, 4 breaches, 119 world-mesh nodes (1416 boxes), 10 clips, 941 stock props. Moat: 41 wet
reaches (7 dry), 326 prisms, 43 weirs. Temple D: 323 world-mesh pieces, 147 kit props, 8 lions. The ring filter left 1630 props out.
Then the 3D skybox (make_sky: 36 karst towers, 2026 trees, 100 meshes), the radar, mv_hud + hud_check, build_script (6800 lines).

| # | Feedback point | What changed | Numbers | How far checked |
|---|---|---|---|---|
| 1 | Stone pillars near T spawn with see-through bases | Q: karst tower feet buried (skirt flared under the ground); check_world 2k tests every tower's foot against the built terrain | 5 towers in the valley, 0 failing; least buried 68.7 u (K1), then 101.1 / 112.1 / 112.6 / 122.6 u; 0 rim points outside. K5, K7, K8 moved to the 3D skybox (`layout.KARST_SKY`) | generated; check_world 2k; not seen in game |
| 2 | Tunnel post-processing slow, black, returns | Q: the master `post_processing_volume` carries a 128-u nodraw box (a meshless SolidClass is dropped by the compiler; gotcha added); fades 1.5 -> 0.4 s | 34 post_processing_volumes in the vmap, master included; check_world 9 lighting clean | generated; the compile is what proves the master survives |
| 3 | FPS still bad | W: ring wall (640 u) + B court (480 u) + moat; the outside moved to the 3D skybox; K: front band in the skybox; L: 16 models' LODs rebuilt (`--screen auto`), banyan copies at 80 / 160, 5 stock LOD wrappers swapped in | props at LOD0 17.71 -> 14.20 M; drawn from the 7 eye points (no LOD) avg / max 14.59 / 16.32 -> 11.70 / 12.99 M; with LODs at 1080p (K 14.4) **7.42 / 8.70 -> 7.09 / 7.86 M**; 1440p 7.86 / 9.30 -> 7.49 / 8.32 M; 3D skybox 1.93 -> 1.69 M (1.30 M with LODs from the nearest helicopter). Wall occlusion is not in these figures (check_world has none; section 4.3 measured it) | generated; offline budget; the K constant waits for the bamboo calibration walk (Playtest 7) |
| 4 | Walls to enclose the map | W: layout ring (6 points), gates, B court, AIR box +-6400 x +-5200, ceiling 5000; script `BOUNDS.HARD` 600 -> 300 (fix pass: back to 600, AHEAD 1.5); new on-foot rule: 120 u past the ring wall's CENTRE LINE (168 u past its inner face, 72 u past its outer face; fix pass correction), a toast, then a respawn 3 s later (`CONFIG.RING`, `ringOut` in 10_util / 90_main); NONAV beyond the ring and over the walls | check_play clean (12 checks): bot routes CT / T to B 6052 / 5342 (pass 1: no way back out of the court), 0 stuck pockets without a jump; water 0 exposed edges, 0 z-fights | generated + simulated (mock suite 22 / 22) |
| 5 | Scale up temple D | D: C3 / C2 enclosures, 4 gopuras, causeway from the B court; flag d at (2310, 750, 207) in the SW court; DShK on the central terrace; CT nav corridor end moved to (2040, 1000) | 136 head-height cover pieces within 600 u of D; aid station d r480 | generated; check_play / check_world clean |
| 6 | Ugly lions | "Stone lion" by DailyArt (CC BY-NC 4.0), stone-toned, mirrored pair: 4 pairs at temple D's gates | 8 placed; CREDITS, ASSETS, WORKSHOP_COMPLIANCE rows | generated; asset check: `guardian_statue_l.vmdl` and `guardian_statue_plain.vmat` are not compiled in the game addon yet (needs the compile) |
| 7 | (skink52, LODs) bamboo goes low-poly too early | L: bamboo LOD1 keeps its leaves (UV fix); 16 rebuilt models | see OVERHAUL_5_LODS.md | generated; mesh audit 0 fitted hulls over limits |
| 8 | (helicam) third-person camera | H: chase camera BACK 620 / LIFT 140 / FUP 150 (Mi-8 800 / 180), `clipCameraOffset` | render `heli_chase_apache.png` against `heli_chase_apache_before_ov5.png` | simulated (mock_heli_sim, heli); the pull-in is unverified |

**Integration fixes (why pass 2).**
- Bots could reach flag B but not leave the B court (check_play 9: "ct -> B (no way back)"): each land gopura's footing slab ran
  across the passage 32 u over the centre line's lowest ground, a 40-u step where the road climbs through the gate.
  `mv_khmer.gopura`: a land gate's footing now stops at the piers, like a water gate's. Render `gopura_court_s_passage.png`.
- A wall NONAV box started 6 u over the causeway deck: `mv_entities.nonav_boxes` lifts a wall cell's box over any walk-on surface.
- check_world 2: 4 eroded crests on the wall tops "off the ground": their exception was recorded under the stock path, but the prop
  was swapped to its stock LOD wrapper. `World.prop` records both paths.
- check_world 3: 3 overlap pairs: a stair rock in the bridge checkpoint (W.keep added) and two bamboo-fence pairs (village platform
  rails at +-31.5 u, 0.9 scale; Q's +-29 overlapped 6 u).
- check_play 6: the shared bounds table (`mv_stock.bounds_table`) lacked the wall kit's pieces, so the checks read default boxes
  (loose rocks "22 u afloat"); wall-foot stones and rubble are tagged 'rock' (set into the ground on purpose); the under-water test
  uses the drawn bottom (the water gates' crown band has its origin 306 u under its geometry).
- check_play 7 (the test, not the map): a moat reach's end stands inside its weir block, and the per-face prisms meet on lines through
  the 16-u cell centres. Render `moat_weir_sw.png`.
- Script: `HELI.BOUNDS.AHEAD` 1.5 -> 2.5 s: with HARD at 300 the mock's flight envelope lost the helicopter through the hard wall.
- Mock (`test/mock.mjs`): three waits that the new world outran: the afk deploy 30 -> 60 s (the round ends at 262 s now), the FO piece
  waits for "two guns, two targets" to release its walkers, the departed-controller hand-on 15 -> 45 s (29.9 s measured). All three
  failed on the ov5 world with the ov5 script and passed on the pre-overhaul-5 world, so they were world timing, not script faults.

**Checks on the pass-2 map** (`out/logs/ov5/integ/checks/`): check_mesh 0 bad; check_world clean (contract 461 / 0 wrong, ground 0,
2k 0, overlaps 0, spawns 0, models 0 missing, probes 0 outside, lighting clean); check_play clean (12 checks; warnings: nav estimate
~15685 areas against a 15000 target (mv-1.1: ~15007), and the old 55.3-degree tunnel face); pit_jump_probe 0 blocked rays;
mv_asset_check 0 missing (3 not yet compiled); sky check_mesh 0 bad. Pass 1 only (models unchanged since): mv_mesh_audit --hulls
16 BAD (the same Nov ext / fx models as mv-1.1: zero-area tris, wound edges, mv_gunpip / mv_mission_ring), 0 fitted hulls over limits;
hull_fit --strict 73 models within limits.

**Script:** api --strict 0 problems; tscheck OK; mv_hud --words-strict 0, hud_check 19 states 0 problems; mock suite with the
overhaul 4 pinned arguments 22 / 22 PASS after the fixes (`suite2/`, `suite3/`); mock_heli_sim PASS.

**Balance:** sim_balance 40 seeds x 32 players, seed0 101 (`out/logs/ov5/integ/bal/`). Bots set: T 63 % (mv-1.1: 60 / 33 / 48 / 57 % over 4 seed sets), round median 13:18, airframe life median 60 s (in the 60-180 s target for the first time), CT loses 188 airframes to T's 146. Mixed set: T 75 % (mv-1.1: 65-78 %), round 16:40, airframe life 48 s (40-48 s). Not changed by this overhaul, and still open from mv-1.1: the mixed set's T lean (CT loses more airframes: 277 to 170) and the kill-share targets for AT, helicopter guns and rockets, and mounts (1-2 %). The bots set moved from about 50 % to 63 % T: one seed set, so within mv-1.1's spread, but worth a second set before a balance change. Simulated only.

**Out of date in `docs/WORKSHOP_DESCRIPTION.txt` (listed, not edited; the file is skink52's):**
- Line 10, "D Temple - an overgrown stone ruin on a knoll": the temple is now a walled Angkor-style complex with a causeway from the
  B court and stone lions at its gates.
- Lines 5-13, "The valley": no word of the ring wall, the moat, the walled B court or that the land beyond the walls is scenery
  (on foot, leaving the valley respawns you).
- Lines 28-30, "Helicopters": the box is smaller (+-6400 x +-5200, ceiling 5000; the helicopter turns back at the wall and is lost
  600 u beyond it; mv-1.2 said 300, the fix pass put it back to 600), and line 35 "F - cockpit / chase view" does not mention the new chase camera.
- Lines 67-71, credits: "Stone lion" by DailyArt (CC BY-NC 4.0) is missing (the text is in docs/CREDITS.md).
- Line 76, "Version mv-0.9 (overhaul 2, 16 Dec 2026)": the build is mv-1.2.1 (overhaul 5 + review fix pass, 18 Dec 2026).


## Fix pass (18 Dec 2026, review 5; script mv-1.2.1, map generated once more from `out/mg_monsoon_pre_ov5_fix.vmap`)

Each reviewer finding was checked against the code first. How far each fix was checked: **unit tested** (a tool's own check),
**simulated** (mock / heli sim), **generated** (the vmap and its checks), **rendered** (offline GPU review render, flat colours, stock
pieces without a glb drawn as boxes). Nothing here is compiled or seen in CS2. Backups: `out/mg_monsoon_pre_ov5_fix.vmap`,
`out/mg_monsoon_3dskybox_pre_ov5_fix.vmap`, `out/layout_pre_ov5_fix.json`, `out/entities_pre_ov5_fix.json`,
`out/render_budget_pre_ov5_fix.json`; `out/scratch_ov5/rs_bamboo_bundle_pre_fix.vmdl`. Logs: `out/logs/ov5/fix/`. One generate
(827 s, 7465 entities; a first start was stopped at 4 min when its log showed the 512-u cornice modules fitting no bay, and the vmap
was confirmed unchanged against the backup).

| # | Finding (severity) | Verdict | What was done | Checked |
|---|---|---|---|---|
| 1 | Almost no naga balustrades or heads (causeway, stairs) | Partly confirmed | Causeway: low trim_03 rails on both deck edges at s = +-(hw - 38), a naga head (0.62, grey_wet) at each end, facing out. Rejected part: rails through the gopura passages. The open deck between the gopura faces is 144 u (x 1496-1640); each passage is 192 u wide on a 256-u deck, so a rail there narrows the only route (the "37 %" was measured over the 350-u centre line). Stairs: see 6 | generated; rendered (`causeway_deck_to_D`, `causeway_side_rail`; the trim is a box stand-in there) |
| 2 | Causeway rail level on a sloping deck: floats and clips (high) | Confirmed | The rail is cut into segments of 48 u or less, each pitched to the deck (pitch = -atan2(dz, dt), x scale = slope length / 129) | generated; check_world 2 ground 0, 3 overlaps 0 |
| 3 | Integrator renders blank or mis-aimed; seam never judged; prop pitch / roll dropped; kind-3 volumes drawn | Confirmed | New `out/scratch_ov5/fix/ov5fix_render.py` (on top of the integrator's): props turned by all three angles; hull (kind 3) and clip triangles left out; a ground eye stands on the highest floor under it (never inside a roof or terrain); flag D shot from the court walk; three SEAM composites draw the 3D skybox (x16 about its sky_camera) behind the map. The seam is judged on those composites only: no void or floating edge seen from K1's crown, the CT firebase or the NE ceiling; the skybox's tree style and density could not be judged offline | rendered (19 views + topdown, `out/ov5_renders/`) |
| 4 | Wall bodies are bare | Confirmed | `wall_run`: a second string course (14 u, 6 out) under the coping; `dress_run`: one cornice module per bay (style_a_256 scaled to the bay, 113 placed), pilasters on every 2nd buttress (99 + 6), root drapes every 700 u (ring) / 450 u (court), a collapsed coping edge in some court bays; cap_256 placed once per spot (it was doubled). Rejected: corner_face quoins at every buttress (about 0.97 M triangles at 2,030 each) | generated; check_world 3 overlaps 0; rendered (`ring_east_wall_from_ct`, `court_wall_inside_w`) |
| 5 | The prasat is not Khmer; crossed combs clip | Confirmed | Rebuilt in world mesh: plinth r 80, cella r 64 with four porches, cornice, five octagonal storeys stepping in x0.82 with crowns on 0 / 2 / 4, a 4-frustum lotus bud to zc+676; the two crossed comb_02 removed; stela and candles moved off the plinth | generated; check_mesh 0 bad; rendered (`temple_D_prasat_nw`, `temple_D_c1_west_flight`) |
| 6 | C1 centerstair rails kink and float | Confirmed | Stock centerstair rails replaced by world-mesh sloped copings (`mv_temple.stair_copings`, 14 x 22 u) on C1 W / E, the cruciform W flight and the processional N / E flights | generated; rendered (`temple_D_c1_west_flight`) |
| 7 | The land outside the ring is a bare lawn | Confirmed, open | Needs a far-only jungle model set (or a budget decision): the cheap stand-ins the map has would put 0.5-1 M triangles back in view over the wall. Plan: skybox-only canopy cards (K track) | - |
| 8 | Kit skins are 'default' | Confirmed | `mv_khmer.put` / `put_ground` and `mv_temple.put` default to the grey_wet group (matches the wall stone); roots, ferns and dead trees keep theirs | generated |
| 9 | Causeway lions hidden and uneven | Confirmed | `lion_pair(match=)`: one shared plinth top (higher ground + match; causeway pair at deck + 4) with a stepped base 12 u wider and 16 u lower; both lions at the same height | generated (8 lions, 0 skipped); rendered |
| 10 | Occlusion never measured on the final map | Confirmed | `out/scratch_ov5/fix_occ/occ_final.py` on this vmap: walls from `L.wall_runs()` (blind gaps solid, land / water / breach gaps open) + C3 / C2 | proxy (GPU): see the numbers below |
| 11 | Banyan thresholds 80 / 160 without re-decimation | Confirmed | Back to 32 / 100 (`tools/lod_banyan.py THRESH`); the 6 copies in out/addon are byte-identical to the deployed ones again (mtimes restored), so they need no compile | unit tested (cmp) |
| 12 | Outer-canopy cost for helicopters | Confirmed, open | Measured now (heli eyes below); a far-only canopy needs the same new models as 7 | check_world 10 |
| 13 | Combs and doorframes single-LOD, never fade | Confirmed | fade 4000 on the ring gopuras' doorframe, crown_02, tiles and comb_01, and on the ring corner towers' combs (court and temple pieces stay; they are close-range) | generated (4916 props fade) |
| 14 | Skybox misses its 1.2 M target | Partly confirmed | 1.69 M at LOD0, **1.11 M with LODs** from the nearest helicopter (banyan thresholds back at 32 / 100). Far copies of the sky banyans (open) would bring LOD0 down too | make_sky + sky budget |
| 15 | mv_asset_check misses stale compiled models | Confirmed | New list `COMPILED COPY OLDER THAN SOURCE` (newest file in the source folder against the game `_c`); this build: 27 such models + 4 not compiled (see BUILD.md "Changed model sources") | unit tested (run) |
| 16 | Bamboo LOD1 pops | Confirmed | rs_bamboo_bundle is one LOD (the lod2d mesh and its group removed; `"lods": false` in gmod_assets.json so a relod keeps it); 45 instances, 0.49 M drawn | generated; mesh audit 0 fitted hulls over limits |
| 17 | check_world budget gaps (no heli eyes, func_water, shadow casters) | Confirmed | 9 helicopter eyes (z 1500) in check_world 10; the func_water line says each volume is its own pass and is judged in game; shadow casters were already reported (1766, 7.50 M) | check_world 10 |
| 18 | HELI HARD 300 + AHEAD 2.5 takes the stick inside the ring (high) | Confirmed | `HELI.BOUNDS` back to HARD 600 / AHEAD 1.5; `layout.AIR_HARD` 600 (make_sky's ring) | simulated: new mock_heli_sim scenario "soft wall onset" (4 runs x 2 airframes): the turn-back starts at abs(y) 4051-4128 against the ring at 4600 (AIR 5200), abs(x) 5271-5282 against 5600 (AIR 6400 / box 5800); never past AIR + HARD; no deaths |
| 19 | Flag D's capture circle reaches outside the court (high) | Confirmed | `layout.TEMPLE_FLAG_BOX` (the C2 enclosure inside its outer wall, 2092-3108 x 552-1448) exported as `flags[d].box`; `tickFlags` skips a player outside it; zone_ring stakes outside it are not placed | simulated (mock suite); measured: 838 walkable nodes in the cylinder (517 inner court, 321 gallery), 0 outside the C2 wall (`out/scratch_ov5/fix/capzone_box.py`) |
| 20 | sim_balance does not measure the map | Confirmed (by design) | It has no map geometry (entity positions only); said in SCRIPT.md "Overhaul 2 balance" and here. The map's effect on balance waits for Playtest 7 | - |
| 21 | The ring-out rule is untested | Confirmed | New mock piece "on foot outside the ring" (review3): on the wall line nothing; 300 u out the toast; back inside cancels; staying out dies after OUT_S (ringOut +1); bots too | simulated (review3 PASS) |
| 22 | Doc says 120 u from the inner face; code measures from the centre line | Confirmed (doc) | Section 10 row 4 and TESTING_MONSOON say 120 u past the CENTRE LINE (168 past the inner face, 72 past the outer) | - |
| 23 | check_play 7's +160 window is too loose | Confirmed | +160 applies only inside a weir block (`world_sites.json` "weirs", recorded by mv_terrain); elsewhere +30 | generated; check_play clean |
| 24 | Mock waits loosened without a root cause | Partly confirmed | The three integration waits stay (each failed on the ov5 world only, with the same script). Two new failures in this pass were root-caused instead of loosened: "two on one seat" waited with a weaker rule than `actor()` (it counted a PILOT-class walker; the wait now uses `canAct`); m64's "the wreck to be cleared": the 30 mock tickets ran out inside the 40-s wreck wait and the round restart re-created the world, so the piece watched a stale wreck (it now holds the round on its tickets while it times the wreck, and a miss reports the airframe's state) | simulated |
| 25 | Nav is about 15,685 areas | Confirmed, open | ~15,656 now (target 15,000). Plan: NONAV boxes over the wall tops' walkable dressing and the C3 court rubble, then re-estimate | check_play warning |

**Fix pass results** (final map; `out/logs/ov5/fix/checks/`): check_mesh 0 bad (2705 meshes); check_world clean (contract 461 / 0
wrong, ground 0, 2k 0 failing, overlaps 0, spawns 0, models 0 missing, probes 0 outside, lighting clean); check_play clean, 12 checks
(warnings: nav ~15,656 areas, the old 55.3-deg tunnel face); pit_jump_probe 0 blocked rays; mv_asset_check 0 missing, 4 not compiled,
27 compiled copies older than their source; mv_mesh_audit --hulls 16 BAD (the same Nov ext / fx models), 0 fitted hulls over limits;
make_sky + sky check_mesh 0 bad; radar OK.

**Render budget** (check_world 10, prop_static in view, no occlusion): LOD0 14.37 M (mv-1.2 14.20, mv-1.1 17.71); drawn with LODs at
1080p **avg 6.90 / max 7.60 M** (mv-1.2 7.09 / 7.86, mv-1.1 7.42 / 8.70); at 1440p 7.24 / 8.00 M; helicopter eyes (9, z 1500)
6.36 / 7.44 M; 3D skybox 1.69 M (1.11 M with LODs). Occlusion proxy (GPU, 32-u grid, `out/scratch_ov5/fix_occ/results_final.json`):
with the final walls + C3 / C2 the 95 grid eyes see avg 4.61 / p90 5.22 / max 6.14 M (no occlusion 6.57 / 7.29 / 7.60; terrain and
karst only 6.23 / 6.91 / 7.23); the 7 standard eyes 2.87 / 4.13 M; helicopter eyes 5.95 / 6.98 M. A proxy, not the engine's vis.

**Script:** mv-1.2.1, 6802 lines; api --strict 0 problems; tscheck OK; mv_hud --words-strict 0, hud_check 19 states 0 problems;
mock suite 22 / 22 PASS (`fix/suite/`; m4, m32, m64 and arcade re-run after the two test fixes, `*_g.log`); mock_heli_sim PASS
(soft wall onset included).

**Renders** (`out/ov5_renders/`, `out/scratch_ov5/fix/ov5fix_render.py`): flag_{a,b,c,e}_eye, flag_d_eye, temple_D_court_flag,
temple_D_prasat_nw, temple_D_c1_west_flight, temple_D_aerial_sw, causeway_deck_to_D, causeway_side_rail, ring_west_water_gate,
ring_east_wall_from_ct, court_wall_inside_w, seam_from_K1_crown, seam_ct_firebase_east, seam_heli_ceiling_ne, topdown.

**Shared files touched (blocks only):** `src/00_config.js` HELI.BOUNDS and VERSION; `tools/layout.py` AIR_HARD, TEMPLE_FLAG_BOX, the
flags export; `tools/mv_places.py` zone_rings (flag d stakes); `tools/mv_entities.py` world_sites "weirs"; `tools/check_world.py`
render_budget (heli eyes, func_water line); `tools/check_play.py` check 7 (weir window). No `create/` file changed: no libsync push.
