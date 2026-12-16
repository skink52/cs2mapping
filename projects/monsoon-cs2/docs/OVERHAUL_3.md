# mg_monsoon overhaul 3 (17 Dec 2026): perf, collision, balance

AI-generated (Claude) for skink52. Script version **mv-1.0.1** after the fix pass (mv-1.0 at integration). **Read the Fix pass
section first**: a reviewer found 21 problems in the integration below, and some of its figures and claims no longer stand. Three tracks worked in
parallel on what overhaul 2 left open: performance (point 11), collision (point 8) and the bots-only balance (fix pass row 11). An
integration pass then rebuilt the changed props, regenerated the map, ran every check and wrote this page.

How far each item was checked, in the words of `docs/reference/compatibility.md`. **Nothing here was compiled, deployed or seen in
CS2, and nothing was committed.**
- **unit tested**: a tool's own self test (`hull_fit.py selftest`).
- **simulated**: the script on the mock engine (`test/mock.mjs`, `mock_heli_sim.mjs`, `sim_balance.mjs`).
- **generated**: the generators ran and the offline checks pass on what they wrote.

Track write-ups: perf [SKYBOX_PERF.md](SKYBOX_PERF.md) "Overhaul 2 perf track"; collision [COLLISION.md](COLLISION.md); balance
[SCRIPT.md](SCRIPT.md) "Fix pass 2 balance".

## Tracker

