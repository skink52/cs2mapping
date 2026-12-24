# Painted marks: thin overlays with texels of their own

Rendered and checked with our own renderer (tankgl.py) and check.py only. Nothing here was compiled or seen in CS2. AI-generated (Claude) for skink52.

Both tanks have their marks since 24 Dec 2026: West 175 / 125 triangles (LOD0/1), East 393 / 180, atlas 2048 x 1024. The numbers further down are those of the first six test marks.
The art loop (`run.py`, `shoot.py`: seconds instead of a build) is not in the repo: `D:/work/warfare3/models/tanks/marks/kit/`. It needs `w.pkl` / `e.pkl` of a build, copied there from `models/tanks/out`.

## How to use it
Art is a file `marks_w.py` / `marks_e.py` with `MARKS = [...]`, beside `build.py`. No file = the tank as before.

The loop while drawing (with your own folder):

    export MARKS_DIR=D:/work/warfare3/models/tanks/marks/<you>  OMP_NUM_THREADS=2
    python D:/work/warfare3/models/tanks/marks/kit/run.py w            4 s: cuts, atlas, all checks; also prints the true place and normal under each `at`
    python D:/work/warfare3/models/tanks/marks/kit/shoot.py w close c150 drive gun skins eye          pictures -> MARKS_DIR/pics

`shoot.py` stops if a vrad3.exe runs. After the patch: `build.py w`, `check.py w --only marks`, `shots.py` show the same.

## A mark
    dict(name='turret_no', part='hull'|'turret'|'barrel'|'roof_mg', at=(x,y,z), n=(..), up=(..), size=(w,h), art=f, px=30, upto=1,
         winter='keep', dmg='keep', gloss=0.25, repaint=(r,g,b), wear=0.25, over=0)

