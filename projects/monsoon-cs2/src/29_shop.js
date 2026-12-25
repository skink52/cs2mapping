// ------------------------------------------------------------------ 29_shop: uniforms from the server's shop
// MAP CONTRACT with create/serverplugins/WarfareMode (docs/CONTRACT.md sections 4 and 5); docs/SCRIPT.md "Server shop". Only runs after
// the plugin's "on" named the feature "shop"; without that (no plugin, the old MonsoonMode, no shop) nothing here does anything.
// This script never sees a SteamID, a price or a credit, and has no list of looks: the plugin announces its items (`i1`), the script takes
// those this build can show and says so (`items`), asks what each human wears on his side (`wear`), and keeps the answer (`w1`) in p.wear until
// he changes side, leaves, or the plugin is lost. An answer that does not fit is told back once (`refused`) and he wears the class uniform.
// The model goes on through applySkin / setModelSafe like any other: never on a dead pawn, never in the spawn grace, never on a bot. The
// shop is the only place where a look is chosen: nothing worn = the class uniform.
// items: id -> { side, keys ([] = every class), model, pack } taken from i1; inbox: the i1 of this tick, still to be looked at
const shop = { on: false, listDue: false, pumpAt: 0, items: new Map(), inbox: [] };

const SHOP_ID = /^[a-z][a-z0-9]{2,15}$/;
function shopHuman(p) { return !!p && !p.bot && (p.team === T || p.team === CT); }
// why p may not wear `id` for the class `key`: 0 fine, 1 unknown id, 2 wrong side, 3 wrong class, 4 model not loaded
function shopCode(p, key, id) {
  const it = shop.items.get(id);
  return !it ? 1 : it.side !== tagOf(p.team) ? 2 : it.keys.length && !it.keys.includes(key) ? 3 : !it.pack && !modelUsable(it.model) ? 4 : 0;
}

// ---- plugin -> map
// every "on": does the plugin name the shop? Also a second "on" (a plugin that was reloaded has forgotten what this build can show)
function shopFeature(yes) {
  if (!yes || !CONFIG.SHOP.ON) { shopOff(); return; }
  shop.on = true; shop.listDue = true;
}
// no shop any more (plugin lost, or it says so): forget everything worn, everyone back to the class uniform
function shopOff() {
  if (!shop.on) return;
  shop.on = false; shop.listDue = false; shop.items.clear(); shop.inbox.length = 0; srvDrop(["items", "wear", "refused", "shop"]);
  for (const p of players.values()) { if (p.wear) p.uniformDone = false; shopForget(p); }
}
function shopForget(p) { p.wear = null; p.wearOk = false; p.wearAsks = 0; p.wearAt = -99; }
// w1.<slot>.<side>.<kind>.<key>-<id>... (or .0): everything he wears of that kind on that side
function shopWear(p, f) {
  const kind = f[3];
  if (!shop.on || !CONFIG.SHOP.KINDS.includes(kind)) return;
  if (!shopHuman(p) || f[2] !== tagOf(p.team)) { stats.shopStale = (stats.shopStale || 0) + 1; return; }      // he changed side meanwhile
  const now1 = new Map();
  for (const w of f.slice(4)) { const m = /^([a-z0-9]{1,9})-([a-z][a-z0-9]{2,15})$/.exec(w); if (m) now1.set(m[1], m[2]); }
  const W = p.wear || (p.wear = {}), old = W[kind];
  W[kind] = now1; p.wearOk = true; stats.shopWear = (stats.shopWear || 0) + 1;
  if ((old ? old.size : 0) === now1.size && [...now1].every(([k, id]) => old && old.get(k) === id)) return;
  p.uniformDone = false;                                         // applySkin decides on the next tick of the living pawn
  if (old && TNOW - p.wearAt > 2) shopNote(p);                   // unasked: he bought or picked something just now (quiet at the join)
}
// i1.<id>.<kind>.<side>.<keys or all>.<path>[.map]: an item of the server's catalog. A last field "map" = the map's own model: taken only when
// a cache prop of this build holds it. Without it: a model of the server's own pack, which the plugin loads. True when it was taken. An item it
// had whose new form does not fit is gone: the old look is not what the catalog says any more
function shopTake(f) {
  const S = CONFIG.SHOP, id = f[1] || "", side = f[3], path = f[5] || "", pack = f[6] !== "map";
  const keys = f[4] === "all" ? [] : String(f[4] || "").split("-").filter((k) => S.KEYS.includes(k)), model = "models/" + path + ".vmdl", had = shop.items.get(id);
  const ok = f.length <= (pack ? 6 : 7) && S.KINDS.includes(f[2]) && SHOP_ID.test(id) && (side === "t" || side === "ct") &&
             (f[4] === "all" || keys.length > 0) && /^player\/[A-Za-z0-9_\/-]+$/.test(path) &&
             (pack ? S.PACK && ((had && had.pack) || [...shop.items.values()].filter((x) => x.pack).length < S.PACK_MAX) : modelUsable(model));
  if (!ok) { stats.shopNotTaken = (stats.shopNotTaken || 0) + 1; if (stats.shopNotTaken <= 5) log("shop: item not taken: " + f.slice(1).join(".").slice(0, 120)); shop.items.delete(id); return false; }
  shop.items.set(id, { side, keys, model, pack });
  return true;
}

