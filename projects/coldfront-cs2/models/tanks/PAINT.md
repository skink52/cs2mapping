# Paint of the two tanks

AI-generated (Claude) for skink52, 24 Dec 2026. Code: `tankpaint.py` (which paint exists, colours, shapes), called from `tankmat.py` and `build.py`. Rendered in the kit's own viewer
only: nothing here was compiled or seen in CS2.

State of 28 Dec 2026: both tanks built with all of this code and staged (`parts.json` is that build's). The build of 24 Dec before it: `F:/CS2Offload/coldfront_work_20261228/tanks_before_gold`.
`check.py`: West 1 failure, known (LOD0 to LOD1, 13 % of 12); East 1 (one face of 0.0 u2 black in the occlusion map).

## Paints and skin numbers

| skin of hull, turret, barrel, roof gun | West | East |
|---|---|---|
| 0 / damaged 2 | `camo`: green, brown, black | `camo`: green, sand, black |
| 1 / damaged 3 | `winter`: white wash over it | `winter`: white wash over it |
| 4 / damaged 5 | `plain`: the olive of before | `plain`: the green of before |
| 6 / damaged 7 | `city`: white, grey and brown blocks | `parade`: deep green, white fender line and wheel rims |
| 8 / damaged 9 | `gold`: polished gold, black inlay | the same |

Tracks: 0..7 belt phases, 8 blur; winter 9..16, 17. The East tank adds 18..25, 26 for `parade`, whose wheels have white rims; `gold` has the next nine (West 18..25, 26; East 27..34, 35), as its wheels are gold; every other paint uses 0..8.

The script should not know these numbers. `parts.json` -> `cf_tank_w.paints` / `cf_tank_e.paints` lists them:
`{ id, name, skins: { clean, dmg }, tracks: { base, blur } }`; the belt's phase i is `base + i`. The burnt wreck has one look, made from the plain paint.

## How it is laid

- Where a texel sits in the assembled tank (turret at 0, gun level) decides its colour. So shapes run over hull, turret, barrel and skirts without a break, and all LODs agree. When the turret turns, its part turns with it, as on the
  real thing.
- Only paint takes it. Rubber, belts, glass, canvas, tools, bare steel and the running gear stay as they were; wheels are one colour, since they share texels and turn.
- Order: pattern, then wear, chips, rust, oil, dust, mud, then the marks. The marks' guard (`guard`) bends the pattern's edge away from a mark, so that light ink stands on a dark patch and dark ink on a light one.
- East `camo` (`troop`): bow, skirts and barrel take their shapes from the noise fields; turret, rear deck and drums from the hand-laid patches in `LAID` (centre, half sizes, lean), one sand and one dark patch
  beside each turret number, both over roof and rear. `CLEAR` = u of green kept round the numbers, signs and drum letters. Sand is paler on the rear deck and drums (`pale`), because dust and oil hide more than half of it there.
  Shares over the visible paint: green 51 %, sand 34 %, dark 15 % (before 60, 34, 7); turret 55, 28, 17 (before 67, 20, 13).
- `winter` lies over the scheme `limed`: the West's `nato`, and the East's first pattern `warsaw`, so a change of the East's `camo` does not change it.
- Pieces that share texels (mirrored or repeated) and are larger than `BIG` (5 u2) get texels of their own (`split_charts`); small ones take one colour each.
- Sheen: paint starts at roughness 0.45 (W) and 0.42 (E) instead of 0.66 and 0.60, spots of 0.1 to either side. Thin dust leaves the sheen (`smoothstep(0.10, 0.60)`), thick dust and mud end at 0.92.
- `clean` in `PAINTS`: how much of the usual dust and mud a paint wears (parade 0.35, city 0.8).

## Gold (`full`)

`full=1` in `PAINTS`: the paint is no colour under the usual wear but a surface of its own (`FULL` -> `gilded`), laid after wear and mud and before the damage; so it has its own normal, roughness and metal maps.
- Fields polished (roughness about 0.25 to 0.31, metal 1), every third small piece brushed (0.40), brown patina in the corners. Colours after the maps' gold guns.
- Plates from 9 to 12 u up: a black inlaid line 1.95 u from the edge, an engraved one at 3.05 u. Scrollwork (`frieze`) along the skirts between two lines.
- Marks: gold has mark sets of its own, clean and damaged (`marks_of` gives None for a `full` paint). `PANEL` marks (turret number, smoke warning, unit and tactical sign, plate, gun name, exhaust, battery) stand on black enamel with a gold rim,
  `BARE` ones (reflectors, badge, first aid, bridge class) as they are; chalk, stickers and the rest are left off. From LOD2 on only turret numbers and unit signs keep the enamel, so that no black squares show from far.
- The paint's grain is off on gold (5 % left: it looked like sand). Skirts end in a straight rubber lip with an engraved line above it. No inlay and no patina on the wheels, none on the East's cast dome.
- Rubber, tracks, glass, stowage and tools stay. The damaged one has the usual holes, soot and bare steel over the gold. The burnt wreck is the common one.
- Costs about 40 to 46 MB a tank compiled (estimate: two 2048 sets for clean and damaged, spin set, two 2048 x 1024 mark sets). Reviewed 28 Dec by somebody else: the first version 6 of 10, its four musts done after it, not reviewed again; winter 8 of 10.
- On snow, own renderer, sun and shade, 300 to 1575 u: its mean colour is 58 to 64 (Lab) from the snow, `winter` 45 to 59, `camo` 60 to 70; at least 74 % of the winter tank's pixels stand out by more than 20. So winter stayed as it was.

## Sources

West, 1987:
- The Bundeswehr went from yellow olive (RAL 6014) to three colours in 1984: bronze green RAL 6031, leather brown RAL 8027, tar black RAL 9021; one published plan is dated November 1985
  (miniatures.de/camouflage-NATO.html, mapleleafup.nl/vwtyp181/g-camo.htm). Green is the ground colour, brown nearly as much, black in bands.
- US manuals for the same system: black bands belong near the visual middle of each side; borders may be off by 2 inches (TB 43-0209, TB 43-0147). Edges here are 3.5 cm wide.
- `city`: the Berlin garrison's scheme of 1982-83, straight-edged blocks of white, grey and brown, wheels left green (ipmsstockholm.se "In Berlin camouflage", Wikipedia "Urban camouflage").

East, 1987:
- Plain green was the rule. Soviet three-colour schemes with large sprayed shapes in sand or grey-yellow and black appear in the 1980s, sometimes with one colour added only (500twilight2000.blogspot.com, October 2018;
  miniatures.de/camouflage-warsaw-pact.html). The older rule of 1941 was 60 % green, 20 % black-brown, 20 % grey-yellow (tankarchives.com, January 2014).
- `parade`: white fender edges and rims just inside the tyre, varying by year (modellers' forums: a weak source).

By eye, not from a source: the exact shapes, the shares of the 1980s, and all colours, which are RAL tones faded by a few summers and set so that the two sides differ at 2000 u (dark with red-brown against light with sand).

## A further paint

1. `PAINTS[side]`: append `dict(id=, name=, extra=1, clean=)`; `wheels=1` if the wheels change too (nine more track skins). Never reorder: skin numbers are places in this list.
2. A function in `DRAW` that returns colours from `s.x, s.y, s.z, s.N`; a colour for shared pieces in `SOLID`.
3. Build. A paint costs two colour maps for each of atlas a and b (clean, damaged), about 15 MB compiled; normals, roughness, metal and occlusion are those of `camo`.
   A `full` paint costs all maps: about 40 MB a tank compiled (estimate from the sizes of the installed ones).
