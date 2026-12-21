# mg_monsoon CS2 test: what to check

Each line says what to do and what to expect. **Only report what fails** (what you saw, where, the console lines if any):
anything you don't mention counts as passed. Version under test (playtest 2): **mv-0.7 (13 Nov 2026, playtest 1 batch G: era
weapons, requisition, armory)**, map build stage 5 (the playtest 1 fixes; nav areas in docs/BUILD_LOG_1.md "Stage 5") and the 3D
skybox after its triangle cut (1.93 M triangles, was 16.2 M). Start with "Playtest 2 checklist" below.
**Playtest 3 (overhaul 1, mv-0.8, 16 Dec 2026): start with "Playtest 3 checklist" below; the rest of this page still applies (the
helicopter keys in section E are now the sim keys, docs/HELI_SIM.md).**
**Playtest 4 (overhaul 2, mv-0.9, 16 Dec 2026): start with "Playtest 4 checklist" below, then Playtest 3's.**
**Playtest 5 (overhaul 3 + fix pass, mv-1.0.1, 17 Dec 2026): start with "Playtest 5 checklist" below, then Playtest 4's (still unplayed).**
**Playtest 7 (overhaul 5, mv-1.2.1, 18 Dec 2026; the version string is in NOTES.md "Resume here"): start with "Playtest 7 checklist" below (your mv-1.0.1 feedback on pillars, tunnel, FPS, walls, temple and lions, plus the LOD and camera items), then Playtest 6 (overhaul 4), then section F.**
**Playtest 8 (overhaul 6, mv-1.4, 21 Dec 2026): start with "Playtest 8 checklist" below (your Playtest 7 feedback, track by track, and the new
rules: classes, points and unlocks, ammo crates, helicopter stealing, the server plugin). Where an older checklist names the six classes,
REQ, the SKS / M16A1 / M14 / shotgun unlocks or the "OUTSIDE THE VALLEY WALLS" toast, Playtest 8 replaces it.**

This is the first time any of it meets CS2. Until now: the map, the 3D skybox and the assets are **compiled** (no errors), the
script is **simulated** on a mock engine, the rest was checked offline. **NOT YET TESTED IN CS2**: every item below is an
assumption until you tick it. The order is the order to test in: a failure early (build, script start) makes the later sections
meaningless, so stop and report.

Which build: a **private-server build** has the converted Garry's Mod Workshop models (T Mi-8s, howitzers, M2 / DShK, vehicles,
Rising Storm foliage) and four GMod player models as team uniforms. A **public build** (`MV_NO_EXT=1`, no uniforms;
`docs/WORKSHOP_COMPLIANCE.md` in the source repository) has our procedural Mi-8, M102, mounts and wrecks instead, and players wear
CS2 agents. Say which one you tested; sections E, F, G and L differ between them.

Useful: `!pos` in chat prints your position and grid square: quote it for anything about a place. Console filter: every script
line starts `[mv]`. After copying new files: `disconnect`, then `map mg_monsoon` again.

## Playtest 8 checklist (overhaul 6, mv-1.4, 21 Dec 2026)

What changed and why: [OVERHAUL_6.md](OVERHAUL_6.md) (one track per piece of your Playtest 7 feedback) and its tracker
[OVERHAUL_6_TRACKER.md](OVERHAUL_6_TRACKER.md). Nothing below has been seen in CS2: the map was generated and checked offline, the script
simulated on the mock engine, the plugin unit tested. Report only what fails, with `!pos`. The console's first `[mv]` line names the
version: it must say **mv-1.4**. Test without the plugin first (everything works locally), then with it (section S1).

**Before you start**
- [ ] The build log shows the asset compile ran (it carries the new waterfall, ground and briefing-banner materials and the rebuilt
      models): the waterfall has moving white water, not a missing-texture checker, and the briefing rooms have their banners.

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
- [ ] The foot area is about 14 % smaller: ruined walls and rubble mounds stand inside the ring wall. Walk past the line: the toast
      `OUTSIDE THE PLAY AREA - RESPAWNING` shows about 200 u past the rubble line (a clip stops you about 170 u past it), you die 3 s
      later, stepping back in cancels it. The ring wall rule still applies at the river notches (120 u past its centre line).
- [ ] Karst 1 and 2 (north-west) stand outside the foot line: a man set down on their tops by a helicopter (or fast-roping there) gets
      the toast and dies after 3 s. That is meant (no sniper perches); say if it feels unfair.
