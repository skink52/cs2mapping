# How surfaces meet: `tools/gen/seams.py`

The fault: `ground_mesh.Sheet` lays each road as a ribbon with a ruled edge over the one before it; where three end (bridge_street sett, north_road asphalt, field_lane dirt at -1680,2010) three pictures meet on knife edges. Same at the mirror place 1680,-2010, at every road mouth, along every yard.
`seams.py` turns a list of surfaces into a **plan partition without holes or overlaps**, in which every border has a built transition.

## In
`plan(regions, base='grass', height=None, look=None, near=None, obstacles=(), keep=None, opts=None)`
- `regions`: `dict(id, mat, line=[(x, y)...], half=170, loop=False)` for a road or `dict(id, mat, poly=[...])` for a yard, in the order of the Sheet: later ones lie over earlier ones. `mat` is a surface: `sett cobble yard asphalt slab base gravel ballast ash earth mud ice grass snow`. `base` = the free ground.
- `height(x, y)`, `look(x, y) -> dict(b, snow, wet, tint)` the paint the ground has there (from `ground_look.paint`), so that a strip starts and ends with its neighbours' paint; `near(x, y)` -> True in town (kerbs there); `obstacles` polygons (houses, bridges, pits); `keep` = places where a kerb is dropped (doors, foot routes, tank routes).
- `from_layout(d)` builds all of this from `data/layout_blockout.json` with only the standard library, numpy and shapely (on the PC the adapter passes the real height and look).

## Out: `Plan`
- `pieces`: the transition strips: triangles **in plan** (each an affine patch: corner xy, height over the ground `dz`, uv, paint x y z, tint, material key, smoothing group). Everything is a height field over the plan: a kerb face leans 1 u over its height. So the Sheet can cut them in (`Sheet.pieces` splits by them like by a road, `mend` joins the corners), and nothing lies double, nothing flickers, no crack shows light.
- `patches`: polygons that change their surface (a road trimmed at a mouth, a rounded corner filled) with material and texture frame.
- `cut`: union outline of pieces and patches. `overlays`: quads for `csgo_static_overlay` (slush prints over a joint, dirt at a kerb, tar, salt), few and only where they tell something.
- `borders`, `nodes`: every border with its two surfaces, treatment, length; every place where three or more meet, with its corner treatment. `report()`.
- `meshes(height)`: the same as finished vertex lists for a test without the generator, and for `g2_view.Scene`.
- `check(plan)`: **the judge of every test**; fails on: border metres without treatment, a node without corner piece, pieces over each other (> .5 u2) or holes (> .5 u2), a T-joint, a step over 8.5 u or any step where a kerb is dropped, a triangle thinner than .3 u that is not a kerb face, texture scale off by more than 20 % (12 % for stones), a jump of paint or of texture place across a seam that should be smooth, a stone picture mirrored or stretched round a bend.

## How real surfaces meet (the treatment table; improve it where you know better)
1. **Roads are planned, not stacked.** Where a lesser road runs into a greater one (asphalt over sett over slab over gravel over earth; the ring is always the greatest), the lesser one ends at a **mouth line** square to its own axis just outside the greater one's edge, and the corner is rounded (radius 60 to 120 u where no obstacle stands). A place where only ends meet belongs to the greatest surface, the others start at their mouth lines. Sharp concave corners of the carriageway get radii; slivers under 24 u go to the neighbour.
2. **Stone against anything**: stone paving never fades out. It ends at an **edge course**: a row of large setts or a flush border stone, laid along the border. On the other side asphalt lies against it with a sealed tar joint, slab with a joint, gravel, earth, grass with a ragged height blend over the stones' edge.
3. **Carriageway against footway, yard or house side in town**: gutter course and **kerb** (8 u, 12 u wide, stones 36 to 44 u long with joints, bevelled, a few out of line by .4 u); behind it the ground rises to the kerb's top and runs out over 40 to 60 u. Kerbs drop to 1 u at mouths, doors, foot and tank crossings over two sloped stones, and end with a stone that runs into the ground. Round corners take short radius stones.
4. **Carriageway against open ground**: asphalt has a broken edge: crumbs, gravel shoulder 24 to 40 u, then earth, then grass, all by **height blend** in strips 48 to 96 u wide with corners every 8 to 16 u across, with a wandering line (not parallel to the road: noise of 60 to 300 u, up to 14 u).
5. **Soft against soft** (gravel, ash, ballast, earth, mud, grass): height blend 64 to 128 u wide in one material `s_a_b` with both layers; both sides use the world's texture axes (`g2_view.worlduv`, UNIT 512), so each layer runs through unbroken.
6. **Slush seam**: where wheels leave a street, and along streets in the open, a low ridge of pushed slush (2 to 5 u high, 20 to 40 u wide, soft both sides, broken into stretches).
7. **Corners where three meet**: the treatments have ranks: kerb, gutter, edge course, tar joint, blend. The two borders that go on straightest with the highest rank run through as one line (mitred or on an arc); the lower ones end against its side (their stones are cut, as a mason does). Where all three are blends, their middle is one patch: heap of trodden snow or slush (the third layer is the same in all materials and lies in the same place), so that no line of two materials shows under it.
Painter's order in plan, highest rank first, lower ones clipped by it with interpolated uv and paint, gives a gapless result at any number of borders.

## Paint and texture frames
Material of a strip: layer A at one side = the neighbour's layer A, B at the other side = that neighbour's layer A. The neighbour's own ground paint must fade its layer B out towards the strip: `Plan.fade(x, y)` 0..1 for the last 64 u. Snow paint y and wetness come from `look`, converted with `share -> paint` of `ground2.json` (`table`, as `winter_mats.paint_for`).
Stones along a line (`g_edge`): u runs along the line in pictures of 512 u, v picks the row of the picture `edge` (rows in `g2_edge.ROWS`: name -> (v0, v1, width in units)). Along a loop or an arc the u scale is stretched to whole stones, at most 6 %.
Sett and cobble roads keep the road's own frame (`ground_look.uv`), asphalt, gravel, earth, snow the world's axes.

## Pairs
`models/ground/g2_pairs.py`: `PAIRS = (('asphalt', 'gravel'), ...)`: only pairs that the layout or the tests need; each costs one `.vmat`, no picture.
