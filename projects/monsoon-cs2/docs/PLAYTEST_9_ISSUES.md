# Playtest 9 issues (skink52, 22 Dec 2026, from the last deployed build; may not all still apply)

Status key: open / investigating / investigated / fixed (simulated) / seen in game. Steam and CS2 now run non-admin, so the map can be
launched and tested locally (incl. server-side plugins for performance) - keep windows minimised/inactive (no focus stealing).

| # | Issue | Area | Status |
|---|---|---|---|
| 1 | Class select at map load / round start: the UI is unresponsive at that stage | script (src/ HUD / class menu) | fixed (simulated): cvars re-set every round + 45 s after load, warmup ended; pick window after any freeze, HUD fallback 2 s; clickable class menu (input capture, MOUSE1/2 kept as fallback) |
| 2 | Staircase south of the temple: players get stuck between it and the dirt mound the temple sits on | generator (temple stair / mound) | investigated: ghat flight (mv_temple approaches 947-956) vertical north face + 45-68 deg bank = 32 u unstandable slot; fix stone glacis |
| 3 | SUPPORT should start with a P90 or M249 | script loadouts | fixed (simulated): KITS.mg weapon_m249 "M249" on both sides (one vdata entry: the same gun for T and CT) |
| 4 | Helicopters great to fly but slightly too simulator-like: faster take-off and altitude change | script (src/30_heli.js) | investigated: spool 3.0 s (lift-off 2.7 s), low TW_MAX margin, hover-hold VZ capped; fix config tune (lift-off 1.8 s, climb +40-50 %) |
| 5 | No obvious T helipad, no marked H | generator (pads) | investigated: T pads are bare earth (mv_places camp 2123-2130), no H prop for T; fix new helipad_t + windsock_t |
| 6 | Large open empty area west of T spawn (old pad?): make it a command centre / munitions reserve; 2 pads per side is enough | generator + dressing | investigated: it is old pad t_1's cleared rotor disc (-4770,2470), airframe always parked; fix 2 T pads + command post/munitions reserve |
| 7 | Second helicopter per side: a side that has lost 300 tickets gets a 2nd heli; the other side gets theirs once below 200 tickets | script | investigated: feature absent (PER_SIDE 1, one heli sound set per side); design = reserve airframe unlocked at own tickets < 200 |
| 8 | "Welcome to the valley" sign in CT spawn stands in the middle of a path | generator | investigated: mv_places:1931 uses the gate radial yaw, placed before road keep_path, no check; board crosses road 0; fix move to (2810,-2390) |
| 9 | Props lack realistic detail: hay cart, pots, some huts | generator / models | investigated: own p_village meshes - capped wheel disc hides spokes, sealed jar mouth, flat single-segment thatch courses, no mud band |
| 10 | Concrete bunker ("public toilet") south of the bridge looks great but can't be entered: make it enterable | generator | investigated: french_bunker passage 35.5 u, door 43 u, open leaf blocks west end, not in check_play DOORS; fix widen + rework |

Clarified by skink52 (22 Dec): issue 7 rule = when a team's OWN remaining tickets fall below 200, that team gets a second helicopter.
Applied to each team separately; the losing team gets it first, so it has two helicopters for longer. (No dependence on the other team's count.)
Plan with per-issue fixes and job split: scratchpad pt9/PLAN_PT9.md (22 Dec).

## Added 22 Dec (skink52)
| # | Item | Status |
|---|---|---|
| 11 | Shrink the foot-playable space in the two map corners without a T or CT spawn; helicopters can still fly there | open |
| 12 | At least 10 more visual improvements | open |
| 13 | Last job: real in-game performance test, then add follow-up work from its results | open |
| 14 | Gopura round arch -> Khmer lintel, and paddy rice rows (previously held) | open |
| 15 | Safe spawn areas: no instant sniping into a spawn from the enemy base or across the map; perimeter fences around both bases; tie in with the spare-pad builds | open |
| 16 | CT base: less incentive to stay in base and snipe | open |
