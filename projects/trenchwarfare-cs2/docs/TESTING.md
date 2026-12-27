# mg_trenchwarfare CS2 test: what to check

AI-generated (Claude) for skink52. This is the in-game checklist for the remaster: every item here can only be settled by CS2 (the
compiler, Hammer or the running game). Each item says **how** to test, what to **expect**, and **where to record** the result.
Until an item is ticked, it is **NOT YET TESTED IN CS2**. Everything before this point is **simulated** or checked offline
([SCRIPT.md](SCRIPT.md), [REVIEW_WORLD_1.md](REVIEW_WORLD_1.md), [PRESENTATION.md](PRESENTATION.md)).

**Version under test:** the remaster, 12 Nov 2026. The map is the chain's final vmap; write down the CRC32 that
`python -u tools/deploy_tw.py` prints (`a109a678` for the 12 Nov chain, which ran before the sound emitters existed: re-run `--chain`).
Deploy, compile and force-compile the HUD first ([BUILD.md](BUILD.md)). After copying new files: `disconnect`, then `map mg_trenchwarfare`.

**Reporting.** Only report what fails: what you saw, where (`!pos` line), and the console lines. Anything you don't mention counts as passed.
Every script console line starts `[tw]`.

**Where to record:**
- **R**: the [Results](#results) table at the end of this file. One row per item that failed or needs a note.
- **BL**: [BUILD_LOG_1.md](BUILD_LOG_1.md), in the section named.
- **RS4**: [REVIEW_SCRIPT_1.md](REVIEW_SCRIPT_1.md#open-questions-only-cs2-can-answer), "Step 4: bots".

Test in this order: a failure early (compile, script start) makes the later sections meaningless, so stop there and report.

## A. Compile log (before launching)

Logs: `C:\source1\cs2port\logs\mg_trenchwarfare_assets.log` and `mg_trenchwarfare_build.log`. Save copies in `out/step9/logs/`. Send lines, not a summary.

- [ ] A1. Assets: grep `RESOURCE COMPILE ERROR` and `compiled, N failed`. Expect 0 failed, whatever the wrapper says. Record: BL "Errors and warnings".
- [ ] A2. Grep `referencing missing material` and `FAILED - these materials did not compile`. Expect none. Record: BL "Errors and warnings".
- [ ] A3. Forced `resourcecompiler -f -i` on the xml, css, js and svg. Expect each `compiled`, `0 failed`. Record: BL "Commands and times" row 5.
- [ ] A4. Map: `OK in N min - mg_trenchwarfare.vpk moved`. Record N and the vpk size: BL "Map compile figures".
- [ ] A5. Grep `DELETED`. Expect none naming `mortar_*`, `undergroundopen`, `woodsopen`, `tw_crater_smoke_*` or `tw_rain*`. Record: BL "Map compile figures".
- [ ] A6. `Charting N unique meshes` and `Packing N UV charts`. Expect lightmap still 2048, no `OUT OF MEMORY`. Record: BL "Map compile figures" (tw34: 24,754 / 1.37 M).
- [ ] A7. The nav generation line. Expect **under 5,000 areas** (estimate about 1,470; tw34 had 44,160). Record: BL "Map compile figures" and RS4.
- [ ] A8. Grep `Unconnected ladder`. Expect it for the two woods ladders at most (M4, known). Record: BL "Errors and warnings" (nav row).

## B. Hammer

- [ ] B1. Open `maps/mg_trenchwarfare.vmap`. Expect no error dialog and two trench systems with no man's land, aerodromes on both flanks and the briefing room below. Record: R.
- [ ] B2. `tw_script` (point_script) and `tw_hud` (custom_hud_layout) file fields are not red. Record: R.
- [ ] B3. Fly over the mortar pits, the 75 gun at (-2660, 900) and the woods ladders. Expect no ERROR models and no pink materials. Record: R (send the model / material name).
- [ ] B4. The 10 mortars are `prop_dynamic` named `mortar_t_1..5` / `mortar_ct_1..5`; the 4 blockers use `revet_planks_broken*_dyn`. Record: R.

## C. Spawn and rounds (listen server, alone, then with bots)

- [ ] C1. `map mg_trenchwarfare`. Console: `[tw] points: trench 20/20, heal 3/3, plane spawns 5/5, aircraft 5/5`. Send the line if a number differs. Record: R.
- [ ] C2. No `[tw] error in ...` line, ever, in any section. Send each with what you were doing. Record: R.
- [ ] C3. You spawn in the briefing room with the orders sheet (role, three lines, countdown from 4). Then you are at your post with the role banner. Record: R.
- [ ] C4. The cvars applied: `mp_roundtime` 8, `mp_timelimit` 42 (locally; a server may set its own), `mp_freezetime` 0, respawn on death, no buy menu. Record: R.
- [ ] C5. `mp_restartgame 1` twice, once while flying and once at the map table. Expect normal scale, walking, camera back, no frozen pawn. Record: R.
- [ ] C6. After a minute: `[tw] perf: X ms/tick avg, Y ms max, ... longest gap between thinks Z ms, errors 0`. Send the line. Record: R.

## D. Infantry

- [ ] D1. Kit: T gets Gewehr 98 + Luger, CT Lee-Enfield + Colt; magazines from vdata. Record: R.
- [ ] D1b. New models (13 Nov): Gewehr 98 (lawlordp), Luger P08 (Burdock), Lee-Enfield Mk III (Moony_State). In first person each sits in the hands like the old one (no giant weapon); the Gewehr and Lee bolts and the Luger toggle move on fire and reload; magazines drop. Record: R.
- [ ] D2. Get 3 kills without dying (bots). Expect a MARKSMAN headline and the Mondragon (T) or the Winchester 1907 (CT), 20 rounds and 4 spare magazines, two zoom steps. SHIFT+E and `!swap` toggle back, ammo kept. More: Z14 to Z17. Record: R.
- [ ] D3. Stand at a dressing station (support trench by a shelter) while hurt. Expect health and armour to refill. Record: R.
- [ ] D4. Walk the fire steps. Expect you can see over the parapet everywhere, CT x 1575, y -576..-320 included (M6: report if you can't). Record: R.
- [ ] D5. `!mortar` in the field, out of combat (1 Dec 2026). Expect to be at a free tube at once, health and armour unchanged; `!infantry` after 15 s brings you back with the rifle rounds you left with (streak weapon kept). Within 5 s of a fight: a toast, no move. `!air` in the field: a toast, only after your next death. Record: R.

## E. Mortar crews (`!mortar`, one human per seat or one human + a bot)

- [ ] E1. Plotter: E at the table brings up the wooden plotting board (your trench map, enemy line at the top). WASD moves the marker, MOUSE1 locks. The knife is out: MOUSE1 does not fire a pistol. Record: R.
- [ ] E2. Loader: E at the ammo box ("Take a mortar bomb"), E at the tube ("Load the bomb"), then SPACE / "[E] FIRE". Expect a launch sound and smoke. Record: R.
- [ ] E3. **Fire animation:** the tube recoils on each shot, then returns to idle. Expect it on all 5 tubes per side. Record: R (which tubes don't).
- [ ] E4. Nothing at the tube pushes or traps the crew; walk seat a to seat b in `pit_t_2` (`!pos` there; L1 stock shells). Record: R.
- [ ] E4b. **Pit sandbags (new 14 Nov):** in each side's pits, a fourth sandbag course on the front arc. Expect no floating or sunk bags and no bag in the tube, table or stores; the tube still fires over it; standing at a seat, the enemy trench line is hidden behind it (except at `pit_ct_2` SW and `pit_t_4` SE, two known dips). Record: R (pit + `!pos`).
- [ ] E5. Impact: a falling whistle about 2 s before, a blast and dirt at the marked point with spread growing with range. Record: R.

## F. Assist credit

- [ ] F1. Two humans crew one tube. A shell kills an **armoured** enemy (bot with armour). Expect the kill to the firer and an **assist** to the loader in the kill feed and scoreboard (REVIEW_SCRIPT_1 bug 7). Record: R.
- [ ] F2. A shell from a firer who switched team before it landed. Expect no team-kill credit. Record: R.

## G. Crew-death bug (the old "crew dies when firing")

- [ ] G1. Fire 20+ shells from each side's pits with bots around. Watch the console for `[tw] blocked <n> damage to mortar pit (...)` and `[tw] crew death: slot ... attacker ..., inflictor ..., weapon ..., own tube fired <s> ago`. Record: R, paste every line.
- [ ] G2. If a crewman dies at the moment his own tube fires, the `crew death` line names the attacker and inflictor. Send it: it is the only evidence of the cause (REVIEW_SCRIPT_1 #19). Record: R.

## H. Pilots (`!air`, then die or wait for the next deploy; do CT then T)

- [ ] H1. You start at an air spawn in the aircraft in **first person** (26 Dec 2026), nothing of your own body in the way, cockpit dials bottom centre. The help line ends in `E View`. E: chase camera behind; E again: first person. Die in the chase view: the next flight starts in it. Record: R.
- [ ] H1b. Bombing in first person: from level flight at 1,000 u and higher the ring lies under the picture (an arrow at the lower edge); in a shallow dive it is seen. Good enough, or should the view drop? Record: R.
- [ ] H2. Mouse steers, W/S throttle, A/D roll, MOUSE1 guns with tracers, MOUSE2 bomb (2, re-armed after 18 s); the bomb-sight ring shows where it lands. Record: R.
- [ ] H3. **Boundary turn (24 Dec 2026: larger area):** fly straight out at each map edge (x about 7500, y about 6500) and up to about 5400. Expect one smooth turn home to one side, no flip-flopping, no destruction, sky all the way. Fly north low over the wood: does the forced climb come too early? Record: R (`!pos` where it misbehaved).
- [ ] H4. **Dive sound:** dive nose down 25 deg or more at full speed. Expect a 3 s howl that follows the aircraft, again after you level out and wait 6 s. Record: R.
- [ ] H5. Crash into the ground: kill and explosion, credit to whoever last hit you within 10 s. Two lives, then infantry. Record: R.
- [ ] H2b. **Pilot sights on the HUD (17 Nov 2026):** the gun pip (ring and bead) sits where the bullets go (on the crosshair, or
  dimmed when nothing is in range) and the small amber bomb ring sits on the landing point (24 Dec 2026: 36 to 72 px, no longer the size of the blast). Turn hard:
  each becomes an arrow on the screen edge pointing at it (the bomb ring is often an arrow at the bottom in level flight). Check the
  arrows point the right way (rotation) and the ring changes size with height (scale): the offline checker cannot draw either. If the
  marks sit off the point they mark by a constant factor, the camera FOV is not 90 deg: change `AIR.SIGHT_HUD.FOCAL`. Record: R.
- [ ] H2c. **Nobody else sees them:** a second player (or spectator) on the ground, under a pilot: no ring, pip or sight prop anywhere
  in the world. Record: R.
- [ ] H6. Sit still 60 s in the air (AFK). Expect the aircraft to go home and you to deploy as infantry. Record: R.

## I. Bots and low population

No bots by default (since 1 Dec 2026). Only the server adds them: `bot_add` or `bot_quota` (23 Dec 2026).

- [ ] I0. Open the map alone: no bots on either team, and none join. Record: R.

I1-I6: add bots first.

- [ ] I1. Alone on the server: `bot_quota 16`: they stay when players join, fly and man the tubes from the next round start on. `!bots 0` in chat does nothing. Then a server config with `bot_quota_mode normal` + `bot_quota 14`: 14 at the map start. `help bot_quota` / `help bot_quota_mode`: note CS2's defaults. Record: R.
- [ ] I2. With under 4 humans per side, 1 bot pilot flies and 2 bot crews fire for each side within about 30 s. Record: RS4 ("how good the AI pilots and crews feel").
- [ ] I3. Infantry bots fight from the fire steps, stay out of no man's land and the briefing room, and come back if they wander. Record: RS4.
- [ ] I4. **Yielding:** `!air`, die, deploy. Expect a bot's aircraft handed to you (toast "A bot pilot handed his aircraft over to you"). The same with `!mortar` and a bot's seat. Record: R.
- [ ] I5. A frozen bot at a mortar table and a bot pilot: no stuck bot left after `mp_restartgame 1`. Record: RS4.
- [ ] I6. **FPS hitch:** `cl_showfps 1` with 16 bots for 5 minutes. Expect no dip every 0.5 s (tw35: 200 to 71); the perf line's longest gap stays under about 50 ms. Record: R and RS4.
- [ ] I7. Nav area count from the compile (A7). Record: BL and RS4.

## J. Unlock blockers (wood and mine galleries)

- [ ] J1. At round start the planks stand at the woods ladder (north end of the fire trench, `!pos` near y 2790) and in both sap mouths (south end of the support trench, y -2808). You cannot pass. Record: R.
- [ ] J2. After 15 kills or 2 minutes: a blast, the headline "THE WAY TO THE WOOD IS OPEN", the planks gone, and the ladder climbable on both sides. Record: R.
- [ ] J3. After 20 kills or 2.5 minutes: "THE MINES ARE OPEN", the sap planks gone. Record: R.
- [ ] J4. `mp_restartgame 1` after both opened. Expect every blocker back and closed. Record: R.

### The charge (26 Dec 2026: simulated only)

- [ ] J5. Lay it (10 s alone in the enemy's charge room). Everybody in and near the room reads `CHARGE LIT - GET OUT 10` down to 1; hiss faster and faster, flickering light, sparks, shouts. Is 10 s enough to get round a corner? Record: seconds.
- [ ] J6. The blast from the room (dead), from the drive in line with the door (nearly dead), round the corner (a scratch), from the ground above (weak shake, smoke). Does it feel big? Shake, flash, dust, sound, ears: too much / too little for each. Record: R.
- [ ] J7. Thrown by the pressure: nobody stuck in a wall or prop. Record: R, `!pos`.
- [ ] J8. Bots in the room and in its doors when it is lit: do they run out by a door, or only jump at the end? Watch the south door: does one run on the spot at its post? Record: R.
- [ ] J9. Kill feed: an enemy killed = the layer's kill, also when the layer stays inside and dies with him; own man or the layer himself = nobody's. Record: R.
- [ ] J10. The room afterwards: dark, wrecked, smoking; no wreck in the way; the lamps in the drives are back. Next round: all whole. Record: R.
- [ ] J11. The shouts are Valve's lines and were picked by name: any that does not fit 1917? Record: which.

## K. Sap tunnels

- [ ] K1. After J3, walk into each sap. Expect you need to **crouch** at the mouth (the upper benches set 57-62 u head room); the new floor ramp, lintel and ground cap over each mouth show no gap or light leak. Record: R.
- [ ] K2. Without the `--user-h1` opt-in, the bench barricade behind the planks still blocks the way (H1, known). Report if you can crouch-jump through and how. Record: R.
- [ ] K3. With `--user-h1 unlock`, the benches stand until J3 and go with the planks; walk through to the chamber on both sides. Record: R.
- [ ] K4. Galleries are lit, with no black void, no getting stuck and no falling through, the tunnel set in gallery water included (L4). Record: R.

## L. Terrain

- [ ] L1. Walk no man's land and both rears. Expect fresh shell holes, churned mud and puddles, with no seams, spikes or holes at tile edges. Record: R.
- [ ] L1b. Seams (13 Nov): walk the support/comm trenches and the mortar side, and look along the revetment tops from inside the trench and from no man's land. Expect no slot behind the siding top, no see-through cracks, no light leaks. Known: small steps at the six dressing-station niches (user revetments) and one backwards revetment at (-1892, 144). Record: R.
- [ ] L2. **Mud stretch:** look at the steep crater walls (48 faces). Expect the texture is not visibly smeared. Record: R (`!pos` of the worst).
- [ ] L3. **Ruts:** the tank tracks behind the 4 wrecks and the twin lorry ruts along both airfield edges (y about +-1100). Expect them to read at player scale. Record: R.
- [ ] L4. Parked aircraft and props sit on the ground, not floating or sunk. The lightmap over the re-gridded tiles has no blotches. Record: R.
- [ ] L5. **Fog (22 Dec 2026: a low ground mist `tw_mist_low`, no haze on the battlefield):** stand on a fire step and look across: the enemy fire trench (about 3,300 u) reads clearly with no grey over it, and a thin mist lies in the trench floor, the shell holes and the hollows, gone at sandbag height. Too thick or too thin: `ent_fire tw_mist_low SetFogMaxOpacity 0.3 .. 0.7`, then `tools/patch_fog_2.py` GRADIENT and `CONFIG.WEATHER.BAND`. Check the frame rate looking across against before (it was the fog particles that cost frames in tw32; this has none). Record: R.

## M. Rain

- [ ] M1. Console `ent_fire tw_rain FireUser1`. Expect rain over both trench systems. Note the FPS before and after. Record: R (both FPS numbers).
- [ ] M2. Stand by a dressing-station shelter: rain on tin heard only near it. `ent_fire tw_rain FireUser2` stops rain and sound. Record: R.
- [ ] M3. A player who joins while it rains hears the tin loop. Record: R.

## N. Smoke columns

- [ ] N1. Six smoke columns rise from shell holes in no man's land (`tw_crater_smoke_1..6`). Expect them to read as smouldering and cost little FPS. Record: R.

## O. HUD (at 1920 x 1080, 2560 x 1080 or 21:9, and 1440 x 1080 or 4:3)

- [ ] O1. Briefing orders sheet, role banner, status card (under the radar), toast, `!roles` card (right), prompt at the ammo box. None overlaps CS2's chat, kill feed or team counter. Record: R (state + resolution).
- [ ] O2. Plotting board: map, markers on the board, ledger card readable; the status card hidden while it is up. Record: R.
- [ ] O3. Cockpit: five dials whose needles turn, altimeter and compass read-outs legible, rounds counter, bomb lamps. Record: R.
- [ ] O4. Fonts: serif and mono text renders (not a fallback font); long lines wrap inside their boxes. Record: R.
- [x] O5. HUD failsafe (13 Dec): join, and join again mid-round; the orders sheet goes when you move up and never stays. Console: any `[tw] HUD failsafe:` or `[tw] error in deploy` line means a hide or a deploy failed and the failsafe caught it: note which. Record: R + the console lines.

## P. Radar

- [ ] P1. At five places (a fire-trench post, a mortar pit, a dressing station, the woods ladder, the sap mouth) type `!pos`. Expect the dot in the grid square the line names. Record: R (the line + where the dot was).

## Q. Sounds and loops

- [ ] Q1. Officer's whistle about 1.5 s after round start, heard at full level everywhere. Record: R.
- [ ] Q2. Mortar launch, falling whistle and impact: levels against stock rifles; 3D position right. Since 17 Nov the launch and impact layer real HE / C4 / thunder recordings: do they carry weight now, and is the impact's 4 s roll too long when several land together? Record: R.
- [ ] Q3. Aircraft engine loop: no click at the seam (4 s loop since 17 Nov: a real piston engine; does it still sound cartoony? too muffled up close?). It stops cleanly when the flight ends. Guns sound every second round. Record: R.
- [ ] Q4. Soundscape: wind, distant drumfire, guns, MG, whistles, passing aircraft. Expect seamless loops, not too busy. Record: R.

## R. Loading screen

- [ ] R1. Loading `mg_trenchwarfare` shows the three map slides and the map icon (not stock). Record: R.

## S. Giant first-person weapons (with every uniform)

- [ ] S1. With uniforms on (default), check each of the four: T `tw_de_a`, `tw_de_b`, CT `tw_gb_a`, `tw_gb_b` (picked by player slot; spectate bots in first person to see the ones you are not wearing). Expect normal-size weapons. Record: R (which uniform fails).
- [ ] S2. `!uniform` off and on again in the briefing room, then as a pilot and back. Expect no giant weapon and no model change mid-field. Record: R.

## T. Model swaps

- [ ] T1. The Canon de 75 replaces the old 75 mm gun at (-2660, 900): it stands on its wheels and trail, faces as before, is solid and lit right, and has no LOD pop at range. Record: R.
- [ ] T2. LOD switches on the A7V, howitzer, SPAD and Dr.I (static and flying): no visible jump. Record: R.

## U. Workshop upload (after [WORKSHOP.md](WORKSHOP.md)'s pre-upload checklist)

- [ ] U1. Upload from the game addon. Expect the item to install on a clean client and the map to load with `host_workshop_map <id>` on a dedicated server. Record: R and [WORKSHOP.md](WORKSHOP.md).
- [ ] U2. On the dedicated server: the `[tw] perf:` line with 10+ humans. Record: R.

## V. Short front (18 Nov 2026: 5 bays, 2 mortar pits a side, woods and galleries moved in)

- [ ] V1. Walk each trench end to end: 5 bays, one communication trench, 2 dressing stations a side (y -576 / 288), no gaps or
  blocked corners (the checker passes; it uses a 16-u grid). Record: R (`!pos` of anything wrong).
- [ ] V2. Woods: ladder out of the north end of the fire trench (y ~990), the fenced track and clearing; your own wire, trees and
  ladder volumes are where you left them relative to the wood (moved 1,920 u south and onto the new ground). Record: R.
- [ ] V3. Galleries: both saps at the south end of the support trench (crouched entry, as before), landings, galleries, chamber; your
  sap benches and clips moved with them. Record: R.
- [ ] V4. Mortars: 2 pits a side; the plotting board shows the new map (scale 3600 u from the centre), pits on the printed rings,
  firing hits where plotted. Radar dot matches where you stand. Record: R.
- [ ] V5. Pilots: take-off lanes clear (no trees under them now), bombing runs by bots happen (fixed 18 Nov). Record: R.
- [ ] V6. Frame rate and feel at 32 players: the fight should feel denser than before. Record: R.

## W. Round 2 (18 Nov 2026)

- [ ] W1. Fog: a ground mist you can see, the far fire trench still readable; pilots see over it. Record: R.
- [ ] W2. Soundscapes: in the wood (wind in the trees, crows, the front far off) and in the galleries (drips, creaking timber, the
  barrage through the earth); the front has far artillery and closer shellfire. Record: R.
- [ ] W3. Terrain: no square patches in the shading over no man's land and the craters. Record: R (`!pos`).
- [ ] W4. Galleries: walk every passage standing; no timber set across a junction or in the walkway. Record: R.
- [ ] W5. Mortar pits: two courses of bags, sitting on each other and on the ground (no gaps); a crew is covered crouched, visible standing. Record: R.
- [ ] W6. Trench signs are solid; petrol cans stand outside the hangar wall. Forest: no tree changing detail as you move. Record: R.
- [ ] W7. Flight: dials only (no wood). All HUD text reads cleanly (roles RIFLEMAN / MORTAR CREW / PILOT, [KEY] prompts). Record: R.
- [ ] W8. Frame rate looking across no man's land and into the wood, against before. Record: R.

## X. Final touches (1 Dec 2026)

- [ ] X1. Ground: no squares anywhere over no man's land, the parapets, the rear or round the pits (`!pos` of any). Record: R.
- [ ] X2. Mortar dugouts: plank lining and bank all round, no way out to be seen, bushes over the rear lip; you can see and shoot over the
  front bags standing; crews cannot climb the lining; nothing blocks the walk tube - table - ammo box. Record: R.
- [ ] X3. Fog: superseded by L5 (22 Dec 2026).
- [ ] X4. No man's land: full and broken; nothing floats; lanes of fire still open. Record: R.
- [ ] X5. Sandbags and trench props: none hanging or buried (`!pos`). Record: R.
- [x] X8. Start cameras: team select in the mine chamber (Germans left, British right, feet on the floor, lanterns lit, nobody standing in a prop);
  team intros and end of match inside the hangars with the aircraft behind, feet on the grass. Record: R (too dark / bright, anything floating).
- [x] X9. A round lasts 8 minutes and the next one starts; the wood opens by 2 minutes, the mines by 4. Record: R.
- [x] X7. First-person sleeves, both sides, every uniform: no pink at either cuff, no gap between sleeve and glove. Record: R.
- [x] X10. Dressing stations, all four: no flicker on the walls, no gap round the mouth or at the floor, back planks closed. Record: R.
- [x] X11. Both Mark IV wrecks from the trenches and all round: nothing seen through. Record: R + `!pos`.
- [x] X12. Out of both mines: no sky or missing wall beside the timber at the mouth. Record: R.
- [x] X13. Rain: `ent_fire tw_rain FireUser1` (sv_cheats 1). Streaks and splashes where you stand, none in a dugout, the mines or the
  briefing room; heard outside, hardly in the mines; `ent_fire tw_rain FireUser2` stops both. Too much / too little; frame rate on / off. Record: R.
- [x] X14. Rain by itself: about every other round, 2-4 minutes, gone at the next round start. Record: R.
- [ ] X15. Woods: walk toward and away from the bushes: they keep their shape (no swap to a plainer bush). Frame rate in the woods against before. Record: R.
- [ ] X16. Scoped rifles, both sides: the eyepiece ring is solid from the player's view; the Lee-Enfield's wrist sits in the right hand and the fore-end on the left (also while reloading and working the bolt). Record: R.
- [ ] X17. Team intros: hangar planes without pilots, noses toward the camera, propellers on the noses, nobody standing in a wing. Record: R.
- [ ] X18. Night: the map reads as night under the sky (darker, cooler), enemies still visible across no man's land, lamps in trenches and galleries stand out; no man's land darker brown than the trenches' parapets. Record: R (too dark / bright).
- [ ] X19. Dressing stations from low down at the mouth (crouch, look up): no light lines or gaps in the iron. Loading screen credit reads "Created by skink52 for Slime servers". Record: R.
- [ ] X20. Signs: none stands in a revetment, a plane or another prop; each is still at its wall, out of the walkway. Record: R.
- [ ] X21. Mines: no faceted walls or floors; mud and stains read (darker low on the walls, darker round the water); the water lies flat in the galleries and cross passages; walk the gallery at y -1352 x 850-1100 standing (the old invisible ceiling). Record: R.
- [ ] X6. Frame rate looking across no man's land, against before. Record: R.

## Y. Front score, star shells, barrage, spotting, screens (10 Dec 2026)

- [x] Y1. Tally under CS2's team counter: GERMANS n - n BRITISH and "First to N" under it; it hides while a headline plate is up and comes
  back after. Every enemy kill adds 1 to your side. Record: R + a screenshot if it overlaps anything.
- [x] Y2. Raid: get into the enemy fire or support trench and stay there: a toast "Behind the ... wire", then your side gains 1 every 4 s
  while you live; the defenders see "Enemy raider in our trench" and the red line "ENEMY IN OUR TRENCH: n" on their tally. Killing a raider
  gives "Raider stopped +2". Record: R.
- [x] Y3. Round end: a side reaching the limit (or ahead when the clock runs out) ends the round at once: plate "THE GERMANS TAKE THE FRONT"
  (limit) / "... HOLD THE FRONT" (clock) / "STALEMATE", CS2's own round-win panel for that side, the team score at the top goes up by 1,
  a chat line with the round's best rifleman / mortar / pilot / raider, and the next round starts about 7 s later.
  Console: `[tw] round over: ...`. If instead the round runs on: `[tw] TerminateRound failed` / `no new round` lines. Record: R + console lines.
  Quick test: `mp_roundtime 1` (sv_cheats 1) for a clock end.
- [x] Y4. Aircraft: shooting down a pilot gives "Aircraft down +3". Record: R.
- [x] Y5. Star shells: every 16-38 s one climbs from a fire trench, bursts into a white light over no man's land, drifts and sinks for about
  11 s and fades; ground, wire and anyone out there lit from above, with moving shadows; a smoke trail behind it. Never more than two at once.
  Record: R (too bright / dark: tell us; brightness is the rigs' 60000 lumens). FPS while one burns, against before.
- [x] Y11. Star shell sound (after the evening deploy): a dull pop and a fizzing whoosh from the trench it is fired from, then a hiss with
  crackles from the star overhead that moves with it and dies away as it burns out; nothing left hissing after it is gone. Record: R, too
  loud / quiet, heard from how far.
- [x] Y6. Star shell over a raid: a raider in a trench brings one up over that trench within a few seconds. Record: R.
- [x] Y8. Spike: as a rifleman at an enemy mortar tube, hold E: "Spiking the mortar n %", after 3 s "Mortar spiked +5" and a chat line;
  that crew sees "Our mortar is spiked", the tube prompt and the plotting board say TUBE SPIKED with a countdown, SPACE / E do not fire
  for 45 s. Record: R.
- [x] Y7. Console after a few rounds: no `outside of cell bounds` about `tw_flare_N`, no `[tw] error`. Record: R.
- [x] Y9. Barrage (script only): let one side fall 30+ points behind (or set it with `mp_roundtime` and a lopsided bot fight) after the
  first minute. The trailing side sees "OUR GUNS OPEN ON THE ... WIRE", the other "BARRAGE INCOMING"; 7 s later 16 shells walk along the
  leading side's fire trench over 12 s (whistles, bursts, shakes), a star shell over it; nobody on the trailing side is hurt by them and
  nobody gets a kill or a point for them. Tally line: "BARRAGE ON OUR TRENCH" (red) / "Our guns are firing". Record: R, deaths in the trench
  (too many / too few), FPS during it.
- [x] Y10. Push: when the barrage lifts, the officer's whistle and "OVER THE TOP" for the trailing side (nothing on screen for the other:
  skink52 had "STAND TO" and its countdown removed, 11 Dec); for 35 s a raid scores 2 every 4 s (tally "OVER THE TOP: raids score
  double n s"); that side's bots may run into no man's
  land instead of being sent back to a post. At most two barrages a side a round, 150 s apart, none in the last 45 s. Record: R.
- [ ] Y12. Woods-run screens (chain stage 8w_screens): on each side's run from the fire trench exit to the wood, on the enemy side of
  the path: a ragged hessian screen section on pickets a few metres from the exit, one more nearer the wood, a stump / limber wheel /
  planks between. Nothing floating or sunk past the pickets, none on the path or blocking the exit; gaps remain to shoot through. From the
  enemy's run and the far edge of the clearing, about half the lines onto the run that were open are now hidden (check_play: 21-33 % of
  lines clear before, 8-18 % after). Too much or too little: say which side and where.
  Record: R + a screenshot of each side, any piece to move (they are entities: say which, in tw_screens).
- [ ] Y13. Air spotting: as a pilot, fly low over enemies in no man's land: toast "Spotted n for the mortars". A mortar crewman on your
  side gets "Aircraft reports men near grid X" and red diamonds on the plotting sight where they are (gone after about 12 s or when the
  man dies); a mortar kill on a spotted man gives the pilot "Your spotting: the mortars got him +1". AI mortar crews shell spotted men
  more tightly. Record: R, whether the diamonds sit on the men (offsets), too many toasts.
- [ ] Y14. Gas shells (79_gas, chain stage 8g_gas): only after two mortar kills in this life (card: "Gas 0/2", "1/2", "Gas ready") and 75 s into a round the ammo box prompt reads "E  Take round     R  Take gas";
  a new life starts at 0/2 again. An enemy who sabotages the tube takes the gas round with it. The sight says "LOADED: GAS".
  At the burst: a small pop of earth (no flash or shake), the gas rattle and gong (tw.gas_alarm), a low yellow-green cloud that spreads to
  about 300 u, creeps with the wind for 22 s and fills the trench under it. Inside it, the
  screen hazes yellow-green (tw_gas) and they lose 8 hp a second; out of it the haze fades and the damage stops. Own side unhurt. Next gas
  bomb 120 s later (the sight shows "GAS 87s"). AI crews fire theirs at groups. Record: R, how the cloud looks (too thin, too thick, too
  bright at night), whether it sinks into the trench or floats, FPS inside it, whether R also reloads the rifle in a bad way.
- [x] Y19. Roots and small props (16 Dec 2026, step 27). **Fallen trees:** from the trench and from no man's land, nothing hangs in the
  air round a root plate: every root runs out of the plate or out of another root; the plate has a snapped taproot in the middle and
  lumps of earth on its face. **Stumps and trees:** the foot spreads into low flat roots that sink into the ground a body-width out; none
  stands up as a horn. **Small props** in the trench bays and at the posts: the tins (labels, an open one), the hurricane lanterns, the
  box periscopes on the parapet, the loose sandbags with empty sacks, the shell piles (battens, wicker basket) and the casings look as in
  `out/step27/models_before_after.png`; nothing floats or sinks more than before (lanterns hang from the frames as before). Record:
  R + `!pos` and the model name of anything odd.
- [x] Y18. Mud, trees, grass (15 Dec 2026; skink52's visual list). **Mud:** the battlefield mud is brown (not grey) and matt: a soft
  sheen at most, no mirror-like glare from star shells or the moon; puddles and the trench pools still read wet. The revetment earth
  lips, the shelter and the fallen trees' root plates are the same brown. Grass on the trodden edges is unchanged. **Trees:** the tops of
  the shattered trees and stumps are torn trunk walls (bark outside, pale wood inside, one or two long slivers, a few peeled out), not a
  cone of spikes; broken branches end in a torn face with a sliver or two along them. The roots spread over the ground as half-buried
  humps that dive under; none sticks up as a peg. **Fallen trees:** the root end is a ragged disc of earth on edge with roots over its
  face and through its rim, fine roots hanging off it; the snapped end is torn staves round a raw face. **Grass / weeds / leaves:**
  walk no man's land, the pit banks and the rears: no card hangs in the air over a slope, a shell-hole lip or a pit edge (they now lie
  tilted with the ground), and none sits on a spike of ground. Check FPS across no man's land against before (the trees have more
  triangles but LODs at 120 / 240). Your 11 Dec fences and clip brushes near (-430, 1610) and (350, 1526) are still there after the
  full compile (they are prop_dynamic on static models; a full compile might drop them). Record: R + `!pos` of any floating card or
  odd tree (model name if you can).
- [x] Y17. Dawn / dusk, dressing, sweeps (11 Dec evening). Console at each round start: "[tw] weather: night | dawn (a .. b s) | dusk".
  Dawn: a thick pale mist on the wire at the start that thins over ~3 min to a light haze; no star shells and no gun flashes all round.
  Dusk: a clear, warm-tinted start, the night mist closing in over ~3 min, then star shells and distant gun flashes. Night: as before.
  Distant gun flashes (dark rounds only): orange blooms low on the horizon far behind each side, in ripples of 2-5 every 7-18 s,
  then a quiet rumble about a second later; never seen at dawn. Woven revetments (wattle with stakes; hurdle panels with a twisted
  top binding) along about a third of the plank-lined trench, in runs; nothing poking through the trench wall or the floor. A telegraph
  line behind each support trench, wires sagging pole to pole and meeting the insulators (no gap, no wire through the ground).
  Scorched shell holes (dark burnt floor, thrown earth) in the bigger dry craters, lying flat on the ground (no flicker, no floating
  edge). Floating wire / cheval pieces in no man's land and the buried log now sit on the ground. Helmets and the ladder have LODs
  (no visible pop). The parked Fokker's cowling no longer flickers (its fix had been undone by the 11:18 deploy and is redone).
  After a mortar-crew death, type !crewlog and screenshot it; type !pos at a few places and compare with the radar dot.
  Record: R, which weather each round got, how the mist / flashes look (too bright, too dim), FPS at dawn, anything floating.
- [x] Y16. Model fixes (11 Dec): the Fokker's cowling behind the propeller no longer flickers black / red at any distance (it is red;
  its inside dark), nor any other SPAD / Dr.I panel, flying or parked, nor the tanks, guns, howitzer, mortars, stretcher,
  field telephone, petrol can or helmets. After the next compile: the A7V roof (seen from an aircraft) is one steady plate, the
  airfield sign's lettering does not flicker against its boards. Sandbag walls (128, low, low_128, a / b / c): no bag sticking
  out past the row under it at either end, nothing floating where a wall ends at a gap or a corner, and no invisible collision past the
  bags. Record: R + screenshot of anything still wrong (model name).
- [x] Y15. HUD layout copies (tw_hud2..12, chain stage 8h_hud): on a full server (20+ humans), nobody's HUD stops updating or goes blank,
  and no "PackEntity" / overflow crash. Reconnect mid-round and change team: the HUD comes back whole (score, info card, prompts) within a
  second of spawning. Console: no "[tw] HUD byte budget" line in a normal round (it means sends were held). Record: R, player count, any
  player with a stuck or empty HUD (their slot).

## Z. The overhaul (22 Dec 2026, docs/OVERHAUL_WARFARE.md; every item is only simulated so far)

- [ ] Z1. South end: from the last bay's fire step and from the air, the trench line runs on south. No hole, no floating edge, no wall of nothing. You cannot walk into it (clip at the end wall). Record: R, `!pos`.
- [ ] Z2. Mud: banked against wall feet, stumps and crates, the same brown as the floor in moonlight and under a star shell; no open strip ends, no flicker where it meets the ground. Record: R, `!pos`.
- [ ] Z3. Props: brown wood, no green posts; wire, crates and tins stay visible at any distance (they used to vanish at 2,000-3,000 u). FPS from the fire step, before and after. Record: R, both numbers.
- [ ] Z4. Briefing room: timber walls and posts, the banner readable, no mist indoors, all 64 spawns free. Record: R.
- [ ] Z5. Bays: grenade boxes sit IN the parapet boards (not on them, not turned sideways), open side to you; crates, tins, bag piles stand on the floor at the rear wall; walking and bots never catch on them. Record: R, `!pos`.
- [ ] Z6. Wrecks: four Mark IV, none floating, each at the end of its own track ruts; you can walk round each. No pallets at the aerodromes, no brass in the mortar pits, lamps in the dressing stations. The German aerodrome board reads JAGD-STAFFEL. Record: R.
- [ ] Z7. The track from the last ladder toward the wood: bags, planks, a log beside the run, never on it; bots still run it. Record: R.
- [ ] Z8. New soldiers (once the script uses them): each stands, runs, crouches, dies right; nobody invisible or ERROR. Record: R per model.
- [ ] Z9. A Hammer edit on something new (move a bench of the briefing room, a crate in a bay), save, and the next chain keeps it. Not tried with Hammer itself yet. Record: R.
- [ ] Z10. Deploying together: eight or more a side die and come back at once; nobody stands inside another man, nobody is stuck, nobody lands in a wall or on the parapet. Bots walk off within seconds. No "server stuck on object" with `developer 1`. Record: R.
- [ ] Z11. October: trees and bushes brown and thin, near and in the skybox; no green wood behind the trenches (two trees skink52 placed stay green). Record: R.
- [ ] Z12. Night: dark enough that a star shell matters, a man at 600 u still seen when one is up. Record: R.
- [ ] Z13. HUD lettering: every sheet, banner, tally and prompt readable at 1080p, nothing cut off, nothing stays. Record: R.
- [ ] Z14. Streak rifles, once per side (23 Dec 2026: each is a class the other side buys in normal CS2, so the first question is whether the game hands it over). Third kill: the T holds the Mondragon, the CT the
  Winchester, not a stock SCAR-20 / G3SG1, no skin on it. Nobody is left with only a pistol. A console line `got no rifle, his side's one instead` = the game or a plugin refused it or took it away within half a second: send it. Record: R.
- [ ] Z15. The hands on both: first shot, first reload with rounds left, reload from empty, inspect. Mondragon: the bolt slides at each shot, the magazine is taken from below. Winchester: the left hand holds the small side handle at
  the front left when it pulls and when it slaps it down. Record: R, a screenshot at 0.6 s of the reload.
- [ ] Z16. Zoom: two steps on both, the gun hidden while zoomed. SHIFT+E while zoomed in: the other rifle comes up unzoomed, the view is normal, the scope is not left on the screen. Record: R.
- [ ] Z17. Bots with a streak rifle on each side fire and reload it. Drop the rifle (G), take the enemy's streak rifle, get three kills: you hold your own side's, one rifle only. Record: R.
- [ ] Z18. Mortars, both tubes of each side: the British stands as a 6-inch Newton, the German as the new Minenwerfer, no ERROR, no old 58 mm. Fire each: the barrel moves back and returns, the smoke puff and the sound come from the mouth
  of the barrel, not from the middle of the pit. Record: R, a screenshot at the shot.
- [ ] Z19. Walking in the pits: stand up, crouch and jump against the Newton's bed, its two guys and its hand wheels, and against both ammunition piles: no man stands inside a part, nobody gets stuck. Both crew seats, the table and the
  tube are reached. The single rounds beside the piles are not solid: walk through them. Record: R, `!pos`.
- [ ] Z20. The three single rounds beside each pile (wanted, skink52, 23 Dec 2026): on the ground, none in the way of a seat.
- [ ] Z21. Duckboards in the pits: none runs into the gun's bed or the ammunition; no gap that looks wrong beside the moved ones. Record: R, `!pos`.
- [ ] Z22. The two wrecked field guns, west (-904, -279) and east (1080, 811): both wheels and the trail touch the ground, nothing hovers, and their places are right; you can walk round each. Record: R, `!pos`.
- [ ] Z23. Levels of detail: walk away from a mortar, a pile and a field gun to about 650, 1,600 and 3,500 u: no visible jump, no missing part, no colour change. Record: R, model and distance.
- [ ] Z24. The Minenwerfer's size beside a soldier: 1.8 times life size now, 1.3 is the alternative. Record: keep / smaller.

## Results

One row per failed or noted item. Answered rows stay, so a problem that comes back can be checked against them.

| Item | Date | Map CRC32 | Result | Console lines / `!pos` / note |
|---|---|---|---|---|
| X7-X14, Y1-Y11, Y15-Y19, O5 | 20 Dec 2026 | | Passed (skink52) | Y18: looks better. Y17 passed except `!crewlog`, not tried yet. |
| Y12 | 20 Dec 2026 | | Open | Not checked in a live game yet. |
| Y13 | 20 Dec 2026 | | Open, partly seen | The spotter popup shows; the rest not checked in a live game yet. |
| Y14 | 20 Dec 2026 | | Open | Gas not seen in game yet; waiting on server tests. |
