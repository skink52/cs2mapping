// ------------------------------------------------------------------ 09_cfg_own_guns: our own guns of 1987: which CS2 weapon a kit issues and what the texts call it
// Looks and numbers are the addon's (scripts/weapons.vdata, models/guns/cf_guns.py). Every number is that of the kit in 03_cfg_class.js: the G3A3 stands on the MP5-SD's
// hands and clips (weapon_mp5sd) with all numbers of the FAMAS.
// ON false = the kits and names of 03 as they are. G3 false = only that one back to the FAMAS.
// LOOK: a class has one model in weapons.vdata; these go to one side as another gun with the same hands and numbers: [class][side] = [model, name]. It is put on in the tick of the
// hand-out (20_players.js give), the only moment at which CS2 shows it in the hand too (seen 26 Dec). The map holds the model by a cf_cache prop (tools/gen/play.py); a map without
// it keeps the class's gun and name (ownLooksRead). {} = the same rifle for both sides
CONFIG.OWN_GUNS = { ON: true, G3: true, LOOK: {
  weapon_ssg08: { 2: ["models/weapons/cf/mosin_pu/mosin_pu.vmdl", "MOSIN PU"] },
  weapon_awp: { 2: ["models/weapons/cf/ssg82/ssg82.vmdl", "SSG 82"] },      // State Security's marksmen had it in 1987, not the army
} };
// the server's line g1.0 = CS2's own guns on this server (27_server.js srvGuns, WarfareMode docs/CONTRACT.md section 21): ownGunsOff() takes back every entry made here, once for the
// whole map load. So all changes go through ownSet, and nothing may copy these tables while the script loads
/** @type {Array<() => void>} */
const ownUndo = [];
function ownSet(o, more) { for (const k of Object.keys(more)) { const was = o[k]; ownUndo.push(() => { o[k] = was; }); o[k] = more[k]; } }
function ownGunsOff() { while (ownUndo.length) ownUndo.pop()(); CONFIG.OWN_GUNS.ON = false; }
/** @type {{ [cls: string]: { [team: number]: string } }} */
const ownLook = {};
// has(model) = this build of the map holds it. Called once a map load, when the cache props are read
function ownLooksRead(has) {
  for (const k of Object.keys(ownLook)) delete ownLook[k]; if (!CONFIG.OWN_GUNS.ON) return;
  for (const [cls, sides] of Object.entries(CONFIG.OWN_GUNS.LOOK)) for (const [side, [model, name]] of Object.entries(sides)) {
    if (!has(model)) continue; (ownLook[cls] = ownLook[cls] || {})[side] = model;
    for (const K of Object.values(CONFIG.KITS)) if (K.weapon[side] === cls) ownSet(K, { name: { ...K.name, [side]: name } });
  }
}
if (CONFIG.OWN_GUNS.ON) {
  const K = CONFIG.KITS;
  ownSet(K.rifle, { name: { 2: "MPi-AK-74N", 3: CONFIG.OWN_GUNS.G3 ? "G3A3" : "FAMAS" } });
  if (CONFIG.OWN_GUNS.G3) ownSet(K.rifle, { weapon: { 2: "weapon_galilar", 3: "weapon_mp5sd" } });
  ownSet(K.mg, { name: { 2: "RPD", 3: "MG3" } }); ownSet(K.scout, { name: { 2: "SSG 69", 3: "SSG 69" } });
  ownSet(K.ak, { name: { 2: "MPi-KM", 3: "G41" } }); ownSet(K.awp, { label: "L96A1", name: { 2: "L96A1", 3: "L96A1" } });
}
