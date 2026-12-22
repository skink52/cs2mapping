# mg_coldfront script: first review, what was found and what was done

AI-generated (Claude) for skink52, 23 Dec 2026. **Everything here is simulated** (stand-in engine, type check, API check); nothing was seen in CS2.
37 findings came in. 1 = 20, 2 = 10 and 3 = 23 are the same fault, so there are 34. Every one was checked in the code first.
**No finding was wrong as a whole; one part of 2 / 10 is rejected.** `r1` below = `node test/test_review1.mjs <number>`; "engine" = the stand-in engine now fails in every test when it happens.

## Findings

| # | Weight | Finding | Verdict | Fix | Test |
|---|---|---|---|---|---|
| 1, 20 | high | a gunship seat at the head of the list blocks grenades and the better gun | right | `stkPick`: grenades, gun, then the gunship, and that only while one could come (`gsWhy`); a seat no round can use any more is dropped (`gsNever`) | r1 01 |
| 2, 10 | high | warmup, freeze time and convars sent once; the server's config comes later and wins | right, **one part rejected** | `ROUNDCFG`: read back at each round start and for some seconds after, wrong ones sent again; warmup ended by `GameRules.EndWarmup`. Values from monsoon's working tree on top of commit `b977ea2a` | r1 02 |
| 3, 23 | high | tickets fixed by the few men who are there at the first briefing | right | men who join in the first `TICKETS.YOUNG` (180) s, and the outer flags when they open, add their share for both sides | r1 03 |
| 4 | medium | a class asked for in the field also overwrites a later choice in the briefing room | right | due when he enters the briefing room, then forgotten | r1 04 |
| 5 | medium | an AFK driver is put out once; blocked = he keeps the tank | right | tried again every 1.5 s, after 4 times he goes to the briefing room | r1 05 |
| 6 | low | seat, briefing room, deploy: old health, no mines, no better gun | right | `deploy` always sets health and load | r1 06 |
| 7 | low | E timers of the last crew | right | reset for every man who gets in or out | r1 07 |
| 8 | low | a main gun from the ground is lost in a seat | right | what he holds is put away, not what he was issued | r1 08 |
| 9 | low | tubes read as "home" at the parking place after a reload | right | rack poses are kept and saved; tubes hang again after a round by the script alone | r1 09 |
| 11 | high | men set down on each other | right | `freeSpot`: free of men and of points given this tick, else a ring of 48 and 80 u, else he waits; crowds go in portions | engine, r1 11 |
| 12 | high | `tkFree` calls `TracePlayer` with unknown keys | right | a box trace of a man's size | engine, tank `men` |
| 13 | medium | fewer HUD copies in the map than in `CONFIG`: some men have no HUD | right | the slot is shared over the copies that exist | r1 13 |
| 14 | medium | hidden crew teleported every tick: no interpolation | right | `Move`; `Teleport` only for jumps over 100 u | engine |
| 15 | medium | the camera anchor may lag behind the hull | right, needs the map | `cf_tank_<id>_cam` and `cf_gunship_cam` need spawnflags 2; `LAB.CAM_ANCHOR` "hull" follows the hull itself | in CS2 only |
| 16 | medium | a dead shooter is handed over as attacker | right | a dead or missing pawn is left out; the kill is still booked | engine, r1 16 |
| 17 | low | recorders get a HUD | right | `HUD.SKIP` by name; they count as bots | r1 17 |
| 18 | low | shells explode on the sky | right | a hit above `map.sky_z` or outside the shell only ends the projectile | r1 18 |
| 19 | low | trail started before the prop is there, never seen to stop | right | start one tick after the move, stop with the hit | engine |
| 21 | high | nearly everybody is promised a gunship | right | one seat a side at a time, from 3:00, one man a capture, runs out after 90 s | r1 21 |
| 22 | high | any man within 190 u holds a tank back for ever | right | "STAND CLEAR" for 3 s, then the men inside the hull's place are set beside it | r1 22 |
| 24 | medium | 10 players: tanks decide | right | `CONFIG.SMALL`, see Balance | r1 24, `sim_balance` |
| 25 | medium | enemy in a base: death without a word; one step out starts the count anew | right | "LEAVE 6 ... 1"; outside the count runs back at half speed; area = base polygon and a disc at each opening | r1 25 |
| 26 | medium | the gunship pulls a man out of a fight | right | F held 0.5 s, F again gives it back; he boards only in the briefing room, his base or at an own flag | r1 26 |
| 27 | medium | at the rear of a damaged tank E only repairs | right | short E gets in, held E repairs | r1 27 |
| 28 | medium | six missiles that flares drew off close the lock for the rest | right | hits are counted | r1 28 |
| 29 | medium | neutral repair bays do nothing | right | they repair both sides | r1 29 |
| 30 | low | "MEDKIT" for a man who has one | right | no prompt | weapons `crate` |
| 31 | low | "B TAKEN" wipes out "ENEMY GUNSHIP" | right | rank 1 to 3; a lighter line waits | r1 31 |
| 32 | low | the help for a stuck tank is a free jump | right | only against a wall, both ways tried, a clear line to the new place, 30 s between two | r1 32, tank `stuck` |
| 33 | high | round change over 1,000 calls in a tick, reload too | right | one module a tick, men in portions of four | r1 33 |
| 34 | medium | a chain of pushed men has no limit | right | 80 places tried a tick, then the tank waits a tick; nobody is run over by it | tank core |
| 35 | medium | `leastCrowded` looks at every man for every point | right | gone; men are counted once a tick | bench |
| 36 | low | `hitIgnore` holds 46 entities, an engine trace takes two | right | hulls only, the two nearest to the line | engine |
| 37 | low | the perf line sorts 3,840 samples in one tick | right | counters by quarter millisecond; time spent in events is counted too | r1 37 |

