// ------------------------------------------------------------------ 09_cfg_own_guns: the period guns' names and classes (skink52, 25 Dec 2026)
// The models and numbers are the addon's (scripts/weapons.vdata, tools/mv_weapons.py); this file says which CS2 weapon a kit issues and what every text calls it.
// ON false = the old kits and names (FAMAS, GALIL AR, M4A4, M4A1-S, M249, TT-33); nothing else changes. weapon_sg556 (the M14) stands in the slot of weapon_famas and
// needs that weapon's numbers in weapons.vdata: damage, magazine, rate, spread, speed, price, no scope.
// RPD: the PAVN machine gunner carries weapon_negev = "RPD" (the M249's numbers in weapons.vdata), else the M60 like the US. On since 25 Dec: its model is in the addon (tools/mv_guns_in.py); false gives the PAVN the M60 back.
// BOLT: the names of the two bolt-action sniper rifles: weapon_ssg08 (every SNIPER starts with it, both sides) = "MOSIN PU", weapon_awp (the one he buys) = "M40". Kits, numbers and scope stay CS2's. false = SSG 08 and AWP again
// (the models are the addon's: day.sh boltoff takes both back).
// SMG: the MEDICs' two: weapon_ump45 (PAVN, the MAC-10's numbers in weapons.vdata) = "THOMPSON", weapon_mp5sd (US, its own numbers) = "SWEDISH K". false = MAC-10 and MP5-SD again
// (tools/mv_weapons.py reads this switch too: after a change write weapons.vdata again and compile both).
CONFIG.OWN_GUNS = { ON: true, RPD: true, BOLT: true, SMG: true };
if (CONFIG.OWN_GUNS.ON) {
  const K = CONFIG.KITS, H = CONFIG.BULLET_VS_HELI;
  K.rifle.weapon = { 2: "weapon_galilar", 3: "weapon_sg556" }; K.rifle.name = { 2: "TYPE 56", 3: "M14" };
  H.weapon_sg556 = H.weapon_famas;
  K.ak.name = { 2: "AK-47", 3: "M16A1" }; K.m4s.name = { 2: "AK-47", 3: "XM177E2" };
  K.mg.name = { 2: "M60", 3: "M60" };
  CONFIG.PISTOL_NAME[2] = "TYPE 54";
  CONFIG.HELI.GUNNER_WEAPON = { 2: CONFIG.OWN_GUNS.RPD ? "weapon_negev" : "weapon_m249", 3: "weapon_m249" };      // the empty gun in a human door gunner's hands: never CS2's own Negev
  if (CONFIG.OWN_GUNS.RPD) { K.mg.weapon = { 2: "weapon_negev", 3: "weapon_m249" }; K.mg.name[2] = "RPD"; H.weapon_negev = H.weapon_m249; }
  // chat words: !m14 is the US rifle now (it was an old word for the sniper's gun); the old words keep working
  CONFIG.KIT_WORDS = { m14: "rifle", type56: "rifle", m16: "ak", m16a1: "ak", xm177: "m4s", xm177e2: "m4s", car15: "m4s", m60: "mg", rpd: "mg" };
  Object.assign(CONFIG.UNLOCK_ALIAS, { m16: "rifle", m16a1: "rifle", xm177: "rifle", xm177e2: "rifle", car15: "rifle" });
  CONFIG.UNLOCK_ALT_WORDS.push("xm177", "xm177e2", "car15");
  if (CONFIG.OWN_GUNS.BOLT) {
    K.scout.name = { 2: "MOSIN PU", 3: "MOSIN PU" }; K.awp.name = { 2: "M40", 3: "M40" }; K.awp.label = CONFIG.UNLOCKS.awp.label = "M40";
    Object.assign(CONFIG.KIT_WORDS, { mosin: "scout", mosinpu: "scout", m40: "awp" }); CONFIG.UNLOCK_ALIAS.m40 = "awp";
  }
  if (CONFIG.OWN_GUNS.SMG) {
    K.smg.weapon = { 2: "weapon_ump45", 3: "weapon_mp5sd" }; K.smg.name = { 2: "THOMPSON", 3: "SWEDISH K" }; H.weapon_ump45 = H.weapon_mac10;
    Object.assign(CONFIG.KIT_WORDS, { thompson: "smg", swedishk: "smg" });      // !smg, !mac10, !mp5 stay
  }
}
