# The tank kit

AI-generated (Claude) for skink52. For the two builders of `tank_w.py` and `tank_e.py`. Your file is yours alone; the kit files are shared: if you
need a new shape, write it as a function in your own file first and say so in your report.

## The loop

```
python build.py w --mesh                 5 s: geometry, budget table, parts.json
python shots.py w --sheet eye,close      5 s: draws in plain grey after --mesh, in colour after a full build
python check.py w                        5 s: everything that can be tested without CS2
python build.py w --quick                17 s: 1024 textures, camo only
python build.py w                        all skins at 2048: 65 s on a quiet PC, 7 minutes on a full one (watchdog.py --expect 200 --max 900)
python build.py w --only turret          triangles per tag of one part
```

Set `CF_TANK_OUT` (or `--out`) to a folder of your own when both builders work at the same time; `parts.json` keeps one entry per tank.
All of it: `OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2`, below-normal priority. The GPU draws; there is no CPU path.

## A part

A part is a function `f(k)` that draws into the kit `k`. It runs once per LOD; the kit thins things out. Frames: hull and gear in the hull's
frame (origin on the ground, +x forward, +y left), turret at the ring centre, barrel at the trunnion, roof_mg at its pivot.

```python
def turret(k):
    with k.tag('shell'), k.use(cast=0.7):                    # tag: a line in the budget table and in check.py's messages
        k.loft([K.outline(FOOT, 72, 4, 0.4), K.outline(WIDE, 72, 4, 9), K.outline(TOP, 72, 4, 41)], 'paint', caps=(1, 1), split=6, hole=(-14, 18, 14.6))
    for s in K.S:                                            # both sides, one set of texels
        with (k.mirror() if s < 0 else k.at()), k.inst('smoke_side'):
            k.smokes((0, 0, 0), [(20 - 6 * i, 46, 21, 14 + 9 * i, 22) for i in range(4)])
    with k.at((-30, -40, 30), K.R('z', 90)), k.use(wear=2, rust=0.8):
        k.jerrycan((0, 0, 0))
```

- `k.at(offset, R)`, `k.mirror()`: frames, nest as you like. `K.R('y', deg)` tips +x down.
- `k.inst(name)`: the second and later blocks of that name reuse the first one's texels. Copies must be built by the same calls; the kit stops
  with a message when they are not. Names inside an `inst` only have to be unique there.
- `k.use(**par)`: material parameters, below. `td=0.3` gives a part 0.3 of the texels (undersides, insides); `td=1.5` more.
- `upto=n`: last LOD that keeps the piece. Never write `if k.lod`: the chart lists of the LODs would differ, and the kit stops. Pieces smaller
  than `DROP` for the LOD go by themselves; `DROPS = {'hull': (0, 7, 9, 34, 1.6)}` in your file sets it per part (last number: coarser profiles
  from LOD2 on). Give a part's main body `upto=3`.
- `with k.printed([(x, y, z), ...], 0.6): k.turn(...)`: bolt heads drawn by the material instead of modelled. For rows of many small ones.

## Shapes

`k.` + (all numbers in u; `mat` as last word where it makes sense)

| Armour | |
|---|---|
| `armour(V, faces, mat, bev, td={face: share})` | plates between points, chamfered edges that catch the light; winding is put right for you |
| `prism(lo, hi, z0, z1, open_=())` | armour between two outlines; z may differ per corner |
| `loft(loops, caps, split, hole)` | cast skin through outlines from bottom to top (72 points, a multiple of 12); `hole` = a round opening in a flat roof |
| `weld(points)`, `seam(p0, p1, normal)` | weld bead along a path, LOD0 only |
| `box`, `ext`, `turn`, `rod`, `pipe`, `torus`, `bolt` | from the gun kit. `turn`: walk the profile with the axis coordinate rising along the outside; a face looking forward goes rim to centre |

| Running gear | |
|---|---|
| `road_wheel(r, w, gap, 'w' or 'e', n)`, `sprocket(teeth, rp)` | centred on the wheel, round y; about 21 n triangles |
| `K.BeltPath(circles, links, sag)` | belt round (x, z, r), from the front over the top; `.pitch`, `.L`, `.at(d)` |
| `K.belt_mesh(path, width, y, lod)` | the moving belt: smooth strips; pads, horns and link ends are cut out of the texture, so the phases move |
| `link(pitch, w)`, `lay_links(path, w, y, i0, i1)` | real links: spare links on the hull, a thrown track on the wreck |

