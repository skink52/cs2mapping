# Layout JSON for mg_coldfront

One file describes one layout. `layout_eval.py` measures it against `docs/DECISIONS.md`, `layout_draw.py` draws it, both through `layout_core.py`.
Units are Source units, x east, y north, centre 0,0, z up; angles in degrees, 0 = east, counter-clockwise. Everything measured from it is **simulated**.

```
python tools/layout_eval.py  D:/work/warfare3/design/a.json [b.json ...]      # about 12-25 s each; several files print a comparison table
python tools/layout_draw.py  D:/work/warfare3/design/a.json                   # top view, oblique view, gunship view
python tools/layout_draw.py  a.json --top --heat sight,front,vis,cover --cam gunship:210:40 --cam eye:-800,120:90 --cam "eye at 0,0"
python test/test_layout_eval.py                                               # unit tests; --demo x.json writes a full example of this format
```

## Shapes
Anything with a footprint takes one of: `"poly": [[x,y],...]` | `"box": [x0,y0,x1,y1]` | `"at": [x,y], "size": [length,width], "yaw": 0` | `"at": [x,y], "r": 100`.
Anything along a line takes `"line": [[x,y],...]`. `"gaps": [[x,y,width],...]` cuts openings where the line passes nearest to x,y.
`id` is optional but makes the report readable. Every item may carry `note`. Items marked * are required.

## Top level

| Key | Fields (default) | Meaning |
|---|---|---|
| `name`, `notes`, `story` | text, text, list of texts | for people |
| `boundary` * | polygon | play line on foot; nothing outside it is walkable |
| `datum` (0) | z | town height; the orbit is counted from it |
| `terrain` | `base` (0), `points`, `hills`, `ridges`, `cuts`, `plateaus` | see below |
| `embankments` | `line`, `h`, `crest` (160), `slope` (1.5 = 1.5 across per 1 up), `gaps` | rail bank, dyke. Slope under 1.0 = nobody walks up |
| `water` | `line` + `w`, or `poly`; `z` surface *, `depth` (60), `bank_slope` (0.6), `fords` [[x,y,width,depth]], `foot` (true) | tanks ford 44 u at most; men wade at 75 %, swim at 55 % speed |
| `roads` | `line` *, `w` (300), `surface` asphalt / slab / cobble / dirt / gravel / rail / path, `tank` (false), `level` (true when tank), `tank_speed` | a tank road is a lane that is measured; `level` smooths the ground along it |
| `bridges` | `line` *, `w` (440, over the parapets), `z` (ground at both ends; number or one per point), `thick` (24), `parapet` (44), `tank` | walkable above and below |
| `passages` | `line` *, `w` (96), `z` (number or one per point) | cellar, tunnel, culvert: men only, joined to the ground at both ends (stairs are assumed), no sight in or out |
| `buildings` | footprint *, `h` eave (260), `roof` gable / hip / flat / none, `ridge` height over the eave (0.9 x half width), `z` (ground), `enter`, `doors` [[x,y,width(56),height(104)]], `windows` "auto" or [[x,y,width]], `ceil` (120), `upper` (false), `upper_z` (144) | `enter` needs doors. Ground windows are see-through 44-92 u. `upper` puts eyes at first-floor windows on every side |
| `canopies` | footprint *, `clear` (130) or `z`, `t` (12), `world` (true) | roof without walls: arcade, platform, petrol station |
| `walls` | `line` *, `h` (112), `t` (16), `gaps` | world mesh: blocks sight, men, tanks and vis |
| `fences` | as walls, `t` (8) | see-through |
| `hedges` | `line` *, `h` (110, bank and hedge together), `t` (40), `gaps` | blocks sight, men and tanks; a prop, so it does not block vis |
| `railcars` | `at` *, `yaw`, `size` ([560,120]), `h` (150) | |
| `cover`, `props` | footprint *, `h` (56 / 48), `kind`; props: `tris`, `solid` (true) | cover pieces; props of note |
| `trees`, `woods` | `at`, `r` (130), `h` (420); `poly`, `space` (220), `h` (480), `under` (0), `foot`, `tank` (false) | canopy hides from above, trunks stop lines; undergrowth `under` u high in patches |
| `bollards` | `line`, `gap` (120) | stop tanks only |
| `blocked` | footprint | nobody goes there |
| `landmarks` | footprint *, `h`, `shape` cone / tower / headframe / church / box, `name`, `solid` (true) | may stand outside the boundary: then drawn, not measured |
| `flags` * | `id` *, `name`, `at` *, `r` (350) or `poly`, `tank` none / some / favoured | `none` = the hull must not get in; `favoured` = exempt from the 50 % view rule |
| `links` | [["A","B"],...] | neighbours; default every pair under 3,300 u |
| `mirror` | {"A":"E","B":"D"} | flags compared west to east; default by rank of walking time |
| `bases` * | `west` and `east`: `spawns` * [[x,y],...], `at`, `poly` | `poly` = protected ground: lines from inside it do not count as exposure, so draw it on the walls |
| `tank_parks` | `side` *, `at` *, `yaw` | |
| `tank_routes` | `line` *, `loop` | lanes, measured in full; put a loop's corners in, not its closing point |
| `foot_routes` | `line` *, `infantry_only` | intended ways; `infantry_only` is tested against the hull |
| `repair`, `racks`, `aa` | `at` *; racks: `kind` AT / AA; aa: `up` (60) | |
| `orbit` | `c` ([0,0]), `r` (3200), `h` (3200), `lap` (60) | |
| `targets` | {"check id": limit} | overrides a limit; give the reason in `notes` |

