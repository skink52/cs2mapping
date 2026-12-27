// mg_trenchwarfare.js - Western Front role manager (cs_script, no plugins)
// AI-generated (Claude) for skink52's mg_trenchwarfare addon.
//
// Roles: INFANTRY (fire trench, respawn, bolt rifle + pistol + knife, 3-kill streak -> Mondragon / Winchester 1907, dressing stations heal),
//        MORTAR (5 crews x 2 per side: plot at the map table, fetch a bomb, load, fire; simulated shells with spread),
//        AIR (5 biplanes per side, arcade flight, first person (E: chase view); pilots posted on respawn or by !air, AIR_LIVES lives, then back to the ground).
// Bots are infantry; with few humans on a side the script runs some of them as pilots and mortar crews (85_ai). Everyone spawns in the briefing room and is sent to their post after a short delay.
//
// Map entities this script uses (all made by tools/make_map.py):
//   trench_<t|ct>_N (info_teleport_destination) infantry posts, facing the enemy
//   mortarpit_<t|ct>_K (info_target)            mortar tube position of crew K (1..5); place your mortar prefab there
//   mortarcrew_<t|ct>_K_a / _b (info_teleport_destination) crew seats: a = plotting table, b = ammunition box
//   heal_<t|ct>_N (info_target)                 dressing stations
//   plane_<t|ct>_N (info_teleport_destination)  biplane air-spawn points; tw_plane_<t|ct>_N (prop_dynamic) the aircraft
//   tw_hud (custom_hud_layout), tw_boom_fx_N / tw_dirt_fx_N / tw_boom_snd_N / tw_whistle_snd_N / tw_shake_N (effect pools),
//   tw_launch_snd_<tag>_K / tw_launch_fx_<tag>_K (per mortar pit); mortar_<tag>_K (prop_dynamic, fire animation; optional)
//   tw_whistle_attack (round-start whistle) and tw_plane_dive_1..N (dive sound pool): point_soundevents from tools/patch_sounds.py (optional)
//   tw_mine_<what>_<t|ct>: light, smoke, wreck and sounds of the charge in the mines (81_mine; all optional, table in docs/SCRIPT.md)
// The full list, with counts and who makes each name: docs/CONTRACT.md. Module map, build and tests: docs/SCRIPT.md.