- `at`, `n`, `up`: part's own frame. They may be 3 u and some 20 degrees off: the mark snaps to the surface there. `n` outward. Right side = its own entry, never mirrored.
- Paint: `tankpaint.guard` keeps the pattern's edges off the marks; further paints wear the overlay of `camo` ([PAINT.md](PAINT.md)).
- `hug=1`: the green field of `winter='keep'` follows the outline of the paint (round signs). `brush`, `fresh`, `field`: that field's edge, tone and far colour. `soot=(right, up, strength)`: smear on the damaged skins.
- `art(px_w, px_h)` -> float RGBA 0..1, row 0 = top, colours in sRGB as in the tank's own colour map. It is called at twice the size and averaged. Clean paint only: chips, soot, dust and wash are added.
- `px`: 30 for letters of 2 u and more, 36 for letters of 1.2 u. Letters under 1 u high are not readable at 60 u; draw them for the gunner's roof only.
- `upto`: 1 = overlay only (small marks). 2 or 3 = also baked into the tank's atlas from LOD2 on. LOD2 has about 1 px/u, LOD3 about 0.5: that pays for numbers 8 u high and more; the 9 u test badge is only a smudge there.
- `winter`: keep = washed round it (olive field with a brushed edge; a baked one has no field at LOD2 and 3), faint = rubbed over, gone, repaint = painted anew, in the colour `repaint` (white on whitewash cannot be read).
- `dmg`: keep (takes the tank's soot), burnt (blistered), gone. On torn sheet a mark goes by itself when half its plate is gone.
- `wear` 0..1 (not in the first contract): 0.1 fresh, 0.25 usual, 0.7 half rubbed away. Vary it: equal wear looks like a sticker sheet.
- `over=1`: lies on another mark, 0.05 u higher.
- A mark laid over a number of `T.STENCILS` ('214', '537') takes its place by itself: with upto=1 the old one stays from LOD2 on, with upto 2 or 3 it goes altogether.

## What the patch does
- **build.py**: loads the marks; bakes big ones from LOD2 on and never at LOD0 and 1 (no doubling); bakes marks of 5 u and more into the burnt wreck, which has no overlay, so its fire chars them; writes one overlay atlas a tank and one vmat a skin; appends the overlay triangles to the SMDs of LOD0 and LOD1 of each part and of its damaged body as a second material; adds that material to the groups green, winter, green_dmg, winter_dmg.
- **tankgl.py**: items with `blend=True`: drawn last by their alpha, with a depth offset, no depth write, no shadow. **shots.py**: adds them. **check.py**: group `marks`; `jump` leaves overlays out.
- A part has two draw calls where it has marks, one where it has none; at LOD2 and 3 always one.

## Numbers (six test marks a tank)
| | West | East | limit |
|---|---|---|---|
| overlay triangles LOD0 / LOD1 | 86 / 50 | 108 / 49 | 1,200 / 400 |
| worst stretch at LOD0 | 2.2 % | 2.3 % | 8 % |
| height over the paint | 0.03 to 0.31 u | 0.03 to 0.26 u | lift 0.10; more only over beads, less on sharp bends |
| atlas | 1024 x 1024, 50 % used | 1024 x 1024, 56 % used | 2048 x 1024 |
| texels | 30 to 36 px/u (tank: 4.2 to 5.4 measured) | same | 20 to 40 |
| files, four skins | - | 1.2 MB of png | |

About 14 to 18 triangles a mark: 40 to 60 marks a tank fit. A flat mark costs 2, one on the East dome about 25. If the atlas is full all marks lose texels alike and check.py says so.
Checks: nothing floats, sinks or hangs over an edge; check.py on both tanks 0 failed. One remark stays: the East badge lies across a glacis bolt on purpose, 19 % of it is behind that bolt.
Builds run: both tanks `--quick` with wreck (62 s West), East with all four skins without wreck (192 s). West has not been built with four skins; its skins were drawn from the art loop.

## What CS2 accepts
**Seen in Valve's own files (read on this PC, not run by us)**
- A second decal draw inside a vehicle model: `models/vehicles/tank_monument_01` turret, 32 triangles at 0.10 to 0.48 u, alpha test; `large_truck_01` trailer, `csgo_complex` + `F_TRANSLUCENT`, 14 triangles at 0.08 u.
- `csgo_complex` with `F_TRANSLUCENT` + `F_DEPTH_BIAS`: 20 materials, e.g. the ten number skins of `hr_vertigo/vertigo_sign/sign_number`.
- Rules of the shader: `F_TRANSLUCENT` excludes `F_ALPHA_TEST` and `F_DO_NOT_CAST_SHADOWS`.

**Only plausible**
- That pair on a MOVING, parented prop. Those are static props. mg_monsoon's helicopter moves with alpha-tested marks, 0.2 to 0.3 u up.
- 0.10 u at a distance. The overlay ends with LOD1, about 1,700 u by our estimate; a 24 bit depth buffer would resolve about 0.025 u there, and the bias comes on top. At 3,600 u it would be about 0.11 u, so never carry it into LOD2.
- Blended paint in fog, in the wet look and under dust.

**Chosen**: `csgo_complex`, `F_TRANSLUCENT 1`, `F_DEPTH_BIAS 1`, lift 0.10 u. Thin paint needs half tones: rubbed, dusty, under wash. Always with `TextureTranslucency`, or it draws opaque (docs/porting gotchas).

**Fallbacks, in order**
1. `MODE = 'test'` in decalkit.py: same mesh, alpha test, no shadow. The kind Valve's tank monument uses, but there with `csgo_environment`. Loses half tones: worn paint turns to hard specks.
2. `LIFT = 0.25` if it flickers.
3. No overlay: `upto=3` and `first=0` in `stencils`. Certain to work, since it is the tank's own texture, but at 5 px/u: big numbers only.

**Not chosen**: the second layer of the tank's own material (`F_DECAL_TEXTURE` + `F_SECONDARY_UV`, on nuke's crates). No second draw call and it cannot flicker, but it needs a second uv set, and our SMD path writes one.

## Look at this first in CS2
1. One tank, standard paint, 60 u: are the marks there, blended, lit like the plate? Opaque squares = the mask was not read.
2. Drive away to 1,700 u, looking along the side plates: flicker? Then the change to LOD2: does the number stay, does anything double?
3. Turn turret and gun, drive: do marks swim or lag?
4. Skins 0 to 3 and the damaged body group: do the marks change with them, is the torn skirt clean?
5. Marks behind smoke, muzzle flash, glass and rain; fog at 1,000 u and more: do they shine through or glow?
6. Marks in the tank's own shadow, and whether they throw a shadow of their own (`F_DO_NOT_CAST_SHADOWS` is not allowed with blending).
7. Frame time with all tanks in sight.
