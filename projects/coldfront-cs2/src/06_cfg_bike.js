// ------------------------------------------------------------------ 06_cfg_bike: the motorbikes (docs/SCRIPT_BIKE.md). Two a side, a driver and a passenger who shoots
CONFIG.BIKE = {
  ON: true, COUNT: 2,           // bikes a side, never more
  // nothing brakes, steers or slows it but the driver, the ground and the hill (skink52: "low simulator level, no self driving"). u/s by the ground under it; REV is pushed with the feet
  TOP: { STREET: 420, ROAD: 500, YARD: 420, FIELD: 330, FORD: 200 }, REV: 60,
  DRIVE: { ACC: 260, BRAKE: 620, ROLL: 90, OVER: 160, HILL: 240, DOWN: 0.3 },      // u/s2: throttle, brake, rolling out, drag of ground it is too fast for, pull of a hill (x sin); DOWN: share over the top speed downhill
  // SIDE = u/s2 a bend may take (turn rate = SIDE / speed), RATE deg/s at most, R u the tightest circle, SWING deg/s2 how fast the rate changes
  TURN: { SIDE: 700, RATE: 130, R: 62, SWING: 520 },
  GRIP: { STREET: 1, ROAD: 1, YARD: 0.95, FIELD: 0.88, FORD: 0.75 }, SLIP: 9, SLIDE: [200, 0.4, 1.3],      // SLIP: 1/s, how fast the way it goes follows the way it points (x grip)
  LEAN: { MAX: 38, G: 800, RATE: 8 },                       // drawn only
  STEP: { KERB: 12, MAX: 17, SLOPE: 1.05, SLOW: 0.75 },     // up to KERB it rolls over; higher than MAX or steeper than SLOPE (46 degrees) it does not go
  JUMP: { UP: 60, V: 150 },                                 // off a crest: climbing faster than UP at more than V it leaves the ground
  BODY: { R: 18, L: 24 }, SKIN: 1,                          // two discs, L before and behind the middle
  CRASH: { V: 300, DMG: 25, PER: 0.08, MAX: 60 },           // a straight hit faster than V throws the riders: DMG + PER x what is over V
  FALL: { HURT: 520, OFF: 700, PER: 0.12 },                 // u/s down when it lands
  HP: 600, HP_SMOKE: 0.5,
  GUN: { HEAD: 3, ARMOR: 0.8, FALLBACK: 30, WALL: 0.5 },    // bullets on riders and bike; WALL: after another impact in the same tick
  BLAST: { BIKE: 9, MAN: 1, R: 0.75 },                      // what a blast does to bike and riders, share of its outer radius that counts
  FRAG: { R0: 90, R1: 300, DMG: 95, EDGE: 10 },             // CS2's own grenade, followed by the script
  THROW: { DMG: 30, KEEP: 1 },                              // riders of a destroyed bike: thrown off, hurt, never killed by the fall (KEEP health)
  RUN: { V: 220, DMG: [60, 80], AGAIN: 1.2, SLOW: 0.6, R: 26, SHOVE: 170 },      // an enemy hit faster than V; SLOW = speed left
  USE: { R: 80, FAST: 150 },                                // no getting off faster than FAST
  RULE: { FIRST: 20, RESPAWN: 45, WRECK: 20, IDLE: 60, HOME: 400, NEAR: 600 },
  CAM: { D: [58, 130, 16], P: [66, 105, 20], RET: 0.15 },   // pivot over the ground, back, lift: driver, passenger
  // the passenger's own weapon, fired by the script: damage, rounds/s, magazine, s to load, its sound; cone standing, and what full speed adds to it
  GUNS: {
    weapon_galilar: [30, 10, 35, 3, "riflefire"], weapon_ak47: [36, 10, 30, 2.5, "riflefire"], weapon_mp5sd: [27, 12, 30, 3, "smgfire"], weapon_m4a1: [33, 11, 30, 3, "riflefire"], weapon_negev: [30, 11, 100, 5.7, "mgfire"], weapon_m249: [30, 11, 100, 5.7, "mgfire"],
    weapon_ssg08: [88, 0.8, 10, 3.7, "snipefire"], weapon_awp: [110, 0.7, 5, 3.7, "snipefire"], OTHER: [26, 5, 20, 2.3, "pistolfire"],
  },
  CONE: [0.012, 0.03], RANGE: 5000, MAX_ONE: 95,            // MAX_ONE: no single round kills a healthy man from a moving bike
  // where things are on the model until the layout export brings models/bikes/parts.json (LAYOUT.models.bike_w, bike_e)
  MODEL: { wheelbase: 51, wheel_radius: 12.2, hub_front: [25.5, 0, 12.2], hub_rear: [-25.5, 0, 12.2], steer_pivot: [13, 0, 34], steer_dir: [-0.454, 0, 0.891], pose_shift: [-4, 0, 0], seat_driver: [-11, 0, 31.5], seat_passenger: [-26, 0, 33], exhaust: [-34, -7, 14], smoke: [-1, 0, 18], stand_lean: 12, burnt: 1 },
};
