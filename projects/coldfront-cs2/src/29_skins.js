// ------------------------------------------------------------------ 29_skins: uniforms the server announces (contract 1.1 section 5). The map has no list of its own
// The plugin says which skins there are (i1, with a model path) and what a man wears (w1). The map puts one on only when the id is known, the side and
// the class fit and the model is loaded; else he keeps the uniform of his class and the plugin is told once why.
const SKIN_KEYS = ["rifleman", "sniper", "support", "crew"];
/** @type {Map<string, { side: number, keys: string[], model: string }>} */
const skinItems = new Map();
const skinRefused = new Set();
const sideWord = (team) => (team === T ? "t" : "ct");
function skinsHello() { skinItems.clear(); skinRefused.clear(); srvSend(-1, "items", ["skin", 0]); }      // "I can show skins and have none of my own"
function skinsForget() { skinItems.clear(); skinRefused.clear(); for (const p of players.values()) wearClear(p); }
function wearClear(p) { p.wear = {}; p.wearGot = false; p.wearAskAt = -99; p.wearAsks = 0; p.skinDone = false; }
function wearAsk(p, fresh) {
  if (!srv.on || !srv.wear || p.bot || !onSide(p)) return;
  if (fresh) p.wearAsks = 0;
  p.wearAskAt = TNOW; p.wearAsks++; srvSend(p.slot, "wear", [sideWord(p.team)]);
}
// i1.<id>.<kind>.<side>.<keys|all>.<path>: only skins under player/; listed back once accepted
function skinItem(f) {
  const [, id, kind, side, keys, path] = f;
  if (!srv.wear || kind !== "skin" || !/^[a-z0-9]{1,16}$/.test(id || "") || !/^player\/[A-Za-z0-9_/-]+$/.test(path || "") || (side !== "t" && side !== "ct") || skinItems.has(id)) return;
  skinItems.set(id, { side: side === "t" ? T : CT, keys: keys === "all" ? SKIN_KEYS.slice() : String(keys).split("-"), model: "models/" + path + ".vmdl" });
  if (CONFIG.SERVER.PACK) cachedModels.add("models/" + path + ".vmdl");      // the plugin only announces what it loaded this map (contract)
  srvSend(-1, "items", [kind, id]);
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
  if (!srv.on || !srv.wear || (TICK & 15)) return;
  const S = CONFIG.SERVER;
  for (const p of players.values()) if (!p.bot && onSide(p) && !p.wearGot && TNOW - p.wearAskAt >= (p.wearAsks > S.WEAR_TRIES ? S.WEAR_SLOW : S.WEAR_WAIT)) wearAsk(p, false);
}
mod({ name: "skins", order: 41, tick: tickWear });
