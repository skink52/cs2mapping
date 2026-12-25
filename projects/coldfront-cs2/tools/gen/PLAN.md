# mg_coldfront map generator

AI-generated (Claude) for skink52, 23 Dec 2026. Three builders work on this at the same time: **ground.py**, **town.py**, **play.py + light.py**.
This page fixes what they share. Everything said to work here is checked offline; nothing has been compiled or seen in CS2.

```
python tools/gen/run_gen.py                       # grey map + 3D sky + checks -> D:/work/warfare3/gen
python tools/gen/run_gen.py --only town --out D:/work/warfare3/gen/town      # your pass alone, about 20 s, in a folder of your own
python test/gen/view.py D:/work/warfare3/gen/mg_coldfront.vmap               # pictures from the graphics card
python test/gen/test_shapes.py; python test/gen/test_planes.py
```

**State on 24 Dec 2026 (v9): the full map with our own models and materials, after the first review of its pictures.** The order of a full build with every command is `docs/BUILD.md`.

```
python tools/own_addon.py                                                                                   # first: the generator takes a machine of ours only from the stage
python -u tools/gen/run_gen.py --layout data/layout_blockout.json --look full --own --out D:/work/warfare3/gen/v9/out     # 2.4 GB, about 6 min on a free PC, 17 at idle priority
python tools/own_addon.py --gen D:/work/warfare3/gen/v9/out                                                  # again: the generator has written the house models
```

0 red with `--look full --own` (v9); `--look full` alone and the test for equal bytes were last run with v8. `--own` changes the picture, not the play: `C.solid`, clips and paths are the same functions.

## 1. Rules

