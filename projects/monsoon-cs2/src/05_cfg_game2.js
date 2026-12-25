// ------------------------------------------------------------------ 05_cfg_game2: game numbers for overhaul 2 (game track; docs/SCRIPT.md "Overhaul 2")
// Extends CONFIG (00_config.js, 03_cfg_game.js) without editing it. Skins are CONFIG.SKINS (06_cfg_skins.js, skins track); the game
// track applies them (applySkin in 20_players.js).

// ---- aid stations (one per flag: LAYOUT.aid { letter: { pos: [x, y, z], yaw } }, the world-geo export of the mv_aid_<letter>
// props; else the flag's arms rack). The side that holds the flag picks up a medi-shot (weapon_healthshot) there by walking within RADIUS (no key: the
// station may share the arms rack's spot, whose E and F are the kits and the armory), once every COOLDOWN s per player. (Before overhaul 4 a capture gave every capturer one; see below.) A bot
// inside a flag circle its side holds, under BOT_HP health, is healed BOT_HEAL there once per COOLDOWN (CS2 bots are not pathed to the
// crate, so the script plays the shot for them).
// Overhaul 4 (HUD track, docs/OVERHAUL_4.md item 11): DEPLOY: every soldier (all classes) deploys with one; the crate refills it; the
// capture gift and the HUD pill are gone (CAPTURE false, no HUD_EVERY). VERIFY: a give not seen at once is checked again this many s later.
CONFIG.AID = { ON: true, ITEM: "weapon_healthshot", RADIUS: 80, Z: 100, COOLDOWN: 60, CAPTURE: false, PILOT: true, DEPLOY: true, VERIFY: 0.3,
               FALLBACK_RACK: true, BOT_HP: 60, BOT_HEAL: 50, BOT_EVERY: 1.0,
               SND: "" };   // SND: name prefix of a point_soundevent per crate (e.g. "mv_aid_snd_" + flag id) played at a refill; "" = none yet

// ---- pilots: a better sidearm, so a pilot who bails out stands a chance (playtest feedback 5). A pilot: isPilot(p) (20_players.js).
// One source with the heli track (04_cfg_heli2.js CONFIG.HELI.PILOT_PISTOL, given again in its pilotKit after a bail-out) when it has it.
CONFIG.PILOT_PISTOL = (CONFIG.HELI && CONFIG.HELI.PILOT_PISTOL) || { 2: "weapon_tec9", 3: "weapon_fiveseven" };
CONFIG.PILOT_PISTOL_NAME = (CONFIG.HELI && CONFIG.HELI.PILOT_PISTOL_NAME) || { 2: "TEC-9", 3: "FIVE-SEVEN" };
// overhaul 4: the PILOT class's kit (03_cfg_game.js CLASSES.pilot): the pilot pistol and no primary. Not in KIT_ORDER (no rack issues it).
CONFIG.KITS.pilot = { label: "PILOT", weapon: CONFIG.PILOT_PISTOL, name: CONFIG.PILOT_PISTOL_NAME, noPrimary: true };

// ---- skins (CONFIG.SKINS: 06_cfg_skins.js). Which list a class wears (AT and the artillery crews have no list of their own in the
// contract: they wear RIFLEMAN unless the skins file adds AT / ARTILLERY). PILOT: role "air", or sitting in a pilot seat.
CONFIG.SKIN_KEY = { rifleman: "RIFLEMAN", support: "SUPPORT", medic: "MEDIC", sniper: "SNIPER", pilot: "PILOT" };
// (overhaul 6, S3) ASSAULT, RTO and AT merged into INFANTRY: their uniforms stay in the infantry's pool (skinList draws RIFLEMAN and
// these lists, each model once), so the merged class keeps the old variety (the VC look, the radioman, the marines)
CONFIG.SKIN_MERGE = { RIFLEMAN: ["ASSAULT", "RTO", "AT"] };
CONFIG.SKIN_GRACE = 0.2;                   // (overhaul 6, S4) s after a spawn before the script sets a model (ClothCrashGuard README: "0.2 s after spawn is safe")
CONFIG.SKIN_EVERY = 8;                     // ticks between skin checks per player (a check is a string compare; SetModel only on a change)
CONFIG.CACHE_PROPS = 64;                   // mv_cache_1..64 are looked up once a round (skins need more cache props than the 4 uniforms)

// ---- emplaced guns: a gun only one side can man (a base gun) hits men at full damage out to BASE_FALLOFF.FULL; past it the damage to
// men falls linearly to MIN x at FAR and stays there (helicopters always take full damage: the base guns are its air defence). A base
// gun defends its base, but cannot be turned on a capture zone from a position the enemy cannot contest (overhaul 1 F13: the CT
// firebase's M2s and quad .50 sit 2,700-3,000 u from flags D and E and were T's third killer, 28 T deaths a round against 6; T's two
// DShKs reach only C). Guns either side can take ("any": the bridge M2, the temple DShK) keep their full damage at every range.
// The scale is taken from the aim point's distance (the converged screen-centre point; a bot's target).
CONFIG.MOUNT.BASE_FALLOFF = { ON: true, FULL: 1800, FAR: 3000, MIN: 0.25 };
// ---- a gun either side can take that stands within FLAG_TIE u of a flag belongs to that flag: only the side holding it mans the gun,
// and the gunner lets go when it falls (0 = off: anyone, as in overhaul 1). On the map: the bridge M2 (B, 755 u) and the temple DShK (D).
CONFIG.MOUNT.FLAG_TIE = 1200;

// ---- the class popup (classPopup in 70_hud.js: bottom centre, never clipped; helpPopup / the info card as the fallback)
CONFIG.GAME.CLASS_POPUP_SECS = 6;
