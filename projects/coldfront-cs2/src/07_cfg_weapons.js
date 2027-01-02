// ------------------------------------------------------------------ 07_cfg_weapons: projectiles, blasts, launchers, missiles, mines, repair, AA guns
// Numbers: DECISIONS, then the phase 1 reports g1 (AA gun, missile damage) and g2 (hold, trigger, flight, flares), then r6. u, seconds, degrees.
// What a hit does to a tank is CONFIG.TANK.DMG (05), not here. Nothing here has been seen in CS2.
CONFIG.PROJ = {
  OUT: 1500, SKY: 9000, DEEP: 1500,              // u outside the play area at which a projectile is forgotten
  LINGER: 0.12,                                  // s a spent rocket's prop waits where it hit, trail off, before it is parked: no smoke line to the parking place
  PLATE: 0.7071,                                 // a roof hit counts as "top" only when it comes down at 45 deg or steeper; else the plate the gunner saw
};
// men in a blast: full damage inside r0, EDGE at r1, one line of sight each. TRACES a tick; the outer men (beyond NEAR of r1) wait for the next tick first
CONFIG.BLAST = { TRACES: 12, NEAR: 0.7, COVER: 0.4, QUEUE: 128, LIFT: 12 };
// Four stock weapon classes, chosen by how the hands hold them (docs/LAUNCHER_HANDS.md), carry our launcher models. The server's shop must not sell these four on this map; their own shot is made harmless in the addon's weapons.vdata and refused in the script.
// w / e = the side the tube was built for. The walking speed with a tube (200 u/s) is vdata, not script.
CONFIG.LAUNCHER = {
  WEAPON: { at: { w: "weapon_ump45", e: "weapon_mp9" }, aa: { w: "weapon_xm1014", e: "weapon_sg556" } },
  RACK: { R: 90, TUBES: 3, REFILL: 15, BACK_R: 130 },      // BACK_R: a tube dropped this near to its rack goes back on it
  DRAW: 0.5,                    // s after taking a tube before the key alone (no shot event) may fire it
  TWICE: 0.15,                  // both detectors saw one shot: the later one inside this time is dropped
  RELOAD: 5, BACK: 0.9,         // class launcher: s between two rockets; s from the last round to the rifle
  NOSE: 40,                     // u that must be free in front of the eyes, or the round stays in the tube
  GUARD: 64,                    // ticks between two looks whether the tube is still in his hands
  // MOUTH = where the tube's mouth is from his eyes, ahead, right, down: the round, the flash and the gas come out of it. JOIN = s in which the round slides from there onto the line of his cross
  MOUTH: [30, 6, 5], JOIN: 0.28,
  FIRED: 2,                     // rounds the clip of an anti-air tube shows after its shot: its model reads 0 and 1 as loaded (models/aa/handheld.py LOADED). An AT tube reads 0 as empty
  // the booster throws the round out at V; MOTOR s later (11 m) its motor lights: flame, light, smoke, noise, and it speeds up by ACC to VMAX. To 1,400 u it needs as long as the old 2,200 u/s did
  AT: { V: 1800, MOTOR: 0.24, ACC: 6000, VMAX: 2800, G: 60, LIFE: 1.75, R0: 40, R1: 180, DMG: 80, EDGE: 10, DIRECT: 200, AIR: 100 },     // DIRECT = a man hit by the rocket itself; AIR = the gunship
  // behind the tube: off for the first playtest (g2 7.6). TEAM: true = own men too
  BACKBLAST: { ON: false, LEN: 120, CONE: 30, DMG: 40, WALL: 60, SELF: 25, TEAM: false },
  PICKUP: { R: 70, LIFE: 20 },
  FIXED: { GAP: 1.5 },          // LAB.LAUNCHER.HANDS "fixed": he stands at the rack and the rack's own tubes fire
  BOT: { ON: true, MIN: 300, RANGE: 1400, EVERY: 32, SEEN: 0.9, MAN_GAP: 45, TEAM_GAP: 18, SPREAD: 0.045, LEAD: [0.55, 1.15],
         AIR_GAP: 20, AIR_MAN: 40 },             // a side's bots: s between two rockets, between two missiles; SEEN = s he must have had the tank in view
};
// what a hit looks and sounds like: boomAt(kind, ...) in 42_blast.js. FXPOOL = how many of each stand in the map (cf_fx_<name>_<n>, models/aa/launch_fx.py ENTITIES()). KIND: on the ground, on a wall,
// sound. A map without them plays the old burst and the old sound
CONFIG.BOOM = {
  FXPOOL: { launch: 6, eject: 3, ldust: 4, bl_ground: 5, bl_wall: 4, bl_armour: 4, bl_shell: 5, bl_mine: 3, bl_big: 3, bl_crumble: 2 },
  WALL: 0.6,                    // a surface whose normal points up less than this is a wall
  KIND: { rocket: ["bl_ground", "bl_wall", "rkhit"], armour: ["bl_armour", "bl_armour", "rkarmour"], shell: ["bl_shell", "bl_wall", "shellhit"], shellarmour: ["bl_armour", "bl_armour", "rkarmour"], mine: ["bl_mine", "bl_mine", "minehit"],
          big: ["bl_big", "bl_big", "bighit"], crumble: ["bl_crumble", "bl_crumble", "crumble"] },
  OLD: { rocket: "boom", armour: "boom", shell: "boom", shellarmour: "boom", mine: "boom", big: "bigboom", crumble: "bump" },
};
// at a rack, a pick-up or his crate SUPPORT carries ROCKETS and MINES a life; one of each comes back every REFILL s near a rack or his own crate
CONFIG.ENGINEER = { ROCKETS: 2, MINES: 2, REFILL: 25, R: 130 };
// 72 of 72 hits on the orbit without flares (test/test_weapons.mjs): what decides is the lock, the supply and the flares
CONFIG.MISSILE = {
  V: 700, MOTOR: 0.22, ACC: 3400, VMAX: 2600, LAT: 2600, TURN: 120, LEAD: 0.9, LIFE: 6, PROX: 90, DAMAGE: 200,
  CONE: 8, LOCK: 1.5, LOSE: 0.5, RANGE: 7500, MIN: 400, EVERY: 8, SIGHT_EVERY: 4,
  FLARE: { TURN: 400, SECS: 1.0, R: 60 },        // a beaten missile turns to the flare, cannot hit any more and bursts there or after SECS
  WARN: 0.5,                    // s between two warnings to the gunner while one is on its way
};
// laid with E held while he looks at the ground (LOOK deg down). GAP between two mines, PARK round a tank's start; PAD = u from the hull's box at which it goes
// off, under a tank faster than SPEED. AFTER = s a mine outlives its owner. R0, R1, DMG, EDGE: men beside it
CONFIG.MINE = { ALIVE: 2, LIFE: 120, AFTER: 30, SIDE_MAX: 10, HOLD: 1.5, AHEAD: 40, STEP: 40, LOOK: 50, GAP: 150, PARK: 260, PAD: 8, SPEED: 20, STOP: 3, R0: 40, R1: 150, DMG: 90, EDGE: 15, HIT_R: 16, CHAIN: 0.12 };
// by hand, every class. BACK = the work place, u behind the middle of the hull. 5 % a second, one man counts, nothing for PAUSE s after a hit (else a tank is repaired between two shells).
// PAY = share of the HP that makes one `repair` event, only for what enemies took
CONFIG.REPAIR = { RATE: 0.05, PAUSE: 10, R: 120, BACK: 110, MOVE: 30, FULL: 0.995, EVERY: 8, PAY: 0.25 };
// SUPPORT's blowtorch (skink52, 24 Dec): the Zeus class with our model, in his hands only while he works. Knives are the players' own: never given, taken or changed for it.
// The class decides the speed, not what he holds. RATE = share of the health a second; TRACK = s to free a stopped tank; SABOTAGE = share a second an empty enemy tank loses;
// SAY = s between two words to the driver; BACK = s from the last work until his gun is back; LIGHT = s until the flame burns. LIT / OUT = rounds the weapon shows: the flame's
// material reads them, and with 0 a click while it burns is an empty click, no shot. MOVE = u the work point must move before the sparks follow.
// SHOT = s without work after a shot from his gun, and without the torch after one from the torch; TELL = u from a damaged own tank at which SUPPORT is told of it, once.
// Switches: ON false = SUPPORT repairs like everyone; HANDS false = his speed, no weapon given; LIT 2 = should CS2 put an empty one away; FX, SOUND; TRACK 999 and SABOTAGE 0 = that part off
CONFIG.TORCH = { ON: true, HANDS: true, WEAPON: "weapon_taser", RATE: 0.15, TRACK: 2, SABOTAGE: 0.08, SAY: 10, BACK: 0.6, LIGHT: 0.6, LIT: 0, OUT: 1, FX: true, SOUND: true, MOVE: 6, SHOT: 1.5, TELL: 450 };
// the two neutral anti-air guns (DECISIONS): elevation 10 to 85 deg (no flag circle can be hit), 10 rounds a second, 6 HP a hit on the gunship, 12 on a man, hot after 4 s
CONFIG.AA = {
  RANGE: 8500, UP: 85, DOWN: -10, ARC: 180, V: 5000, RPS: 10, HEAT: 4, COOL: 3, HIT_AIR: 6, HIT_MAN: 12, SPREAD: 0.004, MAN_RANGE: 3000,
  WINDOW: 0.11,                 // s before and after the meeting point that the round is tested for: more than half the hull's length
  USE_R: 56,                    // how far past the seat a man reaches the gun, all round it: a model with a longer seat arm is not harder to get on
  STAND: 46, PIVOT: 60, MUZZLE: 90, CAM_BACK: 30, CAM_UP: 24, TRACE_EVERY: 3, SIGHT_EVERY: 2, TURN: 90,
  NAME: { zu23: "ZU-23", rh202: "RH 202" },
  // a bot at the gun: its miss in degrees (a new one every DRIFT ticks, slid to in between), s until its first round, s of fire and of pause
  BOT: { ERR: 5, DRIFT: 48, REACT: 1.5, BURST: 1.6, PAUSE: 0.9 },
};
