# Cloud jobs for mg_coldfront

Ready briefs for cloud sessions on the private repo `skink52/warfare-cloud`. Each section is one session: title, then the prompt.
Background for all: mg_coldfront is a new 64-player CS2 battle map (fictional German border town, October 1987) for skink52's private server, with drivable
tanks and a player-gunned gunship. The models are moved by a script, so pivots and part names are a contract. No game files, downloaded models or personal
details go into the repo. The PC session integrates and compiles the result.

## Coldfront: model the two tanks in code

Model both drivable tanks for mg_coldfront entirely in code: `cf_tank_w` (Leopard 1A5 class) and `cf_tank_e` (T-55AM2B class), with hull, turret, barrel, roof MG, running gear left/right, wreck, damage stages, skins, LODs, collision hulls and textures.

Read first: `README.md` and `CLAUDE.md`, `COORDINATION.md`, `projects/coldfront-cs2/docs/DECISIONS.md`, and above all `projects/coldfront-cs2/docs/MODEL_SPEC.md`: it fixes axes, scale, pivots, part names, budgets, deliverables and the quality bar. The toolkit is public: clone `https://github.com/skink52/cs2mapping` beside this repo (`create/README.md` "Models and materials", `docs/creation/models.md`).

Work on branch `cloud/coldfront-tanks`, only in `projects/coldfront-cs2/models/tanks/`. If that branch already exists with work on it, stop and say so. Push the branch as you go; no pull request, never `main`. Commit code, `parts.json`, README and the review renders, not the generated meshes or texture sets (`build.py` rebuilds them).

Order: dimensioned grey-box of both tanks and a side by side silhouette sheet; medium shapes; details, UVs, textures, wear; then LODs, hulls, wreck, damage. Players stand 60 to 150 units away, so close-ups at eye height matter most. At least eight look-and-fix rounds on your own renders, and two critiques by an independent reviewer agent that compares proportions with photographs.

Done when `build.py` rebuilds everything from nothing, `check.py` passes, the README states dimensions with sources and open doubts, and the sheets hold up next to Valve's own CS2 models. Finish with a short report: triangle counts, what is approximate, where the renders are. Say "rendered in software", never "works in CS2".

## Coldfront: model the two gunships in code

Model both gunships for mg_coldfront entirely in code: `cf_gunship_w` (AC-130H class) and `cf_gunship_e` (an invented gunship on an An-12-class airframe), with body, propellers (blades and blurred disc), left-side guns, damage states, crash wreck pieces, the gunner station frame, LODs, hulls and textures.

Read first: `README.md` and `CLAUDE.md`, `COORDINATION.md`, `projects/coldfront-cs2/docs/DECISIONS.md`, and above all `projects/coldfront-cs2/docs/MODEL_SPEC.md`: it fixes axes, scale, pivots, part names, budgets, deliverables and the quality bar. The toolkit is public: clone `https://github.com/skink52/cs2mapping` beside this repo (`create/README.md` "Models and materials", `docs/creation/models.md`).

Work on branch `cloud/coldfront-gunships`, only in `projects/coldfront-cs2/models/gunships/`. If that branch already exists with work on it, stop and say so. Push the branch as you go; no pull request, never `main`. Commit code, `parts.json`, README and the review renders, not the generated meshes or texture sets (`build.py` rebuilds them).

They are seen from below and from the left, 3,200 to 7,000 units away, in a banked circle, and must be told apart at a glance by silhouette. Wreck pieces are seen from 60 units. Put the triangles where that matters and render from those real distances as well as close up. At least eight look-and-fix rounds on your own renders, and two critiques by an independent reviewer agent that compares proportions with photographs.

Done when `build.py` rebuilds everything from nothing, `check.py` passes, the README states dimensions with sources and open doubts, and the sheets hold up next to Valve's own CS2 models. Finish with a short report: triangle counts, what is approximate, where the renders are. Say "rendered in software", never "works in CS2".

## Coldfront: model AA guns, launchers, missiles

Model the anti-air guns and shoulder weapons for mg_coldfront entirely in code: `cf_aa_w`, `cf_aa_e`, the anti-tank launchers `cf_at_w` / `cf_at_e`, the anti-air launchers `cf_aa_msl_w` / `cf_aa_msl_e`, their rockets and missiles, empty tubes, and the four-tube rack, with LODs, hulls and textures.

Read first: `README.md` and `CLAUDE.md`, `COORDINATION.md`, `projects/coldfront-cs2/docs/DECISIONS.md`, and above all `projects/coldfront-cs2/docs/MODEL_SPEC.md`: it fixes axes, scale, pivots, part names, budgets, deliverables and the quality bar. The toolkit is public: clone `https://github.com/skink52/cs2mapping` beside this repo (`create/README.md` "Models and materials", `docs/creation/models.md`).