| Track | What changed | Before → after | How far checked |
|---|---|---|---|
| **Perf** (point 11) | Our own LOD chain for the 6 stock banyans (`tools/lod_banyan.py`: the stock mesh decompiled, LOD0 and physics unchanged, trunk and branches cut by edge collapse to under a pixel at about 800 u, leaf cards whole), placed in place of the stock banyans by `mv_places` (`MV_BANYAN_LODS=0` turns it off). Hidden faces cut from the 8 sandbag walls (`p_sandbag_mv.cull_hidden`; hulls byte-identical). check_world 10 now counts the LOD each prop draws at its distance (`tools/lod_stock.mjs` reads the stock chains) | Drawn with LODs, avg / max of 7 eye points: **11.02 / 12.78 M → 7.77 / 9.06 M** (goal avg < 8, max < 10: met only if CS2 switches at 25 u per threshold unit; fix pass: 8.33 / 9.66 M after the banyan LODs were made exact, and 9.96 / 11.83 M at 50 u per unit, 10.58 / 12.01 M scaled by size: **not met**, see Fix pass). LODs at half the distance 9.91 / 11.31 → 6.79 / 7.79 M; fade ignored 12.12 / 13.58 → 8.65 / 9.90 M. Old measure (every prop at LOD0 at any distance) 15.59 / 17.44 → 14.90 / 16.68 M (not met; it cannot credit a LOD). LOD0 18.77 → 18.00 M; sun-shadow casters 9.89 → 9.02 M. Per eye (A, B, C, D, E, CT, T): 7.34, 8.91, 7.80, 9.06, 8.35, 7.04, 5.87 M | generated (final map, check_world 10). The 25 u per threshold unit switch scale is an assumption, not measured in CS2; whether CS2 applies the prop_static fade is not seen |
| **Collision** (point 8) | `tools/hull_fit.py`: convex pieces fitted to the drawn LOD0 (no piece more than 4 u into air a player can reach below 96 u; nothing drawn walk-through), one SMD per piece. 72 models fitted (70 by the track, `log_fallen` and `supply_crate` added here). GMod "hulls": N conversions split one file per piece. Hut doors 56 u, bunkers enterable with the floor on the ground, a hut placement rule (lift / turn / skip), the school door shut on purpose. check_play 12 reads hulls the way CS2 compiles them, walks doors with a world-square box and fails on a sham door | Models with placed hulls more than 10 u off the drawn mesh 32 (worst 164 u) → 1 (m35, 10.6 u, a known residual). Sham doors 3 → **0**. Snags 286 → **247**. Fitted models 0 % walk-through; `hull_fit check --strict`: 72 models, all within limits. log_fallen 24.4 u wall / 11 % walk-through → 0 / 0; supply_crate 15 % → 0 | unit tested (hull_fit selftest), generated (fits measured on the written models), simulated (check_play 12 door walk on the final map) |
| **Balance** (fix pass row 11) | The overhaul-2 cause was wrong: three helicopters a side gives 64 % on 80 seeds. The cause: an AI helicopter crew costs its side bots on the ground. `CONFIG.HELI_MODELS.apache.AI = { HELI_GUNNER: false, PILOT_GUN: true }`: a bot flies the Apache alone and fires the chin gun himself (the gunner bot stays in the infantry). An AI gunner whose helicopter is shot down is released at once (he stood at the base up to 60 s). A human gunner is unaffected; a human **pilot** got no bot gunner in mv-1.0 (fix pass: he gets one again, as before mv-1.0) | Bots-only T win (default 40 seeds) **65 % → 50 %** (20 : 20, tickets T - CT 3 ± 22); mixed 53 % → 53 % (unchanged: the mixed set has no AI roles). Second seed set (`seed0=1001`, 40 seeds): bots 57 %, mixed 60 % (40 seeds move a rate about 8 points by chance; the track's 80-seed set-2 figure was 61 %). Pooled over 220 rounds of the track's runs: 56 %. Script 0.112 ms per tick (was 0.117) | simulated |

## Fix pass (17 Dec 2026, after the review)

A reviewer checked the integration and reported 21 findings. Each one was checked against the code. 20 were confirmed and fixed (2 of
them only partly). The precise test (finding 9) disproved one of finding 9's spots. Finding 17 was right but changed nothing. The props
were rebuilt and the map was regenerated once (backup `out/mg_monsoon_pre_ov3_fix.vmap`), then every check was run again. Logs are in
`out/logs/ov3fix/`. Script **mv-1.0.1**. Nothing was compiled, deployed or committed.

| # | Finding | Verdict | What was done | How far checked |
|---|---|---|---|---|
| 1 | The "goal met" perf result rests on 25 u per LOD threshold unit, applied to every model alike | **Confirmed.** The budget at 50 u per unit is 9.26 / 10.94 M on mv-1.0 | check_world 10 now also prints a doubled-unit line and a size-scaled line (unit x bounding radius / 68, for every LOD'd model), and labels its total as prop_static only. The docs now say "met only if 25 u per unit". A calibration walk was added to Playtest 5 | generated. Final map: **8.33 / 9.66 M** at 25 u, 9.96 / 11.83 M at 50 u, 10.58 / 12.01 M size-scaled: the goal (avg < 8, max < 10) is **not met** in any case. CS2's real switch distance is still unmeasured |
| 2 | `transfer()` re-interpolates the attributes of every LOD1 vertex, even one that did not move (colour and wind masks drift, normals change) | **Confirmed** | A LOD1 vertex within 0.01 u of a LOD0 vertex now copies that vertex's attributes exactly: the same chart first, then the best normal match. Only moved vertices are interpolated. Each LOD's audit in `banyan_lods.json` has a limit (colour p95 ≤ 0.02, normal p95 ≤ 5 deg), and the run exits 1 on any FAIL. A stale `medium_03_lod1.dmx` an earlier run left behind is now removed | generated: on the coincident vertices, colour p95 0.0 (max 0.89 on a single seam vertex) and normal p95 0.03 deg (max 0.04). GPU A/B (moderngl, `out/scratch_ov3fix/lod_ab.py`, sheets in `out/scratch_ov3fix/lod_ab/`) at the switch distance: the lit image changes on 0.7-3.0 % of the tree's pixels by more than 8/255 (cut twig edges); the colour masks change on 9-16 % (moved vertices on thin branches). Wind sway needs the in-game check |
| 3 | Ground cover reshuffled map-wide, not "only the camp" | **Confirmed in its mechanism.** The jungle pass drew everything from one random stream, and several draws were conditional | Every jungle pass below the canopy now has its own RandomState: palms, groves, understorey, ferns, ravine, grass, reeds, and rice per paddy. Each draws its numbers for a candidate before any test can reject the candidate, so a change to one pass or to any other place no longer moves the rest. The canopy is unchanged (all 858 banyans in place) | generated. This regenerate reshuffled ground cover **once more** (against mv-0.9: grass 11 of 1,291 in the same place, ferns 324 of 963). Totals: grass 1,291 → 1,235, ferns 963 → 973, foliage 813 → 796, palms 251 → 276. Grass within 800 u of D: 67 (mv-0.9) / 59 (mv-1.0) → 54. Largest drop in a 1,000-u cell: 13. From now on it is stable |
| 4 | "100 % winding" is true by construction; position deviation is p95 only (spurs can vanish) | **Confirmed** | The audit reports faces dropped for winding (4-334 per LOD), open edges before and after (each LOD has fewer), and the maximum deviation, capped at 4 px at the switch distance (MAX_PX); an edge collapse beyond the cap is rejected | generated: max 1.2-5.7 u (1.3-2.2 px), 0 FAIL. Cost: the LODs keep more triangles (see 1) |
| 5 | The budget leaves out the 3D skybox (about 2 M) and terrain and world meshes | **Confirmed** | The label says so, and the 3D skybox is counted separately (`sky_review.py budget`): **1.93 M**, all of it single-LOD stock banyans | generated. Swapping the skybox banyans for the copies is still open |
| 6 | Nothing stops a map compile against a banyan copy that failed to compile | **Confirmed** | `lod_banyan.py --check-compiled` (exit 1 if any copy has no `.vmdl_c` in the game addon), added as BUILD.md step 10b before the map compile | unit tested by running it: 6 of 6 missing now, as expected before the compile |
| 7 | The bunker lamp hangs at head height (61 / 67 u over the floor) | **Confirmed** | A 6-u ceiling lamp at H - 10 (bottom 80 / 86 u over the floor). check_play 12 sweeps every DOORS room on an 8-u grid for an obstacle in the head band (46-72 u) with the floor clear 16 u round the spot | generated: no hull piece hangs under 76 u in either room; the sweep finds 0 on the final map |
| 8 | The hut roof-cap clip is an invisible ceiling 78 u over the floor | **Confirmed** | `World.roof_clip()`: two sloped clip prisms on the roof's own pitch, from the eave over the hull. check 12 flags a clip ceiling where a jump (72 + 54 u) meets a clip before anything drawn | generated: the old cap gives 187 + 108 such spots at flag A on mv-1.0's map; the final map gives 0 |
| 9 | The pocket result relies on PADW 12 (blockers widened 12 u, the player is 16 u) | **Confirmed, partly.** Of the reviewer's spots, (2792, -2704) and (3080, -3608) were real. The tunnel mouth (2789, -2441), `mv_tunnel_5` and (480, -2680) all walk out (crouched, which the PADW 16 graph cannot model) | check 1 now builds the graph at PADW 16 too, and every pocket of either graph goes to a precise flood. The precise flood moves a 32 x 32 player box (crouched, 54 u) on a 4-u grid against the real triangles, with a step of 18 and a jump of 54 (jumps land up to 24 u ahead). It also walks off an edge and lands up to 24 u on. It escapes to the window edge or onto the main walkable world, and decides every pocket: a confirmed STUCK fails. POCKET_FILL got 5 cells (the FSB sign dip, the latrine, the drums at pit 2) | simulated (check_play on the final map): 14 spots flooded, **0 stuck**: 4 with no room for a player box (the fills), 1 a jump gets out (among the east bunker's crates), the rest walk out. On mv-1.0's map the flood still finds (3080, -3608) stuck |
| 10 | No check asserts that the interiors are walkable or on the nav, and the graph disagrees with the door walk | **Confirmed** | Each DOORS room's stand spot is a target in check 1 and in check 9's on-the-nav list. raster() limits a sloped blocker to its real z inside the widened cell. A room the 16-u grid cannot enter (a 56-u door at 40 degrees is a 1-cell diagonal strip) goes to the precise flood, and check 9 takes the same verdict where no NONAV box covers the room | simulated: both farm-style hooch_a rooms (yaw 40) walk out in the precise flood; rooms off the nav: 0 |
| 11 | NONAV covers village hut interiors | **Confirmed** | `mv_places` records every hooch and bunker interior (`sites['interiors']`, in world_sites.json); `nav_play_mask` keeps a disc of its half-diagonal + 12 u open | generated (check 9 as row 10) |
| 12 | The GP tent and FDC are sham doors (dark plate drawn as an opening, solid hull) | **Confirmed** | FDC: the CONEX doors closed, with 4 locking bars, keepers and handles. GP tent: two canvas leaves laced shut, the cots taken out. check 12 lists any 'interior'-material plate over 600 u² on a vertical face at walk height | generated: 0 plates on the final map |
| 13 | The FDC plotting table blocks the porch, with its legs in the sandbags | **Confirmed** | The table is turned along the porch (local x 43-139, |y| ≤ 30 inside the bags' 35.7) and pushed against the shut CONEX doors: no legs in the bags, no slot behind it. The board is used from the porch front | generated (no pocket there in check 1) |
| 14 | hooch_c's loft ladder is solid but cannot be climbed, and pinches the table | **Confirmed** | The ladder is removed; the loft stays as storage (it is under the roof anyway) | generated: no ladder hull pieces |
| 15 | The snag ring has blind spots (world box, a 20-u gap, too few models) | **Confirmed** | The ring is laid in the prop's local frame around its hull bounds at 17 / 28 / 44 u, and leaves out the prop's own hull. COLL_MODELS adds the sandbag walls, the angled walls, rocket_tripod, quad50 and culvert_bunker | simulated: snags 247 → 543 (more are seen, not made; listed, not fixed). The wall-top caps and pocket columns beside the sandbag walls and the quad .50 mount are deliberate clips: listed with pig_pen's, not failed |
| 16 | rocket_tripod, quad50_gun and culvert_bunker carry boxy hulls | **Confirmed** | All three are in FIT_HULLS (p_arty, p_guns, p_base): 11, 9 and 39 pieces | unit tested / generated: `hull_fit check --strict` 75 models, all within limits |
| 17 | The door walk uses a 30-u box, not 32 | **Confirmed; it changes nothing** | r = 16 | simulated: doors still all open |
| 18 | A human Apache pilot lost his bot gunner (docs said humans were unaffected) | **Confirmed** | `soloAI(h)`: HELI_GUNNER false applies only while a bot flies the Apache or nobody does. aiGunSpot, held seats and the gunner budget all use it. Comments, OVERHAUL_3 and TESTING_MONSOON line corrected | simulated (mock suite; review2 now runs with the human pilot's bot gunner) |
| 19 | A gunner released from a dead airframe is replaced at once by another on the same airframe; releases are over-counted | **Confirmed** | aiGunSpot skips dead and crashing airframes; `aiSeatTry` marks `boarded`; `aiGunnersReleased` counts only gunners who had boarded (`aiGunnersUnboarded` the rest) | simulated: 4-player run "gunners released 2 (+0 never boarded)" |
| 20 | No mock assertion covers the new AI code | **Confirmed** | test/mock.mjs (not mock_point_script) now fails if: an AI gunner sits on a dead or crashing airframe longer than one director tick + 0.5 s; a side has more AI gunners than GUNNERS; it has more than GUNNERS - 1 emplaced AI gunners while a bot flies the solo Apache; or a bot flies the solo Apache for 60 s with 0 chin-gun ticks | simulated: 4-player run 389 s bot-flown, 4,437 chin-gun ticks, PASS |
| 21 | 40-seed balance sets are noise; the helicopter-life MISS and flag D were not reported | **Confirmed** | Bots-only, now 240 rounds on three disjoint seed sets: seed0 101 x 120: 56 % (67 : 53, tickets T - CT +22 ± 13); seed0 1001 x 40: 57 % (+13 ± 25); seed0 3001 x 80: 54 % (+21 ± 17). **Pooled 55 % (133 / 240), tickets about +20 ± 10**: a small T lean, about 2 standard errors. Mixed: 53 % / 60 % / 49 %, pooled 53 % (127 / 240). MISS lines: bots helicopter life median 53-60 s (band 60-180), flag D 2.2-2.5 changes a round in bots-only (4.6 mixed) | simulated |

Harness fixes found by the reruns (test/mock.mjs only):
- **review3:** the leash set piece threw a bot out of the map that a human was playing (a bot takeover). The script ticks the human's record, not the bot's, so no leash could bring it back. Bots under takeover are now skipped.
- **review2:** "pilot back on his pad" grabbed a helicopter in a round that was just ending. The new round's helicopter objects replaced it, and the old one froze in mid-air. The piece now waits for a live round and holds the tickets.

Both pieces were exposed because a human Apache pilot gets his bot gunner again (row 18), which changes which bot is free and how the tickets run.

### Tests (fix pass, final tree)

| Command | Result |
|---|---|
| `build_all_props.py` hooch_c, bunker_small, bunker_large, fdc_bunker, gp_tent, rocket_tripod, quad50_gun, culvert_bunker; `lod_decimate.py` on the bunkers, FDC, tent and culvert | 0 failed (17 min) |
| `lod_banyan.py` | exit 0, 0 FAIL. Triangles: large_01 24,847 → LOD at t100 17,035; medium_01 14,057 → 7,651 / 5,525; medium_02 14,141 → 8,794; medium_03 no LOD (10,613); small_01 5,039 → 3,869; small_02 4,559 → 2,035 |
| `make_map.py` (once) | 1,391 s (machine shared with the balance runs), 7,850 entities, `user_edits.json` `[]` |
| `check_mesh.py` | 1,916 meshes, 0 bad |
| `check_world.py` | clean (contract 469 names, 0 wrong; 0 off the ground; 0 overlaps; spawns 0 bad; 0 models missing; probes 0 outside) |
| `check_world.py --budget` | LOD0 17.98 M; every prop at LOD0 14.82 / 16.58 M; **with LODs (25 u) 8.33 / 9.66 M**; half distance 7.30 / 8.33 M; fade ignored 9.26 / 10.50 M; **50 u 9.96 / 11.83 M; size-scaled 10.58 / 12.01 M**; 3D skybox 1.93 M on top; sun-shadow casters 9.12 M |
| `check_play.py` (all 12) | **clean** (414 s): 148 targets, 0 unreachable (the two diagonal-door hooch_a rooms are entered by the precise flood); pockets 9 on the 16-u graph, precise 0 stuck; base sightlines 0; cover A 15 / 1; rotor and spawn checks 0; clipping 0; bridge deck joint S 3.5 N 1.9 u; stations off the nav 0; spawn hulls 0; sham doors 0, head-height obstacles 0, clip ceilings 0, door plates 0; hulls off drawn > 10 u: m35 only (10.6 u); snags 543 |
| `hull_fit.py check --strict` | 75 models, all within limits |
| `mv_mesh_audit.py --hulls --strict` | 229 models, 2,893 SMDs, 21 bad: the 19 known plus `mv/fx/mv_gunpip` and `mv/fx/mv_mission_ring` (12 Dec flat effect cards, not counted before). Fitted hulls over their limits: 0 (exit 1 on the known ones, as before) |
| `mv_asset_check.py` | 229 assets, 0 missing; 6 not compiled (the banyan copies) |
| `make_radar.py`; `hud_check.py` | regenerated; 17 states, 0 problems |
| `build_script.mjs`; `tsc`; `api.py --strict`; `tscheck.sh` | 18 files, 6,485 lines; 0; 0 problems; OK |
| mock suite, each under its own watchdog: `mock_heli_sim`; 32 / 4 / 64 (humans 32) players for 600 s; churn, edge, reload, restart, review2, review3, pt1, pt1 + legacy chat, weapons, overhaul1, heli, `HELI.MODEL="arcade"`; overhaul2 with humans=20 at seeds 7 / 11 / 23 / 31; `MOCK_REFUSE` overhaul2 | **21 / 21 PASS**, after the two harness fixes above. review2 and review3 PASS, and 32 / 4 players were re-run on the final mock.mjs. The pt1 runs use `12 240 humans=4`. Script time 0.405 ms / tick at 32 players, 0.445 at 64 (machine shared) |
| `sim_balance.mjs` bots + mixed, 32 players: 120 seeds (seed0 101), 40 (seed0 1001), 80 (seed0 3001) | 0 crashed. Bots 56 / 57 / 54 % T, mixed 53 / 60 / 49 %; pooled 55 % / 53 %. Script 0.106-0.120 ms / tick (bots) |

## What the integration pass did

- **Props rebuilt** (`build_all_props.py`, watchdog, 4 min): the 8 sandbag walls (h3 18,390 → 11,670 triangles, h4 23,981 → 15,071,
  the others 36-40 % fewer) and, with fitted hulls, `log_fallen` (13 hulls) and `supply_crate` (13 hulls). `lod_decimate` on the walls
  and the crate. `p_jungle.py` got the `FIT_HULLS` the collision track asked for. The sandbag walls were measured, not fitted: their one
  hull reaches 4.5-8.0 u into reachable air, 0 walk-through, inside the strict limit.
- **Banyan copies** (`lod_banyan.py`, watchdog, 4 min): 6 models under `models/mv/foliage_banyan/`, LOD1 at threshold 32: large
  24,847 → 17,117, medium 14,057 / 14,141 / 10,613 → 5,521 / 7,369 / 5,971, small 5,039 / 4,559 → 3,766 / 1,963. The same numbers as the
  perf track's scratch build.
- **Map regenerated three times**, not once as planned: the first run's checks found regressions the tracks could not see without a
  regenerated map, the second run's check_play still found a can buried in a berm (the fix below). The third run, 7,918 entities
  (6,878 prop_static), is the map in `out/addon`. Base and previous every time: `out/mg_monsoon_pre_ov3.vmap` (the mv-0.9 map); no
  Hammer edits (`user_edits.json` `[]`). Runs 1 and 2 are kept as `out/mg_monsoon_ov3_run1.vmap` / `_run2.vmap`.
- **Fixes from the first regenerated map's checks:**
  - `check_world` could not read the banyan copies (binary DMX, its triangle count read SMD text) and judged them by their bounds box,
    not as the stock trees they stand in for: 799 "off the ground", 3,504 overlap pairs, 2 tunnel spawns "inside" a tree. It now reads
    DMX and maps each copy back to its stock model for checks 2-4 (check 7 still looks for the copy's own vmdl). `check_play` did the
    same through its scene loader: base-spawn sightlines 0 → 45 until the copies were read as stock trees again.
  - The farm's `hooch_c`, moved 40 u by the collision track, stood in `hooch_b` (check_world 3): now at (20, -200) from the farm
    centre, clear of both huts and both pig pens, 2.8 u of ground rise under it.
  - The hut rule judged the doorstep on its highest ground only: `hooch_b` at (212, 2869) had a 25-u step at its threshold (the one sham
    door). It now needs the lowest doorstep ground within 16 u of the floor too. Cost: the T camp has 2 hooches (4 in mv-0.9, 3 after
    the collision track's rule; every other camp spot is on a slope); the village keeps 6 (its fit search finds other spots), the farm 3.
  - The bridge span's fitted hulls follow its planks (1-4.3 u over the deck height): a 4.4-6.4 u lip at the deck joint (check_play 8,
    limit 4). The ramp head is 3 u higher (`mv_places.DECK_LIP`).
  - Rocket crates stacked at their bounds top (28.3 u, the leaning lid) floated 4-13 u over the open crate under them once its hulls
    followed the drawn crate: stacked at the wall top, 24 u (`mv_places.STACK_H`).
  - One ammo can stood inside T rocket pit 3's berm (world geometry, which the placer's footprints do not see). `World.berm_arc` now
    records each berm and `clutter` skips spots on a berm's foot while `camp()` runs (camp only, so no other place reshuffles; the
    camp's own dressing did reshuffle. **Wrong** (fix pass row 3): the jungle's ground cover had reshuffled map-wide, because its one
    random stream made conditional draws). A first guess moved the AA pits' can ring from 140-190 u to 172-205 u; it was not the cause
    and is kept (harmless).
  - Stacked rocket crates: check_play 6 now allows 12 u under a stacked `rocket_crate` (its five samples fall into the open crate
    under it, onto the rockets, while it rests on the 2-u walls).
  - A 16-u stuck cell by pit 2's ring end at the firebase (no jump out): added to `POCKET_FILL`.
  - check_play 6: banyan roots dressing on a `root_wall` is not "inside a solid" (they grip the ruin by design; its fitted hulls now
    reach them).
- **Docs:** BUILD.md (step 1d `lod_banyan.py`, the wall rebuild order, `hull_fit check --strict` in step 7b), OVERHAUL_2.md rows 2, 8,
  11 and the balance notes, root `docs/reference/cs2-gotchas.md` (prop_static fade is compiled; a stock single-LOD model gets a LOD
  chain by decompile + edge collapse), NOTES.md, TESTING_MONSOON.md "Playtest 5".

## Tests (integration, 17 Dec 2026, final tree)

Every command over 2 minutes ran under the hang watchdog; logs in `out/logs/ov3/`.

| Command | Result |
|---|---|
| `build_all_props.py` 8 walls + `log_fallen` + `supply_crate`; `lod_decimate.py` on the walls and the crate | 0 failed (4 min); h3 LOD chain 11,670 / 6,065 / 2,617 |
| `lod_banyan.py` | 6 copies, LOD1 p95 deviation 0.76-0.83 u (budget 0.83) |
| `hull_fit.py check --strict` (72 fitted models) | all within limits (exit 0) |
| `mv_mesh_audit.py --hulls --strict` | 203 models, 2,851 SMDs, 19 bad (the known far-LOD folds of converted models, ASSETS.md; exit 1 on those, as before), fitted hulls over their limits 0 |
| `make_map.py` (third and final run) | 688 s to the entities, 7,918 entities, `user_edits.json` `[]` |
| `check_mesh.py` | 1,898 meshes, 0 bad |
| `check_world.py` | clean: contract 469 names, 0 wrong; ground 0 off; overlaps 0; spawns 0 bad; models 0 missing; probes 0 outside |
| `check_world.py --budget` | LOD0 18.00 M; drawn LOD0 14.90 / 16.68 M; **drawn with LODs 7.77 / 9.06 M**; half distance 6.79 / 7.79 M; fade ignored 8.65 / 9.90 M; shadows 9.02 M |
| `check_play.py` (all 12 checks) | **clean** (321 s): 0 unreachable, 7 stuck pockets all jump-out, base sightlines 0, cover A 15 / 1 (crouch-height was 2), clipping 0, bridge deck joint S 3.5 N 1.9 u, sham doors 0, snags 247, hulls off drawn > 10 u: m35 only (10.6 u, known) |
| `check_play.py --only 12 --focus a,900` | clean; the farm huts' doors open, hulls 3.3-7.6 u off the drawn mesh |
| `mv_asset_check.py` | 229 assets, 0 missing; 6 not compiled yet (the banyan copies) |
| `make_radar.py` | regenerated on the final map |
| `hud_check.py` (17 states; HUD inputs unchanged) | 0 problems |
| `build_script.mjs`; `tsc`; `api.py --strict`; `tscheck.sh` | 18 files, 6,472 lines; 0; 0 problems; OK |
| mock suite, each under its own watchdog: `mock_heli_sim`, 32 / 4 / 64 (humans 32) players 600 s, churn, edge, reload, restart, review2, review3, pt1, pt1 + legacy chat, weapons, overhaul1, heli, `HELI.MODEL="arcade"`, overhaul2 humans=20 seeds 7 / 11 / 23 / 31, `MOCK_REFUSE=weapon_tec9,weapon_fiveseven` overhaul2 | 21 / 21 PASS (logs `out/logs/ov3/suite2/`). Script time 0.46 ms / tick at 32 players, 0.52 at 64, measured while the world checks ran beside it (the balance track's quiet measure: 0.112 ms) |
| `sim_balance.mjs 40 32` (set 1) / `seed0=1001` (set 2) | bots 50 % / 57 % T, mixed 53 % / 60 % T, 0 crashed |

## Requests from the tracks: done or not

| Request | Done? |
|---|---|
| Perf: rebuild the walls, lod_decimate, lod_banyan, make_map, check_world --budget | done (numbers above) |
| Perf: BUILD.md row for lod_banyan and the wall order | done (step 1d, step 1 notes) |
| Perf: OVERHAUL_2 row 11 and NOTES.md | done |
| Perf: cs2-gotchas rows (prop_static fade compiled; decompile + edge collapse LOD) | done. The ironframe SPRAWL_NOTES row 14 it corrects was left alone (another project's file): the gotchas row names it |
| Perf: compile the 6 banyans and 8 walls with the map; in-game checks | not done (no compile here): compile list below, Playtest 5 lines |
| Perf: ask skink52 about shipping decompiled Valve banyan meshes | **open, for skink52**: the copies are in the addon; mg_monsoon is a private-use build (it already ships GMod conversions). For a Workshop upload, either accept it or build with `MV_BANYAN_LODS=0` (stock banyans, about 11 / 12.8 M drawn) |
| Collision: regenerate the vmap; check_play 12 and `--focus a,900` | done (sham doors 0; the A focus clean) |
| Collision: compile list (72 fitted models, 6 rebuilt props, split ext models) | listed below; not compiled |
| Collision: FIT_HULLS for log_fallen, supply_crate, the sandbag walls | log_fallen and supply_crate fitted; the walls measured inside the limit and left on their single hull |
| Collision: link COLLISION.md from NOTES and OVERHAUL_2 row 8; BUILD.md hull_fit step | done |
| Collision: a neutral hull_fit in `create/` (libsync add) | not done: outside this project folder; a request (with `lod_banyan`'s edge collapse and the forked check_play / gmod_assets ORIGIN CHANGED items from overhaul 2) |
| Balance: OVERHAUL_2 row 2, fix-pass row 11, balance note, tests row; NOTES.md | done |
| Balance: move B or its pole about 250 u south (the remaining lean) | not done: a world change outside this pass; the next lever if Playtest 5 still shows a T lean |
| Balance: `takeHeli`'s `|| open[0]` fallback in `src/20_players.js` can hand a human a dead / crashing airframe | not changed: it is also how a human queues for the airframe that respawns, and no test measures the change; noted for the owner of 20_players |
| Balance: Playtest 5 lines for the solo AI Apache and the gunner release | done |

## Exact compile list (nothing below has been compiled)

Before you start: no `cs2.exe -tools` on mg_monsoon, no `slime_server.lock`, never resourcecompiler with `C:\source1` as the working
folder. Deploy with `python -I tools/deploy_monsoon.py` (dry run, then `--apply`).

1. **Script:** `maps/scripts/mg_monsoon.js` (mv-1.0.1 after the fix pass, 6,485 lines).
2. **Models:**
   - `models/mv/foliage_banyan/*` (6 new: LOD0 + LOD1 DMX, stock materials, physics mesh)
   - the 8 sandbag walls `models/mv/sandbag_w_*`, `sandbag_a118_*`, `sandbag_a232_*` and their LODs
   - every model with fitted hulls: the FIT_HULLS keys of p_base, p_village, p_bridge, p_temple, p_wreck, p_arty, p_guns, p_jungle
     (log_fallen, supply_crate), the ext items `bm21`, `comm_station`, `dshk_tripod`, `gaz69`, `m101`, `m113`, `m151`, `m2_tripod`,
     `m35`, `pbr`, `sandbag_cover`, `t54`, `ural`, `zpu4`
   - rebuilt: `hooch_a`, `hooch_b`, `hooch_c`, `school`, `bunker_large`, `bunker_small` (and their LODs); fix pass: `hooch_c`, `bunker_small`,
     `bunker_large`, `fdc_bunker`, `gp_tent` (and their LODs), `rocket_tripod`, `quad50_gun`, `culvert_bunker` (fitted hulls), the 6
     banyan copies again (exact attributes, new LOD meshes; `medium_03` has no LOD)
   - split hull files: ext `hip`, `hip_slick`, `huey`, `hind` (`*_upper`), `heli_wreck`, `heli_wreck_dyn`, `m114_howitzer`, `pbr_mcv`,
     `lssc_boat`
3. **Minimap:** `panorama/images/overheadmaps/mg_monsoon_radar_psd.png` + `.vtex` (regenerated on the final map).
4. **Map:** `maps/mg_monsoon.vmap`, a **full compile** (about 55 min, `build_maps.ps1 final mg_monsoon` under the watchdog): the banyan
   copies, the hut and bunker placement, the bridge ramps, the farm, POCKET_FILL (fix pass: the sloped hut roof clips, 5 more
   POCKET_FILL cells, the reseeded ground cover, the FDC table). **Before it:** `python tools/lod_banyan.py --check-compiled` exits 0.

Not needed: sounds, HUD css / layout and pictures, post-processing, the 3D skybox (it still places the stock banyans; a later step).

## Open

Fix pass (17 Dec 2026), most important first:
- **Perf goal not met** under any of the switch-distance assumptions (8.33 / 9.66 M at 25 u, up to 10.58 / 12.01 M size-scaled, plus
  1.93 M of skybox). The next levers: calibrate the switch distance in CS2 (Playtest 5, LOD calibration line), a card or impostor
  far LOD for the banyans, LOD1 for the guardian statues and naga balustrades at D, the skybox banyans swapped for the copies.
- One cell among the ammo crates by the east bunker (4024, -2840, z 620): a jump gets out (both the graph and the precise flood). A
  POCKET_FILL cell `[4016, -2848, 4032, -2832, 620]` at the next generate would remove it.
- Ground cover was reseeded once: grass within 800 u of D is 54 (59 in mv-1.0, 67 in mv-0.9). Look at the cover at D in Playtest 5;
  top it up there at the next generate if it reads thin.
- Banyan LOD1: colour masks change on 9-16 % of a tree's pixels at the switch (GPU A/B). Watch for a sway or AO change at about
  800 u in Playtest 5.
- Balance: bots-only 55 % T over 240 rounds (about 2 standard errors); helicopter life median 53-60 s in bots-only (MISS); flag D
  2.2-2.5 changes a round in bots-only.
- Snags: 543 listed (the sandbag walls are now counted), not fixed. World clips counted as invisible walls now that the sandbag
  walls are in check 12: the wall-cap and POCKET_FILL clips at the firebase, a karst clip by `sandbag_a232_h1`, `quad50_mount`'s
  clip, `pig_pen` (known). All are intended clips, listed.
- check 9's room rule uses check 1's precise verdict: run check_play with both (a full run) for it to apply.

Integration (before the fix pass):

- Nothing compiled or seen in CS2. The in-game questions are the Playtest 5 lines in [TESTING_MONSOON.md](TESTING_MONSOON.md).
- Perf: no second banyan LOD (edge collapse removes whole roots past a third of the trunk: a card or impostor far LOD is the next
  step); flag D is the heaviest eye (9.03 M: the 10 guardian statues, 76.9 k triangles each, and 6 naga balustrades need a LOD1);
  the 3D skybox's 198 stock banyans; stronger fog past 6,000 u (proposed to the look track, not applied).
- Collision: residuals kept on purpose (m35 cab panel, khmer_tower top, truss_span top bracing, c123 fuselage top, pbr gunwales); the
  dynamic helicopters are split, not fitted; snags (narrow gaps beside buildings) are listed, not fixed.
- Balance: bots-only about 56 % T pooled; the rest is the ground at B. All of it from the sim's rate model, where one man more or
  less is decisive.
