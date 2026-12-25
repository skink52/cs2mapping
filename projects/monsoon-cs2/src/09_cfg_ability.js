// ------------------------------------------------------------------ 09_cfg_ability: the classes' abilities on HOLD E (playtest 10, 24 Dec 2026; docs/SCRIPT.md "Abilities")
// skink52: "holding E being the go to" for the abilities; F / look-at-weapon is pressed all the time without thinking, so it does nothing on foot. One key: a
// short E stays "use" (seats, racks, guns, doors), HOLD s of it with nothing to use in front of him is his class's ability (34_ability.js).
CONFIG.ABILITY = {
  HOLD: 0.6,                  // seconds E is held: the ability, or the armory at a rack / in the briefing room
  SHOW: 0.12,                 // the bar comes up after this much of the hold (a tap never shows it)
  // class -> what the hold does: mission (40_arty), crate / health (28_crate), recon (36_recon). A PILOT has none (his hold steals helicopters: 32_steal)
  CLASS: { rifleman: "mission", support: "crate", medic: "health", sniper: "recon" },
  NAME: { mission: "FIRE MISSION", crate: "AMMO CRATE", health: "HEALTH BOX", recon: "RECON RUN" },
  // CS2's own use still works on doors, buttons and things on the ground: a press that starts on one of these within REACH u is no ability
  REACH: 96, USABLE: /door|button|weapon_|item_|hostage|chicken|c4/,
  HINT: 9,                    // seconds after a deploy in a class he has not played on this map: one toast with his key
  CARD: 10,                   // the armory card closes by itself after this many seconds without a key
  BOT_EVERY: 2,               // seconds between two looks of a bot at his own ability (health box, recon run). No bots: nothing runs
};
// ---- the MEDIC's health box: the ammunition crate's rules (CONFIG.CRATE: one alive a man, the same cooldown and server rule, 12 uses, 120 s, each teammate
// once per AGAIN s), but it heals: HEAL points to a man short of MIN_MISSING or more, never over his maximum. PAY_ROUND: `heal` deeds that count a round
CONFIG.HEALTHBOX = {
  HEAL: 50, MIN_MISSING: 10, REFILLS: 12, LIFE: 120, RADIUS: 110, Z: 90, AGAIN: 30, PAY_ROUND: 8,
  POOL: "mv_medbox_", KEYVALUES: { massScale: 6 },
  MODEL: "models/mv/med_box/med_box.vmdl", HOLDER: "mv_medbox_model",       // the map prop that proves this build has the model (and precaches it)
  FALLBACK: "weapons/models/healthshot/weapon_healthshot.vmdl",             // a build without it: CS2's own medi-shot, which lies at every aid station
  BOTS: true, BOT_HURT: 60, BOT_NEAR: 350, BOT_MIN: 2,                      // a bot MEDIC: with BOT_MIN men of his side (he counts) under BOT_HURT health within BOT_NEAR u
};
// ---- (playtest 11, 25 Dec; skink52) both boxes can be destroyed by the enemy: bullets, HE grenades, emplaced and helicopter guns, shells, rockets, a falling helicopter.
// The owner's side does them no harm at all, so nobody breaks his own by accident (or blows one up as a bomb).
CONFIG.BOX_HIT = { ON: true, OWNER: true, BULLET: 30,        // BULLET: a round's damage when CS2 does not say the weapon's own (GetDamage, less with distance)
  HE: { DAMAGE: 110, RADIUS: 350 } };           // an HE grenade, falling off with distance as CS2's: right at a health box one is enough, an ammunition crate takes three
CONFIG.HEALTHBOX.HP = 100;
CONFIG.CRATE.HP = 300;
// the ammunition crate goes up: DAMAGE health (armour does not help) within NEAR u, down to 0 at RADIUS, nothing behind a wall. It hurts the enemies of the man who shot
// it, and himself, as his own grenade would; the kills are his. A man is hurt by one crate in AGAIN s and crates never set each other off, so a row of them kills no
// spawn wave; one inside its own side's base or spawn ring only breaks
CONFIG.CRATE.BOOM = { DAMAGE: 50, NEAR: 90, RADIUS: 280, AGAIN: 3 };
CONFIG.HEALTHBOX.BOOM = null;
// ---- the SNIPER's recon run (36_recon.js). A light aircraft comes over; for TIME s every enemy within RADIUS u of the point he aimed at is a red mark on
// his side's radar (CS2's radar_element entities, shown to one side only: 40 of the map's, mv_radar_<k>, else spawned ones). Marks move every EVERY s.
CONFIG.RECON = {
  ON: true, RADIUS: 1800, TIME: 20, CALL_IN: 3.5, EVERY: 0.5, MAX_DIST: 9000,
  // (playtest 11, skink52: "recon run should be a killstreak, 5 kills too") as the fire mission (CONFIG.ARTY.STREAK): KILLS (three since the same evening) as a SNIPER in one life earn one run, at most
  // MAX held; it is kept through death until used or the round ends. Kills by NO_COUNT sources do not count. BOTS: a bot SNIPER earns his the same way
  STREAK: { ON: true, KILLS: 3, MAX: 1, BOTS: true, NO_COUNT: ["arty", "heligun", "helirocket", "helimissile", "helibarrage"] },
  COOLDOWN: 90,               // seconds between two runs of one SNIPER; only with STREAK off
  SIDE_GAP: 25,               // seconds after a side's run ends before that side can call the next: with five SNIPERS the radar would never be empty
  WARN: true,                 // enemies inside the circle are told, as with a fire mission
  // an enemy killed by a teammate while he is marked: a `fo` / `spotter` deed (the fire mission's assist) for the caller, at most PAY_RUN a run
  PAY_RUN: 3,
  POOL: "mv_radar_", POOL_MAX: 40, SPAWN: true, SPAWN_MAX: 32,
  ICON: 2, COLOR: 5,          // CSRadarIcon: 0 tower, 1 C4, 2 hostage (a man); CSRadarColor: 5 red. By number: a name this script imports and CS2 lacks would stop all of it
  // the aircraft: mv_recon_<1 = T, 2 = CT>, its engine mv_recon_snd_<k>. In from the caller's side, round the point, out again. A map without them: no aircraft
  PLANE: { ON: true, SPEED: 1500, ORBIT: 1700, OVER: 600, MIN_UP: 1300, MAX_Z: 4600, BANK: 24, OUT: 5 },
  BOTS: true, BOT_MIN: 4,     // a bot SNIPER calls one over his flag with BOT_MIN enemies in the circle, and only when a human of his side is alive to see it
};