// ------------------------------------------------------------------ settings
const CONFIG = {
  HUD: "tw_hud",
  // layout copies tw_hud, tw_hud2..tw_hudN (chain stage 8h_hud): CS2 packs each custom_hud_layout into ~16 KB shared by every player on
  // it, and the live JB box crashed in PackEntity on Space Racer / IRONFRAME past it (docs/reference/cs2-gotchas.md). Each slot has
  // its own copy; the script keeps its own estimate of each copy under HUD_PACK_BUDGET bytes (parts of a HUD wait past it; what changes on a plate
  // that is up may take HUD_PACK_OVER more). HUD_PLATE: about what a plate that takes a man's view needs, marks and texts together (hudFits)
  HUD_COPIES: 32,
  HUD_PACK_BUDGET: 12500, HUD_PACK_OVER: 500, HUD_PLATE: { tw_target: 700 },
  // 40_hud hudGuard (13 Dec 2026, the orders sheet stuck after joining): seconds past the deploy time / in a row before the orders sheet
  // is hidden whatever happens, slack on timed panels, how often hidden panels are hidden again on every copy, the redraw after a first deploy
  HUD_FAILSAFE: { BRIEF_OVER: 3, BRIEF_MAX: 20, TIMED_OVER: 2, SCRUB: 10, RESYNC: 2 },
  RADAR: { x0: -3584, y0: 4096, span: 7168 },     // tools/make_radar.py region (overview pos_x/pos_y, 1024 px x scale 7.00; short front 18 Nov 2026)
  // seconds in the briefing room: at the first spawn, as a round starts, after a death. They count only while CS2 lets people move (roundHold)
  LOBBY_FIRST: 6.0, LOBBY_ROUND: 6.0, LOBBY_RESPAWN: 1.5,
  // CS2 shows its team intro as a match starts (mp_restartgame starts one): hangar camera, stock agents, everybody frozen for 6.5 s. Off, and read
  // back every EVERY s for LOAD_FOR s after the map start and ROUND_FOR s after a round start, because CS2's mode config is run after this script
  // The respawn rules as well (audit of 27 Dec 2026: with one of them back at 0 nobody comes back). The rest of CVARS goes out again once AGAIN s after the
  // map start and at every round start, without KEEP: those two belong to a server that set its own
  ROUNDCFG: { ENFORCE: { mp_team_intro_time: 0, mp_freezetime: 0, mp_respawn_on_death_t: 1, mp_respawn_on_death_ct: 1 }, AGAIN: 2, BOOL: ["mp_respawn_on_death_t", "mp_respawn_on_death_ct"], KEEP: ["mp_timelimit", "mp_roundtime"], EVERY: 2, LOAD_FOR: 45, ROUND_FOR: 6 },
  MORTAR_CHANCE: 0.4,        // chance a new player is put on a mortar crew (if a seat is free)
  ROTATE_CHANCE: 0.12,       // on respawn, chance to be moved to the other ground role ("a taste of everything")
  ROLE_SWAP: { COOLDOWN: 15, COMBAT: 5 },   // rifleman <-> mortar crew in the same life: seconds between swaps, seconds after a fight
  CREWS: 2,                           // mortar pits a side (short front, 18 Nov 2026: was 5)
  // WW1 weapons come from the addon's weapons.vdata (models, magazines): T Gewehr 98 = weapon_awp, Luger = weapon_glock;
  // CT Lee-Enfield = weapon_ssg08, Colt M1911 = weapon_hkp2000. Streak upgrade: T Mondragon = weapon_scar20, CT Winchester 1907 = weapon_g3sg1
  // (since 23 Dec 2026: which stock hand animation fits which gun decides; until then the Mondragon was the g3sg1 and a Lewis gun the scar20).
  // Magazines, zoom and models are the vdata's: this file, scripts/weapons.vdata and the gun models go into one build (tools/check_guns.py).
  INF_RIFLE: { 2: "weapon_awp", 3: "weapon_ssg08" },
  INF_PISTOL: { 2: "weapon_glock", 3: "weapon_hkp2000" },
  STREAK_UPGRADE: 3,                   // kills without dying -> upgrade
  UPGRADE: { 2: "weapon_scar20", 3: "weapon_g3sg1" },
  RIFLE_NAME: { 2: "Gewehr 98", 3: "Lee-Enfield" }, UPGRADE_NAME: { 2: "Mondragon self-loader", 3: "Winchester 1907" },
  // the server's switch "CS2's own guns" (mail g1.0, plugin CONTRACT.md section 21): these take the place of the five above for the whole map. Stock numbers count then, so both
  // sides get the same bolt rifle: the AWP under the Gewehr 98 would kill with one shot (ours does 88, as the SSG 08). The streak rifles are equal in stock (80, 20 rounds)
  GUNS_CS2: {
    INF_RIFLE: { 2: "weapon_ssg08", 3: "weapon_ssg08" }, INF_PISTOL: { 2: "weapon_glock", 3: "weapon_hkp2000" }, UPGRADE: { 2: "weapon_g3sg1", 3: "weapon_scar20" },
    RIFLE_NAME: { 2: "SSG 08", 3: "SSG 08" }, UPGRADE_NAME: { 2: "G3SG1", 3: "SCAR-20" },
  },
  INF_ARMOR: 50,
  HEAL_RADIUS: 120, HEAL_HP_PER_S: 12, HEAL_ARMOR_PER_S: 25,
  STATION_RADIUS: 72,
  TARGET_EXT: 3600,                    // targeting map covers x, y in [-EXT, EXT] (render_sight.py); the pits (x 3200) and the wood (to y 2500); was 4600
  TARGET_STEPS: 192,
  SIGHT_SPEED: 60, SIGHT_FINE: 14,     // steps per second
  SHELL_RADIUS: 220, SHELL_DAMAGE: 190, SHELL_FULL: { FROM: 32, TO: 64, RADIUS: 170, DAMAGE: 180 }, TRENCH_COVER: 0.35,   // up to FROM players on the two sides the first two; a fuller server has more men per shell, so the burst shrinks to SHELL_FULL at TO
  SPREAD_BASE: 70, SPREAD_PER_UNIT: 0.035,
  FLIGHT_BASE: 2.2, FLIGHT_PER_UNIT: 1 / 1500,
  // after a shot the barrel is cleaned before the next round goes in: CREW s with two men at the tube, SOLO s for one alone (NEAR: how close
  // the second man has to be, alive). skink52, 24 Dec 2026: "6 to 8 seconds for a good crew"; 25 Dec: alone "a little shorter maybe 8" (was 10). Then load and fire.
  TUBE_CLEAN: { CREW: 6, SOLO: 7.5, NEAR: 350 },
  MORTAR_FIRE_ANIM: "fire",
  FRIENDLY_SPLASH: false,
  POOL: 12,
  AMBIENT_MIN: 3, AMBIENT_MAX: 9, AMBIENT_CLEAR: 550,   // cosmetic no man's land bursts (seconds between, min distance to any player)
  AIR_ENABLED: true, AIR_SLOTS: 5, AIR_LIVES: 2,
  AIR_CHANCE: 0.12,          // on respawn, chance a ground player is posted to the aerodrome (if a plane is free; + merit, + first flight)
  // arcade flight (mouse aim: the plane turns toward where the pilot looks; W/S throttle, A/D roll, LMB guns, RMB bomb)
  AIR: {
    SPAWN_ALT: 1100, V_STALL: 420, V_MIN: 520, V_CRUISE: 1150, V_MAX: 1650, ACCEL: 0.6, DIVE_GAIN: 520,
    TURN_SLOW: 0.45, ROLL_SIGN: 1, PITCH_SIGN: -1, MODEL_YAW: 0,              // models' noses point at +x (Source pitch: positive = nose down)
    // tw33 flight feel ported from an earlier flight project of ours (steerAim / turnRate / flightStick / boundsWeight / anglesNear / cameraRay),
    // retuned for biplanes: the nose slerps toward the aim (proportional, capped by a speed-dependent turn rate), the bank comes
    // from the yaw rate, A/D add a free roll (no auto level) that never fights the mouse.
    STEER: { RATE: 62, REF_SPEED: 1150, MIN_SPEED: 300, MIN_RATE: 40, MAX_RATE: 75, GAIN: 4, PITCH_LIMIT: 75,
             BANK_GAIN: 0.8, BANK_MAX: 65, BANK_RATE: 150 },
    ROLL: { RATE: 120, IN: 0.15, OUT: 0.10 },
    BOUNDS: { AHEAD: 1.5, HARD: 600, HARD_Z: 400, FAR: 1350, HOME_Z: 2000 },     // soft walls = BOX_X / BOX_Y / ALT_MAX
    // past the main map's ground (X, Y) only the painted country of the 3D skybox lies below: an aircraft is held up to FLOOR out there. The climb (slope
    // CLIMB) starts as late as it can to be up LEAD u before the edge, and eases off over the last SOFT u; below CRASH past the edge he is lost
    EDGE: { X: 7168, Y: 6144, FLOOR: 1500, SOFT: 300, LEAD: 700, CLIMB: 0.5, CRASH: 250 },
    NOSE: 90, PULLUP_EVERY: 8, PULLUP_SECONDS: 1.5,
    GUN_GIMBAL: 3,                               // guns converge on the crosshair within this many degrees of the nose
    CAM_BACK_FAST: 440, CAM_TAU: 0.35, CAM_MIN_STEP: 4, CAM_EVERY: 2 / 64, CAM_SNAP: 6, CAM_RETURN: 0.3,   // camera eases back with speed
    GUN_AMMO: 500, GUN_RELOAD: 6, SMOKE_HP: 45,
    COCKPIT: { back: -40, up: { 2: 91.5, 3: 87.5 } }, VIEW_DEFAULT: "cockpit",   // E in the air changes to "chase" and back, kept for his next flights (first person since 26 Dec 2026): the eye of each side's pilot (2 = T, Dr.I; 3 = CT, SPAD; planes.json "eye")
    // needs the larger sky brush of tools/patch_edge.py (+-10240, +-9472, to 7680). Without it: 6500, 5500, 5000 and BOUNDS.FAR 450 (24 Dec 2026)
    BOX_X: 7500, BOX_Y: 6500, ALT_MAX: 5400, ALT_MIN: 120,
    GUN_INTERVAL: 0.09, GUN_DAMAGE: 16, GUN_RANGE: 5200, GUN_SPREAD: 0.014,
    // where the rounds and tracers start, in the aircraft's own axes [ahead, to port, up] (planes.json "muzzles"): the Dr.I's two guns fire turn about
    MUZZLES: { 2: [[109.4, 6.2, 86.3], [109.4, -6.2, 86.3]], 3: [[99.8, -3, 83]] },
    // the blurred airscrew in flight (its model is what the map's hidden prop tw_prop_spin_<tg> shows, tools/patch_planes.py; without that prop
    // the solid one turns on): it turns RATE deg/s, the solid one 900 + 1500 x throttle. ON: false = never
    PROP_BLUR: { ON: true, RATE: 200 },
    BOMBS: 2, BOMB_REARM: 18, BOMB_RADIUS: 420, BOMB_DAMAGE: 240, GRAVITY: 800,
    // pilot sights on the pilot's own HUD (17 Nov 2026: the world sight props were seen by everyone on the ground). Points are projected
    // from the chase / cockpit camera: FOCAL px per unit of view tangent at 1080 high (CS2's 90 degrees across 4:3, as IRONFRAME; the
    // custom camera using that FOV is unverified in CS2), snapped to STEP px, NX / NY steps either side of the centre (must match
    // tools/tw_hud.py SIGHT_GRID). Past EDGE_X / EDGE_Y (a 16:9 screen less the mark, above CS2's health row) it becomes an edge arrow.
    // The bomb ring marks where a bomb dropped now lands: RING_ART px across, smaller the farther away it lands (RING_SCALES[k] from RING_FAR[k] u on).
    SIGHT_HUD: { FOCAL: 720, STEP: 12, NX: 97, NY: 44, EDGE_X: 880, EDGE_Y: 384, RING_ART: 72,
                 RING_SCALES: [0.5, 0.65, 0.8, 1], RING_FAR: [3000, 2000, 1200, 0] },
    // aircraft are solid to each other: bodies that touch both crash (60_air tickRams). BODY = boxes [x0, x1, y0, y1, z0, z1] in the aircraft's own axes
    // [ahead, to port, up], from the models' hulls: fuselage, wings with their struts, tail. SAFE s after take-off nobody can be rammed;
    // STEP u of closing between two looks inside a tick; script pilots steer clear of whoever comes within AVOID u of them in the next AVOID_T s
    RAM: { ON: true, SAFE: 5, STEP: 12, NEAR: 420, AVOID: 520, AVOID_T: 2.5,
           BODY: { 2: [[-76, 117, -16, 16, 45, 84], [46, 97, -140, 140, 42, 116], [-104, -26, -50, 50, 60, 80]],
                   3: [[-97, 112, -16, 16, 40, 83], [31, 85, -152, 152, 44, 97], [-121, -52, -53, 53, 62, 92]] } },
    HIT_SCALE: 0.4, HIT_MIN: 12,                 // rifle bullets on a plane: weapon damage x scale (at least HIT_MIN) to the pilot
    CRASH_CREDIT: 10,                            // seconds a hit keeps kill credit for a crash
    CAM_FOLLOW: { x: 0, y: 0, z: 70 }, CAM_OFFSET: { x: -380, y: 0, z: 70 },
    PILOT: { back: -46, up: 30 },                // (hidden) pilot pawn relative to the plane origin: in the cockpit
    TRACER_EVERY: 3, TRACER_SPEED: 9000, SIGHT_DIST: 1600, GUN_SOUND_EVERY: 1,   // effects: every Nth round a tracer / gun sound; gun-sight pip distance
    // the engine and the wind (24 Dec 2026; tools/sounds.py BANDS, WINDS): the revs in steps, each a loop of its own that slides into the next. 0 = throttle
    // shut (IDLE: below the first number, until above the second), 1..5 by STEPS of (THROTTLE x throttle + the rest x airspeed); HYST = how far past a step
    // before it changes, GAP = the least seconds between two changes, RENEW = a loop is started again after this long (it dies by itself after 20 s)
    ENGINE: { IDLE: [0.06, 0.14], STEPS: [0.25, 0.45, 0.65, 0.85], WIND: [0.2, 0.55, 0.95], THROTTLE: 0.55, HYST: 0.03, GAP: 0.4, RENEW: 14 },
    // dive sound (tw.plane_dive, 3 s): the nose PITCH degrees below the horizon at SPEED or more starts it on a free emitter of the pool
    // tw_plane_dive_1..EMITTERS (tools/patch_sounds.py), lent to the aircraft for LEN s; re-armed once the nose is back above REARM and
    // GAP s have passed. No free emitter (or a map without them): that dive is silent
    DIVE: { PITCH: 25, REARM: 10, SPEED: 900, GAP: 6, LEN: 3, EMITTERS: 4 },
  },
  // The normal uniforms: put on in the briefing room after every spawn, picked by player slot (50_roles uniform). A uniform from the server's
  // shop (SHOP below) goes before them; there is no other way to change a look. UNIFORMS_ON false = stock agents instead of these.
  // Only models the map itself has loaded are ever used: each needs a hidden prop_dynamic tw_uniform_N (tools/patch_uniforms.py adds one per
  // model in models/tw/players), and the script reads what those props show. So a list may name models before the map has them: while none
  // of a side's UNIFORMS is there it wears UNIFORMS_OLD, and when the build that has them is up nothing here needs an edit.
  UNIFORMS_ON: true, UNIFORM_DELAY: 0.25,
  UNIFORMS: {
    2: ["bf1gw_inf_1", "bf1gw_inf_2", "bf1gw_inf_3", "bf1gw_inf_4", "bf1gw_inf_5", "bf1gw_inf_6"].map(soldierModel),                          // German
    3: ["bf1_uk_assault", "bf1_uk_scout", "bf1_uk_support", "bf1_uk_scout_2", "bf1_uk_assault_2"].map(soldierModel),                       // British
  },
  UNIFORMS_OLD: { 2: ["tw_de_a", "tw_de_b"].map(soldierModel), 3: ["tw_gb_a", "tw_gb_b"].map(soldierModel) },
  // blocked areas opened during the round: every map entity with this targetname is blown open (removed + explosion) at whichever
  // comes first, enemy kills by anyone since the round started or seconds since the round started. Map entities return every round.
  // times fit 8-minute rounds (skink52, 1 Dec 2026; before: 240 / 480 s in a 60-minute round).
  UNLOCKS: [
    { name: "woodsopen", kills: 15, time: 120, msg: "THE WOOD IS OPEN - North end of the fire trench" },
    { name: "undergroundopen", kills: 20, time: 150, msg: "THE MINES ARE OPEN - South end" },
  ],
  // the mines (81_mine.js; 25 Dec 2026). UNDER: below DEEP (behind |x| = SIDE already below Z), south of Y, |x| < X = earth over his head; open craters go down to -189. ROOM: the charge room of the British half
  // (x0, y0, x1, y1, z0, z1; the German one mirrored). A side whose men are alone in the enemy half's room for NEED s (bots help to hold it, one of them must be a man) lights the small charge:
  // both enemy mortars and their gas are out for OUT s, POINTS, a new one COOL s after the blast. Without them it runs back UNDO times as fast. WARN: s between two warnings to the other side
  // CHARGE, the small one (26 Dec 2026), in the British half's numbers: FUSE s from lit to blast, a warning for everybody within SEE u of AT (the burst, over the charge) and below TOP;
  // then death in the ROOM, and outside it DAMAGE falling off to R like a shell's, x TRENCH_COVER round a corner; own men too. PUSH u/s (LIFT up) throws the living, to PUSH_R, out of the
  // DOORS. Bots run out at BOT_SPEED by WAY_S or WAY_N (round the charge, the low walls and the corner), who is not out BOT_LAST s before the end is put at BOT_TO; within HOT none is put
  // down meanwhile. DUST: where the shells' dust stands in when the map has no tw_mine_dust; DUST_SPEED u/s it rolls. FUSE is also the length of the sound tw.mine_fuse (tools/sounds.py)
  // FINISH, the big mine, is OFF until skink52 has seen the small one: once a round for a side at SHARE of the limit: HOLD s, FUSE s in which CUT s of enemies alone cut the leads, then POINTS_SHARE of the limit;
  // BLAST: |x|, y of the bursts in the enemy's south bays; men deployed less than SPARE s ago are not hurt; DAMP s of afterdamp in the room (DAMP_DPS)
  MINE: {
    ON: true, EVERY: 0.25, UNDER: { X: 2300, Y: -890, Z: -100, DEEP: -195, SIDE: 1536 }, ROOM: [1024, -1424, 1376, -1168, -420, -250],
    NEED: 10, UNDO: 2, OUT: 60, POINTS: 5, COOL: 150, WARN: 15,
    CHARGE: { FUSE: 10, AT: [1200, -1296, -348], TOP: -300, SEE: 760, R: 620, DAMAGE: 230, PUSH: 460, LIFT: 150, PUSH_R: 950, DOORS: [[1280, -1472], [1184, -1144]],
              WAY_S: [[1260, -1394], [1260, -1570], [1180, -1596]], WAY_N: [[1184, -1184], [1184, -1100], [1090, -1044], [930, -1044]], WAY_W: [[992, -1484],[900, -1560]],      // = CHARGE_WAYS in tools/mine_plan.py; W: from the west door. A man needs 16 each side: the post of the south door ends at x 1241
              BOT_SPEED: 230, BOT_LAST: 2.5, BOT_TO: [880, -1560, -391], HOT: 330, DOORWAY: 240, DUST: [[1280, -1500], [1184, -1130], [1080, -1590], [1420, -1600]], DUST_SPEED: 800 },
    FINISH: { ON: false, SHARE: 0.8, HOLD: 20, FUSE: 20, CUT: 5, CUT_POINTS: 2, POINTS_SHARE: 0.1, DAMP: 12, DAMP_DPS: 6,
              BLAST: [[1600, -900], [1500, -780], [1610, -700], [1480, -930]], RADIUS: 330, DAMAGE: 170, SPARE: 8 },
    HEAR_EVERY: 2, HEAR_SPEED: 150, POST: { x: 504, y: -1064, z: -392, R: 58 }, STORE: { x: 1072, y: -1806, z: -264, R: 100, TIME: 1.5, EVERY: 60 },
    GALLERIES: [{ name: "Haulage way", box: [320, -1680, 1568, -1328, -420, -262] }, { name: "High drive", box: [320, -1936, 1856, -1696, -290, -140] },
                { name: "Gallery", box: [0, -1264, 1536, -1008, -420, -262] }, { name: "Hall", box: [0, -1936, 320, -1328, -420, -140] }],
  },
  // front score (10 Dec 2026, 80_score.js): every enemy kill KILL, an aircraft brought down PLANE more, a raider stopped STOP_RAID more;
  // each man inside the enemy's works (ZONE: |x| X0..X1 from his own side's sign, |y| < Y, z Z0..Z1) RAID every RAID_EVERY s after the
  // first check. First to the limit (LIMIT_BASE + LIMIT_PER x players on a side, rounded to 5, LIMIT_MIN..LIMIT_MAX; it only grows during
  // a round) or the side ahead END_AT s before the round clock ends wins; TerminateRound with END_DELAY s to the next round.
  FRONT: { KILL: 1, PLANE: 2, STOP_RAID: 1, RAID: 1, RAID_EVERY: 4, WARN: 12,
           ZONE: { X0: 1560, X1: 2320, Y: 1010, Z0: -100, Z1: 140 },
           LIMIT_BASE: 40, LIMIT_PER: 5, LIMIT_MIN: 60, LIMIT_MAX: 300, END_AT: 2, CLOCK_JUMP: 1.5, END_DELAY: 7, STUCK: 20, ROUND_SECONDS: 480,
           // a rifleman at an enemy mortar (within R u of its tube, |dz| < DZ) holding E for TIME s spikes it: it cannot fire for OUT s,
           // its loaded round is lost, POINTS to his side
           SPIKE: { R: 80, DZ: 90, TIME: 3, OUT: 45, POINTS: 5 } },
  // star shells (10 Dec 2026, 77_flares.js; rigs from tools/patch_flares.py): one goes up from a random side's fire trench (TRENCH_X, the
  // bay line) every EVERY s (the first FIRST s into the round), OUT u over no man's land, APEX u above the ground there; it climbs for
  // RISE s, lights (brightness up over IGNITE s, flicker every FLICKER s), sinks FALL u/s on a wind of up to DRIFT u/s for BURN s and fades
  // over the last FADE s. Raiders in a trench: its defenders send one up RAID_SOON s later, RAID_OUT u out, then no sooner than RAID_COOL.
  // At most MAX_LIT burning at once (each is a dynamic shadowed light).
  // 76_spot: an aircraft within R (2D) of an enemy on the ground and at most ALT above him spots him for LASTS s: red crosses on its side's
  // plotting maps (MARKS, = tools/tw_hud.py SPOTS), a toast to the pilot and the crews (TELL s apart), POINTS to the pilot for a mortar
  // kill on a spotted man; script crews aim at spotted men with AI_SIGMA x their spread
  SPOT: { R: 650, ALT: 1400, LASTS: 12, EVERY: 0.5, TELL: 8, MARKS: 6, POINTS: 1, AI_SIGMA: 0.6 },
  // 78_barrage: a side trailing by max(TRAIL_MIN, TRAIL_SHARE x limit) gets a creeping barrage on the enemy fire trench (WARN s warning,
  // SHELLS shells over LASTS s, FLIGHT s each), then a PUSH: its raids score RAID_MULT x and its bots may cross no man's land.
  // Not in the first AFTER s of a round or the last END_GUARD s; MAX a side a round, COOL s apart. Nobody is credited: it scores nothing
  // what is heard of a shell before it bursts (24 Dec 2026; tools/snd_air.py SHELL_LEAD, BOMB_LEAD: the sounds are exactly this long): a mortar bomb's flutter
  // from the emitters tw_whistle_snd_1..SPLIT, a heavy shell's rush from the rest of the POOL
  INCOMING: { MORTAR: 1.35, HEAVY: 2.25, SPLIT: 6 },
  BARRAGE: { TRAIL_MIN: 12, TRAIL_SHARE: 0.15, AFTER: 60, COOL: 150, MAX: 2, END_GUARD: 45, WARN: 7, SHELLS: 16, LASTS: 12, FLIGHT: 2.6,
             SPREAD: 110, RADIUS: 280, DAMAGE: 120, PUSH: 35, RAID_MULT: 2, FLARE_OUT: 60 },
  // gas shells (10 Dec 2026, 79_gas): a gas bomb per tube every EVERY s (FIRST s into the round), [R] at the ammo box; the cloud grows
  // R0 -> R1 over GROW s, drifts at WIND u/s, lasts LASTS s, hurts the other side DPS a second (from BELOW under the burst to ABOVE
  // over it); the burst itself BURST_DMG within BURST_R. AI crews load one when AI_CLUSTER men stand at their target. PARK_Z = tools/patch_gas.py
  // UNLOCK: mortar kills one crewman needs in one life before his tube gets gas at all (skink52, 24 Dec 2026)
  GAS: { UNLOCK: 2, EVERY: 120, FIRST: 75, LASTS: 22, GROW: 5, R0: 110, R1: 300, WIND: 14, BELOW: 260, ABOVE: 150, DPS: 8, TICK: 0.5, BURST_R: 90,
         BURST_DMG: 25, AI_CLUSTER: 2, PARK_Z: 2300 },
  FLARES: { EVERY: [16, 38], FIRST: [20, 45], TRENCH_X: 1641, OUT: [300, 760], APEX: [560, 780], RISE: 1.4, IGNITE: 0.5, FLICKER: 0.12,
            FALL: 48, DRIFT: 26, BURN: 11, FADE: 1.8, RAID_SOON: 3, RAID_OUT: 140, RAID_COOL: 12, MAX_LIT: 2,
            PARK_Z: 2400 },   // = tools/patch_flares.py PARK_Z (rig k parks at x -240 + 160 (k - 1), y 0)
  // the round's light (skink52, 11 Dec 2026, 74_weather.js): P_NIGHT / P_DAWN chance, the rest dusk. Only tw_mist (env_gradient_fog, the
  // map's one distance fog; BASE = tools/patch_fog_2.GRADIENT) moves: the light is baked night. Dawn: a thick pale mist on the wire
  // that holds HOLD s and burns off over BURN s to a thin cool haze; no star shells. Dusk: a clear warm start that closes in to the
  // night mist over DARK s; star shells only after that. STEP s between fog updates (inputs sent only when a value moved).
  WEATHER: { P_NIGHT: 0.5, P_DAWN: 0.25, STEP: 2,
             BASE: { C: [48, 54, 64], MAX: 0.22, START: 900, END: 7000 },
             DAWN: { FROM: { C: [88, 92, 98], MAX: 0.45, START: 150, END: 4200 }, TO: { C: [60, 65, 74], MAX: 0.20, START: 900, END: 7000 },
                     HOLD: [40, 80], BURN: [150, 210] },
             DUSK: { FROM: { C: [68, 60, 55], MAX: 0.20, START: 900, END: 7000 }, DARK: [150, 210] },
             // the map build with the ground band (entity tw_mist_low, heightfog on; tools/patch_fog_2.py GRADIENT = BAND.BASE): full at and below
             // world height Z0, gone at Z1, shaped by VE (sandbag crest 22, eyes on the fire step 36): crests, heads and skyline stay clear
             BAND: { BASE: { C: [66, 73, 88], MAX: 0.52, START: 200, END: 950, Z0: -24, Z1: 34, VE: 1.5 },
                     DAWN: { FROM: { C: [98, 101, 106], MAX: 0.80, START: 100, END: 1100, Z0: -20, Z1: 60, VE: 2 },
                             TO: { C: [74, 80, 92], MAX: 0.48, START: 200, END: 1000, Z0: -24, Z1: 34, VE: 1.5 } },
                     DUSK: { FROM: { C: [84, 79, 78], MAX: 0.50, START: 200, END: 1000, Z0: -24, Z1: 34, VE: 1.5 } } },
             // distant gun flashes in the dark (rigs tw_gunflash_<ct|t>_1..RIGS far behind each side, tools/patch_dress.py): a battery's
             // ripple of SHOTS flashes on neighbouring rigs GAP s apart, every EVERY s; each flash ON s; the side's rumble SND_DELAY s later
             GUNS: { RIGS: 6, EVERY: [7, 18], SHOTS: [2, 5], GAP: [0.25, 0.8], ON: 0.22, SND_DELAY: [0.8, 1.6] } },
  // rain (skink52, 2 Dec 2026): a round has a shower with this chance, from START (s after the round start, min..max) for LASTS seconds.
  // The map's relay tw_rain runs it (tools/p_rain.py); CHANCE 0 = never. In game: ent_fire tw_rain FireUser1 / FireUser2.
  RAIN: { CHANCE: 0.5, START: [10, 150], LASTS: [120, 240] },
  // 8-minute rounds, at most 50 minutes on the map (skink52, 1 Dec 2026): CS2 finishes the round in play when mp_timelimit runs out,
  // so 42 + 8 = 50. A server that sets its own mp_timelimit after the map loads (slime-mg) keeps its own.
  CVARS: ["mp_respawn_on_death_t 1", "mp_respawn_on_death_ct 1", "mp_respawn_immunitytime 0", "mp_freezetime 0", "mp_team_intro_time 0",
          "mp_roundtime 8", "mp_timelimit 42", "mp_buy_anywhere 0", "mp_buytime 0", "mp_death_drop_gun 0", "mp_weapons_allow_map_placed 1",
          "mp_free_armor 0", "mp_solid_teammates 1", "mp_give_player_c4 0"],
  // ---- bots (85_ai.js; docs/REVIEW_SCRIPT_1.md "Step 4"). CS2 bots are players: the script cannot steer their legs,
  // so infantry bots are PLACED (deploy targets, a leash) and the pilot / mortar roles are run by the script while the bot's pawn sits in
  // the seat. No bots by default (skink52, 1 and 23 Dec 2026), and the map never adds or removes one. They come from the server alone (bot_add,
  // bot_quota; no chat command: every player could use it). At each round start the script looks once whether bots are there: if so they get
  // everything for that round (posts, tubes, aircraft). Where the number comes from at the map start: botsAtStart (90_main).
  BOTS: {
    // sent once the first bot is in the game. The nav build starts at the player starts, which are in the closed briefing room: with this rule on, CS2's
    // bots refuse every path in the trenches and stand still (in game 23 Dec 2026, 38 bots: 1 of 24 walked with 1, 12 of 24 with 0, then 36 of 38)
    CVARS: ["bot_path_require_reachable_goal 0"],
    LEASH: 80, LEASH_Z: 160, LEASH_TIME: 3,   // a bot this close (dz) to a still-closed area's blocker for LEASH_TIME goes back to a post
    JAM: { MOVE: 40, MATE: 44, TIME: 20, HUMAN: 700 },   // bots wedged into each other: no step of MOVE for TIME s with a mate inside MATE, away from his own post, out of a fight and with no human within HUMAN: he goes to another post
    LEASH_AVOID: 400,          // the leash's post is at least this far from a closed blocker
    CHECK: 1.0,                // seconds between a bot's out-of-play checks
    // the ladders up to the wood (CT; T mirrors x): CS2's bots walk on to them and hang there, several on one line. After LADDER_TIME: put into that area
    LADDERS: [{ x: 1716, y: 1001, area: "woodsopen" }], LADDER_R: 24, LADDER_TIME: 4,
    NML_X: 1450, NML_Y: 830, NML_ZMIN: -150,     // no man's land (tools/check_play.py T5): |x| < NML_X, |y| < NML_Y, above the galleries
    LOBBY_Z: -1500,            // a deployed bot below this is back in the briefing room
    FAR: 1500,                 // farther than this from every post (both sides), dressing station and opened area point: out of play
    OUT_TIME: 3,               // seconds out of play (no man's land, briefing room, far) before the bot goes back to a post
    COMBAT_GRACE: 6,           // the "far" check waits while the bot hurt or was hurt this recently
    FIRE_SHARE: 0.8,           // share of post deploys to the fire trench (the rest: the support trench)
    AREA_SHARE: 0.35,          // once an area is open, this share of bot deploys go to it (its sap head / ladder post or inside it)
    AREA_MAX: 4,               // at most this many bots of a side deployed into one opened area at a time
    // inside the opened areas (CT side; T mirrors x): tools/layout.py ground + 8 (woods clearing, the step-5 seeds) and the tunnel landing
    AREAS: {
      woodsopen: [{ x: 605, y: 2010, z: 10 }, { x: 1110, y: 1780, z: 10 }, { x: 1110, y: 2230, z: 6 }],         // short front: woods y - 1920
      // the mine galleries, on ground that keeps its nav after tools/patch_nav.py (it cuts the southern gallery): the landing at the foot
      // of the sap, the northern gallery (duckboard top + 8) and the chamber edge where that gallery comes in (x 150 mirrors to -150: at 130 the
      // British post stood in a wire reel,
      // so the two sides meet in the chamber). The user's sap benches are steps: players get in crouched (check_play T9, simulated)
      undergroundopen: [{ x: 2060, y: -1600, z: -256 }, { x: 1264, y: -1220, z: -384 }, { x: 900, y: -1500, z: -384 }, { x: 1160, y: -1760, z: -256 }, { x: 262, y: -1400, z: -384 }],   // galleries y + 1920
    },
  },
  AI: {
    MIN_HUMANS: 4,             // a side with fewer active humans than this gets script-run pilots and mortar crews (AFK humans do not count)
    PILOTS: 1, CREWS: 2,       // per side, bots permitting
    MAX_SHARE: 0.5,            // at most this share of a side's bots leave the infantry
    DIRECTOR_EVERY: 1.0,
    // pilot: patrols over the enemy line, gun and bomb runs on enemy infantry; slow to react and inaccurate on purpose
    CRUISE_ALT: 1000, MIN_ALT: 420, ARRIVE: 900, THINK: 0.25,
    STRAFE_RANGE: 3600, GUN_MAX: 2600, AIM_CONE: 12, REACT: 1.2, AIM_ERR: 0.03, ATTACK_TIME: 16, ATTACK_COOLDOWN: 8, BOMB_ERR: 300,
    // crew: one bot runs a tube alone at the table: plots a cluster of enemy infantry, "fetches and loads", fires
    CREW_THINK: 3, CREW_LOAD: 9, CREW_SIGMA: 160, CLUSTER_R: 420,
  },
  AFK: { PILOT: 60, CREW: 120 },   // seconds with no key, look or step: a pilot is brought down to the trench (infantry), a crew seat is freed
  ASSIST_MIN: 41,                  // the mortar loader's share of a hit is at least this much health damage when the victim can take it (assist)
  PERF_EVERY: 60,                  // seconds between "[tw] perf:" console lines (script time per tick, players, flights, shells, errors)
  // ---- the server plugin WarfareMode (35_server.js, 36_shop.js; docs/SERVER_SHOP.md). It sells uniforms for the server's credits and pays
  // credits for what happens here. The map reports and asks, never more: no price, no amount and no SteamID is in this script. No plugin on
  // the server: at most three console lines after the map start and after each round start, and the map plays as it always did.
  SERVER: {
    ON: true,                  // false = never send a line
    PROTOCOL: 1, VERSION: "1.2",
    CMD: "tw_evt",             // map -> plugin: "echo tw_evt <slot> <op> [args]"
    MAIL: "tw_mail.",          // plugin -> map: the name of the entity that comes with the input (tw_mail.<seq>.<payload>)
    HELLO_EVERY: 20, HELLO_MAX: 3,   // seconds between hellos until it answers; at most this many per map start and round
    PING_EVERY: 10, ANSWER_WAIT: 3,  // a ping that often; no answer in ANSWER_WAIT s = asked once more, then the plugin is gone
    LOST_MAX: 3,               // gone that often on one map: it is not called any more
    LINES_PER_TICK: 12,        // console lines a tick at most, the rest wait
    MAIL_SCAN: true,           // an input without its entity: look the newest mailbox up among the info_targets
    // what this map reports (srvEvent; the places are in docs/SERVER_SHOP.md). What each is worth is the server's credits.json, trench part
    EVENTS: ["kill", "killbot", "assist", "mortar", "aircraft", "defend", "spotter", "raid", "gun", "roundwon"],
    RAID_TICKS: 5,             // "raid": every 5th FRONT.RAID_EVERY tick that scores for him in the enemy's works = 20 s held
    RAID_LOOK: 1,              // looked at that often between two ticks: a man seen outside gets no part of a "raid" for the second one
    GUN_USED: 60,              // "gun": only a mortar that a crew serves, or that fired in the last GUN_USED s (an empty pit is no deed)
    AWAKE: 60,                 // "raid" and "roundwon", and the crew of a "gun": a key or a turn of the view in the last AWAKE s
    WIN_SECS: 120,             // "roundwon": only for a man who first deployed for the winners at least this many seconds ago
  },
  SHOP: {
    ON: true,                  // false: nobody wears anything from the shop. The credits go on
    PACK: true,                // also uniforms of the server's own model pack (models/player/..., loaded by the plugin), not only models of this map
    MAX: 24,                   // uniforms at most: each one of the server's pack costs every player memory (those of this map are loaded anyway)
    SETTLE: 5,                 // the list has settled when nothing was announced for so many seconds: only then is an id the map does not know refused
    ASK: 5, ASK_TRIES: 3, ASK_SLOW: 60, PUMP: 0.5,   // no answer to "what does he wear": again after ASK s, ASK_TRIES times, then every ASK_SLOW s
  },
};
// (a function declaration: CONFIG above already uses it)
function soldierModel(slug) { return "models/tw/players/" + slug + "/" + slug + ".vmdl"; }
const T = 2, CT = 3;
const tagOf = (team) => (team === T ? "t" : "ct");
const enemyOf = (team) => (team === T ? CT : T);
const ROLE_NAME = { infantry: "RIFLEMAN", mortar: "MORTAR CREW", air: "PILOT" };