- [ ] Cover in the open: in the paddies, fields and on the banks there is low stone cover (broken ashlar stubs, fallen lintels) and
      21 sight-line breakers (walls, boulders). A sniper on a base or a karst foot should not see across a whole field. Say where cover is
      still missing.
- [ ] Nav: `!bots 14`; bots still reach every flag (nav estimate about 14,989 areas, was 15,656).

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
- [ ] The bridge and flag B are 184 u further south: both bases are now the same distance from B (4,861 u). The pole stands on the span
      joint, the deck cover, M2, French bunker and checkpoint moved with it, and the aid crate stands on the bank 200 u off the bridge.
      Capture time at B is the same for both sides now.

**S2 points and unlocks** (Galil / FAMAS / Scout start; points unlock AK-47, M4A4 / M4A1-S, AWP and pilot)
- [ ] You start with the Galil AR (T) or FAMAS (CT); a SNIPER with the SSG 08. These are stock CS2 weapons now (no SKS, Mosin, M16A1
      or XM177 stats).
- [ ] Points: kill 2, assist 1, capture 4, defend 2, helicopter kill 6, resupply 1. They show at the end of the class tag
      ("INFANTRY  FAMAS  12 PTS"); there is no "REQ" on screen. Cap 30, and 6 carry into the next round.
- [ ] In the briefing room, F (or E) opens the armory: rifle 10 (AK-47; the US side picks M4A4 or M4A1-S, swap free at a rack),
      AWP 14, pilot seat 12, frag pouch 6. Each is bought once for the round. `!armory` works too.

**S3 classes, pilots, crates, stealing** ("make roles clearer", "up to 5 snipers", "support putting down ammo crates", "3 pilots", "steal")
- [ ] The class menu (briefing room, or `!class`) lists four classes, one line each with the weapon, one ability and count / limit:
      INFANTRY, SNIPER (5 a side), SUPPORT (4, MG + ammo crate), PILOT (3, its price). ASSAULT, RTO and ANTI-TANK are gone.
- [ ] PILOT: earned with 12 points or by a flag capture; lost at death and at round end (back to INFANTRY).
- [ ] SUPPORT ammo crate: F away from a rack (or `!crate`) puts the crate down in front of you. A teammate standing at it gets his
      rifle and pistol reserve refilled and you get "+1 RESUPPLY" (at most once per teammate per 30 s, 8 a round); a teammate with full
      ammo gets nothing. One crate alive; F again within 45 s says "AMMO CRATE IN .. S". It lasts 120 s or 12 refills. **Check the
      refill really happens** (the reserve count on the HUD goes back up): CS2 counts rifle reserve in magazines
      here, which the script was made to handle but nobody has seen. If no crate prop appears, the crate still works (toast "AMMO CRATE DOWN (NO PROP)"):
      report it, the map then needs a crate pool.
- [ ] Stealing: as PILOT, hold E for 3 s on a landed, empty enemy helicopter: it turns to your side and you are in the pilot seat. Being
      shot, letting go or walking off cancels. It goes home when destroyed, at round end, or after 60 s landed and empty.

**S4 knife and skins** (knife sparks in the helicopter; the cloth crash)
- [ ] In any helicopter seat, and at an emplaced gun or the plotting board, MOUSE1 makes no knife swing, sparks or sound; you get the
      knife back when you get out.
- [ ] No crash when dying in a helicopter, changing class or using `!uniform` (run ClothCrashGuard alongside on the server).

**S1 the MonsoonMode server plugin** (on a server with CounterStrikeSharp; follow `plugin/MonsoonMode/README.md` in the source repo)
- [ ] Without the plugin: all of the above works (the script keeps points and rules itself).
- [ ] With it: the console shows `MonsoonMode 1.0.0 loaded` and the map's `[mv]` hello; `mv_status` (the plugin's status line) shows
      `on=True`. Points and unlocks survive a reconnect (by SteamID). Say which mail mode the README test settled on.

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
      (mv-1.4: the on-foot rule now follows the W2 rubble line and the toast reads `OUTSIDE THE PLAY AREA - RESPAWNING`: Playtest 8, W2.)
