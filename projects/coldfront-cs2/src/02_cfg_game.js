// ------------------------------------------------------------------ 02_cfg_game: flags, tickets, phases, waves, spawn safety, director
CONFIG.FLAGS = {
  CAP_WORK: 48,                 // man-seconds a capture takes; at most CAP_MEN count, so four men need 12 s
  CAP_MEN: 4,
  DECAY: 0.05,                  // of the bar a second with nobody in the circle; x3 with a defender in it
  HEIGHT: 160,                  // u above or below the flag still inside the circle
  EVERY: 4,                     // ticks between flag counts
  DEFEND_R: 450,                // a kill this close to an own flag is a defence
  UNDER_GAP: 25,                // s between two "under attack" messages of one flag
  SMALL: 20, SMALL_IDS: ["b", "c", "d"],      // fewer players than SMALL: only these flags play
  GROW_WAIT: 20,                // s with SMALL or more players before the outer flags open in a running battle (they never close before the round ends)
  ATTACK_R: 1500,               // "under attack" stands in the middle of the screen for men this near; the others read it in the feed
  // the cloth, a prop of its own (cf_flagcloth_<id>, tools/flag_models.py; sizes at scale 1, a smaller mast shrinks them): TOP = its middle above the foot of the mast when hoisted, TRAVEL = how far it comes
  // down, FOLLOW = how tightly it follows the capture (1/s), MAX = u/s, FOOT = the colours change this near to the lowest place, EPS = nearer than this it rests
  CLOTH: { TOP: 433, TRAVEL: 190, FOLLOW: 4, MAX: 110, FOOT: 4, EPS: 0.05 },
};
// BLEED = tickets a minute for each flag above 2 the enemy holds, for each player a side: fixed, no bonus for the leader (test/sim_balance.mjs)
CONFIG.TICKETS = { BASE: 80, PER: 22, DEATH: 1, BLEED_FROM: 3, BLEED: 0.56, LOW: [100, 50, 25], LAST: 50,
  ASK: 5,                      // s CS2 has to make a new round when people come back to an empty server
  YOUNG: 180 };                 // s of a battle in which men who join still add their share of tickets to both sides (also when the outer flags open)
// a battle that starts with fewer than FLAGS.SMALL players: three flags, fewer tickets that drain from two flags on, one slower tank a side. Over once the
// outer flags open. BASE, PER, BLEED, BLEED_FROM: as in TICKETS (few men meet less often, so they lose fewer tickets a man and minute: test/sim_balance.mjs); TANK, GUN: over TANK.RULE and TANK.GUN; PER_SIDE: gunships
CONFIG.SMALL = { BASE: 10, PER: 14, BLEED: 0.38, BLEED_FROM: 2, TANK: { FIRST: 120, RESPAWN: 240, SECOND: 0 }, GUN: { RELOAD: 7, R1: 200 }, PER_SIDE: 1 };
CONFIG.PHASE = {
  PREP: 15, PREP_FIRST: 12,     // s everyone is held in the briefing room
  ROUND: 1800,                  // s a battle lasts at most
  FINAL: 120,                   // "2 MINUTES" this long before the end
  END: 14,                      // s of end screen
  RESTART_FALLBACK: 30, SELF_RESET: 50,      // no new round from CS2 this long after the end: ask the map, then restart alone
  STINGS: true, ANNOUNCE: 4,
};
// the dead of a side go together: period = BASE + PER x living men, at most CAP; HOLD_BONUS less with HOLD_FLAGS flags (0: the leader gets no help)
CONFIG.WAVE = { ON: true, BASE: 6, PER: 0.2, CAP: 10, HOLD_FLAGS: 3, HOLD_BONUS: 0, MIN: 4, RESPAWN: 5, FIRST: 3, NEW: 10 };
CONFIG.SAFE = {
  BASE_COVER: 8, FLAG_COVER: 3, // s nobody can hurt a man who has just deployed; over at his first shot
  INTRUDER: 6, DRAIN: 0.5,      // s an enemy may stand in a base, counted down on his screen; outside the count runs back at DRAIN of the speed
  FLAG_CLEAR: 350,              // a group of deploy points at a flag is open while no enemy is this near to its middle
  BODY: 40,                     // a deploy point is taken while a man stands this near to it (men set down on each other stick, gotcha g-500a05)
  RINGS: [48, 80],              // u round a taken point at which a free place is looked for
  FADE_FROM: 1800, FADE_TO: 3000, FADE_MIN: 0.25,      // rifle fire out of the own base loses force with distance
  NO_PAY: 2500,                 // a kill from the own base farther away than this pays nothing
  SANCT_R: 700,                 // sanctuary radius when the layout gives none
  EVERY: 8,
};
CONFIG.DIRECTOR = {
  EVERY: 1.0,                   // s between director runs
  MIN_HUMANS: 4,                // a side with fewer humans gets bots for the roles of the modules (aiRoles)
  ROLE_SHARE: 0.5,              // at most this share of a side's bots leaves the infantry
  LEASH_IDLE: 20, LEASH_MOVE: 60, LEASH_CHECK: 1.0, COMBAT_GRACE: 10, OUT_MARGIN: 200,
  GUN_RANGE: 3200, GUN_RETARGET: 0.5, GUN_REACT: 0.9, GUN_BURST: 1.2, GUN_PAUSE: 1.1,
  PLAN: { EVERY: 1.0, DEFEND: 3, GARRISON: 0, NEUTRAL: 1.5, ATTACK: 1.0, REACH: 3000, PUSH: 3, BLEED_PUSH: 4, FLOOR: 0.05, PACE: 2, PACE_MIN: 0.5, PACE_MAX: 2, HOT_R: 900 },
};
CONFIG.AFK = { TIME: 120, MOVE: 48, AGAIN: 1.5, TRIES: 4 };      // s without a key, a look or a step: seat freed, no longer counted. A blocked exit is tried again; after TRIES he goes to the briefing room
CONFIG.AMBIENT = { ON: true, MIN: 14, MAX: 40, CLEAR: 1500 };
