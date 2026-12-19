# Competitive analysis: arrival times and first contact

The core question of a competitive layout is who gets where first and where the two teams first see each other. `create/spread.py`
answers it offline from the `.vmap`, on the same walk graph and line of sight as `create/check_play.py`, and `create/movement.py`
keeps the movement numbers every tool uses in one place.

**How far this is checked.** Spread results are **Simulated** (walk-graph model after cs2_meeting_points; not compared with real play).
The code is **Unit tested** (synthetic layouts, 19 Dec 2026: `tools/tests/test_spread.py`, `tools/tests/test_movement.py`). The movement
numbers are **reported** by cs2-nav (citing Valve's Mapper's Reference) and community tables; none is **In-game verified** (todo: measure
the highest ledge a crouch-jump reaches with `cl_showpos`). Nothing here is Playtested: a contact the model finds is a place to look at in
game, not a fact about the map.

## Usage

```
python create/spread.py <map.vmap> [--extent=x0,y0,x1,y1] [--json out.json] [--png out.png]
                        [--speeds team|knife|T,CT] [--group 8] [--audible [1100]] [--model-root DIR ...] [--cache-dir DIR]
```

- Starts are every `info_player_terrorist` and `info_player_counterterrorist` in the map (each snapped to the walk cells within 40 u).
- `--extent` is the play area (default: the bounds of the map's geometry). Write it with `=`: a leading minus sign would read as an option.
- `--speeds team` (default) runs T at the AK-47's 215 u/s and CT at the M4A4's 225; `knife` runs both at 250; `230,240` sets them.
- `--audible R` also counts a pair within R units in a straight line, through walls (footsteps; cs2-nav's range is 1100).
- `--model-root` is the content addon folder, so the map's own models collide with their physics hulls (as in `check_play`).
- Exit 0 when the teams meet, 1 when they never see each other, 2 when the map cannot be read.

The JSON (`level: "simulated"`, `manual_check_required: true`) holds `arrival_t` and `arrival_ct` (per group: the team's first cell
there and its arrival time in seconds), and `contacts`: `{t_s, by, kind, t_cell, ct_cell, dist, t_arrival_s, ct_arrival_s}`, the
earliest first. The output is deterministic: the same map gives the same bytes. The PNG is `check_play.render`'s top view with the arrival
field over it (orange where T gets first, blue where CT does, darker later), the first contacts in bright red and later ones in dark red.

In a project that already has a `check_play` adapter, add it as a project check (its id is `S`):

```python
import spread
class MyMap(CP.Adapter):
    def worlds(self, ctx): return {'t': ctx.points(r'spawn_t_\d+'), 'ct': ctx.points(r'spawn_ct_\d+')}
    def extra_checks(self, ctx): return [spread.extra_check('t', 'ct', png='out/spread.png')]
```

`gen_gameplay.competitive(...)` now times each team at its own rifle speed as well (`team_s`, and the 5-10 s CT-lead rule is checked on
it); `timing='knife'` gives the old knife-speed check. It still measures straight lines or the paths you give it, not the walk graph.

## Method

Reimplemented from the published method of [cs2_meeting_points](https://janericnitschke.github.io/cs2_meeting_points) by Jan-Eric
Nitschke ([source](https://github.com/JanEricNitschke/cs2_meeting_points), MIT; its Rust core is published as
[cs2-nav](https://docs.rs/crate/cs2-nav/latest/source/src/spread.rs)). No code was copied; the steps below are ours, in our words.

1. **Arrival times.** A multi-source Dijkstra from each team's start cells over check_play's open walk graph (16-u cells, step 18 u,
   drops off ledges, ladder volumes joined); a cell's time is its walking distance over the team's speed.
2. **Two fronts by time.** Every (team, cell) is taken in order of arrival; ties go to T. Cells reached at the same instant are one
   batch, tested together, so a mirrored layout gives mirrored contacts.
3. **Groups.** Cells are grouped in 8 x 8 blocks (128 u), each block split where the floor heights jump more than a standing jump, so a
   group is one patch of floor on one level (cs2_meeting_points uses 5 x 5 to 10 x 10 tiles).
4. **Sight.** Each group has two probe cells per team: the first cell that team reaches there and the cell nearest the group's middle.
   When a probe is reached it is tested with check_play's 2.5D line of sight, eye (64.09 u over the floor) to chest (40 u), both ways,
   against the probes the enemy has reached; a pair is skipped only when both groups are already spotted (cs2-nav's rule). A clear
   line is a contact pair and both groups become spotted.
5. **Spottedness travels.** A cell whose previous step on its shortest path lies in a group spotted for its team marks its own group
   spotted: a player who was seen and kept running is still seen.

cs2-nav tests each newly reached nav area against every enemy area already reached (from a precomputed visibility table) and orders
both fronts by walking distance; testing two probes per group, ordering by time at per-team speeds, and the batch rule for ties are ours.

## Limits

Say these whenever a result is quoted.

- **No boosts, no jumps, no acceleration.** Players walk the walk graph at a constant speed from the first instant; no jump-ups,
  crouch-jumps, boosts, utility, peeking or stopping. (`check_play.jump_graph(G, CP.CROUCH_JUMP)` is there for whoever adds jump tiers.)
- **Groups see across thin walls.** A group is a 128-u patch seen only through its two probes: two cells on either side of a thin wall
  can share a group, and a group spotted by one probe counts as spotted everywhere.
- **2.5D line of sight errs toward blocked under overhangs.** The height grid takes the highest solid over each cell, so a bridge, a
  balcony, a lintel or a roof blocks every line under it (a doorway with a wall over it blocks sight through it).
- **Ladders** cost their horizontal distance only (the real climb is slower: `sv_ladder_scale_speed` 0.78).
- **Footsteps** (`--audible`) are a straight-line distance through walls, with no occlusion and no walking quietly.
- One start per spawn entity, all leaving at once; the round's freeze time and buy time are not modelled.

## Movement numbers (`create/movement.py`)

| Number | Value | Source |
|---|---|---|
| Run (knife out) | 250 u/s | reported by cs2-nav `constants.rs` |
| Crouch-walk | 85 u/s | reported by cs2-nav |
| Ladder scale | 0.78 (`sv_ladder_scale_speed`) | reported by cs2-nav |
| Gravity | 800 | reported by cs2-nav |
| Step | 18 u | `sv_stepsize`; the repo's tools already used it |
| Jump | 55.83 u | reported by cs2-nav |
| Crouch-jump | 66.02 u (55.83 + 10.19) | reported by cs2-nav |
| Player | 32 wide, 72 high (54 crouched); eye 64.09 (46.08 crouched) | reported by cs2-nav, which credits Valve's CS:GO Mapper's Reference |
| Knife, C4 | 250 u/s | community tables |
| AK-47, Galil AR | 215 u/s | community tables ([tradeit.gg](https://tradeit.gg/blog/cs2-weapon-stats/)) |
| M4A4, M4A1-S | 225 u/s | community tables (tradeit.gg) |
| AWP | 200 u/s (100 scoped) | community tables (tradeit.gg lists 200; the scoped value was not on a page we could read) |
| AUG / SG 553 scoped | 150 u/s | community tables (not on a page we could read) |

cs2-nav gives no measuring method for the jump heights, and the Mapper's Reference is the CS:GO page (CS2 is assumed to keep the hull).
tradeit.gg says its table was checked against a community spreadsheet and Valve's update notes, but not how the speeds were measured; the
cs.money "how to move" page was not readable on 19 Dec 2026 (HTTP 403). So every number above is **reported**, not In-game verified.
Before 19 Dec 2026 the tools disagreed: `check_play.py` jumped 54 u, `tools/reach.py` 56 u, and `gen_gameplay.py` timed both teams at
215 u/s; none modelled the crouch-jump.

Where the numbers are used:

- `tools/reach.py`: the fill jumps 55.83 u and, as a second tier, crouch-jumps 66.02 u; floor outside `--area` that only the crouch-jump
  reaches is the `crouch_jump` warning (a 56-66 u ledge: a boost or escape spot). A two-cell hop joins a ledge's foot to its top across
  the strip beside the wall where the player box does not fit.
- `create/check_play.py`: check 1's stuck pockets say whether a jump, only a crouch-jump, or nothing gets out; only the last fails.
  Check 9 counts `point_nav_walkable` entities as nav seeds (core/base.fgd: nav is generated there and wherever ground movement reaches
  from it; `gen_gameplay.place_competitive` writes them) and reads NONAVSPACE and NONAVNONSOLID boxes as no-nav alongside NONAV
  (core/markup_volumes.fgd `navProperty_NavGen`).

**Todo (In-game):** measure the highest ledge a crouch-jump reaches with `cl_showpos` on a stepped test wall (54, 56, 58 ... 68 u), and
the run speeds over a timed straight; record them here with the CS2 build.

## Sources

- cs2_meeting_points write-up, method and caveats: <https://janericnitschke.github.io/cs2_meeting_points> (read 19 Dec 2026)
- cs2_meeting_points / cs2-nav source, MIT: <https://github.com/JanEricNitschke/cs2_meeting_points>,
  <https://docs.rs/crate/cs2-nav/latest/source/src/spread.rs>, <https://docs.rs/crate/cs2-nav/latest/source/src/constants.rs>
- Weapon speeds, community tables: <https://tradeit.gg/blog/cs2-weapon-stats/>; <https://blog.cs.money/en/games/how-to-move/> (not readable on 19 Dec 2026)
- CS2's own entity definitions, read-only: `game/core/markup_volumes.fgd` (`navProperty_NavGen`: WALKABLESEED, NONAV, NONAVNONSOLID,
  NONAVSPACE) and `game/core/base.fgd` (`point_nav_walkable`)

Written by Claude (AI); not hand-written.
