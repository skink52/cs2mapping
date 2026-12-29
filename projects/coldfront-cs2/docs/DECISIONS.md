# mg_coldfront: settled decisions (22 Dec 2026)

Working name `mg_coldfront`, folder `projects/coldfront-cs2`, prefix `cf_`. These were settled from the phase 1 research and are fixed inputs
for the layout and mode design. Change one only with a written reason and a new test. Nothing here has been seen in CS2 yet: all numbers
are simulated or derived unless a line says otherwise.

## Brief (skink52)
"working tanks 1-2 a side like helicopters, CTF style like monsoon, good performance, and the air to be being a gunner in a gunship (which
can be shot down). if you opt to do the new map, design is up to you, but AAA is the bar, with good in game performance." 64 players.

## Setting
A fictional border town in a potash valley, central Germany, October 1987, the first morning of a war. Invented names only. White salt heap
and mine headframe as the unique landmark; funnel-shaped market, church, old stone bridge, rail yard, border strip, radar hill. Cool, clear
or pearl-overcast day (monsoon owns warm afternoon, trenchwarfare owns night). West: olive, covered helmet. East: tan-brown, flat helmet.
Sides look different, stats and travel times are equal.

## Mode
| Item | Value |
|---|---|
| Flags | 5, free capture; 3+ bleeds; 3 active when under 20 players |
| Flag radius / capture | 300-420 u; about 12 s for four men; vehicle crews neither capture nor block |
| Distances | neighbours 2,200-2,900 u; base to first flag about 3,000 u; travel times of the two sides within 0.7 s |
| Tickets | 150 + 22 x players a side; fixed bleed about 20-25 % of losses; no snowball bonus for the leader |
| Play area | aim 10,000 x 8,000 u, stop at 12,000 x 10,000 u; contested flags within 3,000 u of the centre |
| Sightlines | lines over 2,000 u rare; open crossings 350 u at most; none into a spawn |
| HUD | less text is better; 8 layout copies, 12.5 KB each; hudGuard from day one |

## No shop in the map script (skink52, 22 Dec 2026, all three warfare maps; overrides SCRIPT_PLAN sections 2, 3, 5, 10, 11 and point 2 of 18)
- skink52: "we don't want a local copy of the shop script - server side, or no shop. it's unnecessary bloat to the script. killstreak management is map side."
- The script holds **no shop, points, prices, purchases, armory card, ownership or skin list**, and no local stand-in for the plugin's economy.
- Towards the plugin the map does three things only: it reports events (names and counts), asks what a player wears, and puts on skins the plugin announces
  (`i1` with a model path) if that model is loaded and fits the side and class. No plugin = no shop, class uniform, everything else works.
- **Rewards earned by play live in the map script**: gunship seat, second tank, streak rewards. What earns them (our choice, tune in the balance sim):
  a streak = enemy kills since the last death, a flag capture counts 2, a defence 1, a destroyed crewed vehicle 2. At 3: grenades. At 5: the better weapon of
  the class (`up`). At 6, or at once for a flag capture: one gunship seat token. All end with death, team change or disconnect. Toast + one key to take it,
  never a weapon swap by itself in a fight. No meter of points on the HUD: only the toast and, at most, the streak number.
- Rules of play stay local for everyone: one ammunition crate a man, its cooldown, class limits, medi-shots.

