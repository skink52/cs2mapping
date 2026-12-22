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
- Street 300, open road 400, field 240, reverse 150 u/s; turn 45 deg/s standing, 36 at speed. Turret 40 deg/s, gun +18 / -8 deg, reload 5 s.
- One man drives and fires the main gun; seat 2 is an exposed roof MG. Any infantryman may crew.
- Fixed damage per face: about 5 rockets front, 3 side, 2 rear. Rifles do nothing. One repairer counts.
- One a side from 0:45, respawn 100 s; the second when the side's own tickets fall under 40 % (skink52's second-helicopter rule).
- Lanes (clear): straight 260+, 90 deg corner 440 (520 house to house), sharper than 90 deg 520, gate 260, wagon gap 300, bridge 440, corner to gate 400.
- Infantry-only ways 145 u or less, or bollards. Kerbs 8-12 u, blockers 44+; no heights of 24-44 u near tank ground. No tank lane under another.
- No drop over 24 u beside tank ground without a 44 u parapet. Slopes 20 deg, 30 at most. Headroom 260 (135 minimum).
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
- Still open: script cost, zoom, launcher trigger, sound, vis levers.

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