**Rejected part of 2 / 10:** `mp_maxrounds 0` together with `mp_timelimit 0`. In custom mode that ends the match after the first round (gotcha `g-da972f`). The map keeps its values.

The stand-in engine is stricter than before: late convars, warmup, two ignored entities at most, unknown trace keys, a `Teleport` nine ticks in a row, men in men, trails on
parked props, dead attackers, missing HUD copies. With the **old** script it fails 19 of the 463 checks of `mock all` and counts 1,097 to 1,260 calls in the tick of a reload.

## Found by the new tests, not in the list

- Nobody could deploy at a flag: the middle of a group of deploy places was never a number (`vadd` without its third value).
- The help for a stuck tank never came: only a hull that did not move at all counted as pressed against a wall.
- A trail went on for a second at the parking place of its rocket.
- Three HUD numbers (feed lines, feed time, card age) were lost in a comment for a while; the check that compares `CONFIG` found it.

## Balance

Real layout (`data/layout_blockout.json` of 22 Dec 23:53 through `tools/export_layout.py`), whole rounds, the script's own rules, seeds from 701. `node test/sim_balance.mjs map=out/real/layout.json fight=2 ...`

| | 10 | 16 | 32 | 64 | 32 + 32 bots | Aim |
|---|---|---|---|---|---|---|
| rounds | 10 | 8 | 6 | 6 | 6 | |
| length, middle (shortest to longest) | 15:01 (11:13 to 17:02) | 13:43 (11:13 to 14:48) | **20:22** (19:40 to 21:05) | 16:15 (15:49 to 16:52) | 15:12 (13:20 to 15:43) | 12 to 20 min, none on the clock |
| East : West | 4 : 6 | 4 : 4 | 3 : 3 | **6 : 0** | **5 : 1** | even |
| bleed, share of losses | 24 % | 21 % | 24 % | 22 % | 20 % | 20 to 25 % |
| gunships shot down | 8 of 17 | 6 of 15 | 15 of 32 | 10 of 26 | 11 of 23 | 35 to 45 % (all: 50 of 113 = 44 %) |
| kills a sortie | **2.0** | **2.5** | 4.1 | 4.9 | 4.0 | 4 to 8 |
| tank life, middle | 142 s | 183 s | 147 s | 161 s | 115 s | 90 s or more |
| tank shells, of all kills / without rifles | 15 / 31 % | 9 / 19 % | 9 / 23 % | 5 / 19 % | 3 / 14 % | 25 / 40 % at most |
| gunship seats at the own home flag | 0 | 0 | 1.0 | 1.0 | 2.0 a round (won back from the enemy) | none for standing there |