## Tank
- One box 300 x 146 x 105 u for both tanks (Leopard 1A5 and T-55AM class). Scripted hull moved with `Move`; velocity-driven body is the fallback.
- Street 300, open road 400, field 240, reverse 150 u/s; turn 45 deg/s standing, 36 at speed. Turret 50 deg/s (was 40; skink52 drove it on 23 Dec), gun +18 / -8 deg, reload 5 s.
- One man drives and fires the main gun; seat 2 is an exposed roof MG. Any infantryman may crew.
- skink52's first drive (23 Dec): speed, bends and kerbs good; the far view (420 back, 100 up; 520 on open ground) stays. It climbs 34 u and spans a hole up to 110 u wide. The empty roof gun turns with the turret.
- skink52's second drive (24 Dec): no invisible walls at holes, trenches, banks and cliffs. A tank may fall, get stuck or turn over: turned over it dies, stuck it stays until either side destroys it (or 60 s after it was left). Built and simulated: `docs/SCRIPT_TANK.md`, "Holes and drops". Water deeper than a ford does not stop it either (our choice: it wades slowly and cannot get out between quays).
- Same drive: the white aim dot goes, the player keeps their own CS2 crosshair; a small red crosshair shows where the cannon points. Hold E must reach the roof gun (the fault was in the test yard's own key helper). The tank needs at least a subtle camouflage; barrel smoke and shell are liked. Paint is to be a shop cosmetic, and tank upgrades are to exist: the map only takes names and levels from the server (`docs/SERVER_TANK.md`), no prices.
- Ours, to be confirmed by skink52: a driver who loses his tank by his own fault waits 30 s longer for the driver's seat than others (130 s, at most 390 s); his own side can destroy a stuck empty tank, for no reward; the first driver at the pad decides the paint; damaged look from half health.
- Repair (skink52, 24 Dec): a blowtorch in the Zeus slot (`weapon_taser`). Knives are never replaced: they are the players' own. Slow repair by hand (hold E) for everyone, fast with the torch for SUPPORT.
  **Built in the script, simulated, not seen in CS2:** by hand 5 % a second, with the torch 15 %. The torch is in SUPPORT's hands only while they hold E at the hull; then their own weapon is back. Rules and numbers: `docs/SCRIPT_WEAPONS.md`, "Torch".
- Ours, to be confirmed by skink52: nobody repairs in the 10 s after a hit, by hand or torch (before: half speed for 5 s); the torch frees a track that a mine stopped in 2 s, also under fire;
  SUPPORT can burn an empty enemy tank outside its base down with it (SABOTAGE, 8 % a second; `CONFIG.TORCH.SABOTAGE: 0` takes it out). Bots do not repair, as before.
- Fixed damage per face: about 5 rockets front, 3 side, 2 rear. Rifles do nothing. One repairer counts; a torch takes over from a hand.
- One a side from 0:45, respawn 100 s; the second when the side's own tickets fall under 40 % (skink52's second-helicopter rule).
- Lanes (clear): straight 260+, 90 deg corner 440 (520 house to house), sharper than 90 deg 520, gate 260, wagon gap 300, bridge 440, corner to gate 400.
- Infantry-only ways 145 u or less, or bollards. Kerbs 8-12 u, blockers 44+; no heights of 24-44 u near tank ground. No tank lane under another.
- No drop over 24 u beside a tank LANE without a 44 u parapet (a rule for the map's roads; since 24 Dec the script no longer stops a tank at one). Slopes 20 deg, 30 at most. Headroom 260 (135 minimum).
- Men: pushed under 140 u/s, hurt 140-200, killed from 200; friends never hurt.

## Gunship
- Fixed circle on the map centre: radius 3,200 u, height 3,200 u over the town, 60 s a lap; 60 s on station; both models drawn 955 u in span.
- Gunner's pawn rides aboard, hidden. A / S / D pick 25 / 40 / 105 mm, MOUSE1 fires, MOUSE2 zooms (hidden scoped weapon, FOV 40 / 20; unproven), SPACE drops flares.
- Earned, not available from the start: first possible at about 4:00, 3 a side per round at most, one in the sky at a time.
- HP 500 + 22 x enemy players; rifle damage capped at 3 HP/s for the whole team; AA 6 a hit; missile 200. Target 35-45 % of sorties shot down.
- Roofs or cover over at least 45 % of each flag circle. Harmless to men inside their own spawn sanctuary.
- Two neutral AA guns 1,500-3,000 u off centre, range 8,500, elevation 8-85 deg, open sky above 25 deg.

## Infantry anti-vehicle
Disposable launcher racks (AT and AA) at flags and bases for everyone; one SUPPORT/engineer class with 2 rockets, mines and repair. No separate AT class.

## Budgets
| Item | Target | Stop |
|---|---|---|
| Ground view triangles, incl. sky | 3.0 M avg | 4.5 M worst |
| Gunship wide / zoomed view | 3.5 M / 1.5 M | 5.0 M / 2.5 M |
| Single scene objects in view / map | 300 / 800 | 600 / 1,200 |
| Static props / faded props | 5,000 / 0 | 6,500 / 200 |
| World meshes / aggregate fragments | 2,500 / 8,000 | 4,000 / 12,000 |
| Materials / texture memory | 300 / 1.5 GB | 400 / 2.5 GB |
| Networked entities / nav areas | 1,200 / 5,000 | 2,000 / 8,000 |
| Script, real, 64 humans | 4 ms avg | p99 7, max 10 |
| Script gate offline | `node --jitless`: 1.4 ms base, 2.3 all-in; 400 calls avg, 800 max; 40 traces a tick | |
House bodies and roofs are closed world meshes (props never block vis). Concealment never fades. No always-on fog sprites.

## Sound
Design with normal positioned sound. The only recorded dedicated-server test had positioned custom sounds silent, but that server ran the addon
as loose files; skink52 (22 Dec) believes the unpacked hosting is the cause, not the sounds. Not yet confirmed with a Workshop-mounted build.
Fairness-critical warnings (siren, 105 whistle, tank near, missile) always have a visual cue as well, and the script can switch them to
non-positioned one-client events with one CONFIG flag if a Workshop-mounted test is still silent.

## Must be proven in CS2 before the world is built
1. Moving hull against men; bullets reporting the hull. 2. Zoom through a held scoped weapon under the custom camera. 3. Hand-held launcher
trigger. 4. Positioned sound from a Workshop-mounted (packed) build on the dedicated server. 5. Real script time at 64. 6. Vis levers (`tools/visblocker`, prop occluders) on a test map.

### First CS2 result, 22 Dec 2026 (bots, listen server, 3 of 18 cases, provisional; full table in `lab/STATUS.md`)
- A plain solid hull moved by script traps players (20 of 24 stuck). **Never use form `solid`.**
- `excl` (players pass, bullets stop, the script pushes men out) and `solidpush`: 0 of 24 stuck. Working choice: `excl`, until E2 is complete and E3 and E10 agree.
- The push-out can move a man up to 228 u in one step. To judge by eye; the alternative is that a fast tank runs him over.
- Second run, 22:10: bullets stop on a moving `solidpush` hull (16/16 traces; 115/115 live shots at the standing one). `excl` on the move not measured yet.
- Third run, 23:16: bullets stop on a moving `excl` hull too (16/16 traces; 32/32 aimed live shots at the standing one). **`excl` is the hull form.**
- The 228 u set-down is replaced by a sideways glide at hull speed + 40 u/s (simulated: longest step 9 u in the open, 15 u in a corner). Not seen in CS2 yet.
- Fourth run, 23 Dec 00:49: glide push-out 540 passes, 0 stuck, step 13 u at most; riding and exits clean; four tanks 0.66 to 1.04 ms a tick on a busy listen server. **Build: `excl` hull + `Move` + glide.**
  Still open: script time on a dedicated server, how the turret looks on a client, zoom, launcher trigger, sound, vis levers.

## Design approved, 22 Dec 2026, midnight (main session; skink52 can still change it)
`docs/DESIGN.md` and `data/layout_blockout.json` are the design. All changes against this file that `docs/DESIGN_REVIEW.md` lists are accepted:
- AA guns elevate 10 to 85 degrees. Church 1,050 u; the white mountain stands in the 3D sky.
- Under 20 players: 30 + 22 tickets a player, bleed from two flags, first tank at 2:00, respawn 240 s, no second tank.
- Gunship seat: six kills, or the one man with most time in the circle at a capture; for 90 s; not before 3:00; gunship kills do not count towards a streak.
- A flag is taken by the difference in men; "contested" only when equal.
- Tank parks lie inside the sanctuary (this replaces SCRIPT_PLAN 12.1).

The **work order for the script** in `docs/DESIGN_REVIEW.md` is approved and belongs to the script fixer. Who writes what: `tools/layout_export.py` (layout to script data and grids) = script fixer;
`tools/gen/` (layout to .vmap) = generator. Both read only `data/layout_blockout.json`.
Still off target, to be tuned: tank shells 30 % of kills with 10 players (limit 25), gunships shot down 8 of 8 in two 64-player rounds (aim 35 to 45 %).

## skink52's answers, 23 Dec 00:20 (they win over everything above)
1. **Layout approved with changes:** "good but the river would need bridges etc. also with the amount of buildings thats a lot of detail that will be needed, so some areas could be
   destroyed to allow for it." So: believable bridges wherever men, tanks or the line cross the water, and what belongs to a river (banks, quay walls, steps, a weir, a blown bridge);
   one or two destroyed quarters (burnt-out shells, collapsed roofs, rubble, a cleared lot), the rest nearly whole; fewer full houses. The 52 checks are measured again.
2. Shorter rounds under 20 players: yes. 3. AA guns neutral: yes. 4. Gunship seat for six kills or the man longest in the circle: yes.
5. **Support class at a streak of 5: a second rocket load** ("rockets would be cool"), not grenades. Smoke, incendiary and HE grenades also come from the server's upgrade shop: plugin side only.
6. **1980s soldiers from the Workshop,** "but make sure theyre unique": the two armies clearly different, a few different men a side, none that monsoon or trench warfare uses. Exactly the
   four items named in the question may be downloaded. They and anything made from them stay out of both GitHub repos; note the authors.
7. Script cost on a dedicated server: "however you can do it without me there" = the temporary copy in `game/csgo/maps`, removed afterwards. No Workshop upload.
8. WARFARE art and fonts for Coldfront may go into this public repo, with the font licences beside them (`design/warfare/CREDITS.md`). Nothing else from the private repo.

### Layout change 1: contract between the layout and the generator
The new layout file comes later tonight. Additions to the format; code must accept files with and without them:
- every building has `state`: `whole` | `damaged` | `ruin` (missing = whole). Damaged: roof holes, broken windows, scorched walls, footprint and collision as before. Ruin: walls of uneven height
  from `ruin.walls` (a list of `{line, h}`), no roof, floor of rubble from `ruin.rubble` (polygons with height), walk-through where the layout says so.
- `bridges`: `{id, kind: road|foot|rail|blown, line, width, deck_z, clear, tank: true|false, parapet}`; `river_parts`: `{id, kind: quay|steps|weir|bank|pier, line or poly, z0, z1}`.

## Rules changed by the script fixer, 23 Dec 2026 (tuned on the real layout, simulated only)
Whole rounds of the script on `data/layout_blockout.json` through `tools/export_layout.py` (this file calls it `layout_export.py`). Results and assumptions: `docs/SCRIPT_REVIEW_1.md`, "Balance".
| Rule | Was | Now | Why |
|---|---|---|---|
| Gunship HP | 500 + 22 x enemies | 100 x enemies, at least 400, no more than 15 enemies count (500 / 800 / 1,500) | the damage it takes grows with the men only until both AA guns and both AA racks are in use. With the old rule 15 of 17 were shot down with 64 players |
| Tickets, 20 and more players | 150 + 22 x players a side, bleed 0.62 | 80 + 22 x players a side, bleed 0.56 | the ways of the real map are longer: 32 players needed 22:47, and 28 % of the losses were bleed |
| Tickets, under 20 players | 30 + 22 x players a side, bleed 0.62 | 10 + 14 x players a side, bleed 0.38 | 10 players meet less often: 24 minutes and 37 % bleed. Now 15 minutes and 24 % |
| Gunship guns | g1's numbers | 25 mm 12 damage in 30 u, 6 a second; 40 mm 60 in 40 to 110 u, 3 rounds, 10 s; 105 mm 120 in 80 to 200 u, 20 s | 25 kills a sortie before, 4 to 5 now with 32 and more players (the work order's "hard cut") |
| Seat for the gunship | a token for every man who takes a flag | six kills, or the man longest in the circle; one seat a side at a time, not before 3:00, gone after 90 s; he boards only from the briefing room, his base or an own flag | everybody had one; standing at the home flag earned it |
| Enemy in a base | dead after 6 s | 6 s on his screen; outside the count runs back at half speed instead of starting anew; the area is the base with a disc at each opening | stepping out for a moment allowed camping behind the walls |