// ---- map -> plugin
// items <kind> <ids joined by -> ...: 9 ids an argument, 2 arguments a line (a console command stays well under 512 characters); "0" =
// this kind is known here, no ids yet: the plugin then announces what it has
function shopList(ids) {
  const args = []; for (let i = 0; i < ids.length; i += 9) args.push(ids.slice(i, i + 9).join("-"));
  for (let i = 0; i < Math.max(1, args.length); i += 2) srvSend(-1, "items", ["skin"].concat(args.length ? args.slice(i, i + 2) : ["0"]));
}
function shopAsk(p) {
  if (!shopHuman(p)) return;
  p.wearAsks++; p.wearAt = TNOW; srvSend(p.slot, "wear", [tagOf(p.team)]);
}
// he is on a side now (90_main thinkPlayer: a first side, or the other one): what he wore on the old one is gone
function shopSide(p) { shopForget(p); if (shop.on && !shop.listDue) shopAsk(p); }
// every tick from srvTick. The list and the questions wait until the map's cache props have been read (loadPoints)
function shopTick() {
  if (!shop.on) return;
  const S = CONFIG.SHOP;
  if (shop.listDue && points) { shop.listDue = false; shopList([]); for (const p of players.values()) { p.wearNo = null; p.wearOk = false; p.wearAsks = 0; shopAsk(p); } }
  // what came since the last tick, answered in one go; the plugin then sends the w1 of whoever wears one of them
  if (shop.inbox.length && points) {
    const L = shop.inbox.splice(0), ids = new Set(L.filter(shopTake).map((f) => f[1]));
    if (ids.size) shopList([...ids]);
    for (const p of players.values()) {                            // (what he was refused before is another item now)
      if (p.wearNo) for (const f of L) for (const k of S.KEYS) p.wearNo.delete(k + ":" + f[1]);
      if (p.wear) p.uniformDone = false;
    }
  }
  if (TNOW < shop.pumpAt) return;
  shop.pumpAt = TNOW + S.PUMP;
  if (shop.listDue) return;
  // no answer is no sign of a lost plugin (his account may still be loading): ASK_TRIES times ASK s apart, then every ASK_SLOW s
  for (const p of players.values()) if (!p.bot && !p.wearOk && TNOW - p.wearAt >= (p.wearAsks <= S.ASK_TRIES ? S.ASK : S.ASK_SLOW)) shopAsk(p);
}
function shopRefuse(p, key, id, code) {
  const no = p.wearNo || (p.wearNo = new Set()), k = key + ":" + id;
  if (no.has(k)) return;
  no.add(k); stats.shopRefused = (stats.shopRefused || 0) + 1;
  srvSend(p.slot, "refused", ["skin", key, id, code]);
  toast(p, "UNIFORM NOT ALLOWED", 3);
}

// ---- wearing it
// the model of the shop uniform p wears for the skin key (skinKey: RIFLEMAN ...), or "" (none, or it does not fit: the normal list)
function shopSkin(p, skey) {
  if (!shop.on || p.bot || !p.wear || !p.wear.skin) return "";
  const key = skey.toLowerCase(), id = p.wear.skin.get(key); if (!id) return "";
  const code = shopCode(p, key, id);
  if (code) { shopRefuse(p, key, id, code); return ""; }
  return shop.items.get(id).model;
}

// ---- what the player reads
// after a purchase or a pick: what he has on for the class he is playing now
function shopNote(p) {
  const W = p.wear && p.wear.skin; if (!W) return;
  const key = skinKey(p).toLowerCase(), id = W.get(key);
  toast(p, id && !shopCode(p, key, id) ? "UNIFORM ON" : W.size ? "SAVED: OTHER CLASS" : "CLASS UNIFORM", 3);
}
// !looks = the server's shop page (the plugin opens it, or tells him there is none)
function shopChat(p) {
  if (!shop.on) { toast(p, "NO SHOP HERE", 2.5); return; }
  if (TNOW - (p.shopAt || -99) < CONFIG.SHOP.OPEN_GAP) return;
  p.shopAt = TNOW; stats.shopOpens = (stats.shopOpens || 0) + 1;
  srvSend(p.slot, "shop", ["skin"]);
  toast(p, "OPENING SHOP", 2);
}