- [ ] **B court gates.** Walk through the north and south road gates, the west gate and the east gate (onto the naga causeway): no step,
      no snag. Then `!bots 14`: bots that take B must leave the court again (the first generate trapped them; fixed, checked offline).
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
      (`LEAVING THE VALLEY - TURNING BACK`; from about 1.5 s out, so it begins near the wall, not deep inside the ring) and is lost 600 u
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
      `SENT - NO GUN CREW`; soldiers within about 1200 u of the guns get `FIRE MISSION  E AT GUN`.
- [ ] **Pit walls and clutter.** Jump every pit wall from inside and outside (CT sandbags 27 u, T berm 26 u), and the low walls
      near them (T DShK berms 30 u, the quad .50 ring, the ammo point and gate sandbags 38 u): no invisible wall above any of
      them. Nothing stands in a pit's openings; outside T pit 2 there is room to land (the BM21 and the FDC hut moved clear).
- [ ] **Infantry use the guns.** Any class mans any gun of its side. A lone soldier at a T launcher is offered `E  AIM GUN`, not
      a rocket. A second soldier while someone is at the sight: `E  TAKE ROUND` at the crates, `E  LOAD` at the breech. If the gun
      fills itself while you carry a round: `E  PUT DOWN`; walking away from the battery also puts it down.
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
- [ ] **Fire mission brevity.** The first time on foot a hint `HOLD E: CALL ARTILLERY`, once. The hold bar reads `FIRE MISSION`.
- [ ] **REQ.** No REQ row on the HUD. When an upgrade becomes affordable one toast `UPGRADE READY  F AT RACK`.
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

**3. Balance and the AI air war (bots-only server, `!bots 14`, you spectating or alone)**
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
- [ ] `!uniform` gives your own agent back; again puts the skin back.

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
- [ ] `!uniform` after switching team puts on your own agent for the new side (or nothing), never the other side's.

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
- [ ] Alone at Bridge or Temple with 6+ infantry a side: the strip shows BLOCKED 1/2 and the prompt "NEEDS 2 MEN".
- [ ] With a second man the flag captures. An enemy inside makes it CONTESTED and freezes the bar.
- [ ] CAPTURED / LOST announcements pop (and replay on back-to-back captures). The US and PAVN capture calls sound clearly different and
  are heard map-wide. No capture line in chat.
- [ ] The new 400-u pole and cloth read from across the valley. The US and NLF skins match the owner. The cloth climbs smoothly and
  clips nothing.
- [ ] The zone stakes read as the capture edge at A, B and E. At C and D (5 and 2 stakes) stepping into the circle shows the toast
  "IN THE ZONE: D TEMPLE (2 men take it)" once: is that enough, or do the terraces need stakes or a rope?
- [ ] Capture flag A and E: the cloth comes down to its low pose and goes up again without passing through the supply crate.
- [ ] `!nohud` sends help and capture lines to chat, `!hud` brings the HUD back.
- [ ] Die: the briefing card says "REINFORCEMENTS IN n". Teammates killed close together deploy together; waves come 6-10 s apart.
- [ ] Round end (`mp_restartgame` or run the tickets out):
  - VICTORY / DEFEAT with tickets, flags, a top-5 list and your own line.
  - The screen stays up beside CS2's round-end panel until the new round, then ROUND 2 starts in prep.
  - Spectators: an announcement or the help popup goes away on its own.

**3. Help and chat**
- [ ] `!help`, `!help 2`, `!help 3`: a small popup with 5 lines, which times out. Nothing goes to chat. `!controls` works on foot and in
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
- [ ] 64 players (or `!bots` to fill): no packed-entity overflow on the HUD layout entity. The perf log line shows the HUD calls per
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
      keys for your seat, gun or battery; an unknown `!word` answers "Unknown command ... !help lists them".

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
- [ ] REQ points: the REQ row on the HUD rises with kills, assists and captures. At a kit station, F (inspect) opens the armory card,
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
- [ ] Console on load: `[mv] mg_monsoon script mv-0.7 (13 Nov 2026, playtest 1 batch G: era weapons, requisition, armory) - flags 5,
      bots on (quota 10)`. An older version string means a stale `.vjs_c`: recompile the `.js`.
- [ ] `[mv] points: ... uniforms cached 4` in a private build (0 in a public build). Private build: T players wear the NVA / Viet Cong
      soldiers, CT the woodland / US soldiers; first-person arms look normal; `!uniform` switches you back to the CS2 agent. Report
      two-handed weapons clipping into the chest (the conversions' torsos are bulkier than a CS2 agent's).