## Script time budget for the tanks (23 Dec, 64 players, dedicated server)
- Four tanks driving, nobody near: at most **0.5 ms a tick** (our own limit since phase 1). Four tanks with men crowding round them: at most **1.0 ms** (the coordinator's suggestion, taken).
  Worst single tick at most 4 ms (a tick has 15.6 ms). Measured with `lab/tools/server_cost.py`: 20 and 60 bots, long and short run.
- If it is over, this goes first, in this order: (1) `grid` ground instead of traces; (2) far men tested every 4th tick, only men within 400 u every tick; (3) hull solved at 32 Hz when no man is
  within 400 u; (4) a parked or empty tank costs nothing; (5) three tanks at once instead of four. The push-out itself is not touched.
- 23 Dec 01:28, coordinator: 0.5 / 1.0 ms stays the aim; 0.6 / 1.2 ms on a quiet PC is accepted for a first build; a worst tick over 4 ms is not.

**Landmarks (23 Dec, management session):** church, town hall, gate rooms, gate towers, Vault: `cloud/coldfront-market`. Roundhouse: `cloud/coldfront-rail`. The house kit leaves them out.

**Bots (skink52, 23 Dec, all maps):** none by default, no "fill until n players" logic, no chat command (players who are not moderators could use it). The nav mesh stays; the server adds bots with `bot_add` or `bot_quota`, the map never adds or kicks one. The script looks once at each round start whether bots are in the game (`game.bots`) and runs their roles in that round or not. The gunship's own cover fire and the AA need no bot and stay.

**Chat words (skink52, 23 Dec, all maps):** the script never answers a `!` word it does not know and shows no `!help`: players use those words for the server's plugins. Our four shortcuts stay; each also has a key or a menu.

**Ten more points for Coldfront (skink52, 27 Dec):** "keep working on coldfront since it seems you'll have spare time. it can have another 10%. I'd like you to focus on interestint, logical, solid walkways sightlines and having good chokepoints and flanks, as well as visual appeal of props and the world - remember the quality bar, and that props made out of blocks/meshes fall far below. details like frost kn windows and windows that are breakable etc."
**Motorbikes, to explore (skink52, 27 Dec):** "2 a side at any given point, can be destroyed, woukd need to have correct poses, support a driver and passenger? that way the map opens up a bit?" and "be able to show the right skins in 3rd person". Not decided: a lab test first.
**Flags (skink52, 28 Dec):** "we want smooth flag anims too like on monsoom".

## skink52's words, 27 and 28 Dec 2026
- "yes deep winter. make sure the staircases lead ti some elevation thats useful too". The year stays 1987, the month becomes December.
- "pole from staircase blocking a window": nothing of a stair stands before a window or door.
- "the houses are lacking depth and detail; no down pipes, no windowsills, nothing at ground level or to take away from the square meshes. detail needs to be brought up a bar, and logical placement reinforced when doing so"
- "the stairs would probably have things like firewood stored beneath them - you should have a reviewed thinking of possible details to add"
- Motorbikes, two a side, driver and passenger with their own uniforms: the rider test in the lab decides.
- "we want smooth flag anims too like on monsoom"
- Frame rate of the winter market (28 Dec, cut-out without script and HUD, no bots, 1280x720: v17 284 median and 229 worst, now 229 and 183): "thats fine, 183fps at slowest view is acceptable". No cut that anybody can see. The full map will be lower (v17 whole: 127 worst); told so.
- Test addons mg_cfcut17, mg_cfcut18, mg_cfsnow, mg_cflab: "remove them once the full build is done" (28 Dec).
- Motorbikes (28 Dec): "build both bikes yourself like the tanks." Two models of our own, one a side; work may run in parallel.
- Motorbikes ride at "low simulator level, no self driving - so they should be able to climb slopes, etc" (28 Dec).
- Breaking things (29 Dec): "having breakable environment and props is a good addition too"; "walls that tanks/significant damage can break too - such as the concrete walls lining the street"; "i dont expect every concrete wall to break, but ones that open up interesting sightlines could have a visual tell such as cracks, and could be destriyed to open up another angle"; "rpgs could open them up too". Done as eight cracked sections, four a side of the map, chosen by the view each hole opens (`tools/gen/breaks.py`, `src/48_break.js`).
