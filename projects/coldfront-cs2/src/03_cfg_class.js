// ------------------------------------------------------------------ 03_cfg_class: classes, kits, streak rewards, crate, uniforms
// Weapon classes are stock CS2 entries; looks and era stats come from the addon's weapons.vdata, never from here.
CONFIG.PISTOL = { 2: "weapon_glock", 3: "weapon_hkp2000" };
CONFIG.ARMOR = 50; CONFIG.HELMET = true;
CONFIG.KITS = {
  rifle: { label: "RIFLE", weapon: { 2: "weapon_galilar", 3: "weapon_famas" }, name: { 2: "GALIL AR", 3: "FAMAS" } },
  mg:    { label: "MACHINE GUN", weapon: { 2: "weapon_negev", 3: "weapon_m249" }, name: { 2: "PK", 3: "MG3" } },
  scout: { label: "SNIPER RIFLE", weapon: { 2: "weapon_ssg08", 3: "weapon_ssg08" }, name: { 2: "SSG 08", 3: "SSG 08" } },
  ak:    { label: "RIFLE", weapon: { 2: "weapon_ak47", 3: "weapon_m4a1" }, name: { 2: "AK-47", 3: "M4A4" } },
  awp:   { label: "AWP", weapon: { 2: "weapon_awp", 3: "weapon_awp" }, name: { 2: "AWP", 3: "AWP" } },
};
// max = men of this class a side; up = the kit of its better weapon (streak reward); crate = the box F puts down: "ammo" or "health"; does = the briefing's words for it.
// as = the class the server knows him by (shop uniforms, statistics): its words are frozen, so a MEDIC is a SUPPORT there
CONFIG.CLASSES = {
  rifleman: { label: "INFANTRY", kit: "rifle", up: "ak" },
  sniper:   { label: "SNIPER", kit: "scout", up: "awp", max: 5 },
  support:  { label: "SUPPORT", kit: "mg", max: 4, crate: "ammo", engineer: true, does: "F  AMMO CRATE" },
  medic:    { label: "MEDIC", kit: "rifle", max: 4, crate: "health", does: "F  HEALTH BOX", as: "support" },
};
CONFIG.CLASS_ORDER = ["rifleman", "sniper", "support", "medic"];
CONFIG.CLASS_WORDS = { rifleman: "rifleman", infantry: "rifleman", rifle: "rifleman", assault: "rifleman", sniper: "sniper", scout: "sniper", support: "support", mg: "support", engineer: "support", medic: "medic", doctor: "medic" };
CONFIG.BIPOD = { ON: true, HOLD: 0.6, SPEED: 12, DAMAGE: 1.2, EVERY: 8 };
// rewards for a streak (enemy kills since his last death; CAPTURE and VEHICLE count more, a defence DEFEND on top of its kill). The gunship seat: also for the
// one man who stood longest in the circle when a flag was taken from the enemy. One a side at a time, none before SEAT_FROM s of the battle or when no
// gunship can come any more; it ends SEAT s after a gunship could have been called. Kills from the gunship do not count. Tune with test/sim_balance.mjs
CONFIG.STREAK = { ON: true, KILL: 1, DEFEND: 1, CAPTURE: 2, VEHICLE: 2, AT: [{ at: 3, id: "grenades" }, { at: 5, id: "gun" }, { at: 6, id: "gunship" }], GRENADES: ["weapon_hegrenade", "weapon_smokegrenade"],
  ASSIST_DMG: 40, ASSIST_TIME: 10, REMIND: 15, BOT_TRY: 5, SEAT: 90, SEAT_FROM: 180, HOLD: 0.5 };      // HOLD: s F is held for the gunship; a press takes the other rewards
CONFIG.CRATE = { ON: true, COOLDOWN: 45, AHEAD: 56, STEP: 48, LIFE: 120, REFILLS: 12, RADIUS: 110, Z: 90, MIN_ROUNDS: 10, MIN_FRAC: 0.2, AGAIN: 30, EVERY: 0.5, REPORT_ROUND: 8,
  POOL: "cf_crate_", POOL_MAX: 8, SPAWN: true, CLASS: "prop_physics_override", KEYVALUES: { massScale: 6 },
  MODEL: { 2: "models/cf/crate/ammo_crate_e.vmdl", 3: "models/cf/crate/ammo_crate_w.vmdl" } };
// the MEDIC's box: the crate's rules with these numbers on top. It gives HEAL health to a man of his side who lacks MIN_MISSING or more, once per AGAIN s
CONFIG.HEALTHBOX = { HEAL: 50, MIN_MISSING: 10, POOL: "cf_medbox_", MODEL: { 2: "models/coldfront/cf_medbox.vmdl", 3: "models/coldfront/cf_medbox.vmdl" } };
// a medi-shot at every deploy; the crate at an own flag gives the next one
CONFIG.AID = { ON: true, ITEM: "weapon_healthshot", R: 80, COOLDOWN: 60, BOT_HP: 60, BOT_HEAL: 50, BOT_EVERY: 1.0 };
// uniforms by side and class key; crew = in a tank, gunner = in the gunship (he takes the crew's when there is none). Nothing loaded = CS2's own agent model. Only models a cache prop (cf_cache_n), LAYOUT.precache or LAYOUT.skins holds are used
CONFIG.SKINS = {
  ON: true, GRACE: 0.2, DELAY: 0.3, EVERY: 8, CACHE: 64,
  2: { rifleman: [], sniper: [], support: [], crew: [], gunner: [] },
  3: { rifleman: [], sniper: [], support: [], crew: [], gunner: [] },
};
// our soldiers (docs/SOLDIERS.md): models/player/gmod/cf_<west|east>_<role>/
for (const t of [2, 3]) for (const [key, L] of Object.entries({ rifleman: ["rifle_1", "rifle_2", "rifle_3", "rifle_4"], sniper: ["sniper"], support: ["support"], crew: ["crew"], gunner: ["gunner"] }))
  CONFIG.SKINS[t][key] = L.map((r) => { const n = "cf_" + (t === 2 ? "east" : "west") + "_" + r; return "models/player/gmod/" + n + "/" + n + ".vmdl"; });