- [ ] Once a minute: `[mv] perf: X ms/tick avg, Y ms max, N ticks, H HUD calls/tick, P players (h human), F flying, ...,
      errors 0`. (The old `[mv] script time ...` wording is gone.) Send the line at the highest player count you reach.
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
- [ ] **Bots follow the flag plan.** Bot-only match (`!bots 24`, you spectating): bots of both teams spread over several flags
      rather than all running to one; CT bots go for B and C as well as D / E; every flag changes hands at least once in a round.
      Send the five flag owners at 5 and at 10 minutes. (The plan's own counters, `__mvDebug.stats.botGoals`, exist only on the
      mock engine; nothing prints them in CS2, so this check is by watching.)
- [ ] **Hot rotor on the pad.** An AI helicopter back on its pad for repair keeps its rotor turning and its engine sound running,
      then lifts off about 4 s after the repair with part of its rockets.
- [ ] **Pilotless helicopter over the river.** Bail out (or let a bot pilot be kicked) over the river: the empty helicopter
      should hold height and creep toward its pad, not drop into the water.
- [ ] **Helicopter fetched home.** Get killed in the air, redeploy on your pad: the empty helicopter that landed in the field
      comes back to your pad after about 3 s.
- [ ] **Helicopter handed over in the field.** Say `!air` while an AI pilot holds every helicopter, then walk out into the
      field. You are told the helicopter is yours and waiting on its pad; you are **not** teleported to it.
- [ ] **`!bots` vote.** With two or more humans, one `!bots 0` only starts a vote (`votes !bots 0: 1/2 ...`); bots stay until a
      majority agrees within 30 s.

Map (world passes 2 and 3, compiled, never looked at):
- [ ] Bots on the nav: bots walk the bases, flags, roads and the two routes (the west ford from the T camp to the paddies; CT's
      route down the north-west flank and across the river to the temple). Bots standing still in the jungle, the marsh, on karst
      tops or behind the waterfall should be re-deployed after about 20 s. Report a bot stuck longer, with `!pos`.
- [ ] Temple ghat: the landing and the two flights of steps from the river up to the temple's south stair are walkable both ways.
- [ ] Temple court: four balustrades, four lions, the supply crate in the south-east corner by the DShK.
- [ ] Village: the market lane with three stalls, two climbable drying platforms, no hut roof you can stand on. The one known
      small pocket at about (-1064, 1976): you can jump out.
- [ ] Firebase gate: the culvert bunker and the M113 outside the wire: you cannot climb onto the M113 and get stuck.
- [ ] FPS at 64 players: on a server with 64 (or the most you can get; bots alone stop at 24), `cl_showfps 1` looking across the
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
- [ ] Nav mesh area count (`Nav mesh (v36/1) loaded with N nav areas`): expect about 15,033. Send N.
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
- [ ] Private build: the M101 tubes sit on their trunnions, the M2 / DShK guns on their pintles behind the sandbag horseshoes, the
      M35 sits on its axles (it has no wheels, by design), the PBR floats at the marsh.

## C. First run, alone (`map mg_monsoon`, then `!bots 0` in chat)

- [ ] Console: `[mv] mg_monsoon script mv-0.5 (12 Nov 2026, review pass 3: bot balance) - flags 5, bots on (quota 10)`.
- [ ] Console: `[mv] points: spawns 16/16, helicopters 3/3, guns 4/3, mounts 8, uniforms cached N` (N 4 private, 0 public)
      and `[mv] round 1 start (...)`. Send the line if any number differs.
- [ ] No `[mv] missing entity <name>` lines. Send every one.
- [ ] No `[mv] error in ...` lines, ever, in any section. Send every one with what you were doing.
- [ ] You spawn in the briefing room with a card: role, three lines, `DEPLOY: BASE  [R] next`, a countdown from 10.
- [ ] R during the countdown changes the deploy line (only "BASE" until your team holds a flag).
- [ ] At zero you are at your base, a banner shows and fades, weapons in hand: rifle + pistol for the rifleman kit.
- [ ] HUD in place and nothing overlapping CS2's own HUD: objective bar top centre under the round timer (five flag badges, two
      ticket numbers and bars, a clock); status box on the left under the radar; nothing of ours over the chat (bottom left) or
      the kill feed (top right).
