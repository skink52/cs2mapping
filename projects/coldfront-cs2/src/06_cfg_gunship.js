// ------------------------------------------------------------------ 06_cfg_gunship: the orbiting gunship (DECISIONS "Gunship", research g1, plan section 5.6)
// Where the circle is, how long a lap takes and which way it turns come from LAYOUT.orbit; the values here stand in when it has none.
CONFIG.GUNSHIP = {
  ORBIT: { c: [0, 0], r: 3200, h: 3200, lap: 60, dir: 1, BANK: 12 },      // h over the town datum; dir 1 = left turn, guns on the inside; BANK is for the eye only
  // s. HURT_FROM / HURT_TILL: from this long before the station starts to this long after it ends the aircraft can be hit. BOARD: the gunner is taken aboard this long before the station
  TIME: { SIREN: 10, IN: 10, STATION: 60, OUT: 8, HURT_FROM: -4, HURT_TILL: 3, BOARD: 4, OFF: 1.5, CRASH_MIN: 4, CRASH_MAX: 7, CRASH_V: 1000, WRECK_SKY: 10 },
  RULES: { FIRST: 240, GAP: 240, PER_SIDE: 3, TAKE_MIN: 12, LATE: 100, IDLE: 15, BOARD_LATE: 15, SOON: 5 },      // TAKE_MIN: an empty seat is given out while this much station is left. LATE: none is called this close to the end of a round. SOON: s of "ABOARD IN n"; he is taken aboard from the briefing room, his base or an own flag
  // the way in and out: farther out and higher, and drawn small, so that it grows out of the distance (SCALE 1 = off)
  FAR: { OUT: 1200, UP: 250, SCALE: 0.15, WING: 520, TOP: 3900 },         // WING: room the wing tip needs inside the play area, TOP: highest point over the datum
  // hit boxes in the aircraft's frame [forward, left, up]: half sizes h, centre c; PAD is added to every half size. BOX stands in: LAYOUT.models.gunship_<side>.hit has
  // each model's own places and one common size, so that neither side is easier to hit (tools/export_layout.py hit_boxes)
  HIT: { PAD: 20, R: 560, BOX: [{ key: "body", h: [360, 54, 57], c: [0, 0, 0] }, { key: "wing", h: [60, 470, 15], c: [36, 0, 42] }, { key: "tail", h: [36, 180, 12], c: [-324, 0, 36] }, { key: "fin", h: [54, 9, 72], c: [-324, 0, 114] }] },
  HP: { MIN: 400, PER_ENEMY: 100, MEN: 15, SMOKE: 0.5, FIRE: 0.25 },       // PER_ENEMY x enemies when it is called, never under MIN, no more than MEN count: there are two guns and two racks however many men there are.
                                                                          // 500 against 5, 800 against 8, 1500 against 15 or more: what 4 of 10 sorties lost on the first layout.
                                                                          // Two models disagree since: whole rounds with AA crews that hit with 58 % (sim_balance) shoot 8 to 9 of 10 down, the guesses about people (test_gunship balance) 3 of 10. Settle it on a real round's log, not here
  // small arms and tank machine guns: HP a hit, and HP a second for the whole side with a reserve of BURST. AA and missiles have no such limit
  RIFLE: { HIT: 0.5, CAP: 3, BURST: 6, RANGE: 8192, MIN_UP: 15, SKY_EVERY: 0.5 },
  TANK_MG: { CAP: 5, BURST: 5 },
  MISSILE: { MAX_SORTIE: 6 }, OTHER_MAX: 100,                             // missiles that hit it in one sortie (flared ones do not count); most HP one hit by anything else takes
  FLARES: { COUNT: 2, BEAT: 3, GAP: 12 },                                 // BEAT: s a burst draws every missile
  // DOWN_MIN: no fire nearer to the horizon than this, DOWN_ZOOM: with the zoom on. Far away the picture would cost too much and nobody there knows what hit him
  // flight times are fixed: easy to learn, and the warning is never shorter. R_FULL full damage, R_EDGE where it ends with EDGE
  GUNS: { ARC: 75, DOWN_MIN: 30, DOWN_ZOOM: 18, DOWN_MAX: 88, LAG: 0.06, RANGE: 9500,
    g25:  { FLIGHT: 0.4, RPS: 6, HEAT: 3, COOL: 3, DAMAGE: 12, R_FULL: 30, R_EDGE: 30, EDGE: 12 },
    g40:  { FLIGHT: 1.2, CLIP: 3, GAP: 0.6, RELOAD: 10, DAMAGE: 60, R_FULL: 40, R_EDGE: 110, EDGE: 20, TANK: 60 },
    g105: { FLIGHT: 1.7, RELOAD: 20, DAMAGE: 120, R_FULL: 80, R_EDGE: 200, EDGE: 30, TANK: 40, TANK_NEAR: 150, WARN: 400 } },
  AGAIN: { SECS: 15, K: 0.5 },                                            // a man this gunship has killed takes half its damage for his first 15 s back
  SEAT: { WEAPON: "weapon_g3sg1", EYE: [20, 95, -60], SIDE: 84, BAIL: 1, GUN_CHECK: 0.5, STATION: true },      // SIDE: the eye is at least this far left of the middle: outside the hull. STATION: his place and guns are drawn round the camera (cf_gunship_<side>_station)
  DOLLY: { BACK: 1400, CLEAR: 760, OFF_BELOW: 18, STEP: 40, EVERY: 2 },    // zoom route "dolly": the camera moves in along the view
  // flies when nobody is in the seat. BOTS: a bot's token counts only on a side with no human
  AI: { COVER: true, BOTS: true, WAIT: 3, RETARGET: 0.5, HOLD: 8, REACT: 1.2, BURST: 1.2, PAUSE: 2.2, ERR: 60, GROUP: 220, GROUP_MIN: 3, FLARE: 0.75, FLARE_R: 3500, PICK: 6 },
  CRASH: { R_FULL: 260, R_EDGE: 600, DAMAGE: 300, EDGE: 40, WRECK: [["tail", -330, 60, 40], ["wing", 120, 290, 100], ["engine", 260, -200, -30]] },      // wreck part, forward, left, yaw; for a map without LAYOUT.wrecks
  DRONE: 2.4,
};
