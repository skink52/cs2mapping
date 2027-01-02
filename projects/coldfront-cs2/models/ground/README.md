# Coldfront: ground, roads and river bed

Ground materials of mg_coldfront painted entirely in code: no downloaded or photographed textures, no game files. AI-generated (Claude) for skink52.
**Rendered in software (Blender's Cycles as a Python module). Not compiled, not seen in CS2.**

`renders/street_worn.jpg` (in warfare-cloud)
`renders/fan_eye_low_sun.jpg` (in warfare-cloud)

## Build
```
pip install numpy scipy numba opencv-python-headless     # pictures also: bpy (Python 3.13)
python build.py                     # everything from nothing into out/addon, about 1 minute on 4 cores; build.py sett slab = only those layers
python check.py                     # about 1 minute, exit code 1 on a failure; --write puts its numbers into this file
python vmats.py --template <file>   # the .vmat files again, laid over a decompiled Valve blend (see below)
python place.py [layout.json]       # counts the overlays
python shots.py board:sett street   # review pictures; `draft` behind it = quick
```

## On the PC
**Texture places count v downwards, as the engine and the generator do** (`-t / T` in `ground_look.uv`). In our pictures the top row is the far side. `edges.py` and `slab_uv` return such places; the dense edge of an overlay is the bottom row, v = 1.
1. `python build.py`, then `python vmats.py --template <decompiled hr_ancient_blend_groundmud03-groundgrass_01_wet.vmat>` (`mv_ground.decompile` of Monsoon makes that file). This is the safe way: every key of a file that compiled stays, ours are set over it and read back; it stops if one is lost, and lists the tint and contrast keys it kept, to be looked at. **Run it again after every full build and after a change to `table.py`.** Without `--template` the `.vmat` hold only the keys known from that script.
2. `X.MATS.update(place.mats())` after `ground_look.register(C)`. **Set the class tints of `CLS` to (1, 1, 1)**: they darkened stock pictures; ours already have the colours of DESIGN section 12. Keep the slow `tone` and `warm`. New keys that need a class of their own before anything uses them: `g_slab_e` (crossing), `g_sett_patch` (east gate street), `g_alley`, `g_gravel` (ford track), `g_bed` (river bed), `g_gutter`, `g_kerb_row`.
3. Vertex paint: x = layer B, y = layer C, z = wetness. The meaning is that of `ground_look.py` except for materials marked * in the table.
4. Strips of roads: take the places across from `place.columns(kind, half, outer)` instead of `CUTS`: without a corner at 56 u the wear of the tracks cannot be painted.
5. Slabs (`g_slab`, `g_slab_e`, `g_base`), one picture = one slab with half a tar joint at each edge:
   - along a road `stations, left_out = place.slab_stations(line, half, stations)`: adds the joints at s = 300 k and leaves out bends so near to a joint that the strip would fold; yards on a 300 grid of their own axes;
   - for each piece `i, j = place.slab_cell(s_mid, t_mid)`, for each corner `place.slab_uv(s, t, i, j)`, tint `place.slab_tint(i, j)`, paint x = `place.slab_broken(i, j, tanks)`, the same for all corners of the slab;
   - every slab is turned or mirrored by its number, so neighbours differ. Layers B and C and the macro picture turn with it; the tar joint covers the jump.
6. Paint of roads and the market: `place.paint(kind, t, half, noise, noise2, wet, broken)` with wear at 56 u from the middle (a hull of 146 u with tracks of 24 u; `ground_look.py` has 74 for sett and asphalt). `wet` = 1 for this morning. Then `z = max(z, place.wet_at(x, y, place.place(layout)))`: that makes the puddles mirror. Earth lanes take `place.rut_tint(t)` as well.
7. The ring closes only if its texture places are stretched by `max(1, round(L / T)) * T / L` (L = its length): 1.4 %, unseen. Not `s` itself, which paint and stations use.
8. Kerb: `v, f, uv, m = edges.kerb(line, z)` is a closed solid, 8 u high (`grounds` in DESIGN; `ground.py` still has 6), `loop=True` for a ring. Test it with `C.P.check((v, f, m))`, write it with `ground_mesh.write(C, v, [list(q) for q in f], m, uv, None, key, layer='detail')`: `C.mesh` would lose the texture places. Gutter: `edges.gutter(line, z)` the same way, without the test: it is an open sheet on the ground, 0.3 u over it, 1.2 u at the kerb. The line is the kerb's street edge (`S.offsets(pts, half)`), the street lies left of it: turn line and heights round for the left side of a road. Copings, bridge courses and other cut stone take `g_kerb` = `cf_g_stone`; `cf_g_kerb` holds four kerbs in one picture and fits only `edges.kerb`.
9. Overlays: `place.place(layout)` = single ones, `place.strips(layout)` = ribbons along lines, first texture place `u0`. Lay them as `mv_overlay.py` does, `lift` over the ground along the normal. **A strip with `deck` lies on that bridge: take the height from its `deck_z`, not from `C.surf`.**
10. Ploughed land gains from ridges in the mesh too (14 u apart, 4 to 6 u high, along u) where players stand close; grass needs its cards near paths. The pictures alone are flat.

## Materials (`materials.json` has every path)
Maps of each layer: `_color`, `_normal` (OpenGL, green up, like the other atlases of the project), `_rough`, `_height` (for blending), `_ao`. UV 1 = the units of the material.

| `cf_g_` | Units | A | B, paint x | C, paint y | For |
|---|---|---|---|---|---|
| `fan` | 256 | large sett in arcs | the same stones, salt white in the joints | silt | market |
| `sett` | 256 | street sett in rows | the same stones crushed and polished by tracks, joints full of mud | silt | ring, bridge and yard street, quay |
| `sett_patch`* | 256 | street sett | asphalt laid over it | silt | east gate street |
| `alley`* | 128 | small sett, 4 u | - | silt | alleys, footways |
| `gutter`* | 128 | five gutters in one picture | - | silt | `edges.gutter` |
| `kerb`* | 128 | four kinds of kerb in one picture | - | - | `edges.kerb` |
| `stone` | 128 | plain dressed stone | - | silt | copings, bridge courses (`g_kerb`) |
| `asphalt` | 256 | closed, stones worn pale | net cracks, lost stones, sealed spots | silt | outer roads |
| `slab`* | 300 | one slab with tar joint | cracked, lost corner | mud | patrol road, east base |
| `slab_e`* | 300 | the same | the same | salt dust | border crossing |
| `base`* | 300 | the same | gravel | mud | west base |
| `field` | 256 | short meadow | long, lodged grass | bare earth | meadows |
| `dirt` | 256 | short meadow | trodden earth | mud | verges, lanes |
| `mud` | 128 | trodden earth | mud with old tread prints and water | gravel | ruts, banks |
| `plough` | 128 | stubble, rows 6.4 u | furrows, 14 u | meadow | fields; lines run along u |
| `yard` | 256 | short meadow | round field stones in mud and moss | mud | farm |
| `ballast`* | 128 | broken basalt | oil and ash | rolled cinders | rail yard |
| `gravel`* | 128 | gravel | earth | grass | ford track, slab road verge |
| `salt`* | 128 | trodden earth | salt crust | gravel | foot of the heap |
| `bed`* | 128 | river stones | silt | gravel | river |

`fan`, `sett` have the same stones in A and B, so a half blend shows no double stones. `field` and `dirt` share layer A, `dirt` and `mud` share earth and mud with the same scale and turn: open ground keeps its seamless change of material. (Layers turn about UV 0 for that reason, not about the middle as in Monsoon's files. `check.py` proves it for the shared layers.)

19 overlays `cf_d_*` (colour + mask, `csgo_static_overlay`, form of `p_craters.py`): tank track fresh, old and thin for paving, scrape marks, lorry tyres, mud edge, grass edge, gutter dirt with leaves, kerb damp, border line, tar seam, salt drift, 2 puddles, 2 oil stains, leaves, 2 asphalt patches.
**Five are painted but not placed**, for laying by hand: `cf_d_scrape` (where tanks turn), `cf_d_tyre` (gate streets), `cf_d_grassedge` (yard, alleys), `cf_d_tarseal`, `cf_d_saltdrift` (walls at flag E). An asphalt patch on sett needs both: `cf_g_sett_patch` with x = 1 inside, `cf_d_patch_a` or `_b` over it for the tar rim.
The drain in the middle of the alleys is `edges.gutter` laid along them. The east base takes `slab` with mud; cinders are layer C of `ballast`.

## Measured
<!-- numbers -->
| Layer | Wanted | Measured in the picture | Lab distance | Roughness |
|---|---|---|---|---|
| `asphalt` | #565656 | #565656 | 0.09 | 0.88 |
| `asphalt_old` | #565656 | #565656 | 0.08 | 0.87 |
| `ballast` | #2f2a27 | #2f2a27 | 0.01 | 0.82 |
| `ballast_oil` | #2f2a27 | #2f2a27 | 0.01 | 0.76 |
| `cinders` | #2f2a27 | #2f2a27 | 0.01 | 0.88 |
| `earth` | #4c4032 | #4c4032 | 0.04 | 0.85 |
| `fan` | #565149 | #565149 | 0.06 | 0.75 |
| `fan_salt` | #565149 | #565149 | 0.06 | 0.76 |
| `gravel` | #605d58 (own) | #605d58 | 0.02 | 0.85 |
| `gutter` | #565149 | #565149 | 0.02 | 0.80 |
| `kerb` | #6b665e (own) | #6b665e | 0.02 | 0.83 |
| `meadow` | #3f4430 | #3f4430 | 0.07 | 0.95 |
| `meadow_long` | #3f4430 | #3f4430 | 0.05 | 0.94 |
| `mud` | #4c4032 | #4c4032 | 0.03 | 0.63 |
| `plough` | #4c4032 | #4c4032 | 0.12 | 0.90 |
| `riverbed` | #504a3c (own) | #504a3c | 0.05 | 0.64 |
| `salt` | #96938a (own) | #96938a | 0.09 | 0.80 |
| `sett` | #565149 | #565149 | 0.07 | 0.73 |
| `sett_small` | #565149 | #565149 | 0.02 | 0.78 |
| `sett_worn` | #565149 | #565149 | 0.06 | 0.78 |
| `silt` | #4c4032 | #4c4032 | 0.05 | 0.89 |
| `slab` | #8e8c86 | #8e8c86 | 0.07 | 0.82 |
| `slab_broken` | #8e8c86 | #8e8c86 | 0.06 | 0.83 |
| `stone` | #6b665e (own) | #6b665e | 0.01 | 0.80 |
| `stubble` | #5d533a (own) | #5d533a | 0.04 | 0.86 |
| `yard` | #565149 | #565149 | 0.08 | 0.83 |

| Material as painted | Mean colour | Lab distance to layer A or B | Repeat | Free variation |
|---|---|---|---|---|
| `cf_g_fan` | #554f47 | 0.8 | 0.44 | 1.56 |
| `cf_g_sett` | #565048 | 0.6 | 0.55 | 1.41 |
| `cf_g_alley` | #555047 | 0.7 | 0.32 | 1.55 |
| `cf_g_asphalt` | #565554 | 0.6 | 0.38 | 1.65 |
| `cf_g_slab` | #8a8780 | 1.9 | 0.00 | 4.36 |
| `cf_g_slab_e` | #8e8c84 | 0.8 | 0.00 | 2.74 |
| `cf_g_base` | #817e77 | mix | 0.70 | 6.43 |
| `cf_g_sett_patch` | #555048 | 0.4 | 0.63 | 1.40 |
| `cf_g_yard` | #544f46 | 1.0 | 0.29 | 1.64 |
| `cf_g_field` | #414431 | 1.0 | 0.24 | 1.00 |
| `cf_g_dirt` | #4c4133 | 1.0 | 0.10 | 1.41 |
| `cf_g_mud` | #4d4133 | 0.6 | 0.00 | 2.06 |
| `cf_g_plough` | #4c4032 | mix | 0.37 | 0.98 |
| `cf_g_ballast` | #2f2a27 | 0.2 | 0.57 | 0.88 |
| `cf_g_gravel` | #5a564e | mix | 0.22 | 3.41 |
| `cf_g_salt` | #736e64 | mix | 0.00 | 10.17 |
| `cf_g_bed` | #514a3e | mix | 0.58 | 2.52 |
| `cf_g_gutter` | #554e46 | 1.3 | 0.52 | 1.83 |
| `cf_g_kerb` | #6b665e | mix | 5.18 | 1.34 |
| `cf_g_stone` | #68635b | mix | 0.45 | 3.19 |

Graphics memory about 322 MB with mip levels. Overlays: 286 single, 602 strips, 10398 triangles.
<!-- /numbers -->
- Colours: every layer hits its row of DESIGN section 12 to 0.1 Lab steps, painted mixtures to under 2 (limit 3). Rows that section 12 does not have were chosen so that both coats stay 10 or more away: stubble #5D533A, gravel #605D58, river bed #504A3C, kerb #6B665E, salt dust #96938A, 1.2 times as light on the slabs of the crossing (darker than the heap on purpose: light ground came out far too white in the first CS2 looks).
- Repeat from the air: spots over about 12 u that come back with each picture spread at most 0.7 steps of Lab L; what does not come back (macro picture, paint) spreads 0.8 to 7 (salt and earth about 12).
- Where the pictures lie flat: the renders use no displacement, so all depth comes from the normal maps.

## Checked by others
Two rounds by independent agents. First round: one looked at the pictures against the photographs, one tried to use the folder from the generator's side; 24 faults. Second round: five reviewers (three for the pictures, one ran the generator's own modules on these files, one rebuilt all from a clean copy), and for each a second agent who tried to refute the findings: 38 of 39 held and are mended. `check.py` was made to fail for what it had missed.
Kept against advice: the fan stones are 16 cm at the crown and 11 cm at the sides, because the design asks for *large* sett in fans (usual are 8 to 10 cm). Overlays run on under cover and walls, unseen.

## Compared with
Photographs, looked at only, none kept: brochure on natural stone paving of the working group of historic town centres of North Rhine-Westphalia (<https://epflicht.ulb.uni-muenster.de/download/pdf/772539>: segment arcs, large sett, field stones, kerbs, streets of the 1960s), <https://buildingconservation.com/articles/setts/setts.htm>, <https://www.geograph.org.uk/photo/1487227> (tilled field), <https://imaggeo.egu.eu/view/13132/> (ploughed soil), a stubble field on alamy.com (image 328855710).
Changed after them: calmer colours in one pavement, longer street stones, field stones longer and further apart with moss between.
Wikimedia Commons and the search of geograph.org.uk refuse automated requests from here; no photograph of a slab road of the border itself was seen.

## Pictures
`renders/board_<material>.jpg`: dry, wet, low sun, from 3,200 u, each with the paint and overlays of the map. Kerb and gutter are in `fan_gutter.jpg` and `street_worn.jpg`; `cf_g_stone` has no board. `plan_overlays.jpg` shows where the overlays lie.

## For the other maps
Usable as they are; nothing was made for them, and nobody has tried them there. Copy the layer or overlay, not the blend.

| Layer or overlay | Trench Warfare 1917 | Monsoon |
|---|---|---|
| `mud` | churned trench ground; its tread prints are of a modern tank, so only where they may be | - (its laterite mud is redder) |
| `earth`, `silt` | trodden trench floor, spoil | with a warmer tint |
| `gravel`, `riverbed` | tracks, stream | river banks, fords |
| `ballast`, `cinders` | light railway | - |
| `sett`, `yard`, `sett_small` | village street, farm yard | - |
| `stone` | well, church steps | - |
| `cf_d_puddle_a`, `cf_d_puddle_b` | craters, duckboards (with paint z under them) | paths |
| `cf_d_leaves`, `cf_d_gutter` | autumn only: oak and beech leaves | no |
| `cf_d_mudedge`, `cf_d_oil_a`, `cf_d_oil_b` | road edges; tank and lorry places | helipads, road edges |

## Open
- The wet look in the pictures is our guess of the shader's wetness; the numbers in `vmats.WET` start from Monsoon's and are stronger (0.90 towards 0.12; less on grass, earth and ballast), because this is stone after a night of rain. Judge them first on the test map.
- Memory: if about 320 MB is too much, build `meadow_long`, `yard` and `asphalt_old` at 1024 first.
- Puddles, tracks and dirt lie by rule; nobody has walked the map with them.
