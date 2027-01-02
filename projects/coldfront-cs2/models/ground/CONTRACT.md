# Winter ground set (`g2_*`): how the parts fit. Read this whole file first

Job `ground` of `docs/CLOUD_JOBS_2.md`: mg_coldfront's ground is the weakest part of the map ("three street textures meet abruptly", "not blended, not smoothed"). Wanted: about ten times better, compiled on the PC **without new shader work**.
Deep winter, December 1987, a small German border town; overcast. Units: 1 u = 2.3 cm in the world (43.5 u = 1 m). Eye 64 u, a tank 146 u wide with tracks at 56 u from the middle, streets 340 u wide.

## Files
| File | What | Whose |
|---|---|---|
| `g2_table.py` | layers, colours, materials. The one list | the session; a family may tune its own COLOUR row by a few steps and SOFT/INFL of its material |
| `g2_build.py` | runs the painters, saves pictures, writes `.vmat` and `ground2.json` | session |
| `g2_vmats.py` | shader keys (those of v23's winter materials) and the shader's blend formula | session |
| `g2_view.py` | the viewer: same formula, no displacement. Boards, repeat measure, `Scene` for own scenes | session |
| `gtex.py` | tools: periodic noise, stones, pebbles, chips, cracks, blades, AO, normals. Use them; extend by adding functions in your own file, not here | December |
| `setts.py roads.py soils.py edges.py decals.py` | the December set at 128 to 256 u: its good ideas may be taken over (import or copy), it stays as it is | December |
| `g2_<family>.py` | one family each | its painter |
| `../../tools/gen/seams.py`, `g2_pairs.py` | how surfaces meet | seams |

## A painter
A function without arguments in `g2_<family>.py` returns `{layer: dict(unit=512, col, nrm, rough, h, ao)}`, all 2048 x 2048, float32: `col` linear light (n, n, 3), `nrm` unit vectors OpenGL (green up; row 0 is the far edge), `rough` 0..1, `h` in units (normals come from it, so slopes are true), `ao` 0..1. Tiling on all four sides. The builder sets the mean colour to `COLOUR` exactly and stretches `h` to 0..1.
- **4 texels a unit** (512 u in 2048): each feature must be at least 2 texels = half a unit wide or it is noise. Put sharpness where a texel can hold it: crisp stone edges, not blur. `gtex.normal(h)`: true slopes; up to 1.4 times is allowed when it reads better.
- **No repeat within 512 u.** The whole 512 x 512 u is painted once, nothing stamped twice, no single thing that the eye finds again (one red stone, one star of cracks, one dark blot): spread such things evenly, or make them small. `python g2_view.py repeat <layer>` must say ok.
- The two layers A and B of paved materials are the **same stones in the same places** (B = worn, crushed, joints full of salt, dirt or ice), so that a half blend shows no double picture. Loose ones may differ.
- **Height** decides how layers blend (`g2_vmats.weight`): snow and mud fill what is low first. So `h` must be honest: joints, ruts, hollows low; heads, lumps high, with a wide, even spread of values (not two spikes).
- Everything is what it is: real sizes, real laying patterns, real causes of wear. No noise for its own sake. It must read at 10 m in one glance ("what is that?" - "granite setts, old, wet, salted").
- No bright confetti: stone to stone differences of a real street are small (3 to 8 steps of Lab L), hue shifts smaller.
- Time: a painter under 60 s on two cores. All together under ten minutes on eight cores.
- No downloaded pictures, no game files, no brands, no names of AI models, no personal data in any file.

## Variants
A family that is asked for two variants reads `os.environ.get('G2_VARIANT', 'a')` in its painter. `python g2_build.py <layers> --variant b` writes to `out/var_b`; look with `python g2_view.py board g_sett --tex out/var_b --tag _b`. Variants differ in idea, not in a number. The judge chooses; the finisher takes the loser's code out.

## Looking
`python g2_view.py board g_sett` (material: with its layers and snow) or `board sett` (one layer) -> `out/pics/board_g_sett.jpg`, about 20 s. **Look at the picture with the Read tool, name what is wrong as a hostile art director would, mend, look again: six rounds at least.** Compare in your mind with photographs of the real thing and with good CS2 maps (cbble, Overpass, Inferno). If a man in the picture stands on it, does it look like ground one could walk on?
A machine of 4 cores is shared by up to eight people: `NUMBA_NUM_THREADS` stays at 2, one build at a time each, no endless loops.

## Rules
- Texts and comments: short, plain English, in the style of the files that are there (long lines are fine). Every file ends its docstring with "AI-generated for skink52. Rendered in software, not seen in CS2."
- Do not commit or push: the session does. Do not touch files of others; if something in them stops you, say so in your answer.
- `out/` is not committed. Scratch things go to the scratchpad folder named in your task.
