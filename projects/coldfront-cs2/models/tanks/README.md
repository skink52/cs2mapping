# Tanks of mg_coldfront

AI-generated code (Claude) for skink52. Everything here is computed: no downloaded model, texture or photograph. "Works" in this folder means
"rendered with our own renderer"; nothing was compiled or seen in CS2 yet.

| File | What |
|---|---|
| [KIT.md](KIT.md) | how to build a tank with the kit: start here |
| [DIMENSIONS.md](DIMENSIONS.md) | real sizes with sources, and how they were fitted to the shared box |
| `tank_w.py`, `tank_e.py` | the two tanks, each part a function |
| `tankkit.py` | shapes: armour, castings, running gear, belt, stowage, fittings (extends `hardkit.py`) |
| `tankmat.py` | materials, weather, skins, atlas bake, belt textures and phases (uses `hardmat.py`, `hardfont.py`) |
| `tankgl.py` | GPU: noise, occlusion, renderer, back-face probe |
| `build.py`, `check.py`, `shots.py` | build, test, look |
| [MARKS.md](MARKS.md), `decalkit.py` | painted marks: thin overlays with texels of their own; how to add one, what CS2 may do with them |
| `marks_w.py`, `marks_e.py` | the marks of each tank (numbers, stencils, chalk, plates, boot prints) |
| `tankpaint.py` | the paints: camouflage of both sides, plain, city, parade; their skin numbers ([PAINT.md](PAINT.md)) |
| `parts.json` | written by build.py: pivots, bounds, triangles, wheels, belt, points, skins, collision pieces |
| `renders/` | contact sheets |

## cf_tank_e: build, test, look

```
python build.py e --out D:/work/warfare3/models/tanks/e4/out        all skins and the wreck, 3 to 4 minutes on a quiet PC, 15 to 30 when others compile (under watchdog.py)
python check.py e --out D:/work/warfare3/models/tanks/e4/out        no failures on 24 Dec 2026 with the camouflage; the warnings are listed under "Open points"
python shots.py e --out D:/work/warfare3/models/tanks/e4/out        the cf_tank_e_* sheets in renders/
```

## cf_tank_w: build, test, look

```
python build.py w --out D:/work/warfare3/models/tanks/w4/out        all skins and the wreck, 3 to 4 minutes on a quiet PC, 20 when others compile (under watchdog.py)
python check.py w --out D:/work/warfare3/models/tanks/w4/out        24 Dec 2026, 12:07 build: 1 failure (LOD0 to LOD1, 14 % of 12); `FAR_ROUGH` is meant to cure it, not built yet; the warnings are listed under "Open points"
python shots.py w --out D:/work/warfare3/models/tanks/w4/out        the cf_tank_w_* sheets in renders/
```

## For the map script

- `parts.json` -> `cf_tank_w.limits`: the roof gun may turn no further than 110 degrees to each side of the turret's front (`mg_yaw`); further round it goes through the man in the hatch.
  `src/33_tank.js` holds it there since 23 Dec 2026 (`tkMgArc`, `CONFIG.TANK.MG.YAW` 110).

- `parts.json` -> `cf_tank_e.limits`: `mg_yaw` is +-110 degrees from the turret's front for the same reason; past about 150 degrees the gun goes through the gunner.
  The same clamp holds it. A bot at the roof gun aims inside the same arc.
  All points are in the hull's frame. `points.mg_seat` of the East tank is (-14, -18, 63): 5 u behind the hatch's middle (x -9) on purpose, which leaves 9 u and more between gun and gunner inside the limits;
  do not "correct" it to the middle. `points.mg_hatch` is the middle of the hatch at roof height: a script that wants the gun to go all the way round can carry its pivot on a circle of 20 u about it instead.
- Blur skins: on from 55 u/s, back below 45 (`TA_BLUR` in `src/32_tank_apply.js`, since 23 Dec 2026); the belt's phases can only follow the ground up to about 38 u/s.
- `parts.json` has the numbers `LAYOUT.models.tank_w` / `tank_e` want: `points.mg_seat` -> `seats.mg`, `points.muzzle`, `points.mg`, `points.exhaust`, `points.exits`.
- Link pitch: W 6.84 u, E 6.34 u; the script's `CONFIG.TANK.FX.LINK` is 6 for both. With 6 the belt runs 14 % (W) or 6 % (E) ahead of the ground.
- Track skins: 0..7 phases, 8 blur, 9..17 the same with winter wheels. On both tanks skins 8 and 17 have blurred wheels too (`cf_tank_e_a_<skin>_spin`, `cf_tank_w_a_<skin>_spin`). Hull, turret, barrel, roof gun: 0 camo, 1 winter, 2 camo damaged, 3 winter damaged, then the shop paints in pairs; `paints` in `parts.json` has all numbers, [PAINT.md](PAINT.md) the rest.
- Damage is geometry and texture: hull and turret of a tank with `LOD_BLOCKS` carry a body group `damage` (0 clean, 1 damaged; see `bodygroup` in `parts.json`): missing and torn
  skirts, a burst fuel cell or bin, craters. Switch it together with skin 2 or 3.
