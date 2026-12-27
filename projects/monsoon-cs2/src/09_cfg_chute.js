// ------------------------------------------------------------------ 09_cfg_chute: the passengers' parachute (33_chute.js)
// skink52, 23 Dec: "can we add parachutes for helicopter passengers so they can bail?" / "only passengers, not gunners or pilots".
// skink52, 26 Dec (playtest 14, "no popup for open parachute", "too high as falling and no obvious way to open parachute"): the GUNNER bails too.
// GUNNER, PILOT: may that seat jump with one. PILOT is off until skink52 decides: he is told LAND FIRST.
// A man in a RIDER or GUNNER seat who presses E (the seat's own way out) too high for the door or the fast-rope leaves under a canopy.
// MIN_ALT: from this height over the ground (under it a fall does no harm: 200 u end at 566 u/s, CS2 hurts from 580).
// OPEN_*: he falls free until OPEN_DROP u under the door (the canopy stands 300 u over him: clear of the hull and the rotor), at most OPEN_MAX s,
// never before OPEN_MIN s; at once when the ground is less than OPEN_LOW u below him. BRAKE: how hard the opening canopy stops him (u/s2,
// CS2's gravity of 800 included). FALL: the sink rate. STEER: the glide in the direction of W A S D (his view), TAU: seconds it takes to follow.
// EDGE: the wind carries him back in when LOOK s of his drift would bring him nearer than this to the edge of the area on foot.
// SEP*: two canopies nearer than this drift apart. STUCK: s without sinking (a ledge, a tree) until he is let go. SAFE: s without fall damage after it.
// POOL: the map's props mv_chute_1.. (tools/mv_entities.py; without them he comes down just as softly, unseen). UP: the prop's origin (where the
// lines meet) over his feet. GROW: s the canopy takes to fill, S0 its size at the start. SHUT: s it takes to collapse after a landing or a death.
// LEAN: degrees it tilts at full glide. BOTS: a bot passenger bails out of a helicopter that is going down.
CONFIG.CHUTE = {
  ON: true, GUNNER: true, PILOT: false, MIN_ALT: 200, OPEN_MIN: 0.3, OPEN_MAX: 1.0, OPEN_DROP: 280, OPEN_LOW: 260, BRAKE: 2600, FALL: 200, STEER: 210, TAU: 0.8,
  EDGE: 60, LOOK: 1.5, SEP: 270, SEP_Z: 260, SEP_V: 110, STUCK: 1.2, SAFE: 4, EVERY: 8,
  POOL: 10, UP: 50, GROW: 0.7, S0: 0.22, SHUT: 0.6, LEAN: 7, BOTS: true,
};
