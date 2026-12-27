// 36_shop: uniforms from the server's shop (the plugin WarfareMode; docs/SERVER_SHOP.md). The shop is on the server: no item, name or price is in
// this script. Once the plugin's "on" names the feature "shop", the script says that it knows the kind (`items skin 0`), the plugin announces
// this map's uniforms (`i1`, then or later), and the script answers with the ids it can show (`items`). It asks what each human wears on his
// side (`wear`) and keeps the answer (`w1`) in p.wear until he changes side, leaves, or the plugin is lost. What does not fit: the normal uniform.
// 50_roles uniform() is the only place that puts one on.
// items: id -> { side, keys = the roles, model }; mail: announced since the last tick; settled: from then on the list counts as complete;
// no: how many were not taken since the last hello
const shop = { on: false, items: new Map(), mail: new Map(), settled: 0, pumpAt: 0, no: 0 };

function shopHuman(p) { return !!p && !p.bot && (p.team === T || p.team === CT); }

// every "on", also a second one: a plugin that was reloaded has forgotten what this build can show. What each man wears is asked after the list
// (shopTake), or in 1 s when no list comes: before it the answer is "nothing", and an owner in the briefing room would change his clothes twice
function shopFeature(yes) {
  if (!yes || !CONFIG.SHOP.ON) { shopOff(); return; }
  shop.on = true; shop.settled = now() + CONFIG.SHOP.SETTLE;
  srvList("items", [], "skin");
  for (const p of players.values()) { p.wearOk = false; p.wearAsks = 0; p.wearNo.clear(); p.wearAt = now() - CONFIG.SHOP.ASK + 1; }
}
// no shop any more: everything worn is forgotten. In the field a look stays until his next life, like every change
function shopOff() { if (shop.on) { shop.on = false; for (const p of players.values()) shopForget(p); } }
function shopForget(p) { if (p.wear) p.uniformDone = false; p.wear = null; p.wearOk = false; p.wearAsks = 0; p.wearAt = -99; }

// ---- the list. i1.<id>.<kind>.<side>.<roles joined by -, or all>.<model path without models/ and .vmdl>[.map], looked at in the next tick
// why it can't be shown, or "". With the last field `map` (it.own) it is a model of this map, in whatever folder: a hidden prop must have it
// loaded (20_points readUniforms), an unloaded one gives giant weapons. Without: one of the server's own pack (player/), loaded by the plugin
function shopWhy(id, kind, it, path) {
  if (!/^[a-z][a-z0-9]{2,15}$/.test(id) || kind !== "skin" || (it.side !== "t" && it.side !== "ct") || !it.keys.length) return "not a uniform for this map";
  if (!/^(tw\/players|player)\/[A-Za-z0-9_\/-]+$/.test(path) || (!it.own && (path[0] === "t" || !CONFIG.SHOP.PACK))) return "path not allowed";
  if (it.own && !modelLoaded(it.model)) return "its model is not in this map";
  if (it.own) return "";                             // the map's own are loaded anyway: only the server's pack counts
  return [...shop.items.values()].filter((i) => !i.own).length < CONFIG.SHOP.MAX ? "" : "more than " + CONFIG.SHOP.MAX;
}
// one answer for all that came together. An id that comes again replaces the old item; whoever wears it is dressed anew by uniform()
function shopTake() {
  const roles = Object.keys(ROLE_NAME), ids = [];
  for (const [id, f] of shop.mail) {
    const own = f.length === 7 && f[6] === "map", path = f.slice(5, own ? 6 : undefined).join("."), keys = f[4] === "all" ? roles : roles.filter((r) => String(f[4]).split("-").includes(r));
    const it = { side: f[3], keys, own, model: "models/" + path + ".vmdl" };
    if (own) it.model = modelKey(it.model);          // as the map's prop spells it
    shop.items.delete(id);
    const why = shopWhy(id, f[2], it, path);
    if (!why) { shop.items.set(id, it); ids.push(id); }
    else if (stats.shopNo++, ++shop.no <= 5) Console.Log("[tw] shop: " + f.slice(1).join(".").slice(0, 120) + " not taken: " + why);
    for (const p of players.values()) if (p.wear && [...p.wear.values()].includes(id)) p.uniformDone = false;
  }
  shop.mail.clear(); shop.settled = now() + CONFIG.SHOP.SETTLE;
  if (ids.length) srvList("items", ids, "skin");                 // the plugin then sends the w1 of whoever wears one
  for (const p of players.values()) if (!p.wearOk && !p.wearAsks) shopAsk(p);
  if (!ids.length) return;
  Console.Log("[tw] shop: " + ids.length + " uniforms taken, " + shop.items.size + " in all");
}