Work on branch `cloud/coldfront-aa`, only in `projects/coldfront-cs2/models/aa/`. If that branch already exists with work on it, stop and say so. Push the branch as you go; no pull request, never `main`. Commit code, `parts.json`, README and the review renders, not the generated meshes or texture sets (`build.py` rebuilds them).

Players stand at the AA guns and hold the launchers in first person: these are the closest-seen models of the map. Real mechanisms (recoil springs, feed trays, handwheels, seats, sights), readable at 40 to 100 units. The gun part must sweep -5 to +85 degrees without cutting into mount or seats: test it. At least eight look-and-fix rounds on your own renders, and two critiques by an independent reviewer agent that compares proportions with photographs.

Done when `build.py` rebuilds everything from nothing, `check.py` passes, the README states dimensions with sources and open doubts, and the sheets hold up next to Valve's own CS2 models. Finish with a short report: triangle counts, what is approximate, where the renders are. Say "rendered in software", never "works in CS2".

## Coldfront: the town house kit

Build the house kit for mg_coldfront entirely in code, so that 37 old-town houses and about 40 others look like a real German border town of October 1987 and not like copies.

Read first: `README.md`, `CLAUDE.md`, `COORDINATION.md`, `projects/coldfront-cs2/docs/DESIGN.md` (art direction, materials, town, performance sections and the look findings in `DESIGN_REVIEW.md`), `docs/DECISIONS.md`, `data/layout_blockout.json` with the buildings' footprints, eave heights and doors, the pictures (in this repo `design/coldfront/`). The pattern for quality and method is the finished guns job on `cloud/models-guns-artillery` (`mv_gunkit.py`, `mv_gunmat.py`, `design/models/guns/REPORT.md`), and `cloud/models-temple-village` for buildings. The toolkit is public: clone `https://github.com/skink52/cs2mapping` beside this repo (`create/README.md`, `create/gen_buildings.py`, `create/gen_kits.py`, `docs/creation/models.md`).

Work on branch `cloud/coldfront-houses`, only in `projects/coldfront-cs2/models/houses/`; report in `comms/coldfront-houses.md`. Push as you go; no pull request, never `main`. Commit code, README, parts list and review renders, not generated meshes or textures.

First ONE finished half-timbered market house, inside the footprint of a real one in the layout: plinth, render with wear, timber frame with pegs and slight sag, eaves, clay-tile roof with ridge and verge tiles, dormer, gutters, chimney, casement windows with glass, curtains and sills, shop front, door with steps, one lit window with a tiled stove and a window seat (a cat will sleep there). It must hold up from 60 units away at eye height (64 u) and from 3,200 u above. Show it to an independent reviewer agent against photographs of the region (Werra valley, Hesse and Thuringia); at least eight look-and-fix rounds.
Then the kit from it: wall bays of 64 and 128 u, corners, storeys of 128 to 144 u, gables, roof pieces, 6 facade types (half-timbered, rendered, slate-hung, brick, 1960s render, East-side grey), 5 tints each, shop fronts, passages, doors 56 u or wider for enterable houses, damaged variants. A function `house(footprint, eave, roof, seed, side, doors, enterable)` that returns placed parts, with a street of ten in a row that shows no two alike.
Limits: a whole house under 6,000 triangles at LOD0 outside, two atlases for the kit, LODs that keep the roof line, simple collision hulls without snag edges, 0 z-fighting. West and East must differ in upkeep and colour, not in quality.

Done when the build runs from nothing, checks pass (bounds, open edges, overlaps, coplanar faces, budgets), the README says how the map generator calls it, and the pictures stand beside Valve's own towns. Finish with triangle counts, what is approximate, where the renders are. Say "rendered in software", never "works in CS2".

# Second round (23 Dec 2026, morning)

The first grey build compiled and runs in CS2. What it lacks is the finished look. Order of importance: **1 Market and church, 2 Border crossing and Line House, 3 Roundhouse, rail yard and trains**, then the rest in the order below.

