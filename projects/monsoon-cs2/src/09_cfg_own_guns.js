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
// The server's switch (mv-2.5; WarfareMode docs/CONTRACT.md section 21): its line g1.0 = CS2's own guns on this server. Then ownGunsOff() takes back every entry made here, as ON false
// would have left it, once for the whole map load (27_server.js srvGuns). So all changes go through ownSet, and nobody may copy these tables while the script loads.
/** @type {Array<() => void>} */
const ownUndo = [];
function ownSet(o, more) {
  for (const k of Object.keys(more)) { const had = Object.hasOwn(o, k), was = o[k]; ownUndo.push(() => { if (had) o[k] = was; else delete o[k]; }); o[k] = more[k]; }
}
function ownGunsOff() { while (ownUndo.length) ownUndo.pop()(); CONFIG.OWN_GUNS.ON = false; }
if (CONFIG.OWN_GUNS.ON) {
  const K = CONFIG.KITS, H = CONFIG.BULLET_VS_HELI, O = CONFIG.OWN_GUNS;
  ownSet(K.rifle, { weapon: { 2: "weapon_galilar", 3: "weapon_sg556" }, name: { 2: "TYPE 56", 3: "M14" } });
  ownSet(H, { weapon_sg556: H.weapon_famas });
  ownSet(K.ak, { name: { 2: "AK-47", 3: "M16A1" } }); ownSet(K.m4s, { name: { 2: "AK-47", 3: "XM177E2" } });
  ownSet(K.mg, { name: { 2: O.RPD ? "RPD" : "M60", 3: "M60" } });
  ownSet(CONFIG.PISTOL_NAME, { 2: "TYPE 54" });
  ownSet(CONFIG.HELI, { GUNNER_WEAPON: { 2: O.RPD ? "weapon_negev" : "weapon_m249", 3: "weapon_m249" } });      // the empty gun in a human door gunner's hands: never CS2's own Negev
  if (O.RPD) { ownSet(K.mg, { weapon: { 2: "weapon_negev", 3: "weapon_m249" } }); ownSet(H, { weapon_negev: H.weapon_m249 }); }
  // chat words: !m14 is the US rifle now (it was an old word for the sniper's gun); the old words keep working
  ownSet(CONFIG, { KIT_WORDS: { m14: "rifle", type56: "rifle", m16: "ak", m16a1: "ak", xm177: "m4s", xm177e2: "m4s", car15: "m4s", m60: "mg", rpd: "mg" } });
  ownSet(CONFIG.UNLOCK_ALIAS, { m16: "rifle", m16a1: "rifle", xm177: "rifle", xm177e2: "rifle", car15: "rifle" });
  ownSet(CONFIG, { UNLOCK_ALT_WORDS: [...CONFIG.UNLOCK_ALT_WORDS, "xm177", "xm177e2", "car15"] });
  if (O.BOLT) {
    ownSet(K.scout, { name: { 2: "MOSIN PU", 3: "MOSIN PU" } }); ownSet(K.awp, { name: { 2: "M40", 3: "M40" }, label: "M40" }); ownSet(CONFIG.UNLOCKS.awp, { label: "M40" });
    ownSet(CONFIG.KIT_WORDS, { mosin: "scout", mosinpu: "scout", m40: "awp" }); ownSet(CONFIG.UNLOCK_ALIAS, { m40: "awp" });
  }
  if (O.SMG) {
    ownSet(K.smg, { weapon: { 2: "weapon_ump45", 3: "weapon_mp5sd" }, name: { 2: "THOMPSON", 3: "SWEDISH K" } }); ownSet(H, { weapon_ump45: H.weapon_mac10 });
    ownSet(CONFIG.KIT_WORDS, { thompson: "smg", swedishk: "smg" });      // !smg, !mac10, !mp5 stay
  }
}
