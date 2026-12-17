# mg_monsoon overhaul 5: the stock kit (ar_shoots / de_ancient pieces for every element)

AI-generated (Claude) for skink52, 17 Dec 2026. **Design only.** Nothing here has been placed, generated, compiled or deployed, and
nothing was downloaded: every model is already in the installed game's `pak01`. This page goes with [OVERHAUL_5.md](OVERHAUL_5.md) and
changes its sections 5 and 6 and tracks S and D (section 7) as follows.

skink52 approved OVERHAUL_5 with every default and one direction: "there is an abundance of appropriate smart props and even a lion
model type thing already on ar_shoots and ancient, so you should really be leaning into using props from those maps on this map,
heavily." So:
- **No museum-scan downloads.** D7 (the Mia lion) and D8 (the Cleveland naga) are withdrawn. The guardians and nagas come from the
  stock kit below.
- **The ar_shoots / de_ancient kit is the main kit** for walls, gopuras, temple D, statues, balustrades, ruins and dressing. Other
  stock maps (de_anubis) are used only where they fit better.
- Our procedural temple props (`p_temple.py`) are retired, except that `khmer_tower` and `khmer_gate` may stay as cores until the
  world-mesh builder exists (section 4).

Research behind this page (scratch, not committed): `out/scratch_ov5/stock/shoots/` (what ar_shoots is built from),
`out/scratch_ov5/stock/ancient/` (the hr_aztec / de_ancient / de_anubis catalogue of 1,493 models with bounds, LOD tris, collision
and skins), and `out/scratch_ov5/stock/smart/` (smart props). This page and the mock-up are from `out/scratch_ov5/stock/mapper/`.

## 1. What the two maps actually ship (the short version)

- **Neither map ships standalone props or smart props of its own.** Valve baked both maps' props into world-node aggregates. There is
  no `.vsmart` for ancient, aztec or shoots anywhere in the game (pak01 has 370 `.vsmart_c`, none of them these).
- **Both maps are built from the hr_aztec kit**, `models/props/de_aztec/hr_aztec/**` (1,147 models in pak01). Those models already
  carry the de_ancient materials, and the moss, topmoss, plaster, blue and red looks in the maps are skins (material groups) of the
  same models. The shoots researcher matched 266 distinct hr_aztec models (about 2,150 instances, a lower bound) in ar_shoots'
  aggregates. So placing hr_aztec models **is** placing ar_shoots / de_ancient props. Nothing has to come out of the map vpks.
- Only 17 models sit under `models/props/de_ancient/`: candles, scaffolding, thatch roofs, a crate, a door frame and a wall-top crest.
  The only entity props on ar_shoots are `models/ar_shoots/shoots_pottery_01/02` and an inferno ceiling fan.
- **The "lion type thing".** Neither map has a lion, jaguar or naga. The piece that reads as a guardian beast is
  `aztec_sculpture_corner_face_01`: a carved corner mask with a curled snout, 94 x 94 x 66 u, 7,963 tris, mesh collision. de_ancient
  bakes it as `ancient_blend_sculpture_corner_face_rock-plaster*`, i.e. this model with a plaster skin. Its partner
  `aztec_sculpture_corner_face_02` is the side mask, and `aztec_stair_edge_face_block_01` is a carved face block. On ar_shoots the
  carved pieces are stelae (`aztec_stelle_*`). **skink52: if you meant a different model, a screenshot or `!pos` from either map
  settles it (decision K1).**
- **Style.** The kit is Mesoamerican (de_ancient is Maya-themed): corbel arches, rain-god masks, roof combs. Khmer temples also use
  corbel arches, stepped tiers and carved lintels, so it reads as "ruined jungle temple". The Khmer *massing* (stepped prasat
  towers, roofed galleries, cruciform gopuras) comes from our world-mesh cores, and the stock pieces dress them.

## 2. Conventions for every placement

- `AZ/` = `models/props/de_aztec/hr_aztec/`. `DA/` = `models/props/de_ancient/`. `AN/` = `models/de_anubis/`.
- **Sizes** are model bounds x/y/z in u at scale 1, from the catalogues (vmdl_c, LOD0). **Tris** are per LOD. "1 LOD" means no LOD
  chain: the model draws its full LOD0 at any distance. **Coll**: M = mesh collision, Hn = n convex hulls, none = no collision (add a
  clip or rely on the world mesh behind it).
- **Modules.** The trims and stairs tile on a 64 / 128 / 256 grid (true lengths 257, 129, 65 and so on, which overlap by about 1 u:
  place on the nominal grid). Corners are separate models (`*_corner`). The facade pieces are one-offs.
- **Skins.** Stone pieces carry named material groups: `default` (pale grey wet), `grey_wet`, `white_wet`, `moss_wet`,
  `blend_grey_moss_wet`, `blend_grey_moss_topmoss_wet`, `blend_grey_white_wet` and plaster variants. The decotrim facades only have
  `default`, `grey_wet` and `blend_grey_moss_topmoss_wet`. Rule: `default` on gate ornament in open courts; `blend_grey_moss_wet` on
  anything facing jungle or water; `moss_wet` on ruins and breach rubble; `blend_grey_moss_topmoss_wet` on decotrims under trees.
  **Not confirmed in game**: whether `skin` on prop_static takes the name. `mv_places.py:276` writes `skin='default'` today. If names
  fail, use the index from the skins order in `stock/ancient/catalogue_all.csv`.