**The same for every job of this round.** Read first: `README.md`, `CLAUDE.md`, `COORDINATION.md`; in `projects/coldfront-cs2/`: `docs/DESIGN.md` sections 1, 2, 3, 5, 12, 13, `docs/DECISIONS.md`, `docs/MODEL_SPEC.md` (axes, scale, pivots, quality bar, deliverables), `docs/LAYOUT_CHANGE_1.md`, `tools/gen/PLAN.md` (how the map generator works) and the finished house kit on branch `cloud/coldfront-houses` (`models/houses/README.md`): use its textures, its export and its checks where they fit, do not build a second kit.
`data/layout_blockout.json` is law: positions, footprints, heights, doors, ways and cover were measured for sight lines, tank lanes and bot paths. Never move a wall, close a way or add cover; what a man or a hull touches keeps its size to 4 u. If a place cannot be built as drawn, say so in the report and leave it.
Work only on your branch and in your folder; report in `comms/<branch topic>.md`. If the branch already holds work, stop and say so. Push as you go; no pull request, never `main`. Commit code, README, parts list and review renders (JPG), not generated meshes or textures. No game files, no downloaded models, no personal details. Say "rendered in software", never "works in CS2".
Method: dimensioned grey-box first, one hero piece to the end before the rest, then look and fix, at least eight rounds, with an independent reviewer agent that compares with photographs of the time and region (Werra valley, Hesse and Thuringia, autumn 1987; words only, no copied pictures). Eye height is 64 u, players stand 60 to 150 u away; the gunship looks down from 3,200 u and zooms to a field of view of 20 degrees.
Hand over: `build.py` that remakes all from nothing, `check.py` (bounds, open edges, coplanar faces, overlaps, faces turned inside out, budgets, collision hulls without snag edges), and `place.py` with one call `place(layout)` that returns `[{part, pos, yaw, scale, solid}]` in map coordinates, so that the generator only has to walk the list. Distance models on everything over 1,000 triangles. Textures are our own, 1024 or smaller except heroes, shared atlases.

## Coldfront: market and church

Build flag site C of mg_coldfront in code: the town hall (`N1` and its neighbours by the layout), the church of 1,050 u with its porch tower, open nave and choir, the market square and the broken white border wall that cuts it in two. Branch `cloud/coldfront-market`, folder `projects/coldfront-cs2/models/market/`.

This is the middle of the map and its first picture. Church: rubble stone with dressed corners, tracery windows, slate spire, clock stopped at 5:47, bell openings with louvres, timber roof inside, pews pushed aside, choir with the stair to the salt cellar, two walls shot open. Town hall: half-timber on a stone arcade the flag stands under. Border wall: 140 u, white concrete with a round top, five gaps with bent steel, East side raked and bare, West side painted (own drawings, no real slogans or people).
Then the square: fan sett, gutter and kerb, well, market stalls half set up, bus and lorry across the street gates, the two gate rooms, the Vault (pillars, salt crust, two rows of lamps). Budgets: church under 45,000 triangles at LOD0 in 6 or more parts that can be hidden one by one, square dressing under 90,000 in all, 3 atlases.

## Coldfront: border crossing and Line House

Build flag sites E and B in code. E: customs and barracks block, search garage, guard house, canopy over the lanes, booths, barriers, slab road with tar joints, watchtower, hedgehogs, concrete slaloms, lamp posts. B: Line House (a water mill with the border painted over its kitchen floor and laid table), mill wheel that turns (own pivot, part of its own), weir, salt bridge with hump, parapets and arches, quay. Branch `cloud/coldfront-border`, folder `projects/coldfront-cs2/models/border/`.

E must feel cold, exact and shabby: prefabricated concrete, grey render, lamps at equal distances, a line painted on the ground, open car boots, a suitcase, a stamp still inked. B must feel old and warm, cut in half by paint. The bridge is where a tank drives into the circle: its deck, hump and ramps keep the layout's shape exactly, stone by stone only where nobody drives. The border strip between the sites (panel wall, mesh fence, control strip, dog run posts, signal wire) as a kit of 64 and 128 u pieces along the layout's `border` lines. Budgets: E under 80,000 triangles at LOD0, B under 80,000, strip kit under 600 a piece.

## Coldfront: roundhouse, rail yard and trains

Build flag site D and everything on rails in code: roundhouse with three stalls in a brick arc, turntable with the jammed works locomotive (900 mm gauge, 270 x 90 u, height 130), signal box with a lit upper window, goods shed, water tower, coal stage, conveyor over the tank road, rail bank with ramps; the night train (two coaches 688 x 146 u with lamps lit and curtains, seen from 40 u) and the freight wagons of `railcars` (sizes in the layout: covered, open, salt hopper, tank wagon). Branch `cloud/coldfront-rail`, folder `projects/coldfront-cs2/models/rail/`.

The coaches and the locomotive are the heroes: rivets, vents, bogies with springs, brake pipes, door handles, enamel plates with invented numbers. Tanks use the wagons as moving cover, so their collision is plain boxes. Track: rails, sleepers, chairs, points and buffer stops as a kit that follows a line, with weeds and oil. Budgets: a coach under 14,000 triangles at LOD0, a wagon under 6,000, the locomotive under 12,000, the roundhouse under 30,000.

