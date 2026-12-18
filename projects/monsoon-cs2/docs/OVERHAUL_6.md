# Overhaul 6 plan (written 18 Dec 2026; work starts 19 Dec 13:31)

This plan answers skink52's Playtest 7 feedback on mv-1.2.1, given in chat on 18 Dec 2026. It was written with Claude.
Nothing in it is built yet. Each track below records the feedback it answers, then the work, then how the work is checked.
Mid-run rule: if new feedback arrives while this overhaul is running, ask skink52 whether to fold it in or queue it.

## Order and tracks

Tracks touch separate files where possible so 1-2 agents can run them in parallel, each with a tracker and a progress file
(memory: fix batches with progress files). World tracks (W) share `tools/mv_places.py` / `mv_khmer.py` / `mv_temple.py`, so they run
one at a time in the order given. Script tracks (S) share `src/`, so the same applies to them.

| # | Track | Files | Size |
|---|---|---|---|
| W1 | Backfaces and invisible faces (fix first; every later prop pass depends on it) | asset tools, mv_asset_check | M |
| W2 | Vis blockers + smaller foot area + cover (performance) | layout, mv_places, mv_khmer, check_world | L |
| W3 | Walls and temple: depth, stone, fit (spire fences, corner stones) | mv_khmer, mv_temple, mv_stock | L |
| W4 | Placement bugs: stumps in the bridge wall, lions facing walls, z-fighting, wall underside | mv_places, check_play | M |
| W5 | Waterfall rebuild (its own art pass) | new mv_waterfall.py, materials | M |
| W6 | Ground material sheen + grid tiling | terrain materials, mv_terrain | M |
| W7 | Spawn boxes per team, minimap + loading screen refresh | make_map/mv_entities, overview tools | S |
| S1 | Server plugin split (the plan's foundation for S2-S4) | new `plugin/MonsoonMode/` (CSS) | L |
| S2 | Weapon progression and score currency | plugin + src/20_players | L |
| S3 | Classes reworked; pilots up to 3 and steal enemy helicopters | src/20_players, 30_heli, 70_hud, plugin | L |
| S4 | Knife sparks heard/seen in the helicopter; skin crash compliance | src/30_heli, src/20_players | S |

The world tracks need a map compile (about 63 min, plus 7 min for the skybox); the script-only tracks don't.
Run one compile at the end, at a time skink52 sets. Ask before starting it.

## W1. Invisible faces (backfaces)

**Feedback:** stones on corners and a boat in the river show invisible faces: "props having invisible faces showing ... needs to
be addressed."

**Cause to check first:** single-sided meshes seen from behind. Likely sources:
- GMod/converted props with open backs, such as the boat;
- hr_aztec stock pieces that are meant to sit against a wall but were placed free-standing or rotated past the angle they were
  modelled for (the corner stones).

**Work:**
1. Find every placed model with open edges or single-sided shells. Extend `mv_asset_check.py` with a mesh-open-edge count per
   model, then list each placed instance and the angles it can be seen from.
2. Fix each, in order of preference:
   - (a) for stock pieces, pick a closed variant from the kit (the hr_aztec family has closed versions of most blocks);
   - (b) re-place it so the open side faces a wall or the ground;
   - (c) for our own or converted models, add back faces or caps with the existing mdl2cs2 or build_prop path;
   - (d) as a last resort, a double-sided material (`F_RENDER_BACKFACES`). This costs fill rate, so use it only on small props.
3. Find the boat by its model in the river placement list and fix it with (c).

**Check:**
- A new check_world rule: no placed prop has an open face visible from the walkable area (ray samples from nav points).
- GPU renders of each fixed prop, from the back.

## W2. Performance: vis blockers, a smaller play area, cover

**Feedback:**
- "performance is still lacking": use large boulders and more stone walls to interrupt vis.
- Shrink the foot-playable area, preferably with rubble and destroyed walls rather than by moving the outer wall in.
- "a distinct lack of cover ... particularly in the open sections, so sniper will probably be op."

These three are one job: the same rubble, broken walls and boulders block sightlines (vis and the sniper) and give cover.

**Work:**
1. **Measure first.** Re-run the 1080p drawn-triangle grid from mv-1.2.1 (6.90 M average and 7.60 M max with LODs; 4.61 M average
   with the wall-occlusion proxy). Then list the 20 grid cells with the most triangles, with what each one sees.
   - Target: average ≤ 3.5 M and max ≤ 4.5 M with the proxy.
2. **Long-sightline breakers.** For each open lane longer than about 1,500 u, from the existing `check_play` sightline data, place
   one or two of these:
   - stock hr_aztec ruined wall sections (`models/props/de_aztec/hr_aztec/`: broken walls, collapsed pillars, rubble heaps);
   - large karst boulders: our karst mesh, scaled; it is already LOD'd.
   Each must be at least 256 u tall, so it blocks the visibility system (vis) and a helicopter-eye view at low altitude.
3. **Smaller play area.** Pull the foot boundary in by 10-15% at the corners and edges, using rubble fields and collapsed walls
   (player clips sit behind them, not on them, so they read as terrain). Move the freed ground into the 3D skybox or the moat
   band. Keep the helicopter area (AIR_HARD 600) as it is.
4. **Cover pass.** Each open section (flag surrounds, paddies, the river banks) gets a cover rule: from any point, cover of at
   least 48 u is within 256 u, the cover is stone (low walls, fallen columns, rubble) and it is spaced for movement.
   - Add `check_play` check 13: the largest cover-free radius per zone.
   - Add a sniper-lane check: the number of lanes longer than 2,500 u per spawn exit, with a target per zone.
5. Feed the new blockers into the wall-occlusion proxy and the nav. Nav was 21,733 areas in the compile; the target remains
   15,000. The smaller area should help.

**Check:**
- check_world budget and grid before and after.
- check_play 6/7/12/13.
- hull_fit --strict.
- GPU renders of three open sections, before and after.

## W3. Walls and temple: depth, stone, fit

**Feedback:**
- "temple and walls are good but they are quite blocky at times."
- Corner stones show backfaces (W1).
- Spire fences float where they don't fit.
- "lean into using stones and making walls have depth like on shoots and ancient."

**Work:**
1. **Study the reference.** Take 6-8 wall faces from ar_shoots and de_ancient (vmaps as decompiled in
   `docs/OVERHAUL_5_STOCK.md`). Write down how they build depth:
   - a base course;
   - setbacks and recesses;
   - pilasters every N u;
   - broken top courses;
   - rubble at the foot;
   - vines or roots.
   Turn that into a small grammar in `mv_khmer.py`:
   - a wall = base + body modules with ±8-24 u depth changes + cap;
   - every Nth module is a buttress or recess;
   - the cap varies: whole, broken or missing;
   - a rubble skirt at the foot.
2. **Spire fences.** Fit each fence ring to the spire's measured top outline: sample the model bounds, or ray-cast the
   compiled collision. Choose segment lengths that divide the perimeter, and drop segments that would overhang.
   - New check: every fence segment has support under at least 80% of its footprint.
3. **Corner stones.** Replace them with closed corner pieces, or mitre two pieces (W1).
4. Temple D keeps its plan; break up its blocky faces with the same grammar.

**Check:**
- A new check_world support check (floating parts).
- GPU renders at eye height: the walls along the bridge, the C walkway, and temple D.

## W4. Placement bugs

1. **Tree stumps inside the large wall around the bridge.** The scatter is not excluded from the wall footprints. Fix: exclude
   the wall footprints, plus a 32 u margin, from every scatter layer. Add a check that no scatter instance's bounds overlap a wall
   or temple footprint.
2. **Lions that make no sense** (four between the temple and the bridge stare into a wall). Lions go only at:
   - stair feet;
   - gate pairs;
   - terrace edges, facing an approach.
   Each must have at least 512 u of clear view in front, ray-checked. Mirror pairs: guardian_statue on the left,
   guardian_statue_l on the right. Remove the rest.
3. **Z-fighting in several areas.** Find coplanar overlaps:
   - two meshes or props whose faces share a plane within 0.5 u and overlap in area;
   - decals and overlays on uneven ground;
   - terrain patches against path or road meshes.
   Add a check_world z-fight scan. Fix by offsetting 1-2 u or removing the duplicate face. Ask skink52 for screenshots or
   positions if the scan finds nothing.
4. **No texture on the underside of the wall on the walkway between C and the bridge.** The wall mesh has no bottom face, or it
   has a nodraw or tools material. Give it a stone material, and check all wall undersides that can be seen from below.

**Check:** check_play / check_world clean; GPU renders of each named spot.

## W5. Waterfall (needs an art eye)

**Feedback:** the small waterfall doesn't make a waterfall: the texture scrolls the wrong way, it is only a few units wide, and it
doesn't reach from the top water surface to the bottom one. "It needs to look nice."

**Work:** new `tools/mv_waterfall.py`:
1. Measure the lip edge of the top water mesh and the surface of the bottom pool. The fall sheet spans the full lip width, from
   the lip to the pool. Shape it with a slight outward curve, plus 2-3 layered sheets (a dense core and a thin mist veil) at
   different scroll speeds.
2. **Material.** UV V runs down the fall, and the scroll is positive down. Use a translucent water-fall texture (stock CS2
   water-fall materials first: search `materials/` in the base vpk for waterfall or cascade; otherwise a generated one) with
   additive foam.
3. **Foam and mist at the foot.**
   - a ring of foam decal or mesh where the fall meets the pool;
   - a mist particle (stock `particles/` waterfall mist, if present);
   - a soundscape point with a waterfall loop (stock first).
4. **Lip.** Wet rocks along the edge, with stock hr_aztec stones half-sunk.

**Check:** GPU renders from 3 angles, sent to skink52 before the compile.

## W6. Ground materials: sheen and visible grid

**Feedback:** ground textures shine more than expected, and the grid squares show in textures all over the map.

**Work:**
1. **Sheen.** For each terrain and ground vmat, check roughness (a missing or too-low roughness map, or the metalness default) and
   the specular strength. Set wet mud to about 0.6 roughness and dry ground to 0.85-0.95.
2. **Grid.**
   - Either the textures tile visibly (one texture per square with no variation), or the terrain mesh's UVs reset per grid
     square, leaving seams.
   - Fix: continuous world-space UVs on the terrain, plus a large-scale detail and macro variation layer. Use a blend that
     breaks up the repeats (two scales mixed by a noise mask), and remove the per-square UV resets.
   - Also check that the lightmap resolution isn't showing as squares.

**Check:** GPU renders at a low angle across a paddy and a path, before and after.

## W7. Spawns, minimap, loading screen

1. **Load area.** Two separate boxes, one per team. Each has its own sealed room and spawn points, and no line of fire between
   them: separate brushes with a wall between. Every info_player_* moves into its team's box. Add a check that no T spawn can see
   a CT spawn.
2. **Minimap (overview).** Regenerate it from the current layout: walls, temple D, the smaller area. Use the existing overview
   tool (find it in `tools/`, or the cs2mapping `create/` overview tool), and update the radar text file's pos_x / pos_y / scale.
3. **Loading screen.** Regenerate the loading-screen images: an overview plus 2-3 GPU renders of the new walls, temple and
   waterfall.

**Check:** compare the overview to the topdown render. Report the spawn-visibility check result.

## S1. Server plugin (CounterStrikeSharp): moving logic off the map script

**Feedback:** "lean into server plugin use as well ... doing it all in map script may make think times crazy long."

**Design:**
- A `MonsoonMode` CSS plugin, with the folder in this project, takes the persistent, per-player and economy state:
  - score and currency;
  - weapon unlocks;
  - class slots and limits;
  - the pilot slots;
  - ammo crates;
  - the skin rule (S4).
- The map script keeps per-tick world logic: helicopters, artillery, flags, AI, HUD drawing.
- The bridge between them:
  - The script calls `SendToServerConsole`/`ServerCommand` with `mv_evt <kind> <slot> <args>`, which the plugin registers.
  - The plugin answers through a `point_servercommand` or a logic entity input the script listens to (`EntFireAtName`), or with
    convars the script reads.
  - First, research which channel the CS2 point_script API can actually read. See `docs/SCRIPT.md`, the cs2-gotchas, and
    slime-mg-gm's existing plugin and script bridge (read it before designing; it is skink52's existing pattern).
