# Overhaul 6 plan (written 18 Dec 2026; work starts 19 Dec 13:31)

This plan answers skink52's Playtest 7 feedback on mv-1.2.1, given in chat on 18 Dec 2026. It was written with Claude.
Nothing in it is built yet. Each track below records the feedback it answers, then the work, then how the work is checked.
Mid-run rule: if new feedback arrives while this overhaul is running, ask skink52 whether to fold it in or queue it.

## Order and tracks

Tracks touch separate files where possible so 1-2 agents can run them in parallel, each with a tracker and a progress file
(memory: fix batches with progress files). World tracks (W) share `tools/mv_places.py` / `mv_khmer.py` / `mv_temple.py`, so they run
one at a time in the order given. Script tracks (S) share `src/`, so the same applies to them.

| # | Track | Files | Size |
|---|---|---|---|
| W1 | Backfaces and invisible faces (fix first; every later prop pass depends on it) | asset tools, mv_asset_check | M |
| W2 | Vis blockers + smaller foot area + cover (performance) | layout, mv_places, mv_khmer, check_world | L |
| W3 | Walls and temple: depth, stone, fit (spire fences, corner stones) | mv_khmer, mv_temple, mv_stock | L |
| W4 | Placement bugs: stumps in the bridge wall, lions facing walls, z-fighting, wall underside | mv_places, check_play | M |
| W5 | Waterfall rebuild (its own art pass) | new mv_waterfall.py, materials | M |
| W6 | Ground material sheen + grid tiling | terrain materials, mv_terrain | M |
| W7 | Spawn boxes per team, minimap + loading screen refresh | make_map/mv_entities, overview tools | S |
| S1 | Server plugin split (the plan's foundation for S2-S4) | new `plugin/MonsoonMode/` (CSS) | L |
| S2 | Weapon progression and score currency | plugin + src/20_players | L |
| S3 | Classes reworked; pilots up to 3 and steal enemy helicopters | src/20_players, 30_heli, 70_hud, plugin | L |
| S4 | Knife sparks heard/seen in the helicopter; skin crash compliance | src/30_heli, src/20_players | S |

The world tracks need a map compile (about 63 min, plus 7 min for the skybox); the script-only tracks don't.
Run one compile at the end, at a time skink52 sets. Ask before starting it.

## W1. Invisible faces (backfaces)

**Feedback:** stones on corners and a boat in the river show invisible faces: "props having invisible faces showing ... needs to
be addressed."

**Cause to check first:** single-sided meshes seen from behind. Likely sources:
- GMod/converted props with open backs, such as the boat;
- hr_aztec stock pieces that are meant to sit against a wall but were placed free-standing or rotated past the angle they were
  modelled for (the corner stones).

**Work:**
1. Find every placed model with open edges or single-sided shells. Extend `mv_asset_check.py` with a mesh-open-edge count per
   model, then list each placed instance and the angles it can be seen from.
2. Fix each, in order of preference:
   - (a) for stock pieces, pick a closed variant from the kit (the hr_aztec family has closed versions of most blocks);
   - (b) re-place it so the open side faces a wall or the ground;
   - (c) for our own or converted models, add back faces or caps with the existing mdl2cs2 or build_prop path;
   - (d) as a last resort, a double-sided material (`F_RENDER_BACKFACES`). This costs fill rate, so use it only on small props.
3. Find the boat by its model in the river placement list and fix it with (c).

**Check:**
- A new check_world rule: no placed prop has an open face visible from the walkable area (ray samples from nav points).
- GPU renders of each fixed prop, from the back.

## W2. Performance: vis blockers, a smaller play area, cover

**Feedback:**
- "performance is still lacking": use large boulders and more stone walls to interrupt vis.
- Shrink the foot-playable area, preferably with rubble and destroyed walls rather than by moving the outer wall in.
- "a distinct lack of cover ... particularly in the open sections, so sniper will probably be op."

These three are one job: the same rubble, broken walls and boulders block sightlines (vis and the sniper) and give cover.

**Work:**
1. **Measure first.** Re-run the 1080p drawn-triangle grid from mv-1.2.1 (6.90 M average and 7.60 M max with LODs; 4.61 M average
   with the wall-occlusion proxy). Then list the 20 grid cells with the most triangles, with what each one sees.
   - Target: average ≤ 3.5 M and max ≤ 4.5 M with the proxy.
2. **Long-sightline breakers.** For each open lane longer than about 1,500 u, from the existing `check_play` sightline data, place
   one or two of these:
   - stock hr_aztec ruined wall sections (`models/props/de_aztec/hr_aztec/`: broken walls, collapsed pillars, rubble heaps);
   - large karst boulders: our karst mesh, scaled; it is already LOD'd.
   Each must be at least 256 u tall, so it blocks the visibility system (vis) and a helicopter-eye view at low altitude.
3. **Smaller play area.** Pull the foot boundary in by 10-15% at the corners and edges, using rubble fields and collapsed walls
   (player clips sit behind them, not on them, so they read as terrain). Move the freed ground into the 3D skybox or the moat
   band. Keep the helicopter area (AIR_HARD 600) as it is.
4. **Cover pass.** Each open section (flag surrounds, paddies, the river banks) gets a cover rule: from any point, cover of at
   least 48 u is within 256 u, the cover is stone (low walls, fallen columns, rubble) and it is spaced for movement.
   - Add `check_play` check 13: the largest cover-free radius per zone.
   - Add a sniper-lane check: the number of lanes longer than 2,500 u per spawn exit, with a target per zone.
5. Feed the new blockers into the wall-occlusion proxy and the nav. Nav was 21,733 areas in the compile; the target remains
   15,000. The smaller area should help.

**Check:**
- check_world budget and grid before and after.
- check_play 6/7/12/13.
- hull_fit --strict.
- GPU renders of three open sections, before and after.

## W3. Walls and temple: depth, stone, fit

**Feedback:**
- "temple and walls are good but they are quite blocky at times."
- Corner stones show backfaces (W1).
- Spire fences float where they don't fit.
- "lean into using stones and making walls have depth like on shoots and ancient."

**Work:**
1. **Study the reference.** Take 6-8 wall faces from ar_shoots and de_ancient (vmaps as decompiled in
   `docs/OVERHAUL_5_STOCK.md`). Write down how they build depth:
   - a base course;
   - setbacks and recesses;
   - pilasters every N u;
   - broken top courses;
   - rubble at the foot;
   - vines or roots.
   Turn that into a small grammar in `mv_khmer.py`:
   - a wall = base + body modules with ±8-24 u depth changes + cap;
   - every Nth module is a buttress or recess;
   - the cap varies: whole, broken or missing;
   - a rubble skirt at the foot.
2. **Spire fences.** Fit each fence ring to the spire's measured top outline: sample the model bounds, or ray-cast the
   compiled collision. Choose segment lengths that divide the perimeter, and drop segments that would overhang.
   - New check: every fence segment has support under at least 80% of its footprint.
3. **Corner stones.** Replace them with closed corner pieces, or mitre two pieces (W1).
4. Temple D keeps its plan; break up its blocky faces with the same grammar.

**Check:**
- A new check_world support check (floating parts).
- GPU renders at eye height: the walls along the bridge, the C walkway, and temple D.

**Study result (W3, 20 Dec 2026; measured, `out/ov6/w3/ref/`).** Every stone triangle of the two maps' world nodes (ar_shoots 2.98 M,
de_ancient 6.89 M; scene objects and baked aggregates), the 8 longest vertical faces picked (4 + 4: ar_shoots x 1472 / 1024, y 640 /
1664; de_ancient x -192 / -672, y 992 / -880), each turned into a depth map (how far the visible stone stands proud of the face's main
plane, 4-u grid; `ref_depth_maps.png`). What builds the depth:
- **base course:** a plinth 5-6 u proud on the plain faces (ar_shoots x 1472 / 1024, de_ancient x -672); stair-rock or rubble slopes
  instead where a face meets a court (up to 112 u out);
