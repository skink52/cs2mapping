# mg_coldfront: model specification for vehicles and guns

For every job that models something for mg_coldfront in code. The game script moves these parts, so names, origins, pivots and sizes are a
contract. AI-generated project (Claude) for skink52. See DECISIONS.md for the game.

## What you deliver
Python source that builds everything from nothing: no downloaded models, no game files, no traced copyrighted textures. Look at public photos and
three-view drawings for proportions and write down real dimensions with their source. On your branch, only under `projects/coldfront-cs2/models/<job>/`:
- `build.py` (plus modules): writes `out/<model>/` with one mesh per part and LOD, and PNG textures. Deterministic, under 5 minutes, numpy + Pillow (+ scipy / trimesh only if they really help).
- `parts.json`: per model: parts, their pivot offsets, triangle counts per LOD, materials, bounds, hull pieces, seat / muzzle / sight / exhaust points.
- `check.py`: fails on: wrong bounds or pivots, open edges where a surface should be closed, flipped normals, degenerate or duplicate faces, UV overlaps in the
  baked set, parts intersecting through their whole movement range, coplanar faces closer than 0.5 u, budget excess.
- `renders/`: contact sheets (front, side, rear, top, three-quarter, close-ups at a standing player's distance: eye 64 u high, 80-150 u away; the gunner's view
  from above for ground vehicles), each LOD at the distance it switches, and wireframes. These pictures are our own work and may be committed (PNG, under 1.5 MB each).
- `README.md`: how to build, dimensions with sources, what is approximate, open points.
The toolkit is public: clone `https://github.com/skink52/cs2mapping` beside this repo and read `create/README.md` "Models and materials" and `docs/creation/models.md`
(`geo.py`, `noise.py`, `shaders.py`, `bake.py`, `render.py`, `modelio.py`, `build_prop.py`, `hardsurface_mat.py`). Extend copies in your folder; do not push there.
The PC compiles your output with resourcecompiler: write render SMD (or DMX) + hull SMDs + `.vmdl` + `.vmat` + PNG through `modelio.py` / `build_prop.py` conventions.

## Axes, units, scale
- Source units, z up, **forward = +x, left = +y**. Metres to units: **43.5 u/m** for vehicles (they stand beside 72-u-tall players and must fit the shared hull).
- Vehicle origin: on the ground, centre of the shared hull box. Every moving part is its own model with its **origin on its pivot** and forward = +x at rest;
  `parts.json` gives the pivot position in the parent's frame.
- Shared tank box: **300 long x 146 wide x 105 high** (hull and turret roof; the barrel, aerials and the roof MG may exceed it). Nothing solid lower than 20 u above the ground except the tracks.

## Tanks: `cf_tank_w` (Leopard 1A5 class) and `cf_tank_e` (T-55AM2B class)
Different silhouettes, same box, same positions of turret ring, trunnion height (+-4 u) and barrel length (+-10 u) so that play is equal. Agree on these: turret ring centre
(x +5, y 0, z 62), trunnion (x +48 from the ring centre, z 80 from the ground), muzzle 232 u ahead of the trunnion.
| Part | Notes |
|---|---|
| `hull` | with side skirts, stowage, tow cables, lamps, vision blocks, engine grilles, exhaust; hatch open for the driver optional |
| `turret` | origin on the ring centre at ring height; roof MG ring with an open hatch where a crewman stands from the chest up |
| `barrel` | origin on the trunnion; mantlet part that moves with it; fume extractor, thermal sleeve; elevation -8 to +18 deg must not cut into the turret |
| `roof_mg` | yaw + pitch pivot; West: MG3 type, East: heavy 12.7 mm type |
| `track_l`, `track_r` | track belt + road wheels + sprocket. Belt UV runs along the track with a whole number of links; 8 texture phases (one link pitch / 8 each) as material groups `phase0..7` plus `blur`. Wheels: separate bones or parts, listed with axle positions and radii |
| `wreck` | burnt, turret shifted, gun drooping, thrown skirt, open hatches, soot and heat colours; one static model |
Damage stages as body groups or skins: clean, damaged (dents, soot, missing skirt pieces). Skins: green, winter wash. No national emblems; tactical numbers only, invented.

## Gunships: `cf_gunship_w` (AC-130H class) and `cf_gunship_e` (invented gunship on an An-12-class airframe)
Seen from 3,200 to 7,000 u, drawn at **955 u span** (the scale is baked in). Parts: `body`, `prop` (4 instances: blade model + blurred disc skin), guns on the **left** side
(25 mm forward, 40 mm mid, 105 mm aft, small yaw / pitch parts), damage states (engine fire points, holes, one lost outer wing panel for the crash), `wreck_tail`, `wreck_wing`,
`wreck_engine` for the crash site. Underside and left side matter most. Also `gunner_station`: the low-detail window frame / breech seen at the screen edge from the gunner's sight, hollow, one-sided.

## Anti-air guns: `cf_aa_w` (towed twin 20 mm, Rh 202 class) and `cf_aa_e` (ZU-23-2 class)
Players stand on them, so detail is close-up. Parts: `base` (outriggers down, wheels folded), `mount` (yaw, with seats, handwheels, sight), `guns` (pitch, elevation **-5 to +85 deg**, no clipping),
`belt` / ammunition boxes, `wreck`. Trunnion at least 56 u above the ground. Give muzzle, sight eye and gunner standing points. Sandbag pit is a separate job.

## Launchers and missiles: `cf_at_w` / `cf_at_e`, `cf_aa_msl_w` / `cf_aa_msl_e`
Disposable or shoulder tube: LAW / Panzerfaust class, RPG-7 class, Stinger class, Strela-2 class. World model + first-person detail, held along +x with the grip at the origin, separate `rocket` / `missile`
with fins and exhaust nozzle, empty tube, and a wooden/steel `rack` holding four. Hands are not modelled.

## Triangle and texture budgets
| Model | LOD0 | LOD1 / 2 / 3 | Textures |
|---|---|---|---|
| Tank, all parts | 28,000 (up to 34,000 if it shows) | 12,000 / 5,000 / 1,500 | hull + turret + barrel 2 x 2048, tracks 1024 |
| Tank wreck | 14,000 | 6,000 / 2,000 | 2048 |
| Gunship, all parts | 14,000 | 6,000 / 2,500 | 2048 + 1024 |
| AA gun | 16,000 | 7,000 / 2,500 | 2048 |
| Launcher / rocket | 6,000 / 800 | 2,000 / 300 | 1024 |
PNG sets: colour, normal (OpenGL or DirectX: say which; `modelio.py` states what CS2 wants), roughness, metalness, ambient occlusion. At most 3 materials a vehicle.

## The quality bar
Valve's CS2 props. Real proportions first; then silhouette; then medium shapes; then small detail. Bevelled edges with proper weighted normals, no hard 90-degree boxes; weld beads,
bolts, hinges, handles, lifting eyes, grab rails and cables as geometry where a player can see them against the sky, in the normal map otherwise. Wear follows use: polished
sprocket teeth, boot scuffs at climbing points, dust low down, oil at the engine deck, streaks under bolts; never even noise. Colours: West dark olive (RAL 6014 class), East
lighter protective green, both dusty; readable apart at 2,000 u by shape first, value second.

## How to work
Render, look at the pictures yourself, list what is wrong, fix, repeat: at least eight rounds, comparing with photo proportions each time. Start with a grey-box in correct dimensions and get the silhouette
right before detail. Have an independent reviewer agent criticise the renders twice. State plainly what you could not verify. Everything is "rendered in software", not seen in CS2.
