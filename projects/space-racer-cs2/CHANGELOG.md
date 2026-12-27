# Space Racer changelog

## v0.8.4 (27 Dec 2026; all three titles; simulated, not seen in game)

- When everybody has left a race the chat says "nobody finished". It named the one who had stepped out with `!spec` as the winner; the results board gave him a place too.

## v0.8.3 (27 Dec 2026; all three titles; simulated, not installed yet)

- **No more false lap records.** Whoever finished a lap, reversed over the line and drove over it again had a "lap" of 3 to 11 seconds, in the chat, on the HUD and for good in the server's statistics. The lap that is taken back now takes its times with it. Test: `node test/lap_test.cjs`.
- **The HUD holds a full server for hours.** CS2 keeps every class a player's HUD ever had until the map changes (measured: 98,304 bytes a layout entity, then the server crashes). A minimap dot's place is a coarse and a fine class now, its colour a third: 23 entries a dot
  instead of 96, the same picture. Layout, styles and script belong together: `tools/hud.py`, `30_hud.js`. (0.7.4, on the Workshop, has one layout entity and passes the limit within minutes with 64 players.)
- Who withdraws wins nothing: alone on the server, `!spec` at the start used to win the race and its credits.
- Messages, kills and results never go to somebody who took over a slot in the meantime.
- The map's settings are sent again 2 s after the start and at every round, so a server's mode cfg that runs later does not undo them. `mp_force_assign_teams` is gone (a dedicated server refuses it; the script puts people on teams itself).

- **A bot that is renamed during a race stays in it** (a server plugin may do that). 0.8.1 took him for a new one: car gone, a fresh start. Somebody else in the slot is known by his controller now, for bots as for people.
  Simulated: 20 bots renamed while racing, 20 thrown out before, none now (`node test/mock_cs2.mjs 6 20 200 held,seed=3,renamebots`).

## v0.8.1: rows that stayed empty (27 Dec 2026; all three titles; seen in CS2 with 8 bots, not on the Workshop)

- **Measured in CS2** (quiet PC, paused, waiting screen, 15 windows of 4 s each): 0.7.7 with 22 copies 3.31 ms a frame, with one 3.32; 0.8.1 with 12 copies 3.07, with one 3.33; no HUD about 2.0. The copies cost nothing worth naming there. The 11 against 6 ms under 0.8.0 were most likely other jobs on the PC. Not measured during a race.

- **A watcher could be without lap, field size, team score and best lap for up to minutes** (since the budget of HUD changes a tick exists): when the tick's budget cut the emptying of the race rows short and the race HUD came back on the next
  tick, rows that were already empty counted as drawn. What they were drawn from is forgotten first now; the results board had the same gap. Found by a review; test: `node ../../create/test/hudcut.mjs .` (0.8.0: two watchers 150 s without lap; 0.8.1: none).
- **A name full of ß** became twice as long in capitals and pushed `M1/M2 NEXT  E ARENA` off the line of whoever watched that player. Names are made large first, then cut (`capName`); a letter of two parts (an emoji) is never cut through.
- `tools/hud.py` stops the build when the script could name more than 1,000 classes or panels (CS2 has room for about 1,024 of each; Space Racer can reach 951 classes, 251 panels).

## v0.8.0: a lighter HUD (27 Dec 2026; all three titles; simulated and drawn by `preview/hud_render.py`, not seen in CS2, not on the Workshop)

- **Why:** with the 22 HUD copies of 0.7.6 a frame took about 11 ms in CS2, with one about 6 (a noisy look on 27 Dec). Every client held 31,800 panels, laid out 31,700 of them and ran 200 endless animations in copies nobody saw.
- **Now 320 panels a copy (1,447 before) and 12 copies: 3,800 on a client.** A copy that serves somebody else lays out 3 panels and runs no animation: the HUD's root and each screen part are `visibility: collapse` until their state
  is on (they were only transparent), and each animation hangs on a state class.