- cf_tank_e: the roof gun's pivot is (11, -18, 121) since 23 Dec 2026 (was 117), so that its grips clear the roof at +60 all round; read it from `parts.json`.
- cf_tank_w: the roof gun's pivot is (11, 18, 118) since 23 Dec 2026 (was 116) and it has spade grips instead of a stock: the butt no longer goes through the roof at +60. The coaxial gun's
  opening moved with the new mantlet: `points.coax`.
- cf_tank_w_wreck: turret thrown back and turned -26 degrees, gun lying over the right front fender, left track off to the front, one wheel, a lid and links on the ground beside it.
  Its collision pieces follow that pose (`HULLS["wreck"]`); it is wider than the living tank (loose parts to y 116).
- cf_tank_e_wreck is a state of its own: the turret has come down turned by 26 degrees and 31 u from its seat, flat on the ring and on a bent engine deck plate, the ring's torn collar squashed out from under it, the gun on the splash board, left track off, one wheel beside the hull. It has its own collision pieces, the loose wheel included;
  `points.wreck_fire` are two places for fire and smoke. Its turret and gun point forward left, the gun droops.

## Open points

- cf_tank_e: texels are 5.1 a unit on hull and running gear (skirts and glacis more, undersides less), 6.3 on the turret, 4.2 on the wreck; the tiling grain (`cf_tank_e_grain.png`, F_DETAIL_TEXTURE) hides that up close in our
  renderer and was never tried in CS2. At 60 u the smoke tubes (12 sides) show corners, on the wreck also the lamp and the wheels' inner discs. `TRIM_WRECK` leaves out the wreck's triangles nobody can see (build.py `trim_wreck`: `TRIM_LOW` counts views from below too, `TRIM_WHOLE` names tags that stay whole, `TRIM_LEAST` the pixels).
  Known warnings of `check.py` (17): small plates 0.12 to 0.5 u over each other (under 0.12 u: 4 + 4 pairs on the damaged tank, 17 on the wreck), 2 to 10 pieces folded in uv on the damaged tank and the wreck, back faces in about
  0.1 % of the picture at most for one part, the roof gun 2.4 u into the sight's edge at yaw 15, +60 degrees.
- cf_tank_e: the road wheels' pockets are half as deep in the mesh as they look; the normal map does the rest (`FLAT`, `FLAT_GAIN`), so that a blurred wheel shows no standing star. Straight along the hull's side they look flatter than the real ones.
- cf_tank_w: the wreck's texels are 3.5 a unit. Crouched at 60 u small see-through spots remain under its edges (344 pixels the largest, 1280 x 720): the triangle limit pays for no more. Known warnings of `check.py` (12): small
  plates 0.12 to 0.5 u over each other, on the damaged tank and the wreck two to sixteen pairs under 0.12 u. First LOD switch of the wreck (700 u): worst patches 11 %.
- cf_tank_w: a tiling grain texture (`cf_tank_w_grain.png`, F_DETAIL_TEXTURE in the vmat) and the `damage` body group were never tried in CS2 either.
- Nothing was compiled. Untested in CS2: the belt's cut-out (alpha test) layers on a moving model, 9 belt texture sets a tank, 17 material groups, LOD
  distances (carried over from mg_monsoon's guns and moved out a little).
- The roof gun touches what stands beside it when it points down over it (W: 1.6 u at -12 degrees straight ahead; its butt stays above the roof at every yaw and elevation).
- Wheel diameters, track centre distance (W) and sprocket teeth are estimates; see DIMENSIONS.md.
- The wheels do not turn; the belt does. Both tanks hide that at speed with blurred wheels; at walking pace they stand still under a moving belt. Turning them would take 14 more
  entities a tank, or a bone each.

`hardkit.py` and `hardmat.py` are copies of mg_monsoon's gun kit (`mv_gunkit.py`, `mv_gunmat.py`, December 2026), so that the originals stay
as they are. Meshes, textures and caches go to `D:/work/warfare3/models/tanks/out`, not into git.
