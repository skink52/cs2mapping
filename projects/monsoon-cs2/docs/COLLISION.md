# mg_monsoon: prop collision (overhaul 2 point 8, collision track, 16-17 Dec 2026)

skink52, playtest 3: "collision around the buildings near A flag is dodgy", and the sandbag props. Overhaul 2 left row 8 PARTIAL:
32 models with hulls more than 10 u off the drawn mesh, 3 sham doors, solid bunker interiors. This page says what was wrong, what
changed, how it is checked, and what is left. The numbers are measured on the written models; the fitted hulls of overhaul 2 are compiled since mv-0.9.

**Playtest 10 (24 Dec 2026; simulated, not seen in CS2): no player clip inside the play area.** skink52: "the blocking clips ruin immersion", "invisible barriers are boring".
- `World.inner_clip()` writes nothing; the volume still counts for what is placed after it, so nothing else on the map moved. `MV_INNER_CLIPS=1` writes them again.
- Gone: over every sandbag wall, along the US bag ring, in the wire, inside the PAVN palisade, across its gun ports, over its gate posts, over hut roofs, pig pens, the quad .50 and the parked M113,
  the filled gaps in the firebase and the camp.
- Rock towers and boulders: the clip lies on the rock's own outline (`mv_rockclip.py`), not up to 130 u in front of it.
- Left: the map's edge behind the foot line, the lip of the waterfall, the tops of ruined walls and breaches from 96 u up (flush with the stone), slim trees' trunks (as wide as drawn).
- The barbed wire slows and cuts (script, `47_wire.js`).

**25 Dec 2026 (not seen in CS2): the rice sacks are solid.** skink52: the sacks near the well "lack collision". Every pile in the village, the farms, the camp and the temple is `solid 6` now, under the
eaves too (`SACK_PILES` in `mv_dress_mil.py` / `mv_dress_temple.py`; `MV_SACKS_SOLID=0`: as before). Valve's models carry 1-12 convex hulls that follow the sacks; no hull of ours is needed. A single sack on
the ground (9 u) stays without. `check_play.py` knows the hulls (`SACK_HULLS`), so its walks and spawn checks see them.

**Overhaul 7 (22-23 Dec 2026; simulated, not seen in CS2).**
- The rebuilt village, base and bridge models keep their old hulls. `MV_TV_COLLISION=1`, on in the PC's build and read when the models are built, changes two: `bridge_pier` 1 -> 4 hulls (it was solid in its top 5.5 u only) and
  `school` 18 -> 14 (four hulls hung in the air). A full map with it was checked: nothing new fails.
- Fitted now: `m3_tripod`, `m63_mount`, `dshk_mount`, `howitzer_m102` (7, 8, 8 and 50 hulls). The wreck engine is refitted by hand after every build: `python hull_fit.py fit c123_engine`. The crash hulks of our own need the same once `MV_OURS` names them.
- `build_prop.py` leaves out hull pieces under 1 u3, at which the hull builder stopped.
- Story scenes, near-field weeds, karst plants, creepers and the new briefing room props have no collision.


## What was wrong

- **Single hulls round concave things.** A tank in one convex hull 164 u off its turret, a sandbag horseshoe with a solid inside, the
  bunkers solid behind their open backs, every hut a box with walls 24-44 u proud of the wattle.
- **The GMod "hulls": N conversions were one lump.** `gmod_assets.py` wrote N slabs into ONE hull SMD with `import_mode "SingleHull"`;
  CS2 makes one convex hull round every vertex of such a file (the same thing check_play found on an arch, 12 Nov 2026). Both offline
  checks read the slabs as separate pieces, so they under-reported. Root gotcha: docs/reference/cs2-gotchas.md.
- **Doors a player box cannot pass.** CS2's player is a 32 x 32 u box square to the WORLD axes; across a door turned by angle a it is
  32 x (cos a + sin a) wide, 45.3 u at 45 degrees. The 44-u hut doors blocked a player at a yaw of 40 (the farm by flag A). The school
  door was a dark card with a leaf drawn swung open: it read as open and was solid.
- **Bunkers dug 24 u in with the terrain cut** in whole 32-u cells: a jagged pit (130 x 82 u in the large one) and dressing under the
  ground round it. Huts placed on slopes had their doorstep above the floor or the lintel below head height.

## What changed