// ---- who wears what
function shopAsk(p) {
  if (!shopHuman(p)) return;
  p.wearAsks++; p.wearAt = now(); srvSend(p.slot, "wear", [tagOf(p.team)]);
}
// his side is another one now (90_main): what he wore on the old one is gone
function shopSide(p) { shopForget(p); if (shop.on) shopAsk(p); }
// w1.<slot>.<side>.<kind>.<role>-<id>... (or .0): everything he wears of that kind on that side
function shopWear(p, f) {
  if (!shop.on || f[3] !== "skin") return;
  if (!shopHuman(p) || f[2] !== tagOf(p.team)) { stats.shopStale++; return; }              // gone, a bot, or he changed side meanwhile
  const worn = new Map(), old = p.wear;
  for (const w of f.slice(4)) { const m = /^([a-z0-9]{1,9})-([a-z][a-z0-9]{2,15})$/.exec(w); if (m) worn.set(m[1], m[2]); }
  p.wear = worn; p.wearOk = true; stats.shopWear++;
  if ((old ? old.size : 0) === worn.size && [...worn].every(([k, id]) => !!old && old.get(k) === id)) return;
  p.uniformDone = false;                                         // uniform() decides again: at once in the briefing room, else next life
  if (old && now() - p.wearAt > 2) shopNote(p, old);             // nobody asked: he bought or picked something just now (quiet at the join)
}
// every tick from srvTick, the map's models are read by then. No answer to `wear` is no sign of a lost plugin (his account may still be
// loading): asked again ASK_TRIES times ASK s apart, then every ASK_SLOW s
function shopTick(t) {
  const S = CONFIG.SHOP;
  if (!shop.on) return;
  if (shop.mail.size) shopTake();
  if (t < shop.pumpAt) return;
  shop.pumpAt = t + S.PUMP;
  for (const p of players.values()) if (!p.wearOk && t - p.wearAt >= (p.wearAsks <= S.ASK_TRIES ? S.ASK : S.ASK_SLOW)) shopAsk(p);
}

// ---- wearing it
// why p may not wear `id` as `key` (his role): 0 fine, 1 unknown id, 2 wrong side, 3 wrong class; -1 unknown, but it may still be announced
function shopCode(p, key, id) {
  const it = shop.items.get(id);
  return !it ? (now() < shop.settled ? -1 : 1) : it.side !== tagOf(p.team) ? 2 : it.keys.includes(key) ? 0 : 3;
}
// the model of the shop uniform p wears as `key`, or "". A refusal is told once
function shopSkin(p, key) {
  const id = shop.on && !p.bot && p.wear ? p.wear.get(key) : "", code = id ? shopCode(p, key, id) : -1;
  if (!code) return shop.items.get(id).model;
  if (code > 0 && !p.wearNo.has(key + ":" + id)) {
    p.wearNo.add(key + ":" + id); stats.shopRefused++;
    srvSend(p.slot, "refused", ["skin", key, id, code]);
    toast(p, "That shop uniform can't be worn here", 3);
  }
  return "";
}
// after a purchase or a pick: what he will see, and when (only the briefing room changes a uniform)
function shopNote(p, old) {
  const id = p.role ? p.wear.get(p.role) : "", was = p.role ? old.get(p.role) : "", when = p.deployed || (p.lookKeep && !p.lookFresh) ? " from your next deployment" : "";
  if (id && shopCode(p, p.role, id)) return;                     // shopSkin says so when it would go on
  toast(p, id === was ? "Shop uniform changed for another role" : (id ? "New uniform" : "Issued uniform") + when, 3);
}
try { globalThis.__twDebug.shop = shop; } catch (e) {}
