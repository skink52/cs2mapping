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
