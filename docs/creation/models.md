# Models

Every route used so far to get a model into CS2, from downloaded files to fully generated ones. Tools are in [`create/`](../../create)
unless a project repo is named. Model files: ModelDoc `.vmdl` (KV3 text, header `format:modeldoc41`) referencing SMD/DMX/OBJ meshes; compile in ModelDoc, by loading the map
in Hammer, or with `resourcecompiler -i <file.vmdl>` (`run_build.bat "assets <addon>"`). A model only the script uses must be compiled explicitly
(the asset pre-pass's `models|*.vmdl` pass catches it on the command-line build).

## ModelDoc traps (verified)

- ModelDoc turns **SMD imports 90° about Z** and reads V from the bottom: write positions as `(y, −x, z)` with V flipped (or compensate in script).
  Animation SMDs: pre-rotate the root bone instead ([cs2-gotchas](../reference/cs2-gotchas.md#models-modeldoc-and-weapons)).
- It **drops bones with no geometry**: an invisible rig needs a tiny hidden triangle per bone and `BoneMarkupList { bone_cull_type = "None" }`.
- Material groups (skins) must remap from the default group's full material path, not the SMD material name.
- Minimal static prop: `RootNode` → `MaterialGroupList/DefaultMaterialGroup` remaps (`from = "<smd material>.vmat"`, `to = "materials/….vmat"`),
  `RenderMeshList/RenderMeshFile`, `PhysicsShapeList/PhysicsHullFile` on the same mesh, `model_archetype`, `document_sub_type = "ModelDocSubType_None"`.
  Props a script moves: `model_archetype ""`. `create/s2.py` writes SMD + vmdl + vmat + PNG.
- Blender FBX: a per-material string property `FBX_vmatPath` maps materials. Door pivots: move the mesh in the source or use a `func_door_rotating` pivot.

## Skins and animated textures

- **Skin index:** a script picks a material group with `Instance.EntFireAtTarget({ target: prop, input: "Skin", value: n })`; `n` is the order in the vmdl's
  `MaterialGroupList`: `DefaultMaterialGroup` = 0, then each `MaterialGroup` in order. Space Racer: neutral, t, ct, gold, then 12 shades; Hellmatch: 16 player
  colours + a fuzz skin. One model with skins beats one model per colour (the cache room and `SetModel` stay small).
- **Animated textures (Hellmatch, water/lava/slime and scrolling walls):** **one prop, one `MaterialGroup` per frame** (named `anim<N>`, each remapping the
  default group's full material paths to that frame's vmat), stepped by the script with the `Skin` input (Doom flats every 8 tics). Scrolling walls: each
  scrolling texture becomes its own anim prop whose frames are the texture shifted `max(2, w/32)` px (≤ 32 frames), because `g_vTexCoordScrollSpeed`
  doesn't scroll in CS2. The first version remapped from the SMD material name and never animated; the 19 Oct fix (remap from the default group's path)
  is **not yet confirmed in game**.
- **Camouflage skins baked in 3D** (Skylark, 15 Dec 2026): rasterise the body material's
  triangles into its own colour texture so each texel knows its 3D point and normal, then evaluate the pattern (blotch, splinter
  Voronoi, digital blocks, stripes, two-tone) at that point. The camo runs on across UV seams, which a pattern drawn in UV space never
  does. Paint only the outside skin: splat the body's points (and the canopy glass, as an occluder) into depth buffers from ~96
  directions spread over a sphere, and a texel seen from one of them is outside; cockpit tubs and intake ducts keep their texture.
  Keep the original's fine detail by multiplying in its brightness over its 3 px blur (panel lines, stencils), and leave saturated
  markings, near black and bare metal alone. Traps met on four Sketchfab aircraft: some faces have flipped normals (make the
  facing test two sided, or an inner tail fin stays factory grey), some UVs sit outside 0..1 (wrap each triangle back
  into its tile), and the metalness map can sit at 0.3 to 0.5 over the whole skin (only above 0.6 is bare metal; write a
  metalness map with the painted skin at ~0 so the paint isn't shiny). One `MaterialGroup` per camo remaps the body vmat only.
  Simulated (point-splat previews); not seen in game.
- **A picture that runs behind a mask** (mg_monsoon's rapids; Valve's de_aztec cascade is built the same way): `csgo_unlitgeneric` with `F_TWOTEXTURE 1` draws texture 1 x texture 2 x tint,
  colour and alpha both, on the one UV set. Texture 1 moves (`DynamicParams`, `g_vTexCoordOffset` with `time()`), texture 2 stands still and says where the foam, smoke or light is. Give every ribbon its own
  whole-number U offset, so each has its own place in the mask. To let a streak run on over an edge, both meshes need the same vertices, the same V and the same speed at the seam; stretch V toward the edge and the water
  speeds up. Keep layers that overlap 0.6 u or more apart. Read from the compiled shader (23 Dec 2026), rendered offline; not compiled, not seen in CS2. Keys:
  [cs2-gotchas](../reference/cs2-gotchas.md#lighting-materials-and-rendering).
- The material-side alternative, `F_TEXTURE_ANIMATION` strips (Space Racer flames; `voxel.flame_frames`): keys in
  [cs2-gotchas](../reference/cs2-gotchas.md#lighting-materials-and-rendering); untested in CS2.

## Static props from downloaded models (GLB/glTF)

`python3 create/glb2cs2_multi.py model.glb <addon content> <name> --length <units>` (or `--scale`), `--yaw`, `--maxtex 2048`, `--surface metal|wood|…`,
`--keep/--drop` node filters, `--credit "<author, licence>"`.

- Output: `models/<prefix>/<name>/<name>.smd` + hull SMD + `.vmdl` (`static_prop_model`, `RenderMeshFile`, `PhysicsHullFile`, a `DefaultMaterialGroup`
  remap per material) and `materials/models/<prefix>/<name>/*.vmat` (`csgo_complex`) + colour/normal/rough/metal/AO PNGs.
- Conventions: glTF metres → inches ×39.3701; Y-up → Z-up `(x, y, z) → (x, −z, y)`; UV v flipped; node transforms baked (winding flipped for mirrored nodes);
  glTF normal maps are OpenGL (Y+), which Source 2 uses as-is. Metallic-roughness texture: G = roughness, B = metalness. Constant roughness → a 4×4 grey PNG.
  `doubleSided` → `F_RENDER_BACKFACES 1`.
- **Re-texturing converted models** (mg_trenchwarfare's aircraft, `weather_ext.py` in its repo, method only): re-orient yawed Sketchfab models (nose to +X,
  centred), pack ~50 materials into one 4096 atlas of planar charts, bake the original colour plus triplanar stock-texture detail and object-space wear
  (oil, soot, mud, faded paint, worn edges), and write compound convex hulls (wings, fuselage, tail). `create/ext_smd.py` reads/writes the converted SMDs.
- **Moving parts** (propellers, wheels): `python3 create/split_parts.py <model.smd> --name prop --axis x --min 120` moves every connected piece beyond the
  threshold into `<model>_prop.smd/.vmdl` with the origin on the hub, writes the hub offset to JSON, and keeps the unsplit SMD so re-runs are idempotent.
  The script places the part at body origin + hub rotated by the body's angles and spins it.
  A gun that is part of the hull's **one** mesh can't turn, whatever the script does (reported from the game for a door gun, mg_monsoon, 23 Dec 2026). Cut it out of **every LOD**, pick the connected pieces by a box when one plane
  is not enough, and write it with the origin on the pivot and the bore along +x. Check on each LOD that hull + part = the old triangles. Any tool that writes the hull anew (a LOD pass) undoes the cut: run it again after that.
  (`split_parts.py` cuts past one plane in one SMD only; mg_monsoon's `heli_guns.py` does the rest. Simulated and rendered offline; whether part and hull move as one in fast turns is open.)
- **Placing converted Poly Haven models by script** (Skylark, Dec 2026; worked out from the files, not yet seen in game): read the bounds
  from the render SMD, not the `.json` beside it (the json bounds disagreed with the mesh for some models, e.g. `wall_clock`). A converted
  vertex `(sx, sy, sz)` sits at `(-sy, sx, sz)` in the model's own frame, and Poly Haven fronts face -y there, so the yaw that turns a front
  to face `(fx, fy)` is `atan2(fy, fx) + 90`. At `--scale 4000` (u per metre) Poly Haven furniture is life size next to 1 cm = 40 u toys.
- Record the source and licence in the vmdl comment and the addon's `CREDITS.md`.

## Hard-surface materials (mechs, vehicles, armour)

Learned on IRONFRAME's 20 GMod mech ports and 4 Tripo mechs (Nov 2026); tool: `create/hardsurface_mat.py`, run by `mdl2cs2.py` by default.

- **Flat roughness + `g_flMetalness 0` reads as matte plastic.** The first conversions had one roughness value per material (0.8) and no metal: no
  sheen, no wear, no cavities. Painted armour wants per-pixel roughness around **0.45-0.6** with grunge variation, bare / worn steel **0.25-0.35** with
  metalness 1, crevices rougher. Use the source's own masks when there are any (phong exponent maps, normal-map-alpha or base-alpha env-map masks):
  they are better than anything derived, but their absolute levels differ between packs, so stretch them to their own contrast and spread roughness
  about +-0.15 around the paint value.
- **What Valve's props use** (decompiled with `tools/vmatc.py`; feature list from `shaders_pc_dir.vpk` `csgo_complex_pc_50_features.vcs`): per-pixel
  `TextureMetalness` + `F_METALNESS_TEXTURE`, `TextureRoughness`, `TextureAmbientOcclusion` with `g_flAmbientOcclusionDirectDiffuse/Specular "0.000"`
  (AO darkens indirect light only, so put a little AO into the albedo as well), `F_TINT_MASK` + `TextureTintMask` (the dust car wreck): the model tint
  (`g_flModelTintAmount` + a script's `SetColor`, our team paint) then only colours the paint, not bare-metal chips or lights. csgo_complex also has
  `F_DETAIL_TEXTURE` (`TextureDetail`, `TextureDetailMask`, `g_flDetailBlendFactor`), `F_SELF_ILLUM`, `F_SECONDARY_UV`, `F_ANISOTROPIC_GLOSS`.
- **Metal albedo is the reflectance colour**: a dark albedo with metalness 1 renders black. Worn steel ~sRGB 170-200 (darker on dark gunmetal parts).
  Pure white paint (255) blows out under the CS2 sun and hides every detail: cap linear albedo at ~0.78 (soft knee, ~sRGB 230).
- **Edge wear from the mesh, not the texture.** Convex feature edges (dihedral angle 18-55 degrees between welded faces) sampled into a KD-tree;
  every texel's 3D point gets its distance to the nearest edge whose faces it belongs to (normal gate, so a plate behind an edge is not worn), chipped
  by object-space noise, with a darker primer rim and a wider light band of worn paint. Concave edges and voxel AO (`create/bake.py`) give crevice
  grime. Noise in object space is continuous across UV charts: Tripo atlases have ~6,000 tiny charts per mech, so any image-space filter there
  smears across chart borders. Texture-space curvature from the normal map adds the painted-in panel lines and bevels.
- **Re-used UVs** (AC4 packs map one texture 2-5 times; mirrored halves twice): average the mesh masks over every face that uses a texel, so only
  what all copies agree on survives (last-writer-wins puts one part's edges in the middle of another's panel). Whole-tile UV offsets (v in 1..2)
  are common in converted SMDs: subtract the integer part before deciding a material tiles.
- Damage skins (`create/damage_tex.py`) copy the base vmat: re-derive them after a material upgrade so they carry the new maps.
- Check under the same lights before and after: `projects/ironframe-cs2/tools/review_materials.py` is a small deferred PBR software renderer
  (tangent-space normal maps, GGX, metalness, AO, a sky/ground environment for reflections). Note SMD v is bottom-up (row = 1 - v).

## Procedural props with baked textures

mg_trenchwarfare's props (sandbags, revetments, duckboards, wire, shattered trees, a Minenwerfer, wrecked tank, hangar…) are all generated:

1. **Geometry** (`geo.py`): triangle meshes built from parts (rounded boxes, tubes, lathes) with per-chart UVs of known world size, and a local frame per part
   handed to the shaders (wood grain direction, panel axes). Decals: `geo.decal(img_id, origin, u, v, size)` + `spec['decal_imgs']` → an alpha-tested
   `<prop>_decal` atlas.
2. **Shaders** (`shaders.py` + `noise.py`): procedural PBR materials evaluated per texel in object space — colour, roughness, metalness, height — wood, rust, burlap,
   mud, painted metal, canvas, with fBm/ridged/cellular noise.
3. **Bake** (`bake.py`): packs charts into one atlas per model, rasterises every texel to its 3D point, runs the shaders, bakes voxel AO, edge and cavity masks,
   converts height to a tangent-space normal map (OpenGL, +Y up), pads gutters.
4. **Write** (`modelio.py` via `build_prop.py`): LOD meshes sharing the chart layout, `csgo_complex` vmat + PNGs, vmdl with LODs and convex hulls, a turntable preview
   (`render.py`) to check before CS2.
5. **Stock materials where they're better** (`stock.py`): charts mapped to real Valve materials skip the bake and get real-scale tiling UVs per face corner
   (plank strips, box or cylindrical projection). mg_trenchwarfare's exported copies: hessian ← `pbr_defaults` cloth001 tinted; paint ← `metalhull003a`
   (rust kept, roughness derived); brass/steel ← de_mirage `metal_basic_1`; rope ← `rope_braid_1`; boards ← train boards 02. `ASSIGN` lists per-part variants.
6. **Batch and tidy:** `create/build_all_props.py <modules>` builds every prop and writes `props.json` (model, tris, bounds) for the placer;
   `create/clean_stale.py` deletes material files no vmdl uses any more, before zipping a delivery.

Example: `build_prop.build('sandbags', p_sandbag.spec(0))`.

**Texel density** (mg_monsoon playtest 1, 13 Nov 2026: "hut textures blurry and smeared"). Three causes, all fixed in the shared code:
1. `geo.surface` spaced UVs by grid index, not arc length: an `rbox` face (seg=1) gave its 0.3-unit rounded edge bands two thirds of
   each chart axis, so the face itself got ~1/9 of its texels and the bands baked as streaks. Now arc length (a hut on the same 2048
   atlas: median 34 -> 103 px/m). Measure with the area-weighted **median** density, not the mean (the mean hides this);
   `projects/monsoon-cs2/tools/tex_budget.py` reports it per prop and material, plus texture memory from the compiled `vtex_c` headers.
2. A fixed atlas size per prop: `build_prop.atlas_size` now sizes each opaque atlas from toolkit.json `texel_density`
   (`px_per_unit`, `min`, `max`); mg_monsoon uses 12.8 px/u (512 px/m at 40 u/m), 256..2048.
3. One unique atlas cannot reach that on a 250-1000 m² prop (a hut, a temple tower) without 4-8K textures. Large surfaces go to
   **tiling materials** through `stock.py`: CS2's own (`v_*` keys: de_ancient thatch / thatch-edge fringe / reed panels / wall stone /
   plaster, `hr_bamboo_01`, de_anubis hay pile, de_dust basket; csgo_environment vmats work on props, Valve's de_ancient thatch roof
   model uses them) or project-generated ones (`stock.GENERATORS[vmat] = fn(outdir)`, e.g. monsoon's `mv_tiles.py`: bamboo culm,
   jointless sandstone, laterite, built from periodic value noise so they tile). `cyl` mode now takes one axis per connected piece.
- CS2's compiled normal maps store a **hemi-octahedral** normal in RG (OpenGL, +Y up the image) and **roughness in B** (checked
  against de_ancient height maps: hemi-oct decode correlates 0.50 / 0.45 with the height gradient, plain xy 0.37 / 0.31).
  `stock.export_custom` and the turntable preview decode it that way since 13 Nov 2026.
- Thatch that reads as thatch: courses as overlapping slabs with proud butts, alpha-tested fringe cards (CS2's thatch-edge texture,
  uv laid by the prop, stock mode `uv`) under each course line, the eave, the verges and the ridge (`p_village.thatch_roof`).
- Organic sculpture (statues): signed-distance sculpting with smooth unions, surface-nets meshing, Taubin smoothing, SDF-gradient
  normals and a planar per-axis unwrap so the normal baker paints it (`projects/monsoon-cs2/tools/sculpt.py`); run `lod_decimate.py`
  on the result (50-80k triangles at 0.7-0.9 u cells).

**LODs** (mg_trenchwarfare): thresholds ×16 (`modelio.LOD_SCALE`; at ×1 and ×4 the swaps were visible at ~300 u). Measure each prop's LOD0-vs-LOD1 deviation
as the **p95 of the nearest-surface distance** between the two meshes: shattered trees 20–48 u, tunnel set 10, hangar 9, stumps 7–8, log 6,
shelter/wire coil/wrecked tank ~2, revetments 1.2–1.7, sandbags 0.7, crates 0.1. Props at **≥ ~2 u** shipped LOD0 only (`CS2_SINGLE_LOD` /
`modelio.SINGLE_LOD`, empty by default). Keep geometry rules identical across LODs (a LOD-dependent plank gap made revetments jump). Better long-term: derive LOD1 by
decimating LOD0. Probe-light (`bakelighting 0`) small props and foliage. Collision: [below](#collision-hulls).

**Self-lit effect models** (tracers, sight pips, ground markers): `python3 create/fx_models.py <addon> [--prefix fx]`; `fx_models.emissive(...)` writes a
`csgo_vertexlitgeneric` vmat with `F_SELF_ILLUM 1`, a `TextureSelfIllumMask`, `g_flSelfIllumBrightness` 12–40 and `g_vSelfIllumTint`; quads are double-sided.

## Collision hulls

A prop is solid where its physics hulls are, not where it is drawn. Every hull is convex, so one hull round anything with a doorway, legs
or a hollow makes the opening solid. `create/hull_fit.py` measures hulls against the drawn mesh, and fits new ones. It is Unit tested, and
was run on a few built props; none of its output has been compiled or seen in CS2.

```
python create/hull_fit.py check <model.vmdl> [...] [--strict]        numbers and faults; --strict exits 1 on a fault
python create/hull_fit.py fit <model.vmdl>                           dry run: before and after
python create/hull_fit.py fit <model.vmdl> --write [--max 24]        one SMD per hull, the vmdl's PhysicsShapeList replaced
```

**Look at both directions.** A check of one passes hulls that are badly wrong in the other. Four cases from one map's props:

| Case | What it means for a player | Which numbers show it |
|---|---|---|
| A bridge pier, solid only in its top 5.5 u | walks and shoots through the shaft | not covered, shots pass; nothing in the air |
| A school, four of its hulls in the air | stops in open air | hull in air, floating |
| A haystack remade 12 u slimmer than its hull | stops short of it | hull in air |
| A wrecked engine with gaps between its hulls | about 20 % of shots go through | shots pass |

So run `check` again after **every** change of a mesh, also one that only makes it slimmer or prettier.

**What counts as wrong**
- *Hull in air:* air a player can reach (a 12 u ball gets there from outside), further from the drawn surface than 4 u up to 96 u over the
  ground, 8 u up to 140 u, 12 u above that. A fault starts 4.5 u beyond, because the grid is 2 u: a fitted hull
  can stand up to about 4 u further out than the tolerance (measured: 3.2 u). A sealed box may be solid inside.
- *Not covered:* over 1 % of the drawn surface lies more than 2 u outside every hull.
- *Shots:* over 2 % of random shots go through the model, or over 10 % of those at the hulls stop in air. A window narrower than 24 u
  shows up only here.
- *Floating hulls and crumbs:* a crumb is flat or under 1 u³. Leave crumbs out; a fitter makes them easily.
- *Lump:* several pieces in one `SingleHull` file. The compiler makes one hull round all of them
  ([gotcha](../reference/cs2-gotchas.md#models-modeldoc-and-weapons)); write one file per piece.

**Fitting**
- `--tol` and `--max` trade accuracy for hulls. Examples: a table 5 hulls, a hut with a doorway 9, a wrecked field gun 26 (three hand-made
  boxes had left 25 u of invisible wall round it). If the budget is spent, the faults that remain are printed.
- Neighbouring hulls overlap a little on purpose: cut exactly at a plane they leave a slit that shots find.
- Leaves, grass, nets and decals get no collision; the tool names what it left out. Change that with `--skip`.
- Keep a doorway at least 46 u wide between the **hulls** if the building can stand at any angle: the player's box does not turn with it.
- In a `build_prop.py` spec, `hulls='fit'` or `{'tol': 4, 'max': 24, 'ground': 0}` fits on every build, so the hulls follow the mesh.
- The old vmdl is kept as `<model>.vmdl.bak` if it had hulls, and old hull files stay on disk.
- A fit takes seconds to about a minute; a hut turned 30 degrees took 25 s of one core.

**Not covered here:** hulls on bones (ragdolls, doors), ModelDoc's box, sphere and capsule shapes, shapes made from
the drawn mesh, mesh files moved or turned on import (all refused, nothing is written), `.fbx`, `.dmx` and `.obj` meshes. For smooth
stairs and rails use `create/autoclip.py`; for props as placed in a map, `create/check_play.py`. A moving prop with many hulls may cost
frames: nobody has measured it, so give those a handful.

## Voxel and sprite models

- **Voxel models** ([`create/voxel.py`](../../create/voxel.py), from Space Racer's `cars.py`): paint a `Grid` (box, ellipsoid, taper, cylinders), greedy-mesh it
  into quads (a few hundred triangles per vehicle), one palette texture with 4 shades per colour (lighting baked in, unlit material), skins as material groups,
  a shaded render at any angle for HUD pictures, and `null_model()` (one 0.01-unit triangle) for pooled props.
- **Hellmatch** (`tools/sprites.py` in its repo): Freedoom sprites → CS2 models. `rot8`: a voxel figure carved from the 8 sprite rotations; `lathe`; `slab`
  (extrusion); `star`: three crossed alpha-tested planes with `F_RENDER_BACKFACES 1`. Sprites over 60 px are carved at 2 u per voxel, over 130 px at 4 u
  (one large model went from 50 MB per frame to 1–6 MB).
- **Unlit retro materials** (`csgo_unlitgeneric`): `F_BLEND_MODE` 0 / 2 alpha test / 1 translucent, `g_vColorTint` per baked light level,
  `g_flModelTintAmount "1.000"` so script `SetColor` tints the prop (Hellmatch's sector light). Alpha-tested textures must be power-of-two: Hellmatch pads
  sprites (UVs scaled `w·4 / pot(w·4)`) and stretches tiling textures.
- **Flat sprite models (top-down games):** the bomb-arena game draws everything as flat textured quads seen from straight above (camera pitch 89.9°):
  617 small models, a static floor+blocks model per generated map swapped onto one prop, the script choosing the model per frame. 1,357 model files went to the
  PC as one zip. Bodygroups switched with `SetBodyGroup` would cut the model count.
- **Low-poly creatures** (mg_deku_tree `tools/creatures.py`, `tools/swatches.py`): procedural low-poly models with a painted swatch atlas; poses are separate
  models swapped by the script (no animgraph).

## Player models

### LODs that don't pop (and don't cost FPS)

ModelDoc `switch_threshold` scales inversely with screen size (bigger = further). Default-scale values (20, 40, 80…) with a LOD1 that
isn't a copy of LOD0 pop visibly at ~300 u; pushing the thresholds out 16x hid the pops but made every prop draw LOD0 map-wide
(mg_trenchwarfare: ~17M triangles looking across no man's land). Fix: decimate each LOD from LOD0 itself (`create/lod_decimate.py`),
with the cell size held to about a pixel at the switch distance, then keep the default-scale thresholds (20/60/120/240). Downloaded
models with no LODs at all (28k-tri petrol cans, 55k-tri tanks) are usually the worst offenders per instance. Barbed wire and other
geometry thinner than a cell keeps a generated low LOD instead.

**Flat things made of planks or plates: the same faces, fewer of them.** Clustering bends the normals and corners of a flat plate, and the shading jumps although the shape is almost right: a steel-plank landing pad changed 93 % of
its pixels at its third step (about 3,240 u), and the player saw it pop. One far step with every plank as a single flat face, the same place on the texture and the same normal, changed 0.0 % in that map's own renderer with 172 triangles instead of 8,856; `create/lod_gate.py`
is stricter and still sees it (4 to 5 % of the pixels at 864 and 5,760 u, a slightly other colour), so only the game can settle it. For a pad of
loose stones: keep every stone, with fewer edges; dropping half of them showed. Compare pictures at the switch distance (`create/lod_gate.py`), not surface distances. (mg_monsoon, 23 Dec 2026: the pop was reported
from the game, the new steps are only rendered offline; distances assume 14.4 u per threshold unit, which nobody has measured in CS2.)

LODs cost lightmap space. The baker charts every LOD x material of every `bakelighting 1` instance ("Charting N unique meshes"), and
each disconnected piece is a chart that needs atlas room and edge-seam memory. Per-face corners in a decimated LOD (every triangle its
own vertices) make every triangle a chart: mg_trenchwarfare went to 5.6M charts and vrad3 ran out of memory welding seams. So LOD
vertices must be shared (one normal + UV per cluster and LOD0 chart), and lightmapped props should carry two decimated LODs at most
(`lod_decimate.py --lightmapped-from <vmap>`); probe-lit props can keep all four. If the bake needs an ever larger
`lightmapMaxResolution` to pack, count the charts: instances x LODs x materials x pieces.

Seam cracks on a converted body: if the source mesh is split at every seam and the copies get different skin weights (e.g. weights
transferred per vertex from a donor), re-posing pulls them apart and the model shows see-through specks. Weld the source first; to
repair a finished DMX, `create/weld_cracks.py` merges the cracked boundary vertices.

#### Far LODs of plants, and a picture test for any LOD

Decimating a plant like a prop shreds it: every leaf is its own bent strip of triangles with an alpha texture, so clustering or edge
collapse over the whole mesh folds leaves, drops them, or slides the texture on them. [`create/foliage_lod.py`](../../create/foliage_lod.py)
treats leaves and stems apart and uses the same materials and textures as LOD0:

- **Leaves**: each keeps its place, size and its piece of the texture, and becomes 1-4 quads or a card of 3-6 corners, or loses edges, while no
  point of the leaf *or of the picture on it* moves by more than a tolerance: the coarsest of 0.35-2.6 pixels
  at the switch distance that passes the gate below.
- **Stems**: tubes of 3-8 sides round their skeleton, same width.
- **Many tiny leaves**: where that saves more and still passes, some go and their neighbours grow so that the leaf area stays.

```
python create/foliage_lod.py <model folder>            # shows the steps it would make, writes nothing
python create/foliage_lod.py <model folder> --write    # <name>_far1.smd .. and the LOD list in the .vmdl; then compile the model
python create/lod_gate.py before.smd after.smd --threshold 120 --vmdl plant.vmdl     # judge a LOD made with any other tool
```

**The gate.** A step is written only when [`create/lod_gate.py`](../../create/lod_gate.py) cannot see it: both meshes are drawn as a 1080p
screen shows them at the switch distance (12 directions, real textures, on the CPU) and compared for changed pixels, covered area and
mean colour, against the step before and, for plants, against LOD0. Two things a surface-distance measure misses and this finds: normals blurred by
clustering (the shading jumps though the shape is right), and leaves whose UVs moved. Hard props go through the same gate after an edge
collapse (`--kind hard`, needs `pip install fast_simplification`). "No step passes" is a normal answer: leave the model as it is there.

**Distances.** `switch_threshold` counts screen size: distance = threshold × 14.4 u at 1080p (× 19.2 at 1440p), and a pixel at the switch is
threshold / 50 u at any resolution. The factor is read from ValveResourceFormat and not calibrated in game. Measure it on a test model whose LODs have
different colours, not on these plants: their switches are made not to show. If you find another one, run the tool again with
`--unit <measured>`: the steps stay at the distances they were made for and get other thresholds. Then compile the models, and after them the
map: merged props carry their own switch distances. Never double `--distances` for it: that makes meshes for twice the distance.

**Watch for**

- Thresholds are per mesh, not per model size: a large tree at threshold 60 switches at the same 864 u as a fern, where it fills the screen.
  Give trees `--distances 5760,6912,8064`. Nearer than twice the model's half diagonal nothing is judged, so no step is made there.
- Look at the pictures (`--sheets <folder>`) too: bare trunks and roots can pass and still look bent or smeared.
- A present LOD that a new one replaces is taken out of the `.vmdl` (its file stays, and the tool names it): keep a copy.
- More steps mean more meshes: merged props draw one batch per LOD mesh in view. Check with `sc_visualize_batches 1`.
- Cards need the alpha texture. If the tool says "no texture for ...", fix the vmat path or pass `--tex`; it then only collapses edges.
- SMD only, one bone. Painted wind (vertex colours) lives in DMX meshes and would be lost.
- For lightmapped props use `--steps 1` or `2` (see above: every LOD is charted).

How far checked: both tools are **Unit tested** on synthetic plants and props. The method, in a GPU version, was used on 40 real plants
of one map: 37 got 75 new steps, for 3 no step passed; in the map's ten worst views the props drew 27 % fewer triangles (**Simulated**: rendered
and counted outside CS2). The CPU version here was tried on one of them
(24 Dec 2026, dry run, 83 s): 669 triangles from threshold 60 and 458 from 260, where the GPU version had made 728 at 60 and 484 at 180. `lod_gate.py`
also finds the landing pad's visible step above: 92.6 % of the pixels change at 3,240 u. Nobody has looked at any of these LODs in CS2 yet.

### Garry's Mod player models (batch converter)

ValveBiped GMod player models are converted unattended by [`create/playermodels/`](../../create/playermodels/README.md) onto the template below:
workflow, bone map, re-pose method and the first batch of 10 in [gmod-playermodels.md](gmod-playermodels.md).

### Rebuilding a CS:GO player model as a CS2 agent

CS:GO custom player models (Octodad in mg_mario_party, the green Power Ranger in mg_50arenas) import as plain props: no CS2 animgraph, so weapons are
drawn huge and ragdolls fail. They were rebuilt as real CS2 player models:

1. **Get the real agent.** The `characters/models/…` agents in `pak01_dir.vpk` are placeholders with one "dummy" bone. The real ones are
   `agents/models/<agent>/<agent>.vmdl_c` on the new animation system: shared skeleton `animation/skeletons/characters/worldmodel.vnmskel_c`
   (+ `viewmodel.vnmskel_c`) and `.vnmgraph_c` graphs. Find the chunk through the VPK directory (`create/vpkdir.py`) and slice it out of `pak01_NNN.vpk`
   (tm_phoenix was in `pak01_366`/`502`; numbers change with updates).
2. **Decompile it** with Source 2 Viewer CLI: `Source2Viewer-CLI -i tm_phoenix.vmdl_c -d -o dec/tm_phoenix.vmdl` → ModelDoc vmdl +
   `tm_phoenix_thirdperson_body.dmx`, `tm_phoenix_firstperson_default_gloves_arms2.dmx`, `tm_phoenix_firstperson_sleeves3.dmx`, `tm_phoenix_tools_preview.dmx`.
3. **Use the agent vmdl as the template** (skeleton, animgraph, hitboxes, physics shapes, attachments, first-person arms) and edit it:
   remove the `thirdperson_default_gloves` render mesh and its bodygroup choice, remove every `AnimConstraintDotToMorph` and the `eye_test` animation
   (no face morphs on the new mesh), repoint the four DMX paths to your model folder, check no `tm_phoenix` string is left and braces balance.
4. **Rebuild the ragdoll.** The decompiled vmdl has physics bodies but **no joints**, so the first build didn't ragdoll. Dump the compiled physics
   (`Source2Viewer-CLI -i tm_phoenix.vmdl_c -b PHYS`) and rebuild the 14 joints from `m_joints` (type 4 conical, 3 revolute for knees; `m_Frame1` position +
   quaternion → `anchor_origin`/`anchor_angles`; swing/twist limits rad → deg; bone names from `m_boneNames`) as a `PhysicsJointList` after the
   `PhysicsShapeList`:
   ```
   { _class = "PhysicsJointList" children = [
     { _class = "PhysicsJointConical" parent_body = "<bone>" child_body = "<bone>"
       anchor_origin = [ x, y, z ] anchor_angles = [ p, y, r ] collision_enabled = false motion_resistance = "none"
       enable_swing_limit = true swing_limit = 45.0 swing_offset_angle = [ 0.0, 0.0, 0.0 ]
       enable_twist_limit = true min_twist_angle = -30.0 max_twist_angle = 30.0 }, … ] },
   ```
   Knees were written as conical joints with swing 0 and the hinge range as twist. Octodad's ragdoll was confirmed working in game.
5. **Rebind the mesh onto the CS2 skeleton.** Start from the agent's third-person body DMX: keep its joints, hierarchy and bind pose, delete its meshes and
   graft the old mesh in.
   - Models with ValveBiped-like names (Octodad: 73 bones matched by name, within ~0.5 u after alignment): rotate the mesh +90° about Z (CS:GO player models face
     −Y, CS2 agents face +X), shift by the median per-bone offset, remap weights by bone name; unmatched bones go to the nearest matching ancestor;
     explicit map for twist bones (`bip01_l*armtwist → arm_upper_l_twist`, `*thightwist → leg_upper_l_twist`, `*calftwist → leg_lower_l`).
   - Models with different proportions (the Power Ranger, T-pose): re-pose every bone onto the CS2 A-pose (rotate without twist onto the CS2 bone direction,
     stretch to its length, put it on the CS2 joint), carry the vertices by their skin weights, then remap weights. Map: `bip01_pelvis→pelvis`,
     `spine..spine3→spine_0..spine_3`, `neck→neck_0`, `head→head_0`, `<s>_clavicle→clavicle_<s>`, `upperarm→arm_upper_<s>`, `forearm→arm_lower_<s>`,
     `hand→hand_<s>`, `thigh→leg_upper_<s>`, `calf→leg_lower_<s>`, fingers 0–4 → thumb/index/middle/ring/pinky, `weapon_bone→hand_r`.
   - Check the fit with a front/side plot of the vertices over the CS2 bones.
6. **First-person arms:** the agent's arms and sleeves DMX are copied as they are (you see the agent's gloves in first person).
   Custom sleeves with a stock agent's default gloves (mg_trenchwarfare: T = tm_phoenix glove_fullfinger, CT = ctm_sas glove_hardknuckle_black):
   `create/s2/fp_gloves.mjs <agent vmdl_c> <out.json> --vpk <game/csgo>` pulls the glove draw call of `firstperson_default_gloves_arms` straight from
   the VPK (no decompile needed; UVs come out in DMX orientation, verified against the S2V decompile of tm_phoenix), a writer puts it on the template
   skeleton (bone names → jointList, UV-derived tangents), and the sleeve cuff is eased out over the glove (glove profile around the forearm bone
   + 0.3 u, smoothed, faded above the glove; weld seam vertices first or the sleeve cracks) until no glove edge crosses a sleeve triangle.
   Shrinking the glove instead leaves jagged cuffs wherever the sleeve hem is cut at a slant. Tools: trenchwarfare-cs2 `tools/agent_gloves.py`, `tools/fit_gloves.py`.
7. **Materials:** the CS:GO VertexLitGeneric base texture decoded to PNG with a simple vmat.
8. **In game:** `pawn.SetModel(path)` from the map script (a `Model_<name>` / `ChangeModel` input), with a hidden `prop_dynamic` of the model in the map so it's loaded.
   Agent models often don't render in Hammer's viewport; that's normal.

The Power Ranger reused the finished Octodad vmdl with only the paths swapped (its ragdoll wasn't checked in game). The fallback when a rebuild isn't worth it:
keep the stock model and only tint/mark the player, or map CS:GO player models to the nearest CS2 agent (mg_50arenas has a 33-model table, e.g.
`ctm_gign → ctm_gendarmerie/ctm_gendarmerie_varianta`).

### Script-driven characters

- Hiding the parked pawn (two methods, both used): see [cs_script-notes, parking](../reference/cs_script-notes.md#players-parking-cameras-and-input).
  `SetModel` on a live pawn to a stock agent drew the local body in first person in mg_trenchwarfare and was removed.
- Every model the script swaps to must be precached by a hidden `prop_dynamic` in the map's cache room.

## Animated rigs (Puppet Brawl)

One invisible rig model plays every animation, and stock agents are **bone-merged** on top (a `point_template` holding the rig `prop_dynamic` and an agent
`prop_dynamic` parented to it with attachment `!bonemerge`), so one animation set drives every look. The full pipeline, entity keys, script inputs and file list:
[`create/anim/README.md`](../../create/anim/README.md) (Node 22+; compiled-file readers in [`create/s2/`](../../create/s2)).

- **Skeleton:** the CS2 agent skeleton, 77 bones, read from a stock agent `vmdl_c` (`create/s2/`; not committed, it's Valve's data). Root `root_motion` →
  `pelvis` → `spine_0..3` → `neck_0` → `head_0`; `clavicle_L/R`, `arm_upper/lower_L/R`, `hand_L/R`, fingers `finger_{thumb_0..2, index/middle/ring/pinky_meta, _0.._2}_L/R`,
  `scapula_L/R`, `leg_upper/lower_L/R`, `ankle_L/R`, `ball_L/R`, plus `*_TWIST*` bones. Model space +X forward, +Y left, +Z up; agents face +X in bind.
  Puppet Brawl's agents: `tm_professional_varf`, `ctm_swat_varianth`, `ctm_fbi_variantb`, `tm_leet_variantf` (under `agents/models/`).
- **Rig vmdl** (`create/anim/rig_vmdl.mjs` `writeRig`): reference SMD with one 0.04-unit triangle per bone (material `<name>_dot` remapped to a dark vmat),
  `BoneMarkupList { bone_cull_type = "None" }`, `anim_graph_name = ""`, and an `AnimationList` of `AnimFile` entries: `name`, `looping`,
  `fade_in_time = fade_out_time` (Puppet Brawl: 0.03 s for hit/block/launch/land clips, 0.12 s loops, 0.05 s otherwise), `framerate = 64.0`,
  `source_filename = "models/…/anims/<clip>.smd"`, `delta/worldSpace/hidden = false`, `start_frame = end_frame = -1`. An extra `name = "idle"` entry with
  `is_default_idle_anim = true` matches the template props' `StartingAnim`/`IdleAnim` `idle`.
- **Mirrored clips:** every clip has a `<clip>_m` twin (left/right bones swapped, reflected with a per-bone bind correction), played when the body faces the
  other way so the same side always faces the camera (Puppet Brawl: 196 clips → 392 SMDs).
- **Making clips:** 2D game poses lifted to 3D; full-body postures from compact specs; hand shapes (fist with thumb wrap, relaxed, open, chop, claw);
  CMU mocap (BVH, 120 Hz) retargeted by rest-matched world rotations, cut, aimed along +X, placed on the support foot, retimed with `[gameFrame, takeFrame]`
  keys, blended in/out of the stance, support foot locked, feet floored. Mocap discovery: `analyze.mjs` lists strikes in a take → `gallery.mjs` strips →
  pick a moment → key it. Takes used: [external-tools.md](../reference/external-tools.md).
- **Joint limits that worked** (`post.mjs`, `pose.mjs`): hinge IK for knees/elbows (legs hinge about the hips' left-right axis, arms about the bind elbow
  bend; knee floor 3.2), head keep-out r 7.2 and torso r 7.0 for arms, airborne thigh flex ≤ 148°, ankles toes-up 25° / pointed 60° / turn 25° / roll 25°.
- **Twist bones:** the bone-merged agent copies `arm_upper_*_TWIST*`, `arm_lower_*_TWIST*`, `leg_upper_*_TWIST*`, `head_0_TWIST` from the rig; left at bind,
  the skin wrings at shoulders, wrists and neck, so limb twist is spread along them (`spreadTwist`).
- **What you see is what hits:** 16 joints projected to the fight plane at 64 Hz (= the sim rate), 2 characters per value, embedded in the script as data;
  the game's hit and hurt boxes sample them (Puppet Brawl `bake.mjs`, project-specific).
- **Keep old reach when art is redone:** record the previous system's hit tips, hurt capsules and timing per move (`old_ref.mjs` → `old_frames.json`) and key the
  new clips to the same reach, so balance doesn't shift. Mid-rebuild, clips not yet redone are read back from the previous SMDs so the game stays complete.
- **In game:** `SetAnimationLooping` / `SetAnimationNotLooping` (value = clip name) **only when the clip changes**, `SetPlaybackRate` rounded to 0.02 and sent
  only on change (0 during hitstop, ⅓ during KO slow-mo). Bone-merge from the template is verified; blending via `fade_in_time`, the visible freeze at rate 0
  and the `FollowEntity` fallback are not ([cs_script-notes](../reference/cs_script-notes.md#spawning-and-moving-things)).
- Delivery: hundreds of SMDs go as a zip extracted into `rig/anims/` (or copied directly and sha1-checked), then the rig vmdl is recompiled.

### Checks without CS2

- `node create/anim/validate.mjs <anims dir>`: joint checker (wrong-way knees/elbows, twisted thighs, ankles out of range, limbs inside the body), worst
  first. Run it after every animation change as a gate; accept by-design flags explicitly in the notes (deep crouch, dancer kicks).
- **Review-sheet loop:** contact sheets of each clip on the real agent meshes from the game camera (`create/anim/preview.mjs`; Puppet Brawl's `review.mjs`
  adds hit circles and the old reach). The sheets go to the mapper; the annotated notes become the next task list.

### Troubleshooting a rig addon (from Puppet Brawl's README)

| Symptom | Likely cause |
|---|---|
| Console prints an old version, bodies don't animate | Old compiled script: `resourcecompiler -f -i` the `.js`, layout `.xml` and `.css`, reload the map |
| Bodies invisible | Rig vmdl not compiled |
| Agent frozen in T-pose | Bone-merge failed (rig compiled without bones, or parent/attachment wrong) |
| Pink checkerboard | Model or material not compiled |
| No HUD | `custom_hud_layout` not pointing at the `.vxml` |
| Silent sounds | Events missing from `soundevents_addon.vsndevts`, or a `point_soundevent` missing |

## Weapons

Rigging new weapon models onto stock weapon skeletons and swapping them in through `weapons.vdata`: [custom-weapons.md](custom-weapons.md).

Props held by a script-driven body (IRONFRAME mechs, Nov 2026): put each prop's model origin on its grip / mount base (re-pivot the SMDs before
compiling), then place it per body from the mesh, not from bounds guesses: palm = posed centroid of the hand bone (or the source rig's hand
centroid carried by the forearm group when the conversion merged them), shoulder units dropped onto a top-down height map of every pose.
Check clearance offline with voxel depth fields (body and prop filled, distance-transformed; penetration = 2 x max min(depth in body, depth
in prop) - 1 voxel) over idle / walk / aim poses: `projects/ironframe-cs2/tools/weapon_fit.py`. Bounds-based hard-points put AC hand guns
70 u off the real wrists.

## Checking stock CS2 assets offline

- `create/vpkdir.py` + `create/vtexread.py` index CS2's `pak01_dir.vpk`, pull files out of the chunks, list a `vmat_c`'s textures and decode `vtex_c` to PNG — used to
  preview Valve materials before choosing them and to export stock textures as non-animated copies. The `pak01_NNN.vpk` chunks (~100 MB each) are staged from
  the PC on demand.
- `create/s2/` (Node 22+, binary KV3 with LZ4/zstd): `prop_mesh.mjs <model.vmdl_c>` prints a stock prop's real bounds and materials (for placement),
  `agent_mesh.mjs` extracts an agent's skinned mesh for previews.
- Source 2 Viewer (CLI: Decompile & Export) turns stock `vmdl_c` models into editable vmdl + DMX, the starting point for weapons and player models.
