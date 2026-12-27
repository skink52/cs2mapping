# mg_monsoon CS2 test: what to check

## This build: script mv-2.0, the fixes of playtest 10 (24 Dec 2026)

**Start with "HOLD E, the MEDIC and the recon run" below** and `PLAYTEST_10.md` (test sheet, only on the PC). This page keeps the details behind it. **Nobody has seen this build in CS2.** The version line must say `mv-2.0`.

- **Holds for this build:** the sections up to and with "Playtest 8", A to N, every "Playtest 9" section, "Gen 11 spot checks", "Server shop" and "Safe spawns". Their keys, texts, prices and rule numbers were compared with `src/*.js` on 23 Dec 2026; places and pictures were not.
- **History, left as it was written:** the checklists of Playtests 2 to 7. Their keys, texts, classes, prices and versions are those of their time. Where one says something else than this build does, the sections above win.
- **What changed most since those lists:**

| Then | Now |
|---|---|
| six classes, REQ, frag pouch, `!uniform`, `!at`, a shop inside the map, `!bots` | five classes (INFANTRY, SNIPER, SUPPORT, MEDIC, PILOT); points, armory, single grenades and uniforms only with the server plugin WarfareMode; bots only from the server |
| prices 10 / 12 / 14, at most 30 points | rifle 15, pilot seat 18, AWP 21, smoke 5, frag 6, fire 8, at most 45 |
| M101 howitzer, converted M2 | M102 and our own M2 on the M63 mount (this build's `MV_OURS=m2,howitzer`). The DShK stays the converted one |
| flag word DEFENDED | DEFENDING on an owned flag with men of both sides in it; CONTESTED on a neutral one, even numbers |
| SHIFT + MOUSE1, double-tap SHIFT for missiles | MOUSE1 at a LOCK fires the missile, otherwise a rocket |
| three pads a side, three helicopters | two pads, one helicopter; the second one only for a side under 200 tickets or more than 100 behind |
| fire mission from the start | after five kills in one life (artillery and helicopter kills don't count) |

Each line says what to do and what to expect. **Only report what fails** (what you saw, where, the console lines if any): anything you don't mention counts as passed.
The order is the order to test in: an early failure (build, script start) makes the later sections meaningless, so stop and report.

Which build: this is a **private-server build** (Mi-8s, DShK, vehicles and foliage converted from Garry's Mod Workshop packs, converted player models). A **public build** (`MV_NO_EXT=1`;
`docs/WORKSHOP_COMPLIANCE.md`) has our own models instead, and players wear CS2 agents. Say which one you tested; sections E, F, G and L differ between them.

Useful: `!pos` in chat prints your position and grid square: quote it for anything about a place. Console filter: every script
line starts `[mv]`. After copying new files: `disconnect`, then `map mg_monsoon` again.

**mv-2.8 (26 Dec 2026): start with `PLAYTEST_14.md`, then `PLAYTEST_13.md` and `PLAYTEST_12.md` (test sheets, only on the PC).** The recon run needs three kills as a SNIPER now (point 6 below), and the guns have other names (docs/WEAPONS.md, top).

## HOLD E, the MEDIC and the recon run (mv-2.0, 24 Dec 2026; simulated, not seen in CS2)

1. On foot press F everywhere, also at a rack: nothing but CS2's own inspect.
2. SUPPORT: tap E: nothing. Hold E: a bar AMMO CRATE under the crosshair, after about half a second the crate and "AMMO CRATE DOWN". Hold it again: "AMMO CRATE IN n S".
3. Hold E on a gun's sight, an M2, beside a helicopter: you sit down, no crate. Leave with E and keep it down: still no crate.
4. At an arms rack: tap E = the next kit. Hold E = the ability; with WarfareMode the armory (E steps, HOLD E buys). In the briefing room HOLD E opens the armory too.
5. MEDIC (fourth line of the class menu, or `!medic`): MP5-SD (US) / MAC-10 (PAVN). Is the gun in your hands, with its ammunition? Hold E: a green chest with red crosses. Get hurt, step beside it: "+50 HEALTH", once per 30 s.
6. SNIPER: aim at the ground near a flag with enemies, hold E: "RECON RUN CALLED". Within 4 s an aircraft comes over and circles, and **red marks stand on your radar** for 20 s and follow the men. What icon do they have, is it
   readable at the radar's size, do marks beyond the radar's edge stick to its rim? The other side must see none of it, and reads "ENEMY RECON PLANE". Then "RECON RUN IN n S".
7. The aircraft: height, size, speed, bank, does its engine loop without a click, is it too loud?
8. INFANTRY: five kills in one life, "HOLD E  FIRE MISSION", hold E on ground far off: the salvo. As SNIPER, SUPPORT or MEDIC kills earn none.
9. `!controls` and `!help 3` name the abilities. Another icon without a map build: `CONFIG.RECON.ICON` 0 (tower) or 1 (C4) in `src/09_cfg_ability.js`.

## Fire mission killstreak and PILOT switch (21 Dec 2026, script only; simulated, not seen in CS2)

Your notes: the fire mission was free from the start (should be a killstreak) and its ring stayed on the ground too long; `!pilot`
pulled a living player to the helipad. Check:
1. Round start, hold E looking at far open ground: no hold bar, then once "FIRE MISSION: 0/5 KILLS". No ring, no shells.
2. Kill 4 enemies: still nothing. The 5th: "E (HOLD)  FIRE MISSION". Kills by the guns or from a helicopter do not count.
3. Die with the token: it is kept (hold E after the respawn works). Die with 3 kills and no token: the count starts at 0 again.
4. Use it with nobody at the guns: "FIRE FOR EFFECT", the guns fire by themselves about 2 s later (T 6 rockets, CT 6 HE), the enemy board
   sees their flashes. The red ring goes about 2 s after the last round lands (10-16 s in all). An enemy standing near the mark sees
   "INCOMING". A kill by the salvo is yours in the kill feed.
5. Knock out (or have knocked out) every gun of your side, then use a token: "BATTERY SILENCED", the token is kept; knocked out within
   the 2 s warning: "MISSION RETURNED".
6. New round: the token is gone.
7. `!pilot` (and `!air`, `!class pilot`, `!armory pilot`, HOLD E at a rack) at your spawn, alive, with a seat (a flag taken) or the plugin's points for one: "PILOT: AT YOUR PAD", points
   unchanged (with neither, without the plugin: "PILOT: CAPTURE A FLAG"), you stay where you are. Walk onto the helipad apron (within about 700 u): `!pilot` makes you PILOT there at once. Shot at
   in the last 4 s: "PILOT: IN COMBAT". Dead: `!pilot` sets the class and you deploy at the pad. As a gunner in a helicopter flying over the pad: refused, nothing charged.

## Playtest 8 checklist (overhaul 6, mv-1.4, 21 Dec 2026)

What changed and why: [OVERHAUL_6.md](OVERHAUL_6.md) (one track per piece of your Playtest 7 feedback) and its tracker
[OVERHAUL_6_TRACKER.md](OVERHAUL_6_TRACKER.md). Nothing below has been seen in CS2: the map was generated and checked offline, the script
simulated on the mock engine, the plugin unit tested. Report only what fails, with `!pos`. The console's first `[mv]` line names the
version: it must say **mv-2.0** (24 Dec 2026). Test without the plugin first (no points, armory or shop), then with it (section S1).

**Before you start**
- [ ] The build log shows the asset compile ran (it carries the new waterfall, ground and briefing-banner materials and the rebuilt
      models): the waterfall has moving white water, not a missing-texture checker, and the briefing rooms have their banners.

**Skin hit boxes** ("the hitbox is standing still behind the in-game model"; fixed 21 Dec 2026, see [SKINS.md](SKINS.md)
"Hit box fix (21 Dec 2026)"; compiled, not seen in game). Needs the redeployed addon with the asset compile (the 11 `ms_*` vmdls changed);
restart the client after the models change. Recipe from `docs/creation/gmod-playermodels.md` "In-game hitbox checks":
on a **local dedicated server** (a listen server shows the client's boxes, not the server's): `sv_cheats 1`, `sv_showhitregistration 1`
(the server's boxes, dark blue, drawn on the player you hit), `mp_friendlyfire 1`, `ff_damage_reduction_bullets 1`,
`mp_teammates_are_enemies 1`, `bot_stop 1`, `log on`, `mp_logdetail 3` (each hit's damage and hit group in the server log).
- [ ] For each skin (T: ms_pavn_inf_pith, ms_pavn_sf, ms_pavn_officer, ms_pavn_airforce, ms_vc_1, ms_vc_5; CT: ms_us_army_1,
      ms_us_army_3, ms_usmc_1, ms_usmc_2, ms_us_pilot_1; the role keys in SKINS.md say which role wears which), shoot a stopped bot
      standing, then crouched, from the front and the side: the dark-blue boxes sit on the visible body (not behind it or leaning back)
      and follow it when the bot crouches or turns.
- [ ] Leg, arm, head and chest shots each register on the server (blood and a log line with the right hit group); before the fix,
      leg shots drew blood client-side but did not register.
- [ ] US GIs (army / usmc): a shot at the back pack and webbing counts as chest (their chest box was grown over the pack);
      a head shot past the helmet brim still counts as head.
- [ ] Any skin whose boxes still stand off the body: say which one and the pose, with a screenshot.

**W1 invisible faces** ("stones on corners and a boat in the river show invisible faces")
- [ ] Walk the ring wall's inside and the B court: the corner stones (quoins) are solid from every side. The sampan / boats in the
      river, the berms, punji pits, the windsock and the rice baskets have no see-through side.
- [ ] B court west gate (about (-1496, -984)): look out through the passage from inside the court. Offline a 2-3 px strip of the
      threshold stones' backs still shows at the far end of the passage floor (judged acceptable): say if you see a gap there.

**W2 performance, smaller area, cover** ("performance is still lacking", "a distinct lack of cover")
- [ ] FPS: `cl_showfps 1` at each flag, at both bases and on the CT firebase hill looking west / north-west; send the numbers with
      your mv-1.2.1 ones. Offline (proxy with occlusion) 3.27 M average / 4.09 M max triangles in view, was 4.6 M average.
- [ ] Four tall limestone outcrops on the CT hill's north and west shoulders: they block the view over the valley from the hill; walking
      from the CT base to flag D you pass beside them with open slope, no squeeze. Helicopters fly over them, AI ones included: watch an
      AI helicopter leave the CT pads for flag E; it must climb over the outcrop at about (2330, -2230), not fly into it. In the mixed
      bots + humans sims the CT helicopters were lost twice as often as the T ones once the outcrops were in the sim world: say whether
      flying out of the firebase past them feels exposed, and how often each side loses its helicopter.
- [ ] The foot area is about 17 % smaller (W2 -13.6 %, round 6 corner cuts SW and NE -4.3 %): ruined walls and rubble mounds stand inside the ring wall. Walk past the line: the toast
      `OUT OF BOUNDS: RESPAWNING` shows about 200 u past the rubble line (a clip stops you about 170 u past it), you die 3 s
      later, stepping back in cancels it. The ring wall rule still applies at the river notches (120 u past its centre line).
- [ ] Round 6 corners (gen 9): SW (from the falls shelf to karst 6) and NE (from the marsh notch to karst 4) are cut in; karst
      boulders and rubble mark the line. Climb them (also the uphill side of the 23-degree boulder at (-2143, -4074), whose clip starts
      60 u up, and its downhill flank), fly low across both lines (no false COLLISION warning), land in the band and press E: `NO EXIT: OUT OF BOUNDS`,
      you stay seated. Fast-rope over the band: refused. Bail out of a crashing helicopter there: allowed.
      The whole foot line is new in gen 9 (14 of 15 edges re-rolled): walk the unchanged edges too (CT east x 5250, T west, the south).
- [ ] Exit margin (`CONFIG.RING.EXIT_M` 140): land with the door just past the foot line (about 150 u out) and press E: refused (the
      clip's inner face is 162 u out, so an exit there used to be a stuck spot). Land with the door just inside: allowed. A downed
      engine-out airframe ("DOWN SAFE - E OUT") can always be left, in the band too. A bot rider of a human pilot who lands in the band
      stays seated (85_ai leaves with "use") and gets out once the airframe lands in play.
- [ ] Karst 1 and 2 (north-west) stand outside the foot line: a helicopter cannot let a man out on their tops (the exit and the rope
      are refused: `NO EXIT: OUT OF BOUNDS`); only a bail-out from a crashing airframe ends there (toast, dies after 3 s). That is meant (no sniper
      perches); say if it feels unfair.
- [ ] Cover in the open: in the paddies, fields and on the banks there is low stone cover (broken ashlar stubs, fallen lintels) and
      21 sight-line breakers (walls, boulders). A sniper on a base or a karst foot should not see across a whole field. Say where cover is
      still missing.
- [ ] Nav: `bot_quota 14` in the server console; bots still reach every flag (nav estimate about 14,989 areas, was 15,656).

**W3 walls and temple depth** ("quite blocky", "spire fences float", "depth like on shoots and ancient")
- [ ] Ring and court walls: plinth, recessed panels, piers, a string course, broken or missing caps with rubble at the foot. Say if
      they still read as blocky, and where.
- [ ] The "spire fences" were taken to be the prasat crown friezes and replaced by stone antefix rings: tell us if you meant something else.
- [ ] Climb test: the new 8-24 u ledges on the walls must not let you climb anywhere you could not before.
- [ ] Temple D: the outer court (C3) panels stand proud of the wall; say if the depth reads at eye height.

**W4 placement** ("tree stumps inside the large wall around the bridge", "lions that make no sense", z-fighting, wall undersides)
- [ ] No tree stump or plant stands inside a wall, gopura or temple stone. If you still see the stumps you meant, send `!pos` there.
- [ ] Lions: six, in three mirrored pairs at temple D's gates, each facing an open approach (512 u clear), none staring into a wall.
- [ ] Z-fighting: no flicker on the ammo crates, the minefield / claymore / LZ / FSB signs, the checkpoint and FDC bunker signs, the
      well (its water now sits inside the shaft) or anywhere else you saw it before (send `!pos`). No black or untextured underside
      over the C walkway or under any wall.

**W5 waterfall** ("doesn't make a waterfall: scrolls the wrong way, only a few units wide")
- [ ] The fall at the west end runs the full 392-u width of the lip, the water moves DOWN, white foam and spray at its foot, and you hear
      it from the pool. The curtain's bottom disappears into the pool (no hard edge). Two rounded wet boulders stand in the pool, not
      across the fall's foot. Walk the shelf behind the curtain from bank to bank: headroom is fine.
- [ ] Say if it looks right (it is the one item that needed your eye: the offline renders are only a proxy).

**W6 ground sheen and grid** ("shine more than expected", "the grid squares show")
- [ ] Dry ground (paths, fields, courts) is matte; only wet ground (banks, paddies, puddles) shines. No square grid pattern in the
      ground anywhere, from the ground or from a helicopter. Courts, decks and gallery floors use our drier paver / dirt / mud.

**W7 spawn rooms, minimap, loading screen**
- [ ] Each team arrives in its own sealed briefing room: no line of sight or fire between the two rooms, no way out but the deploy.
- [ ] The radar matches the map (walls, temple D, the smaller area, the five flags on the right spots, flag B on the moved bridge).
- [ ] The 8 loading slides show the new walls, temple, falls and ground, and their numbers match the rules below.

**Flag B and the bridge** (moved in integration)
- [ ] The bridge and flag B are 184 u further south than before overhaul 6: both bases are now the same distance from B (4,861 u). The pole stands on the span
      joint, the deck cover, M2, French bunker and checkpoint moved with it, and the aid crate stands on the bank 200 u off the bridge.
      Capture time at B is the same for both sides now.

**S2 points and unlocks** (Galil / FAMAS / Scout start; points unlock AK-47, M4A4 / M4A1-S, AWP and pilot). Since mv-1.6 the points and the
armory need the plugin WarfareMode 1.2 (1.3 for the grenades, the cap of 45 and the prices named here); without it only the first line and the last one apply.
- [ ] You start with the Galil AR (T) or FAMAS (CT); a SNIPER with the SSG 08. These are stock CS2 weapons now (no SKS, Mosin, M16A1
      or XM177 stats).
- [ ] Points: kill 2, assist 1, capture 4, defend 2, helicopter kill 6, resupply 1. They show at the end of the class line under
      the minimap ("INFANTRY  12 PTS"; since playtest 10 without the weapon and only for 6 s after a deploy, a class change or new points); there is no "REQ" on screen. Cap 45, and 6 carry into the next round.
- [ ] In the briefing room, HOLD E opens the armory (E steps, HOLD E buys): rifle 15 (AK-47; the US side picks M4A4 or M4A1-S, swap free at a rack),
      AWP 21, pilot seat 18. Each is bought once for the round. `!armory` works too.
- [ ] Grenades (mv-1.8, WarfareMode 1.3): alive and on foot, at a rack or with `!smoke`, `!frag`, `!fire`: smoke 5, frag 6, fire 8 points (a Molotov for T, an incendiary for the US). It is in your
      hands at once. A second one of the same kind in this life, or a third grenade, is refused with a short text and costs nothing.
- [ ] Buy a Molotov or an incendiary, take a seat (gun, helicopter, also as PILOT), get out, change your kit at a rack: you still have it, once.
- [ ] Without the plugin: no number in the class tag, no "HOLD E  ARMORY" at a rack; `!armory`, `!ak` and `!awp` say "NO ARMORY HERE";
      nobody, bots included, carries an AK-47, M4 or AWP.

**S3 classes, pilots, crates, stealing** ("make roles clearer", "up to 5 snipers", "support putting down ammo crates", "3 pilots", "steal")
- [ ] The class menu (briefing room, or `!class`) lists five classes, one line each with the weapon and count / limit:
      INFANTRY, SNIPER (5 a side), SUPPORT (4, M249, HOLD E: ammo crate), MEDIC (4, MAC-10 / MP5-SD, HOLD E: health box), PILOT (3; `CAP A FLAG`, or `18 PTS OR CAP A FLAG` with the plugin). ASSAULT, RTO and ANTI-TANK are gone.
- [ ] PILOT: earned by a flag capture ("PILOT EARNED  !pilot"): it survives one death and ends with the next, at the round's end and at a side
      change (back to INFANTRY). With the plugin also for 18 points, for one life. Without a seat `!pilot` says "PILOT: CAPTURE A FLAG" (with
      the plugin, at your pad or dead, "PILOT: 18 POINTS").
- [ ] SUPPORT ammo crate: HOLD E away from a rack (or `!crate`) puts the crate down in front of you. A teammate standing at it gets his
      rifle and pistol reserve refilled and reads `AMMO`; with the plugin you get "+1 RESUPPLY" (at most once per teammate per 30 s, 8 a round); a teammate with full
      ammo gets nothing. One crate alive; HOLD E again within 45 s says "AMMO CRATE IN .. S". It lasts 120 s or 12 refills. **Check the
      refill really happens** (the reserve count on the HUD goes back up): CS2 counts rifle reserve in magazines
      here, which the script was made to handle but nobody has seen. If no crate prop appears, the crate still works (you read `AMMO CRATE DOWN` and see nothing):
      report it, the map then needs a crate pool.
- [ ] Stealing: as PILOT, hold E for 3 s at a landed, empty enemy helicopter (no text says so; the bar `STEALING` fills): it turns to your side and you are in the pilot seat. Being
      shot, letting go or walking off cancels. It goes home when destroyed, at round end, or after 60 s landed and empty.

**S4 knife and skins** (knife sparks in the helicopter; the cloth crash)
- [ ] In any helicopter seat, and at an emplaced gun or the plotting board, MOUSE1 makes no knife swing, sparks or sound; you get the
      knife back when you get out.
- [ ] No crash when dying in a helicopter, changing class or buying a uniform (run ClothCrashGuard alongside on the server).

**S1 the server plugin** (now WarfareMode in place of MonsoonMode; on a server with CounterStrikeSharp; `create/serverplugins/WarfareMode/README.md`
in the source repo)
- [ ] Without the plugin: classes, limits, ammo crates, stealing, fire missions and the PILOT seat of a flag work; no points, armory or shop.
- [ ] With it: the console shows the map's `[mv] server bridge: plugin 1x3x0 is here (economy, ...`; `wf_status` (the plugin's status) shows
      `on=True`. Points and upgrades survive a reconnect (by SteamID). Say which mail mode the README test settled on.

## Playtest 7 checklist (overhaul 5, mv-1.2.1 after the review fix pass, 18 Dec 2026)

What changed and why: [OVERHAUL_5.md](OVERHAUL_5.md) (the tracker at the end), [OVERHAUL_5_LODS.md](OVERHAUL_5_LODS.md),
[OVERHAUL_5_HELICAM.md](OVERHAUL_5_HELICAM.md). Nothing below has been seen in CS2: the map was generated and checked offline, the
script simulated. Report only what fails, with `!pos`.

- [ ] **FIRST, on the build you have now (mv-1.1), before installing this one: the bamboo calibration walk.**
      [OVERHAUL_5_LODS.md](OVERHAUL_5_LODS.md) section 6: walk back from the bamboo clump at (3045, -876, 55) and note where its
      leaves vanish (prediction 297 u at 1080p, 395 u at 1440p). It must be done on the old build: the new bamboo keeps its leaves in
      LOD1, so the marker is gone. The distance sets `K` in check_world / lod_banyan (the FPS figures below assume 14.4 u per unit at 1080p).
- [ ] **Karst tower feet (the "large stone pillars").** From T camp (-3500, 3300) look north at K2 / K3, then walk round the foot of each
      of the five towers inside the wall: no see-through gap where the rock meets the ground. K5, K7 and K8 are in the 3D skybox now.
- [ ] **Tunnel exposure.** T spawn -> portal (-3380, 2600) -> the chamber, and the CT sap: no black screen; the light settles in about
      0.4 s. The valley now carries the 1968 grade (exposure 0.6-1.35) everywhere for the first time: say if it is too dark or too flat.
- [ ] **FPS.** `cl_showfps 1` at each flag and at both bases; compare with your mv-1.0.1 numbers. Offline, the props drawn in view fell
      from 7.42 / 8.70 M (avg / max, mv-1.1) to 6.90 / 7.60 M at 1080p (mv-1.2.1; with the walls' occlusion, offline proxy, about 4.6 M
      on average). Also: stand facing the ring wall from 200 u (the wall should hide everything behind it), and look over the moat at a
      weir (each moat reach is its own water surface: 62 func_water; report a frame drop there). If FPS is bad, run `map mg_monsoon`
      once more with the compiled vis loaded (Hammer: Load Compiled Vis Data) and say whether walls cull.
- [ ] **Walls.** The ring wall (640 u) and the B court wall (480 u): look for see-through seams at the gopuras, the corner towers and the
      four breaches, and for anything you can climb that you should not. `noclip` out past the ring wall and stop: standing on the wall top does nothing; 120 u past the wall's
      CENTRE LINE (about 72 u beyond its outer face) the toast `OUTSIDE THE VALLEY WALLS - RESPAWNING` shows, and you die 3 s later;
      coming back inside first cancels it.
      (mv-1.4: the on-foot rule now follows the W2 rubble line and the toast reads `OUT OF BOUNDS: RESPAWNING`: Playtest 8, W2.)
- [ ] **B court gates.** Walk through the north and south road gates, the west gate and the east gate (onto the naga causeway): no step,
      no snag. Then `bot_quota 14` in the server console: bots that take B must leave the court again (the first generate trapped them; fixed, checked offline).
- [ ] **Temple D.** The bigger temple: the flag in the south-west court, the DShK on the central terrace, the causeway from the B court.
      Walk every stair, gallery and collapsed bay; report a stuck spot, a floating stone or a gap at a wall foot. The central tower
      (prasat) is rebuilt as a Khmer tower (plinth, cella with porches, five octagonal storeys, lotus bud): say if it reads as Angkor.
      The C1 stairs have plain stone side walls now (no kinked rails).
- [ ] **Flag D's capture area.** It stops at the gallery's outer wall (the C2 enclosure, x 2092-3108, y 552-1448): the inner court
      and the gallery walk count; outside that wall (the C3 court, the causeway side) does not, though the 350-u circle reaches there.
- [ ] **Lions and naga rails.** Four mirrored pairs at temple D's gates (west outer by the causeway at x 1570, west inner at x 1932,
      north at y 2080, east at x 3630): stone-toned, facing out, each pair on one shared stepped plinth at the same height. The causeway
      has low stone rails that follow the deck's slope, with a naga head at each end: no rail floating or sunk into the deck.
      Look from 2 m and from 30 m (LOD change).
- [ ] **LODs (new build).** Bamboo now has one detail level (no pop at all; its LOD2 is gone); banyans are back to the switch
      distances you saw in mv-1.1 (32 / 100); both keep their leaves at every distance; the 16 rebuilt models (`--screen auto`) hold their
      full mesh noticeably further out than before. Report any pop that is ugly.
- [ ] **Helicopter chase camera.** `F` to the chase view: the Apache sits low in the frame with the camera 620 u back and 140 u up
      (the Mi-8: 800 / 180). Fly between two karst towers and along the ring wall: the camera should pull in instead of going through rock (the engine's
      `clipCameraOffset`, unverified: OVERHAUL_5_HELICAM section 6).
- [ ] **Moat / skybox seam.** From K1's crown and from a helicopter over the north-east corner: no gap or floating edge between the moat's
      outer bank and the 3D skybox terrain; the strip beyond the moat has canopy trees. The helicopter turns back near the wall
      (`OUT OF BOUNDS: TURNING BACK`; from about 1.5 s out, so it begins near the wall, not deep inside the ring) and is lost 600 u
      past the box. The seam was only judged on offline composite renders (`out/ov5_renders/seam_*.png`), never in the engine.

## Playtest 6 checklist (overhaul 4 + fix pass, 17 Dec 2026)

What changed and why: [OVERHAUL_4.md](OVERHAUL_4.md) (tracker and "Fix pass" at the end). Before you start: the map, the HUD, the
script and the two new ordnance models (`models/mv/fx/mv_rocket`, `mv_missile`) are compiled; the console is logged. `version`: see
NOTES.md "Resume here" for the string this build carries. One line per point of your mv-1.0.1 feedback, in its order, after the
first line (the one the rest depends on). Report only what fails. Nothing below has been seen in CS2.

- [ ] **FIRST: the rocket trail.** Fire one rocket from a helicopter and watch it from the pad and from about 3000 u away: a fire
      and smoke trail that follows the rocket to the impact (stock `gas_canister_trail`, parented to the rocket prop). Report a
      trail at zero size, one stuck at the launch point, or one gone at range: a project-owned fallback trail is then needed
      (OVERHAUL_4 "Fix pass", left open).
- [ ] **ROUND 1 over the role info.** From the briefing room into the first assault: `ROUND 1` shows for about 4 s when your screen
      comes up (also on map start), the briefing card sits under it and no other panel covers either. No role banner at the deploy.
      Clicking through classes (MOUSE1 / MOUSE2) shows a 2-line class card (weapon; for PILOT `E ON HELICOPTER: FLY`), no footer.
- [ ] **Artillery loop.** Walk into any gun pit, `E  AIM GUN`: the sight opens for that gun only, its footer reads
      `WASD AIM  R MARK  MOUSE1 FIRE  E OFF` until your first shot. MOUSE1 lays the gun and fires what is loaded as soon as it is
      laid (the same rule every time, also on the T launcher); the gun reloads itself while someone sits there; only E leaves
      (MOUSE2 swaps HE / smoke on the howitzer and does nothing on the launcher). `R` steps through the fire missions.
- [ ] **Fire mission with nobody at the guns.** Hold E on far ground with no one at any gun of your side: the toast reads
      `SENT: NO CREW`; soldiers within about 1200 u of the guns get `FIRE MISSION  E AT GUN`.
- [ ] **Pit walls and clutter.** Jump every pit wall from inside and outside (CT sandbags 27 u, T berm 26 u), and the low walls
      near them (T DShK berms 30 u, the quad .50 ring, the ammo point and gate sandbags 38 u): no invisible wall above any of
      them. Nothing stands in a pit's openings; outside T pit 2 there is room to land (the BM21 and the FDC hut moved clear).
- [ ] **Infantry use the guns.** Any class mans any gun of its side. A lone soldier at a T launcher is offered `E  AIM GUN`, not
      a rocket. (23 Dec: rounds are no longer carried; the gun loads itself.)
- [ ] **Pilots fly.** Pick PILOT (at most 1 a side now, one airframe a side): you deploy beside the pad, E on the helicopter is
      `E  FLY`. A rifleman at the same helicopter gets `E  GUNNER` / `E  RIDE`. A PILOT fighting on foot far from the pad no
      longer keeps the side's helicopter from an AI pilot. A human Apache pilot gets no bot in the front seat.
- [ ] **Lock guides the missile.** Nose on an enemy helicopter until `LOCK`, MOUSE1: one missile curves onto it. Also try a target
      flying low over the tree line: the lock and the missile should survive a short break of sight (about 1 s).
- [ ] **Exhaust.** Rockets and missiles have a glowing nozzle and the trail above. Several rockets in the air at once: none
      vanishes mid-flight.
- [ ] **Rockets.** 4 per pad visit, one per press, left pod then right pod. Against a man standing still they should be hard to
      use: a near miss hurts, only a rocket through his body kills, and the pods scatter a little at range.
- [ ] **Killstreak barrage.** 5 kills by your airframe's guns or rockets: toast `BARRAGE READY: PAD`; land on your own pad for
      3 s: `BARRAGE LOADED`, `BRG 16`. Check that gun kills count (a kill whose death event CS2 sends late must still count).
- [ ] **Smaller class HUD.** Left of the screen one line only, e.g. `RIFLEMAN  M16A1`. A class whose kit was full shows the
      class you really got (`SNIPER FULL: RIFLEMAN`, then `RIFLEMAN  ...`).
- [ ] **Fire mission brevity.** No hint about it. The hold bar reads `FIRE MISSION`.
- [ ] **REQ.** No REQ row on the HUD. When an upgrade becomes affordable one toast `UPGRADE READY`.
- [ ] **Medi-shots.** Every class deploys with a medi-shot. Use it, walk to an aid crate at a flag your side holds: `+ MEDI-SHOT`
      and it is really in your inventory. Also after an AFK redeploy you still hold one. A `+ MEDI-SHOT` toast with none in hand
      is a fail: say which crate and what you did.

## Playtest 5 checklist (overhaul 3 + fix pass, mv-1.0.1, 17 Dec 2026)

What changed and why: [OVERHAUL_3.md](OVERHAUL_3.md) (perf, collision, balance). Before you start: `version` says **mv-1.0.1**; `python tools/lod_banyan.py --check-compiled` exits 0 (all 6 banyan copies compiled); the
compile list in OVERHAUL_3.md is all compiled (the map is a full compile); the console is logged (`-condebug`). If Playtest 4 has
not been played yet, do its checklist after this one. Report only what fails.

**1. Performance and the jungle (point 11)**
- [ ] `cl_showfps 1` at flag B (the bridge) and flag D (the temple), standing and turning a full circle: note the FPS against
  Playtest 3 / 4.
- [ ] Stand about 800 u (20 m) from a banyan and walk slowly back and forth past that distance: the trunk and branches must not
  visibly change (our LOD swap). Wind sway on the leaves looks the same as before; bark is not smeared or stretched.
- [ ] From the firebase looking over the valley: no tree, bush or low dressing visibly pops in or out while you turn or walk.
- [ ] **LOD calibration (fix pass, the perf result depends on it):** in Hammer or with `prop_dynamic_create`, stand by a
  `models/mv/foliage_banyan/hr_aztec_banyan_medium_01` and walk straight back with `cl_showpos 1` (or `!pos`); note the distance at
  which the trunk swaps (watch the thin branch tips: they lose detail). Do the same with a small prop that has LODs (a sandbag
  wall `sandbag_w_h3`). Report both distances. Our numbers assume 25 u per switch_threshold unit (the banyan at about 800 u, the wall
  at its own threshold x 25); if the banyan swaps much farther away (CS2 picks by screen size), the frame draws about 9.3-10.5 M
  triangles, not 7.8 M (OVERHAUL_3.md Fix pass row 1).
- [ ] (Hammer, optional) A stock `hr_aztec_banyan_medium_01` and `models/mv/foliage_banyan/hr_aztec_banyan_medium_01` side by side
  look the same.

**2. Collision (point 8)**
- [ ] Sandbag walls at the firebase and a gun pit: walk the whole length standing and crouched, look from both sides and from above
  (the guard tower): no holes, no dark gaps, no see-through bag. Bullets stop on them as before.
- [ ] Huts near flag A (the farm) and in the village: walk in and out of every open hut at an angle, not only head-on (doors are
  56 u now). No invisible wall short of a wall, no snag at a door frame. Jump inside each hut: no invisible ceiling (the roof clip
  now follows the roof's slope). hooch_c has no ladder now (its loft is storage). Bots walk into the village huts (nav). The school is shut on purpose (barred, padlocked).
- [ ] The bunkers at the firebase: walk in through the open back, stand at the firing slit (you can see out standing), crouch by the
  bench; nothing snags, the floor is level with the ground outside. Jump under the ceiling lamp: it is up against the ceiling
  now and your head does not hit it. The FDC's CONEX doors and the GP tent's flap are shut on purpose; the plotting table on the FDC
  porch leaves a walkway beside it.
- [ ] Vehicles and wrecks (T-54, M113, M35, Ural, BM-21, C-123 engine, gun tent): rub along their sides and walk under the truck
  beds: you meet the drawn shape, not a box round it. Lob a grenade at the bridge truss top bracing: it may bounce off the top (known).
- [ ] Fallen logs and supply crates (the aid crate at each flag): you stand on what is drawn; no invisible step.
- [ ] The bridge: walk on and off the deck at both ends: no lip you have to hop.
- [ ] Rocket crates at the T rocket pits: the upper crate sits on the lower one (no gap).

**3. Balance and the AI air war (bots-only server, `bot_quota 14` in the server console, you spectating or alone)**
- [ ] The CT AI Apache flies with its front seat empty and fires its chin gun at infantry and helicopters (console perf line /
  stats: `aiPilotGunTicks` above 0).
- [ ] When an AI helicopter with a door / chin gunner is shot down, the gunner bot leaves the pad and fights on foot or takes a free
  gun at once; he does not stand at the base for the 60-s respawn.
- [ ] A human in the Apache's gunner seat is unaffected: the chin gun is the gunner's when the seat is taken. A human **flying**
  the Apache gets a bot in the front seat (as before mv-1.0; the solo rule is only for a bot pilot or an empty Apache).
- [ ] Over a few rounds with bots only: does T still win most rounds? (The simulation says about half to 56 %.)

## Playtest 4 checklist (overhaul 2, mv-0.9, 16 Dec 2026)

What changed and why: [OVERHAUL_2.md](OVERHAUL_2.md) (your 14 points, one row each). Before you start:
- `version` in the console says **mv-0.9**.
- The compile list in OVERHAUL_2.md is all compiled (the map is a full compile).
- The console is logged to a file (`-condebug` or `con_logfile`).

Report only what fails. The number in brackets is your feedback point.

**1. Load and the world (alone, `map mg_monsoon`)**
- [ ] No Panorama css / layout error at load; no `[mv]` script error lines.
- [ ] (9) No bomb-site markers, no plant zone, no C4 anywhere.
- [ ] (12) Dikes, mounds and berms around the paddies look matte dirt, not glossy; paddy water and puddles in hollows still look wet.
- [ ] (13) The waterfall at the east end of the wide upper river (west half of the map) shows falling water scrolling **down**, no
  pink/black checker. If it runs sideways or up, say so (one sign to flip).
- [ ] (11) The film look: warm highlights, teal shadows, a light haze; nothing crushed to black in the jungle shade. Enemies at
  3,000-6,000 u still readable. Exposure does not flare going into shade.
- [ ] (11) FPS at the firebase, the bridge and flag C against Playtest 3 (`cl_showfps 1`); any pop-in of low dressing at 3,600-4,400 u.
- [ ] (8) Sandbag walls show their outside from every side and at every distance (the dark inside-out bags are gone).
- [ ] (8) Near flag A and in the village: walk through every hut doorway standing, rub along the walls, climb the haystack. No
  invisible walls 24-44 u short of a wall, no snag at a door. gp_tent and culvert_bunker can be entered.
- [ ] (8) The jump-out pocket at about (2973, 1074) near the temple (`!pos`): can you get out?

**2. Minimap (14)**
- [ ] At default radar zoom and on the big overview (scoreboard): grid lines readable over jungle and paddies, every square's name
  (F7 etc.) in its lower-right corner, A..P along the top and 1..16 down the left.
- [ ] Each flag has its disc with letter and a plate "A  PADDIES" … "E  CRASH SITE" beside it. Standing on flag B puts you on the B disc.
- [ ] `!pos` gives the same square the minimap shows under you.

**3. Tunnels (10)**
- [ ] The T village gallery: from the T camp junction to the mouth in the village west yard (-1000, 2280), standing and crouched.
- [ ] The CT sap: from just outside the firebase wire (2770, -2455) to the crash-site terrace (720, -2760). Tightest spot 76 u at its
  firebase mouth. The 3 fighting positions beyond the crash-site mouth give cover and nothing snags.

**4. Aid stations (7)**
- [ ] Each flag A-E has an aid crate with medi-shots on the lid (B on the bank beside the bridge, D in the temple court 560 u from
  the pole). Walk onto it at a flag your side holds: a medi-shot, a toast, then the prompt "next medi-shot in n s" and the
  grey HUD pill counting down from 60 (green MEDI-SHOT READY when ready).
- [ ] Nothing at an enemy or neutral flag's crate; E at the arms rack still cycles kits.
- [ ] Take a flag with a friend: each of you gets a medi-shot.
- [ ] Hurt bots standing in a circle their side holds recover health about once a minute.

**5. Classes and skins (4, 6)**
- [ ] `!class`: a popup low at the bottom centre lists 6 classes, your own lit amber, nothing cut off at 1080p, and it is gone after
  about 6-8 s. **Nothing in chat.** `!class sniper` shows the sniper card.
- [ ] Each class wears its own model per side (T: NVA soldier / Viet Cong; CT: woodland soldier). No CT player is ever in the white
  shirt and tie.
- [ ] CT sniper: the stock SEAL boonie agent (ctm_st6 or ctm_diver) with normal-size weapons, correct first-person arms and ragdoll. If
  not, report it (`CONFIG.SKINS_STOCK = false` turns them off).
- [ ] `!uniform` says "UNKNOWN COMMAND" (removed 22 Dec) and changes nothing.

**6. Helicopters: one a side, sounds, the Apache view (1, 2, 3)**
- [ ] Only the Mi-8TV with pods (T pad 3) and the Apache (CT pad 1) exist; the other pads are empty but still repair and re-arm.
- [ ] A shot-down helicopter is back on its pad after 60 s. A bot pilot does not stand waiting on a wreck.
- [ ] Apache cockpit view (F toggles): the camera just ahead of the windscreen, nose low in view, no clipping at speed or in banks.
- [ ] Sound from cold: turbine start, then the rotor loop (no click at the wrap), the cockpit loop inside, a spool on a collective
  pull, the shutdown when the engine stops. Low-RPM horn and overtorque beep audible over the cabin.
- [ ] Rotor heard close, at about 2,500 u and across the valley (6,000 u+): blade slap still there at range.
- [ ] Guns: a held burst is separate rounds, not a buzz, nothing cut off. M230 deep, A-12.7 and the emplaced guns cracking, PK and M60
  lighter. Is the emplaced gun better than Playtest 3's?

**7. Missiles and guns (2)**
- [ ] Both helicopters: MOUSE1 rockets, MOUSE2 a gun (the Apache's chin gun, the Mi-8TV's A-12.7 nose gun), SHIFT + MOUSE1 a missile
  (4, the helmet line shows "MSL n").
- [ ] Hold SHIFT with the enemy helicopter near the centre of view: MSL SEEKING and an amber diamond on it, a seek tone; after about
  1.2 s a red box, blinking LOCK - FIRE and the lock tone. The mark sits on the target (16:9 and 4:3 if you can). Off screen: an edge
  chevron.
- [ ] Fire locked: the missile homes and hits (about 70 hp). The target's pilot sees MSL LOCK and then MISSILE on his warning lamps.
  Can a target break it by diving behind a ridge?
- [ ] Fire with no lock: the missile flies to where your crosshair is and follows it as you move it.
- [ ] Land on your pad: the rails re-arm one missile at a time ("PAD: MISSILES n/4", about 40 s for 4).
- [ ] Bot pilots use missiles on your helicopter only after holding you in front of them, not instantly.

**8. Pilots (5)**
- [ ] A pilot deploys with the Five-SeveN (US) or Tec-9 (PAVN) plus a medi-shot. After landing and getting out, or bailing out, both
  are still there, and the medi-shot survives a door-gun seat too.

**9. Emplaced guns (balance)**
- [ ] Two new free guns: a DShK at flag A (about (-2850, -780)) and an M2 on the north bank at B (about (-459, 918)). The bridge M2,
  the temple DShK and these two can be manned only by the side holding their flag (either side while it is neutral); the gunner is
  pushed off with a toast when the enemy takes it.
- [ ] Firebase M2s firing at men at D / E (about 2,800 u) do about a quarter damage; helicopters still take full damage.
- [ ] Balance feel: does T still lose most rounds? (The simulation says T now wins about 40 %.)

**10. Fix pass (after the review of overhaul 2; same build mv-0.9)**
- [ ] (2) Missile keys: SHIFT + MOUSE1 with nothing locked fires **rockets**. Nose on an enemy helicopter: `MSL SEEKING`, then
  `LOCK - FIRE` after about 1.2 s; SHIFT + MOUSE1 then fires a homing missile. Looking at a helicopter off to the side with SHIFT shows
  `NOSE ON TARGET` and never locks. The mouse still turns the nose while seeking.
- [ ] (2) Double-tap SHIFT: toast and seat line `MSL ARMED`; MOUSE1 then fires a wire-guided missile to the crosshair point, no rockets.
  Double-tap again: rockets back. Aiming more than about 60° below the nose: `TOO STEEP`, no missile spent. A shot about 40-50° down from
  a hover lands on the crosshair point.
- [ ] (2) A locked missile at a helicopter 20-30° off the nose turns onto it and hits; none ever leaves backwards.
- [ ] (1) Start-up: the turbine start, then the rotor loop fades in about 3 s later, never both loud at once. Get out on the pad: the
  shutdown spool-down starts at once and the rotor loop stops with it. After a round restart, no spool-down sound on the pads.
- [ ] (5) If the server refuses the Five-SeveN / Tec-9 (weapon restrictions), a pilot out of his helicopter still holds the normal pistol.
- [ ] (7) The aid pill is hidden while you carry a medi-shot and when your side holds no flag; it shows the countdown / READY otherwise.
  At flag D (the temple), walk round the medical crate: no slot behind it that you have to jump out of.
- [ ] (10) In the tunnel galleries between lamps you can see an enemy at 15-20 m (exposure lifts up to 2.0 there); coming out of a
  mouth the valley is not blown out for long.
- [ ] (12) Along the paddies, no straight grass / mud lines every 512 u (about 13 m) across the dikes.
- [ ] After switching team you wear the new side's class uniform, never the other side's.

## Playtest 3 checklist (overhaul 1, mv-0.8, 16 Dec 2026)

What changed and why: [OVERHAUL_1.md](OVERHAUL_1.md). Before you start, check three things:
- `version` in the console says **mv-0.8**.
- The compile list in OVERHAUL_1.md is all compiled.
- The console is logged to a file, for example with `-condebug` or `con_logfile`: playtest 2's Panorama error left no log on disk.

Report only what fails.

**1. Load (alone, `map mg_monsoon`)**
- [ ] The client console shows no Panorama css or layout error at map load, and every HUD panel appears. If there is an error, copy its
  exact text into the report (the fix pass could not see it; `!nohud` is the stop-gap).
- [ ] Prep: everyone is held in the briefing room for 10 s (later rounds 15 s). Check:
  - The ROUND n announcement and the briefing countdown "ASSAULT IN n" are shown.
  - MOUSE1 / MOUSE2 cycle the class; R cycles the deploy point.
  - At the end: "ASSAULT BEGINS" with the two sides' calls (US bugle / PAVN horn) about 3 s apart, not over each other (the order
    alternates by round), and everyone deploys at once.

**2. Objectives and rounds**
- [ ] The objective strip is always up: letters, names, rings filling in the capturing side's colour, the phase and clock tab, and the
  YOU caret under your side.
- [ ] Alone at Bridge or Temple: the flag captures in 15 s.
- [ ] Two of you, one enemy inside: it still captures, at one man's speed. One against one: the bar stands still. More defenders: the bar falls back.
- [ ] CAPTURED / LOST announcements pop (and replay on back-to-back captures). The US and PAVN capture calls sound clearly different and
  are heard map-wide. No capture line in chat.
- [ ] The new 400-u pole and cloth read from across the valley. The US and NLF skins match the owner. The cloth climbs smoothly and
  clips nothing.
- [ ] The zone stakes read as the capture edge at A, B and E. At C and D (5 and 2 stakes) stepping into the circle shows the toast
  "D TEMPLE" once: is that enough, or do the terraces need stakes or a rope?
- [ ] Capture flag A and E: the cloth comes down to its low pose and goes up again without passing through the supply crate.
- [ ] `!nohud` sends help and capture lines to chat, `!hud` brings the HUD back.
- [ ] Die: the briefing card says "REINFORCEMENTS IN n". Teammates killed close together deploy together; waves come 6-10 s apart, 4 s more for a side that holds three flags.
- [ ] Round end (`mp_restartgame` or run the tickets out):
  - VICTORY / DEFEAT with tickets, flags, a top-5 list and your own line.
  - The screen stays up beside CS2's round-end panel until the new round, then ROUND 2 starts in prep.
  - Spectators: an announcement or the help popup goes away on its own.

**3. Help and chat**
- [ ] `!help` (again: its next page), `!help 2`, `!help 3`: a small popup with 5 lines, which times out. Nothing goes to chat. `!controls` works on foot and in
  a seat. `!pos` shows as a toast.

**4. Helicopters, pilot (`!air`)**
- [ ] The cockpit view is the default. Check the eye point:
  - Mi-8 (178, 22, 118); Apache (58.6, 0, 110.5).
  - No clipping into the cabin; the canopy and frame are not cut by the near clip.
  - The view is smooth while moving.
  - F switches to chase and back.
- [ ] Helmet sight:
  - Cockpit view: the world stays level on screen (the camera cannot roll) and the canopy tilts around it. Is that acceptable? The
    ladder stays level with the view; the bank scale's pointer at the top shows the bank. Chase view: the ladder rolls with the airframe.
  - No jump of the ladder or the attitude ball when rolling through inverted or past 180°.
  - IAS, ALT, VSI, the TQ / NR / COL bars and the slip ball read sensibly.
  - It is legible over bright sky and dark jungle.
  - The warning lamps blink (OVERTORQUE, LOW RPM, VRS, PULL UP).
- [ ] Flight feel. SPACE / CTRL hold the collective where you leave it; W / S / A / D are rate cyclic with SAS; the mouse acts as the
  pedals; SHIFT is free look; SHIFT + SPACE / CTRL is fine control. Above ETL, tap W to about 15° nose down and let go: the nose
  should stay there (trim) for a steady cruise. Report on:
  - Lift-off at about 55-70 % collective.
  - Top speed.
  - The landing window: sink under 200 u/s, speed under 150, tilt under 12°.
- [ ] R hover hold: holds position and height; WASD cancels it; CTRL under hold lets you down gently.
- [ ] Engine out, pilot gone (bail out at height): the autopilot keeps the collective down and cushions; nobody can board the wreck.
- [ ] Engine out (let the airframe be shot to 0 at height): collective down, flare and cushion. A touchdown under about 360 u/s sink is
  survivable. The crew is put out and the airframe scuttled about 12 s later; the kill goes to the last hitter. Is it learnable?
- [ ] Mi-8 slick nose gun slews ±25° / +10° / −40°. A target 30° below and 15° left of the nose can be hit.
- [ ] Gun pip, rocket CCIP, flight-path marker and bore mark sit on the target, at 16:9 and 4:3. The edge arrows point the right way.

**5. Helicopters, door gunner**
- [ ] The camera is behind the door gun: Mi-8 (119, 24, 76), Apache front seat (114, 0, 92).
- [ ] You hold an empty RPD (T) or M249 (CT): it shows in first person, with no dry-fire sound spam. It is gone after `!swap` to a
  rider seat and after getting out.
- [ ] Rounds land on the reticle. The reticle shows `limit` at the arc edge and `hot` on overheat or reload.
- [ ] Swinging the knife or the dummy gun from a seat does no damage.
- [ ] Press MOUSE1 with the held gun (0 rounds): if CS2 switches to the knife, the gun comes back within about 0.2 s. Press G: the gun
  is not dropped for others to pick up (a new one comes back). If no held gun shows at all under the camera, say whether the door-gun
  prop in front of the camera is enough.

**6. Emplaced guns (M2, DShK, quad .50)**
- [ ] You stand at the grips on the ground, not floating or sunk, and walk round behind the gun as it traverses. Next to a wall or
  sandbags you stop where the wall is (no clipping into it) and the gun still turns. On E you are put back at the seat spot.
- [ ] Other players see an M2 or DShK gunner. You do not see your own body in the sight camera. The quad .50 gunner is invisible and
  holds only the knife.
- [ ] Reticle and bore pip: the impacts agree with the screen centre inside the cone. The reticle shows `limit` past the arc. No
  near-plane clipping into the receiver at 42-46 u back.

**7. Classes** (mv-1.4: four classes, INFANTRY / SNIPER / SUPPORT / PILOT; ASSAULT, RTO and AT are gone: Playtest 8, S3)
- [ ] SUPPORT: crouched and still with the M60 / RPD shows DEPLOYED; MG damage to enemies is ×1.2.
- [ ] ASSAULT and SNIPER get their granted weapon within the class limits (1 per 4, 1 per 8). With the class full, a man who picked it
  earlier is put back to RIFLEMAN at deploy, and a rack refuses the kit. After a team switch you start as RIFLEMAN.
- [ ] RTO and AT work as before.

**8. World and FPS**
- [ ] The tunnels near the T camp:
  - Walk in and out of all three mouths, standing and crouched.
  - Go through J1 and the cross-cut, and into the chamber's west door.
  - Nothing should catch your head and no slope should slide you back.
- [ ] Fades: ferns and low grass go at 2,400-3,200 u in the fog; elephant grass, reeds and bushes only at 8,500-9,000 (fix pass: a
  man hiding in them must stay hidden from a door gunner or a scope); far banyans fade at 6,500-7,500. Say whether anything pops, or whether
  nothing fades at all, which would mean CS2 ignores the keys.
- [ ] FPS against playtest 2, in these places:
  - The CT firebase looking west.
  - The bridge.
  - Flag C.
  - Also with `r_drawparticles 0` and `r_shadows 0`.
- [ ] Elephant grass (t17 / t21 copies) looks the same as before: height and lighting.
- [ ] 64 players (or `bot_quota 64` to fill): no packed-entity overflow on the HUD layout entity. The perf log line shows the HUD calls per
  tick.

## Playtest 2 checklist (the playtest 1 fixes, 13 Nov 2026)

The build after playtest 1: script **mv-0.7 (13 Nov 2026, playtest 1 batch G: era weapons, requisition, armory)**, map build stage 5
(docs/BUILD_LOG_1.md "Stage 5"). Every line below is **compiled** or **simulated** only; each is something only CS2 can confirm. The
records behind them: docs/FIX_PT1_S.md, FIX_PT1_W.md, FIX_PT1_G.md, FIX_PT1_P.md (finding numbers from docs/PLAYTEST_1.md in brackets).
Do this section first, then go on with the rest of the file as before. Report only what fails, with `!pos` for anything about a place.

Script start:
- [ ] Console on load names `mv-0.7 (13 Nov 2026, playtest 1 batch G: ...)`. An older version means a stale `.vjs_c`.
- [ ] The HUD stays up for everyone, including a player who joins while the round runs and the host. The per-minute `[mv] perf` line
      shows `HUD failures 0` or a small number, and flag owners / progress (finding 1).

Flags and capture (findings 1, 6):
- [ ] At map start every flag hangs white at the foot of its pole. Stand at a pole alone: the on-foot prompt reads
      "CAPTURING B BRIDGE 45 %" (rising), the owner's cloth runs down over the first half and yours runs up over the second, changing
      colour only at the foot. The capture takes about 15 s alone. A chat line announces it with the flag count. With an enemy in the
      circle the prompt says "CONTESTED"; standing on your own flag, "HOLDING".
- [ ] The cloth slides between poses (0.3 s fades) and reads as a flag being raised, not jumping; at the foot it is clear of the
      cairn and sandbags.
- [ ] `!help` (also `!commands`, `!cmds`, `!?`) shows the command card on the HUD and 5 lines in chat; `!controls` / `!keys` lists the
      keys for your seat, gun or battery; an unknown `!word` gets no answer (since 23 Dec).

Helicopters (findings 2, 4, 5):
- [ ] Apache rotors turn on take-off and spool up / down (the script fires `SetAnimationLooping spin` and `SetPlaybackRate`).
- [ ] The Mi-8 (both kinds) is solid from every distance and angle, no see-through hull panels at range; its shading looks right.
- [ ] Weapons: Apache pilot MOUSE1 rockets, and MOUSE2 the chin gun while the gunner seat is empty; Mi-8 slick pilot MOUSE1 nose
      machine gun; dirt puffs where rounds land; tracers every 2nd round; the gun / heat box on screen for a pilot gun; a toast that
      says why a trigger does nothing (on the ground, rockets empty, gunner has the chin gun). The seat card on boarding.
- [ ] Pilot guns feel usable (gimbal, rate of fire) and are not overpowered in a human match.

Sound (finding 7):
- [ ] The emplaced guns (bridge M2 and others) play CS2's own M249 report, one per round, loud enough at the bridge and not tinny.

World (findings 8-15):
- [ ] Tunnels: each entrance is a rounded cut with a lip and spoil heaps, a steep walkable shaft with log treads, no blocky pit; the
      ground patch meets the terrain with no seam or lighting step; galleries are smooth ovoids with timber frames that touch wall,
      floor and roof; no floating arches. Bots get through the shafts.
- [ ] Spawns: no T spawn (or any teleport point) stuck in the battery berms, the temple terraces, the temple DShK seat or the tunnels.
- [ ] Lighting: no hard horizontal line across the grass, reeds and rice near the river, and no pale band on the lower trunks of the
      palms and slim trees.
- [ ] Temple vines lie on the stone (tower cornice, gate, wall copings, east architrave): no vines hanging from poles in the air;
      the leaf cards' alpha looks right.
- [ ] Sandbags: the full-height walls at the bridge's south bank, the gun pits and the quad .50 ring look like filled bags laid in
      bond (GMod bag texture on each bag), follow the ground with no floating courses or gaps, work as cover, and their LODs hold
      up at distance.
- [ ] Water: you wade in the shallows and fords and swim in the deep channel (about 120 u); splashes; the river surface looks right
      from above and below; the underwater tint and exposure under the surface; no hard edge where the river crosses a light probe
      volume. The paddies are shallow water you walk through. Swim the whole river (upper reach above the fall too), the marsh and
      the oxbow: no stretch where you drop through to the bed as if there were no water (the volumes are now built from many
      pieces; a gap between pieces would show as a dry spot). No visible seams on the surface between the pieces.
- [ ] FPS looking along the river from the bridge and from the marsh edge (`cl_showfps 1`), compared with looking away from it: the
      water surface is now 482 separate pieces.
- [ ] Bots cross at the three fords and do not get stuck at the deep channel; they still reach flag B under the bridge. FPS with
      bots: the nav is 13,739 areas now (12,597 in playtest 1); send the `[mv] perf` line and FPS with 14+ bots.

Weapons and requisition (finding 19, batch G; mv-1.4 replaces REQ, the SKS / M16A1 / M14 kits and the shotgun / carbine unlocks: Playtest 8, S2):
- [ ] Each side spawns with its era kit (US M16A1 / M60 / M79 / M14 / M1911, NVA AK / RPD / RPG-7 / SKS / TT-33 by class); the
      M1911, M14 and M21 models look right in first and third person with the stock animations (hands, op-rod handle, magazine on the
      reload). CS2's own kill feed still names the stock weapons (SCAR-20 for the M14): expected.
- [ ] REQ points: the REQ row on the HUD rises with kills, assists and captures. At a kit station, HOLD E (F until playtest 10) opens the armory card,
      even on a quick tap; `!armory` too. The frag pouch (one HE + one smoke), shotgun, carbine and sniper unlocks work; at most 1 in
      8 players has a sniper rifle at once.
- [ ] The M79's lob feels right; bots buy and use the frag pouch, scoped rifles and shotgun.
- [ ] A player who leaves and rejoins keeps his REQ (by name).

Props (findings 16-18, batch P):
- [ ] Prop textures are sharp up close: huts, the temple tower and gate, bunkers, tents, crates (was blurry and smeared). The
      thatch roofs read as layered thatch with fringes.
- [ ] Hay: rice-straw stacks, woven rice baskets and the ox-cart load look like straw, not plastic.
- [ ] Temple: the seated singha lions and the seven-headed naga balustrades look like weathered Khmer stone; their LODs at distance.
- [ ] FPS and VRAM: texture memory of the placed props rose from 338 to about 550 MiB. Watch FPS at 64 players and report VRAM if you
      can see it.

## Check these first (new since mv-0.1, none of it seen in CS2)

Script (review pass 2 and round 3; only CS2 can settle these):
- [ ] Console on load: `[mv] mg_monsoon script mv-2.11 (27 Dec 2026: ...) - flags 5`. An older version string means a stale `.vjs_c`: recompile the `.js`.
- [ ] `[mv] points: ... uniforms cached N`, N above 0 in a private build (0 in a public build): note N. Private build: every class wears the
      uniform of its list (docs/SKINS.md); first-person arms look normal. Report
      two-handed weapons clipping into the chest (the conversions' torsos are bulkier than a CS2 agent's).
- [ ] Once a minute: `[mv] perf: X ms/tick avg, Y ms max, N ticks, H HUD calls/tick, P players (h human), F flying, ...,
      HUD fails 0, HUD pack x.x KB max (...), 8 copies, errors 0, top ...`. (The old `[mv] script time ...` wording is gone.) Send the line at the highest player count you reach.
- [ ] **Leaving players (`IsConnected`).** With bots on and an AI pilot flying, kick that bot (`bot_kick <name>`) or lower the quota.
      Expect another bot to take the AI pilot role within a few seconds, and nobody "owning" the empty helicopter for the rest
      of the round. Also: a bot that dies and respawns keeps its AI role (its helicopter / gun is not handed round every death).
      A human who disconnects from a gun or helicopter: the seat is free again for others.
- [ ] **Joining mid-round (`OnPlayerActivate`).** Join a running round (second client, or `retry`). Expect the briefing card and the
      whole HUD on screen once loaded, no empty boxes. After a round ends and restarts: no empty banner, toast or info panel left.
- [ ] **Bot takeover (`OnBotControl`), take and release.** Spectate a bot that is flying, gunning or crewing a battery and take
      it over, if CS2 offers it on this server. Expect: the bot's body full size and free to move, you play it as infantry where it
      stands, its helicopter / gun / board seat free. When that body dies (or the round ends), you are back to your own player
      and the bot rejoins normally. Report a shrunk or frozen body, a view stuck in the helicopter, or the takeover not offered.
- [ ] **Bots follow the flag plan.** Bot-only match (`bot_quota 24` in the server console, you spectating): bots of both teams spread over several flags
      rather than all running to one; CT bots go for B and C as well as D / E; every flag changes hands at least once in a round.
      Send the five flag owners at 5 and at 10 minutes. (The plan's own counters, `__mvDebug.stats.botGoals`, exist only on the
      mock engine; nothing prints them in CS2, so this check is by watching.)
- [ ] **Hot rotor on the pad.** An AI helicopter back on its pad for repair keeps its rotor turning and its engine sound running,
      then lifts off about 4 s after the repair with part of its rockets.
- [ ] **Pilotless helicopter over the river.** Bail out (or let a bot pilot be kicked) over the river: the empty helicopter
      should hold height and creep toward its pad, not drop into the water.
- [ ] **Helicopter fetched home.** Get killed in the air, redeploy on your pad: the empty helicopter that landed in the field
      comes back to your pad after about 3 s.
- [ ] **A bot flies your side's only helicopter.** Earn the seat (take a flag), say `!pilot` at your pad: `HELICOPTER INBOUND`, the bot brings it
      or gives it up. Anywhere else you read `PILOT: AT YOUR PAD` and are **not** teleported.
- [ ] **Bots are the server's.** `map mg_monsoon` with `bot_quota 0` in the cfg: no bots, `!bots 10` in chat does nothing. `bot_quota 10` in the middle of a round: they run
      about as soldiers; in the next round they fly and man guns. `bot_quota 0`: gone, the helicopters and guns are free.

Map (world passes 2 and 3, compiled, never looked at):
- [ ] Bots on the nav: bots walk the bases, flags, roads and the two routes (the west ford from the T camp to the paddies; CT's
      route down the north-west flank and across the river to the temple). Bots standing still in the jungle, the marsh, on karst
      tops or behind the waterfall should be re-deployed after about 20 s. Report a bot stuck longer, with `!pos`.
- [ ] Temple ghat: the landing and the two flights of steps from the river up to the temple's south stair are walkable both ways.
- [ ] Temple: six lions in three pairs at its gates (Playtest 8, W4), the DShK on the central terrace.
- [ ] Village: the market lane with three stalls, two climbable drying platforms, no hut roof you can stand on. The one known
      small pocket at about (-1064, 1976): you can jump out.
- [ ] Firebase gate: the culvert bunker and the M113 outside the wire: you cannot climb onto the M113 and get stuck.
- [ ] FPS at 64 players: on a server with 64 (or the most you can get; `bot_quota` for the rest), `cl_showfps 1` looking across the
      valley from the firebase. Send the number and the `[mv] perf` line. VRAM if you can see it: the elephant grass is 109 MB of
      the map's 206 MB of aggregate vertex data.
- [ ] 3D skybox in game: the skyline from the CT firebase, the bridge, and a helicopter at the map edge. Is the front row of trees
      thick enough, do the far tree cards read as jungle (not flat billboards), is every karst tower base visible, no dark hedge
      line floating in the air? FPS looking at the valley sides compared with looking at the ground.

## A. Build log (before launching)

`C:\source1\cs2port\logs\mg_monsoon_assets.log` and `mg_monsoon_build.log`. Send the lines, not a summary.

- [ ] Assets: no `FAILED - these materials did not compile`. If there is one, send the list under it.
- [ ] The three hand compiles (`mg_monsoon.xml`, `.css`, `.js` with `resourcecompiler -f -i`) each print a compiled line and no error.
- [ ] Map: `OK in N min - mg_monsoon.vpk moved to ...`. Send N.
- [ ] Search the map log for `DELETED`. Expect none. Send every line that has it (the prop or entity name matters).
- [ ] Search for `Error loading resource`, `missing material`, `ERROR`. Send the lines that name a `.vmdl` or `.vmat`.
- [ ] Send the numbers from `Charting N unique meshes` and `Packing N UV charts`, and say whether the bake stayed at 2048.
- [ ] No `OUT OF MEMORY` / `FATAL ERROR`. If there is, send the 20 lines before it.
- [ ] Nav mesh area count (`Nav mesh (v36/1) loaded with N nav areas`): mv-1.4 had 22,467; far above that means the NONAV boxes did not apply. Send N.
- [ ] The 3D skybox is built by its own line, `build_maps.ps1 final "mg_monsoon mg_monsoon_3dskybox"`: its log ends
      `OK in N min - mg_monsoon_3dskybox.vpk moved`, about 56 MB.

## B. Hammer

- [ ] `maps/mg_monsoon.vmap` opens without an error dialog. Expect a river valley about 12800 x 10240 units, a hill base in the
      south-east, a jungle camp in the north-west, a lobby room below the map.
- [ ] `mv_script` (point_script) and `mv_hud` (custom_hud_layout): the file fields are not red.
- [ ] No ERROR models, no pink materials in the 3D view. Fly over both bases and the five flags.
- [ ] Double-sided sheets, each from both sides (black speckle or one side missing = fail): the flags on the flag poles,
      parachute silk at the crash site, the big tents, vine curtains, the supply crate tarps.
- [ ] Firebase bunkers (since the collision track the floor is on the ground, no terrain cut): no ground showing through the plank floor, no gap at the walls.
- [ ] The three tunnel mouths (camp, toward the paddies, toward the village): ramp meets ground, no see-through crack, about a 6-unit step.
- [ ] The Apaches on the firebase pads: standing on the pad, not sunk or floating, not wider than the pad by much. Send a screenshot.
- [ ] The Mi-8s on the T pads (no nets over them now): rotor and tail rotor props sit on the hubs; wheels on the ground; on pad 2
      the tail boom overhangs lower ground (known).
- [ ] Private build: the M102 tubes sit on their trunnions, the M2 / DShK guns on their pintles behind the sandbag horseshoes, the
      M35 sits on its axles (it has no wheels, by design), the PBR floats at the marsh.

## C. First run, alone (`map mg_monsoon`, with `bot_quota 0`)

- [ ] Console: `[mv] mg_monsoon script mv-2.11 (27 Dec 2026: ...) - flags 5`.
- [ ] Console: `[mv] points: spawns 16/16, helicopters 1/1, guns 3/2, mounts 11, uniforms cached N` (N is 42 in this private build, 0 in a public one)
      and `[mv] round 1 start (...)`. Send the line if any number differs.
- [ ] No `[mv] missing entity <name>` lines. Send every one.
- [ ] No `[mv] error in ...` lines, ever, in any section. Send every one with what you were doing.
- [ ] You spawn in the briefing room with a class menu you can click, a card with class and weapon, `DEPLOY: BASE` and `ASSAULT IN 10`.
- [ ] Click `DEPLOY` (or R once the pointer is gone): the deploy line steps on. Before your side holds a flag there is only BASE.
- [ ] At zero you are at your base, a banner shows and fades, weapons in hand: INFANTRY has a Galil AR (T) or FAMAS (CT), pistol, medi-shot.
- [ ] HUD in place and nothing overlapping CS2's own HUD: objective bar top centre under the round timer (five flag badges, two
      ticket numbers and bars, a clock); one line on the left under the radar with class and weapon; nothing of ours over the chat (bottom left) or
      the kill feed (top right).
- [ ] The radar shows the valley and your arrow is where you are (stand on the bridge: the arrow is on the bridge).
- [ ] Loading screen showed the map's own slides (eight) and the map icon.
- [ ] After a minute: `[mv] perf: X ms/tick avg, Y ms max, ... 1 players (1 human), ... errors 0`. Send the line.
- [ ] `!roles` shows a card on the right; `!pos` shows a position and a grid square on your screen for 8 s (in chat only after `!nohud`).

## D. Infantry

- [ ] Arms rack at your base: prompt `E  MACHINE GUNNER` (the next kit). E changes kit and weapons. `!rifle`, `!mg`, `!sniper` do the same.
- [ ] The launcher is the bots' alone (no ANTI-TANK class): `!at` just picks INFANTRY.
- [ ] Fire mission: only after five kills in one life ("Fire mission killstreak" above). Then look at open ground more than 400 units away, hold E: a bar
      `FIRE MISSION` fills in about 1.2 s, a ring marks the ground. Report if E opens something else or the bar never starts.
- [ ] Flag capture: walk to flag B (on the bridge deck). Expect CAPTURING under the B badge and a ring that fills,
      the flag pole's flag to change to your team's colour when it completes (about 15 s alone), a horn sound, and the badge colour to change.
- [ ] Killed and respawned: `!spawn b` while your side holds B, then die. Expect the next deploy at B (the card says so), with your side's next wave, 5 s or a little more.
- [ ] Guard tower at the firebase: can you climb the ladder and stand on the platform? (Known suspect: 50 units of headroom.)
- [ ] Temple tower and its stairs: climbable, no invisible wall on the stairs.
- [ ] Tunnels: walk all three portals to the chamber. Lit by lamps, no black void, no getting stuck, no falling through.
- [ ] River: wade across at the bridge ford, at A and at the marsh. You never need to swim. Anywhere you get stuck: `!pos`.
- [ ] Karst towers: try to walk up one from the ground. Expect an invisible wall. Report if you can climb one.
- [ ] Map edge: walk into the jungle at the edge. Expect an invisible wall before the terrain ends, never a fall out of the world.

## E. Helicopters (take a flag, then `!pilot` at your pad or while dead)

Only a PILOT takes the pilot seat; `!air` is the same word. Keys (`!controls` in the seat): SPACE / CTRL collective, it stays where you leave it; W / S nose, A / D bank, mouse = pedals; SHIFT free look;
MOUSE1 a rocket (4 a pad visit), at a LOCK the missile; MOUSE2 the gun; R hover hold; F cockpit / chase view; E out. Flight model: [HELI_SIM.md](HELI_SIM.md).

Do the CT Apache first, then switch team and do the T Mi-8.

- [ ] You deploy beside the pad, `E  FLY` puts you in; the view is the cockpit, F the chase camera; your own player model is not visible.
- [ ] Rotors: Apache blades start turning (animation); Mi-8 rotor and tail rotor props spin and stay on their hubs, on the pad
      as well as in flight.
- [ ] Mi-8 seats (they were measured from the model, never seen with a player): the pilot in the left cockpit seat, the door
      gunner at the open left door, riders on the cabin floor; nobody sticking out of the fuselage. Rockets leave from the six pods
      on the outriggers (the Mi-8TV; it is the only kind of Mi-8 on the map now).
- [ ] SPACE lifts off about 2 s after the start from cold. R holds the hover (no drift up or down after 2 s).
- [ ] Mouse turns the nose; W tilts the nose **down** and moves forward; A / D roll **toward** the side you move to.
      Report a tilt that goes the wrong way (which key, which way).
- [ ] The Apache's nose points where you fly (not sideways or backwards). Same for the Mi-8.
- [ ] Camera: smooth at speed, no jitter, never inside the helicopter or under the ground. Report jitter with rough speed.
- [ ] Helmet sight: the ladder stays level with the world, speed, height and climb read sensibly, heading 000 is north (toward the village from
      the bridge). Screenshot in a banked turn.
- [ ] Gunner and riders (not the pilot) have the dash, bottom centre: the horizon card rolls and pitches with the helicopter; the airspeed, height and
      climb needles move the right way (climb = clockwise from 9 o'clock).
- [ ] Fly into a tree and a karst tower slowly: expect damage on the airframe bar and a bounce, not flying through. Fly through the
      bridge truss: report what happens.
- [ ] Land on flat ground level and slow: it settles on its skids / wheels with no damage, E gets you out next to the helicopter (not inside it, not under the map).
- [ ] Land hard or tilted: crash damage. At 0 health: spin, fall, explosion, you die, a wreck and smoke stay about 40 s, a new
      helicopter is on the pad 60 s later.
- [ ] Back on your own pad for 8 s: airframe bar full; 4 rockets again after 20 s.
- [ ] Both sides: MOUSE1 fires one rocket a press, left and right pod in turn (not from the middle of the fuselage), the counter goes 4 to 0,
      rockets explode on the ground.
- [ ] Fly out of the map on purpose: the nose is turned back; far outside destroys the helicopter. No way out of the world.
- [ ] Second player (or ask a friend): E at the landed helicopter boards (prompt `E  GUNNER` or `E  RIDE`); the gunner's
      camera looks along the gun, MOUSE1 fires tracers, the heat bar fills and the gun stops when it is hot. `!swap` moves to
      a rider seat. E at low hover = fast-rope: placed below the helicopter, lands unhurt. E from high up = fall damage.
- [ ] Riders on the Apache's stub wings: do they look attached while it flies, or do they lag / jitter? Screenshot from outside.
- [ ] Shoot an enemy helicopter with a rifle from the ground: its health drops (the pilot sees the bar fall). If rifle fire
      does nothing while the mounted guns work, say so: that is the bullet-impact question in section N.
- [ ] Shoot a teammate's helicopter and stand under a friendly one landing: nobody inside takes damage; console may print
      `[mv] blocked N damage to aboard ...` (expected).
- [ ] Helicopter rotor sound follows the helicopter and is audible from about a third of the map away; it stops when the engine stops.

## F. Artillery (walk up to a gun; no role)

- [ ] Any class: walk into a CT pit / T berm. Prompt at the gun `E  AIM GUN`; nothing at the ready rack. Nothing else on screen.
- [ ] Jump the pit wall from outside and from inside (CT sandbags 27 u, T berm 26 u): it should clear, with no invisible wall above
      it. Walk out through the front and the back openings. Report any spot you stick on.
- [ ] E at the gun: the sight opens (top-down map); weapons put away (`!controls` lists WASD, R, MOUSE1). The sight
      shows four fields only: state, round, range (M), missions waiting.
- [ ] Wait at the sight: the gun loads itself (T: a rocket on the rail every 4 s up to 4; CT: a shell every 5 s), with the load sound
      if the map has one.
- [ ] MOUSE1 once: the gun barrel **visibly turns and elevates** toward the reticle (look from outside with a second player), then
      fires by itself when laid: recoil, muzzle effect, shot across the map, whistle, explosion, an impact mark on the sight.
- [ ] A second player at the same gun: E at the rack, E at the breech: the round is loaded at once (prompt `E  LOAD`). He cannot
      take the sight while you sit at it.
- [ ] Two players at two guns aim at two different places: each gun fires at its own reticle (Playtest 5: "it seems you plot for all").
- [ ] CT: MOUSE2 at the sight swaps HE / SMOKE (the loaded round too). HE at a target inside 900 u goes as Beehive by itself (flat lay).
- [ ] T: MOUSE1 fires what is on the rail once the launcher is laid; a full rail is four rockets about 0.8 s apart.
- [ ] A fire mission (a five-kill streak, hold E on open ground): the guns fire it by themselves; whoever sits at a sight reads `MISSION` and
      the map square. R steps through the marks; MOUSE1 within 200 u of a mark snaps to it.
- [ ] Counter-battery: have the other team fire; a flash mark shows on your sight about 3 s later, for 12 s.
- [ ] Knock out an enemy gun: toast `ENEMY GUN DOWN`; the man at its sight is put out (`GUN KNOCKED OUT`). Hold E on your own broken gun: `E (HOLD)  REPAIR`, bar
      `REPAIRING`, toast `GUN REPAIRED`.
- [ ] E leaves the sight: normal view, movement and weapons back.
- [ ] Bots (few humans on the server): a bot crews an empty gun and fires; sit at that gun and the bot walks off.

## G. Mounted guns

All ten: three M2s on the firebase wall, the quad-50 ring, two DShKs at the camp, an M2 on each bank at the bridge, the DShK on the temple's terrace,
a DShK at flag A. The M2s are our own on the M63 mount now: new collision. The one on the north bank looks into a sandbag wall 130 u away (known).

- [ ] Prompt `E  MAN GUN` standing behind it. E: camera behind the gun, you don't see your body, the gun model turns with the mouse.
- [ ] MOUSE1 fires with tracers and sound; hits kill; about 6 s of fire overheats it (the reticle shows it); 4 s later it fires again; R changes the belt.
- [ ] E leaves and puts you behind the gun, standing, not stuck in sandbags.
- [ ] An enemy cannot man a base gun. A gun near a flag (bridge, temple, A) is for the side that holds the flag, for both while it is neutral; else `HOLD B FIRST`.
- [ ] Each gun's cone covers something useful (not a sandbag wall in the face). Name any gun that is blocked.

## H. Conquest and round end

- [ ] Tickets: a death takes 1 from that team. Holding 3 flags makes the enemy's number blink and fall by 1 every 6 s (4 flags: 2, 5 flags: 3).
- [ ] As many men of both teams inside one flag: the progress stands still; the badge says DEFENDING when one of them owns it, CONTESTED on a neutral flag.
- [ ] Round end by tickets (hold 5 flags, or wait): banner with the winner; console `[mv] round over: ...`. Then **one** of:
      a normal CS2 round end and new round (best); or after 30 s `[mv] no new round 30 s after TerminateRound: firing
      FireWinCondition at mv_params`; or after 50 s `[mv] still no new round: the script restarts its own`. Send which lines appeared.
- [ ] Does the team score on the scoreboard go up for the winner?
- [ ] New round: helicopters back on pads, guns reset, flags neutral, tickets 500, everyone through the briefing room.
- [ ] The 20-minute clock on the objective bar counts down and ends the round at 00:00.

## I. Bots (`bot_quota_mode normal`, `bot_quota 14` in the server console, then `mp_restartgame 1`; you alone on one team)

The map brings no bots. Those there as a round starts fly and man guns; later ones are soldiers until the next round.

- [ ] Bots join both teams, deploy from the briefing room and walk toward flags. They do not stand in the lobby or spawn in the ground.
- [ ] Do bots walk on the roads and valley floor only? Report bots climbing steep slopes, stuck in the river, in the paddies, or
      at a tunnel mouth (`!pos` near them).
- [ ] With you as the only human on your team: within a minute a bot-flown helicopter takes off from each base, patrols, comes
      back to the pad when damaged. Watch one full circuit. Report crashes into terrain, karst or trees (where).
- [ ] The bot pilot's body: invisible / parked in the helicopter, not running around on the pad or shooting from the seat.
- [ ] Bot gunners fire at enemies from helicopters and mounted guns; bot battery crew fires at your marks and at groups of enemies.
- [ ] `!pilot` with a seat (take a flag first): you get the helicopter although the bot had it.
- [ ] FPS with 14 and with 24 bots (`cl_showfps 1`), looking across the valley from the firebase. Send both numbers and the
      `[mv] perf` line. (The sibling map lost FPS with 44k nav areas; the mv-1.4 build had 22,467.)
- [ ] Bots capture flags and tickets drain: a round can end with only bots playing.

## J. HUD details (the constructions with no earlier in-game example)

- [ ] Horizon on the gunner's dash: the card stays clipped to its round window while rolling; no square corners showing.
- [ ] Heading tape: clipped to its window (no tape hanging outside left or right).
- [ ] Bars (tickets, hold, heat, airframe): the fill stays inside the track at every value.
- [ ] Blinking items (bleeding tickets, CONTESTED, RTB lamp) blink; if they are static but visible that is acceptable, say so.
- [ ] Board markers land where they should: lock the reticle on the bridge and check the impact marker is on the bridge on the board.
- [ ] At 2560 x 1080 or 1440 wide if you can: nothing off-screen.
- [ ] Text is readable over bright sky and dark jungle.

## K. Sound

- [ ] Ambience in the valley: cicadas, birds, river, far thunder and guns. Not silent, not deafening against footsteps.
- [ ] Levels against stock weapons: howitzer and rocket fire loud across the map but not painful next to the gun; impacts audible from the other base.
- [ ] The capture / flag-lost horns play for everyone at the same volume: too loud far from the action?
- [ ] No looping sound that clicks once per loop (rotor, turbine, cicadas, river).
- [ ] No sound stuck on after a helicopter is destroyed or a round ends.

## L. World

- [ ] Rain over the five flags and the two bases: visible, and FPS under it compared with outside it.
- [ ] Lightning: a faint flash now and then. Is it also visible in the tunnels and the briefing room? (Expected, tell us if it is distracting.)
- [ ] Fog: thick on the valley floor, clear on the hills; you can still see a helicopter across the valley.
- [ ] 3D skybox: jungle hills and far karst towers continue past the terrain edge with no gap or seam. Frame time looking at
      the valley sides (the skybox's banyans have no cheap far model; past the front row they are 8-triangle tree cards now).
- [ ] Waterfall at the west end: water sheets, foam, sound; cannot walk through the rock.
- [ ] Props floating or sunk on slopes: note the worst ones with `!pos`.
- [ ] Foliage cards with a straight bottom edge showing on steep ground: where it is bad.
- [ ] Grass and reeds do not block bullets or movement; trees do.
- [ ] The firebase bunkers and the French bunker south of the bridge can be entered: anything that looks enterable but is not, name it.

## M. Multiplayer (when two or more people can join)

- [ ] Another player's helicopter moves smoothly for you (no stutter) and its riders stay attached.
- [ ] Kill credit in the kill feed for: rifle, mounted gun, helicopter rocket, door gun, shell, a bot's anti-tank rocket, helicopter crash
      (the last attacker within 10 s gets it).
- [ ] 64 spawns: nobody spawns inside another player in the briefing room.
- [ ] `[mv] perf` line at the highest player count you reach. Under about 5 ms is comfortable.

## N. Engine questions only a real run can answer

Answered items stay here (the -> lines), so a problem that comes back can be checked against them.

1. **Does `GameRules.TerminateRound` end the round with `mp_ignore_round_win_conditions 1`, and does `AddTeamScore` show on the scoreboard?** Section H.
2. **Does `SetAnimation` (`idle` / `spin_slow` / `spin`) drive the Apache as a `prop_dynamic`?** Section E, rotors.
3. **Does `Skin` on the flag pole switch neutral / T / CT?** Section D, capture.
4. **Do particle systems re-trigger on `Start` after `Stop`?** Second explosion at the same pool slot, helicopter dust, damage smoke.
5. **Is a parked pawn (`MOVETYPE_NONE`, scale 0.02) moved every tick stable under the follow camera, and does the camera come back when leaving?** Section E.
6. **What do CS2 bots do while parked in a seat?** Section I.
7. **Does `OnGunFire` fire for `weapon_taser`, and can the Zeus be re-given?** Section D.
8. **Do bullets reach `OnBulletImpact` with the helicopter as the hit entity?** Section E, rifle fire.
9. **Do the loader's slow walk, the rope's capped fall and `pawn.Reset()` (script-restarted round) behave?** Sections F, E, H.
10. **Is the damage share shown as an assist for the loader and the observer?** Section F.
11. **AI flight over real terrain**: altitude holds over hills and karst, no ground strikes. Section I.
12. **Do `func_nav_markup` NONAV boxes (key `navProperty_NavGen NONAV`) cut the nav mesh?** Build log area count, section I.
    -> COMPILED 12 Nov 2026 (not in-game): 243 boxes took the compile from 33,661 to 15,033 nav areas, so the markup acts at
    nav generation. How bots move on it is still section I.
13. **Does the invisible ladder volume on the guard tower and temple tower work?** Section D.
14. **Do multi-hull converted models and SMD material names ending in `.vmat` compile?** Build log (only matters for the converted models).
    -> COMPILED 12 Nov 2026: asset run 4 had 0 errors and 0 warnings. Whether the hulls collide as meant is section L.
15. **Is the lightmap chart count within 2048?** Build log. -> COMPILED 12 Nov 2026: the bake stayed at 2048 x 2048 with no OOM.
16. **Does `Instance.OnBotControl` fire on take and on release, and do `GetControlledBotPawn` / `GetOriginalPlayerController`
    answer as assumed?** "Check these first".
17. **Does a departed controller report `IsConnected()` false, and a dead bot between lives `true`?** "Check these first".
18. **Does `OnPlayerActivate` fire after the client's HUD is ready, and does `ResetForPlayer` clear dialog variables?** "Check
    these first" (mid-round join, round restart).
19. **Does the helicopter's ground trace see the river as water** (it tests "the trace ends below `water_z`")? "Check these first",
    pilotless helicopter over the river.

## Known unknowns (only CS2 can answer)

- Flight feel: every number in `CONFIG.HELI` is a first guess tuned on a mock with no rendering.
- Seat, gun-muzzle and rocket-pod positions on the Apache are measured from its geometry by heuristics; the Mi-8's come from the generator.
- Interpolation of script-moved props and of players carried by them, as other clients see it.
- Translucency sorting of rain, smoke, camouflage nets and foliage cards against each other and the water.
- Sound position relative to the chase camera rather than the parked pawn.
- Panorama features used here for the first time in this repo: rotation plus `scale3d` inside a clipping window, a flow-right child
  wider than its parent, `overflow: clip` on bar tracks, quoted `@keyframes`.
- Server cost of the script and of the nav mesh with bots: the figure of about 0.8 ms a tick at 64 players is from the mock.
- Not driven even on the mock: Beehive, a human repairing a gun, several fire missions or flashes on the board at once.
- Bot-only balance: the mock's T win rate is 49 % over 80 rounds, but the plan acts only through deploy points and real CS2 bots
  do not walk to flags the way the mock's stand-ins do. Flags C and D are the weak ones in the mock (taken by both sides in 55-65 %
  of bot rounds).
- Route balance: the C-E routes are 1.11 to 1 against CT (the CT deploy point sits behind gun pit 1); whether players feel it.
- The full list of script calls not yet seen in CS2: `docs/SCRIPT.md` "Not yet tested in CS2" and `docs/REVIEW_SCRIPT_2.md`
  sections 6 and "Round 3" 4, in the source repository.

## Playtest 9: class menu, M249, PILOT seat, HUD copies (J4, 22 Dec 2026; script simulated, not seen in CS2)

Playtest 9 issues 1 and 3 (docs/PLAYTEST_9_ISSUES.md) and the HUD part of perf B2. The script needs the regenerated HUD (out/hud.json
lists `mv_cls_b1`..`mv_cls_b4` and `mv_brief_bsp`) and, for the copies, a map built with `mv_hud_2`..`mv_hud_8`.

- [ ] **Class menu clicks during the freeze.** Local `map mg_monsoon` with the casual mode cfg (no `mp_freezetime` override of your own).
  Within 1-2 s of the briefing card the cursor comes up over the class card (bottom centre). Click SNIPER, then SUPPORT: each click
  picks at once and the keys come back (you can walk; HOLD E opens the armory where the server has one). Console: `[mv] cvar mp_freezetime was 5 ... set 0`
  once and `[mv] warmup ended by the map` once at most. Report if the cursor never shows, a click does nothing, or the cursor stays.
- [ ] **The cursor always goes.** With the cursor up: (a) wait for the deploy, (b) `kill` in console in the briefing room,
  (c) `jointeam 1` / change side, (d) reconnect. Each time you must have mouse look and movement back at once. Run `mp_restartgame 1`
  with the cursor up: it must go too. Report any time you are left in cursor mode (and how you got out).
- [ ] **A late freeze.** In the briefing room run `mp_freezetime 8; mp_restartgame 1`: the card says "WAIT - ROUND STARTING" while frozen;
  after the freeze you still get at least 6 s to pick (the countdown is pushed out), and `mp_freezetime` reads 0 again (`mp_freezetime`
  in console).
- [ ] **MOUSE1 / MOUSE2 fallback.** `!class` and MOUSE1 / MOUSE2 still pick once you have clicked a class (the cursor gone).
  The deploy point: click `CLICK  DEPLOY: ...` on the briefing card (or R once the cursor is gone) to step through the points.
- [ ] **M249 on both sides.** As T and as CT pick SUPPORT: both deploy with an M249 (world model and view model the same, 100 rounds,
  the card line reads "SUPPORT  M249"). Report a Negev on either side.
- [ ] **PILOT granted for a capture survives one death.** Capture a flag (the toast says `PILOT EARNED   !pilot`), take PILOT at your pad, die:
  toast "PILOT: NEXT DEPLOY", you redeploy as PILOT at the pad. Die again: INFANTRY. A seat **bought** with points ends at the
  first death as before.
- [ ] **20+ humans HUD (dedicated server).** With 20 or more humans (or as many as you can get), watch the server console for
  `EncodeField overflowed CCSCustomHudLayout` / `PackEntity` for a whole round, and read the `[mv] perf:` line: "HUD pack x.x KB max
  (mv_hud_N), 8 copies" (it should stay well under 12 KB; the mock estimates about 5 KB with 32 humans). A line "HUD: 1 layout copy"
  means the map was built without the copies (tools/make_map.py patch): then do not run 10+ humans on it.
- [ ] **Particles far away.** Stand at the falls pool, then walk 3000 u away: the waterfall spray stops (no pop when you come back
  within 2500 u; it starts again before you see the falls). Report a falls with no spray while you can see it (also from a helicopter
  or a sniper perch: the gate is 2D distance to the nearest living human, so a far viewer sees the spray only while someone is near).
- [ ] **Eight HUD copies on the client (J4 review).** Every client loads all 8 `mv_hud_N` layouts (only his own one shows anything;
  hidden boxes are opacity 0). Compare `cl_showfps 1` / `+vprof` panorama time against the one-copy build; report a drop of more than
  a few fps from the copies alone.
- [ ] **Empty dedicated server, then the first human (J4 review).** Start the server with nobody on it, wait a minute, join: no warmup
  stays up (the script checks again 1 s into each round and when a human's HUD comes up; console `[mv] warmup ended by the map`).

## Playtest 9: Performance (gen 7a, 22 Dec 2026; recipe from the 21 Dec perf audit, none of it run in CS2 yet)

Why: the 8 fps low on 21 Dec had two causes stacked: a compile running on the same PC (most of it, measured from the logs) and the
map's own draw cost (5,768 scene objects on ov6 against 99-244 on Valve maps; gen 7a about 7,650). Measure each on its own.
Every command name below is in this install's DLLs (string search); run `help <name>` once for its value format.

**Setup.** Nothing else running: no compile, no Hammer, no Python jobs. Local `map mg_monsoon`, `sv_cheats 1`, `fps_max 0`.
Use the same spot and view every time (`getpos` once, then reuse it with `setpos` / `setang`):

1. Village centre, yaw 300
2. T base, yaw 315
3. Falls pool, yaw 0
4. CT hill or firebase, looking west
5. The bridge (flag B), looking along the river
6. The temple court (flag D)

- [ ] **1. Baseline.** `cl_showfps 1` (or 2), `cl_hud_telemetry_frametime_show 2`, `cq_netgraph 1`. At each spot record the average fps
  and the 1 % low over a slow full turn. Intel PresentMon ("GPU Busy" against frame time) says CPU-bound or GPU-bound.
- [ ] **2. Compile share.** Repeat one spot with a compile running: once during "Building map visibility" (CPU) and once during
  "Baking ... lightmap" (GPU). Task Manager > Details, add the "GPU engine" column, watch vrad3.exe / resourcecompiler.exe against cs2.exe.
  Do it twice: with `$env:BUILD_PLAYMODE = 0` (old behaviour: 10 threads, normal priority) and with CS2 started before the build
  (play-while-building, automatic: BelowNormal priority and 6 threads; `build_maps.ps1` prints which it chose at the start).
  The GPU bake is not throttled by either: never judge fps during "Baking ... lightmap", and never deploy into an addon open in -tools.
- [ ] **3. Listen-server share.** `bot_kick`, compare; `bot_add` back, then `bot_stop 1`, compare; `ent_fire mv_script Kill`
  (reload the map afterwards); read the `[mv] perf:` console line after 60 s. Finally connect to the local dedicated server
  (C:\cs2server) and stand at the same spot.
- [ ] **4. Profilers.** `sc_show_view_profiler 1` and `sc_show_gpu_profiler 1` (per-pass CPU and GPU time: do the translucent / water
  and shadow passes dominate?); `vprof_on`, play 10 s, `vprof_off`, `vprof_generate_report_budget`;
  `engine_frametime_print_report` and `cl_frametime_summary_report_detailed`.
- [ ] **5. A/B toggles**, one at a time, frame time each way:

| Toggle | Prices |
|---|---|
| `r_shadows 0` | the sun-shadow pass (perf A1) |
| `r_drawparticles 0` | particles (A2), at the falls and under rain at a flag |
| `r_draw3dskybox 0` / `r_drawskybox 0` | the 3D skybox (A10) |
| `r_csgo_water_refraction 0`, `r_csgo_water_effects 0` | water; also compare looking along the river with looking away (A11) |
| `sc_force_lod_level 1` / `-1` and `sc_screen_size_lod_scale_override 2` | LOD switching (C1: do LODs switch at all?) |
| `sc_fade_distance_scale_override 0.5` | how much fades bite (A6) |
| `sc_no_vis 1` / `vis_enable 0` | vis culling (C7) |
| `sc_fog_cull 1` | whether the fog culls anything |
| `sc_aggregate_gpu_culling 0`, `sc_instanced_mesh_enable 0` | what instancing saves (A7) |

- [ ] **6. Object counts.** `sc_visualize_sceneobjects 1` (and `sc_visualize_batches 1`) at the bridge: the water pieces should show (825 in gen 7; not counted again since).
- [ ] **7. Dedicated server with 10 or more humans.** Watch the server console for `EncodeField overflowed CCSCustomHudLayout` or
  `PackEntity` (perf B2: one mv_hud layout for every player).
- [ ] **Control:** de_ancient with bots at the same settings.

**Reading the results.** Target on this PC: average 100 fps or more, 1 % low 60 or more.
If the 1 % low without a compile is still under about 40 fps, the map work goes in this order: A11 (water sheets), A1 (shadows),
A6 (fade classes), A5 (banyan far LOD), A7 (fewer baked small pieces). If the low is fine without a compile, play-while-building
(A0) is the fix. CPU-bound (step 1/4): A11, A6, A7 first; GPU-bound: A5, A1, A2, A3 first.

## Playtest 9: cubemap bake and post screen layers (round 6 V1 + V11, J9, 22 Dec 2026; simulated, none of it seen in CS2)

### Cubemap bake (V1): after every compile

Why: command-line builds ship no cubemaps (cs2-gotchas, "Command-line builds ship no cubemaps"). The live `mg_monsoon.vpk` (built 21 Dec
14:16) and `mg_monsoon_3dskybox.vpk` have no `maps/<map>/cubemaps/env_cubemap_array.vtex_c`, so the river, paddies, falls, wet mud and
stone, the helis, glass and metal all show the fallback reflection (part of the "shine" skink52 saw). The bake is an in-game step;
every new compile replaces the .vpk and drops it, so it is repeated after each compile.

- [ ] **0. Ask first.** It needs the tools game on mg_monsoon. Check nobody is playing, and do not deploy while it is open
  (`deploy_monsoon.py --apply` holds with exit 3 anyway).
- [ ] **1. Before.** The compile finished cleanly (section A). Run `python -I tools/deploy_monsoon.py` (dry run, about 1.5 min): the
  `cubemaps:` lines should say `NOT baked` with the big warning. Note the size and date of `game\csgo_addons\mg_monsoon\maps\mg_monsoon.vpk`.
  Take the three "before" screenshots from the same `setpos` / `setang` each time (record them with `getpos` on the first run):
  the bridge looking upstream, the temple court (flag D), the heli pad.
- [ ] **2. Bake.** Workshop Tools > mg_monsoon, `map mg_monsoon`, wait for the map to finish loading, then in the console
  `r_always_render_all_windows true` and `buildcubemaps`. Note how long it takes and anything it prints. Close the tools game.
- [ ] **3. After.** Run the dry run again: the `cubemaps:` line should read `baked, maps/mg_monsoon/cubemaps/env_cubemap_array.vtex_c
  present`. Also `python ..\..\tools\compiledcheck.py <game addon>\maps\mg_monsoon.vpk out\addon\maps\mg_monsoon.vmap --sections cubemaps`
  should report no `cubemaps_not_baked`. Write down what the bake changed (the .vpk size and date, and any new files under the content
  or game addon's `maps\mg_monsoon\`): where `buildcubemaps` writes is not yet known for our maps, and the tools need it.
- [ ] **4. The vpk still works.** `map mg_monsoon` in the normal game (not tools): it loads, no missing-resource errors in the console.
- [ ] **5. Look.** The same three screenshots. The river and the still water (oxbow, paddies) should mirror the karst and the sky
  instead of a flat grey sheen; wet stone and the heli glass should pick up the scene. Note anything that got shinier than before
  ("too shiny" is the limit skink52 set for wetness).
- Deploy rules (deploy_monsoon.py, round 6): the dry run always prints the bake state. `--require-cubemaps` holds an `--apply`
  (exit 5) while the live map is not baked, for a release. A deploy never replaces a baked map .vpk with an unbaked one unless
  `--overwrite-baked` is passed. `MV_DEPLOY_CUBEMAP_CHECK=0` turns the check off.

### Post vignette and local contrast (V11)

`tools/mv_post.py` now adds two screen layers to `postprocess/mg_monsoon.vpost` (they reach the map at the next regenerate and
deploy): a vignette (strength 0.20, radius 0.70, feather 0.65, tinted toward the shadow teal) and local contrast (strength 0.25,
edge 0.15). Both are weaker than ironframe's (0.30 / 0.35). The file was compiled on its own in a scratch addon on 22 Dec; the
compiled DATA block reads `m_bHasVignetteParams = true` and `m_bHasLocalContrastParams = true`, and the colour table is the same as the
live one. Compiled, not seen in game.

- [ ] **1. Readability first.** A bot standing still near the screen edge, in shade under the canopy at about 1,500 u, and one in the
  corner of the view at the falls: is it as easy to spot as before? If not, the vignette is too strong.
- [ ] **2. Look.** The falls cliff and the jungle edge: leaf detail a little crisper, no bright halo where dark leaves meet the sky.
  The temple court: corners not muddy on the dark floor.
- [ ] **3. A/B for skink52.** The B picture is the round-5 file: `$env:MV_POST_V11 = 0; python tools/mv_post.py` writes it byte for
  byte, then deploy and load the map. Strengths for a middle value: `MV_POST_VIGNETTE` (0 to 0.30) and `MV_POST_LCONTRAST` (0 to 0.35);
  0 drops that layer. Same spots and views as step 1 and 2.

## Playtest 9: round 6 sky, environment and ground marks (J2 / F5 and J5, gen 9, 22 Dec 2026; simulated, none of it seen in CS2)

- [ ] **Round 6 J2 (a) fog against the sky.** From the CT plateau and from a helicopter, the far ridges fade into the sky colour (no
  green-grey outline). If they glow lighter than the sky behind them, regenerate with `MV_ENV_FOG_LUM=0.8`.
- [ ] **(b) Horizon life.** Skybox smoke columns to the SW (away from the sun), karst mist rings and a cloud band. `cl_showfps` facing
  SW at both bases, with and without `MV_SKY_V4=0`. Do stock smokestacks render in the 3D skybox at 16x at all? Do the mist and cloud
  cards read as soft cloud, not hard strips?
- [ ] **(c) Room probes.** Stand in the hooch at (117, 2569) or (-484, 2900): arms not sky-lit, compared with the doorway. (Not the one
  at (-785, 2769): it is 83 % inside tunnel_probe at equal priority 2, so it is no clean test.)
- [ ] **(d) V19 presets.** Screenshots per `MV_SKY` (overcast / aztec / rush) and `MV_SUN` (low / mid / high) for skink52 (make_map and
  make_sky with the same values).
- [ ] **(e) Hammer.** The 20 room_probe_* volumes are rotated (yaw): check that they draw rotated in Hammer and that the bake follows
  the rotation (no sky light in a turned hooch).
- [ ] **Round 6 ground marks.** Walk road B-C, a crater near B and the shrine or school. Ruts, scorch, bullet holes and plaster must
  show as soft decals, not opaque rectangles. If they are rectangles, set `MV_OVL_MARKS=0` or the per-kind switches. Tracked-vehicle
  trails end on a hard cut (no vertex alpha): judge it.

## Gen 11 spot checks (22 Dec 2026; checked offline only, none of it seen in CS2)

- [ ] **NE foot corner (3223, 2935).** Drop and jump into the mound and the gaps between the boulders: you must not get stuck. Then walk
  along the foot above z ~230 and feel for an invisible wall 25-35 u off the rock (the `FOOT_POCKET_FILL` columns). If that is what you
  hit: generate with `MV_FOOT_POCKET_FILL=0` and run `check_play.py <vmap> --only 1`; when it is clean, the default in `tools/mv_ruins.py`
  can go to `'0'` (gen 10's offline run says the core clip alone closes the pocket).
- [ ] **Drum walls at the CT base.** No flicker at the ends of the steel plates, and the earth along their foot looks like mud.
- [ ] **The falls, from the pool.** Separate white streams with dark water between them, all running down; no flicker where they roll over
  the lip; the brightness fits the scene (they are unlit, so they could glow in shade: lower `TONGUE_TINT` / `STRAND_TINT` in
  `tools/mv_waterfall.py`). Spray drifts along the foot and does not look like cloth.
- [ ] **Behind the falls.** Walk the ledge from bank to bank: the rock wall behind it is closed, you cannot fall in or get stuck at the
  rock pillars at its two ends. Swim to the ledge's rear side too.
- [ ] **Flag C kit at (-90, 3047).** No plant grows up through a crate, a sack stack or the open ammo case.
- [ ] **Round 8: far LODs of plants** (23 Dec; simulated, `design/monsoon_r8/README.md`). Walk back from a small palm, a dogwood and a tropical
  plant from 800 to 2,700 u: no pop, and the leaves sway the same on both sides of a switch. Measure the LOD unit first (14.4 u a threshold unit is
  assumed), and not on these plants. Distances, commands and what to do when it fails: PLAYTEST_9.md, part 2, section 3.

## Server shop uniforms and credits (WarfareMode, 22 Dec 2026; simulated, none of it seen in CS2)

Needs a server with CounterStrikeSharp and WarfareMode (its README), MonsoonMode removed. `<id64>` is your SteamID64, `<code>` the text in
`configs/plugins/WarfareMode/console_code.txt`.

- [ ] **0. Without the plugin first.** The map plays as before, everyone in his class uniform; `!looks` says "NO SHOP HERE".
- [ ] **1. Do the messages arrive?** `wf_status`: `nomail` 0. The console shows `[mv] server bridge: plugin ... is here (economy, skins, shop, credits; ...`.
  If not, stop here: nothing below can work.
- [ ] **2. Buy while alive.** On T as INFANTRY: `css_warfare give <id64> pavnsmock <code>`. The camouflage smock appears on you within a second
  (third person, or a friend looks), "UNIFORM ON". Arms and weapon normal size.
- [ ] **3. While dead.** `take` it, die, `give` it while dead: no crash for anyone, the smock is on after the respawn.
- [ ] **4. Class and side.** As SNIPER you wear the class uniform (a pick made as SNIPER for another class says "SAVED: OTHER CLASS"); back to INFANTRY the smock. Change to CT: the US uniform; back to T: the smock.
- [ ] **5. Back to normal.** Take the smock off in the shop page (or `css_warfare clear <id64> monsoon <code>`): the class uniform within a second,
  "CLASS UNIFORM". `!uniform` does nothing.
- [ ] **6. In a helicopter.** Give or take a uniform while you sit in a seat: you stay hidden in the seat, and are normal size when you get out.
- [ ] **7. Reconnect, map change:** still on, without typing anything.
- [ ] **8. `css_plugins reload WarfareMode`:** the smock stays or is back within a few seconds; the armory is open again, round points and upgrades start at 0.
  `css_plugins stop WarfareMode`: within 15 s everyone is in the class uniform and the armory is closed (no points in the class tag).
- [ ] **9. The shop.** `!looks` opens the server's page (once SlimeMG has it): it says what you own and wear; the map has no list of its own. `!shop` gives no "UNKNOWN COMMAND".
- [ ] **10. Hits.** Shoot a player in a shop uniform: hits land where the body is (the 21 Dec hit box fix must be in the build).
- [ ] **10b. Looks** (22 Dec, new models; needs the asset and map build). PAVN infantry wears the pith helmet. The older US and VC faces have
  irises, no blank white eyes. A PAVN officer who looks straight up shows no bare chest through his tunic. The 12 new looks
  (docs/SKINS.md "Shop uniforms") are in the shop, none says "not on this map", each one's arms and weapon sit right.
- [ ] **11. Credits.** Two humans, SlimeMG's shop on, `wf_log 1`. `!credits`, one kill, `!credits`: up by the amount in `credits.json`, once. The console
  shows `ev kill` for you. A bot kill: `ev killbot`.
- [ ] **12. Each event once:** take a flag with a friend (`capture` for both), kill beside your flag (`kill` and `defend`), a helicopter
  (`aircraft`), a gun (`gun`), its repair (`repair`), a crate refill (`resupply`), win the round (`roundwon` for the winners).
- [ ] **13. None:** a kill with "LONG SHOT FROM BASE - NO POINTS" ("- NO REWARD" without an armory), a kill on the win screen, a draw, an AFK winner.

## Safe spawns and base camping (PLAN_SPAWN script, 22 Dec 2026; simulated, none of it seen in CS2)

The script half of PLAN_SPAWN (`CONFIG.SPAWNSAFE`, docs/SCRIPT.md "Safe spawns and base camping"). The walls, screens and net come
with gen 9 and have their own checks (tools/check_spawn.py). Listen server, `bot_quota 14` in the server console, `wf_log 1` (WarfareMode) if the server bridge is on.

- [ ] **1. Sanctuary.** As T, walk into the CT spawn ring (the sandbag-screened ring by the TOC). A toast "ENEMY RESERVE: LEAVE 6"
  counts down and you die at 0 (kill feed: what does CS2 show for a script kill with no attacker?). Again: 3 s in, step out about
  300 u for 5 s, step back in: you should die after about 3 s, not 6. Stay out 21 s: a full 6 s again. Your own ring does nothing.
- [ ] **2. Deploy cover at the base.** Deploy at the base and have a bot or a friend shoot you at once: no damage for 8 s unless you
  fire or walk out of the base (about 1,150 u from its centre). At a flag: 3 s, as before. As a PILOT beside the pad: covered until you
  take the seat.
- [ ] **3. Base fall-off.** Stand on the CT west rim or the tower and shoot a T bot out in the valley past 3,000 u: each hit should do
  about a quarter (a body shot of 30 -> 7 or 8). Walk out of the base and shoot him from the same range: full damage.
- [ ] **4. No points for base kills.** From inside the base kill a man more than 2,500 u away: "LONG SHOT FROM BASE - NO POINTS" ("- NO REWARD" without an armory), no
  points on the card, the kill on the scoreboard, his side's ticket gone. A kill at 2,000 u pays as usual.
- [ ] **5. Fire mission.** With a token, hold E aimed at the enemy spawn ring: "TOO CLOSE", the token kept. Aimed
  800 u off the ring: the mission goes.
- [ ] **6. Bots.** Watch a few rounds: do bots wander into a sanctuary and die there (they should not need to)? Does CT still man the
  firebase guns against a raid (the base guns are not touched by these rules)?
- [ ] **7. Spawn shield (spawn review).** Sit at a CT howitzer sight and lay it by hand on the T spawn ring: shells landing in the
  ring hurt nobody standing in it, a man 300 u outside the ring is hurt as usual. The same with a gunship's
  guns over the ring. Then a bot deploys at its base and shoots you at once: its cover should end with that hit.
- Switches for A/B: `CONFIG.SPAWNSAFE.ON = false` puts everything back as it was (3 s cover for all); each rule has its own `ON`.

## Playtest 14: helicopter seats, gunner deploy, points, torque (26 Dec 2026; simulated, none of it seen in CS2)

- [ ] **1. Out of the seat.** Mi-8 and AH-64, gunner and rider: E on the pad, at about 5 m, hovering at 10 m (rope) and at 30 m or more, tapped and held. Nobody stays inside the hull. The server log line "out of the hull:" = the safety net had to help.
- [ ] **2. Bail out.** High up the gunner reads "E  BAIL OUT (PARACHUTE)", then "W A S D  STEER". The pilot who presses E: "LAND FIRST: NO PILOT PARACHUTE". The same out of one that is going down.
- [ ] **3. Gunner seat.** One flies, the gunner bails, a third man in the briefing room presses R to "GUNNER SEAT" and comes in at the gun; the pilot reads "GUNNER ON BOARD". The next one 20 s later at the earliest.
- [ ] **4. Points.** TAB: SCORE = the points of the tag. A kill: "+2 KILL". Does CS2 show or announce anything when the score is set, and does its own kill score flash up for a moment?
- [ ] **5. Torque.** Hover: TQ about 1.15 x COL as before. At 45-55 km/h TQ clearly lower at the same COL. OVERTORQUE still warns at full collective in the hover.