- **modules:** about 116 u wide (median on both maps' plain faces), piers / pilasters 16-24 u wide standing 8-16 u proud, broad
  projections 112-240 u wide (towers, gopura fronts);
- **recesses:** panels set 8-24 u back, 3-74 % of a face (galleries and blind panels the most);
- **top:** a band 8-32 u proud (cornice or frieze) running unbroken over the piers; on the ruined faces the top ranges 112-444 u;
- **foot:** rubble, stair rock and fallen courses on 2-26 % of the foot band; roots and vines on the upper courses.
The grammar in `tools/mv_khmer.py` ("W3: the wall grammar") follows it; temple D's faces take a proud-only form of it (`mv_temple.face_depth`).

**Review fix pass (W3, 20 Dec 2026).** An adversarial review found: temple D's C3 plinth built twice (coplanar duplicates; fixed:
2,408 duplicated world triangles -> 116); check 12 loosened until it passed the very friezes skink52 reported (fixed: a frieze is judged
on each end fifth as well, and never held up by another copy of its own model or by another ornament piece: the pre-W3 map now fails
39 of 499, 10 of the 12 prasat friezes among them; the W3 map 1 of 442); the depth not reading at eye height (the views by the bridge are
mostly gopura and water-gate bodies, which were plain boxes: they now carry blind panels over the passage ornament; the wall modules run
up to the thin course, 80 u under the coping, was 160; piers 24 u wide on the 116-u module; broken tops 64-144 u deep; missing caps on the
ring; fallen stones along the other bays' feet; temple D's outer panels 12-16 u proud). Spire fences stay world-mesh antefix rings
(fit by construction, plain): to be judged at the playtest.

## W4. Placement bugs

1. **Tree stumps inside the large wall around the bridge.** The scatter is not excluded from the wall footprints. Fix: exclude
   the wall footprints, plus a 32 u margin, from every scatter layer. Add a check that no scatter instance's bounds overlap a wall
   or temple footprint.
2. **Lions that make no sense** (four between the temple and the bridge stare into a wall). Lions go only at:
   - stair feet;
   - gate pairs;
   - terrace edges, facing an approach.
   Each must have at least 512 u of clear view in front, ray-checked. Mirror pairs: guardian_statue on the left,
   guardian_statue_l on the right. Remove the rest.
3. **Z-fighting in several areas.** Find coplanar overlaps:
   - two meshes or props whose faces share a plane within 0.5 u and overlap in area;
   - decals and overlays on uneven ground;
   - terrain patches against path or road meshes.
   Add a check_world z-fight scan. Fix by offsetting 1-2 u or removing the duplicate face. Ask skink52 for screenshots or
   positions if the scan finds nothing.
4. **No texture on the underside of the wall on the walkway between C and the bridge.** The wall mesh has no bottom face, or it
   has a nodraw or tools material. Give it a stone material, and check all wall undersides that can be seen from below.

**Check:** check_play / check_world clean; GPU renders of each named spot.