- [ ] The radar shows the valley and your arrow is where you are (stand on the bridge: the arrow is on the bridge).
- [ ] Loading screen showed the map's own slides (three) and the map icon.
- [ ] After a minute: `[mv] perf: X ms/tick avg, Y ms max, ... 1 players (1 human), ... errors 0`. Send the line.
- [ ] `!roles` shows the role card on the right; `!pos` prints a position and a grid square in chat.

## D. Infantry

- [ ] Arms rack at your base: prompt `[E] Kit: RIFLEMAN  ->  MACHINE GUNNER`. E changes kit and weapons. `!rifle`, `!mg`, `!at` do the same.
- [ ] Anti-tank kit: you hold a Zeus. Fire it at ground 30 m away. Expect a rocket prop flying, an explosion, the toast
      `M72 LAW away - reloading 25 s` (or RPG-7), and a new Zeus after 25 s. Report if the Zeus fires as a normal Zeus with no rocket,
      or never comes back.
- [ ] Fire mission: look at open ground more than 400 units away, hold E. Expect a bar `CALLING FIRE MISSION` filling in about 1.2 s
      and a ring marker on the ground there. Report if E opens something else or the bar never starts.
- [ ] Flag capture: walk to flag B (on the bridge deck). Expect the B badge to grow a ring under the bar with a 10-step arc,
      the flag pole's flag to change to your team's colour when it completes (about 15 s alone), a horn sound, and the badge colour to change.
- [ ] Killed and respawned: `!spawn b` then die. Expect the next deploy at B (briefing card says so), 5 s countdown.
- [ ] Guard tower at the firebase: can you climb the ladder and stand on the platform? (Known suspect: 50 units of headroom.)
- [ ] Temple tower and its stairs: climbable, no invisible wall on the stairs.
- [ ] Tunnels: walk all three portals to the chamber. Lit by lamps, no black void, no getting stuck, no falling through.
- [ ] River: wade across at the bridge ford, at A and at the marsh. You never need to swim. Anywhere you get stuck: `!pos`.
- [ ] Karst towers: try to walk up one from the ground. Expect an invisible wall. Report if you can climb one.
- [ ] Map edge: walk into the jungle at the edge. Expect an invisible wall before the terrain ends, never a fall out of the world.

## E. Helicopters (`!air`, wait for the next deploy, or respawn)

Overhaul 4: `!air` is `!class pilot` (only a PILOT takes the pilot seat). The rocket, missile and barrage keys below are
superseded by the Playtest 6 checklist (one rocket a press, 4 a visit; MOUSE1 at a LOCK fires the missile).

Overhaul 1: the keys below are the `arcade` model's. The default is now the simulator ([HELI_SIM.md](HELI_SIM.md)); Playtest 3
section 4 covers it.

Do the CT Apache first, then switch team and do the T Mi-8.

- [ ] You deploy at a pad and sit in the helicopter; the view is a chase camera behind and above it; your own player model is not visible.
- [ ] Rotors: Apache blades start turning (animation); Mi-8 rotor and tail rotor props spin and stay on their hubs, on the pad
      as well as in flight.
- [ ] Mi-8 seats (they were measured from the model, never seen with a player): the pilot in the left cockpit seat, the door
      gunner at the open left door, riders on the cabin floor; nobody sticking out of the fuselage. Gunship (pad 3): rockets
      leave from the six pods on the outriggers.
- [ ] SPACE lifts off. Releasing everything holds a steady hover (no drift up or down after 2 s).
- [ ] Mouse turns the nose; W tilts the nose **down** and moves forward; A / D roll **toward** the side you move to.
      Report a tilt that goes the wrong way (which key, which way).
