// ---- (PLAN_SPAWN, 22 Dec 2026) safe spawns and base camping: the rule the design already uses for the base guns, "the base defends the
// base", applied to everything. Helpers and the per-tick work in 62_spawnsafe.js; hooks in 20_players deploy, 40_arty callMission and
// 90_main (think, OnPlayerKill, OnModifyPlayerDamage). ON false = every rule off and the old 3 s deploy cover (CONFIG.SPAWN_PROTECT).
// Simulated only (test/mock.mjs scenario=spawnsafe); nothing here has been seen in game.
// (23 Dec) a free spot for every man who is put on the ground (20_players.js freeSpot): men are solid (mp_solid_teammates 1), and two put on one
// spot stay stuck inside each other for good (seen in CS2 on Trench Warfare). GAP: u between two men's middles (a man is 32 wide); RINGS: how
// far round the taken spot others are tried. UNSTICK: a man found inside another twice in a row, EVERY ticks apart, is moved to a free spot
CONFIG.FREESPOT = { ON: true, GAP: 34, RINGS: [36, 72, 108, 144, 190, 240, 300], TRIES: 40, UNSTICK: true, EVERY: 32 };
CONFIG.SPAWNSAFE = {
  ON: true,
  // the base zones: the T perimeter (PLAN_SPAWN 1.3 T-P, its line lies 460-1480 u from the centre) and the CT sandbag ring (r 1090) as
  // discs. c null = LAYOUT.t / LAYOUT.ct centre (the same point today; tools/check_spawn.py S6 compares them with layout.py)
  BASE: { 2: { c: [-3900, 2900], r: 1150 }, 3: { c: [3900, -2900], r: 1150 } },
  // B1 the sanctuary round each spawn ring (centre = the mean of that side's mv_spawn_<t|ct>_N points, found at each load: no layout
  // constant to drift). An enemy on foot inside R (2D, any height) is told TEXT + the seconds left and killed after WARN s inside. The
  // count does not start over when he steps out: it goes back to WARN only after RESET s outside without a break. The discs are small so
  // that every raid target stays outside them (pads, gun and rocket pits, FDC, tunnel and sap portals, steal spots: check_spawn S6).
  // SHIELD (spawn review, 22 Dec): enemy script fire of these sources (shells and rockets, helicopter guns and rockets) does no harm to
  // a man on foot inside his own side's sanctuary disc: a gun laid by hand at its sight (not a fire mission, B5) or a gunship over the
  // ring cannot farm the spawn. Counter-battery on the pits is untouched (every pit is outside R). [] = off.
  SANCT: { ON: true, R: { 2: 230, 3: 270 }, WARN: 6, RESET: 20, TEXT: "ENEMY RESERVE: LEAVE ",
           SHIELD: ["arty", "heligun", "helirocket", "helimissile", "helibarrage", "crate"] },
  // B4 the deploy cover (enemy damage refused). BASE: a base-ring spawn, until the first shot, BASE s, or he leaves his own base zone.
  // PILOT: a PILOT deployed beside his pad, until the first shot, PILOT s, he boards, or he leaves the base zone. FLAG: a flag spawn
  // (the old CONFIG.SPAWN_PROTECT), until the first shot or FLAG s. (spawn review) Any damage he deals to an enemy ends it too, so a
  // bot (no key to read) or a knife's MOUSE2 cannot fight for 8 s untouchable.
  COVER: { ON: true, BASE: 8, PILOT: 8, FLAG: 3 },
  // B2 small arms (a CS2 weapon, not the script's guns, shells or rockets) fired from inside the own base zone at a man outside his own
  // base zone and outside the shooter's base zone (a raider inside the base is the base's to shoot): full damage to FULL u, then down
  // in a straight line to MIN x at FAR and MIN past it (the curve of MOUNT.BASE_FALLOFF).
  // Helicopters keep full damage (a man aboard takes none; airframe hits go through BULLET_VS_HELI).
  FALLOFF: { ON: true, FULL: 1800, FAR: 3000, MIN: 0.25 },
  // B3 a small-arms kill (kill source in SRC) made from inside the own base zone on a victim more than DIST u away (3D): no points, no
  // fire mission or barrage streak, no merit, no flag defence. The kill still shows (kills, the round's kills) and the victim's ticket is
  // still lost. NO_TICKET true = that ticket is not taken either (an option, off).
  NO_REWARD: { ON: true, DIST: 2500, NO_TICKET: false, SRC: ["rifle", "mg"] },
  // B5 no fire mission (the killstreak salvo, a human's or a bot's) aimed within ARTY_KEEP u (2D) of the enemy spawn ring's centre. The
  // token is kept. Guns laid by hand at their sight are not limited (counter-battery on the pits, 320-450 u from a ring, stays).
  ARTY_KEEP: 700,
  // B6 (off) base AA: an enemy airframe under AGL u above the ground, within the base zone + R_ADD, for AFTER s without a break, takes
  // DPS airframe damage a second (the script's own, like a crash) and its crew is told WARN once a pass
  AA: { ON: false, R_ADD: 600, AGL: 600, AFTER: 8, DPS: 4, WARN: "BASE AA LOCK" },
  // B7 (off) the field reward: one `field` deed (what it pays is the server's) every EVERY s spent deployed on foot within R of a flag the side does not hold
  FIELD: { ON: false, R: 1200, EVERY: 60 },
};