**Result (20 Dec 2026, world agent; generated + checked, not compiled):** checks 13-16 in `tools/mv_placecheck.py` (check_world). Stumps: no stump model
is placed; scatter cores in stone (158) -> 0 by a stone footprint mask in mv_places (32 u margin for scatter, core-only for the walls'
own dressing, a sweep after the cover). Lions: 6, three mirrored pairs (C3 north gate, B court north and south gates), each with 512 u
ray-checked clear view and a view corridor; the four that faced walls are gone, the C3 east and B court west sites failed the rules.
Undersides: every nodraw down face over the ground now takes the mesh's stone (3,075 visible -> 0, incl. the court_n soffit over the C
walkway). Z-fight: 394 coplanar pairs -> 261 (French bunker floor lifted, three props' decal cards lifted and rebuilt, internal faces
moved 0.75 u); the rest are across meshes (wall corners, bay ends at a mesh's extent, C2 gallery soffits) and stay listed by check 15
(moving those opened see-through slits between bays in pass 2: check 15b now guards that). Renders `out/ov6/w4/renders/`.
If skink52 saw z-fighting somewhere else, screenshots or positions would let check 15 be pointed at it.

**Review fix pass (20 Dec 2026, world agent; generated + checked, not compiled):** check 15's exposure test now also asks whether the point
just in front of an overlap lies inside a closed world mesh (winding number); 142 of the 261 were inside abutting bays, corner towers or a
pier. `mv_places.World.unfight` now moves a wholly covered face back even across meshes and moves every other overlapping face 0.75 u *out*
over the other one (a solid that only grows cannot open a slit; a moved face is re-tested at its new plane). quoin_03 sits 1.1 u into the
tower faces, the ammo-point conexes no longer overlap, psp_pad's H is 1.0 u over the planks. Check 13 and the generator test a plant at its
bounds centre too; plants placed before a lion pair leave its view corridor. Result: z-fight 253k u2 (261 pairs) -> 2.9k u2 (48 slivers,
the largest 562 u2 at the W5 waterfall rocks), 15b / 16 still 0, check_play clean. Water-gate soffit renders: `out/ov6/w4fix/renders/`.

## W5. Waterfall (needs an art eye)

**Feedback:** the small waterfall doesn't make a waterfall: the texture scrolls the wrong way, it is only a few units wide, and it
doesn't reach from the top water surface to the bottom one. "It needs to look nice."

**Work:** new `tools/mv_waterfall.py`:
1. Measure the lip edge of the top water mesh and the surface of the bottom pool. The fall sheet spans the full lip width, from
   the lip to the pool. Shape it with a slight outward curve, plus 2-3 layered sheets (a dense core and a thin mist veil) at
   different scroll speeds.
2. **Material.** UV V runs down the fall, and the scroll is positive down. Use a translucent water-fall texture (stock CS2
   water-fall materials first: search `materials/` in the base vpk for waterfall or cascade; otherwise a generated one) with
   additive foam.
3. **Foam and mist at the foot.**
   - a ring of foam decal or mesh where the fall meets the pool;
   - a mist particle (stock `particles/` waterfall mist, if present);
   - a soundscape point with a waterfall loop (stock first).
4. **Lip.** Wet rocks along the edge, with stock hr_aztec stones half-sunk.

**Check:** GPU renders from 3 angles, sent to skink52 before the compile.


**Note added 20 Dec (from the 19 Dec shared-files handoff, applied and deleted 21 Dec: see the tracker's "End checks" row):** command-line builds ship **no baked cubemaps** (0 of 90
addon map VPKs on the PC; cs2-gotchas "Vis and compile"), so water and wet-surface reflections are not coming from a baked cubemap.
Judge the fall and pool materials with that in mind, and don't rely on env_cubemap reflections. After skink52's compile,
`C:\source1\cs2mapping\tools\compiledcheck.py` can check the VPK against the vmap.

**Built 20 Dec (world agent; generated and unit tested, NOT compiled, not seen in game):** `tools/mv_waterfall.py`. Three sheets
(back / core / veil) over the full lip width (392 u for the core, 8 u into each curb), from under the lip water to 6 u under the pool, on a
ballistic arc (110 u/s off the lip, 800 gravity: 65 u out at the pool) with a plan bow; edge strips fade the sides. Each sheet is two meshes
(front and back faces: the shelf walkway is behind it). Materials are ours (`materials/mv/water/mv_fall_*`, unlit translucent, nonsolid)
from Valve's decompiled de_aztec cascade picture: the stock material was tried first, but its UV contract is one faded 256-px stream per
U unit with a second texture fading over one model's length, which on this lip either stretches 14 x or leaves gaps between streams.
V runs down the fall in proportion to the flight time, scroll `frac(float2(0, -r) * time())` (Valve's sign; their cascade's V also runs
down), so the picture moves down and speeds up as it falls. Foam ring mesh on the pool, stock `waterfall_base` x 5 and `rain_mist` x 2,
`mv.amb.waterfall` (Valve's looping swamp_waterfall) at the foot, 11 stock wet river rocks on the lip and at the foot. Renders:
`out/ov6/renders/w5_waterfall_{front,behind,aerial,lip,scroll}.png`. The 10 vmats must compile in the next assets step.
**For the next generation (W6):** the live map is W5 pass 1. Two pre-W5 lip defects are fixed in code only: the lip's water now starts on
the upper river's slanted end line (pass 1 still has a hole in the water up to 14 u wide over the lip's north half and 3 u of water over
water at the south curb), and the curbs no longer share faces with the slab (check_world 15: 562 u2 at x -5630). After W6 regenerates,
`python tools/mv_waterfall.py check <vmap>` must be clean (it checks the seam and the slab / curb faces) and check_world 15 should lose
those two pairs. (Squaring the river's end instead, W5 pass 2, carried the river over the steep north bank: check_play 6 failed.)

**W5 review fix pass (20 Dec, world agent; generated and checked, NOT compiled, not seen in game):** the map was regenerated once from
W5 pass 1 with the lip fixes (W5-R1): `mv_waterfall.py check <vmap>` is clean (seam hole 0 / overlap 0, was 14 / 3), check_play clean
(14 checks; check 6, which failed in pass 2, has 0 under water), check_world 15 lost both waterfall pairs (46 -> 44, none at the fall).
`out/entities.json`, `layout.json` and `world_sites.json` now come from the live map (W5-R2; they had been the discarded pass 2's).
Foam ring now **additive** as planned (W5-R4: `F_BLEND_MODE 4`, mask premultiplied into `mv_fall_foam_add.png`; the sheets stay
translucent); its last dry vertex is gone (W5-R3, 0 of 312). Lip rocks sunk further (tops 3.5-6.5 u over the lip water, the two tall
ones smaller so they stay out of the shelf's headroom; W5-R5). Still open (W5-R5): how the unlit sheets, the stock particles and the sound
falloff look and sound in CS2 needs the compile and skink52's eye. Renders: `out/ov6/w5fix/renders/`.

## W6. Ground materials: sheen and visible grid

**Feedback:** ground textures shine more than expected, and the grid squares show in textures all over the map.

**Work:**
1. **Sheen.** For each terrain and ground vmat, check roughness (a missing or too-low roughness map, or the metalness default) and
   the specular strength. Set wet mud to about 0.6 roughness and dry ground to 0.85-0.95.
2. **Grid.**
   - Either the textures tile visibly (one texture per square with no variation), or the terrain mesh's UVs reset per grid
     square, leaving seams.
   - Fix: continuous world-space UVs on the terrain, plus a large-scale detail and macro variation layer. Use a blend that
     breaks up the repeats (two scales mixed by a noise mask), and remove the per-square UV resets.
   - Also check that the lightmap resolution isn't showing as squares.

**Check:** GPU renders at a low angle across a paddy and a path, before and after.


**Note added 20 Dec:** no baked cubemaps in command-line builds (see the W5 note), so part of the "sheen" may be the fallback
reflection, not only roughness: check what a missing cubemap does to specular on these materials before tuning roughness alone.

**Built 20 Dec (world agent; generated, unit tested and checked, NOT compiled, not seen in game).** Causes found, from the live map and
from Valve's shader decompiled (csgo_environment_blend, vulkan PS / VS, Source2Viewer-CLI `--shader_combo`):
- **Sheen.** The blend's `VertexPaintBlendParams` are x = layer 2, y = layer 3, **z = the wetness amount** (the wet / puddle branch only
  runs where z > 0; roughness = mix(texture, `g_fPuddleRoughness`, wet)), w = blend softness. Every generated ground vertex (terrain,
  karst, rock shapes, the tunnel-mouth ground) had z = 0.35, so the whole map was about 13 % of the way to the puddle roughness 0.14:
  area-weighted ground roughness 0.73 (all of it under 0.80). Now z is painted only where the ground is wet (`mv_terrain.wet_z`: the river
  banks up to 300 u past the bank line and under 70 u over the water, gullies, the oxbow, the moat banks, the waterfall's spray, the paddy
  floors 0.85; raised dikes and banks dry), broken up by a two-scale noise; dry texture roughness raised (`mv_ground`: mud 0.80 -> 0.88,
  grass 0.86 -> 0.90, rock 0.74 -> 0.85, moss 0.89 -> 0.91), wetness strength 0.5 toward puddle roughness 0.30. Simulated from the paint
  and the textures (`out/ov6/w6/rough_est.py`): ground mean 0.73 -> 0.86, 82 % of the ground area in 0.85-0.95, wet ground (z >= 0.6,
  the paddy floors and the wettest banks) 0.60, z 0.3-0.6 0.68; wet area 23 % (was 100 %). No metalness anywhere (layers 1-3 off).
  Missing cubemap: the renders light the speculars with a flat grey stand-in environment. (Corrected in the fix pass below: a uniform
  fallback cube adds about 20 % of the dark mud's diffuse at roughness 0.85-0.9, not "a few per cent"; it is a flat lift, not a glint.)
- **Grid.** The terrain stored one flat normal per face (cs2-gotchas "the stored normals are what renders"): 50.7 % of the terrain's
  face corners broke from their neighbours by more than 1 deg, so every 16-128-u cell shaded as its own square (and its own specular
  square, which the sheen made obvious). `mv_terrain.build_terrain` now makes two passes: the area-weighted normal of every quad that
  meets at a point, summed across tiles (86,579 points; quads steeper than 63 deg keep their own normal, a crease), then the tiles are
  written with those normals (`restream_ground`): 0.27 % of corners still break > 1 deg (steep creases, the tunnel-mouth patches' edges).
  UVs: 655 steep terrain faces had switched to an x or y projection (a cut in the texture round each); now every ground face is on
  the continuous world top projection (u = x / 256, v = -y / 256): 0 texcoord jumps at shared points (was 2.7 % of corners). The
  texture repeat (256 u, aligned with the 512-u tiles) is broken up in the material: grass at 1.21 x scale and 31 deg, a third layer
  (the mud again at 0.57 x and -37 deg) painted in y by a 380-u noise mask over the mud (two scales of mud mixed by a noise mask), and
  a macro colour overlay (`TextureSharedColorOverlay`, `mv_ground_macro.png`, periodic noise, 1 / 16 scale = one repeat per 4096 u,
  23 deg, +-9 % at 2 sigma) on every layer of both blends. The tunnel-mouth ground patches got smoothed normals and the same UVs.
- **Lightmap squares.** Read from the mv-1.2.1 VPK's `debug_chart_color` (2048 x 2048): each 512-u terrain tile charts as one block,
  typically 31 x 31 luxels (about 16 u per luxel), in an atlas of 119,770 charts that is 93 % full (most charts are small prop pieces).
  The flat normals did not split the tiles into per-cell charts, so the cell grid was a shading fault, not a lightmap one; the 512-u tile
  seams are chart edges (vrad3 welds seams; with shared normals and positions they can now weld). Not changed: a finer ground needs a
  bigger atlas (`lightmapMaxResolution`, a compile setting) or fewer prop charts; judge in game whether 16-u luxels show.
- **Map generated once** (1,378 s, 7,276 entities, same as W5 fix). `mv_waterfall check` clean, check_mesh 0 bad (3,953), check_play
  CLEAN (14 checks, the same 5 warnings as W5 fix), check_world unchanged from W5 fix (11: 2 models, 12: 1, 15: 44 pairs: earlier
  tracks), mv_asset_check 0 missing. Renders (GPU, moderngl, ground meshes only with their stored normals / UVs / paint and each map's
  own ground vmat): `out/ov6/w6/renders/w6_{paddy,paddy_side,path,path_back,bank}_{before,after,compare}.png`.
- **Open:** the two ground vmats, the third layer, the overlay and the macro texture must compile in the next assets step; the 3D skybox's
  karst still has z = 0.35 (make_sky.py now writes 0; the skybox was not regenerated in W6: its rock reads a little wetter until it is);
  the karst towers keep their flat facets (rock, not ground; left as they were). In game: whether the wet bands read as ~0.6 and whether
  the third layer / overlay hide the repeat (`mat_` visualisation not available offline).

**W6 review fix pass, 20 Dec (world agent; generated, unit tested, simulated and checked, NOT compiled, not seen in game).** Map generated
once more (1,120 s, 7,276 entities, 3,953 meshes; live = `out/mg_monsoon_w6fix.vmap`; layout / entities / world_sites jsons byte-identical).
- **R1 (important), the single-layer wet ground.** Confirmed: Valve's `hr_ancient_ground_paver_01_wet` (28 faces, 1.56 M u2, all walkable:
  temple courts, causeway decks), `dirt_02_wet` (36,598 faces, 2.23 M u2, 130k walkable: berms, wedge decks, gallery spoil) and `mud_03_wet`
  (11,595 faces, 538k u2, 464k walkable: gallery floors) are csgo_environment with F_WETNESS 1 (strength 1.0 toward puddle roughness 0.02)
  and dry roughness means 0.49 / 0.81 / 0.49. `mv_ground` now writes our copies (`mv_ground.SINGLE`, decompiled from pak01):
  `mv_ground_paver_01` 0.85 and `mv_ground_dirt_02` 0.88 with F_WETNESS 0 (unpainted world meshes: any wetness would lie evenly over
  them), `mv_ground_mud_03` 0.88 with the terrain's wetness block (0.5 toward 0.30: at most about 0.59, the plan's wet mud; its normal /
  height / AO / roughness are the blend's `mv_mud_*` files). mv_places (DIRT / MUD), mv_temple and mv_khmer (PAVER) take them through
  `mv_terrain.ground_mat` (MV_VALVE_GROUND=1 forces Valve's); mv_placecheck's stone keys know the new paver. Census on the new map
  (`out/ov6/w6fix/mat_census_after.json`): same faces and areas, roughness 0.847 / 0.880 / 0.879. Props that use `stock.py` 'mud'
  (Valve's mud_03_wet on models) are unchanged.
- **R2, stretch on steep faces.** The 122 crease faces steeper than STEEP_NZ (63 deg; the reviewer's nz < 0.45 count) go back to vmesh's
  side axis: they keep their own flat normal, so the texture cut lies on a shading edge that is there anyway. Faces up to 63 deg stay on
  the continuous top projection: up to 2.2 x stretch (was 3.1 x), 5 % of the ground area over 1.4 x (the trade-off for no seams). Probe
  (mud / grass meshes): texcoord jumps 0 -> 0.158 % of corners (all at those creases), normal breaks unchanged (0.17 % > 1 deg). Render of
  the steepest play-area wall (north bank, x 2,700): `out/ov6/w6fix/renders/w6_wall_compare.png` (vertical smears gone).
- **R3, tunnel-mouth patches.** The patch paint now adds the terrain's raised-ground dryness (`mv_terrain.dry_of`: grass +0.65 x dry,
  tint +0.06 x dry, `wet_z(dry=)`), and its normals take the terrain's shared normal at every point a terrain vertex sits on
  (`mv_terrain.shared_normal`; the rest keep smooth 60). Seam probe across meshes (`out/ov6/w6fix/seam_probe.py`, 368 patch / terrain
  points): normal break > 1 deg 42.4 % (max 31 deg) -> 0; paint step max 0.995 -> 0.384, points stepping > 0.05 4.1 % -> 3.0 % (the rest is
  the patch's own mud fade toward the cut, by design).
- **R4, T-junctions.** Confirmed: a fine tile's in-between vertices on a coarser neighbour's edge carried one-sided normals and their own
  paint. `build_terrain` now gives them the coarse edge's interpolation (`edge_lerp`, 1,724 points map-wide). Unit test
  (`out/ov6/w6fix/test_w6fix.py`, 9 tiles of 32 / 64 / 128): normal vs the coarse edge 8.25 deg -> 0.0000, paint 0.126 -> 0. The same
  probe found the tiles' shared corner vertices at resolution changes painted from different slope steps (64 points, grass weight step up
  to 0.78, pre-W6): `paint(cell=)` / `edge_cells` fix it in code (unit test 0.0136 -> 0), **not in the live map** (next generation).
- **R5.** `mv_asset_check` lists `COMPILED MATERIAL OLDER THAN SOURCE` (vmat_c older than its vmat or any texture it names in out/addon):
  on this map 32 materials, both ground blends among them; the three new ground vmats are `NOT COMPILED`. 0 missing.
- **R6, missing cubemap.** Bounded analytically (`out/ov6/w6fix/env_spec.py`, Karis' env BRDF): a UNIFORM fallback cube of any brightness
  adds E x (F0 A + B) against E x albedo, so its share depends only on roughness, view angle and albedo, not on the cube. For the dark mud
  (linear albedo 0.10) at view n.v 1.0 / 0.5 / 0.2: roughness 0.88 0.20 / 0.22 / 0.22 of the diffuse, a flat lift with a 75-deg lobe;
  wet mud 0.60: 0.29 / 0.45 / 0.95; Valve's dry paver / mud 0.49: 0.32 / 0.53 / 1.70 (a grazing sheen); the old puddle 0.02: up to 5.8 x,
  a mirror. So a fallback cube cannot make the new dry ground glint, but it does lift dark ground about 20 %; a NON-uniform cube (bright
  sky band) would show as a 75-deg-wide smear on dry ground, sharper only on the wet bands. Renders bracketing the cube (black / grey / sky
  1.1-1.35): `out/ov6/w6fix/renders/w6_paddy_env_bracket.png`. Which cube CS2 falls back to is still for the in-game look.
- **R7.** Right: `materials/models/mv/stock/mv_mud.vmat` did not change in W6 (only the roughness png it names did).
- Checks on the new map: check_mesh 0 bad (3,953); `mv_waterfall check` clean; check_world identical to W6 (11: 2 models, 12: 1,
  15: 44 pairs, 13 scatter in stone 0); check_play: see the tracker row.

## W7. Spawns, minimap, loading screen

1. **Load area.** Two separate boxes, one per team. Each has its own sealed room and spawn points, and no line of fire between
   them: separate brushes with a wall between. Every info_player_* moves into its team's box. Add a check that no T spawn can see
   a CT spawn.
2. **Minimap (overview).** Regenerate it from the current layout: walls, temple D, the smaller area. Use the existing overview
   tool (find it in `tools/`, or the cs2mapping `create/` overview tool), and update the radar text file's pos_x / pos_y / scale.
3. **Loading screen.** Regenerate the loading-screen images: an overview plus 2-3 GPU renders of the new walls, temple and
   waterfall.

**Check:** compare the overview to the topdown render. Report the spawn-visibility check result.

**Done (world agent, 20 Dec 2026; generated + checked, NOT compiled, not seen in game).** Progress: `out/ov6/progress_world.md` (W7 lines).
- *Spawn boxes:* `tools/mv_lobby.py` (geometry + `check`) and `make_map.lobby()`: two closed inward rooms under the map (T y -896..-64,
  CT 64..896; 1,536 x 832 x 352 each), a closed wood separator block in the 128-u gap (8 u off both walls), per room its own banner
  (side named, the S2 / S3 lobby keys), lights, probe volume, nav seed and 17 dressing props (US TOC / PAVN store), the 32 spawns of
  its side in an 8 x 4 grid facing the banner; team intro / end-of-match / team-select split between the rooms. Found on the way: the
  single-room banner had always faced the wall (wound for the outside; the room saw its nodraw back plate): fixed.
  **Spawn-visibility check** (`mv_lobby.py check`, also check_world 4b): every T x CT pair at feet / chest / eye / head heights,
  16,384 segments, **0 clear** (the pre-W7 map: 16,384 of 16,384 clear); each room sealed (2 x 2,048 rays, 0 escape); 64 spawn hulls
  clear; 34 dressing props in their rooms, none missing or overlapping. Map generated twice (pass 2 only fixed a dressing model path;
  outside the lobby the two passes are identical): check_mesh 0 bad; check_world as W6 fix (11 / 12 / 15 earlier-track items) + 4b
  clean; check_play clean (14), same warnings.
- *Minimap:* `make_radar.py` now reads the generated map (`use_world`, `--vmap`): the real ring wall, B court, gopuras, temple D,
  bridge, buildings, sandbags and rubble from a GPU top-down raster (shaded, outlined, shadows by height), one crown per placed tree,
  the moat painted from the map's water, the foot area bright / the freed band dimmer / beyond the ring dark with the FOOT line
  dashed, helicopters left off. Flags are drawn where the map puts them: the layout points were 10.2 px (C) and 11.5 px (E) off the
  flag entities. pos_x / pos_y / scale stay -6400 / 6400 / 12.50: `fit_square()` checks that the ring, the foot area and the
  helicopter box (AIR_X 6400) need the whole square and the script's grid (BOARD.EXT 6400, gridRef / !pos) is cut from it.
  **Overview vs top-down render** (`make_radar.py --compare`: textured GPU ortho render of the map, `out/ov6/w7/radar/radar_vs_top.png`):
  edge phase correlation shift 0 / 0 px; flag error 0 px at all five (before: 0 / 4.0 / 10.2 / 0 / 11.5); the layout-painted river /
  marsh lies 85 % on map water (the rest is the bank band), map water outside the layout's fields (the moat) painted from the map.
- *Loading screen:* `tools/mv_shots.py` (new textured GPU renderer: world meshes with their own UVs and Valve / own textures,
  W6-style ground blend, water, waterfall sheets, props from LOD0 SMD or Source2Viewer glb with alpha-tested foliage, 4096 shadow map,
  haze, ACES): the walls (B court + south gopura), temple D from the south, the falls. `render_board.py`: 8 slides (round, overview
  of the map as built, walls, classes, temple, flying, falls, the ground); the classes slide rewritten for S2 / S3 from src/ (the old
  one printed M16A1 / ASSAULT / RTO / ANTI-TANK and its facts() check failed); `mv_hud.py SLIDES = 8`, HUD rebuilt, css check OK.
- Open: the script build (BUILD step 8) bakes `out/hud.json`, which mv_hud.py rewrote: rebuild it in the integration pass. Compile
  the new banner and dressing materials / models with the map. Nobody has looked at the rooms in Hammer or in game.

**W7 review fix pass (world agent, 20 Dec 2026; generated + checked + GPU renders, NOT compiled, not seen in game).** Findings W7-R1..R7:
- R1 slide 7's aid box still promised "one free on capture" (overhaul 4 turned the gift off): `render_board.facts()` now reads
  CONFIG.AID CAPTURE / DEPLOY from src/ and the box says "a medi-shot every 60 s at a flag you hold; every soldier also deploys with one".
- R2 the falls shot looked through the west water gate into a blank horizon, and a flat mossy slab lay in the pool: `mv_shots.py`
  draws the 3D skybox (scaled 16 round the sky_camera, the part inside the main square dropped) behind outdoor shots, as CS2 does; the
  two pool boulders (`mv_places.waterfall`, 5 and 6) stood on the deep bed (one 11 u over the water as a slab, one under it): pool
  boulders now break the surface by 24 / 28 u, rounder and bare rock with a moss crown.
- R3 the briefing rooms were one material on walls and ceiling and nobody had seen them: `mv_lobby.trim()` (plank wainscot 112 u
  with a cap rail and skirting, five ceiling beams across the short span with posts, wall plates, a timber frame round the banner;
  backs 2 u into the wall, no coplanar faces), plaster walls, 4 lights at 0.55 x the old lumens between the beams. The lobby check
  fails a dressing prop sunk into the finish; `check --add-trim` simulated it on the W7 map first. GPU renders of both rooms:
  `mv_shots.py` `lobby_ct` / `lobby_t` (point lights, no shadows), `out/shots/shot_lobby_{ct,t}.png`.
- R4 the printed-map slides (round, classes, flying, the board, the Workshop key art) drew pre-overhaul stand-ins (square temple, no
  ring, no courts): `make_radar.render_topo` inks the generated map's own structures (`topo_ink`) when a map is loaded. The reviewer's
  "paddies north of the river" is the second paddy field (PADDY2), which the radar shows too: both read the same layout fields.
- R5 the W7 progress lines and tracker time were later than the file times: re-timed (old times kept in brackets).
- R6 (correct, no change) the rewritten out/hud.json equals the HUDDATA already in the built script: the integration pass need not
  rebuild the script for W7. R7 (holds, no change) the decisive alignment number is the 0-px flag error through the overview txt; the
  edge correlation peak (0.10) and river IoU (0.23) are weak because the radar and the render are drawn differently.
- Map generated once (out/mg_monsoon_w7review.vmap, 1,048 s, 7,314 entities, user edits 0): lobby check CLEAN (16,384 segments 0
  clear, seal rays 0 escape, 64 hulls 0 bad, 34 props 0 missing / overlapping / in the finish); check_mesh 0 bad (4,027); check_play
  clean (14, 356 s, same 5 warnings); check_world as W7 (11: 1 model (was 2), 12: 1, 15: 44 pairs) + 4b clean. Radar unchanged
  (the lobby and the ground blends are not on it). Slides, board and Workshop art re-rendered; css check passes for 8 slides.

## S1. Server plugin (CounterStrikeSharp): moving logic off the map script

**Feedback:** "lean into server plugin use as well ... doing it all in map script may make think times crazy long."

**Design:**
- A `MonsoonMode` CSS plugin, with the folder in this project, takes the persistent, per-player and economy state:
  - score and currency;
  - weapon unlocks;
  - class slots and limits;
  - the pilot slots;
  - ammo crates;
  - the skin rule (S4).
- The map script keeps per-tick world logic: helicopters, artillery, flags, AI, HUD drawing.
- The bridge between them:
  - The script calls `SendToServerConsole`/`ServerCommand` with `mv_evt <kind> <slot> <args>`, which the plugin registers.
  - The plugin answers through a `point_servercommand` or a logic entity input the script listens to (`EntFireAtName`), or with
    convars the script reads.
  - First, research which channel the CS2 point_script API can actually read. See `docs/SCRIPT.md`, the cs2-gotchas, and
    slime-mg-gm's existing plugin and script bridge (read it before designing; it is skink52's existing pattern).
- Measure: the script's think time per tick before and after. The mock run has `stats` timing; add per-module timing.

**Rule:** mg_monsoon stays private use only. The plugin only needs to run on skink52's server or a local server.
Never deploy into an open tools game, and respect slime_server.lock.

## S2. Weapon progression and score currency

**Feedback:**
- Players start with weaker weapons: Galil (T) or FAMAS (CT); the sniper starts with the Scout (SSG 08).
- Score (kills, captures, assists etc.) unlocks the AK-47, M4A4 or M4A1-S, and the AWP.
- The kill-credit currency can also buy pilot.

**Design:**
- Currency = score points.
  - Proposed earn rates: kill 2, assist 1, flag capture 4, defend 2, helicopter kill 6, resupply given 1.
  - Shown as a small number in the HUD corner; replace the unclear "REQ".
- Unlocks for the round, each bought once with a key in the lobby or class menu:
  - Rifleman: AK-47 (T) or M4A4 / M4A1-S (CT; the player picks) at 10 points.
  - Sniper: AWP at 14 points.
  - Pilot seat: 12 points (S3).
- The unlock lasts the round and resets at map change.
- `docs/WEAPONS.md` and `sim_balance.mjs` get the new loadouts. Re-run the balance sims; the mixed set is open at T 65-78%.

## S3. Classes and pilots

**Feedback:**
- Make it clearer what the roles are, especially sniper and infantry.
- One of each class maximum is too few: allow up to 5 snipers.
- No need for anti-tank. It is unclear how assault, RTO and support differ.
- Support putting down ammo crates would be cool.
- Up to 3 pilots per side, as a reward for capturing or kills (score).
- Pilots can steal enemy helicopters.

**Design:**
- **Classes become four:**

  | Class | Kit | Limit |
  |---|---|---|
  | Infantry (rifle) | Galil or FAMAS, then the upgrade | none |
  | Sniper | SSG 08, then the AWP | 5 per side |
  | Support | an LMG (Negev or M249) | 4 per side |
  | Pilot | — | 3 per side |

  - Support puts down an ammo crate: a `prop_physics` crate placed in front of them, one alive at a time, a 45 s cooldown. It
    refills ammo for teammates in range and shows "+1" score per teammate resupplied.
  - Assault, RTO and AT merge into Infantry. Artillery stays usable by anyone (overhaul 4).
  - A pilot is earned: 12 points, or a flag capture, unlocks the pilot class until death or round end.
  - Class card: one line per class with its weapon and its one ability, shown in the class menu only. No HUD text in play
    (skink52: less HUD is better).
- **Pilot stealing:** a pilot pressing E on an empty enemy helicopter at a pad, or on one landed in the field, takes the pilot
  seat.
  - The helicopter changes team (its markings and skin swap if there is a per-team skin; otherwise keep them).
  - Its kill credits go to the thief's team.
  - Rules: the airframe must be empty of enemies, and the capture takes 3 s, cancelled by damage.
  - `mock_heli_sim` gets a steal case.
- Update `docs/DESIGN.md`, `docs/HUD.md` and the class limits in `src/00_config.js`.

## S4. Small script fixes

1. **Knife sparks.** You can see and hear the sparks from knifing while sitting in the helicopter: the seated pawn still swings
   its knife into the hull. Fix: strip or holster the weapon while seated (give the seat a "weapon_none" state, or block attack
   input), and restore it on exit. If the sound comes from the hidden, shrunken pawn, block MOUSE1 for seated non-gunners.
2. **Skin crash compliance (ClothCrashGuard).** Checked 18 Dec against `create/serverplugins/ClothCrashGuard/README.md`. Three
   problems:
   - `applySkin` (`src/20_players.js:419`) calls `pawn.SetModel` with **no alive check**.
   - The tick loop runs it every SKIN_EVERY ticks for each player. Whether dead pawns get there is unchecked.
   - The `!uniform` path (`src/90_main.js:647`) checks `alive`, but applySkin doesn't.

   Work:
   - (a) Run `python -I create/playermodels/clothcheck.py` on every model in `CONFIG.SKINS`, plus the pilot skins in the addon.
     Any model with cloth bones is at risk.
   - (b) Gate applySkin: if the pawn is not alive, or spawned less than 0.2 s ago, remember the wanted model and apply it later.
     This is the README's "SetModelSafe" rule. Re-apply the scale and tint after it.
   - (c) If S1's plugin takes over skins, fold the guard rule in (README "Building it into your own plugin"), or load
     ClothCrashGuard alongside.
   - (d) Rebuild risky skins with `PM_JIGGLE=0` where it's cheap.
   - (e) Add a mock test: a dead pawn gets no SetModel.

## Checks at the end (before the compile)

- api.py --strict, tscheck, mock 22+/PASS, mock_heli_sim, sim_balance.
- check_mesh, check_world (budget + new rules), check_play 1-13, hull_fit --strict, mv_mesh_audit --hulls, mv_asset_check,
  pit_jump_probe.
- A review workflow: one adversarial pass per track.
- Then commit and push: dogfight diff check, check_repo, check_links.
- Then ask skink52 for a compile time.

## Notes

- `tools/banyan_o.npy` is stray scratch: never commit it.
- Before regenerating vmaps, check for Hammer edits (deploy's "KEPT" hold), and use `--overwrite-map` only once the cause is
  known.
