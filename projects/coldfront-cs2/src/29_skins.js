// ------------------------------------------------------------------ 29_skins: uniforms the server announces (contract 1.1 section 5). The map has no list of its own
// The plugin says which skins there are (i1, with a model path) and what a man wears (w1). The map puts one on only when the id is known, the side and
// the class fit and the model is loaded; else he keeps the uniform of his class and the plugin is told once why.
const SKIN_KEYS = ["rifleman", "sniper", "support", "crew"];
/** @type {Map<string, { side: number, keys: string[], model: string, pack: boolean }>} */
const skinItems = new Map();
const skinRefused = new Set();
/** @type {any[]} */ const skinInbox = [];           // the i1 of this tick, answered in one go
const sideWord = (team) => (team === T ? "t" : "ct");
// also after a second "on": what men wore is asked again, or an id not announced yet would be refused for the rest of the map
function skinsHello() { skinsForget(); srvSend(-1, "items", ["skin", 0]); }      // "I can show skins and have none of my own"
function skinsForget() { skinItems.clear(); skinRefused.clear(); skinInbox.length = 0; for (const p of players.values()) wearClear(p); }
function wearClear(p) { p.wear = {}; p.paint = ""; p.wearGot = false; p.wearAskAt = -99; p.wearAsks = 0; p.skinDone = false; }
function wearAsk(p, fresh) {
  if (!srv.on || !srv.wear || p.bot || !onSide(p)) return;
  if (fresh) p.wearAsks = 0;
  p.wearAskAt = TNOW; p.wearAsks++; srvSend(p.slot, "wear", [sideWord(p.team)]);
}
// i1.<id>.<kind>.<side>.<keys|all>.<path>[.map]: only skins under player/, at most PACK_MAX of the server's pack; listed back once accepted.
// ".map" = a model of the map's own addon: taken only when a cache prop holds it. The same id again replaces the old look
function skinItem(f) { if (srv.wear) skinInbox.push(f); }
function skinTake(f) {
  const S = CONFIG.SERVER, [, id, kind, side, keys, path] = f, own = f[6] === "map", model = "models/" + path + ".vmdl";
  const K = keys === "all" ? SKIN_KEYS.slice() : String(keys || "").split("-").filter((k) => SKIN_KEYS.includes(k)), had = skinItems.get(id);
  const ok = kind === "skin" && f.length <= (own ? 7 : 6) && /^[a-z][a-z0-9]{1,15}$/.test(id || "") && (side === "t" || side === "ct") && K.length > 0 && /^player\/[A-Za-z0-9_/-]+$/.test(path || "") &&
    (own ? mapModels.has(model) : (had && had.pack) || [...skinItems.values()].filter((x) => x.pack).length < S.PACK_MAX);
  if (!ok) { skinItems.delete(id); bump("skinNotTaken"); return false; }
  skinItems.set(id, { side: side === "t" ? T : CT, keys: K, model, pack: !own }); skinRefused.delete(id);
  if (S.PACK && !own) cachedModels.add(model);      // the plugin only announces what it loaded this map (contract)
  return true;
}
function skinsTake() {
  const ids = new Set(skinInbox.splice(0).filter(skinTake).map((f) => f[1])), L = [...ids], parts = [];
  for (let i = 0; i < L.length; i += 9) parts.push(L.slice(i, i + 9).join("-"));
  for (let i = 0; i < parts.length; i += 2) srvSend(-1, "items", ["skin", ...parts.slice(i, i + 2)]);
  for (const p of players.values()) if (!p.bot && p.wearGot) p.skinDone = false;
}
// w1.<slot>.<side>.<kind>.<key>-<id>... | 0: everything on that side, replacing what was known
function skinWear(p, f) {
  if (!srv.wear || f[2] !== sideWord(p.team) || f[3] !== "skin") return;
  p.wear = {}; for (const x of f.slice(4)) { const m = /^([a-z]+)-([a-z0-9]+)$/.exec(x); if (m) p.wear[m[1]] = m[2]; }
  p.wearGot = true; p.skinDone = false;
}
function wearModel(p, key) {
  const id = p.wear[key]; if (!id) return "";
  const it = skinItems.get(id), code = !it ? 1 : it.side !== p.team ? 2 : !it.keys.includes(key) ? 3 : !cachedModels.has(it.model) ? 4 : 0;
  if (!code && it) return it.model;
  if (!skinRefused.has(id)) { skinRefused.add(id); srvSend(p.slot, "refused", ["skin", key, id, code]); }
  return "";
}
// no answer: three times after 5 s, then once a minute. Never a sign that the plugin is gone
function tickWear() {
  if (skinInbox.length) skinsTake();
  if (!srv.on || !srv.wear || (TICK & 15)) return;
  const S = CONFIG.SERVER;
  for (const p of players.values()) if (!p.bot && onSide(p) && !p.wearGot && TNOW - p.wearAskAt >= (p.wearAsks > S.WEAR_TRIES ? S.WEAR_SLOW : S.WEAR_WAIT)) wearAsk(p, false);
}
mod({ name: "skins", order: 41, tick: tickWear });

// ------------------------------------------------------------------ the guns' skins: a look for the listen server
// console, sv_cheats 1: `cf_gun_skin <0|1|2|3>` = as issued, camo, gold, second camo on the gun the first living human holds (the material groups of our models, models/guns/cf_guns.py).
// A test only: with the server plugin present it does nothing. Who owns and wears a skin is the plugin's business
function gunSkinTest(args) {
  const say1 = (t) => log("cf_gun_skin: " + t), n = /(?:^|[\s"])([0-3])"?\s*$/.exec(String(args || ""));
  if (srv.on || !CONFIG.OWN_GUNS.ON) { say1(srv.on ? "the server plugin gives the skins here" : "this map load runs with CS2's own guns"); return; }
  if (!n) { say1("0 = as issued, 1 = arctic, 2 = gold, 3 = autumn"); return; }
  const p = [...players.values()].find((q) => !q.bot && isAlive(pawnOf(q.slot))), pawn = p && pawnOf(p.slot), w = pawn && pawn.GetActiveWeapon(), c = classNameOf(w);
  if (!w || !p || !(laMains.includes(c) || c === CONFIG.PISTOL[T] || c === CONFIG.PISTOL[CT])) { say1((c || "nothing") + " in the hand: only our own guns have skins"); return; }
  w.FireInput({ input: "Skin", value: +n[1] }); say1(c + " skin " + n[1]);
}
try { Console.RegisterCheatCommand("cf_gun_skin", (args) => { try { gunSkinTest(args); } catch (e) { logErr("cf_gun_skin", e); } }); } catch (e) {}