**Still off**: 32 players run a little long; with 10 and 16 the gunship kills less than 4 (five to eight enemies in the whole town); with 10 players 3 of 10 winners kept over half of their tickets.
A single line of gunships has an error of 7 to 12 points; the sum over all sizes is the better number.
Research g1's own model as a cross-check: 16 to 45 % by size when each gun can be used three quarters of the time, 58 % when both always can.
Enemies in a base: in no round did one of the test's men go in, so camping is covered by its own test (r1 25), not by these rounds.

**What is assumed, not measured**
- The infantry fight is a hit chance with a line of sight. `fight=2` was set so that 64 players die 1.1 times a player-minute, as in monsoon's mixed set; the same value is used at every size. The earlier numbers (synthetic map) used 0.55.
- The test's men walk to flags by a weighted random, do not look for a roof and do not hide from a tank.
- Crews (`test/crews.mjs`): up to three men a side with an AA tube and three with a rocket (one for every five men). **Changed for this run:** two of three put the rocket tube away after 10 s without a tank, the third shoots it at men, 6 degrees off.
  Before, rockets made 66 % of all kills with 10 players, because every man with a tube fired it at men with 2.5 degrees. If real players do use the racks like that, rockets are the next thing to cut.
- How well people aim an AA gun: half of the rounds hit in these rounds.
- The older results in the first report came from the synthetic map with men who walked through a 64 u grid. They are not comparable line by line.

### What the layout must answer (not changed here, another agent owns it)

1. **Flag D**: the locomotive `D_shunter` (270 x 90 at 2010, -1520) covers the pole at 1896, -1572 by about 10 u. The same in the v3 draft of 23 Dec.
2. **Willow `B_willow2`** at -1330, 1500 grows through the deck of the salt bridge, 23 u from its edge. The tanks' grid calls the deck free, so a tank pushed men into the trunk in 3 rounds. Gone in the v3 draft.
   The exporter now notes both kinds (a tree in a deck, a flag pole in a solid).
3. **East wins at 64 players**: 10 of 11 rounds, by 130 tickets of 784. When the two sides change grounds (`swap=1`), West wins 3 of 5 by 45. So it is mostly the ground: flag E falls 1.0 to 1.4 times a round, flag A 3 to 5 times, whoever starts there.
4. Deploy places at B and D are nearer to the pole for East: B 1,550 against 1,830 u, D 1,570 against 2,780 u to walk. Giving both sides East's places did **not** remove the advantage (4 of 4 for East), so the reason is more likely flag E's hall.
5. The v3 draft (bridges, river parts, ruins) goes through the exporter without a fault of section 12.2. The balance must be measured again on the file that is adopted.

The rules changed for this are in DECISIONS, "Rules changed by the script fixer". From the work order of DESIGN_REVIEW everything is in the script except the event `gunkill`: contract 1.1 with the server plugin does not know it.

## Checks after the last change

| Check | Result |
|---|---|
| `api.py --strict --check`, `tscheck.sh` (synthetic and real build) | 0 problems, OK |
| `test_review1` / tank / tank maths / gunship / weapons / HUD / `mock all` / exporter | 123 / 126 / 52 / 246 / 225 / 33 / 465 / 12 green |
| script ms a tick, 64 humans, `--jitless`, busy PC: base / all in | median 0.58 to 0.93 / 1.71 (gates 1.4 / 2.3) |
| engine calls, average / worst: base; all in | 210 / 418; 286 / 436 (gates 400 / 800) |
| round change, worst tick: base / all in | 710 / 760 calls |
| script reload in the middle of a round, worst tick | 312 calls (was 1,083) |

Tests that were changed because a rule changed: ticket and HP numbers in `test_review1` 03, `test_tank` rules, `mock` fallback, `test_gunship`; the crew without a gunner may now kill nobody (it must only hit);
the g1 model is a cross-check with wide limits (10 to 56 % by size), the HP come from whole rounds. The HUD test counted men who had just deployed as "warned too late": now it counts those who stood in the field.
