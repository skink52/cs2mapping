# Motorbikes of mg_coldfront

AI-generated code (Claude) for skink52. Everything here is computed: no downloaded model, texture or photograph. "Works" in this folder means "rendered with our own renderer";
nothing was compiled or seen in CS2 yet.

| Model | What |
|---|---|
| `cf_bike_w_*` | West: light 125 cc army single of the 1970s and 80s: cradle frame with one down tube, bench for two, crash bars, canvas side bags, black exhaust, chain in the open |
| `cf_bike_e_*` | East: 250 cc two-stroke of the 1980s: box backbone with the engine hung below, big tank, two saddles, rubber gaiters, closed chain case, chrome silencer |

Each bike is four models: `_body`, `_fork`, `_wheel` (one for both wheels) and `_stand` (the folded-out side stand, shown only when parked). All have skin 0 and skin 1 `burnt`.

| File | What |
|---|---|
| `build.py` | geometry at 3 LODs, atlas, smd, vmat, vmdl, `parts.json`; about 2 minutes for both (`--mesh`: grey, no textures) |
| `check.py` | back faces, loose pieces, steering, hulls, pose points, files. `shots.py`: contact sheets on the graphics card (`--sheet views,close,lods,rider`) |
| `bikekit.py` | shapes both share, on top of `../tanks/tankkit.py` (read `../tanks/KIT.md` first) |
| `bikemat.py` | surfaces, salt, snow, burnt state, through `../tanks/tankmat.py` |
| `bike_w.py`, `bike_e.py` | the two machines, a function a part |
| `parts.json` | points for the map script, in body space; its `_note` explains the frames |

Output: `D:/work/warfare3/models/bikes/out/addon` (source `bikes` in `tools/own_addon.py`), pickles for the tools beside it in `out/pk`, pictures in `D:/work/warfare3/look2/bikes`.

## For the map script

- The riding poses were made for a stand-in whose bar lay 3 to 4 u further forward. `pose_shift` in `parts.json` is what to add to the carrier's place so that hands, seat and feet meet this bike.
- The fork's origin is `steer_pivot`; its axes are the body's when the bar is straight. It turns about `steer_axis.dir`, up to 40 degrees either way without touching the body.
- Parked: lean the whole bike `stand_lean` degrees to the left and show `_stand` at the body's place. Riding: hide it.
- `hull_half_width` is the hull of the body (bags included); the bar reaches further out (`bar_half_width`).

## Open points

- LOD switches (20 and 52) are scaled from the tanks' estimate, not measured in CS2.
- Triangles are about a tenth over the 15,000 asked for at LOD0, LOD1 and LOD2 a little over 5,000 and 1,250.
- The mirrors are plain bright metal: they show what CS2's cube maps give them.
