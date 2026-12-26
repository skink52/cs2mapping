// ------------------------------------------------------------------ 09_cfg_own_guns: our own guns of 1987: which CS2 weapon a kit issues and what the texts call it
// Looks and numbers are the addon's (scripts/weapons.vdata, models/guns/cf_guns.py). Every number is that of the kit in 03_cfg_class.js: the G3A3 stands on the MP5-SD's
// hands and clips (weapon_mp5sd) with all numbers of the FAMAS. The East's reward rifle stays CS2's AK-47 until the MPi-KM is modelled.
// ON false = the kits and names of 03 as they are. G3 false = only that one back to the FAMAS. One class has one look for both sides; a rifle of its own for each side's
// sniper is possible (GiveNamedItem and SetModel in the same tick, seen in CS2 on 26 Dec) and waits for skink52's word.
CONFIG.OWN_GUNS = { ON: true, G3: true };
// the server's line g1.0 = CS2's own guns on this server (27_server.js srvGuns, WarfareMode docs/CONTRACT.md section 21): ownGunsOff() takes back every entry made here, once for the
// whole map load. So all changes go through ownSet, and nothing may copy these tables while the script loads
/** @type {Array<() => void>} */
const ownUndo = [];
function ownSet(o, more) { for (const k of Object.keys(more)) { const was = o[k]; ownUndo.push(() => { o[k] = was; }); o[k] = more[k]; } }
function ownGunsOff() { while (ownUndo.length) ownUndo.pop()(); CONFIG.OWN_GUNS.ON = false; }
if (CONFIG.OWN_GUNS.ON) {
  const K = CONFIG.KITS;
  ownSet(K.rifle, { name: { 2: "MPi-AK-74N", 3: CONFIG.OWN_GUNS.G3 ? "G3A3" : "FAMAS" } });
  if (CONFIG.OWN_GUNS.G3) ownSet(K.rifle, { weapon: { 2: "weapon_galilar", 3: "weapon_mp5sd" } });
  ownSet(K.mg, { name: { 2: "RPD", 3: "MG3" } }); ownSet(K.scout, { name: { 2: "SSG 69", 3: "SSG 69" } });
  ownSet(K.ak, { name: { 2: "AK-47", 3: "G41" } }); ownSet(K.awp, { label: "L96A1", name: { 2: "L96A1", 3: "L96A1" } });
}