`walls`, `fences`, `hedges`, `railcars`, `cover`, `props` and `landmarks` also take `see`, `foot`, `tank` (true = passes) and `world` (true = blocks vis).

**Terrain**, in this order: `base`; `points` [[x,y,z],...] (3 or more, smooth surface through them, clamped to their range); `hills` {at, r or rx+ry+yaw, h, top 0..1 flat share};
`ridges` {line, w full width, top crest width, h}; `cuts` {line, w, top bed width, depth}; `plateaus` {footprint, z, blend 256}. Then embankments, water, level roads, pads under enterable buildings.
A smooth hill's steepest slope is about 1.57 x h / (r x (1 - top)): keep it under 1.0 to walk, 0.58 to drive.

## Layout change 1: states, ruins, bridges, river parts

Every file without these keys is read as before.

- `buildings[].state`: `whole` (default), `damaged`, `ruin`. `h` of a ruin is its highest standing wall, `h_before` the eave before the fire.
- `damage`: `{holes: [[x, y, r]], scorch}`. Looks only; footprint, roof and collision stay those of a whole house.
- `ruin`: `{walls: [{line, h, t}], rubble: [{poly, h}]}`. `h` counts from the floor of the ruin, `t` is 20 when missing. No roof, no ceiling. A gap between two pieces is a way through or a sight hole. A wall of 48 is a sill to fire over, 60 a low wall, 90 to 112 breast to head height, 150 and more is full cover.
- Rubble lifts the floor to `h`. Polygons may overlap, the highest wins. Steps of 16 are walked without a jump (step height 18), so a stub at 144 needs nine steps. The whole footprint is closed to hulls: the build puts a vehicle clip round it.
- `bridges[]`: contract keys `kind` (road, foot, rail, blown), `width` (over the parapets), `deck_z` (one or a list, spread evenly along the line), `clear` (width between the parapets), `tank`, `parapet`. The older keys `w`, `z`, `thick` stay beside them with the same values. `headroom` is the free height under the highest point. `oneway: true` = one hull wide, 260 is enough. `under: false` = no way under it is meant. `rail: true` = a railing one sees through, but the eval counts its parapet as closed.
- `river_parts[]`: `quay` (line, the wall face; the drop itself comes from the water item with a steep `bank_slope`), `steps` (line from the water `z0` up to `z1`, width `w`), `weir` (line, crest `z1`, `gaps` as in walls), `pier` (poly, solid from `z0` to `z1`), `bank` (line, looks only).
- `water[].flat`: `["start"]`, `["end"]`: this end is cut square (at a weir) and not rounded. `foot_routes[].wade: true` = this route is meant to go through water.
- `story`, `war`: text and axis of the fighting, for the people who dress the map.

## What the evaluation reports

`x.eval.json`: `score`, `warnings` (read them first), `checks` (id, ok, hard, source, value, limit, note, up to 12 places), then the tables behind them:

| Table | Content |
|---|---|
| `foot_s`, `foot_first_flag_s` | seconds at 225 u/s from the nearest spawn and between flags; the first flag also at 215 and 250 |
| `routes`, `base_exits` | ways 170 u or more apart, each under 1.5 x the shortest |
| `first_contacts`, `territory` | first sights within 4,000 u if both sides run at once; ground each side reaches first |
| `sight` | shares of views over 1,500 / 2,000 / 2,500 / 3,000 u, histogram, longest lines, each flag, upper windows |
| `spawn_exposure` | from ground, enemy base, windows, tank guns, AA guns |
| `orbit_cover`, `aa` | cover share of each circle averaged over 60 points of the lap; range, elevation, free line and open sky of each gun |
| `tank_s`, `tank_lanes`, `infantry_only`, `flag_from_tank_ground` | times to the circles, clear width, turns, hull margin, slope; what tanks see |
| `cover`, `space`, `asymmetry` | open crossings, distance to cover; ground no route uses; west against east |
| `budget` | item counts, estimated props, meshes and triangles, vis share and worst view points |

"Share of views": from every 160 u square of walkable ground, the horizon in 36 sectors; a sector counts when a standing man farther than X can be seen in it.
`pair_share` counts pairs of places instead. Source of each limit: **D** DECISIONS (hard), **R** research (advice), **T** this tool's guess (advice).
"Rare" for lines over 2,000 u has no number in DECISIONS; the hard limit of 10 % of views is this tool's reading.

## Limits
- Rasters: sight and tank ground 8 u, walking 16 u, tank poses 32 u and 16 headings. Widths are good to about 8 u; gaps of 24-32 u are a toss-up; lanes under 200 u may read as closed.
- One floating slab per cell: under a bridge or canopy that also has a roof over it, the space between the two is treated as solid. Upper floors are eye points only: no stairs, no men walking there. No interior walls.
- Men run at one speed from the first instant, jump ledges up to 56 u of terrain but do not vault cover, no ladders. Tanks: no acceleration, turning costs time as if on the spot.
- `orbit_cover`: a man counts as hidden when neither his chest (40 u) nor his eyes (64 u) can be seen. Canopies of trees count as cover.
- Open crossings: ground with no cover of 44 u or more within 160 u of the path, measured cover to cover, so crossings under about 336 u read 0.
- `spawn_seen` counts sampled places (160 u grid), so 0 means none found, not proof.
- `vis` and all triangle and prop numbers are guesses from cost per item (`COST` in `layout_eval.py`), for comparing layouts, not for predicting frame rate.
- No limit has been calibrated on a map that was played.

Written by Claude (AI); not hand-written.

Added with layout change 1 (all hard): `bridges`, `crossings`, `no_traps`, `ruins`, `full_houses` (0.667 of the 84 houses before), `town_shape` (0.62 of the ring front). Everything is simulated on grey boxes.