1. One owner a file. `ctx.py`, `shapes.py`, `run_gen.py`, `checks.py` are shared: add a table row or a function, do not change what a call means. A changed meaning goes to all three builders first.
2. Read the design from `C.d` (the layout file). No coordinate of a place is typed into a module. A wrong place is mended in `data/layout_blockout.json`, then the raster remakes itself.
3. Write only through `C.mesh`, `C.block`, `C.ent`, `C.brush`, `C.prop`, `C.dyn`, `C.fx`, `C.snd`. They round corners, check shapes, set the stable node key and count.
4. What stops a man or a hull goes into `C.solid` (`C.block` does it). The checks and `world.json` (the script's stand-in world) know nothing else.
5. The run must end with a map every time. A bad shape is left out and listed (`C.bad`); a place that cannot be filled is `C.note('RED ...')`.
6. Same layout, same code, same bytes. Chance only from `C.rng('<pass>/<thing>')`; no loop over a set; every mesh has a key.
7. Class and key forms come from a map that ran: `lab/map/make_map.py`, `projects/monsoon-cs2/tools/make_map.py`, `mv_entities.py`, `mv_terrain.py`. `C.ent` stops on a key the FGD does not have.
8. Our models, textures and maps never go into the repo: `D:/work/warfare3/gen`.

## 2. Modules and passes

| Order | Module | plan(C) | build(C) |
|---|---|---|---|
| 1 | `ground.py` | pit hole | terrain with roads and rail bank, river, bridge, weir, turntable pit, far houses and woods |
| 2 | `town.py` | cellar rooms, stair wells -> `C.holes`, doors | 84 houses (62 closed, 22 open), gate rooms, roofs, walls, cover, rail cars, landmarks, trees, posts, edge of the map, cellar |
| 3 | `play.py` | spawns, racks, guns, parks, tank lanes, bot paths -> `C.reserve` | lobby, script names, models, pools, sounds, lamps, clips, fall zone, bot navigation |
| 4 | `light.py` | - | sky shell, sun, sky, fog, exposure, probes, lightmap space, vis hints; `build_sky(C)` = second file, after the first is written |
| 5 | `checks.py` | | `run(C, vmaps)` -> list of (name, ok, value, detail). New in v9: `parked` (a vehicle's box stays 8 u clear of walls and houses), `flicker` (two materials in one plane) |
| 6 | `run_gen.own_check` | | with `--own`: every model and material the finished vmaps name from `coldfront/` must lie in one of `own_addon.py`'s sources or in the map's own folder; the names go to `run.json` as `own` |

**With `--own` / `--look full`, added on 23 Dec**

| File | What it does |
|---|---|
| `town_own.py` | the house kit's shells instead of the plain bodies: one world mesh a house, dormer roofs as detail, all that stands proud as one trim model a house (72 models, 113 materials in `own/houses/out`). `town_house.py` still decides walls, floors, stairs, solids |
| `ground_own.py` | our ground and town materials (`own/ground/out`, `own.json`), put into `ctx.MATS` by `use(C)`; no `own.json` = stock table |
| `ground_dress.py` | tracks, tyre marks, oil, leaves as overlays cut out of the finished terrain; weeds as props. Runs after town, play and light |
| `ground_break.py` | shell holes (the road breaks off in slabs, the kerb and the line stop, earth inside) and the fords of the river |
| `town_yard.py` | shapes of cover: sandbag walls, heaps, clamps, timber stacks, field stones, huts, road blocks, excavator, barge, kennels. `town_cover.KIND` picks one by the words of the layout's note, **first match wins, whole words only**: 'bee' once caught 'beet' and thirteen things became crates |
| `town_rooms.py` | the inside of every place men can enter: lining of the walls, furniture, papers, the border on the mill's floor. After the houses, before the lamps. Checks each piece and that men still get everywhere; writes `rooms.json` |
| `room_sets.py` | which stock props, how they stand together, and what each room gets. New room = one function in `JOBS`; new piece = one line in `SETS` |
| `notices.py` | paints the papers on the walls on one picture -> `own/notices/out`. Run it once by hand; a new paper needs a cell in `CELL` |
| `planes.py` | no two materials in one plane: `part(d)` moves the smaller piece half a unit out before a file is written (`ctx.finish`), `fights(d)` is the check `flicker` |
| `light.py` blockers | closed boxes of `tools/visblocker` in the big closed houses, so the shells still hide what is behind them |
| `tools/make_radar.py` | radar picture, overview text and map icon from the finished map -> `own/ui` |
| `tools/own_addon.py` | collects our content from all sources, checks every name and picture, writes the compile list |

- All `plan` run first, in the order town, play, light, ground. In `plan` only `C.ground` is right; `C.surf`, `C.low`, `C.stand` follow the finished mesh once `ground.build` has set `C.T`.
- `shapes.py` = plain geometry (polygons, ribbons, walls with openings, roofs, stairs, sheets with exact holes). `ctx.py` = C and the tables.
- `run_gen` checks everything only in a full run; `--only` lists just the shapes the writer refused. `ground.build` always sets `C.T`; `C.quick` is True when the sheet itself is not written.
- New files are fine (`town_house.py`, `ground_road.py`): import them from your module, keep the two entry points.

## 3. The context C, one example each

```python
# height
z = C.ground(x, y)            # design height, numbers or arrays; no pits, floors, bridge
z = C.surf(x, y)              # the terrain mesh itself: stand things on this
lo, hi = C.low(poly)          # lowest / highest mesh height under a footprint: start 8-24 u under lo
z = C.stand(x, y)             # feet of a man: terrain or floor under his hull, at most 72 u over the ground (below=... for upper floors)

# who is there (plans in x, y; z0, z1 absolute)
C.solid(poly, z0, z1, 'N1')                       # kind='world' | 'detail' | 'clip'
C.floor(poly, z_or_function, 'N1 upper')          # walk surface that is not terrain
C.reserve(poly, 'deploy A')                       # in plan(): nobody dresses this place
why = C.may_dress(S.rect(at, (64, 40), yaw), h=60)      # None = free, else 'reserved: tank lane ...' / tag of a solid / 'hole' / 'outside'
tag = C.hit(x, y, z + 1, z + 73); tags = C.hits(poly, z0, z1, kinds=('world', 'detail'))

# writing
C.block(poly, z0, z1, 'plaster', 'world', 'town/N1/body', tag='N1', top='roof_flat')           # prism + solid
C.mesh(S.roof(p, z, 'gable', 138, 'tile'), 'world', 'town/N1/roof')                            # any shape (verts, faces, material keys)
C.mesh(S.sheet(X, Y, Z, matfn, C.holes, skip), 'world', 'ground/%d,%d' % t, closed=False, vnormal=C.T.normals)      # open sheet
C.prop('models/...vmdl', (x, y, z), yaw, 1.0, 'dress/A/milk3')                                 # prop_static, light from probes
C.dyn('cf_pole_a', 'pole', (x, y, z)); C.fx('cf_fx_boom_1', 'boom', at); C.snd('cf_snd_boom', 'cf.boom', at)
C.ent('light_environment', at, (38, 25, 0), 'cf_sun', copy=True, brightness='1.6')             # copy = the template's own entity as base
C.brush('trigger_hurt', P.box(lo, hi), name='cf_fall', damage='10000')                         # one shape or a list
r = C.rng('town/chimneys'); C.note('text for the end of the run')
```

- `C.R`: raster of `tools/layout_core.py`, 8 u, arrays `[row y, column x]`: `sheet` (= C.ground), `ground` (with the pit), `deck`, `water`, `road`, `tank_block`, `foot_block`, `tclear`, `inb`; `C.R.bz[i]` = floor height of house i; `C.R.items` = every item with its z; `C.R.windows` = upper windows.
- `C.core` = the module `layout_core` (`poly_of`, `line_dist`, `resample`, `obb`, `inside` for arrays). `C.shell` = sky box (-5632, -4608, -1100, 5632, 4608, 4300).
- `C.holes`: convex, counter-clockwise polygons cut exactly out of the terrain. Fill `C.holes` in `plan`.
- Materials by key: `ctx.MATS[key] = (stock path, units one picture covers, grey stand-in)`. Models by role: `ctx.MODELS[role] = (ours, stock)`. Particles: `ctx.FX`. Each path is looked up in the install's pak listing at the start; a wrong one ends the run at once.
- `--look grey` (default) puts four measure textures in, 40 u a cell. `--look full` uses the stock column. **The stock paths exist, but nobody has looked at them on a surface yet**: ground and town choose.

## 4. Names

| Thing | Form | Example |
|---|---|---|
| node key | `<part>/<layout id>/<piece>` | `town/B1/wall2`, `wall/f_b4/0`, `bridge/salt_bridge/deck`, `clip/edge/7`, `probe/N1` |
| entity | `docs/SCRIPT_PLAN.md` section 13, letter for letter | `cf_tank_w1_hull`, `cf_flagspawn_a_7`, `cf_snd3d_boom_2` |
| rack | `cf_rack_<layout id>`, `_t1`..`_t3` | `cf_rack_rack_bw`. `tools/export_layout.py` keeps the ids as they are, the script builds the name from them |
| lamp | `cf_<layout id>_amber`, `_red` | `cf_lamp_church_red`. Switched by `gsLamps` in `src/40_gunship.js`, all off at the start |
| vis group | `coldfront_gen` | everything a run writes; it is replaced as a whole. Hammer edits need `vmapgen.EditKeeper`: not wired in yet |

`w1` is the first western park in the layout, `w2` the second. Side `w` = CT, `e` = T. Pool and sound counts are read from `src/00_cfg_core.js` and `src/09_cfg_sound.js`.

## 5. What goes into which layer

| Layer | Use | Baked | Shadow | Hides (vis) | Solid |
|---|---|---|---|---|---|
| `world` | terrain, house bodies, outer walls, roofs, floors, walls from 110 u, wagons, landmarks | yes | yes | **yes** | yes |
| `detail` | lower walls, cover, thin roofs, posts, trunks, trim, sills, frames | yes | yes | no | yes |
| `deco` | crowns, leaves, thin things nobody touches | yes | no | no | no |
| `clip` | player clips | no | no | no | men only |
| `unlit` | store room, lightmap space | no | no | no | - |
| prop_static | anything made as a model: furniture, carts, fences, bollards, window sets | no (probes) | yes | no | by model |

- Dressing with more than about 60 faces or used more than four times becomes a model, not mesh.
- Fences and hedges you can see through are `detail` or props: they must not cut vis.
- **Vehicle clip**: no brush. No stock clip stops a moved hull and lets a man through, and the script stops tanks with its own grid (`tank_block`, 32 u inside the play line). `play.clips` writes the player clip only.

## 6. Vis

- Hide with houses, roofs, the ring walls, sheds and the long field walls (`world`). Keep a closed house body one simple box: it is the blocker; windows, cornice and frames sit on it as `detail` or props.
- Open houses: outer walls and floors `world`, inner walls and stairs' rails `detail`.
- Hints: `Lowest` over the whole box, `Lower` in blocks of 1,600 u from 16 u under to 320 u over the ground, `Low` only round the lobbies. `Low` and `Lower` must not overlap.
- toolsnodraw does not block vis. Water and clips are excluded.

## 7. Light and lightmap

- Sun, sky, fog and exposure come from `light` in the layout. The layout's "pitch -38, yaw 205" is read as the direction **to** the sun, so the light travels (38, 25, 0) and the town sees the lit side of the white mountain. One switch turns it round: `light.SUN_TO_SOURCE`. **To be confirmed on the first lit picture.**
- Sun baked only (`directlight 1`). Warning lamps are the only lights made at run time (32, off at the start, no shadows).
- One lightmap of 2,048. Density follows the lightmap space (`toolslightmapres`): one shell over the walkable ground (256-u cells), one body for each open house and cellar room. Aim 3 u a texel on flags, streets, rooms, 6 on houses, 16 in fields, 64 outside: **what the compiler really gives must be read from its log**. The per-face scale value in the mesh is unmeasured, so it stays 0.
- No ground face over 512 u: large faces bake blotchy. Props take probe light. Stop at 600,000 charts.
- Probes: level -1 whole box (108 u), 0 four play tiles (48 u), 1 each open house and the cellar (24 / 48 u), 2 lobbies. The origin of a house volume stands 64 u over the floor, not in a slab. At most 120 voxels an axis; equal levels never overlap (`light.room` cuts them back).
- Cubemaps: command-line builds do not bake them; the look check needs a Hammer build or the known extra step.

**3D sky**: `mg_coldfront_3dskybox.vmap`, compiled beside the map; world size / 16. White mountain (five benches), far ground, own sun, sky and fog (0.18). Shafts I and II stand inside the box, so they are in the main map.

## 8. Budgets

| | Aim | Stop | Grey run | v9, full + own |
|---|---|---|---|---|
| static props | 5,000 | 6,500 | 0 | 986 |
| world meshes (tool meshes not counted) | 2,500 | 4,000 | 1,372 | 2,030 |
| networked entities (estimate) | 1,200 | 2,000 | 372 | 454 |
| all entities | - | 4,000 | 965 | 2,349 |
| materials | 300 | 400 | 13 grey, 27 full | 210 |
| fragments / scene objects | 8,000 / 800 | 12,000 / 1,200 | read from the compile | read from the compile |
| terrain cells | 40,000 | 70,000 | 31,400 | 41,498 faces |
| nav | 5,000 areas | 8,000 areas | not known before a compile | 65,234 cells of 16 u, about 11,742 areas by the check's rule of thumb (its stop: 75,000 cells = 13,500 areas) |
| triangles in the file, `perfcheck.py` | - | - | - | 1 681 091 with stock props, without our 210 house model pieces (about 610 000, measured in v8) |

The nav row contradicts itself: the check's stop (13,500 areas) is higher than the stop of this table (8,000). The real number is in the compile's log; if it is over 8,000, thin the paths out with NONAV boxes first.

## 9. What is thin, by builder

- **ground**: road edges follow the 32 / 64 u cells: lay kerbs, ribbons or blend paint; rails and sleepers; ditches; river bed and reeds; quay wall; steps into the pit; border strip; power line; works road and river beyond the play line; `grounds` only change the material.
- **town**: outer stairs of both gate rooms; inner walls; chimneys, dormers, cornices, window sets; posts under roofs; church roof over the choir (a block now); forge and depot bays; floors of the gate towers; rail 44 u round stair holes; trees are a trunk and a block; cover is boxes; edge fences are plain.
- **play + light**: models are stand-ins (`--own` takes ours); sound events `cf.*` come from `make_addon.py`, the list a run asks for is `<out>/sound_events.json`; `cf_cache_n` for uniforms; crate, mine, pole, shell and tracer have no model of ours yet; post process file of our own; our sky picture (only with `--look full`) must be turned the right way round on the first compile.
- Files of play + light: `play.py` (names, lobby, machines, lamps, repair places, pools), `play_clips.py` (edge, tops, stair ramps), `play_nav.py`, `play_sound.py`, `light.py`, `play_sky.py` (3D sky), `play_checks.py`. Tests: `test/gen/test_play.py`; pictures: `test/gen/play_view.py <out folder>`.
- **Clip rule for builders**: `play_clips.tops` puts a player clip over every solid whose top is 96 u or more over the ground. A top men may stand on needs a tag with one of `play_clips.FREE` in it (stair, bridge, gate_room, floor ...).

- **with `--own`**: five canopies stand on one post (`E_porch`, `A_porch`, `B_loading`, `D_coal`, `net_A_w2`: no free ground under the edge); the stand-in for ammunition (`ammo_artillery_small_01`, 6,876 triangles, 48 of them) should be a model of ours.

## 10. Traps

- `run_gen.py --own` before `own_addon.py` gives stand-ins without an error (only notes). A new house or a changed kit needs `own_addon.py` once more after the run.
- The check "materials and models in the install" passes with `--own` whatever it counts. The line that means something is "our own models and materials are built".
- Two sources may hold a picture of the same name (launchers and AA tubes). `own_addon.py` stops on different bytes; `SOURCES` says whose build wins.
- `test_ground.py` knows only the stock ground materials: give it a map made without `--own`.
- A door of the house kit has no sill face (`house.py`, `door()`: `sides='lrt'` when it starts at the floor): where the ground falls away in front of it you look through a strip under the door, for example at (1640, -1330).
- The shell hole at (820, 2040) reaches into the tank route `coop_cut` with faces of 23 to 33 degrees (the plan says 22.8 at most). Its shape is the layout's; only the look of its edge is ours.
- A vehicle takes the largest rectangle of its slot that no wall cuts (`town_cover.room`): it moves aside first and gets shorter last. Solid and clip stay the whole slot.
- An `ok` here is a check of the files. Our `.vmdl` and `.vmat` have not been through the compiler, the West tank excepted.

- A vertex shared by two faces that only touch there hangs the compile: `vmesh` splits them, so write meshes only through `C.mesh`.
- A lightmap shell of 8,000 faces or more hangs it too: keep the cells at 256 u.
- `post_processing_volume` without a mesh is dropped by the compiler; ours has one.
- `func_water` needs one closed prism a stretch, no longer than 384 u, and a material with water tags.
- Gradient fog: distance only (`heightfog 0`). There is no volumetric fog in CS2.
- `cs_minimap_boundary` replaces the radar picture: we have none, on purpose.
- Props are lightmapped unless told otherwise: `C.prop` writes `bakelighting 0`.
- Vertex paint z = wetness: keep it 0 unless you mean it.
- A man's hull does not turn: a door set at 45 degrees needs 45 u or more. Doors are 64 u.
- Nothing between 24 and 44 u high near tank ground; kerbs up to 12 u.
- `C.stand` ignores floors higher than 72 u over the ground: give `below=` in upper rooms.
- The raster is cached by the hash of layout, `layout_core.py` and `movement.py`. If it must be remade, the run waits for the layout tools' one slot.
- Importing `layout_core` pins the process to two cores at idle priority; `ctx.polite` undoes that and keeps below-normal priority. Use `ctx.Ctx`, not `layout_core` directly.
- Do not start Python from the shared scratch folder: a `dis.py` lies there and hides the standard module.
- Compile with a working folder other than `C:\source1`.