- Measure: the script's think time per tick before and after. The mock run has `stats` timing; add per-module timing.

**Rule:** mg_monsoon stays private use only. The plugin only needs to run on skink52's server or a local server.
Never deploy into an open tools game, and respect slime_server.lock.

## S2. Weapon progression and score currency

**Feedback:**
- Players start with weaker weapons: Galil (T) or FAMAS (CT); the sniper starts with the Scout (SSG 08).
- Score (kills, captures, assists etc.) unlocks the AK-47, M4A4 or M4A1-S, and the AWP.
- The kill-credit currency can also buy pilot.

**Design:**
- Currency = score points.
  - Proposed earn rates: kill 2, assist 1, flag capture 4, defend 2, helicopter kill 6, resupply given 1.
  - Shown as a small number in the HUD corner; replace the unclear "REQ".
- Unlocks for the round, each bought once with a key in the lobby or class menu:
  - Rifleman: AK-47 (T) or M4A4 / M4A1-S (CT; the player picks) at 10 points.
  - Sniper: AWP at 14 points.
  - Pilot seat: 12 points (S3).
- The unlock lasts the round and resets at map change.
- `docs/WEAPONS.md` and `sim_balance.mjs` get the new loadouts. Re-run the balance sims; the mixed set is open at T 65-78%.