## Coldfront: the estate farm and the field edges

Build flag site A in code (manor, great barn with open timber roof, stable, sheep shed, gateways, chestnut tree, dung heap, milking scene with steaming churns) and the kit of field edges every road needs: rubble banks, slab walls, silage clamps, wood stacks, hedge feet with nettles, field gates, haystacks, the orchard. Branch `cloud/coldfront-farm`, folder `projects/coldfront-cs2/models/farm/`.

The cover pieces in the layout (`cover`, about 220) are places and sizes: give each kind of size at least three looks, so that no shape stands more than three times along one road. Trees and plants without a light outline against the sky, no plain crossed cards near paths. Budgets: site A under 80,000 triangles at LOD0, a bank of 128 u under 700, the chestnut under 9,000.

## Coldfront: vehicles and street dressing of 1987

Build in code the parked vehicles and street things of both sides of the border: two West saloon cars, one estate car, one delivery van, one lorry; two small East cars with two-stroke looks, one East lorry, one coach bus; bicycles, moped, tractor with trailer; phone box, post box, bus stop, street lamps (two West types, one East), advertising column, bins, benches, planters, manholes, shop signs, road signs, town sign. Branch `cloud/coldfront-street`, folder `projects/coldfront-cs2/models/street/`.

Invented makes and plates; proportions of real ones from their dimensions. Each vehicle in clean, dirty and burnt; doors and boots that can stand open; interior readable through the glass. Sizes from the slots in the layout (`cover`, `props`). Budgets: car under 9,000 triangles at LOD0, lorry and bus under 14,000, lamp under 900. One paint material with a mask, so that a tint gives the colour.

## Coldfront: the white mountain, the mines and the far land

Build the 3D sky in code: the potash heap (3,000 u high, 3,900 u radius at map scale, five benches, gullies every 500 to 900 u, grey rain streaks, conveyor bridge with one lamp at the crest), headframes of Shaft I and II, potash mill, pylons, forest edges, far villages with a church each, fields with tracks, the river valley. Branch `cloud/coldfront-mountain`, folder `projects/coldfront-cs2/models/far/`.

This is the picture people will remember. The heap must stand 10 or more lightness steps from the sky from both first-look places and must not look like a paper hat. Modelled at 1/16 for the 3D sky; at most 120,000 triangles for all of it, no part finer than 2 u at that scale. Render it from the five camera places in DESIGN section 12 with the planned light and fog, and from the gunship's circle.

## Coldfront: ground, roads and water materials

Make in code the ground textures of mg_coldfront with their blends: fan sett, small sett, slab road with tar joints, worn asphalt with patches, wet meadow, ploughed field, stubble, mud with track prints, ballast with oil, cobble worn to mud, gravel, salt dust, river bed. Branch `cloud/coldfront-ground`, folder `projects/coldfront-cs2/models/ground/`.

Colour, normal, roughness, height for blending; 1024 at 128 u or 2048 at 256 u for heroes; no visible repeat over 1,500 u from the gunship (macro variation map); the average colours of DESIGN section 12 within 3 Lab steps, because uniforms were checked against them. Also decals: track marks, puddles, oil, leaves, gutter dirt, kerb stains, the painted border line. Deliver the material sheets in the form the PC can turn into `.vmat` (a table: name, maps, tiling, blend partner), and a rendered board of each: eye height, grazing light, from 3,200 u above.

## Coldfront: engines, guns and voices of the machines

Make in code (synthesis and layering, no samples of unknown origin) the sounds stock CS2 does not have: diesel tank engines of two characters with idle, low, middle and full load as loops that cross-fade, track clatter by speed, turret whine, 105 and 100 mm gun near and far, shell in flight, hit on armour (stopped, went through, slid off), autoloader-free reload by hand; gunship propellers near and far with the slow beat of a circling aircraft, 25, 40 and 105 mm guns heard from the aircraft and from the ground, incoming shells, flares; siren, bells, mill wheel. Branch `cloud/coldfront-sound`, folder `projects/coldfront-cs2/sounds/`.

Code that writes 48 kHz mono WAV files with exact loop points, a table for each event (loops, layers, distance curves, volume), peak and loudness checks, spectrograms in the report. The event names and what the script asks for are in `docs/SCRIPT.md` and `tools/cf_sounds.py`. Listening is not possible in the cloud: compare spectrograms with written descriptions and give three variants where in doubt. Mark clearly what a person must listen to first.
