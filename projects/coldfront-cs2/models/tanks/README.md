# Tanks of mg_coldfront

AI-generated code (Claude) for skink52. Everything here is computed: no downloaded model, texture or photograph. "Works" in this folder means
"rendered with our own renderer"; nothing was compiled or seen in CS2 yet.

| File | What |
|---|---|
| [KIT.md](KIT.md) | how to build a tank with the kit: start here |
| [DIMENSIONS.md](DIMENSIONS.md) | real sizes with sources, and how they were fitted to the shared box |
| `tank_w.py`, `tank_e.py` | the two tanks, each part a function (now: dimensioned grey boxes with every part on its pivot) |
| `tankkit.py` | shapes: armour, castings, running gear, belt, stowage, fittings (extends `hardkit.py`) |
| `tankmat.py` | materials, weather, skins, atlas bake, belt textures and phases (uses `hardmat.py`, `hardfont.py`) |
| `tankgl.py` | GPU: noise, occlusion, renderer, back-face probe |
| `build.py`, `check.py`, `shots.py` | build, test, look |
| `parts.json` | written by build.py: pivots, bounds, triangles, wheels, belt, points, skins, collision pieces |
| `renders/` | contact sheets |

## For the map script

- `parts.json` has the numbers `LAYOUT.models.tank_w` / `tank_e` want: `points.mg_seat` -> `seats.mg`, `points.muzzle`, `points.mg`, `points.exhaust`, `points.exits`.
- Link pitch: W 6.84 u, E 6.34 u; the script's `CONFIG.TANK.FX.LINK` is 6 for both. With 6 the belt runs 14 % (W) or 6 % (E) ahead of the ground.
- Track skins: 0..7 phases, 8 blur, 9..17 the same with winter wheels. Hull, turret, barrel, roof gun: 0 green, 1 winter, 2 green damaged, 3 winter damaged.
- "Missing skirt pieces" is geometry: only the wreck has it. A damaged hull that loses panels needs a body group or a second hull model.

## Open points

- Nothing was compiled. Untested in CS2: the belt's cut-out (alpha test) layers on a moving model, 9 belt texture sets a tank, 17 material groups, LOD
  distances (carried over from mg_monsoon's guns and moved out a little).
- The roof gun passes through tall sights when it points down over them (W: up to 4 u at -12 degrees to the right).
- Wheel diameters, track centre distance (W) and sprocket teeth are estimates; see DIMENSIONS.md.
- The wheels do not turn; the belt does. Turning wheels would need a bone or a part each.

`hardkit.py` and `hardmat.py` are copies of mg_monsoon's gun kit (`mv_gunkit.py`, `mv_gunmat.py`, December 2026), so that the originals stay
as they are. Meshes, textures and caches go to `D:/work/warfare3/models/tanks/out`, not into git.