## S3. Classes and pilots

**Feedback:**
- Make it clearer what the roles are, especially sniper and infantry.
- One of each class maximum is too few: allow up to 5 snipers.
- No need for anti-tank. It is unclear how assault, RTO and support differ.
- Support putting down ammo crates would be cool.
- Up to 3 pilots per side, as a reward for capturing or kills (score).
- Pilots can steal enemy helicopters.

**Design:**
- **Classes become four:**

  | Class | Kit | Limit |
  |---|---|---|
  | Infantry (rifle) | Galil or FAMAS, then the upgrade | none |
  | Sniper | SSG 08, then the AWP | 5 per side |
  | Support | an LMG (Negev or M249) | 4 per side |
  | Pilot | — | 3 per side |

  - Support puts down an ammo crate: a `prop_physics` crate placed in front of them, one alive at a time, a 45 s cooldown. It
    refills ammo for teammates in range and shows "+1" score per teammate resupplied.
  - Assault, RTO and AT merge into Infantry. Artillery stays usable by anyone (overhaul 4).
  - A pilot is earned: 12 points, or a flag capture, unlocks the pilot class until death or round end.
  - Class card: one line per class with its weapon and its one ability, shown in the class menu only. No HUD text in play
    (skink52: less HUD is better).
- **Pilot stealing:** a pilot pressing E on an empty enemy helicopter at a pad, or on one landed in the field, takes the pilot
  seat.
  - The helicopter changes team (its markings and skin swap if there is a per-team skin; otherwise keep them).
  - Its kill credits go to the thief's team.
  - Rules: the airframe must be empty of enemies, and the capture takes 3 s, cancelled by damage.
  - `mock_heli_sim` gets a steal case.
