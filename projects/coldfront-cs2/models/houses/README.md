# Coldfront: the town house kit

German border-town houses of October 1987, whole, damaged or in ruins, and what stands at the river, built entirely in code: no downloaded models or textures, no game files. AI-generated (Claude) for skink52.
**Rendered in software (Blender's Cycles as a Python module). Not compiled, not seen in CS2.**

Pictures (`renders/market_front34.jpg`, `renders/ruins.jpg`) are made by the build below and are not in the repo.

## Build
```
pip install numpy pillow scipy                  # the build. Checks also: trimesh embreex numba (back faces, player model). Pictures also: bpy (Python 3.13)
python build.py                                 # textures + every house of data/layout_blockout.json + kit + river -> out/, parts.json, kit_parts.json; about 1 minute
python build.py --layout new.json               # any other layout file
python testall.py 60 --layout                   # every footprint of the layout through all checks, about 1 minute; --random: 60 random ones
python testall.py 60 --ruins --part=0/4         # ruins: 60 random + one on every town house plot; parts 0 to 3, about 40 s each
python vmesh_test.py <cs2mapping>               # every shell and 24 ruins through the public toolkit's Hammer mesh writer
python hero.py; python street.py ten | ten_east | damaged | ruins; python lods.py; python town_shot.py; python kit.py --shot; python river.py --shot       # pictures
```

## How the map generator calls it
```python
from town import plan                   # layout JSON -> [dict(id, at, yaw, z, hero, args)]: local doors, free ground, front, a mix of types
from assemble import house
import export
for p in plan(layout):
    h = house(**p['args'])
    j = export.house_files(out, 'cf_house_' + p['id'], h, used)
export.materials(out, used)             # once, after all houses
```
`house(footprint, eave, roof, seed, side, doors, enterable, ridge=, facade=, tint=, front=, free=, upper=, stair=, passage=, damage=, ...)`
- `footprint` (length, width) of any rectangle; `eave`, `ridge` heights; `roof` gable, hip, flat; ridge along the longer side unless `ridge_axis` says otherwise (the layout tool's rule).
- `doors` [(x, y, w, h)] in the house's own frame. Origin: footprint centre on the ground, x along `size[0]`. Place shell and trim at the layout's `at`, `z`, `yaw`.
- `free`: open ground in front of walls 0..3 (-y, +x, +y, -x). Under 12 u the wall is a blind party wall without windows or overhang. `front` = the wall with shop and door.
- `facade` timber, render, slate, brick, sixties, east; `tint` 0-4; `side` west or east (upkeep, colours, window wood, roof tone). Same input, same house.
- `enterable`: real door and window holes, 8 u walls, floor and ceiling; `upper` + `stair` (x0, y0, x1, y1) add the first floor with the stair's hole. Stairs, inner walls and furniture are the generator's.
- `passage` (wall, distance, width): a way through. `damage` 0..1: broken and boarded windows, from 0.3 a hole in the roof. `lit`, `shop_front`, `dormers`, `chimneys` can be forced.
- `state` whole, damaged or ruin; `ruin_kind` burnt, collapsed, cut or lot (left out: drawn from the seed); `climb=True`: a cut house gets a broken stair in its wall up to the first floor, otherwise nobody gets up there. `blocked` {wall: [(from, to)]}: stretches with another house right in front.
- A layout may add `facade`, `side`, `front`, `state`, `damage`, `ruin` (the kind) to a building; otherwise `town.py` chooses so that neighbours within 620 u differ.

What comes back / is written for each house:

| Part | What to do with it |
|---|---|
| `shell` in `<id>.json` | a **list** of closed solids: one for a house, one for each wall, floor, chimney and fallen piece of a ruin (corners, faces, UVs in repeats, a material for each face): `vmesh.polymesh_open(verts, faces, mats, uvs=uvs)` + `mesh_node` for each. **World mesh. It blocks vis, takes the lightmap and is the collision of the house: keep it solid** |
| `extra` | a **list** of open world meshes: dormer roofs, and in ruins the sheet of rubble (`heap`, solid too: players walk on it), soot and wallpaper (may be non-solid) |
| `<id>_trim.vmdl` | one static prop: timber, frames, tiles, gutters, shop front; 3 LODs, **one material, plus glass on open houses and shops**; set `rendercolor` from `trim.rendercolor` (the house's paint: shop, shutters, door frames). It asks for `bakelighting 0`: stand it in a light probe volume, and look whether its brightness fits the lightmapped wall behind it |
| `hulls` | in the trim model: a ramp over the steps (`steps_ramp`) and a box behind the pane of shops and lit windows (`shop_fill`, `lit_fill`), so that nobody crouches among the goods. Nothing else: plinths, sills, frames and beams have no collision, so nothing snags |
| `parts` | windows, doors, dormers, `light` (the lit window's lamp), `cat_seat` (window seat, 36 x 12 u), in ruins `exit`, `breach`, `cross_door`: the ways in, in the house's frame |

The upper storeys of timber houses lean out up to 8 u a storey on free sides, eaves up to 13 u + gutter. On the ground everything stays on the footprint except the plinth (2.4 u), shop front (8 u) and steps (up to 40 u, their ramp 52 u). A ruin's rubble reaches up to 30 u outside, 60 u in front of a breach, and never past a party wall.
Windows of open houses are 50 u high so that nobody fits through; in ruins all holes on the ground are 62 u high, so that a crouched player does.

### Ruins
The same footprints, walls and colours as the house that stood there; no two alike.
- **burnt**: walls and gables stand, empty windows with soot above them, joist pockets inside; timber storeys leave two or three charred bays. **collapsed**: walls broken low, a breach to walk through, heaps of its own render, brick and tiles. **cut**: half the house stands open with floors, torn wallpaper, a stove, its piece of roof. **lot**: foundation walls to step over, a mound, stacked bricks 56 u high as cover; its ground is the map's own.
- Walls are 12 u thick solids. A broken top is either under 56 u (hop over it) or over 126 u (out of reach), so there are no accidental perches. Rubble is a smooth sheet under 45 degrees, low in doorways and under windows so that sills stay cover.
- Upper floors of a cut house are reached only with `climb=True`.

### River
`river.py`: a road bridge with stone arches (length, width, road heights as parameters), foot bridge with and without rail, quay walls of 128 and 256 u with parapet and steps. Same strips and materials, written to `out/models/coldfront/houses/river/`.

### Kit
`kit.py`: 109 single pieces for building by hand (bays of 64 and 128 u for each facade, corners, gables, roof pieces, lean-tos, yard walls) as `.vmdl` in `out/models/coldfront/houses/kit/`, listed in `kit_parts.json`.

## Numbers
<!-- numbers -->
| | near, LOD0 | from 900 u, LOD1 | from 2,600 u, LOD2 |
|---|---|---|---|
| Market house S2a, shell included | 5,816 | 2,136 | 1,492 |
| Median house of the town | 2,672 | 1,032 | 830 |
| Largest house (S1) | 6,202 | 3,912 | 3,040 |
| Whole town, all 85 pieces | 266,736 | 111,026 | 82,054 |

- Of the town, 55,778 triangles are shells and dormer roofs (world mesh, no LOD, drawn whenever in view). In play most houses stand at LOD1 and LOD2: about 90,000 to 130,000 triangles if every house were in view at once.
- Draw calls before any merging by the engine: a house has 6.0 material groups on its shell, 1 on its trim, 1 more for glass on 30 houses; 624 for the whole town. CS2 merges world meshes by material; how far was not measured.
- Materials: 66 `.vmat` files (64 colours and surfaces of the shells, one trim, one glass) on two texture sets.
- Ruins at LOD0, on random footprints: burnt 2,452 (at most 2,992), collapsed 1,930 (at most 3,031), cut 2,781 (at most 4,348), lot 386 (at most 535).
- Kit: 109 single pieces. River: salt bridge 2,554, foot bridge 470, foot bridge rail 372, quay 128 72, quay 256 72, quay 256 wall 116, quay 256 steps 290, quay 256 wall steps 388 triangles.
- Stand-ins over the limit of 6,000: S1 6,202
<!-- /numbers -->

LODs switch at `switch_threshold` 62 and 180 = about 900 and 2,600 u at 1080p and normal FOV. CS2 switches by size on screen, so the zoomed gunner gets finer LODs by himself.
Two atlases of 4096 (A walls, B roof, timber, windows, trims), 7 maps each. If memory is short: 2048 halves the sharpness at 60 u, nothing else changes.
Wall colours come from `.vmat` files that share the atlases (`g_vColorTint` + tint mask), so no vertex paint is needed.

## Files
`house.py` walls, timber frame, windows, doors, shop, lit room · `roof.py` · `assemble.py` storeys, openings, `house()` · `ruin.py` · `river.py` · `kit.py` · `town.py` layout adapter ·
`atlas.py` + `tex.py` textures (shop signs are drawn with the first bold serif font found on the machine, so they differ a little from one to the next) · `mesh.py` · `export.py` · `build.py` · `check.py`, `walker.py`, `testall.py`, `vmesh_test.py` checks · `scene.py`, `hero.py`, `street.py`, `lods.py`, `town_shot.py` pictures · `modelio.py` copied from the public toolkit.

## Checks
| What | How | Result |
|---|---|---|
| Shell closed, right way out, no edge used twice | `check.py`, by number | all houses, ruins, kit and river pieces |
| Back faces towards the player | 6,760 rays a house at each LOD (`trimesh` + `embreex`; without them the test says so and skips) | all houses |
| Overlapping faces nearer than 0.49 u, at every LOD | by number | none on the houses; the roundhouse stand-in keeps two |
| Triangles, height, overhang, UVs inside their strip | by number | all, on the layout and 60 random footprints |
| Ten in a row, no two alike | facade + colour and shop signs compared, West and East | none alike |
| Texture fits Hammer's face parameters | the toolkit's own `polymesh_open` | all shells |
| Doors of the layout present and wide enough, frames on both sides of open windows | by number | all |
| A player in the ruins (`walker.py`: 32 x 32 x 72 / 54 u, 18 u steps, 56 u jumps) | gets in upright through every doorway and breach, out from everywhere, up nowhere by accident | 116 ruins |
| Looks | five rounds by reviewer agents who had not built it, each finding tried again by a second agent, against what they know of the region; no photographs | see `comms/coldfront-houses.md` |

**Not checked:** compiling, CS2 itself, lightmap charts, the game's own player movement, how the trim's brightness meets the wall's, frame rate.

## Dimensions
Scale 41 u/m for buildings. Storeys 110-154 u (2.7-3.7 m), doors 46-64 x 100-104 u, windows 34-40 x 50-54 u (0.9 x 1.3 m), timbers 5.6-11 u (14-27 cm), clay pantiles 8.5 x 14 u (21 x 34 cm), bricks 10 x 3.2 u with joint, roof pitch from the layout, usually 45-52 degrees.
These are from general knowledge of the region's houses (Hesse, Werra valley, Thuringia): corner struts, crossed parapets, sill beams with rope moulding and boat-shaped hollows, red sandstone, slate on gables. **No photograph was seen.** The first network policy blocked the photo sites; after it was opened, the one request to Wikimedia Commons was refused by the session's permission check.

## Approximate or open
- **Heroes** (`hero: true`: church, church tower, two gate towers, mill, roundhouse) get only a plain body from the kit; they need their own models. The church's and roundhouse's polygons are replaced by their bounding rectangle.
- The East's shop signs are neutral words.
- A ruin's walls have no LOD: far away a large one costs more than a whole house (2,000 to 3,000 against about 1,000 triangles).
- The rubble knows no slope: on a street that falls more than about 6 u along a house, turn or sink it.
- Fallen beams have no collision; they lie within a step of the rubble.
- Broken windows and boards of damaged houses are painted, not modelled.
- The glass of open houses uses a simple `csgo_glass` material that nobody has compiled; swap in the project's own.
- Lightmap: one shell is one mesh with many flat faces; how many charts the lightmapper makes of it is unknown.
- Open question for the PC: does `csgo_complex` honour `F_TINT_MASK` on a world mesh? If not, doors and window panes take the full tint (visible only as slightly coloured glass).