- **Scale.** hr_aztec is built to real scale (a step is 16-32 u). Ornament stays at **1.0-1.25** uniform. Our walls are much taller
  than anything in de_ancient (ring 640, B court 480, C3 320), so tall ornament is scaled **in z only** where noted (prop_static takes a
  scale vector; `mv_places` already does this for `paving_slabs`). Collision scales with it.
- **Fade.** Every prop below gets `fademaxdist`: 1,500 u for small dressing (rocks, candles, surface-deco tiles), 3,000 u for trims
  and rails, none for gopura ornament and guardians, which are landmarks. Fade is compiled but not yet seen working in game
  (OVERHAUL_5 4.1).
- **World mesh first.** Every wall body, gopura body, tower core, terrace, stair flight and causeway that must block sight is a
  **world mesh** from `mv_khmer.wall_run` (OVERHAUL_5 5). Stock props are the ornament on it. Props never occlude
  (cs2-gotchas 212/215).
- **World-mesh materials** (shipped vmats, `materials/de_ancient/`):
  - wall faces: `hr_ancient_wall_stone_04_grey_wet`, with `hr_ancient_blend_wall_stone_04_grey-moss-topmoss-wet-b` on jungle sides
    and `..._04_grey-moss-wet` near water;
  - ruined faces and ring outer face: `hr_ancient_wall_stone_01_grey_wet` / `_moss_wet`, blend `hr_ancient_blend_wall_stone_01_grey-moss-wet-b`;
  - painted shrine interiors (C1, libraries): `hr_ancient_blend_wall_stone_05_grey-plasterred-dragon`, `..._04_grey-plaster-cheetah`;
  - roofs: `hr_ancient_roof_stone_01_grey_color_wet`;
  - courts and causeway decks: `hr_ancient_ground_paver_01_wet` and `hr_ancient_blend_groundpaver01-grounddirt01-moss-02-wet`;
    carved floors `hr_ancient_blend_groundcarvings01-*`.
- **Axis note for scripts.** The S2V glb exports come out turned 90 degrees from the vmdl bounds (the 256 trims lie on y). Placement code
  must use the vmdl bounds (`mv_stock.STOCK`), not a glb read.

## 3. Element by element

### 3.1 Outer ring wall (640 u) and moat edge

The body is world mesh, about 37,800 u of run. Ornament goes on the **inner face only**, and only near gates and bastions, because a
cornice the full length would be about 210 k tris. The cornice profile along the rest is part of the world-mesh coping (`wall_run`'s
`coping`).

| Use | Model | Size u | Tris | LOD | Coll | Tiling / scale | Note |
|---|---|---|---|---|---|---|---|
| coping near gates (±512 u) | AZ/aztec_trims/aztec_wall_04_trims_cap_256 (_128, _64, _corner) | 257x44x18 | 944 | 1 | M | 256 run, corner 78x78; scale 1.5 to suit a 48-u wall | 
| cornice band near gates | AZ/aztec_trims/aztec_wall_04_trims_style_a_256 (_128/_64/_corner) | 257x17x98 | 3,056 | 1 | M | 256 run at z = H-98; scale 1.25 | the best-looking band in the mock-up |
| cheap band elsewhere (optional) | AZ/aztec_trims/aztec_wall_04_trims_style_c_256 | 257x14x33 | 489 | 1 | M | 256 run | only if skink52 wants a band all round (+0.07 M for the whole ring) |
| pilasters every ~1,024 u | AZ/aztec_walls/aztec_wall_02_pilaster_06 | 56x20x134 | 369 | 1 | M | z-scale 4.0-4.6 to 540-620 u | breaks up the long walls, cheap |
| bastion quoins (K2, K3, K4, K6) | AZ/aztec_walls/aztec_wall_stone_04_corner_180_02 / _03 | 29x29x178 | 1,724 / 2,030 | 1 | M | stack 3 high, scale 1.2 | |
| ruined crest on 2-3 short stretches | AZ/aztec_walls/aztec_wall_stone_01_64x256_erroded | 265x68x80 | 18,158 | 1 | M | 256 run | expensive: 6 at most, and only with our LOD wrapper (section 6) |
| Ta Prohm roots over the wall top | AZ/aztec_foliage/hr_aztec_banyan_medium_roots_02 / _04, hr_aztec_banyan_large_roots_01 | 202x225x232 / 201x205x246 / 321x347x167 | 1,365 / 1,182 / 1,045 | 1 | M | scale 1.5-2.5 draped over the coping | 1 per ~1,500 u, beside jungle |
| root curtains on the face | AZ/aztec_foliage/hr_aztec_roots_edge_01..05, hr_aztec_roots_bundle_01/02 | 72x11x100 etc. | 16-64 | 1 | none | scale 1.5-3 | near free |
| moat bank (inner) | world mesh, `hr_ancient_wall_stone_01_moss_wet` revetment + AZ/aztec_stairs/aztec_stairs_02_64x256_01..03 as stepped ghat at gates | 258x63x66 | 3,536 / 2,890 | 1 | M | 256 run | the moat itself is one water sheet (OVERHAUL_5) |