- **Same look.** Static texts, the stats on the cards and the coloured tabs in the lists are single pictures; texts known ahead (track names, places 1 to 64, abilities, votes, warnings) are one picture each; the four lines with names and
  numbers in them have 10 to 22 cells, each a letter or a known piece of text. Pictures and pieces come from the tables and the messages in `src/` (`tools/hud.py`, LINES and PHRASES), so a new message needs no list.
  `data/hud_lines.json` and `tools/hud_lines_pick.py` are not used any more. (They had given Depth Racer Neon Racer's lines.)
- **Fewer bytes a player:** 8.5 KB on the fullest copy with 64 players for an hour (9.5 with Chinese names), 6 on a copy, nothing left out (0.7.7: 11.5 KB with 3 on a copy). The standings are emptied while the results cover them, a row's own colour is not
  sent, names count as the bytes they are.
- Minimap: 12 dots for the 12 nearest cars (32 panels before, never more than 12 shown); a car keeps its dot while it is near.
- Tests: `node test/hud_text_test.mjs` (every text fits its row, with the longest names), `node ../../create/test/hud64.mjs . seconds=3600`, `node ../../create/test/hudstuck.mjs suite=test/hudstuck.json`.

## v0.7.7 (27 Dec 2026; simulated, not on the Workshop yet)

- A script reload empties the HUD layouts first (they still held what the old script had sent).

## v0.7.6: 64 players (27 Dec 2026; all three titles; simulated, not on the Workshop yet)

- **The HUD holds for 64 connected players.** The map had one HUD entity: with 64 people 17.6 million HUD writes were left out in 100 s. Now it carries 22 copies (`spr_hud2` .. `spr_hud22`), a slot keeps its copy
  (slot % 22): nothing left out in 10 minutes, 11.5 KB on the fullest. In with `python D:/work/hudfix/hud64.py go mg_space_racer` (script, copies, entities-only compile). A map with one entity works as before.
- Not measured in CS2: what 22 copies (32,000 panels, nearly all hidden) cost a client. IRONFRAME has 24 copies with 46,000.
- Test: `node ../../create/test/hud64.mjs .`

## v0.7.5: a changed name, late respawns (27 Dec 2026; all three titles; simulated, not on the Workshop yet)

- **A player who changes his name stays in the race**, under the new name. The slot counts as somebody else's only with another controller (for bots the name still decides).
- **Late respawns no longer end the kills during a race for the whole map.** The script sends `mp_respawnwavetime_t 0` and `_ct 0` itself (a server's common.cfg may set waves of 10 s); a missing respawn counts after 25 s
  instead of 8, and any later respawn or a new round takes it back.
- Tests: `node test/mock_cs2.mjs 12 12 240 held,seed=7,wave` (also `late`, `stall=100`, `rename`).

## The HUD of a watched player (26 Dec 2026; all three titles)

**HUD of a watched player (26 Dec 2026; simulated, on the Workshop since 26 Dec, not checked in the game).** With `observable 1` the panels of a player somebody watched stayed on that somebody's screen until he joined again
(seen on mg_monsoon with two players). Cure in the script: `src/cs2/25_hudguard.js` (a copy of `create/hudguard.js`), switch `CONFIG.HUD_GUARD`. The generator (`tools/vmap.py`) sets `observable 0`
for the next map compile: the script draws a watcher's race HUD itself. Test: `node ../../create/test/hudstuck.mjs suite=test/hudstuck.json`.

## v0.7.4: the server alone sets car colours; ! commands only (14 Dec 2026; all three titles)

- **Server hooks guide and shop pictures** (skink52): docs/SERVER_HOOKS.md gives a plugin author every hook with C# code (listen to
  the map, send inputs, full update, round start, shop sale / equip / refund, a live try-on preview). tools/shop_pictures.py renders
  every car in every colour per title (shop cards, single cars, a sheet, colours.json); previews in preview/shop_colours_*.png.
  The per-map cfg stubs were deleted from the three game folders before upload (backups in cs2port/map_backups).
- **Colours locked = the shop decides** (skink52): once a plugin sends `colour_lock`, `!shade` / `!color` / `!colour` change nothing on the map. They
  say `CAR COLOURS ARE IN THE SERVER SHOP` and send `echo sprcolour <slot> shop` (a plugin may open its colour menu). The map no longer sends
  `wear` or `locked`; `hello` says protocol 2. Without a plugin `!shade` is free, as before.
- **Reference plugin 1.1.0** (`server/RacerColours`): a v0.7.3 map's `wear` line is answered with the full update (the map's pick is undone),
  `shop` and `locked` get a chat line pointing at the `!shop`. Not built here (no .NET SDK on the PC); the zip in `share` is still 1.0.0.