| Area | Change | File |
|---|---|---|
| Hull fitting | New `tools/hull_fit.py`: convex pieces fitted to the drawn LOD0. On a 2-u voxel grid, air a 12-u ball reaches from outside counts as air a player can get into; pieces are split until none reaches more than 4 u into that air up to 96 u over the ground (8 u to 140 u, 12 u higher), and each final piece is the hull of the real surface samples it covers, so nothing drawn is walk-through. Leaves, nets, decals and cut cards are left out. One SMD per piece. `check`, `fit`, `split`, `selftest` | tools/hull_fit.py |
| Specs | `hulls='fit'` or `{'max': n, 'tol': u, 'ground': z}` in a build_prop spec, `"hulls": "fit"` / `{"max": n}` in gmod_assets.json. 70 models fitted: FIT_HULLS in p_base, p_village, p_bridge, p_temple, p_wreck, p_arty, p_guns; 14 GMod items. A rebuild or a re-convert gives the same hulls as an in-place fit | build_prop.py, gmod_assets.py(.json), p_*.py |
| Multi-slab fix | `gmod_assets.py` writes one file per slab now; `hull_fit.py split` re-wrote the 8 conversions left on "hulls": N (hip, hip_slick, huey, hind upper bodies, heli_wreck and its _dyn, m114, pbr_mcv, lssc_boat) as one file per piece without a re-convert | gmod_assets.py, hull_fit.py |
| Huts | Doors 44 -> 56 u (`p_village.DOOR_W`); stilts down to -40 so a lifted hut shows no gap; the low table moved out of the door lane. Placement: `World.hut_floor` puts the floor at least 4 u over the highest ground inside, the lintel at least 82 u over the doorstep, and turns the door (0 / 180 / +-90) until the doorstep is within 16 u of the floor; a hut with no such side is skipped and logged. A 36-u keep-out on the doorstep for later dressing. The roof-cap player clip is measured from the hut's origin (the stilts now reach -40, which would have dropped it to head height inside). The farm's hooch_c moved 40 u (its back was 30 u into a bank) | p_village.py, mv_places.py |
| School | Shut on purpose: two closed plank leaves in a frame, a bar across them on brackets, a padlock. Not walked by the door check | p_village.py |
| Bunkers | Floor on the ground (no terrain cut: `mv_places.BUNKER_DUG = False`), plank floor with duckboards, the slit 36-64 u (a standing player's eyes), the open back 52 -> 64 u, dressed inside (bench, shelf with ammo cans and a PRC-25, cans by the slit, jerry can, lamp over head height, MG pintle post in the large one), 90-95 fitted hulls. LODs redone (lod_decimate) | p_base.py, mv_places.py |
| Checks | check_play 12: hulls read the way CS2 builds them (one convex hull per SingleHull file); door walks into the room with a world-square box; fails on a sham door and on a fitted model whose placed hull is more than 10 u off the drawn mesh, measured in 3D and only where it faces air reachable from outside (a slice alone read a hull top 4 u over a flat cart bed as 43 u, and the seams between fitted pieces as walls); `--focus x,y,r` or `--focus a,900` lists every building near a point with its hull gap, door and snags. hull_fit `check --strict` fails a fitted model over 8.5 u of invisible wall or 1 % walk-through unless it is in KNOWN_RESIDUAL with its reason. mv_mesh_audit `--hulls --strict` holds fitted models to 1 % walk-through and 20 % far surface | check_play.py, hull_fit.py, mv_mesh_audit.py |

## How to run the checks (from the project folder)

```
python -I tools/hull_fit.py selftest                          # 30 s: a hut with a doorway and a crate
python -I tools/hull_fit.py check --strict                    # about 15 min: every fitted model, exit 1 on a regression
cd tools && python mv_mesh_audit.py --hulls --strict          # 5-10 min
cd tools && python check_play.py ../out/addon/maps/mg_monsoon.vmap --only 12 [--focus a,900]   # 1-2 min on a cached scene
```

## Numbers (generated: measured on the written models, nothing compiled)

Invisible wall = worst depth a hull reaches into air a player can get into (u); open = share of the drawn surface outside every hull.

| Model | hulls before -> after | worst wall u | walk-through |
|---|---|---|---|
| gp_tent | 3 -> 37 | 78.1 -> 4.5 | 5.3 % -> 0 |
| bunker_large | 4 -> 90 | 58.0 -> 6.6 | 13.9 % -> 0 |
| bunker_small | 4 -> 102 | 54.0 -> 6.0 | 14.7 % -> 0 |
| school | 7 -> 18 | 47.4 -> 0 | 11.6 % -> 0 |
| sandbag_cover | 1 -> 18 | 46.0 -> 0 | 0 -> 0 |
| t54 | 1 -> 57 | 43.2 -> 8.2 | 0.2 % -> 0 |
| m113 | 1 -> 37 | 41.6 -> 4.5 | 0 -> 0 |
| m35 | 1 -> 89 | 31.3 -> 18.4 (KNOWN_RESIDUAL) | 0 -> 0 |
| market_stall | 5 -> 14 | 33.3 -> 0 | 48.9 % -> 0 |
| hooch_a / b / c | 12-13 -> 46 / 41 / 68 | 14.0 -> 4.5 / 0 / 0 | 29-30 % -> 0 |
| truss_span | 4 -> 103 | 26.0 -> 25.6 (KNOWN_RESIDUAL) | 17.8 % -> 0 |

The full table (70 models) is in out/scratch_collision (check_before.json, check_after.json, check_strict.json).

On the current vmap (placements from before this track), check_play 12 over all 151 buildings: placed hulls more than 10 u off the
drawn mesh on 0 models except m35 (10.6 u, its KNOWN_RESIDUAL); before: 32 models, up to 164 u. Sham doors 3 (the three old hut
placements the new rule lifts, turns or skips); snags 274 (286 before). hull_fit `check --strict`: 70 models, all within limits.

## Left open

- **Overhaul 3 integration (17 Dec 2026):** log_fallen and supply_crate are fitted now (`p_jungle.FIT_HULLS`, 13 hulls each, 0 wall,
  0 walk-through). The sandbag walls stay on one hull each: measured 4.5-8.0 u worst wall, 0 walk-through, inside the strict limit. The
  regenerated map: sham doors 0, snags 247, check_play clean ([OVERHAUL_3.md](OVERHAUL_3.md)).
- **Residuals kept on purpose** (hull_fit.KNOWN_RESIDUAL): m35 cab back panel round its window; khmer_tower above 160 u; truss_span top
  bracing at 150 u; c123_fuselage top; pbr gunwales and canopy frame.
- **The dynamic helicopters** got the split (5 / 5 / 4 / 5 pieces) but no fit: a moving prop with 60 pieces is a cost nobody measured.
- (Done since: the map was regenerated and compiled many times.) **Needs the vmap regenerated** for the hut placement rule, the doorstep keep-outs, the bunker floors and the farm move; check_play 12
  reads the placed props, so the door results on the current vmap still show the old placement.
- **Needs a walk in game**: whether 60-100 hulls per building cost anything measurable, whether a player still snags on a
  4-u lip, the door feel at a 45-degree yaw.