| Fittings | |
|---|---|
| hatches | `hatch(c, r, h, open_, yaw, shape)`, `cupola(c, r, h, blocks)`, `periscope(c, yaw)` |
| engine deck | `grille(x0, y0, x1, y1, z, n, along)`, `louvre(c, w, h, n, R)` |
| lamps | `lamp(c, r, yaw, kind)`, `marker(c, d)` |
| weapons | `smokes(base, [(x, y, z, yaw, pitch)])`, `tube(x0, x1, r, bore)`, `sleeve(x0, x1, r, clamps)` |
| stowage | `stowbox`, `jerrycan`, `tarp_roll`, `tarp`, `cable(points)`, `shovel`, `axe`, `sledge`, `crowbar`, `rail(points)` |
| edges | `skirt(xs, z1, z0, y, skip=)`, `mudflap`, `lifteye`, `towhook`, `aerial` |

Bending: `with k.warp(K.dent((x, y, z), 9, 2.5)): ...` for the wreck, `K.castskin(V)` for hand-poured unevenness.

## Materials

`paint weld dark steel track rubber skirt canvas strap wood bark cable sleeve exhaust glass lens red amber pit inner void`. The side (`w` bronze
green, `e` lighter Soviet green) comes from the tank. Parameters for `k.use`:

| | default | |
|---|---|---|
| `wear` | 1 | 0..3 chips and bare edges |
| `rust` | 0.5 | 0..1 in chips, hollows and streaks |
| `dust` | 1 | film on tops and in corners, more towards the ground |
| `mud` | 0 | height in u that mud reaches (26 running gear, 30 skirts) |
| `oil` | 0 | 0..1 engine deck, hubs |
| `cast` | 0 | 0..1 rough casting (turret shells) |
| `scuff` | 0 | 0..1 rubbed by boots and hands: hatches, steps |
| `polish` | 0 | 0..1 bright metal instead of rust (sprocket teeth) |
| `heat` | 0.6 | soot in an `exhaust` |

Skins of hull, turret, barrel, roof_mg: 0 camo, 1 winter, 2 camo damaged, 3 winter damaged, then a pair for each further paint ([PAINT.md](PAINT.md)). `paint()` takes its colour from `tankpaint.tone(s, base)`. `HITS = [((x, y, z), r)]` in the assembled
frame sets the scars; `STENCILS` the numbers. Tracks: skin 0..7 = belt phases, 8 = blur, 9..17 the same with winter wheels. The next phase is the
belt 1/8 link further with the tank driving forward, on both sides. The wreck has its own burnt set.

Atlases (2048 each): **a** hull + running gear, **b** turret + barrel + roof gun, **w** wreck; **belt** 1024 x 256, one link. Aim: 5 px/u on a, 6 or more on b;
a 1080p screen shows about 7 px/u at 100 u. build.py prints what you got. What eats density: hidden faces at full share. Give them `td`.

## LODs with shapes and charts of their own

`LOD_BLOCKS = True` in a tank's file (both tanks have it) lifts the rule "never write `if k.lod`". Every LOD is built alone, gets its own square in the 2048 sheets
(`BLOCK`) and is baked among the parts that LOD really has, so nothing leaves its shadow behind when it is dropped. The file then also gives:

| | |
|---|---|
| `DAMAGED = dict(hull=f, turret=f)` | the second state (body group `damage`). It must list the same charts as the clean one: draw what a state lacks with `upto=-1` (tank_e: `with hide(k, yes): ...`) |
| `wreck(k)`, `wreck_belt(lod)`, `burnt_belt(maps)` | the wreck on the kit's LOD 1..3, both its tracks in one mesh, their burnt texture |
| `ALONE = {'gear': ('wheels',)}` | tags that shade only themselves: they turn and share texels |
| `BUDGET`, `BELT_KW`, `PRUNE`, `DETAIL(maps)` | own split of the triangles, belt layers, no texels for undrawn charts, tiling grain (F_DETAIL_TEXTURE in the vmat) |
| `MATCH = True` | build.py draws each LOD beside the one before it at the switch distance and tones its texels until both are equally bright |
| `MATCH_WRECK = True` | the same for the wreck's levels and its burnt belt |
| `DMG_OCC = True`, `BLOCK_W` | pieces only the damaged state has are shaded by the damaged tank; size of the wreck's LOD squares |
| `DMG_AO = True` | the damaged skins are a bake of their own with an occlusion map of their own (`*_dmg_ao.png`): clean and damaged pieces each among the parts of their own state. `check.py --only shade` looks for open faces that stay black. Doubles the baking time of a and b |
| `SHARE_AO = True` | texels that copies of a piece share (`k.inst`, `k.mirror`) get the occlusion of the most open copy |
| `DMG_EDGE = True` | wear and grime measured to the edges of the state that draws them; nothing of the damaged state leaves a mark on the clean tank (`check.py --only ghost`) |
| `TIGHT = True` | charts packed into free rectangles instead of shelves: 8 % more texels a unit, 6 s |
| `FAR_ROUGH = 0.11` | satin paint of LOD1 and further gets this much rougher: their smoother shapes would flash where LOD0 breaks the light up |
| `SPIN = ('wheels', ...)` | tags of the running gear that turn: a half-size copy of atlas a with those wheels blurred round their hubs, used by the tracks' blur skins (8, 17) |
| `LOOK_DOWN = True` | `check.py --only jump` also looks from 40 degrees above (deck grilles; tank_w) |
| `WRECK_JUMP = True` | `check.py --only jump` takes the wreck's LOD pairs too and measures what a colour average misses: pieces that hang in the air after the switch (the wreck fails, the living tank warns) and the biggest single patch of outline that comes or goes |
| `CLOSED = True` | `check.py --only open` looks for back faces at every LOD, also of the damaged tank and the wreck, and fails over 0.35 % of the picture |
| `s.many` (in a material or skin, no switch) | true where several pieces share the chart (bolts, wheels): leave local soot out there, or one burnt bolt blackens all of them |
| `LIMITS = dict(mg_yaw=[-110, 110], ...)` | written into `parts.json` for the script; `check.py --only seat` measures how near the roof gun comes to the gunner inside them |
| `HULLS['wreck']` | collision pieces of the wreck as it lies |

`tankmat.HOOKS[('damaged' or 'burnt' or 'weather', side)]` replaces the shared look of those skins (or of the dirt over all of them) for one tank. Part parameters for torn sheet: `k.use(thin=0.8)` lets it
see three quarters of the sky behind it, `k.use(aof=0.3)` is the least sky a piece gets (open boxes). A stencil with `winter=(r, g, b)` is painted anew over the whitewash. `check.py --only jump` compares each LOD with the one before at its switch
distance: colour where both have pixels (whole tank within 6 %, nine of ten 24 px patches within 12 %, the worst are a warning over 20 %) and, apart from it, the outline (within 4 %).
It does not see a small part that sinks into its neighbour: look at the pairs too. tank_e's `SHADE` (`k.use(shade=...)`) darkens a LOD by the average of the fittings it lost; `shots.py --sheet far` shows the same pairs and the view from 3,200 u above.

## Rules the checks hold you to

- Hull and tracks fill 300 x 146 and stay inside; turret shell up to z 105; nothing but the tracks under z 20.
- Gun at -8 over the rear deck: its underside is at z 80 - 0.14 d - r, d from the trunnion. Keep rear stowage under that (about 60 at the hull's edge).
- Roof gun at -12 all round: tall sights in its line show up as a warning; the script can lift the gun there.
- Budgets (LOD0 / 1 / 2 / 3): hull 10,500 / 3,000 / 1,150 / 400, turret 8,000 / 2,700 / 1,050 / 320, barrel 2,500 / 900 / 350 / 120, roof gun 2,500 / 500 / 150 / 40, each
  track 5,250 / 2,450 / 1,150 / 310; together 34,000 / 12,000 / 5,000 / 1,500 (MODEL_SPEC; the LOD0 figure is its "if it shows"). Wreck 14,000 / 6,000 / 2,000 (it runs your functions on the kit's LOD 1..3).
- Room left by the grey boxes at LOD0: hull 3,000 (W) / 3,400 (E), turret 1,500 / 1,800, roof gun 2,100 / 1,400, barrel 450 / 0. The tracks are finished
  as shapes. The whole tank may grow by 7,000 at LOD0 but only by 1,300 at LOD1: give new small parts `upto=0`.
- A plate that carries a number gets its own texels on each side (`k.inst('app%d' % s)`), or the number shows back to front on the other side.
- `check.py` fails on geometry that is wrong and warns on what you should look at.
