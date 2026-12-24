// ------------------------------------------------------------------ 05_cfg_tank: every number of the tank (docs/SCRIPT_PLAN.md section 11, DECISIONS "Tank")
// u, seconds, degrees. BOX, RING, TRUNNION and BARREL are docs/MODEL_SPEC.md's: ring centre from the hull's origin on the ground, trunnion from
// the ring centre (forward, up), BARREL = trunnion to muzzle. Both tanks play the same.
CONFIG.TANK = {
  BOX: { L: 300, W: 146, H: 105, DECK: 62 }, RING: [5, 0, 62], TURRET_BOX: [150, 120, 43], TRUNNION: [48, 18], BARREL: 232,
  // SKIN = how far off a wall the hull stays; ASSIST = deg/s a glancing wall turns the hull along itself, never against the keys;
  // SCRAPE = share of the speed a wall takes at most; GRAV, CLIMB: pull on a slope in u/s2 and the steepest one it climbs
  DRIVE: { STREET: 300, ROAD: 400, FIELD: 240, REV: 150, SLOW: 110, ACC: 170, BRAKE: 420, COAST: 200, PIVOT: 45, WFAST: 36, WACC: 110, WSTOP: 260, TURN_DROP: 0.6, ASSIST: 25, SKIN: 4, SCRAPE: 0.25, GRAV: 200, CLIMB: 32 },
  REV_STEER: false,             // true: A and D are swapped while it rolls backwards
  FIT: { TAU: 0.06, VZ: 260, VP: 90, SINK: 4 },      // hull to ground: time constant, u/s and deg/s at most, u a high point may sink into the tracks
  // Holes, trenches, banks, cliffs (docs/SCRIPT_TANK.md "Holes and drops"). Where the ground under the tracks is no longer one plane the hull is a stiff body with weight; on even ground nothing of this runs.
  // LIFT = u a hull that rests on its high points stands off the ground before that begins; G = pull in u/s2, MASS_Z = height of its centre of mass; GRIP = friction of the tracks (0.72 = holds on 35 deg), WALL = of the
  // tracks on a face steeper than 55 deg, STEP = the highest one they still get hold of (about 45 u slowly, 60 with a run; a kerb of 32 always), BODY = of the hull's own plates; WADE = share of the speed in water too deep to ford;
  // THUD = u/s of a landing that is heard, HURT: a fall harder than HURT[0] u/s costs HURT[1] hit points for each u/s more; CRUSH = u/s at which a hull that comes down on an enemy kills him
  // dead when it lies on its ROOF (deg of tilt) for ROOF_S, or on its SIDE and still for SIDE_S.
  // stuck: TRY = s a driver works the keys, MOVE = u it has to come away in that time, if not back onto its tracks (it rocks 100 u to and fro in a pit it does not leave); empty and stuck for OPEN s its own side may destroy it, after BOOM s empty it goes up by itself; STAY = s a driver may sit in a stuck
  // tank while others of his side are there. TRIAL = whether it can still drive off is tried on a copy of the hull: s for each of nine ways to work the keys, ticks of it a tick of the server, s between two rocks.
  // OUT = what a tank climbs out over, for the map of the ground it does not come home from (11_grid.js grHomeRun): u of a step, slope, u of a bank across a gap, u of the widest gap
  // SHOVE = s after another tank's push in which a fall is that driver's doing
  FALL: { ON: true, LIFT: 6, G: 800, MASS_Z: 36, GRIP: 0.72, WALL: 0.4, STEP: 60, BODY: 0.5, WADE: 0.55, THUD: 100, HURT: [700, 0.6], CRUSH: 80,
    ROOF: 115, ROOF_S: 0.8, SIDE: 65, SIDE_S: 1.5, TILT: 25, TRY: 6, MOVE: 200, OPEN: 3, BOOM: 60, STAY: 45, OUT: [62, 0.8, 44, 170], TRIAL: [5, 10, 1.25], SHOVE: 2 },
  TURRET: { YAW: 50, UP: 18, DOWN: 8, PITCH: 37.5, ON: 0.7, REST: 120 },      // YAW and PITCH: skink52's drive of 23 Dec. REST = deg/s the roof gun without a gunner turns back to the front of the turret
  GUN: { RELOAD: 5, V: 4500, G: 300, R0: 110, R1: 260, DMG: 110, EDGE: 20, FAR: [2800, 4500, 0.4], BASE_MAX: 1500, LIFE: 3, AMMO: "" },
  COAX: { ON: false, DMG: 20, RPS: 10, CONE: 0.014, HEAT: 4, COOL: 3 },
  MG: { KNIFE: true, DMG: 24, RPS: 10, CONE: 0.012, HEAT: 5, COOL: 3, GUNSHIP: 0.5, RANGE: 6000, UP: 60, DOWN: 12, YAW: 110 },      // KNIFE = he holds his own knife there (skink52: it looks as if his hands were on the gun), his guns are away. YAW = deg to either side of the turret's front: further round the gun would go through the man (parts.json limits.mg_yaw). DMG on a man; GUNSHIP on the gunship, a hit
  HP: 1000,
  DMG: { rack: { front: 200, side: 340, rear: 500, top: 340 }, class: { front: 250, side: 340, rear: 500, top: 340 }, shell: { front: 340, side: 500, rear: 1000, top: 500 },
         mine: 400, g105: 500, g105near: 200, g40: 60, he: { front: 40, side: 40, rear: 60, top: 60 }, fire: 15 },
  LIMP: { STOP: 3, SECS: 8, K: 0.35 },   // mine: stands STOP s, crawls SECS s at K of the speed. Gun reloads as always
  // looks of a hit tank (36_tank_burn.js). STEP = share of its health from which it smokes thinly, smokes black, burns; BACK = that much over a limit until the step goes back; AT = where on the hull (engine deck), on the wreck.
  // Wreck: burns FLAME s, black smoke until BLACK s, thin until OUT s before it goes. COOK = s after the end at which rounds in it go off (looks only); FREE = when men who stand inside the solid wreck are set beside it
  BURN: { STEP: [0.75, 0.5, 0.25], BACK: 0.05, AT: [-95, 38, 64], AT_WRECK: [-55, 0, 62], FLAME: 30, BLACK: 58, OUT: 4, COOK: [0.9, 1.7, 3.1], FREE: [0.05, 0.4, 1.2] },
  RULE: { FIRST: 45, RESPAWN: 100, SECOND: 0.40, IDLE: 90, WRECK: 75, WRECK_PRESS: 2 },      // WRECK = s the burnt hull stays, solid; less than RESPAWN
  // men: CREEP = u/s under which nobody is crushed; CHAIN = men in a row that are pushed; TRIES = places tried for them by one tank in one tick; SQUEEZE = u one push moves at most beside the hull's own way;
  // EJECT = s pinned until he is set down beside it; RUN = s running away helps; HOLD = ticks the hull waits before a pinned enemy dies
  MEN: { HURT: 140, KILL: 200, CREEP: 20, CHAIN: 6, TRIES: 80, SQUEEZE: 8, EJECT: 2, RUN: 0.4, SKIN: 2, NEAR: 260, COOL: 0.8, SHOVE: 1, SLIDE: 160, HOLD: 3,
    GLIDE: 40, GLIDE_MAX: 380, LEAD: 2, STALL: 6 },   // a man before the bow gets the hull's speed + GLIDE to the nearer side from LEAD ticks before the touch, the other side after STALL ticks without way (lab, first CS2 run). 0 = set down after SHOVE
  PAIR: { PARKED: 3, PUSH: 50 },      // an empty tank counts PARKED times its weight in a bump; one that stands is shoved on at PUSH u/s
  CAM: { PIVOT: 130, TOWN: [420, 100], OPEN: [520, 110], RET: 0.3, EASE: 1.5, CLIP: 1 },      // CLIP: CS2 pulls the camera in at a wall behind the tank; 1 = the aim reckons with that (not seen in CS2 yet), 0 = as if it never did
  BAY: { R: 220, RATE: 0.12 },
  STUCK: { SECS: 4, MOVE: 20, SHARE: 0.6, R: 250, AGAIN: 30 },      // keys down this long with less than MOVE u gained, held by a wall for SHARE of it: set free on the open side, at most R u away, once in AGAIN s
  PAD: { ASK: 3, ROOM: 40, SAFE_R: 300, SAFE_S: 10 },      // a new tank: men within ROOM u of its place are asked away for ASK s, then set beside it. It takes no damage until it has moved SAFE_R u or SAFE_S s after it was boarded
  HOG: { BASE: 40, IDLE: 60, PAUSE: 90, LOST: 2,           // s in the own base at full health, s without a key: the driver's seat is freed. PAUSE: s until he may drive again, also after LOST lost tanks in a row
    // a driver who loses it without an enemy (roof down, a cliff, left stuck) waits RULE.RESPAWN + FAULT s at once, twice that the next time, FAULT_MAX at most; forgotten after FORGET s: the next tank is somebody else's for its first 30 s
    FAULT: 30, FAULT_MAX: 390, FORGET: 900 },
  NEARBY: { R: [600, 1200, 1800], EVERY: 1.2, KEEP: 100, RELOAD: 900 },      // the two warnings of plan section 9
  USE: { R: 170, SOLID: 200 },
  // E in a seat, s: let go within TAP = out; held for HOLD = the other seat; let go in between = nothing, he stays. The bar shows from SHOW on. LETGO = the key is up this long before it counts as let go
  KEY: { HOLD: 0.4, TAP: 0.25, LETGO: 0.05, SHOW: 0.1 },
  // the driver aims with his own CS2 crosshair. CS2 draws none for a man without a weapon (12 pictures out of this seat, 23 and 24 Dec), so he gets XHAIR_GUN without rounds, for show, and gives it back with the seat.
  // Not seen in CS2 yet. 0 = no gun in his hands, and a small plain mark of ours in the middle of the screen. While it runs: the chat word !xhair of an admin (90_main.js) changes over
  OWN_XHAIR: 1, XHAIR_GUN: "weapon_p250",
  FX: { DUST: 80, TRACK_EVERY: 4, LINK: 6,           // dust from this speed on; ticks between two track phases; u of track a link pitch
    // the shot. SHOT 0 = the stock flash for all shots. STOP = s until its effects are switched off: after the last wisp from the bore, before the next round is in.
    // GROUND: dust off the ground (brown on the field, thin and grey on paving) AHEAD u in front of the muzzle, none when the muzzle is higher over it than TOP u or the gun points up more than UP deg. 0 = never
    SHOT: 1, STOP: 4.2, GROUND: 1, AHEAD: 60, TOP: 140, UP: 15,
    // the round: TRAIL = s after the shot at which glow and trail begin (400 u ahead, out of the fire); 0 = none. BARE 1 = the prop that carries them stays in sight
    TRAIL: 0.09, BARE: 0,
    // the kick, for the eye only. KICK 0 = off. SECS until all is back; ROCK deg the hull leans, BACK u the barrel runs back, CAM u the driver's camera is pushed back along his line of sight.
    // none while the server sheds load (level 4 and up). The hull does not lean with a man (his crew aside) within MEN u of its sides
    KICK: 1, SECS: 0.4, ROCK: 1.2, BACK: 8, CAM: 10, MEN: 130 },
  AI: { ON: false, RANGE: 2600, REACH: 170, SLOW_R: 420, REACT: 1.0, STAY: 12, STUCK: 3 },
  // What a server's shop may change (src/34_tank_up.js, docs/SERVER_TANK.md). Without its plugin nothing of this is used.
  // PAINT: the looks are the model's own (LAYOUT.models.tank_<side>.paints, from models/tanks/parts.json). STD = what every tank wears; NOT = kept back (winter: for a winter map, as its STD);
  // ID = begins the name on the wire (cfwcity); HOME = u round the pad in which the first driver gives it his paint; DMG = share of the health from which the damaged look shows, FIXED = from which it is gone again
  PAINT: { ON: true, STD: "camo", NOT: ["winter"], ID: "cf", HOME: 300, DMG: 0.5, FIXED: 0.75 },
  // UP: a man's levels, 1 to 3, count while he drives. Each number is a factor on the tank's own number; LIMIT holds every one, whatever TREE says (a wrong table cannot make a monster).
  // hit_<weapon>[_<plate>] = the share of DMG that hits take off. Only frontal rockets and the gunship's lighter hits: 1,000 HP is a whole number of hits for most of DMG, so 1 % less anywhere makes one hit more.
  // reload, turret (turning and laying), speed, acc (pulling away), stop (s it stands and crawls after a mine), repair (what a mechanic and the bay give it)
  UP: { ON: true,
    TREE: {
      armour: { hit_g40: [0.92, 0.92, 0.92], hit_g105near: [0.92, 0.92, 0.92], hit_rack_front: [1, 0.95, 0.95], hit_class_front: [1, 1, 0.95] },
      gun: { reload: [0.97, 0.95, 0.92] },
      turret: { turret: [1.05, 1.1, 1.15] },
      engine: { speed: [1.02, 1.04, 1.06], acc: [1.07, 1.14, 1.2] },
      tracks: { stop: [0.9, 0.8, 0.7] },
      repair: { repair: [1.1, 1.2, 1.25] },
    },
    LIMIT: { hit: [0.92, 1], reload: [0.9, 1], turret: [1, 1.2], speed: [1, 1.08], acc: [1, 1.25], stop: [0.6, 1], repair: [1, 1.3] } },
};