- [ ] The Apache's nose points where you fly (not sideways or backwards). Same for the Mi-8.
- [ ] Camera: smooth at speed, no jitter, never inside the helicopter or under the ground. Report jitter with rough speed.
- [ ] Instruments bottom centre: horizon card rolls and pitches with the helicopter and stays inside its round window;
      airspeed, altimeter and vertical-speed needles move the right way (climb = vertical-speed needle clockwise from 9 o'clock);
      heading tape at the top slides and reads 000 flying north (toward the village from the bridge). Screenshot in a banked turn.
- [ ] Fly into a tree and a karst tower slowly: expect damage on the airframe bar and a bounce, not flying through. Fly through the
      bridge truss: report what happens.
- [ ] Land on flat ground level and slow: it settles on its skids / wheels with no damage, E gets you out next to the helicopter (not inside it, not under the map).
- [ ] Land hard or tilted: crash damage. At 0 health: spin, fall, explosion, you die, a wreck and smoke stay about 40 s, a new
      helicopter is on the pad 45 s later.
- [ ] Back on your own pad for 8 s: airframe bar full; the info line under the instruments says so.
- [ ] Gunship (CT any Apache, T pad 3): MOUSE1 fires rocket pairs from the pods (not from the middle of the fuselage), the counter
      `RKT 28` counts down, rockets explode on the ground. Re-arm on the pad.
- [ ] Fly out of the map on purpose: the nose is turned back; far outside destroys the helicopter. No way out of the world.
- [ ] Second player (or ask a friend): E at the landed helicopter boards (prompt `[E] Board the AH-64 (gunner)`); the gunner's
      camera looks along the gun, MOUSE1 fires tracers, the heat bar bottom right fills and locks with OVERHEAT. `!swap` moves to
      a rider seat. E at low hover = fast-rope: placed below the helicopter, lands unhurt. E from high up = fall damage.
- [ ] Riders on the Apache's stub wings: do they look attached while it flies, or do they lag / jitter? Screenshot from outside.
- [ ] Shoot an enemy helicopter with a rifle from the ground: its health drops (the pilot sees the bar fall). If rifle fire
      does nothing while the mounted guns work, say so: that is the bullet-impact question in section N.
- [ ] Shoot a teammate's helicopter and stand under a friendly one landing: nobody inside takes damage; console may print
      `[mv] blocked N damage to aboard ...` (expected).
- [ ] Helicopter rotor sound follows the helicopter and is audible from about a third of the map away; it stops when the engine stops.

## F. Artillery (overhaul 4: walk up to a gun; no role)

- [ ] Any class: walk into a CT pit / T berm. Prompt at the gun `E  AIM GUN`; at the ready rack `E  TAKE ROUND`. Nothing else on screen.
- [ ] Jump the pit wall from outside and from inside (CT sandbags 27 u, T berm 26 u): it should clear, with no invisible wall above
      it. Walk out through the front and the back openings. Report any spot you stick on.
- [ ] E at the gun: the sight opens (top-down map); weapons put away; a one-time hint `WASD AIM  R MARKS  MOUSE1 FIRE`. The sight
      shows four fields only: state, round, range (M), missions waiting.
- [ ] Wait at the sight: the gun loads itself (T: a rocket on the rail every 3 s up to 4; CT: a shell every 5 s), with the load sound
      if the map has one.
- [ ] MOUSE1 once: the gun barrel **visibly turns and elevates** toward the reticle (look from outside with a second player), then
      fires by itself when laid: recoil, muzzle effect, shot across the map, whistle, explosion, an impact mark on the sight.
- [ ] A second player at the same gun: E at the rack, E at the breech: the round is loaded at once (prompt `E  LOAD`). He cannot
      take the sight while you sit at it.
- [ ] Two players at two guns aim at two different places: each gun fires at its own reticle (Playtest 5: "it seems you plot for all").
- [ ] CT: MOUSE2 at the sight swaps HE / SMOKE (the loaded round too). HE at a target inside 900 u goes as Beehive by itself (flat lay).
- [ ] T salvo: MOUSE1 waits for a full rail (4) while you sit there, then four rockets leave about 0.8 s apart.
- [ ] A fire mission (anyone holding E on open ground in the field): toast `NEW MISSION  R` at the sight; the sight opens on the
      newest mark; R steps through the marks; MOUSE1 within 200 u of a mark snaps to it; a kill there gives the caller `MISSION ASSIST`.
- [ ] Counter-battery: have the other team fire; a flash mark shows on your sight about 3 s later, for 12 s.
- [ ] Knock out an enemy gun: toast `ENEMY GUN DOWN`; the man at its sight is put out (`GUN KNOCKED OUT`). Hold E on it: `HOLD E  REPAIR`, bar
      `REPAIRING`, toast `GUN REPAIRED`.
- [ ] E leaves the sight: normal view, movement and weapons back.
- [ ] Bots (few humans on the server): a bot crews an empty gun and fires; sit at that gun and the bot walks off.

## G. Mounted guns

All eight: three M2s on the firebase wall, the quad-50 ring, two DShKs at the camp, the M2 at the bridge's south bunker, the DShK
in the temple courtyard.

- [ ] Prompt `[E] Man the M2 .50 CAL` standing behind it. E: camera behind the gun, your body hidden, the gun model turns with the mouse.
- [ ] MOUSE1 fires with tracers and sound; hits kill; about 6 s of fire shows OVERHEAT; 4 s later it fires again.
- [ ] E leaves and puts you behind the gun, standing, not stuck in sandbags.
- [ ] An enemy cannot man a base gun; either team can man the bridge and temple guns.
- [ ] Each gun's cone covers something useful (not a sandbag wall in the face). Name any gun that is blocked.

## H. Conquest and round end

- [ ] Tickets: a death takes 1 from that team. Holding 3 flags makes the enemy's number blink and fall by 1 every 3 s.
- [ ] Two teams inside one flag: the badge blinks CONTESTED and the progress freezes.
- [ ] Round end by tickets (hold 5 flags, or wait): banner with the winner; console `[mv] round over: ...`. Then **one** of:
      a normal CS2 round end and new round (best); or after 20 s `[mv] no new round 20 s after TerminateRound: firing
      FireWinCondition at mv_params`; or after 40 s `[mv] still no new round: the script restarts its own`. Send which lines appeared.
- [ ] Does the team score on the scoreboard go up for the winner?
- [ ] New round: helicopters back on pads, guns reset, flags neutral, tickets 400, everyone through the briefing room.
- [ ] The 20-minute clock on the objective bar counts down and ends the round at 00:00.

## I. Bots (`!bots 14`, you alone on one team)

- [ ] Bots join both teams, deploy from the briefing room and walk toward flags. They do not stand in the lobby or spawn in the ground.
- [ ] Do bots walk on the roads and valley floor only? Report bots climbing steep slopes, stuck in the river, in the paddies, or
      at a tunnel mouth (`!pos` near them).
- [ ] With you as the only human on your team: within a minute a bot-flown helicopter takes off from each base, patrols, comes
      back to the pad when damaged. Watch one full circuit. Report crashes into terrain, karst or trees (where).
- [ ] The bot pilot's body: invisible / parked in the helicopter, not running around on the pad or shooting from the seat.
- [ ] Bot gunners fire at enemies from helicopters and mounted guns; bot battery crew fires at your marks and at groups of enemies.
- [ ] `!air`: you get a helicopter although the bot had one (the bot gives it up at your next deploy).
- [ ] FPS with 14 and with 24 bots (`cl_showfps 1`), looking across the valley from the firebase. Send both numbers and the
      `[mv] perf` line. (The sibling map lost FPS with 44k nav areas; this one has 15,033.)
- [ ] Bots capture flags and tickets drain: a round can end with only bots playing.

## J. HUD details (the constructions with no earlier in-game example)

- [ ] Horizon: the card stays clipped to its round window while rolling; no square corners showing.
- [ ] Heading tape: clipped to its window (no tape hanging outside left or right).
- [ ] Bars (tickets, hold, heat, airframe): the fill stays inside the track at every value.
- [ ] Blinking items (bleeding tickets, CONTESTED, RTB lamp, OVERHEAT) blink; if they are static but visible that is acceptable, say so.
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
- [ ] Bunkers are solid blocks by design in this version (you cannot enter them): anything that looks enterable but is not, name it.

## M. Multiplayer (when two or more people can join)

- [ ] Another player's helicopter moves smoothly for you (no stutter) and its riders stay attached.
- [ ] Kill credit in the kill feed for: rifle, mounted gun, helicopter rocket, door gun, shell, anti-tank rocket, helicopter crash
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
- Server cost of the script and of the nav mesh with bots: the 0.1 ms per tick figure is from the mock.
- Not driven even on the mock: Beehive, the marksman kit, a human repairing a gun, several fire missions or flashes on the board at once.
- Bot-only balance: the mock's T win rate is 49 % over 80 rounds, but the plan acts only through deploy points and real CS2 bots
  do not walk to flags the way the mock's stand-ins do. Flags C and D are the weak ones in the mock (taken by both sides in 55-65 %
  of bot rounds).
- Route balance: the C-E routes are 1.11 to 1 against CT (the CT deploy point sits behind gun pit 1); whether players feel it.
- The full list of script calls not yet seen in CS2: `docs/SCRIPT.md` "Not yet tested in CS2" and `docs/REVIEW_SCRIPT_2.md`
  sections 6 and "Round 3" 4, in the source repository.