- **Loading screens:** `!SHADE` gone (`!TILT` in its place), the heading is `CHAT` (was `CHAT (! OR /)`). `tools/deploy_hud.sh` copies and
  compiles changed loading screens too.
- **! only:** the chat hook no longer reads `/car` as `!car` (a CounterStrikeSharp server hides `/` lines); docs say `!` only.
- Mock: the pretend shop equips colours itself and every human types `!shade` (`node test/mock_cs2.mjs 24 20 400 churn,held,shop,seed=5`):
  2 203 `shop` lines, 1 510 equips, 0 cars in a colour the shop didn't set. Deployed (script, HUD, loading screens) to the three local addons.
  Workshop updates still to do. Not seen in game.

## v0.7.3: car colours a server's shop can unlock (1 Dec 2026; all three titles)

- **Colours behind a shop** (skink52): a server plugin can lock the ten paid `!shade` colours and say who owns and wears which
  (`src/cs2/45_colours.js`; contract, shop ids and what the owner implements: [docs/SHOP_COLOURS.md](docs/SHOP_COLOURS.md); reference
  plugin: `server/RacerColours/`). `RunScriptInput colour_lock / colour_reset / colour_own_<id> / colour_wear_<id>` on `spr_script`,
  `echo sprcolour ...` back. The plugin stores by SteamID, so colours carry across maps. Free for everyone without a plugin: the only
  difference then is one `echo sprcolour -1 hello ...` console line at load (seeded trace against the live script, all three titles).
- A colour is now remembered per side (`pe.shades.t / .ct`); without a lock a pick still sets both, as before.
- `VERSION` says 0.7.3 (the 0.7.2 build still said 0.7.1).
- Mock: `shop` option (a pretend plugin; `node test/mock_cs2.mjs 24 20 400 churn,held,shop,seed=5`, also with `silent`): no car ever
  wears a colour its driver doesn't own. Script-only change: no model or Hammer build. Local dedicated server, 1 Dec: release script + plugin load and lock on all
  three maps; bot-as-player copies passed want / own / wear / take / carry / reload. Not yet with real players or the Workshop builds.

## v0.7.2: smaller HUD class state (24 Nov 2026; all three titles)

- **Whole-line pictures:** a line whose text is known ahead (the car line, ability names, centre messages, FINAL LAP, track
  names...) is one picture on the row panel (class `i<k>`) instead of one glyph class per letter. Chosen per title from mock
  runs (`node test/mock_cs2.mjs ... strings` -> build/hud_lines_seen.json -> `python -I tools/hud_lines_pick.py` -> data/hud_lines.json,
  at most 250 a title: each is a class name), rendered by tools/hud.py from the same glyphs. tools/deploy_hud.sh copies them.
- **Fewer effect classes:** no pop on new messages or the position, no pulse on the ready ability or the voted track (blink stays on
  warnings). **Minimap:** the 12 nearest other cars only.
- Mock at 12 humans: 2 140 -> 1 924 classes on at once (busiest player 219 -> 190). The "car picker covered the results board 0.1 s"
  note with seed 4 is in the original script too.

- **Class cap:** the script keeps every player's classes switched on under `CONFIG.HUD_CLASS_CAP` (3000, provisional) together,
  each player with a HUD getting an equal share; near it the other cars' minimap dots go first (back under 60 %), screen states
  always go out, anything else waits. Mock: 3 012 at 64 humans (was 22 995), 2 140 at 12 (under the cap).