Replaces: nothing on the map today (the ring is new). Outer face: plain world mesh. It is seen only from helicopters and the skybox.

### 3.2 Gopura gate towers (ring water gates, B court, temple D)

A gopura is a world-mesh body (piers, lintel block, 2-3 receding storeys, a corbelled passage roof) with stock ornament. Use two recipes,
built in the mock-up (section 7):

**Full front** (outward faces of the D C3 gates and the B court's 4 land gates), about 26 k tris:

| Part | Model | Size u | Tris | Coll | Placement |
|---|---|---|---|---|---|
| gate frame (corbel arch) | AZ/aztec_trims/aztec_decotrim_facade_a_doorframe_01 | 257x65x313 | 9,896 | M | centred on the passage, proud of the face; scale 1.0-1.15 for a 192-256 u passage |
| cornice under the storeys | AZ/aztec_trims/aztec_decotrim_facade_a_crown_02 | 261x82x25 | 2,072 | M | on the lintel block. Not crown_01 (7,127) |
| crest on top | AZ/aztec_trims/aztec_decotrim_facade_a_comb_01 | 211x62x82 | 10,664 | M | one per gopura, on the top storey; comb_02 (244x62x113, 14,464) only on the D west gopura |
| quoins | AZ/aztec_walls/aztec_wall_stone_04_corner_180_02 | 29x29x178 | 1,724 | M | 2 at the outer corners, z-scale to the pier height |
| ridge trims on the storey edges | AZ/aztec_roofs/aztec_roof_trim_01_g_256 (_80/_64/_48/_corner) | 18x257x17 | 3,136 / 1,840 at switch 60 | M | the only stone set with 2 LODs |

**Inner face / minor gate**, about 4-6 k tris: `AZ/aztec_walls/aztec_wall_stone_04_doorlintel_128_01` (166x20x28, 480, M) over the
passage, 2 quoins, and 2 `AZ/aztec_trims/aztec_decotrim_set2_deco_panel_01` (92x14x64, 1,502, M) relief panels.

Not used on gopuras, despite looking right: `aztec_decotrim_facade_c_left/_right/_center` (15 k each),
`aztec_wall_stone_04_building_top_01/02` (21.6 k / 10.6 k, no collision; the renders show they are loose-stone wall-top crests, not
tower crowns) and `aztec_decotrim_facade_a_panel_01` (7.2 k). Use them once each as set dressing at the D west gopura at most.

**Water gates** (ring west at the fall, ring east, B court 2): a world-mesh arch solid above about 150 u over the water, with one
`AZ/aztec_walls/aztec_wall_stone01_bridge_foundation_01` (69x194x198, 27,108 tris, M) or `_02` (70x194x166, 27,186) as the pier
on the side players see. Use it **only with our LOD wrapper** (section 6). The cheaper alternative is `AN/buildings/arch_midgate`
(74x277x185, 2,908 tris, 16 hulls), which is Egyptian in style. Use it as the arch core if the bridge pier is too costly.

**Gate clips** (OVERHAUL_5 4.5): the arch frames have mesh collision, but infantry climb-out is stopped by the world mesh and clips,
not by props.

Replaces: `khmer_gate` (6,908 tris, 1 at D today) and the gate part of `khmer_tower`.

### 3.3 B court wall (480 u)

The same as the ring at a smaller size: world-mesh body, about 11,600 u of run, with `hr_ancient_wall_stone_04_grey_wet` on the court
face and the moss blend outside. Ornament:
- `aztec_wall_04_trims_style_a_256` cornice + `trims_cap_256` coping within ±768 u of each of the 4 gopuras (12 modules each).
- `aztec_wall_02_pilaster_06` at z-scale 3.2-3.5 every 768 u.
- 3 x `AZ/aztec_trims/aztec_decotrim_set3_frame_angle_02` (123x13x101, 3,446, M), the Khmer false window, per side.
- Two breaches near gates (OVERHAUL_5 4.6), dressed as in 3.8.

The 2 water gates follow 3.2.

### 3.4 Temple D (C3 walls, C2 gallery, prasat towers, causeway, stairs, terraces)

**C3 walls (320 u)**: world mesh. The ornament matches the mock-up:
- `trims_style_a_256` + `trims_cap_256` along the west front;
- `trims_style_c_256` (489) on the north and east;
- false windows (`set3_frame_angle_02`) every 512 u;
- `AZ/aztec_trims/aztec_wall_04_surface_deco_a..q_64x64` relief tiles (9x64x64, 186-1,352, M) in bands of 4-8 beside gates.
  These tiles are cheap and come in 17 patterns, at 64x64, 64x32, 128x32 and 32x32.

The two breaches at (2100, 1900) and (3450, 1550) are in 3.8.

**West triple gopura (1750, 900)**: the centre is the full recipe with comb_02. The two sides each get the inner/minor recipe plus
`aztec_decotrim_facade_a_doorframe_01` at scale 0.8. One pair of `aztec_decotrim_facade_c_left/_right` jamb panels goes on the
centre only (30 k: the one hero spend). **North and east singles**: full recipe.

**C2 gallery (200 u wall, roofed)**:
- World-mesh outer wall, gallery roof `hr_ancient_roof_stone_01_grey_color_wet`, with `aztec_roof_trim_01_g_256` ridge trims (2 LODs).
- Baluster firing slits: `AZ/aztec_trims/aztec_decotrim_set3_frame_64x56_01` (56x10x64, 2,640, M) / `_84x56_01` (57x10x84, 3,336) as
  the window frames. The opening itself is cut in the world mesh.
- 4 axial gopuras: the minor recipe.
- 4 corner towers: world-mesh stepped cores (replacing `khmer_tower` x 0.8), each topped with `aztec_decotrim_facade_a_crown_02` x 4
  faces and one `aztec_decotrim_facade_a_comb_01`.

**C1 central terrace and prasat**:
- World-mesh stepped tower, 5 tiers to about zc + 664, each tier with `crown_02` on 4 faces. The top carries 4 x `comb_02` and the
  `aztec_wall_stone_04_building_top_02` crest (10.6 k, no collision; it can't be reached).
- Central stairs: world-mesh flights faced with `AZ/aztec_stairs/aztec_stairs_01_32x128x256_top` (132x256x34, 3,478, M) or
  `aztec_stairs_02_64x256_01..03`. The cheek walls are `AZ/aztec_stairs/aztec_stair_03_edge_64wide_angled_192x96_01/02` (70x163x224,
  1,154 / 1,275, M).
- Stair balustrades: `AZ/aztec_stairs/aztec_stair_edge_centerstair_left/_right` (28x314x119, 3,487, **no collision**: the stair
  world mesh or a clip carries the player). This is the sloped stone rail de_ancient uses on its centre stairs. It is the naga rail on
  stairs (3.6).
- Shrine inside: `DA/ancient_lighting/ancient_lighting_candle_cluster_01_lit` / `_02_lit` (12x14x12, 924 / 24x21x16, 2,156, M) and
  one `AZ/aztec_sculpture/aztec_stelle_01_assembly_01` (36x135x129, 10,987, M) as the cult image's back panel.

**Courts**:
- Carved floors `AZ/aztec_sculpture/aztec_sculpture_floor_relief_siteb_01/_02`, `_sitea_01` (256x256x8, 5,572, M), 1 per court at most.
- Paver patches `AZ/aztec_walls/hr_aztec_ground_paver_01_cluster_01..06` (4 u high, 482-1,860, no collision) and
  `AZ/aztec_walls/aztec_ground_rock_01_rock_cluster_01..07` over the world-mesh paver floor. These replace `paving_slabs`.

**Libraries (2050, 700 / 1100)**: world-mesh boxes with `aztec_decotrim_facade_a_doorframe_01` at scale 0.7 and
`aztec_wall_stone_04_rough_doorway_01_wide` (45x160x132, 10,616) as the side door. One library only, or use the rough doorway at 1
per library.

**West causeway (1450-1750, y 900)**: world-mesh deck 256 wide, 32 u high, `hr_ancient_ground_paver_01_wet`. Rails as in 3.6, and
the guardians at the gopura end as in 3.5. Steps up to the gopura plinth: `aztec_stairs_02_64x256_01`.

Replaces: `khmer_tower` (13,012 tris), `khmer_gate`, `stone_stairs` (3,604), `paving_slabs` (2,808 x 12), `enclosure_wall` (364 x 5).

### 3.5 Guardian lions (replace `guardian_statue` x 10)

| Option | Models | Size u | Tris | Coll | Verdict |
|---|---|---|---|---|---|
| **G1 (default)** | `AZ/aztec_stairs/aztec_stair_edge_face_block_01` as the plinth (62x62x84, 3,434) + `AZ/aztec_sculpture/aztec_sculpture_corner_face_01` on top (94x94x66, 7,963), turned 45 degrees so the snout faces the approach | 94x94x150 | 11,397 | M + M | the "lion type thing", on a carved plinth; reads as a beast-headed guardian at gate distance (mock-up) |
| G2 | `aztec_sculpture_corner_face_02` (47x121x66, 7,752) set on the same plinth | 62x121x150 | 11,186 | M | flatter: a side mask, better as a wall-mounted guardian beside a gate |
| G3 | `AZ/aztec_sculpture/aztec_stelle_01_quarter` (30x74x251, 10,860, M) | stela | 10,860 | M | a carved post; use as the gate's stela pair at the C2 west gopura |
| G4 (non-ancient) | `AN/structures/statue01` (51x66x130, 2,591, 14 hulls) | seated figure | 2,591 | H14 | the only free-standing figure in stock; Egyptian, so not recommended |

Placement as in OVERHAUL_5 6: one pair each at the 3 C3 gopuras, the C2 west gopura and the C1 west stair, 10 in all. Scale 1.0-1.3
(1.3 makes the pair about 195 u at the C3 gates). The skin is `blend_grey_moss_wet`, or a plaster skin to match de_ancient's painted
look. Collision is the models' own meshes, so `mv_stock.py:256`'s guardian bounds change to the 94 x 94 x 150 box, and `FIT_HULLS` no
longer applies to them.

Replaces `guardian_statue` (76,900 tris each, 0.77 M for 10) with 11.4 k each (0.11 M), **-0.66 M at D**.

### 3.6 Naga balustrades (replace `naga_balustrade`)

- **Flat runs (causeway, C3 west terrace)**: the `AZ/aztec_walls/aztec_wall_02_trim_03_256` round-moulded rail (257x30x27, 1,128, M;
  also _128 / _64 / _32) set on `AZ/aztec_walls/aztec_wall_02_pilaster_05` posts (54x20x28, 214, M). That gives a 55-u rail with a
  post every 256 u, at about 1.35 k tris per 256 u. Use `aztec_wall_02_trim_03_cap_01..04` (216) on cut ends.
- **The naga head** at each run's outer end: `aztec_sculpture_corner_face_02` (7,752, M), facing out along the rail, scale 0.9-1.1.
- **Stairs**: `aztec_stair_edge_centerstair_left/_right` (3,487, no collision), the sloped serpent-like rail, one per side per flight.
  Rendered, it looks like a stone snake laid down the stair (mock-up, first draft). On flat ground it zig-zags, so keep it to stairs.

For example, the causeway (2 x 300 u) is 4 runs plus 2 heads, about 21 k. With the C1 / C2 stairs (8 centerstair rails, 28 k) the total
is about **0.05 M against 0.34 M** for today's 6 x 56,556.

Replaces `naga_balustrade` (56,556) and the `naga_sdf` / hood code (`p_temple.py:215-363`).

### 3.7 Pillars (replace `khmer_pillar` / `khmer_pillar_broken`)

| Use | Model | Size u | Tris | Coll | Scale |
|---|---|---|---|---|---|
| standing gallery pillar | `AZ/aztec_walls/aztec_wall_02_corner_04` / `_01` / `_02` (square column) | 56x57x145 / 45x46x136 | 833 / 1,119 / 1,042 | M | 1.0-1.1; z 1.0-1.3 |
| broken pillar | `AZ/aztec_walls/aztec_wall_02_corner_05` (55x57x95, 658) / `_03` (44x45x43, 267) | | | M | 1.0-1.2 |
| tall quoin columns | `AZ/aztec_walls/aztec_wall_stone_04_corner_180_02` / `_03` / `_02b` / `_03b` | 29x29x178 / 153 | 1,523-2,030 | M | 1.0-1.4 |
| massive free pillar (rare) | `AN/structures/pillar01` + `pillar01_top` | 146x146x411 | 2,850 + 2,010 | H3 / H2 | Egyptian, only as an overgrown hulk under roots |

Placement: replace the 7 `khmer_pillar` 1:1 (same footprint, ±16 u → ±28 u: re-run the placer checks). The C2 gallery's inner
colonnade is world mesh with these pillars as its faces, one every 256 u.

Replaces `khmer_pillar` (1,248) and `khmer_pillar_broken` (2,112). The cost is about the same, and the pillars are no longer AI-built
shapes.

### 3.8 Ruins: breaches, fallen blocks, ruined walls, root walls

| Use | Model | Size u | Tris | Coll | Note |
|---|---|---|---|---|---|
| breach jambs | `AZ/aztec_walls/aztec_wall_03_rubble_corner_01..05` | 127x101x267 (01) .. 72x120x135 (04) | 9,810 / 8,428 / 6,488 / 4,322 / 8,750 | M | one each side of a breach; z-scale to the wall height (1.2 for C3, 1.8 for B court) |
| breach fill | `AZ/aztec_walls/aztec_wall_03_collapsed_edge_01` (68x135x76, 5,002) + `aztec_wall_03_collapsed_pile_01` (50x100x38, 1,378) | | | M | |
| rubble mound | `AZ/aztec_walls/aztec_wall_stone_01_rubble_med_128` / `_med_left_128` / `_low_*` / `_loose_128` | 140x137x74 / 113x111x20 | 5,198 / 4,480 / 4,148 | M | walkable ramp over a low breach |
| fallen blocks (replace `fallen_blocks`) | `AZ/aztec_stairs/aztec_stairs_02_rock_01..11` (32-129 u long, 288-540) + `aztec_wall_stone_04_loose_rock_11` (19x28x28, 280) | | | M / none | clusters of 3-6 |
| fallen lintel (replace `lintel_fallen`) | `AZ/aztec_walls/aztec_wall_stone_04_doorlintel_128_01` (166x20x28, 480) laid flat, tilted 5-15 degrees | | 480 | M | |
| scatter stones | `AZ/aztec_walls/aztec_wall_stone_01_rock_01..10` (12x10x7, 148, no coll; ar_shoots uses 37-230 of each) and `AZ/aztec_stairs/aztec_stairs_01_loose_rock_01..11` (196-370, M) | | | | fade at 1,500 |
| ruined low wall (replace `enclosure_wall_ruin`) | `AZ/aztec_walls/aztec_wall_stone_01_32x128_high_low_transition` (134x36x108, 7,710) + `_32x128_med_flat` (138x36x32, 4,580) / `_32x64_low_flat` (68x36x20, 3,000) | | | M | already partly in `mv_stock.STOCK` (the 32x64 set) |
| root wall (replace `root_wall`) | a ruined-wall piece above + `hr_aztec_banyan_medium_roots_04` / `_large_roots_01` draped over it + `hr_aztec_roots_edge_*` cards | | about 9-10 k | M | the Ta Prohm look, 2-3 per court |
| fallen trunk | `AZ/aztec_foliage/aztec_tree_dead_01` | 169x615x113 | 1,527 | M | |

The 105 `aztec_wall_03_stone_01..06` loose stones already on the map stay.

### 3.9 T and CT camp edges

**T camp (-3900, 2900)**: it sits under the ring's north-west wall and K2/K3. The story is a French survey site (EFEO, 1950s) taken
over by the VC:
- `DA/ancient_scaffolding/ancient_scaffold_assembly_03` (60x71x195, 5,044, M) and `ancient_scaffold_wall_support_64/_128` (1,125 /
  1,654, M) against the ring wall.
- `AZ/aztec_scaffolding/aztec_scaffold_128x32x64` (1,868, M) with `_platform_128x32` (716) and `_ladder_128` (764) as a lookout on the
  inner face (cosmetic: it must not reach the wall top).
- `DA/ancient_scaffolding/ancient_thatch_roof_assembly_02_thatching` (469x658x124, 1,662, M) as a camp shelter roof on our own posts.
- `AZ/aztec_archaeology/*` tools and tubs (416 tris class) as small dressing, a few.
- The tunnel portal (-3380, 2600) gets a stock face: `aztec_wall_stone_04_rough_doorway_01` (45x136x132, 10,616, M), only if the portal
  mesh allows. Otherwise use `doorlintel_128` + 2 quoins (4 k).

**CT firebase (3000, -2300)**: this is US ground. No temple ornament on the firebase itself (it is the worst eye, OVERHAUL_5 4.3).
Where the ring wall shows behind it (south wall), only the world-mesh coping and 2 pilasters. The ruins on its north slope may be
`aztec_wall_stone_01_32x64_low_flat` / `rubble_loose_128` used as cover. They are low, cheap and real cover.

### 3.10 Dressing in the jungle and the village

- **Jungle floor near ruins**: as 3.8 scatter. Ferns `AZ/aztec_foliage/aztec_fern_style_a/b/c_*` (2 LODs, switch 35.4, no coll),
  yuccas (already used), root cards, dead trunk. Banyans keep our `lod_banyan` chains.
- **Village shrine**: `DA/ancient_lighting/ancient_lighting_candle_cluster_02_lit` + one `aztec_stelle_01_assembly_02` (10x133x52) as
  the altar back + `aztec_decotrim_set2_deco_panel_01`.
- **Village pottery**: `models/ar_shoots/shoots_pottery_01` / `_02` (24x24x37, 1,916, M; prop_physics_multiplayer, breakable on
  ar_shoots). Place them as **prop_static**, 6-10 by hooches and the market, alongside our `water_jar` / `rice_basket`. If they
  should break, they become prop_physics, which costs, so keep them static by default.
- **Market and hooches**: `DA/ancient_crates/ancient_crate_assembly_100x100_01` (9,372, M; heavy, 1-2 only),
  `ancient_thatch_roof_assembly_03_thatching` (147x71x39, 210, no coll) as small lean-to roofs.
- **Not used**: the inferno ceiling fan (no electricity in the village), anything with modern signage (`aztec_sign_nopass_01`).

### 3.11 Skybox pieces (make_sky front band)

Placed through `make_sky.put()` the way the tree cards are (scaled to a drawn world size / K, `CARD_TINT`-style tint):
- **Temple silhouettes**: `AZ/aztec_skybox/aztec_skybox_bldg_a_01` (1512x739x658, 2,745), `_b_01` (1388x1592x694, 1,900) and
  `_c_01` (1052x1754x1215, 3,055). 3-5 in all, beyond the moat to the N and E (Angkor Thom's outer towers), with a drawn height of
  900-1,600 u. bldg_c is a stepped Maya pyramid, so put it farthest and in mist.
- **Rock walls**: `aztec_skybox_rockwall_01` (675x217x194, 1,302) for the karst silhouettes K5/K7/K8 foot bands, with the karst crowns
  as `make_sky`'s own rock mesh.
- **Tree cards**: `aztec_skybox_tree_card_*` (8 tris, already used).
- **Underbrush**: `aztec_skybox_underbrush_combined_a*/b*` (4-154 tris), which `make_sky` deliberately does not use today. They could
  be tried only for the moat bank seen from helicopters.
- **Mist**: `aztec_skybox_mist_01` (920) above the moat.
- All have no collision and 1 LOD. The total is under 0.03 M, which helps keep the skybox inside its 1.2 M target.

## 4. Our procedural pieces, and what replaces each

| p_temple spec | Tris (props.json) | On the map (mv-1.0.1) | Replaced by | Section |
|---|---|---|---|---|
| guardian_statue (+ _blobs, _old, singha_sdf) | 76,900 | 10 | face_block_01 + corner_face_01 (11,397) | 3.5 |
| naga_balustrade (+ _blobs, _old, naga_sdf, naga_head) | 56,556 | 6 | wall_02_trim_03_256 + pilaster_05 posts, corner_face_02 heads, centerstair rails | 3.6 |
| khmer_gate | 6,908 | 1 | world-mesh gopura + doorframe_01 / crown_02 / comb_01 recipe | 3.2 |
| khmer_tower | 13,012 | 1 | world-mesh stepped tower + crown_02 / comb_02 / building_top_02 | 3.4 |
| enclosure_wall / enclosure_wall_ruin | 364 / 3,064 | 5 / 1 | world-mesh `wall_run` (no prop); ruin = 32x128 wall pieces + rubble | 3.4, 3.8 |
| root_wall | 3,792 | 1 | ruined wall piece + banyan_medium_roots + root cards | 3.8 |
| khmer_pillar / _broken | 1,248 / 2,112 | 7 / 0 | aztec_wall_02_corner_04/_01/_02 / _05/_03 | 3.7 |
| fallen_blocks | 2,584 | stray (temple foot) | aztec_stairs_02_rock_* clusters | 3.8 |
| lintel_fallen | 1,188 | stray | aztec_wall_stone_04_doorlintel_128_01 laid flat | 3.8 |
| stone_stairs | 3,604 | at D | world-mesh flight + aztec_stairs_01 / _02 faces, stair_03 cheeks | 3.4 |
| paving_slabs | 2,808 | 12 | world paver floor + hr_aztec_ground_paver clusters, floor_relief | 3.4 |

Track S then deletes the specs from `p_temple._specs()` and `FIT_HULLS`, together with their `mv_stock.FALLBACK` bounds, and adds the
chosen stock models to `mv_stock.STOCK` with their measured bounds (from `stock/ancient/inv_all.json`, lo/hi). `mv_places.py`
references change name for name (the D block at `mv_places.py:2258-2472` is rewritten anyway by track D).

## 5. Performance estimate: the stock kit against OVERHAUL_5's numbers

LOD0 triangles, arithmetic from the catalogues, **not** an `occlude.py` run.

| Item at D (r 900) | Today (mv-1.0.1) | OVERHAUL_5 plan (downloaded lion, our LODs) | Stock kit (this page) |
|---|---|---|---|
| guardians (10) | 0.77 M | about 0.07 M + plinths | 0.11 M |
| naga rails | 0.34 M | decimated SDF hood, about 0.1 M | 0.05 M |
| gopuras: C3 west triple, N, E | (khmer_gate 7 k) | in 0.55 M | 0.10 M (50 + 26 + 26 k) |
| C2 axial gopuras + 4 corner towers | — | in 0.55 M | 0.12 M |
| C1 prasat ornament | (khmer_tower 13 k) | in 0.55 M | 0.08 M |
| cornices, false windows, relief tiles | — | in 0.55 M | 0.10 M |
| ruins, breaches, floors, pavers, roots | about 0.2 M | in 0.55 M | 0.12 M |
| **D total** | **1.31 M** | **about 0.55 M** | **about 0.68 M**; about 0.40 M with the LOD wrappers of section 6 at > 800 u |

Elsewhere:
- **The ring and B court ornament** add about 0.03-0.10 M to any one eye: the gates and bastions within view, with the cornice kept to
  the gate zones.
- **The skybox pieces** are about 0.03 M. They replace part of the trees, not add to them.
- **The camp, village and jungle dressing** is about neutral: it replaces our dressing one for one.

Per-frame totals against OVERHAUL_5 4.3 (today 9.6 M average / 11.0 M worst):
- **average eye**: about 6.3 M in the plan, about **6.4 M** with the stock kit (about 33 % under today);
- **worst eye** (CT firebase hill, which sees D and the B court gates): about 8.1 M in the plan, about **8.3 M** with the stock kit
  and about **8.1 M** once the section 6 wrappers are in (about 25 % under today).

**Stock LOD chains against ours.** 1,390 of the 1,493 catalogued stock models are single-LOD. Only the roof trims (switch 60) and the
ferns / yuccas / foliage (switch 35.4) have a second LOD. Our `p_temple` specs are single-LOD too (`p_temple.py:748`). So the stock kit
is not worse per placement than ours. It wins by being 5-7 x lighter for the statues and rails. It loses by having no far LODs on the
10-27 k facade pieces, which is what section 6 fixes.

## 6. LOD wrappers for the heavy stock pieces (track S, new)

The same method as `tools/lod_banyan.py`:
- S2V-decompile the stock model.
- LOD0 = the stock mesh, untouched, with its stock materials.
- LOD1 / LOD2 by edge-collapse decimation (`fast_simplification`), switch 32 / 100.
- Recompile as `models/mv/stock_lod/<name>/<name>.vmdl`, and register the bounds in props.json.

Candidates (LOD0 ≥ 7 k, placed more than twice):
- facade_a_doorframe_01 9,896;
- facade_a_comb_01 / _02 10,664 / 14,464;
- sculpture_corner_face_01 / _02 7,963 / 7,752;
- stelle_01_quarter 10,860;
- wall_stone_01_64x256_erroded 18,158;
- bridge_foundation_01/02 27 k;
- wall_03_rubble_corner_01 / _05 9,810 / 8,750.

That is 11 models. **Risk:** the decompiled vmdl must keep the material groups (skins), and `lod_banyan` has never had to. If skins do
not survive, the wrappers use one baked skin each (moss for ruins, default for gates). Everything under 7 k stays as the stock model
with `fademaxdist` where it is dressing.

## 7. Mock-up (GPU, scratch)

**`out/scratch_ov5/stock/mapper/gopura_mock.png`**, from `gopura_mock.py`: moderngl, Intel Arc B580, LOD0, default skins. It shows a
C3-style gopura section:
- world-mesh boxes (wall core 320 u with a 64-u footing, gopura piers, lintel block and 2 storeys, causeway, plinth), textured with the
  shipped `hr_ancient_wall_stone_04` / `stair_02` maps;
- the doorframe_01 arch front and back, the facade_c jambs and centre band, comb_02 / comb_01 crests, crown_02 and a roof trim;
- 4 corner_180 quoins, the style_a cornice + cap on 256 modules, false windows and relief tiles;
- a breach with rubble_corner_01 / collapsed_edge / rubble_med / collapsed_pile;
- G1 guardians (face_block + corner_face_01) both sides;
- the 3.6 causeway rails with corner_face_02 heads, stairs_02 steps;
- banyan roots over the wall, a root card, a banyan, ferns, yucca, a dead trunk and a stela.

Two views: from the causeway at eye height, and a high helicopter oblique. 30 models and 92 placements make 0.25 M tris in view. That
is with the hero facade_c set (30 k + 15 k) and full ornament on both faces, so it is the "spend" version. The section 3.2 recipe is
about half that.

What it shows:
- The world-mesh wall plus the style_a cornice reads well and is cheap.
- The doorframe arch carries the gate.
- At 1:1 the guardians are small beside a 320-u wall: use scale 1.2-1.3 at the C3 gates.
- The flat rail on posts reads as a balustrade; the centerstair rail does not work on flat ground (first draft, discarded).

## 8. Smart-prop route (decided: flatten)

- **No real `CMapSmartProp` nodes** for the temple. None ship for ancient or shoots. The `smart` researcher showed our generator could
  write them (`stock/smart/smart_example.py`, attribute-identical to a Hammer save, not compiled). But they are invisible to every
  `World.prop` check (ground fit, footprints, rotor and roof checks, mock, previews, asset audits). `EditKeeper.obj_sig` also returns
  None for them, so skink52's Hammer edits to one would be lost on the next regenerate.
- **Flatten instead.** "Smart" behaviour is our own code in `mv_khmer.py`:
  - `trim_run(a, b, z, family, face)` lays 256/128/64 modules plus corners along a `wall_run` edge;
  - `gopura(c, yaw, recipe)` places the 3.2 recipe;
  - `guardian_pair`, `naga_run` and `breach(c, yaw, H)`;
  - rubble clusters use a seeded rng (PickOne / RandomYaw / RandomScale, the same modifiers the stock `.vsmart` kits use).
- Every piece goes through `World.prop` as prop_static. Real smart props stay an option for line kits (cables, railings) after one test
  compile.

## 9. Decisions for skink52

- **K1. The lion.** Is `aztec_sculpture_corner_face_01` the "lion model type thing" you saw on de_ancient (a carved corner mask with a
  curled snout, also on its stair corners)? If you meant another model, send a screenshot or `!pos` from the map, and I will find its
  source piece. Default: G1 (face block plinth + corner_face_01), scale 1.2-1.3.
- **K2. Style.** The kit is Maya-flavoured (corbel arches, rain-god masks, roof combs), while the massing stays Khmer (stepped towers,
  galleries). OK? If you want it more Khmer, the change is more world-mesh tiers and fewer combs, not other props.
- **K3. Ring ornament** only at gates and bastions (default), or a cheap band all round (+0.07 M map-wide, about +0.02 M per eye)?
- **K4. Pottery**: ar_shoots' breakable pots as static dressing (default), or breakable (prop_physics, small cost)?
- **K5. The LOD wrappers** (section 6) are 11 recompiled stock models in our addon. Go, or accept about +0.13 M at D and +0.2 M worst-case
  without them?
- **Withdrawn**: D7 / D8 downloads, per your direction.

## 10. Files (scratch, not committed)

- `out/scratch_ov5/stock/mapper/gopura_mock.py`, `gopura_mock.png`: the mock-up.
- `out/scratch_ov5/stock/mapper/_sel_dump.txt`: the bounds, LOD tris and collision of every family considered here (from
  `stock/ancient/inv_all.json`).
- `out/scratch_ov5/stock/mapper/glb/`: 4 extra S2V glb exports (60 MB, deletable): wall_02_trim_03_256, wall_02_pilaster_05,
  decotrim_facade_a_crown_02, roof_trim_01_g_256.
- `stock/shoots/catalogue.tsv` / `.json`, `contact_sheet_best40.png`: the 266 models ar_shoots is built from.
- `stock/ancient/catalogue_all.csv`, `inv_all.json`, `contact_ancient_best40.png`: the 1,493-model catalogue with skins.
- `stock/smart/`: the smart-prop findings and the example generator.