- Update `docs/DESIGN.md`, `docs/HUD.md` and the class limits in `src/00_config.js`.

## S4. Small script fixes

1. **Knife sparks.** You can see and hear the sparks from knifing while sitting in the helicopter: the seated pawn still swings
   its knife into the hull. Fix: strip or holster the weapon while seated (give the seat a "weapon_none" state, or block attack
   input), and restore it on exit. If the sound comes from the hidden, shrunken pawn, block MOUSE1 for seated non-gunners.
2. **Skin crash compliance (ClothCrashGuard).** Checked 18 Dec against `create/serverplugins/ClothCrashGuard/README.md`. Three
   problems:
   - `applySkin` (`src/20_players.js:419`) calls `pawn.SetModel` with **no alive check**.
   - The tick loop runs it every SKIN_EVERY ticks for each player. Whether dead pawns get there is unchecked.
   - The `!uniform` path (`src/90_main.js:647`) checks `alive`, but applySkin doesn't.

   Work:
   - (a) Run `python -I create/playermodels/clothcheck.py` on every model in `CONFIG.SKINS`, plus the pilot skins in the addon.
     Any model with cloth bones is at risk.
   - (b) Gate applySkin: if the pawn is not alive, or spawned less than 0.2 s ago, remember the wanted model and apply it later.
     This is the README's "SetModelSafe" rule. Re-apply the scale and tint after it.
   - (c) If S1's plugin takes over skins, fold the guard rule in (README "Building it into your own plugin"), or load
     ClothCrashGuard alongside.
   - (d) Rebuild risky skins with `PM_JIGGLE=0` where it's cheap.
   - (e) Add a mock test: a dead pawn gets no SetModel.

## Checks at the end (before the compile)

- api.py --strict, tscheck, mock 22+/PASS, mock_heli_sim, sim_balance.
- check_mesh, check_world (budget + new rules), check_play 1-13, hull_fit --strict, mv_mesh_audit --hulls, mv_asset_check,
  pit_jump_probe.
- A review workflow: one adversarial pass per track.
- Then commit and push: dogfight diff check, check_repo, check_links.
- Then ask skink52 for a compile time.

## Notes

- `tools/banyan_o.npy` is stray scratch: never commit it.
- Before regenerating vmaps, check for Hammer edits (deploy's "KEPT" hold), and use `--overwrite-map` only once the cause is
  known.