- **The live JB box crashed twice on mg_space_racer** (20 + 24 Nov) when CS2's network serializer overflowed the custom HUD's
  class state (`CCSCustomHudLayout.m_vecClassNames`, fatal `PackEntity`), at a race's results. Classes switched on stay
  networked even on hidden panels, and the HUD left many on: now the lobby text is emptied during the race, the race
  readouts, bars, minimap dots and results board in the lobby, the vote box when it closes, the results board when the next
  race starts, and a hidden minimap dot drops all its classes. A car dot now carries two classes, not four (any `x<n>` shows it,
  its colour rides on the y class: `y<n>O / T / C`, tools/hud.py).
- Mock (`node test/mock_cs2.mjs <humans> 0 100 held,silent,seed=3`, new `hud active` line): classes on at once, all players,
  3 617 -> 2 140 at 12 humans, 22 995 -> 11 748 at 64. CS2's real limit is not known yet (local probes: projects/ironframe-cs2/docs/SERVER_READY.md F4).
- Deployed: script + HUD styles of mg_space_racer, mg_neon_racer, mg_depth_racer (`SPR_THEME=<title> sh tools/deploy_hud.sh`, compiled;
  backups in backups/). No Hammer build needed. Workshop updates of all three still to do. Not seen in game.

## v0.7.1: server stats reach a plugin on Workshop maps (8 Nov 2026)

- **Stats go out as `echo mgstat ...`** (all three games). A dedicated server drops any command a Workshop map's script
  sends that is not on Valve's allow list (`DISALLOWED WORKSHOP COMMANDS: mgstat` in its console), so the stats only
  reached a plugin on maps not loaded from the Workshop, or on a server started with `-disable_workshop_command_filtering`.
  `echo` is on the list, and SlimeMG reads echo lines that start `mgstat ` (it still takes the plain command). The
  arguments are unchanged: `mgstat <slot> <stat> [n]` / `mgstat <slot> time <track> <ms>`. Without a plugin (and stats
  switched on) the only effect is the echo line in the server console. The mock now requires the `echo ` prefix
  (`node test/mock_cs2.mjs 20 44 400 churn,held,statsinput`: 0 off-contract commands; the v0.7.0 script fails it).
  Needs a Hammer rebuild and Workshop update of mg_space_racer, mg_neon_racer and mg_depth_racer.

## v0.7.0: a move set per title, the cars retuned, cars sit on the road (4 Nov 2026)

