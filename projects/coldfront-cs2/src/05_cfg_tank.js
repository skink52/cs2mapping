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
  TURRET: { YAW: 50, UP: 18, DOWN: 8, PITCH: 37.5, ON: 0.7, REST: 120 },      // YAW and PITCH: skink52's drive of 23 Dec. REST = deg/s the roof gun without a gunner turns back to the front of the turret
  GUN: { RELOAD: 5, V: 4500, G: 300, R0: 110, R1: 260, DMG: 110, EDGE: 20, FAR: [2800, 4500, 0.4], BASE_MAX: 1500, LIFE: 3, AMMO: "", KICK: 3 },
  COAX: { ON: false, DMG: 20, RPS: 10, CONE: 0.014, HEAT: 4, COOL: 3 },
  MG: { DMG: 24, RPS: 10, CONE: 0.012, HEAT: 5, COOL: 3, GUNSHIP: 0.5, RANGE: 6000, UP: 60, DOWN: 12, YAW: 110 },      // YAW = deg to either side of the turret's front: further round the gun would go through the man (parts.json limits.mg_yaw). DMG on a man; GUNSHIP on the gunship, a hit
  HP: 1000,
  DMG: { rack: { front: 200, side: 340, rear: 500, top: 340 }, class: { front: 250, side: 340, rear: 500, top: 340 }, shell: { front: 340, side: 500, rear: 1000, top: 500 },
         mine: 400, g105: 500, g105near: 200, g40: 60, he: { front: 40, side: 40, rear: 60, top: 60 }, fire: 15 },
  LIMP: { STOP: 3, SECS: 8, K: 0.35, UNDER: 0.5 },   // mine: stands STOP s, crawls SECS s at K of the speed. Gun reloads as always. UNDER = share of HP from which smoke shows
  RULE: { FIRST: 45, RESPAWN: 100, SECOND: 0.40, IDLE: 90, WRECK: 45, WRECK_PRESS: 2 },
  // men: CREEP = u/s under which nobody is crushed; CHAIN = men in a row that are pushed; TRIES = places tried for them by one tank in one tick; SQUEEZE = u one push moves at most beside the hull's own way;
  // EJECT = s pinned until he is set down beside it; RUN = s running away helps; HOLD = ticks the hull waits before a pinned enemy dies
  MEN: { HURT: 140, KILL: 200, CREEP: 20, CHAIN: 6, TRIES: 80, SQUEEZE: 8, EJECT: 2, RUN: 0.4, SKIN: 2, NEAR: 260, COOL: 0.8, SHOVE: 1, SLIDE: 160, HOLD: 3,
    GLIDE: 40, GLIDE_MAX: 380, LEAD: 2, STALL: 6 },   // a man before the bow gets the hull's speed + GLIDE to the nearer side from LEAD ticks before the touch, the other side after STALL ticks without way (lab, first CS2 run). 0 = set down after SHOVE
  PAIR: { PARKED: 3, PUSH: 50 },      // an empty tank counts PARKED times its weight in a bump; one that stands is shoved on at PUSH u/s
  CAM: { PIVOT: 130, TOWN: [420, 100], OPEN: [520, 110], RET: 0.3, EASE: 1.5 },
  BAY: { R: 220, RATE: 0.12 },
  STUCK: { SECS: 4, MOVE: 20, SHARE: 0.6, R: 250, AGAIN: 30 },      // keys down this long with less than MOVE u gained, held by a wall for SHARE of it: set free on the open side, at most R u away, once in AGAIN s
  PAD: { ASK: 3, ROOM: 40, SAFE_R: 300, SAFE_S: 10 },      // a new tank: men within ROOM u of its place are asked away for ASK s, then set beside it. It takes no damage until it has moved SAFE_R u or SAFE_S s after it was boarded
  HOG: { BASE: 40, IDLE: 60, PAUSE: 90, LOST: 2 },         // s in the own base at full health, s without a key: the driver's seat is freed. PAUSE: s until he may drive again, also after LOST lost tanks in a row
  NEARBY: { R: [600, 1200, 1800], EVERY: 1.2, KEEP: 100, RELOAD: 900 },      // the two warnings of plan section 9
  USE: { R: 170, SOLID: 200 },
  FX: { DUST: 80, TRACK_EVERY: 4, LINK: 6 },         // dust from this speed on; ticks between two track phases; u of track a link pitch
  AI: { ON: false, RANGE: 2600, REACH: 170, SLOW_R: 420, REACT: 1.0, STAY: 12, STUCK: 3 },
};