- **Each title has its own four E moves** (`ABILITY_SETS` in `src/core/00_defs.js`, picked by `GAME_THEME`, which
  `tools/build.mjs` now writes into the core for both the CS2 script and the Node test module). The cars themselves
  are the same in all three games; the E move and one title rule change. Space Racer keeps Seeker Bolt / Shockwave /
  Nova Burn / Aegis. Numbers in docs/DESIGN.md (E abilities).
  - **Neon Racer**: HORNET **Light Trail** (a hard wall of light behind the car for 2 s, +6% speed while laying it;
    crossing it bounces like a rail hit), METEOR **EMP** (every enemy within 360 units loses 35 charge, its boost
    stops and it is fried for 0.8 s), COMET **Overclock** (3 s of free, stronger boost; pads kick 1.5x), BASTION
    **Firewall** (a wall across a lane and a bit behind the car for 2 s: enemies through it lose a quarter of their
    speed and 7 shield and skid, three at most; teammates pass). Title rule: **boost trails** - every car boosting
    on Mouse 1 leaves a short light trail; cut across it at an angle and you skid and lose 1 shield.
  - **Depth Racer**: HORNET **Ink Cloud** (clouds behind the car for 0.8 s: an enemy inside can barely see, steer
    or grip, 2 shield a half second), METEOR **Depth Charge** (a mine: arms in 0.3 s, goes off on an enemy within 130
    units, shoves and throws up everyone not on the Meteor's side within 260 units, up to 10 shield; two at once),
    COMET **Hydrojet** (a 1.8 s surge at 1.38x that rides over every road hazard and can't be shoved), BASTION
    **Undertow** (3 s of current: teammates behind are pulled along, +8% speed and charge; enemies behind are dragged
    back, -10% and less grip). Title rule: **pressure** - the deeper the road, up to -5% top speed, +30% grip and
    +40% faster charge platforms; the opposite up high; flat tracks feel nothing.
  - New road hazards in the race code: walls of light (`Arena.walls`, `wallHits`), mines (`mines`, `mineStep`) and
    ink clouds (`clouds`, `cloudHits`); `Car.overHazards` (a Hydrojet or the air) rides over all of them and over
    Nova fire and slick zones. Bots use every move and swerve round an enemy's wall, armed mine or ink cloud.
  - CS2 side: walls, mines, ink clouds and the Undertow's wake are drawn with pooled props (the walls scaled to their
    length with `SetModelScale`; the boost trail is one prop per boosting car); new effect models (`wall`, `wallw`,
    `trail_s`, `emp0-2`, `mine0-1`, `ink0-1`, `wake`) and sounds (`emp`, `trail`, `mine`, `boom`, `ink`); an ink
    flash (the screen nearly black) and an EMP flash on the HUD; "EMP - FRIED" on the ability bar; a line for every
    hit on both sides. The loading screen's car cards name each title's moves. `CONFIG.MAX_WALL_PROPS` (48) and
    `MAX_HAZARD_PROPS` (24) per arena.
  - The new maps have five more `point_soundevent`s, so each map's `.vmap` was rebuilt onto the Hammer-saved one
    (`SPR_CURRENT_VMAP`; the previous map is kept beside it as `.vmap.bak-20261104`) and must be recompiled.
- **The cars retuned** (all three games). Since the +200 km/h (v0.6.0) the sim had the Hornet winning 8 races in 100
  and the Meteor and Bastion 0.5: at the new speeds acceleration and turning decided everything. Now: HORNET 1616
  u/s, accel 850, turn 2.58 (was 1620 / 928 / 2.7); METEOR 1662 / 845 / 2.42 (1646 / 776 / 2.35); COMET 1605 / 785 /
  2.4 (1596 / 761 / 2.4); BASTION 1618 / 856 / 2.36 (1599 / 798 / 2.3). Sim, 1,200 races of 32 per title, wins per
  100 starts (even share 3.1): Space H 3.1 M 2.7 C 4.2 B 2.6; Neon 2.4 / 3.7 / 2.9 / 3.6; Depth 2.3 / 2.8 / 4.3 / 3.2.
  Podiums 7-13 per 100 for every car in every title. Wrecks a race: Space 2.6, Neon 3.7, Depth 2.8 (0.8 with no E
  moves at all). The full table is in docs/DESIGN.md.
  - Tuning history (the sim's first runs): Neon's Firewall began as a solid wall across half the road - cars stopped
    dead at it and the pack piled in (60 hits and 4 extra wrecks a race) - and the Light Trail bounced and hurt at
    any angle (40 hits a race from the pack crossing it at shallow angles). Depth's ink and mines did 3 and 14 shield
    and caught 90 and 27 cars a race. Light cars were wrecked half the time in Neon.
- **Cars sit on the road** (CS2 side): each car rests on the road surface under its four corners in its own frame
  (`Track.surfaceAt`: slope, bank and ramps), so the pitch is nose to tail and the roll side to side however the car
  is turned, and it is lifted so no corner is in the road. Before, the pitch followed the road's own direction, so a
  car turned across a steep incline (a drift, a spin, a shove) dug one side in. `CONFIG.CAR_CLEAR` and
  `CONFIG.CAR_CLEAR_SLOPE` (12 units per unit of slope) raise cars further on roads that still catch the hull.
  (5 Nov: the first build of this leaned cars out of banked bends instead of into them - the roll's sign was flipped; fixed.)
- **Space Racer's trackside pylons**: Space Racer's track models had not been rebuilt since 18 Oct, before the
  pylons got their arms and braces (28 Oct), so its pylons still floated beside the track. This build delivers the
  braced ones (the generator is shared; nothing changed in it).
- **The build on a Windows PC**: `tools/build.mjs` and `test/mock_cs2.mjs` take their folder with `fileURLToPath` (a
  Windows path has no leading slash); the loading screen and the HUD preview fall back to Arial when the DejaVu fonts
  are missing; the README lists scipy (Neon and Depth music) and the `python3` wrapper.
- **Stats for a server plugin** (`CONFIG.SERVER_STATS`, off by default; all three games): `mgstat <slot> <stat>` and
  `mgstat <slot> time <track> <ms>` server commands at the finish (`races_finished`, `race_podiums` for the top 3,
  `race_wins` for first, the race time `<track>` and the final lap `<track>_lap`), at every lap (`<track>_lap`) and at a
  wreck dealt to the other side during the race (`track_kills`; the end-of-race kill cascade is not counted). Bots and
  warmup don't count. A plugin switches it on without a map edit: `RunScriptInput mgstat_on` (or `mgstat_off`) on the
  map's `spr_script` point_script; SlimeMG does that by itself (`MapScriptInputs`). The mock checks the commands against the
  plugin's contract (`node test/mock_cs2.mjs 20 44 400 churn,held,statsinput`; its key-holding humans wreck rivals but
  don't finish races, so the finish and lap commands are checked by reading, the switch, the format and track_kills by the run).
- Tests: `test/ability_test.cjs` (each title's moves on two cars, in numbers); `test/sim.cjs` takes `SPR_CORE=<module>`
  to run another title's core module and counts hazard hits (walls, Firewalls, boost trails, ink, mines) per kind;
  the mock engine has `SetModelScale` (without it every wall prop threw and was re-placed every tick, which the mock
  flagged as props CS2 would hide). All three scripts pass the mock (`20 44 500 churn`) with no warnings.

## v0.6.1: track edges and jungle music (29 Oct 2026)

- **Out of bounds** (all three games): the rails only hold a car on the road or just above it (`RULES.railHeight` 30).
  Higher in the air, past the edge, the car flies out of the map. It loses 55 shield (`outPenalty`) and comes back on
  the centreline where it left the road, or just past it if that was a gap, ramp or flight (`safeSpot`). Before
  this, invisible walls in mid-air caught cars that overshot a jump into a bend. Gap falls cost 35 (was 20). All falls
  now respawn where the car left, not at the last checkpoint. The HUD says `OUT OF BOUNDS` / `FELL OFF` and the hit.
- **Jumps land before the bend**: each ramp knows how far its landing deck runs straight (`f.maxD`). A fast car's
  throw is capped so a straight launch comes down by then. Slow cars still fall short of gaps as before.
- A little steering in the air (`RULES.airGrip` 2.5). Bots line up square and drift to the middle before a ramp.
- Sea creatures hitting a car in the air give a smaller shove (`creatureAirKnock` 0.3) and stop its climb.
- Coral Crown's kicker moved from mid-bend to the straight after it (0.13 -> 0.235).
- Sim (32 bots, 6 races per track): fly-outs at most 0.5 a race on any track (Skyway was 59 before the fixes).
- **Depth Racer music** is now atmospheric jungle / liquid drum & bass: 'Pressure' 172 bpm, 'Leviathan' 174 bpm,
  'Still Water' half-time lobby. Synthesised chopped breakbeats with ghost notes and rolls and 12-bit sampler grit,
  a phasing reese bass over a sine sub, choir / string pads, FM Rhodes chords and an airy delayed lead.

## v0.6.0: Depth Racer, and +200 km/h for all three games (29 Oct 2026)

- **Depth Racer** (`mg_depth_racer`, `SPR_THEME=depth`): a third game on the same code, on the sea floor.
  - Six tracks: Kelp Canyon, Coral Crown, The Wreck, Vent Field, Abyss Drop and Lantern Deep. Three have glides
    (Neon Racer's flight sections). The scenery is kelp, coral, ruins and rocks.
  - **Giant sea creatures** (`src/core/35_creatures.js`, `tools/creatures.py`): sea serpents, manta rays and whales
    cross the track over the jumps and glides on a fixed cycle. A hit shoves the car, makes it skid and takes shield;
    Aegis blocks it. Drivers get a warning before a crossing; bots hold back and let them pass.
  - Deep-sea pixel textures and skies, dark car hulls, a sea-floor loading screen, and dub / electro music
    ('Pressure', 'Leviathan', 'Still Water').
  - docs/depth/README_ADDON.md, TESTING.md and the Workshop description and thumbnail in workshop/depth/.
- **+200 km/h** (all three games):
  - Top speeds +556 u/s (Hornet 1620, Meteor 1646, Comet 1596, Bastion 1599). Acceleration x1.45, brakes x1.3.
  - Turning fades more slowly with speed (`RULES.turnFade` 1500 -> 2400).
  - Boost pads, the Pulse wave, the turbo start and Nova Burn kick harder. The Seeker Bolt reaches further.
    Flights climb and dive faster.
  - Jumps: ramps throw cars flatter (`RULES.rampThrow` 0.65) and gravity is 1150 -> 1500. Jump length goes with
    speed squared, so without this cars flew 2.5x as far and landed in the next bend.
  - Rail and bump damage start at higher speeds (`railSoft` 140 -> 220, `contactSoft` 250 -> 380), with less per
    unit over, so the faster racing doesn't wreck more cars.
  - Bots look further ahead for bends at speed.
  - Sim (32 bots, 12 rounds each game): laps about 30% quicker; wrecks Space 10 -> 19, Neon 17 -> 24, Depth 14 -> 37
    (mostly the Vent Field whale); falls about the same.
- Space Racer and Neon Racer: only the script changed (tracks, models, HUD and music are the same as in v0.5.0).

## Neon Racer pixel update (28 Oct 2026, evening)

- **Pixel style, neon colours**:
  - The Tripo3D cars, pylons and gates are gone.
  - The cars are Space Racer's voxel cars again, with near-black hulls and glowing team-colour trim and edge lines.
  - Every track texture and sky is drawn in chunky dithered pixels in a neon palette.
  - Flight gates are glowing pixel rings again.
- **Flight rings**: the stray strip across the corridor floor under each ring is gone. The rings were also being drawn as road pads.
- **Flight controls inverted**: like a plane, S pulls up and W noses down. The flight message, help panel, loading
  screen and Void Hop's billboard all say so.
- **Music with more punch**:
  - A heavier kick with an extra sub layer and click, and claps layered on snares.
  - Driven saw basses pumping hard under the kick, wide supersaw leads, and saw arpeggios in place of square ones.
  - A harder master: compression, drive and loudness normalised to about -11 LUFS.
- **Scenery out of the track**: buildings and spikes stay below the lowest part of the track near them. That counts
  every deck where the track passes over itself, and the flight corridors with their full radius. Tilted crystal
  spikes keep their tips clear. Before this, Skyline Dive's buildings stood in the flight corridor, and Overclock
  and Switchback Spire had some too (both games).
- **Turn signs are one-sided**: the face looks back at the cars coming, and from behind nothing is drawn. The back
  had shown a mirror image (both games).
- **Harder hits**: the Seeker Bolt does 6 -> 10 damage, the Shockwave 2 -> 6 and Nova fire 2 -> 4 every half second.
  The spin knockback is 480 -> 640 (shared game code: Space Racer gets it on its next build).
- **Faster vis compile**: Neon Racer's vis made 3.7 million clusters. The Low hints along every road are gone; nothing
  in a track box occludes, so they bought nothing. The whole map is now one Lowest hint, with Low only in the lobby
  rooms (both games; Space Racer on its next build).
- **Pylons tied to the track**: each trackside pylon has an arm under the road's edge and a stepped brace from its
  foot up to the road's underside, so it no longer floats beside the track (both games).
- **Start gantry**: its towers now stand clear of the track name. The letters had run into the pillars. This changes
  the generator for both games; Space Racer's tracks change too on their next build.

## Neon Racer v0.5.0 (28 Oct 2026, first build)

A second addon, `mg_neon_racer`, built from this repository (`SPR_THEME=neon`). It plays like Space Racer v0.5.0.
- **Six new tracks**: Grid Circuit, Pulse City, Void Hop, Data Stream, Skyline Dive and Overclock.
- **Flight sections** on Void Hop and Skyline Dive:
  - The road ends and you fly a corridor of gates. W climbs, S dives and A / D steer.
  - The corridor's edge bounces you like a rail. Gold rings boost you and blue rings charge you.
  - The corridor narrows onto the road at the end.
  - Bots fly through the rings, and the Seeker Bolt follows its target's height.
- **Neon look**: glowing-line roads, rails and towers, synthwave skies over an endless grid, Tripo3D pylons and
  flight gates.
- **Cars** made from skink52's Tripo3D models (about 9k triangles each). Their glowing strips show your side's colour.
  Replaced by pixel cars in the evening update.
- **Music**: four original electro pieces in place of chiptune.

Shared code changes (no effect on Space Racer's tracks):
- The track data can have flight sections and flight rings.
- A checkpoint that a long flight pushes onto the next one moves back before the flight instead.

## v0.5.0 (28 Oct 2026)

### Changed
- **Hornet: Seeker Bolt replaces Phase Dash.** E fires a bolt forward down the road. It locks on to the first car
  ahead and curves into it. The car hit is shoved sideways, skids, loses a quarter of its speed and 6 shield
  (credited to you). An Aegis shell stops it. Costs 20 charge, 6 s cooldown, range 2,500 units. Like the Shockwave,
  it unlocks 6 seconds after GO.

## v0.4.1 (18 Oct 2026)

### Changed
- **No team menu.** Players who join without a team are put on the side with fewer players after a second, so CS2's
  team menu never sits behind the race HUD. The M-key team menu is turned off (`AUTO_TEAM` in CONFIG turns this
  off); `!spec` still lets you watch.
- **No money.** Kills and rounds pay nothing, and nobody starts with money.

### Fixed
- The minimap dots didn't move: each dot was clipped by its own panel as soon as it moved down the map.
- The car picker could reopen over the results if you were tapping A / D as the race ended.

## v0.4.0 (18 Oct 2026)

### New
- **Track vote.** When a race ends, its top 3 vote on the next track from a box on the left of the screen.
  - Use W / S to pick, or type `!vote 1-4` or a track name.
  - 1st place's vote counts 3, 2nd's counts 2, 3rd's counts 1.
  - Votes can change until the next race is set up. Everyone in that race sees the box and the totals.
- **Votes work per arena.** With two or more arenas, each new arena races the track picked by the voters who end
  up in it. If two arenas want the same track, the one with more votes gets it and the other takes its next choice.
- **Colour shades.** `!shade` picks your car's colour; `!shade 1-6` or a name picks one directly. Your choice is
  remembered and your car changes straight away.
  - T: orange, red, crimson, coral, rose, maroon.
  - CT: blue, navy, cyan, teal, indigo, ice.
- **Winners' glow.** Last round's top 3 in each race drive the next race with a neon outline in their own colour.
- The loading screen and the `!help` panel list `!shade` and `!vote`.

### Fixed
- With two or more arenas, human players placed in the second (or third or fourth) arena were turned into
  spectators while it was being set up. Those arenas raced with bots only. Every arena now fills properly.

### Server settings (in the script's CONFIG)
- `VOTES`, `VOTE_WEIGHTS`, `VOTE_CHOICES` and `BOTS_VOTE` control the track vote.
- `WINNER_GLOW` and `GLOW_PLACES` control the glow. `GLOW_PLACES 1` limits it to winners only.

### Performance
- The map's script uses about a third of the server time it did, and makes about a third as many calls into CS2
  each tick. Nothing looks or plays differently.

| Server | Script time per tick, before → after | CS2 calls per tick, before → after |
|---|---|---|
| 64 players (20 humans + 44 bots) | 0.36 → 0.14 ms | 608 → 215 |
| 32 humans | 0.41 → 0.11 ms | 723 → 255 |
| 8 players | 0.055 → 0.026 ms | 63 → 25 |

These figures are from a test engine on a PC, not from a CS2 server.

### Fixed
- A car that fell off and reset at the very moment a race ended could vanish during the results.
- Some car sounds kept replaying after a race had ended.

### Server settings (in the script's CONFIG)
- `PERF_LOG` prints the script's time per tick in the console once a minute during races.
- `MINIMAP_DOT_HZ` sets how often the other cars' minimap dots move. The default of 8 is unchanged; 4 halves the
  biggest share of HUD traffic.
